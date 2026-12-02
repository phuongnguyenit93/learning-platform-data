# Theo dõi tài liệu lỗi, hàng đợi xử lý lại và khả năng chạy tiếp

## Vì sao ingestion cần cơ chế phục hồi?

Pipeline RAG không chỉ chạy khi người dùng đặt câu hỏi. Hệ thống còn phải nạp tài liệu từ file, object storage, website, hệ thống nghiệp vụ hoặc nguồn tri thức nội bộ; trích xuất nội dung; chuẩn hóa; chia chunk; tạo embedding; ghi vào VectorStore và xác nhận tài liệu đã sẵn sàng cho truy xuất. Một lỗi ở bất kỳ bước nào cũng có thể khiến tài liệu biến mất khỏi kết quả tìm kiếm hoặc chỉ được lập chỉ mục một phần.

Một batch ingest có thể xử lý hàng nghìn tài liệu. Nếu tiến trình dừng giữa chừng vì mạng mất kết nối, provider trả rate limit hoặc máy chủ khởi động lại, hệ thống cần biết tài liệu nào đã hoàn tất, tài liệu nào đang lỗi, bước nào có thể tiếp tục và bước nào phải chạy lại. Nếu chỉ dựa vào log hoặc chạy lại toàn bộ batch, có thể tạo chunk trùng, ghi đè phiên bản mới bằng dữ liệu cũ hoặc tiêu tốn chi phí embedding nhiều lần.

Trong module **SPRING_AI_RAG**, vận hành ingestion cần ba năng lực:

- **Theo dõi lỗi:** biết tài liệu nào thất bại, ở bước nào, do nguyên nhân gì và có thể tự thử lại hay cần người xử lý.
- **Hàng đợi xử lý lại:** giữ công việc cần retry một cách bền vững, có lịch chạy, giới hạn số lần thử và cơ chế chuyển lỗi kéo dài sang vùng cách ly.
- **Khả năng chạy tiếp (resume):** tiếp tục từ checkpoint đã lưu khi tiến trình bị gián đoạn, đồng thời bảo đảm các bước chạy lặp không tạo dữ liệu sai hoặc trùng.

Các năng lực này cần được thiết kế cùng nhau. Retry mà không idempotency có thể nhân đôi dữ liệu; checkpoint mà không lưu phiên bản nguồn có thể tiếp tục trên nội dung đã thay đổi; log lỗi mà không có trạng thái công việc sẽ không tạo được quy trình phục hồi đáng tin cậy.

## Phân biệt trạng thái tài liệu, trạng thái lần chạy và trạng thái queue

Một tài liệu có thể trải qua nhiều lần xử lý. Vì vậy, cần phân biệt trạng thái hiện tại của tài liệu với trạng thái của từng lần ingest và trạng thái message trong queue.

- **Document state:** tài liệu đã được phát hiện, lập chỉ mục, xuất bản, vô hiệu hóa hoặc cách ly như thế nào.
- **Ingestion run/job:** một lần xử lý một phiên bản nguồn với một pipeline version cụ thể.
- **Queue message:** tín hiệu yêu cầu worker thực hiện hoặc thử lại job. Message có thể được giao lại nhiều lần, vì vậy không phải nguồn sự thật duy nhất của tiến độ.

Ví dụ, tài liệu policy-42 đã được publish ở phiên bản v3. Nguồn cập nhật thành v4; hệ thống tạo một ingestion job mới. Job v4 có thể retry do embedding provider timeout, trong khi bản v3 vẫn phục vụ truy vấn. Không nên đổi trạng thái của tài liệu đang hoạt động thành FAILED chỉ vì lần cập nhật mới thất bại.

Một mô hình trạng thái cho từng job có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| DISCOVERED | Đã phát hiện phiên bản nguồn cần ingest |
| QUEUED | Job đã sẵn sàng chờ worker |
| PROCESSING | Worker đang giữ lease và xử lý |
| RETRY_WAIT | Lỗi tạm thời; chờ thời điểm retry |
| CHECKPOINTED | Đã lưu checkpoint của một stage hoặc batch |
| READY_TO_PUBLISH | Các chunk cần thiết đã được ghi và xác minh |
| COMPLETED | Phiên bản đã được publish thành công |
| FAILED_PERMANENT | Lỗi không thể tự retry theo policy |
| QUARANTINED | Job đã vượt giới hạn hoặc cần người vận hành xem xét |
| CANCELLED | Job bị hủy theo yêu cầu hoặc policy |

