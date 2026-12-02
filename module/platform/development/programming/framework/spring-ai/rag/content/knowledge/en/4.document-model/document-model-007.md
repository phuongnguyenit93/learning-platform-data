# Giữ kiểu dữ liệu metadata phù hợp với bộ lọc của backend

Trong ứng dụng Retrieval-Augmented Generation (RAG), metadata giúp mô tả tài liệu và giới hạn phạm vi truy xuất. Ví dụ, một chunk có thể mang thông tin về tenant, loại tài liệu, phiên bản, ngôn ngữ, trạng thái xuất bản hoặc thời điểm hiệu lực. Khi người dùng hỏi, ứng dụng kết hợp tìm kiếm ngữ nghĩa với điều kiện lọc metadata để lấy đúng những đoạn nội dung được phép và phù hợp với yêu cầu.

Trong **SPRING_AI_RAG**, Spring AI cung cấp mô hình `Document` với nội dung văn bản và metadata dạng key-value, cùng abstraction `VectorStore` để lưu và truy xuất tài liệu. Tuy nhiên, kiểu dữ liệu Java trong metadata cần tương thích với cách vector store backend lưu trữ và thực thi bộ lọc. Một giá trị có thể được biểu diễn thành chuỗi trong Java nhưng lại cần được so sánh như số hoặc boolean ở backend. Nếu kiểu dữ liệu không nhất quán, bộ lọc có thể không khớp, phép so sánh khoảng có thể sai hoặc truy vấn bị backend từ chối.

## 1. Metadata tham gia vào quá trình RAG như thế nào?

Metadata là dữ liệu mô tả đi kèm nội dung. Nội dung chunk trả lời câu hỏi “đoạn này nói gì?”, còn metadata giúp trả lời “đoạn này thuộc tài liệu nào, phiên bản nào, phạm vi nào và có được phép truy xuất trong ngữ cảnh hiện tại không?”.

Ví dụ một tài liệu chính sách có thể được chia thành nhiều chunk. Mỗi chunk giữ nội dung riêng, đồng thời mang các trường dùng chung như `tenant_id`, `document_type`, `version`, `published` và `source_id`. Các trường riêng cho từng chunk như `chunk_index` hoặc `page_number` giúp truy vết về vị trí ban đầu.

```mermaid
flowchart TD
    A[Tài liệu nguồn] --> B[Đọc và chuẩn hóa]
    B --> C[Chia thành các chunk]
    C --> D[Gắn metadata có kiểu dữ liệu]
    D --> E[Embedding và lưu VectorStore]
    Q[Câu hỏi] --> F[Embedding câu hỏi]
    F --> G[Tìm kiếm vector]
    E --> G
    P[Ngữ cảnh người dùng và quyền] --> H[Tạo điều kiện lọc]
    G --> H
    H --> I[Kiểm tra điều kiện tại backend]
    I --> J[Chunk phù hợp để bổ sung vào prompt]
```

Khi truy xuất, backend có thể dùng metadata để lọc theo tenant, loại tài liệu hoặc trạng thái, rồi xếp hạng các vector còn lại theo độ tương đồng. Một số backend thực hiện lọc trước khi tìm kiếm vector (pre-filter), một số có thể lọc sau hoặc có cơ chế kết hợp. Chi tiết này ảnh hưởng đến hiệu quả và số kết quả thực tế, vì vậy cần xác nhận hành vi của backend đang dùng.

## 2. Vì sao phải giữ đúng kiểu dữ liệu?

Metadata trong `Document` của Spring AI được biểu diễn bằng các cặp key-value, thường được thao tác qua `Map<String, Object>`. Kiểu `Object` cho phép ứng dụng truyền nhiều loại giá trị, nhưng không có nghĩa mọi vector store đều lưu được mọi kiểu Java hoặc hỗ trợ cùng một phép lọc.

