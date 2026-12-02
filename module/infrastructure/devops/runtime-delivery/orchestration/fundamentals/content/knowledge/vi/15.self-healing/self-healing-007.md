# Thiết kế ứng dụng chịu được việc bị thay thế vào thời điểm bất kỳ

Trong Kubernetes, Pod có thể bị thay thế khi rollout phiên bản mới, scale in, drain node, tự phục hồi sau lỗi hoặc được scheduler đặt lại sau sự cố. Container cũng có thể restart khi tiến trình thoát hoặc bị liveness probe kết luận không khỏe. Đây là hành vi bình thường của nền tảng điều phối.

Một ứng dụng bền vững cần chấp nhận rằng tiến trình hiện tại có thể dừng bất cứ lúc nào. Khi Pod cũ biến mất, Pod mới phải có thể khởi động, nhận traffic, tiếp tục công việc và kết nối lại với các dịch vụ phụ thuộc mà không làm mất dữ liệu đã xác nhận hoặc tạo tác động trùng lặp.

Thiết kế này thường bắt đầu bằng việc tách dữ liệu cần tồn tại khỏi vòng đời Pod, làm cho thao tác có thể retry an toàn, xử lý tín hiệu dừng đúng cách và chỉ nhận traffic khi ứng dụng thật sự sẵn sàng. Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, đây là nền tảng để kết hợp self-healing, rollout, scheduling và autoscaling thành một hệ thống có thể thay thế workload liên tục.

## 1. Giả định Pod có thể biến mất

Pod là đơn vị thực thi có vòng đời hữu hạn. Kubernetes duy trì trạng thái mong muốn của controller, chẳng hạn Deployment yêu cầu ba replica, nhưng không cam kết giữ nguyên một Pod cụ thể mãi mãi.

Pod có thể bị thay thế trong các trường hợp:

- Deployment rollout khi cập nhật image hoặc cấu hình Pod template.
- ReplicaSet tạo Pod mới để bù replica bị thiếu.
- Node bị drain để bảo trì hoặc nâng cấp.
- Node mất kết nối, gặp lỗi phần cứng hoặc bị đánh dấu không còn khả dụng.
- Scheduler không thể giữ Pod trên node cũ và controller tạo Pod thay thế.
- Autoscaler giảm replica hoặc thu hẹp node pool.
- Pod bị evict khi node chịu áp lực CPU, memory hoặc ephemeral storage.
- Container restart sau crash, OOMKilled hoặc liveness probe thất bại.

Vì vậy, không nên xem tên Pod, IP Pod, filesystem tạm hoặc bộ nhớ tiến trình là định danh hay kho dữ liệu lâu dài.

### Pod replacement khác container restart

Hai sự kiện này có tác động khác nhau:

| Sự kiện | Điều gì được tạo lại? | Dữ liệu RAM | Writable layer | emptyDir | PVC |
|---|---|---|---|---|---|
| Container restart trong cùng Pod | Container/tiến trình | Mất | Mất; container mới có lớp ghi mới | Còn khi Pod còn | Còn |
| Pod bị xóa và tạo mới | Pod và các container | Mất | Mới | Mới | Có thể gắn lại nếu storage cho phép |
| Pod chuyển node | Pod mới trên node khác | Mất | Mới | Mới | Phụ thuộc driver, topology và khả năng attach |
| Node hỏng | Các Pod trên node cần được phục hồi | Mất | Có thể không truy cập được | Mất theo Pod/node | Phụ thuộc backend; local PV có thể không còn truy cập |

Không nên dựa vào writable layer để lưu dữ liệu quan trọng. Với file cần tồn tại qua Pod replacement, hãy dùng PVC hoặc object storage phù hợp; với dữ liệu nghiệp vụ, thường nên dùng database hoặc dịch vụ dữ liệu có cơ chế durability rõ ràng.

## 2. Thiết kế stateless ở tầng thực thi

Một ứng dụng stateless không có nghĩa là hệ thống không có dữ liệu. Nó có nghĩa một replica có thể bị thay thế mà không cần giữ trạng thái riêng trong bộ nhớ hoặc filesystem cục bộ để tiếp tục phục vụ request.

Một thiết kế phổ biến:

- Pod API xử lý request và có thể được tạo lại bất cứ lúc nào.
- Database giữ dữ liệu nghiệp vụ có thẩm quyền.
- Distributed cache giữ bản sao có thể tái tạo hoặc dữ liệu tạm được chia sẻ.
- Object storage giữ file tải lên và kết quả xuất.
- Message broker giữ công việc bất đồng bộ và trạng thái giao nhận.
- Session store dùng chung giữ session nếu ứng dụng cần duy trì phiên người dùng.

