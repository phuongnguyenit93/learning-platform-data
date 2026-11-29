# Nhóm kết nối, thời gian chờ lấy kết nối và nguy cơ cạn tài nguyên

Một dịch vụ Java gọi `GET /inventory` 2.000 lần/giây. Khi ít người dùng, một lần gọi mất khoảng 40 ms. Đến giờ cao điểm, phía server vẫn xử lý mỗi request trong 40 ms nhưng **client lại chờ 800 ms** mới nhận được kết quả. Nguyên nhân có thể không phải DNS, TLS hay code nghiệp vụ: **nhóm kết nối HTTP đã hết chỗ, hàng chờ lấy kết nối tăng**, khiến request chưa kịp rời client.

Trường hợp ngược lại cũng có thể xảy ra: tăng giới hạn kết nối từ 20 lên 500 làm thời gian chờ ở client giảm, nhưng đẩy thêm 480 requests vào backend, khiến **DB connection pool cạn**, CPU tăng, gateway `504` và timeout lan rộng. **Tăng pool không tự tạo thêm năng lực xử lý**.

Bài thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Ta theo dõi hành trình HTTP request–response từ URL, DNS, TCP/QUIC, TLS, kết nối tới gateway/backend, request body, response status/header/body và việc trả tài nguyên về pool. Trọng tâm là **connection pooling**, **acquisition wait**, **giới hạn đồng thời**, **leak/stale connection**, **deadline**, **retry/backpressure**, **HTTP/1.1–HTTP/3** và cách quan sát lỗi. Các ví dụ Java 17, JavaScript Fetch và `curl` chỉ thực hành trên localhost hoặc môi trường được phép.

## 1. “Nhóm kết nối” là gì và nó giải quyết vấn đề nào?

**Connection pool** là cơ chế giữ, lựa chọn và quản lý một tập các kết nối có thể tái sử dụng thay vì thiết lập transport/TLS mới cho từng HTTP exchange.

Ở mức khái niệm:

```text
Ứng dụng gọi GET
    │
    ▼
HTTP client / connection pool
    │
    ├── Có connection/stream slot phù hợp ──> Gửi request
    │
    ├── Có quyền tạo connection mới ────────> DNS/connect/TLS → Gửi
    │
    └── Không có slot, không thể tạo thêm
              │
              ├── Chờ trong queue có hạn
              └── Hết acquisition timeout/capacity → từ chối/lỗi
```

Pool giúp:

- **Giảm chi phí kết nối mới:** không lặp lại DNS lookup, TCP/QUIC/TLS handshake khi còn kết nối phù hợp.
- **Giới hạn tài nguyên:** đặt ngưỡng connections/sockets/streams/pending requests.
- **Ổn định vận hành:** kiểm soát concurrency và thời gian chờ.
- **Cải thiện latency** với nhiều requests nhỏ, đặc biệt khi network RTT đáng kể.
- **Tận dụng connection reuse** và multiplexing nếu giao thức/HTTP client cho phép.

Nhưng pool **cũng tạo một hàng chờ mới**. Khi hết slot, request có thể bị chậm ngay từ phía caller, trước cả khi gateway nhận nó.

## 2. Phân biệt HTTP request, connection, stream, thread và user

Những con số này **không tương đương**:

| Khái niệm | Đơn vị | Một kết luận sai thường gặp |
|---|---|---|
| HTTP request | Một exchange với method, URL, status, headers/body | “Một request luôn mở một TCP socket mới” |
| TCP connection | Một kết nối transport tới endpoint | “Một socket luôn chỉ thực hiện một request trong suốt đời nó” |
| QUIC connection | Một kết nối QUIC chạy trên UDP, nhiều streams | “Một QUIC connection là một TCP connection” |
| HTTP/2/HTTP/3 stream | Luồng logic mang một exchange | “Một stream đồng nghĩa một OS thread” |
| Client connection pool | Tập tài nguyên giao tiếp do client quản lý | “Pool size là số người dùng” |
| Server active handler | Handler đang xử lý ở một tầng | “Active handlers = tất cả in-flight requests” |
| Thread trong pool | Worker/thread của runtime | “Số thread là số connections trong HTTP/2” |
| Database connection | Session/kênh tới DB theo driver | “HTTP pool có 50 slots thì DB cũng chịu được 50 queries” |
| Active user | Người sử dụng ứng dụng | “1.000 users nghĩa 1.000 requests đang chờ” |

### HTTP/1.1: connection thường phục vụ các exchanges nối tiếp

Trong phần lớn ứng dụng HTTP/1.1 hiện đại, một TCP connection được tái sử dụng cho **nhiều request–response nối tiếp**. HTTP/1.1 pipelining tồn tại trong đặc tả nhưng bị hạn chế trong triển khai thực tế do ordering/head-of-line; **không giả định một socket HTTP/1.1 đang xử lý 100 response đồng thời**.

### HTTP/2 và HTTP/3: nhiều streams có thể chung một connection

Một HTTP/2 connection có thể mang nhiều concurrent streams; HTTP/3 dùng QUIC streams. Khi đó **connection pool size** và **concurrent request capacity** tách biệt:

```text
HTTP/1.1 (mô hình phổ biến):
  8 sockets × 1 outstanding request/socket ≈ 8 requests cùng lúc

HTTP/2 (ví dụ minh họa):
  2 connections × 100 stream slots/connection
    ≈ tối đa 200 streams theo hai giới hạn này,
      trước khi xét client/server/flow-control/CPU/DB limits
```

Không có chuẩn “mỗi connection HTTP/2 luôn được 100 streams”; giới hạn còn tùy `SETTINGS_MAX_CONCURRENT_STREAMS`, client policy, gateway và tài nguyên server.

## 3. Vòng đời mượn và trả tài nguyên từ pool

Với một HTTP client dùng **explicit lease/acquire** (ví dụ một số thư viện HTTP/1.1), request có thể trải qua:

```mermaid
flowchart TD
    A["Ứng dụng cần gọi HTTP"] --> B["Xin connection/stream lease"]
    B --> C{"Pool có slot hợp lệ?"}
    C -->|Có| D["Dùng connection/stream"]
    C -->|Không| E{"Cho phép mở connection mới?"}
    E -->|Có| F["DNS / TCP hoặc QUIC / TLS"]
    F --> D
    E -->|Không| G["Đợi queue có giới hạn"]
    G -->|Có slot trước hạn| D
    G -->|Hết hạn / queue đầy| H["Lỗi acquire / overload"]
    D --> I["Gửi request, nhận status/headers"]
    I --> J["Đọc body / cancel stream / đóng response"]
    J --> K{"Connection còn reuse được?"}
    K -->|Có| L["Trả lại capacity cho pool"]
    K -->|Không| M["Đóng/loại connection"]
```

Một số HTTP clients **không cho ứng dụng nhìn thấy lease trực tiếp**; thao tác acquire/stream scheduling diễn ra bên trong. Sơ đồ vẫn hữu ích để suy luận, nhưng **API timeout và metric phụ thuộc thư viện**.

### “Release” không đồng nghĩa đóng socket

Khi response hoàn tất hợp lệ:

- **HTTP/1.1:** client có thể giữ TCP/TLS socket trong pool để gửi exchange mới.
- **HTTP/2/3:** stream kết thúc, **stream slot** được giải phóng, còn connection có thể tiếp tục phục vụ streams khác.
- **DB pool:** trả database connection về pool thường **không** đóng physical DB session ngay.

Nếu response bị bỏ dở, socket/stream có thể bị hủy và không còn reuse được theo implementation.

## 4. Bốn loại thời gian chờ cần tách riêng

Hãy tưởng tượng request chưa gửi được vì pool đã đầy:

| Timer | Bắt đầu/kết thúc thường gặp | Nếu hết hạn |
|---|---|---|
| **Pool acquisition / connection request timeout** | Xin lease/slot → nhận được tài nguyên | Caller chưa có slot để bắt đầu/tiếp tục HTTP exchange; tùy library ném lỗi acquire |
| **Connect timeout** | Bắt đầu kết nối TCP/QUIC mới → hoàn tất pha connect theo API | Không thiết lập được connection đúng hạn |
| **Read/response timeout** | Chờ response headers hoặc chờ đọc thêm bytes theo semantics library | Trao đổi đã bắt đầu nhưng response không tới/không tiến triển đúng hạn |
| **Overall request/deadline** | Bắt đầu toàn thao tác → đọc/parse xong kết quả theo contract | Không được tiếp tục sử dụng ngân sách ở các pha/attempt sau |

**Không có một định nghĩa timeout thống nhất cho mọi HTTP client.** Có library phân biệt pool acquisition timeout, connect timeout, socket read timeout và request deadline; có library chỉ expose một số trong đó.

Ví dụ:

```text
Caller bắt đầu          t=0 ms
Đợi pool slot           t=0..400 ms
DNS + TCP + TLS         t=400..520 ms
Server xử lý             t=520..600 ms
Đọc body + parse        t=600..650 ms

Client total = 650 ms
Pool wait    = 400 ms
Connect+TLS  = 120 ms
App/backend  =  80 ms
Body+parse   =  50 ms
```

**Đừng gọi `server processing time=80ms` là client total 80ms.** Hàng chờ lấy kết nối chiếm tới 400ms trong ví dụ này.

## 5. Acquisition timeout khác connect timeout

Giả sử client đã đạt giới hạn **max 8 connections per route**, và cả tám đang bận. Request thứ chín cần slot:

```text
request #9 → pool queue
             │
             ├─ 200ms: connection #3 hoàn thành response
             │          #9 lấy được slot và gửi
             └─ 300ms: acquisition deadline hết
                        → #9 lỗi trước khi gửi request
```

Trong trường hợp **không có slot trống**, tăng `connectTimeout` từ 1 lên 5 giây **không trực tiếp giải quyết** vì client có thể chưa hề thử TCP connect. Cần điều tra pool capacity, lease duration, response cleanup, queueing và nguyên nhân giữ connection lâu.

Ngược lại, nếu pool có quyền mở connection mới nhưng TCP connect bị kẹt ở SYN/route, **acquisition wait có thể thấp nhưng connect phase chậm**. Tùy thư viện, acquire có thể gồm hoặc không gồm tạo connection.

### Acquisition timeout không tự trở thành HTTP status

Nếu caller không lấy được connection và ném exception, có thể **không có HTTP request nào tới backend** và **không có HTTP status code nào**. Không báo `504 Gateway Timeout` trừ khi một gateway thực sự **tạo/trả HTTP response `504`** trong vai trò chờ upstream.

Tương tự, `curl exit 28` là local transfer timeout của curl, không tự bằng HTTP `408`/`504`.

## 6. Hàng chờ của pool: ngắn chưa chắc an toàn, dài chưa chắc tốt

Pool có giới hạn concurrency giúp bảo vệ downstream nhưng có thể khiến **pending queue** tăng:

```text
100 requests cùng tới client
  ├─ 10 requests lấy được slot và gọi backend
  └─ 90 requests chờ slot
        ├─ Một phần được phục vụ sau 100-300ms
        ├─ Một phần hết overall deadline
        └─ Một phần bị caller cancel nhưng task vẫn còn queue nếu cleanup sai
```

Một hàng chờ dài có ba rủi ro:

1. **Latency tích lũy:** request chờ pool trước khi bắt đầu network.
2. **Memory retention:** mỗi pending task có callback, context, body, correlation ID, có thể giữ object lớn.
3. **Stale work:** người dùng đã bỏ chờ nhưng request vẫn được scheduler phát đi sau đó nếu không kiểm tra deadline/cancellation.

