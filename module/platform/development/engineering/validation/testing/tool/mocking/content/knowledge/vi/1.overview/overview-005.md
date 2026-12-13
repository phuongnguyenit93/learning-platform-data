# Vai trò của mocking trong unit test và giới hạn trong integration test

## 1. Vì sao cần mocking?

Trong **unit test**, mục tiêu chính là kiểm tra một đơn vị hành vi nhỏ (chẳng hạn một phương thức hoặc một lớp) có đưa ra quyết định đúng với đầu vào và tình huống đã cho hay không. Lớp được kiểm thử thường phải cộng tác với các phụ thuộc như repository, HTTP client, bộ gửi email hoặc đồng hồ hệ thống. Nếu chạy tất cả các phụ thuộc thật, một test về quy tắc nghiệp vụ có thể thất bại do mạng, cơ sở dữ liệu hoặc dịch vụ ngoài, khiến nguyên nhân khó xác định.

**Mocking** là kỹ thuật thay một cộng tác viên bằng *test double* do test kiểm soát. Với Mockito trong Java, ta có thể thiết lập kết quả trả về (*stubbing*), gây ra lỗi theo kịch bản và xác nhận lời gọi đã xảy ra (*verification*). Nhờ đó, test có thể:

- **Cô lập quy tắc nghiệp vụ:** chủ động tạo tình huống thành công, dữ liệu không hợp lệ hoặc phụ thuộc báo lỗi.
- **Chạy nhanh, ổn định:** không phải khởi động database hay phụ thuộc vào mạng cho mỗi test logic.
- **Chỉ ra lỗi dễ hơn:** khi đầu vào và hành vi phụ thuộc được kiểm soát, lỗi thường nằm gần đơn vị đang kiểm thử.
- **Quan sát tương tác quan trọng:** ví dụ chỉ gửi email chào mừng sau khi lưu người dùng thành công.

Điểm cần nhớ: **mock chứng minh hành vi của đơn vị dưới các giả định đã dựng; nó không chứng minh các thành phần thật có thể kết nối và hoạt động đúng cùng nhau.** Đây là khác biệt cốt lõi giữa unit test và integration test.

## 2. Phân biệt mock, stub, fake và spy

Các khái niệm sau đều thuộc họ *test double* nhưng khác nhau về cách sử dụng:

| Loại | Đặc điểm | Ví dụ | Khi phù hợp |
| --- | --- | --- | --- |
| **Stub** | Cung cấp câu trả lời đã định trước; test thường quan tâm kết quả của đơn vị kiểm thử. | Repository giả lập trả về “email đã tồn tại”. | Kiểm tra nhánh xử lý theo dữ liệu phụ thuộc trả về. |
| **Mock** | Test double cho phép kiểm chứng tương tác, ví dụ đã gọi phương thức nào, bao nhiêu lần và với tham số gì. | Xác nhận gửi email sau khi lưu tài khoản. | Khi lời gọi đến cộng tác viên là một phần của yêu cầu hành vi. |
| **Fake** | Có cài đặt hoạt động được, thường đơn giản hơn bản thật. | Repository lưu dữ liệu bằng `HashMap` trong bộ nhớ. | Khi cần trạng thái và chuỗi thao tác có ý nghĩa mà không cần DB thật. |
| **Spy** | Bọc một đối tượng thật; mặc định có thể chạy mã thật, nhưng vẫn quan sát hoặc thay thế một số lời gọi. | Theo dõi một bộ tính toán thật và ghi đè một phương thức đắt đỏ. | Trường hợp đặc biệt khi cần giữ phần lớn hành vi thật. |

Trong Mockito, `mock(Interface.class)` tạo đối tượng giả; ta thường dùng `when(...).thenReturn(...)` để biến nó thành **stub** theo tình huống, rồi dùng `verify(...)` khi cần xác nhận tương tác. Vì vậy, “mock” và “stub” trong mã Mockito có thể chỉ cùng **một đối tượng**, nhưng mô tả **hai mục đích kiểm thử khác nhau**. Một *fake* thường được viết thành lớp riêng; *spy* được tạo bằng `spy(realObject)`.

