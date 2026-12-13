# Lỗi static mock đã được đăng ký hoặc chưa đóng tài nguyên

## Mục tiêu học tập

Khi test Java dùng Mockito để chặn phương thức `static`, cú pháp `Mockito.mockStatic(SomeClass.class)` tạo một **phạm vi mocking cần được đóng**. Một lỗi khá phổ biến xuất hiện khi test mở static mock cho cùng class lần nữa trên **cùng thread** trong khi scope cũ vẫn còn hiệu lực. Mockito có thể báo rằng *static mocking is already registered in the current thread*.

Vấn đề không nhất thiết nằm ở logic nghiệp vụ. Thường đây là **lỗi quản lý vòng đời test double**: mở scope quá lâu, quên `close()`, vô tình đăng ký chồng hoặc chia sẻ fixture qua các test. Ngược lại, một static mock mở ở thread JUnit cũng **không tự có hiệu lực** đối với lời gọi chạy trong worker thread.

Trong chương **Chẩn đoán lỗi** của module thực hành test double và Mockito, bạn sẽ:

- Hiểu `MockedStatic<T>` là gì và vì sao nó khác `@Mock`/`Mockito.mock(...)` thông thường.
- Nhận diện và tái hiện an toàn lỗi **static mock đã được đăng ký** mà không để rò scope sang test tiếp theo.
- Sử dụng `try-with-resources` để đảm bảo `close()` kể cả khi assertion hoặc code SUT ném exception.
- Phân biệt `reset()`, `clearInvocations()`, `isClosed()` và `close()` của một static mock.
- Quản lý static scope đúng trong JUnit 5 với `@BeforeEach`/`@AfterEach` khi không thể dùng scope cục bộ.
- Phân biệt lỗi scope chưa đóng với lỗi **không hỗ trợ MockMaker**, **chưa stub static call**, **MockitoExtension** hoặc **thực thi trên thread khác**.
- Dùng Mockito `MockedStatic.when(...)` và `verify(...)` đúng cách mà vẫn giữ **SUT thật**.
- Chọn thiết kế thay thế như `Clock`, interface và constructor injection để test ngắn, xác định và bớt mong manh khi refactor.

Các ví dụ dựa trên **Java 17+, JUnit Jupiter 5, Mockito có hỗ trợ scoped static mocking trên JVM** (thường là Mockito 5 với inline MockMaker phù hợp). Phiên bản, môi trường instrumentation và thông điệp lỗi cụ thể có thể khác giữa các dự án.

## 1. Nhận diện thông báo lỗi

Một thông báo điển hình có dạng:

```text
org.mockito.exceptions.base.MockitoException:
For com.example.LegacyTime, static mocking is already registered
in the current thread

To create a new mock, the existing static mock registration
must be deregistered
```

Đây là **ví dụ diễn giải thông báo**, không phải chuỗi bắt buộc giống hệt trên mọi phiên bản Mockito.

Điểm quan trọng của thông báo là:

1. Mockito đang cố **đăng ký static mock** cho một class, ví dụ `LegacyTime`.
2. Trong **thread hiện tại** đã có một đăng ký static mock còn hiệu lực cho chính class đó.
3. Scope trước phải được **đóng/deregister** trước khi tạo scope mới cùng class trên thread ấy.

Thông báo này khác với những lỗi sau:

- `MissingMethodInvocationException`: dùng `Mockito.when(RealType.staticMethod())` như lời gọi mock instance, nhưng không có invocation hợp lệ.
- `UnnecessaryStubbingException`: một stub hợp lệ nhưng không được test sử dụng dưới strictness tương ứng.
- `MockitoException` do MockMaker/instrumentation: runtime không hỗ trợ tạo static mock ngay từ đầu.
- `NullPointerException` khi static method chưa stub trả một default value không phù hợp rồi code SUT dùng giá trị đó.
- `AssertionError` vì future/đầu ra của SUT không đúng hợp đồng.

**Đừng bắt đầu bằng cách đổi assertion hoặc bật `lenient()`.** Nếu vấn đề là đăng ký scope chồng nhau, cần sửa **cách tạo và đóng scope**.

## 2. `MockedStatic` là tài nguyên có vòng đời, không phải mock instance bình thường

Mockito thường được dùng như sau:

```java
PriceCatalog catalog = Mockito.mock(PriceCatalog.class);

Mockito.when(catalog.priceCents("SKU-7"))
    .thenReturn(2_500L);
```

`catalog` là một **object mock**; test truyền nó cho SUT qua constructor rồi verify các lời gọi trên object đó.

Với static method:

```java
MockedStatic<LegacyTime> timeScope =
    Mockito.mockStatic(LegacyTime.class);
```

`timeScope` **không phải instance `LegacyTime`**. Nó là một **controller** quản lý việc intercept static method của `LegacyTime` trong phạm vi phù hợp. Controller này triển khai `AutoCloseable`, vì vậy cần được đóng.

| Đặc điểm | Mock instance `@Mock PriceCatalog` | `MockedStatic<LegacyTime>` |
|---|---|---|
| Đối tượng test sử dụng | Một instance mock được inject vào SUT | Controller cho **lời gọi static** của một class |
| Stubbing | `when(catalog.method())` | `scope.when(() -> LegacyTime.method())` |
| Verification | `verify(catalog).method()` | `scope.verify(() -> LegacyTime.method())` |
| Phạm vi | Theo tham chiếu instance | **Đăng ký theo thread tạo scope** |
| Cần `close()` từng instance không? | Không, với mock thường | **Có**, cho static scope |
| Có tự truyền qua executor không? | SUT có thể truyền/tham chiếu mock instance | **Không tự lan sang worker thread** |
| Cleanup đúng | Kết thúc fixture/lifecycle bình thường | `try-with-resources` hoặc `close()` trên thread sở hữu |

**Phân biệt trọng tâm:** `Mockito.reset(instanceMock)` chỉ thay đổi trạng thái mock instance, còn `scope.close()` giải phóng **đăng ký static mocking**. Đây không phải cùng một thao tác.

## 3. Mô hình phạm vi: một đăng ký, một thread sở hữu, một thời gian sống

