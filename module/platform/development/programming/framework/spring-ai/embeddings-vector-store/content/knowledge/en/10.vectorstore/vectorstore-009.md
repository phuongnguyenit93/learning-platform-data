# Truy cập client gốc bằng getNativeClient và kiểm soát phụ thuộc đặc thù

Spring AI cung cấp `VectorStore` để ứng dụng thêm tài liệu, xóa dữ liệu và tìm kiếm theo độ tương đồng mà không phải phụ thuộc trực tiếp vào API của từng vector database. Tuy nhiên, đôi khi ứng dụng cần một thao tác riêng của backend, chẳng hạn chạy câu SQL chẩn đoán trên PostgreSQL, dùng API quản trị index của nhà cung cấp hoặc truy cập một tính năng chưa được abstraction của Spring AI biểu diễn.

Trong các trường hợp đó, một số implementation của `VectorStore` cung cấp `getNativeClient()` để lấy client gốc mà chúng đang sử dụng. Phương thức này là một lối truy cập có chủ đích đến tính năng đặc thù của backend. Nó hữu ích khi abstraction chưa đủ, nhưng cũng khiến code phụ thuộc vào loại vector store, client SDK và cấu hình hạ tầng cụ thể.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần biết cách lấy native client an toàn, nhận diện đúng kiểu client, sử dụng nó cho tác vụ đặc thù và giữ ranh giới giữa code portable với code phụ thuộc PGvector hoặc nhà cung cấp khác.

## 1. VectorStore abstraction và native client

`VectorStore` định nghĩa các thao tác chung mà ứng dụng RAG thường cần:

- `add(List<Document>)` để thêm document và tạo embedding thông qua model được cấu hình.
- `similaritySearch(...)` để tìm các document gần với câu hỏi.
- `delete(...)` để xóa theo ID hoặc metadata filter.
- Các khả năng bổ sung như `upsert(...)` tùy implementation và phiên bản Spring AI.

Nhờ abstraction, service nghiệp vụ có thể gọi `vectorStore.add(...)` hoặc `vectorStore.similaritySearch(...)` mà không cần biết backend là PGvector, Redis, Qdrant hay một hệ thống khác.

Native client là đối tượng client hoặc API cấp thấp của implementation cụ thể. Ví dụ:

| Vector store | Native client được tài liệu Spring AI công bố | Ví dụ tác vụ đặc thù |
|---|---|---|
| `PgVectorStore` | `JdbcTemplate` | SQL chẩn đoán, truy vấn catalog PostgreSQL hoặc thống kê index |
| `CoherenceVectorStore` | Coherence `Session` | Dùng API riêng của Coherence |
| `BedrockKnowledgeBaseVectorStore` | `BedrockAgentRuntimeClient` | Gọi thao tác đặc thù của Bedrock Knowledge Bases |

Không phải mọi `VectorStore` đều cung cấp native client. Phương thức trên interface có implementation mặc định trả về `Optional.empty()`; một vector store cụ thể chỉ trả client khi implementation đó hỗ trợ và override phương thức.

## 2. Hợp đồng của getNativeClient()

Trong Spring AI 2.1.x, phương thức trên `VectorStore` có dạng:

```java
default <T> Optional<T> getNativeClient() {
    return Optional.empty();
}
```

Phương thức trả về `Optional<T>` vì client có thể không tồn tại. Kiểu `T` được xác định theo client mà ứng dụng mong đợi, ví dụ `JdbcTemplate` với PGvector hoặc `Session` với Coherence.

Có hai điều quan trọng cần nhớ:

1. Nếu implementation không hỗ trợ native client, kết quả là `Optional.empty()`. Ứng dụng cần xử lý trường hợp này thay vì gọi `get()` một cách trực tiếp.
2. Do Java type erasure, kiểu generic `T` không được kiểm tra ở runtime. Khai báo `Optional<JdbcTemplate>` không khiến Spring AI tự xác nhận rằng client thực tế là `JdbcTemplate`. Nếu truyền sai kiểu kỳ vọng, lỗi ép kiểu có thể xuất hiện khi lấy giá trị.

