# Mô phỏng lỗi gateway, xung đột ghi và thất bại sau một bước xử lý

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế unit test use case để mô phỏng gateway từ chối, timeout và kết quả chưa xác định.
- Mô phỏng xung đột ghi do optimistic locking mà không cần tạo race condition thật trong unit test.
- Kiểm tra hành vi khi một bước đã tạo side effect nhưng bước tiếp theo thất bại.
- Xác minh thứ tự gọi port, dữ liệu được truyền, compensation và tác vụ phục hồi.
- Phân biệt transaction trong database với saga khi quy trình đi qua nhiều hệ thống.

Use case trong Clean Architecture là nơi điều phối một luồng nghiệp vụ. Kiểm thử nó bằng các output port giả lập giúp tái tạo lỗi có kiểm soát và xác minh hệ thống giữ đúng trạng thái khi một dependency thất bại. Bài học dùng luồng xác nhận đơn hàng: giữ hàng, thu tiền và ghi trạng thái đơn.

## 1. Xác định các điểm có thể thất bại

Một luồng xác nhận đơn có thể gồm:

1. Tải đơn hàng và kiểm tra điều kiện nghiệp vụ.
2. Gọi Inventory gateway để giữ hàng.
3. Gọi Payment gateway để thu tiền.
4. Lưu trạng thái đã xác nhận bằng optimistic locking.

Các lỗi có ý nghĩa khác nhau:

| Điểm lỗi | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Trước side effect | Không tải được đơn hoặc đơn không đủ điều kiện | Không gọi gateway |
| Gateway từ chối | Hết hàng hoặc thanh toán bị từ chối | Không tiếp tục bước sau; giải phóng tài nguyên đã giữ nếu có |
| Gateway không phản hồi | Timeout sau khi gửi lệnh | Kết quả có thể chưa xác định; không tự suy luận giao dịch chưa xảy ra |
| Xung đột ghi | Version trong database đã thay đổi | Không ghi đè dữ liệu mới; bù các side effect đã hoàn tất |
| Bước sau thất bại | Thu tiền thành công nhưng lưu đơn thất bại | Refund và release reservation hoặc lên lịch phục hồi |
| Compensation thất bại | Refund hoặc release không thực hiện được | Ghi tác vụ phục hồi bền vững và cảnh báo |

Hãy xác định điểm có thể phát sinh side effect trước khi viết test. Một lỗi xảy ra trước khi gọi gateway cần hành vi khác với lỗi xảy ra sau khi provider đã giữ hàng hoặc thu tiền.

## 2. Giữ ranh giới test theo Clean Architecture

Application định nghĩa các output port cần thiết. Adapter thật triển khai chúng bằng HTTP, SDK hoặc database; unit test thay các adapter bằng mock hoặc fake.

Ví dụ các hợp đồng:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findPending(OrderId orderId);
    Optional<Order> findById(OrderId orderId);
    void save(Order order, long expectedVersion);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.OrderLine;
import com.acme.shop.order.domain.ReservationId;
import java.util.List;

public interface InventoryPort {
    Reservation reserve(
        OrderId orderId,
        List<OrderLine> lines,
        String idempotencyKey
    );

    void release(ReservationId reservationId, String idempotencyKey);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.PaymentId;

public interface PaymentPort {
    CaptureResult capture(
        OrderId orderId,
        Money amount,
        String idempotencyKey
    );

