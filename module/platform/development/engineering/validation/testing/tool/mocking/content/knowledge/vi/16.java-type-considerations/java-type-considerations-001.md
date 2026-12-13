# Mock interface và lựa chọn dùng lớp triển khai thật

> **Chương:** Đặc điểm kiểu Java. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giải thích cách chọn **mock interface** hay **lớp triển khai thật** khi viết unit test Java bằng JUnit Jupiter và Mockito. Mục tiêu là cô lập đúng phụ thuộc, dùng test double (mock, stub, fake, spy) phù hợp, stubbing và matcher vừa đủ, xác minh tương tác có ý nghĩa bằng `verify` hoặc `ArgumentCaptor`, đồng thời giữ test bền khi refactor.

## 1. Một interface không đồng nghĩa với “phải mock”

Trong Java, **interface** biểu diễn một hợp đồng mà nhiều lớp có thể thực hiện. Mockito có thể tạo mock cho một interface và điều khiển giá trị trả về của các phương thức. Nhưng việc một thành phần được khai báo bằng interface **không tự động khiến mock là lựa chọn tốt nhất**.

Giả sử service tính số tiền phải trả cần hai loại cộng tác:

- `DiscountPolicy`: một quy tắc tính giảm giá thuần, chạy nhanh, không dùng mạng, database hay đồng hồ hệ thống.
- `PaymentGateway`: một cổng thanh toán có thể thực sự gửi yêu cầu tới bên ngoài, có trạng thái và rủi ro tác dụng phụ.

Đều có thể là interface, nhưng test thường nên chọn khác nhau:

- **Dùng lớp `TierDiscountPolicy` thật** khi hành vi giảm giá ổn định, dễ dự đoán và chính kết quả giảm giá cần được kiểm chứng trong kịch bản.
- **Dùng mock `PaymentGateway`** khi unit test không được gọi dịch vụ thanh toán thật, cần cấu hình thành công/thất bại và xem SUT gửi đúng thông tin không.

Nguyên tắc ra quyết định là **vai trò của dependency và mục tiêu của test**, không phải chỉ dựa vào từ khóa `interface` hoặc `class`.

```text
           Unit test của CheckoutService
                         |
                         v
            CheckoutService (SUT THẬT)
               /        |         \
              v         v          v
     DiscountPolicy  PaymentGateway ReceiptStore
         |                 |              |
  TierDiscountPolicy    Mockito mock   Mockito mock
     (chạy thật)          (không I/O)   (không DB)

Unit test riêng của TierDiscountPolicy
    -> tạo lớp thật và assert các quy tắc tính giảm giá.
```

**Điều cần tránh:** tạo mock của chính `CheckoutService` rồi dùng `when(mock.checkout(...)).thenReturn(expected)` để “kiểm tra” chức năng checkout. Test như vậy chỉ xác nhận dữ liệu do chính test gán; logic checkout không chạy.

## 2. Các khái niệm cần tách biệt

| Thành phần / kỹ thuật | Điều nó làm | Khi nào thích hợp |
| --- | --- | --- |
| **Interface** | Định nghĩa hợp đồng phương thức, không quyết định việc test double | Ranh giới giữa nghiệp vụ và hạ tầng, hoặc các chiến lược thay thế được. |
| **Lớp triển khai thật** | Thực hiện mã Java thực tế của quy tắc/thuật toán | Logic thuần, chạy nhanh, không tác dụng phụ, hoặc chính implementation là đối tượng cần test. |
| **Mockito mock** | Đối tượng thay thế; phương thức chưa stub trả default answer thay vì chạy implementation của collaborator | Dependency bên ngoài, dữ liệu khó thiết lập, nhánh lỗi hiếm, hoặc cần kiểm tra tương tác. |
| **Stub** | Cung cấp kết quả định trước cho lời gọi; có thể bằng Mockito hoặc lớp viết tay | Cần kiểm soát đầu vào gián tiếp của SUT. |
| **Fake** | Triển khai đơn giản nhưng hoạt động được, thường giữ trạng thái (ví dụ repository in-memory) | Kịch bản cần nhiều thao tác lưu/tìm, trong đó giả lập state dễ hiểu hơn một chuỗi stub. |
| **Spy** | Test double Mockito mặc định có thể gọi phương thức thật nếu chưa stub | Legacy code, partial mocking có chủ đích; rủi ro side effect và phụ thuộc implementation. |
| **SUT (System Under Test)** | Đối tượng thật có hành vi đang được bảo vệ | Là trung tâm của test; thường không mock SUT. |

Một `@Mock PaymentGateway gateway` là **Mockito mock của interface**. Nó không tự chọn hoặc khởi tạo `StripePaymentGateway`, `BankPaymentGateway` hay một implementation bất kỳ. Nếu test muốn chạy logic `BankPaymentGateway`, phải tạo/test implementation đó thật trong test phù hợp, thay vì chỉ gọi `mock(PaymentGateway.class)`.

