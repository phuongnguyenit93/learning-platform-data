# Quản lý ranh giới giao dịch cơ sở dữ liệu khi gọi dịch vụ AI

Khi một nghiệp vụ vừa cập nhật database vừa gọi chat model/provider AI, hai thao tác đó thuộc hai hệ thống độc lập. Transaction của Spring quản lý tài nguyên database được cấu hình trong ứng dụng; nó không thể rollback một request đã được provider nhận và xử lý. Vì vậy, không nên giữ transaction database mở trong toàn bộ thời gian chờ AI. Cách an toàn hơn là chia quy trình thành các transaction ngắn: chuẩn bị và ghi nhận công việc, gọi AI bên ngoài transaction, sau đó mở transaction khác để lưu kết quả đã kiểm tra.

Ranh giới này đặc biệt quan trọng vì lời gọi AI phụ thuộc mạng, có độ trễ khó dự đoán, có thể timeout sau khi provider đã xử lý, có thể bị retry và thường phát sinh chi phí. Một transaction dài làm giữ connection/lock trong lúc không có thao tác database, gây nghẽn connection pool và tăng nguy cơ deadlock hoặc timeout. Ngược lại, nếu tách các bước mà không thiết kế trạng thái, idempotency và phục hồi, ứng dụng có thể lưu thiếu kết quả hoặc gọi model nhiều lần ngoài ý muốn.

## 1. Vì sao không giữ transaction qua lời gọi AI?

Transaction database thường được dùng để gom các thao tác đọc/ghi có liên quan thành một đơn vị commit hoặc rollback. Ví dụ cập nhật trạng thái đơn hàng và ghi lịch sử đơn hàng cần thành công cùng nhau. Nhưng request đến AI provider là một lời gọi mạng nằm ngoài transaction manager của database.

Một flow dễ gây vấn đề:

    @Transactional
    public Summary summarizeAndSave(Long documentId) {
        Document document = repository.findById(documentId).orElseThrow();
        String summary = chatClient.prompt()
                .user(document.getText())
                .call()
                .content();
        document.setSummary(summary);
        return repository.save(document);
    }

Trong ví dụ này, transaction có thể mở trước khi truy vấn document và chỉ kết thúc sau khi model trả lời. Nếu provider mất 20 giây, connection database có thể bị giữ trong suốt khoảng thời gian đó dù ứng dụng không cần ghi database. Khi nhiều request chạy đồng thời, connection pool nhanh chóng cạn.

Các rủi ro chính:

- Giữ database connection và transaction context trong lúc chờ mạng.
- Giữ row lock hoặc các lock khác lâu hơn cần thiết.
- Tăng khả năng transaction timeout, deadlock và contention.
- Làm giảm throughput của các request database khác.
- Tạo cảm giác sai rằng rollback database có thể hoàn tác request AI.
- Khó retry vì không biết provider đã xử lý request trước khi client timeout hay chưa.

Chỉ nên giữ transaction mở cho phần thao tác database ngắn, có tính nguyên tử thực sự. Gọi provider bên ngoài transaction đó.

## 2. Database transaction không bao trùm provider request

Một transaction manager JDBC/JPA thường quản lý transaction trên database mà nó kết nối. Nó không tự tham gia vào transaction của dịch vụ AI bên ngoài. Nếu database rollback sau khi provider đã tạo câu trả lời, provider không tự xóa kết quả, hoàn lại token hoặc đảo ngược chi phí.

Ví dụ trình tự:

1. Ứng dụng mở transaction.
2. Ứng dụng đọc dữ liệu và gọi provider.
3. Provider hoàn thành việc sinh nội dung.
4. Ứng dụng gặp lỗi khi ghi database.
5. Database rollback.

Kết quả AI vẫn đã được tạo ở phía provider dù database không lưu được. Đây là một dạng trạng thái không đồng bộ giữa hai hệ thống. Không có annotation @Transactional nào tự biến database và provider thành một distributed transaction có atomic commit.

Vì thế, cần thiết kế quy trình có trạng thái và khả năng phục hồi. Hãy xem lời gọi AI như một external side effect có thể hoàn tất độc lập, có timeout, có thể không xác định kết quả khi mất kết nối và có thể phát sinh chi phí.