Vì vậy, chỉ yêu cầu kiểu client cụ thể khi đã biết rõ implementation của vector store và tài liệu của implementation xác nhận kiểu trả về. Nếu chỉ có một tham chiếu `VectorStore` tổng quát hoặc cấu hình có thể đổi backend, hãy nhận `Optional<?>` và kiểm tra kiểu bằng `instanceof` trước khi sử dụng.

## 3. Lấy JdbcTemplate từ PgVectorStore

Tài liệu PGvector của Spring AI xác nhận `PgVectorStore` cung cấp native client là `JdbcTemplate`. Đây là client Spring JDBC được dùng để giao tiếp với PostgreSQL.

Ví dụ service dưới đây dùng kiểu cụ thể `PgVectorStore`, sau đó lấy `JdbcTemplate` và thực hiện truy vấn chỉ đọc để đếm số dòng trong bảng vector mặc định:

```java
import java.util.Optional;

import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class PgVectorDiagnosticsService {

    private final PgVectorStore pgVectorStore;

    public PgVectorDiagnosticsService(PgVectorStore pgVectorStore) {
        this.pgVectorStore = pgVectorStore;
    }

    public long countStoredDocuments() {
        Optional<JdbcTemplate> nativeClient =
            pgVectorStore.getNativeClient();

        JdbcTemplate jdbcTemplate = nativeClient.orElseThrow(
            () -> new IllegalStateException(
                "PgVectorStore không cung cấp JdbcTemplate native client"
            )
        );

        Long count = jdbcTemplate.queryForObject(
            "select count(*) from public.vector_store",
            Long.class
        );

        return count == null ? 0L : count;
    }
}
```

Ví dụ giả định bảng có tên `public.vector_store`. Nếu ứng dụng cấu hình schema hoặc table khác bằng `schema-name` và `table-name`, câu SQL phải dùng đúng tên đã cấu hình. Tên bảng trong ví dụ là hằng số do ứng dụng kiểm soát; không ghép trực tiếp tên bảng hoặc điều kiện SQL tùy ý từ input của người dùng.

Đăng ký `PgVectorStore` dưới kiểu cụ thể giúp ý định phụ thuộc backend thể hiện ngay ở constructor. Nếu service chỉ inject `VectorStore`, code sẽ ít gắn với PGvector hơn, nhưng khi cần native client phải xác minh implementation thực tế trước khi dùng.

## 4. Lấy native client khi chỉ có VectorStore

Trong một số ứng dụng, service nhận `VectorStore` thông qua abstraction. Nếu backend có thể thay đổi theo cấu hình, không nên giả định native client luôn là `JdbcTemplate`.

Có thể kiểm tra kiểu client lúc chạy:

```java
import java.util.Optional;

import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class OptionalNativeClientService {

    private final VectorStore vectorStore;

    public OptionalNativeClientService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public Optional<JdbcTemplate> jdbcTemplateIfAvailable() {
        Optional<?> nativeClient = vectorStore.getNativeClient();

        return nativeClient
            .filter(JdbcTemplate.class::isInstance)
            .map(JdbcTemplate.class::cast);
    }
}
```

Cách này xử lý được cả hai trường hợp: implementation trả `Optional.empty()` hoặc implementation trả một native client thuộc kiểu khác. Nếu client không phải `JdbcTemplate`, kết quả sau cùng cũng là `Optional.empty()` và service có thể tiếp tục dùng API chung của `VectorStore`.

Không nên viết `Optional<JdbcTemplate> client = vectorStore.getNativeClient()` chỉ vì ứng dụng hiện tại đang dùng PGvector nếu service được thiết kế để có thể chạy với backend khác. Generic type không phải cơ chế phát hiện backend ở runtime.

## 5. Ví dụ native client khác: Coherence và Bedrock

Spring AI cũng minh họa native client cho một số vector store khác:

### Coherence

`CoherenceVectorStore` cung cấp Coherence `Session`:

```java
import java.util.Optional;

import com.tangosol.net.Session;
import org.springframework.ai.vectorstore.coherence.CoherenceVectorStore;

Optional<Session> nativeClient = coherenceVectorStore.getNativeClient();

nativeClient.ifPresent(session -> {
    // Gọi API đặc thù của Coherence khi thật sự cần.
});
```

