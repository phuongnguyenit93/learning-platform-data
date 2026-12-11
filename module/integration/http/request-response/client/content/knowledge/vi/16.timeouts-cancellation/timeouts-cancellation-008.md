# Phân biệt client ngừng chờ với máy chủ ngừng xử lý

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy không chỉ biết tạo URI, header, method và body. Nó còn phải phân loại lỗi phản hồi, xác thực, timeout, retry, quản lý kết nối và giải thích **một yêu cầu đã được hệ thống đích xử lý đến đâu** khi mạng bất thường. Đây là điều đặc biệt quan trọng với POST thanh toán, tạo đơn hàng, gửi lệnh vận chuyển và bất kỳ thao tác nào tạo tác dụng phụ.

Bài thuộc chương **Timeout và hủy**. Trọng tâm là một phân biệt dễ bị bỏ qua:

> **Client không còn chờ, không còn nhận response hoặc đã hủy HTTP call _không đồng nghĩa_ máy chủ đã dừng xử lý hoặc đã hoàn tác dữ liệu.** Timeout/cancellation là thông tin về vòng đời và mức độ quan sát ở một phía; kết quả nghiệp vụ ở phía server cần được xác minh bằng một cơ chế riêng.

Chúng ta sẽ lần theo đường đi của một request, phân biệt các lớp timeout và cancellation, thực hành JDK HttpClient, Spring RestClient/WebClient, OkHttp, thảo luận HTTP/1.1 và HTTP/2, rồi dùng HTTP test server thật để chứng minh **server đã ghi nhận thao tác dù client nhận lỗi timeout**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích rõ **client-side timeout**, **cancellation** và **server-side cancellation** là ba hiện tượng khác nhau.
2. Xác định các điểm trong vòng đời request mà client có thể mất khả năng biết kết quả server.
3. Phân biệt connect timeout, chờ connection pool, write timeout, response/read timeout, call timeout và **deadline tổng**.
4. Hiểu ý nghĩa giới hạn của `CompletableFuture.cancel(...)`, `Call.cancel()`, Reactor `cancel`/`timeout` và ngắt Java thread.
5. Giải thích việc đóng TCP connection, reset HTTP/2 stream hoặc cancel subscription **không tự rollback database transaction**.
6. Thiết kế quy trình cho **kết quả chưa xác định** sau POST, dùng idempotency key, transaction/operation ID, status query và đối soát.
7. Quyết định khi nào GET có thể retry và khi nào POST/PATCH không được thử lại mù quáng.
8. Kiểm thử bằng local HTTP server rằng client timeout không chứng minh server chưa xử lý.
9. Quan sát log, trace và metric xuyên client/gateway/server để phân biệt lỗi network với kết quả nghiệp vụ.
10. Đưa ra chính sách timeout, hủy và phục hồi đúng cho các tích hợp có yêu cầu nhất quán cao.

## 2. Một request có nhiều vòng đời song song

Hãy hình dung client gọi `POST /v1/payments`:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway / Proxy
    participant S as Payment service
    participant DB as Database
    C->>G: POST /payments + request body
    G->>S: Chuyển tiếp yêu cầu
    S->>DB: Ghi giao dịch
    DB-->>S: COMMIT thành công
    Note over S: Giao dịch đã tồn tại
    C--xG: Client hết thời gian chờ / hủy
    S-->>G: HTTP 201 (không đến được client)
    Note over C: Chỉ biết không nhận được kết quả
    Note over DB: Giao dịch KHÔNG tự biến mất
~~~

Ở thời điểm client timeout:

- **Trạng thái phía client:** cuộc gọi đã thất bại theo ngân sách thời gian của caller.
- **Trạng thái truyền tải:** HTTP exchange/connection có thể bị hủy hoặc đóng; một gateway có thể tiếp tục hoặc dừng chuyển tiếp tùy implementation.
- **Trạng thái phía server:** thread/task/reactive pipeline có thể vẫn đang chạy, đã hoàn tất hoặc bị hủy tùy thời điểm và khả năng phát hiện disconnect.
- **Trạng thái dữ liệu:** transaction có thể đã **commit**, còn đang xử lý, đã rollback do lỗi riêng của server, hoặc chưa bắt đầu.

Không thể từ một `SocketTimeoutException` duy nhất suy ra kết quả của cả bốn trạng thái.

### 2.1. Vì sao đây là vấn đề nghiêm trọng?

Nếu client thấy timeout rồi lập tức retry POST với ID giao dịch mới, hệ thống có thể tạo **hai** thanh toán. Nếu client kết luận giao dịch thất bại và thông báo “chưa thanh toán”, người dùng có thể thao tác lại dù tiền đã bị trừ. Nếu hệ thống lưu trạng thái “FAILED” chỉ vì HTTP timeout, dữ liệu của bạn có thể mâu thuẫn với đối tác.

Với những thao tác này, kết quả đúng sau lỗi mơ hồ thường là:

**`UNKNOWN` / `PENDING_VERIFICATION` / `OUTCOME_UNCERTAIN`**, không phải `SUCCESS` cũng không phải `FAILED`.

Một bước tiếp theo có thể là tra cứu trạng thái theo operation ID, idempotency key hoặc thực hiện quy trình đối soát.

## 3. Ba khái niệm phải tách biệt

| Khái niệm | Từ góc nhìn nào? | Nó xác nhận điều gì? | Nó **không** xác nhận điều gì? |
| --- | --- | --- | --- |
| **Client timeout** | Caller/HTTP client | Kết quả chưa tới trước một thời hạn | Server chưa nhận request, chưa commit, đã dừng |
| **Client cancellation** | Caller hoặc subscriber | Caller không còn muốn tiếp tục call/stream | Server đã nhận và thực hiện lệnh hủy nghiệp vụ |
| **Network disconnect/reset** | TCP/HTTP transport | Đường trao đổi dữ liệu bị đóng/ngắt ở một điểm | Mọi tầng upstream lập tức ngừng xử lý |
| **Server cancellation** | Server framework/application | Một tác vụ được yêu cầu hủy hoặc ngừng công việc còn lại | Công việc đã commit trước đó được rollback |
| **Transaction rollback** | Database/business transaction | Thay đổi trong phạm vi transaction bị hoàn tác theo cơ chế DB | Mọi side effect ngoài DB đều được hoàn tác |
| **Business operation cancelled** | Domain API | Nghiệp vụ được chuyển sang trạng thái hủy hợp lệ | HTTP call ban đầu chưa từng được nhận |

**Hủy HTTP call** và **gọi một API hủy nghiệp vụ** là hai hành động khác nhau. Ví dụ hủy kết nối tới `POST /shipments` không tương đương gọi `POST /shipments/{id}/cancel` theo hợp đồng vận chuyển.

### 3.1. “Không chờ nữa” khác “đã ra lệnh server ngừng”

Một số cơ chế client chỉ dừng thời gian chờ và phát lỗi cho caller. Một số cơ chế còn chủ động đóng socket hoặc hủy HTTP exchange. Mức độ dừng thực tế tùy API, transport, proxy và thời điểm gửi. **Không được lấy tên method `cancel()` làm bằng chứng server đã rollback.**

### 3.2. “Server được báo disconnect” cũng chưa đủ

Ngay cả khi server phát hiện peer disconnect:

1. Server có thể **chưa kiểm tra** tín hiệu disconnect trong lúc xử lý CPU/DB.
2. Transaction có thể đã commit **trước** khi tín hiệu tới.
3. Server có thể cần tiếp tục xử lý để đảm bảo tính nhất quán hoặc hoàn thành outbox event.
4. Việc hủy một coroutine/`Publisher` có thể ngăn bước tiếp theo nhưng không đảo ngược tác dụng phụ đã hoàn tất.
5. Lời gọi tới một dependency thứ ba có thể tiếp tục vì không nhận cancellation context.

Muốn dừng server-side operation có thể cần API hủy riêng, trạng thái hủy bền vững, kiểm tra cancellation hợp tác và transaction/compensation phù hợp.

## 4. Những thời điểm client có thể mất thông tin

