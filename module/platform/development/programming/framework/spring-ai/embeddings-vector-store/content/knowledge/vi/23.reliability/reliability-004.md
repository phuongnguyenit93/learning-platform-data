# Thiết kế điểm tiếp tục cho đợt nhập liệu bị gián đoạn

Một đợt nhập liệu vector có thể kéo dài từ vài phút đến nhiều giờ. Trong thời gian đó, ứng dụng có thể gặp lỗi mạng, embedding provider bị giới hạn tốc độ, Milvus/Redis/PostgreSQL tạm thời không phục vụ, container bị khởi động lại hoặc tiến trình bị dừng giữa một batch. Nếu không lưu tiến độ bền vững, ứng dụng phải chạy lại từ đầu, tốn chi phí embeddings và có nguy cơ tạo dữ liệu trùng hoặc bỏ sót chunk.

**Điểm tiếp tục (checkpoint)** là trạng thái bền vững cho biết mỗi phần dữ liệu trong một ingestion job đã đi đến bước nào. Khi tiến trình khởi động lại, nó đọc checkpoint, lấy những phần chưa hoàn tất và tiếp tục xử lý. Với Spring AI, có thể dùng **VectorStore** để ghi Document và một kho trạng thái riêng để quản lý job, chunk, lần thử và kết quả xác minh.

Thiết kế đáng tin cậy cần phối hợp ba cơ chế: định danh chunk ổn định để phát lại an toàn, checkpoint được ghi sau khi vector store xác nhận ghi thành công, và quy trình retry có kiểm soát. Vì checkpoint database và vector database thường không nằm trong cùng một transaction, hệ thống nên thiết kế theo hướng **at-least-once delivery với thao tác ghi idempotent**, thay vì giả định có thể bảo đảm exactly-once xuyên hai hệ thống.

## 1. Vì sao ingestion cần checkpoint?

Một pipeline ingestion thường gồm:

1. Đọc nguồn dữ liệu.
2. Chuẩn hóa và chia tài liệu thành chunk.
3. Tạo embeddings bằng EmbeddingModel.
4. Ghi Document, vector và metadata vào VectorStore.
5. Kiểm tra dữ liệu đã sẵn sàng để truy xuất.
6. Đánh dấu nguồn hoặc generation đã hoàn tất.

Nếu job xử lý 100.000 chunk và lỗi ở chunk thứ 80.000, việc chạy lại toàn bộ có thể lặp lại hàng chục nghìn lần gọi embedding và ghi vector. Checkpoint giúp chỉ xử lý phần chưa hoàn tất.

Checkpoint còn giải quyết các tình huống khó hơn việc tiến trình bị dừng:

- Một batch ghi được một phần rồi request timeout.
- Vector store đã nhận dữ liệu nhưng ứng dụng mất phản hồi.
- Ứng dụng ghi vector thành công nhưng chết trước khi cập nhật checkpoint.
- Hai worker cùng nhìn thấy một chunk chưa hoàn tất.
- Tài liệu nguồn thay đổi trong khi job cũ đang chạy.
- Model embedding hoặc cấu hình chunking thay đổi giữa hai lần chạy.
- Backend nhận ghi thành công nhưng dữ liệu chưa lập tức xuất hiện trong search do cơ chế consistency hoặc indexing bất đồng bộ.

Một biến đếm trong RAM hoặc một file log không đủ để giải quyết các tình huống này. Tiến độ phải được lưu ở nơi tồn tại qua lần restart và có thể đối chiếu với từng chunk.

## 2. Phân biệt job, source, chunk và checkpoint

Nên tách bốn khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Ingestion job | Một lần chạy theo một snapshot và pipeline cụ thể | Import knowledge base tháng 11 |
| Source | Tài liệu nguồn cần lập chỉ mục | handbook.pdf |
| Chunk | Một đoạn nhỏ được tạo từ source | chunk 12 của handbook.pdf |
| Checkpoint | Trạng thái xử lý bền vững của chunk hoặc batch | chunk 12 đã ghi vào vector store |

Một source có thể có nhiều phiên bản. Mỗi phiên bản có thể tạo nhiều chunk. Một ingestion job có thể xử lý một hoặc nhiều source, nhưng mỗi chunk cần có định danh ổn định trong phạm vi generation.

Không nên chỉ lưu một trường lastProcessedIndex nếu pipeline chạy song song. Ví dụ chunk 1 và 3 đã xong nhưng chunk 2 lỗi; nếu checkpoint ghi chỉ số lớn nhất là 3, lần tiếp tục có thể bỏ qua chunk 2. Hãy lưu trạng thái từng chunk hoặc chỉ dùng watermark khi bảo đảm xử lý tuần tự và watermark chỉ tiến qua một dãy liên tục đã hoàn tất.

