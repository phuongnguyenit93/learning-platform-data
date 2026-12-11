# Giữ trạng thái interrupted và dừng tác vụ blocking có kiểm soát

Một request HTTP đồng bộ đang chờ dịch vụ đối tác trả dữ liệu. Người dùng hủy thao tác, một job quá deadline hoặc ứng dụng nhận tín hiệu shutdown. Thread điều khiển gọi `Future.cancel(true)`, nhưng request vẫn có thể đang treo ở socket; một phương thức bắt `InterruptedException` rồi log và tiếp tục khiến tác vụ không bao giờ dừng; một POST thanh toán bị hủy ở client có thể đã được server thực hiện. Ba vấn đề này liên quan nhưng **không thể giải quyết chỉ bằng một lệnh `interrupt()`**.

Bài thuộc chương **Timeout và hủy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là viết HTTP client Java tin cậy: giữ đúng tín hiệu hủy, giới hạn tác vụ blocking, quản lý thread/connection, phân loại timeout và lỗi mạng, rồi quyết định retry bằng hợp đồng nghiệp vụ. Các ví dụ sử dụng Java 17, JDK `HttpClient`, OkHttp, Spring `RestClient`/`RestTemplate`, Reactor `WebClient` và `ExecutorService`. API/lifecycle cụ thể có thể khác giữa các phiên bản; không được suy diễn rằng mọi HTTP transport đều có khả năng bị ngắt giống nhau.

## 1. Ba câu hỏi phải trả lời khi hủy một tác vụ HTTP

| Câu hỏi | Cơ chế tương ứng | Điều **không** được suy ra |
| --- | --- | --- |
| Thread Java đã nhận yêu cầu dừng chưa? | `Thread.interrupt()`, interrupted flag, `InterruptedException` | Không bảo đảm socket hoặc server đã dừng |
| I/O đang chặn có thể dừng bằng cách nào? | HTTP client cancellation, đóng request/stream, timeout, cơ chế transport | `Future.cancel(true)` không tự bảo đảm mọi blocking I/O thoát |
| Thao tác từ phía server đã bị hủy chưa? | API hủy nghiệp vụ, idempotency key, tra cứu/đối soát | Client mất kết nối **không** nghĩa là POST chưa commit |

```mermaid
flowchart TD
    U["Deadline / người dùng hủy / shutdown"] --> S["Tín hiệu hủy cho caller"]
    S --> I["Interrupt worker<br/>nếu sở hữu thread/Future"]
    S --> C["Cancel HTTP call / subscription<br/>nếu API hỗ trợ"]
    I --> W["Blocking task kiểm tra / bắt interruption"]
    C --> N["Transport cố dừng I/O<br/>và giải phóng connection"]
    W --> F["Cleanup trong finally<br/>giữ interrupted flag đúng ranh giới"]
    N --> F
    F --> B["Báo canceled/timeout<br/>không bịa HTTP status"]
    B --> Q{"Server có thể đã xử lý?"}
    Q -->|Có / chưa xác định| R["Đối soát, idempotency<br/>trước retry"]
    Q -->|Biết chắc chưa thực hiện| A["Retry có điều kiện<br/>và còn deadline"]
```

**Nguyên tắc cốt lõi:** interruption là **yêu cầu hợp tác dừng lại**, không phải lệnh giết thread an toàn. Tác vụ phải thoát theo đường có kiểm soát, ngừng nhận công việc mới, giải phóng tài nguyên và giữ ngữ nghĩa lỗi cho tầng gọi.

## 2. Java interruption hoạt động như thế nào?

Mỗi `Thread` có một **interrupted status flag**. `thread.interrupt()` đặt tín hiệu; cách thread phản ứng phụ thuộc nó đang ở trạng thái nào và API đang chờ điều gì:

1. **Code CPU-bound:** không tự dừng; phải kiểm tra cờ và chủ động thoát.
2. **Các thao tác interruptible** như `Thread.sleep`, `Object.wait`, `Thread.join`, `BlockingQueue.take` hoặc `Future.get` thường ném `InterruptedException`.
3. Khi một số thao tác ném `InterruptedException`, **cờ interrupted thường đã bị xóa** trong quá trình ném. Nếu chuyển exception sang lỗi unchecked mà không khôi phục cờ, caller không còn thấy yêu cầu dừng.
4. **Blocking network I/O:** hành vi ngắt phụ thuộc HTTP client, socket/channel implementation và phiên bản JDK. Một số cơ chế cố dừng exchange, một số chỉ dừng thread chờ hoặc không phản ứng ngay.

### 2.1. `isInterrupted()` khác `Thread.interrupted()`

```java
Thread current = Thread.currentThread();

boolean stillInterrupted = current.isInterrupted();
// Chỉ đọc trạng thái; không xóa cờ.

boolean wasInterrupted = Thread.interrupted();
// Đọc rồi XÓA cờ interrupted của thread hiện tại.
```

| API | Đọc cờ của thread nào? | Có xóa cờ không? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Thread hiện tại | **Không** |
| `someThread.isInterrupted()` | Thread được tham chiếu | **Không** |
| `Thread.interrupted()` (static) | **Thread hiện tại**, dù gọi qua tên lớp | **Có** |
| `Thread.currentThread().interrupt()` | Thread hiện tại | **Đặt** tín hiệu interrupted |

Trong vòng lặp kiểm tra hủy, `Thread.currentThread().isInterrupted()` thường an toàn hơn `Thread.interrupted()`. Gọi `Thread.interrupted()` để “kiểm tra cho biết” có thể vô tình **tiêu thụ tín hiệu hủy**. Chỉ xóa cờ khi có lý do rõ ràng và contract của tầng đang xử lý cho phép.

### 2.2. Khi bắt `InterruptedException`, cần làm gì?

Chọn **một** trong hai hướng:

- **Cho exception lan lên:** phương thức khai báo `throws InterruptedException`, cleanup trước khi ném tiếp; tầng gọi chịu trách nhiệm quyết định xử lý. Không bắt buộc đặt lại cờ ngay tại mỗi tầng nếu đã truyền tín hiệu bằng chính checked exception.
- **Không thể/không muốn lan checked exception:** khôi phục cờ bằng `Thread.currentThread().interrupt()`, rồi **thoát** khỏi tác vụ hoặc ném exception mang ý nghĩa hủy. Đây là trường hợp rất thường gặp trong HTTP adapter, callback hoặc lớp triển khai interface không khai báo `throws InterruptedException`.

Không áp dụng “khôi phục cờ rồi tiếp tục retry” như thói quen. Khi đã nhận tín hiệu dừng, hành động đúng thường là **ngừng công việc**.

