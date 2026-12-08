# Tách timeout lấy kết nối từ pool với timeout kết nối hoặc đọc mạng

## 1. Tình huống mở đầu: cùng chữ timeout, ba điểm lỗi khác nhau

Một dịch vụ Java `checkout-api` xử lý yêu cầu thanh toán. Khi lưu lượng tăng, có ba loại lỗi xuất hiện gần như cùng giờ:

~~~text
11:42:01 HikariPool-1 - Connection is not available,
           request timed out after 30000ms
11:42:02 java.net.SocketTimeoutException: Connect timed out
11:42:03 java.net.SocketTimeoutException: Read timed out
~~~

Một kỹ sư cho rằng cả ba đều do “mạng chậm” và đề xuất tăng mọi timeout từ 30 lên 120 giây. Nhưng ba thông điệp mô tả **ba ranh giới khác nhau**:

- **Timeout lấy connection từ pool (acquisition/lease/pending acquire):** caller **chờ có một connection được cấp cho mình**; có thể chưa có TCP SYN nào được gửi riêng cho lời gọi ấy.
- **TCP connect timeout:** thao tác tạo **TCP connection vật lý mới** chưa hoàn thành trong ngân sách kết nối; có thể đã gửi SYN và không nhận SYN-ACK.
- **Socket/read/response timeout:** connection đã được thiết lập hoặc tái sử dụng và chương trình đang **chờ dữ liệu/response**, với phạm vi timeout tùy client/driver. Đích có thể chậm, packet bị mất, proxy queue, hoặc connection idle đã stale.

Chúng cũng **liên hệ nhân quả**: DB query chậm khiến các JDBC connections bị giữ, rồi request mới hết thời gian **chờ pool**. Ngược lại pool tạo kết nối vật lý mới mà DNS/TCP/TLS fail cũng có thể báo lỗi cuối cùng ở chỗ acquisition. Chỉ tăng pool size hoặc timeout có thể khiến hệ thống kiệt tài nguyên nhanh hơn.

Bài thuộc chương **Ứng dụng Java** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là chẩn đoán theo triệu chứng/phạm vi từ DNS, IP/routing, TCP, TLS tới HTTP và trạng thái ứng dụng, kết hợp logs, metrics, thread dumps, packet captures để khoanh vùng **thay vì sửa cấu hình theo phỏng đoán**.

### Mục tiêu học tập

1. Vẽ timeline **pool wait → DNS → TCP connect → TLS → request → response → release** và biết điểm hết hạn từng timeout.
2. Phân biệt **logical lease**, **physical socket**, JDBC Connection, HTTP/2 stream và pool `active/idle/pending/max`.
3. Nhận diện lỗi từ HikariCP, Apache HttpClient, OkHttp, Reactor Netty, JDK HttpClient và JDBC drivers mà **không gán cứng class names cho mọi version**.
4. Thu bằng chứng qua **pool metrics, request spans, Java thread dump/JFR, OS socket states, packet capture, DB/proxy logs**.
5. Ước lượng pool capacity và phân biệt tăng concurrency với connection leak, slow backend, new-connection failures.
6. Chọn remediation hẹp có phê duyệt, rollback và phép đo trước–sau trên cùng workload/source/destination/protocol.

> **Lưu ý:** tên class, lỗi, property và metric thay theo JDK/library/driver/version. Host `db.internal.example.test` và `payments.example.test` chỉ minh họa. Không bật debug toàn JVM, tắt TLS verification, xuất JDBC URL chứa password, tăng pool toàn cụm hoặc restart DB trước khi thu chứng cứ. `SPECIAL_NOTE` của nhiệm vụ này rỗng, không có ràng buộc bổ sung.

## 2. Timeline một lần gọi: đồng hồ đang đo pha nào?

### 2.1. Những mốc khác nhau

~~~mermaid
flowchart LR
    A["T0: cần connection"] --> B["T1: pool lease / acquire"]
    B --> C["T2: DNS nếu mở socket mới"]
    C --> D["T3: TCP connect nếu cần"]
    D --> E["T4: TLS handshake nếu cần"]
    E --> F["T5: request write"]
    F --> G["T6: response headers / body reads"]
    G --> H["T7: release / close"]
~~~

Sơ đồ là **logical timeline**, không phải request nào cũng đi đủ mọi bước. Với **connection reuse**, DNS/TCP/TLS đã diễn ra từ trước. Với HTTP/2 có thể nhiều streams trên một socket; với JDBC `Connection.close()` từ pool thường **trả handle**, không đóng TCP socket thật.

Để suy luận:

\[
T_{\mathrm{total}}\approx T_{\mathrm{pool}}+T_{\mathrm{DNS}}+
T_{\mathrm{connect}}+T_{\mathrm{TLS}}+T_{\mathrm{write}}+
T_{\mathrm{server}}+T_{\mathrm{read}}
\]

Đây là phân rã **khái niệm** chứ không phải phép cộng tùy tiện mọi metric: scope/timestamps của thư viện có thể chồng nhau, TCP streaming có pha write/read đồng thời, reuse bỏ qua các pha mở mới.

### 2.2. Pool wait có thể chưa phát SYN nào

~~~text
Thread-101: requests pool lease
Pool state: max=10, active=10, idle=0, pending=26
Thread-101: waits 1,000 ms
Thread-101: acquisition timeout
~~~

Với pool đã full, caller có thể chưa hề mở socket; **không thấy SYN** từ caller ở `tcpdump` là phù hợp, không chứng minh network outage. Nhưng nếu pool còn dư và đang cố tạo physical connection mới, acquisition timeout **có thể bắt nguồn từ DNS/TCP/TLS**; cần xem creation errors và số connections thực.

### 2.3. TCP connect timeout xảy ra trước dữ liệu HTTP/SQL

~~~text
Pool allowed new physical connection
Resolver: db.internal.example.test -> 10.30.2.40
Socket: 10.10.1.21:52234 -> 10.30.2.40:5432
SYN sent and retransmitted; no SYN-ACK
Connect deadline reached
~~~

Lỗi này thường khác **Connection refused** (RST từ peer/middlebox), khác `UnknownHostException` (chưa resolve IP), và khác TLS alert khi TCP đã established.

### 2.4. Read timeout trên connection reused

~~~text
Pool lease: 5 ms
Connection reused: no new DNS/TCP/TLS
Request written; response not read within configured inactivity window
SocketTimeoutException: Read timed out
~~~

Read timeout **không chứng minh network packet bị mất**. Server có thể chưa gửi vì DB lock, CPU/GC, proxy giữ response, backend queue hoặc HTTP2 flow control. Cần ghép client socket read, proxy response timelines và server app logs.

### 2.5. Bảng phạm vi timeout

| Timeout | Vị trí thường bắt đầu | Hết hạn nghĩa gì | Bẫy quan trọng |
| --- | --- | --- | --- |
| Pool acquisition/lease | Khi caller xin connection | Chưa nhận lease đúng hạn | Có thể bao thời gian create/validate physical connection |
| DNS resolution | Khi resolver tìm địa chỉ | Chưa có usable address | Nhiều clients không có DNS timer riêng |
| TCP connect | Thử `connect()` socket mới | Handshake TCP chưa hoàn tất | DNS có thể chỉ thuộc overall deadline |
| TLS handshake | TLS negotiation sau TCP | Không hoàn tất handshake | Có thể bị bọc thành read timeout |
| Response/TTFB | Sau write request hoặc thời điểm client quy định | Response chưa đến theo scope | Có library chỉ tính tới headers |
| Socket read/inactivity | Trước read hoặc giữa các lượt nhận bytes | Quá lâu không có dữ liệu | Không nhất thiết giới hạn tổng body download |
| Overall/call deadline | Bắt đầu operation | Toàn lời gọi quá budget | Có thể bao acquisition + retry + network |
| JDBC statement timeout | Thực thi SQL | Statement/query quá thời gian | Cancellation phụ thuộc driver/DB |
| Idle eviction/lifetime | Connection nghỉ/lifecycle | Pool hoặc peer đóng idle connection | Không phải timeout của live HTTP request |

**Cấu hình một biến “timeout=30000” không diễn tả đủ.** Ghi rõ class API/property, đơn vị, thời điểm bắt đầu, phiên bản library và nơi nó hết hạn.

## 3. Logical lease, physical connection và pool metrics

### 3.1. Các dạng pool không hoàn toàn tương đương

**HikariCP JDBC:** `DataSource.getConnection()` mượn logical `java.sql.Connection`; socket DB vật lý thường đã mở sẵn. `close()` trên handle thông thường **trả về pool**, không nhất thiết đóng TCP.

**Apache HttpClient:** manager có **pool leases**, giới hạn toàn pool và **per-route**. Chờ lấy connection khác TCP connect. Một host nóng có thể chạm per-route cap khi tổng pool chưa đầy.

**OkHttp:** tái sử dụng HTTP connections; HTTP/2 multiplex requests. Không mặc định nó có configurable `connectionRequestTimeout` như Apache; `callTimeout`, Dispatcher queue, event timings là các khái niệm khác.

**Reactor Netty/Spring WebClient:** ConnectionProvider có pending acquire/active/idle connection metrics; Netty TCP connect và HTTP response timeout có scope khác. Không nhầm reactive subscription wait với TCP SYN timeout.

**JDK HttpClient:** có pooling/reuse nội bộ nhưng **không cung cấp general public pool-acquire timeout/metrics như Hikari**; `HttpRequest.timeout` không nên được gọi là “pool timeout” chỉ vì request hết hạn trước response.

### 3.2. Max pool size không đồng nghĩa mọi socket đã mở

| Chỉ số | Định nghĩa | Không được tự kết luận |
| --- | --- | --- |
| `max` | Giới hạn theo pool/route/host scope | Có sẵn đúng `max` TCP sockets |
| `active` / `leased` | Connections đang được caller giữ | Server đang xử lý dữ liệu hay đã kẹt |
| `idle` / `available` | Connections sẵn sàng cấp lại | Socket chắc chắn còn khỏe |
| `pending` / `waiters` | Callers chờ cấp lease | Lỗi TCP connect chắc chắn |
| `creation failures` | Tạo/kiểm socket mới không thành | Nguyên nhân cụ thể khi chưa đọc nested cause |
| `timeouts` | Calls chạm deadline được cấu hình | Tất cả đều thuộc socket read |
| `maxLifetime`/idle eviction | Chính sách recycle connections | Thời hạn mỗi request |
| HTTP/2 concurrent streams | Streams song song trên TCP socket | Số streams bằng số connections |

`active=max, idle=0, pending>0` là **triệu chứng thiếu slot cho các callers**, chưa cho biết do leak, slow SQL, overload, long transaction, blocked release hay create failure.

### 3.3. Pool có thể cạn bởi request bị giữ ở tầng khác

~~~mermaid
flowchart TD
    A["active=max, pending grows"] --> B{"Connections held for too long?"}
    B -->|Yes| C["SQL lock, slow query, HTTP body not closed, leak"]
    B -->|Unknown| D["Physical connection creation possible?"]
    D --> E{"Creation failed?"}
    E -->|Yes| F["DNS/TCP/TLS/DB connection cap"]
    E -->|No| G["Per-route cap, burst, scheduler starvation"]
    C --> H["Find holders, request IDs, duration"]
    F --> H
    G --> H
~~~

Một server request có thể đang giữ JDBC lease trong khi đợi downstream HTTP client pool; chậm ở một dịch vụ có thể lan ra pool khác. Nếu chỉ thấy Hikari acquisition error ở cuối, phải truy tìm **holder đã khiến pool không trả slot**, không chỉ tăng JDBC max.

### 3.4. Thời gian giữ connection cần được đo

Một pool nhỏ với queries nhanh có thể đủ tải lớn; pool lớn với queries chậm vẫn không đủ. Phải đo **acquisition wait latency, hold/usage duration, concurrent active, pending count, success/error by stage**. Một snapshot duy nhất có thể bỏ lỡ burst vài trăm mili giây, nên giữ timestamps và metrics resolution.

## 4. Vì sao pool acquisition timeout xuất hiện?

### 4.1. Các nguyên nhân không cần mạng hỏng

1. **Concurrency vượt khả năng pool:** các requests cùng mượn, số slot tối đa đã bận.
2. **Queries/API chậm:** holder giữ kết nối lâu, `pending` tăng theo.
3. **Connection leak:** JDBC Connection/ResultSet hoặc HTTP response body không được close/release.
4. **Transaction dài:** chờ database lock, mở transaction khi gọi dịch vụ ngoài, transaction bị idle nhưng vẫn chiếm slot.
5. **HTTP per-route quota:** total còn trống nhưng một target host/route đã đạt max.
6. **Response streaming chưa hoàn tất:** pool lease chỉ trả khi body được tiêu thụ/đóng đúng semantics.
7. **Thread/scheduler starvation:** event loop bị block hoặc release callbacks chạy muộn.
8. **Retry storm và burst:** thêm số calls tranh pool trước khi backend phục hồi.

### 4.2. Các nguyên nhân do tạo kết nối vật lý mới thất bại

1. Pool cố mở kết nối mới nhưng **DNS** không resolve.
2. New socket `connect()` chậm do **TCP SYN timeout**, ACL, backend cap.
3. **TLS handshake/DB authentication** fail, pool không duy trì đủ healthy connections.
4. Firewall/NAT idle dọn sockets, pool liên tục validate rồi discard/recreate.
5. Database hết `max_connections` hoặc proxy có connection quota.
6. Node conntrack, local ephemeral source ports hoặc process FD cạn.

