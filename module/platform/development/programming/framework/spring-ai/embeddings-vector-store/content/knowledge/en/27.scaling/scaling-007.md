# Rà soát thay đổi API, starter, cấu hình và dữ liệu khi nâng cấp Spring AI

Nâng cấp Spring AI có thể ảnh hưởng đồng thời đến mã nguồn, dependency, cơ chế tự cấu hình của Spring Boot và dữ liệu vector đã lưu. Một dự án có thể biên dịch thành công sau khi đổi phiên bản nhưng vẫn truy xuất sai vì embedding model thay đổi, filter metadata có hành vi khác, dimension không còn khớp hoặc vector store được khởi tạo với schema mới. Vì vậy, cần xem nâng cấp là một thay đổi của toàn bộ pipeline embedding và retrieval.

Spring AI cung cấp các abstraction như `EmbeddingModel`, `Document` và `VectorStore` để ứng dụng làm việc với nhiều nhà cung cấp model và vector database. Các abstraction này giúp giảm phụ thuộc vào backend cụ thể, nhưng không loại bỏ khác biệt giữa các phiên bản thư viện, starter và từng triển khai vector store. Khi nâng cấp, nhóm phát triển cần xác định rõ phiên bản nguồn và phiên bản đích, rà soát release notes theo từng bước, kiểm tra cấu hình thực tế và đánh giá khả năng tương thích của dữ liệu trước khi chuyển traffic.

## 1. Xác định phạm vi nâng cấp

Trước khi sửa dependency, hãy lập bản kiểm kê hệ thống đang chạy. Phạm vi tối thiểu gồm:

| Nhóm | Thông tin cần ghi nhận | Vì sao cần kiểm tra |
|---|---|---|
| Nền tảng | Java, Spring Boot, Spring Framework, Spring AI hiện tại | Xác định ma trận tương thích và phiên bản có thể nâng cấp |
| Dependency | BOM, starter, module Spring AI được khai báo trực tiếp hoặc kéo theo | Phát hiện dependency cũ, trùng phiên bản hoặc artifact đã đổi tên |
| API | Các class, method, builder, enum và package đang được sử dụng | Tìm API bị xóa, đổi chữ ký hoặc đánh dấu deprecated |
| Tự cấu hình | Bean do starter tạo, điều kiện auto-configuration, property namespace | Tránh thiếu bean hoặc cấu hình không còn được bind |
| Model | Nhà cung cấp, model ID, dimension, token limit, endpoint | Đảm bảo embedding/query dùng cùng không gian vector tương thích |
| Vector store | Backend, schema, dimension, metric, index và metadata | Đánh giá khả năng đọc dữ liệu cũ và yêu cầu reindex |
| Vận hành | Timeout, retry, pool, metrics, tracing, health indicator | Phát hiện thay đổi hành vi khi chạy production |

Hãy ghi lại dependency tree và cấu hình đã được bind ở runtime. File cấu hình trong repository chưa chắc phản ánh cấu hình cuối cùng vì biến môi trường, profile, secret manager hoặc tham số triển khai có thể ghi đè giá trị mặc định.

Một bảng so sánh phiên bản giúp kiểm soát quyết định:

| Thành phần | Phiên bản hiện tại | Phiên bản đích | Nguồn xác minh |
|---|---|---|---|
| Java | Giá trị đang dùng | Giá trị yêu cầu | Ma trận tương thích của Spring Boot và Spring AI |
| Spring Boot | Giá trị đang dùng | Giá trị yêu cầu | Release notes và dependency management |
| Spring AI BOM | Giá trị đang dùng | Giá trị đích | Spring AI release notes |
| Model starter | Artifact hiện tại | Artifact đích | Danh mục starter của phiên bản đích |
| Vector store starter | Artifact hiện tại | Artifact đích | Tài liệu backend và phiên bản đích |
| Database extension/schema | Schema hiện tại | Schema đích | Migration guide của backend |

