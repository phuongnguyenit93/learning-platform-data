# Thiết kế ranh giới bằng interface và tránh tạo interface không cần thiết

## 1. Vì sao thiết kế ảnh hưởng đến khả năng kiểm thử?

Một unit test dễ viết khi lớp cần kiểm thử có thể được tạo độc lập, nhận dữ liệu đầu vào rõ ràng và không buộc test phải gọi mạng, mở file, truy cập database hoặc phụ thuộc vào trạng thái dùng chung. Khả năng đó thường đến từ cách ta **đặt ranh giới giữa quy tắc nghiệp vụ và những thành phần cung cấp dịch vụ bên ngoài**.

Trong Java, `interface` là một cách biểu diễn ranh giới: lớp nghiệp vụ phụ thuộc vào một vai trò mà nó cần, còn implementation cụ thể quyết định vai trò đó được thực hiện bằng HTTP client, database, hệ thống gửi email hay một test double. Test có thể thay implementation bằng stub, fake hoặc mock để kiểm soát tình huống.

Tuy nhiên, tạo interface cho mọi class không tự động làm thiết kế tốt hơn. Một interface chỉ hữu ích khi nó thể hiện một hợp đồng có ý nghĩa với bên sử dụng. Nếu chỉ tạo thêm một tầng tên gọi cho một class ổn định, không có nhu cầu thay thế hoặc cô lập, thiết kế sẽ dài hơn mà không tăng khả năng kiểm thử.

Ví dụ trong một ứng dụng đặt hàng:

```mermaid
flowchart LR
    T[JUnit test] --> U[CheckoutService]
    U -->|PaymentGateway| P[Stub / mock trong unit test]
    A[Ứng dụng chạy thật] --> U
    U -->|PaymentGateway| G[Payment adapter]
    G --> X[Nhà cung cấp thanh toán]
```

`CheckoutService` cần khả năng thanh toán. Nó không cần biết SDK nào đang được dùng, endpoint nằm ở đâu hay cách xác thực với nhà cung cấp. `PaymentGateway` mô tả đúng nhu cầu của use case; adapter hiện thực hợp đồng đó trong môi trường chạy thật, còn test cung cấp một implementation phù hợp với kịch bản.

## 2. Nhận diện ranh giới đáng để tách

Hãy bắt đầu từ câu hỏi: **phần nào có thể thay đổi hoặc tạo tác động bên ngoài, trong khi quy tắc nghiệp vụ cần kiểm thử vẫn giữ nguyên?** Các ứng viên thường gặp gồm:

- Gọi dịch vụ HTTP, cổng thanh toán hoặc API của đối tác.
- Đọc/ghi database, filesystem, object storage hoặc message broker.
- Gửi email, SMS, thông báo hoặc phát sự kiện.
- Đọc thời gian hệ thống, số ngẫu nhiên hoặc cấu hình môi trường khi các yếu tố đó ảnh hưởng đến kết quả.
- Một chính sách có nhiều cách triển khai thực sự, được lựa chọn theo cấu hình hoặc theo loại nghiệp vụ.

Những thành phần này thường có ít nhất một đặc điểm: có side effect, phụ thuộc hạ tầng, khó tái hiện ổn định trong unit test, hoặc có nhiều implementation hợp lệ. Một interface nhỏ giúp lớp nghiệp vụ phụ thuộc vào **điều nó cần**, thay vì chi tiết của một nhà cung cấp cụ thể.

Ngược lại, một hàm tính toán thuần túy, một value object hoặc một class nhỏ có hành vi ổn định thường có thể được dùng trực tiếp. Ta có thể kiểm thử nó bằng input/output thật mà không cần tạo mock. Ví dụ `Money`, `OrderLine` hoặc hàm tính giảm giá không cần interface chỉ để Mockito có thể thay thế chúng.

## 3. Tách phụ thuộc đang bị tạo bên trong lớp

Giả sử `CheckoutService` tự tạo SDK thanh toán:

```java
final class CheckoutService {
    private final AcmePaymentClient client = new AcmePaymentClient();

    PaymentStatus checkout(String orderId, long totalVnd) {
        AcmePaymentResponse response = client.pay(orderId, totalVnd);
        return response.isApproved()
                ? PaymentStatus.APPROVED
                : PaymentStatus.DECLINED;
    }
}
```

Lớp này đang tự quyết định implementation cụ thể. Unit test muốn kiểm tra quy tắc của `checkout` phải tìm cách thay `AcmePaymentClient`, có thể phải gọi dịch vụ thật hoặc dựa vào kỹ thuật thay thế tĩnh/phức tạp. Nó cũng bị gắn với kiểu phản hồi của nhà cung cấp.