### Amazon Bedrock Knowledge Bases

`BedrockKnowledgeBaseVectorStore` cung cấp `BedrockAgentRuntimeClient`:

```java
import java.util.Optional;

import software.amazon.awssdk.services.bedrockagentruntime.BedrockAgentRuntimeClient;
import org.springframework.ai.vectorstore.bedrockknowledgebase.BedrockKnowledgeBaseVectorStore;

Optional<BedrockAgentRuntimeClient> nativeClient =
    bedrockKnowledgeBaseVectorStore.getNativeClient();

nativeClient.ifPresent(client -> {
    // Gọi API riêng của Bedrock Knowledge Bases.
});
```

Các import và dependency của ví dụ phụ thuộc starter/adapter tương ứng. Không đưa SDK của Coherence hoặc Bedrock vào ứng dụng chỉ để minh họa `getNativeClient()`; hãy thêm chúng khi dự án thật sự dùng backend đó.

## 6. Khi nào nên dùng native client?

Native client phù hợp khi có yêu cầu cụ thể mà abstraction chung chưa cung cấp, chẳng hạn:

- Chạy truy vấn SQL chỉ đọc để chẩn đoán số lượng bản ghi, index hoặc trạng thái bảng PGvector.
- Đọc thông tin quản trị, thống kê hoặc trạng thái cluster qua API riêng của backend.
- Sử dụng tính năng tìm kiếm, filter hoặc quản lý index đặc thù mà adapter Spring AI chưa expose.
- Tích hợp một thao tác quản trị của nhà cung cấp vào quy trình vận hành.
- Điều tra sự cố ở tầng database/client mà API `VectorStore` không cung cấp đủ thông tin.

Trước khi dùng native client, hãy kiểm tra liệu `VectorStore`, `VectorStoreRetriever`, `SearchRequest`, metadata filter hoặc builder của adapter đã có API đáp ứng nhu cầu chưa. Nếu đã có, dùng abstraction sẽ giữ code dễ thay backend và dễ kiểm thử hơn.

Một quy tắc thực tế là giữ native client trong một adapter hoặc service hạ tầng nhỏ. Service nghiệp vụ nên gọi một interface nội bộ như `VectorIndexDiagnostics` thay vì phụ thuộc trực tiếp `JdbcTemplate`, `Session` hoặc SDK của nhà cung cấp.

## 7. Kiểm soát phụ thuộc vào native client

### 7.1. Đóng gói phần phụ thuộc backend

Không để kiểu native client lan qua nhiều tầng. Ví dụ, nếu chỉ cần thống kê index, có thể định nghĩa interface nội bộ:

```java
public interface VectorIndexDiagnostics {

    long countDocuments();
}
```

Implementation cho PGvector sẽ sử dụng `PgVectorStore` và `JdbcTemplate` bên trong:

```java
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class PgVectorIndexDiagnostics implements VectorIndexDiagnostics {

    private final PgVectorStore vectorStore;

    public PgVectorIndexDiagnostics(PgVectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public long countDocuments() {
        JdbcTemplate jdbc = vectorStore.getNativeClient()
            .orElseThrow(() -> new IllegalStateException(
                "Không lấy được JdbcTemplate từ PgVectorStore"
            ));

        Long count = jdbc.queryForObject(
            "select count(*) from public.vector_store",
            Long.class
        );

        return count == null ? 0L : count;
    }
}
```

Nếu chuyển sang backend khác, ứng dụng chỉ cần cung cấp implementation khác cho `VectorIndexDiagnostics`; các service nghiệp vụ vẫn dùng cùng interface.

### 7.2. Quản lý dependency theo adapter

Dependency của native client nên nằm ở module hoặc package tích hợp backend tương ứng. Ví dụ:

- PGvector: Spring JDBC, PostgreSQL driver và starter/adapter PGvector.
- Coherence: Coherence client và adapter Coherence của Spring AI.
- Bedrock: AWS SDK Bedrock Agent Runtime và adapter Bedrock Knowledge Base.

