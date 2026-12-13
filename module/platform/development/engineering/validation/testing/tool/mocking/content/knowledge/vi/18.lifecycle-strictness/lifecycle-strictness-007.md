# MockitoSession khi cần tự quản lý vòng đời

## 1. Vì sao Mockito cần một vòng đời rõ ràng?

Trong unit test Java, ta thường tạo mock của repository, HTTP client hoặc email gateway để **cô lập phụ thuộc** của đối tượng đang được kiểm thử (*system under test* — SUT). Các mock đó cần được chuẩn bị trước khi chạy test; sau test, Mockito cũng có thể kiểm tra việc sử dụng stub và dọn dẹp trạng thái nội bộ của phiên mocking.

Ở dự án dùng JUnit Jupiter, cách thông thường là gắn `@ExtendWith(MockitoExtension.class)`. Extension lo khởi tạo các trường `@Mock`, `@Captor`, `@Spy` và quản lý strict stubbing theo từng test. Nhưng có những trường hợp ta **không thể hoặc không muốn dùng extension**:

- Một framework kiểm thử tùy biến không tích hợp sẵn với Mockito.
- Một test harness tự điều khiển giai đoạn chuẩn bị, thực thi và kết thúc.
- Test được gọi từ bộ chạy đặc biệt, không dùng callback của JUnit.
- Một lớp hỗ trợ kiểm thử cần quyết định khi nào bắt đầu/kết thúc phiên và mức `Strictness` áp dụng.

Khi ấy, `MockitoSession` là công cụ để **tự quản lý vòng đời Mockito và kiểm tra việc dùng stub** mà không phải tự ghép từng annotation hoặc bỏ qua kiểm tra độ nghiêm ngặt.

Mục tiêu của bài trong chương **Vòng đời và độ nghiêm ngặt**:

1. Biết tạo và kết thúc một `MockitoSession` đúng cách.
2. Hiểu vai trò của `initMocks(...)`, `startMocking()` và `finishMocking()`.
3. Phân biệt `STRICT_STUBS`, `WARN` và `LENIENT`; biết vì sao test có thể thất bại lúc teardown.
4. Dùng JUnit Jupiter hoặc test harness thủ công để quản lý phiên **theo từng test**, tránh rò rỉ.
5. Chỉ dùng session khi có lý do; không biến việc quản lý mock thành kiểm chứng tương tác quá mức.

Ví dụ dùng Java 17, JUnit Jupiter và Mockito 5.x. Với các phiên bản Mockito khác, cần kiểm tra API và strictness được cấu hình trong dự án.

## 2. `MockitoSession` làm gì — và không làm gì?

Một session gom ba việc:

| Giai đoạn | Công cụ | Ý nghĩa |
| --- | --- | --- |
| **Bắt đầu** | `Mockito.mockitoSession().initMocks(this).strictness(...).startMocking()` | Khởi tạo annotation Mockito và mở phiên theo cấu hình |
| **Thực thi** | SUT chạy; test dùng `when(...)`, `assertEquals(...)`, `verify(...)` | Kiểm thử hành vi; Mockito ghi nhận invocation và stubbing |
| **Kết thúc** | `session.finishMocking()` | Kết thúc phiên, dọn dẹp, chạy các kiểm tra strictness liên quan |

`MockitoSession` **không**:

- Tự gọi phương thức SUT.
- Tự suy ra expected result của một quy tắc nghiệp vụ.
- Thay thế `assertEquals`, `assertThrows` hay `verify(...)` khi những assertion đó cần thiết.
- Tự động đóng scope riêng của `MockedStatic` hoặc `MockedConstruction`.
- Biến test không có assertion thành test có ý nghĩa nghiệp vụ.

Nó quản lý **vòng đời và quy tắc sử dụng mock**, chứ không phải một trình chạy test hoàn chỉnh.

### 2.1. Cú pháp tối thiểu

```java
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

MockitoSession session = Mockito.mockitoSession()
        .initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();

try {
    // Chuẩn bị stub, chạy SUT và assert.
} finally {
    session.finishMocking();
}
```

Ở đây `this` là instance test chứa các trường có annotation Mockito. Nếu không có annotation cần khởi tạo, vẫn có thể dùng session để quản lý strictness của các mock được tạo trong phạm vi, nhưng chỉ nên làm vậy khi phiên thực sự mang lại giá trị.