### Queue phải có giới hạn rõ

Khi thiết kế, cần quy định:

- **Maximum pending requests**, không chỉ max physical connections;
- **Max acquisition wait** theo deadline;
- **Per-route/per-host capacity** và global cap;
- **Per-tenant fairness/quota** nếu nhiều khách hàng;
- Chính sách khi queue đầy: fail-fast, shed load, trả fallback;
- Cleanup khi timeout, cancel hoặc caller disconnect;
- Metric chờ queue, số pending và thời gian giữ lease.

Một queue **không giới hạn** có thể trì hoãn lỗi rồi gây out-of-memory thay vì bảo vệ server.

## 7. Little's Law: vì sao giữ lease lâu làm hàng chờ phình lên?

Với một hệ thống ổn định, theo cùng một boundary:

\[
L=\lambda W
\]

Trong đó:

- `L`: số request trung bình đang trong hệ thống (kể cả queue nếu boundary có queue);
- `λ`: completion rate trung bình (requests/giây);
- `W`: mean thời gian một request ở trong hệ thống.

Ví dụ 200 requests/s và mean client HTTP exchange 100ms:

\[
L \approx 200\times0{,}1 = 20\ \text{requests}.
\]

Nếu server chậm khiến mean time tăng lên 500ms nhưng throughput vẫn 200/s:

\[
L \approx 200\times0{,}5 = 100\ \text{requests}.
\]

**Cần 100 in-flight requests trung bình** theo cùng system boundary trong trạng thái giả định ấy. Nếu pool chỉ cho 20 active requests, phần còn lại phải chờ ở đâu đó, bị reject hoặc arrival throughput không còn 200/s.

### Tính capacity đơn giản theo thời gian giữ slot

Với pool chỉ phục vụ một request tại một thời điểm trên mỗi slot (mô hình HTTP/1.1 đơn giản), nếu:

- Có `C=20` slots;
- Mean thời gian giữ slot `S=0,1s`;

thông lượng phục vụ lý tưởng:

\[
X_{\mathrm{ideal}}\approx \frac{C}{S} =
\frac{20}{0{,}1}=200\ \text{req/s}.
\]

Nếu `S` tăng thành 0,4s, upper bound lý tưởng giảm xuống 50 req/s dù số slot không đổi. Thực tế connection reuse, queue scheduling, network, protocol multiplexing, failures và workloads khiến số đo khác dự toán.

**Little's Law dùng mean và trạng thái ổn định**, không thay `W` bằng p95/p99 rồi gọi là công thức chính xác. Cũng không lấy `maxActive=20` (peak) làm `L` (mean).

## 8. Saturation: tăng kích thước pool có thể chuyển nút thắt sang backend

Giả sử API client có:

```text
maxConnectionsPerRoute = 10
mean request hold time = 100 ms
Backend DB pool        = 20
Backend safe throughput ~ 80 req/s
```

Tăng client pool lên 100 có thể:

- Giảm queue ở client trong ngắn hạn;
- Tăng số concurrent HTTP requests tới backend;
- Làm DB connection pool chờ lâu;
- Tăng CPU, memory, queue depth và timeout ở backend;
- Sinh `429`/`503`/`504` hoặc reset;
- Khi có retries, lưu lượng tăng thêm và hệ thống có thể yếu hơn trước.

### Đọc offered vs completed throughput

| Offered requests/s | Completed requests/s | p95 latency | Error rate |
|---:|---:|---:|---:|
| 20 | 20 | 60ms | 0% |
| 50 | 50 | 85ms | 0% |
| 80 | 79 | 150ms | 1% |
| 120 | 85 | 900ms | 18% |
| 200 | 70 | 2.400ms | 42% |

Đây là **dữ liệu minh họa**, không phải benchmark. Hệ thống đã gần capacity khi **success throughput không tăng tương xứng nhưng latency/error tăng**.

**Pool size không phải “sức mạnh”**: nó là một trong các giới hạn có thể điều chỉnh dòng công việc. Nên tìm bottleneck dựa trên đo lường thay vì cứ tăng kết nối.

## 9. HTTP/1.1 pool: connections nhiều hơn thường đồng nghĩa thêm sockets

Trong HTTP/1.1 thông thường:

- Một connection có thể phục vụ nhiều exchanges **nối tiếp**.
- Khi cần nhiều requests đồng thời, client có thể mở nhiều connections tới cùng origin.
- Mỗi TCP/TLS connection cần socket state, file descriptor/handle, memory buffers, TLS state và phía server cũng giữ tài nguyên tương ứng.
- Connection reuse giúp tránh lặp DNS/TCP/TLS nhưng **idle connections vẫn tốn tài nguyên**.
- Khi response hoàn chỉnh, connection có thể quay lại idle pool.

### Response framing ảnh hưởng release

Giả sử HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 24

{"status":"READY","n":3}
```

Trong wire example này, `Content-Length` phải khớp số bytes body UTF-8 thực tế. Client cần xác định **response message đã hoàn tất** trước khi an toàn reuse connection. Nếu một stream chưa đọc hết hoặc body bị reset giữa chừng, library có thể phải bỏ connection.

`Content-Length` không phải một timeout và không nói pool đang có bao nhiêu connection. Nhưng **framing sai** có thể làm response bị coi incomplete, giữ request/connection bận hoặc buộc đóng socket.

### `Connection: close`

Khi HTTP/1.1 peer báo `Connection: close` hoặc đóng socket sau response, client không nên reuse connection ấy. Điều này có thể làm **connection churn** tăng. Header `Connection` là **hop-by-hop**; không gửi tùy tiện trong HTTP/2/HTTP/3.

## 10. HTTP/2: một TCP connection có thể có nhiều active streams

HTTP/2 multiplex nhiều streams trên cùng connection, nên:

```text
HTTP/2 client connection A
    Stream 1: GET /inventory/42  ── RUNNING
    Stream 3: GET /inventory/43  ── RUNNING
    Stream 5: GET /price/42      ── WAIT RESPONSE
    Stream 7: GET /price/43      ── RUNNING

Connection A vẫn chỉ là MỘT TCP/TLS connection.
```

Khi stream 1 kết thúc, **stream capacity** được giải phóng, không nhất thiết đóng connection A.

Các giới hạn khác nhau:

- `SETTINGS_MAX_CONCURRENT_STREAMS` (peer quảng bá);
- Client library có thể đặt cap nhỏ hơn;
- Flow control ở stream/connection;
- Connection pool partitioning theo origin, proxy, TLS/SNI/authority;
- Server capacity, request queue, DB pool, CPU;
- TCP congestion control và packet loss.

### Một lỗi cấu hình điển hình

Đặt `maxConnections=1` cho HTTP/2 **không nhất thiết giới hạn hệ thống chỉ một request** vì connection này có thể mang nhiều streams. Ngược lại, một stream-limited server có thể khiến requests phải chờ **dù socket count vẫn bằng 1**.

Với HTTP/2, metric **active streams, pending streams, stream-slot wait** có thể hữu ích hơn chỉ đếm TCP sockets. Không phải HTTP client Java 17 nào cũng cung cấp public API để nhìn các metrics đó trực tiếp.

## 11. HTTP/3: QUIC connections cũng có stream/capacity limits

HTTP/3 chạy trên QUIC/UDP, hỗ trợ multiplex streams, nên:

- **Không đo HTTP/3 pool bằng TCP socket count** rồi kết luận tổng concurrent requests;
- QUIC có max streams, flow control, packet recovery và connection-level state;
- `RESET_STREAM`/`STOP_SENDING` liên quan stream, không tự là HTTP status;
- QUIC connection idle timeout, path migration và NAT có thể ảnh hưởng lifetime;
- HTTP/3 có thể fallback sang HTTP/2 tùy client/network/policy.

Tái sử dụng connection QUIC vẫn giúp tránh handshake mới khi còn hợp lệ, nhưng **số lượng streams không vô hạn**. Một server trả response header nhanh nhưng body tải lâu có thể giữ stream resources và flow-control windows trong thời gian đáng kể.

### Đừng so cấu hình pool bằng cùng một con số giữa các giao thức

`maxConnections=8` ở HTTP/1.1 có thể tạo concurrency rất khác `maxConnections=8` trong HTTP/2/3. Khi benchmark:

1. Ghi **HTTP version thực tế được thương lượng**;
2. Đo **connections và concurrent streams** (nếu có);
3. Giữ cùng workload/response size/region;
4. Đọc latency + completed throughput + errors + resource headroom;
5. Không suy capacity chỉ từ tổng số TCP sockets.

## 12. Một request có thể chờ qua **nhiều pool** ở nhiều tầng

Không chỉ Java client có connection pool. Một request có thể đi qua:

```mermaid
flowchart LR
    C["Client HTTP pool"] --> G["Gateway upstream pool"]
    G --> A["Application handler / thread pool"]
    A --> H["Internal HTTP client pool"]
    H --> S["Downstream service"]
    S --> D["Database connection pool"]
```

Ở mỗi tầng có **capacity và queue** riêng. Ví dụ:

```text
Client:
    đợi HTTP pool slot 150ms

Gateway:
    đợi upstream connection 80ms

App:
    đợi executor queue 120ms

Service A:
    đợi DB connection 500ms

DB:
    query thực thi 30ms
