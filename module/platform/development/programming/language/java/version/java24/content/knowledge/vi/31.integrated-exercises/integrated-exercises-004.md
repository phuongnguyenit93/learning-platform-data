# Tổ chức tác vụ I/O với virtual thread, StructuredTaskScope và ScopedValue

> **Bài thực hành tổng hợp Java 24 — cập nhật 29/11/2026.** Ba thành phần được phối hợp trong bài có **trạng thái phiên bản khác nhau**: **virtual threads** là tính năng chính thức từ **JDK 21 (JEP 444)**; **JDK 24 (JEP 491)** loại bỏ phần lớn hiện tượng virtual thread bị *pin* carrier khi dùng `synchronized`; **Scoped Values** vẫn là **preview thứ tư ở JDK 24 (JEP 487)** nhưng đã **chính thức từ JDK 25 (JEP 506)**; **Structured Concurrency/`StructuredTaskScope`** là **preview thứ tư ở JDK 24 (JEP 499)**, tiếp tục preview trong JDK 25/26 và **preview thứ bảy ở JDK 27 (JEP 533)**. Bài dùng **JDK 25 LTS hoặc JDK 27**, biên dịch/chạy đúng cờ preview cho `StructuredTaskScope`, không khuyến nghị copy các lớp `ShutdownOnFailure`/`ShutdownOnSuccess` của JDK 24 sang JDK mới.

## 1. Đề bài thực tế và tiêu chí hoàn thành

Bạn xây một API **trang tổng hợp đơn hàng**. Khi nhận yêu cầu của người dùng, service phải lấy song song dữ liệu từ ba nguồn I/O:

1. **Profile service:** lấy tên hiển thị của tài khoản.
2. **Orders service:** lấy tổng số đơn hàng.
3. **Recommendations service:** lấy một gợi ý sản phẩm phù hợp.

Mỗi nguồn có thể phải **chờ I/O** (HTTP, database query hoặc RPC). Dữ liệu về **request ID và tenant ID** cần đi theo tất cả các tác vụ để log/trace chính xác. Nếu **bất kỳ nguồn bắt buộc nào thất bại**, service phải **hủy những tác vụ chị em không còn cần thiết**, không để thread tiếp tục chạy không quản lý sau khi request kết thúc.

**Yêu cầu của bài:**

- Dùng **virtual threads** để phục vụ những tác vụ I/O có nhiều thời gian chờ, **không tạo fixed pool giới hạn số virtual threads như một cách chống quá tải**.
- Dùng **`StructuredTaskScope`** để ràng buộc vòng đời ba subtasks vào một request và phối hợp **fork → join → get → close**.
- Dùng **`ScopedValue`** để truyền **request context bất biến**, tránh static mutable variable hay `ThreadLocal.set/remove` thủ công.
- Có **success path**, **failure/cancellation path**, bài kiểm tra **cách ly hai request**, hướng dẫn **deadline/backpressure**.
- Có lệnh biên dịch và chạy trên **JDK 25 và JDK 27**, biết nơi cần điều chỉnh API preview theo phiên bản.
- Có checklist kiểm thử correctness, security, resource limits và quan sát production; **không kết luận bằng benchmark giả hoặc output thời gian cố định**.

### Luồng mong đợi

```text
Request R-101, tenant-a
           |
           v
  ScopedValue.where(REQUEST, immutable context)
           |
           v
  StructuredTaskScope.open()   [owner: request thread]
           |
           +--> virtual thread A --> Profile I/O -----------+
           |                                                |
           +--> virtual thread B --> Orders I/O ------------+--> join()
           |                                                |        |
           +--> virtual thread C --> Recommendations I/O ---+        v
           |                                                    get() thành công
           |                                                        |
           +----- nếu một task fail: cancel/interrupt siblings ----+
                                                                    |
                                                              close scope
                                                                    |
                                                    build response / report failure
```

**Mốc hoàn thành:** Mọi subtask đều **kết thúc trước khi request rời scope**, context được nhận đúng ở từng subtask, không có dữ liệu **tenant khác** lọt vào response, và failure của một thành phần bắt buộc không tạo ra công việc nền vô chủ. Trong bài demo, thời gian chờ giả lập bằng `Thread.sleep` để tái hiện hành vi **blocking/waiting**, còn mục 11 minh họa áp dụng vào **HTTP I/O thật**.

## 2. Bản đồ phiên bản: dùng API nào vào cuối năm 2026?

| Năng lực | JDK 24 | JDK 25 LTS | JDK 26 | JDK 27 | Kết luận khi lập dự án mới |
|---|---|---|---|---|---|
| Virtual threads (`Thread.ofVirtual`, `Thread.startVirtualThread`, virtual-thread-per-task executor) | **Chính thức** | Chính thức | Chính thức | Chính thức | Dùng được ổn định, không cần preview. |
| Virtual threads với `synchronized` | **JEP 491 đã xử lý pinning do monitor** | Áp dụng | Áp dụng | Áp dụng | Không áp dụng máy móc lời khuyên “cấm synchronized trên virtual thread” từ tài liệu JDK 21–23. |
| `ScopedValue` | **Preview thứ tư, JEP 487** | **Chính thức, JEP 506** | Chính thức | Chính thức | Dùng JDK 25+ nếu muốn API stable. |
| `StructuredTaskScope` | **Preview thứ tư, JEP 499** — `ShutdownOnFailure`/`ShutdownOnSuccess` | **Preview thứ năm, JEP 505** — `open()` và `Joiner` | **Preview thứ sáu, JEP 525** | **Preview thứ bảy, JEP 533** | Bật `--enable-preview` và **biên dịch lại cho mỗi JDK**, không giữ binary preview cũ để chạy JVM mới. |
| `ScopedValue` inheritance vào subtasks | Có với structured scope cùng thời kỳ | Có | Có | Có | Mở scope **bên trong binding** để scope capture context cho threads forked. |
| Exception khi default `StructuredTaskScope.open().join()` nhận failure | Theo preview JDK 24 riêng | `StructuredTaskScope.FailedException` (unchecked) | Thay đổi/tiếp tục tinh chỉnh | **`ExecutionException` (checked)** | Không viết chung một `catch` dựa vào loại exception preview cũ rồi cho rằng đã portable. |

### Ba điều cần nhớ

**Một:** virtual thread không đồng nghĩa Structured Concurrency. Bạn có thể tạo virtual thread bằng `Thread.startVirtualThread` hoặc `Executors.newVirtualThreadPerTaskExecutor()` mà không dùng `StructuredTaskScope`. Nhưng khi gom nhiều I/O **cùng thuộc một request**, structured scope cung cấp **vòng đời và chính sách lỗi** rõ hơn.

**Hai:** `ScopedValue` không phải “ThreadLocal tự động truyền qua mọi thread”. Binding mang tính **thread-specific**, được kế thừa theo **structured child threads** khi scope được mở đúng chỗ; một virtual thread độc lập hoặc thread pool không tự nhận binding của request theo cách tùy ý.

**Ba:** API preview có thể thay đổi **source và binary compatibility**. `javac --enable-preview --release 25` tạo class dùng preview theo **JDK 25**; Java 27 không nhận class preview JDK 25 như một bản nhị phân portable. Hãy **biên dịch lại source bằng `--release 27` trên JDK 27**, đồng thời đối chiếu thay đổi API/Javadoc của JEP 533.

## 3. Phân vai ba công cụ trong một request

| Công cụ | Giải quyết vấn đề gì? | Không giải quyết điều gì? |
|---|---|---|
| **Virtual thread** | Chi phí thấp cho **nhiều tác vụ đồng thời phần lớn chờ I/O**; code vẫn viết theo phong cách blocking dễ đọc. | Không tăng băng thông database, không đảm bảo CPU-bound chạy nhanh, không tự giới hạn số kết nối hoặc request tới backend. |
| **StructuredTaskScope** | Gom các subtasks cùng vòng đời request; `join`, tổng hợp kết quả, cancel siblings và `close`; hỗ trợ observability theo cấu trúc task. | Không bảo đảm hard kill được một subtask phớt lờ interruption; không thay circuit breaker, rate limiting hay timeout ở network client. |
| **ScopedValue** | Cấp **ngữ cảnh chỉ đọc theo dynamic scope**, được inherited bởi structured subtasks; thu hồi binding tự động khi scope kết thúc. | Không xác thực tenant/user, không tự chặn cross-tenant access, không làm mutable object thành immutable và không tự động truyền qua mọi executor. |

### Tại sao không dùng một fixed pool 10 virtual threads?

Một số hệ thống cũ có thói quen:

```java
// Không khuyến nghị dùng fixed virtual-thread pool để throttle I/O.
var workers = Executors.newFixedThreadPool(10);
```

`newFixedThreadPool(10)` **không tạo virtual threads**; nó dùng platform threads theo default thread factory. Kể cả khi tự viết factory trả virtual threads, việc giới hạn một “pool virtual threads” thường là **sai mức abstraction**. Hãy tạo virtual thread **cho từng task**; nếu downstream chỉ chịu được 10 request đồng thời, giới hạn **số lần gọi downstream** bằng `Semaphore`, rate limiter, connection pool hoặc queue có bounded capacity.

