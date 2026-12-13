# Phân biệt không gọi một phương thức với không gọi toàn bộ mock

Một unit test Java không chỉ cần biết **đối tượng được kiểm thử trả về gì**, mà đôi khi còn cần bảo đảm nó **không gửi một lời gọi không được phép** sang dependency. Ví dụ: đơn hàng đã thanh toán thì không được thu tiền lần nữa; dữ liệu đầu vào không hợp lệ thì không được truy cập cổng thanh toán.

Trong Mockito, hai yêu cầu này có mức độ chặt chẽ khác nhau:

- **Không gọi một phương thức cụ thể**: dùng `verify(mock, never()).method(...)`, tương đương `verify(mock, times(0)).method(...)`. Các phương thức khác trên cùng mock vẫn có thể được gọi.
- **Không gọi bất kỳ phương thức nào trên mock**: dùng `verifyNoInteractions(mock)`. Một lời gọi tới *bất kỳ phương thức nào* trên mock đó đều khiến kiểm tra thất bại.

Đây là bài học của chương **Kiểm chứng tương tác**, thuộc module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành Mockito cùng JUnit 5, kết hợp stubbing, argument matcher và các chế độ `verify`; sau đó phân biệt thêm `verifyNoMoreInteractions` để tránh viết test quá chặt, dễ vỡ khi refactor. Quan điểm xuyên suốt: chỉ kiểm tra tương tác khi nó là một phần quan trọng của hợp đồng nghiệp vụ.

## 1. Hai mệnh đề phủ định khác nhau

Giả sử `PaymentGateway` có hai phương thức:

```java
interface PaymentGateway {
    boolean isSettled(String orderId);
    void charge(String orderId, long amountInCents);
}
```

Khi xử lý một đơn hàng đã thanh toán, service có thể cần **đọc trạng thái thanh toán** bằng `isSettled(...)`, nhưng tuyệt đối **không được gọi `charge(...)`** thêm lần nữa.

Hai kiểm tra dưới đây **không tương đương**:

```java
// Cấm một loại lời gọi; vẫn cho phép isSettled(...).
verify(gateway, never()).charge(any(), anyLong());

// Cấm mọi tương tác trên cùng gateway, kể cả isSettled(...).
verifyNoInteractions(gateway);
```

Nếu service đã gọi `gateway.isSettled("O-7")` nhưng không hề gọi `charge(...)`, kiểm tra thứ nhất **đạt**, còn kiểm tra thứ hai **thất bại**. Test thứ hai sẽ đánh dấu sai một hành vi nghiệp vụ hoàn toàn hợp lệ.

| Tình huống trên cùng một mock `gateway` | `verify(gateway, never()).charge(any(), anyLong())` | `verifyNoInteractions(gateway)` |
| --- | --- | --- |
| Không có bất kỳ lời gọi nào | Đạt | Đạt |
| Chỉ gọi `isSettled("O-7")` | Đạt | **Thất bại** |
| Gọi `charge("O-7", 1000L)` | **Thất bại** | **Thất bại** |
| Gọi cả `isSettled` và `charge` | **Thất bại** | **Thất bại** |
| Gọi một phương thức khác của gateway | Đạt nếu `charge` không được gọi | **Thất bại** |

Các kết quả trong bảng giả định mock thông thường, `charge` nhận một `String` (có thể null) và một `long`; `any()` và `anyLong()` được dùng để cấm mọi lời gọi `charge` bất kể giá trị đối số.

**Quy tắc chọn nhanh:** nếu yêu cầu là **“không được thu tiền”**, cấm phương thức `charge`. Nếu yêu cầu là **“đầu vào sai nên tuyệt đối không được chạm vào gateway”**, cấm mọi tương tác với gateway.

## 2. Các API cần nhớ

### 2.1. `never()` và `times(0)`: số lời gọi khớp bằng 0

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

