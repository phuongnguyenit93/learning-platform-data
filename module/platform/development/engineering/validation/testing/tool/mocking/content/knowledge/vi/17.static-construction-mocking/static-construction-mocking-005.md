# Phạm vi luồng và rủi ro khi static mock đi qua luồng khác

## 1. Vấn đề: test đang mock static nhưng tác vụ lại chạy ở thread khác

Trong Java, một lời gọi `static` đôi khi lấy thời gian hiện tại, mã vùng, tham số cấu hình hoặc truy cập một hệ thống ngoài. Với mã cũ chưa thể truyền phụ thuộc qua constructor, Mockito cho phép thay hành vi static bằng `mockStatic(...)`. Công cụ này hữu ích để cô lập unit test, nhưng phải hiểu đúng **phạm vi luồng (thread scope)**.

Xét một service tạo nhãn định tuyến:

~~~java
final class RegionFlags {
    static String region() {
        return "REAL";
    }
}

final class RoutingService {
    String route() {
        return "route:" + RegionFlags.region();
    }
}
~~~

Trong test chạy tuần tự trên một thread, ta có thể làm:

~~~java
RoutingService service = new RoutingService();

try (MockedStatic<RegionFlags> flags =
         Mockito.mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");

    assertEquals("route:TEST", service.route());
}
~~~

Nhưng nếu `RoutingService.route()` được chạy trong một `ExecutorService` trên **thread khác**, static mock đang mở trong thread của test **không tự đi theo** lời gọi đó. Ở các phiên bản Mockito hỗ trợ scoped static mocking, controller của `MockedStatic` là **thread-local**: các lời gọi trên thread đã đăng ký được intercept; lời gọi từ thread khác không tự bị intercept bởi cùng scope.

Vì vậy, trong ví dụ này, một tác vụ khác thread thường nhìn thấy `RegionFlags.region()` thật và trả `"REAL"`, không phải `"TEST"`. Với hệ thống thật, hậu quả nghiêm trọng hơn một assertion sai: tác vụ nền có thể đọc giờ thực, truy cập cấu hình toàn cục hoặc gọi I/O mà unit test tưởng đã cô lập.

**Ý chính:** `mockStatic` không phải công tắc toàn cục “thay mọi lời gọi static của class trên toàn JVM”. Nó là một phạm vi mô phỏng có vòng đời và thread sở hữu cụ thể.

## 2. Vòng đời của `MockedStatic`

Một mẫu chuẩn:

~~~java
try (MockedStatic<RegionFlags> flags =
         mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");
    // Gọi logic cần kiểm thử trên thread đã tạo scope.
}
// Scope được đóng ở đây; hành vi static thông thường trở lại.
~~~

`MockedStatic<T>` implements `AutoCloseable`, nên `try-with-resources` bảo đảm gọi `close()` ngay cả khi assertion ném exception. Handle này **không được coi là đối tượng an toàn để dùng tùy tiện từ nhiều thread**: việc cấu hình, verify và đóng scope nên được thực hiện trên thread đã tạo nó.

Nhìn theo trục thời gian:

~~~text
JUnit test thread (A)                  Executor worker thread (B)
-------------------------             ----------------------------
mockStatic(RegionFlags.class)
  |
  | when(region()).thenReturn("TEST")
  |
  | service.route()
  | -> region() là "TEST"
  |
  | supplyAsync(service::route)  -----> service.route()
  |                                     -> region() là "REAL"
  | <------------- future result ------|
  |
close static mock
  |
service.route()
-> region() là "REAL"
~~~

Đây là ví dụ với implementation thật **cố định** trả `"REAL"` để quan sát rõ chênh lệch. Nếu static method thực tế đọc môi trường hoặc gọi mạng, hành vi ở thread B có thể không ổn định, có side effect hoặc thất bại khác nhau giữa các máy.

### Những điều scope bảo đảm và không bảo đảm

| Tình huống | Điều có thể trông đợi |
| --- | --- |
| Lời gọi `RegionFlags.region()` trên thread A, trong scope và khớp stub | Nhận `"TEST"`. |
| Lời gọi trên thread A sau khi scope đã `close()` | Chạy phương thức static thật. |
| Lời gọi trên thread B khi chỉ thread A mở scope | Không thừa hưởng static mock của A; thường chạy phương thức thật. |
| Thread B tự mở `mockStatic(RegionFlags.class)` của mình | Scope riêng trên B áp dụng cho các lời gọi trên B trong vòng đời đó. |
| Test chuyển chính handle `MockedStatic` từ A sang B | Không phải phương án an toàn/hợp lệ để “truyền scope”. |
| Một tác vụ bắt đầu sau khi thread A đã đóng scope | Không còn scope của A; không thể kỳ vọng stubbing trước đó còn hiệu lực. |

