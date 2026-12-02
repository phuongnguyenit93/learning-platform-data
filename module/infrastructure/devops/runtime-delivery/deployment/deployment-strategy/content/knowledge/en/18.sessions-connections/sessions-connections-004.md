# Thiết lập thời gian drain, thời gian chờ và xử lý yêu cầu chưa hoàn tất

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, triển khai phiên bản mới thường yêu cầu loại dần instance cũ khỏi hệ thống trong khi vẫn phục vụ các request đang chạy. Quá trình này gọi là **connection draining** hoặc **graceful shutdown**: ngừng nhận request/kết nối mới, cho request đang thực thi hoàn tất trong một khoảng thời gian có giới hạn, sau đó đóng kết nối và dừng tiến trình.

Nếu drain quá ngắn, người dùng có thể gặp reset connection, lỗi 502/503, request bị timeout hoặc giao dịch dở dang. Nếu drain quá dài, rollout bị chậm, tài nguyên cũ bị giữ lại và autoscaling khó giải phóng instance. Vì vậy cần phối hợp nhiều mốc: thời gian ngừng nhận traffic, thời gian chờ request đang chạy, deadline của request, thời gian deregistration ở load balancer và grace period của orchestrator.

Bài học này giúp người học phân biệt các loại timeout, xây dựng timeout budget, chọn drain duration theo đặc tính workload, xử lý HTTP/1.1, HTTP/2, gRPC và WebSocket, cấu hình Kubernetes/cloud, đồng thời xác minh các request chưa hoàn tất được hoàn thành, hủy hoặc retry an toàn khi deploy và rollback.

Drain áp dụng cho cả bốn chiến lược của module: **Recreate** cần xử lý request trước khi dừng toàn bộ phiên bản cũ; **Rolling Update** drain từng batch instance; **Blue-Green** drain môi trường cũ sau khi chuyển traffic; **Canary** drain các instance canary khi giảm tỷ lệ hoặc rollback. Cách chuyển traffic khác nhau, nhưng mọi chiến lược đều cần một deadline rõ ràng cho request đang chạy và một trình tự đóng kết nối nhất quán.

## 1. Drain là gì và vì sao cần giới hạn thời gian?

Khi một instance sắp bị thay thế, hệ thống cần ngừng đưa công việc mới đến instance đó nhưng vẫn cho các công việc đã bắt đầu có cơ hội kết thúc. Có thể chia quá trình thành bốn giai đoạn:

1. **Stop accepting:** đánh dấu instance không nhận request mới và bắt đầu loại nó khỏi tập backend.
2. **Propagation:** chờ load balancer, ingress, service discovery hoặc client ngừng gửi request mới đến instance.
3. **Drain in-flight:** chờ các request/stream đang chạy hoàn tất trong giới hạn đã đặt; request quá hạn được hủy hoặc xử lý theo chính sách.
4. **Close and exit:** đóng listener, connection pool, telemetry và tài nguyên; kết thúc tiến trình trước deadline cưỡng bức.

```mermaid
flowchart TD
    A[Instance đang phục vụ] --> B[Bắt đầu drain]
    B --> C[Ngừng nhận request mới]
    C --> D[Chờ routing/LB cập nhật]
    D --> E{Còn request in-flight?}
    E -- Có, còn thời gian --> F[Đợi request hoàn tất]
    F --> E
    E -- Không --> G[Đóng listener và kết nối]
    E -- Hết deadline --> H[Hủy hoặc checkpoint request còn lại]
    H --> G
    G --> I[Thoát tiến trình]
```

Drain duration phải hữu hạn. Không thể đợi mọi kết nối tự đóng nếu ứng dụng có long polling, WebSocket, streaming hoặc request bị treo. Cũng không nên cắt mọi kết nối ngay khi bắt đầu deploy vì request đang chạy có thể đã tạo side effect hoặc đã gần hoàn tất.

## 2. Phân biệt các loại thời gian chờ

Một hệ thống thường có nhiều timeout ở các tầng khác nhau. Chúng giải quyết các vấn đề khác nhau và không nên dùng chung một giá trị.

