# Phân biệt loại test double theo vai trò thay vì tên thư viện

Trong chương **Các loại test double** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta học cách dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Một nhầm lẫn rất thường gặp là gọi mọi đối tượng do `Mockito.mock(...)` tạo ra là **mock**, rồi cho rằng phải gọi `verify(...)` lên tất cả chúng. Thực tế, **tên loại test double mô tả công việc của đối tượng trong một ca kiểm thử**, còn tên API chỉ cho biết cách tạo hoặc cấu hình nó.

Ví dụ: một đối tượng được tạo bằng `Mockito.mock(UserRepository.class)` có thể làm **stub** khi trả về dữ liệu giả lập, làm **mock** khi test kiểm tra lời gọi `save(...)`, hoặc chỉ là **dummy** nếu test không sử dụng đến nó. Không nhất thiết phải gắn một nhãn bất biến cho đối tượng trong toàn bộ bộ test.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dummy, stub, fake, test spy và mock** thông qua vai trò trong một test cụ thể.
2. Giải thích khác biệt giữa **test spy** theo thuật ngữ kiểm thử và `Mockito.spy(...)` trong API của Mockito.
3. Chọn test double cho từng đối tượng cộng tác dựa trên **đầu vào cần kiểm soát** và **kết quả/tác dụng phụ cần quan sát**.
4. Thực hành stubbing, argument matcher, `verify` và `ArgumentCaptor` ở mức phục vụ hợp đồng hành vi, tránh test quá phụ thuộc chi tiết triển khai.

## 1. Hai trục cần tách biệt: vai trò và công cụ

**System under test (SUT)** là đối tượng hoặc hành vi thật mà test cần kiểm chứng. **Collaborator** là đối tượng SUT sử dụng, chẳng hạn repository, email gateway, clock hoặc bộ tính toán. Một **test double** thay thế collaborator trong môi trường kiểm thử để test chạy nhanh, có thể điều khiển được và không gây tác dụng phụ ngoài ý muốn.

Khi gọi một đối tượng là mock hay stub, hãy hỏi: **Trong ca test này, đối tượng thay thế đang phục vụ mục tiêu nào?**

| Vai trò trong test | Đóng góp chính | Cách test thường sử dụng | Ví dụ |
| --- | --- | --- | --- |
| **Dummy** | Chỉ được truyền vào để đáp ứng chữ ký hàm; đường đi được kiểm tra không sử dụng nó. | Không cần stub hay xác minh tương tác. | Đối tượng `AuditSink` được truyền vào nhánh code không ghi audit. |
| **Stub** | Cung cấp phản hồi đã định trước cho SUT. | `when(...).thenReturn(...)`, `thenThrow(...)` hoặc một lớp tự viết luôn trả giá trị cố định. | `userRepository.existsByEmail(...)` trả `true` để mô phỏng email trùng. |
| **Fake** | Có một triển khai đơn giản nhưng thực sự hoạt động, thường giữ trạng thái trong bộ nhớ. | Gọi các phương thức thật và quan sát trạng thái/kết quả của fake. | `InMemoryUserRepository` lưu danh sách email bằng `Set`. |
| **Test spy** | Ghi nhận thông tin về tương tác để test kiểm tra sau khi SUT chạy. | Danh sách lời gọi tự ghi hoặc `verify(...)`/`ArgumentCaptor`. | Ghi lại email đã được yêu cầu gửi. |
| **Mock** (theo vai trò) | Cho phép kiểm tra các **kỳ vọng về tương tác** thuộc hợp đồng hành vi. | `verify(...)`, `never()`, `times(...)`, `InOrder` khi cần. | Xác minh không gửi email nếu đăng ký thất bại. |

Các vai trò có thể **giao nhau**: cùng một test double vừa cung cấp dữ liệu đầu vào (stub) vừa ghi nhận lời gọi quan trọng (mock/spy). Đừng suy ra vai trò từ class, annotation, package, hay từ việc lớp đó do Mockito tạo.

