# Kiểm thử thành công một phần và nhánh bù trừ

> **Kiểm thử nghiệp vụ — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Một quy trình Java có thể thành công ở các bước đầu nhưng thất bại ở bước sau: đã giữ hàng, đã yêu cầu thu tiền, nhưng không thể tạo vận đơn. Đây không còn là bài toán chỉ kiểm tra giá trị `true/false` của một lời gọi. Unit test cần chứng minh **trạng thái nghiệp vụ sau từng bước**, **hiệu ứng nào đã xảy ra**, **bù trừ nào phải chạy**, và **cách ứng dụng báo cáo khi chính thao tác bù trừ thất bại**. Với JUnit 5 và Mockito, ta có thể stub các cổng ngoài, gọi **SUT thật**, sử dụng `assertThrows`/`assertAll` cho kết quả và ngoại lệ, dùng `verify`, `InOrder` hoặc `ArgumentCaptor` để kiểm tra những tương tác thật sự thuộc hợp đồng. Mục tiêu là kiểm thử một quy trình đáng tin cậy mà không khóa test vào mọi chi tiết triển khai.

## 1. Thành công một phần là gì?

**Thành công một phần (partial success)** là tình huống một số thao tác đã thành công, trong khi phần còn lại thất bại hoặc chưa được hoàn tất. Khái niệm này có ít nhất hai cách áp dụng:

1. **Một giao dịch nghiệp vụ nhiều bước:** một đơn hàng đã giữ hàng và thu tiền, nhưng không tạo được vận đơn. Hệ thống cần **bù trừ** các bước đã thành công hoặc ghi nhận trạng thái cần xử lý tiếp.
2. **Một lô gồm nhiều mục độc lập:** nhập 10 sản phẩm thì 8 thành công, 2 thất bại. Hợp đồng có thể cho phép giữ 8 mục thành công và trả kết quả riêng cho từng mục, **không cần rollback toàn lô**.

Hai trường hợp có ý nghĩa nghiệp vụ **khác nhau**. Đừng tự động bù trừ mọi thành công một phần: cần xác định xem quy trình đòi hỏi **all-or-nothing ở mức nghiệp vụ** hay cho phép **một tập kết quả độc lập**.

### Câu hỏi trước khi viết test

- Đơn vị thành công là **toàn đơn hàng**, **từng mục trong batch** hay **từng giai đoạn**?
- Một bước thành công có để lại tác dụng phụ thật (giữ hàng, giao dịch thanh toán, đặt vận đơn) hay chỉ tính toán dữ liệu?
- Khi bước sau thất bại, **thao tác bù trừ tương ứng** là gì?
- Nếu thao tác bù trừ tiếp tục thất bại, hệ thống phải trả trạng thái nào để **không che mất rủi ro còn tồn đọng**?
- Có thể phân biệt **thất bại chắc chắn** với **kết quả chưa xác định do timeout** không?

Trả lời những câu hỏi đó trước khi cấu hình Mockito sẽ giúp test bảo vệ đúng hợp đồng thay vì mô phỏng một kịch bản tùy tiện.

## 2. Bù trừ không giống rollback cơ sở dữ liệu

**Compensation (bù trừ)** là một **thao tác nghiệp vụ mới** nhằm đảo hoặc giảm ảnh hưởng của một thao tác trước đó.

| Thao tác đã thành công | Bù trừ có thể cần | Không nên tự giả định |
| --- | --- | --- |
| Giữ 2 sản phẩm trong kho | `release(reservationId)` | Gọi `release` chắc chắn khôi phục hàng trong mọi hệ thống. |
| Thu tiền thành công và có payment ID | `refund(paymentId)` hoặc `voidAuthorization(...)` tùy giao thức. | Hoàn tiền lập tức có cùng hiệu ứng như chưa thu tiền. |
| Tạo vận đơn có thể hủy | `cancelShipment(shipmentId)` | Mọi vận đơn đều có thể hủy sau khi phát hành. |
| Gửi email xác nhận | Có thể gửi email sửa đổi/thu hồi thông tin. | Có thể “unsend” email đã đến hộp thư. |
| Ghi dữ liệu trong một transaction DB chưa commit | Rollback qua transaction manager. | Rollback DB tự undo giao dịch HTTP đã hoàn tất. |

**Rollback trong một transaction DB** và **bù trừ xuyên các cổng dịch vụ** là hai cơ chế khác nhau. Với quy trình có kho, thanh toán và vận chuyển, không nên khẳng định `@Transactional` trên một phương thức Java sẽ tự đảo ngược những hiệu ứng từ các API ngoài.

Một nhánh bù trừ thường có các trạng thái trung gian:

```mermaid
flowchart TD
    A[Đơn hợp lệ] --> B[Giữ hàng]
    B -->|Không giữ được| F[Thất bại: chưa có hiệu ứng cần bù]
    B -->|Đã giữ| C[Thu tiền]
    C -->|Bị từ chối chắc chắn| R[Trả lại giữ hàng]
    C -->|Thành công, có payment ID| D[Tạo vận đơn]
    D -->|Thành công| S[Hoàn tất đơn]
    D -->|Thất bại chắc chắn| RF[Hoàn hoặc hủy thanh toán]
    RF --> RL[Trả lại giữ hàng]
    R --> Q{Bù trừ hoàn tất?}
    RL --> Q
    Q -->|Có| X[Đơn thất bại, đã bù trừ]
    Q -->|Không| Y[Cần đối soát hoặc xử lý tiếp]
```

Sơ đồ mô tả **một chính sách được chọn cho bài học**. Hệ thống thực tế có thể dùng saga orchestration, outbox, trạng thái chờ đối soát hoặc một trình tự bù trừ khác tùy yêu cầu.

## 3. Chọn đúng test double cho từng ranh giới

Giả sử một `OrderSaga` phối hợp ba cổng:

```java
interface InventoryPort {
    Reservation reserve(String orderId, String sku, int quantity);
    void release(String reservationId);
}

interface PaymentPort {
    ChargeReceipt charge(String orderId, BigDecimal amount);
    void refund(String paymentId);
}

interface ShippingPort {
    String schedule(String orderId, String sku, int quantity);
}
```

Cần kiểm tra **code điều phối của `OrderSaga`**, không kiểm tra implementation HTTP, database hay cổng thanh toán thật. Vì vậy:

| Thành phần | Cách dùng trong unit test | Điều cần chứng minh |
| --- | --- | --- |
| `OrderSaga` | **Object thật**, không spy và không mock phương thức `place(...)`. | Đúng nhánh thành công/lỗi, tính tiền, bù trừ và thông tin lỗi. |
| `InventoryPort` | Mock cho `reserve`/`release`; fake nếu cần trạng thái kho qua nhiều bước. | Không release nếu chưa reserve; release đúng reservation khi cần. |
| `PaymentPort` | Mock cho `charge`/`refund`. | Không refund khi chưa có charge được xác nhận; refund đúng payment ID. |
| `ShippingPort` | Mock cho `schedule`. | Không lên lịch trước các điều kiện cần; lỗi shipping kích hoạt compensation phù hợp. |
| Trạng thái nghiệp vụ lâu dài | Fake repository hoặc unit test của state machine riêng. | Trạng thái `COMPENSATED`/`RECONCILIATION_REQUIRED` nếu hệ thống có lưu. |
| Adapter giao tiếp ngoài | Integration/contract test riêng. | Refund thực, idempotency, timeout, schema và side effect hạ tầng. |

