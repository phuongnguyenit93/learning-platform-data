# Timeout nhận header và timeout đọc body theo luồng

## 1. Vì sao một HTTP request có thể nhận 200 OK nhưng vẫn “treo”?

Hãy tưởng tượng ứng dụng tải một báo cáo từ dịch vụ đối tác. Sau 300 ms, server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Transfer-Encoding: chunked
```

Nhưng server chỉ gửi vài byte mỗi 10 giây hoặc ngừng truyền sau 90% file. Một phép đo chỉ tính từ lúc gửi request đến lúc nhận **response headers** sẽ báo “thành công sau 300 ms”, trong khi người dùng chờ rất lâu và socket vẫn bị giữ. Nếu client đặt “read timeout” 15 giây nhưng server gửi một byte mỗi 14 giây, một số implementation vẫn không hết hạn vì không có **khoảng im lặng liên tục** nào vượt 15 giây.

Tình huống đối xứng cũng xảy ra: kết nối TCP/TLS đã được thiết lập nhanh, request đã gửi xong nhưng server mất 20 giây mới trả **dòng status và headers**. Lúc này, timeout kết nối đã hoàn thành nhiệm vụ; vấn đề nằm ở giai đoạn chờ phản hồi đầu tiên.

Bài học thuộc chương **Timeout và hủy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, phục vụ mục tiêu xây dựng HTTP client đáng tin cậy: URI, headers, phương thức, response, xác thực, timeout, retry, kết nối, quan sát và kiểm thử mạng bất thường. Chúng ta tập trung vào hai pha thường bị đánh đồng:

- **Chờ response headers:** từ sau khi gửi/hoàn tất request đến khi nhận đủ status line và headers để công bố một HTTP response.
- **Đọc response body theo luồng:** đọc từng chunk/byte cho đến EOF, bao gồm khoảng ngừng dữ liệu giữa các lần đọc, tốc độ truyền và tổng thời gian.

Liên hệ với chúng là **tổng deadline**, **cancel**, connection reuse và lỗi stream bị cắt.

**Sau bài học**, bạn có thể phân biệt các đồng hồ timeout; chọn cấu hình đúng với JDK HttpClient, OkHttp, Apache HttpClient 5 và Spring WebClient/Reactor Netty; viết code đọc/đóng response stream; kiểm tra các trường hợp server gửi headers chậm, body chậm, “nhỏ giọt” và ngắt kết nối; đồng thời xác định khi nào retry có thể làm dữ liệu bị xử lý lặp.

> Phạm vi ví dụ: Java 17, Spring Framework 6.x, Reactor Netty 1.1/1.2, Apache HttpClient 5 và OkHttp 4.x/5.x. Các tên method, mặc định và semantics có thể đổi theo bản phát hành và transport được chọn. Không áp đặt một định nghĩa `readTimeout` duy nhất lên mọi HTTP client.

## 2. Đọc timeline: năm đồng hồ khác nhau

```mermaid
sequenceDiagram
    participant A as Service
    participant P as Connection pool
    participant N as HTTP client/transport
    participant S as Upstream
    A->>P: Acquire connection
    Note over A,P: Pool-acquire timeout
    P-->>N: Connection reused or create new
    N->>S: DNS, TCP, TLS, send request
    Note over N,S: Connect/TLS/send constraints
    S-->>N: HTTP status + response headers
    Note over N,S: Time to response headers
    S-->>N: First body bytes
    Note over N,S: Time to first body byte
    loop Streaming body
        S-->>N: Chunk 1, chunk 2, ...
        Note over N,S: Read-idle / per-read timeout
    end
    S-->>N: End of body
    N-->>A: Body consumed / complete
    Note over A,S: Overall deadline spans all phases