## 3. Kiến trúc checkpoint bền vững

Một kiến trúc phổ biến dùng relational database để quản lý trạng thái job, còn vector database lưu embeddings và Document:

~~~mermaid
flowchart TD
    S["Nguồn tài liệu và source version"] --> P["Tạo chunk manifest"]
    P --> C["Checkpoint database"]
    C --> W["Worker claim batch"]
    W --> E["EmbeddingModel"]
    E --> V["Spring AI VectorStore"]
    V --> D["Vector database"]
    V --> A["Ghi nhận write thành công"]
    A --> C
    C --> R["Resume sau restart"]
    R --> W
    D --> Q["Verify count / sample / search"]
    Q --> G["Activate generation"]
~~~

Các thành phần:

- **Chunk manifest:** danh sách chunk cần xử lý, ID, thứ tự, source version và hash nội dung.
- **Checkpoint repository:** lưu trạng thái chunk, số lần thử, lease và lỗi gần nhất.
- **Worker:** claim một nhóm chunk, ghi vector và cập nhật checkpoint.
- **VectorStore:** ghi Document qua Spring AI.
- **Verifier:** kiểm tra dữ liệu đã ghi và có thể truy xuất theo yêu cầu backend.
- **Generation manager:** chuyển phiên bản dữ liệu sang trạng thái active sau khi hoàn tất.

Checkpoint database có thể là PostgreSQL hoặc một relational database mà ứng dụng đã vận hành. Không nhất thiết dùng chính vector store làm nơi lưu checkpoint: trạng thái ingestion cần truy vấn theo job, khóa đồng thời, retry và lịch sử lỗi, vốn là các thao tác phù hợp với kho trạng thái có transaction.

## 4. Thiết kế schema lưu checkpoint

### 4.1. Bảng ingestion job

Job lưu thông tin để lần chạy tiếp theo biết chính xác pipeline nào đã tạo ra dữ liệu:

~~~sql
CREATE TABLE vector_ingestion_job (
    job_id               UUID PRIMARY KEY,
    source_id            TEXT NOT NULL,
    source_version       TEXT NOT NULL,
    pipeline_fingerprint TEXT NOT NULL,
    target_collection    TEXT NOT NULL,
    target_namespace     TEXT,
    status               VARCHAR(32) NOT NULL,
    total_chunks         INTEGER,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at           TIMESTAMPTZ,
    completed_at         TIMESTAMPTZ,
    last_error           TEXT,
    UNIQUE (source_id, source_version, pipeline_fingerprint)
);
~~~

Trường source_version nên phản ánh snapshot nguồn, chẳng hạn ETag, revision, version từ hệ thống tài liệu hoặc checksum của nội dung đã chuẩn hóa. Nếu nguồn thay đổi, tạo version/job mới thay vì tiếp tục dùng checkpoint của snapshot cũ.

### 4.2. Bảng checkpoint theo chunk

~~~sql
CREATE TABLE vector_ingestion_checkpoint (
    job_id          UUID NOT NULL REFERENCES vector_ingestion_job(job_id),
    chunk_id        TEXT NOT NULL,
    chunk_index     INTEGER NOT NULL,
    content_hash    CHAR(64) NOT NULL,
    payload_ref     TEXT,
    status          VARCHAR(32) NOT NULL,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    lease_owner     TEXT,
    lease_token     UUID,
    lease_until     TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ,
    last_error      TEXT,
    written_at      TIMESTAMPTZ,
    verified_at     TIMESTAMPTZ,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, chunk_id)
);

CREATE INDEX idx_vector_checkpoint_resume
ON vector_ingestion_checkpoint (job_id, status, chunk_index);
~~~

Ý nghĩa các field:

| Field | Mục đích |
|---|---|
| job_id | Liên kết chunk với ingestion job |
| chunk_id | ID ổn định dùng khi ghi vector |
| chunk_index | Thứ tự chunk trong source version |
| content_hash | Phát hiện payload thay đổi ngoài dự kiến |
| payload_ref | Vị trí lưu nội dung chunk bền vững nếu không lưu trực tiếp trong bảng |
| status | Trạng thái xử lý hiện tại |
| attempt_count | Số lần worker đã thử |
| lease_owner | Worker đang giữ quyền xử lý |
| lease_token | Token phân biệt lần claim để worker cũ không ghi đè trạng thái worker mới |
| lease_until | Thời điểm lease hết hạn |
| next_attempt_at | Thời điểm sớm nhất chunk được phép retry sau backoff |
| last_error | Lỗi gần nhất đã được rút gọn và loại bỏ dữ liệu nhạy cảm |
| written_at | Thời điểm vector store xác nhận ghi |
| verified_at | Thời điểm bước xác minh hoàn tất |

