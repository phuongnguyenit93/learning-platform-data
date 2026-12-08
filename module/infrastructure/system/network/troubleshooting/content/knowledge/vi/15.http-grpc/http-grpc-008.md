# Chẩn đoán HTTP/2: thương lượng, reset stream và giới hạn đồng thời

## Mục tiêu học tập

Trong chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**, một dịch vụ có thể kết nối TCP thành công, xác thực TLS hợp lệ nhưng vẫn lỗi vì **HTTP/2 không được thương lượng**, một **stream bị reset**, hoặc các request mới **phải đợi slot đồng thời** trên một connection. Các triệu chứng như HTTP 502/503/504, gRPC UNAVAILABLE, RESOURCE_EXHAUSTED, DEADLINE_EXCEEDED và timeout có thể xuất phát từ những tầng khác nhau.

Bài học này rèn quy trình quan sát từ **DNS/IP/TCP → TLS/ALPN → HTTP/2 connection → stream → HTTP/gRPC**, sử dụng công cụ đo, frame-level logs, packet capture và telemetry để khoanh vùng nguyên nhân. Mục tiêu là không đổi giới hạn, restart proxy, hạ TLS hoặc bật retry theo phỏng đoán.

Sau khi học, bạn có thể:

1. Phân biệt ALPN `h2` qua TLS với `h2c` trên cleartext, đọc preface và SETTINGS.
2. Nhận biết stream ID, HEADERS, DATA, END_STREAM, RST_STREAM, GOAWAY và WINDOW_UPDATE.
3. Phân biệt **TCP RST**, **HTTP/2 RST_STREAM**, **HTTP/2 GOAWAY**, **HTTP status** và **gRPC status**.
4. Giải thích SETTINGS_MAX_CONCURRENT_STREAMS ở **mỗi HTTP/2 connection**, hiện tượng chờ slot và ảnh hưởng của gRPC streams sống lâu.
5. Tách lỗi stream concurrency khỏi flow-control stall, TCP retransmission và backend queue.
6. Dùng cURL, OpenSSL, nghttp, grpcurl, Windows/PowerShell và log hai đầu để kiểm chứng một giả thuyết với ít tác động.

> **Nguyên tắc:** phải ghi đúng **endpoint, connection, stream ID, chiều phát frame, thời điểm, mã lỗi và chặng proxy/backend**. ALPN chọn h2 chưa chứng minh request thành công; một stream bị reset không tự chứng minh cả connection hỏng.

## 1. Mô hình đường đi: một request có thể đi qua nhiều phiên HTTP

~~~text
Client gRPC hoặc HTTP/2
       |
       | DNS -> IPv4/IPv6 -> TCP/443 -> TLS/ALPN h2
       v
Connection C1: Client <-> Frontend load balancer / reverse proxy
       |
       +--- Stream 1: GET /health
       +--- Stream 3: RPC /Service/Call
       +--- Stream 5: RPC khác
       |
       v
Proxy tới backend trên Connection C2
       |  có thể HTTP/2, HTTP/1.1, TLS hoặc plaintext theo thiết kế
       v
Service/backend
~~~

Connection C1 và C2 **không nhất thiết dùng cùng giao thức, stream ID hay TLS policy**. Proxy có thể kết thúc TLS phía client và tạo một HTTP/2 connection mới phía upstream. Một dòng log `upstream stream reset` không tự chỉ ra có RST_STREAM trên C1, C2 hay một tầng khác.

| Lớp | Bằng chứng cần lấy | Không thể kết luận |
| --- | --- | --- |
| DNS | QNAME, resolver, RCODE, IP đã chọn | Stream limit hoặc gRPC handler lỗi |
| TCP | SYN/SYN-ACK, connect time, RST/FIN, retransmission | ALPN h2 hoạt động |
| TLS | TLS version, certificate verify, SNI, ALPN đã chọn | SETTINGS hoặc một stream thành công |
| HTTP/2 connection | Preface, SETTINGS/ACK, GOAWAY, TCP connection ID | Backend xử lý mọi RPC |
| HTTP/2 stream | Stream ID, HEADERS/DATA, END_STREAM, RST_STREAM | Cả connection bắt buộc đóng |
| HTTP/gRPC | HTTP status, gRPC trailers, deadline, request ID | Lỗi transport là nguyên nhân duy nhất |

Trong bài, `api.example.test` và `192.0.2.20` chỉ là **dữ liệu tài liệu**. Khi thực hành phải thay bằng endpoint được phép và dùng request đọc an toàn.

## 2. Thương lượng HTTP/2 qua TLS và ALPN

Với HTTP/2 chạy trên TLS qua TCP, client thường đưa các protocol identifier như `h2` và `http/1.1` trong ALPN extension của ClientHello. Server chọn protocol phù hợp. TLS handshake thành công nhưng ALPN chọn `http/1.1` có thể là fallback hợp lệ của web client, song **không đáp ứng một gRPC client tiêu chuẩn cần HTTP/2**.

~~~text
Client                                  Server
  |---- TCP SYN ----------------------->|
  |<---------------------- SYN-ACK -----|
  |---- TCP ACK ----------------------->|
  |---- TLS ClientHello --------------->|
  |     ALPN: h2, http/1.1             |
  |<--- TLS handshake -----------------|
  |     ALPN chosen: h2                 |
  |==== HTTP/2 preface/SETTINGS =======>|
  |<=== HTTP/2 SETTINGS/ACK ============|
  |==== HEADERS/DATA của stream ======>|
~~~

**Các mốc độc lập:**

- TCP thành công không chứng minh TLS thành công.
- TLS thành công không chứng minh ALPN chọn h2.
- ALPN chọn h2 chưa chứng minh HTTP/2 preface/SETTINGS hợp lệ.
- SETTINGS được trao đổi chưa chứng minh một stream đã hoàn tất.
- HTTP status 200 chưa chứng minh gRPC status là OK.

**Đặc biệt với TLS 1.3:** ALPN mà server chọn thường nằm trong **EncryptedExtensions**, bị mã hóa sau ServerHello. Packet capture chưa giải mã có thể thấy ALPN **đề xuất** từ ClientHello nhưng không đọc được ALPN **đã chọn**. Dùng endpoint TLS log, OpenSSL/cURL hoặc telemetry được phép khi cần.

### 2.1. h2 và h2c không giống nhau

- **h2:** HTTP/2 qua TLS, thương lượng giao thức bằng ALPN.
- **h2c:** HTTP/2 cleartext, có thể dựa trên HTTP/1.1 Upgrade hoặc prior knowledge giữa client và server.
- HTTP/1.1 `Upgrade: h2c` không phải TLS ALPN và không phải tất cả proxy/client đều hỗ trợ.
- **Prior knowledge** nghĩa là client bắt đầu HTTP/2 ngay trên kết nối cleartext đã biết hỗ trợ.