**Thực hành bền vững:** concurrency limit là chính sách bảo vệ **tài nguyên khan hiếm**, không phải lý do để giữ một nhóm virtual thread tái sử dụng như platform-thread pool.

## 4. Thiết kế dữ liệu và contract của bài demo

Sử dụng một `record` làm request context:

```java
record RequestContext(String requestId, String tenantId) {
    RequestContext {
        if (requestId == null || requestId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing request identity");
        }
    }
}
```

Hai trường là `String` bất biến, nên an toàn để **nhiều subtasks chỉ đọc**. Trong ứng dụng thật, `tenantId`/`userId` phải được lấy từ **authentication đã xác minh**, không nhận nguyên một HTTP header hoặc JSON do client tự gán rồi xem là đáng tin.

Mỗi task trả một kết quả thuần bất biến (record), **không cần chia sẻ mutable `HashMap` để ghi dữ liệu đồng thời**:

```text
Profile  -> Profile(name)
Orders   -> Orders(count)
Suggest  -> Recommendation(title)
             |
             v
         Dashboard(profile, orders, recommendation, requestId)
```

**Lợi ích:** owner đọc `Subtask.get()` **chỉ sau khi `join()` thành công**. Nếu một task fail, không “ghép tạm” response từ các task khác mà không có business rule cụ thể về partial results.

### “Thành công” phải được định nghĩa theo nghiệp vụ

- Trường hợp **all-required** của bài: ba nguồn đều bắt buộc; **một fail → request fail**.
- Trường hợp recommendations là **optional**: chỉ task này có thể bắt exception, trả kết quả dự phòng hợp lệ, còn profile/orders phải thành công. Đặt fallback **ở đúng task optional**; không bắt tất cả lỗi của scope và coi chúng như recommendations không khả dụng.
- **Cross-tenant check** phải xuất hiện ở lớp data/repository/API boundary. Việc mỗi task đọc được `ScopedValue.get()` chỉ chứng minh **context propagation**, không phải đã kiểm tra quyền.

## 5. Chương trình hoàn chỉnh: ba tác vụ I/O, context và hai request

Tạo **`IntegratedIoDemo.java`** trong thư mục thực hành riêng. Chương trình sử dụng **chỉ các Java SE APIs**, mô phỏng chờ I/O bằng `Thread.sleep`, không yêu cầu server/mạng hay thư viện ngoài. Nó cố ý dùng **tập con API chung JDK 25 và JDK 27** để cùng một source có thể biên dịch lại với phiên bản preview tương ứng.

```java
import java.util.concurrent.Executors;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.Future;

public final class IntegratedIoDemo {
    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String tenantId) {
        RequestContext {
            if (requestId == null || requestId.isBlank()
                    || tenantId == null || tenantId.isBlank()) {
                throw new IllegalArgumentException("Invalid request");
            }
        }
    }

    record Profile(String displayName) { }
    record Orders(int count) { }
    record Recommendation(String title) { }

    record Dashboard(
            String requestId,
            Profile profile,
            Orders orders,
            Recommendation recommendation) { }

    private static void audit(String task) {
        RequestContext ctx = REQUEST.get();
        System.out.printf(
                "request=%s tenant=%s task=%s virtual=%s%n",
                ctx.requestId(), ctx.tenantId(), task,
                Thread.currentThread().isVirtual());
    }

    private static Profile fetchProfile() throws InterruptedException {
        audit("profile");
        Thread.sleep(180); // Giả lập chờ HTTP/DB (ms), không phải CPU work.
        return new Profile("Display-" + REQUEST.get().tenantId());
    }

    private static Orders fetchOrders() throws InterruptedException {
        audit("orders");
        Thread.sleep(280);
        return new Orders(REQUEST.get().tenantId().equals("tenant-a")
                ? 12 : 7);
    }

    private static Recommendation fetchRecommendation()
            throws InterruptedException {
        audit("recommendation");
        Thread.sleep(220);
        return new Recommendation(
                "Offer-for-" + REQUEST.get().tenantId());
    }

    // Một request: có binding riêng, chỉ các subtasks trong scope thừa kế.
    private static Dashboard handle(RequestContext context)
            throws Exception {
        return ScopedValue.where(REQUEST, context).call(() -> {
            // JDK 25+ preview: default policy yêu cầu tất cả subtask thành công.
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(IntegratedIoDemo::fetchProfile);
                var orders = scope.fork(IntegratedIoDemo::fetchOrders);
                var recommendation =
                        scope.fork(IntegratedIoDemo::fetchRecommendation);

                // Owner thread join một lần; lỗi của task làm scope cancel.
                scope.join();

                // Chỉ đọc kết quả sau khi join() trở về bình thường.
                return new Dashboard(
                        REQUEST.get().requestId(),
                        profile.get(),
                        orders.get(),
                        recommendation.get());
            }
        });
    }

    public static void main(String[] args) throws Exception {
        long startedAt = System.nanoTime();

        // Hai request độc lập cũng chạy trên virtual threads.
        // Binding phải được tạo BÊN TRONG từng request task,
        // không giả định executor tự kế thừa ScopedValue.
        try (var frontend = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<Dashboard> a = frontend.submit(
                    () -> handle(new RequestContext("req-a", "tenant-a")));
            Future<Dashboard> b = frontend.submit(
                    () -> handle(new RequestContext("req-b", "tenant-b")));

            Dashboard left = a.get();
            Dashboard right = b.get();

            System.out.println("A: " + left);
            System.out.println("B: " + right);

            if (!left.profile().displayName().equals("Display-tenant-a")
                    || !right.profile().displayName()
                            .equals("Display-tenant-b")
                    || !left.recommendation().title()
                            .equals("Offer-for-tenant-a")
                    || !right.recommendation().title()
                            .equals("Offer-for-tenant-b")) {
                throw new AssertionError("Request context leaked");
            }
        }

        // Binding được tháo ngay sau khi call() kết thúc.
        if (REQUEST.isBound()) {
            throw new AssertionError("ScopedValue leaked beyond request");
        }
        long elapsedMs =
                (System.nanoTime() - startedAt) / 1_000_000;
        System.out.println("All requests passed, elapsedMs=" + elapsedMs);
    }
}
```

### 5.1. Biên dịch/chạy trên **JDK 25 LTS**

**Bash (Linux/macOS):**

```bash
java -version
javac --enable-preview --release 25 IntegratedIoDemo.java
java --enable-preview IntegratedIoDemo
```

**PowerShell (Windows):**

```powershell
java -version
javac --enable-preview --release 25 IntegratedIoDemo.java
java --enable-preview IntegratedIoDemo
```

`ScopedValue` không cần preview trên JDK 25, nhưng **`StructuredTaskScope` vẫn cần `--enable-preview`** khi compile và run. `--release 25` chỉ dùng khi lệnh `javac` thực sự thuộc **JDK 25**. Nếu đang ở JDK 27 thì dùng lệnh riêng bên dưới.

### 5.2. Biên dịch/chạy trên **JDK 27**

```bash
java -version
javac --enable-preview --release 27 IntegratedIoDemo.java
java --enable-preview IntegratedIoDemo
```

Tập con API `open()` → `fork()` → `join()` → `Subtask.get()` và `ScopedValue.where(...).call(...)` trong ví dụ phù hợp hai đời JDK. Tuy nhiên, **exception type khi `join()` thất bại đã đổi**: JDK 25 dùng `StructuredTaskScope.FailedException`; JDK 27 dùng **`ExecutionException`**. Do `handle`/`main` khai báo `throws Exception` và chỉ **bắt kết quả thành công** trong demo, cùng source không cần `catch` phụ thuộc phiên bản. Ở service production phải map lỗi cụ thể theo chính phiên bản đang chạy.

**Không** chạy một file `.class` biên dịch với preview JDK 25 trực tiếp trên JDK 27. Dùng cùng **source** nhưng **biên dịch lại với preview của JDK đích**; preview class files gắn với release tương ứng.

### 5.3. Kết quả kỳ vọng

Các dòng audit sẽ có thứ tự **không cố định** (vì sáu subtasks của hai request được lập lịch đồng thời), nhưng ví dụ:

```text
request=req-b tenant=tenant-b task=profile virtual=true
request=req-a tenant=tenant-a task=orders virtual=true
request=req-a tenant=tenant-a task=profile virtual=true
request=req-b tenant=tenant-b task=recommendation virtual=true
request=req-b tenant=tenant-b task=orders virtual=true
request=req-a tenant=tenant-a task=recommendation virtual=true
A: Dashboard[requestId=req-a, profile=Profile[displayName=Display-tenant-a], orders=Orders[count=12], recommendation=Recommendation[title=Offer-for-tenant-a]]
B: Dashboard[requestId=req-b, profile=Profile[displayName=Display-tenant-b], orders=Orders[count=7], recommendation=Recommendation[title=Offer-for-tenant-b]]
All requests passed, elapsedMs=...
```

