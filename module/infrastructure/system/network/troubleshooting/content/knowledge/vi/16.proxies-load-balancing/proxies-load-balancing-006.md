# Nhận diện keepalive không tương thích hoặc tái sử dụng kết nối đã đóng

## Mục tiêu bài học

Trong chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này tập trung vào một kiểu sự cố đặc biệt dễ đánh lừa người điều tra: **yêu cầu đầu tiên sau khoảng rỗi trả lỗi, nhưng yêu cầu thử lại ngay lại thành công**. Một proxy có thể giữ một TCP connection trong upstream pool trong khi backend, load balancer hoặc firewall/NAT trên chặng đó đã đóng hoặc quên trạng thái kết nối. Khi proxy tái sử dụng connection, lỗi có thể được chuyển thành HTTP 502/503/504, EOF, reset hay timeout.

Mục tiêu không phải “cứ thấy lỗi thì tăng keepalive timeout”. Người học cần dựng **đúng từng kết nối giữa client, proxy, LB và backend**, xác minh nơi kết nối bị đóng, phân biệt lỗi transport với HTTP/TLS/gRPC và thử nghiệm theo khoảng rỗi để đưa ra hướng xử lý có căn cứ.

Sau bài học, bạn có thể:

- Phân biệt **HTTP persistent connection**, **connection pooling**, **TCP keepalive**, **HTTP/2 PING** và **application heartbeat**.
- Vẽ riêng **downstream connection** (client → proxy) và **upstream connection** (proxy → backend), nhận diện các timeout độc lập.
- Phân tích **FIN**, **RST**, **TCP retransmission**, **silent state expiry** và các trường hợp race khi dùng lại socket.
- Đọc các nhóm chỉ số và log proxy: downstream/upstream status, connect/read time, upstream reset, connection reuse, pending requests, retry, drain/GOAWAY.
- Thực hiện phép thử **cùng một tiến trình/pool** qua nhiều khoảng rỗi, có packet capture và đối chứng kết nối mới; không nhầm hai lệnh `curl` độc lập với socket reuse.
- Đề xuất điều chỉnh **pool idle eviction**, keepalive timers, connection max age hoặc draining khi đã có bằng chứng, đánh giá ảnh hưởng tới độ trễ, tài nguyên, port và tính an toàn của retry.

**Ghi nhớ:** Một socket trong trạng thái `ESTABLISHED` hoặc đang nằm trong pool **không bảo đảm** rằng các hop trung gian còn giữ session state hay request kế tiếp sẽ hoạt động.

## 1. Tình huống khởi đầu: request đầu sau idle bị 502

Giả sử client dùng HTTPS tới gateway, gateway kết thúc TLS rồi giữ HTTP/1.1 upstream keepalive connections tới backend:

```text
          TCP/TLS A                          TCP B
Client ------------------> Reverse proxy ------------------> Backend
        HTTPS :443                         HTTP :8080
                                 |                         |
                  proxy upstream pool     backend keepalive timer
```

Trong một khoảng thời gian:

1. Client gửi `GET /health`; proxy có TCP connection B đã hoạt động và nhận response 200 từ backend.
2. Proxy trả response 200 cho client và giữ connection B trong **upstream connection pool**.
3. Sau một khoảng rỗi, backend hoặc một middlebox trên chặng B đóng/xóa state.
4. Proxy chọn connection B từ pool cho request kế tiếp, nhưng connection đó có thể đã không dùng được.
5. Proxy phát hiện EOF, RST hoặc không có ACK/response; tùy tình huống, proxy có thể retry một upstream khác hoặc trả lỗi như 502/503/504.
6. Request sau được mở trên **một TCP connection mới** có thể thành công.

Đây là **một giả thuyết thực tế**, không phải quy luật “mọi lỗi đầu tiên sau N giây đều do keepalive”. Cần kiểm tra cả thiết lập TCP mới, TLS upstream, trạng thái backend, cân bằng tải, DNS/IP và log trước khi kết luận.

### 1.1. Một response 502 chưa chỉ ra bên nào hỏng

Nếu client nhận HTTP 502 từ proxy thì kết nối client→proxy thường **đã đủ hoạt động để truyền response 502**. Vấn đề có thể là proxy→backend không kết nối được, backend reset, response upstream không hợp lệ, hoặc lỗi xử lý riêng của proxy. Không được suy ngay “TLS client lỗi” hoặc “backend chắc chắn đóng connection do idle”.

### 1.2. Dấu hiệu khiến giả thuyết stale connection đáng kiểm tra

- Chỉ request đầu sau **một khoảng không hoạt động** gặp lỗi; request thứ hai thành công.
- Lỗi xuất hiện theo cụm quanh một mốc thời gian rỗi, ví dụ 55–70 giây, thay vì ngẫu nhiên.
- Phép thử **mở TCP mới** thành công trong khi request dùng socket từ pool thất bại.
- Log có chuỗi tương đương “upstream connection closed/reset before response”; capture ghi nhận socket cũ có FIN/RST hoặc data retransmit.
- Lỗi tập trung ở một proxy instance, một backend, một tuyến NAT hoặc chỉ khi idle pool đủ lâu.

Một dấu hiệu riêng lẻ chỉ tạo **giả thuyết**; phải ghép với packet/log và trạng thái request thực.

## 2. Sơ đồ đúng: mỗi proxy có thể tạo nhiều kết nối độc lập

Một reverse proxy thường giữ ít nhất hai đoạn kết nối:

```mermaid
flowchart LR
    C["Client"] -->|"TCP A / TLS A / HTTP"| P["Reverse proxy"]
    P -->|"TCP B1 / HTTP hoặc TLS B1"| B1["Backend 1"]
    P -->|"TCP B2 / HTTP hoặc TLS B2"| B2["Backend 2"]
    P -.->|"Session/NAT state"| F["Firewall hoặc LB trung gian"]
```

Ở đây mũi tên tới firewall là **vai trò/điểm quan sát có thể có**, không có nghĩa packet luôn đi từ proxy sang backend **sau khi rẽ qua một nhánh riêng** như sơ đồ mạng vật lý. Trong incident thật, đặt firewall **trên cạnh TCP B1/B2** theo topology đã xác nhận.

### 2.1. Những đối tượng không được nhầm

| Đối tượng | Trách nhiệm | Lỗi idle liên quan |
|---|---|---|
| **Client HTTP pool** | Giữ kết nối TCP A tới proxy để request sau dùng lại | Client chọn downstream socket đã bị proxy đóng |
| **Proxy downstream listener** | Nhận TCP/TLS từ client, quản lý kết nối và HTTP streams | Proxy chủ động đóng connection rỗi; client bị EOF/race |
| **Proxy upstream pool** | Giữ TCP B tới một hoặc nhiều backend để giảm connect/TLS cost | Proxy chọn upstream socket stale, có thể trả 502 |
| **Backend server** | Đặt policy keepalive, max requests/age và xử lý request | Backend FIN/RST/close trước khi proxy không còn giữ socket |
| **L4 LB** | Chọn backend và quản lý TCP flow hoặc proxy TCP tùy mode | Idle timeout, reset, flow table expiry, failover |
| **Firewall/NAT stateful** | Áp policy và ghi mapping/session | Hết session state mà hai TCP endpoints vẫn ESTABLISHED |
| **TLS endpoint** | Bắt tay, xác thực và mã hóa | TLS termination ở proxy khác TLS upstream tới backend |

Nếu TLS kết thúc tại gateway, lỗi do proxy **tái sử dụng TCP B** không đồng nghĩa client đang trải qua **một TLS handshake mới**. Trong HTTP/2, nhiều request đồng thời có thể dùng chung TCP A; ở upstream có thể là HTTP/1.1 hoặc HTTP/2 riêng.

### 2.2. Kiểm tra 5-tuple và thời điểm

Mỗi TCP connection được nhận diện trong phạm vi mạng bởi protocol và hai cặp địa chỉ/cổng:

```text
TCP A:
  client 10.10.1.15:51432 -> proxy 203.0.113.20:443

TCP B:
  proxy 10.20.0.10:42115 -> backend 10.30.0.25:8080
```

Hai connection **không có chung TCP sequence space**. Gói FIN trên TCP B không phải FIN trên TCP A. NAT có thể thay source IP/port và làm 5-tuple quan sát tại backend khác phía proxy. Một socket local port được hệ điều hành dùng lại về sau **không chứng minh** là cùng TCP connection cũ; kiểm tra TCP SYN, sequence, timestamp và stream.

## 3. “Keepalive” có nhiều nghĩa khác nhau

Tên tùy chọn “keepalive” thường xuất hiện ở nhiều sản phẩm nhưng không phải lúc nào cũng là cùng cơ chế.

| Cơ chế | Thuộc tầng nào? | Mục tiêu | Bằng chứng cần quan sát |
|---|---|---|---|
| **HTTP/1.1 persistent connection** | HTTP | Cho phép nhiều request tuần tự trên cùng TCP socket | Connection reuse, không có TCP SYN mới giữa requests |
| **HTTP connection pool** | Client/proxy | Tái sử dụng socket và giới hạn số connection | Pool idle count, reused connection ID, eviction logs |
| **HTTP keep-alive idle timeout** | HTTP endpoint/proxy | Đóng socket sau thời gian không có HTTP activity | FIN/close event theo timestamp |
| **TCP SO_KEEPALIVE** | Kernel TCP | Gửi probe khi connection rỗi để phát hiện peer mất liên lạc | Keepalive probes/ACK, socket option và timer |
| **HTTP/2 PING** | HTTP/2 | Kiểm tra kết nối và có thể giữ activity nếu được triển khai | HTTP/2 PING/ACK, connection-level logs |
| **WebSocket ping/pong** | WebSocket | Heartbeat ở tầng giao thức | Control frames và response |
| **Application heartbeat** | Ứng dụng | Phát hiện trạng thái và tạo traffic theo thiết kế | Request/payload/ACK của heartbeat |
| **TLS session resumption** | TLS | Rút ngắn TLS handshake cho kết nối mới | TCP SYN mới và TLS resumption; không phải socket cũ |