Không gửi HTTP/2 cleartext preface tới TCP/443 đang chờ TLS rồi gọi lỗi đó là “HTTP/2 không tương thích”. Không đề xuất bỏ TLS trong mạng production để chữa sự cố h2.

## 3. HTTP/2 connection preface, SETTINGS và ACK

Ở HTTP/2, client connection preface có chuỗi magic 24 byte:

~~~text
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n
~~~

Chuỗi này chỉ là dấu hiệu nhận diện HTTP/2, **không phải một HTTP/1.1 request thông thường**. Sau phần mở đầu, client gửi SETTINGS; server cũng gửi SETTINGS của mình. Khi nhận SETTINGS từ peer, mỗi bên gửi **SETTINGS frame với ACK** theo quy tắc HTTP/2.

~~~text
Client                                  Server
  |---- connection preface ------------->|
  |---- SETTINGS (client values) -------->|
  |<--- SETTINGS (server values) ---------|
  |---- SETTINGS ACK -------------------->|
  |<--- SETTINGS ACK ---------------------|
  |---- HEADERS stream=1 ---------------->|
  |<--- HEADERS/DATA stream=1 ------------|
~~~

Sơ đồ chỉ là **trình tự minh họa**, không phải yêu cầu mọi request phải đợi cả hai ACK hoàn tất; implementation có thể gửi frame trong khi các SETTINGS đang được áp dụng theo protocol.

Một SETTINGS có **cờ ACK** không được chứa payload SETTINGS. Nếu peer không ACK SETTINGS trong thời hạn mà implementation áp dụng, HTTP/2 có error code **SETTINGS_TIMEOUT**; đây **không phải** gRPC DEADLINE_EXCEEDED.

Các câu hỏi nên đọc từ log:

- Client/server có thực sự trao đổi HTTP/2 SETTINGS không?
- Giá trị settings từ mỗi phía là bao nhiêu, có thay đổi giữa phiên không?
- ACK đã được nhìn thấy ở đúng connection chưa?
- Có frame error ở connection hay chỉ stream?
- Client có sai protocol do endpoint thực chất chạy HTTP/1.1 hay chưa có TLS?

## 4. Multiplexing, stream ID và trạng thái stream

HTTP/2 cho phép nhiều streams chia sẻ một TCP/TLS connection; HEADERS và DATA của các stream có thể **xen kẽ**.

~~~text
Connection C1
  HEADERS      stream 1  GET /a
  HEADERS      stream 3  POST /rpc.Service/Method
  DATA         stream 3
  DATA         stream 1
  RST_STREAM   stream 3  CANCEL
  DATA         stream 1  END_STREAM
  HEADERS      stream 5  GET /health
~~~

- **Stream 0** dành cho frame cấp connection, không phải một HTTP request stream.
- Stream do client khởi tạo thường dùng ID **lẻ** như 1, 3, 5; stream do server khởi tạo trong ngữ cảnh phù hợp dùng ID **chẵn**.
- Stream ID tăng theo chiều khởi tạo và **không được tái sử dụng** trong connection.
- Các trạng thái gồm **idle, open, half-closed (local/remote), closed**, cùng trạng thái reserved khi áp dụng.
- **END_STREAM** nghĩa là bên phát đã kết thúc chiều gửi trên stream; chiều kia có thể vẫn mở.
- Trong gRPC bidirectional streaming, một stream có thể mở rất lâu và chiếm slot đồng thời.

**Không ghép stream ID 1 trên Connection C1 với stream ID 1 trên Connection C2**. Mỗi HTTP/2 connection có không gian stream ID riêng, và proxy có thể tái tạo/đổi ID khi chuyển tiếp.

### 4.1. HEADERS, DATA và trailers

| Thành phần | Tác dụng | Điều dễ nhầm |
| --- | --- | --- |
| HEADERS | Mang HTTP headers hoặc trailers | Không phải plain-text HTTP/1.1 |
| CONTINUATION | Tiếp tục header block bị chia frame | Thiếu/sai thứ tự có thể là protocol error |
| END_HEADERS | Kết thúc header block | Khác END_STREAM |
| DATA | Mang body hoặc dữ liệu RPC | Cần flow-control credit |
| END_STREAM | Kết thúc chiều gửi của stream | Không tự chứng minh HTTP/gRPC thành công |
| RST_STREAM | Kết thúc một stream với HTTP/2 error code | Không phải TCP RST |
| GOAWAY | Báo không tiếp tục nhận stream mới trên connection | Có thể là graceful drain |
| WINDOW_UPDATE | Cấp thêm flow-control credit | Không tăng giới hạn stream count |
| PING | Kiểm tra/keepalive cấp connection | Có thể bị chính sách giới hạn tần suất |

HTTP/2 dùng **HPACK** cho nén header. Lỗi giải mã/trạng thái nén header có thể gây **COMPRESSION_ERROR**; packet capture thiếu gói hoặc không giải mã TLS không đủ để quy kết server thật có lỗi HPACK.

### 4.2. HTTP/2 pseudo-headers

Request HTTP/2 thường có các trường như `:method`, `:scheme`, `:authority`, `:path`. Chúng không phải những dòng header HTTP/1.1 thông thường và phải tuân thủ quy tắc framing/ordering phù hợp. Gửi một request h2 qua proxy có thể thay route theo `:authority` hoặc cấu hình tương đương.

Trong gRPC tiêu chuẩn, request thường dùng HTTP/2 POST tới RPC path và `content-type: application/grpc` hoặc biến thể tương ứng. Nhận HEADERS hợp lệ chưa chứng minh protobuf message được backend xử lý thành công.

## 5. RST_STREAM, TCP RST và đóng stream bình thường

**RST_STREAM** là HTTP/2 frame **type 0x3**, mang stream ID khác 0 và một **HTTP/2 error code**. Nó đóng một stream mà không mặc định đóng connection.

**TCP RST** là cờ TCP reset toàn kết nối; khi xảy ra, nhiều HTTP/2 streams đang chia sẻ connection có thể thất bại cùng lúc.

~~~text
A. RST_STREAM một request
Client --HEADERS stream 1---> Server
Client <--RST_STREAM 1 CANCEL-- Server
Client --HEADERS stream 3---> Server
Client <--HTTP 200 stream 3--- Server
Connection vẫn còn hoạt động.

B. TCP reset
Client --HEADERS streams 1,3,5 --> Server
Client <--TCP RST---------------- Server
Các streams trên TCP connection có thể cùng gián đoạn.

C. GOAWAY graceful
Client <--GOAWAY last-stream-id=5 NO_ERROR-- Server
Các stream hợp lệ đang được xử lý có thể hoàn tất;
request mới dùng connection khác.
~~~

