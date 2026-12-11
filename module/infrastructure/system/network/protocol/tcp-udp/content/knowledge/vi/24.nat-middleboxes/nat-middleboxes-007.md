# Proxy kết thúc TCP và tách một đường truyền thành nhiều kết nối

Một TCP proxy có thể đứng giữa client và server, nhận kết nối TCP từ client rồi mở một kết nối TCP khác đến server phía sau. Proxy là endpoint TCP ở cả hai phía: nó hoàn tất handshake với client, tự thiết lập handshake với upstream, nhận byte từ kết nối thứ nhất và chuyển tiếp byte qua kết nối thứ hai.

Vì vậy, một phiên giao tiếp mà người dùng nhìn như một đường truyền client–server thực tế gồm hai TCP connection độc lập:

1. **Client ↔ Proxy:** TCP leg phía client.
2. **Proxy ↔ Server:** TCP leg phía upstream.

Hai leg có sequence number, ACK, retransmission, congestion window, receive window, socket buffer và trạng thái đóng kết nối riêng. ACK trên leg client chỉ xác nhận TCP stack của proxy đã nhận byte; nó không chứng minh server phía sau đã nhận hoặc xử lý byte đó.

Mô hình này là nền tảng của reverse proxy, load balancer, API gateway, service mesh sidecar và nhiều middlebox. Nó cho phép proxy chọn backend, kết thúc TLS, áp dụng chính sách và quan sát lưu lượng. Đổi lại, proxy trở thành một điểm xử lý và một miền lỗi bổ sung; timeout, buffering, retry và truyền danh tính client cần được thiết kế cẩn thận.

## 1. Một đường truyền logic, hai TCP connection

Khi client kết nối trực tiếp đến server, hai đầu TCP là client và server. Khi có TCP-terminating proxy ở giữa, proxy tạo hai socket kết nối:

~~~mermaid
flowchart LR
    C["Client"] <-->|"TCP leg A<br/>handshake, ACK, retransmission"| P["TCP proxy"]
    P <-->|"TCP leg B<br/>handshake, ACK, retransmission"| S["Backend server"]
~~~

Proxy thực hiện các công việc khái quát:

1. Tạo listening socket và chờ client.
2. Accept kết nối TCP từ client.
3. Chọn backend theo cấu hình hoặc thông tin request.
4. Tạo socket upstream và connect đến backend.
5. Đọc byte từ một leg và xếp vào hàng đợi gửi của leg kia.
6. Theo dõi readiness, lỗi, timeout và trạng thái đóng ở cả hai leg.
7. Đóng hoặc half-close từng leg theo chính sách.

Proxy có thể chuyển tiếp byte mà không hiểu nội dung giao thức ứng dụng, hoặc có thể parse HTTP, TLS metadata hay giao thức riêng để đưa ra quyết định. Việc hiểu ứng dụng sâu hơn tạo thêm khả năng định tuyến nhưng cũng làm proxy phụ thuộc vào định dạng và phiên bản giao thức.

## 2. Hai handshake độc lập

Client chỉ thực hiện TCP handshake với proxy. Proxy thực hiện một handshake khác với backend. Hai handshake có thể xảy ra gần nhau nhưng không phải một handshake end-to-end.

~~~text
Client                    Proxy                    Backend
  |                         |                         |
  |--- SYN ---------------->|                         |
  |<-- SYN-ACK -------------|                         |
  |--- ACK ---------------->|                         |
  |                         |--- SYN ---------------->|
  |                         |<-- SYN-ACK -------------|
  |                         |--- ACK ---------------->|
  |                         |                         |
  |==== TCP leg A ==========|==== TCP leg B ==========|
~~~

Proxy có thể accept client trước, sau đó mới connect upstream. Trong khoảng giữa hai thao tác, client-side connection đã tồn tại trong khi upstream connection chưa sẵn sàng. Proxy cần giới hạn số kết nối đang chờ backend và áp dụng timeout để tránh giữ quá nhiều tài nguyên.

