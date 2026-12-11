# Connection refused, connection reset và broken pipe

## 1. Ba lỗi mạng dễ nhầm nhưng xảy ra ở các giai đoạn khác nhau

Một HTTP client gửi request đến Inventory API và thỉnh thoảng ghi nhận:

```text
java.net.ConnectException: Connection refused

java.net.SocketException: Connection reset

java.net.SocketException: Broken pipe
```

Cả ba đều có thể xuất hiện dưới dạng lỗi I/O, nhưng chúng mô tả những tình huống khác nhau:

- **Connection refused:** client không thiết lập được TCP connection tới đích. Thường có một TCP RST trả về ngay khi client gửi SYN vì không có listener hoặc network policy chủ động reject.
- **Connection reset:** một TCP connection/exchange đang được sử dụng bị reset bất ngờ bởi peer hoặc thiết bị trung gian. Client có thể đã gửi request, đang đọc response hoặc đang truyền body.
- **Broken pipe:** ứng dụng đang ghi dữ liệu vào một socket mà phía bên kia đã đóng/reset; hệ điều hành báo thao tác write không thể tiếp tục.

Đây là những tín hiệu ở **tầng TCP/socket**. Chúng không tự nói rằng:

- HTTP server đã nhận hay xử lý business request chưa.
- POST đã tạo invoice/payment/shipment hay chưa.
- Request body đã tới server đầy đủ chưa.
- Có nên retry ngay hay không.
- Lỗi thuộc ứng dụng, load balancer, proxy, firewall hay provider.

Bài thuộc chương **Vận hành và sự cố** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Module thiết kế HTTP client tin cậy cho tích hợp dịch vụ, từ URI/header/method/response đến authentication, timeout, retry và connection management, thực hành JDK HttpClient, Spring RestClient/WebClient và kiểm thử các tình huống mạng bất thường.

Sau bài này, bạn có thể:

1. Phân biệt refused, reset, broken pipe với DNS, timeout, TLS và HTTP status errors.
2. Giải thích TCP handshake, FIN/RST, half-close, stale keep-alive và connection pooling.
3. Chẩn đoán lỗi theo request phase, host/port, proxy, load balancer và server logs.
4. Xử lý lỗi trong JDK HttpClient, RestClient và WebClient mà không che mất nguyên nhân.
5. Thiết kế retry có giới hạn, deadline, idempotency và replayable request body.
6. Tái hiện lỗi bằng test server/fault injection và xây runbook production.

> **Phạm vi:** Ví dụ Java 17+, Spring Framework 6.x/Spring Boot 3.x, JDK HttpClient và Reactor Netty. Exception class/message cụ thể phụ thuộc OS, JDK, HTTP connector, TLS provider và nơi lỗi phát sinh. Bài mô tả cách phân tích, không coi một chuỗi exception là bằng chứng duy nhất về root cause.

## 2. Bản đồ nhanh: lỗi xảy ra trước hay sau khi TCP connection hình thành?

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant N as Network / Proxy
    participant S as Server
    C->>N: TCP SYN
    alt Không có listener / reject
        N-->>C: TCP RST
        Note over C: Connection refused
    else TCP handshake thành công
        N->>S: SYN / SYN-ACK / ACK
        C->>S: HTTP request bytes
        alt Peer hoặc middlebox reset connection
            S--xC: TCP RST
            Note over C: Connection reset
        else Peer đóng socket rồi client còn write
            S-->>C: TCP FIN
            C->>S: Write vào socket đã đóng
            Note over C: Broken pipe / write failure
        else Response bình thường
            S-->>C: HTTP response
        end
    end
```

Sơ đồ là trực giác, không phải mọi packet trace đều có đúng thứ tự đơn giản như vậy. RST có thể do server process, kernel, firewall hoặc proxy; FIN có thể đến trước khi ứng dụng phát hiện socket không còn phù hợp. Với TCP, lỗi có thể được phát hiện **ở một thao tác I/O sau thời điểm peer đóng**, không nhất thiết ngay khi FIN/RST tới.

### 2.1. So sánh các triệu chứng

| Triệu chứng | Thời điểm thường thấy | Điều nó nói | Điều nó không chứng minh |
| --- | --- | --- | --- |
| Connection refused | `connect()`/TCP handshake | Không kết nối được tới socket đích | Không chứng minh provider business service đã nhận request |
| Connection reset | Sau khi bắt đầu kết nối hoặc trao đổi dữ liệu | Connection bị reset bất ngờ | Không cho biết server đã xử lý request tới đâu |
| Broken pipe | Khi ghi request/body | Write vào connection đã đóng/không còn dùng được | Không chứng minh request chưa được xử lý |
| Connect timeout | Chờ handshake quá lâu | Không nhận được kết quả connect đúng hạn | Không giống refused; có thể bị drop/filter |
| Read/response timeout | Đã gửi hoặc chờ response quá lâu | Không nhận dữ liệu trong timeout policy | Không chứng minh server chưa xử lý |
| DNS failure | Trước TCP connect | Không resolve được host | Không phải refused/reset |
| TLS handshake failure | Sau TCP connect | TLS negotiation/trust/identity lỗi | Không phải HTTP 401/403 |
| HTTP 502/503/504 | Nhận HTTP response | Gateway/server trả status | Không phải TCP socket exception ở caller |

### 2.2. Phân loại theo tầng

```text
DNS:
  UnknownHostException / resolver error

TCP connect:
  ConnectException / connection refused / connect timeout

Established TCP I/O:
  SocketException: connection reset / broken pipe

TLS:
  SSLHandshakeException / certificate / protocol failure

HTTP:
  401 / 403 / 429 / 502 / 503 / 504

Application contract:
  JSON decode / validation / business error
```

Một gateway có thể biến upstream TCP failure thành HTTP 502/503 cho client. Khi đó caller thấy HTTP response; gateway logs mới có socket exception gốc. Cần xác định **exception xuất hiện ở hop nào**.

## 3. TCP lifecycle: SYN, ACK, FIN và RST

HTTP/1.1 thường chạy trên TCP (trừ khi dùng transport khác); HTTP/2 cũng có thể chạy trên TCP/TLS. Để đọc socket errors, cần hiểu vòng đời connection:

### 3.1. Ba bước TCP handshake

```text
Client                         Server
  | -------- SYN -------------> |
  | <------ SYN + ACK --------- |
  | -------- ACK -------------> |
  |                              |
  |       TCP established        |
```

Sau handshake, hai bên có thể gửi byte stream hai chiều. TCP không biết HTTP request, JSON, invoice hay business transaction; nó chỉ vận chuyển byte theo thứ tự.

### 3.2. Graceful close bằng FIN

FIN báo một bên không còn gửi dữ liệu theo hướng đó. TCP có thể half-close: một hướng đã kết thúc nhưng hướng còn lại vẫn có thể gửi/nhận dữ liệu cho đến khi đóng hoàn toàn.

```text
Client                         Server
  | -------- FIN -------------> |
  | <-------- ACK -------------- |
  | <-------- FIN -------------- |
  | -------- ACK -------------> |
  |       connection closed     |