## 3. Sai và đúng khi bắt InterruptedException

### 3.1. Sai: nuốt tín hiệu, vòng lặp vẫn tiếp tục

```java
while (true) {
    try {
        Thread.sleep(1_000);
        fetchNextBatch();
    } catch (InterruptedException ex) {
        logger.warn("Sleep interrupted", ex);
        // SAI: không thoát, không chuyển tín hiệu hủy lên caller.
    }
}
```

Vì `sleep` ném `InterruptedException` và thường xóa interrupted status, vòng lặp này có thể chạy vô hạn dù scheduler/shutdown đã yêu cầu kết thúc. Nó gây khó shutdown, giữ thread/connection và có thể phát sinh request HTTP sau khi tác vụ đã bị hủy.

### 3.2. Đúng: khôi phục cờ rồi kết thúc

```java
while (!Thread.currentThread().isInterrupted()) {
    try {
        Thread.sleep(1_000);
        fetchNextBatch();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        break; // Không tiếp tục gửi request.
    }
}
```

`fetchNextBatch()` trong ví dụ là hàm giả định do ứng dụng triển khai. Tác vụ thực tế phải quản lý cleanup trong `finally`, kể cả khi có exception không phải interruption.

### 3.3. Đúng: phương thức cho phép lan checked exception

```java
public void processQueue(
        java.util.concurrent.BlockingQueue<Job> queue)
        throws InterruptedException {
    for (;;) {
        Job job = queue.take();  // Interruptible blocking operation.
        process(job);
    }
}
```

Trong ví dụ, `Job` và `process` là thành phần nghiệp vụ. Khi `take()` bị interrupt, `InterruptedException` đi ra khỏi phương thức; caller cần có chính sách kết thúc. Nếu caller chuyển nó thành `RuntimeException` mà vẫn muốn bảo toàn trạng thái hủy, caller phải khôi phục cờ trước khi chuyển.

### 3.4. Đúng: chuyển checked exception thành lỗi nghiệp vụ

```java
public final class OperationInterruptedException
        extends RuntimeException {
    public OperationInterruptedException(String message, Throwable cause) {
        super(message, cause);
    }
}

public void awaitSignal(
        java.util.concurrent.CountDownLatch latch) {
    try {
        latch.await();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new OperationInterruptedException(
            "Operation interrupted while awaiting signal", ex);
    }
}
```

Đoạn code **không che giấu** rằng công việc bị hủy và **không nuốt tín hiệu**. Dùng exception loại riêng giúp tầng gọi phân biệt nó với HTTP `503` hoặc lỗi decode JSON.

## 4. Sơ đồ vòng đời một tác vụ blocking có kiểm soát

Tác vụ nên có ranh giới rõ ràng giữa việc nhận công việc, chờ I/O và hoàn tất/cleanup:

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running: Worker nhận tác vụ
    Queued --> Cancelled: Hủy trước khi chạy
    Running --> Succeeded: Có response, validate xong
    Running --> Failed: Lỗi I/O/HTTP/schema
    Running --> CancelRequested: Interrupted/deadline/shutdown
    CancelRequested --> Cleaning: Stop/cancel I/O
    Running --> Cleaning: Thoát sau lỗi/thành công
    Cleaning --> Cancelled: Hủy được quan sát
    Cleaning --> Succeeded: Đã hoàn thành trước tín hiệu hủy
    Cleaning --> Failed: Lỗi đã xảy ra
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

**Cuộc đua là bình thường:** response có thể về ngay khi timeout được kích hoạt. Không cố bảo đảm “timeout luôn thắng” hay “response luôn thắng” bằng những biến trạng thái không đồng bộ. Dùng cơ chế hoàn tất **đúng một lần** (`Future`, `CompletableFuture`, state machine/atomic transition) và luôn cleanup, kể cả kết quả đến sau khi caller không còn cần.

Một request bị hủy ở client nhưng server đã xử lý POST không nên được báo là “thao tác chắc chắn thất bại”. Tầng API có thể cần trạng thái **outcome unknown** để đối soát.

## 5. Ví dụ JDK HttpClient: bắt và khôi phục trạng thái interrupted

`java.net.http.HttpClient.send(...)` là API đồng bộ và có thể ném `InterruptedException`. Từ JDK 11, khi thread bị ngắt trong `send`, implementation có thể cố hủy HTTP exchange; việc hủy đó không đồng nghĩa server chưa nhận request hoặc mọi trao đổi mạng dừng tức thì.

### 5.1. Adapter GET đồng bộ có phân loại interruption

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkOrderHttpGateway {
    private final HttpClient http;

    public JdkOrderHttpGateway(HttpClient http) {
        this.http = http;
    }

    // URI phải được ứng dụng tạo từ base URL đáng tin cậy.
    public String getOrderJson(URI approvedUri) throws IOException {
        HttpRequest request = HttpRequest.newBuilder(approvedUri)
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        try {
            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected partner HTTP " + response.statusCode());
            }
            String json = response.body();
            if (json == null || json.isBlank()) {
                throw new IOException(
                    "HTTP 200 without required order JSON");
            }
            return json;
        } catch (InterruptedException ex) {
            // send() có thể đã xóa interrupted flag khi ném exception.
            Thread.currentThread().interrupt();
            // Method này không khai báo throws InterruptedException.
            throw new OperationInterruptedException(
                "GET order interrupted", ex);
        }
    }
}
```

`OperationInterruptedException` được định nghĩa ở phần trước. Ở đây method chọn chuyển interruption sang unchecked exception và **giữ cờ interrupted**, nên caller có thể kiểm tra/propagate. Không thay bằng `catch (Exception)` trả `null` hoặc vòng retry không giới hạn.

`IOException` trong ví dụ có thể đến từ kết nối, TLS, timeout hoặc từ cách adapter map HTTP status không mong muốn; nếu hệ thống cần phân loại chính xác, nên dùng exception riêng cho HTTP status thay vì gom vào `IOException` như đoạn minh họa tối giản. **HTTP `503` không tự là InterruptedException**.

### 5.2. Ví dụ sử dụng qua một client tái sử dụng

```java
HttpClient sharedHttp = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

JdkOrderHttpGateway gateway = new JdkOrderHttpGateway(sharedHttp);
URI endpoint = URI.create(
    "https://api.partner.example/v1/orders/order-42");