Nếu backend connect thất bại, proxy có thể đóng leg client hoặc trả một lỗi ở tầng ứng dụng nếu giao thức cho phép. TCP handshake thành công ở leg client không đảm bảo backend đang hoạt động.

## 3. ACK không còn là xác nhận end-to-end

Khi proxy nhận dữ liệu từ client, TCP stack của proxy có thể ACK byte đó ngay cả khi proxy chưa gửi byte sang backend. Điều này xảy ra vì proxy là TCP receiver hợp lệ của leg client.

~~~text
Client                  Proxy                  Backend
  |                       |                       |
  |--- request bytes ---->|                       |
  |<-- TCP ACK ------------|                       |
  |                       |--- request bytes ---->|
  |                       |                       |
  |                       |<-- backend ACK --------|
  |                       |                       |
~~~

Các ACK ở hai phía có ý nghĩa riêng:

- ACK client nhận từ proxy: byte đã được TCP stack của proxy chấp nhận theo quy tắc TCP.
- ACK proxy nhận từ backend: byte đã được TCP stack backend chấp nhận.
- Không ACK TCP nào chứng minh ứng dụng backend đã commit giao dịch hoặc hoàn tất xử lý nghiệp vụ.

Nếu cần xác nhận nghiệp vụ, giao thức ứng dụng cần response/acknowledgment riêng, ví dụ response HTTP hoặc message xác nhận có transaction ID.

Đây là điểm quan trọng khi chẩn đoán: packet capture phía client có thể cho thấy toàn bộ request đã được ACK, trong khi backend chưa nhận request vì proxy đang buffer, upstream connect bị treo hoặc proxy không thể ghi dữ liệu.

## 4. TCP state và điều khiển tắc nghẽn được tách riêng

Mỗi leg có trạng thái TCP riêng. Ví dụ:

| Thuộc tính | Client–Proxy | Proxy–Backend |
|---|---|---|
| Source/destination tuple | Client và địa chỉ proxy | Địa chỉ proxy và backend |
| Initial sequence number | Riêng | Riêng |
| RTT ước lượng | Đường client đến proxy | Đường proxy đến backend |
| Congestion window | Riêng | Riêng |
| Receive window | Riêng | Riêng |
| Retransmission timer | Riêng | Riêng |
| Send/receive buffers | Socket leg A | Socket leg B |
| TCP close state | Độc lập | Độc lập |

Proxy có thể nhận dữ liệu nhanh từ client nhưng gửi chậm đến backend. Khi đó dữ liệu tích tụ trong hàng đợi của proxy. Ngược lại, backend có thể trả dữ liệu nhanh nhưng client nhận chậm, khiến hàng đợi chiều về tăng.

TCP flow control trên leg A không trực tiếp điều khiển leg B. Proxy có thể dùng backpressure ở tầng ứng dụng: ngừng đọc leg A khi output queue đến ngưỡng, để receive buffer leg A đầy dần và TCP quảng bá receive window nhỏ hơn cho client. Đây là cách áp lực được truyền ngược qua proxy, nhưng nó cần được triển khai đúng và có giới hạn queue.

Congestion control cũng độc lập. Một leg có thể bị mất packet và giảm cwnd trong khi leg kia đang hoạt động tốt. Proxy không thể suy ra chất lượng end-to-end chỉ từ RTT hoặc retransmission của một leg.

## 5. Proxy buffering và backpressure

Proxy thường có input buffer và output queue cho mỗi hướng:

~~~text
Client -> [socket A receive]
             |
             v
        [proxy input buffer]
             |
             v
        [proxy output queue]
             |
             v
        [socket B send] -> Backend

Backend -> [socket B receive]
             |
             v
        [proxy input buffer]
             |
             v
        [proxy output queue]
             |
             v
        [socket A send] -> Client
~~~

Một thiết kế proxy cần giới hạn:

- Byte đang chờ gửi trên mỗi connection.
- Tổng byte buffer của một client.
- Tổng bộ nhớ buffer của toàn proxy.
- Số connection đồng thời và số connection đang connect upstream.
- Thời gian một request hoặc một chunk nằm chờ.

Nếu proxy luôn đọc từ client nhưng backend ghi chậm, output queue có thể tăng không giới hạn. Khi đạt high-water mark, proxy nên tạm dừng đọc từ socket nguồn. Khi queue giảm xuống low-water mark, proxy tiếp tục đọc.

High-water/low-water hysteresis giúp tránh bật/tắt đọc liên tục quanh một ngưỡng. Nếu proxy xử lý nhiều connection bằng event loop, cần đảm bảo một client gửi liên tục không chiếm hết CPU hoặc bộ nhớ.

## 6. Reverse proxy và forward proxy

Hai mô hình proxy phổ biến khác nhau ở vị trí và bên được phục vụ:

| Mô hình | Ai thường cấu hình/sử dụng? | Proxy kết nối tới đâu? |
|---|---|---|
| Forward proxy | Client hoặc tổ chức quản lý client | Đích mà client muốn truy cập |
| Reverse proxy | Chủ sở hữu dịch vụ | Backend do dịch vụ quản lý |

### Forward proxy

Forward proxy đại diện cho client khi truy cập các server bên ngoài. Nó có thể áp dụng chính sách truy cập, lọc URL, cache, xác thực người dùng hoặc kiểm soát egress.

~~~text
Client -> Forward proxy -> Internet service
~~~

Client thường biết proxy và cấu hình địa chỉ proxy hoặc dùng cơ chế discovery của tổ chức.

### Reverse proxy

Reverse proxy đứng trước một hoặc nhiều backend và đại diện cho dịch vụ:

~~~text
                   +--> Backend A
Client -> Proxy ---+--> Backend B
                   +--> Backend C
~~~

Reverse proxy có thể chọn backend theo hostname, path, header, cookie, hash, tình trạng health check hoặc thuật toán load balancing. Client thường chỉ biết địa chỉ công khai của reverse proxy.

Các sản phẩm như Nginx, HAProxy, Envoy và một số load balancer có thể hoạt động theo nhiều chế độ. Cần phân biệt chế độ TCP proxy có termination với chế độ chuyển tiếp packet hoặc pass-through.

## 7. TCP proxy, NAT và packet forwarding khác nhau thế nào?

NAT thay đổi địa chỉ hoặc port trong IP/transport header và duy trì mapping để packet phản hồi quay về đúng endpoint. NAT thông thường không trở thành endpoint TCP của cả hai phía và không tự tạo hai TCP sequence space.

TCP-terminating proxy tạo socket TCP riêng ở mỗi phía. Nó nhận byte trên một kết nối rồi gửi byte qua kết nối khác. Vì vậy, proxy có thể:

- Thay đổi backend đích sau khi nhận request.
- Kết thúc và thiết lập lại TLS.
- Áp dụng timeout hoặc giới hạn request ở tầng ứng dụng.
- Ghi log request/response nếu có thể giải mã và được phép.
- Thực hiện retry hoặc chuyển backend theo chính sách.

Một số thiết bị được gọi chung là load balancer hoặc middlebox có thể dùng NAT, direct server return, TCP proxy hoặc kết hợp nhiều cơ chế. Tên sản phẩm không đủ để xác định có TCP termination hay không; cần xem mode và cấu hình thực tế.

## 8. TLS termination và TLS passthrough

TCP termination và TLS termination là hai khái niệm khác nhau:

- **TCP termination:** proxy kết thúc kết nối TCP client-side và tạo TCP connection upstream.
- **TLS termination:** proxy tham gia handshake TLS, giải mã dữ liệu TLS ở phía client và có thể tạo một phiên TLS mới đến backend.

### TLS termination tại proxy

~~~text
Client == TLS session A ==> Proxy == TLS session B ==> Backend
             (TLS A)                  (TLS B)
