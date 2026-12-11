# Phân biệt response timeout, read timeout và thời hạn toàn lời gọi

> **Chương:** Timeout và hủy  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường.  
> **Bối cảnh:** Java HTTP client dùng JDK HttpClient, Apache HttpClient 5, OkHttp hoặc Spring RestClient/WebClient. Chữ ký API và vị trí cấu hình có thể khác theo phiên bản; các ví dụ minh họa cần được đối chiếu với thư viện đã khóa trong ứng dụng.

## 1. Vấn đề: đặt read timeout 5 giây mà request kéo dài 2 phút

Ứng dụng gọi một HTTP endpoint để tải báo cáo. Người viết đặt `readTimeout = 5s` và nghĩ rằng **toàn bộ request chắc chắn kết thúc sau năm giây**. Nhưng server cứ mỗi bốn giây gửi một ít dữ liệu; mỗi lượt đọc đều thành công trước khi hết hạn chờ. Sau hai phút, ứng dụng vẫn tiếp tục nhận body. Trong trường hợp khác, request chờ ba giây lấy connection từ pool, hai giây kết nối, bốn giây chờ response, rồi nhiều lần đọc body: riêng `readTimeout = 5s` không kiểm soát được tổng thời gian đó.

Đây là khác biệt căn bản:

- **Response timeout:** giới hạn **một pha chờ phản hồi** theo định nghĩa chính xác của HTTP client/transport, có thể là chờ response hoặc chờ các hoạt động đọc trong giai đoạn response.
- **Read timeout:** thường giới hạn **thời gian bị chặn trong mỗi lần đọc từ socket/stream** hoặc thời gian không có dữ liệu đọc được. Nó không phải tổng thời gian đọc cả body.
- **Whole-call timeout / overall deadline:** giới hạn **toàn bộ một lời gọi logic** trong phạm vi thư viện hoặc ứng dụng quy định, có thể bao gồm DNS, connection, gửi request, nhận response, đọc body, redirect/retry.

**Không coi ba khái niệm là từ đồng nghĩa.** Tên gọi trong JDK, OkHttp, Apache HttpClient 5, Reactor Netty và Spring request factory không thống nhất tuyệt đối. Cần đọc semantics của *đúng transport, đúng API, đúng version* rồi kiểm thử.

### 1.1. Ba kịch bản dẫn tới ba kết quả

| Kịch bản | Response/read timeout riêng có thể làm gì? | Deadline toàn lời gọi cần làm gì? |
| --- | --- | --- |
| Server mất 10 giây mới gửi byte response đầu tiên | Timeout chờ response/read nếu ngưỡng 3 giây áp dụng pha này | Chặn toàn call nếu đã vượt ngân sách |
| Server gửi 1 byte mỗi 2 giây suốt 5 phút | Read-idle timeout 3 giây **có thể không bao giờ kích hoạt** | Dừng khi hết thời gian toàn call dù vẫn có dữ liệu lắt nhắt |
| Pool chờ 4 giây, connect 2 giây, body đọc 5 giây | Các timeout theo pha riêng có thể đều chưa vượt ngưỡng | Ngăn cộng dồn 11 giây nếu ngân sách tổng 8 giây |

### 1.2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ timeline một HTTP call và xác định **timeout nào áp dụng ở pha nào**.
2. Phân biệt connection request timeout, connect timeout, TLS handshake, write, response/read timeout, call timeout và business deadline.
3. Hiểu riêng hành vi của JDK HttpClient, OkHttp, Apache HC5, Spring RestClient và WebClient/Reactor Netty.
4. Dùng **ngân sách thời gian còn lại** xuyên nhiều HTTP calls, retries, backoff và token refresh.
5. Nhận thức rằng **timeout/cancel không chứng minh server chưa xử lý request**, đặc biệt POST có side effect.
6. Viết fault-injection tests với slow headers, slow body, dữ liệu gửi nhỏ giọt, pool contention và reset connection.
7. Thiết kế metrics/logging hữu ích mà không tiết lộ token hoặc payload nhạy cảm.

## 2. Timeline: một HTTP call đi qua nhiều pha

```mermaid
flowchart LR
    A["Chuẩn bị request"] --> B["Chờ lease từ pool"]
    B --> C["DNS / chọn route"]
    C --> D["TCP connect"]
    D --> E["TLS / proxy CONNECT"]
    E --> F["Gửi headers + body"]
    F --> G["Chờ response headers"]
    G --> H["Đọc / stream response body"]
    H --> I["Đóng body / release connection"]
```

Trên timeline này, các giới hạn có phạm vi khác nhau:

```text
Thời gian ------>

|queue|pool lease|DNS|TCP|TLS|write|wait headers|read chunk|read chunk|...|
      [lease timeout]
                 [connect timeout]
                          [handshake policy]
                               [write timeout]
                                      [response/read timeout(s)]
        <------- whole-call timeout (theo thư viện, không nhất thiết gồm queue ngoài call) ------->
<---------------------- business/workflow deadline ---------------------->
```

Lưu ý: đây là **mô hình khái niệm**, không phải cam kết rằng mọi client triển khai các pha và mỗi timeout đúng hệt như các đoạn ngoặc. Ví dụ DNS có thể không được kiểm soát bởi `connectTimeout` thuần túy; response timeout của một transport có thể được triển khai như socket read timeout thay vì chỉ chờ first byte.

### 2.1. Tổng thời gian không bằng một timeout pha

Nếu một lời gọi mất:

```text
pool lease        1,5 s
DNS               0,2 s
TCP connect       0,6 s
TLS handshake     0,4 s
gửi body          1,1 s
chờ headers       2,0 s
đọc body          3,7 s
-----------------------
tổng               9,5 s
```

Các giới hạn cho từng pha là 2–5 giây **đều có thể được tuân thủ**, nhưng nghiệp vụ muốn SLA 6 giây vẫn bị vi phạm. Cần thêm **deadline toàn lời gọi hoặc deadline workflow** phù hợp.

## 3. Thuật ngữ: định nghĩa đúng phạm vi

| Khái niệm | Bắt đầu/điều kiện điển hình | Thường không bao gồm hoặc không bảo đảm |
| --- | --- | --- |
| **Pool lease / connection-request timeout** | Chờ cấp một connection đang rảnh từ pool | Không thay connect/response/whole-call timeout |
| **DNS resolution timeout** | Chờ phân giải tên miền | Không phải mọi client có một knob riêng; DNS có thể phụ thuộc hệ điều hành |
| **Connect timeout** | Thiết lập TCP socket tới origin hoặc proxy | Thường không bảo đảm giới hạn DNS, proxy CONNECT, TLS và toàn body |
| **TLS handshake timeout** | Thiết lập TLS sau connect / qua CONNECT | Phạm vi tùy transport; có thể dùng timeout cấu hình khác |
| **Write timeout** | Gửi request bytes/body bị chậm | Không quyết định server trả lời trong bao lâu |
| **Response timeout** | Chờ response theo semantics của transport | Không mặc nhiên là tổng thời gian từ đầu đến cuối body |
| **Read / socket timeout** | Chờ dữ liệu trong một thao tác đọc hoặc khoảng ngừng dữ liệu | Dữ liệu nhỏ giọt có thể liên tục đặt lại thời gian chờ |
| **Call timeout** | Một lời gọi do HTTP client quản lý | Không đương nhiên bao gồm queue công việc trước khi call bắt đầu hoặc workflow nhiều calls |
| **Reactive operator timeout** | Khoảng thời gian không có tín hiệu Reactor theo operator | Không đương nhiên hủy được server side effect hoặc blocking I/O ngoài phạm vi |
| **Overall/workflow deadline** | Ngân sách do nghiệp vụ cấp cho toàn hành động | Phải được truyền xuống các bước; không tự sinh từ một property timeout |