Không nhất thiết phải lưu tất cả trạng thái trên như enum riêng. Có thể biểu diễn một số trạng thái bằng các trường next_attempt_at, lease_expires_at hoặc published_at. Điều quan trọng là chuyển trạng thái có quy tắc và có lịch sử.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> QUEUED
    QUEUED --> PROCESSING
    PROCESSING --> CHECKPOINTED: stage/batch hoàn tất
    CHECKPOINTED --> PROCESSING: tiếp tục
    PROCESSING --> READY_TO_PUBLISH: đã xác minh index
    READY_TO_PUBLISH --> COMPLETED: publish
    PROCESSING --> RETRY_WAIT: lỗi tạm thời
    RETRY_WAIT --> QUEUED: đến hạn retry
    PROCESSING --> FAILED_PERMANENT: lỗi không retry
    RETRY_WAIT --> QUARANTINED: vượt giới hạn
    FAILED_PERMANENT --> QUEUED: replay có kiểm soát
    QUARANTINED --> QUEUED: được duyệt xử lý lại
    PROCESSING --> CANCELLED: hủy hợp lệ
~~~

Một job đã COMPLETED không nên tự quay lại PROCESSING chỉ vì queue giao message trùng. Worker phải kiểm tra trạng thái và idempotency trước khi thực hiện.

## Thiết kế bản ghi ingestion job

Cần có một nơi lưu trạng thái bền vững, thường là database nghiệp vụ hoặc metadata store. Queue dùng để đánh thức worker; database giữ trạng thái có thẩm quyền để điều phối, retry và resume.

Một bản ghi job có thể gồm:

| Trường | Mục đích |
|---|---|
| job_id | Định danh duy nhất của lần ingest |
| source_id | Định danh ổn định của tài liệu gốc |
| source_version | Phiên bản hoặc revision nguồn |
| content_hash | Hash nội dung đã lấy về để phát hiện thay đổi |
| pipeline_version | Phiên bản parser, splitter, embedding và quy tắc metadata |
| tenant_scope | Phạm vi dữ liệu được xác thực |
| status | Trạng thái job hiện tại |
| stage | Stage gần nhất đang xử lý |
| checkpoint | Cursor, page, chunk hoặc batch đã hoàn tất |
| attempt_count | Số lần xử lý hoặc retry |
| next_attempt_at | Thời điểm retry tiếp theo |
| lease_owner | Worker đang giữ quyền xử lý |
| lease_expires_at | Thời điểm lease hết hạn |
| last_error_code | Mã lỗi đã phân loại |
| last_error_at | Thời điểm lỗi gần nhất |
| index_generation | Generation index đang được xây dựng |
| created_at, updated_at | Dấu thời gian phục vụ audit và vận hành |

Ví dụ kiểu dữ liệu nội bộ:

~~~java
import java.time.Instant;

public record IngestionJob(
        String jobId,
        String sourceId,
        String sourceVersion,
        String contentHash,
        String pipelineVersion,
        String tenantId,
        String status,
        String stage,
        String checkpoint,
        int attemptCount,
        Instant nextAttemptAt,
        String leaseOwner,
        Instant leaseExpiresAt,
        String lastErrorCode,
        Instant lastErrorAt,
        String indexGeneration) {
}
~~~

Đây là DTO minh họa do ứng dụng định nghĩa, không phải model bắt buộc của Spring AI. Không đưa toàn bộ nội dung tài liệu, credential, URL có token hoặc raw exception vào queue message. Message thường chỉ cần jobId; worker đọc job và scope từ nơi lưu trữ tin cậy.

Nên lưu thêm lịch sử sự kiện hoặc bảng attempt riêng nếu cần biết mỗi lần chạy đã bắt đầu, hoàn tất, retry hay thất bại như thế nào. Không chỉ ghi đè last_error_code, vì khi điều tra sự cố cần thấy chuỗi nguyên nhân theo thời gian.

## Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên thử lại. Retry lỗi vĩnh viễn chỉ làm queue tốn tài nguyên và trì hoãn việc xử lý đúng.

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Tạm thời | Network timeout, connection reset, HTTP 502/503 | Retry với backoff |
| Rate limit | HTTP 429, quota tạm thời | Tôn trọng Retry-After, giảm concurrency |
| Quá tải nội bộ | Queue hoặc database tạm unavailable | Retry có giới hạn |
| Lỗi nguồn có thể thay đổi | File chưa đồng bộ xong, object tạm chưa tồn tại | Retry trong cửa sổ thời gian phù hợp |
| Lỗi nội dung | File hỏng, định dạng không hỗ trợ, encoding không thể giải mã | Failed permanent hoặc quarantine |
| Lỗi cấu hình | Sai parser, sai model ID, thiếu cấu hình | Dừng và báo vận hành |
| Lỗi quyền | Không có quyền đọc nguồn hoặc tenant scope không hợp lệ | Không retry mù; xử lý authorization |
| Lỗi dữ liệu | Metadata bắt buộc thiếu hoặc schema không hợp lệ | Cách ly để sửa nguồn hoặc mapping |