**Không nhầm scope với thời gian:** việc scope còn mở **chưa đủ** nếu lời gọi cần intercept xảy ra trên một thread khác.

## 3. Ví dụ JUnit 5 và Mockito tự chứa: quan sát khác biệt giữa hai thread

Bài thực hành dưới đây sử dụng **Java 17**, JUnit Jupiter và Mockito 5 trên JVM hỗ trợ inline mock maker. Với Maven, có thể khai báo:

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

Các phiên bản chỉ mang tính minh họa, không khẳng định là bản mới nhất. Static mocking cần runtime và mock maker tương thích. Test dùng một `ExecutorService` do chính test quản lý thay vì ngầm chạy trên `ForkJoinPool.commonPool()`, nhờ đó biết rõ tác vụ thực sự ở thread khác.

Tạo file `src/test/java/demo/StaticMockThreadScopeTest.java`:

~~~java
package demo;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class StaticMockThreadScopeTest {

    static final class RegionFlags {
        static String region() {
            // Dùng hằng để test không phụ thuộc OS/time/network.
            return "REAL";
        }
    }

    static final class RoutingService {
        String route() {
            return "route:" + RegionFlags.region();
        }

        CompletableFuture<String> routeAsync(Executor executor) {
            return CompletableFuture.supplyAsync(this::route, executor);
        }
    }

    interface RegionProvider {
        String region();
    }

    static final class InjectedRoutingService {
        private final RegionProvider provider;

        InjectedRoutingService(RegionProvider provider) {
            this.provider = provider;
        }

        String route() {
            return "route:" + provider.region();
        }

        CompletableFuture<String> routeAsync(Executor executor) {
            return CompletableFuture.supplyAsync(this::route, executor);
        }
    }

    @Mock
    RegionProvider regionProvider;

    @Test
    void staticMockAppliesOnOwnerThreadAndRestoresAfterClose() {
        RoutingService service = new RoutingService();

        assertEquals("route:REAL", service.route());

        try (MockedStatic<RegionFlags> flags =
                 mockStatic(RegionFlags.class)) {
            flags.when(RegionFlags::region).thenReturn("TEST");

            assertEquals("route:TEST", service.route());
            flags.verify(RegionFlags::region, times(1));
        }

        assertEquals("route:REAL", service.route());
    }

    @Test
    void staticMockOnTestThreadDoesNotApplyOnWorkerThread()
            throws Exception {

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            RoutingService service = new RoutingService();

            try (MockedStatic<RegionFlags> flags =
                     mockStatic(RegionFlags.class)) {
                flags.when(RegionFlags::region).thenReturn("TEST");

                // Lời gọi trên thread sở hữu scope nhận giá trị mock.
                assertEquals("route:TEST", service.route());

                // Callable chạy trên worker thread, không nhận scope.
                String asynchronous =
                    service.routeAsync(worker)
                           .get(5, TimeUnit.SECONDS);

                assertEquals("route:REAL", asynchronous);

                // Chỉ có một lần gọi trên thread đang theo dõi scope.
                flags.verify(RegionFlags::region, times(1));
            }
        } finally {
            worker.shutdownNow();
        }
    }

    @Test
    void scopeCreatedInsideWorkerAppliesInsideThatWorker()
            throws Exception {

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            RoutingService service = new RoutingService();

            Future<String> result = worker.submit(() -> {
                // Tạo, dùng, verify và đóng scope trên cùng worker.
                try (MockedStatic<RegionFlags> flags =
                         mockStatic(RegionFlags.class)) {
                    flags.when(RegionFlags::region).thenReturn("WORKER");

                    String label = service.route();
                    flags.verify(RegionFlags::region, times(1));
                    return label;
                }
            });

            assertEquals("route:WORKER",
                         result.get(5, TimeUnit.SECONDS));

            // Test thread không mở static mock nên chạy thật.
            assertEquals("route:REAL", service.route());
        } finally {
            worker.shutdownNow();
        }
    }

    @Test
    void injectedProviderWorksAcrossExecutorBoundary()
            throws Exception {

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            // Một mock dependency bình thường được inject vào service.
            when(regionProvider.region()).thenReturn("TEST");

            InjectedRoutingService service =
                new InjectedRoutingService(regionProvider);

            String result =
                service.routeAsync(worker).get(5, TimeUnit.SECONDS);

            assertEquals("route:TEST", result);

            // Chỉ verify sau khi future hoàn thành.
            verify(regionProvider).region();
        } finally {
            worker.shutdownNow();
        }
    }
}
~~~