~~~mermaid
flowchart TD
    A["Bắt đầu HTTP call"] --> B{"Lỗi xảy ra ở đâu?"}
    B --> C["Trước khi có kết nối TCP"]
    B --> D["Trong khi gửi request"]
    B --> E["Sau khi server nhận body"]
    B --> F["Sau server COMMIT, trước response"]
    B --> G["Sau response headers, đang đọc body"]
    C --> H["Chưa thấy server đích xử lý từ call này; cần xác minh đường đi"]
    D --> I["Có thể nhận một phần request"]
    E --> J["Server có thể đang xử lý hoặc đã xử lý"]
    F --> K["Side effect có thể đã hoàn tất"]
    G --> L["Status có thể đã biết, body/kết quả chi tiết chưa đủ"]
    H --> M["Policy phục hồi theo loại thao tác"]
    I --> M
    J --> M
    K --> M
    L --> M
~~~

| Điểm lỗi | Client thường nhìn thấy | Điều có thể đã xảy ra phía server | Phản ứng phù hợp |
| --- | --- | --- | --- |
| Chờ lấy connection từ pool | Pool acquire timeout | Request **chưa ra khỏi client** trong lần thử này | Giảm tải/queue, không retry ngay vô hạn |
| TCP connect không thành công | Connect exception/timeout | Thường chưa thiết lập được connection tới origin đích | Kiểm tra DNS/TCP/proxy; retry GET có budget |
| TLS handshake thất bại | SSL exception | Có thể chưa có HTTP request hoàn chỉnh | Sửa certificate/trust/config, không retry mù |
| Đang ghi request body | Write/reset/connection failure | Server có thể nhận một phần body | Kiểm tra contract upload và idempotency |
| Server đã đọc body nhưng chậm | Read/response timeout | Server có thể xử lý, commit hoặc bị lỗi nội bộ | Với POST, đánh dấu kết quả chưa rõ |
| Server đã commit, response mất | Timeout/reset | **Tác dụng phụ đã xảy ra** | Tra cứu theo key/ID hoặc đối soát |
| Đã nhận headers, lỗi đọc body | Read timeout/stream error | Server có thể đã hoàn tất nghiệp vụ | Giữ status/trace, không suy body rỗng nghĩa thất bại |
| Caller hủy subscription | Cancel signal | Server có thể tiếp tục hoặc ngừng theo cơ chế hợp tác | Dọn tài nguyên client, kiểm tra server state nếu cần |

**Quan sát phía client chỉ cung cấp cận dưới thông tin**, không phải ảnh chụp trạng thái server. Cần tách “lỗi network” khỏi “kết quả nghiệp vụ thất bại”.

## 5. Các loại timeout không được đánh đồng

| Timeout | Phạm vi thông thường | Ví dụ API | Ý nghĩa khi hết hạn |
| --- | --- | --- | --- |
| **Pool acquire timeout** | Chờ lấy connection rảnh từ pool | Apache `connectionRequestTimeout`, Reactor Netty `pendingAcquireTimeout` | Không lấy được slot đúng hạn |
| **DNS timeout / resolution** | Phân giải tên miền | Tùy resolver/engine | Chưa xác định route hoặc không phân giải được |
| **TCP connect timeout** | Mở kết nối TCP mới | JDK `connectTimeout`, OkHttp `connectTimeout` | TCP connection chưa thành công theo hạn mức |
| **TLS handshake timeout** | Thương lượng TLS | Cấu hình SSL/connector | Chưa có phiên TLS hoàn chỉnh |
| **Write timeout** | Chờ ghi dữ liệu request | OkHttp `writeTimeout` | Không hoàn thành ghi trong budget; server có thể nhận một phần |
| **Read/response timeout** | Chờ response hoặc dữ liệu đọc | Apache `responseTimeout`, Reactor Netty `responseTimeout`, OkHttp `readTimeout` | Chưa nhận dữ liệu mong muốn đúng hạn |
| **Per-call timeout** | Một HTTP call, có thể gồm nhiều pha | OkHttp `callTimeout`, JDK `HttpRequest.timeout` | HTTP call chưa hoàn tất trước hạn |
| **Reactive timeout** | Chờ tín hiệu publisher/giữa các tín hiệu tùy toán tử | Reactor `Mono.timeout`, `Flux.timeout` | Publisher bị chuyển thành error/cancellation theo semantics toán tử |
| **Business deadline** | Toàn bộ thao tác gồm retries, backoff và kiểm tra trạng thái | Tầng service/orchestration | Không tiếp tục chờ/thử gửi ngoài thời gian được phép |

Không có một cài đặt “timeout=3s” áp dụng chính xác cho tất cả client libraries và mọi loại lỗi. **Connect timeout không phải total deadline**. **Read timeout** cũng không chứng minh server chưa thực hiện side effect.

### 5.1. Ví dụ ngân sách tổng

Giả sử người dùng chờ tối đa **6 giây** cho thao tác tra cứu. Một policy hợp lý có thể là:

- Dành tối đa 300 ms cho pool acquire.
- Dành tối đa 800 ms cho connect nếu cần mở connection mới.
- Dành ngân sách còn lại cho response/đọc body.
- Cho phép một lần retry GET **chỉ khi còn đủ thời gian**, có backoff.
- Không bắt đầu retry nếu deadline đã hết.

Đây là ví dụ minh họa, **không phải** cấu hình lý tưởng cho mọi đối tác. Khi có 3 attempts, mỗi attempt có response timeout 5 giây, cộng backoff, tổng thời gian có thể vượt 15 giây nếu không có business deadline.

### 5.2. Deadline nên đo bằng đồng hồ đơn điệu

Đối với thời gian đã trôi qua trong cùng một JVM, dùng `System.nanoTime()` để đo duration; không dùng giờ hệ thống mà người quản trị/NTP có thể chỉnh để tính khoảng thời gian đã dùng:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

long budgetNanos = Duration.ofSeconds(6).toNanos();
long started = System.nanoTime();

// Trước một attempt mới:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new IllegalStateException("Business deadline exceeded");
}

long remainingMillis =
        TimeUnit.NANOSECONDS.toMillis(remaining);
~~~

Lưu ý: conversion sang milliseconds có thể cho `0` khi còn dưới một mili-giây; cần xử lý trường hợp đó theo API timeout cụ thể, không tùy tiện truyền `0` nếu thư viện hiểu đó là “không timeout”.

### 5.3. Deadline qua nhiều service

Một request có thể qua API gateway → order service → payment service → database. Nếu mỗi tầng tự bắt đầu đồng hồ 30 giây, người dùng có thể chờ dài hơn nhiều so với SLA.

Thay vào đó, service nên biết **ngân sách còn lại** và chuyển timeout phù hợp cho downstream. Nếu truyền deadline qua header như `X-Request-Deadline`, chỉ tin nguồn đã xác thực và xác minh định dạng; tránh để caller không tin cậy yêu cầu deadline vô hạn. Deadline liên service cũng cần cân nhắc clock skew khi dùng absolute timestamp.

## 6. HTTP/1.1, HTTP/2 và dấu hiệu hủy ở mạng

### 6.1. HTTP/1.1: đóng TCP không rollback DB

Khi client hủy, HTTP engine có thể đóng TCP socket hoặc làm request kết thúc với lỗi. Server có thể nhận được EOF, exception khi đọc/ghi hoặc chỉ phát hiện disconnect khi gửi response.

Tuy nhiên, nếu server **đã chạy một câu lệnh COMMIT** trước lúc thử ghi response, TCP close không tự gửi lệnh ROLLBACK tới database. Server có thể log “broken pipe” khi ghi response **sau khi** nghiệp vụ đã hoàn thành.

Một response bị mất có thể được mô tả:

~~~text
t0  Client gửi POST /payments
t1  Server đọc đủ body
t2  Server COMMIT payment 123
t3  Client read timeout, đóng connection
t4  Server ghi HTTP 201 -> lỗi socket / peer gone
t5  Client chỉ thấy timeout; payment 123 vẫn tồn tại
~~~

