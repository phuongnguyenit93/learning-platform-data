# Ngăn lời gọi đã hết deadline tiếp tục giữ connection hoặc thread

## 1. Vấn đề: caller đã timeout nhưng tài nguyên vẫn bị chiếm

Ứng dụng Đặt hàng gọi API Tồn kho. Sau hai giây, lớp service trả lỗi `InventoryTimeout` để không vượt SLA. Tuy nhiên, thread đang đọc HTTP response có thể vẫn chờ đến 30 giây, hoặc connection được giữ bởi một response body chưa đóng. Khi lưu lượng cao, những lời gọi **đã hết hạn với nghiệp vụ** vẫn tích tụ trong hệ thống:

- Thread pool của ứng dụng bị chiếm dù người dùng đã nhận thông báo timeout.
- Pool HTTP có nhiều connection `leased`, ít connection `available` và hàng đợi `pending` tăng.
- Retry ở lớp ngoài tạo request mới trong lúc attempt cũ vẫn chạy.
- Subscription hoặc callback không còn consumer nhưng vẫn tiếp tục xử lý, parse body hay ghi database.
- Ở phía server, giao dịch có thể đã được xử lý dù phía client đã từ bỏ kết quả.

**Deadline** là thời điểm/giới hạn mà sau đó kết quả không còn hữu ích cho một operation. **Cancellation** là yêu cầu dừng phần việc chưa cần thiết. **Resource release** là việc trả/đóng connection, response body, buffer, task và thread. Ba việc này liên quan nhưng **không tự động đồng nghĩa**.

Trong chương **Timeout và hủy** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, bài học này tập trung vào **ngăn lời gọi đã hết deadline tiếp tục giữ connection hoặc thread**. Kiến thức đặt trong bối cảnh HTTP client tin cậy: URI, header, phương thức, xác thực, timeout/retry, quản lý kết nối, phản hồi, quan sát và kiểm thử mạng bất thường bằng JDK HttpClient, Spring RestClient/WebClient và các HTTP stack liên quan.

Sau bài học, bạn có thể:

1. Phân biệt timeout của **người chờ**, deadline của **logical operation** và cơ chế hủy thực sự của **HTTP transport**.
2. Truyền ngân sách thời gian còn lại qua nhiều API call, retry, queue và bước xử lý body.
3. Chủ động dừng hoặc giới hạn công việc còn lại trong **JDK HttpClient, OkHttp, Apache HttpClient 5, Spring RestClient và WebClient**.
4. Thu hồi response body, connection lease, Reactive Streams subscription và tài nguyên executor trên cả success/error/cancel.
5. Xử lý race giữa timeout, response đến muộn, retry và kết quả ghi có side effect.
6. Kiểm chứng bằng test rằng **không còn task/socket/connection bị giữ vô ích**, thay vì chỉ assert một exception timeout.

> **Phạm vi kỹ thuật:** Mã minh họa sử dụng Java 17+, các phiên bản JDK HttpClient hiện đại, OkHttp 4.x/5.x theo API cốt lõi, Apache HttpClient 5 Classic và Spring Framework 6.x/WebClient với Reactor Netty. Các API hủy và khả năng dừng I/O là **best effort**, tùy stack/JDK/version. Không suy diễn hành vi của một library sang library khác hoặc coi một timeout wrapper là bảo đảm server đã dừng xử lý.

## 2. Ba lớp “đã hết giờ” khác nhau

| Khái niệm | Câu hỏi chính | Điều nó **không tự làm** |
| --- | --- | --- |
| **Timeout khi chờ kết quả** | Thread/future của caller đợi tối đa bao lâu? | Bảo đảm request nền đã bị dừng |
| **Deadline của operation** | Sau thời điểm nào kết quả không còn được chấp nhận? | Tự đóng response hoặc pool connection |
| **Cancellation/abort ở transport** | Có yêu cầu HTTP stack dừng I/O và giải phóng tài nguyên không? | Cam kết server chưa nhận hoặc chưa commit request |
| **Resource release** | Stream/body/socket/lease/buffer/task có được đóng hoặc hoàn trả không? | Tự quyết định idempotency hay kết quả nghiệp vụ |

Ví dụ với `Future.get(2, SECONDS)`:

```java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Caller ngừng chờ.
    // Future/task HTTP phía sau KHÔNG mặc nhiên đã bị hủy.
    throw new InventoryTimeoutException(timeout);
}
```

Code trên **chỉ giới hạn thời gian của `get`**. Nếu không hủy task, không có transport timeout hoặc không đóng response, network request có thể tiếp tục. Ngay cả `future.cancel(true)` cũng chủ yếu **gửi yêu cầu interrupt/cancel**; nó không bảo đảm một API I/O bất kỳ tuân theo ngay lập tức.

**Mục tiêu đúng:** khi kết quả không còn được chấp nhận, hệ thống phải ngừng phát sinh công việc mới, yêu cầu ngừng công việc đang diễn ra theo cơ chế thực tế của transport, và có bằng chứng tài nguyên được trả trong giới hạn hợp lý.

## 3. Vòng đời một request: thất bại cần đi đến cleanup

```mermaid
flowchart TD
    A["Operation bắt đầu: deadline + request ID"] --> B["Đợi pool / DNS / connect / TLS"]
    B --> C["Gửi request và đọc response"]
    C --> D{"Response xong trước deadline?"}
    D -->|Có| E["Decode + validate + commit kết quả"]
    D -->|Không| F["Deadline hết: báo cancel/abort"]
    E --> G["Consume hoặc close response"]
    F --> H["Ngừng retry / downstream processing"]
    H --> G
    G --> I["Release pool lease, stream, buffer và task"]
    I --> J["Operation kết thúc; đo outcome"]
```

Trong thực tế, timeout có thể xuất hiện **ngay lúc chờ pool**, trước khi mở TCP connection, hoặc **sau khi đã nhận status 200** nhưng đang đọc body. Hai trạng thái đó có nguyên nhân và chi phí khác nhau. Đừng chỉ log `HTTP 200` ở response headers rồi kết luận operation thành công khi payload chưa giải mã xong.

### 3.1. Các trạng thái nên quan sát

Một operation có thể có những trạng thái:

```text
NEW -> QUEUED -> ACQUIRING -> CONNECTING -> SENDING
                              -> READING -> DECODING
                              -> COMPLETED
                        \----> FAILED
                        \----> CANCEL_REQUESTED -> TERMINATED
```

Đây là **state model minh họa**, không phải API tiêu chuẩn của HTTP client. `CANCEL_REQUESTED` khác `TERMINATED`: vừa gửi tín hiệu hủy nhưng callback/network task có thể chưa dừng, còn việc đóng connection có thể xảy ra sau đó.

## 4. Deadline tổng khác timeout của từng pha

Một HTTP request có thể dùng:

- `connectionRequestTimeout` / `pendingAcquireTimeout` để giới hạn chờ pool.
- DNS query timeout nếu resolver/transport hỗ trợ.
- TCP connect timeout và TLS handshake timeout cho connection mới.
- Write/read/response timeout để tránh chờ I/O quá lâu.
- **Overall deadline** cho toàn operation, bao gồm queue, retry, backoff và xử lý kết quả.

Ví dụ ngân sách ban đầu là **1.500 ms**:

| Giai đoạn | Thời gian thực đã dùng | Ngân sách còn lại |
| --- | ---: | ---: |
| Bắt đầu operation | 0 ms | 1.500 ms |
| Chờ pool | 200 ms | 1.300 ms |
| DNS + TCP + TLS | 330 ms | 970 ms |
| Server trả headers | 450 ms | 520 ms |
| Đọc body/giải mã | 300 ms | 220 ms |
| Logic downstream | Phải xong trong 220 ms | Không được tự reset 1.500 ms |

**Tổng timeout không phải phép cộng ngây thơ của các timeout riêng.** Có pha bị bỏ qua khi reuse connection, có pha lặp qua nhiều IP hoặc redirect, có retry tạo attempt mới. Deadline tổng phải được mang theo cùng **logical operation**, không tái khởi tạo khi một hàm nội bộ được gọi lại.

## 5. Dùng đồng hồ đơn điệu để tính thời gian còn lại

Một deadline trong tiến trình Java nên tính elapsed bằng **`System.nanoTime()`**, không phụ thuộc việc đồng hồ hệ thống được đồng bộ NTP hoặc người quản trị chỉnh giờ.

```java
import java.time.Duration;

public final class Deadline {
    private final long startedNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "Deadline budget phải dương");
        }
        this.startedNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedNanos;
        long left = budgetNanos - Math.max(0L, elapsed);
        return Duration.ofNanos(Math.max(0L, left));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

Đây là mẫu nhỏ dành cho **ngân sách ngắn, dương**, không phục vụ duration cực lớn có thể làm `toNanos()` tràn số. `nanoTime()` chỉ nên dùng cho elapsed/deadline trong **cùng tiến trình**, không đem timestamp nanoTime gửi qua HTTP để tiến trình khác so sánh.

Sử dụng:

```java
Deadline deadline = Deadline.after(
        Duration.ofMillis(1_500));

