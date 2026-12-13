# `verifyNoInteractions` để kiểm tra chưa có tương tác

> **Kiểm chứng tương tác — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi sử dụng test double và Mockito trong unit test Java, ta thường kiểm tra **đã có một lời gọi** bằng `verify(...)`. Nhưng có những yêu cầu ngược lại: **không được gửi thông báo khi địa chỉ không hợp lệ, không được trừ tiền khi đơn bị từ chối, không được ghi dữ liệu khi thao tác chỉ đọc**. Mockito cung cấp `verifyNoInteractions(...)` để kiểm tra một hoặc nhiều mock **chưa ghi nhận tương tác nào**. Bài này hướng dẫn dùng API đúng phạm vi, phân biệt với `never()` và `verifyNoMoreInteractions(...)`, đồng thời tránh test dễ vỡ khi refactor vì kiểm tra quá nhiều chi tiết nội bộ.

## 1. Khi “không gọi gì” là một yêu cầu có ý nghĩa

Giả sử một dịch vụ thanh toán nhận đơn hàng. Có hai nhánh:

- **Đơn hợp lệ:** tạo kết quả xác nhận và yêu cầu cổng thanh toán thu đúng tiền.
- **Đơn không hợp lệ:** trả lỗi **trước khi** đụng đến cổng thanh toán hay phát thông báo.

Ở nhánh lỗi, assertion chỉ kiểm tra ngoại lệ là chưa đủ: code có thể vừa thu tiền, vừa ném lỗi. Ta cần hai loại chứng cứ:

1. **Kết quả quan sát được:** `assertThrows(...)` xác nhận thao tác bị từ chối.
2. **Không có tác dụng phụ ngoài biên:** `verifyNoInteractions(paymentGateway, notificationPort)` xác nhận các mock thuộc hai cổng này không ghi nhận bất kỳ lời gọi nào.

Đây là trường hợp verification tiêu cực (*negative verification*) thực sự có giá trị. Nó giúp bảo vệ quy tắc nghiệp vụ: *không thực hiện hiệu ứng bên ngoài trước khi validation thành công*.

Trái lại, nếu muốn chứng minh một hàm tính thuế trả đúng kết quả, việc kiểm tra `verifyNoInteractions` trên mọi helper không cần thiết có thể làm test quá gắn với thuật toán hiện tại. **Chỉ kiểm tra sự vắng mặt của tương tác khi điều đó là một phần của hợp đồng hoặc yêu cầu an toàn.**

## 2. `verifyNoInteractions(...)` thực sự kiểm tra điều gì?

API trong Mockito:

```java
verifyNoInteractions(mock);
verifyNoInteractions(mockA, mockB);
```

Nó nhận một hoặc nhiều **mock/spy Mockito** và kiểm tra rằng Mockito **chưa ghi nhận lời gọi tới bất kỳ mock nào trong danh sách**. Nếu có tương tác, verification sẽ thất bại và Mockito thông báo tương tác không mong đợi.

Ví dụ tối giản:

```java
EmailSender emailSender = mock(EmailSender.class);

// Chưa gọi phương thức nào trên mock.
verifyNoInteractions(emailSender); // PASS.

emailSender.send("lan@example.com");

// Lệnh sau sẽ FAIL, vì đã có lời gọi send(...).
// verifyNoInteractions(emailSender);
```

Ở ví dụ này, `EmailSender` là interface của ứng dụng với phương thức `void send(String address)`. Cần import tĩnh `Mockito.mock` và `Mockito.verifyNoInteractions`.

Ba ý quan trọng:

- **Kiểm tra mọi lời gọi được Mockito ghi nhận**, không chỉ một phương thức cụ thể. Nếu mock có `send`, `cancel` và `status`, thì gọi bất cứ phương thức nào được ghi nhận cũng khiến `verifyNoInteractions(mock)` thất bại.
- **Không phân biệt lời gọi đã được `verify` hay chưa.** Một lời gọi đã được xác nhận bằng `verify(mock).method()` vẫn là một tương tác; `verifyNoInteractions(mock)` sẽ thất bại.
- **Bao gồm tương tác xảy ra trong phần setup**, trước thân `@Test`, nếu cùng mock đã được dùng trong lúc khởi tạo fixture hoặc `@BeforeEach`. Vì vậy hãy dùng mock mới theo từng test và tránh gọi mock ngoài ý muốn khi setup.