| Tham số | Ý nghĩa | Khi hết thời gian |
|---|---|---|
| Request deadline / request timeout | Giới hạn tổng thời gian một request được phép xử lý | Server hoặc client hủy request; kết quả có thể chưa rõ nếu side effect đã xảy ra |
| Connect timeout | Thời gian tối đa để thiết lập kết nối đến upstream | Kết nối thất bại trước khi request được xử lý đầy đủ |
| Read/response timeout | Giới hạn thời gian chờ dữ liệu phản hồi hoặc khoảng im lặng tùy implementation | Client/proxy có thể đóng kết nối hoặc đánh dấu upstream lỗi |
| Idle timeout | Thời gian một kết nối không có hoạt động trước khi bị đóng | Kết nối nhàn rỗi bị đóng; không nhất thiết giới hạn request đang hoạt động |
| Keep-alive timeout | Thời gian giữ kết nối để tái sử dụng giữa các request | Kết nối persistent được đóng sau khi idle |
| Deregistration / connection draining delay | Thời gian load balancer giữ backend ở trạng thái draining để request/kết nối hiện tại kết thúc | Kết nối còn lại có thể bị đóng hoặc backend bị loại khỏi pool |
| Application drain timeout | Thời gian ứng dụng chờ request/stream đang chạy kết thúc sau khi ngừng nhận việc mới | Request còn lại bị hủy hoặc xử lý theo fallback |
| Termination grace period | Thời gian orchestrator cho tiến trình kết thúc trước khi kill cưỡng bức | Hết hạn thì tiến trình có thể nhận SIGKILL hoặc bị kết thúc cưỡng bức |

Đặc biệt, idle timeout không phải request timeout. Một request đang truyền dữ liệu liên tục có thể sống lâu hơn idle timeout; ngược lại, một kết nối keep-alive nhàn rỗi có thể bị đóng dù không có request nào đang chạy.

## 3. Xây dựng timeout budget theo thứ tự

Timeout phải được thiết kế theo đường đi của request. Ví dụ một request đi từ client qua CDN, global load balancer, ingress, service và database. Mỗi tầng có thể áp dụng timeout riêng. Nếu tầng phía trước hết hạn trước tầng xử lý, client có thể nhận lỗi trong khi service phía sau vẫn tiếp tục làm việc.

Một nguyên tắc thực hành là:

- Deadline xử lý ở ứng dụng phải nằm trong ngân sách tổng của request.
- Timeout của dependency/downstream phải ngắn hơn phần thời gian còn lại của request upstream.
- Proxy/load balancer cần đủ thời gian chờ phản hồi hợp lệ từ upstream, có tính đến overhead mạng.
- Client timeout thường dài hơn deadline xử lý phía server một khoảng hợp lý để nhận được phản hồi hoặc lỗi có kiểm soát.
- Drain window phải đủ cho các request được phép tiếp tục, nhưng không vượt quá thời gian tiến trình được phép tồn tại khi shutdown.

Ví dụ minh họa cho một API có deadline tổng 30 giây:

| Thành phần | Ngân sách ví dụ |
|---|---:|
| Client timeout | 35 giây |
| Gateway upstream timeout | 32 giây |
| Application request deadline | 28 giây |
| Database statement timeout | 8 giây |
| External API timeout | 6 giây |

Các giá trị này chỉ minh họa quan hệ giữa các tầng. Nếu ứng dụng gọi tuần tự nhiều dependency, cần tính tổng thời gian; nếu gọi song song, cần tính thời gian của nhánh dài nhất và overhead. Không đặt từng dependency timeout 28 giây rồi kỳ vọng request tổng 28 giây vẫn được bảo vệ.

### 3.1. Drain budget và termination budget

Khi shutdown, cần cộng các giai đoạn diễn ra tuần tự. Ví dụ:

\[
T_{grace} \geq T_{propagation} + T_{drain} + T_{cleanup} + T_{safety}
\]

Trong đó:

- `T_propagation`: thời gian routing/LB/service discovery ngừng gửi request mới.
- `T_drain`: thời gian chờ request/stream đang chạy.
- `T_cleanup`: thời gian đóng listener, pool và tài nguyên.
- `T_safety`: phần dự phòng cho scheduler, network jitter và xử lý shutdown.
- `T_grace`: thời gian orchestrator cho phép tiến trình kết thúc.