Hãy xem trường `version` có giá trị 10 và 2. Nếu lưu dưới dạng số, điều kiện `version >= 3` có thể được backend hiểu là phép so sánh số học. Nếu lưu dưới dạng chuỗi, backend có thể so sánh theo thứ tự từ điển; kết quả không còn tương đương với so sánh số. Tương tự, boolean `true` và chuỗi `"true"` là hai kiểu giá trị khác nhau, dù chúng trông giống nhau khi hiển thị.

| Ý nghĩa trường | Kiểu nên dùng trong ứng dụng | Mục đích lọc | Điều cần kiểm tra |
|---|---|---|---|
| ID tenant, nguồn hoặc tài liệu | `String` | So khớp chính xác | Chuẩn hóa định dạng và phân biệt hoa thường |
| Loại tài liệu, ngôn ngữ, trạng thái | `String` hoặc enum được chuẩn hóa thành `String` | So khớp hoặc lọc theo tập giá trị | Giá trị enum phải thống nhất giữa lúc ghi và lúc tìm |
| Phiên bản, số trang, chỉ số chunk | `Integer` hoặc `Long` | So sánh bằng, lớn hơn, nhỏ hơn | Backend phải giữ kiểu số và hỗ trợ toán tử cần dùng |
| Cờ xuất bản, cờ công khai | `Boolean` | So khớp đúng/sai | Không chuyển thành chuỗi `"true"` hoặc `"false"` |
| Thời điểm hiệu lực | `Long` epoch hoặc kiểu ngày giờ được backend hỗ trợ | Lọc trước/sau một thời điểm | Chọn một biểu diễn thống nhất và múi giờ rõ ràng |
| Điểm số hoặc đại lượng đo | Kiểu số phù hợp | Lọc theo khoảng hoặc ngưỡng | Kiểm tra độ chính xác và kiểu số backend hỗ trợ |
| Danh sách nhãn | Collection hoặc mảng | Lọc phần tử thuộc danh sách | Chỉ dùng khi backend hỗ trợ kiểu mảng và toán tử tương ứng |

Các kiểu lồng nhau, object tùy ý, `null`, collection hoặc kiểu Java đặc thù như `Instant`, `UUID`, `BigDecimal` không nên được đưa vào metadata mà chưa kiểm tra quy tắc serialize và filter của backend. Với `UUID`, cách lưu dưới dạng chuỗi thường dễ tương thích. Với thời gian, có thể chuẩn hóa thành epoch milliseconds hoặc chuỗi ISO-8601 UTC nếu backend hỗ trợ lọc theo biểu diễn đó. Với tiền tệ, nếu cần so sánh chính xác, cân nhắc lưu số nguyên theo đơn vị nhỏ nhất (ví dụ số xu) hoặc kiểu decimal mà backend hỗ trợ rõ ràng; không mặc định dùng số thực dấu phẩy động cho phép tính tiền.

## 3. Thiết kế một hợp đồng metadata rõ ràng

Trước khi nạp tài liệu, hãy định nghĩa danh sách trường metadata, kiểu dữ liệu, ý nghĩa, nguồn tạo giá trị và các phép lọc cần hỗ trợ. Hợp đồng này phải được dùng nhất quán ở bước ingest, bước chia chunk, bước lưu vector và bước truy xuất.

Ví dụ một hợp đồng cho kho tri thức nhiều tenant:

| Trường | Kiểu lưu trữ đề xuất | Ví dụ | Vai trò |
|---|---|---|---|
| `tenant_id` | Chuỗi | `tenant-42` | Phạm vi dữ liệu của tổ chức |
| `source_id` | Chuỗi | `policy-refund-v4` | Định danh tài liệu nguồn |
| `document_type` | Chuỗi | `policy` | Phân loại nội dung |
| `version` | Số nguyên | `4` | Chọn phiên bản tài liệu |
| `published` | Boolean | `true` | Loại tài liệu chưa phát hành |
| `effective_from_ms` | Số nguyên | `1767225600000` | Thời điểm bắt đầu hiệu lực theo epoch milliseconds |
| `language` | Chuỗi | `vi` | Chọn ngôn ngữ |
| `classification` | Chuỗi | `internal` | Phân loại dữ liệu |
| `chunk_index` | Số nguyên | `3` | Vị trí chunk trong tài liệu |