Các kịch bản minh họa bốn ý riêng:

1. **Scope trên thread hiện tại:** lời gọi static được stub trong khối `try`, còn sau `close()` thì trả về giá trị thật.
2. **Không tự đi qua executor:** thread A đã bật mock nhưng thread B chạy `RegionFlags.region()` thật, ngay cả khi scope của A chưa đóng.
3. **Tạo scope đúng thread:** khi việc cần mô phỏng diễn ra ở B, test có thể mở scope ngay trong tác vụ chạy trên B; cần đóng scope tại đó. Đây là kỹ thuật minh họa giới hạn, **không phải** lý do để rải `mockStatic` vào production code.
4. **Dependency injection:** một `RegionProvider` được truyền trực tiếp cho service, nên service nhận cùng dependency khi chạy trong executor mà không cần truyền thread-local static mock.

Test cuối chỉ tạo một lời gọi trên worker rồi mới verify từ thread test **sau khi `Future.get(...)` hoàn thành**. Với unit test đa luồng, tránh đồng thời stubbing/verification trên một mock trong khi các thread vẫn đang thay đổi lịch sử tương tác; hãy đồng bộ thời điểm kiểm tra rõ ràng.

Chạy ví dụ trong dự án Maven đã cấu hình Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=StaticMockThreadScopeTest test
~~~

Kết quả kỳ vọng khi môi trường hỗ trợ là **4 tests, 0 failures, 0 errors**. Đây là kết quả dự kiến dựa trên mã minh họa, không phải tuyên bố đã chạy test trong workspace hiện tại.

## 4. Vì sao `CompletableFuture` dễ làm test hiểu sai?

Xét đoạn:

~~~java
try (MockedStatic<RegionFlags> flags =
         mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");

    CompletableFuture<String> pending =
        CompletableFuture.supplyAsync(service::route);

    assertEquals("route:TEST", pending.join()); // Giả định SAI!
}
~~~

Đây là ví dụ **cố ý thể hiện kỳ vọng không hợp lệ**. `CompletableFuture.supplyAsync(...)` không có `Executor` thường chạy trên executor mặc định, ví dụ common pool, nên không có cơ sở để tin rằng callback của nó chạy trên thread đã mở `MockedStatic`. Do đó, assertion giả định mọi lần đều trả `"route:TEST"` là sai về mô hình.

Ngay cả khi cả hai đoạn mã được viết **nằm trong cùng khối `try`**, chúng không nhất thiết được thực thi trên cùng thread. Scope của `MockedStatic` không phải một giá trị truyền ngầm theo cây lời gọi bất đồng bộ.

Không khắc phục bằng các cách sau:

- Thêm `Thread.sleep(...)` trước assertion và hy vọng scope được áp dụng.
- Tăng timeout để “cho mock kịp có hiệu lực”.
- Chuyển một handle `MockedStatic` sang worker và gọi `when/verify/close` từ đó.
- Cho test phụ thuộc tình cờ `supplyAsync` chạy inline hay trong cùng thread.

Đúng hơn, **đưa sự phụ thuộc ra ngoài qua constructor**, hoặc nếu bắt buộc kiểm thử legacy static call trên worker, tạo scope ngay trong worker được quản lý ở test và đóng tại đó.

### Với `thenApply`, `thenApplyAsync` và callback

Cách chọn scheduler ảnh hưởng nơi code thực thi:

| Cách chạy | Có bảo đảm chạy trên thread đã mở static mock không? |
| --- | --- |
| Gọi method trực tiếp trên test thread | Có, nếu chính method tiếp tục chạy trên thread này. |
| `CompletableFuture.supplyAsync(...)` | Không. Thông thường chạy trên executor khác. |
| `thenApplyAsync(...)` | Không. Chủ động lên lịch tác vụ trên executor. |
| `thenApply(...)` không có `Async` | Không nên coi là bảo đảm luôn chạy trên một thread cố định; nơi chạy phụ thuộc trạng thái future và thread hoàn tất bước trước. |
| `ExecutorService.submit(...)` | Không thừa hưởng scope của thread gửi tác vụ. |
| Callback được thư viện mạng gọi trên event loop | Không, trừ khi scope thực sự được tạo trên chính thread đó và còn mở đúng thời điểm. |

