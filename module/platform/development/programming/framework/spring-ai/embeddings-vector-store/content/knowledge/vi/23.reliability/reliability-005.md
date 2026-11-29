# Tránh giả định giao dịch bao trùm dịch vụ embeddings và kho dữ liệu

Trong một luồng ingestion của RAG, ứng dụng thường cập nhật dữ liệu nghiệp vụ, gọi `EmbeddingModel` để tạo vector rồi ghi `Document` vào `VectorStore`. Nhìn từ code, các thao tác này có thể nằm trong cùng một phương thức Java và phương thức đó có thể được đánh dấu `@Transactional`. Nhưng việc cùng nằm trong một lời gọi không làm chúng tự động trở thành một giao dịch nguyên tử.

Giao dịch Spring chỉ quản lý những tài nguyên tham gia vào transaction manager được chọn. Một transaction JDBC có thể rollback các câu SQL trên cùng `DataSource`; nó không thể hoàn tác một request HTTP đã gửi đến embedding provider, cũng không tự động rollback một lệnh ghi đã gửi qua gRPC đến Qdrant hoặc Milvus. Khi một bước thành công và bước tiếp theo thất bại, hệ thống có thể để lại trạng thái một phần.

Với `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần thiết kế ingestion như một quy trình có trạng thái, có thể retry và đối soát. Cơ sở dữ liệu nghiệp vụ giữ trạng thái nguồn và yêu cầu xử lý; embedding model và vector store được gọi ở các bước riêng; các lần ghi lại dùng ID ổn định và cơ chế upsert khi backend hỗ trợ.

## 1. Vì sao một phương thức @Transactional chưa tạo ra giao dịch xuyên suốt?

Hãy xem một luồng đơn giản:

```java
@Transactional
public void ingest(Document document) {
    documentRepository.save(toEntity(document));
    vectorStore.add(List.of(document));
}
```

`@Transactional` có thể mở transaction cho database mà `documentRepository` sử dụng. Tuy nhiên, `vectorStore.add(...)` thường thực hiện hai công việc khác nhau:

1. Dùng `EmbeddingModel` được cấu hình cho store để tạo embedding từ nội dung document.
2. Gửi document, metadata và vector đến backend vector store.

Embedding model có thể gọi một API bên ngoài qua HTTP, hoặc chạy trong process tùy implementation. Vector store có thể dùng JDBC, Redis, gRPC, HTTP hoặc một SDK riêng. Các lời gọi này không tự động được enlist vào transaction JDBC chỉ vì chúng được gọi bên trong một phương thức có `@Transactional`.

```mermaid
flowchart TD
    A[Phương thức @Transactional] --> B[Database nghiệp vụ]
    A --> C[EmbeddingModel]
    C --> D[Embedding provider / model runtime]
    A --> E[VectorStore]
    E --> F[Vector database]
    B --> G[Local transaction manager]
    G -. quản lý nếu cùng resource .-> B
    G -. không tự rollback .-> D
    G -. không tự enlist .-> F
