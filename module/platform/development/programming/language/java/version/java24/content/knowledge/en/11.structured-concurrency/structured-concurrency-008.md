# So sánh mô hình scope với ExecutorService và CompletableFuture

## 1. Mục tiêu và trạng thái tính năng đến tháng 11/2026

Trong chương **Structured Concurrency** của module `JAVA_VERSION_JAVA24`, bài này giúp bạn lựa chọn cách tổ chức các tác vụ chạy đồng thời khi xử lý một yêu cầu: **`StructuredTaskScope`**, **`ExecutorService` + `Future`** hoặc **`CompletableFuture`**.

Sau bài học, bạn có thể:

1. Giải thích ranh giới vòng đời **cha–con** của structured concurrency, ý nghĩa của `fork`, `join`, `close` và hủy tác vụ khi lỗi.
2. Viết cùng một tác vụ fan-out/fan-in bằng ba mô hình, hiểu sự khác nhau về kết quả, lỗi và dọn dẹp tài nguyên.
3. Phân biệt chính sách **tất cả phải thành công** với **lấy kết quả thành công đầu tiên**; tránh nhầm `CompletableFuture.anyOf` với `ShutdownOnSuccess`.
4. Chọn mô hình phù hợp cho tác vụ độc lập, chuỗi bất đồng bộ, dịch vụ dài hạn hoặc tác vụ gắn chặt với một request.
5. Biết **API Structured Concurrency trong JDK 24 là preview**, nhận diện thay đổi không tương thích từ Java 25 đến Java 27 và giữ ứng dụng an toàn khi nâng cấp.

> **Tình trạng hiện hành (29/11/2026):** Java 24 cung cấp **JEP 499 — Structured Concurrency (Fourth Preview)** với lớp `java.util.concurrent.StructuredTaskScope<T>` và các chính sách `ShutdownOnFailure` / `ShutdownOnSuccess`. Java 25 thay đổi API lớn trong **JEP 505 (Fifth Preview)**, Java 26 tiếp tục với **JEP 525 (Sixth Preview)** và Java 27 hiện có **JEP 533 (Seventh Preview)**. **Structured Concurrency vẫn chưa được chuẩn hóa trong JDK 27**. Các ví dụ dành riêng cho JDK 24 bên dưới cần `--enable-preview`; cú pháp Java 27 được trình bày riêng để không vô tình dùng một API preview đã bị thay thế. Virtual threads và `ExecutorService`/`CompletableFuture` là các cơ chế đã chuẩn hóa; **Structured Concurrency chưa phải một API ổn định giữa các JDK**.

Với dự án mới, ưu tiên JDK LTS còn được nhà cung cấp hỗ trợ (ví dụ JDK 25 LTS) và chỉ chọn API preview khi nhóm sẵn sàng biên dịch, kiểm thử, nâng cấp theo từng release. JDK 24 là nhánh non-LTS đã qua chu kỳ cập nhật thông thường. Những nguyên tắc quản lý vòng đời, lỗi và hủy tác vụ vẫn có giá trị trên Java hiện đại, kể cả khi không dùng API preview.

## 2. Ba cách tổ chức cùng một yêu cầu

Giả sử endpoint cần đồng thời:

- Lấy thông tin người dùng từ dịch vụ A.
- Lấy số đơn hàng từ dịch vụ B.
- Ghép hai giá trị thành một `Profile`, chỉ thành công nếu **cả hai kết quả** đều hợp lệ.

Sơ đồ:

```text
Request
  |
  +---- fetchUser() ---------+
  |                         +---- Profile(user, orders)
  +---- fetchOrderCount() ---+
  |
  +---- Trả response, sau khi đã xử lý lỗi và vòng đời hai tác vụ
```

Ba cách có thể chạy song song như nhau khi được cấu hình tương đương, nhưng các **bảo đảm về vòng đời và lỗi** khác nhau.