**TCP keepalive không đồng nghĩa `Connection: keep-alive`.** HTTP/1.1 hỗ trợ kết nối persistent theo cơ chế giao thức, nhưng nó **không tự động** buộc TCP stack phát keepalive probes giữa các request. Với TCP keepalive, socket phải bật cơ chế tương ứng; chỉ có kernel sysctl mặc định chưa chứng minh mọi socket dùng tính năng đó.

### 3.1. HTTP/1.1 và header Connection

Trong HTTP/1.1, connection thường được giữ persistent nếu framing cho phép và không có yêu cầu đóng. Header `Connection: close` báo bên gửi muốn đóng sau khi trao đổi hiện tại hoàn tất, theo hành vi giao thức. Một response có `Connection: keep-alive` hoặc `Keep-Alive: timeout=...` trong một số triển khai **không phải hợp đồng bảo đảm** connection sẽ tồn tại chính xác số giây đó; peer, LB, firewall hoặc policy khác có thể kết thúc sớm.

Không gửi `Connection: keep-alive` thủ công như một “fix” khi proxy upstream pool đang stale. Cần biết bên nào đang quản lý socket, proxy đang dùng HTTP version gì, response framing đúng không và bên kia có gửi `Connection: close` hay không.

### 3.2. Header Connection là hop-by-hop

Trong HTTP/1.1, `Connection` là header **hop-by-hop**, không nên mặc định nó được forward như một end-to-end header qua mọi proxy. HTTP/2 **không cho phép các connection-specific header fields** như `Connection` theo mô hình HTTP/1.1, ngoại trừ những chi tiết quy định cụ thể cho giao thức. Không cố thêm header HTTP/1.1 vào luồng HTTP/2 để duy trì kết nối; có thể gây lỗi giao thức.

### 3.3. HTTP/2, gRPC và HTTP/3 có cơ chế khác

- **HTTP/2** multiplex nhiều stream trên một kết nối, có PING và GOAWAY. Một stream lỗi không nhất thiết đồng nghĩa TCP connection hỏng, và GOAWAY có thể biểu thị drain có trật tự.
- **gRPC native qua HTTP/2** có deadline, stream reset và final `grpc-status`. HTTP status `200` đầu stream **chưa chứng minh RPC hoàn tất**.
- **HTTP/3** chạy trên QUIC/UDP, không áp dụng trực tiếp TCP keepalive/FIN/RST. QUIC có connection idle timeout và keepalive riêng; phải đo đúng giao thức.

Trong bài này, các phép thử TCP áp dụng cho **HTTP/1.1 hoặc HTTP/2 chạy trên TCP**. Với HTTP/3, chuyển sang công cụ quan sát QUIC/UDP và log tương ứng.

## 4. Những loại timer thường gây không tương thích

Không có một “keepalive timeout” chung cho toàn hệ thống. Mỗi thiết bị có thể đo sự **rỗi** theo tiêu chí khác nhau và còn có timer khác độc lập với idle.

| Timer/cấu hình | Vị trí | Điều kiện thường được đếm | Câu hỏi khi điều tra |
|---|---|---|---|
| **Client pool idle eviction** | HTTP client | Từ khi socket được trả về pool và không được mượn | Client còn giữ socket sau khi proxy đóng không? |
| **Proxy downstream idle timeout** | Proxy listener | Không có activity từ client hoặc stream theo policy | Client còn giữ TCP A khi proxy đã đóng không? |
| **Proxy upstream idle timeout** | Proxy upstream pool | Kết nối backend không có request/byte trong khoảng policy | Proxy có định retire socket trước backend/LB không? |
| **Backend HTTP keepalive timeout** | Backend HTTP server | Thời gian chờ request kế tiếp trên một connection | Backend đã gửi FIN? Proxy đã nhận FIN chưa? |
| **L4 LB TCP idle timeout** | LB trung gian | Không có traffic làm mới flow state theo policy | LB FIN/RST hay âm thầm xóa state? |
| **NAT/firewall session timeout** | Firewall/NAT | Session không được làm mới theo chính sách thiết bị | Packet trên flow cũ bị drop hay reset? |
| **Connection maximum lifetime/age** | Client/proxy/LB/server | Tuổi đời kết nối, có thể **không phụ thuộc idle** | Có drain/close sau N phút dù traffic vẫn còn? |
| **Maximum requests/streams** | Proxy/server | Tổng số request hoặc stream trên connection | Kết nối được retire vì đạt giới hạn? |
| **Read/request/stream idle timeout** | Client/proxy/backend | Thời gian chờ dữ liệu trong một request/stream | Đây có thực sự là idle giữa hai request? |
| **TCP keepalive timers** | Kernel khi socket bật | Rỗi TCP rồi gửi probes theo khoảng thời gian | Probe có thực sự được gửi và được LB tính là activity? |
| **TLS handshake timeout** | TLS endpoint | Bắt đầu handshake mà không hoàn tất | Lỗi xảy ra ở TCP mới, không phải reuse socket? |

**Giá trị nào là “ngắn nhất”?** Một heuristic thường dùng là **retire idle socket trong pool trước khi một hop trung gian/server hết hạn**, có biên độ an toàn. Nhưng không thể chỉ tìm số nhỏ nhất trong các tài liệu: timer có thể bắt đầu ở thời điểm khác nhau, có conditional resets, còn giới hạn max-age hoặc drain độc lập. Hãy **đo thời điểm cuối cùng có traffic trong flow thật**.

### 4.1. Ví dụ giả định: ba timer không tương thích

```text
Proxy upstream pool eviction   : 120 s
Backend HTTP keepalive close   : 75 s
Stateful LB idle state expiry  : 60 s
TCP SO_KEEPALIVE on proxy       : disabled
```

Nếu proxy cố dùng lại TCP B sau 68 giây **không có gói nào**:

- Backend có thể vẫn giữ socket vì chưa đến 75 giây.
- Proxy có thể vẫn giữ socket vì chưa đến 120 giây.
- LB có thể đã xóa flow state từ giây thứ 60.
- Packet request sau idle có thể bị drop hoặc reset tùy chính sách LB; chưa có nghĩa tự động sẽ thấy HTTP 502.

Nếu backend gửi FIN ở 75 giây và proxy nhận đúng, proxy tốt thường bỏ connection khỏi pool. **Chênh lệch timeout một mình không tất yếu tạo lỗi**. Lỗi còn phụ thuộc FIN có tới proxy không, thời điểm proxy lấy socket, TCP race và cơ chế xử lý pool.

### 4.2. Timer tuyệt đối khác timer idle

Một số LB/proxy đặt **maximum connection duration**, **maximum requests**, **max stream duration** hoặc **connection drain grace period**. Một connection vẫn có traffic liên tục cũng có thể bị retire vì **tuổi đời tuyệt đối**. Nếu lỗi xảy ra đều sau 30 phút kể từ khi mở TCP, không phụ thuộc khoảng idle gần nhất, phải kiểm tra max-age thay vì chỉ `idle_timeout`.

### 4.3. Ứng dụng không gửi dữ liệu có chắc là network idle?

Có thể đang có TCP keepalive probes, HTTP/2 PING, stream khác trên cùng HTTP/2 connection hoặc WebSocket ping. Lưu lượng đó có thể làm mới timer của một số middlebox nhưng **không bảo đảm** làm mới mọi loại HTTP idle timeout. Định nghĩa “idle” phải được xác minh theo cấu hình từng hop và packet trace.

## 5. Chuỗi FIN, RST và silent drop khi tái sử dụng socket

### 5.1. Backend chủ động đóng bằng FIN

```text
Proxy upstream pool                         Backend
      | ---- HTTP request #1 ----------------> |
      | <---------------- HTTP 200 ------------ |
      |         idle                           |
      | <---------------- FIN,ACK ------------- |  backend đóng chiều gửi
      | ---- ACK ----------------------------> |
      | [proxy phát hiện close và bỏ socket]    |
      | ---- SYN mới (request #2) ------------> |
```

Đây có thể là hành vi **bình thường**. Nếu proxy nhận FIN và mở TCP mới cho request sau, không nhất thiết người dùng thấy lỗi. Nếu FIN đến **đồng thời** lúc proxy đã chọn socket cũ để gửi request, có thể xảy ra **race**: một phía đang đóng trong khi phía kia đã quyết định tái sử dụng.

FIN là cơ chế đóng có trật tự một chiều của TCP. Sau FIN, bên nhận không nên tiếp tục xem kết nối đó như socket đọc/ghi bình thường cho một HTTP request mới. Trình tự ACK/FIN hoàn chỉnh có thể thay đổi và TCP half-close có thể tồn tại.

### 5.2. Backend hoặc middlebox gửi RST

```text
Proxy                                      LB/Firewall/Backend
  | ----- data trên TCP B cũ --------------------> |
  | <----------------- RST ---------------------- |
  |  upstream reset; có thể tạo HTTP 502 cho client |
```