`@InjectMocks` cũng không giải quyết sự khác biệt này: annotation giúp Mockito cố lắp ghép các mock/spy vào một đối tượng thật, **không tự quyết định dependency nào nên thật và dependency nào nên mock**. Khi muốn trộn lớp triển khai thật và mock, tự tạo SUT bằng constructor thường minh bạch hơn.

## 3. Khi nào chọn mock interface, khi nào chọn implementation thật?

| Câu hỏi | Nghiêng về mock interface | Nghiêng về lớp thật |
| --- | --- | --- |
| Thành phần có gọi HTTP, SQL, queue, filesystem, email, thanh toán thật không? | **Có**: unit test nên chặn tại ranh giới I/O. | **Không**: có thể chạy thật nếu nhẹ và ổn định. |
| Thành phần có thuật toán nghiệp vụ bạn muốn kiểm tra không? | Chỉ mock khi test đang tập trung vào logic của SUT khác và thuật toán này không thuộc mục tiêu. | **Có**: tạo đối tượng thật để kiểm tra thuật toán hoặc dùng chung quy tắc đáng tin cậy. |
| Kết quả có phụ thuộc thời gian/ngẫu nhiên/global state không? | Có thể mock một interface được inject như `Clock`/provider phù hợp. | Dùng thật nếu nguồn biến thiên đã được kiểm soát, ví dụ `Clock.fixed(...)`. |
| Thiết lập thực tế có đắt, chậm, khó lặp lại hoặc không ổn định không? | Mock/stub để tạo tình huống định trước. | Dùng thật nếu thiết lập ngắn và không có tài nguyên bên ngoài. |
| Cần thử nhánh lỗi rất khó tạo với implementation thật không? | Mock thường thuận tiện để tạo lỗi có kiểm soát. | Nếu có fake hoặc API thật hỗ trợ tạo lỗi đáng tin cậy, không bắt buộc dùng Mockito. |
| Test có cần mô phỏng chuỗi trạng thái lưu/tìm không? | Có thể dùng mock, nhưng dễ nhiều stub liên tiếp. | **Fake in-memory** thường rõ hơn nếu hợp đồng trạng thái đủ đơn giản. |
| Bản thân collaborator là thứ cần test? | Mock collaborator sẽ bỏ qua chính logic cần kiểm tra. | **Dùng implementation thật** và mock những dependency ở bên ngoài nó. |

Không nên tối ưu theo số lượng mock. Một test có **0 mock** vẫn là unit test nếu nó chạy nhanh, độc lập và kiểm tra một đơn vị hành vi. Ngược lại, test dùng Mockito nhưng kết nối database thật sẽ không tự động trở thành unit test chỉ vì có mock ở nơi khác.

### Quy tắc ngắn gọn

1. **Giữ thật logic cần bảo vệ.**
2. **Cô lập ranh giới có I/O, không xác định hoặc khó điều khiển.**
3. **Dùng fake nếu cần một trạng thái có hành vi đơn giản.**
4. **Chỉ verify tương tác là một phần yêu cầu, không chụp lại toàn bộ cách triển khai.**

## 4. Thiết kế ví dụ: ba interface, ba lựa chọn có thể khác nhau

Ta xây dựng `CheckoutService` với các trách nhiệm:

- Nhận đơn hàng hợp lệ.
- Tính tiền phải thu theo `DiscountPolicy`.
- Gọi `PaymentGateway` để thanh toán.
- Lưu `Receipt` qua `ReceiptStore` nếu thanh toán thành công.
- Trả về biên nhận cho caller.

`DiscountPolicy` có một implementation thật `TierDiscountPolicy`: khách hàng `VIP` được giảm 10% (số xu làm tròn xuống bằng phép chia nguyên), nhóm khác không giảm. `PaymentGateway` và `ReceiptStore` là ranh giới bên ngoài có khả năng gọi dịch vụ thật; trong unit test service ta thay chúng bằng mock.

Đặt code Java 17+ trong `src/main/java/training/mocktypes/CheckoutService.java`. Để ví dụ tự chứa, các `record`, interface và implementation helper dùng phạm vi package-private trong cùng tệp.

```java
package training.mocktypes;

import java.util.Objects;

record Order(String id, long subtotalCents, String customerTier) {
    Order {
        if (id == null || id.isBlank()
                || subtotalCents <= 0
                || customerTier == null || customerTier.isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, long paidCents, String transactionId) {}

interface DiscountPolicy {
    long discountCents(Order order);
}

// Một implementation thật, thuần, không I/O.
final class TierDiscountPolicy implements DiscountPolicy {
    @Override
    public long discountCents(Order order) {
        Objects.requireNonNull(order, "order");
        return "VIP".equals(order.customerTier())
                ? order.subtotalCents() / 10
                : 0L;
    }
}

interface PaymentGateway {
    String charge(String orderId, long amountCents);
}

interface ReceiptStore {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final DiscountPolicy discounts;
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(
            DiscountPolicy discounts,
            PaymentGateway gateway,
            ReceiptStore store
    ) {
        this.discounts = Objects.requireNonNull(discounts, "discounts");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        long discount = discounts.discountCents(order);
        if (discount < 0 || discount > order.subtotalCents()) {
            throw new IllegalStateException("Invalid discount");
        }

        long amountToCharge = order.subtotalCents() - discount;
        String transactionId = gateway.charge(order.id(), amountToCharge);

        Receipt receipt =
                new Receipt(order.id(), amountToCharge, transactionId);
        store.save(receipt);
        return receipt;
    }
}
```