```

Trong thực tế HTTP keep-alive, server có thể đóng idle connection bằng FIN để giải phóng tài nguyên. Client pool có thể chưa kịp cập nhật state hoặc FIN đang trên đường tới client; lần borrow tiếp theo có thể đụng race nếu stale connection bị tái sử dụng.

### 3.3. Abort/reset bằng RST

RST reset connection ngay, không phải graceful close. Nó có thể được gửi khi:

- Một port không có listener nhận SYN.
- Process/server đóng socket theo kiểu abortive close.
- Firewall/security appliance reject bằng TCP reset.
- Load balancer/proxy không còn backend/connection hợp lệ.
- Peer nhận segment không hợp lệ theo state machine hoặc connection state đã mất.
- Middlebox hết state/timeout và chủ động reset.

RST có thể xảy ra trước hoặc sau khi client đã gửi một phần request. **TCP reset không phải biên giao dịch nghiệp vụ.**

### 3.4. FIN và RST không đồng nghĩa

| FIN | RST |
| --- | --- |
| Báo đóng hướng gửi một cách graceful | Hủy/reset connection |
| Có thể còn dữ liệu đang được đọc theo hướng kia | Các thao tác I/O tiếp theo thường fail |
| Hay gặp khi keep-alive idle timeout | Có thể gặp do abort, policy reject hoặc connection state lỗi |
| Có thể tạo stale pooled socket race | Có thể tạo reset ngay khi đọc/ghi |

Đừng dùng “peer closed connection” làm một error category chung nếu runbook cần phân biệt graceful close, reset, timeout và stale-pool reuse.

## 4. Connection refused: TCP connect không tìm thấy listener phù hợp

`Connection refused` thường xảy ra trước khi HTTP request được gửi. Client gọi `connect()` tới một IP/port; hệ thống đích hoặc network path trả về một phản hồi từ chối, thường là RST.

### 4.1. Những nguyên nhân thường gặp

1. HTTP server chưa start hoặc crash/restart.
2. Service listen ở port khác với port client đang gọi.
3. Process chỉ bind `127.0.0.1` nhưng client truy cập qua interface/container IP.
4. Docker/Kubernetes Service targetPort/port mapping sai.
5. Pod chưa ready hoặc không có healthy endpoint.
6. Firewall/network policy chủ động reject.
7. Load balancer/proxy không có listener trên port được cấu hình.
8. DNS resolve ra địa chỉ cũ hoặc sai environment.
9. Service mesh sidecar/proxy chưa ready hoặc listener config không khớp.

### 4.2. Connection refused khác timeout

- **Refused:** có phản hồi từ chối nhanh; thường client biết port/connection không được accept.
- **Timeout:** SYN hoặc handshake không có kết quả trong thời gian chờ; có thể packet bị drop, route blackhole, firewall silent-drop, network congestion hoặc host không phản hồi.

Firewall có thể `REJECT` (client nhận refused/reset) hoặc `DROP` (client đợi timeout). Chỉ dựa exception không thể kết luận firewall đã chặn.

### 4.3. Ví dụ JDK HttpClient

```java
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("http://127.0.0.1:18081/health"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    System.out.println(response.statusCode());
} catch (ConnectException error) {
    // Destination refused the TCP connection.
    // No HTTP response exists for this attempt.
    throw new IllegalStateException(
            "Inventory endpoint refused connection", error);
} catch (InterruptedException error) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Call interrupted", error);
} catch (java.io.IOException error) {
    throw new IllegalStateException("HTTP I/O failed", error);
}
```

`ConnectException` có thể bị bọc trong một `IOException` khác tùy JDK/transport; trong production, inspect cause chain và classify theo exception types/phase. Không parse message string làm nguồn sự thật duy nhất.

### 4.4. Refused có thể do cấu hình host sai dù service vẫn khỏe

Ví dụ:

```text
Provider service listens:
  10.20.4.18:8443

Client accidentally calls:
  10.20.4.18:8080

Result:
  Connection refused
```

Kiểm tra scheme/host/port, container service mapping, listener binding và DNS trước khi thay timeout hoặc retry policy.

## 5. Connection reset: connection bị hủy trong lúc trao đổi dữ liệu

`Connection reset` thường biểu thị TCP RST được nhận hoặc connection state bị reset. Nó có thể xảy ra:

- Ngay sau connect thành công nhưng trước request.
- Khi đang gửi request headers/body.
- Sau khi server nhận đủ request nhưng trước khi gửi response.
- Trong khi client đọc response headers/body.
- Khi một proxy/load balancer đóng connection mà client vẫn đang sử dụng.

**Thời điểm client phát hiện lỗi không nhất thiết là thời điểm nguyên nhân xảy ra.** Một RST có thể được nhận trước nhưng chỉ lộ ra ở lần đọc kế tiếp.

### 5.1. Những nguyên nhân phổ biến

| Nhóm | Tình huống |
| --- | --- |
| Server process | Crash, force close socket, restart/deploy |
| Server limits | Hết worker/resource, request/body vượt giới hạn hoặc policy abort |
| Load balancer | Backend bị remove, idle timeout, connection draining, reset policy |
| Reverse proxy | Upstream reset, proxy timeout, upstream pool exhausted |
| Firewall/NAT | Connection state bị expire hoặc thiết bị chủ động reset |
| Network path | Packet loss/state mismatch, failover, route/interface thay đổi |
| Protocol | Client/server không đồng thuận HTTP framing/protocol behavior |
| Stale pool | Client reuse keep-alive socket đã bị peer/middlebox đóng |
| TLS termination | TLS proxy/LB đóng/reset connection trong quá trình trao đổi |

Không phải mọi connection reset đều là “server crash”. Hãy đối chiếu timestamp, source/destination IP:port, load balancer target health, proxy upstream logs và packet capture khi cần.

### 5.2. Request đã được server xử lý chưa?

Giả sử client gửi POST:

```text
Client                  Billing API
  | ---- POST headers ----> |
  | ---- request body ----> |
  |                         |  Create invoice
  | <----- TCP RST ---------X
  |
  | Client sees: connection reset
```

Server có thể đã commit invoice nhưng response bị reset trước khi client nhận được. Client **không thể suy ra kết quả nghiệp vụ từ reset**.

Đây là trạng thái outcome unknown:

- Không được tự kết luận request thất bại.
- Không phát POST mới với idempotency key khác.
- Tra cứu operation bằng business/idempotency key nếu provider hỗ trợ.
- Retry chỉ khi operation idempotent hoặc provider bảo đảm idempotency.
- Nếu không thể xác định, chuyển vào reconciliation/manual review theo business policy.

### 5.3. Request body lớn hoặc streaming

Reset khi upload có thể xảy ra sau khi client gửi một phần body:

- Provider giới hạn request size.
- Gateway đóng request vượt quota/time limit.
- Client stream body chậm hơn timeout policy.
- Server không còn nhận body do request bị cancel.
- Connection bị reset giữa lúc upload.

Không tự retry một body stream không replayable (file/network stream đã consume). Nếu cần retry, phải có nguồn body có thể mở lại, content length/framing đúng và deadline còn đủ.

### 5.4. HTTP/2 stream reset khác TCP connection reset

HTTP/2 multiplex nhiều streams trên một TCP connection. Một stream có thể bị reset bằng HTTP/2 `RST_STREAM` trong khi connection TCP vẫn sống và các streams khác vẫn hoạt động.

| Sự kiện | Phạm vi ảnh hưởng |
| --- | --- |
| HTTP/2 `RST_STREAM` | Một stream/request |
| HTTP/2 `GOAWAY` | Báo connection không nhận streams mới; streams đã nhận cần xử lý theo last-stream-id |
| TCP RST | Toàn bộ TCP connection; tất cả streams trên connection có thể bị ảnh hưởng |
| TLS connection close | TLS/TCP channel tương ứng |

Đừng gọi mọi HTTP/2 stream failure là TCP reset. Connector có thể chuyển protocol-specific reset thành exception message tương tự `stream reset` hoặc generic `IOException`; dùng transport metrics/logs để xác định layer.

### 5.5. Gateway có thể trả HTTP 502 thay cho reset

Nếu caller kết nối tới gateway, gateway có thể:

- Giữ kết nối client và trả HTTP 502/503/504.
- Reset client-side TCP connection.
- Reset upstream connection nhưng chuyển thành HTTP response.

Caller chỉ thấy status hoặc socket error của **hop client → gateway**. Muốn tìm lỗi gateway → provider phải xem gateway logs/metrics. Trace cần span cho từng hop nếu kiến trúc có nhiều proxy.

## 6. Broken pipe: client ghi vào socket đã đóng

`Broken pipe` thường là lỗi write-side: ứng dụng/transport cố gửi bytes nhưng peer đã đóng connection hoặc connection không còn hợp lệ. Trên POSIX, thao tác ghi vào pipe/socket đã đóng có thể trả `EPIPE`; Java thường bọc thành `SocketException`, nhưng OS/JDK có thể báo message khác như `Connection reset by peer`.

### 6.1. Một kịch bản điển hình với keep-alive

```mermaid
sequenceDiagram
    participant C as HTTP Client Pool
    participant S as Server
    C->>S: Request A
    S-->>C: Response A
    Note over C,S: Connection idle in keep-alive pool
    S-->>C: FIN (idle timeout)
    Note over C: Socket appears reusable until close state is processed
    C->>S: Request B bytes
    Note over C: Broken pipe / reset while writing
