# Phối hợp termination grace period, preStop và rút endpoint khỏi lưu lượng

Khi Kubernetes thay một Pod trong Rolling Update, scale down workload hoặc xóa Pod để bảo trì node, ứng dụng cần một khoảng thời gian để ngừng nhận request mới và hoàn tất request đang chạy. Nếu container bị dừng ngay khi endpoint vừa bị loại khỏi Service, các request đang đi qua connection hiện hữu có thể bị reset; nếu process thoát trước khi routing cập nhật, traffic mới vẫn có thể tới Pod đang kết thúc. Với worker nền, việc dừng đột ngột còn có thể làm message được giao lại hoặc side effect chạy trùng.

Để kết thúc Pod an toàn, cần phối hợp ba cơ chế: **rút Pod khỏi endpoint/traffic**, **`preStop` để khởi động quy trình drain trước tín hiệu dừng**, và **`terminationGracePeriodSeconds` để cấp đủ thời gian cho ứng dụng xử lý SIGTERM và thoát**. Các cơ chế này diễn ra qua nhiều thành phần Kubernetes và proxy/load balancer, nên không có một thời điểm duy nhất mà mọi nơi đồng thời ngừng gửi traffic. Ứng dụng phải chịu được khoảng propagation đó và tự quản lý request/connection đang tồn tại.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả trình tự Pod termination từ lúc nhận deletion request tới khi container bị dừng.
2. Giải thích quan hệ giữa EndpointSlice, readiness, `preStop`, SIGTERM và grace period.
3. Thiết kế drain endpoint idempotent và bounded để rút Pod khỏi traffic trước khi đóng listener.
4. Tính `terminationGracePeriodSeconds` dựa trên propagation delay, request drain và cleanup.
5. Xử lý HTTP keep-alive, HTTP/2/gRPC, WebSocket và queue consumer trong lúc shutdown.
6. Phối hợp readiness probe, Deployment RollingUpdate, `maxSurge`, `maxUnavailable` và PDB.
7. Phát hiện trường hợp hook thất bại, grace period hết hạn hoặc Pod bị force delete.
8. Kiểm thử và quan sát quá trình termination để tránh request reset, mất task hoặc gián đoạn rollout.

## 1. Ba cơ chế cần phối hợp

### 1.1. Rút endpoint khỏi lưu lượng

Khi Pod bị xóa, Kubernetes đặt `deletionTimestamp` và đánh dấu Pod đang terminating. EndpointSlice controller cập nhật endpoint tương ứng; endpoint terminating thông thường được đánh dấu `ready: false`, để Service proxy không chọn nó như endpoint sẵn sàng cho kết nối mới. EndpointSlice cũng có điều kiện `terminating` và `serving` để consumer phân biệt endpoint đang dừng nhưng có thể vẫn đang phục vụ request hiện tại.

Việc cập nhật EndpointSlice, kube-proxy, ingress controller, service mesh và cloud load balancer không xảy ra đồng thời. Mỗi thành phần có chu kỳ watch/reconcile và thời gian propagation riêng. Vì vậy, “Pod đã bị xóa khỏi EndpointSlice” không đồng nghĩa mọi proxy ở mọi nơi đã lập tức ngừng gửi request tới nó.

### 1.2. `preStop`

`preStop` là lifecycle hook chạy trước khi kubelet gửi tín hiệu kết thúc container. Hook có thể gọi một endpoint nội bộ hoặc chạy một command trong container để yêu cầu ứng dụng chuyển sang trạng thái draining. Ví dụ, ứng dụng đặt cờ `draining=true`, readiness endpoint bắt đầu trả không sẵn sàng, ngừng nhận task mới và chờ một khoảng propagation được giới hạn.

`preStop` không tự động drain HTTP connection, không tự dừng queue consumer và cũng không bảo đảm load balancer đã cập nhật xong. Nó chỉ là điểm móc để phối hợp ứng dụng với vòng đời Pod. Nếu hook lỗi hoặc không hoàn tất, Kubernetes vẫn tiếp tục quy trình kết thúc khi grace period hết.

### 1.3. `terminationGracePeriodSeconds`

Đây là thời gian tối đa Pod được phép kết thúc một cách graceful sau khi bắt đầu termination. Countdown bắt đầu khi Pod được yêu cầu kết thúc và **bao gồm cả thời gian chạy `preStop`**. Khi hook hoàn tất, kubelet gửi tín hiệu kết thúc (thường là SIGTERM) tới process trong container. Nếu process chưa thoát khi hết grace period, container runtime sẽ buộc dừng process, thường bằng SIGKILL.

Giá trị mặc định thường là 30 giây nếu không cấu hình. Grace period quá ngắn khiến request bị cắt giữa chừng; quá dài làm rollout, scale down hoặc node drain kéo dài và giữ tài nguyên lâu hơn. Cần tính tổng thời gian drain thực tế và chừa một khoảng dự phòng.

## 2. Trình tự Pod termination

### 2.1. Điều gì xảy ra khi Pod bị xóa?