Tên trường nên ổn định, dễ hiểu và nhất quán. Tránh cùng một ý nghĩa nhưng lúc ghi dùng `tenantId`, lúc lọc dùng `tenant_id`. Hãy chọn một quy ước đặt tên và áp dụng xuyên suốt. Giá trị enum cũng cần được chuẩn hóa, ví dụ luôn dùng `published`, `draft`, `archived` thay vì trộn `Published`, `PUBLISHED` và `public` cho cùng một trạng thái.

Chỉ đưa vào metadata những trường phục vụ lọc, định tuyến, hiển thị nguồn hoặc kiểm toán. Không sao chép toàn bộ hồ sơ người dùng hay dữ liệu nhạy cảm vào metadata nếu ứng dụng không cần chúng. Metadata thường được lưu cùng vector và có thể xuất hiện trong log hoặc kết quả truy xuất; vì vậy cần áp dụng nguyên tắc tối thiểu hóa dữ liệu.

## 4. Gắn metadata có kiểu trong Spring AI

Ví dụ sau tạo một `Document` với metadata là các giá trị chuỗi, số nguyên và boolean. Thời điểm được chuyển thành epoch milliseconds trước khi đưa vào metadata để tránh phụ thuộc vào cách backend serialize một object `Instant`.

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Instant effectiveFrom = Instant.parse("2026-01-01T00:00:00Z");

Map<String, Object> metadata = Map.of(
    "tenant_id", "tenant-42",
    "source_id", "policy-refund-v4",
    "document_type", "policy",
    "version", 4,
    "published", true,
    "effective_from_ms", effectiveFrom.toEpochMilli(),
    "language", "vi",
    "classification", "internal",
    "chunk_index", 3
);

Document document = Document.builder()
    .id("policy-refund-v4#chunk-003")
    .text("Khách hàng có thể yêu cầu hoàn tiền theo các điều kiện...")
    .metadata(metadata)
    .build();

vectorStore.add(List.of(document));
```

Khi tìm kiếm, biểu thức lọc phải dùng đúng tên trường, kiểu và cú pháp mà phiên bản Spring AI cùng backend hỗ trợ. Ví dụ minh họa sau giới hạn tìm kiếm vào tài liệu đã phát hành của một tenant và một phiên bản tối thiểu:

```java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("Điều kiện hoàn tiền cho khách hàng là gì?")
    .topK(8)
    .filterExpression(
        "tenant_id == 'tenant-42' && published == true && version >= 3"
    )
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

Đây là ví dụ về cách truyền filter expression ở tầng Spring AI. Cú pháp biểu thức, toán tử được hỗ trợ và khả năng lọc theo từng kiểu dữ liệu vẫn phụ thuộc phiên bản thư viện và vector store cụ thể. Trước khi đưa vào ứng dụng, hãy đối chiếu adapter backend đang sử dụng và kiểm tra bằng truy vấn tích hợp thực tế.

Một nguyên tắc quan trọng là cùng một trường phải được ghi và lọc bằng cùng một kiểu. Nếu `version` được ghi là số nguyên, đừng tạo điều kiện lọc với giá trị chuỗi. Nếu `published` được ghi là boolean, đừng so sánh nó với chuỗi. Nếu backend có quy tắc đặt tên hoặc giới hạn độ dài key, hãy đưa các quy tắc đó vào hợp đồng metadata.

## 5. Backend quyết định giới hạn lưu trữ và lọc

`VectorStore` tạo ra một abstraction thống nhất để ứng dụng làm việc với nhiều backend, nhưng abstraction không xóa bỏ khác biệt của hệ quản trị bên dưới. Adapter phải chuyển metadata và filter expression sang cấu trúc mà backend hiểu được.