**Lưu ý về hợp đồng:** ví dụ này coi `PaymentGateway.charge` trả một mã giao dịch khi thành công và ném ngoại lệ khi thất bại. Trong hệ thống production thực tế, còn phải quyết định cách xử lý timeout, idempotency, kết quả thiếu mã và giao dịch được xác nhận muộn. Unit test dưới đây tập trung vào ranh giới được nêu, không thay thế test hợp đồng của cổng thanh toán thật.

Thiết kế trên có lợi cho kiểm thử vì `CheckoutService` **không tự `new`** gateway hoặc store ở bên trong. Tùy bài test, chúng ta có thể truyền implementation thật, fake hoặc mock vào cùng constructor mà không đổi service.

## 5. Test hỗn hợp: dùng policy thật, mock các interface I/O

Đây thường là phương án hữu ích: **để phép tính nghiệp vụ chạy thật**, chỉ giả lập hai collaborator có I/O. Đặt `src/test/java/training/mocktypes/CheckoutServiceTest.java`:

```java
package training.mocktypes;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void vipDuocGiamGiaVaLuuBienNhanSauKhiThanhToan() {
        // Arrange: implementation thật cho quy tắc tính giảm giá.
        DiscountPolicy discounts = new TierDiscountPolicy();
        CheckoutService sut = new CheckoutService(discounts, gateway, store);
        Order order = new Order("ORD-1", 100_000L, "VIP");

        // Chỉ stub lời gọi tới ranh giới thanh toán bên ngoài.
        when(gateway.charge("ORD-1", 90_000L)).thenReturn("TX-1");

        // Act: thuật toán CheckoutService và TierDiscountPolicy chạy thật.
        Receipt actual = sut.checkout(order);

        // Assert: số tiền 90.000 xu và nội dung biên nhận phải đúng.
        Receipt expected = new Receipt("ORD-1", 90_000L, "TX-1");
        assertEquals(expected, actual);

        // Đây là side effect quan trọng của hợp đồng checkout.
        verify(store).save(expected);
    }

    @Test
    void thanhToanThatBaiThiKhongLuuBienNhan() {
        CheckoutService sut = new CheckoutService(
                new TierDiscountPolicy(), gateway, store
        );
        Order order = new Order("ORD-2", 50_000L, "STANDARD");

        when(gateway.charge("ORD-2", 50_000L))
                .thenThrow(new IllegalStateException("Gateway unavailable"));

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        // Không được ghi dữ liệu thành công khi thu tiền thất bại.
        verifyNoInteractions(store);
    }

    @Test
    void nullOrderBiTuChoiTruocMoiSideEffect() {
        CheckoutService sut = new CheckoutService(
                new TierDiscountPolicy(), gateway, store
        );

        assertThrows(NullPointerException.class,
                () -> sut.checkout(null));

        verifyNoInteractions(gateway, store);
    }
}
```

**Ba lớp giá trị đang được kiểm tra:**

1. Logic `CheckoutService`: tính số tiền phải thu, gọi thanh toán rồi tạo và lưu biên nhận.
2. Logic `TierDiscountPolicy` thật: quy tắc VIP được áp dụng chính xác.
3. Hợp đồng tương tác với `ReceiptStore`: không lưu nếu gateway báo lỗi, và lưu dữ liệu đúng nếu thành công.

Sử dụng policy thật giúp ví dụ không phải khai báo thêm một stub kiểu `when(discounts.discountCents(order)).thenReturn(10_000L)`. Giá trị giảm giá được **tính bằng code Java thật** nên test bảo vệ một đường nghiệp vụ thực tế rộng hơn.

Đổi lại, nếu `TierDiscountPolicy` thay đổi đúng theo yêu cầu sản phẩm, test checkout có thể cần cập nhật kỳ vọng. Đây không tự động là nhược điểm: đôi khi chính yêu cầu end-to-end ở cấp service đòi hỏi số tiền mới. Nếu muốn cô lập chặt chẽ riêng thuật toán orchestration, có thể mock policy ở một số test chuyên biệt (xem mục 7).

**Ghi nhớ:** `@Mock` tạo đối tượng giả cho field được gắn annotation. `@InjectMocks` không bắt buộc: ở đây ta tự gọi `new CheckoutService(new TierDiscountPolicy(), gateway, store)` để thấy rõ dependency nào thật, dependency nào giả.

## 6. Test riêng lớp triển khai thật: không cần Mockito

