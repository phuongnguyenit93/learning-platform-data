# Giới hạn của công cụ với lớp hệ thống và khởi tạo tĩnh

Trong chương **Static và khởi tạo** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Với Mockito hiện đại, `mockStatic(...)` và `mockConstruction(...)` cho phép kiểm thử một số điểm nối khó sửa trong mã kế thừa. Tuy nhiên, không phải **mọi class của JVM** hay **mọi hành vi trong lúc class được khởi tạo** đều có thể hoặc nên bị giả lập.

Đặc biệt, Java phân biệt **phương thức static bình thường**, **trường static**, **static initializer** và **constructor**. Một static mock có thể thay **lời gọi phương thức static phù hợp** trong phạm vi đang mở, nhưng không phải công cụ đảo ngược quá trình JVM nạp/khởi tạo class, chặn mọi tác dụng phụ khởi động, thay đổi giá trị của hằng số đã inline, hay thay thế an toàn các lớp nền tảng như `System` và `Thread`.

Bài này tập trung vào **giới hạn của công cụ**, cách nhận biết lỗi test phát sinh từ JVM/class initialization thay vì logic nghiệp vụ, và cách thiết kế mã dùng `Clock`, nguồn sinh mã và dependency injection để test dễ đọc, ổn định, không vỡ khi refactor.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **class loading**, **linking**, **initialization**, phương thức `static` và constructor trong bối cảnh Mockito.
2. Giải thích tại sao `MockedStatic` **không mock được khối `static { ... }`** và không khôi phục trạng thái được khởi tạo một lần.
3. Nhận diện giới hạn/rủi ro khi cố mock những class nền tảng của JDK, đặc biệt `System`, `Thread` và các API mà chính JVM hoặc Mockito phụ thuộc vào.
4. Giải thích vai trò của **inline mock maker**, Java agent/instrumentation, Java module, phiên bản Mockito và môi trường runtime.
5. Viết unit test với phạm vi `MockedStatic` ngắn và biết khi nào nên thay bằng `Clock.fixed(...)`, `Supplier`, interface port hoặc fake.
6. Phân biệt lỗi `ExceptionInInitializerError`, `NoClassDefFoundError` và lỗi do Mockito không hỗ trợ instrumentation; tránh để bài test đầu độc class loader hoặc trạng thái dùng chung.

## 2. Static method, static field và static initializer không phải một thứ

Xét một class ứng dụng cũ:

```java
final class LegacyRuntimeSettings {
    // Không phải compile-time constant: được đọc khi class khởi tạo.
    static final String ROUTE;

    static {
        ROUTE = System.getProperty(
                "demo.route", "STANDARD");
        // Trong mã kế thừa thực tế, đây đôi khi còn là nơi
        // mở kết nối, đọc file hoặc đăng ký một global hook.
    }

    private LegacyRuntimeSettings() {}

    static String currentRoute() {
        return ROUTE;
    }
}
```

Ta cần phân biệt các phần sau:

| Thành phần | Khi nào có hiệu lực? | Mockito `mockStatic(LegacyRuntimeSettings.class)` xử lý được gì? |
| --- | --- | --- |
| `static String currentRoute()` | Khi có lời gọi phương thức. | Có thể stub/verify lời gọi trong phạm vi static mock nếu class và runtime được hỗ trợ. |
| `static final String ROUTE` | Được gán một lần khi class khởi tạo. | Không thể dùng `mockStatic` để gán lại trường như đang stub một method. |
| `static { ... }` | JVM thực thi khi **class initialization** xảy ra. | **Không phải** một phương thức static bình thường để thay bằng `MockedStatic.when`. |
| `private LegacyRuntimeSettings()` | Constructor được gọi khi tạo instance (nếu có). | Không liên quan trực tiếp đến static mocking; constructor mocking là cơ chế riêng. |
| `System.getProperty(...)` | Lời gọi vào API hệ thống; tại đây nằm trong initializer. | Không nên mock `System` để né tác dụng phụ khởi tạo. Tiêm cấu hình qua một adapter là hướng bền hơn. |

**Điểm cốt lõi:** nếu `LegacyRuntimeSettings` đã khởi tạo và đọc giá trị `ROUTE = "STANDARD"`, một test sau đó thay property `demo.route` không làm trường `ROUTE` tự đọc lại. Ngay cả khi mock `currentRoute()` trong một khối `try`, điều đó chỉ **thay kết quả của lời gọi phương thức** trong phạm vi; nó không đổi giá trị của trường `ROUTE` hay hoàn tác việc initializer từng chạy.

Đừng nhầm tính năng “mock static method” với khả năng “mock quá trình JVM khởi tạo một class”.

### Vòng đời class trong JVM, ở mức cần biết cho test