**Điểm phân biệt:** acquisition timeout mô tả **caller không được cấp connection trong budget**. Root cause có thể tại holders hoặc physical connection creation. Không gán cứng lỗi acquisition là “không liên quan mạng”, cũng không xem nó đồng nghĩa TCP connect timeout.

### 4.3. Một thông báo Hikari cần đọc cả trạng thái và cause

~~~text
HikariPool-1 - Connection is not available,
request timed out after 30000ms
(total=20, active=20, idle=0, waiting=38)

A different incident may contain a creation cause:
Caused by: java.net.ConnectException: Connection timed out
~~~

`total/active/idle/waiting` tùy version/config logs, hỗ trợ phân biệt pool saturated. Nếu `active=max` vì SQL queries mất 60 giây, phải tìm query/transaction holders. Nếu `total<max` nhưng creation fail, phải kiểm network/DB/driver. **Không cắt `Caused by` và stack frames khi thu incident.**

### 4.4. Deadline chồng lớp làm phí tài nguyên

Một HTTP client abort sau 2 giây nhưng server handler vẫn chờ Hikari pool 30 giây có thể chiếm thread/scheduler slot vô ích. Ngược lại nếu pool wait chỉ 5 ms nhưng socket read đứng 15 giây, tăng acquisition timeout không tác động lỗi. Timeout budgets cần phù hợp SLA và cancellation/release semantics, không chỉ “cho nhiều thời gian hơn”.

## 5. DNS, TCP connect và TLS handshake: khác trước khi nhận HTTP/SQL

### 5.1. TCP socket mới có chuỗi bắt tay riêng

~~~text
Resolver -> selected A/AAAA -> connect()
SYN -> (retransmit?) -> SYN-ACK -> ACK
    |
    +-- TCP ESTABLISHED
           |
           +-- optional TLS ClientHello/ServerHello/certificate
                   |
                   +-- request SQL/HTTP write
~~~

**UnknownHostException** thuộc DNS; **Connection refused** thường gắn với RST/refusal; **Connect timed out** biểu thị TCP connect chưa complete trong budget; **TLS handshake failed** thuộc SSL/identity/protocol sau TCP establishment. Có nhiều IPv4/IPv6 candidates hoặc HTTP proxy thì event sequence phức tạp hơn, cần lấy actual remote IP/socket.

### 5.2. Bảng class/message và phép chứng thực

| Lỗi/quan sát | Giai đoạn nghi ngờ | Bằng chứng tiếp theo |
| --- | --- | --- |
| `java.net.UnknownHostException` | DNS lookup/host resolution | JVM resolver context, split DNS, actual hostname |
| `ConnectException: Connection refused` | TCP peer/host firewall trả refusal | RST direction, listener, route |
| `SocketTimeoutException: Connect timed out` | TCP new connect | SYN/SYN-ACK, firewall/NACL, source IP |
| `HttpConnectTimeoutException` của JDK HTTP | Connect-related configured timeout | JDK request config, DNS/proxy, timing |
| `SSLHandshakeException` | TLS trust, SNI, ALPN, mTLS or peer alert | Certificate chain, TLS messages, proxy logs |
| Handshake stall/timeouts | TLS negotiation over established socket | TCP ack vs TLS flight, handshake timer |
| `SocketTimeoutException: Read timed out` | Wait for socket data | Server/proxy processing, TCP retransmissions |
| `Connection reset` | RST, idle stale, peer close | RST sender, pool reuse behavior |
| `HttpTimeoutException` JDK | Request-level deadline | `HttpRequest.timeout` and actual stage spans |

Wrapper như `ResourceAccessException`, `WebClientRequestException`, `SQLTransientConnectionException` hoặc reactive `TimeoutException` có thể che nested cause. **Error class từ application logs chỉ là một nguồn chứng cứ**, so stack frames và event timings.

### 5.3. Lệnh kiểm network tại đúng Java host/container

~~~bash
# Trong network namespace nơi Java process hoạt động (nếu được phép)
getent ahosts db.internal.example.test
ip route get 10.30.2.40
ss -Htan state syn-sent
ss -Htan state established
ss -tni dst 10.30.2.40

# So actual destination với DNS và proxy config của JVM, không chỉ shell
~~~

`ss` ở host khác container/JVM có thể không nhìn thấy socket đang lỗi. `getent` dùng OS resolver, nhưng JVM có resolver cache/hosts/DoH/proxy hoặc DNS lookup khác; phân biệt “khả năng resolve ở shell lúc này” với “JVM đã resolve gì khi lỗi”. Nếu TCP bị proxy/service mesh intercept, peer/socket ở một hop có thể là sidecar chứ không phải origin server.

### 5.4. TLS timeouts có thể bị bọc thành socket read

TCP connect 40 ms, TLS ClientHello được gửi, nhưng ServerHello không đến hoặc certificate validation đợi lâu. Tùy client, lỗi có thể ghi `Read timed out`, handshake timeout hoặc `SSLHandshakeException`. Đừng gọi là SYN timeout. Kiểm **TLS alert/handshake events**, trust chain, SNI, ALPN, client certificate và proxy mTLS. **Không dùng `curl -k`** hay tắt Java hostname verification làm “fix”.

### 5.5. IPv4/IPv6 và connection reuse làm kết luận dễ sai

Một service DNS trả A và AAAA; JDK/HttpClient/OS có thể thử các địa chỉ theo thuật toán riêng, và connection pool reuse socket tới IP cũ. Shell `ping -4` OK không bảo đảm TCP qua IPv6 OK hoặc pool đã recreate socket. Ghi **request URI host, actual remote address, IP family, connection reused/new, proxy**.

## 6. Read timeout, response timeout và overall deadline

### 6.1. Socket read timeout thường đo khoảng không nhận dữ liệu

Trong Java socket-style API, `Socket.setSoTimeout(ms)` ảnh hưởng các thao tác **blocking read** trên socket: khi không có dữ liệu đủ lâu, thường ném `SocketTimeoutException`. Nó **không phải** trần tổng thời gian tải một body lớn nếu cứ nhận thêm bytes trước mỗi read timeout.

~~~text
Read timeout = 2 s
Chunk 1 at t=0.5 s
Chunk 2 at t=2.0 s
Chunk 3 at t=3.5 s
Chunk 4 at t=5.0 s
Total body > 2 s but no 2-second read idle gap
~~~

Tuy nhiên timeout implementations ở HTTP clients/reactive drivers có thể tính **khoảng chờ response headers**, **inactivity giữa network reads** hoặc **deadline operation** khác nhau. Phải đọc semantics đúng API/version.

### 6.2. TTFB và body read là hai pha khác nhau

Server có thể chưa tạo response headers vì truy vấn DB, hoặc đã trả headers nhưng stream body bị stall. Phân biệt:

- **Connect successful**: TCP completed (hoặc socket reused).
- **TLS complete**: negotiated and verified.
- **Request write complete**: request bytes đã được client/proxy gửi theo semantics.
- **Response headers received**: HTTP status/headers tới client.
- **Body streaming**: các chunks/buffers tới dần; read stalls có thể xảy ra sau HTTP 200.
- **Connection released**: body fully consumed/closed, pool slot available theo thư viện.

Một HTTP `200` trong access log proxy có thể xuất hiện trước khi body 100 MB tới client. **Không coi 200 là hoàn tất payload**.

### 6.3. Overall deadline có thể che giai đoạn cụ thể

Giả sử:

~~~text
Total call deadline: 5 s
Pool wait: 4.8 s
DNS/TCP connect: 0.1 s
TLS: 0.05 s
Request: 0.05 s
Response: not yet received
Result: overall timeout at 5 s
~~~

Nếu chỉ thấy “request timed out after 5000ms”, dễ gán nhầm backend read chậm. Phải đo **pool wait**. Ngược lại request có thể chưa có pool wait và hết 5 s trong server processing. Một số libraries có **overall timeout bao gồm retries**, còn mỗi retry dùng connect/read timeout riêng.

### 6.4. Stale keep-alive không đồng nghĩa read timeout đơn thuần

Pool giữ socket idle, nhưng NAT/firewall/LB/server đã dọn state. Caller borrow socket, gửi request, rồi thấy `Connection reset`, unexpected EOF hoặc read timeout; retry với socket mới thành công. Kiểm **idle duration, maxLifetime/keepalive validation, RST source, proxy/LB idle timer**. Không vì một stale socket mà tăng pool size hoặc tắt TLS.

### 6.5. HTTP/2 và gRPC có thêm stream-level deadlines

Nhiều concurrent streams dùng cùng TCP connection. Một stream timeout có thể do **gRPC deadline, per-stream flow-control, server queue, max concurrent streams**, không có kết nối TCP mới và không nằm trong HTTP/1 pool acquisition. Một RPC có `DEADLINE_EXCEEDED` không tự chứng minh TCP packet loss hay SNAT port exhaustion. Cần gRPC client/server spans, active streams, channel state, proxy timing và TCP retransmissions.

### 6.6. Java thread interruption và cancellation phải được ghi

Một future/reactive subscription bị cancel có thể hủy request, trả pool slot hoặc không lập tức ngắt mọi blocking I/O tùy library. Nếu caller đã timed out nhưng server vẫn thực thi DB query, pool `active` có thể tiếp tục cao. Khi remediation, phải kiểm **cancellation propagation, try-with-resources, body closing và transaction scope**, không chỉ thời gian exception.

## 7. Java SE HttpClient: phân biệt connect timeout và request timeout

### 7.1. Hai cấu hình tiêu biểu trong JDK 11+

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class Sample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://payments.example.test/health"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
    }
}
~~~

`HttpClient.Builder.connectTimeout` kiểm thời gian tạo **new TCP connection** theo API. Nếu client reuse connection đã kết nối, connect timeout **không kích hoạt cho request reuse đó**. `HttpRequest.Builder.timeout` là **request-level deadline**, không phải Hikari-like “chờ pool”, cũng không phải generic `Socket.setSoTimeout`. Việc response body streaming/handler hoàn thành và timeout scope có thể thay theo JDK/client implementation; không khẳng định nó là idle-read timer.

### 7.2. Exception khác nhau nhưng phải xem actual phase

- `java.net.http.HttpConnectTimeoutException` (một subtype của `HttpTimeoutException`) nghiêng về connect timeout.
- `java.net.http.HttpTimeoutException` thường phản ánh request timeout.
- `UnknownHostException`, TLS exceptions và cancellation có thể được wrap/propagate khác khi `sendAsync`/`CompletableFuture`.
- `CompletionException` hoặc `ExecutionException` là **future wrappers**, cần mở nested cause.

Cùng `HttpTimeoutException` trong hai requests chưa chắc cùng lý do; **connect reused** và queueing/body behavior không thể phân biệt chỉ từ class name.

### 7.3. JDK client không có generic pool acquisition metric công khai

Không ghi một property tưởng tượng như `jdk.httpclient.poolAcquireTimeout`. JDK HttpClient có internal pooling, nhưng public API không có hợp đồng như Hikari `getConnection` timeout hay Apache `ConnectionRequestTimeout`. Khi cần tách queue vs connect/read, dùng application spans, JFR/socket events, controlled timings, chính sách concurrency và HTTP client thực đang dùng; nếu dùng implementation khác thì dựa metrics của nó.

### 7.4. Ví dụ timeout không nên sửa thế nào?

Nếu connect timeout 2 s thực sự bị SYN retrans vào backend, tăng `HttpRequest.timeout` từ 8 lên 60 s **không tự sửa** connect timeout riêng 2 s. Nếu 8 s hết vì server TTFB 12 s, tăng `connectTimeout` từ 2 lên 5 s thường vô nghĩa. Phải sửa **đúng timer và nguyên nhân** sau khi đo chặng.

## 8. HikariCP: timeout khi mượn JDBC connection là gì?

### 8.1. `connectionTimeout` của HikariCP

**HikariCP `connectionTimeout`** quy định caller `HikariDataSource.getConnection()` được chờ **tối đa bao lâu để nhận connection** từ pool, đơn vị **mili giây**. Nó không phải `java.net.Socket.connect` timeout của PostgreSQL/MySQL và cũng không phải timeout của một SQL query.

Ví dụ code Java (cần thư viện HikariCP và JDBC driver tương ứng trong ứng dụng; URL/host giả định):

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class OrdersRead {
    public static void main(String[] args) throws Exception {
        HikariConfig cfg = new HikariConfig();
        cfg.setPoolName("orders-db");
        cfg.setJdbcUrl("jdbc:postgresql://db.internal.example.test:5432/orders");
        cfg.setUsername("app_user");
        // Supply credentials securely via application's secret provider.
        cfg.setMaximumPoolSize(12);
        cfg.setConnectionTimeout(1_500); // Hikari acquisition budget: ms
        cfg.setValidationTimeout(1_000); // connection validation budget: ms

        try (HikariDataSource ds = new HikariDataSource(cfg);
             Connection c = ds.getConnection();
             PreparedStatement st =
                 c.prepareStatement("SELECT id FROM orders WHERE id = ?")) {
            st.setLong(1, 42L);
            st.setQueryTimeout(5); // JDBC statement timeout: seconds
            try (ResultSet rs = st.executeQuery()) {
                while (rs.next()) {
                    System.out.println(rs.getLong(1));
                }
            }
        }
    }
}
~~~

Cấu hình snippet **không đặt JDBC driver connect/read timeout**; đó là cấu hình riêng của driver/URL/DataSource. `setConnectionTimeout(1_500)` không giới hạn truy vấn `executeQuery()` 1,5 s. `setQueryTimeout(5)` là JDBC-level request to cancel statement theo semantics driver/DB, không nhất thiết dừng ngay đúng 5 s. Đóng resources bằng `try-with-resources` giúp trả connection về pool.