```mermaid
sequenceDiagram
    participant J as JUnit thread
    participant M as Mockito static scope
    participant W as Worker thread
    J->>M: mockStatic(LegacyTime.class)
    Note over J,M: Static mock đăng ký trên JUnit thread
    J->>M: scope.when(...).thenReturn(fixed)
    J->>J: LegacyTime.now() → stubbed
    J->>W: Executor chạy LegacyTime.now()
    Note over W: Không tự kế thừa scope của JUnit thread
    W-->>J: Kết quả method thật
    J->>M: scope.close()
    Note over J,M: Đăng ký trên JUnit thread được giải phóng
    J->>J: LegacyTime.now() → method thật
```

Trong thực hành, nên nghĩ về ba câu hỏi:

- **Ai tạo scope?** Ví dụ thread chạy một phương thức `@Test` hoặc callback `@BeforeEach`.
- **Lời gọi static xảy ra ở đâu?** Trên cùng thread hay do `Executor`/`CompletableFuture` xử lý ở worker?
- **Scope được đóng khi nào?** Ngay khi test hoàn tất, hay vô tình kéo dài tới test khác?

Nếu chưa biết đáp án, đừng giả định rằng `@ExtendWith(MockitoExtension.class)` sẽ quản lý toàn bộ static mock scope cho bạn.

## 4. SUT mẫu: kiểm tra hạn sử dụng bằng đồng hồ legacy

Giả sử code cũ đọc thời gian từ một static utility:

```java
import java.time.Instant;

final class LegacyTime {
    private LegacyTime() {}

    static Instant now() {
        return Instant.now();
    }
}
```

Một service nghiệp vụ cần kiểm tra license đã hết hạn hay chưa:

```java
import java.time.Instant;

record License(String id, Instant expiresAt) {}

final class LicenseService {
    boolean isExpired(License license) {
        if (license == null || license.expiresAt() == null) {
            throw new IllegalArgumentException("Invalid license");
        }

        Instant now = LegacyTime.now();
        return !license.expiresAt().isAfter(now);
    }
}
```

Quy tắc nghiệp vụ: nếu `expiresAt` **sau thời điểm hiện tại**, license còn hiệu lực; nếu bằng hoặc trước thời điểm hiện tại, license hết hạn.

Vì SUT gọi `LegacyTime.now()` trực tiếp, test có thể cần điều khiển thời gian để tránh phụ thuộc đồng hồ thật. Với code legacy chưa thể sửa, một `MockedStatic` có scope là công cụ phù hợp. Trong code mới, nên cân nhắc inject `Clock` (mục 15).

## 5. Cách đúng: giới hạn scope bằng `try-with-resources`

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LicenseServiceStaticMockTest {
    @Test
    void checksExpiryAgainstFrozenTime() {
        Instant frozen = Instant.parse("2026-01-01T10:00:00Z");
        LicenseService service = new LicenseService();

        try (MockedStatic<LegacyTime> time =
                 mockStatic(LegacyTime.class)) {

            time.when(LegacyTime::now).thenReturn(frozen);

            assertTrue(service.isExpired(
                new License(
                    "L-1",
                    Instant.parse("2026-01-01T09:59:59Z")
                )
            ));

            assertFalse(service.isExpired(
                new License(
                    "L-2",
                    Instant.parse("2026-01-01T10:00:01Z")
                )
            ));
        }
        // time.close() được gọi tự động, kể cả khi assertion fail.
    }
}
```

Đây là unit test có giá trị vì:

1. **`LicenseService` là SUT thật**: validation và phép so sánh thời gian vẫn chạy.
2. `LegacyTime.now()` là phụ thuộc static được kiểm soát trong **một scope rõ ràng**.
3. Không cần test chờ đến một thời điểm thật hoặc dùng `Thread.sleep`.
4. Khi thoát `try-with-resources`, Java gọi `close()` cho `time` dù test có ném exception trong phần thân.
5. Test khác có thể tạo scope mới cho `LegacyTime` trên cùng thread mà không bị đăng ký cũ còn giữ lại.

**Đừng bọc `LegacyTime` bằng `@Mock LegacyTime`** rồi mong static call được chặn. `@Mock` tạo instance mock, còn `LegacyTime.now()` không cần instance nào để gọi.

### Vì sao không nên chỉ assert static mock tự trả giá trị?

```java
try (MockedStatic<LegacyTime> time =
         mockStatic(LegacyTime.class)) {
    time.when(LegacyTime::now).thenReturn(frozen);
    assertEquals(frozen, LegacyTime.now());
}
```

Đoạn trên mới kiểm tra **cơ chế stub của Mockito**, chưa kiểm tra logic `LicenseService`. Nó có thể hữu ích khi chẩn đoán MockMaker, nhưng test nghiệp vụ cần **gọi SUT thật** và assert kết quả của SUT.

## 6. Tái hiện an toàn lỗi “already registered”

Lỗi có thể xuất hiện **ngay tại lần gọi `mockStatic` thứ hai**, trước khi test có cơ hội stub lời gọi nào:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.exceptions.base.MockitoException;

class DuplicateStaticRegistrationTest {
    @Test
    void cannotRegisterSameClassTwiceOnOneThread() {
        try (MockedStatic<LegacyTime> first =
                 mockStatic(LegacyTime.class)) {

            // Cùng JUnit thread; scope first vẫn còn hiệu lực.
            assertThrows(
                MockitoException.class,
                () -> mockStatic(LegacyTime.class)
            );
        }

        // first đã được close; đăng ký mới trên thread này hợp lệ.
        try (MockedStatic<LegacyTime> second =
                 mockStatic(LegacyTime.class)) {
            second.when(LegacyTime::now)
                .thenReturn(java.time.Instant.EPOCH);
        }
    }
}
```

**Đây là test để học lỗi lifecycle**, không phải mẫu production test bắt buộc phải giữ trong mọi dự án.

Điểm quan trọng:

- Việc chưa gọi `first.when(...)` **không làm scope đầu tự biến mất**. Chỉ đăng ký scope là đã chiếm vị trí static mocking cho class đó trên thread hiện tại.
- `assertThrows` chỉ chứng minh đăng ký thứ hai bị từ chối; thông báo cụ thể có thể thay đổi qua phiên bản, vì vậy không cần assert nguyên văn message.
- `first` **luôn được đóng** bởi `try-with-resources`, tránh để test tái hiện lỗi làm hỏng test khác.
- Scope `second` được mở sau khi scope thứ nhất đã đóng, vì vậy không còn xung đột cùng class trên thread ấy.

