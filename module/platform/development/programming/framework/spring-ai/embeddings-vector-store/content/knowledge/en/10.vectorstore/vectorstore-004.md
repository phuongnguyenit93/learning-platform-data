# Khi nào VectorStore gọi EmbeddingModel trong bước ghi và tìm kiếm

Trong ứng dụng Spring AI, `EmbeddingModel` biến văn bản thành vector số, còn `VectorStore` quản lý việc lưu và tìm kiếm các vector đó. Hai abstraction phối hợp với nhau ở hai thời điểm chính: khi thêm tài liệu vào kho và khi tìm kiếm bằng câu truy vấn. Hiểu rõ thời điểm gọi giúp tránh tạo embedding hai lần, kiểm soát chi phí và bảo đảm vector tài liệu tương thích với vector truy vấn.

Với cách tích hợp `VectorStore` thông thường của Spring AI, ứng dụng truyền `Document` hoặc câu truy vấn dạng text cho vector store. Vector store sử dụng `EmbeddingModel` đã được cấu hình để tạo vector trước khi ghi hoặc tìm kiếm. Vì vậy, service nghiệp vụ thường chỉ cần gọi `vectorStore.add(...)` và `vectorStore.similaritySearch(...)`; không cần tự gọi embedding model trước mỗi thao tác đó.

## 1. Vai trò của hai thành phần

`EmbeddingModel` chịu trách nhiệm biểu diễn văn bản thành vector. Kết quả là một dãy số thực thể hiện đặc trưng mà mô hình đã học. Những văn bản có ý nghĩa gần nhau có xu hướng tạo ra vector gần nhau theo không gian và độ đo mà model được huấn luyện.

`VectorStore` chịu trách nhiệm quản lý document cùng embedding và metadata. Tùy implementation, nó có thể lưu nội dung, vector, ID và metadata vào PGvector, Redis, Elasticsearch, một vector database khác hoặc dịch vụ lưu trữ tương thích.

| Thành phần | Đầu vào thường gặp | Đầu ra hoặc tác dụng |
|---|---|---|
| `EmbeddingModel` | Văn bản hoặc danh sách văn bản | Một hoặc nhiều vector embedding |
| `VectorStore.add(...)` | Danh sách `Document` | Tạo embedding cho nội dung rồi lưu document/vector/metadata |
| `VectorStore.similaritySearch(...)` | `SearchRequest` chứa câu truy vấn text và tùy chọn tìm kiếm | Tạo embedding cho câu truy vấn rồi tìm các vector gần nhất |
| `VectorStore.delete(...)` | ID document hoặc điều kiện xóa theo implementation | Xóa bản ghi; thông thường không cần tạo embedding |

Trong mô hình phổ biến, vector store giữ tham chiếu tới `EmbeddingModel` thông qua constructor hoặc builder. Ứng dụng cấu hình mối liên hệ này một lần khi tạo bean. Việc khởi tạo bean không đồng nghĩa mô hình đã tạo embedding cho tài liệu; lời gọi embedding thường chỉ diễn ra khi pipeline ghi hoặc tìm kiếm được thực thi.

## 2. Khi ghi tài liệu: VectorStore gọi EmbeddingModel

Khi ứng dụng gọi `VectorStore.add(List<Document>)`, vector store cần có vector cho nội dung của từng document trước khi lưu vào chỉ mục vector. Với tích hợp Spring AI thông thường, vector store chuyển text của document tới `EmbeddingModel`, nhận vector, rồi ghi dữ liệu cần thiết vào backend.

Luồng xử lý khái quát:

```mermaid
sequenceDiagram
    participant App as Ingestion service
    participant VS as VectorStore
    participant EM as EmbeddingModel
    participant DB as Vector database
    App->>VS: add(documents)
    VS->>EM: embed(document text)
    EM-->>VS: embedding vector(s)
    VS->>DB: lưu ID, text, vector, metadata
    DB-->>VS: kết quả ghi
    VS-->>App: hoàn tất hoặc báo lỗi
```