**Nguồn frame quyết định cách suy luận.** Nếu client gửi RST_STREAM CANCEL ngay lúc RPC deadline hết, đây có thể là **hủy request từ phía client**, không chứng minh server crash. Nếu proxy gửi RST_STREAM ở downstream khi upstream connection fail, phải đọc proxy log để biết lỗi ở chặng nào.

Một stream có thể nhận HEADERS `:status=200`, rồi bị RST_STREAM trước khi nhận đủ DATA/END_STREAM. **Không ghi request thành công** chỉ vì đã thấy HTTP 200 ở response headers.

### 5.1. END_STREAM và RST_STREAM không giống nhau

`END_STREAM` là cờ báo bên gửi đã gửi xong phần data/headers của mình theo ngữ nghĩa HTTP/2. `RST_STREAM` báo stream bị đóng bằng cơ chế reset. Các frame đã ở trên đường có thể tiếp tục tới sát thời điểm reset; không coi một DATA frame đến sau reset trong capture là bằng chứng tự động rằng peer hỏng nếu chưa đối chiếu thời gian/trạng thái.

## 6. Mã lỗi HTTP/2 thường gặp

| HTTP/2 error code | Hex | Hướng điều tra | Điều không thể kết luận riêng từ mã |
| --- | --- | --- | --- |
| `NO_ERROR` | 0x0 | Thường gặp khi GOAWAY để drain | Mọi RPC đã hoàn tất |
| `PROTOCOL_ERROR` | 0x1 | Vi phạm framing/state | Thiết bị nào hoặc frame nào chắc chắn gây lỗi |
| `INTERNAL_ERROR` | 0x2 | Lỗi nội bộ endpoint | Backend CPU là nguyên nhân |
| `FLOW_CONTROL_ERROR` | 0x3 | Vi phạm HTTP/2 flow control | Chỉ là TCP congestion |
| `SETTINGS_TIMEOUT` | 0x4 | Chờ SETTINGS ACK quá hạn | gRPC deadline |
| `STREAM_CLOSED` | 0x5 | Frame không hợp lệ ở stream closed | Router mất gói |
| `FRAME_SIZE_ERROR` | 0x6 | Kích thước frame không hợp lệ | Bắt buộc do MTU |
| `REFUSED_STREAM` | 0x7 | Stream bị từ chối trước app processing theo protocol | HTTP 503 hoặc request chắc chắn có thể retry tùy ý |
| `CANCEL` | 0x8 | Stream không còn cần thiết/hủy | Chắc chắn server phát hoặc server lỗi |
| `COMPRESSION_ERROR` | 0x9 | HPACK/header compression failure | Nội dung body nén lỗi |
| `CONNECT_ERROR` | 0xA | Lỗi kết nối trong ngữ cảnh protocol | TCP connect đầu client luôn fail |
| `ENHANCE_YOUR_CALM` | 0xB | Peer nhận định hành vi quá tải/không phù hợp | Luôn do quá nhiều requests |
| `INADEQUATE_SECURITY` | 0xC | Mức bảo mật không phù hợp yêu cầu | Nên tắt xác thực TLS |
| `HTTP_1_1_REQUIRED` | 0xD | Peer yêu cầu HTTP/1.1 trong ngữ cảnh liên quan | HTTP status 505 |

### 6.1. REFUSED_STREAM và retry

`REFUSED_STREAM` có ngữ nghĩa **stream bị từ chối trước khi xử lý ứng dụng** tại endpoint phát theo giao thức, nên client có thể cân nhắc retry. Nhưng trong hệ thống có **proxy, upstream, request có side effect, retry tự động**, phải xác định RPC đã qua chặng nào và tính idempotent của thao tác.

**Không retry POST tạo thanh toán hoặc dữ liệu 10 lần tức thì** nếu chưa có idempotency key/semantics rõ ràng, dù trace có REFUSED_STREAM. Cần xem request ID và log backend để không gây xử lý trùng.

### 6.2. ENHANCE_YOUR_CALM và gRPC keepalive

HTTP/2 **PING** là frame cấp connection. Một số hệ thống gRPC dùng PING để keepalive; nếu gửi quá thường xuyên, server có thể phát **GOAWAY ENHANCE_YOUR_CALM** và debug data như `too_many_pings` tùy implementation.

Không có một tần suất chuẩn bắt buộc giống nhau trên mọi server. Đọc **keepalive config hai phía, idle policy, allow ping without calls, connection age** và log server trước khi thay đổi.

## 7. GOAWAY và Last-Stream-ID

GOAWAY là HTTP/2 frame **type 0x7** báo connection sẽ không nhận thêm các stream mới theo các giới hạn mà nó thông báo. Nó mang **Last-Stream-ID, error code** và có thể có debug data.

~~~text
Client                                   Server
  |---- stream 1: GET /a ---------------->|
  |---- stream 3: GET /b ---------------->|
  |<--- GOAWAY last-stream-id=3 NO_ERROR --|
  |<--- response stream 1 ---------------|
  |<--- response stream 3 ---------------|
  |---- request mới trên connection mới ->|
~~~

- **Last-Stream-ID không phải số lượng streams**; nó cho biết ID cao nhất có thể đã được xử lý theo ngữ nghĩa GOAWAY.
- Với stream có ID lớn hơn Last-Stream-ID, client có thể có cơ sở để retry vì chưa được xử lý tại peer, nhưng cần xem **topology và side effects**.
- GOAWAY **không nhất thiết đóng TCP ngay**; connection có thể drain các stream đang hoạt động.
- GOAWAY **NO_ERROR** khi rolling deploy, connection rotation hoặc graceful shutdown có thể là **bình thường**.
- GOAWAY có lỗi protocol/resource khác với drain NO_ERROR; phải đọc error code, debug data và stream outcomes.

Nếu log ghi nhiều GOAWAY nhưng client reconnect nhanh và không có RPC errors, chưa có bằng chứng outage. Nếu client cứ reconnect/GOAWAY và RPC deadline tăng, cần kiểm tra **keepalive, shutdown/drain timeout, LB config và connection reuse**.

## 8. Giới hạn đồng thời: SETTINGS_MAX_CONCURRENT_STREAMS

**SETTINGS_MAX_CONCURRENT_STREAMS** là HTTP/2 setting báo số **streams đồng thời** peer được phép khởi tạo trên **một HTTP/2 connection**.

Điều này **không tương đương**:

- Số TCP connections toàn service.
- Số worker threads của backend.
- Số requests/giây cho cả cluster.
- Số socket đang hoạt động của hệ điều hành.
- Số bytes có thể gửi qua flow-control window.
- Giới hạn deadline của một RPC.

### 8.1. Ví dụ giới hạn 2 streams

~~~text
Server SETTINGS_MAX_CONCURRENT_STREAMS = 2