**Không chốt mốc “280 ms chắc chắn”**: tổng thời gian gồm JVM/JIT/GC, scheduler, khởi tạo executor, thread creation, log và môi trường máy. Ba subtasks **trong một request** có thời gian chờ lớn nhất khoảng 280 ms, thay vì cộng tuần tự 180+280+220 ms, nhưng thông số thực tế **không phải cam kết SLA**. Nếu chạy qua network thật, connection pool, DNS, timeout và năng lực backend sẽ ảnh hưởng kết quả.

## 6. Phân tích từng bước: fork, join, get và close

### Bước 1 — Bound context trước khi mở scope

```java
ScopedValue.where(REQUEST, context).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        // fork / join / get
    }
    return result;
});
```

Đây là **sơ đồ mã**, biến `result` chưa được khai báo nên không thể biên dịch độc lập. Bản chạy được ở mục 5. **Vị trí scope rất quan trọng:** `StructuredTaskScope.open()` **capture bindings** của owner thread tại thời điểm mở; các virtual threads do scope tạo sẽ kế thừa những binding đó. Nếu mở scope **ngoài** `ScopedValue.where` rồi mới bind ở nơi khác khi fork, cấu trúc inheritance có thể vi phạm ràng buộc của API.

### Bước 2 — Fork càng sớm càng tốt

```java
var profile = scope.fork(IntegratedIoDemo::fetchProfile);
var orders = scope.fork(IntegratedIoDemo::fetchOrders);
var recommendations =
        scope.fork(IntegratedIoDemo::fetchRecommendation);
```

Mỗi `fork` lập lịch subtask và trả **handle `Subtask<T>`**. Mặc định `StructuredTaskScope.open()` dùng **virtual-thread factory**. Việc lưu handle không có nghĩa task đã xong. **Không** gọi `get()` trước `join()`: theo API preview JDK 25/27, `Subtask.get()` dành cho **subtask đã thành công**, không phải cách chờ tùy tiện như `Future.get()`.

### Bước 3 — Join một lần, theo policy đã chọn

```java
scope.join();
```

Default policy yêu cầu các task **đều thành công**. Nếu có task fail, policy **cancel scope** và thường **interrupt** task chị em còn hoạt động; `join` ném exception thay vì trả về bình thường. Owner chỉ xử lý kết quả sau khi `join` hoàn tất thành công.

**`join()` không đồng nghĩa mọi thread đã biến mất ngay lập tức ở thời điểm timeout/failure.** Bảo đảm mạnh về vòng đời đến từ **`close()`** của scope: nó chờ các subtasks kết thúc. Nếu task phớt lờ interrupt hoặc kẹt trong lời gọi không thể hủy, `close` cũng có thể bị giữ lại rất lâu.

### Bước 4 — Lấy kết quả sau join

```java
return new Dashboard(
        REQUEST.get().requestId(),
        profile.get(),
        orders.get(),
        recommendation.get());
```

`Subtask.get()` ở đây hợp lệ vì default `join` **đã trả thành công**. Không cần dùng shared `ConcurrentHashMap` để từng subtask ghi kết quả và owner phải đoán race.

### Bước 5 — Close có cấu trúc

`try (var scope = StructuredTaskScope.open())` đảm bảo `close()` được gọi khi thoát block, kể cả khi lỗi. Scope **ràng buộc vòng đời**: không có chuyện owner return response và để những subtasks của scope tiếp tục chạy tự do sau đó.

**Đừng dùng `Thread.stop()` để giết task**; API đó không phải giải pháp hiện hành. Thiết kế I/O có timeout và phản ứng interrupt, đóng socket/stream/resource đúng cách để cấu trúc có thể thoát.

## 7. Bài thử bắt buộc: một backend lỗi, task còn lại bị hủy

**Success path không chứng minh cancellation đúng.** Bài tiếp theo đặt một task **chờ I/O lâu**, một task khác **chủ động thất bại**. `CountDownLatch` bảo đảm task chậm đã bắt đầu trước khi task lỗi, giúp kết quả ổn định hơn việc chỉ dựa vào tốc độ scheduler.

Tạo **`CancellationDemo.java`**:

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationDemo {
    private static final CountDownLatch SLOW_STARTED =
            new CountDownLatch(1);
    private static final AtomicBoolean SAW_INTERRUPT =
            new AtomicBoolean();

    private static String slowBackend() throws InterruptedException {
        SLOW_STARTED.countDown();
        try {
            Thread.sleep(5_000); // Giả lập thao tác I/O đang chờ.
            return "slow-result";
        } catch (InterruptedException interrupted) {
            SAW_INTERRUPT.set(true);
            // Không nuốt interruption và giả vờ thành công.
            throw interrupted;
        }
    }

    private static String failingBackend() throws Exception {
        SLOW_STARTED.await(); // Đảm bảo slowBackend đã khởi động.
        throw new IOException("Orders backend unavailable");
    }

    public static void main(String[] args) throws Exception {
        long start = System.nanoTime();
        boolean observedFailure = false;

        try (var scope = StructuredTaskScope.open()) {
            scope.fork(CancellationDemo::slowBackend);
            scope.fork(CancellationDemo::failingBackend);

            // JDK 25: FailedException; JDK 27: ExecutionException.
            scope.join();
        } catch (Exception failed) {
            Throwable cause = failed.getCause();
            if (!(cause instanceof IOException)) {
                throw failed; // Không che lỗi không mong đợi.
            }
            observedFailure = true;
            System.out.println("Failure cause: "
                    + cause.getClass().getSimpleName());
        }

        // try-with-resources close() đã đợi slowBackend kết thúc.
        if (!observedFailure || !SAW_INTERRUPT.get()) {
            throw new AssertionError(
                    "Fail-fast cancellation was not observed");
        }

        long elapsedMs =
                (System.nanoTime() - start) / 1_000_000;
        System.out.println("Sibling interrupted: true");
        System.out.println("Scope closed, elapsedMs=" + elapsedMs);
    }
}
```

Chạy theo **phiên bản JDK thực tế**:

```bash
# JDK 25:
javac --enable-preview --release 25 CancellationDemo.java
java --enable-preview CancellationDemo

# Hoặc trên máy JDK 27: biên dịch lại từ source với release 27.
# javac --enable-preview --release 27 CancellationDemo.java
# java --enable-preview CancellationDemo
```

Đầu ra:

```text
Failure cause: IOException
Sibling interrupted: true
Scope closed, elapsedMs=...
```

### Những gì test này thực sự chứng minh

1. Khi một subtask ném `IOException`, default policy yêu cầu tất cả thành công nên **hủy scope**, phát **interruption** tới subtask còn đang chờ.
2. `Thread.sleep` phản ứng interruption bằng `InterruptedException`. Subtask ghi `SAW_INTERRUPT` rồi kết thúc.
3. `close()` kết thúc sau khi các subtasks đã kết thúc; parent **không để task chậm chạy nền**.
4. Catch `Exception` trong demo là một cách **quan sát tương thích giữa JDK 25 và JDK 27**, **không** phải lời khuyên bắt mọi exception trong production. Ở code thật, cần phân loại `FailedException` của JDK 25 hoặc `ExecutionException` của JDK 27 cùng root cause và mapping lỗi nghiệp vụ.

**Không khẳng định “luôn hoàn tất trong vài mili-giây”.** Việc cancel chỉ phát tín hiệu và chờ phản ứng. Trên máy quá tải hoặc nếu backend không tôn trọng interruption, thời gian thực tế vẫn có thể cao.

### Những gì test chưa chứng minh

`CountDownLatch`/`Thread.sleep` không mô phỏng mọi đặc tính HTTP client, JDBC driver hoặc socket. Một số I/O stack có cơ chế hủy riêng, có thể hoàn tất hoặc không hoàn tất ngay khi thread bị interrupt; task ngoài JVM có thể **đã nhận request** và thực hiện side effect trước khi bạn hủy thread. **Interruption không rollback transaction ở hệ thống khác**. Với thao tác ghi, cần timeout, idempotency key, transaction boundaries và quy tắc retry rõ ràng.

## 8. `ScopedValue`: vòng đời, inheritance và cách ly tenant

### 8.1. Binding là tham số ngầm, không phải biến toàn cục được ghi tùy ý

```java
private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();
```

Chính đối tượng `REQUEST` là một **key** có thể dùng để tra cứu giá trị đang bound. `ScopedValue.where(REQUEST, context).call(...)` tạo binding cho một **dynamic scope**; khi callback trả về hoặc ném exception, binding cũ **được khôi phục**.

```text
Ngoài scope:
    REQUEST.isBound() == false

ScopedValue.where(REQUEST, ctxA).call(...):
    REQUEST.get() == ctxA
    nested method cũng nhận ctxA
    StructuredTaskScope.open() capture ctxA
    forked subtasks kế thừa ctxA

Ra khỏi scope:
    REQUEST.isBound() == false  (hoặc binding trước đó được phục hồi)