**Chữ “response timeout” đặc biệt dễ hiểu nhầm.** Ở một số HTTP client nó là timeout chờ response/chờ I/O ở response phase, ở client khác là thời gian không có network read trong response. Đừng viết một bảng “response timeout = thời gian lấy headers” áp dụng cho mọi thư viện.

### 3.1. Ba chiều độc lập

Một timeout tốt cần xác định rõ:

1. **Phạm vi:** TCP connect, một lần read, một HTTP Call, hay cả operation nhiều calls?
2. **Cách đo:** từ lúc nào, reset khi có byte/tín hiệu không, hay countdown một lần?
3. **Hậu quả:** ném exception, cancel subscription, đóng socket, retry, trả response lỗi hay kích hoạt fallback?

Chỉ ghi “timeout = 5s” mà không ghi đủ ba chiều sẽ tạo cấu hình mơ hồ.

## 4. Response timeout không nhất thiết kết thúc khi thấy status 200

Một số người hiểu response timeout là “chờ server trả response headers”. Điều này có thể đúng cho **một phép đo cụ thể** như time to first byte (TTFB), nhưng không phải định nghĩa phổ quát của một API tên `responseTimeout`.

Ví dụ một server:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Transfer-Encoding: chunked

4
AAAA
... đợi 2 giây ...
4
BBBB
... đợi 2 giây ...
4
CCCC
... lặp tiếp ...
```

Nếu một transport áp dụng **response/read idle timeout 3 giây** ở giai đoạn đọc body, dòng nhỏ giọt mỗi 2 giây có thể giữ call sống rất lâu. Nếu ứng dụng cần kết thúc sau 10 giây, phải có **whole-call deadline** hoặc một cơ chế giới hạn tổng thích hợp.

### 4.1. First byte, headers hoàn tất và body hoàn tất là ba sự kiện khác nhau

| Mốc | Điều biết được |
| --- | --- |
| TCP/TLS xong | Đường mạng có thể trao đổi HTTP; chưa có response |
| Nhận byte đầu tiên | Upstream bắt đầu gửi thông tin; chưa chắc headers đã hoàn tất |
| Nhận đầy đủ status/headers | Biết status/content type/length dự kiến; body có thể còn rất dài |
| Đọc hết body và đóng | Response được tiêu thụ đầy đủ hoặc luồng đã kết thúc theo policy |
| Operation nghiệp vụ hoàn tất | Có thể **muộn hơn HTTP response**, ví dụ 202 Accepted |

Tùy API như `BodyHandlers.ofInputStream()` của JDK, caller có thể nhận đối tượng response chứa stream **trước khi body được đọc hết**. Vì vậy “method `send` đã return” không có nghĩa toàn bộ response đã được tải về hoặc mọi deadline đã được thực thi trên đoạn code đọc stream phía sau.

## 5. Read timeout: giới hạn thời gian im lặng, không phải tổng lượng thời gian

### 5.1. Ví dụ slow trickle

```text
t = 0s   client bắt đầu đọc response
t = 2s   server gửi byte A
t = 4s   server gửi byte B
t = 6s   server gửi byte C
t = 8s   server gửi byte D
t = ...  tiếp tục

readTimeout = 3s
```

Với cách triển khai timeout **trên mỗi lần socket read/khoảng im lặng**, mỗi lần chờ mới đều ngắn hơn ba giây. Call có thể kéo dài nhiều phút mặc dù `readTimeout = 3s` không bị vi phạm. Đây là nguyên nhân khiến giải pháp “chỉ cấu hình socket timeout” không giải quyết được slow-response trickle.

### 5.2. Không đồng nhất read timeout với idle timeout của ứng dụng

Một socket read timeout nhìn thấy bytes ở tầng mạng. Ngược lại, `Flux.timeout(Duration)` trong Reactor thường quan sát **tín hiệu onNext/onComplete theo operator**. Server có thể gửi vài bytes không đủ để decoder tạo được một JSON object/SSE event. Khi đó:

- Timeout mạng có thể được reset nhờ có bytes.
- Timeout Reactor có thể vẫn kích hoạt vì **chưa có giá trị onNext**.

Hai tầng không có cùng đơn vị tiến triển. Hãy test với body được gửi theo chunks nhưng không đủ tạo ra một item codec để tránh hiểu nhầm.

### 5.3. Đọc stream chưa hoàn tất cần ai sở hữu?

Khi caller nhận `InputStream` hoặc streaming publisher, phải xác định:

- Ai đóng stream/body khi hết deadline?
- Nếu đã đọc một phần rồi timeout, dữ liệu tạm sẽ bị xóa hay giữ để resume?
- Connection có được reuse không, hay bị đóng vì body chưa đọc hết?
- Checksum và `Content-Length` có được xác minh không?
- Có quota bộ nhớ, số bytes, thời gian toàn stream không?

Không xử lý response lớn bằng cách luôn gọi `body.string()` hoặc `bodyToMono(byte[].class)` không giới hạn. Một deadline tốt cần đi cùng giới hạn size và cleanup đúng.

## 6. Whole-call timeout: tính tổng trong phạm vi một HTTP Call

Một **call timeout** có mục đích giới hạn toàn bộ vòng đời của một lời gọi HTTP theo chính sách thư viện. Ví dụ **OkHttp `callTimeout`** bao phủ các pha DNS, connect, write, server processing, response reading và redirect/retry do OkHttp quản lý trong một `Call` theo tài liệu API tương ứng.

Tuy vậy:

- Không phải mọi HTTP library có cùng API `callTimeout`.
- Một call timeout không tự giới hạn công việc **trước khi tạo/bắt đầu Call**, ví dụ chờ trong queue của ứng dụng hoặc xin token bằng một client khác.
- Hai HTTP Calls độc lập dùng mỗi call timeout 5 giây có thể cộng thành 10 giây (chưa kể backoff).
- Cancellation local không chắc dừng một thao tác đã bắt đầu tại origin.
- Với streaming body hoặc async, cần xác minh timeout và resource lifecycle của transport đang sử dụng.

### 6.1. Whole-call timeout khác workflow deadline

Ví dụ đồng bộ đơn hàng:

```mermaid
sequenceDiagram
    participant B as Business operation
    participant A as Identity provider
    participant I as Inventory API
    participant O as Orders API
    B->>A: 1) Lấy access token
    A-->>B: Token
    B->>I: 2) GET stock
    I-->>B: 200
    B->>O: 3) POST order
    O-->>B: 202 Accepted
    B->>O: 4) GET operation status
    O-->>B: RUNNING
    B->>O: 5) GET operation status
    O-->>B: SUCCEEDED