// Sau khi queue hoặc một service khác đã tiêu thời gian:
Duration remaining = deadline.remaining();
if (remaining.isZero()) {
    throw new IllegalStateException(
            "Operation đã hết deadline, không tạo HTTP call mới");
}
```

### 5.1. Deadline phân tán cần quy ước rõ

Khi truyền ngân sách qua nhiều dịch vụ, có thể dùng một header do hệ thống quy định, như `X-Request-Timeout-Ms` hoặc `X-Request-Deadline`. **Đây không phải header timeout HTTP chuẩn phổ quát**; downstream chỉ nên chấp nhận theo giao ước, giới hạn giá trị và kiểm soát caller.

Nếu gửi absolute timestamp (UTC), cần tính đến clock skew giữa các máy. Nếu gửi duration còn lại, phải khấu trừ thời gian network/queue. Với hai cách, upstream phải áp **mức trần deadline nội bộ** để tránh một client không tin cậy yêu cầu giữ connection vô hạn.

## 6. Điểm chặn công việc trước khi bắt đầu

Hủy công việc đang chạy rất quan trọng, nhưng **rẻ hơn nữa là không khởi động công việc đã hết hạn**:

```java
Duration left = deadline.remaining();
if (left.isZero()) {
    return Mono.error(new TimeoutException(
            "Không còn budget để gọi Inventory"));
}
return inventoryApiCall(left);
```

`inventoryApiCall(left)` ở đây là API **minh họa** trả `Mono<?>`; phải được định nghĩa ở adapter của ứng dụng. Trong một reactive pipeline, tính `remaining()` nên được thực hiện **khi subscription/attempt thực sự bắt đầu**, không quá sớm lúc xây publisher để tránh dùng ngân sách đã cũ.

Những điểm nên kiểm tra deadline:

1. Trước khi đưa task vào executor queue.
2. Trước khi acquire connection hoặc tạo HTTP request mới.
3. Trước mỗi retry sau backoff.
4. Trước khi khởi động downstream call thứ hai của workflow.
5. Trước khi parse hoặc xử lý một payload lớn khi kết quả không còn hữu ích.
6. Trước khi commit kết quả vào cache/application state, đặc biệt khi response đến muộn.

**Cẩn trọng với bước 6:** không phải mọi commit đều có thể bị hủy vì deadline caller. Với giao dịch ghi quan trọng, cần state machine và đối soát; không đơn giản rollback một thao tác backend đã thực hiện.

## 7. Những kiểu “rò” tài nguyên sau timeout

| Kiểu lỗi | Biểu hiện | Cơ chế ngăn chặn |
| --- | --- | --- |
| **Zombie blocking task** | `Future.get` timeout nhưng worker vẫn kẹt trong `read()` | Timeout transport + cancel/close có hỗ trợ + executor giới hạn |
| **Pool lease bị giữ** | HTTP response chưa đóng; `leased` tăng | Consume/close response trên mọi nhánh |
| **Callback muộn** | Caller bỏ request nhưng callback vẫn parse/cập nhật state | Cancellation state, chống race, callback idempotent |
| **Retry amplification** | Retry attempt mới trong lúc attempt cũ chưa dừng | Deadline chung, attempt budget, abort previous attempt khi phù hợp |
| **Unbounded executor queue** | Caller timeout nhưng task vẫn xếp hàng | Bounded queue, reject rõ ràng, cancel queued tasks |
| **Reactive work chưa hủy** | Pipeline sống dù client downstream đã rời | Propagate cancellation, không subscribe fire-and-forget |
| **Leak DataBuffer** | Direct memory tăng dù request đã timeout | Release/consume DataBuffer đúng API |
| **Streaming không có điểm dừng** | SSE/download giữ connection lâu dài | Deadline streaming, max bytes/items, cancellation policy |

Quan sát lỗi chỉ qua số exception là không đủ. Một system có thể có tỷ lệ timeout thấp nhưng lượng **connection leased** và thread blocked tăng vì response body bị bỏ quên.

## 8. Sự khác nhau giữa interrupt, cancel và close

Trong Java:

- **`Thread.interrupt()`** đặt cờ ngắt và tác động tới những blocking API hỗ trợ interruption; nhiều tác vụ I/O không bảo đảm lập tức dừng.
- **`Future.cancel(true)`** yêu cầu cancel và có thể interrupt worker; kết quả thực phụ thuộc code worker và API đang chờ.
- **`CompletableFuture.cancel(...)`** thay đổi completion state; mức độ ảnh hưởng tới network I/O phụ thuộc loại future và implementation tạo nó.
- **HTTP transport cancellation** (ví dụ `OkHttp Call.cancel()` hoặc cancel future `sendAsync` được JDK hỗ trợ) có thể cố ngừng request thật.
- **`close()` response/body/socket** giải phóng tài nguyên theo API; một connection đang lỗi có thể bị đóng thay vì trả về pool để reuse.

```text
Caller không cần kết quả nữa
    |
    +--> ngừng nhận kết quả / hoàn tất future lỗi
    |
    +--> yêu cầu cancel transport hoặc subscription
    |
    +--> trả/đóng response body và buffers
    |
    +--> không tạo retry/side effect mới
    |
    +--> quan sát trạng thái resource thực tế
```

**Không gộp “future đã completed exceptionally” với “worker đã kết thúc”.** Một future có thể báo timeout ngay trong lúc một socket hoặc thread vẫn còn chạy phía dưới.

## 9. Anti-pattern: đặt Future.get(timeout) quanh RestTemplate

Ví dụ nguy hiểm:

```java
ExecutorService executor = Executors.newFixedThreadPool(10);
Future<Stock> future = executor.submit(
        () -> restTemplate.getForObject(
                "https://inventory.example.com/v1/stocks/SKU-42",
                Stock.class));

try {
    return future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException error) {
    // SAI: bỏ future mà không kiểm soát HTTP call nền.
    throw new InventoryTimeoutException(error);
}
```

Khi `get` hết 500 ms, task đang `getForObject` **có thể vẫn chờ connect, read timeout hoặc response**; 10 worker dần bị chiếm. Nếu request đầu tiên treo 30 giây, caller chỉ chờ nửa giây nhưng executor vẫn có thể kẹt 30 giây.

Thêm `future.cancel(true)` là một cải tiến ở cấp task **nhưng không phải lời giải đầy đủ**. Nếu I/O implementation không dừng khi interrupt, thread và connection vẫn bị giữ. Cần ưu tiên:

1. Timeout được áp tại **transport thật** (connect, read/response, pool lease, TLS khi có).
2. Deadline tổng cho logic điều phối và retry.
3. Cơ chế cancellation/abort được transport hỗ trợ.
4. Executor/pool có giới hạn và không dùng task queue vô hạn.
5. Đóng/tiêu thụ response body và thống kê tài nguyên sau hủy.

### 9.1. Vì sao `ExecutorService.shutdownNow()` không giải quyết từng request?

`shutdownNow()` có thể interrupt các worker trong executor dùng chung, ảnh hưởng mọi request còn hợp lệ. Nó cũng không bảo đảm mọi blocking I/O dừng. **Không shutdown cả executor vì timeout của một request**; quản lý cancel theo **từng operation**, còn executor shutdown chỉ ở lifecycle ứng dụng.

## 10. JDK HttpClient: deadline của request và cancel sendAsync

JDK `java.net.http.HttpClient` cung cấp `HttpRequest.Builder.timeout(...)` và API `sendAsync(...)` trả `CompletableFuture`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

Deadline deadline = Deadline.after(
        Duration.ofSeconds(5));

Duration left = deadline.remaining();
if (left.isZero()) {
    throw new IllegalStateException("Deadline đã hết");
}

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(left)
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
```

**Không tạo một `HttpClient` mới cho mỗi request**. HTTP client nên được tái sử dụng theo lifecycle phù hợp, để connection reuse và hệ thống không mất thời gian DNS/TCP/TLS liên tục.

Với những JDK hiện đại, future của `sendAsync` hỗ trợ yêu cầu cancel theo cơ chế của HTTP implementation. Tuy nhiên, cancel là **best effort**: nó có thể hủy trao đổi đang chạy và đóng stream/connection, nhưng không cam kết server chưa nhận request hoặc socket được thu hồi đồng bộ ngay trong callback.

### 10.1. Đừng dùng orTimeout làm phương pháp cancel duy nhất

```java
CompletableFuture<HttpResponse<String>> response =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

response.orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` làm future hoàn tất lỗi sau thời gian chỉ định; **không phải một hợp đồng phổ quát để hủy HTTP exchange nền**. Nếu muốn dừng transport, dùng timeout gốc của request và thực hiện cancel qua API của future/request/HTTP implementation tương ứng.

Khi cần phân biệt lỗi `HttpTimeoutException`, `HttpConnectTimeoutException`, lỗi TLS và cancel do ứng dụng yêu cầu, hãy quan sát **cause chain** và state của operation. Không đặt mọi trường hợp thành HTTP status `504` khi chưa nhận response.

### 10.2. Cancel bằng chính future của sendAsync

```java
CompletableFuture<HttpResponse<String>> exchange =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

// Khi caller thực sự không còn cần kết quả:
boolean cancellationRequested = exchange.cancel(true);
```

Giá trị trả về của `cancel` liên quan việc future có được chuyển sang trạng thái canceled hay không, **không phải biên nhận server đã dừng**. Không ghi metric `connectionReleased=true` chỉ vì `cancel(true)` trả `true`.

### 10.3. Deadline không chỉ nằm trong HttpRequest

Nếu operation đã dùng 1 giây chờ trong queue trước khi gọi `sendAsync`, timeout request 5 giây mới được tạo lúc đó có thể khiến tổng workflow dùng gần 6 giây. Vì vậy **truyền `deadline.remaining()` vào request** và chặn attempt mới khi ngân sách hết, thay vì dùng lại cùng `Duration.ofSeconds(5)` cho mọi attempt.

## 11. JDK HttpClient: BodyHandlers quyết định khi nào body thật sự kết thúc

Hai body handler có ý nghĩa lifecycle khác nhau:

- `BodyHandlers.ofString()` thông thường thu thập body để tạo `String` trước khi future trả `HttpResponse<String>` hoàn chỉnh.
- `BodyHandlers.ofInputStream()` có thể trả response chứa **stream chưa được tiêu thụ hết**. Caller phải đọc hoặc đóng stream đúng cách; chỉ thấy future hoàn thành không có nghĩa connection đã trở lại pool.

```java
import java.io.InputStream;
import java.net.http.HttpResponse;

CompletableFuture<HttpResponse<InputStream>> responseFuture =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofInputStream());

responseFuture.thenAccept(response -> {
    try (InputStream body = response.body()) {
        // Chỉ xử lý body trong phạm vi còn hợp lệ.
        // Với file lớn cần giới hạn số byte và deadline riêng.
        byte[] firstBytes = body.readNBytes(1024);
        processPreview(firstBytes); // Hàm ứng dụng minh họa.
    } catch (Exception error) {
        reportDownloadFailure(error); // Hàm ứng dụng minh họa.
    }
});
```

**Đây là ví dụ lifecycle, không phải chiến lược tải file hoàn chỉnh.** `processPreview` và `reportDownloadFailure` là hàm ứng dụng cần định nghĩa. Nếu chỉ cần 1 KiB đầu rồi đóng stream sớm, connection có thể không tái sử dụng được; nhưng **việc giải phóng tài nguyên quan trọng hơn giữ một connection đã không còn cần dữ liệu**.

### 11.1. Race: future bị cancel rồi response vẫn đến?

Các sự kiện timeout, response headers, body streaming và cancellation có thể xảy ra sát nhau. Với body handler trả stream:

1. Không sử dụng kết quả sau khi deadline hết nếu nghiệp vụ không cho phép.
2. Đóng body nếu code thực sự nhận được stream mà không cần tiêu thụ tiếp.
3. Đừng phụ thuộc chỉ vào `whenComplete` của một future đã canceled để lấy lại response không còn được chuyển giao qua future.
4. Có test chứng minh transport của phiên bản JDK đang chạy giải phóng connection/task sau cancel.

**Chú ý:** việc đóng `InputStream` có thể ảnh hưởng reuse/connection, nhưng không tạo nguy cơ leak chỉ để tối ưu reuse. Với response body lớn và nhiều lần gọi, đây là khác biệt sống còn giữa pool ổn định và pool cạn.

## 12. OkHttp: callTimeout và Call.cancel() là hai tầng hỗ trợ nhau

OkHttp cho phép cấu hình:

- `connectTimeout`, `readTimeout`, `writeTimeout` cho các pha I/O;
- `callTimeout` cho khoảng thời gian của **toàn bộ HTTP call** theo semantics OkHttp, bao gồm DNS, connect, ghi/đọc và các redirect/retry do OkHttp thực hiện;
- `Call.cancel()` để yêu cầu hủy một call đang chạy/đang chờ trong dispatcher.

Ví dụ:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(3, TimeUnit.SECONDS)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();

Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stocks/SKU-42")
        .get()
        .build();

okhttp3.Call call = client.newCall(request);

try (Response response = call.execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
                "Inventory HTTP " + response.code());
    }
    String content = response.body() == null
            ? ""
            : response.body().string();
    // Validate content trước khi dùng cho nghiệp vụ.
}
```

**`try (Response response = ...)`** đóng response body theo contract OkHttp, dù status là 2xx hay lỗi. Không giữ `ResponseBody` mở để xử lý ở thread khác sau khi request đã hết hạn.

### 12.1. callTimeout khác readTimeout

`readTimeout(3s)` chủ yếu giới hạn chờ từng thao tác đọc dữ liệu theo policy OkHttp; server gửi từng byte đúng hạn có thể khiến **tổng tải** kéo dài hơn ba giây. `callTimeout(5s)` tạo giới hạn rộng hơn cho toàn call, gồm nhiều pha, redirect/retry nội bộ.

Tuy vậy, **callTimeout của một OkHttp Call không tự bao trùm thời gian workflow dùng trước khi tạo/enqueue call**, như chờ trong hàng đợi application, xử lý database trước đó hoặc retry ở tầng ngoài tạo `newCall()` khác. Phải dùng chung một **Deadline** của logical operation.

### 12.2. Hủy một Call cụ thể

```java
okhttp3.Call call = client.newCall(request);

// Ở nhánh timeout, caller hủy hoặc không còn cần response:
call.cancel();

boolean cancelled = call.isCanceled();
```

`isCanceled()` cho biết trạng thái cancel của call, **không chứng minh upstream chưa xử lý**. Callback có thể vẫn được giao tín hiệu thất bại do hủy, và I/O dừng theo cơ chế best effort. Một `Call` không được execute/enqueue lại sau khi đã dùng; khi retry, tạo call mới nhưng kiểm tra deadline/idempotency trước.

## 13. OkHttp enqueue: kết nối cancellation của caller với Call

OkHttp `enqueue(...)` là API bất đồng bộ dùng callback. Khi adapter trình bày dưới dạng `CompletableFuture<T>`, một lỗi phổ biến là **future hết hạn nhưng không truyền cancel đến Call**.

Ví dụ bridge với body nhỏ:

```java
import java.io.IOException;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Request;
import okhttp3.Response;
import org.jetbrains.annotations.NotNull;

public final class OkHttpFutureBridge {
    private final okhttp3.OkHttpClient client;

    public OkHttpFutureBridge(okhttp3.OkHttpClient client) {
        this.client = client;
    }

    public CompletableFuture<String> get(Request request) {
        Call call = client.newCall(request);

        CompletableFuture<String> result =
                new CompletableFuture<>() {
                    @Override
                    public boolean cancel(boolean mayInterruptIfRunning) {
                        boolean changed =
                                super.cancel(mayInterruptIfRunning);
                        call.cancel(); // Truyền cancel xuống HTTP transport.
                        return changed;
                    }
                };

        call.enqueue(new Callback() {
            @Override
            public void onFailure(
                    @NotNull Call call, @NotNull IOException error) {
                result.completeExceptionally(error);
            }

            @Override
            public void onResponse(
                    @NotNull Call call, @NotNull Response response)
                    throws IOException {
                try (response) {
                    if (result.isDone()) {
                        return; // Đã cancel/timeout, chỉ đóng response.
                    }
                    if (!response.isSuccessful()) {
                        result.completeExceptionally(
                                new IOException(
                                        "HTTP " + response.code()));
                        return;
                    }
                    if (response.body() == null) {
                        result.complete("");
                    } else {
                        result.complete(response.body().string());
                    }
                } catch (IOException error) {
                    result.completeExceptionally(error);
                }
            }
        });

        return result;
    }
}
```

Ví dụ minh họa `CompletableFuture.cancel(...)` chủ động gọi `Call.cancel()`. Với OkHttp **4.x**, các annotation `@NotNull` có thể được IDE/Java interop xử lý theo dependency; nếu dự án dùng OkHttp 5.x, tham chiếu kiểu annotation/package đúng API phiên bản. Có thể bỏ annotation nếu compiler/overrides tương thích.

**Không gọi `result.orTimeout(...)` rồi cho rằng override `cancel` chắc chắn chạy.** `orTimeout` hoàn tất future một cách **exceptional**, không nhất thiết gọi `cancel(...)`. Để có overall deadline, dùng transport `callTimeout` (đặt từ ngân sách còn lại) và/hoặc một cơ chế deadline riêng **thực sự gọi `call.cancel()`** khi hết hạn.

### 13.1. Vẫn có race trong đoạn bridge

`result.isDone()` được kiểm tra trước lúc đọc body; deadline có thể hết **ngay sau kiểm tra đó**. Khi caller cancel, `Call.cancel()` yêu cầu ngừng I/O; callback vẫn phải dùng `try (response)` để đóng body trên mọi nhánh.

`result.complete(...)` có thể trả `false` nếu timeout/cancel xảy ra trước. Khi đó không được phát side effect downstream ngoài future. Với body lớn, phải thêm giới hạn kích thước và không đọc toàn bộ response chỉ để phát hiện caller đã bỏ đi.

### 13.2. Một HTTP call chỉ có một response owner

Khi callback đã nhận `Response`, callback sở hữu trách nhiệm đóng nó. **Không giữ `Response` trong field singleton**, không chuyển stream ra ngoài và không bỏ qua `close` chỉ vì `future.complete(...)` trả `false`.

## 14. Spring RestClient/RestTemplate: vì sao cancel blocking call khó

`RestClient` và `RestTemplate` là HTTP client facade **đồng bộ**. Một method như:

```java
Stock stock = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(Stock.class);
```

Có thể giữ thread caller trong lúc chờ DNS, pool acquire, TCP connect, TLS, response hoặc parse body. Nếu bên ngoài dùng `CompletableFuture.supplyAsync(...)` rồi timeout future, **blocking call bên dưới không nhất thiết dừng**.

**Giải pháp cho client đồng bộ là đa lớp:**

1. Cấu hình request factory đúng transport với **pool lease, connect, response/read và TLS timeout** khi hỗ trợ.
2. Trước khi gọi, kiểm tra **remaining budget**, tránh gửi request khi đã quá deadline.
3. Dùng executor có **số thread và queue hữu hạn** nếu tách blocking call khỏi thread chính.
4. Cấp **cancellation capability thực sự** cho operation nếu underlying transport hỗ trợ, thay vì chỉ ngắt future.
5. Bảo đảm response được consume/close và connection được trả ở mọi nhánh.
6. Với deadline chặt mà blocking API không thể abort I/O đáng tin, cân nhắc chuyển adapter sang HTTP stack **có cancellation rõ ràng** (ví dụ WebClient/Reactor Netty hoặc OkHttp Call).

### 14.1. Timeout một pha không bằng overall deadline

`connectTimeout=2s` và `readTimeout=3s` không chứng minh operation hoàn tất trong 5 giây. Có thể có DNS, pool wait, TLS, retry, redirect và body streaming. Đừng đặt tên config `totalTimeout` rồi gắn nó vào `setReadTimeout`.

### 14.2. Không dùng executor không giới hạn để “chữa” blocking

Nếu mỗi HTTP request tạo một `Thread` mới, hoặc dùng `Executors.newCachedThreadPool()` để chạy blocking operation có thể treo, số thread tăng nhanh trong sự cố mạng. Đặt **concurrency limit + bounded queue**, và đo cả task bị từ chối/hủy sau timeout.

## 15. Apache HttpClient 5 Classic: pool lease, response body, shutdown

Với Spring RestClient dùng `HttpComponentsClientHttpRequestFactory` và Apache HttpClient 5 Classic, cần ít nhất:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(64)
                .setMaxConnPerRoute(16)
                .setDefaultConnectionConfig(
                        ConnectionConfig.custom()
                                .setConnectTimeout(Timeout.ofSeconds(2))
                                .setSocketTimeout(Timeout.ofSeconds(3))
                                .build())
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMillis(500))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();
```

