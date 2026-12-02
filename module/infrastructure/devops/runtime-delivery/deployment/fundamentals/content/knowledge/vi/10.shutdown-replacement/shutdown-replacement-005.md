# Kết nối dài hạn, phiên người dùng và giao thức giữ kết nối

Nhiều ứng dụng duy trì kết nối trong thời gian dài thay vì mở một kết nối mới cho từng thao tác. Ví dụ gồm WebSocket cho trò chuyện và cập nhật thời gian thực, Server-Sent Events (SSE) cho luồng sự kiện một chiều, gRPC streaming cho giao tiếp giữa dịch vụ, HTTP keep-alive để tái sử dụng kết nối và TCP connection cho các giao thức riêng. Những kết nối này có thể tồn tại lâu hơn một lần triển khai.

Khi thay thế phiên bản ứng dụng, việc tạo instance mới và chuyển lưu lượng chưa đủ để bảo đảm người dùng đang kết nối không bị gián đoạn. Hệ thống cần ngừng nhận kết nối mới ở instance cũ, cho các request hoặc stream đang hoạt động thời gian kết thúc, thông báo đóng kết nối theo giao thức và hỗ trợ client kết nối lại. Trạng thái phiên người dùng cũng cần tồn tại độc lập với vòng đời của một process để phiên có thể tiếp tục sau khi instance bị thay thế.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, chủ đề này kết nối chiến lược rollout với shutdown an toàn, điều phối lưu lượng và trải nghiệm người dùng sau phát hành.

## 1. Kết nối dài hạn là gì?

Kết nối dài hạn là một kênh giao tiếp được duy trì qua nhiều lần trao đổi dữ liệu hoặc trong một khoảng thời gian dài. Nó giúp giảm chi phí thiết lập kết nối lặp lại, hỗ trợ truyền dữ liệu liên tục và tạo trải nghiệm thời gian thực.

Một số dạng phổ biến:

- **HTTP keep-alive:** cho phép tái sử dụng một kết nối TCP cho nhiều request HTTP tuần tự hoặc theo quy tắc của phiên bản giao thức.
- **HTTP/2:** một kết nối TCP có thể mang nhiều stream độc lập, giúp multiplex nhiều request/response.
- **WebSocket:** tạo kênh hai chiều sau bước handshake HTTP; client và server có thể gửi frame trong suốt vòng đời kết nối.
- **Server-Sent Events (SSE):** server gửi một luồng sự kiện một chiều qua HTTP; client thường dùng cơ chế EventSource để kết nối lại.
- **gRPC streaming:** duy trì stream request hoặc response qua HTTP/2; stream có thể tồn tại lâu hơn một RPC thông thường.
- **TCP hoặc giao thức riêng:** giữ socket mở để truyền thông điệp theo framing và quy tắc do ứng dụng định nghĩa.

Kết nối dài hạn giúp giảm độ trễ và chi phí handshake, nhưng nó cũng tạo ra trạng thái gắn với một instance cụ thể. Nếu instance bị thay thế, socket đó không tự chuyển sang instance mới. Client cần nhận biết việc kết nối kết thúc, xác thực lại nếu cần và khôi phục trạng thái ứng dụng trên kết nối mới.

## 2. Phân biệt keep-alive, heartbeat và session

Ba khái niệm này thường xuất hiện cùng nhau nhưng giải quyết các vấn đề khác nhau.

| Khái niệm | Mục tiêu | Ví dụ |
|---|---|---|
| Connection keep-alive | Duy trì hoặc tái sử dụng kết nối ở tầng giao thức | HTTP persistent connection, TCP keepalive |
| Heartbeat / ping-pong | Kiểm tra đầu bên kia còn phản hồi và phát hiện kết nối bị treo | WebSocket Ping/Pong, gRPC keepalive ping, heartbeat của ứng dụng |
| User session | Lưu trạng thái xác thực và ngữ cảnh nghiệp vụ của người dùng | Session ID, access token, giỏ hàng, tiến trình workflow |