```

Chỉ nhìn thời gian query **30ms** có thể dẫn đến kết luận sai rằng hệ thống “đủ nhanh”. Độ trễ end-to-end có thể lớn hơn nhiều do tổng hàng chờ, transport và response body.

### HTTP pool và DB pool không tự đồng bộ

Giả sử một gateway cho 200 active upstream calls nhưng dịch vụ sau chỉ có 20 DB connections. Khi các handler cần DB cùng lúc:

- Nhiều handlers chờ `getConnection()`;
- HTTP responses chậm, giữ lâu stream/socket slots;
- Gateway pending upstream requests tăng;
- Caller bị pool acquisition wait;
- Request timeout và retry có thể làm hệ thống ngập hơn.

**Không sửa bằng cách tăng đồng loạt tất cả pools**. Cần xác định nút thắt thực sự và chọn admission control phù hợp năng lực downstream.

### Chờ nằm ở trước hoặc sau handler?

Một chỉ số `server_handler_duration_ms` có thể bắt đầu **sau khi request đã qua accept backlog và executor queue**. Nếu dashboard chỉ có handler latency, phần chờ trước handler bị mất khỏi metric ấy. Tương tự, `client_pool_wait_ms` có thể xảy ra trước khi bất kỳ HTTP bytes nào được gửi.

Đặt span/metric tại **ranh giới thực tế** và phân biệt “đã nhận bởi listener” với “handler đã được chạy”.

## 13. Các tham số cấu hình pool cần hiểu đúng

Không có bộ tham số giống hệt nhau trên mọi HTTP library. Bảng sau nêu **khái niệm**; tên option thực phụ thuộc Apache HttpClient, OkHttp, Netty, Jetty, Java HttpClient, proxy hoặc DB driver.

| Tham số khái niệm | Tác dụng | Rủi ro nếu chọn sai |
|---|---|---|
| **Max total connections** | Giới hạn toàn pool | Quá thấp: pool wait; quá cao: FD/CPU/memory |
| **Max per-origin/per-route** | Chống một backend chiếm hết global slots | Quá thấp: nghẽn route nóng; quá cao: đẩy tải lên backend |
| **Max streams per connection** | HTTP/2/3 concurrency cap | Thiếu slot dù connection còn sống |
| **Max pending acquisitions** | Bounded queue cho người chờ | Vô hạn: memory/tail latency; quá ít: reject sớm |
| **Acquire timeout** | Chờ slot tối đa | Quá dài: request hết giá trị; quá ngắn: spike dễ fail |
| **Connect timeout** | Giới hạn dial tới endpoint | Không xử lý pool wait đã xảy ra trước connect |
| **Idle timeout** | Đóng connection nhàn rỗi sau một khoảng | Quá thấp: churn; quá cao: giữ resources |
| **Max connection lifetime** | Drain connection sau tuổi tối đa | Thích hợp deploy/rotation, nhưng tăng churn nếu quá ngắn |
| **Minimum idle connections** | Giữ sẵn một số connections nếu implementation hỗ trợ | Có thể chiếm FD/TLS state khi traffic thấp |
| **Pending request priority/fairness** | Cách chọn waiter khi có slot | Starvation nếu tenant nóng luôn chiếm slots |
| **Eviction/validation** | Loại stale/broken connections | Không validate: reset; quá kiểm tra: thêm RTT |
| **HTTP/2 coalescing policy** | Reuse theo nhiều origins đủ điều kiện | Sai authority/certificate → 421 hoặc rủi ro bảo mật |
| **Graceful shutdown/drain** | Ngừng tạo call mới, hoàn thành/huỷ calls đang chạy | Deploy gây mass reset nếu đóng đột ngột |

### Global limit và per-route limit có thể cùng áp dụng

Một pool có `maxTotal=100` và `maxPerRoute=20` sẽ không cho route A dùng 80 slots chỉ vì các routes khác đang idle, trừ khi cấu hình có ngoại lệ. Nhưng **chỉ đo pool total active=20/100** có thể khiến người vận hành tưởng pool còn rất nhiều chỗ, trong khi route A đã chạm per-route cap.

Do đó cần metric **active/pending theo route** cùng global totals. Tránh gắn raw URL có ID/query vào metrics labels vì cardinality sẽ tăng quá lớn; dùng **route templates/origin đã chuẩn hóa**.

## 14. Starvation và fairness khi nhiều route, tenant hoặc priority

Một caller tải file 200 MB qua cùng downstream có thể giữ HTTP/1.1 connection lâu hơn một GET JSON chỉ 200 bytes. Nếu requests lớn chiếm hết pool, requests nhỏ đứng sau có thể chờ dù xử lý riêng rất nhanh.

### Head-of-line ở hàng chờ pool

```text
Pool max=2
Connection A: download file, còn 30s
Connection B: long poll, còn 15s

Pending:
    #1 GET /health
    #2 GET /price
    #3 GET /inventory
```

Nếu không có capacity riêng, ba GET nhỏ có thể chờ quá deadline mặc dù backend có thể xử lý chúng trong vài ms.

Các giải pháp tùy contract:

- Tách pool/route/priority cho **traffic latency-sensitive** và bulk transfers;
- Giới hạn concurrency downloads/long polls;
- Dùng HTTP/2/3 multiplex khi hỗ trợ, nhưng vẫn kiểm soát stream/flow control;
- Chọn fairness policy và max pending wait;
- Trả fail-fast khi hết budget;
- Với download lớn, streaming với size/idle/total deadline và cancellation.

**Tách pool không có nghĩa tách hẳn bottleneck**: nếu hai pools vẫn đổ vào cùng DB/CPU, cần **bulkhead ở cả tầng tài nguyên chung**.

### Một tenant không nên làm đói tenant khác

Nếu một tenant phát 10.000 requests/s, một global FIFO queue có thể khiến tenant nhỏ cũng timeout. Có thể cần quota, fair queueing hoặc adaptive concurrency theo tenant/route. **Không để user-supplied tenant ID** quyết định quota mà không authenticate/authorize.

## 15. Tài nguyên nào có thể cạn khi mở quá nhiều connections?

Pool quá lớn hoặc connection churn có thể gây nhiều loại exhaustion:

| Tài nguyên | Triệu chứng | Điều tra |
|---|---|---|
| **File descriptors/handles** | Không thể mở socket/file mới, `Too many open files` | FD count, ulimit/OS quotas, connection lifetime |
| **Ephemeral ports** | Client outbound connections mới thất bại, port pressure | Local port range, TIME_WAIT, NAT/LB và reuse |
| **Socket/kernel buffers** | RAM kernel/network tăng | Active/idle sockets, send/receive buffers |
| **TLS/QUIC state** | Memory/CPU handshake cao | Handshakes/s, full vs resumed, idle connection count |
| **Java heap/native memory** | GC/heap pressure hoặc native memory tăng | Pending futures, response bodies, pools |
| **Threads** | Thread count lớn, scheduling/context switching | Blocking handlers, unbounded executor |
| **Connection pool queue** | Pending requests tăng, wait latency cao | MaxPending, acquire wait histogram |
| **Database sessions** | DB pool exhausted, transaction/lock wait | Active DB connections, transaction duration |
| **Gateway upstream slots** | 502/503/504, queueing | Upstream active/idle/pending, backend latency |
| **CPU** | Saturation dù RPS không tăng | TLS/serialization/compression/DB compute |
| **Network bandwidth** | Body transfer chậm, backpressure | Bytes/s, retransmissions, packet loss |

### Ephemeral ports và `TIME_WAIT`

Trong TCP, liên tục tạo rồi đóng outbound connections có thể gây nhiều socket states như `TIME_WAIT`. Hệ điều hành quản lý port range, reuse rules và 4-tuple; **không phải hễ thấy nhiều `TIME_WAIT` là chắc chắn hết ports**. Chẩn đoán dựa trên **tỷ lệ tạo connections mới, port range, connection states, errors thực tế và NAT behavior**.

Đừng tùy tiện hạ TCP `TIME_WAIT` hoặc tắt các cơ chế an toàn ở OS để “tăng throughput” khi nguyên nhân là code tạo mới `HttpClient` cho mỗi request.

### Connection count thấp chưa chắc an toàn

Một HTTP/2 connection có thể chứa 100 streams, mỗi stream có body đợi đọc, buffers và application context. **Ít sockets** không có nghĩa memory/CPU/concurrency thấp. Cần metric **active streams/in-flight requests/pending queues**.

## 16. Lỗi “connection leak”: response body chưa được giải phóng

Một trong những nguyên nhân thực tế khiến pool dần cạn là **request đã nhận headers nhưng code không tiêu thụ/đóng response body stream**.

### Mẫu lỗi với Java `BodyHandlers.ofInputStream()`

```java
// ANTI-PATTERN: response body stream chưa đóng.
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

if (response.statusCode() == 200) {
    return response.headers(); // Body chưa được đọc/close.
}
```

`BodyHandlers.ofInputStream()` trả về trước khi ứng dụng đọc toàn bộ body. Nếu ứng dụng quên đóng stream hoặc xử lý lỗi giữa chừng, tài nguyên của stream/connection có thể bị giữ lâu và không trở lại trạng thái có thể reuse.

### Cách đúng với `try-with-resources`

```java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Trường hợp lỗi cũng phải đóng stream.
        throw new IllegalStateException(
            "HTTP " + response.statusCode()
        );
    }

    // Chỉ đọc payload đã được giới hạn theo contract.
    byte[] firstChunk = body.readNBytes(4096);
    System.out.println("Read " + firstChunk.length + " bytes");
}
```

**Đóng stream không bảo đảm underlying TCP connection được reuse** sau khi body chưa đọc hết; client có thể phải cancel/reset stream hoặc đóng socket tùy HTTP version/implementation. Nhưng đóng là điều kiện quan trọng để **không giữ resource vô hạn**. Nếu cần reuse tối đa trong HTTP/1.1, thường cần đọc đủ body hợp lệ hoặc library xử lý drain an toàn.

### `BodyHandlers.ofString()` không có nghĩa phù hợp với mọi body

`ofString()`/`ofByteArray()` giúp nhận toàn bộ body theo handler, thuận tiện cho response **nhỏ**. Với file hàng GB, buffering toàn bộ vào RAM có thể gây OOM, làm tình hình cạn tài nguyên còn tệ hơn. Cần **streaming, byte limit, content validation** và cleanup phù hợp.

### Stream kết thúc do timeout/cancel

Client timeout giữa body có thể khiến stream không còn tái sử dụng; code vẫn phải xử lý exception và release/cancel tài nguyên. Không map `200` đã nhận headers thành “download thành công” nếu body thiếu.

## 17. Stale connections: pool nghĩ còn sống nhưng mạng đã đóng

Một connection idle có thể bị:

- Gateway/LB đóng vì **idle timeout**;
- Server restart/rolling deploy;
- NAT mapping hết hạn;
- Firewall/mạng di động ngắt;
- Peer gửi `GOAWAY` (HTTP/2/3) hoặc transport close/reset;
- TLS/QUIC session không còn phù hợp;
- DNS/service discovery thay đổi endpoint;
- Proxy đổi routing khi health check fail.

Khi client chọn connection ấy, request có thể bị reset hoặc gặp EOF. HTTP client thường có cơ chế xử lý stale connection, nhưng **không được giả định mọi library tự retry an toàn tất cả methods**.

### Kiểm tra stale connection có thể tốn thời gian

Một pool có thể:

- Dùng idle timeout ngắn hơn downstream;
- Validate connection trước reuse theo policy;
- Chủ động evict connections lâu không dùng;
- Retry có giới hạn các **idempotent requests**;
- Mở connection mới khi peer đóng.

Mỗi cách có trade-off: giảm errors nhưng thêm connect/TLS handshakes, probes hoặc CPU. **Không tắt mọi timeout** để cố giữ socket sống mãi.

### Idle timeout khác read timeout của một request đang chạy

HTTP persistent connection có thể bị đóng sau 30 giây **không có request nào dùng**, trong khi một long poll có thể giữ một request pending 15 giây. Đó là hai điều kiện khác nhau:

- **Keep-alive idle timeout:** connection giữa các exchanges đang nhàn rỗi.
- **Per-request read/response timeout:** request đã gửi và đang đợi response/progress.
- **Total deadline:** giới hạn hoàn tất toàn thao tác.

Đặt tất cả thành 30s mà không hiểu semantics dễ dẫn tới lỗi không mong đợi.

## 18. Reuse và kết nối mới: ảnh hưởng của DNS, TLS, redirect, cache

Một request cold có thể phải làm DNS, TCP/QUIC và TLS; một request warm phù hợp có thể bỏ phần lớn setup ấy. Nhưng:

- DNS cache TTL **không phải socket lifetime**;
- TLS session **resumption** là optimization của một connection **mới**, khác reuse socket/QUIC connection đang mở;
- HTTP/3 tích hợp QUIC/TLS, không cộng TCP handshake;
- Redirect `301/302/303/307/308` có thể dẫn sang **origin khác**, làm client cần pool/connection mới;
- Proxy có thể mở upstream connection riêng, không chia sẻ kết nối browser→proxy;
- CDN cache hit có thể giảm origin calls dù client vẫn phải kết nối tới edge;
- HTTP/2 coalescing giữa origins chỉ hợp lệ khi đáp ứng certificate/authority/routing/security conditions.

### URL và origin

Một HTTP connection pool thường phân vùng theo scheme, host, port, proxy và điều kiện TLS/security, tùy client. Hai URL:

```text
https://api.example.test:443/items
http://api.example.test:80/items
```

**Không phải cùng origin**, không nên nghĩ có thể tái sử dụng TLS connection của HTTPS cho HTTP plain. Tương tự, `https://api.example.test` và `https://other.example.test` có thể cùng IP nhưng không tự được gộp connection.

### Cache có thể che nút thắt pool