```

Nếu mỗi request có call timeout 5 giây, cả workflow có thể mất hơn 20 giây. Nếu business SLA là **12 giây**, cần deadline của operation từ **trước bước 1**, sau đó truyền thời gian còn lại vào từng bước.

### 6.2. Timeout tuyệt đối hay timeout tương đối?

Một **duration** như “3 giây” được đặt riêng trên mỗi attempt có thể vô tình reset sau retry. Một **deadline** là thời điểm cuối cùng của operation: attempt sau chỉ được dùng **phần thời gian còn lại**.

```text
Operation begins at t0, budget 10s:

attempt #1: 4s  -> failure
backoff:     1s
attempt #2: remaining budget = 5s, không phải 10s mới
backoff:     1s
attempt #3: remaining budget = 4s
...
```

Nếu cứ cho mỗi retry một timeout mới 10 giây, số attempts tăng có thể làm tổng latency vượt SLA nhiều lần.

## 7. Ngân sách thời gian phải bao gồm queue và backoff

Một HTTP call đi qua nhiều tầng:

```text
inbound request
  -> đợi bulkhead/semaphore
  -> đợi executor/scheduler
  -> xin/refresh token
  -> chờ connection pool
  -> DNS, connect, TLS
  -> gửi request, nhận response body
  -> retry backoff
  -> gọi HTTP khác
  -> map kết quả nghiệp vụ
```

Nếu chỉ cấu hình timeout trên HTTP socket, các bước **đợi bulkhead, đợi scheduler và backoff** có thể không được tính vào cùng một giới hạn. Đặt một **business deadline** trước khi bước đầu tiên được lên lịch, và kiểm tra phần còn lại khi chuyển giai đoạn.

### 7.1. Mẫu tính deadline bằng đồng hồ đơn điệu

Với deadline cục bộ trong một JVM, `System.nanoTime()` phù hợp để đo khoảng thời gian vì nó là đồng hồ đơn điệu tương đối, tránh sự thay đổi giờ hệ thống do NTP hoặc người vận hành.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class TimeBudget {
    private final long startedAtNanos;
    private final long maxElapsedNanos;

    public TimeBudget(Duration total) {
        if (total.isZero() || total.isNegative()) {
            throw new IllegalArgumentException("Positive deadline required");
        }
        this.startedAtNanos = System.nanoTime();
        this.maxElapsedNanos = total.toNanos();
    }

    public Duration remaining() throws TimeoutException {
        long elapsed = System.nanoTime() - startedAtNanos;
        long left = maxElapsedNanos - elapsed;
        if (left <= 0) {
            throw new TimeoutException("Operation deadline exceeded");
        }
        return Duration.ofNanos(left);
    }

    public Duration limitBy(Duration perCallCap)
            throws TimeoutException {
        Duration left = remaining();
        return left.compareTo(perCallCap) <= 0 ? left : perCallCap;
    }
}
```

Đây là **lõi minh họa cho timeout tương đối**. Production cần xem overflow khi tạo budget cực lớn, đổi đơn vị, padding an toàn và cách biểu diễn deadline qua service boundaries. `System.nanoTime()` chỉ dùng để tính elapsed time **trong cùng process**, không được serialize giá trị tuyệt đối sang service khác vì các JVM có mốc `nanoTime` khác nhau.

### 7.2. Gắn thời gian còn lại vào request

```java
import java.time.Duration;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeoutException;

public final class InventoryLookup {
    private final HttpClient http;

    public InventoryLookup(HttpClient http) {
        this.http = http;
    }

    public String fetch(URI uri, TimeBudget budget)
            throws Exception {
        Duration remaining =
                budget.limitBy(Duration.ofSeconds(3));

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(remaining)
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Inventory returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
```

Trong ví dụ này, `TimeBudget` được tạo **trước workflow**; một request chỉ được cấp tối đa 3 giây hoặc thời gian còn lại nếu ngắn hơn. **Chỉ cấu hình `HttpRequest.timeout` chưa bảo đảm mọi phần của workflow được cắt đúng mốc**: việc xin token, schedule, xử lý kết quả và retry cũng phải kiểm tra deadline. Chỉ dùng cách này cho code thực tế sau khi xác minh semantics timeout của JDK HttpClient version đang chạy.

### 7.3. Deadline qua network boundaries

Nếu service A gọi B rồi B gọi C, có thể truyền **ngân sách tương đối còn lại** hoặc một deadline chuẩn hóa theo hợp đồng/tracing policy, đồng thời xét sai lệch đồng hồ giữa machines và độ trễ truyền. Không truyền `System.nanoTime()` giữa JVMs. Không để client bên ngoài tùy ý gửi một header “deadline 10 năm” rồi dùng làm policy tài nguyên; server phải áp cap nội bộ.

## 8. Ví dụ thực hành với JDK HttpClient

### 8.1. Connect timeout cho client, timeout cho request

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example.test/v1/items/P-42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Phân biệt:

- `HttpClient.Builder.connectTimeout` áp dụng khi **thiết lập kết nối** theo semantics JDK.
- `HttpRequest.Builder.timeout` đặt giới hạn request/response theo JDK; **không diễn giải nó là socket read timeout trên từng chunk giống OkHttp**.
- `BodyHandlers.ofString()` thu body thành chuỗi nên có chi phí memory và diễn biến hoàn tất khác với `BodyHandlers.ofInputStream()`.
- Request timeout không có nghĩa toàn business operation với nhiều calls được giới hạn.
- Tắt tự động redirect ở ví dụ giúp tránh chuyển credential tới origin khác; nếu bật redirect, kiểm thử same-origin/cross-origin và deadline.

### 8.2. Phân loại timeout exception

```java
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpResponse;
import java.io.IOException;

try {
    HttpResponse<String> r = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    // Xử lý HTTP status thực tế.
} catch (HttpConnectTimeoutException ex) {
    // Kết nối không thành công trong ngưỡng connect timeout.
} catch (HttpTimeoutException ex) {
    // Timeout của HTTP request, chưa được nhận thành công.
} catch (IOException ex) {
    // DNS/TLS/reset và lỗi I/O khác; không tự coi là HTTP 504.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt(); // Giữ cờ interrupt.
    throw ex;
}
```

`HttpConnectTimeoutException` là một subtype của `HttpTimeoutException` nên phải catch **loại cụ thể trước**. Không ghi access token hoặc raw body nhạy cảm vào exception/log. Cũng không khẳng định một exception class luôn phân biệt chính xác DNS, TLS và socket phase trong mọi implementation.

### 8.3. Một cảnh báo về streaming body

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream in = response.body()) {
    // Đọc có giới hạn byte/time, lưu ra file hoặc xử lý streaming.
    // Không coi method send() return là bằng chứng body đã đọc hết.
}
```

Với body handler trả stream, response object có thể đến trước khi toàn bộ stream hoàn tất. Cần deadline riêng cho xử lý stream, giới hạn byte và thao tác hủy/đóng khi hết thời gian theo hợp đồng JDK và caller. Chỉ dựa vào một request timeout mà không kiểm thử thao tác đọc stream dài là thiếu an toàn.

## 9. OkHttp: readTimeout và callTimeout khác nhau rõ rệt

OkHttp là ví dụ điển hình cho sự khác biệt giữa **read timeout** và **call timeout**.

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient http = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(3, TimeUnit.SECONDS)
        .callTimeout(7, TimeUnit.SECONDS)
        .followRedirects(false)
        .build();

Request request = new Request.Builder()
        .url("https://inventory.example.test/v1/items/P-42")
        .build();

try (Response response = http.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    if (response.body() != null) {
        String body = response.body().string(); // Ví dụ body nhỏ.
        System.out.println(body);
    }
}
```