```

Đây là race phổ biến: server/load balancer idle timeout ngắn hơn client pool idle policy. Connection đã bị đóng ở peer nhưng client vẫn borrow từ pool trước khi phát hiện.

### 6.2. Những nguyên nhân thường gặp

1. Client reuse stale keep-alive connection sau idle timeout của server/LB.
2. Server đóng connection sau response, client vẫn tiếp tục upload/ghi.
3. Client upload body lớn, server abort do validation/size/quota.
4. Caller cancel request nhưng producer vẫn ghi vào body stream.
5. Proxy/load balancer đã đóng upstream connection.
6. Network reset đã xảy ra, write tiếp theo mới bộc lộ lỗi.
7. Application dùng streaming body publisher không tôn trọng cancellation/backpressure.

### 6.3. Broken pipe không chứng minh server không nhận request

Nếu body đã được gửi một phần hoặc toàn bộ, server có thể đã nhận/commit dữ liệu. TCP ACK xác nhận bytes được TCP stack nhận ở phía bên kia, **không** xác nhận application đã parse hoặc commit business transaction. Nếu client nhận broken pipe ở một lần write sau, một phần operation có thể đã xảy ra.

### 6.4. Phân biệt body producer và socket writer

Trong WebClient/JDK streaming:

- Body producer có thể tiếp tục emit sau khi downstream đã cancel nếu không cleanup đúng.
- Connector có thể báo `AbortedException`, `PrematureCloseException`, `IOException` hoặc lỗi Netty tùy version.
- `doFinally(CANCEL)` chỉ báo reactive subscription đã bị cancel; cần xác minh upstream producer dừng và pooled buffer được release.
- Không giữ một `InputStream`/`DataBuffer` sau khi request lifecycle kết thúc.

## 7. Stale keep-alive connections và connection pool

Connection pooling giúp reuse TCP/TLS connections, giảm handshake và latency. Nhưng pooled socket có thể stale vì server, proxy, NAT hoặc load balancer đóng idle connection mà client không biết ngay.

### 7.1. Idle timeout phải phối hợp giữa các hop

Ví dụ:

```text
Client pool max idle:        90 seconds
Load balancer idle timeout:  60 seconds
Server keep-alive timeout:   75 seconds
NAT state timeout:           55 seconds
```

Trong ví dụ, NAT có thể xóa connection state sau 55 giây, sớm hơn client dự kiến reuse. Khi request tiếp theo sử dụng socket stale, client có thể nhận reset/broken pipe.

Đây là các giá trị minh họa; cấu hình đúng phải dựa trên tài liệu và đo đạc của từng hop.

### 7.2. Những biện pháp giảm stale connection

- Đặt client pool max idle thấp hơn idle timeout nhỏ nhất đã biết trên đường đi, với safety margin.
- Dùng idle connection eviction/validation nếu transport hỗ trợ.
- Dùng max connection lifetime phù hợp với DNS/service discovery/LB draining.
- Tôn trọng keep-alive hints của server khi client library hỗ trợ.
- Bật TCP keepalive nếu phù hợp, nhưng nhớ TCP keepalive không thay thế HTTP pool idle eviction.
- Đảm bảo response body luôn được consume/close để connection trở về pool hợp lệ.
- Recreate clients/pools theo lifecycle khi endpoint/certificate/network config thay đổi.

### 7.3. TCP keepalive khác HTTP keep-alive

| HTTP persistent connection | TCP keepalive |
| --- | --- |
| Cho phép nhiều HTTP exchanges dùng lại một connection | Probe TCP peer khi connection idle theo OS timer |
| Quản lý ở HTTP client/server/proxy | Quản lý ở TCP socket/kernel |
| Pool idle timeout/keep-alive timeout | Probe interval/count/time |
| Không nhất thiết gửi packet khi idle | Có thể gửi probe packets |

TCP keepalive có thể phát hiện một số dead peers, nhưng thường có timer dài và phụ thuộc OS/network. Nó không đảm bảo phát hiện mọi stale state trước lần write tiếp theo và không thay thế pool validation/idle timeout.

### 7.4. Max connection lifetime không phải idle timeout

- **Idle timeout:** connection không được dùng trong một khoảng thời gian.
- **Max lifetime:** tổng tuổi connection kể từ khi tạo, dù vẫn được sử dụng.
- **Connect timeout:** thời gian thiết lập connection mới.
- **Response timeout:** giới hạn chờ response/read theo transport.

Giảm max lifetime quá mạnh làm tăng TCP/TLS handshake churn; đặt quá dài có thể giữ connections cũ sau DNS/LB topology change. Chọn dựa trên provider behavior, TLS cost và metrics.

## 8. Chẩn đoán: đi từ exception tới network hop

Không bắt đầu bằng việc tăng timeout hoặc bật retry. Trước tiên, hãy thu thập một **failure fingerprint** có thể đối chiếu giữa client và server.

### 8.1. Failure fingerprint

| Trường | Cần ghi nhận |
| --- | --- |
| Timestamp | Thời điểm UTC, độ chính xác ms/us tùy telemetry |
| Provider | Alias cố định như `inventory`, `billing` |
| Destination | Host/port đã redact hoặc allowlisted; không log credentials/query secrets |
| Resolved IP | IP thực đã connect tới nếu transport cung cấp |
| Proxy/LB hop | Proxy name/route/cluster/backend pool |
| HTTP method/route | Method + route template, không raw identifier |
| Protocol | HTTP/1.1 hoặc HTTP/2, TLS version nếu có |
| Request phase | Pool acquire, connect, TLS, write, response headers, body read |
| Exception chain | Top-level class và cause class chain |
| Retry | Logical call ID nội bộ, attempt number, max attempts |
| Timing | Pool wait, connect, TLS, first byte, full body, total |
| Outcome | HTTP response, transport failure, timeout, cancelled, unknown |
| Deployment | Client build, JDK, connector version, pod/instance |

Không log raw request/response body, Authorization, cookies, API key, client secret, private key hoặc URL có query nhạy cảm. Dùng correlation ID đã validate để ghép client span với proxy/provider logs.

### 8.2. Checklist theo từng lỗi

**Connection refused**

1. Xác nhận hostname và port cuối cùng mà client dùng.
2. Kiểm tra DNS/resolved IP, listener process và bind address.
3. Kiểm tra container port mapping/Service targetPort/endpoint readiness.
4. Kiểm tra firewall/network policy là REJECT hay DROP.
5. Kiểm tra proxy/service mesh listener và load balancer frontend.
6. Đối chiếu thời điểm pod restart/deploy/readiness transition.

**Connection reset**

1. Xác định lỗi xảy ra khi connect, write hay read.
2. Kiểm tra request body đã gửi bao nhiêu bytes, response headers/body đã nhận chưa.
3. Xem proxy/LB/server reset counters, idle timeout, max connection age và backend draining.
4. Kiểm tra stale pool, HTTP protocol và TLS termination.
5. So sánh chỉ một pod, một backend IP, một AZ hay tất cả instances.
6. Nếu cần, packet capture ở client và server/proxy để tìm hướng RST.

**Broken pipe**

1. Kiểm tra client đang write headers hay body; body producer có streaming không?
2. Đối chiếu idle timeout của pool với server/LB/NAT.
3. Kiểm tra connection vừa được borrow sau một khoảng idle dài không.
4. Kiểm tra server có đóng sớm vì body size, auth, validation, rate limit hoặc timeout không.
5. Xác minh cancellation/body publisher và response cleanup.
6. Xác định POST outcome unknown trước khi retry.

### 8.3. Cause chain trong Java

```text
RestClient:
  ResourceAccessException
    -> IOException
      -> SocketException: Broken pipe

WebClient:
  WebClientRequestException
    -> IOException / Netty transport exception
      -> connection reset / premature close

JDK HttpClient:
  IOException / ConnectException / SocketException
```

Đây là các dạng minh họa, không phải cây exception cố định. Một exception có thể chứa suppressed exceptions; cause có thể khác theo connector và JDK.

### 8.4. Phân loại theo cause type, không phụ thuộc exact message

```java
import java.net.ConnectException;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;

enum NetworkFailure {
    DNS,
    CONNECT_REFUSED_OR_FAILED,
    SOCKET_RESET_OR_WRITE_FAILURE,
    SOCKET_TIMEOUT,
    OTHER_IO
}

