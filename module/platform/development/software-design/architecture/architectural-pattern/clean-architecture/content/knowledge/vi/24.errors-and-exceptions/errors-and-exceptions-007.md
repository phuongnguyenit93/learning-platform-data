# Phân loại lỗi có thể thử lại và xử lý thất bại một phần của luồng nghiệp vụ

## 1. Một luồng nghiệp vụ có thể thất bại sau khi đã tạo tác động

Giả sử người học đăng ký một khóa học có thu phí. Luồng gồm:

1. Giữ một chỗ trong lớp.
2. Yêu cầu cổng thanh toán thu tiền.
3. Xác nhận Enrollment.
4. Gửi email xác nhận.

Nếu cổng thanh toán timeout, liệu tiền đã bị trừ chưa? Nếu Enrollment đã xác nhận nhưng email service ngừng hoạt động, có nên hủy đăng ký? Nếu request được gửi lại, làm sao tránh thu tiền hai lần?

Hai vấn đề cần giải quyết:

- **Retryable failure:** lỗi có khả năng tự hết nếu thực hiện lại thao tác sau một khoảng thời gian.
- **Partial failure:** một số bước đã hoàn thành, bước khác thất bại; hệ thống phải tiếp tục, bù trừ hoặc chuyển sang trạng thái cần xử lý.

Bài thuộc chương **Lỗi và ngoại lệ** của module Clean Architecture. Mục tiêu là phân loại lỗi theo ý nghĩa và khả năng phục hồi, đặt retry ở đúng boundary, và thiết kế workflow có thể tiếp tục an toàn sau khi một phần đã commit.

Sau bài, người học có thể phân biệt business rejection, permanent failure, transient failure và unknown outcome; chọn thao tác có thể retry; thiết kế bounded retry; xử lý partial failure bằng durable workflow, idempotency, outbox và compensation; kiểm thử timeout, duplicate delivery và crash giữa các bước.

## 2. Phân loại lỗi theo ý nghĩa, không chỉ theo exception class

Tên exception từ framework/vendor không đủ để quyết định retry. Adapter phải chuyển lỗi kỹ thuật thành **error taxonomy** mà application hiểu được.

| Nhóm | Ví dụ | Xử lý thường phù hợp |
| --- | --- | --- |
| Business rejection | Lớp hết chỗ, người học đã đăng ký, thanh toán bị từ chối | Trả kết quả nghiệp vụ; không retry tự động |
| Permanent technical failure | Credentials sai, request/schema không hợp lệ, thiếu cấu hình | Báo lỗi; sửa dữ liệu/cấu hình trước |
| Transient failure | Connection reset, rate limit, service tạm unavailable, deadlock | Có thể retry nếu thao tác an toàn và còn budget |
| Outcome unknown | Timeout sau khi gửi lệnh; không biết provider đã commit chưa | Tra cứu bằng operation/idempotency key trước khi gửi lại |
| Internal defect | Null bug, invariant bị phá, mapping sai | Không retry; sửa code và phát cảnh báo |

Ví dụ:
- PAYMENT_DECLINED là kết quả nghiệp vụ, không phải lỗi transient.
- HTTP 429 thường có thể retry theo Retry-After, nhưng vẫn phải tôn trọng deadline.
- HTTP 500 không mặc định luôn retryable; provider có thể trả 500 sau khi đã thực hiện side effect.
- SQL deadlock/serialization failure thường có thể retry **toàn bộ transaction** bằng transaction mới.
- Unique constraint do business duplicate thường là conflict đã biết, không phải lỗi để retry liên tục.

**Phân loại theo nguyên nhân và trạng thái side effect.** Không bắt mọi exception rồi retry.

## 3. Phân biệt kết quả nghiệp vụ với lỗi kỹ thuật

Use case có thể trả kết quả cho những tình huống đã được dự kiến trong business contract:

~~~java
public sealed interface EnrollmentResult {
    record Confirmed(UUID enrollmentId) implements EnrollmentResult {}
    record CourseFull() implements EnrollmentResult {}
    record AlreadyEnrolled(UUID enrollmentId) implements EnrollmentResult {}
    record PaymentDeclined(String reasonCode) implements EnrollmentResult {}
}
~~~

Những kết quả này không cần exception để điều khiển luồng bình thường. Khóa học hết chỗ là một quyết định nghiệp vụ có thể trình bày cho người học.

Ngược lại, database không truy cập được hoặc provider timeout là lỗi kỹ thuật. Application có thể nhận một kiểu lỗi độc lập vendor:

~~~java
public enum FailureKind {
    TRANSIENT,
    PERMANENT,
    OUTCOME_UNKNOWN
}

public final class DependencyFailure extends RuntimeException {
    private final FailureKind kind;
    private final String dependency;
    private final Duration retryAfter;

    public DependencyFailure(
        FailureKind kind,
        String dependency,
        Duration retryAfter,
        Throwable cause
    ) {
        super("Dependency operation failed: " + dependency, cause);
        this.kind = kind;
        this.dependency = dependency;
        this.retryAfter = retryAfter;
    }

    public FailureKind kind() { return kind; }
    public String dependency() { return dependency; }
    public Duration retryAfter() { return retryAfter; }
}
~~~

Đây là contract nội bộ minh họa; có thể dùng sealed error/result types thay exception tùy convention. Không đưa SocketTimeoutException, PSQLException hay vendor SDK response vào domain. Adapter phân loại chúng dựa trên tài liệu và semantics của dependency.

## 4. Timeout không đồng nghĩa thao tác thất bại

Giả sử application gửi yêu cầu capture payment:

~~~text
Client -> Payment provider: capture payment-123
Provider: đã capture thành công
Provider -> Client: response bị mất
Client: timeout
~~~

Client không thể kết luận payment chưa được capture. Đây là **unknown outcome**. Gửi một lệnh capture mới với key khác có thể thu tiền hai lần.

Cách xử lý:

1. Tạo operation/idempotency key ổn định cho lần capture logic đó.
2. Gửi lại cùng key nếu provider bảo đảm idempotency; hoặc truy vấn trạng thái operation bằng key/reference.
3. Nếu trạng thái chưa rõ, giữ workflow ở PAYMENT_OUTCOME_UNKNOWN.
4. Chỉ chuyển bước khi có kết quả được xác nhận hoặc reconciliation quyết định.

Không tự map timeout thành PAYMENT_FAILED. Cũng không giữ transaction database mở trong lúc chờ HTTP provider; điều đó kéo dài lock và làm cạn connection pool.

## 5. Khi nào retry an toàn?

Một thao tác retry an toàn khi lặp lại không tạo thêm tác động ngoài ý muốn, hoặc hệ thống có cơ chế nhận diện cùng một lần thực thi logic.

| Thao tác | Retry? | Điều kiện |
| --- | --- | --- |
| Đọc dữ liệu | Thường có | Có timeout/budget; đọc có thể thấy snapshot mới |
| Ghi với idempotency key | Có thể | Key và payload semantics được provider bảo đảm |
| INSERT có business unique key | Có thể sau khi kiểm tra trạng thái | Xử lý duplicate như kết quả đã tồn tại |
| Capture/charge payment | Chỉ có kiểm soát | Cùng key và provider hỗ trợ idempotency/query |
| Gửi email | Có thể | Chấp nhận delivery at-least-once hoặc dedupe |
| Tạo Enrollment không có dedupe | Không tự động | Có nguy cơ tạo bản ghi/side effect trùng |
| Gửi lệnh có outcome unknown | Không gửi lệnh mới mù quáng | Query operation trước hoặc retry cùng key |

**Idempotent** nghĩa là thực hiện cùng một yêu cầu logic nhiều lần có hiệu ứng tương đương một lần. Nó không có nghĩa response phải giống hệt trong mọi thời điểm.

