# Nhận diện tình huống cần thay lời gọi static hoặc new

## 1. Vì sao lời gọi `static` và `new` gây khó khăn cho unit test?

Khi viết unit test Java với Mockito, ta thường tạo **mock** cho các cộng tác viên được truyền qua constructor. Nhờ vậy, service thật vẫn chạy logic nghiệp vụ nhưng không cần database, network hoặc hệ thống gửi thông báo thật.

Tuy nhiên, mã nguồn cũ đôi khi **tự tìm phụ thuộc** ngay trong thân phương thức:

~~~java
class LegacyArchiveService {
    boolean archive(String reportId) {
        String objectKey = reportId + "/" + DateSource.today();
        LegacyArchiveClient client =
            new LegacyArchiveClient("https://archive.example.invalid");
        return client.upload(objectKey);
    }
}
~~~

Hai điểm khó kiểm soát ở đây là:

1. `DateSource.today()` là **lời gọi static**. Test không truyền được một `Clock` giả vào service để cố định ngày.
2. `new LegacyArchiveClient(...)` là **lệnh tạo object trực tiếp**. Test không thể đưa một mock đã tạo sẵn vào constructor của `LegacyArchiveService` để tránh gọi hệ thống lưu trữ ngoài.

Khi test gọi `archive(...)`, service có thể phụ thuộc vào ngày thực tế hoặc tạo client có khả năng I/O. Một unit test tốt cần **xác định ranh giới nào phải được cô lập**, thay vì mặc định mock mọi thứ xuất hiện trong mã.

Mockito có thể thay hành vi bằng **`mockStatic(...)`** và **`mockConstruction(...)`** trong các môi trường được hỗ trợ. Nhưng đây thường là công cụ để **xử lý ranh giới khó thay thế trong mã legacy**, không nên là lựa chọn đầu tiên cho thiết kế mới.

## 2. Nhận diện trường hợp nào thực sự cần thay thế

Không phải mọi `static` hoặc `new` đều là “mùi code” hay đều cần mock. Hãy xem vai trò của lời gọi trong hợp đồng test:

| Lời gọi trong production | Có nên thay khi unit test? | Lý do |
| --- | --- | --- |
| `LocalDate.now()`, `Instant.now()` hoặc helper static đọc đồng hồ | **Thường có**, nếu kết quả phụ thuộc thời gian. | Cố định ngày để test xác định, không phụ thuộc giờ máy. Ưu tiên inject `Clock` nếu sửa code được. |
| `UUID.randomUUID()` hoặc helper sinh mã ngẫu nhiên | **Có thể**, nếu cần khẳng định mã cụ thể. | Ưu tiên inject `Supplier<UUID>` hoặc trình tạo ID. |
| Static helper gọi network, file hoặc trạng thái toàn cục | **Thường có**, khi test không nên chạm hạ tầng. | Cô lập tác động ngoài và lỗi khó tái hiện. |
| `new LegacyHttpClient(...)`, `new DatabaseConnector(...)` | **Thường có** với mã legacy không inject được phụ thuộc. | Tránh thực thi I/O thực, kiểm soát kết quả và exception. |
| `Math.max(a, b)`, `Objects.requireNonNull(x)` | **Không** trong test thông thường. | Hàm thuần, xác định; thay bằng mock thường làm test vô nghĩa. |
| `new Money(100, "VND")`, `new ArrayList<>()` | **Không**, trừ yêu cầu đặc biệt. | Đây là tạo dữ liệu/collection, không phải ranh giới tích hợp cần cô lập. |
| `new Order(...)` hoặc `new PaymentRequest(...)` | **Không** nếu chỉ là đối tượng miền. | Nên assert nội dung object, không thay cơ chế tạo object. |
| `System.currentTimeMillis()` hoặc class chuẩn JDK khó can thiệp | Ưu tiên **đổi thiết kế để inject nguồn thời gian**. | Không phải mọi lời gọi JVM/JDK đều thích hợp hoặc hỗ trợ interception. |