~~~mermaid
flowchart TD
    C["Client"] --> S["Service"]
    S --> A1["API Pod A"]
    S --> A2["API Pod B"]
    A1 --> DB["Database: source of truth"]
    A2 --> DB
    A1 --> CACHE["Distributed cache"]
    A2 --> CACHE
    A1 --> OBJ["Object storage"]
    A2 --> OBJ
    A1 --> Q["Message broker"]
    A2 --> Q
~~~

Nếu Pod A bị thay thế, Service có thể chuyển request sang Pod B. Pod B đọc dữ liệu từ nơi lưu trữ dùng chung và tiếp tục phục vụ. Việc khởi tạo một replica mới không cần sao chép heap hoặc session cục bộ từ Pod cũ.

### Không giữ nguồn dữ liệu có thẩm quyền trong RAM cục bộ

RAM cục bộ phù hợp với cache, buffer và dữ liệu có thể tạo lại. Nó không phù hợp làm nơi duy nhất lưu:

- Đơn hàng đã xác nhận.
- Số dư tài khoản hoặc trạng thái thanh toán.
- Session bắt buộc phải tồn tại qua restart.
- Offset hoặc checkpoint duy nhất của tác vụ.
- Kết quả công việc mà client đã được thông báo là hoàn tất.

Nếu ứng dụng dùng cache cục bộ, cần xác định cache miss sẽ đọc từ đâu, cache có thể stale trong bao lâu và điều gì xảy ra khi mọi replica cùng khởi động lại.

### Session không nên phụ thuộc một Pod cụ thể

Nếu session chỉ nằm trong RAM của Pod A, request kế tiếp có thể được Service chuyển đến Pod B và không tìm thấy session. Session affinity có thể tăng xác suất request quay lại cùng Pod, nhưng không bảo vệ session khi Pod A bị xóa.

Các lựa chọn:

- Lưu session trong database hoặc distributed cache.
- Dùng token tự chứa có chữ ký khi dữ liệu và chính sách bảo mật phù hợp.
- Giữ trạng thái phiên ở dịch vụ identity/session riêng.

Token tự chứa cần xử lý expiration, revocation và dữ liệu nhạy cảm. Không đưa bí mật hoặc thông tin nhạy cảm vào payload chỉ vì payload được ký; chữ ký bảo vệ tính toàn vẹn chứ không tự mã hóa nội dung.

## 3. Phân loại state trước khi chọn nơi lưu

Không phải mọi dữ liệu đều cần cùng một mức độ bền vững.

| Loại state | Ví dụ | Nơi lưu phù hợp | Hành vi khi Pod bị thay thế |
|---|---|---|---|
| Cache có thể tái tạo | Sản phẩm phổ biến, kết quả truy vấn | RAM cục bộ hoặc distributed cache | Cache cục bộ được nạp lại; cache dùng chung tiếp tục tồn tại theo dịch vụ |
| Session cần chia sẻ | Phiên đăng nhập, giỏ hàng | Session store/database | Pod mới đọc được session |
| Dữ liệu nghiệp vụ | Đơn hàng, thanh toán, tài khoản | Database có durability và backup | Pod mới đọc trạng thái đã commit |
| File người dùng | Ảnh, tài liệu, file tải lên | Object storage hoặc PVC phù hợp | Pod mới truy cập cùng đối tượng/file |
| Công việc đang xử lý | Message, job, offset, checkpoint | Broker/queue hoặc durable job store | Worker mới có thể nhận lại hoặc tiếp tục từ checkpoint |
| Dữ liệu tạm theo Pod | File trung gian, scratch space | emptyDir | Mất khi Pod bị xóa; công việc phải có thể tạo lại |

Hãy xác định source of truth cho mỗi loại dữ liệu. Nếu database là nguồn có thẩm quyền, cache chỉ là bản sao. Không để nhiều replica tự cập nhật các bản sao độc lập mà không có quy tắc đồng bộ hoặc giải quyết xung đột.

## 4. Làm cho request có thể retry an toàn

Khi Pod bị thay thế, client có thể không biết request trước đó đã được xử lý hay chưa. Ví dụ, API nhận yêu cầu tạo đơn hàng, ghi database thành công rồi Pod bị dừng trước khi gửi response. Client thấy timeout và gửi lại request. Nếu lần gửi lại tạo thêm đơn hàng, một sự cố vòng đời Pod đã trở thành lỗi nghiệp vụ.