TCP keepalive thường dùng các probe ở tầng vận chuyển để phát hiện một peer không còn phản hồi sau một thời gian. Nó không chứng minh ứng dụng phía bên kia vẫn xử lý nghiệp vụ đúng. Heartbeat ở tầng ứng dụng có thể kiểm tra khả năng phản hồi của dịch vụ và giúp phát hiện kết nối bị ngắt theo quy tắc của giao thức.

HTTP keep-alive chủ yếu nói về việc tái sử dụng kết nối HTTP. Nó không phải là cơ chế lưu trạng thái người dùng. Tương tự, WebSocket Ping/Pong xác nhận khả năng phản hồi của peer, nhưng không tự bảo đảm dữ liệu phiên đã được lưu bền vững.

Session là trạng thái logic của người dùng hoặc client. Session có thể tiếp tục qua nhiều kết nối và nhiều instance nếu trạng thái được lưu ở nơi có vòng đời dài hơn process.

## 3. Vì sao kết nối dài hạn ảnh hưởng đến deployment?

Trong rolling update, blue-green hoặc thay thế VM/container, bộ điều phối thường tạo instance mới, chờ instance mới sẵn sàng rồi giảm hoặc dừng instance cũ. Với request ngắn, quá trình này có thể diễn ra nhanh: request mới chuyển sang instance mới, request đang chạy hoàn tất trên instance cũ.

Với kết nối dài hạn, request/stream có thể không kết thúc trong vài giây. Nếu instance cũ bị dừng ngay, người dùng có thể mất WebSocket, SSE hoặc gRPC stream. Một số hệ thống còn lưu session trong bộ nhớ của process cũ; khi process kết thúc, người dùng mất trạng thái đăng nhập hoặc tiến trình đang làm.

Các rủi ro thường gặp:

- Kết nối bị đóng đột ngột khi container hoặc VM bị thay thế.
- Client tự kết nối lại đồng loạt, tạo connection storm.
- Người dùng được định tuyến sang instance mới nhưng session chỉ tồn tại trong bộ nhớ instance cũ.
- Một stream đang truyền dữ liệu bị ngắt giữa chừng.
- Client gửi lại request sau reconnect và tạo tác động nghiệp vụ trùng.
- Load balancer giữ kết nối lâu hơn thời gian drain mà nền tảng cho phép.
- Instance cũ không thể shutdown vì có một số kết nối không bao giờ kết thúc.
- Phiên bản mới không hiểu định dạng session hoặc message do phiên bản cũ tạo ra.

Vì vậy, kế hoạch thay thế cần quản lý cả kết nối, trạng thái phiên và khả năng phục hồi của client.

## 4. Kiến trúc session: không phụ thuộc vào bộ nhớ của một instance

Nếu session chỉ được lưu trong bộ nhớ process, người dùng thường phải quay lại đúng instance đã tạo session. Khi instance bị thay thế, trạng thái có thể mất. Sticky session ở load balancer có thể giảm việc đổi instance trong thời gian bình thường, nhưng không biến bộ nhớ cục bộ thành nơi lưu trữ bền vững.

Một thiết kế dễ thay thế instance hơn thường tách session state ra khỏi process:

- **Session store dùng chung:** lưu session trong database, Redis hoặc một kho lưu trữ phù hợp.
- **Token có chữ ký:** token mang thông tin xác thực và claim cần thiết; server xác minh chữ ký và kiểm tra thời hạn, thu hồi hoặc trạng thái liên quan.
- **Stateful workflow store:** lưu tiến trình nghiệp vụ, checkpoint hoặc trạng thái giao dịch trong hệ thống bền vững.
- **Client-held state có kiểm soát:** chỉ lưu dữ liệu phù hợp ở client, bảo vệ tính toàn vẹn và không đưa bí mật nhạy cảm vào nơi không an toàn.

Không phải toàn bộ dữ liệu phiên đều nên được đặt trong token. Token lớn có thể làm tăng header, khó thu hồi và khiến dữ liệu cũ tồn tại đến hết thời hạn. Thông tin cần thay đổi hoặc thu hồi nhanh thường nên được lưu phía server hoặc tham chiếu qua session ID.

Một session store dùng chung cần có cơ chế TTL, gia hạn, thu hồi và kiểm soát truy cập. Nếu nhiều phiên bản ứng dụng cùng đọc/ghi, schema của session cần tương thích trong thời gian rollout.

