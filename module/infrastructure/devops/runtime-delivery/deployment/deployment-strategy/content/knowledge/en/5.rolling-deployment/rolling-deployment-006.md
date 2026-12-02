# Rút instance khỏi bộ cân bằng tải và xử lý kết nối đang tồn tại

> **Chương: Triển khai cuốn chiếu.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào một chi tiết quyết định tính liên tục của Rolling Update: **ngừng gửi request mới đến instance sắp dừng, đồng thời cho request và kết nối đang hoạt động đủ thời gian kết thúc an toàn**.

## 1. Vì sao chỉ xóa Pod khỏi danh sách backend là chưa đủ?

Trong một hệ thống có load balancer, cần phân biệt hai việc:

- **Ngừng nhận lưu lượng mới:** load balancer hoặc service discovery không chọn instance đó cho các kết nối/request mới.
- **Xử lý lưu lượng đang tồn tại:** request đã được gửi, TCP connection đã mở, HTTP keep-alive, HTTP/2 stream, gRPC call, WebSocket hoặc tác vụ nền đang chạy cần được hoàn tất, đóng có trật tự hoặc chuyển sang cơ chế phục hồi.

Khi một Pod bị xóa khỏi EndpointSlice hoặc bị deregister khỏi target group, điều đó không nhất thiết đóng ngay các kết nối TCP đã thiết lập. Một kết nối keep-alive có thể tiếp tục mang request mới; một WebSocket có thể tồn tại hàng giờ; một gRPC stream có thể đang truyền dữ liệu. Nếu process bị dừng ngay, client có thể gặp connection reset, timeout, request lỗi hoặc không biết thao tác đã được xử lý hay chưa.

Vì vậy, quy trình an toàn phải điều phối cả **routing, connection draining và shutdown của ứng dụng**. Readiness chỉ giúp kiểm soát việc chọn backend mới; nó không tự hoàn tất request đang chạy.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Câu hỏi được trả lời |
| --- | --- | --- |
| Readiness | Pod có đủ điều kiện nhận traffic mới hay không | Có nên đưa instance vào danh sách backend? |
| Deregistration / endpoint removal | Ngừng chọn instance trong cơ chế định tuyến | Load balancer còn gửi kết nối/request mới tới instance không? |
| Connection draining | Cho các kết nối/request hiện tại hoàn tất trong thời hạn cho phép | Kết nối nào còn được tiếp tục và bao lâu? |
| Graceful shutdown | Ứng dụng dừng nhận công việc mới, hoàn tất việc đang xử lý, giải phóng tài nguyên | Process có kết thúc sạch trước khi bị buộc dừng không? |
| Termination grace period | Khoảng thời gian Kubernetes dành cho quá trình kết thúc Pod | Ứng dụng có bao nhiêu thời gian trước khi bị SIGKILL? |

Các cơ chế này phối hợp với nhau nhưng không thay thế nhau. Ví dụ, readiness trả về lỗi có thể làm Pod bị loại khỏi backend cho request mới, nhưng không tự gửi HTTP/2 GOAWAY, đóng WebSocket hay đợi một giao dịch đang ghi database hoàn tất.

## 3. Vòng đời một instance trong lúc Rolling Update

Một luồng điển hình có thể mô tả như sau:

```mermaid
sequenceDiagram
    participant D as Deployment Controller
    participant K as Kubernetes API / EndpointSlice
    participant L as Load Balancer / Proxy
    participant P as Pod / Application
    participant C as Client
    D->>K: Bắt đầu thay Pod cũ
    K-->>L: Endpoint chuyển sang terminating / không Ready
    Note over L: Cập nhật backend bất đồng bộ
    P->>P: Bật drain mode, readiness = false
    L-->>C: Request mới đi tới backend Ready khác
    C->>P: Request/stream đang tồn tại tiếp tục
    P->>P: Hoàn tất request, đóng stream có trật tự
    P-->>K: Pod kết thúc sau drain
    K-->>D: Pod cũ đã dừng
    D->>K: Tiến trình rollout tiếp tục
```