```

Để phân tích chính xác, ghi lại những mốc:

| Mốc | Ký hiệu | Ý nghĩa |
|---|---|---|
| Request bắt đầu tại client | `t0` | Bắt đầu đo thời gian nghiệp vụ hoặc HTTP attempt |
| Có connection và gửi được request | `t1` | Đã qua chờ pool/kết nối và request write liên quan |
| Nhận đủ response headers | `tH` | Client biết HTTP status, media type, content length... |
| Nhận byte body đầu tiên | `tB1` | Bắt đầu có payload thực, có thể trùng sát `tH` |
| Nhận byte body cuối/EOF | `tEnd` | Response body hoàn chỉnh hoặc stream kết thúc |
| Deadline nghiệp vụ | `tDeadline` | Thời điểm muộn nhất còn được phép hoàn tất |

Các đại lượng hữu ích:

- **Time to response headers**: `tH − t0` hoặc đo riêng từ lúc request đã gửi; phải ghi rõ điểm bắt đầu.
- **TTFB (time to first byte)**: tùy công cụ có thể nghĩa byte đầu của *response nói chung*, không phải byte body. Vì thế nên đặt tên metric rõ: `time_to_headers` và `time_to_first_body_byte`.
- **Body transfer duration**: `tEnd − tH`, có thể rất lớn với streaming.
- **Read-idle interval**: khoảng giữa hai lần nhận dữ liệu phù hợp cách transport đếm.
- **End-to-end duration**: `tEnd − t0` cộng các bước decode/validate/logic nếu nghiệp vụ yêu cầu.

**Cảnh báo thuật ngữ:** `responseTimeout` của thư viện A có thể gần với “chờ response”, còn `responseTimeout` của thư viện B lại được hiện thực bằng **network read-idle handler** suốt lúc nhận body. Không suy đoán semantics từ tên thuộc tính.

## 3. Timeout nhận headers là gì?

Một HTTP response bắt đầu bằng status và headers. Client chỉ biết response là 200, 404 hay 503 sau khi nhận và parse đủ phần này.

Ví dụ server chờ xử lý 3 giây mới phản hồi:

```text
t = 0.000 s: client gửi GET /api/reports/42
t = 0.120 s: TCP/TLS sẵn sàng, request gửi xong
t = 3.120 s: server bắt đầu gửi HTTP/1.1 200 OK + headers
t = 3.150 s: client parse đủ response headers
t = 3.200 s: body byte đầu tiên
t = 3.900 s: body hoàn tất
```

Nếu policy cho phép tối đa 2 giây để nhận headers tính từ lúc gửi xong, request phải lỗi trước `t = 3.150 s`. Nâng connect timeout không có ích vì TCP/TLS đã thành công.

### 3.1. Vì sao headers có thể về chậm?

- Server xếp hàng chờ worker hoặc tài nguyên DB.
- Upstream chạy tính toán nặng trước khi bắt đầu trả response.
- Proxy/gateway buffer response headers hoặc chờ kết quả routing/auth.
- HTTP/1.1 connection reuse gặp socket stale/đang có ràng buộc.
- Client thực tế còn đang chờ acquire pool hoặc chờ gửi request body; nếu đồng hồ bắt đầu từ `t0`, thời gian đó cũng góp phần vào `time_to_headers`.
- DNS, proxy CONNECT, TLS, redirect cũng có thể kéo dài `tH − t0`.

Cần xác định đồng hồ nào đo **từ lúc network request bắt đầu**, và đồng hồ nào đo **từ sau request write**. Với request upload body lớn, server có thể chưa gửi response headers đến khi client hoàn tất upload. Do đó không mặc định “time to headers” phản ánh riêng thời gian CPU server xử lý.

### 3.2. Connect timeout không phải header timeout

| Cấu hình | Bắt giai đoạn nào | Không bảo đảm điều gì |
|---|---|---|
| Pool-acquire timeout | Chờ được cấp socket/connection từ pool | Server phản hồi nhanh |
| TCP connect timeout | Thử lập TCP connection mới | TLS handshake, headers hoặc body xong |
| TLS handshake timeout | Thương lượng bảo mật | Server sớm gửi headers |
| Response-header/first-response timeout theo transport | Chờ response bắt đầu | Toàn body tải xong |
| Read-idle timeout | Khoảng thời gian không có network read phù hợp | Tổng thời gian body |
| Total deadline | Ngân sách tổng do caller/operation đặt | Đảm bảo server không có side effect sau cancel |

Giao thức HTTP/1.1, HTTP/2 và cơ chế redirect có thể làm những giai đoạn này khác nhau. Không có API portable duy nhất trên mọi thư viện Java đặt chính xác “2 giây chỉ chờ headers” cho mọi backend.

## 4. Timeout đọc body theo luồng là gì?

Khi response đã có headers, ứng dụng tiếp tục tiêu thụ body. Body có thể là một JSON vài KB, một file 2 GB, NDJSON nhiều record hoặc Server-Sent Events (SSE) giữ kết nối hàng giờ.

**Read timeout theo khoảng im lặng** thường có ý nghĩa: nếu không có dữ liệu đọc ở tầng network trong một khoảng thời gian đủ dài thì hủy/đóng việc đọc. Khi nhận được dữ liệu mới, đồng hồ có thể được tính lại.

Giả sử read-idle timeout là 2 giây:

```text
headers đến:   t = 0.2 s
chunk A:       t = 0.3 s
chunk B:       t = 1.8 s  (cách A 1.5 s)
chunk C:       t = 3.4 s  (cách B 1.6 s)
chunk D:       t = 5.0 s  (cách C 1.6 s)
...
EOF:           t = 60 s
```

Nếu transport giám sát khoảng cách giữa các network reads và mọi khoảng đều dưới 2 giây, **read-idle timeout không nổ dù body mất 60 giây**.

Ngược lại:

```text
headers: t = 0.2 s
chunk A: t = 0.3 s
không thêm byte nào trong 4 s
chunk B: t = 4.3 s
```

Một read-idle timeout 2 giây thường phát lỗi **trước chunk B**, ngay cả khi server vẫn còn ý định gửi dữ liệu.

### 4.1. Network read khác “đọc ra một phần tử Flux”

Tầng TCP/Netty/OkHttp đọc bytes, trong khi ứng dụng có thể nhận `Flux<BookDto>` được decode từ NDJSON. Một JSON record có thể trải qua nhiều TCP packets; parser chỉ emit `BookDto` sau khi đủ record.

Vì vậy:

- **Network read-idle timeout**: xét activity của socket/transport.
- **Reactive `Flux.timeout(Duration)`**: xét thời gian giữa **các phần tử được phát ra cho downstream**, không nhất thiết trùng các lần nhận byte ở socket.
- **Business progress timeout**: xét tốc độ/khối lượng dữ liệu hữu ích thực tế, ví dụ “nhận thêm ít nhất 1 MB trong 10 giây”.

Một upstream có thể gửi vài byte liên tục nhưng không bao giờ hoàn tất một record JSON. Socket vẫn có traffic, song downstream `Flux<BookDto>` có thể không emit record mới và timeout ở tầng ứng dụng.

### 4.2. HTTP chunked encoding không phải luôn một record nghiệp vụ

Trong HTTP/1.1, `Transfer-Encoding: chunked` xác định cách truyền representation theo nhiều chunk. Một chunk TCP, một chunk HTTP và một record JSON/NDJSON là **ba khái niệm khác nhau**. HTTP/2 còn có data frames và streams. Không viết logic timeout dựa vào giả định “một network read = một dòng NDJSON”.

## 5. Tách ba chính sách: idle, total và minimum progress

Đối với response body streaming, thường cần **ba giới hạn độc lập**:

1. **Read-idle timeout**: không chấp nhận upstream im lặng quá N giây.
2. **Overall deadline / max transfer duration**: toàn thao tác phải kết thúc trong ngân sách M giây, nếu đó là loại request có điểm hoàn thành.
3. **Minimum progress**: với download lớn, có thể yêu cầu tiến độ tối thiểu trong một cửa sổ đo; tránh tấn công hoặc trục trặc kiểu *slow drip*.

### 5.1. Ví dụ số

Server trả 100 MB, mỗi 0,9 giây gửi 1 KB:

- Read-idle timeout = 1 giây.
- Giữa các lần đọc chỉ 0,9 giây.
- Tổng dữ liệu khoảng 100 MB có thể mất hàng chục giờ.
- Chỉ có read-idle timeout **không đủ** bảo vệ SLO.

Nếu thêm overall download deadline 30 giây, ứng dụng sẽ dừng khi hết 30 giây. Nếu API cho phép file rất lớn, dùng minimum-progress policy thay vì một deadline ngắn áp cứng cho mọi kích thước; chẳng hạn giới hạn download size, yêu cầu tốc độ tối thiểu, resume bằng HTTP Range và đánh giá theo kích thước hợp đồng.

### 5.2. Với stream dài hạn, “hoàn tất trong 30 giây” là sai mục tiêu

SSE hoặc subscription nhận cập nhật sự kiện có thể tồn tại nhiều giờ. Đối với loại này:

- Không đặt overall duration ngắn như một REST GET lấy JSON.
- Đặt heartbeat/idle policy, cơ chế reconnect và cancellation.
- Có thể đặt **session lifetime** hoặc rotate connection riêng vì vận hành, không xem stream kết thúc thường xuyên là lỗi.
- Khi downstream không tiêu thụ kịp, kiểm soát backpressure/memory và ngắt stream theo policy.
- Đảm bảo người dùng/ngữ cảnh bị hủy sẽ hủy subscription tương ứng.

Một chính sách đúng phải dựa trên **loại endpoint**, không áp y hệt cho JSON 50 KB, file 5 GB và SSE.

## 6. Bản đồ API theo thư viện: tên giống nhau, hiệu lực khác nhau

| Thư viện | Chờ headers/response | Đọc body/stream | Deadline toàn thao tác | Điểm đặc biệt |
|---|---|---|---|---|
| JDK `java.net.http.HttpClient` | `HttpRequest.Builder.timeout` có hợp đồng ít nhất đến thời điểm tạo `HttpResponse`, gồm headers | BodyHandler quyết định khi nào `send`/body subscriber hoàn thành; `ofInputStream` cho stream để caller tự đọc/đóng | Không coi request timeout là bảo đảm portable cho mọi hoạt động đọc `InputStream` sau khi `send` trả về | Không có builder API portable riêng cho socket read-idle kiểu OkHttp |
| OkHttp | `readTimeout` tham gia chờ network reads khi đọc response | `readTimeout` giới hạn thời gian giữa các read operations; body đọc lazily | `callTimeout` giới hạn toàn `Call`, bao gồm nhận body | `ResponseBody` phải đóng; `Call.cancel()` |
| Apache HttpClient 5 classic | `RequestConfig.responseTimeout` giới hạn thời gian đến khi response đến theo transport | Socket/read timeout có thể ảnh hưởng body; cấu hình `ConnectionConfig`/`SocketConfig` theo version | `responseTimeout` không phải absolute deadline | HTTP multiplexing có thể không hỗ trợ cùng semantics |
| Spring `RestClient` / `RestTemplate` | Tùy `ClientHttpRequestFactory` | Tùy backend và response extractor | Tầng adapter/service kiểm soát thêm | Spring abstraction không cung cấp một định nghĩa thống nhất cho mọi backend |
| Spring `WebClient` + Reactor Netty | `HttpClient.responseTimeout` có hiệu lực khi chờ response, bao gồm trước headers theo semantics implementation | Javadoc Reactor Netty mô tả **khoảng tối đa giữa các network reads** suốt response | Reactor `Mono.timeout` cho publisher hoàn tất; cần thêm deadline cho streams dài | `Flux.timeout` theo emission của elements, khác network-read idle |
| Spring Cloud OpenFeign | `connectTimeout`, `readTimeout` qua Feign và HTTP backend | Decoder/Feign body lifetime tùy backend; raw `feign.Response` cần close | Deadline tổng/retry cần kiểm soát ở adapter/resilience layer | Declarative method thường blocking, không tự tạo timeout “whole body” portable |

Bảng diễn đạt **phạm vi và điểm cần kiểm chứng**, không phải cam kết mọi phiên bản/connector đều có behavior giống nhau. Chẳng hạn trong Apache HC5, `responseTimeout` không phải một SLA tổng, có thể bị vượt khi tự động thực hiện lại request và có thể không được hỗ trợ trên transport multiplexing.

## 7. JDK HttpClient: BodyHandler quyết định thời điểm caller nhận response

JDK `HttpClient` cung cấp `HttpClient.Builder.connectTimeout(Duration)` và `HttpRequest.Builder.timeout(Duration)`. Chức năng timeout của HTTP request là **per-request**; `HttpResponse.BodyHandlers` quyết định body được nhận/buffer/stream như thế nào.

### 7.1. Đọc toàn bộ response thành String

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(700))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://catalog.example/api/books/b-42"))
    .timeout(Duration.ofSeconds(4))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String json = response.body();
```

`BodyHandlers.ofString()` cần body để tạo chuỗi; với `send` đồng bộ, thông thường không trả kết quả body string trước khi body đã được xử lý. Tuy nhiên, không dùng đoạn này để suy ra cơ chế HTTP response timeout của mọi implementation JDK bằng cách nhìn tên method.