```

**Không** viết:

```java
// SAI: ScopedValue không có set/remove mutable API kiểu ThreadLocal.
// REQUEST.set(context);
// REQUEST.remove();
```

### 8.2. Rebinding là lexical/dynamic scope có kiểm soát

Nếu cần **tạm thời** thay binding trong một phần xử lý, Java 25+ cho phép:

```java
ScopedValue.where(REQUEST, original).run(() -> {
    System.out.println(REQUEST.get().requestId());
    ScopedValue.where(REQUEST, delegated).run(() -> {
        System.out.println(REQUEST.get().requestId());
    });
    System.out.println(REQUEST.get().requestId()); // original
});
```

Đây là **trích đoạn**; `original` và `delegated` là hai đối tượng `RequestContext` được tạo hợp lệ. Sau inner scope, giá trị quay về **original**. Đừng dùng rebinding để giả làm danh tính có quyền cao hơn; nếu logic cần **impersonation/delegation**, phải có authorization/audit theo giao thức bảo mật thực tế.

### 8.3. Mở scope ở đúng chỗ để inheritance hoạt động

**Đúng:**

```java
ScopedValue.where(REQUEST, ctx).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        var subtask = scope.fork(() -> REQUEST.get().requestId());
        scope.join();
        return subtask.get();
    }
});
```

**Sai về kiến trúc:**

```java
// Đừng mở StructuredTaskScope ngoài dynamic binding rồi thay
// binding trước khi fork: ràng buộc ownership/inheritance có thể bị
// vi phạm, hoặc child không nhận context như mong muốn.
// try (var scope = StructuredTaskScope.open()) {
//     ScopedValue.where(REQUEST, ctx).run(() ->
//         scope.fork(() -> REQUEST.get()));
//     scope.join();
// }
```

Theo Javadoc, scope **ghi nhận binding khi mở** và kiểm tra sự tương thích khi fork; với cấu trúc sai, có thể phát sinh **`StructureViolationException`**, không phải cách chuyển context hợp lệ.

### 8.4. Virtual-thread executor không tự kế thừa binding theo cách tùy ý

**Sai kỳ vọng:**

```java
ScopedValue.where(REQUEST, ctx).run(() -> {
    Thread.startVirtualThread(() -> {
        // Không được giả định REQUEST.get() luôn có binding của ctx
        // khi tạo thread độc lập thay cho structured child task.
    });
});
```

**Đúng khi cần executor độc lập:** tạo binding **bên trong chính task** và truyền context tường minh đến boundary:

```java
var future = executor.submit(
        () -> ScopedValue.where(REQUEST, ctx)
                .call(() -> executeBusinessOperation()));
```

Các biến `executor`, `ctx` và `executeBusinessOperation` là **định danh minh họa**, không phải code file hoàn chỉnh. Cách tốt nhất khi muốn context inheritance tự động trong một thao tác có subtasks chính là **mở `StructuredTaskScope` bên trong binding**, như mục 5.

### 8.5. Request context không đồng nghĩa security context đáng tin

Binding có thể chứa `tenantId` và `requestId`, nhưng JVM không xác minh chúng. Dữ liệu này phải được **sản xuất bởi tầng ingress/authentication đã đáng tin**, kiểm tra user ↔ tenant membership và scope/permission trước khi truy vấn dữ liệu. Không truyền raw authentication token/private key vào logs; nên dùng **trace/request IDs được tạo hoặc xác nhận hợp lệ** thay cho dữ liệu do client tự kiểm soát.

**Không đặt `ArrayList` hoặc mutable `HashMap` vào ScopedValue rồi cho nhiều subtasks cùng sửa**. Bản thân binding được quản lý theo scope, nhưng **object được bound không tự trở thành thread-safe**. Ưu tiên immutable `record`, `Map.copyOf` và state riêng của mỗi task.

## 9. Khi một nguồn optional thất bại: fallback có chủ đích

Ba nguồn của bài demo đều bắt buộc, nhưng trong sản phẩm thực, recommendations có thể là **optional**. Khi đó business rule có thể là:

- Profile/Orders: **bắt buộc**; lỗi → request fail.
- Recommendations: nếu backend trả **lỗi dịch vụ tạm thời**, dùng **giá trị fallback rõ ràng**; nếu task bị interrupt do request timeout/cancel, **không** nuốt interrupt rồi tiếp tục giả vờ thành công.

Trích đoạn thay cho task recommendations:

```java
private static Recommendation optionalRecommendation()
        throws InterruptedException {
    try {
        return fetchRecommendationFromBackend();
    } catch (IOException unavailable) {
        // Chỉ fallback cho lỗi backend đã được policy cho phép.
        // Phải log/metric có request ID, không log secret.
        return new Recommendation("No recommendation");
    }
}
```

Đây là **trích đoạn**; `fetchRecommendationFromBackend` phải có triển khai thật, và `Recommendation` là record ở chương trình mục 5. Khi dùng:

```java
var recommendation =
        scope.fork(MyService::optionalRecommendation);
```

thì business policy “optional” được diễn đạt **trong subtask của dịch vụ optional**. Nếu optional backend fail bằng loại lỗi không được xử lý (ví dụ lỗi dữ liệu/cấu hình bảo mật), task vẫn fail; default scope vẫn hủy cả request. Đây là **fail-safe**, khác với:

```java
// KHÔNG khuyến nghị: bắt mọi Throwable rồi trả fallback,
// sẽ nuốt cả InterruptedException, Error hoặc bugs.
// try { ... } catch (Throwable ignored) { return defaultValue; }
```

Nếu một tác vụ không quan trọng sau này có thể chạy nền, nó **không còn thuộc cùng all-required response**. Khi ấy hãy tách thành **công việc độc lập có quản lý** (queue/outbox, worker, retry policy, idempotency và observability), **không** lén spawn thread vô chủ bên trong request scope.

## 10. Deadline và backpressure: hai lớp bảo vệ khác nhau

### 10.1. Deadline của cả request

Một request tổng hợp **không nên chờ vô hạn** chỉ vì một backend chậm hoặc mất kết nối. Structured scope có thể được cấu hình **timeout**, nhưng API preview và exception đã thay đổi giữa các JDK.

**JDK 25 — preview thứ năm (trích đoạn):**

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<Object>awaitAllSuccessfulOrThrow(),
        cf -> cf.withTimeout(Duration.ofSeconds(2)))) {
    var profile = scope.fork(() -> loadProfile());
    var orders = scope.fork(() -> loadOrders());
    scope.join();
    return combine(profile.get(), orders.get());
} catch (StructuredTaskScope.TimeoutException timeout) {
    throw new RequestDeadlineExceededException(timeout);
}
```

Đây là **mẫu phương pháp**, cần các hàm/class ứng dụng `loadProfile`, `loadOrders`, `combine` và `RequestDeadlineExceededException`, **không phải tệp tự biên dịch độc lập**. Trên **JDK 25**, scope timeout tạo **`StructuredTaskScope.TimeoutException`**. Đừng copy nguyên `catch` này sang JDK 27.

**JDK 27 — preview thứ bảy (trích đoạn):**

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        cf -> cf.withTimeout(Duration.ofSeconds(2)))) {
    var profile = scope.fork(() -> loadProfile());
    var orders = scope.fork(() -> loadOrders());
    scope.join();
    return combine(profile.get(), orders.get());
} catch (ExecutionException failed) {
    if (failed.getCause()
            instanceof StructuredTaskScope.CancelledByTimeoutException) {
        throw new RequestDeadlineExceededException(failed);
    }
    throw failed; // Không đổi failure của backend thành timeout.
}
```

Trên **JDK 27**, `StructuredTaskScope.open(cf -> ...)` là factory cho cấu hình mặc định; timeout dẫn đến **`ExecutionException`** có **`CancelledByTimeoutException` là cause**, theo Javadoc JDK 27. Cả hai đoạn cần được biên dịch trên **chính JDK** tương ứng với `--enable-preview`. Không thiết kế library public API buộc người dùng phụ thuộc lớp exception preview nếu chưa chấp nhận chi phí nâng cấp.

**Deadline của scope không thay thế timeout ở downstream.** Nên có `HttpClient.connectTimeout`, `HttpRequest.timeout`, JDBC query timeout, RPC deadline và các ràng buộc connection pool. Nếu backend client phớt lờ interrupt, `close()` **vẫn chờ các subtasks**, do đó timeout scope **không phải hard deadline tuyệt đối**.

### 10.2. Thời gian nào nên bắt đầu tính?

Trong các phiên bản mới, scope timeout **bắt đầu khi scope được mở**, không phải khi một subtask đầu tiên gọi `Thread.sleep`. Điều này hạn chế cả:

- Thời gian fork/chuẩn bị trước `join`.
- Thời gian chờ kết quả còn lại.

Nếu request đã có deadline ở API gateway, cần tính **remaining budget** khi fan-out: `remaining = deadline - now`. Đừng mở một timeout 5 giây mới ở **mỗi tầng** rồi để tổng thời gian request vượt SLA gốc. Kết hợp **time budgets** với điều kiện hủy đã được kiểm thử.

### 10.3. Giới hạn số request vào nguồn dữ liệu khan hiếm

Virtual threads rẻ hơn platform threads cho tác vụ chờ, nhưng **database connections**, **HTTP in-flight requests**, **API quotas**, **socket/FDs** và **memory** không vô hạn. Một service có 50.000 virtual threads đồng thời có thể đánh sập downstream nếu không có **backpressure**.

Ví dụ giới hạn tối đa **20 I/O calls tới một backend**:

```java
import java.io.IOException;
import java.util.concurrent.Semaphore;