Bản thân `TierDiscountPolicy` có quy tắc riêng, nên cần test trực tiếp mà không mock interface `DiscountPolicy`. Đặt `src/test/java/training/mocktypes/TierDiscountPolicyTest.java`:

```java
package training.mocktypes;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TierDiscountPolicyTest {
    private final TierDiscountPolicy policy = new TierDiscountPolicy();

    @Test
    void khachVipDuocGiamMuoiPhanTram() {
        Order order = new Order("ORD-10", 123_459L, "VIP");

        // Chia nguyên: 123459 / 10 = 12345 xu.
        assertEquals(12_345L, policy.discountCents(order));
    }

    @Test
    void khachThuongKhongDuocGiam() {
        Order order = new Order("ORD-11", 80_000L, "STANDARD");

        assertEquals(0L, policy.discountCents(order));
    }

    @Test
    void nullOrderKhongDuocChapNhan() {
        assertThrows(NullPointerException.class,
                () -> policy.discountCents(null));
    }
}
```

Test này thực thi trực tiếp `TierDiscountPolicy.discountCents`, vì vậy có thể phát hiện sửa nhầm tỷ lệ giảm, thay đổi phép làm tròn hoặc xử lý loại khách sai. Nếu thay `policy` bằng `mock(DiscountPolicy.class)` rồi tự `thenReturn(12_345L)`, test **không bảo vệ** phép tính 10% nữa.

Câu hỏi thường gặp: “Test không có Mockito thì có còn là unit test không?” **Có.** JUnit assertion trên một lớp thuần, không phụ thuộc tài nguyên ngoài, thường là ví dụ rõ nhất của unit test.

### Có nhất thiết mọi interface cần một test riêng?

Không. Test hướng đến **hành vi của implementation**, không phải khai báo phương thức trừu tượng. Nếu `DiscountPolicy` chỉ khai báo một method, không có thuật toán để tự test; mỗi implementation như `TierDiscountPolicy` phải được test theo yêu cầu của nó.

Một bộ test hợp đồng (*contract tests*) dùng chung cho nhiều implementation là lựa chọn bổ sung nếu thật sự có các quy tắc phải tuân thủ giống nhau, chẳng hạn “không được trả mức giảm âm” hoặc “không vượt tổng tiền”. Nhưng nó không tự thay thế test integration với các cổng I/O thật.

## 7. Khi nào vẫn nên mock chính DiscountPolicy?

Có những test chỉ muốn xem `CheckoutService` xử lý **một phản hồi đặc biệt của collaborator** ra sao, mà không muốn phụ thuộc cách `TierDiscountPolicy` tính toán. Ví dụ: policy có bug và trả số tiền giảm lớn hơn tổng tiền; service phải từ chối kết quả ấy **trước khi** thu tiền hoặc lưu biên nhận.

Ta có thể tạo mock cho interface `DiscountPolicy` để ép nhánh lỗi:

```java
package training.mocktypes;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class CheckoutInvalidDiscountTest {
    @Test
    void mucGiamKhongHopLeThiKhongThanhToan() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptStore store = mock(ReceiptStore.class);

        Order order = new Order("ORD-3", 100_000L, "VIP");
        when(discounts.discountCents(order)).thenReturn(100_001L);

        CheckoutService sut = new CheckoutService(discounts, gateway, store);

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(gateway, store);
    }
}
```

**Vì sao mock là lựa chọn hợp lý ở đây?** Chúng ta muốn **cô lập phản ứng của CheckoutService trước một giá trị bất thường**, không muốn phải tạo một implementation thật cố ý sai. Một stub rõ ràng khiến kịch bản chính xác và không cần chạm vào thuật toán VIP.

Điều này không mâu thuẫn với mục 6: cùng một interface có thể được mock trong **test orchestration** nhưng được chạy bằng implementation thật trong **test của thuật toán**. Mục tiêu test quyết định lựa chọn.

### Không dùng mock làm đối tượng đang được test

Ví dụ sau rất yếu:

```java
DiscountPolicy policy = mock(DiscountPolicy.class);
Order order = new Order("ORD-10", 123_459L, "VIP");

when(policy.discountCents(order)).thenReturn(12_345L);

assertEquals(12_345L, policy.discountCents(order));
```

Lời assertion chỉ nhắc lại giá trị stubbing. Nếu developer vô tình sửa `TierDiscountPolicy` trả 5% thay vì 10%, test mock này vẫn xanh. Khi cần kiểm tra quy tắc giảm giá, **gọi implementation thật** như mục 6.

## 8. Fake thay cho mock: khi cần trạng thái in-memory

Với repository, đôi khi test cần thao tác **lưu rồi tìm lại nhiều đối tượng**. Khi đó một fake có thể dễ hiểu hơn việc lập trình từng lời gọi `when(...).thenReturn(...)`.

Một fake cho interface `ReceiptStore` trong ví dụ là:

```java
package training.mocktypes;

import java.util.ArrayList;
import java.util.List;

final class InMemoryReceiptStore implements ReceiptStore {
    private final List<Receipt> receipts = new ArrayList<>();

    @Override
    public void save(Receipt receipt) {
        receipts.add(receipt);
    }

    List<Receipt> all() {
        return List.copyOf(receipts);
    }
}
```