### Lưu ý về từ “spy”

Trong thuật ngữ test double, **test spy** là đối tượng lưu lại những tương tác đã xảy ra để test hỏi lại. Nó có thể được **tự viết bằng một lớp nhỏ**, hoặc chức năng ghi nhận đó có thể do Mockito cung cấp trên một đối tượng `@Mock`.

Trong API của Mockito, **`Mockito.spy(realObject)`** có nghĩa cụ thể hơn: tạo đối tượng spy dựa trên một đối tượng thật và **mặc định gọi phương thức thật** cho các lời gọi không được stub. Vì vậy:

- Một đối tượng `@Mock` được `verify(...)` sau khi chạy SUT vẫn có thể đóng **vai trò test spy**.
- Một đối tượng tạo bằng `Mockito.spy(...)` có thể vừa thực thi logic thật vừa được `verify(...)`; việc nó có nên xuất hiện trong test còn phụ thuộc mục tiêu kiểm thử.
- Không nên đồng nhất khái niệm “test spy” với duy nhất phương thức `Mockito.spy`.

## 2. Cùng một đối tượng Mockito, vai trò thay đổi theo ca test

Giả sử ứng dụng Java có quy trình đăng ký người dùng:

```mermaid
flowchart LR
    T["JUnit test"] --> S["RegistrationService<br/>SUT thật"]
    S --> R["UserRepository<br/>collaborator"]
    S --> E["WelcomeMailer<br/>collaborator"]
    R -. "môi trường thực" .-> DB[("Database")]
    E -. "môi trường thực" .-> X["Dịch vụ gửi email"]
```

Trong unit test cho `RegistrationService`, chúng ta điều khiển phản hồi từ `UserRepository` và quan sát yêu cầu gửi thư qua `WelcomeMailer` mà không thực sự kết nối database hay gửi email.

Mã sản xuất tối giản (Java 17+, các lớp cùng package; có thể tách thành nhiều file):

```java
interface UserRepository {
    boolean existsByEmail(String email);
    void save(String email);
}

interface WelcomeMailer {
    void sendWelcomeTo(String email);
}

final class RegistrationService {
    private final UserRepository repository;
    private final WelcomeMailer mailer;

    RegistrationService(UserRepository repository, WelcomeMailer mailer) {
        this.repository = repository;
        this.mailer = mailer;
    }

    String register(String email) {
        if (repository.existsByEmail(email)) {
            throw new IllegalStateException("Email already registered");
        }

        repository.save(email);
        mailer.sendWelcomeTo(email);
        return email;
    }
}
```

Ví dụ lược bỏ phần xác thực định dạng email, xử lý đồng thời và giao dịch để tập trung vào trách nhiệm của test double. Trong hệ thống thật, tính duy nhất của email cũng phải được bảo vệ ở tầng lưu trữ.