Nếu `preStop` hook thực hiện chờ propagation trước khi SIGTERM được gửi, thời gian hook vẫn tiêu thụ termination grace period. Không được cộng `preStop` bên ngoài ngân sách grace period.

Ví dụ Kubernetes có `terminationGracePeriodSeconds = 90`: hook drain/propagation dùng tối đa 10 giây, ứng dụng chờ in-flight tối đa 65 giây, cleanup 10 giây và giữ 5 giây dự phòng. Tổng là 90 giây. Nếu thời gian drain thực tế có thể lên đến 5 phút, cấu hình này không đủ; cần rút ngắn request, hỗ trợ checkpoint/cancel hoặc tăng grace period có tính toán.

## 4. Chọn drain duration theo workload

Không có một drain duration đúng cho mọi dịch vụ. Cần phân tích phân bố thời gian xử lý, không chỉ nhìn thời gian trung bình.

| Workload | Đặc điểm | Cách chọn drain |
|---|---|---|
| API ngắn | Phần lớn request hoàn tất trong vài trăm ms đến vài giây | Drain theo p99/p99.9 và giới hạn request deadline |
| Upload/download | Có request truyền dữ liệu lâu | Cho phép hoàn tất trong giới hạn; hỗ trợ resume nếu có thể |
| Long polling | Request chờ sự kiện trong thời gian dài | Có giới hạn tối đa, báo client reconnect hoặc kết thúc có kiểm soát |
| HTTP/2/gRPC | Nhiều stream dùng chung một connection | Ngừng nhận stream mới, cho stream hiện tại hoàn tất trong grace window |
| WebSocket | Kết nối hai chiều có thể kéo dài hàng giờ | Gửi tín hiệu reconnect/close hoặc drain theo thời hạn rõ ràng |
| Batch/worker | Tác vụ có thể kéo dài nhiều phút | Checkpoint, lease hoặc chia tác vụ thành bước có thể tiếp tục |

Nếu p99 request là 8 giây nhưng có một số request kéo dài 10 phút, drain 10 phút cho mọi instance có thể làm rollout quá chậm. Hãy đặt request deadline hợp lý, tách workload dài khỏi API ngắn hoặc thiết kế resumable operation thay vì kéo dài toàn bộ drain chỉ để phục vụ một số request bất thường.

### 4.1. Dùng percentile thay vì average

Average che khuất tail latency. Ví dụ thời gian xử lý có phân bố: 95% request dưới 1 giây, 4% dưới 8 giây và 1% kéo dài 40 giây. Drain 5 giây có thể ngắt một phần request hợp lệ; drain 45 giây có thể phù hợp nếu SLA cho phép nhưng làm tăng thời gian thay instance.

Hãy xem p95/p99/p99.9, max duration, số request vượt deadline và phân bố theo route. Đặt giới hạn tối đa để một request lỗi không giữ instance vô hạn.

## 5. Xử lý request chưa hoàn tất

Khi bắt đầu drain, mỗi request đang chạy nên có một chính sách rõ ràng:

1. **Complete:** tiếp tục cho đến khi response hoàn tất và side effect được commit.
2. **Cancel:** gửi cancellation signal để dừng công việc an toàn khi không còn đủ thời gian hoặc client đã hủy.
3. **Checkpoint/resume:** lưu tiến độ bền vững để request/tác vụ có thể tiếp tục ở instance khác.
4. **Retry:** chỉ cho phép retry khi biết thao tác an toàn hoặc có idempotency key; tránh tạo side effect trùng.
5. **Reject new work:** trả lỗi có thể retry cho request mới đến nhầm instance trong lúc routing đang hội tụ.

Không phải request nào cũng có thể hoàn tất. Nếu client đã đóng kết nối, việc tiếp tục tính toán có thể lãng phí tài nguyên. Nếu thao tác đã ghi dữ liệu nhưng response chưa về client, retry mù quáng có thể tạo bản ghi trùng. Cần phân biệt trạng thái “chưa bắt đầu”, “đang thực thi”, “đã commit nhưng chưa phản hồi” và “đã hoàn tất”.

### 5.1. Cancellation phải có tính hợp tác