Nếu response được browser/CDN cache đúng semantics và không cần đi tới origin, client có thể không dùng upstream HTTP connection pool cho lần đó. Khi cache hit rate thay đổi, số requests thật đi tới backend thay đổi, làm pool pending và throughput thay đổi theo.

Vì vậy khi so trước/sau pool tuning cần giữ **cache policy, Accept/Accept-Encoding, response size, redirect chain và HTTP version** tương đương.

## 19. Pool acquisition timeout cần chia sẻ overall deadline

Một sai lầm phổ biến:

```text
Overall UI deadline: 2s

Client acquire pool slot: 1.8s
Sau đó mỗi HTTP request timeout: 2s
Sau đó retry timeout: 2s

Tổng thao tác có thể vượt rất xa 2s.
```

**Thời gian chờ pool là một phần của ngân sách tổng**, không được đặt deadline mới sau khi lease đã được cấp.

Giả sử:

- Overall budget khi caller bắt đầu: `B=2000ms`;
- Đã chờ queue/acquire: `E=900ms`;
- Parent cần response/parsing margin: `M=150ms`;
- Local HTTP call cap: `C=1200ms`.

Budget cho downstream không quá:

\[
T_\mathrm{child}=\max\big(0,\min(B-E,C)-M\big)
=\max(0,\min(1100,1200)-150)=950ms.
\]

### Monotonic clock trong Java

`System.nanoTime()` thích hợp đo elapsed trong **cùng tiến trình**. Không truyền raw `nanoTime()` sang service khác như timestamp so sánh được; nếu cần deadline propagation xuyên máy, dùng **relative remaining budget/absolute UTC deadline theo hợp đồng đáng tin**, có clamp, clock skew policy và margin.

### Queue work đã quá hạn thì không nên “thả ra” vào backend

Khi một task nằm chờ acquire 2,5 giây nhưng request gốc có deadline 2 giây, việc cuối cùng lấy được connection rồi gửi HTTP là **wasted work**, có thể gây side effects muộn. Cần **check expired ngay trước khi gửi**, và nếu đã hết thì release slot, kết thúc/cancel theo contract.

### Retry và deadline

Một GET bị reset trên pooled connection có thể retry trên connection mới, nhưng **retry attempt phải dùng remaining budget**, gồm cả backoff và DNS/TLS mới. Không tạo mỗi lần thử một timeout 2 giây mới nếu overall deadline vẫn là 2 giây.

## 20. Phân biệt lỗi pool với HTTP `408`, `429`, `502`, `503`, `504`

| Quan sát | Nguồn | Cách hiểu |
|---|---|---|
| Pool acquire timeout ở Java client | Local/library | Không lấy được slot đúng hạn; có thể **chưa gửi HTTP request** |
| `HttpConnectTimeoutException` | Local Java network setup | Kết nối tới server không hoàn tất đúng hạn |
| `HttpTimeoutException` | Local Java request | Request không hoàn tất theo timeout library |
| `curl exit 28` | Local curl | Transfer timeout; **không phải HTTP status 28** |
| `408 Request Timeout` | HTTP response thật | Server không nhận đủ request message đúng hạn |
| `429 Too Many Requests` | HTTP response thật | Caller vượt rate/quota; có thể kèm Retry-After |
| `502 Bad Gateway` | HTTP response thật từ gateway | Gateway nhận upstream response lỗi/không hợp lệ theo semantics |
| `503 Service Unavailable` | HTTP response thật | Dịch vụ tạm không sẵn sàng/overload |
| `504 Gateway Timeout` | HTTP response thật từ gateway | Gateway không nhận upstream response cần thiết đúng hạn |
| `200 OK` + body truncated | Headers tới nhưng transfer lỗi | **Không** coi client operation thành công |
| HTTP/2 `RST_STREAM` hoặc QUIC reset | Protocol stream signal | Không tự là HTTP 504 |
| `421 Misdirected Request` | HTTP response thật | Authority/connection routing problem, có thể liên quan coalescing |

**Pool acquisition timeout không có một HTTP status code chuẩn**. API gateway có thể chủ động trả `503` nếu quá tải trước khi mở upstream request, hoặc `504` nếu đã chờ upstream quá hạn và đáp ứng ngữ nghĩa gateway. Đó là **policy của tầng phát HTTP response**, không phải luật “mọi timeout đều 504”.

### `Retry-After` không cấp thêm capacity

Một origin trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json

{"title":"Service temporarily unavailable"}
```

Client có thể xem hint để chờ có giới hạn **theo remaining deadline**. Nếu deadline của người dùng còn 1 giây, không chờ 5 giây rồi gọi lại như thể request gốc còn hiệu lực.

### Cancellation không chắc hủy side effect

Một `POST /payments` có thể đã commit trước khi client gặp pool timeout ở lần retry hoặc gateway timeout. Không dùng “timeout” làm bằng chứng payment chưa xảy ra. Cần idempotency key, operation ID và reconciliation theo contract.

## 21. Java 17 `HttpClient`: điều gì được và không được cấu hình công khai?

`java.net.http.HttpClient` của JDK 17 có cơ chế quản lý connections nội bộ. Có thể:

- Tạo **một instance** rồi dùng qua nhiều requests;
- Cấu hình `connectTimeout(Duration)`;
- Cấu hình timeout của **một HTTP request** qua `HttpRequest.Builder.timeout(Duration)`;
- Lựa chọn ưu tiên HTTP/1.1 hoặc HTTP/2 bằng `version(...)`;
- Sử dụng `send`/`sendAsync`;
- Dùng `BodyHandlers.ofString()`, `ofByteArray()` hoặc `ofInputStream()` với lifecycle phù hợp.

Nhưng **JDK 17 public API không expose một bộ tham số chuẩn giống `maxTotalConnections`, `maxConnectionsPerRoute`, `connectionRequestTimeout` hay `poolAcquisitionDuration` của một số HTTP libraries khác**. Đừng viết ví dụ như:

```java
// KHÔNG phải API của java.net.http.HttpClient JDK 17:
client.setMaxConnectionsPerRoute(10);
client.setConnectionRequestTimeout(200);
```

Hai dòng trên chỉ minh họa **API không tồn tại**, không phải code biên dịch.

### Giới hạn đồng thời ở tầng ứng dụng: một **bulkhead**

Khi JDK client không cung cấp public acquisition cap cần thiết cho nghiệp vụ, có thể dùng **Semaphore quanh call** để giới hạn số requests active **do ứng dụng này tự phát**.

```text
Application tasks
    │
    ▼
Semaphore(4)  ← giới hạn đồng thời của ỨNG DỤNG
    │
    ▼
Shared Java HttpClient
    │
    ▼
Internal HTTP connection/stream manager
    │
    ▼
Network / Gateway / Server
```

**Semaphore không phải pool acquisition timeout thực của `HttpClient`.** Nó là **application-level admission/bulkhead**, đặt một giới hạn riêng trước khi HTTP client bắt đầu làm việc. Client vẫn có thể chờ trong internal pool/transport sau khi lấy permit. Instrumentation không được gán `semaphore_wait_ms` thành `internal_connection_pool_wait_ms`.

### Vì sao nên dùng cùng client instance?

Tạo mới `HttpClient.newHttpClient()` cho mỗi business operation có thể lãng phí connection cache, TLS state và resources. Dùng một instance theo lifecycle/auth/proxy/security scope phù hợp để tận dụng reuse. Không dùng chung cookie/token/client-certificate contexts giữa tenants nếu vi phạm isolation.

### Timeout phải dùng cùng **overall deadline**

`connectTimeout` không tự giới hạn thời gian chờ acquire permit của Semaphore, thời gian chờ task trong executor, retries sau đó hoặc parse dữ liệu của ứng dụng. Mỗi thao tác cần một **overall budget** bắt đầu từ mốc đúng (thường là lúc operation được nhận), rồi trừ phần đã tiêu.

## 22. Demo Java HttpServer: server có giới hạn active work slots

Dựng HTTP server localhost để quan sát giới hạn concurrency, số công việc đang chạy và kết quả `503`. Ví dụ dùng JDK 17+, chỉ bind `127.0.0.1:8099`, **không có dữ liệu thật hoặc tác dụng nghiệp vụ**.

Contract của bài thử:

| Endpoint | Ý nghĩa |
|---|---|
| `GET /work?delayMs=400&bytes=256` | Ngủ mô phỏng 400ms, trả 256 bytes; delay 0–1500, bytes 1–4096 |
| `GET /metrics` | JSON có số requests bắt đầu, thành công, bị từ chối, errors, active và peak |
| Server semaphore | Tối đa 8 handler nằm trong vùng work |
| Server executor | 16 threads, **có queue riêng** trước handler |
| Không đủ permit | `503 Service Unavailable` + `Retry-After: 1` theo contract demo |

### Code `HttpPoolServerDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class HttpPoolServerDemo {
    private static final Semaphore SLOTS =
        new Semaphore(8);
    private static final AtomicInteger ACTIVE =
        new AtomicInteger();
    private static final AtomicInteger PEAK =
        new AtomicInteger();

    private static final LongAdder STARTED =
        new LongAdder();
    private static final LongAdder SUCCEEDED =
        new LongAdder();
    private static final LongAdder REJECTED =
        new LongAdder();
    private static final LongAdder FAILED =
        new LongAdder();

    private static long number(
        URI uri, String key, long fallback
    ) {
        String query = uri.getRawQuery();
        if (query == null) return fallback;

        for (String item : query.split("&")) {
            String[] pair = item.split("=", 2);
            if (pair.length == 2 && key.equals(pair[0])) {
                return Long.parseLong(pair[1]);
            }
        }
        return fallback;
    }

    private static void send(
        HttpExchange x, int status,
        String contentType, byte[] bytes
    ) throws IOException {
        x.getResponseHeaders().set(
            "Content-Type", contentType
        );
        x.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        x.sendResponseHeaders(status, bytes.length);

        try (var out = x.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static void text(
        HttpExchange x, int status, String message
    ) throws IOException {
        send(x, status, "text/plain; charset=utf-8",
            message.getBytes(StandardCharsets.UTF_8));
    }

    private static void work(HttpExchange x) {
        STARTED.increment();
        boolean acquired = false;

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                text(x, 405, "GET required");
                return;
            }

            final long delayMs;
            final long byteCount;

            try {
                delayMs = number(
                    x.getRequestURI(), "delayMs", 400
                );
                byteCount = number(
                    x.getRequestURI(), "bytes", 256
                );
            } catch (NumberFormatException error) {
                text(x, 400, "Invalid number");
                return;
            }

            if (delayMs < 0 || delayMs > 1500
                    || byteCount < 1 || byteCount > 4096) {
                text(x, 400, "Outside demo limits");
                return;
            }

            acquired = SLOTS.tryAcquire();
            if (!acquired) {
                REJECTED.increment();
                x.getResponseHeaders().set(
                    "Retry-After", "1"
                );
                text(x, 503, "Active work capacity full");
                return;
            }

            int activeNow = ACTIVE.incrementAndGet();
            PEAK.accumulateAndGet(
                activeNow, Math::max
            );

            // Thread.sleep mô phỏng waiting workload,
            // KHÔNG mô phỏng CPU-bound business work.
            Thread.sleep(delayMs);

            byte[] bytes = new byte[(int) byteCount];
            Arrays.fill(bytes, (byte) 'x');
            send(x, 200,
                "application/octet-stream", bytes);
            SUCCEEDED.increment();

        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            FAILED.increment();
            try {
                text(x, 503, "Interrupted");
            } catch (IOException ignored) {
                // Caller có thể đã đóng transport.
            }
        } catch (IOException error) {
            FAILED.increment();
            System.err.println(
                "Response delivery failed: "
                + error.getClass().getSimpleName()
            );
        } finally {
            if (acquired) {
                ACTIVE.decrementAndGet();
                SLOTS.release();
            }
            x.close();
        }
    }

    private static void metrics(HttpExchange x)
        throws IOException {
        if (!"GET".equals(x.getRequestMethod())) {
            text(x, 405, "GET required");
            return;
        }

        String json = "{"
            + "\"started\":" + STARTED.sum() + ","
            + "\"succeeded\":" + SUCCEEDED.sum() + ","
            + "\"rejected\":" + REJECTED.sum() + ","
            + "\"failed\":" + FAILED.sum() + ","
            + "\"active\":" + ACTIVE.get() + ","
            + "\"peakActive\":" + PEAK.get()
            + "}";

        send(x, 200, "application/json",
            json.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args)
        throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8099), 0
        );

        server.createContext("/work",
            HttpPoolServerDemo::work);

        server.createContext("/metrics", x -> {
            try {
                metrics(x);
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(16)
        );
        server.start();

        System.out.println(
            "Demo at http://127.0.0.1:8099/work"
        );
        // Dừng bằng Ctrl+C sau bài thử.
    }
}
```

### Cách chạy

Ở terminal A:

```bash
java --add-modules jdk.httpserver HttpPoolServerDemo.java
```

Ở terminal B:

```bash
curl --silent --show-error --include \
  --max-time 3 \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256'

