# Khôi phục sau lỗi giữa batch và khả năng chạy tiếp

Trong pipeline Retrieval-Augmented Generation (RAG), lập chỉ mục thường xử lý hàng trăm hoặc hàng nghìn chunk theo từng batch. Một batch có thể đi qua nhiều bước: tạo embedding, ghi vector, cập nhật trạng thái và lưu tiến độ. Nếu worker dừng giữa chừng vì timeout, mất kết nối, hết quota hoặc tiến trình bị khởi động lại, hệ thống cần biết chính xác phần nào đã hoàn tất để tiếp tục mà không bỏ sót dữ liệu hoặc tạo bản ghi trùng.

Với Spring AI, `Document` mang nội dung và metadata, `EmbeddingModel` tạo vector, còn `VectorStore` cung cấp thao tác thêm và tìm kiếm tài liệu. Các abstraction này không tự quản lý toàn bộ tiến độ của một job lập chỉ mục dài hạn. Ứng dụng cần một cơ chế checkpoint bền vững, định danh chunk ổn định, quy tắc retry và bước đối soát để có thể phục hồi sau lỗi giữa batch.

## 1. Vì sao batch có thể dừng ở trạng thái không rõ ràng?

Giả sử một job có 10.000 chunk, chia thành 100 batch, mỗi batch 100 chunk. Worker đã gửi batch thứ 37 tới embedding provider và ghi vector store, nhưng bị dừng trước khi cập nhật tiến độ vào database. Khi chạy lại, hệ thống không biết batch 37 đã ghi thành công hay chưa.

Các cửa sổ lỗi thường gặp:

1. **Trước khi gọi embedding:** worker đã nhận batch nhưng chưa gửi request. Batch chưa có kết quả và cần được chạy lại.
2. **Trong khi gọi embedding:** request timeout. Provider có thể đã xử lý nhưng response không tới worker; trạng thái kết quả chưa rõ.
3. **Sau khi nhận embedding, trước khi ghi vector:** vector đã có trong bộ nhớ nhưng chưa được lưu bền vững. Worker chết thì phải tạo lại embedding hoặc lấy từ cache bền vững.
4. **Trong khi ghi vector:** một phần bản ghi có thể đã được ghi, phần còn lại thất bại. Không được giả định cả batch luôn thành công hoặc thất bại nguyên tử.
5. **Sau khi ghi vector, trước khi ghi checkpoint:** vector đã tồn tại nhưng trạng thái job vẫn báo chưa hoàn tất. Chạy lại có thể tạo bản ghi trùng nếu thao tác ghi không idempotent.
6. **Sau khi checkpoint nhưng trước khi phát sự kiện tiếp theo:** job có thể đã hoàn thành một bước nhưng hệ thống điều phối chưa nhận được thông báo.

Nguyên nhân không chỉ là lỗi kỹ thuật. Worker có thể bị triển khai lại, máy chủ hết tài nguyên, database tạm mất kết nối, provider trả HTTP 429, vector store bảo trì hoặc người vận hành chủ động hủy job.

## 2. Nguyên tắc thiết kế khả năng chạy tiếp

Một pipeline có thể phục hồi cần giữ được bốn điều:

- **Tiến độ bền vững:** trạng thái và checkpoint phải được lưu ngoài bộ nhớ worker, để tiến trình mới có thể đọc lại sau khi restart.
- **Định danh ổn định:** cùng một tài liệu, phiên bản và quy tắc chunking phải tạo ra cùng `chunkId` khi xử lý lại.
- **Thao tác lặp an toàn:** nếu một batch được chạy nhiều lần, kết quả cuối cùng không tạo vector trùng hoặc làm hỏng index.
- **Đối soát được:** hệ thống có thể so sánh manifest nguồn với vector store để phát hiện chunk thiếu, thừa hoặc sai phiên bản.

Không nên dựa vào biến đếm trong bộ nhớ như `currentBatch = 37`. Giá trị đó mất khi tiến trình dừng và không cho biết các chunk trong batch đã ghi đến đâu. Cũng không nên chỉ lưu số batch cuối cùng nếu thao tác ghi một batch có thể thành công một phần.