| Nhóm backend | Cách metadata thường được lưu | Các khác biệt cần xác minh |
|---|---|---|
| Cơ sở dữ liệu quan hệ có vector extension | Cột JSON/JSONB hoặc các cột metadata riêng, bên cạnh vector và nội dung | Ép kiểu khi so sánh, toán tử JSON, chỉ mục cho key thường lọc, xử lý giá trị thiếu |
| Vector database chuyên dụng | Payload hoặc thuộc tính metadata gắn với vector | Kiểu scalar được chấp nhận, giới hạn key/value, toán tử, lọc mảng và nested field |
| Dịch vụ vector được quản lý | Metadata theo schema hoặc quy tắc của dịch vụ | Kiểu được phép, giới hạn kích thước, cú pháp filter và hành vi khi field không tồn tại |

Không nên suy ra rằng backend hỗ trợ một kiểu chỉ vì `Map<String, Object>` chấp nhận kiểu đó. Một số backend chỉ hỗ trợ scalar đơn giản; một số hỗ trợ mảng hoặc object lồng nhau nhưng có cú pháp lọc riêng; một số yêu cầu khai báo hoặc lập chỉ mục trường trước khi lọc hiệu quả. Khả năng lọc `null`, so sánh chuỗi, phân biệt hoa thường và toán tử `IN` cũng có thể khác nhau.

Với mỗi backend, cần kiểm tra ít nhất bốn câu hỏi:

1. Những kiểu dữ liệu nào được lưu và đọc lại mà không bị chuyển đổi ngoài ý muốn?
2. Những toán tử nào áp dụng được cho từng kiểu: bằng, khác, lớn hơn, nhỏ hơn, thuộc tập giá trị hoặc kết hợp điều kiện?
3. Bộ lọc được thực thi trước hay sau tìm kiếm vector, và điều đó ảnh hưởng thế nào đến `topK` cùng số kết quả trả về?
4. Những trường nào cần index hoặc cấu hình riêng để truy vấn không trở thành nút thắt hiệu năng?

Ví dụ, nếu backend lưu `version` trong JSON dưới dạng chuỗi, điều kiện `version >= 3` có thể không được hỗ trợ hoặc có thể mang ý nghĩa so sánh chuỗi. Cách khắc phục là sửa bước ingest để lưu kiểu số đúng, sau đó cập nhật lại các vector đã tồn tại. Chỉ đổi kiểu trong code truy vấn không thể tự sửa dữ liệu cũ.

## 6. Metadata phải được giữ đúng qua bước chia chunk

Một tài liệu nguồn thường được chia thành nhiều chunk để tăng khả năng truy xuất. Các thuộc tính dùng để giới hạn phạm vi phải được sao chép chính xác sang mọi chunk liên quan. Nếu tài liệu thuộc `tenant-42` nhưng chunk bị thiếu `tenant_id`, bộ lọc theo tenant có thể bỏ sót chunk hoặc khiến ứng dụng phải xử lý fallback không an toàn.

Nên phân biệt hai nhóm trường:

- **Metadata kế thừa từ tài liệu:** `tenant_id`, `source_id`, `document_type`, `version`, `published`, `language`, `classification` và thời điểm hiệu lực.
- **Metadata phát sinh ở cấp chunk:** `chunk_index`, `page_number`, `section_id`, vị trí bắt đầu/kết thúc hoặc định danh chunk.

Khi dùng reader và splitter của Spring AI, hãy kiểm tra cách thành phần đó truyền metadata từ `Document` gốc sang các `Document` con. Nếu hành vi của splitter hoặc bước xử lý tùy chỉnh không bảo đảm các trường cần thiết được giữ lại, hãy bổ sung metadata một cách tường minh trước khi ghi vào `VectorStore`. Tránh tự tạo lại metadata từ nội dung chunk bằng suy đoán của mô hình.