Để xử lý, cần thiết kế thao tác có tính **idempotent**.

### Idempotency

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng một định danh yêu cầu mà kết quả nghiệp vụ không bị nhân đôi.

Ví dụ API tạo đơn hàng nhận `Idempotency-Key` do client tạo:

~~~text
POST /orders
Idempotency-Key: 7f1a...

{
  "cartId": "cart-42",
  "customerId": "customer-18"
}
~~~

Backend có thể:

1. Ghi key cùng kết quả xử lý vào database bằng unique constraint.
2. Nếu key đã tồn tại, trả lại kết quả của lần xử lý trước.
3. Nếu chưa tồn tại, thực hiện transaction tạo đơn hàng và lưu kết quả.
4. Chỉ trả thành công sau khi transaction được commit.

Idempotency key cần được giữ đủ lâu cho cửa sổ retry và gắn với phạm vi người dùng/operation phù hợp. Không dùng một key chung cho mọi request.

### Không nhầm idempotency với “chạy một lần”

Trong hệ phân tán, client, proxy, broker hoặc worker có thể gửi lại request khi không nhận được xác nhận. Hệ thống thường cần chấp nhận at-least-once delivery và bảo đảm consumer xử lý trùng an toàn.

Ví dụ:

- Consumer nhận message `payment-request-123`.
- Worker ghi trạng thái thanh toán vào database.
- Worker bị thay thế trước khi ack message.
- Broker gửi lại message cho worker khác.
- Worker mới kiểm tra event ID/unique constraint và nhận ra tác vụ đã hoàn tất, sau đó ack mà không tạo thanh toán thứ hai.

Nếu side effect nằm ngoài database, chẳng hạn gọi API thanh toán, cần dùng idempotency key mà nhà cung cấp hỗ trợ hoặc lưu trạng thái xử lý có kiểm soát. Chỉ kiểm tra một biến trong RAM không đủ vì biến đó mất khi Pod bị thay thế.

## 5. Ghi dữ liệu và xác nhận hoàn tất theo đúng thứ tự

Ứng dụng không nên trả thành công trước khi dữ liệu cần bảo đảm đã được ghi vào nơi có durability phù hợp.

Một luồng xử lý đơn hàng có thể là:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API Pod
    participant D as Database
    participant Q as Message broker
    C->>A: Tạo đơn hàng + idempotency key
    A->>D: Transaction: order + outbox event
    D-->>A: Commit thành công
    A-->>C: Trả kết quả đơn hàng
    Note over A,Q: Worker outbox phát event sau commit
    A->>Q: Publish event
    Q-->>A: Broker xác nhận
~~~

Nếu ứng dụng cần phối hợp database và message broker, transactional outbox giúp ghi dữ liệu nghiệp vụ và event cần phát trong cùng transaction database. Một worker có thể phát event sau đó. Consumer cần idempotent vì publish hoặc delivery có thể lặp.

Với file tải lên, có thể upload vào object storage trước, kiểm tra checksum/metadata, rồi mới commit bản ghi tham chiếu trong database. Nếu Pod bị thay thế giữa chừng, hệ thống cần có quy trình dọn object mồ côi hoặc tiếp tục xử lý theo upload ID.

## 6. Worker và job phải chịu được việc bị dừng giữa chừng

Một worker có thể bị thay thế khi đang xử lý job dài. Cần thiết kế checkpoint, lease hoặc cơ chế giao việc có thể phục hồi.

### Checkpoint

Với tác vụ xử lý dữ liệu lớn, lưu tiến độ ở nơi bền vững:

- ID bản ghi hoặc partition đã xử lý.
- Offset message đã commit.
- Vị trí trong file hoặc batch.
- Trạng thái các bước của workflow.

Checkpoint cần được cập nhật theo thứ tự nhất quán với kết quả đã commit. Nếu checkpoint được ghi trước kết quả, worker mới có thể bỏ qua dữ liệu chưa xử lý. Nếu kết quả được ghi trước checkpoint, worker có thể chạy lại một phần; khi đó cần idempotency.

### Lease và khóa phân tán

Không dùng mutex trong RAM để bảo vệ tài nguyên dùng chung giữa nhiều replica. Mỗi Pod có mutex riêng, nên hai Pod vẫn có thể cùng nghĩ mình đang giữ khóa.

