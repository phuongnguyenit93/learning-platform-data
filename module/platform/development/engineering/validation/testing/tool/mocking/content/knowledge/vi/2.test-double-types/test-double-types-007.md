# Tự viết test double bằng lớp Java và đối chiếu với mock sinh tự động

Khi một unit test cần thay thế phụ thuộc, Java cho phép ta tự viết một lớp triển khai interface dành riêng cho kiểm thử. Mockito cũng có thể tạo mock ngay lúc chạy, cấu hình phản hồi và ghi nhận lời gọi mà không cần viết lớp triển khai đó bằng tay. Hai cách đều hữu ích, nhưng giải quyết những nhu cầu hơi khác nhau: **test double tự viết phù hợp khi cần hành vi đơn giản, có ý nghĩa và tái sử dụng; mock sinh tự động phù hợp khi cần điều khiển phản hồi hoặc xác minh tương tác nhanh chóng.**

Bài này thực hành hai cách trên cùng một tình huống đăng ký người dùng. Qua đó, ta sẽ phân biệt stub, fake, recording double và mock Mockito, biết khi nào nên dùng từng loại, cũng như tránh biến test double thành một bản sao phức tạp của hệ thống thật.

## 1. Test double tự viết chỉ là một lớp Java có thể thay thế phụ thuộc

Giả sử `RegistrationService` kiểm tra email đã tồn tại chưa, lưu người dùng mới và gửi email chào mừng. Hai phụ thuộc bên ngoài được biểu diễn bằng interface:

```java
public interface UserRepository {
    boolean existsByEmail(String email);
    void save(User user);
}

public interface WelcomeMailer {
    void sendWelcome(String email);
}

public record User(String email) {}
```

Service nhận phụ thuộc qua constructor:

```java
import java.util.Locale;
import java.util.Objects;

public final class RegistrationService {
    private final UserRepository users;
    private final WelcomeMailer mailer;

    public RegistrationService(UserRepository users, WelcomeMailer mailer) {
        this.users = Objects.requireNonNull(users);
        this.mailer = Objects.requireNonNull(mailer);
    }

    public RegistrationResult register(String rawEmail) {
        String email = Objects.requireNonNull(rawEmail)
            .trim()
            .toLowerCase(Locale.ROOT);
        if (email.isBlank()) {
            throw new IllegalArgumentException("Email không được để trống");
        }

        if (users.existsByEmail(email)) {
            return RegistrationResult.ALREADY_EXISTS;
        }

        users.save(new User(email));
        mailer.sendWelcome(email);
        return RegistrationResult.REGISTERED;
    }
}

enum RegistrationResult {
    REGISTERED,
    ALREADY_EXISTS
}
```

Trong production, `UserRepository` có thể được triển khai bằng JDBC/JPA và `WelcomeMailer` có thể gọi dịch vụ email. Unit test của service không cần các thành phần đó. Chỉ cần truyền vào hai đối tượng khác cùng thực hiện hợp đồng interface.

Một lớp test double tự viết không có cú pháp đặc biệt của Java. Nó thường là lớp `private` hoặc package-private trong thư mục test, `implements` interface cần thay thế và cung cấp đúng hành vi mà test cần. Vì service phụ thuộc vào interface, test có thể chọn triển khai thật, triển khai trong bộ nhớ hoặc mock Mockito mà không đổi logic service.

## 2. Ba cách tự viết double thường dùng

### Stub: trả về câu trả lời đã định trước

Stub giúp ép service đi vào một nhánh cụ thể. Ví dụ, để kiểm tra email trùng, ta muốn `existsByEmail(...)` luôn trả về `true`:

```java
final class ExistingUserRepositoryStub implements UserRepository {
    @Override
    public boolean existsByEmail(String email) {
        return true;
    }

    @Override
    public void save(User user) {
        throw new AssertionError("Không được lưu người dùng đã tồn tại");
    }
}
```

Phương thức `save` ném lỗi nếu bị gọi ngoài dự kiến. Cách này hữu ích khi lời gọi đó phải bị cấm trong kịch bản đang kiểm tra. Stub chỉ mô phỏng phần hợp đồng cần thiết; nó không cần giả lập cả repository thật.

### Fake: triển khai đơn giản nhưng có trạng thái hoạt động