```

Khi database rollback, transaction manager chỉ hoàn tác các thay đổi của resource mà nó đang quản lý. Một request embedding đã xử lý xong không bị thu hồi; chi phí API, quota hoặc log của provider có thể đã phát sinh. Một vector database bên ngoài có thể đã ghi document thành công dù database nghiệp vụ rollback.

## 2. @Transactional thực sự quản lý phạm vi nào?

Trong Spring Framework, `@Transactional` được thực thi thông qua proxy/AOP và một `TransactionManager` phù hợp. Với transaction imperative, manager thường là `PlatformTransactionManager`; với reactive pipeline, dùng `ReactiveTransactionManager`.

Một transaction manager quản lý các resource mà nó biết cách enlist và điều phối. Ví dụ:

| Resource | Transaction manager thường dùng | Có thể rollback cùng local JDBC transaction không? |
|---|---|---|
| JPA repository dùng cùng `DataSource`/transaction manager | `JpaTransactionManager` hoặc cấu hình tương ứng | Có, trong phạm vi resource được quản lý và cùng transaction |
| `JdbcTemplate` dùng cùng `DataSource` với `DataSourceTransactionManager` | `DataSourceTransactionManager` | Có; `JdbcTemplate` lấy connection theo cơ chế transaction-aware của Spring |
| `PgVectorStore` dùng cùng Spring-managed JDBC `DataSource` và transaction manager | Transaction manager JDBC tương ứng | Có thể tham gia local JDBC transaction nếu store thực sự dùng cùng `DataSource`/connection context |
| `PgVectorStore` dùng `DataSource` khác | Transaction manager của resource đó | Không tự động tham gia transaction của database nghiệp vụ |
| Qdrant qua gRPC client | Client/transaction riêng của Qdrant | Không tự động |
| Milvus qua gRPC client | Client/transaction riêng của Milvus | Không tự động |
| Redis qua Redis client | Redis command/protocol | Không tự động |
| Embedding provider qua HTTP | Không có JDBC transaction manager tương ứng | Không; request đã gửi không thể được JDBC rollback |

### 2.1. Local transaction chỉ bao phủ resource tương ứng

`DataSourceTransactionManager` quản lý một JDBC `DataSource`. Khi code dùng `JdbcTemplate` hoặc API Spring transaction-aware để truy cập đúng `DataSource`, các thao tác có thể dùng chung connection được gắn với transaction hiện tại. Một JDBC transaction không tự bao phủ một connection tới database khác hoặc một dịch vụ qua mạng.

Vì vậy, với `PgVectorStore`, có thể có một trường hợp đặc biệt: nếu vector store được cấu hình bằng cùng Spring-managed `DataSource` với repository nghiệp vụ và cùng transaction manager, câu lệnh ghi vector có thể tham gia local JDBC transaction. Cần xác minh cách tạo bean và `DataSource` thực tế. Điều đó vẫn không làm request `EmbeddingModel` trở thành một thao tác rollback được.

Với Qdrant, Milvus, Redis hoặc các vector service bên ngoài, hãy coi thao tác ghi là một lần gọi tới resource độc lập, trừ khi hệ thống đã có cơ chế transaction phân tán cụ thể được tài liệu hóa và cấu hình đầy đủ.

### 2.2. Nhiều transaction manager không tự tạo thành một giao dịch chung

Một ứng dụng có thể có nhiều transaction manager, ví dụ một manager cho database đơn hàng và một manager cho database phân tích. Chọn manager bằng `@Transactional("ordersTransactionManager")` chỉ định resource được quản lý cho phương thức đó. Nó không tự phối hợp manager còn lại.

Spring Boot hỗ trợ JTA để điều phối transaction phân tán giữa nhiều XA resource khi môi trường và các resource tương ứng hỗ trợ XA. Tuy nhiên, một API embedding HTTP hoặc vector database client thông thường không tự trở thành XA participant. Không nên coi JTA là cách chung để rollback mọi lời gọi AI và mọi vector store.

### 2.3. Transaction imperative gắn với thread; reactive gắn với Reactor context

Với `PlatformTransactionManager`, transaction thường được gắn với thread hiện tại. Nếu code khởi chạy `new Thread(...)`, `CompletableFuture`, `@Async` hoặc gửi công việc sang executor, transaction imperative hiện tại không tự truyền sang thread mới.

Với `ReactiveTransactionManager`, transaction context đi theo Reactor context trong cùng reactive pipeline, không dựa vào ThreadLocal. Tách pipeline hoặc tự gọi `subscribe()` bên trong luồng xử lý có thể làm mất ngữ cảnh mà bạn nghĩ đang được giữ.

Ngoài ra, ở chế độ proxy mặc định, lời gọi một phương thức `@Transactional` từ phương thức khác trong cùng object (self-invocation) không đi qua proxy nên không kích hoạt transaction advice. Hãy đặt ranh giới transaction ở service bean riêng hoặc dùng `TransactionTemplate` khi cần điều khiển tường minh.

## 3. Hiểu thứ tự công việc của Spring AI VectorStore

### 3.1. add() tự tạo embedding

`VectorStore.add(List<Document>)` nhận document dạng text, dùng `EmbeddingModel` được gắn với store để tạo vector rồi lưu document và vector. Vì thế, một lần `add(...)` có thể bao gồm một hoặc nhiều lần gọi embedding model theo batching strategy và một hoặc nhiều thao tác ghi backend.

Không nên suy ra rằng toàn bộ các batch embedding và các lần ghi vector đều là một transaction nguyên tử. Lỗi ở một batch hoặc một lần ghi có thể xảy ra sau khi một phần công việc đã hoàn tất.

### 3.2. upsert() nhận vector đã được tính trước

Từ Spring AI 2.1.0, `VectorStore.upsert(List<EmbeddedDocument>)` cho phép ứng dụng tự tạo embedding rồi gửi cặp document/vector tới store. `upsert` không gọi embedding model bên trong store; thao tác này dùng vector đã cung cấp và thay thế bản ghi theo ID ở những implementation hỗ trợ.

Điều đó giúp tách hai giai đoạn: gọi model và ghi vector. Tuy nhiên, `upsert` không phải một distributed transaction. API được hỗ trợ theo từng implementation; implementation mặc định có thể ném `UnsupportedOperationException`. Một lần gọi theo batch cũng không được bảo đảm transactionally atomic: backend có thể ghi một phần rồi mới trả lỗi. Với store hỗ trợ replace-by-ID, có thể retry toàn bộ batch bằng cùng ID để đưa dữ liệu về trạng thái mong muốn.

| API | Ai tạo embedding? | Ghi dữ liệu | Điều cần kiểm tra |
|---|---|---|---|
| `vectorStore.add(documents)` | Embedding model của store | Ghi document và vector | Lời gọi model và thao tác backend là các bước khác nhau; hành vi ID trùng phụ thuộc backend |
| `vectorStore.upsert(entries)` | Ứng dụng cung cấp vector | Thay thế theo ID ở store có hỗ trợ | Không phải mọi store đều hỗ trợ; batch có thể ghi một phần trước khi lỗi |

Không dùng `add()` như một hợp đồng idempotent chung. Nếu cần retry an toàn, kiểm tra backend có hỗ trợ `upsert` hay không và kiểm thử semantics ID trùng của phiên bản adapter đang dùng.

## 4. Các trạng thái sai lệch có thể xảy ra

Giả sử hệ thống lưu metadata tài liệu trong PostgreSQL và embedding trong Qdrant. Một thao tác ingestion có thể thất bại theo nhiều cách:

| Thời điểm lỗi | Database nghiệp vụ | Embedding provider | Vector store | Hệ quả |
|---|---|---|---|---|
| Trước khi gọi embedding | Có thể rollback | Chưa gọi | Chưa ghi | Không có embedding/vector mới |
| Provider trả embedding nhưng ghi vector lỗi | Transaction DB có thể rollback hoặc vẫn commit tùy luồng | Đã xử lý request | Chưa ghi hoặc ghi một phần | Có thể tốn chi phí embedding dù chưa có vector |
| Vector store ghi thành công nhưng DB commit thất bại | Rollback | Đã xử lý | Đã có vector | Có vector mồ côi hoặc không có trạng thái nguồn tương ứng |
| DB commit thành công nhưng vector store lỗi | Đã có bản ghi nguồn | Có thể đã xử lý | Thiếu vector | Tài liệu chưa truy xuất được |
| Vector store ghi thành công nhưng cập nhật trạng thái job lỗi | Trạng thái còn pending | Đã xử lý | Đã có vector | Worker retry có thể ghi lặp hoặc gọi embedding lại |
| Batch vector ghi một phần rồi lỗi | Có thể còn trạng thái pending | Có thể đã xử lý nhiều batch | Chỉ một phần chunk tồn tại | Cần retry có kiểm soát và đối soát từng chunk |

Điểm cốt lõi là **rollback của một resource không đảo ngược side effect đã xảy ra ở resource khác**. Một phương thức Java trả về exception cũng không chứng minh rằng mọi bước trước đó đều chưa ghi dữ liệu.

## 5. Anti-pattern: gọi embedding và vector store bên trong transaction dài

Ví dụ dưới đây dễ viết nhưng thường không phù hợp với ingestion production:

```java
@Service
public class DocumentIngestionService {