Có thể dùng lease/lock ở hệ thống dùng chung, chẳng hạn database, coordination service hoặc Kubernetes Lease API. Cần xử lý:

- Lease có thời hạn và được gia hạn.
- Worker mất kết nối có thể không biết lease đã hết hạn.
- Một worker cũ có thể tiếp tục chạy sau khi worker mới đã nhận lease.
- Fencing token hoặc version tăng dần giúp hệ thống đích từ chối thao tác của worker cũ.

Lease không tự ngăn mọi race condition. Dịch vụ nhận thao tác cần xác thực ownership/version nếu yêu cầu tính đúng đắn cao.

### Job và CronJob

Kubernetes Job/CronJob có thể tạo Pod mới khi Pod cũ thất bại theo cấu hình. Điều đó không đồng nghĩa mỗi tác vụ chỉ chạy đúng một lần. Với side effect quan trọng, worker vẫn cần idempotency, checkpoint, timeout và quy tắc xử lý message trùng.

## 7. Xử lý tín hiệu dừng và graceful shutdown

Khi Kubernetes kết thúc Pod, kubelet bắt đầu quy trình termination. Thông thường, endpoint của Pod được đánh dấu terminating và không còn được xem là endpoint sẵn sàng cho traffic mới; kubelet thực thi `preStop` nếu có, sau đó gửi tín hiệu dừng (mặc định là SIGTERM) đến tiến trình chính. Nếu tiến trình không thoát trước khi hết `terminationGracePeriodSeconds`, runtime có thể gửi SIGKILL.

Thời gian chạy `preStop` nằm trong khoảng grace period này. Do đó, không nên đặt hook chờ lâu rồi mới bắt đầu shutdown mà không tính tổng thời gian.

### Ứng dụng nên làm gì khi nhận SIGTERM?

1. Đánh dấu tiến trình đang shutdown và không nhận request mới.
2. Đổi readiness sang false hoặc kích hoạt chế độ drain.
3. Đóng listener hoặc ngừng nhận message mới.
4. Chờ request đang xử lý hoàn tất trong thời hạn cho phép.
5. Commit dữ liệu, lưu checkpoint và ack công việc đã hoàn tất.
6. Đóng connection pool, producer/consumer và client tới dịch vụ phụ thuộc.
7. Thoát trước khi grace period kết thúc.

Nếu công việc không thể hoàn tất trong thời hạn, cần lưu trạng thái để worker mới có thể tiếp tục an toàn. Không giữ Pod vô hạn chỉ để chờ một request bị treo.

### PID 1 và xử lý tín hiệu

Trong container, tiến trình chính thường chạy với PID 1. Nếu entrypoint dùng shell wrapper không chuyển tiếp tín hiệu đúng cách, ứng dụng có thể không nhận SIGTERM. Dùng exec form cho ENTRYPOINT/CMD hoặc một init process phù hợp để tín hiệu được chuyển tiếp và tiến trình con được thu dọn.

Ví dụ Dockerfile:

~~~dockerfile
FROM example/runtime:1.0
WORKDIR /app
COPY server /app/server
ENTRYPOINT ["/app/server"]
~~~

Ứng dụng `/app/server` cần bắt SIGTERM và thực hiện graceful shutdown. Chỉ dùng exec form không tự tạo logic drain; ứng dụng vẫn phải xử lý tín hiệu.

### Tính thời gian shutdown

Giả sử:

- 5 giây để load balancer và endpoint cập nhật.
- 20 giây để request đang chạy hoàn tất.
- 5 giây để đóng connection và flush dữ liệu.

Tổng dự kiến là 30 giây. Cần thêm khoảng dự phòng và đặt `terminationGracePeriodSeconds` phù hợp. Các request phải có deadline thấp hơn thời gian shutdown còn lại; request không có timeout có thể khiến Pod bị SIGKILL.

## 8. Readiness, liveness và startup probe phục vụ replacement

Probe giúp Kubernetes hiểu ứng dụng đang ở trạng thái nào. Dùng sai probe có thể khiến Pod nhận traffic quá sớm hoặc bị restart liên tục.

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet tiếp tục kiểm tra; nếu vượt ngưỡng failure, container bị restart |
| Readiness | Pod có thể nhận traffic mới không? | Pod bị loại khỏi endpoint sẵn sàng của Service |
| Liveness | Tiến trình có còn ở trạng thái cần thiết để tiếp tục chạy không? | Kubelet restart container sau ngưỡng thất bại |