~~~

Proxy là TLS endpoint của session A. Nếu proxy mã hóa lại tới backend, session B có khóa, chứng chỉ và handshake riêng. Proxy có thể đọc HTTP hoặc dữ liệu ứng dụng sau khi giải mã.

Điều này tạo hai miền mã hóa và hai điểm xác thực. Cần cấu hình xác minh chứng chỉ backend, hostname, trust store, phiên bản TLS và chính sách cipher phù hợp. Nếu proxy không xác minh danh tính backend, mã hóa leg B không tự bảo vệ khỏi kết nối tới backend giả mạo.

### TLS passthrough

Proxy vẫn có thể kết thúc TCP ở hai phía nhưng chuyển tiếp payload TLS nguyên vẹn mà không giải mã:

~~~text
Client == TLS handshake/data qua TCP leg A ==> Proxy
                                                |
Client <============= TLS end-to-end payload qua leg B =====> Backend
~~~

Trong trường hợp này, proxy không phải TLS endpoint. Nó chỉ chuyển tiếp byte TLS giữa hai TCP connection. Proxy có thể dùng thông tin ngoài TLS payload, chẳng hạn địa chỉ đích hoặc một số metadata handshake nếu cấu hình cho phép, nhưng không thể đọc nội dung ứng dụng được mã hóa.

Một số sản phẩm có chế độ TCP pass-through hoặc TLS passthrough; hãy xác định chính xác proxy có giải mã TLS hay chỉ chuyển byte.

## 9. HTTP proxy headers và danh tính địa chỉ nguồn

Khi reverse proxy tạo upstream TCP connection, backend thường nhìn thấy địa chỉ IP của proxy là peer ở tầng TCP. Địa chỉ client gốc không tự động xuất hiện trong TCP connection tới backend.

Với HTTP, proxy có thể chuyển thông tin client qua header:

- **Forwarded:** header chuẩn hóa để mang thông tin về node/host/proto trước proxy.
- **X-Forwarded-For:** quy ước phổ biến mang chuỗi địa chỉ client/proxy.
- **X-Forwarded-Proto:** scheme phía client, ví dụ http hoặc https.
- **X-Forwarded-Host:** host mà client yêu cầu.

Backend chỉ nên tin các header này khi request đến từ proxy đáng tin cậy. Nếu backend nhận kết nối trực tiếp từ Internet và tin mọi X-Forwarded-For, client có thể tự giả mạo địa chỉ. Proxy biên cần loại bỏ hoặc ghi đè header do client cung cấp theo chính sách, rồi thêm giá trị đã quan sát.

### PROXY protocol

Đối với giao thức TCP không phải HTTP, một số proxy có thể gửi **PROXY protocol** trước payload ứng dụng để truyền địa chỉ nguồn/đích gốc. Backend phải được cấu hình rõ ràng để hiểu header này.

PROXY protocol không tự xác thực proxy. Chỉ bật nhận header này trên listener mà mạng chỉ cho phép proxy đáng tin cậy kết nối; nếu client tùy ý có thể gửi header giả, thông tin địa chỉ có thể bị giả mạo.

Không được chèn PROXY protocol vào một backend listener thông thường không hỗ trợ nó, vì byte header sẽ bị hiểu nhầm là dữ liệu ứng dụng.

## 10. Timeout và retry giữa hai leg

Proxy cần quản lý nhiều loại timeout:

- Client connect timeout: thời gian cho phép hoàn thành TCP handshake từ client.
- Upstream connect timeout: thời gian proxy chờ kết nối backend.
- Idle timeout: thời gian không có dữ liệu trước khi proxy đóng connection.
- Read/write timeout: thời gian chờ dữ liệu hoặc khả năng ghi tiếp.
- Request/response timeout: thời gian tối đa cho một thao tác ứng dụng.
- Queue timeout: thời gian dữ liệu có thể nằm chờ trong buffer hoặc hàng đợi.

