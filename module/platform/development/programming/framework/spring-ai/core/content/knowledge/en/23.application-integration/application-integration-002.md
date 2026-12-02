# Xây dựng tác vụ CLI, lịch chạy hoặc xử lý nền

Không phải mọi lời gọi AI đều phù hợp để chạy trực tiếp trong một request HTTP. Một số tác vụ cần xử lý hàng nghìn bản ghi, chạy theo lịch, tạo báo cáo định kỳ hoặc tiếp tục sau khi người dùng đã rời trang. Spring Boot có thể tích hợp Spring AI trong các dạng chương trình này bằng `CommandLineRunner`/`ApplicationRunner` cho tác vụ CLI, `@Scheduled` cho lịch chạy và một worker/job pipeline cho xử lý nền.

Điểm quan trọng là tách nghiệp vụ AI khỏi cách kích hoạt tác vụ. Service gọi `ChatClient` hoặc `ChatModel` nên được tái sử dụng từ CLI, scheduler, queue consumer hoặc API. Lớp kích hoạt chịu trách nhiệm nhận tham số, tạo job, theo dõi trạng thái và giới hạn tải; lớp xử lý chịu trách nhiệm chuẩn bị prompt, gọi model, kiểm tra output và ghi kết quả.

## 1. Chọn hình thức chạy phù hợp

Ba cách kích hoạt thường gặp có mục tiêu khác nhau:

| Hình thức | Cách kích hoạt | Trường hợp phù hợp |
|---|---|---|
| CLI/command runner | Khi tiến trình Spring Boot khởi động hoặc nhận tham số dòng lệnh | Import dữ liệu, chạy đánh giá prompt, tạo báo cáo một lần, tác vụ vận hành |
| Scheduled task | Theo cron, fixed delay hoặc fixed rate | Tóm tắt dữ liệu hằng ngày, phân loại hàng đợi định kỳ, tổng hợp báo cáo |
| Background worker/job | Khi có job được ghi nhận hoặc message được đưa vào queue | Tác vụ dài, cần retry, theo dõi trạng thái, xử lý song song hoặc tiếp tục sau restart |

Không nên dùng `@Scheduled` để thay thế một job queue nếu cần theo dõi từng yêu cầu, retry độc lập hoặc xử lý nhiều instance. Tương tự, không cần dựng queue phức tạp cho một script CLI chạy một lần trên vài bản ghi.

```mermaid
flowchart TD
    A[Trigger] --> B{Loại tác vụ?}
    B -->|Chạy một lần / vận hành| C[CLI Runner]
    B -->|Theo lịch| D[Scheduler]
    B -->|Yêu cầu dài / cần trạng thái| E[Job API hoặc Queue]
    C --> F[Application Service]
    D --> F
    E --> G[Background Worker]
    G --> F
    F --> H[Spring AI ChatClient / ChatModel]
    H --> I[Validate output]
    I --> J[Persist result và trạng thái]
```

## 2. Tách AI service khỏi trigger

Service nghiệp vụ nên nhận dữ liệu đã được xác thực, tạo prompt, gọi model và chuyển output thành kết quả ứng dụng. Service không nên tự quyết định nó được gọi từ CLI hay scheduler.

```java
@Service
class DocumentSummaryService {
    private final ChatClient chatClient;

    DocumentSummaryService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String summarize(String documentText) {
        if (documentText == null || documentText.isBlank()) {
            throw new IllegalArgumentException("Nội dung tài liệu không được để trống");
        }

        return chatClient.prompt()
                .system("Tóm tắt tài liệu bằng tiếng Việt, giữ lại dữ kiện quan trọng.")
                .user(documentText)
                .call()
                .content();
    }
}
```

Ví dụ lược bỏ giới hạn token, kiểm tra quyền truy cập tài liệu, xử lý lỗi provider và validation chất lượng. Trong ứng dụng thực tế, `summarize()` nên nhận một ID hoặc DTO đã được kiểm tra thay vì tin văn bản tùy ý có thể vượt giới hạn context.

Tách service như vậy giúp cùng một logic được gọi từ `CommandLineRunner`, `@Scheduled`, REST API hoặc worker. Mỗi trigger chỉ điều phối công việc và không sao chép prompt/model invocation.

## 3. Chạy tác vụ CLI bằng CommandLineRunner