Test có thể kết hợp **fake store**, **policy thật** và **mock gateway**:

```java
package training.mocktypes;

import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutWithFakeStoreTest {
    @Test
    void receiptDuocLuuVaoKhoTrongBoNho() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        InMemoryReceiptStore store = new InMemoryReceiptStore();

        when(gateway.charge("ORD-4", 40_000L))
                .thenReturn("TX-LOCAL");

        CheckoutService sut = new CheckoutService(
                new TierDiscountPolicy(), gateway, store
        );

        Receipt actual =
                sut.checkout(new Order("ORD-4", 40_000L, "STANDARD"));

        assertEquals(
                List.of(new Receipt("ORD-4", 40_000L, "TX-LOCAL")),
                store.all()
        );
        assertEquals(store.all().get(0), actual);
    }
}
```

Fake giữ trạng thái thật trong một `ArrayList`. Test đọc `store.all()` để khẳng định **kết quả quan sát được**, không cần verify mọi lời gọi `save`.

Nhưng fake cũng có giới hạn: `InMemoryReceiptStore` **không bảo đảm** cách lưu transaction, concurrency, unique key hoặc rollback giống database production. Muốn biết JDBC adapter thật hoạt động đúng, phải có test integration phù hợp.

**Cách chọn nhanh:** mock khi cần kiểm soát một ít phản hồi hoặc kiểm tra tương tác; fake khi phải thao tác qua nhiều bước có trạng thái; implementation thật khi thuật toán đơn giản và an toàn.

## 9. Đặc điểm của Java interface cần hiểu khi mock

### 9.1. Mockito mock interface không tự chọn lớp triển khai

Khi gọi:

```java
PaymentGateway gateway = mock(PaymentGateway.class);
```

Mockito tạo một test double tương thích với kiểu `PaymentGateway`, không phải `new RealPaymentGateway()`. Vì vậy lời gọi chưa stub đến `charge(...)` thường trả giá trị mặc định (ví dụ `null` với kiểu `String`), chứ không gửi yêu cầu thanh toán.

Nếu quên khai báo:

```java
when(gateway.charge("ORD-1", 90_000L)).thenReturn("TX-1");
```

SUT có thể nhận `null` cho mã giao dịch hoặc test bị strict stubbing phát hiện không khớp stub tùy cấu hình. Đừng xem một kết quả test xanh do default answer tình cờ trùng mong đợi là đã kiểm tra đúng nghiệp vụ.

### 9.2. Phương thức default của interface không mặc nhiên chạy thật

Java cho phép `default method` trong interface có thân hàm. Nhưng khi interface được mock theo cách thông thường, Mockito vẫn áp dụng **default answer của mock** cho lời gọi chưa stub, không đương nhiên gọi thân `default method`.

Ví dụ độc lập:

```java
interface MinimumQuantityPolicy {
    default int minimumQuantity() {
        return 3;
    }
}
```

Khi mock interface:

```java
MinimumQuantityPolicy policy = mock(MinimumQuantityPolicy.class);

// Giá trị mặc định của int từ mock: 0, không phải logic default method.
assertEquals(0, policy.minimumQuantity());
```

Nếu test đặc biệt cần gọi phương thức default thật trên mock, Mockito có thể được cấu hình gọi phương thức thật:

```java
import static org.mockito.Mockito.doCallRealMethod;

doCallRealMethod().when(policy).minimumQuantity();
assertEquals(3, policy.minimumQuantity());
```

Các đoạn trên là snippet trong test có `mock` và `assertEquals` được import. **Cân nhắc:** nếu chính `minimumQuantity` là logic cần kiểm tra, một implementation thật hoặc class có thân hàm thường rõ hơn là mock rồi yêu cầu gọi method thật.

### 9.3. Interface generic và type erasure

Java cho phép khai báo:

```java
interface Repository<T> {
    void save(T value);
    T find(String id);
}
```

Trong test, một field có kiểu `Repository<Order>` giúp compiler kiểm tra việc truyền dữ liệu. Dùng `@Mock Repository<Order> repository` với `MockitoExtension` thường dễ đọc hơn `mock(Repository.class)` rồi ép kiểu không kiểm tra, bởi **type erasure** khiến generic type parameter không được bảo toàn như một `Class<Order>` riêng ở runtime.

Nhưng interface generic **không tự xác minh nội dung dữ liệu**. Nếu SUT tạo `Order` rồi gọi `save`, vẫn cần assert kết quả hoặc `verify(repository).save(expected)`/`ArgumentCaptor` khi hợp đồng yêu cầu.

### 9.4. Interface có nhiều implementation chưa chắc cần mock

Ví dụ hai implementation của `DiscountPolicy`: `TierDiscountPolicy` và `NoDiscountPolicy`. Trong test của quy tắc VIP, nên chọn đúng implementation đang cần xác minh. Việc `DiscountPolicy` có nhiều implementation chỉ cho thấy ta có thể thay thế chúng; nó **không bắt buộc** phải mock interface trong mọi test.