**Chú ý:** `MockitoSession` không phải tài nguyên dùng trực tiếp với `try (session)` như một `AutoCloseable` thông thường. Cách quản lý được API này cung cấp là gọi `finishMocking()`. Dùng `finally` hoặc callback teardown chắc chắn được thực thi.

### 2.2. Sơ đồ vòng đời

```mermaid
flowchart TD
    A["Tạo test instance"] --> B["startMocking: mở session, init @Mock"]
    B --> C["Arrange: stub theo từng kịch bản"]
    C --> D["Act: chạy SUT thật"]
    D --> E["Assert: kiểm tra output và side effect"]
    E --> F["finishMocking: kiểm tra strict stubs và đóng phiên"]
    F --> G["Test tiếp theo: session và mock mới"]
```

Nếu một test bị lỗi khi Act hoặc Assert, việc đóng phiên vẫn phải diễn ra. Nếu phiên không được kết thúc, các lượt test sau trên cùng luồng có thể bị ảnh hưởng và việc phát hiện stub dư sẽ không đáng tin.

## 3. Khi nào dùng extension, session hay khởi tạo annotations đơn thuần?

| Lựa chọn | Ai điều khiển vòng đời? | Khi nào ưu tiên? |
| --- | --- | --- |
| `@ExtendWith(MockitoExtension.class)` | JUnit Jupiter + Mockito | **Mặc định** cho unit test JUnit 5 thông thường |
| `MockitoSession` | Test hoặc framework tự gọi start/finish | Khi cần tự tích hợp Mockito vào vòng đời kiểm thử |
| `MockitoAnnotations.openMocks(this)` | Test tự mở rồi đóng `AutoCloseable` | Khi chủ yếu cần khởi tạo annotation và tự chịu trách nhiệm quản lý các phần còn lại |
| `Mockito.mock(SomePort.class)` | Code test tạo mock thủ công | Khi chỉ có một vài mock và không cần annotation hay session riêng |

`openMocks(this)` chủ yếu xử lý khởi tạo annotation và trả về tài nguyên cần đóng; nó **không phải bản thay thế tương đương** cho việc quản lý strict stubbing của `MockitoSession`.

Không nên trộn `MockitoExtension`, `openMocks(this)` và `MockitoSession.initMocks(this)` trên cùng một bộ trường `@Mock`: các cơ chế có thể khởi tạo lại hoặc quản lý vòng đời chồng chéo, làm test khó hiểu. Hãy chọn **một cơ chế sở hữu vòng đời** cho mỗi test.

## 4. Ví dụ nghiệp vụ: gửi thư chào mừng

Giả sử một dịch vụ đăng ký cần đáp ứng các yêu cầu giả định:

- Mã người dùng `userId` phải khác `null` và không được trống.
- Dịch vụ tra email qua `UserDirectory`, là phụ thuộc cần stub trong unit test.
- Nếu tìm thấy người dùng, gửi đúng một thư có template `welcome-v1` và trả `true`.
- Nếu không tìm thấy, trả `false` và **không gửi thư**.
- Nếu mã không hợp lệ, ném `IllegalArgumentException` trước khi gọi các phụ thuộc.

Trong ví dụ, `WelcomeService` là SUT chạy code thật. `UserDirectory` và `WelcomeSender` là collaborator; dùng Mockito để kiểm soát dữ liệu tra cứu và quan sát việc gửi thư.

### 4.1. Các interface phụ thuộc

Đặt mỗi khai báo `public` trong một file Java cùng tên thuộc `src/main/java/com/example/welcome/`:

```java
// UserDirectory.java
package com.example.welcome;

import java.util.Optional;

public interface UserDirectory {
    Optional<String> findEmail(String userId);
}
```

```java
// WelcomeSender.java
package com.example.welcome;

public interface WelcomeSender {
    void send(String email, String templateCode);
}
```

### 4.2. Lớp nghiệp vụ

```java
// WelcomeService.java
package com.example.welcome;

import java.util.Objects;
import java.util.Optional;

public final class WelcomeService {
    private final UserDirectory directory;
    private final WelcomeSender sender;

    public WelcomeService(UserDirectory directory, WelcomeSender sender) {
        this.directory = Objects.requireNonNull(directory, "directory");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    public boolean sendWelcome(String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }

        Optional<String> email = directory.findEmail(userId);
        if (email.isEmpty()) {
            return false;
        }

        sender.send(email.get(), "welcome-v1");
        return true;
    }
}
```