Không nên để code domain hoặc use case import trực tiếp SDK của từng vector database. Cách đó khiến thay backend kéo theo thay đổi nhiều tầng và làm tăng chi phí bảo trì.

### 7.3. Giữ API chung cho thao tác thông thường

Thêm document, tìm kiếm tương đồng và xóa document nên tiếp tục đi qua `VectorStore` khi API chung đáp ứng yêu cầu. Nếu thực hiện các thao tác đó bằng native client, ứng dụng phải tự xử lý những chi tiết mà adapter Spring AI vốn đã quản lý, như tạo embedding, ánh xạ metadata, định dạng vector, filter và mapping kết quả.

Ví dụ, không nên tự viết SQL insert vào bảng PGvector để thay thế `vectorStore.add(...)` nếu mục tiêu chỉ là lưu `Document`. SQL trực tiếp có thể bỏ qua bước embedding hoặc ghi sai số chiều, metadata và định dạng vector.

## 8. Rủi ro khi dùng native client để ghi dữ liệu

Native client có quyền thao tác thấp hơn ở backend nên cũng có thể phá vỡ các giả định của `VectorStore` nếu được sử dụng tùy tiện.

| Rủi ro | Hệ quả | Cách kiểm soát |
|---|---|---|
| Ghi trực tiếp vào bảng vector với schema sai | Adapter không đọc được content, metadata hoặc embedding | Dùng `VectorStore.add/upsert` cho ghi dữ liệu thông thường |
| Ghi vector sai số chiều | Truy vấn lỗi hoặc không tìm thấy kết quả phù hợp | Đồng bộ dimensions giữa model và index |
| Dùng embedding model khác | Vector có thể cùng số chiều nhưng thuộc không gian khác | Quản lý model/version và re-index khi thay đổi |
| Bỏ qua metadata bắt buộc | Filter tenant, version hoặc quyền truy cập hoạt động sai | Duy trì metadata schema ở ingestion service |
| Tạo index hoặc đổi schema thủ công | Cấu hình adapter không còn khớp database | Quản lý DDL bằng migration và kiểm thử với adapter |
| Xóa trực tiếp không đồng bộ trạng thái nguồn | Tài liệu vẫn xuất hiện ở hệ thống nghiệp vụ hoặc bị mất dấu vết | Thực hiện lifecycle xóa qua service quản lý nguồn và index |
| Native operation không có observability tương đương | Khó theo dõi latency, lỗi và metrics của vector store | Bổ sung tracing/metrics cho đường native riêng |

Đặc biệt, `getNativeClient()` không biến thao tác native thành thao tác đã được `VectorStore` kiểm soát. Nếu gọi SQL trực tiếp, ứng dụng phải tự chịu trách nhiệm về quyền truy cập, tính đúng đắn của dữ liệu, schema và quan sát vận hành.

## 9. Transaction và vòng đời client

Native client được trả về là client mà implementation vector store sử dụng. Không nên tự đóng, thay thế hoặc tạo lại client đó nếu tài liệu backend không yêu cầu. Việc quản lý kết nối và vòng đời thường thuộc về Spring context hoặc adapter.

Với `JdbcTemplate`, nếu một native SQL cần tham gia cùng transaction với các thao tác JDBC khác, hãy xác nhận chúng dùng cùng `DataSource`, transaction manager và transaction context. Việc lấy `JdbcTemplate` qua `getNativeClient()` tự nó không tạo transaction và cũng không bảo đảm các thao tác qua một client khác sẽ nằm trong cùng transaction.

Không nên dùng native client để mở một kết nối database độc lập cho mỗi request. Hãy tận dụng cấu hình connection pool và vòng đời do Spring quản lý. Với SDK khác, kiểm tra quy tắc thread safety, async execution và resource cleanup trong tài liệu của chính client đó.

## 10. Kiểm thử code sử dụng native client

Native client làm code gắn với backend nên cần hai lớp kiểm thử:

1. **Unit test:** mock interface nội bộ như `VectorIndexDiagnostics` hoặc mock `PgVectorStore` để kiểm tra service nghiệp vụ không phụ thuộc SDK cụ thể.
2. **Integration test:** chạy backend thật hoặc Testcontainers phù hợp, lấy native client và xác nhận thao tác đặc thù hoạt động với schema/configuration hiện tại.