### 7.2. Đọc body dưới dạng InputStream

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://files.example/api/files/large"))
    .timeout(Duration.ofSeconds(10))
    .GET()
    .build();

HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        throw new IOException(
            "Unexpected status: " + response.statusCode());
    }
}

try (InputStream in = response.body();
     OutputStream out = Files.newOutputStream(destination)) {
    in.transferTo(out);
}
```

**Ý nghĩa quan trọng:** `BodyHandlers.ofInputStream()` cho caller một `InputStream` để đọc tiếp **sau khi `send` đã trả về**. Nhận được `HttpResponse<InputStream>` không có nghĩa body đã tải hết.

Trong JDK 17, Javadoc mô tả `HttpRequest.Builder.timeout` là timeout nhận response; hợp đồng của những phiên bản JDK mới hơn làm rõ thời gian đo ít nhất đến khi `HttpResponse` được tạo và bản hiện thực JDK có hành vi liên quan đến hoàn thành body subscriber. Vì semantics có thể phụ thuộc phiên bản JDK và `BodyHandler`, **không coi `request.timeout` là read-idle timeout độc lập bảo vệ mọi lần gọi `InputStream.read()` sau đó**. Nếu streaming cần hard duration, thiết kế cơ chế điều phối/cancellation riêng và test trên đúng runtime.

**Đóng `InputStream`** khi kết thúc hoặc bỏ download. Không giữ reference rồi đọc ngoài phạm vi lifecycle mà không có ownership/cleanup; body stream không được tiêu thụ có thể khiến tài nguyên HTTP bị giữ hoặc hủy không đúng.

### 7.3. Không hiểu nhầm sendAsync() là body streaming tự có deadline

```java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.orTimeout(5, TimeUnit.SECONDS);
```

`CompletableFuture.orTimeout` khiến future kết thúc ngoại lệ sau thời gian nhất định nếu chưa hoàn tất, nhưng **không nên mặc định điều đó luôn hủy HTTP exchange dưới mọi circumstances**. Khi cần dừng request, phải dùng cancellation của HTTP client/future đúng API, kiểm chứng hành vi transport, và tránh đặt timeout `orTimeout` bên ngoài rồi coi như tài nguyên đã được giải phóng.

Ví dụ cancellation được yêu cầu tường minh:

```java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// Khi business deadline đến hoặc caller không còn cần kết quả:
future.cancel(true);
```

JDK `sendAsync` xử lý cancellation theo semantics của implementation và body handler; một lần `cancel` không bảo đảm server chưa xử lý request hoặc socket được reuse. Với `ofInputStream`, caller cần đóng stream nhận được khi không còn dùng.

### 7.4. Nếu cần kiểm soát body stream chặt hơn

- Với body không quá lớn, đọc bằng `ofByteArray`/`ofString` và đặt deadline ở tầng operation thích hợp.
- Với file lớn, dùng `ofInputStream` hoặc `ofFile` theo contract và nắm rõ khi nào việc đọc thực sự kết thúc.
- Nếu cần idle timeout chính xác cho mỗi network read, cân nhắc backend hỗ trợ thuộc tính này công khai như OkHttp hoặc Reactor Netty.
- Đặt giới hạn kích thước, watchdog/progress policy và cleanup; không dựa vào `InputStream.available()` để kết luận response đã hoàn tất.
- Với response có Content-Length, kiểm tra số byte nhận được và checksum khi contract có checksum.

## 8. OkHttp: phân biệt readTimeout và callTimeout

OkHttp có các thuộc tính độc lập:

- `connectTimeout`: timeout thiết lập TCP socket.
- `readTimeout`: khoảng thời gian chờ một lần đọc dữ liệu; có thể áp cho response headers và response body reads.
- `writeTimeout`: thời gian chờ thao tác ghi.
- `callTimeout`: ngân sách tổng cho một `Call`, gồm DNS, connect, server processing và đọc response body.

### 8.1. Cấu hình một OkHttpClient dùng chung

```java
OkHttpClient client = new OkHttpClient.Builder()
    .connectTimeout(Duration.ofMillis(700))
    .readTimeout(Duration.ofSeconds(2))
    .writeTimeout(Duration.ofSeconds(2))
    .callTimeout(Duration.ofSeconds(8))
    .build();
```

Các con số chỉ là ví dụ; cần hiệu chỉnh theo SLO và kích thước response. Không đặt `readTimeout=2s` cho một SSE stream yêu cầu heartbeat mỗi 30 giây nếu không muốn cứ sau 2 giây không có bytes là bị ngắt.

### 8.2. Đọc body và đóng response

```java
Request request = new Request.Builder()
    .url("https://files.example/api/files/large")
    .get()
    .build();

Call call = client.newCall(request);

try (Response response = call.execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "Unexpected HTTP status " + response.code());
    }

    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Missing response body");
    }

    try (InputStream in = body.byteStream();
         OutputStream out = Files.newOutputStream(destination)) {
        in.transferTo(out);
    }
}
```

Với OkHttp, `execute()` có thể trả về sau khi đã nhận response headers; body được tiêu thụ tiếp qua `ResponseBody`. `readTimeout` bảo vệ khoảng chờ của network reads, còn `callTimeout` bảo vệ tổng thời gian call **khi đọc body** theo semantics của OkHttp.

**Không sử dụng**:

```java
Response response = client.newCall(request).execute();
InputStream in = response.body().byteStream();
// Bỏ quên close() hoặc trả stream sống ngoài quản lý.
```

Nếu response/body không được đóng, socket có thể bị giữ, pool bão hòa và những lời gọi tiếp theo timeout khi chờ tài nguyên.

### 8.3. Chứng minh read timeout không phải total deadline

Giả sử `readTimeout=1s`, server gửi 1 byte mỗi 900 ms. Nếu tầng network quan sát một read operation hoàn tất trước 1 giây, read timeout có thể liên tục được gia hạn; tổng call vẫn kéo dài đến khi đủ body. `callTimeout=5s` sẽ đặt trần cho toàn call, dù các reads nhỏ vẫn tiếp tục.

**Tuy nhiên**, chunking/buffering HTTP/2, TLS và OS có thể làm cách các lần đọc thực tế khác thời điểm test server viết từng byte. Test phải assert trên HTTP client thực, không chỉ dựa vào lịch gửi bytes ở server.

### 8.4. Hủy call khi không còn cần thiết

```java
Call call = client.newCall(request);

// Một thread/context khác có thể yêu cầu hủy:
call.cancel();
```

Hủy là thao tác best effort đối với network exchange; callback/reader có thể nhận `IOException` hoặc lỗi hủy. Không coi cancel là rollback của POST/PATCH ở server.

Nếu dùng `enqueue()` bất đồng bộ, nhớ rằng OkHttp `Dispatcher` quản lý async calls, còn giới hạn timeout và lifecycle body vẫn cần được xử lý trong callback. `Response` cần đóng cả khi callback chỉ đọc status và bỏ qua body.

## 9. Apache HttpClient 5: responseTimeout không phải absolute deadline

Với Apache HttpClient 5 classic, các cấu hình thường gặp gồm:

- `connectionRequestTimeout`: chờ lease từ pool.
- `connectTimeout`: cấu hình kết nối trong `ConnectionConfig` ở các bản mới.
- `responseTimeout`: thời gian đến khi response tới theo request configuration; có thể chi phối socket timeout trong quá trình exchange.
- `socketTimeout`: timeout ở I/O/socket-level trong `ConnectionConfig` hoặc `SocketConfig`, cần đọc semantics đúng backend.

Javadoc của `RequestConfig.Builder.setResponseTimeout` lưu ý rõ: **không phải deadline** và giá trị tuyệt đối có thể bị vượt, chẳng hạn do tự động thực thi lại request; một số HTTP transport multiplexing có thể không hỗ trợ. Đừng gọi `responseTimeout=3s` là “toàn bộ request phải hoàn tất dưới 3 giây”.

### 9.1. Cấu hình thực hành

```java
PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(40)
        .setMaxConnPerRoute(8)
        .setDefaultConnectionConfig(
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .setSocketTimeout(Timeout.ofSeconds(2))
                .build()
        )
        .build();

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .setResponseTimeout(Timeout.ofSeconds(3))
    .build();

