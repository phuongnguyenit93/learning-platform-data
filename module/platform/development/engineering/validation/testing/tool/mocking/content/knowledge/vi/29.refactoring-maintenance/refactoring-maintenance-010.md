# Theo dõi test chập chờn, rò rỉ tài nguyên và trạng thái toàn cục

> **Chương:** Tái cấu trúc và bảo trì. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học hướng dẫn nhận diện và xử lý **flaky test** (test chập chờn), **resource leak** (rò rỉ tài nguyên) và **shared/global state** trong unit test Java 17, JUnit Jupiter và Mockito. Trọng tâm là tạo test double đúng vòng đời, đóng `MockedStatic`/`MockedConstruction`, dọn thread, executor, file và trạng thái tĩnh, đồng thời phân biệt lỗi của test với race condition hoặc lỗi nghiệp vụ thực sự. Mục tiêu cuối là bộ test chạy lặp lại đáng tin cậy, quan sát đúng hợp đồng và không gãy vô ích sau refactor.

## 1. Một test xanh một lần chưa chắc đáng tin cậy

Một test lý tưởng cho **cùng code, cùng điều kiện đầu vào được kiểm soát** phải đưa ra cùng kết quả dù được chạy:

- Riêng lẻ hoặc cùng toàn bộ test suite.
- Trước hoặc sau một test khác.
- Trên máy phát triển và trong CI tương đương.
- Nhiều lần liên tiếp.
- Ở thứ tự thực thi khác nhau.
- Trong chế độ song song nếu dự án chủ ý hỗ trợ song song.

**Flaky test** là test có thể pass hoặc fail không ổn định mà không có thay đổi tương ứng ở chức năng đang kiểm tra. Đôi khi lỗi nằm ở test; đôi khi test chỉ tình cờ làm lộ một race condition trong production. Không nên tự động gắn nhãn “flaky = test sai”.

Ví dụ dấu hiệu đáng điều tra:

```text
Run 1: CheckoutServiceTest PASS
Run 2: CheckoutServiceTest PASS
Run 3: CheckoutServiceTest FAIL — Wanted but not invoked
Run 4: CheckoutServiceTest PASS
Run 5: CheckoutServiceTest FAIL — Port already in use
```

Hai loại thông báo trên có thể có **hai nguyên nhân khác nhau**. `Wanted but not invoked` có thể do test verify trước khi tác vụ bất đồng bộ hoàn tất. `Port already in use` thường gợi ý socket/server chưa được đóng hoặc hai test dùng cùng một cổng cố định.

### Ba nhóm vấn đề thường kết hợp

| Nhóm | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Không xác định (nondeterminism)** | Kết quả phụ thuộc lịch chạy, thời gian, dữ liệu ngẫu nhiên, network | Test dùng `Thread.sleep(100)` rồi verify message. |
| **Rò rỉ tài nguyên** | Một test không giải phóng đối tượng hoặc handle có vòng đời | `MockedStatic` chưa `close()`; executor còn thread; file/server chưa đóng. |
| **Rò rỉ trạng thái** | Dữ liệu từ test trước làm thay đổi hành vi test sau | Static flag bị bật; `ThreadLocal` không remove; singleton fake giữ dữ liệu. |

Ba nhóm có thể chồng nhau: một executor không đóng có thể tiếp tục cập nhật singleton sau khi test kết thúc, làm test sau fail ngẫu nhiên.

## 2. Chẩn đoán trước khi “sửa” bằng retry hoặc sleep

Khi một test thất bại không đều, đừng lập tức:

- Thêm `Thread.sleep(...)` dài hơn.
- Bật `lenient()` để bỏ qua cảnh báo Mockito.
- Bật `@TestMethodOrder` để ép test A chạy trước test B.
- Thêm `Mockito.reset(...)` vào mọi `@AfterEach`.
- Tăng timeout vô hạn.
- Gắn `@DirtiesContext` cho mọi Spring test.
- Đánh dấu test bị bỏ qua vô thời hạn mà không ghi nguyên nhân.

Các thao tác này có thể **che triệu chứng**, làm suite chậm và giữ nguyên lỗi gốc.

Thay vào đó, lưu tối thiểu:

1. **Test nào?** Tên class/method, commit, JDK, OS, runner, version JUnit/Mockito.
2. **Lỗi cụ thể?** Stack trace, expected/actual, exception và thời điểm.
3. **Điều kiện gây lỗi?** Chạy lẻ, chạy nhóm, chạy song song, chạy sau test nào?
4. **Tần suất?** Ví dụ thất bại 3/50 lần dưới cùng cấu hình đã ghi.
5. **Tài nguyên liên quan?** Mock scope, executor, socket, file, transaction, singleton, static state.
6. **Phân biệt production hay test?** Nếu tác vụ bất đồng bộ chạy sai, đó có thể là lỗi race thật, không chỉ là test chập chờn.

Có thể lập nhật ký ngắn:

| Trường | Ví dụ |
| --- | --- |
| Test | `NotificationServiceTest.sendOnce` |
| Môi trường | JDK 17, JUnit Jupiter, Mockito, CI Linux |
| Lỗi | `WantedButNotInvoked` khi verify publisher |
| Cách tái hiện | Song song: 4/40 lần; tuần tự: 0/40 |
| Giả thuyết | Verification chạy trước callback hoặc mock được chia sẻ |
| Thí nghiệm | Chờ bằng `Future.get`, mỗi test mock riêng |
| Bằng chứng | 40/40 lần pass sau sửa; chạy cả suite và CI |
| Hành động tiếp | Giữ test regression, theo dõi trong pipeline |

**Tỉ lệ 0/40 không chứng minh xác suất flaky là 0.** Nó chỉ tăng độ tin cậy trong điều kiện đã thử; hãy lưu cách tái hiện và chú ý thay đổi tải máy hoặc lịch chạy.

## 3. Ví dụ production: gửi thông báo bất đồng bộ

Ta dùng Java 17 và một service gửi thông báo qua `Executor`. Service chạy thật; `NotificationPort` là dependency có thể được mock để tránh gửi qua network.

Đặt `src/main/java/training/flaky/NotificationService.java`:

