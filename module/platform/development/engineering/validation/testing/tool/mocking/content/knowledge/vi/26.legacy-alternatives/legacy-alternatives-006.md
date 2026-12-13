# Nhận diện bài kiểm thử phụ thuộc private, static hoặc khởi tạo đặc biệt

## 1. Vì sao một số unit test trong mã cũ rất khó cô lập?

Khi kiểm thử Java bằng JUnit và Mockito, cách dễ bảo trì nhất thường là tạo **service thật** rồi truyền vào các test double cho dependency bên ngoài:

~~~java
ReceiptService service =
    new ReceiptService(clock, remoteStatusPort);

when(remoteStatusPort.fetch("ORD-1"))
    .thenReturn("PAID");

Receipt receipt = service.issue("ORD-1");

assertEquals("PAID", receipt.status());
verify(remoteStatusPort).fetch("ORD-1");
~~~

Thế nhưng một hệ thống cũ có thể không có những điểm truyền dependency rõ ràng. Service tự lấy thời gian qua phương thức `static`, tự tạo HTTP client bằng `new`, giữ singleton trong biến `static`, gọi logic bên trong phương thức `private` hoặc khởi tạo trạng thái ngay khi class được nạp. Khi ấy, test thông thường không biết **thay đối tượng nào, thay vào lúc nào và quan sát kết quả ở đâu**.

Ví dụ:

~~~java
final class LegacyReceiptService {
    Receipt issue(String reference) {
        String key = buildKey(reference, LegacyClock.todayUtc());
        LegacyRemoteClient client =
            new LegacyRemoteClient(System.getenv("REMOTE_URL"));
        return new Receipt(key, client.fetch(reference));
    }

    private String buildKey(String reference, String day) {
        return reference.trim() + "@" + day;
    }
}
~~~

Ở đây có nhiều **đường phụ thuộc bị ẩn**:

- `buildKey(...)` là phương thức `private`: test không thể gọi trực tiếp theo giao diện công khai.
- `LegacyClock.todayUtc()` là lời gọi `static` có kết quả thay đổi theo thời gian.
- `System.getenv(...)` đọc cấu hình từ trạng thái của tiến trình.
- `new LegacyRemoteClient(...)` tạo dependency ngay bên trong phương thức; test không thể đơn giản truyền một mock vào constructor của `LegacyReceiptService`.

Nhưng **không phải cứ xuất hiện `private`, `static` hay `new` là phải dùng công cụ mocking đặc biệt**. Vấn đề chính là **một hành vi không xác định hoặc tác động ngoài đang nằm ở ranh giới nào**, và test đang chứng minh hợp đồng công khai hay đang bị khóa vào chi tiết implementation.

Trong chương **Công cụ khác và mã cũ** thuộc module thực hành test double, Mockito và unit test Java, bài này hướng dẫn cách **nhận diện** các bài kiểm thử lệ thuộc phương thức private, static hoặc cơ chế khởi tạo đặc biệt; đánh giá rủi ro; chọn một cách cô lập vừa đủ; và xác định khi nào nên cải tiến thiết kế thay vì tiếp tục tăng độ phức tạp của test.

## 2. Nhận diện dấu hiệu qua mã nguồn và triệu chứng của test

Hãy bắt đầu từ các dấu hiệu quan sát được thay vì chọn thư viện trước.

| Dấu hiệu trong mã hoặc test | Vì sao đáng chú ý? | Hướng kiểm tra ban đầu |
| --- | --- | --- |
| `getDeclaredMethod(...)`, `setAccessible(true)`, `Method.invoke(...)` trong test | Test đang truy cập implementation `private`. | Có thể kiểm thử cùng hành vi qua public API không? |
| Test gọi các helper như `Whitebox.invokeMethod(...)` | Test có thể lệ thuộc vào tên, chữ ký và cấu trúc method nội bộ. | Xác định quy tắc nghiệp vụ cần bảo vệ, thử quan sát qua kết quả đầu ra. |
| Service gọi `LocalDate.now()`, `Instant.now()`, `UUID.randomUUID()` | Đầu ra không xác định giữa các lần chạy. | Có thể inject `Clock` hoặc nguồn sinh ID không? |
| Service gọi `LegacyConfig.get(...)`, singleton `getInstance()` hoặc registry `static` | Dependency nằm trong trạng thái toàn cục, có thể rò giữa test. | Xác định vòng đời và khả năng reset; tạo abstraction nếu có thể. |
| Trong method có `new HttpClient(...)`, `new FileReader(...)` | Test không thể thay dependency bằng constructor injection đơn giản. | Có thể bọc bằng factory/port và inject không? |
| Constructor mở socket, đọc file, truy cập DB | Chỉ tạo SUT đã tạo side effect hoặc làm test chậm. | Chuyển I/O ra khỏi constructor; phân chia khởi tạo và sử dụng. |
| Có `static { ... }` hoặc field `static final` được khởi tạo phức tạp | Class initialization xảy ra theo cơ chế JVM, khó can thiệp đúng thời điểm. | Xác định lúc class đã được nạp và trạng thái có chia sẻ toàn suite không. |
| Test cần `@PrepareForTest`, custom runner/classloader | Test đang can thiệp bytecode hoặc cách nạp class ở mức sâu. | Ghi nhận rủi ro tương thích và lập kế hoạch chuyển dần sang seam rõ ràng. |
| Test chỉ pass khi chạy riêng, fail khi chạy cả suite | Có thể có static state, singleton, cache hoặc thứ tự khởi tạo bị chia sẻ. | Kiểm tra nguồn state và tính độc lập của từng test. |
| `Wanted but not invoked` dù đã tạo mock | Service có thể đã tự `new` dependency khác, không dùng mock của test. | Kiểm tra object graph: instance nào thực sự nhận lời gọi? |

