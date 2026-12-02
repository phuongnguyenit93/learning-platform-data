# Xử lý yêu cầu đang chạy và ngăn nhận công việc mới trước khi dừng

> **Chương:** Triển khai Recreate  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Với chiến lược **Recreate**, nền tảng dừng các instance của phiên bản cũ trước khi tạo instance của phiên bản mới. Trong khoảng chuyển đổi, dịch vụ có thể không có instance sẵn sàng phục vụ. Vì vậy, trước khi tiến trình bị dừng, ứng dụng cần hoàn thành hai việc: **ngừng nhận thêm công việc mới** và **xử lý an toàn công việc đã nhận**.

Nếu dừng Pod ngay khi đang xử lý request thanh toán, cập nhật đơn hàng hoặc một message trong queue, hệ thống có thể mất kết quả, thực hiện thao tác hai lần hoặc để lại trạng thái không nhất quán. Một quy trình shutdown có kiểm soát giúp ứng dụng rời khỏi luồng phục vụ, hoàn tất phần việc đang chạy trong thời hạn cho phép, đóng tài nguyên và thoát trước khi bị buộc kết thúc.

Sau bài học, người học có thể:

- Phân biệt việc ngừng nhận request mới với việc hoàn tất request đang chạy.
- Thiết kế trình tự drain cho HTTP API, kết nối dài và queue worker.
- Cấu hình readiness, `preStop`, xử lý `SIGTERM` và `terminationGracePeriodSeconds` trên Kubernetes.
- Tính thời gian drain từ độ trễ định tuyến, thời gian xử lý tối đa và bước dọn dẹp.
- Bảo đảm message, transaction và công việc nền được xác nhận hoặc bàn giao an toàn.
- Quan sát và diễn tập quá trình dừng, khởi chạy lại và rollback của Recreate.

## 1. Hai việc phải hoàn thành trước khi dừng tiến trình

### 1.1. Ngừng nhận công việc mới

Một instance đang hoạt động thường có thể nhận việc qua nhiều đường: request HTTP, kết nối gRPC, WebSocket, message queue, lịch chạy định kỳ hoặc một bộ điều phối nội bộ. Khi bắt đầu shutdown, ứng dụng phải ngừng nhận thêm việc từ các nguồn này.

Với API, readiness cần chuyển sang trạng thái không sẵn sàng để Service hoặc load balancer loại instance khỏi tập backend phục vụ. Với queue worker, consumer phải ngừng poll hoặc nhận message mới. Với scheduler, instance cần từ bỏ quyền leader hoặc ngừng tạo job mới theo cơ chế điều phối của hệ thống.

Không nên nhầm **readiness** với **liveness**:

- **Readiness** trả lời câu hỏi instance có nên nhận traffic mới hay không. Khi bắt đầu drain, readiness chuyển sang `false`.
- **Liveness** cho biết tiến trình có cần được khởi động lại hay không. Không nên làm liveness thất bại chỉ để báo instance đang drain, vì kubelet có thể restart tiến trình trong lúc nó cần hoàn tất công việc.
- **Startup probe** bảo vệ ứng dụng trong thời gian khởi động chậm; nó không thay thế cơ chế drain khi shutdown.

Readiness false không tự động đóng mọi kết nối hiện có. Nó chủ yếu ảnh hưởng việc chọn endpoint cho traffic mới. Các proxy, ingress, service mesh và load balancer cần thời gian cập nhật; kết nối keep-alive hoặc HTTP/2 đang mở cũng có thể tiếp tục tồn tại. Ứng dụng vẫn phải tự kiểm soát việc nhận request mới ở tầng server.

### 1.2. Hoàn tất công việc đã nhận

Sau khi ngừng nhận việc mới, ứng dụng xử lý phần việc đang dang dở theo chính sách của workload:

| Loại workload | Công việc đang chạy | Hành động khi drain |
|---|---|---|
| HTTP request ngắn | Request đã vào handler | Cho hoàn tất, commit kết quả rồi trả response |
| Request dài hoặc streaming | Upload, export, stream dữ liệu | Cho hoàn tất trong deadline hoặc hủy có kiểm soát và để client thử lại |
| gRPC/HTTP/2 | RPC hoặc stream đang mở | Ngừng nhận RPC mới, phát tín hiệu đóng stream phù hợp và chờ RPC hiện tại |
| WebSocket | Phiên hai chiều đang mở | Thông báo reconnect, hoàn tất message đang xử lý và đóng phiên có mã trạng thái phù hợp |
| Queue consumer | Message đã nhận nhưng chưa xử lý xong | Hoàn tất rồi ack; hoặc dừng và trả/requeue message để consumer khác xử lý |
| Worker chạy job dài | Tác vụ nhiều bước | Lưu checkpoint an toàn, bàn giao lease hoặc hoàn tất trong deadline |
| Scheduler/leader | Job định kỳ hoặc quyền điều phối | Ngừng tạo job mới, nhường quyền có kiểm soát và bảo đảm không có hai leader cùng ghi |

Mục tiêu là tránh để tiến trình thoát trong lúc một thao tác chỉ mới thực hiện một phần. Với thao tác ghi dữ liệu, cần xác định rõ thời điểm commit và thời điểm xác nhận thành công. Không gửi ACK cho queue trước khi kết quả đã được lưu bền vững.

## 2. Trình tự graceful shutdown

Một quy trình phổ biến có các bước sau:

1. **Bắt đầu drain.** Nhận tín hiệu hoặc hook shutdown; đặt trạng thái nội bộ thành draining.
2. **Rút khỏi định tuyến.** Readiness chuyển false; EndpointSlice, ingress hoặc load balancer cập nhật danh sách backend. Đo thời gian lan truyền thực tế.
3. **Ngừng nhận việc mới.** Sau thời gian cần thiết để tuyến cập nhật, server ngừng nhận kết nối/request mới; consumer ngừng poll queue.
4. **Hoàn tất việc đang chạy.** Chờ request, RPC, message hoặc job hiện tại kết thúc trong deadline; lưu checkpoint hoặc trả việc chưa hoàn tất về hàng đợi.
5. **Đóng tài nguyên.** Flush log/telemetry, đóng connection pool, transaction, file và socket theo thứ tự phù hợp.
6. **Thoát bình thường.** Tiến trình kết thúc trước khi hết thời gian grace period.

Sơ đồ trình tự minh họa:

```mermaid
sequenceDiagram
    participant DC as Deployment controller
    participant K as Kubelet
    participant P as Pod phiên bản cũ
    participant R as Service / EndpointSlice / LB
    participant W as Workload đang chạy
    DC->>K: Xóa Pod cũ theo Recreate
    K->>P: Chạy preStop
    P->>P: Đánh dấu draining, readiness=false
    P-->>R: Endpoint không còn ready
    R-->>P: Cập nhật tuyến, ngừng chọn endpoint mới
    K->>P: Gửi SIGTERM sau preStop
    P->>P: Ngừng nhận công việc mới
    P->>W: Hoàn tất hoặc bàn giao công việc đang chạy
    W-->>P: Kết quả đã commit / message đã xử lý
    P->>P: Đóng tài nguyên và thoát
    P-->>K: Process exit 0
    DC->>DC: Tạo Pod phiên bản mới sau khi Pod cũ đã dừng
```

Với Deployment dùng Recreate, controller chờ các Pod cũ kết thúc trước khi tạo Pod mới. Do đó, thời gian drain là một phần của khoảng chuyển đổi và có thể kéo dài downtime. Cần thông báo và tính thời gian này vào kế hoạch phát hành.

## 3. Drain request HTTP và kết nối đang mở

### 3.1. Readiness false chưa đủ

Khi Pod bị xóa, Kubernetes cập nhật trạng thái endpoint để các thành phần định tuyến loại Pod khỏi traffic thông thường. Việc cập nhật qua EndpointSlice, kube-proxy, ingress, service mesh hoặc load balancer không diễn ra đồng thời tức thì. Một số request vẫn có thể đến trong khoảng chuyển tiếp.

Ứng dụng nên có trạng thái drain riêng. Khi nhận lệnh bắt đầu drain:

- Endpoint `/ready` trả trạng thái không sẵn sàng.
- Instance tiếp tục phục vụ trong một khoảng ngắn đã đo để tuyến cập nhật, nếu thiết kế cần giai đoạn này.
- Khi nhận `SIGTERM`, server ngừng accept kết nối mới và không nhận thêm request trên các kết nối đang mở.
- Request đang chạy được phép hoàn tất đến deadline; request mới đến sau thời điểm ngừng nhận cần được từ chối rõ ràng hoặc chuyển hướng retry theo hợp đồng API.

Nếu ứng dụng lập tức trả 503 ngay khi readiness false, request có thể gặp lỗi trong lúc load balancer chưa kịp loại endpoint. Nếu tiếp tục nhận request vô thời hạn, drain sẽ không bao giờ kết thúc. Cần xác định rõ giai đoạn rút tuyến và thời điểm ngừng nhận mới.

### 3.2. Xử lý các loại kết nối

- **HTTP/1.1 keep-alive:** server cần ngừng nhận request mới trên connection khi bắt đầu shutdown; có thể gửi `Connection: close` theo cách phù hợp với thư viện HTTP.
- **HTTP/2 và gRPC:** server có thể gửi `GOAWAY` để client không mở RPC mới trên connection đó, đồng thời cho RPC đang chạy hoàn tất trong thời gian giới hạn.
- **WebSocket:** gửi thông báo ứng dụng yêu cầu reconnect, ngừng nhận message mới và đóng socket có kiểm soát. Client cần có cơ chế reconnect và chống gửi trùng.
- **Upload/download dài:** giới hạn thời gian xử lý tối đa hoặc hỗ trợ resume; không giả định mọi client sẽ hoàn tất trước khi Pod bị dừng.

Client retry cần có backoff và jitter để tránh tất cả client dồn request vào Pod mới cùng lúc. Với API tạo giao dịch, dùng idempotency key hoặc mã yêu cầu duy nhất để retry không tạo giao dịch trùng.

### 3.3. Deadline cho request đang chạy

Đặt giới hạn thời gian cho từng request và cho toàn bộ quá trình shutdown. Ví dụ, nếu request thông thường có timeout 20 giây, hệ thống có thể cho drain tối đa 45 giây để xử lý phần lớn request còn lại, sau đó hủy các request quá hạn và ghi nhận kết quả chưa hoàn tất.

Không nên để một request không có timeout giữ Pod vô hạn. Cũng không nên đặt timeout drain ngắn hơn timeout mà client được phép sử dụng, nếu điều đó khiến request hợp lệ thường xuyên bị cắt giữa chừng.

## 4. Drain queue consumer và worker nền

Queue worker cần ngừng nhận message mới trước khi hoàn tất message đã nhận. Trình tự điển hình:

1. Đặt trạng thái `draining=true`; vòng poll/receive không lấy thêm message.
2. Chờ các handler đang xử lý hoàn tất hoặc đến deadline.
3. Với message đã xử lý thành công, commit kết quả bền vững rồi mới ACK.
4. Với message chưa xử lý xong, không ACK; để lease/visibility timeout hết hạn hoặc chủ động NACK/requeue theo semantics của broker.
5. Đóng consumer và connection sau khi trạng thái message đã rõ ràng.

| Tình huống khi dừng | Xử lý an toàn | Rủi ro nếu làm sai |
|---|---|---|
| Message đã commit kết quả nhưng chưa ACK | Broker có thể gửi lại; handler phải idempotent hoặc có deduplication | Tác vụ được thực hiện hai lần |
| Message đã nhận, chưa commit | Không ACK; cho phép giao lại | Mất message nếu ACK quá sớm |
| Job nhiều bước | Lưu checkpoint và trạng thái bước đã hoàn thành | Chạy lại từ đầu có thể lặp side effect |
| Lease sắp hết hạn | Gia hạn lease khi còn xử lý hoặc chủ động bàn giao | Worker khác nhận cùng job trong khi worker cũ vẫn chạy |
| Queue backlog tăng trong downtime | Bảo đảm retention, dung lượng và consumer capacity sau khi khởi động | Message hết hạn hoặc backlog không giảm kịp |

Với hệ thống dùng visibility timeout, lease hoặc lock phân tán, thời hạn này phải phù hợp với thời gian xử lý và shutdown. Nếu lease hết hạn trong khi worker cũ vẫn chạy, một worker mới có thể nhận cùng message. Dùng idempotency, fencing token hoặc cơ chế khóa phù hợp để ngăn hai worker cùng ghi kết quả.