```java
package training.flaky;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Notification(String recipient, String message) {}

interface NotificationPort {
    void send(Notification notification);
}

public final class NotificationService {
    private final NotificationPort port;
    private final Executor executor;

    public NotificationService(NotificationPort port, Executor executor) {
        this.port = Objects.requireNonNull(port, "port");
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    public CompletableFuture<Void> sendAsync(Notification notification) {
        if (notification == null
                || notification.recipient() == null
                || notification.recipient().isBlank()
                || notification.message() == null
                || notification.message().isBlank()) {
            throw new IllegalArgumentException("Invalid notification");
        }

        return CompletableFuture.runAsync(
                () -> port.send(notification), executor
        );
    }
}
```

**Contract:** với đầu vào hợp lệ, future hoàn thành khi thao tác gửi hoàn tất hoặc hoàn thành exceptionally nếu port ném lỗi. Với đầu vào không hợp lệ, service từ chối ngay và không gọi port.

### 3.1. Test chập chờn: verify trước khi công việc kết thúc

```java
@Test
void saiViVerifyQuaSom() {
    NotificationPort port = mock(NotificationPort.class);
    ExecutorService executor = Executors.newSingleThreadExecutor();

    NotificationService sut = new NotificationService(port, executor);
    Notification notification =
            new Notification("alice@example.test", "Hello");

    sut.sendAsync(notification);

    // Sai: chưa có bảo đảm task đã được scheduler thực thi.
    verify(port).send(notification);
}
```

**Không chạy snippet trên như test chuẩn.** Nó cố tình minh họa hai lỗi: verify quá sớm **và** executor không được đóng trong `finally`. Dù tình cờ pass, thread vẫn có thể sống qua ranh giới test và làm suite treo hoặc tác động test khác.

### 3.2. Test ổn định: đồng bộ theo completion contract

Đặt `src/test/java/training/flaky/NotificationServiceTest.java`:

```java
package training.flaky;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

class NotificationServiceTest {

    @Test
    void guiDungMotThongBaoSauKhiTaskHoanThanh() throws Exception {
        NotificationPort port = mock(NotificationPort.class);
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            NotificationService sut =
                    new NotificationService(port, executor);

            Notification expected =
                    new Notification("alice@example.test", "Hello");

            // Act: future thuộc contract nên test chờ chính nó.
            sut.sendAsync(expected).get(2, TimeUnit.SECONDS);

            // Sau khi future hoàn tất, lời gọi đã xảy ra hoặc test fail.
            verify(port).send(expected);
        } finally {
            executor.shutdownNow();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Executor did not terminate"
                );
            }
        }
    }

    @Test
    void inputKhongHopLeBiChanTruocKhiSchedule() {
        NotificationPort port = mock(NotificationPort.class);
        // Direct executor chỉ chạy tác vụ ngay trên thread gọi.
        NotificationService sut =
                new NotificationService(port, Runnable::run);

        assertThrows(IllegalArgumentException.class,
                () -> sut.sendAsync(
                        new Notification(" ", "Hello")
                ));

        verifyNoInteractions(port);
    }
}
```

**Vì sao test này ổn định hơn?**

- Nó chờ `CompletableFuture` do SUT trả về — một **tín hiệu hoàn thành có ý nghĩa**.
- `get(timeout)` giới hạn thời gian đợi; khi lỗi/treo, test nhận thông tin failure có thể chẩn đoán.
- `finally` dọn executor dù assertion, verification hay future thất bại.
- Test validation dùng `Runnable::run` (direct executor) để không tạo thread thật khi không cần.

`shutdownNow()` yêu cầu ngừng task còn chạy; task chỉ kết thúc nếu hợp tác với interruption. Sau đó `awaitTermination` giúp phát hiện executor chưa dừng. Nếu test cần chạy sạch những task đang hoàn tất hợp lệ, có thể `shutdown()` và chờ một khoảng giới hạn trước khi fallback `shutdownNow()`. **Không giấu lỗi cleanup**: một executor không thể dừng là dấu hiệu cần điều tra.

## 4. Loại bỏ thời gian thực và dữ liệu ngẫu nhiên khỏi test

Các nguồn nondeterminism phổ biến:

| Phụ thuộc | Cách viết dễ flaky | Cách làm deterministic |
| --- | --- | --- |
| Đồng hồ | `LocalDateTime.now()` hoặc `System.currentTimeMillis()` trực tiếp trong SUT | Inject `Clock`, dùng `Clock.fixed(...)`. |
| Random | `new Random()` hoặc `UUID.randomUUID()` được dùng để quyết định expected | Inject generator/supplier có giá trị cố định. |
| Thread scheduler | `sleep` rồi kỳ vọng callback đã chạy | Chờ `Future`/`CountDownLatch`/tín hiệu completion. |
| Múi giờ | Phụ thuộc `ZoneId.systemDefault()` | Chỉ định `ZoneId` trong test. |
| Locale | Phụ thuộc `Locale.getDefault()` | Inject/định nghĩa locale cố định. |
| Thứ tự collection | Dựa vào iteration của cấu trúc không bảo đảm thứ tự | Sort hoặc assert theo tập hợp nếu contract không quy định thứ tự. |
| Dữ liệu test bên ngoài | Dùng bản ghi chung trong DB hoặc file trên disk | Fixture riêng, transaction/cleanup, `@TempDir`. |

### 4.1. Inject Clock thay vì fake static

Ví dụ service kiểm tra hết hạn:

```java
import java.time.Clock;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return Instant.now(clock).isAfter(deadline);
    }
}
```