Connection C1:
  Stream 1  OPEN          [slot 1]
  Stream 3  HALF-CLOSED   [slot 2]
  Request muốn tạo Stream 5: đang chờ slot hoặc chọn connection khác
  Stream 1 CLOSED
  Stream 5 OPEN           [slot 1 được giải phóng]
~~~

Stream **open** và **half-closed** thuộc các trạng thái liên quan khi xét concurrency limit theo giao thức. Nếu server quảng bá 2, client tuân thủ phải tính các streams hiện hoạt, không mở thêm vượt mức đó trên connection. Cách thư viện xử lý khi hết slot có thể khác: **queue request, mở connection khác nếu được hỗ trợ hoặc báo lỗi**.

Nếu bên khởi tạo vẫn mở quá mức peer đã quảng bá, peer có thể xử lý lỗi theo protocol/implementation. **Không có quy tắc mọi server phải trả HTTP 503** khi hết HTTP/2 stream slots.

### 8.2. Ai đặt giới hạn và trong phạm vi nào?

Server gửi SETTINGS giới hạn **các streams client khởi tạo** trên connection. Client cũng có thể gửi SETTINGS giới hạn các streams peer được phép khởi tạo trong các ngữ cảnh phù hợp. Khi setting không được quảng bá, không có một giới hạn HTTP/2 cụ thể do setting đó áp vào, **không có nghĩa backend vô hạn tài nguyên**.

Giới hạn có thể được **cập nhật trong cùng connection**; cần đọc các SETTINGS thực tế theo thời điểm, không chỉ file cấu hình dự kiến. Với nhiều connection, mỗi connection có phạm vi riêng và tình trạng active streams khác nhau.

### 8.3. Long-lived gRPC streaming chiếm slot

Một unary RPC hoàn tất nhanh thường giải phóng slot; một **server-streaming, client-streaming hoặc bidirectional-streaming RPC** có thể giữ stream mở hàng phút hoặc hàng giờ.

Ví dụ:

~~~text
Một gRPC HTTP/2 connection:
  MAX_CONCURRENT_STREAMS = 100
  80 bidirectional streams đang hoạt động
  20 unary RPCs đang xử lý
  50 unary RPC mới đang pending tại client

Backend CPU vẫn còn rảnh,
nhưng RPC mới có thể hết deadline trước khi gửi HEADERS.
~~~

Điều tra cần đo: **active streams per connection, pending RPC count, time-to-open-stream, RPC deadline, connection pool size, time backend nhận HEADERS**. Tăng limit có thể chuyển nghẽn từ client sang backend và làm tiêu thụ memory/CPU lớn hơn. Đừng tăng đại trà nếu không có baseline.

### 8.4. Concurrency khác rate limit

Một connection có thể chỉ có 20 streams đồng thời nhưng tạo hàng nghìn request/giây nếu các streams kết thúc nhanh. Ngược lại, 100 streams lâu dài có thể dùng ít CPU nhưng chiếm toàn bộ slots. **Rate limit** thường tính requests/time, tokens, tenant hoặc service policy; không phải `MAX_CONCURRENT_STREAMS`.

## 9. HTTP/2 flow control: hết window khác hết stream slot

HTTP/2 có flow control cho **DATA frames** ở hai mức:

1. **Window của từng stream.**
2. **Window chung của connection.**

DATA cần còn credit ở cả hai mức. Receiver cấp thêm credit qua **WINDOW_UPDATE**. Đây là cơ chế riêng với TCP receive window và congestion control.

~~~text
Client                                  Server
  |---- HEADERS stream 1 ---------------->|
  |---- DATA (dùng window) -------------->|
  |---- DATA (dùng window) -------------->|
  |      stream window còn 0              |
  |      sender tạm dừng gửi DATA          |
  |<--- WINDOW_UPDATE stream 1 -----------|
  |---- DATA tiếp tục ------------------->|
~~~

**Đọc đúng:**

- `SETTINGS_INITIAL_WINDOW_SIZE` điều chỉnh initial flow-control window **của stream**, không trực tiếp connection window.
- `WINDOW_UPDATE` với **stream ID 0** cập nhật **connection window**; với ID stream khác 0 cập nhật window tương ứng.
- Window khởi đầu mặc định theo HTTP/2 là **65.535 octet** trong các điều kiện mặc định. Đây không phải tổng dung lượng request; window có thể được cập nhật tiếp.
- `SETTINGS_MAX_FRAME_SIZE` là giới hạn payload frame được chấp nhận, khác flow-control window.
- HEADERS không chịu **DATA flow-control window** theo cùng cách, nhưng vẫn chịu giới hạn header/compression/resource.
- **FLOW_CONTROL_ERROR** là vi phạm quy tắc, không phải chuyện sender đang chờ WINDOW_UPDATE hợp lệ.

Nếu DATA dừng mà không thấy RST_STREAM/GOAWAY, xem **window credit, server đọc body, socket receive queue, CPU, TCP receive window và packet loss**. Tăng max concurrent streams không giải quyết một receiver không tiêu thụ DATA.

### 9.1. HTTP/2 vẫn chạy trên một TCP byte stream

Các stream HTTP/2 cùng chia sẻ **TCP connection**. Nếu TCP đang chờ retransmission của một đoạn byte bị mất, nhiều HTTP/2 streams có thể bị trì hoãn do TCP giữ thứ tự byte. Nhưng chỉ thấy TCP retransmission **không đủ chứng minh** nó là nguyên nhân chính của HTTP timeout: cần timeline TCP, RTT, flow control và request deadlines.

## 10. gRPC: HTTP status, trailers và reset không đồng nghĩa

Một gRPC RPC tiêu chuẩn chạy trên HTTP/2, thường dùng **POST**, headers như `content-type: application/grpc` và **trailers** để mang kết quả RPC. Trong trường hợp trailers-only, không có DATA message nhưng vẫn có kết quả RPC hợp lệ.

Ví dụ:

~~~text
HTTP/2 HEADERS:
  :status: 200
  content-type: application/grpc

HTTP/2 DATA:
  [gRPC message bytes]

HTTP/2 trailing HEADERS + END_STREAM:
  grpc-status: 14
  grpc-message: unavailable
~~~

**HTTP 200 không đồng nghĩa gRPC OK.** Ở ví dụ, HTTP/2 truyền được phản hồi nhưng `grpc-status: 14` = **UNAVAILABLE**.

| gRPC status | Mã | Câu hỏi cần kiểm tra |
| --- | ---: | --- |
| `OK` | 0 | RPC hoàn tất theo ứng dụng chưa? |
| `CANCELLED` | 1 | Client/user/app chủ động hủy? |
| `DEADLINE_EXCEEDED` | 4 | Deadline hết lúc đang queue, trên wire hay backend? |
| `RESOURCE_EXHAUSTED` | 8 | Quota, memory, pending queue hay server limit nào? |
| `INTERNAL` | 13 | Backend và thư viện ghi lỗi gì? |
| `UNAVAILABLE` | 14 | Upstream health, route, transport hay shutdown? |

