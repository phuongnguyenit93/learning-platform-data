# MockitoExtension trong vòng đời JUnit Jupiter

Mockito giúp cô lập phụ thuộc của một class Java bằng mock, stub và spy. JUnit Jupiter (JUnit 5) cung cấp **extension model** để chuẩn bị và dọn dẹp tài nguyên theo vòng đời của từng bài test. `MockitoExtension` là điểm nối giữa hai thư viện: nó xử lý các annotation của Mockito, cung cấp mock cho một số tham số và quản lý phiên làm việc Mockito quanh từng test.

Thay vì tự gọi `MockitoAnnotations.openMocks(this)` rồi nhớ đóng tài nguyên, ta thường chỉ cần đăng ký:

```java
@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;
}
```

Nhờ đó, các field `@Mock` sẵn sàng **trước khi `@BeforeEach` chạy**; sau mỗi test, extension hoàn tất việc quản lý session và kiểm tra một số vấn đề stubbing, chẳng hạn stub không được dùng. Tuy nhiên, extension **không tự viết assertion**, không chứng minh nghiệp vụ đúng và không thay thế thiết kế dependency injection.

> Quy tắc quan trọng: **JUnit Jupiter điều phối vòng đời; MockitoExtension quản lý mock; đối tượng nghiệp vụ đang kiểm thử vẫn nên là instance thật.**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Cấu hình JUnit Jupiter cùng `mockito-junit-jupiter` và đăng ký `@ExtendWith(MockitoExtension.class)`.
2. Hiểu thứ tự `@BeforeEach`, test, `@AfterEach` và những callback của MockitoExtension.
3. Khai báo và sử dụng `@Mock`, `@Captor`, `@Spy`, `@InjectMocks` trong một lớp test Jupiter.
4. Phân biệt mock trên **field** với mock được tạo từ **tham số `@Mock`** của test/lifecycle method.
5. Dùng `when(...).thenReturn(...)`, `assertEquals`, `assertThrows` và `verify(...)` theo đúng Arrange–Act–Assert.
6. Nhận diện `UnnecessaryStubbingException`, stubbing argument mismatch và cấu hình strictness hợp lý.
7. Giữ các test độc lập khi dùng `@ParameterizedTest`, `@Nested` hoặc `@TestInstance(PER_CLASS)`.
8. Tránh trộn cách khởi tạo Mockito thủ công với extension, và phân biệt setup JUnit 4 với JUnit Jupiter.

## 2. Phân vai: JUnit Jupiter và Mockito làm việc gì?

| Thành phần | Vai trò |
| --- | --- |
| `@Test` của Jupiter | Đánh dấu một phương thức kiểm thử |
| `@BeforeEach` | Chuẩn bị fixture trước **mỗi lần thực thi test** |
| `@AfterEach` | Dọn dẹp/assert bổ sung sau test, nếu thực sự cần |
| `@ExtendWith(MockitoExtension.class)` | Đăng ký extension quản lý vòng đời Mockito |
| `@Mock` | Yêu cầu tạo mock cho field/parameter được hỗ trợ |
| `@Spy` | Tạo spy có hành vi thực mặc định, cần thận trọng với side effect |
| `@Captor` | Chuẩn bị `ArgumentCaptor<T>` |
| `@InjectMocks` | Thử inject các mock/spy vào đối tượng đích |
| `when(...).thenReturn(...)` | Stub phản hồi của dependency |
| `verify(...)` | Kiểm chứng lời gọi đã được gửi đến mock |
| `assertEquals`, `assertThrows` | Assert kết quả/ngoại lệ của **SUT thật** |

**SUT** (*System Under Test*) là đối tượng cần kiểm thử. Với một service đặt hàng, SUT thường là service thật; repository, HTTP client hoặc message gateway là các dependency được thay bằng mock.

MockitoExtension làm cho việc sử dụng mock thuận tiện, nhưng bản chất của **unit test** vẫn là gọi code thật ở SUT, điều khiển dependency và quan sát kết quả.

## 3. Cấu hình dependency cho JUnit 5 và Mockito

Ví dụ với Gradle Kotlin DSL (`build.gradle.kts`), dùng các phiên bản tương thích mà dự án đã quản lý:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.mockito:mockito-junit-jupiter:<mockito-version>")
}

tasks.test {
    useJUnitPlatform()
}
```

`<junit-version>` và `<mockito-version>` là **placeholder để thay bằng phiên bản thật**, không phải nội dung có thể chạy nguyên văn. Có thể dùng dependency management/BOM của dự án thay vì khai báo version ở từng dòng. Artifact `mockito-junit-jupiter` thường kéo theo phần Mockito cần thiết; hãy kiểm tra dependency graph khi quản lý version riêng.

Các import chính:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;
```

Không dùng `org.junit.Test` của JUnit 4 chung với `org.junit.jupiter.api.Test` trong cùng ví dụ Jupiter. Cũng không dùng `@RunWith(MockitoJUnitRunner.class)` để kích hoạt MockitoExtension: `@RunWith` thuộc mô hình runner của JUnit 4, còn `@ExtendWith` là của Jupiter.