RST là **TCP reset**, khác với TLS alert và HTTP status. RST có IP nguồn là backend **không tự chứng minh** packet do backend physical host phát: thiết bị trung gian có thể đóng/reset thay mặt flow. Dùng capture hai điểm và logs thiết bị để quy vị trí.

Một TCP RST có thể xuất hiện do nhiều lý do, không chỉ idle timeout: gửi byte sau peer close, application abort, firewall reject hoặc session state mismatch.

### 5.3. Middlebox xóa state âm thầm

```text
Proxy                         Stateful NAT/LB                Backend
  | --- request #1 ---------------->| -------------------------> |
  | <------------------------------ |<---------------- response |
  |                 idle            |
  |                         [flow state expires]
  | --- data TCP B cũ -------------> | X  (drop)
  | --- retransmission ------------> | X
  |                 timeout/502/504 tùy proxy behavior
```

Khi state bị xóa **không có FIN/RST**, proxy và backend đều có thể giữ `ESTABLISHED` trong kernel. Đây là lý do **chỉ đọc `ss` trên proxy chưa chứng minh TCP connection còn usable**. Lúc proxy gửi data sau idle, retransmission và không có ACK có thể làm tăng độ trễ hoặc tạo HTTP 504 theo timeout ở lớp proxy.

### 5.4. Race trên HTTP/1.1 persistent connections

Một lỗi tinh vi:

```text
t=0.000  Backend trả HTTP 200 cho request #1
t=59.900 Proxy trả socket về idle pool
t=60.000 Backend idle timer quyết định gửi FIN
t=60.001 Proxy chọn socket cũ cho request #2
t=60.002 Proxy gửi bytes của request #2
t=60.003 Hai phía xử lý close/data cạnh tranh; request có thể lỗi
```

Các mốc giả định. Không thể chẩn đoán race chỉ từ “server và proxy cùng có timeout 60s”; cần **gói FIN, ACK, request bytes, timestamp, connection ID**. Ngược lại, nếu server FIN từ 40 giây trước và proxy đã ACK/loại bỏ socket đúng cách, giả thuyết pool stale không còn phù hợp cho connection đó.

## 6. Đọc triệu chứng HTTP, TLS, gRPC và transport đúng lớp

| Quan sát ở client | Bằng chứng hiện có | Giả thuyết cần kiểm tra | Chưa thể khẳng định |
|---|---|---|---|
| **HTTP 502** sau idle | Client đã nhận response 502 từ gateway/proxy | Upstream reset/EOF, bad response, TLS upstream lỗi | Chính xác backend đã đóng lúc idle |
| **HTTP 503** | Có response 503 từ một hop | Không có backend khỏe, circuit breaker, overload, local reply | 503 luôn do stale socket |
| **HTTP 504** | Gateway chờ upstream quá hạn | Silent drop, upstream read timeout, backend chậm | Upstream chưa nhận request hoặc không commit |
| **HTTP 499** trong một số nginx logs | Client đóng trước khi proxy trả | Client deadline/cancel, downstream broken connection | Client thực sự đã nhận HTTP 499 |
| **EOF / unexpected EOF** | Một luồng đóng trước khi client nhận đủ dữ liệu | FIN close, HTTP framing lỗi, upstream premature close | Luôn là timeout của LB |
| **ECONNRESET** | Có TCP reset được báo tới process | RST từ peer/middlebox, reuse race | Địa chỉ RST xác định được thiết bị tạo RST |
| **ETIMEDOUT** | Một thao tác vượt thời hạn | TCP retransmission, proxy deadline, upstream chậm | Chắc là idle; chưa biết stage |
| **gRPC UNAVAILABLE** | RPC thất bại theo client status | HTTP/2 GOAWAY/RST_STREAM, upstream connection error, backend | Có HTTP 503 từ backend |
| **gRPC DEADLINE_EXCEEDED** | Deadline RPC hết | Upstream chậm, network, proxy timeout | Backend chưa xử lý/commit |
| **HTTP 200 rồi body bị cắt** | Headers đã được gửi, transfer chưa xong | Stream reset, premature close, network | “HTTP 200” đủ chứng minh request hoàn tất |
| **TLS handshake failure trên TCP B mới** | Proxy→backend TCP mới, TLS chưa hoàn thành | SNI, trust, cert, mTLS, version/policy | Do tái sử dụng TCP connection cũ |

**Điều then chốt:** request đầu sau idle **không phải lúc nào cũng tạo TCP/TLS handshake mới**. Nếu proxy dùng một upstream socket đã ESTABLISHED, cần xem **data packet** trên socket cũ. Nếu proxy mở SYN mới, hãy điều tra TCP connect, TLS handshake, backend availability và route thay vì gắn nhãn stale reuse ngay.

### 6.1. Mã lỗi do proxy tạo cần ghép với upstream log

Một proxy có thể tạo 502 từ nhiều lỗi. Ví dụ minh họa nội dung log:

```text
2026-12-08T09:02:11+07:00 req_id=req-17
  downstream_status=502
  upstream_addr=10.30.0.25:8080
  upstream_connection_reused=true
  upstream_error="connection reset before response headers"

2026-12-08T09:02:12+07:00 req_id=req-18
  downstream_status=200
  upstream_addr=10.30.0.25:8080
  upstream_connection_reused=false
```

Đây là **log giả định**, không phải schema mặc định của nginx, Envoy hay HAProxy. Nó gợi ý stale connection nhưng chưa xác định backend hay middlebox tạo RST. Nếu sản phẩm không có trường `upstream_connection_reused`, có thể cần debug logs, connection IDs, trace/capture để chứng minh reuse.

### 6.2. Phân biệt upstream response timeout với upstream connect timeout

- **Upstream connect timeout:** proxy đang cố mở **kết nối mới** tới backend, không hoàn tất TCP connect đúng hạn.
- **Upstream TLS handshake timeout:** TCP đã connect nhưng TLS tới backend chưa hoàn tất.
- **Upstream response header/read timeout:** có thể đã gửi HTTP request và chờ response; backend có thể đang xử lý.
- **Connection pool idle timeout:** đóng/retire socket **giữa các requests**, không đồng nhất với timeout trong một request.

Nếu log nói `upstream connect timeout` và capture có SYN lặp mà không có SYN-ACK, việc giảm upstream pool idle lifetime không tự giải quyết lỗi kết nối TCP mới.

## 7. Cơ chế tái sử dụng connection phía proxy

### 7.1. HTTP/1.1 upstream pool

Một proxy có thể giữ các TCP connection từ mỗi worker/instance tới từng backend; mỗi connection phục vụ nhiều requests tuần tự. Khi kết thúc response, connection có thể được đưa vào idle pool nếu:

- Response framing hợp lệ và đã được đọc đúng.
- Hai phía cho phép persistent connection.
- Socket không bị đánh dấu đóng hoặc hỏng.
- Chưa vượt max requests, max age, pool capacity hoặc policy eviction.
- Backend chưa gửi close mà proxy đã quan sát/đang xử lý.

**Reuse không phải bảo đảm.** Một proxy có thể mở kết nối mới do pool rỗng, connection draining, backend health, thay đổi route/cluster, HTTP protocol, TLS client config hoặc policy.

### 7.2. Connection pooling theo backend

Một proxy có thể giữ pool theo **origin/upstream cluster, backend address hoặc key nội bộ**. Nếu chỉ **một backend replica** có keepalive timeout thấp hơn các replica khác, lỗi thường tập trung ở những request được route đến replica đó, không nhất thiết ở toàn bộ service.

Ví dụ:

```text
Proxy upstream pool:
  backend A 10.30.0.25:8080 -> idle sockets: 12
  backend B 10.30.0.26:8080 -> idle sockets: 14

Backend A policy: close idle after 30 s
Backend B policy: close idle after 90 s
Proxy pool policy: retire after 120 s
```

Nếu lỗi chỉ xuất hiện khi chọn A sau 35–60 s idle, cần xác minh logs/capture A trước khi điều chỉnh tất cả replica. Một frontend load balancer còn có thể chọn backend theo sticky session, consistent hash hoặc health state, làm xác suất lỗi không đều.

### 7.3. Connection draining khi deploy hoặc failover

Khi proxy/backend rolling restart, đổi endpoint hoặc chuyển LB route, các connection cũ có thể bị đóng có chủ đích. Những dấu hiệu:

- Lỗi cụm theo thời điểm deploy, scale down hoặc LB failover.
- FIN/RST xuất hiện khi pod/instance rời pool.
- Request đang chạy bị cắt, hoặc HTTP/2 có GOAWAY.
- Backend health check thay đổi, connection max age hoặc drain timeout đến ngưỡng.

Đây là vấn đề **lifecycle/draining**, không nhất thiết “idle timeout quá ngắn”. Hãy ghép timestamp deployment, pod termination, drain grace period, readiness và error rate. Một cơ chế drain hợp lý cần ngăn nhận request mới, cho request đang chạy hoàn tất khi phù hợp và xử lý connection mới đúng chính sách.

### 7.4. Forward proxy và CONNECT tunnel

Với HTTPS qua explicit forward proxy:

```text
Client --TCP tới forward proxy:3128--> Proxy --TCP tới origin:443--> Origin
            CONNECT origin:443
            TLS trong tunnel nếu không bị intercept
```

