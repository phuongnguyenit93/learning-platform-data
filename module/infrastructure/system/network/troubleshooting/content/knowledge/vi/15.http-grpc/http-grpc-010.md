# Khoanh vùng WebSocket hoặc SSE bị đóng khi kết nối kéo dài

Một dashboard dùng WebSocket cập nhật số liệu liên tục nhưng cứ khoảng một phút không có sự kiện thì mất kết nối. Một màn hình khác sử dụng Server-Sent Events (SSE) vẫn hiện HTTP `200`, song nhiều phút không nhận dữ liệu; khi tải lại trang, hàng loạt cập nhật xuất hiện cùng lúc. Hai triệu chứng có vẻ giống «mạng không giữ được kết nối dài», nhưng **không nhất thiết có cùng nguyên nhân**: WebSocket có thể bị đóng do idle timeout ở proxy, còn SSE có thể vẫn kết nối nhưng phản hồi bị buffering hoặc ứng dụng không phát event.

Bài học thuộc chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là xác định chính xác **đường kết nối dài bị ngắt ở đâu, do tầng nào và vì điều kiện nào**, sử dụng DevTools, công cụ CLI, packet capture, telemetry và log client–proxy–server. Thực hành chú trọng quan sát DNS, IP, routing, TCP, TLS và HTTP, tránh tăng timeout hoặc vô hiệu hóa cơ chế bảo vệ theo phỏng đoán.

> **Quy ước:** `stream.example.test` là tên dịch vụ minh họa; `10.20.30.40` và `10.0.0.53` là các địa chỉ nội bộ giả định. Những dòng log, thời gian, status và số liệu trong bài không phải kết quả kiểm tra mạng thật. Chỉ thử trên endpoint được phép, tránh ghi lộ cookie, bearer token, query parameter bí mật và nội dung sự kiện nhạy cảm.

## 1. Phân biệt WebSocket, SSE và kết nối HTTP thông thường

| Đặc điểm | WebSocket | Server-Sent Events (SSE) |
| --- | --- | --- |
| **Mô hình giao tiếp** | Hai chiều trên một kết nối | Luồng sự kiện **server → client**; client gửi yêu cầu HTTP ban đầu |
| **Cách thiết lập phổ biến** | HTTP/1.1 `Upgrade: websocket` nhận `101 Switching Protocols`; còn các cơ chế khác trên HTTP/2/HTTP/3 nếu hỗ trợ | HTTP GET nhận `200 OK` và `Content-Type: text/event-stream` |
| **Dữ liệu trong phiên** | WebSocket frames: text, binary, Ping, Pong, Close | Văn bản UTF-8 theo định dạng `data:`, `event:`, `id:`, `retry:` và dòng trống kết thúc event |
| **Giữ kết nối** | Ping/Pong ở tầng WebSocket hoặc heartbeat ở tầng ứng dụng | Có thể gửi comment `: heartbeat` hoặc event khi không có dữ liệu nghiệp vụ |
| **Phát hiện đóng** | Close frame/codes, sự kiện `close`, TCP FIN/RST, timeout | `EventSource.onerror`, trạng thái kết nối, HTTP status, lỗi đọc stream |
| **Kết nối lại** | Ứng dụng hoặc thư viện phải thiết kế chính sách reconnect | Browser `EventSource` thường tự kết nối lại, trừ các trường hợp chấm dứt theo chuẩn/chủ động `close()` |
| **Khôi phục dữ liệu** | Tùy thiết kế ứng dụng: offset, sequence number, resume token | Có thể dùng `id:` và `Last-Event-ID` để tiếp tục, **nếu server hỗ trợ** |
| **Khi kết nối yên lặng** | Có thể vẫn hoạt động bình thường, đang chờ message | Có thể vẫn hoạt động bình thường, đang chờ sự kiện |

**Không dùng việc thiếu message làm bằng chứng kết nối đã bị đóng.** Với WebSocket, phải xác định có Close frame, lỗi network, hoặc trạng thái socket không còn mở. Với SSE, cần phân biệt server không sinh sự kiện, proxy giữ dữ liệu trong buffer, client không dispatch event và kết nối đã được tái lập mà UI không phản ánh.

WebSocket qua HTTP/1.1 thường dùng `101 Switching Protocols`. Tuy nhiên, WebSocket trên **HTTP/2** có thể dùng **extended CONNECT** theo RFC 8441 (khi các bên hỗ trợ), còn HTTP/3 có cơ chế tương ứng theo RFC 9220. **Không yêu cầu `101` hoặc các header `Connection: Upgrade` theo cách HTTP/1.1 trên một phiên HTTP/2/HTTP/3.** Khi phân tích, ghi protocol thực sự đã được thương lượng và không áp dụng công thức của phiên bản HTTP khác.

### Hai giao dịch minh họa

WebSocket qua HTTP/1.1:

~~~text
GET /ws HTTP/1.1
Host: stream.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <nonce base64 của client>
Sec-WebSocket-Version: 13

HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <giá trị server tính từ key>

... tiếp theo là các WebSocket frame ...
~~~

SSE:

~~~text
GET /events HTTP/1.1
Host: stream.example.test
Accept: text/event-stream

HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache

: heartbeat

id: evt-105
event: metric
data: {"active_users":42}

id: evt-106
data: ready

~~~

Trong SSE, **dòng trống** kết thúc block sự kiện và khiến browser có thể dispatch event. Một dòng comment bắt đầu bằng `:` thường không phát sinh JavaScript event nhưng vẫn là **byte dữ liệu trên wire** nếu được flush tới client. Header `Cache-Control: no-cache` hữu ích tùy triển khai nhưng không tự tắt buffering của mọi reverse proxy.

## 2. Xác định toàn bộ đường đi của một kết nối dài

Một kết nối có thể qua nhiều hop với giới hạn timeout khác nhau:

~~~mermaid
flowchart LR
    B["Browser / mobile client"] --> W["Wi-Fi / VPN / NAT"]
    W --> L["Load balancer / CDN / WAF"]
    L --> P["Ingress / reverse proxy / service mesh"]
    P --> A["App / WebSocket-SSE handler"]
    A --> Q["Message broker / DB / event source"]
~~~

Từ sơ đồ, phải phân biệt **một kết nối logic của ứng dụng** với các **kết nối TCP/TLS độc lập** ở từng chặng. Một load balancer hoặc proxy có thể terminate kết nối client rồi mở kết nối upstream khác. Ví dụ:

- Browser nhận TCP FIN từ edge sau 60 giây không nhận dữ liệu, trong khi kết nối giữa edge và backend vẫn mở.
- Backend chủ động đóng kết nối upstream khi deploy; edge chuyển hành vi thành close ở phía browser.
- Server vẫn gửi heartbeat nhưng proxy **buffer** lại, khiến edge không nhận được byte trong khoảng idle timeout.
- Kết nối edge–browser còn sống nhưng broker không có event mới; UI tưởng «mất kết nối» do ứng dụng đặt watchdog quá ngắn.

**Cần thu timestamp và lý do đóng từ cả hai phía của từng proxy**, không chỉ log tại origin. Với HTTP/2 multiplexing, nhiều SSE stream có thể chia sẻ một TCP connection; stream đóng không nhất thiết đồng nghĩa toàn bộ connection đóng.

### Bảng dữ kiện cần ghi ở đầu ca điều tra

| Trường | Ví dụ giả định | Tại sao cần? |
| --- | --- | --- |
| Protocol | `wss://.../ws` hoặc `https://.../events` | WebSocket frame và SSE event dùng quy tắc khác |
| Endpoint thực | `stream.example.test:443` → `10.20.30.40:443` | DNS/CDN/VPN có thể đưa tới node khác |
| Đường client | Văn phòng, VPN, mạng di động, Wi-Fi khách | NAT, firewall, proxy và roaming khác nhau |
| HTTP version | `h1`, `h2`, `h3` | Cách thiết lập WebSocket và giữ SSE stream khác |
| Thời điểm | Bắt đầu, message cuối, heartbeat cuối, đóng, reconnect | Phân biệt idle timeout và giới hạn tuổi kết nối |
| Closure signal | Close frame/code, HTTP response end, TCP FIN/RST, timeout | Nhận diện chủ thể đóng và tầng lỗi |
| Proxy/upstream | Request ID, connection/stream ID, backend node | Tương quan log giữa các chặng |

