# Phối hợp timeout của ứng dụng, proxy, load balancer và nền tảng

**Chương: Phiên và kết nối**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, tập trung vào triển khai các phiên bản ứng dụng an toàn trên Kubernetes hoặc cloud. Một request có thể đi qua client, load balancer, ingress/reverse proxy, service mesh, ứng dụng và nhiều dependency trước khi hoàn tất. Mỗi lớp có thể đặt timeout riêng. Nếu các giới hạn không được thiết kế cùng nhau, request có thể bị cắt ở proxy trước khi ứng dụng hoàn tất, ứng dụng tiếp tục xử lý sau khi client đã bỏ cuộc, hoặc Pod bị kết thúc trong khi vẫn còn request và kết nối đang hoạt động.

Mục tiêu là xây dựng một timeout budget end-to-end, phân biệt timeout tổng với timeout theo từng thao tác, truyền deadline xuyên các service, và phối hợp connection draining với vòng đời Pod/instance. Các giá trị timeout phải phản ánh SLO, thời gian xử lý thực tế, đặc tính giao thức và giới hạn của nền tảng đang dùng.

## 1. Một request đi qua nhiều lớp timeout

Một luồng request điển hình:

~~~mermaid
flowchart LR
    C["Client"] --> LB["Load balancer"]
    LB --> P["Ingress / Proxy / Mesh"]
    P --> A["Application"]
    A --> D["Database"]
    A --> S["Downstream service"]
~~~

Mỗi lớp có thể kết thúc request vì một lý do khác nhau:

- Client hết thời gian chờ và đóng kết nối.
- Load balancer không nhận được dữ liệu trong khoảng idle timeout.
- Proxy hết upstream response timeout.
- Ứng dụng đạt request deadline hoặc handler timeout.
- Database query vượt statement timeout.
- Nền tảng đạt giới hạn thời lượng request hoặc execution.
- Pod bị terminate trong lúc request chưa hoàn tất.

Timeout của lớp ngoài thường cần dài hơn deadline xử lý của lớp trong để lớp trong có cơ hội trả lỗi có kiểm soát. Tuy nhiên, không thể chỉ so sánh các con số vì connect timeout, idle timeout và overall deadline đo những thứ khác nhau.

Ví dụ cho một API đồng bộ:

| Lớp | Giới hạn minh họa | Vai trò |
|---|---:|---|
| Database statement | 8 giây | Giới hạn một truy vấn |
| Downstream API attempt | 10 giây | Giới hạn một lần gọi dependency |
| Application request deadline | 15 giây | Ngân sách xử lý tổng của handler |
| Internal proxy upstream timeout | 18 giây | Chờ ứng dụng hoàn tất hoặc trả lỗi |
| External request timeout nếu có | 25 giây | Giới hạn request qua edge |
| Client deadline | 30 giây | Tổng thời gian caller chấp nhận chờ |
| Platform hard cap | 60 giây | Giới hạn cứng của runtime/hosting platform |

Các giá trị chỉ là ví dụ thiết kế. Một số load balancer chỉ có idle timeout, không có request timeout tổng; một số nền tảng có hard cap cố định. Phải đọc đúng semantics của sản phẩm và kiểm tra cấu hình thực tế.

## 2. Phân biệt các loại timeout

Tên gọi khác nhau giữa framework và nhà cung cấp, nhưng có thể phân loại theo mục đích.

| Loại timeout | Bắt đầu/kết thúc đo | Dùng để kiểm soát |
|---|---|---|
| Overall request timeout / deadline | Từ lúc bắt đầu request đến khi hoàn tất | Tổng thời gian xử lý được phép |
| Connect timeout | Khi thiết lập TCP/TLS hoặc kết nối đến upstream | Tránh chờ quá lâu khi endpoint không thể kết nối |
| TLS handshake timeout | Trong quá trình bắt tay TLS | Giới hạn thời gian xác thực và thiết lập phiên mã hóa |
| Request/header timeout | Thời gian chờ client gửi headers hoặc bắt đầu body | Chống client gửi request quá chậm |
| Body/read timeout | Thời gian chờ dữ liệu request hoặc response tiếp theo | Phát hiện upstream/client ngừng truyền |
| Write timeout | Thời gian chờ ghi dữ liệu ra socket | Tránh kẹt khi peer không nhận dữ liệu |
| Idle timeout | Khoảng thời gian kết nối không có dữ liệu | Thu hồi connection nhàn rỗi |
| Keep-alive timeout | Thời gian giữ connection mở để tái sử dụng | Cân bằng reuse và tài nguyên |
| Connection max age | Tuổi tối đa của một connection | Luân chuyển connection cũ, hỗ trợ rollout |
| Shutdown/drain timeout | Thời gian cho connection/request đang chạy hoàn tất | Ngừng instance an toàn khi deploy |
| Platform execution cap | Giới hạn do runtime hoặc nền tảng áp đặt | Chặn tác vụ vượt giới hạn dịch vụ |

