# Phân tích upstream connect timeout, read timeout và idle timeout

## Mục tiêu học tập

Trong chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**, các thông báo như `upstream timed out`, `connection timeout`, `upstream prematurely closed connection`, HTTP 502/504 hoặc gRPC `DEADLINE_EXCEEDED` thường bị gọi chung là “backend chậm”. Trên thực tế, **upstream connect timeout**, **upstream read timeout** và **idle timeout** đo những điều khác nhau. Chúng có thể phát sinh trên **những connection khác nhau** trong một tuyến nhiều proxy.

Bài học rèn quy trình xác định **timer nào hết hạn, ở chặng nào, sau hành động cuối cùng nào**, rồi sử dụng thời gian, log, TCP/TLS traces, pool và queue metrics để kiểm chứng. Mục tiêu không phải tăng timeout hàng loạt mà là khoanh vùng từ DNS, IP, routing, TCP, TLS tới HTTP/gRPC bằng phép thử ít tác động.

Sau bài học, bạn có thể:

1. Phân biệt ba loại timeout theo **sự kiện bắt đầu, điều kiện làm mới, giới hạn áp dụng và biểu hiện**.
2. Tách **kết nối client → proxy** khỏi **proxy → upstream**, cũng như nhiều hop LB/CDN/service mesh.
3. Đọc mốc **DNS lookup, connection pool wait, TCP connect, upstream TLS handshake, request write, response headers, response body và idle reuse**.
4. Hiểu tại sao thời gian **đợi byte tiếp theo** khác **tổng thời gian request** và khác **gRPC deadline**.
5. Phân biệt timeout với TCP RST, HTTP status do proxy trả, upstream HTTP status thật, lỗi DNS và TLS certificate.
6. Dùng cURL/OpenSSL, `ss`, `tcpdump`, Windows PowerShell, access/error log và các chỉ số pool/stream để đối chiếu hai phía.
7. Viết kết luận có thể kiểm chứng, đề xuất biện pháp an toàn, kèm tiêu chí thành công và rollback.

> **Nguyên tắc:** “504 Gateway Timeout” là kết quả ở một tầng HTTP, **không phải** tên chính xác của timer đã hết hạn. Muốn biết connect, read hay idle, cần bằng chứng về **pha cuối đã hoàn thành** và **cấu hình timeout thực sự được áp dụng**.

## 1. Đọc sơ đồ proxy trước khi phân tích timeout

Một yêu cầu tới dịch vụ nội bộ có thể qua nhiều điểm kết thúc TCP và TLS:

~~~text
Người dùng / client
     |
     | Connection A: TCP/TLS, HTTP/1.1 hoặc HTTP/2
     v
CDN / Edge LB
     |
     | Connection B: HTTP/TLS mới theo thiết kế
     v
Reverse proxy / API gateway
     |
     | Connection C: HTTP/1.1 keepalive, HTTP/2, gRPC hoặc TLS khác
     v
Service mesh sidecar / Ingress
     |
     | Connection D: backend IP:port
     v
Ứng dụng / database dependency (chặng ứng dụng riêng)
~~~

Một proxy có thể **terminate connection**, chọn backend, duy trì pool và tạo request mới trên một connection khác. Do vậy:

- Client thấy HTTP 504 **không có nghĩa** chính client đã timeout TCP connect tới backend; client có thể đã TCP/TLS kết nối thành công với edge proxy.
- Một lỗi `upstream connect timeout` ở proxy P thường nói về **P → peer mà P gọi là upstream**. Peer đó có thể là proxy kế tiếp, không phải ứng dụng cuối.
- Một lỗi `upstream read timeout` ở P có thể xảy ra **sau khi TCP/TLS upstream đã hoàn thành**, trong lúc P đợi response headers, body hay frame trên một stream.
- **Idle timeout** có thể xuất hiện trên A, B, C hoặc D ở những thời điểm khác nhau; một connection bị đóng khi không dùng có thể gây lỗi **request kế tiếp** khi lấy lại connection khỏi pool.

**Tên/IP trong ví dụ là minh họa:** `api.example.test`, `backend.example.test` và dải `192.0.2.0/24` dành cho tài liệu. Khi thực hành, phải dùng endpoint được phép thử và không suy từ các tên này ra hạ tầng có thật.

### 1.1. Đặt tên chặng trong biên bản

| Chặng | Người mở kết nối | Đối tượng được gọi là upstream | Dữ liệu cần ghi |
| --- | --- | --- | --- |
| A: client → edge | Client | Edge/CDN | IP thật, SNI, TCP/TLS, client deadline |
| B: edge → gateway | Edge | Gateway | Backend IP/port được edge chọn, retry, timeout |
| C: gateway → service | Gateway | Service hoặc sidecar | Pool state, connect/read/idle, stream ID |
| D: service → dependency | Service | DB/API khác | App handler time, dependency deadline, connection pool |

Các hệ thống khác nhau có thể gọi cùng một chặng là **upstream**, **target**, **cluster host**, **origin**, **backend server** hoặc **destination**. Không đọc chữ “upstream” như thể nó luôn chỉ về service cuối.

## 2. Ba loại timeout khác nhau ở điểm nào?

| Loại | Sự kiện được theo dõi | Điều kiện gây hết hạn | Câu hỏi đầu tiên |
| --- | --- | --- | --- |
| **Upstream connect timeout** | Thiết lập kết nối mới từ proxy tới upstream | Không hoàn tất quá trình connect theo giới hạn triển khai | TCP SYN/SYN-ACK có tới được peer không? Có TLS handshake trong budget không? |
| **Upstream read timeout** | Đợi upstream cung cấp dữ liệu/phản hồi trong một pha đọc | Không nhận dữ liệu cần thiết trong khoảng đợi được áp dụng | Đã gửi request? Đang chờ response headers hay byte/chunk tiếp theo? |
| **Idle timeout** | Connection hoặc stream không có hoạt động đủ điều kiện | Không có hoạt động trong khoảng nhàn rỗi được cấu hình | Connection/stream nào nhàn rỗi? Có request active hay đang ở pool? |

**Không có định nghĩa timer duy nhất chung cho mọi sản phẩm.** Ví dụ, ở NGINX, `proxy_read_timeout` thường áp cho **khoảng giữa các lần đọc liên tiếp** từ upstream, không phải toàn bộ thời gian tải response. Ở proxy khác có **overall request/route timeout**, **per-try timeout**, **stream idle timeout**, **upstream response timeout**, **idle connection timeout** với thời điểm bắt đầu/dừng riêng. Phải xem cấu hình đang có và phiên bản phần mềm trước khi so sánh.

### 2.1. Các timeout dễ bị nhầm là một

- **DNS resolution timeout:** proxy/client chưa chọn được IP hợp lệ; chưa nhất thiết có TCP SYN.
- **Pool acquisition timeout:** request đang chờ lấy connection/stream slot; chưa chắc bắt đầu upstream TCP connect.
- **TLS handshake timeout:** TCP đã lên nhưng chưa hoàn tất TLS; có sản phẩm tính vào connect budget, có sản phẩm theo dõi riêng.
- **Upstream send/write timeout:** proxy không ghi request tới peer được đúng hạn; có thể do TCP backpressure hoặc upstream không đọc.
- **Response header / first-byte timeout:** chờ response header hợp lệ đầu tiên sau khi gửi request.
- **Response body/read gap timeout:** header đã tới, nhưng khoảng cách giữa dữ liệu tiếp theo quá dài.
- **Overall request timeout / deadline:** tổng thời gian theo dõi request/RPC; có thể hết hạn dù mỗi lần đọc đều có tiến triển.
- **Idle keepalive timeout:** connection rảnh giữa hai request bị đóng, thường là vận hành bình thường.
- **Stream idle timeout:** stream HTTP/2/gRPC không có frame/hoạt động được tính là tiến triển trong khoảng cấu hình.

**Tự hỏi:** timer là **một đồng hồ đếm từ mốc cố định** hay **đồng hồ đặt lại mỗi lần có hoạt động phù hợp**? Đây là chìa khóa phân biệt một response streaming dài nhưng khỏe với response bị treo.

## 3. Upstream connect timeout: chưa thiết lập được đường tới peer

### 3.1. Timeline một kết nối upstream mới

~~~text
Gateway P                                      Upstream S
   |  chọn địa chỉ S/IP:port                       |
   |  lấy connection từ pool?                     |
   |--- TCP SYN ----------------------------------->|
   |        (đợi SYN-ACK; retransmit nếu cần)       |
   |<------------------------------- TCP SYN-ACK ---|
   |--- TCP ACK ----------------------------------->|
   |  nếu TLS upstream: ClientHello ... Finished   |
   |--- gửi HTTP request -------------------------->|
~~~