**Quy tắc thực dụng:** chỉ cân nhắc mock static/constructor khi lời gọi tạo **tính không xác định**, **tác động phụ**, **phụ thuộc bên ngoài**, hoặc **kết quả khó tạo bằng dữ liệu test**, mà hiện tại không có đường inject thay thế.

Một hàm static thuần trả cùng kết quả cho cùng đầu vào thường nên chạy thật trong unit test. Khi đầu vào cố định và mọi thứ chạy trong bộ nhớ, bản thân `new` không phải vấn đề.

## 3. Trước khi mock: xác định đâu là đơn vị đang kiểm thử

Xét ba mục tiêu khác nhau:

- **Kiểm thử quy tắc của service:** cần chạy `LegacyArchiveService` thật, còn ngày hoặc client ngoài có thể giả lập.
- **Kiểm thử logic tạo object key:** chỉ cần assert tên object key khi thời gian cố định; không cần bắt chước toàn bộ client.
- **Kiểm thử chính `LegacyArchiveClient`:** cần chạy client thật trong **integration/contract test** phù hợp, không dùng một mock của chính client để tự chứng minh hoạt động.

Sơ đồ ranh giới trong unit test:

~~~text
               JUnit / Mockito
                     |
           LegacyArchiveService thật
                 /         \
                v           v
     DateSource.today()   new LegacyArchiveClient(...)
        [static mock]         [construction mock]
                \           /
                  Assertion
          (key, kết quả, tương tác)
~~~

Một test kiểu này có thể chứng minh **service xử lý đúng phản hồi giả lập**. Nó **không chứng minh** client thật kết nối được, constructor thực cấu hình đúng tài nguyên, hay server chấp nhận dữ liệu.

## 4. Công cụ Mockito: `MockedStatic` và `MockedConstruction`

### Thay lời gọi static bằng `mockStatic(...)`

~~~java
try (MockedStatic<DateSource> dates =
         mockStatic(DateSource.class)) {

    dates.when(DateSource::today)
         .thenReturn(LocalDate.of(2030, 1, 15));

    assertEquals(LocalDate.of(2030, 1, 15),
                 DateSource.today());
    dates.verify(DateSource::today);
}
~~~

`MockedStatic<DateSource>` là một **scope**. Khi scope còn mở, những lời gọi static phù hợp trên thread mà nó được tạo được Mockito điều khiển. `try-with-resources` gọi `close()` ở cuối khối, giúp khôi phục hành vi thông thường và tránh test khác bị ảnh hưởng.

**Không dùng** `verify(DateSource.class)` như verification của một mock instance. Với static mocking, API cần dùng là `dates.verify(() -> DateSource.method(...))` hoặc method reference tương ứng.

### Thay việc tạo object bằng `mockConstruction(...)`

~~~java
try (MockedConstruction<LegacyArchiveClient> clients =
         mockConstruction(LegacyArchiveClient.class,
             (clientMock, context) -> {
                 when(clientMock.upload(anyString()))
                     .thenReturn(true);
             })) {

    // Bất kỳ new LegacyArchiveClient(...) phù hợp trong scope
    // trên thread hiện tại tạo ra một constructed mock.

    LegacyArchiveClient client =
        new LegacyArchiveClient("https://archive.example.invalid");
    assertTrue(client.upload("INV-8/2030-01-15"));
    assertEquals(1, clients.constructed().size());
}
~~~

`mockConstruction(...)` không trả một client duy nhất. Nó trả một **bộ quản lý scope**; mỗi lần khởi tạo class được theo dõi trong scope có thể tạo ra một mock mới. `clients.constructed()` cung cấp danh sách các instance đã được tạo theo cơ chế constructor mocking trong scope đó.

Constructor interception không nên được hiểu là chặn được **mọi dạng tạo đối tượng trong JVM**, kể cả trước khi scope mở hoặc trên mọi thread. Việc mock constructor còn phụ thuộc mock maker, khả năng instrumentation của JVM và phạm vi thực thi được hỗ trợ.

## 5. Ví dụ JUnit 5/Mockito tự chứa: khi cần thay cả `static` lẫn `new`