Một timeout 30 giây không có ý nghĩa nếu chưa biết đó là 30 giây không có byte nào truyền, 30 giây cho một lần đọc, hay 30 giây cho toàn bộ request.

## 3. Overall deadline và timeout theo từng hop

**Deadline** là thời điểm cuối cùng mà toàn bộ công việc phải hoàn tất. Nó khác với timeout của một thao tác riêng lẻ.

Giả sử request có ngân sách 15 giây. Ứng dụng đã dùng 4 giây để xác thực và đọc cache, còn 11 giây. Khi gọi service downstream, không nên cấp lại 15 giây; cần truyền phần ngân sách còn lại.

Mô hình:

~~~text
Remaining budget = Absolute deadline - Current time

Timeout của thao tác tiếp theo <= Remaining budget
~~~

Nếu mỗi service tự đặt timeout mới từ đầu, chuỗi gọi có thể vượt deadline ban đầu:

~~~text
Client deadline: 15s
  API A timeout: 15s
    API B timeout: 15s
      API C timeout: 15s
~~~

Trong trường hợp xấu, tổng thời gian có thể gần 45 giây hoặc lâu hơn. Deadline propagation giữ ngân sách chung:

~~~text
Client deadline: 15s
  API A nhận còn 15s, dùng 3s
    API B nhận còn 12s, dùng 4s
      API C nhận còn 8s
~~~

Mỗi hop phải trừ thời gian đã tiêu thụ và giữ một khoảng dự phòng cho serialization, network và response.

### 3.1. Ví dụ timeout budget

Một request có deadline 15 giây:

| Công đoạn | Ngân sách tối đa |
|---|---:|
| Xác thực và validate | 1 giây |
| Đọc cache | 1 giây |
| Database | 6 giây |
| Downstream service | 4 giây |
| Tổng hợp và trả response | 2 giây |
| Dự phòng | 1 giây |
| Tổng | 15 giây |

Đây là phân bổ dự kiến, không có nghĩa mọi công đoạn đều phải dùng hết giới hạn. Nếu database dùng 5 giây, phần còn lại có thể được cấp cho downstream theo deadline thực tế, miễn không vượt tổng ngân sách.

### 3.2. Chọn timeout theo phân phối latency

Không đặt timeout chỉ theo latency trung bình. Hãy quan sát p50, p95, p99, tail latency, thời gian xử lý khi tải cao và thời gian lỗi dependency.

Timeout quá ngắn gây false timeout và retry không cần thiết. Timeout quá dài giữ connection, thread, memory và request context lâu, làm hệ thống cạn tài nguyên khi dependency chậm.

Chọn timeout dựa trên:

- SLO và latency budget của request.
- Phân phối latency theo route và dependency.
- Mức biến động khi tải cao.
- Network distance và TLS handshake.
- Retry policy và số lần attempt.
- Tác động của request bị hủy giữa chừng.
- Giới hạn hard cap của platform.

## 4. Phối hợp timeout giữa các lớp

Với request đồng bộ thông thường, một cấu hình tham khảo là deadline giảm dần từ caller vào sâu trong hệ thống: thao tác dependency có timeout ngắn hơn phần ngân sách còn lại của ứng dụng; ứng dụng có cơ hội kết thúc trước proxy; proxy có cơ hội trả response trước khi client bỏ cuộc.

Ví dụ:

~~~text
Client deadline                    30s
  External LB request cap          25s  (nếu có)
    Ingress upstream timeout       18s
      Application deadline         15s
        Downstream attempt          4s
        Database statement          6s