Ta có thể đưa phụ thuộc ra ngoài bằng constructor injection và định nghĩa một hợp đồng theo ngôn ngữ của ứng dụng:

```java
enum PaymentStatus {
    APPROVED,
    DECLINED
}

final class PaymentResult {
    private final PaymentStatus status;

    PaymentResult(PaymentStatus status) {
        this.status = status;
    }

    PaymentStatus status() {
        return status;
    }
}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountVnd);
}

final class CheckoutService {
    private final PaymentGateway paymentGateway;

    CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    PaymentStatus checkout(String orderId, long totalVnd) {
        if (totalVnd <= 0) {
            throw new IllegalArgumentException("Total must be positive");
        }

        PaymentResult result = paymentGateway.charge(orderId, totalVnd);
        return result.status();
    }
}
```

Giờ `CheckoutService` chỉ phụ thuộc `PaymentGateway`. Nó kiểm tra điều kiện của use case, gửi yêu cầu thanh toán và sử dụng kết quả theo hợp đồng. Chi tiết SDK được đặt ở adapter:

```java
final class AcmePaymentAdapter implements PaymentGateway {
    private final AcmePaymentClient client;

    AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(String orderId, long amountVnd) {
        AcmePaymentResponse response = client.pay(orderId, amountVnd);
        PaymentStatus status = response.isApproved()
                ? PaymentStatus.APPROVED
                : PaymentStatus.DECLINED;
        return new PaymentResult(status);
    }
}
```

Adapter chuyển đổi hợp đồng của nhà cung cấp sang kiểu dữ liệu mà ứng dụng hiểu. Nhờ vậy, SDK và DTO bên ngoài không lan vào logic nghiệp vụ. Khi đổi nhà cung cấp, ta có thể viết adapter khác mà không cần thay đổi `CheckoutService`, miễn là hợp đồng ứng dụng vẫn đáp ứng yêu cầu.

Trong ứng dụng thật, nơi khởi tạo và nối các implementation thường là **composition root**: điểm cấu hình tạo adapter cụ thể rồi truyền nó vào use case. Ví dụ minh họa:

```java
PaymentGateway gateway = new AcmePaymentAdapter(new AcmePaymentClient());
CheckoutService checkoutService = new CheckoutService(gateway);
```

Việc dùng `new` không phải lúc nào cũng xấu. Tạo value object cục bộ là bình thường; điều cần tránh là để use case tự tạo và khóa chặt vào một phụ thuộc hạ tầng mà test hoặc môi trường khác cần thay thế.

## 4. Kiểm thử qua ranh giới interface

Khi phụ thuộc được truyền vào constructor, test có thể cung cấp một stub bằng Mockito. Trong ví dụ sau, test chỉ quan tâm trạng thái thanh toán được trả về và kết quả use case:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void returnsApprovedWhenGatewayApprovesPayment() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.charge(anyString(), anyLong()))
                .thenReturn(new PaymentResult(PaymentStatus.APPROVED));

        CheckoutService service = new CheckoutService(gateway);

        PaymentStatus status = service.checkout("ORD-7", 250_000L);

        assertEquals(PaymentStatus.APPROVED, status);
    }
}
```

Ở đây, Mockito tạo một mock object nhưng test dùng nó **với vai trò stub**: lời gọi `charge(...)` trả về một kết quả đã sắp đặt. Assertion tập trung vào kết quả nghiệp vụ. Dùng `anyString()` và `anyLong()` là phù hợp trong test này vì mục tiêu chưa phải xác minh nội dung request.

Nếu nội dung yêu cầu gửi đi là một phần của hợp đồng, ta nên kiểm tra nó một cách rõ ràng. Ví dụ, yêu cầu của use case quy định phải gửi đúng mã đơn và tổng tiền:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutRequestTest {
    @Test
    void sendsOrderIdAndTotalToPaymentGateway() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.charge(anyString(), anyLong()))
                .thenReturn(new PaymentResult(PaymentStatus.APPROVED));
        CheckoutService service = new CheckoutService(gateway);

        service.checkout("ORD-7", 250_000L);

        ArgumentCaptor<String> orderId = ArgumentCaptor.forClass(String.class);
        ArgumentCaptor<Long> amount = ArgumentCaptor.forClass(Long.class);
        verify(gateway).charge(orderId.capture(), amount.capture());

        assertEquals("ORD-7", orderId.getValue());
        assertEquals(250_000L, amount.getValue());
    }
}
```

`verify(...)` ở đây có ý nghĩa vì gửi đúng yêu cầu thanh toán là hành vi cần đảm bảo. Không nên thêm `verifyNoMoreInteractions(...)` hoặc xác minh mọi lời gọi phụ trợ theo thói quen; mỗi kỳ vọng tương tác cần gắn với một yêu cầu có thể giải thích được.