Không phải mọi phụ thuộc đều cần mock. Giá trị bất biến, hàm thuần và đối tượng miền (domain object) đơn giản thường nên dùng thật: chúng giúp test phản ánh chính xác logic được triển khai.

## 3. Chọn ranh giới để cô lập

Ví dụ, `RegistrationService` phải thực hiện quy tắc:

1. Kiểm tra email đã được sử dụng hay chưa.
2. Mã hóa mật khẩu và lưu người dùng nếu email còn trống.
3. Chỉ sau khi lưu thành công, yêu cầu gửi email chào mừng.

Đơn vị cần kiểm tra là quyết định và thứ tự nghiệp vụ của `RegistrationService`. Các cổng `UserRepository`, `PasswordHasher`, `WelcomeEmailSender` là cộng tác viên có thể thay bằng Mockito trong **unit test của service**.

```java
record User(String email, String passwordHash) {}

interface UserRepository {
    boolean existsByEmail(String email);
    User save(User user);
}

interface PasswordHasher {
    String hash(String rawPassword);
}

interface WelcomeEmailSender {
    void sendWelcome(String email);
}

class RegistrationService {
    private final UserRepository repository;
    private final PasswordHasher hasher;
    private final WelcomeEmailSender emailSender;

    RegistrationService(UserRepository repository,
                        PasswordHasher hasher,
                        WelcomeEmailSender emailSender) {
        this.repository = repository;
        this.hasher = hasher;
        this.emailSender = emailSender;
    }

    void register(String email, String rawPassword) {
        if (repository.existsByEmail(email)) {
            throw new IllegalArgumentException("Email đã tồn tại");
        }

        User user = new User(email, hasher.hash(rawPassword));
        User saved = repository.save(user);
        emailSender.sendWelcome(saved.email());
    }
}
```

Mã trên dùng cú pháp `record` (Java 16+). Trong dự án dùng Java cũ hơn, có thể thay `record` bằng lớp dữ liệu thông thường; ý tưởng kiểm thử không đổi.

## 4. Unit test bằng JUnit 5 và Mockito

Giả sử dự án đã thêm JUnit Jupiter, Mockito và phần tích hợp `mockito-junit-jupiter`. `@ExtendWith(MockitoExtension.class)` khởi tạo các trường `@Mock` và hỗ trợ phát hiện stubbing không cần thiết. Ví dụ dưới dùng constructor thật của service để nhìn rõ các phụ thuộc.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserRepository repository;
    @Mock PasswordHasher hasher;
    @Mock WelcomeEmailSender emailSender;

    RegistrationService service;

    @BeforeEach
    void setUp() {
        service = new RegistrationService(repository, hasher, emailSender);
    }

    @Test
    void register_savesHashedPasswordAndSendsWelcomeEmail() {
        // Arrange: xây dựng thế giới giả lập đủ cho tình huống.
        when(repository.existsByEmail("lan@example.com")).thenReturn(false);
        when(hasher.hash("plain-password")).thenReturn("hashed-value");
        when(repository.save(any(User.class)))
            .thenAnswer(invocation -> invocation.getArgument(0));

        // Act.
        service.register("lan@example.com", "plain-password");

        // Assert: kiểm tra dữ liệu đưa sang ranh giới lưu trữ.
        ArgumentCaptor<User> userCaptor = ArgumentCaptor.forClass(User.class);
        verify(repository).save(userCaptor.capture());
        User savedArgument = userCaptor.getValue();
        assertEquals("lan@example.com", savedArgument.email());
        assertEquals("hashed-value", savedArgument.passwordHash());

        // Kiểm tra tác động có ý nghĩa đối với nghiệp vụ.
        verify(emailSender).sendWelcome("lan@example.com");
    }

    @Test
    void register_whenEmailExists_doesNotSaveOrSendEmail() {
        when(repository.existsByEmail("lan@example.com")).thenReturn(true);

        assertThrows(IllegalArgumentException.class,
            () -> service.register("lan@example.com", "plain-password"));

        verify(repository, never()).save(any(User.class));
        verifyNoInteractions(hasher, emailSender);
    }
}
```

Trong test thành công:

- `when(...).thenReturn(...)` thiết lập **stubbing**: service sẽ nhận câu trả lời định trước khi hỏi repository và hasher.
- `thenAnswer(invocation -> invocation.getArgument(0))` giúp `save` trả lại chính đối tượng nhận vào; đây chỉ là giả định của test, **không phải kiểm thử ORM hay database**.
- `verify(repository).save(...)` chứng minh service đã yêu cầu lưu người dùng. `ArgumentCaptor<User>` giữ tham số để so sánh email và mật khẩu đã mã hóa.
- `verify(emailSender).sendWelcome(...)` xác nhận hành vi gửi thông báo được yêu cầu khi đường đi thành công.

Trong test email trùng, ta không stub hasher hoặc `save` vì nhánh này không được gọi đến chúng. Test kiểm chứng có ngoại lệ đúng và **không phát sinh tác động không mong muốn**. Với nhiều unit test, việc xác nhận kết quả hoặc trạng thái đầu ra là đủ; chỉ thêm `verify` khi tương tác là yêu cầu thực sự.

### Argument matcher và ArgumentCaptor dùng lúc nào?

**Argument matcher** phù hợp khi chỉ quan tâm một điều kiện về tham số truyền vào; **ArgumentCaptor** phù hợp khi cần lấy một đối tượng đã chuyển qua ranh giới và kiểm tra nhiều thuộc tính.

```java
// Matcher: xác nhận một lệnh lưu có đúng thuộc tính quan trọng.
verify(repository).save(argThat(user ->
    user.email().endsWith("@example.com")
        && !user.passwordHash().equals("plain-password")));