Platform hard cap                  60s
~~~

Không cộng đơn giản các timeout của dependency nếu chúng chạy song song. Phải tính theo critical path và thời gian thực tế. Cũng không áp dụng thứ tự trên cho idle timeout: idle timeout cần được so với khoảng thời gian dự kiến không có byte truyền trên connection, không phải tổng thời gian xử lý.

Nếu proxy upstream timeout ngắn hơn app deadline, proxy có thể đóng kết nối trước khi ứng dụng hoàn tất. Nếu client deadline ngắn hơn tất cả timeout phía server, client có thể bỏ cuộc trong khi server tiếp tục chạy. Nếu platform hard cap ngắn hơn timeout được cấu hình ở các lớp khác, platform sẽ cắt request trước.

## 5. Connect timeout, read timeout và write timeout

### 5.1. Connect timeout

Connect timeout giới hạn thời gian thiết lập kết nối đến upstream. Nó không giới hạn thời gian ứng dụng xử lý request sau khi kết nối thành công.

Nên đặt đủ để bao phủ network/TLS handshake trong điều kiện bình thường nhưng đủ ngắn để phát hiện endpoint không thể kết nối. Khi có connection pool, cần phân biệt thời gian chờ lấy connection từ pool với thời gian thiết lập TCP mới.

### 5.2. Read timeout

Read timeout thường giới hạn khoảng thời gian chờ dữ liệu tiếp theo hoặc thời gian chờ response từ upstream. Một số thư viện định nghĩa read timeout theo từng lần đọc; một số proxy có upstream response timeout tổng. Cần xác minh đúng semantics.

Với response streaming, nếu server gửi dữ liệu đều đặn thì idle read timeout có thể không kích hoạt dù stream chạy lâu. Nếu không có dữ liệu trong khoảng idle timeout, connection có thể bị đóng.

### 5.3. Write timeout

Write timeout bảo vệ khi client hoặc upstream không đọc dữ liệu đủ nhanh. Điều này quan trọng với upload lớn, response streaming và connection bị backpressure.

Không nên đặt write timeout quá ngắn cho upload/download hợp lệ. Có thể kết hợp giới hạn tốc độ, kích thước body, idle timeout và overall deadline tùy API.

## 6. Idle timeout, keep-alive và connection max age

Ba khái niệm này dễ bị nhầm:

- **Idle timeout:** đóng connection khi không có dữ liệu trong một khoảng thời gian.
- **Keep-alive timeout:** thời gian giữ connection không có request để tái sử dụng, thường áp dụng cho HTTP persistent connection.
- **Connection max age:** đóng connection sau một tuổi tối đa dù nó vẫn được tái sử dụng.

Ví dụ một HTTP/1.1 client giữ connection pool. Nếu client cho connection idle sống 90 giây nhưng load balancer đóng connection sau 60 giây, client có thể tái sử dụng socket đã bị đóng ở phía server và gặp lỗi reset hoặc stale connection.

Một quy tắc vận hành là client idle keep-alive nên ngắn hơn idle timeout của hop phía trước một khoảng an toàn, hoặc client phải xử lý stale connection bằng cách retry an toàn khi chưa gửi side effect. Giá trị cụ thể phụ thuộc connection reuse và hành vi của proxy.

Với connection max age, nên phân tán thời điểm reconnect (jitter) để tránh tất cả client tái kết nối cùng lúc. Connection max age cũng hữu ích khi rollout vì connection cũ có thể tiếp tục pin request vào Pod cũ.

## 7. Retry phải nằm trong timeout budget

Retry có thể cải thiện khả năng chịu lỗi tạm thời, nhưng cũng có thể làm tải tăng khi hệ thống đang quá tải.

Ví dụ một request có deadline 10 giây, mỗi lần downstream timeout 4 giây và có 2 lần retry. Nếu không tính backoff, tổng thời gian đã có thể vượt deadline.

Các nguyên tắc:

- Dùng một deadline chung xuyên các hop.
- Chỉ retry lỗi tạm thời có khả năng phục hồi.
- Chỉ retry khi còn đủ ngân sách thời gian.
- Giới hạn số attempt và tổng retry budget.
- Dùng exponential backoff có jitter khi phù hợp.
- Không retry thao tác không idempotent nếu không có idempotency key hoặc cơ chế deduplication.
- Tránh retry ở mọi lớp cùng lúc vì số attempt có thể nhân lên.
- Khi deadline hết, hủy công việc downstream nếu có thể.