Một **TCP connect timeout** theo nghĩa trực tiếp xảy ra khi kết nối TCP không hoàn thành trong hạn áp dụng. Tuy nhiên thông báo **upstream connect timeout** ở một proxy cụ thể có thể còn phụ thuộc cách proxy đo DNS lookup, TLS handshake, connection establishment hoặc pool acquisition. Không gộp tất cả vào TCP nếu log/proxy documentation tách timer khác.

Nếu TCP SYN không nhận SYN-ACK tại **điểm proxy**:

- Có thể route/VPN/VRF chọn sai đường, IP upstream không đúng, firewall/NAT silently drop.
- Upstream host có thể không reachable hoặc không trả SYN-ACK vì trạng thái network/listener.
- Có thể quá tải SYN/accept backlog, queue, connection limit hay packet loss.
- TCP SYN-ACK có thể được gửi nhưng mất trên đường về, hoặc capture chưa đủ.
- Một LB/proxy tầng trước có thể đang kết nối **sai địa chỉ backend** do service discovery/cached DNS.

**Không kết luận:** “service code chậm xử lý request” khi chưa có bằng chứng HTTP request đã tới service.

### 3.2. Timeout khác connection refused và reset

| Quan sát tại proxy | Diễn giải ban đầu | Không được tự kết luận |
| --- | --- | --- |
| SYN lặp, không thấy SYN-ACK tới hạn | Không hoàn thành TCP connect tại điểm đo | Firewall chắc chắn drop; server chắc chắn down |
| SYN → RST | Có bên từ chối/reset kết nối TCP | Đây là timeout TCP |
| TCP established rồi TLS không xong | Vấn đề ở TLS handshake/policy/peer hoặc đường truyền | HTTP read timeout do backend xử lý |
| TCP connect thành công, request write bị treo | Có thể TCP send buffer/backpressure, upstream không đọc | Connect timeout |
| Request đợi pool slot chưa phát SYN | Nghi pool/resource queue hoặc limit | TCP connect tới backend đã timeout |

Nếu TCP kết nối không được, HTTP proxy có thể ánh xạ ra 502, 503, 504 hoặc một mã/chi tiết riêng tùy sản phẩm và cấu hình. **Không có quy tắc chung “connect timeout luôn bằng HTTP 504”**.

### 3.3. Chứng minh từ hai phía

Một capture tại gateway thấy TCP SYN đi ra nhưng không thấy SYN-ACK. Đó là bằng chứng ở **gateway**, chưa xác định backend có nhận SYN hay không. Nếu thật sự cần định vị:

1. Ghi IP/port upstream mà gateway đã chọn từ log và thời điểm UTC.
2. Đối chiếu capture/log gateway egress với backend ingress (hoặc mạng ở giữa) trong cùng cửa sổ.
3. Kiểm tra firewall/ACL counters, route, NAT translations và host TCP metrics.
4. Xem server listener, backlog, connection limits nếu SYN tới host.
5. Xác minh số liệu capture drop và đồng bộ đồng hồ trước khi kết luận vị trí mất gói.

**Thử thủ công từ laptop không luôn tái hiện đường proxy:** source IP/VLAN/VRF/NAT/security group có thể khác. Phép thử nên được thực hiện từ **đúng vị trí logic của gateway** khi có quyền.

## 4. Upstream read timeout: đã qua connect nhưng không nhận tiến triển đọc

Đọc từ upstream thường bắt đầu khi proxy đã kết nối và gửi đủ phần request cần thiết. Tùy phần mềm, timer có thể áp cho **đợi response headers**, **đợi DATA/body tiếp theo**, hoặc một khoảng đọc khác.

### 4.1. Chờ byte đầu tiên và chờ byte tiếp theo khác nhau

~~~text
P -> S: HTTP GET /report
          |
          | backend xử lý 4 giây chưa gửi response
          v
S -> P: HTTP/1.1 200 OK + headers
          |
          | phát body chunk #1
          | 0,5 giây
          | phát body chunk #2
          | 10 giây im lặng
          | phát body chunk #3
~~~

Cần phân biệt:

- **First-byte/header wait:** có thể hết trước khi backend trả headers.
- **Inter-read timeout:** có thể hết vì khoảng **10 giây im lặng giữa hai chunks**, dù response đã bắt đầu.
- **Overall request deadline:** có thể hết dù backend cứ phát một chunk đúng hạn nhưng toàn bộ request vượt budget tổng.

Ví dụ với bộ đọc kiểu **inter-read timeout = 5 giây**:

~~~text
T0: proxy gửi request
T4: upstream trả response headers
T4.5: chunk #1
T5.0: chunk #2
T11.0: chunk #3

Khoảng T5.0 -> T11.0 = 6 giây.
Nếu proxy chỉ nhận byte mới ở T11.0 và read timer 5 giây,
nó có thể đóng ở khoảng T10.0, trước khi chunk #3 tới.
~~~

Nếu proxy khác áp **total upstream response timeout = 5 giây tính từ T0**, request có thể kết thúc ngay quanh T5 dù có chunk mới. **Phải đọc định nghĩa timer đúng sản phẩm**, không suy từ tên read_timeout.

### 4.2. Vì sao read timeout xuất hiện?

| Dữ kiện | Giả thuyết | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Proxy đã gửi HEADERS, backend log bắt đầu handler nhưng chưa có response headers | Backend xử lý chậm/đợi dependency/lock/thread pool | Request ID, handler stages, dependency latency |
| Backend log response sớm nhưng proxy nhận muộn hoặc không thấy | Transport/queue/TCP flow-control/packet loss | Hai điểm capture, TCP retransmission, send/receive queue |
| Headers tới, body stream im lặng lâu | App streaming pause, inter-read timeout, buffering | Chunk timestamps, logs, stream heartbeat policy |
| Backend bị GC pause hoặc CPU scheduling trễ | Dịch vụ tạm dừng phát data | Runtime GC/CPU metrics cùng timestamp |
| Proxy đang đợi connection pool/queue nhưng gọi chung là upstream timeout | Queue trước request | Pool pending, upstream request dispatch time |
| Upstream TLS thất bại rồi connection đóng | Lỗi TLS, không phải “read timeout” thực sự | TLS log/alert, SNI, cert verify |

Một **read timeout ở gateway** không chứng minh backend code đang thực thi chậm. Có thể request chưa được gửi đầy đủ, data bị TCP backpressure, mTLS upstream, network response loss, hoặc proxy chưa forward. Cần đặt request ID trên timeline.

### 4.3. HTTP 1.1 chunked, SSE và streaming

Với **Server-Sent Events (SSE)** hoặc HTTP response chunked, một ứng dụng có thể giữ connection mở lâu và gửi dữ liệu định kỳ. Một timeout **giữa các lần đọc** có thể **được làm mới khi nhận chunk**, nhưng một **total request timeout** vẫn hết hạn sau thời gian cố định.

Một heartbeat/keepalive comment trong SSE có thể giữ đường đọc hoạt động tùy quy tắc proxy, nhưng **không đảm bảo** bản tin ứng dụng cuối cùng đến đúng hạn. Đừng thêm heartbeat chỉ để che một backend không sản sinh sự kiện cần thiết; cần xác minh chức năng và chính sách end-to-end.

### 4.4. Read timeout không tự tương đương HTTP 504

Gateway **có thể** trả HTTP 504 khi đợi upstream hết hạn, nhưng:

- Nếu **chưa gửi response headers cho client**, proxy có thể tạo response lỗi như 504.
- Nếu **đã gửi headers/body tới client**, proxy thường không thể thay HTTP status của response đã bắt đầu; nó có thể đóng/truncate stream hoặc reset HTTP/2 stream.
- Một client có thể hủy trước khi gateway kịp ghi response lỗi.
- Product/config có thể ánh xạ timeout ra 502/503/504 hoặc lỗi khác tùy chặng và protocol.

Vì vậy, phân tích **client nhận status nào, có nhận đủ body/trailers không, và ai đóng**. Không lấy sự vắng mặt 504 làm chứng cứ không có upstream read timeout.

## 5. Idle timeout: connection hoặc stream không có hoạt động được tính hợp lệ

**Idle timeout** đo sự nhàn rỗi, nhưng phải xác định **đang idle ở đâu**:

1. **Downstream HTTP keepalive connection idle:** client đã nhận response cuối; TCP vẫn mở để tái sử dụng, rồi proxy đóng sau một thời gian rảnh.
2. **Upstream keepalive pool idle:** gateway giữ kết nối cũ tới backend sau request trước, rồi đóng khi idle; request sau có thể cần kết nối mới.
3. **HTTP/2 connection idle:** một connection không có stream hoạt động hoặc traffic đáp ứng điều kiện theo implementation.
4. **HTTP/2/gRPC stream idle:** một stream có thể **đang mở** nhưng không có frame/data tiến triển trong thời gian dài.
5. **L4 TCP idle timeout:** load balancer/NAT/firewall ngắt connection khi không có gói được tính là hoạt động.
6. **Application session idle:** timeout logic đăng nhập hoặc session; không phải TCP/HTTP idle timer.