// Captor: lấy đối tượng đã truyền vào và kiểm tra từng thuộc tính.
ArgumentCaptor<User> captor = ArgumentCaptor.forClass(User.class);
verify(repository).save(captor.capture());
assertEquals("lan@example.com", captor.getValue().email());
```

Hai đoạn trên minh họa **hai cách thay thế nhau** trong các test riêng; nếu đặt cạnh test trước trên cùng mock, `verify` vẫn kiểm tra cùng lời gọi. Khi dùng matcher cho một lời gọi nhiều tham số, phải dùng matcher cho **mọi** tham số của lời gọi đó (ví dụ `verify(gateway).reserve(eq("sku-1"), anyInt())`); tránh trộn một matcher với một đối số thô. Các matcher như `anyString()` không khớp `null`; hãy chọn matcher phản ánh dữ liệu hợp lệ thật sự.

### Khi cần kiểm tra ngoại lệ từ phụ thuộc

Ví dụ, một cổng gửi email có thể báo lỗi. Với phương thức `void`, Mockito hỗ trợ `doThrow(...).when(...)`:

```java
doThrow(new IllegalStateException("SMTP unavailable"))
    .when(emailSender).sendWelcome("lan@example.com");

assertThrows(IllegalStateException.class,
    () -> service.register("lan@example.com", "plain-password"));
```

Đoạn này chỉ minh họa cú pháp và giả định các stub cho repository/hasher đã được thiết lập như đường đi thành công. Trong hệ thống thật, phải xác định yêu cầu nghiệp vụ trước: lỗi gửi email có làm hủy đăng ký, ghi nhận để thử lại hay đưa sự kiện vào hàng đợi? **Không nên biến phản ứng hiện tại của mã nguồn thành yêu cầu mà không kiểm tra đặc tả.**

## 5. Spy là một trường hợp cần thận trọng

Spy khác mock thông thường vì lời gọi không bị stub có thể thực thi mã thật, bao gồm truy cập trạng thái hoặc thực hiện tác động ngoài ý muốn. Nếu buộc phải stub phương thức trên spy, dạng `doReturn(...).when(spy)` thường an toàn hơn `when(spy.method()).thenReturn(...)`, vì vế `spy.method()` trong `when(...)` có thể chạy ngay trong lúc thiết lập.

```java
var realList = new java.util.ArrayList<String>();
var spyList = spy(realList);