CloseableHttpClient apacheClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .build();
```

Đoạn code tập trung các mức thời gian: 1 giây chờ pool, 700 ms connect, 2 giây socket-level và 3 giây response timeout. Các API `setSocketTimeout`/`setDefaultConnectionConfig` và precedence có thể đổi theo minor version; áp dụng đúng phiên bản Maven BOM của dự án.

**Không cộng** các timeout thành một guarantee về tổng duration. Một request có retry, redirect, TLS/proxy hoặc body đọc theo luồng có thể kéo dài hơn tổng dự tính nếu không có deadline chung và cơ chế ngắt thực thi.

### 9.2. Đọc streaming response đúng vòng đời

Apache HC5 khuyến nghị response handler để bảo đảm tài nguyên được đóng sau khi xử lý. Khi tự streaming, có thể dùng `executeOpen(...)` và try-with-resources:

```java
HttpGet get = new HttpGet(
    "https://files.example/api/files/large");

try (ClassicHttpResponse response =
         apacheClient.executeOpen(null, get, null)) {

    if (response.getCode() != 200) {
        throw new IOException(
            "Unexpected status " + response.getCode());
    }

    HttpEntity entity = response.getEntity();
    if (entity == null) {
        throw new IOException("Missing response entity");
    }

    try (InputStream in = entity.getContent();
         OutputStream out = Files.newOutputStream(destination)) {
        in.transferTo(out);
    }
}
```

Lược bỏ imports, file cleanup và checksum để làm rõ vòng đời. `executeOpen` là API khi ứng dụng **tự quản lý response lifetime**; nếu không cần giữ response mở, response handler thích hợp thường an toàn hơn.

### 9.3. Retry làm timeout tăng theo số attempt

Giả sử thư viện/adapter cho phép ba attempts, mỗi attempt có response timeout 3 giây. Tổng thời gian có thể vượt 9 giây khi cộng chờ pool, connect và backoff. Một request POST có thể đã được server xử lý trước khi body response bị timeout, nên retry phải xét idempotency key hoặc đối soát.

## 10. Spring RestClient và RestTemplate: timeout thuộc request factory

`RestClient` và `RestTemplate` là synchronous HTTP client abstractions. Chúng không tự định nghĩa một bộ header/body read-timeout semantics độc lập với transport. Kết quả khác nhau khi dùng `HttpComponentsClientHttpRequestFactory`, `JdkClientHttpRequestFactory`, `SimpleClientHttpRequestFactory` hoặc backend khác.

### 10.1. Gắn Apache backend đã cấu hình vào RestClient

```java
RestClient restClient = RestClient.builder()
    .baseUrl("https://files.example")
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(apacheClient))
    .build();
```

`apacheClient` là bean/shared instance từ mục trên. Spring lo tạo request và chuyển đổi response, còn Apache HTTP backend lo pool, timeout, streaming connection behavior. Không tạo `CloseableHttpClient` mới cho mỗi method.

### 10.2. Đọc file lớn bằng exchange callback

```java
Path destination = Path.of("/data/downloads/report.bin");

restClient.get()
    .uri("/api/reports/{id}/download", reportId)
    .exchange((request, response) -> {
        if (response.getStatusCode().value() != 200) {
            throw new IOException(
                "Unexpected status " + response.getStatusCode());
        }

        try (InputStream in = response.getBody();
             OutputStream out = Files.newOutputStream(destination)) {

            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                out.write(buffer, 0, n);
            }
        }
        return null;
    });
```

`exchange` nhận raw response khi headers đã có và cho code tự đọc body. Khi callback trả về, Spring có thể đóng response, vì vậy **không trả InputStream chưa tiêu thụ ra ngoài callback**. Bản code minh họa chưa có xử lý file dở dang, giới hạn byte, checksum và deadline; các điểm này cần bổ sung ở production.

**Lưu ý:** với `RestClient.exchange(...)`, status handlers của `retrieve()` không tự chạy. Phải tự xử lý 4xx/5xx trước khi streaming.

### 10.3. Một vòng kiểm tra deadline có đủ không?

Ví dụ đặt một phép kiểm tra thời gian trước mỗi lần `in.read(buffer)`:

```java
long deadlineNanos =
    System.nanoTime() + Duration.ofSeconds(10).toNanos();

while (true) {
    if (System.nanoTime() >= deadlineNanos) {
        throw new IOException("Business deadline exceeded");
    }

    int n = in.read(buffer); // Có thể block.
    if (n == -1) break;
    out.write(buffer, 0, n);
}
```

Đây **không phải hard deadline**: nếu `read()` bị block lâu hơn thời gian còn lại, code không kịp kiểm tra. Muốn giới hạn cứng, cần có **transport read timeout**, cancellation/close từ một scope điều phối khác hoặc thiết kế reactive với timeout operator thích hợp. Một vòng `System.nanoTime()` đơn lẻ chỉ kiểm soát thời gian **giữa** các lần read hoàn tất.

Nếu cần download lớn, cân nhắc size cap, checksum, ghi file tạm và chỉ atomic move sang đường dẫn cuối khi hoàn tất/kiểm tra thành công.

## 11. WebClient + Reactor Netty: network read timeout và publisher timeout

`WebClient` là reactive/non-blocking HTTP client. Với connector Reactor Netty, `HttpClient.responseTimeout(Duration)` được Javadoc mô tả là **khoảng thời gian tối đa giữa các lần đọc dữ liệu ở tầng network cho một response**; Reactor Netty thêm `ReadTimeoutHandler` sau khi gửi request và gỡ khi response đã nhận xong. Điều này khác một hard deadline tính từ lúc subscription đến khi toàn body kết thúc.

### 11.1. Cấu hình Reactor Netty connector

```java
ConnectionProvider provider =
    ConnectionProvider.builder("report-pool")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient nettyClient = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 700)
    .responseTimeout(Duration.ofSeconds(2));

WebClient reportClient = WebClient.builder()
    .baseUrl("https://reports.example")
    .clientConnector(
        new ReactorClientHttpConnector(nettyClient))
    .build();
```

**Giải thích:**

- Chờ connection từ pool có timeout riêng (1 giây).
- Connect có giới hạn 700 ms.
- `responseTimeout(2s)` là giới hạn khoảng ngừng của các network reads liên quan response, không phải “download toàn bộ response dưới 2 giây”.
- `WebClient` tự build ở đây phục vụ ví dụ; với Spring Boot nên cân nhắc inject builder đã được Boot auto-configured để giữ codecs, observation và resource policy.
- Nếu tự tạo `ConnectionProvider`, cần đăng ký lifecycle/disposal với Spring context; không dispose sau mỗi request.

### 11.2. Timeout cho response body hữu hạn

```java
Mono<byte[]> downloadSmall = reportClient.get()
    .uri("/api/reports/{id}/small", reportId)
    .retrieve()
    .bodyToMono(byte[].class)
    .timeout(Duration.ofSeconds(6));
```

`Mono.timeout(6s)` kiểm soát thời gian đến khi Mono phát kết quả hoặc hoàn tất. Với một response được gom vào `byte[]`, kết quả thường chỉ có sau khi body đã được nhận đủ; timeout vì thế bảo vệ **cả việc chờ headers và tải body/giải mã** tính từ subscription. Nếu user không subscribe, request thông thường không chạy.

Cấu hình này **không thay thế** response timeout ở network layer: phân loại được lỗi connect/pool/read-idle vẫn hữu ích cho chẩn đoán. Và `bodyToMono(byte[].class)` sẽ tạo dữ liệu trong memory, chỉ dùng khi payload có kích thước phù hợp và giới hạn buffer/size đã rõ.

### 11.3. Timeout của Flux theo emission

Với API phát NDJSON:

```java
Flux<ReportEvent> events = reportClient.get()
    .uri("/api/reports/{id}/events", reportId)
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(ReportEvent.class)
    .timeout(Duration.ofSeconds(5));
