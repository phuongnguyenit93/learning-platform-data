# Khai báo trường metadata phù hợp với nhu cầu lọc

Một Document trong Spring AI có nội dung, embedding và metadata. Metadata giúp ứng dụng giới hạn kết quả tìm kiếm theo tenant, loại tài liệu, ngôn ngữ, trạng thái hoặc thời gian. Khi dùng RedisVectorStore, việc thêm một key vào metadata của Document chưa đủ để key đó có thể tham gia mọi kiểu truy vấn. Redis Search cần biết trường nào được lập chỉ mục và trường đó có kiểu dữ liệu gì.

Spring AI cho phép khai báo các trường metadata qua RedisVectorStore.MetadataField. Ba kiểu chính là TAG, NUMERIC và TEXT. Chọn đúng kiểu giúp Redis tạo schema phù hợp với phép lọc: TAG cho giá trị phân loại và so khớp nhãn, NUMERIC cho số và khoảng giá trị, TEXT cho nội dung cần tìm kiếm toàn văn. Khai báo trường phải dựa trên cách ứng dụng truy vấn dữ liệu, không chỉ dựa trên kiểu Java của giá trị.

## 1. Metadata được lưu và được lập chỉ mục là hai việc khác nhau

Giả sử ứng dụng lưu một Document:

~~~java
Document document = new Document(
    "Chính sách hoàn tiền áp dụng trong vòng bảy ngày.",
    Map.of(
        "tenantId", "tenant-a",
        "documentType", "policy",
        "language", "vi",
        "year", 2025,
        "description", "Chính sách đổi trả và hoàn tiền"
    )
);
~~~

Các key trên là metadata đi kèm Document. RedisVectorStore có thể lưu các giá trị metadata đó cùng nội dung và vector. Tuy nhiên, để dùng một trường trong filter expression, trường đó phải được khai báo trong metadata schema với kiểu Redis Search phù hợp.

Có hai khái niệm cần phân biệt:

- **Metadata được lưu:** các key/value được ghi cùng Document trong Redis.
- **Metadata field được khai báo:** trường được đăng ký trong schema của Redis Search để lập chỉ mục, lọc hoặc tìm kiếm theo kiểu tương ứng.

Theo tài liệu RedisVectorStore, Redis có thể lưu mọi metadata key được ghi, nhưng kết quả tìm kiếm chỉ trả về những trường đã khai báo trong metadataFields. Vì vậy, cần khai báo cả trường dùng trong filter và trường mà ứng dụng cần đọc lại từ kết quả. Nếu bỏ sót, metadata có thể tồn tại trong JSON nhưng không xuất hiện trong Document trả về từ truy vấn.

## 2. Ba kiểu MetadataField của RedisVectorStore

Spring AI ánh xạ metadata field sang các kiểu trường Redis Search:

| Kiểu Spring AI | Kiểu Redis Search | Dùng cho | Ví dụ |
|---|---|---|---|
| MetadataField.tag(name) | TAG | Nhãn, danh mục, mã định danh, giá trị phân loại và lọc khớp | tenantId, language, documentType, status |
| MetadataField.numeric(name) | NUMERIC | Số, thứ tự, điểm, thời gian dạng số và truy vấn theo khoảng | year, pageNumber, priority, publishedAtEpoch |
| MetadataField.text(name) | TEXT | Văn bản cần tìm kiếm toàn văn theo từ hoặc cụm từ | title, description, summary |

Chọn kiểu theo phép truy vấn mong muốn:

- Nếu cần lọc chính xác theo nhãn hoặc dùng điều kiện in, ưu tiên TAG.
- Nếu cần so sánh lớn hơn, nhỏ hơn hoặc nằm trong khoảng, dùng NUMERIC.
- Nếu cần tìm từ và cụm từ bên trong nội dung văn bản, dùng TEXT.

Không dùng TEXT chỉ vì giá trị Java là String. Hầu hết metadata phân loại như tenant, language, status hoặc documentType là chuỗi nhưng nên khai báo TAG vì ứng dụng cần lọc theo giá trị nhãn. Ngược lại, không khai báo một đoạn mô tả dài thành TAG nếu mục tiêu là tìm kiếm từ trong đoạn văn đó.

## 3. Chọn TAG cho dữ liệu phân loại

TAG phù hợp với giá trị có tập nhãn hoặc mã mà ứng dụng muốn so khớp. Những trường thường gặp:

- tenantId: giới hạn dữ liệu theo tenant.
- documentType: policy, faq, manual, technical-guide.
- language: vi, en, ja.
- status: active, draft, archived.
- department: sales, finance, engineering.
- productCode: mã sản phẩm nếu cần khớp chính xác.

Ví dụ khai báo:

~~~java
RedisVectorStore.MetadataField.tag("tenantId");
RedisVectorStore.MetadataField.tag("documentType");
RedisVectorStore.MetadataField.tag("language");
RedisVectorStore.MetadataField.tag("status");
~~~

Một filter có thể yêu cầu một giá trị:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Điều kiện hoàn tiền là gì?")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a' && status == 'active'")
    .build();
~~~

Hoặc chấp nhận một trong nhiều nhãn:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Tài liệu hướng dẫn cho khách hàng")
    .topK(5)
    .filterExpression(
        "documentType in ['faq', 'manual'] && language == 'vi'"
    )
    .build();
~~~

Tên field trong filter phải trùng với tên đã khai báo. Giá trị nhãn cần được chuẩn hóa thống nhất khi ingest, ví dụ không lưu cùng một trạng thái dưới các dạng active, ACTIVE và enabled nếu chúng biểu diễn cùng một ý nghĩa nghiệp vụ.

Với mã định danh có ký tự đặc biệt hoặc định dạng phức tạp, hãy kiểm tra quy tắc escape và phân tích TAG của phiên bản Redis Search đang chạy. Không ghép trực tiếp chuỗi filter từ input chưa tin cậy.

## 4. Chọn NUMERIC cho số và khoảng giá trị

NUMERIC phù hợp khi ứng dụng cần so sánh số thay vì khớp một nhãn:

- Năm phát hành hoặc năm hiệu lực.
- Số trang, số phiên bản dạng số hoặc thứ tự ưu tiên.
- Điểm xếp hạng do nghiệp vụ định nghĩa.
- Thời điểm xuất bản lưu dưới dạng epoch.
- Số lượng, giá trị hoặc ngưỡng nghiệp vụ.

Ví dụ khai báo:

~~~java
RedisVectorStore.MetadataField.numeric("year");
RedisVectorStore.MetadataField.numeric("pageNumber");
RedisVectorStore.MetadataField.numeric("publishedAtEpoch");
~~~

Filter theo một khoảng năm:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Quy định bảo hành")
    .topK(10)
    .filterExpression("year >= 2023 && year <= 2025")
    .build();
~~~

Filter theo thời điểm:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Chính sách đang có hiệu lực")
    .topK(10)
    .filterExpression("publishedAtEpoch >= 1764547200")
    .build();
~~~

Ví dụ epoch chỉ minh họa cách biểu diễn thời gian dưới dạng số; ứng dụng phải chuyển ngày giờ theo cùng một quy ước múi giờ và đơn vị, chẳng hạn epoch seconds hoặc epoch milliseconds. Không trộn hai đơn vị trong cùng một field vì điều kiện khoảng sẽ cho kết quả sai.

Các toán tử thường dùng với NUMERIC gồm so sánh bằng, lớn hơn, lớn hơn hoặc bằng, nhỏ hơn, nhỏ hơn hoặc bằng và kết hợp điều kiện khoảng. Cú pháp filter expression cụ thể cần phù hợp với phiên bản Spring AI.

## 5. Chọn TEXT cho trường cần tìm kiếm toàn văn

TEXT dành cho nội dung mà người dùng cần tìm theo từ hoặc cụm từ. Ví dụ:

- title: tiêu đề tài liệu.
- description: mô tả ngắn.
- summary: phần tóm tắt.
- keywordsText: trường văn bản chứa các cụm từ tìm kiếm.

Khai báo:

~~~java
RedisVectorStore.MetadataField.text("title");
RedisVectorStore.MetadataField.text("description");
~~~

TEXT phù hợp với full-text search của Redis Query Engine. Cơ chế này dựa trên phân tích từ và scoring văn bản; nó khác với TAG là lọc nhãn nguyên vẹn và khác với NUMERIC là so sánh số. Tìm kiếm toàn văn có thể chịu ảnh hưởng của tokenizer, stopwords, stemming hoặc cấu hình ngôn ngữ của Redis Search. Cần thử với ngôn ngữ và dữ liệu thực tế, đặc biệt khi tìm tiếng Việt có dấu, tên riêng, mã kỹ thuật hoặc cụm từ ngắn.