**Ba loại mã phải báo cáo riêng:**

- HTTP status, ví dụ **200**, **429**, **503**.
- HTTP/2 error code, ví dụ **CANCEL**, **REFUSED_STREAM**, **ENHANCE_YOUR_CALM**.
- gRPC status, ví dụ **CANCELLED=1**, **DEADLINE_EXCEEDED=4**, **UNAVAILABLE=14**.

Một client có deadline 500 ms có thể **đợi slot 450 ms**, chưa gửi HEADERS tới server, rồi hết deadline và báo DEADLINE_EXCEEDED. Một RPC khác có thể đã tới backend nhưng server xử lý chậm; cả hai có cùng gRPC status nhưng cách khắc phục khác nhau. Phải đo thời điểm **RPC created → stream opened → HEADERS sent → backend received → response/trailers**.

## 11. Lệnh kiểm tra Linux/macOS: xác minh h2 thật

Ví dụ chỉ dùng hostname/IP dành cho tài liệu; thay bằng endpoint được phép. Không chạy load test hoặc gửi method có side effect chỉ để lấy bằng chứng.

### 11.1. cURL: kiểm tra phiên bản HTTP thật

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
curl --version

# GET đọc an toàn, giới hạn thời gian và không retry.
curl --http2 --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http_version=%{http_version} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

**Quan trọng:** `curl --http2` **có thể fallback sang HTTP/1.1** nếu server không chọn h2; phải đọc `http_version`. Một cURL build không hỗ trợ HTTP/2 cũng không chứng minh endpoint hỏng. `http_code=000` không phải HTTP status thật, chỉ cho biết không nhận được response status trong phép thử. Các thời gian cURL là **mốc cộng dồn**, không phải các khoảng độc lập.

Một GET đơn lẻ **không kiểm tra được max concurrent streams dưới tải**. Muốn kiểm tra điều này phải xem SETTINGS và telemetry active/pending streams, không tạo hàng loạt request tự phát lên production.

### 11.2. OpenSSL: xác định ALPN

~~~bash
openssl version

# Giữ SNI và hostname verification, với endpoint được phép.
timeout 12 openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -alpn h2,http/1.1 \
  -brief < /dev/null
~~~

Lệnh `timeout` theo ví dụ dùng trên Linux có GNU coreutils; macOS có thể không có cú pháp tương đương. Xem ALPN thực chọn, TLS version và verify result. **OpenSSL s_client chỉ xác minh TLS/ALPN**, chưa chứng minh HTTP/2 SETTINGS, RST_STREAM hoặc RPC outcome.

### 11.3. So một LB node bằng IP nhưng giữ hostname

~~~bash
# 192.0.2.20 chỉ là địa chỉ tài liệu.
curl --http2 --silent --show-error --output /dev/null \
  --resolve api.example.test:443:192.0.2.20 \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http_version=%{http_version} code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

`--resolve` chỉ định IP TCP đích trong cURL, đồng thời giữ hostname URL/SNI/`:authority` theo ngữ cảnh. Khi có HTTP proxy, đường đi có thể khác; ghi rõ. Không dùng `--insecure` để bỏ qua certificate verification.

### 11.4. TCP connect không đủ

~~~bash
# Chỉ kiểm tra TCP/443; không kiểm tra h2.
nc -vz -w 3 192.0.2.20 443
~~~

Nếu TCP timeout, điều tra route/ACL/listener. Nếu TCP thành công nhưng cURL không nhận h2, tiếp tục sang ALPN/SNI/proxy.

## 12. Quan sát frame bằng nghttp và trạng thái gRPC bằng grpcurl

Nếu đã được cài và cho phép dùng, **nghttp** thuộc bộ nghttp2 có thể in frame-level trace của một GET đọc an toàn:

~~~bash
nghttp -nv https://api.example.test/health
~~~

Ví dụ output logic:

~~~text
[send] SETTINGS stream_id=0
[recv] SETTINGS stream_id=0
       SETTINGS_MAX_CONCURRENT_STREAMS = 100
[send] SETTINGS flags=ACK stream_id=0
[send] HEADERS stream_id=1
[recv] HEADERS stream_id=1 :status=200
[recv] DATA stream_id=1 END_STREAM
~~~

Đây là dữ liệu minh họa; format thật thay đổi theo phiên bản. Không có `nghttp` trên máy chỉ là thiếu công cụ. Nếu server không phản hồi đúng GET do cần authentication/path khác, lỗi request **không mặc định** là HTTP/2 negotiation lỗi.

Khi tổ chức cho phép dùng **grpcurl** và server bật reflection:

~~~bash
# Chỉ trong môi trường được cấp quyền, reflection cho phép.
grpcurl -max-time 5 -vv api.example.test:443 list
~~~

Reflection disabled là cấu hình bình thường của nhiều server; lỗi `list` **không chứng minh gRPC transport thất bại**. Nếu cần RPC thực, dùng method read-only đã xác minh, với quyền phù hợp; không thử call có side effect và không ghi token/mTLS private keys vào log chia sẻ.

### 12.1. Tại sao một phép GET không phát hiện concurrency bottleneck?

Một request GET chỉ mở một stream. SETTINGS_MAX_CONCURRENT_STREAMS có thể là 100, nhưng lỗi thực chỉ xảy ra khi 100 long-lived streams đã chiếm slot. Công cụ kiểm tra một lần có thể luôn báo HTTP 200 trong khi sản xuất vẫn có queue ở client. Muốn đánh giá phải dùng **existing telemetry** hoặc **kiểm thử concurrency được phép với giới hạn**; không tạo lũ request.

## 13. Windows: tách TCP, TLS và HTTP/2

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# TCP connect, không phải HTTP/2.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed

# Dùng curl.exe thay vì alias curl của một số Windows PowerShell.
curl.exe --version

# Gõ một dòng để tránh lỗi line continuation khi sao chép.
curl.exe --http2 --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --retry 0 --write-out "http_version=%{http_version} code=%{http_code} total=%{time_total}s" "https://api.example.test/health"

Get-NetTCPConnection -RemotePort 443 | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

`Get-NetTCPConnection` chỉ hiển thị TCP sockets, **không hiển thị stream ID**. Windows cURL có thể dùng TLS backend Schannel hoặc backend khác tùy build; nếu Linux và Windows cho kết quả khác, so trust store, ALPN, proxy, IP đã chọn, TLS version và server node. Nếu `curl.exe --version` không cho biết HTTP/2 support, lệnh h2 không phải phép đo hợp lệ về server.

## 14. Packet capture và Wireshark: giới hạn do TLS mã hóa