### 5.1. Idle giữa hai request thường là bình thường

~~~text
T0 Client->Proxy: GET /health
T1 Proxy->Client: HTTP 200, response complete
T1...T61 Connection không có HTTP traffic
T61 Proxy đóng keepalive connection (FIN)
T62 Client mở connection khác, request mới thành công
~~~

Đây có thể là **vòng đời hợp lệ của keepalive**, không phải outage. Điều cần xem là client có tái kết nối thành công, có request bị mất/trùng và có độ trễ bất thường không.

### 5.2. Stale pooled connection: race khi tái sử dụng

Giả sử gateway pool giữ upstream connection, trong khi backend/LB đóng nó vì idle:

~~~text
T0 Proxy->Backend: request #1 thành công
T1 Connection vào upstream keepalive pool
T61 Backend/LB đóng connection vì idle
T61.001 Proxy lấy connection cũ từ pool (chưa nhận biết nó đã đóng)
T61.002 Proxy gửi request #2 -> phát hiện FIN/RST hoặc write/read failure
T61.003 Proxy có thể retry hoặc trả lỗi, tùy cấu hình/loại request
~~~

Dấu hiệu:

- Lỗi xuất hiện **ở request đầu tiên sau khoảng idle**, ít lỗi khi traffic liên tục.
- Log ghi upstream closed/reset, connection reuse failure, hoặc retry trên connection mới.
- TCP FIN/RST tại mốc close/reuse; không nhất thiết có connect timeout hay read timeout đúng nghĩa.

**Không khẳng định:** “giảm keepalive_timeout sẽ sửa ngay” nếu chưa biết tầng nào chủ động đóng và độ trễ nhận FIN/RST. Có thể cần đồng bộ timeout theo chặng, kiểm tra connection pooling, connection validation hoặc retry chính sách thích hợp.

### 5.3. TCP keepalive, HTTP/2 PING, WebSocket ping và app heartbeat

Đây là các cơ chế **khác nhau**:

| Cơ chế | Tầng | Điều giúp kiểm tra | Không đảm bảo |
| --- | --- | --- | --- |
| TCP keepalive | TCP/OS | Peer/connection còn phản hồi probes ở mức TCP theo chính sách OS | Ứng dụng đang xử lý request hoặc proxy reset stream idle |
| HTTP/2 PING | HTTP/2 connection | Round-trip/keepalive cấp connection | Một gRPC stream đang phát data hoặc giữ được stream_idle_timeout |
| WebSocket ping/pong | WebSocket | Kết nối nâng cấp ở tầng ứng dụng còn hoạt động | Backend business event tiến triển |
| SSE comment heartbeat | HTTP response body | Có byte/chunk phát định kỳ nếu proxy forward | Overall request deadline không bao giờ hết |
| gRPC keepalive PING | HTTP/2 connection | Liveness ở cấp transport, tùy policy | Server sẽ chấp nhận PING quá thường xuyên |
| App event/message heartbeat | Ứng dụng/stream | Luồng nghiệp vụ còn tạo message | Mọi tầng LB/NAT đếm heartbeat theo cách giống nhau |

Một stream gRPC mở nhưng không có DATA **có thể** bị **stream idle timeout**, ngay cả khi connection có HTTP/2 PING đều đặn; tùy cách proxy định nghĩa “stream progress”. Ngược lại, PING quá thường xuyên có thể bị server từ chối bằng GOAWAY/ENHANCE_YOUR_CALM trong một số triển khai.

**Không bật keepalive thật dày chỉ để đối phó idle reset**. Cần xem policy của cả client/proxy/server, tài nguyên và yêu cầu nghiệp vụ.

## 6. Tổng thời gian và thứ tự các timeout: ai hết trước?

Một request có thể chịu nhiều giới hạn thời gian:

~~~text
Client deadline / HTTP request timeout = 4 giây
Edge route total timeout              = 6 giây
Gateway upstream connect timeout      = 1 giây
Gateway upstream read gap timeout     = 3 giây
Gateway overall route timeout         = 5 giây
Backend handler budget                = 10 giây
~~~

Ví dụ nếu backend không phản hồi trong 4 giây kể từ lúc client tạo request, **client có thể bỏ cuộc trước** khi gateway route timeout hay backend deadline hết. Gateway sau đó ghi `client closed request` hoặc stream cancel. Tăng gateway read timeout từ 3 lên 10 giây **không giúp** nếu deadline client vẫn ngắn hơn.

### 6.1. Phân biệt absolute deadline và sliding/inactivity timer

| Timer | Kiểu minh họa | Có thể được “làm mới” bởi data? |
| --- | --- | --- |
| Client absolute deadline | Từ lúc tạo RPC tới hạn cố định | Không; chỉ việc đặt deadline mới theo chính sách ứng dụng |
| Route/request timeout | Tổng thời gian theo định nghĩa proxy | Thường không bởi từng byte; phải xem sản phẩm |
| Upstream read gap timeout | Thời gian giữa các lần đọc hợp lệ | Có thể có, tùy implementation |
| Stream idle timeout | Khoảng không có stream activity được tính | Có thể được reset bởi frame phù hợp, tùy sản phẩm |
| Connection idle timeout | Khoảng connection không có hoạt động được tính | Có thể được reset bởi traffic phù hợp |
| Connect timeout | Mốc từ bắt đầu establishment tới kết nối xong | Không được reset đơn giản vì app gửi response sau đó |

**Cẩn trọng:** timeout có thể không được đếm từ cùng T0. Một proxy có thể bắt đầu route timer khi nhận headers; proxy khác bắt đầu từ lúc dispatch upstream. Connection pool queue hoặc DNS resolution có thể ăn vào một budget nhưng không vào budget khác. Chỉ so các con số cấu hình nếu **mốc bắt đầu và phạm vi** tương thích.

### 6.2. Retry và per-try timeout làm timeline phức tạp

~~~text
Request đến gateway lúc 02:00:00
Attempt #1 tới backend A:
  connect_timeout 1 giây -> timeout ở 02:00:01
Attempt #2 tới backend B:
  TCP connected 0,1 giây
  read gap timeout 2 giây -> timeout ở 02:00:03.1
Gateway tổng route budget 4 giây
  -> còn ít thời gian cho attempt #3 hoặc hết budget
~~~

Một HTTP 504 sau ~3 giây có thể là **tổng của nhiều attempts**, không phải một backend đã treo 3 giây. Đọc **attempt count, chosen upstream per attempt, response code, connect/header/response times và retry reason**.

Không tự bật retry cho POST/PUT có side effect, gRPC non-idempotent hoặc streaming. Retry có thể tạo tác động trùng, tăng tải và làm backend quá tải nặng hơn. Cần chính sách retry dựa trên idempotency, deadline, retry budget và khả năng request đã được xử lý.

## 7. HTTP status, gRPC status và TCP sự kiện không phải timeout type

| Triệu chứng client thấy | Có thể liên quan | Không tự chứng minh |
| --- | --- | --- |
| HTTP **504 Gateway Timeout** | Một gateway/proxy không nhận upstream response đúng budget | Chính xác `connect_timeout` hay `read_timeout` |
| HTTP **502 Bad Gateway** | Upstream connection/reset, invalid response, TLS hoặc lỗi gateway khác | Luôn do TCP connect timeout |
| HTTP **503 Service Unavailable** | No healthy upstream, resource/overload, maintenance hoặc policy | Read timeout đã xảy ra |
| HTTP **408 Request Timeout** | Server/gateway hết hạn chờ request phía client | Backend upstream read timeout |
| **499** trong một số NGINX access log | Client đóng connection trước khi server hoàn tất; mã log không chuẩn HTTP | Client là nguyên nhân gốc; có thể client hết deadline do upstream chậm |
| TCP **RST** | Peer/middlebox reset connection | Có TLS alert hoặc HTTP 504 được trả |
| gRPC **DEADLINE_EXCEEDED (4)** | Deadline RPC hết | Gateway connect timeout chắc chắn xảy ra |
| gRPC **UNAVAILABLE (14)** | Transport/service unavailable theo ánh xạ thư viện | Backend host chắc chắn down |
| HTTP/2 **RST_STREAM** | Một stream bị đóng bằng mã HTTP/2 | TCP connection đã bị reset |
| HTTP/2 **GOAWAY** | Connection không tiếp nhận streams mới, có thể drain | Mọi RPC trên connection đều thất bại |

**Mã HTTP 499 không phải chuẩn HTTP status**, thường là mã nội bộ do một số proxy ghi. Khi client hủy vì deadline, gateway log có thể ghi 499 dù lỗi sâu xa là upstream chậm hoặc connection pool queue. Cần đối chiếu **ai đóng trước** và **vì sao**.