| OkHttp timeout | Mục đích | Trường hợp cần nhớ |
| --- | --- | --- |
| `connectTimeout` | Chờ TCP connect | Không mặc nhiên bao hết DNS/TLS/proxy |
| `readTimeout` | Khoảng chờ thao tác đọc socket; giới hạn **im lặng giữa dữ liệu** | Server nhỏ giọt đều có thể không vi phạm |
| `writeTimeout` | Khoảng chờ thao tác ghi socket | Upload body lớn có thể bị nghẽn |
| `callTimeout` | Giới hạn tổng `Call` do OkHttp quản lý | Bao gồm nhiều pha và redirects/retries của Call; không bao trùm công việc trước Call |

**Lưu ý quan trọng:** `execute()` có thể trả `Response` khi headers đã đến nhưng trước khi đọc hết body. Việc đặt `callTimeout` của OkHttp liên quan vòng đời Call, bao gồm đọc response body; luôn đóng `Response` trong `try-with-resources`. Khi stream response quá lâu, vẫn cần kiểm thử deadline, cancellation và giới hạn dữ liệu thực tế.

### 9.1. Vì sao readTimeout = 0 không có nghĩa an toàn?

Trong nhiều API timeout, giá trị 0 có thể được diễn giải là **không giới hạn**, không phải “timeout ngay”. Không dùng `readTimeout(0, ...)` hoặc `callTimeout(0, ...)` vì nghĩ 0 là mức chặt nhất. Kiểm tra documented semantics theo phiên bản.

### 9.2. Nhiều `Call` trong workflow

```java
// Ví dụ khái niệm:
// 1) Call lấy token có callTimeout 5s.
// 2) Call GET inventory có callTimeout 5s.
// 3) Call POST order có callTimeout 5s.
// 4) Một retry GET có callTimeout 5s nữa.
//
// Workflow có thể vượt 15–20s nếu không dùng deadline chung.
```

Đặt call timeout trên mỗi `newCall` không giải quyết tự động thời gian xếp hàng ở mức ứng dụng, retry orchestration hoặc tổng thời gian nghiệp vụ.

## 10. Apache HttpClient 5: response timeout và connection manager

Trong Apache HttpClient 5 Classic, cấu hình liên quan đến connection pool và response thường được đặt qua `RequestConfig`, `ConnectionConfig` và connection manager; API chính xác thay đổi giữa các minor releases.

### 10.1. Ví dụ cấu hình pool lease, connect và response timeout

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connection = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connection)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

// apache và manager do bean/lifecycle owner quản lý.
```

Trong ví dụ:

- `setConnectionRequestTimeout` kiểm soát **thời gian chờ một connection được cấp từ pool**.
- `setConnectTimeout` trong `ConnectionConfig` kiểm soát **pha thiết lập kết nối** theo implementation Apache HC5.
- `setResponseTimeout` cấu hình thời gian chờ response ở tầng HTTP/socket theo HC5; **không nên xem là deadline toàn call** bao gồm mọi retry/đọc body bất kỳ.
- Giá trị pool 80/20 chỉ minh họa. Phải cân đối concurrency, SLA upstream và tài nguyên thực.

### 10.2. Response timeout khác deadline tuyệt đối

Ví dụ ứng dụng có 60 HTTP requests:

```text
Pool per-route max connections: 20
Pool leased:                    20
Pool pending:                   40
Connection-request timeout:     1s
Response timeout:               3s
```

Các request đang **pending** có thể hết connection-request timeout trước khi gửi byte nào ra mạng. Tăng `responseTimeout` không giúp chúng lấy connection. Ngược lại, nếu một response body nhỏ giọt nhưng không ngừng quá ngưỡng socket response/read timeout, tổng thời gian vẫn có thể quá SLA. Cần metrics pool và deadline tổng.

### 10.3. Resource lifecycle có liên quan tới timeout

Nếu response stream không được đóng, connection có thể không được release/reuse. Các lời gọi sau sẽ chờ pool lease và bị timeout, trông giống lỗi “upstream chậm” trong khi nguyên nhân là **resource leak tại client**.

Sử dụng response handler hoặc `try-with-resources` cho response theo API Classic; đóng `CloseableHttpClient` và connection manager **theo owner ứng dụng**, không đóng mỗi request. Tránh giữ response entity trong biến toàn cục rồi đọc sau khi scope response đã kết thúc.

## 11. Spring RestClient / RestTemplate: timeout do request factory quyết định

`RestClient` và `RestTemplate` là API mức cao; hành vi timeout phụ thuộc `ClientHttpRequestFactory` thực tế: `SimpleClientHttpRequestFactory`, `HttpComponentsClientHttpRequestFactory`, `JdkClientHttpRequestFactory` hoặc factory khác phù hợp phiên bản.

### 11.1. Ví dụ RestClient với factory đơn giản

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2000);
factory.setReadTimeout(3000);

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(factory)
        .build();
```

Ví dụ trên minh họa **timeout ở factory** (trong dòng Spring có setters dạng mili giây). `SimpleClientHttpRequestFactory` không phải lựa chọn pooling/transport tối ưu cho mọi production workload; hỗ trợ method và timeout có thể khác factory dùng Apache HC5. Không suy luận “RestClient có readTimeout” nếu chưa biết factory.

### 11.2. Spring với Apache HC5

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory springFactory =
        new HttpComponentsClientHttpRequestFactory(apache);

RestClient partner = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(springFactory)
        .build();
```

Biến `apache` được tạo ở phần Apache HC5. Với transport này, các giá trị lease/connect/response trong Apache HC5 có ảnh hưởng đến thời gian thực; `RestClient.retrieve().toEntity(...)` không tự bổ sung một deadline workflow. Quản lý vòng đời factory, client và connection manager theo Spring bean phù hợp.

### 11.3. Đổi RestTemplate sang RestClient không tự sửa timeout

Khi migrate:

1. Ghi lại **factory/transport cũ**, không chỉ số connect/read timeout.
2. Giữ proxy, TLS, pool, DNS/route policy và redirect phù hợp.
3. Kiểm tra 401/403/429/503 mapping và error body.
4. Dùng cùng fault-injection fixtures trước/sau để so latency và loại exception.
5. Nếu ứng dụng cần business deadline, đặt ở tầng operation/orchestration, không trông chờ fluent API tạo ra.

## 12. WebClient và Reactor Netty: responseTimeout không phải Mono.timeout

`WebClient` là API reactive. Với **Reactor Netty connector**, `HttpClient.responseTimeout(Duration)` kiểm soát thời gian chờ ở **giai đoạn response/network read** theo semantics Reactor Netty. Nó không phải một deadline tuyệt đối bao gồm mọi bước nghiệp vụ.

### 12.1. Ví dụ kết hợp network timeout và pipeline timeout

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient api = WebClient.builder()
        .baseUrl("https://inventory.example.test")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();

Mono<String> call = api.get()
        .uri("/v1/items/{sku}", "P-42")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(7));
```

Ở ví dụ:

- `CONNECT_TIMEOUT_MILLIS` dùng cho pha TCP connect theo Netty.
- `responseTimeout` của Reactor Netty đặt timeout liên quan **network reads khi xử lý response**; cần đối chiếu phiên bản/connector để hiểu điểm bắt đầu/reset cụ thể.
- `Mono.timeout(7s)` áp dụng đến lúc pipeline Mono phát tín hiệu theo contract Reactor; với `bodyToMono(String.class)`, một body không hoàn tất có thể khiến Mono chưa phát `onNext`.
- Subscription mới bắt đầu WebClient request thông thường; tạo biến `call` chưa gửi request.
- Nếu operation có token refresh `Mono` nằm ngoài `call`, timeout đặt chỉ trên `call` **không bao phủ refresh**; nên đặt deadline ở pipeline tổng.

### 12.2. Sự khác biệt giữa Mono và Flux

```java
Mono<String> body = api.get()
        .uri("/v1/full-report")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(10));

Flux<EventDto> stream = api.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(EventDto.class)
        .timeout(Duration.ofSeconds(10));
```

Với `Mono` nhận một body tổng hợp, timeout bao trùm thời gian chờ tín hiệu/complete theo operator. Với `Flux`, overload `timeout(Duration)` thông thường đo **khoảng không có tín hiệu giữa các phần tử**, không phải **tổng tuổi đời stream**. Một SSE stream cứ phát event mỗi 9 giây có thể sống nhiều giờ dù `timeout(10s)`.

Muốn dừng stream sau một giờ **bất kể có dữ liệu**, cần thiết kế một deadline/nguồn hủy tổng (ví dụ `take(Duration)` với semantics phù hợp, hoặc composition với timer) và kiểm soát cleanup. Không áp dụng blindly `timeout` như total lifetime limit.

### 12.3. Read timeout ở tầng byte vs timeout ở tầng item

Một server có thể gửi:

```text
t=1s: '{"id":"'
t=2s: 'A42","'
t=3s: 'state":"'
t=4s: 'DONE"}\n'
```

Network connector vẫn nhìn thấy bytes đều, nhưng `bodyToFlux(EventDto.class)` có thể chưa phát một event hoàn chỉnh đến lúc `t=4s`. Operator timeout phụ thuộc **tín hiệu đã decode**, không đo đúng loại tiến triển như socket read timeout. Test cả **slow chunk** và **slow decoded event**.

### 12.4. Không gọi block trên event loop

```java
// Phản mẫu trong WebFlux event-loop callback:
String body = call.block(); // Có thể chặn hoặc bị Reactor từ chối.
```

`Mono.block()` tạo subscription rồi chờ. Nó không biến `WebClient` thành an toàn khi đặt trên event-loop. Trong WebFlux controller, **return Mono** cho framework subscribe; với code blocking legacy, đánh giá scheduler/boundary riêng thay vì chặn event-loop.

## 13. Retry và backoff phải dùng thời gian còn lại

Một thiết kế sai:

```java
// Phản mẫu khái niệm:
for (int attempt = 1; attempt <= 3; attempt++) {
    // Mỗi attempt được cho 10 giây mới, bất kể SLA operation 12 giây.
    callWithTimeout(Duration.ofSeconds(10));
    sleepBackoff(Duration.ofSeconds(2));
}
```

Với 3 attempts, operation có thể mất 34 giây hoặc hơn. Đúng hơn, đưa **cùng TimeBudget** đi xuyên các attempts và backoff:

```java
TimeBudget budget = new TimeBudget(Duration.ofSeconds(12));

for (int attempt = 1; attempt <= 3; attempt++) {
    Duration remaining = budget.remaining();
    Duration perAttempt = budget.limitBy(Duration.ofSeconds(4));

    // Dùng perAttempt để cấu hình giới hạn cho attempt cụ thể.
    // Gọi HTTP bằng transport của hệ thống; xác định idempotency.

    // Nếu nhận lỗi retryable:
    Duration backoff = backoffForAttempt(attempt);
    if (backoff.compareTo(budget.remaining()) >= 0) {
        throw new java.util.concurrent.TimeoutException(
                "Insufficient budget for another attempt");
    }
    // Đợi backoff theo cơ chế cancellation-aware phù hợp;
    // tránh Thread.sleep trên Reactor event-loop.
}
```

Các hàm `backoffForAttempt` và phần HTTP call là pseudocode phải triển khai. Mục đích không phải tạo một retry helper hoàn chỉnh, mà là cho thấy **mỗi attempt phải xin lại ngân sách còn lại** và chỉ retry khi hợp đồng cho phép.

### 13.1. Retry amplification

Giả sử một application retry ba lần, gateway retry hai lần và service mesh retry thêm hai lần. Một logical operation có thể trở thành nhiều network attempts hơn dự kiến nếu các tầng nhân với nhau.

```text
application attempts = 3
gateway attempts per app attempt = 2
mesh attempts per gateway attempt = 2
----------------------------------------
possible network attempts = 3 x 2 x 2 = 12
```

Deadline tổng, retry budget và quan sát **attempts per logical operation** giúp tránh storm khi upstream quá tải. Không retry 401/403/422 như retry 503. Với 429 có `Retry-After`, phải kiểm tra nó **có vừa ngân sách còn lại không**.

### 13.2. 408 và 504 không phải exception timeout tại client

| Quan sát | Đã nhận HTTP response? | Phân loại |
| --- | --- | --- |
| `408 Request Timeout` | Có, từ server/gateway theo HTTP | **HTTP status 408**, không phải socket read timeout exception |
| `504 Gateway Timeout` | Có, từ gateway | **HTTP status 504**, không phải “client callTimeout đã hết” |
| `429 Too Many Requests` | Có | Rate limit, xem `Retry-After` |
| `SocketTimeoutException` | Thông thường không có response hoàn chỉnh tương ứng | Lỗi transport/socket I/O |
| `HttpTimeoutException` (JDK) | Timeout client-side theo JDK API | Không biến thành HTTP 504 nếu chưa có response |
| `java.util.concurrent.TimeoutException` từ Reactor `timeout` | Không phải HTTP status tự thân | Pipeline deadline/idle timeout |

**Không đặt HTTP 504 giả vào logs/metrics chỉ vì Java ném timeout exception.** Nếu API nội bộ quyết định trả 504 cho caller là một lựa chọn **mapping ở boundary**, phải phân biệt nó với status origin thực tế.

## 14. Cancellation: dừng chờ không đồng nghĩa hủy remote operation

Tại client, timeout có thể dẫn tới **hủy một `Call`**, đóng socket, dispose subscription hoặc ném exception. Nhưng server có thể đã:

1. Nhận request headers.
2. Đọc body POST.
3. Bắt đầu giao dịch.
4. Ghi dữ liệu hoặc gửi lệnh sang hệ thống khác.
5. Chỉ sau đó mới phát hiện connection đã đóng.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order service
    C->>G: POST /orders + Idempotency-Key
    G->>S: POST /orders
    S->>S: Lưu order-8431
    Note over C,G: Hết call timeout / cancel
    C--xG: Đóng call / bỏ chờ
    S-->>G: 201 Created (đến muộn)
    G--xC: Không chuyển được response
    Note over C,S: Client biết outcome unknown<br/>chứ không biết order chưa tạo