doReturn("giả lập").when(spyList).get(0);
assertEquals("giả lập", spyList.get(0));
```

Đây là ví dụ minh họa sự khác biệt về cơ chế, không phải khuyến nghị spy các collection trong unit test thực tế. Spy một lớp nghiệp vụ phức tạp thường làm test khó hiểu vì test phụ thuộc một phần vào cài đặt bên trong. Hãy ưu tiên tách phụ thuộc qua interface hoặc constructor nếu cần cô lập hành vi.

## 6. Mocking có giới hạn gì trong integration test?

**Integration test** kiểm tra việc nhiều thành phần thật cộng tác qua một ranh giới tích hợp: service với ORM và database, ứng dụng với HTTP stack, hoặc publisher với message broker. Nếu mock chính thành phần tạo ra ranh giới cần kiểm tra, bài test không thể phát hiện lỗi ở ranh giới đó.

| Mục tiêu kiểm thử | Nên dùng thật | Có thể thay bằng test double | Điều test chứng minh |
| --- | --- | --- | --- |
| Unit test quy tắc đăng ký | `RegistrationService` và đối tượng miền thuần | Repository, hasher, cổng email | Service xử lý đúng kịch bản đã dàn dựng. |
| Integration test lưu người dùng | Repository thật, mapping ORM, database kiểm thử và giao dịch | Email sender hoặc hệ thống ngoài không nằm trong phạm vi | Câu lệnh, mapping, ràng buộc và giao dịch hoạt động với DB thật. |
| Integration test gọi dịch vụ HTTP | HTTP client thật, serializer, cấu hình request, lớp xử lý phản hồi | Server ngoài được thay bằng HTTP stub server có phản hồi kiểm soát | Ứng dụng phát request và xử lý HTTP thực tế đúng như hợp đồng được mô phỏng. |
| End-to-end test luồng đăng ký | Phần lớn các thành phần và đường đi triển khai gần thực tế | Chỉ các hệ thống ngoài cần cô lập theo môi trường kiểm thử | Luồng chính chạy được qua các lớp từ đầu vào đến đầu ra. |

Ví dụ:

- Nếu mock `UserRepository.save(...)`, test **không phát hiện** sai tên cột, lỗi mapping JPA, unique constraint hay rollback giao dịch. Để kiểm tra những lỗi đó, chạy repository và database thật trong môi trường kiểm thử (chẳng hạn database container phù hợp với hệ thống triển khai).
- Nếu mock trực tiếp phương thức của HTTP client, test **không phát hiện** sai URL, header, serialization, timeout hay cách đọc mã trạng thái. Để kiểm tra client, giữ HTTP client thật và dùng một HTTP stub server như WireMock ở đầu bên kia; đây vẫn là test tích hợp **với hợp đồng mô phỏng**, chưa chứng minh server của đối tác thực sự tương thích.
- Nếu mock toàn bộ service trong bài test controller, test có thể kiểm tra routing/validation hoặc phản hồi controller theo phạm vi thiết kế, nhưng **không chứng minh** luồng controller → service → repository hoạt động xuyên suốt.

Mocking vẫn có chỗ trong integration test, nhưng chỉ nên đặt tại **ranh giới nằm ngoài mục tiêu tích hợp**. Chẳng hạn, integration test “service ↔ database” có thể cô lập cổng email để test không gửi thư thật, trong khi vẫn giữ repository và database thật. Ngược lại, nếu mục tiêu là hợp đồng gửi email, phải dùng adapter/email client thật với một máy chủ thử nghiệm hoặc công cụ mô phỏng giao thức phù hợp.

## 7. Kiểm thử tương tác vừa đủ để tránh test dễ vỡ

Kiểm tra quá nhiều chi tiết lời gọi khiến test thất bại khi refactor dù hành vi quan sát được không đổi. Hãy phân biệt:

- **Tương tác thuộc hợp đồng:** “chỉ lưu một tài khoản khi email chưa được dùng”, “không gửi email khi đăng ký bị từ chối”. Các `verify` này có giá trị vì sai lệch sẽ ảnh hưởng kết quả hoặc tác động ngoài hệ thống.
- **Chi tiết cài đặt:** “phải gọi helper A trước helper B”, “gọi getter đúng một lần”, “không gọi thêm bất kỳ phương thức nào”. Những ràng buộc này thường không mang ý nghĩa nghiệp vụ và khiến test bị khóa chặt vào cấu trúc hiện tại.

Một số nguyên tắc thực hành:

1. **Ưu tiên assert kết quả/trạng thái** khi đơn vị có kết quả quan sát được. Dùng `verify` cho tác động quan trọng hoặc quy tắc “không được làm”.
2. **Stub tối thiểu** dữ liệu của kịch bản hiện tại. Tránh thiết lập chung hàng loạt stub không được dùng; Mockito strict stubbing có thể phát hiện stub thừa.
3. **Không mặc định dùng `verifyNoMoreInteractions(...)` trong mọi test.** Nó dễ khiến việc bổ sung logging hoặc lời gọi hợp lệ làm test hỏng dù hợp đồng không đổi.
4. **Tránh chuỗi mock sâu** như `order.getCustomer().getAddress().getZipCode()` với nhiều đối tượng giả. Đó có thể là dấu hiệu đơn vị đang phụ thuộc quá nhiều vào cấu trúc bên trong của cộng tác viên.
5. **Đừng mock chính đối tượng đang kiểm thử.** Hãy tạo đối tượng thật và mock những cộng tác viên cần cô lập. Nếu business rule nằm trong một lớp thuần, kiểm thử trực tiếp lớp đó.
6. **Không dùng mock để che vấn đề tích hợp.** Một test xanh khi repository/HTTP client bị mock cần được bổ sung bằng test dùng adapter thật tại đúng ranh giới rủi ro.

Ví dụ, khi đổi cách lưu từ `repository.save(user)` sang một cơ chế phát sự kiện nhưng nghiệp vụ vẫn đảm bảo tài khoản được tạo, unit test xác nhận đúng **lời gọi save** sẽ thất bại và cần cập nhật theo hợp đồng mới. Vì thế nên đặt tên test theo hành vi, chọn đối tượng kiểm thử thích hợp và tránh coi thứ tự gọi nội bộ là chuẩn ổn định nếu đặc tả không đòi hỏi.

## 8. Chọn loại test theo câu hỏi cần trả lời

Trước khi viết test, hãy phát biểu rõ mình cần bằng chứng nào:

| Câu hỏi | Kiểu test và kỹ thuật phù hợp |
| --- | --- |
| Nếu email đã tồn tại thì service có từ chối và không gửi thư không? | Unit test; stub kết quả `existsByEmail`, assert ngoại lệ, verify không gửi thư. |
| Mật khẩu đã biến đổi trước khi gửi sang cổng lưu trữ chưa? | Unit test; stub hasher, dùng `ArgumentCaptor` với tham số `save`. |
| Repository có lưu đúng cột, ràng buộc duy nhất và rollback không? | Integration test với repository, ORM và DB thật. |
| Client có gửi JSON, header và xử lý response đúng không? | Integration/contract test với HTTP client thật và HTTP stub server. |
| Người dùng có đăng ký thành công qua API sau khi triển khai không? | Test end-to-end trên môi trường thử nghiệm với các kết nối cần thiết. |

**Tự kiểm tra trước khi hoàn tất bài test:** đơn vị nào đang được kiểm chứng, mock nào đang tạo giả định, khẳng định nào thực sự phản ánh yêu cầu, và rủi ro tích hợp nào vẫn cần một test khác? Trả lời được bốn câu hỏi này giúp sử dụng Mockito đúng mức: unit test đủ nhanh và rõ ràng, còn integration test đủ thật để bắt lỗi tại các mối nối giữa thành phần.