String json = gateway.getOrderJson(endpoint);
// JSON vẫn cần được parse và validate ở tầng hợp đồng.
```

`connectTimeout` và `request.timeout` có mục tiêu khác nhau. Ngoài request timeout còn có deadline của **toàn nghiệp vụ**, bao gồm xếp hàng chờ worker, backoff, retry và xử lý response.

**Không** truyền URI do user tùy ý nhập vào method vì có thể tạo SSRF hoặc gửi credential sai origin. Ví dụ dùng URI cố định để tập trung vào interruption; trong production, dùng URI builder, kiểm soát host/scheme và encoding.

## 6. `Future.get(timeout)` chỉ giới hạn thời gian chờ của caller

Một cách phổ biến để đặt deadline ngoài là chạy blocking operation trong `ExecutorService` và chờ:

```java
Future<String> future = workers.submit(() -> gateway.getOrderJson(uri));

try {
    String json = future.get(2, TimeUnit.SECONDS);
    consume(json);
} catch (TimeoutException ex) {
    future.cancel(true);
    reportTimedOut();
}
```

Đây mới là **ý tưởng**, chưa phải code hoàn chỉnh. `Future.get(2, SECONDS)` giới hạn thời gian thread gọi chờ `Future`; nó **không tự đặt network timeout** lên socket. `future.cancel(true)` cố interrupt worker khi tác vụ đang chạy, nhưng:

- Task có thể còn ở **queue**, chưa bắt đầu HTTP request.
- Task có thể đang nằm trong I/O **không phản ứng ngay với interrupt**.
- `cancel(true)` có thể đánh dấu `Future` đã cancel dù code trong worker chưa thực sự thoát.
- Khi response đến muộn, worker vẫn phải đóng response/stream và không được cập nhật nghiệp vụ đã hết quyền sở hữu.
- Không shutdown toàn bộ shared executor chỉ vì một request timeout.

Để tránh rò worker, cần **cả hai**: hợp tác interruption tại code Java **và** timeout/cancel của HTTP client thực sự.

### 6.1. Cần phân biệt bốn con số

| Thông số | Bảo vệ phần nào? | Ví dụ |
| --- | --- | --- |
| `get(timeout)` | Thread caller không đợi quá lâu để lấy kết quả | 2 giây |
| TCP connect timeout | Kết nối mới không chờ vô hạn | 1 giây |
| Read/response timeout | Không chờ response/body vô hạn theo cơ chế transport | 3 giây |
| Overall business deadline | Bao gồm queue, HTTP, retry, backoff và xử lý | 5 giây |

Các giá trị chỉ là minh họa. Nếu overall deadline 5 giây, không thể xếp ba lượt request mỗi lượt chờ 4 giây và cộng backoff 2 giây rồi vẫn mong tuân thủ SLO. Giới hạn chờ pool/worker queue cũng phải được tính vào ngân sách.

### 6.2. Một bounded executor bảo vệ hệ thống tốt hơn queue vô hạn

`Executors.newFixedThreadPool(8)` giới hạn số worker threads nhưng dùng queue có thể tăng rất lớn khi request đến nhanh hơn downstream xử lý. Với tích hợp dịch vụ, có thể dùng `ThreadPoolExecutor` và queue hữu hạn:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor blockingPool = new ThreadPoolExecutor(
    8, 8, 0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(64),
    new ThreadPoolExecutor.AbortPolicy());
```

Các con số 8 và 64 phải được xác định bằng khả năng downstream, số request đồng thời, thời gian chờ và tài nguyên JVM. Khi queue đầy, `AbortPolicy` từ chối tác vụ bằng `RejectedExecutionException`; tầng gọi cần biến nó thành tín hiệu quá tải có kiểm soát, **không** chạy vòng submit liên tục hoặc chuyển hết tác vụ qua một queue khác vô hạn.

`CallerRunsPolicy` có thể khiến thread nhận request phải tự chạy blocking task, vì thế có thể phá yêu cầu latency/không chặn của caller. Chọn rejection strategy theo kiến trúc chứ không chỉ để tránh exception.

## 7. Hủy thực sự ở tầng HTTP: OkHttp Call.cancel()