### 9.5. Lớp final, record và sealed type không nên mock mặc định

Java có `final class`, `record` (thường là value object bất biến) và `sealed interface`. Khả năng Mockito mock chúng phụ thuộc phiên bản, mock maker và môi trường JDK. Mockito hiện đại có thể hỗ trợ nhiều loại `final` nhờ inline mock maker, nhưng sealed type và những hạn chế bytecode/runtime có các trường hợp cần kiểm tra riêng.

**Không cần lợi dụng khả năng mock chỉ vì công cụ hỗ trợ.** `Order` và `Receipt` là record dữ liệu: tạo thật bằng constructor và dùng `equals`/assertion trực tiếp thường vừa ngắn vừa có giá trị hơn. Nếu một class thuần final có thuật toán, chạy class thật là lựa chọn tự nhiên.

## 10. Matcher, verification và ArgumentCaptor khi mock interface

Mockito không thay đổi quy tắc stubbing/verify vì mock đại diện cho interface thay vì concrete class.

### Stubbing phản hồi đã biết

```java
when(gateway.charge("ORD-1", 90_000L)).thenReturn("TX-1");
```

Test đưa phản hồi này cho SUT. Giá trị `"TX-1"` đến từ **mock**, còn `amountToCharge` và `Receipt` được tính/tạo bằng **logic thật** của service.

### Matcher chỉ nên rộng như yêu cầu

Nếu ID quan trọng và số tiền có thể khác theo tình huống:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyLong;

when(gateway.charge(eq("ORD-1"), anyLong())).thenReturn("TX-1");
```

Mockito yêu cầu: nếu một argument trong cùng lời gọi dùng matcher, các argument khác cũng phải dùng matcher. Nhưng matcher `anyLong()` có thể làm test không phát hiện gateway nhận sai số tiền; khi yêu cầu tính phí chính xác, dùng literal `90_000L` hoặc `eq(90_000L)` là mạnh hơn.

### Verify khi tương tác thuộc contract

Ví dụ “chỉ lưu biên nhận nếu thu tiền thành công”:

```java
Receipt expected = new Receipt("ORD-1", 90_000L, "TX-1");
verify(store).save(expected);
```

Vì `Receipt` là record có phép so sánh theo giá trị, verification trực tiếp thường đủ.

Nếu SUT tạo một object phức tạp và test cần kiểm tra một số field cụ thể, có thể dùng `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);

verify(store).save(captor.capture());
Receipt saved = captor.getValue();