Nếu payload không nằm trong checkpoint table, payload_ref phải trỏ đến nơi lưu bền vững như object storage hoặc staging table. Không chỉ giữ nội dung chunk trong bộ nhớ của worker; khi restart, worker phải tái tạo được đúng payload từ source snapshot hoặc manifest.

## 5. Thiết kế trạng thái và chuyển trạng thái

Một state machine đơn giản cho từng chunk:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: claim
    RETRYABLE_FAILED --> PROCESSING: retry
    PROCESSING --> WRITTEN: vector store accepted
    PROCESSING --> RETRYABLE_FAILED: transient error
    PROCESSING --> PERMANENT_FAILED: non-retryable error
    PROCESSING --> PROCESSING: lease expired / reclaim
    WRITTEN --> VERIFIED: readback or consistency check
    VERIFIED --> [*]
~~~

Các trạng thái có ý nghĩa:

- **PENDING:** đã có trong manifest, chưa được xử lý.
- **PROCESSING:** một worker đang giữ lease.
- **RETRYABLE_FAILED:** gặp lỗi tạm thời, có thể thử lại.
- **PERMANENT_FAILED:** lỗi dữ liệu hoặc cấu hình cần người xử lý.
- **WRITTEN:** vector store đã xác nhận thao tác ghi.
- **VERIFIED:** bước xác minh theo chính sách job đã đạt.

Job tổng thể có thể dùng các trạng thái PREPARING, RUNNING, VERIFYING, COMPLETED, FAILED và CANCELLED. Chỉ chuyển job sang COMPLETED khi mọi chunk bắt buộc đã đạt trạng thái cần thiết, không còn chunk bị bỏ sót và bước xác minh đã hoàn thành.

Không đánh dấu VERIFIED ngay khi VectorStore.add(...) trả về. Một số backend có xử lý indexing hoặc consistency bất đồng bộ; write accepted và search visible là hai sự kiện khác nhau.

## 6. Tạo ID ổn định để replay an toàn

Khi retry, cùng một chunk phải được nhận diện bằng cùng một ID. Nếu mỗi lần chạy tạo ID ngẫu nhiên, một lần ghi bị timeout nhưng thực tế đã thành công có thể tạo bản ghi thứ hai ở lần retry.

ID chunk nên được tạo từ các thành phần ổn định:

- Tenant hoặc phạm vi dữ liệu.
- Source ID.
- Source version.
- Chunker version.
- Embedding pipeline fingerprint hoặc generation ID.
- Chunk index và content hash.

Ví dụ:

~~~text
tenant-a:handbook:v7:chunker-v2:chunk-0012:8d5f...
~~~

Trong production, có thể hash các thành phần này thành ID cố định để tránh ID quá dài hoặc chứa thông tin nguồn. Ví dụ Java:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class StableChunkId {

    private StableChunkId() {
    }

    public static String create(
            String tenantId,
            String sourceId,
            String sourceVersion,
            String chunkerVersion,
            String pipelineFingerprint,
            int chunkIndex,
            String contentHash
    ) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            update(digest, tenantId);
            update(digest, sourceId);
            update(digest, sourceVersion);
            update(digest, chunkerVersion);
            update(digest, pipelineFingerprint);
            update(digest, Integer.toString(chunkIndex));
            update(digest, contentHash);
            return HexFormat.of().formatHex(digest.digest());
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static void update(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(bytes.length)
                .array());
        digest.update(bytes);
    }
}
~~~

Độ ổn định của ID phụ thuộc vào việc các thành phần đầu vào được chuẩn hóa giống nhau giữa các lần chạy. Nếu chunker thay đổi, chunk index hoặc content hash có thể đổi; đó là generation mới chứ không phải tiếp tục job cũ.

ID ổn định chỉ tạo nền tảng cho idempotency. Cần xác nhận backend thực hiện upsert/replace theo ID như thế nào. Nếu adapter hoặc backend không bảo đảm ghi lại cùng ID sẽ thay thế bản ghi cũ, hãy dùng native upsert hoặc cơ chế generation riêng. Không giả định mọi implementation của VectorStore có cùng semantics khi ID trùng.