Đây là lớp nhỏ có dependency injection. Việc dùng `MockitoSession` trong các test bên dưới là để **học cách tự quản lý Mockito**, không có nghĩa production code phải sử dụng hay biết về session.

## 5. Test JUnit Jupiter tự mở và tự đóng `MockitoSession`

Đặt tệp `src/test/java/com/example/welcome/WelcomeServiceSessionTest.java`:

```java
package com.example.welcome;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class WelcomeServiceSessionTest {
    @Mock UserDirectory directory;
    @Mock WelcomeSender sender;

    private MockitoSession session;
    private WelcomeService service;

    @BeforeEach
    void setUp() {
        // Mỗi test bắt đầu bằng một phiên mới.
        session = Mockito.mockitoSession()
                .initMocks(this)
                .strictness(Strictness.STRICT_STUBS)
                .startMocking();

        // Các trường @Mock đã được Mockito khởi tạo ở đây.
        service = new WelcomeService(directory, sender);
    }

    @AfterEach
    void tearDown() {
        if (session != null) {
            session.finishMocking();
            session = null;
        }
    }

    @Test
    void sendsWelcomeEmailWhenUserExists() {
        // Arrange: chỉ stub cho kịch bản này.
        when(directory.findEmail("U-42"))
                .thenReturn(Optional.of("lan@example.test"));

        // Act: chạy SUT thật.
        boolean result = service.sendWelcome("U-42");

        // Assert: kết quả và side effect quan trọng.
        assertTrue(result);
        verify(sender).send("lan@example.test", "welcome-v1");
    }

    @Test
    void doesNotSendWhenUserIsUnknown() {
        when(directory.findEmail("U-99"))
                .thenReturn(Optional.empty());

        assertFalse(service.sendWelcome("U-99"));
        verifyNoInteractions(sender);
    }

    @Test
    void rejectsBlankUserIdWithoutCallingDependencies() {
        // Không stub gì: nhánh validation không cần dữ liệu gián tiếp.
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(directory, sender);
    }
}
```

Test class này **không gắn `@ExtendWith(MockitoExtension.class)`**. Mockito được khởi tạo qua `MockitoSession` ở `@BeforeEach` và được kết thúc ở `@AfterEach`.

Đối với vòng đời mặc định của JUnit Jupiter, mỗi test method có một instance test class mới. Dù vậy, quy tắc quan trọng vẫn là **mỗi lần chạy test phải có phiên tương ứng và được đóng**, không giữ session trong static field hoặc dùng lại giữa các test.

### 5.1. Điều gì diễn ra ở các giai đoạn?

| Thời điểm | Điều thực tế xảy ra |
| --- | --- |
| `@BeforeEach` | `startMocking()` khởi tạo `directory`, `sender` và bật strictness cho phiên |
| `when(...)` trong test | Khai báo phản hồi giả lập của repository; chưa chạy SUT |
| `service.sendWelcome(...)` | SUT chạy logic thật và gọi collaborator khi phù hợp |
| `assertTrue/False`, `verify(...)` | Kiểm tra nghiệp vụ đã xảy ra |
| `@AfterEach` | `finishMocking()` kiểm tra stubbing misuse theo strictness rồi kết thúc phiên |

Không cần `verify(directory).findEmail("U-42")` chỉ vì đã có `when(...)` tương ứng. Trong kịch bản thành công, điều đáng kiểm tra là **thư được gửi đúng người và đúng template**; việc đọc repository bao nhiêu lần chỉ nên được verify nếu hợp đồng yêu cầu.

## 6. Strictness được kiểm tra vào lúc nào?

`STRICT_STUBS` giúp phát hiện những test “đúng màu xanh” nhưng cấu hình Mockito có vấn đề. Hai nhóm tình huống đặc trưng:

- **Unused stubbing:** Khai báo một stub nhưng không có invocation nào sử dụng. Ví dụ test validation không đi tới repository, nhưng setup vẫn có `when(directory.findEmail("U-42")).thenReturn(...)`.
- **Stubbing argument mismatch:** Stub một bộ đối số nhưng SUT gọi cùng phương thức với đối số khác. Trong các tình huống phù hợp, strict stubbing có thể phát hiện sớm bằng `PotentialStubbingProblem`.

Với session, một số lỗi dùng mock có thể xuất hiện **ngay khi SUT chạy**, còn kiểm tra stub không sử dụng thường diễn ra lúc gọi `finishMocking()`. Vì vậy test có thể thực thi hết dòng assertion trong test method nhưng vẫn **thất bại ở teardown**.

