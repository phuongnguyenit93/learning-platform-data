# Phối hợp chính sách thử lại với tính idempotent và chi phí nghiệp vụ

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt lỗi có thể thử lại với kết quả giao dịch chưa xác định.
- Thiết kế idempotency key và bản ghi thao tác bền vững để tránh side effect trùng.
- Đặt giới hạn số lần, thời gian và chi phí cho retry.
- Phân chia trách nhiệm giữa use case, gateway adapter và message consumer.
- Kiểm thử timeout, request lặp, retry exhaustion và đối soát.

## 1. Retry không đồng nghĩa với thực hiện lại một cách an toàn

Khi gọi dịch vụ ngoài, timeout không chứng minh thao tác thất bại. Ví dụ API thanh toán có thể đã trừ tiền nhưng response bị mất trên đường về. Gửi lại một lệnh thanh toán mới có thể tạo lần thu tiền thứ hai.

Phân biệt ba tình huống:

| Tình huống | Điều ta biết | Hành động phù hợp |
| --- | --- | --- |
| **Chắc chắn chưa thực thi** | Kết nối thất bại trước khi request được gửi hoặc provider xác nhận chưa nhận | Có thể retry theo ngân sách |
| **Kết quả đã biết** | Provider trả thành công hoặc từ chối nghiệp vụ | Lưu và trả lại kết quả; không retry |
| **Kết quả chưa xác định** | Timeout/mất kết nối sau khi request có thể đã tới provider | Tra cứu theo idempotency key hoặc đối soát; không tạo lệnh mới |

**Retry chỉ an toàn khi thao tác có tính idempotent hoặc có cơ chế chống trùng tương đương.** Một HTTP POST không tự trở nên idempotent chỉ vì client gửi lại cùng JSON.

## 2. Idempotency key gắn với một ý định nghiệp vụ

Idempotency key nhận diện **một thao tác logic**, không phải một lần gọi mạng. Ví dụ một yêu cầu thanh toán đơn hàng có key ổn định xuyên suốt mọi lần thử:

~~~text
orderId = ORD-1042
operation = CAPTURE_PAYMENT
idempotencyKey = pay:ORD-1042:capture:v1

attempt 1 -> timeout
attempt 2 -> cùng key
attempt 3 -> cùng key
~~~

Nếu mỗi lần retry sinh UUID mới, provider có thể xem đó là các lệnh thanh toán khác nhau. Key phải được tạo một lần, lưu bền vững và tái sử dụng cho mọi lần thử của cùng ý định.

Một bản ghi thao tác có thể chứa:

| Trường | Vai trò |
| --- | --- |
| operation_id | ID nội bộ của thao tác |
| idempotency_key | Khóa duy nhất trong phạm vi provider/merchant |
| request_fingerprint | Hash của các tham số có ý nghĩa; phát hiện key bị dùng lại với payload khác |
| status | PENDING, IN_PROGRESS, UNKNOWN, SUCCEEDED hoặc DECLINED |
| provider_reference | Mã giao dịch do provider trả về |
| result | Kết quả đã chuẩn hóa để trả lại cho caller |
| created_at / updated_at | Theo dõi thời gian, retry window và đối soát |

Ràng buộc unique trên phạm vi key là cần thiết. Cùng key nhưng payload khác phải bị từ chối; nếu không, một caller có thể vô tình hoặc cố ý dùng key cũ để thay đổi số tiền/người nhận.

**Thời hạn lưu key:** giữ bản ghi ít nhất bằng thời gian client có thể retry hoặc gửi lại lệnh, cộng khoảng thời gian đối soát cần thiết. Nếu provider chỉ giữ idempotency key trong một khoảng thời gian, không retry mù sau khi khoảng đó hết hạn; hãy tra cứu giao dịch hoặc chuyển sang xử lý thủ công theo chính sách.

## 3. Mô hình trạng thái thao tác

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> DECLINED
    IN_PROGRESS --> UNKNOWN: timeout / mất response
    UNKNOWN --> SUCCEEDED: tra cứu thấy đã thu tiền
    UNKNOWN --> DECLINED: provider xác nhận từ chối
    UNKNOWN --> IN_PROGRESS: xác nhận chưa thực thi, retry cùng key
    IN_PROGRESS --> PENDING: lỗi chắc chắn chưa gửi, có thể lên lịch retry
~~~

Trạng thái UNKNOWN rất quan trọng: nó nói rằng hệ thống **chưa đủ bằng chứng** để kết luận thành công hay thất bại. Không chuyển UNKNOWN thành DECLINED chỉ vì hết thời gian chờ của HTTP request.