verify(gateway, never()).charge("O-7", 1000L);
verify(gateway, times(0)).charge("O-7", 1000L);
```

Hai dòng trên tương đương về ý nghĩa: không có **lời gọi khớp cả tên phương thức và đối số** `charge("O-7", 1000L)`. Với mục tiêu diễn đạt một hành vi bị cấm, `never()` thường dễ đọc hơn.

Lưu ý về phạm vi:

- `never()` không tự động cấm các phương thức khác của mock.
- `never()` không cấm các lời gọi **cùng phương thức nhưng khác đối số**, trừ khi matcher đủ rộng.
- Lời gọi bị cấm được tính theo **lịch sử tương tác của đúng mock instance** truyền cho `verify`.
- `never()` cũng đạt khi mock không nhận **bất kỳ** lời gọi nào, nên tự nó không chứng minh một hành vi bắt buộc khác đã xảy ra.

### 2.2. `verifyNoInteractions(mock)`: không lời gọi nào

```java
import static org.mockito.Mockito.verifyNoInteractions;

verifyNoInteractions(gateway);
```

Đây là kiểm tra mạnh hơn: một cuộc gọi tới `isSettled`, `charge` hoặc phương thức nghiệp vụ khác trên **chính mock đó** đều vi phạm. Cách kiểm tra này phù hợp khi service phải từ chối đầu vào **trước khi** động tới một dependency bên ngoài.

Có thể truyền nhiều mock:

```java
verifyNoInteractions(paymentGateway, notificationGateway);
```

Lời gọi trên kiểm tra **hai mock đã liệt kê**. Nó không tự động kiểm tra mọi đối tượng trong chương trình. Với mỗi test, cần xác định đúng những dependency nào thực sự phải đứng yên.

### 2.3. `verifyNoMoreInteractions(mock)`: không có lời gọi **chưa được xác minh**

```java
import static org.mockito.Mockito.verifyNoMoreInteractions;

verify(gateway).isSettled("O-7");
verifyNoMoreInteractions(gateway);
```

Khác với `verifyNoInteractions`, `verifyNoMoreInteractions` **cho phép những tương tác đã được xác minh**, nhưng yêu cầu không còn tương tác chưa được xác minh nào. Nó thường được dùng sau các câu `verify(...)` và **không có nghĩa** “mock chưa từng được gọi”.

Ba mục tiêu cần phân biệt:

| Mục tiêu | API phù hợp |
| --- | --- |
| Không gọi `charge(...)` với đối số đã chọn | `verify(gateway, never()).charge(...)` |
| Không dùng `gateway` vào bất kỳ mục đích nào | `verifyNoInteractions(gateway)` |
| Sau khi verify các tương tác cho phép, không còn tương tác nào khác trên gateway | `verifyNoMoreInteractions(gateway)` |

`verifyNoMoreInteractions` có thể khiến test trở nên quá ràng buộc vào cấu trúc bên trong. Chỉ sử dụng khi **không có bất kỳ tương tác nào khác** là một điều kiện thuộc hợp đồng, chứ không phải để “siết chặt” tất cả test.

## 3. Ví dụ nghiệp vụ: phân biệt đọc trạng thái với thu tiền

Xét một service thanh toán có ba nhánh:

1. Đầu vào không hợp lệ: trả `INVALID_INPUT` **mà không gọi gateway**.
2. Đơn đã thanh toán: đọc trạng thái rồi trả `ALREADY_PAID` **mà không thu tiền lần nữa**.
3. Đơn chưa thanh toán: đọc trạng thái rồi gọi `charge` đúng một lần.

Mã ứng dụng:

```java
import java.util.Objects;

interface PaymentGateway {
    boolean isSettled(String orderId);
    void charge(String orderId, long amountInCents);
}

enum PaymentStatus {
    INVALID_INPUT,
    ALREADY_PAID,
    CHARGED
}