final class BackendGate {
    private static final Semaphore PERMITS =
            new Semaphore(20, true);

    static String load() throws IOException, InterruptedException {
        // acquire() phản ứng interruption khi task bị cancel.
        PERMITS.acquire();
        try {
            return performBlockingBackendCall();
        } finally {
            PERMITS.release(); // Luôn trả permit sau khi acquire thành công.
        }
    }

    private static String performBlockingBackendCall()
            throws IOException, InterruptedException {
        Thread.sleep(120);
        return "ok";
    }
}
```

Đây là class Java hợp lệ và chỉ mô phỏng I/O; thay implementation bằng lời gọi HTTP/JDBC có timeout. **Không** release permit khi `acquire` bị interruption **trước khi nhận permit**. Với hệ thống thực, còn cần:

- **Bounded ingress/queue**: không để hàng triệu request chờ semaphore trong memory.
- **Rate limiting** cho giới hạn request/giây, khác concurrency limit đang xử lý.
- **Connection pool** đúng kích thước, client HTTP/JDBC có chính sách timeout.
- **Circuit breaker**/bulkhead theo backend, fail fast khi nguồn đã quá tải.
- **Metrics**: queue wait, active permits, in-flight I/O, timeout, retry, error p95/p99.

**Đừng biến `Semaphore(20)` thành 20 virtual threads dùng đi dùng lại**. Nó giới hạn **critical resource**, còn task và structured scope vẫn được tạo phù hợp từng request.

### 10.4. Retry phải phù hợp với cancellation và side effects

Không retry vô hạn khi `join()` báo fail. Nếu service đọc dữ liệu idempotent, có thể retry giới hạn sau backoff/jitter theo budget. Nếu thao tác **thanh toán, gửi email hoặc tạo đơn hàng**, thread bị interrupt **không chứng minh transaction từ xa đã bị hủy**; retry thiếu **idempotency key** có thể tạo side effects trùng. Mỗi retry phải **nằm trong deadline request**, theo policy rõ ràng và có khả năng dừng khi request bị cancel.

## 11. Chuyển từ `Thread.sleep` sang HTTP I/O thực

Trong thực tế, method fetch thường sử dụng Java HTTP Client chính thức từ JDK 11:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

// Giả sử CLIENT được tạo một lần và tái sử dụng trong service:
private static final HttpClient CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

static String fetchOrders(URI ordersEndpoint)
        throws IOException, InterruptedException {
    String requestId = REQUEST.get().requestId();
    var request = HttpRequest.newBuilder(ordersEndpoint)
            .timeout(Duration.ofSeconds(2))
            .header("X-Request-ID", requestId)
            .GET()
            .build();
    var response = CLIENT.send(
            request, HttpResponse.BodyHandlers.ofString());
    if (response.statusCode() != 200) {
        throw new IOException("Orders service status "
                + response.statusCode());
    }
    return response.body();
}
```

Đây là **đoạn trích**, giả định `REQUEST` là scoped key và `RequestContext` như trong `IntegratedIoDemo`, cùng endpoint đã được cấu hình tin cậy. Trong code production, nên **reuse `HttpClient`**, chọn connection/read/request deadlines, giới hạn response body size, kiểm tra content type/schema và đảm bảo **TLS/certificate validation**. Không đưa URI lấy nguyên từ người dùng vào HTTP client để tránh SSRF; không gửi token/tenant identity qua header tùy tiện nếu chưa có xác thực downstream.

`HttpClient.send` là thao tác I/O đồng bộ có thể được gọi từ **virtual thread**. Khi chờ network, virtual thread thường có thể **unmount khỏi carrier**, để carrier chạy việc khác. Nhưng server từ xa không tự biết request đã bị hủy trong JVM; khi cancellation xảy ra, bảo đảm side effects và trạng thái phụ thuộc vào giao thức/client/backend. Không đổi một lời gọi `send` thành `sendAsync` chỉ để “mới hơn”: synchronous style trên virtual threads là một lựa chọn phù hợp cho mã fan-out có cấu trúc.

### 11.1. HTTP client và request context phục vụ việc khác nhau

`REQUEST.get()` đưa **request ID** vào log/outbound header **trong cùng JVM và cấu trúc subtasks**. Nó **không tự truyền ScopedValue qua mạng** và không tự tạo tracing context ở server đích. Downstream phải **nhận/validate** thông tin truyền qua giao thức (ví dụ W3C Trace Context headers) và thiết lập context riêng tại ingress.

`HttpClient` là tài nguyên connection/network, còn `StructuredTaskScope` quản lý *các lời gọi của một request*. Tái sử dụng `HttpClient` giữa các request thường hợp lý; không cần tạo một client mới cho mỗi subtask rồi đóng trước khi kết nối được reuse.

## 12. Mở rộng bài tập: HTTP loopback thực, không cần dịch vụ ngoài

`Thread.sleep` trong ví dụ đầu chỉ **giả lập thời gian chờ**. Để thực sự có network I/O mà không phải gọi website ngoài, bạn có thể khởi động một **HTTP server cục bộ trên `127.0.0.1`** bằng module chuẩn JDK `jdk.httpserver`, rồi để các virtual threads trong structured scope gọi nó qua `java.net.http.HttpClient`.

Tạo **`LoopbackHttpFanOut.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.StructuredTaskScope;

public final class LoopbackHttpFanOut {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    // HTTP backend giả lập, trong cùng JVM, chỉ bind vào loopback.
    private static void serve(HttpExchange exchange) throws IOException {
        try {
            String trace = exchange.getRequestHeaders()
                    .getFirst("X-Request-ID");
            if (!"req-loopback".equals(trace)) {
                exchange.sendResponseHeaders(400, -1);
                return;
            }

            String body = switch (exchange.getRequestURI().getPath()) {
                case "/profile" -> "profile-ok";
                case "/orders" -> "orders-12";
                case "/recommendation" -> "recommendation-java";
                default -> null;
            };
            if (body == null) {
                exchange.sendResponseHeaders(404, -1);
                return;
            }

            // Simulated service processing trước khi gửi response thật.
            try {
                Thread.sleep(120);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.sendResponseHeaders(503, -1);
                return;
            }

            byte[] data = body.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, data.length);
            try (var output = exchange.getResponseBody()) {
                output.write(data);
            }
        } finally {
            exchange.close();
        }
    }

    private static String fetch(
            HttpClient client, URI base, String path)
            throws IOException, InterruptedException {
        String traceId = TRACE.get();
        HttpRequest request = HttpRequest
                .newBuilder(base.resolve(path))
                .timeout(Duration.ofSeconds(2))
                .header("X-Request-ID", traceId)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (response.statusCode() != 200) {
            throw new IOException("Backend " + path
                    + " status " + response.statusCode());
        }
        return response.body();
    }

    public static void main(String[] args) throws Exception {
        // Chỉ phục vụ bài test cục bộ; port 0 chọn cổng rảnh.
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService backendWorkers =
                Executors.newVirtualThreadPerTaskExecutor();
        server.createContext("/", LoopbackHttpFanOut::serve);
        server.setExecutor(backendWorkers);
        server.start();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build()) {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");

            String result = ScopedValue
                    .where(TRACE, "req-loopback")
                    .call(() -> {
                        try (var scope = StructuredTaskScope.open()) {
                            var profile = scope.fork(
                                    () -> fetch(client, base, "profile"));
                            var orders = scope.fork(
                                    () -> fetch(client, base, "orders"));
                            var suggestion = scope.fork(
                                    () -> fetch(client, base,
                                            "recommendation"));

                            scope.join();
                            return profile.get() + " | "
                                    + orders.get() + " | "
                                    + suggestion.get();
                        }
                    });

            System.out.println(result);
            if (!result.equals(
                    "profile-ok | orders-12 | recommendation-java")) {
                throw new AssertionError("Unexpected HTTP response");
            }
            if (TRACE.isBound()) {
                throw new AssertionError("Scoped value leaked");
            }
        } finally {
            server.stop(0);
            backendWorkers.close();
        }
    }
}
```

**Biên dịch/chạy trên JDK 25:**

```bash
javac --enable-preview --release 25 --add-modules jdk.httpserver LoopbackHttpFanOut.java
java --enable-preview --add-modules jdk.httpserver LoopbackHttpFanOut
```

**Trên JDK 27:** biên dịch lại bằng `javac --enable-preview --release 27 --add-modules jdk.httpserver LoopbackHttpFanOut.java` rồi chạy với `java --enable-preview --add-modules jdk.httpserver LoopbackHttpFanOut`.

Đầu ra:

```text
profile-ok | orders-12 | recommendation-java
```

**Giải thích:**

