# Static mock, construction mock và ranh giới giữa các luồng

## Mục tiêu học tập

Một unit test Java có thể mở `Mockito.mockStatic(...)` hoặc `Mockito.mockConstruction(...)` trên **thread chạy JUnit**, sau đó gọi một service sử dụng `CompletableFuture.supplyAsync(...)` để chạy công việc trong **worker thread**. Nếu mong lời gọi `static` hay `new` ở worker cũng tự động bị mock, test có thể gây hiểu lầm: các scoped mock này **không tự truyền phạm vi sang thread khác**.

Trong chương **Bất đồng bộ và đa luồng** của module thực hành test double và Mockito, bạn sẽ:

- Phân biệt **mock instance** được truyền như một đối tượng với `MockedStatic<T>` và `MockedConstruction<T>` có phạm vi đăng ký theo thread.
- Biết lúc nào lời gọi `static` và constructor bị chặn, lúc nào code thật tiếp tục chạy.
- Tạo test JUnit 5 xác định dùng `ExecutorService`, `Future.get(timeout, ...)`, `MockedStatic` và `MockedConstruction`.
- Hiểu vì sao `CompletableFuture.thenApply(...)` không có cam kết cố định về thread, còn `thenApplyAsync(..., executor)` làm rõ executor thực thi callback.
- Dùng `try-with-resources` để đóng scoped mock và tránh rò cấu hình sang test khác trên cùng thread.
- Thay cách mock `static`/`new` dễ vỡ bằng **constructor injection**, `Clock`, factory/interface và Mockito `@Mock` trong code bất đồng bộ.
- Kiểm tra kết quả `CompletableFuture` và tương tác sau khi công việc hoàn thành, tránh `Thread.sleep` và verify quá sớm.
- Nhận ra giới hạn của unit test: nó không tự chứng minh code an toàn với race condition, transaction hoặc tài nguyên bên ngoài.

## 1. Bối cảnh: thread gọi test không phải thread xử lý công việc

Trong một ứng dụng:

```java
CompletableFuture<String> result =
    CompletableFuture.supplyAsync(
        () -> SomeUtility.readValue(),
        workerExecutor
    );
```

Lời gọi `supplyAsync` được thực hiện trên thread hiện tại, nhưng lambda được **giao cho executor**. Khi executor chạy task trên một worker khác, `SomeUtility.readValue()` diễn ra trên **thread của worker**, không phải thread gọi `supplyAsync`.

Điều này ảnh hưởng tới những cơ chế gắn với ngữ cảnh thread, đặc biệt là scoped static/constructor mocking của Mockito.

```mermaid
sequenceDiagram
    participant T as JUnit thread
    participant M as Mockito scoped controller
    participant E as Executor
    participant W as Worker thread
    T->>M: mockStatic(BuildTag.class)
    T->>M: stub BuildTag.value() = "MOCK"
    T->>E: supplyAsync(BuildTag::value)
    E->>W: chạy lambda
    W->>W: BuildTag.value() thực tế
    W-->>T: "REAL" qua Future
    Note over T,M: Scoped mock vẫn đang mở trên JUnit thread
    T->>M: close()
```

**Không được suy ra** rằng Mockito tự lan truyền scope chỉ vì task là “con” của thread đã tạo mock. Việc executor nhận task và việc một thread sở hữu static mock là hai phạm vi khác nhau.

## 2. Ba loại mock có cơ chế sở hữu khác nhau

| Công cụ | Điều khiển cái gì? | Phạm vi thực tế cần lưu ý |
|---|---|---|
| `@Mock Gateway` hoặc `mock(Gateway.class)` | **Một đối tượng mock** cụ thể được truyền cho SUT | Worker có thể gọi chính đối tượng mock đó nếu SUT truyền/giữ tham chiếu |
| `MockedStatic<Utility>` | Lời gọi `Utility.staticMethod(...)` | **Đăng ký theo thread tạo scope**, không tự áp dụng cho worker thread |
| `MockedConstruction<Client>` | Các lần `new Client(...)` được chặn trong scope | **Đăng ký theo thread tạo scope**, không tự chặn constructor ở worker thread |

Một số điểm không nên nhầm:

- `MockedStatic` và `MockedConstruction` là **bộ điều khiển có thể đóng** (`AutoCloseable`), không phải một mock instance để chuyển sang thread khác.
- Một instance mock thông thường **có thể được SUT gọi từ worker**. Tuy vậy, nên **stub trước khi chạy task** và chỉ verify **sau khi task đã hoàn tất**; tránh reset/re-stub trong lúc worker vẫn sử dụng mock.
- Scoped mock có hiệu lực theo **thread đang thực hiện lời gọi**, không phải theo object `CompletableFuture`, không phải theo `ExecutorService` và cũng không phải theo `@Test` annotation.
- `@ExtendWith(MockitoExtension.class)` quản lý việc tạo mock, strictness và vòng đời JUnit, **không tự truyền `MockedStatic` hoặc `MockedConstruction` sang worker thread**.