Phân loại theo mã lỗi và ngữ cảnh, không chỉ theo loại exception tổng quát. Ví dụ, HTTP 404 có thể là lỗi vĩnh viễn nếu tài liệu đã bị xóa, nhưng có thể tạm thời nếu hệ thống nguồn có độ trễ đồng bộ đã được xác định. Policy cần hiểu semantics của từng connector.

Không retry lỗi authorization bằng một service account rộng quyền hơn. Không bỏ filter tenant khi retry. Nếu lỗi do thiếu quyền, cần cập nhật quyền hoặc xác nhận nguồn hợp lệ trước khi replay.

## Retry có backoff, jitter và giới hạn

Retry liên tục ngay sau lỗi có thể làm provider hoặc database quá tải hơn. Dùng exponential backoff để tăng khoảng chờ theo số lần thử, thêm jitter để nhiều worker không đồng loạt retry cùng lúc.

Một lịch minh họa:

| Attempt | Khoảng chờ cơ sở |
|---:|---:|
| 1 | 5 giây |
| 2 | 15 giây |
| 3 | 45 giây |
| 4 | 2 phút |
| 5 | 5 phút |

Giá trị thực tế phụ thuộc loại nguồn, SLA và provider. Công thức đơn giản:

delay = min(maxDelay, baseDelay × 2^(attempt - 1))

Sau đó áp dụng full jitter trong khoảng từ 0 đến delay. Nếu provider trả Retry-After, ưu tiên thời điểm hợp lệ đó trong giới hạn policy. Cần giới hạn tổng thời gian retry và số attempt để job không nằm trong vòng lặp vô hạn.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public class RetryPolicy {

    private final Duration baseDelay = Duration.ofSeconds(5);
    private final Duration maxDelay = Duration.ofMinutes(10);
    private final int maxAttempts = 5;

    public boolean canRetry(int completedAttempts) {
        return completedAttempts < maxAttempts;
    }

    public Instant nextAttemptAt(
            int nextAttemptNumber,
            Instant now) {

        long base = baseDelay.toMillis();
        long cap = maxDelay.toMillis();

        int exponent = Math.min(nextAttemptNumber - 1, 20);
        long exponential = Math.min(cap, base * (1L << exponent));
        long jitter = ThreadLocalRandom.current()
                .nextLong(Math.max(1, exponential + 1));

        return now.plusMillis(jitter);
    }
}
~~~

Đây là policy minh họa. Production cần kiểm tra overflow, xử lý Retry-After, clock injection để test ổn định và giới hạn retry theo từng nhóm lỗi. Không dùng Thread.sleep để giữ worker trong thời gian chờ; cập nhật next_attempt_at rồi đưa job trở lại hàng đợi khi đến hạn.

Khi đạt max attempts, chuyển job sang QUARANTINED hoặc FAILED_PERMANENT tùy loại lỗi. Lưu mã lỗi, attempt history và hướng dẫn xử lý; không xóa job khỏi hệ thống.

## Hàng đợi retry bền vững và xử lý message giao lại

Queue thường có semantics at-least-once: một message có thể được giao nhiều lần nếu worker chết trước khi ACK hoặc ACK bị mất. Vì vậy, không thể giả định mỗi job chỉ chạy đúng một lần.

Một worker nên thực hiện theo thứ tự:

1. Nhận message chứa jobId.
2. Đọc trạng thái job từ database.
3. Bỏ qua message nếu job đã hoàn tất hoặc đã bị hủy.
4. Claim job bằng thao tác nguyên tử và tạo lease.
5. Kiểm tra scope, phiên bản nguồn và checkpoint.
6. Xử lý một stage hoặc batch có giới hạn.
7. Lưu checkpoint và trạng thái mới.
8. ACK message hoặc phát message tiếp theo theo cơ chế queue.

Nếu worker chết sau khi ghi vector nhưng trước khi cập nhật database, message có thể được giao lại. Bước ghi index phải idempotent để lần chạy tiếp không tạo chunk trùng. Nếu worker chết sau khi cập nhật job nhưng trước ACK, worker tiếp theo phải đọc trạng thái và biết job đã tiến thêm đến đâu.

Một interface queue có thể được định nghĩa ở tầng ứng dụng:

~~~java
public interface IngestionQueue {

    void enqueue(String jobId);

    void enqueueAt(String jobId, java.time.Instant availableAt);

    void acknowledge(String messageId);

    void reject(String messageId, boolean requeue);
}
~~~

Đây là abstraction do ứng dụng định nghĩa; RabbitMQ, Kafka, SQS hoặc database-backed queue có cơ chế ACK/visibility timeout khác nhau. Không trộn lẫn semantics của các backend. Với queue có visibility timeout, worker cần gia hạn visibility khi xử lý lâu; với consumer group, cần commit offset sau khi trạng thái job đã được lưu bền vững theo đúng thứ tự.

### Claim job bằng lease