Việc **khai báo stubbing** đơn thuần như `when(mock.fetch()).thenReturn(value)` không nên được hiểu là một lời gọi nghiệp vụ mà SUT đã thực hiện; Mockito có cơ chế ghi nhận stubbing riêng. Tuy nhiên, một stub không được dùng vẫn có thể bị strict stubbing báo là thừa. Với spy, setup có thể chạy phương thức thật tùy cú pháp, nên phải thận trọng.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[Đã thực thi hành vi của SUT] --> B{Có cổng phải hoàn toàn im lặng?}
    B -->|Có| C[verifyNoInteractions trên đúng cổng đó]
    B -->|Không| D{Chỉ cấm một hành động cụ thể?}
    D -->|Có| E[verify mock, never cho method bị cấm]
    D -->|Không| F[Assert kết quả và verify hiệu ứng cần thiết]
    C --> G[Chỉ kiểm tra sau khi công việc đã hoàn thành]
    E --> G
    F --> G
```

## 3. Ví dụ hoàn chỉnh JUnit 5 + Mockito: từ chối trước khi tạo tác dụng phụ

Ta xây dựng `CheckoutService` nhận hai phụ thuộc qua constructor:

- `PaymentGateway` là cổng thu tiền có phương thức `void charge(...)`.
- `NotificationPort` là cổng phát thông báo có phương thức `void orderConfirmed(...)`.

Đây là những ranh giới cần cô lập vì unit test **không được thu tiền hoặc gửi thông báo thật**. Chúng có thể được tạo bằng Mockito mock; riêng `CheckoutService` phải là đối tượng **thật** để logic validation và điều phối được kiểm thử.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface PaymentGateway {
        void charge(String orderId, BigDecimal amount);
    }

    interface NotificationPort {
        void orderConfirmed(String orderId);
    }

    record Receipt(String orderId, BigDecimal amount) { }

    static final class CheckoutService {
        private final PaymentGateway payment;
        private final NotificationPort notification;

        CheckoutService(PaymentGateway payment,
                        NotificationPort notification) {
            this.payment = payment;
            this.notification = notification;
        }

        Receipt checkout(String orderId,
                         BigDecimal amount,
                         boolean sendNotification) {
            // Validation phải hoàn tất trước mọi tác dụng phụ.
            if (orderId == null || orderId.isBlank()
                    || amount == null || amount.signum() <= 0) {
                throw new IllegalArgumentException("invalid order");
            }

            payment.charge(orderId, amount);
            if (sendNotification) {
                notification.orderConfirmed(orderId);
            }
            return new Receipt(orderId, amount);
        }
    }

    @Mock PaymentGateway payment;
    @Mock NotificationPort notification;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(payment, notification);
    }

    @Test
    void don_hang_sai_khong_duoc_thanh_toan_hay_thong_bao() {
        // Arrange + Act + Assert lỗi nghiệp vụ.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        "ORD-17", new BigDecimal("-10.00"), true)
        );

        assertEquals("invalid order", error.getMessage());

        // Không một lời gọi nào được đi qua hai cổng hiệu ứng.
        verifyNoInteractions(payment, notification);
    }

    @Test
    void thanh_toan_nhung_khong_gui_khi_khach_tu_choi_thong_bao() {
        Receipt actual = sut.checkout(
                "ORD-18", new BigDecimal("250.00"), false);

        assertEquals("ORD-18", actual.orderId());
        assertEquals(new BigDecimal("250.00"), actual.amount());

        // Thanh toán là hành vi được phép và bắt buộc.
        verify(payment).charge("ORD-18", new BigDecimal("250.00"));

        // Riêng cổng thông báo hoàn toàn không được dùng.
        verifyNoInteractions(notification);
    }

    @Test
    void don_hang_hop_le_thanh_toan_va_gui_thong_bao() {
        Receipt actual = sut.checkout(
                "ORD-19", new BigDecimal("75.00"), true);

        assertEquals(new BigDecimal("75.00"), actual.amount());
        verify(payment).charge("ORD-19", new BigDecimal("75.00"));
        verify(notification).orderConfirmed("ORD-19");
    }
}
```

Ví dụ dùng Java **17+** vì sử dụng `record`, và Java 11+ cho `String.isBlank()`. Nếu môi trường dùng Java cũ hơn, có thể thay `Receipt` bằng lớp bất biến và điều chỉnh kiểm tra chuỗi trống. Để chạy với JUnit 5 cần JUnit Jupiter, Mockito và module `mockito-junit-jupiter` tương thích với phiên bản dự án.