final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    PaymentStatus pay(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            return PaymentStatus.INVALID_INPUT;
        }

        if (gateway.isSettled(orderId)) {
            return PaymentStatus.ALREADY_PAID;
        }

        gateway.charge(orderId, amountInCents);
        return PaymentStatus.CHARGED;
    }
}
```

Service nhận dependency qua constructor để unit test có thể thay gateway thật bằng một Mockito mock. `PaymentStatus` là kết quả nghiệp vụ quan sát được. Sự khác nhau giữa ba nhánh sẽ quyết định **nên dùng loại negative verification nào**.

## 4. Test A: đơn đã thanh toán — cấm một phương thức, không cấm toàn bộ mock

JUnit 5 test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaymentServiceAlreadyPaidTest {
    @Test
    void checksStatusButDoesNotChargeAgain() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.isSettled("O-7")).thenReturn(true);

        PaymentStatus result =
            new PaymentService(gateway).pay("O-7", 1000L);

        assertEquals(PaymentStatus.ALREADY_PAID, result);
        verify(gateway).isSettled("O-7");
        verify(gateway, never()).charge(any(), anyLong());
    }
}
```

Test trên phát biểu đúng hai yêu cầu:

- Service **đã hỏi trạng thái** của đơn hàng `O-7`.
- Service **không được thu tiền** thêm, bất kể đối số có thể khác dự kiến.

**Không thay câu cuối thành `verifyNoInteractions(gateway)`.** Mệnh đề đó cấm cả `isSettled`, trong khi việc đọc trạng thái chính là phần cần thiết của nhánh `ALREADY_PAID`.

Việc vừa `verify(gateway).isSettled(...)` vừa `verify(gateway, never()).charge(...)` là hợp lý **nếu** hợp đồng của service yêu cầu xác nhận trạng thái trước khi bỏ qua thanh toán. Nếu chỉ có yêu cầu “không thu tiền lần hai”, assertion `ALREADY_PAID` và `never().charge(...)` có thể đã đủ; không nên xác minh mọi chi tiết thực thi chỉ vì Mockito cho phép.

## 5. Test B: đầu vào không hợp lệ — không được tương tác với gateway

Đối với dữ liệu sai, service phải dừng trước khi chạm tới cổng thanh toán. Đây mới là tình huống phù hợp với `verifyNoInteractions`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class PaymentServiceInvalidInputTest {
    @Test
    void rejectsInvalidInputWithoutTouchingGateway() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        PaymentService service = new PaymentService(gateway);

        PaymentStatus result = service.pay("", 1000L);

        assertEquals(PaymentStatus.INVALID_INPUT, result);
        verifyNoInteractions(gateway);
    }
}
```

Đây là một kiểm tra có ý nghĩa về **ranh giới với hệ thống ngoài**: service không được đọc trạng thái, thu tiền hoặc dùng một chức năng khác của gateway khi dữ liệu chưa hợp lệ.

Không cần stub `isSettled(...)` hoặc `charge(...)` cho test này: service không được gọi chúng. Thiết lập stub thừa làm test khó đọc; khi dùng `MockitoExtension` với strict stubbing, stub không được dùng còn có thể dẫn đến cảnh báo/lỗi không cần thiết.

### Tại sao `never().charge(...)` chưa đủ trong test này?

Giả sử mã ứng dụng bị sửa thành:

```java
// Cách xử lý sai: dữ liệu không hợp lệ nhưng vẫn truy cập gateway.
if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
    gateway.isSettled("UNKNOWN");
    return PaymentStatus.INVALID_INPUT;
}
```

Khi đó `verify(gateway, never()).charge(any(), anyLong())` **vẫn đạt** vì không có charge, nhưng service đã gọi `isSettled` không cần thiết. `verifyNoInteractions(gateway)` sẽ **phát hiện** vi phạm này. Chọn phép xác minh theo **chính sách thực sự muốn bảo vệ**.

## 6. Test C: đơn mới — xác minh tương tác cần có

Với đơn hợp lệ và chưa thanh toán, việc gọi `charge` là hành vi bắt buộc. Khi đó nên dùng phép xác minh khẳng định:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaymentServiceNewPaymentTest {
    @Test
    void chargesAnUnsettledOrder() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.isSettled("O-9")).thenReturn(false);
        PaymentService service = new PaymentService(gateway);

        PaymentStatus result = service.pay("O-9", 1500L);

        assertEquals(PaymentStatus.CHARGED, result);
        verify(gateway).charge("O-9", 1500L);
    }
}
```