## 5. Interface nên nhỏ và nói đúng vai trò

Một interface tốt mô tả điều **consumer cần**, không sao chép toàn bộ API của implementation. Ví dụ, use case chỉ cần khả năng thu tiền thì `PaymentGateway` có thể chỉ có `charge(...)`. Không cần đưa mọi thao tác quản trị tài khoản, cấu hình SDK, truy vấn báo cáo hay xử lý webhook vào cùng interface nếu `CheckoutService` không dùng chúng.

Hãy tránh interface tổng quát như `ExternalService`, `CommonManager` hoặc `IService` với nhiều phương thức không liên quan. Chúng làm consumer phụ thuộc vào một hợp đồng rộng và khiến test phải quan tâm đến nhiều hành vi không thuộc trách nhiệm của nó. Tên theo vai trò nghiệp vụ như `PaymentGateway`, `OrderRepository` hoặc `NotificationSender` giúp hợp đồng dễ hiểu hơn.

Một interface nhỏ cũng giúp tránh việc test double phải triển khai quá nhiều phương thức vô nghĩa. Nếu một class tiêu thụ chỉ cần một phần của API lớn, hãy cân nhắc tách hợp đồng theo vai trò mà consumer thực sự sử dụng. Đừng tách máy móc đến mức mỗi phương thức thành một interface riêng; các phương thức nên ở cùng nhau khi chúng mô tả một khả năng thống nhất.

## 6. Khi nào nên tạo interface, khi nào không?

| Tình huống | Hướng thiết kế thường phù hợp | Lý do |
| --- | --- | --- |
| Gọi cổng thanh toán hoặc API bên ngoài | Interface theo vai trò + adapter | Cần cô lập side effect và che chi tiết nhà cung cấp |
| Repository truy cập database | Interface theo nhu cầu use case + implementation hạ tầng | Có thể kiểm thử use case với fake/stub và kiểm thử adapter riêng |
| Gửi email hoặc phát message | Interface hẹp như `NotificationSender` | Test không cần gửi thông điệp thật |
| Một phép tính thuần túy, ổn định | Dùng class/hàm thật | Dữ liệu xác định, không có hạ tầng cần thay thế |
| Value object hoặc DTO | Dùng trực tiếp | Mock đối tượng dữ liệu làm test khó đọc và ít giá trị |
| Một class nội bộ nhỏ, một implementation ổn định, không có nhu cầu thay thế | Thường chưa cần interface | Abstraction không tạo thêm seam hữu ích |
| Có nhiều chiến lược hợp lệ được lựa chọn theo nghiệp vụ | Interface hoặc abstraction theo chiến lược | Các implementation biểu diễn biến thể thực sự |

Đừng áp dụng quy tắc "chỉ có một implementation thì xóa interface" một cách cứng nhắc. Một cổng thanh toán có thể hiện chỉ dùng một nhà cung cấp nhưng vẫn là ranh giới hạ tầng quan trọng, đáng được mô tả bằng interface để use case có thể kiểm thử độc lập. Ngược lại, việc dự đoán mơ hồ rằng một class có thể có nhiều implementation trong tương lai chưa đủ lý do để tạo abstraction ngay hôm nay.

Hãy cân nhắc ba câu hỏi trước khi tạo interface:

1. Consumer có cần được tách khỏi một công nghệ, side effect hoặc biến thể cụ thể không?
2. Hợp đồng có thể được diễn đạt ngắn gọn bằng ngôn ngữ của consumer không?
3. Có ít nhất một cách thay thế có giá trị thực tế, như adapter khác, fake trong test hoặc implementation theo cấu hình không?

Nếu cả ba câu trả lời đều là "không", hãy giữ thiết kế đơn giản và tạo abstraction khi xuất hiện nhu cầu thật.

## 7. Những cách làm giảm khả năng kiểm thử

### Tự khởi tạo phụ thuộc hạ tầng bên trong use case

`new HttpClient()`, `new JdbcRepository(...)` hoặc `new VendorSdk(...)` bên trong logic nghiệp vụ khiến test khó thay thế phụ thuộc. Đưa chúng vào constructor để ranh giới được thể hiện ngay trong chữ ký của class.

### Dùng service locator hoặc singleton toàn cục

Một lớp lấy phụ thuộc từ registry tĩnh hoặc singleton có thể trông như không cần constructor, nhưng phụ thuộc đã bị ẩn. Test phải thay trạng thái toàn cục hoặc dọn dẹp sau mỗi lần chạy. Constructor injection làm phụ thuộc hiển thị và giúp mỗi test tự tạo một đối tượng với các collaborator riêng.

### Tạo interface chỉ để có thể mock mọi thứ