### Extension được đăng ký ở đâu?

```java
@ExtendWith(MockitoExtension.class)
class MyServiceTest {
    // Các field @Mock / @Spy / @Captor / @InjectMocks.
}
```

Thường đăng ký trên **class**. JUnit 5 còn hỗ trợ cơ chế đăng ký extension ở những phạm vi phù hợp khác, nhưng để người học dễ hiểu vòng đời, hãy bắt đầu với annotation cấp class và mỗi test tự khai báo stubbing cần thiết.

## 4. Vòng đời chính xác của một test sử dụng MockitoExtension

Mặc định, JUnit Jupiter dùng `@TestInstance(TestInstance.Lifecycle.PER_METHOD)`: mỗi phương thức test nhận một instance test class mới. Trên mỗi lượt chạy test, quy trình đơn giản hóa như sau:

```mermaid
flowchart TD
    A["JUnit tạo test instance (mặc định PER_METHOD)"] --> B["MockitoExtension: trước mỗi test"]
    B --> C["Khởi tạo field @Mock/@Spy/@Captor và session"]
    C --> D["@BeforeEach của user"]
    D --> E["@Test hoặc một lượt @ParameterizedTest"]
    E --> F["@AfterEach của user"]
    F --> G["MockitoExtension: sau mỗi test"]
    G --> H["Kết thúc session, xử lý strict stubbing và cleanup"]
```

Trong mô hình callback của Jupiter:

- `BeforeEachCallback` của extension chạy **trước** các method `@BeforeEach` của người dùng.
- `AfterEachCallback` của extension chạy **sau** các method `@AfterEach` của người dùng.
- MockitoExtension quản lý các annotation/mock session trong khoảng thời gian đó; cách triển khai chi tiết phụ thuộc phiên bản Mockito.
- Tham số có annotation `@Mock` có thể được extension cung cấp cho các phương thức Jupiter được hỗ trợ.

Hệ quả trực tiếp:

```java
@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;
    RegistrationService service;

    @BeforeEach
    void setUp() {
        // Cả hai mock đã được MockitoExtension khởi tạo.
        service = new RegistrationService(accounts, welcomes);
    }
}
```

Đoạn trên cho thấy cả hai field `@Mock` đã sẵn sàng khi `@BeforeEach` bắt đầu; constructor nhận đúng dependency mà test sẽ dùng trong từng kịch bản.

### @BeforeAll không tương đương @BeforeEach

`@BeforeAll` chạy trước các lượt test, **không phải** sau bước extension chuẩn bị field `@Mock` cho một test cụ thể. Đừng tạo SUT phụ thuộc `@Mock` trong `@BeforeAll` rồi mong mock đã sẵn sàng. Với JUnit mặc định, `@BeforeAll` thường là static; hãy tạo SUT trong `@BeforeEach` hoặc ngay trong từng `@Test`.

## 5. Ví dụ thực tế: đăng ký tài khoản có hai dependency

Ta xây một use case Java 17: xác minh email chưa tồn tại, lưu tài khoản mới và gửi thông báo chào mừng. Repository và gateway gửi thông báo có thể chạm database/network, nên trong unit test chúng là mock.

### 5.1. Production code

```java
record RegistrationRequest(String email, String plan) {}
record RegistrationReceipt(String memberId, String email) {}

interface AccountRepository {
    boolean existsByEmail(String email);
    String create(String email, String plan);
}

interface WelcomeGateway {
    void sendWelcome(String email, String memberId);
}

final class DuplicateEmailException extends RuntimeException {
    DuplicateEmailException(String email) {
        super("Email đã tồn tại: " + email);
    }
}

final class RegistrationService {
    private final AccountRepository accounts;
    private final WelcomeGateway welcomes;

    RegistrationService(
            AccountRepository accounts,
            WelcomeGateway welcomes) {
        this.accounts = java.util.Objects.requireNonNull(accounts);
        this.welcomes = java.util.Objects.requireNonNull(welcomes);
    }

    RegistrationReceipt register(RegistrationRequest request) {
        if (request == null
                || request.email() == null || request.email().isBlank()
                || request.plan() == null || request.plan().isBlank()) {
            throw new IllegalArgumentException("Đăng ký không hợp lệ");
        }

        if (accounts.existsByEmail(request.email())) {
            throw new DuplicateEmailException(request.email());
        }

        String memberId =
                accounts.create(request.email(), request.plan());
        if (memberId == null || memberId.isBlank()) {
            throw new IllegalStateException("Không nhận được mã thành viên");
        }

        welcomes.sendWelcome(request.email(), memberId);
        return new RegistrationReceipt(memberId, request.email());
    }
}
```

**Hợp đồng nghiệp vụ cần kiểm tra:**