## 5. Sticky session không thay thế session persistence

Sticky session (session affinity) là cơ chế cố gắng định tuyến các request từ cùng một client đến cùng một backend instance. Nó có thể hữu ích khi ứng dụng còn giữ một phần trạng thái cục bộ hoặc cần giữ một kết nối đến đúng instance.

Tuy nhiên, sticky session có giới hạn:

- Instance có thể bị lỗi hoặc bị thay thế.
- Load balancer có thể thay đổi thuật toán hoặc cookie affinity.
- Một người dùng có thể kết nối từ nhiều thiết bị.
- Kết nối dài hạn có thể tạo tải không cân bằng giữa các instance.
- Scale in hoặc rollout vẫn cần chuyển client khỏi instance cũ.
- Affinity không bảo đảm dữ liệu phiên tồn tại sau khi process bị dừng.

Vì vậy, hãy xem affinity là một lựa chọn định tuyến, còn session persistence là yêu cầu về vòng đời dữ liệu. Nếu ứng dụng cần trạng thái phiên bền vững, hãy lưu trạng thái đó trong kho dùng chung hoặc thiết kế cơ chế khôi phục phù hợp. Đừng dựa vào sticky session như cơ chế duy nhất để bảo toàn phiên người dùng.

## 6. Quy trình graceful shutdown và connection draining

Khi chuẩn bị thay thế một instance, hệ thống nên cho nó ngừng nhận công việc mới trước khi kết thúc process. Quy trình tổng quát:

1. Đánh dấu instance không còn sẵn sàng để nhận kết nối hoặc request mới.
2. Chờ bộ định tuyến và load balancer cập nhật danh sách backend.
3. Ngừng accept kết nối mới ở ứng dụng hoặc proxy.
4. Cho request đang xử lý và kết nối hiện hữu thời gian hoàn tất hoặc đóng có kiểm soát.
5. Gửi tín hiệu đóng theo giao thức để client biết cần kết nối lại.
6. Lưu checkpoint hoặc hoàn tất thao tác nghiệp vụ đang diễn ra.
7. Đóng session, socket, worker và kết nối đến dependency.
8. Kết thúc process trong giới hạn grace period.
9. Xác minh instance đã dừng và không còn nhận lưu lượng.

Connection draining là khoảng thời gian cho phép kết nối hoặc request hiện tại kết thúc sau khi backend bị loại khỏi pool nhận lưu lượng mới. Cơ chế cụ thể phụ thuộc load balancer, ingress, service mesh và giao thức. Một số hệ thống ngừng tạo kết nối mới nhưng vẫn giữ kết nối hiện tại; một số hệ thống có thể đóng kết nối sau deregistration delay.

Cần phối hợp readiness, deregistration delay, application drain timeout và termination grace period. Nếu grace period kết thúc trước drain deadline, nền tảng có thể buộc dừng process khi vẫn còn kết nối hoạt động.

~~~mermaid
sequenceDiagram
    participant Orchestrator as Orchestrator
    participant LB as Load balancer
    participant Old as Instance cũ
    participant Client as Client
    participant New as Instance mới
    Orchestrator->>New: Tạo và kiểm tra instance mới
    New-->>Orchestrator: Ready
    Orchestrator->>Old: Bắt đầu shutdown/drain
    Old->>LB: Báo NotReady / deregister
    LB-->>Old: Ngừng gửi kết nối mới
    Client->>Old: Tiếp tục stream hiện tại
    Old-->>Client: Gửi tín hiệu đóng có kiểm soát
    Client->>New: Kết nối lại và khôi phục session
    Old->>Orchestrator: Drain hoàn tất
    Orchestrator->>Old: Kết thúc instance cũ
~~~

Trình tự thực tế có thể khác nhau theo nền tảng. Đặc biệt, việc đánh dấu NotReady và cập nhật load balancer không nhất thiết diễn ra tức thời. Cần dành thời gian cho control plane truyền trạng thái và xác minh không còn kết nối mới đến instance cũ.

## 7. Đóng kết nối theo từng giao thức