**Đừng đồng nhất “cùng request”, “cùng correlation ID” hoặc “cùng method Java” với “cùng thread”.** Thread locality nói về thread thực sự thực thi mã, không phải ngữ nghĩa nghiệp vụ của tác vụ.

## 5. Dấu hiệu nhận biết lỗi phạm vi luồng

Khi một test static mocking chạy ổn định nếu gọi đồng bộ nhưng thất bại khi thêm executor, kiểm tra các câu hỏi:

| Dấu hiệu | Giả thuyết ưu tiên | Cách kiểm tra |
| --- | --- | --- |
| Trong thread test trả giá trị stub, trong worker trả giá trị thật | Mock static được mở ở thread khác. | Xem chính xác nơi `mockStatic(...)` được gọi và nơi static method được thực thi. |
| `MockedStatic.verify(...)` không ghi nhận lời gọi tưởng đã xảy ra | Lời gọi có thể diễn ra trên thread ngoài scope hoặc không khớp stub. | Kiểm tra luồng thực thi, đối số, vị trí code cần verify. |
| Test async đọc thời gian thật/ngẫu nhiên | `Clock` hoặc generator nằm trong static helper không được intercept. | Inject nguồn thời gian/ID hoặc tạo scope đúng nơi gọi nếu chưa refactor được. |
| Thỉnh thoảng test pass khi chạy riêng nhưng fail khi chạy cả suite | Thread/scheduling, scope đóng muộn, test chia sẻ state hoặc giả định thứ tự. | Đảm bảo scoped mock đóng đúng, không dùng shared handle, kiểm soát executor. |
| Một test khác bắt đầu thấy helper static trả giá trị giả | Scope ở thread được dùng lại chưa được đóng. | Dùng `try-with-resources`; không giữ scope qua nhiều test. |
| Test đứng/chạy không ổn định vì chờ kết quả | Future không hoàn thành, deadlock hoặc tác vụ đang gọi I/O thật. | Giới hạn thời gian chờ, điều tra task, cô lập I/O bằng dependency injection. |

**Lưu ý:** một lỗi xuất hiện khi chuyển sang async chưa chắc do Mockito. Nó cũng có thể đến từ race condition, deadlock, state chia sẻ hoặc exception trong future. Hãy đối chiếu stack trace và xem thread nào thực sự gọi static helper trước khi kết luận.

### Ví dụ có thể gây tác động ngoài ý muốn

~~~java
// Giả sử LegacySettings.read() thật đọc file hoặc gọi mạng.
try (MockedStatic<LegacySettings> settings =
         mockStatic(LegacySettings.class)) {
    settings.when(LegacySettings::read).thenReturn("TEST");

    CompletableFuture<String> pending =
        CompletableFuture.supplyAsync(LegacySettings::read, worker);

    // Tác vụ trên worker có thể chạy read() THẬT.
    String value = pending.get(5, TimeUnit.SECONDS);
}
~~~

Đây là **đoạn minh họa cảnh báo**, không phải đoạn mã có thể chạy riêng vì chưa khai báo `LegacySettings` và `worker`. Không thực hiện thí nghiệm này với helper thật có khả năng ghi dữ liệu, gửi request hoặc thực hiện hành động khó hoàn tác.

## 6. Scope và vòng đời: tránh rò rỉ giữa các test

Với static mock, vòng đời là một phần của tính đúng:

~~~java
@Test
void scopedMockIsReleased() {
    try (MockedStatic<RegionFlags> flags =
             mockStatic(RegionFlags.class)) {
        flags.when(RegionFlags::region).thenReturn("TEST");
        assertEquals("TEST", RegionFlags.region());
    }

    // Test vẫn chạy thật ngay trong cùng thread sau close.
    assertEquals("REAL", RegionFlags.region());
}
~~~

Nếu thay bằng việc mở scope thủ công mà quên `close()`, thread vẫn giữ controller mock. Thread pool trong test runner thường tái sử dụng thread; một test chạy sau có thể chịu ảnh hưởng từ scope bỏ quên. Việc cố tạo static mock thứ hai của cùng class trên **cùng thread khi scope trước vẫn active** còn có thể gây lỗi kiểu “static mocking is already registered”.

