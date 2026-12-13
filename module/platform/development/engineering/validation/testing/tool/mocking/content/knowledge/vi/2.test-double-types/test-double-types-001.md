# Dummy: đối tượng chỉ dùng để đáp ứng danh sách tham số

Trong unit test, có những phương thức hoặc constructor yêu cầu truyền vào một đối tượng, dù nhánh xử lý đang kiểm thử **hoàn toàn không dùng đến đối tượng đó**. Ta vẫn phải cung cấp một giá trị có kiểu phù hợp để gọi được mã cần kiểm thử. Đối tượng được truyền vào chỉ với mục đích này gọi là **dummy** (hay *dummy object*), một loại **test double**.

Đây là khái niệm cơ bản trong thực hành cô lập phụ thuộc khi viết unit test Java với Mockito. Hiểu đúng dummy giúp chọn đúng mức độ thay thế phụ thuộc, phân biệt nó với stub, fake, mock và spy, đồng thời tránh cấu hình hoặc xác minh tương tác không cần thiết làm test dễ vỡ khi refactor.

## 1. Dummy là gì?

**Dummy là đối tượng được đưa vào để thỏa mãn chữ ký của phương thức hoặc constructor nhưng không được sử dụng trên đường thực thi của test đó.**

Ví dụ, một hàm nhận hai tham số `email` và `notificationGateway`, nhưng khi `email` không hợp lệ, hàm trả kết quả ngay mà chưa gọi `notificationGateway`. Test kiểm tra kết quả khi email sai vẫn cần truyền tham số thứ hai. Đối tượng ở vị trí ấy có thể là dummy.

Ba đặc điểm cần nhớ:

- **Chỉ lấp chỗ trống về tham số hoặc phụ thuộc:** dummy cần có kiểu hợp lệ để mã biên dịch và chạy tới nhánh cần kiểm thử.
- **Không cung cấp hành vi cho kịch bản:** test không cần định nghĩa giá trị trả về, trạng thái hoặc phản hồi từ dummy.
- **Không phải đối tượng được test quan sát:** test không cần kiểm tra số lần gọi, đối số truyền vào hay thứ tự tương tác với dummy.

Điểm quyết định là **cách đối tượng được sử dụng trong một test cụ thể**, không phải cách nó được tạo ra. Một đối tượng do `Mockito.mock()` tạo ra có thể *đóng vai dummy* nếu test chỉ truyền nó vào mà không stub hay verify. Cũng đối tượng đó, ở một test khác, có thể đóng vai mock khi test kiểm tra tương tác.

> **Điều kiện quan trọng:** dummy chỉ thật sự là dummy nếu nhánh được thực thi không đọc trạng thái, không gọi phương thức và không cần kết quả từ đối tượng ấy. Nếu mã cần tương tác với nó, hãy xác định lại loại test double thích hợp.

## 2. Ví dụ Java: kiểm tra đầu vào trước khi gửi thông báo

Giả sử `RegistrationService` nhận một cổng gửi email khi đăng ký tài khoản. Đầu vào không hợp lệ được từ chối trước khi cổng gửi email được sử dụng.

```java
interface NotificationGateway {
    void sendWelcome(String email);
}

enum RegistrationResult {
    INVALID_EMAIL,
    CREATED
}

final class RegistrationService {
    RegistrationResult register(String email, NotificationGateway notificationGateway) {
        if (email == null || !email.contains("@")) {
            return RegistrationResult.INVALID_EMAIL;
        }

        notificationGateway.sendWelcome(email);
        return RegistrationResult.CREATED;
    }
}
```

Đoạn kiểm tra email ở đây được đơn giản hóa để tập trung vào test double; ứng dụng thực tế cần quy tắc xác thực đầu vào phù hợp hơn.

### Test sử dụng dummy với JUnit 5 và Mockito

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;

class RegistrationServiceTest {
    private final RegistrationService service = new RegistrationService();

    @Test
    void rejectsInvalidEmail() {
        NotificationGateway dummyGateway = mock(NotificationGateway.class);

        RegistrationResult result = service.register("invalid-email", dummyGateway);

        assertEquals(RegistrationResult.INVALID_EMAIL, result);
    }
}
```

Phân tích từng bước:

1. `register` bắt buộc nhận một `NotificationGateway`; bỏ tham số sẽ không gọi được phương thức.
2. `mock(NotificationGateway.class)` cung cấp một đối tượng đúng kiểu để truyền vào. Tên biến `dummyGateway` thể hiện **vai trò trong test**.
3. Vì `"invalid-email"` không chứa `@`, phương thức kết thúc ở nhánh `INVALID_EMAIL`.
4. `sendWelcome` không được thực thi trên nhánh này; test không cần `when(...)`, `doNothing(...)`, `verify(...)` hay `ArgumentCaptor`.
5. Assertion duy nhất tập trung vào hành vi nghiệp vụ đang kiểm tra: email không hợp lệ bị từ chối.

Mặc dù API tạo đối tượng có tên là `mock`, trong test này đối tượng **được dùng như dummy**. Không nên suy ra vai trò test double chỉ từ tên hàm khởi tạo hoặc annotation `@Mock`.

### Đường thực thi quyết định vai trò

```mermaid
flowchart TD
    A[register nhận email và NotificationGateway] --> B{Email hợp lệ?}
    B -- Không --> C[Trả INVALID_EMAIL]
    B -- Có --> D[Gọi notificationGateway.sendWelcome]
    D --> E[Trả CREATED]
    C -.-> F[Gateway chỉ là dummy trong test này]