Không có một tín hiệu đóng duy nhất phù hợp cho mọi loại kết nối.

### HTTP/1.1 keep-alive

Server có thể ngừng nhận request mới trên connection hoặc gửi chỉ thị Connection: close trong response phù hợp để báo client không tái sử dụng kết nối đó. Cần để request đang xử lý hoàn tất trong giới hạn drain. Proxy và load balancer có thể có chính sách riêng về idle timeout và connection reuse.

### HTTP/2 và gRPC

HTTP/2 hỗ trợ nhiều stream trên cùng một connection. Đóng connection ngay có thể làm gián đoạn nhiều RPC đang chạy. Graceful shutdown có thể dùng frame GOAWAY để báo peer không gửi stream mới trên connection đó, trong khi cho các stream đã được chấp nhận thời gian hoàn tất. gRPC cung cấp cơ chế graceful server shutdown dựa trên hành vi HTTP/2; cần kiểm tra deadline và hành vi client của thư viện đang dùng.

### WebSocket

WebSocket có handshake và close handshake riêng. Server có thể gửi Close frame với mã phù hợp, chẳng hạn 1001 Going Away, để báo endpoint sắp ngừng hoạt động. Client nên xử lý close event, đợi một khoảng ngắn có giới hạn và kết nối lại đến endpoint hiện hành. Nếu server đóng TCP đột ngột, client có thể chỉ thấy lỗi mạng chung và không biết có nên thử resume hay không.

### Server-Sent Events

SSE chạy trên một response HTTP dài. Server có thể kết thúc response để client phát hiện stream đã đóng. EventSource thường tự kết nối lại; header Last-Event-ID và trường id của event có thể giúp server tiếp tục từ vị trí phù hợp nếu ứng dụng lưu lịch sử sự kiện. Cần thiết kế retention và xử lý event trùng.

### TCP hoặc giao thức riêng

Ứng dụng cần định nghĩa thông điệp shutdown, giới hạn drain và cách client reconnect. TCP FIN đóng kết nối theo cách có trật tự ở tầng vận chuyển nhưng không tự cho biết ứng dụng đã xử lý message cuối hay chưa. Giao thức riêng nên có framing, acknowledgement, sequence number hoặc checkpoint phù hợp với yêu cầu dữ liệu.

## 8. Heartbeat, ping/pong và idle timeout

Các thành phần mạng thường có idle timeout: nếu không thấy dữ liệu trong một khoảng thời gian, proxy, firewall hoặc load balancer có thể đóng kết nối. Với kết nối dài hạn ít dữ liệu, client và server có thể không biết kết nối đã bị thiết bị trung gian xóa.

Heartbeat giúp phát hiện kết nối không còn hoạt động và có thể giữ kết nối qua một số thiết bị trung gian. Tuy nhiên, phải cấu hình dựa trên timeout ngắn nhất trên toàn tuyến:

- Client timeout.
- Server timeout.
- Load balancer idle timeout.
- Ingress hoặc reverse proxy timeout.
- Firewall/NAT timeout.
- Service mesh connection idle timeout.
- Timeout riêng của giao thức hoặc thư viện.

Chu kỳ heartbeat cần ngắn hơn idle timeout cần vượt qua, có khoảng dự phòng cho jitter và tải. Không nên gửi heartbeat quá thường xuyên vì hàng nghìn kết nối có thể tạo ra lưu lượng và công việc kiểm tra đáng kể.

Cần phân biệt TCP keepalive và heartbeat ứng dụng. TCP keepalive có thể phát hiện peer mất kết nối ở tầng vận chuyển nhưng thường có chu kỳ mặc định dài và không phản ánh trạng thái nghiệp vụ. Ping/pong ở tầng ứng dụng có thể được cấu hình sát với SLA hơn, nhưng vẫn cần timeout và chính sách reconnect rõ ràng.

Nếu heartbeat không nhận phản hồi, client cần đóng kết nối đã hỏng và thử kết nối lại theo chính sách. Tránh giữ một socket nửa mở trong thời gian quá lâu.

## 9. Reconnect có kiểm soát và tránh connection storm

