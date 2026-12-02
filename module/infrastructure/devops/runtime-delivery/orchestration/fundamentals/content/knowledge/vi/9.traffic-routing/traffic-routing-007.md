# Đánh giá phiên có trạng thái, kết nối dài và giới hạn thời gian chờ

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, định tuyến lưu lượng không chỉ là chọn một Pod backend cho mỗi kết nối. Ứng dụng có thể duy trì phiên đăng nhập, giỏ hàng hoặc trạng thái hội thoại; client cũng có thể giữ kết nối trong thời gian dài bằng WebSocket, HTTP keep-alive hoặc gRPC streaming. Những đặc điểm này ảnh hưởng tới cách cân bằng tải, lựa chọn backend, cấu hình timeout và cập nhật workload.

Một thiết kế tốt cần phân biệt trạng thái phiên với kết nối mạng. Phiên là trạng thái nghiệp vụ gắn với người dùng hoặc một luồng công việc; kết nối là đường truyền giữa client và server tại một thời điểm. Sticky session có thể đưa các request tiếp theo về cùng backend, nhưng không thay thế lưu trữ trạng thái bền vững. Kết nối dài có thể giữ backend trong thời gian lâu, nhưng vẫn có thể bị ngắt khi Pod bị thay thế hoặc một lớp proxy đạt idle timeout. Timeout ở client, gateway, proxy và ứng dụng cần phối hợp để lỗi được trả về có kiểm soát.

## 1. Phân biệt phiên ứng dụng và kết nối mạng

Một phiên ứng dụng (application session) là tập trạng thái liên quan tới một người dùng hoặc một quy trình. Ví dụ, phiên mua hàng có thể chứa danh tính người dùng, giỏ hàng, bước thanh toán và lựa chọn giao hàng. Ứng dụng có thể nhận diện phiên bằng cookie chứa session ID, token hoặc một định danh do client gửi.

Kết nối mạng (connection) là kênh truyền giữa hai đầu, thường được biểu diễn bằng TCP connection hoặc một luồng logic trên HTTP/2. Kết nối có thể được tái sử dụng cho nhiều request; ngược lại, cùng một phiên ứng dụng có thể đi qua nhiều kết nối khác nhau khi client đổi mạng, reconnect hoặc mở tab mới.

| Khái niệm | Ví dụ | Vòng đời |
|---|---|---|
| Phiên ứng dụng | Session đăng nhập, giỏ hàng, tiến trình checkout | Có thể tồn tại qua nhiều request và nhiều kết nối, tùy TTL và chính sách ứng dụng |
| TCP connection | Kết nối từ client tới gateway hoặc từ proxy tới Pod | Tồn tại từ lúc bắt tay tới khi đóng hoặc bị reset/timeout |
| HTTP keep-alive | Một TCP connection được tái sử dụng cho nhiều HTTP request | Kết thúc khi một phía đóng hoặc timeout/chính sách connection age có hiệu lực |
| WebSocket | Kênh hai chiều sau HTTP Upgrade | Có thể kéo dài lâu và trao đổi dữ liệu theo frame |
| gRPC stream | Một RPC stream chạy trên HTTP/2 | Có thể giữ lâu, gửi nhiều message theo hai chiều tùy kiểu RPC |

Không nên lưu toàn bộ trạng thái phiên chỉ trong bộ nhớ của một Pod nếu request tiếp theo có thể được định tuyến tới Pod khác hoặc Pod hiện tại có thể bị thay thế. Khi đó, ứng dụng cần kho trạng thái dùng chung hoặc cơ chế khôi phục phiên tương đương.

## 2. Phiên có trạng thái và vấn đề khi cân bằng tải

Giả sử một dịch vụ web có ba Pod backend. Request đăng nhập của người dùng được xử lý bởi Pod A và session được lưu trong bộ nhớ của Pod A. Request tiếp theo được load balancer gửi tới Pod B. Nếu Pod B không có session đó, người dùng có thể bị xem như chưa đăng nhập, giỏ hàng biến mất hoặc quy trình nghiệp vụ bị khởi động lại.