Nếu HTTP response headers đã được gửi tới client trước khi read timeout xảy ra ở body, gateway có thể **không thay được HTTP 200 thành 504**; có thể đóng connection hoặc reset HTTP/2 stream. Phải xem **response completeness** và application outcome.

## 8. Dựng timeline tối thiểu từ log thay vì đoán qua status

Đặt các mốc:

~~~text
T0  Client bắt đầu request / RPC
T1  Edge nhận request
T2  Gateway nhận request
T3  Gateway chọn backend và có connection/stream slot
T4  Bắt đầu TCP connect upstream (nếu connection mới)
T5  TCP connected; TLS upstream nếu có
T6  Gateway gửi request headers/body xong
T7  Upstream trả response headers / first byte
T8  Upstream trả response body chunk #1
T9  Upstream trả chunk #2 / END_STREAM
T10 Gateway hoàn tất downstream response cho client
~~~

| Khoảng | Ý nghĩa sơ bộ | Nguồn bằng chứng |
| --- | --- | --- |
| T0→T1 | Client→edge: DNS/TCP/TLS/network/app scheduling | Client metrics, edge access log |
| T1→T2 | Edge routing/gateway hop | Edge request ID, gateway arrival time |
| T2→T3 | Proxy queue/pool/target selection | Pool pending, cluster selection, log |
| T4→T5 | TCP connect và có thể upstream TLS phase (phân loại theo sản phẩm) | TCP SYN/SYN-ACK, TLS logs, upstream connect metric |
| T6→T7 | Chờ first response header/byte | Header time, handler queue/dependency logs |
| T7→T9 | Response body streaming/đợi chunk | Read gap, upstream response time, application logs |
| T9→T10 | Downstream write/client receive | Client flow control, TCP send queue, slow consumer |

**Không gọi tất cả T2→T7 là upstream read time**: T2→T3 có thể là pool queue và T4→T5 là connect, trong khi backend handler thực sự chưa chạy. Một request có thể mất thời gian ở nhiều pha.

### 8.1. Đọc access log proxy

Ví dụ log **giả định**, không đại diện format mặc định của mọi sản phẩm:

~~~text
timestamp=2026-12-08T02:10:00Z
request_id=req-001 method=GET path=/reports/42
downstream_status=504
upstream_addr=192.0.2.20:8443
upstream_attempts=1
upstream_connect_ms=1000
upstream_header_ms=-
upstream_response_ms=-
error="upstream connection timeout"
~~~

Từ dữ liệu này có thể nói **proxy ghi connect timeout tới backend đã chọn** trong request đó. Nhưng vẫn chưa xác định vì sao TCP/TLS establishment không hoàn tất nếu chưa có log/capture mạng. Dấu `-` chỉ nghĩa metric **không có hoặc không áp dụng trong format ví dụ**, không phải thời gian bằng 0.

Ví dụ khác:

~~~text
request_id=req-002
upstream_addr=192.0.2.21:8080
upstream_connect_ms=12
upstream_header_ms=2810
downstream_status=504
error="upstream response header timeout"
backend_handler_started=true
backend_handler_completed=false
~~~

Kết quả này hỗ trợ giả thuyết **đợi response header vượt budget**, không phải connect timeout. Cần xem backend queue/handler/dependency và nguồn metric trước khi kết luận ứng dụng bị deadlock.

### 8.2. Các biến NGINX phổ biến

Với NGINX HTTP proxy, các biến log thường được dùng gồm:

- `$request_time`: thời gian xử lý request mà NGINX báo, không đồng nhất thời gian backend xử lý.
- `$upstream_connect_time`: thời gian thiết lập kết nối upstream theo ngữ nghĩa NGINX.
- `$upstream_header_time`: thời gian tới khi nhận response headers upstream.
- `$upstream_response_time`: thời gian xử lý response từ upstream theo ngữ nghĩa NGINX.
- `$upstream_addr`, `$upstream_status`: peer/status của upstream attempts nếu có.
- `$request_id` hoặc trace/request ID do tổ chức gắn để ghép log.

**Cảnh báo:** khi retry/multiple upstream attempts, các biến upstream có thể chứa **nhiều giá trị**; chúng không luôn là một số scalar. Không tính trung bình rồi gán cho một backend duy nhất. Cần xem đúng format và documentation phiên bản NGINX, cách buffering, caching, upstream TLS và retry được thiết lập. Việc một metric hiển thị `-` không có nghĩa giá trị luôn là 0.

Đừng bật access log chứa token, cookies, request body hay thông tin cá nhân để lấy các metric này. Ưu tiên log hiện có hoặc bổ sung trường đã được phê duyệt với phạm vi/thời gian giới hạn.

## 9. Ngữ nghĩa timeout phụ thuộc NGINX, Envoy và HAProxy

Các sản phẩm có tên setting tương tự nhưng không hoàn toàn tương đương. Bảng sau là **định hướng đọc**, không phải cấu hình để áp dụng ngay:

| Nhóm sản phẩm | Tên/nhóm thường gặp | Điểm cần xác minh tại phiên bản triển khai |
| --- | --- | --- |
| **NGINX HTTP proxy** | `proxy_connect_timeout`, `proxy_read_timeout`, `proxy_send_timeout`, `keepalive_timeout` | Connect tới upstream; read giữa các lần đọc; send giữa các lần ghi; downstream/upstream keepalive khác ngữ cảnh |
| **NGINX gRPC** | `grpc_connect_timeout`, `grpc_read_timeout`, `grpc_send_timeout` | Upstream gRPC/h2, các mốc đọc/ghi, trạng thái stream và proxy buffering |
| **Envoy** | Cluster `connect_timeout`, route `timeout`, `idle_timeout`, `stream_idle_timeout`, `per_try_timeout` | Connection establishment, total route/request budget, stream inactivity, retry và HTTP/2 pool settings |
| **HAProxy** | `timeout connect`, `timeout server`, `timeout client`, `timeout http-keep-alive`, `timeout tunnel` | Pha connect, inactivity trong client/server data exchange, keepalive giữa requests và tunnel/websocket |
| **Cloud LB/CDN** | Origin connect/read/response timeout, backend idle timeout, request timeout | Chính sách cụ thể của sản phẩm, proxy/L4 mode, response streaming và retry |

**Không suy tên setting = hành vi đồng nhất**. Ví dụ:

- NGINX `proxy_read_timeout` được mô tả theo khoảng giữa các hoạt động đọc successive, **không mặc định** là tổng thời gian response; một stream có bytes định kỳ có thể tiếp tục dài hơn giá trị này.
- Một Envoy **route timeout** có thể giới hạn tổng thời gian response, trong khi **stream idle timeout** đo thời gian thiếu tiến triển trên stream theo quy tắc riêng.
- HAProxy `timeout server` có ngữ nghĩa inactivity trên luồng server-side trong các trạng thái phù hợp, không nên dịch máy móc thành một “backend total response timeout”.
- TCP/L4 idle timeout của LB có thể áp lên **connection**, còn HTTP/2 stream idle timeout áp lên **một RPC** dù connection còn hoạt động.

Nếu cần đề xuất thay đổi, phải đọc **cấu hình hiệu lực của đúng listener/route/upstream pool**, các giá trị override, thứ tự ưu tiên và phiên bản tài liệu sản phẩm. Bài học không yêu cầu người học sửa file cấu hình trực tiếp.

## 10. gRPC, HTTP/2 và streaming: một connection, nhiều loại idle

HTTP/2 multiplex nhiều streams trên một TCP/TLS connection. gRPC chạy các RPC trên HTTP/2 streams; một stream có thể sống dài dù không tạo data liên tục.

~~~text
Một HTTP/2 connection C1
  Stream 1: unary RPC GET_INFO, hoàn tất sau 100 ms
  Stream 3: bidi streaming, giữ mở 30 phút
  Stream 5: server streaming, 20 giây không có message
  HTTP/2 PING vẫn chạy trên connection
~~~

Phải hỏi timeout ở cấp nào:

- **Connection idle:** có thể không hết vì connection đang có nhiều streams/PING, tùy proxy.
- **Stream idle:** stream 5 có thể hết vì không có DATA/hoạt động được tính là progress trong 20 giây.
- **gRPC deadline:** một RPC có thể hết đúng hạn dù server vừa gửi message hoặc PING, nếu deadline là absolute.
- **HTTP/2 flow-control stall:** receiver không cấp WINDOW_UPDATE làm DATA không đi tiếp; proxy có thể quan sát như thiếu progress ở stream.
- **Backend handler/dependency timeout:** RPC bị hủy ở ứng dụng hoặc service chặng khác.

**RST_STREAM** kết thúc một stream, khác **TCP RST** chấm dứt connection. **GOAWAY** có thể là drain bình thường khi proxy deploy, không nhất thiết là idle timeout. Nếu xảy ra timeout streaming, ghi **stream ID, gRPC method, deadline, last DATA/trailers, reset reason và ai phát RST_STREAM**.

### 10.1. Server streaming im lặng có phải lỗi?