Trình tự chi tiết phụ thuộc vào thời điểm Pod nhận `deletionTimestamp`, EndpointSlice controller, kube-proxy, Ingress/gateway, service mesh và load balancer bên ngoài. Các thành phần cập nhật trạng thái theo cách bất đồng bộ; không có một thao tác nguyên tử đồng thời rút Pod khỏi mọi điểm định tuyến.

### 3.1. Kubernetes làm gì khi Pod bị kết thúc?

Ở mức khái quát, khi Pod bị xóa:

1. API server ghi nhận yêu cầu xóa và thời điểm kết thúc.
2. EndpointSlice controller cập nhật trạng thái endpoint. Endpoint đang kết thúc được đánh dấu `terminating`; điều kiện `ready` của endpoint kết thúc là false để tránh chọn nó cho traffic thông thường. Điều kiện `serving` có thể cho biết endpoint vẫn đang phục vụ trong lúc kết thúc, tùy consumer có sử dụng thông tin này hay không.
3. Kubelet trên node bắt đầu quy trình dừng container. Nếu có `preStop`, hook được chạy trước khi gửi tín hiệu kết thúc cho process.
4. Container nhận tín hiệu kết thúc (thường là SIGTERM, tùy image/runtime) và ứng dụng có cơ hội shutdown sạch.
5. Khi hết `terminationGracePeriodSeconds`, process còn chạy có thể bị buộc dừng bằng SIGKILL.

Việc cập nhật EndpointSlice và việc chạy `preStop` diễn ra bất đồng bộ. Load balancer, Ingress controller hoặc service mesh cần thời gian quan sát thay đổi và cập nhật cấu hình/data plane. Vì vậy, ứng dụng nên dành một khoảng thời gian đo được để routing lan truyền trước khi ngừng hoàn toàn khả năng nhận kết nối.

**Lưu ý:** các proxy và controller không nhất thiết xử lý `serving`/`terminating` giống nhau. Một số có thể tiếp tục dùng endpoint đang terminating trong tình huống đặc biệt, chẳng hạn khi mọi endpoint đều đang terminating. Hãy kiểm tra hành vi của phiên bản Kubernetes, CNI, Ingress và load balancer đang dùng; không dựa vào một giả định chung cho mọi nền tảng.

## 4. Quy trình rút instance an toàn

Một quy trình drain nên có các giai đoạn sau:

### Giai đoạn 1 — Đánh dấu không nhận traffic mới

Ứng dụng chuyển sang trạng thái draining và readiness endpoint trả về không sẵn sàng. Kubernetes cập nhật EndpointSlice; Ingress, service mesh hoặc cloud load balancer cập nhật danh sách backend. Nếu dùng target group bên ngoài, bộ điều khiển tích hợp cần thực hiện deregistration đúng cách.

Trong giai đoạn lan truyền, instance có thể vẫn nhận một số request do cache định tuyến, health check interval hoặc kết nối đã mở. Ứng dụng phải còn khả năng xử lý chúng an toàn trong khoảng chuyển tiếp.

### Giai đoạn 2 — Chờ routing và deregistration lan truyền

Chờ các thành phần định tuyến ngừng chọn instance. Thời gian chờ cần được đo trên môi trường thực tế, bao gồm:

- Chu kỳ readiness probe và thời gian phát hiện trạng thái NotReady.
- Thời gian EndpointSlice được controller cập nhật và proxy quan sát thay đổi.
- Thời gian Ingress/service mesh cập nhật route hoặc endpoint.
- Health check interval, deregistration delay và propagation của cloud load balancer.
- DNS hoặc service discovery cache nếu hệ thống có dùng.

Không chọn một khoảng `sleep` tùy ý rồi coi đó là bảo đảm. Nếu dùng khoảng chờ trong `preStop`, phải đo thời gian lan truyền và theo dõi lỗi trong lúc rollout.