Không nên cưỡng bức dừng thread hoặc task ở giữa thao tác ghi. Thay vào đó, truyền cancellation token hoặc deadline đến các lớp xử lý để chúng dừng tại điểm an toàn:

- Ngừng bắt đầu bước nghiệp vụ mới.
- Hủy truy vấn hoặc HTTP call nếu chưa tạo side effect không thể đảo ngược.
- Hoàn tất transaction hoặc rollback transaction chưa commit.
- Ghi checkpoint sau khi lưu trạng thái tiến độ.
- Đóng stream và giải phóng tài nguyên.

Nếu dependency không hỗ trợ cancellation, phải đặt timeout ở client và kiểm tra trạng thái kết quả trước khi retry.

### 5.2. Idempotency và kết quả không rõ ràng

Một request có thể đã được xử lý thành công ở server nhưng response bị mất khi connection đóng. Client nhìn thấy timeout nhưng server/database đã commit. Đối với thao tác tạo đơn, thanh toán hoặc gửi lệnh, nên dùng idempotency key hoặc operation ID để retry không tạo hành động trùng.

Ví dụ:

```http
POST /payments
Idempotency-Key: payment-attempt-8f31
Content-Type: application/json
```

Server lưu kết quả theo key và trả lại kết quả đã có khi nhận cùng thao tác lần nữa. Key cần gắn với đúng người dùng/tenant và payload; không tái sử dụng một key cho hai nghiệp vụ khác nhau.

## 6. Connection draining theo giao thức

### 6.1. HTTP/1.1 keep-alive

Với HTTP/1.1, một TCP connection có thể mang nhiều request tuần tự. Khi drain:

- Ngừng chấp nhận connection mới tại listener hoặc load balancer.
- Với connection đang mở, có thể trả `Connection: close` trong response cuối để client không tái sử dụng connection.
- Cho request hiện tại hoàn tất trong deadline.
- Sau khi response hoàn tất, đóng connection có kiểm soát.

Header `Connection: close` chỉ áp dụng cho HTTP/1.x hop tương ứng; proxy có thể quản lý connection client và upstream riêng. Không giả định header này tự động đóng mọi connection giữa các tầng.

### 6.2. HTTP/2

HTTP/2 multiplex nhiều stream trên cùng một TCP connection. Đóng TCP ngay lập tức có thể làm nhiều stream bị reset cùng lúc. Server/proxy có thể gửi `GOAWAY` để thông báo không nhận stream mới, trong khi cho stream đã được chấp nhận hoàn tất. Cần hiểu `last-stream-id`, retry behavior và implementation của HTTP/2 stack.

Trong lúc drain, không nên tiếp tục nhận stream mới vô hạn chỉ vì connection đã được thiết lập từ trước. Sau khi stream đang chạy hoàn tất hoặc hết grace window, đóng connection.

### 6.3. gRPC

gRPC thường chạy trên HTTP/2. Với graceful stop, server ngừng nhận RPC mới và cho RPC đang chạy hoàn tất trong thời gian giới hạn. RPC streaming có thể kéo dài; client cần hỗ trợ reconnect hoặc resume nếu nghiệp vụ yêu cầu.

Nếu client có retry policy, cần giới hạn retry budget và chỉ retry RPC an toàn. Không để retry tạo một luồng request mới liên tục đến instance đang drain hoặc gây duplicate side effect.

### 6.4. WebSocket và server-sent events

WebSocket là kết nối hai chiều lâu dài; server không thể chuyển một phiên đang mở sang instance khác bằng cách đổi route thông thường. Có thể gửi thông điệp ứng dụng yêu cầu client reconnect, đóng với close code phù hợp và cung cấp jitter để tránh tất cả client kết nối lại cùng lúc.

Với Server-Sent Events hoặc long polling, server có thể kết thúc stream có kiểm soát sau khi gửi event/checkpoint cuối. Client reconnect bằng cursor hoặc Last-Event-ID để không bỏ lỡ dữ liệu. Cần bảo đảm event delivery có semantics rõ ràng, vì client có thể nhận lặp hoặc bỏ sót event ở ranh giới reconnect.

## 7. Kubernetes termination lifecycle