Một dấu hiệu riêng lẻ **chưa kết luận test sai**. Nó chỉ cho biết cần đặt thêm câu hỏi về ranh giới kiểm thử và độ ổn định của fixture.

## 3. Phân biệt dependency khó kiểm thử với code Java hoàn toàn bình thường

Một số mã dùng `private`, `static` hoặc `new` nhưng **không tạo rào cản kiểm thử**.

| Đoạn mã | Có cần mock đặc biệt? | Lý do |
| --- | --- | --- |
| `Math.max(a, b)`, `Integer.parseInt(s)` | Thường **không**. | Hàm thuần, không chạm trạng thái ngoài. |
| `private BigDecimal calculateTotal(...)` | Thường **không**. | Có thể kiểm tra qua hàm public gọi nó, nếu hành vi quan sát được. |
| `new Money(100_000L, "VND")` | Thường **không**. | Tạo value object trong bộ nhớ, không có I/O. |
| `LocalDate.now()` | Cần **kiểm soát thời gian** nếu kết quả ảnh hưởng assertion. | Test phụ thuộc ngày thực của máy. |
| `new LegacyHttpClient(endpoint)` ngay trong service | Có thể cần seam/mocking constructor. | Dependency bị tạo ẩn; dễ phát sinh I/O. |
| `static final int MAX_RETRY = 3` | Không cần mock bản thân constant. | Constant là dữ liệu cấu hình compile-time, không phải cổng I/O. |
| `static final Client CLIENT = createNetworkClient()` | Đáng kiểm tra. | Class loading có thể khởi tạo kết nối và state dùng chung. |

Quy tắc thực hành: **chỉ cô lập dependency có nguồn bất định hoặc side effect** như đồng hồ, random, network, filesystem, database, process environment. Đừng mock các phép toán thuần chỉ vì chúng được đặt trong phương thức static hoặc private.

## 4. Nhận diện test phụ thuộc phương thức `private`

### 4.1. Dấu hiệu trong test

Trong một test legacy, bạn có thể thấy:

~~~java
Method method = LegacyReceiptService.class
    .getDeclaredMethod(
        "buildKey", String.class, String.class);
method.setAccessible(true);

String key = (String) method.invoke(
    service, " ORD-1 ", "2031-03-04");
assertEquals("ORD-1@2031-03-04", key);
~~~

Đây là **đoạn minh họa phản ánh mã cũ**, không thuộc file test hoàn chỉnh ở phần 8. Để biên dịch cần import reflection tương ứng, instance `service` và xử lý checked exceptions.

Test này có thể bắt được một lỗi tính toán, nhưng đang **khóa trực tiếp vào tên `buildKey`, modifier `private` và chữ ký method**. Chỉ cần refactor đổi tên, di chuyển helper sang class khác hoặc gộp hai method, test hỏng dù kết quả public `issue(...)` không thay đổi.

Ngoài ra, kể từ Java 9, **module encapsulation** có thể hạn chế reflective access và khiến `setAccessible(true)` thất bại trong một số cấu hình. Việc liên tục thêm JVM `--add-opens` chỉ để giữ khả năng gọi helper private là dấu hiệu nên đánh giá lại chiến lược test.

### 4.2. Nên test gì thay thế?

Hãy xác định **hợp đồng quan sát được**:

~~~text
Input:
    reference = " ORD-1 "
    date      = 2031-03-04
    trạng thái từ hệ ngoài = "PAID"

Output kỳ vọng:
    Receipt("ORD-1@2031-03-04", "PAID")
~~~

Ta không cần biết helper tên `buildKey` hay `formatInvoiceKey`. Nếu public method trả đúng `Receipt`, quy tắc trim và ghép ngày vẫn được kiểm tra.

Nếu helper private chứa một thuật toán phức tạp cần kiểm tra nhiều bộ dữ liệu mà public API không thể cung cấp dễ dàng, có thể **tách logic thuần** sang một class/package-level collaborator với hợp đồng rõ ràng, rồi test class đó trực tiếp. Không nhất thiết phải biến mọi private method thành public chỉ để phục vụ test.

### 4.3. Mockito có mock được private method trực tiếp không?

**Mockito thông thường không cung cấp cách stub/verify trực tiếp một phương thức `private` trên cùng object theo kiểu `when(spy.privateMethod())`.** Mocking một public method của spy cũng không chứng minh logic private bên dưới đã được thực thi đúng.

Một số công cụ legacy từng dựa vào bytecode manipulation, runner hoặc classloader để can thiệp sâu hơn. Đó có thể là giải pháp tạm thời cho mã chưa thể thay đổi, nhưng chi phí tương thích và bảo trì cao. Ưu tiên kiểm tra hành vi công khai hoặc tạo seam rõ ràng khi có thể.

## 5. Nhận diện phụ thuộc `static` và trạng thái toàn cục

### 5.1. Static thuần và static phụ thuộc môi trường

Hai biểu thức này có hình thức tương tự nhưng mức độ rủi ro khác nhau:

~~~java
String normalized = TextNormalizer.clean(reference);
String day = LegacyClock.todayUtc();
~~~

Nếu `TextNormalizer.clean(...)` chỉ gọi `trim` và xử lý chuỗi trong bộ nhớ, nó là hàm thuần có thể test trực tiếp hoặc qua service. Trong khi đó, `LegacyClock.todayUtc()` đọc ngày hệ thống; assertion sẽ lệ thuộc vào thời điểm chạy.

Các nguồn static thường cần phân tích kỹ:

- Thời gian: `Instant.now()`, `LocalDate.now()`, `System.currentTimeMillis()`.
- Random/ID: `UUID.randomUUID()` hoặc số ngẫu nhiên toàn cục.
- Cấu hình tiến trình: `System.getenv()`, `System.getProperty()`.
- Singleton/caches: `LegacyRegistry.getInstance()`, static map, static client.
- Logger/metrics/audit: static call có thể tạo side effect hoặc chạm singleton dùng chung.