Test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpiryPolicyTest {
    @Test
    void ketQuaKhongPhuThuocDongHoMay() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-01T10:00:00Z"),
                ZoneOffset.UTC
        );
        ExpiryPolicy sut = new ExpiryPolicy(clock);

        assertTrue(sut.expired(
                Instant.parse("2026-01-01T09:59:59Z")
        ));
        assertFalse(sut.expired(
                Instant.parse("2026-01-01T10:00:00Z")
        ));
    }
}
```

`Clock.fixed` là object thật, không cần Mockito mock. Cách này dễ bảo trì hơn static mocking khi production code có thể đổi thiết kế.

### 4.2. Không dùng Thread.sleep như điều kiện đúng/sai

```java
service.sendAsync(message);
Thread.sleep(100); // Có thể pass trên máy nhanh, fail khi CI bận.
verify(port).send(message);
```

`100 ms` không có quan hệ bảo đảm với sự kiện gửi hoàn tất. Tăng lên `1_000 ms` chỉ làm chậm test và giảm xác suất thấy lỗi; nó không tạo đồng bộ hóa đúng.

Ưu tiên future, latch, callback hoặc primitive đồng bộ. Khi sản phẩm không expose tín hiệu hoàn tất, cân nhắc refactor một ranh giới như `CompletionStage` hoặc event hook thay vì bắt test đoán lịch chạy.

## 5. Mockito mock mặc định và vòng đời JUnit Jupiter

Với unit test thông thường:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock
    BillingGateway gateway;

    @Test
    void yeuCauThuPhi() {
        when(gateway.charge("C-1", 10_000L))
                .thenReturn("TX-1");

        InvoiceService sut = new InvoiceService(gateway);
        sut.createInvoice("C-1", 10_000L);

        verify(gateway).charge("C-1", 10_000L);
    }
}
```

Đây là snippet khung: `BillingGateway` và `InvoiceService` là những interface/class ứng dụng cần tồn tại với chữ ký tương ứng.

`MockitoExtension` giúp chuẩn bị annotation Mockito và quản lý session/strictness theo vòng đời Jupiter. Test không cần gọi `Mockito.reset(gateway)` hoặc `MockitoAnnotations.openMocks(this)` đồng thời nếu extension đã quản lý mock.

**Đừng nhầm strict stubbing với dọn tài nguyên.** `STRICT_STUBS` có thể báo unused stub hoặc một số mismatch, nhưng không tự đóng executor, socket, file, `MockedStatic` tự mở ngoài scope hay khôi phục biến `static` của application.

### @BeforeEach có phải nơi reset mọi thứ?

`@BeforeEach` nên dựng SUT và fixture cần dùng, không phải nơi để xóa dấu vết của test trước:

```java
@BeforeEach
void setUp() {
    sut = new InvoiceService(gateway);
}
```

Đừng đặt nhiều `when(...)` ở `@BeforeEach` nếu test validation không cần gateway: stub thừa có thể làm strictness báo lỗi, hoặc che việc mỗi test chưa tự mô tả tiền điều kiện của mình.

Nếu một test chỉ pass khi `reset(mock)` xảy ra trước, hãy tìm **mock nào đang bị chia sẻ**, liệu có `static` field giữ mock hoặc vòng đời test class đang là `PER_CLASS`. Ưu tiên mock/fixture riêng cho mỗi test và đóng mọi scope đúng thời điểm.

## 6. Rò rỉ MockedStatic: một lỗi đặc trưng khi mock static

Mockito có `mockStatic` cho phép thay hành vi static method trong **một scope**. `MockedStatic<T>` triển khai `AutoCloseable` và **phải được đóng**.

Giả sử ứng dụng cũ gọi static helper:

```java
package training.flaky;

final class LegacyFeatureFlags {
    static boolean enabled(String flag) {
        return false; // Giá trị thật minh họa.
    }
}

final class FeatureService {
    boolean canCheckout() {
        return LegacyFeatureFlags.enabled("CHECKOUT");
    }
}
```

### 6.1. Sai: scope static mock không được đóng

```java
@Test
void saiViKhongDongStaticMock() {
    MockedStatic<LegacyFeatureFlags> mocked =
            Mockito.mockStatic(LegacyFeatureFlags.class);

    mocked.when(
            () -> LegacyFeatureFlags.enabled("CHECKOUT")
    ).thenReturn(true);

    assertTrue(new FeatureService().canCheckout());

    // THIẾU mocked.close().
    // Đây là ví dụ sai, không dùng làm mẫu test.
}
```

Mockito static mocking có scope gắn với thread tạo nó theo cơ chế được tài liệu mô tả. Không đóng scope có thể để lại interception trên thread đó, làm test tiếp theo gặp lỗi kiểu:

```text
For LegacyFeatureFlags, static mocking is already registered
in the current thread
```

Hoặc một test sau có thể nhìn thấy behavior giả nếu chạy trên cùng thread. **Kết quả phụ thuộc vào cách runner tái sử dụng thread**, nên có thể chỉ fail trong cả suite, không fail khi chạy riêng.

### 6.2. Đúng: try-with-resources bảo vệ cả nhánh exception

```java
package training.flaky;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

class FeatureServiceStaticTest {
    @Test
    void mockStaticChiTonTaiTrongKhoiTest() {
        FeatureService sut = new FeatureService();

        try (MockedStatic<LegacyFeatureFlags> mocked =
                     mockStatic(LegacyFeatureFlags.class)) {

            mocked.when(
                    () -> LegacyFeatureFlags.enabled("CHECKOUT")
            ).thenReturn(true);

            assertTrue(sut.canCheckout());
            mocked.verify(
                    () -> LegacyFeatureFlags.enabled("CHECKOUT")
            );
        }

        // Scope đã đóng: trở về implementation thật.
        assertFalse(sut.canCheckout());
    }
}
```

Trong ví dụ, `FeatureService` và `LegacyFeatureFlags` nằm cùng package với test và method thật luôn trả `false` nên có thể assert sau scope. Với production thật, đừng giả định một flag luôn false nếu nó đọc config bên ngoài.

**Quy tắc:** tạo `MockedStatic` gần bước Act, dùng `try-with-resources`, không đặt vào field `static` hoặc để sống xuyên nhiều test.

### 6.3. Scope static mock không tự đi theo thread khác

Một trap khác: mở static mock ở thread test rồi gọi SUT bất đồng bộ trên executor. Vì static mocking có scope theo thread, code chạy trên worker thread **không được bảo đảm nhìn thấy static stub**.

Do đó test này sai giả định:

```java
try (MockedStatic<LegacyFeatureFlags> mocked =
             mockStatic(LegacyFeatureFlags.class)) {
    mocked.when(
            () -> LegacyFeatureFlags.enabled("CHECKOUT")
    ).thenReturn(true);

    // Code chạy trên thread khác không nhất thiết thấy static mock:
    CompletableFuture.supplyAsync(
            () -> new FeatureService().canCheckout()
    );
}
```

Không dùng `MockedStatic` như cách truyền config qua threads. Nếu feature flag là dependency của luồng bất đồng bộ, inject một `FeatureFlagReader` hoặc snapshot config thay vì phụ thuộc static mutable API.