curl --silent --show-error \
  'http://127.0.0.1:8099/metrics'
```

Server thường trả `200 OK` với 256 ký tự `x` trong body, và JSON metrics riêng. Latency client không cố định đúng 400ms vì còn scheduling, transport và body.

### Giới hạn của mô phỏng

- `ACTIVE` chỉ đếm số handler **đã lấy semaphore permit**, không phải mọi requests trong socket accept backlog, HTTP server executor queue hay HTTP client.
- `peakActive≤8` theo semaphore; **không thể suy mean in-flight từ peak**.
- `Executors.newFixedThreadPool(16)` có queue tasks không bị giới hạn bởi số `8` permit. Requests vẫn có thể xếp hàng **trước khi vào handler**. Đây **không phải server production có admission control hoàn chỉnh**.
- `Thread.sleep` mô phỏng chờ, không phải CPU, DB hoặc TLS work.
- `succeeded` đếm khi server write xong mà không ném IOException, **không chứng minh browser cuối đã parse/validate đủ body**.
- Không có authentication, TLS, client identity, database, per-tenant quotas, request body validation hay tracing thật.
- Chỉ chạy loopback và thử vài chục GET; không phơi server này ra Internet.

## 23. Demo Java HttpClient: đo **application permit wait** và deadline

Ví dụ client sẽ tạo **24 tasks**, chạy trên tối đa **12 worker threads**, nhưng giới hạn **4 active HTTP calls** bằng `Semaphore(4, true)`. Mỗi task có overall budget 2.400ms tính **từ lúc submit vào executor**, gồm cả thời gian chờ worker và semaphore.

Trong mỗi task:

1. Tính **executor queue wait** từ lúc submit;
2. Nếu đã hết deadline, không gửi HTTP;
3. Chờ semaphore tối đa **250ms** hoặc ít hơn nếu budget còn thấp;
4. Sau khi lấy permit, tính lại remaining;
5. Đặt `HttpRequest.timeout` nhỏ hơn remaining, dành 100ms margin;
6. Đọc trọn body bằng `BodyHandlers.ofByteArray()` với response nhỏ 256 bytes;
7. Release permit trong `finally` dù success, `503` hay timeout.

**Quan trọng:** Semaphore là **client-side bulkhead** do bài tự đặt, **không đo internal connection acquisition queue của JDK HttpClient**. Hai hàng chờ có thể tồn tại đồng thời.

### Code `BoundedHttpPoolClientDemo.java`

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedHttpPoolClientDemo {
    private static final URI URL = URI.create(
        "http://127.0.0.1:8099/work?delayMs=400&bytes=256"
    );

    private static final long BUDGET_NS =
        Duration.ofMillis(2400).toNanos();

    private static final Semaphore BULKHEAD =
        new Semaphore(4, true);

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    record Outcome(
        int index,
        String kind,
        int status,
        long queueMs,
        long permitWaitMs,
        long totalMs
    ) {}

    static long ms(long nanos) {
        return TimeUnit.NANOSECONDS.toMillis(
            Math.max(0, nanos)
        );
    }

    static Outcome outcome(
        int index, String kind, int status,
        long submitted, long queueMs, long permitMs
    ) {
        return new Outcome(
            index, kind, status, queueMs, permitMs,
            ms(System.nanoTime() - submitted)
        );
    }

    static Outcome one(
        int index, long submitted
    ) {
        long enteredAt = System.nanoTime();
        long queueMs = ms(enteredAt - submitted);
        long permitMs = 0;
        boolean acquired = false;

        try {
            long remaining = BUDGET_NS -
                (System.nanoTime() - submitted);

            if (remaining <=
                    TimeUnit.MILLISECONDS.toNanos(100)) {
                return outcome(
                    index, "EXPIRED_IN_QUEUE", 0,
                    submitted, queueMs, 0
                );
            }

            long maxWaitNs = Math.min(
                TimeUnit.MILLISECONDS.toNanos(250),
                remaining -
                    TimeUnit.MILLISECONDS.toNanos(100)
            );

            long waitStarted = System.nanoTime();
            acquired = BULKHEAD.tryAcquire(
                maxWaitNs, TimeUnit.NANOSECONDS
            );
            permitMs = ms(
                System.nanoTime() - waitStarted
            );

            if (!acquired) {
                return outcome(
                    index, "BULKHEAD_ACQUIRE_TIMEOUT", 0,
                    submitted, queueMs, permitMs
                );
            }

            // Hạn còn lại PHẢI tính sau queue và acquire.
            remaining = BUDGET_NS -
                (System.nanoTime() - submitted);

            long callNs = Math.min(
                TimeUnit.MILLISECONDS.toNanos(1500),
                remaining -
                    TimeUnit.MILLISECONDS.toNanos(100)
            );

            if (callNs <= 0) {
                return outcome(
                    index, "EXPIRED_AFTER_ACQUIRE", 0,
                    submitted, queueMs, permitMs
                );
            }

            HttpRequest request = HttpRequest.newBuilder()
                .uri(URL)
                .timeout(Duration.ofNanos(callNs))
                .GET()
                .build();

            HttpResponse<byte[]> response = CLIENT.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            int status = response.statusCode();
            if (status == 200 &&
                    response.body().length == 256) {
                return outcome(
                    index, "OK", status,
                    submitted, queueMs, permitMs
                );
            }

            return outcome(
                index, "HTTP_OR_BODY_ERROR", status,
                submitted, queueMs, permitMs
            );

        } catch (HttpTimeoutException error) {
            return outcome(
                index, "REQUEST_TIMEOUT", 0,
                submitted, queueMs, permitMs
            );

        } catch (IOException error) {
            return outcome(
                index, "NETWORK_ERROR", 0,
                submitted, queueMs, permitMs
            );

        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            return outcome(
                index, "INTERRUPTED", 0,
                submitted, queueMs, permitMs
            );

        } finally {
            if (acquired) BULKHEAD.release();
        }
    }

    public static void main(String[] args)
        throws Exception {
        ExecutorService executor =
            Executors.newFixedThreadPool(12);

        List<Future<Outcome>> futures =
            new ArrayList<>();

        long batchStarted = System.nanoTime();

        for (int index = 0; index < 24; index++) {
            final int requestIndex = index + 1;
            final long submitted = System.nanoTime();

            futures.add(executor.submit(
                (Callable<Outcome>)
                    () -> one(requestIndex, submitted)
            ));
        }

        int success = 0;
        int acquireTimeout = 0;
        int requestTimeout = 0;
        int other = 0;

        for (Future<Outcome> future : futures) {
            Outcome sample = future.get();

            System.out.printf(
                Locale.ROOT,
                "#%02d kind=%s status=%d "
                    + "executorQueue=%dms "
                    + "permitWait=%dms total=%dms%n",
                sample.index(), sample.kind(),
                sample.status(), sample.queueMs(),
                sample.permitWaitMs(), sample.totalMs()
            );

            switch (sample.kind()) {
                case "OK" -> success++;
                case "BULKHEAD_ACQUIRE_TIMEOUT" ->
                    acquireTimeout++;
                case "REQUEST_TIMEOUT" ->
                    requestTimeout++;
                default -> other++;
            }
        }

        executor.shutdown();

        double seconds =
            (System.nanoTime() - batchStarted)
            / 1_000_000_000.0;

        System.out.printf(
            Locale.ROOT,
            "24 requests, elapsed=%.3fs "
                + "success=%d acquire_timeout=%d "
                + "request_timeout=%d other=%d "
                + "success_RPS=%.2f%n",
            seconds, success, acquireTimeout,
            requestTimeout, other,
            success / seconds
        );
    }
}
```

### Chạy

Để `HttpPoolServerDemo.java` tiếp tục chạy ở terminal A. Trong terminal B:

```bash
java BoundedHttpPoolClientDemo.java
```

Đọc số liệu và thử đối chiếu server `/metrics`.

**Kết quả tùy scheduling, không có output cố định**: một số requests có thể lấy permit và trả `200`; những requests khác hết **bulkhead acquisition wait** trước khi network call; một số task ở executor queue có thể hết overall deadline.

### Ba mốc bắt buộc phân biệt

| Field demo | Được đo từ đâu? | Không đại diện cho |
|---|---|---|
| `executorQueueMs` | Submit task → worker thread bắt đầu chạy | Actual HTTP connection pool wait |
| `permitWaitMs` | Bắt đầu `Semaphore.tryAcquire` → acquire hoặc timeout | JDK internal connection acquisition |
| `totalMs` | Task được submit → task tạo kết quả Outcome | Browser end-user latency hoặc server handler duration |

`request.timeout` được tính bằng remaining **sau permit acquisition**, không cấp lại 2.400ms cho attempt. Khi không có permit, không mở HTTP request mới; do đó server `started` có thể nhỏ hơn 24.

### Những giới hạn của client demo

- `Executors.newFixedThreadPool(12)` có **unbounded executor queue theo loại executor**; bài chỉ submit **24 tasks**, nên số việc vẫn hữu hạn. Production nên dùng **bounded work queues** và cancellation rõ ràng.
- `Semaphore(4,true)` là công cụ admission của chính ứng dụng, **không cho biết max HTTP sockets hay streams** của `HttpClient`.
- `Outcome.status=0` là giá trị sentinel **trong object Java**, **không phải HTTP status code 0** trên wire.
- `BodyHandlers.ofByteArray()` phù hợp body **256 bytes trong demo**; với body lớn phải có size limit/streaming.
- Timeout ở Java không chắc đã hủy server work; với GET demo không có side effects. Đừng đổi thành POST thanh toán và retry không kiểm soát.
- Chạy 24 requests không đủ mẫu để đánh giá p99 production hoặc suy capacity thực của hạ tầng.

## 24. Browser Fetch: giới hạn in-flight thay vì gửi chồng requests

Browser có connection/stream scheduling riêng, phần lớn **không expose public API để ứng dụng đặt max sockets per origin**. JavaScript nên kiểm soát **số requests do ứng dụng tự phát** và thời gian còn lại, không giả định có thể đọc trực tiếp connection pool internal.

