# Tạo mock thủ công và truyền vào đối tượng đang kiểm thử

## 1. Mục tiêu: tự kiểm soát phụ thuộc trong unit test đầu tiên

Trong unit test Java, lớp cần kiểm thử (*system under test*, **SUT**) thường cộng tác với một thành phần khác để gửi email, ghi database hoặc gọi API. Nếu SUT tự khởi tạo thành phần thật, test có thể phụ thuộc mạng, dữ liệu bên ngoài và thời gian chạy. Một **test double** cho phép thay thành phần đó bằng đối tượng do test kiểm soát.

**Mock thủ công** (*hand-written mock*) là một class do ta tự viết, triển khai hợp đồng của phụ thuộc và cho phép test **đặt kỳ vọng về lời gọi**, ghi nhận các lời gọi thực tế rồi so sánh. Ta có thể kiểm tra SUT đã gửi đúng dữ liệu, đúng số lần, hoặc không gửi gì trong nhánh cần bỏ qua. Đây là cách hiểu trực tiếp về kiểm thử tương tác trước khi sử dụng `Mockito.mock(...)`, `verify(...)` và `ArgumentCaptor`.

Trong bài này, ta sẽ:

1. Tách hành vi gửi xác nhận đơn hàng khỏi quy tắc nghiệp vụ bằng một interface nhỏ.
2. Truyền mock thủ công vào SUT qua constructor (*constructor injection*).
3. Viết JUnit Jupiter test xác minh nhánh gửi, nhánh không gửi và đầu vào không hợp lệ.
4. Biết khi nào kiểm tra tương tác là hữu ích và khi nào nên dùng stub/fake hoặc kiểm tra kết quả trực tiếp.

Ví dụ cốt lõi chỉ cần **Java 17 và JUnit Jupiter 5**, không yêu cầu thư viện Mockito để tạo mock. Mockito sẽ xuất hiện ở phần so sánh cuối bài.

## 2. Bài toán: chỉ gửi xác nhận cho đơn đã thanh toán

Giả sử quy tắc nghiệp vụ là:

- Với đơn có `orderId` và email hợp lệ theo điều kiện tối thiểu *không rỗng*, nếu `paid == true` thì phải gửi **đúng một** thông báo xác nhận với chính `orderId` và email được cung cấp.
- Nếu `paid == false` thì không gửi thông báo.
- Nếu thiếu `orderId` hoặc email thì báo `IllegalArgumentException` và không gọi thành phần gửi.

Kiểm tra email có định dạng hợp lệ hay tồn tại thật nằm ngoài phạm vi ví dụ. Thực tế, dịch vụ đăng ký/đặt hàng có thể có thêm lớp kiểm tra dữ liệu chuyên biệt.

```mermaid
flowchart LR
    T[JUnit test] -->|orderId, email, paid| S[OrderConfirmationService]
    S -->|sendConfirmation khi paid| I[ConfirmationSender]
    I -.-> M[Mock thủ công trong test]
    I -.-> P[Email adapter trong ứng dụng thật]
    M -->|Lưu lời gọi và đối số| V[Test xác minh kỳ vọng]
```

Ranh giới `ConfirmationSender` đại diện cho **khả năng gửi xác nhận** mà SUT cần. Trong ứng dụng thật, implementation có thể gọi SMTP hoặc HTTP. Trong unit test, ta truyền một mock chỉ ghi nhận lời gọi, nên không có email thật nào được gửi.

### 2.1. Hợp đồng phụ thuộc: `ConfirmationSender.java`

Giả sử cấu trúc thư mục dự án như sau:

```text
src/
  main/java/com/example/orders/
    ConfirmationSender.java
    OrderConfirmationService.java
  test/java/com/example/orders/
    OrderConfirmationServiceTest.java
```

Đặt interface trong `src/main/java/com/example/orders/ConfirmationSender.java`:

```java
package com.example.orders;

public interface ConfirmationSender {
    void sendConfirmation(String orderId, String recipientEmail);
}
```