### Giai đoạn 3 — Ngừng nhận kết nối/công việc mới, giữ việc đang chạy

Sau khi luồng định tuyến mới đã rời instance, ứng dụng:

- Ngừng accept TCP connection mới hoặc ngừng nhận stream/request mới trên connection hiện có.
- Hoàn tất request đang xử lý trong giới hạn thời gian.
- Gửi tín hiệu kết thúc phù hợp với giao thức, ví dụ HTTP/2 GOAWAY.
- Chờ WebSocket/gRPC stream đóng theo chính sách đã thống nhất.
- Hoàn tất hoặc checkpoint tác vụ nền; chỉ ack message sau khi kết quả đã được ghi bền vững.

Không phải kết nối nào cũng có thể chờ vô hạn. Cần có deadline, thông báo đóng kết nối và phương án client reconnect/retry.

### Giai đoạn 4 — Đóng tài nguyên và kết thúc process

Ứng dụng đóng listener, connection pool, consumer, file, telemetry exporter và các tài nguyên khác theo thứ tự. Ghi log thời điểm bắt đầu drain, số request/connection còn lại, thời gian hoàn tất và lý do phải force close nếu có.

Nếu deadline hết mà vẫn còn kết nối, phải thực thi chính sách đã định nghĩa: đóng cưỡng bức, trả lỗi có thể retry, checkpoint hoặc chuyển công việc về queue. Kubernetes cuối cùng sẽ buộc kết thúc container khi hết grace period.

## 5. Xử lý theo từng loại kết nối

| Loại kết nối | Rủi ro khi dừng đột ngột | Cách drain phù hợp |
| --- | --- | --- |
| HTTP/1.1 request ngắn | Request đang xử lý bị reset hoặc timeout | Ngừng nhận request mới, hoàn tất request hiện tại, đóng keep-alive có kiểm soát |
| HTTP keep-alive | Client tiếp tục gửi request mới trên TCP connection cũ | Đánh dấu connection không nhận request mới; sau response hiện tại gửi `Connection: close` và đóng đúng thời điểm |
| HTTP/2 | Nhiều stream cùng chạy trên một TCP connection; đóng socket làm hỏng nhiều stream | Gửi GOAWAY với last-stream ID phù hợp, ngừng nhận stream mới, đợi stream hiện tại hoàn tất |
| gRPC | Unary call hoặc streaming RPC bị hủy giữa chừng | Dùng graceful stop của server; cho RPC đang chạy hoàn tất trong deadline, client reconnect theo backoff |
| WebSocket | Phiên tương tác bị mất, client có thể mất trạng thái chưa đồng bộ | Gửi close frame và mã/lý do phù hợp, lưu trạng thái cần thiết, hỗ trợ reconnect/resume |
| TCP dài hạn | FIN/RST làm đứt phiên hoặc mất dữ liệu chưa flush | Dừng accept, dùng protocol-level shutdown, flush dữ liệu, timeout rõ ràng |
| Worker/queue consumer | Message có thể bị mất, ack sớm hoặc xử lý trùng | Ngừng poll message mới, hoàn tất/checkpoint, ack sau commit, hỗ trợ retry và idempotency |

### 5.1. HTTP/1.1 và keep-alive

Load balancer có thể ngừng mở connection mới đến instance, nhưng một connection HTTP keep-alive đã tồn tại có thể tiếp tục được tái sử dụng. Server cần biết khi nào bắt đầu drain để:

1. Cho request hiện tại hoàn tất.
2. Không nhận request mới trên connection đó sau khi drain bắt đầu.
3. Gửi `Connection: close` trong response phù hợp và đóng socket có trật tự.

Không nên đóng tất cả socket ngay khi readiness chuyển sang false; điều đó có thể làm các request hợp lệ đang chạy thất bại. Cũng không nên giữ connection vô thời hạn vì client có thể không gửi request tiếp theo hoặc không chủ động đóng.