### Ca A — Repository đóng vai stub; mailer đóng vai mock

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserRepository repository;
    @Mock WelcomeMailer mailer;

    @Test
    void sendsWelcomeEmailAfterSavingNewUser() {
        // Stub: đặt câu trả lời để đi vào nhánh "email chưa tồn tại".
        when(repository.existsByEmail("an@example.test"))
                .thenReturn(false);

        // SUT là đối tượng thật.
        RegistrationService sut =
                new RegistrationService(repository, mailer);

        String registeredEmail = sut.register("an@example.test");

        // Kiểm tra đầu ra quan sát được.
        assertEquals("an@example.test", registeredEmail);

        // Chỉ kiểm tra thứ tự vì "lưu trước, gửi thư sau"
        // là yêu cầu nghiệp vụ của ví dụ này.
        InOrder events = inOrder(repository, mailer);
        events.verify(repository).save("an@example.test");
        events.verify(mailer).sendWelcomeTo("an@example.test");
    }
}
```

Trong ca này:

- `repository` được tạo bằng `@Mock`, nhưng lời gọi `existsByEmail` của nó đóng **vai trò stub**: cung cấp dữ liệu để SUT quyết định nhánh xử lý.
- Chính `repository` cũng được dùng để **xác minh thao tác `save`**: lúc này đối tượng còn đóng vai trò ghi nhận/kiểm tra tương tác.
- `mailer` đóng **vai trò mock/test spy** vì test xác minh thao tác gửi thư đã được yêu cầu, với email nào và ở vị trí nào trong chuỗi nghiệp vụ.
- `RegistrationService` là **đối tượng thật**. Mock chính `RegistrationService` rồi stub `register` không chứng minh được logic đăng ký hoạt động.

`InOrder` chỉ nên dùng khi thứ tự có ý nghĩa. Ở đây gửi thư chào mừng trước khi lưu tài khoản có thể là lỗi nghiệp vụ; nếu thứ tự không được yêu cầu, `verify(...)` riêng từng tương tác sẽ dễ bảo trì hơn.

### Ca B — Cùng repository đó, ta dùng nó để mô phỏng lỗi

Giả sử repository báo email đã tồn tại. Điều cần kiểm tra là service từ chối đăng ký và **không ghi lại cũng không gửi thư**.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@Test
void doesNotSaveOrSendEmailWhenAddressExists() {
    when(repository.existsByEmail("an@example.test"))
            .thenReturn(true); // Stub trả lời theo kịch bản

    RegistrationService sut =
            new RegistrationService(repository, mailer);

    assertThrows(
            IllegalStateException.class,
            () -> sut.register("an@example.test"));

    // Kiểm tra ràng buộc nghiệp vụ quan trọng.
    verify(repository, never()).save(anyString());
    verifyNoInteractions(mailer);
}
```

Đoạn này là **phương thức test thứ hai trong cùng lớp `RegistrationServiceTest`** ở ví dụ trước (vì thế sử dụng lại hai trường `@Mock`); các dòng `import` được trình bày để thấy rõ API liên quan. `@ExtendWith(MockitoExtension.class)` tạo mock mới cho mỗi phương thức test, nên stubbing của ca A không rò sang ca B.

Chú ý: `never()` ở đây kiểm tra **không lưu dữ liệu trong trường hợp trùng email**. Không cần bổ sung `verifyNoMoreInteractions(repository)` để cấm mọi lời gọi khác, vì điều đó dễ trói test vào chi tiết nội bộ mà bài toán không yêu cầu.

### Ca C — Dùng stub để tạo lỗi I/O, mock để bảo vệ tác dụng phụ

Vì `save` là phương thức trả về `void`, ta không sử dụng `when(repository.save(...))`. Thay vào đó:

```java
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void doesNotSendEmailWhenSavingFails() {
    when(repository.existsByEmail("an@example.test"))
            .thenReturn(false);
    doThrow(new IllegalStateException("Storage unavailable"))
            .when(repository).save("an@example.test");

    RegistrationService sut =
            new RegistrationService(repository, mailer);

    assertThrows(
            IllegalStateException.class,
            () -> sut.register("an@example.test"));

    verifyNoInteractions(mailer);
}
```

Điều kiện "gửi thư chào mừng chỉ sau khi lưu thành công" được bảo vệ bằng một khẳng định có ý nghĩa trực tiếp đối với hành vi người dùng. Chúng ta không cần verify mọi bước trung gian.

## 3. Fake là một triển khai đơn giản, có trạng thái thật

Giả sử nhiều test cần dùng một repository lưu email nhất quán theo nhiều lần gọi. Một **fake** trong bộ nhớ có thể rõ hơn việc cấu hình hàng loạt lời gọi `when(...).thenReturn(...)`.

```java
import java.util.HashSet;
import java.util.Set;

final class InMemoryUserRepository implements UserRepository {
    private final Set<String> emails = new HashSet<>();

    @Override
    public boolean existsByEmail(String email) {
        return emails.contains(email);
    }

    @Override
    public void save(String email) {
        if (!emails.add(email)) {
            throw new IllegalStateException("Email already registered");
        }
    }
}
```