Readiness nên phản ánh khả năng phục vụ request. Nó có thể kiểm tra trạng thái drain, khả năng nhận request và các dependency thật sự cần thiết. Không nên làm readiness quá nhạy với một dependency chập chờn nếu ứng dụng vẫn có thể phục vụ một phần request.

Liveness nên kiểm tra tình trạng tiến trình mà restart có khả năng khắc phục, chẳng hạn deadlock nội bộ. Không nên restart ứng dụng chỉ vì database tạm thời không truy cập được; restart hàng loạt có thể làm tình hình xấu hơn.

Startup probe bảo vệ ứng dụng khởi động chậm khỏi bị liveness probe kết luận lỗi quá sớm. Khi startup probe được khai báo, liveness và readiness probe chưa bắt đầu cho đến khi startup probe thành công.

### Ví dụ Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: example/orders-api:2.4
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: http
                scheme: HTTP
~~~

Các endpoint `/startup`, `/ready`, `/live` và `/drain` là endpoint do ứng dụng cung cấp trong ví dụ. `/drain` nên chuyển ứng dụng sang trạng thái không nhận request mới; sau đó ứng dụng xử lý SIGTERM và đóng tiến trình. Thời gian thực tế phải được thử nghiệm với ingress/load balancer và thời lượng request.

`maxUnavailable: 0` và `maxSurge: 1` giúp Deployment giữ đủ số replica sẵn sàng trong rollout nếu cluster có capacity và Pod mới vượt readiness. Cấu hình này không thay thế graceful shutdown hoặc khả năng xử lý lỗi dependency.

## 9. Readiness và việc ngừng nhận traffic

Khi Pod bắt đầu termination, Kubernetes cập nhật EndpointSlice để thể hiện trạng thái endpoint đang kết thúc. Tuy nhiên, load balancer, proxy, DNS cache hoặc client có thể cần thời gian để nhận thay đổi. Một request vẫn có thể đến Pod trong khoảng chuyển tiếp.

Vì vậy, ứng dụng nên tự bảo vệ:

- Khi nhận drain signal, readiness endpoint trả không sẵn sàng.
- Listener ngừng nhận kết nối mới hoặc proxy không còn chuyển request đến tiến trình.
- Request đang xử lý được phép hoàn tất trong giới hạn thời gian.
- Request đến muộn được từ chối có kiểm soát hoặc chuyển retry an toàn.
- Kết nối keep-alive/HTTP2 được drain theo hành vi của server và proxy.

Không nên giả định `readinessProbe` thất bại sẽ lập tức ngắt mọi kết nối hiện có. Readiness chủ yếu điều khiển việc endpoint có được chọn cho traffic mới hay không; nó không tự kết thúc request đang chạy hoặc đóng connection đã thiết lập.

`preStop` có thể hỗ trợ khởi động quy trình drain trước khi SIGTERM đến. Tuy nhiên, chỉ thêm `sleep` cố định không phải giải pháp đầy đủ: thời gian propagation thay đổi theo môi trường và ứng dụng vẫn cần biết khi nào ngừng nhận request.

## 10. Retry, timeout và backoff để chịu lỗi tạm thời

Pod mới có thể khởi động trong khi database, DNS, broker hoặc API bên ngoài vẫn đang phục hồi. Ứng dụng cần xử lý lỗi tạm thời mà không tạo retry storm.

### Đặt timeout cho từng chặng

- Timeout kết nối đến dịch vụ phụ thuộc.
- Timeout đọc/ghi hoặc request tổng thể.
- Deadline truyền xuyên suốt qua các service.
- Timeout cho thao tác đóng kết nối và shutdown.

Nếu mỗi tầng tự đặt timeout dài và retry độc lập, một request có thể kéo dài rất lâu và tạo nhiều request phụ. Hãy dùng deadline tổng và chia ngân sách thời gian cho từng chặng.

### Exponential backoff và jitter

Khi lỗi có khả năng tạm thời, retry với khoảng chờ tăng dần và thêm jitter để nhiều client không retry cùng lúc:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Giới hạn số lần retry và tổng thời gian retry. Không retry lỗi validation, authorization hoặc lỗi nghiệp vụ không thể tự phục hồi. Với thao tác ghi, cần idempotency key hoặc cơ chế deduplication trước khi retry.

### Circuit breaker và bulkhead

- Circuit breaker tạm ngừng gọi dependency đang lỗi liên tục, cho phép hệ thống hồi phục.
- Bulkhead giới hạn số request/concurrent call đến từng dependency để một dependency chậm không chiếm hết thread hoặc connection của ứng dụng.
- Bounded queue giới hạn lượng công việc chờ để tránh memory tăng vô hạn.
- Backpressure giảm tốc độ nhận công việc khi hệ thống phía sau không xử lý kịp.