Không đồng nhất **remote IP của browser** với backend IP trong log server. NAT, CDN và LB làm thay đổi địa chỉ ở từng điểm; khi có định tuyến nhiều vùng hoặc nhiều node, một số phiên có thể lỗi còn phiên khác tốt.

## 3. WebSocket: đọc đúng handshake, Close frame và mã đóng

Trong WebSocket qua HTTP/1.1, response `101` xác nhận server **đồng ý nâng cấp protocol**. Nếu browser không nhận `101` mà nhận `400`, `401`, `403`, `404`, `426` hoặc `502`, cần điều tra handshake, auth, route/proxy và upstream trước khi nói về lỗi của **kết nối kéo dài**.

Sau khi handshake thành công, WebSocket sử dụng các frame dữ liệu và frame điều khiển. Một bên có thể gửi **Close frame**, bên còn lại thường đáp Close tương ứng rồi đóng TCP một cách có kiểm soát. Nếu TCP bị ngắt mà không hoàn tất close handshake, phía browser có thể báo **1006**.

| WebSocket close code | Ý nghĩa thường gặp | Lưu ý khi chẩn đoán |
| ---: | --- | --- |
| **1000** | Normal Closure | Có thể do client/server cố ý đóng, điều kiện nghiệp vụ hoặc lifecycle |
| **1001** | Going Away | Trang/tab rời đi, server shutdown, endpoint rời phiên |
| **1002** | Protocol Error | WebSocket frame/protocol không hợp lệ |
| **1003** | Unsupported Data | Đầu nhận không chấp nhận loại dữ liệu |
| **1005** | No Status Received (giá trị dành riêng) | **Không được gửi trên wire**; có thể biểu thị không có code trong close frame |
| **1006** | Abnormal Closure (giá trị dành riêng) | **Không được gửi trên wire**; API có thể báo khi kết nối mất không có close handshake hợp lệ |
| **1007** | Invalid Frame Payload Data | Payload không phù hợp yêu cầu |
| **1008** | Policy Violation | Policy ứng dụng/server, ví dụ phân quyền |
| **1009** | Message Too Big | Message vượt ngưỡng cho phép |
| **1011** | Internal Error | Server gặp điều kiện bất thường |
| **1012** | Service Restart | Được dùng để biểu thị dịch vụ đang restart trong một số triển khai |
| **1013** | Try Again Later | Có thể gợi ý tạm thời bận và cần thử lại theo policy |
| **1015** | TLS Handshake Failure (giá trị dành riêng) | **Không được gửi trên wire**; có thể xuất hiện như trạng thái tổng hợp của client |

**Không viết «server gửi close code 1006» hoặc «firewall gửi Close 1006».** Đó là mã dành riêng, **không được truyền trong WebSocket Close frame**. Sự kiện `close.code === 1006` chỉ nói browser không chứng kiến kết thúc WebSocket handshake bình thường; nguyên nhân có thể là RST, mạng đổi, proxy timeout, thiết bị mất điện, server crash hoặc đường phản hồi bị chặn.

Một code 1000 cũng **không đủ** chứng minh hệ thống không có vấn đề. Ứng dụng có thể chủ động đóng phiên do timeout ở tầng nghiệp vụ và gửi 1000; phải đọc reason, server log và policy. Ngược lại, mã 1011 có thể được gửi có chủ đích từ server khi handler lỗi mà TCP vẫn lành.

### Ping/Pong WebSocket không phải TCP keepalive

WebSocket có **Ping** và **Pong control frames** riêng. Peer nhận Ping thường phải trả Pong theo quy tắc protocol khi kết nối còn mở. Nhiều server/library dùng chu kỳ Ping/Pong để phát hiện peer mất kết nối và làm mới idle activity tại các middlebox **nếu frame thật sự đi qua chúng**.

Trong browser WebSocket API chuẩn, JavaScript **không có phương thức gửi protocol Ping frame trực tiếp**. Nếu cần heartbeat từ phía browser, ứng dụng có thể gửi **application message** như JSON `{"type":"ping"}` và tự yêu cầu server trả application pong; đây là cơ chế **khác WebSocket protocol Ping/Pong**.

| Cơ chế | Nằm ở tầng | Có thể giúp gì? | Không bảo đảm |
| --- | --- | --- | --- |
| WebSocket Ping/Pong | WebSocket frame | Phát hiện peer còn đáp ứng, tạo lưu lượng qua đường đi | Mọi proxy nhìn payload, hay ghi log một cách tự động |
| Application heartbeat | WebSocket message tự định nghĩa | Kiểm cả event loop/handler nếu thiết kế đúng | Thay được Ping/Pong protocol |
| TCP keepalive | TCP/kernel | Phát hiện TCP peer không phản hồi theo chu kỳ OS | Vượt qua timeout ngắn hơn nhiều hoặc đo app khỏe |
| HTTP/2 PING | HTTP/2 connection | Đo tình trạng connection HTTP/2 | Thay heartbeat trên từng stream WebSocket/SSE |
| SSE comment/event | HTTP response body | Đẩy byte trên SSE stream, có thể tránh idle read timeout | Vượt giới hạn tuổi tối đa hoặc proxy buffering |

**Không điều chỉnh ping liên tục ở tần suất cao theo cảm tính.** Gateway có thể hạn chế keepalive quá dày; ứng dụng có thể phải tuân thủ giới hạn của nhà cung cấp. Muốn đặt chu kỳ, trước hết cần biết idle timeout ở từng hop, khả năng flush và chi phí hệ thống.

## 4. SSE: HTTP 200 và luồng sự kiện không đồng nghĩa kết nối ổn

Với API `EventSource` của browser, một response SSE hợp lệ thường là HTTP `200` có `Content-Type: text/event-stream`. Response có thể **duy trì mở** để gửi các event theo thời gian. Trái với WebSocket, SSE dựa trên định dạng event stream qua HTTP thay vì WebSocket frame.

### 4.1. Event được kết thúc như thế nào?

~~~text
id: 501
event: order-update
data: {"order":"123","state":"processing"}

: heartbeat

id: 502
event: order-update
data: {"order":"123","state":"paid"}

~~~

Dòng trống đánh dấu kết thúc event block. Một event có thể chứa nhiều dòng `data:`; chúng được ghép lại theo quy tắc định dạng event stream. Nếu server ghi byte vào buffer ứng dụng nhưng **không flush**, browser chưa chắc nhận được sự kiện. Nếu proxy buffering toàn bộ chunk hay nén dữ liệu không flush kịp, client có thể nhìn thấy **nhiều event đến dồn một lúc** dù server đã viết đều.

**HTTP 200 ở access log thường ghi khi response bắt đầu hoặc kết thúc tùy cách log**, không có nghĩa mọi event đã được đẩy đến client. Phải đối chiếu số byte thực chuyển, thời điểm flush, timestamp event và client receive time.

### 4.2. Comment heartbeat và Last-Event-ID

Server có thể định kỳ phát một comment:

~~~text
: keepalive 2026-12-08T10:00:00+07:00

~~~

Đây là **dữ liệu SSE hợp lệ**; browser không dispatch một `message` event chỉ vì comment, nhưng byte có thể giúp các proxy thấy response stream vẫn hoạt động nếu nó thực sự được flush qua từng hop. Comment không thay thế phép kiểm **sự kiện nghiệp vụ**.

Khi SSE stream có trường `id:`, browser `EventSource` thường nhớ ID sự kiện gần nhất và có thể gửi `Last-Event-ID` khi kết nối lại. Nếu server hỗ trợ cơ chế replay từ ID đó, client có thể nhận bù sự kiện sau khi mất kết nối.

~~~text
Client GET /events
Server gửi:
  id: evt-105
  data: paid