```

Ở đây `Flux.timeout(5s)` thường kiểm tra khoảng thời gian **đến phần tử đầu và giữa các phần tử `ReportEvent`**. Nếu server gửi vài bytes chưa tạo ra một event hoàn chỉnh, network có thể vẫn hoạt động, nhưng `Flux` không phát event và timeout vẫn xảy ra. Ngược lại, nếu events liên tục đến dưới 5 giây, Flux có thể chạy rất lâu mà không hết hạn.

`ReportEvent` là DTO ví dụ. Với SSE, cần dùng content negotiation phù hợp `text/event-stream` hoặc API decoder SSE đúng contract; không dùng `application/x-ndjson` cho mọi streaming endpoint.

### 11.4. Một overall deadline cho Flux có thời lượng không giới hạn?

`Flux.timeout(Duration)` không áp một tổng deadline cứng, vì nó tính lại theo phần tử. `Flux.take(Duration)` có thể **kết thúc thành công và cắt bớt stream** sau duration, không tự biểu thị “file/response bị thiếu dữ liệu” như một lỗi. Đừng dùng `take(Duration)` cho download cần kiểm tra tính toàn vẹn trừ khi application chủ động xử lý kết quả bị cắt.

Nếu cần trần thời gian tổng cho một dòng dữ liệu hữu hạn:

- Thiết kế publisher với **absolute deadline** được quản lý ở caller/adapter.
- Đặt watchdog có khả năng hủy subscription và đánh dấu outcome `deadline_exceeded`.
- Kết hợp transport idle timeout, policy progress và kiểm tra EOF/checksum.
- Phải phân biệt stream dài hạn hợp lệ với file download cần hoàn chỉnh.

Không gọi `block()` trên event-loop chỉ để áp deadline. Nếu phải dùng code imperative, chọn ranh giới và executor phù hợp hoặc dùng `RestClient`.

### 11.5. Response headers nhanh nhưng status lỗi

`retrieve()` mặc định báo 4xx/5xx (thường `WebClientResponseException`) trước khi trả success DTO. Nếu lỗi proxy trả 503 headers nhanh nhưng body `application/problem+json` rất chậm, việc đọc body lỗi cũng có thể chạm response timeout hoặc operation deadline. Đừng chỉ quan sát success-path streams; cần áp chính sách timeout và size limit cho **error bodies**.

## 12. Mô tả “timeout nhận headers” riêng trong WebClient như thế nào?

Một số transport không có API public chuyên biệt chính xác tên “response headers timeout”. Có thể đo và kiểm soát ở hai tầng:

**Tầng transport:** Reactor Netty `responseTimeout` giới hạn khoảng ngừng network reads khi chờ/nhận response, bao gồm giai đoạn trước headers theo cách triển khai. Nó cũng tiếp tục bảo vệ body; **không phải chỉ riêng headers**.

**Tầng reactive:** lấy status/headers thành một `Mono` rồi áp một timeout cho **mốc headers**. Ví dụ:

```java
Mono<HttpStatusCode> statusMono = reportClient.get()
    .uri("/api/reports/{id}", reportId)
    .exchangeToMono(response ->
        Mono.just(response.statusCode())
    )
    .timeout(Duration.ofSeconds(2));
```

Đây là ví dụ đo hạn trả về status mà **không đọc body**: `exchangeToMono` sẽ xử lý release body chưa tiêu thụ sau khi publisher hoàn tất. **Không dùng ví dụ này để tải file**, bởi nó cố ý bỏ body. Nếu muốn lấy status/headers **và tiếp tục stream body**, phải xử lý toàn bộ bên trong `exchangeToFlux(...)`/`exchangeToMono(...)` và thiết kế timeout phù hợp; không trả `ClientResponse` ra ngoài rồi đọc sau.

### 12.1. Khi cần body và header timeout tách biệt

Sơ đồ khái niệm:

```text
subscribed
  -> acquire/connect/write
  -> [header deadline: status + headers đã đến?]
  -> [stream body: idle network reads + minimum progress]
  -> [absolute deadline nếu operation hữu hạn]
  -> EOF/complete hoặc cancel/error
```

Nếu muốn một hard header deadline độc lập nhưng sau đó cho body 10 phút, có thể:

- Dùng connector/transport hỗ trợ event khi response headers đã nhận để đánh dấu/tắt timer header.
- Khởi tạo timer trong scope subscription và **hủy subscription** nếu deadline đến trước sự kiện headers.
- Sau headers, giữ stream với read-idle/progress policy và tổng deadline thích hợp.
- Viết integration test chứng minh timer headers **không cắt body hợp lệ** sau khi đã nhận headers.

Không đặt `.timeout(Duration.ofSeconds(2))` lên **toàn bodyToMono(file)** và gọi đó là “header-only timeout”: nó sẽ hủy request khi tổng việc nhận body vượt 2 giây.

## 13. HTTP/1.1, HTTP/2 và stream cancellation

HTTP/1.1 và HTTP/2 có cùng ý nghĩa status/headers/body ở mức HTTP, nhưng quản lý kết nối khác nhau.

### 13.1. HTTP/1.1

Một TCP connection thường phục vụ một response body đang hoạt động tại một thời điểm. Nếu caller bỏ đọc hoặc không đóng response, connection có thể bị giữ; pool chờ connection sẽ tăng.

Khi cancel giữa body, HTTP client có thể phải đóng connection nếu không thể đồng bộ lại framing/remaining body để reuse an toàn. Không yêu cầu một socket bị hủy phải được giữ để reuse.

### 13.2. HTTP/2

Nhiều HTTP streams có thể multiplex trên một TLS connection. Hủy một stream thường có cơ chế reset stream mà không nhất thiết đóng toàn bộ connection, nhưng hành vi cụ thể phụ thuộc HTTP implementation, gateway và tình trạng lỗi.

Do đó:

- Một stream download chậm không nhất thiết chiếm toàn bộ TCP connection, nhưng vẫn chiếm HTTP/2 flow-control/buffer và business resources.
- Một transport có `readTimeout` ở channel-level có thể ảnh hưởng nhiều streams nếu cấu hình không đúng phạm vi; dùng API mà thư viện công bố cho timeout **per response/request**.
- Không sao chép giải pháp dựa trên `Socket.setSoTimeout` từ HTTP/1.1 vào HTTP/2 mà không kiểm chứng.
- Connection count thấp không chứng minh số concurrent streams thấp; cần đo stream concurrency và bytes progress.

### 13.3. Cancellation là “ngừng quan tâm”, không phải rollback

Với POST tạo đơn hàng, sau khi server đã nhận request và xử lý database, client có thể timeout khi chờ headers/body. Gọi cancel chỉ chấm dứt sự chờ/trao đổi mạng ở client; **không bảo đảm thao tác tại server được đảo ngược**.

Retry chỉ được thực hiện khi:

- HTTP method/hợp đồng có idempotency phù hợp.
- Có idempotency key/deduplication khi là lệnh có side effect.
- Có attempt budget, backoff và remaining deadline.
- Phân loại timeout đang xảy ra **trước gửi request**, **chờ headers** hay **giữa body**, khi có đủ telemetry để suy luận.
- Nếu trạng thái server không rõ, có API truy vấn trạng thái hoặc reconciliation.

## 14. Body theo luồng: hoàn tất, bị cắt và không nhận đủ bytes

Một body đã nhận được một phần không có nghĩa request hoàn tất thành công. Cần phân biệt:

| Tình huống | Dấu hiệu | Quyết định |
|---|---|---|
| 200, Content-Length=100000, nhận đủ 100000 bytes | EOF/complete đúng kích thước | Có thể coi hoàn chỉnh nếu các kiểm tra khác đúng |
| 200, Content-Length=100000, mới nhận 40000 rồi reset | Premature EOF/connection reset | Lỗi download; xóa/giữ file tạm theo policy |
| Chunked response thiếu terminating chunk | Framing không hoàn chỉnh | Transport thường báo truncated body; không coi là success |
| HTTP/2 stream bị reset | Stream-level error | Phân loại lỗi, không coi data partial là hoàn chỉnh |
| 200, body tiếp tục nhỏ giọt vô hạn | Không có EOF | Overall deadline/progress policy phải quyết định kết thúc |
| 204 No Content hoặc HEAD | Không có body theo ngữ nghĩa HTTP | Không đặt kỳ vọng đọc bytes |
| SSE/NDJSON vô hạn theo contract | Không kỳ vọng EOF sớm | Dùng heartbeat, cancellation, reconnect và cursor |

### 14.1. Ghi ra file tạm, đổi tên chỉ sau khi xác minh

Quy trình an toàn:

1. Tạo file tạm trong thư mục download được phép.
2. Bắt đầu stream bytes, theo dõi số bytes và thời gian.
3. Nếu có `Content-Length` và contract cho phép, xác minh số bytes đã nhận đúng.
4. Nếu server cung cấp checksum/ETag phù hợp, xác minh theo phương pháp đã định nghĩa; không mặc định ETag luôn là MD5.
5. Nếu chưa hoàn tất, đóng stream/file, đánh dấu lỗi và dọn file tạm.
6. Chỉ khi toàn bộ điều kiện PASS mới move/rename file tạm thành file chính thức.

Không ghi thẳng vào đường dẫn dữ liệu production rồi để file lỗi/truncated được sử dụng như thành công.

### 14.2. Content-Length không giải quyết mọi trường hợp

Response nén (`Content-Encoding: gzip`) có thể khiến số bytes ở wire khác số bytes sau giải nén. Body có `Transfer-Encoding: chunked` không có Content-Length hữu ích theo cách thông thường. HTTP/2 xử lý framing khác HTTP/1.1. Vì thế, kiểm tra kích thước phải ở **đúng lớp đo** và dựa vào contract.

Một decoder có thể phát lỗi khi JSON bị cắt dù TCP close không tạo exception rõ ràng; đừng bắt exception rồi trả object mặc định chỉ để “hệ thống không lỗi”.

## 15. Retry khi đang đọc body: có thể tiếp tục từ chỗ dở không?

Không mặc định có thể tiếp tục một GET khi mới nhận 30% body. Những lựa chọn:

- **Restart toàn request:** phù hợp GET idempotent và payload nhỏ, nhưng tăng traffic và có thể đổi dữ liệu nếu resource đã thay đổi.
- **HTTP Range resume:** nếu endpoint hỗ trợ `Accept-Ranges`, `Range` và validator `If-Range`/ETag đúng, có thể yêu cầu phần chưa tải. Phải xử lý 206 Partial Content, `Content-Range` và kiểm tra byte ranges.
- **Application-level cursor:** NDJSON/SSE có event ID/offset thì reconnect bằng cursor/`Last-Event-ID`, xử lý duplicate/out-of-order theo contract.
- **Không retry:** nếu request là lệnh ghi, stream có side effects hoặc replay không an toàn.

Ví dụ pseudo-protocol:

```http
GET /api/files/42 HTTP/1.1
Range: bytes=40960-
If-Range: "strong-validator-from-server"
```

Server chỉ trả 206 nếu có thể thỏa điều kiện partial response; nếu resource đã thay đổi, có thể trả 200 và toàn bộ representation. Client phải xử lý cả hai, không cứ append bytes vào file cũ.

### 15.1. Nguy cơ “retry storm” từ timeout ngắn

Giả sử upstream có 50 requests/giây, thỉnh thoảng mất 2 giây mới trả headers. Nếu 500 clients đều có header timeout 1 giây và retry hai lần ngay lập tức, upstream có thể phải xử lý gần gấp ba số request ban đầu, khiến thời gian chờ còn dài hơn.

Cần backoff có jitter, giới hạn concurrent retry, circuit breaker/bulkhead và deadline chung. Retry phải dựa vào **khả năng tạm thời của nguyên nhân**, không phải mọi `IOException` đều được retry.

## 16. Thiết kế một deadline xuyên suốt nhiều tầng

Ví dụ SLO của API gateway yêu cầu trả kết quả trong **6 giây**. Gateway gọi một downstream GET và giải mã DTO.

Phân bổ ban đầu:

| Pha | Giới hạn minh họa | Vì sao |
|---|---|---|
| Pool acquire | 400 ms | Tránh xếp hàng quá lâu khi pool quá tải |
| TCP connect | 600 ms | Bảo vệ socket establishment |
| TLS handshake | 800 ms | Bảo vệ đàm phán bảo mật |
| Chờ response headers | 2 s | Bảo vệ server processing/first response |
| Body read-idle | 1 s | Tránh body đứng im |
| Total operation | 5 s | Bao gồm các pha, decode và retry |
| Dự phòng gateway | 1 s | Trả lỗi/cleanup trong SLO 6 s |

**Không cộng** các con số trên thành thời hạn thực tế: chúng là giới hạn cục bộ có thể chồng lắp và không nhất thiết loại trừ nhau. Quy tắc là:

\[
T_{\mathrm{operation}} \le T_{\mathrm{business\ budget}}
\]

Mọi attempt mới chỉ được bắt đầu nếu có đủ remaining budget; timeout con không được dài vô lý so với thời gian còn lại. Với download hữu hạn lớn, budget tổng có thể phụ thuộc vào kích thước/số byte đã nhận và SLO của endpoint.

### 16.1. Dùng monotonic clock để tính remaining budget

Trong Java:

```java
long started = System.nanoTime();
long budget = Duration.ofSeconds(5).toNanos();