HTTP/2 thường chạy bên trong TLS, nhất là TLS 1.3. Pcap từ switch/router có thể nhìn TCP/TLS và timing nhưng **không đọc được SETTINGS, RST_STREAM, GOAWAY hay gRPC trailers** nếu không có giải mã hợp lệ.

### 14.1. Capture ngắn đúng tuyến

~~~bash
# IP chỉ để minh họa. Giới hạn 15 giây hoặc 200 packet.
sudo timeout 15 tcpdump -ni enp3s0 -c 200 -s 256 \
  'tcp and host 192.0.2.20 and port 443'
~~~

Ghi interface, TCP connection, thời điểm UTC, NAT/proxy, packet drops và snap length. Capture có thể chứa hostname, IP nội bộ và phần payload; bảo vệ theo chính sách tổ chức. **Không tự xuất SSLKEYLOGFILE/TLS traffic secrets hoặc private keys trên production** để giải mã.

### 14.2. Filter Wireshark khi đã giải mã HTTP/2

~~~text
http2
http2.type == 3
http2.type == 4
http2.type == 7
http2.streamid == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tls
~~~

- `http2.type == 3` là **RST_STREAM**.
- `http2.type == 4` là **SETTINGS**.
- `http2.type == 7` là **GOAWAY**.
- `http2.streamid == 1` chỉ có ý nghĩa khi ghép **đúng TCP connection**.
- `tcp.flags.reset == 1` là TCP reset, không phải RST_STREAM.
- `tcp.analysis.retransmission` là heuristic TCP; chưa xác định điểm mất gói.
- `tls` chỉ thấy TLS records, không tự giải mã frame HTTP/2.

Nếu capture không giải mã TLS, việc không thấy RST_STREAM **không chứng minh không có RST_STREAM**. Ưu tiên endpoint-level HTTP/2 debug log/telemetry; nếu cần decrypt phải có phê duyệt và giới hạn.

### 14.3. Capture một phía không chỉ ra tất cả nguyên nhân

Client thấy đã gửi HEADERS nhưng chưa thấy response. Có thể gói bị mất, proxy đang queue, backend chậm, flow-control stall, request bị reset hoặc capture thiếu dữ liệu. Đối chiếu **log client/proxy/backend**, stream ID, request ID và giờ UTC; nếu cần packet capture ở hai đầu thì xác minh chất lượng capture và đường NAT/proxy.

## 15. Log và timeline tối thiểu để khoanh vùng

| Điểm đo | Trường cần thu | Ý nghĩa |
| --- | --- | --- |
| Client | ALPN, endpoint, connection/channel ID, stream ID, deadline, queue wait, error | Tách lỗi trước/sau khi mở stream |
| Proxy downstream | Connection ID, stream ID, HEADERS received time, status, reset source | Biết request đã đến proxy chưa |
| Proxy upstream | Target backend, protocol/connection khác, retry/reset reason, upstream time | Biết lỗi nằm ở chặng proxy→backend |
| Backend | Request ID, received time, handler duration, gRPC status, cancel event | Phân biệt xử lý chậm và transport |
| HTTP/2 telemetry | SETTINGS, active/pending streams, GOAWAY counts, flow-control windows | Xác định concurrency/flow-control |
| Network | TCP RST/retrans, RTT, interface errors, firewall/NAT drops | Kiểm tra tầng dưới |

Các sản phẩm gRPC/Envoy/NGINX/service mesh dùng **tên metric khác nhau**. Chọn metric theo ý nghĩa; không suy “không có lỗi” chỉ vì một sản phẩm không có trường log giống sản phẩm khác.

Timeline ví dụ:

~~~text
T0  Client tạo RPC
T1  Stream slot có, HEADERS rời client
T2  Proxy nhận HEADERS
T3  Backend nhận request
T4  Backend tạo response
T5  Client nhận END_STREAM/trailers

T0→T1: queue ở client/connection
T1→T2: vận chuyển tới proxy
T2→T3: proxy queue/upstream
T3→T4: backend xử lý
T4→T5: response/flow control/TCP
~~~

Nếu RPC mất 2 giây, nhưng backend xử lý 50 ms, không tự kết luận backend chậm; phải tìm thời gian ở T0→T1, T2→T3 hoặc T4→T5. Nếu backend log không có request tương ứng, kiểm tra **client chưa mở stream hay proxy chưa forward**, không restart backend ngay.

## 16. Quy trình chẩn đoán ít tác động

### Bước 1 — Khóa bối cảnh và lỗi gốc

Ghi hostname, DNS IP, cổng, proxy, TLS/ALPN, client version, request/RPC method, thời gian UTC, HTTP status, gRPC status, RST_STREAM/GOAWAY nếu có và phạm vi lỗi. Phân biệt một request, nhiều streams cùng connection hay toàn dịch vụ.

### Bước 2 — Xác minh kết nối tới h2

Kiểm tra DNS, IP route, TCP connect, TLS certificate/SNI và ALPN. Nếu server chọn HTTP/1.1, điều tra negotiation trước. Nếu h2 đã chọn, tìm preface/SETTINGS/ACK bằng endpoint log/trace được phép.

### Bước 3 — Tách connection lỗi hay stream lỗi