Nếu mở trang `http://127.0.0.1:8099/metrics` trong browser, có thể chạy đoạn sau ở DevTools Console; API `/work` cùng origin với trang và không cần CORS:

```javascript
async function boundedFetchDemo({
  maxInFlight = 4,
  total = 12
} = {}) {
  if (!Number.isInteger(maxInFlight) ||
      maxInFlight < 1 || maxInFlight > 4 ||
      !Number.isInteger(total) ||
      total < 1 || total > 20) {
    throw new Error("Outside safe localhost limits");
  }

  let next = 0;
  const samples = [];
  const batchStart = performance.now();

  async function worker() {
    while (true) {
      const index = next++;
      if (index >= total) return;

      const started = performance.now();

      try {
        const response = await fetch(
          "/work?delayMs=400&bytes=256",
          {
            method: "GET",
            cache: "no-store",
            signal: AbortSignal.timeout(2000)
          }
        );

        // Đọc đủ body để request thật sự hoàn tất.
        const bytes =
          (await response.arrayBuffer()).byteLength;

        samples.push({
          index,
          status: response.status,
          bytes,
          elapsedMs: performance.now() - started,
          success: response.status === 200 &&
                   bytes === 256
        });

      } catch (error) {
        samples.push({
          index,
          status: null,
          bytes: 0,
          elapsedMs: performance.now() - started,
          success: false,
          error: error?.name ?? "network error"
        });
      }
    }
  }

  await Promise.all(Array.from(
    { length: maxInFlight },
    () => worker()
  ));

  const seconds =
    (performance.now() - batchStart) / 1000;

  const successful = samples.filter(x => x.success);
  const failed = samples.length - successful.length;

  const summary = {
    attempted: samples.length,
    maxInFlight,
    success: successful.length,
    failed,
    elapsedSeconds: Number(seconds.toFixed(3)),
    successfulRps: Number(
      (successful.length / seconds).toFixed(2)
    )
  };

  console.table(summary);
  return { summary, samples };
}

await boundedFetchDemo({
  maxInFlight: 4,
  total: 12
});
```

### Đọc đúng ý nghĩa

- `maxInFlight=4` giới hạn **số promises Fetch mà code khởi động song song**, không trực tiếp giới hạn TCP/QUIC connections hay server threads.
- `await response.arrayBuffer()` tính cả body read vào client elapsed time.
- Browser có thể dùng HTTP/1.1 hoặc HTTP/2/3 tùy server; demo JDK `HttpServer` chỉ phục vụ HTTP/1.1 plain trên loopback.
- `AbortSignal.timeout(2000)` là timeout phía browser cho **mỗi GET**, không phải timeout của Java server.
- `response.status=503` là HTTP response thật; exception khi Fetch abort/network failure **không có nghĩa HTTP status 504**.
- Nếu người dùng đóng tab, backend có thể tiếp tục work tạm thời; Java server demo không phát hiện disconnect ngay trong `Thread.sleep`.

### Resource Timing để thấy connection phase

Trên một trang cùng origin, `PerformanceResourceTiming` có `domainLookupStart/End`, `connectStart/End`, `secureConnectionStart`, `requestStart` và `responseStart/End`. Nhưng khi request reuse connection, DNS/connect phases có thể có duration gần 0; **browser privacy, cache, CORS/Timing-Allow-Origin** cũng ảnh hưởng dữ liệu. Không coi `connect=0` là bằng chứng HTTP client internal pool không có hàng chờ.

## 25. `curl`: đo connection setup nhưng không luôn đo được pool acquire

`curl --write-out` có các mốc hữu ích:

```bash
curl --http1.1 --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode} new_conn=%{num_connects} dns=%{time_namelookup}s connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n' \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256'
```

| Biến | Ý nghĩa |
|---|---|
| `time_namelookup` | Mốc hoàn tất name resolving theo curl |
| `time_connect` | Mốc kết nối tới remote theo curl |
| `time_appconnect` | Mốc TLS/application handshake khi phù hợp |
| `time_starttransfer` | Mốc byte response đầu tiên |
| `time_total` | Tổng transfer theo curl |
| `num_connects` | Connections mới curl tạo trong transfer |
| `http_code` | HTTP response status nếu có |
| `exitcode` | Curl exit code, khác HTTP status |
| `size_download` | Số bytes body curl thống kê |

**Các `time_*` là cumulative milestones**, không cộng chúng với nhau để ra total. Ví dụ DNS/connect có thể nằm trong `time_starttransfer`.

### Thử reuse trong **một curl invocation**

Hai lệnh curl ở hai shell processes **không mặc định chia sẻ libcurl connection cache**. Để quan sát reuse cùng process:

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'new_conn=%{num_connects} total=%{time_total}s\n' \
  'http://127.0.0.1:8099/work?delayMs=100&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=100&bytes=256'
```

Trong điều kiện server/client giữ HTTP/1.1 connection, transfer đầu **có thể** có `num_connects=1` và transfer sau `0`. Không có output cố định: server/proxy/OS có thể đóng socket hoặc policy không reuse.

### Một lệnh thử vài requests song song có giới hạn

Nếu bản curl hỗ trợ parallel transfers:

```bash
curl --http1.1 --parallel --parallel-max 4 \
  --silent --show-error \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256' \
  --output /dev/null \
  'http://127.0.0.1:8099/work?delayMs=400&bytes=256'
```

Chỉ thử **bốn localhost requests**. Kết quả có thể mở nhiều HTTP/1.1 connections để chạy song song; với HTTP/2/3, behavior streams khác nhau. `--parallel-max` là **giới hạn của curl invocation**, không thay đổi server semaphore hoặc database pool.

### Curl không chứng minh internal acquisition wait của Java client

`curl` và `java.net.http.HttpClient` có connection management riêng. Dù curl cho biết `num_connects`, nó **không đo được queue đợi connection bên trong một Java process khác**. Cần instrumentation ở đúng client/service.

**Windows PowerShell:** một số môi trường `curl` là alias, hãy dùng `curl.exe`. Khi bỏ body, dùng `--output NUL` thay `/dev/null` của Bash.

## 26. Observability: muốn biết **pool cạn ở đâu** phải đo các pha riêng

Các câu hỏi vận hành cần trả lời:

1. Requests đang **đợi pool** hay đã gửi qua network?
2. Pool chạm **global cap**, **per-route cap** hay **stream-slot cap**?
3. Connection bận vì server xử lý lâu, body tải chậm, long polling hay do **leak**?
4. Client có đang **mở/đóng connection liên tục**?
5. Pool nào cạn trước: HTTP client, gateway upstream, server executor hay DB pool?
6. Bao nhiêu attempts bị timeout **trước khi request thực sự rời client**?

### Bảng metrics cần thiết

| Metric khái niệm | Loại | Ý nghĩa |
|---|---|---|
| `http_client_pool_active_connections` | Gauge | Connections đang hoạt động theo scope client |
| `http_client_pool_idle_connections` | Gauge | Connections rỗi trong pool |
| `http_client_pool_pending_requests` | Gauge | Requests đang đợi tài nguyên pool |
| `http_client_acquire_duration_seconds` | Histogram | Thời gian xin được lease/slot |
| `http_client_acquire_timeouts_total` | Counter | Số attempts không lấy được tài nguyên đúng hạn |
| `http_client_new_connections_total` | Counter | Connection creation/churn |
| `http_client_connection_lifetime_seconds` | Histogram | Connections sống bao lâu |
| `http_client_connection_reuse_total` | Counter | Requests dùng lại connection |
| `http_client_connect_duration_seconds` | Histogram | TCP/QUIC connect time |
| `http_client_tls_handshake_duration_seconds` | Histogram | TLS handshake |
| `http_client_in_flight_requests` | Gauge | HTTP requests đã được client phát/đang xử lý theo boundary |
| `http_client_streams_active` | Gauge | HTTP/2/3 active streams |
| `http_client_request_duration_seconds` | Histogram | Latency toàn HTTP exchange theo định nghĩa |
| `http_client_response_body_bytes` | Histogram/counter | Response size |
| `http_client_body_incomplete_total` | Counter | Header/status tới nhưng body chưa đủ |
| `server_executor_queue_depth` | Gauge | Tasks chờ được chạy ở server |
| `db_pool_active/idle/pending` | Gauges | Nút thắt ở DB pool |
| `http_requests_by_status_total` | Counter | 200/429/503/504 v.v. |
| `client_timeout_by_stage_total` | Counter | Acquire/connect/headers/body/total |
| `retry_attempts_per_operation` | Histogram | Retry amplification |

Đây là **tên metric minh họa**, không phải tất cả đều là semantic conventions mặc định của OpenTelemetry. Thực tế một JDK 17 `HttpClient` có thể **không expose đầy đủ pool metrics qua public API**. Khi không có metric nội bộ, cần instrumentation phù hợp hoặc client library khác có hook/metrics chính thức; **không đặt tên `pool_wait_ms` cho `Semaphore.tryAcquire` rồi khẳng định đó là actual pool lease time**.

### Span tracing minh họa

```text
operation_id=quote-874
route=/inventory/{sku}
client=http-client-A
protocol=http/1.1
attempt=1
executor_queue_ms=60
bulkhead_wait_ms=180
internal_pool_wait_ms=unknown
dns_ms=0
connect_ms=0
tls_ms=0
upstream_response_wait_ms=140
body_read_ms=20
http_status=200
response_body_complete=true
overall_elapsed_ms=400
```

**`internal_pool_wait_ms=unknown` là thông tin trung thực** khi library không cung cấp phép đo, tốt hơn là suy từ `total - handler` và gọi kết quả là chính xác.

### Đặt labels có kỷ luật

Phù hợp: tên service, **route template**, operation type, HTTP version, region, result class, pool name đã chuẩn hóa. Không đưa nguyên full URL với ID, user ID, request ID, access token hoặc query chứa credential vào labels — **cardinality tăng vô hạn** và rò dữ liệu.

## 27. Đọc biểu đồ: latency, throughput, pool wait và error cùng nhau

Một bảng số liệu giả định:

| Offered RPS | Successful RPS | Client p95 | Acquire p95 | Pending peak | HTTP 503 |
|---:|---:|---:|---:|---:|---:|
| 30 | 30 | 80ms | 2ms | 1 | 0 |
| 60 | 59 | 140ms | 20ms | 12 | 1 |
| 90 | 85 | 600ms | 250ms | 75 | 5 |
| 130 | 84 | 1.700ms | 900ms | 230 | 46 |

Bảng chỉ minh họa. Khi offered rate tăng từ 90 tới 130 nhưng successful RPS không tăng, acquisition wait/queue/error lại tăng, hệ thống **đã gần hoặc vượt capacity** theo workload này. Không nên tăng pool đến 1.000 mà chưa hiểu backend throughput cap và downstream queues.

### Nhầm lẫn phổ biến về p95

Nếu pool acquisition timeout đặt 200ms, những requests chậm hơn có thể **bị reject** và không xuất hiện trong latency histogram của **successful requests**. p95 của nhóm success có thể giảm mà trải nghiệm tổng xấu hơn.

Luôn xem cùng:

- Offered requests/s, completed responses/s và **successful operations/s**;
- Pool acquisition timeout counts;
- Transport errors, `429/503/504` và local timeout;
- Mean/p50/p95/p99 latency, population/cửa sổ đo;
- Active/pending/idle connections và streams;
- Response body completion và size;
- Downstream queue/DB capacity/CPU.

### In-flight requests và Little's Law phải cùng ranh giới

Không lấy **RPS ở edge CDN** chia cho **handler latency ở DB service** để tính client pool concurrency. `L=λW` chỉ dùng có nghĩa nếu `L`, `λ` và `W` đo trên **cùng system boundary**, steady state và dùng **mean**.

## 28. NGINX upstream keepalive: reuse không phải active concurrency limit

Một reverse proxy có thể **giữ upstream connections rỗi** để không mở TCP connection mới cho mọi request tới ứng dụng. Ví dụ cấu hình NGINX để **học** (không copy nguyên vào production):

```nginx
upstream local_inventory {
    server 127.0.0.1:8099;

    # Ví dụ cache tối đa 16 idle upstream connections
    # mỗi worker theo semantics/config/version NGINX.
    keepalive 16;
}