`OkHttpClient.newCall(request)` trả về một `Call` có method `cancel()`. Đối với một tác vụ `execute()` chạy trên worker, kết hợp **cancel Call** và **interrupt worker** rõ ràng hơn chỉ `Future.cancel(true)`:

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class ControlledOkHttpGet {
    private final OkHttpClient http;
    private final ExecutorService workers; // Shared, managed by app.

    public ControlledOkHttpGet(
            OkHttpClient http, ExecutorService workers) {
        this.http = http;
        this.workers = workers;
    }

    public String getJson(Request request, long waitMillis)
            throws IOException, TimeoutException {
        if (waitMillis <= 0) {
            throw new IllegalArgumentException("waitMillis must be > 0");
        }
        Call call = http.newCall(request);

        Future<String> job = workers.submit(() -> {
            try (Response response = call.execute()) {
                if (!response.isSuccessful()) {
                    throw new IOException(
                        "Partner HTTP " + response.code());
                }
                ResponseBody body = response.body();
                if (body == null) {
                    throw new IOException("Missing response body");
                }
                return body.string(); // Chỉ cho JSON nhỏ có giới hạn.
            }
        });

        try {
            return job.get(waitMillis, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            call.cancel();      // Yêu cầu OkHttp dừng I/O.
            job.cancel(true);  // Interrupt worker nếu đang chạy.
            throw ex;
        } catch (InterruptedException ex) {
            call.cancel();
            job.cancel(true);
            Thread.currentThread().interrupt();
            throw new OperationInterruptedException(
                "Caller interrupted while awaiting HTTP", ex);
        } catch (ExecutionException ex) {
            Throwable cause = ex.getCause();
            if (cause instanceof IOException io) {
                throw io;
            }
            if (cause instanceof RuntimeException runtime) {
                throw runtime;
            }
            throw new IllegalStateException(
                "Unexpected worker failure", cause);
        }
    }
}
```

### Vì sao code này kiểm soát được hai mặt của việc hủy?

1. `job.get(...)` giới hạn **thời gian caller chờ**.
2. `call.cancel()` yêu cầu **OkHttp** dừng Call/transport.
3. `job.cancel(true)` yêu cầu **worker** dừng chờ/thi hành; nếu task còn trong queue, nó có thể không bắt đầu.
4. `try (Response response = ...)` bảo đảm đóng body/stream nếu worker có nhận được response.
5. Khi caller bị interrupt, adapter khôi phục interrupted flag và thoát thay vì tiếp tục làm việc.
6. Nếu worker hoàn tất và trả dữ liệu đúng lúc timeout xảy ra, cơ chế `Future` giải quyết cạnh tranh trạng thái; caller không dựa vào một biến kết quả tự chế.

**Giới hạn:** code không bảo đảm hủy hoàn tất trong chính xác `waitMillis`; worker có thể đang cleanup. `call.cancel()` không chứng minh server chưa xử lý. `body.string()` có thể buffer toàn bộ response; với file lớn phải stream và giới hạn kích thước. Ví dụ cũng không tự giải quyết HTTP status mapping/JSON schema/retry.

Nên cấu hình `OkHttpClient` thêm `callTimeout`, `connectTimeout`, `readTimeout` và quản lý connection pool theo SLA. **Không tạo `ExecutorService` mới cho từng request**; application owner sẽ shutdown pool.

### 7.1. Nếu nhiều caller dùng cùng OkHttpClient

Không gọi `http.dispatcher().cancelAll()` hoặc `connectionPool().evictAll()` chỉ để hủy một request. Chúng có phạm vi **nhiều call hoặc nhiều connection**, có thể làm gián đoạn tác vụ khác. Hủy đúng `Call` của request, bảo đảm mỗi `Call` chỉ `execute`/`enqueue` một lần và quản lý response riêng.

### 7.2. `Call.cancel()` không phải business cancellation

Nếu `POST /payments` đã đến server và commit giao dịch trước khi client gọi `cancel()`, server không nhất thiết hoàn tác. Cần API hủy giao dịch riêng hoặc **tra cứu theo idempotency key**. Hủy socket là vấn đề transport, không phải nghiệp vụ.

## 8. Tại sao CompletableFuture.cancel(true) có thể gây hiểu nhầm?

Trong Java, `CompletableFuture` hỗ trợ `cancel(boolean mayInterruptIfRunning)`, nhưng việc hoàn tất future bằng trạng thái cancelled **không đồng nghĩa thread đang chạy supplier bị interrupt**. Với implementation `CompletableFuture` chuẩn, tham số `mayInterruptIfRunning` **không điều khiển interrupt** như nhiều người kỳ vọng ở `FutureTask`.

```java
CompletableFuture<String> future = CompletableFuture.supplyAsync(
    () -> blockingHttpCall(), workers);

future.cancel(true);
// Caller có thể thấy CancellationException,
// nhưng blockingHttpCall() có thể vẫn chạy.
```

`blockingHttpCall` là hàm minh họa. Không dùng đoạn trên làm cách duy nhất dừng request mạng. Cần giữ **handle thực sự tới HTTP Call/subscription** và gọi cơ chế cancel của nó, hoặc dùng transport có timeout/hủy được xác minh.

### 8.1. Bridge callback OkHttp sang CompletableFuture với cancellation rõ

```java
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public CompletableFuture<String> getJsonAsync(
        OkHttpClient http, Request request) {
    Call call = http.newCall(request);
    CompletableFuture<String> result = new CompletableFuture<>();

    result.whenComplete((value, error) -> {
        if (result.isCancelled()) {
            call.cancel();
        }
    });

    call.enqueue(new Callback() {
        @Override
        public void onFailure(Call c, IOException error) {
            result.completeExceptionally(error);
        }

        @Override
        public void onResponse(Call c, Response response) {
            try (Response res = response) {
                if (!res.isSuccessful()) {
                    throw new IOException(
                        "Partner HTTP " + res.code());
                }
                ResponseBody body = res.body();
                if (body == null) {
                    throw new IOException("Missing body");
                }
                result.complete(body.string());
            } catch (IOException | RuntimeException error) {
                result.completeExceptionally(error);
            }
        }
    });
    return result;
}
```

Đây là **method minh họa đặt trong một class Java**, với imports và context tương ứng. Callback xử lý response ngay cả khi future đã bị hủy để không rò `Response`. `complete(...)` trả `false` nếu future đã hoàn tất/hủy; đó là cuộc đua được phép xảy ra. Không trông chờ OkHttp gọi `onFailure` một lần nữa nếu `onResponse` đã bắt đầu và đọc body ném `IOException`.

`CompletableFuture.orTimeout(...)` có thể đánh dấu kết quả quá hạn nhưng **không tự gọi `cancel()`** trên một `Call` OkHttp; chỉ một `whenComplete` kiểm tra `result.isCancelled()` như trên **không bắt được nhánh hoàn tất bằng `TimeoutException`**. Nếu ứng dụng cần deadline để hủy I/O, dùng `OkHttpClient.callTimeout`, hoặc thiết kế một timer/deadline controller có quyền hủy `Call` thật (và quản lý timer theo lifecycle).

## 9. Spring RestClient và RestTemplate: blocking không có nghĩa interruptible

`RestClient`/`RestTemplate` của Spring dùng `ClientHttpRequestFactory` bên dưới, có thể dựa vào JDK, Apache HttpClient hoặc transport khác. Khả năng chấm dứt network call khi thread bị interrupt **phụ thuộc request factory và phiên bản**, không phải bảo đảm chung của Spring:

- `Thread.interrupt()` có thể làm phương thức chờ ở một vài transport thoát, nhưng không được mặc định kết luận socket đã đóng.
- `RestClientException` / `ResourceAccessException` có thể bọc lỗi I/O; không tự đồng nhất tất cả với interruption.
- `connectTimeout`, `readTimeout`, connection request timeout và pool limit phải được cấu hình ở transport phù hợp.
- Nếu phải ngắt thật một blocking request trước khi read timeout, cần kiểm tra adapter có handle để **abort/cancel riêng request** hay không; nhiều API tiện ích không expose một handle như `OkHttp Call`.

### 9.1. Sơ đồ ranh giới phù hợp

```mermaid
flowchart LR
    S["Service / scheduler"] --> D["Deadline controller"]
    D --> E["Bounded executor"]
    E --> R["RestClient / RestTemplate"]
    R --> F["ClientHttpRequestFactory"]
    F --> N["Socket + connection pool"]
    D -. "Future.cancel(true)<br/>best effort" .-> E
    D -. "Timeout/cancel transport<br/>nếu có API hỗ trợ" .-> F
```

Nếu request factory không hỗ trợ abort rõ ràng, đừng “lấy `Future.cancel(true)` làm timeout mạng”. Thiết lập các timeout transport hữu hạn để worker cuối cùng thoát. Khi SLO đòi hủy sớm và đáng tin cậy hơn, cân nhắc HTTP client có cancellation handle tường minh hoặc thiết kế API async.

### 9.2. Ví dụ Spring RestClient với transport timeout

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000);
factory.setReadTimeout(5_000);

RestClient client = RestClient.builder()
    .requestFactory(factory)
    .baseUrl("https://api.partner.example")
    .build();

OrderDto order = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .body(OrderDto.class);
```

`OrderDto` là DTO do ứng dụng định nghĩa. Ví dụ chỉ minh họa connect/read timeout và không tự cấu hình **overall deadline** hay pool/retry. Với tải lớn, `SimpleClientHttpRequestFactory` không cung cấp mọi tính năng pooling/HTTP2/PATCH như một Apache HC5 transport đã cấu hình. Kiểm thử **request factory thật** trước khi kết luận interruption sẽ ngắt I/O ở một thời điểm cố định.

## 10. WebClient: subscription cancellation và blocking boundary

`WebClient` reactive có khái niệm **cancel subscription**. Khi caller hủy pipeline, connector có thể hủy I/O tương ứng; đây không giống đặt cờ interrupted cho một thread đang chặn `Future.get`:

```java
Mono<OrderDto> operation = webClient.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(OrderDto.class)
    .timeout(Duration.ofSeconds(3));
```

Các biến `webClient`, `OrderDto` và `Duration` nằm trong ngữ cảnh Java đã cấu hình. Reactor `timeout(...)` phát lỗi timeout và hủy subscription upstream khi deadline được áp dụng. Connector **có thể** cố dừng network operation, nhưng server vẫn có thể xử lý request đã nhận, và cleanup hoàn thành bất đồng bộ.

Không áp `block()` trên Netty event-loop thread. Nếu ứng dụng bắt buộc gọi `block(Duration)` tại một ranh giới imperative:

- Đó là một **blocking wait**; phải hiểu cả timeout của `block` và timeout của connector.
- Bắt interruption đúng cách nếu API báo về interruption; đừng nuốt trạng thái bị ngắt.
- Không chuyển mọi timeout/cancellation thành một `Mono.empty()` khiến HTTP outage trông như không có dữ liệu.
- Không sử dụng `block` trong vòng lặp high-concurrency rồi nghĩ đã tận dụng được non-blocking client.

### 10.1. Khi nào nên chuyển sang async thay vì cưỡng ép interrupt blocking?

Nếu hệ thống có hàng nghìn concurrent requests, cần cancel nhanh và ít worker threads, một API reactive hoặc async dựa trên event-driven I/O có thể phù hợp. Nhưng reactive **không tự giải quyết** retry/idempotency, backpressure từ API server, hạn mức pool hoặc việc đóng stream khi hủy.

Với dịch vụ hiện dùng worker đồng bộ, cấu hình timeout + bounded executor + cancellation handle rõ ràng vẫn có thể phù hợp, miễn được đo tải và test các cuộc đua trạng thái.

## 11. Tác vụ CPU hoặc queue: cooperatively stop

Không phải mọi tác vụ “blocking” đều là HTTP I/O. Nhiều adapter còn chạy parse JSON lớn, nén dữ liệu, checksum, chờ semaphore, delay backoff hoặc lấy item từ queue. Một số phần phải chủ động kiểm tra cờ:

```java
public byte[] transformLargePayload(byte[] input) {
    byte[] output = new byte[input.length];
    for (int i = 0; i < input.length; i++) {
        if ((i & 0xFFF) == 0
                && Thread.currentThread().isInterrupted()) {
            throw new java.util.concurrent.CancellationException(
                "Payload transformation cancelled");
        }
        output[i] = transformByte(input[i]);
    }
    return output;
}
```

`transformByte` là hàm của ứng dụng, không thuộc JDK. Check theo chu kỳ tránh overhead kiểm tra từng byte, nhưng khoảng check phải phù hợp thời gian phản hồi cancellation mong muốn.

### 11.1. Backoff có thể bị interrupt

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        sendSafeGet();
        break;
    } catch (TransientNetworkException ex) {
        if (attempt == 3) {
            throw ex;
        }
        try {
            Thread.sleep(200L * attempt);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new OperationInterruptedException(
                "Interrupted during retry backoff", interrupted);
        }
    }
}
```

`sendSafeGet` và `TransientNetworkException` là các thành phần do ứng dụng định nghĩa. Một retry loop thật còn phải tính deadline, jitter, `Retry-After` và giới hạn số attempt xuyên tầng. Khi backoff bị interrupt, **ngừng retry ngay**; không tiếp tục với attempt tiếp theo.

### 11.2. Hủy khi đang chờ lấy semaphore/connection

`Semaphore.acquire()`, `BlockingQueue.take()` và nhiều thao tác chờ `Lock`/`Condition` là interruptible. Nếu caller hủy khi request còn đang chờ concurrency permit, phải trả permit **chỉ khi đã lấy được**, tránh release thừa:

```java
Semaphore permits = new Semaphore(8);
boolean acquired = false;
try {
    permits.acquire(); // Có thể ném InterruptedException.
    acquired = true;
    performBlockingHttpRequest();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationInterruptedException(
        "Cancelled while awaiting permit", ex);
} finally {
    if (acquired) {
        permits.release();
    }
}
```

Đoạn trên là khối minh họa trong một method. `Semaphore` nên được quản lý cho phạm vi adapter/downstream, không tạo lại trên mỗi request. `performBlockingHttpRequest` vẫn cần HTTP cancellation/timeout riêng. Giữ permit quá lâu khi body chưa đóng sẽ làm giảm concurrency của dịch vụ.

## 12. Phân loại InterruptedException, InterruptedIOException và timeout

Không thể dựa vào tên exception chứa chữ “Interrupted” để kết luận người dùng đã hủy:

| Loại/quan sát | Nguồn có thể xuất hiện | Cách hiểu an toàn |
| --- | --- | --- |
| `InterruptedException` | `sleep`, `wait`, `Future.get`, `HttpClient.send` | Có tín hiệu interrupt khi đang chờ; nếu chuyển sang unchecked, khôi phục cờ |
| `CancellationException` | `Future.get` của task bị hủy, `CompletableFuture` cancel, code hợp tác | Tác vụ Java được đánh dấu canceled; I/O/side effect có thể chưa dừng |
| `TimeoutException` | `Future.get(timeout)` | Caller chờ quá thời hạn; **không khẳng định worker đã dừng** |
| `SocketTimeoutException` | Socket/transport read timeout | Là subclass của `InterruptedIOException` nhưng **không chứng minh Thread.interrupt() đã xảy ra** |
| `InterruptedIOException` | Một số đường I/O bị ngắt hoặc timeout | Phải xem subtype/cause và transport; không tự khôi phục cờ nếu không có căn cứ thread bị interrupt |
| `IOException: Connection reset` | Socket bị peer/proxy đóng | Có thể là stale reuse hoặc server crash; không chắc request chưa được xử lý |
| `WebClientRequestException` | WebClient lỗi request/transport | Không tự gán HTTP status khi không nhận được response |
| `HttpStatusCodeException` | Spring blocking client có HTTP status lỗi | Đây là **HTTP response**, không phải interruption |
| HTTP `408`/`429`/`503` | Server thực sự gửi status | Phân loại status/headers; không xem là `Thread.interrupt` |

**Điểm tinh tế:** `java.net.SocketTimeoutException` kế thừa `java.io.InterruptedIOException`. Vì vậy code như dưới đây là sai:

```java
catch (InterruptedIOException ex) {
    Thread.currentThread().interrupt();
    throw new OperationInterruptedException("User cancelled", ex);
}
```

Với một socket read timeout, đoạn này có thể **tự đặt cờ interrupted dù không ai yêu cầu hủy**, làm các thao tác sau thất bại bất ngờ. Phải phân loại `SocketTimeoutException` riêng và chỉ phục hồi cờ khi có cơ sở phù hợp với semantics của interrupt thực, không dựa đơn độc vào tên superclass.

## 13. Cancellation không bảo đảm server rollback

```mermaid
sequenceDiagram
    participant U as User / Scheduler
    participant C as Java client
    participant S as Payment server
    U->>C: Gửi POST /payments key=K
    C->>S: POST body và Idempotency-Key K
    S->>S: Commit thanh toán
    U->>C: Hủy vì chờ quá lâu
    C--xS: Client cancel/close socket
    Note over C: Không có response hoàn chỉnh
    Note over S: Thanh toán có thể đã commit
    C->>S: Đối soát theo K nếu API hỗ trợ
    S-->>C: Trạng thái giao dịch thực