Các ví dụ dưới đây giả định **Java 17+, JUnit Jupiter 5, Mockito 5**, JVM hỗ trợ **inline mock maker** và instrumentation cần thiết cho static/constructor mocking. Ở nền tảng hoặc mock maker không hỗ trợ, lỗi khởi tạo scoped mock là **vấn đề môi trường**, khác với hiện tượng scope không áp dụng qua thread.

## 3. Ví dụ static: cùng class, khác thread, kết quả khác nhau

Ta tạo một tiện ích thuần, xác định, **không gọi mạng hoặc đồng hồ thật**:

```java
final class BuildTag {
    private BuildTag() {}

    static String value() {
        return "REAL";
    }
}
```

Đây là đối tượng minh họa tốt vì test luôn biết kết quả thật là `"REAL"`; không cần suy luận dựa trên timing hay trạng thái máy.

### 3.1. Test hoàn chỉnh với `mockStatic`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticMockThreadBoundaryTest {
    @Test
    void staticMockAffectsOwnerThreadButNotWorkerThread()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            assertEquals("REAL", BuildTag.value());

            try (MockedStatic<BuildTag> scoped =
                     mockStatic(BuildTag.class)) {
                scoped.when(BuildTag::value).thenReturn("MOCK");

                // Lời gọi trực tiếp trên JUnit thread bị chặn.
                assertEquals("MOCK", BuildTag.value());

                // Lambda được thực hiện bởi một worker thread khác.
                CompletableFuture<String> asynchronous =
                    CompletableFuture.supplyAsync(
                        BuildTag::value, worker
                    );

                // Scope vẫn mở, nhưng không áp dụng sang worker.
                assertEquals(
                    "REAL", asynchronous.get(3, TimeUnit.SECONDS)
                );

                // Chỉ lời gọi trong phạm vi static mock của thread này
                // mới được controller ghi nhận cho verification.
                scoped.verify(BuildTag::value);
            }

            // Sau khi đóng scope, JUnit thread cũng trở về code thật.
            assertEquals("REAL", BuildTag.value());
        } finally {
            worker.shutdownNow();
        }
    }
}
```

Khi đọc test trên, hãy phân biệt **ba vị trí thực thi**:

1. Trước `mockStatic`: `BuildTag.value()` trả `"REAL"`.
2. Trong scope trên **thread JUnit**: `BuildTag.value()` trả `"MOCK"`.
3. Trong scope nhưng lời gọi ở **worker thread**: `BuildTag.value()` vẫn trả `"REAL"`.

Test không cần `Thread.sleep`. `get(3, TimeUnit.SECONDS)` đợi công việc trên worker hoàn tất hoặc báo lỗi/timeout có giới hạn; phần `finally` xử lý việc shutdown executor.

**Quan trọng:** `scoped.verify(BuildTag::value)` chỉ giúp kiểm chứng những lời gọi được scoped mock của thread sở hữu ghi nhận. Nó không quan sát được một cách đáng tin cậy mọi lần gọi static từ các thread khác trong JVM.

## 4. Construction mocking: `new` trên worker không bị chặn bởi scope ở JUnit

Với constructor mocking, khác biệt cũng xuất hiện dù class không có phương thức static.

```java
class LegacyClient {
    String fetch(String id) {
        return "REAL:" + id;
    }
}
```

Trong unit test, ta muốn khi `new LegacyClient()` xảy ra **trên thread sở hữu scope**, Mockito thay object mới bằng mock; nhưng nếu cùng biểu thức `new` chạy ở một worker khác, cơ chế đó không tự được áp dụng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

class ConstructionMockThreadBoundaryTest {
    @Test
    void constructorMockAffectsOnlyConstructionsInOwnerThread()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            try (MockedConstruction<LegacyClient> scoped =
                     mockConstruction(
                         LegacyClient.class,
                         (mock, context) ->
                             when(mock.fetch("R-1"))
                                 .thenReturn("MOCK:R-1")
                     )) {

                // Constructor gọi từ JUnit thread: bị chặn.
                LegacyClient localClient = new LegacyClient();
                assertEquals("MOCK:R-1", localClient.fetch("R-1"));

                // Constructor gọi từ worker thread: chạy thật.
                Future<String> workerResult = worker.submit(
                    () -> new LegacyClient().fetch("R-1")
                );
                assertEquals(
                    "REAL:R-1",
                    workerResult.get(3, TimeUnit.SECONDS)
                );

                // Chỉ construction bị chặn trong scope được liệt kê.
                assertEquals(1, scoped.constructed().size());
                verify(scoped.constructed().get(0)).fetch("R-1");
            }

            // Đóng scope: constructor trên JUnit thread lại chạy thật.
            assertEquals(
                "REAL:R-1", new LegacyClient().fetch("R-1")
            );
        } finally {
            worker.shutdownNow();
        }
    }
}
```