Nếu đang gặp lỗi trong một suite nhưng test chạy riêng vẫn PASS, đây là manh mối có thể có scope bị rò từ bài test trước đó **trên cùng worker thread**. Tuy nhiên, thứ tự chạy test hoặc việc tái sử dụng thread tùy JUnit/runner; cần kiểm tra vòng đời thực tế thay vì kết luận chắc chắn chỉ từ hiện tượng.

## 7. Mẫu sai: mở static mock rồi quên đóng

Một anti-pattern:

```java
// SAI: không giới hạn vòng đời.
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);

time.when(LegacyTime::now).thenReturn(frozen);

// ... nhiều assertion ...
// Thiếu time.close().
```

**Vì sao nguy hiểm?**

- Scope static mock có thể tiếp tục còn đăng ký trên thread đang chạy test.
- Một test sau gọi `Mockito.mockStatic(LegacyTime.class)` trên thread ấy có thể nhận thông báo **already registered**.
- Lời gọi `LegacyTime.now()` trên thread ấy có thể vẫn nhận giá trị giả, khiến test khác PASS hoặc FAIL khó hiểu.
- Nếu test thất bại sớm vì `assertThrows`/assertion/exception, một `close()` đặt cuối method **không chạy tới được**.

**Sửa chuẩn:**

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {

    time.when(LegacyTime::now).thenReturn(frozen);
    // Chạy SUT và assert kết quả tại đây.
}
```

Chỉ cần đưa scope vào một khối có điểm kết thúc rõ ràng. Không cần `Thread.sleep`, không cần `Mockito.reset(...)` và không cần tắt kiểm tra strictness.

### `close()` ở cuối method chưa đủ an toàn

```java
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);

time.when(LegacyTime::now).thenReturn(frozen);

// Nếu đoạn này ném exception, không đến được dòng close().
service.isExpired(invalidLicense);

time.close();
```

Có thể dùng `try/finally` để bảo đảm đóng, nhưng `try-with-resources` diễn đạt mục đích rõ hơn và ít lỗi hơn:

```java
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);
try {
    time.when(LegacyTime::now).thenReturn(frozen);
    service.isExpired(validLicense);
} finally {
    time.close();
}
```

Hai mẫu `try-with-resources` và `try/finally` đều tốt nếu bảo đảm `close()` được gọi **trên thread sở hữu scope**. Không nên chuyển cleanup sang một executor khác.

## 8. Một nguyên nhân khác: helper âm thầm mở scope thứ hai

Giả sử test đã mở static mock, rồi gọi helper cũng tự mở cùng class:

```java
void prepareFrozenClock() {
    // Helper này tự tạo scope; rất dễ chồng với scope đang mở.
    Mockito.mockStatic(LegacyTime.class);
}
```

Khi caller cũng đang giữ scope:

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {
    prepareFrozenClock(); // Có thể ném lỗi already registered.
}
```

**Lỗi thiết kế ở đây:** ai là chủ sở hữu static scope? Helper tạo ra controller nhưng không trả lại để caller đóng; helper cũng không biết caller đã mở scope chưa.

### Sửa: helper chỉ cấu hình scope do caller sở hữu

```java
private void stubFrozenTime(
        MockedStatic<LegacyTime> scope,
        java.time.Instant frozen) {
    scope.when(LegacyTime::now).thenReturn(frozen);
}
```

Caller chịu trách nhiệm tạo và đóng:

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {
    stubFrozenTime(time, frozen);
    // Gọi SUT thật.
}
```

**Quy tắc:** chỉ một nơi **sở hữu vòng đời**; helper có thể nhận controller để cấu hình nhưng không âm thầm tạo scope cho cùng class. Việc truyền controller này chỉ nên diễn ra **trên cùng thread** trong trường hợp thông thường.

## 9. JUnit 5: `@BeforeEach` và `@AfterEach` khi cần shared setup

`try-with-resources` trong từng `@Test` là lựa chọn ưu tiên. Tuy nhiên, đôi khi nhiều test trong cùng class cần static scope được thiết lập trước mỗi test. Có thể quản lý một field với `@BeforeEach`/`@AfterEach`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

import java.time.Instant;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LicenseServiceWithLifecycleTest {
    private MockedStatic<LegacyTime> time;
    private LicenseService service;

    @BeforeEach
    void setUp() {
        service = new LicenseService();
        time = mockStatic(LegacyTime.class);
        time.when(LegacyTime::now).thenReturn(
            Instant.parse("2026-01-01T10:00:00Z")
        );
    }

    @AfterEach
    void tearDown() {
        if (time != null && !time.isClosed()) {
            time.close();
        }
    }

    @Test
    void expiredAtCurrentTime() {
        assertTrue(service.isExpired(
            new License(
                "L-1",
                Instant.parse("2026-01-01T10:00:00Z")
            )
        ));
    }
}
```

**Điều kiện quan trọng:**

- Mỗi `@BeforeEach` cần mở **scope mới**, và `@AfterEach` đóng scope của **chính test đó**.
- Không lưu `MockedStatic` vào biến `static` để dùng chung toàn bộ suite.
- Không gọi `mockStatic(LegacyTime.class)` lần nữa trong test method nếu `@BeforeEach` đã mở nó.
- Không chỉ gọi `time.reset()` ở `@AfterEach`; phải **đóng**.
- Không dùng field chung này trong kịch bản thực thi đa thread mà không kiểm soát thread sở hữu.

JUnit thường vận hành các callback của một lượt test theo lifecycle tương ứng, nhưng nếu dự án dùng extension, parallelism hoặc runner đặc biệt, **hãy kiểm tra thread sở hữu**. API `MockedStatic` không được thiết kế để một thread tạo scope và một thread khác tự do thao tác/đóng controller.

### Vì sao vẫn ưu tiên scope trong chính `@Test`?

Với `try-with-resources`, người đọc nhìn thấy ngay **scope mở/đóng tại đâu**, và các test không cần static time không bị ảnh hưởng. Với `@BeforeEach`, mọi test trong class đều phải tiếp nhận scope, kể cả test chỉ muốn kiểm tra validation và không cần gọi `LegacyTime.now()`.

Không đặt stubbing quá rộng ở setup chung nếu có thể đưa trực tiếp vào test liên quan. Điều này còn giúp tránh một số lỗi strictness khi Mockito kiểm tra stubbing không dùng đến.

## 10. Nếu setup ném lỗi trước khi cleanup?

Một trường hợp khó chịu là mở scope rồi thực hiện nhiều bước có thể ném exception **trước khi test body chạy**. Ví dụ:

```java
@BeforeEach
void setUp() {
    time = Mockito.mockStatic(LegacyTime.class);
    initializeExternalFixture(); // Có thể ném exception.
}
```

Nếu test không đi tới logic dọn tài nguyên theo kế hoạch, scope có nguy cơ bị bỏ lại. Trong JUnit Jupiter, cleanup callbacks thông thường vẫn được chạy trong nhiều tình huống setup thất bại, nhưng **không nên dựa vào giả định đó thay cho sở hữu tài nguyên rõ ràng**, đặc biệt khi kết hợp các extension hoặc thread khác nhau.

Các cách giảm rủi ro:

1. **Ưu tiên `try-with-resources` trong test method** khi static scope chỉ phục vụ một kịch bản.
2. Nếu dùng lifecycle fixture, gán controller vào field **ngay khi tạo**, bảo đảm `@AfterEach` có thể thấy và đóng nó.
3. Đặt các bước không liên quan/static không cần thiết **trước khi mở scope** khi có thể.
4. Không tạo static scope trong helper rồi bỏ mất tham chiếu controller.
5. Không dựa vào `reset` hoặc một global cleanup hook không thuộc vòng đời mock cụ thể.
6. Không bắt/nuốt lỗi setup rồi để test chạy với một scope ở trạng thái mơ hồ.

## 11. `close()` khác `reset()` như thế nào?

Đây là điểm cốt lõi của bài chẩn đoán.

| API trên `MockedStatic<T>` | Tác dụng | Có giải phóng đăng ký static mock không? |
|---|---|---|
| `scope.when(...).thenReturn(...)` | Cấu hình stubbing cho static invocation | **Không** |
| `scope.verify(...)` | Kiểm tra invocation trong scope | **Không** |
| `scope.clearInvocations()` | Xóa lịch sử invocation đã ghi | **Không** |
| `scope.reset()` | Đặt lại trạng thái stubbing/interaction của static mock | **Không** |
| `scope.isClosed()` | Cho biết controller đã được đóng hay chưa | **Không**, chỉ quan sát trạng thái |
| `scope.close()` | Đóng controller, giải phóng đăng ký static mocking | **Có** |

Ví dụ rõ nhất là reset nhưng scope vẫn mở:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class ResetIsNotCloseTest {
    @Test
    void resetDoesNotDeregisterStaticMock() {
        try (MockedStatic<LegacyTag> tag =
                 mockStatic(LegacyTag.class)) {

            tag.when(LegacyTag::value).thenReturn("STUB");
            assertEquals("STUB", LegacyTag.value());

            tag.reset();

            // Reset bỏ stub, nhưng scope vẫn đang hoạt động.
            assertFalse(tag.isClosed());

            // Với default answer thông thường, String chưa stub → null.
            assertNull(LegacyTag.value());
        }

        // Sau close, method thật lại trả "REAL".
        assertEquals("REAL", LegacyTag.value());
    }
}
```

Với lớp minh họa:

```java
final class LegacyTag {
    private LegacyTag() {}

    static String value() {
        return "REAL";
    }
}
```

Đoạn test nhấn mạnh rằng `reset` có thể thay đổi **câu trả lời của mock**, nhưng **không thay đổi trạng thái đăng ký**.

**Không làm:**

```java
MockedStatic<LegacyTag> tag =
    Mockito.mockStatic(LegacyTag.class);
tag.reset(); // Không giải phóng registration.
Mockito.mockStatic(LegacyTag.class); // Vẫn có thể lỗi already registered.
```

Ví dụ trên là **anti-pattern**, không được đưa vào suite thật nếu không bổ sung cleanup; đừng chạy nó như một test bình thường rồi để scope bị rò.

## 12. Dùng `isClosed()` để kiểm tra, không dùng nó thay cleanup

`isClosed()` có thể hữu ích khi một code path không chắc scope đã được đóng chưa:

```java
if (time != null && !time.isClosed()) {
    time.close();
}
```

Nhưng nên phân biệt:

- `isClosed() == false` nghĩa là controller vẫn đang mở, **không** chứng minh một lời gọi static nào đã được stub.
- `isClosed() == true` nghĩa là controller này đã đóng, **không** chứng minh rằng trên thread đó không có đăng ký static mock khác do code khác tạo.
- `isClosed()` không đóng scope.
- Gọi `close()` lặp trên cùng controller có thể gây lỗi trạng thái; sử dụng `try-with-resources` hoặc guard trong cleanup hợp lệ.

Nếu test báo already registered dù controller bạn đang nhìn đã closed, hãy tìm **một controller khác** được mở trong helper, extension, lớp cha, setup hoặc test trước đó.

## 13. Lỗi xuất hiện giữa nhiều test: đừng phụ thuộc thứ tự chạy

Một kịch bản dễ gây lỗi suite:

```java
class UnsafeTests {
    @Test
    void first() {
        // SAI: tạo scope nhưng không đóng.
        Mockito.mockStatic(LegacyTime.class);
    }

    @Test
    void second() {
        // Có thể lỗi nếu chạy sau first trên cùng thread.
        Mockito.mockStatic(LegacyTime.class);
    }
}
```

Ví dụ trên chỉ minh họa **anti-pattern**, không nên chạy nguyên trạng trong suite.

JUnit Jupiter **không cam kết** hai method luôn chạy theo thứ tự tên `first` rồi `second`. Ngoài ra, việc tái sử dụng test thread phụ thuộc runner/cấu hình. Vì vậy, dấu hiệu “chạy riêng PASS, chạy cả suite FAIL” là **manh mối**, không phải phép chứng minh chắc chắn test nào gây rò.

Hướng điều tra hợp lý:

1. Tìm trong các test liên quan mọi lời gọi `mockStatic(LegacyTime.class)`.
2. Đối chiếu từng lời gọi với `try-with-resources` hoặc cleanup có bảo đảm.
3. Xem `@BeforeEach`, `@AfterEach`, base test class, extension và helper dùng chung.
4. Kiểm tra có scope được mở nhưng mất tham chiếu không.
5. Chạy một test tái hiện **trong cùng môi trường thực tế**, nhưng đừng sửa bằng cách bắt buộc thứ tự test.
6. Sau khi sửa lifecycle, kiểm tra lại cả test đơn lẻ và suite.

**Không dùng `@TestMethodOrder` để che lỗi tài nguyên**. Test độc lập không nên chỉ PASS khi chạy theo một thứ tự nhất định.

## 14. Scope lồng nhau: cùng class và khác mục tiêu

Mẫu dễ gây lỗi:

```java
try (MockedStatic<LegacyTime> outer =
         Mockito.mockStatic(LegacyTime.class)) {

    // Không được mở thêm cùng class trên cùng thread
    // khi outer còn hiệu lực.
    try (MockedStatic<LegacyTime> inner =
             Mockito.mockStatic(LegacyTime.class)) {
        // ...
    }
}
```

Nếu helper hoặc method test mở hai lần cùng class, Mockito không xem đó là hai tầng được tự động stack/restore theo kiểu nested override. Đăng ký thứ hai có thể bị từ chối.

### Cách sửa 1: dùng cùng một scope đã mở

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {
    time.when(LegacyTime::now).thenReturn(frozen);

    runScenarioUsingSameScope(time);
}
```