Mock `Order`, `Money`, `List` hoặc một phép tính đơn giản thường làm test dài và che khuất quy tắc đang kiểm tra. Dùng đối tượng thật cho dữ liệu và logic thuần túy; dành test double cho ranh giới có hành vi cần kiểm soát.

### Đưa kiểu dữ liệu của nhà cung cấp vào domain

Nếu `CheckoutService` nhận `AcmePaymentResponse` hoặc trả trực tiếp DTO từ SDK, nó đã phụ thuộc vào công nghệ bên ngoài dù có interface. Adapter nên chuyển đổi request/response sang kiểu dữ liệu thuộc ngôn ngữ ứng dụng.

### Tạo một interface khổng lồ

Một interface có nhiều trách nhiệm làm mọi consumer bị ràng buộc vào API không cần thiết. Tách theo vai trò consumer và giữ hợp đồng nhỏ, nhưng chỉ khi các vai trò đó có ý nghĩa độc lập.

## 8. Kiểm thử từng lớp ở đúng ranh giới

Khi thiết kế đã có ranh giới, có thể phân chia kiểm thử như sau:

- **Unit test use case:** Dùng stub/fake/mock cho interface để kiểm tra quy tắc nghiệp vụ, nhánh lỗi và dữ liệu gửi qua ranh giới.
- **Unit test adapter:** Kiểm tra việc chuyển đổi giữa hợp đồng ứng dụng và kiểu dữ liệu của nhà cung cấp bằng các thành phần có thể kiểm soát.
- **Integration test:** Kiểm tra adapter với database, HTTP service hoặc môi trường thử nghiệm thực tế để xác nhận cấu hình, giao thức và mapping hoạt động đúng.

Mock `PaymentGateway` chứng minh `CheckoutService` sử dụng hợp đồng như mong đợi; nó không chứng minh API của nhà cung cấp đang hoạt động hay adapter chuyển đổi JSON chính xác. Những điều đó cần test ở ranh giới tích hợp tương ứng.

## 9. Quy trình áp dụng vào một class khó kiểm thử

1. **Tìm phụ thuộc:** Liệt kê các lời gọi ra database, mạng, file, thời gian hệ thống hoặc thành phần bên ngoài.
2. **Xác định trách nhiệm:** Phân biệt quy tắc nghiệp vụ của class với thao tác hạ tầng.
3. **Đặt hợp đồng theo nhu cầu:** Tạo interface nhỏ với tên và kiểu dữ liệu thuộc ngôn ngữ của ứng dụng.
4. **Tiêm phụ thuộc:** Nhận interface qua constructor; để composition root tạo implementation thật.
5. **Viết test use case:** Dùng stub/fake để điều khiển đầu vào gián tiếp và assert kết quả nghiệp vụ.
6. **Kiểm tra tương tác có chọn lọc:** Dùng `verify` hoặc `ArgumentCaptor` khi dữ liệu/lời gọi gửi ra là một phần của hợp đồng.
7. **Đánh giá abstraction:** Nếu interface không biểu diễn ranh giới hay biến thể hữu ích, cân nhắc bỏ nó; nếu hợp đồng quá rộng, thu hẹp theo consumer.

### Bài tập tự kiểm tra

Một class `ReportService` vừa tính tổng doanh thu, vừa tự mở kết nối database và ghi file CSV. Hãy xác định:

1. Phần nào là quy tắc nghiệp vụ có thể kiểm thử bằng dữ liệu thật?
2. Những ranh giới nào nên được tiêm qua constructor để test không cần database hoặc filesystem?
3. Interface nên đặt tên theo vai trò nào, và mỗi interface cần bao nhiêu phương thức?
4. Test nào nên dùng fake/stub, test nào cần integration test?

Một hướng trả lời hợp lý là giữ phép tính doanh thu trong logic thuần túy; tách việc đọc dữ liệu thành một repository theo nhu cầu báo cáo và tách việc xuất file thành một cổng ghi báo cáo nếu đây là side effect cần thay thế. Không cần tạo interface cho từng phép tính nhỏ hoặc từng value object. Unit test có thể dùng fake repository và stub writer để kiểm tra quy tắc; integration test kiểm tra adapter database và phần ghi file thật.

**Ghi nhớ:** Thiết kế dễ kiểm thử bắt đầu từ ranh giới rõ ràng và phụ thuộc được truyền vào. Hãy dùng interface để biểu diễn một vai trò có ý nghĩa, giữ hợp đồng vừa đủ cho consumer và chỉ tạo abstraction khi nó giúp cô lập side effect, thay implementation hoặc diễn đạt một biến thể thực sự. Test double là công cụ kiểm tra qua ranh giới đó; số lượng interface không phải thước đo chất lượng thiết kế.