```

Hủy tại client là thao tác **trên request/luồng mạng**, không phải lệnh hoàn tác một giao dịch đã commit ở server. Không tái tạo một POST mới với key khác chỉ vì caller báo timeout hoặc canceled.

### 13.1. Ma trận retry khi hủy hoặc timeout

| Tình huống | Có retry? | Điều kiện |
| --- | --- | --- |
| GET idempotent nhận reset tạm thời | Có thể | Backoff có giới hạn, còn deadline và quota |
| GET bị người dùng chủ động hủy | Thường **không** | Tôn trọng cancellation, không phát sinh yêu cầu mới |
| POST tạo đơn timeout sau gửi | Không mặc định | Idempotency key do server hỗ trợ hoặc đối soát |
| PUT cùng payload, có `If-Match` | Có thể theo contract | Không bỏ precondition khi nhận `412` |
| PATCH tăng số lượng/append | Không mặc định | Chống trùng hoặc phép toán idempotent |
| Upload từ stream chỉ đọc một lần | Không khi body không replayable | Tái tạo đúng bytes trước mọi attempt |
| TLS certificate/hostname lỗi | Không retry mù quáng | Sửa trust/config, không tắt TLS verification |
| HTTP `429` có `Retry-After` | Có thể khi cho phép | Parse header và tôn trọng deadline/rate limit |

**Một retry controller phải biết cả “tác vụ đã bị hủy?” và “yêu cầu có thể gửi lại an toàn?”**. Nếu interrupted flag đang được đặt, không nên gửi attempt tiếp theo chỉ để “tận dụng lượt retry còn lại”.

## 14. Shutdown ExecutorService có kiểm soát

`shutdown()` ngừng nhận task mới và để các task đã nộp tiếp tục theo chính sách executor. `shutdownNow()` cố interrupt các worker và trả về các tác vụ chưa bắt đầu, **không bảo đảm tất cả task đang chạy sẽ lập tức dừng**.

Ví dụ đặt trong một lớp quản lý resource của ứng dụng:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public static void stopExecutorGracefully(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                reportWorkersStillRunning();
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`reportWorkersStillRunning()` là hàm ghi nhận có kiểm soát của ứng dụng. Đoạn mã:

1. Ngừng nhận task mới.
2. Cho task hiện tại khoảng thời gian drain hợp lý.
3. Cố interrupt những task vẫn đang chạy.
4. Nếu chính **thread đang shutdown** bị interrupt, không nuốt tín hiệu: gửi `shutdownNow()` rồi đặt lại cờ.

**Không** gọi shutdown một executor dùng chung mà bạn không sở hữu. Khi đóng ứng dụng, phải phối hợp thứ tự: dừng ingress/scheduler, drain công việc, cancel/close HTTP calls, đóng connection pool và executor theo ownership. Không đóng pool trước khi worker còn cần ghi/đọc response, trừ khi chính sách buộc fail-fast.

### 14.1. Có cần xóa cờ interrupted trước khi trả thread về pool không?

Không viết `Thread.interrupted()` trong `finally` chỉ để “làm sạch cho task sau”. Đây là hành vi âm thầm **xóa yêu cầu hủy**. Giữ trách nhiệm ở tầng điều phối worker/executor, dùng contract của framework và đóng worker theo lifecycle. Nếu có API mà code *cố ý* tiêu thụ interruption và tiếp tục, phải ghi rõ lý do và bảo đảm không phá shutdown policy.

## 15. Kiểm thử interruption và cleanup bằng JUnit 5

Một test tốt phải xác minh **tín hiệu đã được nhận**, **cờ được khôi phục ở chỗ chuyển exception** và **tài nguyên được dọn**, không chỉ assert một exception bất kỳ.

### 15.1. Test cờ interrupted ở worker

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class InterruptedTaskTest {
    @Test
    void restoresFlagAndExecutesFinallyWhenInterrupted()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch cleaned = new CountDownLatch(1);
        CountDownLatch neverReleased = new CountDownLatch(1);
        CompletableFuture<Boolean> flagObserved =
            new CompletableFuture<>();

        try {
            Future<?> task = worker.submit(() -> {
                try {
                    entered.countDown();
                    neverReleased.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    flagObserved.complete(
                        Thread.currentThread().isInterrupted());
                } finally {
                    cleaned.countDown();
                }
            });

            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(flagObserved.get(2, TimeUnit.SECONDS));
            assertTrue(cleaned.await(2, TimeUnit.SECONDS));
        } finally {
            worker.shutdownNow();
        }
    }
}
```