Mục tiêu thực tế thường là **at-least-once execution kết hợp idempotent writes**: một đơn vị công việc có thể được thực hiện lại, nhưng kết quả ghi phải có tính lặp an toàn. Hệ thống phân tán khó bảo đảm exactly-once xuyên qua embedding provider, database checkpoint và vector store vì các hệ thống này không cùng một transaction. Thiết kế nên chấp nhận khả năng gọi lại và kiểm soát tác động của lần chạy lại.

## 3. Xác định đơn vị checkpoint

Checkpoint nên đặt ở đơn vị nhỏ nhất mà ứng dụng có thể nhận biết và phục hồi độc lập. Với RAG, có thể quản lý nhiều cấp:

| Cấp | Định danh | Trạng thái cần lưu |
|---|---|---|
| Job | `jobId` | Tổng số tài liệu/chunk, generation, trạng thái tổng thể |
| Tài liệu | `sourceId` + `sourceVersion` | Đã đọc, đã chunk, số chunk thành công/thất bại |
| Batch | `batchId` | Chunk range hoặc danh sách chunk, lần thử, trạng thái batch |
| Chunk | `chunkId` | Đã embedding, đã ghi vector, lỗi cuối cùng |
| Generation/index | `indexGeneration` | Đang xây dựng, sẵn sàng, đang hoạt động hoặc thất bại |

Nếu vector store chỉ cung cấp thao tác batch mà không trả kết quả từng bản ghi, có thể lưu checkpoint theo batch nhưng cần dùng ID xác định và đối soát sau khi ghi. Nếu adapter hỗ trợ kết quả theo từng item, lưu trạng thái theo chunk sẽ giúp chạy lại chính xác hơn.

Một manifest có thể gồm các trường:

| Trường | Mục đích |
|---|---|
| `jobId` | Định danh lần chạy lập chỉ mục |
| `sourceId`, `sourceVersion` | Xác định tài liệu nguồn và snapshot |
| `chunkId` | Khóa ổn định của chunk |
| `contentHash` | Phát hiện nội dung chunk thay đổi |
| `chunkerVersion` | Xác định quy tắc chia đoạn |
| `embeddingModelId`, `embeddingConfigVersion` | Xác định cấu hình vector |
| `indexGeneration` | Xác định collection/index đích |
| `status` | `PENDING`, `IN_PROGRESS`, `INDEXED`, `RETRY_WAIT`, `FAILED` |
| `attemptCount`, `lastErrorCode` | Theo dõi retry và lỗi |
| `updatedAt`, `leaseUntil` | Phục hồi worker chết và chống xử lý đồng thời |

`chunkId` nên ổn định trong cùng source version và chunker version. `indexGeneration` phân biệt nơi ghi. Khi đổi embedding model, tạo generation mới và ghi manifest riêng để không nhầm vector của hai model.

## 4. Mô hình trạng thái job và chunk

Job có thể có các trạng thái `QUEUED`, `RUNNING`, `PAUSED`, `COMPLETED`, `COMPLETED_WITH_ERRORS`, `FAILED` và `CANCELLED`. Chunk có vòng đời chi tiết hơn:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS: Worker nhận lease
    IN_PROGRESS --> INDEXED: Vector đã xác minh
    IN_PROGRESS --> RETRY_WAIT: Lỗi tạm thời
    IN_PROGRESS --> FAILED: Lỗi không thể retry
    RETRY_WAIT --> PENDING: Đến thời điểm thử lại
    IN_PROGRESS --> PENDING: Lease hết hạn
    FAILED --> PENDING: Người vận hành cho phép retry
    INDEXED --> [*]