Khi một instance bị thay thế, nhiều client có thể cùng nhận tín hiệu đóng và lập tức kết nối lại. Nếu hàng chục nghìn client thực hiện reconnect cùng lúc, backend mới có thể bị quá tải ngay khi khởi động.

Dùng exponential backoff và jitter để phân tán thời điểm thử lại. Một chính sách phổ biến là tăng dần khoảng chờ sau mỗi lần thất bại, giới hạn ở một mức tối đa và thêm độ ngẫu nhiên. Cũng cần:

- Giới hạn số lần retry trong một khoảng thời gian.
- Reset backoff sau khi kết nối ổn định đủ lâu.
- Tôn trọng Retry-After hoặc tín hiệu retry của server nếu giao thức hỗ trợ.
- Giới hạn số kết nối mới mỗi client.
- Dùng circuit breaker hoặc client-side rate limit khi backend quá tải.
- Phân tán reconnect theo thời gian thay vì dùng cùng một chu kỳ cố định.
- Giữ timeout kết nối hữu hạn và giải phóng socket cũ trước khi thử lại.

Không nên retry vô hạn với tốc độ cao. Khi dịch vụ chưa sẵn sàng, client cần tiếp tục chờ theo backoff hoặc hiển thị trạng thái tạm thời cho người dùng.

## 10. Khôi phục stream và tránh xử lý message trùng

Kết nối lại chỉ khôi phục kênh truyền thông; nó không tự khôi phục vị trí dữ liệu đã trao đổi. Với stream hoặc consumer, cần một cơ chế resume:

- Sequence number hoặc offset cho message.
- Event ID và checkpoint đã xác nhận.
- Last-Event-ID đối với SSE khi ứng dụng hỗ trợ.
- Resume token có thời hạn và gắn với người dùng/session.
- Acknowledgement sau khi client hoặc server đã xử lý message.
- Idempotency key cho thao tác nghiệp vụ có thể được gửi lại.

Ví dụ, một client nhận các sự kiện có sequence 100, 101 và 102 rồi mất kết nối trước khi xác nhận 102. Khi reconnect, client có thể yêu cầu tiếp tục từ checkpoint 101. Server có thể gửi lại 102; client phải xử lý lặp an toàn hoặc xác nhận message theo đúng giao thức.

Không thể luôn bảo đảm exactly-once chỉ bằng reconnect. Nhiều hệ thống thực tế cung cấp at-least-once delivery; ứng dụng cần chấp nhận message trùng và thiết kế idempotent. Với request tạo thanh toán, đơn hàng hoặc tác động không thể đảo ngược, không gửi lại mù quáng sau khi mất kết nối. Dùng idempotency key hoặc truy vấn trạng thái giao dịch trước khi retry.

## 11. Tương thích session giữa các phiên bản ứng dụng

Trong rolling deployment, phiên bản cũ và mới có thể cùng chạy trong một khoảng thời gian. Cả hai có thể đọc và ghi session state dùng chung. Nếu phiên bản mới đổi cấu trúc session mà phiên bản cũ không hiểu, người dùng có thể bị mất phiên hoặc gặp lỗi khi được định tuyến sang instance khác.

Một số nguyên tắc:

- Thay đổi schema session theo hướng tương thích ngược.
- Thêm field mới trước, triển khai code có thể đọc cả schema cũ và mới, rồi mới ngừng ghi field cũ.
- Dùng version trong session payload nếu có thay đổi không tương thích.
- Không lưu object phụ thuộc trực tiếp vào class hoặc runtime nội bộ nếu nhiều phiên bản cần đọc.
- Có TTL và chính sách hết hạn cho session cũ.
- Kiểm thử session được tạo bởi phiên bản cũ khi đọc bằng phiên bản mới và ngược lại trong giai đoạn chuyển tiếp.
- Nếu cần chuyển đổi dữ liệu session, thực hiện migration có kiểm soát và có thể rollback.

Token xác thực cũng có vòng đời riêng. Khi thay khóa ký, cần hỗ trợ giai đoạn overlap để token hợp lệ được xác minh trong thời gian chuyển tiếp, sau đó mới thu hồi khóa cũ theo chính sách. Không nên làm mất khả năng xác minh token còn hạn chỉ vì một rollout.