long elapsed = System.nanoTime() - started;
long remainingNanos = budget - elapsed;

if (remainingNanos <= 0L) {
    throw new DeadlineExceededException();
}
```

`DeadlineExceededException` do ứng dụng định nghĩa. `System.nanoTime()` dùng để đo **khoảng thời gian đã trôi qua**, không liên quan đến wall-clock time/NTP. Tuy nhiên, chỉ kiểm tra remaining budget trước request **không** tự hủy một network read đang bị block; phải đưa giới hạn vào transport/cancellation mechanism.

### 16.2. Ai là chủ của deadline?

Thông thường, tầng adapter/gateway sở hữu total deadline và kết hợp:

- Timeout của connection pool/transport.
- Context cancellation của HTTP request phía trên.
- Giới hạn decode/body size.
- Retry/backoff policy.
- Trace/span outcome và metrics.

Một deadline được khai báo nhưng không được propagation xuống HTTP attempt và cancellation thường chỉ là lời hứa trên giấy.

## 17. Phân loại exception và dữ liệu quan sát

Timeout là triệu chứng; cần biết **timeout của pha nào** để quyết định xử lý.

| Nhóm | Dấu hiệu | Có HTTP status không? | Hướng chẩn đoán |
|---|---|---|---|
| DNS resolution failure | Không resolve được host | Thường không | DNS, network, cấu hình host |
| Pool-acquire timeout | Không được cấp connection | Không | Pool pending, leased, max, body leak |
| Connect timeout | Không thiết lập TCP connection | Không | Network/host/route, firewall, quota |
| TLS handshake timeout/failure | Không hoàn tất TLS | Không | Cert, proxy, TLS negotiation |
| Wait for headers timeout | Chưa nhận được response status/headers | Không | Upstream queue/processing, proxy |
| Body read-idle timeout | Đã có headers, thiếu tiến độ network reads | Có thể đã thấy status | Streaming, server stall, proxy idle |
| Publisher/overall deadline | Thao tác vượt budget | Có thể có hoặc chưa | Tổng phases, retries, decode, scheduler |
| Premature EOF/stream reset | Body bị cắt sau headers | Có thể có | Network, proxy, upstream crash |
| Decode failure | Body không map được DTO | Thường có status | Schema, Content-Type, body truncated |

**Cẩn thận:** `SocketTimeoutException`, `ReadTimeoutException`, `HttpTimeoutException`, `WebClientRequestException` hay một wrapper của Spring không tự tiết lộ chính xác pha nếu không có event traces/stack context. Đừng suy status=504 chỉ vì client ném timeout; một timeout trước headers có thể **không có status HTTP từ upstream**. Gateway có thể trả 504 ra bên ngoài theo hợp đồng, nhưng log nội bộ phải giữ lỗi gốc.

### 17.1. Mốc thời gian nên đo

Ghi ít nhất:

- `request_started_at`.
- `connection_acquired_at` (nếu transport cung cấp).
- `request_headers_sent_at` hoặc end-of-write.
- `response_headers_received_at`.
- `response_body_first_byte_at` (nếu instrument được).
- `response_body_last_byte_at` / completion.
- `bytes_received`, `expected_bytes`, `body_complete`.
- `retry_attempt`, `cancel_reason` và `timeout_phase`.

Không đưa token, cookie, query string nhạy cảm hoặc body thô vào metrics. Dùng route templates và upstream name có cardinality thấp.

### 17.2. Chỗ nào đo headers?

- **OkHttp `EventListener`:** có callback liên quan response headers start/end và response body start/end; hữu ích tách timing.
- **Reactor Netty:** lifecycle hooks như `doOnResponse` khi response headers đã nhận, `doAfterResponseSuccess` khi response nhận xong; đo thêm timestamp bắt đầu từ request.
- **JDK HttpClient:** với custom `BodyHandler`, `ResponseInfo` tới khi initial response metadata đã sẵn; log timing có thể đo riêng theo phase.
- **Apache HC5:** metrics/execution chain/interceptor có thể lấy timing; cần tránh tự đọc body vì logging làm stream bị consume.

**Không suy ra body hoàn tất từ sự kiện “headers received”.** Với stream, metric chỉ đo đến headers sẽ luôn báo latency thấp giả tạo.

## 18. Kiểm thử có tính quyết định bằng HTTP stub server

`MockRestServiceServer` có ích khi kiểm thử converter/status ở tầng Spring, nhưng **không** tự chứng minh socket timeout, delay thực hoặc response body streaming. Với bài này, dùng MockWebServer, WireMock hoặc server stub có kiểm soát network timing.

### 18.1. Bốn tình huống cốt lõi

| Tình huống | Stub trả về | Assertion |
|---|---|---|
| **Headers chậm** | Giữ status/headers 2 s sau khi nhận request | Header/response timeout được kích hoạt đúng; không có body được coi đã hoàn tất |
| **Headers nhanh, body trễ** | Headers trả ngay, trì hoãn byte body đầu 2 s | Headers metric thấp, read-idle/body timeout phát lỗi |
| **Body nhỏ giọt** | Headers nhanh, gửi 1 byte mỗi 900 ms | Read-idle 1 s có thể không lỗi, overall deadline phải quyết định |
| **Body bị cắt** | Content-Length lớn, server đóng sau vài bytes | Download lỗi và file tạm không được publish |

Các test phải có **deadline riêng để không treo CI**, kiểm tra request count và cleanup.

### 18.2. MockWebServer: headers delay

Ví dụ với MockWebServer 4.x:

```java
MockWebServer server = new MockWebServer();
server.start();