Ở đây `runScenarioUsingSameScope` là helper minh họa, không tự mở `mockStatic(LegacyTime.class)`. Nên tránh để helper phụ thuộc controller Mockito nếu mục tiêu là thiết kế production; đây chỉ là cách tổ chức **test code** khi không thể đổi static dependency.

### Cách sửa 2: hai scope tuần tự, không chồng nhau

```java
try (MockedStatic<LegacyTime> first =
         Mockito.mockStatic(LegacyTime.class)) {
    first.when(LegacyTime::now).thenReturn(earlier);
    // Kịch bản A.
}

try (MockedStatic<LegacyTime> second =
         Mockito.mockStatic(LegacyTime.class)) {
    second.when(LegacyTime::now).thenReturn(later);
    // Kịch bản B.
}
```

Hai biến `earlier`/`later` là `Instant` đã được test định nghĩa. Đây là **hai giai đoạn tuần tự** trong cùng một method. Nếu chúng thể hiện hai hành vi độc lập, viết **hai `@Test`** riêng vẫn dễ đọc và chẩn đoán hơn.

## 15. Thread khác: static scope không tự truyền sang worker

Mockito scoped static mocking gắn với **thread đã tạo scope**. Một lời gọi static chạy trên executor worker không tự chịu stubbing của thread JUnit.

Dùng một static class có giá trị thật ổn định để quan sát:

```java
final class LegacyTag {
    private LegacyTag() {}

    static String value() {
        return "REAL";
    }
}
```

Test xác định không dùng `Thread.sleep`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticMockWorkerBoundaryTest {
    @Test
    void scopeDoesNotAutomaticallyApplyToWorker()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            try (MockedStatic<LegacyTag> tag =
                     mockStatic(LegacyTag.class)) {
                tag.when(LegacyTag::value).thenReturn("STUB");

                assertEquals("STUB", LegacyTag.value());

                CompletableFuture<String> result =
                    CompletableFuture.supplyAsync(
                        LegacyTag::value, worker
                    );

                assertEquals(
                    "REAL", result.get(2, TimeUnit.SECONDS)
                );
            }
        } finally {
            worker.shutdownNow();
        }
    }
}
```

**Đây không phải lỗi “already registered”.** Test mở một scope đúng trên JUnit thread, nhưng lời gọi trong worker không được intercept. Nếu không nhận ra ranh giới này, người viết test có thể tăng timeout hoặc mở scope thứ hai sai chỗ, khiến vấn đề phức tạp hơn.

Cách giải quyết lâu dài thường là **inject một dependency thay thế được** (`Clock`, `Supplier`, factory, interface) thay vì cố điều khiển mọi thread thông qua một static controller.

**Không dùng `MockedStatic` controller từ thread khác** để stubbing/verification/cleanup; API này không được thiết kế như một controller dùng chung an toàn giữa các thread.

## 16. `MockitoExtension` không tự đóng scope tạo thủ công

Đây là một nhầm lẫn thường gặp:

```java
@ExtendWith(MockitoExtension.class)
class MyTest {
    @Mock PriceCatalog catalog;