### Giải thích từng nhánh

| Kịch bản | Assertion chính | Kiểm tra tương tác | Lý do |
| --- | --- | --- | --- |
| Số tiền âm, đơn bị từ chối | `assertThrows` và message lỗi | `verifyNoInteractions(payment, notification)` | Validation phải chặn **mọi** tác dụng phụ qua hai cổng. |
| Khách không muốn nhận thông báo | Biên nhận đúng mã đơn và số tiền | `verify(payment).charge(...)`, `verifyNoInteractions(notification)` | Thanh toán **được phép**, thông báo **bị cấm**. |
| Đơn thành công có yêu cầu thông báo | Biên nhận có giá trị đúng | `verify(payment).charge(...)` và `verify(notification).orderConfirmed(...)` | Cả hai hiệu ứng đều thuộc hợp đồng. |

**Đặc biệt:** ở test thứ hai, **không** viết `verifyNoInteractions(payment, notification)`, vì `payment.charge(...)` là một tương tác hợp lệ và phải xảy ra. Chỉ áp dụng kiểm tra “hoàn toàn im lặng” cho **cổng thông báo**.

Các phương thức `void` trên mock chưa được stub mặc định không làm gì, nhưng Mockito **vẫn ghi nhận lời gọi**. Vì thế không cần `doNothing()` để chuẩn bị `charge` hoặc `orderConfirmed`, và `verifyNoInteractions` vẫn hoạt động đúng nếu SUT vô tình gọi chúng.

## 4. Phân biệt `verifyNoInteractions`, `never()` và `verifyNoMoreInteractions`

Đây là ba công cụ có tên gần nhau nhưng kiểm tra **ba điều kiện khác nhau**.

| API | Hỏi gì? | Khi nào hợp lý? |
| --- | --- | --- |
| `verifyNoInteractions(mock)` | Mock **không có lời gọi nào** đã được ghi nhận? | Cổng thanh toán phải hoàn toàn không được dùng ở nhánh lỗi. |
| `verify(mock, never()).method(...)` | **Phương thức và đối số khớp này** có được gọi **0 lần**? | Cho phép đọc dữ liệu nhưng cấm ghi; hoặc cấm một lệnh cụ thể. |
| `verifyNoMoreInteractions(mock)` | Sau các lời gọi đã được verify, còn **tương tác chưa được verify** không? | Chỉ khi hợp đồng yêu cầu tập tương tác đã kiểm chứng là đầy đủ. |

### 4.1. `never()` chỉ cấm lời gọi phù hợp

Giả sử một repository có hai thao tác:

```java
interface OrderRepository {
    Order find(String id);
    void save(Order order);
}
```

Một dịch vụ chỉ đọc có thể được phép gọi `find` nhưng không được gọi `save`. Khi đó:

```java
OrderRepository repository = mock(OrderRepository.class);

// Giả sử SUT đã gọi repository.find("ORD-20").
// Muốn khẳng định không ghi dữ liệu:
verify(repository, never()).save(any());

// KHÔNG dùng verifyNoInteractions(repository),
// vì đọc dữ liệu cũng là một tương tác được ghi nhận.
```

`Order` là kiểu ứng dụng minh họa; với đoạn này cần import `Mockito.mock`, `Mockito.verify`, `Mockito.never` và `ArgumentMatchers.any`. Dạng `any()` không chỉ định class cho phép matcher không buộc một instance cụ thể; muốn diễn đạt “không gọi `save` với bất cứ đối số nào” thì `never()` phù hợp hơn `verifyNoInteractions` nếu `find` được phép.

Cần nhớ rằng `verify(mock, never()).method(specificArgument)` chỉ kiểm tra những lời gọi **khớp đối số đó**. Ví dụ:

```java
verify(notification, never()).orderConfirmed("ORD-404");
```

không chứng minh `orderConfirmed("ORD-200")` chưa được gọi. Nếu yêu cầu thật sự là **không thông báo cho bất kỳ đơn nào**, dùng `verifyNoInteractions(notification)` khi mọi API trên cổng đều bị cấm, hoặc `verify(notification, never()).orderConfirmed(anyString())` khi chỉ cấm phương thức này với các chuỗi khác `null`. `anyString()` **không** khớp `null` trong Mockito hiện đại; nếu cần phủ cả `null`, chọn matcher phù hợp hoặc chọn `verifyNoInteractions` trên đúng mock.