`verify(gateway).charge(...)` mặc định tương đương `verify(gateway, times(1)).charge(...)` với đúng đối số. Không cần viết `never()` hay `verifyNoInteractions` cho nhánh đang được phép thu tiền.

Nếu thứ tự “đọc trạng thái **trước khi** charge” là một **yêu cầu độc lập**, Mockito còn có thể kiểm tra thứ tự:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(gateway);
order.verify(gateway).isSettled("O-9");
order.verify(gateway).charge("O-9", 1500L);
```

Ví dụ trên giả định phần tạo mock, stubbing và lời gọi `service.pay(...)` đã xảy ra trước đó. Chỉ dùng `InOrder` khi thứ tự là một phần của hợp đồng; nếu thứ tự chỉ là chi tiết cài đặt thì việc khóa chặt nó có thể khiến test vỡ sau một refactor vẫn đúng nghiệp vụ.

## 7. Bẫy thường gặp: `never()` bị giới hạn bởi **đối số**

Một phép xác minh phủ định không tự có nghĩa là “phương thức này chưa bao giờ được gọi với bất kỳ tham số nào”.

```java
// Chỉ cấm charge với chính orderId O-7.
verify(gateway, never()).charge(eq("O-7"), anyLong());
```

Phép xác minh này **không phát hiện** lời gọi `gateway.charge("O-8", 1000L)`. Nếu yêu cầu nghiệp vụ là **“tuyệt đối không charge bất kỳ đơn nào”**, điều kiện trên quá hẹp.

Viết phạm vi phủ định đúng:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(gateway, never()).charge(any(), anyLong());
```

Tại đây:

- `any()` chấp nhận cả đối số kiểu `String` có thể là `null` (theo cách dùng Mockito hiện đại); nó có phạm vi rộng hơn `anyString()`, vì `anyString()` thông thường chỉ khớp chuỗi khác `null`.
- `anyLong()` bao phủ mọi giá trị của tham số primitive `long`.
- Nếu một method có nhiều tham số và dùng argument matcher ở một tham số, phải dùng matcher cho **tất cả** tham số cùng lời gọi. `eq(...)` là cách biểu diễn giá trị cố định thành matcher.

**Phân biệt hai mục tiêu sau:**

| Ý định kiểm thử | Mệnh đề phù hợp |
| --- | --- |
| Không được thu tiền cho **đơn O-7** | `verify(gateway, never()).charge(eq("O-7"), anyLong())` |
| Không được gọi `charge` cho **bất kỳ đơn nào** | `verify(gateway, never()).charge(any(), anyLong())` |
| Không được gọi **bất kỳ phương thức nào** của gateway | `verifyNoInteractions(gateway)` |

Matcher càng rộng thì phép cấm một phương thức càng mạnh; tuy nhiên, ngay cả `never().charge(any(), anyLong())` vẫn **không cấm `isSettled(...)`**. Đó chính là ranh giới giữa **không gọi một phương thức** và **không gọi toàn bộ mock**.

## 8. Đừng nhầm `verifyNoMoreInteractions` với `verifyNoInteractions`

Xét nhánh `ALREADY_PAID` có một lời gọi `isSettled` hợp lệ:

```java
when(gateway.isSettled("O-7")).thenReturn(true);
new PaymentService(gateway).pay("O-7", 1000L);

verify(gateway).isSettled("O-7");
verifyNoMoreInteractions(gateway); // Có thể đạt: đã verify hết lời gọi thực tế.

// KHÔNG tương đương:
// verifyNoInteractions(gateway);   // Thất bại: đã gọi isSettled.
```