```

Ở nhánh từ chối đầu vào, `NotificationGateway` chỉ hiện diện vì chữ ký phương thức yêu cầu nó. Ở nhánh đăng ký thành công, gateway **được dùng**, nên cùng một đối tượng không còn là dummy cho test của nhánh đó.

## 3. Dummy khác mock, stub, fake và spy thế nào?

| Loại test double | Mục đích chính | Dấu hiệu trong test | Ví dụ với `NotificationGateway` |
| --- | --- | --- | --- |
| **Dummy** | Đủ tham số, không được sử dụng | Chỉ tạo rồi truyền vào; không thiết lập hành vi, không quan sát tương tác | Truyền gateway khi email sai và hàm trả về sớm |
| **Stub** | Cung cấp câu trả lời được định sẵn cho mã đang kiểm thử | Cấu hình dữ liệu trả về, chẳng hạn `when(...).thenReturn(...)` | Stub một phụ thuộc có phương thức truy vấn trạng thái gửi email |
| **Fake** | Có triển khai giản lược nhưng hoạt động được | Có logic thực thi, thường lưu dữ liệu trong bộ nhớ | Gateway giả lưu thư đã gửi vào một danh sách |
| **Mock** | Kiểm tra tương tác giữa mã và phụ thuộc | `verify(...)`, `verifyNoInteractions(...)`, kiểm tra đối số hoặc số lần gọi | Xác minh `sendWelcome` được gọi đúng một lần |
| **Spy** | Bọc một đối tượng thực để theo dõi hoặc thay đổi một phần hành vi | `spy(realObject)`, có thể gọi phương thức thực | Theo dõi các lệnh gọi trên gateway có triển khai thật |

Các tên gọi trên mô tả **vai trò hoặc chiến lược trong test**, trong khi Mockito là thư viện có thể tạo nhiều kiểu test double. Chẳng hạn, một đối tượng Mockito mặc định có thể được sử dụng làm dummy, stub hoặc mock tùy cách test sử dụng nó. `Mockito.spy(...)` có hành vi riêng: các phương thức thực có thể chạy nếu không được thay thế, vì thế không nên chọn spy chỉ để đáp ứng tham số.

### So sánh hai test cùng sử dụng `Mockito.mock()`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

@Test
void rejectsInvalidEmail() {
    NotificationGateway gateway = mock(NotificationGateway.class); // Vai trò: dummy

    assertEquals(
        RegistrationResult.INVALID_EMAIL,
        service.register("invalid-email", gateway)
    );
}

@Test
void sendsWelcomeEmailOnSuccessfulRegistration() {
    NotificationGateway gateway = mock(NotificationGateway.class); // Vai trò: mock

    assertEquals(
        RegistrationResult.CREATED,
        service.register("user@example.com", gateway)
    );
    verify(gateway).sendWelcome("user@example.com");
}
```

Hai phương thức test ở ví dụ so sánh được đặt trong cùng lớp test có trường `service` như phần trước; các import và annotation JUnit cần được giữ trong file test thực tế. Trong test thứ hai, mã **gọi** `sendWelcome` và assertion `verify` kiểm tra tương tác. Gateway khi đó làm nhiệm vụ mock; gọi nó là dummy sẽ gây hiểu nhầm về mục tiêu của test.

## 4. Có nhất thiết phải dùng Mockito để tạo dummy?

Không. Dummy là một **vai trò**, nên có thể được tạo theo nhiều cách miễn là đối tượng không được sử dụng trong đường chạy đang test và thỏa mãn hợp đồng của API.

### Cách 1: Tạo bằng `Mockito.mock()`

```java
NotificationGateway dummyGateway = mock(NotificationGateway.class);
```

Đây thường là cách tiện nhất với một interface hoặc kiểu phụ thuộc phức tạp: không cần tự viết lớp triển khai. Với dummy, giữ test tối giản: không thêm `when(...)` để trả về dữ liệu mà mã không đọc, và không thêm `verify(...)` chỉ vì đối tượng được tạo bằng Mockito.