1. Dữ liệu sai phải bị từ chối trước khi gọi bất kỳ port nào.
2. Email đã tồn tại thì không lưu thêm tài khoản, không gửi lời chào.
3. Thành công: phải lưu đúng email/gói dịch vụ và gửi chào mừng tới đúng email, kèm mã vừa tạo.
4. Repository lỗi hoặc trả mã rỗng thì không gửi thông báo thành công.

### 5.2. Lớp test JUnit Jupiter + MockitoExtension hoàn chỉnh

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    RegistrationService service;

    @BeforeEach
    void setUp() {
        // @Mock đã được khởi tạo khi @BeforeEach bắt đầu.
        service = new RegistrationService(accounts, welcomes);
    }

    private RegistrationRequest validRequest() {
        return new RegistrationRequest("lan@example.test", "PRO");
    }

    @Test
    void dangKyThanhCongLuuVaGuiThongBaoDungNguoi() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(false);
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationReceipt actual =
                service.register(validRequest());

        assertEquals(
                new RegistrationReceipt("M-42", "lan@example.test"),
                actual);
        verify(accounts).existsByEmail("lan@example.test");
        verify(accounts).create("lan@example.test", "PRO");
        verify(welcomes).sendWelcome("lan@example.test", "M-42");
    }

    @Test
    void emailTrungThiKhongTaoMoiVaKhongGuiThongBao() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(true);

        assertThrows(DuplicateEmailException.class,
                () -> service.register(validRequest()));

        verify(accounts).existsByEmail("lan@example.test");
        verify(accounts, never()).create(
                "lan@example.test", "PRO");
        verifyNoInteractions(welcomes);
    }

    @Test
    void duLieuSaiThiKhongGoiDependency() {
        RegistrationRequest invalid =
                new RegistrationRequest("", "PRO");

        assertThrows(IllegalArgumentException.class,
                () -> service.register(invalid));

        verifyNoInteractions(accounts, welcomes);
    }

    @Test
    void repositoryLoiThiKhongGuiThongBao() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(false);
        when(accounts.create("lan@example.test", "PRO"))
                .thenThrow(new IllegalStateException("Database unavailable"));

        assertThrows(IllegalStateException.class,
                () -> service.register(validRequest()));

        verifyNoInteractions(welcomes);
    }

    @Test
    void repositoryTraMaRongThiKhongGuiThongBao() {
        when(accounts.existsByEmail("lan@example.test"))
                .thenReturn(false);
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("");

        assertThrows(IllegalStateException.class,
                () -> service.register(validRequest()));

        verifyNoInteractions(welcomes);
    }
}
```

Không cần `MockitoAnnotations.openMocks(this)` trong `setUp()`. Extension đã thực hiện công việc khởi tạo mock trước khi method này chạy. Đồng thời, khi test kết thúc, extension quản lý cleanup; bạn không cần gọi `Mockito.reset(accounts, welcomes)` sau mỗi test.

**Vì sao test lại stub riêng trong mỗi method?** Mỗi kịch bản chỉ định nghĩa phản hồi mà nó thực sự cần. Điều này tránh stubbing thừa ở `@BeforeEach` và làm nguyên nhân thất bại dễ đọc hơn.

### Arrange – Act – Assert/Verify

```text
Arrange: MockitoExtension tạo mock; @BeforeEach tạo SUT;
         @Test khai báo stubbing của đúng nhánh.
Act:     gọi service.register(request) trên service THẬT.
Assert:  kiểm tra receipt hoặc exception.
Verify:  kiểm tra lời gọi có ý nghĩa và side effect bị cấm.
```

Các lời gọi `verify(...)` không chứng minh database đã lưu thật hoặc email đã gửi thật. Điều đó là công việc của integration/contract test đối với adapter của `AccountRepository` và `WelcomeGateway`.

## 6. @Mock trên field: vòng đời gắn với từng test

Khi bạn khai báo:

```java
@Mock AccountRepository accounts;
@Mock WelcomeGateway welcomes;
```

MockitoExtension sẽ tạo mock thích hợp cho từng test và gán vào field. Với chế độ JUnit `PER_METHOD` mặc định, mỗi test có **instance test class mới**, nên các field không dùng chung với test khác. Các lời gọi đã ghi nhận, stubbing và state mock của test trước không được xem là dữ liệu cho test kế tiếp.

Việc mock được chuẩn bị trước `@BeforeEach` là lý do ta có thể:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);
}
```

Mỗi lần test chạy, một service mới tham chiếu tới những mock tương ứng với lượt test ấy.

**Đừng kiểm tra việc Mockito tạo mock bằng cách assert `accounts != null` ở mọi test**: đây là trách nhiệm của extension. Test nên tập trung vào nghiệp vụ, ví dụ assert receipt và verify gateway được gọi với đúng tham số.

## 7. @Mock trên tham số: ParameterResolver của Jupiter

MockitoExtension còn hỗ trợ tạo mock cho **tham số annotated `@Mock`** của các method do Jupiter quản lý. Khi một test chỉ cần một dependency trong phạm vi method, cách này gọn:

Ví dụ sau tạo cả hai mock từ tham số của `@Test`, thay vì khai báo field `@Mock`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationParameterMockTest {
    @Test
    void thamSoMockDuocTaoRiengChoTest(
            @Mock AccountRepository accounts,
            @Mock WelcomeGateway welcomes) {

        RegistrationService service =
                new RegistrationService(accounts, welcomes);
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationReceipt actual = service.register(
                new RegistrationRequest("lan@example.test", "PRO"));

        assertEquals("M-42", actual.memberId());
        verify(welcomes).sendWelcome("lan@example.test", "M-42");
    }
}
```

Trong ví dụ này, các mock chỉ phục vụ test method đó. `accounts.existsByEmail(...)` chưa được stub nên theo phản hồi mặc định của mock boolean, nó trả `false`; khi muốn kịch bản nêu rõ trạng thái “chưa tồn tại”, có thể stub `false` một cách tường minh ngay trong method. Ở ví dụ này, mục tiêu là minh họa **parameter injection**, không phải kiểm tra toàn bộ nhánh.

### Có thể dùng @Mock ở @BeforeEach?

```java
@BeforeEach
void setup(@Mock AuditGateway audit) {
    // audit là mock được cấp cho lời gọi @BeforeEach này.
}
```

Nhưng **không được mặc định** mock `@Mock AuditGateway audit` trong `@BeforeEach` là **cùng instance** với một mock `@Mock AuditGateway audit` được cấp cho tham số `@Test` khác. Mỗi điểm resolution có thể nhận mock riêng. Nếu cả `setUp()` lẫn `@Test` cần truy cập **cùng một collaborator**, dùng field `@Mock` và truyền nó cho SUT.

Đây là điểm khác biệt quan trọng giữa **field injection** và **parameter injection** của MockitoExtension.

## 8. @Captor với MockitoExtension

`@Captor` cho phép extension khởi tạo một `ArgumentCaptor<T>` cho test thay vì bạn tự gọi `ArgumentCaptor.forClass(...)`:

```java
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class RegistrationCaptorTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;
    @Captor ArgumentCaptor<String> memberIdCaptor;

    @Test
    void captureMaDuocGuiChoWelcomeGateway() {
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationService service =
                new RegistrationService(accounts, welcomes);
        service.register(
                new RegistrationRequest("lan@example.test", "PRO"));

        verify(welcomes).sendWelcome(
                eq("lan@example.test"),
                memberIdCaptor.capture());

        assertEquals("M-42", memberIdCaptor.getValue());
    }
}
```

Vì tham số đầu dùng `eq(...)` và tham số thứ hai dùng `capture()` (một matcher của Mockito), quy tắc **tất cả đối số phải dùng matcher khi đã có matcher** được đáp ứng.

**Không cần captor** nếu chỉ muốn assert một giá trị chính xác: `verify(welcomes).sendWelcome("lan@example.test", "M-42")` ngắn và rõ hơn. Captor hữu ích nhất khi tham số là DTO lớn hoặc cần nhiều assertion sau khi Act.

## 9. @Spy trong vòng đời của extension

`@Spy` dùng khi bạn muốn một collaborator phần lớn chạy **method thật**, chỉ stub một phần:

```java
class GreetingFormatter {
    String format(String email) {
        return "Xin chào " + email;
    }
}

@ExtendWith(MockitoExtension.class)
class GreetingSpyTest {
    @Spy GreetingFormatter formatter = new GreetingFormatter();

    @Test
    void spyChayMethodThatKhiChuaStub() {
        assertEquals(
                "Xin chào lan@example.test",
                formatter.format("lan@example.test"));
    }
}
```

`@Spy` vẫn nằm trong lifecycle MockitoExtension, nhưng nó có rủi ro khác `@Mock`:

- Method thật có thể đọc state, gọi network/file hoặc ném exception.
- `when(spy.method(...)).thenReturn(...)` có thể **thực thi method thật ngay trong Arrange**.
- Để ghi đè một lời gọi trên spy mà không chạy method thật lúc stubbing, ưu tiên `doReturn(value).when(spy).method(...)`.

Ví dụ:

```java
doReturn("Nội dung test")
        .when(formatter).format("lan@example.test");