Idempotency key cần:
- Được tạo một lần cho một operation logic và lưu bền vững.
- Có scope rõ (merchant/account/operation).
- Gắn với payload fingerprint; dùng lại key với payload khác phải bị từ chối.
- Có thời hạn lưu dài hơn cửa sổ retry/recovery.
- Được xử lý nguyên tử cùng kết quả operation.

Một UUID ngẫu nhiên mới cho mỗi lần retry không chống duplicate; phải giữ nguyên key qua mọi attempt của cùng operation.

## 6. Retry có giới hạn: backoff, jitter và deadline

Retry vô hạn làm tăng tải đúng lúc dependency đang quá tải. Một policy thường có:

- **Attempt limit:** giới hạn số lần thử.
- **Overall deadline:** không vượt thời gian caller/workflow cho phép.
- **Exponential backoff:** tăng khoảng chờ theo lần thử.
- **Jitter:** thêm ngẫu nhiên để nhiều client không retry đồng loạt.
- **Retry-After:** tôn trọng thời gian provider yêu cầu nếu còn trong deadline.
- **Retry budget:** giới hạn phần tải do retry tạo ra.

Ví dụ full-jitter:

\[
delay_n = random(0,\ \min(cap,\ base \times 2^n))
\]

Với base = 200 ms, cap = 5 s, mỗi attempt chọn ngẫu nhiên trong khoảng 0 đến mức trần của attempt đó.

Pseudocode:

~~~java
for (int attempt = 0; attempt < maxAttempts; attempt++) {
    try {
        return operation.execute();
    } catch (DependencyFailure failure) {
        if (failure.kind() != FailureKind.TRANSIENT) throw failure;
        if (attempt == maxAttempts - 1) throw failure;

        Duration delay = fullJitter(attempt, baseDelay, maxDelay);
        if (deadline.wouldExpireBefore(delay)) throw failure;
        sleeper.sleep(delay);
    }
}
~~~

Pseudocode này chỉ đúng nếu operation.execute() an toàn khi retry. Với transaction thất bại do deadlock, tạo transaction mới ở mỗi attempt; không dùng lại connection/transaction đã rollback hoặc bị đánh dấu aborted.

Không retry PERMANENT hoặc OUTCOME_UNKNOWN theo cùng policy. Unknown outcome cần reconciliation/idempotency; permanent failure cần sửa nguyên nhân.

## 7. Tránh retry chồng tầng và đặt timeout có ngân sách

Giả sử HTTP client retry 3 lần, repository retry 3 lần và use case retry 3 lần. Một request có thể tạo đến 3 × 3 × 3 = 27 lần gọi dependency.

Quy tắc thực hành:

- Chọn **một tầng sở hữu retry cho một dependency operation**.
- Tầng thấp có thể retry lỗi giao thức rất cụ thể nếu bảo đảm idempotent; tầng trên quản lý deadline và workflow.
- Không retry lại toàn bộ workflow nếu bước trước đã commit, trừ khi mỗi bước idempotent và workflow state cho phép.
- Timeout mỗi attempt phải nhỏ hơn thời gian còn lại của overall deadline.
- Circuit breaker giúp ngừng gọi dependency đang lỗi; nó **không thay retry policy**.
- Bulkhead giới hạn concurrency để một dependency không làm cạn tài nguyên toàn ứng dụng.

Deadline 8 giây không thể dành 5 giây cho mỗi attempt rồi retry nhiều lần. Phải phân bổ tổng thời gian cho các lần gọi, backoff và phần xử lý còn lại.

## 8. Partial failure: transaction cục bộ không bao phủ nhiều hệ thống

Một transaction PostgreSQL có thể atomically ghi Enrollment và outbox trong cùng database. Nó không thể tự rollback khoản tiền đã capture ở payment provider hoặc thu hồi email đã gửi.

Ví dụ luồng đăng ký thu phí:

~~~mermaid
flowchart TD
    START["Start registration"] --> RESERVE["Reserve seat + persist workflow"]
    RESERVE --> PAY["Authorize payment"]
    PAY --> CONFIRM["Confirm Enrollment + outbox"]
    CONFIRM --> NOTIFY["Send confirmation"]
    NOTIFY --> DONE["Completed"]
    PAY -->|declined| RELEASE["Release reservation"]
    CONFIRM -->|permanent failure| COMP["Void authorization / compensate"]
    NOTIFY -->|temporary failure| RETRY["Retry notification from outbox"]
    RETRY --> NOTIFY
    RELEASE --> FAILED["Rejected / failed"]
    COMP --> FAILED
~~~

Cần phân biệt:
- **Local ACID transaction:** bảo vệ nhiều thay đổi trong cùng resource manager/database.
- **Saga/workflow:** phối hợp local transactions và external actions qua nhiều bước.
- **Compensation:** hành động nghiệp vụ đối ứng, ví dụ void authorization hoặc refund. Nó không phải rollback vật lý của hành động đã xảy ra.

Nếu email thất bại sau khi Enrollment đã commit, thông thường không hủy Enrollment; outbox worker tiếp tục gửi. Nếu payment authorization thành công nhưng confirm Enrollment thất bại vĩnh viễn, cần void authorization hoặc đưa workflow vào trạng thái cần xử lý thủ công.

## 9. Lưu trạng thái workflow để tiếp tục sau crash

Không giữ trạng thái saga chỉ trong biến local hoặc memory. Process có thể dừng sau bất kỳ bước nào.

Một workflow record tối thiểu:

~~~sql
CREATE TABLE enrollment_workflows (
    workflow_id UUID PRIMARY KEY,
    student_id UUID NOT NULL,
    offering_id UUID NOT NULL,
    status TEXT NOT NULL,
    payment_operation_key TEXT NOT NULL UNIQUE,
    enrollment_id UUID,
    last_error_code TEXT,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Ví dụ trạng thái:

~~~text
STARTED
  -> SEAT_RESERVED
  -> PAYMENT_AUTHORIZED
  -> ENROLLMENT_CONFIRMED
  -> COMPLETED

PAYMENT_DECLINED
  -> RESERVATION_RELEASED
  -> REJECTED

PAYMENT_OUTCOME_UNKNOWN
  -> RECONCILING
  -> PAYMENT_AUTHORIZED | PAYMENT_DECLINED

CONFIRMATION_FAILED
  -> COMPENSATION_PENDING
  -> COMPENSATED | MANUAL_REVIEW
~~~

Mỗi chuyển trạng thái phải có điều kiện hợp lệ và được persist. Worker tìm workflow ở trạng thái retry/reconcile để tiếp tục. Workflow bị kẹt quá lâu cần alert và quy trình manual review; không để nó im lặng mãi.

## 10. Idempotency, outbox và inbox

**Outbox:** khi Enrollment được confirm, cùng một database transaction ghi:
1. Trạng thái Enrollment đã xác nhận.
2. Một outbox event EnrollmentConfirmed.

Worker đọc outbox và gửi event/email. Nếu worker gửi thành công nhưng crash trước khi đánh dấu event đã gửi, lần sau nó có thể gửi lại. Vì vậy consumer cần dedupe bằng event ID/inbox record hoặc downstream idempotency key.

~~~mermaid
flowchart LR
    UC["Confirm Enrollment"] --> TX["One DB transaction"]
    TX --> E[("Enrollment row")]
    TX --> O[("Outbox row")]
    O --> W["Outbox worker"]
    W --> S["Email / message provider"]
    S --> D["Mark delivered"]
~~~

Outbox thường cung cấp **at-least-once delivery**, không bảo đảm exactly-once end-to-end. Dedupe/idempotency giúp đạt hiệu ứng nghiệp vụ tương đương một lần trong phạm vi được thiết kế.

Một inbox table có thể lưu consumer_name + event_id với unique key. Consumer ghi inbox và thay đổi local state trong cùng transaction; event trùng không áp dụng lại side effect local.

Không ghi outbox sau commit bằng lệnh độc lập: process có thể crash giữa commit Enrollment và insert event, làm mất thông báo.

## 11. Compensation phải phản ánh nghiệp vụ, không giả làm rollback

Ví dụ payment:
- Nếu chỉ **authorize** thẻ, compensation có thể là void authorization.
- Nếu đã **capture** tiền, compensation thường là refund, có thể mất thời gian và cũng có thể thất bại.
- Nếu email đã gửi, không thể thu hồi email; có thể gửi thông báo đính chính.
- Nếu đã cấp quyền truy cập khóa học, compensation có thể thu hồi quyền, nhưng cần xem xét người học đã sử dụng dịch vụ hay chưa.

Compensation cần có operation key riêng, idempotent và retry được; ghi nhận kết quả/thời điểm; có trạng thái COMPENSATION_PENDING hoặc MANUAL_REVIEW; giữ lịch sử bước đã xảy ra; và có policy khi compensation thất bại.

**Saga không cung cấp atomic rollback toàn hệ thống.** Nó đưa hệ thống về trạng thái nghiệp vụ được chấp nhận thông qua hành động đối ứng và eventual consistency.

## 12. Error contract qua Clean Architecture boundaries

Application nên hiểu outcome có ý nghĩa, không hiểu exception của vendor:

~~~java
public sealed interface PaymentOutcome {
    record Authorized(String authorizationId) implements PaymentOutcome {}
    record Declined(String reasonCode) implements PaymentOutcome {}
}

public interface PaymentGateway {
    PaymentOutcome authorize(
        UUID workflowId,
        Money amount,
        String idempotencyKey
    );
}
~~~

Adapter triển khai PaymentGateway:
- Chuyển timeout/connection reset thành TRANSIENT nếu biết request chưa tạo side effect hoặc provider hỗ trợ retry cùng key.
- Chuyển response decline thành PaymentOutcome.Declined.
- Chuyển timeout không xác định trạng thái thành OUTCOME_UNKNOWN.
- Không làm lộ SDK exception hoặc response class vào application/domain.

Một số lỗi kỹ thuật có thể dùng exception; kết quả nghiệp vụ thường rõ hơn khi dùng result type. Chọn convention nhất quán, có error code/metadata cần thiết nhưng không chứa secret hoặc PII.

## 13. Kiểm thử retry và partial failure

### Unit test: chỉ retry lỗi transient

Dùng fake sleeper/random để test deterministic; không dùng Thread.sleep trong unit test.

~~~java
@Test
void retriesTransientFailureThenSucceeds() {
    AtomicInteger calls = new AtomicInteger();

    String result = retryPolicy.execute(() -> {
        if (calls.incrementAndGet() < 3) {
            throw transientFailure();
        }
        return "ok";
    });

    assertEquals("ok", result);
    assertEquals(3, calls.get());
}

@Test
void doesNotRetryPermanentFailure() {
    AtomicInteger calls = new AtomicInteger();

    assertThrows(PermanentFailure.class, () ->
        retryPolicy.execute(() -> {
            calls.incrementAndGet();
            throw permanentFailure();
        })
    );

    assertEquals(1, calls.get());
}
~~~

Test thêm: max attempts, deadline hết hạn, Retry-After, jitter trong bounds và không retry OUTCOME_UNKNOWN mù quáng.

### Workflow test: crash sau payment authorization

Thiết lập fake provider có idempotency store:

1. Reserve seat thành công.
2. Payment authorize thành công.
3. Giả lập process crash trước confirm Enrollment.
4. Tạo lại worker từ persisted workflow state.
5. Worker tra payment operation key, xác nhận authorization đã tồn tại.
6. Confirm Enrollment đúng một lần.

Assertions:
- Payment provider chỉ có một authorization logic.
- Chỉ có một Enrollment.
- Seat reservation không bị nhân đôi.
- Workflow cuối cùng là COMPLETED.

### Outbox test: gửi xong nhưng crash trước mark delivered

1. Worker gửi event tới fake provider.
2. Fake báo thành công rồi mô phỏng crash trước update outbox.
3. Worker chạy lại và nhận cùng event ID.
4. Consumer/inbox dedupe; local side effect chỉ áp dụng một lần.

### Compensation test

Payment đã authorize nhưng Enrollment bị từ chối vĩnh viễn:
- Workflow chuyển COMPENSATION_PENDING.
- Void authorization dùng cùng compensation key khi retry.
- Sau khi xác nhận void, workflow chuyển COMPENSATED.
- Nếu void thất bại hết retry budget, workflow chuyển MANUAL_REVIEW và phát alert.

## 14. Anti-pattern và checklist

| Anti-pattern | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Retry mọi exception | Lặp lỗi vĩnh viễn, tăng tải | Phân loại theo error taxonomy |
| Retry POST với key mới mỗi lần | Tạo side effect trùng | Giữ idempotency key ổn định |
| Timeout được coi là thất bại chắc chắn | Thu tiền/ghi dữ liệu hai lần | Unknown outcome + reconciliation |
| Retry vô hạn | Queue/tải tăng không giới hạn | Attempts, deadline, budget |
| Mỗi layer đều retry | Khuếch đại số lần gọi | Một tầng sở hữu retry |
| Giữ DB transaction khi gọi provider | Lock lâu, cạn connection | Local transactions ngắn + saga |
| Gửi email trước commit | Email báo thành công giả | Outbox trong cùng transaction |
| Commit state rồi insert outbox riêng | Mất event khi crash | State + outbox trong một transaction |
| Gọi compensation là rollback | Che eventual failure | Lưu trạng thái và kết quả bù trừ |
| Saga state chỉ nằm trong memory | Crash không thể tiếp tục | Persist workflow checkpoints |
| Bỏ qua compensation failure | Tiền/seat chưa được xử lý | Retry, alert, manual review |

Trước khi triển khai, hãy xác nhận:
- Lỗi là business rejection, permanent, transient hay outcome unknown?
- Side effect có thể đã xảy ra trước timeout không?
- Operation có idempotent hoặc có stable key không?
- Retry owner, attempt limit, deadline và jitter là gì?
- Có nhân retry qua HTTP client, repository và use case không?
- Các bước nào nằm trong cùng local transaction?
- Workflow state/checkpoint có được persist không?
- Outbox/inbox có bảo vệ duplicate delivery không?
- Compensation có ý nghĩa nghiệp vụ và có thể thất bại không?
- Có alert và manual recovery cho workflow bị kẹt không?
- Tests có mô phỏng crash, timeout, duplicate delivery và compensation failure không?

## 15. Tổng kết

**Retry giải quyết lỗi tạm thời; workflow recovery giải quyết việc một phần nghiệp vụ đã hoàn thành.** Không thể dùng retry đơn thuần để sửa mọi partial failure.

Trong Clean Architecture:
- Domain/application phân biệt business outcomes với lỗi kỹ thuật có ý nghĩa.
- Outbound adapter chuyển vendor/driver exceptions thành error contract ổn định.
- Retry chỉ áp dụng cho lỗi transient, có deadline và thao tác an toàn.
- Idempotency bảo vệ side effect khi gửi lại; unknown outcome cần tra cứu/reconcile.
- Saga lưu checkpoint và dùng compensation cho các bước đã commit riêng.
- Outbox/inbox bảo vệ delivery khi database và message provider không cùng transaction.
- Unit, workflow, integration và fault-injection tests chứng minh khả năng phục hồi.

Một hệ thống bền vững không giả định mọi bước luôn thành công. Nó **biết đã hoàn thành đến đâu, có thể thử lại điều gì, cần bù trừ điều gì và khi nào phải yêu cầu con người can thiệp**.