Ví dụ: client thử 3 lần, proxy thử 2 lần và application thử 2 lần có thể tạo tối đa 12 attempt đến dependency trong trường hợp xấu. Cần xác định rõ lớp nào sở hữu retry và giới hạn tổng số lần gọi.

### 7.1. Deadline propagation

Với gRPC, caller có thể truyền deadline; server nhận phần thời gian còn lại và đặt deadline cho lời gọi tiếp theo. Với HTTP, có thể dùng một cơ chế deadline nội bộ được gateway xác thực và chuẩn hóa. Không tin trực tiếp header do client tùy ý đặt để mở rộng thời gian xử lý vô hạn.

Khi request bị hủy hoặc deadline hết, application nên truyền cancellation đến database driver, HTTP client và task con nếu thư viện hỗ trợ. Nếu không, server có thể tiếp tục tiêu thụ tài nguyên cho kết quả mà không ai còn nhận.

## 8. Streaming, WebSocket và gRPC dài hạn

Không áp dụng timeout của API request ngắn cho kết nối dài hạn.

### 8.1. Server-Sent Events và streaming HTTP

- Overall duration có thể dài hơn nhiều request thông thường.
- Idle timeout phải lớn hơn heartbeat interval với một khoảng dự phòng.
- Server cần gửi heartbeat hoặc comment frame nếu giao thức cho phép.
- Client cần xử lý reconnect và resume nếu có event ID.
- Proxy buffering có thể làm heartbeat không đến client đúng lúc; phải kiểm tra cấu hình buffering.

### 8.2. WebSocket

Sau HTTP upgrade, connection trở thành kết nối hai chiều lâu dài. Timeout cần quan tâm:

- Idle timeout ở LB/proxy.
- Ping/pong heartbeat.
- Connection max age.
- Giới hạn số connection trên instance.
- Reconnect backoff và session resumption.
- Graceful close khi deploy.

Heartbeat interval nên ngắn hơn idle timeout nhỏ nhất trên toàn đường đi, có biên an toàn cho jitter và scheduling. Nếu một hop đóng connection sau 60 giây idle, heartbeat 60 giây là quá sát; hãy chọn khoảng ngắn hơn đáng kể và kiểm chứng end-to-end.

### 8.3. gRPC và HTTP/2

HTTP/2 multiplex nhiều stream trên một TCP connection. Một upstream connection của proxy thường gắn với một backend cụ thể và có thể mang nhiều stream đến backend đó. Vì vậy, các stream cùng connection có thể bị ảnh hưởng khi connection bị drain hoặc đóng trong lúc rollout.

Khi drain:

- Ngừng nhận stream mới trên connection cũ.
- Gửi GOAWAY theo semantics HTTP/2/gRPC nếu hỗ trợ.
- Cho stream đang chạy hoàn tất trong giới hạn.
- Client reconnect với backoff và deadline phù hợp.
- Theo dõi stream duration và connection age.

Không đóng connection HTTP/2 đột ngột nếu có stream dài đang hoạt động, trừ khi chính sách sự cố yêu cầu cắt ngay.

## 9. Timeout của nền tảng và giới hạn cứng

Nền tảng cloud hoặc runtime có thể áp đặt giới hạn mà application không thể ghi đè. Ví dụ:

- Serverless request duration cap.
- Function execution timeout.
- Load balancer idle timeout.
- API gateway integration timeout.
- Container termination grace period.
- Job active deadline hoặc worker lease.
- Maximum connection lifetime.

Cần phân biệt hard cap với timeout có thể cấu hình. Nếu platform giới hạn request ở 29 giây, cấu hình client chờ 60 giây không làm request sống lâu hơn; client chỉ chờ sau khi server đã đóng.

Lập bảng theo từng đường đi:

| Đường đi | Hard cap / giới hạn cần biết | Cách xử lý |
|---|---|---|
| Internet -> Cloud LB -> Ingress | Request/idle timeout và deregistration delay | Cấu hình phù hợp với request và drain |
| API Gateway -> Serverless | Integration timeout và execution cap | Thiết kế async job nếu tác vụ vượt giới hạn |
| Service mesh -> Pod | Route timeout, connect timeout và retry policy | Truyền deadline và tránh retry nhân lên |
| Kubernetes Pod termination | terminationGracePeriodSeconds | Dừng nhận mới và drain request hiện có |
| Worker -> Queue | Visibility timeout/lease và job deadline | Gia hạn lease hoặc chia job thành bước |

Nếu tác vụ dài hơn giới hạn request của platform, hãy chuyển sang mô hình bất đồng bộ: trả job ID, xử lý nền, lưu trạng thái và cho client poll hoặc nhận callback.

## 10. Connection draining khi triển khai Kubernetes

Khi Pod bị xóa hoặc thay thế, không nên để process kết thúc ngay nếu vẫn còn request đang chạy.

Một chu trình graceful termination thường gồm:

1. Pod bắt đầu termination và có deletion timestamp.
2. Control plane cập nhật EndpointSlice; endpoint terminating thường được đánh dấu không còn Ready cho traffic mới.
3. Nếu được cấu hình, kubelet chạy preStop hook trong khi termination grace countdown đã bắt đầu.
4. EndpointSlice controller, Ingress, service mesh và cloud load balancer truyền thay đổi; thời gian propagation phụ thuộc implementation và có thể chồng lấn với preStop.
5. Sau khi preStop kết thúc, kubelet gửi SIGTERM cho container.
6. Ứng dụng ngừng nhận request mới và cho request/connection đang chạy hoàn tất trong thời gian drain.
7. Ứng dụng đóng listener, flush dữ liệu cần thiết và thoát trước khi hết grace period.
8. Nếu quá hạn, kubelet có thể gửi SIGKILL.

Thời điểm cập nhật endpoint, deregistration ở cloud LB và preStop hook có thể diễn ra song song hoặc có độ trễ tùy controller. Không giả định readiness false đồng nghĩa mọi proxy đã ngừng gửi traffic ngay lập tức.

### 10.1. Phối hợp các mốc thời gian

Các khoảng thời gian cần xem xét:

- Endpoint propagation delay.
- LB target deregistration delay.
- Thời gian drain connection.
- Thời gian tối đa của request/stream đang chạy.
- preStop hook duration.
- Application graceful shutdown duration.
- Cleanup cuối cùng.

Một cách tính bảo thủ:

~~~text
terminationGracePeriodSeconds >=
  preStop duration
  + application drain/shutdown duration
  + cleanup margin
~~~

Bên trong preStop/drain cần tính cả thời gian propagation của EndpointSlice và load balancer, request đang chạy và thời gian proxy ngừng gửi request mới. Nếu các bước chạy song song, có thể tính theo critical path thực tế; cần đo trong cluster thay vì cộng hoặc lấy max một cách máy móc.

Ví dụ minh họa:

| Thành phần | Thời gian |
|---|---:|
| Endpoint/LB propagation buffer | 5 giây |
| Cho request đang chạy hoàn tất | 25 giây |
| Flush và cleanup ứng dụng | 5 giây |
| Dự phòng | 10 giây |
| Grace period mục tiêu | 45–60 giây |

Giá trị thực tế cần dựa trên request duration và deregistration behavior của LB. Nếu hệ thống có WebSocket hoặc gRPC stream dài hàng phút, cần chính sách reconnect/maximum connection age; không thể giữ Pod vô hạn chỉ để chờ mọi connection tự đóng.

### 10.2. Ví dụ Pod với termination grace period

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          ports:
            - containerPort: 8080
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
~~~

Ví dụ này chỉ minh họa grace period và hook. Sleep không tự bảo đảm endpoint đã bị loại khỏi mọi load balancer. Ứng dụng nên có cơ chế báo not-ready, ngừng nhận request mới và drain connection; preStop cần phối hợp với controller/LB thực tế. Thời gian preStop cũng được tính vào termination grace period.

### 10.3. Ứng dụng xử lý SIGTERM

Khi nhận SIGTERM, application nên:

- Chuyển readiness sang false.
- Ngừng nhận request mới hoặc đóng listener theo cách graceful.
- Giữ request đang chạy trong thời gian drain được phép.
- Truyền cancellation khi hết deadline.
- Flush telemetry/log và commit trạng thái cần thiết.
- Đóng connection pool sau khi handler đã kết thúc.
- Thoát trước khi grace period hết.

Không đóng database pool ngay khi nhận SIGTERM nếu request đang chạy vẫn cần database. Cũng không giữ listener mở mãi sau khi readiness false nếu proxy vẫn có thể gửi traffic trong propagation window.

## 11. Phối hợp với load balancer và ingress

Load balancer thường có các cấu hình riêng:

- Idle timeout phía client.
- Idle timeout hoặc response timeout phía target.
- Health check interval và unhealthy threshold.
- Target deregistration delay / connection draining.
- Keep-alive timeout.
- Maximum request duration hoặc stream duration nếu sản phẩm hỗ trợ.

Ingress/reverse proxy/service mesh có thể thêm:

- Connect timeout.
- Upstream response timeout.
- Retry attempts và per-try timeout.
- Request body timeout.
- Route timeout.
- Idle timeout cho upstream/downstream connection.
- Graceful shutdown/drain timeout của proxy.

Cần lập một bảng theo đúng hop thực tế. Một giá trị timeout trong Ingress annotation có thể không tác động đến LB bên ngoài hoặc service mesh sidecar. Một số proxy timeout tính theo mỗi lần đọc, không phải tổng request.

Khi rollout, kiểm tra cả hai chiều:

- Client -> LB -> Ingress -> application.
- Application -> service mesh -> downstream service/database.

Timeout downstream quá dài có thể giữ worker thread và connection pool, làm ứng dụng không còn capacity để xử lý request mới. Timeout inbound quá dài có thể khiến connection giữ tài nguyên khi dependency đã hỏng.

## 12. Ví dụ cấu hình NGINX và lưu ý semantics

Một cấu hình NGINX minh họa:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 18s;
    send_timeout 10s;

    proxy_pass http://catalog_api;
}
~~~

Ý nghĩa ở mức khái quát:

- proxy_connect_timeout giới hạn thời gian kết nối đến upstream.
- proxy_send_timeout giới hạn khoảng chờ khi gửi request đến upstream.
- proxy_read_timeout thường giới hạn khoảng chờ giữa các lần đọc dữ liệu từ upstream, không nhất thiết là tổng thời gian response.
- send_timeout kiểm soát khoảng chờ khi gửi response đến client.

Không sao chép cấu hình này cho mọi API. Endpoint streaming có thể cần read timeout/heartbeat khác; upload lớn cần send timeout khác; route ngắn có thể có deadline ngắn hơn. Kiểm tra tài liệu NGINX và phiên bản thực tế vì semantics của directive rất quan trọng.

## 13. Long-running request nên chuyển thành asynchronous job

Một tác vụ có thời gian xử lý khó dự đoán như export dữ liệu lớn, tạo báo cáo, video processing hoặc batch import thường không phù hợp với request đồng bộ có timeout dài.

Mô hình bất đồng bộ:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Job Store
    C->>A: POST /exports
    A->>D: Create job
    A->>Q: Publish job ID
    A-->>C: 202 Accepted + job ID
    Q->>W: Deliver job
    W->>D: Update progress/status
    C->>A: GET /jobs/{id}
    A->>D: Read status
    A-->>C: Status/progress/result URL
~~~

Lợi ích:

- Request khởi tạo ngắn và có timeout rõ.
- Worker có thể retry, checkpoint và resume.
- Client không cần giữ connection mở trong toàn bộ thời gian xử lý.
- Có thể giới hạn concurrency và queue backlog.
- Platform request cap không giới hạn thời gian của job theo cùng cách.

Job vẫn cần deadline, lease/visibility timeout, heartbeat và idempotency riêng. Không chuyển tác vụ sang queue rồi bỏ qua việc quản lý timeout.

## 14. Observability cho timeout và connection lifecycle

Dashboard cần phân biệt request timeout, connection timeout và shutdown interruption.