    private final SourceDocumentRepository sourceRepository;
    private final VectorStore vectorStore;

    public DocumentIngestionService(
        SourceDocumentRepository sourceRepository,
        VectorStore vectorStore
    ) {
        this.sourceRepository = sourceRepository;
        this.vectorStore = vectorStore;
    }

    @Transactional
    public void ingest(Document document) {
        sourceRepository.save(SourceDocumentEntity.from(document));

        // add() có thể gọi embedding provider rồi mới ghi vector store.
        vectorStore.add(List.of(document));
    }
}
```

Các rủi ro:

- Transaction của database nghiệp vụ có thể mở trong lúc chờ mạng hoặc chờ provider tạo embedding.
- Connection/lock có thể bị giữ lâu, làm tăng nguy cơ timeout, deadlock và cạn connection pool.
- Nếu vector store bên ngoài đã ghi xong nhưng commit database thất bại, vector vẫn tồn tại.
- Nếu database commit xong nhưng vector store thất bại, trạng thái nguồn và trạng thái index không đồng nhất.
- Retry toàn bộ phương thức có thể gọi embedding nhiều lần, phát sinh thêm chi phí và ghi trùng tùy backend.

Trường hợp `PgVectorStore` dùng cùng `DataSource` với transaction nghiệp vụ có thể giúp thao tác SQL ghi vector tham gia cùng local JDBC transaction. Nhưng request embedding vẫn không rollback được; hơn nữa việc gọi provider trong lúc transaction đang mở vẫn có thể giữ tài nguyên database lâu hơn cần thiết.

## 6. Tách giao dịch dữ liệu nguồn khỏi công việc indexing

Một thiết kế dễ phục hồi hơn chia ingestion thành các bước:

1. Trong một transaction ngắn, lưu dữ liệu nguồn với trạng thái `INDEX_PENDING` và ghi một outbox event.
2. Commit transaction. Từ thời điểm này, yêu cầu indexing đã được lưu bền vững cùng dữ liệu nguồn.
3. Worker lấy outbox event bằng một transaction ngắn và claim công việc bằng lease hoặc trạng thái xử lý.
4. Ngoài transaction, đọc nội dung, chunk tài liệu và gọi `EmbeddingModel`.
5. Ghi vector vào `VectorStore` bằng ID ổn định và upsert nếu backend hỗ trợ.
6. Trong một transaction ngắn khác, cập nhật trạng thái nguồn thành `INDEXED` và đánh dấu outbox event hoàn tất.
7. Nếu bước ngoài transaction thất bại, ghi trạng thái retry/failure trong transaction riêng và để worker xử lý lại.

```mermaid
flowchart TD
    A[API nhận tài liệu] --> B[TX 1: lưu Source + Outbox]
    B --> C[COMMIT]
    C --> D[Worker claim event bằng TX ngắn]
    D --> E[Đọc nguồn và chunk]
    E --> F[EmbeddingModel ngoài transaction]
    F --> G[VectorStore upsert ngoài transaction]
    G --> H[TX 2: đánh dấu INDEXED + COMPLETED]
    F -. lỗi .-> I[TX: schedule retry]
    G -. lỗi hoặc ghi một phần .-> I
    I --> D