try {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "text/plain")
        .setHeadersDelay(2, TimeUnit.SECONDS)
        .setBody("ready"));

    OkHttpClient client = new OkHttpClient.Builder()
        .readTimeout(Duration.ofMillis(500))
        .callTimeout(Duration.ofSeconds(3))
        .build();

    Request request = new Request.Builder()
        .url(server.url("/slow-headers"))
        .build();

    assertThrows(IOException.class, () -> {
        try (Response response = client.newCall(request).execute()) {
            Objects.requireNonNull(response.body()).string();
        }
    });
} finally {
    server.shutdown();
}
```

Đoạn minh họa lược bỏ imports/JUnit setup. `setHeadersDelay` là API của MockWebServer được dùng trong nhiều phiên bản 4.x; khi dùng artifact/version khác, kiểm tra API tương ứng. Trong production test, assert loại lỗi/elapsed range phù hợp, không chỉ assert bất kỳ `IOException` nào rồi coi là đã kiểm tra đúng **header** timeout.

### 18.3. MockWebServer: body nhỏ giọt

```java
server.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/octet-stream")
    .setBody("abcdefghij")
    .throttleBody(1, 900, TimeUnit.MILLISECONDS));

OkHttpClient client = new OkHttpClient.Builder()
    .readTimeout(Duration.ofSeconds(1))
    .callTimeout(Duration.ofSeconds(3))
    .build();

Request request = new Request.Builder()
    .url(server.url("/slow-body"))
    .build();