Khi Pod bị xóa hoặc thay thế, Kubernetes bắt đầu termination. `terminationGracePeriodSeconds` xác định khoảng thời gian cho quá trình kết thúc; hook `preStop` chạy trong khoảng thời gian này và SIGTERM được gửi đến tiến trình sau khi hook hoàn tất. Nếu tiến trình chưa thoát khi grace period hết, nó có thể bị kết thúc cưỡng bức.

Một mẫu cấu hình minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
```

Trong ví dụ, `/internal/drain` yêu cầu ứng dụng chuyển sang trạng thái drain và trả readiness false. Handler phải được bảo vệ để chỉ kubelet hoặc thành phần nội bộ được phép gọi. Ứng dụng cần bắt SIGTERM để đợi in-flight request và đóng tài nguyên.

### 7.1. Readiness không thay thế drain

Readiness probe báo Pod có nên nhận traffic mới qua Service hay không. Khi readiness thất bại, endpoint có thể được loại khỏi tập endpoint sẵn sàng, nhưng việc cập nhật EndpointSlice, kube-proxy, ingress hoặc load balancer có độ trễ. Kết nối hiện tại cũng có thể tiếp tục tồn tại.

Do đó, ứng dụng cần:

- Chuyển readiness false khi bắt đầu drain.
- Ngừng accept request mới ở application listener hoặc trả phản hồi retryable nếu request đến trong lúc routing hội tụ.
- Hỗ trợ graceful close cho connection/stream hiện tại.
- Theo dõi thời gian từ lúc drain đến request cuối cùng.

### 7.2. preStop và SIGTERM

`preStop` thường dùng để gọi endpoint bắt đầu drain hoặc chờ một khoảng propagation ngắn. Vì thời gian hook nằm trong grace period, tránh đặt `sleep` dài mà không trừ vào ngân sách drain còn lại. Nếu ứng dụng có thể tự cập nhật readiness và bắt SIGTERM đúng cách, giữ hook đơn giản để tránh hai nơi cùng quản lý trạng thái không nhất quán.

### 7.3. PodDisruptionBudget và rollout strategy

PodDisruptionBudget giới hạn số Pod có thể bị gián đoạn trong một số voluntary disruption thông qua eviction API. Nó không tự bảo đảm request hoàn tất và không thay thế `terminationGracePeriodSeconds`, readiness hoặc connection draining.

Với Rolling Update, `maxUnavailable: 0` và `maxSurge: 1` có thể giữ capacity trong lúc Pod mới khởi động, nhưng cần đủ tài nguyên node. Cấu hình này không tự bảo đảm mọi request được drain; logic ứng dụng và grace period vẫn phải đúng.

## 8. Load balancer và cloud target draining

Cloud load balancer thường có trạng thái deregistering/draining và một khoảng delay để connection hiện tại kết thúc. Tên tham số và hành vi tùy nhà cung cấp, loại load balancer và protocol.

Khi cấu hình:

- Xác định thời điểm target bị đánh dấu draining so với lúc ứng dụng nhận SIGTERM.
- Đảm bảo không có request mới được route đến target sau khi quá trình deregistration hội tụ.
- Đặt deregistration delay phù hợp với thời gian request/stream tối đa được hỗ trợ.
- Kiểm tra kết nối persistent, HTTP/2, WebSocket và client retry.
- Xác minh health check không đưa target đang drain trở lại trạng thái nhận traffic.
- Theo dõi active connection, target state và request cuối cùng đến target.

Nếu cloud load balancer và Kubernetes ingress cùng quản lý routing, cần xác định thứ tự drain. Hai tầng có thể có propagation time khác nhau; đặt timeout chỉ ở một tầng không đủ để bảo đảm toàn bộ đường đi đã ngừng nhận request mới.

## 9. Chọn thứ tự timeout giữa các tầng

Một cấu hình tốt tạo ra deadline tăng dần theo hướng từ dependency đến client, đồng thời đặt drain window riêng cho shutdown. Ví dụ cho API:

```text
Database statement timeout       5s
External dependency timeout      8s
Application request deadline    20s
Ingress upstream timeout        23s
Client timeout                  25s
```

Các giá trị chỉ mang tính minh họa. Nếu ứng dụng có nhiều dependency gọi tuần tự, tổng thời gian của chúng phải nằm trong application deadline. Với request streaming, response timeout có thể là idle timeout thay vì tổng duration; cần cấu hình đúng loại timeout của proxy.

Khi instance bắt đầu drain, request mới không nên bắt đầu một deadline mới dài hơn thời gian còn lại của instance. Có thể từ chối request mới ở instance đang drain để client/proxy chọn backend khác. Request đã được chấp nhận cần có deadline hữu hạn và không vượt quá drain deadline.

### 9.1. Ví dụ tính ngân sách shutdown

Giả sử:

- Load balancer cần tối đa 8 giây để ngừng gửi request mới.
- Ứng dụng cho phép request đang chạy thêm tối đa 45 giây.
- Đóng connection pool và telemetry cần 7 giây.
- Phần dự phòng là 10 giây.

Khi đó:

\[
T_{grace} \geq 8 + 45 + 7 + 10 = 70\text{ giây}
\]

Có thể đặt grace period 80 giây để có thêm biên an toàn nếu tài nguyên cho phép. Sau khi triển khai, đo p99 drain duration thực tế và số request bị cắt; điều chỉnh bằng dữ liệu thay vì chỉ tăng timeout khi có lỗi.

## 10. Rollout, rollback và yêu cầu chưa hoàn tất

Drain cần hoạt động nhất quán trong cả deploy và rollback. Khi rollback, phiên bản cũ được khởi động lại nhưng request đang chạy trên phiên bản mới vẫn cần được xử lý theo cùng quy tắc.

| Tình huống | Hành động đề xuất |
|---|---|
| Request ngắn đang chạy | Đợi hoàn tất và trả response trước khi đóng connection |
| Request vượt drain deadline | Hủy có kiểm soát; bảo đảm client retry an toàn nếu cần |
| Giao dịch đã commit nhưng response chưa gửi | Tra cứu theo operation/idempotency key, không thực hiện lại mù quáng |
| Upload chưa hoàn tất | Dùng resumable upload hoặc báo client tiếp tục từ offset đã lưu |
| gRPC stream đang mở | Ngừng nhận stream mới, cho stream hiện tại hoàn tất hoặc gửi tín hiệu reconnect |
| WebSocket lâu dài | Gửi yêu cầu reconnect, đóng có kiểm soát và hỗ trợ resume session |
| Request phụ thuộc schema mới | Xác minh phiên bản cũ tương thích trước rollback; không để request bị xử lý với schema không hỗ trợ |

Đừng coi HTTP 499/502/503 hoặc client timeout là bằng chứng request chưa tạo side effect. Cần đối chiếu operation ID và trạng thái dữ liệu trước khi retry hoặc rollback nghiệp vụ.

## 11. Quan sát drain và xác định timeout phù hợp

Các metric nên được phân tách theo service, version, instance và route:

| Metric | Ý nghĩa |
|---|---|
| `drain_started_total` | Số lần instance bắt đầu drain |
| `drain_duration_seconds` | Thời gian từ bắt đầu drain đến khi thoát |
| `in_flight_requests` | Số request/stream đang chạy tại mỗi thời điểm |
| `requests_completed_during_drain` | Request hoàn tất trong cửa sổ drain |
| `requests_cancelled_on_shutdown` | Request bị hủy do shutdown |
| `new_requests_after_drain` | Request mới vẫn đến sau khi instance đã drain |
| `connection_close_reason` | Lý do connection bị đóng/reset |
| `termination_grace_exceeded_total` | Số lần tiến trình vượt grace period |
| `upstream_reset` / `gateway_timeout` | Lỗi do kết nối hoặc timeout ở tầng proxy |
| `client_retry_total` | Số lần client retry sau khi connection bị đóng |

Quan sát theo percentile của drain duration và request duration. Nếu drain thường xuyên chạm đúng giới hạn, đó có thể là dấu hiệu timeout quá ngắn, request không có deadline hoặc connection dài chưa có chính sách reconnect.

Nên có dashboard hiển thị timeline: bắt đầu drain, readiness false, target deregistered, request cuối cùng, in-flight về 0, cleanup hoàn tất và process exit. Timeline giúp tìm chính xác tầng nào giữ instance lâu hoặc vẫn gửi request mới.

## 12. Ví dụ thực hành: Rolling Update dịch vụ checkout

Giả sử `checkout-api` có bốn Pod, p99 request là 6 giây, request tối đa được phép chạy 20 giây và một số kết nối HTTP/2 có stream đang hoạt động. Nhóm chọn grace period 50 giây.

**Bước 1 — Bắt đầu drain.** Pod nhận yêu cầu drain, chuyển readiness false và thông báo load balancer/ingress ngừng gửi request mới. Ứng dụng vẫn giữ listener đủ lâu để xử lý các connection hiện tại nhưng từ chối bắt đầu request mới nếu routing chưa hội tụ.

**Bước 2 — Chờ propagation.** Nhóm đo thời gian từ readiness false đến khi request mới không còn đến Pod. Trong ví dụ, thời gian p99 là 4 giây; cấu hình ngân sách 6 giây để có dự phòng.

**Bước 3 — Xử lý in-flight.** Request đã bắt đầu tiếp tục trong giới hạn 20 giây. Server gửi GOAWAY cho HTTP/2 để ngăn stream mới, cho stream hiện tại hoàn tất. Client có retry policy với idempotency key cho thao tác ghi.

**Bước 4 — Đóng tài nguyên.** Khi in-flight về 0 hoặc hết drain deadline, ứng dụng đóng listener, connection pool và telemetry. Tổng ngân sách dự kiến: 6 giây propagation + 20 giây drain + 7 giây cleanup + 5 giây dự phòng = 38 giây, thấp hơn grace period 50 giây.

**Bước 5 — Xác minh.** Kiểm tra request mới sau drain, số reset, client retry, 5xx, termination grace exceeded và Pod mới Ready. Chỉ tiếp tục rollout batch tiếp theo khi các chỉ số nằm trong ngưỡng.

Nếu một stream vẫn kéo dài quá 20 giây, server thực hiện close/reconnect theo giao thức; không giữ Pod vô thời hạn. Nếu thao tác ghi đã commit trước khi response bị ngắt, client retry bằng cùng idempotency key để nhận lại kết quả đã lưu.

## 13. Checklist trước khi deploy

### Timeout và deadline

- [ ] Đã phân biệt request deadline, connect/read timeout, idle/keep-alive timeout, drain delay và termination grace period.
- [ ] Request có deadline hữu hạn; downstream timeout nằm trong ngân sách còn lại.
- [ ] Drain duration dựa trên p95/p99/p99.9 và đặc tính route/stream.
- [ ] Grace period đủ cho propagation, drain, cleanup và safety margin.
- [ ] `preStop` được tính bên trong termination grace period.

### Connection và request đang chạy

- [ ] Instance ngừng nhận request/stream mới trước khi đóng listener.
- [ ] HTTP/1.1 keep-alive được đóng sau response phù hợp.
- [ ] HTTP/2/gRPC có GOAWAY/graceful stop hoặc cơ chế tương đương.
- [ ] WebSocket/long polling có reconnect, close và resume policy.
- [ ] Request chưa hoàn tất có chính sách complete, cancel, checkpoint hoặc retry.
- [ ] Side effect có idempotency key hoặc operation ID; không retry mù quáng.

### Orchestrator và routing

- [ ] Readiness, EndpointSlice, ingress và load balancer được phối hợp.
- [ ] Đã đo propagation/deregistration delay thực tế.
- [ ] Kubernetes `terminationGracePeriodSeconds`, `preStop` và SIGTERM handler được kiểm thử.
- [ ] Rolling Update không thay quá nhiều instance cùng lúc.
- [ ] Có metric drain duration, in-flight, reset, retry và grace period exceeded.
- [ ] Đã diễn tập deploy và rollback khi có request đang chạy.

Thiết lập drain và timeout đúng giúp instance cũ rời hệ thống mà không cắt đột ngột các request hợp lệ. Hãy xác định rõ thời điểm ngừng nhận việc mới, giới hạn thời gian chờ, cách xử lý request chưa hoàn tất và ngân sách cleanup; sau đó đo hành vi thực tế qua từng tầng routing và ứng dụng trước khi áp dụng rộng cho production.