Phương thức trả về `void` vì ở ví dụ này hành vi đáng quan tâm là **gửi đúng thông báo**, không phải dữ liệu trả về từ người gửi. Việc phụ thuộc được mô tả bằng interface cũng giúp thay đổi cách gửi mà không cần sửa logic xác nhận đơn hàng.

### 2.2. Đối tượng đang kiểm thử: `OrderConfirmationService.java`

```java
package com.example.orders;

import java.util.Objects;

public final class OrderConfirmationService {
    private final ConfirmationSender sender;

    public OrderConfirmationService(ConfirmationSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    public void confirmPaidOrder(String orderId,
                                 String recipientEmail,
                                 boolean paid) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (recipientEmail == null || recipientEmail.isBlank()) {
            throw new IllegalArgumentException("recipientEmail is required");
        }

        if (!paid) {
            return;
        }

        sender.sendConfirmation(orderId, recipientEmail);
    }
}
```

Điểm then chốt nằm ở constructor `OrderConfirmationService(ConfirmationSender sender)`: **caller quyết định implementation**. Mã production có thể tạo `OrderConfirmationService(new SmtpConfirmationSender(...))` ở nơi ghép nối phụ thuộc; test có thể thay bằng `ManualConfirmationSenderMock`. Ví dụ không cần hiện thực `SmtpConfirmationSender` vì unit test chỉ kiểm tra hành vi của `OrderConfirmationService`.

## 3. Viết mock thủ công: lưu kỳ vọng và lời gọi thực tế

Một mock thủ công đơn giản cần ba phần:

1. **Kỳ vọng** do test thiết lập trước khi thực thi SUT, chẳng hạn `expectSend("ORD-42", "buyer@example.com")`.
2. **Lời gọi thực tế** được ghi lại khi SUT gọi `sendConfirmation(...)`.
3. **Xác minh** so sánh hai tập lời gọi để kiểm tra nội dung và số lần gọi.

Để bài test dễ chép vào dự án, ta đặt mock làm nested class trong chính file test. Mock sử dụng hai danh sách và một Java `record` để lưu đối số; `record` cung cấp so sánh theo giá trị, nên hai lời gọi có cùng dữ liệu được coi là bằng nhau.

```java
private static final class ManualConfirmationSenderMock
        implements ConfirmationSender {

    private record SendCall(String orderId, String recipientEmail) {}

    private final List<SendCall> expectedCalls = new ArrayList<>();
    private final List<SendCall> actualCalls = new ArrayList<>();

    void expectSend(String orderId, String recipientEmail) {
        expectedCalls.add(new SendCall(orderId, recipientEmail));
    }

    @Override
    public void sendConfirmation(String orderId, String recipientEmail) {
        actualCalls.add(new SendCall(orderId, recipientEmail));
    }

    void verify() {
        assertEquals(expectedCalls, actualCalls,
                "Confirmation calls differ from expectations");
    }
}
```

Đoạn trên là **thành phần của class test** ở mục tiếp theo, không cần tạo file Java riêng. Chú ý không có thư viện mocking nào được gọi: `ManualConfirmationSenderMock` đơn thuần là Java class triển khai `ConfirmationSender`.

Việc so sánh toàn bộ `List` có ý nghĩa ở đây vì hợp đồng yêu cầu **đúng một thông báo**. Với nhiều thông báo, so sánh danh sách còn kiểm tra thứ tự; nếu thứ tự không thuộc yêu cầu nghiệp vụ, ta nên thiết kế assertion khác để tránh test thất bại vô cớ khi thay đổi thứ tự xử lý.

## 4. Viết JUnit test hoàn chỉnh