`never()` tương đương với `times(0)` về số lần cho một invocation khớp, nhưng diễn đạt ý nghĩa nghiệp vụ “không bao giờ gọi hành vi đó” rõ hơn.

### 4.2. `verifyNoMoreInteractions` chỉ kiểm tra các lời gọi còn lại

Giả sử mock đã có một lần gọi:

```java
payment.charge("ORD-21", new BigDecimal("10.00"));

verify(payment).charge("ORD-21", new BigDecimal("10.00"));
verifyNoMoreInteractions(payment); // PASS: lời gọi đã được verify.

// verifyNoInteractions(payment);  // FAIL: vẫn từng có charge(...).
```

`verifyNoMoreInteractions` không có nghĩa là “không có tương tác từ đầu”. Nó kiểm tra còn invocation **chưa được verify** hay không. Dùng nó quá rộng trong tất cả test sẽ làm test dễ gãy khi SUT có thêm lời gọi hợp lệ mà không thay đổi hợp đồng nghiệp vụ.

Ví dụ nếu SUT có quyền hỏi trạng thái gateway trước khi charge, `verifyNoMoreInteractions` có thể làm test fail sau một thay đổi triển khai không gây lỗi nghiệp vụ. Chỉ áp dụng kiểm tra này khi **danh sách tương tác chính xác** là điều bạn thực sự muốn khóa chặt.

### 4.3. Đừng gọi hai API như thể chúng thay thế cho nhau

```java
// Cổng hoàn toàn không được dùng:
verifyNoInteractions(payment);

// Cổng có thể được dùng cho thao tác khác, nhưng không được refund:
verify(payment, never()).refund("ORD-21");

// Đã kiểm tra tất cả lời gọi hợp lệ, cấm tương tác thừa:
verifyNoMoreInteractions(payment);
```

Đây là **ba lựa chọn cho ba hợp đồng khác nhau**, không phải ba bước cần chạy liên tiếp trên cùng một test. Đoạn minh họa thứ hai giả định interface `PaymentGateway` có thêm `refund(String orderId)`; nó không phải API trong ví dụ hoàn chỉnh ở mục 3.

## 5. Cách viết test “không tương tác” có giá trị

Hãy theo thứ tự **Arrange – Act – Assert – Verify**:

1. **Arrange:** tạo SUT thật, truyền mock cho những cổng phụ thuộc cần cô lập. Chỉ stub dữ liệu thật sự cần cho kịch bản.
2. **Act:** gọi hành vi công khai của SUT, kể cả khi kịch bản mong đợi exception.
3. **Assert:** kiểm tra lỗi, kết quả hoặc trạng thái. Nếu là `assertThrows`, để lời gọi SUT bên trong lambda.
4. **Verify:** kiểm tra cổng nào phải im lặng, bằng `verifyNoInteractions` trên **đúng tập mock** chịu yêu cầu đó.

Một test yếu thường chỉ làm thế này:

```java
PaymentGateway payment = mock(PaymentGateway.class);
verifyNoInteractions(payment);
```

Đoạn này chỉ chứng minh mock mới tạo chưa có lời gọi. Nó **không kiểm thử SUT**, vì chưa thực hiện bất cứ hành vi ứng dụng nào. Cần gọi SUT ở bước Act, rồi mới kiểm tra mock.

### Sự khác biệt giữa “chưa có tương tác” và “sẽ không bao giờ có tương tác”

`verifyNoInteractions` chỉ đọc lịch sử invocation **tại thời điểm gọi assertion**. Nó **không đăng ký một quy tắc bảo vệ vĩnh viễn** để chặn mọi lời gọi xảy ra về sau.

```java
verifyNoInteractions(payment); // Tại thời điểm này: có thể PASS.

// Nếu SUT được gọi SAU verification và thực hiện charge,
// verification trước đó không tự chạy lại.
// sut.checkout(...);
```

Bởi vậy, luôn thực thi hành vi trước verification và đảm bảo công việc bất đồng bộ đã hoàn tất nếu SUT chạy trong thread khác.

## 6. Thiết lập mock và vòng đời JUnit: lỗi thường gặp từ `@BeforeEach`

`verifyNoInteractions` không chỉ nhìn lời gọi trong thân `@Test`; nó nhìn mọi tương tác Mockito đã ghi trên **cùng instance mock** từ khi mock được tạo hoặc từ khi lịch sử được xóa.