Không nên nhảy qua nhiều phiên bản lớn mà không đọc các thay đổi trung gian. Nếu dự án đang dùng bản milestone hoặc snapshot, cần kiểm tra các thay đổi từ bản thử nghiệm đến bản phát hành ổn định. Với mỗi bước, ghi lại thay đổi có ảnh hưởng đến ứng dụng và cách kiểm chứng.

## 2. Kiểm tra BOM và starter

### 2.1. Quản lý phiên bản Spring AI tập trung bằng BOM

Các module Spring AI cần được quản lý theo cùng một dòng phiên bản. BOM giúp tránh trường hợp `spring-ai-core`, model integration và vector store integration được resolve ở những phiên bản không đồng bộ.

Ví dụ Maven minh họa cách import BOM và khai báo starter theo phiên bản đích:

```xml
<!-- spring-ai.version được khai báo tại parent POM hoặc profile triển khai -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
```

Tên artifact ở ví dụ phản ánh quy ước starter của dòng Spring AI GA hiện đại; cần đối chiếu chính xác catalog của phiên bản đích trước khi áp dụng. Không gán một phiên bản tùy ý cho từng module nếu BOM đã quản lý phiên bản đó. Trong dự án Gradle, dùng platform tương ứng để áp dụng cùng nguyên tắc quản lý tập trung.

### 2.2. Rà soát thay đổi tên artifact

Qua các giai đoạn phát triển, cách đóng gói starter có thể thay đổi. Dự án cũ có thể đang dùng artifact tích hợp theo tên module hoặc starter có hậu tố cũ, trong khi phiên bản mới chuyển sang quy ước starter thống nhất. Khi thay dependency:

1. Xác định artifact đang được khai báo trực tiếp và artifact được kéo theo gián tiếp.
2. Tìm artifact thay thế trong tài liệu của đúng phiên bản đích.
3. Kiểm tra starter mới đã cung cấp dependency nào để tránh khai báo trùng.
4. Loại bỏ module cũ sau khi xác nhận không còn code hoặc cấu hình phụ thuộc riêng vào nó.
5. Kiểm tra dependency tree để phát hiện hai phiên bản của cùng một module.

Không chỉ đổi tên dependency cho đến khi build chạy được. Một starter mới có thể thay đổi tập auto-configuration, điều kiện tạo bean và tên property. Cần kiểm tra ứng dụng khởi động trong từng profile và xác nhận đúng model/vector store được tạo.

### 2.3. Tránh trộn BOM và phiên bản độc lập

Một số thư viện bổ trợ như driver database, SDK của nhà cung cấp model hoặc thư viện quan sát có thể có chu kỳ phát hành riêng. Hãy xác định module nào do Spring AI BOM quản lý và module nào cần quản lý độc lập. Không ép phiên bản transitive bằng exclusion hoặc dependency override nếu chưa hiểu tác động đến API mà Spring AI đang sử dụng.

Sau khi đổi BOM/starter, lưu dependency tree trước và sau nâng cấp. Tập trung kiểm tra các module `org.springframework.ai`, Spring Boot autoconfigure, client HTTP, SDK nhà cung cấp model, JDBC/driver và thư viện metrics. Nếu có nhiều BOM cùng quản lý một dependency, cần xác định thứ tự ưu tiên và phiên bản cuối cùng được resolve.

## 3. Rà soát API Java và cách tích hợp

### 3.1. Tìm API bị xóa, đổi package hoặc đổi chữ ký

API thay đổi có thể xuất hiện ở nhiều lớp:

- Package và tên class: import cũ không còn tồn tại hoặc class được chuyển module.
- Method: tham số, kiểu trả về, overload hoặc generic thay đổi.
- Builder: tên method, kiểu cấu hình hoặc giá trị mặc định thay đổi.
- Enum và hằng số: giá trị cũ bị đổi tên hoặc loại bỏ.
- Exception: loại exception, thời điểm ném hoặc cách bọc lỗi thay đổi.
- Lifecycle: bean được tạo tự động, khởi tạo muộn hoặc đóng tài nguyên theo cách khác.
- Async/streaming: kiểu trả về và cơ chế quản lý subscription thay đổi.