## 3. Chia quy trình thành các transaction ngắn

Một pattern phổ biến gồm ba pha:

1. **Prepare/claim:** mở transaction ngắn để xác thực dữ liệu, ghi nhận yêu cầu AI hoặc claim job, lưu snapshot/phiên bản đầu vào và chuyển trạng thái sang PENDING/RUNNING. Commit transaction.
2. **Call AI:** gọi ChatClient hoặc ChatModel bên ngoài transaction database. Không giữ connection/lock database trong lúc chờ provider.
3. **Finalize:** sau khi nhận và validate output, mở transaction mới để lưu kết quả, metadata cần thiết và chuyển trạng thái sang COMPLETED. Nếu lỗi, mở transaction riêng để ghi FAILED hoặc RETRY_WAIT.

    Transaction A:
      - kiểm tra bản ghi và quyền
      - tạo AI job / attempt
      - lưu input reference và version
      - commit

    Không có transaction database:
      - gọi AI provider
      - nhận ChatResponse
      - parse và validate output

    Transaction B:
      - kiểm tra job/lease/version
      - lưu kết quả
      - cập nhật trạng thái
      - commit

Nếu model call thất bại, không giữ transaction A để rollback sau một khoảng chờ dài. Ghi trạng thái lỗi hoặc lịch retry trong một transaction ngắn khác. Cách này giúp mỗi pha có trạng thái rõ và có thể phục hồi sau restart.

## 4. Định nghĩa trạng thái cho một AI operation

Với tác vụ dài hoặc có thể retry, nên có một bản ghi operation/job thay vì chỉ một method call đồng bộ. Ví dụ các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| PENDING | Yêu cầu đã được ghi nhận, đang chờ worker xử lý |
| RUNNING | Worker đã claim và đang thực hiện |
| SUCCEEDED | Output đã được validate và lưu thành công |
| RETRY_WAIT | Gặp lỗi tạm thời, chờ đến thời điểm retry |
| FAILED | Lỗi cuối cùng hoặc đã hết số lần thử |
| REVIEW_REQUIRED | Output cần người xác nhận trước khi dùng |
| CANCELLED | Yêu cầu bị hủy trước khi hoàn tất |

Một operation record có thể lưu:

- operationId và loại tác vụ.
- Entity ID, tenant ID và actor đã yêu cầu.
- Input reference, input version hoặc hash.
- Model/provider và prompt version dự kiến.
- Status, attempt count, nextAttemptAt.
- Lease owner/token và lease expiration nếu có worker.
- Provider request ID nếu được trả về.
- Output reference, metadata đã làm sạch và error code.
- createdAt, startedAt, completedAt và updatedAt.

Không nhất thiết lưu toàn bộ prompt hoặc dữ liệu nhạy cảm trong bảng operation. Có thể lưu tham chiếu đến bản ghi đầu vào đã được kiểm soát quyền truy cập.

## 5. Ví dụ service với transaction ở hai phía của lời gọi AI

Tách phần database và phần gọi AI thành các bean/service riêng để ranh giới transaction dễ nhìn thấy. Ví dụ minh họa:

    @Service
    class AiSummaryOrchestrator {
        private final SummaryPreparationService preparation;
        private final SummaryAiClient aiClient;
        private final SummaryFinalizationService finalization;

        AiSummaryOrchestrator(
                SummaryPreparationService preparation,
                SummaryAiClient aiClient,
                SummaryFinalizationService finalization) {
            this.preparation = preparation;
            this.aiClient = aiClient;
            this.finalization = finalization;
        }

        SummaryResult execute(Long documentId) {
            PreparedSummary request = preparation.prepare(documentId);

            String output = aiClient.summarize(request.text());
            validateOutput(output);

            return finalization.complete(request.operationId(), output);
        }

        private void validateOutput(String output) {
            if (output == null || output.isBlank()) {
                throw new IllegalStateException("AI trả về nội dung rỗng");
            }
        }
    }

    @Service
    class SummaryPreparationService {
        private final DocumentRepository documents;
        private final AiOperationRepository operations;

        @Transactional
        PreparedSummary prepare(Long documentId) {
            Document document = documents.findById(documentId)
                    .orElseThrow();
            // Kiểm tra quyền, trạng thái và version của tài liệu.
            AiOperation operation = operations.createPending(
                    document.getId(), document.getVersion());
            return new PreparedSummary(
                    operation.getId(), document.getText(), document.getVersion());
        }
    }

    @Service
    class SummaryAiClient {
        private final ChatClient chatClient;

        SummaryAiClient(ChatClient chatClient) {
            this.chatClient = chatClient;
        }

        String summarize(String text) {
            return chatClient.prompt()
                    .system("Tóm tắt tài liệu chính xác, không tự thêm dữ kiện.")
                    .user(text)
                    .call()
                    .content();
        }
    }

    @Service
    class SummaryFinalizationService {
        private final AiOperationRepository operations;
        private final DocumentSummaryRepository summaries;

        @Transactional
        SummaryResult complete(Long operationId, String output) {
            AiOperation operation = operations.findByIdForUpdate(operationId)
                    .orElseThrow();
            // Kiểm tra trạng thái, version và quyền hoàn tất.
            Summary summary = summaries.save(
                    new Summary(operation.getDocumentId(), output));
            operation.markSucceeded(summary.getId());
            return new SummaryResult(summary.getId(), output);
        }
    }