Ví dụ setup gây lỗi:

```java
@ExtendWith(MockitoExtension.class)
class FragileTest {
    @Mock NotificationPort notification;
    CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Lời gọi này là tương tác thật với mock, dù không gửi email.
        notification.orderConfirmed("SETUP");
        // Nếu test sau đó verifyNoInteractions(notification),
        // verification sẽ FAIL trước cả khi SUT gọi notification.
    }

    @Test
    void rejectsInvalidOrder() {
        // Giả sử ở đây thực hiện nhánh từ chối đơn.
        // verifyNoInteractions(notification) sẽ không pass.
    }
}
```

Ví dụ rút gọn cố ý minh họa anti-pattern, và các kiểu ứng dụng được giới thiệu ở mục 3. **Giải pháp là xóa lời gọi ngoài ý muốn trong setup**, không phải `reset(mock)` để che nó.

### Stubbing không đồng nghĩa với lời gọi SUT

```java
when(catalog.find("ORD-22")).thenReturn(order);
```

Trên mock thông thường, đây là **khai báo stubbing**: không nên lấy nó làm bằng chứng rằng SUT đã đọc catalog. Nhưng nếu mọi test đều đặt stub này trong `@BeforeEach` mà kịch bản nhánh lỗi không dùng, `MockitoExtension` trong chế độ strict stubbing có thể báo `UnnecessaryStubbingException`. Hãy đặt stub trong chính test cần dữ liệu, tránh `lenient()` đại trà.

### Không chia sẻ mock giữa các test

Không dùng `static final` mock để “tiết kiệm tạo object”: `final` chỉ khóa tham chiếu, còn lịch sử invocation và stubbing bên trong mock vẫn có thể thay đổi. Mỗi test nên có mock riêng qua `@Mock` + `MockitoExtension` với vòng đời mặc định `PER_METHOD`, hoặc tạo mock cục bộ bằng `mock(...)`.

Đặc biệt, `verifyNoInteractions` có thể thất bại không ổn định nếu một test khác dùng chung mock và đã gửi lời gọi lên đó. Test độc lập không nên phụ thuộc thứ tự chạy hay việc suite có bật parallel execution hay không.

## 7. `reset` và `clearInvocations` không phải cách sửa test chính

Mockito có các API xóa trạng thái mock, nhưng đừng dùng chúng chỉ để khiến `verifyNoInteractions` pass:

| API | Tác động | Rủi ro trong bài test này |
| --- | --- | --- |
| `reset(mock)` | Xóa stubbing và lịch sử invocation. | Che hành vi trước đó, có thể xóa mất dữ liệu test cần. |
| `clearInvocations(mock)` | Xóa lịch sử invocation, giữ stubbing. | Làm biến mất bằng chứng rằng cổng đã được gọi. |
| Mock mới theo từng test | Bắt đầu với trạng thái độc lập. | Lựa chọn mặc định tốt nhất. |

Ví dụ cảnh báo:

```java
payment.charge("ORD-23", new BigDecimal("10.00"));

// Sai tinh thần: xóa lịch sử để làm assertion pass.
// clearInvocations(payment);
// verifyNoInteractions(payment);
```

Nếu SUT đã charge khi không được phép, phải để verification phát hiện lỗi. Chỉ sử dụng việc xóa invocation cho trường hợp có chủ đích chia rõ các **pha trong cùng một test** và đã mô tả hợp đồng theo từng pha, không phải để “dọn sạch lỗi” trước assertion.

## 8. Tình huống bất đồng bộ: phải chờ công việc hoàn thành

Giả sử SUT đặt tác vụ gửi thông báo vào một `CompletableFuture`. Nếu test gọi `verifyNoInteractions(notification)` **ngay sau khi khởi động** tác vụ, việc mock chưa nhận lời gọi tại thời điểm kiểm tra **không chứng minh** hệ thống sẽ không gửi sau đó.

```java
CompletableFuture<Void> work = sut.processAsync(invalidOrder);

// Đợi công việc thực thi xong hoặc hoàn tất theo hợp đồng:
work.join();

// Sau khi xác định công việc đã kết thúc:
verifyNoInteractions(notification);
```

