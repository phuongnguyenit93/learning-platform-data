# Test chạy riêng thành công nhưng thất bại khi chạy cả bộ

## 1. Hiện tượng: một test xanh chưa chắc độc lập

Một tình huống thường gặp trong dự án Java là **một phương thức `@Test` chạy riêng thì thành công, nhưng khi chạy toàn bộ class hoặc cả test suite thì thất bại**. Đôi khi kết quả còn thay đổi theo thứ tự thực thi, số lượng thread, máy phát triển hoặc môi trường CI.

~~~text
Chạy riêng:
    Test B ------------------------> PASS

Chạy cả class:
    Test A ---> Test B ------------> FAIL

Chạy suite trên CI:
    Test X -----+
                +--> Shared state / resource / thread
    Test B -----+------------------> FAIL hoặc flaky
~~~

Điều này **không tự động chứng minh Mockito có lỗi**. Thường có một giả định chưa đúng về **cách cô lập test**, **vòng đời mock**, **trạng thái toàn cục**, **tác vụ bất đồng bộ** hoặc **môi trường thực thi**. Đôi khi nguyên nhân là bug concurrency trong chính code production mà bài test riêng không kích hoạt được.

Ví dụ, một test cấu hình static feature flag sang `true` mà không khôi phục. Test khác mặc định flag là `false`. Khi chạy test thứ hai riêng lẻ, điều kiện vẫn đúng; khi chạy sau test thứ nhất trong cùng JVM, nó thất bại. Một nguyên nhân khác: test A tạo `ExecutorService` rồi không chờ worker dừng; worker của A vẫn gọi mock hoặc sửa state khi test B đang chạy.

Trong chương **Chẩn đoán lỗi** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, mục tiêu bài này là xây dựng quy trình tìm nguyên nhân **có bằng chứng**, tập trung vào Mockito, test double và JUnit 5. Không nên chữa bằng cách tăng `Thread.sleep`, thêm `lenient()`, bật chạy tuần tự vĩnh viễn hoặc thay mọi matcher thành `any()` mà không giải thích được nguồn lỗi.

Sau bài học, bạn sẽ có thể:

- Phân loại lỗi **phụ thuộc thứ tự**, **rò trạng thái**, **lỗi đồng thời** và **khác biệt môi trường**.
- Nhận diện các rủi ro từ `static`, singleton, fake có state, Spring context và resource dùng chung.
- Quản lý `@Mock`, `@InjectMocks`, `MockitoExtension`, scoped static mock và `openMocks` đúng vòng đời.
- Đồng bộ trước khi `verify`, đóng executor và ngăn worker tiếp tục chạy sau test.
- Viết JUnit Jupiter test **không phụ thuộc test khác**, với service thật và mock đúng ranh giới.
- Tái hiện, thu hẹp, sửa rồi chạy hồi quy để chứng minh vấn đề đã được xử lý.

## 2. Trước khi sửa code: phân biệt bốn dạng lỗi

| Dạng lỗi | Triệu chứng điển hình | Nghi vấn ưu tiên | Cách kiểm chứng |
| --- | --- | --- | --- |
| **Phụ thuộc thứ tự** (*order-dependent*) | B fail khi A chạy trước, B pass khi chạy một mình. | `static` field, singleton, cache, fake, system properties, tệp test. | Chạy lại cặp A→B, đảo thứ tự hoặc cô lập process. |
| **Rò rỉ vòng đời** (*lifecycle leak*) | Một test tạo tài nguyên/mock scope rồi test khác gặp lỗi khởi tạo hoặc tương tác bất ngờ. | Chưa `close()` `MockedStatic`/`openMocks`, chưa shutdown executor, test fixture dùng chung. | Kiểm tra setup/teardown và tài nguyên còn sống sau test. |
| **Race/timing** | Test đôi khi pass, đôi khi fail, thường nặng hơn khi bật parallel/CI. | `verify` quá sớm, shared mutable state, thread/task chưa hoàn thành. | Dùng future, latch và interleaving xác định; không dựa vào sleep. |
| **Khác biệt hạ tầng/cấu hình** | Chạy trên máy này pass, CI hoặc chạy toàn suite fail. | Time zone, locale, DB, port, file, thread pool, fork JVM, Spring context, dependency version. | Đối chiếu cấu hình thực tế và trạng thái tài nguyên. |

Một test có thể đồng thời mắc nhiều vấn đề. Ví dụ static cache là **state dùng chung**, còn hai test chạy song song ghi cache là **race**. Vì vậy, đừng vội kết luận chỉ từ một lần chạy.

### Câu hỏi cần ghi lại khi tái hiện

1. **Phạm vi chạy:** một method, cả class, cả module hay toàn repository?
2. **Kiểu thất bại:** assertion, lỗi verification, exception, timeout, deadlock hay lỗi khởi tạo context?
3. **Tính lặp lại:** luôn fail khi chạy cả bộ hay chỉ thỉnh thoảng?
4. **Bối cảnh:** JDK, Mockito/JUnit, cấu hình parallel, số fork JVM, profile, time zone, environment variables, tài nguyên ngoài?
5. **Dấu vết:** test nào chạy ngay trước, thread nào chưa dừng, mock nào thực sự được service sử dụng?

Đây là dữ liệu **đầu vào của việc chẩn đoán**, không phải thủ tục yêu cầu phải cố định thứ tự chạy suite lâu dài.

## 3. Ví dụ cố ý sai: một test chỉ fail khi chạy sau test khác

Đoạn sau là một **anti-pattern chủ ý**. Không thêm vào file test chuẩn ở phần 7; nó tồn tại để hiểu tại sao hiện tượng xuất hiện.

~~~java
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

import static org.junit.jupiter.api.Assertions.*;

@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class OrderDependentBadTest {

    static boolean discountEnabled = false;

    @Test
    @Order(1)
    void enablesDiscount() {
        discountEnabled = true;
        assertTrue(discountEnabled);
    }

    @Test
    @Order(2)
    void expectsDefaultConfiguration() {
        assertFalse(discountEnabled);
    }
}
~~~