### 6.1. Ví dụ stub thừa

Đoạn minh họa sau được thiết kế để **thất bại khi strict stubbing kiểm tra**:

```java
@Test
void exampleWithUnusedStub() {
    when(directory.findEmail("U-42"))
            .thenReturn(Optional.of("lan@example.test"));

    // userId trống, SUT từ chối trước khi gọi directory.
    assertThrows(IllegalArgumentException.class,
            () -> service.sendWelcome(" "));
}
```

Phần `assertThrows` có thể pass, nhưng `finishMocking()` ở `@AfterEach` nhận ra stub `findEmail("U-42")` chưa được dùng và có thể báo `UnnecessaryStubbingException`. Cách sửa là **bỏ stub thừa** chứ không nới lỏng toàn bộ session.

### 6.2. Vì sao không nên đặt mọi stub trong `@BeforeEach`?

```java
@BeforeEach
void setUp() {
    // ... startMocking(), tạo service ...
    when(directory.findEmail("U-42"))
            .thenReturn(Optional.of("lan@example.test"));
}
```

Ở test `rejectsBlankUserIdWithoutCallingDependencies()`, SUT không hỏi repository. Nếu stub chung được khai báo trong `@BeforeEach` nhưng không được dùng, chế độ `STRICT_STUBS` có thể báo stub dư.

**Thực hành tốt:** Khởi tạo mock và SUT trong setup, còn **stub riêng trong từng test** theo dữ liệu mà kịch bản đó thực sự cần. Cách này giúp độc giả thấy rõ Given–When–Then và tránh setup bí mật.

## 7. So sánh ba chế độ `Strictness`

| Chế độ | Ý nghĩa | Hệ quả thường thấy |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Phát hiện stub không dùng và mismatch; giảm sự trùng lặp trong verification | Test có thể fail sớm hoặc tại teardown khi cấu hình stub có vấn đề |
| `Strictness.WARN` | Báo cảnh báo/hint cho vấn đề stubbing mà không dùng cùng mức thất bại nghiêm ngặt | Test có thể xanh nhưng xuất hiện cảnh báo cần đọc |
| `Strictness.LENIENT` | Không áp dụng các kiểm tra strict stubbing nói trên | Ít cảnh báo hơn, nhưng dễ bỏ qua stub thừa hoặc mismatch |

Với unit test mới, **ưu tiên `STRICT_STUBS`**. `WARN` có thể giúp quá trình nâng cấp một bộ test cũ; `LENIENT` chỉ nên dùng khi có lý do cụ thể và được giới hạn phạm vi.

### 7.1. Đặt strictness khi bắt đầu session

```java
MockitoSession session = Mockito.mockitoSession()
        .initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();
```

Chế độ được chỉ định rõ tránh phụ thuộc vào mặc định của phiên bản/cơ chế khởi tạo. Nếu cần chọn lại strictness theo giai đoạn trong một test harness, `MockitoSession` cũng có API `setStrictness(...)`, nhưng đó là trường hợp đặc biệt; không đổi strictness giữa chừng chỉ để “cứu” một assertion thất bại.

### 7.2. `lenient()` có phải cách sửa mọi lỗi không?

Không. Ví dụ:

```java
lenient().when(directory.findEmail("U-42"))
        .thenReturn(Optional.of("lan@example.test"));
```

Đây là cú pháp đánh dấu **một stubbing cụ thể** là lenient, cần import `org.mockito.Mockito.lenient`. Nó đôi khi phù hợp khi một setup được chia sẻ có chủ đích giữa nhiều nhánh nhưng không phải test nào cũng dùng.

Tuy nhiên, trước khi dùng `lenient()`, hãy tự hỏi:

1. Stub có cần tồn tại ở test này không?
2. Có thể chuyển stub từ `@BeforeEach` vào test thực sự sử dụng nó không?
3. Matcher có đang quá rộng/khác dữ liệu SUT truyền không?
4. Test có phụ thuộc vào chi tiết implementation không cần thiết không?

Sửa dữ liệu sai hoặc xóa stub dư thường tốt hơn thay đổi toàn bộ session sang `LENIENT`.

## 8. Tự quản lý session trong một test method không dùng callback