Ví dụ sau dùng **Java 17**, **JUnit Jupiter** và **Mockito 5**. Một dự án Maven có test runner hỗ trợ JUnit Jupiter có thể dùng dependency minh họa:

~~~xml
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
~~~

Đây là các phiên bản **tham khảo được ghim**, không phải tuyên bố bản mới nhất. Với các JVM/kiểu triển khai Mockito không hỗ trợ inline instrumentation, static hoặc construction mocking có thể không khả dụng; phần 9 bàn về cách lựa chọn và xử lý giới hạn này.

Tạo file `src/test/java/demo/StaticAndConstructionBoundaryTest.java`:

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
class StaticAndConstructionBoundaryTest {

    private static final String ENDPOINT =
        "https://archive.example.invalid";
    private static final LocalDate FIXED_DATE =
        LocalDate.of(2030, 1, 15);

    // Nguồn thời gian static: khó điều khiển khi code legacy gọi trực tiếp.
    static class DateSource {
        static LocalDate today() {
            return LocalDate.now(ZoneOffset.UTC);
        }
    }

    // Class bên ngoài do service trực tiếp tạo bằng new.
    static class LegacyArchiveClient {
        private final String endpoint;

        LegacyArchiveClient(String endpoint) {
            this.endpoint = endpoint;
        }

        boolean upload(String objectKey) {
            // Mã minh họa: không được gọi thật trong unit test.
            throw new IllegalStateException(
                "Không gọi client thật trong unit test: " + endpoint);
        }
    }

    static final class LegacyArchiveService {
        private final String endpoint;

        LegacyArchiveService(String endpoint) {
            this.endpoint = endpoint;
        }

        String objectKey(String reportId) {
            return reportId + "/" + DateSource.today();
        }

        boolean archive(String reportId) {
            if (reportId == null || reportId.isBlank()) {
                throw new IllegalArgumentException(
                    "reportId không hợp lệ");
            }

            String key = objectKey(reportId);
            LegacyArchiveClient client =
                new LegacyArchiveClient(endpoint);
            return client.upload(key);
        }
    }

    // Thiết kế có inject dependency để so sánh.
    interface ArchivePort {
        boolean upload(String objectKey);
    }

    static final class RefactoredArchiveService {
        private final Clock clock;
        private final ArchivePort port;

        RefactoredArchiveService(Clock clock, ArchivePort port) {
            this.clock = clock;
            this.port = port;
        }

        boolean archive(String reportId) {
            String key = reportId + "/" + LocalDate.now(clock);
            return port.upload(key);
        }
    }

    @Mock ArchivePort archivePort;

    @Test
    void staticMockMakesDateDependentKeyDeterministic() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedStatic<DateSource> dates =
                 mockStatic(DateSource.class)) {

            dates.when(DateSource::today).thenReturn(FIXED_DATE);

            assertEquals("INV-8/2030-01-15",
                         service.objectKey("INV-8"));
            dates.verify(DateSource::today, times(1));
        }
    }

    @Test
    void constructorMockAvoidsRealClientAndInspectsItsArguments() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedStatic<DateSource> dates =
                 mockStatic(DateSource.class);
             MockedConstruction<LegacyArchiveClient> clients =
                 mockConstruction(LegacyArchiveClient.class,
                     (clientMock, context) -> {
                         assertEquals(List.of(ENDPOINT),
                                      context.arguments());
                         when(clientMock.upload(anyString()))
                             .thenReturn(true);
                     })) {

            dates.when(DateSource::today).thenReturn(FIXED_DATE);

            assertTrue(service.archive("INV-8"));

            assertEquals(1, clients.constructed().size());
            LegacyArchiveClient created =
                clients.constructed().get(0);

            verify(created).upload("INV-8/2030-01-15");
            dates.verify(DateSource::today);
        }
    }

    @Test
    void mockedConstructedClientCanSimulateRemoteFailure() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedConstruction<LegacyArchiveClient> clients =
                 mockConstruction(LegacyArchiveClient.class,
                     (clientMock, context) ->
                         when(clientMock.upload(anyString()))
                             .thenThrow(new IllegalStateException(
                                 "Archive unavailable")))) {

            IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.archive("INV-9"));

            assertEquals("Archive unavailable", error.getMessage());
            assertEquals(1, clients.constructed().size());
        }
    }

    @Test
    void invalidRequestDoesNotCreateClient() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedConstruction<LegacyArchiveClient> clients =
                 mockConstruction(LegacyArchiveClient.class)) {

            assertThrows(IllegalArgumentException.class,
                () -> service.archive(" "));
            assertTrue(clients.constructed().isEmpty());
        }
    }

    @Test
    void dependencyInjectionUsuallyNeedsNoStaticOrConstructionMock() {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2030-01-15T12:00:00Z"),
            ZoneOffset.UTC);

        when(archivePort.upload("INV-10/2030-01-15"))
            .thenReturn(true);

        RefactoredArchiveService service =
            new RefactoredArchiveService(fixedClock, archivePort);

        assertTrue(service.archive("INV-10"));
        verify(archivePort).upload("INV-10/2030-01-15");
    }
}
~~~