static NetworkFailure classify(Throwable error) {
    for (Throwable cause = error;
         cause != null;
         cause = cause.getCause()) {
        if (cause instanceof UnknownHostException) {
            return NetworkFailure.DNS;
        }
        if (cause instanceof ConnectException) {
            return NetworkFailure.CONNECT_REFUSED_OR_FAILED;
        }
        if (cause instanceof SocketTimeoutException) {
            return NetworkFailure.SOCKET_TIMEOUT;
        }
        if (cause instanceof SocketException) {
            return NetworkFailure.SOCKET_RESET_OR_WRITE_FAILURE;
        }
    }
    return NetworkFailure.OTHER_IO;
}
```

Tên `CONNECT_REFUSED_OR_FAILED` và `SOCKET_RESET_OR_WRITE_FAILURE` cố ý rộng: chỉ `instanceof ConnectException` không phân biệt được mọi refused/route/connect failure; `SocketException` không phân biệt reset, broken pipe, closed channel và lỗi socket khác. Cần thêm **phase telemetry, transport-specific exception types và OS/proxy evidence** trước khi đưa ra root-cause category chính xác.

Không parse exception message `"Connection reset"`/`"Broken pipe"` để làm logic retry cốt lõi. Message thay đổi theo locale, OS, JDK, native transport và connector.

### 8.5. Packet capture khi logs không đủ

Khi cần packet-level evidence:

- Capture ở phía client và một hop gần server nếu có quyền.
- Filter theo host/port/time window và connection tuple.
- Tìm SYN retransmission, SYN/RST, FIN, RST, retransmissions và zero-window.
- Đối chiếu sequence/ack numbers để biết RST có thuộc đúng TCP flow.
- Xem TLS handshake alerts nếu TCP kết nối được nhưng TLS thất bại.

Packet capture có thể chứa payload/metadata nhạy cảm; giới hạn quyền truy cập, retention và capture scope. Với TLS, payload HTTP thường được mã hóa; packet trace cho thấy handshake/timing/close behavior nhưng không tự giải mã business request.

## 9. Xử lý trong Spring RestClient

`RestClient` là synchronous API. Lỗi I/O thường được bọc thành `ResourceAccessException`; HTTP status errors là một nhánh khác được xử lý bằng status handlers/`retrieve()`.

### 9.1. Tách transport exception và HTTP status

```java
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.http.HttpStatusCode;

public Stock findStock(String sku) {
    try {
        return inventoryRestClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .onStatus(
                        HttpStatusCode::isError,
                        (request, response) -> {
                            throw new InventoryHttpException(
                                    response.getStatusCode().value());
                        })
                .body(Stock.class);
    } catch (ResourceAccessException error) {
        NetworkFailure failure = classify(error);
        throw new InventoryTransportException(failure, error);
    }
}
```

`classify` là helper minh họa ở mục trước. `InventoryHttpException` và `InventoryTransportException` là exception domain/application tự định nghĩa. HTTP 503 là response hợp lệ từ HTTP hop; refused/reset là lỗi transport ở hop mà client đang dùng. Không gom cả hai vào cùng một `catch` rồi retry như nhau.

### 9.2. Không catch rồi trả dữ liệu giả

Tránh:

```java
try {
    return adapter.findStock(sku);
} catch (Exception ignored) {
    return new Stock(sku, 0); // nguy hiểm: biến lỗi thành "hết hàng"
}
```

Một lỗi kết nối không chứng minh tồn kho bằng 0. Nếu có cache/fallback, kết quả cần đánh dấu stale/degraded rõ ràng và domain policy cho phép. Với payment/inventory reservation, fail closed thường an toàn hơn tự tạo business value.

### 9.3. Read timeout và connection refused không cùng nghĩa

Connect refused thường được phát hiện trước khi HTTP request được gửi. Read timeout/reset/broken pipe có thể xảy ra sau khi server đã nhận request. Exception handler không nên chỉ dựa vào một `IOException` chung để kết luận request có thể replay an toàn.

## 10. Xử lý trong Spring WebClient và Reactor Netty

`WebClient` thường biểu diễn transport errors bằng `WebClientRequestException` hoặc exception của Reactor Netty/Netty. HTTP 4xx/5xx chỉ thành error signal khi dùng `retrieve()` với default status handling hoặc `onStatus` policy; `exchangeToMono()` cho phép kiểm soát response rõ hơn.

### 10.1. Phân biệt HTTP status với transport failure

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

public Mono<Stock> findStock(String sku) {
    return inventoryWebClient.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(Stock.class)
            .onErrorMap(
                    WebClientRequestException.class,
                    error -> new InventoryTransportException(
                            classify(error), error));
}
```

Ví dụ không bắt mọi `RuntimeException`. Nếu mapper nhận `WebClientResponseException` do HTTP 503, nó vẫn giữ được nhánh HTTP error riêng. Tùy connector, một số transport exception có thể được bọc bên trong exception type khác; cần test cause chain thực tế.

### 10.2. Body stream phải được tiêu thụ hoặc release

Khi dùng `exchangeToMono()` hoặc thao tác low-level, ứng dụng chịu trách nhiệm xử lý body đúng cách. Nếu bỏ body response không consume/release, pooled connection hoặc buffers có thể không được reuse/release như mong đợi. Dùng API body extraction an toàn hoặc explicitly drain/release theo Spring/Reactor Netty version.

### 10.3. Cancellation không đồng nghĩa chắc chắn remote operation đã dừng

Reactive cancellation có thể đóng local exchange, nhưng server có thể đã nhận/commit request. Khi caller cancel POST, kết quả nghiệp vụ vẫn có thể unknown. Cancellation là signal về nhu cầu local; cần idempotency/reconciliation cho side effects.

## 11. Xử lý trong JDK HttpClient

JDK `HttpClient` dùng lại connection nội bộ theo client instance; vì vậy nên tạo và reuse client theo lifecycle. Không tạo một client mới cho mỗi request để né stale connection: cách đó làm tăng TCP/TLS handshake, socket churn và resource pressure.

### 11.1. Xử lý connect refused và các lỗi I/O

```java
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpResponse<String> execute(
        HttpClient client, HttpRequest request)
        throws InterruptedException {
    try {
        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    } catch (ConnectException refused) {
        // Connect phase failed. No HTTP response from this attempt.
        throw new InventoryUnavailableException(
                "Inventory TCP connect failed", refused);
    } catch (SocketException socketFailure) {
        // May be reset, broken pipe, closed socket, or another socket error.
        // Do not assume that the provider did not process the request.
        throw new InventoryTransportException(
                classify(socketFailure), socketFailure);
    } catch (IOException ioFailure) {
        throw new InventoryTransportException(
                classify(ioFailure), ioFailure);
    }
}
```

Exception có thể bị wrap sâu hơn trong `IOException`; helper `classify` duyệt cause chain. Các exception application trong ví dụ là type do dự án tự định nghĩa.

### 11.2. Request timeout và connect timeout có vai trò khác nhau

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/items"))
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();
```

- `connectTimeout` giới hạn thời gian thiết lập connection mới.
- `HttpRequest.timeout` là timeout của request theo JDK API semantics; không phải toàn bộ business deadline gồm queue, token acquisition, retries và domain processing.
- Khi connection đã được reuse, connect timeout không nhất thiết được áp dụng vì không có TCP connect mới.
- Timeout không cho biết server đã xử lý POST hay chưa.

### 11.3. sendAsync và cancellation

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        Throwable root = error;
        while (root.getCause() != null) {
            root = root.getCause();
        }
        logTransportFailure(root);
        return;
    }
    process(response);
});
```

Nếu caller hết deadline, có thể cancel future theo policy. Nhưng future cancellation không phải bằng chứng server đã dừng xử lý request; đặc biệt với POST, cần outcome reconciliation. Với `BodyHandlers.ofInputStream()`/streaming, đóng body stream đúng lifecycle để không giữ network resource.

### 11.4. Không thay system properties toàn cục để chữa một provider

Không chỉnh proxy, TLS trust, connection behavior hoặc timeout qua global system properties chỉ để khắc phục một dependency. Tạo `HttpClient` riêng với proxy selector, SSLContext, connect timeout và redirect policy phù hợp provider. Global properties có thể ảnh hưởng các clients khác trong cùng JVM.