Kết nối bị ngắt, client reconnect:
  Last-Event-ID: evt-105

Server có thể phát tiếp id: evt-106 ... nếu hệ thống có dữ liệu/replay.
~~~

`Last-Event-ID` **không tự bảo đảm không mất hoặc không trùng sự kiện**. Server cần lưu cursor/replay phù hợp, client cần xử lý idempotent và quyết định hành vi khi cursor đã hết hạn. Nếu event không có `id` hoặc backend không hỗ trợ replay, reconnect có thể bỏ sót dữ liệu.

### 4.3. EventSource reconnect không phải lúc nào cũng tiếp tục

Browser `EventSource` thường tự reconnect sau mất kết nối và có thể áp dụng thời gian chờ từ trường `retry:` (đơn vị **mili giây**) khi hợp lệ. Tuy vậy:

- Nếu ứng dụng gọi `eventSource.close()`, nó **chủ động đóng** và không tự nối lại chính đối tượng đó.
- Theo cơ chế EventSource, HTTP **204 No Content** có thể được dùng để yêu cầu client **ngừng reconnect**.
- Content-Type sai, CORS không hợp lệ, lỗi xác thực hoặc policy của client có thể làm kết nối **fail** thay vì reconnect vô hạn theo ý muốn.
- Thực tế browser, proxy, service worker và mạng di động có thể khác nhau; phải kiểm **Network log và readyState** chứ không suy luận chỉ từ một lần `onerror`.

Với native EventSource, ứng dụng thường mở kết nối bằng **GET**; nó không hỗ trợ tùy ý đặt mọi HTTP header (ví dụ Bearer token) như một client HTTP thông thường. Cần tuân theo mô hình xác thực hợp lệ của ứng dụng (cookie, CORS/credentials hoặc giải pháp streaming client được quản lý), không nhét token vào URL chỉ để dễ kiểm thử.

## 5. Các nhóm timeout và sự cố dẫn đến đứt phiên dài

| Nguyên nhân | Điều kiện gây sự cố | Dấu hiệu phân biệt |
| --- | --- | --- |
| **Idle/read timeout ở proxy** | Không có byte từ upstream trong một khoảng thời gian | Thời gian kể từ **byte cuối** đến lúc ngắt gần hằng số; proxy log timeout |
| **Idle timeout ở load balancer/NAT** | Flow không có traffic đủ lâu để giữ state | Kết nối cũ mất sau quãng im lặng; reset/timeout phụ thuộc đường đi |
| **Giới hạn tuổi kết nối tối đa** | Dù có heartbeat vẫn hết thời hạn bắt buộc | Thời gian **từ lúc mở** đến lúc đóng gần cố định, không phụ thuộc message cuối |
| **Proxy/ingress drain hoặc deploy** | Endpoint được thay thế, connection bị đóng/di chuyển | Sự kiện rollout, service restart, GOAWAY/Close, tập trung theo node/time |
| **Lỗi heartbeat/liveness policy** | Peer bỏ lỡ Ping/Pong hoặc heartbeat không đi qua | Log missed ping, event loop block, RTT hoặc timeout app |
| **SSE buffering / thiếu flush** | Data đã ghi nhưng proxy giữ chunk | HTTP connection vẫn mở, event đến theo đợt; log upstream có bytes trước client |
| **Ứng dụng không phát/đọc** | Broker không có event, queue kẹt, GC pause, reader bị dừng | Socket vẫn ESTABLISHED, app metrics/queue bất thường |
| **HTTP/2 stream reset/flow control** | Stream riêng bị cancel, reset hoặc không được cấp window | `RST_STREAM`, `GOAWAY`, thiếu `WINDOW_UPDATE`, stream log |
| **Hết quyền xác thực/phiên** | Token/session hết hạn, policy thay đổi | Server đóng theo policy, 401/403 ở lần reconnect, close code/reason |
| **Wi-Fi/VPN/roaming/NAT rebinding** | Client đổi mạng, đường trả không còn hợp lệ | Sự kiện mạng cùng timestamp; 1006/TCP RST/timeout tùy hoàn cảnh |
| **Path MTU hoặc packet loss** | Gói lớn/đường mạng lỗi khiến traffic dừng | Retransmission, RTT/loss, khác biệt theo payload size/đường, capture hai phía |

**Idle timeout** và **absolute connection lifetime** phải được phân biệt bằng dữ liệu. Nếu mọi phiên bị ngắt sau **60 giây kể từ frame cuối**, nghi idle timeout; nếu mọi phiên bị ngắt sau **một giờ kể từ lúc thiết lập dù có heartbeat**, nghi giới hạn tuổi kết nối hoặc lifecycle. Các con số chỉ là **ví dụ**, không phải mặc định của mọi proxy/CDN.

### Timeout ở proxy là timeout của chặng nào?

Một reverse proxy có thể có các bộ đếm riêng: timeout giữa các lần **đọc từ upstream**, timeout khi **ghi tới client**, timeout kết nối upstream, idle timeout toàn connection, và thời gian tối đa cho request/stream. Cùng một thuật ngữ «timeout» trên dashboard không đủ để kết luận. Cần đọc đúng field log, cấu hình thực được áp dụng và hướng traffic.

Với NGINX, ví dụ `proxy_read_timeout` mô tả giới hạn giữa các lần đọc từ proxied server trong điều kiện áp dụng, **không đơn giản là tổng thời gian tồn tại của mọi request**. Còn `proxy_buffering` có thể quyết định SSE event được chuyển tiếp ngay hay giữ lại. Các CDN, ALB, Envoy, HAProxy và service mesh có cơ chế/giới hạn riêng, không thể lấy cấu hình của một sản phẩm áp dụng cho tất cả.

### TCP FIN, RST và không có tín hiệu

- **TCP FIN:** một đầu thông báo không gửi thêm byte theo chiều đó, là phần của quá trình đóng kết nối. FIN có thể xảy ra sau WebSocket Close frame hoặc sau SSE response kết thúc, nhưng FIN **không nói lý do ở tầng ứng dụng**.
- **TCP RST:** kết nối bị reset. Có thể do endpoint, proxy hoặc middlebox; cần xác định **hướng**, TCP 5-tuple, địa chỉ nguồn và log. Không coi RST luôn là firewall.
- **Không FIN/RST ở client:** có thể là đường bị blackhole, NAT state hết hạn, client mất mạng hoặc capture thiếu gói; timeout phía ứng dụng vẫn có thể xuất hiện.
- **HTTP/2 `RST_STREAM`:** là frame reset **một stream**, không phải TCP RST. `GOAWAY` liên quan ngừng dùng HTTP/2 connection để tạo stream mới và có thể là graceful draining.

Packet capture TLS thông thường **không thấy rõ WebSocket Close frame hoặc SSE payload đã mã hóa**. Cần DevTools, công cụ ứng dụng, điểm TLS termination hoặc dữ liệu đã giải mã theo quyền được cấp. Không tự bật xuất session keys trong production chỉ để xem frame.

## 6. Quy trình phân loại: đã đóng, im lặng hay tự kết nối lại?

Một báo cáo «kết nối bị ngắt» có thể chỉ ba hiện tượng khác nhau:

1. **Transport/protocol thực sự kết thúc:** WebSocket nhận Close frame hoặc TCP bị đóng; SSE response stream kết thúc, reset, hoặc EventSource chuyển sang trạng thái cần reconnect.
2. **Kết nối vẫn mở nhưng dữ liệu không tới:** server không sinh event, proxy buffering, flow control, backpressure hoặc client không dispatch dữ liệu.
3. **Ứng dụng đã reconnect nhưng mất tính liên tục:** browser mở kết nối mới, dashboard trông vẫn sống nhưng các event giữa khoảng gián đoạn bị mất hoặc được phát lại trùng.

Để phân loại, ghi ít nhất bốn mốc:

~~~text
T0: 10:00:00.000  Kết nối mở, handshake thành công
T1: 10:00:45.100  Byte/event/frame cuối được nhận ở client
T2: 10:01:45.200  Client quan sát close/error
T3: 10:01:46.000  Client reconnect/stream mới mở
~~~