```

`IN_PROGRESS` cần có lease hoặc thời hạn sở hữu. Nếu worker bị dừng mà không kịp ghi trạng thái thất bại, lease hết hạn cho phép worker khác nhận lại chunk. Khi gia hạn lease, worker phải xác minh vẫn đang sở hữu lease đó; nếu không, worker cũ có thể tiếp tục ghi sau khi worker mới đã nhận việc.

Trạng thái `INDEXED` chỉ được ghi sau khi ứng dụng có bằng chứng vector đã được ghi thành công theo hợp đồng của adapter. Nếu vector store không cung cấp xác nhận đủ chi tiết, hãy ghi trạng thái `WRITE_SUBMITTED` hoặc `VERIFY_PENDING`, rồi chạy bước kiểm tra ID trong store trước khi đánh dấu hoàn tất.

## 5. Tạo batch xác định và lưu manifest

Batch cần được tạo theo thứ tự ổn định. Không chia batch dựa trên thứ tự không xác định từ một collection hoặc truy vấn không có `ORDER BY`, vì cùng một job có thể tạo ra batch khác sau khi chạy lại.

Một cách tạo batch:

1. Lấy danh sách chunk đã chuẩn hóa, sắp xếp theo `sourceId`, `sourceVersion` và `chunkIndex`.
2. Tạo `chunkId` xác định từ nguồn, phiên bản, chunker version, vị trí và checksum nội dung.
3. Ghi manifest của toàn bộ chunk trước khi bắt đầu embedding.
4. Chia manifest thành batch có ID ổn định, ví dụ dựa trên `jobId` và số thứ tự batch.
5. Chỉ worker nhận được lease mới được xử lý batch/chunk.

Ví dụ khóa batch:

```text
batchId = SHA256(jobId + indexGeneration + batchSequence)
chunkId = SHA256(sourceId + sourceVersion + chunkerVersion + ordinal + contentHash)
```

Không dùng vị trí trong một danh sách được sắp xếp ngẫu nhiên làm định danh lâu dài. Khi thêm tài liệu mới, manifest của job mới có thể có batch khác; điều quan trọng là ID chunk của nội dung đã tồn tại vẫn xác định được theo quy tắc đã chọn.

## 6. Ghi checkpoint bền vững

Checkpoint thường được lưu trong database quan hệ hoặc một kho trạng thái bền vững khác. Ví dụ schema tối giản:

```sql
CREATE TABLE rag_index_job (
    job_id              VARCHAR(100) PRIMARY KEY,
    index_generation    VARCHAR(100) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    total_chunks        BIGINT NOT NULL,
    indexed_chunks      BIGINT NOT NULL DEFAULT 0,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE rag_index_chunk (
    job_id              VARCHAR(100) NOT NULL,
    chunk_id            VARCHAR(200) NOT NULL,
    source_id           VARCHAR(200) NOT NULL,
    source_version      VARCHAR(200) NOT NULL,
    index_generation    VARCHAR(100) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    lease_owner         VARCHAR(100),
    lease_until         TIMESTAMP,
    last_error_code     VARCHAR(100),
    updated_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (job_id, chunk_id)
);
```

Đây là schema minh họa. Trong hệ thống thực tế, cần index các cột dùng để tìm việc `PENDING` hoặc lease hết hạn, thêm khóa ngoại nếu phù hợp và lưu `contentHash`, `chunkerVersion`, model/config version để hỗ trợ đối soát. Không nhất thiết phải lưu toàn bộ nội dung chunk trong bảng checkpoint nếu nội dung có thể được đọc lại từ nguồn bền vững.

Khi worker nhận một chunk, cập nhật trạng thái bằng một thao tác có điều kiện, ví dụ chỉ đổi từ `PENDING` hoặc lease hết hạn sang `IN_PROGRESS`. Điều kiện cập nhật phải bảo đảm hai worker không cùng nhận một chunk. Có thể dùng row locking, `UPDATE ... WHERE status = 'PENDING'`, `SKIP LOCKED` hoặc cơ chế lease tương đương tùy database.

Sau khi ghi vector thành công, cập nhật `INDEXED` trong checkpoint. Cập nhật bộ đếm job nên dựa trên chuyển trạng thái thực tế, tránh cộng tăng mỗi lần retry. Ví dụ, chỉ tăng `indexed_chunks` khi trạng thái chuyển từ chưa hoàn tất sang `INDEXED` lần đầu.

## 7. Thiết kế ghi vector idempotent

Đây là điểm quan trọng nhất để phục hồi sau lỗi ở cửa sổ “vector đã ghi nhưng checkpoint chưa cập nhật”. Khi chạy lại, cùng một chunk phải được nhận diện là cùng một bản ghi.

Với Spring AI, có thể đặt `chunkId` làm `Document.id` và giữ `sourceId`, `sourceVersion`, `indexGeneration` trong metadata:

```java
Document document = Document.builder()
    .id(chunk.chunkId())
    .text(chunk.text())
    .metadata(Map.of(
        "sourceId", chunk.sourceId(),
        "sourceVersion", chunk.sourceVersion(),
        "chunkerVersion", chunk.chunkerVersion(),
        "indexGeneration", generationId,
        "contentHash", chunk.contentHash()
    ))
    .build();

vectorStore.add(List.of(document));
```

Đoạn mã minh họa cách mang ID và metadata tới vector store. Cần xác minh adapter cụ thể xử lý ID trùng như thế nào: upsert, ghi đè, từ chối hay tạo bản ghi mới. Không phải mọi triển khai `VectorStore` đều có cùng ngữ nghĩa ghi. Nếu adapter không bảo đảm upsert theo ID, ứng dụng cần dùng API upsert riêng, xóa theo ID trước khi thêm lại, hoặc duy trì một lớp mapping/kiểm soát trùng phù hợp.

Khi retry một chunk, không tạo ID mới ngẫu nhiên. Nếu `chunkId` đổi mỗi lần chạy, vector store không thể nhận ra đó là cùng nội dung và sẽ tích lũy bản sao. Đồng thời, không tái sử dụng một `chunkId` cho nội dung khác; checksum và source version giúp phát hiện thay đổi.

Nếu cần tạo vector trước rồi mới ghi, hãy lưu kết quả embedding trong cache bền vững với khóa gồm `chunkId`, `embeddingModelId` và `embeddingConfigVersion`. Khi worker chết sau khi embedding nhưng trước khi ghi, worker mới có thể tái sử dụng vector đúng cấu hình. Không tái sử dụng vector của model khác chỉ vì số chiều giống nhau.

## 8. Trình tự xử lý một batch

Một luồng xử lý có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Đọc manifest] --> B[Claim chunk bằng lease]
    B --> C[Đọc text và kiểm tra version/hash]
    C --> D[Embedding theo batch]
    D --> E[Ghi VectorStore bằng ID ổn định]
    E --> F[Xác minh kết quả ghi]
    F --> G[Commit checkpoint INDEXED]
    G --> H{Còn chunk?}
    H -->|Có| B
    H -->|Không| I[Đối soát job]
    D -->|Lỗi| J[Phân loại lỗi]
    E -->|Lỗi hoặc không rõ kết quả| J
    J --> K{Có thể retry?}
    K -->|Có| L[RETRY_WAIT và backoff]
    K -->|Không| M[FAILED hoặc quarantine]
    L --> B
```

Các bước nên được thực hiện theo thứ tự:

1. Claim chunk/batch bằng lease có thời hạn.
2. Kiểm tra manifest và xác nhận source version, content hash cùng pipeline version vẫn khớp.
3. Đọc nội dung từ nguồn bền vững hoặc cache đã xác minh.
4. Tạo embedding bằng model/config của generation đích.
5. Ghi vector vào đúng collection/index, dùng ID ổn định.
6. Xác minh kết quả ghi theo khả năng của adapter.
7. Commit checkpoint và cập nhật metric tiến độ.
8. Giải phóng lease hoặc để lease hết hạn theo cơ chế quản lý worker.

Nếu ghi vector thành công nhưng checkpoint thất bại, giữ chunk ở trạng thái chưa hoàn tất. Khi chạy lại, thao tác ghi idempotent sẽ đưa index về trạng thái mong muốn rồi checkpoint mới được cập nhật. Đây là cách xử lý an toàn cho cửa sổ lỗi không thể giải quyết bằng transaction phân tán.

## 9. Phân loại lỗi và chiến lược retry

Không phải lỗi nào cũng nên retry. Phân loại theo khả năng phục hồi giúp tránh vòng lặp vô ích:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Tạm thời từ provider | HTTP 429, 5xx, timeout | Retry với exponential backoff và jitter |
| Mạng hoặc vector store | Connection reset, database tạm unavailable | Retry có giới hạn; kiểm tra lại trạng thái ghi trước khi gửi lại |
| Lỗi cấu hình | Sai dimension, thiếu credential, collection không tồn tại | Dừng job hoặc generation; yêu cầu sửa cấu hình |
| Lỗi dữ liệu | Chunk rỗng, metadata bắt buộc thiếu, token vượt giới hạn | Đánh dấu chunk lỗi; sửa dữ liệu hoặc quy tắc chunking |
| Quyền truy cập | Nguồn trả 401/403 hoặc quyền bị thu hồi | Không retry vô hạn; kiểm tra identity/policy |
| Lỗi không rõ kết quả | Request timeout sau khi gửi ghi vector | Đối soát theo ID trước khi retry |
| Hết quota | Token hoặc dung lượng vượt quota | Tạm dừng job hoặc chuyển trạng thái chờ quota |

Exponential backoff có thể dùng thời gian chờ tăng dần theo số lần thử, có jitter để nhiều worker không đồng loạt retry. Giới hạn cả số lần thử và tổng thời gian. Nếu provider trả `Retry-After`, nên tôn trọng giá trị đó trong phạm vi chính sách job.

Khi hết retry budget, chuyển chunk sang `FAILED` hoặc dead-letter queue kèm `errorCode`, số lần thử và correlation ID. Không ghi toàn bộ nội dung tài liệu hoặc secret vào thông tin lỗi. Người vận hành có thể sửa nguyên nhân rồi phát lệnh retry có kiểm soát.

## 10. Xử lý batch thành công một phần

Một batch có 100 chunk có thể ghi thành công 96 chunk và thất bại 4 chunk. Nếu adapter chỉ trả lỗi chung, không nên đánh dấu cả batch `INDEXED` chỉ vì phần lớn đã thành công. Cũng không nhất thiết phải xóa 96 vector đã ghi nếu thao tác ghi là idempotent.

Các chiến lược:

- **Theo dõi từng chunk:** lưu kết quả từng item, chỉ retry các chunk chưa hoàn tất.
- **Đối soát theo ID:** nếu chỉ biết batch lỗi chung, truy vấn vector store theo danh sách ID để xác định chunk đã tồn tại rồi retry phần thiếu.
- **Retry toàn batch có idempotency:** chạy lại tất cả chunk nếu adapter upsert theo ID và chi phí lặp chấp nhận được.
- **Ghi vào generation staging:** chưa công bố index cho tới khi toàn bộ chunk bắt buộc đạt trạng thái hợp lệ.

Không xóa toàn bộ vector của batch khi một chunk thất bại nếu các chunk còn lại đã được xác minh và vẫn cần thiết. Việc xóa/ghi lại toàn bộ có thể tạo thêm lỗi và làm tăng chi phí embedding. Chỉ dùng chiến lược rollback batch nếu adapter và quy trình có thể xác định chính xác những bản ghi do batch đó tạo ra.

## 11. Khôi phục worker chết và tránh xử lý đồng thời

Worker có thể chết khi đang giữ một batch. Lease giúp worker khác tiếp quản sau một khoảng thời gian. Một record lease nên có `leaseOwner`, `leaseUntil` và có thể có `leaseVersion` hoặc fencing token tăng dần.

Khi worker A nhận chunk, nó được cấp token 41. Lease hết hạn, worker B nhận lại và được cấp token 42. Nếu A tỉnh lại sau đó, mọi cập nhật checkpoint từ A phải bị từ chối vì token 41 cũ hơn token hiện tại. Fencing token ngăn worker cũ ghi đè trạng thái do worker mới quản lý.

Nếu vector store không hỗ trợ fencing token, vẫn cần idempotent write theo chunk ID và kiểm soát version nguồn. Worker cũ có thể gửi một lần ghi muộn; thao tác đó không được phép ghi nội dung cũ đè lên phiên bản mới. Có thể tách index generation theo job/version hoặc kiểm tra metadata version trước khi chấp nhận kết quả.

Không đặt lease ngắn hơn thời gian xử lý batch bình thường. Nếu một batch có thể chạy lâu do OCR hoặc provider chậm, worker cần heartbeat gia hạn lease. Nếu không thể gia hạn, worker phải dừng trước khi tiếp tục thao tác ghi.

## 12. Khởi động lại job và chọn phần việc còn thiếu

Khi job được khởi động lại, không nên chạy lại toàn bộ từ đầu theo mặc định. Một quy trình resume:

1. Đọc job và xác minh `indexGeneration`, embedding model/config cùng chunker version.
2. Tìm chunk `PENDING`, `RETRY_WAIT` đã đến hạn hoặc `IN_PROGRESS` có lease hết hạn.
3. Bỏ qua chunk đã `INDEXED` nếu metadata và generation còn khớp.
4. Claim một lượng chunk có giới hạn bằng lease mới.
5. Kiểm tra lại nguồn, checksum và version trước khi tạo embedding.
6. Xử lý và cập nhật checkpoint theo từng chunk hoặc batch có kết quả chi tiết.
7. Tiếp tục đến khi không còn việc đủ điều kiện; tổng hợp lỗi còn lại.

Nếu nguồn đã thay đổi sau khi manifest được tạo, không được âm thầm xử lý nội dung mới dưới `sourceVersion` cũ. Hãy hủy hoặc tạo job mới cho version mới, hoặc cập nhật manifest theo một quy tắc version hóa rõ ràng. Nếu embedding model hoặc index generation thay đổi, chunk chưa hoàn tất của job cũ không được chuyển sang index mới mà thiếu quy trình migration.

Ví dụ truy vấn các chunk cần tiếp tục trong SQL:

```sql
SELECT job_id, chunk_id, source_id, source_version
FROM rag_index_chunk
WHERE job_id = :jobId
  AND (
      status IN ('PENDING', 'RETRY_WAIT')
      OR (status = 'IN_PROGRESS' AND lease_until < CURRENT_TIMESTAMP)
  )
ORDER BY source_id, chunk_id
FETCH FIRST 100 ROWS ONLY;
```

Đây là truy vấn minh họa; cú pháp giới hạn số dòng và cách khóa phụ thuộc database. Trong hệ nhiều worker, cần claim bằng thao tác nguyên tử thay vì chỉ `SELECT` rồi mới `UPDATE`, nếu không hai worker có thể cùng đọc và xử lý một chunk.

## 13. Ví dụ điều phối với Spring AI

Có thể đóng gói phần xử lý một batch trong service. Ví dụ dưới đây tập trung vào ranh giới giữa ghi vector và checkpoint:

```java
@Service
public class IndexBatchProcessor {

    private final VectorStore vectorStore;
    private final IndexCheckpointRepository checkpoints;

    public IndexBatchProcessor(
        VectorStore vectorStore,
        IndexCheckpointRepository checkpoints
    ) {
        this.vectorStore = vectorStore;
        this.checkpoints = checkpoints;
    }

    public void process(ClaimedBatch batch) {
        List<Document> documents = batch.chunks().stream()
            .map(this::toDocument)
            .toList();

        try {
            vectorStore.add(documents);
            checkpoints.markIndexed(
                batch.jobId(),
                batch.chunkIds(),
                batch.leaseToken()
            );
        } catch (RuntimeException exception) {
            checkpoints.scheduleRetry(
                batch.jobId(),
                batch.chunkIds(),
                batch.leaseToken(),
                classifyError(exception)
            );
            throw exception;
        }
    }

    private Document toDocument(Chunk chunk) {
        return Document.builder()
            .id(chunk.chunkId())
            .text(chunk.text())
            .metadata(Map.of(
                "sourceId", chunk.sourceId(),
                "sourceVersion", chunk.sourceVersion(),
                "indexGeneration", chunk.indexGeneration(),
                "embeddingModelId", chunk.embeddingModelId(),
                "contentHash", chunk.contentHash()
            ))
            .build();
    }
}
```

Các kiểu `ClaimedBatch`, `IndexCheckpointRepository`, `Chunk` và `classifyError` là thành phần minh họa của ứng dụng, không phải API Spring AI. Ví dụ giả định `VectorStore` đã được cấu hình với `EmbeddingModel` của generation tương ứng. `markIndexed` cần kiểm tra lease token và chỉ chuyển những chunk chưa hoàn tất sang `INDEXED`.

Trong production, không nên bắt mọi lỗi rồi đánh dấu retry cùng một cách. Hãy phân loại lỗi, kiểm tra trạng thái ghi nếu kết quả không rõ ràng và bảo đảm `scheduleRetry` không ghi đè trạng thái `INDEXED` do worker khác đã xác minh. Nếu `vectorStore.add` có thể ghi một phần, repository không nên đánh dấu toàn bộ chunk thành công chỉ dựa trên việc không nhận exception chung; cần hiểu hợp đồng của adapter và bổ sung đối soát.

Lưu ý thêm: `VectorStore.add(...)` thường gọi embedding model được cấu hình với vector store rồi lưu vector. Nếu ứng dụng tự gọi `EmbeddingModel` trước, cần dùng đúng API ghi vector đã có embedding của adapter hoặc một lớp lưu trữ tùy chỉnh; tránh vô tình embedding hai lần.

## 14. Đối soát sau khi phục hồi

Job chỉ nên chuyển `COMPLETED` khi các điều kiện đã được xác minh. Đối soát có thể kiểm tra:

- Số chunk trong manifest bằng số chunk đã `INDEXED` theo generation.
- Không còn chunk `PENDING`, `IN_PROGRESS` với lease hợp lệ hoặc `RETRY_WAIT` chưa xử lý.
- Các chunk `FAILED` đã được xử lý theo chính sách: sửa và retry, loại bỏ có lý do hoặc chấp nhận một phần được phê duyệt.
- Mỗi vector có `sourceId`, `sourceVersion`, `chunkId`, `indexGeneration` và metadata quyền truy cập cần thiết.
- Không có vector của version đã bị thu hồi hoặc generation khác trong collection đang hoạt động.
- Checksum và nội dung của chunk khớp manifest.

Nếu vector store hỗ trợ truy vấn theo ID hoặc metadata filter, dùng chúng để kiểm tra các chunk quan trọng. Với tập dữ liệu lớn, có thể đối soát theo lô và lưu báo cáo kết quả thay vì tải toàn bộ index về ứng dụng.

Trạng thái cuối nên phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| `COMPLETED` | Tất cả chunk bắt buộc đã được ghi và xác minh |
| `COMPLETED_WITH_ERRORS` | Job hoàn thành theo chính sách cho phép một phần, còn lỗi đã được ghi nhận |
| `PAUSED` | Job tạm dừng, còn việc có thể tiếp tục |
| `FAILED` | Job không thể tiếp tục nếu chưa sửa cấu hình hoặc dữ liệu |
| `CANCELLED` | Job bị hủy theo yêu cầu có kiểm soát |

Không dùng `COMPLETED` cho job có chunk bắt buộc chưa được lập chỉ mục. Nếu sản phẩm cho phép index một phần, trạng thái và thông tin hiển thị phải nói rõ phạm vi dữ liệu đã được nạp.

## 15. Quan sát tiến độ và cảnh báo

Để vận hành khả năng resume, cần đo cả tiến độ lẫn độ trễ của từng giai đoạn:

| Metric | Ý nghĩa |
|---|---|
| `chunks_total` | Tổng chunk trong manifest |
| `chunks_indexed` | Chunk đã ghi và xác minh |
| `chunks_retry_wait` | Chunk đang chờ retry |
| `chunks_failed` | Chunk lỗi không thể tự phục hồi |
| `batch_duration` | Thời gian xử lý một batch |
| `embedding_latency` | Độ trễ provider embedding |
| `vector_write_latency` | Độ trễ ghi vector store |
| `checkpoint_lag` | Khoảng cách giữa ghi vector và cập nhật checkpoint |
| `lease_expired_count` | Số chunk bị worker bỏ dở |
| `resume_count` | Số lần job phải tiếp tục sau gián đoạn |
| `duplicate_write_count` | Số lần thao tác ghi gặp ID đã tồn tại |

Log cần có `jobId`, `batchId`, `chunkId`, `indexGeneration`, `attemptCount` và correlation ID. Không ghi nội dung tài liệu, API key hoặc token vào log mặc định. Cảnh báo khi job không có tiến triển, lease hết hạn tăng bất thường, retry vượt ngưỡng hoặc số chunk lỗi vượt chính sách.

## 16. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ lưu số batch cuối cùng trong bộ nhớ | Restart làm mất tiến độ hoặc xử lý sai batch | Lưu manifest và checkpoint bền vững |
| Ghi vector rồi mới tạo ID ngẫu nhiên | Retry tạo bản ghi trùng | Tạo chunk ID xác định trước khi ghi |
| Đánh dấu cả batch thành công dù một phần thất bại | Job báo hoàn tất nhưng index thiếu dữ liệu | Theo dõi kết quả từng chunk hoặc đối soát theo ID |
| Cập nhật checkpoint trước khi vector được ghi | Job báo hoàn tất nhưng vector không tồn tại | Chỉ commit `INDEXED` sau xác minh write |
| Retry vô hạn mọi loại lỗi | Job tốn tài nguyên và không bao giờ kết thúc | Phân loại lỗi, giới hạn retry và dead-letter |
| Hai worker cùng xử lý một chunk | Ghi đè hoặc cập nhật trạng thái không nhất quán | Claim nguyên tử, lease và fencing token |
| Không kiểm tra source version khi resume | Index trộn nội dung cũ và mới | Xác minh version/hash trước khi xử lý |
| Dùng chung checkpoint giữa hai generation | Trạng thái index model cũ bị nhầm với model mới | Gắn checkpoint với generation và model config |
| Xem timeout ghi là chắc chắn thất bại | Retry mù có thể nhân bản vector | Đối soát ID trước khi gửi lại |

## 17. Checklist triển khai khả năng resume

1. Tạo `jobId`, `indexGeneration` và manifest bất biến trước khi xử lý.
2. Dùng `sourceId`, `sourceVersion`, `chunkId`, `contentHash` và version pipeline để định danh dữ liệu.
3. Lưu trạng thái chunk/batch trong kho bền vững, không chỉ trong bộ nhớ worker.
4. Claim việc bằng transaction hoặc lease có thời hạn; dùng fencing token nếu cần chống worker cũ.
5. Chia batch ổn định và giới hạn kích thước/concurrency theo provider và vector store.
6. Ghi vector với ID ổn định và xác minh ngữ nghĩa upsert của adapter.
7. Chỉ đánh dấu `INDEXED` sau khi ghi được xác nhận; đối soát khi kết quả không rõ.
8. Phân loại lỗi, dùng backoff/jitter, giới hạn retry và dead-letter cho lỗi kéo dài.
9. Khi restart, chỉ claim chunk còn thiếu hoặc lease hết hạn; xác minh version/hash trước khi tiếp tục.
10. Đối soát manifest với vector store trước khi công bố generation.
11. Theo dõi checkpoint lag, retry, lease expiry, batch latency và số chunk lỗi.
12. Kiểm thử các cửa sổ lỗi: trước embedding, sau embedding, giữa vector write và sau write nhưng trước checkpoint.

Khả năng chạy tiếp không đến từ việc nhớ worker đã dừng ở batch số mấy. Nó đến từ manifest có định danh ổn định, checkpoint được lưu bền vững và thao tác ghi vector an toàn khi lặp lại. Khi Spring AI `VectorStore` được kết hợp với cơ chế lease, retry có phân loại và đối soát, pipeline RAG có thể tiếp tục sau sự cố mà không phải lập chỉ mục lại toàn bộ và vẫn giữ được tính nhất quán của dữ liệu.
