# Xử lý thanh toán thất bại, yêu cầu trùng lặp và cập nhật cạnh tranh

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế luồng thanh toán an toàn khi client gửi lại request hoặc worker xử lý message nhiều lần.
- Dùng idempotency key để nhận diện request lặp và phát hiện key bị tái sử dụng cho payload khác.
- Dùng optimistic concurrency để chỉ một payment attempt có thể chiếm quyền cập nhật order.
- Phân biệt payment bị từ chối rõ ràng với timeout có kết quả chưa xác định.
- Tách use case, output port, adapter, outbox và cơ chế phục hồi theo Clean Architecture.
- Viết unit test và integration test cho các tình huống lỗi quan trọng.

Case study dùng một cửa hàng trực tuyến. Khách hàng bấm thanh toán, mạng chậm khiến trình duyệt gửi lại request; worker có thể nhận message nhiều lần; trong lúc payment đang xử lý, một tiến trình khác có thể hủy hoặc cập nhật order. Mục tiêu là không thu tiền hai lần, không ghi đè trạng thái mới và không đánh dấu order đã thanh toán khi provider chưa xác nhận.

## 1. Xác định trạng thái và bất biến

Order có các trạng thái chính:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| PENDING_PAYMENT | Order chờ thanh toán | Bắt đầu một payment attempt |
| PAYMENT_PROCESSING | Đã tạo attempt và đang chờ provider | Chờ kết quả hoặc đối soát |
| PAYMENT_FAILED | Provider từ chối rõ ràng | Có thể thử lại bằng attempt mới |
| PAID | Payment đã được xác nhận | Không tạo attempt thu tiền mới |
| CANCELLED | Order đã hủy | Không bắt đầu hoặc hoàn tất payment như order đang hoạt động |

Mỗi payment attempt có ID riêng và trạng thái riêng: CREATED, PROCESSING, UNKNOWN, SUCCEEDED, DECLINED hoặc COMPENSATION_PENDING.

Domain aggregate tự bảo vệ điều kiện bắt đầu thanh toán. Ví dụ method trên Order:

~~~java
public void assertCanStartPayment() {
    if (status != OrderStatus.PENDING_PAYMENT
            && status != OrderStatus.PAYMENT_FAILED) {
        throw new OrderNotPayable(status);
    }
}
~~~

Các bất biến cần giữ:

1. Một order chỉ có tối đa một payment attempt đang hoạt động.
2. Một idempotency key trong cùng tenant và operation chỉ đại diện cho một request fingerprint.
3. Retry cùng key và cùng payload phải trả lại kết quả của attempt cũ.
4. Cùng key nhưng payload khác phải bị từ chối.
5. Order chỉ chuyển sang PAID nếu payment attempt hiện tại của chính order đó được provider xác nhận.
6. Timeout không chứng minh provider chưa thu tiền.
7. Sự kiện hoặc message lặp không được tạo side effect lặp.

Idempotency key của client, payment attempt ID và provider idempotency key có liên quan nhưng khác vai trò:

| Định danh | Phạm vi | Dùng để |
|---|---|---|
| Client idempotency key | Một thao tác API trong tenant | Nhận diện request gửi lại |
| Payment attempt ID | Một lần thử thanh toán của order | Theo dõi vòng đời và đối soát attempt |
| Provider idempotency key | Một lệnh gửi đến payment provider | Ngăn provider capture lặp |
| Order version | Một phiên bản aggregate | Phát hiện cập nhật cạnh tranh |

Không dùng order ID làm idempotency key: một order có thể có nhiều attempt hợp lệ sau khi lần trước bị từ chối rõ ràng.

## 2. Đặt trách nhiệm vào đúng boundary

Luồng được chia thành ba phần:

1. Inbound HTTP adapter xác thực request, lấy tenant từ principal đã xác minh, đọc Idempotency-Key và chuyển thành command.
2. SubmitPaymentUseCase kiểm tra trạng thái order, ghi nhận idempotency, tạo attempt và outbox event trong một transaction.
3. Message consumer gọi input port xử lý attempt. Use case gọi PaymentGatewayPort; outbound adapter giao tiếp với provider và ánh xạ kết quả về kiểu application.

~~~mermaid
sequenceDiagram
    participant Client
    participant HTTP as HTTP Adapter
    participant UC as Submit Payment Use Case
    participant DB as Database + Outbox
    participant Worker as Message Consumer
    participant Pay as Payment Gateway Adapter

    Client->>HTTP: POST + Idempotency-Key
    HTTP->>UC: SubmitPaymentCommand
    UC->>DB: Claim key + CAS order + save attempt + outbox
    DB-->>UC: Commit
    UC-->>HTTP: 202 + attemptId
    HTTP-->>Client: Accepted
    Worker->>DB: Read PaymentRequested
    Worker->>Pay: Capture(attemptId as provider key)
    Pay-->>Worker: Captured / Declined / Unknown
    Worker->>UC: Apply payment outcome
    UC->>DB: CAS order + update attempt + outbox
~~~

Application định nghĩa port theo nhu cầu nghiệp vụ. Adapter có thể dùng Spring, JPA, HTTP client hoặc message broker, nhưng các kiểu framework không đi vào use case.