Các kiểu PreparedSummary, SummaryResult, AiOperation và repository trong ví dụ là kiểu do ứng dụng định nghĩa. Điểm cốt lõi là method prepare() và complete() có transaction riêng; method summarize() gọi provider khi không có transaction database bao quanh. Cần triển khai xử lý lỗi và cập nhật trạng thái riêng trong code production.

## 6. Chú ý proxy của Spring @Transactional

Spring thường áp dụng transaction bằng proxy. Lời gọi từ một bean khác đi qua proxy mới kích hoạt transaction theo annotation. Nếu một method trong cùng class gọi method khác được gắn @Transactional (self-invocation), lời gọi nội bộ thường không đi qua proxy nên transaction annotation ở method được gọi có thể không được áp dụng như mong đợi.

Ví dụ dễ hiểu nhầm:

    @Service
    class AiService {
        public void execute() {
            prepare(); // lời gọi nội bộ trong cùng instance
            callModel();
            complete(); // lời gọi nội bộ trong cùng instance
        }

        @Transactional
        public void prepare() { ... }

        @Transactional
        public void complete() { ... }
    }

Không nên dựa vào cách tổ chức này để tạo hai transaction độc lập. Đặt các pha transactional trong bean riêng hoặc dùng TransactionTemplate để xác định ranh giới tường minh. Cũng cần nhớ rằng transaction propagation và rollback rules có thể thay đổi hành vi; kiểm tra cấu hình transaction manager của ứng dụng.

## 7. Dùng TransactionTemplate khi cần ranh giới tường minh

Nếu muốn điều khiển transaction trực tiếp trong một orchestrator, TransactionTemplate là lựa chọn rõ ràng. Ví dụ:

    @Service
    class AiOperationService {
        private final TransactionTemplate transactionTemplate;
        private final ChatClient chatClient;
        private final AiOperationRepository operations;

        String execute(Long operationId, String input) {
            transactionTemplate.execute(status -> {
                operations.markRunning(operationId);
                return null;
            });

            // Transaction ở trên đã kết thúc trước khi gọi provider.
            String output = chatClient.prompt()
                    .user(input)
                    .call()
                    .content();

            transactionTemplate.execute(status -> {
                operations.storeOutputAndComplete(operationId, output);
                return null;
            });
            return output;
        }
    }

Đây là ví dụ rút gọn: cần kiểm tra trạng thái, validate output, xử lý exception và bảo đảm thao tác cập nhật thuộc đúng operation. TransactionTemplate dùng transaction manager đã cấu hình; mỗi lần execute tạo ranh giới transaction theo propagation mặc định của template. Không gọi model bên trong callback execute().

## 8. Tại sao timeout tạo ra kết quả không xác định?

Timeout ở client không chứng minh provider chưa xử lý request. Có thể xảy ra các trường hợp:

- Request chưa rời khỏi ứng dụng.
- Request đến provider nhưng provider chưa bắt đầu xử lý.
- Provider đang xử lý thì kết nối bị ngắt.
- Provider đã hoàn tất và tạo output nhưng response bị mất trên đường về.
- Ứng dụng nhận response nhưng chết trước khi lưu output.