### 6.2. HTTP/2: RST_STREAM không phải hủy nghiệp vụ

HTTP/2 cho phép hủy **một stream** bằng `RST_STREAM` mà không nhất thiết đóng toàn bộ TCP connection. Frame này báo stream bị hủy ở tầng giao thức; **không là transaction rollback protocol**.

Tương tự, GOAWAY chỉ dẫn về trạng thái connection/stream processing và không phải bằng chứng mọi request đã/ chưa được commit. Khi cần retry sau mất kết nối HTTP/2, vẫn phải xem liệu stream đã được xử lý chưa và loại thao tác có idempotent không.

### 6.3. Proxy, load balancer và gateway làm tín hiệu phức tạp hơn

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> S["App server"]
    S --> D["Database / queue"]
    C -. "timeout / disconnect" .x G
    G -. "có thể vẫn chuyển tiếp" .-> S
    S -. "có thể vẫn xử lý" .-> D
~~~

Một gateway có thể:

- Phát `504 Gateway Timeout` cho client trong khi downstream đã nhận và tiếp tục xử lý.
- Tự đóng upstream connection hoặc phát tín hiệu hủy, tùy cấu hình.
- Ghi access log dạng `499` trong Nginx khi client đóng connection sớm. **499 không phải HTTP status chuẩn** và không chứng minh server đã rollback.
- Trả `408 Request Timeout` khi chờ client cung cấp request đúng hạn, nhưng **408 cũng không phải bằng chứng tổng quát về mọi tác dụng phụ** trong toàn hệ thống.

Các status này giúp điều tra **đường truyền và timeout tại một hop**, không thay thế trạng thái nghiệp vụ.

## 7. Khi nào cancellation thực sự có thể giúp server dừng?

Một số server framework và database driver hỗ trợ hủy hợp tác. Ví dụ một reactive request bị hủy có thể gửi signal cancel xuống pipeline, hoặc một JDBC statement có API cancel. Nhưng:

1. Tác vụ phải **hỗ trợ cancellation**.
2. Tín hiệu phải được **truyền qua đầy đủ các tầng**.
3. Tác vụ phải **chưa qua điểm không thể đảo ngược**.
4. Transaction cần có semantics rollback đúng khi dừng.
5. Side effect ngoài transaction (gửi email, publish event, gọi bên thứ ba) cần cơ chế **compensation** riêng.

Do vậy, nên thiết kế cancellation thành một **domain contract** nếu sản phẩm cần hủy nghiệp vụ:

~~~text
POST   /v1/jobs                 -> 202 Accepted, operationId=J
GET    /v1/jobs/J               -> PENDING | RUNNING | SUCCEEDED | FAILED
POST   /v1/jobs/J/cancel        -> yêu cầu hủy (nếu còn được phép)
GET    /v1/jobs/J               -> CANCELLING | CANCELLED | SUCCEEDED | ...
~~~

Phản hồi của `POST /cancel` cũng cần được hiểu chính xác: **“đã nhận yêu cầu hủy” không đồng nghĩa tác vụ chắc chắn bị hủy**. Hủy có thể đến quá muộn, bị từ chối hoặc cần bước compensation.

## 8. JDK HttpClient: timeout, cancel và kết quả không chắc chắn

JDK `java.net.http.HttpClient` hỗ trợ request timeout và API bất đồng bộ. Với Java 17+, có thể cấu hình `HttpClient.connectTimeout(...)` và `HttpRequest.Builder.timeout(...)`.

### 8.1. Connect timeout không giống request timeout

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/orders/A-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

`connectTimeout` áp dụng cho nỗ lực thiết lập kết nối mới, không phải mỗi request khi dùng connection có sẵn. `HttpRequest.timeout` đặt giới hạn thời gian xử lý **HTTP request** ở JDK HttpClient, nhưng không phải deadline cho nhiều `send(...)` nếu tầng ứng dụng tự retry.

### 8.2. Hủy CompletableFuture không phải API rollback

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

// Ở một điểm khác trong code, caller không còn cần kết quả:
boolean cancelled = pending.cancel(true);
~~~

Trong JDK HttpClient, việc hủy future do `sendAsync` trả về **có thể khiến implementation cố gắng hủy HTTP exchange đang diễn ra**. Cách hủy, thời điểm gửi tín hiệu và tác động đến socket/stream phụ thuộc JDK/transport. `cancel(true)` không có nghĩa server đã hoàn tác nghiệp vụ. Với các future tầng ngoài được tạo bằng `thenApply`, `orTimeout` hoặc `completeOnTimeout`, cũng **không được mặc định suy ra** tầng HTTP underlying đã bị dừng giống nhau.

**Điểm cần đo:** nếu client đã gửi request mà future bị cancel, server access log/transaction state có thể vẫn ghi nhận request thành công.

### 8.3. InterruptedException không chứng minh server dừng

~~~java
try {
    HttpResponse<String> result =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    System.out.println(result.statusCode());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Dừng workflow phía caller.
    // Không gắn trạng thái "server đã rollback".
}
~~~

Với `send(...)` đồng bộ, ngắt thread có thể khiến implementation cố hủy exchange; điều đó **không bảo đảm** server chưa nhận hoặc chưa xử lý request. Phải giữ interrupt flag để tầng ngoài biết workflow đã bị ngắt.

### 8.4. Body streaming làm điểm kết thúc khác nhau

Nếu dùng `BodyHandlers.ofInputStream()`, `send(...)` có thể trả về `HttpResponse<InputStream>` trước khi body được đọc xong. Caller phải **đọc hoặc đóng InputStream** đúng vòng đời:

~~~java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (var input = response.body()) {
    // Xử lý stream theo chunks, có giới hạn bytes.
}
~~~

Đóng stream sớm có thể hủy phần dữ liệu chưa đọc và ảnh hưởng connection reuse, **không là tín hiệu rollback** cho server. Nếu dùng `BodyHandlers.ofString()`, body đã được đọc thành String trước khi `send` trả, nhưng cần giới hạn kích thước response ở cấp phù hợp.

## 9. Ví dụ server đã commit dù client timeout — Java 17+ chạy độc lập

Đây là bài thử quan trọng nhất của chương. Ta tạo một HTTP server loopback thật bằng JDK `HttpServer`. Khi nhận POST, server **tăng bộ đếm side effect trước**, rồi **giữ response** bằng latch. Client dùng JDK HttpClient với request timeout ngắn. Sau khi client báo timeout, phép thử kiểm tra bộ đếm server vẫn bằng `1`.

### 9.1. Mã kiểm thử

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ClientTimeoutDoesNotUndoServerWork {

    public static void main(String[] args) throws Exception {
        AtomicInteger committed = new AtomicInteger(0);
        CountDownLatch requestReceived = new CountDownLatch(1);
        CountDownLatch allowResponse = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        var serverExecutor = Executors.newCachedThreadPool();
        server.setExecutor(serverExecutor);

        server.createContext("/payments", exchange -> {
            try {
                // Đọc request body rồi mô phỏng side effect đã commit.
                exchange.getRequestBody().readAllBytes();
                committed.incrementAndGet();
                requestReceived.countDown();

                // Cố ý không trả response ngay.
                if (!allowResponse.await(4, TimeUnit.SECONDS)) {
                    exchange.close();
                    return;
                }

                byte[] body = "created".getBytes(
                        StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(201, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (IOException connectionGone) {
                // Client có thể đã ngắt socket khi timeout.
                // Side effect phía trên KHÔNG tự biến mất.
                exchange.close();
            }
        });

        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/payments");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(700))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"orderId\":\"A-42\",\"amount\":1000}"))
                    .build();

            var future = client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString());

            if (!requestReceived.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Server chưa nhận request");
            }

            try {
                // Response đang bị giữ, client sẽ hết request timeout.
                future.get(3, TimeUnit.SECONDS);
                throw new AssertionError(
                        "Kỳ vọng client timeout trước response");
            } catch (ExecutionException wrapped) {
                if (!(wrapped.getCause()
                        instanceof HttpTimeoutException)) {
                    throw wrapped; // Không che lỗi không mong đợi.
                }
                System.out.println("Client observed timeout");
            }

            if (committed.get() != 1) {
                throw new AssertionError(
                        "Server side effect phải bằng 1");
            }

            System.out.println(
                    "Server side effect still exists: "
                    + committed.get());
        } finally {
            allowResponse.countDown();
            server.stop(0);
            serverExecutor.shutdownNow();
        }
    }
}
~~~