Tìm toàn bộ import `org.springframework.ai` và các API Spring AI được gọi trực tiếp. Bật compiler warnings cho API deprecated nếu dự án đang hỗ trợ. Với mỗi API deprecated, ghi nhận API thay thế, thời điểm cần chuyển đổi và test chứng minh hành vi mới tương đương.

### 3.2. Kiểm tra các abstraction chính của pipeline

Trong module embeddings/vector store, các điểm tích hợp quan trọng gồm:

| API/abstraction | Câu hỏi khi nâng cấp |
|---|---|
| `EmbeddingModel` | Cách chọn model, embed văn bản/tài liệu, batch và trả dimension có thay đổi không? |
| `Document` | Cách tạo document, truy cập text và metadata có thay đổi không? |
| `VectorStore` | Các method add, delete, similarity search và filter có giữ semantics không? |
| `SearchRequest` | Builder, topK, similarity threshold và filter expression có đổi không? |
| `Filter.Expression` | Toán tử, kiểu literal, cú pháp và mapping sang backend có thay đổi không? |
| Advisor/RAG integration | Cách truyền retrieved documents và metadata có thay đổi không? |

Ví dụ một service sử dụng abstraction truy vấn phổ biến:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(5)
                .build();
        return vectorStore.similaritySearch(request);
    }
}
```

Đây là ví dụ về luồng gọi ở tầng ứng dụng; chữ ký cụ thể phải được xác nhận với phiên bản đích. Khi nâng cấp, không chỉ sửa import hoặc method để code biên dịch. Cần xác minh kết quả trả về, thứ tự tài liệu, ngưỡng tương đồng, filter và xử lý trường hợp không có kết quả.

### 3.3. Kiểm tra semantics, không chỉ kiểm tra chữ ký

Hai phiên bản có thể giữ nguyên tên method nhưng thay đổi hành vi mặc định. Những điểm cần so sánh gồm:

- Giá trị mặc định của `topK`, similarity threshold hoặc filter.
- Đơn vị và chiều của điểm similarity/distance.
- Cách xử lý metadata null, kiểu số, chuỗi, ngày tháng và collection.
- Cách phân trang, giới hạn batch và retry.
- Cách tạo embedding cho query so với document.
- Thời điểm phát hiện lỗi cấu hình: lúc khởi động hay lúc gọi API.

Đặc biệt, không giả định score từ hai backend hoặc hai phiên bản có cùng chiều so sánh. Một backend có thể biểu diễn similarity càng cao càng tốt, trong khi backend khác trả distance càng thấp càng tốt. Nếu ứng dụng tự sắp xếp hoặc lọc theo score, hãy kiểm tra lại logic đó bằng test có kết quả mong đợi.

## 4. Rà soát auto-configuration và cấu hình runtime

### 4.1. Kiểm tra bean do starter tạo

Starter có thể tự cấu hình `EmbeddingModel`, `VectorStore`, client HTTP và các bean hỗ trợ. Khi nâng cấp, điều kiện auto-configuration có thể thay đổi theo classpath, property hoặc bean do ứng dụng tự khai báo.

Hãy xác nhận:

- Ứng dụng có đúng một bean mặc định cho từng vai trò cần thiết, hoặc có qualifier rõ ràng nếu dùng nhiều model/store.
- Bean tùy chỉnh có thực sự khiến auto-configuration mặc định lùi lại theo cơ chế của phiên bản đích.
- Không có client hoặc connection pool được tạo hai lần ngoài ý muốn.
- Các profile dev/test/prod đều khởi tạo đúng provider và vector store.
- Health indicator phản ánh đúng khả năng kết nối của các dịch vụ phụ thuộc.

Nếu có nhiều embedding model, không dựa vào thứ tự bean để chọn model. Dùng qualifier hoặc một registry tường minh để gắn model với từng pipeline/generation. Điều này đặc biệt quan trọng khi ứng dụng chạy song song hai thế hệ index trong quá trình re-embedding.

### 4.2. So sánh property namespace và giá trị mặc định

Property có thể đổi prefix, tên trường, kiểu dữ liệu hoặc giá trị mặc định. Lập bảng ánh xạ giữa cấu hình cũ và mới:

| Nhóm cấu hình | Cần đối chiếu |
|---|---|
| Model provider | API key, base URL, model ID, organization/project nếu có |
| Embedding | Model, dimension, batch size, timeout, retry và giới hạn đầu vào |
| Vector store | JDBC/endpoint, schema, table/collection, initialize schema, dimension |
| Search | Metric, index type, topK, threshold và filter expression |
| HTTP client | Connect/read timeout, proxy, TLS, connection pool |
| Observability | Metrics, tracing, log level, health check và tag |

Ví dụ cấu hình minh họa cho một ứng dụng dùng provider OpenAI và PGvector:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: ${EMBEDDING_MODEL}
    vectorstore:
      pgvector:
        initialize-schema: false
```