    void refund(PaymentId paymentId, String idempotencyKey);
}
~~~

CaptureResult cần phân biệt ba kết quả, vì timeout không nhất thiết đồng nghĩa provider chưa thu tiền:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.PaymentId;

public sealed interface CaptureResult {
    record Captured(PaymentId paymentId) implements CaptureResult {}
    record Declined(String reasonCode) implements CaptureResult {}
    record Unknown() implements CaptureResult {}
}
~~~

Các kiểu định danh và cổng phục hồi được application sở hữu:

~~~java
package com.acme.shop.order.domain;

public record ReservationId(String value) {
    public ReservationId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Reservation ID is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.ReservationId;

public record Reservation(ReservationId id) {}
~~~

~~~java
package com.acme.shop.order.domain;

public record PaymentId(String value) {
    public PaymentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment ID is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public interface RecoveryPort {
    void enqueue(RecoveryAction action);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.PaymentId;
import com.acme.shop.order.domain.ReservationId;
import java.util.Objects;

public record RecoveryAction(
    Kind kind,
    OrderId orderId,
    ReservationId reservationId,
    PaymentId paymentId,
    String operationId
) {
    public RecoveryAction {
        Objects.requireNonNull(kind);
        Objects.requireNonNull(operationId);
        switch (kind) {
            case RECONCILE_RESERVATION, RECONCILE_ORDER ->
                Objects.requireNonNull(orderId);
            case RECONCILE_PAYMENT -> {
                Objects.requireNonNull(orderId);
                Objects.requireNonNull(reservationId);
            }
            case RELEASE_RESERVATION -> Objects.requireNonNull(reservationId);
            case REFUND_PAYMENT -> Objects.requireNonNull(paymentId);
        }
    }

    public enum Kind {
        RECONCILE_RESERVATION,
        RECONCILE_PAYMENT,
        RECONCILE_ORDER,
        RELEASE_RESERVATION,
        REFUND_PAYMENT
    }

    public static RecoveryAction reconcileReservation(
        OrderId orderId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RECONCILE_RESERVATION, orderId, null, null, operationId
        );
    }

    public static RecoveryAction reconcilePayment(
        OrderId orderId, ReservationId reservationId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RECONCILE_PAYMENT, orderId, reservationId, null, operationId
        );
    }

    public static RecoveryAction reconcileOrder(
        OrderId orderId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RECONCILE_ORDER, orderId, null, null, operationId
        );
    }

    public static RecoveryAction releaseReservation(
        ReservationId reservationId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RELEASE_RESERVATION, null, reservationId, null, operationId
        );
    }

    public static RecoveryAction refundPayment(
        PaymentId paymentId, String operationId
    ) {
        return new RecoveryAction(
            Kind.REFUND_PAYMENT, null, null, paymentId, operationId
        );
    }

    public boolean isPaymentReconciliationFor(OrderId id) {
        return kind == Kind.RECONCILE_PAYMENT && id.equals(orderId);
    }

    public boolean isOrderReconciliationFor(OrderId id) {
        return kind == Kind.RECONCILE_ORDER && id.equals(orderId);
    }
}
~~~

Command mang operation ID ổn định cho cùng một ý định xác nhận:

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.OrderId;

public record ConfirmOrderCommand(OrderId orderId, String operationId) {
    public ConfirmOrderCommand {
        if (orderId == null || operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("Order and operation IDs are required");
        }
    }
}
~~~

Ví dụ exception application cho hai loại kết quả persistence:

~~~java
package com.acme.shop.order.application;

public final class OrderWriteConflict extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application;

public final class OrderPersistenceOutcomeUnknown extends RuntimeException {}
~~~

Các exception còn lại là kiểu lỗi application đơn giản, mỗi kiểu nằm trong file riêng:

~~~java
package com.acme.shop.order.application;

public final class OrderNotFound extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application;

public final class ConfirmationPending extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application;

public final class PaymentDeclined extends RuntimeException {
    public PaymentDeclined(String reasonCode) {
        super(reasonCode);
    }
}
~~~

Các lỗi được adapter ánh xạ từ gateway cũng là kiểu riêng mà application có thể xử lý:

~~~java
package com.acme.shop.order.application.port.out;

public final class InventoryUnavailable extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public final class ReservationOutcomeUnknown extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public final class CompensationUnavailable extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public final class PaymentUnavailable extends RuntimeException {}
~~~

Unknown biểu thị consumer chưa biết kết quả cuối cùng. Ví dụ provider đã xử lý yêu cầu nhưng response bị mất trên mạng. Không được tự động coi trạng thái này là Declined.

Các lỗi persistence và gateway cũng nên được adapter ánh xạ thành kiểu mà application hiểu:

- OrderWriteConflict: version không còn khớp.
- InventoryUnavailable: provider xác nhận không thể giữ hàng.
- ReservationOutcomeUnknown: yêu cầu giữ hàng đã gửi nhưng chưa biết kết quả.
- CompensationUnavailable: refund hoặc release chưa thực hiện được.
- OrderPersistenceOutcomeUnknown: kết nối database mất trong lúc commit nên chưa biết thay đổi đã được lưu hay chưa.