Chạy với Java 17+ và module `jdk.httpserver` nếu dùng Java Module System. Ví dụ sử dụng `AtomicInteger` để **mô phỏng một side effect đã commit**, **không** chứng minh database transaction cụ thể có semantics tương tự. Với test thật cho thanh toán, thay bộ đếm bằng transaction store/status endpoint giả lập.

**Kết quả mong đợi:** client nhận `HttpTimeoutException` sau khi server đã nhận body; bộ đếm side effect phía server vẫn là `1`. Khi server cố trả `201` sau đó, nó có thể nhận lỗi ghi socket vì client đã ngắt kết nối — và điều đó **không hoàn tác bộ đếm**.

**Không đánh đồng test này với bảo đảm tuyệt đối:** timing của socket/OS/CI có thể dao động; khi chạy trong CI tải nặng, tăng khoảng cách timeout/latch chờ để giảm flaky. Test chứng minh tình huống **có thể xảy ra**, không khẳng định **mọi** timeout đều xảy ra sau commit.

### 9.2. Vì sao test này mạnh hơn mock exception?

Nếu chỉ mock `HttpClient.send(...)` để ném `HttpTimeoutException`, ta chưa cho thấy server đã nhận request. Ở đây:

- HTTP request thực sự đi qua TCP loopback.
- Server xử lý request body.
- Server **thực hiện side effect mô phỏng trước khi response**.
- Client hết thời gian chờ trước khi nhận response.
- Side effect vẫn tồn tại độc lập với trạng thái future.

Đây là một **integration test về sự độc lập giữa client result và server state**.

## 10. Spring RestClient/Apache HttpClient: timeout không tự đồng bộ trạng thái

Spring `RestClient` là API fluent **đồng bộ**. `ClientHttpRequestFactory`/engine bên dưới quyết định các timeout và nhiều hành vi hủy thực tế. Khi dùng Apache HttpClient 5, cần phân biệt pool acquire timeout, connect timeout, response timeout và business deadline.

### 10.1. Cấu hình rõ ràng cho một HTTP client

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.util.Timeout;

import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RequestConfig config = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setDefaultRequestConfig(config)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

// Trong ứng dụng thật: apache là tài nguyên dùng chung,
// được đóng khi application shutdown.
~~~

`connectionRequestTimeout` giới hạn chờ lấy connection từ pool, **không phải TCP connect timeout**. `responseTimeout` giới hạn thời gian chờ phản hồi theo semantics Apache HttpClient 5; nó **không bảo đảm** toàn bộ nghiệp vụ (gồm retries ở tầng service) kết thúc trong ba giây. Kết nối TLS/connect cần cấu hình tại các lớp connection manager/connection config tương ứng với phiên bản HttpClient 5.

### 10.2. Kịch bản POST tạo đơn

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

record CreateOrder(String sku, int quantity) {}

String key = "create-order-A42"; // Ví dụ; production tạo key duy nhất.

try {
    var response = restClient.post()
            .uri("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", key)
            .body(new CreateOrder("CA-PHE", 2))
            .retrieve()
            .toBodilessEntity();

    System.out.println("HTTP " + response.getStatusCode().value());
} catch (RestClientResponseException httpError) {
    // Đã nhận một HTTP status lỗi. Phân loại theo response/contract.
    System.out.println("HTTP status " +
            httpError.getStatusCode().value());
} catch (ResourceAccessException networkError) {
    // Không đủ bằng chứng kết luận server đã hoặc chưa tạo đơn.
    // Chuyển trạng thái nghiệp vụ sang PENDING_VERIFICATION.
    System.out.println("Outcome uncertain: query by key " + key);
}
~~~

**Đừng dùng catch chung để tự động POST lại**. Với `ResourceAccessException`, có thể cần tra cứu `GET /orders/by-request-id/{key}` hoặc một endpoint reconciliation đã được đối tác thỏa thuận. Header `Idempotency-Key` chỉ có hiệu lực nếu **server thực thi đúng** quy tắc chống trùng.

Tương tự, khi một thread blocking bị interrupt vì caller không chờ nữa, không thể suy ra Apache HTTP engine hoặc server đã dừng ngay. Không trả `FAILED` cho business transaction chỉ vì caller bị timeout; tách **trạng thái call** và **trạng thái nghiệp vụ**.

### 10.3. Response body và pool lifecycle

Khi nhận response headers mà chưa tiêu thụ body, connection có thể tiếp tục bị giữ. Nếu ứng dụng dùng `exchange(...)` hoặc API Apache cấp thấp, phải đọc/đóng body trong scope phù hợp. Một connection bị đóng khi timeout có thể không được tái sử dụng; các requests sau có thể cần mở connection mới. **Tăng pool size không khắc phục được việc request bị phát lại không an toàn.**

## 11. Spring WebClient/Reactor: timeout phát cancellation, không tạo rollback

`WebClient` dùng reactive pipeline. `Mono.timeout(...)` phát error khi publisher không phát tín hiệu theo điều kiện timeout và thường **cancel upstream subscription**. Reactor Netty có thể dừng exchange/đóng stream/socket tùy thời điểm. Nhưng **cancellation signal phía client không phải transaction rollback tại server**.

### 11.1. Ví dụ Mono timeout

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

Mono<String> payment = webClient.post()
        .uri("/v1/payments")
        .header("Idempotency-Key", "payment-order-A42")
        .bodyValue(java.util.Map.of(
                "orderId", "A-42", "amount", 1000))
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(2));

// Subscription sẽ bắt đầu HTTP exchange.
// Timeout không chứng minh server chưa xử lý request.
~~~

Khi timeout, downstream nhận error; upstream publisher thường nhận cancel. Một server đã commit thanh toán trước khi nhận cancel **không tự rollback**.

### 11.2. Quan sát error và cancel ở hai vị trí khác nhau

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<String> source = webClient.get()
        .uri("/v1/orders/A-42")
        .retrieve()
        .bodyToMono(String.class)
        .doFinally(signal -> {
            // Callback đặt TRƯỚC timeout thường thấy CANCEL
            // khi timeout phía dưới hủy source.
            if (signal == SignalType.CANCEL) {
                System.out.println("Upstream subscription cancelled");
            }
        });

Mono<String> timed = source
        .timeout(Duration.ofMillis(500))
        .doOnError(error ->
                System.out.println(
                        "Caller sees " + error.getClass().getSimpleName()));
~~~

Ở đây **một operator có thể quan sát cancellation trong khi operator khác thấy timeout error**. Đó là lifecycle **reactive subscription**; không phải bằng chứng task ở server đã dừng. Nếu client cần chứng minh server cancellation, cần server-side instrumentation và domain status.

### 11.3. Timeout của connector và timeout của Reactor khác nhau

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .baseUrl("https://api.partner.example")
        .build();
~~~

- `responseTimeout` của Reactor Netty liên quan thời gian chờ response I/O theo transport.
- `Mono.timeout(...)` là timeout của **publisher**, không giống network-specific timeout.
- Pool pending acquire, TCP connect, TLS handshake có timeout/configuration riêng.
- Nếu `retryWhen(...)` nằm **bên ngoài** `timeout` hoặc ngược lại, phạm vi thời gian và số subscriptions có thể khác.

Ví dụ:

~~~java
Mono<String> perAttempt = makeGetPublisher()
        .timeout(Duration.ofSeconds(2))
        .retryWhen(retrySpec); // Timeout được áp dụng lại mỗi attempt.

Mono<String> totalBudget = makeGetPublisher()
        .retryWhen(retrySpec)
        .timeout(Duration.ofSeconds(5)); // Bao phủ chuỗi retry.
~~~