Giải thích:

- `MockedConstruction<LegacyClient>` theo dõi những object được tạo **bởi các lời gọi constructor mà scope của thread này chặn được**.
- `scoped.constructed()` không phải danh sách mọi `LegacyClient` được khởi tạo trên toàn bộ JVM.
- `when(mock.fetch("R-1"))` trong initializer là stubbing **trên mock** mà Mockito tạo cho constructor bị chặn; nó không sửa implementation của `LegacyClient.fetch`.
- `new LegacyClient()` trong worker là constructor thật của class, nên trả `"REAL:R-1"`.
- Nếu constructor production thực hiện network, file I/O hoặc mở kết nối, lời gọi từ worker **có thể thực hiện side effect thật** dù static/constructor scope ở JUnit còn mở.

**Hệ quả thiết kế:** không nên dựa vào `mockConstruction` đặt ở test thread để cô lập một service tự `new` client trong executor khác. Cần đưa điểm tạo client thành **factory có thể inject**, hoặc kiểm thử ở cấp độ hạ tầng thích hợp.

## 5. Tại sao hai test trên có ý nghĩa hơn một test dùng `sleep`?

Để bảo vệ một phát biểu liên quan thread, test cần xác định **lời gọi chạy ở đâu** và **khi nào đã xong**.

Ở hai ví dụ trên:

- `Executors.newSingleThreadExecutor()` tạo một executor với worker riêng để thực hiện task.
- `Future.get(timeout)` xác nhận task đã hoàn tất trước khi test assert kết quả.
- `try-with-resources` giữ scope mở xuyên suốt phần thực thi task và đóng nó ngay sau đó.
- `shutdownNow()` được gọi trong `finally`, kể cả khi assertion thất bại.

Ngược lại, đoạn sau không đưa ra bằng chứng chắc chắn:

```java
// Mẫu dễ flaky: không nên sử dụng để chứng minh thread boundary.
try (MockedStatic<BuildTag> scoped =
         mockStatic(BuildTag.class)) {
    scoped.when(BuildTag::value).thenReturn("MOCK");

    worker.execute(() -> BuildTag.value());
    Thread.sleep(100);
    scoped.verify(BuildTag::value);
}
```

`Thread.sleep(100)` không bảo đảm worker đã chạy, và `scoped.verify` chỉ kiểm tra scope ở thread sở hữu. Nếu trong scope có một lời gọi `BuildTag.value()` trên JUnit thread, verification còn có thể **PASS vì lời gọi khác**, hoàn toàn không chứng minh worker bị mock.

## 6. `CompletableFuture`: callback chạy trên thread nào?

Đừng giả định mọi callback `CompletableFuture` đều có cùng quy tắc về thread.

| Cách tạo stage | Thực thi callback ở đâu? | Điều cần cẩn thận |
|---|---|---|
| `thenApply(fn)` | Theo cơ chế non-async: có thể chạy trên thread hoàn tất stage nguồn hoặc thread tham gia completion; không có cam kết luôn là JUnit thread | Không dựa vào scope mock ở thread đăng ký callback |
| `thenApplyAsync(fn)` | Qua executor mặc định của `CompletableFuture` (thường common pool) | Không mặc định là JUnit thread |
| `thenApplyAsync(fn, executor)` | Qua **executor được cung cấp** | Biết đường thực thi hơn, nhưng không đồng nghĩa được truyền scoped mock |
| `supplyAsync(supplier, executor)` | Supplier được giao cho **executor được cung cấp** | Static/constructor calls diễn ra theo thread thực thi supplier |
| `CompletableFuture.completedFuture(value)` | Stage nguồn đã hoàn tất | Callback non-async có thể chạy ngay khi đăng ký |

Ví dụ xác định vì đã cung cấp executor:

```java
ExecutorService worker = Executors.newSingleThreadExecutor();
try {
    try (MockedStatic<BuildTag> scoped =
             mockStatic(BuildTag.class)) {
        scoped.when(BuildTag::value).thenReturn("MOCK");

        CompletableFuture<String> result =
            CompletableFuture.completedFuture("READY")
                .thenApplyAsync(
                    value -> BuildTag.value() + ":" + value,
                    worker
                );

        assertEquals(
            "REAL:READY", result.get(3, TimeUnit.SECONDS)
        );
    }
} finally {
    worker.shutdownNow();
}
```

Đoạn trên minh họa **phần thân test** với các import từ những ví dụ trước. Callback chạy qua executor worker; không tự được intercept bởi scoped static mock tạo trên test thread.