server {
    listen 8080;

    location /work {
        proxy_pass http://local_inventory;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
        proxy_send_timeout 5s;
    }
}
```

### Đọc đúng `upstream keepalive 16`

- Đây **không phải lệnh giới hạn mọi upstream requests còn tối đa 16**.
- Nó liên quan **cache số idle keepalive upstream connections** theo worker/context và semantics version.
- Active connections có thể vượt số idle cached; cần limit khác để kiểm soát concurrency/admission.
- Reverse proxy → upstream connections là **một pool khác** browser → reverse proxy connections.
- `proxy_read_timeout` thường đo **khoảng giữa các lần đọc từ upstream**, không phải total request deadline tuyệt đối.
- Nếu NGINX/gateway xếp hàng trong lúc backend đã quá tải, tăng keepalive không tự sửa DB bottleneck.

### Trong một hệ thống thực

Cần phối hợp:

1. Số NGINX workers, upstream idle cache, backend keep-alive;
2. Active connection limits và khả năng upstream drain/health;
3. Gateway request queue và overload policy;
4. Thời gian connect, read idle và overall deadline;
5. HTTP/2/3 behavior ở phía public;
6. TLS termination và connection reuse mỗi hop.

**Đừng chỉ nhìn `netstat` ở một host** rồi kết luận toàn bộ HTTP path có bao nhiêu in-flight requests. Có thể nhiều proxies/instances và multiplexed streams.

## 29. Retry storms, circuit breakers và bulkheads

Khi pool hết slot, caller có thể retry:

```text
Original requests: 100
Client retries each twice: +200 attempts
Gateway also retries upstream twice:
    total downstream attempts có thể tăng nhiều lần