`makeGetPublisher()` và `retrySpec` là **tên minh họa**: trong ứng dụng thật phải khai báo source HTTP publisher và policy retry có giới hạn, filter theo lỗi phù hợp, backoff/jitter. Code cho thấy **vị trí operator thay đổi semantics deadline**; không nên copy riêng đoạn này như chương trình hoàn chỉnh.

### 11.4. Flux streaming: hủy một luồng không hủy side effect đã hoàn thành

~~~java
Flux<String> firstTen = webClient.get()
        .uri("/v1/stream")
        .retrieve()
        .bodyToFlux(String.class)
        .take(10);
~~~

Khi đã nhận 10 phần tử, `take(10)` có thể hủy upstream và khiến transport không đọc hết body. Server có thể nhận tín hiệu stream reset hoặc write failure, nhưng công việc đã thực hiện trước đó vẫn có thể tồn tại.

Với raw `DataBuffer`, cần tuân thủ ownership/release khi xử lý trực tiếp, kể cả trường hợp error/cancel. Không giữ `ClientResponse` hoặc raw body stream ra ngoài scope `exchangeToMono/exchangeToFlux` rồi mong tiếp tục đọc sau khi framework giải phóng.

### 11.5. Đừng block event loop

Không gọi `block()` hoặc `Thread.sleep()` trên Reactor Netty event loop chỉ để “đợi server hủy”. Những thao tác blocking có thể làm nhiều calls khác cùng timeout, khiến sự cố lan rộng. Nếu phải thực hiện thao tác blocking, dùng boundary/scheduler thích hợp hoặc chọn Spring `RestClient` khi ứng dụng thực sự đồng bộ.

## 12. OkHttp: Call.cancel và callTimeout

Trong OkHttp, mỗi `Call` dùng để thực hiện một logical HTTP call. `Call.cancel()` có thể khiến transport ngừng tiếp tục exchange và trả lỗi cho caller; `callTimeout` giới hạn tổng thời gian của **một Call**. Nhưng không có API nào trong số đó được định nghĩa là “hủy transaction ở server”.

### 12.1. Code minh họa

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(1, TimeUnit.SECONDS)
        .readTimeout(2, TimeUnit.SECONDS)
        .callTimeout(3, TimeUnit.SECONDS)
        .build();

Request request = new Request.Builder()
        .url("https://api.partner.example/v1/orders/A-42")
        .get()
        .build();

Call call = client.newCall(request);

try (Response response = call.execute()) {
    System.out.println(response.code());
    if (response.body() != null) {
        String body = response.body().string();
        System.out.println("Chars " + body.length());
    }
}
// Một thread/owner khác có thể gọi call.cancel();
// điều này không chứng minh server đã ngừng xử lý.
~~~

`Call` là one-shot; không gọi lại `execute()` trên cùng object sau khi timeout/cancel. Nếu retry ở tầng ứng dụng, tạo Call mới và kiểm tra idempotency/body replayability.

### 12.2. Bốn timeout của OkHttp

| Setting | Mục tiêu | Cảnh báo |
| --- | --- | --- |
| `connectTimeout` | Thiết lập kết nối TCP | Không áp dụng khi connection reuse |
| `readTimeout` | Chờ thao tác đọc I/O | Không phải deadline toàn Call |
| `writeTimeout` | Chờ ghi request body | Server có thể nhận một phần body |
| `callTimeout` | Tổng thời gian một OkHttp Call | Nếu ứng dụng retry bằng nhiều Calls, cần business deadline ngoài |

`retryOnConnectionFailure(true/false)` là chính sách riêng của OkHttp về phục hồi một số lỗi kết nối, **không** đồng nghĩa retry tất cả HTTP 503 hay tự kiểm soát idempotency của POST. Với API có side effect, cần test số actual HTTP requests và semantics của request body, không chỉ số lần gọi Java.

### 12.3. EventListener có thể cho biết client dừng ở pha nào

OkHttp `EventListener` ghi được `callStart`, DNS/connect/TLS, request/response headers/body, `callEnd` và `callFailed`. Nếu client timeout sau `requestBodyEnd`, điều này hỗ trợ chẩn đoán rằng body **đã được client gửi xong về mặt ghi cục bộ**, nhưng vẫn **không bảo đảm server đã commit** hay chưa.

Kết hợp log server theo correlation ID, transaction ID và idempotency key mới có thể xác định end-to-end outcome.

## 13. Server-side: cancellation hợp tác và điểm không thể đảo ngược

Server nhận một request và có thể trải qua các pha:

~~~mermaid
flowchart TD
    A["Nhận HTTP request"] --> B["Validate/authenticate"]
    B --> C["Lấy lock / ghi transaction"]
    C --> D{"Đã commit?"}
    D -- "Chưa" --> E["Có thể rollback nếu phát hiện lỗi/cancel và contract cho phép"]
    D -- "Rồi" --> F["Side effect đã tồn tại"]
    F --> G["Tạo HTTP response"]
    G --> H{"Client còn kết nối?"}
    H -- "Có" --> I["Client thấy kết quả"]
    H -- "Không" --> J["Server có thể gặp lỗi ghi response"]
    J --> K["Không tự hoàn tác COMMIT"]
~~~

Một hệ thống muốn hủy công việc hiệu quả phải thiết kế **cancellation checkpoints** ở những pha còn hủy được, bảo vệ transaction boundaries và quyết định compensation sau commit.

### 13.1. Tác dụng phụ không chỉ là database transaction

- Gửi email: sau khi email đi, ngắt HTTP không thể “thu hồi” đơn giản.
- Phát sự kiện Kafka/queue: event có thể đã được broker xác nhận.
- Gọi hệ thống thanh toán: tiền có thể đã bị trừ ở đối tác thứ ba.
- Khởi chạy batch: job đã được queue, server API có thể tiếp tục sau client disconnect.
- Upload object: file hoặc multipart upload có thể đã được lưu hoàn chỉnh/chưa hoàn chỉnh.

Do đó, người thiết kế cần xác định **điểm commit nghiệp vụ** và trạng thái khi response mất, thay vì dùng “timeout = failed” như một transition trong database.

### 13.2. Spring MVC và reactive server

Với Spring MVC/Servlet, request có thể đang chạy trên worker thread; disconnect thường được phát hiện khi đọc/ghi socket hoặc nhờ cơ chế async/cancellation cụ thể. Một method controller đã gọi xong service và commit DB không tự rollback chỉ vì response write thất bại.

Với Spring WebFlux, cancellation có thể lan qua reactive chain, nhưng mức độ hủy thực tế phụ thuộc các operators/drivers và side effects. Nếu reactive pipeline đã hoàn thành một bước ghi dữ liệu **không thể đảo ngược**, cancel subscriber sau đó không tự xóa dữ liệu.

### 13.3. Không hiểu nhầm @Transactional

`@Transactional` quản lý transaction theo ranh giới của Spring/database khi exception và rollback rules phù hợp. Nó **không** có semantics “client disconnected ⇒ rollback” một cách tự động trong mọi ứng dụng. Nếu transaction đã commit trước khi HTTP response được gửi, response write failure thường đến quá muộn để rollback transaction đó.

## 14. HTTP status nào liên quan timeout nhưng không xác nhận side effect?

| Status / biểu hiện | Ai thường tạo? | Có thể suy ra gì? | Không thể suy ra gì? |
| --- | --- | --- | --- |
| `408 Request Timeout` | Server/intermediary | Một tầng đã hết thời hạn chờ request | Mọi side effect chắc chắn không có |
| `504 Gateway Timeout` | Gateway/proxy | Gateway không nhận đủ phản hồi upstream đúng hạn | Backend chắc chắn dừng hoặc rollback |
| `499` (Nginx, phi chuẩn) | Proxy log khi client đóng connection sớm | Client rời trước khi proxy hoàn tất response | Backend không commit |
| `202 Accepted` | Server | Request được chấp nhận để xử lý, chưa chắc hoàn tất | Nghiệp vụ đã thành công |
| `200/201` bị mất trên mạng | Client **không thấy** status | Client không xác nhận trực tiếp qua response | Server chưa thành công |
| `SocketTimeoutException` | Java client/transport | Client không nhận I/O đúng hạn | Server không làm side effect |
| `CancellationException` | Future/reactive caller | Workflow phía caller bị hủy | DB server tự rollback |