Với các nguồn có thể inject, nên ưu tiên `Clock`, `Supplier<UUID>`, interface hoặc một configuration object. Khi chỉ được can thiệp trong test legacy ngắn hạn, Mockito có thể hỗ trợ **scoped static mocking**.

### 5.2. Scoped static mock

Ví dụ:

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {

    clock.when(LegacyClock::todayUtc)
        .thenReturn("2031-03-04");

    // Gọi service thật cần ngày được cố định.
    Receipt receipt = service.issue("ORD-1");

    assertEquals(
        "ORD-1@2031-03-04", receipt.referenceKey());
    clock.verify(LegacyClock::todayUtc);
}
~~~

Đoạn trên được rút gọn: service còn cần cô lập client được tạo bằng `new`; ví dụ hoàn chỉnh ở phần 8 xử lý cả hai dependency.

**Đặc điểm quan trọng:**

- `MockedStatic<T>` là scope controller, nên được đóng bằng `try-with-resources`.
- Trong cách dùng Mockito hiện đại, scoped static mocking gắn với **thread mở scope**; không được mặc định áp dụng cho worker thread khác.
- Một test khác không nên dựa vào static mock do test trước để lại.
- Scoped mocking một static method **không xóa tác động của class initializer đã chạy**, không biến static field mutable thành thread-safe và không thể xem là thay thế tổng quát cho mọi API JVM.

Tránh mock những static API nền tảng một cách rộng khắp: test dễ chạm cơ chế của JDK, framework hoặc Mockito/Byte Buddy. Chỉ mock một ranh giới ứng dụng được xác định rõ và ưu tiên thêm abstraction khi cải tiến code.

## 6. Nhận diện dependency bị tạo bằng `new`

### 6.1. Tại sao field `@Mock` không tự thay được object vừa `new`?

Giả sử test có:

~~~java
@Mock
LegacyRemoteClient remoteClient;
~~~

nhưng bên trong service lại viết:

~~~java
LegacyRemoteClient client =
    new LegacyRemoteClient(endpoint);
return client.fetch(reference);
~~~

Mock của test và object do `new` tạo là **hai instance khác nhau**. `@Mock` chỉ tạo một object do Mockito quản lý; nó không tự động chặn mọi câu lệnh `new LegacyRemoteClient(...)` trong JVM.

Tương tự, `@InjectMocks` có thể giúp inject mock vào **đối tượng service được tạo hoặc khởi tạo thông qua Mockito**, nhưng **không tự thay** những object mà service tiếp tục tự tạo bên trong method. Khi test báo `Wanted but not invoked`, hãy kiểm tra service thực sự gọi **instance nào**, đừng vội đổi matcher `eq(...)` thành `any()`.

### 6.2. Khi nào nên nghi ngờ constructor có tác động phụ?

Một constructor có thể:

- Mở kết nối mạng hoặc database.
- Đọc file, khởi tạo thread hoặc đăng ký listener.
- Đọc environment/system property, rồi giữ cấu hình trong field.
- Truy cập static registry hoặc tạo một singleton.
- Ném exception khi thiếu tài nguyên ngoài.

Những tác động này khiến **chỉ việc tạo service** đã đòi hỏi môi trường thật. Khi thấy test phải đặt biến môi trường, khởi động server hoặc sắp xếp thứ tự nạp class mới tạo được fixture, nên đặt câu hỏi liệu constructor có đang làm quá nhiều việc.

**Hướng thiết kế dài hạn:** constructor nhận dependency đã được tạo hoặc một factory rõ ràng; I/O diễn ra tại method có hợp đồng và lifecycle dễ quan sát.

### 6.3. Mock construction trong phạm vi hẹp

Mockito 5 có API `mockConstruction(...)` để thay các object được tạo bởi lời gọi constructor tương ứng **trong phạm vi có hiệu lực của scope**:

~~~java
try (MockedConstruction<LegacyRemoteClient> created =
         mockConstruction(
             LegacyRemoteClient.class,
             (mock, context) -> {
                 when(mock.fetch("ORD-1"))
                     .thenReturn("PAID");
             })) {

    Receipt result = service.issue("ORD-1");

    assertEquals("PAID", result.status());
    assertEquals(1, created.constructed().size());

    LegacyRemoteClient actualMock =
        created.constructed().get(0);
    verify(actualMock).fetch("ORD-1");
}
~~~

Đây là ví dụ rút gọn, còn phụ thuộc `LegacyClock` được kiểm soát ở phần test hoàn chỉnh. `context.arguments()` có thể dùng để xem đối số constructor; `constructed()` trả các mock đã tạo trong phạm vi scope, giúp verify **đúng instance thực tế được service sử dụng**.

**Giới hạn:** construction mocking không phải phép biến đổi mọi câu lệnh `new` trên tất cả thread hoặc mọi class JDK. Khả năng instrument còn tùy môi trường, phiên bản và giới hạn JVM. Ngoài scope, constructor lại được gọi theo implementation thông thường.

## 7. “Khởi tạo đặc biệt” có thể nằm ngoài cả `static` lẫn `new`

Mã legacy đôi khi sử dụng cách khởi tạo gây khó kiểm thử mà không lộ ra thành một constructor trực tiếp trong service.