Ví dụ:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexGuide() {
        Document document = new Document(
                "Spring Boot cấu hình datasource bằng JDBC URL và thông tin xác thực.",
                Map.of(
                        "sourceId", "spring-datasource-guide",
                        "section", "configuration",
                        "language", "vi"));

        vectorStore.add(List.of(document));
    }
}
```

Trong ví dụ, `KnowledgeIngestionService` không gọi `embeddingModel.embed(...)`. Lời gọi `add` là điểm bắt đầu của quá trình ghi; vector store sử dụng model đã được cấu hình để tạo embedding cho nội dung document. Sau đó backend lưu vector cùng text và metadata theo khả năng của implementation.

Nếu pipeline đã chia tài liệu thành nhiều chunk, mỗi chunk thường được biểu diễn bằng một `Document` và được gửi vào `add`. Số vector tạo ra tương ứng với số document/chunk được lập chỉ mục, trừ khi implementation có cơ chế lọc, gộp hoặc xử lý riêng.

## 3. Khi tìm kiếm bằng câu hỏi: VectorStore tiếp tục gọi EmbeddingModel

Khi ứng dụng gọi `VectorStore.similaritySearch(SearchRequest)`, request thông thường chứa câu hỏi dạng văn bản. Vector store cần chuyển câu hỏi thành vector để so sánh với các vector đã lưu. Nó gọi `EmbeddingModel` để tạo query embedding, sau đó gửi vector này tới backend để thực hiện nearest-neighbor search.

Luồng xử lý:

```mermaid
sequenceDiagram
    participant App as Search service
    participant VS as VectorStore
    participant EM as EmbeddingModel
    participant DB as Vector database
    App->>VS: similaritySearch(SearchRequest)
    VS->>EM: embed(query text)
    EM-->>VS: query vector
    VS->>DB: nearest-neighbor search + filters
    DB-->>VS: top-k document/vector matches
    VS-->>App: List<Document>
```

Ví dụ:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Trong luồng này, `EmbeddingModel` được gọi để tạo vector cho `question`. Backend không so sánh câu chữ trực tiếp; nó so sánh vector truy vấn với các vector đã lập chỉ mục bằng độ đo được cấu hình, rồi trả về những document phù hợp.

Điều này cũng giải thích vì sao model dùng lúc ghi và lúc tìm kiếm phải tương thích. Nếu tài liệu được embedding bằng model A nhưng câu hỏi được embedding bằng model B, hai vector có thể thuộc hai không gian biểu diễn khác nhau. Ngay cả khi chúng có cùng số chiều, phép so sánh khoảng cách vẫn có thể không mang ý nghĩa.

## 4. Cấu hình VectorStore với EmbeddingModel

Một vector store cần biết dùng model nào để tạo vector cho document và query. Với PGvector, cấu hình thường truyền `EmbeddingModel` vào builder của `PgVectorStore`:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class VectorStoreConfiguration {

    @Bean
    VectorStore knowledgeVectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(768)
                .build();
    }
}
```

Ví dụ giả định embedding model tạo vector 768 chiều. Con số này chỉ minh họa; phải cấu hình đúng số chiều thực tế của model và schema PGvector. Các phương thức builder, package và tùy chọn khởi tạo schema phụ thuộc release Spring AI đang dùng. Hãy đồng bộ dependency bằng BOM và kiểm tra API của đúng phiên bản.

Sau khi bean được cấu hình, các service có thể inject `VectorStore`. Nếu ứng dụng có nhiều embedding model hoặc vector store, dùng `@Qualifier` để ghép đúng cặp. Không để service tìm kiếm vô tình dùng store gắn với model khác nghiệp vụ.

## 5. Những thao tác nào cần gọi EmbeddingModel?

Không phải mọi thao tác của `VectorStore` đều tạo embedding. Cần phân biệt những thao tác xử lý nội dung mới với thao tác quản lý dữ liệu đã có.

| Thao tác | Có cần gọi EmbeddingModel? | Giải thích |
|---|---|---|
| `add(documents)` | Có, theo luồng VectorStore thông thường | Tạo vector cho text của document trước khi ghi |
| `similaritySearch(request)` với query text | Có | Tạo vector truy vấn trước khi tìm kiếm tương đồng |
| `delete(ids)` | Không | Xóa các bản ghi đã biết ID, không cần vector mới |
| Xóa theo metadata/filter | Thông thường không | Backend lọc và xóa bản ghi theo điều kiện |
| Đọc hoặc liệt kê dữ liệu đã lưu | Không | Chỉ đọc dữ liệu đã có |
| Kiểm tra metadata/schema | Không | Không cần biểu diễn văn bản thành vector |
| Keyword-only search | Không, nếu không chạy nhánh semantic | Tìm kiếm văn bản dựa trên chỉ mục từ khóa |