Trong ví dụ này, khoảng **T2−T1 ≈ 60 giây** gợi ý một ngưỡng **không hoạt động**, nhưng chưa chứng minh thiết bị nào đóng. Nếu đo trên server thấy đã gửi heartbeat ở T2−30s mà client không nhận, vấn đề có thể nằm ở **buffer/đường chuyển tiếp**. Nếu không có heartbeat vì handler bị kẹt, cần điều tra ứng dụng. Nếu T2 luôn cách T0 đúng một khoảng, bất kể hoạt động ở T1, nghi **maximum lifetime/connection draining** hơn.

### So sánh ba loại khoảng thời gian

| Phép đo | Công thức ý tưởng | Câu hỏi |
| --- | --- | --- |
| **Tuổi kết nối** | `close_time - open_time` | Có giới hạn thời gian sống tuyệt đối không? |
| **Khoảng im lặng phía client** | `close_time - last_client_received_byte` | Client có bị cắt sau ngưỡng không nhận dữ liệu không? |
| **Khoảng im lặng ở chặng upstream** | `proxy_close_time - last_upstream_read` | Proxy có đọc byte nào từ backend trong khoảng timeout không? |
| **Thời gian hồi phục** | `new_open_time - close_time` | Reconnect/backoff có hợp lý và có mất event không? |

Nếu chỉ thu một điểm thời gian từ server, không thể giả định mốc cuối của server đồng nhất với mốc cuối client. Các máy cần đồng bộ đồng hồ; khi không chắc, dùng **duration** và trace ID từ cùng một thành phần trước khi đối chiếu timestamp giữa máy.

## 7. Browser DevTools và telemetry ứng dụng

### 7.1. Theo dõi WebSocket bằng Network tab

Trong DevTools của trình duyệt có hỗ trợ:

1. Mở **Network**, lọc **WS** hoặc tìm request WebSocket thực.
2. Ghi **Request URL**, status của handshake (ví dụ `101` cho HTTP/1.1), response headers, địa chỉ remote và protocol nếu browser hiện.
3. Mở phần **Messages/Frames**, theo dõi thời gian frame data/Ping/Pong/Close (mức hiển thị phụ thuộc browser và phiên bản).
4. Khi sự cố xảy ra, ghi **Close code, reason, wasClean** từ ứng dụng và xem request nào xuất hiện khi reconnect.
5. So `Console` với Network events; JavaScript exception hoặc component unmount có thể chủ động gọi `close()`.

Ví dụ instrument tạm trên một trang thử nghiệm thuộc quyền kiểm soát:

~~~javascript
// Chỉ dùng với endpoint được phép, không in message payload nhạy cảm.
const startedAt = Date.now();
const ws = new WebSocket("wss://stream.example.test/ws");
let lastMessageAt = null;

ws.addEventListener("open", () => {
  console.info("ws_open", { at: new Date().toISOString() });
});
ws.addEventListener("message", (event) => {
  lastMessageAt = Date.now();
  console.info("ws_message_received", {
    at: new Date().toISOString(),
    length: typeof event.data === "string" ? event.data.length : null
  });
});
ws.addEventListener("error", () => {
  console.warn("ws_error", { at: new Date().toISOString() });
});
ws.addEventListener("close", (event) => {
  console.warn("ws_close", {
    code: event.code,
    reason: event.reason,
    wasClean: event.wasClean,
    lifetimeMs: Date.now() - startedAt,
    silenceMs: lastMessageAt === null ? null : Date.now() - lastMessageAt
  });
});
~~~

Đoạn trên là **mẫu instrument**; không tự reconnect và không đại diện cho mọi ứng dụng. Trong browser, JavaScript không quan sát được mọi control frame theo cùng cách một thư viện WebSocket ở server quan sát. `error` event thường không đưa ra nguyên nhân mạng đủ chi tiết vì giới hạn API/bảo mật. **Không suy ra nguyên nhân từ mỗi `onerror`**; phải đối chiếu DevTools và log endpoint.

Nếu ứng dụng thật có logic reconnect, instrument thêm **attempt number, backoff, connection generation ID, thời điểm nhận message đầu tiên sau reconnect**. Tránh mở thêm WebSocket test vô hạn chỉ để quan sát, vì chính test có thể làm tăng số connection và ảnh hưởng quota.

### 7.2. Theo dõi SSE/EventSource

Trong Network tab, tìm request `/events`, kiểm status, content-type, trạng thái **Pending**, timing và dữ liệu streaming thực tế nếu DevTools hỗ trợ. «Pending» trong một SSE hoạt động **có thể là bình thường**, không phải request kẹt.

~~~javascript
// Thử trong trang thuộc quyền quản lý; không log event payload thật.
const source = new EventSource("/events");
let opens = 0;
let lastReceivedId = "";

source.addEventListener("open", () => {
  opens++;
  console.info("sse_open", {
    attemptsSeen: opens,
    at: new Date().toISOString(),
    readyState: source.readyState
  });
});
source.addEventListener("message", (event) => {
  lastReceivedId = event.lastEventId || lastReceivedId;
  console.info("sse_message", {
    at: new Date().toISOString(),
    id: lastReceivedId,
    readyState: source.readyState
  });
});
source.addEventListener("error", () => {
  console.warn("sse_error", {
    at: new Date().toISOString(),
    readyState: source.readyState
  });
});

// Khi component thực sự bị hủy, ứng dụng nên gọi:
// source.close();
~~~

`readyState` thường có ý nghĩa `0 = CONNECTING`, `1 = OPEN`, `2 = CLOSED`. Một `error` có thể xuất hiện khi browser sắp reconnect, không nhất thiết vĩnh viễn đóng SSE. Với **named events** như `event: metric`, ứng dụng cần đăng ký `addEventListener("metric", ...)`; chỉ dùng `onmessage` sẽ không quan sát mọi named event.

**Lưu ý:** comment heartbeat bắt đầu bằng `:` **không kích hoạt `message` event**. Để đo heartbeat SSE thực sự có đi tới browser, xem Network response stream/timing hoặc công cụ đọc HTTP trực tiếp, thay vì chỉ dựa vào timestamp của `onmessage`.

### 7.3. Phân biệt lỗi client lifecycle với lỗi mạng

Trình duyệt và mobile client có thể đóng socket vì tab đổi trang, component unmount, logout, app đưa vào background, thiết bị sleep, thay Wi-Fi hoặc VPN reconnect. Quan sát:

- Sự kiện page lifecycle hoặc component teardown có gọi `ws.close()` / `source.close()` không?
- Lỗi tập trung ở một loại thiết bị, browser hoặc trạng thái foreground/background?
- Tên DNS/IP, proxy, network interface có đổi sau khi điện thoại chuyển mạng?
- Client mở lại socket trước hay sau khi hết auth session, và reconnect dùng cookie/credentials nào?

Một `close.code=1006` xuất hiện ngay lúc máy đổi mạng thường nghi **transport break**, nhưng chỉ có thêm log/capture mới xác định được router, NAT hay chính thiết bị đã gây ra.

## 8. Thử SSE bằng curl mà không nhầm phép thử với timeout ứng dụng

Với endpoint SSE được phép:

~~~bash
# --no-buffer/-N hạn chế buffering phía curl khi in ra terminal.
# --max-time 30 cố tình kết thúc sau tối đa 30 giây: không phải lỗi server.
curl --no-buffer --include \
  --header 'Accept: text/event-stream' \
  --connect-timeout 5 --max-time 30 \
  https://stream.example.test/events
~~~

Quan sát phải ghi **cả thời điểm của từng chunk in ra** và status/headers. Khi đặt `--max-time 30` trên một kết nối SSE dự kiến chạy lâu, `curl` có thể kết thúc với mã lỗi timeout sau 30 giây **do chính phép thử**, dù server vẫn hoạt động. Không lấy exit code đó làm bằng chứng LB đóng kết nối.

Kiểm thêm HTTP version nếu công cụ được cài hỗ trợ:

~~~bash
# SSE trên HTTP/1.1:
curl --http1.1 --no-buffer --include --max-time 30 \
  -H 'Accept: text/event-stream' \
  https://stream.example.test/events

# SSE trên HTTP/2, chỉ khi bản curl/TLS stack hỗ trợ:
curl --http2 --no-buffer --include --max-time 30 \
  -H 'Accept: text/event-stream' \
  https://stream.example.test/events
~~~

Đối chứng này giúp phát hiện khác biệt theo HTTP/1.1 và HTTP/2 trong proxy, buffering hoặc stream policy. Nó **không chứng minh** browser dùng đúng cùng IP, cookie, CORS, transport hoặc auth. Nếu yêu cầu xác thực, dùng phương thức được chủ sở hữu chấp thuận và giữ bí mật credential; tránh đặt bearer token hoặc session ID trong lệnh được chia sẻ.

### Cố định IP nhưng giữ hostname/SNI

Khi nghi một node ingress gây lỗi:

~~~bash
# Chỉ khi IP minh họa đã thay bằng node thực và được phép kiểm tra.
curl --no-buffer --include \
  --resolve stream.example.test:443:10.20.30.40 \
  --max-time 30 -H 'Accept: text/event-stream' \
  https://stream.example.test/events
~~~

`--resolve` giữ hostname trong URL nên thường giữ cả SNI và xác minh chứng chỉ; chỉ thay việc chọn IP. Thử trực tiếp IP trong URL có thể gây TLS SAN mismatch hoặc chọn virtual host khác. Nếu dùng proxy HTTP, proxy có thể quyết định DNS/endpoint, nên phải đọc thông tin kết nối thực trong log công cụ.

### Dùng timestamps để phân biệt phát đều với nhận dồn

Nếu event mang timestamp server:

~~~text
Server emit:  10:00:05  id=101
Server emit:  10:00:10  id=102
Server emit:  10:00:15  id=103

Client sees:  10:00:16  id=101
Client sees:  10:00:16  id=102
Client sees:  10:00:16  id=103
~~~

Đây là dấu hiệu **có thể bị buffering hoặc flush trễ**, nhưng chưa chứng minh proxy nào giữ dữ liệu. Cần timestamp ở **server write/flush**, proxy upstream ingress, proxy client-facing egress và client receive. Đồng hồ cần đồng bộ; nếu không, đo khoảng cách tương đối giữa các event và log của cùng thiết bị.

## 9. Thử WebSocket có kiểm soát bằng đúng protocol

`curl -I` hoặc một GET HTTPS thông thường **không kiểm đầy đủ WebSocket**, vì không thực hiện đúng WebSocket handshake/frame exchange. Dùng công cụ nói WebSocket thật, nếu có sẵn:

~~~bash
# Nếu đã cài công cụ wscat và được quyền gọi endpoint:
wscat -c wss://stream.example.test/ws

# Hoặc nếu có websocat:
websocat -v wss://stream.example.test/ws
~~~

Các công cụ và flag tùy phiên bản; không yêu cầu cài thêm chỉ để chạy nếu chính sách không cho phép. Thử đúng authentication, Origin/Subprotocol và môi trường mạng mà ứng dụng đang dùng; một client CLI được kết nối nhưng browser lỗi có thể do **cookie, CORS/Origin policy, extension/subprotocol hoặc proxy** khác nhau.

Trong phép thử nên ghi:

- Mã handshake (nếu HTTP/1.1 là `101`), thời điểm bắt đầu và server/node.
- Mốc gửi và nhận **application message/heartbeat**; phía server có phát WebSocket Ping/Pong không?
- Close frame/code/reason nếu có; nếu chỉ lỗi ngắt đột ngột, ghi không thấy Close hợp lệ chứ không đoán 1006 được phát trên wire.
- Kết nối sống bao lâu, mất bao lâu để reconnect, sau reconnect có nhận lại dữ liệu thiếu không?

Nếu có auth, không đưa credential vào URL hoặc stdout. Một phép thử thành công với endpoint **không auth** không chứng minh kết nối thật có auth sẽ được giữ lâu. Để kiểm việc sống lâu, đo đủ thời gian so với **ngưỡng nghi vấn**, không chỉ bắt tay rồi ngắt công cụ ngay.

## 10. Quan sát TCP, TLS, route và socket ở Linux/Windows

Trên client/server Linux ở **đúng network namespace**:

~~~bash
# DNS và route dự kiến đến IP được chọn:
getent ahosts stream.example.test
ip route get 10.20.30.40

# Xem socket TCP thật, process nếu đủ quyền:
ss -tnpi

# Xem tổng quan socket queue, retransmission và state:
ss -tnmi

# Xem interface drops/errors:
ip -s link show

# Capture giới hạn TCP tới endpoint, để quan sát FIN/RST và retransmission:
sudo tcpdump -ni eth0 -c 150 \
  'host 10.20.30.40 and tcp port 443'
~~~

Lệnh giả định `eth0` và `10.20.30.40` cần thay theo host thật. `ss` chỉ cho snapshot tại điểm đo; process/socket có thể nằm trong container/pod khác. **Không có socket trong namespace host** không chứng minh service không có kết nối nếu traffic terminate tại proxy, sidecar hoặc container. Với QUIC/HTTP/3, TCP capture port 443 sẽ không thể thay thế phép đo UDP/443; cần chọn transport thực tế.

Wireshark filter tham khảo:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.lost_segment
http2.type == 3
http2.type == 7
~~~

Hai filter `http2.type` chỉ hữu ích khi HTTP/2 được giải mã hoặc quan sát trên kết nối h2c. Chúng lần lượt tương ứng `RST_STREAM` và `GOAWAY`, **không phải WebSocket Close frame**. Wireshark có thể giải mã WebSocket frame khi nó nhìn được lưu lượng phía sau TLS và đúng cơ chế WebSocket; một pcap TLS thụ động thường chỉ thấy TCP/TLS record.

Trên Windows:

~~~powershell
# Kiểm DNS, TCP tới endpoint và địa chỉ remote:
Resolve-DnsName -Name stream.example.test -Type A
Test-NetConnection -ComputerName stream.example.test -Port 443 -InformationLevel Detailed

# Liệt kê socket TCP đã thiết lập trên máy này:
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess

# Liên hệ với process khi quyền cho phép:
Get-Process -Id 1234
~~~

`1234` là PID giả định. `Test-NetConnection -Port 443` **chỉ kiểm TCP**, không xác minh WebSocket handshake, SSE body, TLS SAN, idle timeout hay HTTP/2 stream. Trên trình duyệt, DevTools và client telemetry mới cho biết message/Close cụ thể.

### Lưu ý về TCP keepalive và timeout

Kiểm TCP keepalive kernel, WebSocket Ping/Pong, SSE comment heartbeat và proxy idle timeout là các bước **riêng biệt**. Nếu kernel gửi keepalive hiếm hơn ngưỡng idle của NAT/proxy, nó có thể không bảo vệ phiên. Nếu proxy timeout dựa trên **dữ liệu được đọc từ upstream** ở tầng HTTP, TCP keepalive của chặng khác cũng không đảm bảo reset timer đó. Không chỉnh `tcp_keepalive_time`, `proxy_read_timeout` hoặc interval heartbeat khi chưa có log/đo phù hợp; thay đổi có thể tạo tải và ảnh hưởng an toàn vận hành.

## 11. Ghi log đúng điểm để tìm nơi đóng đầu tiên

Sơ đồ suy luận:

~~~mermaid
flowchart TD
    A["Browser/client ghi open, last event, close/error, reconnect"] --> B["Edge/CDN: client-facing close time và reason"]
    B --> C["Proxy/ingress: upstream request/stream state"]
    C --> D["App: handler start, last flush/Ping, close, cancellation"]
    D --> E["Broker/DB: event produced và queue/backpressure"]
    E --> F["Đối chiếu: bên nào ngừng truyền hoặc đóng đầu tiên?"]
~~~