Đây là **giới hạn vận hành của từng pha**, không tự là deadline tổng. `connectionRequestTimeout` ngăn request chờ pool vô hạn; `connectTimeout` ngăn TCP connect không hoàn tất; `responseTimeout/socketTimeout` giới hạn các pha response/I/O tương ứng.

Nếu một lời gọi đồng bộ đã vào blocking I/O, việc ngắt thread **không nên được xem như bảo đảm chắc chắn** HTTP exchange và connection bị đóng ngay trong mọi stack/version. Khi cần cancellation mạnh, thiết kế phải sử dụng API transport hỗ trợ abort/close operation cụ thể hoặc một client bất đồng bộ, và kiểm tra trên phiên bản đang dùng.

### 15.1. Response handler quản lý lifecycle

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpGet get = new HttpGet(
        "https://inventory.example.com/v1/stocks/SKU-42");

String responseBody = apacheClient.execute(get, response -> {
    int status = response.getCode();
    if (status != 200) {
        throw new IllegalStateException(
                "Inventory HTTP " + status);
    }
    HttpEntity entity = response.getEntity();
    return entity == null ? ""
            : EntityUtils.toString(
                    entity, StandardCharsets.UTF_8);
});
```

Ví dụ dùng response handler của Apache để quản lý response lifecycle; `EntityUtils.toString` chỉ phù hợp với payload nhỏ/được giới hạn. Trong code production cần parse/validate content type, schema và giới hạn byte, không tin response chỉ vì status 200.

**Không gọi `apacheClient.close()` sau một request timeout.** Đây thường là shared client được dùng bởi nhiều request; đóng client phá những operation khác. Pool/client được đóng theo **lifecycle của ứng dụng**, còn response/stream của từng request phải được thu hồi riêng.

### 15.2. Pool stats xác nhận đã release

Với `PoolingHttpClientConnectionManager`:

```java
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int pending = stats.getPending();
int available = stats.getAvailable();
int max = stats.getMax();
```

**Một snapshot `leased > 0` không đồng nghĩa leak** nếu có request đang chạy hợp lệ. Hãy so sánh trước/sau khi các request timeout đã thực sự kết thúc, đo xu hướng và phân biệt connection đang truyền stream dài khỏi connection “mồ côi”.

## 16. Reactor Netty/WebClient: cancellation theo subscription

`WebClient` hỗ trợ reactive publisher. Khi downstream **cancel subscription**, Reactor có thể truyền tín hiệu hủy ngược lên HTTP connector, giúp dừng đọc/ghi I/O và thu hồi connection/buffer theo lifecycle.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Stock> stock = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofMillis(1_500))
        .doFinally(signal -> {
            // Theo dõi COMPLETE, ERROR, CANCEL...
            recordTermination(signal);
        });
```

`recordTermination` là hàm instrumentation minh họa; **không thực hiện I/O blocking nặng trong `doFinally`**. Việc có `doFinally(CANCEL)` hoặc `doFinally(ON_ERROR)` cho biết **lifecycle signal** của Reactor, không phải biên nhận socket đã được trả vào pool đúng thời điểm.

### 16.1. Timeout phải bọc đúng phạm vi

So sánh:

```java
// Mỗi attempt có timeout riêng, retry có thể kéo dài tổng thời gian.
Mono<Stock> wrongScope = callInventory()
        .timeout(Duration.ofSeconds(1))
        .retry(2);

// Timeout ngoài bao trùm pipeline retry/backoff theo subscription.
Mono<Stock> boundedScope = callInventory()
        .retryWhen(
                reactor.util.retry.Retry.backoff(
                        2, Duration.ofMillis(100)))
        .timeout(Duration.ofSeconds(2));
```

`callInventory()` là hàm ứng dụng trả `Mono<Stock>`, ví dụ nguồn WebClient. Đặt `timeout` **bên ngoài** chuỗi retry có thể giới hạn tổng thời gian chờ publisher đó theo semantics của Mono, trong khi timeout bên trong có thể reset cho mỗi resubscription. Production vẫn cần lọc loại lỗi được phép retry: `retryWhen` không được áp dụng bừa bãi cho POST có side effect hoặc HTTP 4xx.

**Lưu ý:** deadline của workflow có bước trước `callInventory()` phải bắt đầu từ **bước đầu workflow**, không tự khởi tạo hai giây mới sau khi những công việc khác đã xong.

### 16.2. Cancellation không rollback backend

`Mono.timeout(...)` có thể cancel upstream subscription; Reactor Netty có thể cố abort HTTP exchange. Nhưng một POST đã được server commit trước lúc cancel **không được rollback** chỉ vì client ngừng đợi. Cần idempotency key và tra cứu trạng thái khi kết quả không rõ.

## 17. Reactive cancellation dễ bị mất khi tự subscribe()

Anti-pattern:

```java
public Mono<Void> placeOrder() {
    // SAI: đây là subscription độc lập, không gắn với caller.
    webClient.post()
            .uri("/v1/reservations")
            .bodyValue(new ReservationCommand("SKU-42", 2))
            .retrieve()
            .bodyToMono(String.class)
            .subscribe(receipt -> persist(receipt));

    return Mono.empty(); // Caller tưởng workflow đã hoàn tất.
}
```

Nếu caller timeout hoặc hủy `placeOrder()`, subscription bên trong vẫn có thể tiếp tục vì **nó không thuộc reactive chain được trả về**.

Mẫu tốt hơn:

```java
public Mono<Void> placeOrder() {
    return webClient.post()
            .uri("/v1/reservations")
            .bodyValue(new ReservationCommand("SKU-42", 2))
            .retrieve()
            .bodyToMono(ReservationReceipt.class)
            .flatMap(receipt -> reactiveStore.save(receipt))
            .then();
}
```

`ReservationCommand`, `ReservationReceipt` và `reactiveStore.save(...)` là các type/API minh họa trong ứng dụng; repository **phải thực sự non-blocking** nếu chạy trên event loop. Không tạo fire-and-forget subscription để né timeout hoặc che lỗi của một operation ghi.

### 17.1. flatMap có thể tạo fan-out ngoài ý muốn

Nếu `flatMap` gọi nhiều HTTP API mà không giới hạn concurrency, số connection/subscription tăng nhanh. Dùng overload `flatMap(fn, concurrency)` phù hợp, kết hợp pool limit, rate limiting, timeout và retry budget.

**Reactive Streams backpressure không tự là rate limiter HTTP**. Một connector, proxy hoặc server vẫn có buffering và concurrency riêng.

## 18. WebClient: đọc body trong lifecycle, không để connection mồ côi

Với `retrieve().bodyToMono(Stock.class)`, Spring codec thường tiêu thụ body trước khi phát DTO. Với `exchangeToMono`, ứng dụng có quyền nhìn status/headers và quyết định đọc body:

```java
Mono<Stock> result = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Stock.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.<Stock>error(error));
        })
        .timeout(Duration.ofSeconds(2));
```

Với `exchangeToMono`, Spring quản lý việc release body chưa được tiêu thụ theo contract callback; **đừng trả raw `ClientResponse` hoặc `DataBuffer` ra khỏi lifecycle rồi sử dụng tùy tiện**. Nếu code tự giữ reference của body stream, phải có chính sách ownership/release rõ.

### 18.1. Nhánh response không đọc body

Khi endpoint trả `204 No Content` hoặc `304 Not Modified`, không cố decode JSON. Nếu chỉ cần status:

```java
Mono<Integer> status = webClient.head()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchangeToMono(response ->
                Mono.just(response.statusCode().value()));
```

Ví dụ dùng method `HEAD` nên HTTP response theo giao thức không có body. Với GET có body mà ứng dụng không cần, hãy dùng cơ chế release body đúng của WebClient để tránh giữ connection; Spring `exchangeToMono` có lifecycle hỗ trợ điều này khi callback hoàn tất.

### 18.2. Không dùng raw exchange cũ mà quên release

Khi dùng các API trả `ClientResponse` thô (theo version), caller dễ quên consume/release body. Ưu tiên `retrieve`, `exchangeToMono` hoặc `exchangeToFlux` để Spring xử lý lifecycle rõ ràng, đặc biệt với cancellation.

## 19. DataBuffer và streaming: hủy phải giải phóng cả bộ nhớ