Vấn đề xuất phát từ việc trạng thái phiên gắn với một instance cụ thể, trong khi nhóm Pod được điều phối có thể thay đổi số lượng và địa chỉ. Kubernetes có thể thay thế Pod, rollout phiên bản hoặc scheduling Pod lên node khác. Vì thế, thiết kế session cần tính tới việc request tiếp theo có thể tới bất kỳ backend phù hợp nào.

Có hai hướng phổ biến:

- **Lưu trạng thái bên ngoài Pod:** session được lưu trong Redis, database hoặc một kho trạng thái dùng chung. Mọi replica có thể đọc/ghi trạng thái theo cùng một định danh. Đây thường là cách phù hợp khi cần scale ngang và thay thế Pod linh hoạt.
- **Giữ phiên ở cùng backend (sticky session):** cơ chế định tuyến cố gắng gửi các request tiếp theo của cùng client hoặc cùng session về backend trước đó. Cách này có thể giảm việc chia sẻ trạng thái, nhưng làm tăng phụ thuộc vào backend và không bảo đảm phiên tồn tại khi Pod bị xóa.

Hai hướng có thể kết hợp: sticky routing giảm việc đổi backend trong điều kiện bình thường, còn kho trạng thái dùng chung bảo đảm phiên vẫn có thể khôi phục khi backend thay đổi.

## 3. Sticky session ở các lớp khác nhau

Sticky session (session affinity) là cách giữ các request của một client hoặc phiên gắn với cùng backend trong một khoảng thời gian. Kubernetes Service hỗ trợ session affinity theo địa chỉ IP client bằng `sessionAffinity: ClientIP`.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-web
spec:
  type: ClusterIP
  selector:
    app: legacy-web
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Trong ví dụ, Service cố gắng gửi kết nối từ cùng một client IP tới cùng một endpoint trong thời gian affinity được cấu hình. Cơ chế này hữu ích với ứng dụng cũ lưu session trong bộ nhớ backend, nhưng có một số giới hạn:

- Nhiều người dùng có thể đi qua cùng NAT hoặc proxy và xuất hiện với cùng source IP; họ có thể bị gom về một backend.
- Nếu client IP thay đổi do mạng di động, VPN hoặc proxy, client có thể được đưa tới backend khác.
- Nếu Pod backend bị xóa, không Ready hoặc không còn endpoint, affinity không thể giữ Pod đó sống; request sẽ cần backend khác.
- Affinity ở Service dựa trên client IP, không đọc cookie hay hiểu danh tính người dùng.
- Phân bố tải có thể mất cân bằng nếu một số client tạo lưu lượng lớn hoặc nhiều người dùng chia sẻ một IP.

Ở tầng HTTP, Ingress controller hoặc Gateway implementation có thể hỗ trợ sticky cookie, consistent hashing hoặc chính sách chọn backend dựa trên header. Đây là khả năng phụ thuộc sản phẩm và cấu hình cụ thể; Kubernetes Ingress API cơ bản không định nghĩa một trường sticky-cookie dùng chung cho mọi controller. Khi chọn giải pháp, cần kiểm tra cách nó tạo cookie, thời hạn affinity, hành vi khi backend biến mất và khả năng tương thích với nhiều replica.

## 4. Vì sao sticky session không thay thế kho trạng thái dùng chung?

Sticky session chỉ điều khiển nơi request được gửi tới. Nó không sao chép session giữa các Pod, không bảo đảm dữ liệu được lưu bền vững và không phục hồi trạng thái khi backend bị mất.

Ví dụ, người dùng đang ở Pod A và session được lưu trong RAM. Khi Pod A bị OOMKilled, rollout hoặc node bị lỗi, Pod A biến mất. Sticky routing không thể định tuyến tới một instance không còn tồn tại. Request tiếp theo phải tới backend khác; nếu session không được lưu ở nơi dùng chung, ứng dụng sẽ mất trạng thái.