Một mock `void` bình thường không tạo tác dụng phụ thật, nhưng có ghi invocation để `verify`. **Mockito verify một lời gọi `refund` không chứng minh tiền đã thật sự được hoàn**: đó là điều cần chứng minh ở tầng tích hợp phù hợp.

## 4. Thiết kế bảng kịch bản trước khi viết stubbing

Một kịch bản chỉ có `success`/`failure` là chưa đủ. Với ba bước **reserve → charge → ship**, nên phân chia theo **bước cuối đã thành công**.

| Kịch bản | Reserve | Charge | Ship | Bù trừ kỳ vọng | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Đầu vào sai | Chưa gọi | Chưa gọi | Chưa gọi | Không có. | Lỗi validation. |
| Không giữ được hàng | Thất bại | Chưa gọi | Chưa gọi | Không có reservation để release. | Hết hàng. |
| Thanh toán bị từ chối **chắc chắn** | Thành công | Thất bại | Chưa gọi | Release reservation. | Lỗi ở bước payment. |
| Tạo vận đơn thất bại **chắc chắn** | Thành công | Thành công | Thất bại | Refund payment, release reservation. | Lỗi ở bước shipping, bù trừ đủ. |
| Refund lỗi nhưng release được | Thành công | Thành công | Thất bại | Refund đã thử nhưng lỗi; vẫn release. | Bù trừ **chưa hoàn tất**. |
| Refund và release đều lỗi | Thành công | Thành công | Thất bại | Thử cả hai, ghi nhận cả hai lỗi. | Cần xử lý/đối soát tiếp. |
| Hoàn tất mọi bước | Thành công | Thành công | Thành công | Không bù trừ. | Trả biên nhận thành công. |

Từ bảng này, mỗi test có thể nhận một trách nhiệm rõ. Đặc biệt, **test nhánh payment bị từ chối không cần stub shipping**, và **test đầu vào sai không nên stub bất kỳ cổng nào**. Điều đó giảm stubbing không sử dụng trong `MockitoExtension` với `STRICT_STUBS`.

## 5. Bản đồ trạng thái và thứ tự bù trừ

Mỗi kết quả trung gian cần một ý nghĩa riêng:

```text
NEW
  ├─ validation fail → REJECTED
  └─ reserve OK → RESERVED
        ├─ payment rejected → releasing → COMPENSATED / NEEDS_RECONCILIATION
        └─ charge OK → CHARGED
              ├─ ship OK → COMPLETED
              └─ ship failed → refund → release
                    ├─ cả hai OK → COMPENSATED
                    └─ ít nhất một lỗi → NEEDS_RECONCILIATION
```

Trong ví dụ, thứ tự của hai bù trừ sau lỗi shipping là **refund rồi release**, tức đi theo chiều ngược với các bước đã thành công: reserve trước, charge sau. Đây là lựa chọn minh họa; sản phẩm thật có thể yêu cầu giải phóng hàng trước hoặc xử lý song song, nếu **hợp đồng** và khả năng chịu lỗi cho phép.

Khi **thứ tự là yêu cầu**, `InOrder` giúp kiểm tra. Khi chỉ cần chắc chắn có refund và release mà không cần biết chi tiết thời điểm, hai `verify` độc lập bền hơn khi refactor.

## 6. Ví dụ hoàn chỉnh: Java 17, JUnit 5 và Mockito

Ví dụ dưới đây trình bày một file test tự chứa. Nó dùng `record` (Java 17+), JUnit Jupiter và `mockito-junit-jupiter`. Các giả định đã được thu hẹp để test tập trung vào **điều phối và bù trừ**:

- `PaymentRejectedException` nghĩa là cổng thanh toán **từ chối chắc chắn**, chưa thu tiền. Nó **không** đại diện cho timeout không rõ kết quả.
- `ShippingUnavailableException` nghĩa là vận đơn **chưa được tạo**. Nếu vận chuyển đã tạo vận đơn nhưng phản hồi thất lạc, cần chính sách đối soát khác.
- `charge(...)` thành công trả về một `paymentId` dùng để refund.
- `reserve(...)` thành công trả về một `reservationId` dùng để release.
- Các thao tác `refund` và `release` có thể ném `RuntimeException`. SUT **thử cả hai** khi đã charge rồi nhưng shipping thất bại.
- `WorkflowFailure` giữ **lỗi gốc**, bước thất bại và thông tin bù trừ. Nếu bù trừ lỗi, nó ghi các lỗi thứ cấp trong `getSuppressed()` thay vì nuốt mất chúng.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderSagaTest {

    record Order(
            String id,
            String sku,
            int quantity,
            BigDecimal unitPrice) { }

    record Reservation(String id) { }
    record ChargeReceipt(String id) { }

    record OrderReceipt(
            String orderId, String paymentId, String shipmentId) { }

    enum FailedAt { PAYMENT, SHIPPING }

    static final class OutOfStockException extends RuntimeException {
        OutOfStockException(String message) {
            super(message);
        }
    }

    static final class PaymentRejectedException
            extends RuntimeException {
        PaymentRejectedException(String message) {
            super(message);
        }
    }

    static final class ShippingUnavailableException
            extends RuntimeException {
        ShippingUnavailableException(String message) {
            super(message);
        }
    }

    static final class WorkflowFailure extends RuntimeException {
        private final FailedAt failedAt;
        private final boolean compensationComplete;

        WorkflowFailure(
                FailedAt failedAt,
                boolean compensationComplete,
                Throwable rootCause) {
            super("workflow failed at " + failedAt, rootCause);
            this.failedAt = failedAt;
            this.compensationComplete = compensationComplete;
        }

        FailedAt failedAt() {
            return failedAt;
        }

        boolean compensationComplete() {
            return compensationComplete;
        }
    }

    interface InventoryPort {
        Reservation reserve(
                String orderId, String sku, int quantity);

        void release(String reservationId);
    }

    interface PaymentPort {
        ChargeReceipt charge(String orderId, BigDecimal total);

        void refund(String paymentId);
    }

    interface ShippingPort {
        String schedule(String orderId, String sku, int quantity);
    }

    static final class OrderSaga {
        private final InventoryPort inventory;
        private final PaymentPort payment;
        private final ShippingPort shipping;

        OrderSaga(
                InventoryPort inventory,
                PaymentPort payment,
                ShippingPort shipping) {
            this.inventory = inventory;
            this.payment = payment;
            this.shipping = shipping;
        }

        OrderReceipt place(Order order) {
            validate(order);

            // Đã có reservation thì bước sau mới cần bù trừ.
            Reservation reservation = inventory.reserve(
                    order.id(), order.sku(), order.quantity());

            BigDecimal total = order.unitPrice().multiply(
                    BigDecimal.valueOf(order.quantity()));

            final ChargeReceipt charge;
            try {
                charge = payment.charge(order.id(), total);
            } catch (PaymentRejectedException rejected) {
                // Payment chắc chắn chưa thu thành công:
                // release reservation; KHÔNG refund.
                List<RuntimeException> compensationErrors =
                        new ArrayList<>();

                try {
                    inventory.release(reservation.id());
                } catch (RuntimeException releaseError) {
                    compensationErrors.add(releaseError);
                }

                throw failure(
                        FailedAt.PAYMENT,
                        rejected,
                        compensationErrors);
            }

            try {
                String shipmentId = shipping.schedule(
                        order.id(), order.sku(), order.quantity());

                return new OrderReceipt(
                        order.id(), charge.id(), shipmentId);
            } catch (ShippingUnavailableException shippingFailure) {
                // Đã reserve và đã charge. Thử undo cả hai.
                List<RuntimeException> compensationErrors =
                        new ArrayList<>();

                // Chính sách của ví dụ: hoàn tiền trước.
                try {
                    payment.refund(charge.id());
                } catch (RuntimeException refundError) {
                    compensationErrors.add(refundError);
                }

                // Không được bỏ qua release nếu refund thất bại.
                try {
                    inventory.release(reservation.id());
                } catch (RuntimeException releaseError) {
                    compensationErrors.add(releaseError);
                }

                throw failure(
                        FailedAt.SHIPPING,
                        shippingFailure,
                        compensationErrors);
            }
        }

        private static WorkflowFailure failure(
                FailedAt stage,
                RuntimeException rootCause,
                List<RuntimeException> compensationErrors) {

            WorkflowFailure result = new WorkflowFailure(
                    stage,
                    compensationErrors.isEmpty(),
                    rootCause);

            // Không mất thông tin khi compensation thất bại.
            for (RuntimeException error : compensationErrors) {
                result.addSuppressed(error);
            }
            return result;
        }

        private static void validate(Order order) {
            if (order == null
                    || order.id() == null || order.id().isBlank()
                    || order.sku() == null || order.sku().isBlank()
                    || order.quantity() <= 0
                    || order.unitPrice() == null
                    || order.unitPrice().signum() <= 0) {
                throw new IllegalArgumentException("invalid order");
            }
        }
    }

    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock ShippingPort shipping;

    @Captor ArgumentCaptor<BigDecimal> amountCaptor;

    private OrderSaga sut;

    @BeforeEach
    void setUp() {
        sut = new OrderSaga(inventory, payment, shipping);
    }

    static Order validOrder() {
        return new Order(
                "ORD-71", "BOOK", 2,
                new BigDecimal("125.00"));
    }

    @Test
    void hoan_tat_thanh_cong_khong_can_bu_tru() {
        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenReturn("SHP-71");

        OrderReceipt receipt = sut.place(validOrder());

        // Kết quả của SUT thật là assertion chính.
        assertAll("order receipt",
                () -> assertEquals("ORD-71", receipt.orderId()),
                () -> assertEquals("PAY-71", receipt.paymentId()),
                () -> assertEquals("SHP-71", receipt.shipmentId())
        );

        verify(inventory).reserve("ORD-71", "BOOK", 2);
        verify(payment).charge(
                eq("ORD-71"), amountCaptor.capture());

        assertEquals(
                new BigDecimal("250.00"), amountCaptor.getValue());

        verify(shipping).schedule("ORD-71", "BOOK", 2);

        // Thành công thì không hoàn tác giao dịch.
        verify(payment, never()).refund(anyString());
        verify(inventory, never()).release(anyString());
    }

    @Test
    void dau_vao_sai_khong_duoc_goi_cong_ngoai() {
        Order invalid = new Order(
                "ORD-71", "BOOK", 0,
                new BigDecimal("125.00"));

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.place(invalid));

        assertEquals("invalid order", error.getMessage());
        verifyNoInteractions(inventory, payment, shipping);
    }

    @Test
    void het_hang_khong_thanh_toan_va_khong_bu_tru() {
        OutOfStockException outOfStock =
                new OutOfStockException("not enough stock");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenThrow(outOfStock);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.place(validOrder()));

        assertSame(outOfStock, error);
        verify(inventory).reserve("ORD-71", "BOOK", 2);

        // Không có Reservation để release.
        verify(inventory, never()).release(anyString());

        // Không có thành công trung gian nào về payment/shipping.
        verifyNoInteractions(payment, shipping);
    }

    @Test
    void payment_bi_tu_choi_chi_release_khong_refund() {
        PaymentRejectedException rejection =
                new PaymentRejectedException("declined");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenThrow(rejection);

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("payment rejected",
                () -> assertEquals(
                        FailedAt.PAYMENT, failure.failedAt()),
                () -> assertTrue(failure.compensationComplete()),
                () -> assertSame(
                        rejection, failure.getCause()),
                () -> assertEquals(
                        0, failure.getSuppressed().length)
        );

        verify(inventory).release("RSV-71");

        // Không có payment ID đã xác nhận để hoàn tiền.
        verify(payment, never()).refund(anyString());
        verifyNoInteractions(shipping);
    }

    @Test
    void ship_that_bai_phai_refund_roi_release() {
        ShippingUnavailableException shipFailure =
                new ShippingUnavailableException("no carrier");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenThrow(shipFailure);

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("shipping failure",
                () -> assertEquals(
                        FailedAt.SHIPPING, failure.failedAt()),
                () -> assertTrue(failure.compensationComplete()),
                () -> assertSame(
                        shipFailure, failure.getCause()),
                () -> assertEquals(
                        0, failure.getSuppressed().length)
        );

        // Chỉ khóa thứ tự vì đây là hợp đồng minh họa.
        InOrder sequence =
                inOrder(inventory, payment, shipping);

        sequence.verify(inventory)
                .reserve("ORD-71", "BOOK", 2);
        sequence.verify(payment).charge(
                "ORD-71", new BigDecimal("250.00"));
        sequence.verify(shipping)
                .schedule("ORD-71", "BOOK", 2);
        sequence.verify(payment).refund("PAY-71");
        sequence.verify(inventory).release("RSV-71");
    }

    @Test
    void refund_loi_nhung_van_phai_release() {
        ShippingUnavailableException shipFailure =
                new ShippingUnavailableException("no carrier");
        IllegalStateException refundFailure =
                new IllegalStateException("refund unavailable");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenThrow(shipFailure);

        // refund là void nên dùng doThrow(...).when(...).
        doThrow(refundFailure).when(payment).refund("PAY-71");

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("compensation incomplete",
                () -> assertEquals(
                        FailedAt.SHIPPING, failure.failedAt()),
                () -> assertFalse(failure.compensationComplete()),
                () -> assertSame(
                        shipFailure, failure.getCause()),
                () -> assertEquals(
                        1, failure.getSuppressed().length),
                () -> assertSame(
                        refundFailure, failure.getSuppressed()[0])
        );

        // Điều kiện cốt lõi: lỗi refund không chặn release.
        verify(payment).refund("PAY-71");
        verify(inventory).release("RSV-71");
    }

    @Test
    void hai_bu_tru_deu_loi_phai_ghi_nhan_ca_hai() {
        ShippingUnavailableException shipFailure =
                new ShippingUnavailableException("no carrier");
        IllegalStateException refundFailure =
                new IllegalStateException("refund unavailable");
        IllegalStateException releaseFailure =
                new IllegalStateException("inventory unavailable");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenThrow(shipFailure);

        doThrow(refundFailure).when(payment).refund("PAY-71");
        doThrow(releaseFailure).when(inventory)
                .release("RSV-71");

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("two compensation failures",
                () -> assertFalse(failure.compensationComplete()),
                () -> assertSame(
                        shipFailure, failure.getCause()),
                () -> assertEquals(
                        2, failure.getSuppressed().length),
                () -> assertSame(
                        refundFailure, failure.getSuppressed()[0]),
                () -> assertSame(
                        releaseFailure, failure.getSuppressed()[1])
        );

        // Cả hai đã được thử, không bị lỗi đầu tiên chặn mất.
        verify(payment).refund("PAY-71");
        verify(inventory).release("RSV-71");
    }
}
```

### Vì sao đây là unit test đúng mục tiêu?

- **`OrderSaga` là code thật** được gọi ở mọi test: validation, phép nhân tiền, các nhánh ngoại lệ và orchestration đều chạy thật.
- Các cổng không thực hiện I/O. Mock `InventoryPort`, `PaymentPort`, `ShippingPort` chỉ trả dữ liệu hoặc ném lỗi có chủ đích.
- `assertAll` kiểm tra **nhiều thuộc tính có ý nghĩa của kết quả hoặc lỗi**, còn `verify` xác nhận hiệu ứng bên ngoài.
- `ArgumentCaptor<BigDecimal>` kiểm tra **số tiền thật sự do SUT tính và truyền đi**, thay vì chỉ verify `any(BigDecimal.class)`.
- `InOrder` được dùng ở **nhánh có yêu cầu thứ tự bù trừ**, không áp dụng máy móc cho mọi test.
- `doThrow` phù hợp với `void refund(...)` và `void release(...)` để mô phỏng lỗi hạ tầng.
- `verifyNoInteractions` khẳng định **không có hiệu ứng qua các cổng bị cấm** ở nhánh lỗi sớm.
- Không cần `reset(mock)`, `lenient()` hay stubbing toàn bộ cổng trong `@BeforeEach`.

### Giới hạn có chủ đích của mã ví dụ

`WorkflowFailure.compensationComplete()` ở đây nói rằng **các lời gọi bù trừ mô phỏng không ném lỗi**. Nó **không chứng minh một refund thực đã được hoàn tất về mặt tài chính**, không xác nhận tính nhất quán liên hệ thống và không thay thế một bản ghi trạng thái bền vững.

Mã ví dụ bắt **`PaymentRejectedException` và `ShippingUnavailableException` đại diện cho thất bại chắc chắn**. Những lỗi không rõ hậu quả như timeout sau khi request đã được gửi không được coi là giống hai loại này. Ngoài ra, các cổng đang trả record ID hợp lệ khi thành công; trong hệ thống thật cần xử lý kết quả thiếu ID, dữ liệu trả về `null` hoặc phản hồi không hợp lệ theo hợp đồng adapter.

## 7. Kiểm thử “không bù trừ khi chưa có gì để bù”

Một lỗi nghiệp vụ điển hình là gọi refund hoặc release dù bước tương ứng chưa thành công.

### 7.1. Validation thất bại

```java
IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> sut.place(new Order(
                "ORD-71", "BOOK", 0,
                new BigDecimal("125.00"))));