Khi đọc byte stream trong WebFlux, nhiều connector dùng **reference-counted buffers**. Nếu ứng dụng tự tiếp nhận `DataBuffer` nhưng không release khi không còn dùng, direct memory có thể tăng dù socket đã đóng.

Ví dụ pattern khi **chỉ quan sát buffer và giải phóng ngay**:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<DataBuffer> byteStream = webClient.get()
        .uri("/v1/files/{id}", "file-42")
        .retrieve()
        .bodyToFlux(DataBuffer.class);

Mono<Long> counted = byteStream
        .map(buffer -> {
            try {
                return (long) buffer.readableByteCount();
            } finally {
                DataBufferUtils.release(buffer);
            }
        })
        .reduce(0L, Long::sum);
```

Đây là **ví dụ kiểm đếm**, không phải download file thực tế. Với mục tiêu ghi file, ưu tiên operator/API như `DataBufferUtils.write(...)` theo contract, đọc kỹ semantics hoàn trả ownership và **release đúng một lần**. Không release buffer trước khi downstream thực sự sử dụng xong, cũng không giữ buffer vô hạn.

### 19.1. Giới hạn byte và streaming duration

Một `Flux<DataBuffer>` có thể phát liên tục; `collectList()` trên stream không giới hạn có thể giữ tất cả buffer và chiếm bộ nhớ. Đặt **max bytes**, giới hạn thời gian, kiểm soát tốc độ consumer và cancel khi không cần thêm. Sau timeout, xác minh có đóng nguồn byte, release buffer đã giữ và không tạo thêm công việc ghi file.

## 20. Blocking operator trên event loop làm cancellation kém hiệu quả

Ví dụ:

```java
Mono<Stock> unsafe = webClient.get()
        .uri("/v1/stocks/SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .map(stock -> {
            Thread.sleep(5_000); // Không nên chặn event loop.
            return stock;
        });
```

Ví dụ trên minh họa **anti-pattern**; Java thực tế yêu cầu xử lý `InterruptedException` và vì thế đoạn code không phải phương thức biên dịch độc lập. Khi thread sự kiện bị chặn, timer/cancellation và các HTTP operation khác có thể bị ảnh hưởng.

Nếu buộc phải gọi thư viện blocking:

```java
Mono<Stock> adapted = Mono.fromCallable(
        () -> blockingInventoryClient.fetch("SKU-42"))
        .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(2));
```

`blockingInventoryClient` là dependency minh họa. **`boundedElastic()` giới hạn khả năng mở thread/queue theo policy, không làm blocking I/O trở thành interruptible**. Khi Mono timeout, worker có thể tiếp tục giữ connection nếu HTTP stack nền không hủy được. Vì vậy vẫn phải cấu hình transport timeout, giới hạn concurrency và kiểm thử tài nguyên thực.

## 21. Đừng trả thành công muộn sau khi deadline đã hết

Ngay cả khi request trả `200`, callback có thể đến sau khi caller đã timeout. Nếu adapter ghi cache, cộng số dư, tạo reservation hoặc cập nhật trạng thái đơn hàng trong callback muộn, ứng dụng có thể gây ra **side effect sau deadline**.

Mẫu tư duy:

```text
  T0: Operation started
  T1: HTTP request sent
  T2: Deadline expired -> caller nhận TIMEOUT
  T3: HTTP response 200 arrives
  T4: Callback muốn cập nhật application state

  Nếu T4 vẫn commit như request còn hợp lệ:
      -> zombie callback / stale update / race.
```

Phải có một điểm quyết định **duy nhất** về operation state. Nếu cancel và result đến đồng thời, chỉ một bên được hoàn tất kết quả. `CompletableFuture.complete(...)` trả boolean cho biết nó có **thực sự thắng race** hay không; `compareAndSet` trên state riêng cũng có thể giúp bảo vệ hành vi.

### 21.1. Guard trước khi áp side effect

```java
if (deadline.expired()) {
    // Không thực hiện downstream processing không còn cần thiết.
    return;
}

boolean accepted = operationState.compareAndSet(
        State.RUNNING, State.SUCCEEDED);
if (!accepted) {
    return; // Deadline/cancel hoặc một kết quả khác đã thắng.
}

// Chỉ thực thi bước ghi có contract idempotency tương ứng.
updateReadOnlyCacheIfAllowed(result);
```

`operationState`, `State` và `updateReadOnlyCacheIfAllowed` là thành phần ứng dụng minh họa. Guard này **chưa đủ** để ngăn một nghiệp vụ ghi đã gửi tới upstream trước timeout; bên ngoài tiến trình cần **idempotency, operation ID và reconciliation**.

## 22. Race giữa timeout, response thành công và cancellation

Không thể giả định event xuất hiện theo một thứ tự cố định. Ví dụ:

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as Deadline timer
    participant H as HTTP transport
    participant A as Async callback
    C->>H: Gửi request
    T-->>C: Deadline expired
    C->>H: Cancel / abort best effort
    H-->>A: Response success hoặc error đến muộn
    A->>A: Check operation state
    alt State đã TIMED_OUT
        A->>H: Close response / release resources
    else State RUNNING và còn deadline
        A-->>C: Complete result đúng một lần
    end
```

Một vài race thường gặp:

| Race | Hệ quả nếu xử lý sai | Cách xử lý |
| --- | --- | --- |
| Timeout đúng lúc nhận headers | Caller nhận timeout nhưng callback giữ stream | Callback kiểm tra state và luôn close body |
| Timeout trong lúc parse JSON | Parser vẫn tốn CPU, có thể cập nhật cache | Giới hạn bytes/decode, kiểm tra operation state |
| Cancel trong lúc request đang nằm trong queue | Task tiếp tục được dispatch sau deadline | Hủy queued entry và re-check deadline ngay trước gửi |
| Response hoàn thành ngay trước cancel | Hai nhánh cùng cố complete future | Atomic completion và quan sát người thắng |
| Cancel trong lúc retry backoff | Timer tạo attempt tiếp theo đã hết hạn | Cancel scheduled retry và kiểm tra remaining budget |
| Connection reuse sau một abort | Pool nhận connection hỏng | Để transport quyết định đóng connection không tái sử dụng |

**Báo timeout cho caller phải là một hành động idempotent.** Callback đến muộn có thể ghi log/metric đúng loại và release tài nguyên, nhưng **không được tạo thêm kết quả nghiệp vụ cạnh tranh**.

### 22.1. Tín hiệu cancellation không phải đồng bộ

Khi gọi `cancel()`, có thể nhận xác nhận về việc **đã yêu cầu** hủy ngay; nhưng event giải phóng socket/buffer có thể xảy ra sau. Test nên có hai thời điểm:

1. Deadline fires → caller không đợi thêm.
2. Sau một **cleanup grace period có giới hạn** → tài nguyên không còn bị giữ bất thường.

Không bắt buộc `leased==0` ngay cùng nanosecond với timeout. Hãy xác định một điều kiện eventually ổn định sau khi đóng response và callback kết thúc, đồng thời không dùng grace period vô hạn để che leak.

## 23. Executor có giới hạn: không biến timeout thành hàng đợi zombie

Một **bounded executor** hữu ích khi buộc phải gọi HTTP blocking client từ service có concurrency cao. Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor httpWorkers = new ThreadPoolExecutor(
        8,                           // core threads
        8,                           // max threads
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());
```

Giới hạn ở đây có nghĩa tối đa 8 task đang chạy và tối đa 32 task xếp hàng theo cấu hình minh họa. Khi đầy, `RejectedExecutionException` cho biết **không còn capacity**; không được tự động đưa task sang một executor không giới hạn để che lỗi.

### 23.1. Hủy task trong queue

`Future.cancel(...)` có thể đưa future vào trạng thái canceled ngay cả khi task chưa chạy. Nhưng **task đã canceled có thể còn hiện diện trong cấu trúc queue cho đến khi được loại bỏ** tùy executor/task type.

Thiết kế cần:

- Cancel task khi caller không còn cần.
- Sử dụng bounded queue và policy cleanup/purge phù hợp.
- Re-check `deadline.remaining()` **ngay khi task bắt đầu**, không chỉ lúc submit.
- Đo `activeCount`, queue size, rejected count và thời gian chờ task.
- Không để task đã hết hạn tiếp tục gọi HTTP chỉ vì nó vừa được lấy ra khỏi queue.

### 23.2. Ví dụ kiểm tra deadline ở worker

```java
Deadline deadline = Deadline.after(
        Duration.ofMillis(1_500));

Future<Stock> task = httpWorkers.submit(() -> {
    if (deadline.expired()) {
        throw new TimeoutException(
                "Đã hết deadline trong executor queue");
    }
    return blockingGateway.fetchWithTransportTimeouts(
            "SKU-42", deadline.remaining());
});
```

`blockingGateway.fetchWithTransportTimeouts` là API adapter **minh họa**; nó phải áp thời gian còn lại vào HTTP transport thực tế. Nếu task đã gửi HTTP, deadline hết cũng cần phương pháp abort/close phù hợp. **Chỉ kiểm tra trước khi bắt đầu không đủ để dừng task đang mắc kẹt trong I/O.**

## 24. Circuit breaker và bulkhead bổ sung cho cancellation

Khi upstream chậm:

- **Timeout/deadline** giới hạn một operation.
- **Cancellation** yêu cầu ngừng việc không còn cần.
- **Bulkhead** giới hạn số operation tranh thread/connection.
- **Circuit breaker** có thể chặn những lời gọi mới khi tỷ lệ thất bại/chậm vượt ngưỡng.
- **Rate limiter** giới hạn request rate theo quota.

```mermaid
flowchart TD
    A["Request đến"] --> B["Deadline chưa hết?"]
    B -->|Không| F["Fail fast"]
    B -->|Có| C["Bulkhead / concurrency budget"]
    C --> D["Circuit breaker"]
    D --> E["HTTP transport / pool"]
    E --> G["Response + close"]
    E --> H["Timeout / cancel"]
    H --> I["Abort best effort + release"]