```

Outbox không làm vector database và database nghiệp vụ trở thành một transaction. Nó bảo đảm rằng yêu cầu cần xử lý không bị mất khi transaction nguồn commit; worker có thể thực hiện lại các bước ngoài transaction theo chính sách retry.

## 7. Ghi dữ liệu nguồn và outbox trong cùng transaction

Ví dụ bảng outbox trong PostgreSQL:

```sql
CREATE TABLE document_ingestion_outbox (
    event_id UUID PRIMARY KEY,
    document_id UUID NOT NULL,
    document_version VARCHAR(80) NOT NULL,
    embedding_profile_id VARCHAR(120) NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until TIMESTAMPTZ,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    UNIQUE (document_id, document_version, embedding_profile_id, event_type)
);

CREATE INDEX document_ingestion_outbox_pending_idx
ON document_ingestion_outbox (next_attempt_at, created_at)
WHERE status IN ('PENDING', 'RETRY');
```

Transaction đầu tiên lưu document nguồn và yêu cầu indexing:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentCommandService {

    private final SourceDocumentRepository sourceRepository;
    private final IngestionOutboxRepository outboxRepository;

    public DocumentCommandService(
        SourceDocumentRepository sourceRepository,
        IngestionOutboxRepository outboxRepository
    ) {
        this.sourceRepository = sourceRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public UUID submit(CreateDocumentCommand command) {
        SourceDocument source = sourceRepository.save(
            SourceDocument.pending(command)
        );

        outboxRepository.save(
            IngestionOutboxEvent.pending(
                UUID.randomUUID(),
                source.getId(),
                source.getVersion(),
                command.embeddingProfileId(),
                "INDEX_DOCUMENT"
            )
        );

        return source.getId();
    }
}
```

`SourceDocument`, `IngestionOutboxEvent` và repository trong ví dụ là kiểu dữ liệu của ứng dụng. Điều quan trọng là hai thao tác ghi dùng cùng database và cùng transaction manager. Nếu transaction rollback, cả bản ghi nguồn và outbox event đều rollback. Nếu commit, worker có thể tìm thấy yêu cầu ngay cả khi process API dừng trước khi gửi thông báo.

Một dispatcher có thể polling bảng outbox hoặc dùng CDC/message relay. Nếu dùng message broker, outbox relay mới là thành phần gửi message; không gửi message trực tiếp giữa transaction trước khi commit rồi giả định broker sẽ rollback cùng database.

## 8. Worker xử lý embedding và vector store ngoài transaction

Worker nên giữ các transaction claim/complete ngắn. Việc đọc file, gọi embedding provider, chờ rate limit và ghi sang vector database diễn ra ngoài transaction của database nghiệp vụ.

```java
import java.util.List;
import java.util.UUID;
import java.util.stream.IntStream;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Component;

@Component
public class DocumentIndexWorker {

    private final IngestionStateService stateService;
    private final SourceDocumentReader sourceReader;
    private final DocumentChunker chunker;
    private final EmbeddingModel embeddingModel;
    private final BatchingStrategy batchingStrategy;
    private final VectorStore vectorStore;

    public DocumentIndexWorker(
        IngestionStateService stateService,
        SourceDocumentReader sourceReader,
        DocumentChunker chunker,
        EmbeddingModel embeddingModel,
        BatchingStrategy batchingStrategy,
        VectorStore vectorStore
    ) {
        this.stateService = stateService;
        this.sourceReader = sourceReader;
        this.chunker = chunker;
        this.embeddingModel = embeddingModel;
        this.batchingStrategy = batchingStrategy;
        this.vectorStore = vectorStore;
    }

    public void handle(UUID eventId) {
        // Mỗi phương thức stateService mở một transaction ngắn ở bean riêng.
        IngestionClaim claim = stateService.claim(eventId);
        if (claim == null) {
            return; // Event đã được worker khác claim hoặc đã hoàn tất.
        }

        try {
            SourceDocument source = sourceReader.load(
                claim.documentId(), claim.documentVersion()
            );

            List<Document> chunks = chunker.split(source);

            // Có thể gọi provider từ xa; không nằm trong DB transaction.
            List<float[]> vectors = embeddingModel.embed(
                chunks, null, batchingStrategy
            );

            List<EmbeddedDocument> entries = IntStream.range(0, chunks.size())
                .mapToObj(i -> new EmbeddedDocument(chunks.get(i), vectors.get(i)))
                .toList();

            // Chỉ dùng nếu vector store hiện tại hỗ trợ upsert.
            vectorStore.upsert(entries);

            stateService.markIndexedAndComplete(
                eventId, claim.documentId(), claim.documentVersion(), chunks.size()
            );
        }
        catch (RuntimeException ex) {
            stateService.scheduleRetry(eventId, ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
```