**Không suy ra rằng `thenApply(...)` luôn chạy trên thread hoàn tất future** trong mọi trường hợp. API non-async cho phép nhiều tình huống thực thi callback; code và test cần tránh dựa vào một giả định thread không thuộc hợp đồng.

## 7. Scope cũng có thể kết thúc **trước** khi task được chạy

Ngoài ranh giới thread, còn có ranh giới **vòng đời**. Một test có thể đưa công việc vào hàng đợi trong lúc mock đang mở, nhưng chạy task **sau khi scope đã đóng**.

Để kiểm chứng điều này mà không cần thread thật, tạo fake executor có hàng đợi:

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(Objects.requireNonNull(command));
    }

    int size() {
        return tasks.size();
    }

    void runNext() {
        Runnable next = tasks.remove();
        next.run(); // Chạy trên chính thread gọi runNext().
    }
}
```

Với fake này, test có thể điều khiển thứ tự **mở scope → xếp hàng → đóng scope → chạy task**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mockStatic;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticMockScopeLifetimeTest {
    @Test
    void taskExecutedAfterScopeCloseUsesRealMethod() {
        QueuedExecutor executor = new QueuedExecutor();
        CompletableFuture<String> result;

        try (MockedStatic<BuildTag> scoped =
                 mockStatic(BuildTag.class)) {
            scoped.when(BuildTag::value).thenReturn("MOCK");

            result = CompletableFuture.supplyAsync(
                BuildTag::value, executor
            );
            assertFalse(result.isDone());
            assertEquals(1, executor.size());
            assertEquals("MOCK", BuildTag.value());
        }

        // runNext ở JUnit thread, nhưng scope đã đóng.
        executor.runNext();
        assertEquals("REAL", result.join());
    }
}
```

Đây là phép thử về **vòng đời**, không phải đa luồng: `runNext()` thực thi trong chính thread JUnit. Nó cho thấy **thời điểm gọi phương thức thật** quyết định scope có hiệu lực hay không; chỉ lúc đăng ký task nằm trong scope là chưa đủ.

Ngược lại, nếu gọi `executor.runNext()` **trước khi thoát `try`**, task chạy trên thread JUnit khi static mock đang mở và sẽ thấy `"MOCK"`. Vì thế, fake executor tiện cho kiểm tra sequencing nhưng **không thể dùng để kết luận worker thread thật cũng nhìn thấy scoped mock**.

## 8. Rủi ro khi kết thúc test mà công việc nền vẫn chạy

Xét một test tạo task rồi kết thúc ngay:

```java
// Thiếu bước quan sát completion:
CompletableFuture<Void> result =
    CompletableFuture.runAsync(() -> gateway.send("EVENT"), worker);
verify(gateway, timeout(500)).send("EVENT");
// Test kết thúc trong khi các bước tiếp theo có thể còn đang chạy.
```

Ngay cả khi `verify(timeout(...))` đã thấy lời gọi `gateway.send`, nó không bảo đảm **mọi bước còn lại của pipeline** đã xong. Nếu phần test đã đóng mock/lifecycle session mà worker vẫn sử dụng mock, có thể xuất hiện lỗi phụ thuộc lịch chạy, strict stubbing khó hiểu hoặc tương tác bị ghi nhận sau thời điểm verification.

Một quy trình an toàn hơn:

1. Stub mock **trước khi** khởi động công việc.
2. Gọi SUT thật và giữ lại **future đại diện cho hợp đồng hoàn tất**.
3. Chờ `future.get(timeout, unit)` hoặc một cơ chế đồng bộ xác định.
4. Assert giá trị hoặc exception của future.
5. Verify tương tác quan trọng **sau khi** công việc liên quan đã kết thúc.
6. Đóng scoped mock và shutdown executor do test tạo, kể cả khi test bị lỗi.

**Một `Future` hoàn tất chỉ chứng minh stage mà nó đại diện đã hoàn tất.** Nếu SUT trả `CompletableFuture.completedFuture(null)` ngay sau khi xếp task, đợi future ấy không chứng minh task đã chạy. Hãy kiểm tra contract của API và tránh *completion quá sớm*.

## 9. Giải pháp thiết kế: inject `Clock` và factory thay vì mock `static`/`new`

Giả sử service bất đồng bộ cần đọc thời gian và tạo client:

```java
CompletableFuture<Report> runAsync(String id) {
    return CompletableFuture.supplyAsync(() -> {
        LegacyClient client = new LegacyClient();
        String body = client.fetch(id);
        return new Report(id, body, Instant.now());
    }, executor);
}
```

Nếu test mở `mockConstruction(LegacyClient.class)` và một static mock ở JUnit thread, code trong `supplyAsync` chạy ở worker có thể vẫn tạo client thật và lấy thời gian thật. Để tránh phụ thuộc cơ chế interception theo thread, đưa những nguồn không xác định thành **dependency được truyền qua constructor**.