### 8.2. Nếu pool đầy, nhìn gì?

~~~text
Hikari pool size max=12
active=12; idle=0; pending=40
Acquisition latency p99=1500ms
Acquisition timeouts=60/min
SQL query p95 increased from 30ms to 7s
DB CPU=90%, lock wait high
~~~

**Ưu tiên:** vì sao 12 leases bị giữ trung bình nhiều giây? Có slow SQL, lock, long transaction hoặc caller quên close? Cần đo **connection usage/hold time** và DB wait/query traces. Tăng `maximumPoolSize` có thể khiến DB xử lý nhiều query cạnh tranh hơn, CPU/locks nặng hơn.

### 8.3. Nếu pool chưa đầy nhưng acquisition vẫn hết hạn

~~~text
max=12, total=3, active=3, idle=0
Physical connection creation failures:
  java.net.ConnectException: Connection timed out
DB listener: 5432 unreachable from one application node
~~~

Pool có thể cố tăng từ 3 lên 12 nhưng **không tạo được physical connections**. Người gọi vẫn thấy timeout chờ lấy slot. Dựa vào creation errors, SYN/route/DB admission để xác minh underlying network; không sửa `connectionTimeout` khi TCP connect thực tế hỏng.

### 8.4. Hikari JMX và Micrometer

Hikari có pool MXBean và nhiều ứng dụng Spring/Micrometer có metrics theo namespace dạng `hikaricp.connections.*` hoặc Prometheus-style `hikaricp_connections_*`. Thường cần nhóm:

- Active connections, idle connections, total/max;
- Pending threads/waiters;
- Connection acquire duration và acquire timeout count;
- Connection usage/hold duration;
- Connection creation duration/errors;
- Pool name và instance/replica identity.

**Tên metric và các counters thực có phụ thuộc version/metrics bridge/registry.** Không tự giả lập field “networkReadTimeout” trong Hikari metrics. Phân biệt `hikaricp_connections_timeout_total` (nếu registry có) với **driver socket read timeout**: cái đầu nói về **pool acquisition**, không đo read errors.

Hikari `HikariPoolMXBean` có các thông tin `getActiveConnections()`, `getIdleConnections()`, `getTotalConnections()`, `getThreadsAwaitingConnection()` khi pool được khởi tạo và MXBean có hiệu lực. Các số này là snapshots; đọc ở cùng thời điểm với incident, không suy từ một sample sau khi load giảm.

### 8.5. Hikari leak detection là tín hiệu, không bằng chứng leak tuyệt đối

`leakDetectionThreshold` có thể ghi **stack trace nơi connection được lấy ra nếu chưa trả sau ngưỡng**. Một long-running but legitimate transaction/query cũng bị cảnh báo nếu vượt threshold. Tracing/stack logging có overhead và có thể chứa tên query/application context; chỉ bật với ngưỡng hợp lý, approval và khung thời gian có kiểm soát. **Không xem mọi leak detection log là bug “quên close”** trước khi kiểm SQL activity/locks.

### 8.6. Server database max connections và pool tổng fleet

Nếu có 40 Pods, mỗi Pod `maximumPoolSize=20`, số physical DB connections *tiềm năng* là khoảng 800 (cộng maintenance/admin/other apps), dù DB hỗ trợ ít hơn. Khi scale replicas, pool sizes nhân lên. Muốn sửa acquisition timeout, so:

\[
C_{\mathrm{DB,max,planned}}\approx N_{\mathrm{replicas}}\times
\mathrm{poolMaxPerReplica}+\mathrm{otherConnections}
\]

Không dùng công thức như lời khuyên “DB phải tăng max_connections đến 800”; DB RAM/worker limits/connection proxy cũng cần xét.

## 9. JDBC driver timeout, SQL query timeout và transaction wait

### 9.1. Bốn timer JDBC khác nhau

| Timer | Bắt đầu/đích | Ví dụ | Điều không bảo đảm |
| --- | --- | --- | --- |
| Hikari `connectionTimeout` | Chờ mượn logical connection | `getConnection()` timeout | Không phải JDBC socket connect |
| Driver `connectTimeout` | Tạo physical TCP connection | PostgreSQL JDBC `connectTimeout` (seconds) | Không đo borrow queue |
| Driver `socketTimeout`/read | Chờ read trên DB protocol socket | PostgreSQL JDBC `socketTimeout` (seconds) | Không là SQL transaction deadline tổng |
| `Statement.setQueryTimeout(s)` | Deadline thực thi JDBC statement | Query timeout 5 s | Cancellation semantics đồng nhất mọi DB |

**Đơn vị quan trọng:** ví dụ PostgreSQL JDBC parameters `connectTimeout` và `socketTimeout` dùng giây theo driver documentation. MySQL Connector/J thường cung cấp `connectTimeout`/`socketTimeout` tính bằng mili giây; không copy nguyên `5` từ PostgreSQL sang MySQL rồi cho rằng cùng 5 giây. Driver version/property names khác, cần xác minh chính xác khi triển khai.

### 9.2. PostgreSQL JDBC ví dụ tách acquisition và TCP/read

~~~text
Hikari pool:
  maximumPoolSize = 12
  connectionTimeout = 1500      # milliseconds: lease wait

JDBC URL (PostgreSQL driver example):
  jdbc:postgresql://db.internal.example.test:5432/orders?connectTimeout=3&socketTimeout=10

SQL statement:
  setQueryTimeout(5)            # seconds: statement execution budget
~~~

- **1,5 giây**: caller chờ pool cấp JDBC connection.
- **3 giây**: một physical socket connect ở driver (trong phạm vi driver áp dụng).
- **10 giây**: socket-read inactivity behavior ở driver;
- **5 giây**: requested statement execution timeout.

Không suy rằng mọi request **tối đa 1,5+3+10+5=19,5 giây**: các scopes chồng nhau, pooling, authentication, retries và transaction/cancellation có quy tắc khác.

### 9.3. `Connection.setNetworkTimeout` không là pool wait

JDBC `Connection.setNetworkTimeout(Executor, milliseconds)` (nếu driver hỗ trợ) cho driver ngắt network operation quá thời gian; xử lý có thể mark connection invalid hoặc gây rollback/side effects, và mức hỗ trợ phụ thuộc driver. Nó khác `DataSource.getLoginTimeout`, khác Hikari `connectionTimeout`, khác `Statement.setQueryTimeout`. Đừng tự áp ngẫu nhiên lên production mà chưa có driver compatibility tests.

### 9.4. Vì sao query timeout vẫn gây pool starvation?

Một SQL statement bị cancel khi timeout nhưng connection/transaction có thể cần cleanup; transaction có thể ở trạng thái failed, application có thể retry giữ connection hoặc không release trong `finally`. Với JDBC, cần:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement("SELECT ...")) {
    ps.setQueryTimeout(5);
    // bind parameters
    try (ResultSet rs = ps.executeQuery()) {
        // read result stream
    }
} // pool lease is returned even on exception
~~~

Đây là **mẫu resource lifecycle**, không phải câu SQL để chạy nguyên văn. Nếu caller dùng Spring `@Transactional`, connection có thể được bind vào transaction context và **được trả ở cuối transaction**, không phải ngay khi repository method return. Kiểm transaction boundaries, slow external I/O inside transaction và context propagation trong async/reactive code.

### 9.5. DB query chậm thường xuất hiện như socket read

Java thread có thể stack ở PostgreSQL driver socket read trong khi DB đang **chờ lock, disk I/O hoặc CPU**, chưa gửi result packets. Ở client thấy `SocketTimeoutException: Read timed out`, nhưng không có packet loss. So:

- DB `pg_stat_activity`/driver-equivalent (quyền read-only), wait event, query duration;
- Backend PID/session mapping, app request ID và SQL statement;
- TCP socket `ESTABLISHED`, TCP retransmissions thấp;
- Server logs xác nhận nhận query nhưng đang waiting.

Một server-side lock có thể dẫn đến **read timeout**, sau đó pool thiếu connections vì nhiều requests cùng bị giữ. **Không sửa firewall trước khi nhìn DB wait.**

## 10. Apache HttpClient: lease timeout, connect timeout và socket timeout

### 10.1. Apache HttpClient 4.x có ba cấu hình rõ

Với **Apache HttpClient 4.5.x**, API mẫu (thư viện phải đúng 4.x):

~~~java
import org.apache.http.client.config.RequestConfig;
import org.apache.http.impl.conn.PoolingHttpClientConnectionManager;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;

PoolingHttpClientConnectionManager manager =
    new PoolingHttpClientConnectionManager();
manager.setMaxTotal(100);
manager.setDefaultMaxPerRoute(20);

RequestConfig timeouts = RequestConfig.custom()
    .setConnectionRequestTimeout(1_000) // wait for pool lease, ms
    .setConnectTimeout(2_000)           // new TCP connection, ms
    .setSocketTimeout(5_000)            // socket read inactivity, ms
    .build();

CloseableHttpClient client = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(timeouts)
    .build();

// Execute a request, consume/close response and finally close the client
// during application shutdown; do not create a new client per request.
~~~

Ý nghĩa:

- `connectionRequestTimeout`: **chờ lease** từ connection manager.
- `connectTimeout`: thời gian TCP connect khi cần mở connection mới.
- `socketTimeout`: **SO_TIMEOUT/read** trên blocking socket theo semantics 4.x.

Các values này là **mili giây** trong API 4.x trên. Không copy nguyên code vào Apache HttpClient **5.x** vì package namespaces, Timeout/ConnectionConfig, SocketConfig và response-timeout API khác. Ở HC5 xác minh `RequestConfig.connectionRequestTimeout`, `ConnectionConfig.connectTimeout`, `SocketConfig.soTimeout` hoặc response configuration theo **đúng version**, không suy đơn vị int-ms.

### 10.2. Per-route pool saturation là bẫy phổ biến

~~~text
Pool maxTotal=100
Route A maxPerRoute=20; leased=20, available=0, pending=30
Route B leased=3, available=10, pending=0
Total leased=23, available=10, max=100
Route A caller: pool lease timeout
~~~

Tổng pool còn headroom nhưng **route A** không cấp thêm connections. `PoolingHttpClientConnectionManager.getStats(route)` và `getTotalStats()` (trong API có hỗ trợ) giúp phân biệt. **Tăng maxTotal** có thể không sửa nếu `defaultMaxPerRoute` vẫn bằng 20 hoặc route-specific max không đổi.

### 10.3. Không đóng response là nguyên nhân giữ lease

~~~java
import org.apache.http.client.methods.CloseableHttpResponse;
import org.apache.http.client.methods.HttpGet;

// Apache HttpClient 4.x conceptual snippet; client/manager pre-created
HttpGet get = new HttpGet("https://payments.example.test/health");
try (CloseableHttpResponse response = client.execute(get)) {
    int status = response.getStatusLine().getStatusCode();
    // Consume the entity appropriately or close the response to release resources.
    System.out.println(status);
}
~~~

Đóng response giữ cleanup ngay cả khi exception; một số versions/stream patterns còn yêu cầu consume entity để connection **được tái sử dụng**, không chỉ release slot. Nếu body streaming chưa được consume và response không close, HTTP connection có thể còn `leased` rất lâu. Không tạo `CloseableHttpClient` mới ở mỗi request: như vậy còn làm mất hiệu quả pool và tăng TCP/TLS churn.

### 10.4. Stack traces và lỗi acquisition

Apache 4.x có thể báo `ConnectionPoolTimeoutException` hoặc thông điệp timeout chờ connection từ connection manager. Apache 5.x dùng class/message khác; **đọc package name và client version** để xác định. Nếu thread đang ở `AbstractConnPool.getPoolEntryBlocking` (4.x) hoặc phương thức lease tương ứng, đó là bằng chứng mạnh của **pool wait**, không phải thread đang blocked trong `SocketInputStream.socketRead`.

### 10.5. Apache HttpClient có thể dùng qua Spring RestTemplate

Spring `RestTemplate` dùng request factory nào là quan trọng: `SimpleClientHttpRequestFactory` không đồng nghĩa Apache pooled manager, còn `HttpComponentsClientHttpRequestFactory` tùy Spring version có thể dùng Apache HttpClient 4.x hoặc 5.x. Không sao chép property values giữa Spring Boot 2/3 và HTTP Client 4/5 mà chưa đọc runtime dependencies và effective beans. **Phải xác định thư viện thật** trước khi diễn giải timeout.

## 11. OkHttp: Call timeout khác read timeout, Dispatcher queue khác pool lease

### 11.1. Cấu hình rõ timeout stages

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public class OutboundCall {
    private final OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .writeTimeout(5, TimeUnit.SECONDS)
        .callTimeout(9, TimeUnit.SECONDS)
        .build();

    public int callOnce() throws IOException {
        Request request = new Request.Builder()
            .url("https://payments.example.test/health")
            .get()
            .build();
        try (Response response = client.newCall(request).execute()) {
            return response.code();
        }
    }
}
~~~

`connectTimeout` áp cho TCP connect; `readTimeout` kiểm I/O đọc theo timeout của OkHttp; `writeTimeout` áp cho write I/O; `callTimeout` là overall operation budget, có thể bao DNS/connect/read/write/retries/redirects theo implementation. **Không gọi `callTimeout` là “pool acquisition timeout”**.

### 11.2. EventListener chỉ ra đường thời gian

OkHttp `EventListener` có thể thu sự kiện:

~~~text
callStart
dnsStart / dnsEnd                 (if lookup needed)
connectStart                     (new TCP)
secureConnectStart / secureConnectEnd (TLS new connection)
connectEnd / connectFailed
connectionAcquired               (socket obtained, new or reused)
requestHeadersStart / requestHeadersEnd
responseHeadersStart / responseHeadersEnd
responseBodyStart / responseBodyEnd
connectionReleased
callEnd / callFailed
~~~