Với PGvector, có thể kiểm tra:

- `getNativeClient()` trả về `JdbcTemplate` khi cấu hình `PgVectorStore` hỗ trợ.
- Câu SQL dùng đúng schema và table name.
- Truy vấn chẩn đoán không thay đổi nội dung index.
- Các thao tác `VectorStore.add`, `similaritySearch` vẫn hoạt động sau khi bổ sung native diagnostics.
- Khi cấu hình backend khác, service không giả định rằng native client luôn là `JdbcTemplate`.

Không nên chỉ mock `Optional<JdbcTemplate>` rồi xem đó là bằng chứng rằng native client của backend thật hoạt động. Kiểu client, schema và khả năng tương thích cần được kiểm tra bằng integration test.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `Optional.empty()` | Implementation không cung cấp native client hoặc method mặc định được dùng | Kiểm tra adapter cụ thể và tài liệu API; có fallback qua `VectorStore` |
| `ClassCastException` khi gọi `get()` | Generic type được khai báo không khớp native client thực tế | Dùng đúng implementation hoặc nhận `Optional<?>` rồi kiểm tra `instanceof` |
| Không inject được `PgVectorStore` | Bean chỉ được expose theo cấu hình khác hoặc auto-configuration chưa được kích hoạt | Kiểm tra starter, cấu hình và loại bean thực tế |
| SQL báo không tìm thấy bảng | Dùng tên mặc định nhưng store cấu hình schema/table khác | Đồng bộ câu SQL với `schema-name` và `table-name` |
| Native SQL ghi xong nhưng similarity search không đúng | Ghi thiếu embedding, sai dimensions hoặc sai metadata | Dùng API ghi chung hoặc tuân thủ đầy đủ schema/embedding contract |
| Transaction không bao gồm thao tác native | Client khác `DataSource` hoặc transaction manager | Kiểm tra cấu hình transaction và connection context |

## 12. Checklist trước khi dùng getNativeClient()

- [ ] Đã xác nhận thao tác cần thiết chưa có API phù hợp trong `VectorStore` hoặc adapter.
- [ ] Đã biết rõ implementation vector store đang được inject.
- [ ] Đã tra kiểu native client cụ thể trong tài liệu của implementation.
- [ ] Đã xử lý `Optional.empty()`.
- [ ] Không dựa vào generic type như một kiểm tra runtime; dùng `Optional<?>` và `instanceof` khi backend có thể thay đổi.
- [ ] Native client được đóng gói trong adapter/service hạ tầng.
- [ ] Thao tác thông thường vẫn dùng `VectorStore` abstraction.
- [ ] Native SQL hoặc SDK call không làm sai schema, dimensions, metadata và quyền truy cập.
- [ ] Transaction, connection pool và vòng đời client đã được xác minh.
- [ ] Có unit test cho service nghiệp vụ và integration test cho thao tác native.
- [ ] Có metrics/log/tracing cho đường native nếu nó ảnh hưởng vận hành.

`getNativeClient()` là cầu nối giữa abstraction `VectorStore` và tính năng riêng của backend. Sử dụng nó khi có lý do kỹ thuật cụ thể, xác nhận đúng kiểu client và giới hạn phụ thuộc trong một adapter nhỏ. Cách này cho phép ứng dụng tận dụng khả năng đặc thù của PGvector hoặc nhà cung cấp khác mà vẫn giữ phần lớn luồng ingestion và retrieval dựa trên API chung của Spring AI.

## 13. Tài liệu tham khảo

- [Spring AI — VectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): hợp đồng `getNativeClient()`, `Optional<T>` và cảnh báo type erasure.
- [Spring AI — PGvector: Accessing the Native Client](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): ví dụ lấy `JdbcTemplate` từ `PgVectorStore`.
- [Spring AI — Coherence Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/coherence.html): ví dụ lấy Coherence `Session`.
- [Spring AI — Bedrock Knowledge Base Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/bedrock-knowledge-base.html): ví dụ lấy `BedrockAgentRuntimeClient`.