| Khía cạnh | `StructuredTaskScope` JDK 24 preview | `ExecutorService` + `Future` | `CompletableFuture` |
|---|---|---|---|
| Mục tiêu chính | Nhóm các công việc con **cùng vòng đời request** thành một đơn vị | Quản lý nơi thực thi, submit task và lấy `Future` | Mô tả **đồ thị phụ thuộc bất đồng bộ** và các bước biến đổi kết quả |
| Bắt đầu | `scope.fork(Callable)` | `executor.submit(Callable)` | `supplyAsync(Supplier, executor)` hoặc các factory khác |
| Chờ và hợp kết quả | `scope.join()`, chính sách `ShutdownOnFailure`/`ShutdownOnSuccess` | `Future.get()`, `invokeAll`, `invokeAny` | `thenCombine`, `allOf`, `anyOf`, `join()` |
| Vòng đời | Scope gắn với `try` block; `close()` chờ các subtask kết thúc | Executor có thể dùng `try`-with-resources hoặc quản lý dài hạn | `CompletableFuture` tự nó không sở hữu/cấp vòng đời của executor |
| Khi một subtask lỗi | Chính sách `ShutdownOnFailure` **chủ động shutdown** các task còn lại | Từng `Future` lưu lỗi; muốn fail-fast theo chính sách riêng cần điều phối/hủy, hoặc dùng `invokeAny`/cơ chế phù hợp | `thenCombine`/`allOf` truyền lỗi theo completion stage; **không tự bảo đảm hủy công việc anh em** |
| Khi một subtask thành công | `ShutdownOnSuccess` có thể chọn **thành công đầu tiên**, shutdown phần còn lại | `invokeAny` hỗ trợ kết quả thành công đầu tiên và hủy tác vụ khác | `anyOf` nhận **lần hoàn tất đầu tiên**, kể cả thất bại; muốn *first success* cần logic bổ sung |
| Luồng chạy | Mặc định tạo **virtual thread cho mỗi subtask** trong scope | Do executor lựa chọn: pool, scheduled, virtual thread per task… | Mặc định dùng `ForkJoinPool.commonPool()` cho async không truyền executor; có thể cung cấp executor khác |
| Thời gian chờ | JDK 24 có `joinUntil(Instant)` | `Future.get(timeout)`, `invokeAll(timeout, ...)`, ... | `orTimeout`, `completeOnTimeout` và cấu hình deadline bên ngoài |
| Tính ổn định API | **Preview**, đổi đáng kể giữa JDK 24–27 | **Chuẩn** | **Chuẩn** |
| Công cụ quan sát | Quan hệ cha–con thể hiện trong thread dump/JFR; scope là đơn vị logic | Theo executor, task, thread và các công cụ chẩn đoán | Theo completion stages, executor, tracing/correlation tự thiết kế |

Không có kết luận rằng scope **luôn nhanh hơn** executor hoặc `CompletableFuture`: chúng có thể dùng **cùng kiểu virtual threads** và cùng downstream I/O. Lợi ích trung tâm của scope là **quản lý cấu trúc công việc, thất bại và vòng đời**; throughput phụ thuộc giới hạn kết nối, CPU, I/O, timeout và workload.

## 3. Vì sao gọi là structured concurrency?

Với mã tuần tự, việc gọi một hàm rồi trả về làm ta dễ nhìn thấy phạm vi sống của thao tác. Khi tạo task bằng executor hoặc future không có ranh giới rõ, một tác vụ có thể tiếp tục chạy sau khi request đã bỏ cuộc, khiến lỗi khó quy về đúng request.

Structured concurrency gom những subtask liên quan trong một **scope**:

```text
Owner thread (xử lý request)
|
+-- mở StructuredTaskScope
|    |
|    +-- subtask A: fetchUser
|    +-- subtask B: fetchOrderCount
|    |
|    +-- join: đợi hoặc áp chính sách kết thúc sớm
|
+-- close: shutdown nếu cần, chờ subtask còn lại thực sự kết thúc
|
+-- tiếp tục xử lý ngoài scope
```

Các điểm cốt lõi:

1. **Owner** là thread mở scope. Một số thao tác như `join()` và `close()` phải do owner gọi; scope không phải một executor toàn cục tự do chia sẻ cho mọi thread.
2. **Fork** khởi chạy subtask và trả `Subtask<T>` — handle tới kết quả, trạng thái hoặc ngoại lệ.
3. **Join** chờ theo **chính sách scope**. Với `ShutdownOnFailure`, một lỗi có thể khiến scope shutdown và `join` trở về sớm; điều đó **không có nghĩa mọi task khác đã dừng tức thì**.
4. **Close** là ranh giới vòng đời: nó yêu cầu dừng những tác vụ còn dang dở và **chờ chúng kết thúc**. Vì thế subtask không được chạy tiếp *vượt qua* scope đã đóng thành công.
5. **Interrupt chỉ là yêu cầu hợp tác**, không phải kill. Nếu task bỏ qua interrupt hoặc mắc trong thao tác không thể interrupt, `close()` có thể bị trì hoãn rất lâu. Đặt timeout cho I/O và thiết kế task biết hủy.

Trong JDK 24, scope dùng một subclass để xác định chính sách; từ JDK 25, thiết kế chuyển sang factory `open(...)` và các `Joiner`. **Khái niệm cấu trúc còn nguyên**, nhưng **mã nguồn cụ thể không tương thích** giữa các preview.

## 4. Ví dụ thực hành trên JDK 24: cả ba mô hình

Tạo tệp **`CompareConcurrency24.java`** sau đây. Ví dụ chỉ mô phỏng I/O bằng `Thread.sleep`; không cần server hay thư viện bên ngoài. Cả ba cách dùng cùng hai hàm `fetchUser()` và `fetchOrderCount()`, nên điểm khác biệt nằm ở **cách điều phối**, không phải nghiệp vụ.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.StructuredTaskScope;

public class CompareConcurrency24 {

    record Profile(String user, int orders) {}

    static String fetchUser() throws InterruptedException {
        Thread.sleep(180);
        return "An";
    }

    static int fetchOrderCount() throws InterruptedException {
        Thread.sleep(120);
        if (Boolean.getBoolean("demo.failOrders")) {
            throw new IllegalStateException("Order service failed");
        }
        return 3;
    }