Không nên dùng một timeout duy nhất cho mọi loại request. Một kết nối streaming hoặc WebSocket có thể hợp lệ khi không có payload trong thời gian dài; một API request ngắn có thể cần deadline chặt hơn.

### Retry có thể gây thực thi trùng

Nếu proxy gửi request tới backend rồi upstream connection bị reset trước khi proxy nhận response, proxy có thể không biết backend đã xử lý request hay chưa. Tự động gửi lại sang backend khác có thể làm thao tác được thực hiện hai lần.

Retry chỉ an toàn khi giao thức và thao tác có ngữ nghĩa phù hợp:

- Request idempotent hoặc có idempotency key được backend thực thi đúng.
- Proxy biết request chưa được gửi hoặc backend chắc chắn chưa xử lý.
- Có giới hạn retry và deadline tổng.
- Có backoff để không khuếch đại sự cố backend.
- Không retry mù các thao tác tạo giao dịch hoặc side effect.

TCP retransmission chỉ lặp lại segment trong cùng một TCP leg. Retry ở proxy là hành động tầng ứng dụng, có thể tạo request mới và không được TCP bảo đảm là an toàn.

## 11. Half-close và đóng kết nối

TCP cho phép đóng một chiều trong khi chiều còn lại vẫn hoạt động. Client có thể gửi hết request, gọi shutdown(SHUT_WR) để gửi FIN, rồi tiếp tục chờ response.

Proxy cần chuyển tiếp trạng thái này hợp lý:

1. Client half-close chiều gửi.
2. Proxy đọc hết byte đã đến từ client.
3. Proxy flush toàn bộ byte còn trong upstream output queue.
4. Proxy gọi shutdown(upstream_fd, SHUT_WR) để báo EOF cho backend.
5. Proxy vẫn đọc response từ backend và gửi về client.
6. Khi chiều response hoàn tất, proxy đóng các socket còn lại.

Nếu proxy gọi close() cả hai socket ngay khi thấy FIN từ một phía, response hợp lệ có thể bị cắt. Nếu proxy giữ socket vô hạn sau khi một chiều đóng, tài nguyên có thể bị rò rỉ. Cần quản lý trạng thái hai chiều riêng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant B as Backend
    C->>P: Request bytes
    C-->>P: FIN (client half-close)
    P->>B: Flush request bytes
    P-->>B: FIN (upstream write shutdown)
    B->>P: Response bytes
    P->>C: Response bytes
    B-->>P: FIN
    P-->>C: FIN
~~~

## 12. Keepalive, idle timeout và NAT

TCP keepalive có thể giúp phát hiện một số peer không còn phản hồi, nhưng không phải heartbeat ứng dụng và không đảm bảo backend còn xử lý request. Proxy cũng có thể áp dụng idle timeout riêng cho từng leg.

NAT và firewall stateful có thể xóa mapping hoặc state khi kết nối không có traffic trong thời gian dài. Nếu proxy giữ một leg sống nhưng leg kia bị middlebox timeout, hai phía có thể có nhận định khác nhau về trạng thái connection.

Đối với kết nối dài hạn:

- Chọn keepalive/heartbeat theo yêu cầu và giới hạn của middlebox.
- Đảm bảo heartbeat có ý nghĩa ở tầng ứng dụng nếu cần biết service còn hoạt động.
- Đặt idle timeout của proxy nhất quán với timeout upstream và downstream.
- Khi phát hiện một leg chết, giải phóng leg còn lại và báo lỗi theo giao thức.
- Không gửi heartbeat quá thường xuyên đến mức tạo tải không cần thiết.

## 13. Proxy có thể làm thay đổi đặc tính hiệu năng

Vì proxy kết thúc TCP, client không nhìn trực tiếp RTT và congestion state của backend. Proxy có thể che giấu một phần biến động mạng phía sau, nhưng cũng có thể tạo thêm queueing và xử lý.