Nếu test harness không có `@BeforeEach`/`@AfterEach`, có thể chủ động mở và đóng phiên trong cùng một phương thức. Ví dụ sau là **một test class độc lập khác**, không gắn `MockitoExtension` và không dùng setup ở mục 5:

```java
package com.example.welcome;

import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ManuallyScopedSessionTest {
    @Mock UserDirectory directory;
    @Mock WelcomeSender sender;

    @Test
    void startsAndFinishesSessionInOneMethod() {
        MockitoSession session = Mockito.mockitoSession()
                .initMocks(this)
                .strictness(Strictness.STRICT_STUBS)
                .startMocking();

        try {
            WelcomeService service = new WelcomeService(directory, sender);
            when(directory.findEmail("U-42"))
                    .thenReturn(Optional.of("lan@example.test"));

            assertTrue(service.sendWelcome("U-42"));
            verify(sender).send("lan@example.test", "welcome-v1");
        } finally {
            // Dù assert hoặc code SUT ném ngoại lệ, phải kết thúc session.
            session.finishMocking();
        }
    }
}
```

Đoạn này phù hợp để hiểu nguyên tắc **một phiên có một điểm mở và một điểm đóng**. Với test JUnit Jupiter thông thường, phiên bản dùng `MockitoExtension` thường ngắn hơn nhiều và được ưu tiên.

### 8.1. Trường hợp test đã có lỗi: `finishMocking(Throwable)`

MockitoSession cung cấp overload `finishMocking(Throwable failure)`. Khi biết test đã thất bại, truyền lỗi đó vào giúp phiên dọn dẹp mà tránh tạo thêm một báo cáo strict stubbing cạnh tranh với lỗi chính. Phạm vi dùng thường là **framework/harness tự quản lý vòng đời**, nơi runner đã biết lỗi test.

Mẫu minh họa dành cho phương thức test hoặc runner có thể ném `Throwable`:

```java
MockitoSession session = Mockito.mockitoSession()
        .initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();
Throwable testFailure = null;

try {
    runScenario(); // Runner tự chạy SUT và assertion.
} catch (Throwable failure) {
    testFailure = failure;
    throw failure;
} finally {
    session.finishMocking(testFailure);
}
```

Đây là **pseudocode cho tích hợp runner**, không phải đoạn code độc lập: `runScenario()` là hàm do framework/test harness cung cấp và phương thức chứa đoạn mã phải khai báo/cho phép `throws Throwable`. Nếu không có nhu cầu kiểm soát báo cáo lỗi ở mức runner, `finishMocking()` trong teardown đơn giản hơn.

**Không bỏ qua `finishMocking(...)` khi có lỗi.** Không đóng phiên chỉ vì test đã fail sẽ làm bẩn vòng đời mocking và có thể che lỗi ở những test sau.

## 9. Không nhầm strict stubbing với kiểm chứng tương tác

Ở chế độ `STRICT_STUBS`, Mockito coi những invocation đã dùng stub phù hợp là được xác minh cho mục đích `verifyNoMoreInteractions(...)`. Cơ chế này giúp giảm nhu cầu viết `verify(...)` cho từng lời gọi chỉ để “xóa” tương tác trong danh sách chưa được kiểm chứng.

Nhưng cần phân biệt:

- **Stub được sử dụng:** Cho biết lời gọi khớp cấu hình stubbing đã được thực thi.
- **Kết quả nghiệp vụ đúng:** Phải được chứng minh bằng assertion trên giá trị trả về, ngoại lệ hoặc side effect.
- **Tương tác cần bảo đảm:** Khi hợp đồng yêu cầu gửi thư đúng người hay không gửi khi lỗi, dùng `verify(...)` hoặc `verifyNoInteractions(...)` thích hợp.

Ví dụ:

```java
when(directory.findEmail("U-42"))
        .thenReturn(Optional.of("lan@example.test"));

boolean result = service.sendWelcome("U-42");
assertTrue(result);
verify(sender).send("lan@example.test", "welcome-v1");
```

Không cần thêm `verify(directory).findEmail("U-42")` nếu số lần tra directory không phải một yêu cầu. Ngược lại, **strict stubs không tự kiểm tra `sender.send(...)` đúng người nhận** — assertion về side effect này vẫn có giá trị.

## 10. Quản lý đúng đối tượng, thread và tài nguyên khác

### 10.1. Không chia sẻ session giữa các test

Tránh:

```java
static MockitoSession sharedSession; // Không nên dùng.
```