**Không biến các trạng thái mạng thành kết luận nghiệp vụ bằng phép ánh xạ một-một.** Cần có API/record của hệ thống sở hữu nghiệp vụ để xác nhận cuối cùng.

## 15. Thiết kế idempotency để chống gửi trùng khi kết quả không chắc chắn

Một server hỗ trợ idempotency có thể nhận:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-A42-v1

{"orderId":"A-42","amount":1000,"currency":"VND"}
~~~

Nếu response lần đầu mất, client **có thể** gửi lại cùng key và payload **chỉ khi** hợp đồng server bảo đảm chống trùng đúng semantics. Header tên `Idempotency-Key` không tự tạo bất kỳ cơ chế chống trùng nào.

### 15.1. Quy tắc của client

1. Sinh **một** key cho **một** logical operation.
2. Giữ cùng key qua mọi attempt của logical operation đó.
3. Giữ cùng dữ liệu nghiệp vụ; tránh mỗi attempt tự tạo mã giao dịch mới.
4. Không tự retry vô hạn; giới hạn attempts/deadline/backoff.
5. Phân biệt **response timeout** với xác nhận **FAILED**.
6. Khi deadline hết, lưu `PENDING_VERIFICATION` cùng operation ID để xử lý tiếp.
7. Dùng status query hoặc webhook đã xác minh để xác định kết quả.
8. Nếu đối tác hỗ trợ TTL cho key, hiểu rõ khi key hết hạn sẽ ra sao trước khi retry muộn.

### 15.2. Quy tắc của server

Chỉ phía server có thể cung cấp bảo đảm thực sự:

- **Atomic claim/deduplication** theo idempotency key + scope/tenant.
- Lưu **hash/semantics của payload** để phát hiện cùng key nhưng nội dung khác.
- Đồng thời chỉ một execution thực hiện side effect; requests trùng nhận kết quả đã lưu hoặc trạng thái đang xử lý.
- Kết quả có thể được lưu và trả lại khi client retry.
- Dữ liệu idempotency phải đủ bền vững qua restart/retry.
- Có TTL và chính sách khi key hết hạn; không mặc nhiên bảo đảm *exactly once* trong mọi điều kiện.
- Với side effect ngoài database, phải thiết kế transactional outbox/inbox hoặc cơ chế đối soát phù hợp.

### 15.3. Một state machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: nhận operation key
    IN_PROGRESS --> SUCCEEDED: commit và lưu kết quả
    IN_PROGRESS --> FAILED: lỗi cuối, rollback/ghi trạng thái
    IN_PROGRESS --> PENDING_VERIFICATION: caller hết thời gian chờ
    PENDING_VERIFICATION --> SUCCEEDED: query/đối soát xác nhận thành công
    PENDING_VERIFICATION --> FAILED: query xác nhận thất bại thật
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

**Chú ý:** `PENDING_VERIFICATION` là trạng thái **phía caller**. Server có thể đang `SUCCEEDED` cùng thời điểm; hai hệ thống **không phải lúc nào cũng đồng bộ ngay**. Không tự chuyển `PENDING_VERIFICATION → FAILED` chỉ vì sau vài giây chưa thấy response; cần hợp đồng kết luận cuối.

### 15.4. Mã nghiệp vụ không nên nuốt lỗi thành thất bại

Sai:

~~~java
try {
    paymentClient.pay(command);
    order.markPaid();
} catch (Exception ex) {
    order.markPaymentFailed(); // SAI với timeout không rõ kết quả.
}
~~~

Cách đúng về mặt thiết kế:

~~~java
try {
    PaymentResult result = paymentClient.pay(command);
    recordConfirmedResult(result);
} catch (TransportTimeoutException uncertain) {
    recordPendingVerification(command.operationId());
    scheduleStatusReconciliation(command.operationId());
}
~~~

Các class/method ở đoạn thứ hai là **pseudocode thuộc domain**, không phải API có sẵn trong Java/Spring. Ý chính là không chuyển trạng thái business sang `FAILED` khi **chỉ biết** caller không nhận được phản hồi.

## 16. GET, POST, PUT, PATCH, DELETE: chính sách phục hồi khác nhau

| Method / thao tác | Ngữ nghĩa HTTP | Khi timeout/cancel, có thể retry? |
| --- | --- | --- |
| GET tài nguyên | Safe, idempotent theo chuẩn | Thường có thể với lỗi transient và còn deadline; server vẫn phải tuân thủ contract |
| HEAD | Safe, idempotent | Tương tự GET |
| PUT thay representation | Idempotent theo hiệu ứng mong muốn | Có thể nếu body replayable và concurrency/ETag contract phù hợp |
| DELETE tài nguyên | Idempotent theo hiệu ứng mong muốn | Có thể theo contract; lần sau có thể trả 404 |
| POST tạo đơn | Không mặc nhiên idempotent | **Không retry mù**; cần key hoặc query status |
| POST thanh toán | Side effect tài chính | Phải bảo đảm idempotency/đối soát; timeout là kết quả chưa chắc chắn |
| PATCH tăng số lượng thêm 1 | Thường không idempotent | Không retry khi thiếu chống trùng |
| PATCH gán status cố định | Có thể idempotent theo thiết kế | Kiểm tra contract/concurrency trước khi retry |

**Repeatable body khác idempotent operation:** `ByteArrayEntity` hoặc JSON DTO có thể phát lại đúng bytes nhưng cùng POST vẫn tạo hai đơn. Một InputStream một lần không tự trở nên replayable chỉ vì method PUT idempotent.

### 16.1. Retry lồng nhau rất nguy hiểm sau timeout

Nếu HTTP client retry 3 lần và service layer retry 3 lần nữa, có thể tạo tới 9 HTTP attempts trong một logical operation. Với POST, mỗi attempt có thể là một side effect nếu server không chống trùng. Với GET, retry storm vẫn có thể làm downstream quá tải.

Đặt **một tầng sở hữu deadline/attempt budget**, phân loại exception và tôn trọng `Retry-After` khi có. Không retry ngay khi pool đã đầy vì điều đó thường tăng pending queue và làm sự cố nặng hơn.

### 16.2. Cần ngừng retry khi deadline hết, nhưng chưa chắc ngừng reconciliation

Khi caller đã hết SLA, không nên tiếp tục thử HTTP POST mới chỉ để “chắc thành công”. Nhưng một **workflow đối soát** có thể tiếp tục sau đó nếu kiến trúc hỗ trợ: lưu bền vững operation ID, tra cứu trạng thái và phát thông báo kết quả cuối đúng thời điểm.

Đây là quy trình riêng có kiểm soát, **không phải tiếp tục giữ thread request đang chờ**. Nếu không có hệ thống job/automation, phải xử lý theo khả năng thực của sản phẩm, không giả định có background worker tự chạy.

## 17. Kiểm thử mất response sau commit bằng HTTP server có state

Bài thử ở phần 9 dùng bộ đếm. Để tiến gần nghiệp vụ thật, xây test server có state:

~~~text
POST /payments (key=K)
  1. Nếu K đã có kết quả -> trả lại kết quả cho K.
  2. Nếu K đang được xử lý -> trả trạng thái đang xử lý.
  3. Nếu K chưa có -> ghi giữ chỗ nguyên tử và xử lý.
  4. Ghi kết quả bền vững.
  5. Lần đầu: cố tình không trả response để client timeout.
GET /payments/by-key/K
  -> trả trạng thái SUCCEEDED cùng transaction ID đã lưu.
~~~

Kết luận cần kiểm tra:

- Sau POST timeout, một transaction **đã được ghi**.
- GET theo key trả cùng transaction ID.
- Nếu chính sách cho phép POST retry cùng key/payload, **không tạo transaction thứ hai**.
- Nếu retry với key khác, server có thể coi là **nghiệp vụ mới**; test minh họa rủi ro duplicate.
- Error response mất/connection reset không làm transaction rollback.