```

Một circuit breaker OPEN không tự giải phóng toàn bộ request đã đi qua trước khi OPEN. Một bulkhead lớn không chữa lỗi response body leak. Cần đo riêng từng tài nguyên; không dựa vào duy nhất error rate để quyết định tăng thread count.

### 24.1. Tránh dùng cancellation để che quá tải

Nếu p99 latency của upstream tăng từ 200 ms lên 3 giây, đặt deadline 100 ms có thể khiến gần như mọi request timeout và cancel. Điều đó không chữa gốc rễ. Cần phân tích SLO, saturation, backpressure, rate limit và hợp đồng upstream, rồi chọn timeout vừa bảo vệ hệ thống vừa không tạo false failures quá mức.

## 25. Retry sau deadline: không được tạo request thứ hai

Đặc biệt nguy hiểm khi retry tính timeout mới cho mỗi attempt:

```text
Logical operation budget: 2 giây

Attempt 1: timeout sau 1.5 giây
Backoff:   0.4 giây
Attempt 2: còn 0.1 giây -> không nên đặt lại timeout 1.5 giây
```

Nếu attempt 2 được cấp 1.5 giây mới, thời gian tổng có thể vượt SLA dù mỗi HTTP call “đúng timeout”. Mẫu đúng:

```java
Duration left = deadline.remaining();
if (left.compareTo(Duration.ofMillis(150)) < 0) {
    throw new TimeoutException(
            "Không đủ budget cho attempt mới");
}

Duration attemptLimit = left.compareTo(
        Duration.ofMillis(600)) < 0
        ? left
        : Duration.ofMillis(600);

HttpRequest attemptRequest = HttpRequest.newBuilder()
        .uri(uri)
        .timeout(attemptLimit)
        .GET()
        .build();
```

`uri` là biến đã kiểm tra/encode trước đó; ví dụ này mô tả một **GET được phép retry theo policy**, không phải phương thức áp dụng chung cho POST/DELETE. `attemptLimit` chỉ là giới hạn còn lại; khi attempt mới chạy, cần tiếp tục cancellation và resource cleanup.

### 25.1. Thứ tự timeout/retry quyết định ngân sách

Với Reactor:

```java
Mono<Stock> wholeOperation = callInventory()
        .retryWhen(
                reactor.util.retry.Retry.backoff(
                        2, Duration.ofMillis(100)))
        .timeout(Duration.ofSeconds(2));
```

Với JDK/OkHttp hoặc service đồng bộ, xây **Deadline** tại đầu logical operation rồi truyền `remaining()` xuống mọi attempt. Cả hai cách phải cân nhắc body consumption, queue và bước nghiệp vụ trước/ sau HTTP.

**Không retry khi không còn đủ budget cho cả attempt lẫn backoff.** Đừng gọi upstream chỉ vì còn vài milli giây mà tỷ lệ thành công thực gần bằng không.

## 26. Idempotency: cancellation không bảo vệ thao tác ghi

Một request POST tạo reservation:

```http
POST /v1/reservations HTTP/1.1
Host: reservation.example.com
Content-Type: application/json
Idempotency-Key: order-842-reserve-1

{"sku":"SKU-42","quantity":2}
```

Server có thể đã ghi reservation nhưng response bị mất; khi client timeout và cancel:

- Không thể suy ra “chưa ghi”.
- Không được trả success giả vì chưa có xác nhận.
- Không được retry bằng **idempotency key khác** cho cùng operation.
- Nếu API hỗ trợ, tra cứu bằng key/operation ID trước khi quyết định gửi lại.
- Phải phân biệt `PENDING_RECONCILIATION` với `FAILED_NOT_COMMITTED` theo hợp đồng.

Một số hệ thống có outbox/inbox, transaction status endpoint hoặc webhook xác nhận. HTTP client cancellation chỉ là **hành vi tài nguyên**, không phải một transaction protocol phân tán.

### 26.1. Hủy request đọc và request ghi có chính sách khác nhau

| Loại thao tác | Khi deadline hết | Khi response đến muộn |
| --- | --- | --- |
| GET dữ liệu hiển thị | Cancel và bỏ kết quả nếu không còn cần | Không cập nhật UI cho request cũ; có thể cache theo policy |
| GET với tác động phụ không chuẩn | Đánh giá contract đặc biệt | Không mặc định GET luôn hoàn toàn side-effect free |
| POST tạo thanh toán | Cancel chờ kết quả, lưu trạng thái chưa rõ | Đối soát bằng operation ID, chống double commit |
| PUT idempotent theo HTTP | Có thể cân nhắc retry theo contract | Đánh giá ETag/version, xử lý race |
| DELETE | Idempotent theo semantics HTTP nhưng response có thể mất | Cần biết “đã xóa” khác “không tìm thấy” theo API |
| SSE/stream | Cancel subscription, close stream | Không dùng message cũ nếu đã unsubscribe |

Từ “idempotent” nói về **tác động khi thực hiện nhiều lần**, không bảo đảm không có tải thừa hoặc không gây lỗi phụ. Retry vẫn cần budget, backoff và quan sát attempt.

## 27. Deadline propagation qua nhiều microservice

Giả sử request đi qua ba hop:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant B as Inventory gateway
    participant C as Stock backend
    U->>A: GET /checkout (deadline 2s)
    A->>B: HTTP request (remaining budget)
    B->>C: HTTP request (remaining budget)
    Note over A,C: Tất cả hop phải tiêu thời gian từ cùng budget logic
    C-->>B: Response hoặc timeout
    B-->>A: Đúng hạn / không còn budget
    A-->>U: Kết quả hoặc timeout
```

Ở mỗi hop:

1. Tiếp nhận deadline/budget từ caller **được tin cậy** và áp mức trần nội bộ.
2. Khấu trừ queue, CPU work, network latency đã tiêu thụ.
3. Đặt timeout transport và operation phù hợp với **remaining budget**.
4. Ngừng gọi downstream khi budget hết; hủy phần việc không cần.
5. Không coi cancellation của upstream là bảo đảm downstream đã dừng ngay.
6. Truyền correlation ID/trace context để quan sát request đã kết thúc ở hop nào.

Không có một HTTP header `Deadline` phổ quát mà mọi dịch vụ tự hiểu. Một header tùy chỉnh chỉ hoạt động khi **cả hai phía cùng thống nhất semantics** và có validation. Nếu dùng absolute timestamp, phải tính clock skew; nếu dùng duration, phải tính chi phí trung gian.

### 27.1. Gateway timeout khác local deadline

Nếu API gateway trả `HTTP 504` sau 1 giây, client đã nhận **HTTP response status 504**, khác với local deadline hết mà **không nhận status**. Gateway có thể tiếp tục thực hiện các chính sách upstream/cancel khác; không quy tất cả 504 là Java `HttpTimeoutException`.

## 28. Observability: đo “request đã hết hạn” và “tài nguyên đã dừng”

Một hệ thống chỉ đo `timeout_count` sẽ không phát hiện zombie task. Nên đo đồng thời:

| Tín hiệu | Câu hỏi trả lời |
| --- | --- |
| `operation_deadline_expired_total` | Có bao nhiêu logical operation hết hạn? |
| `http_call_cancel_requested_total` | Có gửi yêu cầu cancel tới transport không? |
| `http_call_terminated_total` | Bao nhiêu call thật sự kết thúc theo lifecycle? |
| `late_callback_total` | Callback nào đến sau deadline? |
| `http_pool_leased` / `http_pool_pending` | Có connection bị giữ/hàng đợi tăng không? |
| `http_request_in_flight` | Bao nhiêu HTTP exchange còn chạy? |
| `blocking_executor_active` / `queue_depth` | Thread/task có bị kẹt không? |
| `reactive_cancel_total` | Subscription nào bị hủy? |
| `response_body_open` / `bytes_in_flight` | Body hoặc buffer có được thu hồi không? |
| `retry_attempts_per_operation` | Một logical call tạo bao nhiêu HTTP attempts? |
| `cleanup_delay_ms` | Sau cancel bao lâu tài nguyên mới kết thúc? |

Đây là **các tên metric gợi ý**, không khẳng định JDK, OkHttp, Apache, Reactor Netty hay Spring tự xuất các tên này. Hãy dùng instrumentation có sẵn của stack và Micrometer/OpenTelemetry nếu phù hợp, sau đó thêm custom metric chỉ khi cần.

### 28.1. Không tạo nhãn metric cardinality cao

Không dùng `requestId`, SKU tùy ý, user ID hoặc URL nguyên văn làm nhãn metric. Dùng route template, tên upstream, method, loại lỗi và phase được chuẩn hóa.

### 28.2. Ví dụ structured log khi cleanup

```json
{
  "upstream": "inventory",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "deadlineExpired": true,
  "cancelRequested": true,
  "terminationSignal": "CANCEL",
  "elapsedMs": 1522,
  "cleanupDelayMs": 43,
  "httpStatus": null,
  "outcome": "TIMEOUT"
}
```

Đừng tự điền `cleanupDelayMs` nếu không quan sát được lifecycle completion thực tế. `httpStatus=null` là hợp lệ khi không có HTTP response; không giả thành status 500 để dễ lập dashboard. Không log Bearer token, cookie, query nhạy cảm hoặc raw error body.