Một session kéo dài qua nhiều test làm khó xác định stub nào thừa hoặc do test nào tạo, đồng thời tạo nguy cơ đụng độ khi runner chạy song song. Session nên thuộc phạm vi một test hoặc một lượt kiểm thử độc lập do harness điều phối.

Tránh mở session mới trên cùng luồng trong khi session cũ chưa kết thúc. Việc một phiên chưa đóng có thể dẫn tới lỗi lifecycle khi phiên kế tiếp bắt đầu.

### 10.2. Chú ý mock được tạo trước phiên

Nếu code tạo mock từ trước khi `startMocking()` hoặc tái sử dụng mock giữa các test, test harness khó bảo đảm mỗi invocation và stubbing được quản lý bởi đúng phiên. Mẫu an toàn là **khởi tạo mock/annotation sau khi bắt đầu phiên**, rồi tạo SUT bằng chính các mock đó.

Trong ví dụ JUnit:

```java
session = Mockito.mockitoSession().initMocks(this)
        .strictness(Strictness.STRICT_STUBS)
        .startMocking();
service = new WelcomeService(directory, sender);
```

### 10.3. Session không thay cho scope của static và constructor mocking

`MockedStatic<T>` và `MockedConstruction<T>` có phạm vi riêng và cần đóng đúng cách, thường bằng `try-with-resources`:

```java
try (MockedStatic<SomeUtility> utilities =
        Mockito.mockStatic(SomeUtility.class)) {
    // Stub và dùng static method trong scope.
}
```

Đây chỉ là **đoạn minh họa**, giả sử có class `SomeUtility`; cần import `org.mockito.MockedStatic` nếu sử dụng. Kết thúc `MockitoSession` không phải lý do để bỏ việc đóng scope này. Chỉ dùng static/constructor mocking khi thực sự cần, vì chúng làm test phụ thuộc vào chi tiết triển khai.

### 10.4. Đồng thời và vòng đời khác nhau

Đừng dùng một instance mock/session dùng chung để nhiều test song song tùy tiện thay đổi stubbing. Với các tác vụ chạy thread nền, phải có chiến lược đồng bộ hóa và teardown riêng; một phiên được mở và đóng ở thread chính không tự chứng minh tất cả công việc nền đã hoàn tất.

Khi một framework có cơ chế quản lý vòng đời riêng, hãy giữ ranh giới sở hữu rõ ràng: **ai mở session thì chịu trách nhiệm đóng session**, kể cả lúc thất bại.

## 11. Cách đọc lỗi và xử lý theo nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hành động phù hợp |
| --- | --- | --- |
| `@Mock` vẫn là `null` | Chưa `startMocking()` hoặc chưa `initMocks(this)` đúng test instance | Mở session trước khi tạo SUT |
| Test pass phần Act nhưng fail ở `@AfterEach` | `finishMocking()` phát hiện stub không dùng | Đưa stub về đúng test hoặc xóa stub thừa |
| `PotentialStubbingProblem` | Có thể stub đối số A nhưng SUT gọi B | Kiểm tra argument matcher, ID và luồng nghiệp vụ |
| `UnnecessaryStubbingException` | Khai báo phản hồi không được dùng | Xóa stub, không chuyển toàn suite sang lenient |
| Mock bị khởi tạo lại bất ngờ | Trộn extension, `openMocks` và session | Chọn một chủ sở hữu vòng đời |
| Lượt test kế tiếp lỗi lifecycle | Session trước chưa được kết thúc | Dùng `finally` hoặc callback teardown |
| Test bị lỗi khi chạy song song | Session/mock chia sẻ trạng thái giữa các test | Tạo mock mới theo test, không dùng static session |
| Test xanh dù gửi sai email | Chỉ stub repository mà không assert side effect | `verify(sender)` với đúng email/template |
| Có nhiều lỗi gây nhiễu sau khi test fail | Runner đóng session mà không biết lỗi gốc | Cân nhắc `finishMocking(testFailure)` ở tầng runner |
| Lạm dụng `LENIENT` | Che mất stub dư hoặc mismatch | Ưu tiên `STRICT_STUBS` và sửa setup |

## 12. Quy trình chọn và quản lý session