```mermaid
flowchart LR
    A["Class loading<br/>Tìm và nạp định nghĩa class"] --> B["Linking<br/>Verify, prepare, resolve"]
    B --> C["Initialization<br/>Thực hiện static field init và static block"]
    C --> D["Gọi method thông thường"]
    D --> E["MockedStatic có thể chặn<br/>lời gọi method phù hợp trong phạm vi"]
```

JVM quyết định **khi nào class được initialization** dựa trên quy tắc sử dụng class (*active use*), không dựa vào việc test muốn trì hoãn. Một số thao tác instrumentation hoặc tạo mock có thể cần class đã được nạp/khởi tạo để Mockito làm việc. **Không thể dựa vào `mockStatic` để giữ initializer ở trạng thái chưa chạy**.

## 3. Vì sao static initializer là ranh giới đặc biệt?

Class initialization được JVM thực hiện theo những quy tắc và khóa đồng bộ riêng. Nó chỉ diễn ra thành công **một lần cho một class trong một class loader**. Không thể dùng `MockedStatic.when(...)` để chọn “nhánh” cho một khối:

```java
static {
    // Đây là khối khởi tạo class, không phải method API.
    // Không tồn tại cú pháp Mockito như:
    // mocked.when(SomeClass::<clinit>).thenReturn(...);
}
```

`<clinit>` là tên bytecode liên quan đến class initialization trong JVM, **không phải phương thức Java mà lambda của `MockedStatic.when` có thể gọi/verify**. Static initializer cũng có thể chạy **trước khi** test kịp thiết lập một stubbing có ý nghĩa.

### Ví dụ một initializer có thể làm hỏng ca test

```java
final class FragileBootstrap {
    static final String CONNECTION_MODE;

    static {
        if (Boolean.getBoolean("demo.fail.bootstrap")) {
            throw new IllegalStateException(
                    "Bootstrap configuration unavailable");
        }
        CONNECTION_MODE = System.getProperty(
                "demo.connection.mode", "LOCAL");
    }

    private FragileBootstrap() {}

    static String connectionMode() {
        return CONNECTION_MODE;
    }
}
```

Nếu property `demo.fail.bootstrap` đang là `true` lúc JVM khởi tạo class, initializer ném exception. Mockito **không thể cứu class** chỉ bằng cách định viết:

```java
// KHÔNG phải cách vô hiệu hóa lỗi static initializer:
try (MockedStatic<FragileBootstrap> bootstrap =
             Mockito.mockStatic(FragileBootstrap.class)) {
    bootstrap.when(FragileBootstrap::connectionMode)
             .thenReturn("TEST");
}
```

Đây là **phản ví dụ**; đoạn này không được bảo đảm chạy đến dòng `bootstrap.when(...)` nếu class không khởi tạo được. Đừng chạy nó trong cùng JVM/test suite chỉ để “thử”; khi class đã ở trạng thái khởi tạo lỗi, các test tiếp theo có thể không phục hồi được bằng đóng mock.

### Hiểu đúng hai kiểu lỗi JVM thường gặp

- **`ExceptionInInitializerError`:** một lỗi thuộc nhóm `Error` thường xuất hiện khi static initialization thất bại do exception trong initializer. Lần kích hoạt đầu tiên có thể báo lỗi này (hoặc một `Error` gốc phù hợp).
- **`NoClassDefFoundError: Could not initialize class ...`:** các lần dùng sau có thể gặp lỗi này vì JVM đã đánh dấu class tương ứng ở trạng thái initialization thất bại đối với class loader đó.
- **`MockitoException` hoặc lỗi instrumentation:** có thể xuất hiện khi Mockito không thể tạo static mock hoặc sửa bytecode của class. Đây là nhóm nguyên nhân khác; không nên quy mọi lỗi sang stubbing sai.

**Đóng `MockedStatic` không reset trạng thái khởi tạo JVM.** `close()` chấm dứt static mocking trên luồng hiện tại; nó không chạy lại `static { ... }`, không phục hồi một class initialization đã thất bại, và không rollback các tác dụng phụ của initializer.

## 4. Các lớp lõi JDK: vì sao không nên cố mock `System` và `Thread`?

Mockito static mocking thường dựa vào việc instrument bytecode để chặn một số lời gọi. Nhưng các class như `java.lang.System` và `java.lang.Thread` tham gia vào hoạt động nền tảng của JVM, framework và chính Mockito. Việc cố mock chúng có nguy cơ tạo **vòng lặp đệ quy vô hạn**, lỗi khởi tạo hoặc làm hỏng hạ tầng test.

Ví dụ **không nên viết**:

```java
// ANTI-PATTERN — đừng chạy ví dụ này để thử nghiệm:
// try (MockedStatic<System> system = Mockito.mockStatic(System.class)) {
//     system.when(System::currentTimeMillis).thenReturn(0L);
// }
```