Thứ tự/event set thay theo **cache, connection reuse, multiple routes, retries, redirects, HTTP/2 streams**. Không đoán “không có connectStart = pool acquisition timeout”: nó còn có thể là reuse thành công. Đo **elapsed between callStart and connectionAcquired** nhưng phải tách Dispatcher scheduling và network activity.

### 11.3. Dispatcher queue không phải Apache pool wait

OkHttp `Dispatcher` giới hạn concurrent **asynchronous** calls (ví dụ `maxRequests`, `maxRequestsPerHost`) và có queue cho async calls; synchronous `execute()` được theo dõi khác, không chịu cùng async queue limits theo cách đó. Một async request đợi Dispatcher chưa có socket **không phải TCP connect timeout**, nhưng cũng không phải một Apache connection-manager lease timeout. Đo `queuedCallsCount()`/`runningCallsCount()`, app request concurrency và call deadline.

### 11.4. Reuse và HTTP/2 streams

Một OkHttp HTTP/2 connection có thể phục vụ nhiều streams đồng thời; số outstanding calls không bằng số TCP connections, và một stream có thể bị giới hạn bởi server `MAX_CONCURRENT_STREAMS`. Hậu quả có thể là queue/buffering/overall call timeout dù TCP connect/read hoạt động. Ghi negotiated HTTP version, connection reuse, stream settings và server/proxy logs.

### 11.5. Response body phải được close

`Response.close()` hoặc `ResponseBody.close()` đóng response body và trả resources về pool theo semantics; quên close có thể dẫn đến resource leak, TCP sockets tồn tại và call concurrency tăng. Bắt buộc sử dụng `try-with-resources` hoặc framework lifecycle phù hợp; đồng thời không gán mọi socket idle là leak nếu pool cố ý giữ reusable connections.

## 12. Reactor Netty và Spring WebClient: pending acquire không phải response timeout

### 12.1. Một cấu hình ví dụ với ConnectionProvider

Với một phiên bản Reactor Netty có các APIs sau (cần import/dependencies phù hợp ứng dụng):

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("external-api")
    .maxConnections(100)
    .pendingAcquireMaxCount(200)
    .pendingAcquireTimeout(Duration.ofMillis(800))
    .metrics(true)
    .build();

HttpClient nettyClient = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
    .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(nettyClient))
    .build();
~~~

- `maxConnections(100)`: capacity pool được quản lý bởi provider.
- `pendingAcquireMaxCount(200)`: giới hạn lượng yêu cầu chờ trong queue; nếu vượt có thể fail nhanh do queue saturation, **khác timeout**.
- `pendingAcquireTimeout(800 ms)`: **chờ lấy connection** vượt deadline thì fail acquisition.
- `CONNECT_TIMEOUT_MILLIS=2000`: TCP connect cho **new physical socket**.
- `responseTimeout(5 s)`: timeout phản hồi theo semantics Reactor Netty, không là acquisition timer; trong nhiều phiên bản nó quản lý khoảng chờ network-read trong response phase, **không nên hiểu máy móc là trần tổng call**.
- `metrics(true)`: bật metrics nếu registry/integration được cấu hình; production cardinality phải được kiểm soát.

Các API/options tùy **Reactor Netty/Spring Framework version**. Thực tế nên kiểm effective provider bean và HttpClient instance được dùng bởi WebClient; nếu code tạo client khác, metrics/config ví dụ không áp vào client đang lỗi.

### 12.2. Ba lỗi có thể ở ba nơi

~~~text
A. Pool pending acquisition beyond 800 ms
   -> error about pending acquire timeout

B. Pool grants slot, new socket connect exceeds 2 seconds
   -> io.netty.channel.ConnectTimeoutException or wrapped connect failure

C. Existing connection writes request, response read stalls > 5 sec
   -> ReadTimeoutException / wrapped WebClient failure
~~~

Exception class/message có thể khác theo Netty/Reactor version và chain operators. Một `WebClientRequestException` chỉ là wrapper, cần **root cause** và metrics. Một `reactor.core.Exceptions$ReactiveException` có thể bọc thực chất là connect/read failure.

### 12.3. Metrics thường dùng

Với Reactor Netty Micrometer integration, nhiều bản xuất metrics dạng `reactor.netty.connection.provider.active.connections`, `idle.connections`, `pending.connections`, `max.connections` và pending wait duration. Có thể có `total.connections` hoặc error metrics theo phiên bản. **Không dùng tên metric phỏng đoán như một contract tuyệt đối**; khám phá registry/runtime thực đang dùng và xác nhận tags: `name`, `id`, `remote.address`/pool key nếu có, URI/host cardinality an toàn.

**Dấu hiệu pool:** active sát max, idle 0, pending tăng, pendingAcquireTimeout/errors tăng. **Dấu hiệu TCP:** pending thấp nhưng new connection connect errors/SYN retrans tăng. **Dấu hiệu response read:** connection active và HTTP request write xong, response timeout/retrans hoặc backend delays tăng.

### 12.4. Blocking event loop làm giả dạng lỗi I/O

Trong reactive Java, nếu một event-loop thread chạy blocking JDBC, `Thread.sleep`, synchronous HTTP call hoặc CPU-heavy serialization, callbacks và networking bị trễ. Pool có thể không release, pending queue tăng, timers fire; socket network có thể vẫn hoạt động. Cần event-loop lag, blocked thread detector, JFR/stack và CPU, không vội tăng Netty TCP connect timeout. Những operators như `.block()` bên event-loop thường là **anti-pattern**.

### 12.5. `Mono.timeout` không thay thế network stage timers

~~~java
// Illustration: operator-level total/subscription timeout, not TCP connect.
Mono<String> operation = webClient.get()
    .uri("https://payments.example.test/health")
    .retrieve()
    .bodyToMono(String.class)
    .timeout(Duration.ofSeconds(3));
~~~

`timeout(Duration)` của Reactor operator là deadline theo **reactive signal/operation semantics** và có thể bao pool waiting, connect, TLS và response phases dưới subscription; không tự quy lỗi thành Netty `ReadTimeoutHandler` hay TCP connect. Kiểm cancellation có giải phóng request/body/connection đúng không.

## 13. HTTP/2, gRPC channels và connection multiplexing

### 13.1. HTTP/2 stream không đồng nghĩa socket

Với HTTP/1.1, một connection thường phục vụ tuần tự requests (không mặc định pipelining) và được trả pool theo response lifecycle. Với HTTP/2, **nhiều streams trên một TLS/TCP connection**, nên:

- `activeRequests=500` không mặc định `activeConnections=500`;
- `MAX_CONCURRENT_STREAMS` của server có thể giới hạn số concurrent streams trên connection;
- Proxy/gRPC client có thể queue streams hoặc mở thêm connections/channels theo implementation;
- Một TCP congestion/flow-control issue ảnh hưởng nhiều streams;
- Pool acquisition metric của HTTP/1.1 manager không áp 1:1 cho HTTP/2 client.

### 13.2. gRPC deadline, channel connectivity, backpressure

Một RPC gRPC trả `DEADLINE_EXCEEDED` có thể vì **request đã chờ LB/subchannel/transport**, server queue, streaming body, application backend hoặc socket loss; chưa chắc có TCP connect timeout. Tách:

~~~text
RPC created
  -> resolver/LB/subchannel pick
  -> transport/channel ready or waiting
  -> HTTP/2 stream created, request headers/data sent
  -> response headers/data/trailers, grpc-status
  -> RPC finishes or deadline expires
~~~

Ghi **channel connectivity state**, target service/authority, resolver updates, retry/hedging policy, LB picks, active streams, server-side trace. Một long-lived gRPC channel reused sẽ không tạo SYN cho mỗi RPC, nên thiếu SYN không phải pool issue.

### 13.3. gRPC wait-for-ready khác chờ JDBC pool

Một số gRPC clients hỗ trợ **wait-for-ready** để queue RPC khi channel chưa sẵn sàng thay vì fail nhanh. Deadline vẫn có thể hết khi RPC **chưa được gửi tới server**, nhưng đó không phải JDBC connection pool checkout timeout. Không ghi chung “pool acquisition timeout” nếu chỉ thấy RPC waiting for transport.

### 13.4. HTTP/2 flow control và response body

Nếu HTTP/2 stream nhận response headers nhưng body đứng vì client không consume, window nhỏ, proxy buffering hoặc server không gửi, tổng request elapsed tăng. Một socket có thể `ESTABLISHED`, TCP retrans thấp nhưng client vẫn hết **gRPC deadline/response timeout**. So per-stream metrics và server logs trước khi quyết định lỗi mạng.

### 13.5. Proxy/service mesh làm thành nhiều pools

Một request từ Java qua sidecar Envoy/gateway có thể đi:

~~~text
Java HTTP client connection/channel pool
   -> client-side proxy inbound/downstream socket
   -> Envoy upstream connection pool
   -> network / NAT / TLS
   -> server proxy inbound connection
   -> backend app thread/DB pool
~~~

Pool chậm ở chặng **Envoy upstream** có thể khiến Java read timeout, không tạo client-side Java acquisition timeout. Một `503 no healthy upstream` trả ngay là HTTP-level response chứ không phải TCP connect timeout ở ứng dụng. Dùng request ID/trace span + proxy upstream cluster/timings và Java client metrics.

## 14. Đọc exception và stack trace: giữ nguyên cause chain

### 14.1. Tầng wrapper có thể che loại timeout

~~~text
Spring ResourceAccessException
  caused by Apache ConnectionPoolTimeoutException
      -> HTTP pool lease timeout

Spring WebClientRequestException
  caused by Netty ConnectTimeoutException
      -> TCP connect timeout

CompletionException
  caused by HttpTimeoutException
      -> JDK request deadline

SQLTransientConnectionException
  message: HikariPool - Connection is not available ...
      -> Hikari acquisition timeout
      -> underlying physical creation may have nested cause
~~~

Đó là **minh họa các kiểu chain**, không phải cam kết tên class cho mọi version. Stack trace có thể bị logging truncation; nếu chỉ giữ line đầu `Request failed` sẽ mất chặng cần chẩn đoán.

### 14.2. Phân biệt “where exception raised” với “root cause”

| Vị trí frame hoặc message | Gợi ý | Cần tránh |
| --- | --- | --- |
| `HikariPool.getConnection` / ConcurrentBag borrow | JDBC pool lease wait | Kết luận DB socket connect hỏng khi chưa xem creation |
| `AbstractConnPool.getPoolEntryBlocking` (HC4) | HTTP lease from connection manager | Gọi đây là `Read timed out` |
| Netty pending acquire timer | ConnectionProvider waiting queue | Gán ngay lỗi TCP SYN |
| `Socket.connect` / NIO connect | New TCP connect | Đồng nhất với DNS timeout khi chưa biết IP |
| `SSLSocket.startHandshake` | TLS negotiation | Gọi là HTTP body read |
| `SocketInputStream.socketRead` / driver protocol read | Waiting for bytes | Kết luận mạng mất packet thay vì server slow |
| `CompletableFuture.get` | Caller chờ future | Không biết future đang thực hiện pha nào |
| `Thread.sleep` / lock wait / `LockSupport.park` | Scheduling/lock/condition wait | Đoán pool khi chưa có owner/stack context |

Một thread `TIMED_WAITING (parking)` có thể đang chờ pool, chờ Future, scheduler, semaphore, hoặc sleep; phải đọc **full stack frames và conditions**.

### 14.3. Lỗi Connection refused/Reset khác timeout

- **Connection refused:** RST hoặc immediate rejection, thường fail nhanh.
- **Connection reset:** peer/intermediary gửi TCP RST trên connection đã tồn tại hoặc đang setup; có thể stale pooled socket.
- **Connect timed out:** chưa hoàn thành establishment trước connect deadline.
- **Read timed out:** chờ dữ liệu quá read budget; TCP có thể established.
- **Pool timeout:** caller chưa có logical lease; không nhất thiết có socket attempt.

Một proxy có thể chuyển lỗi upstream thành HTTP 502/503/504, nên Java nhận **HTTP status** chứ không phải exception TCP; chẩn đoán đi xuống proxy logs để tìm root cause.

### 14.4. Một exception có thể xảy ra sau nhiều retries

HTTP client/retry library có thể thử destination A rồi B, mở socket nhiều lần, cuối cùng ném một exception của lần cuối. Chỉ đọc last cause sẽ bỏ mất **attempt count, upstream route, connect/reuse event và elapsed total**. Ghi per-attempt timings và budget, nhất là với HTTP redirects, DNS multiple A/AAAA và service discovery.

## 15. Thread dumps, JFR và cách chứng minh phase ở JVM

### 15.1. Lấy thread dump với quyền và đúng PID

~~~bash
# Read-only thread dump to standard output; no file written by this command
jcmd <JAVA_PID> Thread.print -l

# Alternative JDK utility if available/authorized
jstack -l <JAVA_PID>
~~~

`<JAVA_PID>` là placeholder; thay bằng PID thực, lệnh cần quyền OS/container tương ứng. Thread dumps có stack details, SQL/framework/class names và có thể tiết lộ application internals, nên giới hạn chia sẻ/retention. Chụp vài snapshots **cách nhau một khoảng phù hợp** mới thấy threads kẹt ổn định hay chỉ transient.

### 15.2. Ví dụ ba thread dump patterns