Đây là skeleton minh họa ranh giới công việc; `IngestionStateService` cần là một Spring bean riêng với các phương thức `@Transactional` cho claim, hoàn tất và schedule retry. Đặt transaction ở bean riêng giúp lời gọi đi qua proxy. Không đánh dấu toàn bộ `handle(...)` là `@Transactional`.

Ví dụ dùng `EmbeddingModel.embed(List<Document>, EmbeddingOptions, BatchingStrategy)` để tách bước tạo vector khỏi bước ghi. `EmbeddedDocument` ghép mỗi document với vector tương ứng. `VectorStore.upsert(...)` chỉ dùng được nếu implementation hỗ trợ; nếu không, cần thiết kế thao tác ghi idempotent theo API native của backend hoặc dùng một adapter có semantics phù hợp.

## 9. Vì sao cần ID ổn định và idempotency?

Outbox và worker thường cung cấp **at-least-once delivery**: cùng một event có thể được xử lý nhiều lần. Worker có thể bị dừng sau khi vector store ghi thành công nhưng trước khi cập nhật outbox thành `COMPLETED`. Khi khởi động lại, worker nhận lại event và phải có cách tránh tạo dữ liệu trùng.

Một ID chunk ổn định có thể được tạo từ các thành phần:

```text
chunk_id = UUID(source_id + source_version + embedding_profile_id + chunking_version + chunk_index)
```

Hoặc dùng hash ổn định từ `source_id`, version, nội dung chunk và embedding profile. Không dùng ID ngẫu nhiên mới cho mỗi lần retry nếu muốn thao tác ghi có thể thay thế bản cũ.

Các khóa idempotency nên được phân biệt:

| Khóa | Dùng để làm gì? |
|---|---|
| `event_id` | Nhận diện một yêu cầu xử lý trong outbox |
| `document_id + version` | Nhận diện phiên bản nguồn cần lập chỉ mục |
| `chunk_id` | Nhận diện chunk trong vector store |
| `embedding_cache_key` | Tái sử dụng vector nếu cùng nội dung và cùng embedding profile |
| `attempt_id` | Truy vết một lần thực thi cụ thể |

### 9.1. Ưu tiên upsert có replace-by-ID

Spring AI 2.1.0 định nghĩa `upsert` theo semantics thay thế bản ghi cùng ID ở các store có hỗ trợ. Nếu batch upsert lỗi, một số document có thể đã được ghi trước khi exception được ném. Khi đó, retry toàn bộ batch bằng cùng ID sẽ an toàn hơn nếu backend implementation thực sự hỗ trợ replace-by-ID.

Không giả định `add(...)` cũng có semantics như vậy. Hành vi ID trùng phụ thuộc backend. Hãy kiểm tra adapter và API native, đặc biệt khi dùng retry sau timeout không rõ lệnh ghi đã thành công hay chưa.

### 9.2. Embedding request cũng có thể bị lặp

Nếu provider đã tạo embedding nhưng worker mất kết nối trước khi lưu kết quả, lần retry có thể gọi provider lần nữa. Transaction database không thể hoàn lại chi phí hoặc quota của lần gọi đầu.

Với workload có chi phí embedding cao, có thể lưu kết quả embedding tạm thời hoặc cache theo khóa:

```text
embedding_cache_key = hash(
  normalized_text,
  provider,
  model_id,
  model_revision,
  dimensions,
  task_type,
  preprocessing_version
)
```

Chỉ tái sử dụng vector khi toàn bộ profile tương thích. Nếu model, task type hoặc preprocessing thay đổi, phải tạo cache key mới. Không lưu secret/API key trong cache key hay metadata.

## 10. Mô hình trạng thái và retry

Thay vì chỉ có một boolean `indexed`, nên lưu trạng thái đủ để worker và vận hành biết công việc đang ở bước nào.

| Trạng thái | Ý nghĩa | Bước tiếp theo |
|---|---|---|
| `PENDING` | Nguồn đã lưu, đang chờ worker | Claim job |
| `PROCESSING` | Worker đã claim bằng lease | Đọc nguồn, chunk và embed |
| `EMBEDDED` | Vector đã được tạo hoặc lấy từ cache | Ghi vector store |
| `VECTOR_WRITTEN` | Vector store đã xác nhận ghi | Cập nhật trạng thái nghiệp vụ |
| `INDEXED` | Toàn bộ chunk của version đã sẵn sàng | Cho phép retrieval dùng version này |
| `RETRY` | Lỗi có thể thử lại | Đợi `next_attempt_at` |
| `FAILED` | Lỗi không thể tự khôi phục hoặc vượt retry policy | Cần xử lý vận hành |
| `DELETE_PENDING` | Nguồn đã yêu cầu xóa index | Xóa vector theo ID/filter |
| `DELETED` | Vector của version đã được xác nhận xóa | Kết thúc lifecycle |