`CommandLineRunner` được Spring Boot gọi sau khi application context khởi tạo. Nó phù hợp với tác vụ cần nhận các tham số chuỗi từ command line.

```java
@Component
@Profile("ai-cli")
class SummaryCommand implements CommandLineRunner {
    private final DocumentSummaryService summaryService;

    SummaryCommand(DocumentSummaryService summaryService) {
        this.summaryService = summaryService;
    }

    @Override
    public void run(String... args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("Cần truyền đường dẫn tài liệu");
        }

        String documentText = loadDocument(args[0]);
        String summary = summaryService.summarize(documentText);
        saveSummary(summary);
    }

    private String loadDocument(String path) {
        // Đọc từ nguồn được phép và kiểm tra kích thước.
        throw new UnsupportedOperationException("Triển khai theo ứng dụng");
    }

    private void saveSummary(String summary) {
        // Lưu kết quả theo chính sách ứng dụng.
    }
}
```

`loadDocument()` và `saveSummary()` là phần minh họa cần được triển khai theo hệ thống. Không nhận một đường dẫn tùy ý rồi đọc mọi file trên máy; giới hạn thư mục, quyền truy cập, kích thước và loại file. Với tác vụ CLI chạy trên production, dùng profile riêng để tránh runner vô tình thực thi mỗi khi ứng dụng web khởi động.

Chạy profile và truyền tham số theo cách triển khai của dự án, ví dụ:

```bash
java -jar app.jar --spring.profiles.active=ai-cli /data/input.txt
```

Ứng dụng cũng có thể dùng `ApplicationRunner` nếu cần nhận `ApplicationArguments`, hỗ trợ phân biệt option dạng `--name=value` với tham số không có tên. Chọn runner theo cách cần parse arguments; cả hai đều chạy trong giai đoạn khởi động.

## 4. Thiết kế CLI có kết quả và exit code rõ ràng

Tác vụ CLI nên có hợp đồng vận hành rõ:

- Kiểm tra tham số trước khi gọi model.
- In thông tin tiến độ vừa đủ, không in API key hoặc toàn bộ dữ liệu nhạy cảm.
- Trả exit code khác 0 khi tác vụ thất bại.
- Có thể ghi kết quả vào file/database theo định dạng ổn định.
- Có giới hạn thời gian, số bản ghi và chi phí.
- Cho phép chạy lại an toàn hoặc ghi rõ khi nào cần tạo job mới.

Spring Boot hỗ trợ `ExitCodeGenerator` hoặc cơ chế thoát ứng dụng để biểu diễn kết quả cho script/CI. Tránh gọi `System.exit()` rải rác trong service; hãy để lớp điều phối tổng hợp trạng thái rồi trả mã thoát tại biên tiến trình.

Với batch CLI nhiều bản ghi, nên ghi nhận số thành công, thất bại, bỏ qua và retry. Nếu một bản ghi lỗi, quyết định rõ dừng cả batch hay tiếp tục các bản ghi còn lại. Không nuốt exception rồi kết thúc với exit code 0.

## 5. Chạy tác vụ theo lịch với @Scheduled

Spring Scheduling cho phép gọi phương thức theo lịch. Bật scheduler bằng `@EnableScheduling` và khai báo phương thức có `@Scheduled`:

```java
@Configuration
@EnableScheduling
class SchedulingConfiguration {}

@Component
class DailySummaryJob {
    private final DailySummaryService summaryService;

    DailySummaryJob(DailySummaryService summaryService) {
        this.summaryService = summaryService;
    }

    @Scheduled(cron = "0 0 2 * * *", zone = "Asia/Ho_Chi_Minh")
    void generateDailySummary() {
        summaryService.generateForPreviousDay();
    }
}
```

Ví dụ chạy lúc 02:00 mỗi ngày theo múi giờ Việt Nam. `@Scheduled` chỉ kích hoạt phương thức; logic lấy dữ liệu, gọi AI và lưu báo cáo nên nằm trong service riêng. Nếu phương thức thực hiện nhiều lời gọi model, cân nhắc chuyển từng phần thành job để kiểm soát retry và tiến độ.

### 5.1. Cron, fixedDelay và fixedRate