Tên property và vị trí cấu hình có thể thay đổi theo phiên bản và starter cụ thể. Đối chiếu metadata cấu hình của đúng phiên bản đích thay vì sao chép nguyên YAML cũ. Secret phải được cấp qua secret manager hoặc biến môi trường; không commit khóa API vào repository.

Đặc biệt kiểm tra property khởi tạo schema. Nếu môi trường production đã có migration SQL riêng, việc bật tự khởi tạo schema có thể dẫn đến thay đổi ngoài dự kiến. Cần xác định rõ ai chịu trách nhiệm tạo extension, bảng, index và cột vector.

### 4.3. Kiểm tra binding và cấu hình hiệu lực

Sau khi khởi động ứng dụng, xác nhận property đã được bind vào bean đúng. Có thể dùng cấu hình diagnostics hoặc endpoint cấu hình được bảo vệ trong môi trường phát triển. Không xuất giá trị secret ra log hoặc báo cáo. So sánh cấu hình hiệu lực giữa môi trường hiện tại và môi trường sau nâng cấp, tập trung vào các giá trị có ảnh hưởng đến dữ liệu và truy xuất.

## 5. Đánh giá tương thích của embedding và dữ liệu vector

Đây là phần có rủi ro cao nhất vì dependency có thể nâng cấp thành công nhưng dữ liệu cũ không còn phù hợp với pipeline mới.

### 5.1. Dimension không phải là tiêu chí tương thích duy nhất

Mỗi embedding model tạo vector trong một không gian biểu diễn riêng. Hai model có thể cùng trả vector 1.024 chiều nhưng tọa độ không có cùng ý nghĩa. Không trộn vector từ hai model trong cùng một index chỉ dựa trên việc dimension bằng nhau.

Khi thay đổi provider, model ID, phiên bản model hoặc cách tiền xử lý, cần xác định liệu vector cũ có còn tương thích với vector query mới hay không. Nếu không có cam kết tương thích rõ ràng, hãy coi đó là thay đổi cần re-embedding toàn bộ dữ liệu liên quan.

Ghi nhận ít nhất các thông tin sau cho từng thế hệ dữ liệu:

- Provider và model ID chính xác.
- Dimension thực tế từ kết quả embedding.
- Phiên bản pipeline chuẩn hóa văn bản và chunking.
- Metric khoảng cách và quy tắc chuẩn hóa vector.
- Phiên bản schema metadata và quy tắc filter.
- Thời điểm hoặc phiên bản dữ liệu nguồn đã được embedding.

### 5.2. Kiểm tra schema của PGvector và backend khác

Với PGvector, cần kiểm tra extension, bảng, kiểu cột vector, dimension, index và operator class. Nếu dimension thay đổi, cột vector hiện tại có thể không lưu được vector mới. Nếu metric thay đổi, index hoặc operator class có thể không còn phù hợp. Metadata filter cũng có thể phụ thuộc kiểu cột JSON/JSONB, index phụ trợ và cách backend chuyển biểu thức filter thành SQL.