Nếu proxy tạo tunnel TCP riêng tới origin, idle timeout có thể thuộc **downstream client↔proxy** hoặc **upstream proxy↔origin**. Nếu proxy làm TLS interception, còn có **hai TLS sessions độc lập**. Không nhầm HTTPS hostname với IP đích TCP đầu tiên của client. Khi vẽ, ghi rõ ai DNS-resolve origin và ai terminate TLS.

## 8. HTTP/2 và gRPC: multiplexing và GOAWAY thay đổi cách đọc

### 8.1. Một TCP connection có nhiều HTTP/2 streams

```text
Client ---- TCP/TLS/HTTP2 connection ---- Proxy
                 | Stream 1: GET A
                 | Stream 3: GET B
                 | Stream 5: gRPC call C
```

Các stream có thể hoạt động đồng thời trên cùng một TCP/TLS connection. Một HTTP/2 stream bị `RST_STREAM` **không đồng nghĩa** TCP connection đã đóng; ngược lại, TCP RST có thể cắt nhiều stream cùng lúc. Việc một stream còn hoạt động cũng có thể khiến L4 timer không coi connection là idle, dù một stream khác đã chờ dữ liệu lâu.

### 8.2. GOAWAY khác RST

**GOAWAY** báo một peer HTTP/2 không nhận thêm stream mới trên connection tương ứng, kèm thông tin last stream ID; client/proxy có thể tạo connection mới cho streams tiếp theo. GOAWAY thường dùng trong graceful shutdown/drain; không tự chứng minh lỗi packet loss.

**RST_STREAM** kết thúc một stream cụ thể, có mã lỗi HTTP/2. Client gRPC có thể chuyển thành status như UNAVAILABLE tùy ngữ cảnh; cần đọc final `grpc-status` nếu có, stream error và logs. Không mặc định `HTTP :status 200` là RPC thành công.

### 8.3. HTTP/2 PING và keepalive enforcement

Một HTTP/2 PING có thể tạo traffic ở connection-level và giúp phát hiện peer không phản hồi. Tuy nhiên:

- PING không phải HTTP request hoặc bằng chứng backend business handler khỏe.
- Một số servers/proxies giới hạn **tần suất PING**, đặc biệt khi không có active streams; gửi quá nhiều có thể dẫn tới GOAWAY hoặc đóng connection.
- Connection-level idle timeout, **stream idle timeout** và **max connection duration** là các timer riêng.
- Một proxy terminate HTTP/2 xuống upstream HTTP/1.1 không chuyển PING của client thành keepalive trên TCP upstream theo kiểu tự động.

Không giải quyết mọi lỗi bằng cách bật PING mỗi giây. Phải xem chính sách và log của hai đầu.

### 8.4. HTTP/3/QUIC

HTTP/3 dùng QUIC/UDP; các thông số idle timeout, PING và connection migration thuộc QUIC. Nếu client và LB dùng HTTP/3, capture `tcp port 443` không đủ. Quan sát UDP/443, QUIC connection IDs, negotiated transport parameters, HTTP/3 logs và cơ chế fallback; không áp đặt TCP FIN/RST lên QUIC.

## 9. Quan sát ở phía client: thành công của TCP/TLS không đồng nghĩa upstream tốt

### 9.1. Kiểm tra endpoint và proxy đang dùng

Trên Linux:

```bash
# Xác nhận DNS qua resolver của hệ thống phù hợp.
getent ahosts api.example.com

# Kiểm tra IP đích và đường đi nếu app không dùng explicit proxy.
ip -4 route get 203.0.113.20

# Kiểm tra proxy environment nếu được phép xem và đã che secret.
env | grep -i '_proxy'

# TCP connect mới tới frontend.
nc -vz -w 3 203.0.113.20 443

# Quan sát kết nối HTTPS và status của frontend.
curl -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

Các phép thử này nhằm xác định kết nối **client→proxy/LB** đang hoạt động. Nếu lỗi nằm ở **proxy→backend**, kiểm tra `nc` từ laptop tới frontend có thể vẫn hoàn toàn thành công.

### 9.2. Cố định IP mà giữ SNI và Host

```bash
# Kiểm tra cùng hostname TLS/HTTP nhưng kết nối tới một IP frontend cụ thể.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/health
```

Dùng để tránh nhầm các lần thử trúng nhiều VIP/CDN khác nhau. Tuy nhiên, nếu client đang dùng **HTTP proxy**, `--resolve` có thể không buộc connection trực tiếp tới IP origin; cần đọc `curl -v` và chính sách proxy. Không dùng `-k`/`--insecure` như fix cho vấn đề TLS.

### 9.3. Đo DNS/TCP/TLS/HTTP bằng curl

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
```

Các mốc là **thời gian tích lũy**, không cộng các số với nhau. Một request được proxy xử lý có HTTP status 502/504 và thời gian lớn ở chờ upstream, nhưng client TCP connect/TLS có thể nhanh. Nếu cùng TCP connection được tái sử dụng, mốc connect/TLS có thể không phản ánh một handshake mới.

**Lưu ý:** Hai lần gọi `curl` từ **hai tiến trình riêng** thường không chia sẻ HTTP connection pool. Điều đó **không kiểm tra được đúng lỗi proxy/client reuse** nếu nguyên nhân chỉ xuất hiện khi một tiến trình giữ socket lâu.

## 10. Quan sát TCP socket và packet ở đúng chặng

### 10.1. Đọc trạng thái socket, không kết luận quá mức

```bash
# Xem TCP connections trên host/netns của proxy, nếu có quyền.
ss -tan

# ESTABLISHED kèm timer, process và thông số TCP khi được phép.
ss -tinop state established

# Nhìn các socket tới một backend và cổng đã biết.
ss -tn 'dst 10.30.0.25 and dport = :8080'

# Các trạng thái có thể chỉ ra close lifecycle.
ss -tan state close-wait
ss -tan state time-wait
```

Nếu proxy chạy trong container/Pod, cần xem từ đúng **network namespace**. `ESTAB` ở proxy không chứng minh LB/NAT còn session state; `CLOSE_WAIT` lâu không giảm có thể gợi ý ứng dụng chưa đóng sau khi nhận FIN; `TIME_WAIT` nhiều có thể bình thường khi mở/đóng nhiều connection. Không xóa socket khi chưa thu bằng chứng.

### 10.2. Bắt TCP upstream và downstream riêng

Giả sử proxy có interface `eth0`, backend IP `10.30.0.25:8080`, frontend VIP `203.0.113.20:443`. Bắt **đúng giao diện/namespace và flow thực**:

```bash
# Capture upstream giữa proxy và backend: bắt trước request đầu.
sudo tcpdump -ni eth0 -s 0 -w proxy-upstream.pcap \
  'host 10.30.0.25 and tcp port 8080'

# Capture client-facing HTTPS ở point có thể quan sát.
sudo tcpdump -ni eth0 -s 0 -w proxy-downstream.pcap \
  'host 203.0.113.20 and tcp port 443'

# Đọc FIN/RST trên upstream connection.
tcpdump -nn -tttt -r proxy-upstream.pcap \
  'tcp[tcpflags] & (tcp-fin|tcp-rst) != 0'

# Đọc TCP SYN để thấy proxy mở connection mới.
tcpdump -nn -tttt -r proxy-upstream.pcap \
  'tcp[tcpflags] & tcp-syn != 0'
```

**Điều chỉnh bộ lọc theo thực tế:** Nếu VIP nằm ngay trên proxy, lọc `host VIP` ở phía proxy có thể không phản ánh toàn bộ downstream peers như tưởng tượng; hãy xác định địa chỉ source/destination từ `ss` và route, rồi lọc bằng địa chỉ client/peer đúng. Nếu dùng NAT hoặc sidecar, chặng upstream có thể dùng IP/cổng khác. Capture chỉ ở proxy không đủ để xác định middlebox nào tạo RST/drop; cần capture đầu backend và flow logs khi có quyền.

### 10.3. Các dấu hiệu quan trọng trong Wireshark

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.keep_alive
tcp.stream == 5
```

Với một stream cụ thể:

1. Tìm SYN/SYN-ACK/ACK, ghi 4-tuple và TCP stream ID.
2. Xác định response cuối trước idle và thời điểm byte/ACK cuối thực tế.
3. Kiểm tra FIN/RST trong khoảng idle, hướng gửi và ACK tương ứng.
4. Quan sát **request đầu sau idle**: nó đi trên stream cũ hay có SYN tạo stream mới?
5. Nếu data retransmit, xem ACK có đến và flow có đi qua NAT/LB không.
6. Ghép request timestamp/connection ID với log proxy và backend.

Một số filter TCP analysis là **heuristics**: mất gói trong capture, TCP segmentation offload, retransmission/packet reordering có thể làm Wireshark gắn nhãn không đầy đủ. Đừng coi một nhãn phân tích tự nó là kết luận nguyên nhân.

### 10.4. Lọc gói qua middlebox: chú ý ICMP từ router

Khi nghi PMTUD, path changes hoặc lỗi tại router, có thể lưu TCP và ICMP liên quan ở thời gian ngắn:

```bash
sudo tcpdump -ni eth0 -s 0 -w upstream-path.pcap \
  '(host 10.30.0.25 and tcp port 8080) or icmp'
```

Lý do giữ `icmp` rộng: ICMP error từ **router trung gian** có thể có IP nguồn khác IP backend. Nếu lọc `host backend and icmp` có thể bỏ sót ICMP cần đọc. Với IPv6 bổ sung `icmp6` và kiểm tra ICMPv6 Packet Too Big, không đồng nhất IPv4/IPv6.

### 10.5. Đối chiếu capture hai phía

```text
Proxy capture P               LB/Firewall                 Backend capture B
     | data TCP cũ ------------>|                              |
     |                           | ---- forwarded? -----------> |
     |                           | <--------- ACK/FIN/RST? -----|
     | <----- nhận gì? -----------|                              |