Nếu chỉ chạy `expectsDefaultConfiguration` trong một JVM mới, `discountEnabled` được khởi tạo mặc định thành `false`, nên test pass. Khi chạy cả class theo thứ tự cố ý A→B, test đầu đổi state sang `true`, khiến test thứ hai fail.

**Nguyên nhân không phải thứ tự mặc định của JUnit**: ví dụ cố ý dùng `@TestMethodOrder` để tái hiện dễ dàng. Trong code thật, giả định rằng test luôn chạy theo một thứ tự nhất định **mới chính là lỗi thiết kế**.

### Cách sửa tại đúng ranh giới

Thay vì một biến global mutable:

~~~java
final class DiscountPolicy {
    private final boolean enabled;

    DiscountPolicy(boolean enabled) {
        this.enabled = enabled;
    }

    long priceAfterDiscount(long cents) {
        return enabled ? cents * 9 / 10 : cents;
    }
}
~~~

Mỗi test tự tạo một policy theo dữ liệu Arrange:

~~~java
@Test
void discountEnabled() {
    DiscountPolicy policy = new DiscountPolicy(true);
    assertEquals(900L, policy.priceAfterDiscount(1_000L));
}

@Test
void discountDisabled() {
    DiscountPolicy policy = new DiscountPolicy(false);
    assertEquals(1_000L, policy.priceAfterDiscount(1_000L));
}
~~~

Những assertion này không cần biết test nào chạy trước. Nếu production thật bắt buộc dùng state global, hãy **khôi phục trạng thái gốc** sau test và cân nhắc ngăn việc chạy các test thay đổi state global cùng lúc. Nhưng về dài hạn, **inject đối tượng cấu hình hoặc state độc lập** thường tốt hơn.

## 4. Nguồn rò trạng thái phổ biến ngoài Mockito

| Nguồn state | Ví dụ | Vì sao chạy một mình dễ pass? | Hướng khắc phục |
| --- | --- | --- | --- |
| `static` field có thể ghi | `static Map<String, Result> CACHE` | JVM mới có cache rỗng; suite dùng lại state. | Inject cache per-test, tránh global mutable state. |
| Singleton | `ConfigRegistry.getInstance().setMode(...)` | Test riêng thấy mode mặc định. | Inject cấu hình, reset có kiểm soát hoặc tách process nếu bắt buộc. |
| System property | `System.setProperty("feature", "on")` | Test khác đọc giá trị do test trước đặt. | Lưu/khôi phục giá trị trong `finally`; tránh cùng sửa song song. |
| Time zone/locale mặc định | `TimeZone.setDefault(...)`, `Locale.setDefault(...)` | Chạy riêng bắt đầu từ cấu hình khác. | Inject `Clock`/`ZoneId`/`Locale` vào code cần dùng. |
| File hoặc thư mục cố định | Hai test cùng dùng `output.json`. | Test riêng chưa có file tồn tại trước đó. | `@TempDir`, tên độc lập, cleanup rõ ràng. |
| Database/test schema | Test A insert nhưng không rollback; B giả định DB rỗng. | Database chưa có dữ liệu khi chạy B riêng. | Transaction/cleanup, dữ liệu định danh riêng và test tích hợp phù hợp. |
| Fake repository/cache | Một fake `Map` dùng chung giữa nhiều `@Test`. | Data chỉ có sau khi test khác cập nhật. | Fake mới mỗi test; không đặt fake ở singleton. |
| Message queue hoặc consumer nền | Event từ A được xử lý khi B đang chạy. | Không có event tồn đọng nếu chỉ chạy B. | Isolation theo queue/key, đợi xử lý và cleanup. |
| Thread pool/scheduler | Worker của A vẫn chạy và chạm shared state. | Không có worker từ A khi chạy B riêng. | Quản lý executor per-test, chờ hoàn tất, shutdown. |

### Lưu và khôi phục system property đúng cách

Ví dụ khi **chưa thể** thay nguồn cấu hình global:

~~~java
String key = "demo.discount.mode";
String old = System.getProperty(key);

try {
    System.setProperty(key, "test");
    // Gọi mã thật và assert dưới cấu hình thử nghiệm.
} finally {
    if (old == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, old);
    }
}
~~~

Đoạn này khôi phục state sau mỗi test nhưng **không làm thao tác thay đổi global trở thành an toàn khi chạy song song**. Nếu hai test cùng đổi property, chúng vẫn có thể đè lên nhau. Ưu tiên inject cấu hình thay vì ép suite chạy tuần tự lâu dài.

### Với đồng hồ và dữ liệu theo ngày

Thay cho:

~~~java
String today = LocalDate.now().toString();
~~~

service có thể nhận `Clock`:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2031-03-04T10:00:00Z"),
    ZoneOffset.UTC);

LocalDate testDate = LocalDate.now(fixed);
assertEquals(LocalDate.of(2031, 3, 4), testDate);
~~~

Đoạn này cần import từ `java.time`. Nó tránh test phụ thuộc múi giờ, thời gian thực và ranh giới nửa đêm. Không nên cố sửa suite bằng `Thread.sleep` hoặc kiểm tra ngày động từ máy CI.

## 5. Vòng đời Mockito: mock được tạo khi nào và thuộc test nào?

Một test được cô lập tốt thường tạo **mock mới cho từng phương thức `@Test`**:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    @Mock
    CatalogPort catalog;

    @Mock
    EventSink events;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(catalog, events);
    }
}
~~~

`MockitoExtension` khởi tạo và quản lý các Mockito mock cho vòng đời JUnit Jupiter. Với lifecycle `PER_METHOD` mặc định, mỗi test có một instance lớp test mới; `@BeforeEach` tạo service thật dùng **đúng mock của test đó**.

### Không đặt stubbing dùng chung chỉ vì “tiện”

Nếu mọi test đều có:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(catalog, events);
    when(catalog.find("A"))
        .thenReturn(new Quote("A", 100L));
}
~~~

thì một test kiểm tra input rỗng sẽ **không gọi catalog**, khiến stub chung có thể bị coi là không dùng và báo `UnnecessaryStubbingException` trong chế độ strict stubbing. Đây là một lỗi **fixture thừa**, không phải lý do bật `lenient()` cho toàn lớp.