    @Test
    void something() {
        Mockito.mockStatic(LegacyTime.class);
        // Quên close().
    }
}
```

`MockitoExtension` khởi tạo/kiểm soát **Mockito mocks từ annotation/parameters**, strictness và session phù hợp. Nó **không biến mọi `mockStatic(...)` gọi thủ công thành tài nguyên được đóng đúng lúc**.

Nếu test phải tự gọi `Mockito.mockStatic(...)`, bạn vẫn phải **sở hữu và đóng controller**. Việc có `@Mock` hoặc `@InjectMocks` trong cùng class không thay đổi quy tắc ấy.

Tương tự:

- `Mockito.reset(catalog)` không giải phóng `MockedStatic<LegacyTime>`.
- `Mockito.clearInvocations(catalog)` không giải phóng static registration.
- `Mockito.framework().clearInlineMocks()` không phải chính sách lifecycle thường ngày để thay `scope.close()` cho từng test.
- `@DirtiesContext` thuộc câu chuyện Spring context, không phải cách chuẩn xử lý static mock được đăng ký trên test thread.

Khi không chắc một test đang dùng instance mock hay static controller, đọc **kiểu của biến** và nơi gọi `mockStatic`.

## 17. Static mock và constructor mock: điểm chung về tài nguyên

Mockito cũng có `MockedConstruction<T>` để điều khiển các lời gọi `new T(...)` trong phạm vi phù hợp.

```java
try (MockedConstruction<LegacyClient> clients =
         Mockito.mockConstruction(LegacyClient.class)) {
    // Lời gọi new LegacyClient(...) trong scope/thread phù hợp
    // có thể được Mockito intercept.
}
```

Đây là **controller có vòng đời**, nên cũng cần `close()`. Tuy nhiên, không nên trộn ba khái niệm:

| Công cụ | Thay cái gì? | Cleanup |
|---|---|---|
| `@Mock LegacyClient client` | Một **instance** dependency | Lifecycle test thông thường |
| `MockedStatic<LegacyTime>` | Lời gọi **static** trong scope/thread phù hợp | `close()` |
| `MockedConstruction<LegacyClient>` | Những lần **new client** được intercept trong scope/thread phù hợp | `close()` |

Lỗi static mocking đã được đăng ký thuộc **đăng ký static mock cùng class trên thread**, không phải vì bạn có một `@Mock LegacyClient` bình thường trong cùng test. Nếu dùng construction mocking, cũng cần tránh tạo những scope chồng không rõ ownership và cần hiểu giới hạn thread.

## 18. Một số lỗi gần giống nhưng cách sửa khác

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `static mocking is already registered in the current thread` | Scope cho **cùng class** vẫn đang mở trên thread hiện tại | Tìm scope cũ, đóng bằng `try-with-resources`/`close()` |
| `MissingMethodInvocationException` khi `when(LegacyTime.now())` | Không tạo static controller; chỉ gọi method thật | Dùng `scope.when(LegacyTime::now)` |
| Không thể tạo static mock ngay lần đầu | MockMaker/JVM instrumentation không hỗ trợ kiểu class/method đó | Kiểm tra Mockito/JDK/MockMaker, chuyển sang seam inject |
| Static stub trả `null` không mong đợi | Trong scope nhưng method chưa stub, default answer trả mặc định | Stub chính xác method/đối số cần dùng |
| Lời gọi ở worker nhận giá trị thật | Scope mở trên JUnit thread, không tự truyền sang worker | Inject dependency hoặc tổ chức test theo đúng thread |
| Scope mở lâu dù đã gọi `reset()` | Reset không deregister | Gọi `close()` |
| Test A PASS, test B fail khi chạy cùng suite | Có thể test trước làm rò scope trên thread tái sử dụng | Rà soát tất cả `mockStatic` và cleanup |
| Đóng scope ở thread khác tạo lỗi khó hiểu | Controller thread-confined | Tạo, dùng và đóng trên cùng thread |
| `MockitoException` khi đóng lặp | Controller có thể đã đóng | Một owner đóng một lần, dùng `try-with-resources` |
| `verify(mock)` không thấy static invocation | Dùng API verify của instance cho static call | `scope.verify(() -> StaticType.method())` |
| `UnnecessaryStubbingException` | Stub không dùng dưới strictness tương ứng | Xóa stub thừa; không dùng `lenient` để sửa rò scope |
| Test vẫn “đóng scope” nhưng static call đã chạy thật | Task chạy trên thread khác hoặc sau khi scope kết thúc | Xem thời điểm và thread thực thi |

**Đừng “chữa” tất cả bằng cùng một mẹo.** Cần xác định exception thực tế, class nào được mock, và lời gọi static diễn ra **ở thread nào, thời điểm nào**.

## 19. Quy trình chẩn đoán lỗi đã đăng ký trùng

Một quy trình có thể áp dụng ngay khi thấy thông báo trong CI hoặc IDE:

1. **Đọc stack trace đầu tiên.** Xác định class được nêu trong `mockStatic(Target.class)`.
2. **Tìm mọi nơi tạo scope cho class đó** trong test đang lỗi, helper, `@BeforeEach`, base test và extension.
3. **Phân biệt tạo scope với cấu hình scope.** `scope.when(...)` không phải một lần đăng ký mới; `Mockito.mockStatic(...)` là một lần đăng ký.
4. **Xác định thread.** Scope cũ còn sống trên cùng thread hay lỗi là lời gọi static từ worker không chịu mock?
5. **Kiểm tra cleanup.** Có `try-with-resources` hoặc `finally` bảo đảm `close()` không?
6. **Xem các nhánh exception.** Assertion fail, `assertThrows`, future timeout hay setup failure có bỏ qua `close()` thủ công không?
7. **Kiểm tra reset.** Nếu code chỉ `reset()` rồi mở scope mới, sửa thành đóng scope trước.
8. **Tách test tối thiểu.** Dùng một class static đơn giản như `LegacyTag`, một scope và một invocation để kiểm tra cơ chế trên môi trường hiện tại.
9. **Sửa ownership, không sửa test order.** Mỗi scope cần một chủ sở hữu và mốc đóng rõ ràng.
10. **Chạy lại test và suite theo quy trình dự án**, kiểm tra test độc lập và không rò sang trường hợp khác.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["mockStatic(Target) thất bại"] --> B{"Thông báo already registered?"}
    B -->|Có| C["Tìm scope cũ trên cùng thread"]
    C --> D{"Có close bảo đảm?"}
    D -->|Không| E["try-with-resources / finally"]
    D -->|Có| F["Tìm helper / setup mở scope thứ hai"]
    B -->|Không| G{"MockMaker / instrumentation?"}
    G -->|Có lỗi runtime| H["Kiểm tra JVM/Mockito/MockMaker"]
    G -->|Không| I["Kiểm tra static stubbing và thread"]
    E --> J["Chạy lại test và suite"]
    F --> J
    H --> J
    I --> J
```

Sơ đồ giúp phân nhóm lỗi, không thay thế bằng chứng từ stack trace cụ thể. Khi runtime đã không hỗ trợ static mocking ngay lần đầu, việc thêm `close()` không khiến công cụ đột nhiên hỗ trợ instrumentation.

## 20. Thiết kế tốt hơn: inject `Clock` thay vì mock thời gian static