1. **Chọn công cụ thấp nhất đủ dùng:** Test JUnit Jupiter thường dùng `MockitoExtension`; test harness đặc biệt mới cần `MockitoSession`.
2. **Xác định ai sở hữu vòng đời:** Một test/lượt runner có đúng một nơi gọi `startMocking()` và một nơi gọi `finishMocking()`.
3. **Khởi tạo mock:** Dùng `initMocks(testInstance)` cho `@Mock`, `@Captor`, `@Spy` khi áp dụng.
4. **Đặt strictness rõ ràng:** Bắt đầu với `STRICT_STUBS` để phát hiện setup sai.
5. **Chỉ stub dữ liệu kịch bản đang cần:** Không tạo stub dùng chung một cách máy móc.
6. **Chạy SUT và assert theo hợp đồng:** Kiểm tra output, exception hoặc tương tác quan trọng; đừng chỉ kiểm tra Mockito không ném lỗi.
7. **Đóng phiên kể cả khi thất bại:** Dùng teardown/finally; harness có lỗi gốc có thể dùng overload `finishMocking(Throwable)`.
8. **Đọc thông báo strictness:** Sửa stub không dùng và đối số không khớp trước khi nghĩ tới `lenient()`.

## 13. Bài tập thực hành

**Bài A — Chu kỳ session.** Viết một test JUnit Jupiter có `@Mock UserDirectory` và `@Mock WelcomeSender` nhưng **không dùng `MockitoExtension`**. Khởi tạo mock bằng `MockitoSession` trong `@BeforeEach`, kết thúc trong `@AfterEach`, và kiểm tra email đúng người.

**Bài B — Stub không dùng.** Đưa `when(directory.findEmail("U-42")).thenReturn(...)` vào setup chung rồi chạy test `sendWelcome(" ")`. Dự đoán tại sao `assertThrows` pass nhưng test vẫn có thể fail khi `finishMocking()` chạy. Chuyển stub vào test cần nó và kiểm tra lại.

**Bài C — Phát hiện sai mã người dùng.** Stub `findEmail("U-42")` nhưng thay Act thành `sendWelcome("U-43")`. Giải thích vì sao mock không trả dữ liệu mong muốn và strict stubbing có thể báo mismatch; sửa bằng đầu vào/stub đúng hợp đồng thay vì `anyString()` vô điều kiện.

**Bài D — Tự quản lý trong một method.** Viết test có `try/finally` gọi `finishMocking()`. Cố ý làm một assertion thất bại và xác nhận phương thức đóng phiên vẫn được thực thi.

**Bài E — Chọn công cụ.** Cho ba tình huống: test JUnit Jupiter thông thường; test framework tự viết; unit test chỉ có một interface được mock thủ công. Giải thích nên dùng `MockitoExtension`, `MockitoSession` hay `mock(...)`, và vì sao.

**Bài F — Không verify quá mức.** Trong kịch bản gửi thư thành công, giữ assertion `assertTrue(result)` và `verify(sender).send("lan@example.test", "welcome-v1")`. Giải thích vì sao không cần `verify(directory, times(1))` nếu số lần tra cứu không phải hợp đồng.

### Checklist trước khi hoàn thành

- [ ] Tôi biết tạo session bằng `Mockito.mockitoSession()` và gọi `startMocking()`.
- [ ] Tôi khởi tạo `@Mock` bằng `initMocks(this)` trước khi tạo SUT.
- [ ] Tôi kết thúc phiên bằng `finishMocking()` kể cả khi test fail.
- [ ] Tôi không trộn `MockitoExtension`, `openMocks` và `MockitoSession` cho cùng mock.
- [ ] Tôi hiểu `STRICT_STUBS` có thể phát hiện vấn đề vào lúc teardown.
- [ ] Tôi chỉ stub những lời gọi phục vụ từng kịch bản.
- [ ] Tôi không dùng `LENIENT` để che setup sai.
- [ ] Tôi không dùng lại một session giữa các test hoặc luồng tùy tiện.
- [ ] Tôi vẫn assert hành vi nghiệp vụ thay vì chỉ dựa vào strictness.

**Ghi nhớ:** `MockitoSession` hữu ích khi cần **chủ động quản lý vòng đời mock và mức nghiêm ngặt** ngoài cơ chế extension thông thường. Mở session trước khi dùng annotation/mock, chạy SUT thật và kiểm tra hợp đồng, rồi **luôn gọi `finishMocking()`** để kết thúc phiên và phát hiện cấu hình stubbing có vấn đề. Với JUnit Jupiter thông thường, `MockitoExtension` vẫn đơn giản hơn; chỉ thêm session thủ công khi yêu cầu tích hợp thực sự đòi hỏi.