Ở các trường hợp sau, retry có thể gọi model lần nữa, tạo thêm output và phát sinh chi phí. Với model không tất định, output lần hai cũng có thể khác lần đầu.

Vì vậy, cần phân biệt:

- **Known failure:** biết chắc request chưa được gửi hoặc bị từ chối trước khi xử lý.
- **Retryable failure:** lỗi tạm thời có thể thử lại theo hợp đồng provider.
- **Unknown outcome:** không biết provider đã hoàn tất hay chưa.

Với unknown outcome, không tự động retry mù quáng. Ghi trạng thái phù hợp, tra provider request ID nếu có, kiểm tra khả năng idempotency của endpoint và áp dụng chính sách phục hồi.

## 9. Idempotency và chống tạo kết quả trùng

Idempotency giúp nhận diện nhiều lần gửi cùng một yêu cầu nghiệp vụ. Có thể dùng:

- Idempotency key do client tạo hoặc backend cấp.
- Unique constraint theo entity ID, task type và input version.
- Một operation record duy nhất cho cùng yêu cầu.
- Attempt record riêng cho từng lần gọi provider.
- Lưu output thành công trước khi trả kết quả cho client.
- Kiểm tra operation đã SUCCEEDED trước khi thực hiện lại.

Ví dụ key có thể được tạo từ documentId, version, loại tác vụ và prompt version. Không nên chỉ hash văn bản đầu vào nếu hai người dùng khác nhau có quyền và ngữ cảnh khác nhau.

Idempotency ở tầng database không đảm bảo provider chỉ sinh đúng một lần. Nếu provider hỗ trợ idempotency key cho API sinh nội dung, truyền key theo đúng hợp đồng. Nếu không hỗ trợ, ứng dụng chỉ có thể giảm trùng lặp bằng operation state, lưu request ID và kiểm soát retry; không thể cam kết exactly-once cho external generation.

## 10. Lưu attempt riêng để truy vết

Một operation có thể có nhiều lần thử. Tách bảng attempt giúp hiểu được chuyện gì xảy ra:

| Trường attempt | Ý nghĩa |
|---|---|
| attemptId | Định danh lần gọi |
| operationId | Operation gốc |
| attemptNumber | Thứ tự lần thử |
| provider/model | Backend được gọi |
| startedAt/finishedAt | Thời gian xử lý |
| providerRequestId | ID từ provider nếu có |
| outcome | SUCCESS, ERROR hoặc UNKNOWN |
| errorCode | Lỗi đã chuẩn hóa |
| usage/cost | Metadata nếu provider trả về |

Không lưu secret, raw exception hoặc toàn bộ nội dung nhạy cảm vào attempt log. Có thể lưu output ở storage riêng và chỉ tham chiếu đến nó. Attempt history giúp phân biệt một operation bị retry với nhiều operation nghiệp vụ khác nhau.

## 11. Cập nhật trạng thái lỗi bằng transaction ngắn

Khi provider call lỗi, cập nhật operation trong một transaction ngắn:

    @Transactional
    public void markRetryWait(Long operationId, String errorCode,
                              Instant nextAttemptAt) {
        AiOperation operation = repository.findByIdForUpdate(operationId)
                .orElseThrow();
        operation.scheduleRetry(errorCode, nextAttemptAt);
    }

Nếu lỗi không thể retry hoặc đã hết số lần thử, chuyển sang FAILED. Nếu output có thể cần con người xác nhận, chuyển sang REVIEW_REQUIRED. Không để operation ở RUNNING mãi mãi khi worker chết; dùng lease/heartbeat và một tiến trình recovery để tìm operation quá hạn.

Không ghi nội dung exception thô vào errorCode. Chuẩn hóa lỗi theo nhóm như PROVIDER_TIMEOUT, RATE_LIMITED, INVALID_REQUEST, OUTPUT_INVALID hoặc STORAGE_FAILURE; log chi tiết đã làm sạch ở nơi có quyền truy cập phù hợp.

## 12. Kết hợp transactional outbox khi enqueue job

Một lỗi thường gặp là ghi job vào database rồi publish message lên broker trong hai thao tác riêng. Nếu database commit thành công nhưng publish thất bại, job không được worker nhận. Nếu publish thành công nhưng database rollback, worker có thể nhận một message không có job tương ứng.