Đặt nội dung dưới đây trong `src/test/java/com/example/orders/OrderConfirmationServiceTest.java`. Đây là phiên bản đầy đủ, bao gồm mock thủ công vừa giới thiệu:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderConfirmationServiceTest {
    @Test
    void paidOrderSendsExactlyOneConfirmation() {
        // Arrange: kỳ vọng một lời gọi với đúng đối số.
        ManualConfirmationSenderMock sender = new ManualConfirmationSenderMock();
        sender.expectSend("ORD-42", "buyer@example.com");
        OrderConfirmationService service = new OrderConfirmationService(sender);

        // Act: chạy SUT, không gửi email thực.
        service.confirmPaidOrder("ORD-42", "buyer@example.com", true);

        // Assert: kiểm tra lời gọi thực tế so với kỳ vọng.
        sender.verify();
    }

    @Test
    void unpaidOrderDoesNotSendConfirmation() {
        ManualConfirmationSenderMock sender = new ManualConfirmationSenderMock();
        OrderConfirmationService service = new OrderConfirmationService(sender);

        service.confirmPaidOrder("ORD-43", "buyer@example.com", false);

        // Không đặt expectSend: danh sách kỳ vọng phải rỗng.
        sender.verify();
    }

    @Test
    void missingOrderIdFailsWithoutSendingConfirmation() {
        ManualConfirmationSenderMock sender = new ManualConfirmationSenderMock();
        OrderConfirmationService service = new OrderConfirmationService(sender);

        assertThrows(IllegalArgumentException.class,
                () -> service.confirmPaidOrder("", "buyer@example.com", true));
        sender.verify();
    }

    private static final class ManualConfirmationSenderMock
            implements ConfirmationSender {

        private record SendCall(String orderId, String recipientEmail) {}

        private final List<SendCall> expectedCalls = new ArrayList<>();
        private final List<SendCall> actualCalls = new ArrayList<>();

        void expectSend(String orderId, String recipientEmail) {
            expectedCalls.add(new SendCall(orderId, recipientEmail));
        }

        @Override
        public void sendConfirmation(String orderId, String recipientEmail) {
            actualCalls.add(new SendCall(orderId, recipientEmail));
        }

        void verify() {
            assertEquals(expectedCalls, actualCalls,
                    "Confirmation calls differ from expectations");
        }
    }
}
```

Với dự án đã cài JUnit Jupiter và bật JUnit Platform, có thể chạy qua `./gradlew test` (Gradle), `.\gradlew.bat test` (Windows), `mvn test` (Maven) hoặc lệnh test tương ứng trong IDE. Trong ví dụ này, **không cần `mockito-core` hay `mockito-junit-jupiter`** để chạy các test vì tất cả test double đều được viết thủ công.

### 4.1. Đọc một test theo Arrange – Act – Assert

Ở test `paidOrderSendsExactlyOneConfirmation`:

| Giai đoạn | Lệnh chính | Ý nghĩa |
| --- | --- | --- |
| **Arrange** | `new ManualConfirmationSenderMock()` | Tạo phụ thuộc thay thế, không liên hệ SMTP/API |
| **Arrange** | `sender.expectSend("ORD-42", "buyer@example.com")` | Xác định hợp đồng tương tác kỳ vọng |
| **Arrange** | `new OrderConfirmationService(sender)` | **Truyền mock vào SUT** qua constructor |
| **Act** | `service.confirmPaidOrder(..., true)` | Chạy logic nghiệp vụ thật |
| **Assert** | `sender.verify()` | So sánh số lần gọi, mã đơn và người nhận |

Hãy cố ý thay `sender.sendConfirmation(orderId, recipientEmail)` trong SUT thành gọi hai lần: test đầu sẽ thất bại vì `actualCalls` có hai phần tử, còn `expectedCalls` chỉ có một. Thay email được gửi đi thành địa chỉ khác cũng khiến `SendCall` không khớp. Nếu SUT không gọi `sendConfirmation(...)`, danh sách thực tế rỗng và test vẫn phát hiện sai lệch.

### 4.2. Vì sao phải tạo mock mới cho từng test?

Mỗi phương thức test khởi tạo mock và SUT riêng. Nhờ đó các danh sách `expectedCalls` và `actualCalls` bắt đầu rỗng; test này không để lại dữ liệu gây ảnh hưởng đến test khác. Tránh dùng cùng một instance mutable ở biến `static` rồi phải `reset()` thủ công, đặc biệt khi test có thể chạy song song.

## 5. Phân biệt mock thủ công với stub, fake và spy

Tên `ManualConfirmationSenderMock` mô tả **vai trò trong test**: mock lưu kỳ vọng về tương tác và cung cấp phương thức `verify()`. Nếu bỏ `expectedCalls` và chỉ ghi lại `actualCalls` để test đọc sau, đối tượng đó có nét của **recording spy**. Các loại test double có thể trùng lặp kỹ thuật, nhưng mục đích kiểm thử khác nhau:

| Loại test double | Mục đích chủ yếu | Hình dung trong tình huống đặt hàng |
| --- | --- | --- |
| **Stub** | Trả dữ liệu được cấu hình trước | `StockLookup.availableUnits("SKU")` luôn trả `5` |
| **Fake** | Implementation đơn giản nhưng hoạt động được | Repository lưu đơn trong `Map` thay database |
| **Spy** | Ghi nhận tương tác để xem lại | Lưu các lần gọi `sendConfirmation(...)` |
| **Mock** | Kỳ vọng và xác minh tương tác đúng hợp đồng | Mong đợi một lời gửi xác nhận cho `ORD-42` |

Do `ConfirmationSender.sendConfirmation(...)` trả `void`, ta không cần stub dữ liệu trả về. **Đầu ra quan sát được là lời gọi sang collaborator**, nên kiểm tra tương tác có lý do rõ ràng. Nếu yêu cầu chỉ là một phép tính thuần túy, hãy kiểm tra giá trị trả về bằng `assertEquals(...)` thay vì tạo mock cho các bước tính toán nội bộ.

## 6. Cùng tình huống với Mockito

Sau khi hiểu cách mock thủ công lưu và so sánh lời gọi, ta có thể thay phần cơ chế đó bằng Mockito. Với dự án đã có `mockito-core` và JUnit Jupiter, test tương đương là:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

@Test
void paidOrderSendsExactlyOneConfirmationWithMockito() {
    ConfirmationSender sender = mock(ConfirmationSender.class);
    OrderConfirmationService service = new OrderConfirmationService(sender);

    service.confirmPaidOrder("ORD-42", "buyer@example.com", true);

    verify(sender).sendConfirmation("ORD-42", "buyer@example.com");
    verifyNoMoreInteractions(sender);
}
```