| Cấu hình | Ý nghĩa | Khi phù hợp |
|---|---|---|
| `cron` | Chạy theo biểu thức lịch | Công việc cần giờ/ngày cụ thể |
| `fixedDelay` | Chờ một khoảng sau khi lần chạy trước kết thúc rồi mới chạy tiếp | Không muốn lần chạy mới bắt đầu quá sớm sau lần trước |
| `fixedRate` | Lập lịch theo khoảng cách giữa thời điểm bắt đầu các lần chạy | Tác vụ ngắn, có nhịp chạy đều và scheduler được cấu hình phù hợp |

Ví dụ:

```java
@Scheduled(fixedDelayString = "${jobs.ai-summary.delay:60000}")
void processPendingSummaries() {
    summaryService.processPendingBatch();
}
```

Đặt lịch bằng property giúp thay đổi cấu hình mà không sửa code. Cần hiểu scheduler thread và thời gian chạy thực tế: nếu tác vụ blocking lâu, nó có thể chiếm thread scheduler. Không giả định `fixedRate` sẽ tạo vô hạn thread hoặc tự động xử lý song song.

### 5.2. Múi giờ và thay đổi giờ hệ thống

Với cron theo lịch nghiệp vụ, chỉ rõ `zone` để tránh phụ thuộc timezone mặc định của máy chủ/container. Nếu chạy trên nhiều vùng hoặc lịch liên quan đến người dùng, lưu timezone theo cấu hình nghiệp vụ và kiểm tra các thời điểm chuyển ngày. Lịch chạy cần được quan sát sau khi deploy, đổi cấu hình hoặc restart.

## 6. Tránh chạy trùng khi có nhiều instance

`@Scheduled` trong một ứng dụng nhiều instance có thể chạy trên từng instance. Nếu ba pod cùng bật scheduler, cùng một lịch có thể được kích hoạt ba lần. Cần một chiến lược điều phối:

- Dùng distributed lock để chỉ một instance thực hiện một lần chạy.
- Dùng scheduler bên ngoài hoặc hệ thống orchestration làm nguồn kích hoạt duy nhất.
- Tạo bản ghi job có khóa duy nhất cho kỳ chạy, sau đó worker claim job bằng cơ chế atomic.
- Thiết kế idempotency để nhiều lần kích hoạt không tạo side effect trùng.

Không dùng `synchronized` hoặc lock trong heap để giải quyết trùng lặp giữa các process/container. Lock cục bộ chỉ có tác dụng trong một JVM.

Với báo cáo ngày, có thể định danh job bằng `(jobType, businessDate, tenantId)` và đặt unique constraint trong database. Nếu scheduler kích hoạt lại cùng ngày, ứng dụng nhận ra job đã tồn tại thay vì tạo thêm một lần xử lý.

## 7. Khi nào cần background job/worker?

Nên dùng job/worker khi tác vụ:

- Có thể mất nhiều giây/phút hoặc xử lý số lượng bản ghi lớn.
- Cần retry riêng cho từng yêu cầu.
- Cần hiển thị trạng thái `PENDING`, `RUNNING`, `COMPLETED` hoặc `FAILED`.
- Cần xử lý song song có giới hạn.
- Phải tiếp tục sau khi web request kết thúc hoặc ứng dụng restart.
- Cần lưu lịch sử, audit hoặc kết quả từng bước.

Kiến trúc cơ bản:

1. API/CLI/scheduler tạo một job record với trạng thái `PENDING`.
2. Worker lấy job chưa xử lý và claim bằng thao tác atomic.
3. Worker đọc dữ liệu nguồn và kiểm tra quyền.
4. Worker gọi Spring AI service.
5. Worker validate kết quả và lưu output.
6. Worker cập nhật trạng thái, thời gian, số lần thử và lỗi đã làm sạch.
7. Client hoặc hệ thống vận hành truy vấn trạng thái job.

Queue có thể là database polling, message broker hoặc một hệ thống job scheduler. Chọn theo throughput, yêu cầu durability, ordering và vận hành; không cần thêm broker nếu database-backed worker đáp ứng tải.

## 8. Mô hình trạng thái job