## 12. Cấu hình timeout và drain budget

Thời gian drain cần dựa trên đặc tính của request và kết nối. Một API request thông thường có thể hoàn tất trong vài giây, nhưng WebSocket hoặc gRPC stream có thể kéo dài hàng giờ. Không thể đặt một grace period vô hạn để chờ mọi kết nối tự đóng.

Cần định nghĩa:

- **Maximum request duration:** thời gian tối đa cho một request thông thường.
- **Maximum stream lifetime:** thời gian tối đa cho một stream trước khi yêu cầu reconnect.
- **Idle timeout:** thời gian không có dữ liệu trước khi đóng kết nối.
- **Heartbeat interval/timeout:** chu kỳ gửi và thời gian chờ phản hồi.
- **Load balancer deregistration delay:** khoảng thời gian cho backend ngừng nhận kết nối mới và drain kết nối hiện tại.
- **Application drain deadline:** thời gian ứng dụng chờ request/stream kết thúc.
- **Termination grace period:** thời gian nền tảng cho process kết thúc trước khi buộc dừng.

Một cấu hình hợp lý cần bảo đảm application drain deadline và cleanup nằm trong termination grace period, đồng thời tính cả thời gian propagation để load balancer ngừng gửi kết nối mới. Nếu stream có thể kéo dài hơn drain budget, server cần gửi tín hiệu đóng có kiểm soát và client cần có resume protocol.

Đặt maximum stream lifetime có thể giúp phân phối kết nối đều giữa các instance và cho phép rollout diễn ra tự nhiên. Client cần reconnect trước hoặc sau khi hết tuổi kết nối theo một cách có backoff và resume state.

## 13. Bảo vệ request và công việc đang xử lý

Không phải kết nối nào cũng có thể đóng ngay. Trước khi shutdown, ứng dụng nên phân biệt:

- Request đã hoàn tất.
- Request đang xử lý có thể kết thúc trong drain deadline.
- Request có thể hủy an toàn.
- Request có side effect đã commit hoặc chưa rõ kết quả.
- Stream có thể resume bằng checkpoint.
- Công việc nền cần được trả lại queue hoặc lưu checkpoint.

Đối với consumer, cần ngừng nhận message mới trước khi kết thúc process, hoàn tất hoặc từ chối acknowledgement cho message đang xử lý tùy semantics của queue. Nếu process bị dừng trước khi ack, message có thể được giao lại. Handler phải idempotent để tránh tạo side effect trùng.

Đối với HTTP request, client có thể nhận lỗi khi kết nối bị đóng. Nếu request có tác động nghiệp vụ, client cần biết liệu request đã được xử lý hay chưa. Có thể dùng idempotency key và endpoint truy vấn trạng thái thay vì gửi lại một yêu cầu mới với ID khác.

## 14. Quan sát kết nối và phiên người dùng

Để đánh giá rollout có làm gián đoạn người dùng hay không, cần theo dõi cả chỉ số kết nối và chỉ số nghiệp vụ:

- Số kết nối hiện hoạt theo instance, protocol và phiên bản.
- Số kết nối mới mỗi giây và tỷ lệ handshake thành công.
- Số lần đóng kết nối theo mã hoặc nguyên nhân.
- Thời gian drain trung bình, p95 và p99.
- Số stream bị kết thúc do shutdown.
- Tỷ lệ reconnect thành công và thời gian phục hồi phiên.
- Số reconnect bị retry hoặc throttling.
- Session lookup latency và tỷ lệ session không tìm thấy.
- Số message phát lại, trùng hoặc bị mất checkpoint.
- Request lỗi và giao dịch chưa rõ kết quả trong giai đoạn rollout.

Log nên có connection ID, session ID dạng đã che/ẩn danh, user/tenant reference phù hợp, instance ID, release version và close reason. Không ghi token, cookie, dữ liệu cá nhân hoặc nội dung message nhạy cảm vào log.

Có thể dùng trace hoặc correlation ID để nối handshake, reconnect và các request nghiệp vụ sau đó. Điều này giúp phân biệt người dùng chủ động đóng tab với kết nối bị ngắt do instance shutdown.