```

Khi kiểm thử một class thuần như `GreetingFormatter`, **new object thật và assert output** thường tốt hơn spy. Spy hữu ích cho một số tình huống legacy; không phải mặc định cho mọi collaborator.

## 10. @InjectMocks: tiện nhưng không phải dependency injection hoàn chỉnh

MockitoExtension xử lý `@InjectMocks` cùng các annotation khác. Nó cố tạo hoặc lấy đối tượng đích rồi inject những mock/spy phù hợp theo các chiến lược mà Mockito hỗ trợ (constructor, setter, field).

```java
@ExtendWith(MockitoExtension.class)
class RegistrationInjectMocksTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    @InjectMocks RegistrationService service;

    @Test
    void injectMocksChoPhepChayServiceThat() {
        when(accounts.create("lan@example.test", "PRO"))
                .thenReturn("M-42");

        RegistrationReceipt result = service.register(
                new RegistrationRequest("lan@example.test", "PRO"));

        assertEquals("M-42", result.memberId());
    }
}
```

Đây là ví dụ sử dụng `@InjectMocks` trên class có constructor nhận đúng hai dependency. **Nó không biến SUT thành mock**: `RegistrationService` vẫn là đối tượng thật được Mockito cố gắng lắp ghép.

Nhưng `@InjectMocks` **không phải Spring/CDI container**:

- Không thực hiện mọi quy tắc dependency injection của framework.
- Không bảo đảm tất cả dependency đã được lắp nếu kiểu thiếu hoặc mơ hồ.
- Không tự chứng minh invariant của SUT đúng.
- Có thể làm cấu hình test khó hiểu khi constructor nhiều nhánh hoặc dependency có cùng kiểu.

Với service có constructor rõ ràng, viết:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);
}
```

thường dễ chẩn đoán hơn. Bạn nhìn thấy ngay SUT nhận chính xác dependency nào.

## 11. STRICT_STUBS: MockitoExtension kiểm tra stubbing như thế nào?

Trong cách dùng phổ biến, MockitoExtension mặc định chọn chế độ **`Strictness.STRICT_STUBS`**. Chế độ này giúp phát hiện những test khai báo stubbing không cần thiết hoặc dùng stubbing lệch đối số.

Ví dụ một setup dễ gây lỗi:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);

    // Không phải test nào cũng tới bước kiểm tra email.
    when(accounts.existsByEmail("lan@example.test"))
            .thenReturn(false);
}

@Test
void duLieuSaiBiTuChoiSom() {
    assertThrows(IllegalArgumentException.class,
            () -> service.register(
                    new RegistrationRequest("", "PRO")));
}
```

Trong test dữ liệu sai, service ném exception **trước khi gọi repository**. Stubbing ở `@BeforeEach` trở thành **unused stubbing**. Sau khi test kết thúc, cơ chế strict stubbing có thể báo:

```text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
```

### Cách sửa nên ưu tiên

Đừng stub mặc định cho mọi test. `@BeforeEach` chỉ chuẩn bị SUT:

```java
@BeforeEach
void setUp() {
    service = new RegistrationService(accounts, welcomes);
}
```

Sau đó mỗi test khai báo:

```java
@Test
void dangKyThanhCong() {
    when(accounts.create("lan@example.test", "PRO"))
            .thenReturn("M-42");

    RegistrationReceipt result = service.register(
            new RegistrationRequest("lan@example.test", "PRO"));

    assertEquals("M-42", result.memberId());
}
```

Nếu thật sự muốn nhấn mạnh nhánh “email chưa có”, có thể thêm stubbing `existsByEmail(...).thenReturn(false)` trong **chính test thành công**. Không cần stub trong test invalid, vì nó không dùng repository.

### Còn argument mismatch?

Giả sử test đã stub:

```java
when(accounts.create("lan@example.test", "PRO"))
        .thenReturn("M-42");
```

nhưng production gọi `accounts.create("LAN@EXAMPLE.TEST", "PRO")`. Với strict stubbing, Mockito có thể báo **stubbing argument mismatch** (ví dụ `PotentialStubbingProblem`) thay vì âm thầm sử dụng phản hồi mặc định. Đây có thể là bug quan trọng về việc truyền sai đối số.

Trước khi thay matcher thành `anyString()` để test xanh, hãy đối chiếu yêu cầu nghiệp vụ: email có cần giữ nguyên, chuẩn hóa hay phân biệt hoa/thường không? Stubbing và verification phải bảo vệ hợp đồng, không né sai lệch.

## 12. lenient: ngoại lệ có mục đích, không phải công tắc tắt cảnh báo

Mockito hỗ trợ lenient stubbing cho các tình huống thật sự phải chia sẻ một stub nhưng chỉ một số test dùng. Cấu hình một stubbing:

```java
import static org.mockito.Mockito.lenient;

lenient().when(accounts.existsByEmail("lan@example.test"))
        .thenReturn(false);
```

Hoặc có thể điều chỉnh strictness của một lớp test qua annotation:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyFixtureTest {
    // Chỉ áp dụng khi thực sự có lý do giữ fixture lenient.
}
```

**Nên ưu tiên strict stubbing mặc định** vì nó giúp phát hiện setup dư thừa và mismatch. Chỉ dùng `lenient()` cục bộ khi:

1. Đã xác nhận một stubbing chia sẻ có lý do hợp lệ.
2. Việc tách stubbing theo test hoặc viết helper rõ ràng không phù hợp.
3. Bạn chấp nhận rằng stubbing ấy sẽ không nhận đầy đủ cảnh báo strictness.

Đừng bật `LENIENT` cho mọi lớp chỉ để bỏ qua `UnnecessaryStubbingException`. Cách đó che những test có fixture bị phình to hoặc không còn dùng dependency như trước.