Một mô hình phổ biến là cookie chỉ mang session ID ngẫu nhiên, còn dữ liệu session nằm trong Redis hoặc database:

```text
Client
  | Cookie: session_id=<opaque-id>
  v
Ingress / Gateway
  | Chọn một Pod API
  v
Pod API
  | Đọc/ghi session theo session_id
  v
Session store dùng chung (Redis / database)
```

Cookie nên được cấu hình an toàn theo nhu cầu ứng dụng, ví dụ `Secure`, `HttpOnly` và `SameSite` phù hợp. Session ID cần khó đoán, có TTL và được xoay vòng khi đăng nhập hoặc thay đổi quyền. Không đưa dữ liệu nhạy cảm trực tiếp vào cookie nếu chưa có cơ chế bảo vệ và xác minh phù hợp.

Kho trạng thái dùng chung cũng cần được thiết kế cho lỗi và tải: xác định TTL, eviction policy, replication, backup, giới hạn kết nối và cách ứng dụng xử lý khi session store tạm thời không sẵn sàng. Nếu session store là dependency bắt buộc mà bị lỗi, mọi replica API có thể cùng gặp sự cố dù routing vẫn hoạt động.

## 5. Kết nối ngắn và kết nối dài

Với HTTP request ngắn, client gửi request, nhận response rồi có thể đóng kết nối hoặc tái sử dụng TCP connection. Load balancer L7 có thể chọn backend theo từng request; proxy có thể giữ một pool kết nối tới backend để giảm chi phí bắt tay.

Với kết nối dài, một kết nối hoặc stream có thể tồn tại từ vài phút tới nhiều giờ. Ví dụ:

- WebSocket dùng cho chat, thông báo thời gian thực hoặc dashboard cập nhật liên tục.
- gRPC streaming dùng cho telemetry, event stream hoặc giao tiếp hai chiều.
- HTTP keep-alive giữ TCP connection để tái sử dụng cho nhiều request.
- Server-Sent Events (SSE) giữ response mở để server gửi event liên tục.
- TCP session của giao thức riêng có thể giữ kết nối lâu giữa client và backend.

Một L4 load balancer thường chọn backend khi tạo connection và giữ connection đó gắn với backend trong suốt vòng đời kết nối. L7 proxy có thể định tuyến request theo host/path/header, nhưng với WebSocket hoặc stream, sau khi upgrade hoặc bắt đầu stream thì luồng thường gắn với backend đã chọn cho tới khi đóng. Không nên giả định mỗi message trong cùng một WebSocket sẽ được phân phối lại cho Pod khác.

Kết nối dài làm tăng số connection đồng thời, file descriptor, bộ nhớ cho mỗi connection, buffer, state của proxy và tài nguyên của ứng dụng. Cần đặt giới hạn connection, theo dõi số connection active và kiểm thử hành vi khi nhiều client kết nối lâu cùng lúc.

## 6. WebSocket, gRPC streaming và keep-alive

WebSocket bắt đầu bằng HTTP handshake rồi chuyển sang kênh hai chiều. Sau khi kết nối được thiết lập, các frame được trao đổi trên cùng connection. Nếu một proxy hoặc load balancer đóng connection do idle timeout, ứng dụng cần phát hiện và reconnect. Heartbeat hoặc ping/pong có thể giúp phát hiện peer mất kết nối và giữ luồng hoạt động qua một số thiết bị mạng.

gRPC chạy trên HTTP/2. Một TCP connection có thể chứa nhiều stream, và một RPC streaming có thể gửi/nhận nhiều message trong thời gian dài. Cần phân biệt HTTP/2 connection keepalive với deadline của từng RPC: keepalive kiểm tra connection còn hoạt động, còn deadline giới hạn thời gian một RPC được phép chạy. Keepalive ping quá dày có thể bị server hoặc proxy từ chối; cấu hình cần phù hợp chính sách hai đầu và hạ tầng trung gian.