Các cơ chế này giúp Pod mới không tạo ra một đợt tải lớn lên dịch vụ đang phục hồi.

## 11. Kết nối đến dịch vụ phụ thuộc phải có thể tái lập

Không nên giữ kết nối như thể Pod hoặc địa chỉ IP sẽ tồn tại mãi:

- Kết nối database có thể bị đóng khi Pod hoặc node bị thay thế.
- Service endpoint có thể thay đổi khi replica được tạo lại.
- DNS cache quá lâu có thể giữ địa chỉ cũ.
- Connection pool có thể chứa socket đã chết.
- TLS session hoặc token có thể hết hạn.

Ứng dụng nên:

- Dùng Service DNS hoặc endpoint ổn định thay cho Pod IP cố định.
- Có connection timeout, health check và reconnect.
- Loại bỏ connection lỗi khỏi pool.
- Dùng pool có giới hạn và kiểm soát tổng connection trên mọi replica.
- Làm mới credential/token theo cơ chế được hỗ trợ.
- Không giả định một TCP connection tồn tại xuyên qua node drain hoặc Pod replacement.

Nếu mỗi replica mở 100 connection đến database và HPA tăng từ 3 lên 20 replica, tổng connection có thể tăng rất nhanh. Sizing connection pool cần tính theo tổng số Pod, không chỉ một instance.

## 12. Rolling update và khả năng thay thế liên tục

Deployment rolling update tạo Pod mới theo từng đợt và dừng Pod cũ theo chiến lược cập nhật. Để không làm gián đoạn:

- Có đủ replica sẵn sàng trước khi loại bỏ Pod cũ.
- Readiness probe phản ánh đúng khả năng nhận traffic.
- Ứng dụng xử lý SIGTERM và drain request.
- API tương thích giữa phiên bản cũ và mới trong thời gian rollout.
- Database schema thay đổi theo hướng backward-compatible trong giai đoạn chuyển tiếp.
- Có capacity cho `maxSurge`.

### Expand-and-contract cho database schema

Nếu phiên bản mới yêu cầu cột hoặc định dạng dữ liệu mới, không nên xóa ngay trường cũ trong cùng lần rollout. Một quy trình an toàn hơn:

1. **Expand:** thêm cột/bảng mới nhưng giữ cấu trúc cũ.
2. Triển khai ứng dụng có thể đọc/ghi tương thích cả cấu trúc cũ và mới.
3. Backfill dữ liệu và xác minh.
4. Chuyển traffic và xác nhận phiên bản mới ổn định.
5. **Contract:** ở một release sau, loại bỏ cấu trúc cũ khi không còn client nào dùng.

Trong giai đoạn rollout, Pod phiên bản cũ và mới có thể cùng chạy. Tương thích ngược giúp một Pod mới thay thế Pod cũ mà không buộc mọi replica chuyển phiên bản cùng một thời điểm.

### PodDisruptionBudget và phân tán replica

PodDisruptionBudget (PDB) giới hạn số Pod sẵn sàng có thể bị gián đoạn bởi một số thao tác voluntary disruption như eviction qua Eviction API. Ví dụ:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

Với ba replica, PDB trên yêu cầu giữ ít nhất hai Pod khả dụng trong các voluntary disruption được PDB kiểm soát. PDB không ngăn mọi sự cố đột ngột, không tạo thêm node capacity và không bảo đảm dịch vụ vẫn hoạt động nếu nhiều node hoặc zone cùng lỗi.

Kết hợp topology spread constraints hoặc pod anti-affinity để tránh đặt tất cả replica trên cùng một node/zone khi yêu cầu sẵn sàng cần phân tán. Cần cân bằng ràng buộc phân tán với khả năng scheduler tìm được node phù hợp.

## 13. Autoscaling và thay thế Pod

HPA có thể tăng hoặc giảm số replica theo CPU, memory hoặc custom metrics. Khi scale in, một số Pod sẽ bị kết thúc. Ứng dụng cần xem scale in như một sự kiện bình thường:

- Ngừng nhận công việc mới.
- Hoàn tất hoặc checkpoint công việc đang chạy.
- Commit/ack theo đúng thứ tự.
- Đóng kết nối và thoát trong grace period.