```

### 14.1. Hủy HTTP call khác hủy nghiệp vụ

- Cancel client subscription: **không tự** rollback transaction trên server.
- Đóng response stream: giải phóng resource ở client, không nhất thiết yêu cầu server hủy job.
- Hủy một future/`Call`: hiệu lực đối với thread, socket và transport tùy thư viện.
- **Business cancellation:** cần endpoint hay giao thức hủy riêng, authorization, idempotency và xác nhận trạng thái.

Với `202 Accepted`, server có thể tiếp tục job hàng phút sau HTTP call kết thúc thành công. Đừng dùng HTTP call timeout để quyết định job đã bị hủy.

### 14.2. POST bị timeout là outcome unknown

Ví dụ:

```http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-op-2026-001

{"orderId":"O-42","amount":129900}
```

Nếu caller hết deadline mà chưa thấy response, **không được kết luận payment chưa được xử lý**. Kế hoạch an toàn:

1. Giữ một operation/idempotency key **ổn định** trong mọi attempts cùng thao tác.
2. Nếu provider hỗ trợ, hỏi trạng thái payment/order qua endpoint tra cứu.
3. Nếu phải retry, tuân thủ idempotency retention và semantics server; không tạo key mới.
4. Nếu không có cách xác định, biểu diễn `OutcomeUnknown` và đối soát sau.
5. Không gửi payload hoặc secret nguyên vẹn vào logs.

### 14.3. Idempotency của HTTP method không bảo đảm exception-safe

GET thường là safe về semantics HTTP, còn PUT/DELETE là idempotent về **intended effect**, nhưng caller vẫn phải kiểm tra contract và side effects phụ trợ. POST thường cần hỗ trợ idempotency riêng. Dù GET được retry, việc retry vô hạn có thể tạo quá tải hoặc bị rate limit.

## 15. Chọn các giá trị timeout bằng ngân sách latency

Không tồn tại một bộ giá trị “connect 1s, read 3s, total 5s” đúng cho mọi dịch vụ. Phải xét:

- SLA của operation và phân bổ latency cho các bước.
- p50/p95/p99 của DNS/connect/TLS/response từ dữ liệu thực tế.
- Khoảng cách mạng, proxy/gateway và lỗi LB idle.
- Kích thước request/response, tốc độ mạng thấp nhất được hỗ trợ.
- Số requests đồng thời, pool và queue waiting.
- Retry/backoff, 429 `Retry-After` và chiến lược circuit breaker.
- Tầm quan trọng của thất bại nhanh so với chấp nhận kết quả muộn.

### 15.1. Ví dụ chia ngân sách 8 giây

Một operation GET có target 8 giây, với budget dự kiến:

| Pha | Ngân sách ví dụ | Ghi chú |
| --- | ---: | --- |
| Đợi capacity/bulkhead | 0,5 s | Có thể fail fast thay vì queue |
| Pool lease | 0,5 s | Nếu pool bão hòa, đừng đợi quá lâu |
| DNS/connect/TLS | 1,0 s | Tùy vùng/đường mạng, không phải luôn cùng một timeout knob |
| Chờ headers + body | 4,5 s | Phụ thuộc kích thước và transport |
| Parse/validate result | 0,5 s | CPU/buffer có thể tốn thời gian |
| Dự phòng/cleanup | 1,0 s | Đủ khoảng cho xử lý cần thiết |
| **Tổng** | **8,0 s** | Ví dụ phân bổ, không phải khuyến nghị phổ quát |

**Đừng cộng cơ học timeout theo pha rồi tin chắc tổng luôn đúng**, vì pha có thể overlap hoặc transport có timer bắt đầu/reset khác nhau. Deadline tổng vẫn là nguồn kiểm soát cuối cùng.

### 15.2. Tránh timeout nhỏ hơn điều kiện mạng bình thường

Nếu proxy TLS handshake p99 là 1,8 giây nhưng connect timeout chỉ 500 ms theo cơ chế không bao handshake, tăng connect timeout chưa chắc khắc phục TLS handshake timeout. Phải xem **phase measurements** thay vì đổi ngẫu nhiên một giá trị tên “connect”.

### 15.3. Không chia hết SLA cho retry

Nếu SLA là 3 giây, không nên cho phép mỗi attempt 3 giây rồi backoff 2 giây. Hãy phân bổ attempts dựa trên ngân sách còn lại, giảm số attempts hoặc fail fast khi hết thời gian.

## 16. Fault injection: kiểm thử chậm headers, slow trickle và pool saturation

Một test timeout tin cậy nên **quan sát request thật** bằng HTTP server cục bộ, không chỉ mock return value của HTTP client. Các ca dưới đây cho thấy **những cơ chế timeout khác nhau**.

### 16.1. Ma trận kiểm thử

| Kịch bản giả lập | Điều server/network làm | Timeout/điều kiện phải kiểm tra |
| --- | --- | --- |
| Slow headers | Nhận request rồi đợi rất lâu trước khi gửi status/headers | Response/request timeout kích hoạt trong budget |
| Slow body | Gửi headers ngay, dừng 10 giây giữa body | Read/response idle timeout theo transport |
| Trickle body | Gửi một byte mỗi 0,5–2 giây | Read idle timeout có thể không kích hoạt; **total deadline phải dừng** |
| Very large body | Stream MB/GB hoặc body không kết thúc | Giới hạn byte, memory/disk và deadline |
| Pool exhausted | Giữ hết connections, request sau chờ lease | Pool lease timeout và bulkhead; không nhầm origin response timeout |
| DNS failure | Host không phân giải | Phân loại network error và budget, tránh test dựa external DNS |
| TCP connect failure | Port không lắng nghe hoặc route blackhole test | Connect timeout/refused, không giả HTTP status |
| TLS handshake stall | TLS server/proxy không hoàn tất handshake | Timeout phù hợp từng transport |
| HTTP `408` | Server trả 408 thật | Client nhận status, không nhầm exception |
| HTTP `504` | Gateway trả 504 thật | Status 504, giữ source attribution |
| `429` + `Retry-After` | Rate limit tạm thời | Backoff chỉ nếu đủ remaining budget |
| Reset after POST | Server nhận body, ghi operation rồi cắt socket | Outcome unknown và không retry mù |
| Cancellation giữa upload | Caller cancel khi server đã nhận một phần body | Cleanup, chính sách resumable/idempotency |
| Redirect loop | 301/302/307/308 liên tục | Giới hạn redirect và deadline, tránh credential leak |

### 16.2. Test JDK HttpClient với slow headers

Ví dụ dưới dùng **JDK `com.sun.net.httpserver.HttpServer`** và JUnit Jupiter. Server chờ lâu hơn request timeout trước khi gửi response. Không gọi URL ngoài Internet; dùng loopback để tránh biến test thành kiểm tra hạ tầng ngoài.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class JdkHttpTimeoutTest {

    @Test
    void slowHeadersExceedRequestTimeout() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/slow-headers", exchange -> {
            try {
                Thread.sleep(2_000); // Chỉ trong test server.
                byte[] body = "ok".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } catch (java.io.IOException ex) {
                // Client có thể đã hủy/đóng connection vì timeout.
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                    + "/slow-headers");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(300))
                    .GET()
                    .build();

            assertThrows(HttpTimeoutException.class,
                    () -> client.send(request,
                            HttpResponse.BodyHandlers.ofString()));
        } finally {
            server.stop(0);
        }
    }
}
```