Không nên dùng TEXT cho mọi chuỗi metadata. Ví dụ, tenantId và status thường không cần phân tích từ; khai báo chúng là TAG giúp biểu diễn đúng ý nghĩa lọc theo nhãn.

## 6. Khai báo metadata fields bằng Spring Boot bean

Với auto-configuration của Spring AI, có thể cung cấp một bean List<RedisVectorStore.MetadataField>. Ví dụ:

~~~java
import java.util.List;

import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RedisVectorMetadataConfiguration {

    @Bean
    List<RedisVectorStore.MetadataField> redisMetadataFields() {
        return List.of(
            RedisVectorStore.MetadataField.tag("tenantId"),
            RedisVectorStore.MetadataField.tag("documentType"),
            RedisVectorStore.MetadataField.tag("language"),
            RedisVectorStore.MetadataField.tag("status"),
            RedisVectorStore.MetadataField.numeric("year"),
            RedisVectorStore.MetadataField.numeric("publishedAtEpoch"),
            RedisVectorStore.MetadataField.text("title"),
            RedisVectorStore.MetadataField.text("description")
        );
    }
}
~~~

Spring AI sử dụng danh sách này để tạo schema Redis tương ứng khi khởi tạo index. Bean cần được đăng ký trong application context trước khi RedisVectorStore tạo schema.

Nếu cấu hình RedisVectorStore thủ công bằng builder, truyền các field tương tự vào metadataFields(...):

~~~java
RedisVectorStore vectorStore = RedisVectorStore.builder(redisClient, embeddingModel)
    .indexName("knowledge-index")
    .prefix("knowledge:")
    .metadataFields(
        RedisVectorStore.MetadataField.tag("tenantId"),
        RedisVectorStore.MetadataField.tag("documentType"),
        RedisVectorStore.MetadataField.numeric("year"),
        RedisVectorStore.MetadataField.text("description")
    )
    .initializeSchema(true)
    .build();
~~~

Đây là hai cách cấu hình thay thế nhau: auto-configuration qua bean hoặc builder thủ công. Không cần tạo hai RedisVectorStore chỉ để khai báo cùng một schema. Chữ ký builder và kiểu Redis client có thể khác giữa các phiên bản Spring AI; kiểm tra API đúng BOM của dự án.

## 7. Kết hợp metadata field với filter expression

Khi các trường đã được khai báo, có thể dùng filter expression trong SearchRequest:

~~~java
List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Hướng dẫn sử dụng sản phẩm")
        .topK(5)
        .filterExpression(
            "tenantId == 'tenant-a' && " +
            "documentType in ['manual', 'faq'] && " +
            "year >= 2024 && status == 'active'"
        )
        .build()
);
~~~

Ví dụ này kết hợp:

- TAG tenantId để giới hạn tenant.
- TAG documentType để chọn một trong các loại tài liệu.
- NUMERIC year để giới hạn thời gian.
- TAG status để chỉ lấy tài liệu đang hoạt động.

Spring AI chuyển biểu thức filter portable thành cú pháp truy vấn riêng của Redis. Ví dụ:

~~~text
Filter expression:
country in ['UK', 'NL'] && year >= 2020

Redis Search expression:
@country:{UK | NL} @year:[2020 inf]
~~~

Ứng dụng nên sử dụng filter expression ở abstraction Spring AI thay vì tự ghép Redis query string trong logic nghiệp vụ. Cách này giữ logic truy vấn dễ đọc và giảm phụ thuộc vào cú pháp Redis riêng, dù vẫn cần kiểm tra các toán tử mà backend hỗ trợ.

## 8. Mỗi field chỉ khai báo một kiểu phù hợp

Một metadata key nên có một ý nghĩa và kiểu dữ liệu ổn định. Không dùng cùng field year khi Document này lưu số 2024 nhưng Document khác lại lưu chuỗi unknown. Không dùng field status lúc lưu chuỗi active, lúc lưu boolean true, rồi kỳ vọng một schema TAG duy nhất diễn giải mọi giá trị nhất quán.

Gợi ý chuẩn hóa:

| Dữ liệu nghiệp vụ | Kiểu metadata nên lưu | Field Redis |
|---|---|---|
| Tenant ID | Chuỗi mã | TAG |
| Document type | Chuỗi nhãn | TAG |
| Language | Mã ngôn ngữ | TAG |
| Active status | Chuỗi active/inactive | TAG |
| Boolean đã phê duyệt | Chuỗi true/false nếu dùng lọc nhãn | TAG |
| Năm | Số nguyên | NUMERIC |
| Thời điểm epoch | Số nguyên theo một đơn vị thống nhất | NUMERIC |
| Tiêu đề tìm theo từ | Chuỗi văn bản | TEXT |
| Mô tả tìm theo từ | Chuỗi văn bản | TEXT |

Nếu ngày giờ được lưu thành ISO-8601 string, không thể dùng phép so sánh số của NUMERIC trực tiếp. Nếu cần lọc khoảng thời gian, nên chuyển sang epoch seconds hoặc milliseconds theo quy ước rõ ràng và khai báo NUMERIC.

Với metadata là danh sách hoặc object lồng nhau, cần xác định cách chuyển thành các field phẳng có kiểu rõ ràng. Không giả định RedisVectorStore sẽ tự suy ra đúng schema từ mọi cấu trúc Java tùy ý.

## 9. Chỉ khai báo những trường có mục đích truy vấn

Metadata field được khai báo có thể làm tăng kích thước schema và chi phí lập chỉ mục. Hãy chọn trường dựa trên truy vấn dự kiến:

| Câu hỏi nghiệp vụ | Field cần có | Kiểu |
|---|---|---|
| Chỉ tìm dữ liệu của tenant đang đăng nhập? | tenantId | TAG |
| Chỉ tìm tài liệu hướng dẫn? | documentType | TAG |
| Chỉ lấy tiếng Việt? | language | TAG |
| Chỉ lấy tài liệu đã phê duyệt? | status | TAG |
| Lấy tài liệu phát hành từ năm 2024? | year | NUMERIC |
| Tìm tài liệu có tiêu đề chứa cụm từ? | title | TEXT |
| Tìm theo từ trong phần mô tả? | description | TEXT |

Không cần khai báo mọi metadata field chỉ vì chúng đang được lưu. Các trường chỉ dùng để hiển thị hoặc truy vết có thể được lưu mà không nhất thiết phải lập chỉ mục tìm kiếm, tùy yêu cầu trả metadata của RedisVectorStore. Ngược lại, nếu ứng dụng cần field đó xuất hiện trong Document kết quả, phải khai báo theo hành vi của integration.

## 10. Lưu ý: field được ghi nhưng không được trả về

Một điểm dễ gây nhầm lẫn là Document đã lưu metadata thành công nhưng kết quả similarity search không có một số key. RedisVectorStore có thể lưu tất cả metadata key được ghi, nhưng chỉ trả về các field đã khai báo trong metadataFields.

Ví dụ Document có:

~~~text
tenantId = tenant-a
documentType = policy
language = vi
sourceUri = docs/refund.md
internalBatchId = batch-2026-01
~~~

Nếu chỉ khai báo tenantId và documentType, kết quả tìm kiếm có thể không chứa language, sourceUri hoặc internalBatchId. Nếu ứng dụng cần đọc lại sourceUri để hiển thị nguồn, hãy khai báo field này bằng kiểu phù hợp, thường là TAG nếu chỉ dùng như một nhãn/định danh hoặc TEXT nếu cần tìm toàn văn.

Tài liệu Spring AI cũng nêu rằng RedisVectorStore phát cảnh báo khi lần đầu ghi Document có metadata field chưa khai báo. Cần đọc cảnh báo này trong log khi phát triển và kiểm thử; đừng bỏ qua nếu ứng dụng dự kiến dùng trường đó trong filter hoặc kết quả trả về.

## 11. Thay đổi metadata schema sau khi index đã tồn tại

Khai báo thêm field trong code không đồng nghĩa index hiện có tự động được cập nhật. Schema Redis Search được tạo khi khởi tạo index. Nếu index đã tồn tại và ứng dụng bổ sung metadata field mới, cần có quy trình thay đổi schema tương ứng.

Tài liệu RedisVectorStore lưu ý rằng thêm field vào store đang dùng index có sẵn đòi hỏi tạo lại index. Vì vậy:

1. Xác định field mới, kiểu dữ liệu và các truy vấn sẽ sử dụng.
2. Kiểm tra dữ liệu cũ đã có giá trị cho field đó hay chưa.
3. Lập kế hoạch tạo lại index hoặc migration phù hợp với backend.
4. Bảo đảm dữ liệu Document và vector được giữ lại hoặc có thể tái tạo.
5. Tạo schema mới với đầy đủ metadata fields.
6. Xác minh filter và metadata trả về.
7. Chuyển ứng dụng sang index mới sau khi kiểm thử.

Trong local, có thể bật initialize-schema: true để thử nghiệm tự tạo schema. Trong production, không xóa index hoặc dữ liệu đang phục vụ chỉ để thử một field mới. Cần backup, kế hoạch migration và phương án rollback. initialize-schema mặc định là false trong cấu hình được tài liệu hóa; chỉ bật tự khởi tạo khi môi trường và quyền triển khai cho phép.

## 12. Bảo vệ tenant và dữ liệu nhạy cảm trong metadata

Metadata filter thường được dùng để phân tách tenant và quyền truy cập. Đây là phần quan trọng của thiết kế bảo mật:

- tenantId nên là TAG để lọc theo tenant chính xác.
- Giá trị tenant phải lấy từ principal hoặc security context đã xác thực.
- Không nhận trực tiếp tenantId từ query parameter rồi dùng làm căn cứ phân quyền.
- Filter tenant phải được áp dụng ở mọi truy vấn có truy cập dữ liệu đa tenant.
- Không khai báo hoặc trả về metadata nhạy cảm nếu ứng dụng không cần.
- Không đưa password, token, API key hoặc bí mật vào metadata.
- Kiểm tra quyền ở tầng ứng dụng trước khi trả nội dung và nguồn tài liệu.

Metadata field chỉ tạo khả năng lọc và trả dữ liệu. Nó không tự tạo chính sách phân quyền. Một filter bị thiếu hoặc được xây dựng từ dữ liệu client có thể làm lộ nội dung giữa các tenant dù schema được khai báo đúng.

## 13. Kiểm tra schema và filter trên Redis

Sau khi khởi tạo RedisVectorStore, kiểm tra index có các field mong đợi. Có thể dùng Redis CLI:

~~~bash
redis-cli FT.INFO spring-ai-index
~~~

Tên index phải khớp index-name của ứng dụng. Trong thông tin index, kiểm tra các field metadata đã được tạo với đúng kiểu TAG, NUMERIC hoặc TEXT; đồng thời kiểm tra field vector và số chiều.

Thực hiện các truy vấn thử theo từng kiểu:

| Kiểu | Thử nghiệm | Kết quả cần xác nhận |
|---|---|---|
| TAG | tenantId == 'tenant-a' | Chỉ trả tài liệu có tenant tương ứng |
| TAG + IN | documentType in ['faq', 'manual'] | Chỉ trả các nhãn được yêu cầu |
| NUMERIC | year >= 2024 | Không trả tài liệu có năm thấp hơn |
| NUMERIC range | year >= 2022 && year <= 2025 | Kết quả nằm trong khoảng |
| TEXT | Tìm từ hoặc cụm từ trên field TEXT qua API được hỗ trợ | Kết quả khớp nội dung toàn văn |
| Kết hợp | Tenant + status + year | Tất cả điều kiện cùng được áp dụng |

Kiểm tra cả nội dung và metadata trả về. Một filter chạy thành công nhưng field không xuất hiện trong Document kết quả có thể cho thấy metadata field chưa được khai báo đầy đủ hoặc chưa được index như mong muốn.

## 14. Lỗi thường gặp khi khai báo metadata fields

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Not allowed filter identifier name | Field dùng trong filter chưa khai báo | Thêm MetadataField đúng tên và kiểu |
| Filter không khớp dù Document có metadata | Sai tên field, sai kiểu hoặc giá trị không chuẩn hóa | Đối chiếu schema, key và giá trị thực tế |
| Không lọc được theo khoảng | Field số được khai báo sai kiểu | Dùng NUMERIC và lưu giá trị số |
| Kết quả thiếu metadata key | Field chưa có trong metadataFields | Khai báo field cần trả về |
| Log cảnh báo metadata field undeclared | Document mang key chưa khai báo | Kiểm tra key có cần filter/return hay không rồi bổ sung schema nếu cần |
| Thêm field trong code nhưng index không đổi | Index cũ vẫn dùng schema đã tạo | Thực hiện migration/tạo lại index có kiểm soát |
| Tìm kiếm TEXT không như mong đợi | Phân tích từ, stopwords hoặc cách token hóa | Kiểm tra cấu hình text search và dữ liệu thực |
| Giá trị ngày lọc sai | Trộn epoch seconds, milliseconds hoặc chuỗi ngày | Chuẩn hóa đơn vị và kiểu trước khi ingest |