verifyNoInteractions(inventory, payment, shipping);
```

Đây là hợp đồng **không tạo bất kỳ hiệu ứng nào** cho input sai. Nếu SUT vô tình reserve trước khi validate, test sẽ thất bại, ngay cả khi exception cuối cùng vẫn đúng loại.

### 7.2. Giữ hàng thất bại

```java
when(inventory.reserve("ORD-71", "BOOK", 2))
        .thenThrow(new OutOfStockException("not enough stock"));

assertThrows(
        OutOfStockException.class,
        () -> sut.place(validOrder()));

verify(inventory, never()).release(anyString());
verifyNoInteractions(payment, shipping);
```

Vì `reserve` bị từ chối chắc chắn, không có reservation ID để release. Ngược lại, nếu một API có thể **giữ hàng thành công nhưng trả lỗi do mất phản hồi**, tình huống đó cần cách đối soát khác. Không dùng giả định “đã ném exception thì chắc chắn không có side effect”.

### 7.3. Thanh toán bị từ chối chắc chắn

```java
when(payment.charge(eq("ORD-71"), any(BigDecimal.class)))
        .thenThrow(new PaymentRejectedException("declined"));
```

Trong ví dụ, test vẫn cần **release reservation** nhưng không refund vì chưa có payment ID. Nếu cổng trả về trạng thái “pending” hoặc “unknown”, không được dùng kịch bản chắc chắn bị từ chối để kết luận hành vi refund đúng.

## 8. Phân biệt lỗi gốc và lỗi khi bù trừ

Một anti-pattern dễ gây mất dữ liệu:

```java
try {
    payment.refund(charge.id());
} catch (RuntimeException error) {
    throw error; // Làm mất bối cảnh lỗi shipping và bỏ qua release.
}
```

Trong một quy trình bù trừ, **lỗi thứ cấp không nên che lấp lỗi nguyên thủy**. Nếu refund lỗi và release cũng lỗi, phải có cách giữ cả hai để người vận hành biết bước nào còn dang dở.

Ở ví dụ chính:

```java
WorkflowFailure failure = assertThrows(
        WorkflowFailure.class,
        () -> sut.place(validOrder()));

assertSame(originalShippingFailure, failure.getCause());
assertFalse(failure.compensationComplete());

Throwable[] compensationErrors = failure.getSuppressed();
assertEquals(2, compensationErrors.length);
```

Các biến `originalShippingFailure` và dữ liệu stub trong đoạn này được hiểu như ở test `hai_bu_tru_deu_loi_phai_ghi_nhan_ca_hai`.

### Cần giữ những thông tin nào khi sản xuất thật?

| Thông tin | Vì sao quan trọng |
| --- | --- |
| `orderId` và correlation/request ID | Đối chiếu mọi bước trong một quy trình. |
| `reservationId` | Biết chính xác reservation cần release hoặc tra cứu. |
| `paymentId` | Biết đúng giao dịch cần refund, tránh hoàn nhầm. |
| Bước thất bại đầu tiên và nguyên nhân | Phân biệt lỗi nghiệp vụ với lỗi kết nối. |
| Những bù trừ đã được yêu cầu | Biết đã thử refund/release hay chưa. |
| Kết quả xác nhận của từng bù trừ | Không coi “đã gọi” là “đã hoàn tất”. |
| Trạng thái cần đối soát | Tránh công bố đơn thất bại an toàn khi còn tiền/hàng chưa xử lý xong. |

Trong hệ thống thực, những thông tin này thường cần được **lưu bền vững**, không chỉ nằm trong exception của một request HTTP. Unit test orchestration chỉ bảo vệ logic tạo thông tin; integration test hoặc test workflow cần kiểm tra dữ liệu được lưu và có thể tiếp tục xử lý.

## 9. `InOrder`: khóa thứ tự chỉ khi nó là hợp đồng

Ví dụ đã chọn trình tự bù trừ ngược: **refund trước, release sau**.

```java
InOrder ordered = inOrder(inventory, payment, shipping);