Fake thực hiện một phiên bản nhỏ của hành vi thật. Repository trong bộ nhớ là ví dụ điển hình:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryUserRepository implements UserRepository {
    private final Map<String, User> byEmail = new HashMap<>();

    @Override
    public boolean existsByEmail(String email) {
        return byEmail.containsKey(email);
    }

    @Override
    public void save(User user) {
        byEmail.put(user.email(), user);
    }

    Optional<User> findByEmail(String email) {
        return Optional.ofNullable(byEmail.get(email));
    }
}
```

Fake này có thể lưu và tìm người dùng trong bộ nhớ, nhờ đó test quan sát trạng thái sau khi service chạy. Nó không mô phỏng transaction, index, SQL hay tính đồng thời của database. Phạm vi đơn giản đó là có chủ ý: fake chỉ cần đủ đúng với hợp đồng mà các unit test sử dụng.

### Recording double: ghi lại dữ liệu đã nhận

Khi cần biết service đã yêu cầu gửi email đến ai, có thể viết một đối tượng ghi nhận các địa chỉ nhận:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingWelcomeMailer implements WelcomeMailer {
    private final List<String> recipients = new ArrayList<>();

    @Override
    public void sendWelcome(String email) {
        recipients.add(email);
    }

    List<String> recipients() {
        return List.copyOf(recipients);
    }
}
```

Đây là một recording fake: nó thực hiện hợp đồng gửi email ở mức tối giản bằng cách ghi lại yêu cầu, không gửi email thật. Test có thể kiểm tra danh sách `recipients()` sau khi gọi service. Nếu một lớp bọc một đối tượng thật, chuyển tiếp lời gọi đến đối tượng đó và đồng thời ghi nhận hoặc quan sát lời gọi, nó gần với vai trò *spy* hơn. Recording double ở trên không gọi dịch vụ email thật nên không phải spy theo nghĩa đó.

## 3. Kiểm thử với các lớp double tự viết

Ví dụ dưới dùng JUnit 5. Fake repository lưu người dùng mới, còn recording mailer giữ lại yêu cầu gửi email:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class RegistrationServiceManualDoubleTest {
    @Test
    void dangKyNguoiDungMoiThiLuuVaGuiEmailChaoMung() {
        var users = new InMemoryUserRepository();
        var mailer = new RecordingWelcomeMailer();
        var service = new RegistrationService(users, mailer);

        RegistrationResult result = service.register(" An@Example.com ");

        assertEquals(RegistrationResult.REGISTERED, result);
        assertEquals(Optional.of(new User("an@example.com")),
                     users.findByEmail("an@example.com"));
        assertEquals(List.of("an@example.com"), mailer.recipients());
    }

    @Test
    void emailDaTonTaiThiKhongGuiEmailChaoMung() {
        var mailer = new RecordingWelcomeMailer();
        var service = new RegistrationService(
            new ExistingUserRepositoryStub(), mailer
        );

        RegistrationResult result = service.register("an@example.com");

        assertEquals(RegistrationResult.ALREADY_EXISTS, result);
        assertTrue(mailer.recipients().isEmpty());
    }
}
```

Ở test đầu, ta xác nhận kết quả, trạng thái repository và danh sách người nhận. Những quan sát này thể hiện hành vi bên ngoài mà người dùng service quan tâm. Ở test thứ hai, stub ép service vào nhánh email trùng; `save` sẽ làm test thất bại ngay nếu service vi phạm quy tắc, còn danh sách người nhận xác nhận email chào mừng không được gửi.

Điểm mạnh của cách này là mã Java thông thường: dễ đặt breakpoint, đọc được hành vi, có thể dùng lại qua nhiều test và không cần thư viện mock. Đổi lại, mỗi lớp cần được viết và bảo trì. Nếu interface thay đổi, các lớp tự viết phải cập nhật theo; nếu viết double quá tổng quát, ta có thể vô tình xây dựng một hệ thống giả lớn hơn nhu cầu kiểm thử.

## 4. Cùng kịch bản với mock sinh tự động bằng Mockito

Mockito tạo một đối tượng mock trong lúc chạy dựa trên kiểu cần thay thế. Mock có thể ghi nhận lời gọi, trả về giá trị được cấu hình và cho phép test xác minh tương tác. Ta không cần tự viết lớp `implements UserRepository` hoặc `implements WelcomeMailer` cho từng test.

Với JUnit 5, có thể dùng `@Mock` cùng `MockitoExtension`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceMockitoTest {
    @Mock UserRepository users;
    @Mock WelcomeMailer mailer;

    @Test
    void dangKyNguoiDungMoiThiLuuVaGuiEmailChaoMung() {
        when(users.existsByEmail("an@example.com")).thenReturn(false);
        var service = new RegistrationService(users, mailer);

        RegistrationResult result = service.register(" An@Example.com ");

        assertEquals(RegistrationResult.REGISTERED, result);

        ArgumentCaptor<User> savedUser = ArgumentCaptor.forClass(User.class);
        verify(users).save(savedUser.capture());
        assertEquals(new User("an@example.com"), savedUser.getValue());
        verify(mailer).sendWelcome("an@example.com");
    }

    @Test
    void emailDaTonTaiThiKhongLuuVaKhongGuiEmail() {
        when(users.existsByEmail("an@example.com")).thenReturn(true);
        var service = new RegistrationService(users, mailer);

        RegistrationResult result = service.register("an@example.com");

        assertEquals(RegistrationResult.ALREADY_EXISTS, result);
        verify(users, never()).save(any(User.class));
        verifyNoInteractions(mailer);
    }
}
```