Ở các cấu hình Mockito phổ biến, static mocking đối với `System` hoặc `Thread` có thể bị **từ chối có chủ đích** để tránh các vòng lặp nguy hiểm. Không nên tìm cách vượt rào bằng cách tăng quyền agent hoặc tự sửa class nền tảng. Một test yêu cầu can thiệp vào những lớp này thường phản ánh **điểm nối thiết kế chưa được cô lập**, không phải thiếu một tính năng Mockito.

| Đích muốn kiểm soát | Vì sao mock trực tiếp rủi ro? | Lựa chọn an toàn hơn |
| --- | --- | --- |
| `System.currentTimeMillis()` | Class lõi JVM; Mockito cũng cần hệ thống thời gian. | `Clock`, nguồn thời gian trừu tượng. |
| `System.getenv(...)` / `System.getProperty(...)` | Trạng thái cấu hình dùng chung của process; static initializer có thể đọc một lần. | `ConfigurationProvider`, snapshot cấu hình truyền vào constructor. |
| `Thread.currentThread()` / `Thread.sleep(...)` | Đụng hạ tầng luồng và scheduling, có thể phá framework. | Executor/`ScheduledExecutorService` điều khiển được; đồng bộ bằng future/completion signal. |
| `ClassLoader`, khởi tạo class, class agent | Có thể ảnh hưởng việc nạp/instrument chính Mockito. | Đặt logic khởi động sau một interface nhỏ; dùng integration test cho lifecycle thực. |
| `UUID.randomUUID()` | Giả lập trực tiếp một API tĩnh nền tảng khi có lựa chọn dễ hơn. | `Supplier<UUID>` hoặc `ReferenceIdGenerator`. |
| `Math` hoặc helper tĩnh thuần | Thay thế phép toán thật thường không tăng khả năng kiểm thử. | Chạy code thật và assert kết quả. |

Đây là **hướng dẫn lựa chọn thiết kế**, không phải danh sách tuyệt đối mọi JDK class Mockito có thể/không thể instrument trên mọi phiên bản. Mỗi mock maker/JVM có giới hạn riêng; cần xem thông báo lỗi và tài liệu đúng phiên bản khi gặp vấn đề.

## 5. Hạn chế từ mock maker, agent và môi trường chạy

`MockedStatic` không đơn thuần là một đối tượng `Proxy` Java thông thường. Mockito cần **mock maker** có khả năng điều khiển static method, thường thông qua **inline mock maker** và cơ chế instrumentation của JVM.

Những khác biệt cần nhận biết:

| Thành phần môi trường | Ảnh hưởng có thể gặp | Phản ứng phù hợp |
| --- | --- | --- |
| Mockito phiên bản cũ hoặc cấu hình `subclass mock maker` | Không hỗ trợ `mockStatic`. | Kiểm tra mock maker thực đang được sử dụng, tương thích phiên bản và runtime. |
| Mockito 5 trong môi trường JVM hỗ trợ | Inline mock maker thường là mặc định. | Không mặc định mọi cấu hình/custom plugin đều giống nhau. |
| JVM bị hạn chế Java agent/attach | Instrumentation có thể không khả dụng hoặc cần cấu hình khi khởi chạy. | Kiểm tra khuyến nghị theo phiên bản Mockito/Byte Buddy/JDK và chính sách môi trường. |
| Java module/access restriction | Một số class/method có thể khó instrument hoặc không thể truy cập như mong muốn. | Không vòng qua hạn chế JVM bằng hack class loader; cân nhắc adapter. |
| Android hoặc môi trường runtime đặc biệt | Mock maker/inline instrumentation có thể khác JVM desktop/server. | Dùng công cụ/môi trường kiểm thử tương thích hoặc thay thiết kế. |
| Native method, class đặc biệt, bootstrap class | Không có bảo đảm static mocking hoạt động hoặc có ý nghĩa. | Tránh mock API hệ thống; kiểm thử qua boundary riêng. |

Không nên cố “sửa nhanh” lỗi instrumentation bằng cách thay một static mock lỗi bằng **một static mock sâu hơn** lên class JVM dùng cho instrumentation. Điều đó thường làm vấn đề khó chẩn đoán hơn.

### Một số dấu hiệu cần tách biệt

- **“The used MockMaker does not support the creation of static mocks”**: xem mock maker và phiên bản Mockito.
- **“Could not initialize class ...”**: kiểm tra static initialization và class loader trước, đừng chỉ sửa matcher.
- **Agent attach warning/lỗi khởi động agent**: kiểm tra môi trường JDK, runtime flags và hướng dẫn Mockito tương ứng.
- **“Static mocking is already registered in the current thread”**: có thể đã mở scope cùng class mà chưa đóng hoặc tạo scope lồng nhau không hợp lệ.