Với backend khác, kiểm tra dimension cố định của collection, distance metric, tên namespace, payload schema, filter operators và giới hạn batch. Đừng cho rằng API `VectorStore` thống nhất đồng nghĩa schema backend tự động được nâng cấp tương thích.

Một bảng kiểm tra dữ liệu trước khi cutover:

| Hạng mục | Cách xác minh | Kết quả mong đợi |
|---|---|---|
| Dimension | Đọc cấu hình và kiểm tra vector mẫu | Khớp dimension của model và schema |
| Model provenance | Đối chiếu manifest/index metadata | Tất cả vector thuộc đúng model/generation |
| Metric | Kiểm tra cấu hình index và query | Query dùng đúng metric và semantics score |
| Metadata | Truy vấn mẫu theo từng filter | Không mất trường hoặc đổi kiểu ngoài dự kiến |
| Tenant scope | Chạy truy vấn với nhiều tenant | Không trả dữ liệu ngoài phạm vi |
| Số lượng | Đối chiếu tài liệu, chunk và vector | Sai lệch nằm trong ngưỡng giải thích được |
| Nội dung | So sánh checksum hoặc mẫu tài liệu | Nội dung và phiên bản đúng nguồn |

### 5.3. Quyết định có cần re-embedding hay không

| Thay đổi | Khả năng cần re-embedding | Hướng xử lý |
|---|---|---|
| Chỉ nâng cấp thư viện, giữ nguyên model và pipeline | Có thể không | Kiểm tra API, schema và truy xuất bằng dữ liệu hiện có |
| Đổi model hoặc provider | Thường có | Tạo index mới và embedding lại từ nguồn chuẩn |
| Đổi dimension | Có | Tạo schema/index mới tương ứng với dimension đích |
| Đổi chunk size hoặc overlap | Có | Tạo lại chunk và vector; loại bỏ chunk cũ theo generation |
| Đổi metadata schema | Tùy phạm vi | Backfill metadata hoặc tạo generation mới nếu filter/ACL bị ảnh hưởng |
| Đổi metric hoặc index type | Không nhất thiết | Đánh giá khả năng rebuild index mà không cần tính lại embedding |
| Đổi parser/chuẩn hóa văn bản | Thường có | Xử lý lại tài liệu từ nguồn gốc và tạo vector mới |

Quyết định cuối cùng phụ thuộc backend và mức độ thay đổi. Nếu chỉ đổi cấu trúc index nhưng vector vẫn giữ nguyên, có thể chỉ cần rebuild index. Nếu nội dung chunk hoặc embedding model thay đổi, cần tạo lại vector. Hãy tách hai loại công việc này trong kế hoạch để ước lượng thời gian và chi phí chính xác.

## 6. Lập kế hoạch nâng cấp dữ liệu an toàn

### 6.1. Dùng generation hoặc namespace mới

Khi cần re-embedding hoặc thay đổi schema không tương thích, tạo index mới bên cạnh index hiện tại. Manifest của generation mới nên lưu phiên bản Spring AI, model, dimension, chunking, metadata schema và vị trí snapshot nguồn. Ứng dụng tiếp tục truy vấn generation cũ trong khi nạp và kiểm tra generation mới.

Không ghi vector mới vào index cũ chỉ vì thao tác add vẫn chạy được. Cùng một bảng có thể chấp nhận dữ liệu ở cấp kiểu dữ liệu nhưng retrieval vẫn sai do khác embedding space hoặc metadata semantics.

### 6.2. Đồng bộ dữ liệu thay đổi trong lúc backfill

Chốt snapshot nguồn tại watermark `W0`, sau đó lưu hoặc phát lại mọi thay đổi sau mốc đó bằng outbox/CDC. Backfill snapshot theo batch, ghi vector với ID xác định và checkpoint sau khi backend xác nhận ghi. Sau đó áp dụng upsert/delete theo phiên bản nguồn để tránh sự kiện cũ ghi đè dữ liệu mới.