Nếu nhiều worker cùng đọc một job, cần cơ chế claim nguyên tử. Một lease có thời hạn cho phép worker khác tiếp tục khi worker hiện tại chết.

~~~java
public record JobLease(
        String jobId,
        String workerId,
        long fencingToken,
        java.time.Instant expiresAt) {
}

public interface IngestionJobRepository {

    JobLease claim(
            String jobId,
            String workerId,
            java.time.Duration leaseDuration);

    void renew(JobLease lease, java.time.Duration leaseDuration);

    void saveCheckpoint(
            JobLease lease,
            String stage,
            String checkpoint);

    void markRetry(
            JobLease lease,
            java.time.Instant nextAttemptAt,
            String errorCode);

    void complete(JobLease lease);
}
~~~

fencingToken là số tăng đơn điệu do repository cấp khi claim. Khi worker cũ bị treo và lease hết hạn, worker mới có token lớn hơn. Mọi cập nhật trạng thái và thao tác publish cần kiểm tra token hiện hành để worker cũ không ghi đè kết quả mới.

Lease phải được gia hạn nếu công việc dài hơn thời lượng ban đầu. Nếu không thể renew, worker cần dừng ghi kết quả hoặc bỏ qua bước publish. Chỉ kiểm tra lease_owner là chưa đủ nếu worker cũ vẫn tiếp tục chạy sau khi lease đã được cấp cho worker khác.

## Idempotency khi ghi Document vào VectorStore

Retry và resume chỉ an toàn khi các thao tác có thể chạy lặp mà không tạo dữ liệu sai. Với RAG, rủi ro thường gặp là cùng một tài liệu bị chia chunk và add nhiều lần, hoặc job cũ ghi đè phiên bản mới.

Cần định nghĩa định danh ổn định cho tài liệu và chunk:

- source_id: định danh tài liệu gốc.
- source_version: revision hoặc content hash của phiên bản nguồn.
- pipeline_version: phiên bản parser, splitter, metadata mapping và embedding model.
- chunk_id: định danh duy nhất của chunk trong phiên bản đó.

Ví dụ logic:

chunk_id = hash(tenant + source_id + source_version + pipeline_version + chunk_position + chunk_content_hash)

Đây là công thức minh họa; chọn thành phần phù hợp với khả năng cập nhật và truy nguyên. Nếu splitter thay đổi, chunk position có thể đổi; pipeline version giúp tránh coi chunk mới là dữ liệu cũ. Nếu nội dung không đổi nhưng embedding model thay đổi, cần tạo generation mới hoặc version mới để tránh trộn vector không cùng không gian embedding.

Spring AI cung cấp Document với ID, text và metadata, cùng VectorStore để thêm, tìm và xóa Document. Cách backend xử lý ID trùng có thể khác nhau: có nơi upsert, có nơi tạo bản ghi mới hoặc báo lỗi. Không mặc định add luôn có semantics upsert. Hãy xác minh adapter thực tế và bọc nó bằng một chiến lược idempotent do ứng dụng kiểm soát.

Ví dụ chuẩn hóa chunk trước khi ghi:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class ChunkDocumentFactory {

    public Document create(
            String chunkId,
            String text,
            String tenantId,
            String sourceId,
            String sourceVersion,
            String pipelineVersion,
            int chunkIndex) {

        return new Document(
                chunkId,
                text,
                Map.of(
                        "tenant_id", tenantId,
                        "source_id", sourceId,
                        "source_version", sourceVersion,
                        "pipeline_version", pipelineVersion,
                        "chunk_index", chunkIndex
                )
        );
    }
}
~~~

Khi retry một batch, dùng cùng chunk ID cho cùng nội dung và pipeline version. Trước khi ghi, kiểm tra hoặc upsert theo semantics backend. Nếu backend không hỗ trợ upsert an toàn, có thể dùng generation mới và publish sau khi xác minh hoàn tất, thay vì xóa dữ liệu đang phục vụ trước khi bản mới sẵn sàng.

Không dùng ID ngẫu nhiên mới mỗi lần retry; điều đó biến retry thành ingest bản sao.

## Checkpoint để chạy tiếp từ stage đã hoàn tất

Checkpoint ghi nhận tiến độ đủ chi tiết để worker tiếp tục sau gián đoạn. Checkpoint chỉ có ý nghĩa khi gắn với phiên bản nguồn và pipeline version cụ thể.

Một pipeline ingest có thể chia thành các stage:

1. FETCH_SOURCE: lấy snapshot hoặc revision nguồn.
2. EXTRACT: đọc PDF, HTML, Office hoặc dữ liệu cấu trúc.
3. NORMALIZE: chuẩn hóa text và metadata.
4. SPLIT: chia Document thành chunk.
5. EMBED: tạo vector cho batch chunk.
6. INDEX: ghi Document/vector vào VectorStore.
7. VERIFY: xác nhận số chunk và metadata đã ghi.
8. PUBLISH: chuyển generation mới thành phiên bản truy xuất được.