## 7. Rò rỉ MockedConstruction: phải đóng cả interception constructor

Mockito `mockConstruction` có thể mock những instance được tạo bằng `new` trong scope hoạt động. Đối tượng `MockedConstruction<T>` cũng cần được đóng.

Ví dụ legacy service:

```java
package training.flaky;

final class LegacyHttpClient {
    String send(String payload) {
        throw new UnsupportedOperationException("Remote call");
    }
}

final class LegacyDispatcher {
    String dispatch(String payload) {
        return new LegacyHttpClient().send(payload);
    }
}
```

Test đúng:

```java
package training.flaky;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

class LegacyDispatcherTest {
    @Test
    void constructorMockChiTonTaiTrongScope() {
        try (MockedConstruction<LegacyHttpClient> mocked =
                     mockConstruction(
                             LegacyHttpClient.class,
                             (client, context) ->
                                     when(client.send("PING"))
                                             .thenReturn("ACK")
                     )) {
            LegacyDispatcher sut = new LegacyDispatcher();
            assertEquals("ACK", sut.dispatch("PING"));
            assertEquals(1, mocked.constructed().size());
        }
    }
}
```

`mockConstruction` hữu ích cho code không thể inject dependency ngay, nhưng nó không kiểm tra constructor thật hoặc HTTP adapter thật. Khi có thể refactor, hãy inject `HttpClientFactory` hoặc một interface gateway để unit test không cần interception của `new`.

Không mở `MockedConstruction` ở `@BeforeAll` rồi giữ đến cuối cả class nếu từng test cần cấu hình khác nhau. Scope càng dài, nguy cơ phụ thuộc thứ tự và rò rỉ càng lớn.

## 8. Cleanup tài nguyên khác với reset mock

Mockito mock thông thường có stubbing và lịch sử invocation; còn tài nguyên thật có **lifecycle vận hành**:

| Thứ cần dọn | Cách thường dùng | Vì sao reset Mockito không đủ |
| --- | --- | --- |
| `MockedStatic` | `try (MockedStatic<?> scope = mockStatic(...))` | Phải giải phóng registration/instrumentation scope. |
| `MockedConstruction` | `try (MockedConstruction<?> scope = mockConstruction(...))` | Phải đóng construction interception. |
| `ExecutorService` | `shutdown`/`shutdownNow` + `awaitTermination` | Thread/task không thuộc mock invocation state. |
| File/stream/socket | `try-with-resources` | Handle hệ điều hành phải được đóng thật. |
| Temporary directory | `@TempDir` của JUnit Jupiter | Dùng workspace riêng, cleanup theo vòng đời JUnit. |
| Test database | Transaction rollback, truncate hoặc fixture teardown đúng tầng | Reset mock không rollback dữ liệu DB. |
| Singleton/static field | Khôi phục giá trị cũ hoặc inject instance riêng | Mockito không quản lý biến toàn cục của SUT. |
| `ThreadLocal` | `remove()` ở thread đã `set`, tốt nhất trong `finally` | Thread pool tái sử dụng thread và giữ dữ liệu per-thread. |
| Spring ApplicationContext | Spring TestContext cache và reset bean đúng chính sách | `@DirtiesContext` là thao tác khác, không đồng nghĩa reset mock. |

Có thể đóng mock nhưng vẫn rò thread; cũng có thể dọn executor nhưng để lại static flag. **Mỗi loại state phải có owner và cleanup tương ứng.**

### 8.1. @TempDir tránh file dùng chung

Ví dụ:

```java
package training.flaky;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FileExportTest {
    @TempDir
    Path tempDir;

    @Test
    void ghiFileVaoThuMucRieng() throws Exception {
        Path output = tempDir.resolve("report.txt");
        Files.writeString(output, "OK");

        assertEquals("OK", Files.readString(output));
    }
}
```

Đây là ví dụ test thao tác file thật. Trong dự án, nên để **SUT thật nhận output directory** thay vì test trực tiếp `Files.writeString`. Điểm cần nhớ là `tempDir` độc lập theo vòng đời test được JUnit quản lý; tránh ghi vào `./report.txt` hoặc một thư mục chia sẻ mà test khác cũng có thể dùng.

### 8.2. AutoCloseable: dùng try-with-resources trong SUT

Nếu production tạo tài nguyên đóng được, hãy đóng ở nơi sở hữu nó:

```java
interface ExternalSession extends AutoCloseable {
    String execute(String command);

    @Override
    void close();
}

interface ExternalSessionFactory {
    ExternalSession open();
}

final class RemoteCommandService {
    private final ExternalSessionFactory factory;

    RemoteCommandService(ExternalSessionFactory factory) {
        this.factory = factory;
    }

    String run(String command) {
        try (ExternalSession session = factory.open()) {
            return session.execute(command);
        }
    }
}
```

Khi code có trách nhiệm sở hữu session, `try-with-resources` ở **production** bảo vệ cả đường đi thành công và exception. Test sau xác minh hành vi đúng ở boundary mà không cần mở resource thật.

```java
package training.flaky;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class RemoteCommandServiceTest {

    @Test
    void sessionDuocDongKhiThanhCong() {
        ExternalSessionFactory factory = mock(ExternalSessionFactory.class);
        ExternalSession session = mock(ExternalSession.class);
        when(factory.open()).thenReturn(session);
        when(session.execute("PING")).thenReturn("PONG");

        RemoteCommandService sut = new RemoteCommandService(factory);

        assertEquals("PONG", sut.run("PING"));
        verify(session).close(); // Một lần theo mặc định.
    }

    @Test
    void sessionVanDuocDongKhiExecuteNemLoi() {
        ExternalSessionFactory factory = mock(ExternalSessionFactory.class);
        ExternalSession session = mock(ExternalSession.class);
        when(factory.open()).thenReturn(session);
        when(session.execute("PING"))
                .thenThrow(new IllegalStateException("remote failed"));

        RemoteCommandService sut = new RemoteCommandService(factory);

        assertThrows(IllegalStateException.class,
                () -> sut.run("PING"));
        verify(session).close();
    }
}
```