ordered.verify(inventory)
        .reserve("ORD-71", "BOOK", 2);
ordered.verify(payment)
        .charge("ORD-71", new BigDecimal("250.00"));
ordered.verify(shipping)
        .schedule("ORD-71", "BOOK", 2);
ordered.verify(payment).refund("PAY-71");
ordered.verify(inventory).release("RSV-71");
```

`InOrder` chỉ nên bảo vệ những bước có ràng buộc **trình tự thật sự**: không charge trước khi reserve thành công, không refund trước khi có payment ID, và chính sách undo theo thứ tự nhất định nếu đó là yêu cầu.

Nếu quy trình cho phép hai bù trừ chạy độc lập hoặc song song, verification theo thứ tự sẽ tạo test giòn. Khi đó dùng:

```java
verify(payment).refund("PAY-71");
verify(inventory).release("RSV-71");
```

và assert trạng thái/hành vi thích hợp. Tránh `verifyNoMoreInteractions(...)` trên tất cả mock trừ khi mọi invocation thừa thật sự là vi phạm hợp đồng.

### `InOrder` cũng không chứng minh bù trừ hoàn tất ngoài hệ thống

Nó xác nhận **thứ tự invocation được Mockito ghi nhận**, không xác nhận refund đã settle hay inventory đã cập nhật trên DB. Để chứng minh trạng thái ngoài thực sự, cần integration test/contract test phù hợp, hoặc test trạng thái được ghi trong một fake/state store minh bạch.

## 10. `ArgumentCaptor`: bù trừ đúng ID, không chỉ “đã gọi”

Một verification quá rộng:

```java
verify(payment).refund(anyString());
verify(inventory).release(anyString());
```

chỉ chứng minh SUT đã gọi hai method với các chuỗi không `null`, chưa chứng minh đúng đối tượng cần bù trừ.

Với ID đơn giản, verify literal:

```java
verify(payment).refund("PAY-71");
verify(inventory).release("RSV-71");
```

Nếu ID được tạo động hoặc là một DTO nhiều trường, dùng captor:

```java
ArgumentCaptor<String> refundId =
        ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> releaseId =
        ArgumentCaptor.forClass(String.class);

verify(payment).refund(refundId.capture());
verify(inventory).release(releaseId.capture());

assertAll("compensation targets",
        () -> assertEquals("PAY-71", refundId.getValue()),
        () -> assertEquals("RSV-71", releaseId.getValue())
);
```

Khi cần kiểm tra giá tiền `BigDecimal` hay request có nhiều field, captor đặc biệt hữu ích. Với một ID cố định, `verify(mock).method("ID")` thường gọn hơn. Dùng captor để **đọc đối số thật sự từ invocation đã xảy ra**, không phải dùng để tạo stub hoặc bỏ qua mismatch.

### Captor không chứng minh cùng một tác vụ chỉ chạy một lần trong mọi lần retry

`verify(payment).refund("PAY-71")` mặc định kiểm tra một invocation khớp **trong một test execution**. Nó không bảo đảm hệ thống phân tán có thể xử lý event lặp, queue retry hoặc request gửi lại ở lần chạy sau. Với yêu cầu idempotency, cần thiết kế **idempotency key**, ledger trạng thái hoặc thao tác API idempotent, rồi kiểm tra cả các lần gọi lặp.

## 11. Thất bại của compensation cũng là một kịch bản nghiệp vụ

Giả sử shipping thất bại và refund tiếp tục ném exception:

```java
doThrow(new IllegalStateException("refund unavailable"))
        .when(payment).refund("PAY-71");
```

Nếu code orchestration viết:

```java
payment.refund(charge.id());
inventory.release(reservation.id());
```

thì lời gọi `inventory.release(...)` **sẽ không xảy ra** khi refund ném lỗi. Nhánh này có nguy cơ giữ hàng mãi dù refund đã thất bại.

Ví dụ chính chủ động:

```java
try {
    payment.refund(charge.id());
} catch (RuntimeException refundError) {
    compensationErrors.add(refundError);
}

try {
    inventory.release(reservation.id());
} catch (RuntimeException releaseError) {
    compensationErrors.add(releaseError);
}
```

Vì hai khối `try` tách nhau, **thất bại refund không cản release**. Test phải kiểm tra:

1. Ngoại lệ trả về ghi nhận **bước gốc SHIPPING**.
2. `compensationComplete() == false`, không tuyên bố bù trừ an toàn.
3. `getCause()` vẫn là lỗi shipping.
4. `getSuppressed()` chứa lỗi refund (và có thể cả lỗi release).
5. `verify(inventory).release("RSV-71")` xác nhận thao tác release vẫn được thử.

**Không được nuốt lỗi compensation rồi trả thành công.** Nếu cần tránh ném exception tới caller, một kết quả kiểu `NEEDS_RECONCILIATION` kèm các tham chiếu giao dịch cũng có thể phù hợp; quan trọng là trạng thái **không đánh lừa** caller rằng mọi bước đã hoàn tất.

## 12. Thành công một phần ở **batch độc lập** khác Saga bù trừ

Một batch xử lý nhiều mục có thể được thiết kế để **tiếp tục sau lỗi của một mục**, và **giữ nguyên các mục đã thành công**.

Giả sử API có dạng:

```java
interface ItemWriter {
    void write(String sku);
}

record ItemResult(
        String sku, boolean accepted, String errorCode) { }

static final class ItemRejectedException extends RuntimeException {
    ItemRejectedException(String message) {
        super(message);
    }
}

static final class BatchImporter {
    private final ItemWriter writer;

    BatchImporter(ItemWriter writer) {
        this.writer = writer;
    }

    List<ItemResult> importItems(List<String> skus) {
        List<ItemResult> results = new ArrayList<>();

        for (String sku : skus) {
            try {
                writer.write(sku);
                results.add(new ItemResult(sku, true, null));
            } catch (ItemRejectedException rejected) {
                results.add(new ItemResult(
                        sku, false, rejected.getMessage()));
            }
        }
        return List.copyOf(results);
    }
}
```

Snippet dùng `java.util.List` và `java.util.ArrayList`. Nó giả định chỉ `ItemRejectedException` là lỗi có thể tiếp tục; các lỗi kỹ thuật không xác định khác **không bị bắt**. Hợp đồng nói rõ một mục bị từ chối **không hủy các mục đã xử lý thành công**.

Một test JUnit 5 + Mockito cho hành vi này:

```java
ItemWriter writer = mock(ItemWriter.class);
BatchImporter sut = new BatchImporter(writer);