Với SSE hoặc response streaming, server giữ response mở. Nếu proxy buffer response hoặc có timeout đọc quá ngắn, event có thể tới client chậm hoặc connection bị đóng. Cần kiểm tra cấu hình buffering, flush interval, idle timeout và heartbeat theo controller/gateway đang dùng.

## 7. Các loại timeout cần phân biệt

Không có một timeout duy nhất áp dụng cho toàn bộ đường đi. Một request có thể đi qua client, DNS, load balancer, Ingress/Gateway, Service, proxy sidecar và ứng dụng. Mỗi lớp có thể có giới hạn riêng.

| Loại timeout | Ý nghĩa | Khi quá ngắn có thể gây ra |
|---|---|---|
| DNS timeout | Thời gian chờ phân giải tên | Client báo lỗi phân giải dù backend vẫn khỏe |
| Connect timeout | Thời gian thiết lập TCP connection | Kết nối thất bại khi mạng/backend chậm hoặc backlog cao |
| TLS handshake timeout | Thời gian hoàn tất bắt tay TLS | Kết nối HTTPS bị đóng trước khi gửi request |
| Request/response timeout | Tổng thời gian chờ xử lý request hoặc nhận response | Request dài bị hủy dù backend vẫn đang làm việc |
| Backend/upstream timeout | Thời gian proxy chờ backend phản hồi hoặc hoàn tất trao đổi | Gateway trả lỗi timeout hoặc đóng kết nối upstream |
| Idle timeout | Thời gian connection không có dữ liệu trước khi bị đóng | WebSocket, SSE hoặc stream im lặng bị ngắt |
| Keep-alive timeout | Thời gian giữ connection nhàn rỗi để tái sử dụng | Connection bị đóng giữa các request hoặc trước lần tái sử dụng |
| Maximum connection age | Tuổi tối đa của connection | Connection dài bị xoay vòng định kỳ |
| Application deadline | Hạn xử lý mà ứng dụng chấp nhận cho một request/RPC | Ứng dụng hủy công việc khi đã quá hạn |

Request timeout và idle timeout không giống nhau. Một request có thể đang hoạt động liên tục nhưng kéo dài hơn request timeout; một WebSocket có thể không có dữ liệu trong một khoảng thời gian và bị đóng bởi idle timeout dù không có request HTTP mới.

## 8. Phối hợp timeout theo một ngân sách chung

Timeout của các lớp cần được đặt theo quan hệ để lớp ngoài có thời gian nhận và trả lỗi từ lớp trong. Ví dụ minh họa cho một API request:

| Lớp | Timeout ví dụ |
|---|---:|
| Backend xử lý request | 20 giây |
| Gateway chờ upstream | 25 giây |
| Client chờ response | 30 giây |

Với cách đặt này, backend có cơ hội kết thúc hoặc trả lỗi trước khi gateway hết thời gian; gateway còn thời gian trả response trước khi client bỏ cuộc. Đây là ví dụ đơn giản, cần cộng thêm thời gian kết nối, TLS, queueing và truyền dữ liệu khi thiết kế ngân sách thực tế.

Nếu client timeout sau 10 giây nhưng gateway chờ backend 60 giây, client có thể bỏ kết nối trong khi backend vẫn tiếp tục xử lý. Điều này gây lãng phí tài nguyên và có thể dẫn tới request retry trùng lặp. Nếu backend timeout ngắn hơn yêu cầu nghiệp vụ, thao tác hợp lệ có thể bị hủy giữa chừng.

Với hệ thống phân tán, nên truyền deadline hoặc thời gian còn lại qua các service call thay vì mỗi service tự bắt đầu một timeout độc lập. Nếu request còn 8 giây, service downstream không nên bắt đầu công việc có thể kéo dài 30 giây. Khi deadline hết, ứng dụng cần hủy hoặc dừng chờ dependency theo cách an toàn.

## 9. Timeout và retry phải được thiết kế cùng nhau