Không đưa OptimisticLockException của JPA, HttpStatusCodeException hoặc kiểu SDK vào use case. Adapter persistence nhận diện lỗi optimistic locking và chuyển thành OrderWriteConflict.

Trong code thực tế, mỗi kiểu public nằm trong file Java riêng. Các exception được liệt kê là hợp đồng lỗi của application; adapter dịch lỗi kỹ thuật thành các kiểu này trước khi trả qua port.

## 3. Điều phối use case và bù trừ side effect

Trước khi gọi gateway, use case nên tải đơn và kiểm tra những điều kiện domain có thể xác minh tại thời điểm đó. Điều này tránh giữ hàng hoặc thu tiền cho một đơn vốn đã không hợp lệ.

Ví dụ luồng điều phối rút gọn:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.ConfirmOrderCommand;
import com.acme.shop.order.application.ConfirmationPending;
import com.acme.shop.order.application.OrderNotFound;
import com.acme.shop.order.application.OrderPersistenceOutcomeUnknown;
import com.acme.shop.order.application.OrderWriteConflict;
import com.acme.shop.order.application.PaymentDeclined;
import com.acme.shop.order.application.port.out.*;
import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.PaymentId;
import com.acme.shop.order.domain.ReservationId;

public final class ConfirmOrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final RecoveryPort recovery;

    public ConfirmOrderService(
        OrderRepository orders,
        InventoryPort inventory,
        PaymentPort payments,
        RecoveryPort recovery
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
        this.recovery = recovery;
    }

    public void execute(ConfirmOrderCommand command) {
        Order order = orders.findPending(command.orderId())
            .orElseThrow(OrderNotFound::new);

        order.assertCanConfirm();
        long expectedVersion = order.version();

        Reservation reservation;
        try {
            reservation = inventory.reserve(
                order.id(),
                order.lines(),
                command.operationId() + ":reserve"
            );
        } catch (ReservationOutcomeUnknown unknown) {
            recovery.enqueue(
                RecoveryAction.reconcileReservation(
                    order.id(), command.operationId()
                )
            );
            throw new ConfirmationPending();
        }

        CaptureResult result;
        try {
            result = payments.capture(
                order.id(),
                order.total(),
                command.operationId() + ":capture"
            );
        } catch (PaymentUnavailable unavailable) {
            releaseOrSchedule(reservation, command.operationId());
            throw unavailable;
        }

        if (result instanceof CaptureResult.Declined declined) {
            releaseOrSchedule(reservation, command.operationId());
            throw new PaymentDeclined(declined.reasonCode());
        }

        if (result instanceof CaptureResult.Unknown) {
            recovery.enqueue(
                RecoveryAction.reconcilePayment(
                    order.id(), reservation.id(), command.operationId()
                )
            );
            throw new ConfirmationPending();
        }

        var captured = (CaptureResult.Captured) result;
        order.confirm(
            reservation.id(), captured.paymentId(), command.operationId()
        );

        try {
            orders.save(order, expectedVersion);
        } catch (OrderWriteConflict conflict) {
            boolean sameOperationAlreadyCommitted = orders.findById(order.id())
                .filter(current -> current.wasConfirmedBy(command.operationId()))
                .isPresent();
            if (sameOperationAlreadyCommitted) {
                return;
            }
            refundOrSchedule(captured.paymentId(), command.operationId());
            releaseOrSchedule(reservation, command.operationId());
            throw conflict;
        } catch (OrderPersistenceOutcomeUnknown unknown) {
            recovery.enqueue(
                RecoveryAction.reconcileOrder(order.id(), command.operationId())
            );
            throw new ConfirmationPending();
        }
    }

    private void releaseOrSchedule(
        Reservation reservation,
        String operationId
    ) {
        try {
            inventory.release(
                reservation.id(), operationId + ":release"
            );
        } catch (CompensationUnavailable failure) {
            recovery.enqueue(
                RecoveryAction.releaseReservation(
                    reservation.id(), operationId
                )
            );
        }
    }

    private void refundOrSchedule(PaymentId paymentId, String operationId) {
        try {
            payments.refund(paymentId, operationId + ":refund");
        } catch (CompensationUnavailable failure) {
            recovery.enqueue(
                RecoveryAction.refundPayment(paymentId, operationId)
            );
        }
    }
}
~~~