Đừng cố chứng minh exactly-once chỉ bằng `AtomicInteger` trong một process: test production cần kiểm tra atomicity của database, concurrent duplicate requests, restart và sự cố tại ranh giới commit.

### 17.1. Thử nghiệm các giai đoạn lỗi

| Kịch bản test | Cách dựng | Assertion quan trọng |
| --- | --- | --- |
| Pool acquire timeout | Giữ tất cả slots, request mới chờ | Không có request đến server đích từ attempt mới; không retry mù |
| Connect refused | Port không có listener | Phân loại network exception |
| DNS sai | Domain test không phân giải | Không có HTTP status; không log token |
| Server đọc một phần request rồi ngắt | Proxy/server cắt socket upload | Không suy operation chưa bắt đầu |
| Server đọc hết request rồi chậm | Giữ response sau khi đọc body | Client timeout, server-side state có thể đã thay đổi |
| Server commit rồi mất response | Delay/close sau commit | Client uncertain, server status SUCCEEDED |
| HTTP 504 từ gateway | Gateway timeout trước backend | Backend có thể tiếp tục; đối soát |
| Client cancel trước khi subscribe | Reactive publisher chưa gửi | Thường không tạo HTTP exchange; xác nhận số request ở test server |
| Cancel sau request body | Hủy future/Call/subscription | Client dừng; server side effect không tự rollback |
| Đọc response body rất chậm | Streaming response | Dừng stream không hủy công việc đã commit |
| Retry POST cùng key | Server có dedup store | Một transaction, nhiều HTTP attempts |
| Retry POST khác key | Server coi key mới | Phát hiện side effects trùng |
| HTTP/2 RST_STREAM | Server/test proxy hỗ trợ h2 | Stream bị hủy, transaction không tự rollback |
| Nhiều caller concurrent cùng key | Dùng latch/barrier | Chỉ một side effect theo server contract |

### 17.2. Test phải đọc được state server

Một mock chỉ ném `TimeoutException` không kiểm tra được side effect. Tối thiểu nên có **server request count**, **body/key** mà server nhận và **state store** (test fixture) để xác định commit.

Với MockWebServer, có thể trả response chậm hoặc ngắt connection, ghi nhận `RecordedRequest`. Nhưng chỉ biết server nhận request **chưa đủ để kết luận commit**; cần test server side effect riêng, như bộ đếm hoặc state machine trong `HttpServer`/WireMock extension/test application.

## 18. Observability xuyên các tầng

Một dashboard chỉ có metric “HTTP timeout=1” **không đủ để xác nhận trạng thái nghiệp vụ**. Khi thiết kế tracing/logging, cần liên kết:

| Trường | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `operationId` | Caller tạo trước request | Định danh một thao tác nghiệp vụ |
| `traceId`/`spanId` | Distributed tracing | Liên kết các chặng client/gateway/server |
| HTTP method + URI template | Client và server | Phân loại endpoint, không log raw PII |
| `request_sent_at` | Client/transport | Mốc gửi theo đồng hồ client |
| `server_received_at` | Server | Server đã nhận request |
| `business_committed_at` | Business transaction | **Bằng chứng side effect đã hoàn tất** |
| `response_headers_sent_at` | Server | Server đã cố gửi headers |
| `client_timeout_at` | Caller | Deadline phía caller đã hết |
| `client_cancel_reason` | Cancellation source | User cancel, deadline, shutdown hoặc load shedding |
| `server_processing_state` | Domain status endpoint | PENDING/RUNNING/SUCCEEDED/FAILED |
| `retry_attempt` | Retry policy | Logical operation đã phát bao nhiêu attempts |
| `connection_pool_pending` | Transport metrics | Có bị nghẽn ở pool trước khi gửi không |

Nên gắn correlation ID ổn định **cho logical operation**, còn attempt ID riêng cho mỗi lần gửi. Đừng gộp attempts thành một dòng log duy nhất vì sẽ bỏ mất những response bị mất hoặc server-side commits.

### 18.1. Phân biệt ba trạng thái cuối

- **CALL_SUCCEEDED:** client nhận và giải mã response thành công.
- **CALL_TIMED_OUT/CANCELLED:** client không tiếp tục chờ.
- **BUSINESS_SUCCEEDED/FAILED/UNKNOWN:** kết quả từ hệ thống sở hữu nghiệp vụ.

Các trạng thái này **không được gộp**. Có thể có `CALL_TIMED_OUT` đồng thời `BUSINESS_SUCCEEDED`. Một báo cáo sai ở đây có thể ảnh hưởng tài chính, tồn kho và độ tin cậy của sản phẩm.

### 18.2. Bảo vệ thông tin nhạy cảm

Không log `Authorization`, `Cookie`, full request body chứa dữ liệu tài chính, token trong URL hoặc idempotency key nhạy cảm. Với metrics, dùng **URI template** (`/payments/{id}`) thay raw ID, và không dùng operation ID làm label có cardinality cao. Trace ID và operation ID có thể nằm trong structured logs với retention và quyền truy cập thích hợp, không phải mọi label metric.

## 19. Quy trình xử lý kết quả không chắc chắn

Một workflow tích hợp có thể triển khai:

~~~mermaid
flowchart TD
    A["Caller gửi request với operation ID / idempotency key"] --> B{"Nhận response xác nhận?"}
    B -- "2xx theo contract" --> C["Ghi kết quả xác nhận"]
    B -- "Lỗi status chắc chắn theo contract" --> D["Phân loại lỗi và khả năng sửa/retry"]
    B -- "Timeout / connection reset / cancel" --> E["Đánh dấu UNKNOWN hoặc PENDING_VERIFICATION"]
    E --> F["Truy vấn trạng thái bằng operation ID"]
    F --> G{"Kết quả nào?"}
    G -- "SUCCEEDED" --> C
    G -- "FAILED đã xác nhận" --> H["Ghi FAILED"]
    G -- "PENDING / chưa biết" --> I["Đối soát/kiểm tra sau có giới hạn"]
    I --> F
    G -- "Không có API trạng thái" --> J["Dừng retry mù, báo cần xác minh theo quy trình"]
~~~

**Đây là mô hình nghiệp vụ cần được thực thi bằng hạ tầng phù hợp**, không phải một job tự động có sẵn trong HTTP client. Nếu ứng dụng không có status endpoint, webhook hay hệ thống đối soát, phải chủ động thương lượng contract với đối tác; không thể dùng timeout chính xác hơn để giải quyết bất định về side effect.

### 19.1. Khi nào có thể kết luận thất bại?

Chỉ khi có **bằng chứng từ contract/server** rằng lệnh không được thực hiện, chẳng hạn response nghiệp vụ xác định không tạo giao dịch, status query trả FAILED được xác minh, hoặc server cung cấp bảo đảm dedup/transaction rõ ràng. Một connect timeout trước khi mở socket đến origin làm khả năng server xử lý từ attempt đó thấp hơn, nhưng phải hiểu proxy/gateway/retry khác; không áp dụng kết luận một cách tùy tiện cho mọi topology.

### 19.2. Khi nào nên ngừng chờ người dùng?

Khi business deadline hết, trả kết quả trung thực: **“Chưa xác nhận được kết quả, hệ thống sẽ kiểm tra trạng thái”** chỉ khi sản phẩm thực sự có cơ chế kiểm tra; nếu không, thông báo rằng kết quả cần xác minh và cung cấp cách tra cứu/hỗ trợ phù hợp. Đừng gắn nhãn “thất bại” chỉ để có một response nhanh.

## 20. Những sai lầm phổ biến

**“Client timeout nghĩa server chưa chạy.”** Sai. Server có thể đã nhận body hoặc commit.

**“Gọi cancel() là đã hủy transaction trên server.”** Sai. Hủy HTTP exchange/subscription không là domain cancellation.

**“Đóng TCP connection khiến database rollback.”** Sai. Transaction đã commit không bị rollback bởi một socket write failure.