Timeout không chứng minh thao tác phía server chưa xảy ra. Client có thể mất response sau khi backend đã ghi dữ liệu thành công. Nếu client retry một thao tác không idempotent, ví dụ tạo đơn hàng hoặc trừ tiền, nghiệp vụ có thể được thực hiện hai lần.

Khi thiết kế retry:

- Chỉ retry lỗi có khả năng tạm thời và còn trong deadline tổng thể.
- Dùng idempotency key hoặc transaction để tránh thực hiện lặp thao tác nghiệp vụ.
- Dùng exponential backoff và jitter để tránh nhiều client retry đồng thời.
- Giới hạn số lần retry và tổng thời gian retry.
- Tránh retry đồng thời ở nhiều lớp mà không có ngân sách chung, vì có thể khuếch đại tải.
- Phân biệt lỗi connect trước khi request được gửi với timeout sau khi backend có thể đã xử lý request.

Với WebSocket/gRPC stream, reconnect không đồng nghĩa khôi phục được message đã trao đổi. Ứng dụng có thể cần sequence number, cursor, offset hoặc resume token để client yêu cầu tiếp tục từ vị trí đã xác nhận gần nhất. Các thao tác gửi message cũng cần idempotency hoặc acknowledgement phù hợp.

## 10. Timeout ở Ingress, Gateway và Service

Kubernetes Service cung cấp địa chỉ truy cập và chọn backend, nhưng không định nghĩa một request timeout chung cho mọi giao thức. Ingress controller thường có cấu hình timeout riêng; các annotation và tên trường có thể khác nhau giữa NGINX, HAProxy, Traefik và các implementation khác. Cần tra tài liệu đúng controller đang chạy và xác nhận giá trị thực tế sau khi cấu hình.

Gateway API có các trường timeout cho HTTPRoute ở những phiên bản và implementation hỗ trợ tương ứng, ví dụ timeout tổng của request và timeout chờ backend. Khả năng hỗ trợ và cách áp dụng có thể khác nhau giữa các Gateway implementation; cần kiểm tra conformance, phiên bản CRD và tài liệu nhà cung cấp trước khi dùng trong production.

Ví dụ khái niệm về HTTPRoute với timeout request:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: reports
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - reports.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api
      timeouts:
        request: 45s
        backendRequest: 35s
      backendRefs:
        - name: reports-api
          port: 8080