Các implementation có thể có thêm API riêng, ví dụ tìm kiếm bằng vector đã được tạo sẵn hoặc sử dụng cơ chế embedding phía server của nhà cung cấp. Những trường hợp này phụ thuộc hợp đồng cụ thể của vector store và provider. Bảng trên mô tả luồng `VectorStore` chuẩn nhận `Document` và `SearchRequest` chứa text.

## 6. Vì sao không nên tự embed rồi lại gọi VectorStore.add?

Một lỗi thường gặp là service gọi `EmbeddingModel` trực tiếp, sau đó gọi `VectorStore.add(document)` như thể vector vừa tạo sẽ được tái sử dụng. Trong cách tích hợp thông thường, `VectorStore.add` tự tạo embedding từ text. Nếu ứng dụng đã gọi `embed` trước đó mà không dùng vector này vào một API ghi vector chuyên biệt, hệ thống có thể tạo embedding hai lần.

Ví dụ không cần thiết:

```java
float[] vector = embeddingModel.embed(document.getText());

// Với VectorStore thông thường, lời gọi add vẫn tự tạo embedding.
vectorStore.add(List.of(document));
```

Trong đoạn mã này, biến `vector` không được truyền vào `vectorStore.add`. Việc gọi `embed` đầu tiên chỉ làm phát sinh thêm một lần xử lý, thời gian và có thể cả chi phí provider.

Cách thông thường nên dùng:

```java
vectorStore.add(List.of(document));
```

Chỉ gọi `EmbeddingModel` trực tiếp khi ứng dụng thực sự cần vector ngoài luồng `VectorStore`, chẳng hạn để tính toán, kiểm tra số chiều, so sánh trong một thử nghiệm hoặc gửi tới một API vector database chấp nhận vector có sẵn. Nếu cần tự quản lý vector và ghi vector đã tính trước, phải dùng đúng API hỗ trợ raw vector của backend hoặc repository chuyên biệt; không giả định `VectorStore.add(Document)` sẽ nhận và tái sử dụng vector do ứng dụng tính.

## 7. Batch embedding khi ghi nhiều document

Một lần ingest có thể tạo ra hàng trăm hoặc hàng nghìn chunk. Gọi `add` với từng document riêng lẻ có thể tạo nhiều request nhỏ và tăng overhead. Nhiều embedding provider và vector store hỗ trợ xử lý theo batch, nhưng kích thước batch, giới hạn token và cách chia request phụ thuộc implementation.

Ví dụ gửi nhiều chunk trong một lần:

```java
List<Document> chunks = textSplitter.split(sourceDocument);

// VectorStore chịu trách nhiệm tạo embedding và ghi các chunk.
vectorStore.add(chunks);
```

Về mặt logic, mỗi chunk cần một embedding. Implementation có thể gom nhiều văn bản thành một batch embedding request, chia thành nhiều batch nhỏ hoặc xử lý tuần tự. Vì vậy, không nên suy luận rằng một lần gọi `add` luôn tương ứng với đúng một HTTP request tới embedding provider.

Khi chọn batch size, cần cân nhắc:

- Giới hạn số input và tổng token của provider.
- Kích thước tối đa của request và thời gian timeout.
- Bộ nhớ khi giữ danh sách văn bản và vector trung gian.
- Khả năng ghi batch của vector database.
- Cơ chế retry khi một batch thất bại.
- Mức độ idempotent khi chạy lại ingest.

Nếu một batch lớn thất bại, cần biết implementation có thể retry toàn bộ batch hay phải tách nhỏ để xác định document lỗi. Với dữ liệu lớn, pipeline nên chia lô, lưu checkpoint và dùng ID ổn định để tránh tạo bản ghi trùng.

## 8. Batch và cache ở bước tìm kiếm