Một state machine giúp tránh các trạng thái mơ hồ:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Worker claim
    RUNNING --> COMPLETED: Output hợp lệ và lưu thành công
    RUNNING --> RETRY_WAIT: Lỗi tạm thời còn lượt thử
    RETRY_WAIT --> PENDING: Đến thời điểm retry
    RUNNING --> FAILED: Lỗi không thể retry hoặc hết lượt
    RUNNING --> REVIEW_REQUIRED: Cần người xác nhận
    PENDING --> CANCELLED: Hủy trước khi chạy
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Không nhất thiết dùng tất cả trạng thái cho mọi ứng dụng. Nhưng cần phân biệt lỗi tạm thời, lỗi cuối cùng, hủy và cần review. Không đánh dấu `COMPLETED` trước khi output được validate và lưu thành công.

Các trường job thường có:

| Trường | Mục đích |
|---|---|
| `jobId` | Định danh yêu cầu |
| `jobType` | Loại tác vụ AI |
| `status` | Trạng thái hiện tại |
| `payloadRef` | Tham chiếu đến dữ liệu đầu vào đã lưu an toàn |
| `attemptCount` | Số lần xử lý |
| `nextAttemptAt` | Thời điểm retry tiếp theo |
| `leaseUntil`/`lockedBy` | Theo dõi worker đang giữ job |
| `resultRef` | Tham chiếu kết quả đã lưu |
| `errorCode` | Mã lỗi đã chuẩn hóa, không chứa secret |
| `createdAt`/`updatedAt` | Thời điểm tạo và cập nhật |

Không lưu toàn bộ prompt/output nhạy cảm trong bảng job nếu chỉ cần tham chiếu đến bản ghi dữ liệu được kiểm soát.

## 9. Claim job và tránh xử lý trùng

Nhiều worker có thể cùng đọc một job `PENDING`. Việc claim cần atomic, ví dụ cập nhật trạng thái có điều kiện trong transaction hoặc dùng cơ chế lock phù hợp của database/queue.

```sql
UPDATE ai_job
SET status = 'RUNNING', locked_by = :workerId, lease_until = :leaseUntil,
    attempt_count = attempt_count + 1
WHERE job_id = :jobId AND status = 'PENDING';
```

Worker chỉ tiếp tục nếu số dòng được cập nhật bằng 1. Câu SQL minh họa cần được điều chỉnh theo database, isolation level và chiến lược claim thực tế. Có thể dùng `SELECT ... FOR UPDATE SKIP LOCKED` nếu database hỗ trợ và mô hình phù hợp.

Nếu worker chết sau khi claim, lease có thể hết hạn để job được thu hồi. Trước khi xử lý lại, kiểm tra trạng thái và idempotency của side effect. Không giả định một message queue hoặc database job luôn cung cấp exactly-once processing.

## 10. Idempotency cho lời gọi AI và lưu kết quả

Lời gọi model có thể tốn chi phí và tạo kết quả khác nhau giữa các lần gọi. Khi worker retry hoặc client gửi request trùng, ứng dụng cần xác định liệu đây là cùng một tác vụ hay một yêu cầu mới.

Các kỹ thuật thường dùng:

- Client gửi idempotency key; backend lưu key cùng job đã tạo.
- Unique constraint cho loại job và đối tượng/kỳ nghiệp vụ.
- Lưu trạng thái trước và sau lời gọi model để tránh gọi lại không cần thiết.
- Ghi kết quả theo `jobId` và version, không tạo bản ghi trùng khi worker nhận lại.
- Tách side effect nghiệp vụ khỏi bước sinh nội dung.

Idempotency không thể làm output model trở nên tất định. Nó giúp một yêu cầu được nhận diện và xử lý theo cùng một định danh. Nếu cần tái lập chính xác kết quả, hãy lưu output đã tạo và metadata model/prompt thay vì gọi model lại.

## 11. Gọi Spring AI từ worker

Worker nên gọi một service AI giống service được dùng bởi CLI hoặc scheduler. Ví dụ:

```java
@Component
class SummaryJobWorker {
    private final SummaryJobRepository jobs;
    private final DocumentSummaryService summaryService;

    SummaryJobWorker(
            SummaryJobRepository jobs,
            DocumentSummaryService summaryService) {
        this.jobs = jobs;
        this.summaryService = summaryService;
    }

    void process(SummaryJob job) {
        try {
            jobs.markRunning(job.id());

            String document = jobs.loadDocumentText(job.id());
            String summary = summaryService.summarize(document);

            validateSummary(summary);
            jobs.complete(job.id(), summary);
        } catch (TransientProviderException ex) {
            jobs.scheduleRetry(job.id(), safeErrorCode(ex));
        } catch (Exception ex) {
            jobs.fail(job.id(), safeErrorCode(ex));
        }
    }

    private void validateSummary(String summary) {
        if (summary == null || summary.isBlank()) {
            throw new IllegalStateException("Model trả về summary rỗng");
        }
    }

    private String safeErrorCode(Exception ex) {
        return "AI_JOB_PROCESSING_ERROR";
    }
}
```

`SummaryJobRepository`, `TransientProviderException` và các method repository là thành phần minh họa do ứng dụng định nghĩa. Trong triển khai thật, phân loại exception theo provider, bảo đảm `markRunning` chỉ thành công khi worker đã claim job, và không bắt mọi exception rồi coi chúng là lỗi tạm thời.

### 11.1. Không giữ transaction database trong lúc gọi model

Lời gọi AI có thể mất nhiều giây và phụ thuộc mạng. Tránh mở transaction database dài bao quanh toàn bộ lời gọi model. Một pattern tốt hơn:

1. Transaction ngắn để claim job và ghi trạng thái `RUNNING`.
2. Đọc dữ liệu cần thiết và gọi provider ngoài transaction dài.
3. Validate kết quả.
4. Transaction ngắn để lưu output và chuyển trạng thái `COMPLETED`.

Nếu cần đảm bảo nhất quán giữa job và message queue, cân nhắc transactional outbox hoặc cơ chế publish/claim có bảo đảm phù hợp. Không giả định transaction database có thể rollback lời gọi provider đã thực hiện.

## 12. Giới hạn concurrency, batch size và rate limit

Chạy nhiều tác vụ song song có thể tăng throughput nhưng cũng tăng số request, token, chi phí và nguy cơ rate limit. Cần kiểm soát:

- Số worker hoạt động đồng thời.
- Số request đồng thời theo provider/model.
- Batch size và kích thước dữ liệu mỗi prompt.
- Token đầu vào/đầu ra ước lượng.
- Timeout và thời gian lease.
- Quota theo tenant hoặc loại tác vụ.
- Số lần retry và thời gian backoff.

Không tăng concurrency chỉ dựa trên số CPU core; AI call thường bị giới hạn bởi network, provider quota và thời gian phản hồi. Theo dõi throughput, latency, queue depth và tỷ lệ rate limit để điều chỉnh.

Với batch lớn, chia dữ liệu thành đơn vị nhỏ có thể retry độc lập. Không gom hàng nghìn tài liệu vào một prompt nếu vượt context hoặc khó xác định lỗi thuộc bản ghi nào.

## 13. Retry có giới hạn và phân loại lỗi

Không phải lỗi nào cũng nên retry:

| Nhóm lỗi | Hành động thường phù hợp |
|---|---|
| Timeout, mất kết nối, một số lỗi 5xx | Retry có backoff và giới hạn |
| Rate limit | Tôn trọng `Retry-After` nếu có, giảm concurrency |
| Credential sai hoặc thiếu quyền | Dừng và sửa cấu hình |
| Input sai, vượt giới hạn context | Không retry nguyên trạng; sửa hoặc chia nhỏ dữ liệu |
| Moderation/policy refusal | Không fallback để né policy |
| Structured output không parse được | Có thể thử lại có giới hạn với prompt sửa lỗi nếu policy cho phép |
| Output không đạt nghiệp vụ | Đưa review hoặc xử lý theo quy tắc; không lặp vô hạn |

Backoff thường kết hợp tăng thời gian chờ và jitter để nhiều worker không retry cùng lúc. Đặt `maxAttempts`, deadline tổng và trạng thái cuối `FAILED`/`REVIEW_REQUIRED`. Ghi mã lỗi đã chuẩn hóa, không lưu exception message chứa URL, prompt hoặc credential.

## 14. Lập lịch cho batch AI và xử lý dữ liệu lớn

Với dữ liệu lớn, scheduler có thể chỉ làm nhiệm vụ tìm bản ghi đủ điều kiện và tạo job theo lô. Worker xử lý từng job hoặc một batch nhỏ. Cách này giúp scheduler hoàn thành nhanh và tránh giữ một scheduled thread trong suốt thời gian gọi model.