doThrow(new ItemRejectedException("INVALID_SKU"))
        .when(writer).write("PEN");

List<ItemResult> results = sut.importItems(
        List.of("BOOK", "PEN", "ERASER"));

assertEquals(List.of(
        new ItemResult("BOOK", true, null),
        new ItemResult("PEN", false, "INVALID_SKU"),
        new ItemResult("ERASER", true, null)
), results);

verify(writer).write("BOOK");
verify(writer).write("PEN");
verify(writer).write("ERASER");
```

Dữ liệu kết quả chứng minh **mục đầu và mục cuối được chấp nhận, mục giữa bị từ chối**, không phải chỉ test số lần gọi. Mockito verification cho biết cả ba yêu cầu đã được gửi đến writer theo hợp đồng. Ví dụ này không có `refund` hay `release` bởi chính sách batch cho phép thành công một phần.

### Bảng phân biệt hai chính sách

| Tiêu chí | Saga đặt hàng | Batch nhiều mục độc lập |
| --- | --- | --- |
| Đơn vị thành công | Toàn quy trình đặt một đơn. | Từng mục trong danh sách. |
| Khi một bước sau thất bại | Có thể phải bù trừ các bước trước. | Có thể tiếp tục mục khác và giữ mục đã thành công. |
| Kết quả công khai | Biên nhận, lỗi có trạng thái compensation. | Danh sách `ItemResult` hoặc báo cáo từng mục. |
| Dùng Mockito để kiểm tra | Refund/release đúng ID, không có hiệu ứng bị cấm. | Các mục tiếp tục được xử lý, lỗi từng mục được phản ánh. |
| Rủi ro nếu test sai | Refund thiếu, giữ hàng treo, báo trạng thái sai. | Mất kết quả thành công, dừng batch sớm hoặc báo sai số mục. |

Không tự động thêm bù trừ trong batch chỉ vì một mục thất bại. **Chính sách nghiệp vụ** quyết định mức độ all-or-nothing.

## 13. Bẫy: timeout thanh toán không đồng nghĩa từ chối thanh toán

Một vấn đề thực tế quan trọng: cổng thanh toán có thể nhận yêu cầu `charge`, thực hiện giao dịch rồi **mất kết nối trước khi trả về payment ID**. Nếu SUT thấy timeout và giả định “chưa thanh toán”, nó có thể release hàng trong khi tiền vẫn bị giữ.

Phân biệt:

- **Definitive failure:** cổng xác nhận giao dịch không xảy ra (`PaymentRejectedException` trong ví dụ).
- **Definitive success:** cổng xác nhận đã thu và trả payment ID.
- **Unknown outcome:** timeout, mất phản hồi hoặc trạng thái pending không đủ chứng minh thành công hay thất bại.

| Kết quả charge | Có thể refund ngay? | Cách xử lý thích hợp |
| --- | --- | --- |
| Bị từ chối chắc chắn, không có charge | Không có giao dịch để refund. | Release reservation. |
| Thành công và có payment ID | Có thể thực hiện refund theo API. | Refund đúng ID nếu bước tiếp thất bại. |
| Kết quả chưa xác định | **Không thể suy luận chỉ từ exception.** | Tra trạng thái theo idempotency key, lưu pending, đối soát và retry có kiểm soát. |

Một unit test tốt nên kiểm tra **nhánh unknown outcome** nếu hệ thống thật có loại phản hồi này. Nhưng phải thiết kế state và API cho nó; không ép `PaymentRejectedException` của ví dụ trở thành “mọi lỗi thanh toán đều bị từ chối”.

### Idempotency quan trọng hơn số lượng `verify` trong một lượt

Giả sử yêu cầu refund đã được xử lý nhưng phản hồi thất lạc. Nếu retry gửi thêm refund khác, có thể tạo vấn đề tùy API. Một giải pháp thường cần:

- Idempotency key ổn định cho mỗi thao tác charge/refund/release.
- Bản ghi bền vững theo dõi lần gọi và kết quả.
- API cho phép tra cứu trạng thái hoặc bảo đảm operation lặp không nhân đôi tác dụng.
- Chính sách retry/backoff và giới hạn số lần.
- Cơ chế đối soát/reconciliation nếu kết quả vẫn chưa rõ.

Test unit có thể verify **đã dùng cùng idempotency key cho các lần retry** hoặc fake ledger không tạo hai bản ghi. Integration/contract test phải chứng minh hành vi thực với adapter/gateway. `times(1)` trong một method không tự mang lại exactly-once processing xuyên hệ thống.

## 14. Khi nào nên dùng fake có trạng thái?

Nếu hệ thống có `OrderRepository` lưu trạng thái `RESERVED`, `CHARGED`, `COMPENSATED`, `NEEDS_RECONCILIATION`, một fake trong bộ nhớ có thể giúp assert trạng thái **cuối** thay vì verify tất cả lời gọi `save(...)`.

Ví dụ interface và fake tối giản:

```java
enum OrderStatus {
    NEW, RESERVED, CHARGED,
    COMPLETED, COMPENSATED, NEEDS_RECONCILIATION
}

interface OrderStatusStore {
    void put(String orderId, OrderStatus status);
    OrderStatus get(String orderId);
}

final class InMemoryOrderStatusStore implements OrderStatusStore {
    private final Map<String, OrderStatus> states =
            new HashMap<>();

    @Override
    public void put(String orderId, OrderStatus status) {
        states.put(orderId, status);
    }

    @Override
    public OrderStatus get(String orderId) {
        return states.get(orderId);
    }
}
```

Cần import `java.util.Map` và `java.util.HashMap`. Đây là **lựa chọn thiết kế mở rộng**, không phải một dependency đã có trong `OrderSaga` hoàn chỉnh ở mục 6. Nếu SUT thực sự sử dụng `OrderStatusStore`, test có thể tạo fake mới cho mỗi ca và kiểm tra:

```java
assertEquals(
        OrderStatus.NEEDS_RECONCILIATION,
        store.get("ORD-71"));