Test dùng `CompletableFuture<Boolean>` **chỉ để quan sát cờ của worker**. `Future` của task đã bị cancel nên không thể gọi `task.get()` để lấy kết quả boolean từ nó. `CountDownLatch cleaned` xác nhận `finally` chạy; timeout hữu hạn giúp test không treo vô hạn khi có bug.

### 15.2. Test cancellation khi task còn trong hàng đợi

Một test khác sử dụng executor một worker:

1. Worker thứ nhất chờ một `CountDownLatch` để giữ slot.
2. Submit task thứ hai (task có nhiệm vụ gửi HTTP request).
3. `Future.cancel(true)` task thứ hai **trước khi slot trống**.
4. Mở latch của worker thứ nhất; chờ executor drain.
5. Assert task thứ hai **không gửi HTTP request** và không thực hiện side effect trong ứng dụng.

Như vậy tránh nhầm giữa cancellation của task **chưa chạy** và nỗ lực cắt ngang I/O của task **đã chạy**. Đừng assert những điều mà `Future.cancel` không bảo đảm, như “server chắc chắn không nhận request” khi task đã vượt qua bước gửi.

### 15.3. Test HTTP thật bằng MockWebServer hoặc proxy lỗi

Để kiểm tra hủy một network call thật, dùng MockWebServer/WireMock hoặc HTTP proxy kiểm soát socket:

- Enqueue một response cố ý chậm hoặc không trả response, **đồng thời** cấu hình HTTP call timeout hữu hạn.
- Chạy request GET trên bounded worker pool, kích hoạt timeout/cancellation từ caller.
- Assert caller thoát trong deadline được cho phép, HTTP `Call` nhận cancellation hoặc transport báo lỗi rõ; không rò response/worker.
- Thực hiện request GET mới sau khi hủy để kiểm tra HTTP client/pool vẫn dùng được.
- Thử reset connection **sau khi server nhận POST**; không tự retry POST nếu thiếu idempotency key.
- Thử timeout ở các giai đoạn khác nhau: chờ executor queue, chờ connection pool, connect/TLS, chờ headers, đọc body.

**Đừng chỉ mock `Future.get` ném `TimeoutException`** rồi kết luận socket đã đóng: mock chỉ kiểm tra code catch, không chứng minh I/O transport. Tương tự, HTTP stub trên loopback không tự kiểm chứng mọi tình huống proxy/TLS/packet loss của production.

### 15.4. Ma trận test cần có

| Tình huống | Kỳ vọng |
| --- | --- |
| `sleep` bị interrupt | Bắt `InterruptedException`, khôi phục cờ nếu đổi sang unchecked và thoát |
| `BlockingQueue.take` bị interrupt | Không giữ item/permit bất hợp lý; dừng worker |
| `Future.get(timeout)` timeout | Caller thoát; nếu muốn dừng I/O phải hủy Call riêng |
| `Future.cancel(true)` task đang queue | Task không chạy khi bị hủy trước khi bắt đầu |
| `Future.cancel(true)` task đang I/O | Không giả định socket lập tức đóng; cần timeout/cancel handle |
| `CompletableFuture.cancel(true)` | Future canceled nhưng supplier blocking có thể vẫn chạy |
| InterruptedException chuyển thành RuntimeException | Cờ `isInterrupted()` vẫn true ở thread bắt/chuyển |
| `SocketTimeoutException` | Không tự gắn nhãn user cancellation hoặc đặt cờ sai |
| `OkHttp Call.cancel()` | Chỉ một Call bị hủy; những Call khác không bị hủy theo |
| JDK `HttpClient.send` bị interrupt | Caller giữ tín hiệu và không retry mù quáng |
| POST timeout sau server commit | Không báo “chắc chắn chưa tạo”; đối soát theo key |
| Response về cùng lúc cancel | Completion một lần, response được đóng |
| Callback sau khi future đã canceled | Không ghi đè state/ghi dữ liệu quá hạn, cleanup vẫn chạy |
| Shutdown trong lúc HTTP call chạy | Ngừng nhận mới, drain rồi hủy đúng ownership |
| Executor queue đầy | Từ chối/throttle, không tích lũy vô hạn |
| HTTP status `503` thật | Phân biệt với `IOException` không có response |

## 16. Quan sát, phân loại lỗi và bảo mật

Một bản ghi đã chuẩn hóa cho cancellation:

```text
partner=partner-orders
method=GET
route=/v1/orders/{id}
outcome=cancelled
cancel_reason=caller_interrupted
deadline_remaining_ms=0
http_status=absent
worker_cancel_requested=true
transport_cancel_requested=true
trace_id=<trace-id>
```

Các trường chỉ được ghi khi **thực sự quan sát hoặc phát tín hiệu tương ứng**; không được suy ra `transport_cancel_completed=true` nếu chỉ vừa gọi `cancel()`. Nếu nhận HTTP `503` trước khi hủy, giữ status thật. Nếu là `SocketTimeoutException` mà không có tín hiệu interrupt, dùng `outcome=timeout` thay vì `caller_interrupted`.

### 16.1. Ba loại kết quả khác nhau

| Outcome | Ý nghĩa kỹ thuật | Điều cần cẩn thận |
| --- | --- | --- |
| `completed` | Client nhận/đọc thành công theo contract | Vẫn cần DTO validation |
| `timed_out` | Deadline chờ đã vượt | Worker có thể vẫn đang chạy; server có thể đã xử lý |
| `cancelled` | Caller/task gửi tín hiệu dừng | Không chứng minh rollback hoặc transport cleanup hoàn tất |
| `failed_http` | Có HTTP response lỗi `4xx`/`5xx` | Giữ status/headers, không gán thành I/O timeout |
| `failed_transport` | DNS, connect, TLS, reset, I/O error | Không tạo HTTP status giả |
| `unknown_remote_outcome` | Đã gửi request có side effect, không có response quyết định | Đối soát trước retry |

Không log `Authorization`, cookie, client secret, payload thanh toán, request URL có token/query nhạy cảm hoặc raw response body khi điều tra cancellation. Dùng route template, trace ID và thông tin giai đoạn an toàn. Interruption của một worker đang phục vụ nhiều tenant không được làm rò trạng thái request khác qua static/shared fields.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| `catch (InterruptedException) { }` | Nuốt tín hiệu shutdown | Truyền exception lên hoặc khôi phục cờ rồi thoát |
| Dùng `Thread.interrupted()` để kiểm tra trong vòng lặp | Đọc **và xóa** cờ | Dùng `isInterrupted()` |
| Restore flag nhưng tiếp tục retry HTTP | Phá hủy semantics hủy, có thể tạo request mới | Sau restore phải kết thúc/propagate |
| `Future.cancel(true)` được xem là socket đã đóng | Worker có thể còn đang block | Cấu hình HTTP timeout và cancel handle riêng |
| Dùng `CompletableFuture.cancel(true)` để interrupt supplier | Supplier có thể không bị interrupt | Gắn explicit HTTP cancellation |
| Dùng `Future.get(timeout)` thay connect/read timeout | Caller ngừng đợi nhưng I/O tiếp diễn | Kết hợp layered timeouts |
| Coi mọi `InterruptedIOException` là user cancel | `SocketTimeoutException` bị phân loại sai | Xem subtype/cause và trạng thái interrupt thật |
| Tạo thread/executor mới cho mỗi HTTP request | Thread leak, uncontrolled load | Shared bounded executor và lifecycle |
| Task chưa nhận permit nhưng vẫn `release()` | Concurrency vượt giới hạn | Chỉ release nếu acquire thành công |
| Callback hoặc late response không đóng body | Connection leak và memory tăng | `try-with-resources`, cleanup độc lập caller |
| Dùng `shutdownNow()` như “kill thread” | Nhiều task vẫn có thể tiếp tục | Cooperative stop, network timeout, drain |
| Hủy GET vì người dùng bỏ màn hình nhưng vẫn retry | Tạo traffic vô ích | Tôn trọng cancellation và deadline |
| Retry POST sau timeout/hủy | Có thể tạo giao dịch trùng | Idempotency key/đối soát |
| Chuyển mọi lỗi thành `null`/`Mono.empty()` | Che giấu lỗi network thành không có dữ liệu | Typed outcome và error classification |
| Log raw token/body khi bị ngắt | Rò thông tin nhạy cảm | Chỉ log metadata an toàn |