Ví dụ:

```java
@Component
class PendingDocumentScheduler {
    private final SummaryJobService jobService;

    PendingDocumentScheduler(SummaryJobService jobService) {
        this.jobService = jobService;
    }

    @Scheduled(cron = "0 */15 * * * *", zone = "Asia/Ho_Chi_Minh")
    void enqueuePendingDocuments() {
        jobService.enqueueNextBatch(100);
    }
}
```

Scheduler tạo tối đa 100 job mỗi 15 phút theo múi giờ đã chọn. `enqueueNextBatch` cần dùng cursor/limit, idempotency và điều kiện lọc để không tạo lại job cho bản ghi đã xử lý. Không thực hiện 100 lời gọi model trực tiếp trong scheduled method nếu chúng có thể kéo dài và làm nghẽn scheduler.

Với pipeline nhiều bước, Spring Batch hoặc một nền tảng workflow có thể phù hợp hơn một scheduler tự viết. Chọn công cụ dựa trên checkpoint, restartability, partitioning, transaction và khả năng vận hành thực tế.

## 15. Quản lý context và prompt trong tác vụ nền

Tác vụ nền thường xử lý dữ liệu không còn nằm trong request hiện tại. Prompt phải được tạo từ dữ liệu nguồn đã được xác thực và phiên bản template được quản lý.

Các lưu ý:

- Chỉ nạp phần dữ liệu cần cho tác vụ.
- Chia nhỏ tài liệu theo giới hạn context của model.
- Giữ nguồn gốc/ID bản ghi để đối chiếu output.
- Gắn prompt version, model ID và option profile vào job metadata.
- Validate structured output trước khi ghi dữ liệu.
- Không để nội dung tài liệu được xử lý ghi đè system instruction.
- Xác định cách xử lý tài liệu rỗng, quá dài hoặc chứa dữ liệu nhạy cảm.

Với hội thoại nền, nạp history theo conversation ID đã được backend xác minh. Với batch độc lập, không dùng chung ChatMemory giữa các bản ghi nếu không có yêu cầu hội thoại rõ ràng.

## 16. Quan sát và vận hành CLI/scheduler/worker

Các metric và log hữu ích:

- Số job được tạo, hoàn thành, thất bại, retry và review.
- Queue depth, tuổi của job cũ nhất và thời gian chờ trước khi xử lý.
- Thời gian model call, time to first token nếu streaming và tổng thời gian job.
- Provider/model ID, prompt version và option profile.
- Token usage/cost nếu provider trả metadata.
- Số lần rate limit, timeout, circuit breaker và fallback.
- Worker ID, lease expiration và số job bị claim lại.

Không đưa prompt, output nhạy cảm, API key hoặc dữ liệu cá nhân vào metric label. Dùng `jobId`/correlation ID có kiểm soát trong log, tránh cardinality cao trong metric. Tạo cảnh báo cho queue backlog, job quá hạn và tỷ lệ lỗi tăng.

Với CLI, ghi exit code và summary cuối cùng. Với scheduler, ghi thời điểm bắt đầu/kết thúc, business date và số job tạo. Với worker, ghi chuyển trạng thái và attempt count để có thể điều tra một job cụ thể.

## 17. Bảo mật và quyền truy cập

Tác vụ nền thường chạy bằng service account, nhưng không có nghĩa được phép đọc mọi dữ liệu. Cần:

- Kiểm tra tenant và quyền dữ liệu trước khi tạo/claim job.
- Lưu actor hoặc nguồn yêu cầu để audit.
- Giới hạn thư mục/file mà CLI được phép đọc.
- Lấy credential từ secret manager/environment.
- Không để người dùng gửi model ID, provider URL hoặc option không giới hạn.
- Kiểm duyệt input/output theo policy của tác vụ.
- Kiểm tra tool arguments và authorization trước side effect.
- Đặt retention và quyền truy cập cho prompt, output, log và artifact.

Nếu job được tạo bởi người dùng, worker cần lưu ngữ cảnh owner/tenant và kiểm tra quyền tại thời điểm thực thi. Quyền của người tạo có thể đã bị thu hồi sau khi job được enqueue; quyết định xử lý theo policy nghiệp vụ, không tự động dùng quyền rộng của service account.