```

**Đừng đặt logic quyết định trạng thái nghiệp vụ vào fake** thay cho SUT: fake chỉ cất và đọc trạng thái. Chính SUT phải quyết định khi nào chuyển sang `COMPENSATED` hay `NEEDS_RECONCILIATION`.

Fake `HashMap` không có giao dịch, khóa hoặc độ bền thực. Nếu trạng thái workflow phải tồn tại sau restart, cần integration test với repository thật và các chiến lược bền vững phù hợp.

## 15. Stubbing và strictness theo từng kịch bản

Một test validation không gọi dependency:

```java
@Test
void invalid_input_does_not_call_ports() {
    assertThrows(IllegalArgumentException.class,
            () -> sut.place(invalidOrder));

    verifyNoInteractions(inventory, payment, shipping);
}
```

Nên tránh đặt stubbing cho reserve, charge và shipping vào `@BeforeEach`. Với `MockitoExtension` và `Strictness.STRICT_STUBS`, stub không sử dụng có thể gây `UnnecessaryStubbingException`. Stubbing cục bộ theo nhánh giúp test chính xác và thông báo lỗi dễ hiểu.

### `thenThrow`, `doThrow` và `Answer`

| Công cụ | Dùng khi | Ví dụ |
| --- | --- | --- |
| `when(mock.method()).thenReturn(value)` | Method có giá trị trả về, muốn thành công. | `reserve(...)` trả `Reservation`. |
| `when(mock.method()).thenThrow(error)` | Method có giá trị trả về, muốn thất bại. | `schedule(...)` ném lỗi chắc chắn. |
| `doThrow(error).when(mock).voidMethod(...)` | Method `void` cần mô phỏng lỗi. | `refund(paymentId)` ném lỗi. |
| `thenAnswer(invocation -> ...)` | Phản hồi cần dựa vào đối số và vẫn nhỏ, rõ ràng. | Gateway stub trả mã được tạo từ order ID. |
| Fake có state | Phụ thuộc cần duy trì trạng thái nhất quán qua nhiều lời gọi. | `OrderStatusStore` hoặc kho đơn giản. |

Đừng tạo cả một state machine refund/release trong nhiều `Answer` nếu đang muốn kiểm tra chính **state machine của SUT**. Nó có thể tạo hai bản sao nghiệp vụ cùng sai mà test vẫn pass.

### Matcher phải đủ chặt

```java
verify(payment).refund("PAY-71");
```

thường tốt hơn:

```java
verify(payment).refund(anyString());
```

nếu mục tiêu là bảo đảm refund đúng transaction. Tương tự, `verify(inventory).release("RSV-71")` bảo vệ đúng reservation. `anyString()` không nên dùng chỉ để “không gặp mismatch”.

Đối với `BigDecimal`, `equals` xét cả scale. Nếu yêu cầu chỉ so sánh **giá trị số học**, có thể dùng `argThat(amount -> amount != null && amount.compareTo(expected) == 0)` thay cho `eq(expected)`; nếu scale là phần hợp đồng tiền tệ, giữ matcher chính xác.

## 16. Các anti-pattern và những false positive nguy hiểm

### 16.1. Mock chính phương thức điều phối

```java
OrderSaga sut = mock(OrderSaga.class);

// Nếu stub place() rồi assert giá trị đó,
// code reserve/charge/compensation thật sẽ không chạy.
```

Test cần bảo vệ điều phối thì **phải gọi SUT thật**, không stub `place(...)`.

### 16.2. Chỉ bắt exception, không kiểm tra compensation

```java
assertThrows(WorkflowFailure.class,
        () -> sut.place(validOrder()));