### Cách 2: Triển khai tối thiểu bằng lambda hoặc lớp riêng

Vì `NotificationGateway` ở ví dụ chỉ có một phương thức trừu tượng, ta có thể viết:

```java
NotificationGateway dummyGateway = email -> {
    throw new AssertionError("Gateway không được sử dụng trong kịch bản này");
};
```

Biến này vẫn lấp tham số như dummy; nếu mã bất ngờ gọi tới nó, test thất bại ngay. Kỹ thuật *fail-fast dummy* hữu ích khi điều kiện "không được gọi" thực sự thuộc hợp đồng của nhánh đang test. Tuy nhiên, nếu test chỉ quan tâm kết quả trả về và việc có gọi cộng tác viên hay không là chi tiết triển khai, cách này có thể khiến test dễ vỡ khi refactor.

### Cách 3: Truyền `null` — chỉ khi hợp đồng cho phép

```java
// Chỉ hợp lệ nếu API cho phép null và nhánh này chắc chắn không dereference tham số.
RegistrationResult result = service.register("invalid-email", null);
```

`null` đôi khi đóng vai trò giá trị lấp chỗ, nhưng không phải một đối tượng dummy thực thụ. Nó cũng dễ gây `NullPointerException` nếu constructor kiểm tra `Objects.requireNonNull(...)`, phương thức thay đổi cách xử lý, hoặc code bắt đầu truy cập phụ thuộc. Nếu kiểu tham số yêu cầu không-null, hãy truyền một đối tượng đúng kiểu. Đừng dùng `null` chỉ để tránh tạo test double khi hợp đồng API không chấp nhận nó.

## 5. Khi nào nên dùng dummy?

Dummy phù hợp khi **có một tham số bắt buộc trong chữ ký nhưng nhánh kiểm thử không cần tương tác với tham số ấy**. Những tình huống điển hình gồm:

- Kiểm tra dữ liệu không hợp lệ và trả lỗi trước khi thực thi các phụ thuộc bên ngoài.
- Kiểm tra một nhánh trả kết quả sớm (*early return*) trước khi gọi dịch vụ cộng tác.
- Kiểm tra một phương thức của đối tượng có dependency được cung cấp qua constructor, trong khi phương thức đang test không dùng dependency đó.
- Truyền một tham số bắt buộc theo interface, nhưng trong kịch bản cụ thể không cần hành vi của nó.

Ví dụ với dependency được truyền qua constructor:

```java
interface AuditSink {
    void record(String event);
}

final class PriceService {
    private final AuditSink auditSink;

    PriceService(AuditSink auditSink) {
        this.auditSink = auditSink;
    }

    int discountedPrice(int originalPrice) {
        if (originalPrice < 0) {
            throw new IllegalArgumentException("Giá phải không âm");
        }
        return originalPrice * 90 / 100;
    }

    void logCheckout() {
        auditSink.record("checkout");
    }
}
```

```java
@Test
void calculatesDiscountWithoutAudit() {
    AuditSink dummyAuditSink = mock(AuditSink.class);
    PriceService service = new PriceService(dummyAuditSink);

    assertEquals(900, service.discountedPrice(1_000));
}
```

`AuditSink` được yêu cầu để khởi tạo `PriceService`, nhưng phương thức `discountedPrice` không chạm đến nó. Ở test `logCheckout`, cùng kiểu phụ thuộc sẽ được sử dụng và có thể cần một mock để kiểm tra lệnh gọi `record`.

## 6. Ranh giới quan trọng: đừng dùng dummy để che tương tác thật

Một đối tượng do Mockito tạo ra thường chấp nhận các lời gọi không được cấu hình và trả giá trị mặc định cho phương thức có kết quả trả về. Do đó, nếu mã vô tình bắt đầu gọi một "dummy", test vẫn có thể chạy qua mà không báo rõ điểm sai. Cần hiểu ý nghĩa của sự thay đổi:

| Tình huống | Cách xử lý |
| --- | --- |
| Mã thật không truy cập phụ thuộc trên nhánh đang kiểm thử | Dùng dummy; chỉ assert kết quả liên quan |
| Mã thật cần một giá trị từ phụ thuộc để tiếp tục | Dùng stub cung cấp giá trị có chủ đích; không còn là dummy |
| Hợp đồng yêu cầu một phương thức được gọi hoặc tuyệt đối không được gọi | Dùng mock và `verify(...)` / `verifyNoInteractions(...)` để kiểm tra điều đó |
| Cần mô phỏng một cộng tác viên có trạng thái, logic đơn giản | Cân nhắc fake thay vì cấu hình nhiều stub rời rạc |
| Cần gọi hành vi thực và theo dõi một phần tương tác | Chỉ cân nhắc spy khi thật sự cần hành vi thực |