### 9.1. Định nghĩa cổng và service thật

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Report(String id, String body, Instant observedAt) {}

interface ReportClient {
    String fetch(String id);
}

interface ReportClientFactory {
    ReportClient open();
}

final class AsyncReportService {
    private final Executor executor;
    private final ReportClientFactory factory;
    private final Clock clock;

    AsyncReportService(
            Executor executor,
            ReportClientFactory factory,
            Clock clock) {
        this.executor = Objects.requireNonNull(executor);
        this.factory = Objects.requireNonNull(factory);
        this.clock = Objects.requireNonNull(clock);
    }

    CompletableFuture<Report> runAsync(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid report id");
        }

        return CompletableFuture.supplyAsync(() -> {
            String body = factory.open().fetch(id);
            return new Report(id, body, Instant.now(clock));
        }, executor);
    }
}
```

Điểm quan trọng:

- SUT vẫn chạy **thật**, cả validation lẫn pipeline xử lý.
- `factory` thay cho việc SUT phải gọi `new LegacyClient()` trực tiếp.
- `Clock` từ thư viện Java cho phép tạo `Clock.fixed(...)` ở test, không cần mock `Instant.now()` static.
- `ReportClient` là dependency rõ ràng, có thể được Mockito stub trước khi chạy thread.
- Không có `MockedStatic` hoặc `MockedConstruction` phải truyền qua thread.

### 9.2. Unit test với worker thread thật và Mockito instance mocks

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AsyncReportServiceTest {
    @Mock ReportClientFactory factory;
    @Mock ReportClient client;

    private ExecutorService worker;
    private AsyncReportService service;

    @BeforeEach
    void setUp() {
        worker = Executors.newSingleThreadExecutor();
        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );
        service = new AsyncReportService(worker, factory, fixedClock);
    }

    @AfterEach
    void tearDown() {
        if (worker != null) {
            worker.shutdownNow();
        }
    }

    @Test
    void returnsDeterministicReportFromWorker() throws Exception {
        // Given: thiết lập stub trên JUnit thread trước khi submit.
        when(factory.open()).thenReturn(client);
        when(client.fetch("R-9")).thenReturn("PAYLOAD");

        // When: SUT thực thi trong worker thread.
        Report actual =
            service.runAsync("R-9").get(3, TimeUnit.SECONDS);

        // Then: future của SUT hoàn tất và kết quả ổn định.
        assertEquals(
            new Report(
                "R-9", "PAYLOAD",
                Instant.parse("2026-01-02T03:04:05Z")
            ),
            actual
        );

        // Verify sau khi Future hoàn tất, không verify quá sớm.
        verify(factory).open();
        verify(client).fetch("R-9");
    }
}
```

Trong test này, `factory` và `client` là **mock instance được SUT giữ tham chiếu**. Worker gọi chúng được vì đã nhận tham chiếu qua service, **không phải vì Mockito đã truyền một scope static/constructor**.

Vẫn cần phân biệt `verify(factory).open()` với **việc một client thật được khởi tạo**; unit test chỉ kiểm tra tương tác với factory mock. Kiểm thử adapter factory thật là một bài khác.

### 9.3. Lỗi trong worker được phản ánh qua future

Nếu client ném exception, stage bất đồng bộ cũng phải phản ánh lỗi đúng hợp đồng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

// Thêm vào AsyncReportServiceTest có các field/fixture của mục 9.2.
@Test
void workerFailureIsVisibleToCaller() {
    when(factory.open()).thenReturn(client);
    when(client.fetch("R-9"))
        .thenThrow(new IllegalStateException("remote unavailable"));

    ExecutionException error = assertThrows(
        ExecutionException.class,
        () -> service.runAsync("R-9").get(3, TimeUnit.SECONDS)
    );
    IllegalStateException cause =
        assertInstanceOf(IllegalStateException.class, error.getCause());
    assertEquals("remote unavailable", cause.getMessage());
}
```

Với `Future.get(...)`, lỗi từ task thường được bao bởi `ExecutionException`; với `CompletableFuture.join()`, lỗi thường được bao bởi `CompletionException`. Dù chọn API nào, **phải kiểm tra completion và lỗi**, không chỉ `verify` một lời gọi đã xảy ra.

Một trường hợp tương tự là đầu vào không hợp lệ: `AsyncReportService.runAsync("  ")` ném lỗi **đồng bộ trước khi enqueue**, nên test có thể `assertThrows(IllegalArgumentException.class, ...)` và `verifyNoInteractions(factory, client)`; không cần mở worker chỉ để kiểm tra validation.

## 10. Nếu cần kiểm soát thứ tự mà không chạy thread thật

Tùy mục tiêu, test có thể inject một `Executor` fake như `QueuedExecutor` ở mục 7 thay cho `ExecutorService` thật:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class AsyncReportQueuedExecutorTest {
    @Test
    void onlyRunsClientAfterQueuedJobIsExecuted() {
        QueuedExecutor executor = new QueuedExecutor();
        ReportClientFactory factory = mock(ReportClientFactory.class);
        ReportClient client = mock(ReportClient.class);
        when(factory.open()).thenReturn(client);
        when(client.fetch("R-9")).thenReturn("PAYLOAD");

        Clock fixed = Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );
        AsyncReportService service =
            new AsyncReportService(executor, factory, fixed);

        CompletableFuture<Report> result = service.runAsync("R-9");

        assertFalse(result.isDone());
        assertEquals(1, executor.size());
        verifyNoInteractions(factory, client);

        executor.runNext();
        assertEquals("PAYLOAD", result.join().body());
    }
}
```