Trong thực hành, các câu thông báo có thể khác nhau giữa các phiên bản; quan trọng là đọc **nguyên nhân gốc** (root cause) và phân loại vấn đề thành khởi tạo class, instrumentation, vòng đời scope hay logic test.

## 6. Quản lý phạm vi đúng giúp tránh rò rỉ, nhưng không giải quyết static initializer

Với một class ứng dụng có phương thức static đủ đơn giản để mock an toàn, dùng `try-with-resources` để quản lý `MockedStatic`:

```java
import org.mockito.MockedStatic;
import static org.mockito.Mockito.mockStatic;

try (MockedStatic<LegacyReferenceIds> ids =
             mockStatic(LegacyReferenceIds.class)) {
    ids.when(LegacyReferenceIds::newReference)
       .thenReturn("REF-TEST");

    // Chạy SUT và verify trong phạm vi này.
}
// ids.close() được Java gọi khi rời khối try.
```

Khác biệt giữa vòng đời **mock** và **class**:

| Sự kiện | Điều gì được thay đổi? | Có phục hồi khi `close()` không? |
| --- | --- | --- |
| Mở `MockedStatic` | Kích hoạt chặn lời gọi static của class mục tiêu trên luồng mở scope. | **Có:** phạm vi mocking kết thúc. |
| `mocked.when(...).thenReturn(...)` | Định nghĩa phản hồi cho lời gọi static khớp. | **Có:** stubbing thuộc scope đó không còn hiệu lực sau khi đóng. |
| `static { ... }` khởi tạo field/tài nguyên | Thay đổi trạng thái JVM/class hoặc hệ thống bên ngoài. | **Không:** không được hoàn tác bằng `MockedStatic.close()`. |
| `System.setProperty(...)` trong test | Thay đổi cấu hình dùng chung toàn JVM. | **Không:** phải tự phục hồi nếu đã thay đổi, và vẫn có rủi ro song song. |
| Một static mock được mở trên luồng A | Điều khiển các lời gọi static tương ứng của **luồng A**. | Đóng trên A chấm dứt phạm vi A; không truyền scope tùy tiện sang luồng khác. |

`MockedStatic` là tài nguyên có phạm vi **theo luồng**. Nếu code SUT gửi công việc sang `CompletableFuture.supplyAsync(...)` trên worker thread, static mock mở trên luồng JUnit **không tự áp dụng** cho worker. Ngủ bằng `Thread.sleep(...)` không chữa được lỗi scope theo luồng. Với nghiệp vụ bất đồng bộ, hãy tiêm một dependency để cả các luồng cùng sử dụng được contract đã kiểm soát.

**Nhớ rằng:** `mocked.verifyNoInteractions()` chỉ nói rằng Mockito chưa thấy lời gọi **static method** thuộc phạm vi; nó **không chứng minh static initializer không chạy**, cũng không đo tác dụng phụ ngoài phạm vi Mockito.

## 7. Ví dụ có kiểm soát: mock một static helper của ứng dụng, không mock JVM

Mặc dù bài này tập trung vào **giới hạn**, một ví dụ hợp lệ giúp phân biệt *khi nào static mocking vẫn có ích*. Giả sử code cũ tự gọi class sinh mã tham chiếu của ứng dụng.

Các kiểu Java 17 dưới đây có thể đặt vào file riêng cùng package:

```java
import java.util.UUID;

final class LegacyReferenceIds {
    private LegacyReferenceIds() {}

    static String newReference() {
        return "REF-" + UUID.randomUUID();
    }
}

interface PaymentPort {
    void reserve(String reference, long amountVnd);
}

final class LegacyPaymentService {
    private final PaymentPort payments;

    LegacyPaymentService(PaymentPort payments) {
        this.payments = payments;
    }

    String submit(long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        String reference = LegacyReferenceIds.newReference();
        payments.reserve(reference, amountVnd);
        return reference;
    }
}
```

**SUT** là `LegacyPaymentService` thật; `PaymentPort` là interface có thể mock; `LegacyReferenceIds.newReference()` là điểm nối static khó thay ngay.

### Một lớp JUnit 5 + Mockito minh họa phạm vi an toàn