Định danh chunk nên ổn định và có thể truy ngược về tài liệu nguồn. Ví dụ, `policy-refund-v4#chunk-003` thể hiện nguồn và vị trí chunk. Nếu nội dung hoặc cách chia chunk thay đổi, cần có chiến lược tạo lại ID và loại bỏ các chunk cũ để tránh truy xuất đồng thời hai bản nội dung khác nhau.

## 7. Dùng filter đúng cách và bảo vệ phạm vi dữ liệu

Metadata filter có thể hỗ trợ giới hạn truy xuất, nhưng điều kiện bảo mật phải được tạo từ ngữ cảnh đã xác thực ở phía máy chủ. Ví dụ, `tenant_id` phải lấy từ danh tính hoặc phiên làm việc đã được xác minh, không lấy trực tiếp từ tham số mà người dùng tự gửi rồi tin rằng giá trị đó là hợp lệ.

Một luồng truy xuất an toàn thường thực hiện các bước sau:

1. Xác thực người dùng và xác định tenant, nhóm hoặc phạm vi tài liệu mà họ được phép đọc.
2. Xây dựng điều kiện lọc từ quyền đã xác minh, kết hợp với điều kiện nghiệp vụ như `published == true`.
3. Chỉ cho phép các metadata key và toán tử nằm trong danh sách được ứng dụng hỗ trợ.
4. Thực thi truy xuất bằng filter ở backend, sau đó kiểm tra kết quả và chỉ đưa tài liệu hợp lệ vào prompt.
5. Ghi nhận thông tin kiểm toán cần thiết mà không đưa nội dung nhạy cảm vào log một cách không cần thiết.

Không ghép trực tiếp chuỗi filter từ đầu vào tùy ý của người dùng. Nếu biểu thức lọc được tạo động, hãy dùng API biểu thức có kiểu nếu phiên bản Spring AI hỗ trợ; nếu phải tạo chuỗi, cần kiểm tra key, toán tử và escape giá trị theo đúng grammar của backend. Việc chỉ loại bỏ một vài ký tự nguy hiểm không phải là cơ chế kiểm soát đầy đủ.

Với dữ liệu nhiều tenant, điều kiện tenant phải được áp dụng cho mọi đường truy xuất, bao gồm truy vấn thông thường, truy vấn dự phòng và các nhánh tìm kiếm kết hợp. Nếu backend không bảo đảm bộ lọc được áp dụng đúng trước khi dữ liệu có thể lộ ra, cần có lớp kiểm soát bổ sung ở service và đánh giá lại lựa chọn backend. Không đưa toàn bộ kết quả của tenant khác vào prompt rồi yêu cầu LLM tự bỏ qua chúng.

## 8. Thay đổi schema metadata cần có kế hoạch

Giả sử phiên bản đầu lưu `version` dưới dạng chuỗi, sau đó phiên bản mới chuyển sang số nguyên để hỗ trợ so sánh khoảng. Trong giai đoạn chuyển đổi, dữ liệu cũ và mới có thể cùng tồn tại. Một filter dùng kiểu số có thể không tìm thấy các bản ghi cũ; filter dùng chuỗi lại không thể áp dụng chính xác cho dữ liệu mới.

Vì vậy, hãy coi metadata schema là một hợp đồng dữ liệu có phiên bản. Có thể thêm trường `metadata_schema_version` để nhận biết cách diễn giải metadata, đồng thời lập kế hoạch chuyển đổi gồm:

1. Xác định trường thay đổi, kiểu cũ, kiểu mới và những filter bị ảnh hưởng.
2. Cập nhật pipeline ingest để ghi theo schema mới và kiểm tra dữ liệu đầu vào.
3. Backfill hoặc nạp lại tài liệu để mọi chunk có kiểu mới thống nhất.
4. Trong thời gian chuyển đổi, nếu phải hỗ trợ cả hai schema, tạo logic tương thích có thời hạn và kiểm thử riêng từng nhánh.
5. Chuyển filter sang schema mới, xác nhận không còn bản ghi cũ rồi loại bỏ logic tương thích.