Một chú ý về **Mockito `STRICT_STUBS`**: ở test này, tất cả stub đều được dùng **trong cùng test** sau `runNext()`; nếu bỏ `runNext()`, test vừa không hoàn tất công việc vừa có thể để lại stub không sử dụng.

Fake executor thích hợp để kiểm chứng **đã xếp hàng nhưng chưa chạy**, chứ không chứng minh SUT an toàn khi nhiều thread tranh chấp dữ liệu. Khi dùng fake, `runNext()` vẫn chạy trên JUnit thread — khác hẳn ví dụ worker thật ở mục 9.2.

## 11. `try-with-resources` đóng scope, `shutdown` dọn executor

Vòng đời của `MockedStatic`/`MockedConstruction` và `ExecutorService` **độc lập**:

| Tài nguyên | Tạo bằng | Cần dọn bằng | Điều được giải phóng |
|---|---|---|---|
| Static mock scope | `mockStatic(Utility.class)` | `close()` / `try-with-resources` | Đăng ký static interception của thread sở hữu |
| Construction mock scope | `mockConstruction(Client.class)` | `close()` / `try-with-resources` | Đăng ký constructor interception của thread sở hữu |
| Worker executor | `Executors.newSingleThreadExecutor()` | `shutdown()`/`shutdownNow()`, cân nhắc chờ termination | Tài nguyên thread/task do executor quản lý |
| Instance mock | `mock(Client.class)`/`@Mock` | Không cần `close()` chỉ vì là mock thường | Vòng đời tham chiếu/fixture test thông thường |

**Đóng static/constructor scope không tự dừng executor.** Ngược lại, `shutdownNow()` executor không tự giải phóng static mock scope còn mở trên JUnit thread. Nếu test dùng cả hai, phải quản lý **cả hai trách nhiệm**.

Một số nguyên tắc an toàn:

1. Giữ scope càng **cục bộ** càng tốt; mở và đóng trong cùng thread.
2. Không đưa chính đối tượng `MockedStatic`/`MockedConstruction` cho worker để `when`/`verify`/`close` từ thread khác.
3. Nếu task có thể chạy bất đồng bộ, đợi **future đúng hợp đồng** trước khi đóng fixture/đọc kết quả.
4. Không mở scope cùng class lần thứ hai khi scope đầu trên thread đó chưa đóng; Mockito có thể báo đã đăng ký mock cho class này.
5. Không dùng `reset()` hoặc `clearInvocations()` như cách thay thế `close()`.
6. Với `ExecutorService` thật, `shutdownNow()` chỉ là yêu cầu ngắt các task có thể ngắt; task **không nhất thiết dừng ngay**. Nếu môi trường test yêu cầu, cần `awaitTermination` và chính sách cleanup phù hợp.

Đôi khi có thể mở scoped mock trong `@BeforeEach`, rồi đóng trong `@AfterEach`, nhưng cách này đòi hỏi quản lý field và **thread sở hữu** cẩn thận. Khi chỉ một test cần mocking đặc biệt, `try-with-resources` thường rõ ràng hơn.

## 12. Một ngộ nhận khác: mock instance được gọi từ worker thì chắc chắn thread-safe?

Đừng suy từ khả năng worker gọi được một mock instance sang kết luận mọi thao tác trên Mockito đều thread-safe trong mọi điều kiện.

Test bình thường nên:

- Thiết lập `when(...)` hoặc `doReturn(...)` **trước khi** submit task.
- Truyền các tham chiếu mock vào SUT thông qua constructor hoặc factory.
- Không sửa stubbing, reset hay clear invocations **đồng thời** với thread đang dùng mock.
- Đợi tất cả task liên quan hoàn tất trước khi chạy `verify`, để tránh verification nhìn thấy trạng thái trung gian.
- Chỉ dùng `verify(timeout(...))` nếu hợp đồng là một lời gọi cần **xuất hiện trong thời hạn**; nó không chứng minh toàn pipeline đã thành công.