Khi filter báo identifier không được phép, không nên bỏ điều kiện lọc để làm truy vấn chạy được. Đặc biệt với tenantId và access scope, cần sửa schema và giữ nguyên kiểm soát quyền.

## 15. Quy trình thiết kế metadata field

Một quy trình thiết kế có thể thực hiện theo thứ tự:

1. Liệt kê các câu hỏi truy vấn và điều kiện nghiệp vụ cần hỗ trợ.
2. Xác định metadata key nào tham gia lọc, key nào chỉ cần trả về hoặc truy vết.
3. Chọn kiểu TAG, NUMERIC hoặc TEXT theo phép truy vấn.
4. Chuẩn hóa tên field, kiểu dữ liệu và quy tắc giá trị khi ingest.
5. Khai báo List<RedisVectorStore.MetadataField> trong Spring configuration hoặc builder.
6. Khởi tạo schema trong môi trường phù hợp.
7. Ghi Document mẫu và chạy filter expression cho từng kiểu.
8. Kiểm tra metadata trả về, cảnh báo undeclared field và thông tin index.
9. Khi thay schema, thực hiện migration có backup và rollback.
10. Đánh giá lại hiệu năng khi số lượng field và dữ liệu tăng.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Liệt kê nhu cầu truy vấn"] --> B["Chọn metadata key"]
    B --> C{"Kiểu truy vấn?"}
    C -->|Nhãn / khớp chính xác| D["TAG"]
    C -->|So sánh / khoảng số| E["NUMERIC"]
    C -->|Tìm toàn văn| F["TEXT"]
    D --> G["Khai báo MetadataField"]
    E --> G
    F --> G
    G --> H["Tạo hoặc migration Redis Search index"]
    H --> I["Ghi Document mẫu"]
    I --> J["Kiểm tra filter và metadata trả về"]
    J --> K{"Schema đúng nhu cầu?"}
    K -->|Không| B
    K -->|Có| L["Đưa cấu hình vào pipeline ingest"]
~~~

## 16. Nguyên tắc áp dụng với Spring AI RedisVectorStore

Khi khai báo metadata fields, hãy áp dụng:

1. Dựa vào nhu cầu filter và truy vấn để chọn field, không khai báo tùy tiện.
2. Dùng TAG cho tenant, loại tài liệu, ngôn ngữ, trạng thái và nhãn phân loại.
3. Dùng NUMERIC cho năm, số lượng, điểm và timestamp đã chuẩn hóa.
4. Dùng TEXT cho tiêu đề, mô tả hoặc nội dung cần tìm kiếm toàn văn.
5. Khai báo mọi field xuất hiện trong filter expression.
6. Khai báo cả metadata field cần đọc lại trong kết quả similarity search.
7. Chuẩn hóa tên, kiểu và giá trị metadata ngay từ bước ingest.
8. Không giả định thêm field vào code sẽ tự cập nhật index hiện có.
9. Quản lý thay đổi schema bằng migration có backup và xác minh.
10. Tạo filter tenant từ ngữ cảnh xác thực ở phía máy chủ; metadata schema không thay thế phân quyền.

Trong Spring AI, RedisVectorStore.MetadataField nối cấu trúc metadata của Document với schema tìm kiếm của Redis. Khi mỗi field được khai báo đúng kiểu và đúng mục đích, ứng dụng có thể lọc dữ liệu theo nhãn, khoảng số hoặc nội dung văn bản, đồng thời nhận lại những metadata cần thiết để hiển thị và truy vết kết quả.

## Tài liệu tham khảo

- [Spring AI Redis Vector Store Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Redis Search and Query](https://redis.io/docs/latest/develop/ai/search-and-query/)
- [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/query/vector-search/)

Tên API, artifact và cấu hình có thể thay đổi theo phiên bản Spring AI và Redis. Khi triển khai, đối chiếu tài liệu với BOM và Redis server đang dùng.