Worker cần có lease hoặc cơ chế claim nguyên tử để nhiều instance không xử lý cùng event đồng thời ngoài ý muốn. Lease có thời hạn giúp thu hồi công việc nếu worker chết giữa chừng. Mỗi lần gia hạn lease hoặc claim lại cần xác minh trạng thái và version của nguồn.

Retry nên phân biệt lỗi tạm thời và lỗi vĩnh viễn:

- **Có thể retry:** timeout mạng, HTTP 429, lỗi dịch vụ tạm thời, database connection reset, vector store unavailable.
- **Cần xử lý cấu hình/dữ liệu:** dimensions sai, metadata không hợp lệ, document vượt giới hạn token, schema/index không khớp, quyền truy cập bị từ chối.
- **Không retry vô hạn:** lỗi dữ liệu không thể sửa, document đã bị xóa hoặc version đã lỗi thời, model không còn khả dụng.

Áp dụng exponential backoff có jitter, giới hạn số lần retry và lưu `last_error`, `attempts`, `next_attempt_at`. Với lỗi cần người vận hành, chuyển sang `FAILED` hoặc dead-letter queue và có thao tác replay sau khi sửa nguyên nhân.

## 11. Cập nhật và xóa tài liệu cũng là quy trình nhiều bước

### 11.1. Thay phiên bản tài liệu

Không nên ghi đè nội dung nguồn, xóa vector cũ và tạo vector mới trong một transaction giả định bao trùm tất cả hệ thống.

Một chiến lược an toàn là versioning:

1. Lưu version mới ở trạng thái `INDEX_PENDING` và tạo outbox event.
2. Chunk, embed và ghi vector cho version mới với ID chứa version.
3. Kiểm tra số chunk và khả năng truy xuất của version mới.
4. Trong một transaction nguồn ngắn, chuyển `active_version` sang version mới.
5. Phát sinh outbox event xóa vector version cũ.
6. Worker xóa vector cũ và đánh dấu `DELETED` khi hoàn tất.

Trong thời gian chuyển đổi, truy vấn phải filter theo `active_version` hoặc trạng thái hiện hành để không trộn version cũ và mới. Nếu hệ thống không thể chấp nhận kết quả cũ, cần có bước kiểm tra trạng thái/version trước khi đưa document vào context gửi cho LLM.

### 11.2. Xóa tài liệu

Khi người dùng yêu cầu xóa, transaction nguồn nên ghi tombstone hoặc trạng thái `DELETE_PENDING` và outbox event xóa. Worker xóa vector theo danh sách `chunk_id` hoặc metadata filter có scope rõ ràng. Sau khi backend xác nhận hoàn tất theo semantics của nó, worker cập nhật trạng thái `DELETED`.

Không nên đánh dấu xóa hoàn tất ngay khi chỉ gửi lệnh delete nếu backend xử lý bất đồng bộ hoặc chỉ trả acknowledgement. Cần hiểu API của backend có yêu cầu chờ operation, consistency level hoặc xác minh lại bằng truy vấn hay không.

Trong thời gian xóa đang chờ, query path cần loại tài liệu có tombstone hoặc version không còn active. Như vậy, dữ liệu cũ không tiếp tục xuất hiện trong RAG chỉ vì lệnh xóa vector chưa hoàn tất.

## 12. Compensation và saga khi một bước đã thành công

Khi không có transaction phân tán, hãy mô hình hóa ingestion như một saga/process manager. Mỗi bước có trạng thái thành công/thất bại và có hành động tiếp tục hoặc bù trừ.

| Bước đã thành công | Bước tiếp theo thất bại | Hành động phục hồi |
|---|---|---|
| Lưu source + outbox | Worker chưa chạy | Outbox giữ công việc để xử lý lại |
| Embedding provider tạo vector | Ghi vector thất bại | Retry ghi; nếu không giữ vector, có thể phải gọi model lại hoặc lấy từ cache |
| Ghi một phần batch vector | Batch còn lại thất bại | Retry toàn batch bằng stable IDs nếu upsert replace-by-ID được hỗ trợ; nếu không, đối soát từng chunk |
| Ghi vector thành công | Cập nhật trạng thái DB thất bại | Retry cập nhật trạng thái; không tạo ID mới; chạy reconciliation nếu trạng thái không rõ |
| Chuyển active version | Xóa version cũ thất bại | Tiếp tục retry xóa theo outbox; query vẫn lọc active version |
| Xóa vector một phần | Worker dừng | Retry delete theo ID/filter; xác minh dữ liệu còn lại |

Không phải mọi side effect đều có compensation hoàn hảo. Không thể “hoàn tác” chi phí API embedding; chỉ có thể tránh gọi lại không cần thiết bằng cache hoặc checkpoint. Với vector store, hành động bù trừ thường là upsert lại đúng nội dung, xóa các chunk đã ghi hoặc rebuild một generation mới.