## 13. Parameterized test: mỗi bộ dữ liệu là một lượt test

`@ParameterizedTest` của JUnit Jupiter chạy một method với nhiều bộ dữ liệu. Với MockitoExtension, mỗi invocation đi qua các callback vòng đời cần thiết:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class RegistrationValidationTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    @ParameterizedTest
    @ValueSource(strings = {"", "   "})
    void emailRongBiTuChoiTruocKhiGoiPort(String invalidEmail) {
        RegistrationService service =
                new RegistrationService(accounts, welcomes);

        assertThrows(IllegalArgumentException.class,
                () -> service.register(
                        new RegistrationRequest(invalidEmail, "PRO")));

        verifyNoInteractions(accounts, welcomes);
    }
}
```

Mỗi giá trị đầu vào là một lượt thực thi test, extension quản lý mock session tương ứng. Đừng dùng bộ đếm static hoặc state mutable chia sẻ giữa các lượt để lưu lịch sử mock nếu yêu cầu là các test độc lập.

Với parameterized test, dữ liệu từ `@ValueSource` và các tham số do extension resolve phải được Jupiter phân giải hợp lệ. Đừng giả định một tham số `@Mock` tạo ở `@BeforeEach` sẽ trùng instance với tham số ở `@ParameterizedTest`; dùng field khi muốn chia sẻ mock trong cùng lượt.

## 14. @Nested và @TestInstance(PER_CLASS) ảnh hưởng gì?

### 14.1. Nested tests

JUnit Jupiter có `@Nested` để nhóm kịch bản:

```java
@ExtendWith(MockitoExtension.class)
class RegistrationNestedTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    @Nested
    class InvalidRequests {
        @Test
        void tuChoiEmailRong() {
            RegistrationService service =
                    new RegistrationService(accounts, welcomes);

            assertThrows(IllegalArgumentException.class,
                    () -> service.register(
                            new RegistrationRequest("", "PRO")));
            verifyNoInteractions(accounts, welcomes);
        }
    }
}
```

Trong Jupiter, extension đăng ký trên lớp bao ngoài thường được kế thừa trong ngữ cảnh nested tests. Tránh đăng ký trùng hoặc tạo nhiều mock có cùng mục đích trong các mức nested nếu không cần.

### 14.2. PER_CLASS test instance

Mặc định `PER_METHOD` giúp cô lập fixture tốt. Nếu dùng:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PerClassExampleTest {
    @Mock AccountRepository accounts;
}
```

JUnit dùng **một instance test class** cho nhiều test method. MockitoExtension vẫn có lifecycle trước/sau mỗi test, nhưng các **field khác do chính bạn quản lý** có thể giữ state qua các test. Không nên suy ra rằng `@TestInstance(PER_CLASS)` biến mock thành một singleton an toàn để chia sẻ lịch sử tương tác hoặc stubbing giữa các test.

Khi không cần các yêu cầu đặc thù của `PER_CLASS`, giữ mặc định `PER_METHOD` giúp tránh việc test vô tình phụ thuộc thứ tự chạy.

## 15. JUnit Jupiter @AfterEach và quá trình đóng session

JUnit thực thi các method `@AfterEach` của người dùng **trước** `AfterEachCallback` của MockitoExtension. Vì vậy nếu cần cleanup tài nguyên thuộc test (temporary file, server giả lập, executor...), có thể đặt ở `@AfterEach`.

MockitoExtension sẽ hoàn tất session sau đó, bao gồm xử lý strictness theo cấu hình. Do vậy `UnnecessaryStubbingException` có thể xuất hiện như một vấn đề **sau khi test body đã kết thúc**; đừng hiểu rằng test đã xanh chỉ vì tất cả `assertEquals` trong method đều chạy xong.

**Không cần gọi `reset(mock)` trong `@AfterEach`.** Điều đó vừa không cần thiết với lifecycle được quản lý, vừa có nguy cơ xóa thông tin tương tác/stubbing trước khi MockitoExtension kiểm tra, làm giảm khả năng phát hiện lỗi.

Nếu dùng các resource ngoài như `MockedStatic` hoặc `MockedConstruction` trong test riêng, hãy dùng `try-with-resources` để đóng scope theo đúng API; không suy ra rằng mọi resource do test tự tạo sẽ được MockitoExtension tự đóng.

## 16. Không trộn MockitoExtension với khởi tạo thủ công

Cách khởi tạo thủ công trong JUnit Jupiter, **khi không dùng extension**, thường là:

```java
class ManualMockitoTest {
    @Mock AccountRepository accounts;
    @Mock WelcomeGateway welcomes;

    private AutoCloseable mocks;

    @BeforeEach
    void open() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        mocks.close();
    }
}
```

Đoạn trên cần import `org.mockito.MockitoAnnotations`, `org.mockito.Mock`, `org.junit.jupiter.api.BeforeEach` và `AfterEach`. Chỉ minh họa **lifecycle thủ công**, không phải một test nghiệp vụ hoàn chỉnh.