## 12. Retry refused/reset/broken pipe: chỉ retry khi có thể chứng minh an toàn

Retry là quyết định **business + transport**, không phải phản xạ mỗi khi thấy `IOException`.

| Lỗi | Request chưa gửi? | Retry candidate? | Điều kiện |
| --- | --- | --- | --- |
| Connection refused ở connect mới | Thông thường chưa có HTTP bytes | Có thể | Deadline còn, endpoint có khả năng phục hồi, attempt bounded |
| DNS failure | Chưa connect | Có thể hạn chế | DNS/config transient; không retry lỗi hostname sai vô hạn |
| Connect timeout | Chưa có HTTP response | Có thể hạn chế | Network transient, deadline và rate budget |
| Reset khi upload | Có thể gửi một phần/toàn body | Chỉ khi an toàn | Replayable body + idempotency |
| Reset khi đọc response | Server có thể đã xử lý | Chỉ khi an toàn | Idempotent operation hoặc provider idempotency key |
| Broken pipe khi write | Một phần body có thể đã đến | Chỉ khi an toàn | Không suy ra request chưa commit |
| HTTP 503/504 | Có HTTP response từ hop | Theo policy | Method semantics, Retry-After, idempotency |
| TLS certificate validation | HTTP chưa gửi | Thường không | Sửa trust/identity/config; retry không chữa certificate sai |

### 12.1. Retry budget và overall deadline

Một logical operation có deadline 4 giây:

```text
Overall deadline: 4,000 ms

Attempt 1:   900 ms
Backoff:     150 ms
Attempt 2: 1,200 ms
Remaining: 1,750 ms
```

Attempt tiếp theo chỉ chạy nếu remaining budget đủ cho một attempt hữu ích. Dùng exponential backoff có jitter, max attempts nhỏ, và không để caller retry chồng lên retries ở HTTP client/service mesh/gateway.

### 12.2. Retry chỉ những lỗi transient đã được phân loại

Không retry mặc định:

- Invalid hostname/base URL, wrong port, auth configuration sai.
- TLS certificate expired/untrusted/hostname mismatch.
- API key sai, OAuth invalid_client/invalid_scope, 403 permission.
- HTTP 400/404/422 do request/business data không hợp lệ.
- Contract decode/validation error.
- Caller cancellation hoặc overall deadline đã hết.

Connection refused có thể là deploy race hoặc listener chưa sẵn sàng; retry ngắn có thể hợp lý cho GET nếu endpoint đang rolling restart, nhưng không thể chữa cấu hình port sai.

### 12.3. Idempotent methods không đồng nghĩa mọi POST đều nguy hiểm hoặc mọi GET luôn an toàn

HTTP semantics là điểm bắt đầu:

- GET/HEAD thường safe/idempotent theo contract, nhưng một số API legacy có side effects sai thiết kế.
- PUT/DELETE thường idempotent về semantics, nhưng implementation/provider contract cần xác minh.
- POST thường không idempotent nếu không có idempotency key.
- PATCH phụ thuộc patch operation và provider semantics.

Retry một request có body còn cần body **replayable**. Một `InputStream` đã đọc, `Flux<DataBuffer>` one-shot hoặc upload stream không thể phát lại chỉ vì method idempotent.

### 12.4. Idempotency key phải ổn định theo logical operation

```java
String idempotencyKey = command.operationId().toString();

HttpRequest request = HttpRequest.newBuilder()
        .uri(paymentUri)
        .header("Idempotency-Key", idempotencyKey)
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
        .build();
```

Mọi retry của cùng một logical operation phải dùng cùng key và cùng payload semantics. Provider cần cam kết lưu kết quả/idempotency window và trả cùng kết quả cho duplicate attempts. Không tự tạo UUID mới trong retry loop.

### 12.5. Unknown outcome và reconciliation

Nếu reset/broken pipe/timeout xảy ra sau khi gửi POST:

1. Đánh dấu outcome là `UNKNOWN`, không tự map thành business failure.
2. Tra cứu provider bằng idempotency key hoặc operation reference nếu API hỗ trợ.
3. Nếu provider xác nhận chưa commit, có thể retry theo contract.
4. Nếu đã commit, trả lại kết quả đã lưu hoặc tiếp tục workflow.
5. Nếu vẫn không xác định, đưa vào reconciliation queue/manual review.

Không phát sinh payment/shipment/invoice lần hai để “thử xem”.

## 13. Ví dụ retry policy có phân loại

Một retry wrapper tối giản cho operation GET idempotent:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public Stock findStockWithRetry(String sku, Deadline deadline) {
    int maxAttempts = 3;
    RuntimeException last = null;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Duration remaining = deadline.remaining();
        try {
            return inventoryAdapter.findStock(sku, remaining);
        } catch (InventoryTransportException error) {
            last = error;
            if (!isRetryableConnectFailure(error)
                    || attempt == maxAttempts) {
                throw error;
            }

            long capMillis = Math.min(500L, 50L << (attempt - 1));
            long delayMillis =
                    ThreadLocalRandom.current().nextLong(capMillis + 1);
            Duration delay = Duration.ofMillis(delayMillis);
            if (deadline.remaining().compareTo(delay) <= 0) {
                throw new DeadlineExceededException(error);
            }
            sleepInterruptibly(delay);
        }
    }
    throw last;
}
```

Đây là pseudocode cần hoàn thiện trong ứng dụng: `Deadline`, exception types, remaining-budget propagation và `sleepInterruptibly` là abstractions của bài. Một retry implementation production nên dùng scheduler/non-blocking backoff với WebClient, không block event-loop; phân biệt connect-refused với reset sau write; kiểm body replayability; ghi attempt metrics và tránh overflow ở backoff.

### 13.1. Không retry mọi SocketException

```java
boolean isRetryableConnectFailure(
        InventoryTransportException error) {
    return error.failure()
            == NetworkFailure.CONNECT_REFUSED_OR_FAILED;
}
```

Ví dụ này chỉ cho phép retry connect failures đã phân loại. Một reset/broken pipe sau khi gửi POST không tự được đưa vào retry candidate. Với GET, có thể mở rộng policy cho reset/read failure nếu body replayable, deadline còn và upstream transient; phải kiểm chứng provider semantics.

## 14. Chẩn đoán trên máy và trong môi trường container

Chạy phép kiểm tra từ **cùng network namespace/container/pod** với ứng dụng nếu có thể. Kiểm tra từ laptop không chứng minh pod có route, DNS, firewall hoặc proxy giống nhau.

### 14.1. Kiểm tra port listener trên Windows

```powershell
# Test TCP reachability to the destination
Test-NetConnection inventory.example.com -Port 8443

# Inspect local listening TCP sockets
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

# Inspect process that owns a port
Get-NetTCPConnection -LocalPort 8443 |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
```

`TcpTestSucceeded = False` không tự phân biệt refused với timeout hoặc routing/firewall failure; xem thêm `PingSucceeded`, DNS resolution và packet evidence. Ping ICMP bị chặn không chứng minh TCP port unreachable.

### 14.2. Kiểm tra port listener trên Linux

```bash
# Listening sockets and owning processes (permissions may be required)
ss -lntp

# Connections to a destination port
ss -tan '( dport = :8443 or sport = :8443 )'

# Process listening on a port
lsof -nP -iTCP:8443 -sTCP:LISTEN
```

Không có listener ở network namespace được kiểm tra là bằng chứng hữu ích cho connection refused. Container có thể listen trong namespace riêng; host namespace và container namespace không nhất thiết có cùng view.

### 14.3. Dùng curl để tách TCP connect và HTTP response

```bash
curl -v \
  --connect-timeout 2 \
  --max-time 5 \
  https://inventory.example.com/health
```

`curl -v` hiển thị DNS/connect/TLS/HTTP progress. Không truyền API key/password trong command line vì shell history/process list có thể lộ secret. Dùng endpoint health không chứa dữ liệu nhạy cảm; giới hạn output và không bật verbose logging trên payload production.

### 14.4. Kiểm TLS sau khi TCP connect được

```bash
openssl s_client \
  -connect inventory.example.com:443 \
  -servername inventory.example.com \
  -brief