Các quy tắc nên giữ:

1. **Mỗi scope có chủ sở hữu:** tạo, cấu hình, sử dụng, verify và đóng trên đúng thread.
2. **Scope ngắn nhất có thể:** mở ngay trước hành vi cần cô lập, đóng ngay sau assert/verify.
3. **Không giữ static mock ở field dùng chung hay `@BeforeAll`** trừ trường hợp thật sự kiểm soát được toàn bộ thread/lifecycle; thông thường dùng `try-with-resources` tại từng test.
4. **Không dùng handle đã đóng:** `when(...)`, `verify(...)` trên handle sau `close()` không còn là thao tác hợp lệ.
5. **Không truyền scope vào request context hoặc Task:** đó không phải cơ chế truyền dependency giữa các thread.
6. **Không cố đóng scope thay cho thread khác:** nếu scope được mở trong executor, hãy dùng `try-with-resources` bên trong chính task.

### Phân biệt rò rỉ scope với “mock toàn cục”

Scoped static mocking của Mockito **không nên được mô tả như việc thay đổi global method cho mọi thread**. Một scope bị quên đóng có thể gây rò rỉ hành vi giả **trên thread sở hữu**, đặc biệt khi thread được tái sử dụng. Điều này khác với khẳng định rằng mọi thread đều thấy cùng stub.

Test suite có thể chạy song song an toàn hơn khi mỗi test sở hữu riêng các tài nguyên của mình, nhưng không có nghĩa mọi tương tác thực tế với shared static state đều an toàn. Nếu static method thật thay đổi state dùng chung, static mock trên một thread **không ngăn** các thread khác thay đổi state ấy.

## 7. Nếu thực sự cần kiểm tra nhiều thread thì phải làm gì?

Chọn cách kiểm tra dựa trên hợp đồng:

### Phương án A — Inject một interface hoặc `Supplier` (ưu tiên)

Mã mới có thể phụ thuộc vào:

~~~java
interface RegionProvider {
    String region();
}

final class RoutingService {
    private final RegionProvider provider;

    RoutingService(RegionProvider provider) {
        this.provider = provider;
    }

    String route() {
        return "route:" + provider.region();
    }
}
~~~

Trong test, mock `RegionProvider` bằng Mockito hoặc dùng một **stub đơn giản**:

~~~java
RegionProvider fixedRegion = () -> "TEST";
RoutingService service = new RoutingService(fixedRegion);

assertEquals("route:TEST", service.route());
~~~

Nếu phải chạy bất đồng bộ, truyền chính service vào tác vụ hoặc đưa `RegionProvider` qua constructor của đối tượng xử lý. Dữ liệu cần thiết đi **theo tham chiếu rõ ràng**, không phụ thuộc static scope/thread-local. Với thời gian, dùng `Clock.fixed(...)`; với random ID, cân nhắc `Supplier<UUID>`.

**Lợi ích:** test ít phụ thuộc inline instrumentation, không cần tạo scope ở mỗi worker, dễ hiểu luồng dependency và dễ bổ sung integration test của adapter thật.

### Phương án B — Dùng executor đồng bộ có chủ đích để unit test logic

Nếu mục tiêu chỉ là **logic tính toán sau khi công việc được giao**, chứ không phải kiểm tra khả năng xử lý thread thật, có thể inject một `Executor` vào service và dùng executor chạy trực tiếp:

~~~java
Executor sameThread = Runnable::run;

try (MockedStatic<RegionFlags> flags =
         mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");

    RoutingService service = new RoutingService();
    assertEquals(
        "route:TEST",
        service.routeAsync(sameThread).join());
}
~~~

Executor này thực thi task **ngay trên thread đang gọi `execute(...)`**, nên static mock được áp dụng. Nhưng test đó **không kiểm chứng concurrency**, thread scheduling, deadlock hoặc race condition. Hãy đặt tên test và mô tả mục tiêu chính xác để người đọc không hiểu nhầm đây là kiểm thử thread thật.

### Phương án C — Tạo scope bên trong worker trong một test chuyên biệt

Khi không thể refactor mã legacy, có thể tạo `MockedStatic` bên trong một task được chạy bởi executor mà test quản lý:

~~~java
Future<String> result = worker.submit(() -> {
    try (MockedStatic<RegionFlags> flags =
             mockStatic(RegionFlags.class)) {
        flags.when(RegionFlags::region).thenReturn("WORKER");
        return new RoutingService().route();
    }
});

assertEquals("route:WORKER",
             result.get(5, TimeUnit.SECONDS));
~~~

Đây chỉ là **đoạn rút gọn** của test hoàn chỉnh ở phần 3: cần khai báo `worker` và đóng executor trong `finally`. Nó chứng minh scope riêng trên worker hoạt động, không phải một cơ chế “gửi mock từ thread test sang worker”. Với production code mà việc tạo task nằm sâu trong thư viện, test thường không kiểm soát được thread đó; lúc ấy dependency injection là lựa chọn đáng tin cậy hơn.

## 8. Hệ quả với `MockedConstruction`, static utility và thread context

**Constructor mocking** sử dụng `MockedConstruction<T>` cũng là một cơ chế scoped interception trên những môi trường Mockito hỗ trợ. Khi code tạo instance bằng `new` trên thread khác, không nên giả định construction scope được mở trên thread test sẽ intercept mọi đối tượng tạo ở worker.

~~~java
try (MockedConstruction<LegacyClient> clients =
         mockConstruction(LegacyClient.class)) {
    // Chỉ giả định constructor interception trong scope
    // và trên thread được Mockito hỗ trợ.
    service.submitWorkToExecutor(worker);
}
~~~

Đây là **mã minh họa**, không khai báo `LegacyClient` hoặc `service`. Đừng đưa vào một test chạy thật khi chưa xác định hành vi thread, thời gian sống của scope và tác động của constructor gốc.

Các khái niệm dễ bị trộn lẫn:

| Khái niệm | Bản chất |
| --- | --- |
| `MockedStatic<T>` | Controller để thay lời gọi static trong phạm vi do Mockito quản lý. |
| `MockedConstruction<T>` | Controller để thay object được tạo bởi constructor trong phạm vi do Mockito quản lý. |
| `ThreadLocal<T>` | Cơ chế lưu giá trị gắn với thread; dữ liệu không tự chuyển qua executor. |
| `InheritableThreadLocal<T>` | Có quy tắc kế thừa riêng khi tạo thread mới, **không đồng nghĩa** thread pool luôn kế thừa giá trị từ thread gửi task. |
| `CompletableFuture<T>` | Kết quả tính toán bất đồng bộ; nó không tự mang toàn bộ static mock context sang thread thực thi. |
| Dependency được inject | Một object được truyền rõ ràng qua constructor/method, không dựa vào scope thread-local của Mockito. |

Không nên cố đưa Mockito static scope vào các thư viện “context propagation” như thể đó là tracing context. Mocking là cơ chế dành cho test; cách truyền nghiệp vụ thật phải thông qua interface, tham số, request context được thiết kế rõ ràng hoặc abstraction chuyên dụng.

## 9. Các sai lầm cần tránh khi viết unit test có static mock và async

| Sai lầm | Vì sao nguy hiểm | Cách viết tốt hơn |
| --- | --- | --- |
| Mở `mockStatic` ở test thread rồi gọi `supplyAsync`, kỳ vọng worker đọc stub | Thread khác không tự thừa hưởng scope. | Inject dependency; hoặc tạo scope ngay trong worker với test kiểm soát được. |
| Dùng `Thread.sleep` để đợi scope “lan sang” thread khác | Đây không phải vấn đề độ trễ. | Xác định và kiểm soát thread sở hữu scope. |
| Dùng `ForkJoinPool.commonPool()` mà cần lặp lại test chính xác | Khó kiểm soát scheduling và thread được dùng. | Truyền `Executor` tường minh, có lifecycle được quản lý. |
| Không đóng `MockedStatic` | Thread sở hữu còn bị mock ở test sau. | `try-with-resources` tại nơi mở scope. |
| Cố verify một static invocation xảy ra trên thread khác qua handle của test thread | Lịch sử không thuộc scope test đang verify. | Xác minh ở đúng scope hoặc kiểm thử qua đầu ra/side effect có ý nghĩa. |
| Test vừa thay hành vi static vừa gọi I/O ngoài trên worker | Test tưởng đã cô lập nhưng worker chạy implementation thật. | Inject cổng I/O hoặc dùng integration test có môi trường an toàn. |
| Test dùng mock thường và verify trước khi future hoàn thành | Lời gọi có thể chưa xảy ra; verification phụ thuộc race. | Chờ future hoàn thành với timeout rõ và rồi mới verify. |
| Đóng executor trước khi tác vụ hoàn thành, hoặc không cleanup | Bỏ dở tác vụ, rò thread, test treo. | Quản lý executor trong `try/finally`, chờ kết quả và shutdown. |
| Dùng `verifyNoMoreInteractions` để khóa mọi sự kiện async | Test dễ vỡ theo scheduling/refactor. | Chỉ verify những tác động thuộc hợp đồng nghiệp vụ. |