Khi nhận lại cùng lệnh:

1. Tìm thao tác theo idempotency key trong phạm vi merchant/operation.
2. So sánh request fingerprint; nếu khác, trả lỗi KEY_REUSED_WITH_DIFFERENT_REQUEST.
3. Nếu SUCCEEDED hoặc DECLINED, trả kết quả đã lưu.
4. Nếu IN_PROGRESS, trả trạng thái đang xử lý hoặc chờ kết quả hiện tại; không tạo thao tác thứ hai.
5. Nếu UNKNOWN, tra cứu provider trước khi quyết định retry hoặc đối soát.

Việc tạo bản ghi và nhận quyền xử lý cần có unique constraint/transaction hoặc cơ chế claim có lease để hai request đồng thời không cùng khởi tạo hai thao tác.

## 4. Hợp đồng application và gateway

Use case sở hữu ý nghĩa thanh toán; gateway adapter biết API, SDK và mã lỗi của provider.

~~~java
// application/PaymentGateway.java
package example.application;

public interface PaymentGateway {
    GatewayResult charge(
        String idempotencyKey, long amountMinor, String currency
    );
    GatewayLookup lookup(String idempotencyKey);
}
~~~

~~~java
// application/GatewayResult.java
package example.application;

public sealed interface GatewayResult
    permits GatewayResult.Authorized, GatewayResult.Declined {
    record Authorized(String providerReference) implements GatewayResult {}
    record Declined(String reasonCode) implements GatewayResult {}
}
~~~

~~~java
// application/PaymentOperationStore.java
package example.application;

public interface PaymentOperationStore {
    PaymentOperation beginOrLoad(
        String idempotencyKey, String requestFingerprint
    );
    void markSucceeded(String key, String providerReference);
    void markDeclined(String key, String reasonCode);
    void markUnknown(String key);
}
~~~

Các kiểu PaymentOperation và GatewayLookup là DTO thuần của application (được lược bỏ phần khai báo). Không để application nhận ProviderHttpException, SDK response, HttpStatus hay JDBC exception.

Use case cần lưu kết quả trước khi trả thành công. Với thao tác quan trọng, bản ghi operation và thay đổi trạng thái đơn hàng phải được ghi cùng transaction nội bộ. Cuộc gọi provider là side effect bên ngoài, không thể tự động nằm trong transaction database.

### Luồng điều phối rút gọn

~~~java
public PaymentOutcome execute(PayOrder command) {
    String fingerprint = fingerprintOf(
        command.orderId(), command.amountMinor(), command.currency()
    );
    PaymentOperation op = operations.beginOrLoad(
        command.idempotencyKey(), fingerprint
    );

    if (!op.requestFingerprint().equals(fingerprint)) {
        return PaymentOutcome.KEY_REUSED_WITH_DIFFERENT_REQUEST;
    }
    if (op.isTerminal()) {
        return op.savedOutcome();
    }
    if (op.isInProgressElsewhere()) {
        return PaymentOutcome.PENDING;
    }

    if (op.isUnknown()) {
        GatewayLookup lookup = gateway.lookup(op.idempotencyKey());
        if (lookup.isCompleted()) {
            return recordAndReturn(lookup.result());
        }
        if (!lookup.confirmsNotExecuted()) {
            return PaymentOutcome.PENDING_RECONCILIATION;
        }
    }

    try {
        GatewayResult result = gateway.charge(
            op.idempotencyKey(),
            command.amountMinor(),
            command.currency()
        );
        return recordAndReturn(result);
    } catch (OutcomeUnknown ex) {
        operations.markUnknown(op.idempotencyKey());
        return PaymentOutcome.PENDING_RECONCILIATION;
    }
}
~~~

Đây là pseudocode tập trung vào thứ tự quyết định. Một triển khai thực tế cần claim/lease thao tác nguyên tử, lưu fingerprint do server tính, xử lý lỗi khi ghi kết quả, và bảo đảm quyền sở hữu thao tác trước khi gọi gateway. Không để client tự quyết định fingerprint hoặc dùng lại key của người khác.

## 5. Chính sách retry: phân loại, giới hạn và backoff

Không retry mọi exception. Ví dụ:

| Lỗi/kết quả | Retry? | Lý do |
| --- | --- | --- |
| Validation sai, currency không hỗ trợ | Không | Gửi lại không sửa được input |
| Thẻ bị từ chối / insufficient funds | Không | Kết quả nghiệp vụ đã rõ |
| 401/403 do credential | Không tự retry | Cần sửa quyền/cấu hình |
| 429 | Có điều kiện | Tuân thủ Retry-After, quota và deadline |
| 502/503/504 hoặc lỗi mạng tạm thời | Có điều kiện | Chỉ khi lệnh an toàn để gửi lại |
| Timeout sau khi gửi request | Chưa kết luận | Tra cứu key; retry cùng key chỉ khi provider bảo đảm idempotency |
| Circuit breaker đang mở | Không gọi ngay | Chờ phục hồi hoặc trả trạng thái tạm thời |

Backoff lũy thừa có jitter giúp tránh nhiều client retry cùng thời điểm:

~~~text
baseDelay = 200 ms
delay(attempt) = random(0, min(maxDelay, baseDelay * 2^(attempt-1)))

maxAttempts = 3
overallDeadline = 4 seconds
~~~

Các con số chỉ là ví dụ. Cần chọn theo latency SLA, giới hạn provider và chi phí nghiệp vụ. Nếu provider trả Retry-After, adapter phải tôn trọng giá trị đó nhưng vẫn không vượt deadline/ngân sách của lệnh.

### Retry decorator ở adapter

~~~java
public GatewayResult charge(String key, long amount, String currency) {
    for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
        try {
            return provider.charge(key, amount, currency);
        } catch (ProviderFailure failure) {
            if (!failure.isTransient()
                    || !provider.supportsIdempotency()
                    || !policy.withinDeadline(attempt)
                    || attempt == policy.maxAttempts()) {
                throw translator.translate(failure);
            }
            sleeper.sleep(policy.delayWithJitter(attempt, failure.retryAfter()));
            // Mọi attempt dùng lại đúng key và payload ban đầu.
        }
    }
    throw new IllegalStateException("UNREACHABLE");
}
~~~

Đoạn code là adapter pseudocode: ProviderFailure, policy, sleeper và translator là thành phần hạ tầng. Với timeout có kết quả không rõ, không được coi mọi provider là hỗ trợ idempotency; nếu không có bảo đảm đó, phát OutcomeUnknown để use case tra cứu/đối soát thay vì gửi lại lệnh.

**Chỉ nên có một tầng retry sở hữu việc retry cho một lời gọi.** Nếu HTTP client retry 3 lần, SDK retry 3 lần và use case retry 3 lần, một thao tác có thể tạo tới 27 request. Chọn một nơi điều phối, ghi rõ số lần tối đa và quan sát số attempt thực tế.

## 6. Chi phí nghiệp vụ phải nằm trong quyết định retry

Retry có thể tăng:

- Phí mỗi lần gọi provider hoặc phí xử lý giao dịch.
- Chi phí gửi SMS/email, tạo vận đơn, giữ hàng hoặc gọi API tính phí.
- Tải lên database, queue và hệ thống phụ thuộc; retry đồng loạt có thể tạo sự cố dây chuyền.
- Thời gian người dùng chờ và số thao tác hỗ trợ/hoàn tiền khi kết quả không rõ.
- Rủi ro trùng side effect nếu provider không hỗ trợ idempotency đúng cách.

Vì vậy, ngân sách retry không chỉ là một con số kỹ thuật. Hãy quyết định theo **giá trị và hậu quả của thao tác**:

| Thao tác | Chính sách gợi ý |
| --- | --- |
| Đọc tỷ giá/cấu hình | Retry ngắn, có deadline; dữ liệu cũ có thể chấp nhận hay không tùy SLA |
| Thanh toán/thu tiền | Key bền vững, tra cứu kết quả không rõ, retry cùng key trong retention window |
| Gửi email thông báo | Outbox + consumer dedup; chấp nhận at-least-once ở transport |
| Tạo vận đơn | Idempotency key theo order/shipment; tra cứu shipment trước khi tạo lại |
| Giữ hàng có thời hạn | Idempotent reservation ID và expiry; không retry vượt thời gian giữ hàng |

Không retry khi lợi ích phục hồi nhỏ hơn chi phí hoặc khi deadline đã hết. Một thao tác có thể chuyển sang PENDING_RECONCILIATION và được xử lý bất đồng bộ thay vì giữ request HTTP chờ vô hạn.

## 7. Outbox, inbox và giới hạn của “exactly once”

Khi use case vừa cập nhật database vừa cần phát message:

1. Ghi trạng thái nghiệp vụ và outbox record trong cùng transaction database.
2. Worker đọc outbox, gửi message với event ID ổn định.
3. Nếu gửi thành công nhưng worker chết trước khi đánh dấu đã gửi, message có thể được gửi lại.
4. Consumer lưu event ID vào inbox/dedup table với unique constraint và xử lý side effect trong transaction phù hợp.