Nếu tài liệu bị xóa trong khi backfill, cần tombstone để xóa vector vừa được nạp từ snapshot. Nếu chunking thay đổi, phải loại bỏ các chunk cũ trong generation mới khi cập nhật tài liệu. Không dựa vào việc ghép chuỗi ID để suy ra các chunk liên quan nếu quan hệ đó không được lưu chính thức.

### 6.3. So sánh trước khi chuyển truy vấn

Chạy cùng tập truy vấn đánh giá trên hai thế hệ bằng embedding query phù hợp với từng thế hệ. So sánh Recall@K, mức độ liên quan, tỷ lệ kết quả rỗng, latency p95/p99, chi phí và hành vi filter. Với dữ liệu đa tenant, kiểm thử cả tenant lớn, tenant nhỏ và các quyền truy cập khác nhau.

Chỉ chuyển con trỏ active khi snapshot đầy đủ, event lag nằm trong ngưỡng, schema đúng, kiểm tra phân quyền đạt và chỉ số retrieval đạt yêu cầu. Dùng shadow query hoặc canary để quan sát trước khi chuyển toàn bộ traffic.

## 7. Kiểm thử sau khi nâng cấp

Kiểm thử cần bao phủ cả compile-time, startup-time, integration-time và hành vi dữ liệu.

### 7.1. Kiểm tra dependency và khởi động

- Build với BOM và starter phiên bản đích.
- Kiểm tra dependency tree không còn module Spring AI lệch phiên bản.
- Khởi động ứng dụng trong các profile chính.
- Xác nhận bean `EmbeddingModel`, `VectorStore` và các client cần thiết được tạo đúng.
- Xác nhận property được bind và secret được đọc từ nguồn cấu hình an toàn.
- Kiểm tra startup không tự thay đổi schema ngoài kế hoạch.

### 7.2. Kiểm thử API và hành vi

- Tạo embedding từ văn bản ngắn, văn bản dài và batch; kiểm tra dimension và lỗi giới hạn đầu vào.
- Thêm `Document`, đọc lại và xác nhận ID, text, metadata.
- Truy vấn similarity với `topK` và threshold đã định.
- Kiểm tra filter bằng các kiểu metadata string, number, boolean và ngày nếu backend hỗ trợ.
- Kiểm tra delete theo ID và filter trong môi trường test riêng.
- Kiểm tra timeout, retry, rate limit, lỗi xác thực và lỗi provider.
- Xác nhận score được diễn giải đúng chiều và không thay đổi logic ranking.

### 7.3. Integration test với backend thật hoặc container

Mock `VectorStore` có ích để kiểm tra luồng service nhưng không chứng minh được tương thích schema hoặc filter của backend. Nên có integration test dùng database/container hoặc môi trường test tương đương production để xác minh:

- Schema, extension, dimension và index.
- Ghi, cập nhật, xóa và truy vấn vector.
- Filter metadata và tenant isolation.
- Khả năng khởi tạo từ cấu hình mới.
- Hành vi khi restart hoặc khi migration SQL đã chạy một phần.

Giữ một tập fixture có document ID, chunk ID, metadata và truy vấn mong đợi. Dùng cùng fixture để so sánh trước và sau nâng cấp. Nếu kết quả retrieval thay đổi, cần phân tích xem đó là thay đổi mong muốn hay regression.

### 7.4. Regression test cho RAG

Với ứng dụng RAG, kiểm tra toàn bộ đường đi từ ingest đến câu trả lời:

1. Tài liệu nguồn được parse và chunk theo quy tắc mong đợi.
2. Embedding được tạo bằng model gắn với generation.
3. Vector được ghi cùng metadata cần thiết.
4. Query embedding được tạo bằng model tương thích.
5. Filter, reranking và context assembly giữ đúng thứ tự và quyền truy cập.
6. Citation/source mapping vẫn tham chiếu đúng tài liệu và chunk.
7. Không có dữ liệu tenant khác lọt vào context.