Checkpoint có thể là page number, byte offset, cursor nguồn, chunk index hoặc batch ID. Không chỉ lưu một chuỗi last_step=EMBED nếu stage đó xử lý hàng nghìn chunk; cần biết batch nào đã hoàn tất và batch nào đang dở.

Ví dụ checkpoint:

~~~json
{
  "sourceVersion": "rev-2026-11-28-04",
  "contentHash": "sha256:...",
  "pipelineVersion": "ingestion-v7",
  "stage": "INDEX",
  "completedChunkBatches": [0, 1, 2],
  "nextBatch": 3,
  "indexGeneration": "gen-81"
}
~~~

Checkpoint cần được ghi sau khi side effect của batch đã hoàn tất và được xác nhận. Nếu ghi checkpoint trước khi index thành công, resume có thể bỏ qua dữ liệu chưa được ghi. Nếu ghi index xong nhưng checkpoint chưa lưu, batch có thể chạy lại; idempotency xử lý trường hợp này.

Khi job được tiếp tục, kiểm tra:

- Source version và content hash còn khớp không?
- Pipeline version có giống lần trước không?
- Embedding model và vector dimension có còn tương thích không?
- Generation index có còn tồn tại và chưa bị cleanup không?
- Lease/fencing token hiện hành có hợp lệ không?

Nếu nội dung nguồn đã đổi, không tiếp tục checkpoint cũ trên nội dung mới. Tạo job/version mới hoặc quay lại stage phù hợp theo policy. Nếu pipeline version đổi, có thể cần chạy lại từ extraction, splitting hoặc embedding tùy thành phần thay đổi; không tái sử dụng checkpoint mà không xác định dependency.

## Tổ chức ingest thành batch có thể tiếp tục

Xử lý batch giúp giới hạn bộ nhớ, giảm tác động khi lỗi và tạo checkpoint nhỏ. Một tài liệu lớn có thể được chia thành các page hoặc chunk batch; nhiều tài liệu có thể được xử lý theo partition.

Ví dụ orchestrator khái quát:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public class ResumableIngestionWorker {

    private final SourceLoader sourceLoader;
    private final DocumentProcessor processor;
    private final ChunkStore chunkStore;
    private final IngestionJobRepository jobs;

    public ResumableIngestionWorker(
            SourceLoader sourceLoader,
            DocumentProcessor processor,
            ChunkStore chunkStore,
            IngestionJobRepository jobs) {
        this.sourceLoader = sourceLoader;
        this.processor = processor;
        this.chunkStore = chunkStore;
        this.jobs = jobs;
    }

    public void process(IngestionJob job, JobLease lease) {
        SourceSnapshot source = sourceLoader.load(
                job.sourceId(), job.sourceVersion());

        if (!source.contentHash().equals(job.contentHash())) {
            throw new SourceVersionChangedException(job.sourceId());
        }

        List<Document> chunks = processor.toChunks(
                source, job.pipelineVersion());

        int batchSize = 64;
        int startBatch = checkpointNextBatch(job.checkpoint());

        for (int start = startBatch * batchSize;
             start < chunks.size();
             start += batchSize) {

            int end = Math.min(start + batchSize, chunks.size());
            List<Document> batch = chunks.subList(start, end);

            chunkStore.upsertIdempotently(
                    job.indexGeneration(), batch, lease.fencingToken());

            jobs.saveCheckpoint(
                    lease,
                    "INDEX",
                    checkpointForNextBatch(end / batchSize));
        }
    }

    private int checkpointNextBatch(String checkpoint) {
        return checkpoint == null ? 0 : Integer.parseInt(checkpoint);
    }

    private String checkpointForNextBatch(int nextBatch) {
        return Integer.toString(nextBatch);
    }
}
~~~

SourceLoader, DocumentProcessor, ChunkStore, SourceSnapshot, IngestionJobRepository, JobLease và exception là kiểu do ứng dụng định nghĩa. upsertIdempotently biểu thị hợp đồng cần có ở adapter; không phải phương thức mặc định của Spring AI VectorStore. Trong triển khai thực tế, việc tạo chunk cũng cần checkpoint riêng nếu tài liệu rất lớn, thay vì giữ toàn bộ danh sách trong bộ nhớ.

Đoạn code dùng startBatch * batchSize để minh họa. Production nên lưu batch cursor ổn định và xử lý batch cuối, số lượng chunk thay đổi, lease hết hạn và checkpoint không hợp lệ một cách tường minh. Nếu splitter không tạo kết quả xác định giữa các lần chạy, hãy lưu manifest chunk hoặc đảm bảo splitter/version được cố định.

## Publish phiên bản mới mà không làm mất phiên bản đang hoạt động