```

Ví dụ:

- **P thấy gửi data, B không thấy**: chia đoạn proxy→backend, kiểm tra firewall/NAT/route/filter.
- **B thấy data, trả RST**: backend có thể reset; cần log ứng dụng/listener và tình trạng socket.
- **B đã gửi FIN trong idle, P không thấy FIN**: kiểm tra middlebox/đường về/capture.
- **P thấy FIN và ACK đúng trước khi request mới**: xem proxy có loại socket khỏi pool không; có thể request sau là connection khác.
- **P mở SYN mới, SYN không được ACK**: nghi upstream connect/path, không phải reuse socket cũ trên lần thử đó.

Đồng bộ giờ và ghi NAT tuple giữa hai điểm. **Có packet tới một endpoint không chứng minh ứng dụng đã xử lý payload**; đọc tiếp log HTTP/gRPC/backend.

## 11. Đọc proxy logs mà không suy diễn theo tên sản phẩm

Proxy/ingress/LB có thể cung cấp access logs, error logs, metrics và debug connection logs. Tên trường và nội dung khác theo **nghiệp vụ triển khai, phiên bản và cấu hình**, nên bảng sau là **khung tìm kiếm**, không phải schema bắt buộc.

| Thông tin cần lấy | Tại sao quan trọng | Bằng chứng nên ghép |
|---|---|---|
| Downstream status, response flags | Client có nhận 200/502/503/504 hay connection bị reset? | Client `curl`/HTTP logs và request ID |
| Upstream address / cluster / backend instance | Request đi backend nào? | DNS/LB mapping, backend logs |
| Upstream connect time | Có tốn thời gian mở TCP/TLS mới? | SYN/SYN-ACK và TLS handshake ở proxy |
| Upstream response/header time | Backend có trả response kịp hạn không? | Backend processing trace |
| Upstream connect/reset/EOF reason | Lỗi trước response hay sau khi stream đã bắt đầu? | FIN/RST/ACK/retransmission PCAP |
| Connection ID/reused flag | Có phải socket cũ bị mượn lại? | TCP stream/SYN mới |
| Retry count/attempts | Gateway có retry đến backend khác không? | Trace IDs, từng upstream address/status |
| Pending pool requests/active connections | Pool bị cạn, queue lớn hoặc circuit breaker hoạt động? | Proxy metrics, concurrency |
| Drain/GOAWAY/deploy events | Backend/ingress có thay đổi connection lifecycle không? | Release/controller logs |
| Timeout settings hiệu lực | Upstream idle, downstream idle, max age, request/read time | Config của đúng instance và version |

### 11.1. Nhóm thông điệp lỗi thường hữu ích

Các log thực tế có thể có ý tương đương:

- “upstream prematurely closed connection”
- “upstream reset before response headers”
- “connection reset by peer”
- “upstream connect error”
- “read timeout waiting for response headers”
- “no healthy upstream”
- “upstream TLS handshake failure”

Đây là **những diễn đạt ví dụ**, không bảo đảm string chính xác trên từng sản phẩm. “Prematurely closed” còn có thể do backend crash, graceful shutdown, response framing sai hoặc application close trong request; không chỉ do idle mismatch.

### 11.2. Đặc thù nginx, Envoy, HAProxy

- **nginx:** thường có các khái niệm upstream keepalive connections, các ngưỡng số request/thời gian giữ kết nối, và timeout đọc/ghi riêng; logs có thể ghi upstream address/status/timing khi đã cấu hình. Đừng nhầm `proxy_read_timeout` với thời gian giữ **socket idle giữa hai requests**.
- **Envoy:** thường phân biệt downstream/upstream connection pools, connection idle, stream idle, max connection duration, circuit breaker và HTTP/2 GOAWAY; cần đọc config **effective** của listener/cluster/route đang dùng.
- **HAProxy:** cấu hình timeout có thể phân biệt client/server/connect và HTTP keepalive; termination state, backend/server và các timer log giúp phân loại lỗi. Ý nghĩa từng tham số tùy mode TCP/HTTP và version.

Không copy tên một option từ sản phẩm này sang sản phẩm khác mà không kiểm tra phiên bản/chế độ đang chạy. Bài này dùng **phân loại theo hành vi**, không đưa các giá trị mặc định giả định cho mọi vendor.

## 12. Thí nghiệm tái hiện: phải duy trì cùng connection pool

### 12.1. Hai lệnh curl riêng biệt không phải phép thử socket reuse

```bash
curl -v https://api.example.com/health
# chờ 70 giây
curl -v https://api.example.com/health
```

Hai tiến trình `curl` thông thường **không chia sẻ TCP pool**. Nếu cả hai thành công, không thể kết luận client/proxy không có stale sockets. Đồng thời, lỗi **proxy upstream pool** vẫn có thể tái hiện ngay cả khi client mở TCP mới mỗi lần, vì proxy pool là **độc lập**.

### 12.2. Hai URL trong một tiến trình curl kiểm tra reuse tức thời

```bash
# Trong cùng một tiến trình curl, có cơ hội tái sử dụng kết nối frontend.
curl --http1.1 -v \
  https://api.example.com/health \
  https://api.example.com/status
```

Verbose log có thể cho biết kết nối frontend được reuse tùy phiên bản curl và response server; nhưng hai lần gọi gần nhau **không thử được ngưỡng idle 60 giây**. Hơn nữa, reuse **frontend** chưa chứng minh proxy đã reuse **upstream**. Cần log/capture proxy→backend.

### 12.3. Ví dụ Node.js kiểm tra client-side keepalive trong lab

Đoạn minh họa sau chạy nhiều GET tuần tự bằng một `https.Agent`, chờ các khoảng nhất định giữa requests. **Đây là ví dụ để người học tự chạy trên endpoint được cấp phép; worker không thực thi mã**.

```javascript
const https = require('https');

const agent = new https.Agent({
  keepAlive: true,
  maxSockets: 1,
  maxFreeSockets: 1
});
const url = 'https://api.example.com/health';

const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

function getOnce() {
  return new Promise(resolve => {
    const started = Date.now();
    const req = https.get(url, { agent, timeout: 8000 }, res => {
      const localPort = req.socket && req.socket.localPort;
      res.resume(); // Đọc hết body để socket có thể quay lại pool.
      res.on('end', () => resolve({
        httpStatus: res.statusCode,
        reusedSocket: req.reusedSocket,
        localPort,
        elapsedMs: Date.now() - started
      }));
      res.on('error', error => resolve({ error: error.code || error.message }));
    });
    req.on('timeout', () => req.destroy(new Error('client timeout')));
    req.on('error', error => resolve({
      error: error.code || error.message,
      reusedSocket: req.reusedSocket,
      elapsedMs: Date.now() - started
    }));
  });
}