`verify(session).close()` chứng minh SUT **đã yêu cầu đóng resource**. Nó không chứng minh một resource adapter thật đóng socket đúng; việc đó cần integration/contract test khi là rủi ro quan trọng.

## 9. Trạng thái static, singleton và TestInstance lifecycle

Một test dùng biến tĩnh có thể rò thông tin giữa các method, các class hoặc các lần chạy suite trong cùng JVM.

Ví dụ legacy:

```java
final class GlobalCheckoutMode {
    static boolean maintenance;
}

final class CheckoutGate {
    boolean allowed() {
        return !GlobalCheckoutMode.maintenance;
    }
}
```

**Sai:**

```java
@Test
void batBaoTri() {
    GlobalCheckoutMode.maintenance = true;
    assertFalse(new CheckoutGate().allowed());
    // Không khôi phục trạng thái.
}
```

Một test khác có thể mong `allowed()` trả `true` nhưng nhận `false` nếu chạy sau test trên.

### 9.1. Khôi phục giá trị gốc trong finally

```java
@Test
void batBaoTriNhungKhongLamNhiemTestKhac() {
    boolean previous = GlobalCheckoutMode.maintenance;
    try {
        GlobalCheckoutMode.maintenance = true;
        assertFalse(new CheckoutGate().allowed());
    } finally {
        GlobalCheckoutMode.maintenance = previous;
    }
}
```

Đây là giải pháp **cô lập tạm thời cho legacy**, không làm biến static an toàn khi hai test chạy song song trên các thread khác nhau. Hai test cùng sửa global flag vẫn có thể race và làm nhau thất bại. Nếu cần chạy song song, nên thiết kế lại state không toàn cục.

### 9.2. Thiết kế tốt hơn: inject state theo instance

```java
import java.util.function.BooleanSupplier;

final class CheckoutGate {
    private final BooleanSupplier maintenance;

    CheckoutGate(BooleanSupplier maintenance) {
        this.maintenance = maintenance;
    }

    boolean allowed() {
        return !maintenance.getAsBoolean();
    }
}
```

Trong test:

```java
CheckoutGate inMaintenance = new CheckoutGate(() -> true);
CheckoutGate inNormalMode = new CheckoutGate(() -> false);

assertFalse(inMaintenance.allowed());
assertTrue(inNormalMode.allowed());
```

Hai instance độc lập; không còn cần `finally` khôi phục static field. Đây là hướng tốt khi production code có thể refactor.

### 9.3. @TestInstance(PER_CLASS) không phải giải pháp làm sạch state

JUnit Jupiter thường tạo test class instance mới cho mỗi test method (`PER_METHOD`). Nếu bật:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureTest {
    private int counter;
}
```

thì `counter` có thể tồn tại xuyên các method. Điều này hữu ích trong một số fixture, nhưng rất dễ tạo dependency theo thứ tự nếu test thay `counter` và test sau mong giá trị khác.

`@TestMethodOrder` không sửa rò state; nó chỉ làm test phụ thuộc thứ tự **có vẻ** ổn định trong một runner. Khi thêm test mới hoặc bật parallel, lỗi có thể quay lại.

## 10. ThreadLocal và thread pool: “toàn cục theo thread” vẫn nguy hiểm

`ThreadLocal` thường dùng cho request context, tenant ID, trace ID. Nó giữ giá trị theo thread, không phải theo test. Vì thread pool tái sử dụng thread, dữ liệu một test có thể còn ở một task/test khác chạy trên cùng worker thread.

Ví dụ:

```java
final class TenantContext {
    static final ThreadLocal<String> CURRENT = new ThreadLocal<>();
}
```

**Sai:**

```java
TenantContext.CURRENT.set("tenant-A");
// Code test/SUT chạy...
// Không remove: thread này có thể được tái sử dụng.
```

**Đúng:**

```java
String previous = TenantContext.CURRENT.get();
try {
    TenantContext.CURRENT.set("tenant-A");
    // Gọi SUT trong cùng thread phù hợp.
} finally {
    if (previous == null) {
        TenantContext.CURRENT.remove();
    } else {
        TenantContext.CURRENT.set(previous);
    }
}
```

Nếu test tạo giá trị mới trên một worker thread riêng, cleanup phải chạy **trên chính worker thread đó**. Gọi `remove()` trên JUnit test thread không dọn được ThreadLocal của executor worker.

Với code production có interceptor/filter, cleanup nên được đặt trong `try/finally` ở ranh giới request/task. Chỉ dọn ThreadLocal trong test sẽ không ngăn leak khi chạy thật.

## 11. Parallel execution phóng đại lỗi chia sẻ trạng thái

JUnit Jupiter có thể chạy song song theo cấu hình dự án. Song song hóa làm lộ những giả định ẩn:

- Hai test sửa cùng static flag.
- Hai class cùng ghi file tên cố định.
- Hai test cùng mock static trên các thread khác nhau nhưng kỳ vọng scope toàn JVM.
- Một test reset mock singleton trong lúc test khác vẫn dùng.
- Hai integration test dùng cùng row ID, database transaction hoặc port.
- Một callback async tiếp tục chạy sau khi test kết thúc và chạm mock vừa được test sau tái cấu hình.

### 11.1. Với Spring mock bean dùng chung context

Spring TestContext có thể cache ApplicationContext. Một `@MockitoBean` thường là bean singleton trong context dùng chung giữa các test có cấu hình tương thích. Spring có thể reset mock theo chính sách sau mỗi test method, nhưng điều đó **không tạo cô lập giữa hai method chạy đồng thời trên cùng mock bean**.

Nếu test A đang stub/verify cùng mock mà test B reset, kết quả có thể phụ thuộc lịch chạy. Giải pháp:

- Tránh song song các test cùng chia sẻ mutable singleton mock bean.
- Dùng unit test thuần với mock riêng cho mỗi method khi không cần Spring context.
- Cách ly context hoặc tài nguyên theo test khi có yêu cầu tương thích, cân nhắc chi phí.
- Không thêm `reset(mock)` thủ công để “khắc phục” race: reset cũng tác động lên shared object.

### 11.2. @ResourceLock là giải pháp tạm khi không thể tách global state

JUnit Jupiter cung cấp cơ chế điều phối truy cập tài nguyên được đặt tên trong chế độ parallel, ví dụ:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.Test;

@ResourceLock(
        value = "GLOBAL_CHECKOUT_MODE",
        mode = ResourceAccessMode.READ_WRITE
)
class LegacyGlobalModeTest {
    @Test
    void testMaintenance() {
        // Thiết lập flag, assert, rồi restore trong finally.
    }
}
```