~~~text
"request-101" TIMED_WAITING
  at jdk.internal.misc.Unsafe.park(...)
  at java.util.concurrent.locks.LockSupport.parkNanos(...)
  at com.zaxxer.hikari.util.ConcurrentBag.borrow(...)
  at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
  -> candidate JDBC pool acquisition wait

"outbound-21" RUNNABLE
  at sun.nio.ch.Net.pollConnect(...)
  at sun.nio.ch.NioSocketImpl.timedFinishConnect(...)
  -> candidate TCP connect in progress

"db-worker-14" RUNNABLE
  at sun.nio.ch.NioSocketImpl.timedRead(...)
  at org.postgresql.core.PGStream.receiveChar(...)
  -> candidate DB protocol socket read
~~~

**Stack names khác theo JDK/driver/version**, thread state `RUNNABLE` khi ở native socket I/O không chứng minh CPU đang bận chạy Java code. Kết luận phải kết hợp pool metrics, socket tuples và server logs.

### 15.3. `jcmd` và JFR: quan sát socket events có chọn lọc

JDK Flight Recorder (JFR) trong môi trường hỗ trợ có các events như **`jdk.SocketRead`, `jdk.SocketWrite`, `jdk.ThreadPark`** cùng CPU/GC/lock data; danh mục/settings phụ thuộc JDK/version. Có thể dùng read-only:

~~~bash
# Kiểm JFR recordings đang chạy; chỉ xem, không start mới
jcmd <JAVA_PID> JFR.check
~~~

Nếu cần tạo recording mới, phải có approval và dự toán overhead/retention. Ví dụ minh họa lệnh **sẽ tạo file và thay trạng thái recording của JVM**, không chạy tự phát trong production:

~~~text
jcmd <JAVA_PID> JFR.start name=network_diag settings=profile duration=60s filename=/secure/path/network.jfr
~~~

File JFR có thể chứa class/method/host/IP metadata nhạy cảm. Không dump hoặc upload recordings chưa redaction. Socket-read events không tự cho biết **pool lease wait**: cần pool metrics hoặc stack scheduling events để phân biệt.

### 15.4. GC pause và thread starvation có thể làm cả ba deadlines hết

Stop-the-world GC, thread pool saturation và CPU starvation có thể khiến app timers fire trễ hoặc hàng loạt requests dồn lại; pool releases bị ngưng, TCP/read callbacks xử lý muộn. Cần đặt **GC pause/JFR scheduler/thread-pool metrics** bên cạnh acquisition, connect và response latencies. Nếu mọi services cùng spike sau một GC pause, không nên đổ lỗi cho router mà chưa xem host/JVM.

### 15.5. Không chụp heap/thread stacks vô hạn

Lấy thread dumps quá thường xuyên trong incident có thể tạo tải, log volume và rủi ro PII. Heap dump có thể chứa secret tokens, SQL parameters và dữ liệu khách hàng, **không phải phép thử đầu tiên** cho connection timeout. Ưu tiên metrics, vài thread snapshots có mục tiêu, JFR ngắn có approval và request logs đã che dữ liệu nhạy cảm.

## 16. Xây dashboard phân loại timeout theo từng tầng

### 16.1. Bốn nhóm metrics cần ghép theo timestamp

~~~mermaid
flowchart LR
    A["Application<br/>request IDs & deadlines"] --> B["Client pool<br/>active, idle, pending, acquire duration"]
    B --> C["JVM/OS<br/>threads, GC, SYN/ESTABLISHED, retrans"]
    C --> D["Proxy/backend<br/>upstream time, DB queries, HTTP status"]
~~~

Dashboard nên có **pool name/client bean**, workload instance/Pod UID, source node/zone, destination service/IP:port, HTTP route/DB cluster, library version và time window. Không gắn full URL có tokens hoặc request ID làm high-cardinality metric labels.

### 16.2. Pool-related metrics

- Hikari active/idle/total/max/pending, acquisition duration histogram, timeout count và usage/hold duration.
- Apache HttpClient total `leased/available/pending/max` và per-route stats.
- Reactor Netty active/idle/pending/max, pending acquire time/errors (nếu registry hỗ trợ).
- OkHttp dispatcher queued/running calls, new vs reused connects, call duration; không gọi Dispatcher queue là Hikari-like pool borrow.
- JDK HttpClient request/connect errors và app spans; public pool metrics có giới hạn.

### 16.3. Network-related metrics

- TCP `SYN-SENT`, new connection attempts, retransmission/RTO, resets, established sockets.
- DNS lookup errors/latencies, resolved IPv4/IPv6 endpoint chosen.
- TLS handshake errors/latency, proxy certificates/SNI.
- Socket read wait, response headers elapsed, response body bytes/throughput.
- Node conntrack/ephemeral ports/FD, NIC drop/CPU.
- Gateway/mesh upstream pending queues, 502/503/504 và server-side request timings.

### 16.4. Định nghĩa elapsed duration rõ ràng

| Span/timer | Điểm bắt đầu | Điểm kết thúc |
| --- | --- | --- |
| `pool.acquire` | Caller requests lease | Lease granted or acquisition error |
| `dns.resolve` | Resolver lookup begins | Address returned/error |
| `tcp.connect` | New socket connect attempt | Established/refused/timeout |
| `tls.handshake` | TLS setup begins | Handshake verified/error |
| `http.send` | Request writing begins | Relevant write completion |
| `http.wait_headers` | Request dispatched | First response headers |
| `http.read_body` | Response body read begins | Fully consumed/error |
| `pool.hold` | Lease granted | Lease returned/closed |
| `call.total` | Operation begins | Result/error/deadline |

Đây là **đề xuất schema đo**, không phải những metric tự phát sinh mặc định trên mọi library. Nếu wrapper/deadline chồng nhau, không cộng các duration counters mù quáng. Đồng bộ UTC/time zone, clock drift và sampling để ghép logs/traces.

### 16.5. Đừng nhầm no sample với zero

Một pool không có `pending` metrics vì chưa bật instrumentation khác hoàn toàn `pending=0` có sample. Proxy logs sampling/disabled cũng không chứng minh request bypass. Báo `UNKNOWN/NOT_INSTRUMENTED` khi thiếu dữ liệu; không suy root cause từ khoảng trống telemetry.

## 17. OS socket, packet capture và log mạng để bác bỏ giả thuyết

### 17.1. Kiểm đúng network namespace và 5-tuple

Trong Kubernetes, `kubectl exec` vào **đúng Pod/container** hoặc qua debug container có quyền là quan trọng. `ss` ở node có thể thấy socket do NAT/proxy xử lý khác Pod; `ss` ở workstation không đại diện service chạy trong cluster. Bắt đầu từ **source Pod/UID/node, destination FQDN/IP:port, transport, time, request ID**.

~~~bash
# Linux read-only tại đúng máy/netns, nếu có ss và quyền truy cập
ss -s
ss -tani state syn-sent
ss -tani state established
ss -tni dst 10.30.2.40
ip route get 10.30.2.40

# Read-only DNS lookup theo OS, không thay JVM resolver evidence
getent ahosts db.internal.example.test
~~~

**Diễn giải:**

- Nhiều sockets `SYN-SENT` cùng source/dest + TCP retransmission: nghi kết nối mạng/new connect.
- Socket `ESTABLISHED` mà Java thread ở `socketRead`: TCP đã bắt tay, cần xem server/proxy/DB.
- Ít sockets mới, pool `pending` lớn và `active=max`: phù hợp pool acquisition starvation.
- Không thấy socket nào: có thể no lease/no connect, client proxy, JFR/capture sai điểm, hoặc request đã kết thúc; **không là bằng chứng duy nhất**.

### 17.2. Windows PowerShell với JVM chạy trên Windows

~~~powershell
# Read-only; thực hiện trên đúng Windows host chạy JVM
Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric
Resolve-DnsName db.internal.example.test
Test-NetConnection db.internal.example.test -Port 5432 -InformationLevel Detailed
~~~

`Test-NetConnection` chứng minh TCP connect trong **ngữ cảnh Windows host chạy phép thử**, không đo JDBC pool acquisition/read. Thực tế app JVM có thể đang dùng proxy/JDBC driver, route/credentials khác. `SynSent` chỉ là một trạng thái tại đúng thời điểm, cần sampling trong cửa sổ sự cố.

### 17.3. TCP capture khi nghi connect timeout

~~~bash
# Chỉ với owner/permission và interface đúng, giới hạn thời gian/count/snaplen
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 10.30.2.40 and tcp port 5432'

# Khi nghi network ICMP errors / MTU
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  'icmp or icmp6'
~~~

Cần đọc TCP SYN, SYN-ACK, ACK, RST, retransmission timing, TCP window và ICMP errors; xác minh clock. `tcpdump` ở container/VM có thể hiển thị TCP packets lớn do GSO/TSO/GRO, và ở service-mesh proxy có thêm upstream 5-tuple. Chỉ packet capture trên **một phía** không đủ định vị drop; cần cặp source/dest/gateway theo quyền.

### 17.4. Cách ghép capture với một request

~~~text
Request ID req-418
Pool acquire: start 11:40:00.000, success 11:40:00.004
DNS: cached; no lookup in this request
TCP: reused; no SYN expected
Write: 11:40:00.007
Read: blocks until 11:40:05.007; read timeout
Backend: receives req-418 at 11:40:00.014, DB lock wait 6 s
TCP capture: established, no significant retransmission
~~~

Từ bằng chứng này, **backend/DB lock wait** giải thích read timeout tốt hơn packet loss. Không có SYN là **bình thường với reuse**. Nếu app/driver không truyền request ID xuống DB, dùng connection/session ID, query hash, time window và source tuple nhưng ghi rõ mức tin cậy.

### 17.5. Một request có thể đi qua proxy và NAT nhiều lần

~~~text
Java app request
  -> Java pool lease
  -> local sidecar proxy
  -> NAT gateway / load balancer
  -> destination proxy
  -> database or HTTP backend
~~~

Client `Read timed out` có thể do Envoy upstream timeout, server chậm, TCP loss hoặc stale proxy connection. So downstream/upstream proxy logs với `request ID`, source/target identity, TLS SNI/Host, retry attempt, backend Pod UID và TCP tuple. Không ghép TCP sequence numbers xuyên **full TCP proxy** như thể cùng socket.

### 17.6. Hiệu năng và bảo mật capture

Không bắt full packets trên production lâu phút/giờ nếu chưa phê duyệt. Giới hạn BPF filter/snaplen/count; nếu TLS payload bị mã hóa, dùng metadata/headers ở ứng dụng đã được cho phép thay vì xuất key. Báo capture drop counters, offload, sampling, clock drift và dữ liệu bị redacted. Socket/DB logs có thể chứa credentials, SQL literals, tokens và dữ liệu cá nhân.

## 18. Ghép nhật ký và tracing để chỉ rõ điểm hết hạn

### 18.1. Ghi stage cùng request ID

Schema log/tracing thực dụng:

~~~text
trace_id / request_id:
client library + JDK/driver version:
client bean/pool name and source Pod/host/zone:
destination URI host, actual IP:port and proxy context:
attempt index, HTTP protocol version, new/reused connection:
poolAcquireStart, poolAcquireDone or timeout:
dnsStart/dnsEnd if performed:
connectStart/connectEnd/error if new:
tlsStart/tlsEnd/error if new:
requestWriteEnd:
responseHeadersAt, responseBodyDone or read gap:
connectionReleased/closed and result:
root exception class, nested causes and exact config units:
~~~

Không phải mọi client có callback cho mọi event; đánh dấu **NOT_OBSERVED/REUSED/NOT_AVAILABLE** thay vì ghi 0 ms giả. Với HTTP/2, trace thêm stream ID nếu thực hiện được an toàn; đừng gắn raw headers/tokens vào logs.

### 18.2. Bộ nhận diện lần gọi khác kết nối vật lý

Một TCP socket có thể được tái dùng qua hàng nghìn HTTP requests. Một request có thể retry trên nhiều sockets. Với HTTP/2, nhiều request IDs chia sẻ cùng TCP 5-tuple. Sử dụng **request ID + connection ID + attempt index + timestamps** khi có; không suy một TCP SYN tương ứng đúng một API request.

### 18.3. Ví dụ phân tách time budget

~~~text
Operation: POST /checkout, total SLA=2,000ms
pool.wait=1,200ms
dns=0ms (connection not created yet)
tcp.connect=20ms
tls=45ms
request.write=5ms
server/response.wait=900ms
Result: client deadline after 2,000ms
~~~

Giá trị là ví dụ; tổng rời rạc có thể lớn hơn deadline do measurement overlap, retries, asynchronous spans. Nếu pool wait đã tiêu 1,2/2 giây, chỉ tăng socket read timeout là vô nghĩa. Cần khống chế concurrency, pool holders và deadline allocation.

### 18.4. Tracing bị sampling có thể che đúng request lỗi

Một trace được sampling 1% và lỗi hiếm 0,5% có thể không xuất hiện trong một phút. **Không có trace** không là bằng chứng request không đến proxy/backend. Khi điều tra, có thể tạm tăng sampling **cho route/instance/time window hẹp** theo quyền, tránh bật debug logs toàn fleet và leak PII.

### 18.5. Health-check success không chứng minh app pool đủ tải

Một health endpoint nhỏ có thể không mượn JDBC/HTTP connection, có traffic thấp và nhận response trong 3 ms, trong khi /checkout đồng thời 500 requests cần hai pools. Khi test, phải dùng **cùng request path/HTTP method, source identity, auth, response size và pool bean**. Không dùng `curl /health` từ laptop để phủ định acquisition timeout trong Kubernetes Pod.

## 19. Quy trình quyết định: acquisition, connect hay read?