Fake này thực sự quản lý trạng thái. Nó không chỉ được dạy để trả `true` hay `false` cho một kịch bản duy nhất.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

@Test
void fakeRepositoryKeepsStateBetweenRegistrations() {
    UserRepository repository = new InMemoryUserRepository();
    WelcomeMailer mailer = mock(WelcomeMailer.class);
    RegistrationService sut =
            new RegistrationService(repository, mailer);

    sut.register("an@example.test");
    assertThrows(
            IllegalStateException.class,
            () -> sut.register("an@example.test"));

    // Ở ca này, không được gửi thư lần thứ hai cho email trùng.
    verify(mailer, times(1)).sendWelcomeTo("an@example.test");
}
```

**Khi nào dùng fake?** Khi nhiều ca test cần các thao tác thật trên một mô hình đơn giản và có trạng thái, ví dụ lưu/đọc/xóa bản ghi trong bộ nhớ.

**Giới hạn:** Fake không tự chứng minh SQL, transaction, unique constraint, thứ tự trả dữ liệu hoặc các quy tắc isolation của database thật. Nếu mục tiêu là hành vi của repository với DB, cần test tích hợp với một DB kiểm thử đủ tương đồng.

## 4. Dummy và spy không đồng nghĩa với cách khởi tạo

### Dummy: có mặt để đủ tham số

Giả sử constructor có `AuditSink`, nhưng ca test đang đi vào nhánh từ chối **trước khi bất kỳ phương thức audit nào có thể chạy**. Một đối tượng do `mock(AuditSink.class)` tạo ra có thể chỉ đóng vai **dummy**. Ta không stub, không gọi `verify` lên nó vì test không quan tâm đối tượng này. Nếu test thực sự yêu cầu "không ghi audit", nó đã chuyển sang vai trò kiểm chứng tương tác và cần một khẳng định phù hợp.

Đừng tạo dummy giả tạo nếu code cho phép dùng một giá trị thật, đơn giản, an toàn. Và đừng mặc định truyền `null`: nó có thể che giấu thiết kế phụ thuộc khó hiểu hoặc gây lỗi khi luồng thực thi thay đổi.

### Mockito spy: phương thức thật có thể chạy

```java
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

@Test
void mockitoSpyCanRecordRealListOperations() {
    List<String> observed = spy(new ArrayList<>());

    observed.add("welcome-requested");

    assertEquals(List.of("welcome-requested"), observed);
    verify(observed).add("welcome-requested");
}
```

Ở đây `observed.add(...)` **thực thi phương thức thật** trên spy. Với đối tượng có I/O hoặc trạng thái phức tạp, hành vi thật có thể tạo tác dụng phụ mà test không mong muốn. Đặc biệt, `when(spy.get(0)).thenReturn("x")` có thể **gọi ngay `get(0)` thật** lúc thiết lập stub, và ném `IndexOutOfBoundsException` nếu danh sách đang rỗng. Khi cần stub spy mà không gọi phương thức thật tại bước cấu hình, dùng họ API `doReturn(...).when(spy)...`:

```java
List<String> observed = spy(new ArrayList<>());