## 13. @TransactionalEventListener và outbox khác nhau thế nào?

`@TransactionalEventListener` với phase mặc định `AFTER_COMMIT` giúp listener chỉ chạy sau khi transaction nguồn commit thành công. Nó hữu ích để tách logic phụ ra khỏi transaction chính:

```java
@Component
public class DocumentIndexRequestedListener {

    private final IndexJobScheduler scheduler;

    public DocumentIndexRequestedListener(IndexJobScheduler scheduler) {
        this.scheduler = scheduler;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(DocumentSaved event) {
        scheduler.wake(event.documentId(), event.version());
    }
}
```

Listener này chỉ là tín hiệu đánh thức worker. Nếu process dừng sau khi transaction commit nhưng trước khi listener được xử lý, event in-memory có thể không được thực thi. Vì vậy, không nên coi `@TransactionalEventListener` đơn lẻ là một durable queue.

Có thể dùng transactional outbox hoặc Spring Modulith Event Publication Registry. Registry của Spring Modulith lưu publication record trong transaction nguồn và đánh dấu hoàn tất khi listener thành công; publication thất bại có thể được resubmit theo cơ chế của registry. Đây là lựa chọn phù hợp khi ứng dụng đã sử dụng Spring Modulith và muốn quản lý application event bền vững.

Lưu ý: listener `AFTER_COMMIT` chạy sau khi transaction gốc đã commit. Nếu listener cần ghi thêm dữ liệu nghiệp vụ, hãy mở transaction mới cho phần ghi đó (ví dụ qua một service riêng với `REQUIRES_NEW` khi phù hợp). Không giả định các thay đổi ghi sau commit sẽ được commit vào transaction cũ.

## 14. Khi nào cân nhắc JTA/XA?

JTA có thể điều phối nhiều resource hỗ trợ XA trong cùng một distributed transaction, ví dụ một XA datasource và một XA messaging resource được cấu hình đúng với `JtaTransactionManager`.

Tuy nhiên, không nên chọn JTA chỉ để cố gắng làm embedding provider và vector store thành một transaction:

- HTTP embedding API không tham gia XA prepare/commit/rollback.
- SDK/gRPC client của vector database thường không cung cấp XA resource để JTA enlist.
- Distributed transaction làm tăng độ phức tạp, timeout và vận hành; nó cũng không biến side effect không hỗ trợ XA thành rollback được.
- Ingestion thường là công việc dài, có retry và batching; giữ transaction phân tán trong thời gian gọi model có thể làm giảm khả năng phục hồi.

Với phần lớn hệ thống RAG, outbox + worker + idempotent upsert + reconciliation dễ vận hành hơn. Chỉ dùng JTA khi tất cả participant thật sự hỗ trợ XA, lợi ích atomicity là bắt buộc và nhóm vận hành có thể quản lý transaction coordinator.

## 15. Kiểm thử lỗi tại từng ranh giới transaction

Một bài test chỉ xác nhận `@Transactional` rollback một repository không đủ để kiểm tra toàn bộ ingestion. Hãy mô phỏng lỗi sau từng side effect:

| Kịch bản | Cách tạo lỗi | Điều cần xác minh |
|---|---|---|
| Transaction nguồn rollback | Ném exception trước commit | Source row và outbox row đều không tồn tại |
| Worker dừng sau khi claim | Dừng process trước embedding | Lease hết hạn và event có thể được claim lại |
| Embedding provider timeout | Mock timeout hoặc trả 429 | Source vẫn tồn tại, outbox được retry, không có transaction DB dài bị giữ |
| Embedding thành công, vector write lỗi | VectorStore mock ném exception | Job retry; chi phí embedding được theo dõi hoặc vector được lấy từ cache |
| Vector write thành công, update trạng thái lỗi | Ném exception khi mark complete | Retry không tạo document trùng; stable ID/upsert hoạt động |
| Upsert batch ghi một phần | Backend test double ghi vài entry rồi ném lỗi | Retry toàn batch hoặc đối soát từng chunk theo semantics backend |
| Xóa vector thành công nhưng cập nhật DB lỗi | Lỗi ở bước complete delete | Retry delete an toàn và trạng thái cuối cùng hội tụ |
| Hai worker nhận cùng event | Chạy đồng thời cùng event ID | Chỉ một worker claim lease hợp lệ hoặc cả hai thao tác đều idempotent |
| Version mới hoàn tất nhưng version cũ chưa xóa | Làm delete worker lỗi | Query chỉ trả active version; outbox delete còn pending |

### Kiểm tra transaction thật

Để kiểm tra JDBC rollback, dùng integration test với database thật hoặc Testcontainers và xác minh dữ liệu từ một connection khác sau khi transaction kết thúc. Không chỉ mock repository rồi kết luận transaction hoạt động.