Với Maven Surefire đã hỗ trợ JUnit Jupiter, có thể chạy:

~~~powershell
mvn -Dtest=StaticAndConstructionBoundaryTest test
~~~

Kết quả kỳ vọng của ví dụ là **5 test, 0 failures, 0 errors** khi môi trường hỗ trợ static và construction mocking. Bài học này không yêu cầu thực thi build trong quá trình tạo nội dung.

### Đọc hiểu từng test

1. **Cố định ngày:** test đầu chỉ cần `mockStatic(DateSource.class)` vì mục tiêu là định dạng `objectKey`. Không tạo hay mock client để kiểm tra một helper không sử dụng client.
2. **Cô lập constructor và I/O:** test thứ hai cần cả ngày cố định và client giả. Callback khởi tạo của `mockConstruction` xác nhận constructor nhận đúng endpoint; `constructed()` cho phép lấy mock thực sự được service tạo ra để `verify(upload)`.
3. **Mô phỏng lỗi:** test thứ ba cấu hình method `upload` trên mỗi constructed mock để ném ngoại lệ. Vì service không bắt exception, lỗi được truyền cho người gọi. Đây là **lỗi từ thao tác upload giả**, không phải thử constructor thật.
4. **Không tạo client trên input sai:** test thứ tư mở construction scope rồi assert không có instance nào được tạo. Điều này có ý nghĩa nếu hợp đồng yêu cầu validation trước bất kỳ thao tác ra ngoài nào.
5. **Thiết kế lại:** test cuối inject `Clock` và `ArchivePort`. Không cần `mockStatic` hay `mockConstruction`, và dependency mock nằm rõ trong constructor service.

## 6. Chọn đúng phạm vi và cách kiểm tra tương tác

### Với static mocking

Khi sử dụng `MockedStatic<T>`, hãy lưu handle, stub và verify **trên handle đó**:

~~~java
try (MockedStatic<DateSource> dates = mockStatic(DateSource.class)) {
    dates.when(DateSource::today).thenReturn(FIXED_DATE);

    service.objectKey("INV-8");

    dates.verify(DateSource::today);
}
~~~

Không mở `mockStatic(DateSource.class)` trong `@BeforeAll` rồi để nó tồn tại qua nhiều test nếu không có yêu cầu rất đặc biệt. Nếu quên `close()`, việc mock static có thể ảnh hưởng những lời gọi khác trên cùng thread; các test chạy theo thứ tự khác nhau có thể hành xử khó dự đoán.

Một static mock thông thường không gọi thật tất cả phương thức static chưa stub của class được mock; nó áp dụng câu trả lời mặc định cho những lời gọi không có stub phù hợp. Nếu chỉ cần thay **một** hành vi trong một helper có nhiều phương thức, cân nhắc tác động lên các phương thức static khác hoặc dùng thiết kế cho phép inject.

### Với construction mocking