Không chỉ so sánh câu trả lời cuối cùng vì biến động của LLM có thể che khuất lỗi retrieval. Hãy lưu và so sánh retrieved document IDs, score, filter và context đã chọn ở tầng kiểm thử.

## 8. Rollout và rollback phiên bản

### 8.1. Triển khai theo giai đoạn

Một kế hoạch rollout có thể chia thành các giai đoạn:

| Giai đoạn | Hoạt động | Điều kiện đi tiếp |
|---|---|---|
| Chuẩn bị | Kiểm kê API, starter, property, schema và dữ liệu | Có bản đồ thay đổi và kế hoạch phục hồi |
| Môi trường dev/test | Nâng BOM, sửa API và cấu hình | Build, startup và test cơ bản đạt |
| Staging | Chạy migration schema, backfill và integration test | Dữ liệu và retrieval đạt ngưỡng |
| Shadow/canary | So sánh truy vấn ở phiên bản/generation mới | Không có lỗi phân quyền; latency và chất lượng đạt |
| Production rollout | Tăng traffic theo từng bước | Metrics ổn định ở mỗi bước |
| Hoàn tất | Giữ cửa sổ rollback rồi nghỉ hưu thành phần cũ | Đối soát dữ liệu và vận hành hoàn tất |

Nếu thay đổi cả Spring AI, model và schema vector trong một lần, khi có lỗi sẽ khó xác định nguyên nhân. Nếu có thể, chia thành các bước độc lập: nâng thư viện với pipeline không đổi; sau đó thay model hoặc chunking; cuối cùng tối ưu index. Khi các thay đổi phải đi cùng nhau vì không tương thích, ghi rõ phụ thuộc và kiểm thử chúng như một đơn vị.

### 8.2. Chuẩn bị rollback ứng dụng và dữ liệu

Rollback dependency không tự khôi phục schema hoặc vector đã thay đổi. Cần chuẩn bị riêng:

- Artifact ứng dụng phiên bản cũ còn khả năng triển khai.
- BOM/starter và cấu hình cũ được lưu lại.
- Database migration có chiến lược backward-compatible hoặc quy trình restore đã diễn tập.
- Index vector cũ còn tồn tại và có thể truy vấn.
- Embedding model cũ và thông tin xác thực vẫn sẵn sàng trong cửa sổ rollback.
- Luồng outbox/CDC có thể đồng bộ thay đổi sang thế hệ cũ hoặc replay phần còn thiếu.
- Cache key phân biệt generation và có cách làm mới khi chuyển route.

Tránh migration schema phá hủy trong cùng thời điểm rollout nếu ứng dụng cũ vẫn cần truy cập schema đó. Có thể áp dụng mô hình expand-and-contract: thêm cấu trúc mới tương thích, triển khai ứng dụng hiểu cấu trúc mới, backfill và xác minh, chuyển traffic, sau đó mới loại bỏ cấu trúc cũ khi hết cửa sổ rollback.

### 8.3. Điều kiện kích hoạt rollback

Đặt ngưỡng cụ thể trước rollout, ví dụ tỷ lệ lỗi truy vấn, latency p99, tỷ lệ kết quả rỗng bất thường, regression Recall@K hoặc lỗi tenant isolation. Khi vượt ngưỡng, dừng tăng traffic và chuyển route về thế hệ đã được xác nhận còn hoạt động. Nếu có lỗi phân quyền hoặc rò rỉ dữ liệu, dừng ngay luồng mới và xử lý như sự cố bảo mật.

Sau rollback, giữ log và manifest để điều tra. Không xóa generation mới cho đến khi xác định nguyên nhân, đánh giá tác động và có quyết định về dữ liệu. Nếu dữ liệu nguồn đã thay đổi trong thời gian chạy generation mới, cần replay các sự kiện còn thiếu vào thế hệ cũ trước khi coi rollback hoàn tất.

## 9. Checklist rà soát nâng cấp Spring AI