Nếu một worker xử lý message trong 10 phút nhưng grace period chỉ 30 giây, worker cần lưu checkpoint hoặc trả message về hàng đợi an toàn. Không nên chỉ tăng grace period rất dài nếu hệ thống không có cơ chế phục hồi.

Với HPA dựa trên CPU utilization, requests ảnh hưởng đến mẫu số utilization. Request quá thấp hoặc quá cao có thể làm scaling phản ứng sai với năng lực thực tế. Cần theo dõi latency, queue depth, throughput và thời gian khởi động replica cùng CPU.

Scale in cũng có thể tạo ra tải đột biến lên database nếu nhiều Pod đóng pool đồng thời hoặc client reconnect cùng lúc. Backoff, connection pooling và giới hạn concurrency giúp giảm hiệu ứng này.

## 14. Ứng dụng cần graceful degradation khi dependency lỗi

Một ứng dụng không nên sụp đổ hoàn toàn chỉ vì một dependency phụ bị lỗi nếu vẫn có thể cung cấp một phần chức năng.

Ví dụ:

- Nếu recommendation service lỗi, storefront vẫn hiển thị danh sách sản phẩm cơ bản.
- Nếu cache lỗi, API có thể đọc database với giới hạn concurrency và timeout.
- Nếu email provider lỗi, hệ thống ghi notification event vào queue để xử lý lại.
- Nếu dịch vụ phân tích không khả dụng, request nghiệp vụ chính vẫn hoàn tất và gửi event bất đồng bộ sau.

Graceful degradation cần có giới hạn. Không nên fallback sang dữ liệu cũ vô thời hạn hoặc bỏ qua lỗi giao dịch quan trọng. Mỗi chức năng cần xác định mức nhất quán, độ cũ dữ liệu chấp nhận được và hành vi khi dependency không phục hồi.

## 15. Kiểm thử khả năng bị thay thế

Không thể chỉ dựa vào việc Pod chạy ổn định vài ngày để kết luận ứng dụng chịu được replacement. Cần chủ động kiểm tra các thời điểm khác nhau của request và job.

Một số kịch bản:

1. Xóa một Pod API trong lúc có request đọc.
2. Xóa một Pod ngay sau khi database commit nhưng trước khi response được gửi.
3. Gửi cùng idempotency key nhiều lần.
4. Restart worker khi đang xử lý message nhưng chưa ack.
5. Drain node trong lúc có kết nối keep-alive.
6. Scale HPA từ nhiều replica xuống ít replica khi queue đang có tải.
7. Làm database chậm hoặc tạm thời không truy cập được.
8. Rollout phiên bản mới trong khi request dài đang chạy.
9. Làm DNS hoặc một endpoint thay đổi để kiểm tra reconnect.
10. Kiểm tra ứng dụng có thoát trước khi hết termination grace period.

### Chỉ số cần quan sát

| Chỉ số | Điều cần xác nhận |
|---|---|
| Error rate | Replacement không tạo đợt lỗi kéo dài |
| p95/p99 latency | Drain/reconnect không làm độ trễ vượt SLO |
| Request in-flight khi shutdown | Request hoàn tất hoặc được retry an toàn |
| Duplicate operation | Idempotency ngăn tạo giao dịch trùng |
| Queue depth/age | Công việc không bị mất và backlog được xử lý lại |
| Restart count/OOM | Không có vòng lặp crash do probe hoặc resource limit |
| Readiness transitions | Pod chỉ nhận traffic khi thực sự sẵn sàng |
| Shutdown duration | Tiến trình thoát trong grace period |
| Database connections | Reconnect và scale không vượt giới hạn dịch vụ |

## 16. Chẩn đoán lỗi khi Pod bị thay thế

### Request lỗi trong lúc rollout

~~~bash
kubectl rollout status deployment/orders-api -n shop
kubectl describe deployment orders-api -n shop
kubectl get pods -n shop -l app=orders-api -o wide
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api
~~~

Kiểm tra Pod mới có Ready không, readiness endpoint có chính xác không, maxSurge/maxUnavailable có phù hợp không và node còn capacity không. Xem log của Pod cũ để biết SIGTERM có được xử lý và drain có hoàn tất không.

### Pod bị kill trước khi hoàn tất công việc

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

Kiểm tra termination reason, exit code, OOMKilled, grace period, preStop duration và log shutdown. Với worker, kiểm tra message có được ack trước commit hay không, checkpoint có được ghi đúng thứ tự và consumer có xử lý trùng an toàn không.

### Pod Ready nhưng request vẫn lỗi