| Nguồn log | Những trường nên có | Cần trả lời |
| --- | --- | --- |
| Client WebSocket | Open/close time, code, reason, wasClean, last frame, reconnect attempt | Client chủ động đóng hay chỉ quan sát đứt? |
| Client SSE | HTTP status, readyState, lastEventId, last event, error/reopen time | SSE có reconnect tự động, phát lại hay mất event? |
| CDN/LB | Remote/source, client-facing duration, idle/lifetime timeout, connection termination reason | Edge ngắt do chính sách nào và lúc nào? |
| Reverse proxy | Request path, upstream node, bytes in/out, response time, close/reset reason, buffer config | Byte từ upstream có tới edge và được flush ra client không? |
| Server WebSocket | Connected client ID, Ping/Pong, last send/read, close reason, handler exception | Handler chủ động đóng, ngừng đọc hay bị chết? |
| Server SSE | Response headers, event ID, write/flush time, cancellation, dropped connection | Event đã được ghi và flush tới chặng kế tiếp chưa? |
| Event broker/DB | Event generated, queue depth, consumer lag, delivery offset | Có sự kiện mới và subscriber còn tiêu thụ không? |
| TCP/TLS observability | FIN/RST direction, retransmission, TLS/ALPN, socket lifetime | Vấn đề ở transport/đường mạng hay chỉ ứng dụng? |

Không phải hệ thống nào cũng ghi được «close reason» hoặc số byte mỗi chunk. **Không thấy log không phải bằng chứng không có sự kiện**: sampling, log level, offload, nhiều node hoặc request ID thất lạc có thể làm thiếu dữ liệu. Khi cần, bổ sung quan sát được phép tại điểm gần nhất và ghi rõ mức chắc chắn.

### Chú ý với thời gian và hai chiều kết nối

Một WebSocket từ browser có thể qua CDN, ingress rồi backend. Khi edge cắt phía client, backend có thể **chỉ nhận biết sau một lúc**; thứ tự log close giữa các máy có thể không phản ánh thứ tự thực nếu đồng hồ lệch hoặc network path bất đối xứng. Ưu tiên log có **monotonic duration** và tương quan trace ID/node, sau đó so timestamp đã đồng bộ.

Để chứng minh proxy buffering SSE, cần ít nhất một bằng chứng về **byte upstream đến sớm hơn byte edge chuyển ra**. Một event có `id:` hoặc `data:` xuất hiện trong app log chưa chắc đồng nghĩa nó đã rời kernel, vượt middleware và được browser nhận.

## 12. Đối chiếu cấu hình proxy theo triệu chứng, không chỉnh bừa

Khi khoanh vùng được node/chặng nghi vấn, xem **cấu hình đang áp dụng thực tế** và log của đúng sản phẩm. Một cấu hình được ghi trong file mẫu chưa chắc đang được nạp hoặc có hiệu lực ở tất cả node. Những trường đáng kiểm tra:

| Vị trí/cơ chế | WebSocket | SSE | Cảnh báo |
| --- | --- | --- | --- |
| **HTTP version ở ingress** | HTTP/1.1 cần cơ chế Upgrade phù hợp; HTTP/2/3 cần hỗ trợ WebSocket tương ứng | Stream HTTP/1.1 hoặc HTTP/2 đều có thể dùng, tùy hệ thống | Không thêm header hop-by-hop của HTTP/1.1 vào HTTP/2 |
| **Idle read timeout** | Cần traffic thực để tránh timeout nếu chính sách cho phép | SSE heartbeat phải được flush qua proxy | Không nhầm tổng tuổi kết nối với thời gian từ byte cuối |
| **Absolute lifetime** | Có thể buộc reconnect ngay cả khi Ping/Pong đều | Có thể buộc client mở SSE stream mới | Không thể khắc phục chỉ bằng heartbeat nếu giới hạn là tuyệt đối |
| **Buffering và compression** | Sau HTTP/1.1 Upgrade, dữ liệu frame đi theo mode đặc thù | Buffering/nén không flush có thể làm event đến theo đợt | Tắt buffering có chi phí và có thể bị nhiều tầng khác chi phối |
| **Load balancer health/draining** | Client connection và upstream có thể bị đóng khi node thay thế | SSE request có thể bị ngắt khi rollout | Đối chiếu deploy/restart, graceful termination và reconnect |
| **Authentication/session** | Auth tại handshake hoặc tại message tùy thiết kế | Auth tại HTTP GET và các lần reconnect | Credential hết hạn có thể khiến reconnect trả 401/403 |
| **HTTP/2 flow control** | Có thể ảnh hưởng WebSocket over HTTP/2 nếu được triển khai | Có thể làm DATA của stream bị giữ | Phân biệt stream window với TCP receive window |
| **Per-connection/stream quota** | Max active connections, message size, rate limit | Max streams, event rate, response duration | Chính sách hạn chế tải có thể đóng kết nối hợp lệ |

**Ví dụ về trường cần đọc trên NGINX**, không phải bản sửa cấu hình khuyến nghị cho production:

~~~text
WebSocket HTTP/1.1:
  proxy_http_version
  Upgrade/Connection header forwarding
  proxy_read_timeout
  upstream keepalive / gateway routing

SSE:
  proxy_buffering
  X-Accel-Buffering (nếu môi trường hỗ trợ)
  proxy_read_timeout
  HTTP protocol/version và compression

Load balancer/CDN hoặc service mesh khác:
  downstream idle timeout
  upstream idle/read timeout
  max connection duration
  stream idle timeout
  draining / deployment policy
~~~

`X-Accel-Buffering: no` là cơ chế mà NGINX có thể dùng để điều khiển response buffering trong những điều kiện thích hợp; **không phải chuẩn áp dụng cho mọi proxy**. `proxy_read_timeout` cũng không bảo đảm được phép duy trì vô hạn nếu phía CDN có giới hạn tuyệt đối. Với hệ thống do đối tác vận hành, cần kiểm **giới hạn công bố/được phê duyệt** và cơ chế reconnect thay vì vô hạn tăng ngưỡng.

### Heartbeat cần đi tới đúng chặng đang tính timeout

Giả sử server phát SSE comment mỗi 20 giây nhưng proxy giữ mọi chunk trong buffer và chỉ đẩy ra client mỗi 90 giây. Server log cho thấy đã «heartbeat đều», nhưng **edge chỉ nhận/đẩy theo đợt**; một gateway tính timeout giữa hai lần đọc/ghi ở chặng khác có thể vẫn đóng kết nối. Vì vậy cần đo **bytes/flush tại mỗi hop**, không chỉ một timer trong ứng dụng.

Nếu websocket Ping từ server được peer đáp Pong nhưng trình duyệt vẫn mất sau một khoảng cố định tính từ `open_time`, đó là dấu hiệu **có thể có maximum lifetime** hoặc deployment drain; tăng tần suất Ping không giải quyết giới hạn này. Tương tự, keepalive phải có **liveness detection và reconnect có kiểm soát** khi mạng đứt thật, không chỉ giữ socket tồn tại.

## 13. Tám tình huống thực tế

### Ca A — WebSocket rơi sau đúng một phút không có frame

**Quan sát giả định:** WebSocket kết nối thành công và nhận message lúc 10:00:10; không còn frame sau đó. Khoảng 10:01:10 client thấy `close.code=1006`. Khi có message mỗi 10 giây, phiên kéo dài hơn nhiều phút. Proxy log ghi `upstream idle read timeout` gần 60 giây từ byte cuối.

**Nhận định:** dữ liệu hỗ trợ giả thuyết **idle/read timeout tại proxy**. Code 1006 chỉ là quan sát bất thường từ browser, không phải close frame do proxy gửi. Kiểm vì sao upstream không phát heartbeat, heartbeat có được flush không, ngưỡng proxy có đúng thiết kế không; chỉ thay timer hoặc cơ chế Ping/Pong theo phê duyệt và đánh giá tải.

### Ca B — SSE HTTP 200 nhưng sự kiện đến dồn thành từng cụm