```

Ví dụ trên cần Gateway implementation hỗ trợ các trường timeout được khai báo. Nếu cluster chưa hỗ trợ hoặc CRD khác phiên bản, manifest có thể bị từ chối hoặc trường không có hiệu lực. Đối với Ingress, không sao chép annotation timeout giữa các controller khác nhau mà không kiểm tra tài liệu.

## 11. Kết nối dài khi rollout hoặc Pod bị thay thế

Khi Deployment rollout hoặc scale down, Pod cũ có thể bị đánh dấu terminating và loại khỏi endpoint sẵn sàng phục vụ thông thường. Điều này giúp hạn chế kết nối mới tới Pod cũ, nhưng không đảm bảo mọi kết nối hiện hữu đã kết thúc. Một TCP connection, WebSocket hoặc gRPC stream đang mở có thể vẫn gắn với Pod cũ cho tới khi ứng dụng hoặc proxy đóng nó.

Nếu Pod bị dừng trước khi stream hoàn tất, client sẽ nhận disconnect/reset hoặc lỗi RPC. Ứng dụng cần hỗ trợ reconnect, backoff và phục hồi trạng thái nếu yêu cầu nghiệp vụ cần tiếp tục phiên. Phía server nên có graceful shutdown: ngừng nhận connection/stream mới, thông báo hoặc drain stream hiện hữu, hoàn tất công việc trong thời gian được cấp rồi thoát.

Các yếu tố cần phối hợp:

- Readiness phải chuyển Pod sang không sẵn sàng trước hoặc khi bắt đầu drain.
- EndpointSlice và data plane cần thời gian cập nhật; proxy có thể vẫn có connection đang tồn tại.
- `terminationGracePeriodSeconds` phải đủ cho quá trình drain mà ứng dụng hỗ trợ.
- Gateway/load balancer cần có cơ chế connection draining hoặc deregistration phù hợp.
- Client cần reconnect có backoff và khôi phục session/stream từ trạng thái đã lưu.
- Với stream không thể di chuyển, cần xác định rõ cách kết thúc và khởi tạo stream mới.

## 12. Ví dụ cấu hình cho dịch vụ có phiên và WebSocket

Một ứng dụng chat có thể gồm API stateless, session store dùng chung và endpoint WebSocket. Service đưa request tới các Pod API; Gateway xử lý TLS và WebSocket upgrade. Cookie có thể dùng để nhận diện session, nhưng dữ liệu hội thoại và trạng thái đăng nhập được lưu trong kho dùng chung.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: chat-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: chat-api
  template:
    metadata:
      labels:
        app: chat-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: ghcr.io/example/chat-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
---
apiVersion: v1
kind: Service
metadata:
  name: chat-api
spec:
  selector:
    app: chat-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Endpoint `/internal/drain` là logic do ứng dụng cung cấp. Khi được gọi, ứng dụng có thể đánh dấu draining, từ chối connection mới và cho stream đang mở một khoảng thời gian hoàn tất. Readiness phản ánh trạng thái này để endpoint được loại khỏi nhóm backend thông thường. Thời hạn 60 giây chỉ là ví dụ; phải đo thời gian stream thực tế và giới hạn của Gateway/load balancer trước khi chọn.

Với WebSocket, Gateway cần cho phép upgrade và có idle timeout đủ dài so với chu kỳ heartbeat. Nếu Gateway đóng connection sau 60 giây không có dữ liệu, ứng dụng phải gửi heartbeat trong khoảng ngắn hơn hoặc chấp nhận reconnect. Với kết nối dài hàng giờ, cần cân nhắc maximum connection age để phân phối lại connection và hỗ trợ reconnect có kiểm soát.

## 13. Theo dõi phiên, connection và timeout

Chỉ theo dõi CPU và memory chưa đủ để chẩn đoán routing của kết nối dài. Nên thu thập các tín hiệu sau theo gateway, service và Pod:

| Tín hiệu | Ý nghĩa vận hành |
|---|---|
| Active connections | Số connection đang mở; tăng bất thường có thể báo rò rỉ hoặc client không đóng connection |
| Connection duration | Thời gian sống của connection/stream; giúp phân biệt request ngắn với kết nối dài |
| Request/stream duration | Thời gian xử lý thực tế; so sánh với request timeout và deadline |
| Idle connection count | Connection không truyền dữ liệu; hữu ích khi điều tra idle timeout |
| Upstream connect errors | Lỗi khi proxy thiết lập kết nối tới backend |
| Upstream response timeout | Backend không phản hồi trong thời hạn gateway cho phép |
| 4xx/5xx và gRPC status | Phân biệt lỗi client, gateway và ứng dụng |
| Reconnect rate | Số lần client phải thiết lập lại kết nối; tăng đột biến có thể báo timeout hoặc rollout gián đoạn |
| Session lookup latency/error | Độ trễ và lỗi của kho trạng thái phiên |
| Backend distribution | Tỷ lệ request/connection theo Pod; phát hiện sticky session gây lệch tải |

Log nên có request ID, trace ID, session ID dạng đã che hoặc băm, backend Pod, thời gian xử lý và lý do connection đóng. Không ghi token, cookie bí mật hoặc session ID thô vào log. Với stream, cần ghi sự kiện mở, đóng, thời lượng, số message và lý do disconnect để tìm nguyên nhân mà không ghi toàn bộ nội dung nhạy cảm.

## 14. Quy trình chẩn đoán lỗi phiên và timeout

Khi người dùng bị mất phiên hoặc kết nối dài thường xuyên bị ngắt, hãy kiểm tra theo từng lớp:

1. **Xác định loại lỗi:** request HTTP timeout, TCP reset, WebSocket close, gRPC deadline exceeded hay session lookup thất bại.
2. **Kiểm tra backend được chọn:** đối chiếu request/session với Pod backend qua log gateway và ứng dụng; xác định có đổi Pod giữa các request hay không.
3. **Kiểm tra trạng thái phiên:** session có nằm trong RAM Pod hay kho dùng chung; TTL có hết hạn; session store có lỗi hoặc độ trễ cao không.
4. **Kiểm tra affinity:** Service ClientIP hoặc sticky cookie có hoạt động đúng không; source IP có bị NAT/proxy gom lại; một backend có bị quá tải không.
5. **So sánh timeout:** client, Gateway/Ingress, proxy upstream, ứng dụng và dependency; xác định lớp nào đóng kết nối đầu tiên.
6. **Kiểm tra idle/heartbeat:** WebSocket, SSE hoặc gRPC stream có gửi heartbeat đủ thường xuyên so với idle timeout không.
7. **Kiểm tra rollout và shutdown:** Pod có bị terminating, readiness thay đổi, endpoint bị rút hoặc grace period hết trước khi drain xong không.
8. **Kiểm tra retry và phục hồi:** client có backoff, idempotency key, resume token hoặc cursor để tiếp tục an toàn không.

Các lệnh cơ bản để xem backend và trạng thái Pod:

```bash
# Xem các Pod backend và node đang chạy
kubectl get pods -l app=chat-api -o wide