| Cơ chế | Dấu hiệu | Rủi ro khi kiểm thử | Hướng xử lý |
| --- | --- | --- | --- |
| Static initializer | `static { ... }`, `static final CLIENT = createClient()` | Chạy theo vòng đời nạp class, có thể tác động ngoài trước khi test mở mock scope. | Chuyển I/O ra khỏi class initialization; inject holder/client. |
| Singleton | `GlobalRegistry.INSTANCE`, `getInstance()` | State dùng chung giữa nhiều test; khó reset chính xác. | Cung cấp instance per-test hoặc wrapper/injection. |
| Reflection factory | `Class.forName(...)`, `getDeclaredConstructor()` | Class loading, accessibility, constructor được chọn phụ thuộc cấu hình. | Tạo factory interface; kiểm thử loader/adapter riêng. |
| ServiceLoader/plugins | `ServiceLoader.load(...)` | Provider do classpath/module quyết định, test chạy khác CI. | Inject provider hoặc test integration cho plugin discovery. |
| Framework-managed lifecycle | JPA/Spring/DI proxy, `@PostConstruct`, lifecycle hook | `new Service(...)` không chạy proxy/transaction/interceptor thật. | Unit test logic riêng, context integration test cho wiring/lifecycle. |
| Resource/bootstrap | Embedded server, scheduler, file system watcher | Tạo fixture đã mở thread/file/socket; test khó cleanup. | Tách start/stop và dùng resource lifecycle rõ ràng. |
| Static mutable cache | `static Map<K,V> CACHE` | State rò qua suite và parallel test. | Tránh global mutable state, reset có kiểm soát hoặc inject cache. |

### Static initializer không giống static method

~~~java
final class LegacyBootstrap {
    static final RemoteConnector CONNECTOR = connectToServer();

    private static RemoteConnector connectToServer() {
        // Mã cũ có thể thực hiện I/O ngay khi class khởi tạo.
        throw new IllegalStateException(
            "Cần hạ tầng thật để khởi tạo");
    }
}
~~~

Đây là đoạn **minh họa vấn đề**, không thuộc file test chạy được ở phần sau. Nó cho thấy nếu class initialization thất bại, JVM có thể báo `ExceptionInInitializerError` và việc sử dụng class tiếp theo có thể bị ảnh hưởng. Một static mock được mở **sau khi class đã khởi tạo** không thể “quay ngược thời gian” để xóa side effect đã xảy ra.

Không nên coi `MockedStatic` hoặc `MockedConstruction` là cách sửa chung cho một `static { ... }` phức tạp. Thay đổi thiết kế để trì hoãn/di chuyển I/O thường có giá trị hơn.

## 8. Ví dụ tự chứa: nhận diện và cô lập hai dependency ẩn

Ví dụ sau cố ý đặt **phụ thuộc thời gian** và **khởi tạo client bằng `new`** trong một service cũ. Test không gọi trực tiếp phương thức `private`. Sau đó một phiên bản cải tiến dùng `Clock` và interface để minh họa cách loại bỏ seam ẩn.

### 8.1. Dependency và giới hạn môi trường

Ví dụ dùng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Dự án Maven có JUnit Platform/Surefire tương thích có thể khai báo các dependency kiểm thử minh họa:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Phiên bản ở đây là **ví dụ được ghim**, không phải khẳng định bản mới nhất. Các phiên bản Mockito 5 dùng mock maker hỗ trợ inline trong môi trường được hỗ trợ, nhưng một runtime JVM cụ thể vẫn có thể cần cấu hình agent/instrumentation phù hợp. **Không mặc định** rằng một codebase Mockito rất cũ có sẵn `mockStatic(...)` hay `mockConstruction(...)`.

### 8.2. File JUnit 5/Mockito hoàn chỉnh

Tạo `src/test/java/demo/LegacyTestSeamsTest.java`:

~~~java
package demo;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedConstruction;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class LegacyTestSeamsTest {

    private static final String ENDPOINT =
        "https://remote.example.invalid/api";

    record Receipt(String referenceKey, String status) {}

    // Static THUẦN: không có lý do phải mock.
    static final class TextNormalizer {
        static String clean(String raw) {
            return raw.trim();
        }
    }

    // Static PHỤ THUỘC thời gian: cần kiểm soát khi test.
    static final class LegacyClock {
        static String todayUtc() {
            return LocalDate.now(ZoneOffset.UTC).toString();
        }
    }

    // Phụ thuộc bị tạo ẩn bằng new trong service cũ.
    static class LegacyRemoteClient {
        private final String endpoint;

        LegacyRemoteClient(String endpoint) {
            if (endpoint == null || endpoint.isBlank()) {
                throw new IllegalArgumentException(
                    "Endpoint không hợp lệ");
            }
            this.endpoint = endpoint;
        }

        String fetch(String reference) {
            // Đại diện thao tác gọi dịch vụ ngoài.
            throw new IllegalStateException(
                "Không gọi client thật trong unit test");
        }
    }

    static final class LegacyReceiptService {

        Receipt issue(String reference) {
            if (reference == null || reference.isBlank()) {
                throw new IllegalArgumentException(
                    "Mã tham chiếu không hợp lệ");
            }

            String normalized = TextNormalizer.clean(reference);
            String key = buildKey(
                normalized, LegacyClock.todayUtc());

            LegacyRemoteClient client =
                new LegacyRemoteClient(ENDPOINT);
            String status = client.fetch(normalized);

            return new Receipt(key, status);
        }

        private String buildKey(String code, String day) {
            return code + "@" + day;
        }
    }

    interface RemoteStatusPort {
        String fetch(String normalizedReference);
    }

    // Phiên bản cải tiến: đưa ranh giới ra constructor.
    static final class RefactoredReceiptService {
        private final Clock clock;
        private final RemoteStatusPort remote;

        RefactoredReceiptService(
                Clock clock, RemoteStatusPort remote) {
            this.clock = clock;
            this.remote = remote;
        }

        Receipt issue(String reference) {
            if (reference == null || reference.isBlank()) {
                throw new IllegalArgumentException(
                    "Mã tham chiếu không hợp lệ");
            }

            String normalized = TextNormalizer.clean(reference);
            String key = normalized + "@"
                + LocalDate.now(clock);

            return new Receipt(key, remote.fetch(normalized));
        }
    }

    @Mock
    RemoteStatusPort remote;

    @Test
    void testsPrivateFormattingThroughPublicLegacyBehavior() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(
                     LegacyRemoteClient.class,
                     (mock, context) -> {
                         assertEquals(
                             List.of(ENDPOINT),
                             context.arguments());
                         when(mock.fetch("ORD-1"))
                             .thenReturn("PAID");
                     })) {

            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            Receipt actual = service.issue(" ORD-1 ");

            assertEquals(
                new Receipt("ORD-1@2031-03-04", "PAID"),
                actual);
            clock.verify(LegacyClock::todayUtc);

            assertEquals(1, created.constructed().size());
            verify(created.constructed().get(0))
                .fetch("ORD-1");
        }
    }

    @Test
    void invalidLegacyInputAvoidsStaticAndConstruction() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(LegacyRemoteClient.class)) {

            assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(" "));

            clock.verifyNoInteractions();
            assertTrue(created.constructed().isEmpty());
        }
    }

    @Test
    void constructionScopeCanObserveTwoNewInstances() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(
                     LegacyRemoteClient.class,
                     (mock, context) -> {
                         assertEquals(
                             List.of(ENDPOINT),
                             context.arguments());
                         when(mock.fetch(anyString()))
                             .thenAnswer(invocation ->
                                 "OK:" + invocation.getArgument(
                                     0, String.class));
                     })) {

            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            assertEquals(
                new Receipt("ORD-A@2031-03-04", "OK:ORD-A"),
                service.issue("ORD-A"));
            assertEquals(
                new Receipt("ORD-B@2031-03-04", "OK:ORD-B"),
                service.issue("ORD-B"));

            assertEquals(2, created.constructed().size());
            verify(created.constructed().get(0))
                .fetch("ORD-A");
            verify(created.constructed().get(1))
                .fetch("ORD-B");
        }
    }

    @Test
    void remoteFailureIsVisibleFromPublicLegacyMethod() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(
                     LegacyRemoteClient.class,
                     (mock, context) -> {
                         when(mock.fetch("ORD-FAIL"))
                             .thenThrow(
                                 new IllegalStateException(
                                     "remote unavailable"));
                     })) {

            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.issue("ORD-FAIL"));

            assertEquals(
                "remote unavailable", error.getMessage());
            assertEquals(1, created.constructed().size());
            verify(created.constructed().get(0))
                .fetch("ORD-FAIL");
        }
    }

    @Test
    void pureStaticNormalizerNeedsNoStaticMock() {
        assertEquals(
            "ORD-7",
            TextNormalizer.clean("  ORD-7  "));
        assertEquals(
            "",
            TextNormalizer.clean(" "));
    }

    @Test
    void refactoredServiceUsesFixedClockAndMockPort() {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2031-03-04T08:15:00Z"),
            ZoneOffset.UTC);
        RefactoredReceiptService service =
            new RefactoredReceiptService(fixedClock, remote);

        when(remote.fetch("ORD-9"))
            .thenReturn("PAID");

        Receipt result = service.issue(" ORD-9 ");

        assertEquals(
            new Receipt("ORD-9@2031-03-04", "PAID"),
            result);
        verify(remote).fetch("ORD-9");
    }

    @Test
    void refactoredValidationDoesNotCallDependency() {
        RefactoredReceiptService service =
            new RefactoredReceiptService(
                Clock.systemUTC(), remote);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" "));

        verifyNoInteractions(remote);
    }

    @Test
    void refactoredServicePropagatesRemoteError() {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2031-03-04T08:15:00Z"),
            ZoneOffset.UTC);
        RefactoredReceiptService service =
            new RefactoredReceiptService(fixedClock, remote);

        when(remote.fetch("ORD-10"))
            .thenThrow(new IllegalStateException(
                "remote rejected"));

        IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.issue("ORD-10"));

        assertEquals(
            "remote rejected", failure.getMessage());
        verify(remote).fetch("ORD-10");
    }
}
~~~

Ví dụ gồm **tám test**. Bốn test đầu giữ nguyên mã legacy nhưng thay `LegacyClock` và các object `LegacyRemoteClient` được tạo trong scope; test thứ năm chứng minh một static utility thuần không cần mock; ba test cuối sử dụng phiên bản service đã được cải tiến bằng `Clock` và interface.

Nếu dự án Maven có Surefire phù hợp, có thể chạy:

~~~powershell
mvn -Dtest=LegacyTestSeamsTest test
~~~

Kết quả **dự kiến** là `8 tests, 0 failures, 0 errors` với Java 17 và Mockito inline-capable phù hợp. Đây là dự kiến theo mã minh họa, **không phải kết quả build đã chạy** trong quá trình biên soạn.

## 9. Đọc hiểu các phép kiểm thử: đang bảo vệ điều gì?

### Test public behavior thay vì gọi private method

`testsPrivateFormattingThroughPublicLegacyBehavior` gọi:

~~~java
Receipt actual = service.issue(" ORD-1 ");

assertEquals(
    new Receipt("ORD-1@2031-03-04", "PAID"),
    actual);
~~~

Service đi qua `private buildKey(...)`, nhưng test chỉ assert hợp đồng đầu ra. Khi sau này thay `buildKey` bằng một class riêng hoặc gộp vào method khác, test vẫn còn ý nghĩa nếu dữ liệu trả ra không đổi.

Điểm mạnh là **test không phụ thuộc tên private method**. Điểm giới hạn là test chỉ bao phủ những nhánh private **được public API kích hoạt**; nếu có một nhánh tính toán hiếm chưa thể đi qua từ public API, cần thêm dữ liệu thử hoặc tách thuật toán thuần để test trực tiếp.