**Quan sát giả định:** backend phát và flush event `id=101` lúc 10:00:05, `102` lúc 10:00:10, `103` lúc 10:00:15; browser nhận cả ba gần 10:00:30. Đọc SSE ở một điểm upstream được phép thấy sự kiện xuất hiện đều, còn tại edge thấy theo đợt. HTTP response vẫn mở.

**Nhận định:** nghi **response buffering, nén không flush hoặc middleware xử lý chunk** ở đoạn giữa upstream và edge. Không quy thành «đứt kết nối» vì client vẫn giữ stream. So cấu hình buffering, `X-Accel-Buffering` nếu dùng NGINX, Content-Type và thời điểm flush; sau thay đổi có phê duyệt kiểm độ trễ end-to-end từng event.

### Ca C — SSE kết thúc bằng HTTP 204 và không reconnect

**Quan sát giả định:** EventSource phát `error` rồi chuyển `readyState=2`. Trong Network, lần cuối client nhận HTTP **204 No Content** do service chủ động trả khi tài khoản không còn được phép subscribe.

**Nhận định:** đây có thể là **tín hiệu yêu cầu ngừng reconnect theo thiết kế SSE**, không phải NAT idle timeout. Kiểm log auth/policy, tại sao server trả 204, và UI có thông báo rõ cho người dùng hay không. Không viết vòng lặp tạo EventSource mới để bỏ qua quy định truy cập.

### Ca D — SSE reconnect tốt nhưng mất một đoạn sự kiện

**Quan sát giả định:** browser nhận event ID 501, sau đó mạng di động chuyển Wi-Fi. EventSource reconnect và gửi `Last-Event-ID: 501`; backend mới chỉ giữ dữ liệu từ ID 506 nên trả các event tiếp theo, mất 502–505.

**Nhận định:** kết nối lại **không đồng nghĩa khôi phục dữ liệu đầy đủ**. Cần thiết kế cursor/replay retention, khả năng phát hiện gap, đồng bộ snapshot và xử lý trùng idempotent. Khi giải quyết, dùng log event store/broker và sequence ID, không chỉ chỉnh network timeout.

### Ca E — Phiên bị đóng sau một giờ kể từ lúc mở dù heartbeat đều

**Quan sát giả định:** mọi WebSocket đều được đóng gần 3.600 giây sau bắt tay; server vẫn phát Ping/Pong ở giữa. CDN log chỉ ra policy **maximum connection duration**.

**Nhận định:** đây là **giới hạn tuổi kết nối tuyệt đối**, khác idle timeout. Cần xử lý reconnect có jitter, khôi phục subscription và state, tránh để hàng nghìn client reconnect đồng thời. Tăng heartbeat không thể vượt một giới hạn tuổi cố định.

### Ca F — WebSocket 1006 chỉ xảy ra khi máy chuyển VPN/Wi-Fi

**Quan sát giả định:** client mất WebSocket đúng lúc đổi route và IP nguồn; không nhìn thấy Close frame hợp lệ. Khi mạng ổn định, session sống lâu; log server chỉ nhận biết kết nối chết sau heartbeat timeout.

**Nhận định:** nghi **đường truyền/NAT state thay đổi** hoặc client networking lifecycle. Kiểm timestamp thay interface, DNS/IP, route, firewall/NAT return path và handshake khi reconnect. Không kết luận server gửi 1006, cũng không coi không thấy FIN/RST là bằng chứng mạng không có sự cố.

### Ca G — SSE qua HTTP/2 bị reset một stream, các request khác vẫn tốt

**Quan sát giả định:** kết nối TCP tới ingress còn ESTABLISHED, các HTTP/2 request khác tiếp tục thành công; riêng SSE stream nhận `RST_STREAM` sau một khoảng không có DATA. Proxy log ghi **stream idle timeout**.

**Nhận định:** lỗi thuộc **HTTP/2 stream**, không nhất thiết TCP connection hoặc dịch vụ chung. Kiểm stream ID, hướng reset, timeout của stream, điểm nào phát byte cuối; không dùng TCP `RST` và `RST_STREAM` như cùng một mã lỗi. Một SSE heartbeat có thể cần được flush để stream không bị coi idle, nếu thiết kế cho phép.

### Ca H — WebSocket đóng do ứng dụng quá tải, không phải firewall

**Quan sát giả định:** server gửi WebSocket Close **1011** khi handler lỗi, log trùng timestamp với cgroup CPU throttling và queue tăng. Proxy không có TCP drop/timeout; một số node khác phục vụ bình thường.

**Nhận định:** có bằng chứng về **lỗi phía ứng dụng/server**. Điều tra handler, broker, event loop, quota và tài nguyên, không thay route hoặc tắt firewall. Nếu server cố ý gửi 1013 để yêu cầu thử lại, client cần tuân theo backoff có giới hạn và chính sách chống reconnect storm.

## 14. Quy trình quyết định từ triệu chứng đến điểm mất kết nối

~~~mermaid
flowchart TD
    A["Ghi protocol, URL/IP, client, thời gian open/last byte/close"] --> B{"WebSocket hay SSE?"}
    B -- "WebSocket" --> C["Kiểm handshake, Close frame/code, Ping/Pong và reconnect"]
    B -- "SSE" --> D["Kiểm HTTP 200 + text/event-stream, byte/flush, onerror/reconnect"]
    C --> E{"Kết nối thật sự đóng/reset hay chỉ không có dữ liệu?"}
    D --> E
    E -- "Chỉ im lặng" --> F["So server emit, flush, proxy buffering, queue, HTTP2 flow control"]
    E -- "Đóng/reset" --> G["So tuổi kết nối với thời gian từ byte cuối"]
    G --> H{"Có log drop/timeout/restart ở một chặng?"}
    H -- "Có" --> I["Xác định idle/lifetime/stream timeout, policy hoặc deployment"]
    H -- "Chưa" --> J["Bổ sung capture/log hai phía, kiểm NAT/VPN/TCP/TLS"]
    F --> K["Xác định thành phần dừng phát/chuyển/đọc dữ liệu"]
    I --> L["Đề xuất sửa có phê duyệt, thêm reconnect/resume nếu cần"]
    J --> L
    K --> L
    L --> M["Kiểm kết nối dài và tính liên tục event sau thay đổi"]
~~~

Thứ tự chẩn đoán cụ thể:

1. **Ghi đúng giao dịch:** `ws://`/`wss://` hay HTTP SSE, URL, hostname, IP đích, HTTP version, source network, proxy, client/device và khoảng lỗi.
2. **Xác minh thiết lập:** WebSocket HTTP/1.1 nhận `101` và protocol frames hay WebSocket over HTTP/2/3 tương ứng; SSE nhận `200`, đúng Content-Type, stream được mở. Nếu handshake chưa thành công, kiểm DNS/TCP/TLS/auth/route trước.
3. **Đo mốc hoạt động:** open, frame/event/byte cuối **đến client**, heartbeat cuối ở server, thời điểm close/error và reconnect. Tách absolute lifetime với thời gian từ byte cuối.
4. **Phân loại tín hiệu đóng:** WebSocket Close frame/code/wasClean, SSE HTTP response end/204, HTTP/2 `RST_STREAM`/`GOAWAY`, TCP FIN/RST hoặc không có tín hiệu vì blackhole.
5. **Đi theo từng hop:** client → CDN/LB → reverse proxy/mesh → app → broker; đọc log đúng node, kết nối, stream, request ID, ingress/egress bytes và termination reason.
6. **Kiểm dữ liệu bị giữ:** server có emit và flush không, proxy có buffering/nén không, HTTP/2 flow control hoặc ứng dụng có queue kẹt không. Khi SSE 200 nhưng client không nhận event, chưa được xem là mạng đứt.
7. **Đối chứng có kiểm soát:** cùng endpoint qua một node ingress được phép bằng `--resolve` cho SSE; WS qua công cụ đúng protocol; một mạng khác, một mức tải khác. Mỗi phép thử chỉ đổi một biến.
8. **Đề xuất khắc phục đúng cơ chế:** heartbeat và timeout có chính sách, buffering/flush, safe reconnect/resume, graceful drain, auth refresh hoặc xử lý app/backpressure. Không tăng timeout vô hạn để che hang.
9. **Kiểm chứng cả tính liên tục:** connection sống qua ngưỡng nghi vấn, không có mất/trùng event ngoài thiết kế, latency event, trạng thái reconnect và log lỗi sau thay đổi.