assertThrows(IOException.class, () -> {
    try (Response response = client.newCall(request).execute()) {
        Objects.requireNonNull(response.body()).bytes();
    }
});
```

Về kỳ vọng: body cần nhiều hơn 3 giây nếu gửi một byte mỗi 900 ms, còn từng khoảng đợi đọc thông thường dưới 1 giây. Vì vậy **call timeout** mới là bảo vệ tổng. Các lập lịch TCP/TLS/socket trên CI có thể làm thí nghiệm sát ngưỡng không ổn định; trong test chuẩn nên tăng khoảng cách giữa ngưỡng idle và nhịp gửi, ví dụ read timeout 2 giây với chunk mỗi 300 ms và total deadline 1,5 giây. Không hardcode assertion “read timeout chắc chắn không bao giờ xảy ra” ở mọi môi trường.

### 18.4. Body trễ sau khi đã gửi headers

Stub có thể trả headers ngay nhưng dùng `setBodyDelay(...)` hoặc một handler streaming để giữ body chưa gửi. Test cần ghi hai mốc rõ ràng:

- `headers_received_at` đến rất sớm.
- `body_first_byte_at` trễ vượt ngưỡng.

Nếu client chỉ bảo vệ connect timeout/header timeout, thao tác đọc body có thể chờ rất lâu. Nếu có read-idle timeout tại network layer, nó cần phát lỗi theo semantics của backend.

### 18.5. Không assert chỉ “response status = 200”

Một response body chưa nhận hết **không phải** một kết quả tải file thành công. Test phải kiểm tra EOF, expected byte count/checksum, resource cleanup và file tạm đã được xóa/giữ ở trạng thái lỗi theo thiết kế.

## 19. Ma trận kiểm thử mở rộng

| Test | Thiết lập | Điều phải kiểm tra |
|---|---|---|
| Chờ pool | Pool max=1, request đầu giữ body | Acquire timeout xảy ra trước network send của request sau |
| DNS chậm/lỗi | Resolver stub hoặc host không tồn tại | Phân loại DNS riêng, không nhầm 503 |
| TCP connect refused | Port đóng | Connect failure, không có HTTP status |
| TLS handshake đứng | Stub TLS/proxy chậm | Handshake timeout/cancel |
| Request body upload chậm | Server nhận bytes rất chậm | Write timeout, business deadline |
| Server xử lý chậm | Delay headers | Header/response timeout |
| Server trả headers rồi dừng | Header ngay, body không đến | Body read-idle timeout |
| Trickle bytes | Chunks nhỏ đều đặn | Idle không thay thế overall deadline |
| NDJSON bytes đến nhưng không đủ record | Server gửi một nửa JSON liên tục | Network reads có thể tiến triển, Flux event timeout |
| HTTP/1.1 chunked bị cắt | Thiếu terminating chunk | Truncated response, không publish file |
| Content-Length thiếu bytes | Server đóng sớm | Body incomplete, size mismatch |
| HTTP/2 stream reset | RST_STREAM giữa data | Stream error, không mặc định retry non-idempotent |
| 204/HEAD | Không body | Không chờ body vô ích |
| 4xx body lỗi rất chậm | Error status nhanh, Problem Details chậm | Error-body timeout và size cap |
| Stream SSE heartbeat | Heartbeat đều, event thưa | Heartbeat policy khác event emission timeout |
| Consumer chậm | Backpressure/slow subscriber | Buffer/memory, cancellation cleanup |
| Cancel khi download | Cancel subscription/call giữa body | Tài nguyên được cleanup, không publish file lỗi |
| Retry timeout sau POST | Upstream ghi dữ liệu rồi mất response | Idempotency key/dedup, không nhân bản ghi |
| Nhiều pod | Nhiều caller cùng slow upstream | Admission, pool pressure, timeout storm |
| Client shutdown | Dừng context khi in-flight | Hủy/drain phù hợp, không leak socket/thread |

**Test phân cấp:** unit tests cho deadline/progress policy; integration tests dùng socket thật cho timeout và body lifecycle; load tests cho pool, retries và tail latency. Tránh test thời gian dựa vào `Thread.sleep(...)` sát ngưỡng làm điều kiện duy nhất, dùng latch/barrier và timeout budget có biên.

## 20. Những hiểu lầm phổ biến

1. **“Connect timeout 1 giây nghĩa là server phải trả headers dưới 1 giây.”** Không: connect khác chờ response.
2. **“Đã nhận 200 OK thì HTTP call đã hoàn tất.”** Không, body có thể còn chưa gửi.
3. **“Read timeout 2 giây bảo đảm toàn file tải xong trong 2 giây.”** Không: thường là timeout cho một khoảng đọc/không có dữ liệu.
4. **“Network read và một phần tử Flux là một.”** Không: codec/parser có thể gom nhiều reads mới emit element.
5. **“Flux.timeout(5s) là hard total deadline 5 giây.”** Không: có thể reset sau mỗi onNext.
6. **“Reactor Netty responseTimeout(2s) chỉ chờ headers.”** Không: áp cho khoảng network reads trong response, bao gồm body.
7. **“Apache responseTimeout(3s) là absolute deadline.”** Javadoc nói rõ không phải.
8. **“JDK send(..., ofInputStream()) chỉ trả về sau khi toàn file đã tải.”** Không: caller còn đọc stream sau đó.
9. **“InputStream.available()=0 nghĩa là EOF.”** Không, nó không phải phép thử tải hoàn tất.
10. **“Gọi CompletableFuture.orTimeout chắc chắn dừng network.”** Không được giả định; cần cancellation thực.
11. **“Cancel POST nghĩa là server không ghi dữ liệu.”** Không, phải dùng idempotency/reconciliation.
12. **“Trickle bytes là bằng chứng upstream khỏe.”** Không nếu tốc độ không đủ để đạt SLO.
13. **“Một file bị cắt nhưng có 200 status vẫn có thể publish.”** Không: thiếu tính toàn vẹn.
14. **“SSE nên có tổng download timeout 10 giây.”** Không nếu stream được thiết kế mở lâu; dùng heartbeat/reconnect.
15. **“Chỉ cần timeout ở application, không cần transport read timeout.”** Sai khi blocking read không thể bị vòng check thời gian ngắt ngay.
16. **“Tăng read timeout sửa mọi timeout.”** Không nếu vấn đề nằm ở pool acquire, connect/TLS hoặc server queue.
17. **“Retry được mọi timeout GET/POST như nhau.”** Không: thao tác ghi cần kiểm soát idempotency, body replay và deadline.
18. **“Mock bodyToMono trả DTO chứng minh timeout mạng.”** Không: phải test với HTTP stub/network delay thật.
19. **“Error body không cần timeout.”** Không: proxy/server cũng có thể gửi error body chậm/vô hạn.
20. **“Một socket được reuse kể cả khi bỏ đọc body.”** Không đảm bảo, body/resource lifecycle quyết định.

## 21. Checklist triển khai production

- [ ] Xác định từng API là JSON hữu hạn, download hữu hạn hay streaming dài hạn.
- [ ] Phân biệt pool acquire, DNS/connect, TLS, request write, response headers và body reads.
- [ ] Có metric riêng time-to-headers và thời gian nhận body hoàn chỉnh.
- [ ] Đặt read-idle timeout theo transport, biết rõ nó giám sát network reads hay decoded elements.
- [ ] Có overall deadline cho thao tác hữu hạn và ngân sách cho retries.
- [ ] Với download lớn, có size cap, minimum-progress policy nếu cần và kiểm tra checksum/Content-Length.
- [ ] Không dùng `Flux.timeout(Duration)` làm hard total deadline cho stream có emission liên tục.
- [ ] Với JDK `ofInputStream`, quản lý InputStream lifetime/cancellation và test trên JDK version thực.
- [ ] Với OkHttp, phân biệt `readTimeout` với `callTimeout`; đóng `Response`/`ResponseBody`.
- [ ] Với Apache HC5, không xem `responseTimeout` là absolute deadline; đặt pool acquire riêng.
- [ ] Với Spring RestClient/RestTemplate, xác định `ClientHttpRequestFactory` thật.
- [ ] Với WebClient, xác định connector, network timeout, publisher timeout và DataBuffer lifecycle.
- [ ] Không return stream chưa tiêu thụ khỏi callback đã đóng HTTP response.
- [ ] Không publish file tải dở; dùng file tạm, EOF, checksum và atomic move nếu phù hợp.
- [ ] Có chính sách cancel khi caller bỏ request; cleanup response, subscription và connection.
- [ ] Cancel không được xem là rollback; POST/PATCH có idempotency key/đối soát.
- [ ] Retry có giới hạn, jitter và remaining business deadline.
- [ ] Error body cũng có giới hạn kích thước, thời gian và logging redaction.
- [ ] Metrics phân biệt header timeout, body timeout, premature EOF và overall deadline.
- [ ] Trace/log không chứa token, cookie, URL query nhạy cảm hoặc raw body.
- [ ] Test headers delayed, body delayed, drip feed, truncated stream, HTTP/2 reset và cancellation.
- [ ] Load test với connection pool gần saturation và upstream response chậm.
- [ ] Các timeout trong tài liệu, code và dashboard cùng dùng đơn vị và điểm bắt đầu rõ ràng.

## 22. Câu hỏi tự kiểm tra

1. Một server hoàn tất TCP/TLS sau 50 ms nhưng sau 10 giây mới trả status 200. Connect timeout 1 giây có giúp không? Cần loại timeout nào?
2. Một server trả headers ngay và gửi một byte mỗi 0,9 giây. Vì sao read-idle timeout 1 giây chưa chắc ngắt download dù file mất vài phút?
3. TTFB có thể nghĩa “byte đầu tiên của HTTP response” hay “byte đầu tiên của body”? Nên đặt tên metrics thế nào?
4. Nếu một Flux nhận network bytes liên tục nhưng parser chỉ phát một JSON record mỗi 30 giây, `Flux.timeout(5s)` có thể xảy ra không?
5. Trong OkHttp, `callTimeout` khác `readTimeout` ở đâu? Khi nào cần cả hai?
6. Trong JDK HttpClient, `BodyHandlers.ofInputStream()` thay đổi vòng đời đọc body so với `BodyHandlers.ofString()` như thế nào?
7. Vì sao `CompletableFuture.orTimeout(...)` không đủ để kết luận network request đã bị hủy?
8. Javadoc Apache HC5 nói gì về `responseTimeout` và absolute deadline?
9. Reactor Netty `responseTimeout(Duration)` có nghĩa chỉ chờ response headers không? Nó liên hệ với `ReadTimeoutHandler` ra sao?
10. Vì sao `Flux.timeout(5s)` và `Mono<byte[]>.timeout(5s)` có outcome khác khi response được stream từng phần?
11. Tại sao phép kiểm tra `System.nanoTime()` trước `InputStream.read()` không tạo hard deadline?
12. HTTP/2 hủy một stream có nhất thiết đóng toàn TCP connection không?
13. Nếu response status là 200 nhưng Content-Length=100000 trong khi chỉ nhận 40000 bytes, trạng thái download nên là gì?
14. Với HTTP Range, tại sao phải kiểm tra 206/200 và ETag trước khi append phần mới vào file cũ?
15. Khi POST đã được server ghi vào database nhưng body response bị ngắt, retry an toàn cần những gì?
16. Đề xuất test có deadline và stub server cho hai trường hợp “headers chậm” và “headers nhanh, body ngừng”.
17. Tại sao SSE heartbeat timeout cần khác JSON GET total deadline?
18. Liệt kê những metrics giúp phân biệt pool-acquire timeout, header timeout, body idle timeout và client cancellation.
19. Nếu error response 422 có Problem Details body rất chậm, client nên xử lý thời gian và kích thước ra sao?
20. Thiết kế một chính sách download file 500 MB có resume, checksum, read-idle timeout, minimum progress và final deadline.

## 23. Tài liệu tham khảo

- **Reactor Netty HttpClient Javadoc — `responseTimeout`:** mô tả khoảng tối đa giữa network read operations, cơ chế `ReadTimeoutHandler`. https://projectreactor.io/docs/netty/1.1.26/api/reactor/netty/http/client/HttpClient.html
- **Reactor Netty — HTTP Client Reference:** các timeout transport, lifecycle hooks và response receiving. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`/`exchangeToFlux` và giải phóng body chưa tiêu thụ. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebClient Configuration:** connector, codec, Reactor Netty resources và timeout. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — REST Clients:** `RestClient`, `RestTemplate` và request factories. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Java SE 17 — HttpRequest.Builder:** timeout request và URI/header. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java SE 26 — HttpRequest.Builder:** mô tả thêm phạm vi timer đến lúc có response và ghi chú implementation về body subscriber. https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java SE 17 — HttpResponse.BodyHandlers:** hành vi xử lý body dạng String, file, InputStream. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html
- **OkHttp — Calls:** lifecycle, timeout của call, cancellation và response body. https://square.github.io/okhttp/features/calls/
- **OkHttp — API OkHttpClient.Builder:** `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout`. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/-builder/
- **Apache HttpClient 5 — RequestConfig.Builder Javadoc:** `connectionRequestTimeout`, `responseTimeout` không phải deadline. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html
- **Apache HttpClient 5 — Connection management:** pool lease, connect/socket timeout, quản lý response. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **RFC 9110 — HTTP Semantics:** response, status, Content-Length, Range, validators và method semantics. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9112 — HTTP/1.1:** message framing và chunked transfer encoding. https://www.rfc-editor.org/rfc/rfc9112
- **RFC 9113 — HTTP/2:** streams, frames, multiplexing và reset. https://www.rfc-editor.org/rfc/rfc9113

**Ghi nhớ:** Chờ **response headers**, chờ từng lần **đọc body**, và chờ **toàn thao tác hoàn tất** là ba đồng hồ khác nhau. Read-idle timeout bắt server im lặng nhưng không nhất thiết phát hiện body “nhỏ giọt”; deadline tổng bắt request kéo dài nhưng không tự chứng minh server đã rollback khi cancel. HTTP client tin cậy cần đặt đúng timeout trên transport, xử lý stream đến EOF, kiểm tra tính toàn vẹn, hủy/đóng tài nguyên và kiểm thử từng pha bằng HTTP server thật.