**Cách sửa:** chỉ tạo service ở `@BeforeEach`; đặt stubbing trong **đúng test cần đi qua nhánh đó**.

### `@InjectMocks` không biến SUT thành Mockito mock

~~~java
@Mock CatalogPort catalog;
@Mock EventSink events;
@InjectMocks CheckoutService service;
~~~

`@InjectMocks` có thể giúp tạo/inject collaborator vào service, nhưng `service` là **đối tượng nghiệp vụ thật** nếu không được khai báo là spy/mock riêng. `verify(service)` thường dẫn tới `NotAMockException`; hãy assert kết quả của service và verify collaborator.

Khi lỗi chỉ xuất hiện trong suite, hãy kiểm tra có test nào tạo lại field mock sau khi service đã được inject hay không:

~~~java
// Nguy cơ: service vẫn giữ oldCatalog, nhưng test
// lại verify biến catalog mới.
CatalogPort oldCatalog = catalog;
catalog = mock(CatalogPort.class);
~~~

Vấn đề này dễ dẫn đến `WantedButNotInvoked` do **verify nhầm instance**, dù cả hai đều là Mockito mock hợp lệ.

### Tránh dùng chung mock qua `static` hoặc lifecycle `PER_CLASS`

~~~java
// KHÔNG NÊN chia sẻ giữa các test độc lập:
static final CatalogPort SHARED =
    mock(CatalogPort.class);
~~~