Đây là mẫu ý tưởng; `sut.processAsync(...)`, `invalidOrder` và `notification` là thành phần minh họa của ứng dụng, yêu cầu import `java.util.concurrent.CompletableFuture`. Trường hợp asynchronous fire-and-forget không trả future hoặc không có cơ chế chờ hoàn tất là **khó kiểm thử một cách quyết định**. Nên thiết kế seam cho scheduler/executor hoặc một cách quan sát hoàn tất, thay vì thêm `Thread.sleep(...)` với thời gian đoán mò.

Ngay cả khi có dùng Mockito với test chạy song song, đừng để các test dùng chung mock. Kiểm tra số lần gọi trên một mock khi các thread còn đang tương tác có thể gặp race condition; hãy tạo ranh giới hoàn tất rõ ràng trước khi verify.

## 9. Chỉ chọn đúng mock tại đúng ranh giới

Một hệ thống thực tế có thể có nhiều phụ thuộc. Không phải mọi phụ thuộc đều phải im lặng khi một thao tác bị từ chối.

Ví dụ hủy đơn có thể cần **đọc trạng thái đơn**, nhưng tuyệt đối **không** gửi lệnh hoàn tiền nếu đơn chưa từng thanh toán:

```java
// Giả sử SUT đã đọc orderRepository.findById("ORD-30"),
// nhận trạng thái UNPAID và không gọi refundPort.

verifyNoInteractions(refundPort);

// Không dùng verifyNoInteractions(orderRepository),
// vì việc đọc repository được phép và là một tương tác.
```

Nếu muốn khẳng định không có ghi dữ liệu nhưng vẫn cho phép đọc, dùng kiểm chứng một phương thức cụ thể:

```java
verify(orderRepository, never()).save(any());
```

Các kiểu `orderRepository`, `refundPort`, `save` là hợp đồng minh họa. Nếu trạng thái cuối đã được quan sát qua một fake repository, hãy **assert trạng thái fake** thay vì verify quá nhiều thao tác lưu trữ nội bộ. Chỉ verify những hành động mà việc chúng xảy ra hoặc không xảy ra quyết định hành vi hệ thống bên ngoài.

### Đừng suy rộng quá khả năng của mock

`verifyNoInteractions(payment)` khẳng định không có invocation được Mockito ghi **trên mock `payment` đó**. Nó **không** chứng minh rằng toàn bộ ứng dụng không hề phát sinh bất kỳ thanh toán nào theo mọi đường đi; SUT có thể đang gọi một cổng khác hoặc một đối tượng thật không được inject vào test.

Để test có giá trị, hãy bảo đảm SUT **thực sự sử dụng mock đã inject** cho ranh giới đang quan tâm. Đây cũng là lý do constructor injection thường dễ kiểm thử hơn static singleton hoặc lời gọi `new PaymentGatewayImpl()` ẩn bên trong SUT.

## 10. Khi nào không nên dùng `verifyNoInteractions`?

Có những trường hợp API này **quá nghiêm ngặt**:

- **Repository được phép đọc:** bạn chỉ muốn cấm ghi, không muốn cấm `findById`. Dùng `verify(..., never()).save(...)` hoặc assert dữ liệu không thay đổi.
- **Phụ thuộc có nhiều phương thức hợp lệ:** lệnh kiểm tra “không có tương tác nào” sẽ fail khi thêm thao tác hợp pháp như `healthCheck` hoặc `getConfiguration`.
- **Kết quả nghiệp vụ đã đủ chứng minh hành vi:** nếu một hàm tính toán thuần cho đúng kết quả, verify mọi helper là thừa và làm test giòn.
- **Tác dụng phụ được mô hình hóa bằng fake:** đôi khi assert trạng thái fake đọc dễ hơn việc xác nhận chính xác những lời gọi đã xảy ra.
- **Quy trình còn đang chạy:** một check quá sớm có thể pass dù công việc bất đồng bộ sẽ gửi lệnh sau đó.

| Yêu cầu | Lựa chọn phù hợp |
| --- | --- |
| Không được dùng cổng thanh toán ở nhánh validation | `verifyNoInteractions(payment)` |
| Được thanh toán, nhưng không được gửi thông báo | `verify(payment).charge(...)` và `verifyNoInteractions(notification)` |
| Được đọc repository nhưng không được lưu | `verify(repository, never()).save(...)` hoặc assert trạng thái |
| Đã verify lời gọi hợp lệ, muốn cấm lời gọi nào khác | `verifyNoMoreInteractions(...)` nếu đó là yêu cầu thật |
| Muốn xác nhận không có một lệnh cụ thể với đối số cụ thể | `verify(mock, never()).method(eq(value))` |
| Muốn kiểm tra nội dung request đã gửi khi có tương tác | `ArgumentCaptor` hoặc `argThat(...)` |
| Muốn xác nhận giá trị trả về, exception, trạng thái | JUnit assertion (`assertEquals`, `assertThrows`, ...) |