### Quan sát và chẩn đoán mà không làm test giòn

Khi nghi ngờ sai thread, có thể **tạm thời** ghi `Thread.currentThread().getName()` ở test, nhưng tên thread không phải định danh bảo đảm vĩnh viễn. Nếu cần assertion về ranh giới thread trong bài test kỹ thuật, có thể lấy `Thread.currentThread()` của bên tạo scope và của task, rồi so sánh chính instance `Thread`; không nên dùng tên thread hoặc thứ tự log làm bằng chứng duy nhất.

Không cần kiểm tra mọi lời gọi `RegionFlags.region()` trong những test chỉ quan tâm đầu ra `route`. Verification có giá trị khi một tương tác là phần hợp đồng, nhưng việc mock static đã là một chi tiết kỹ thuật cần kiểm soát. Tránh biến implementation hiện tại thành chuỗi assertion cứng nhắc.

## 10. Bài tập thực hành

Thực hiện độc lập các thử nghiệm sau với `StaticMockThreadScopeTest`:

1. **Thay kết quả stub:** trong test đầu, đổi `"TEST"` thành `"TEST-HCM"` và cập nhật assertion trong scope. Khẳng định sau `close()` vẫn là `"REAL"`.
2. **Chứng minh không lan scope:** trong test thứ hai, giữ `MockedStatic` mở và gọi `service.routeAsync(worker)` nhiều lần tuần tự. Giải thích vì sao worker vẫn trả `"route:REAL"`. Không thêm `sleep` để tìm cách thay đổi kết quả.
3. **Scope trên worker:** đổi stub trong test thứ ba thành `"WORKER-2"`. Xác minh chỉ tác vụ mở scope nhận giá trị này, còn test thread không chịu ảnh hưởng.
4. **Thử hai worker độc lập:** tạo hai `ExecutorService` khác nhau; mỗi worker mở, dùng và đóng static scope của riêng mình với giá trị khác. So sánh với việc chỉ mở một scope ở test thread.
5. **Executor chạy trực tiếp:** dùng `Executor direct = Runnable::run` với `routeAsync(direct)` khi scope đang mở trên test thread. Giải thích vì sao test pass với `"TEST"` nhưng **không** kiểm tra concurrency.
6. **Thiết kế lại:** chuyển `RegionFlags.region()` thành `RegionProvider` được inject, hoặc dùng `Supplier<String>`. So sánh lượng setup, mức độ cô lập và khả năng kiểm thử khi chuyển từ đồng bộ sang bất đồng bộ.
7. **Tình huống rủi ro:** giả sử static method thật đọc file cấu hình. Viết kế hoạch kiểm thử đảm bảo nó **không bị gọi trên worker** bằng cách đổi kiến trúc, thay vì chỉ thêm `mockStatic` trên test thread.

**Tiêu chí hoàn thành:** người học có thể giải thích một `MockedStatic` thuộc scope của thread tạo nó; không mặc định có hiệu lực trong `ExecutorService`/`CompletableFuture` chạy thread khác; có thể quản lý scope đúng thread khi minh họa cơ chế; và biết ưu tiên dependency injection để test rõ ràng, xác định, không phụ thuộc thread-local interception.

**Ghi nhớ:** static mocking trong Mockito là công cụ scoped, không phải thay thế global cho mọi thread. **Tạo scope ở A không làm lời gọi static trên B nhận stub của A**. Hãy luôn đóng scope bằng `try-with-resources`, tránh verify trước khi tác vụ hoàn thành và không giả định một unit test dùng mock static đã cô lập toàn bộ công việc bất đồng bộ. Với mã mới, truyền `Clock`, interface, factory hoặc `Supplier` qua dependency injection thường an toàn và ít khiến test vỡ khi refactor hơn.