## 3. Thiết kế command, idempotency và output port

Command mang thông tin đã được inbound adapter xác thực. PaymentMethodRef là token tham chiếu phương thức thanh toán do hệ thống quản lý; không truyền số thẻ thô vào application.

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.domain.TenantId;
import com.acme.shop.payment.domain.PaymentMethodRef;
import com.acme.shop.payment.domain.IdempotencyKey;

public record SubmitPaymentCommand(
    TenantId tenantId,
    OrderId orderId,
    PaymentMethodRef paymentMethod,
    IdempotencyKey idempotencyKey
) {}
~~~

Idempotency record được scope theo tenant và operation. Fingerprint là hash ổn định từ các trường ảnh hưởng đến ý nghĩa request, ví dụ order ID và payment method reference:

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.application.IdempotencyScope;
import com.acme.shop.payment.application.PaymentSubmission;
import com.acme.shop.payment.application.RequestFingerprint;
import com.acme.shop.payment.domain.IdempotencyKey;

public interface IdempotencyPort {
    ClaimResult claim(
        IdempotencyScope scope,
        IdempotencyKey key,
        RequestFingerprint fingerprint
    );

    void storeAccepted(
        IdempotencyScope scope,
        IdempotencyKey key,
        PaymentSubmission response
    );
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.application.PaymentSubmission;

public record ClaimResult(
    Status status,
    PaymentSubmission replay
) {
    public enum Status {
        ACQUIRED,
        REPLAY,
        KEY_REUSED_WITH_DIFFERENT_REQUEST
    }

    public static ClaimResult acquired() {
        return new ClaimResult(Status.ACQUIRED, null);
    }

    public static ClaimResult replay(PaymentSubmission response) {
        return new ClaimResult(Status.REPLAY, response);
    }

    public static ClaimResult keyReused() {
        return new ClaimResult(Status.KEY_REUSED_WITH_DIFFERENT_REQUEST, null);
    }
}
~~~

IdempotencyScope, RequestFingerprint và PaymentSubmission là các kiểu application nội bộ. claim phải là thao tác atomic dựa trên unique key; không triển khai bằng cách SELECT rồi INSERT tách rời vì hai request có thể cùng thấy chưa có record.

Trong adapter database, có thể dùng INSERT ... ON CONFLICT DO NOTHING trên khóa chính (tenant, operation, key), sau đó đọc record hiện hữu và so sánh request_hash. Nếu transaction đầu vẫn đang xử lý, transaction thứ hai sẽ chờ unique constraint được giải quyết; khi transaction đầu commit, request sau nhận response đã lưu. Claim và storeAccepted nằm trong cùng transaction nên record chưa có response không bị commit ở trạng thái dở dang.

Các kiểu dữ liệu dùng trong ví dụ có thể được định nghĩa ngắn gọn như sau. Factory của fingerprint tạo hash SHA-256 từ biểu diễn canonical của các trường có ý nghĩa đối với request; không lưu credential thanh toán:

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.shared.domain.TenantId;

public record IdempotencyScope(String tenantId, String operation) {
    public static IdempotencyScope payment(TenantId tenantId) {
        return new IdempotencyScope(tenantId.value(), "submit-payment");
    }
}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.payment.domain.PaymentMethodRef;

public record RequestFingerprint(String sha256) {
    public static RequestFingerprint forPayment(
        OrderId orderId, PaymentMethodRef method
    ) {
        String canonical = orderId.value() + "\n" + method.value();
        return new RequestFingerprint(FingerprintHasher.sha256(canonical));
    }
}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttemptId;

public record PaymentSubmission(PaymentAttemptId attemptId, Status status) {
    public enum Status { ACCEPTED }