~~~mermaid
flowchart TD
    A["Java timeout from service call"] --> B["Identify library, root cause, request ID, configured budgets"]
    B --> C{"Waiting for connection lease?"}
    C -->|Yes| D["Pool active/idle/pending, per-route quota, holder age"]
    D --> E{"Physical connection creation errors?"}
    E -->|Yes| F["DNS/TCP/TLS/DB admission and network path"]
    E -->|No| G["Slow holders, leak, transaction scope, burst"]
    C -->|No| H{"New TCP socket connect attempted?"}
    H -->|Yes and times out| I["DNS result, SYN/SYN-ACK, routing/policy"]
    H -->|No or connect succeeded| J{"Request sent, response bytes pending?"}
    J -->|Yes| K["Server processing, TLS/read, packet loss, proxy queue"]
    J -->|No| L["Overall deadline, dispatcher/event-loop, cancellation"]
    F --> M["H1/H2 tests, approve narrow fix, retest"]
    G --> M
    I --> M
    K --> M
    L --> M
~~~

**Điểm quan trọng:** một caller Hikari báo acquisition timeout trong khi pool **đang cố tạo physical connection** không bị ép chọn “chỉ pool” hoặc “chỉ network”. Báo **immediate failure stage** và **underlying causal stage** riêng.

### 19.1. Kiểm nhận định acquisition trong 60 giây đầu

1. Lấy exact exception + nested cause; library version và config.
2. Lấy snapshot và time-series `active/idle/pending/max` đúng pool name.
3. Tìm thread stacks ở `ConcurrentBag.borrow` hoặc connection-manager `lease`.
4. Kiểm connection usage/hold durations, long SQL/HTTP streams.
5. Kiểm physical connection creation errors; nếu có, chuyển sang DNS/TCP/TLS.
6. Không restart service để “giải phóng pool” trước khi bảo toàn evidence, trừ tình trạng khẩn cấp đã được owner quyết định.

### 19.2. Kiểm nhận định connect

1. Có actual remote IP:port sau DNS?
2. Có new TCP connection attempt tại đúng thời điểm?
3. TCP `SYN-SENT` và SYN retrans có không?
4. RST/refused hay timeout/no SYN-ACK?
5. Route/cloud NACL/SG/firewall/proxy listener và server TCP backlog có thay không?
6. Nếu TCP established, không gọi sự kiện sau đó là connect timeout chỉ vì request chưa thành công.

### 19.3. Kiểm nhận định read/response

1. Connection reused hay new? request write xong chưa?
2. Response headers đã đến chưa, body đang streaming hay chưa?
3. Thread/JFR có socket read wait không, TCP retrans/zero-window?
4. Server/backend có nhận request và đang chờ lock/DB/API không?
5. Proxy có upstream timeout/retry/queue, client cancellation hoặc stale pooled socket?
6. Read timeout là **inactivity**, **response**, hay **overall deadline** đúng library?

## 20. Ma trận triệu chứng → kết luận có điều kiện

| Triệu chứng hoặc dữ liệu | Ưu tiên kiểm | Phép thử phân biệt | Chưa được kết luận |
| --- | --- | --- | --- |
| Hikari `active=max, idle=0, pending↑` | JDBC holders/pool exhaustion | Query/transaction hold time, creation logs | Network luôn chậm |
| Hikari `total<max` + connect errors | Physical DB creation failure | Driver connect timeout, SYN, DB listener | Chỉ cần tăng pool |
| Hikari pending↑, DB lock wait↑ | SQL wait giữ leases | DB sessions, transaction owner | JDBC driver bị lỗi |
| Apache total available còn nhưng route A pending↑ | Per-route cap | `getStats(route)` vs total | MaxTotal thiếu |
| HTTP response body không close | Leased connection leak | Holder stack, close lifecycle | NAT port full |
| Reactor Netty pending acquire errors | ConnectionProvider queue | active/idle/pending, connection create errors | Read timeout |
| Netty `ConnectTimeoutException` + SYN retries | TCP connect/path | Route/firewall/SYN-ACK, selected IP | Pool wait |
| ReadTimeoutException + backend DB lock | Server processing | Request ID, server wait, TCP retrans | Packet loss |
| Read timeout + retrans spikes | Network/return path | Two-sided capture, TCP window/RTO | Backend healthy |
| Overall `HttpTimeoutException` + 90% time pool wait | Budget consumed early | Stage spans, pool metrics | TCP connect chậm |
| JDK HttpConnectTimeoutException | New connect failure | Connection reuse/new, DNS/IP, SYN | JDK has pool lease timeout |
| OkHttp async queuedCalls↑ | Dispatcher queue | running/queued, EventListener callStart/connectionAcquired | Apache pool exhaustion |
| HTTP/2 many streams but one socket | Multiplex/flow control | server max streams, stream queue, per-RPC deadlines | TCP ports thiếu |
| One JVM has `EADDRNOTAVAIL` | Local socket source port exhaustion | Ephemeral range, syscalls, no SYN | Hikari pool full |
| SSLHandshakeException explicit cert mismatch | TLS trust/identity | SNI/CA/cert chain, TLS alert | TCP SYN failed |
| TCP RST on reused idle socket | Stale pool/peer idle timeout | Idle duration, RST source, fresh connection | DNS failed |
| HTTP 503 from Envoy proxy | Proxy/backend/route | Upstream flags, endpoint health, request ID | Client acquisition timeout |
| All timeouts spike with GC pause | JVM scheduler/GC | JFR/GC pauses, thread pool lag | Network outage |
| Only after autoscale replicas grow | Fleet total connections/pool sizing | replicas × pool max, DB cap, pending | Larger pools always help |
| Error text “timed out” only | Insufficient evidence | Full root cause/stack + stage metrics | Any specific layer |

Ma trận là **bộ câu hỏi**, không thay cho bằng chứng. Đặc biệt khi một wrapper ghi `TimeoutException`, phải xác định **ai đã đặt timer** và **timer bắt đầu tại pha nào**.

## 21. Mười ca sự cố Java: root cause không luôn là timeout được báo

### Ca A — Hikari pool timeout do SQL lock giữ mọi connection

**Triệu chứng:** sau deploy mới, 20% `GET /orders` trả HTTP 503 kèm `HikariPool-1 - Connection is not available, request timed out after 30000ms`. Đội ứng dụng nghĩ DB server không reachable.

**Bằng chứng:** Hikari `max=20, active=20, idle=0, pending=80`. Pool creation errors bằng 0; DB TCP sockets đều `ESTABLISHED`. PostgreSQL sessions đang đợi lock của một transaction chạy 90 s; Hikari usage duration tăng mạnh từ 50 ms lên 60–90 s. Client Hikari threads ở `ConcurrentBag.borrow`, holders ở driver `PGStream.receiveChar`. DB có query lock wait, TCP retrans thấp.

**Suy luận:** lỗi người gọi là **JDBC acquisition timeout**, nguyên nhân gốc là **long transaction/DB lock**, không phải TCP connect. Kiểm transaction owner, query plan/lock và semantics business; sửa transaction/query/lock theo owner, thêm cancellation/timeout hợp lý và đảm bảo close connection. Tăng pool có thể tạo thêm 80 queries đợi lock. **Phép bác bỏ:** nếu DB không có waits và Hikari creation failures tăng do network, phải đổi giả thuyết.

### Ca B — Hikari báo hết pool vì không tạo được TCP DB connections

**Triệu chứng:** sau khi DB failover, app khởi động, pool chỉ có 2 connections cũ và Hikari callers hết acquisition budget; operator đề xuất maxPool 100.

**Bằng chứng:** Hikari `max=20, total=2, idle=0`, logs physical creation failures chứa `java.net.ConnectException: Connection timed out` tới new DB IP; source host phát SYN đến `10.30.2.41:5432` nhưng không thấy SYN-ACK. DB mới nằm trong subnet với ACL khác; pool creation retry không tăng được total.

**Suy luận:** **caller dừng ở pool acquisition**, root cause có thể **TCP connectivity tới physical DB endpoint**. Chốt actual DNS A/AAAA, new IP, route, security controls và DB listener. Sửa đúng network/DB path có approval; tăng pool max không làm SYN được trả lời. **Phép bác bỏ:** source không phát SYN vì local ephemeral ports/full FD sẽ chuyển trọng tâm sang local resource.

### Ca C — Apache HTTP per-route cap bị chạm dù total còn dư

**Triệu chứng:** outbound REST calls đến `payments` thỉnh thoảng báo `ConnectionPoolTimeoutException`, còn API khác bình thường.

**Bằng chứng:** Apache HttpClient 4.x `maxTotal=100`, `defaultMaxPerRoute=10`. Route payments `leased=10, available=0, pending=35`; total `leased=16, max=100`. TCP connect successes ổn, backend p95 900 ms nên 10 leases bị giữ lâu.

**Suy luận:** **per-route pool acquisition** là ranh giới, không phải network connect. Đo body close, request duration/concurrency và route-specific stats; điều chỉnh pool/concurrency hoặc backend latency theo capacity/approval, không chỉ tăng `maxTotal`. **Phép bác bỏ:** nếu route không pending mà SYN errors tăng, kiểm network.

### Ca D — HTTP response body không được đóng, connections mãi leased

**Triệu chứng:** sau deploy client library refactor, app gọi API tốt vài phút rồi toàn bộ calls mới timeout chờ pool.

**Bằng chứng:** Thread dumps cho thấy callers giữ `CloseableHttpResponse` hoặc OkHttp `ResponseBody` mà không close trên nhánh exception/streaming. Apache route `leased=max`, pending tăng, server access logs vẫn trả 200. Chỉ một phần body được đọc; socket không được reuse và pool slots bị giữ.

**Suy luận:** **resource lifecycle leak**, không phải DNS hay NAT. Sửa `try-with-resources`, bảo đảm consume/close response ở mọi code path, thêm bounded body and usage duration monitoring. **Phép bác bỏ:** nếu response tất cả được close nhưng read stall ở server, cần điều tra backend/proxy.

### Ca E — Reactor Netty pending acquire timeout khi tải tăng

**Triệu chứng:** Spring WebClient phát hàng trăm requests/s; `Pool#acquire` pending timeout xuất hiện sau HPA scale, Netty `CONNECT_TIMEOUT_MILLIS` là 2 s nhưng mỗi lỗi xảy ra khoảng 800 ms.

**Bằng chứng:** ConnectionProvider `maxConnections=50, active=50, idle=0, pending=200`; `pendingAcquireTimeout=800ms`. Có rất ít new TCP connection attempts do pool đầy. WebClient response time tăng vì downstream API chậm; CPU ứng dụng chưa quá tải.

**Suy luận:** **pending pool acquisition 800 ms** (hoặc queue saturation), không phải Netty TCP connect timeout 2 s. Kiểm downstream latency, in-flight budget, backpressure, per-host routing, connection release. Giảm fan-out/timeout budget hợp lý và canary capacity thay vì tăng socket connect timeout. **Phép bác bỏ:** khi pending thấp nhưng `ConnectTimeoutException` tăng, chuyển sang network.

### Ca F — OkHttp async Dispatcher queue làm overall call timeout

**Triệu chứng:** `OkHttpClient.callTimeout=3s`, `connectTimeout=2s`, requests fail trước khi socket được tạo; engineer gọi nhầm “pool exhausted”.

**Bằng chứng:** Async Dispatcher `queuedCallsCount=450` và `runningCallsCount` ở cap; EventListener ghi `callStart` nhưng chưa có `connectionAcquired` hoặc `connectStart` cho failed calls. `callTimeout` có thể hết trong lúc đợi scheduling; các TCP connections đang hoạt động không thấy retrans spikes.

**Suy luận:** **Dispatcher scheduling/concurrency và overall deadline**, không phải một Apache-style pool lease timeout và không có bằng chứng TCP connect lỗi. Kiểm request rate, async maxRequests/maxRequestsPerHost, server latency và callback processing. Synchronous `execute()` semantics khác; không áp đơn giản cùng queue reasoning. **Phép bác bỏ:** nếu call bắt đầu connect rồi có SYN retrans trước expiry, xem thêm network.

### Ca G — TCP SYN timeout thật do route/ACL mới

**Triệu chứng:** một Java client lần đầu gọi HTTPS tới new private API IP trả `Connect timed out`; retries thất bại nhưng Hikari/HTTP pool pending thấp.

**Bằng chứng:** DNS resolve đúng `10.30.2.40`, source `ss` thấy `SYN-SENT`, `tcpdump` ghi ba SYN mà không có SYN-ACK. Remote subnet firewall/NACL flow log có deny theo source Pod/node IP. Không có HTTP request ID trong server access log vì request chưa gửi.

**Suy luận:** **TCP establishment path** bị chặn; tăng readTimeout, Hikari connectionTimeout hoặc HTTP pool max vô nghĩa. Kiểm route, source SNAT, effective SG/NACL/CNI/firewall và server listen, sửa policy hẹp theo owner. **Phép bác bỏ:** nếu thấy SYN-ACK tới source và handshake complete, kiểm TLS/HTTP sau connect.

### Ca H — Java read timeout vì DB query chậm, không mất packet

**Triệu chứng:** `SocketTimeoutException: Read timed out` từ PostgreSQL JDBC khi `executeQuery`, API đồng thời làm Hikari acquisition pending tăng.

**Bằng chứng:** connection được cấp trong 1 ms, TCP established, query được DB nhận; DB `pg_stat_activity` cho thấy waiting on lock/I/O trong 20 s. Client `socketTimeout` đặt 10 s, tcpdump hầu như không có retrans; DB chưa gửi result bytes. Timeout làm transaction fail và pool usage kéo dài.