### Đừng dừng ở «reconnect đã thành công»

Một dashboard có thể reconnect sau vài giây nhưng **mất hàng chục lệnh/đơn hàng/sự kiện**, hoặc nhận trùng và xử lý hai lần. Kết quả sửa lỗi phải đo thêm **sequence number/event ID, thời gian phục hồi, gap/replay, idempotency** và tình trạng các client đồng thời. Retry quá dồn dập khi proxy đang deploy có thể gây reconnect storm, làm outage nghiêm trọng hơn. Sử dụng **exponential backoff có jitter** và giới hạn phù hợp thiết kế, nhưng không cố tình bỏ qua các tín hiệu cấm truy cập hoặc ngừng reconnect.

## 15. Bài tập tự đánh giá kèm lời giải

| Dữ kiện | Câu hỏi | Lời giải có căn cứ |
| --- | --- | --- |
| WebSocket HTTP/1.1 nhận `101`, rồi 60 giây sau có `close.code=1006` | Server đã gửi Close 1006? | **Không**. 1006 không được truyền trên wire; kiểm Close frame, TCP/proxy log |
| Frame cuối lúc 10:00:10, close lúc 10:01:10; message đều thì không rớt | Nghi gì? | Idle/read timeout; cần log điểm đóng và byte cuối từng hop |
| WebSocket 1 giờ luôn đóng dù Ping/Pong đều | Tăng Ping có giải quyết không? | Không nếu là **maximum lifetime**; kiểm CDN/LB policy và reconnect |
| SSE có HTTP 200, request luôn Pending, không có event mới | Connection chắc đã đứt? | **Chưa**. Có thể không có event, buffering hoặc không flush |
| Server SSE gửi comment `: keepalive`, client `onmessage` không chạy | Comment thất bại? | Không kết luận được; SSE comment không phát message event |
| SSE gửi `id: 150` và client reconnect với Last-Event-ID 150 | Đảm bảo không mất event? | Không. Server phải hỗ trợ replay/cursor; client cần xử lý gap và duplicate |
| Browser nhận HTTP `204` cho SSE | Có nên reconnect vô hạn? | Không; 204 có thể yêu cầu EventSource ngừng reconnect theo chuẩn |
| SSE event phát lúc 00:05, 00:10, 00:15 nhưng client nhận cùng 00:20 | Hướng đo? | Kiểm flush, compression, buffering và timestamp tại proxy ingress/egress |
| Browser WS gửi message JSON `ping` | Tương đương WebSocket protocol Ping frame? | **Không**; đây là heartbeat tầng ứng dụng |
| TCP socket vẫn mở, SSE stream bị `RST_STREAM` trên HTTP/2 | TCP đã bị RST? | **Không nhất thiết**; RST_STREAM là stream-level |
| WebSocket nhận Close 1011, server log exception | Bước tiếp? | Kiểm app handler/queue/dependency; không mặc định đổ lỗi mạng |
| WebSocket lỗi khi điện thoại đổi mạng, không thấy Close frame | Phải do server? | Chưa. Kiểm network transition, NAT, route, client lifecycle |
| `curl --max-time 30` dừng SSE đúng sau 30 giây | LB đã ngắt? | Chưa. Đây có thể là chính timeout do phép thử đặt |
| `Test-NetConnection -Port 443` thành công | WebSocket và SSE sống tốt? | Không. Chỉ xác nhận TCP, chưa kiểm HTTP, streaming hoặc timeout |
| NGINX `proxy_buffering` bật, SSE gửi đều nhưng client nhận chậm | Tăng idle timeout là đủ? | Không. Phải chứng minh data flush/buffering rồi điều chỉnh đúng chặng |
| Khi reconnect, event ID 150 xuất hiện hai lần | Có nhất thiết lỗi mạng? | Không; cơ chế at-least-once/replay có thể phát lại. Client cần idempotent |

### Bài tập phân tích tình huống

**Bài A.** WebSocket từ văn phòng rớt sau 60 giây im lặng; từ VPN rớt sau 120 giây, trong cả hai trường hợp server đều còn khỏe. Hãy đề xuất phép đo đầu tiên.

**Gợi ý đáp án:** giữ cùng endpoint, auth và workload; ghi mốc frame cuối/close, route và IP nguồn; thu log timeout ở proxy/LB theo từng đường mạng, so NAT/firewall trên các path. Khác ngưỡng gợi ý hai chính sách path khác nhau, nhưng chưa đủ xác định thiết bị nào.

**Bài B.** SSE đến browser trễ 20 giây, trong khi backend ghi `flush done` tức thì. Có thể kết luận CDN giữ dữ liệu không?

**Gợi ý đáp án:** chưa. Cần log/trace packet ở backend egress, proxy upstream ingress, proxy downstream egress và client; việc ứng dụng gọi flush thành công không chứng minh byte đi xuyên mọi middleware.

**Bài C.** Sau deploy, 10.000 client SSE cùng reconnect và hệ thống quá tải, nhưng không mất dữ liệu. Điều chỉnh nào ngoài tăng server capacity?

**Gợi ý đáp án:** kiểm graceful drain, staggered reconnect, exponential backoff có jitter, resume cursor/Last-Event-ID, max concurrent connections, quota và event batching theo thiết kế. Đo thời gian phục hồi, tỷ lệ re-subscribe và tác động lên downstream.

## 16. Mẫu biên bản điều tra WebSocket/SSE

~~~text
Thời gian, múi giờ, hệ thống có đồng bộ đồng hồ không:
Loại: WebSocket / SSE; URL/hostname/path và HTTP version:
Client/browser/SDK/OS, tab foreground/background, VPN/network:
DNS A/AAAA, remote IP, source IP, proxy/ingress/CDN node:
Handshake: WS 101 hoặc extended CONNECT; SSE 200 + content-type:
Open time, last frame/event/byte, close/error time, reconnect time:
WebSocket: Close code/reason/wasClean, Ping/Pong, application heartbeat:
SSE: event id/lastEventId, retry policy, readyState, HTTP response end/204:
TCP: FIN/RST direction, retransmissions; HTTP/2 RST_STREAM/GOAWAY:
Proxy/LB: upstream/downstream bytes, idle/read/lifetime timeout, close reason:
App: handler state, last emit, flush, crash/restart, auth/session policy:
Broker/DB: event generation, queue lag, replay cursor, idempotency:
Capture/log được cấp quyền, thời điểm và điểm quan sát:
Điều đã chứng minh:
Giả thuyết cần đo tiếp:
Thay đổi được phê duyệt, phương án rollback, kết quả kiểm chứng:
~~~

## 17. Những nguyên tắc cần ghi nhớ

**Một kết nối dài không có message chưa chắc đã đứt; một lần reconnect thành công cũng chưa chắc đã giữ đủ dữ liệu.** WebSocket có handshake, Close frame và Ping/Pong riêng; SSE dựa trên HTTP event stream, flush và cơ chế reconnect/Last-Event-ID. Mã WebSocket **1006 không được gửi trên wire**, HTTP/2 `RST_STREAM` khác TCP RST, còn SSE HTTP `200` không khẳng định mọi event đã đến browser.

Muốn khoanh vùng, hãy đo **open time → byte cuối → close/error → reconnect**, đọc đúng tín hiệu ở từng tầng, và nối bằng chứng từ **client → CDN/LB → proxy → backend → broker**. Phân biệt **idle timeout** với **giới hạn tuổi kết nối**, **transport close** với **buffering hoặc application stall**, và **kết nối lại** với **khôi phục sự kiện đầy đủ**. Chỉ sửa timeout, heartbeat, proxy buffering hoặc logic retry khi đã có log/capture chỉ ra cơ chế gây lỗi, rồi kiểm chứng cả độ ổn định kết nối lẫn tính liên tục của dữ liệu.