```

Dòng trên chưa biết **refund/release có xảy ra không** và lỗi bù trừ có bị nuốt mất không. Bổ sung assertion trên metadata lỗi và verify đúng các cổng cần thiết.

### 16.3. Luôn gọi refund trong mọi nhánh lỗi

Nếu payment chưa thành công hoặc không có payment ID, refund có thể vô nghĩa hoặc nguy hiểm. Test nhánh payment rejected nên xác nhận `never().refund(...)`.

### 16.4. Thất bại bù trừ đầu tiên chặn bù trừ tiếp theo

Nếu refund lỗi mà release không được gọi, trạng thái có thể xấu hơn. Khi hợp đồng yêu cầu **best effort ở cả hai**, test cần xác nhận **cả hai đều đã được thử** ngay cả khi cái trước lỗi.

### 16.5. Che lỗi gốc bằng exception của refund

Lỗi gốc là shipping failure; refund failure là thông tin bổ sung. Khi chỉ ném refund exception, caller có thể không biết vì sao saga đi vào compensation. Giữ cause gốc và ghi lỗi thứ cấp hoặc trả kết quả có cấu trúc.

### 16.6. Đồng nhất “đã gọi refund” với “tiền đã được hoàn”

Mockito chỉ lưu tương tác. Việc gateway ghi nhận refund, settle hay eventual consistency cần kiểm tra ngoài unit test orchestration.

### 16.7. Thêm `verifyNoMoreInteractions` ở khắp nơi

Làm test dễ gãy nếu SUT thêm tracing, audit hoặc một lời gọi hợp lệ. Chỉ kiểm tra tương tác thật sự được phép/bị cấm.

### 16.8. Quên idempotency khi retry

Một request có thể được xử lý hai lần bởi queue, worker restart hoặc timeout. Nếu bù trừ không idempotent, một test đơn lẻ thành công không bảo đảm an toàn. Thiết kế và test thêm retry/idempotency theo hợp đồng.

### 16.9. Giả định mọi lỗi Java là một loại nghiệp vụ

Một `NullPointerException` do bug không đương nhiên là “payment rejected”. Code ví dụ bắt exception có ý nghĩa chắc chắn. Cách xử lý lỗi bất ngờ, timeout và dữ liệu thiếu cần chiến lược rõ ràng, không ép mọi `RuntimeException` vào cùng một nhánh bù trừ.

### 16.10. Chỉ test toàn lô thành công hoặc toàn lô lỗi

Với batch cho phép partial success, thiếu kịch bản **thành công – thất bại – thành công** có thể bỏ lọt bug dừng xử lý quá sớm hoặc làm mất kết quả đã thành công.

## 17. Quy trình thiết kế test theo ma trận hiệu ứng

Áp dụng cho một quy trình nhiều bước:

1. **Liệt kê từng hiệu ứng ngoài**: reserve, charge, schedule, refund, release.
2. **Xác định điểm cam kết thành công** của mỗi hiệu ứng và dữ liệu chứng minh: reservation ID, payment ID, shipment ID.
3. **Đánh dấu điểm thất bại chắc chắn** và tình huống kết quả chưa biết.
4. **Quy định bù trừ tương ứng** khi đã có hiệu ứng thành công và bước sau thất bại.
5. **Xác định thứ tự bù trừ có bắt buộc không**; chỉ dùng `InOrder` khi có.
6. **Thiết kế kết quả/lỗi có cấu trúc**: thành công, thất bại đã bù trừ, bù trừ chưa hoàn tất, cần đối soát.
7. **Tạo SUT thật và mock/fake ranh giới phụ thuộc**; không mock chính state machine.
8. **Stub tối thiểu theo một hàng trong ma trận**, không chuẩn bị thừa các nhánh khác.
9. **Gọi API công khai**, assert đầu ra hoặc exception và metadata lỗi.
10. **Verify các tương tác bắt buộc và bị cấm**, đặc biệt refund/release đúng ID.
11. **Đưa lỗi vào từng thao tác bù trừ**, để chắc chắn lỗi refund không cản release và lỗi thứ cấp được ghi lại.
12. **Kiểm tra retry, idempotency và dữ liệu tồn tại lâu dài** ở tầng phù hợp nếu workflow chạy phân tán.
13. **Đánh giá độ giòn của test**: bỏ verification helper, giữ những bảo đảm nghiệp vụ.
14. **Tách unit test orchestration khỏi integration/contract test gateway**, vì mỗi tầng chứng minh điều khác nhau.

## 18. Bài tập thực hành

### Bài tập 1: Hủy reservation khi payment bị từ chối

Thêm test cho `PaymentRejectedException`. Assert:

- `failedAt() == PAYMENT`.
- `compensationComplete() == true` nếu release không lỗi.
- `release("RSV-71")` được gọi.
- `refund(...)` không gọi, `shipping` không có tương tác.

Giải thích vì sao không có payment ID thành công để refund.

### Bài tập 2: Hai lỗi bù trừ độc lập

Cho `refund("PAY-71")` và `release("RSV-71")` cùng ném lỗi. Test cần chứng minh:

- SUT đã **thử cả hai thao tác**.
- Cause gốc vẫn là `ShippingUnavailableException`.
- Hai lỗi thứ cấp được lưu, không bị bỏ mất.
- Kết quả **không được đánh dấu bù trừ hoàn tất**.

### Bài tập 3: Batch cho phép thành công một phần

Với danh sách `["BOOK", "PEN", "ERASER"]`, cấu hình writer từ chối `"PEN"`. Assert:

- Hai mục được chấp nhận.
- Một mục bị từ chối với mã lỗi.
- Mục `"ERASER"` vẫn được xử lý sau lỗi `"PEN"`.
- Không tự rollback `"BOOK"` nếu yêu cầu cho phép partial success.

### Bài tập 4: Kết quả charge chưa xác định

Thiết kế thêm loại kết quả `PENDING_RECONCILIATION` cho cổng payment timeout. Không giả định đã charge hoặc chưa charge. Xác định:

- Cần idempotency key nào?
- Có cần kho giữ reservation tới khi đối soát không?
- Khi nào được phép refund/release?
- Trạng thái nào cần ghi bền vững?
- Đâu là unit test orchestration, đâu là integration test?

Đây là bài tập thiết kế **mở**, không có một chính sách đúng cho mọi nhà cung cấp thanh toán.

## 19. Câu hỏi tự kiểm tra

**1. Một đơn hàng đã giữ hàng và thu tiền, nhưng tạo vận đơn thất bại. Đây có phải thành công toàn phần không?**  
Không. Đây là **thành công một phần**; quy trình cần bù trừ hoặc đưa vào trạng thái xử lý tiếp theo đúng hợp đồng.

**2. Sau khi `refund` thất bại, có nên bỏ luôn `release`?**  
Không nếu chính sách yêu cầu thử bù trừ cả hai. Viết các khối bắt lỗi riêng để refund thất bại không ngăn release.

**3. Vì sao `verify(payment).refund(anyString())` yếu hơn `verify(payment).refund("PAY-71")`?**  
Nó chỉ xác nhận có một refund với ID không null, chưa chứng minh hoàn đúng giao dịch đã charge.

**4. `InOrder` có cần xuất hiện trong mọi test Saga không?**  
Không. Chỉ dùng khi thứ tự tương tác là một phần hợp đồng. Nếu hai compensation được phép độc lập, `verify` riêng thường bền hơn.

**5. `verifyNoInteractions(payment, shipping)` có phù hợp khi reserve thất bại chắc chắn không?**  
Có, nếu chưa có reservation và hợp đồng yêu cầu dừng trước payment/shipping.

**6. Có nên refund khi payment trả timeout mà không có payment ID không?**  
Không thể quyết định chỉ dựa vào timeout. Cần chính sách xác nhận kết quả, idempotency key và đối soát.

**7. Vì sao không nên chỉ assert `WorkflowFailure` đã được ném?**  
Vì nó không chứng minh bù trừ đúng hoặc không bỏ sót hiệu ứng bị cấm. Cần thêm assertion trạng thái lỗi và verification phù hợp.

**8. Khi mọi lời gọi bù trừ mock không ném exception, có thể khẳng định tiền thực đã hoàn không?**  
Không. Mockito chỉ mô phỏng và ghi nhận invocation. Hành vi gateway thật cần test khác.

**9. `ArgumentCaptor` giúp gì trong nhánh bù trừ?**  
Cho phép đọc payment ID, reservation ID hoặc DTO thực tế được SUT truyền sang cổng, rồi assert đúng đối tượng phải bù trừ.

**10. Sự khác biệt giữa Saga partial success và batch partial success là gì?**  
Saga thường cần đưa toàn quy trình về trạng thái nhất quán bằng compensation; batch độc lập có thể giữ các mục thành công và trả kết quả riêng từng mục.

**11. Nếu `@BeforeEach` luôn stub tất cả cổng, vấn đề gì có thể xảy ra?**  
Những nhánh validation hoặc lỗi sớm không dùng nhiều stub; `STRICT_STUBS` có thể cảnh báo stub thừa. Nên stub cục bộ theo kịch bản.

**12. Vì sao một lỗi refund phải được giữ cùng lỗi shipping gốc?**  
Vì caller và hệ thống vận hành cần biết vừa **lý do quy trình thất bại** vừa **bước bù trừ đang gặp lỗi**. Nuốt hoặc thay mất lỗi gốc khiến đối soát khó khăn.

**13. Có thể dùng fake repository kiểm tra trạng thái `NEEDS_RECONCILIATION` không?**  
Có nếu SUT thật quyết định và ghi trạng thái qua interface đó. Fake chỉ lưu và đọc state, không tự thực hiện thay logic nghiệp vụ.

**14. `times(1)` có đảm bảo refund chỉ xảy ra một lần trong hệ thống phân tán không?**  
Không. Nó chỉ xác nhận invocation trong phạm vi test. Cần idempotency, lưu trạng thái và test retry/replay phù hợp.

**15. Mức kiểm thử nào nên dùng để xác nhận refund thật và transaction database?**  
Integration/contract test với adapter, gateway và dữ liệu được kiểm soát; unit test Mockito tập trung vào điều phối và lựa chọn tương tác đúng.

**Kết luận:** Kiểm thử thành công một phần không chỉ là tạo một exception rồi `verify` vài lời gọi. Cần **xác định bước nào thật sự thành công**, **tác dụng phụ nào phải được bù trừ**, **lỗi bù trừ được công bố ra sao**, và **trạng thái nào đòi hỏi đối soát**. Dùng JUnit assertion để bảo vệ kết quả của **SUT thật**, Mockito mock/spy/fake theo đúng ranh giới, `ArgumentCaptor` để kiểm tra đúng dữ liệu và `InOrder` chỉ khi trình tự là hợp đồng. Với batch độc lập, đừng bù trừ thành công hợp lệ một cách máy móc; với Saga xuyên dịch vụ, đừng nhầm “đã gọi bù trừ” với “hệ thống bên ngoài đã được khôi phục an toàn”.