Một job có thể ghi thành công một phần chunk rồi thất bại. Nếu truy vấn production nhìn thấy ngay các chunk đó, người dùng có thể nhận context thiếu hoặc trộn phiên bản.

Một chiến lược an toàn là dùng **index generation**:

1. Tạo generation mới cho source version và pipeline version.
2. Ghi tất cả chunk vào generation mới.
3. Xác minh số chunk, metadata, tenant scope và trạng thái index.
4. Trong database, chuyển active generation pointer sang generation mới.
5. Sau khi publish thành công, cleanup generation cũ theo retention policy.

Query retrieval chỉ đọc generation đang active. Nếu backend không hỗ trợ transaction bao trùm vector store và database, pointer trong metadata store có thể là nguồn quyết định generation nào được phép dùng. Adapter truy xuất cần áp dụng filter generation đã được xác thực.

Không xóa generation đang hoạt động trước khi generation mới sẵn sàng. Nếu publish pointer thất bại, generation mới vẫn ở trạng thái staging và có thể tiếp tục hoặc cleanup sau. Nếu publish thành công nhưng queue ACK thất bại, worker được giao lại cần thấy job đã COMPLETED và không publish một lần nữa.

Generation strategy cần được thiết kế theo khả năng filter và delete của vector store. Nếu backend không hỗ trợ metadata filter đáng tin cậy hoặc thao tác đổi active pointer, cần một cách quản lý version phù hợp khác; không giả định mọi VectorStore cung cấp transaction hay alias index giống nhau.

## Quản lý tài liệu lỗi và dead-letter queue

Sau số lần retry tối đa, job cần chuyển sang vùng cách ly để không chiếm queue chính. Dead-letter queue (DLQ) hoặc bảng quarantine giữ message/job thất bại cùng mã lỗi và lịch sử attempt.

Một bản ghi quarantine nên có:

- Job ID và source ID/version.
- Pipeline version.
- Stage xảy ra lỗi.
- Error code đã phân loại.
- Attempt count và thời điểm lỗi.
- Nội dung chẩn đoán đã được redact.
- Hành động tiếp theo được đề xuất.
- Người hoặc quy trình đã quyết định replay, bỏ qua hoặc sửa nguồn.

Không lưu raw stack trace chứa secret hoặc nội dung tài liệu vào DLQ mà không có kiểm soát. Thông tin chẩn đoán cần đủ để vận hành nhưng phải tuân thủ retention và access policy.

| Hành động | Khi dùng | Điều kiện |
|---|---|---|
| Retry now | Lỗi tạm thời đã hết | Kiểm tra dependency và giới hạn concurrency |
| Replay after fix | Parser, metadata hoặc cấu hình đã được sửa | Tạo attempt mới, giữ lịch sử cũ |
| Reprocess from stage | Stage sau vẫn dùng được | Xác minh checkpoint và dependency version |
| Restart from source | Nội dung hoặc pipeline version thay đổi | Tạo generation/job mới |
| Skip/quarantine | Tài liệu không được hỗ trợ hoặc không còn hợp lệ | Có lý do và audit |
| Cancel | Job không còn cần thiết | Kiểm tra không ảnh hưởng generation đang publish |

Không sửa trực tiếp trạng thái database bằng SQL tùy tiện để đẩy job qua bước lỗi. Dùng thao tác quản trị có validation, audit và kiểm tra quyền. Replay phải tạo sự kiện có thể truy vết và không xóa lịch sử lỗi trước đó.

## Transactional outbox để không mất công việc

Có thể xảy ra tình huống ứng dụng ghi job vào database thành công nhưng gửi message vào queue thất bại. Ngược lại, message được gửi nhưng transaction tạo job rollback. Transactional outbox giúp đồng bộ hai thao tác theo một transaction database.

Luồng:

1. Trong một transaction, tạo ingestion job và outbox event.
2. Một publisher đọc outbox event chưa gửi và phát message.
3. Khi broker xác nhận, đánh dấu event đã gửi.
4. Nếu publisher chết trước khi đánh dấu, event có thể được phát lại; consumer phải idempotent.
5. Job repository vẫn là nguồn trạng thái có thẩm quyền.

Outbox không làm queue thành exactly-once. Nó giảm nguy cơ mất sự kiện giữa database và broker; xử lý trùng vẫn cần idempotency và claim job nguyên tử.

Với hệ thống nhỏ, database-backed queue hoặc polling job table có thể đủ. Không cần thêm broker chỉ để có retry nếu lưu lượng thấp và cơ chế polling đáp ứng SLA. Chọn giải pháp theo throughput, yêu cầu ordering, thời gian xử lý và khả năng vận hành.

## Theo dõi lỗi, backlog và khả năng phục hồi

Dashboard ingestion cần thể hiện cả trạng thái hiện tại lẫn xu hướng:

| Metric | Ý nghĩa vận hành |
|---|---|
| ingestion.jobs.pending | Số job đang chờ |
| ingestion.jobs.processing | Số job đang được worker giữ lease |
| ingestion.jobs.retry_wait | Số job đang chờ retry |
| ingestion.jobs.quarantined | Số job cần xử lý thủ công |
| ingestion.job.duration | Thời gian xử lý từ đầu đến cuối |
| ingestion.stage.duration | Thời gian từng stage |
| ingestion.retry.count | Số lần retry theo nhóm lỗi |
| ingestion.oldest.pending.age | Tuổi job chờ lâu nhất |
| ingestion.lease.expired | Số lease hết hạn hoặc worker mất heartbeat |
| ingestion.resume.success | Tỷ lệ job tiếp tục từ checkpoint thành công |
| ingestion.chunk.write.failure | Lỗi ghi chunk vào index |
| ingestion.publish.failure | Lỗi khi kích hoạt generation |

Metrics nên gắn tag có cardinality thấp như stage, source type, error category và outcome. Không dùng source ID, job ID, tenant ID hoặc nội dung exception làm metric label. Khi cần điều tra một job, dùng job ID trong log/trace có kiểm soát.

Alert có thể được thiết kế cho:

- Tuổi job pending vượt SLA.
- Retry rate tăng đột biến ở một stage.
- DLQ tăng liên tục hoặc có tài liệu quan trọng bị quarantine.
- Lease expired tăng, cho thấy worker chết hoặc xử lý quá lâu.
- Embedding/index write backlog tăng.
- Tỷ lệ resume thất bại hoặc job phải chạy lại từ đầu tăng.
- Generation staging tồn tại quá lâu mà không publish hoặc cleanup.

Không chỉ alert theo số lượng job lỗi. Một lỗi parser ảnh hưởng một định dạng ít dùng có thể ít job nhưng chặn tài liệu quan trọng; ngược lại, một đợt ingest lớn có thể tạo nhiều retry tạm thời nhưng vẫn nằm trong SLA. Kết hợp số lượng, tuổi job, source tier và mức độ ảnh hưởng.

## Runbook xử lý một tài liệu bị lỗi

Một runbook giúp người vận hành xử lý nhất quán:

1. Tìm job bằng job ID hoặc source ID trong giao diện quản trị có quyền.
2. Xem source version, pipeline version, stage lỗi và attempt history.
3. Phân loại lỗi: tạm thời, nội dung, cấu hình, quyền hoặc backend.
4. Kiểm tra dependency tương ứng như source connector, parser, embedding provider hoặc VectorStore.
5. Xác minh tài liệu hiện tại có còn đúng version và người xử lý có quyền xem.
6. Chọn retry, replay từ checkpoint, restart từ source hoặc quarantine.
7. Theo dõi attempt mới và xác minh số chunk, metadata cùng generation.
8. Xác nhận generation được publish và tài liệu xuất hiện trong truy vấn kiểm thử.
9. Ghi lại nguyên nhân gốc và biện pháp ngăn tái diễn.

Nếu job lỗi vì 429, kiểm tra Retry-After, quota và concurrency trước khi replay hàng loạt. Nếu lỗi do file hỏng, yêu cầu nguồn cung cấp bản hợp lệ thay vì retry vô hạn. Nếu lỗi do ACL, sửa quyền qua quy trình quản trị rồi tạo attempt mới; không nới quyền worker để vượt qua lỗi.

## Kiểm thử retry, resume và idempotency

Các kiểm thử quan trọng không chỉ xác nhận worker hoàn tất một lần. Cần mô phỏng điểm dừng và message giao lại:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Worker chết trước khi ghi batch | Batch được xử lý ở lần chạy tiếp |
| Worker chết sau khi ghi batch nhưng trước checkpoint | Batch chạy lại nhưng không tạo chunk trùng |
| Worker chết sau checkpoint | Resume từ batch tiếp theo |
| Message được giao hai lần | Chỉ một worker claim được lease hợp lệ |
| Lease hết hạn khi worker cũ còn chạy | Fencing token ngăn worker cũ publish |
| Provider trả 429 | Job chuyển retry wait theo Retry-After/backoff |
| File sai định dạng | Job chuyển failed permanent hoặc quarantine |
| Nguồn đổi version khi đang retry | Không tiếp tục checkpoint cũ trên nội dung mới |
| Pipeline version đổi | Tạo generation/job phù hợp, không trộn embedding |
| Publish thất bại | Generation cũ tiếp tục phục vụ truy vấn |
| Queue ACK thất bại sau khi hoàn tất | Message giao lại được bỏ qua theo trạng thái job |
| ACL bị thu hồi trước replay | Job không tiếp tục truy xuất hoặc publish ngoài scope |

Một test idempotency nên chạy cùng một batch hai lần rồi xác minh tập chunk ID và số bản ghi cuối không đổi. Một test resume nên làm worker dừng sau batch thứ hai, tạo worker mới và xác minh batch đầu không bị xử lý sai, các batch còn lại được hoàn tất.