`verifyNoMoreInteractions` kiểm tra **không còn lời gọi chưa được verify**, còn `verifyNoInteractions` kiểm tra **không tồn tại lời gọi** ngay từ đầu. Việc `verify(gateway).isSettled(...)` đã thành công **không xóa lịch sử lời gọi** trên mock để khiến `verifyNoInteractions` đạt.

Ngược lại, nếu chỉ viết:

```java
verify(gateway, never()).charge(any(), anyLong());
verifyNoMoreInteractions(gateway);
```

thì `verifyNoMoreInteractions` vẫn có thể **thất bại** do `isSettled(...)` đã được gọi nhưng **chưa được verify**. Một phép `never()` thành công không làm cho lời gọi hợp lệ khác tự động trở thành đã xác minh.

### Cẩn thận khi lạm dụng `verifyNoMoreInteractions`

Ví dụ, sau này service bổ sung một lời gọi đọc trạng thái hợp lệ để phục vụ logging hoặc quan sát hệ thống. Nếu test trước đó luôn dùng `verifyNoMoreInteractions(gateway)` mà yêu cầu nghiệp vụ chỉ là “không charge lại”, test có thể hỏng dù tính đúng đắn của việc không thu tiền lần hai vẫn được giữ nguyên.

Hãy tự hỏi: **“Mọi lời gọi khác đều bị cấm thật sự, hay mình chỉ đang muốn test chặt hơn?”** Nếu không có quy định cấm tương tác khác, chỉ cần `never().charge(...)` và các assertion nghiệp vụ phù hợp.

## 9. Phạm vi một mock và nhiều mock

`verifyNoInteractions(gateway)` chỉ quan sát **instance mock `gateway`** được truyền vào. Nó không kiểm tra mọi dependency trong ứng dụng. Nếu service nhận cả một mock audit riêng:

```java
interface AuditPort {
    void record(String message);
}
```

thì việc không tương tác với payment gateway **không có nghĩa** audit cũng không được gọi. Hai yêu cầu khác nhau:

```java
verifyNoInteractions(gateway); // Chỉ cấm các lời gọi đến gateway.

// Chỉ dùng khi hợp đồng yêu cầu cả hai dependency không nhận lời gọi:
verifyNoInteractions(gateway, auditPort);
```

Hai dòng trên là ví dụ về các **cách chọn phạm vi khác nhau**; `auditPort` giả định là mock đã được tạo trong test thực tế. Nếu nghiệp vụ cho phép ghi audit khi từ chối đầu vào sai nhưng không cho phép gọi gateway, đừng vô tình áp dụng mệnh đề phủ định cho audit.

Nếu cùng một mock được đưa vào nhiều thành phần của fixture, tương tác từ bất kỳ thành phần nào sử dụng **chính instance đó** đều có thể bị Mockito ghi nhận. Vì vậy, mock nên được tạo mới cho từng test; tránh dùng shared mock `static` rồi suy đoán các tương tác đều do phương thức nghiệp vụ đang kiểm thử gây ra.

## 10. Tương tác trước khi bắt đầu test và cách thiết kế fixture

Một test tốt không nên phải phân biệt mơ hồ giữa “lời gọi do setup tạo” và “lời gọi do service cần kiểm tra tạo”. Ví dụ, trong `@BeforeEach`, nếu fixture tự gọi `gateway.isSettled(...)` để dựng trạng thái, `verifyNoInteractions(gateway)` ở cuối test sẽ thấy gateway đã bị gọi, mặc dù service của test có thể không hề chạm vào nó.

Để giữ ranh giới rõ:

1. Tạo mock và cấu hình stubbing trong setup; **tránh tự gọi các method của mock như hành vi nghiệp vụ** chỉ để chuẩn bị dữ liệu.
2. Gọi đúng phương thức của **system under test (SUT)** trong thân test.
3. Assert kết quả quan sát được rồi verify tương tác cần thiết.
4. Đối với điều kiện phủ định “không được chạm vào gateway”, dùng một mock mới, sạch cho mỗi test.

Mockito có `clearInvocations(...)` để xóa lịch sử lời gọi khi thực sự cần, nhưng dùng thường xuyên để “làm sạch” fixture dễ che việc setup đang gây ra tác dụng phụ. Trong đa số unit test, đơn giản nhất vẫn là **mỗi test tự tạo mock** và kiểm tra đúng một kịch bản.

Không nên dùng `reset(mock)` như thói quen: nó xóa cả stubbing và thông tin tương tác, khiến test khó đọc và dễ sai ngữ nghĩa. Nếu cảm thấy cần reset nhiều lần, hãy xem lại việc chia test thành các kịch bản độc lập.

## 11. Từ negative verification đến test bền vững khi refactor

Đối với test double trong unit test, mỗi loại phục vụ một mục đích khác nhau:

- **Stub**: trả dữ liệu đã sắp xếp trước, ví dụ `isSettled("O-7")` trả `true`.
- **Mock**: ghi nhận các lời gọi để `verify(...)` kiểm tra các tương tác thuộc hợp đồng.
- **Dummy**: chỉ điền vào dependency khi không cần sử dụng.
- **Fake**: bản triển khai đơn giản có hành vi hoặc trạng thái có chủ đích.
- **Spy**: bao quanh đối tượng có hành vi thực, nên các lời gọi chưa stub có thể chạy mã thật.

Trong ví dụ thanh toán, `when(gateway.isSettled(...)).thenReturn(...)` dùng mock như một **stub** tại phương thức kiểm tra trạng thái. `verify(gateway, never()).charge(...)` dùng chính mock đó để kiểm tra một **ràng buộc tương tác quan trọng**.

Không phải test nào cũng cần mock verification. Nếu lớp đang test thuần túy tính toán giá trị, hãy ưu tiên assertion trên kết quả. Chỉ thêm `never()` hoặc `verifyNoInteractions` khi việc **không gọi ra ngoài** có ý nghĩa nghiệp vụ, bảo mật, dữ liệu hoặc hiệu năng rõ ràng.

### Chọn chính xác điều kiện phủ định

```mermaid
flowchart TD
    A["Cần chứng minh không có hành vi bên ngoài?"] --> B{"Cấm mọi lời gọi trên dependency?"}
    B -- "Có" --> C["verifyNoInteractions(mock)"]
    B -- "Không" --> D{"Cấm một method / một loại đối số?"}
    D -- "Có" --> E["verify(mock, never()).method(matchers)"]
    D -- "Không" --> F["Ưu tiên assertion kết quả; xem lại nhu cầu verify"]
    E --> G["Kiểm tra phạm vi matchers có đủ rộng"]
    C --> H["Xác nhận mock chưa bị gọi trong fixture"]
```

Một thay đổi nội bộ hợp lệ như tách `isSettled(...)` thành hai bước đọc cache và kiểm tra dữ liệu có thể làm hỏng các test verify quá chi tiết. Ngược lại, việc bất ngờ gọi `charge(...)` trong nhánh đã thanh toán là thay đổi **không hợp lệ** và cần bị test phát hiện. Phân biệt hai loại thay đổi này là mục tiêu của **kiểm thử tương tác vừa đủ**.