Giả sử dự án có `mockito-core` hỗ trợ inline static mocking, JUnit Jupiter và `mockito-junit-jupiter`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class LegacyPaymentServiceTest {
    @Mock PaymentPort payments;

    @Test
    void controlsApplicationStaticHelperWithinOneScope() {
        LegacyPaymentService sut = new LegacyPaymentService(payments);

        try (MockedStatic<LegacyReferenceIds> ids =
                     mockStatic(LegacyReferenceIds.class)) {
            ids.when(LegacyReferenceIds::newReference)
               .thenReturn("REF-TEST-001");

            String actual = sut.submit(250_000L);

            assertEquals("REF-TEST-001", actual);
            verify(payments).reserve("REF-TEST-001", 250_000L);
            ids.verify(LegacyReferenceIds::newReference);
        }

        // Ra khỏi khối try: static method thật hoạt động trở lại.
        assertTrue(LegacyReferenceIds.newReference().startsWith("REF-"));
    }

    @Test
    void validationRejectsInputBeforeAnyStaticInvocation() {
        LegacyPaymentService sut = new LegacyPaymentService(payments);

        try (MockedStatic<LegacyReferenceIds> ids =
                     mockStatic(LegacyReferenceIds.class)) {
            assertThrows(IllegalArgumentException.class,
                    () -> sut.submit(0L));

            // Không gọi phương thức static hay cổng thanh toán.
            ids.verifyNoInteractions();
            verifyNoInteractions(payments);
        }
    }
}
```

**Điều test bảo vệ:** với đầu vào hợp lệ, SUT gửi đúng mã tham chiếu và đúng số tiền tới cổng thanh toán; với đầu vào sai, không gọi helper/cổng I/O. Test **không thay** `System`, `Thread` hay `UUID`. Nó chỉ dùng một static mock ngắn trên helper của ứng dụng.

Đồng thời, test này **không nói gì về việc static initializer phức tạp của một class khác có thể bị bỏ qua**. Mã `LegacyReferenceIds` cố ý không chứa khối static làm I/O, vì static mocking không được thiết kế để khống chế bootstrap nguy hiểm.

## 8. Phương án bền hơn cho thời gian: tiêm `Clock` thay vì mock `System`

Nếu logic cần “thời gian hiện tại”, có thể dùng `java.time.Clock` — một đối tượng bình thường, test có thể cấp một đồng hồ cố định mà không mock bất cứ class lõi nào.

```java
import java.time.Clock;
import java.time.Instant;

record TimedReceipt(String reference, Instant createdAt) {}

final class ReceiptService {
    private final Clock clock;

    ReceiptService(Clock clock) {
        this.clock = clock;
    }

    TimedReceipt create(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Reference is required");
        }
        return new TimedReceipt(reference, Instant.now(clock));
    }
}
```

Test độc lập:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReceiptServiceTest {
    @Test
    void usesControlledClockWithoutMockingSystem() {
        Instant fixed = Instant.parse("2026-09-15T08:30:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
        ReceiptService sut = new ReceiptService(clock);

        TimedReceipt actual = sut.create("REF-123");

        assertEquals(new TimedReceipt("REF-123", fixed), actual);
    }
}
```

**Vì sao tốt hơn?** Không cần `Mockito.mockStatic(System.class)` hay `mockStatic(Instant.class)`; dữ liệu thời gian là một dependency công khai và chạy ổn định trên bất kỳ luồng nào được cấp cùng clock. Test không phụ thuộc thời gian thực, tốc độ CPU hoặc thứ tự thực thi.

Dùng `Clock.systemUTC()` trong cấu hình production; dùng `Clock.fixed(...)` hoặc `Clock.offset(...)` trong test tùy mục đích. Nếu sản phẩm cần **thời gian đơn điệu** để đo thời lượng thay vì thời điểm trên đồng hồ tường, thiết kế một abstraction phù hợp với nguồn thời gian đơn điệu; đừng mặc định wall-clock luôn phù hợp.

## 9. Phương án bền hơn cho cấu hình và sinh mã

Static initialization thường có vấn đề vì **đọc cấu hình môi trường quá sớm**. Hãy chuyển việc đọc cấu hình ra khỏi initializer của domain service.

### 9.1. Configuration provider thay vì field static bị đóng băng

Thay vì:

```java
final class LegacyConfig {
    static final String ENDPOINT =
            System.getProperty("app.payment.endpoint", "http://localhost");

    private LegacyConfig() {}
}
```

ta có thể tạo adapter:

```java
interface PaymentConfiguration {
    String endpoint();
}

final class SystemPropertyPaymentConfiguration
        implements PaymentConfiguration {

    @Override
    public String endpoint() {
        return System.getProperty(
                "app.payment.endpoint", "http://localhost");
    }
}

final class PaymentConnector {
    private final PaymentConfiguration config;

    PaymentConnector(PaymentConfiguration config) {
        this.config = config;
    }

    String targetEndpoint() {
        return config.endpoint();
    }
}
```

Test tạo một fake nhỏ hoặc mock interface:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PaymentConfiguration config = mock(PaymentConfiguration.class);
when(config.endpoint()).thenReturn("http://example.test");