Đoạn minh họa trên cần đặt **bên trong class test JUnit** (có `import org.junit.jupiter.api.Test;`), cùng với các class production đã viết. `verify(sender)` mặc định xác minh lời gọi với đối số đó xảy ra **đúng một lần**; `verifyNoMoreInteractions(sender)` bổ sung điều kiện không có các lời gọi khác. Ở bài toán này, điều kiện đó xuất phát từ yêu cầu **gửi đúng một thông báo**. Ở những bài toán không có yêu cầu cấm lời gọi phụ trợ, không nên thêm `verifyNoMoreInteractions(...)` theo thói quen vì có thể khiến test dễ vỡ khi refactor.

Mockito còn cung cấp `ArgumentCaptor` để bắt các đối số cần kiểm tra sâu hơn và `when(...).thenReturn(...)` để cấu hình stub cho phương thức có kết quả trả về. Các API này tiện khi nhiều test cần phối hợp nhiều phụ thuộc, nhưng không thay đổi nguyên tắc: xác định **hành vi cần chứng minh** trước, rồi mới chọn cách mô phỏng.

## 7. Những lỗi thường gặp khi tự tạo mock

**1. SUT tự khởi tạo phụ thuộc thật.** Nếu `OrderConfirmationService` dùng `new SmtpSender()` ngay trong `confirmPaidOrder(...)`, test không thể truyền mock qua constructor như trong ví dụ. Hãy đưa phụ thuộc ra ngoài bằng interface có trách nhiệm rõ ràng và constructor injection.

**2. Chỉ ghi lại lời gọi mà không xác minh.** `actualCalls.add(...)` tự nó không khiến test thất bại. Cần một assertion hay `verify()` sau khi thực thi SUT; đừng chỉ nhìn log hoặc `System.out.println(...)`.