    public static PaymentSubmission accepted(PaymentAttemptId attemptId) {
        return new PaymentSubmission(attemptId, Status.ACCEPTED);
    }
}
~~~

FingerprintHasher là helper thuần dùng SHA-256 từ thư viện chuẩn của Java. TenantId và OrderId là value object của domain. PaymentAttemptId và PaymentMethodRef từ chối giá trị rỗng; IdempotencyKey giới hạn ký tự và độ dài tối đa 120 ký tự.

~~~java
package com.acme.shop.payment.application;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class FingerprintHasher {
    private FingerprintHasher() {}

    static String sha256(String canonicalValue) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonicalValue.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record PaymentAttemptId(String value) {
    public PaymentAttemptId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment attempt ID is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record PaymentMethodRef(String value) {
    public PaymentMethodRef {
        if (value == null || !value.matches("[A-Za-z0-9._:-]{1,200}")) {
            throw new IllegalArgumentException("Payment method reference is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record IdempotencyKey(String value) {
    public IdempotencyKey {
        if (value == null || !value.matches("[A-Za-z0-9._:-]{1,120}")) {
            throw new IllegalArgumentException("Invalid idempotency key");
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record ProviderIdempotencyKey(String value) {
    public static ProviderIdempotencyKey from(PaymentAttemptId id) {
        return new ProviderIdempotencyKey("payment-attempt-" + id.value());
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;

public record PaymentAttempt(
    PaymentAttemptId id,
    OrderId orderId,
    Money amount,
    PaymentMethodRef paymentMethod
) {
    public static PaymentAttempt create(
        PaymentAttemptId id,
        OrderId orderId,
        Money amount,
        PaymentMethodRef paymentMethod
    ) {
        return new PaymentAttempt(id, orderId, amount, paymentMethod);
    }
}
~~~

Các output port còn lại:

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.domain.TenantId;
import java.util.Optional;

public interface OrderPaymentPort {
    Optional<Order> findForPayment(OrderId orderId, TenantId tenantId);

    boolean startPayment(
        OrderId orderId,
        TenantId tenantId,
        long expectedVersion,
        PaymentAttemptId attemptId
    );

    PaymentCompletionResult markPaidIfCurrentAttempt(
        OrderId orderId,
        PaymentAttemptId attemptId
    );

    boolean markFailedIfCurrentAttempt(
        OrderId orderId,
        PaymentAttemptId attemptId
    );
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

public enum PaymentCompletionResult {
    UPDATED,
    ALREADY_APPLIED_BY_SAME_ATTEMPT,
    ORDER_CHANGED
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;

public interface PaymentAttemptPort {
    void save(PaymentAttempt attempt);
    PaymentAttempt get(PaymentAttemptId attemptId);
    boolean tryAcquireProcessing(PaymentAttemptId attemptId);
    boolean isFinal(PaymentAttemptId attemptId);
    void markSucceeded(PaymentAttemptId attemptId, String providerReference);
    void markDeclined(PaymentAttemptId attemptId, String reasonCode);
    void markUnknown(PaymentAttemptId attemptId);
    void markCompensationPending(
        PaymentAttemptId attemptId, String providerReference
    );
}
~~~

tryAcquireProcessing dùng một lease có thời hạn để chỉ một worker xử lý attempt tại một thời điểm. Nếu worker dừng bất ngờ, lease hết hạn để worker khác tiếp tục. isFinal chỉ trả true cho SUCCEEDED hoặc DECLINED. tryAcquireProcessing chỉ cấp lease cho CREATED, UNKNOWN hoặc PROCESSING đã hết lease; nó phải từ chối COMPENSATION_PENDING để attempt đã capture nhưng cần refund không bị gửi capture lại. Compensation có consumer và provider idempotency key riêng, ví dụ refund:<paymentAttemptId>; không tái sử dụng key capture cho lệnh refund.

Các output port trên cần import PaymentAttempt và PaymentAttemptId từ payment domain. PaymentGatewayPort cũng nhận kiểu domain cùng key idempotency do application tạo:

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.ProviderIdempotencyKey;

public interface PaymentGatewayPort {
    GatewayResult capture(
        PaymentAttempt attempt,
        ProviderIdempotencyKey providerKey
    );
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

public record GatewayResult(
    Outcome outcome,
    String providerReference,
    String reasonCode
) {
    public enum Outcome { CAPTURED, DECLINED, UNKNOWN }

    public static GatewayResult captured(String reference) {
        return new GatewayResult(Outcome.CAPTURED, reference, null);
    }

    public static GatewayResult declined(String reason) {
        return new GatewayResult(Outcome.DECLINED, null, reason);
    }

    public static GatewayResult unknown() {
        return new GatewayResult(Outcome.UNKNOWN, null, null);
    }
}
~~~

~~~java
package com.acme.shop.shared.application.port.out;

import java.util.function.Supplier;

public interface TransactionBoundary {
    <T> T required(Supplier<T> work);
}
~~~

TransactionBoundary cho phép application yêu cầu một transaction mà không phụ thuộc annotation hay API transaction của framework. OutboxPort lưu event cùng transaction với dữ liệu nghiệp vụ:

~~~java
package com.acme.shop.shared.application.port.out;

public interface OutboxPort {
    void append(IntegrationEvent event);
}
~~~

~~~java
package com.acme.shop.shared.application.port.out;

public interface IntegrationEvent {}
~~~

IntegrationEvent là marker type nội bộ cho các message được lưu trong outbox. PaymentRequested, ReconcilePaymentRequested và RefundOrReconcileRequested là các event type cụ thể; adapter outbox serialize chúng thành message broker payload.

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.shared.application.port.out.IntegrationEvent;

public record PaymentRequested(
    PaymentAttemptId attemptId,
    OrderId orderId,
    Money amount
) implements IntegrationEvent {
    public static PaymentRequested from(PaymentAttempt attempt) {
        return new PaymentRequested(
            attempt.id(), attempt.orderId(), attempt.amount()
        );
    }
}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.IntegrationEvent;

public record ReconcilePaymentRequested(
    PaymentAttemptId attemptId
) implements IntegrationEvent {}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.IntegrationEvent;

public record RefundOrReconcileRequested(
    PaymentAttemptId attemptId,
    String providerReference
) implements IntegrationEvent {}
~~~

~~~java
package com.acme.shop.payment.application.port.in;

import com.acme.shop.payment.application.SubmitPaymentCommand;
import com.acme.shop.payment.application.PaymentSubmission;

public interface SubmitPaymentUseCase {
    PaymentSubmission execute(SubmitPaymentCommand command);
}
~~~

~~~java
package com.acme.shop.payment.application.port.in;

import com.acme.shop.payment.domain.PaymentAttemptId;

public interface ProcessPaymentAttemptUseCase {
    void execute(PaymentAttemptId attemptId);
}
~~~

~~~java
package com.acme.shop.payment.application.port.in;

import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.payment.application.port.out.GatewayResult;

public interface RecordPaymentOutcomeUseCase {
    void execute(PaymentAttemptId attemptId, GatewayResult result);
}
~~~

## 4. Nhận request một cách idempotent

Use case thực hiện các thao tác sau trong cùng transaction:

1. Tạo scope và fingerprint từ command.
2. Claim idempotency key.
3. Nếu đã có request cùng fingerprint, trả lại response đã lưu.
4. Nếu key đã dùng cho fingerprint khác, báo conflict.
5. Đọc order trong tenant tương ứng và kiểm tra domain cho phép thanh toán.
6. Tạo payment attempt.
7. Dùng order version để chiếm trạng thái PAYMENT_PROCESSING bằng compare-and-set.
8. Lưu attempt, outbox event và response idempotent.

~~~java
package com.acme.shop.payment.application.service;

import com.acme.shop.order.domain.Order;
import com.acme.shop.payment.application.*;
import com.acme.shop.payment.application.port.in.SubmitPaymentUseCase;
import com.acme.shop.payment.application.port.out.*;
import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.OutboxPort;
import com.acme.shop.shared.application.port.out.TransactionBoundary;
import java.util.UUID;

public final class SubmitPaymentService implements SubmitPaymentUseCase {
    private final OrderPaymentPort orders;
    private final PaymentAttemptPort attempts;
    private final IdempotencyPort idempotency;
    private final OutboxPort outbox;
    private final TransactionBoundary transactions;

    public SubmitPaymentService(
        OrderPaymentPort orders,
        PaymentAttemptPort attempts,
        IdempotencyPort idempotency,
        OutboxPort outbox,
        TransactionBoundary transactions
    ) {
        this.orders = orders;
        this.attempts = attempts;
        this.idempotency = idempotency;
        this.outbox = outbox;
        this.transactions = transactions;
    }

    @Override
    public PaymentSubmission execute(SubmitPaymentCommand command) {
        return transactions.required(() -> {
            var scope = IdempotencyScope.payment(command.tenantId());
            var fingerprint = RequestFingerprint.forPayment(
                command.orderId(), command.paymentMethod()
            );

            ClaimResult claim = idempotency.claim(
                scope, command.idempotencyKey(), fingerprint
            );

            if (claim.status() == ClaimResult.Status.REPLAY) {
                return claim.replay();
            }
            if (claim.status()
                    == ClaimResult.Status.KEY_REUSED_WITH_DIFFERENT_REQUEST) {
                throw new IdempotencyKeyReuse();
            }

            Order order = orders.findForPayment(
                command.orderId(), command.tenantId()
            ).orElseThrow(OrderNotFound::new);

            order.assertCanStartPayment();

            long expectedVersion = order.version();
            PaymentAttempt attempt = PaymentAttempt.create(
                new PaymentAttemptId(UUID.randomUUID().toString()),
                order.id(), order.total(), command.paymentMethod()
            );

            if (!orders.startPayment(
                    order.id(), command.tenantId(), expectedVersion, attempt.id())) {
                throw new ConcurrentOrderUpdate();
            }

            attempts.save(attempt);
            outbox.append(PaymentRequested.from(attempt));

            PaymentSubmission accepted =
                PaymentSubmission.accepted(attempt.id());

            idempotency.storeAccepted(
                scope, command.idempotencyKey(), accepted
            );

            return accepted;
        });
    }
}
~~~

Điểm quan trọng là startPayment, lưu attempt, ghi outbox và lưu response idempotent cùng commit. Nếu compare-and-set thất bại, transaction rollback cả claim mới và outbox; client nhận conflict và có thể đọc trạng thái order trước khi quyết định gửi request mới.

OrderNotFound, OrderNotPayable, IdempotencyKeyReuse và ConcurrentOrderUpdate là các lỗi có kiểu thuộc domain/application. Inbound adapter ánh xạ chúng thành response HTTP phù hợp; use case không ném HttpStatusException hoặc phụ thuộc Spring MVC.

Nếu cùng key và cùng payload được gửi hai lần, request thứ hai nhận lại cùng attemptId; nó không tạo attempt hay outbox event mới. Nếu cùng key nhưng order hoặc payment method khác, application từ chối vì client đang tái sử dụng key sai mục đích.

HTTP adapter thường trả 202 Accepted cùng attempt ID vì provider xử lý bất đồng bộ. Client đọc trạng thái payment bằng endpoint trạng thái order/attempt. Key bị dùng với payload khác hoặc một order không thể bắt đầu attempt mới có thể được ánh xạ thành HTTP 409; request thiếu hoặc sai định dạng có thể thành HTTP 400.

## 5. Chống cập nhật cạnh tranh bằng optimistic concurrency

Adapter persistence triển khai startPayment bằng một câu lệnh cập nhật có điều kiện. Ví dụ SQL:

~~~sql
UPDATE orders
SET status = 'PAYMENT_PROCESSING',
    active_payment_attempt_id = :attemptId,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version = :expectedVersion
  AND status IN ('PENDING_PAYMENT', 'PAYMENT_FAILED');
~~~

Nếu số dòng cập nhật bằng 0, order đã đổi version, không còn ở trạng thái cho phép thanh toán hoặc không thuộc tenant. Chỉ một request với version cũ có thể thắng. Hai request khác idempotency key nhưng cùng order không thể cùng tạo payment attempt đang hoạt động.

Khi payment kết thúc, adapter cũng dùng compare-and-set:

~~~sql
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = :orderId
  AND status = 'PAYMENT_PROCESSING'
  AND active_payment_attempt_id = :attemptId;
~~~

Nếu update thành công, adapter trả UPDATED. Nếu không có dòng nào được cập nhật, adapter đọc lại trạng thái và active_payment_attempt_id: nếu order đã PAID bởi cùng attempt thì trả ALREADY_APPLIED_BY_SAME_ATTEMPT; nếu order đã hủy hoặc attempt khác đang hoạt động thì trả ORDER_CHANGED. Lần đọc phân loại phải thấy commit mới nhất, chẳng hạn dùng READ COMMITTED hoặc một read transaction mới. Giữ active_payment_attempt_id sau khi PAID để nhận diện message thành công bị giao lặp. Phân biệt hai trường hợp này rất quan trọng: message capture lặp không được tạo refund nhầm cho payment đã hoàn tất.

Cập nhật trả ORDER_CHANGED có nghĩa order không còn ở trạng thái processing của attempt này. Ví dụ khách hàng hoặc nhân viên đã hủy order trong lúc provider xử lý. Không ghi đè trạng thái mới bằng PAID. Nếu provider đã capture tiền, ghi tác vụ compensation/reconciliation bền vững để refund hoặc xử lý thủ công.

Khi provider từ chối rõ ràng, cập nhật thất bại cũng phải giữ nguyên trạng thái mới của order:

~~~sql
UPDATE orders
SET status = 'PAYMENT_FAILED',
    version = version + 1
WHERE id = :orderId
  AND status = 'PAYMENT_PROCESSING'
  AND active_payment_attempt_id = :attemptId;
~~~

## 6. Gửi lệnh đến provider và xử lý kết quả chưa xác định

Message consumer là inbound adapter; nó gọi ProcessPaymentAttemptUseCase. Use case đọc attempt, lấy lease xử lý nếu cần, rồi gọi PaymentGatewayPort. Provider idempotency key phải ổn định theo payment attempt ID:

~~~java
package com.acme.shop.payment.application.service;

import com.acme.shop.payment.application.port.in.ProcessPaymentAttemptUseCase;
import com.acme.shop.payment.application.port.in.RecordPaymentOutcomeUseCase;
import com.acme.shop.payment.application.port.out.*;
import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.payment.domain.ProviderIdempotencyKey;

public final class ProcessPaymentAttemptService
        implements ProcessPaymentAttemptUseCase {
    private final PaymentAttemptPort attempts;
    private final PaymentGatewayPort gateway;
    private final RecordPaymentOutcomeUseCase outcomes;

    public ProcessPaymentAttemptService(
        PaymentAttemptPort attempts,
        PaymentGatewayPort gateway,
        RecordPaymentOutcomeUseCase outcomes
    ) {
        this.attempts = attempts;
        this.gateway = gateway;
        this.outcomes = outcomes;
    }

    @Override
    public void execute(PaymentAttemptId attemptId) {
        if (attempts.isFinal(attemptId)) {
            return;
        }
        if (!attempts.tryAcquireProcessing(attemptId)) {
            return;
        }

        PaymentAttempt attempt = attempts.get(attemptId);
        GatewayResult result = gateway.capture(
            attempt,
            ProviderIdempotencyKey.from(attempt.id())
        );

        outcomes.execute(attempt.id(), result);
    }
}
~~~

ProcessPaymentAttemptService gọi một input port application khác để ghi kết quả. RecordPaymentOutcomeService chịu trách nhiệm cập nhật order, attempt và outbox trong cùng transaction:

~~~java
package com.acme.shop.payment.application.service;

import com.acme.shop.payment.application.port.in.RecordPaymentOutcomeUseCase;
import com.acme.shop.payment.application.port.out.*;
import com.acme.shop.payment.application.RefundOrReconcileRequested;
import com.acme.shop.payment.application.ReconcilePaymentRequested;
import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.OutboxPort;
import com.acme.shop.shared.application.port.out.TransactionBoundary;

public final class RecordPaymentOutcomeService
        implements RecordPaymentOutcomeUseCase {
    private final PaymentAttemptPort attempts;
    private final OrderPaymentPort orders;
    private final OutboxPort outbox;
    private final TransactionBoundary transactions;

    public RecordPaymentOutcomeService(
        PaymentAttemptPort attempts,
        OrderPaymentPort orders,
        OutboxPort outbox,
        TransactionBoundary transactions
    ) {
        this.attempts = attempts;
        this.orders = orders;
        this.outbox = outbox;
        this.transactions = transactions;
    }

    @Override
    public void execute(PaymentAttemptId attemptId, GatewayResult result) {
        transactions.required(() -> {
            if (attempts.isFinal(attemptId)) {
                return null;
            }

            PaymentAttempt attempt = attempts.get(attemptId);
            switch (result.outcome()) {
                case CAPTURED -> {
                    PaymentCompletionResult completion = orders.markPaidIfCurrentAttempt(
                        attempt.orderId(), attemptId
                    );
                    if (completion != PaymentCompletionResult.ORDER_CHANGED) {
                        attempts.markSucceeded(
                            attemptId, result.providerReference()
                        );
                    } else {
                        attempts.markCompensationPending(
                            attemptId, result.providerReference()
                        );
                        outbox.append(new RefundOrReconcileRequested(
                            attemptId, result.providerReference()
                        ));
                    }
                }
                case DECLINED -> {
                    orders.markFailedIfCurrentAttempt(
                        attempt.orderId(), attemptId
                    );
                    attempts.markDeclined(attemptId, result.reasonCode());
                }
                case UNKNOWN -> {
                    attempts.markUnknown(attemptId);
                    outbox.append(new ReconcilePaymentRequested(attemptId));
                }
            }
            return null;
        });
    }
}
~~~

Nếu order đã bị hủy hoặc attempt khác đã trở thành attempt active, markPaidIfCurrentAttempt trả false. Use case ghi trạng thái compensation và outbox event; worker phục hồi sẽ đối soát provider rồi refund nếu khoản tiền đã capture. Với decline, attempt được ghi nhận là kết quả cuối; order chỉ chuyển PAYMENT_FAILED nếu vẫn thuộc attempt đó.

Kết quả provider phải phân biệt rõ:

- CAPTURED: provider xác nhận đã capture tiền.
- DECLINED: provider từ chối rõ ràng, không có khoản tiền được capture.
- UNKNOWN: timeout hoặc mất kết nối khiến client chưa biết provider đã xử lý hay chưa.

Với UNKNOWN, không đánh dấu PAYMENT_FAILED và không tạo attempt mới. Đưa attempt vào trạng thái chờ đối soát, truy vấn provider bằng cùng provider key hoặc retry cùng key. Nếu provider không hỗ trợ idempotency, phải tra cứu theo provider reference trước khi retry; nếu không thể xác định, đưa vào hàng đợi xử lý thủ công thay vì mạo hiểm charge lần nữa.

Adapter ánh xạ timeout có thể đã gửi request đến provider thành UNKNOWN. Lỗi xảy ra trước khi request rời khỏi process và chắc chắn provider chưa nhận lệnh có thể được retry theo chính sách kỹ thuật. Không gom hai trường hợp này thành một exception chung rồi đánh dấu payment thất bại.

Với DECLINED, cập nhật order thành PAYMENT_FAILED chỉ khi active_payment_attempt_id vẫn khớp. Khách hàng muốn thử lại tạo request mới với client idempotency key mới, từ đó tạo attempt mới. Cùng key cũ luôn replay attempt cũ.

Với CAPTURED, chuyển order sang PAID bằng compare-and-set. Nếu trạng thái order đã thay đổi, không ghi đè; đánh dấu attempt cần compensation và ghi RefundOrReconcileRequested vào outbox. Outbox bảo đảm tác vụ phục hồi không mất khi process dừng giữa chừng.

Outbox event nên có event ID ổn định hoặc unique key theo attempt ID, event type và generation. Điều này ngăn nhiều lần ghi nhận UNKNOWN tạo ra hàng loạt công việc reconciliation giống nhau. Consumer vẫn phải idempotent vì broker có thể giao lại cùng event.

## 7. Phân tích các tình huống lỗi

| Tình huống | Phản ứng đúng | Trạng thái/side effect |
|---|---|---|
| Cùng key, cùng payload | Replay response cũ | Không tạo attempt mới |
| Cùng key, payload khác | Trả conflict | Không gọi provider |
| Hai key khác nhau cho cùng order cùng lúc | Chỉ một CAS thắng | Một attempt active; request còn lại conflict |
| Provider từ chối rõ ràng | Ghi nhận decline | Order PAYMENT_FAILED; có thể retry bằng key mới |
| Provider timeout, chưa biết kết quả | Đối soát hoặc retry cùng provider key | Attempt vẫn chờ; không coi là thất bại cuối |
| Worker nhận message hai lần | Deduplicate attempt và provider key | Không capture hai lần |
| Order bị hủy trước khi payment hoàn tất | CAS markPaid thất bại | Không ghi đè CANCELLED; nếu đã capture thì compensation |
| DB lỗi sau khi provider capture | Reconcile bằng attempt/provider key | Không tạo payment attempt khác |

Một transaction database không bao trùm được payment provider. Outbox giải quyết việc phát lệnh bền vững; idempotency bảo vệ lần gửi lặp; reconciliation và compensation xử lý kết quả không rõ hoặc side effect đã xảy ra. Không có một lệnh rollback SQL nào tự hoàn tác khoản tiền đã capture ở hệ thống ngoài.

## 8. Viết unit test cho idempotency và cạnh tranh

Các đoạn test sau là method trong JUnit 5 test class; Mockito mocks và fixtures được tạo trong setup. Unit test dùng transaction fake chạy callback trực tiếp, còn integration test dùng transaction manager thật:

~~~java
import com.acme.shop.shared.application.port.out.TransactionBoundary;
import java.util.function.Supplier;

final class DirectTransactionBoundary implements TransactionBoundary {
    @Override
    public <T> T required(Supplier<T> work) {
        return work.get();
    }
}
~~~

### Request lặp lại cùng key

Test xác minh request thứ hai nhận đúng response cũ và không tạo attempt hoặc outbox event mới:

~~~java
@Test
void replaysExistingSubmissionForSameIdempotencyKey() {
    var previous = PaymentSubmission.accepted(
        new PaymentAttemptId("attempt-17")
    );
    when(idempotency.claim(SCOPE, KEY, FINGERPRINT))
        .thenReturn(ClaimResult.replay(previous));

    var response = service.execute(COMMAND);

    assertEquals(previous, response);
    verifyNoInteractions(orders, attempts, outbox);
}
~~~

### Tái sử dụng key với payload khác

~~~java
@Test
void rejectsSameKeyWithDifferentRequestFingerprint() {
    when(idempotency.claim(SCOPE, KEY, FINGERPRINT))
        .thenReturn(ClaimResult.keyReused());

    assertThrows(
        IdempotencyKeyReuse.class,
        () -> service.execute(COMMAND)
    );

    verifyNoInteractions(orders, attempts, outbox);
}
~~~

### Hai request cạnh tranh cùng order

Giả lập order đã được đọc ở version cũ nhưng CAS không thành công:

~~~java
@Test
void rollsBackSubmissionWhenOrderVersionWasChanged() {
    when(idempotency.claim(SCOPE, KEY, FINGERPRINT))
        .thenReturn(ClaimResult.acquired());
    when(orders.findForPayment(ORDER_ID, TENANT_ID))
        .thenReturn(Optional.of(pendingOrderWithVersion(8)));
    when(orders.startPayment(
        eq(ORDER_ID), eq(TENANT_ID), eq(8L), any(PaymentAttemptId.class)
    )).thenReturn(false);

    assertThrows(
        ConcurrentOrderUpdate.class,
        () -> service.execute(COMMAND)
    );

    verifyNoInteractions(outbox);
    verify(attempts, never()).save(any());
}
~~~

Unit test kiểm tra nhánh điều phối. Integration test cần xác minh transaction thật rollback claim idempotency khi CAS thất bại; nếu không, record claim dở dang có thể chặn retry.

## 9. Kiểm thử timeout, decline và compensation

### Timeout không bị coi là decline

~~~java
@Test
void passesUnknownProviderOutcomeToOutcomeUseCase() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.tryAcquireProcessing(ATTEMPT_ID)).thenReturn(true);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(gateway.capture(
        eq(attempt), eq(ProviderIdempotencyKey.from(ATTEMPT_ID))
    )).thenReturn(GatewayResult.unknown());

    service.execute(ATTEMPT_ID);

    verify(outcomes).execute(ATTEMPT_ID, GatewayResult.unknown());
    verify(attempts, never()).markDeclined(any(), anyString());
}
~~~

### Provider decline cập nhật đúng attempt

Trong test của RecordPaymentOutcomeService, giả lập markFailedIfCurrentAttempt trả true, sau đó xác minh attempt được ghi nhận DECLINED và order không được đánh dấu PAID:

~~~java
@Test
void recordsDeclineOnlyForTheActiveAttempt() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(orders.markFailedIfCurrentAttempt(ORDER_ID, ATTEMPT_ID))
        .thenReturn(true);

    outcomeService.execute(
        ATTEMPT_ID,
        GatewayResult.declined("CARD_DECLINED")
    );

    verify(attempts).markDeclined(ATTEMPT_ID, "CARD_DECLINED");
    verify(attempts, never()).markSucceeded(any(), anyString());
    verify(orders, never()).markPaidIfCurrentAttempt(any(), any());
}
~~~

Một attempt đã decline là kết quả cuối; message lặp phải trở thành no-op.

### Timeout được ghi thành trạng thái chờ đối soát

~~~java
@Test
void recordsUnknownOutcomeAndWritesReconciliationEvent() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);

    outcomeService.execute(ATTEMPT_ID, GatewayResult.unknown());

    verify(attempts).markUnknown(ATTEMPT_ID);
    verify(outbox).append(argThat(event ->
        event instanceof ReconcilePaymentRequested
    ));
    verify(orders, never()).markFailedIfCurrentAttempt(any(), any());
}
~~~

### Provider capture thành công nhưng order đã đổi trạng thái

Trước hết, xử lý message capture lặp khi order đã PAID bởi chính attempt đó. Kết quả ALREADY_APPLIED_BY_SAME_ATTEMPT là thành công đã được ghi nhận, không phải xung đột cần refund:

~~~java
@Test
void duplicateCaptureForSameAttemptDoesNotScheduleRefund() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(orders.markPaidIfCurrentAttempt(ORDER_ID, ATTEMPT_ID))
        .thenReturn(PaymentCompletionResult.ALREADY_APPLIED_BY_SAME_ATTEMPT);

    outcomeService.execute(
        ATTEMPT_ID,
        GatewayResult.captured("provider-ref-91")
    );

    verify(attempts).markSucceeded(ATTEMPT_ID, "provider-ref-91");
    verify(attempts, never()).markCompensationPending(any(), anyString());
    verifyNoInteractions(outbox);
}
~~~

Nếu order đã bị hủy hoặc một attempt khác đã chiếm quyền, kết quả là ORDER_CHANGED và phải đi theo nhánh compensation:

~~~java
@Test
void doesNotOverwriteConcurrentCancellationAfterProviderCapture() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(orders.markPaidIfCurrentAttempt(ORDER_ID, ATTEMPT_ID))
        .thenReturn(PaymentCompletionResult.ORDER_CHANGED);

    outcomeService.execute(
        ATTEMPT_ID,
        GatewayResult.captured("provider-ref-91")
    );

    verify(outbox).append(argThat(event ->
        event instanceof RefundOrReconcileRequested
    ));
    verify(attempts).markCompensationPending(
        ATTEMPT_ID, "provider-ref-91"
    );
}
~~~

Test này bảo vệ tình huống quan trọng: provider đã thu tiền nhưng order đã bị hủy hoặc chuyển sang trạng thái khác. Hệ thống không được sửa order trở lại PAID; nó phải tạo công việc compensation có thể phục hồi.

## 10. Integration test và ràng buộc dữ liệu

Unit test không chứng minh unique constraint, transaction isolation hay compare-and-set thực sự hoạt động. Dùng database test (ví dụ Testcontainers với PostgreSQL) để kiểm tra:

- Unique constraint trên (tenant_id, operation, idempotency_key).
- Hai transaction cùng claim một key chỉ tạo một idempotency record.
- Hai transaction dùng key khác nhau nhưng cùng order version chỉ có một startPayment thành công.
- Khi startPayment thất bại, idempotency claim, payment attempt và outbox event trong transaction đó đều rollback.
- Outbox event được commit cùng thay đổi trạng thái order và attempt.
- Worker retry cùng attempt luôn gửi cùng provider idempotency key.
- Consumer nhận lại event đã xử lý không tạo thêm capture.

Ví dụ cấu trúc constraint:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(80) NOT NULL,
    operation       VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    response_json   TEXT,
    created_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

Bản ghi idempotency cần được giữ ít nhất lâu hơn cửa sổ retry của client và thời gian provider có thể nhận lại lệnh. Xóa record quá sớm có thể khiến request cũ tạo attempt mới. Không lưu payment credential hoặc dữ liệu thẻ trong fingerprint; chỉ lưu hash của dữ liệu request cần so sánh.

## 11. Checklist review

- [ ] Idempotency key được scope theo tenant và operation.
- [ ] Request fingerprint phân biệt cùng key nhưng payload khác.
- [ ] Claim idempotency được thực hiện atomic bằng unique constraint.
- [ ] Order chuyển sang PAYMENT_PROCESSING bằng optimistic CAS.
- [ ] Attempt, idempotency response và outbox event commit cùng transaction.
- [ ] Provider key ổn định theo payment attempt ID.
- [ ] Timeout được xử lý như kết quả chưa xác định.
- [ ] Decline rõ ràng mới cho phép tạo attempt retry mới.
- [ ] Kết quả payment chỉ cập nhật order nếu attempt vẫn là attempt active.
- [ ] Compensation/reconciliation được ghi bền vững khi order đã thay đổi.
- [ ] Unit test và database integration test bao phủ request lặp và cập nhật cạnh tranh.

## 12. Bài tập vận dụng

Một khách hàng gửi POST /orders/{id}/payments nhưng không nhận được response nên bấm thanh toán lại. Cùng thời điểm, một worker xử lý payment event hai lần. Nhân viên vận hành có thể hủy order trong lúc provider đang trả kết quả. Đôi khi provider trả decline, đôi khi request timeout nhưng provider có thể đã capture.

Hãy thiết kế và kiểm thử luồng theo Clean Architecture.

Trong bài làm:

1. Xác định các trạng thái order và payment attempt.
2. Thiết kế idempotency scope, request fingerprint và quy tắc replay.
3. Viết use case tạo attempt, CAS order version và ghi outbox trong một transaction.
4. Chỉ ra cách worker dùng payment attempt ID làm provider idempotency key.
5. Viết test cho request lặp, key bị tái sử dụng, CAS thất bại và timeout chưa xác định.
6. Mô tả cách xử lý khi payment capture thành công nhưng order đã bị hủy.
7. Đề xuất integration test chứng minh unique constraint, transaction rollback và optimistic locking với database thật.

Thiết kế tốt phải giữ được một kết quả nhất quán dù client retry, worker nhận message lặp hoặc order thay đổi đồng thời; mọi side effect bên ngoài cần có idempotency và con đường đối soát/compensation rõ ràng.