### Test về thứ tự khởi tạo có cần thiết không?

`constructionScopeCanObserveTwoNewInstances` xác nhận service legacy tạo hai client khi được gọi hai lần. Đây có thể hữu ích để mô tả hành vi hiện có, nhưng **đếm số lần gọi constructor không nhất thiết là hợp đồng nghiệp vụ**.

Nếu sau này service tái sử dụng một client thread-safe mà hành vi đầu ra không đổi, một assertion `constructed().size() == 2` có thể trở thành test dễ vỡ. Hãy giữ assertion đó chỉ khi việc tạo instance mới mỗi lần là **quy tắc cần bảo vệ** hoặc là một chỉ báo tạm thời trong quá trình hiện đại hóa.

### Test lỗi từ client không phải test lỗi mạng thật

`remoteFailureIsVisibleFromPublicLegacyMethod` stub `fetch(...)` ném exception và assert service truyền lỗi đúng như hợp đồng ví dụ. Nó **không** kiểm tra timeout thực, retry policy của HTTP client, TLS, DNS, socket hoặc serialization.

Để kiểm tra adapter thật, cần integration/contract test riêng. Mocking là cách cô lập nguồn lỗi để service xử lý nhánh đó một cách xác định, không phải bằng chứng external service sẽ hành xử như stub.

## 10. Các cách cải tiến ít xâm lấn đối với mã legacy

Không phải codebase nào cũng cho phép refactor toàn bộ ngay lập tức. Hãy chọn **mức can thiệp nhỏ nhất đủ để tạo ranh giới kiểm thử**.

| Tình huống | Cách tạm thời | Thiết kế hướng tới |
| --- | --- | --- |
| Cần cố định ngày do static clock | Scoped `MockedStatic<LegacyClock>`. | Inject `Clock`, dùng `Clock.fixed(...)` trong test. |
| Cần thay client do `new` tạo | Scoped `MockedConstruction<Client>`. | Inject `ClientFactory` hoặc một port/interface. |
| Private helper chứa logic thuần nhưng rất phức tạp | Test qua public API/characterization test. | Extract thành class/value object với hợp đồng riêng. |
| Singleton giữ connection/client | Wrapper singleton hoặc thay điểm truy cập nếu có seam. | Inject service/client có lifecycle được quản lý. |
| Constructor có I/O | Test qua seam được hỗ trợ nếu bắt buộc bảo trì. | Constructor chỉ lưu dependency; I/O trong method lifecycle riêng. |
| Static initializer khởi tạo resource | Test cấp process/integration có cleanup, hạn chế classloader tricks. | Chuyển khởi tạo sang provider/lazy factory. |
| Framework proxy/interceptor ảnh hưởng hành vi | Unit test logic lõi riêng. | Context integration test cho transaction/wiring. |
| Test cũ dùng PowerMock/runner đặc biệt | Giữ nguyên vùng test đang ổn định khi cần, ghi nhận rủi ro. | Chuyển dần sang JUnit Jupiter + Mockito hoặc inject seam rõ ràng. |

### 10.1. Inject `Clock` thay static clock

~~~java
final class DateKeyService {
    private final Clock clock;

    DateKeyService(Clock clock) {
        this.clock = clock;
    }

    String key(String reference) {
        return reference.trim() + "@"
            + LocalDate.now(clock);
    }
}
~~~

Trong test:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2031-03-04T10:00:00Z"),
    ZoneOffset.UTC);

DateKeyService service = new DateKeyService(fixed);
assertEquals("ORD-1@2031-03-04", service.key(" ORD-1 "));
~~~

Không cần static mocking và không phụ thuộc ngày chạy CI. `Clock` được truyền qua constructor nên mỗi test chủ động cung cấp nguồn thời gian của riêng mình.

### 10.2. Inject factory hoặc port thay `new` bên trong method

Nếu không thể đổi ngay cách giao tiếp với thư viện cũ, một factory là seam chuyển tiếp:

~~~java
interface RemoteClientFactory {
    LegacyRemoteClient create(String endpoint);
}

final class ServiceWithFactory {
    private final RemoteClientFactory factory;

    ServiceWithFactory(RemoteClientFactory factory) {
        this.factory = factory;
    }

    String load(String reference) {
        LegacyRemoteClient client =
            factory.create("https://remote.example.invalid/api");
        return client.fetch(reference);
    }
}
~~~

Đây là **đoạn minh họa kiến trúc**, cần định nghĩa `LegacyRemoteClient` tương ứng trong dự án. Test có thể stub `factory.create(...)` để trả client mock mà không cần intercept mọi constructor. Trong thiết kế cuối cùng, một **port** trừu tượng hóa hành vi `fetch` thường còn đơn giản hơn nếu caller không thật sự cần quản lý vòng đời client.

### 10.3. Tách logic private, không tự động tăng visibility

Giả sử phương thức private phải tính thuế, quy đổi tiền tệ hoặc kiểm tra nhiều quy tắc. Nếu chỉ có một đường public rất khó dựng đủ tình huống, có thể trích xuất một class như `TaxCalculator` hoặc `ReferenceKeyFormatter` nhận dữ liệu thuần và trả kết quả thuần.

Không cần chuyển helper `private` thành `public` chỉ để JUnit gọi được. Thay đổi visibility làm tăng bề mặt API và có thể khiến mã khác phụ thuộc vào một chi tiết vốn chỉ là implementation.

## 11. Công cụ legacy: đừng chọn can thiệp bytecode làm mặc định

Các dự án Java cũ có thể sử dụng **PowerMock/PowerMockito**, JMockit hoặc helper reflection để thay static method, constructor hoặc truy cập private behavior theo những cách không tương ứng với Mockito thuần.