Nếu test A stub và verify `SHARED`, test B lại reset/stub cùng đối tượng, kết quả sẽ phụ thuộc lịch sử và thứ tự chạy. Với `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, field instance cũng có thể được dùng chung giữa các method; kết hợp parallel execution càng làm tăng nguy cơ.

Không phải `PER_CLASS` tự gây lỗi, nhưng nó buộc người viết phải kiểm soát state chia sẻ rõ ràng. Mặc định **per-test fixture mới** đơn giản hơn phần lớn bài unit test Mockito.

## 6. Rò scope Mockito: static mock, construction mock và session

Mockito có những API cần **đóng scope đúng lúc**.

### 6.1. Static mocking phải có `try-with-resources`

Không nên để một `MockedStatic<T>` tồn tại ngoài vòng đời test:

~~~java
// ANTI-PATTERN: mở scope rồi bỏ quên close().
MockedStatic<LegacyDay> leaked =
    mockStatic(LegacyDay.class);

leaked.when(LegacyDay::todayUtc)
    .thenReturn("2031-03-04");
~~~

Một test khác trên **cùng thread** có thể gặp lỗi khi mở lại static mock của class ấy, hoặc nhìn thấy behavior còn hiệu lực từ scope chưa đóng. Static mocking trong Mockito có phạm vi thread; chạy lại một test ở worker/fork khác có thể che mất leak.

Đúng hơn:

~~~java
try (MockedStatic<LegacyDay> clock =
         mockStatic(LegacyDay.class)) {
    clock.when(LegacyDay::todayUtc)
        .thenReturn("2031-03-04");

    assertEquals("2031-03-04", LegacyDay.todayUtc());
}
// Scope đã được đóng, kể cả khi assertion ném lỗi.
~~~

Trong ví dụ hoàn chỉnh phần 7 có class `LegacyDay` để chạy đoạn này. **Không dùng static mocking như cách thay thế lâu dài cho việc inject `Clock`** nếu service có thể cải tiến thiết kế.

### 6.2. Construction mocking cũng cần đóng

~~~java
try (MockedConstruction<LegacyClient> created =
         mockConstruction(LegacyClient.class)) {
    // Gọi service thật mà bên trong có new LegacyClient().
    // Các instance do scope bắt được có thể truy cập qua:
    // created.constructed()
}
~~~

Đây là đoạn **minh họa**, cần class `LegacyClient`, import `MockedConstruction` và logic thực tế tương ứng. Cũng như static mocking, construction mocking là một scope cần đóng, không phải “đổi constructor toàn JVM vĩnh viễn”.

### 6.3. `openMocks(...)` và `MockitoSession`

Nếu không dùng extension, có thể viết:

~~~java
private AutoCloseable mocks;

@BeforeEach
void init() {
    mocks = MockitoAnnotations.openMocks(this);
}

@AfterEach
void cleanup() throws Exception {
    mocks.close();
}
~~~

Đây là snippet dành cho test có field `@Mock` và import Mockito/JUnit phù hợp. Khi dùng `MockitoSession` thủ công, cần kết thúc bằng `finishMocking()` đúng vòng đời tương ứng.

**Chọn một cơ chế quản lý duy nhất:** `MockitoExtension` hoặc quản lý thủ công có cleanup. Dùng cả extension và `openMocks(this)` không chủ đích có thể khởi tạo lại các field mock, tạo hai thế hệ object khiến service giữ instance cũ còn test verify instance mới.

## 7. Ví dụ tự chứa: thiết kế test không phụ thuộc thứ tự

Ví dụ sau dùng **Java 17, JUnit Jupiter 5 và Mockito 5**, không cần Spring, HTTP server hay database. Mục tiêu là đưa các nguyên tắc **fixture riêng, stub theo nhánh, fake có state cục bộ, scope đóng đúng và chờ async trước verification** vào một class có thể kiểm tra độc lập.

### 7.1. Dependency Maven tham khảo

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

Các số phiên bản này là **ví dụ được ghim**, không hàm ý phiên bản mới nhất. Cần Maven Surefire/JUnit Platform tương thích. Không có lệnh build nào được chạy trong bước viết bài.

### 7.2. File JUnit 5 hoàn chỉnh

Tạo `src/test/java/demo/SuiteIsolationTest.java`:

~~~java
package demo;

import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SuiteIsolationTest {

    record Quote(String sku, long priceCents) {}

    interface CatalogPort {
        Quote find(String sku);
    }

    interface EventSink {
        void sent(String sku, long priceCents);
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final EventSink events;

        CheckoutService(CatalogPort catalog, EventSink events) {
            this.catalog = catalog;
            this.events = events;
        }

        Quote checkout(String sku) {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException(
                    "SKU không hợp lệ");
            }

            Quote quote = catalog.find(sku);
            if (quote == null) {
                throw new IllegalStateException(
                    "Không tìm thấy báo giá");
            }
            if (!sku.equals(quote.sku())
                    || quote.priceCents() <= 0L) {
                throw new IllegalStateException(
                    "Báo giá không hợp lệ");
            }

            events.sent(sku, quote.priceCents());
            return quote;
        }

        CompletableFuture<Quote> checkoutAsync(
                String sku, Executor executor) {
            return CompletableFuture.supplyAsync(
                () -> checkout(sku), executor);
        }
    }

    // Fake giữ state thật nhưng chỉ trong instance test.
    static final class InMemoryCatalog implements CatalogPort {
        private final Map<String, Quote> values = new HashMap<>();

        void put(Quote quote) {
            values.put(quote.sku(), quote);
        }

        @Override
        public Quote find(String sku) {
            return values.get(sku);
        }
    }

    static class PriceFormatter {
        String format(long priceCents) {
            return "VND " + priceCents;
        }
    }

    static final class LegacyDay {
        static String todayUtc() {
            return LocalDate.now(ZoneOffset.UTC).toString();
        }
    }

    static final class ReferenceService {
        String reference(String sku) {
            return sku + "@" + LegacyDay.todayUtc();
        }
    }

    @Mock
    CatalogPort catalog;

    @Mock
    EventSink events;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        // Không khai báo stub ở setup chung.
        // MockitoExtension tạo mock mới cho mỗi test.
        service = new CheckoutService(catalog, events);
    }

    @Test
    void validCheckoutUsesOnlyItsOwnStubbing() {
        Quote quote = new Quote("SKU-A", 125_000L);
        when(catalog.find("SKU-A")).thenReturn(quote);

        Quote actual = service.checkout("SKU-A");

        assertEquals(quote, actual);
        verify(catalog).find("SKU-A");
        verify(events).sent("SKU-A", 125_000L);
    }

    @Test
    void blankSkuDoesNotUseAnyStubOrExternalPort() {
        assertThrows(IllegalArgumentException.class,
            () -> service.checkout(" "));

        verifyNoInteractions(catalog, events);
    }

    @Test
    void missingQuoteDoesNotEmitEvent() {
        when(catalog.find("MISSING")).thenReturn(null);

        IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.checkout("MISSING"));

        assertEquals(
            "Không tìm thấy báo giá", failure.getMessage());
        verify(catalog).find("MISSING");
        verifyNoInteractions(events);
    }

    @Test
    void mismatchedQuoteIsRejectedWithoutEvent() {
        when(catalog.find("SKU-B"))
            .thenReturn(new Quote("WRONG", 10_000L));

        assertThrows(IllegalStateException.class,
            () -> service.checkout("SKU-B"));

        verifyNoInteractions(events);
    }

    @Test
    void nonPositiveQuoteIsRejectedWithoutEvent() {
        when(catalog.find("SKU-C"))
            .thenReturn(new Quote("SKU-C", 0L));

        assertThrows(IllegalStateException.class,
            () -> service.checkout("SKU-C"));

        verifyNoInteractions(events);
    }

    @Test
    void catalogFailureDoesNotEmitSuccessEvent() {
        IllegalStateException offline =
            new IllegalStateException("catalog offline");
        when(catalog.find("SKU-D")).thenThrow(offline);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.checkout("SKU-D"));

        assertSame(offline, actual);
        verifyNoInteractions(events);
    }

    @Test
    void explicitlyCreatedMockHasIndependentHistory() {
        CatalogPort another = mock(CatalogPort.class);
        Quote quote = new Quote("SKU-E", 230_000L);
        when(another.find("SKU-E")).thenReturn(quote);

        CheckoutService localService =
            new CheckoutService(another, events);

        assertEquals(
            quote, localService.checkout("SKU-E"));

        verify(another).find("SKU-E");
        verify(events).sent("SKU-E", 230_000L);
        verifyNoInteractions(catalog);
    }

    @Test
    void fakeCatalogKeepsStateOnlyInsideItsOwnInstance() {
        InMemoryCatalog first = new InMemoryCatalog();
        InMemoryCatalog second = new InMemoryCatalog();
        Quote quote = new Quote("SKU-F", 99_000L);
        first.put(quote);

        CheckoutService localService =
            new CheckoutService(first, events);

        assertEquals(
            quote, localService.checkout("SKU-F"));
        assertNull(second.find("SKU-F"));
        verify(events).sent("SKU-F", 99_000L);
        verifyNoInteractions(catalog);
    }

    @Test
    void localSpyDoesNotLeakConfigurationToOtherTests() {
        PriceFormatter formatter =
            spy(new PriceFormatter());
        doReturn("DEMO")
            .when(formatter).format(100L);

        assertEquals("DEMO", formatter.format(100L));
        assertEquals(
            "VND 200", formatter.format(200L));

        verify(formatter).format(100L);
        verify(formatter).format(200L);
    }

    @Test
    void staticMockIsClosedAtEndOfItsScope() {
        ReferenceService references =
            new ReferenceService();

        try (MockedStatic<LegacyDay> day =
                 mockStatic(LegacyDay.class)) {
            day.when(LegacyDay::todayUtc)
                .thenReturn("2031-03-04");

            assertEquals(
                "SKU-G@2031-03-04",
                references.reference("SKU-G"));
            day.verify(LegacyDay::todayUtc);
        }

        // Sau scope, method lại chạy thật.
        // Không assert ngày hiện tại là một ngày cố định.
        assertTrue(
            references.reference("SKU-G")
                .startsWith("SKU-G@"));
    }

    @Test
    void asyncCheckoutCompletesBeforeVerification()
            throws Exception {
        ExecutorService executor =
            Executors.newSingleThreadExecutor();

        try {
            Quote quote = new Quote("SKU-H", 310_000L);
            when(catalog.find("SKU-H")).thenReturn(quote);

            CompletableFuture<Quote> result =
                service.checkoutAsync("SKU-H", executor);

            // get(timeout) chờ pipeline chứa cả events.sent(...).
            assertEquals(
                quote, result.get(5, TimeUnit.SECONDS));

            verify(catalog).find("SKU-H");
            verify(events).sent("SKU-H", 310_000L);
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

File ví dụ gồm **mười một test độc lập**. Không có biến `static` mutable được chia sẻ giữa các test, không stub quá rộng trong `@BeforeEach` và mọi mock/fake/spy đều có phạm vi rõ ràng. Với test async, `result.get(...)` xác nhận lambda xử lý cả lời gọi `events.sent(...)` đã hoàn tất trước khi `verify`.

Có thể chạy trong dự án Maven cấu hình Surefire và JUnit Jupiter tương thích:

~~~powershell
mvn -Dtest=SuiteIsolationTest test
~~~

Kết quả **dự kiến** là `11 tests, 0 failures, 0 errors` với môi trường Java 17/Mockito tương thích. Đây không phải kết quả build thực tế đã được chạy khi biên soạn bài.

**Không đưa `OrderDependentBadTest` ở phần 3 vào bộ test chạy xanh**: đó là ví dụ **cố ý thất bại khi chạy cả class**. Nó có thể được thử trong một project thí nghiệm độc lập để quan sát hiện tượng trước khi sửa.

## 8. Vì sao test chuẩn trong ví dụ không lệ thuộc vào suite?

### 8.1. Stubbing theo đúng nhánh thay vì `@BeforeEach`

`blankSkuDoesNotUseAnyStubOrExternalPort` không cần stubbing. Nếu fixture đã khai báo `when(catalog.find(...))` cho mọi test, strictness có thể báo stubbing chưa sử dụng ở nhánh validation.

Tương tự, test `missingQuoteDoesNotEmitEvent` chỉ cần dựng một lời gọi `catalog.find("MISSING")` và assert event không được phát. Không có lý do stub `events.sent` vì đó là phương thức `void` chỉ cần kiểm tra **không được gọi** trong trường hợp này.

### 8.2. Service thật nhận đúng mock

`explicitlyCreatedMockHasIndependentHistory` tạo mock `another`, truyền **chính instance** đó vào một service mới rồi verify trên `another`. Field `catalog` do MockitoExtension tạo không tham gia nên có thể `verifyNoInteractions(catalog)`.

Nếu thay `verify(another)` thành `verify(catalog)`, Mockito thường báo `WantedButNotInvoked`: mock hợp lệ nhưng **khác instance** với mock đã được service gọi. Lỗi đó có thể bị hiểu nhầm là “Mockito mất lời gọi sau khi chạy cả suite”, trong khi nguyên nhân thật là wiring.

### 8.3. Fake có state phải thuộc đúng test

Hai đối tượng `InMemoryCatalog` trong `fakeCatalogKeepsStateOnlyInsideItsOwnInstance` có hai map riêng. Một fake có state có thể làm test thực tế hơn mock với `thenReturn` tĩnh, nhưng **fake không tự an toàn cho chạy song song**. Nếu dùng chung một fake `HashMap` giữa nhiều test, trạng thái của test trước có thể rò sang test sau hoặc gây race.

### 8.4. Spy và scoped static mock được giới hạn

Spy trên `PriceFormatter` được tạo **bên trong test**, không dùng chung qua field static. `doReturn(...)` tránh gọi method thật trong lúc thiết lập stub cho spy.

Static mock được mở/đóng trong `try-with-resources`. Nếu scope bị bỏ quên, test khác cùng thread có thể nhìn thấy stub của test trước hoặc gặp lỗi khi đăng ký static mock mới cho cùng class. **Không giữ `MockedStatic` dưới dạng tài nguyên chia sẻ toàn suite**.

### 8.5. Bất đồng bộ phải có điểm hoàn tất

`asyncCheckoutCompletesBeforeVerification` dùng executor riêng, chờ `CompletableFuture.get(timeout)` rồi mới verify. Nếu bỏ bước chờ:

~~~java
service.checkoutAsync("SKU-H", executor);

// Không an toàn: worker có thể chưa chạy.
verify(events).sent("SKU-H", 310_000L);
~~~

test có thể thất bại ngẫu nhiên vì verification chạy trước worker. Nếu service còn khởi chạy task phụ kiểu *fire-and-forget* không nằm trong future được trả, chờ future chính **chưa bảo đảm task phụ hoàn tất**; cần mở rộng hợp đồng completion hoặc đồng bộ tác vụ phụ riêng.

## 9. Bảng chẩn đoán theo thông báo Mockito/JUnit

| Dấu hiệu | Nhóm nguyên nhân đáng kiểm tra | Điều **không nên** làm ngay |
| --- | --- | --- |
| `WantedButNotInvoked` chỉ xuất hiện khi chạy suite | Verify nhầm instance; worker chưa chạy xong; service không đi qua nhánh. | Tăng `timeout` vô hạn hoặc đổi tất cả matcher thành `any()`. |
| `TooManyActualInvocations` | Test khác dùng chung mock; worker rò rỉ; service gọi lặp thật. | Thêm `atLeastOnce()` chỉ để tránh lỗi. |
| `UnnecessaryStubbingException` | Stub đặt trong setup dùng chung nhưng nhánh hiện tại không dùng; sai flow. | Bật `Strictness.LENIENT` toàn lớp mà không tìm stub dư. |
| `PotentialStubbingProblem` | Lời gọi khác đối số stub trong strict stubs; dữ liệu/nhánh không khớp. | Tắt strictness trước khi xem ID và matcher. |
| `NotAMockException` | Đưa object thật/fake hoặc SUT vào `verify(...)`. | Đổi matcher; cần kiểm tra loại object. |
| `NullInsteadOfMockException` | Field `@Mock` chưa khởi tạo; holder null; sai lifecycle. | Dùng `lenient()`; cần tạo mock đúng. |
| `MockitoException` khi mở static mock đã được đăng ký | Scope trước chưa đóng trên cùng thread hoặc đang quản lý scope sai. | Dùng reset ngẫu nhiên; cần đóng resource. |
| `AssertionFailedError` chỉ trong suite | Shared state, input/order/môi trường hoặc bug production. | Giả định Mockito gây lỗi chỉ vì test có mock. |
| `TimeoutException` / deadlock | Task chờ nhau, executor bị chiếm, callback chưa gọi, timeout sát môi trường. | Thêm `Thread.sleep`, bỏ timeout hoặc vô hiệu test. |
| Spring context lỗi hoặc verify sai bean | Context cache, bean override, test profile hoặc dependency được inject khác. | Chỉ tạo field `@Mock` rồi coi Spring sẽ tự thay bean. |

**Phân biệt quan trọng:** `NotAMockException` và `NullInsteadOfMockException` là vấn đề **đối tượng truyền cho Mockito**; `WantedButNotInvoked` là vấn đề **tương tác với một mock hợp lệ**. Khi suite chỉ làm lỗi xuất hiện, nguyên nhân có thể là state/instance thay đổi theo vòng đời, không phải thay đổi API Mockito.

## 10. Tái hiện có kiểm soát thay vì đoán nguyên nhân

### Bước 1: Giữ nguyên lần lỗi đầu tiên

Lưu lại tên test, stack trace, exception gốc và cấu hình chạy. Nếu log có nhiều failure, hãy tìm **failure đầu tiên có ý nghĩa nguyên nhân**, thay vì chỉ tập trung vào các lỗi kéo theo.

Ví dụ, test A thất bại ở teardown vì quên đóng resource; test B sau đó không thể tạo static mock. Việc chỉ sửa B sẽ che mất nguồn rò thực sự.

### Bước 2: Thu hẹp phạm vi

Với Maven Surefire/JUnit Jupiter hỗ trợ, các lệnh minh họa:

~~~powershell
# Chạy riêng class nghi vấn.
mvn -Dtest=SuiteIsolationTest test

# Chạy riêng một method.
mvn '-Dtest=SuiteIsolationTest#validCheckoutUsesOnlyItsOwnStubbing' test

# Chạy toàn bộ test của module.
mvn test
~~~

Lưu ý cú pháp filter theo method tùy phiên bản Surefire/IDE; không cần lấy filter method làm bằng chứng về isolation nếu quá trình chạy vẫn tái sử dụng context/JVM hoặc tài nguyên ngoài. Mục đích là **so sánh phạm vi**.

Nếu có A và B, hãy thử A→B trong cùng process và B một mình. Với lỗi phụ thuộc thứ tự, ưu tiên tìm **tài nguyên A thay đổi mà B phụ thuộc**.

### Bước 3: Kiểm tra parallel và fork

Hãy ghi rõ:

- JUnit Jupiter parallel execution bật hay tắt?
- Các test có dùng `@TestInstance(PER_CLASS)` không?
- Maven Surefire có dùng nhiều fork JVM hay tái sử dụng fork không?
- Có một Spring `ApplicationContext` dùng lại giữa nhiều test không?
- Một tài nguyên ngoài (DB/Redis/broker/file/port) có đang được chia sẻ **giữa các fork** không?

Tắt chạy song song **tạm thời để chẩn đoán** có thể hữu ích. Nếu test chỉ fail khi parallel bật, hãy tìm mutable state, resource contention và thiếu đồng bộ. **Không coi việc tắt parallel vĩnh viễn là sửa lỗi nếu hệ thống thực sự đòi hỏi concurrency**.

### Bước 4: Loại bỏ từng nguyên nhân có cơ sở

Một số phép thử có ý nghĩa:

1. Đưa mutable field từ `static` về local/per-test và chạy lại cặp lỗi.
2. Đưa stubbing ra khỏi `@BeforeEach` rồi kiểm tra strictness.
3. Thay shared fake `Map` bằng instance mới trong từng test.
4. Đóng `MockedStatic`/`openMocks` bằng scope và xác minh resource cleanup.
5. Chờ `CompletableFuture` trước khi verify và đóng executor.
6. Tạo tên file/key/row riêng cho test; kiểm tra database/queue cleanup.
7. Xác định mock được service inject là **cùng instance** đang được verify.

Thay **một nhóm nguyên nhân có kiểm chứng mỗi lần** để giữ khả năng suy luận. Nếu sửa nhiều thứ rồi suite xanh, rất khó biết biến nào thực sự gây lỗi.

### Bước 5: Hồi quy sau sửa

Chạy lại test đơn lẻ, cặp nghi vấn, cả class và cả suite trong cấu hình gần với CI. Nếu sự cố là race, lặp lại nhiều lần với cùng cấu hình và thêm test tạo interleaving có chủ đích.

Việc chạy xanh nhiều lần làm tăng độ tin cậy nhưng **không chứng minh vĩnh viễn không còn race**. Cần hiểu nguyên nhân gốc, ràng buộc đồng bộ và bất biến đang được bảo vệ.

## 11. JUnit Jupiter parallel execution và state dùng chung

JUnit 5 có thể thực thi các test đồng thời khi dự án bật cấu hình tương ứng. Vấn đề thường không phải bản thân parallel, mà là test đã vô tình chia sẻ một đối tượng mutable:

~~~java
// ANTI-PATTERN:
static final Map<String, Quote> SHARED_QUOTES =
    new HashMap<>();

// Test A ghi SHARED_QUOTES.
// Test B đọc và giả định map đang rỗng.
~~~

`HashMap` không an toàn cho cập nhật đồng thời. Chuyển sang `ConcurrentHashMap` có thể xử lý một phần rủi ro race của map, nhưng **không loại bỏ phụ thuộc dữ liệu giữa các test**. Test A vẫn có thể để lại entry ảnh hưởng test B.

Giải pháp ưu tiên:

- Dùng fixture local hoặc `@BeforeEach` tạo object mới.
- Không chia sẻ mock/spy/scope mutable qua field `static`.
- Nếu thật sự cần shared resource, đặt quy tắc khóa, key cách ly và cleanup rõ ràng.
- Không dựa vào thứ tự chạy JUnit để đảm bảo dữ liệu.

### `@ResourceLock` không phải vật thay thế thiết kế

JUnit Jupiter có cơ chế như `@ResourceLock` để điều phối những test cùng sử dụng một tài nguyên chia sẻ được khai báo. Nó hữu ích khi đang bảo trì một global resource chưa thể tách ngay, nhưng **không tự reset state**, không sửa logic nghiệp vụ và không khóa tài nguyên ở tiến trình/JVM khác.

Với một tài nguyên ngoài như Redis hoặc database chung giữa nhiều process, chỉ khóa trong JUnit của một JVM **không đủ** để bảo đảm isolation xuyên process.

## 12. Spring context, database và file: test double không thay thế isolation tích hợp

### Spring test context caching

Trong Spring Test, các test có thể dùng lại `ApplicationContext` dựa trên cấu hình. Nếu một test sửa **singleton bean có state**, cache nội bộ hoặc global registry mà không cleanup, test khác nhận cùng context có thể bị ảnh hưởng.

Lưu ý khác biệt:

- `@Mock` của Mockito chỉ tạo một mock trong fixture, **không tự thay** bean của Spring.
- Khi test chạy cùng `ApplicationContext` và cần thay bean, sử dụng cơ chế bean override theo phiên bản framework đang dùng, chẳng hạn `@MockitoBean` ở những phiên bản Spring Framework hỗ trợ.
- `@DirtiesContext` có thể buộc Spring không dùng lại context sau một test, nhưng thường **đắt** và không nên được dùng để che mọi state rò mà không tìm nguyên nhân.

Nếu đang kiểm tra logic service thuần, tự tạo `new Service(mockDependency)` thường nhanh hơn và ít state hạ tầng hơn so với chạy full Spring context.

### Database transaction và test data

Giả sử test A insert `customer_id = "C-1"` và không dọn, test B cũng dùng `"C-1"`. Chạy B riêng trong database rỗng sẽ pass; chạy sau A có thể lỗi unique constraint.

Mockito repository mock **không lưu database state thực**, nên một unit test dùng mock không chứng minh quá trình cleanup transaction của integration test. Với database thật, cần:

- Dữ liệu được tạo và nhận diện độc lập cho mỗi test.
- Chính sách rollback/cleanup rõ ràng.
- Kiểm tra thời điểm commit (không lạm dụng rollback tự động của test để kết luận service rollback đúng).
- Không dùng chung schema/row khi chạy nhiều fork hoặc nhiều worker mà chưa có cơ chế phối hợp.

### File và network resource

`@TempDir` giúp test có thư mục riêng và được JUnit quản lý. Với network server nhúng, chọn port động, đóng socket và ngắt task sau khi test hoàn tất. Không nên dựa vào file cố định hoặc port như `8080` nếu cả suite/CI có thể dùng đồng thời.

## 13. Async test và worker rò giữa các bài

Một lỗi suite-only điển hình:

~~~java
// KHÔNG NÊN:
ExecutorService executor =
    Executors.newSingleThreadExecutor();

service.checkoutAsync("SKU-H", executor);

// Test kết thúc mà không chờ result, không đóng executor.
~~~

Khi test tiếp theo bắt đầu, worker có thể vẫn đang chạy. Nếu worker sửa state dùng chung, ghi file, gửi event hoặc gọi mock còn dùng ở test khác, kết quả trở nên không ổn định.

Cách làm kiểm soát:

~~~java
ExecutorService executor =
    Executors.newSingleThreadExecutor();

try {
    CompletableFuture<Quote> result =
        service.checkoutAsync("SKU-H", executor);

    Quote quote = result.get(5, TimeUnit.SECONDS);
    assertEquals("SKU-H", quote.sku());

    // Verification sau completion của pipeline cần kiểm tra.
    verify(events).sent("SKU-H", quote.priceCents());
} finally {
    executor.shutdownNow();
}
~~~

Đoạn minh họa cần cấu hình stub của catalog trước khi gọi async (như ví dụ phần 7); không phải một test hoàn chỉnh tách rời. Khi worker có thể bỏ qua interrupt, chỉ gọi `shutdownNow()` **không bảo đảm** task đã kết thúc. Tùy hệ thống, nên dùng thêm `awaitTermination(timeout, unit)`, cancellation đúng cách và một giao thức shutdown rõ ràng.

### Không dùng `verify(timeout(...))` làm đồng bộ chính

`verify(mock, timeout(1000))` có thể giúp quan sát một tương tác “eventually”, nhưng **không chứng minh toàn bộ pipeline đã xong**. Nếu service trả future chứa logic cần kiểm tra, `get(timeout)` hoặc `join` sau cơ chế completion có kiểm soát rõ nghĩa hơn.

Một `CountDownLatch` báo đã tới điểm `countDown`, không nhất thiết báo mọi bước **sau mốc đó** hoàn tất. Hãy đặt điểm đồng bộ đúng nơi mình cần chứng minh.

## 14. Những cách chữa triệu chứng nhưng giữ nguyên lỗi

| Cách chữa vội | Vì sao không đáng tin | Thay thế |
| --- | --- | --- |
| Chèn `Thread.sleep(500)` trước `verify` | Tốc độ máy và scheduler thay đổi; race không biến mất. | Đợi future/callback/latch đúng hợp đồng. |
| Tăng timeout lặp lại | Có thể che deadlock hoặc task chưa được kết thúc. | Xác định điểm mắc kẹt và điều phối completion. |
| Thêm `lenient()` cho tất cả stub | Che stubbing thừa/sai nhánh. | Stub tại từng test cần. |
| Chuyển toàn bộ mock thành nice/relaxed | Có thể che tương tác ngoài hợp đồng. | Chọn mock phù hợp và verify vừa đủ. |
| Dùng `reset(mock)` giữa mọi test trên một field static | Test vẫn chia sẻ instance/state; worker có thể gọi khi reset. | Tạo mock mới theo từng test. |
| Bật `@TestMethodOrder` cho suite để “sửa” | Khóa test vào một thứ tự; đổi tập test có thể làm vỡ lại. | Loại bỏ state liên-test. |
| Vô hiệu hóa parallel mãi mãi | Chỉ né tình huống race và làm suite chậm. | Tách state, quản lý tài nguyên, thêm đồng bộ khi cần. |
| Xóa test flaky | Mất tín hiệu về race hoặc tác động ngoài. | Tái hiện nguyên nhân có kiểm soát, sửa và giữ test hồi quy. |
| Thêm `verifyNoMoreInteractions` cho mọi mock | Dễ làm test giòn khi refactor và không sửa timing. | Verify tương tác thuộc hợp đồng. |
| Tăng số lần chạy đến khi pass | Không tìm ra tác nhân gây lỗi. | Dùng tái hiện A→B, kiểm soát môi trường và đo đạc. |
| Sửa một test Spring bằng `@DirtiesContext` ở mọi nơi | Làm suite chậm và không giải quyết global state bên ngoài context. | Cleanup/thiết kế isolation đúng nguồn state. |
| Đổi tất cả `eq(...)` thành `any()` | Có thể làm test không phát hiện sai ID/key/tenant. | Kiểm tra dữ liệu và instance thực tế. |

**Nguyên tắc:** mỗi thay đổi phải đi kèm một lời giải thích **vì sao test pass riêng nhưng fail trong suite**. Nếu chưa xác định nguồn state, worker hoặc cấu hình thay đổi, ta chưa thực sự sửa được lỗi.

## 15. Bài luyện tập

1. **Tái hiện order dependence:** đưa `OrderDependentBadTest` vào project thí nghiệm. Chạy riêng `expectsDefaultConfiguration` rồi chạy cả class theo `@Order`. Giải thích state nào được chia sẻ.
2. **Sửa fixture:** chuyển static discount flag thành `DiscountPolicy` mới trong mỗi test. Chạy lại cùng tập test và xác nhận không còn phụ thuộc thứ tự.
3. **Dọn stubbing chung:** thử đưa `when(catalog.find("SKU-A"))` vào `@BeforeEach` của `SuiteIsolationTest`. Quan sát test validation có dùng stub này không; đặt lại stubbing đúng nơi.
4. **Nhận diện instance:** tạo hai Mockito mock cùng interface, chỉ inject một mock vào service. Verify mock còn lại và xác định vì sao lỗi không phải `NotAMockException`.
5. **Fake có state:** biến fake local thành `static` dùng chung rồi thêm hai test giả định dữ liệu khác nhau. Xác định dependency giữa các test và đưa fake về vòng đời per-test.
6. **Khép scope:** bỏ `try-with-resources` của `MockedStatic` trong một bản thử nghiệm rồi dùng lại class static ở test khác. Phân tích vì sao scope rò có thể ảnh hưởng test tiếp theo cùng thread; khôi phục closure.
7. **Vòng đời annotations:** viết một class JUnit Jupiter có `@Mock` nhưng không có extension/openMocks; giải thích vì sao field null. Sau đó thêm đúng một cơ chế khởi tạo.
8. **Async:** bỏ `result.get(...)` trước `verify` rồi xem vì sao lỗi có thể xảy ra không ổn định. Sửa lại bằng completion, không dùng `Thread.sleep`.
9. **Executor cleanup:** bổ sung `awaitTermination` với timeout phù hợp nếu worker có khả năng sống lâu sau cancellation. Giải thích vì sao `shutdownNow` chỉ là yêu cầu ngắt.
10. **Spring context:** phác thảo hai integration test cùng thay đổi một singleton mutable. Chỉ ra khi nào cần reset singleton, khi nào tách test context, khi nào nên bỏ global state.
11. **Database:** thiết kế test tạo dữ liệu bằng khóa độc lập và cleanup, kể cả khi hai fork chạy song song. Những assertion nào không thể chứng minh bằng repository mock?
12. **Phân loại log:** ghép `WantedButNotInvoked`, `UnnecessaryStubbingException`, timeout và assertion về file còn tồn tại với nhóm nguyên nhân cần kiểm tra đầu tiên.
13. **Quy trình hồi quy:** lập bảng kết quả chạy riêng B, cặp A→B, cả class, cả module và parallel on/off. Sau khi sửa, dùng bảng ấy để giải thích vì sao nguyên nhân gốc đã được xử lý.

### Checklist trước khi báo “đã sửa lỗi suite-only”

- Có **cùng một test** chạy riêng pass nhưng chạy với test khác fail thật không?
- Đã lưu stack trace và môi trường của lần fail chưa?
- Có biến `static` mutable, singleton, fake, cache hoặc resource dùng chung không?
- `@BeforeEach` có chỉ tạo fixture, tránh stubbing thừa và giữ đúng instance không?
- Có dùng `MockitoExtension` hoặc `openMocks` **đúng một cách nhất quán** không?
- Mọi `MockedStatic`, `MockedConstruction` và session đã được đóng chưa?
- Có worker/callback/executor từ test trước còn sống không?
- `verify` có chạy **sau completion thực sự** của nhánh cần kiểm tra không?
- Parallel, `PER_CLASS`, fork JVM và Spring context caching có làm state được chia sẻ không?
- Database, Redis, broker, file, port và system properties có được cô lập/cleanup đúng không?
- Việc sửa có loại bỏ nguồn lỗi hay chỉ làm test chậm/chạy tuần tự hơn?
- Test đơn lẻ, cặp gây lỗi và toàn suite đã được đối chiếu theo cùng điều kiện chạy chưa?

**Tiêu chí hoàn thành:** người học nhận diện được bốn nhóm nguyên nhân chính của hiện tượng test chạy riêng thành công nhưng thất bại trong suite; biết dùng MockitoExtension, fixture per-test và scoped mocks đúng vòng đời; chủ động đồng bộ async trước verification; và lập được một quy trình tái hiện–thu hẹp–sửa–hồi quy dựa trên dữ liệu, không che lỗi bằng timing hoặc strictness lỏng.

**Ghi nhớ:** một unit test đáng tin phải **độc lập về dữ liệu, mock, thời gian và tài nguyên**. Khi test chỉ fail trong suite, hãy tìm **thứ gì từ test khác hoặc môi trường đã đi vào kịch bản hiện tại**: global state, mock sai instance, scope chưa đóng, worker chưa kết thúc hay tài nguyên ngoài. Sửa đúng ranh giới đó, giữ service thật, mock dependency vừa đủ và kiểm chứng sau một điểm hoàn tất rõ ràng.