| Metric/log | Ý nghĩa |
|---|---|
| Request duration theo route | Phân phối thời gian end-to-end ở application |
| Deadline exceeded count | Số request hết ngân sách |
| Upstream connect errors | Lỗi thiết lập kết nối |
| Upstream response timeout | Proxy không nhận response đúng hạn |
| Client disconnect/cancel | Caller đóng kết nối trước khi hoàn tất |
| DB statement timeout | Truy vấn vượt giới hạn |
| Retry attempts | Số lần thử lại và attempt cuối |
| Active requests/in-flight | Request đang chạy khi deploy |
| Active connections | Số connection đang mở theo protocol |
| Connection age/idle age | Phát hiện connection cũ hoặc idle |
| Drain duration | Thời gian từ bắt đầu drain đến đóng instance |
| SIGTERM-to-exit duration | Thời gian ứng dụng thoát sau SIGTERM |
| Forced kill count | Pod/process bị kết thúc trước khi drain xong |
| LB target deregistration | Thời gian target ngừng nhận traffic |
| Platform timeout count | Số lần hard cap của platform cắt tác vụ |

Log nên có request ID/trace ID, route, timeout layer, elapsed time, remaining deadline, upstream và release ID. Không ghi payload hoặc credential nhạy cảm.

Khi thấy timeout, tìm lớp đầu tiên kết thúc request. Ví dụ application log cho thấy query chạy 20 giây nhưng ingress trả 504 ở giây thứ 18; vấn đề là proxy timeout ngắn hơn thời gian xử lý hoặc deadline app chưa được đặt đúng. Nếu client disconnect ở giây thứ 5 nhưng database query tiếp tục 30 giây, cancellation chưa được truyền.

## 15. Runbook thiết kế và kiểm chứng timeout

**Bước 1 – Vẽ request path**

- Liệt kê client, LB, gateway/Ingress, mesh, app và dependency.
- Ghi timeout hiện tại và semantics của từng cấu hình.
- Phân biệt overall, connect, read, write, idle và keep-alive.

**Bước 2 – Xác định SLO và deadline**

- Chọn latency budget theo route.
- Xem p95/p99 và thời gian xử lý khi tải cao.
- Đặt application deadline và truyền phần còn lại xuống dependency.
- Chừa ngân sách cho network, serialization và response.

**Bước 3 – Cấu hình timeout theo thứ tự**

- Đặt timeout DB/downstream ngắn hơn ngân sách còn lại.
- Đặt application deadline đủ để trả lỗi có kiểm soát.
- Đặt proxy upstream timeout dài hơn app deadline một khoảng nhỏ.
- Đặt client deadline dài hơn proxy timeout.
- Kiểm tra platform hard cap và các idle timeout riêng.

**Bước 4 – Kiểm tra retry/cancellation**

- Giới hạn attempt và backoff.
- Không retry non-idempotent tùy tiện.
- Kiểm tra cancellation đến HTTP client/database/task con.
- Xác minh không có công việc tiếp tục chạy vô ích sau deadline.

**Bước 5 – Kiểm tra connection drain**

- Đặt readiness false và ngừng nhận request mới.
- Kiểm tra EndpointSlice và target deregistration.
- Gửi SIGTERM trong lúc có request/stream đang chạy.
- Xác minh request được hoàn tất hoặc hủy có kiểm soát.
- Đối chiếu thời gian drain với terminationGracePeriodSeconds.

**Bước 6 – Kiểm thử protocol dài hạn**

- Kiểm tra WebSocket heartbeat/reconnect.
- Kiểm tra gRPC GOAWAY và stream completion.
- Kiểm tra SSE heartbeat và proxy buffering.
- Xác minh connection max age không tạo reconnect storm.

**Bước 7 – Đánh giá sau rollout**

- So sánh timeout/error rate trước và sau deploy.
- Kiểm tra forced kill, reset connection và 502/503/504.
- Kiểm tra request duration và dependency latency.
- Điều chỉnh timeout theo dữ liệu, sau đó ghi lại policy.

## 16. Bài thực hành: rollout một API khi còn request đang chạy

Thực hiện trong lab hoặc staging với một API có endpoint nhanh, endpoint xử lý lâu và một endpoint streaming. Không dùng production traffic thật để cố tình tạo timeout hoặc terminate instance.

**Bước 1 – Đo baseline**

- Ghi p50/p95/p99 request duration.
- Đo thời gian connect và latency dependency.
- Ghi client, proxy, LB và application timeout.
- Xác định platform hard cap.