Ví dụ, khi gặp `@RunWith(PowerMockRunner.class)`, `@PrepareForTest(...)`, `whenNew(...)` hoặc `Whitebox.invokeMethod(...)`, hãy nhận diện rằng test đang phụ thuộc một **cơ chế mở rộng khả năng mock/khởi tạo**. Những mã ấy có thể được xây dựng cho JUnit 4 và phiên bản Mockito/JDK cụ thể.

### Rủi ro cần ghi nhận

- **Runner và extension không tương đương:** `@RunWith(...)` là cơ chế JUnit 4; JUnit Jupiter sử dụng `@ExtendWith(...)`. Đổi import không bảo đảm công cụ cũ hoạt động.
- **Custom classloader và instrumentation:** can thiệp nạp class có thể xung đột với module system, agent, coverage hoặc framework.
- **JDK và Mockito upgrades:** code cũ có thể dùng API đã đổi hoặc mock maker không tương thích.
- **Static scope và shared state:** test có thể phải chạy tuần tự để tránh trạng thái toàn cục ảnh hưởng lẫn nhau.
- **Độ bền của test:** thay đổi chữ ký private method hay cách tạo object khiến test hỏng dù hợp đồng công khai không đổi.

Với Mockito hiện đại, **mocking static/constructor và một số class final** có thể thực hiện mà không cần PowerMock trong môi trường phù hợp. Điều đó **không có nghĩa mọi kỹ thuật của PowerMock đều có API thay thế một-một**, đặc biệt khi test cũ can thiệp static initialization, private methods hay cách nạp class.

Đừng khởi động một cuộc chuyển đổi thư viện chỉ vì tên công cụ cũ nghe “khó chịu”. Đầu tiên cần xác định **test đang bảo vệ yêu cầu gì**, môi trường CI nào đang chạy được và mức rủi ro khi thay đổi.

## 12. Một quy trình điều tra và hiện đại hóa có kiểm soát

### Bước 1: Viết lại hợp đồng public

Chọn một kịch bản có ý nghĩa: input, trạng thái phụ thuộc được mô phỏng, output, exception và side effect cần quan sát. Tránh bắt đầu từ “phải mock private method nào?” vì câu hỏi đó mặc định implementation là hợp đồng.

### Bước 2: Vẽ sơ đồ những phụ thuộc bị ẩn

~~~text
LegacyReceiptService.issue(...)
     |
     +-- TextNormalizer.clean(...)    -> static thuần
     |
     +-- LegacyClock.todayUtc()       -> phụ thuộc thời gian
     |
     +-- private buildKey(...)        -> logic nội bộ
     |
     +-- new LegacyRemoteClient(...)  -> khởi tạo dependency
                    |
                    +-- fetch(...)   -> I/O bên ngoài
~~~

Đánh dấu từng nút là **thuần**, **bất định**, **side effect**, **global state** hoặc **framework lifecycle**. Chỉ can thiệp những nút thật sự cần cô lập.

### Bước 3: Ưu tiên điểm thay thế sẵn có

Nếu service đã có constructor hoặc setter nhận interface, hãy dùng trực tiếp. Nếu ngày được lấy từ `Clock`, dùng `Clock.fixed`. Nếu client được cấp từ factory, mock factory/port. Đừng sử dụng scoped static hoặc construction mocking khi constructor injection thông thường đã đủ.

### Bước 4: Nếu chưa thể sửa production, khoanh phạm vi workaround

Sử dụng `try-with-resources` cho `MockedStatic`/`MockedConstruction`, tạo scope trong test liên quan, dùng đối số và kết quả cụ thể, đóng scope sau assertion. Tránh để mock tồn tại lâu hơn kịch bản; không dùng workaround như một registry toàn suite.

### Bước 5: Ghi test đặc trưng hành vi trước refactor

**Characterization test** ghi lại hành vi công khai hiện đang được hệ thống sử dụng, kể cả những hành vi không hoàn hảo nhưng quan trọng cho tương thích. Test không thay thế việc làm rõ yêu cầu; nó là mạng lưới cảnh báo khi ta thay implementation.

Ví dụ nên ghi: input có khoảng trắng, output được chuẩn hóa, ngày được ghép theo UTC, lỗi gateway được chuyển tiếp. Khi refactor, so sánh **đầu ra và side effect thuộc hợp đồng**, không yêu cầu số lần `new` hoặc tên private helper giữ nguyên trừ khi chúng thực sự là đặc tả.

### Bước 6: Tách dependency và giữ kiểm thử hai tầng

- **Unit test** với Clock/port/factory mock để xác minh logic nghiệp vụ.
- **Integration/contract test** với client, database, framework context hoặc resource thực để xác minh adapter và lifecycle.

Không xóa mọi test cũ ngay khi unit test mới pass. Hãy bảo đảm ít nhất những ranh giới quan trọng của dependency thật vẫn được kiểm tra ở tầng phù hợp.

## 13. Các cạm bẫy thường gặp