Với test retry, dùng clock giả và random source có thể kiểm soát để không phải chờ thời gian thực. Với queue, dùng broker test hoặc fake có semantics giao lại rõ ràng. Không dùng Thread.sleep dài trong test để đợi retry; kiểm tra next_attempt_at và kích hoạt scheduler với thời gian giả.

## Bảo vệ dữ liệu trong hàng đợi và trạng thái lỗi

Job metadata và DLQ có thể tiết lộ tên file, tenant, đường dẫn nguồn hoặc nội dung lỗi. Queue message nên chứa định danh tối thiểu. Worker lấy nội dung nguồn qua connector đã xác thực, áp dụng scope từ server và không tin tenant ID trong message nếu nó không được ràng buộc với job đã lưu.

Các nguyên tắc:

- Không đưa API key, access token, signed URL hoặc raw document text vào queue message.
- Xác minh tenant/source ownership khi worker claim job.
- Không dùng error message nguyên bản làm metric tag hoặc log công khai.
- Redact thông tin nhạy cảm trong error detail và DLQ.
- Bảo vệ dashboard, thao tác replay và download tài liệu lỗi bằng authorization.
- Audit retry/replay/skip/cancel và người thực hiện.
- Giới hạn retention của nội dung tạm, checkpoint và quarantine theo policy.
- Khi người dùng yêu cầu xóa tài liệu, xử lý cả job chờ, retry, generation staging, vector index và cache liên quan.

Một job được tạo khi người dùng còn quyền không đồng nghĩa worker có thể tiếp tục mãi sau khi quyền bị thu hồi. Kiểm tra quyền ở thời điểm fetch, xử lý và publish theo policy. Nếu tài liệu bị xóa hoặc không còn được phép lập chỉ mục, hủy job và cleanup dữ liệu staging liên quan.

## Những lỗi thường gặp

**Chỉ ghi lỗi vào log.** Không có trạng thái để retry hoặc biết tài liệu nào còn thiếu. Lưu job state và attempt history bền vững.

**Retry mọi exception.** Lỗi nội dung hoặc quyền không tự hết. Phân loại lỗi và đặt policy riêng.

**Retry ngay lập tức.** Có thể làm provider quá tải. Dùng backoff, jitter, Retry-After và giới hạn attempt.

**Giả định queue giao message đúng một lần.** Worker có thể nhận lại message. Claim job nguyên tử và thiết kế thao tác idempotent.

**Ghi checkpoint trước side effect.** Resume có thể bỏ qua batch chưa được index. Chỉ checkpoint sau khi side effect đã được xác nhận.

**Dùng checkpoint mà không khóa source version.** Job có thể tiếp tục trên nội dung mới với cursor cũ. Gắn checkpoint với content hash và pipeline version.

**Dùng ID ngẫu nhiên mỗi lần retry.** VectorStore có thể chứa nhiều bản chunk giống nhau. Dùng ID ổn định và xác minh semantics upsert của backend.

**Xóa index cũ trước khi bản mới sẵn sàng.** Tài liệu có thể biến mất hoặc chỉ hiển thị một phần. Dùng generation staging và publish có kiểm soát.

**Cho worker cũ tiếp tục ghi sau khi lease hết hạn.** Hai worker có thể tranh quyền publish. Dùng lease, fencing token và kiểm tra token ở mỗi side effect quan trọng.

**Đưa raw exception và tài liệu vào DLQ.** Có thể làm lộ dữ liệu nhạy cảm. Lưu mã lỗi và chẩn đoán đã redact, giới hạn quyền truy cập.

**Replay bằng cách sửa database thủ công.** Mất audit và có thể bỏ qua invariant. Dùng thao tác quản trị có kiểm tra, quyền và lịch sử.

## Ghi nhớ

Vận hành ingestion RAG cần một job state bền vững, retry queue có backoff và khả năng resume dựa trên checkpoint. Phân loại lỗi trước khi retry; dùng lease và fencing token để điều phối nhiều worker; dùng ID ổn định cùng thao tác upsert idempotent để message giao lại không tạo chunk trùng. Checkpoint phải gắn với source version, content hash và pipeline version, đồng thời chỉ được lưu sau khi batch đã ghi thành công. Với tài liệu cập nhật, xây generation mới, xác minh rồi mới publish để bản đang hoạt động tiếp tục phục vụ trong lúc ingest lỗi. Dashboard, DLQ, runbook và audit giúp nhóm vận hành phát hiện, xử lý và phục hồi tài liệu lỗi mà vẫn giữ quyền truy cập và provenance.

## Tài liệu tham khảo

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference – Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Batch Reference – Restartability](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html)
- [Spring Batch Reference – Retry](https://docs.spring.io/spring-batch/reference/retry.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