Transactional outbox giải quyết khoảng trống này bằng cách ghi business/job record và outbox event trong cùng transaction database. Một publisher riêng đọc outbox đã commit và gửi message đến broker; sau đó đánh dấu event đã gửi. Consumer cần idempotent vì message có thể được gửi lại.

    Transaction:
      - insert ai_operation
      - insert outbox_event
      - commit

    Publisher:
      - đọc outbox chưa gửi
      - publish message
      - đánh dấu đã gửi

Outbox bảo đảm event được ghi cùng transaction với dữ liệu nội bộ. Nó không tạo transaction phân tán với provider AI. Worker vẫn gọi provider bên ngoài transaction và phải quản lý timeout/retry/idempotency riêng.

## 13. Dùng @TransactionalEventListener(AFTER_COMMIT)

Với một tác vụ đơn giản trong cùng ứng dụng, có thể phát application event trong transaction và lắng nghe sau khi commit:

    @Component
    class AiRequestListener {
        private final AiJobService jobService;

        AiRequestListener(AiJobService jobService) {
            this.jobService = jobService;
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void onDocumentApproved(DocumentApproved event) {
            jobService.enqueue(event.documentId());
        }
    }

Listener AFTER_COMMIT chỉ chạy sau khi transaction thành công, giúp tránh gọi AI cho dữ liệu chưa commit. Tuy nhiên, nếu process chết sau commit nhưng trước khi listener hoàn thành, event trong bộ nhớ có thể bị mất. Với yêu cầu durability, dùng outbox hoặc cơ chế message bền vững thay vì chỉ dựa vào application event.

## 14. Không giữ transaction trong streaming response

Với streaming, thời gian kết nối có thể dài và số chunk không xác định. Không mở transaction database trước khi bắt đầu stream rồi giữ nó đến khi Flux complete. Điều đó có thể giữ connection/lock suốt thời gian người dùng nhận nội dung.

Các cách tổ chức:

- Tạo operation và commit trước khi bắt đầu stream.
- Nhận chunk và chuyển tiếp đến client mà không giữ transaction database.
- Nếu cần lưu chunk, ghi theo batch hoặc buffer có giới hạn bằng các transaction ngắn.
- Khi stream complete, mở transaction để lưu trạng thái cuối và metadata.
- Nếu stream lỗi hoặc bị hủy, ghi nhận trạng thái PARTIAL/FAILED/CANCELLED theo policy.

Không coi stream bị client hủy là provider chắc chắn đã ngừng sinh. Kiểm tra khả năng cancellation của adapter và provider. Nếu output một phần được lưu, cần đánh dấu rõ là chưa hoàn chỉnh để không bị sử dụng như kết quả thành công.

## 15. Transaction propagation và @Async

Một số điểm cần lưu ý:

- REQUIRED tham gia transaction hiện có nếu có; nếu không có thì tạo transaction mới.
- REQUIRES_NEW tạm treo transaction hiện tại và tạo transaction độc lập. Nó không tự giải quyết việc transaction ngoài đang giữ connection trong lúc gọi AI.
- Ném runtime exception thường kích hoạt rollback theo mặc định; checked exception có thể cần rollbackFor tùy cấu hình.
- @Async chạy công việc ở thread khác. Transaction gắn với thread hiện tại không tự truyền sang thread worker.
- Gọi method @Transactional qua self-invocation thường không đi qua proxy.

Không dùng REQUIRES_NEW như cách chữa cho một method đang giữ transaction qua provider call. Trước hết hãy đặt lời gọi AI bên ngoài mọi transaction dài. Dùng @Async hoặc executor để chuyển công việc nền, nhưng phải lưu trạng thái và xử lý lỗi ở worker; đừng dựa vào thread mới như một cơ chế durability.

## 16. Optimistic locking và tránh ghi đè dữ liệu mới

Trong thời gian model xử lý, bản ghi nguồn có thể được người dùng hoặc process khác cập nhật. Nếu output AI được tạo từ version cũ nhưng ghi đè lên dữ liệu mới, ứng dụng có thể mất cập nhật.

Các cách bảo vệ:

- Lưu source version trong operation khi chuẩn bị request.
- Khi finalize, so sánh version hiện tại với version đã dùng để tạo prompt.
- Dùng @Version/optimistic locking nếu entity hỗ trợ.
- Nếu version thay đổi, đánh dấu STALE_INPUT hoặc yêu cầu chạy lại theo policy.
- Không ghi output vào bản ghi nguồn nếu không còn phù hợp; có thể lưu thành artifact riêng chờ duyệt.

Output AI là kết quả dựa trên snapshot đầu vào tại một thời điểm. Hãy giữ quan hệ giữa output, source version, prompt version và model version để truy vết.

## 17. Kết hợp transaction với kiểm tra output và moderation

Không lưu kết quả model như dữ liệu nghiệp vụ đã được xác nhận ngay khi nhận response. Trước khi finalize:

1. Kiểm tra response có nội dung/generation hợp lệ.
2. Parse structured output nếu tác vụ yêu cầu.
3. Validate schema, trường bắt buộc và miền giá trị.
4. Kiểm duyệt output nếu policy yêu cầu.
5. Kiểm tra quy tắc nghiệp vụ và quyền side effect.
6. Chuyển sang REVIEW_REQUIRED nếu chưa đủ căn cứ.
7. Chỉ commit kết quả được chấp nhận.

Các bước kiểm tra có thể chạy ngoài transaction database nếu chúng không cần khóa dữ liệu. Transaction cuối nên ngắn, chỉ kiểm tra trạng thái/version cần thiết rồi lưu output và cập nhật trạng thái.

Nếu moderation hoặc validation service cũng là external call, không kéo dài transaction database để chờ chúng. Quản lý chúng như các bước trong workflow và ghi trạng thái phù hợp.

## 18. Bảo mật và quyền truy cập trong hai pha transaction

Quyền truy cập cần được kiểm tra ở thời điểm phù hợp:

- Trước khi tạo operation: người yêu cầu có quyền bắt đầu tác vụ trên dữ liệu không?
- Khi worker xử lý: dữ liệu vẫn thuộc tenant/owner được phép không?
- Khi finalize: operation còn hợp lệ và worker có lease/version đúng không?
- Khi đọc output: người dùng hiện tại có quyền xem kết quả không?

Không dùng service account có quyền rộng để bỏ qua kiểm tra tenant. Nếu quyền bị thu hồi sau khi enqueue, policy phải xác định job tiếp tục, dừng hoặc cần review. Không gửi dữ liệu đến provider nếu policy dữ liệu không cho phép.

Không lưu API key, access token hoặc dữ liệu cá nhân không cần thiết trong operation/attempt. Log chỉ chứa ID, trạng thái, provider/model và mã lỗi đã làm sạch. Prompt và output nên được bảo vệ theo cùng mức độ nhạy cảm của dữ liệu nguồn.

## 19. Kiểm thử ranh giới transaction

Nên kiểm thử không chỉ kết quả cuối mà cả việc transaction có kết thúc trước lời gọi AI hay không:

1. **Prepare test:** operation và snapshot đầu vào được commit trước khi service gọi provider.
2. **No-long-transaction test:** khi fake ChatClient đang chờ, không có transaction database mở cho flow orchestration.
3. **Finalize test:** output hợp lệ được lưu cùng trạng thái SUCCEEDED trong một transaction.
4. **Provider failure test:** lỗi provider cập nhật RETRY_WAIT/FAILED mà không giữ transaction chuẩn bị.
5. **DB failure after AI test:** mô phỏng lỗi lưu kết quả sau khi provider đã trả; xác minh operation có thể phục hồi và không giả định provider rollback.
6. **Timeout/unknown outcome test:** kiểm tra attempt được ghi là UNKNOWN khi không biết provider đã hoàn tất chưa.
7. **Idempotency test:** cùng key không tạo operation hoặc kết quả nghiệp vụ trùng.
8. **Version conflict test:** source thay đổi trong khi model chạy thì output cũ không ghi đè dữ liệu mới.
9. **Outbox test:** job và event được commit cùng nhau; publisher retry không làm consumer xử lý side effect trùng.
10. **Streaming test:** complete/error/cancel cập nhật trạng thái mà không giữ transaction trong suốt stream.

Có thể dùng test transaction manager, spy, fake ChatClient hoặc callback đồng bộ để xác minh thứ tự. Integration test với database thật giúp kiểm tra lock, isolation, optimistic locking và outbox. Không cần gọi provider thật cho mọi unit test.

## 20. Quan sát và vận hành

Theo dõi các chỉ số:

- Thời gian transaction prepare và finalize.
- Thời gian chờ provider riêng biệt.
- Số operation PENDING, RUNNING, RETRY_WAIT, FAILED và quá hạn.
- Tuổi lease và số lần claim lại.
- Connection pool usage, transaction timeout và lock wait.
- Provider latency, timeout, rate limit và usage/cost nếu có.
- Tỷ lệ unknown outcome và số attempt trên mỗi operation.
- Số source version conflict và output cần review.

Tách metric database transaction khỏi metric provider call. Nếu chỉ đo tổng thời gian method, sẽ khó biết nghẽn nằm ở database hay provider. Tránh log prompt/output nhạy cảm; dùng correlation ID/operation ID và policy retention rõ ràng.

## 21. Bài thực hành: tạo bản tóm tắt tài liệu với transaction ngắn

Xây dựng một tác vụ tóm tắt tài liệu:

1. Tạo bảng ai_operation và ai_attempt với trạng thái, input version, attempt count và error code.
2. Tạo PreparationService dùng @Transactional để kiểm tra quyền, đọc snapshot tài liệu và tạo operation PENDING.
3. Tạo AiSummaryClient chỉ chịu trách nhiệm gọi ChatClient, không mở transaction database.
4. Tạo FinalizationService dùng @Transactional để kiểm tra operation/version, lưu summary và chuyển SUCCEEDED.
5. Nếu provider timeout, ghi attempt UNKNOWN hoặc RETRY_WAIT theo chính sách; không giả định request chưa được xử lý.
6. Thêm idempotency key để request gửi lại không tạo operation trùng.
7. Thêm worker lease/recovery để operation RUNNING quá hạn có thể được điều tra hoặc claim lại.
8. Mô phỏng lỗi database sau khi AI đã trả output và thiết kế cách phục hồi.
9. Thử cập nhật tài liệu trong lúc model đang xử lý; xác minh optimistic locking ngăn output cũ ghi đè.
10. Viết test chứng minh transaction prepare/finalize ngắn và không bao quanh lời gọi provider.

Bài thực hành hoàn thành khi lời gọi AI diễn ra ngoài transaction database, operation có thể truy vết qua từng trạng thái, retry không tạo side effect trùng ngoài ý muốn và lỗi giữa các hệ thống có chiến lược phục hồi rõ ràng.

## 22. Checklist tự đánh giá

- [ ] Tôi hiểu transaction database không bao trùm hay rollback được request đến AI provider.
- [ ] Tôi không giữ transaction/connection/lock trong lúc chờ model.
- [ ] Tôi chia flow thành prepare, external AI call và finalize.
- [ ] Tôi lưu operation/job state và attempt để có thể phục hồi.
- [ ] Tôi hiểu timeout có thể tạo unknown outcome.
- [ ] Tôi dùng idempotency key nhưng không tuyên bố exactly-once nếu provider không hỗ trợ.
- [ ] Tôi cập nhật trạng thái lỗi bằng transaction ngắn.
- [ ] Tôi hiểu proxy/self-invocation của @Transactional và giới hạn của @Async.
- [ ] Tôi dùng outbox hoặc cơ chế bền vững khi cần bảo đảm enqueue sau commit.
- [ ] Tôi kiểm tra source version trước khi ghi output.
- [ ] Tôi không giữ transaction qua streaming response.
- [ ] Tôi kiểm tra authorization, validation và moderation trước khi finalize.
- [ ] Tôi có test cho provider timeout, DB failure sau AI, retry, concurrency và version conflict.
- [ ] Tôi theo dõi transaction time, provider latency, connection pool và operation backlog riêng biệt.

Khi hoàn thành checklist, người học có thể tích hợp Spring AI vào nghiệp vụ có cập nhật database mà vẫn giữ transaction ngắn, xử lý đúng giới hạn giữa hệ thống nội bộ và provider bên ngoài, đồng thời xây dựng cơ chế retry, idempotency và phục hồi có thể vận hành.