`when(...).thenReturn(...)` cấu hình câu trả lời của mock repository. `verify(...)` xác nhận lời gọi có ý nghĩa, còn `ArgumentCaptor` lấy đối tượng `User` thực tế đã được truyền vào `save`. `never()` và `verifyNoInteractions(...)` diễn đạt các tương tác bị cấm trong nhánh email trùng.

Có thể tạo mock tường minh bằng `mock(UserRepository.class)` thay cho annotation:

```java
UserRepository users = org.mockito.Mockito.mock(UserRepository.class);
WelcomeMailer mailer = org.mockito.Mockito.mock(WelcomeMailer.class);
```

`@Mock` chỉ là cách khai báo gọn; việc tạo mock vẫn do Mockito thực hiện. Cơ chế bên dưới dùng mock maker được cấu hình để tạo đối tượng có thể chặn và ghi nhận lời gọi. Cách triển khai cụ thể có thể thay đổi theo mock maker, vì vậy khi sử dụng ta nên dựa vào API Mockito thay vì giả định mock luôn là một loại Java dynamic proxy nhất định.

Mock sinh tự động **không tự biết quy tắc nghiệp vụ** của repository hay mailer. Nó không tự trở thành database trong bộ nhớ hoặc dịch vụ email giả. Test phải cấu hình những phản hồi cần thiết; nếu không, Mockito sẽ dùng câu trả lời mặc định theo kiểu trả về và cấu hình hiện hành. Vì vậy, hãy stub rõ những kết quả có ảnh hưởng đến nhánh logic đang kiểm thử.

## 5. Đặt hai cách cạnh nhau

| Tiêu chí | Test double tự viết | Mock sinh tự động bằng Mockito |
| --- | --- | --- |
| Cách tạo | Viết lớp `implements` interface và định nghĩa hành vi. | Gọi `mock(...)` hoặc dùng `@Mock`. |
| Hành vi | Có thể chứa logic đơn giản, trạng thái trong bộ nhớ hoặc dữ liệu ghi nhận. | Chủ yếu phản hồi theo stubbing và ghi nhận tương tác. |
| Kiểm tra kết quả | Thường kiểm tra trạng thái mà fake lưu hoặc kết quả trả về. | Kiểm tra kết quả, `verify`, `ArgumentCaptor` và matcher. |
| Khả năng tái sử dụng | Tốt khi có fake ổn định dùng trong nhiều test. | Tốt cho các tình huống cần cấu hình riêng từng test. |
| Chi phí ban đầu | Tốn công viết lớp và phương thức hỗ trợ. | Ít mã khởi tạo, cần hiểu API và quy tắc matcher. |
| Rủi ro | Fake lệch hợp đồng thật hoặc phình to thành implementation thứ hai. | Test gắn chặt vào chi tiết tương tác, stub quá nhiều hoặc xác minh quá mức. |
| Thư viện cần có | Java và framework test; không bắt buộc thư viện mocking. | Mockito và cấu hình tích hợp test tương ứng. |

Không có lựa chọn nào luôn tốt hơn. Nếu nhiều test cần một repository trong bộ nhớ với hành vi nhất quán, fake tự viết thường rõ ràng và tiết kiệm công cấu hình. Nếu một test chỉ cần ép `existsByEmail` trả `true` và xác nhận `save` không được gọi, mock Mockito ngắn gọn. Với các cộng tác viên thuần, không có tác dụng ngoài, đôi khi dùng luôn đối tượng thật còn đơn giản hơn cả hai cách.

## 6. Tránh những double khó bảo trì

**Không viết lại cả hệ thống thật trong fake.** `InMemoryUserRepository` chỉ cần lưu và tìm theo email cho những test sử dụng nó. Nếu fake bắt đầu mô phỏng transaction, lock, index, retry và mọi hành vi của database, chi phí bảo trì sẽ tăng và nó vẫn không thể chứng minh database thật hoạt động đúng. Những đặc tính đó cần integration test với database phù hợp.