`@ResourceLock` phối hợp **giữa các test Jupiter cùng khai báo khóa tài nguyên tương ứng**. Nó không khóa thread bên ngoài JUnit, không tự khôi phục static flag và không giúp gì nếu một test khác sửa cùng global state mà không dùng khóa.

Nếu tạm thời cần khóa, dùng chung một tên resource trên **mọi** test cùng truy cập state đó. Về lâu dài, tốt hơn là inject dependency và loại bỏ global mutable state.

## 12. Mockito verify timeout và những giới hạn phải hiểu

Mockito có `timeout(ms)` cho verification bất đồng bộ:

```java
verify(port, timeout(1_000).times(1)).send(expected);
```

API này **đợi tương tác khớp xuất hiện trên mock**, không đợi toàn bộ operation của SUT hoàn tất, không dọn executor và không chứng minh không có lời gọi thứ hai xảy ra **sau** khi verification đã pass.

Ví dụ một bug gửi hai lần nhưng có độ trễ:

```text
t=0ms:   submit task
t=20ms:  port.send(message) lần 1
t=25ms:  verify(timeout(1000).times(1)) có thể pass
t=80ms:  port.send(message) lần 2 (bug)
```

Nếu contract là **gửi đúng một lần**, tốt hơn là chờ operation/task hoàn tất qua `Future`, sau đó verify `times(1)` khi không còn lời gọi tiếp tục chạy. Trong hệ thống event-driven không có completion future, nên tạo test seam có tín hiệu/đồng bộ rõ ràng thay vì mong một lần verify sớm chứng minh cardinality mãi mãi.

`timeout(ms)` cũng không thay `assertTimeout` của JUnit: một bên quan sát tương tác mock, bên kia giới hạn thời gian của một đoạn code. `assertTimeoutPreemptively` chạy executable ở thread khác trong JUnit Jupiter, có thể phá giả định về `ThreadLocal`, transaction hoặc static mock scope của test thread. Dùng rất thận trọng.

## 13. Ngăn test phụ thuộc thứ tự và dữ liệu của test trước

Một test không nên yêu cầu:

- Test A chạy trước để tạo một record.
- Test B chạy sau để dọn state.
- Test C chạy cuối để kiểm tra không còn invocation.
- `@BeforeAll` tạo một mock dùng chung, mỗi test `reset` lại.
- Một fake repository `static` mang dữ liệu từ case trước.

Ví dụ sai:

```java
static final Map<String, Order> ORDERS = new HashMap<>();

@Test
void testA() {
    ORDERS.put("ORD-1", order);
}

@Test
void testB() {
    assertTrue(ORDERS.containsKey("ORD-1"));
}
```

`testB` chỉ pass nếu `testA` đã chạy và đi tới bước ghi dữ liệu. Test riêng lẻ sẽ fail.

Sửa bằng cách tạo fixture trong **chính test cần dùng**:

```java
@Test
void timDuocDonDaTonTai() {
    Map<String, Order> orders = new HashMap<>();
    Order expected = new Order("ORD-1");
    orders.put(expected.id(), expected);

    OrderService sut = new OrderService(orders);

    assertEquals(expected, sut.find("ORD-1").orElseThrow());
}
```

Các snippet này mang tính minh họa và giả định `Order`/`OrderService` trong dự án có constructor, method tương ứng. Chúng không phải mã production của `NotificationService` ở mục 3.

**Độc lập không có nghĩa không dùng chung code fixture.** Ta vẫn có thể dùng helper hoặc factory để tạo dữ liệu giống nhau, miễn là mỗi test nhận **instance/state riêng** thay vì phụ thuộc dữ liệu do test khác để lại.

## 14. Khi test chỉ fail trên CI hoặc trên máy khác

Một bài kiểm thử có thể ổn định khi chạy riêng trên IDE nhưng chập chờn trong CI bởi những khác biệt:

| Yếu tố | Triệu chứng | Hướng kiểm tra |
| --- | --- | --- |
| CPU/load | Timeout hoặc `sleep` không đủ | Chờ completion, tránh phụ thuộc tốc độ. |
| Múi giờ/locale | Sai ngày, format hoặc phân cách thập phân | `Clock`/`ZoneId`/`Locale` cố định. |
| Hệ điều hành | File lock, path separator, case sensitivity | Dùng `Path`/`@TempDir`, không hardcode path. |
| JDK/test runner | Instrumentation Mockito/JVM hoặc test ordering thay đổi | Ghi version và mock maker, kiểm tra runner. |
| Chạy song song | Shared mock/static/database state bị tranh chấp | Cô lập state và điều phối test khi thật sự cần. |
| Network/DNS | Request tới hệ thống ngoài fail không đều | Mock tại boundary cho unit test; integration test có môi trường riêng. |
| Port | `BindException: Address already in use` | Dùng port cấp phát động, luôn đóng server. |
| File/database chung | Hai test ghi cùng dữ liệu hoặc cleanup của test này xóa dữ liệu test kia | Fixture định danh riêng, transaction/cleanup rõ ràng. |
| Clock thực | Test chạy sát nửa đêm hoặc mốc hết hạn | Fixed clock. |
| Timeouts cao bất thường | CI bị chậm hoặc deadlock | Điều tra thread dump/tác vụ treo, không chỉ tăng timeout. |

Nếu lỗi chỉ có khi chạy full suite, hãy thử phân nhóm test để tìm test **gây ô nhiễm state** trước test bị hỏng. Một test hoàn toàn đúng vẫn có thể thất bại do test khác không đóng static mock hay sửa singleton.

Tập trung vào **thứ tự gây lỗi và tài nguyên bị giữ**, không chỉ vào test xuất hiện ở cuối stack trace.

## 15. Quy trình điều tra và xác nhận sửa lỗi

### Bước 1 — Ghi nhận và cô lập