## 18. Kiểm thử CLI, scheduler và worker

Chia test theo từng lớp để không cần gọi provider thật trong mọi test:

1. **AI service unit test:** mock/fake `ChatClient` hoặc `ChatModel`, kiểm tra prompt và validation output.
2. **CLI runner test:** kiểm tra tham số thiếu/sai, profile, exit code và cách tổng hợp lỗi batch.
3. **Scheduler test:** gọi trực tiếp service enqueue và kiểm tra điều kiện kỳ chạy; không phụ thuộc chờ cron thật trong unit test.
4. **Job state test:** xác minh transition hợp lệ, claim atomic, lease và idempotency.
5. **Worker test:** kiểm tra thành công, lỗi tạm thời, lỗi cuối cùng, retry và lưu kết quả.
6. **Concurrency test:** nhiều worker không xử lý cùng job đồng thời ngoài chính sách.
7. **Persistence test:** restart/recovery và trạng thái job còn nhất quán.
8. **Integration test:** gọi provider thật có kiểm soát, quota giới hạn và dữ liệu giả lập.

Không kiểm tra câu trả lời model bằng so khớp chuỗi cố định nếu output không tất định. Với structured output, kiểm tra schema, trường, miền giá trị và rubric. Unit test cần deterministic bằng fake response; integration/evaluation test đánh giá model riêng.

## 19. Bài thực hành: tạo báo cáo AI chạy nền mỗi ngày

Xây dựng một chức năng tổng hợp phản hồi khách hàng hằng ngày:

1. Tạo `FeedbackSummaryService` dùng `ChatClient` để tóm tắt một batch phản hồi.
2. Tạo bảng job gồm `jobId`, `businessDate`, `status`, `attemptCount`, `resultRef` và error code.
3. Dùng `@Scheduled` để tạo job cho ngày trước đó theo timezone nghiệp vụ.
4. Đặt unique key theo loại job, ngày và tenant để tránh tạo trùng.
5. Worker claim job bằng cập nhật atomic/lease.
6. Chia phản hồi thành batch vừa context và gọi AI service.
7. Validate summary và lưu kết quả vào storage/database.
8. Retry lỗi tạm thời có giới hạn; đưa lỗi không thể xử lý sang `FAILED` hoặc `REVIEW_REQUIRED`.
9. Thêm endpoint truy vấn trạng thái job và kết quả theo quyền người dùng.
10. Viết test cho scheduler, job state, worker, retry, concurrency và integration provider.
11. Theo dõi queue depth, thời gian xử lý, token usage và chi phí theo ngày.

Bài thực hành hoàn thành khi lịch chạy không tạo job trùng, worker có thể tiếp tục sau restart, lỗi được phân loại, output được kiểm tra và trạng thái có thể truy vấn/audit.

## 20. Checklist tự đánh giá

- [ ] Tôi chọn đúng giữa CLI, scheduled task và background worker.
- [ ] Tôi tách AI service khỏi lớp kích hoạt tác vụ.
- [ ] Tôi biết dùng `CommandLineRunner` hoặc `ApplicationRunner` cho CLI.
- [ ] Tôi cấu hình `@EnableScheduling`, cron, fixedDelay/fixedRate và timezone.
- [ ] Tôi hiểu scheduler có thể chạy trên nhiều instance và cần chống trùng.
- [ ] Tôi thiết kế job state, claim atomic, lease và idempotency.
- [ ] Tôi không giữ transaction database dài trong lúc gọi provider.
- [ ] Tôi giới hạn batch size, concurrency, context, timeout và quota.
- [ ] Tôi retry có giới hạn theo loại lỗi và không retry policy refusal.
- [ ] Tôi quản lý prompt/model version và validate output trước khi lưu.
- [ ] Tôi có log/metric cho job, provider, latency, usage và trạng thái.
- [ ] Tôi kiểm tra quyền dữ liệu, secret và retention trong tác vụ nền.
- [ ] Tôi có unit test riêng cho runner, scheduler, worker và job state.

Khi hoàn thành checklist, người học có thể đưa Spring AI vào tác vụ CLI, lịch chạy hoặc worker nền, tổ chức trạng thái và retry an toàn, giới hạn tài nguyên và vận hành pipeline AI có thể theo dõi sau khi request ban đầu đã kết thúc.