Trong một yêu cầu tìm kiếm thông thường, một câu hỏi text tạo ra một query embedding. Nếu ứng dụng cần chạy nhiều truy vấn độc lập, số lần gọi embedding có thể tăng theo số truy vấn. Một số provider hỗ trợ batch embedding, nhưng `similaritySearch` chuẩn thường biểu diễn một truy vấn tìm kiếm cho một `SearchRequest`.

Nếu có nhiều request giống hệt nhau, cache query embedding có thể giảm số lần gọi model. Tuy nhiên, cache key cần bao gồm ít nhất model ID/revision, nội dung query đã chuẩn hóa và các tham số tiền xử lý ảnh hưởng đến embedding. Khi đổi model hoặc preprocessing, cache cũ phải được vô hiệu hóa.

Cache chỉ nên dùng khi phù hợp với chính sách dữ liệu. Truy vấn có thể chứa thông tin nhạy cảm hoặc phụ thuộc người dùng/tenant. Không dùng cache chung nếu điều đó làm lộ nội dung truy vấn hoặc bỏ qua phạm vi quyền truy cập. Dù query embedding được cache, backend vẫn phải áp dụng filter và authorization cho từng request.

## 9. Metadata filter có gọi EmbeddingModel không?

Metadata filter giới hạn phạm vi document mà vector database được phép xét, ví dụ chỉ tìm tài liệu thuộc tenant hiện tại, trạng thái `PUBLISHED` hoặc loại `manual`. Bản thân điều kiện filter không cần tạo embedding.

Với semantic search, luồng có thể gồm hai phần:

1. `EmbeddingModel` chuyển câu hỏi thành vector.
2. Vector store gửi vector cùng metadata filter tới backend để tìm kiếm trong tập bản ghi thỏa điều kiện.

Ví dụ:

```java
SearchRequest request = SearchRequest.builder()
        .query("Cách cấu hình kết nối PostgreSQL?")
        .topK(5)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Ở đây câu hỏi vẫn cần embedding vì đây là semantic search. `filterExpression` được dùng để giới hạn bản ghi ở backend; nó không được đưa qua `EmbeddingModel` để tạo vector. Cú pháp filter và các toán tử được hỗ trợ phụ thuộc vector store implementation. Cần kiểm tra biểu thức, kiểu dữ liệu metadata và khả năng filter của backend trước khi triển khai.

Filter không thay thế authorization. Tenant hoặc quyền truy cập phải được xác định từ ngữ cảnh đã xác thực, không tin trực tiếp giá trị do client tùy ý gửi lên.

## 10. Điều gì xảy ra nếu EmbeddingModel hoặc vector database lỗi?

Ở bước ghi, lỗi có thể xảy ra khi provider không phản hồi, model không nhận đầu vào, giới hạn tốc độ bị vượt, hoặc vector database không lưu được dữ liệu. Ở bước tìm kiếm, lỗi embedding khiến vector store không có query vector; lỗi backend khiến quá trình nearest-neighbor search không hoàn tất.

| Vị trí lỗi | Triệu chứng có thể gặp | Cách xử lý |
|---|---|---|
| Embedding provider khi ghi | Không tạo được vector cho một hoặc nhiều chunk | Kiểm tra model, credential, input limit, timeout và rate limit; retry có giới hạn |
| Vector database khi ghi | Embedding tạo được nhưng bản ghi không lưu thành công | Kiểm tra kết nối, schema, dimension, index và transaction; retry theo ID ổn định |
| Embedding provider khi tìm kiếm | Không tạo được vector truy vấn | Trả lỗi có thể quan sát được; không trả danh sách rỗng như thể không có kết quả |
| Vector database khi tìm kiếm | Có query vector nhưng backend không trả kết quả do lỗi | Kiểm tra backend, index, filter expression và timeout |
| Dimension không khớp | Backend từ chối insert hoặc search | Đối chiếu dimension model với schema vector |

Không nên nuốt lỗi embedding rồi trả về kết quả rỗng. Người dùng cần phân biệt “không tìm thấy tài liệu phù hợp” với “hệ thống không thực hiện được tìm kiếm”. Log nên ghi loại lỗi, model, số batch và correlation ID; tránh ghi toàn bộ nội dung tài liệu hoặc query nhạy cảm.

## 11. Số chiều và tính nhất quán của embedding model

Vector database thường yêu cầu cột hoặc collection có số chiều xác định. Số chiều này phải khớp với vector do `EmbeddingModel` trả về. Nếu model tạo vector 768 chiều nhưng bảng khai báo 1536 chiều, thao tác ghi hoặc tìm kiếm có thể thất bại.

Ngoài số chiều, vector tài liệu và vector truy vấn phải được tạo bởi model và cấu hình tương thích. Các yếu tố cần giữ nhất quán gồm:

- Provider và model ID.
- Model revision hoặc phiên bản cụ thể.
- Số chiều đầu ra và tùy chọn rút gọn vector nếu có.
- Quy tắc tiền xử lý, chuẩn hóa và tiền tố theo tác vụ nếu model yêu cầu.
- Cách xử lý ngôn ngữ và nội dung đầu vào.

Không thể kết luận hai embedding model tương thích chỉ vì chúng trả vector cùng số chiều. Khi đổi model, cần tạo lại embedding cho tài liệu, xây index phù hợp, đánh giá retrieval rồi chuyển truy vấn sang index mới. Không trộn vector cũ và mới trong cùng không gian tìm kiếm nếu chưa xác minh khả năng tương thích.

## 12. Phân biệt EmbeddingModel được inject với model được gọi

Khi Spring khởi tạo ứng dụng, dependency injection tạo hoặc cung cấp bean `EmbeddingModel` và truyền bean đó vào cấu hình `VectorStore`. Đây là bước wiring. Nó chưa nhất thiết gửi văn bản tới provider.

Lời gọi thực tế thường xuất hiện khi:

- Pipeline gọi `vectorStore.add(...)` để index document.
- Search service gọi `vectorStore.similaritySearch(...)` với câu truy vấn text.
- Một service chủ động gọi `embeddingModel.embed(...)` cho nhu cầu riêng.

Các bước như khởi tạo schema, tạo index database, xóa theo ID hoặc đọc metadata không cần tạo embedding chỉ vì bean `EmbeddingModel` đang được inject. Tuy nhiên, một implementation cụ thể có thể có hành vi khởi động riêng; hãy xem tài liệu và log của provider nếu nó thực hiện warm-up hoặc health check.

Sự phân biệt này hữu ích khi phân tích chi phí lúc khởi động, latency của request đầu tiên và lỗi kết nối provider. Nếu ứng dụng chỉ khởi động nhưng chưa ingest hay search, không nên mặc định rằng đã có embedding cho dữ liệu.

## 13. Đo số lần gọi và tối ưu chi phí

Chi phí embedding phụ thuộc số lượng văn bản, tổng token, model, batch size và cách provider tính phí. Với pipeline ingest, tổng lượng text được embedding thường gắn với số chunk và độ dài chunk. Với truy vấn, mỗi câu hỏi mới có thể tạo thêm một query embedding.

Nên theo dõi:

- Số document và chunk được gửi tới `VectorStore.add`.
- Tổng số token đầu vào embedding theo batch nếu provider cung cấp metric.
- Số request và số lần retry tới embedding provider.
- Latency embedding riêng với latency truy vấn database.
- Số query embedding theo tenant hoặc loại nghiệp vụ.
- Tỷ lệ query cache hit nếu có cache.
- Chi phí ingest định kỳ và chi phí tìm kiếm theo lưu lượng thực tế.

Một số cách giảm chi phí:

1. Chỉ ingest document mới hoặc thay đổi, dùng content hash để tránh embedding lại nội dung không đổi.
2. Chọn chunk size hợp lý để không tạo quá nhiều vector nhỏ hoặc các đoạn quá dài.
3. Dùng batch theo giới hạn provider để giảm overhead request.
4. Cache embedding cho nội dung bất biến nếu chính sách dữ liệu cho phép.
5. Chọn model đáp ứng chất lượng retrieval với chi phí phù hợp.
6. Theo dõi retry và lỗi để tránh một batch liên tục tạo request lặp.

Không nên tối ưu bằng cách bỏ qua việc tạo query embedding trong semantic search, vì vector store cần biểu diễn truy vấn trong cùng không gian với tài liệu. Nếu muốn tìm kiếm không dùng embedding, hãy chọn keyword/full-text search hoặc một nhánh hybrid được thiết kế rõ ràng.

## 14. Quy trình kiểm tra khi tích hợp

Khi tích hợp `EmbeddingModel` với `VectorStore`, có thể kiểm tra theo trình tự:

1. Xác nhận Spring context tạo được đúng bean `EmbeddingModel` và `VectorStore`.
2. Ghi một `Document` mẫu bằng `vectorStore.add(...)` và kiểm tra bản ghi cùng vector xuất hiện trong backend.
3. Gửi một truy vấn có nội dung tương ứng bằng `similaritySearch(...)` và xác nhận document được tìm thấy.
4. Thử truy vấn không liên quan để kiểm tra thứ hạng và ngưỡng similarity nếu implementation hỗ trợ.
5. Thử metadata filter để xác nhận backend chỉ xét đúng phạm vi dữ liệu.
6. Kiểm tra số chiều vector trong schema và model output.
7. Tắt hoặc làm sai endpoint embedding trong môi trường test để xác nhận lỗi được báo rõ ràng.
8. Kiểm tra log/metrics để phân biệt thời gian embedding với thời gian truy vấn database.

Ví dụ integration test tối giản:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class VectorStoreEmbeddingIntegrationTest {

    @Autowired
    VectorStore vectorStore;

    @Test
    void shouldIndexAndRetrieveDocument() {
        Document document = new Document(
                "Spring AI VectorStore sử dụng EmbeddingModel để tạo vector cho tài liệu.");

        vectorStore.add(List.of(document));

        List<Document> results = vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query("Thành phần nào tạo embedding cho tài liệu?")
                        .topK(3)
                        .build());

        assertThat(results).isNotEmpty();
    }
}
```