// Không gọi get(0) thật khi cấu hình:
org.mockito.Mockito.doReturn("x").when(observed).get(0);
assertEquals("x", observed.get(0));
```

Ví dụ này minh họa cơ chế API, **không phải khuyến nghị giả lập hành vi `List` như vậy trong một test nghiệp vụ**. Thông thường hãy ưu tiên đối tượng thật đơn giản hoặc một mock của collaborator được thiết kế rõ ràng; spy thích hợp hơn khi thật sự cần phần lớn hành vi thực cùng khả năng quan sát một vài tương tác.

## 5. Mockito hỗ trợ nhiều vai trò trong cùng một API

Nhìn lệnh gọi ở phía test và hỏi nó được dùng để đạt mục tiêu nào:

| Mockito API | Điều nó làm | Vai trò có thể phục vụ |
| --- | --- | --- |
| `mock(PaymentGateway.class)`, `@Mock` | Tạo đối tượng thay thế; mặc định không gọi phương thức thật. | Dummy, stub, test spy hoặc mock tùy cách dùng. |
| `when(gateway.charge(...)).thenReturn(...)` | Quy định phản hồi cho một lời gọi. | **Stub**: điều khiển đầu vào gián tiếp của SUT. |
| `thenThrow(...)` hoặc `doThrow(...).when(...)` | Mô phỏng ngoại lệ từ collaborator. | **Stub**: điều khiển nhánh lỗi. |
| `verify(gateway).charge(...)` | Xác minh một tương tác đã xảy ra (mặc định một lần). | **Mock/test spy**: kiểm tra kết quả gián tiếp có ý nghĩa. |
| `verify(gateway, never()).charge(...)` | Xác minh tương tác không xảy ra. | **Mock/test spy**: bảo vệ ràng buộc không gây tác dụng phụ. |
| `ArgumentCaptor<T>` | Thu đối số được truyền vào collaborator để kiểm tra nội dung. | **Test spy/mock**: xem dữ liệu SUT phát ra. |
| `spy(realObject)`, `@Spy` | Tạo Mockito spy dựa trên đối tượng thật; mặc định gọi phương thức thật. | Cơ chế *partial real behavior*; có thể hỗ trợ quan sát hoặc stub. |

### Argument matcher: phương tiện so khớp, không phải một loại double

`anyString()`, `eq("A-01")`, `argThat(...)` chỉ giúp so khớp đối số ở bước stubbing hoặc verify. Chúng không thay đổi vai trò của collaborator.

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

verify(paymentGateway).charge(eq("C-01"), eq(300_000L));
```

Ví dụ trên giả định `paymentGateway` là mock đã được SUT gọi và `charge(String, long)` là phương thức của cổng thanh toán. Khi dùng matcher trong **một lời gọi Mockito**, các đối số còn lại của lời gọi đó cũng phải dùng matcher. Đừng viết `charge("C-01", anyLong())`; hãy viết `charge(eq("C-01"), anyLong())`. Nếu đối số đã biết chính xác, `verify(paymentGateway).charge("C-01", 300_000L)` ngắn gọn và dễ hiểu hơn.

### ArgumentCaptor: chỉ bắt dữ liệu khi cần kiểm tra nội dung được tạo ra

Giả sử SUT tạo một `OrderEvent` mới rồi gọi `publisher.publish(event)`. Khi cần kiểm tra các trường của sự kiện, thay vì đoán chính xác object identity, ta có thể bắt đối số:

```java
// Ví dụ minh họa; giả định OrderEvent có các accessor customerId()/totalVnd().
ArgumentCaptor<OrderEvent> eventCaptor =
        ArgumentCaptor.forClass(OrderEvent.class);

verify(publisher).publish(eventCaptor.capture());
OrderEvent actual = eventCaptor.getValue();
assertEquals("C-01", actual.customerId());
assertEquals(300_000L, actual.totalVnd());
```

Đây là tình huống test double đóng vai **test spy**: quan sát một kết quả gián tiếp của SUT. Không cần dùng captor khi đối số chỉ là chuỗi cố định có thể verify trực tiếp. Khi tạo ví dụ đầy đủ, `OrderEvent` và `publisher` phải là kiểu/đối tượng được khai báo trong hệ thống đang test; đoạn trên minh họa ý tưởng, không phải một file Java độc lập.

## 6. Chọn loại double theo câu hỏi kiểm thử

Một cách thực tế là bắt đầu từ hợp đồng của SUT, rồi xác định nhu cầu:

```mermaid
flowchart TD
    Q["Bài test cần gì ở collaborator?"] --> A{"Có cần phản hồi<br/>được kiểm soát?"}
    A -->|Có| B["Stub"]
    A -->|Cần trạng thái thật<br/>qua nhiều thao tác| C["Fake"]
    A -->|Không| D{"Có cần xác minh<br/>tương tác?"}
    D -->|Có| E["Mock / test spy"]
    D -->|Không, chỉ cần đối số| F["Dummy hoặc đối tượng thật"]
    B --> G["Nếu còn cần verify,<br/>kết hợp vai trò"]
    C --> G
```

Ví dụ áp dụng:

| Câu hỏi nghiệp vụ | SUT | Collaborator và vai trò hợp lý | Khẳng định quan trọng |
| --- | --- | --- | --- |
| Nếu không đủ hàng, có từ chối checkout? | `CheckoutService` thật | `StockGateway` là stub trả `false` | SUT ném lỗi phù hợp; không charge tiền. |
| Nếu đã thanh toán, có phát biên lai đúng số tiền? | `CheckoutService` thật | `PaymentGateway` stub trả mã giao dịch; `ReceiptSender` mock/test spy | Biên lai chứa đúng giao dịch và số tiền. |
| Đăng ký liên tiếp cùng email có bị từ chối? | `RegistrationService` thật | `InMemoryUserRepository` là fake | Lần thứ hai thất bại, không gửi thư lần hai. |
| Quy tắc tính phí có đúng với dữ liệu biên? | `FeeCalculator` thật | Dữ liệu đầu vào/tham số thật | So sánh kết quả; không cần mock. |
| Đăng ký lỗi lưu trữ có gửi email sai không? | `RegistrationService` thật | `UserRepository` stub ném lỗi, `WelcomeMailer` mock | Không có yêu cầu gửi email. |

Từng tình huống có thể cần cấu hình khác nhau, dù cùng một interface. Không có luật nào nói “repository thì phải fake” hay “gateway thì luôn mock”; lựa chọn xuất phát từ thứ cần điều khiển và quan sát.

## 7. Những cách dùng khiến test dễ vỡ khi refactor

**Sai lầm 1 — Mock mọi phụ thuộc, kể cả đối tượng thuần.** Nếu `FeeCalculator` tính toán nhanh, không I/O và ổn định, sử dụng nó thật thường giúp bài test kiểm chứng một luồng có ý nghĩa hơn. Stub toàn bộ phép tính có thể che lỗi nghiệp vụ.

**Sai lầm 2 — Mock chính SUT.** Một test như `when(service.register("a@b.test")).thenReturn(...)` trên `service` được mock chỉ chứng minh cấu hình của Mockito. SUT cần chạy logic thật.

**Sai lầm 3 — Verify mọi phương thức trung gian.** Việc `verify(repository).existsByEmail(...)`, `verify(converter).map(...)` hoặc `verify(logger).debug(...)` trong mọi test khiến một refactor nội bộ làm test đỏ dù kết quả nghiệp vụ không đổi. Hãy verify khi lời gọi là **một phần hợp đồng** hoặc bảo vệ tác dụng phụ quan trọng.

**Sai lầm 4 — Luôn dùng `verifyNoMoreInteractions(...)`.** Kiểm soát tất cả lời gọi thường quá chặt. Chỉ kiểm tra “không có tương tác bổ sung” khi đó thực sự là yêu cầu; trong nhiều trường hợp `verifyNoInteractions(paymentGateway)` ở nhánh lỗi phản ánh mục đích rõ hơn.

**Sai lầm 5 — Tin rằng fake giống hệt hệ thống thật.** Fake in-memory có thể xử lý trùng email bằng cách so sánh chuỗi phân biệt hoa/thường, trong khi DB thật có thể áp dụng collation khác. Fake có ích cho unit test; hành vi phụ thuộc DB cần được kiểm tra thêm ở cấp tích hợp.