**3. Đặt kỳ vọng nhưng không chạy SUT.** Mock không tạo ra hành vi nghiệp vụ. Test phải gọi phương thức thật trên `OrderConfirmationService`, rồi kiểm tra tương tác đã xảy ra.

**4. Gọi phương thức mock trực tiếp thay vì gọi SUT.** Lệnh `sender.sendConfirmation(...)` trong phần Act chỉ chứng minh mock ghi nhận được lời gọi, không chứng minh `OrderConfirmationService` hoạt động đúng.

**5. Xác minh chi tiết triển khai không thuộc hợp đồng.** Đừng ràng buộc test vào thứ tự gọi nhiều phương thức phụ nếu yêu cầu chỉ cần một kết quả cuối. Chỉ kiểm tra số lần gửi, đối số và trạng thái không gửi khi chúng thực sự là hành vi phải được bảo đảm.

**6. Mock quá nhiều đối tượng đơn giản.** Những value object như `OrderId`, `Money` hoặc class tính toán thuần túy nên được dùng thật khi có thể. Tạo interface hoặc mock chỉ vì muốn thay mọi class có thể làm test dài và khó hiểu hơn.

**7. Viết một mock dùng chung quá phức tạp.** Nếu helper có nhiều cờ, nhánh và quy tắc mô phỏng toàn bộ hệ thống gửi email, test double đã trở thành thứ cần kiểm thử riêng. Hãy giới hạn nó ở dữ liệu và tương tác mà kịch bản hiện tại cần; chuyển sang Mockito hoặc fake đơn giản khi thích hợp.

## 8. Bài tập thực hành

1. **Kiểm tra dữ liệu đầu vào:** Thêm test `missingEmailFailsWithoutSendingConfirmation()`. Dùng email `" "`, assert `IllegalArgumentException` và xác minh mock không ghi nhận lời gọi nào.
2. **Nhìn thấy một test đỏ:** Trong `paidOrderSendsExactlyOneConfirmation`, đổi kỳ vọng thành email `"other@example.com"` nhưng giữ nguyên tham số truyền vào SUT. Đọc thông báo khác nhau giữa `expectedCalls` và `actualCalls`, rồi sửa lại.
3. **Thay đổi chính sách:** Giả sử đơn chỉ được gửi xác nhận sau khi thanh toán; đặt `paid = false` và cố tình cấu hình mock kỳ vọng gửi. Test phải thất bại, cho thấy expectation sai với quy tắc. Khôi phục kỳ vọng rỗng và chạy lại.
4. **Chuyển sang Mockito:** Thay `ManualConfirmationSenderMock` bằng `mock(ConfirmationSender.class)`, dùng `verify(...)` cho nhánh đã thanh toán và `verifyNoInteractions(...)` cho nhánh chưa thanh toán. So sánh số dòng mã với cách thủ công.

### Checklist trước khi kết thúc

- SUT có nhận `ConfirmationSender` từ bên ngoài, hay đang tự tạo sender thật?
- Mỗi test có tạo mock mới và tự đặt kỳ vọng phù hợp kịch bản?
- Test thực thi **phương thức nghiệp vụ thật** trước khi gọi `verify()`?
- Assertion có kiểm tra đúng hợp đồng (đúng một lần/đúng dữ liệu/không gửi) thay vì chi tiết nội bộ?
- Mock có tránh mọi kết nối SMTP, database hoặc HTTP thật?

**Ghi nhớ:** Mock thủ công là một Java object thay thế phụ thuộc, có thể lưu **kỳ vọng** và **lời gọi thực tế** để unit test xác minh tương tác. Khi phụ thuộc được truyền vào SUT qua constructor, ta kiểm tra được hành vi nghiệp vụ mà không cần hạ tầng thật. Nắm được cơ chế này giúp sử dụng Mockito đúng mục đích và hạn chế những test dễ vỡ khi cấu trúc bên trong thay đổi.