assertEquals("ORD-1", saved.orderId());
assertEquals(90_000L, saved.paidCents());
```

Đoạn này giả định test đã gọi checkout thành công và mock store đã ghi nhận invocation. Không dùng `ArgumentCaptor` chỉ để thay một `verify(store).save(expected)` đã đủ rõ.

### Cẩn thận với verify mọi lời gọi

`verifyNoMoreInteractions(gateway, store)` sau mọi test có thể làm test nhạy với refactor khi SUT thêm lời gọi hợp lệ, ví dụ kiểm tra idempotency trước khi charge. Chỉ dùng khi contract thật sự cấm mọi tương tác bổ sung. Trước khi viết `verify`, hỏi: **nếu implementation đổi nhưng kết quả nghiệp vụ vẫn đúng, tương tác này có còn là yêu cầu bắt buộc không?**

## 11. Có nên mock class triển khai cụ thể không?

Mockito có thể mock nhiều class Java cụ thể, tùy mock maker và runtime:

```java
TierDiscountPolicy policy = mock(TierDiscountPolicy.class);
```

Nhưng test kiểu này thường **không chạy thuật toán giảm 10%** của `TierDiscountPolicy`; đối tượng mock trả giá trị mặc định trừ khi đã stub. Vì vậy “mock concrete class” có thể hợp lệ về mặt API mà lại không phù hợp về mặt học thuật với mục tiêu test thuật toán.

Có vài trường hợp có thể cân nhắc mock class cụ thể:

- API legacy chỉ cung cấp class, chưa có interface thuận tiện và bạn muốn cô lập I/O.
- Dependency rất chậm, có side effect hoặc khó khởi tạo, và đang cải tiến dần thiết kế.
- Thư viện bên thứ ba đưa ra concrete client nhưng test cần điều khiển lỗi/response.

Tuy nhiên, đừng vội tạo một interface **chỉ để Mockito có thể mock**. Interface hữu ích khi diễn tả **hợp đồng kiến trúc** có ý nghĩa cho dependency injection, hỗ trợ implementation thay thế hoặc giảm coupling với công nghệ bên ngoài. Nếu lớp thuần chỉ có một implementation đơn giản, dùng class thật và constructor injection vẫn ổn.

Nếu cần mock class final mà gặp lỗi instrumentation/agent trên JDK mới, nên kiểm tra cấu hình Mockito và Byte Buddy. Dù giải quyết được lỗi công cụ, vẫn cần quyết định **có thật sự nên mock class đó không**.

### Interface “cho mọi class” có thể là over-engineering

Ví dụ tạo `IPriceCalculator` chỉ để mock một phép cộng thuần có thể làm số lượng abstraction tăng mà không đem lại ranh giới nghiệp vụ. Một `PriceCalculator` thật, không I/O, thường dễ tạo trong test hơn.

Ngược lại, một interface `PaymentGateway` tạo ranh giới rõ với dịch vụ bên ngoài và giúp unit test không thu tiền thật. Lợi ích ở đây là **cấu trúc phụ thuộc**, không chỉ cú pháp Mockito.

## 12. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Mock interface trả `null`, `0`, `false` dù production implementation không như vậy | Mock chưa có stub; Mockito không tự chạy implementation thật | Stub đúng lời gọi hoặc dùng implementation thật nếu cần thuật toán. |
| Test xanh nhưng thay đổi thuật toán policy không làm test fail | Test chỉ mock `DiscountPolicy` rồi assert đúng giá trị đã stub | Viết test riêng với `TierDiscountPolicy` thật; gọi code thực. |
| `PotentialStubbingProblem` | Lời gọi SUT không khớp stub trong strict stubbing, có thể do sai ID/số tiền | Đọc đối số thực tế; sửa dữ liệu hoặc logic, không mở rộng `any()` vô cớ. |
| `UnnecessaryStubbingException` | Khai báo stub không được dùng | Xóa stub thừa, đặt stub gần kịch bản cần nó. |
| `Wanted but not invoked` khi `verify(store)` | SUT không lưu, hoặc test verify sai mock/đối số | Xem nhánh nghiệp vụ và contract; đối chiếu lời gọi thực. |
| `NotAMockException` khi `verify(policy)` | Policy là object thật do `new`, không phải Mockito mock/spy | Assert kết quả của policy; chỉ verify collaborator mock. |
| `NullPointerException` trong SUT sau khi dùng `@InjectMocks` | Chưa cung cấp dependency thật hoặc mock cần thiết | Dùng constructor tường minh để thấy đủ dependency; `@InjectMocks` không tự tạo mọi implementation. |
| Mock class final không khởi tạo được | Mock maker/Byte Buddy/JDK không hỗ trợ hoặc thiếu instrumentation | Xem phiên bản Mockito, mock maker và cấu hình agent; nếu logic thuần, dùng class thật. |
| Test với fake store pass nhưng database production lỗi | Fake không mô phỏng đầy đủ transaction, unique constraint, concurrency, SQL | Thêm integration/contract test cho adapter thật. |
| Một test có quá nhiều mock | SUT ôm nhiều trách nhiệm hoặc test giả lập cả chuỗi nội bộ | Xem xét ranh giới thiết kế, giữ logic thuần và mock I/O thiết yếu. |
| Dùng spy để tránh khởi tạo dependency khó | Spy có thể chạy method thật và tạo side effect lúc stubbing | Ưu tiên mock interface hoặc refactor constructor injection; dùng spy có chủ đích cho legacy. |
| Test fail sau refactor dù output và side effect vẫn đúng | Verify số lần/thứ tự của các lời gọi không thuộc contract | Giảm interaction verification, giữ assertion trên hành vi quan sát được. |

Để khoanh vùng vấn đề, hãy xác định: **SUT nào phải chạy thật**, **collaborator nào có I/O**, **một lời gọi mock có được stub khớp không**, và **kết quả/test assertion đang thực sự bảo vệ điều gì**.

## 13. Cây quyết định chọn test double

```text
Tôi đang kiểm tra một thành phần Java?
 |
 +-- Đây chính là lớp chứa logic cần bảo vệ?
 |     -> Dùng instance thật (new), assert hành vi.
 |
 +-- Nó là một dependency có HTTP/DB/queue/file/payment?
 |     -> Mock interface / stub / fake phù hợp ở unit test.
 |
 +-- Nó là interface có implementation thuần, nhanh, ổn định?
 |     -> Cân nhắc implementation thật thay vì mock.
 |
 +-- Tôi cần ép nhánh lỗi mà implementation thật khó tạo?
 |     -> Mock/stub interface với phản hồi được kiểm soát.
 |
 +-- Tôi cần dữ liệu trạng thái qua nhiều thao tác lưu/tìm?
 |     -> Cân nhắc fake in-memory, rồi test adapter thật riêng.
 |
 +-- Phải spy nhiều method hoặc mock static/constructor liên tiếp?
       -> Xem lại thiết kế và ranh giới dependency.