```

Nếu mọi request ngay lập tức retry, **cạn connection pool trở thành sự cố kéo dài**.

### Retry đúng nguyên tắc

- **Phân loại lỗi:** acquire timeout có thể là local capacity, không giống `503` do origin; hướng xử lý có thể khác.
- **Giữ overall deadline:** mọi attempt/backoff dùng phần thời gian còn lại.
- **Exponential backoff + jitter:** giảm đồng bộ retry.
- **Retry budget/quota:** không tăng vô hạn số attempts.
- **Circuit breaker:** giảm calls tới downstream rõ ràng đang lỗi/quá tải.
- **Bulkhead:** giới hạn concurrency cho nhóm hoạt động, tránh service chậm chiếm hết tài nguyên chung.
- **Idempotency:** retry `POST`/`PATCH` có side effects cần contract phù hợp, không dựa riêng vào timeout.
- **Cancellation cleanup:** bỏ các waiters đã hết hạn để pool không bị đè bởi stale work.

### Circuit breaker không thay pool capacity

Circuit breaker quyết định **có nên thử gọi downstream** dựa trên lỗi/trạng thái; pool quản lý **tài nguyên connection/stream**. Cả hai có thể phối hợp nhưng không tương đương. Circuit breaker mở còn phải có half-open probe policy và tránh mọi clients cùng thử lại một lúc.

### Mức ưu tiên các giải pháp

1. **Ngăn leak/stuck response streams**.
2. Đo acquisition/queue/connection churn và tìm nguồn giữ slot quá lâu.
3. Đặt bounded concurrency/queue/deadline và overload behavior.
4. Tối ưu backend (DB, CPU, caching, response size) nếu là bottleneck.
5. Điều chỉnh pool size **có đo trước/sau**.
6. Thêm retry/circuit breaker/fairness đúng contract, tránh overcomplicate khi chưa biết vấn đề.

## 30. Security và isolation của connection pool

Pool có thể giữ connection có **security context**, proxy, TLS config và state:

- TLS client certificate, trust store và hostname validation;
- SNI, ALPN và HTTP/2 connection coalescing;
- Proxy credential và routing;
- Cookie manager hoặc authorization policy ở cấp client;
- Tenant-specific network policies;
- Connection authentication ở một số giao thức/triển khai.

**Không gộp connection pools của các tenants/certificates khác nhau chỉ để giảm handshake** nếu điều đó làm lẫn quyền truy cập. Một Java `HttpClient` dùng chung có thể an toàn khi requests tự cấp đúng auth headers và giữ isolation, nhưng **phải kiểm soát** cookie manager, redirects, proxies và credential sources; không tự mặc định mọi context đều chia sẻ được.

### Redirect và SSRF

Một HTTP client backend được yêu cầu fetch URL tùy ý có thể gặp SSRF. Kiểm tra origin/IP/redirect allowlist, không tự gửi bearer token sang host mới và không dựa vào connection coalescing để bỏ hostname verification.

### Load testing và giới hạn an toàn

Chỉ thử concurrency, timeout và overload trên **localhost/staging được phép**, dùng nhỏ số requests và finite budget. Không cố gây port exhaustion hoặc hàng nghìn open sockets vào dịch vụ public. Demo này cố ý dùng tối đa 24 Java GET và 12 Fetch GET.

## 31. Ma trận kiểm thử connection pool

| Ca | Cách kiểm tra | Kết quả/ý nghĩa cần xác minh |
|---|---|---|
| **A. Reuse nối tiếp** | Hai GET cùng client/process | Connection có thể được tái sử dụng khi response đủ |
| **B. New client mỗi request** | Tạo client mới vài lần trong localhost | Tăng connection churn tiềm năng |
| **C. Hết application permit** | Nhiều tasks hơn `Semaphore(4)` | `BULKHEAD_ACQUIRE_TIMEOUT` trước HTTP |
| **D. Hết server permits** | Hơn 8 `/work` active cùng lúc | Server có thể trả `503` theo policy |
| **E. Executor queue dài** | 24 tasks, 12 workers | Executor queue time khác permit wait |
| **F. Deadline hết trong queue** | Budget nhỏ, task đợi lâu | Không phát HTTP sau deadline |
| **G. Body stream chưa đóng** | Controlled bad client với response streaming | Slot/connection có thể bị giữ, cần cleanup |
| **H. Body hoàn chỉnh** | Đọc hết 256-byte response | Client coi body hợp lệ trước khi release bulkhead |
| **I. Idle connection bị đóng** | Đợi quá idle timeout trong staging | Tạo connection mới hoặc retry an toàn |
| **J. Rolling deploy** | Backend drain/GOAWAY theo cách hỗ trợ | Reconnect/cleanup không retry storm |
| **K. DNS đổi IP** | Service discovery test có kiểm soát | Pool/DNS lifecycle không giữ endpoint lỗi vô hạn |
| **L. Pool per-route** | Một route nóng, một route bình thường | Không starvation ngoài policy |
| **M. Fairness theo tenant** | Tenant A tải cao, B thấp | Quota và latency cho B còn được bảo vệ |
| **N. HTTP/2 stream cap** | Giới hạn concurrent streams trong staging | Pending stream không bị gọi sai là TCP pool leak |
| **O. HTTP/3 QUIC idle** | Đóng idle connection | Không nhầm QUIC reset với HTTP 504 |
| **P. Gateway upstream pool** | Thêm proxy giữa caller/backend | Tách client→proxy và proxy→backend timings |
| **Q. DB pool cạn** | Giới hạn DB sessions trong test | HTTP pool tăng không chữa DB pool wait |
| **R. `429` vs `503`** | Gây quota/full-work-slot trong staging | Phân loại admission policy |
| **S. Local connect timeout** | Route tới test endpoint không sẵn sàng | Không tự gọi đó là HTTP 504 |
| **T. GET timeout** | Caller timeout trước server hoàn thành | Request có thể vẫn đang chạy ở backend |
| **U. POST có side effects** | Contract idempotency/reconcile test | Không phát lại mù khi response mất |
| **V. Response body incomplete** | Ngắt stream trong staging | Không ghi success chỉ vì headers `200` |
| **W. Cache hit/miss** | So data path có/không gọi origin | RPS origin và pool saturation khác nhau |
| **X. Retry overload** | 429/503 có Retry-After, nhiều callers | Backoff/jitter không đồng bộ storm |
| **Y. Bounded load** | Dưới 24 requests localhost | Không gây ảnh hưởng ngoài phạm vi thử |

### Tiêu chuẩn đạt

Một triển khai tốt phải chứng minh rằng:

- Pool không giữ vô hạn **lease/stream** sau timeout, cancel hoặc exception;
- **Acquisition wait và queue length** có metric/giới hạn;
- Requests hết deadline **không tiếp tục gửi muộn** khi lấy được slot;
- Có overload behavior nhất quán và không tạo retry storm;
- Per-route/tenant fairness hợp lý;
- Resource use (FD, memory, CPU, TLS handshakes, DB connections) ổn định dưới tải mục tiêu;
- HTTP status thật, local errors và business outcome được phân loại riêng.

## 32. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| “Tăng pool từ 20 lên 500 chắc nhanh hơn” | Đẩy overload sang DB/backend | Đo success RPS/latency/resources, tìm bottleneck |
| Nhầm pool wait với DNS/connect | Chỉnh sai timeout/địa chỉ | Phân biệt acquire, connect và response |
| `connectTimeout` = `connectionRequestTimeout` | Không giới hạn được queue acquire | Dùng đúng timeout theo library |
| JDK `HttpClient` có `setMaxConnectionsPerRoute` | API không tồn tại trong JDK 17 public API | Dùng library/hook đúng hoặc app bulkhead |
| `Semaphore` đo được actual HTTP pool wait | Sai metric | Đặt tên `application_bulkhead_wait` |
| Không giới hạn pending queue | Tăng memory/tail latency | Bounded queue, deadline, fail-fast |
| Dùng timeout mới sau khi acquire | Vượt overall deadline | Tính remaining ngay trước call |
| Retry hết pool ngay không nghỉ | Retry storm | Bounded retries/backoff/jitter |
| Quên release permit trong error path | Tự cạn pool lâu dần | `try/finally`/structured cleanup |
| Bỏ `InputStream` chưa đóng | Giữ stream/socket resources | `try-with-resources` |
| `ofByteArray` với response hàng GB | Heap/OOM | Size cap và streaming |
| Nhiều HTTP/2 streams = nhiều TCP connections | Đo concurrency sai | Đo stream slots và connections riêng |
| HTTP/3 connections là TCP sockets | Sai protocol | Quan sát QUIC state/streams |
| Tăng HTTP pool để chữa DB pool wait | Nhiều handler block hơn | Tìm bottleneck DB/concurrency limit |
| Đếm peak concurrency làm mean `L` | Áp Little's Law sai | Dùng mean/in-flight cùng scope |
| `Connection: close` trong HTTP/2 | Sai semantics protocol | Chỉ dùng hop-by-hop đúng HTTP/1.x |
| Tắt TLS verify để giảm pool latency | Rủi ro MITM | Giữ certificate verification |
| Giữ idle sockets vô hạn | FD/memory, stale connections | Idle/max lifetime phù hợp |
| Nhầm `proxy_read_timeout` là overall deadline | Request stream có thể sống lâu hơn | Phân biệt read idle và total |
| Origin `503` = client acquire timeout | Sai nguồn lỗi | Tách HTTP status từ local exception |
| Client timeout = gateway `504` | Log sai | Ghi status 504 chỉ khi nhận thật |
| Server viết body xong = browser đã parse | Đánh success sớm | Client full-body/integrity metrics |
| Cache hit ở CDN = origin chịu được RPS tương đương | Origin có thể không được gọi | Đo edge/origin riêng |
| Bỏ requests lỗi khỏi mọi p95 | Survivorship bias | Report latency kèm errors/timeouts |
| Chạy thử port exhaustion trên production | Rủi ro outage | Chỉ staging/loopback có giới hạn |

## 33. Bài tập tự kiểm tra

**Câu 1.** HTTP connection pool dùng để giải quyết hai vấn đề gì?

**Đáp án:** Tái sử dụng connections để giảm chi phí thiết lập lại transport/TLS, đồng thời quản lý/giới hạn tài nguyên và concurrency theo policy.

**Câu 2.** Một HTTP/1.1 pool có 8 sockets, mô hình mỗi socket phục vụ một request đang mở. Tối đa có khoảng bao nhiêu requests active ở mô hình ấy?

**Đáp án:** Khoảng 8, chưa tính queue hoặc mở thêm socket. Đây không phải con số áp dụng trực tiếp cho HTTP/2/3 streams.

**Câu 3.** Một HTTP/2 connection có 100 active streams thì số TCP connections bắt buộc là 100?

**Đáp án:** Không. Có thể chỉ một TCP/TLS connection mang nhiều streams nếu giới hạn cho phép.

**Câu 4.** Acquisition timeout xảy ra trong khi pool đã hết slot. HTTP server đã chắc nhận request ấy chưa?

**Đáp án:** Chưa chắc; có thể client chưa gửi bất kỳ HTTP bytes nào. Không tự gán HTTP status.

**Câu 5.** Vì sao tăng `connectTimeout` không trực tiếp chữa tình trạng `acquire wait` dài?

**Đáp án:** Connect timeout giới hạn thiết lập connection mới; pool acquisition wait xảy ra khi chờ tài nguyên/slot, có thể chưa bắt đầu connect.

**Câu 6.** Client thấy 50 requests/s ổn định, mean thời gian một request trong hệ thống là 200ms. Little's Law dự đoán mean in-flight khoảng bao nhiêu?

**Đáp án:** `L=50×0,2=10 requests`, nếu scope và steady-state assumptions phù hợp.

**Câu 7.** Pool cho 20 exclusive slots, mean giữ slot 400ms. Throughput lý tưởng theo mô hình đơn giản xấp xỉ bao nhiêu?

**Đáp án:** `20/0,4=50 requests/s` nếu đủ tải và không có bottlenecks khác.

**Câu 8.** `maxTotal=100` và `maxPerRoute=20`, route A đang dùng 20, pool total mới dùng 25. Route A có chắc lấy được thêm 10 slots không?

**Đáp án:** Không. Per-route cap có thể đã chạm dù global cap còn nhiều.

**Câu 9.** Vì sao phải giới hạn cả pending queue, không chỉ active connections?

**Đáp án:** Queue quá dài giữ memory/context, làm latency tăng và có thể gửi stale work sau deadline, gây exhaustion.

**Câu 10.** Một body stream `ofInputStream()` được trả về nhưng code không đọc/đóng. Rủi ro?

**Đáp án:** Stream/socket resource có thể bị giữ, không release/reuse hợp lệ. Phải đóng ở mọi nhánh lỗi và thành công.

**Câu 11.** Đóng `InputStream` khi body chưa đọc hết có chắc giữ lại HTTP/1.1 socket để reuse?

**Đáp án:** Không. Library có thể hủy/đóng connection vì response chưa hoàn chỉnh, nhưng đóng giúp giải phóng resources.

**Câu 12.** `BodyHandlers.ofByteArray()` có phù hợp tải file 5 GB vào RAM mà không có cap không?

**Đáp án:** Không. Cần giới hạn byte và streaming theo contract.

**Câu 13.** Sau rolling deploy client nhận reset trên stale connection. Request GET có thể retry không?

**Đáp án:** Có thể theo retry policy idempotent, overall deadline, số attempts và backoff; không retry vô hạn.

**Câu 14.** Caller ngừng chờ HTTP request thì server backend có chắc ngừng DB query ngay không?

**Đáp án:** Không. Cancellation có thể là best effort, driver/backend có thể chưa nhận hoặc không thể rollback phần đã commit.

**Câu 15.** Trong Java demo, `Semaphore(4,true)` có nghĩa JDK internal HttpClient pool chỉ có đúng 4 TCP sockets không?

**Đáp án:** Không. Nó chỉ giới hạn số ứng dụng cho phép đi vào vùng gọi HTTP đồng thời.

**Câu 16.** `executorQueueMs=100`, `permitWaitMs=200`, server handler 50ms. Client total có thể chỉ 50ms không?

**Đáp án:** Không theo cùng operation boundary; client đã mất ít nhất phần queue+permit và còn network/response overhead.

**Câu 17.** Browser có API để tùy ý đặt “max TCP sockets = 4” của Fetch cho mọi origin không?

**Đáp án:** Không có public control phổ quát như vậy. App có thể tự giới hạn **số Fetch calls do mình phát**.

**Câu 18.** Vì sao `Connection: close` có thể giảm khả năng reuse trong HTTP/1.1?

**Đáp án:** Nó báo connection sẽ không được giữ cho exchanges tiếp theo, có thể buộc tạo TCP/TLS connection mới.

**Câu 19.** `Connection: close` có nên gửi bừa trong HTTP/2 không?

**Đáp án:** Không. Connection-specific headers không được dùng như trong HTTP/1.1.

**Câu 20.** `proxy_read_timeout` ở NGINX có chắc là tổng deadline của cả request không?

**Đáp án:** Không. Nó thường đo khoảng giữa các lần đọc upstream; cần phân biệt read-idle với total deadline.

**Câu 21.** `upstream keepalive 16` có chắc giới hạn tối đa 16 active upstream requests trên toàn NGINX không?

**Đáp án:** Không. Nó liên quan cached idle upstream connections theo scope/semantics, không phải global active concurrency cap.

**Câu 22.** Một client pool cạn mà origin trả 200 khi request thật tới. Có mâu thuẫn không?

**Đáp án:** Không. Client có thể chờ slot trước network; origin xử lý nhanh sau đó. Cần đo cả client acquire và origin handler.

**Câu 23.** HTTP 503 trả từ server và Java local acquire timeout có khác nhau không?

**Đáp án:** Có. 503 là HTTP response thật; local acquire timeout có thể không gửi HTTP request nào.

**Câu 24.** `curl exit 28` có phải HTTP status 504 không?

**Đáp án:** Không. Exit 28 là local timeout; HTTP 504 chỉ có khi gateway thực sự trả status 504.

**Câu 25.** Tăng pool HTTP lên 100 trong khi DB pool chỉ có 20, hệ quả có thể là gì?

**Đáp án:** Nhiều HTTP requests vào backend hơn nhưng chờ DB, tăng queue/tail latency/timeout, không nhất thiết tăng successful throughput.

**Câu 26.** Vì sao `HTTP/2 active_streams` quan trọng khi socket count nhỏ?

**Đáp án:** Một socket có thể mang nhiều streams; socket count không phản ánh số concurrent requests và buffer/flow-control resources.

**Câu 27.** `peakActive=8` của demo có thể thay cho mean concurrency trong `L=λW` không?

**Đáp án:** Không. Little's Law cần **mean in-flight** theo cùng boundary, không phải peak.

**Câu 28.** Nếu connection idle hết hạn theo LB, client có nên tự giữ connection đó mãi bằng mọi giá?

**Đáp án:** Không. Chọn idle/max-age policy và retries phù hợp, tránh stale sockets/connection leaks và probe storms.

**Câu 29.** Pool acquisition quá lâu, tăng TCP keepalive probe có chắc cải thiện không?

**Đáp án:** Không. Pool wait có thể do slots bận/queue, không liên quan TCP liveness; cần đo nguyên nhân.

**Câu 30.** Một CDN có cache hit 90%, số client HTTP requests tăng nhưng origin pool wait giảm. Có hợp lý không?

**Đáp án:** Có. Edge phục vụ phần lớn từ cache, giảm origin calls, nhưng phải đo cache hit/miss và origin traffic thực.

**Câu 31.** Khi pool acquire timeout, app tự động retry `POST /payments` với operation key mới có an toàn không?

**Đáp án:** Không. Request trước có thể đã xử lý/commit ở tầng khác; dùng idempotency key ổn định và reconciliation theo contract.

**Câu 32.** Muốn chứng minh pool tuning đã tốt hơn, cần theo dõi những nhóm tín hiệu nào?

**Đáp án:** Acquisition wait/pending, connections/streams, successful RPS, latency p95/p99, 429/503/504/timeout, DB queue, CPU/FD/memory và connection churn; cùng workload/response size/protocol.

## Ghi nhớ

- **Connection pool giữ các kết nối hoặc stream capacity có thể tái sử dụng**, giảm setup DNS/TCP/QUIC/TLS nhưng tạo **hàng chờ xin tài nguyên** và tiêu thụ FD/memory.
- **Pool acquisition timeout khác connect timeout, response/read timeout và overall deadline.** Không lấy được slot có thể xảy ra **trước khi gửi HTTP request**, nên không tự có HTTP status.
- **HTTP/1.1, HTTP/2 và HTTP/3 có mô hình concurrency khác nhau.** Sockets/QUIC connections, streams, threads, active handlers và user counts không tương đương.
- **Response phải có lifecycle rõ**: đọc/đóng body đúng ở thành công, lỗi, timeout và cancel. Quên đóng `InputStream` có thể làm mất capacity pool.
- **Idle timeout, max lifetime và stale connection** phải được quản lý; giữ nhiều idle sockets vô hạn cũng có chi phí, không chỉ mở connection mới.
- **Pool cap và pending queue đều phải có giới hạn**. Cần per-route/per-tenant fairness và bulkheads khi một workload có thể làm đói workload khác.
- **Không cứ tăng pool khi chậm.** Một pool lớn có thể chuyển bottleneck sang DB, CPU, gateway, ephemeral ports hoặc TLS.
- **Deadline tổng bao gồm executor queue, acquire wait và HTTP transfer**; tính lại remaining trước mỗi call/retry, không cấp lại timeout mới sau khi có slot.
- **Java 17 `HttpClient` không có public API chuẩn giống `setConnectionRequestTimeout` của một số libraries.** `Semaphore` trong demo giới hạn application concurrency, **không phải đo internal pool acquire**.
- Đo **active/idle/pending, acquire wait, new connections/s, active streams, body completion, latency, success RPS, error rate và resource usage** cùng nhau.
- Phân biệt **lỗi cục bộ** (`HttpTimeoutException`, acquire timeout, `curl exit 28`) với **HTTP response status thật** (`429`/`503`/`504`).
- Thử tải **trong môi trường được phép với finite requests**, không cố cạn file descriptor/ephemeral ports trên production.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: methods, status codes, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: cache hit, validators, 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 framing and persistent connections](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 streams, flow control, connection management](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 streams and connection lifecycle](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC transport: streams and connection state](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime())
- [MDN — HTTP connection management](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Connection_management_in_HTTP_1.x)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [NGINX — Upstream keepalive and connection management](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [curl — manpage: timing, --parallel, --max-time](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