Nếu đã dùng:

```java
@ExtendWith(MockitoExtension.class)
class MyServiceTest {
    @Mock AccountRepository accounts;
}
```

thì **không thêm `MockitoAnnotations.openMocks(this)` vào `@BeforeEach`**. Hai cơ chế cùng xử lý annotation có thể tạo/lắp mock lại ngoài ý muốn hoặc gây nhầm lẫn trong quá trình dọn dẹp và đánh giá strictness.

Đừng gọi `MockitoAnnotations.initMocks(this)` theo các hướng dẫn cũ khi đã chọn MockitoExtension. Một số tài liệu dự án cũ còn dùng API đó, nhưng extension là cách nhất quán với JUnit Jupiter.

## 17. JUnit 4 so với JUnit Jupiter

| JUnit 4 | JUnit Jupiter (JUnit 5) |
| --- | --- |
| `org.junit.Test` | `org.junit.jupiter.api.Test` |
| `@Before` | `@BeforeEach` |
| `@After` | `@AfterEach` |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` |
| `@Rule MockitoRule` (nếu chọn cách rule) | Extension model Jupiter |
| Runner chỉ có một lựa chọn chính theo `@RunWith` | Có thể kết hợp nhiều extension theo cơ chế Jupiter |

Ví dụ Jupiter:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutTest {
    @Test
    void works() {
        // Arrange -> Act -> Assert.
    }
}
```

Nếu đang migration dự án cũ, kiểm tra **import annotation** và **test engine**. Việc còn dependency JUnit Vintage để chạy test JUnit 4 không khiến `MockitoJUnitRunner` trở thành extension Jupiter. Mỗi test phải dùng đúng mô hình tương ứng.

## 18. Các lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Field `@Mock` bằng `null` trong `@BeforeEach` | Quên `@ExtendWith(MockitoExtension.class)` hoặc test không do Jupiter chạy đúng cách | Kiểm tra imports, dependency, test engine và registration |
| `NullPointerException` khi tạo SUT | Thiếu dependency trong constructor hoặc `@InjectMocks` không lắp được | Ưu tiên constructor injection tường minh |
| `UnnecessaryStubbingException` | Stub ở `@BeforeEach` nhưng test không dùng | Dời stub tới đúng test; chỉ lenient khi cần |
| `PotentialStubbingProblem` | Stubbing khớp method nhưng đối số thực tế khác | Xem wanted/actual arguments; kiểm tra bug và hợp đồng |
| Test báo không tìm thấy mock ở tham số | Thiếu `@Mock` trên parameter hoặc extension không đăng ký | Đảm bảo annotation đúng vị trí và MockitoExtension hỗ trợ resolution |
| Cùng kiểu mock nhưng verify không thấy lời gọi | SUT dùng field mock, test verify một parameter mock khác | Dùng **chung một instance** qua field/constructor |
| Spy gọi HTTP thật lúc stubbing | `when(spy.method())` thực thi method thật | Dùng `doReturn` khi phù hợp; tốt nhất mock port ngoài |
| `@InjectMocks` tạo SUT thiếu dependency | Auto-injection không đảm bảo mọi tham số được thỏa mãn | Tạo SUT qua constructor rõ ràng |
| Test xanh một mình, đỏ khi chạy suite | Shared mutable state, static fixture, lifecycle `PER_CLASS` hoặc resource chưa đóng | Cô lập fixture, tránh state toàn cục, đóng scope |
| Assertion xanh nhưng test vẫn fail | Extension phát hiện unused stubbing sau test | Đọc exception ở phần teardown/afterEach |
| JUnit không chạy test | Trộn `org.junit.Test` và Jupiter/test platform config | Dùng `org.junit.jupiter.api.Test` và cấu hình `useJUnitPlatform()` |
| MockitoExtension kết hợp với Spring gây khó hiểu | Có nhiều cơ chế tạo object/mock trong cùng test | Xác định đang test plain unit hay Spring context; tránh trộn scope |

Đọc **nguyên nhân đầu tiên** và stack trace thay vì vội tắt strictness. Một lỗi unused stubbing cho thấy test có setup không cần thiết; một lỗi argument mismatch có thể chỉ ra bug ở tham số gửi sang dependency.

## 19. Những nguyên tắc để test ít dễ vỡ