Chụp lại stack trace, seed hoặc dữ liệu random nếu có, JDK, Mockito/JUnit version, OS và chạy song song hay không. Chạy lẻ test hỏng, chạy cả class và chạy nhóm nghi ngờ. Nếu cần lặp nhiều lần, dùng khả năng của CI/build runner theo quy trình dự án; không tạo test tự gọi lại SUT nhiều lần trong một method rồi nhầm đó là tái hiện môi trường.

### Bước 2 — Tạo giả thuyết cụ thể

Ví dụ:

- `Wanted but not invoked` → callback chưa hoàn tất hoặc verify nhầm mock.
- `static mocking is already registered` → scope `MockedStatic` chưa đóng trên thread đó.
- `Port already in use` → server/socket chưa đóng hoặc cổng cố định.
- Test pass riêng, fail cùng class → static/singleton/mock dùng chung.
- Test fail chỉ song song → race với shared state hoặc cleanup.
- Test fail qua nửa đêm → phụ thuộc đồng hồ/múi giờ.

Một giả thuyết nên dẫn tới **thí nghiệm có kết quả quan sát được**, không phải chỉ thay đổi ngẫu nhiên.

### Bước 3 — Sửa đúng loại state

| Nguyên nhân gốc | Sửa đúng hướng |
| --- | --- |
| Verify sớm | Chờ `Future` hoặc tín hiệu completion. |
| Không đóng executor | `try/finally` + shutdown + awaitTermination. |
| Không đóng `MockedStatic` | `try-with-resources`. |
| Không đóng `MockedConstruction` | `try-with-resources`. |
| Static flag | Khôi phục trong `finally`, tốt hơn là inject state. |
| ThreadLocal | `remove` ở đúng thread, ở ranh giới xử lý task. |
| Shared fake/mock | Tạo fixture riêng theo test. |
| File chung | `@TempDir` và path riêng. |
| DB chung | Rollback/cleanup riêng, ID riêng và transaction semantics rõ. |
| Thứ tự test ẩn | Loại bỏ phụ thuộc thay vì ép `@TestMethodOrder`. |

### Bước 4 — Xác nhận bằng nhiều điều kiện

Sau sửa, kiểm tra:

1. Test chạy riêng.
2. Test chạy cùng class.
3. Test chạy cùng nhóm từng gây lỗi.
4. Cả suite.
5. Chế độ song song nếu dự án hỗ trợ.
6. CI trên JDK/OS mục tiêu.
7. Không còn resource hoặc task rò sau khi test kết thúc.

**Giữ lại test regression** thể hiện nguyên nhân từng có. Ví dụ nếu bug là quên đóng session trên nhánh exception, test nên verify `close()` khi exception xảy ra, thay vì chỉ test nhánh thành công.

### Bước 5 — Theo dõi thay vì “sửa xong là quên”

Một chỉ số hữu ích là **số lần flaky failure theo nhóm nguyên nhân** (race, timeout, resource, global state, môi trường) và số test đang bị quarantine/skip. Khi test tái phát, ghi lại cùng dạng dữ liệu để tránh sửa triệu chứng nhiều lần.

Không dùng retry để biến lần chạy cuối thành màu xanh mà xóa đi tín hiệu lỗi đầu tiên. Nếu pipeline buộc retry tạm thời, vẫn phải lưu và hiển thị lần fail đầu cùng task sửa gốc.

## 16. Những lỗi thường gặp khi bảo trì test Mockito

| Triệu chứng | Khả năng liên quan | Điều không nên làm | Hướng sửa |
| --- | --- | --- | --- |
| Test `verify` fail ngẫu nhiên | Công việc async chưa hoàn tất | Tăng `sleep` vô hạn | Chờ completion của SUT. |
| Static mock already registered | Quên `close()` hoặc scope quá dài | `reset(mock)` | `try-with-resources` cho `MockedStatic`. |
| Construction mock ảnh hưởng test khác | Scope `MockedConstruction` không đóng | Chạy lại đến khi pass | Đóng scope và hạn chế interception. |
| Test khác thấy flag bị bật | Static/singleton state không restore | Ép thứ tự bằng `@TestMethodOrder` | Inject state hoặc restore trong `finally`. |
| Test chỉ fail song song | Shared mutable mock/fixture | Tắt toàn bộ kiểm tra | Cô lập state, điều phối nhóm legacy. |
| JVM test treo không thoát | Executor/thread còn sống | Đặt timeout thật dài | Shutdown và await termination, điều tra task. |
| File không xóa được ở Windows | Stream/socket chưa đóng | Bỏ cleanup | `try-with-resources`, `@TempDir`. |
| `UnnecessaryStubbingException` | Stub thừa trong fixture chung | Dùng `lenient()` toàn class | Đặt stub trong test thực sự cần. |
| `PotentialStubbingProblem` | Lời gọi khác dữ liệu đã stub | Dùng `any()` cho mọi đối số | Kiểm tra contract, mock instance và dữ liệu. |
| `WantedButNotInvoked` | Wrong mock/wiring hoặc async race | Verify mọi mock khác | Kiểm tra instance và thời điểm verification. |
| Test “pass riêng” nhưng “fail cùng suite” | Ô nhiễm state từ test khác | Bỏ qua cả nhóm | Tìm test gây ô nhiễm, đóng/restore resource. |
| Test chậm sau `@DirtiesContext` | Tạo Spring context lại quá nhiều | Giữ `@DirtiesContext` cho mọi class | Chỉ dirty khi context state thật sự bị đổi. |
| Đếm lời gọi thay đổi sau refactor | Over-verification | Thêm nhiều `times()` hơn | Assert output/side effect contract, bỏ verify nội bộ. |
| Retry che lỗi thực | Race hoặc resource leak chưa sửa | Chỉ xem kết quả run cuối | Giữ failure evidence, thêm regression đúng nguyên nhân. |

## 17. Bài thực hành

### Bài A — Tìm race trong test bất đồng bộ

Cho:

```java
sut.sendAsync(new Notification("a@example.test", "Hello"));
verify(port).send(new Notification("a@example.test", "Hello"));
```

Giải thích vì sao không có **happens-before** bảo đảm callback đã chạy trước verification. Sửa bằng cách chờ `CompletableFuture` trả về. Viết `finally` để đóng executor nếu test sở hữu nó.

### Bài B — Đóng static mock

Cho test:

```java
MockedStatic<LegacyFeatureFlags> mocked =
        mockStatic(LegacyFeatureFlags.class);

mocked.when(
        () -> LegacyFeatureFlags.enabled("CHECKOUT")
).thenReturn(true);
assertTrue(new FeatureService().canCheckout());
```

Bổ sung `try-with-resources`. Giải thích vì sao `Mockito.reset(mock)` không thay cho `close()` của static mock scope.

### Bài C — Chẩn đoán lỗi chỉ có khi chạy cả suite

Test B fail với thông báo static mock đã đăng ký, nhưng chạy riêng thì pass. Test A được chạy trước và có `mockStatic` không đóng. Viết giả thuyết, thí nghiệm và hướng sửa. Vì sao lỗi có thể phụ thuộc thread mà runner dùng?

### Bài D — Khôi phục global state

Có `GlobalCheckoutMode.maintenance` bị một test bật lên. Viết `try/finally` để giữ giá trị cũ. Sau đó phác thảo thiết kế inject `BooleanSupplier` để loại bỏ phụ thuộc vào static state.

### Bài E — ThreadLocal trong thread pool

Một worker task đặt `TenantContext.CURRENT.set("A")` nhưng không remove. Task sau chạy trên cùng thread thấy tenant A sai. Đề xuất cleanup **bên trong task ở cùng thread**, và giải thích vì sao gọi remove trên test thread không dọn worker thread.

### Bài F — Port/file và tài nguyên thật

Hai integration test dùng chung cổng 8080 và cùng file `./output.json`. Chỉ ra hai dạng tranh chấp. Đề xuất dùng cổng ngẫu nhiên/được cấp phát động, `@TempDir`, đóng server/stream, cleanup có chủ đích.

### Bài G — MockedConstruction không chứng minh adapter thật

Test dùng `mockConstruction(LegacyHttpClient.class)` để trả `ACK` cho `send`. Nêu chính xác test bảo vệ điều gì và không chứng minh được điều gì. Đề xuất refactor factory injection hoặc integration test HTTP adapter nếu cần xác nhận giao tiếp thật.

### Bài H — Xây checklist theo dõi flakiness

Một test thất bại 2/30 lần trên CI khi chạy song song, không fail trong IDE. Viết báo cáo tối thiểu gồm JDK, runner, số lần, stack trace, test liên quan, giả thuyết, thí nghiệm, bản sửa và cách xác nhận. Không kết luận “đã hết flaky” chỉ sau một lần pass.

### Đáp án định hướng

- **A:** Chờ future hoặc tín hiệu completion; dọn executor trong `finally`.
- **B:** `MockedStatic` cần `close`; try-with-resources bảo đảm đóng khi assertion fail.
- **C:** Test A để lại mock scope trên thread tái sử dụng; sửa A, không chỉ sửa B.
- **D:** Restore static flag trong finally; tốt hơn inject state theo instance.
- **E:** ThreadLocal được lưu theo thread; cleanup phải diễn ra trên chính worker.
- **F:** Cổng và file là tài nguyên toàn cục ở mức process/OS; phải cô lập và đóng.
- **G:** Construction mock kiểm tra orchestration của SUT, không kiểm tra constructor/HTTP thật.
- **H:** Lưu bằng chứng và lặp lại dưới cấu hình gây lỗi; phân biệt môi trường, race và resource.

## 18. Checklist chất lượng và bảo trì

- [ ] Tôi biết test đang kiểm tra output/state/exception hay side effect nào.
- [ ] Tôi không dùng retry/sleep để che một lỗi chưa hiểu nguyên nhân.
- [ ] Tôi lưu môi trường, stack trace, điều kiện tái hiện và tần suất lỗi.
- [ ] Tôi xác định test có phụ thuộc test khác, thứ tự chạy hoặc shared fixture không.
- [ ] Tôi dùng `Clock.fixed` hoặc generator cố định khi thời gian/ngẫu nhiên không thuộc điều đang test.
- [ ] Tôi chờ hoàn thành bằng future/latch thay vì đoán thời gian.
- [ ] Tôi đóng mọi `MockedStatic` bằng `try-with-resources`.
- [ ] Tôi đóng mọi `MockedConstruction` bằng `try-with-resources`.
- [ ] Tôi không kỳ vọng static mock scope tự áp dụng sang worker thread khác.
- [ ] Tôi dọn executor, socket, stream và file do test sở hữu.
- [ ] Tôi dùng `@TempDir` thay vì file tên cố định trong thư mục dùng chung.
- [ ] Tôi khôi phục static/singleton state nếu chưa thể bỏ nó.
- [ ] Tôi dọn `ThreadLocal` trên chính thread đã thiết lập nó.
- [ ] Tôi không bật `@TestInstance(PER_CLASS)` hoặc `@TestMethodOrder` để che dependency.
- [ ] Tôi tránh chia sẻ mutable mock/Spring mock bean giữa các test chạy song song.
- [ ] Tôi hiểu `Mockito.reset` và strict stubbing không phải cơ chế cleanup tài nguyên thật.
- [ ] Tôi chỉ dùng `@ResourceLock` như một điều phối tạm khi có global state thực sự.
- [ ] Tôi không xem `verify(timeout(...))` là bằng chứng tác vụ đã hoàn thành và không gọi thêm.
- [ ] Tôi giữ assert output/side effect theo contract, tránh over-verification sau refactor.
- [ ] Tôi xác nhận bản sửa bằng test riêng, nhóm gây lỗi, full suite và CI phù hợp.
- [ ] Tôi giữ regression test và không xóa dấu vết flaky failure khi pipeline retry.

**Kết luận:** Test chập chờn thường bắt nguồn từ **thời điểm quan sát chưa đúng, tài nguyên không được đóng hoặc trạng thái dùng chung không được cô lập**. Đối với JUnit Jupiter và Mockito, hãy giữ SUT thật, chỉ mock dependency phù hợp, đóng `MockedStatic`/`MockedConstruction` theo scope, dọn executor/ThreadLocal/file và dùng tín hiệu hoàn thành thay cho `sleep`. Xác nhận kết quả và side effect theo **contract nghiệp vụ**, ghi lại bằng chứng tái hiện và kiểm thử lại trong đúng điều kiện từng gây lỗi. Cách làm này khiến suite đáng tin hơn, giảm false alarm và giúp refactor mà không vô tình che lỗi thật.