**Bước 2 – Tạo timeout budget**

- Chọn một route có deadline 15 giây.
- Phân bổ ngân sách cho DB, downstream và application.
- Đặt proxy timeout lớn hơn app deadline.
- Đặt client deadline lớn hơn proxy timeout.
- Ghi rõ idle timeout riêng cho connection.

**Bước 3 – Kiểm tra timeout theo từng lớp**

- Làm database query chậm trong giới hạn lab.
- Làm downstream connect timeout và read timeout.
- Xác nhận app trả lỗi trước proxy.
- Xác nhận client nhận lỗi có kiểm soát trước platform hard cap.
- Kiểm tra request bị cancel có dừng công việc downstream hay không.

**Bước 4 – Thử graceful termination**

- Tạo request chạy trong 10–20 giây.
- Bắt đầu rolling update khi request đang chạy.
- Quan sát readiness, EndpointSlice, LB deregistration và SIGTERM.
- Xác nhận request hoàn tất hoặc bị hủy theo policy.
- Kiểm tra Pod không bị SIGKILL trước khi drain xong.

**Bước 5 – Thử connection dài hạn**

- Mở WebSocket hoặc gRPC stream.
- Kiểm tra heartbeat và idle timeout.
- Bắt đầu rollout, quan sát reconnect/GOAWAY.
- Xác nhận client reconnect có backoff và không tạo tải đột biến.

**Bước 6 – Đánh giá**

- So sánh error rate, timeout theo layer và drain duration.
- Kiểm tra active connection còn lại sau rollout.
- Điều chỉnh timeout/grace period nếu có cắt request không mong muốn.
- Lưu cấu hình và bằng chứng.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Request path | Client, LB, proxy, app và dependency |
| Overall deadline | Client/app deadline và platform hard cap |
| Connect/read/write | Timeout từng thao tác và semantics |
| Idle/keep-alive | Timeout theo hop và connection max age |
| Retry | Attempt, backoff, retry budget và idempotency |
| Cancellation | Dependency có dừng khi caller hủy không |
| Streaming | Heartbeat, idle timeout, reconnect/GOAWAY |
| Drain | Endpoint propagation, LB deregistration và in-flight duration |
| Kubernetes | preStop, SIGTERM và terminationGracePeriodSeconds |
| Kết quả | Timeout layer đầu tiên, 502/503/504, forced kill |
| Kết luận | Pass / Fail / Inconclusive và thay đổi cần thiết |

## 17. Tiêu chí hoàn thành

Một hệ thống phối hợp timeout và connection lifecycle tốt khi nhóm vận hành chứng minh được:

- Request path và semantics của từng timeout được lập bản đồ.
- Overall deadline được phân biệt với connect/read/write/idle/keep-alive.
- Deadline được truyền xuyên các service và giảm theo thời gian đã dùng.
- Dependency timeout nằm trong ngân sách còn lại của application.
- Proxy và client có đủ thời gian nhận lỗi có kiểm soát từ lớp trong.
- Retry có giới hạn, không nhân attempt ngoài budget và không lặp side effect không an toàn.
- Cancellation được truyền đến công việc downstream khi có thể.
- Streaming/WebSocket/gRPC có heartbeat, idle policy và reconnect/drain phù hợp.
- Platform hard cap được tính vào thiết kế; tác vụ dài được chuyển sang asynchronous job khi cần.
- Kubernetes readiness, endpoint removal, LB deregistration, preStop, SIGTERM và grace period được kiểm chứng cùng nhau.
- Request đang chạy có thể hoàn tất hoặc bị hủy có kiểm soát khi rollout.
- Metrics và logs xác định được lớp gây timeout hoặc cắt connection.

Timeout không phải một con số duy nhất đặt giống nhau ở mọi tầng. Nó là ngân sách được phân bổ theo đường đi của request, với deadline chung và các giới hạn riêng cho từng thao tác. Khi proxy, ứng dụng, load balancer và nền tảng dùng cùng một mô hình thời gian, request có cơ hội kết thúc có kiểm soát; khi Pod được thay thế, connection đang hoạt động cũng được drain theo chính sách thay vì bị cắt đột ngột.