**Suy luận:** **DB response/read wait** do backend processing, kéo theo pool occupancy, không phải DNS/route. Phân tích query/index/lock/I/O/transaction và cleanup; tăng socketTimeout chỉ che query chậm. **Phép bác bỏ:** nếu backend đã gửi response đúng giờ nhưng client không thấy TCP data và retrans tăng, cần điều tra network path.

### Ca I — Idle pooled connection stale sau firewall/NAT timeout

**Triệu chứng:** request đầu sau 15 phút idle thỉnh thoảng lỗi `Connection reset` hoặc read timeout; request retry trên new socket trả 200.

**Bằng chứng:** pool giữ HTTP/1.1 keep-alive lâu hơn idle timeout của middlebox; socket client còn `ESTABLISHED` trước reuse, remote proxy/firewall đã dọn state. Capture thấy RST hoặc first packet không tới remote; new TCP handshake thành công, server latency bình thường.

**Suy luận:** **stale connection lifecycle**, không phải HTTP pool exhaustion hay connect timeout của request reused. So timeout ở client pool, NAT/LB/proxy/server, validation/retry/idempotency và connection max idle. Đừng thiết lập keepalive heartbeat quá dày giữ vô hạn connections. **Phép bác bỏ:** nếu lỗi xảy ra ngay cả trên fresh connections và SYN retrans, phải chuyển sang TCP path.

### Ca J — Total deadline sau GC pause, TLS/HTTP2 không có lỗi mạng

**Triệu chứng:** JDK HttpClient báo `HttpTimeoutException`, gRPC báo `DEADLINE_EXCEEDED` cùng lúc trên một Java Pod; operator nghĩ downstream API mạng chập chờn.

**Bằng chứng:** JVM GC stop-the-world pause 1,5 s trong call deadline 2 s, thread pool queue tăng; JFR socket read/write không có thời gian I/O bất thường, TCP retrans thấp, backend đã xử lý nhanh. Request-level deadlines và callback scheduling chạm budget, một số operations reuse HTTP/2 socket nên không có new TCP SYN.

**Suy luận:** **JVM pause/scheduler + tổng ngân sách**, không thể gọi là TCP connect/read outage chỉ từ exception. Tối ưu GC/memory/allocation/thread concurrency có kế hoạch, đo lại JFR/latency/client stage spans. Kiểm TLS handshake/cert path riêng nếu có `SSLHandshakeException`, không trộn các loại lỗi.

### 21.1. Ghép các ca thay vì sửa theo tên error cuối cùng

Ca H có thể gây Ca A: slow DB reads giữ Hikari leases rồi callers khác pool timeout. Ca F có thể đi cùng Ca E khi retry storm. Một incident report nên có **giai đoạn hết hạn tại caller**, **nguyên nhân giữ/không tạo connection**, và **bằng chứng bác bỏ các giả thuyết cạnh tranh**. Nếu chưa có logs/metrics, ghi `UNKNOWN` thay vì gán một root cause.

## 22. Mười bài tập thực hành có hướng giải

### Bài 1 — Phân loại ba thông báo

~~~text
A: HikariPool - Connection is not available, request timed out after 1500ms
B: java.net.SocketTimeoutException: Connect timed out
C: java.net.SocketTimeoutException: Read timed out
~~~

**Hỏi:** kết luận ngay điều gì ở mỗi dòng? Cần dữ liệu gì để xác minh nguyên nhân?

**Đáp án:** A là **pool acquisition deadline** tại caller, cần `active/idle/pending`, holders và nested physical connection creation errors. B là **TCP connect-stage deadline**, cần DNS actual IP, SYN/SYN-ACK và route/ACL. C là **socket read inactivity**, cần request sent/response phase, server query/logs, TCP retrans/window. Cả ba không tự chứng minh cùng một network outage.

### Bài 2 — Ước lượng concurrency theo Little's law

Một ứng dụng xử lý trung bình **120 operations/s**; mỗi operation cần giữ một JDBC lease trung bình **200 ms**. Giả định hệ thống ổn định và không có fanout/retries, ước lượng active leases toàn deployment.

**Giải:**

\[
L \approx \lambda W = 120\times0.2=24
\]

Khoảng **24 JDBC leases trung bình toàn fleet**. Nếu có 3 Pods chia đều, trung bình 8 active/Pod. Đây **không phải đề xuất đặt poolMax=8**: p95/p99 hold time, burst/HPA skew, lock waits, transactions khác và DB connection cap cần headroom. Nếu cùng 120 ops/s mà hold time tăng 2 giây, active demand theo mô hình là **240**; sửa SQL latency/hold time có thể hiệu quả hơn chỉ tăng pool.

### Bài 3 — Hikari timeout với total nhỏ hơn max

~~~text
Hikari max=20, total=3, active=3, idle=0, pending=16
Physical connection creation:
  java.net.ConnectException: Connection timed out
Target 10.30.2.40:5432, SYN retries, no SYN-ACK
~~~

**Đáp án:** immediate failure là acquisition timeout, nhưng **pool tạo physical DB connections không thành vì TCP connect timeout** là giả thuyết mạnh. Kiểm route, NACL/SG/firewall, DB listener, source address và DB failover. Tăng maximumPoolSize không giúp khi SYN-ACK không về.

### Bài 4 — Apache per-route cap

~~~text
Apache HttpClient 4.x maxTotal=80
defaultMaxPerRoute=10
Route /payments: leased=10, pending=25
Total: leased=15, available=8, max=80
~~~

**Đáp án:** `/payments` bị **per-route acquisition limit** dù tổng pool còn capacity. Đọc `getStats(route)` và per-route config, thời gian giữ connection, close response, downstream latency. Không kết luận chỉ cần tăng `maxTotal` lên 200. Theo dõi retry attempts và concurrency.

### Bài 5 — Read timeout và total body time khác nhau

Read inactivity timeout **2 giây**. Server gửi một chunk mỗi **1,5 giây**, tổng 20 chunks. Hỏi: có chắc timeout ở 2 giây kể từ request không?

**Đáp án:** **không**, nếu API thực là **per-blocking-read/inactivity** timeout và cứ có dữ liệu trước 2 giây, body có thể kéo dài hơn 30 giây mà không chạm read timeout. Nếu có **overall call deadline 10 giây**, lời gọi vẫn có thể hết lúc 10 giây. Phải kiểm semantics chính xác của `Socket.setSoTimeout`/client implementation, không nhầm read gap với tổng response duration.

### Bài 6 — Phân bổ deadline và phép cộng sai scope

~~~text
Overall SLA: 2.0 seconds
Pool wait: 1.40 seconds
New TCP connect: 0.15 seconds
TLS: 0.10 seconds
Server response wait: 0.60 seconds
~~~

**Hỏi:** vì sao call hết overall deadline khi các sub-timeouts đều chưa đạt?

**Giải:** tổng logical elapsed xấp xỉ \(1.40+0.15+0.10+0.60=2.25\) s, vượt 2.0 s (giả sử các giai đoạn nối tiếp theo mô hình). Overall timer có thể fire trước khi response đến dù không pha nào chạm timeout riêng. Điều tra **pool wait 1.40 s chiếm 70% SLA**, đừng chỉ tăng TCP connect. Cần xem actual overlaps/SDK behavior trước khi dùng tổng này cho RCA.

### Bài 7 — OkHttp không có `connectStart` nhưng HTTP 200

~~~text
OkHttp EventListener:
callStart
connectionAcquired
requestHeadersStart
responseHeadersEnd
responseBodyEnd
connectionReleased
callEnd
(no dnsStart, no connectStart, no secureConnectStart)
~~~

**Đáp án:** phù hợp **connection reuse**, không phải DNS/TCP connect bị bỏ qua do lỗi. Nếu request hoàn tất, không có bằng chứng acquisition failure. Phải đo `connectionAcquired` latency và Dispatcher queue nếu một request khác timeout; không suy “không có SYN” là network bug.

### Bài 8 — Reactor Netty pending acquire và response

~~~text
ConnectionProvider max=50, active=50, idle=0, pending=150
pendingAcquireTimeout=800ms
CONNECT_TIMEOUT_MILLIS=2000ms
responseTimeout=5s
Exception: pending acquire timed out at 0.8s
~~~

**Đáp án:** lỗi caller là **chờ pool 800 ms**, chưa chứng minh TCP connect fail hoặc read timeout 5 s. Đọc active hold duration, response body completion, rate/burst, per-host scope và connection creation errors. Không sửa `responseTimeout` để chữa pending acquire mà chưa có bằng chứng.

### Bài 9 — Thread dump: chờ đâu?

~~~text
Thread A: com.zaxxer.hikari.util.ConcurrentBag.borrow
Thread B: sun.nio.ch.NioSocketImpl.timedFinishConnect
Thread C: org.postgresql.core.PGStream.receiveChar
Thread D: java.util.concurrent.CompletableFuture.get
~~~

**Đáp án:** A nghi **JDBC pool lease wait**; B nghi **TCP socket connect**; C nghi **DB protocol read** (có thể DB chưa gửi vì query chậm); D **chưa đủ biết future đang làm gì**. Cần full stack/context, pool metrics, actual sockets, DB wait, future stage trace. `RUNNABLE` ở native I/O không đồng nghĩa CPU Java bận.

### Bài 10 — Tạo playbook cho sự cố có ba loại timeout

Ticket: “Sau rollout và tăng tải, 15% requests `/checkout` timeout. JVM dùng HikariCP, WebClient Reactor Netty và HTTP/2 gateway. Có proxy sidecar và PostgreSQL; timeout xảy ra trên 3/12 Pods. Không được đổi config production trước khi có RCA.”

**Hướng giải gồm ít nhất 14 bước:**

1. Ghi request ID, UTC time, source Pod UID/node/version và lỗi nguyên văn/nested cause.
2. Xác định **lib/driver version** và effective timeout configs (đơn vị, scope).
3. Vẽ timeline request: Hikari acquire, SQL, WebClient pending acquire, TCP connect, TLS, response.
4. Đọc Hikari `active/idle/pending/max`, acquire duration/errors trên **3 Pods lỗi và 9 Pods khỏe**.
5. Đọc SQL query/transaction hold duration, DB sessions/wait events và cleanup/cancellation.
6. Đọc Reactor ConnectionProvider `active/idle/pending/max`, pending acquire errors và request attempt rate.
7. Đọc WebClient responseTimeout, Netty connect timeout và Reactor operator/overall deadlines.
8. Đọc JFR/GC pause, thread pools/event loop lag và vài thread dumps đủ scope.
9. Kiểm source resolver/selected A/AAAA, proxy peer, destination IP/port.
10. Đọc `ss` SYN-SENT/ESTABLISHED theo đúng Pod/network namespace, TCP retrans nếu cần.
11. Nếu nghi connect, lấy source/target packet capture giới hạn và route/firewall/NAT/mesh.
12. Nếu nghi read, ghép gateway upstream spans với backend/DB logs, HTTP/2 stream timing và connection reuse.
13. Phân biệt mỗi error A: pool lease, B: TCP connect, C: read/overall; tìm **tầng đầu tiên** làm chậm các tầng sau.
14. Đặt H1/H2 có dấu hiệu bác bỏ, nêu data gaps và quyền không có.
15. Chọn một remediation có owner/approval, canary trên 1–2 Pods, rollback plan.
16. Hậu kiểm cùng request path, tải, Pod versions, 5xx, acquisition latency, TCP success, backend latency và resource pressure.

**Không đạt** nếu kết luận “tăng mọi timeout, tăng pool, restart DB” chỉ vì các logs cùng chứa chữ timeout.

### 22.1. Cách tự đánh giá bài thực hành

Một câu trả lời tốt phải có **stage, timer owner, source/target và bằng chứng**. Phân biệt immediate symptom với root cause, ghi negative evidence có giới hạn, không coi thiếu logs là zero. Một bảng pool `pending=0` sau sự cố chưa bác bỏ peak 500 waiters trước đó; cần time-series tại thời điểm lỗi.

## 23. Remediation: chỉ thay timer/pool khi biết thành phần gây nghẽn

### 23.1. Bảng hành động sau khi có bằng chứng

| Ranh giới hỏng đã xác minh | Hướng thay đổi nên cân nhắc | Điều không nên làm |
| --- | --- | --- |
| JDBC acquisition do connection leak | `try-with-resources`, transaction cleanup, code review | Chỉ tăng Hikari `maximumPoolSize` |
| JDBC acquisition do slow SQL/locks | Query/index/lock plan, transaction scope, bounded cancellation | Chỉ nâng Hikari `connectionTimeout` |
| Pool không tạo được DB physical connections | DNS/route/SG/DB listener/auth/cert, driver connect settings | Chỉ thêm pool slots |
| Apache HTTP per-route cap | Điều chỉnh per-route concurrency/limits + response cleanup | Chỉ tăng `maxTotal` |
| Reactor Netty pending acquire queue | Backpressure, concurrency cap, caller/response lifecycle, targeted pool sizing | Tăng `responseTimeout` |
| OkHttp Dispatcher async queue | Bounded async concurrency, slow server/callback investigation | Gọi nhầm “TCP pool timeout” |
| TCP connect timeout có SYN retries | Route/ACL/firewall, proxy/backend listener/backlog, IP family | Tăng socket read timeout |
| TLS cert/SNI/mTLS failure | Certificate chain/SNI/trust/identity, clock and proxy config | Tắt hostname verification |
| Established socket read timeout do backend slow | Backend DB/lock/CPU, proxy queue, I/O | Chỉ mở firewall hoặc tăng connect |
| Read timeout do packet loss/zero window | Two-sided capture, network QoS/MTU/NAT, server TCP window | Tăng pool max để che loss |
| Stale pooled socket/idle timeout | Pool max idle/validation, managed reconnect, retry policy | Heartbeat không giới hạn |
| HTTP/2 stream deadlines/flow control | Stream concurrency/window, app backpressure, gRPC deadline | Tăng số TCP connections vô điều kiện |
| JVM GC/event-loop starvation | Memory/GC, blocking call isolation, scheduler/pool sizing | Restart JVM liên tục khi chưa có evidence |
| Overall deadline quá ngắn so với budget cần | Deadline allocations và queue budget theo SLA | Tăng mọi sub-timeout vượt SLA |