### 5.2. HTTP/2 và gRPC

HTTP/2 multiplex nhiều stream trên một connection. Đóng TCP connection ngay lập tức có thể ảnh hưởng nhiều request đồng thời. GOAWAY cho client biết server không nhận stream mới trên connection đó; stream đã được chấp nhận có thể tiếp tục hoàn tất. Với gRPC, dùng API graceful shutdown của server runtime (ví dụ graceful stop) và đặt deadline tối đa; sau deadline, force stop nếu cần.

Client cần retry có backoff và jitter. Với request không idempotent, phải có idempotency key hoặc cơ chế xác nhận trạng thái để tránh thực hiện giao dịch hai lần khi client không biết server đã commit hay chưa.

### 5.3. WebSocket và kết nối tương tác dài

Readiness false không tự đóng WebSocket đang mở. Ứng dụng cần thông báo phiên sắp kết thúc bằng close frame hoặc message riêng, cho client thời gian lưu trạng thái và reconnect. Nếu cần resume, dùng session ID/sequence number và lưu trạng thái ở nơi dùng chung; không dựa vào bộ nhớ của Pod sắp bị xóa.

Nếu sản phẩm không hỗ trợ reconnect/resume, phải đặt giới hạn tuổi phiên hoặc chọn thời điểm rollout ít người dùng. Một WebSocket kéo dài hàng giờ không thể được giữ vô hạn khi Pod có grace period hữu hạn.

### 5.4. Worker và tác vụ nền

Với consumer, drain thường gồm: ngừng lấy message mới, đợi message đang xử lý kết thúc, commit offset/ack sau khi ghi kết quả bền vững, rồi đóng consumer. Nếu deadline hết, không ack message chưa hoàn tất; queue cần hỗ trợ redelivery và ứng dụng cần idempotent để xử lý lại an toàn.

Với job dài, cần checkpoint tiến độ hoặc ghi trạng thái để một worker khác có thể tiếp tục. Chỉ dừng Pod sau khi xác nhận công việc được hoàn tất, checkpoint hoặc đưa về hàng đợi theo semantics đã thiết kế.

## 6. Phối hợp readiness, preStop và SIGTERM trên Kubernetes

Ba cơ chế này có vai trò khác nhau:

- **Readiness probe:** thông báo Pod có nên nhận traffic mới hay không. Trong drain mode, endpoint readiness nên trả lỗi ngay.
- **preStop hook:** được kubelet gọi trước khi gửi tín hiệu kết thúc cho container. Hook có thể gọi endpoint nội bộ để ứng dụng bắt đầu drain hoặc chờ một khoảng lan truyền đã đo.
- **SIGTERM handler:** ứng dụng thực hiện graceful shutdown, ngừng nhận công việc, hoàn tất request, đóng kết nối và giải phóng tài nguyên.

Thời gian chạy `preStop` **được tính trong** `terminationGracePeriodSeconds`, không phải thời gian cộng thêm. Ví dụ grace period 60 giây, preStop dùng 15 giây thì ứng dụng còn tối đa khoảng 45 giây sau khi nhận SIGTERM (chưa tính chi phí/hành vi khác của runtime). Cần để đủ thời gian cho cả drain và cleanup.

### 6.1. Mẫu Deployment minh họa

Manifest sau giả định ứng dụng có:

- `/readyz`: trả HTTP 200 khi được phép nhận traffic; trả lỗi khi drain mode bật.
- `/startupz`: trả thành công khi startup hoàn tất.
- `/healthz`: kiểm tra process còn hoạt động.
- `/internal/drain`: endpoint nội bộ bắt đầu quy trình drain. Handler chuyển readiness sang false, đợi routing lan truyền theo ngưỡng đã đo, ngừng nhận request/stream mới, đợi request hiện tại hoàn tất trong deadline và trả kết quả. Endpoint này phải được bảo vệ để chỉ kubelet hoặc thành phần tin cậy gọi được.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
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
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Các giá trị là ví dụ, không phải cấu hình dùng chung. `/internal/drain` cần được triển khai trong ứng dụng; Kubernetes chỉ gọi HTTP hook và chờ phản hồi, không tự hiểu logic drain. Handler cần có deadline thấp hơn grace period, loại trừ chính request điều khiển drain khỏi bộ đếm request đang chạy và trả về trước khi hết thời gian cho phép.