- `HttpServer` gắn với **`127.0.0.1`** và **port 0** (OS tự cấp port trống), không cần mạng Internet hoặc API token. Nếu local firewall/OS policy không cho bind loopback, môi trường test có thể phải được cấu hình; đừng mở `0.0.0.0` cho một mock không có bảo mật.
- Server dùng `Executors.newVirtualThreadPerTaskExecutor()` cho các handler I/O. Các handler này **không tự kế thừa `TRACE`** từ client side của cùng JVM: context qua **HTTP header**, không phải ScopedValue inheritance xuyên qua giao thức.
- Phía client có **một `StructuredTaskScope`** chứa ba outbound HTTP calls đồng thời; `TRACE.get()` trong mỗi child hoạt động nhờ scope inheritance. Backend echo đơn giản không xác thực người dùng thật.
- `HttpRequest.timeout` được đặt cho từng request (2 giây); nó **khác** timeout của structured scope. Nếu một backend trả status khác 200, subtask ném `IOException` và default scope cancel các sibling calls.
- Server/HTTP client và executor đều được đóng trong `finally`/`try-with-resources`. Không để mock server chạy mãi sau bài thử.

### Bài tập mở rộng trên loopback

1. Cho `"/orders"` trả **503** và xác minh toàn bộ request được đánh dấu failed; không ghép response từ hai nguồn còn lại như success.
2. Thay một handler thành chờ **3 giây** để thấy `HttpRequest.timeout(Duration.ofSeconds(2))`; đối chiếu loại lỗi và tác động đến scope.
3. Gọi hai request đồng thời với **request ID khác nhau**, sửa mock để ghi nhận headers và xác nhận hai trace IDs không bị trộn.
4. Thêm `Semaphore` ở `fetch` để giới hạn in-flight requests tới mock backend; cố tăng nhiều request frontend và đo số active calls.
5. Ghi một correlation ID vào log, nhưng **không** ghi token hoặc body nhạy cảm vào trace.

**Lưu ý:** `jdk.httpserver` là một **JDK-specific module** rất phù hợp cho thí nghiệm loopback; nó không tự biến ứng dụng thành web server production. Trong sản phẩm thật cần HTTP framework/server, HTTPS, authentication, rate limit, request size limit, mTLS/network policy và monitoring theo yêu cầu hệ thống.

## 13. Quan sát runtime: logs, thread dump, JFR và metrics

Vì số virtual threads trong một JVM có thể rất lớn, **không** giả định “đếm threads = đếm platform threads” hoặc dùng `Thread.getAllStackTraces()` làm phương pháp chính để kiểm soát toàn bộ virtual threads. Oracle cung cấp **`jcmd` thread dumps** và **Java Flight Recorder (JFR)** cho việc quan sát.

### 13.1. Thread dump chứa virtual threads và structured scopes

Khi ứng dụng đang chạy, tìm Java PID bằng `jcmd -l` trên cùng máy/tài khoản có quyền phù hợp. Tạo dump:

```bash
jcmd -l
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

**`<PID>` là placeholder**, phải thay bằng PID thực, không copy nguyên dấu ngoặc nhọn vào terminal. Có thể xuất `-format=plain` cho văn bản nếu cần, nhưng `json` thuận tiện cho công cụ phân tích; lưu ở đường dẫn được phép ghi.

Theo [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html), một thread dump JSON có thể phản ánh **hệ phân cấp scope/threads** khi cấu hình scope và thread names phù hợp. Một dump là **ảnh chụp gần thời điểm đó**, không phải bản ghi chính xác toàn bộ lịch sử; vì thế với các tác vụ chỉ chờ 180–280 ms, có thể chúng đã kết thúc trước khi chạy lệnh. Khi kiểm tra, tạo một tác vụ chờ I/O lâu vừa đủ **trong môi trường thử nghiệm**.

**Không bật ghi full thread dumps liên tục ở production**: dump lớn có thể tiêu tốn I/O/bộ nhớ và chứa stack paths, tên request/thread hoặc metadata nhạy cảm. Áp dụng quyền truy cập/retention thích hợp.

### 13.2. JFR events liên quan virtual threads

JFR có thể giúp tìm các vấn đề như scheduler/resource và pinning. Oracle JDK 25/27 mô tả các events:

| JFR event | Ý nghĩa | Mặc định / chú ý |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread bắt đầu. | **Disabled by default** vì tần suất có thể rất cao. |
| `jdk.VirtualThreadEnd` | Virtual thread kết thúc. | **Disabled by default**, chỉ bật khi cần điều tra. |
| `jdk.VirtualThreadPinned` | Virtual thread bị pin carrier vượt threshold. | Mặc định **enabled** với threshold khoảng **20 ms** trong cấu hình được Oracle mô tả. |
| `jdk.VirtualThreadSubmitFailed` | Lỗi submit/unpark virtual thread, có thể do áp lực tài nguyên. | Mặc định **enabled** trong JFR profile tương ứng. |

Thu một recording theo quy trình quan sát đã được phép, ví dụ một lần chạy của ứng dụng:

```bash
java --enable-preview -XX:StartFlightRecording=filename=io-demo.jfr,dumponexit=true,settings=profile IntegratedIoDemo

jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed io-demo.jfr
```

**Đây là cú pháp cho JDK 25/27 sau khi đã biên dịch chương trình bằng đúng JDK**. Việc không thấy event `VirtualThreadStart/End` không phải lỗi: hai event đó thường **tắt mặc định**, cần custom JFR configuration hoặc JDK Mission Control để bật. Nếu file JFR không có `VirtualThreadPinned`, không thể kết luận mọi JNI/FFM/native interaction là không có rủi ro; phải quan sát workload và threshold thực tế.

### 13.3. Tác động đặc thù Java 24: `synchronized` và pinning

Trên **JDK 21–23**, lời khuyên thường gặp là thay `synchronized` trong một số đường I/O để tránh virtual thread bị *pin* vào carrier. **JEP 491 của JDK 24** thay đổi implementation của monitor synchronization để virtual threads **có thể unmount khi chờ trong `synchronized` block/method**. Kết luận hiện hành:

- **Không** refactor `synchronized` sang `ReentrantLock` chỉ vì một bài viết cũ bảo “virtual threads luôn bị pin khi giữ monitor”. Lựa chọn lock phải dựa vào correctness, contention và workload.
- **Vẫn có** các nguồn pinning đặc biệt như một số đoạn **native/foreign code hoặc JVM runtime conditions**; quan sát bằng JFR và profiler phù hợp.
- Kể cả không bị pin, **giữ một lock trong lúc chờ remote I/O lâu** vẫn có thể tạo contention hoặc tắc nghẽn logic. JEP 491 **không** biến lock giữ lâu thành thiết kế tốt.

### 13.4. Metrics cần có trong dịch vụ thật

| Nhóm | Metric/trace | Tại sao |
|---|---|---|
| **Request** | Total latency, p50/p95/p99, deadline exceeded, status theo business route. | Kiểm tra SLA thực, không dựa vào con số `Thread.sleep`. |
| **Fan-out** | Số subtasks forked, success/failure/cancel, durations theo backend. | Phát hiện một backend làm hỏng toàn request và việc cancel có hiệu lực. |
| **Downstream I/O** | Connect timeout, request timeout, in-flight/queue waits, HTTP status, database pool utilization. | Nhiều virtual threads không làm backend vô hạn. |
| **Backpressure** | Semaphore available permits, wait time, rejected requests, queue length. | Kiểm soát load trước khi memory/FD cạn. |
| **Runtime** | Carrier utilization, native pinning, JFR submit failures, CPU, heap/RSS, GC. | Phân biệt thiếu tài nguyên JVM với backend quá tải. |
| **Context** | Correlation ID, request ID, tenant identifier đã xác thực; trace spans. | Theo dõi fan-out mà không log secrets/PII quá mức. |

**Chống cardinality explosion:** request ID thường là giá trị duy nhất **không nên đặt làm label của metrics số lượng lớn**. Dùng nó trong trace/log có retention phù hợp, còn metrics sử dụng các nhãn bounded như backend name, status class, error category. Tenant ID cũng có thể có cardinality cao/nhạy cảm tùy hệ thống.

## 14. Những sai lầm hay gặp khi ghép ba API

| Cách làm sai | Vì sao sai? | Cách làm còn phù hợp |
|---|---|---|
| Dùng `newFixedThreadPool(10)` rồi gọi đó là virtual-thread pool. | Đó là **platform-thread pool** theo default; không có virtual threads. | Dùng virtual-thread-per-task khi thích hợp, giới hạn downstream bằng `Semaphore`/connection pool. |
| Tạo virtual thread nhưng quên `join`/`close`. | Công việc có thể sống lâu hơn request, lỗi không được gộp, memory/connection leak. | `StructuredTaskScope` với `try-with-resources`, `fork` rồi `join`. |
| Gọi `Subtask.get()` trước `join()`. | Không phải `Future.get()`; trạng thái task chưa hoàn tất/đã lỗi. | `join` thành công → `Subtask.get()`. |
| Gọi `fork` sau `join` hoặc từ thread không sở hữu scope. | Vi phạm cấu trúc ownership của `StructuredTaskScope`. | Owner thread điều phối fork/join, chỉ tạo nested scope khi cần. |
| Bật preview ở compile nhưng quên lúc run. | JVM không cho phép dùng preview class/API. | `javac --enable-preview --release N`, `java --enable-preview` với JDK N. |
| Mang preview class JDK 25 sang JDK 27 chạy trực tiếp. | Preview bytecode/API gắn phiên bản, không tương thích tùy ý. | Biên dịch lại cho **JDK 27** và sửa API chỗ đã thay đổi. |
| Copy `StructuredTaskScope.ShutdownOnFailure` từ JDK 24 sang JDK 27. | Preview API đã được thiết kế lại từ JDK 25, nay dùng `open()`/`Joiner`. | Chọn API theo JDK hiện tại, không lấy tutorial cũ làm chuẩn. |
| Catch `StructuredTaskScope.FailedException` ở JDK 27. | JDK 27 default `join` dùng **checked `ExecutionException`**. | Map lỗi đúng phiên bản; giữ cause chain. |
| Mở scope **trước** khi bind ScopedValue rồi mới fork trong binding. | Binding được snapshot ở lúc `open`, có thể vi phạm cấu trúc. | Bind `ScopedValue.where(...)` **bao ngoài** scope. |
| Nghĩ virtual thread bất kỳ tự nhận ScopedValue. | Không có inheritance tổng quát cho thread tạo độc lập. | Scope fork inheritance, hoặc bind tường minh trong executor task. |
| Bind mutable `HashMap` rồi để ba tasks cùng cập nhật. | ScopedValue chỉ giới hạn lifetime binding, không bảo vệ object. | Immutable request records, trả riêng từng result và tổng hợp ở owner. |
| Nuốt `InterruptedException` và retry liên tục. | Cancellation trở nên vô hiệu, `close` có thể chờ mãi. | Thoát nhanh và propagate interrupt; cleanup trong `finally`. |
| Thấy request bị cancel rồi retry side-effecting POST. | Remote server có thể đã commit trước khi interrupt. | Idempotency key, state machine/reconciliation và retry policy có kiểm chứng. |
| Tạo cả triệu virtual threads mà không có backpressure. | DB pools, memory, FD, CPU và external APIs vẫn hữu hạn. | Bound queue/ingress, semaphore/rate limit/circuit breaker, timeout. |
| Coi request ID/tenant từ ScopedValue là authenticated. | Context propagation không xác thực user hoặc resource access. | Tạo context từ ingress đã xác minh, enforce tenant/resource permissions. |
| Benchmark một lần với `Thread.sleep` rồi công bố “virtual threads nhanh N lần”. | Sleep chủ yếu mô phỏng chờ, không mô hình đầy đủ network/CPU/GC/connection pool. | Benchmark load thực, nhiều mẫu, p95/p99, resource utilization. |

### Hai điều cần kiểm tra khi thấy hiệu năng không cải thiện

**Trường hợp CPU-bound:** Ba task đều tính toán CPU nặng thì việc dùng virtual threads **không tạo thêm CPU cores**. Structured Concurrency vẫn có ích cho vòng đời/lỗi, nhưng thông lượng phụ thuộc CPU và thuật toán.

**Trường hợp backend giới hạn:** 10.000 virtual threads cùng chờ một DB pool 20 connections **không làm database xử lý 10.000 truy vấn song song**. Bài toán là phân bổ quota, queueing, indexes, batching, caching và backend capacity; không phải tăng số virtual threads.

## 15. Ma trận kiểm thử, checklist và bài tập mở rộng

### 15.1. Ma trận nghiệm thu theo yêu cầu

| Kịch bản | Cách kiểm tra | Điều kiện đạt |
|---|---|---|
| **Success fan-out** | Chạy `IntegratedIoDemo`. | Dashboard có đủ profile/orders/recommendation, kết quả đúng theo tenant. |
| **Virtual threads thật** | Đọc output `virtual=true` trong ba tasks mỗi request. | Subtasks mặc định của `StructuredTaskScope.open()` là virtual threads. |
| **Không rò context** | Cho hai request A/B chạy đồng thời. | Không có `tenant-b` trong kết quả `req-a` và ngược lại. |
| **Binding được thu hồi** | `REQUEST.isBound()` sau `handle`/main. | `false` khi không có outer binding. |
| **Failure của nguồn bắt buộc** | Chạy `CancellationDemo`. | Root cause là `IOException`, sibling bị interrupt, scope đóng sau khi tasks kết thúc. |
| **Task không hợp tác interrupt** | Thử task cố tình bỏ qua interruption trên máy thử. | **Không giả định timeout hard-kill**; nhận diện scope close có thể chờ lâu, cần sửa I/O stack. |
| **Partial fallback hợp lệ** | Chỉ recommendation backend lỗi 503. | Dùng fallback được phê duyệt; profile/orders vẫn bắt buộc. |
| **HTTP I/O thực** | Chạy `LoopbackHttpFanOut`. | Ba HTTP calls trả body đúng, không cần Internet, client/server được đóng. |
| **HTTP status failure** | Cho một endpoint trả 503. | Scope fail; không công bố response thành công thiếu dữ liệu bắt buộc. |
| **Request timeout** | Server cố ý chậm hơn `HttpRequest.timeout`. | Có timeout/cancellation rõ, không treo vô hạn trong trường hợp test. |
| **Backpressure** | Giới hạn `Semaphore(20)`, tạo nhiều calls. | Có nhiều nhất 20 calls đang giữ permit, có đo queue wait/reject policy. |
| **Context không tin cậy** | Client giả mạo tenant/user trong request. | Authentication/authorization tầng ingress và data boundary từ chối đúng. |
| **Đúng phiên bản preview** | Biên dịch JDK 25 và 27 độc lập. | Hai bản build riêng đều chạy với `--enable-preview`; không dùng class preview khác release. |
| **Đánh giá hiệu năng** | Benchmark 1/10/100/1000 requests theo môi trường. | Có p95/p99, active requests, backend saturation, memory/GC và error budgets. |

### 15.2. Checklist trước khi chuyển từ demo sang service

- [ ] **Chọn JDK được hỗ trợ**: dùng JDK 25 LTS hoặc JDK hiện hành đã thử, xác định rõ `StructuredTaskScope` vẫn **preview** và đánh giá mức chấp nhận API thay đổi.
- [ ] Có **build config** và test pipeline truyền `--enable-preview` ở **cả compile và runtime**; class preview được build lại cho từng release.
- [ ] Mỗi request có **scope riêng** và mọi `fork`/`join`/`close` được điều phối đúng owner thread.
- [ ] Các subtasks trả **immutable kết quả riêng**, không đụng mutable context/shared map nếu chưa có synchronization.
- [ ] **ScopedValue binding được mở trước StructuredTaskScope**; không dùng static mutable tenant/session context.
- [ ] Context mang identity từ **authentication đã xác minh**; mọi repository/database query vẫn enforce quyền/tenant isolation.
- [ ] Mỗi downstream I/O có timeout phù hợp; scope có **request deadline** theo JDK API tương ứng.
- [ ] Tác vụ chờ phải **phản ứng interruption**; không nuốt lỗi và để `close` chờ vô hạn.
- [ ] Thao tác có side effects dùng **idempotency/transaction reconciliation**, không retry vô điều kiện sau cancel.
- [ ] Đặt **backpressure/bulkheads/connection limits**, không coi virtual threads là cơ chế throttling.
- [ ] Thu metrics latency và error per backend, logs/traces bằng request ID đã kiểm soát; không ghi secrets hoặc tạo label cardinality quá cao.
- [ ] Có test cả **success, failure, timeout, cancellation, context isolation, cross-tenant authorization**.
- [ ] Có rollback/feature flag đối với API Structured Concurrency preview nếu yêu cầu tương thích nhiều JDK.

### 15.3. Bài tập thay đổi kiến trúc

**Bài A — Thêm nguồn `inventory` bắt buộc.** Tạo record `Inventory(int available)`, thêm một `scope.fork` và trường tương ứng trong `Dashboard`. Đảm bảo `scope.join()` diễn ra sau khi **tất cả subtasks đã fork** và chỉ đọc `get` sau thành công.

**Bài B — Làm recommendations optional.** Thay nguồn `recommendation` thành có thể ném `IOException`. Đặt fallback ở đúng subtask, **không** nuốt `InterruptedException`. Viết test profile fail vẫn khiến toàn request fail.

**Bài C — Deadline 800 ms.** Thêm scope timeout theo đúng **JDK 25** hoặc **JDK 27** đang dùng. So sánh lỗi timeout với lỗi backend trả 503; mapping HTTP response nên phân biệt **gateway timeout** và **bad gateway/service unavailable** theo thiết kế API.

**Bài D — Backpressure.** Đặt giới hạn 15 kết nối đồng thời cho Orders service. Tạo 100 concurrent requests và đo **thời gian chờ permit**, số in-flight I/O, p95 và bao nhiêu request phải reject khi quá tải. Không chỉ đo tổng số virtual threads.

**Bài E — Trace propagation.** Chuyển demo sang HTTP loopback có `X-Request-ID` khác nhau cho 20 request song song. Xác minh request ID không lẫn giữa các structured subtasks; tại HTTP server, xác nhận header trước khi thiết lập context server-side.

**Bài F — Subtask phớt lờ interrupt.** Tạo một phiên test chỉ trong môi trường cô lập, trong đó task thực hiện chờ không hợp tác. Giải thích vì sao `join` có thể báo failure nhưng `close` vẫn chờ; đề xuất I/O timeout/driver upgrade hoặc process isolation thay vì `Thread.stop`.

**Bài G — Nâng JDK 25 → 27.** Biên dịch từng phiên bản từ source, đổi xử lý `StructuredTaskScope.FailedException` thành **`ExecutionException`**, cập nhật các overload `Joiner`/configuration cần thiết. Không mang class preview đã build từ JDK 25 chạy trên JDK 27.

### 15.4. Câu hỏi tự đánh giá

1. Virtual threads là tính năng **final** từ JDK nào? JDK 24 thay đổi điều gì với pinning khi dùng `synchronized`?
2. `ScopedValue` ở JDK 24 là preview thứ mấy? Từ JDK nào được chuẩn hóa?
3. Vì sao `StructuredTaskScope` ở JDK 27 vẫn phải bật `--enable-preview`? Có thể copy mã `ShutdownOnFailure` JDK 24 sang không?
4. Sau `scope.fork`, vì sao không được đọc `Subtask.get()` như `Future.get()` để tự chờ?
5. `scope.join()` trả về bình thường có nghĩa gì với default all-required policy?
6. Vì sao `scope.close()` có thể chờ lâu dù `join()` đã báo failure hoặc timeout?
7. Tại sao phải mở `StructuredTaskScope` **trong** `ScopedValue.where(...).call(...)`?
8. Một virtual thread tự tạo bằng `Thread.startVirtualThread` có mặc nhiên thừa kế `ScopedValue` của caller không?
9. Nếu `ScopedValue` chứa một mutable `HashMap`, có đảm bảo thread-safe khi ba subtasks cùng sửa không?
10. Tại sao context propagation **không** thay thế authentication, authorization và tenant isolation?
11. Nếu recommendation optional thất bại, bạn đặt fallback ở subtask hay bắt mọi lỗi từ scope?
12. `IOException` từ HTTP request có nhất thiết có nghĩa server chưa tạo side effect nào không?
13. `Semaphore(20)` làm gì mà virtual threads/`StructuredTaskScope` không tự làm?
14. JDK 25 và JDK 27 có cùng **exception type** khi default `StructuredTaskScope.join()` fail không?
15. Khi `jcmd` dump không thấy virtual thread, có chắc ứng dụng không dùng virtual threads không?
16. Sau JEP 491, có thể giữ monitor lock quanh network call vô thời hạn mà không cần đánh giá contention không?
17. Khi `HttpClient.send` bị interrupt, việc đó có đảm bảo remote backend đã rollback không?
18. Trong `LoopbackHttpFanOut`, HTTP handler có tự kế thừa `TRACE` của client trong cùng JVM không?
19. Nếu p99 chậm dù CPU JVM nhàn, bạn sẽ kiểm tra các chỉ số backend nào?
20. Các bước nào bảo đảm binary preview từ JDK 25 không bị phát hành nhầm cho JDK 27?

### 15.5. Đáp án định hướng

| Nhóm câu hỏi | Điểm chính |
|---|---|
| **1–3** | JDK 21 final virtual threads; JDK 24 JEP 491 cải thiện pinning; ScopedValue final JDK 25; Structured Concurrency còn preview JDK 27. |
| **4–6** | `fork` trả handle; `join` điều phối kết quả/lỗi; `get` chỉ sau hoàn tất thành công; `close` chờ subtasks kể cả khi hủy. |
| **7–10** | Bind trước open để capture/inherit; thread độc lập không bảo đảm có binding; object cần immutable; authorization riêng. |
| **11–13** | Optional fallback đúng chỗ, không nuốt interrupt; cancellation không rollback I/O; semaphore hạn chế tài nguyên backend. |
| **14–16** | JDK 25 `FailedException` vs JDK 27 `ExecutionException`; thread dump là snapshot; pinning giảm không xóa contention. |
| **17–20** | Network cancellation có thể đến muộn; HTTP header là giao thức chứ không phải ScopedValue inheritance; quan sát downstream/queue; biên dịch preview cho từng release. |

## 16. Tài liệu chính thức và tổng kết

### Java Virtual Threads

- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads **final từ JDK 21**, mô hình thread-per-request, không pool virtual threads để giới hạn tải.
- [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): JDK 24 giải quyết pinning do `synchronized`; vẫn cần đánh giá blocking native/foreign operations.
- [Oracle — Virtual Threads, JDK 25](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): thread factories, virtual-thread-per-task executor, JFR events và `jcmd`.
- [Oracle — Virtual Threads, JDK 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): kiến thức runtime/diagnostics còn áp dụng, thread dumps và scheduler/poller diagnostics.

### Structured Concurrency — phân biệt từng đời preview

- [OpenJDK — JEP 499: Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): trạng thái **JDK 24**, dùng `ShutdownOnFailure`/`ShutdownOnSuccess` trong API thời điểm đó.
- [OpenJDK — JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): **JDK 25**, chuyển sang factory `StructuredTaskScope.open` và `Joiner`.
- [OpenJDK — JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): tiếp tục tinh chỉnh trong **JDK 26**.
- [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): **JDK 27**, điều chỉnh policy/exception contracts; vẫn là preview.
- [Oracle — `StructuredTaskScope`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`/`fork`/`join`/`get`/`close`, `FailedException`, timeout và inheritance.
- [Oracle — `StructuredTaskScope.Joiner`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `awaitAllSuccessfulOrThrow`, `anySuccessfulResultOrThrow` và policy kết quả.
- [Oracle — Structured Concurrency Developer Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): bài tập mẫu, cấu trúc subtasks và JFR/thread dump.
- [Oracle — `StructuredTaskScope`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): **`ExecutionException` khi default join fail**, `CancelledByTimeoutException` và các overload cấu hình.
- [Oracle — `StructuredTaskScope.Joiner`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): kết quả/exception type parameters và các joiner factories JDK 27.
- [Oracle — Structured Concurrency Developer Guide, JDK 27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): inheritance, scope hierarchy và observability trong release hiện hành.

### Scoped Values — API ổn định từ JDK 25

- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): trạng thái **JDK 24** để hiểu bối cảnh module học.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506): API `ScopedValue` được **chuẩn hóa ở JDK 25**.
- [Oracle — `java.lang.ScopedValue`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `where`, `call`, `run`, `get`, `isBound`, rebinding và inheritance vào structured subtasks.
- [Oracle — `java.lang.ScopedValue`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): đối chiếu API đã final vẫn được hỗ trợ trên JDK hiện hành.

### HTTP I/O, quan sát và triển khai

- [Oracle — `java.net.http.HttpClient`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): synchronous `send`, connect timeout, client reuse và lifecycle.
- [Oracle — `java.net.http.HttpRequest`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.html): per-request timeout và headers.
- [Oracle — `com.sun.net.httpserver.HttpServer`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): lightweight loopback HTTP server cho bài tập.
- [Oracle — `Semaphore`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): điều tiết concurrency theo tài nguyên/backend.
- [Oracle — `jcmd` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `Thread.dump_to_file` và các lệnh giám sát threads/scheduler.
- [Oracle — JDK Flight Recorder, JDK 25](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api-programmers-guide.html): cấu hình JFR và event recording.
- [Oracle — Java 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): xác nhận Structured Concurrency **seventh preview** trong Java 27.

### Tóm tắt cần nhớ

**Virtual threads** thích hợp cho nhiều thao tác **blocking I/O**, nhưng không thay giới hạn tài nguyên backend. **`StructuredTaskScope`** tổ chức những tác vụ **cùng thuộc một request** theo `fork → join → get → close`, phối hợp failure/cancellation và bảo đảm owner không rời scope trước khi subtasks kết thúc. **`ScopedValue`** truyền request context bất biến theo **dynamic scope** và inherited vào structured children, nhưng không tự cung cấp authorization hay context propagation xuyên HTTP.

Ở **JDK 25 LTS/27**, virtual threads và `ScopedValue` là tính năng **chính thức**; **`StructuredTaskScope` vẫn preview** và có thay đổi **loại exception/Joiner API giữa các release**, nên phải biên dịch lại với `--enable-preview --release N` và xử lý lỗi theo **JDK N thực tế**. Khi đưa thiết kế vào production, hãy kết hợp **request/backend timeouts, interruption cooperation, connection limits, backpressure, resource cleanup, tracing, tenant authorization và kiểm thử failure/cancel**. Một demo fan-out thành công chưa đủ để chứng minh hệ thống chịu tải, an toàn hoặc có latency SLA ổn định.