(async () => {
  for (const idleMs of [0, 5000, 30000, 55000, 70000]) {
    if (idleMs > 0) await delay(idleMs);
    const result = await getOnce();
    console.log({ idleMs, at: new Date().toISOString(), ...result });
  }
})().catch(console.error).finally(() => agent.destroy());
```

**Diễn giải đúng:**

- `req.reusedSocket` cho biết Node coi request đang dùng socket được reuse; không thay thế packet capture khi cần định danh stream.
- `localPort` giúp đối chiếu socket, nhưng port có thể được tái sử dụng về sau; xem thêm SYN/TCP sequence.
- Nếu server gửi FIN và agent loại socket đúng cách, nó có thể mở TCP mới và **không có lỗi** sau khoảng rỗi. Đây là kết quả bình thường.
- Nếu socket bị stale do middlebox im lặng xóa state, lỗi có thể là timeout/retransmission hoặc reset.
- `idleMs` trong ví dụ là thời gian **đợi trước lần gọi tiếp**, không đo bằng timestamp của gói cuối trong flow thật.
- Kết quả phụ thuộc Node version, Agent options, HTTP version, TLS và policy pool. Nếu thực tế Node retire socket sớm, phép thử sẽ không chứng minh lỗi upstream pool.
- Dùng endpoint đọc dữ liệu và giới hạn QPS; **không tự retry POST ghi dữ liệu**.

### 12.4. Thử cả hai phía của reverse proxy

Để kiểm tra stale **upstream** socket, dùng một client sinh request với khoảng nghỉ kiểm soát, đồng thời:

1. Ghi request/trace IDs tại client.
2. Ở proxy, bật/thu các trường logs đã được phê duyệt về upstream connection ID, backend, reuse/connection creation và error.
3. Bắt gói trên cạnh proxy→backend từ **trước request #1**, qua idle, tới request #2.
4. Xác nhận request #2 sử dụng **cùng TCP B** hay có SYN mới.
5. So sánh với trường hợp **proxy chủ động mở upstream connection mới** khi được phép trong lab, tránh thay production config chưa có chứng cứ.
6. Lặp lại nhiều khoảng (ví dụ 5, 30, 55, 65, 90 giây) và nhiều attempts tại mỗi mức.
7. Ghi **p50/p95/p99 latency, HTTP status, packet loss, retries và backend instance**, không chỉ một lần thành công.

Nếu retry tự động của proxy khiến client nhận 200, **một upstream failure có thể bị che**. Cần logs từng attempt để biết có stale connection dù user-facing error rate thấp.

### 12.5. Kiểm tra ngưỡng bằng phương pháp phân biệt giả thuyết

Giả sử quan sát:

```text
Idle 5s   : 0/20 lỗi, reuse=yes
Idle 30s  : 0/20 lỗi, reuse=yes
Idle 55s  : 0/20 lỗi, reuse=yes
Idle 65s  : 12/20 lỗi, reuse=yes
Idle 90s  : 14/20 lỗi, reuse=yes
Fresh TCP : 0/20 lỗi, reuse=no
```

Dữ liệu giả định gợi ý một timer khoảng 60 giây đang ảnh hưởng **connection cũ**. Nhưng vẫn cần log/capture để phân biệt:

- LB/NAT flow state hết hạn.
- Server keepalive FIN mà proxy không thấy/không xử lý đúng.
- Connection max-age hoặc draining xảy ra cùng thời điểm.
- Proxy upstream pool giữ stale socket vì race.
- Ứng dụng có idle job/heartbeat khiến các kết nối không có cùng tuổi thực.

## 13. Phân loại lỗi từ packet trace sau idle

### 13.1. Mẫu A: FIN trước request và proxy mở TCP mới

```text
09:00:00  TCP B: HTTP 200 complete
09:01:00  TCP B: backend -> proxy FIN,ACK
09:01:00  TCP B: proxy -> backend ACK
09:01:05  Proxy -> backend SYN (new TCP B2)
09:01:05  TCP B2: SYN,ACK, ACK
09:01:06  HTTP response 200
```

**Kết luận:** Backend đã đóng idle connection có trật tự; proxy đã không dùng nó cho request sau. Không có bằng chứng stale reuse gây lỗi trong lượt đo. Nếu người dùng vẫn gặp lỗi, tìm connection khác hoặc lớp khác.

### 13.2. Mẫu B: request sau idle trên stream cũ bị RST

```text
09:00:00  TCP B: HTTP 200 complete
09:01:05  TCP B: proxy -> backend application bytes
09:01:05  TCP B: proxy <- RST (source IP appears backend)
09:01:05  Proxy -> client HTTP 502
09:01:06  New TCP B2 -> backend; request returns HTTP 200
```

**Kết luận:** Có bằng chứng request dùng TCP B cũ nhận reset, và kết nối mới thành công. Chưa xác định **backend hay middlebox** tạo RST; cần capture cuối backend, firewall/NAT session logs và proxy behavior.

### 13.3. Mẫu C: silent drop, retransmissions, proxy timeout

```text
09:00:00  TCP B: HTTP 200 complete
09:01:06  TCP B: proxy -> backend application bytes
09:01:07  TCP B: retransmission
09:01:09  TCP B: retransmission
09:01:16  Proxy -> client HTTP 504
```

**Kết luận:** Data trên connection B cũ **không được xác nhận kịp** tại proxy, có thể do middlebox silent drop, lỗi route/đường về, packet loss hoặc backend không phản hồi. Không quy ngay “idle timeout” nếu chưa biết timing và session state.

### 13.4. Mẫu D: SYN mới thất bại

```text
09:01:05  Proxy -> backend SYN
09:01:06  SYN retransmission
09:01:08  SYN retransmission
09:01:10  Proxy reports upstream connect timeout
```

**Kết luận:** Lượt này không phải lỗi **tái sử dụng TCP B** vì proxy đã mở connection mới. Cần route/firewall/listener/LB health/đường về, có thể cùng xảy ra sau failover hoặc backend drain.

### 13.5. Mẫu E: TLS upstream failure trên connection mới

```text
TCP B2: SYN -> SYN,ACK -> ACK
TLS B2: ClientHello -> TLS alert / handshake timeout
Proxy -> client HTTP 502
```

**Kết luận:** TCP mới đã kết nối, lỗi nằm trong TLS B2 hoặc đường gói handshake, không phải HTTP/1.1 upstream socket cũ stale. Kiểm tra SNI, chứng chỉ/trust, mTLS, TLS version/cipher, packet loss và proxy TLS config.

## 14. Các hướng xử lý và mặt trái cần đánh giá

Không thay đổi ngưỡng keepalive chỉ vì thấy hai con số lệch nhau. Lựa chọn phụ thuộc **nguyên nhân đã xác nhận**, mức tải và kiến trúc.

### 14.1. Retire pooled sockets sớm hơn timer thấp nhất có hiệu lực

Nếu chứng minh LB/NAT quên flow sau 60 giây và proxy vẫn tái sử dụng ở 70 giây, một lựa chọn là **evict upstream idle connection trước 60 giây, có biên độ an toàn**, để request mới mở TCP mới thay vì dùng flow stale.

Phải xác minh:

- Timer LB/NAT có bắt đầu từ packet nào?
- Có TCP keepalive/heartbeat/reset timer không?
- Proxy có nhiều worker với pool độc lập không?
- Backend có max age/request count hoặc drain policy khác không?
- Chỉnh đúng **upstream idle pool** thay vì nhầm **request/read timeout** không?

Giảm pool lifetime có thể tăng **TCP SYN rate, TLS handshakes, CPU, file descriptors, NAT entries, TIME_WAIT và nguy cơ ephemeral port exhaustion**. Do đó phải đo trước–sau.

### 14.2. Đồng bộ lifecycle của proxy và backend

Nếu backend chủ động FIN trước khi proxy retire, việc proxy nhận FIN và loại socket đúng cách thường là bình thường. Nếu FIN race tạo lỗi, xem:

- Proxy/client library version và cách xử lý socket close.
- Có stale connection validation khi mượn từ pool không?
- Keepalive request/age limit ở backend và proxy có phù hợp không?
- Có cơ chế connection draining khi deploy/failover không?

Một giải pháp tốt là **đảm bảo proxy không phân phối request mới lên connection đang draining/closed**, không phải bắt mọi bên giữ socket vô hạn.

### 14.3. TCP keepalive, HTTP/2 PING và heartbeat

Nếu middlebox hỗ trợ refresh state bằng traffic và hệ thống cần connection dài, có thể cân nhắc TCP keepalive hoặc heartbeat **trên đúng socket/connection**. Tuy nhiên:

- Kernel defaults có thể quá dài so với LB idle timer.
- Không phải socket nào cũng bật `SO_KEEPALIVE`.
- Một LB/firewall có thể không coi keepalive probe là hoạt động làm mới HTTP idle timeout.
- HTTP/2 PING quá thường xuyên có thể bị peer từ chối theo chính sách.
- Heartbeat có thể tăng QPS/tải và không đại diện business readiness.

Chỉ dùng khi **đường đi và policy cho phép**, và có số liệu xác minh.

### 14.4. Retry là cơ chế khắc phục có điều kiện

Proxy có thể tự retry khi gặp upstream reset trước khi nhận response. Nhưng **không được coi retry luôn an toàn**:

- Với GET/read-only request, retry có kiểm soát thường dễ chấp nhận hơn nếu hệ thống cho phép.
- Với POST/PUT hoặc RPC ghi dữ liệu, một timeout không chứng minh backend chưa nhận/commit. Cần idempotency key, transaction ID, deduplication hoặc policy retry theo semantics.
- Nếu proxy đã forward request body mà không biết backend đã xử lý đến đâu, retry có thể gây **thực thi hai lần**.
- Với streaming/WebSocket/gRPC bidi, một số message đã được gửi/nhận, retry toàn stream có thể không có ý nghĩa và gây trùng.

Log **attempt IDs**, upstream address mỗi lượt, và kết quả nghiệp vụ cuối cùng để đánh giá.

### 14.5. Tăng timeout không phải miễn phí

Tăng idle timeout ở proxy/LB/backend có thể giữ nhiều file descriptors, connection states, memory và NAT table entries; tốn tài nguyên trong tải cao. Tăng read timeout có thể che ứng dụng chậm và kéo dài latency của người dùng. Giảm timeout quá thấp làm connection churn, tăng TCP/TLS cost. Thiết kế nên dựa trên **mục tiêu phục vụ, traffic profile, nguồn lực và cơ chế drain**, không theo một “giá trị tốt nhất” chung.

## 15. Quy trình chẩn đoán chuẩn

### Bước 1 — Chốt một symptom cụ thể

Ghi rằng “request đầu sau 60–90 giây idle đôi lúc trả 502; retry ngay thành công”, kèm client, URL/method, HTTP version, request ID, khoảng rỗi thực và tỷ lệ lỗi. Không gọi chung “mạng chậm”.

### Bước 2 — Vẽ từng connection và điểm termination

Xác định downstream TCP/TLS A, upstream TCP/TLS B, LB/firewall/NAT trên từng cạnh và backend. Nếu có forward proxy, service mesh sidecar, ingress hoặc mTLS, vẽ rõ connection mới ở mỗi nơi. Không đo proxy→backend bằng route từ laptop rồi cho đó là cùng flow.

### Bước 3 — Thu timeout và lifecycle có hiệu lực

Ghi client pool eviction, proxy downstream/upstream idle, backend keepalive, LB/NAT state expiry, max age, max requests, drain grace period và request/read deadline. Ghi **đơn vị**, điều kiện reset timer và nguồn config; để trống nếu chưa biết.

### Bước 4 — Xác nhận request có thật reuse hay không

Lấy proxy connection ID/log reused flag, `ss` và PCAP. Xem request sau idle có gửi trên cùng TCP stream B không, có SYN mới không. **Chỉ khi có bằng chứng reuse** mới ưu tiên stale pooled connection cho lượt đo đó.

### Bước 5 — Tìm FIN/RST/drop trong đúng khoảng rỗi

Bắt từ trước request đầu tới sau request lỗi. Xác định packet cuối, FIN/RST, hướng, retransmission, connection state và ACK. Đọc packet hai phía và NAT mapping nếu cần để xác định chặng lỗi.

### Bước 6 — So sánh với kết nối mới và backend khác

Cùng client/source/network, cùng IP/backend/HTTP version/TLS profile khi có thể, thử fresh TCP và các khoảng idle khác. Nếu lỗi chỉ ở backend A, xem policy/timeouts A; nếu lỗi toàn bộ, xem LB/proxy/egress.

### Bước 7 — Kiểm tra HTTP/gRPC và nghiệp vụ

Client đã nhận HTTP 502/503/504 hay không? gRPC final status là gì, có HTTP/2 stream reset/GOAWAY không? Backend đã nhận/commit request chưa? Phân biệt transport, protocol và domain outcomes.

### Bước 8 — Hình thành giả thuyết có thể bác bỏ

Ví dụ: “LB xóa flow B ở 60 giây; proxy pool giữ B 120 giây; sau 65 giây packet trên stream B bị drop, fresh TCP B2 thành công.” **Dự đoán kiểm chứng:** LB session logs có expiry, capture phía backend không thấy packet trên flow cũ; hạ pool idle dưới 60 giây trong lab sẽ làm request sau dùng SYN mới và lỗi biến mất.

### Bước 9 — Thử thay đổi một biến trong lab/canary

Đặt một thay đổi theo chủ sở hữu phê duyệt; lưu baseline, rollback và chỉ số theo dõi. Không đồng thời chỉnh backend keepalive, proxy timeout và firewall policy vì sẽ làm mất khả năng quy nguyên nhân.

### Bước 10 — Đo lại cả lợi ích và tác dụng phụ

Đo error rate request đầu sau idle, số reused/fresh connections, SYN/TLS handshake rate, p95/p99 latency, proxy CPU/memory/FD, NAT table, TIME_WAIT, gRPC stream errors và các giao dịch trùng. Một giải pháp chỉ giảm 502 nhưng gây port exhaustion vẫn chưa hoàn tất.

## 16. Sáu tình huống thực hành

### Tình huống A — Backend FIN sớm hơn proxy upstream idle timeout

**Dữ liệu giả định:**

```text
Proxy upstream pool: 120s
Backend keepalive:    60s
Lượt 1: HTTP 200
Sau 60s: backend gửi FIN, proxy ACK và bỏ connection
Sau 70s: proxy mở TCP mới, HTTP 200
```

**Câu hỏi:** Có thể kết luận hai timeout không tương thích gây lỗi không?

**Phân tích:** Chưa. Dù ngưỡng khác nhau, proxy đã nhận FIN và quản lý close đúng. Không có lỗi ở lượt đo. Một bản log “backend idle close” **có thể là hành vi mong đợi**, không phải sự cố. Nếu request khác lỗi đúng lúc FIN race, cần bắt request đó cùng TCP stream.

### Tình huống B — LB silent expire tạo lỗi đầu sau idle

**Dữ liệu giả định:** LB state expiry 60 giây, proxy upstream pool giữ 120 giây, request sau 65 giây dùng lại B và data retransmit. Backend capture không thấy packet mới; request trên TCP B2 mới thành công.

**Phương pháp:** So đúng 5-tuple trước–sau NAT, time last packet, LB state log, capture proxy/endpoint và thử 55/65/90 giây. Nếu LB log xác nhận expiry và gói cũ bị drop, nguyên nhân có căn cứ. Cân nhắc retire upstream pool trước LB expiry với safety margin; xác minh lại QPS và reconnect cost.

### Tình huống C — Chỉ một backend replica gây HTTP 502

**Triệu chứng:** Gateway có ba upstream replicas; 502 tập trung khi chọn `10.30.0.25` sau idle, còn hai backend khác ổn định.

**Giả thuyết:** Một replica có keepalive/drain/lifecycle khác hoặc health mismatch.

**Phép thử:**

1. Log request ID và backend IP thực được chọn mỗi lần.
2. So keepalive/connection max age/request counts và server version của replica A với các replica còn lại (qua chủ hệ thống).
3. Bắt TCP proxy↔A, tìm FIN/RST và request mới trên socket cũ.
4. Thử fresh connection tới A, và reuse với cùng khoảng idle.
5. Nếu liên quan rolling deploy, ghép pod termination/health check/drain events.

**Kết luận:** Chỉ quy lỗi replica A sau khi có data liên hệ connection với trạng thái backend A; không sửa toàn bộ DNS/LB dựa trên một thống kê thô.

### Tình huống D — HTTP/2 GOAWAY khi backend deploy

**Triệu chứng:** gRPC client đôi lúc nhận `UNAVAILABLE` trong lúc backend rolling restart; proxy log có `GOAWAY` và stream resets. TCP socket vẫn có thể tồn tại trong một phần giai đoạn.

**Phân tích:** GOAWAY có thể là một phần của graceful connection drain; cần kiểm tra last stream ID, request/stream đã bắt đầu, deadline và retry policy. Không tự kết luận “TCP idle timeout” chỉ vì connection được retire. Xác minh readiness, drain grace, proxy cluster updates, streaming semantics và kết quả nghiệp vụ.

**Hướng xử lý:** đảm bảo orchestration/proxy/backend phối hợp drain đúng; retry **chỉ với RPC hợp lệ và an toàn**, không phát lại blind các stream có side effects.

### Tình huống E — Downstream socket stale, upstream backend tốt

**Triệu chứng:** Client HTTP/1.1 connection pool giữ TCP A lâu; proxy downstream idle timeout ngắn hơn. Backend và proxy upstream luôn phản hồi tốt nếu request đến proxy qua connection mới.

**Phân tích:** Lỗi nằm ở **client→proxy connection A**, không phải upstream B. Kiểm tra FIN/RST trên A, client pool eviction và request sau idle; proxy log có thể **không có request** cho lần lỗi nếu packet đã bị drop/reset trước khi parse HTTP. Một yêu cầu trên TCP A mới thành công là đối chứng quan trọng.

**Hướng xử lý:** điều chỉnh pool/client socket lifecycle hoặc downstream keepalive theo bằng chứng; không sửa backend keepalive chỉ vì cùng từ “keepalive”.

### Tình huống F — POST được retry sau timeout và bị xử lý hai lần

**Triệu chứng:** Proxy thử gửi POST tạo đơn trên upstream socket cũ; client timeout, proxy hoặc client retry lên TCP mới; backend ghi hai giao dịch.

**Phân tích:** Trên lần đầu, request có thể đã tới backend dù response mất. Không có HTTP response **không chứng minh server chưa commit**. Đối chiếu connection/request/attempt IDs, DB transaction IDs và log backend, sau đó thiết kế idempotency key/deduplication phù hợp.

**Hướng xử lý:** vừa xử lý lifecycle connection stale vừa kiểm soát retry theo semantics; không chỉ đặt retry vô hạn cho 502/504 hoặc gRPC UNAVAILABLE.

## 17. Bảng kiểm và mẫu báo cáo cho incident

### 17.1. Bảng kiểm bằng chứng

| Câu hỏi | Nguồn thông tin |
|---|---|
| Có đúng lỗi request đầu sau idle không? | Client logs với thời gian idle, số mẫu, status từng attempt |
| Lỗi downstream hay upstream? | Sơ đồ TCP A/TCP B, proxy access/error logs |
| TCP B được reuse hay mở mới? | Connection ID, `reused` flag, SYN và TCP stream trong PCAP |
| Ai đóng connection? | FIN/RST, capture hai phía, LB/backend log |
| Có silent expiry không? | Retransmission/no ACK, middlebox session expiry, NAT table |
| Timer tính từ thời điểm nào? | Config effective + timestamp gói cuối hoặc request cuối |
| HTTP/gRPC đã trả status gì? | Client status, proxy upstream status, gRPC trailers |
| Backend đã xử lý/commit chưa? | Request ID, backend trace, transaction/audit log |
| Có auto retry không? | Attempts IDs, backend selected, client/proxy retry policy |
| Khắc phục có tăng reconnect cost không? | TCP SYN/TLS rate, CPU, FD, TIME_WAIT, latency |

### 17.2. Mẫu báo cáo điền sẵn bằng số liệu giả định

```text
Sự cố               : HTTP 502 ở request đầu sau ~60s rỗi qua reverse proxy
Thời gian            : 2026-12-08 09:00–09:20 ICT (UTC+07:00)
Nguồn                : Client app orders, IP/namespace lưu trong ticket
Frontend             : api.example.com -> 203.0.113.20:443
Downstream           : Client -> proxy, TCP/TLS A, HTTP/1.1
Upstream             : Proxy -> 10.30.0.25:8080, TCP B, HTTP/1.1
Mẫu idle             : 5s 0/20; 30s 0/20; 55s 0/20;
                        65s 12/20; 90s 14/20 lỗi