Các kiểu như ConfirmOrderCommand, Reservation, RecoveryAction và exception là các hợp đồng application/domain được minh họa. RecoveryPort phải cung cấp cách ghi tác vụ phục hồi bền vững. Trong triển khai thật, không thể chỉ giữ danh sách compensation trong bộ nhớ: tiến trình có thể dừng ngay sau khi provider đã tạo side effect.

Đối với timeout khi giữ hàng hoặc thu tiền, cần idempotency key ổn định theo operation. Reconciliation sẽ hỏi provider trạng thái giao dịch bằng key hoặc provider reference trước khi quyết định tiếp tục, hoàn tiền hay giải phóng hàng. Không phát lệnh mới với key khác chỉ vì lần gọi đầu bị timeout.

PaymentUnavailable chỉ dành cho lỗi mà adapter biết chắc lệnh capture chưa được thực hiện. Nếu request có thể đã đến provider, adapter phải trả CaptureResult.Unknown để use case chờ đối soát; không được ném PaymentUnavailable cho một timeout mơ hồ.

Tương tự, nếu kết nối database mất trong lúc commit, client có thể không biết transaction đã commit hay chưa. Đây là OrderPersistenceOutcomeUnknown, khác với OrderWriteConflict đã xác định chắc chắn không ghi được version mong muốn. Không refund hoặc release ngay trong trường hợp chưa rõ commit; hãy đọc lại trạng thái đơn theo order ID/operation ID rồi mới quyết định.

releaseOrSchedule và refundOrSchedule bắt lỗi compensation có chủ đích. Nếu việc ghi tác vụ phục hồi cũng có thể thất bại, hệ thống cần cơ chế bền vững khác như transactional outbox, durable workflow hoặc hàng đợi phục hồi có giám sát. Không được báo quy trình đã được bù trừ thành công khi chỉ mới ghi log.

## 4. Mô phỏng lỗi gateway trước khi có side effect

Dùng mock hoặc fake để làm gateway ném lỗi xác định. Test phải chứng minh use case dừng đúng chỗ và không gọi những port phía sau.

Các method test dưới đây nằm trong ConfirmOrderServiceTest. Mockito khởi tạo mock và service dùng chung cho từng test:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.*;
import com.acme.shop.order.application.port.out.*;
import com.acme.shop.order.domain.PaymentId;
import com.acme.shop.order.domain.ReservationId;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import java.util.Optional;

import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ExtendWith(MockitoExtension.class)
final class ConfirmOrderServiceTest {
    @Mock OrderRepository orders;
    @Mock InventoryPort inventory;
    @Mock PaymentPort payments;
    @Mock RecoveryPort recovery;

    ConfirmOrderService service;

    @BeforeEach
    void setUp() {
        service = new ConfirmOrderService(orders, inventory, payments, recovery);
    }

    // Các method test minh họa ở những phần tiếp theo nằm trong class này.
}
~~~

OrderFixtures là factory test của dự án, tạo một Order hợp lệ ở trạng thái chờ xác nhận. Các exception gateway được giả định là runtime exception do adapter ánh xạ.

Ví dụ: Inventory xác nhận không thể giữ hàng:

~~~java
@Test
void inventoryUnavailableStopsBeforePaymentAndPersistence() {
    var order = OrderFixtures.pendingOrder();
    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(
        eq(order.id()), anyList(), anyString()
    )).thenThrow(new InventoryUnavailable());

    assertThrows(
        InventoryUnavailable.class,
            () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verifyNoInteractions(payments);
    verify(orders, never()).save(any(), anyLong());
    verifyNoInteractions(recovery);
}
~~~

Test này kiểm tra cả kết quả lỗi và việc không có side effect tiếp theo. Nếu use case vẫn gọi Payment sau khi Inventory từ chối, test sẽ thất bại ngay cả khi exception cuối cùng vẫn đúng.

Có thể bổ sung test cho lỗi khi tải đơn hoặc assertCanConfirm() thất bại: Inventory, Payment và Recovery đều không được gọi.