## 18. Tình huống thực hành

**Tình huống 1.** Tác vụ Java đang gọi `Thread.sleep` để backoff. Scheduler gọi `cancel(true)`; catch block chỉ log rồi tiếp tục thử GET. Lỗi ở đâu?

**Đáp án:** `InterruptedException` đã được bắt nhưng tín hiệu dừng bị nuốt; sau catch task vẫn tạo thêm request. Cần khôi phục cờ nếu chuyển sang unchecked, hoặc truyền `InterruptedException` lên, và dừng vòng retry ngay.

**Tình huống 2.** `Future.get(500, MILLISECONDS)` ném `TimeoutException` nhưng CPU/network của worker vẫn cao. Đây có phải bug của `Future.get`?

**Đáp án:** Không. `get` chỉ giới hạn thời gian caller chờ. Cần `cancel(true)` và cơ chế HTTP cancellation/timeout thực sự; đo thời gian worker rời I/O và cleanup.

**Tình huống 3.** `CompletableFuture.supplyAsync(...)` chạy một request blocking. Caller `cancel(true)` rồi thấy `isCancelled() == true`. Có chắc request đã dừng?

**Đáp án:** Không. CompletableFuture có thể hoàn tất cancelled mà supplier vẫn thực thi. Cần giữ handle tới Call/subscription hoặc dùng transport timeout hữu hạn.

**Tình huống 4.** Catch `SocketTimeoutException`, code tự gọi `Thread.currentThread().interrupt()` vì exception là subclass của `InterruptedIOException`. Có gì sai?

**Đáp án:** Socket timeout không chứng minh thread đã nhận interrupt. Đặt cờ như vậy tạo tín hiệu giả, có thể làm task sau thất bại hoặc job shutdown không mong muốn.

**Tình huống 5.** Service gọi `POST /payments`, server commit thành công nhưng response bị mất. Caller quá deadline, cancel Future rồi retry với một idempotency key mới. Rủi ro?

**Đáp án:** Thanh toán trùng. Trạng thái server chưa xác định sau timeout/hủy, phải tra cứu/đối soát hoặc retry đúng **cùng key** nếu contract server cho phép.

**Tình huống 6.** App shutdown, `shutdownNow()` được gọi nhưng hai thread vẫn đang đọc socket. Có phải JVM không tôn trọng interrupt?

**Đáp án:** Chưa thể kết luận. Nhiều blocking I/O phụ thuộc transport và không thoát ngay khi interrupt. Cấu hình network timeout hữu hạn, gọi cancel handle cho request còn chạy và kiểm tra cleanup; `shutdownNow` là best effort.

**Tình huống 7.** Một worker bị interrupt trong lúc chờ `Semaphore.acquire()`; `finally` vẫn luôn gọi `permits.release()`. Hậu quả?

**Đáp án:** Nếu chưa acquire được, release thừa sẽ làm concurrency thực tế vượt giới hạn. Giữ biến `acquired`, chỉ release khi thực sự sở hữu permit.

## 19. Checklist trước khi đưa vào production

### Thread và cancellation

- [ ] Mọi `InterruptedException` có đường xử lý rõ: propagate hoặc khôi phục cờ rồi **dừng**.
- [ ] Không gọi `Thread.interrupted()` khi chỉ muốn quan sát trạng thái.
- [ ] `Future.get(timeout)` được hiểu là timeout chờ, không phải bảo đảm dừng network I/O.
- [ ] Nếu cần hủy HTTP, có API cancel/abort của transport hoặc timeout hữu hạn, không chỉ interrupt worker.
- [ ] `CompletableFuture.cancel(true)` không được xem như bảo đảm interrupt supplier.
- [ ] Shared executor có giới hạn thread/queue, rejection policy, shutdown theo owner.
- [ ] Response body, stream, semaphore permit và subscription được dọn trên mọi nhánh, kể cả timeout và late response.

### HTTP, nghiệp vụ và kiểm thử

- [ ] Timeout được phân tách: queue/acquire, connect, response/read, overall deadline và retry backoff.
- [ ] Không retry khi interrupted/cancelled; retry khác chỉ khi đủ ngữ nghĩa idempotency và còn deadline.
- [ ] Có idempotency key/đối soát cho POST/PATCH có side effect khi response bị mất.
- [ ] Phân biệt `InterruptedException`, `CancellationException`, `SocketTimeoutException`, HTTP status và transport error.
- [ ] Test interruption thật trên thread bằng latch; assert cờ và `finally`.
- [ ] Test cancellation task queued và task đang I/O; không khẳng định socket dừng chỉ vì Future cancelled.
- [ ] Có HTTP stub/fault injection cho slow response, reset giữa body, shutdown và concurrent cancel/complete.
- [ ] Metric/log chỉ phản ánh sự kiện quan sát được, không chứa token, cookie, URL nhạy cảm hoặc raw payload.

**Ghi nhớ:** `Thread.interrupt()` là **tín hiệu hợp tác**, `InterruptedException` thường làm **cờ bị xóa** khi được ném, và `Future.cancel(true)` chỉ là một **nỗ lực** dừng task. Khi không truyền checked exception lên, hãy **khôi phục interrupted status và thoát**; khi phải dừng HTTP blocking, kết hợp **cancellation của transport, timeout hữu hạn, cleanup và bounded executor**. Dừng request phía client **không bảo đảm** server chưa xử lý nghiệp vụ, vì vậy retry sau timeout/hủy phải dựa trên idempotency và đối soát.