Một luồng điển hình:

1. API server ghi nhận yêu cầu xóa Pod và đặt `deletionTimestamp` cùng grace period.
2. Control plane cập nhật trạng thái endpoint; endpoint terminating thông thường không còn được đánh dấu Ready cho traffic mới.
3. Kubelet trên node bắt đầu quy trình kết thúc container và chạy `preStop` nếu có cấu hình.
4. Ứng dụng nhận yêu cầu drain từ hook: chuyển readiness sang false, ngừng nhận công việc mới và chờ propagation buffer có giới hạn.
5. Khi `preStop` hoàn tất, kubelet gửi SIGTERM cho process trong container.
6. Ứng dụng ngừng accept kết nối mới, drain request/stream đang chạy, lưu state cần thiết và đóng tài nguyên.
7. Process thoát trước deadline; kubelet hoàn tất việc dừng container và Pod được dọn khỏi node.
8. Nếu grace period hết trước khi process thoát, process bị force kill.

Các bước cập nhật EndpointSlice và thực thi hook ở các thành phần khác nhau có thể diễn ra song song. Không dựa vào giả định rằng EndpointSlice chắc chắn đã cập nhật xong trước khi `preStop` bắt đầu. Thiết kế ứng dụng phải có thời gian đệm và chịu được request tới trong giai đoạn chuyển tiếp.

```mermaid
sequenceDiagram
    participant API as API Server
    participant EP as EndpointSlice / Proxy
    participant K as Kubelet
    participant H as preStop hook
    participant APP as Application
    API->>API: Set deletionTimestamp + grace deadline
    par Update routing state
        API->>EP: Mark endpoint terminating / not ready
        EP->>EP: Propagate update to proxy / LB
    and Start container termination
        K->>H: Execute preStop
        H->>APP: Enter drain mode
        APP->>APP: Readiness false, stop new work
        H->>H: Wait bounded propagation buffer
        H-->>K: Hook complete
        K->>APP: Send SIGTERM
        APP->>APP: Drain in-flight work and close
    end
    APP-->>K: Process exits before deadline
```

Sơ đồ mô tả luồng khái niệm. Thứ tự giữa EndpointSlice propagation và hook không được bảo đảm tuyệt đối; grace deadline vẫn chạy trong toàn bộ thời gian này.

### 2.2. EndpointSlice conditions

Các điều kiện quan trọng:

| Condition | Ý nghĩa khi termination |
| --- | --- |
| `terminating` | Endpoint thuộc Pod đang trong quá trình kết thúc |
| `ready` | Endpoint có được xem là sẵn sàng cho traffic mới hay không; endpoint terminating thông thường có `ready: false` |
| `serving` | Cho biết endpoint terminating có còn đang phục vụ hay không; hữu ích cho consumer hiểu trạng thái drain |

Service proxy và các thành phần routing có thể xử lý `serving`/`terminating` khác nhau theo phiên bản và cấu hình. Một số consumer có thể dùng endpoint đang serving làm phương án fallback khi không còn endpoint Ready khác. Vì vậy, hãy kiểm tra hành vi thực tế của kube-proxy, ingress, service mesh và cloud load balancer đang dùng; không chỉ dựa vào một cờ trong EndpointSlice.

### 2.3. Readiness failure và Pod deletion

Readiness probe trả thất bại khiến Pod không được xem là Ready và endpoint được cập nhật tương ứng, nhưng container vẫn chạy. Đây là cơ chế hữu ích để ứng dụng chủ động rút khỏi Service trước khi bị terminate.

Khi Pod đã bị xóa, Kubernetes cũng cập nhật trạng thái endpoint theo quá trình termination. Readiness không thay thế `preStop`: readiness chỉ phát tín hiệu trạng thái, còn ứng dụng vẫn cần dừng accept, drain connection và hoàn tất công việc. Ngược lại, chỉ có `preStop` mà readiness không phản ánh drain state có thể khiến các thành phần khác tiếp tục coi Pod là sẵn sàng.

### 2.4. Rút endpoint không đóng connection đã mở

Service/EndpointSlice quyết định endpoint nào được chọn cho traffic mới. Việc loại endpoint không tự đóng TCP connection đã thiết lập, HTTP keep-alive, HTTP/2 connection, gRPC stream hoặc WebSocket đang tồn tại. Client hoặc proxy có thể tiếp tục gửi request trên connection cũ.

Ứng dụng cần chủ động drain ở tầng protocol: ngừng nhận connection mới, ngừng nhận request mới trên connection cũ theo chính sách, gửi HTTP/2 GOAWAY khi phù hợp, đóng WebSocket có thông báo, và cho request đang chạy đủ thời gian hoàn tất. Nếu đóng listener ngay khi nhận SIGTERM, request đang đi qua connection hiện hữu có thể bị reset.

## 3. `preStop` nên làm gì?

### 3.1. Gọi drain endpoint nội bộ

Một cách triển khai phổ biến là cung cấp endpoint quản trị nội bộ, ví dụ `/internal/drain`. Khi nhận lệnh:

1. Đặt cờ drain một lần (idempotent).
2. Làm readiness endpoint trả không sẵn sàng.
3. Ngừng nhận task mới từ queue/scheduler.
4. Giữ listener đủ lâu cho routing propagation theo khoảng đã đo.
5. Trả kết quả để hook hoàn tất; SIGTERM tiếp tục quy trình graceful shutdown.

Endpoint này cần chỉ cho phép truy cập từ đường lifecycle nội bộ, không expose qua public Ingress. Nếu cần authentication, dùng cơ chế local/control socket hoặc policy nội bộ; không nhúng secret vào command line hay log.

### 3.2. Ví dụ `preStop` bằng HTTP GET

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  minReadySeconds: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain?wait=5s
                port: http
                scheme: HTTP
```

Ví dụ giả định ứng dụng triển khai `/internal/drain?wait=5s`: endpoint đặt drain state và readiness false ngay, tiếp tục phục vụ connection hiện hữu trong tối đa 5 giây để các proxy cập nhật routing, rồi trả response. Sau đó kubelet gửi SIGTERM và ứng dụng thực hiện server shutdown. `wait=5s` chỉ là giá trị minh họa; đo propagation ở môi trường thật và đặt giới hạn phù hợp.

Trong cấu hình trên, 60 giây là tổng grace period tính từ lúc bắt đầu termination, không phải 60 giây cộng thêm 5 giây hook. Sau hook còn tối đa khoảng 55 giây cho SIGTERM handler và cleanup, trừ các overhead khác. Ứng dụng nên đặt deadline shutdown nội bộ thấp hơn phần thời gian còn lại để có safety margin.

### 3.3. Ví dụ `preStop` bằng executable nội bộ

Nếu image có binary điều khiển worker/server qua Unix socket, có thể dùng exec hook:

```yaml
lifecycle:
  preStop:
    exec:
      command:
        - /app/control
        - drain
        - --socket
        - /run/app/control.sock
        - --propagation-wait
        - 5s