Các yếu tố hiệu năng:

- Một hop xử lý và một lần copy/buffer bổ sung.
- Hai TCP handshake thay vì một.
- TLS termination và mã hóa/giải mã tiêu thụ CPU.
- Buffering làm tăng latency nếu proxy đọc trước nhiều hơn mức backend xử lý.
- Một proxy quá tải có thể trở thành bottleneck chung cho nhiều backend.
- Connection pooling và multiplexing có thể giảm số kết nối upstream nhưng tạo thêm hàng đợi và tương quan lỗi.

Proxy nên có giới hạn buffer và backpressure. Khi backend chậm, proxy cần giảm tốc đọc client thay vì nhận vô hạn. Với response lớn, cũng cần áp dụng giới hạn theo chiều backend-to-client.

## 14. Quan sát và chẩn đoán hai TCP leg

Khi điều tra lỗi qua proxy, cần quan sát cả hai phía:

| Quan sát | Leg client–proxy | Leg proxy–backend |
|---|---|---|
| TCP peer | Client và proxy | Proxy và backend |
| Handshake | Client connect đến proxy | Proxy connect đến backend |
| RTT | Độ trễ client–proxy | Độ trễ proxy–backend |
| Retransmission | Mất packet trên leg A | Mất packet trên leg B |
| Window | Receive window của proxy đối với client | Receive window của backend đối với proxy |
| Close/reset | FIN/RST giữa client và proxy | FIN/RST giữa proxy và backend |
| Queue | Input/output queue phía client | Input/output queue phía upstream |

Một số công cụ:

~~~bash
# Xem socket và TCP state trên Linux
ss -tnpi

# Bắt TCP giữa client và proxy tại interface phù hợp
sudo tcpdump -ni eth0 'tcp'

# Bắt TCP trên interface hướng backend
sudo tcpdump -ni eth1 'tcp'
~~~

Tên interface là ví dụ. Nếu hai leg đi qua cùng interface, lọc theo địa chỉ/port để phân biệt. Khi proxy chạy trong container hoặc network namespace, cần bắt đúng namespace hoặc interface host tương ứng.

Log proxy nên có:

- Connection ID riêng và correlation ID xuyên suốt request.
- Client address quan sát được và backend đã chọn.
- Thời điểm accept, upstream connect, request start/end.
- Byte nhận/gửi trên từng leg.
- Queue occupancy và thời gian queue.
- Timeout, reset, retry và lý do đóng.
- TLS handshake result nếu proxy kết thúc TLS.

Không ghi payload nhạy cảm vào log nếu không có yêu cầu và kiểm soát phù hợp.

## 15. Tình huống thực tế

### Reverse proxy nhận request nhưng backend không thấy

Client gửi request và nhận ACK TCP từ proxy. Proxy chưa connect được backend do upstream connect timeout. Packet capture phía client vẫn cho thấy byte đã được ACK, nhưng backend không thấy request. Kiểm tra upstream connection state và log connect timeout.

### Backend chậm làm client bị treo

Proxy đọc nhanh request từ client, sau đó backend xử lý chậm. Output queue hướng backend tăng. Nếu proxy không áp dụng backpressure, memory tăng; nếu áp dụng backpressure, client có thể thấy receive window giảm hoặc send bị block. Cần quan sát queue và thời gian xử lý backend.

### TLS certificate đúng ở proxy nhưng sai ở backend

Client xác thực chứng chỉ TLS của reverse proxy thành công. Proxy kết nối TLS tới backend nhưng không xác minh hostname/chứng chỉ đúng cách. Kết nối client-facing an toàn không tự đảm bảo upstream TLS an toàn. Cần cấu hình trust và hostname verification cho leg B.

### Client IP trong log backend luôn là IP proxy

Đây là hành vi bình thường khi proxy tạo TCP connection mới. Nếu backend cần địa chỉ client, dùng header HTTP hoặc PROXY protocol theo cấu hình tin cậy. Không lấy header do nguồn không đáng tin gửi vào làm danh tính xác thực.