**Không dùng stub trả lời giống nhau cho mọi đầu vào nếu điều đó che giấu lỗi.** `ExistingUserRepositoryStub` cố ý trả `true` cho mọi email vì test chỉ có một tình huống. Nếu tái sử dụng stub ở nhiều kịch bản, hãy cho phép cấu hình email cụ thể hoặc dùng fake có trạng thái để tránh tạo kết quả không thực tế.

**Không biến recording fake thành bộ đếm mọi chi tiết nội bộ.** Ghi nhận người nhận email là hữu ích vì đó là tác động cần bảo đảm. Ghi lại từng getter, từng lần đọc thuộc tính và thứ tự các bước phụ không có ý nghĩa nghiệp vụ sẽ khiến test thất bại khi refactor.

**Không xác minh tương tác Mockito chỉ vì có thể xác minh.** Một test thường nên khẳng định đầu ra hoặc trạng thái quan sát được trước. Dùng `verify` khi lời gọi đó chính là hợp đồng: ví dụ gửi email sau khi đăng ký thành công, hoặc tuyệt đối không gửi khi email đã tồn tại. Tránh `verifyNoMoreInteractions` nếu các lời gọi bổ sung không ảnh hưởng đến yêu cầu.

**Không nhầm mock với fake.** Mock Mockito thường không có logic nghiệp vụ của một repository thật; nó trả lời theo stubbing. Fake tự viết có thể xử lý nhiều thao tác liên tiếp và giữ trạng thái. Cả hai đều là test double, nhưng chúng mang lại loại bằng chứng khác nhau.

**Không để double phụ thuộc vào implementation production.** Test double nên thực hiện hợp đồng public của interface. Nếu fake cần gọi trực tiếp các lớp nội bộ của repository thật, ranh giới cô lập đã bị mờ và fake có thể trở nên khó hiểu.

## 7. Quy trình chọn cách viết double

Trước khi tạo lớp test double hoặc thêm `@Mock`, hãy xác định mục đích cụ thể:

1. **Cần ép một câu trả lời để kiểm tra nhánh?** Dùng stub tự viết hoặc `when(...).thenReturn(...)` của Mockito.
2. **Cần một thành phần có trạng thái đơn giản qua nhiều lời gọi?** Dùng fake, chẳng hạn repository trong bộ nhớ.
3. **Cần ghi nhận một tác động để kiểm tra dữ liệu gửi đi?** Dùng recording fake hoặc mock kết hợp `ArgumentCaptor`.
4. **Cần quan sát một đối tượng thật đồng thời giữ hành vi của nó?** Cân nhắc spy; chỉ dùng khi thật sự cần, vì đối tượng thật vẫn có thể tạo tác dụng ngoài.
5. **Cần kiểm tra adapter với database, filesystem hoặc API thật?** Viết integration/contract test tại ranh giới đó; mock không thể chứng minh kết nối thật hoạt động.
6. **Double có đang dài hoặc khó hiểu hơn logic cần kiểm thử?** Thu hẹp hợp đồng mà test sử dụng, hoặc xem xét dùng đối tượng thật đơn giản.

### Bài tập tự kiểm tra

Một `InventoryService` gọi `InventoryRepository.findQuantity(sku)` và `InventoryRepository.save(stock)`. Bạn muốn kiểm tra khi tồn kho nhỏ hơn số lượng đặt thì service trả về `INSUFFICIENT_STOCK` và không lưu thay đổi.

- Nếu chỉ muốn ép `findQuantity` trả về `2`, nên dùng loại double nào?
- Nếu nhiều test cần thêm, trừ và truy vấn tồn kho qua nhiều lần gọi, loại nào phù hợp hơn?
- Nếu dùng Mockito, tương tác nào nên được xác minh?

**Gợi ý:** Một stub tự viết hoặc Mockito stub đều có thể trả về `2`. Nếu cần mô hình tồn kho có trạng thái qua nhiều thao tác, fake trong bộ nhớ phù hợp hơn. Với mock Mockito, có thể xác minh `save` không được gọi; cũng nên khẳng định kết quả `INSUFFICIENT_STOCK`. Không cần xác minh những lời gọi đọc phụ nếu chúng không phải hợp đồng của service.

Một test double tốt giúp bài test kiểm soát được tình huống và quan sát được hành vi cần thiết. Hãy tự viết lớp Java khi hành vi đơn giản đó có giá trị sử dụng lại; hãy dùng mock Mockito khi cấu hình phản hồi và xác minh tương tác là cách ngắn gọn nhất để diễn đạt yêu cầu. Dù chọn cách nào, test nên tập trung vào hợp đồng của đơn vị đang kiểm thử để vẫn có giá trị sau khi cấu trúc nội bộ được refactor.