1. **Giữ SUT thật.** Không mock chính service rồi verify method do test gọi; như vậy không chạy business logic.
2. **Chỉ mock ranh giới ngoài.** Repository, HTTP gateway hoặc message client thích hợp hơn DTO/record hoặc phép toán thuần.
3. **Dùng constructor injection.** Khi mock đã có từ MockitoExtension, inject chúng một cách rõ ràng trong `@BeforeEach`.
4. **Stub theo kịch bản.** Đừng đưa hàng chục `when(...)` vào setup chung; ưu tiên phản hồi tối thiểu để vào đúng nhánh.
5. **Assert kết quả trước khi chỉ verify tương tác.** `verify(accounts).create(...)` không bảo đảm service trả đúng receipt.
6. **Verify vừa đủ.** Kiểm tra số tiền, người nhận, điều kiện cấm side effect; đừng verify mọi getter hoặc thứ tự thao tác độc lập.
7. **Dùng mock parameter có chủ đích.** Nếu mock cần dùng qua nhiều lifecycle method trong cùng test, dùng field.
8. **Để extension quản lý vòng đời.** Tránh reset/openMocks/closeMocks song song một cách không cần thiết.
9. **Giữ strictness có giá trị cảnh báo.** Sửa setup dư hoặc matcher sai thay vì dùng lenient hàng loạt.
10. **Không lẫn unit test với integration test.** MockitoExtension không mở database, không kiểm tra delivery của email và không bảo đảm Spring context chạy.

Các nguyên tắc này giúp tận dụng được JUnit Jupiter và Mockito mà không tạo bộ test dễ vỡ khi thay đổi triển khai.

## 20. Bài tập thực hành

Cho các interface và service:

```java
interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface OrderGateway {
    String createOrder(String sku, int quantity);
}

interface OrderEvents {
    void created(String orderId);
}

record CreateOrderRequest(String sku, int quantity) {}
```

Hãy thiết kế `CreateOrderService` bằng constructor injection với ba dependency trên. Quy tắc: từ chối input thiếu SKU/số lượng không dương; hết hàng thì không tạo đơn và không phát sự kiện; đủ hàng thì tạo đơn và phát sự kiện chứa mã đơn trả về.

### Yêu cầu thực hành

1. Thêm `@ExtendWith(MockitoExtension.class)` vào lớp test và dùng ba field `@Mock`.
2. Trong `@BeforeEach`, tạo `CreateOrderService` thật; **không stub** bất kỳ dependency nào ở đây.
3. Test thành công: stub `hasStock("BOOK-1", 2)` trả `true` và `createOrder("BOOK-1", 2)` trả `"O-88"`; assert kết quả, verify sự kiện `created("O-88")`.
4. Test hết hàng: stub `hasStock(...)` trả `false`; assert kết quả phù hợp và `verifyNoInteractions(orderGateway, events)`.
5. Test đầu vào không hợp lệ: `assertThrows` và `verifyNoInteractions(...)` cho cả ba dependency; không khai báo stub.
6. Thêm một `@Captor ArgumentCaptor<String>` cho mã đơn truyền tới `events.created(...)`; so sánh với verify literal.
7. Viết một test riêng tạo mock bằng **tham số `@Mock`** rồi tự khởi tạo SUT trong method; giải thích vì sao không trộn nó với field mock khác của service.
8. Cố ý thêm một `when(...)` chưa dùng vào `@BeforeEach`, quan sát `UnnecessaryStubbingException` rồi sửa bằng cách dời stub đến test cần nó.
9. Chuyển test invalid input thành `@ParameterizedTest` với `@ValueSource(strings = {"", " "})` và kiểm tra mock không giữ tương tác qua các lượt.

### Câu hỏi tự kiểm tra

- MockitoExtension khởi tạo field `@Mock` **trước hay sau** `@BeforeEach` của test?
- Vì sao `@BeforeAll` không phải nơi hợp lý để tạo SUT dựa vào field `@Mock`?
- `@Mock` trên tham số test có chắc chắn là cùng instance với field `@Mock` cùng kiểu không?
- Vì sao một stubbing đúng cú pháp vẫn có thể làm test fail ở bước teardown?
- Lúc nào `@InjectMocks` phù hợp, và khi nào `new Service(dependency...)` dễ hiểu hơn?
- Tại sao MockitoExtension không thay thế integration test với database hoặc mail service thật?

## 21. Tổng kết

`MockitoExtension` tích hợp Mockito vào **vòng đời JUnit Jupiter**: khởi tạo các field Mockito trước `@BeforeEach`, hỗ trợ mock ở tham số khi cần, và quản lý session/strictness sau khi test và `@AfterEach` kết thúc. `@ExtendWith(MockitoExtension.class)` là cách thường dùng để đăng ký extension, thay vì khai báo runner JUnit 4 hoặc khởi tạo Mockito thủ công.

Hãy dùng `@Mock` cho dependency, `@Captor` để xem đối số phức tạp, `@Spy` thật thận trọng và `@InjectMocks` chỉ khi cách inject tự động giúp test rõ hơn. Với các service thông thường, **constructor injection tường minh trong `@BeforeEach` và stubbing theo từng `@Test`** là nền tảng vững chắc.

Cuối cùng, test tốt không chỉ có mock được tạo đúng vòng đời: nó phải **thực sự chạy logic nghiệp vụ, assert đầu ra và verify những tương tác cần thiết** mà không khóa các chi tiết không quan trọng. Chính sự phân chia trách nhiệm giữa JUnit Jupiter, MockitoExtension và SUT thật giúp test dễ bảo trì khi refactor.