## 7. Pipeline ghi và cập nhật checkpoint đúng thứ tự

Thứ tự quan trọng nhất:

1. Claim chunk và commit trạng thái PROCESSING trong checkpoint database.
2. Gọi VectorStore để ghi Document.
3. Chỉ sau khi thao tác ghi được xác nhận, cập nhật checkpoint thành WRITTEN.
4. Sau bước readback/consistency verification, cập nhật VERIFIED.

Không cập nhật checkpoint thành WRITTEN trước khi gọi vector store. Nếu worker chết sau khi đánh dấu xong nhưng trước khi ghi vector, lần chạy sau sẽ bỏ qua dữ liệu chưa tồn tại.

Ngược lại, nếu vector store đã ghi xong nhưng worker chết trước khi cập nhật checkpoint, chunk sẽ được claim lại sau khi lease hết hạn. Khi đó ID ổn định và upsert idempotent giúp ghi lại cùng logical record an toàn.

Checkpoint database và vector store thường không chia sẻ transaction. Vì vậy, không thể chỉ dùng một annotation @Transactional quanh cả hai thao tác để tạo distributed atomic commit. Hãy coi trường hợp write thành công nhưng checkpoint chưa kịp cập nhật là tình huống bình thường mà hệ thống phải phục hồi được.

## 8. Claim batch bằng lease và khóa đồng thời

Khi có nhiều worker, không để hai worker cùng xử lý một chunk. Một cách triển khai là claim các hàng checkpoint trong transaction ngắn, dùng khóa hàng và lease có thời hạn.

Ví dụ PostgreSQL:

~~~sql
WITH picked AS (
    SELECT job_id, chunk_id
    FROM vector_ingestion_checkpoint
    WHERE job_id = :job_id
      AND (
          status = 'PENDING'
          OR (
              status = 'RETRYABLE_FAILED'
              AND (next_attempt_at IS NULL OR next_attempt_at <= now())
          )
          OR (
              status = 'PROCESSING'
              AND lease_until < now()
          )
      )
    ORDER BY chunk_index
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE vector_ingestion_checkpoint AS checkpoint
SET status = 'PROCESSING',
    lease_owner = :worker_id,
    lease_token = :lease_token,
    lease_until = now() + make_interval(secs => :lease_seconds),
    next_attempt_at = NULL,
    attempt_count = attempt_count + 1,
    updated_at = now()
FROM picked
WHERE checkpoint.job_id = picked.job_id
  AND checkpoint.chunk_id = picked.chunk_id
RETURNING checkpoint.*;
~~~

Claim phải được commit trước khi worker gọi EmbeddingModel hoặc VectorStore. Nhờ đó transaction database không bị giữ mở trong suốt thời gian gọi dịch vụ bên ngoài.

### 8.1. Lease token và worker cũ

Giả sử worker A giữ lease nhưng bị treo. Lease hết hạn, worker B claim lại cùng chunk. Sau đó worker A tỉnh lại và ghi xong. Nếu A cập nhật trạng thái mà không kiểm tra quyền sở hữu, nó có thể ghi đè trạng thái mới của B.

Khi cập nhật checkpoint, cần kiểm tra lease_token:

~~~sql
UPDATE vector_ingestion_checkpoint
SET status = 'WRITTEN',
    written_at = now(),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE job_id = :job_id
  AND chunk_id = :chunk_id
  AND status = 'PROCESSING'
  AND lease_token = :lease_token;
~~~

Nếu số hàng được cập nhật bằng 0, worker đã mất lease hoặc trạng thái đã thay đổi. Không được coi lần cập nhật đó là thành công. Vector write có thể đã xảy ra, nên worker mới vẫn phải dựa vào ID idempotent khi xử lý lại.

### 8.2. Gia hạn lease

Nếu embedding hoặc ghi vector mất nhiều thời gian hơn lease, worker cần gia hạn lease trước khi hết hạn. Có thể cập nhật lease_until định kỳ với điều kiện lease_token còn khớp. Thời gian lease nên lớn hơn thời gian xử lý batch thông thường và có khoảng dự phòng cho network latency.

Không đặt lease quá dài khiến job bị treo nhiều giờ mới được thu hồi. Cũng không đặt quá ngắn khiến worker khỏe mạnh liên tục bị claim lại.

## 9. Ví dụ Spring AI service có checkpoint

Spring AI cung cấp VectorStore.add(List<Document>) để thêm Document. Checkpoint repository là thành phần do ứng dụng xây dựng để lưu trạng thái ingestion; nó không phải API có sẵn của VectorStore.

Một record đã chuẩn bị sẵn nội dung và metadata:

~~~java
import java.util.Map;
import java.util.UUID;

public record ChunkWorkItem(
        UUID jobId,
        String chunkId,
        int chunkIndex,
        String content,
        Map<String, Object> metadata,
        UUID leaseToken
) {
}
~~~

Repository quản lý claim và trạng thái:

~~~java
import java.util.List;
import java.util.UUID;

public interface IngestionCheckpointRepository {

    List<ChunkWorkItem> claimBatch(
            UUID jobId,
            String workerId,
            UUID leaseToken,
            int batchSize
    );

    void markWritten(
            UUID jobId,
            List<String> chunkIds,
            UUID leaseToken
    );

    void markRetryableFailure(
            UUID jobId,
            List<String> chunkIds,
            UUID leaseToken,
            String errorCode
    );
}
~~~

Service thực hiện vector write rồi mới đánh dấu checkpoint:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ResumableVectorIngestionService {

    private final VectorStore vectorStore;
    private final IngestionCheckpointRepository checkpoints;

    public ResumableVectorIngestionService(
            VectorStore vectorStore,
            IngestionCheckpointRepository checkpoints
    ) {
        this.vectorStore = vectorStore;
        this.checkpoints = checkpoints;
    }

    public int writeNextBatch(
            UUID jobId,
            String workerId,
            int batchSize
    ) {
        UUID leaseToken = UUID.randomUUID();
        List<ChunkWorkItem> batch = checkpoints.claimBatch(
                jobId, workerId, leaseToken, batchSize);

        if (batch.isEmpty()) {
            return 0;
        }

        List<Document> documents = batch.stream()
                .map(item -> new Document(
                        item.chunkId(),
                        item.content(),
                        item.metadata()
                ))
                .toList();

        List<String> ids = batch.stream()
                .map(ChunkWorkItem::chunkId)
                .toList();

        try {
            vectorStore.add(documents);
        }
        catch (RuntimeException ex) {
            checkpoints.markRetryableFailure(
                    jobId,
                    ids,
                    leaseToken,
                    classifyError(ex)
            );
            throw ex;
        }

        // Nếu checkpoint update lỗi sau khi vector write thành công,
        // để lease hết hạn rồi replay cùng ID; không đánh dấu write là thất bại.
        checkpoints.markWritten(jobId, ids, leaseToken);
        return batch.size();
    }

    private String classifyError(RuntimeException ex) {
        // Ứng dụng ánh xạ lỗi provider/backend thành mã ổn định,
        // không lưu credential hoặc payload nhạy cảm trong last_error.
        return ex.getClass().getSimpleName();
    }
}
~~~

Đây là khung tích hợp: các phương thức repository cần thực hiện claim/complete bằng transaction riêng như phần trước. Trong production, xử lý thêm trường hợp markWritten thất bại sau khi vectorStore.add đã thành công. Khi đó lease sẽ hết hạn hoặc chunk được claim lại; lần replay phải ghi cùng ID và tuân theo upsert semantics của backend.

Không bọc cả vectorStore.add và checkpoint update trong một transaction database dài. Một transaction relational không thể tự rollback một lệnh đã được vector database chấp nhận.

## 10. Phục hồi theo từng điểm lỗi

| Điểm tiến trình bị dừng | Trạng thái có thể còn lại | Cách tiếp tục |
|---|---|---|
| Trước khi lưu manifest | Chưa có chunk checkpoint | Đọc lại source snapshot và tạo manifest |
| Sau khi lưu manifest, trước khi claim | Chunk ở PENDING | Worker claim batch bình thường |
| Sau khi claim, trước khi gọi vector store | Chunk ở PROCESSING | Chờ lease hết hạn rồi reclaim |
| Trong lúc gọi embedding provider | Kết quả có thể chưa được ghi | Retry chunk; nếu cần tiết kiệm chi phí, dùng embedding staging bền vững |
| Vector store ghi một phần rồi timeout | Một số ID có thể đã tồn tại | Retry cùng ID theo upsert/idempotent contract |
| Vector store ghi xong, trước markWritten | Vector tồn tại, checkpoint vẫn PROCESSING | Reclaim và replay cùng ID, sau đó cập nhật checkpoint |
| Sau markWritten, trước verification | Chunk ở WRITTEN | Chỉ chạy bước verification |
| Sau verification, trước job complete | Chunk đã VERIFIED | Tính lại trạng thái tổng thể và hoàn tất job |

Bảng này là lý do checkpoint cần lưu trạng thái chi tiết. Khi restart, ứng dụng không nên suy ra tiến độ chỉ từ log cuối cùng hoặc tổng số vector hiện có.

## 11. Retry, backoff và lỗi không thể phục hồi

Không phải lỗi nào cũng nên retry:

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Tạm thời | Connection reset, timeout, 429, 5xx | Retry có backoff và jitter |
| Quá tải | Rate limit từ embedding provider hoặc vector DB | Giảm concurrency, điều chỉnh batch và retry sau thời gian chờ |
| Cấu hình | Sai endpoint, collection không tồn tại, schema mismatch | Dừng job và yêu cầu sửa cấu hình |
| Xác thực | API key hết hạn, thiếu quyền | Dừng retry nhanh, báo vận hành |
| Dữ liệu | Document rỗng, metadata sai kiểu, vượt giới hạn | Đánh dấu PERMANENT_FAILED hoặc đưa vào dead-letter workflow |
| Không rõ kết quả | Timeout sau khi gửi write | Xem là trạng thái không chắc chắn; replay cùng ID idempotent |

Backoff lũy thừa có jitter giúp giảm việc nhiều worker cùng retry tại một thời điểm:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Giới hạn số lần thử và lưu attempt_count. Khi vượt ngưỡng, chuyển chunk sang PERMANENT_FAILED hoặc trạng thái cần can thiệp. Không giữ chunk ở PROCESSING vô thời hạn.

Với lỗi toàn hệ thống như vector database mất kết nối, circuit breaker có thể tạm ngừng nhận thêm batch. Điều này tránh tiếp tục claim và tăng số lượng request thất bại trong khi backend chưa hồi phục.

## 12. Chọn kích thước batch và tần suất checkpoint

Batch lớn giảm overhead request nhưng làm tăng lượng công việc có thể phải replay khi lỗi. Batch nhỏ giảm phạm vi replay nhưng tăng số lần gọi vector store và số transaction cập nhật checkpoint.

| Batch size | Ưu điểm | Rủi ro |
|---|---|---|
| Nhỏ | Replay ít dữ liệu, dễ quan sát tiến độ | Nhiều request và transaction |
| Trung bình | Cân bằng thông lượng và khả năng phục hồi | Cần đo theo kích thước Document |
| Lớn | Có thể tăng throughput khi backend tối ưu batch | Timeout, memory pressure và replay tốn kém hơn |

Chọn batch theo số Document, tổng token, tổng kích thước payload và giới hạn backend. Không chỉ dùng số lượng Document vì một chunk 200 token và một chunk 20.000 token có chi phí khác nhau.

Checkpoint theo batch thường hợp lý khi batch được claim và ghi như một đơn vị. Tuy nhiên, manifest vẫn nên lưu trạng thái theo từng chunk để phục hồi các trường hợp partial success hoặc backend trả lỗi theo từng record.

## 13. Tránh trộn dữ liệu khi pipeline thay đổi

Một checkpoint chỉ hợp lệ với pipeline đã tạo ra nó. Cần lưu **pipeline fingerprint** bao gồm:

- Provider và model embedding, model revision nếu có.
- Embedding dimensions và các tùy chọn đầu ra.
- Chunker version, chunk size và overlap.
- Chuẩn hóa văn bản và metadata mapping.
- Metric và cấu hình index liên quan.
- Target collection/index/namespace.
- Phiên bản code ingestion hoặc schema manifest.

Nếu fingerprint khác, không tiếp tục job cũ bằng pipeline mới. Tạo job/generation mới và nạp lại dữ liệu phù hợp.

### 13.1. Dùng generation để cập nhật an toàn

Khi tài liệu nguồn thay đổi hoặc đổi embedding model, có thể dùng chiến lược generation:

1. Giữ generation hiện tại đang phục vụ truy vấn.
2. Tạo generation mới với source version và pipeline fingerprint mới.
3. Nạp dữ liệu vào collection, namespace hoặc generation riêng.
4. Xác minh số lượng, metadata, dimension và truy vấn mẫu.
5. Chuyển active pointer/alias sang generation mới.
6. Giữ generation cũ trong thời gian rollback.
7. Dọn generation cũ theo chính sách retention.

Nếu backend không có alias, có thể dùng collection/index riêng hoặc metadata generation_id và filter bắt buộc. Không để một phần truy vấn đọc generation cũ trong khi phần khác đọc generation mới ngoài ý muốn.

### 13.2. Xử lý chunk đã bị xóa hoặc thay đổi

Nếu source version mới có ít chunk hơn phiên bản cũ, chỉ upsert các chunk mới sẽ để lại chunk cũ không còn hợp lệ. Cần so sánh manifest mới và cũ:

- ID còn tồn tại: giữ hoặc cập nhật theo content hash.
- ID mới: ghi mới.
- ID không còn trong manifest: đánh dấu tombstone hoặc xóa theo quy trình đã xác minh.

Không xóa chunk cũ trước khi generation mới hoàn tất nếu ứng dụng cần duy trì khả năng phục vụ liên tục.

## 14. Xác minh sau khi resume

Trạng thái WRITTEN có nghĩa vector store đã xác nhận nhận thao tác ghi theo contract của adapter. Nó chưa nhất thiết chứng minh dữ liệu đã có thể truy vấn.

Trước khi đánh dấu job COMPLETED, nên thực hiện:

- Đếm số chunk trong manifest theo source version.
- Đối chiếu số chunk đã WRITTEN/VERIFIED với tổng chunk cần xử lý.
- Kiểm tra ID đại diện có thể được đọc hoặc tìm thấy theo khả năng backend.
- Kiểm tra metadata source_id, source_version và generation_id.
- Kiểm tra dimension và metric của collection/index.
- Chạy một số truy vấn smoke test với tenant/filter đúng.
- Xác nhận không còn chunk PROCESSING có lease hết hạn hoặc lỗi chưa xử lý.

Một số backend có eventual consistency hoặc yêu cầu flush/load riêng. Nếu cần gọi native API để chờ dữ liệu sẵn sàng, hãy đóng gói bước đó theo adapter/backend. Không giả định VectorStore có một phương thức flush portable cho mọi implementation.

## 15. Quan sát tiến độ và cảnh báo

Theo dõi các chỉ số:

| Metric | Ý nghĩa |
|---|---|
| ingestion_chunks_total | Tổng chunk trong manifest |
| ingestion_chunks_pending | Chunk chưa được claim |
| ingestion_chunks_processing | Chunk đang giữ lease |
| ingestion_chunks_written | Chunk đã được vector store xác nhận ghi |
| ingestion_chunks_verified | Chunk đã qua kiểm tra |
| ingestion_chunks_retryable_failed | Chunk chờ retry |
| ingestion_chunks_permanent_failed | Chunk cần can thiệp |
| ingestion_retry_total | Tổng số lần retry |
| ingestion_batch_duration | Thời gian xử lý batch |
| ingestion_checkpoint_lag | Độ trễ giữa write và checkpoint |
| ingestion_job_age | Thời gian job đã chạy |

Nên cảnh báo khi:

- Job không có tiến triển trong một khoảng thời gian.
- Số chunk retryable/permanent failure tăng bất thường.
- Lease hết hạn nhiều lần.
- Tỷ lệ lỗi embedding hoặc vector store vượt ngưỡng.
- Job ở VERIFYING quá lâu.
- Số vector thực tế lệch với manifest sau khi backend đã đạt consistency cần thiết.

Log cần có job_id, source_id, source_version, chunk_id, batch_id, worker_id và backend operation. Không ghi API key, access token hoặc nội dung tài liệu nhạy cảm vào log.

## 16. Ví dụ luồng resume khi ứng dụng khởi động lại

Ứng dụng không cần tạo job mới mỗi lần process restart. Có thể tìm các job RUNNING/VERIFYING và tiếp tục từ checkpoint:

~~~java
import java.util.List;
import java.util.UUID;

public class IngestionRecoveryCoordinator {

    private final IngestionJobRepository jobs;
    private final ResumableVectorIngestionService ingestion;

    public IngestionRecoveryCoordinator(
            IngestionJobRepository jobs,
            ResumableVectorIngestionService ingestion
    ) {
        this.jobs = jobs;
        this.ingestion = ingestion;
    }

    public void resumeInterruptedJobs(String workerId) {
        List<UUID> jobIds = jobs.findRunnableJobs();

        for (UUID jobId : jobIds) {
            while (ingestion.writeNextBatch(jobId, workerId, 100) > 0) {
                // Mỗi batch đã được claim và checkpoint riêng.
            }
        }
    }
}
~~~

Đây là khung điều phối; IngestionJobRepository.findRunnableJobs() cần chỉ lấy job còn hiệu lực theo trạng thái và lease. Trong hệ thống nhiều replica, việc claim chunk trong checkpoint repository mới là cơ chế bảo vệ thực sự; không dựa vào vòng lặp khởi động để bảo đảm chỉ có một worker.

Sau khi không còn batch có thể claim, coordinator cần kiểm tra:

- Còn chunk PROCESSING có lease chưa hết hạn hay không.
- Có chunk RETRYABLE_FAILED đang chờ backoff hay không.
- Có PERMANENT_FAILED cần can thiệp hay không.
- Tất cả chunk đã WRITTEN/VERIFIED hay chưa.

Không đánh dấu job hoàn tất chỉ vì writeNextBatch() trả về 0. Có thể không còn chunk nào claim được do tất cả chunk đang được worker khác giữ lease hoặc đang chờ retry.

## 17. Các lỗi thiết kế checkpoint thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu last chunk index khi chạy song song | Bỏ qua chunk hoàn thành muộn hoặc bị lỗi | Lưu trạng thái từng chunk hoặc watermark liên tục |
| Đánh dấu hoàn tất trước vector write | Restart bỏ qua dữ liệu chưa được ghi | Ghi vector trước, checkpoint sau |
| ID ngẫu nhiên mỗi lần retry | Tạo bản ghi trùng | Tạo ID ổn định từ source/version/chunk |
| Giả định mọi backend upsert giống nhau | Replay có thể tạo duplicate hoặc lỗi conflict | Xác nhận semantics của adapter/backend |
| Dùng transaction DB bao quanh RPC lâu | Giữ lock và connection trong thời gian dài | Claim và complete bằng transaction ngắn riêng |
| Không có lease | Hai worker cùng xử lý một chunk | Claim atomic, lease và lease token |
| Không có pipeline fingerprint | Trộn embeddings từ model/chunker khác nhau | Tạo generation/job mới khi pipeline đổi |
| Lưu payload chỉ trong RAM | Không tái tạo được đúng chunk sau restart | Lưu manifest/payload bền vững |
| Retry vô hạn | Tốn tài nguyên và che giấu lỗi cấu hình | Backoff, max attempts và permanent failure |
| Coi write accepted là searchable | Job hoàn tất trước khi dữ liệu truy xuất được | Có bước verification riêng |
| Xóa chunk cũ trước generation mới | Gián đoạn truy vấn hoặc mất dữ liệu | Build và verify generation mới rồi mới switch |

## 18. Checklist triển khai

- Xác định source version và pipeline fingerprint.
- Tạo manifest bền vững trước khi bắt đầu vector writes.
- Dùng chunk ID ổn định và content hash.
- Lưu trạng thái checkpoint theo từng chunk.
- Claim bằng transaction ngắn, lease và lease token.
- Ghi vector store trước khi đánh dấu WRITTEN.
- Xác nhận backend có upsert/idempotent semantics phù hợp với replay.
- Xử lý timeout như kết quả chưa chắc chắn và replay cùng ID.
- Phân loại lỗi tạm thời và lỗi vĩnh viễn.
- Dùng retry có backoff, jitter và giới hạn số lần thử.
- Điều chỉnh batch size theo token, payload và giới hạn backend.
- Không trộn checkpoint khi model, chunker hoặc schema thay đổi.
- Có bước readback/consistency verification trước khi hoàn tất job.
- Theo dõi lease hết hạn, checkpoint lag và permanent failures.
- Chỉ chuyển generation active sau khi toàn bộ dữ liệu mới được xác minh.

## 19. Kết luận

Checkpoint giúp ingestion pipeline tiếp tục từ phần chưa hoàn tất sau khi tiến trình bị gián đoạn. Với Spring AI, có thể kết hợp VectorStore để ghi Document và một checkpoint repository riêng để lưu manifest, trạng thái chunk, lease, số lần thử và lỗi.

Thiết kế an toàn cần ghi checkpoint sau khi vector store xác nhận write, dùng ID ổn định để replay, và không giả định transaction có thể bao trùm đồng thời relational database cùng vector database. Khi xử lý song song, cần claim atomic, lease và token để ngăn worker cũ cập nhật trạng thái của worker mới. Khi model hoặc chunking thay đổi, tạo generation mới thay vì tiếp tục checkpoint cũ.

Cuối cùng, tách trạng thái WRITTEN khỏi VERIFIED. Một job chỉ nên được đánh dấu hoàn tất khi toàn bộ chunk bắt buộc đã được ghi, dữ liệu đã sẵn sàng theo consistency contract của backend và các kiểm tra truy xuất đạt yêu cầu. Nhờ đó, ingestion có thể retry và resume mà không mất dấu tiến độ hoặc tạo dữ liệu trùng ngoài ý muốn.