Ghi TCP RST/FIN, GOAWAY Last-Stream-ID/error code và RST_STREAM ID/error code/**bên phát**. Xác định các streams khác có thành công không. Nếu chỉ một stream reset, chưa có cơ sở nói connection down.

### Bước 4 — Đọc trạng thái stream và kết quả ứng dụng

HEADERS, DATA, END_STREAM và trailers có đủ không? HTTP status khác gRPC status thế nào? Client đã hủy do deadline hay server từ chối? Có response headers HTTP 200 nhưng body chưa hoàn tất không?

### Bước 5 — Kiểm tra concurrency và queue

Đọc MAX_CONCURRENT_STREAMS thực được quảng bá, active streams, pending RPCs, long-lived streaming connections, connection pool. Nếu request chưa gửi HEADERS thì đo T0→T1; đừng quy backend xử lý chậm.

### Bước 6 — Kiểm tra flow control và TCP

Nếu DATA ngừng mà stream chưa bị reset, xem stream/connection WINDOW_UPDATE, receive window, app read pace, TCP loss/retrans/RTT và queue. Không tăng stream count để sửa flow-control stall.

### Bước 7 — Chỉ can thiệp sau khi có giả thuyết được kiểm chứng

Nếu cần đổi ALPN, max streams, pooling, keepalive, drain policy, proxy upstream, gRPC deadline hoặc flow-control window, lưu cấu hình cũ, phạm vi, canary, metric trước/sau và rollback. Tránh bật retry hàng loạt hoặc chạy thử hàng nghìn streams trên production.

## 17. Chín tình huống thực hành

### Tình huống A — TLS khỏe, nhưng ALPN chọn HTTP/1.1

~~~text
TCP connect: succeeded
TLS verify: OK
ALPN client offered: h2, http/1.1
ALPN selected: http/1.1
Browser GET: HTTP 200
gRPC native client: HTTP/2 required
~~~

**Quan sát:** TLS hoạt động, nhưng connection này **không dùng h2**. **Giả thuyết:** LB/vhost chưa hỗ trợ h2, proxy chọn sai node, client ALPN policy hoặc route khác. Đọc endpoint logs, SNI, ALPN và IP đích. Không tăng max stream vì chưa có HTTP/2 stream.

### Tình huống B — Một stream nhận CANCEL do client

~~~text
Connection C7: ALPN=h2, TLS OK
stream 41: RST_STREAM CANCEL từ client tại T+500ms
stream 43: HTTP 200 và END_STREAM bình thường
RPC deadline: 500ms
~~~

**Diễn giải:** connection vẫn hoạt động; client có thể hủy stream 41 do deadline. Đối chiếu queue time, thời điểm server nhận request và client cancel log. Không ghi “server crash” từ một RST_STREAM.

### Tình huống C — REFUSED_STREAM khi tải tăng

Server trả RST_STREAM REFUSED_STREAM cho một số stream mới, trong khi các stream cũ kết thúc. **Giả thuyết:** capacity/protocol policy/concurrency limit. Cần xem SETTINGS thực, active/half-closed streams, connection count và server log. Không retry mọi RPC có side effect nếu chưa có idempotency và bằng chứng request chưa được xử lý qua upstream.

### Tình huống D — 100 streaming RPC chiếm toàn bộ slots

Server quảng bá MAX_CONCURRENT_STREAMS=100. Có 100 bidirectional streams còn open và 40 unary RPC mới chờ ở client, trong khi backend CPU chưa cao.

**Diễn giải:** có cơ sở cho **concurrency saturation/queue**, nhưng không tự khẳng định cấu hình max là sai. Đo pending-to-open time, client pool, deadline và backend received time; có thể cần thiết kế tách long-lived streams hoặc pool có kiểm soát.

### Tình huống E — DATA dừng vì flow control

Một upload stream còn open, không có RST_STREAM/GOAWAY; telemetry cho thấy stream window bằng 0, app nhận đọc chậm và WINDOW_UPDATE không tăng.

**Diễn giải:** nghi **flow-control stall**. Xem receive buffers, app read loop và connection window. Tăng MAX_CONCURRENT_STREAMS không giúp một stream hết credit.

### Tình huống F — GOAWAY NO_ERROR khi deploy

Server gửi GOAWAY NO_ERROR last-stream-id=87, các stream được nhận hoàn tất, client lập connection mới và không có RPC failure tăng.

**Diễn giải:** phù hợp với **graceful drain**. Theo dõi stream outcomes và reconnect; không gọi đó là outage nếu chưa thấy tác động.

### Tình huống G — ENHANCE_YOUR_CALM do too_many_pings

Proxy/server ghi debug `too_many_pings` và GOAWAY ENHANCE_YOUR_CALM. Client gRPC gửi PING dù idle, liên tục bị ngắt và reconnect.

**Giả thuyết:** keepalive config không phù hợp policy. So interval/permit without calls/min receive interval, connection age, LB idle settings. Không tăng tần suất PING để chữa.

### Tình huống H — HTTP 200, gRPC UNAVAILABLE

Response headers có `:status=200`, trailers có `grpc-status: 14`. Proxy upstream log ghi backend không sẵn sàng.

**Diễn giải:** HTTP/2 đã truyền phản hồi, nhưng RPC thất bại. Điều tra upstream connection, backend health, retry, deadline và request ID thay vì coi HTTP 200 là thành công.

### Tình huống I — TCP reset gây lỗi nhiều streams

Một connection đang có streams 1, 3, 5 thì nhận TCP RST; không có GOAWAY/RST_STREAM được giải mã. Cả ba RPC bị transport error.

**Kết luận đúng mức:** lỗi được quan sát ở cấp TCP connection; không có căn cứ gán HTTP/2 PROTOCOL_ERROR hay nói server đã gửi ba RST_STREAM. Cần nguồn reset, proxy/NAT policy, TCP capture hai đầu và endpoint logs.

## 18. Mẫu nhật ký có thể bàn giao

~~~text
Incident ID / người ghi:
Thời gian UTC / cửa sổ lỗi / phạm vi ảnh hưởng:
Client runtime/TLS library, proxy/VPN:
Hostname, SNI, DNS IP chọn, TCP source/destination:
Frontend connection C1; backend connection C2 (nếu có):
TLS version, ALPN thực chọn:
HTTP/2 preface/SETTINGS/ACK có xác minh không?
MAX_CONCURRENT_STREAMS peer quảng bá, thời điểm:
Active streams / pending RPC / connection pool:
Stream ID theo connection, open/half-closed/closed:
HEADERS/DATA/END_STREAM và trailers:
RST_STREAM: code, bên phát, timestamp:
GOAWAY: Last-Stream-ID, error code, debug info:
TCP FIN/RST/retrans, source, thời gian:
Connection/stream flow-control windows và WINDOW_UPDATE:
HTTP status, gRPC status, message riêng biệt:
RPC deadline, client cancellation, retry policy:
Backend received time / processing / proxy upstream error:
Capture/log location, chất lượng capture, UTC offset:
Quan sát E1/E2/E3, giả thuyết H1/H2:
Phép thử ít tác động và kết quả đối chứng:
Thay đổi được phép, cấu hình cũ, rollback:
Kết luận phạm vi và bước tiếp theo:
~~~

**Ví dụ kết luận kiểm chứng được:**

> Từ 02:10–02:15 UTC, client A thương lượng ALPN h2 với proxy P. P quảng bá MAX_CONCURRENT_STREAMS=100; telemetry client báo 100 long-lived streams đang mở và 37 unary RPC pending. Những RPC này hết deadline trước khi P nhận HEADERS. Dữ kiện ủng hộ giả thuyết nghẽn slot/queue trên connection A→P, chưa chứng minh backend xử lý chậm. Cần kiểm tra connection pooling và phân bố streaming RPC trước khi thay giới hạn.

Không viết “HTTP/2 lỗi toàn hệ thống” chỉ vì một GOAWAY hoặc HTTP 503. Kết luận phải gắn với connection, stream, thời điểm và metric.

## 19. Bài tập tự đánh giá và đáp án

### Bài 1 — ALPN có phải HTTP/2 hoạt động?

TLS verify OK, ALPN chọn `http/1.1`; gRPC client báo HTTP/2 required. Bước tiếp?

**Đáp án:** xác minh SNI/ALPN, HTTP/2 config ở listener/proxy, IP/LB node và client support. TLS thành công chưa chứng minh h2.

### Bài 2 — RST_STREAM có đóng TCP?

Stream 11 bị RST_STREAM CANCEL, nhưng stream 13 vẫn nhận HTTP 200 hoàn chỉnh trên cùng connection. Kết luận?

**Đáp án:** chỉ có stream 11 bị reset theo bằng chứng; connection tiếp tục hoạt động. Cần lý do cancel từ bên phát.

### Bài 3 — Hết hai slots sẽ luôn HTTP 503?

Server đặt MAX_CONCURRENT_STREAMS=2, streams 1 và 3 đang open, request thứ ba tới. Có bắt buộc server trả HTTP 503?

**Đáp án:** không. Client có thể queue hoặc dùng connection khác theo thiết kế. HTTP 503 không phải hành vi bắt buộc của setting này.

### Bài 4 — HTTP 200 có nghĩa gRPC OK?

RPC trả HTTP `:status=200` nhưng `grpc-status: 8`.

**Đáp án:** RPC thất bại với gRPC **RESOURCE_EXHAUSTED**; HTTP status và gRPC status là hai loại mã riêng.

### Bài 5 — Long-lived streaming ảnh hưởng thế nào?

Có 100 streams sống lâu trên connection max=100 và các unary RPC mới hết deadline trước khi backend nhận HEADERS.

**Đáp án:** phù hợp với queue/saturation ở client/connection; đo stream slot wait, pending RPCs, pooling và deadline. Không kết luận CPU backend nghẽn.

### Bài 6 — Flow control hay packet loss?

Stream còn open, window bằng 0, không nhận WINDOW_UPDATE, TCP vẫn connected.

**Đáp án:** ưu tiên điều tra HTTP/2 flow control và tốc độ receiver đọc DATA; chưa có bằng chứng mất gói trên mạng.

### Bài 7 — GOAWAY khi rollout có phải lỗi?

Server phát GOAWAY NO_ERROR, client reconnect và mọi RPC hoàn tất.

**Đáp án:** phù hợp graceful draining; xem Last-Stream-ID, reconnect và error rate, không gọi outage chỉ vì GOAWAY.

### Bài 8 — REFUSED_STREAM và retry thao tác thanh toán

Gặp REFUSED_STREAM tại proxy; yêu cầu là POST có side effect. Có nên retry nhiều lần?

**Đáp án:** chưa. Phải xác minh request có được chuyển tới backend không, idempotency, retry policy và ý nghĩa ở từng hop. Không tăng tải hoặc gây xử lý trùng theo phỏng đoán.

### Bài 9 — Wireshark không thấy RST_STREAM

Pcap TLS 1.3 chỉ hiển thị Application Data, không có HTTP/2 decode. Có chứng minh không tồn tại RST_STREAM?

**Đáp án:** không. Frame HTTP/2 bị mã hóa; cần endpoint logs/trace hoặc giải mã được phép.

### Bài 10 — TCP RST khác GOAWAY?

Một TCP connection bị RST, ba streams thất bại; không thấy GOAWAY được giải mã. Có được ghi GOAWAY PROTOCOL_ERROR không?

**Đáp án:** không. Chỉ có bằng chứng TCP reset, chưa có GOAWAY hoặc HTTP/2 error code. Cần log và capture hai đầu.

### Bài 11 — SETTINGS_TIMEOUT và DEADLINE_EXCEEDED

Server chờ SETTINGS ACK quá hạn; connection báo SETTINGS_TIMEOUT. Có đồng nghĩa một RPC đã trả gRPC DEADLINE_EXCEEDED?

**Đáp án:** không. SETTINGS_TIMEOUT là HTTP/2 connection error; DEADLINE_EXCEEDED là gRPC status của RPC. Chúng có thể liên quan qua library mapping nhưng không đồng nghĩa.

### Bài 12 — HTTP 200 rồi RST_STREAM

Client nhận HEADERS HTTP 200 rồi RST_STREAM INTERNAL_ERROR trước END_STREAM. Request thành công chưa?

**Đáp án:** chưa. Response chưa kết thúc đúng; phải kiểm tra DATA/trailers, reset source, backend/proxy logs và trạng thái ứng dụng.

## 20. Checklist trước khi kết luận và thay đổi

- [ ] Đã ghi endpoint/SNI/ALPN/IP, UTC, connection và stream cụ thể.
- [ ] Đã tách DNS/IP/TCP/TLS với HTTP/2 framing và gRPC application.
- [ ] Đã kiểm tra ALPN **thực được chọn**, không chỉ cURL `--http2`.
- [ ] Đã hiểu h2/TLS khác h2c/cleartext và không gửi sai protocol để thử.
- [ ] Đã xem preface/SETTINGS/ACK khi có endpoint trace được phép.
- [ ] Đã phân biệt stream ID, HEADERS/DATA/END_STREAM, RST_STREAM và GOAWAY.
- [ ] Đã phân biệt RST_STREAM cấp stream và TCP RST cấp connection.
- [ ] Có GOAWAY thì ghi Last-Stream-ID, error code, drain policy và RPC outcomes.
- [ ] Có concurrency issue thì so MAX_CONCURRENT_STREAMS **mỗi connection**, active/pending và long-lived streams.
- [ ] Không nhầm stream slots với DATA flow-control windows hoặc TCP receive window.
- [ ] Nếu DATA ngừng, kiểm tra WINDOW_UPDATE, reader, queue và packet loss.
- [ ] Với gRPC, ghi HTTP status, gRPC status/trailers, deadline và cancellation riêng.
- [ ] Đã tách frontend/back-end connections và proxy reset reasons.
- [ ] Biết TLS 1.3 mã hóa HTTP/2 frames; pcap thô không chứng minh frame nào tồn tại/không tồn tại.
- [ ] Không bật retry hàng loạt, tăng max streams, keepalive PING hoặc tắt TLS verification theo phỏng đoán.
- [ ] Đã hạn chế capture/log, bảo vệ metadata/token và chọn phép thử ít tác động.
- [ ] Nếu thay đổi, đã có baseline, canary, tiêu chí thành công và rollback.

**Kết luận bài học:** để chẩn đoán HTTP/2, phải tách **thương lượng h2**, **trạng thái toàn connection**, **trạng thái từng stream**, **giới hạn đồng thời** và **kết quả HTTP/gRPC**. Một RST_STREAM không tự reset TCP; GOAWAY NO_ERROR có thể là drain bình thường; MAX_CONCURRENT_STREAMS giới hạn stream đang hoạt động **trên từng connection**, khác flow control và backend capacity. Đọc frame-level logs, queue/flow-control metrics, request timeline và các chặng proxy/backend giúp tìm đúng nguyên nhân mà không cần sửa cấu hình theo phỏng đoán.