Nếu muốn kiểm tra concurrency thật (ví dụ hai task cùng sửa dữ liệu), cần synchronization, dữ liệu thread-safe hoặc kiểm thử tích hợp thích hợp. Một mock ghi nhận hai lời gọi không tự chứng minh code tránh được data race.

## 13. Những sai lầm thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Static stub hoạt động khi gọi trực tiếp, nhưng không hoạt động trong `supplyAsync` | Scoped mock mở ở JUnit thread, lời gọi static xảy ra trên worker | Inject dependency hoặc chạy kiểm thử ở đúng ranh giới |
| `mockConstruction` chặn `new` ở test nhưng worker vẫn gọi constructor thật | Interception không tự qua thread | Inject factory/client thay vì chặn `new` từ test thread |
| `constructed().size()` ít hơn số constructor thực tế | Chỉ liệt kê các construction thuộc scope được intercept | Không dùng danh sách như bộ đếm global |
| Task nằm trong queue, scope đóng rồi mới chạy | Scope đã hết hiệu lực ở thời điểm thực thi | Kiểm soát lifetime hoặc bỏ scoped mock bằng injection |
| `thenApply` đôi khi thấy mock, đôi khi không | Thread thực thi non-async callback không cố định theo giả định của test | Không dựa vào ambient scope; truyền dependency |
| `verify(timeout)` PASS rồi pipeline vẫn lỗi | Chỉ thấy lời gọi, chưa kiểm tra future hoàn tất | `future.get(timeout)` và assert lỗi/kết quả |
| Test treo vì `join()` khi future chưa hoàn tất | Task chưa chạy, worker bị block hoặc fake executor chưa drain | Điều khiển executor và dùng timeout phù hợp |
| `UnnecessaryStubbingException` trong test async | Worker không chạy hoặc task chưa hoàn tất trước khi kết thúc test | Đợi completion, tránh stub thừa |
| Lỗi đã đăng ký static mock cho cùng class | Scoped mock trước đó chưa đóng trên thread hiện tại | `try-with-resources`; không reset thay close |
| CI còn thread sau khi test kết thúc | Executor chưa shutdown hoặc task không dừng | Cleanup `ExecutorService`, chờ termination khi cần |

## 14. Bài tập mutation: chứng minh test bảo vệ điều gì

### Mutation A — xóa tính bất đồng bộ nhưng vẫn trả kết quả giống nhau

Giả sử sửa `AsyncReportService.runAsync` để thực hiện `factory.open().fetch(id)` **ngay trên JUnit thread** rồi mới trả `completedFuture(report)`. Test ở mục 9.2 có thể **vẫn PASS** vì nó chỉ bảo vệ giá trị và tương tác, không bắt buộc quá trình phải chạy ở worker cụ thể.

Điều này không nhất thiết là test yếu: nếu hợp đồng chỉ yêu cầu **trả đúng future và dữ liệu**, chi tiết thread là nội bộ. Nếu hợp đồng thực sự yêu cầu không blocking caller, hãy viết test riêng có executor/fake điều khiển thời điểm chạy, không verify chỉ vì muốn ràng buộc mọi chi tiết triển khai.

### Mutation B — không dùng `Clock` được inject

```diff
- return new Report(id, body, Instant.now(clock));
+ return new Report(id, body, Instant.now());
```

Test mục 9.2 phải FAIL (trừ trường hợp cực kỳ tình cờ đồng hồ thật đúng timestamp cố định), vì `observedAt` không còn được điều khiển bởi `Clock.fixed(...)`. Đây là ví dụ kiểm tra một **hợp đồng dữ liệu** có ý nghĩa, không cần static mock.

### Mutation C — không truyền đúng ID tới client

```diff
- String body = factory.open().fetch(id);
+ String body = factory.open().fetch("WRONG-ID");
```

Vì test chỉ stub `client.fetch("R-9")`, kết quả của `fetch("WRONG-ID")` trên mock sẽ không khớp; assertion và `verify(client).fetch("R-9")` phải phát hiện sai lệch. Một stub quá rộng `when(client.fetch(anyString())).thenReturn("PAYLOAD")` có thể che lỗi này.

**Sau mỗi mutation, khôi phục mã đúng.** Không sửa mã production chỉ để làm một test dựa trên cơ chế thread-specific của Mockito đi qua.

## 15. Checklist trước khi kết luận test bất đồng bộ đúng