Nếu Inventory đã giữ hàng nhưng adapter Payment xác định chắc chắn lệnh capture chưa được thực hiện, use case phải release reservation:

~~~java
@Test
void paymentUnavailableReleasesReservationBeforeReturningFailure() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenThrow(new PaymentUnavailable());

    assertThrows(
        PaymentUnavailable.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(inventory).release(eq(reservation.id()), endsWith(":release"));
    verify(orders, never()).save(any(), anyLong());
}
~~~

Với timeout giữ hàng, adapter cần ánh xạ sang ReservationOutcomeUnknown. Use case lên lịch đối soát và không gọi Payment:

~~~java
@Test
void unknownReservationOutcomeSchedulesReconciliationBeforePayment() {
    var order = OrderFixtures.pendingOrder();
    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenThrow(new ReservationOutcomeUnknown());

    assertThrows(
        ConfirmationPending.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.kind() == RecoveryAction.Kind.RECONCILE_RESERVATION
            && order.id().equals(action.orderId())
    ));
    verifyNoInteractions(payments);
    verify(orders, never()).save(any(), anyLong());
}
~~~

## 5. Mô phỏng thanh toán bị từ chối sau khi đã giữ hàng

Khi Inventory đã giữ hàng nhưng Payment trả về Declined, use case phải giải phóng reservation. Không được lưu đơn ở trạng thái đã xác nhận.

~~~java
@Test
void paymentDeclinedReleasesReservationAndDoesNotSaveOrder() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Declined("CARD_DECLINED"));

    assertThrows(
        PaymentDeclined.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(inventory).release(
        eq(reservation.id()),
        endsWith(":release")
    );
    verify(orders, never()).save(any(), anyLong());
    verify(payments, never()).refund(any(), anyString());
}
~~~

Trong trường hợp bị từ chối rõ ràng, không có khoản thanh toán thành công để refund. Hành động cần thiết là release reservation. Nếu release cũng thất bại, use case ghi tác vụ phục hồi để thử lại và theo dõi.

## 6. Mô phỏng timeout có kết quả chưa xác định

Timeout không chứng minh provider chưa xử lý yêu cầu. Với thanh toán, test cần xác minh hệ thống không refund một payment chưa biết trạng thái và không release hàng quá sớm nếu quyết định đó phụ thuộc kết quả thanh toán.

~~~java
@Test
void unknownPaymentOutcomeSchedulesReconciliation() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Unknown());

    assertThrows(
        ConfirmationPending.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.isPaymentReconciliationFor(order.id())
    ));
    verify(payments, never()).refund(any(), anyString());
    verify(inventory, never()).release(any(), anyString());
    verify(orders, never()).save(any(), anyLong());
}
~~~

Đây là trạng thái chờ đối soát, không phải thành công hay thất bại cuối cùng. Worker phục hồi sẽ kiểm tra trạng thái payment theo idempotency key; sau khi biết kết quả mới quyết định xác nhận đơn hoặc bù trừ reservation.

## 7. Mô phỏng xung đột ghi sau khi gateway đã thành công

Optimistic locking thường được triển khai bằng cột version. Database adapter cập nhật có điều kiện:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    reservation_id = :reservationId,
    payment_id = :paymentId,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion;
~~~

Nếu số dòng được cập nhật bằng 0, version đã thay đổi hoặc bản ghi không còn phù hợp. Adapter chuyển tình huống đó thành OrderWriteConflict. Không ghi đè dữ liệu mới bằng phiên bản cũ.

Trong unit test, không cần chạy hai transaction đồng thời. Giả lập output port ném OrderWriteConflict để kiểm tra phản ứng của use case:

~~~java
@Test
void writeConflictAfterCaptureTriggersRefundAndRelease() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(orders.findById(order.id())).thenReturn(Optional.empty());
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new OrderWriteConflict())
        .when(orders).save(same(order), anyLong());

    assertThrows(
        OrderWriteConflict.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(payments).refund(
        eq(paymentId),
        eq("op-1:refund")
    );
    verify(inventory).release(
        eq(reservation.id()),
        eq("op-1:release")
    );
    verify(inventory).reserve(
        eq(order.id()), eq(order.lines()), eq("op-1:reserve")
    );
    verify(payments).capture(
        eq(order.id()), eq(order.total()), eq("op-1:capture")
    );
}
~~~