PaymentConnector sut = new PaymentConnector(config);
assertEquals("http://example.test", sut.targetEndpoint());
```

Đây là **trích đoạn nằm trong phương thức test**. Ứng dụng production có thể tạo `SystemPropertyPaymentConfiguration` một lần ở **composition root** và cấp cho đối tượng nghiệp vụ; test cấp giá trị phù hợp mà không đổi `System.setProperty(...)` dùng chung giữa các test.

Nếu cấu hình phải là snapshot bất biến, tạo một record cấu hình và truyền vào constructor còn rõ hơn. Cách nào tốt hơn phụ thuộc yêu cầu reload cấu hình của hệ thống.

### 9.2. Nguồn sinh mã thay vì mock `UUID.randomUUID()`

```java
interface ReferenceIdSource {
    String nextReference();
}

final class UuidReferenceIdSource implements ReferenceIdSource {
    @Override
    public String nextReference() {
        return "REF-" + java.util.UUID.randomUUID();
    }
}

final class PaymentService {
    private final ReferenceIdSource references;
    private final PaymentPort payments;

    PaymentService(ReferenceIdSource references, PaymentPort payments) {
        this.references = references;
        this.payments = payments;
    }

    String submit(long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        String ref = references.nextReference();
        payments.reserve(ref, amountVnd);
        return ref;
    }
}
```

Test với stub và verification có ý nghĩa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

ReferenceIdSource references = mock(ReferenceIdSource.class);
PaymentPort payments = mock(PaymentPort.class);

when(references.nextReference()).thenReturn("REF-TEST");
PaymentService sut = new PaymentService(references, payments);

assertEquals("REF-TEST", sut.submit(250_000L));
verify(payments).reserve("REF-TEST", 250_000L);
```

Vì cổng sinh mã là interface thường, test không cần inline instrumentation hay `MockedStatic`. Cùng ý tưởng này áp dụng cho `Supplier<UUID>` nếu codebase chuộng functional interface gọn.

**Phân biệt vai trò:** record như `TimedReceipt` là dữ liệu thật, `Clock.fixed` là phụ thuộc thật có hành vi xác định, `ReferenceIdSource` là port được stub, còn `PaymentPort` là mock được verify. Không cần dùng spy hay ArgumentCaptor khi so sánh trực tiếp đã đủ.

## 10. Static mocking và constructor mocking không thay thế class initialization

Trong mã kế thừa, có lúc SUT gọi trực tiếp `new LegacyClient(...)`. Mockito có `mockConstruction(...)` cùng giao diện phạm vi `MockedConstruction<T>`. Công cụ này khác static mocking:

| Vấn đề | Công cụ có thể hữu ích | Giới hạn cần nhớ |
| --- | --- | --- |
| SUT gọi `LegacyIds.next()` | `MockedStatic<LegacyIds>` | Không vô hiệu hóa `static { ... }` của class. |
| SUT gọi `new LegacyClient(...)` | `MockedConstruction<LegacyClient>` | Không ngăn class initialization; constructor interception vẫn phụ thuộc mock maker/JVM. |
| Class tự đọc cấu hình ở `static final FIELD` | Refactor sang configuration adapter | Mock method không thay đổi trực tiếp giá trị field hay initializer. |
| SUT gọi `System.currentTimeMillis()` | Inject `Clock` | Mock static class `System` không phải giải pháp phù hợp. |
| SUT khởi tạo singleton toàn cục trong static block | Tách khởi tạo vào lifecycle/instance dependency | Mockito scope không reset singleton và tài nguyên thật đã tạo. |

Để phân biệt, một ví dụ cú pháp **mang tính minh họa**, không phải file Java độc lập:

```java
// Giả sử LegacyClient là class tự tạo khi SUT gọi new LegacyClient().
try (MockedConstruction<LegacyClient> construction =
             Mockito.mockConstruction(LegacyClient.class)) {
    // Chạy SUT trong scope; các construction được hỗ trợ
    // có thể được thay bằng mock instance.
    // construction.constructed() cho biết những mock đã tạo.
}
```

Dù constructor được can thiệp, **class có thể đã khởi tạo trước đó**, và những tác dụng phụ trong `static { ... }` không được hủy. Nếu constructor tự mở socket, hãy ưu tiên đưa việc tạo client vào một factory có thể inject, thay vì tích lũy nhiều kiểu instrumentation khó theo dõi.

## 11. Thứ tự khởi tạo và test song song: cạm bẫy thật sự

Một test có thể pass khi chạy riêng nhưng fail trong suite lớn vì class initialization và trạng thái toàn cục có bản chất **phụ thuộc thứ tự**:

- **Test A** nạp `LegacyConfig` và static initializer đọc property. **Test B** đổi property rồi kỳ vọng class đọc lại; kết quả khác vì class đã initialized.
- **Test A** làm initializer thất bại. **Test B** trong cùng class loader nhận `NoClassDefFoundError` dù đã sửa property.
- Hai test cùng gọi `System.setProperty` rồi khôi phục ở `finally` nhưng chạy **song song**; giữa thời điểm sửa/đọc có thể race.
- Một test không đóng `MockedStatic`; test khác trên **cùng luồng** gặp static mocking đã đăng ký, hoặc nhận phản hồi giả ngoài dự định.
- Một test mở static mock trên luồng chính; SUT tính toán trên executor khác nên không nhận stub.
- Mock một class nền tảng khiến chính engine/mock maker lệch hành vi, có thể dẫn đến lỗi không liên quan bề ngoài với code nghiệp vụ.

Cách xử lý tốt nhất thường là **loại bỏ trạng thái toàn cục khỏi SUT**, thay vì cố làm mọi test chạy đúng một thứ tự. Trong các trường hợp cần test chính bootstrap JVM, nên dùng **integration test với tiến trình JVM riêng hoặc class loader được kiểm soát đúng cách**, thay vì một unit test cố reset class initialization trên cùng class loader.

### Khi phải kiểm tra cấu hình toàn cục

Nếu chưa thể refactor, hãy cô lập những ca liên quan cấu hình toàn cục, không chạy chúng tùy tiện song song, lưu trạng thái cũ và khôi phục trong `finally`. Tuy nhiên, thao tác này **không làm class static đã initialized chạy lại**, và `finally` cũng không bảo vệ khỏi race với test khác đồng thời. Đây là biện pháp giảm thiểu tạm thời, không thay thế injection.

## 12. Quy trình chẩn đoán khi `mockStatic` không hoạt động

Hãy xác định lỗi ở đúng lớp trừu tượng trước khi thay đổi code test:

| Triệu chứng | Cần nghi ngờ | Hướng kiểm tra |
| --- | --- | --- |
| Tạo static mock thất bại trước `when` | Class initialization lỗi, runtime instrumentation không hỗ trợ, hoặc class hệ thống bị cấm. | Đọc root cause; xác định initializer có side effect không. |
| Lần đầu `ExceptionInInitializerError`, sau đó `NoClassDefFoundError` | JVM đã đánh dấu class lỗi trong class loader. | Sửa bootstrap; chạy lại trong JVM/class loader mới để xác minh, không kỳ vọng `close` reset. |
| Lỗi “mock maker does not support static mocks” | Chọn sai mock maker hoặc phiên bản. | Kiểm tra cấu hình Mockito/JVM theo phiên bản đang dùng. |
| Mockito từ chối `System` hoặc `Thread` | Class nền tảng nguy hiểm cho instrumentation. | Thay bằng `Clock`/executor/provider thay vì cố vượt cơ chế bảo vệ. |
| Stub có tác dụng ở test thread nhưng không ở worker | Static mocking theo luồng. | Inject dependency hoặc kiểm soát executor. |
| Lỗi “already registered in current thread” | Một static mock của cùng class còn mở trên luồng đó. | Kiểm tra `try-with-resources`/fixture; đóng scope trước khi mở mới. |
| Method trả giá trị mặc định dù chỉ mock một method | Static mock có thể tác động các static method khác của cùng class. | Giới hạn phạm vi; stub đủ hành vi hoặc tách class/port. |
| Test xanh khi chạy riêng, đỏ trong suite | Static state, class initialization, property/process global, scope rò rỉ. | Loại bỏ global state; điều tra thứ tự nạp class và chạy song song. |

**Đừng sửa test bằng cách mock thêm ngày càng nhiều lớp nền tảng.** Cách đó thường làm mất ranh giới giữa test double và hạ tầng JVM.

## 13. Checklist trước khi chọn static mocking

Trước một ca test, hãy trả lời:

1. **Đây là lời gọi static method của ứng dụng, hay tác dụng phụ trong initializer?** Nếu là initializer, `MockedStatic` không giải quyết gốc.
2. **Class có thuộc lõi JVM/Mockito/Thread/ClassLoader không?** Nếu có, tránh mock và tìm ranh giới instance.
3. **Có thể cấp `Clock`, `Supplier`, interface port, cấu hình qua constructor không?** Nếu có, thường nên làm vậy.
4. **Phạm vi static mock có ngắn và được đóng chắc chắn không?** Ưu tiên `try-with-resources` trong đúng phương thức test.
5. **Lời gọi xảy ra trên cùng luồng mở static mock không?** Với async, kiểm tra executor và cách chuyển dependency.
6. **Method khác trong cùng class có bị ảnh hưởng bởi default answer không?** Đừng giả định chỉ một method bị thay.
7. **Test đang bảo vệ hợp đồng hay mọi chi tiết triển khai?** Chỉ verify tương tác có ý nghĩa như đúng khoản tiền, đúng mã tham chiếu, chặn gửi sự kiện khi thất bại.
8. **Nếu static initialization thất bại, suite có bị “đầu độc” không?** Đừng cố tái sử dụng class lỗi trong cùng class loader.
9. **Phiên bản Mockito/JDK/mock maker có hỗ trợ môi trường này không?** Kiểm tra cấu hình và thông báo lỗi.
10. **Có cần integration test thay vì unit test không?** Bootstrap, class loader và Java agent thường là chủ đề kiểm thử hệ thống ở phạm vi riêng.