```

Cách này tránh phụ thuộc shell trong image distroless. Command phải tồn tại trong image, trả về có giới hạn thời gian và gọi được control plane của ứng dụng. Nếu command lỗi, ứng dụng vẫn cần xử lý SIGTERM như đường fallback.

### 3.4. Khi nào dùng sleep hook?

Một `sleep` ngắn trong `preStop` đôi khi được dùng để chờ endpoint propagation. Tuy nhiên, sleep không tự chuyển readiness sang false, không dừng queue consumer và không drain connection. Nếu dùng, phải có lý do đo được, thời lượng giới hạn và readiness/drain logic được thực hiện ở nơi khác.

Ưu tiên một hook gọi ứng dụng vào trạng thái drain và chờ theo deadline. Không dùng sleep dài để che giấu việc ứng dụng chưa hỗ trợ graceful shutdown.

### 3.5. Hook phải idempotent và bounded

Thiết kế hook theo các nguyên tắc:

- Gọi lặp lại không làm hỏng trạng thái hoặc tạo side effect mới.
- Trả về trong thời gian hữu hạn, nhỏ hơn grace period còn lại.
- Không chờ vô hạn vào database, queue hoặc service ngoài.
- Không ghi secret hoặc payload nhạy cảm vào output.
- Ghi log thời điểm bắt đầu/kết thúc và kết quả drain.
- Nếu hook thất bại, SIGTERM handler vẫn có thể drain an toàn.

`preStop` là một hook lifecycle, không phải workflow orchestration đầy đủ. Không thực hiện migration lớn, backup database dài hoặc tác vụ không thể khôi phục trong hook.

## 4. Xử lý SIGTERM trong ứng dụng

### 4.1. Process phải nhận được signal

Khi kubelet gửi SIGTERM, process chính trong container cần nhận và xử lý signal. Nếu container chạy shell script làm PID 1 và shell không forward signal đúng cách, ứng dụng con có thể không nhận SIGTERM. Dùng exec-form entrypoint hoặc init process phù hợp để bảo đảm signal được chuyển tới ứng dụng.

Ví dụ Dockerfile:

```dockerfile
ENTRYPOINT ["/app/orders-api"]
```

Tránh dạng shell wrapper không `exec` process con:

```dockerfile
ENTRYPOINT /app/start.sh
```

Nếu cần wrapper để setup, cuối script nên `exec` ứng dụng chính. Kiểm thử signal trong image thực tế thay vì chỉ kiểm tra binary trên máy phát triển.

### 4.2. Quy trình shutdown ở application layer

Một server có thể thực hiện:

1. Đánh dấu `draining=true` (nếu hook chưa làm).
2. Readiness trả false.
3. Ngừng accept kết nối mới hoặc bắt đầu protocol-specific drain.
4. Chờ request đang chạy và stream hoàn tất trong deadline.
5. Hủy request/task còn lại khi deadline tới theo policy.
6. Flush log/trace/metric buffer trong giới hạn.
7. Đóng database pool, queue client và các tài nguyên.
8. Thoát process.

Nếu hook đã bắt đầu drain, SIGTERM handler phải tiếp tục cùng trạng thái; không reset cờ hoặc bắt đầu một chu kỳ chờ mới khiến tổng thời gian vượt grace period.

### 4.3. HTTP server

Với HTTP server, graceful shutdown thường ngừng accept connection mới và đợi handler đang chạy hoàn tất. Cần lưu ý:

- HTTP/1.1 keep-alive có thể giữ connection lâu.
- Client retry khi connection bị reset có thể tạo request trùng nếu operation không idempotent.
- Proxy/load balancer có thể có upstream connection pool riêng.
- Request streaming hoặc upload có thể kéo dài hơn thời gian thông thường.
- Server shutdown deadline cần ngắn hơn grace period còn lại.

Đặt request deadline và giới hạn thời gian drain theo loại endpoint. Với request không thể hoàn tất trong grace period, cần cancellation semantics và idempotency để client/worker có thể retry an toàn.

### 4.4. HTTP/2 và gRPC

Với HTTP/2, nhiều request/stream có thể dùng chung một TCP connection. Đóng TCP ngay có thể cắt nhiều stream cùng lúc. Server có thể gửi GOAWAY để báo client ngừng tạo stream mới trên connection và hoàn tất stream đang tồn tại theo timeout. Với gRPC, dùng graceful stop/shutdown API của framework nếu có; đặt maximum drain duration để stream không giữ Pod vô hạn.

Client và proxy cần hỗ trợ reconnect/retry đúng semantics. Không retry tự động RPC có side effect nếu chưa có idempotency key hoặc cơ chế deduplication.

### 4.5. WebSocket và kết nối dài hạn

WebSocket không tự kết thúc chỉ vì endpoint bị loại khỏi Service. Ứng dụng cần chọn policy:

- Gửi close frame với mã/lý do phù hợp để client kết nối lại.
- Thông báo reconnect target hoặc retry delay nếu giao thức ứng dụng hỗ trợ.
- Cho phép session kết thúc tự nhiên trong một thời gian giới hạn.
- Lưu session state bên ngoài Pod nếu client cần resume.
- Đóng cưỡng bức khi tới deadline và theo dõi số session bị cắt.

Nếu hệ thống yêu cầu session không gián đoạn, cần thiết kế reconnect/resume ở tầng ứng dụng; Kubernetes termination grace period không thể bảo đảm một connection sống mãi.

## 5. Drain worker và background task

### 5.1. Ngừng nhận task mới

Với queue consumer, readiness của Pod không tự dừng poll message. Khi vào drain:

1. Dừng poll/fetch message mới và dừng scheduler tạo task.
2. Gia hạn lease cho task đang xử lý trong thời gian còn quyền sở hữu.
3. Hoàn tất chunk an toàn hoặc lưu checkpoint bền vững.
4. Ack chỉ sau khi task hoàn tất và kết quả đã commit.
5. Với task còn dang dở, release/nack hoặc để visibility timeout hết theo broker semantics.
6. Ngừng heartbeat/lease renewal sau khi nhường quyền xử lý.

Nếu Pod bị SIGKILL giữa task, broker có thể giao lại message. Handler cần idempotent và có checkpoint/resume nếu task dài. Không ack message chưa hoàn tất chỉ để shutdown nhanh.

### 5.2. CronJob và scheduler

Worker có thể nhận task mới từ timer, CronJob, scheduler nội bộ hoặc một hệ thống orchestration khác. Drain cần dừng mọi nguồn tạo công việc mới, không chỉ queue poller. Nếu không, scheduler có thể tạo task mới đúng lúc worker đang đóng.

Với Kubernetes CronJob, `concurrencyPolicy` điều khiển một số lần chạy chồng lấn của cùng CronJob (`Allow`, `Forbid`, `Replace`), nhưng không thay distributed lock hoặc idempotency cho nhiều scheduler/cluster.

### 5.3. Deadline cho task đang chạy

Nếu thời gian task tối đa dài hơn grace period, không thể trông chờ task hoàn tất toàn bộ. Hãy chia task thành chunk, checkpoint ở safe boundary hoặc giữ worker cũ tới khi task hoàn tất. Grace period chỉ là giới hạn dừng của Pod, không phải bảo đảm workload có thể tiếp tục sau khi process mất.

## 6. Tính `terminationGracePeriodSeconds`

### 6.1. Cộng đúng các thành phần thời gian

Grace period phải bao phủ:

\[
T_{grace} \ge T_{preStop} + T_{propagation} + T_{drain} + T_{cleanup} + T_{margin}
\]

Trong nhiều thiết kế, thời gian propagation nằm bên trong thời gian `preStop` vì hook bắt đầu drain rồi chờ proxy cập nhật. Không cộng trùng hai lần nếu `T_{preStop}` đã bao gồm propagation wait. Dùng số đo thực tế từ môi trường production-like, không chỉ lấy thời gian trung bình.

### 6.2. Ví dụ tính toán

Giả sử:

- Hook đánh dấu drain và chờ propagation: tối đa 8 giây.
- Request/stream đang chạy cần tối đa 30 giây để kết thúc.
- Flush telemetry và đóng connection pool: 5 giây.
- Safety margin: 7 giây.

Tổng tối thiểu dự kiến là 8 + 30 + 5 + 7 = 50 giây. Có thể cấu hình 60 giây để có thêm dư địa, nhưng cần đo p99 drain duration và kiểm tra rollout không bị kéo dài quá mức.

### 6.3. Dùng percentile và deadline

Đo distribution của:

- Thời gian endpoint propagation.
- Thời gian request/stream còn lại khi termination bắt đầu.
- Thời gian worker checkpoint/release lease.
- Thời gian flush telemetry và đóng client.
- Tổng thời gian từ deletionTimestamp tới process exit.

Chọn deadline theo percentile và mức độ quan trọng của request. Nếu p99 request duration là 5 phút, không có nghĩa mọi Pod phải giữ grace period 5 phút; có thể đặt request deadline, giới hạn stream, checkpoint hoặc cho phép client retry. Mục tiêu là cân bằng độ tin cậy và tốc độ rollout.

### 6.4. Grace period hết hạn

Khi deadline tới, process có thể bị SIGKILL và không có cơ hội cleanup. Hệ thống phải phục hồi được từ trạng thái đó:

- Request có side effect cần idempotency.
- Worker message chưa ack phải được giao lại.
- Checkpoint/output phải bền vững và nhất quán.
- Lock/lease cần hết hạn hoặc có fencing để worker cũ không ghi tiếp.
- Telemetry cần ghi nhận forced termination.

Đừng coi việc tăng grace period là giải pháp duy nhất cho task không thể dừng. Hãy thiết kế workload có safe boundary và recovery path.

## 7. Phối hợp với Deployment Rolling Update

### 7.1. `maxSurge` và `maxUnavailable`

Khi Deployment RollingUpdate thay Pod:

- `maxSurge` giới hạn số Pod vượt quá desired replicas trong lúc cập nhật.
- `maxUnavailable` giới hạn số Pod có thể không available trong quá trình rollout.
- Readiness quyết định Pod mới có được tính là Ready/Available hay không.
- `minReadySeconds` yêu cầu Pod duy trì Ready trong một khoảng thời gian trước khi Deployment xem là Available.

Ví dụ `maxUnavailable: 0`, `maxSurge: 1` thường cho phép tạo Pod mới trước và chờ nó Available rồi mới giảm Pod cũ, nếu cluster đủ capacity. Tuy nhiên, Pod cũ vẫn cần graceful termination và endpoint propagation khi bị thay.

### 7.2. Grace period ảnh hưởng tốc độ rollout

Nếu mỗi Pod cần 60 giây để drain, rollout có thể chậm hơn so với cấu hình grace 30 giây. Với nhiều replica, controller có thể kết thúc theo từng batch tùy strategy và availability. Đặt grace period dài nhưng không có drain thực sự sẽ giữ Pod terminating lâu và tiêu tốn tài nguyên.

Theo dõi `Terminating` Pod count, rollout progress, available replicas và thời gian mỗi Pod thoát. Nếu Pod bị kẹt terminating, kiểm tra hook, process shutdown và node/kubelet trước khi force delete.

### 7.3. PDB không thay thế graceful shutdown

PodDisruptionBudget giới hạn gián đoạn tự nguyện thông qua Eviction API, ví dụ khi drain node. PDB không đảm bảo request đang chạy hoàn tất, không điều khiển `preStop` và không thay thế Deployment rolling update strategy. Workload controller có quy tắc rollout riêng; không dựa vào PDB để bảo vệ mọi Pod trong Deployment update.

PDB cũng không ngăn mất Pod do node failure hoặc force deletion. Graceful shutdown, capacity dư và recovery logic vẫn cần thiết.

### 7.4. Node drain và bảo trì

Khi `kubectl drain` yêu cầu eviction Pod, PDB có thể khiến thao tác chờ cho tới khi disruption budget cho phép. Khi Pod được eviction, `preStop` và grace period vẫn áp dụng. Nếu node mất đột ngột hoặc bị shutdown cưỡng bức, ứng dụng có thể không nhận đủ thời gian; thiết kế phải xử lý crash recovery.

## 8. Các trường hợp không graceful và rủi ro

### 8.1. Force delete

Lệnh dạng `kubectl delete pod --force --grace-period=0` có thể xóa đối tượng Pod khỏi API mà không chờ kubelet xác nhận process đã dừng. Nếu node vẫn chạy process cũ, có thể xảy ra hai instance cùng hoạt động hoặc cùng giữ state/lease. Với workload có identity hoặc storage gắn node, force delete có thể gây rủi ro dữ liệu.

Chỉ dùng khi đã hiểu trạng thái node/process và có quy trình xử lý split-brain. Với worker hoặc Stateful workload, cần fencing/lease và xác minh owner cũ không còn ghi trước khi tạo owner mới.

### 8.2. `preStop` bị treo hoặc lỗi

Nếu hook chờ vô hạn, nó tiêu hết grace period; process bị force kill. Nếu hook lỗi, Kubernetes ghi nhận lỗi hook nhưng vẫn tiếp tục termination. Vì vậy:

- Hook cần timeout/deadline nội bộ.
- Không gọi dependency có thể treo vô hạn.
- SIGTERM handler phải có thể drain như fallback.
- Cảnh báo khi hook error hoặc duration gần hết grace.

### 8.3. PID 1 không forward SIGTERM

Shell wrapper hoặc supervisor cấu hình sai có thể khiến ứng dụng không nhận signal. Kết quả là container luôn chờ tới SIGKILL. Kiểm tra PID 1, exec-form entrypoint, init process và log shutdown trong image thật.

### 8.4. Liveness probe gây restart trong lúc drain

Liveness probe không nên fail chỉ vì ứng dụng đang drain hoặc dependency tạm thời chậm. Nếu liveness restart container trong quá trình shutdown, có thể cắt request/task và làm tăng redelivery. Readiness phản ánh khả năng nhận traffic; liveness phản ánh process có thể tiếp tục chạy.

### 8.5. Proxy sidecar và nhiều container

Pod có thể chứa application container, service mesh proxy, log agent hoặc sidecar khác. Việc dừng app trước hay proxy trước ảnh hưởng tới drain traffic và flush telemetry. Native sidecar containers có quy tắc shutdown riêng theo Kubernetes version; hãy kiểm tra lifecycle và thứ tự kết thúc thực tế. Thiết kế app/proxy cần phối hợp để proxy không đóng upstream trước khi app hoàn tất drain, và telemetry agent không bị dừng trước khi log/trace được flush.

## 9. Cấu hình và ví dụ theo workload

### 9.1. API stateless

API stateless thường:

- Readiness false khi drain bắt đầu.
- Chờ endpoint propagation trong một khoảng bounded.
- Ngừng accept connection mới.
- Drain request đang xử lý.
- Đóng pool và thoát.

Nếu client retry, các thao tác ghi cần idempotency key. Với API có timeout dài, giới hạn thời gian request hoặc cung cấp async job để không buộc Pod giữ connection vô hạn.

### 9.2. gRPC service

gRPC server nên dùng graceful stop để gửi GOAWAY/ngừng nhận RPC mới và đợi RPC hiện tại hoàn tất tới deadline. Nếu stream kéo dài, định nghĩa max stream lifetime hoặc cơ chế resume. Client cần reconnect tới endpoint mới và xử lý retry theo semantics.

### 9.3. Worker queue

Worker cần pause poller, hoàn tất chunk hoặc checkpoint, ack đúng thứ tự, release lease và đóng broker connection. Visibility timeout/lease cần đủ dài hoặc được gia hạn khi task còn chạy. Nếu lease renewal thất bại, worker phải ngừng side effect để tránh stale owner.

### 9.4. Stateful workload

StatefulSet có identity và volume gắn với ordinal; không force delete chỉ để giải phóng tên Pod khi chưa xác minh node cũ. Dùng quy trình failover/storage fencing và xác minh quyền sở hữu volume trước khi tạo instance thay thế. `preStop` không thay thế cơ chế replication hoặc failover của database.

## 10. Quan sát quá trình termination

### 10.1. Metrics cần có

| Metric | Mục đích |
| --- | --- |
| `pod_termination_duration_seconds` | Thời gian từ bắt đầu termination tới process exit |
| `prestop_duration_seconds` | Thời gian thực thi hook |
| `app_drain_duration_seconds` | Thời gian drain request/stream/task |
| `inflight_requests` / active streams | Số request/stream còn chạy khi drain |
| `new_requests_during_drain_total` | Request mới tới trong giai đoạn propagation |
| `forced_termination_total` | Số lần process bị force kill hoặc không thoát đúng hạn |
| `shutdown_hook_errors_total` | Hook thất bại |
| `terminating_pods` | Pod đang ở trạng thái Terminating |
| `rollout_available_replicas` | Capacity còn available trong rollout |
| Queue redelivery/checkpoint metrics | Tác động tới worker/task |

Tên metric là gợi ý; cần định nghĩa label cardinality thấp và không gắn Pod UID vào metric label nếu gây tăng series không kiểm soát. Pod UID/trace ID phù hợp hơn với log/trace.

### 10.2. Log shutdown có cấu trúc

Ghi các event:

- `shutdown.started` kèm Pod UID, release ID và reason nếu có.
- `drain.started` và readiness state đổi.
- `endpoint.propagation.wait.completed` với duration.
- `server.stop_accepting`.
- `inflight.drained` với count/duration.
- `worker.checkpoint.saved` hoặc `message.released`.
- `shutdown.completed` hoặc `shutdown.deadline_exceeded`.

Không log secret, raw payload hoặc dữ liệu cá nhân. Gắn service version và trace context nếu shutdown liên quan request/task cụ thể.

### 10.3. Kiểm tra EndpointSlice

Trong staging hoặc khi điều tra:

```bash
kubectl -n production get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml

kubectl -n production get pods -l app=orders-api -w
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.lastTimestamp
```

Quan sát `ready`, `serving`, `terminating`, Pod deletion timestamp và event hook. Kết hợp log ingress/load balancer hoặc service mesh để biết khi nào từng lớp ngừng gửi request mới. Đừng chỉ dựa vào thời điểm Pod biến mất khỏi `kubectl get pods`.

## 11. Kiểm thử graceful termination

### 11.1. Kiểm thử request đang chạy

Trong staging:

1. Tạo request kéo dài có kiểm soát và ghi trace ID.
2. Gửi yêu cầu xóa Pod hoặc kích hoạt rollout.
3. Theo dõi EndpointSlice và readiness.
4. Xác minh request đang chạy hoàn tất hoặc bị hủy theo deadline đã định.
5. Gửi request mới liên tục trong giai đoạn termination và xác minh routing tới Pod còn Ready.
6. Kiểm tra Pod thoát trước grace deadline, không có SIGKILL.

### 11.2. Kiểm thử connection dài hạn

Mở HTTP keep-alive, HTTP/2/gRPC stream hoặc WebSocket. Kích hoạt termination và xác minh:

- Client nhận tín hiệu drain/GOAWAY/close theo protocol.
- Request/stream đang chạy được hoàn tất hoặc resume theo policy.
- Client reconnect tới Pod mới.
- Không tạo side effect trùng khi retry.
- Grace deadline được tôn trọng.

### 11.3. Kiểm thử worker

Đặt worker xử lý task dài, bắt đầu drain và gửi SIGTERM. Xác minh worker ngừng poll, lưu checkpoint, ack task hoàn tất hoặc release task dang dở. Sau đó kiểm tra worker mới resume và không phát sinh duplicate side effect.

### 11.4. Kiểm thử failure path

Thử các tình huống:

- `preStop` endpoint không phản hồi.
- Hook trả lỗi.
- SIGTERM handler không thoát đúng hạn.
- Node bị mất trước khi graceful shutdown hoàn tất.
- Force delete trong môi trường thử nghiệm có fencing.
- Proxy/sidecar dừng trước hoặc sau application container.

Đo forced termination, request reset, redelivery và recovery. Không thử force delete trên workload production quan trọng chỉ để kiểm chứng giả thuyết.

## 12. Runbook khi Pod bị terminate

| Bước | Hành động | Bằng chứng cần có |
| --- | --- | --- |
| 1. Trigger | Xác định Pod bị rollout, scale down, eviction hay node failure | Deletion timestamp, owner, event |
| 2. Route | Kiểm tra EndpointSlice và proxy/LB propagation | `ready`, `serving`, `terminating`, route log |
| 3. Hook | Xác minh `preStop` bắt đầu/kết thúc và có lỗi không | Hook event, duration, app drain log |
| 4. Signal | Xác minh process nhận SIGTERM | Shutdown log/PID 1 behavior |
| 5. Drain | Kiểm tra in-flight request, stream hoặc task | Active count, request/trace IDs, checkpoint |
| 6. Deadline | Xác minh process thoát trước grace period | Termination duration, exit code, SIGKILL/OOM |
| 7. Capacity | Kiểm tra Pod thay thế và endpoint còn Ready | Available replicas, rollout status |
| 8. Recovery | Đối soát request/task retry và side effect | Idempotency/reconciliation result |
| 9. Improve | Điều chỉnh propagation wait, grace và app deadline | Change record và test evidence |

### 12.1. Nếu Pod bị SIGKILL

1. Xác định hook có chạy và thời gian đã tiêu tốn ở đâu.
2. Kiểm tra process có nhận SIGTERM không và có log shutdown không.
3. So sánh drain duration với grace period.
4. Xác định request/task bị cắt và retry/side effect có thể trùng.
5. Khôi phục dữ liệu/task bằng idempotency, checkpoint hoặc reconciliation.
6. Điều chỉnh hook/deadline hoặc chia nhỏ workload trước lần rollout tiếp theo.

Không chỉ tăng grace period nếu nguyên nhân là PID 1 không forward signal hoặc hook chờ dependency vô hạn.

## 13. Checklist cấu hình

### Pod lifecycle

- [ ] `terminationGracePeriodSeconds` đủ cho hook, propagation, drain, cleanup và margin.
- [ ] `preStop` idempotent, bounded và có mục đích cụ thể.
- [ ] Readiness chuyển false khi drain bắt đầu.
- [ ] Ứng dụng xử lý SIGTERM và có deadline nội bộ.
- [ ] PID 1 nhận/forward signal đúng cách.
- [ ] Hook lỗi vẫn có đường fallback graceful shutdown.

### Traffic và connection

- [ ] Đo EndpointSlice/proxy/load balancer propagation.
- [ ] Không giả định endpoint removal đóng connection hiện hữu.
- [ ] HTTP/gRPC/WebSocket có protocol-specific drain.
- [ ] Client retry có idempotency cho operation có side effect.
- [ ] Ingress/service mesh sidecar có thứ tự drain phù hợp.

### Worker và dữ liệu

- [ ] Dừng poll/scheduler trước khi kết thúc.
- [ ] Checkpoint bền vững ở safe boundary.
- [ ] Ack chỉ sau khi task hoàn tất và commit.
- [ ] Release lease hoặc để visibility timeout theo broker semantics.
- [ ] Có fencing/idempotency cho stale worker và redelivery.

### Rollout và vận hành

- [ ] `maxSurge`, `maxUnavailable` và `minReadySeconds` phù hợp capacity.
- [ ] PDB được hiểu đúng phạm vi eviction, không dùng thay drain.
- [ ] Theo dõi Terminating Pod, hook duration và forced termination.
- [ ] Kiểm thử rollout dưới tải và long-lived connection.
- [ ] Có runbook cho node failure/force termination.

## 14. Bài tập thực hành

### Bài tập 1 — Tính grace period

Một API cần 6 giây cho endpoint propagation, tối đa 25 giây để drain request đang chạy, 4 giây để flush telemetry/đóng pool và 5 giây safety margin. Hãy tính grace period tối thiểu. Nếu `preStop` đã bao gồm 6 giây propagation, có được cộng 6 giây lần nữa không?

**Gợi ý:** tổng tối thiểu là 6 + 25 + 4 + 5 = 40 giây. Không cộng propagation lần hai nếu đã nằm trong thời gian hook. Chọn giá trị cấu hình có dư địa và xác minh bằng p95/p99 thực tế.

### Bài tập 2 — Vì sao readiness false vẫn có request tới Pod?

Readiness đã fail nhưng trong 3 giây tiếp theo Pod vẫn nhận request. Hãy nêu các nguyên nhân có thể và cách kiểm tra.

**Gợi ý:** EndpointSlice/proxy/LB propagation chưa hoàn tất; client dùng connection keep-alive/HTTP2 đã mở; ingress/service mesh có upstream pool; consumer có fallback endpoint terminating. Kiểm tra EndpointSlice conditions, proxy logs và connection behavior.

### Bài tập 3 — `preStop` tiêu hết grace period

Pod có grace period 30 giây. Hook gọi endpoint quản trị nhưng endpoint chờ database không giới hạn; container thường bị SIGKILL. Hãy sửa thiết kế.

**Gợi ý:** drain endpoint không phụ thuộc database để đổi state; đặt deadline ngắn, không retry vô hạn; checkpoint/release task theo policy; giữ SIGTERM handler làm fallback; tính tổng hook + app drain + cleanup trong grace period.

### Bài tập 4 — gRPC stream kéo dài

Một gRPC stream có thể kéo dài 10 phút nhưng grace period chỉ 60 giây. Hãy đề xuất cách giảm gián đoạn.

**Gợi ý:** gửi GOAWAY/graceful stop, giới hạn stream lifetime, client reconnect/resume bằng cursor hoặc token, checkpoint state bên ngoài Pod và đặt retry/idempotency đúng semantics. Không kéo grace period vô hạn.

### Bài tập 5 — Rolling Update và PDB

Deployment dùng `maxUnavailable: 0`, `maxSurge: 1` và PDB `minAvailable: 3`. Pod cũ drain 45 giây. Giải thích vai trò của từng cấu hình và vì sao PDB không tự bảo đảm request không bị reset.

**Gợi ý:** `maxSurge`/`maxUnavailable` điều khiển rollout capacity; PDB giới hạn voluntary eviction qua Eviction API; grace/preStop/app shutdown xử lý termination. Request/connection vẫn cần protocol drain và endpoint propagation.

## Ghi nhớ

- EndpointSlice removal, `preStop` và SIGTERM không phải một sự kiện đồng bộ; propagation qua proxy/LB cần thời gian.
- `preStop` chạy trước tín hiệu kết thúc; grace countdown đã bắt đầu và bao gồm thời gian hook.
- Readiness false rút Pod khỏi lựa chọn traffic mới nhưng không đóng connection hiện hữu.
- Ứng dụng cần tự drain HTTP, gRPC, WebSocket và queue consumer; xử lý SIGTERM là đường fallback bắt buộc.
- Grace period phải bao phủ propagation, in-flight work, cleanup và safety margin; đặt deadline nội bộ ngắn hơn deadline Pod.
- Hook phải idempotent, bounded và không chờ dependency vô hạn.
- `maxSurge`/`maxUnavailable` điều khiển Rolling Update; PDB bảo vệ voluntary eviction và không thay thế graceful shutdown.
- Force delete có thể để process cũ tiếp tục chạy trên node; cần fencing và xác minh ownership trước khi dùng.
- Đo hook/drain duration, endpoint propagation, request reset và forced termination để hiệu chỉnh cấu hình.
- Kiểm thử dưới tải thật và với long-lived connection trước khi áp dụng policy termination cho Production.