Với ví dụ 90 giây, nhóm có thể dành tối đa khoảng 60 giây cho routing propagation và drain, 20 giây cho cleanup sau SIGTERM, còn lại làm biên an toàn. Phải đo lại các giá trị theo request dài nhất và load balancer thực tế. Nếu drain handler đã hoàn tất việc đóng listener, SIGTERM handler cần idempotent và tiếp tục cleanup mà không khởi tạo lại nhận traffic.

Nếu ứng dụng chưa có drain endpoint, có thể dùng `preStop` để chờ một khoảng lan truyền đã đo trước khi process nhận SIGTERM; khi nhận SIGTERM, ứng dụng vẫn phải tự ngừng accept và drain request. Một lệnh `sleep` đơn thuần **không** xử lý kết nối đang tồn tại và không thay thế graceful shutdown.

### 6.2. Tại sao readiness và liveness phải tách biệt?

Khi ứng dụng vào drain mode:

- Readiness phải chuyển sang false để ngừng nhận traffic mới.
- Liveness vẫn nên thành công nếu process còn khỏe và đang drain bình thường.

Nếu liveness probe cũng trả lỗi khi drain, kubelet có thể restart container trong lúc ứng dụng đang cố hoàn tất request, làm mất tác dụng của graceful shutdown. Startup probe bảo vệ ứng dụng khởi động chậm trước khi readiness/liveness bắt đầu kiểm tra theo chu kỳ thông thường.

### 6.3. Lưu ý về PodDisruptionBudget

PodDisruptionBudget (PDB) giới hạn gián đoạn do một số thao tác eviction tự nguyện thông qua Eviction API, ví dụ drain node. PDB không điều khiển chiến lược RollingUpdate của Deployment và không thay thế `maxUnavailable`, readiness hay connection draining. Cần cấu hình riêng cho cả rollout và các hoạt động bảo trì node.

## 7. Cấu hình load balancer và service mesh

Kubernetes Service/EndpointSlice thường xử lý định tuyến bên trong cluster. Một ứng dụng thực tế có thể còn đi qua Ingress controller, API gateway, service mesh hoặc cloud load balancer. Mỗi tầng có timeout và chính sách drain riêng.

| Tầng | Cần kiểm tra |
| --- | --- |
| Service / EndpointSlice | Endpoint NotReady/terminating được xử lý ra sao; proxy quan sát cập nhật trong bao lâu |
| Ingress / gateway | Có ngừng chọn backend mới không; keep-alive, HTTP/2 và timeout được xử lý thế nào |
| Service mesh sidecar | Proxy có drain listener/connection và chờ upstream/downstream không; thứ tự kết thúc sidecar và app |
| Cloud load balancer | Target deregistration delay, health check interval, connection draining và hành vi WebSocket/gRPC |
| DNS / service discovery | TTL/cache có thể giữ địa chỉ cũ bao lâu; client có retry khi endpoint rời hệ thống không |

### 7.1. Căn chỉnh các timeout

Các timeout cần được thiết kế theo một ngân sách thời gian thống nhất:

```text
terminationGracePeriodSeconds
  >= thời gian preStop
   + thời gian ứng dụng drain sau SIGTERM
   + biên an toàn

Thời gian drain ứng dụng
  >= thời gian routing propagation (nếu ứng dụng còn phải nhận traffic chuyển tiếp)
   + thời gian tối đa cho request/stream được phép hoàn tất
   + thời gian cleanup
```