## 15. Ví dụ: thay thế dịch vụ WebSocket trong rolling deployment

Giả sử một dịch vụ thông báo dùng WebSocket để đẩy cập nhật trạng thái đơn hàng. Khi phát hành phiên bản mới:

1. Bộ điều phối tạo instance mới từ artifact mới.
2. Startup và readiness probe xác nhận instance mới có thể nhận kết nối.
3. Load balancer bắt đầu đưa kết nối mới đến instance mới.
4. Instance cũ bị đánh dấu NotReady và bắt đầu drain.
5. Server cũ gửi thông báo đóng WebSocket với mã phù hợp, chẳng hạn 1001 Going Away.
6. Client nhận close event, giữ session token và checkpoint cuối cùng.
7. Client reconnect với exponential backoff và jitter đến endpoint hiện tại.
8. Instance mới xác thực session, đọc trạng thái từ session store dùng chung và tiếp tục gửi sự kiện từ checkpoint.
9. Client bỏ qua event đã xử lý hoặc xử lý trùng an toàn bằng event ID.
10. Khi không còn kết nối hoặc công việc cần drain, instance cũ đóng tài nguyên và kết thúc.

Nếu client reconnect quá sớm trong khi instance mới chưa sẵn sàng, nó có thể nhận lỗi tạm thời. Vì vậy, readiness và routing cần được xác minh trước khi bắt đầu drain hàng loạt. Nếu client không hỗ trợ resume, người dùng có thể cần tải lại trạng thái hiện tại qua API sau khi kết nối lại.

## 16. Checklist trước khi thay thế instance

Trước rollout:

- [ ] Xác định các giao thức có kết nối dài hạn và giới hạn vòng đời của chúng.
- [ ] Session state không phụ thuộc duy nhất vào bộ nhớ của instance sắp thay thế.
- [ ] Schema session và token tương thích trong thời gian chạy song song nhiều phiên bản.
- [ ] Client hỗ trợ reconnect, backoff, jitter và resume nếu cần.
- [ ] Các thao tác nghiệp vụ có idempotency hoặc cơ chế truy vấn trạng thái.
- [ ] Load balancer, ingress và service mesh có cấu hình drain phù hợp.
- [ ] Readiness có thể loại instance cũ khỏi kết nối mới.
- [ ] Heartbeat và idle timeout được phối hợp trên toàn tuyến.
- [ ] Drain deadline nằm trong termination grace period.

Trong khi rollout:

- [ ] Instance mới đã Ready trước khi chuyển kết nối mới.
- [ ] Instance cũ ngừng nhận kết nối mới.
- [ ] Client nhận tín hiệu đóng theo giao thức.
- [ ] Request, stream và message đang xử lý được hoàn tất hoặc checkpoint.
- [ ] Reconnect rate không tạo connection storm.
- [ ] Theo dõi số kết nối còn lại và thời gian drain.

Sau rollout:

- [ ] Không còn kết nối hoặc worker ngoài dự kiến trên instance cũ.
- [ ] Session tiếp tục hoạt động trên phiên bản mới.
- [ ] Client reconnect và resume thành công.
- [ ] Không mất hoặc xử lý trùng sự kiện ngoài khả năng kiểm soát.
- [ ] Request nghiệp vụ quan trọng được xác minh.
- [ ] Metrics, logs và close reason không cho thấy gián đoạn bất thường.
- [ ] Instance cũ đã kết thúc và tài nguyên được thu hồi.

## Kết luận

Kết nối dài hạn và session người dùng có vòng đời riêng, có thể kéo dài qua nhiều lần triển khai. Khi thay thế instance, cần ngừng nhận kết nối mới, drain request và stream hiện tại, đóng theo đúng giao thức, lưu trạng thái phiên ở nơi bền vững và hỗ trợ client reconnect có kiểm soát. Keep-alive, heartbeat và session giải quyết các vấn đề khác nhau; sticky session không thay thế session persistence. Kết hợp timeout hợp lý, resume checkpoint, idempotency, quan sát kết nối và graceful shutdown giúp rollout giảm gián đoạn và giữ trải nghiệm người dùng ổn định.