### Request bị xử lý hai lần sau timeout

Proxy gửi request, backend đã thực hiện side effect nhưng response bị mất hoặc upstream connection reset. Proxy retry request sang backend khác và thao tác lặp lại. Cần idempotency key, chính sách retry theo method/ngữ nghĩa và deadline tổng.

## 16. Những hiểu lầm thường gặp

- **TCP proxy chỉ chuyển tiếp cùng một TCP connection:** không đúng với TCP-terminating proxy; nó tạo hai TCP connection độc lập.
- **ACK từ proxy chứng minh backend nhận request:** không đúng. ACK thuộc leg client–proxy.
- **Client và backend dùng cùng sequence number:** không đúng. Mỗi leg có sequence space riêng.
- **Congestion window của hai leg giống nhau:** không đúng. Mỗi TCP connection có congestion control state riêng.
- **TCP termination đồng nghĩa TLS termination:** không đúng. Proxy có thể kết thúc TCP nhưng chuyển tiếp TLS payload nguyên vẹn.
- **NAT luôn là TCP proxy:** không đúng. NAT thông thường sửa tuple và duy trì mapping; TCP proxy là endpoint TCP ở hai phía.
- **Backend tự biết địa chỉ IP client gốc:** không đúng khi proxy tạo upstream connection; backend thường thấy địa chỉ proxy.
- **Retry upstream luôn an toàn:** không đúng. Backend có thể đã thực hiện side effect trước khi response bị mất.
- **FIN từ client có nghĩa phải đóng cả hai socket ngay:** không đúng. FIN chỉ đóng một chiều; proxy có thể cần half-close upstream rồi tiếp tục chuyển response.
- **RTT phía client đại diện RTT tới backend:** không đúng. Hai leg có RTT và congestion state riêng.
- **TLS thành công từ client tới proxy bảo đảm proxy xác minh backend:** không đúng. Upstream TLS cần trust và hostname verification riêng.

## 17. Ghi nhớ

- TCP-terminating proxy là endpoint TCP ở cả hai phía và tạo hai TCP connection độc lập.
- Hai leg có handshake, sequence number, ACK, retransmission, RTT, congestion window, receive window và buffer riêng.
- ACK client nhận từ proxy chỉ xác nhận proxy đã nhận byte ở TCP leg client-facing; không xác nhận backend xử lý.
- Proxy chuyển byte giữa các socket bằng input buffer và output queue; cần giới hạn bộ nhớ và áp dụng backpressure.
- Reverse proxy đại diện cho backend/service; forward proxy đại diện cho client.
- TCP termination và TLS termination là hai khái niệm riêng. TLS passthrough có thể giữ nguyên payload mã hóa dù TCP vẫn được kết thúc ở proxy.
- Backend thường thấy IP của proxy; HTTP forwarding headers hoặc PROXY protocol cần được cấu hình và tin cậy đúng cách.
- Timeout và retry giữa hai leg là chính sách proxy; retry có thể gây side effect trùng lặp.
- Half-close cần được chuyển tiếp đúng chiều; FIN từ một phía không tự động có nghĩa đóng cả hai leg.
- NAT, packet forwarding và TCP proxy là các cơ chế khác nhau; cần xác định mode thực tế của middlebox.
- Chẩn đoán phải quan sát cả leg client–proxy và proxy–backend, gồm handshake, RTT, retransmission, queue, timeout và FIN/RST.

Khi một ứng dụng đi qua TCP proxy, hãy coi client-facing và upstream là hai kết nối riêng. Đọc ACK, RTT, retransmission và lỗi theo đúng leg; kiểm tra queue và backpressure ở proxy; xác minh TLS và danh tính client theo từng ranh giới. Cách nhìn này giúp phân biệt lỗi mạng client–proxy, lỗi proxy, lỗi proxy–backend và lỗi nghiệp vụ ở backend.