**Sai lầm 6 — Dùng `Mockito.spy` để vá một thiết kế khó kiểm thử.** Spy có thể chạy phương thức thật khi stub hoặc khi SUT gọi; nếu cần spy nhiều phương thức nội bộ của chính SUT, hãy cân nhắc tách trách nhiệm và đưa phụ thuộc vào constructor.

**Sai lầm 7 — Dùng matcher quá rộng.** `verify(payment).charge(anyString(), anyLong())` xác nhận có lời gọi nhưng không phát hiện sai người hoặc sai số tiền. Khi hợp đồng đòi đúng giá trị, dùng `eq(...)`, giá trị cụ thể hoặc captor để kiểm tra.

## 8. Bài tập tự kiểm tra

**Bài 1.** Một test tạo `StockGateway gateway = mock(StockGateway.class)`, cấu hình `when(gateway.available("SKU-1")).thenReturn(false)`, gọi `CheckoutService.checkout(...)`, rồi chỉ kiểm tra ngoại lệ. `gateway` đóng vai gì?

**Đáp án:** Chủ yếu là **stub** vì nó cung cấp phản hồi điều khiển nhánh xử lý. Tên `mock(...)` không thay đổi vai trò đó.

**Bài 2.** `EmailSender sender = mock(EmailSender.class)` được truyền vào SUT. Sau khi đăng ký thất bại, test gọi `verify(sender, never()).send(any())`. Nó đóng vai gì?

**Đáp án:** **Mock/test spy** vì nhiệm vụ của nó là chứng minh một tương tác quan trọng **không xảy ra**. Đó là một ràng buộc nghiệp vụ, không phải chi tiết triển khai tùy ý.

**Bài 3.** Một lớp `FakeLedger` có `Map` lưu số dư, cập nhật số dư sau giao dịch và trả về số dư ở các lần đọc tiếp theo. Đây là stub hay fake?

**Đáp án:** **Fake**, vì nó có hành vi và trạng thái thực theo một mô hình đơn giản. Nếu một lớp chỉ trả một số dư cố định cho bất kỳ truy vấn nào để điều khiển một nhánh test, đó là **stub**.

**Bài 4.** Có bắt buộc dùng `Mockito.spy(...)` để viết test spy không?

**Đáp án:** **Không**. Một đối tượng `@Mock` được `verify` hoặc `ArgumentCaptor` để quan sát tương tác cũng thực hiện vai trò test spy. `Mockito.spy(...)` là API tạo spy dựa trên đối tượng thật, có đặc điểm mặc định gọi phương thức thật.

**Bài 5.** Sau khi thay cách xử lý nội bộ, số lần gọi `FeeCalculator.calculate()` thay đổi từ một thành hai nhưng hóa đơn cuối cùng vẫn đúng. Test đỏ vì `verify(calculator, times(1))`. Bạn nên xem xét điều gì?

**Đáp án:** Xác định số lần tính toán có phải hợp đồng nghiệp vụ hay không. Nếu không, bỏ ràng buộc này và kiểm tra số tiền cuối cùng cùng các tác dụng phụ quan trọng. Chỉ giữ `times(1)` khi số lần gọi ảnh hưởng tới hành vi/rủi ro thật, ví dụ tránh thu tiền trùng.

## Ghi nhớ

**Test double là vai trò được xác định bằng mục đích của từng test; Mockito là công cụ tạo, cấu hình và quan sát đối tượng thay thế.** Hãy viết ra trước điều muốn chứng minh: **cần dữ liệu giả lập** thì nghĩ đến stub; **cần trạng thái đơn giản hoạt động thật** thì nghĩ đến fake; **cần kiểm tra tương tác** thì dùng mock/test spy; **chỉ cần điền tham số** thì dummy có thể đủ. Tách bạch hai trục này giúp dùng stubbing, argument matcher, `verify` và `ArgumentCaptor` vừa đủ, tránh viết test dễ vỡ mỗi khi refactor.