## 29. Kiểm thử timeout trả về nhanh nhưng I/O vẫn chạy

Đầu tiên hãy viết một test **chứng minh anti-pattern**:

1. Dùng HTTP test server có thể nhận request và giữ response không hoàn tất.
2. Chạy client đồng bộ trong executor giới hạn.
3. Ở caller, gọi `Future.get(200ms)` mà không cancel.
4. Xác nhận caller nhận `TimeoutException`.
5. Kiểm tra worker **vẫn active** hoặc server vẫn thấy connection đang mở.
6. Sau đó áp timeout transport và cancellation phù hợp.
7. Xác nhận sau một khoảng dọn dẹp có giới hạn, worker không còn bị kẹt và connection/stream đã release.

Không dùng Internet thật để tạo server chậm. Với test server sở hữu bởi nhóm, có thể điều khiển response headers, tốc độ body, TCP reset và việc đóng socket để tạo lỗi tái lập.

**Điểm cần khẳng định trong test:** không chỉ `assertThrows(TimeoutException.class)`; còn phải assert resource state **eventually ổn định** sau timeout.

### 29.1. Không nhầm caller stopped waiting với worker terminated

Một `Future` có thể chuyển trạng thái canceled trong khi thread worker vẫn đang blocked trong I/O. Vì vậy test phải phân biệt:

- `future.isCancelled()` / `future.isDone()`;
- Executor `activeCount` / thread state;
- Pool `leased` / `pending`;
- Số socket/client connection còn mở;
- Server ghi nhận request/close event.

Một kết quả `future.isDone()==true` không đủ chứng minh connection đã được trả.

## 30. OkHttp MockWebServer: kiểm tra callTimeout và đóng callback

Với OkHttp 4.x và artifact `mockwebserver` phù hợp, test có thể tạo server **nhận request nhưng không trả response**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

class OkHttpDeadlineTest {

    @Test
    void callTimeoutDoesNotWaitForServerForever()
            throws IOException {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));

            OkHttpClient client = new OkHttpClient.Builder()
                    .callTimeout(300, TimeUnit.MILLISECONDS)
                    .connectTimeout(1, TimeUnit.SECONDS)
                    .readTimeout(5, TimeUnit.SECONDS)
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/slow"))
                    .build();

            long started = System.nanoTime();
            assertThrows(IOException.class, () -> {
                try (var response =
                        client.newCall(request).execute()) {
                    // Không mong nhận response.
                }
            });

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            assertTrue(elapsedMs < 3_000,
                    "Không được đợi tới readTimeout=5s");
        }
    }
}
```

**Lưu ý phiên bản:** package `okhttp3.mockwebserver` và `SocketPolicy.NO_RESPONSE` là API thường dùng của MockWebServer **4.x**; các phiên bản mới có thể đổi package/artifact/kết cấu test. Giới hạn `3_000 ms` chỉ là tolerance rộng cho môi trường CI, **không phải yêu cầu timer phải chính xác từng mili giây**.

### 30.1. Test thật sự chứng minh được điều gì?

Test trên chứng minh **callTimeout ngăn caller chờ vô thời hạn** khi server không phản hồi. Nhưng **chưa đủ** để xác minh toàn bộ socket/dispatcher đã dọn ngay tại thời điểm exception. Trong test integration nâng cao:

- Chờ bounded grace period rồi kiểm tra `client.dispatcher().runningCallsCount()` / `queuedCallsCount()` theo version.
- Xác nhận server đã nhận request nào và có callback/connection close event nếu harness hỗ trợ.
- Lặp nhiều lần để phát hiện socket/thread tăng theo số request.
- Có nhánh HTTP 200 body lớn để kiểm tra `Response.close()`.
- Có nhánh caller chủ động `Call.cancel()` trước hạn, không chỉ dựa vào callTimeout.

Khi test asynchronous `enqueue`, dùng latch để điều khiển callback và **đảm bảo callback luôn đóng `Response`**. Không giả định `onFailure` được gọi ngay cùng thread đã gọi `cancel()`.

## 31. Kiểm thử WebClient: cancel subscription và tài nguyên

Với WebClient, test nên phân biệt **logic Reactor** với **network transport**:

1. Unit test bằng `StepVerifier` để kiểm tra publisher hoàn tất, lỗi hoặc bị cancel theo pipeline.
2. Integration test dùng HTTP test server giữ response, chunked body chậm hoặc reset connection để kiểm tra **Reactor Netty thật**.
3. Đo active connections/pending acquisitions và không còn stream bị giữ bất thường sau cancel.

Ví dụ kiểm tra cancellation behavior của một publisher bị giới hạn:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Long> stream = Flux.interval(
        Duration.ofMillis(100));

StepVerifier.create(stream)
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();
```

Test này **chỉ xác nhận cancellation của Reactive Streams**; nó **không thực hiện network request** và không chứng minh HTTP connector đóng socket. Đó là lý do phải có test thực với một HTTP server chậm.

### 31.1. Test WebClient network timeout

Mẫu xây dựng test:

```java
// server.baseUrl() trỏ tới HTTP server kiểm thử thật.
WebClient client = WebClient.builder()
        .baseUrl(server.baseUrl())
        .build();

Mono<String> response = client.get()
        .uri("/hold-response")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofMillis(300));

StepVerifier.create(response)
        .expectError(java.util.concurrent.TimeoutException.class)
        .verify();
```

`server` là test fixture **minh họa**; test phải triển khai route `/hold-response` giữ response có kiểm soát, không để server thoát khi request còn chạy. Nếu dùng `StepVerifier.withVirtualTime` cho những toán tử Reactor, **virtual scheduler không tự mô phỏng DNS, TCP hoặc TLS thực**; để đo network cancellation vẫn phải dùng server/socket thật và metrics/connection observations.

### 31.2. Test queue saturation không cần Internet

Với Reactor Netty pool nhỏ (ví dụ `maxConnections=1` và `pendingAcquireTimeout=200ms`), cho request A giữ connection HTTP/1.1; request B chờ rồi thất bại. Sau khi cancel A, request C phải tiếp tục được phục vụ trong thời gian hữu hạn. Điều này kiểm tra **resource release**, không chỉ “B có lỗi acquire timeout”.

## 32. Ma trận failure injection: assert cả cleanup

| Kịch bản | Cách mô phỏng | Điều phải xác minh |
| --- | --- | --- |
| Task còn trong executor queue | Giữ worker bận, submit task có deadline ngắn | Khi bắt đầu, task không tạo HTTP request mới |
| Pool acquire đang chờ | Pool size 1, response A giữ connection | B timeout/cancel, pending giảm sau cleanup |
| DNS bị treo | Resolver giả / DNS test service | Deadline/cancel không tạo retry vô hạn; stage đúng |
| TCP SYN bị drop | Network harness kiểm soát | Connect timeout, không bịa status HTTP |
| TLS handshake đứng | Server accept TCP nhưng không hoàn tất TLS | Handshake timeout, connection không bị giữ lâu dài |
| Server nhận request nhưng không trả headers | Test server giữ connection | Client timeout, call/worker dừng hoặc được cleanup theo transport |
| Server trả headers rồi cắt body | Trả `200`, ngắt giữa body | Không báo DTO thành công; body release |
| Server gửi byte nhỏ giọt | Trả từng chunk trước read timeout | Overall deadline vẫn chấm dứt call |
| `204` không có body | Response rỗng | Không chờ JSON không tồn tại |
| `404/503` có error body | Response lỗi với body | Không leak stream vì nhánh exception |
| Response JSON quá lớn | Body vượt max size | Giới hạn bytes, close/cancel; memory ổn định |
| Caller cancel giữa lúc decode | Cho response đến gần deadline | Kết quả muộn không ghi state sai |
| OkHttp enqueue callback sau cancel | Gate/latch điều khiển event | Callback close body; không complete future hai lần |
| WebClient subscription bị cancel | Cancel `Disposable` / downstream | Kết thúc publisher, thu hồi connection/buffers |
| JDK `ofInputStream` không đọc hết | Chỉ lấy preview | Stream được close; connection không bị lease vô hạn |
| Retry backoff vượt deadline | Attempt 1 lỗi, backoff dài | Không tạo attempt 2 sau expiry |
| POST đã commit nhưng response mất | Backend ghi rồi reset | Không retry trùng; có reconciliation |
| Gateway trả `504` | Proxy trả HTTP response | Phân biệt status thật với local timeout |
| HTTP/2 multiplexing | Nhiều stream trên connection | Không suy pool ownership theo giả định HTTP/1.1 |
| Client bị shutdown khi còn request | Graceful shutdown test | Không sinh task mới, dọn operation theo hạn đóng |

### 32.1. “Pass” phải có tiêu chuẩn tài nguyên

Đối với mỗi test timeout/cancel, tối thiểu cần:

- **Caller bound:** caller không đợi vô hạn.
- **No new work:** không có attempt mới sau khi deadline hết.
- **Transport termination:** call/subscription đi vào trạng thái kết thúc theo contract, có giới hạn thời gian dọn.
- **Resource recovery:** active workers, pool leased/pending, buffer hoặc socket không tăng không giới hạn qua nhiều lần test.
- **Business safety:** không ghi kết quả thành công giả, không sinh side effect trùng.
- **Observability:** xác nhận phân loại HTTP/transport/cancel đúng, không lộ secret.

Nếu một test chỉ `assertThrows(TimeoutException.class)` mà không kiểm tra những điều trên, nó chưa chứng minh bài toán **ngăn lời gọi đã hết deadline tiếp tục giữ connection hoặc thread**.