Transport thường cung cấp **at-least-once**, không tự bảo đảm business effect exactly-once. Idempotent consumer làm cho xử lý lặp không tạo thêm kết quả nghiệp vụ. Nếu side effect cuối cùng là một provider ngoài, dùng idempotency key của provider hoặc quy trình tra cứu/đối soát tương ứng.

## 8. Kiểm thử điều kiện retry và idempotency

### Unit test: cùng key, cùng kết quả đã lưu

~~~java
@Test
void repeatedCommandReturnsSavedPaymentWithoutSecondCharge() {
    var gateway = new FakePaymentGateway();
    var operations = new FakePaymentOperationStore();
    var useCase = new PayOrderUseCase(operations, gateway);
    var command = payOrder("ORD-1042", "pay:ORD-1042:capture:v1");

    var first = useCase.execute(command);
    var repeated = useCase.execute(command);

    assertEquals(first, repeated);
    assertEquals(1, gateway.chargeCalls());
}
~~~

### Unit test: key không được tái sử dụng với payload khác

~~~java
@Test
void sameKeyWithDifferentAmountIsRejected() {
    var gateway = new FakePaymentGateway();
    var useCase = new PayOrderUseCase(
        new FakePaymentOperationStore(), gateway
    );
    useCase.execute(payOrder("ORD-1042", "key-1", 1000));

    var result = useCase.execute(payOrder("ORD-1042", "key-1", 9000));

    assertEquals(
        PaymentOutcome.KEY_REUSED_WITH_DIFFERENT_REQUEST, result
    );
    assertEquals(1, gateway.chargeCalls());
}
~~~

### Test tích hợp cần có

| Ca kiểm thử | Bằng chứng cần có |
| --- | --- |
| Provider timeout sau khi đã xử lý | Tra cứu cùng key trả giao dịch cũ, không thu lần hai |
| Hai request đồng thời cùng key | Chỉ một thao tác được claim/gọi provider |
| Hai payload khác nhau dùng cùng key | Request thứ hai bị từ chối |
| 429/503 | Retry có giới hạn, tôn trọng Retry-After và deadline |
| Declined/validation error | Không retry |
| Hết ngân sách retry | Chuyển trạng thái lỗi/pending rõ ràng, không lặp vô hạn |
| Provider key hết retention | Không retry mù; kích hoạt tra cứu/đối soát |
| Outbox redelivery | Consumer không tạo business effect trùng |

Unit test xác minh quyết định của use case và retry policy. Integration test với provider sandbox hoặc stub có khả năng mô phỏng timeout sau khi xử lý mới chứng minh được hành vi giao tiếp; test mock đơn thuần không chứng minh semantics idempotency của provider thật.

## 9. Checklist thiết kế

- [ ] Mỗi ý định nghiệp vụ có idempotency key ổn định và được lưu bền vững.
- [ ] Key được scope theo merchant/operation; fingerprint ngăn tái sử dụng với payload khác.
- [ ] Trạng thái UNKNOWN được giữ riêng với DECLINED/FAILED.
- [ ] Retry chỉ áp dụng cho lỗi có thể phục hồi và thao tác an toàn để lặp.
- [ ] Có max attempts, deadline, backoff/jitter và xử lý Retry-After.
- [ ] Không có nhiều tầng retry nhân số request ngoài dự kiến.
- [ ] Provider idempotency retention dài hơn retry/replay window hoặc có quy trình tra cứu.
- [ ] Đã tính phí, quota, tải hệ thống và thời gian người dùng chờ.
- [ ] Outbox/inbox hoặc dedup bảo vệ message redelivery.
- [ ] Có log/metric theo operation ID và attempt, không ghi secret hoặc dữ liệu thanh toán nhạy cảm.

## Ghi nhớ

**Retry kiểm soát khả năng phục hồi; idempotency kiểm soát tác động của việc thực hiện lặp; ngân sách nghiệp vụ kiểm soát cái giá phải trả.** Ba yếu tố phải được thiết kế cùng nhau. Dùng key ổn định, lưu trạng thái thao tác, phân biệt kết quả chưa rõ, giới hạn retry và đối soát khi không thể xác định kết quả.

Không có cơ chế retry nào tự biến một side effect bên ngoài thành exactly-once. Hợp đồng provider, lưu trữ idempotency, transaction nội bộ và kiểm thử tình huống timeout sau xử lý mới tạo nên một quy trình đáng tin cậy.