```

Nếu TCP connect thành công nhưng certificate chain/hostname/protocol không hợp lệ, điều tra TLS trust/identity. `openssl s_client` không tái hiện đầy đủ Java truststore, cipher policy, proxy path hoặc mTLS client identity trừ khi cấu hình tương ứng.

### 14.5. Kiểm Kubernetes service/endpoints

```bash
kubectl get svc -n integration
kubectl get endpoints -n integration inventory
kubectl get pods -n integration -o wide
kubectl describe pod inventory-xxxxxxxxxx -n integration
```

Đối chiếu Service port/targetPort, endpoint addresses, readiness, pod restarts và events. Tên namespace/service/pod trong ví dụ chỉ là placeholder; không chạy lệnh thay đổi cluster khi đang điều tra read-only.

### 14.6. Packet capture có scope

```bash
sudo tcpdump -nn -i any \
  'host 10.20.4.18 and tcp port 8443' \
  -w /tmp/inventory-connection.pcap
```

Capture packet có thể cần quyền administrator/root và file có thể chứa metadata/payload. Chọn host/port/time window hẹp, bảo vệ file, giới hạn retention và tuân thủ chính sách vận hành. Không capture rộng toàn mạng nếu chưa có lý do.

### 14.7. Đối chiếu hai đầu connection

Một trace phía client thấy RST chưa xác định ai phát RST. So sánh:

- Client pod → proxy/LB frontend.
- Proxy/LB → backend pod.
- Backend listener/process.
- Firewall/NAT state và idle timeout.

Nếu chỉ capture ở client, source IP của RST có thể là middlebox hoặc NAT address, không nhất thiết là application server.

## 15. Fault injection: tái hiện refused, reset và broken pipe

Test mạng cần kiểm soát được thời điểm server đóng connection. Đừng chỉ dùng `assertThrows(IOException.class)`; cần kiểm tra phase, request bytes, retries, outcome và resource cleanup.

### 15.1. Connection refused bằng local port không có listener

Trong test, chọn một port tạm thời chưa có listener, rồi gọi `HttpClient` tới đó. Tránh hardcode một port cố định vì máy khác có thể đang dùng port ấy:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.net.ServerSocket;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class ConnectionRefusedTest {
    @Test
    void unusedLocalPortCannotAcceptConnection()
            throws Exception {
        int port;
        try (ServerSocket reservation = new ServerSocket(0)) {
            port = reservation.getLocalPort();
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "http://127.0.0.1:" + port + "/health"))
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

        IOException error = assertThrows(
                IOException.class,
                () -> client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString()));

        assertTrue(hasCause(error, ConnectException.class));
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> type) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Đây là test local; giữa lúc đóng reservation và lúc client connect có một race nhỏ nếu process khác chiếm port. Trong CI cô lập, xác nhận port không có listener. Exception có thể được bọc, do đó test cause chain thay vì exact top-level exception.

### 15.2. Server chủ động reset bằng SO_LINGER(0)

Một server test có thể accept connection, đọc request rồi đóng socket abortively:

```java
import java.net.ServerSocket;
import java.net.Socket;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

ExecutorService serverThread = Executors.newSingleThreadExecutor();
ServerSocket listener = new ServerSocket(0);
int port = listener.getLocalPort();