Với vector store bên ngoài, kiểm tra trạng thái backend sau khi ứng dụng ném exception. Điều đó giúp phát hiện trường hợp phương thức trả lỗi nhưng một phần document đã được ghi. Test retry bằng cùng ID và kiểm tra số bản ghi cuối cùng.

## 16. Metrics và log cần có

Độ tin cậy của ingestion không chỉ là số lần API trả 200. Cần đo tiến độ và độ lệch giữa nguồn với vector index.

| Nhóm | Metrics/log nên theo dõi |
|---|---|
| Outbox | Số event `PENDING`, `PROCESSING`, `RETRY`, `FAILED`; tuổi event lâu nhất; số lần claim lại |
| Embedding | Request count, latency, batch size, token usage, provider error, rate limit và chi phí ước lượng |
| Vector store | Số document/chunk ghi thành công, lỗi, partial batch, upsert/delete latency và timeout |
| Trạng thái nguồn | Số document `INDEX_PENDING`, `INDEXED`, `DELETE_PENDING`, `FAILED` |
| Consistency | Số chunk nguồn thiếu vector, vector mồ côi, version lệch và thời gian hội tụ |
| Retry | Attempt count, backoff duration, dead-letter count và nguyên nhân lỗi cuối |
| Tài nguyên | DB connection pool active/pending, transaction duration, lock wait, worker concurrency và queue depth |

Log cần có `event_id`, `document_id`, `document_version`, `chunk_id`, `embedding_profile_id`, `attempt_id` và `vector_store_name` để truy vết một lần ingestion xuyên suốt. Không ghi API key, token hoặc toàn bộ nội dung tài liệu nhạy cảm vào log.

## 17. Checklist thiết kế ingestion có độ tin cậy

- [ ] Đã xác định transaction manager nào quản lý database nghiệp vụ.
- [ ] Đã xác minh resource nào thực sự tham gia transaction đó.
- [ ] Không giả định embedding API hoặc vector database client tự rollback theo JDBC transaction.
- [ ] Không giữ transaction dài trong lúc chờ embedding provider hoặc vector store bên ngoài.
- [ ] Source row và outbox event được ghi trong cùng local transaction.
- [ ] Worker claim/complete job bằng các transaction ngắn.
- [ ] Event và chunk có ID ổn định; retry không tạo ID mới.
- [ ] Đã kiểm tra `upsert` có được backend/adapter hỗ trợ và có replace-by-ID semantics.
- [ ] Không giả định batch upsert là atomic; đã có retry/đối soát partial write.
- [ ] Embedding result có thể cache/checkpoint nếu chi phí retry đáng kể.
- [ ] Có trạng thái `INDEX_PENDING`, `INDEXED`, `RETRY`, `FAILED`, `DELETE_PENDING` và `DELETED`.
- [ ] Có backoff, lease, dead-letter và quy trình replay.
- [ ] Query chỉ sử dụng document version đang active và còn quyền truy cập.
- [ ] Delete và version replacement được xử lý qua workflow có thể retry.
- [ ] Đã kiểm thử lỗi sau từng bước embedding, vector write và database update.
- [ ] Có reconciliation và metrics để phát hiện source/vector store lệch nhau.

Không có một `@Transactional` đơn lẻ nào tự biến database nghiệp vụ, embedding provider và mọi vector store thành một giao dịch nguyên tử. Hãy giới hạn transaction vào các resource thực sự được transaction manager quản lý, lưu yêu cầu indexing bằng outbox, thực hiện embedding/vector write ngoài transaction dài, rồi dùng stable IDs, upsert phù hợp, retry và reconciliation để hệ thống hội tụ về trạng thái đúng.

## 18. Tài liệu tham khảo

- [Spring AI 2.1.0 GA — VectorStore và embeddings](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): API vector store và các thay đổi trong Spring AI 2.1.0.
- [Spring AI 2.1 — Using Your Own Embeddings](https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/): `add`, `upsert`, replace-by-ID và lưu ý batch write không bảo đảm transactionally atomic.
- [Spring AI — EmbeddingModel API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, embed một document hoặc batch và `BatchingStrategy`.
- [Spring AI — VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `add`, `upsert`, delete và read-only retriever.
- [Spring Framework 7 — Declarative Transaction Implementation](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-decl-explained.html): proxy, transaction manager, imperative/thread-bound và reactive transaction context.
- [Spring Framework 7 — Synchronizing Resources with Transactions](https://docs.spring.io/spring/reference/7.0/data-access/transaction/tx-resource-synchronization.html): `DataSourceTransactionManager`, `JdbcTemplate`, `DataSourceUtils` và resource synchronization.
- [Spring Framework 7 — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/7.0/data-access/transaction/event.html): `@TransactionalEventListener` và các phase của transaction.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, lưu publication trong transaction và retry publication chưa hoàn tất.
- [Spring Boot 4.2 — Distributed Transactions with JTA](https://docs.spring.io/spring-boot/reference/io/jta.html): `JtaTransactionManager` và các XA resource.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): ghi outbox trong transaction nguồn, relay, duplicate delivery và idempotent consumer.