Test cần một embedding provider và vector database đã cấu hình, hoặc test container/test double phù hợp. Trong môi trường CI, có thể dùng model local hoặc mock embedding model để kiểm tra wiring; cần thêm integration test với provider thật để xác nhận request/response và số chiều.

## 15. Những lỗi thường gặp

- **Tự embed trước khi gọi `add`:** tạo embedding không được sử dụng, sau đó vector store lại embed lần nữa.
- **Dùng hai model khác nhau khi ghi và tìm kiếm:** vector truy vấn không cùng không gian với vector tài liệu.
- **Nhầm wiring với lời gọi thực tế:** bean được inject không có nghĩa model đã xử lý dữ liệu lúc startup.
- **Coi metadata filter là embedding input:** filter được xử lý như điều kiện truy vấn, không phải văn bản cần vector hóa.
- **Cho rằng delete cần embedding:** xóa theo ID hoặc điều kiện thường chỉ thao tác trên bản ghi đã lưu.
- **Không kiểm soát batch:** một lần add lớn có thể vượt giới hạn provider hoặc gây timeout.
- **Không phân biệt lỗi embedding và lỗi database:** trả kết quả rỗng khiến sự cố bị hiểu nhầm thành không có dữ liệu.
- **Chỉ kiểm tra số chiều:** cùng dimension không bảo đảm vector của hai model tương thích.
- **Đo tổng latency mà không tách bước:** khó xác định chậm do provider tạo embedding hay vector database tìm kiếm.

## 16. Quy tắc ghi nhớ khi sử dụng VectorStore

Với tích hợp Spring AI thông thường, hãy nhớ ba quy tắc:

1. **Ghi document:** gọi `vectorStore.add(documents)`; vector store dùng `EmbeddingModel` để tạo embedding cho nội dung trước khi lưu.
2. **Tìm bằng câu hỏi:** gọi `vectorStore.similaritySearch(request)`; vector store dùng cùng `EmbeddingModel` để tạo query embedding trước khi tìm kiếm.
3. **Quản lý bản ghi:** các thao tác như delete theo ID, đọc metadata hoặc áp dụng filter không cần tạo embedding mới.

Nếu ứng dụng cần tự tạo vector, chỉ gọi `EmbeddingModel` trực tiếp cho mục đích rõ ràng và dùng API chấp nhận vector có sẵn. Khi cấu hình nhiều provider hoặc nhiều kho vector, hãy ghép đúng model/store, giữ nhất quán model ID và dimension, đồng thời đo số lần gọi để kiểm soát chi phí. Đây là cách sử dụng `EmbeddingModel` và `VectorStore` rõ ràng, hiệu quả trong pipeline ingest và semantic search của Spring AI.