Load balancer có thể có deregistration delay riêng. Nếu delay của LB ngắn hơn thời gian request hợp lệ, LB có thể đóng connection trước khi ứng dụng hoàn tất. Nếu delay dài hơn grace period của Pod, Pod có thể bị SIGKILL khi LB vẫn cho rằng backend còn thời gian drain. Cần phối hợp các giá trị theo tài liệu của controller/cloud provider và kiểm chứng bằng thử nghiệm.

Không thể đặt một timeout đủ cho mọi kết nối dài vô hạn. Với stream hoặc WebSocket, chọn một trong các chính sách: cho phép tối đa một thời lượng xác định, gửi thông báo reconnect, hỗ trợ resume, hoặc trì hoãn rollout đến khung giờ ít ảnh hưởng.

### 7.2. Những trường hợp có thể bỏ qua readiness routing

Nếu client kết nối trực tiếp tới Pod IP, dùng headless Service, giữ địa chỉ backend trong cache riêng hoặc có connection pool không quan sát EndpointSlice, readiness false có thể không ngăn client tiếp tục kết nối tới instance. Cần cập nhật discovery ở client/gateway và có chính sách drain ở server. Đừng giả định mọi luồng truy cập đều đi qua cùng một Kubernetes Service.

## 8. Theo dõi drain bằng metric và log

Để biết quá trình drain có hiệu quả, mỗi instance nên phát ra hoặc có thể suy ra:

| Metric / sự kiện | Mục đích |
| --- | --- |
| Readiness transition và thời điểm endpoint rời backend | Đo thời gian ngừng nhận traffic mới |
| Số request đang xử lý | Biết còn bao nhiêu request cần hoàn tất |
| Số TCP connection/HTTP session đang mở | Phát hiện keep-alive hoặc kết nối dài chưa đóng |
| Số HTTP/2 stream/gRPC RPC đang hoạt động | Theo dõi multiplexed request |
| Số WebSocket/session còn mở | Đánh giá ảnh hưởng đến người dùng tương tác |
| Thời gian drain p50/p95/p99 | Chọn grace period dựa trên dữ liệu |
| Request reset/timeout/5xx trong rollout | Đo lỗi thực tế do chuyển phiên bản |
| Worker in-flight, queue lag, redelivery | Xác nhận tác vụ nền không bị mất |
| Force close / SIGKILL | Phát hiện drain vượt deadline |

Log nên có Pod name, release/version, drain start/end, số request còn lại và nguyên nhân force close. Tránh gắn ID người dùng hoặc connection ID có độ cardinality cao vào label metric; thông tin chi tiết nên nằm trong log có kiểm soát.

Đo từ phía client hoặc synthetic probe cũng rất quan trọng. Metric bên trong Pod có thể báo drain hoàn tất trong khi load balancer vẫn gửi request đến backend cũ do propagation chậm.

## 9. Kiểm chứng quá trình rút backend

### 9.1. Quan sát Pod và EndpointSlice

Trong lúc rollout, mở các lệnh theo dõi:

```bash
# Theo dõi Pod thay đổi trạng thái
kubectl get pods -n production -l app=orders-api -w

# Theo dõi EndpointSlice của Service
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api -w

# Xem chi tiết điều kiện endpoint
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api -o yaml

# Theo dõi tiến độ Deployment
kubectl rollout status deployment/orders-api -n production --timeout=10m

# Kiểm tra sự kiện và trạng thái Pod
kubectl describe pod <pod-name> -n production
```

Khi xem EndpointSlice, chú ý địa chỉ endpoint, `conditions.ready`, `conditions.serving` và `conditions.terminating` nếu phiên bản cluster hiển thị các trường này. Việc endpoint không còn Ready không chứng minh mọi load balancer bên ngoài đã cập nhật; phải kiểm tra target health và metric ở tầng đó.

### 9.2. Thử nghiệm kết nối trong lúc rollout

Trên staging, tạo tải có kiểm soát:

- Request HTTP ngắn liên tục để đo tỷ lệ lỗi.
- HTTP keep-alive với nhiều request trên cùng connection.
- HTTP/2 hoặc gRPC unary và streaming call.
- WebSocket giữ phiên trong lúc rollout.
- Worker đang xử lý một message mất nhiều thời gian.

Ghi lại số request thành công, lỗi, reset, timeout, reconnect, duplicate operation và thời gian phục hồi. Lặp lại thử nghiệm với tải gần mức cao điểm và khi có nhiều Pod bị thay liên tiếp. Kiểm tra cả trường hợp node/Ingress có độ trễ cập nhật lớn.

### 9.3. Tiêu chí nghiệm thu

Một rollout có drain tốt nên thỏa các điều kiện đã thống nhất, ví dụ:

- Không có request mới được định tuyến tới Pod sau khi endpoint đã rời trạng thái Ready, ngoài lượng request chuyển tiếp trong khoảng propagation đã dự báo.
- Request đang xử lý hoàn tất trong drain deadline hoặc được client retry an toàn.
- Không có giao dịch bị commit hai lần do retry.
- WebSocket/gRPC stream được kết thúc hoặc resume theo chính sách.
- Worker không ack message trước khi kết quả được ghi bền vững.
- Không có container bị SIGKILL trong các lần rollout bình thường.
- Tỷ lệ 5xx, reset và latency toàn dịch vụ vẫn nằm trong ngưỡng release.

Ngưỡng cụ thể phải dựa trên SLO, loại kết nối và mức độ quan trọng của nghiệp vụ; không dùng các con số minh họa như một chuẩn mặc định.

## 10. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đặt readiness false rồi xóa Pod ngay | Request/stream đang tồn tại bị ngắt | Thêm drain và graceful shutdown |
| Cho rằng endpoint removal đóng TCP connection | Keep-alive/WebSocket vẫn kết nối tới Pod | Quản lý connection ở tầng ứng dụng/proxy |
| preStop dùng `sleep` nhưng không có SIGTERM handler | Hết thời gian chờ, process dừng đột ngột | Triển khai shutdown handler; sleep chỉ dùng cho propagation nếu đã đo |
| Grace period ngắn hơn request dài nhất | Kubernetes gửi SIGKILL khi request chưa hoàn tất | Đặt deadline, giới hạn request hoặc hỗ trợ resume |
| Liveness fail khi drain | Container bị restart giữa lúc kết thúc | Tách readiness khỏi liveness |
| LB deregistration delay không khớp grace period | LB đóng sớm hoặc Pod chết trước khi LB drain xong | Căn chỉnh timeout và thử nghiệm end-to-end |
| Client retry mọi lỗi POST | Giao dịch bị thực hiện hai lần | Idempotency key, trạng thái giao dịch và retry có điều kiện |
| Không drain worker trước khi dừng | Message bị xử lý trùng hoặc mất trạng thái | Ngừng poll, checkpoint, ack sau commit, hỗ trợ redelivery |
| Sidecar proxy dừng trước app | App mất đường truyền hoặc kết nối bị reset | Cấu hình proxy drain và thứ tự shutdown phù hợp |
| Chỉ theo dõi Pod Ready | Không phát hiện lỗi từ góc nhìn người dùng | Theo dõi metric client/LB và synthetic transaction |

## 11. Bài thực hành: Rolling Update không làm rớt request

### Bối cảnh

`orders-api` chạy ba replica sau một Kubernetes Service. Deployment dùng Rolling Update, mỗi Pod có readiness probe. API hỗ trợ HTTP/1.1 keep-alive và HTTP/2; một số client mở gRPC stream trong khoảng 30 giây. Nhóm vận hành đặt mục tiêu không làm lỗi request hợp lệ trong quá trình cập nhật.

Số đo staging:

| Thành phần | Thời gian |
| --- | ---: |
| EndpointSlice và proxy cập nhật sau khi Pod chuyển NotReady | p95 4 giây |
| Cloud load balancer hoàn tất deregistration | p95 8 giây |
| Request HTTP thông thường dài nhất theo chính sách | 10 giây |
| gRPC stream được phép hoàn tất | 30 giây |
| Cleanup sau khi drain | 5 giây |

### Nhiệm vụ

1. Thiết kế trình tự readiness, deregistration, connection drain và SIGTERM.
2. Đề xuất `terminationGracePeriodSeconds` có biên dự phòng.
3. Xác định hành vi cho HTTP keep-alive, HTTP/2/gRPC và client retry.
4. Chọn cách theo dõi EndpointSlice và target health trong rollout.
5. Đặt tiêu chí rollback nếu 5xx, reset hoặc latency vượt ngưỡng.
6. Giải thích vì sao `maxUnavailable: 0` không tự bảo đảm không mất request.

### Gợi ý lời giải

Có thể dành khoảng 10 giây cho propagation/deregistration, tối đa 30 giây cho gRPC stream và 5 giây cleanup, sau đó cộng biên an toàn. Ví dụ grace period 60 giây là điểm khởi đầu để thử nghiệm, không phải kết luận từ các percentile riêng lẻ; cần đo phân bố tổng thời gian drain, tail latency và hành vi khi tải cao trước khi chốt.

Ứng dụng chuyển readiness sang false, chờ routing cập nhật, gửi GOAWAY cho HTTP/2/gRPC, ngừng request mới trên keep-alive, chờ request/stream hiện tại trong deadline rồi đóng tài nguyên. Client chỉ retry request an toàn hoặc có idempotency key. Theo dõi EndpointSlice, target health, active request/connection, reset và lỗi từ phía client. `maxUnavailable: 0` giúp Deployment giữ số Pod khả dụng theo cấu hình trong rollout bình thường, nhưng không ngăn được lỗi ứng dụng, node failure, LB propagation chậm, probe sai hoặc request đang tồn tại bị đóng đột ngột.

## 12. Checklist trước khi bật Rolling Update

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Readiness | Drain mode làm readiness false; liveness vẫn khỏe |
| EndpointSlice | Biết cách theo dõi Ready/Serving/Terminating và propagation |
| Load balancer | Có deregistration/connection draining và timeout được cấu hình |
| Ứng dụng | SIGTERM handler, preStop/drain endpoint và deadline rõ ràng |
| HTTP | Request hiện tại hoàn tất; keep-alive không nhận request mới sau drain |
| HTTP/2/gRPC | GOAWAY/graceful stop và giới hạn stream |
| WebSocket/TCP | Close protocol, reconnect/resume hoặc maintenance window |
| Worker | Ngừng poll, checkpoint, ack sau commit, idempotency |
| Timeout | preStop + drain + cleanup nhỏ hơn termination grace period |
| Client | Timeout, retry, backoff, jitter và idempotency key phù hợp |
| Quan sát | Metric active request/connection, reset, 5xx, drain duration |
| Kiểm thử | Có test keep-alive, stream dài, worker và tải gần production |

## Ghi nhớ

Rút instance khỏi bộ cân bằng tải chỉ giải quyết việc **không chọn nó cho traffic mới**. Một Rolling Update an toàn còn phải bảo vệ request và connection đã tồn tại. Hãy phối hợp readiness, EndpointSlice, deregistration ở load balancer, drain theo giao thức, SIGTERM và termination grace period; đồng thời kiểm chứng bằng metric từ cả Pod lẫn phía client.

Mỗi giao thức có cách kết thúc riêng: HTTP hoàn tất request và đóng keep-alive, HTTP/2/gRPC dùng GOAWAY hoặc graceful stop, WebSocket cần close/reconnect, worker cần checkpoint và ack đúng thời điểm. Khi các deadline được căn chỉnh và thử nghiệm dưới tải thực tế, rollout mới có thể thay instance từng bước mà không biến việc cập nhật Pod thành lỗi giao dịch của người dùng.