Không nhất thiết. Một event stream có thể không có sự kiện mới trong nhiều phút **theo nghiệp vụ**. Nếu proxy đặt stream_idle_timeout quá ngắn so với khoảng im lặng hợp lệ, stream có thể bị reset. Nhưng giải pháp cần xét:

- Business requirement về message/heartbeat cadence.
- Max stream lifetime và timeout tổng do chính sách tải.
- Chi phí memory/slot khi giữ nhiều streams lâu.
- Keepalive được server/LB cho phép hay không.
- Khả năng client reconnect/resume mà không phát lại side effects.

Không tự thêm heartbeat 100 ms hoặc vô hiệu idle timeout trên mọi service; điều đó có thể tăng tải và che upstream thật sự treo.

### 10.2. HTTP/2 flow control, TCP backpressure và read timeout

Một server đã tạo response DATA nhưng proxy **không nhận thêm dữ liệu** vì HTTP/2 flow-control window hết credit hoặc TCP connection bị backpressure. Khi đó upstream read timeout có thể là **triệu chứng**, không phải root cause của backend logic.

Kiểm tra **HTTP/2 stream/connection WINDOW_UPDATE**, active streams, TCP send/receive queue, client slow-consumer metrics và server write-blocked time. Không quy tất cả read timeout cho “backend processing chậm”.

## 11. Connection pool, upstream queue và giới hạn đồng thời

### 11.1. Đợi connection pool khác connect timeout

Giả sử gateway có một upstream pool:

~~~text
Request R1..R100 đang dùng hết 100 slots
R101 tới gateway và được đưa vào pending queue
R101 chưa phát TCP SYN tới backend
R101 chờ 3 giây rồi hết request deadline
~~~

Đây là **pool/connection/stream slot wait timeout hoặc request deadline**, không phải TCP connect timeout tới backend nếu chưa có SYN. Một access log có thể chỉ báo tổng upstream timeout; cần kết hợp **pending queue length, available connections, HTTP/2 max concurrent streams, per-route connection limits**.

Nếu giữ 100 long-lived gRPC streams trên một HTTP/2 connection, RPC mới có thể chờ slot dù backend còn CPU; thêm TCP connection hoặc phân chia stream pool theo thiết kế có thể phù hợp hơn tăng read timeout. Nhưng phải chứng minh bằng metric trước.

### 11.2. Sự khác nhau giữa pending queue và backend queue

- **Pending ở proxy/client:** request chưa được dispatch lên upstream; backend có thể không có log nhận request.
- **Accepted ở backend nhưng chờ worker:** upstream TCP/HTTP headers đã đến; backend handler bắt đầu muộn.
- **Backend đang xử lý dependency:** handler đã bắt đầu nhưng đợi DB/API; read timeout chỉ là kết quả ở gateway.
- **Response có sẵn nhưng downstream chậm:** backend có thể ghi ra socket, nhưng proxy hoặc client không đọc nhanh; TCP/HTTP flow control đóng vai trò chính.

Chỉ nhìn CPU backend thấp **không loại trừ queue** ở gateway hoặc thread pool. Chỉ nhìn CPU backend cao **không chứng minh** timeout do CPU nếu route/NAT vẫn đang mất gói.

## 12. Thực hành trên Linux: xác minh từng pha bằng công cụ ít tác động

Các lệnh dưới đây là ví dụ cho điểm thử có quyền truy cập. Không quét danh sách IP/ports, không chạy load test trên production và không thay network configuration trong bước quan sát.

### 12.1. Đọc thời gian và route tới upstream

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# IP minh họa trong tài liệu; thay bằng backend IP được xác minh.
ip route get 192.0.2.20

# Trạng thái TCP connections tại host đang điều tra.
ss -tan 'dst 192.0.2.20'

# Nếu kernel và ss hỗ trợ, xem RTT/RTO/retrans/send queue.
ss -tin 'dst 192.0.2.20'

# Đọc lỗi giao diện đúng interface, không tự sửa.
ip -s link show dev enp3s0
~~~

**Giới hạn:** `ss` chỉ cho biết connections tại **host đang chạy lệnh**. Nếu chạy trên laptop thay vì gateway, nó không đại diện upstream connection của proxy. Các số liệu như retransmission/RTT thường là trạng thái socket hoặc counter tổng, không thể tự xác định nguyên nhân từ một ảnh chụp.

### 12.2. Kiểm tra TCP connect có giới hạn

~~~bash
# Chỉ với đích đã được cho phép và thật sự có listener ở port tương ứng.
nc -vz -w 3 192.0.2.20 8443
~~~

`nc` giúp thấy TCP connect có thành công hoặc bị refused/timeout trong điều kiện test. **Không kiểm tra HTTP response hay TLS certificate**. Nếu upstream dùng mTLS, SNI hoặc HTTP/2, việc `nc` thành công chưa chứng minh gateway sẽ có một upstream connection hợp lệ.

Cú pháp `nc` có khác nhau giữa OpenBSD/GNU/macOS/netcat variants. Hãy ghi phiên bản công cụ và sử dụng lựa chọn timeout của bản được cài.

### 12.3. Kiểm tra upstream TLS/SNI riêng

~~~bash
# Nếu upstream thực sự dùng TLS, giữ SNI và hostname verification.
# 192.0.2.20 là IP tài liệu, không phải đích thực.
openssl s_client \
  -connect 192.0.2.20:8443 \
  -servername backend.example.test \
  -verify_hostname backend.example.test \
  -verify_return_error \
  -brief < /dev/null
~~~

Nếu TLS handshake bị lỗi hoặc certificate verification thất bại, đó **không phải mặc định** là TCP connect timeout hoặc HTTP read timeout. Đọc TLS alert/local verify error và backend TLS log, giữ đúng trust store/SNI/ALPN mà proxy dùng. Một phép thử thủ công OpenSSL có thể khác gateway về client certificate/trust store, vì vậy phải ghi điều kiện.

### 12.4. cURL đo toàn request tới một endpoint đọc an toàn

~~~bash
# GET an toàn theo URL; không retry để giữ một phép thử dễ đối chiếu.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

**Đọc đúng cURL:**

- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` thường là **mốc thời gian cộng dồn** từ lúc cURL bắt đầu request; **không cộng chúng lại** để lấy tổng.
- `--connect-timeout` giới hạn pha connection establishment theo cách cURL áp dụng; `--max-time` giới hạn thời gian toàn phép thử. **Đây là timer của cURL**, không phải timeout proxy đang được điều tra.
- `http=000` có thể nghĩa là không nhận được HTTP response status; đây **không phải** một HTTP status thực.
- Client cURL thường chỉ kết nối tới **frontend hostname**, không trực tiếp đo Gateway→Backend; `time_connect` của cURL **không phải** `upstream_connect_time` của proxy.
- Nếu URL qua HTTP proxy, VPN hoặc DNS trả nhiều IP, đọc `remote_ip`/proxy config và đường đi thật.

**Ví dụ phân biệt:** cURL từ client báo connect 40 ms, TTFB 3.5 s và HTTP 504. Điều đó chứng minh kết nối **client→frontend nhanh**, còn 3.5 s còn lại có thể nằm ở một proxy hop/backend; cần log gateway để phân loại.

### 12.5. Thử một backend IP nhưng giữ hostname nếu có quyền

~~~bash
# Cố định IP cho cURL, giữ hostname URL và TLS verification.
curl --silent --show-error --output /dev/null \
  --resolve api.example.test:443:192.0.2.20 \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

`--resolve` chỉ định IP trong **phép thử cURL**, không chỉnh DNS production. Nó giữ hostname/SNI/HTTP Host từ URL trong ngữ cảnh kết nối trực tiếp. Khi có forward proxy, routing và ý nghĩa của `--resolve` có thể khác; ghi rõ. Không dùng `--insecure` để bỏ qua lỗi certificate vì như vậy thay đổi điều kiện phép đo.

## 13. Packet capture: xác định SYN, ACK, request và response ở đâu

Khi log không đủ, bắt gói có giới hạn tại **đúng interface của gateway** hoặc hai đầu upstream hop, nếu được phép:

~~~bash
# Tối đa 15 giây hoặc 200 gói tới một upstream IP/port.
# Cần xác minh interface enp3s0 và endpoint thực.
sudo timeout 15 tcpdump -ni enp3s0 -c 200 -s 160 \
  'host 192.0.2.20 and tcp port 8443'
~~~

**Không tự khởi tạo request gây side effect** để tạo traffic capture; nếu cần test, chỉ dùng GET/health có quyền, hạn chế retry và ghi request ID.

### 13.1. Một số mẫu quan sát

~~~text
A. Connect không hoàn tất ở gateway:
02:10:00.000 P -> S SYN
02:10:01.020 P -> S SYN retransmission
02:10:02.100 P báo upstream connect timeout
=> Chưa thấy SYN-ACK tại P; cần capture/log ở S để định vị.

B. TCP và TLS thành công, chờ response:
02:11:00.000 TCP established
02:11:00.030 TLS upstream completed
02:11:00.034 HTTP request đã gửi
02:11:03.100 P ghi upstream header timeout
=> Nghi chờ response/upstream xử lý; cần backend log.

C. Idle pool reuse gặp reset:
02:12:00.000 Request trước đã hoàn tất
02:13:00.000 LB phát FIN do keepalive idle
02:13:00.010 Proxy tái sử dụng socket cũ
02:13:00.011 Proxy ghi upstream reset/closed
=> Nghi stale pooled connection; không nhất thiết connect timeout.
~~~

**Lưu ý với TLS/HTTP/2:** pcap không giải mã thường **không thấy nội dung HTTP request, response header hay stream ID**. Cần proxy HTTP log/telemetry, không suy “request chưa được gửi” chỉ vì Wireshark hiển thị TLS Application Data. Với TLS 1.3, handshake/alert sau ServerHello cũng có thể được mã hóa.

### 13.2. Ghép capture hai đầu

| Gateway egress | Backend ingress | Diễn giải có cơ sở |
| --- | --- | --- |
| SYN đi ra, không SYN-ACK về | Không thấy SYN | Nghi đường đi hoặc điểm capture |
| SYN đi ra, không SYN-ACK về | Có SYN, có phát SYN-ACK | Nghi đường về, NAT/ACL hoặc capture thiếu |
| TCP established, request ghi ra | Backend không thấy request | Nghi đường/proxy/flow hoặc capture/giải mã sai |
| Gateway đợi headers | Backend nhận request, chưa tạo response | Xem queue/handler/dependency |
| Backend ghi response ra socket | Gateway không nhận hoặc nhận chậm | Xem TCP retransmission, backpressure, firewall, capture quality |
| FIN sau idle | Connection ở pool bị reuse ngay khi close | Nghi race keepalive timeout giữa hai phía |

Hai capture phải ghi **UTC, clock offset, source/destination IP/port trước/sau NAT, số packet bị drop bởi công cụ**. Timestamp lệch hoặc SPAN port quá tải có thể làm suy luận sai. Đừng dùng một capture phía client để tuyên bố thiết bị nào chắc chắn làm rơi gói.

## 14. Chẩn đoán trên Windows và khi không có quyền chạy lệnh ở proxy

PowerShell có thể đọc cấu hình DNS/IP và trạng thái TCP của **máy đang chạy lệnh**:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

Resolve-DnsName -Name "api.example.test" -Type A

Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed

Get-NetTCPConnection -RemotePort 443 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

curl.exe --version

curl.exe --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --retry 0 --write-out "http=%{http_code} remote_ip=%{remote_ip} total=%{time_total}s" "https://api.example.test/health"
~~~

`Test-NetConnection` là **TCP connectivity test**, không kiểm tra upstream connect của gateway, TLS certificate, HTTP response hay backend read timeout. Trên một số Windows PowerShell, `curl` có thể là alias `Invoke-WebRequest`; dùng `curl.exe` để gọi binary cURL.

Nếu gateway do đội khác quản lý, vẫn có thể yêu cầu bằng chứng **đủ cụ thể** thay vì đòi quyền root: request ID/timestamp, upstream_addr, connect/header/response timing, retry attempt, reset reason, pool pending, connection/stream idle timer và backend received time. Không tự thêm công cụ hay bật debug log toàn hệ thống nếu chưa có quyền.

## 15. Quy trình khoanh vùng theo ba nhánh timeout

### Bước 1 — Xác định chủ thể và phạm vi

Ghi lỗi gốc từ client, HTTP/gRPC status, thời gian UTC, URL/RPC, client deadline, IP thực tế, proxy chain, upstream backend được chọn, tỷ lệ lỗi, request ID và phạm vi (một node, một AZ, một nhóm khách hàng, sau idle hay chỉ khi tải cao).

### Bước 2 — Đọc log ở hop phát lỗi

Xác định **proxy nào thực sự phát HTTP status hoặc reset**, connection/stream ID và **timer/reason** trong log. Phân biệt proxy tự trả 504 với upstream **thực sự trả HTTP 504** rồi proxy chỉ chuyển tiếp. Ghi upstream_addr và attempt count.

### Bước 3 — Phân nhánh theo mốc hoàn tất

~~~text
Client có response lỗi từ proxy?
    |
    v
Gateway có chọn upstream peer và phát TCP SYN không?
    |
    +-- Không -> DNS/service discovery, pool queue, target selection,
    |           route budget hoặc circuit breaker.
    |
    +-- Có, TCP/TLS establishment chưa xong
    |           -> connect timeout / TLS handshake timeout / route/ACL.
    |
    +-- Có, đã connected và gửi request
                |
                +-- Chưa có response headers
                |       -> header/first-byte read timeout, backend queue,
                |          dependency, request not fully delivered.
                |
                +-- Có headers, body/stream dừng
                        -> inter-read/stream idle/flow-control,
                           client slow consume, overall deadline.
    |
    v
Nếu lỗi chỉ sau khoảng rảnh trước request kế:
    -> idle keepalive/pool reuse/NAT timeout race.
~~~

Sơ đồ là **đường ra quyết định**, không thay thế thực tế product có timer chồng lấn. Nếu timer tổng hết trước timer pha, log có thể chỉ thấy route timeout dù connect/read cũng đang chậm; phải so budget.

### Bước 4 — Chọn phép thử ít tác động

- **Nghi connect:** đọc upstream IP/port từ log, route/ACL/listener, SYN/SYN-ACK ở gateway và backend khi cần.
- **Nghi read/header:** ghép request ID, thời điểm backend nhận và handler/dependency stages, response first byte.
- **Nghi idle:** đo khoảng không hoạt động trước khi đóng, bên gửi FIN/RST, pool reuse, keepalive/NAT/LB timeout tương ứng.
- **Nghi queue:** đọc pool pending, active upstream connections/streams, admission/circuit breaker metrics.
- **Nghi client deadline:** đọc thời điểm client cancel, gRPC deadline và status ở proxy.
- **Nghi streaming:** đọc DATA/trailers/heartbeat, HTTP/2 stream idle và overall deadline riêng.

### Bước 5 — Viết giả thuyết có thể bác bỏ

Ví dụ: “Proxy pool tái sử dụng upstream socket đã bị LB đóng sau 60 giây idle.” Giả thuyết dự đoán **lỗi tập trung vào request đầu sau idle ~60 giây**, có FIN/RST gần mốc đó và request tiếp theo trên connection mới thành công. Nếu lỗi xảy ra ngay cả khi traffic liên tục và không có FIN/RST, phải cập nhật giả thuyết.

### Bước 6 — Chỉ thay đổi có kiểm soát

Không thay timer trên toàn hệ thống theo tỷ lệ 10× chỉ vì một lỗi. Nếu thay **idle timeout, connection pool lifetime, response/read timeout, gRPC deadline, backend worker capacity hoặc retry**, phải có:

1. Cấu hình hiệu lực cũ, owner, phạm vi và ràng buộc SLA.
2. Bằng chứng chỉ ra timer nào hết trước và vì sao.
3. Thử một route/node/canary có phê duyệt.
4. Metric trước–sau: error rate, p50/p95/p99 latency, memory/CPU, active/pending connections/streams, client cancellations, retry amplification.
5. Tiêu chí rollback, đặc biệt nếu tăng timeout khiến giữ kết nối/resource lâu hơn.

## 16. Chín tình huống thực hành

### Tình huống A — Connect timeout do route tới một backend bị lỗi

**Dữ kiện minh họa:**

~~~text
Gateway P nhận GET /health lúc 02:10 UTC.
P chọn backend 192.0.2.20:8443.
P phát SYN, không thấy SYN-ACK trong 1 giây.
Gateway log: upstream connect timeout.
Backend B khác 192.0.2.21:8443 trả 200.
~~~

**Quan sát:** một attempt không hoàn thành establishment tới backend A từ gateway P. **Giả thuyết:** backend IP/route/ACL, listener hoặc đường trả; B hoạt động không đủ kết luận A là host down. **Phép thử:** so route/security policy và capture SYN/SYN-ACK hai phía A/P. Không tăng read timeout vì request chưa được gửi.

### Tình huống B — Backend xử lý chậm, proxy hết header read timeout

~~~text
Gateway P -> Backend S TCP/TLS connect: 15 ms
P gửi request headers đầy đủ lúc T0
S log handler started: T0 + 10 ms
S log dependency DB query duration: 4.5 s
Gateway header/read timeout: 3 s
Client nhận HTTP 504 lúc T0 + 3 s
~~~

**Diễn giải:** có bằng chứng gateway đã gửi request, backend xử lý và dependency vượt budget trước response headers. **Không kết luận** root cause là timer quá nhỏ; xem DB latency, lock/thread pool và deadline được yêu cầu. Tăng timeout có thể giảm 504 nhưng làm client chờ lâu và giữ resources, chưa sửa DB bottleneck.

### Tình huống C — Response streaming có dữ liệu nhưng timeout toàn request

Backend gửi một chunk mỗi 2 giây; `read gap timeout=5 s` nhưng `overall route timeout=20 s`. Stream kéo dài 30 giây.

**Kết luận:** mỗi khoảng đọc 2 giây **không vượt** read gap 5 giây; tuy nhiên total route budget 20 giây có thể hết trước khi stream hoàn tất. Phân biệt timer tổng với timer giữa reads, xem stream policy. Không kết luận “read timeout bị bỏ qua” vì stream dài hơn 5 giây.

### Tình huống D — Sau 60 giây idle, request đầu bị reset

Pool ở gateway giữ kết nối tới backend. LB upstream đóng idle ở khoảng 60 giây; gateway dùng lại stale socket khi request mới tới, log upstream connection reset rồi request kế trên connection mới thành công.

**Giả thuyết:** keepalive idle timeout không đồng bộ/race pool reuse. **Bằng chứng:** FIN/RST, connection reuse counter, idle duration và upstream selected host. Cần xem pool lifetime/idle policy/retry idempotent trước khi thay timer. Không gọi reset này là TCP connect timeout trừ khi log đúng là establishment timeout.

### Tình huống E — gRPC streaming bị ngắt dù PING đều

Client có bidirectional RPC, ứng dụng 40 giây không có message; HTTP/2 PING hoạt động, nhưng proxy ghi **stream idle timeout=30 giây** và phát RST_STREAM.

**Diễn giải:** liveness cấp connection không bảo đảm **progress cấp stream**. Cần xem định nghĩa stream idle của proxy và nhu cầu event stream im lặng hợp lệ, deadline, app heartbeat policy và tài nguyên. Không tăng PING rate; có thể còn bị server phản đối.

### Tình huống F — Client hết deadline trước gateway read timeout

~~~text
Client gRPC deadline: 2 s
Gateway upstream read timeout: 10 s
Backend response: 4 s

T+2: client hủy RPC, có thể phát RST_STREAM CANCEL
T+4: backend hoàn thành nhưng client đã rời
Gateway có thể ghi downstream remote close/cancel.
~~~

**Quan sát:** client deadline là mốc kết thúc trước. Không sửa gateway read timeout từ 10 lên 30 giây để “cứu” RPC 2 giây. Cần tối ưu backend/dependency, queue và SLA, hoặc thống nhất deadline nếu thực sự yêu cầu chờ lâu hơn.

### Tình huống G — Pool queue làm request timeout nhưng backend CPU thấp

Gateway giới hạn upstream connections/HTTP/2 stream slots. Nhiều RPC streaming dài chiếm slot; unary RPC mới phải chờ 5 giây trước khi phát request. Backend CPU không cao, không có request ID tương ứng.

**Giả thuyết:** nghẽn admission/connection pool **trước backend**. Đọc pending queue, active streams, max concurrent, connection count và time-to-open-stream. Không kết luận TCP connect timeout nếu chưa có SYN hoặc stream open.

### Tình huống H — HTTP 200 headers nhưng body bị đóng do read timeout

Upstream gửi HTTP 200 và một phần body, sau đó 8 giây không phát dữ liệu; proxy read gap là 5 giây. Client thấy response bắt đầu 200 nhưng body bị truncate/HTTP2 RST_STREAM.

**Diễn giải:** gateway có thể không đổi status thành 504 sau khi response headers đã gửi. Phải ghi **response incomplete**, missing END_STREAM hoặc TCP close/reset, ứng dụng nhận được bao nhiêu dữ liệu và proxy error log; HTTP 200 ở headers **không đồng nghĩa** request hoàn tất.

### Tình huống I — HTTP 504 ở edge nhưng lỗi thực ở proxy thứ hai

Edge E gọi Gateway P; P gọi Backend S. P kết nối S thành công nhưng read timeout lúc 3 giây, trả 504 về E; E chuyển 504 tới client. Access log E chỉ ghi `upstream_status=504` từ P.

**Suy luận:** E **đã nhận HTTP 504 từ upstream P**; không đủ nói E tự hết connect timeout. Phải ghép request ID sang P để thấy read timeout tại P→S. Đây là lý do luôn xác định **proxy nào phát lỗi đầu tiên**.

## 17. Các sai lầm thường gặp khi xử lý timeout

### 17.1. “Tăng hết mọi timeout sẽ giải quyết”

Tăng timeout chỉ khiến các bên **đợi lâu hơn**. Nếu backend thực sự bị deadlock, queue overload hoặc dependency không phản hồi, kết nối treo dài hơn có thể chiếm worker/connection/memory nhiều hơn và làm tải tăng. Phải tìm nguyên nhân và đo p95/p99, queue, retry amplification.

### 17.2. “504 là lỗi đường Internet của người dùng”

Không chắc. Client có thể kết nối edge nhanh, còn edge/gateway chờ upstream. Xem connect/TLS time client và proxy logs ở từng hop trước khi kết luận mạng người dùng.

### 17.3. “Connect timeout và read timeout đều do server chậm”

Connect timeout có thể do network/ACL/route/listener/backlog hoặc connection establishment; read timeout thường xảy ra **sau khi đã qua một phần establishment** và có thể do backend/transport/flow control. Hai dấu hiệu yêu cầu điểm đo khác nhau.

### 17.4. “Read timeout = tổng thời gian response”

Không phải luôn đúng. NGINX `proxy_read_timeout` là ví dụ inter-read timer; overall route/request deadline có ngữ nghĩa khác. Hãy xem **đúng setting và phiên bản**.

### 17.5. “Một response 200 nghĩa không có timeout”

Nếu body/trailers chưa hoàn tất và downstream stream bị reset, HTTP 200 ban đầu **không chứng minh** giao dịch thành công. Đặc biệt với gRPC, HTTP 200 có thể đi kèm `grpc-status` báo lỗi trong trailers.

### 17.6. “PING được backend nghĩa upstream TCP/TLS healthy”

ICMP Echo, TCP connect, TLS handshake và HTTP/gRPC response là các tầng khác nhau. Ping có thể được cho phép khi TCP port bị chặn, hoặc bị chặn khi ứng dụng hoạt động.

### 17.7. “Idle timeout nghĩa proxy có lỗi”

Đóng connection idle sau thời gian dự kiến có thể là **hành vi bình thường**. Sự cố là request bị ảnh hưởng bởi race/reuse, reconnect kém, timeout không tương thích hoặc stream bị đóng sớm so với yêu cầu nghiệp vụ.

### 17.8. “Retry mọi request là an toàn”

Retry có thể tạo xử lý trùng cho POST/PUT không idempotent, RPC có side effect, hoặc tạo **retry storm** khi upstream đang quá tải. Chỉ retry có kiểm soát theo policy, giới hạn attempts/budget và có request ID/idempotency key thích hợp.

## 18. Mẫu biên bản sự cố timeout proxy/upstream

~~~text
Incident ID / người ghi:
Thời gian UTC và khoảng thời gian ảnh hưởng:
Client/app, URL hoặc gRPC service/method, lỗi nguyên văn:
HTTP status / gRPC status / TCP FIN/RST / HTTP2 reset:
Client deadline và cURL timing (nếu có):
Proxy chain A→B→C, hop phát lỗi đầu tiên:
Frontend SNI/ALPN, upstream IP:port, TLS upstream:
Request ID / trace ID / connection ID / stream ID:
Backend/upstream được chọn qua discovery/DNS:
Active/pending connection/stream count và pool reuse:
Attempt count, retry reason, per-try/total budget:
Timer **thực sự** hết: connect/read/header/idle/route/deadline:
Tên setting và giá trị cấu hình hiệu lực, version sản phẩm:
T0 client request; T1 proxy ingress; T2 upstream selection:
T3 TCP SYN; T4 connected/TLS; T5 request forwarded:
T6 response header; T7 body chunk; T8 stream closed:
Upstream connect/header/response times từng attempt:
Proxy error log và downstream/upstream statuses riêng:
Backend received time, handler/dependency time, response time:
TCP retransmission/send queue, TLS errors, route/ACL counters:
Idle duration và bên phát FIN/RST, nếu có:
Capture points, interface, drop stats, đồng hồ/UTC offset:
Quan sát E1/E2/E3; giả thuyết H1/H2 và điểm phản bác:
Phép thử tiếp theo ít tác động, người được phép:
Thay đổi, cấu hình trước, canary, rollback và tác động:
Kết quả so sánh trước–sau; phạm vi kết luận:
~~~

**Ví dụ kết luận đủ chặt chẽ:**

> Lúc 02:10 UTC, gateway P ghi `upstream connect timeout` cho attempt tới backend IP S:8443 sau khoảng 1 giây, trong khi chưa có HTTP request tới S theo log đang có. Capture tại P cho thấy SYN phát ra nhưng không thấy SYN-ACK về; hiện chỉ xác nhận establishment P→S không hoàn tất tại điểm P, **chưa xác định** SYN bị mất trên đường đi, S không phản hồi hay gói trả về không tới P. Bước tiếp theo là đối chiếu capture/log phía S và ACL/routing cùng cửa sổ, không tăng `read_timeout`.

Mẫu kết luận này chỉ nêu điều **đã chứng minh**, phân biệt rõ với giả thuyết và phép thử tiếp, tránh sửa routing/firewall theo phỏng đoán.

## 19. Bài tập tự đánh giá và đáp án

### Bài 1 — Connect hay read?

Gateway chưa kết nối được backend; capture P thấy SYN retransmissions nhưng không SYN-ACK. Log ghi upstream connect timeout. Có nên tăng upstream read timeout trước?

**Đáp án:** không. Read timer không giải quyết việc TCP establishment chưa xong. Xem backend IP/port, route, security policy, listener, backlog, đường SYN/SYN-ACK và log hai phía.

### Bài 2 — Response dài hơn read timeout

Nginx `proxy_read_timeout` đặt 5 giây. Backend stream body trong 30 giây nhưng có data chunk mỗi 1 giây, không có overall timeout ngắn hơn. Có chắc NGINX phải timeout ở giây thứ 5?

**Đáp án:** không. Với ngữ nghĩa inter-read của `proxy_read_timeout`, việc nhận dữ liệu liên tục trước khi mỗi khoảng 5 giây hết có thể duy trì response. Cần xác nhận effective config, buffering và timer khác.

### Bài 3 — Idle bình thường

Một keepalive connection đóng bằng FIN sau 60 giây không request, request tiếp theo mở connection mới và trả 200. Đây có phải sự cố?

**Đáp án:** chưa. Đóng idle là hành vi hợp lệ nếu theo policy. Sự cố chỉ khi request bị ảnh hưởng, reconnect chậm/lỗi hoặc timeout không phù hợp yêu cầu.

### Bài 4 — Client deadline ngắn hơn gateway

Client đặt deadline 2 giây; gateway read timeout 10 giây; backend trả sau 4 giây. Bên nào có thể chủ động hủy trước?

**Đáp án:** client có thể hết deadline trước và cancel request. Tăng read timeout gateway từ 10 lên 20 giây không giúp request có deadline 2 giây.

### Bài 5 — Đã có HTTP 200 rồi body bị ngắt

Proxy đã chuyển response headers 200 cho client, sau đó body im lặng vượt read gap timeout. Client nhận body thiếu. Nên báo thành công HTTP 200 không?

**Đáp án:** không. Headers 200 đã gửi, nhưng response chưa hoàn tất đúng. Cần ghi stream truncated/RST/FIN, số bytes nhận và proxy error log; proxy có thể không đổi được status sang 504 sau khi gửi headers.

### Bài 6 — Pool wait khác TCP connect

Gateway pending queue tăng, các request timeout trước khi mở TCP connection/HTTP2 stream. Có thể gọi đây là upstream TCP connect timeout không?

**Đáp án:** chưa. Nếu chưa phát SYN, request đang chờ **pool/admission/stream slot**, hoặc hết overall budget. Kiểm tra queue length, connection pool, max streams, time-to-dispatch.

### Bài 7 — gRPC stream idle nhưng HTTP/2 PING vẫn chạy

Một bidi RPC không có message mới 40 giây. Proxy stream idle timer 30 giây reset stream; HTTP/2 PING vẫn bình thường. Điều này có mâu thuẫn không?

**Đáp án:** không. PING cấp connection không nhất thiết làm mới stream idle timer. Cần xem chính sách stream progress, deadline và heartbeat hợp lệ của ứng dụng.

### Bài 8 — HTTP 504 do proxy nào?

Client nhận 504 từ Edge E. E log cho thấy P đã trả `upstream_status=504`. P log ghi read timeout tới S. Ai phát timeout gốc theo bằng chứng?

**Đáp án:** proxy P ghi read timeout khi giao tiếp S, còn E có thể chỉ chuyển tiếp HTTP 504. Phải xác nhận request ID từng chặng và log P để không quy connect timeout cho E.

### Bài 9 — Connect time từ cURL là upstream connect time?

Client cURL báo `time_connect=0.02s` và HTTP 504 sau 3 giây. Có thể nói gateway→backend connect mất 20 ms không?

**Đáp án:** không. cURL đo connection của **client tới peer mà cURL dùng**, thường là edge/frontend. Gateway upstream connect phải lấy từ log/telemetry gateway hoặc capture ở chặng P→S.

### Bài 10 — Retry làm tăng áp lực

Một endpoint tạo thanh toán bị read timeout. Đồng nghiệp muốn retry mỗi lỗi 3 lần tức thì. Cần điều kiện nào trước?

**Đáp án:** xác minh request có thể đã được backend xử lý hay chưa, idempotency key, retry policy, timeout budget và tải. Retry không kiểm soát có thể tạo thanh toán trùng hoặc retry storm.

### Bài 11 — TLS upstream lỗi có phải read timeout?

Gateway TCP connect tới S thành công nhưng TLS client certificate bị server từ chối, server phát TLS alert và đóng. Kết luận nào đúng?

**Đáp án:** thất bại upstream TLS handshake/authentication theo bằng chứng; không gọi trực tiếp là HTTP read timeout hoặc TCP connect timeout nếu TCP đã lên và alert rõ ràng. Kiểm tra mTLS, trust chain, SNI và log.

### Bài 12 — CPU thấp nhưng timeout cao

Backend CPU còn nhiều tài nguyên, gateway báo 40 RPC chờ slot trước khi gửi HEADERS; gRPC deadline 1 giây. Tăng worker threads backend có phù hợp không?

**Đáp án:** chưa đủ bằng chứng. Ưu tiên kiểm tra upstream connection/HTTP2 stream pool, max concurrency, long-lived streams, pending queue và time-to-open-stream; backend có thể chưa nhận request.

## 20. Checklist trước khi kết luận loại timeout

- [ ] Đã ghi **đúng client, proxy chain, upstream IP:port, thời gian UTC, request ID**.
- [ ] Đã phân biệt hop phát lỗi HTTP đầu tiên với hop chỉ chuyển tiếp status.
- [ ] Đã phân biệt **DNS/pool wait/TCP connect/TLS** với **upstream read** và **idle**.
- [ ] Đã xác minh connect/handshake có hoàn thành trước khi gọi read timeout.
- [ ] Đã tách **chờ response headers**, **khoảng đợi body chunk**, **overall deadline**.
- [ ] Với streaming/SSE/gRPC, đã xem deadline, heartbeat, stream idle, connection idle và flow control.
- [ ] Với lỗi sau idle, đã xem pool reuse, keepalive policy, NAT/LB timeout và chiều FIN/RST.
- [ ] Đã đọc effective timeout setting và định nghĩa đúng sản phẩm/phiên bản, không so tên chung chung.
- [ ] Đã ghi retry count và per-attempt timing; không trộn nhiều backend thành một duration.
- [ ] Đã xem connection/stream pending queues, active count và các giới hạn concurrency.
- [ ] Đã phân biệt HTTP 502/503/504, 499 log, gRPC status, TCP RST và HTTP2 RST_STREAM.
- [ ] Đã đối chiếu client, proxy và backend logs để dựng timeline T0→T10.
- [ ] Khi cần capture, đã bắt **đúng hai điểm**, giới hạn gói/thời gian, kiểm tra capture drop và clock offset.
- [ ] Đã bảo vệ token/cookie, hostname nội bộ và TLS data khi lưu log/pcap.
- [ ] Không tăng mọi timeout, hạ TLS hoặc bật retry hàng loạt trước khi có bằng chứng.
- [ ] Nếu sửa, đã có baseline, owner, canary, SLA/deadline phù hợp, giám sát tải và rollback.
- [ ] Kết luận nêu rõ **timer nào hết, ở hop nào, sau mốc nào và dữ kiện nào còn thiếu**.

**Kết luận bài học:** **Upstream connect timeout** cho biết một pha thiết lập upstream connection không hoàn tất theo budget áp dụng; **upstream read timeout** liên quan việc không nhận được phản hồi/dữ liệu từ peer trong pha đọc; **idle timeout** liên quan khoảng không hoạt động của connection hoặc stream. Nhưng tên timer và thời điểm reset phụ thuộc sản phẩm, nên **HTTP 504, TCP RST hay gRPC deadline không tự xác định loại timeout**. Chẩn đoán hiệu quả phải dựa vào timeline DNS → TCP/TLS → request → response, proxy/back-end logs, connection pool, idle lifecycle và packet evidence, rồi mới quyết định thay đổi thời hạn hoặc cấu hình với khả năng rollback.