    // JDK 24: JEP 499, fourth preview.
    static Profile withScope() throws InterruptedException, ExecutionException {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            var user = scope.fork(CompareConcurrency24::fetchUser);
            var orders = scope.fork(CompareConcurrency24::fetchOrderCount);

            scope.join().throwIfFailed();
            return new Profile(user.get(), orders.get());
        }
    }

    // API chuẩn: executor quản lý worker, Future lưu kết quả.
    static Profile withExecutor() throws InterruptedException, ExecutionException {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> user = executor.submit(CompareConcurrency24::fetchUser);
            Future<Integer> orders =
                    executor.submit(CompareConcurrency24::fetchOrderCount);

            try {
                return new Profile(user.get(), orders.get());
            } catch (InterruptedException | ExecutionException ex) {
                user.cancel(true);
                orders.cancel(true);
                throw ex;
            }
        }
    }

    // Adapter cho Supplier vì CompletableFuture.supplyAsync
    // không nhận lambda khai báo throws InterruptedException.
    static String fetchUserUnchecked() {
        try {
            return fetchUser();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    static int fetchOrderCountUnchecked() {
        try {
            return fetchOrderCount();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    // API chuẩn: composition bất đồng bộ giữa hai completion stages.
    static Profile withCompletableFuture() {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            CompletableFuture<String> user =
                    CompletableFuture.supplyAsync(
                            CompareConcurrency24::fetchUserUnchecked, executor);
            CompletableFuture<Integer> orders =
                    CompletableFuture.supplyAsync(
                            CompareConcurrency24::fetchOrderCountUnchecked, executor);

            try {
                return user.thenCombine(orders, Profile::new).join();
            } catch (CompletionException ex) {
                user.cancel(true);
                orders.cancel(true);
                throw ex;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "scope" : args[0];
        Profile profile = switch (mode) {
            case "scope" -> withScope();
            case "executor" -> withExecutor();
            case "future" -> withCompletableFuture();
            default -> throw new IllegalArgumentException("Unknown mode: " + mode);
        };
        System.out.println(profile);
    }
}
```

Biên dịch với **đúng JDK 24** và bật preview (cần do trong file có `StructuredTaskScope`):

```bash
java --version
javac --version

javac --enable-preview --release 24 CompareConcurrency24.java

java --enable-preview CompareConcurrency24 scope
java --enable-preview CompareConcurrency24 executor
java --enable-preview CompareConcurrency24 future
```

Khi thành công, mỗi cách đều in:

```text
Profile[user=An, orders=3]
```

Bạn có thể cho một dịch vụ mô phỏng thất bại:

```bash
java --enable-preview -Ddemo.failOrders=true CompareConcurrency24 scope
java --enable-preview -Ddemo.failOrders=true CompareConcurrency24 executor
java --enable-preview -Ddemo.failOrders=true CompareConcurrency24 future
```

Trong kịch bản lỗi, **không mong chờ chương trình in `Profile`**. `scope` báo `ExecutionException` thông qua `throwIfFailed()`; executor báo `ExecutionException` khi gọi `Future.get()` trên subtask lỗi; `CompletableFuture.join()` báo `CompletionException`. Cả ba ví dụ để lỗi nổi lên từ `main`, nên JVM có thể in stack trace và exit code khác 0. Thời gian kết thúc và task nào in log trước không cố định.

**Giải thích khác biệt quan trọng trong mã:**

- **Scope:** `ShutdownOnFailure` shutdown khi một subtask thất bại mà không cần tác giả tự kiểm tra thứ tự của từng `get()`. `scope.join().throwIfFailed()` đảm bảo chỉ đọc `user.get()` và `orders.get()` khi đã xác nhận hai tác vụ thành công. `close()` còn chờ các task đã được yêu cầu hủy kết thúc.
- **Executor:** `user.get()` có thể đang đợi kết quả của A trong khi B đã thất bại. Ngoại lệ từ B chỉ được phát hiện khi đến lượt gọi `orders.get()`. Có thể dùng `ExecutorCompletionService`/`invokeAll`/`invokeAny` hoặc điều phối riêng tùy mục tiêu. `cancel(true)` yêu cầu ngắt subtask; `ExecutorService.close()` vẫn chờ executor kết thúc.
- **CompletableFuture:** `thenCombine` chỉ tính `Profile` sau khi **cả hai stage** hoàn tất thành công; một lỗi làm stage kết hợp thất bại nhưng không tạo mặc định quan hệ cha–con/hủy đồng bộ hai công việc. `cancel(true)` của `CompletableFuture` biểu thị **exceptional completion**, không đảm bảo ngắt thread đang thực thi supplier; `close()` của executor mới là nơi quản lý vòng đời các task đang chạy trong ví dụ này.

> **Công bằng khi so sánh:** Ở ví dụ này cả `withExecutor` và `withCompletableFuture` dùng `Executors.newVirtualThreadPerTaskExecutor()` — API chuẩn. `StructuredTaskScope.ShutdownOnFailure` JDK 24 cũng tạo virtual threads mặc định. Vì vậy, khác biệt quan sát được chủ yếu là **chính sách hủy/lỗi**; không thể dùng ví dụ này để tuyên bố một mô hình có tốc độ cao hơn.

## 5. Hai chính sách scope thường gặp trong Java 24

### 5.1. Tất cả phải thành công: `ShutdownOnFailure`

Đối với hồ sơ khách hàng cần dữ liệu từ hai backend, **cả hai subtask** phải thành công. Đúng chính sách là `ShutdownOnFailure`:

```java
try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
    var user = scope.fork(() -> fetchUser());
    var orders = scope.fork(() -> fetchOrderCount());

    scope.join().throwIfFailed();

    // Chỉ xử lý khi đã qua bước kiểm tra thất bại:
    return new Profile(user.get(), orders.get());
}
```

Đoạn này lấy các phương thức và record từ `CompareConcurrency24`. `join()` của lớp chính sách có thể kết thúc khi một task lỗi; `throwIfFailed()` phát lỗi cho owner. Nếu có một task lỗi và task anh em chưa xong, scope **gửi interrupt**, sau đó `close()` đợi tác vụ thực sự kết thúc. Nên thiết kế các Callable tuân thủ interrupt, có timeout ở socket/HTTP/database và tránh nuốt `InterruptedException`.

### 5.2. Lấy kết quả thành công đầu tiên: `ShutdownOnSuccess`

Giả sử bạn gửi cùng một tra cứu độc lập đến hai nguồn dữ liệu có thể thay thế cho nhau. Bạn cần **kết quả thành công đầu tiên**:

```java
static String firstSuccessfulAnswer() throws InterruptedException, ExecutionException {
    try (var scope = new StructuredTaskScope.ShutdownOnSuccess<String>()) {
        scope.fork(() -> {
            Thread.sleep(200);
            return "provider-A";
        });

        scope.fork(() -> {
            Thread.sleep(60);
            return "provider-B";
        });

        scope.join();
        return scope.result();
    }
}
```

Ở ví dụ mô phỏng, khả năng cao `provider-B` thắng do sleep ngắn hơn, nhưng **không được coi thứ tự thắng là bảo đảm của JVM**. `ShutdownOnSuccess` đợi một task **thành công**, rồi shutdown task còn lại; nếu mọi task đều thất bại, `scope.result()` ném `ExecutionException`.

Đây là khác biệt với:

```java
CompletableFuture<Object> firstCompletion =
        CompletableFuture.anyOf(futureA, futureB);
```

`anyOf` hoàn tất theo **stage đầu tiên hoàn tất**, bao gồm **thất bại**; nếu A thất bại sớm và B có thể thành công sau đó, `anyOf` có thể thất bại luôn. Nếu nghiệp vụ muốn **thành công đầu tiên**, hãy dùng chính sách phù hợp như `ShutdownOnSuccess` JDK 24, `Joiner.anySuccessfulOrThrow()` trên JDK 27 hoặc tự xây logic tương đương ở `CompletableFuture`. `ExecutorService.invokeAny(...)` cũng là API chuẩn hỗ trợ **một kết quả thành công** và yêu cầu hủy các task còn lại, nên không cần preview cho mọi tình huống race.

## 6. Lifecycle và hủy: những cam kết dễ hiểu sai

| Sự kiện | Scope Java 24 | Executor/Future | CompletableFuture |
|---|---|---|---|
| Subtask lỗi | Policy `ShutdownOnFailure` shutdown scope; owner kiểm tra qua `throwIfFailed()` | `get()` trên Future lỗi ném `ExecutionException`; các Future khác không tự hủy | Dependent stage hoàn tất lỗi theo quy tắc composition; siblings không tự động hủy |
| Owner bị interrupt khi chờ | `join()` ném `InterruptedException`; `close()` vẫn yêu cầu hủy và đợi subtasks | `Future.get()` ném `InterruptedException`; phải dọn các Future/executor phù hợp | `join()` không ném checked `InterruptedException`; `get()` có; cần quy tắc interrupt riêng |
| Subtask không đáp ứng interrupt | Scope có thể **chậm đóng** vì `close()` phải đợi | Executor `close()` cũng có thể **chậm đóng** | CompletionStage không đảm bảo dừng supplier; executor được sở hữu có thể chậm đóng |
| Cần dừng một workflow | Shutdown/cancel theo scope + chờ hoàn thành | `Future.cancel(true)` từng task, `shutdownNow`, hoặc `invokeAny` và chính sách riêng | `cancel`/`orTimeout` thay trạng thái future; chủ động quản lý phần tính toán/nguồn task |
| Tạo tác vụ con mới | Gắn với scope còn mở, có owner và ranh giới join | Có thể submit bất cứ khi nào executor đang nhận việc | Có thể tạo stage/task độc lập; vòng đời phân tán hơn |

**Không đồng nhất “hủy Future” với “ngắt Java thread”**. `FutureTask.cancel(true)` trên task do executor quản lý **cố gắng interrupt** task đang chạy; còn theo tài liệu của `CompletableFuture`, tham số `mayInterruptIfRunning` không có tác động trong cách triển khai này. Tác vụ network/native không đáp ứng interrupt có thể vẫn chạy đến timeout tự nhiên.

**Không đồng nhất “join trở về” với “mọi thread đã chết”**. Với `ShutdownOnFailure`/`ShutdownOnSuccess`, chính sách có thể đánh thức owner ngay khi có lỗi/thành công. Trước khi rời `try`, `close()` đợi các subtasks còn lại kết thúc thực sự, nên request không được “bỏ lại” child task trong scope.

## 7. Deadline và timeout cho một yêu cầu

### Trên JDK 24: `joinUntil(Instant)` của scope

```java
import java.time.Instant;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;

static String requestWithDeadline() throws Exception {
    Instant deadline = Instant.now().plusSeconds(2);

    try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
        var one = scope.fork(() -> {
            Thread.sleep(100);
            return "A";
        });
        var two = scope.fork(() -> {
            Thread.sleep(200);
            return "B";
        });

        scope.joinUntil(deadline).throwIfFailed();
        return one.get() + two.get();
    } catch (TimeoutException timeout) {
        // try-with-resources sẽ đóng scope, yêu cầu hủy task còn chạy
        throw new IllegalStateException("Request timed out", timeout);
    }
}
```

Đây là đoạn minh họa **đặt bên trong một lớp** và cần preview JDK 24 khi biên dịch. Deadline là **thời điểm tuyệt đối**; `Instant.now().plusSeconds(2)` chỉ dùng để mô phỏng. Trong dịch vụ thực tế, deadline thường đến từ request, client hoặc nghiệp vụ. Đừng quên việc `close()` có thể tốn thêm thời gian vì chờ task không chịu interrupt; **deadline không phải bảo đảm giới hạn tổng wall-clock khi cleanup**.

### Trên ExecutorService và CompletableFuture

- `Future.get(2, TimeUnit.SECONDS)` có timeout cho **lần chờ**; khi hết thời gian, nó ném `TimeoutException`, nhưng computation vẫn có thể tiếp tục cho đến khi bạn chủ động cancel.
- `ExecutorService.invokeAll(tasks, timeout, unit)` thực hiện nhiều task và hủy các task còn dở khi hết thời gian; phù hợp với fan-out đồng nhất.
- `CompletableFuture.orTimeout(2, SECONDS)` hoàn tất future với `TimeoutException`, không mặc nhiên dừng supplier đang làm I/O.
- Bất kể mô hình, hãy cấu hình timeout ở **HTTP client, JDBC/network**, kiểm soát retry và bảo đảm tính idempotent khi request bị hủy.

## 8. Khi nào chọn scope, ExecutorService hoặc CompletableFuture?

### Chọn scope khi tác vụ có chung một vòng đời

Nên cân nhắc `StructuredTaskScope` khi một request **bắt buộc** điều phối các subtasks liên quan, có chính sách *fail-fast* hoặc *first-success*, cần lỗi/hủy lan truyền rõ ràng và muốn nhìn thấy cấu trúc cha–con trong thread dump.

Ví dụ: HTTP handler tra cứu hồ sơ, thanh toán cần đối soát song song một vài nguồn độc lập, hoặc một tác vụ tổng hợp có các phần bắt buộc hoàn thành trước khi trả về. Vì API vẫn preview trên JDK 27, dự án sản xuất phải chủ động chấp nhận ràng buộc phiên bản, tính ổn định source và yêu cầu nâng cấp định kỳ.

### Chọn ExecutorService cho điều phối thực thi ổn định và có quyền sở hữu riêng

`ExecutorService` là API chuẩn, phù hợp khi quản lý nơi chạy công việc, worker pool giới hạn, scheduling hoặc **nhiều request chia sẻ một executor**. `Executors.newVirtualThreadPerTaskExecutor()` cũng là API chuẩn nếu công việc là blocking I/O với nhiều concurrent task.

Đối với nhu cầu gom tác vụ đồng nhất, xem `invokeAll`/`invokeAny` trước khi tự viết nhiều `Future.get()`. Nếu executor thuộc vòng đời **ứng dụng**, không được đóng nó sau mỗi request; đặt ownership tại đúng tầng, rồi bảo đảm request hủy các Future không còn cần. Trong ứng dụng có yêu cầu concurrency cap, dùng pool phù hợp, `Semaphore`, connection pool hoặc rate limiter — virtual threads không tự giới hạn tải downstream.

### Chọn CompletableFuture khi cần DAG bất đồng bộ và callback composition

Ví dụ:

```java
CompletableFuture<String> user = fetchUserAsync();
CompletableFuture<Integer> orders = fetchOrdersAsync();

CompletableFuture<Profile> profile =
        user.thenCombine(orders, Profile::new)
            .thenApply(p -> new Profile(p.user().trim(), p.orders()));
```

Đây là **sơ đồ API**: `fetchUserAsync()` và `fetchOrdersAsync()` là các hàm ứng dụng trả `CompletableFuture`, cần được định nghĩa/cấu hình executor theo hệ thống thực tế. Nếu bước B phụ thuộc kết quả của A, dùng `thenCompose`; nếu hai nhánh độc lập và cần hợp kết quả, dùng `thenCombine`; để bắt lỗi ở một stage dùng `exceptionally`/`handle`/`whenComplete` tùy ý định.

`CompletableFuture` rất phù hợp khi các thư viện đã cung cấp CompletionStage, cần xây nhiều nhánh callbacks hoặc tổ hợp với hệ thống bất đồng bộ. Nhưng cần tự quyết định cách hủy các nhánh, quản lý executor, timeout, logging/correlation context và tránh làm mất stack trace theo request.

### Ma trận chọn nhanh

| Nhu cầu | Hướng chọn |
|---|---|
| Một request có 2–10 subtask, phải có đủ kết quả hoặc fail-fast | Scope nếu chấp nhận preview; nếu cần API ổn định: `ExecutorService` với chính sách lỗi/hủy rõ ràng |
| Chạy hàng nghìn tác vụ I/O độc lập, quản lý executor và giới hạn downstream | `ExecutorService` hoặc framework đã quản lý virtual threads; thêm concurrency/rate limits |
| Các bước mạng không đồng bộ trả về `CompletionStage`, nhiều quan hệ phụ thuộc | `CompletableFuture` |
| Chỉ cần kết quả thành công đầu tiên từ nhiều nguồn | `ExecutorService.invokeAny`; hoặc scope với chính sách *first success* |
| Lấy kết quả **đầu tiên hoàn tất bất kể thành công/lỗi** | `CompletableFuture.anyOf` khi đúng nghiệp vụ |
| Tác vụ định kỳ chạy suốt vòng đời ứng dụng | `ScheduledExecutorService` hoặc scheduler chuyên dụng |
| Cần hỗ trợ JDK baseline cũ hoặc cam kết không dùng preview | `ExecutorService`/`CompletableFuture` và virtual threads nếu baseline hỗ trợ |

## 9. Nâng cấp đúng từ Java 24 lên JDK hiện hành

**Đây là điểm dễ lỗi nhất khi copy code preview.** Java 24 dùng **lớp cụ thể và subclasses**, trong khi Java 25+ dùng **interface, factory và Joiner**. Java 27 tiếp tục sửa chữ ký lỗi và generic types.

| Phiên bản | JEP | Trạng thái | Dấu hiệu API |
|---|---|---|---|
| Java 21 | JEP 453 | First Preview | Khởi đầu `StructuredTaskScope` |
| Java 22 | JEP 462 | Second Preview | Tiếp tục preview |
| Java 23 | JEP 480 | Third Preview | Tiếp tục preview |
| **Java 24** | **JEP 499** | **Fourth Preview** | `new StructuredTaskScope.ShutdownOnFailure()`, `.join().throwIfFailed()`; `ShutdownOnSuccess.result()` |
| Java 25 | JEP 505 | Fifth Preview | **Thiết kế lại**: `StructuredTaskScope.open(...)`, `Joiner` thay các chính sách subclass cũ |
| Java 26 | JEP 525 | Sixth Preview | Tiếp tục chỉnh API `Joiner`/cấu hình/timeout |
| **Java 27** | **JEP 533** | **Seventh Preview** | Tiếp tục preview; `join()` theo policy có thể ném **checked `ExecutionException`** và signature hỗ trợ kiểu ngoại lệ của Joiner |

Không lấy mã Java 24 với `new StructuredTaskScope.ShutdownOnFailure()` rồi chỉ thay `--release 24` thành `--release 27`: **subclass/policy cũ không còn là API tương ứng**. Cũng không lấy mã ví dụ của Java 25/26 và giả định **tên exception** của `join()` vẫn không đổi trên Java 27.

### Cùng thao tác “cả hai thành công” trên Java 27 — ví dụ riêng

Lưu ví dụ sau thành **`Scope27Example.java`** và biên dịch **trên JDK 27**, không dùng để biên dịch với JDK 24:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class Scope27Example {
    record Profile(String user, int orders) {}

    static String fetchUser() throws InterruptedException {
        Thread.sleep(100);
        return "An";
    }

    static Integer fetchOrderCount() throws InterruptedException {
        Thread.sleep(120);
        return 3;
    }

    static Profile loadProfile() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            Subtask<String> user = scope.fork(Scope27Example::fetchUser);
            Subtask<Integer> orders =
                    scope.fork(Scope27Example::fetchOrderCount);

            // Chính sách mặc định: thành công tất cả; nếu lỗi, báo ngoại lệ.
            scope.join();
            return new Profile(user.get(), orders.get());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadProfile());
    }
}
```

Biên dịch/chạy **JDK 27**:

```bash
javac --enable-preview --release 27 Scope27Example.java
java --enable-preview Scope27Example
```

Chính sách mặc định của `StructuredTaskScope.open()` ở JDK 27 là chờ các subtasks đều thành công; nếu một thất bại thì scope hủy phần việc chưa hoàn tất và `join()` ném `ExecutionException`. Với nhu cầu có kết quả thành công đầu tiên trong Java 27, dùng `StructuredTaskScope.open(StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())`; `scope.join()` trả một `String` hoặc ném `ExecutionException` nếu không subtask nào thành công.

Trên JDK 27, `Joiner` có dạng tổng quát `Joiner<T,R,R_X extends Throwable>`; `StructuredTaskScope` cũng có ba type parameters tương ứng. **JDK 24 không có mẫu factory/Joiner này.** Hãy kiểm tra API docs của **bản JDK đích** và biên dịch lại. Không dùng `javac --enable-preview --release 24` với compiler JDK 27 để tái hiện preview của JDK 24: preview chỉ bật cho bản compiler hiện hành.

## 10. Giới hạn, quan sát và kiểm thử

### Chủ động kiểm tra những điều scope không giải quyết

- **Giới hạn đồng thời:** `fork` mặc định dùng virtual thread cho mỗi subtask, không tự đặt concurrency cap hay rate limit. Sử dụng `Semaphore`, giới hạn kết nối/HTTP client, bounded executor thích hợp hoặc chính sách nghiệp vụ.
- **Tính chính xác khi hủy:** cancel thường gửi interrupt; nếu subtask đã ghi DB hay gọi API thanh toán, hủy không tự hoàn tác side effect. Cần transaction, idempotency key hoặc thiết kế bù.
- **Context propagation:** scoped values hỗ trợ mô hình dữ liệu ngữ cảnh gắn với scope trên JDK hiện đại, nhưng phải kiểm tra trạng thái và quy tắc từng bản; tránh giả định mọi `ThreadLocal` tự truyền vào các subtask.
- **Thứ tự hoàn tất:** hai task chạy song song có thể hoàn tất bất kỳ thứ tự nào. `Future.get()` theo thứ tự trong source không nói lên thứ tự hoàn thành; fail-fast cũng không đảm bảo thứ tự lỗi khi nhiều task thất bại gần như đồng thời.
- **Mô hình error:** không cố gọi `Subtask.get()` khi task chưa hoàn thành thành công. Với API Java 24, owner cần gọi `join()`/`joinUntil()` trước khi lấy kết quả; nếu không, có thể bị `IllegalStateException`.
- **Khả năng quan sát:** scope giúp thể hiện cây quan hệ task trong JSON thread dump. `CompletableFuture` và executor vẫn có thể quan sát bằng JFR/trace/log, nhưng quan hệ nghiệp vụ của request cần gắn correlation ID riêng.

### Gợi ý chạy thử có ý nghĩa

1. **Happy path:** cả A và B thành công; kết quả `Profile` đúng ở cả ba mô hình.
2. **Một task lỗi sớm:** bật `-Ddemo.failOrders=true` và quan sát phạm vi exception/cancellation, không giả định mọi mô hình fail cùng thời điểm.
3. **Một task rất chậm:** cho task 1 chờ lâu và task 2 thất bại; đo thời gian đến khi owner nhận lỗi, thời gian `close()` và phản ứng với interrupt.
4. **Owner bị interrupt:** chạy request ở một thread có thể hủy; xác nhận dọn dẹp, `InterruptedException` và việc phục hồi interrupt status đúng quy tắc.
5. **Timeout và side effect:** kiểm tra deadline, JDBC/HTTP timeout, retry/idempotency, số kết nối mở và số task đang chờ khi request đã bị hủy.
6. **Nhiều request đồng thời:** đo throughput, p95/p99 latency, memory, CPU, pool kết nối và lượng task cùng hoạt động. So sánh với cùng executor/virtual-thread strategy để không lẫn khác biệt mô hình với khác biệt cấu hình.

Trên JDK hỗ trợ, có thể thu một thread dump dạng JSON khi ứng dụng đang chạy:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Trong file, scope có thể xuất hiện theo dạng nhóm/quan hệ cha–con; tên hiển thị và chi tiết tùy JDK. JFR cung cấp thêm các event về virtual threads, hoạt động chờ và tài nguyên. Tránh suy từ một ảnh thread dump rằng không tồn tại task leak hoặc timeout: hãy quan sát cả vòng đời và tải thực tế.

### Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Java 24 báo `preview features are disabled` | Chưa bật preview cho `StructuredTaskScope` | Dùng `javac --enable-preview --release 24` và `java --enable-preview` |
| `ShutdownOnFailure` không tồn tại trên Java 25+ | API preview được thiết kế lại | Dùng `StructuredTaskScope.open(...)`/`Joiner` theo đúng API release đích |
| `scope.join()` khác kiểu exception khi nâng lên Java 27 | JEP 533 thay đổi kiểu exception tổng quát của Joiner | Xem chữ ký mới và xử lý `ExecutionException` khi policy phù hợp |
| Có `Future.get()` đầu tiên chờ lâu dù Future thứ hai đã lỗi | `get()` theo thứ tự gọi, không tự chọn task hoàn tất | Dùng `ExecutorCompletionService`, `invokeAll`/`invokeAny` hoặc scope chính sách fail-fast |
| `CompletableFuture.anyOf` báo lỗi dù một task khác có thể thành công | `anyOf` theo **first completion**, kể cả thất bại | Dùng `invokeAny` hoặc chính sách first-success |
| `CompletableFuture.cancel(true)` nhưng I/O vẫn chạy | Cancellation của CompletableFuture không đảm bảo interrupt supplier | Cấu hình timeout/cancel ở tầng công việc và executor thực |
| Scope đã cancel nhưng `close()` vẫn chờ lâu | Subtask không xử lý interrupt hoặc I/O không có timeout | Sửa task hợp tác hủy, thêm timeout I/O và tránh deadlock |
| Mở scope và fork nhưng không gọi `join()` | Vi phạm quy tắc structured usage | Owner phải join trước khi xử lý kết quả và rời scope |
| Nhiều virtual threads làm backend quá tải | Concurrency cao hơn giới hạn downstream | Dùng semaphore, connection pool, rate limit và giới hạn số task |

## 11. Bài tập và checklist

**Bài tập:**

1. Chạy cả ba mode của `CompareConcurrency24`, đo thời gian. Tại sao khác biệt nhỏ giữa vài lần chạy không chứng minh mô hình nào tốt hơn?
2. Thêm cờ `demo.failOrders` để mô phỏng lỗi. So sánh `ExecutionException` với `CompletionException` và thời điểm task còn lại nhận yêu cầu hủy.
3. Đặt `Thread.sleep(5000)` ở `fetchUser` và lỗi ngay ở `fetchOrderCount`. Vì sao scope fail-fast có thể trả lỗi sớm hơn cách gọi `Future.get()` theo thứ tự?
4. Viết thêm đường `race` bằng `ShutdownOnSuccess<String>` và `ExecutorService.invokeAny`; giải thích vì sao `CompletableFuture.anyOf` không tương đương.
5. Đặt deadline bằng `joinUntil(Instant.now().plusSeconds(1))` cho scope JDK 24; so sánh với `Future.get(1, SECONDS)` và `CompletableFuture.orTimeout(1, SECONDS)`.
6. Thử một task cố tình bỏ qua interrupt; tại sao quy tắc đóng scope có thể làm chương trình chờ rất lâu?
7. Trên **JDK 27**, chạy `Scope27Example` và đối chiếu bản Java 24. Những cú pháp/API nào thay đổi? Tại sao phải biên dịch lại?

**Checklist:**

- [ ] Phân biệt vòng đời scope, executor và completion stages.
- [ ] Biết `StructuredTaskScope` trên **Java 24 là fourth preview**, không phải API chuẩn.
- [ ] Hiểu `fork`/`join`/`close`, owner, `Subtask` và sự hợp tác khi interrupt.
- [ ] Phân biệt fail-fast, all-success, first-success và first-completion.
- [ ] Chọn được `ExecutorService.invokeAll`/`invokeAny` và `CompletableFuture.thenCombine`/`thenCompose` đúng mục đích.
- [ ] Biết `CompletableFuture.cancel(true)` không đảm bảo interrupt tác vụ.
- [ ] Không dùng `ShutdownOnFailure` Java 24 như API hiện hành của Java 27.
- [ ] Biết từ Java 25 API chuyển sang factory/Joiner, và Java 27 vẫn ở **seventh preview**.
- [ ] Kiểm tra timeout, hủy, giới hạn đồng thời và ngoại lệ bằng test thực tế.

## Tài liệu tham khảo chính thức

1. [Oracle Java 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html) — `StructuredTaskScope`, `ShutdownOnFailure` và `ShutdownOnSuccess` trong bản preview Java 24.
2. [Oracle Java 24 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `fork`/`join`/`close`, scope owner, cancellation và chính sách.
3. [Oracle Java 24 — ShutdownOnFailure](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html) — fail-fast, `throwIfFailed()`, `joinUntil()`.
4. [Oracle Java 24 — ShutdownOnSuccess](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnSuccess.html) — first-success và `result()`.
5. [Oracle Java 24 — Subtask](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — trạng thái/kết quả/ngoại lệ.
6. [Oracle Java 24 — ExecutorService](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/ExecutorService.html) — vòng đời executor, `Future`, `invokeAll`/`invokeAny`.
7. [Oracle Java 24 — CompletableFuture](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — composition, default executor và semantics của `cancel`.
8. [OpenJDK — JEP 499](https://openjdk.org/jeps/499) — Structured Concurrency (Fourth Preview) của Java 24.
9. [OpenJDK — JEP 505](https://openjdk.org/jeps/505) — Fifth Preview, thiết kế lại API trên Java 25.
10. [OpenJDK — JEP 525](https://openjdk.org/jeps/525) — Sixth Preview Java 26.
11. [OpenJDK — JEP 533](https://openjdk.org/jeps/533) — Seventh Preview Java 27.
12. [Oracle Java 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — `open`, Joiner, timeout và scope hierarchy hiện hành.
13. [Oracle Java 27 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — signature và `join()` của Java 27.
14. [Oracle Java 27 — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — chính sách all-success/any-success và exception type.
15. [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — xác nhận tính năng vẫn ở seventh preview.