## 33. Khi nào nên thay HTTP client thay vì bổ sung wrapper?

Nếu yêu cầu nghiệp vụ là “sau 800 ms, ngừng một HTTP exchange và giải phóng tài nguyên trong giới hạn kiểm thử được”, hãy đánh giá **khả năng hủy thật** của HTTP stack thay vì bọc mọi lời gọi đồng bộ trong `Future.get(800ms)`.

| Nhu cầu | Hướng thiết kế |
| --- | --- |
| Service đồng bộ, response nhỏ, timeout hữu hạn | RestClient/RestTemplate + request factory đúng, response lifecycle |
| Cần hủy từng call đang chạy từ caller | API transport có cancel/abort rõ, ví dụ OkHttp `Call.cancel()` |
| Nhiều request đồng thời, reactive pipeline | WebClient + Reactor Netty, subscription cancellation |
| JDK-only integration | JDK HttpClient `HttpRequest.timeout` + `sendAsync` cancel best effort |
| Apache Classic có pool chuyên sâu | Pool lease/connect/response timeout, response handler, giới hạn blocking workers |
| SSE/download dài hạn | Thiết kế streaming, max bytes/duration, cancellation và buffer ownership |
| Giao dịch ghi quan trọng | Deadline + idempotency + status query/reconciliation, không dựa vào cancel để rollback |

**Không chuyển từ RestClient sang WebClient chỉ vì thời gian response trung bình cao.** Trước hết cần xác định nghẽn do DNS, pool, TCP, TLS, upstream, decoder hay leak. Thay HTTP stack kéo theo thay đổi threading, observability, error handling và test; nó phù hợp khi giải quyết được nhu cầu cancellation/concurrency thật sự.

## 34. Quy trình xử lý sự cố production

Giả sử người dùng báo “API timeout 2 giây, nhưng JVM vẫn có 500 HTTP threads chờ”:

1. **Xác định logical operation và upstream:** tên client, route template, concurrency, deadline, HTTP method.
2. **Kiểm tra nơi phát timeout:** `Future.get`/`orTimeout`, request timeout gốc, Netty timeout hay gateway 504?
3. **Đo thread:** thread dump/JFR chỉ ra blocking frames, queue size và số worker active.
4. **Đo pool:** leased, available, pending, max; kiểm tra có response body giữ lâu hoặc leak không.
5. **Đo transport:** DNS/connect/TLS/response/body phase; xác định connection reused hay tạo mới.
6. **Kiểm tra cancellation path:** caller báo hết hạn có thực sự gọi cancel/abort/dispose không?
7. **Kiểm tra callback muộn:** có update cache/DB hoặc phát retry sau deadline không?
8. **Đếm attempt thực:** server/gateway/mesh có retry ngầm làm tải tăng không?
9. **Sửa đúng tầng:** timeout transport, bounded executor, release body, bulkhead hoặc đổi API cancellation nếu cần.
10. **Kiểm thử regression:** tạo slow server trong CI/staging, assert cleanup và không có duplicate writes.

**Không chỉ tăng `maxConnections`, `maxThreads` hoặc timeout để dập cảnh báo.** Nếu nguyên nhân là zombie request hoặc body leak, tăng capacity chỉ dời thời điểm hệ thống cạn tài nguyên.

## 35. Những hiểu nhầm dễ gây lỗi

| Hiểu nhầm | Sự thật cần nhớ |
| --- | --- |
| “Caller timeout nghĩa là HTTP request đã dừng.” | Timeout người chờ không tự abort network. |
| “`Future.cancel(true)` luôn đóng socket.” | Cancel/interrupt là yêu cầu, hiệu lực phụ thuộc API I/O. |
| “`CompletableFuture.orTimeout` tự gọi Call.cancel.” | Không có bảo đảm chung; cần nối cancellation thật tới transport. |
| “Response headers 200 nghĩa connection đã release.” | Body có thể còn mở hoặc bị cắt giữa chừng. |
| “Pool leased=0 ngay lúc cancel là yêu cầu bắt buộc.” | Cleanup có thể bất đồng bộ; đo eventually trong grace period có giới hạn. |
| “Không còn request trong UI nghĩa backend chưa commit.” | Server có thể đã xử lý POST trước khi client cancel. |
| “Retry với timeout mới mỗi attempt vẫn giữ SLA tổng.” | Phải mang cùng deadline qua toàn operation. |
| “Tạo client mới mỗi call giúp không leak.” | Làm mất connection reuse, tăng socket/TLS/DNS và khó quản lý lifecycle. |
| “Đóng shared HttpClient khi một request timeout là tốt.” | Có thể làm hỏng các call khác; đóng theo lifecycle chung. |
| “`readTimeout` ngăn stream byte nhỏ giọt kéo dài mãi.” | Read timeout thường liên quan khoảng chờ I/O; cần overall deadline. |
| “Reactive timeout luôn dừng blocking JDBC/SDK.” | Không thể biến mọi blocking call thành interruptible. |
| “`Schedulers.boundedElastic()` khiến mọi operation non-blocking.” | Chuyển blocking work sang thread pool giới hạn; task vẫn có thể kẹt I/O. |
| “`subscribe()` bên trong service sẽ tự hủy cùng caller.” | Subscription độc lập có thể tiếp tục sau caller timeout. |
| “`Flux.collectList` an toàn cho stream vô hạn.” | Có thể giữ connection/bộ nhớ mãi, cần giới hạn/cancel. |
| “`DataBuffer` được GC là đủ.” | Reference-counted buffer có contract release riêng. |
| “Breaker OPEN hủy mọi in-flight request.” | Thường chặn request mới, không tự rollback request cũ. |
| “HTTP 504 chính là timeout socket của Java.” | 504 là response HTTP do gateway/server trả. |
| “Một connection tương đương một HTTP request.” | HTTP/2 có thể multiplex nhiều stream trên một connection. |
| “Task canceled không còn chiếm queue/executor ngay trong mọi implementation.” | Cần kiểm tra queue cleanup, purge và worker termination. |
| “Một test assert exception đã chứng minh không leak.” | Cần kiểm tra thread, pool, buffer, socket và business outcome. |

## 36. Checklist trước khi chạy production

1. **Deadline chung:** có deadline từ lúc logical operation bắt đầu, không tạo lại cho retry/hop/queue?
2. **Còn budget không:** mọi lần tạo HTTP attempt đều kiểm tra `remaining()` ngay trước khi gửi?
3. **Timeout transport:** pool acquire, DNS (nếu stack hỗ trợ), TCP connect, TLS handshake, response/read và write được giới hạn phù hợp?
4. **Hủy đúng API:** JDK `sendAsync`, OkHttp `Call.cancel` hoặc Reactor subscription cancellation được dùng theo contract thay vì chỉ timeout waiter?
5. **Blocking workers:** có executor và queue bounded, không tạo thread vô hạn?
6. **Response lifecycle:** success/error/cancel đều consume/close response/body và trả connection?
7. **Streaming:** có max bytes/duration/items, release DataBuffer và không `collectList` stream vô hạn?
8. **Race:** callback muộn không complete result hoặc ghi state sau deadline?
9. **Retry:** không tạo attempt mới sau expiry; có backoff, jitter và attempt budget?
10. **Idempotency:** POST/ghi có idempotency key, operation ID và quy trình đối soát khi result unknown?
11. **Distributed deadline:** gateway/downstream có nhận budget đáng tin, giới hạn và khấu trừ thời gian đúng?
12. **Observability:** đo request canceled, call terminated, cleanup delay, pool leased/pending, active threads và retry count?
13. **HTTP vs transport:** lỗi DNS/TLS/timeout không bị gán HTTP status giả?
14. **Test:** có kiểm thử slow server, queue/pool saturation, body bị cắt, callback muộn, cancellation và resource recovery?
15. **Lifecycle shutdown:** không đóng shared client vì timeout một request; có graceful shutdown phù hợp?
16. **Security:** không tắt TLS validation, không log token/PII và không dùng URL user-controlled cho client có credential?

## 37. Tổng kết

**Một lời gọi hết deadline chỉ thật sự được xử lý đúng khi không còn tiếp tục giữ những tài nguyên không cần thiết.** Việc ném `TimeoutException` hoặc hoàn tất future exceptionally chưa đủ: cần ngừng retry và công việc mới, yêu cầu hủy HTTP exchange qua API phù hợp, đóng/tiêu thụ response body, release buffer và kiểm chứng worker/connection được thu hồi.

Với **JDK HttpClient**, sử dụng `HttpRequest.timeout`, `sendAsync` và cancellation của future theo semantics JDK, đồng thời quản lý stream body. Với **OkHttp**, kết hợp `callTimeout` và `Call.cancel()`, luôn đóng `Response` trong callback. Với **Spring RestClient/RestTemplate và Apache HttpClient 5**, áp transport timeout, giới hạn blocking executor và quản lý connection pool/response lifecycle; không coi `Future.get(timeout)` là abort thật. Với **Spring WebClient/Reactor Netty**, để cancellation lan truyền qua reactive pipeline, tránh fire-and-forget `subscribe()` và giải phóng `DataBuffer` khi dùng low-level streaming.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, tiêu chí thành công không chỉ là **caller nhận lỗi đúng hạn**, mà còn là **pool không cạn, thread không bị giữ, callback không ghi kết quả muộn, retry không vượt deadline và giao dịch không bị tạo trùng**. Thiết kế deadline, cancellation, cleanup, idempotency và quan sát như một chuỗi trách nhiệm thống nhất sẽ giúp HTTP client hoạt động tin cậy cả khi mạng chậm, upstream lỗi hoặc người dùng đã ngừng chờ.