Không đổi kiểu dữ liệu một cách âm thầm khi ghi mới trong khi dữ liệu cũ vẫn còn trong vector store. Nếu không thể cập nhật metadata tại chỗ một cách tin cậy, việc xóa và nạp lại tập tài liệu bị ảnh hưởng thường dễ kiểm soát hơn, miễn là quy trình có thể khôi phục và không làm mất nguồn dữ liệu gốc.

## 9. Kiểm thử metadata từ lúc ghi đến lúc truy xuất

Kiểm tra kiểu dữ liệu chỉ ở unit test của hàm tạo `Map` là chưa đủ. Lỗi thường xuất hiện ở bước serialize, adapter hoặc lúc backend diễn giải filter. Cần có kiểm thử tích hợp với đúng loại vector store được triển khai.

Một bộ kiểm thử tối thiểu nên bao gồm:

| Trường hợp | Dữ liệu chuẩn bị | Kết quả cần xác nhận |
|---|---|---|
| So khớp chuỗi | `tenant_id = "tenant-42"` | Chỉ trả về tài liệu của tenant tương ứng |
| So sánh số | `version = 4` và `version = 10` | Điều kiện `version >= 5` chỉ khớp bản ghi có giá trị số từ 5 trở lên |
| So khớp boolean | `published = true/false` | Giá trị boolean được phân biệt với chuỗi cùng cách viết |
| Lọc thời gian | Hai thời điểm epoch khác nhau | Điều kiện trước/sau mốc thời gian trả về đúng phạm vi |
| Trường thiếu | Một tài liệu không có `language` | Hành vi của backend được xác định và không tạo kết quả bất ngờ |
| Metadata sau chia chunk | Nhiều chunk từ một tài liệu | Mỗi chunk giữ đủ trường phạm vi và có vị trí riêng |
| Cách ly tenant | Hai tenant có nội dung gần giống nhau | Truy vấn của tenant này không trả về chunk của tenant kia |
| Thay đổi schema | Dữ liệu cũ và mới | Bộ chuyển đổi hoặc quy trình re-index cho kết quả dự kiến |

Ví dụ kiểm thử tích hợp có thể tạo một tập tài liệu nhỏ, ghi vào vector store thử nghiệm rồi truy vấn bằng filter expression:

```java
@Test
void filtersUseTheStoredMetadataTypes() {
    vectorStore.add(List.of(
        document("doc-v2", "tenant-42", 2, true),
        document("doc-v4", "tenant-42", 4, true),
        document("doc-v10", "tenant-42", 10, true),
        document("doc-other", "tenant-99", 10, true)
    ));

    SearchRequest request = SearchRequest.builder()
        .query("nội dung kiểm thử")
        .topK(10)
        .filterExpression(
            "tenant_id == 'tenant-42' && published == true && version >= 4"
        )
        .build();

    List<Document> results = vectorStore.similaritySearch(request);

    // Xác nhận doc-v4 và doc-v10 được phép xuất hiện;
    // doc-v2 và doc-other không được xuất hiện.
}
```

Hàm `document(...)` trong ví dụ là helper kiểm thử tạo `Document` với `tenant_id` kiểu chuỗi, `version` kiểu số nguyên và `published` kiểu boolean. Tùy backend, kết quả similarity có thể phụ thuộc nội dung và ngưỡng tương đồng; vì vậy dữ liệu kiểm thử cần được thiết kế sao cho các tài liệu mong đợi có thể được truy xuất, đồng thời assertion phải kiểm tra tập ID và điều kiện lọc. Với kiểm thử phân quyền, hãy xác nhận cả trường hợp không có kết quả và trường hợp dữ liệu tương tự tồn tại ở tenant khác.