Nếu được sửa production code, `java.time.Clock` thường là giải pháp tốt hơn static mocking cho thời gian:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class LicenseServiceWithClock {
    private final Clock clock;

    LicenseServiceWithClock(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(License license) {
        if (license == null || license.expiresAt() == null) {
            throw new IllegalArgumentException("Invalid license");
        }

        return !license.expiresAt().isAfter(Instant.now(clock));
    }
}
```

**Production wiring:**

```java
LicenseServiceWithClock service =
    new LicenseServiceWithClock(Clock.systemUTC());
```

**Unit test không cần Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LicenseServiceWithClockTest {
    @Test
    void usesFixedClockWithoutStaticMocking() {
        Clock frozen = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
        );
        LicenseServiceWithClock service =
            new LicenseServiceWithClock(frozen);

        assertTrue(service.isExpired(
            new License(
                "L-1",
                Instant.parse("2026-01-01T09:00:00Z")
            )
        ));

        assertFalse(service.isExpired(
            new License(
                "L-2",
                Instant.parse("2026-01-01T11:00:00Z")
            )
        ));
    }
}
```

Lợi ích:

- Không cần mở/đóng `MockedStatic`.
- Không có rủi ro đăng ký static mock trùng.
- Đầu vào thời gian là dependency tường minh, test xác định.
- Không phụ thuộc vào thread tạo scope nếu service dùng `Clock` được inject và truyền tới worker.
- Refactor logic mà không đổi hành vi có ít nguy cơ phá setup mocking.

Nếu cần tạo ID, gọi service bên ngoài hoặc đọc cấu hình, cách tương tự là inject `IdGenerator`, `Supplier`, factory hoặc interface adapter thay vì gọi static API ở mọi nơi.

## 21. Kết hợp `Clock` với Mockito khi có side effect khác

Không phải vì bỏ static mock mà ta không còn dùng Mockito. Vẫn có thể mock **những ranh giới khác**:

```java
interface ExpirationNotifier {
    void notifyExpired(String licenseId);
}

final class LicenseMonitor {
    private final Clock clock;
    private final ExpirationNotifier notifier;

    LicenseMonitor(Clock clock, ExpirationNotifier notifier) {
        this.clock = clock;
        this.notifier = notifier;
    }

    void inspect(License license) {
        if (license == null || license.expiresAt() == null) {
            throw new IllegalArgumentException("Invalid license");
        }

        if (!license.expiresAt().isAfter(
                java.time.Instant.now(clock))) {
            notifier.notifyExpired(license.id());
        }
    }
}
```

Unit test:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.mock;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LicenseMonitorTest {
    @Test
    void notifiesExpiredLicenseOnly() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
        );
        ExpirationNotifier notifier = mock(ExpirationNotifier.class);
        LicenseMonitor service = new LicenseMonitor(clock, notifier);

        service.inspect(new License(
            "L-1", Instant.parse("2026-01-01T09:59:59Z")
        ));

        verify(notifier).notifyExpired("L-1");
    }

    @Test
    void doesNotNotifyFutureLicense() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
        );
        ExpirationNotifier notifier = mock(ExpirationNotifier.class);
        LicenseMonitor service = new LicenseMonitor(clock, notifier);

        service.inspect(new License(
            "L-2", Instant.parse("2026-01-01T11:00:00Z")
        ));

        verifyNoInteractions(notifier);
    }
}
```

Ở đây `Clock` là dependency thật nhưng có thời gian cố định, còn `ExpirationNotifier` là Mockito mock vì nó đại diện cho một side effect. Test bảo vệ **quyết định gửi thông báo**, không phải cách service lấy thời gian qua static method.

Sự kết hợp này thường rõ hơn việc mock cả `Instant.now()` và một loạt utility static khác, đặc biệt khi code chạy bất đồng bộ.

## 22. Static mock có nên dùng để kiểm tra mọi lời gọi?

Câu trả lời là **không**. Nếu mục tiêu chỉ là tính hạn sử dụng, assertion trên kết quả `isExpired(...)` thường đủ. Không cần mặc định thêm:

```java
time.verify(LegacyTime::now, Mockito.times(1));
```

Việc gọi đồng hồ **một hay hai lần** có thể thay đổi khi refactor mà kết quả vẫn đúng. Chỉ verify số lần nếu nó thực sự thuộc hợp đồng — ví dụ nguồn bên ngoài bị tính phí mỗi lần gọi hoặc thời điểm phải được lấy đúng một lần để bảo đảm tính nhất quán nghiệp vụ.

Khi static method gây side effect như ghi file hoặc gửi message, verification có thể cần thiết để bảo vệ “chỉ gửi một lần”. Tuy nhiên, **verify trên mock chỉ xác nhận lời gọi bị intercept**, không chứng minh hệ thống ngoài thật đã nhận dữ liệu.

Dùng `ArgumentCaptor`, Mockito mock instance hoặc fake tại port phù hợp khi cần xem dữ liệu gửi ra. Static mocking không phải cách duy nhất và thường không phải cách tốt nhất để cô lập external dependency.

## 23. Tại sao `reset` hoặc `clearInvocations` không chữa được test dễ vỡ?

Giả sử test sai:

```java
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);
time.when(LegacyTime::now).thenReturn(frozen);

time.clearInvocations();
time.reset();