Nếu request đồng thời đã commit đúng operation ID, lần gọi hiện tại không được refund khoản thanh toán mà request kia đang sử dụng:

~~~java
@Test
void sameOperationAlreadyCommittedIsTreatedAsSuccess() {
    var pending = OrderFixtures.pendingOrder();
    var confirmed = OrderFixtures.confirmedBy(pending.id(), "op-1");
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(pending.id())).thenReturn(Optional.of(pending));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new OrderWriteConflict())
        .when(orders).save(same(pending), anyLong());
    when(orders.findById(pending.id())).thenReturn(Optional.of(confirmed));

    service.execute(new ConfirmOrderCommand(pending.id(), "op-1"));

    verify(payments, never()).refund(any(), anyString());
    verify(inventory, never()).release(any(), anyString());
}
~~~

Test này chứng minh khi lưu thất bại sau khi đã thu tiền, use case cố gắng hoàn tiền và giải phóng hàng. Một integration test riêng cho adapter persistence nên dùng database thật hoặc Testcontainers để xác minh câu lệnh version thực sự phát hiện xung đột.

Trước khi bù trừ, use case đọc lại đơn để kiểm tra liệu một request đồng thời có cùng operation ID đã xác nhận đơn thành công hay chưa. Nếu cùng ý định đã được commit, xem request hiện tại là lần lặp và không refund/release giao dịch đã dùng. Nếu đơn được cập nhật bởi operation khác, mới bù trừ các side effect của operation hiện tại. Vì vậy operation ID phải ổn định qua retry và được lưu cùng kết quả xác nhận.

Domain Order cần lưu operation ID khi chuyển sang trạng thái đã xác nhận và cung cấp phép kiểm tra wasConfirmedBy(operationId). Đây là dữ liệu phục vụ tính idempotent của use case, không phải một cờ do adapter tự suy ra.

Việc đọc lại phải dùng một transaction có thể nhìn thấy commit mới nhất; không dùng snapshot cũ của transaction đã phát hiện conflict. Trong hệ thống có isolation cao, có thể cần mở transaction đọc mới trước khi quyết định compensation.

Nếu lệnh save bị mất kết nối trong lúc commit, kết quả commit có thể chưa xác định. Test cần bảo đảm use case lên lịch đọc lại trạng thái đơn, không vội refund hoặc release:

~~~java
@Test
void unknownDatabaseCommitSchedulesOrderReconciliation() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new OrderPersistenceOutcomeUnknown())
        .when(orders).save(same(order), anyLong());

    assertThrows(
        ConfirmationPending.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.isOrderReconciliationFor(order.id())
    ));
    verify(payments, never()).refund(any(), anyString());
    verify(inventory, never()).release(any(), anyString());
}
~~~

## 8. Kiểm tra compensation cũng có thể thất bại

Không giả định thao tác bù trừ luôn thành công. Hãy kiểm tra từng nhánh:

- Refund thất bại thì phải tạo tác vụ refund để retry.
- Release thất bại thì phải tạo tác vụ release để retry.
- Một compensation thất bại không được ngăn thử compensation còn lại.
- Tác vụ phục hồi phải có operation ID, resource ID và idempotency key để chạy lại an toàn.

Ví dụ, khi refund thất bại nhưng release thành công, test xác minh recovery nhận đúng tác vụ refund và inventory vẫn được release. Khi recovery storage không khả dụng, lỗi phải được phát hiện qua telemetry/alert và quy trình durable recovery; không được nuốt exception.

~~~java
@Test
void failedRefundIsScheduledAndDoesNotPreventInventoryRelease() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(orders.findById(order.id())).thenReturn(Optional.empty());
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new CompensationUnavailable())
        .when(payments).refund(eq(paymentId), anyString());
    doThrow(new OrderWriteConflict())
        .when(orders).save(same(order), anyLong());

    assertThrows(
        OrderWriteConflict.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.kind() == RecoveryAction.Kind.REFUND_PAYMENT
            && paymentId.equals(action.paymentId())
    ));
    verify(inventory).release(eq(reservation.id()), endsWith(":release"));
}
~~~