Ngoài tính đúng, hãy đo thời gian truy vấn và số lượng kết quả khi kết hợp filter với vector search. Một filter đúng nhưng không có index hoặc buộc backend quét quá nhiều metadata vẫn có thể làm pipeline chậm. Theo dõi tỷ lệ truy xuất không đủ kết quả sau lọc để điều chỉnh `topK`, chiến lược tìm kiếm hoặc cấu trúc index.

## 10. Những lỗi thường gặp

- **Lưu mọi giá trị thành chuỗi:** làm mất ý nghĩa số và boolean, khiến toán tử so sánh không hoạt động như dự kiến.
- **Dùng cùng key cho nhiều kiểu:** ví dụ `version` lúc là `"4"`, lúc là `4`; backend và ứng dụng không còn một hợp đồng rõ ràng.
- **Dùng object Java chưa chuẩn hóa:** truyền `Instant`, enum, UUID hoặc object tùy chỉnh mà chưa biết cách serialize của adapter.
- **Đưa metadata phức tạp vào mọi chunk:** làm tăng dung lượng, khó lập chỉ mục và có thể vượt giới hạn backend.
- **Quên kế thừa metadata khi chia chunk:** chunk thiếu tenant hoặc trạng thái xuất bản sẽ không được lọc đúng.
- **Tự tạo filter từ đầu vào người dùng:** có thể mở đường cho truy vấn ngoài phạm vi hoặc lỗi cú pháp.
- **Đổi schema nhưng không re-index:** dữ liệu cũ tiếp tục mang kiểu trước đó, dẫn tới kết quả không nhất quán.
- **Coi filter là toàn bộ cơ chế phân quyền:** quyền phải được xác thực và áp dụng ở service; filter là một phần thực thi phạm vi truy xuất.

## 11. Quy trình áp dụng trong dự án Spring AI

Khi bổ sung một trường metadata mới, hãy đi theo quy trình sau:

1. Xác định câu hỏi nghiệp vụ cần lọc và lý do trường đó cần tồn tại.
2. Chọn kiểu dữ liệu theo ý nghĩa: chuỗi cho định danh/nhãn, số cho đại lượng có thứ tự, boolean cho cờ, thời gian theo biểu diễn backend hỗ trợ.
3. Kiểm tra tài liệu của vector store đang dùng về kiểu dữ liệu, toán tử, giới hạn và indexing.
4. Cập nhật một hợp đồng metadata dùng chung cho ingest và query; chuẩn hóa giá trị tại ranh giới hệ thống.
5. Đảm bảo reader, splitter và các bước làm giàu dữ liệu giữ metadata cần thiết trên từng chunk.
6. Kiểm thử round-trip và filter bằng backend thật, bao gồm dữ liệu thiếu trường và nhiều tenant.
7. Nếu thay đổi kiểu của trường đã tồn tại, lập kế hoạch chuyển đổi và re-index dữ liệu cũ.
8. Theo dõi độ chính xác, độ trễ, số kết quả và lỗi filter trong pipeline vận hành.

Giữ kiểu dữ liệu metadata nhất quán giúp Spring AI chuyển yêu cầu lọc thành truy vấn mà backend có thể hiểu đúng. Điều đó cải thiện độ chính xác truy xuất, hỗ trợ cách ly dữ liệu và giúp pipeline RAG dễ quan sát, đánh giá và vận hành hơn.

## 12. Tự kiểm tra

1. Vì sao `version = 10` lưu dưới dạng số nguyên có ý nghĩa khác với `version = "10"` khi lọc `version >= 3`?
2. Những metadata nào cần được kế thừa từ tài liệu gốc sang mọi chunk để bảo đảm cách ly tenant?
3. Vì sao cần kiểm thử filter bằng đúng vector store backend thay vì chỉ kiểm tra `Map<String, Object>` trong Java?
4. Khi đổi kiểu một trường metadata đã được lưu trong vector store, cần xử lý dữ liệu cũ như thế nào?
5. Vì sao `tenant_id` phải được lấy từ ngữ cảnh đã xác thực ở phía máy chủ thay vì tin vào filter do người dùng gửi lên?