Trong ví dụ `RegistrationService`, nếu yêu cầu nghiệp vụ nêu rõ *email không hợp lệ thì tuyệt đối không được gửi thư*, test có thể bổ sung:

```java
NotificationGateway gateway = mock(NotificationGateway.class);
service.register("invalid-email", gateway);

verifyNoInteractions(gateway);
```

Lúc này bài test đang kiểm tra **một hợp đồng tương tác**, nên gateway đóng vai trò **mock**. Đây là lựa chọn hợp lý nếu sự vắng mặt của lệnh gọi là yêu cầu nghiệp vụ, nhưng không cần thêm `verifyNoInteractions` vào mọi test chỉ vì trong test có phụ thuộc không được sử dụng.

## 7. Những lỗi dễ gặp

**1. Cấu hình stub cho dummy.**

```java
NotificationGateway gateway = mock(NotificationGateway.class);
// Không cần cấu hình trả về hay hành vi cho gateway nếu nhánh test không dùng nó.
assertEquals(RegistrationResult.INVALID_EMAIL,
             service.register("invalid-email", gateway));
```

Thiết lập hành vi thừa làm người đọc nghĩ test phụ thuộc vào gateway, và có thể dẫn đến cấu hình không được dùng (unnecessary stubbing) trong chế độ strict stubbing của Mockito.

**2. Verify mọi phụ thuộc dù test chỉ quan tâm kết quả.** Kiểm tra tương tác không thuộc hợp đồng khiến test hỏng khi cách phối hợp nội bộ thay đổi, ngay cả khi hành vi quan sát từ bên ngoài vẫn đúng.

**3. Gọi một đối tượng là dummy trong khi mã thực sự dùng nó.** Hãy theo dõi đường thực thi: nếu hàm gọi phương thức của dependency hoặc đọc dữ liệu từ nó, đối tượng không còn là dummy cho trường hợp đó.

**4. Truyền `null` bất chấp hợp đồng không-null.** Điều này làm test phụ thuộc vào việc hiện tại chưa có bước kiểm tra hoặc truy cập tham số, dễ tạo lỗi không liên quan tới hành vi nghiệp vụ.

**5. Dùng spy hoặc fake có logic phức tạp để lấp một tham số.** Nếu đối tượng không được dùng, những hành vi bổ sung chỉ làm tăng chi phí duy trì test.

## 8. Cách chọn nhanh trong lúc viết unit test

Trước khi tạo một dependency thay thế, tự hỏi theo thứ tự:

1. **Nhánh test có chạm vào dependency không?** Nếu không, một dummy đúng kiểu là đủ.
2. **Nếu có, code cần lấy giá trị nào từ nó?** Nếu chỉ cần dữ liệu cố định, dùng stub.
3. **Test có cần chứng minh dependency được gọi như thế nào không?** Nếu đó là hợp đồng quan trọng, dùng mock và verify đúng tương tác cần thiết.
4. **Có cần mô phỏng trạng thái hoặc logic gần với thực tế không?** Nếu có, cân nhắc fake; chỉ cân nhắc spy nếu cần chạy một phần triển khai thực.

Khi viết test có dummy, dùng tên biến rõ vai trò như `dummyGateway`, giữ assertion hướng đến kết quả cần kiểm tra và chỉ nâng lên kiểm thử tương tác khi yêu cầu thật sự đòi hỏi.

## 9. Tự kiểm tra hiểu biết

Cho phương thức `register(email, gateway)` như ví dụ đầu bài. Hãy xác định vai trò của `gateway` trong từng trường hợp:

| Kịch bản kiểm thử | Vai trò phù hợp | Giải thích |
| --- | --- | --- |
| Truyền `mock(NotificationGateway.class)`, gọi `register("invalid", gateway)`, chỉ assert `INVALID_EMAIL` | **Dummy** | Gateway không được dùng trên nhánh từ chối |
| Gọi `register("a@example.com", gateway)` rồi `verify(gateway).sendWelcome("a@example.com")` | **Mock** | Test quan sát tương tác gửi thư |
| Một dependency có hàm `isAvailable()`, test thiết lập `when(...).thenReturn(true)` để quyết định nhánh | **Stub** | Mã cần đọc câu trả lời được thiết lập |
| Gateway giả lưu tất cả email đã gửi vào `List<String>` để test xem danh sách đó | **Fake** | Có logic và trạng thái triển khai đơn giản |

**Ghi nhớ:** dummy là test double đơn giản nhất về mặt trách nhiệm: *có mặt để đáp ứng chữ ký, nhưng không tham gia vào hành vi đang kiểm thử*. Chọn đúng dummy giúp test Java với Mockito tập trung vào kết quả nghiệp vụ, giảm thiết lập thừa và hạn chế các kiểm tra tương tác dễ vỡ khi thay đổi triển khai.