Recreate tạo khoảng thời gian không có consumer. Producer có thể tiếp tục gửi message nếu broker giữ được backlog. Hãy xác nhận retention, quota, dung lượng queue và tốc độ xử lý sau khi phiên bản mới sẵn sàng. Nếu không thể lưu backlog đủ lâu, cần tạm dừng producer hoặc chuyển hệ thống sang chế độ bảo trì.

## 5. Tính `terminationGracePeriodSeconds`

Kubernetes cấp một khoảng thời gian để container dừng bình thường. Thời gian đếm bắt đầu khi Pod được yêu cầu kết thúc và bao gồm cả thời gian chạy `preStop`. Sau khi hook hoàn tất, kubelet gửi tín hiệu dừng (thường là `SIGTERM`) cho tiến trình chính. Nếu container vẫn chưa thoát khi hết grace period, kubelet buộc kết thúc bằng `SIGKILL`.

Ước lượng bảo thủ:

```text
Grace period tối thiểu
  >= thời gian preStop
   + thời gian lan truyền việc rút tuyến
   + thời gian drain request/job đang chạy
   + thời gian đóng tài nguyên
   + khoảng dự phòng
```

Ví dụ:

| Thành phần | Thời gian dự kiến |
|---|---:|
| Hook đánh dấu unready và chờ tuyến cập nhật | 10 giây |
| Request/job đang chạy cần thêm thời gian | 60 giây |
| Đóng connection pool, flush telemetry | 10 giây |
| Dự phòng cho dao động | 20 giây |
| **Tổng mục tiêu** | **100 giây** |

Trong ví dụ này, có thể cấu hình grace period 120 giây rồi kiểm chứng bằng thử nghiệm. Không lấy một con số mẫu làm chuẩn cho mọi ứng dụng. Hãy dùng phân phối thời gian xử lý thực tế, giới hạn timeout của client và thời gian cập nhật tuyến trong môi trường đang chạy.

Nếu đặt grace period quá ngắn, request/job có thể bị SIGKILL giữa chừng. Nếu đặt quá dài, mỗi lần Recreate sẽ kéo dài downtime và làm chậm lịch phát hành. Cần xử lý riêng những job dài hơn cửa sổ shutdown: checkpoint, chia job thành bước ngắn, bàn giao cho worker khác hoặc không bắt đầu job mới khi gần đến thời điểm bảo trì.

## 6. Cấu hình Kubernetes cho Deployment Recreate