# Xem Service và session affinity nếu có
kubectl get service chat-api -o yaml

# Xem EndpointSlice và trạng thái endpoint
kubectl get endpointslice \
  -l kubernetes.io/service-name=chat-api -o yaml

# Xem Pod đang terminating hoặc restart
kubectl get pods -l app=chat-api -w

# Xem log ứng dụng và gateway theo thời điểm lỗi
kubectl logs <pod-name> -c api --since=15m

# Kiểm tra cấu hình Pod và thời hạn shutdown
kubectl get pod <pod-name> -o yaml
```

Nếu lỗi chỉ xảy ra khi Pod nằm trên node khác hoặc khi đi qua Gateway, hãy so sánh đường kết nối trực tiếp tới Service với đường qua Gateway. Điều này giúp tách lỗi session store, ứng dụng khỏi timeout hoặc policy của proxy.

## 15. Những điểm cần nắm vững

- Phiên ứng dụng là trạng thái nghiệp vụ; TCP connection hoặc HTTP/2 stream là kênh truyền. Một phiên có thể đi qua nhiều connection và backend.
- Sticky session giữ request gắn với backend theo IP, cookie hoặc hashing tùy lớp; nó không bảo đảm trạng thái tồn tại khi Pod bị thay thế.
- Lưu session trong kho dùng chung giúp replica có thể thay thế lẫn nhau và hỗ trợ reconnect sau rollout hoặc lỗi Pod.
- WebSocket, SSE và gRPC streaming có thể giữ connection lâu; một connection đã chọn backend thường tiếp tục gắn với backend đó cho tới khi đóng.
- Request timeout, backend timeout, idle timeout, keep-alive timeout và application deadline giải quyết các vấn đề khác nhau.
- Timeout cần phối hợp theo ngân sách chung; retry cần idempotency, backoff và giới hạn tổng thời gian.
- Readiness, EndpointSlice, connection draining và graceful shutdown giúp giảm gián đoạn nhưng không di chuyển stream đang mở sang Pod khác.
- Theo dõi active connection, duration, reconnect, timeout, backend distribution và session store để tìm nguyên nhân.

Khi đánh giá đúng phiên có trạng thái, kết nối dài và giới hạn thời gian chờ, người vận hành có thể chọn chính sách affinity phù hợp, bảo vệ trạng thái nghiệp vụ, giữ kết nối ổn định trong giới hạn hạ tầng và xử lý rollout hoặc reconnect có kiểm soát.