## 11. Gắn với test double, matcher và `ArgumentCaptor`

Trong Mockito, `mock(...)` có thể vừa cung cấp phản hồi như **stub**, vừa ghi invocation để kiểm chứng như **mock theo nghĩa tương tác**. Một **fake** có state đơn giản (ví dụ repository trong bộ nhớ) thường phù hợp để assert kết quả lưu trữ. **Spy** bọc hành vi thật và vẫn có thể ghi invocation; phải cẩn thận vì phương thức chưa stub có thể chạy thật.

`verifyNoInteractions` không yêu cầu matcher hoặc captor vì nó **không kiểm tra một invocation cụ thể** mà kiểm tra **sự vắng mặt của mọi invocation được ghi nhận**. Khi thật sự có yêu cầu gửi hiệu ứng với dữ liệu đúng, chuyển sang `verify` và matcher/captor:

```java
// Ví dụ cổng gửi một object request:
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentPort).charge(captor.capture());

PaymentRequest sent = captor.getValue();
assertEquals("ORD-19", sent.orderId());
assertEquals(new BigDecimal("75.00"), sent.amount());
```

Đây là **biến thể API nhận DTO** (khác chữ ký `charge(String, BigDecimal)` của ví dụ hoàn chỉnh); `PaymentRequest` là kiểu ứng dụng được định nghĩa riêng, cần import `org.mockito.ArgumentCaptor`. Với lời gọi nhiều tham số và matcher, nếu một tham số sử dụng matcher như `eq(...)` hoặc `any(...)` thì **tất cả tham số trong cùng lời gọi** phải dùng matcher.

Một bài test kiểm chứng tương tác hợp lý sẽ là:

- **Assert đầu ra trước** khi cần: biên nhận, trạng thái hoặc ngoại lệ.
- **Verify tác dụng phụ được phép/bắt buộc**: ví dụ `charge(...)` đúng số tiền.
- **Verify tác dụng phụ bị cấm**: `verifyNoInteractions(notification)` hoặc `never()`, đúng với phạm vi ranh giới.
- **Không verify thừa** các helper chỉ là chi tiết triển khai.

## 12. Các bẫy thường gặp

**Bẫy 1: Chỉ verify mà quên Act.**

```java
// Chưa gọi SUT: đây chỉ là kiểm tra một mock mới.
verifyNoInteractions(payment);
```

**Sửa:** gọi hành vi cần kiểm thử rồi mới kiểm tra tương tác.

**Bẫy 2: Dùng `verifyNoInteractions` khi một lời gọi khác được phép.**

```java
// SUT có quyền gọi repository.findById(...).
// verifyNoInteractions(repository); // Quá rộng nếu chỉ muốn cấm save.
verify(repository, never()).save(any());
```

**Bẫy 3: Nghĩ rằng `verify(...)` đã xóa lời gọi.**

```java
verify(payment).charge("ORD-19", new BigDecimal("75.00"));
// verifyNoInteractions(payment); // Vẫn FAIL vì đã có interaction.
```

**Bẫy 4: Dùng `reset` để “chữa” một lỗi tương tác.**

Đó là xóa bằng chứng. Hãy sửa SUT hoặc setup thay vì xóa lịch sử invocation trước verification.

**Bẫy 5: Kiểm tra trước khi async hoàn thành.**

`verifyNoInteractions` ở thời điểm sớm không khẳng định sẽ không có lời gọi trong tương lai. Chờ công việc kết thúc qua cơ chế đồng bộ xác định trước khi kiểm tra.

**Bẫy 6: Tự tin quá mức vì không thấy lời gọi trên mock.**

Nếu SUT đang dùng đối tượng thật khác với mock được tạo, verification vẫn pass nhưng test không kiểm soát đúng phụ thuộc. Dùng dependency injection để bảo đảm chính mock được truyền vào SUT.

**Bẫy 7: Dùng `verifyNoInteractions` cho cả những phụ thuộc chỉ đọc.**

Điều này ràng buộc test vào cách SUT truy xuất dữ liệu và dễ vỡ khi refactor. Chỉ chọn cổng mà mọi tương tác thật sự bị cấm.