### 23.2. Pool sizing không thể tách khỏi backend capacity

Một ước lượng ban đầu có thể dùng **Little’s law**:

\[
L \approx \lambda\,W
\]

Trong đó \(\lambda\) là số operations dùng connection mỗi giây, \(W\) là trung bình thời gian giữ connection (giây) và \(L\) là số leases đồng thời trung bình. Đây là **average**, không phải peak guarantee. Tính thêm **burst, retry amplification, p95/p99 hold times, fleet replicas, DB max_connections, locks/CPU, proxy routing**.

Ví dụ 5 Java Pods mỗi Pod `maximumPoolSize=20` tạo tối đa khoảng **100 connections** ở trạng thái sử dụng pool tối đa (chưa cộng apps khác). DB chỉ đáp ứng tốt khoảng 50 concurrent queries có thể bị **tăng queue contention** nếu cho đủ 100 queries đồng thời. Ưu tiên tìm vì sao hold time tăng hoặc connection không trả đúng lúc.

### 23.3. Timeout budget phải phù hợp end-to-end SLA

Một request user có deadline 3 giây có thể cần:

~~~text
Overall user response budget: 3000 ms

Illustrative sub-budgets:
  queue / pool acquisition <= 300 ms
  DNS + TCP connect <= 400 ms for a new socket
  TLS <= 300 ms for a new handshake
  backend response first byte <= 1200 ms
  body/serialization/return <= 600 ms
  reserved slack for retries, scheduling and overhead
~~~

Các con số **chỉ minh họa**, không phải cấu hình khuyến nghị chung. Tất cả timers không nhất thiết cộng trực tiếp vì connection reuse, overlap, call-level cancellation và retries. Cần quyết định **priority, fallback, idempotency, overall deadline + per-stage limits** và hành vi trả resources khi call đã hết hạn.

### 23.4. Cancel và close phải nằm trong luồng lỗi

Đặc biệt với JDBC, luôn đóng `Connection`/`Statement`/`ResultSet` bằng `try-with-resources` hoặc framework transaction scope; với Apache/OkHttp phải đóng/consume response body; với Reactor Netty kiểm cancellation/response consumption theo reactive lifecycle. Khi request client đã timeout, server task hoặc DB query có thể vẫn tiếp tục; cần kiểm interruption/statement cancellation/transaction rollback và connection release.

Không dùng `System.gc()` làm cách “thu hồi connection leak”: các resource phải được đóng có cấu trúc, GC không đảm bảo đóng sockets đúng thời điểm.

### 23.5. Retry budget và backpressure

Timeout thường kích hoạt retry; nếu không có jitter/backoff và concurrency cap, nhiều attempts sẽ **giữ pool slots, mở TCP sockets và tăng backend load**. Thiết kế retries chỉ cho **operation an toàn/idempotent** hoặc có idempotency keys/contract, không retry POST thanh toán mù quáng. Theo dõi **attempts per user request** và load amplification trước/sau.

### 23.6. Load test an toàn, có quyền và cùng source identity

Đừng load-test production DB/SaaS không có phê duyệt. Dùng test endpoint và quota được phép, kiểm:
- Pool acquisition latency và timeout ratio theo concurrency;
- Active/idle/pending và usage duration theo pool/route;
- TCP new connection success, selected A/AAAA, proxy path;
- Backend DB query/lock/CPU, HTTP p95/p99;
- GC pause/event-loop lag và FD/conntrack;
- Failure recovery khi load giảm và idle sockets bị recycle;
- Replicas/zone skew khi autoscaling.

Đặt stop conditions cho 5xx, DB health, CPU/IO, pending queue và business impact; bảo toàn log/metrics time window.

### 23.7. Những thao tác không dùng như phép thử đầu tiên

~~~text
Do not do without diagnosis and approved change plan:
- Increase Hikari max pool on every replica to an arbitrary number
- Increase acquisition, connect and read timeout to 120 seconds globally
- Restart all Java Pods or database to clear symptoms
- Kill database sessions without identifying transaction owner
- Disable TLS or hostname verification to bypass handshake failures
- Flush conntrack/NAT states, disable firewall/NetworkPolicy
- Enable full-wire payload capture or verbose DB/HTTP logging fleet-wide
- Retry all non-idempotent payment requests without safeguards
- Turn off JFR/GC controls or force full heap dump without security approval
~~~

Restart có thể làm lỗi biến mất tạm thời do **pool reset, DNS cache reset, idle connection cleanup, DB failover hoặc route change** cùng lúc. Nếu khôi phục khẩn cấp cần restart, ghi **evidence trước và sau**, các biến bị ảnh hưởng và mức độ root cause chưa xác minh.

### 23.8. Canaries và rollback

Một remediation đúng nên áp **một nhóm biến** ở một instance/pod hoặc route: ví dụ sửa `try-with-resources` trên một client library, hoặc thay `maxPerRoute` với concurrency target rõ. Đo pool pending, acquire p95, network read/connect timeout, HTTP status, server DB load và p99 latency dưới **cùng tải**. Nếu lỗi tái hiện không đều, chọn đủ sample, không chỉ một request thành công.

## 24. Mẫu báo cáo incident/RCA Java connection timeout

### 24.1. Phiếu thu thập có cấu trúc

~~~text
Incident ID / severity / owner / UTC time window:
User-visible symptom, request path/method, response/error:
Service, release version, source Pod/VM UID/node/zone:
JDK version, Java client/JDBC driver/framework versions:
Library and effective timeout settings with units:
  pool acquisition / pendingAcquireTimeout:
  new TCP connect:
  TLS handshake:
  socket read / response timeout:
  total call deadline / gRPC deadline:
  DB statement / network timeout:
Pool name/client bean and target route/host:
Connection reuse yes/no/unknown, HTTP1/HTTP2/gRPC/JDBC:
Request ID, trace ID, attempt index, source/dest identity:
DNS hostname, actual A/AAAA/remote IP:port, proxy path:
Timeline:
  request start, pool request, acquisition done/error:
  DNS start/end or cached:
  TCP connect start/end/err or reused:
  TLS start/end/error or reused:
  request write completion:
  response headers/body timing and release:
Exact exception and complete nested Caused by chain:
Stack frames showing pool wait/connect/read/lock:
Pool max/total/active/idle/pending at error time:
Pool acquisition/usage/creation latency and timeout count:
Per-route leased/available/pending for HTTP pool if applicable:
JVM thread pool/event-loop/GC pauses/JFR socket events:
Linux/Windows socket states, ephemeral/FD/conntrack:
TCP SYN/SYN-ACK/RST/retrans/zero-window observations:
Client/proxy/backend request IDs and upstream timings:
DB query/transaction/wait events, max_connections:
Kubernetes/VM routes, firewall/mesh/NAT if involved:
Capture points, timestamps, filters, drops and sampling:
Most recent successful stage and first confirmed failed stage:
Immediate timeout stage versus likely underlying root cause:
Hypothesis H1, supporting and falsifying evidence:
Hypothesis H2, supporting and falsifying evidence:
Confidence VERIFIED/LIKELY/UNKNOWN, remaining gaps:
Proposed change, approval, canary, fallback and rollback:
Before/after same path/load metrics and sample counts:
Evidence security/redaction/retention and follow-up owner:
~~~

### 24.2. Ví dụ RCA: pool timeout do query chậm

> “11:42–11:48 UTC, `checkout-api` trên ba Pods báo `HikariPool - Connection is not available, request timed out after 1500 ms`. Pool `max=20, active=20, idle=0, pending` đạt 60; connection usage duration p95 tăng lên 9 giây. Thread dump của callers nằm trong `ConcurrentBag.borrow`. Những JDBC holders đang đợi PostgreSQL lock, DB logs ghi long transaction; sockets đã `ESTABLISHED`, không thấy TCP connect errors tương ứng. Immediate failure là **JDBC acquisition timeout**; evidence ủng hộ **query/transaction lock giữ leases** là root cause. Sau canary sửa transaction scope, pending giảm và acquisition timeout trở về 0 trong cửa sổ so sánh tương đương. Không tăng Hikari pool size.”

Báo cáo tốt nêu **cả hai tầng**: nơi timeout được phát hiện và nguyên nhân làm tài nguyên không được trả. Không ghi “DB network hỏng” khi không có packet/connect evidence.

### 24.3. Ví dụ RCA: pool timeout do TCP physical creation fail

> “`orders-db` Hikari tối đa 20 connections nhưng chỉ có 2 physical connections khả dụng; new connection creation logs có `Connect timed out` tới IP DB vừa chuyển sau failover. Source capture xác nhận SYN retrans, chưa có SYN-ACK; cloud firewall rule không bao phủ new DB subnet. Vì vậy immediate timeout xảy ra ở Hikari acquisition, còn underlying cause là **TCP connect không thành trong physical connection creation**. Khắc phục policy hẹp cho đúng DB endpoint theo approval, đo new connection success và pending acquisition giảm trước/sau.”

Không gán tất cả acquisition timeout do network: chỉ ca này có creation errors và SYN evidence.

### 24.4. Ví dụ RCA: read timeout do backend chậm

> “HTTP client lấy lease trong 2 ms, dùng lại TCP connection đã ESTABLISHED, request ID `req-42` được proxy và backend nhận đúng giờ; TCP retrans thấp. Backend chờ DB lock 7 giây, trong khi client read/response budget 5 giây. Client `Read timed out`. Immediate failure là **response/read timeout**, nguyên nhân có bằng chứng là **backend processing delay**; tăng pool max hoặc network connect timeout sẽ không giải quyết.”

### 24.5. Ví dụ khi chưa đủ bằng chứng

> “Log chỉ có `TimeoutException` từ Spring wrapper, không có nested cause, trace sampling 1%, Hikari/Netty pool metrics chưa được bật và thread dumps thu sau khi load giảm. Chưa thể kết luận lỗi nằm ở pool, TCP connect hay read. Bước kế tiếp: bật stage-level metrics/correlation giới hạn, thu root causes và pool pending trong một cửa sổ tái hiện an toàn; không tăng toàn bộ timeout trước khi đo.”

Một báo cáo **UNKNOWN kèm phép thử tiếp theo** tốt hơn một kết luận không có dữ liệu.

## 25. Tổng kết: chờ được cấp connection khác chờ kết nối hoặc đọc bytes

- **Pool acquisition timeout** xảy ra khi caller không được cấp lease trong budget. Nó có thể do pool saturate, long holders, leak, per-route cap, queue hoặc physical connection creation fail; chưa chắc có SYN cho caller.
- **TCP connect timeout** là lỗi tạo **new physical socket**, cần DNS actual IP, SYN/SYN-ACK, routing/firewall/listener evidence. Connection refused/RST và DNS resolution errors là nhánh khác.
- **Read/response timeout** xảy ra sau khi socket đã established/reuse và đang chờ dữ liệu; backend SQL lock/CPU, proxy queue, TLS, window/packet loss hoặc stale socket đều có thể gây ra.
- **Overall deadline** như OkHttp `callTimeout`, JDK `HttpRequest.timeout` hoặc gRPC deadline **không tương đương** với per-stage acquisition/connect/read. Nó có thể hết vì queue/GC/scheduler trước khi network I/O bắt đầu.
- **Đọc đúng client/framework/version:** Hikari `connectionTimeout`, Apache `connectionRequestTimeout`, Reactor Netty `pendingAcquireTimeout`, OkHttp Dispatcher/EventListener, JDK HttpClient và JDBC driver timers không thể hoán đổi tên hoặc đơn vị.
- **Pool metrics phải gắn holder time và route scope**: `active=max, pending↑` mới chỉ là triệu chứng; xem SQL/API latency, transaction/release, physical connection creation errors và fleet-wide DB connections.
- **HTTP/2/gRPC multiplex streams** trên socket làm số requests khác số connections; stream deadline/flow control không luôn tạo TCP connect mới.
- **Java thread dump/JFR và network capture bổ sung nhau:** pool wait stacks, socket connect/read stacks, TCP state/retrans, proxy/back-end request IDs và GC pause giúp định vị tầng đầu tiên.
- **Không lấy `Read timed out` làm bằng chứng mất gói** nếu server chưa gửi bytes, và không lấy `HikariPool timed out` làm bằng chứng route/DB unavailable khi đang có queries giữ connections.
- **Không tăng đồng loạt max pool, connect/read/overall timeout, restart DB hoặc tắt bảo mật để thử**. Chọn một remediation có bằng chứng, owner, approval, canary, rollback và so số liệu trước–sau theo cùng tải/source/đích.

**Nguyên tắc cuối:** trước câu “Java bị network timeout, nên tăng timeout nào?”, phải trả lời **“caller đã nhận lease chưa, có đang tạo socket mới không, TCP/TLS đã hoàn tất chưa, request đã được gửi và backend có nhận chưa, response đã có bytes chưa, và metric/stack/packet nào xác minh ranh giới đầu tiên không tiến triển?”**. Khi biết đúng giai đoạn và nguyên nhân giữ tài nguyên, mới chọn thay đổi an toàn, có thể kiểm chứng.