| Cạm bẫy | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi trực tiếp mọi private method bằng reflection | Test phụ thuộc tên/chữ ký implementation. | Ưu tiên public behavior; tách logic thuần nếu cần. |
| Mock static utility thuần | Setup phức tạp nhưng không tăng khả năng phát hiện lỗi. | Chạy code thật. |
| Không đóng `MockedStatic` | Scope có thể ảnh hưởng test kế tiếp trên cùng thread. | Luôn dùng `try-with-resources`. |
| Mở static mock ở test thread, gọi code ở executor khác | Stub có thể không áp dụng do phạm vi thread. | Inject dependency instance hoặc tạo seam trên worker đúng cách. |
| Chỉ thêm `@Mock Client` trong khi service vẫn `new Client` | Service dùng object khác, verify mock không thấy lời gọi. | Inject client/factory hoặc construction mocking tạm thời. |
| Assert đúng một số lượng constructor cố định | Test hỏng khi service tái sử dụng client mà hành vi không đổi. | Verify khi lifecycle là hợp đồng; ưu tiên assert kết quả. |
| Coi construction mocking là công cụ thay static initializer | Không kiểm soát được mọi hành vi nạp class/khởi tạo JVM. | Tách I/O khỏi static initialization. |
| Ép `--add-opens` chỉ để test private | Tăng phụ thuộc cấu hình JVM và module. | Cải tiến seam hoặc dùng public API. |
| Trộn runner PowerMock JUnit 4 với Jupiter extension | Test discovery và lifecycle có thể không tương thích. | Xác định phiên bản và chọn hướng di chuyển từng bước. |
| Chỉ test client mock rồi kết luận HTTP/DB thực hoạt động | Không chạy adapter thật. | Thêm integration/contract test. |
| Dùng `reset` để sửa singleton/static state rò test | Có thể bỏ sót state và gây lỗi song song. | Loại bỏ global mutable state; fixture per-test. |
| Coi class final/private constructor là lý do bắt buộc dùng PowerMock | Kết luận quá rộng so với khả năng công cụ hiện tại. | Đánh giá API Mockito/JDK thực tế và thiết kế dependency. |

## 14. Bài luyện tập

Thực hiện các bài sau với `LegacyTestSeamsTest` hoặc một ví dụ mã cũ tương tự:

1. **Phân loại dấu hiệu:** liệt kê từng `private`, `static`, `new` trong `LegacyReceiptService`. Đánh dấu phần nào thuần, phần nào phụ thuộc thời gian, phần nào có khả năng I/O.
2. **Không mock pure static:** thay `TextNormalizer.clean(...)` bằng một hàm thuần khác và test trực tiếp. Giải thích vì sao `MockedStatic` không có lợi cho phép biến đổi này.
3. **Nhận diện reflection coupling:** viết một phác thảo test dùng `getDeclaredMethod("buildKey", ...)`. Khi đổi tên helper nhưng giữ output public, test reflection và test `issue(...)` phản ứng khác nhau thế nào?
4. **Kiểm soát ngày:** chạy test legacy với `MockedStatic<LegacyClock>` cố định ngày, rồi so sánh với test `Clock.fixed(...)` của `RefactoredReceiptService`.
5. **Quan sát constructor:** dùng `MockedConstruction<LegacyRemoteClient>`, xem `context.arguments()` và `constructed()`. Vì sao `@Mock LegacyRemoteClient` riêng không tự thay object được tạo bằng `new`?
6. **Input sai:** kiểm tra khi reference rỗng, service ném lỗi **trước** khi gọi clock và constructor. Không cần stub client.
7. **Lỗi external:** cho mock client ném exception từ `fetch`, assert lỗi ở public API. Liệt kê các yếu tố HTTP thật mà test này chưa kiểm tra.
8. **Không phụ thuộc số lần new:** thử chuyển client sang factory có khả năng tái sử dụng instance. Test hợp đồng nào nên tiếp tục pass, test lifecycle nào cần xem lại?
9. **Static initializer:** mô tả trình tự load class khi có `static final CLIENT = connect()`. Vì sao một scope mở sau khi class đã được sử dụng không thể undo side effect?
10. **Công cụ legacy:** khi thấy `@PrepareForTest`, `whenNew` và custom runner, lập bảng rủi ro nâng JDK/JUnit/Mockito, không mặc định chuyển một-một mọi API.
11. **Hai tầng test:** thiết kế một unit test cho service dùng port mock và một integration test cho adapter HTTP/database thật. Mỗi test chứng minh điều gì?
12. **Đa luồng:** giả sử service gọi `LegacyClock.todayUtc()` trong `CompletableFuture.supplyAsync(...)`. Giải thích vì sao static scope mở trên test thread có thể không có tác dụng và đề xuất inject `Clock`.

### Checklist trước khi chọn công cụ test đặc biệt

- **Hợp đồng công khai** nào đang cần bảo vệ: output, exception hay side effect?
- Private helper có thực sự cần test trực tiếp hay có thể đi qua public API?
- Static method là **hàm thuần** hay phụ thuộc thời gian, môi trường hoặc global state?
- `new` tạo value object thuần hay dependency có I/O?
- Có static initializer, singleton, reflection factory hoặc framework proxy tác động vào fixture không?
- Mock mà test tạo có phải **cùng instance** service sử dụng?
- Scope static/constructor mocking đã được đóng và có bị gọi từ thread khác không?
- Test có phụ thuộc tên private method, số lần khởi tạo hoặc thứ tự nội bộ không cần thiết không?
- Có thể tạo seam nhỏ bằng `Clock`, interface, factory hoặc provider không?
- Có cần integration test để xác minh adapter/lifecycle thật không?
- Nếu dùng công cụ legacy, đã kiểm tra tương thích JDK/JUnit/Mockito và chi phí nâng cấp chưa?

**Tiêu chí hoàn thành:** người học nhận diện được bài test gắn trực tiếp với private method, static state hoặc constructor/lifecycle đặc biệt; phân biệt static thuần với static cần kiểm soát; biết sử dụng scoped static/constructor mocking trong phạm vi hẹp; và đề xuất được cách tái cấu trúc bằng public behavior, `Clock`, port hoặc factory để giảm phụ thuộc vào công cụ can thiệp sâu.

**Ghi nhớ:** dấu hiệu `private`, `static` hay `new` không tự động có nghĩa code khó kiểm thử. Điều đáng chú ý là **dependency ẩn, trạng thái toàn cục, thời điểm khởi tạo và side effect**. Hãy bắt đầu từ hành vi công khai, cô lập nguồn bất định vừa đủ, tránh khóa test vào implementation và từng bước đưa dependency ra ranh giới rõ ràng để bộ test ít vỡ khi refactor.