## 9. Phân biệt unit test, integration test và saga test

| Loại kiểm thử | Điều cần chứng minh | Công cụ phù hợp |
|---|---|---|
| Unit test use case | Thứ tự gọi port, nhánh lỗi, compensation, không gọi bước sau | Fake, Mockito, JUnit |
| Adapter test | Mapping timeout, HTTP 4xx/5xx, lỗi provider thành lỗi application | WireMock hoặc HTTP mock server |
| Persistence integration test | Optimistic locking và transaction thật | Testcontainers, database test |
| Workflow/saga test | Retry, reconciliation, compensation qua nhiều bước và lần chạy | Fake clock, durable workflow test, message test |
| End-to-end test | Một số luồng chính với các adapter đã lắp ghép | Staging hoặc môi trường tích hợp |

Unit test mô phỏng xung đột bằng exception là phù hợp để kiểm tra điều phối use case. Nó không chứng minh database thực sự có optimistic locking đúng; đó là trách nhiệm của persistence integration test.

## 10. Các nguyên tắc khi kiểm thử lỗi

1. **Kiểm tra cả kết quả lẫn tương tác.** Assert exception thôi chưa đủ; cần xác minh port nào đã được gọi, port nào không được gọi và dữ liệu truyền vào.
2. **Dùng idempotency key ổn định.** Retry hoặc compensation không được tạo giao dịch trùng.
3. **Phân biệt thất bại chắc chắn và kết quả chưa rõ.** Timeout có thể xảy ra sau khi provider đã thực hiện side effect.
4. **Không dùng transaction database để giả định rollback hệ thống ngoài.** Rollback local không thể tự hoàn tác payment hoặc inventory provider.
5. **Compensation phải có khả năng chạy lại.** Ghi tác vụ phục hồi bền vững, theo dõi trạng thái và cảnh báo khi quá hạn.
6. **Không mock domain logic.** Dùng domain object thật để kiểm tra invariant; mock các dependency ở boundary.

## 11. Checklist review

- [ ] Test có nhánh gateway từ chối, gateway timeout và kết quả chưa xác định.
- [ ] Lỗi trước side effect không gọi các port phía sau.
- [ ] Payment decline sau reservation sẽ release reservation.
- [ ] Xung đột optimistic locking sau capture sẽ refund và release.
- [ ] Compensation thất bại tạo tác vụ phục hồi có thể retry.
- [ ] Mọi thao tác bên ngoài có idempotency key phù hợp.
- [ ] Không coi timeout là bằng chứng provider chưa xử lý.
- [ ] Persistence adapter chuyển lỗi database thành lỗi application.
- [ ] Unit test và integration test phân chia đúng trách nhiệm.
- [ ] Test xác minh cả trạng thái, side effect, thứ tự và số lần gọi port.

## 12. Bài tập vận dụng

Một use case xác nhận đơn thực hiện ba bước: giữ hàng ở Inventory, thu tiền qua Payment và cập nhật đơn trong database. Trong môi trường production, đôi khi Payment trả timeout; đôi khi Payment thành công nhưng database báo optimistic-lock conflict. Có lúc refund cũng không thực hiện được ngay.

Hãy thiết kế bộ kiểm thử theo Clean Architecture.

Trong bài làm:

1. Xác định output port và các loại lỗi mà adapter cần ánh xạ.
2. Viết test cho Inventory từ chối và chứng minh Payment không được gọi.
3. Viết test cho Payment decline sau khi giữ hàng và xác minh reservation được release.
4. Viết test cho Payment timeout chưa rõ kết quả và xác minh use case lên lịch reconciliation.
5. Mô phỏng OrderWriteConflict sau khi Payment thành công; xác minh refund và release.
6. Mô phỏng refund thất bại; xác minh tác vụ phục hồi được ghi và có thể retry.
7. Nêu integration test cần có để chứng minh optimistic locking hoạt động với database thật.

Thiết kế tốt phải làm rõ bước nào đã tạo side effect, bước nào cần bù trừ, khi nào phải chờ đối soát và cách kiểm thử chứng minh use case không để lại trạng thái nghiệp vụ sai khi một dependency thất bại.