## 14. Tự kiểm tra

**Câu 1.** `mockStatic(LegacyConfig.class)` rồi stub `LegacyConfig.currentRoute()` có làm Java chạy lại `static { ROUTE = ... }` với property mới không?

**Gợi ý:** Không. Class initialization diễn ra theo quy tắc JVM, thông thường một lần thành công trên mỗi class/class loader. Mockito có thể thay lời gọi method trong scope, không gán lại field hay chạy lại initializer.

**Câu 2.** Vì sao không nên tạo `MockedStatic<System>` để điều khiển `System.currentTimeMillis()`?

**Gợi ý:** `System` là class lõi JVM; Mockito có thể từ chối static mocking để tránh vòng lặp nguy hiểm. Dùng `Clock.fixed(...)` hoặc abstraction thời gian thay thế.

**Câu 3.** Một initializer ném `IllegalStateException` khi lần đầu được chạy. Sau đó cùng class loader báo `NoClassDefFoundError`. Gọi `MockedStatic.close()` có giải quyết không?

**Gợi ý:** Không. Việc đóng mock không reset class initialization lỗi. Phải sửa điều kiện bootstrap và kiểm thử trong môi trường/class loader mới thích hợp.

**Câu 4.** Static mock tạo trên luồng A, SUT chạy `CompletableFuture.supplyAsync(...)` trên B và gọi static method bên trong. Có mặc định nhận stub trên A không?

**Đáp án:** Không. Static mocking của Mockito theo luồng; tốt hơn là cấp provider qua constructor hoặc kiểm soát đồng bộ/executor.

**Câu 5.** `ids.verifyNoInteractions()` pass. Điều này có chứng minh static initializer của class đó không chạy không?

**Đáp án:** Không. Nó xác minh tương tác static method trong phạm vi Mockito, không đo hay chặn khối khởi tạo JVM.

**Câu 6.** `mockConstruction(LegacyClient.class)` có bỏ qua chắc chắn `static { ... }` của `LegacyClient` không?

**Đáp án:** Không. Constructor mocking là cơ chế can thiệp lúc tạo instance, không phải cách vô hiệu hóa class initialization.

**Câu 7.** Test cần thời gian ngày 15/09/2026 lúc 08:30 UTC để tạo biên lai. Viết cách kiểm soát thời gian không mock class hệ thống.

**Gợi ý:**

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-09-15T08:30:00Z"),
        ZoneOffset.UTC);
ReceiptService sut = new ReceiptService(clock);
```

**Câu 8.** Hai test chạy song song, cùng thay `System.setProperty("demo.route", ...)` rồi khôi phục trong `finally`. Điều gì vẫn có thể sai?

**Đáp án:** Có thể race vì property dùng chung toàn process; một test đọc giá trị do test kia viết. Ngoài ra, class static đã initialized trước đó không tự đọc lại property.

**Câu 9.** Có thể dùng Mockito mock `PaymentPort` nhưng không mock `LegacyReferenceIds` nếu đã inject `ReferenceIdSource` không?

**Đáp án:** Có. SUT nhận `ReferenceIdSource` như một collaborator bình thường, giúp test dễ stub và loại bỏ nhu cầu instrument static helper.

**Câu 10.** Test cần bảo vệ điều gì thay vì kiểm tra mọi lời gọi helper?

**Đáp án:** Kết quả trả về, ngoại lệ đúng và tương tác nghiệp vụ quan trọng: ví dụ đúng mã tham chiếu, đúng khoản tiền gửi sang payment gateway, không gọi gateway khi dữ liệu bị từ chối. Đây là mục tiêu của kiểm thử tương tác vừa đủ.

## Ghi nhớ

**`MockedStatic` can thiệp vào các lời gọi static method phù hợp trong phạm vi được quản lý, không biến Mockito thành công cụ điều khiển toàn bộ JVM.** Nó không vô hiệu hóa `static { ... }`, không reset class initialization lỗi hay giá trị static đã gán, không tự mock an toàn các class nền tảng như `System`/`Thread`, và không truyền phạm vi theo luồng sang executor khác. Hãy dùng static mocking ngắn hạn với `try-with-resources` cho điểm nối ứng dụng khó sửa; với thời gian, cấu hình, định danh và I/O, ưu tiên **`Clock`, provider, fake và dependency injection**, rồi assert kết quả/verify tương tác nghiệp vụ thay vì các chi tiết triển khai.