// Vẫn chưa close → đăng ký còn hiệu lực.
```

Người viết có thể thấy test sau vẫn lỗi và thử tăng số lần reset hoặc clear. Nhưng hai thao tác ấy chỉ thay đổi **stubbing/histories**, không đóng static scope.

Ngay cả sau khi sửa thành `close()`, hãy cân nhắc vì sao test ban đầu cần mock static:

- Dependency là đồng hồ? Dùng `Clock`.
- Dependency là ID/random? Inject generator có thể điều khiển.
- Dependency là client được gọi thông qua static global holder? Tạo adapter/interface được inject.
- Dependency là code legacy khó sửa? Giữ scoped mock tạm thời, cục bộ và có cleanup chắc chắn.

**Sửa tận gốc có hai cấp:**

1. **Sửa lifecycle ngay:** mỗi scope được đóng đúng trong mọi đường đi.
2. **Cải thiện thiết kế khi phù hợp:** giảm nhu cầu static mocking bằng seam tường minh.

Không dùng `reset` như phép thử thay đổi tình cờ cho đến khi suite PASS.

## 24. Bài tập mutation: kiểm tra test có bắt đúng lỗi không

### Mutation A — quên đóng scope

Trong test ở mục 5, tạm thay `try-with-resources` bằng một lệnh `mockStatic` không cleanup. Test đơn lẻ có thể vẫn PASS, nhưng suite trên thread tái sử dụng có thể phát sinh lỗi “already registered”.

**Không giữ mutation này trong repository.** Khôi phục `try-with-resources` ngay; mục đích chỉ để hiểu rủi ro leak, không nên tạo test cố tình rò tài nguyên vào suite thường xuyên.

### Mutation B — reset thay cho close

```diff
- time.close();
+ time.reset();
```

Registration không được giải phóng. Nếu sau đó tạo static mock mới cho cùng class trên thread đang mở, sẽ tiếp tục gặp lỗi. `reset` **không phải** thao tác dọn tài nguyên.

### Mutation C — bỏ stub thời gian

```diff
- time.when(LegacyTime::now).thenReturn(frozen);
```

Trong scope static mock với default answer thông thường, `LegacyTime.now()` chưa stub sẽ trả `null`. Test `LicenseService` có thể ném `NullPointerException` khi so sánh `expiresAt.isAfter(now)`. Đây là lỗi **thiếu stub**, không phải lỗi đăng ký trùng.

### Mutation D — thay đổi logic hạn sử dụng

```diff
- return !license.expiresAt().isAfter(now);
+ return license.expiresAt().isAfter(now);
```

Test kiểm tra `expired` và `not expired` phải FAIL vì nghiệp vụ bị đảo ngược. Đó là lý do cần assert **SUT thật**, không chỉ kiểm tra Mockito có trả đúng giá trị stub hay không.

### Mutation E — chuyển lời gọi sang worker thread

Nếu SUT chuyển `LegacyTime.now()` vào một `CompletableFuture.supplyAsync(...)` chạy trên worker khác, static scope mở ở thread JUnit **không tự intercept** lời gọi ấy. Test cần kiểm soát executor/completion hoặc tốt hơn là inject `Clock`.

**Sau mỗi mutation, khôi phục mã đúng.** Không tạo test phụ thuộc thứ tự chạy chỉ để tái hiện leak.

## 25. Checklist trước khi đóng issue “static mock already registered”

1. **Stack trace chính xác:** thông báo có phải “already registered in the current thread” hay một lỗi khác?
2. **Class chính xác:** class nào đang bị `mockStatic` trùng?
3. **Đếm điểm đăng ký:** test, helper, setup, base class, extension có tạo scope cùng class không?
4. **Có một owner rõ ràng chưa?** Caller tạo controller và biết khi nào đóng.
5. **Dùng `try-with-resources` hoặc `finally`** để close trên mọi đường đi.
6. **Không dùng `reset`/`clearInvocations` thay close.**
7. **Không mở cùng class hai lần khi scope đầu còn mở** trên cùng thread.
8. **Không chia sẻ controller giữa nhiều thread**, và không giả định static stub tự áp dụng sang worker.
9. **Đừng dựa vào test order** hoặc tái sử dụng thread làm một phần hợp đồng kiểm thử.
10. **Nếu dùng `@BeforeEach`, có `@AfterEach` đóng đúng scope** trong mọi kịch bản hợp lý.
11. **Đừng chỉ kiểm tra static stub tự hoạt động:** gọi SUT thật, assert đầu ra/exception và verify side effect cần thiết.
12. **Xem xét refactor bằng `Clock`/adapter/factory**, đặc biệt nếu nhiều test cùng gặp lỗi scope.
13. **Phân biệt lỗi MockMaker với lỗi lifecycle**, tránh thêm JVM flags hoặc tắt strictness khi không liên quan.
14. **Kiểm tra lại test đơn và suite** theo quy trình của dự án; không kết luận QA học thuật chỉ từ thao tác ghi file.

## 26. Tự kiểm tra kiến thức

**Câu 1.** Vì sao lần gọi `Mockito.mockStatic(LegacyTime.class)` thứ hai trên cùng thread có thể lỗi dù scope đầu chưa stub phương thức nào?

**Đáp án:** Vì việc **đăng ký static mocking** đã xảy ra khi tạo scope đầu. Stubbing không quyết định scope có chiếm đăng ký hay không. Phải đóng scope đầu trước khi đăng ký mới cùng class.

**Câu 2.** `MockitoExtension` có tự đóng mọi controller `MockedStatic` được tạo thủ công trong test không?

**Đáp án:** Không. Test phải quản lý vòng đời controller rõ ràng, ưu tiên `try-with-resources` hoặc cleanup phù hợp.

**Câu 3.** `scope.reset()` có giải phóng static registration không?

**Đáp án:** Không. `reset` xóa stubbing/lịch sử tương ứng, còn `scope.close()` mới đóng controller và deregister phạm vi static mocking.

**Câu 4.** Test dùng `@BeforeEach` để tạo `MockedStatic`, sau đó test method lại tạo thêm scope cùng class. Vấn đề là gì?

**Đáp án:** Hai đăng ký chồng nhau trên cùng thread. Nên dùng controller đã được setup tạo hoặc bỏ scope setup để mỗi test tự dùng `try-with-resources`.

**Câu 5.** Tại sao test A chạy riêng PASS nhưng khi chạy suite test B báo already registered?

**Đáp án:** Có thể scope từ test trước bị rò và thread được tái sử dụng. Đó chỉ là một giả thuyết; cần kiểm tra điểm tạo/đóng scope và cấu hình chạy test, không phụ thuộc thứ tự test.

**Câu 6.** Static mock trên JUnit thread có áp dụng cho `CompletableFuture.supplyAsync(..., worker)` không?

**Đáp án:** Không tự áp dụng. Scope static/constructor mock của Mockito gắn với thread tạo scope; worker khác chạy code thực trừ khi có cơ chế thay dependency phù hợp.

**Câu 7.** `MockedStatic.isClosed()` thay thế `close()` được không?

**Đáp án:** Không. `isClosed()` chỉ quan sát controller đã đóng chưa; nó không giải phóng đăng ký.

**Câu 8.** Vì sao `Clock.fixed(...)` thường tốt hơn mock `LegacyTime.now()` cho test kiểm tra hạn sử dụng?

**Đáp án:** `Clock` là dependency được inject, không cần scoped static mocking, không gặp đăng ký trùng và có thể chia sẻ cho worker theo tham chiếu Java thông thường.

**Câu 9.** `verify(mock)` PASS có chứng minh message broker/email thật đã nhận dữ liệu không?

**Đáp án:** Không. Nó chỉ xác nhận tương tác với mock; cần integration/contract test nếu yêu cầu là kết nối và xử lý ngoài tiến trình.

**Câu 10.** Nếu `LegacyTime.now()` trả `null` trong lúc static scope mở, có chắc là do scope đã đóng không?

**Đáp án:** Không. Có thể scope **vẫn mở** nhưng chưa stub method, nên Mockito dùng default answer. Khi scope đã đóng trên thread sở hữu, method thật thường chạy trở lại.

### Ghi nhớ

- Lỗi **“static mocking is already registered in the current thread”** thường có nghĩa là **một scope cùng class đang còn mở trên thread ấy**.
- `MockedStatic<T>` là **controller có vòng đời**, không phải `@Mock` instance; dùng `try-with-resources` hoặc `close()` đúng thread.
- **`reset()` và `clearInvocations()` không thay `close()`**; chúng không deregister static mock.
- `MockitoExtension` không tự bảo đảm cleanup cho mọi `mockStatic(...)` gọi thủ công; test cần quản lý owner và thời điểm đóng.
- Static scope **không tự lan sang worker thread**; khi code bất đồng bộ, kiểm tra thread thực thi, future completion và cleanup.
- Với logic nghiệp vụ, **giữ SUT thật, stub dependency vừa đủ và assert kết quả**; đừng verify quá mức chỉ vì có static mock.
- Về lâu dài, **inject `Clock`, factory hoặc interface** thường giúp test xác định hơn và tránh phụ thuộc vòng đời của global/static interception.