**“HTTP/2 RST_STREAM bảo đảm nghiệp vụ hủy.”** Sai. Nó là tín hiệu hủy stream của giao thức.

**“Gateway trả 504 nghĩa backend chưa làm gì.”** Sai. Backend có thể tiếp tục xử lý và commit.

**“Nginx 499 chứng minh lỗi server.”** Không. Đây là status/log convention phi chuẩn về client đóng connection tại proxy, không xác định business result.

**“Có 201 ở server log là client chắc chắn nhận 201.”** Sai. Response có thể bị mất giữa server và client.

**“Client nhận IOException nên POST nên retry ngay.”** Sai. Server có thể đã thực hiện side effect; cần idempotency và reconciliation.

**“Payload JSON phát lại được thì POST idempotent.”** Sai. Repeatability và idempotency là hai thuộc tính khác nhau.

**“Thread interrupt luôn dừng blocking network I/O và server task ngay.”** Không. Tùy implementation và thời điểm.

**“Mono.timeout chỉ tạo lỗi mà không liên quan cancellation.”** Không đủ. Operator thường cancel upstream, nhưng cancellation phía client không tự rollback server.

**“Không còn connection nghĩa không còn tác vụ.”** Không. Server có thể xử lý từ dữ liệu đã nhận hoặc qua hàng đợi.

**“Dùng timeout thật nhỏ để chống trùng.”** Không. Timeout nhỏ có thể **tăng số lần kết quả không chắc chắn**, đặc biệt khi kết hợp retry.

**“Có Idempotency-Key header là xong.”** Không. Server phải lưu và thực thi chống trùng bền vững đúng scope/payload/TTL.

**“Chỉ cần một unit test mock exception.”** Không. Phải có server state test ở trường hợp response mất sau commit.

**“Mỗi HTTP call timeout riêng là đủ cho chuỗi retry.”** Không. Cần total deadline bao phủ attempts, backoff và các tầng phụ thuộc.

## 21. Checklist thiết kế và vận hành

Trước khi đưa HTTP client vào production:

- [ ] Đã phân biệt rõ **call result** và **business result** trong domain model.
- [ ] Có connect, pool acquire, read/response và per-call timeout tương ứng.
- [ ] Có business deadline cho tổng thao tác và mọi retries.
- [ ] Không mặc định HTTP cancellation khiến server rollback.
- [ ] Với POST/PATCH có side effect, có idempotency hoặc cách tra cứu trạng thái.
- [ ] Không tạo idempotency key mới cho từng retry cùng logical operation.
- [ ] Body của request được phát lại đúng nếu có retry.
- [ ] Có backoff/jitter, maxAttempts, `Retry-After` và giới hạn concurrency.
- [ ] Không retry lồng nhau ngoài ngân sách.
- [ ] Response body/stream được tiêu thụ và đóng, kể cả khi timeout/cancel.
- [ ] Có logging/tracing nối caller, gateway, upstream và business commit.
- [ ] Metrics tách call timeout, cancel, HTTP status và business outcome.
- [ ] Không log token, PII, raw payload thanh toán hoặc key bí mật.
- [ ] Có test server commit rồi trì hoãn/mất response.
- [ ] Có test cancel trước khi gửi, trong khi upload và sau commit.
- [ ] Có test gateway 504 và client disconnect khi backend vẫn xử lý.
- [ ] Có quy trình đối soát khi caller không thể biết kết quả ngay.
- [ ] Có kiểm soát trạng thái terminal của operation khi request bị hủy quá muộn.

## 22. Bài thực hành tổng hợp

Bạn xây HTTP client cho ba chức năng: tra cứu đơn, tạo thanh toán và tải báo cáo lớn.

1. Cấu hình JDK HttpClient với `connectTimeout` và `HttpRequest.timeout`; giải thích phạm vi từng timeout.
2. Chạy test `ClientTimeoutDoesNotUndoServerWork`, quan sát client timeout trong khi server side-effect counter bằng 1.
3. Tạo một POST thứ hai với cùng operation key, trước tiên trên server không chống trùng để thấy rủi ro duplicate; sau đó thêm dedup store để chỉ tạo một transaction.
4. Dùng Spring RestClient/Apache HttpClient 5 cấu hình pool acquire timeout và response timeout khác nhau; mô phỏng mỗi loại lỗi riêng.
5. Dùng WebClient với `Mono.timeout`; quan sát `doFinally(SignalType.CANCEL)` ở upstream source và `onError` ở caller. Không suy cancellation làm server rollback.
6. Dùng OkHttp `Call.cancel()` và `callTimeout`; test request server đã nhận trước khi client cancel.
7. Mô phỏng gateway trả `504` trong khi backend còn xử lý, kết hợp server-side transaction state.
8. Mô phỏng GET streaming; cancel sau vài chunks và xác nhận client release body/pool resources, nhưng server-side logs có thể vẫn ghi nhận công việc trước đó.
9. Thiết kế trạng thái `UNKNOWN/PENDING_VERIFICATION` và API tra cứu operation ID cho thanh toán.
10. Viết test retry có giới hạn cho GET; với POST, bắt buộc cùng idempotency key và không tạo duplicate.
11. Kiểm tra totals: retries + backoff + call timeouts không vượt business deadline.
12. Dùng trace/correlation ID để đối chiếu thời điểm client timeout với thời điểm server commit.

### Câu hỏi tự kiểm tra

**1.** Một client báo `HttpTimeoutException` có chứng minh server không thực hiện POST không?  
**Đáp án:** Không. Server có thể đã đọc request, commit rồi mất response.

**2.** `cancel()` ở OkHttp hoặc `CompletableFuture` có phải lệnh ROLLBACK database không?  
**Đáp án:** Không. Nó tác động đến client exchange/transport; database transaction phía server cần cơ chế riêng.

**3.** Vì sao server vẫn có thể ghi thành công sau khi client không còn chờ?  
**Đáp án:** Server đã nhận dữ liệu, đang thực thi độc lập, có thể chưa phát hiện disconnect hoặc đã vượt điểm commit trước khi hủy.

**4.** `RST_STREAM` trong HTTP/2 có đảm bảo server hủy nghiệp vụ không?  
**Đáp án:** Không. Nó dừng một stream ở giao thức, không tự đảo ngược side effect.

**5.** Khi POST thanh toán timeout, trạng thái caller nên là gì nếu chưa xác minh được kết quả?  
**Đáp án:** `UNKNOWN` hoặc `PENDING_VERIFICATION`, sau đó tra cứu/đối soát theo contract, không tự coi FAILED.

**6.** Vì sao `callTimeout=3s` không đủ để giới hạn ba lần retry của ứng dụng?  
**Đáp án:** Mỗi retry có thể là một Call mới với timeout riêng; còn có backoff. Cần business deadline cho toàn chuỗi.

**7.** Có thể dùng lại idempotency key cho hai thanh toán độc lập không?  
**Đáp án:** Không. Một key cho một logical operation; các attempts của cùng operation giữ cùng key.

**8.** `504 Gateway Timeout` chứng minh backend chưa commit không?  
**Đáp án:** Không. Nó nói rằng gateway không nhận đủ response đúng hạn; backend có thể tiếp tục và commit.

**9.** Khi dùng `Mono.timeout`, lỗi phía subscriber và cancellation phía upstream có thể cùng xảy ra không?  
**Đáp án:** Có. Timeout operator có thể phát onError downstream và hủy source upstream; không đồng nghĩa server rollback.

**10.** Làm sao chứng minh client timeout nhưng server đã xử lý?  
**Đáp án:** Dùng HTTP test server có side-effect state, commit trước khi giữ response, để client hết timeout, rồi assert server state vẫn tồn tại.

> **Ghi nhớ:** HTTP timeout và cancellation là **giới hạn quan sát, chờ đợi và truyền tải**, không phải **bằng chứng nghiệp vụ**. Client có thể ngừng chờ trong khi server đã hoặc vẫn đang xử lý. Với các thao tác có tác dụng phụ, hãy thiết kế idempotency, status query, đối soát, total deadline và kiểm thử **lost response after commit** để hệ thống vừa nhanh vừa đúng.