## 12. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `verifyNoInteractions(gateway)` khi service buộc phải đọc trạng thái | Test thất bại dù service đúng | Dùng `never().charge(...)`; verify đọc trạng thái chỉ khi cần |
| Dùng `never().charge(eq("O-7"), anyLong())` để cấm tất cả giao dịch | Bỏ lọt charge với orderId khác | Dùng matcher đủ rộng, ví dụ `any()` và `anyLong()` |
| Dùng `verifyNoInteractions` để diễn đạt “không còn lời gọi khác” | Nhầm yêu cầu zero interactions với zero *unverified* interactions | Nếu thực sự cần, dùng `verifyNoMoreInteractions` sau các verify hợp lệ |
| Gọi `verifyNoMoreInteractions` sau mỗi test | Test quá gắn với mọi chi tiết triển khai | Chỉ dùng khi không có tương tác khác là hợp đồng |
| Không assert kết quả nghiệp vụ, chỉ `never()` | Test có thể đạt cả khi service không làm gì | Assert kết quả và chỉ verify ràng buộc bên ngoài cần bảo vệ |
| Gọi matcher quá hẹp như `anyString()` trong khi `null` cũng cần bị cấm | Có thể bỏ lọt lời gọi với null | Chọn matcher phù hợp phạm vi; xem khác biệt `any()` và `anyString()` |
| Dùng chung mock qua nhiều test hoặc gọi mock trong setup | Lịch sử lời gọi làm negative verification khó hiểu | Tạo mock riêng theo test, giữ fixture tối giản |
| `verifyNoInteractions` trên mọi mock phụ thuộc | Cấm cả audit/metrics hợp lệ không liên quan | Chỉ liệt kê đúng những mock phải không bị gọi |

## 13. Tự kiểm tra kiến thức

**Câu 1.** `PaymentGateway` đã nhận một lời gọi `isSettled("O-7")` và không nhận `charge(...)`. Phép kiểm tra nào đạt?

**Trả lời:** `verify(gateway, never()).charge(any(), anyLong())` đạt; `verifyNoInteractions(gateway)` thất bại vì đã có lời gọi `isSettled`.

**Câu 2.** `verify(gateway, times(0)).charge(eq("O-7"), anyLong())` có giống `verifyNoInteractions(gateway)` không?

**Trả lời:** Không. Câu đầu chỉ cấm `charge` với orderId `O-7`, còn câu sau cấm mọi lời gọi trên gateway.

**Câu 3.** Sau khi gọi `isSettled`, bạn đã chạy `verify(gateway).isSettled("O-7")`. `verifyNoInteractions(gateway)` có thể đạt nhờ lời gọi đã được verify không?

**Trả lời:** Không. `verify` không xóa lịch sử tương tác. `verifyNoMoreInteractions` mới là API kiểm tra không còn lời gọi chưa được xác minh.

**Câu 4.** Một nhánh kiểm tra dữ liệu không hợp lệ không được phép gọi bất kỳ method nào trên gateway. Bạn chọn gì?

**Trả lời:** `verifyNoInteractions(gateway)`, đặt sau khi chạy service và assert kết quả từ chối đầu vào.

**Câu 5.** Vì sao `never().charge(eq("O-7"), anyLong())` có thể bỏ lọt một lỗi thu tiền?

**Trả lời:** Nó không cấm `charge("O-8", ...)`. Nếu yêu cầu là không charge cho bất kỳ đơn nào, hãy dùng matcher đủ rộng ở mọi tham số.

**Câu 6.** Khi nào việc dùng `verifyNoMoreInteractions` hợp lý?

**Trả lời:** Khi hợp đồng của một kịch bản thực sự chỉ cho phép một tập tương tác xác định và **mọi tương tác khác đều bị cấm**. Không dùng mặc định chỉ để làm test chặt hơn.

**Ghi nhớ:** `verify(mock, never()).method(...)` phát biểu **“không có lời gọi phù hợp với phương thức và đối số này”**; `verifyNoInteractions(mock)` phát biểu **“mock này không nhận bất kỳ tương tác nào”**. `verifyNoMoreInteractions(mock)` lại phát biểu **“không còn tương tác chưa được verify”**. Chọn đúng phạm vi phủ định theo hợp đồng nghiệp vụ, sử dụng matcher đủ rộng khi cần, và ưu tiên assertion trên kết quả quan sát được để giữ unit test Mockito ổn định sau refactor.