Kiểm tra readiness có phản ánh đúng dependency và trạng thái drain không. Một endpoint chỉ trả HTTP 200 mà không kiểm tra listener, connection pool hoặc trạng thái phục vụ có thể đánh dấu Pod Ready quá sớm. Cũng cần xem load balancer và proxy có giữ kết nối đến endpoint terminating hay không.

### Pod mới không kết nối được database

Kiểm tra DNS Service, endpoint database, NetworkPolicy, TLS, credential, connection pool và giới hạn connection. Xác nhận ứng dụng có retry với backoff thay vì lặp kết nối liên tục.

### Pod bị restart liên tục

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl logs <pod-name> -n <namespace> --previous
~~~

Đọc Events để phân biệt liveness failure, startup timeout, OOMKilled và process crash. Không tăng failureThreshold một cách máy móc nếu nguyên nhân là deadlock, dependency timeout hoặc memory leak.

## 17. Những nhầm lẫn thường gặp

**“Deployment giữ Pod sống nên ứng dụng không cần xử lý restart.”** Deployment tạo Pod thay thế để duy trì replica; nó không giữ RAM, request đang chạy hoặc file tạm của Pod cũ.

**“Readiness thất bại sẽ kết thúc mọi request đang chạy.”** Readiness chủ yếu điều khiển việc endpoint được chọn cho traffic mới. Ứng dụng vẫn cần drain connection và request in-flight.

**“Liveness kiểm tra mọi dependency.”** Nếu database tạm thời lỗi mà liveness cũng thất bại, nhiều Pod có thể restart đồng loạt và làm tăng tải khi database đang phục hồi.

**“Tăng terminationGracePeriodSeconds là đủ.”** Thời gian dài hơn không thay thế SIGTERM handler, checkpoint, idempotency và timeout. Tiến trình vẫn có thể bị kill khi hết grace period.

**“Pod mới có thể tiếp tục từ RAM của Pod cũ.”** RAM không được chuyển sang Pod thay thế. State cần giữ phải nằm ở nơi dùng chung hoặc bền vững.

**“Message chỉ được xử lý một lần vì broker chỉ gửi một lần.”** Worker có thể bị dừng sau khi xử lý nhưng trước khi ack. Consumer cần idempotency hoặc deduplication.

**“PDB ngăn mọi Pod bị mất.”** PDB chủ yếu kiểm soát voluntary disruption qua Eviction API. Nó không bảo vệ trước mọi node failure, crash hoặc sự cố đồng thời.

**“Restart Pod sẽ sửa được lỗi.”** Restart có thể giúp phục hồi tiến trình bị kẹt, nhưng không sửa dữ liệu sai, dependency lỗi, deadlock tái diễn hoặc cấu hình sai.

## 18. Tự kiểm tra

1. Vì sao một Pod có thể bị thay thế dù ứng dụng không có lỗi?
2. Một API ghi đơn hàng vào database thành công nhưng Pod bị dừng trước khi trả response. Client retry có thể gây vấn đề gì và idempotency key giải quyết ra sao?
3. Vì sao session lưu trong RAM của một replica không phù hợp khi Deployment có nhiều replica?
4. Khi nhận SIGTERM, ứng dụng nên thực hiện những bước nào trước khi thoát?
5. Readiness, liveness và startup probe khác nhau thế nào? Vì sao không nên dùng database outage làm liveness failure trong mọi trường hợp?
6. Worker bị dừng sau khi ghi kết quả nhưng trước khi ack message. Cần thiết kế consumer như thế nào để không tạo kết quả trùng?
7. Vì sao readiness probe không đủ để bảo đảm không còn request đến Pod đang termination?
8. Một Deployment có ba replica và PDB minAvailable bằng hai. PDB bảo vệ được những tình huống nào và không bảo vệ được những tình huống nào?
9. Hãy đề xuất một bài kiểm thử chủ động thay Pod trong lúc xử lý request dài và liệt kê các chỉ số cần theo dõi.

Ứng dụng chịu được việc bị thay thế vào thời điểm bất kỳ khi dữ liệu quan trọng nằm ngoài vòng đời Pod, thao tác có thể retry an toàn, tiến trình dừng có kiểm soát và Pod chỉ nhận traffic khi sẵn sàng. Kết hợp các nguyên tắc này với probe, rollout, autoscaling, PDB và kiểm thử fault giúp cluster thay thế workload thường xuyên mà vẫn duy trì tính đúng đắn và chất lượng dịch vụ.