## 13. Checklist thực hành

1. Xác định **quy tắc cấm tương tác** bằng ngôn ngữ nghiệp vụ, ví dụ “đơn sai không được thu tiền”.
2. Khoanh đúng **ranh giới phụ thuộc** cần im lặng: thanh toán, email, audit hay một cổng khác.
3. Khởi tạo **SUT thật** với mock mới cho từng test; tránh state dùng chung.
4. Sắp đặt dữ liệu tối thiểu; không stub thừa vào `@BeforeEach`.
5. Thực thi SUT; với async, chờ tín hiệu hoàn thành xác định.
6. Assert lỗi/kết quả hoặc trạng thái nghiệp vụ trước.
7. Dùng `verifyNoInteractions` cho cổng **không được gọi bất cứ API nào**.
8. Nếu chỉ cấm một hành vi, dùng `verify(mock, never()).method(...)` và matcher đúng phạm vi.
9. Nếu dùng `verifyNoMoreInteractions`, bảo đảm tập lời gọi chính xác thực sự là yêu cầu, không chỉ là chi tiết triển khai.
10. Sau refactor, hỏi: “Nếu hành vi bên ngoài vẫn đúng thì test có nên pass không?” Nếu có, đừng khóa chặt các tương tác nội bộ không cần thiết.

## 14. Câu hỏi tự kiểm tra

**1. Mock `PaymentGateway` vừa tạo, chưa chạy SUT; gọi `verifyNoInteractions(payment)` pass. Test này đã chứng minh nhánh lỗi của SUT chưa thu tiền chưa?**  
Chưa. Nó mới chứng minh mock trống. Phải chạy nhánh lỗi của SUT trước rồi mới verify.

**2. `verify(payment).charge(...)` đã pass. Có thể gọi tiếp `verifyNoInteractions(payment)` không?**  
Không nếu muốn test pass, vì lời gọi đã verify vẫn là tương tác được ghi nhận. `verifyNoInteractions` không bỏ qua verified invocation.

**3. Đơn hợp lệ được thu tiền nhưng khách từ chối email; nên kiểm tra hai cổng thế nào?**  
Dùng `verify(payment).charge(...)` để chứng minh thanh toán và `verifyNoInteractions(notification)` để chứng minh cổng email hoàn toàn im lặng.

**4. Dịch vụ chỉ đọc repository, đã gọi `findById` nhưng không gọi `save`. `verifyNoInteractions(repository)` có phù hợp không?**  
Không. Nếu chỉ cấm ghi, dùng `verify(repository, never()).save(...)` hoặc assert trạng thái không thay đổi.

**5. `verifyNoMoreInteractions(mock)` khác gì `verifyNoInteractions(mock)`?**  
`verifyNoMoreInteractions` kiểm tra không còn invocation **chưa verify**; `verifyNoInteractions` yêu cầu không có invocation nào đã được ghi nhận.

**6. Nếu một tác vụ async chưa hoàn thành, `verifyNoInteractions(notification)` pass có đủ chứng minh nó không gửi thông báo không?**  
Chưa. Cần chờ completion/synchronization có căn cứ rồi kiểm tra, nếu không test có nguy cơ pass vì chạy quá sớm.

**7. Một test dùng `clearInvocations(payment)` sau khi SUT vô tình charge, rồi `verifyNoInteractions(payment)` pass. Có đáng tin không?**  
Không. Lịch sử bị xóa nên test đã che lỗi. Giữ lịch sử và sửa nguyên nhân tương tác sai.

**8. `verifyNoInteractions` có đảm bảo toàn hệ thống chưa từng thanh toán không?**  
Không. Nó chỉ kiểm tra những lời gọi Mockito ghi nhận trên các mock được truyền vào; test phải bảo đảm SUT thực sự dùng đúng các mock ấy.

**Ghi nhớ:** `verifyNoInteractions(mockA, mockB)` có ý nghĩa khi hợp đồng yêu cầu **toàn bộ một hoặc nhiều cổng phải hoàn toàn im lặng** sau khi hành vi SUT đã hoàn tất. Nếu chỉ cấm một phương thức cụ thể, chọn `never()`; nếu chỉ cấm các lời gọi chưa được verify, cân nhắc `verifyNoMoreInteractions()`. Hãy gắn verification với **tác dụng phụ nghiệp vụ**, kết hợp assertion kết quả và giữ mock độc lập để test chính xác mà không dễ vỡ khi refactor.