`MockedConstruction<T>.constructed()` cho biết **các constructed mocks xuất hiện trong scope**, không có nghĩa mọi `new T(...)` trong toàn bộ JVM đã bị thay thế. Để kiểm tra tham số constructor, dùng `context.arguments()` trong initializer; để kiểm tra hành vi đối tượng, lấy instance từ `constructed()` rồi dùng `verify(...)`.

Ví dụ:

~~~java
try (MockedConstruction<LegacyArchiveClient> clients =
         mockConstruction(LegacyArchiveClient.class,
             (clientMock, context) -> {
                 assertEquals(1, context.arguments().size());
                 assertEquals(ENDPOINT, context.arguments().get(0));
                 when(clientMock.upload(anyString())).thenReturn(true);
             })) {

    service.archive("INV-8");
    assertEquals(1, clients.constructed().size());
    verify(clients.constructed().get(0)).upload(anyString());
}
~~~

Đây là cách kiểm tra **lời gọi ra ranh giới** khi yêu cầu nghiệp vụ thật sự cần biết nó đã xảy ra. Nếu service có thể thay client bằng một factory tương đương mà kết quả không đổi, một assertion dựa quá chặt vào `new` và số lần tạo sẽ làm test dễ vỡ.

### Scope không tự lan qua mọi thread

Static và construction mocks của Mockito có **phạm vi theo thread tạo scope** trong các cơ chế thường dùng. Nếu production code tạo một thread khác rồi gọi `DateSource.today()` hoặc `new LegacyArchiveClient(...)` ở đó, đừng mặc định scope trong test thread sẽ intercept được.

Với tác vụ đa luồng, tương tác bất đồng bộ hoặc gọi constructor trong callback chạy ở executor thật, ưu tiên thiết kế inject `Clock`, factory hoặc client qua interface, và dùng test phù hợp để kiểm tra bất đồng bộ. Không sửa test bằng cách mở scope toàn cục hoặc trông chờ thứ tự chạy ngẫu nhiên.

## 7. Khi nào nên refactor thay vì dùng mock static/constructor?

Một unit test dễ bảo trì thường có các phụ thuộc **hiển thị trong constructor**:

~~~java
interface ArchivePort {
    boolean upload(String objectKey);
}

final class ArchiveService {
    private final Clock clock;
    private final ArchivePort port;

    ArchiveService(Clock clock, ArchivePort port) {
        this.clock = clock;
        this.port = port;
    }

    boolean archive(String reportId) {
        String key = reportId + "/" + LocalDate.now(clock);
        return port.upload(key);
    }
}
~~~

Đây là **phiên bản thiết kế độc lập** để so sánh, không phải đoạn cần chèn thêm vào file test có class `RefactoredArchiveService` sẵn. Với thiết kế này:

- Test dùng `Clock.fixed(...)` để cố định ngày; không mock một method static của JDK.
- Test dùng `@Mock ArchivePort` hoặc một fake in-memory; không cần intercept `new` của client.
- Production có thể truyền adapter thật vào `ArchivePort` và một `Clock.systemUTC()`.
- Một test tích hợp riêng kiểm tra adapter thật sử dụng endpoint, authentication, serialization hoặc network như cam kết.

Nếu client cần một instance mới cho mỗi yêu cầu, có thể inject một **factory** như `ArchiveClientFactory` hoặc `Supplier<ArchiveClient>`. Lúc đó test mock factory và client mà không mock constructor bằng instrumentation.

**Không cần refactor mọi `new`:** tạo DTO, collection, value object hoặc đối tượng chứa quy tắc nghiệp vụ thuần túy ngay trong service là cách Java thông thường. Chỉ cần tách **phụ thuộc có tác động ngoài hoặc không xác định** để test kiểm soát được.

## 8. Static mocking và constructor mocking không thay thế cho các test khác