Test cho thấy **request timeout** khi server chậm trước headers. Nó chưa chứng minh read timeout cho trickle body, không test proxy/TLS và không thay thế load test. Để tránh flaky CI, thời gian slow/timeout có khoảng cách đủ lớn, server và client có cleanup, và test runner cần giới hạn thời gian phù hợp.

### 16.3. Test OkHttp: trickle không vi phạm read-idle nhưng vượt callTimeout

Ví dụ dùng `MockWebServer` thuộc OkHttp 4.x và JUnit Jupiter, với response gửi từng byte định kỳ. Phiên bản OkHttp 5 có thể dùng artifact/package test khác, cần kiểm tra dependency project.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class OkHttpDeadlineTest {

    @Test
    void trickleHitsCallTimeoutDespiteContinuedReads()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setBody("0123456789ABCDEF")
                .throttleBody(1, 200, TimeUnit.MILLISECONDS));
        server.start();

        OkHttpClient client = new OkHttpClient.Builder()
                .readTimeout(600, TimeUnit.MILLISECONDS)
                .callTimeout(900, TimeUnit.MILLISECONDS)
                .build();

        try {
            Request request = new Request.Builder()
                    .url(server.url("/slow-stream"))
                    .build();
            assertThrows(IOException.class, () -> {
                try (Response response =
                        client.newCall(request).execute()) {
                    if (response.body() != null) {
                        response.body().string(); // Đọc đủ body để thử deadline.
                    }
                }
            });
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Ý nghĩa: các byte đến cách nhau 200 ms, ngắn hơn read timeout 600 ms, nhưng 16 bytes cần tổng thời gian lớn hơn call timeout 900 ms; vì vậy **deadline toàn Call** mới có vai trò ngăn slow trickle kéo dài. Test timing cần đủ khoảng chênh, có thể chịu ảnh hưởng scheduling/CI; chạy lặp trên môi trường thực để kiểm chứng độ ổn định.

### 16.4. Test WebClient: timeout operator với server chậm

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class WebClientPublisherTimeoutTest {
    @Test
    void delayedHeadersTriggerMonoTimeout() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setHeadersDelay(2, TimeUnit.SECONDS)
                .setBody("ok"));
        server.start();
        try {
            WebClient client = WebClient.create(
                    server.url("/").toString());
            var publisher = client.get()
                    .uri("/delayed")
                    .retrieve()
                    .bodyToMono(String.class)
                    .timeout(Duration.ofMillis(300));

            StepVerifier.create(publisher)
                    .expectError(java.util.concurrent.TimeoutException.class)
                    .verify(Duration.ofSeconds(5));
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

`StepVerifier` subscribe vào pipeline. `timeout` tạo Reactor error signal; nó không đương nhiên chứng minh token refresh, forward proxy, TLS hay resource cancellation diễn ra theo semantics mong muốn. Để test `Flux`, cần gửi nhiều events với khoảng cách nhỏ hơn/lớn hơn timeout rồi xác minh sự khác biệt giữa **idle timeout và lifetime deadline**.

## 17. Diagnosing production timeout: đừng sửa sai lớp

Một service báo 2% timeout khi gọi API, nhưng không biết nguyên nhân. Trước khi tăng tất cả values, phân loại:

| Quan sát | Nghi ngờ | Hướng xác minh |
| --- | --- | --- |
| Chờ nhiều trước khi bắt đầu connect | Bulkhead/executor/pool lease | Queue age, pool pending, worker active |
| Connect thất bại nhanh | Port/proxy/network route | Connection refused, routing, DNS |
| Connect thường chậm | TCP handshake/route, proxy | Connect latency theo destination |
| TLS handshake thất bại | Certificate, SNI, trust, mTLS | TLS logs an toàn và cert chain |
| TTFB p99 cao | Server processing/gateway queue | Server trace, request ID, response time |
| Body đọc chậm nhưng liên tục | Slow streaming/trickle | Throughput bytes/s và call deadline |
| Read timeout sau headers | Upstream/proxy dừng gửi chunks | Chunk arrival timeline |
| 408/504 tăng | Server/gateway trả status HTTP | HTTP status metrics, gateway access logs |
| Client-side TimeoutException tăng nhưng server vẫn xử lý | Deadline/cancellation phía client | Đối soát operation IDs, idempotency |
| Tăng timeout giúp ít lỗi nhưng queue/phần trăm treo tăng | Đang che upstream hoặc pool contention | Concurrency, queue, request rate và SLA |

### 17.1. Những metrics nên có

- `http.client.attempts` và **logical operation count** riêng, không trộn attempts do retry.
- Latency p50/p95/p99 của HTTP call và workflow end-to-end.
- DNS/connect/TLS/TTFB/body-read latency theo khả năng instrumentation.
- Pool leased/available/pending, queue age, bulkhead rejects.
- `timeout_total` với một tập reason hữu hạn: `pool_lease`, `connect`, `response_read`, `call_deadline`, `workflow_deadline`.
- Retry count, backoff duration, response `429/503` và `Retry-After` handling.
- Số POST outcome unknown cần đối soát.
- Số request bị cancel, số response body chưa đóng/connection không được release nếu đo được.

Không gắn raw URL chứa query nhạy cảm, access token, user ID, correlation ID hoặc payload vào metric labels. Logging timeout phải che `Authorization`, `Cookie`, `Proxy-Authorization`, client secret và error body không kiểm soát.

### 17.2. Không phải mọi latency p99 cao đều do server chậm

Sơ đồ nguyên nhân:

```mermaid
flowchart TD
    A["HTTP client latency p99 tăng"] --> B{"Có request gửi ra wire?"}
    B -- "Chưa" --> C["Admission/worker queue<br/>pool lease, DNS, connect"]
    B -- "Có" --> D{"Đã có response headers?"}
    D -- "Chưa" --> E["TLS/proxy/connect wait<br/>upstream TTFB"]
    D -- "Có" --> F{"Body hoàn tất?"}
    F -- "Chưa" --> G["Slow body, streaming,<br/>read idle/whole-call deadline"]
    F -- "Có" --> H["Parsing, mapping, workflow<br/>retry/polling/backoff"]
```

Đặt một timeout ở **sai lớp** có thể chuyển nguyên nhân thành exception khác mà không khắc phục tải. Ví dụ pool cạn thì tăng response timeout có thể làm mỗi leased connection bị giữ lâu hơn, khiến pending tăng.

## 18. Bài tập tình huống và lời giải định hướng

### Bài 1 — Read timeout 3 giây nhưng download kéo dài 10 phút

Server cứ mỗi 2 giây gửi 1 KB. HTTP client được cấu hình read timeout 3 giây. Download vẫn không dừng.

**Giải thích:** Với socket read timeout theo khoảng im lặng, mỗi lượt đọc vẫn nhận dữ liệu dưới 3 giây. Không có gì mâu thuẫn; cần **deadline tổng download/call**, giới hạn byte và cleanup stream/connection khi hết budget.

### Bài 2 — Ba bước đều có call timeout 5 giây mà SLA là 8 giây

Workflow: lấy token, GET inventory, POST order. Mỗi call có timeout 5 giây; còn backoff 1 giây khi retry.

**Giải thích:** Call timeout chỉ áp dụng từng HTTP Call, không giới hạn tổng workflow. Bắt đầu `TimeBudget(8s)` trước bước đầu, kiểm tra remaining budget trước mỗi call và backoff, chỉ cấp timeout min của per-step cap và remaining budget.

### Bài 3 — Apache pool có 20 connections nhưng 50 requests cùng chờ

`maxConnPerRoute=20`, `connectionRequestTimeout=1s`, `responseTimeout=10s`. Khi tải tăng, requests thứ 21–50 lỗi sau 1 giây.

**Giải thích:** Chúng timeout khi **chờ lease**, có thể chưa gửi request. Tăng responseTimeout không giúp; đo leased/available/pending, body leaks, concurrency và upstream capacity. Đặt bulkhead, tối ưu pool và deadline tổng.

### Bài 4 — Reactor Flux phát event mỗi 9 giây, timeout 10 giây

Một SSE stream tồn tại hai giờ dù đã gọi `.timeout(Duration.ofSeconds(10))`.

**Giải thích:** Với overload `Flux.timeout(Duration)` thông thường, timeout được xét theo khoảng im lặng giữa tín hiệu, không phải tổng đời stream. Nếu muốn hủy sau 60 phút bất kể events, bổ sung lifetime deadline/cancellation riêng, kiểm tra cleanup và recovery cursor.

### Bài 5 — POST thanh toán timeout nhưng tiền đã bị trừ

Client gọi POST payment, có `callTimeout=3s`. Origin ghi nhận thành công ở giây thứ 2, nhưng response đến ở giây thứ 4. Client báo timeout; operator lập tức retry với key khác.

**Giải thích:** Server có thể đã xử lý; retry với key khác tạo giao dịch mới. Đánh dấu outcome unknown, tra cứu payment theo operation ID, dùng idempotency key ổn định và chỉ retry khi provider bảo đảm idempotency.

### Bài 6 — WebClient responseTimeout 5 giây nhưng Mono.timeout 2 giây

API trả headers ở giây thứ 3. Reactor Mono chưa nhận giá trị trước giây 2 và báo TimeoutException.

**Giải thích:** Pipeline-level timeout 2 giây kết thúc trước khi transport response timeout 5 giây có cơ hội phát huy. Điều đó không chứng minh connector sai; hai timers có phạm vi khác nhau. Ghi reason đúng và cân đối budgets, đừng nhầm HTTP 504.

### Bài 7 — Timeout biến mất khi tăng readTimeout nhưng throughput giảm

Sau deploy, nhóm tăng read timeout từ 5 lên 60 giây. Timeout giảm nhưng pool pending và latency p99 tăng rất mạnh.

**Giải thích:** Client giữ connections lâu hơn khi origin chậm. Cần xem upstream capacity, pool saturation, retry amplification và read idle vs total deadline. Có thể cần fail fast/circuit breaker và giới hạn tổng thay vì mở rộng mọi timeout.

### Bài 8 — JDK send trả InputStream nhanh, xử lý body treo

Ứng dụng dùng `BodyHandlers.ofInputStream()`. Method `send` trả response gần như ngay, nhưng vòng lặp đọc stream mất vài phút.

**Giải thích:** Response object đã có không đồng nghĩa body đã đọc hết. Cần đọc có deadline/byte limit, đóng stream trong `try-with-resources`, và kiểm thử slow chunk/slow trickle trên JDK version đang sử dụng.

## 19. Checklist production về response/read/call timeout

### Hiểu đúng semantics

- [ ] Phân biệt **pool lease**, **DNS/connect**, **TLS**, **write**, **response**, **read**, **call** và **workflow** timeout.
- [ ] Xác minh transport và phiên bản cụ thể trước khi kết luận `responseTimeout` hay `readTimeout` đo pha nào.
- [ ] Biết socket read timeout thường giới hạn **khoảng im lặng**, không phải thời gian đọc toàn body.
- [ ] Biết `Flux.timeout(Duration)` thường kiểm soát **khoảng cách giữa tín hiệu**, không phải tổng đời SSE stream.
- [ ] Không nhầm HTTP 408/504 với exception timeout phía client.
- [ ] Không xem một `202 Accepted` hay HTTP response hoàn tất là business job hoàn tất.

### Thiết kế thời gian

- [ ] Có business/workflow deadline đo end-to-end, bắt đầu trước queue/token refresh.
- [ ] Mỗi retry/HTTP Call dùng **remaining time budget**, không reset toàn SLA.
- [ ] Timeout nối với cancellation, cleanup và error classification rõ ràng.
- [ ] Có giới hạn byte/body, memory/disk quota và stream lifecycle.
- [ ] Có bulkhead, pool lease timeout và queue cap để không chờ vô hạn trước network.
- [ ] Có retry budget, backoff/jitter và chính sách `Retry-After` phù hợp deadline.
- [ ] Không retry POST có side effect thiếu idempotency/đối soát; phân biệt outcome unknown.

### Cấu hình theo client

- [ ] **JDK HttpClient:** phân biệt `HttpClient.connectTimeout` và `HttpRequest.timeout`; test body handler streaming.
- [ ] **OkHttp:** cấu hình `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout` và đóng `Response` đúng cách.
- [ ] **Apache HC5:** phân biệt `connectionRequestTimeout`, connect config, response timeout, pool ownership.
- [ ] **Spring RestClient/RestTemplate:** biết `ClientHttpRequestFactory` thực tế và hành vi timeout của transport bên dưới.
- [ ] **WebClient/Reactor Netty:** phân biệt connector `responseTimeout` với Reactor `Mono/Flux.timeout`; giữ pipeline non-blocking.
- [ ] Với mọi client: TLS, proxy/CONNECT, DNS và redirect được kiểm thử theo đường mạng production.

### Kiểm thử và vận hành

- [ ] Có test slow headers, slow body, trickle body, response rất lớn, reset socket và pool saturation.
- [ ] Test không dựa vào Internet công cộng hoặc timing quá sát dẫn đến flaky CI.
- [ ] Theo dõi separate HTTP attempts và logical operations, latency, pool pending/leased và timeout reasons.
- [ ] Ghi nhận metrics/debug mà không lộ Authorization, Cookie, PII hoặc raw error body.
- [ ] Xác minh cleanup khi cancel/timeout: không giữ response stream/connection/worker vô hạn.
- [ ] Có đường đối soát khi timeout xảy ra sau POST đã gửi.
- [ ] Có playbook phân biệt **chưa gửi request**, **đã gửi nhưng chưa nhận headers**, **đang đọc body**, **đang parse**, **đang chờ workflow**.

**Kết luận:** `response timeout`, `read timeout` và `whole-call timeout` chỉ giống nhau ở mục đích chung là tránh chờ vô hạn; **phạm vi đo và điều kiện kích hoạt rất khác nhau**. Read timeout thường phát hiện khoảng im lặng giữa các lần đọc, response timeout tùy transport và không phải deadline tổng phổ quát, còn call timeout chỉ bao phủ một Call theo thư viện. Để một HTTP client thực sự tin cậy, cần **deadline của toàn thao tác nghiệp vụ**, ngân sách còn lại cho từng attempt, giới hạn pool/queue, cancellation đúng nghĩa và kiểm thử mạng cố ý chậm — đồng thời nhớ rằng **timeout phía client không chứng minh server chưa xử lý request**.