Fresh TCP đối chứng  : 0/20 lỗi
Proxy log            : 502, upstream reset trước response headers
Capture proxy        : request sau idle trên TCP B cũ, nhận RST
Capture backend      : Chưa có
LB/NAT logs          : Chưa có — chưa thể xác nhận thiết bị tạo RST
Timer ghi nhận       : Proxy pool 120s; backend 90s; LB chưa xác minh
Giả thuyết           : Stale upstream flow khi được reuse sau idle
Chưa xác định        : Backend hay middlebox phát reset; có retry ẩn không
Phép thử tiếp        : Capture backend và đối chiếu LB session expiry;
                        kiểm thử proxy idle eviction trong lab/canary
Phạm vi khắc phục    : Đúng upstream cluster và những client liên quan
Chỉ số sau xử lý     : 502/504 theo idle bucket, SYN/TLS rate, CPU/FD,
                        p95 latency, retry và duplicate business operations
```

**Mức chắc chắn:** Các số liệu trên gợi ý rất mạnh lỗi dùng lại TCP B cũ, nhưng **chưa thể gọi tên LB là thủ phạm** khi chưa có capture/log. Không thay các timer khác không liên quan hoặc tắt xác minh TLS chỉ để làm lỗi biến mất.

Log và PCAP có thể chứa địa chỉ nội bộ, Authorization, cookie, hostname nhạy cảm và thông tin phiên. Thu tối thiểu đúng thời gian/đích, che dữ liệu và lưu trữ theo quyền được cấp.

## 18. Sai lầm phổ biến

- **Chỉ nhìn status 502 rồi kết luận backend “down”.** Phải đọc upstream error reason và connection state.
- **Gọi TCP keepalive và HTTP keepalive là một.** Chúng chạy ở các tầng khác nhau và được bật theo cách khác nhau.
- **Thấy proxy/backend timeout không bằng nhau là chắc chắn lỗi.** Nếu FIN được xử lý đúng, không có lỗi bắt buộc.
- **Không tách connection A và B.** Client→proxy TLS OK không bảo đảm proxy→backend TCP/TLS OK.
- **Chỉ đo hai lệnh curl độc lập.** Không chứng minh socket client reuse; proxy upstream reuse còn độc lập.
- **Coi `ESTABLISHED` là mạng còn tốt.** Middlebox có thể xóa state âm thầm.
- **Không nhìn packet trong idle.** Một FIN/RST trước request giúp phân biệt closed socket với silent drop.
- **Dựa vào IP nguồn RST để chỉ đích danh thiết bị.** NAT/LB/middlebox có thể gửi reset; cần capture hai phía.
- **Nhầm read timeout với idle timeout.** Request đang chạy chờ response khác socket nằm rỗi giữa hai requests.
- **Chỉ bắt TCP 443 ở client khi lỗi nằm trên upstream 8080.** Chọn đúng connection/hop.
- **Lấy HTTP/2 PING để giữ HTTP/1.1 upstream socket.** PING chỉ hoạt động trên connection HTTP/2 mà nó được gửi.
- **Nhầm GOAWAY với lỗi routing.** Có thể là graceful drain; đọc stream state và deploy timing.
- **Gộp request ID với attempt ID.** Một request có thể được retry nhiều lần trên các backend khác nhau.
- **Tự động retry POST không idempotent.** Timeout không chứng minh chưa commit.
- **Tăng idle timeout tối đa ở mọi nơi.** Có thể gây tăng FD, NAT state, memory và port pressure.
- **Chỉ đo error rate mà không đo reconnect rate.** Fix có thể làm CPU/TLS handshake tăng mạnh.
- **Sửa nhiều timer cùng lúc.** Mất khả năng xác định thay đổi nào có tác dụng.
- **Bỏ qua TLS upstream.** TCP mới lỗi certificate/mTLS khác với stale TCP socket.

## 19. Bài tập tự đánh giá

### Bài tập 1 — Timeout lệch nhau có chắc tạo lỗi?

Proxy pool giữ 120 giây; backend chủ động FIN sau 60 giây; proxy nhận FIN và loại socket khỏi pool ngay. Sau 70 giây request tiếp theo dùng TCP mới và trả 200. Có lỗi keepalive không tương thích không?

**Đáp án:** Không có bằng chứng lỗi trong lượt này. Hai timer khác nhau nhưng proxy quản lý FIN đúng nên socket cũ không được reuse. Chỉ điều tra stale connection khi request sau thật sự sử dụng socket đã đóng/hết state hoặc có race đã được chứng minh.

### Bài tập 2 — Dấu hiệu silent drop

Sau 65 giây idle, proxy gửi data qua TCP B cũ, retransmit nhiều lần, không thấy ACK/RST/FIN. Backend capture không thấy packet mới, TCP mới trên cùng đường vẫn hoạt động. Giả thuyết nào ưu tiên?

**Đáp án:** Một middlebox như LB/firewall/NAT có thể đã hết state hoặc có lỗi đường đi chỉ ảnh hưởng flow cũ. Cần session logs, 5-tuple trước–sau NAT, capture hai phía và trạng thái route; không quy ngay backend đóng vì chưa thấy FIN/RST.

### Bài tập 3 — HTTP 502 do upstream hay downstream?

Client nhận HTTP 502, handshake TLS frontend thành công. Proxy log ghi “upstream connection reset before response headers”. Kết luận gì?

**Đáp án:** Downstream đủ tốt để client nhận 502; ưu tiên chặng proxy→backend. Chưa biết reset do backend, LB hay middlebox, và chưa chắc do idle nếu không chứng minh connection reuse và thời gian.

### Bài tập 4 — TCP mới bị connect timeout

Proxy mở SYN mới tới backend nhưng không nhận SYN-ACK. Có thể gọi đó là “tái sử dụng socket đã đóng” không?

**Đáp án:** Không. Proxy đang mở connection mới; điều tra route, firewall, LB backend health, listener và đường về. Một hệ thống có thể vừa có lỗi idle vừa có connect timeout, nhưng phải tách theo từng attempt.

### Bài tập 5 — Hai lần curl thành công

Hai lệnh `curl` chạy từ shell cách nhau 90 giây đều nhận 200. Điều này đã bác bỏ stale client pool và proxy upstream pool chưa?

**Đáp án:** Chưa. Hai tiến trình không chia sẻ TCP pool phía client; proxy có thể reuse upstream hoặc chủ động mở mới khác nhau. Cần client cùng tiến trình và logs/PCAP của **upstream TCP B** để kiểm tra giả thuyết.

### Bài tập 6 — HTTP/2 PING và upstream HTTP/1.1

Client dùng HTTP/2 thường xuyên gửi PING tới ingress. Ingress terminate HTTP/2 rồi chuyển thành HTTP/1.1 tới backend. PING có đảm bảo backend upstream socket không idle không?

**Đáp án:** Không. PING chỉ nằm trên HTTP/2 connection client→ingress; proxy không phải chuyển PING thành HTTP requests hoặc TCP keepalive ở upstream HTTP/1.1. Backend pool có timer riêng.

### Bài tập 7 — GOAWAY trong triển khai mới

Trong rolling deployment, proxy nhận GOAWAY và một số RPC streaming bị lỗi. Có phải NAT idle timeout?

**Đáp án:** Chưa. GOAWAY thường liên quan HTTP/2 lifecycle/drain. Cần kiểm tra thời điểm deploy, last stream ID, GOAWAY reason, drain grace, streaming requests, deadlines và retry policy. Không áp dụng giả thuyết idle nếu không có chứng cứ.

### Bài tập 8 — Ước lượng timer và cách kiểm chứng

Quan sát 0/20 lỗi ở 55s idle, 12/20 lỗi ở 65s, 14/20 lỗi ở 90s, fresh TCP 0/20. Nên làm gì trước khi giảm pool idle xuống 50s?

**Đáp án:** Thu time last packet/FIN/RST trên upstream B, xác nhận request lỗi **reuse** socket cũ, kiểm tra LB/NAT session expiry và backend timeout; thí nghiệm một thay đổi trong lab/canary, lặp lại các khoảng nghỉ và đo chi phí reconnect trước khi rollout.

### Bài tập 9 — Retry POST gây trùng

Client POST tạo đơn nhận timeout qua proxy, tự retry và backend ghi hai đơn. Có thể dùng timeout để khẳng định request đầu thất bại không?

**Đáp án:** Không. Backend có thể đã commit khi client không nhận response. Cần attempt IDs, transaction IDs, idempotency key hoặc deduplication; chỉ retry theo semantics API và kiểm tra trạng thái nghiệp vụ cuối.

### Bài tập 10 — Phân biệt read timeout với idle timeout

Proxy nhận request và forward tới backend, backend xử lý 90 giây nhưng không gửi response headers. Proxy có read timeout 30 giây và trả 504. Socket trước đó chưa từng được giữ rỗi. Đây có phải stale keepalive không?

**Đáp án:** Không đủ bằng chứng. Đây là **timeout trong lúc chờ upstream response** ở request đang hoạt động; điều tra latency backend, request deadline và dependencies. Không chỉnh upstream pool idle eviction để giải quyết một backend operation quá chậm.

---

**Điểm cần nhớ:** Để nhận diện **keepalive không tương thích hoặc tái sử dụng kết nối đã đóng** trong proxy/load balancing, phải trả lời lần lượt: **(1) request dùng TCP connection A hay B, (2) socket upstream có được reuse thật không, (3) trong idle đã có FIN/RST hay middlebox state expiry, (4) packet đầu sau idle có ACK/response hay retransmission, (5) proxy đã tạo status/retry nào và backend có xử lý gì, (6) thay đổi timer nào giải quyết lỗi mà không gây connection churn hoặc retry không an toàn?**. Chỉ khi có chuỗi bằng chứng này mới nên thay cấu hình, thay vì phỏng đoán từ một HTTP 502 hoặc hai giá trị timeout khác nhau.