Future<?> resetTask = serverThread.submit(() -> {
    try (Socket accepted = listener.accept()) {
        accepted.setSoTimeout(1_000);
        int firstByte = accepted.getInputStream().read();
        if (firstByte < 0) {
            throw new IllegalStateException("Client sent no request bytes");
        }
        accepted.setSoLinger(true, 0);
        // Closing with zero linger requests an abortive TCP close.
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
});

try {
    // Call the HTTP client under test using the local listener port.
    // Assert the expected transport failure, then verify the server task.
    resetTask.get(2, TimeUnit.SECONDS);
} finally {
    listener.close();
    serverThread.shutdownNow();
}
```

`SO_LINGER(true, 0)` thường yêu cầu OS gửi RST khi close socket; exact client exception và thời điểm phụ thuộc bytes, buffering, scheduling và OS. Dùng test này để tạo một reset có kiểm soát, không khẳng định mọi runtime phải ném đúng chuỗi `Connection reset`.

### 15.3. Tạo broken-pipe/write-after-close test

Broken pipe thường khó ép thành đúng một exception portable vì client/OS có thể buffer write, gửi RST hoặc phát hiện lỗi ở read tiếp theo. Một bài test đáng tin cậy:

1. Server accept connection và đọc request headers.
2. Server đóng/reset socket trước khi client gửi hết body lớn.
3. Client dùng streaming request body đủ lớn để nhiều lần write xảy ra.
4. Ghi nhận exception chain, số bytes producer đã emit và số bytes server đọc.
5. Assert request bị fail ở transport layer và resource được cleanup.

Không assert cứng message `"Broken pipe"` trên mọi OS. Chấp nhận các transport outcomes tương đương (reset/write failure) nhưng giữ phase và evidence.

### 15.4. MockWebServer/WireMock và proxy fault tools

Các test server/proxy có thể mô phỏng:

- Disconnect ngay khi accept.
- Disconnect sau khi nhận request.
- Close giữa response body.
- Delay response headers/body.
- Giữ connection idle rồi đóng.
- Trả 502/503/504 hoặc redirect.
- Proxy upstream reset và proxy timeout.

Chọn version/dependency phù hợp; kiểm tra API fault policy cụ thể của tool. Một HTTP mock server không tự mô phỏng đầy đủ DNS failure, kernel TCP behavior, NAT expiry hoặc TLS mTLS failure.

### 15.5. Test stale pooled connection

Thiết kế integration test:

1. Client gọi request A và nhận response trên keep-alive connection.
2. Giữ connection idle lâu hơn server/mock idle timeout.
3. Server đóng connection.
4. Client gọi request B.
5. Quan sát client mở connection mới hay thử stale connection; ghi nhận reset/broken pipe nếu race xảy ra.
6. Thử lại với pool max idle thấp hơn server idle timeout và so sánh.

Không kỳ vọng stale connection luôn tạo lỗi: pool/transport có thể phát hiện close trước khi reuse hoặc mở connection mới. Mục tiêu là xác minh policy dưới race, không ép một kết quả không portable.

### 15.6. Test HTTP/2 stream reset riêng với TCP reset

Nếu production dùng HTTP/2, cần test server có thể reset một stream và kiểm tra:

- Request trên stream bị lỗi theo expected policy.
- Các stream khác trên cùng connection vẫn tiếp tục nếu connection không bị reset.
- GOAWAY/draining không tạo retry duplicate cho streams đã được xử lý.
- Metrics phân biệt stream reset và TCP connection reset nếu transport expose.

Không dùng một HTTP/1.1 mock server để kết luận hành vi HTTP/2.

## 16. Observability: đếm lỗi đúng provider và đúng phase

Đừng chỉ có một counter tên `http_client_errors_total` cho tất cả providers. Cần phân biệt refused/reset/broken pipe, HTTP statuses và timeout phase bằng các labels có cardinality giới hạn.

### 16.1. Metric gợi ý

| Metric concept | Type | Tags hữu ích | Mục đích |
| --- | --- | --- | --- |
| Outbound attempts | Counter | provider, operation, outcome | Lưu lượng thật |
| Transport failures | Counter | provider, phase, error_category | Refused/reset/write failure |
| HTTP responses | Counter | provider, route, status_class | Status do HTTP hop trả |
| Connect duration | Timer | provider | Chẩn đoán TCP connect |
| Pool acquire duration | Timer | provider | Chờ pooled connection |
| Response/body duration | Timer | provider, route | Tốc độ response/body |
| Active attempts | Gauge | provider, operation | In-flight trực tiếp |
| Pool pending | Gauge | provider | Queue saturation |
| Connection reset count | Counter | provider, phase | Xu hướng reset |
| Broken pipe/write failure count | Counter | provider, phase | Lỗi khi gửi bytes |
| Retry attempts | Counter | provider, reason, attempt | Retry amplification |
| Unknown outcome | Counter | provider, operation | Side effect chưa xác định |

Tên metric cụ thể tùy Micrometer/Prometheus naming convention và instrumentation. Các labels chỉ dùng tập hữu hạn: provider alias, operation, route template, phase, category, protocol, status class. Không dùng full URL, raw exception message, order ID, customer ID, IP động hoặc credentials làm metric label.

### 16.2. Log failure event có cấu trúc

```java
log.warn(
        "outbound_transport_failure provider={} operation={} "
        + "route={} phase={} category={} protocol={} attempt={} "
        + "duration_ms={} outcome={}",
        "inventory",
        "get-stock",
        "/v1/stocks/{sku}",
        "WRITE",
        "SOCKET_RESET_OR_WRITE_FAILURE",
        "HTTP/1.1",
        1,
        elapsedMillis,
        "UNKNOWN");
```

Không log:

- `Authorization`, API key, cookies, Basic credentials hoặc private key.
- Raw body, payload stream hoặc query string nhạy cảm.
- Full exception message nếu có thể chứa URI/header.
- URL do caller cung cấp, internal IP/host nếu policy không cho phép.

Có thể lưu cause class, stack trace đã kiểm soát và correlation ID trong protected logs/traces. Không đưa message động vào metric labels.

### 16.3. Span attributes và network telemetry

Nếu dùng tracing, attributes hữu ích có thể gồm:

- `server.address`/`server.port` đã được policy cho phép.
- `http.request.method`, route template, response status nếu có.
- `network.protocol.version`, error type và retry attempt.
- Provider alias, request phase và outcome classification.

Không thêm secret/header/body vào span attributes. Trace có thể được export sang nhiều hệ thống, vì vậy redaction phải được cấu hình ở instrumentation và exporter.

### 16.4. Phân biệt exception rate và request failure rate

Một HTTP 503 là response, không phải transport exception. Một reset có thể không tạo HTTP response. Dashboard nên có:

```text
Logical operations:
  succeeded / failed / unknown

HTTP attempts:
  response 2xx / 4xx / 5xx
  transport refused / reset / write failure
  timeout / cancelled

Network resources:
  active / idle / pending connections
  active HTTP/2 streams
```

Nếu chỉ đếm 5xx, refused/reset sẽ biến mất khỏi HTTP status dashboard. Nếu chỉ đếm IOException, 503/504 sẽ biến mất khỏi transport dashboard.

## 17. Runbook: xử lý sự cố connection refused

**Triệu chứng:** Một số replicas không gọi được Inventory; logs có `Connection refused`, trong khi các replica khác vẫn thành công.

Thực hiện:

1. Xác định provider alias, pod/replica, thời điểm và destination host/port.
2. Kiểm tra DNS answer/resolved IP từ chính pod lỗi.
3. Kiểm tra service listener, bind address và port mapping.
4. Xem Kubernetes endpoints/readiness hoặc backend target health của load balancer.
5. Kiểm tra rollout/restart và thời điểm endpoint bị remove.
6. Kiểm tra proxy/service mesh listener, route, egress policy và firewall reject/drop.
7. So sánh pod lỗi với pod thành công: node, AZ, network namespace, sidecar, config version.
8. Xác nhận TCP reachability bằng công cụ từ cùng runtime environment.
9. Không đổi timeout để chữa một port không có listener.
10. Retry chỉ giới hạn cho operations an toàn trong rolling restart; sửa listener/route/config là root fix.

### 17.1. Câu hỏi cần trả lời

- Có phải tất cả destination IP đều refused hay chỉ một backend?
- Lỗi xảy ra ngay sau deploy/scale/rolling restart không?
- Service có healthy endpoint nhưng port target sai không?
- Client có gọi proxy nhưng proxy listener không sẵn sàng không?
- DNS cache/service discovery có trỏ tới endpoint cũ không?
- Có network policy REJECT hoặc firewall rule mới không?

## 18. Runbook: xử lý connection reset/broken pipe

**Triệu chứng:** Inventory calls thỉnh thoảng reset/broken pipe sau khi chạy ổn định một thời gian.

1. Phân loại write-side hay read-side, trước/sau response headers/body.
2. Kiểm tra connection age/idle age, pool leased/idle và reuse rate.
3. Đối chiếu client pool idle timeout, server keep-alive timeout, LB/NAT idle timeout.
4. Kiểm tra body size/streaming/cancellation và server limits.
5. Kiểm tra deploy/draining, target health và connection resets ở proxy/LB.
6. Xác định protocol HTTP/1.1 hay HTTP/2; phân biệt TCP reset với stream reset.
7. Đối chiếu request IDs/idempotency keys với provider logs để xác định operation có commit chưa.
8. Kiểm tra response body có được consume/close; Netty buffers có release không.
9. Nếu stale pool là nguyên nhân, điều chỉnh idle eviction/lifetime theo hop timeout, test lại.
10. Nếu network path reset, phối hợp owner của proxy/firewall/NAT/LB và thu packet evidence.
11. Nếu business outcome unknown, reconciliation trước khi retry.
12. Theo dõi reset/broken-pipe rate, retry amplification, active/pending pool và duplicate business operations sau fix.

### 18.1. Khi nào nên giảm idle timeout?

Nếu lỗi tập trung ở connection được reuse sau thời gian idle dài, và evidence cho thấy server/LB đóng trước client pool, giảm client max idle/evict idle connection có thể giảm race. Đừng đặt con số ngẫu nhiên; lấy timeout nhỏ nhất trong đường đi, thêm safety margin và kiểm TLS handshake overhead.

### 18.2. Khi nào nên tăng pool?

Tăng pool có thể hữu ích nếu pending acquire cao, provider latency ổn, upstream quota còn và connection capacity thực sự là bottleneck. Nhưng nếu reset/broken pipe do stale connections, tăng pool có thể làm tăng số stale sockets hoặc connection churn. Kiểm root cause trước khi sizing.

### 18.3. Khi nào cần rollback?

Rollback deployment/config nếu:

- Lỗi bắt đầu ngay sau thay connector/JDK/HTTP protocol/pool policy.
- Một bản release thay đổi redirect/TLS/proxy settings và chỉ phiên bản đó lỗi.
- Provider endpoint/certificate config mới không tương thích.
- Request body publisher/cancellation mới gây partial writes.

Rollback không thay thế reconciliation các POST có unknown outcome.

## 19. Security và dữ liệu khi điều tra network failures

Lỗi socket thường khiến đội vận hành muốn bật wire logging để thấy toàn bộ request/response. Đây có thể là rủi ro lớn hơn sự cố ban đầu nếu logs chứa credentials hoặc business data.

### 19.1. Những gì không được log

- Authorization/Bearer token, Basic header, API key, cookies, client secret.
- Private key, keystore password, token response hoặc secret manager value.
- Raw request/response body, đặc biệt payment/order/customer data.
- Full URL có query parameters nhạy cảm.
- Exception message chưa sanitize nếu chứa header/body/URI.
- Packet capture rộng có payload chưa được bảo vệ.

### 19.2. Những gì nên log thay thế

- Provider alias, operation và route template.
- Request phase: connect/write/read/response-body/pool.
- Exception class/cause class và error category đã chuẩn hóa.
- Protocol, response status nếu có, attempt number.
- Duration, pool metrics, destination alias và correlation ID.
- Client/JDK/connector version, deployment/pod metadata.

Nếu cần inspect payload để điều tra, dùng dữ liệu giả hoặc fixture redacted được phê duyệt, giới hạn người truy cập và retention. Không bật wire logging toàn bộ production requests chỉ để tìm một broken pipe.

### 19.3. Không tiết lộ topology nội bộ trong response cho caller

Không trả raw `Connection refused to 10.x.x.x:8443` hoặc proxy host/IP tới external caller. Map sang error code ổn định như `DEPENDENCY_UNAVAILABLE`, kèm correlation ID. Internal logs có thể giữ destination details theo access policy.

## 20. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Hướng xử lý |
| --- | --- | --- |
| Retry mọi IOException | Có thể replay POST đã commit | Classify phase + idempotency |
| Tạo HttpClient mới mỗi lỗi | Tăng handshake/socket churn | Reuse client, quản lý lifecycle |
| Tăng timeout khi connection refused | Không có listener; chờ lâu hơn không sửa port | Kiểm host/port/listener |
| Tăng pool khi broken pipe stale socket | Có thể tăng số socket stale | Kiểm idle timeout và eviction |
| Log toàn request/headers | Lộ token/API key/PII | Structured redacted telemetry |
| Catch Exception rồi trả default | Biến network failure thành dữ liệu nghiệp vụ sai | Explicit degraded/failure result |
| Retry POST với key mới | Duplicate invoice/payment/shipment | Stable idempotency key |
| Coi TCP ACK là transaction commit | TCP không xác nhận business commit | Provider status lookup/reconciliation |
| Coi mọi HTTP/2 RST_STREAM là TCP RST | Phân loại sai phạm vi ảnh hưởng | Dùng protocol-aware telemetry |
| Chỉ nhìn client logs | RST có thể do proxy/LB/NAT | Correlate từng hop |
| Dựa vào exception message duy nhất | Message phụ thuộc OS/JDK/connector | Cause chain + phase + packet evidence |
| Bật trust-all để sửa TLS | Mở đường MITM, không sửa TCP reset | Sửa trust/hostname/client identity |
| Tắt keep-alive toàn cục | Handshake overhead và socket churn tăng | Chỉnh pool idle/lifetime có đo đạc |
| Tăng TCP keepalive và cho rằng hết stale | OS timers không thay pool eviction | Phối hợp HTTP idle policy và network |
| Không consume/close response body | Connection/buffers không được release | Body lifecycle rõ ràng |
| Chặn event loop trong retry backoff | Làm nhiều request khác bị kẹt | Non-blocking scheduler/backoff |
| Retry vô hạn khi refused | Gây storm trong outage/config error | Bounded attempts, jitter, breaker |
| Coi mọi reset là server crash | Bỏ sót LB/firewall/proxy/NAT | So logs và packet ở nhiều hop |

## 21. Checklist production khi gặp refused/reset/broken pipe

1. **Provider:** Xác định đúng upstream alias, operation và environment.
2. **Destination:** Xác nhận scheme/host/port, DNS answer và resolved IP.
3. **Phase:** Lỗi ở pool acquire, TCP connect, TLS, request write, response read hay body stream?
4. **Exception:** Thu top-level/cause/suppressed exception types; không chỉ message.
5. **Listener:** Service có bind đúng interface/port và đang healthy?
6. **Network path:** Proxy, LB, firewall, NAT, service mesh có reject/reset/idle expiry?
7. **Protocol:** HTTP/1.1 hay HTTP/2; TCP reset hay stream reset?
8. **Connection pool:** Connection age/idle age, active/idle/pending, eviction, body cleanup?
9. **Timeouts:** Connect/read/response/overall deadline có đúng?
10. **Payload:** Request có streaming/large body/replayable không?
11. **Outcome:** Provider có thể đã nhận/commit POST chưa? Có idempotency key?
12. **Retry:** Error category có transient không, attempts bounded và deadline còn?
13. **Cancellation:** Caller cancel có propagate và release socket/body buffers?
14. **Logs:** Không lộ secret, headers, raw body hoặc full sensitive URL?
15. **Correlation:** Client, proxy/LB và provider logs có cùng request/correlation ID?
16. **Evidence:** Có packet capture hẹp hoặc test tái hiện được khi cần?
17. **Mitigation:** Bounded queue, rate limit, circuit breaker, fail fast và fallback đúng domain?
18. **Verification:** Sau fix, reset/refused rate, retries, latency, pool và duplicate business events có cải thiện?

## 22. Bài tập tình huống tổng hợp

**Bối cảnh:** Order Service gọi Billing qua một reverse proxy. Ứng dụng dùng Spring RestClient với connection pool và gửi POST tạo invoice.

Trong production:

- Sau deploy Billing, một số requests báo `Connection refused`.
- Sau khi hệ thống ổn định, các lỗi `Connection reset` xuất hiện rải rác.
- Sau các đợt idle traffic, log có `Broken pipe` khi upload body.
- Một số requests timeout nhưng Billing support xác nhận invoice đã được tạo.
- Team đề xuất retry tất cả `ResourceAccessException` tối đa 3 lần và tăng max connections gấp 4.

**Câu hỏi:**

1. Connection refused xảy ra trước hay sau HTTP request? Những cấu hình nào cần kiểm đầu tiên?
2. Vì sao connection reset không chứng minh invoice chưa được tạo?
3. TCP FIN và TCP RST khác nhau thế nào?
4. Vì sao broken pipe hay xuất hiện sau idle period khi dùng keep-alive pool?
5. Cần so sánh những timeout giữa client, proxy, LB và server?
6. HTTP/2 `RST_STREAM` có giống TCP RST không?
7. Vì sao retry tất cả `ResourceAccessException` có thể tạo duplicate invoices?
8. Một POST có thể retry an toàn trong điều kiện nào?
9. Làm sao tái hiện reset có kiểm soát trong integration test?
10. Nên đo metrics nào để biết pool saturation hay stale connections?
11. Làm sao xác định RST phát ra từ proxy hay backend?
12. Đề xuất runbook và rollout an toàn cho bản sửa.

### 22.1. Gợi ý lời giải

- **Refused:** kiểm host/port/listener, DNS, proxy listener, load balancer backend readiness và deploy/port mapping. TCP connect không thành công nên thường chưa có HTTP request tới origin.
- **Reset:** server có thể đã nhận body và commit invoice trước khi response bị reset. Client outcome là unknown, không được map thành chắc chắn failed.
- **FIN:** graceful close một hướng; **RST:** abort/reset connection. FIN từ idle timeout có thể làm pooled socket stale nếu client reuse trước khi phát hiện.
- **Broken pipe:** thường lộ ở write sau khi peer/LB/NAT đã đóng idle connection. So client pool max idle với hop idle timeout, kiểm tra eviction và connection age.
- **HTTP/2:** `RST_STREAM` hủy một stream; TCP RST có thể hủy toàn bộ streams trên connection.
- **Retry POST:** chỉ khi provider có idempotency contract, key ổn định, body replayable, deadline còn và duplicate attempts trả cùng operation result.
- **Fault test:** mock server accept request rồi abortively close với `SO_LINGER(0)`, kiểm tra phase/cause/body bytes/cleanup; không assert exact message trên mọi OS.
- **Metrics:** pool pending/active/idle, connection age/reuse, connect latency, write/read failure counts, attempt/logical ratio, timeout phase và provider status.
- **Root cause:** correlate client/proxy/backend logs; packet capture ở hai phía để tìm source RST. Client-side source address có thể là NAT/LB.
- **Rollout:** canary policy idle eviction/timeout/connector changes; giữ idempotency/reconciliation; theo dõi duplicate invoice và retry amplification.

## 23. Tổng kết

**Connection refused, connection reset và broken pipe là ba dấu hiệu khác nhau của vòng đời socket TCP; không lỗi nào tự mô tả kết quả nghiệp vụ của request.**

- **Connection refused** thường xảy ra trong TCP connect khi không có listener phù hợp hoặc network policy chủ động reject. Kiểm host/port, bind address, DNS, proxy/LB listener và service readiness.
- **Connection reset** cho biết connection bị abort trong quá trình trao đổi. Server, proxy, firewall, NAT hoặc load balancer đều có thể là nguồn reset; request có thể đã được xử lý trước khi client phát hiện lỗi.
- **Broken pipe** thường xuất hiện khi client write vào socket đã đóng, hay gặp trong stale keep-alive reuse, upload/streaming hoặc cancellation. So idle timeouts, pool eviction và body lifecycle.
- **TCP FIN/RST khác HTTP/2 RST_STREAM.** Phân loại đúng protocol layer trước khi quyết định ảnh hưởng một request hay cả connection.
- **Retry phải an toàn:** bounded attempts, jitter, overall deadline, replayable body và idempotency key ổn định. POST outcome unknown cần lookup/reconciliation, không phát giao dịch mới.
- **Chẩn đoán theo nhiều hop:** client exception chain, request phase, pool metrics, proxy/LB/provider logs và packet evidence khi cần.
- **Quan sát có bảo vệ dữ liệu:** log provider/phase/category/timing; không log credentials, raw body hoặc URL nhạy cảm.
- **Kiểm thử có chủ đích:** refused bằng port không listener, reset bằng fault server, stale keep-alive, partial body, cancellation và HTTP/2 stream reset.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, HTTP client đáng tin cậy cần biết **kết nối thất bại ở đâu, request có thể đã tới đâu và retry có thể gây side effect nào**. Chẩn đoán đúng tầng TCP/HTTP và bảo toàn tính idempotent giúp khôi phục dịch vụ mà không tạo thêm lỗi dữ liệu hoặc giao dịch trùng.