**Dependency và API**

- [ ] Đã xác định phiên bản Java, Spring Boot, Spring Framework và Spring AI nguồn/đích.
- [ ] Đã đọc release notes và migration notes cho từng bước nâng cấp.
- [ ] BOM quản lý đồng bộ module Spring AI.
- [ ] Starter và artifact được đối chiếu với catalog của phiên bản đích.
- [ ] Không còn dependency cũ, trùng hoặc bị override ngoài ý muốn.
- [ ] API deprecated, package, method, builder và enum đã được rà soát.
- [ ] Semantics của search, score, filter, batch và exception đã được kiểm tra.

**Cấu hình và runtime**

- [ ] Auto-configuration tạo đúng bean và đúng provider.
- [ ] Property namespace, kiểu dữ liệu và giá trị mặc định đã được so sánh.
- [ ] Profile dev/test/prod đều được kiểm tra.
- [ ] Secret, endpoint, timeout, retry và connection pool được xác minh.
- [ ] Schema initialization và database migration có chủ sở hữu rõ ràng.
- [ ] Metrics, tracing, health indicator và log vẫn hoạt động.

**Embedding và dữ liệu**

- [ ] Model ID, provider, dimension và preprocessing được ghi nhận.
- [ ] Đã quyết định rõ giữ vector cũ, rebuild index hay re-embedding.
- [ ] Schema, metric, index và metadata filter của backend đã được xác minh.
- [ ] Tenant/owner metadata và ACL được kiểm tra.
- [ ] Snapshot, watermark, checkpoint, tombstone và event replay đã được thiết kế nếu cần backfill.
- [ ] Dữ liệu mới đã được so sánh bằng count, checksum và truy vấn mẫu.

**Kiểm thử và phát hành**

- [ ] Build và startup test đạt trên phiên bản đích.
- [ ] Integration test chạy với backend tương đương production.
- [ ] Regression test retrieval/RAG đạt ngưỡng.
- [ ] Shadow/canary có metrics và tiêu chí dừng rõ ràng.
- [ ] Có kế hoạch rollback ứng dụng, schema, index và model.
- [ ] Cửa sổ giữ generation cũ và điều kiện retirement được xác định.

## 10. Quy trình nâng cấp tham khảo

1. Ghi lại phiên bản và cấu hình thực tế của ứng dụng đang chạy.
2. Chọn phiên bản Spring AI đích dựa trên ma trận tương thích của Java và Spring Boot.
3. Đọc release notes/migration guide qua từng phiên bản trung gian và lập danh sách API, starter, property bị ảnh hưởng.
4. Cập nhật BOM và starter; kiểm tra dependency tree.
5. Sửa API và cấu hình, xác nhận bean auto-configuration trong từng profile.
6. Chạy build, unit test và integration test với vector store thật hoặc container.
7. Đánh giá embedding model, dimension, schema, metric và metadata để quyết định có cần re-embedding.
8. Nếu cần thay đổi dữ liệu, tạo generation mới, backfill theo snapshot và đồng bộ thay đổi tăng dần.
9. So sánh retrieval, kiểm tra phân quyền và chạy shadow/canary.
10. Rollout theo từng bước, giữ generation cũ và phiên bản ứng dụng cũ trong cửa sổ rollback.
11. Đối soát dữ liệu và metrics, sau đó mới retire schema, index và dependency cũ.

Nâng cấp Spring AI thành công khi cả ứng dụng và dữ liệu vận hành đúng với phiên bản mới. Việc rà soát BOM/starter giúp kiểm soát dependency; rà soát API và auto-configuration giúp giữ hành vi runtime; còn việc kiểm tra model, dimension, metadata và vector schema bảo đảm retrieval vẫn có ý nghĩa. Khi cần thay đổi embedding space hoặc cấu trúc dữ liệu, hãy dùng một generation mới cùng quy trình backfill, xác minh, cutover và rollback để hệ thống tiếp tục phục vụ trong suốt quá trình nâng cấp.