| Tình huống cần kiểm tra | Test thích hợp | Vì sao |
| --- | --- | --- |
| Service tạo đúng key theo một ngày định trước | Unit test với `Clock.fixed` hoặc scoped `MockedStatic`. | Kiểm tra logic tạo key một cách xác định. |
| Service gửi đúng dữ liệu qua cổng archive | Unit test với mock `ArchivePort` hoặc construction mock trong mã legacy. | Kiểm tra tương tác tại ranh giới. |
| Client thật serialize dữ liệu và gọi đúng HTTP endpoint | Integration/contract test với adapter thật và server kiểm thử. | Mock không thực hiện HTTP thực. |
| Constructor thật cấu hình TLS, credential hoặc kết nối | Integration test cho implementation thật. | Construction mock bỏ qua logic khởi tạo cần xác nhận. |
| Logic xử lý race, timeout hay gọi ở worker thread | Test bất đồng bộ/integration test có đồng bộ hóa phù hợp. | Scoped mocking có giới hạn thread và không tự chứng minh lịch trình. |

**Đặc biệt:** `mockConstruction(...)` có thể **không chạy constructor thật** của instance được mock trong scope. Một test pass nhờ construction mocking **không chứng minh** constructor có thể chạy thành công với cấu hình production. Nếu mục tiêu là kiểm thử constructor, hãy tạo object thật trong bài test riêng, không thay constructor của đối tượng đang được kiểm thử.

## 9. Điều kiện môi trường và các giới hạn kỹ thuật

Với Mockito hiện đại trên **JVM desktop được hỗ trợ**, static và constructor mocking thường dựa trên **inline mock maker** và cơ chế bytecode instrumentation. Mockito 5 sử dụng inline mock maker làm mặc định trong nhiều cấu hình JVM thông dụng, nhưng **không phải mọi runtime** đều hỗ trợ giống nhau, chẳng hạn một số môi trường Android, JVM bị hạn chế instrumentation hoặc cấu hình mock maker khác.

Các lỗi như *static mocks are not supported* hoặc *mock maker does not support construction mocks* gợi ý bạn cần kiểm tra phiên bản Mockito, JDK, cấu hình mock maker và khả năng gắn Java agent của môi trường. Không nên tự động thêm dependency hoặc cấu hình instrumentation tùy tiện chỉ để khiến một test phụ thuộc vào static mocking chạy được.

Một số giới hạn cần nhớ:

- **Chỉ áp dụng trong scope:** lời gọi đã xảy ra trước `mockStatic/mockConstruction` không được viết lại lịch sử.
- **Theo thread:** không giả định thay được lời gọi từ thread khác.
- **Static initializer:** mocking không phải cách an toàn để vô hiệu hóa mọi static initialization vốn đã xảy ra hoặc có thể xảy ra khi JVM tải class.
- **Static final constant:** hằng compile-time như `public static final String BASE = "x"` thường được compiler inline, không phải lời gọi method để `mockStatic` can thiệp.
- **Mã JDK đặc biệt:** không mặc định mọi class/method của thư viện chuẩn đều thích hợp hoặc cho phép mock; thay nguồn thời gian/ngẫu nhiên bằng abstraction thường rõ ràng hơn.
- **Không che phủ contract thật:** mock static/constructor chỉ xác nhận cách service gọi dependency trong unit test.

Tài liệu test nên mô tả rõ **vì sao** phải dùng interception. Nếu dự án còn chỉnh sửa được mã production, việc chuyển sang constructor injection thường đem lại khả năng kiểm thử và kiến trúc minh bạch hơn.

## 10. Những lỗi và hiểu nhầm thường gặp