Ví dụ dưới đây minh họa API có readiness endpoint đọc trạng thái drain. Ứng dụng vẫn phục vụ trong khoảng chờ tuyến cập nhật, sau đó xử lý `SIGTERM` bằng cách ngừng nhận request mới và drain request đang chạy.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: prod
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 2
            failureThreshold: 1
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "touch /tmp/draining; sleep 10"
```

Để ví dụ hoạt động, ứng dụng cần đáp ứng các điều kiện sau:

- Endpoint `/ready` trả không sẵn sàng khi file `/tmp/draining` tồn tại.
- Trong 10 giây chờ, ứng dụng vẫn xử lý request đến để tránh lỗi do tuyến chưa cập nhật xong.
- Sau khi nhận `SIGTERM`, server ngừng accept request mới, xử lý request đang chạy đến deadline và thoát.
- Tiến trình chính phải nhận được `SIGTERM`. Nếu container chạy shell làm PID 1, shell phải `exec` tiến trình ứng dụng hoặc chuyển tiếp tín hiệu đúng cách.
- Image ví dụ có `/bin/sh`; nếu dùng distroless hoặc filesystem chỉ đọc, thay hook bằng helper/endpoint drain phù hợp và cung cấp vùng ghi nếu ứng dụng dùng file trạng thái.

`sleep 10` chỉ là khoảng đệm minh họa cho thời gian cập nhật tuyến, không phải cơ chế drain. Hãy đo thời gian EndpointSlice, ingress và load balancer cập nhật rồi chọn khoảng đệm phù hợp. Thời gian `preStop` cũng bị tính vào 120 giây grace period.

Nếu muốn kiểm tra cấu hình trước khi áp dụng:

```bash
kubectl -n prod apply --dry-run=server -f deployment.yaml
kubectl -n prod diff -f deployment.yaml
```

Khi triển khai thật trong môi trường được phép:

```bash
kubectl -n prod apply -f deployment.yaml
kubectl -n prod rollout status deployment/checkout-api --timeout=10m
kubectl -n prod get pods -l app=checkout-api -w
```

Với queue worker, readiness cần điều khiển trạng thái consumer và vòng poll cần kiểm tra `draining` trước mỗi lần nhận message. Không dùng cấu hình API làm mẫu nguyên xi cho worker; quy tắc ACK, lease và checkpoint phụ thuộc broker và ứng dụng.

## 7. Ánh xạ sang cloud và load balancer

Trên cloud, cần phối hợp thao tác đưa backend ra khỏi target group với cơ chế graceful shutdown bên trong ứng dụng.

| Thành phần | Hành động khi drain | Bằng chứng cần quan sát |
|---|---|---|
| Load balancer / target group | Đánh dấu target không nhận kết nối mới, chờ connection draining hoặc deregistration delay | Target chuyển trạng thái, số kết nối và request mới giảm về 0 |
| Container orchestrator | Gửi tín hiệu dừng và chờ hết grace period | Thời gian từ stop request đến process exit; có bị force kill không |
| HTTP server | Ngừng nhận request mới, hoàn tất request đang chạy | Active request giảm về 0, không tăng lỗi bất thường |
| Queue broker | Consumer ngừng poll, ACK/NACK đúng thời điểm | Số message unacked, redelivery và queue lag |
| Database / cache | Hoàn tất transaction, đóng connection | Transaction mở, connection còn sót và lỗi commit |

`deregistration delay` của load balancer cần đủ cho thời gian xử lý kết nối nhưng không nên dài hơn yêu cầu downtime. Nếu target đã bị rút khỏi tuyến mà ứng dụng chưa hoàn tất request, connection hiện có có thể vẫn sống tùy loại load balancer và giao thức. Nếu ứng dụng dừng trước khi load balancer hoàn tất drain, client có thể gặp reset hoặc timeout.

Quy trình cloud thường gồm: đánh dấu target draining, chờ target hết request theo chính sách, gửi lệnh stop tới instance/container, chờ ứng dụng thoát, sau đó tạo và kiểm tra target phiên bản mới. Tên trạng thái và thứ tự API cụ thể phụ thuộc nhà cung cấp; cần xác nhận từ tài liệu nền tảng đang dùng.

## 8. Quan sát và xử lý lỗi trong quá trình dừng

Không chỉ nhìn trạng thái Pod `Terminating`. Cần quan sát cả lưu lượng, công việc đang chạy và kết quả dữ liệu.

| Tín hiệu | Câu hỏi vận hành | Kết quả mong đợi |
|---|---|---|
| Readiness và EndpointSlice | Pod đã bị loại khỏi endpoint phục vụ chưa? | Ready false; endpoint terminating hoặc không còn được chọn cho traffic mới |
| Request đang chạy | Có bao nhiêu request còn mở và request lâu nhất kéo dài bao lâu? | Bộ đếm giảm về 0 trước khi hết grace period |
| Request mới | Pod còn nhận request mới sau giai đoạn rút tuyến không? | Không nhận sau thời điểm stop-accept đã định nghĩa |
| Shutdown duration | Hook và handler shutdown mất bao lâu? | Nằm trong ngân sách grace period |
| Container termination | Có exit code bình thường hay bị SIGKILL? | Thoát bình thường, không có grace-period timeout |
| Queue | Có message unacked, redelivery hoặc backlog tăng bất thường không? | Message được ACK sau commit hoặc được giao lại; backlog giảm sau khi bản mới chạy |
| Dữ liệu | Có giao dịch/job ở trạng thái nửa chừng hoặc trùng không? | Đối soát không phát hiện mất hoặc lặp ngoài dự kiến |

Lệnh kiểm tra thường dùng:

```bash
kubectl -n prod get pods -l app=checkout-api -w
kubectl -n prod describe pod <pod-name>
kubectl -n prod get endpointslice -l kubernetes.io/service-name=checkout-api -w
kubectl -n prod logs <pod-name> --since=15m
kubectl -n prod get deployment checkout-api
kubectl -n prod rollout history deployment/checkout-api
```

Đồng thời theo dõi dashboard ứng dụng: active requests, request duration, rejected requests, số kết nối, shutdown duration, số job đang chạy, queue lag, message unacked và lỗi nghiệp vụ. Gắn `pod`, `version` và `release` vào log/metric để phân biệt lỗi của bản cũ trong lúc drain với lỗi của bản mới sau khi khởi động.

### 8.1. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Request bị reset khi Pod dừng | Server thoát trước khi request hoàn tất hoặc load balancer chưa drain xong | Tăng grace period theo số đo; sửa handler `SIGTERM`; điều chỉnh deregistration delay |
| Pod ở `Terminating` rất lâu | Request/job không có deadline, hook bị treo hoặc shutdown chờ tài nguyên | Đặt timeout, log bước shutdown và có chính sách xử lý khi quá hạn |
| Pod bị SIGKILL | Grace period ngắn hơn tổng thời gian hook, drain và cleanup | Tính lại ngân sách; kiểm tra thời gian từng giai đoạn |
| Readiness false nhưng vẫn có request mới | Tuyến cập nhật chậm hoặc kết nối keep-alive còn mở | Có giai đoạn propagation, server từ chối request mới sau mốc stop-accept và hỗ trợ retry |
| Queue xử lý trùng | Worker commit xong nhưng chưa ACK, hoặc lease hết hạn khi worker cũ vẫn chạy | Idempotency/deduplication, gia hạn lease và ACK sau commit |
| Message biến mất | ACK trước khi kết quả được lưu bền vững | Đưa ACK sau commit; diễn tập redelivery và đối soát |
| Downtime dài hơn dự kiến | Drain time cộng với thời gian tạo image/container và readiness của bản mới | Đo riêng từng pha, tối ưu startup và cập nhật thời gian bảo trì |

## 9. Rollback sau khi Recreate

Nếu phiên bản mới không đạt health check hoặc kiểm thử sau triển khai, có thể đưa Deployment về revision trước:

```bash
kubectl -n prod rollout undo deployment/checkout-api
kubectl -n prod rollout status deployment/checkout-api --timeout=10m
```

Với Recreate, rollback cũng dừng phiên bản mới trước khi tạo lại phiên bản cũ. Dịch vụ có thể tiếp tục downtime trong lần chuyển đổi ngược. Cần xác minh:

- Image và cấu hình của phiên bản cũ vẫn tồn tại và có thể pull/khởi chạy.
- Secret, ConfigMap, service account và quyền truy cập vẫn phù hợp.
- Database schema, message/event và dữ liệu do bản mới tạo vẫn tương thích với bản cũ.
- Job chưa hoàn tất được bàn giao hoặc chạy lại an toàn.
- Sau khi bản cũ Ready, request tổng thể và metric nghiệp vụ trở về baseline.

Rollback mã không tự hoàn tác transaction đã commit, message đã phát, email đã gửi hoặc dữ liệu đã thay đổi. Nếu bản mới đã ghi dữ liệu theo định dạng bản cũ không hiểu, phải dùng kế hoạch sửa/đối soát/bù trừ dữ liệu hoặc roll-forward bằng một bản sửa lỗi. Không chạy rollback chỉ dựa trên việc Pod cũ có thể khởi động.

## 10. Bài thực hành: drain trước khi Recreate

Thực hiện trong staging với API thử nghiệm và queue giả lập. Tạo request/job có thời gian xử lý xác định; không dùng giao dịch hoặc dữ liệu production.

1. **Thiết lập baseline.** Chạy phiên bản v1 với nhiều replica; đo request/giây, latency, số request đồng thời, queue lag và thời gian xử lý p95/p99.
2. **Thêm trạng thái drain.** Tạo readiness endpoint có thể chuyển false; bổ sung cơ chế ngừng poll queue và ngừng nhận request mới khi đến giai đoạn stop-accept.
3. **Xử lý tín hiệu dừng.** Cài `preStop` để đánh dấu unready; triển khai handler `SIGTERM` dừng listener/consumer, chờ request/job đang chạy và đóng tài nguyên.
4. **Tính grace period.** Dùng thời gian route propagation, request/job dài nhất, cleanup và safety margin để đặt `terminationGracePeriodSeconds`.
5. **Chạy Recreate.** Phát hành phiên bản v2 trong staging; quan sát EndpointSlice, log hook, thời điểm SIGTERM, số request đang chạy và lúc Pod mới bắt đầu tạo.
6. **Kiểm tra queue.** Dừng worker khi có message đang xử lý; xác minh message được ACK sau commit hoặc được giao lại, không bị mất và không gây side effect trùng.
7. **Thử lỗi có kiểm soát.** Tạo request vượt deadline, hook không thực hiện được hoặc worker cần checkpoint; xác định hành vi khi grace period sắp hết.
8. **Rollback.** Đưa về v1, đo downtime lần rollback và xác minh API, dữ liệu, backlog cùng trạng thái job.
9. **Báo cáo.** So sánh thời gian drain dự kiến/thực tế, request bị lỗi, job redelivery, queue lag, số lần SIGKILL và thời gian từ lúc bắt đầu Recreate đến khi bản mới Ready.

Bảng ghi nhận:

| Chỉ số | Kết quả |
|---|---|
| Thời gian cập nhật EndpointSlice / load balancer | … |
| Thời gian `preStop` | … |
| Thời gian request/job đang chạy hoàn tất | … |
| Thời gian đóng tài nguyên | … |
| Tổng thời gian Pod dừng | … |
| Số request mới đến sau khi bắt đầu drain | … |
| Số request bị reset/timeout/5xx | … |
| Số message ACK, NACK, redelivery | … |
| Queue lag lớn nhất và thời gian phục hồi | … |
| Pod bị SIGKILL hoặc hook lỗi | … |
| Thời gian từ lúc Recreate đến khi v2 Ready | … |
| Thời gian rollback và xác nhận dữ liệu | … |

**Tiêu chí hoàn thành:** người học chứng minh được ứng dụng rút khỏi định tuyến trước khi ngừng nhận việc mới; request/job đang chạy được hoàn tất hoặc bàn giao theo chính sách; grace period đủ theo số đo; không ACK trước commit; và rollback đã được xác minh cả về dịch vụ lẫn dữ liệu.

## 11. Checklist trước khi dừng phiên bản cũ

- [ ] Đã xác định mọi nguồn nhận việc: HTTP, gRPC, WebSocket, queue, scheduler và worker nền.
- [ ] Readiness có thể chuyển false khi bắt đầu drain; liveness không bị dùng sai mục đích.
- [ ] Đã đo thời gian cập nhật EndpointSlice, ingress, service mesh hoặc load balancer.
- [ ] Ứng dụng có cơ chế ngừng nhận request mới sau giai đoạn rút tuyến.
- [ ] Có deadline cho request, RPC, message và job đang chạy.
- [ ] Queue consumer ngừng poll; ACK chỉ sau khi kết quả được commit bền vững.
- [ ] Có idempotency, deduplication hoặc checkpoint cho công việc có thể được giao lại.
- [ ] Handler `SIGTERM` đóng listener, chờ công việc đang chạy và đóng tài nguyên.
- [ ] `preStop` và thời gian drain nằm trong `terminationGracePeriodSeconds`.
- [ ] Image có các công cụ mà hook yêu cầu; hook đã được thử trong môi trường tương tự production.
- [ ] Đã theo dõi active request, job, queue lag, shutdown duration và force kill.
- [ ] Image/config của bản cũ và kế hoạch xử lý dữ liệu vẫn sẵn sàng cho rollback.
- [ ] Đã đo downtime toàn bộ từ lúc dừng bản cũ đến khi bản mới Ready.

**Nguyên tắc vận hành:** hãy rút instance khỏi luồng nhận việc, hoàn tất hoặc bàn giao phần việc đã nhận, rồi mới để tiến trình thoát. Thời gian drain, grace period và thời gian downtime phải được đo trong môi trường thật của workload; một cấu hình `preStop` hoặc một trạng thái Pod `Terminating` tự nó chưa chứng minh shutdown an toàn.