1. **Xác định thread thực thi lời gọi cần mock:** JUnit thread, executor worker hay callback hoàn tất future?
2. **Xác định loại test double:** mock instance truyền qua constructor hay `MockedStatic`/`MockedConstruction` có scope theo thread?
3. **Đừng kỳ vọng scope lan sang worker:** static/constructor interception không được tự truyền qua `CompletableFuture` hoặc executor.
4. **Tách lời gọi và completion:** test phải đợi future đúng hợp đồng trước khi assert kết quả/verify side effect.
5. **Ưu tiên seam tường minh:** inject `Clock`, factory/client interface, ID generator hoặc port cho I/O.
6. **Kiểm soát thứ tự bằng fake executor khi phù hợp**, đồng thời ghi rõ fake không kiểm tra thread safety.
7. **Không dùng `Thread.sleep` làm điều kiện đồng bộ**; dùng future có timeout hoặc các primitive đồng bộ xác định.
8. **Quản lý vòng đời:** scoped mock cần `close()`; worker executor cần shutdown/cleanup.
9. **Đừng verify quá mức:** chỉ đếm/kiểm tra lời gọi thuộc hợp đồng; tránh ràng buộc mọi helper nội bộ.
10. **Phân biệt unit và integration:** Mockito không chứng minh database, broker, HTTP hay các race condition trong production.

## 16. Tự kiểm tra kiến thức

**Câu 1.** `mockStatic(BuildTag.class)` mở ở JUnit thread; `BuildTag.value()` được gọi từ `supplyAsync(..., worker)`. Nó có mặc định dùng stub trên JUnit thread không?

**Đáp án:** Không. `MockedStatic` đăng ký interception theo thread tạo scope; worker thread không tự thừa hưởng static mock ấy.

**Câu 2.** `MockedConstruction<LegacyClient>.constructed()` có đếm mọi `new LegacyClient()` trong toàn JVM không?

**Đáp án:** Không. Nó liệt kê những instance mock do những lời gọi constructor **được scope đó chặn** tạo ra; constructor chạy ở thread khác có thể hoàn toàn là thật.

**Câu 3.** Nếu `QueuedExecutor.runNext()` chạy trên JUnit thread trong khi static mock còn mở, kết quả khác gì khi worker thread thật chạy?

**Đáp án:** Job do fake chạy trên chính thread JUnit sẽ thấy scoped mock đang mở; worker khác không tự thấy. Vì vậy test fake chỉ kiểm tra thứ tự/lifetime, không chứng minh propagation giữa thread.

**Câu 4.** Vì sao `thenApply(...)` không phải cơ sở chắc chắn để khẳng định callback chạy ở thread đăng ký?

**Đáp án:** `CompletableFuture` non-async cho phép callback chạy ở thread tham gia completion; không có hợp đồng cố định luôn là thread đăng ký. Cần tránh dựa vào scoped mock theo thread.

**Câu 5.** Muốn test một service chạy ở worker nhưng cần thời gian xác định, nên dùng gì thay vì mock `Instant.now()`?

**Đáp án:** Inject `java.time.Clock`, dùng `Clock.fixed(...)` trong test và `Instant.now(clock)` trong SUT.

**Câu 6.** Vì sao vẫn có thể gọi mock instance từ worker?

**Đáp án:** Vì worker nhận/giữ cùng tham chiếu Java tới mock instance đã inject. Đây khác với scoped registration của `MockedStatic`/`MockedConstruction`. Nên hoàn tất stubbing trước khi chạy và verification sau khi task kết thúc.

**Câu 7.** `verify(mock, timeout(500))` đã PASS. Có chứng minh `CompletableFuture` của SUT thành công không?

**Đáp án:** Không. Nó chỉ đợi lời gọi xuất hiện; pipeline có thể còn đang chạy hoặc đã thất bại. Cần quan sát future và assertion theo hợp đồng completion.

**Câu 8.** Đóng `MockedStatic` có đồng nghĩa executor dừng không?

**Đáp án:** Không. `close()` giải phóng scoped interception; executor có vòng đời riêng, cần shutdown/cleanup.

### Ghi nhớ

- **`MockedStatic` và `MockedConstruction` có scope gắn với thread sở hữu**; chúng không tự áp dụng sang worker thread.
- **Mock instance thông thường** có thể được truyền cho service bất đồng bộ, nhưng cần stub trước và verify sau completion.
- **Thời điểm thực thi** quan trọng: task được xếp trong scope nhưng chạy sau `close()` không còn chịu scope đó.
- **`thenApply` không cam kết callback chạy trên JUnit thread**; explicit executor cho `thenApplyAsync` giúp xác định nơi chạy nhưng không truyền Mockito scope.
- Thay mock static/constructor bằng **`Clock`, factory và interface được inject** để test rõ ràng, xác định và dễ refactor.
- **`Future.get(timeout)` / `CompletableFuture` completion** bảo vệ kết quả xử lý; `verify(timeout)` chỉ bảo vệ việc lời gọi xuất hiện.
- Luôn **đóng scoped mock**, **dọn executor** và phân biệt kiểm thử thứ tự với kiểm thử thread safety thực sự.