| Dấu hiệu | Hiểu nhầm hoặc nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Test đổi kết quả tùy ngày chạy | Gọi clock static thật hoặc dùng `LocalDate.now()` trực tiếp. | Inject `Clock`; nếu đang kẹt với legacy thì dùng `MockedStatic` scoped. |
| Unit test vô tình kết nối mạng | Service tự `new` client thật. | Inject interface/factory, hoặc `mockConstruction` giới hạn scope. |
| Sau một test, helper static vẫn bị mock | Quên `close()` static mock. | Dùng `try-with-resources` trong từng test. |
| `verify(mock)` không thấy lời gọi static | Static method không được xác minh qua instance mock. | Dùng `MockedStatic.verify(...)`. |
| `constructed().isEmpty()` dù service gọi client | Client có thể được tạo ở thread khác, trước scope hoặc không đúng class được intercept. | Xác định đúng luồng/scope/class; cân nhắc inject factory. |
| Test chạy xanh nhưng constructor thật lỗi | Constructor mock không chạy logic khởi tạo thật. | Kiểm thử constructor/adapter thật ở cấp tích hợp. |
| Cần mock cả `Math.max` và `new ArrayList` | Cô lập quá mức các phép toán hoặc dữ liệu thuần. | Để các phần này chạy thật; chỉ mock ranh giới không xác định. |
| Test khó đọc vì nhiều static/constructor scope lồng nhau | Service phụ thuộc ngầm vào nhiều nguồn bên ngoài. | Ưu tiên refactor sang dependency injection và tách trách nhiệm. |
| Static test chạy được một mình nhưng lỗi khi chạy song song | Scope, thread hoặc cấu hình test làm giả định không còn đúng. | Giữ scope ngắn, không chia sẻ handle, kiểm tra phạm vi thread và mock maker. |

## 11. Bài luyện tập và checklist quyết định

Thực hành với `StaticAndConstructionBoundaryTest`:

1. Trong `staticMockMakesDateDependentKeyDeterministic`, đổi `FIXED_DATE` thành ngày khác và cập nhật key mong đợi. Giải thích vì sao test không phụ thuộc ngày thực tế.
2. Trong `constructorMockAvoidsRealClientAndInspectsItsArguments`, thay endpoint truyền cho `LegacyArchiveService` nhưng vẫn giữ assertion `context.arguments()` cũ. Quan sát lỗi và xác định đúng tham số constructor phải nhận.
3. Bỏ construction scope của test thứ hai trong một thử nghiệm riêng: client thật sẽ chạy `upload(...)` và ném exception mô phỏng tác động bên ngoài; khôi phục scope sau khi quan sát. **Không thực hiện thử nghiệm này nếu client thật của ứng dụng có thể gọi network hoặc ghi dữ liệu**.
4. Cấu hình constructed mock để `upload(...)` trả `false`, rồi kiểm tra service trả `false`. Đừng đổi verification thành mặc định “thành công” nếu cổng đã từ chối.
5. Viết thêm test kiểm tra `LegacyArchiveService.archive(" ")`: phải ném `IllegalArgumentException` và không tạo client. Xem việc xác minh số constructor có thực sự thuộc hợp đồng của service hay không.
6. So sánh test dùng `Clock.fixed` + `@Mock ArchivePort` với test dùng cả `MockedStatic` và `MockedConstruction`. Đánh giá khả năng hiểu code, lỗi khi đổi implementation và lượng cấu hình.

Trước khi quyết định dùng static/constructor mocking, tự hỏi:

- **Có phụ thuộc ngoài hoặc nguồn không xác định nào thật sự cần cô lập không?**
- **Có thể truyền `Clock`, `Supplier`, interface hoặc factory qua constructor thay vì intercept không?**
- **Đây là unit test của service hay integration test của client/constructor thật?**
- **Mockito/JVM hiện tại hỗ trợ instrumentation và các lời gọi có nằm cùng thread/scope không?**
- **Assertion đang xác nhận kết quả nghiệp vụ hay vô tình khóa chặt vào việc service dùng `static`/`new`?**

**Tiêu chí hoàn thành:** người học biết nhìn vào mã Java và phân biệt một `static` thuần hoặc `new` tạo value object với **lời gọi khó kiểm soát cần thay thế**; biết vai trò của `MockedStatic`/`MockedConstruction` và `try-with-resources`; biết khi nào nên ưu tiên inject `Clock`, interface hoặc factory để unit test ổn định.

**Ghi nhớ:** không phải `static` hay `new` nào cũng cần mock. Chỉ thay những lời gọi gây phụ thuộc thời gian, randomness, I/O hoặc side effect mà test cần cô lập. Với mã legacy, `mockStatic` và `mockConstruction` giúp dựng tình huống có kiểm soát; với thiết kế mới, dependency injection thường rõ ràng và ít khiến test dễ vỡ khi refactor hơn.