```

Một lựa chọn tốt sẽ giúp test **đọc như hành vi sản phẩm**: khi đơn VIP được thanh toán thành công, người dùng trả đúng số tiền, biên nhận được lưu; khi gateway thất bại, không ghi biên nhận. Test không cần biết service đã gọi những getter hay helper nào ở bên trong.

## 14. Bài thực hành và tiêu chí đạt

### Bài A — Phân loại dependency

Cho một `BookingService` sử dụng `RoomPriceCalculator` (tính giá thuần), `Clock` (thời gian), `ReservationApi` (HTTP), `BookingRepository` (database) và `BookingEventPublisher` (queue).

Hãy đề xuất từng dependency nên dùng thật, fixed source, mock hay fake trong unit test. Giải thích theo **tính xác định, I/O và mục tiêu test**, không chỉ vì chúng là interface hoặc class.

**Gợi ý:** phép tính thuần thường dùng implementation thật; `Clock.fixed(...)` cho thời gian; HTTP/DB/queue mock hoặc fake khi phù hợp.

### Bài B — Sửa một test “mock chính logic”

Một đồng nghiệp viết:

```java
TierDiscountPolicy policy = mock(TierDiscountPolicy.class);
Order order = new Order("ORD-10", 100_000L, "VIP");
when(policy.discountCents(order)).thenReturn(10_000L);
assertEquals(10_000L, policy.discountCents(order));
```

Hãy thay bằng test sử dụng `new TierDiscountPolicy()` và kiểm tra thêm hai trường hợp: khách không phải VIP, và số xu không chia hết cho 10. Giải thích bug nào sẽ bị phát hiện mà test cũ không thấy.

### Bài C — Trộn implementation thật và mock interface

Viết test `CheckoutService` dùng policy thật và hai mock `PaymentGateway`, `ReceiptStore` cho đơn VIP 200.000 xu.

Yêu cầu: charge 180.000 xu, gateway trả `"TX-200"`; `Receipt` có đúng số tiền và mã giao dịch; store nhận đúng biên nhận. Không thêm `verifyNoMoreInteractions` theo thói quen.

### Bài D — Tạo nhánh lỗi với mock policy

Viết test khi `DiscountPolicy.discountCents(order)` trả số âm hoặc vượt tổng tiền. SUT phải từ chối trước khi gọi gateway hay store. Dùng `verifyNoInteractions(gateway, store)` và nêu vì sao ở test này mock policy phù hợp hơn policy thật.

### Bài E — Fake repository hay mock repository?

Giả sử `ReceiptService` thực hiện `save` rồi `find` ba lần theo các trạng thái. Hãy thiết kế một fake lưu dữ liệu trong `Map<String, Receipt>`, viết assertion theo trạng thái và so sánh với cách stubbing nhiều lời gọi bằng Mockito. Nêu ít nhất hai điểm fake không mô phỏng đầy đủ database thật (ví dụ transaction và concurrency).

### Bài F — Interface default method

Tạo interface với một `default method` tính giá trị không bằng `0`. Kiểm tra:

1. Mock thường chưa stub trả giá trị mặc định Mockito.
2. Implementation thật chạy thân method.
3. Trường hợp dùng `doCallRealMethod` trên mock có chủ đích.

Giải thích vì sao việc mock interface **không** đồng nghĩa tất cả default methods sẽ tự chạy thật.

### Checklist trước khi viết test

- [ ] Tôi biết đối tượng nào là **SUT thật**, không mock chính logic cần kiểm tra.
- [ ] Tôi phân biệt vai trò interface với việc lựa chọn test double.
- [ ] Tôi dùng lớp triển khai thật cho logic thuần, nhanh, an toàn khi nó giúp kiểm tra nghiệp vụ.
- [ ] Tôi cô lập I/O, thời gian, yếu tố không xác định và side effect ở ranh giới thích hợp.
- [ ] Tôi dùng mock khi cần phản hồi có kiểm soát/verify tương tác và fake khi cần trạng thái.
- [ ] Tôi tạo SUT qua constructor tường minh khi cần phối hợp cả object thật và mock.
- [ ] Tôi biết mock interface có default answer, không tự chạy implementation thật hoặc default method.
- [ ] Tôi dùng matcher có chủ đích, tránh che dữ liệu truyền sai bằng `any()` quá rộng.
- [ ] Tôi chỉ verify những side effect/interactions thực sự thuộc contract.
- [ ] Tôi còn test integration/contract cho adapter thật mà fake/mock không kiểm tra được.
- [ ] Một refactor hợp lệ giữ nguyên contract sẽ không làm test gãy chỉ vì cấu trúc gọi nội bộ đổi.

**Kết luận:** Mock interface là một cách cô lập dependency hiệu quả, nhưng **interface không phải tín hiệu bắt buộc phải mock**. Với Java, nhiều implementation thật — đặc biệt logic thuần — vừa nhanh, dễ tạo vừa giúp test bảo vệ thuật toán có giá trị. Hãy dùng Mockito để thay các ranh giới có I/O hoặc để mô phỏng phản hồi khó tạo; dùng fake khi cần mô phỏng trạng thái; giữ SUT và những quy tắc quan trọng chạy thật. Cách lựa chọn dựa trên trách nhiệm và contract sẽ giúp test dễ hiểu, có khả năng phát hiện lỗi và bền vững sau refactor.

