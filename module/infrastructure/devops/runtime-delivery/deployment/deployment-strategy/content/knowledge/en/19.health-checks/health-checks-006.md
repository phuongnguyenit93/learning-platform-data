# Đánh giá ảnh hưởng của kiểm tra sức khỏe tới việc rút hoặc nhận lưu lượng

**Chương: Kiểm tra sức khỏe**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, tập trung vào triển khai an toàn trên Kubernetes hoặc cloud. Health check không chỉ báo ứng dụng đang sống hay đã khởi động xong. Kết quả kiểm tra còn quyết định một instance có được nhận traffic mới, có bị rút khỏi Service/load balancer, có làm rollout tiếp tục được hay không, và có bị restart khi lỗi.

Một health check quá dễ dãi có thể đưa Pod chưa sẵn sàng vào phục vụ. Một health check quá nghiêm ngặt có thể rút toàn bộ Pod khỏi traffic hoặc tạo vòng lặp restart. Muốn kiểm soát rollout, cần phân biệt startup, readiness và liveness; hiểu nơi thực hiện từng phép kiểm tra; đo độ trễ lan truyền trạng thái đến data plane; và thiết kế warm-up, traffic admission, withdrawal cùng connection draining như một quy trình thống nhất.

## 1. Health check tác động đến traffic như thế nào?

Health check là tín hiệu để một thành phần quyết định cách xử lý instance:

- Khi instance **đạt điều kiện nhận traffic**, bộ điều phối có thể đưa nó vào endpoint list hoặc đánh dấu target healthy.
- Khi instance **không còn sẵn sàng**, bộ điều phối có thể ngừng gửi request mới đến instance đó.
- Khi instance **không còn hoạt động**, runtime có thể restart container hoặc thay thế instance.
- Khi instance **đang khởi động**, hệ thống có thể chờ trước khi bắt đầu các kiểm tra khác hoặc cho nhận traffic.

Luồng đơn giản:

~~~mermaid
flowchart TD
    A["Container được tạo"] --> B["Startup check"]
    B -->|Chưa hoàn tất| C["Chưa nhận traffic"]
    C --> B
    B -->|Thành công| D["Readiness check"]
    D -->|Not Ready| E["Không nhận request mới"]
    E --> D
    D -->|Ready| F["Service / Load Balancer có thể chọn instance"]
    F --> G["Phục vụ traffic"]
    G -->|Readiness thất bại hoặc bắt đầu drain| E
    G -->|Liveness thất bại| H["Runtime restart container"]
    H --> B
~~~

Cần phân biệt **rút traffic** với **restart**. Readiness thất bại thường chỉ khiến Pod không còn là endpoint Ready của Service; nó không tự restart container. Liveness thất bại mới có thể khiến kubelet restart container. Startup probe bảo vệ ứng dụng trong giai đoạn khởi động dài và trì hoãn việc thực hiện liveness/readiness cho đến khi startup thành công.

## 2. Ba loại probe trong Kubernetes

| Probe | Câu hỏi cần trả lời | Tác động chính khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi tạo chưa? | Container bị restart nếu startup không thành công trong giới hạn |
| Readiness | Instance có thể nhận và xử lý request mới ngay lúc này không? | Pod bị đánh dấu không Ready và thường bị loại khỏi endpoint phục vụ traffic mới |
| Liveness | Process có còn hoạt động theo cách có thể tự phục hồi không? | Kubelet restart container sau số lần thất bại liên tiếp theo cấu hình |

### 2.1. Startup probe

Startup probe dành cho ứng dụng khởi động lâu, ví dụ:

- Nạp cấu hình và chứng chỉ.
- Khôi phục cache hoặc state local.
- Tạo connection pool.
- Nạp model hoặc index.
- Chạy bước khởi tạo bắt buộc.
- Mở listener sau khi hoàn tất initialization.

Khi startup probe được cấu hình, Kubernetes chưa chạy readiness và liveness probe cho container đó cho đến khi startup probe thành công. Nếu startup không thành công trong giới hạn retry, container bị restart.

Startup probe giúp tránh đặt liveness timeout quá dài chỉ để chờ ứng dụng khởi động. Nó cũng tránh việc liveness probe kết luận nhầm rằng ứng dụng bị treo khi thực tế đang nạp dữ liệu.

### 2.2. Readiness probe

Readiness probe trả lời liệu Pod có thể nhận traffic mới hay không. Khi probe thất bại, Pod được đánh dấu NotReady; endpoint controller cập nhật trạng thái endpoint để Service không chọn Pod đó cho traffic mới sau khi thay đổi được truyền đến các thành phần liên quan.

Readiness phù hợp để kiểm tra:

- Initialization cần thiết đã hoàn tất.
- Listener và handler chính đã sẵn sàng.
- Ứng dụng chưa ở trạng thái draining.
- Local state hoặc cache tối thiểu đã sẵn sàng.
- Dependency bắt buộc cho request cụ thể có thể được sử dụng, nếu việc kiểm tra đó phản ánh đúng khả năng phục vụ và không gây hiệu ứng dây chuyền.

Readiness không nên được dùng như một liveness probe thứ hai. Một lỗi tạm thời của dependency dùng chung không nhất thiết có nghĩa process cần restart.

### 2.3. Liveness probe

Liveness probe xác định process có đang bị kẹt hoặc ở trạng thái không thể tự phục hồi hay không. Ví dụ:

- Event loop bị deadlock.
- Worker thread quan trọng không còn tiến triển.
- Process bị kẹt trong trạng thái lỗi nội bộ.
- Internal watchdog xác nhận vòng xử lý chính không còn hoạt động.

Liveness không nên phụ thuộc trực tiếp vào database, cache hoặc API bên ngoài nếu lỗi ở dependency đó không thể được khắc phục bằng cách restart process. Nếu database mất kết nối và liveness của mọi Pod cùng thất bại, Kubernetes có thể restart hàng loạt Pod trong khi database vẫn đang lỗi, làm sự cố nặng hơn.

## 3. Readiness, liveness và startup không thể thay thế nhau

Ví dụ ứng dụng đã khởi động xong nhưng database tạm thời mất kết nối:

- Startup vẫn thành công vì initialization đã hoàn tất.
- Liveness vẫn thành công vì process/event loop hoạt động bình thường.
- Readiness có thể thất bại nếu ứng dụng không thể phục vụ bất kỳ request quan trọng nào trong trạng thái hiện tại; hoặc có thể vẫn thành công nếu ứng dụng có fallback/degraded mode hữu ích.

Ví dụ một Pod đang drain để rollout:

- Startup đã hoàn tất.
- Liveness vẫn thành công.
- Readiness chuyển sang thất bại để ngừng nhận traffic mới.
- Ứng dụng vẫn giữ các request/kết nối hiện có cho đến khi hoàn tất hoặc hết drain deadline.

Ví dụ process bị deadlock:

- Startup đã thành công từ trước.
- Readiness có thể thất bại nếu health handler vẫn trả lời được và phát hiện trạng thái không phục vụ được.
- Liveness thất bại để runtime restart process.

| Tình huống | Startup | Readiness | Liveness |
|---|---|---|---|
| Đang nạp model lần đầu | Chưa đạt | Chưa chạy khi có startup probe | Chưa chạy khi có startup probe |
| Đã khởi động, hoạt động bình thường | Đạt | Đạt | Đạt |
| Process khỏe nhưng đang drain | Đạt | Không đạt | Đạt |
| Dependency dùng chung tạm lỗi | Đạt | Theo khả năng phục vụ/fallback | Thường vẫn đạt |
| Event loop bị treo | Đã đạt trước đó | Có thể không trả lời | Không đạt |
| Pod chưa warm cache | Đạt nếu initialization hoàn tất | Có thể chưa đạt nếu cache là điều kiện phục vụ | Đạt |

## 4. Kubernetes cập nhật endpoint khi readiness thay đổi

Pod readiness là một phần của trạng thái Pod. Service controller và EndpointSlice controller sử dụng trạng thái đó để cập nhật danh sách endpoint.

Khi Pod chuyển NotReady:

1. Readiness probe thất bại đủ số lần liên tiếp.
2. Pod Ready condition chuyển sang False.
3. EndpointSlice phản ánh endpoint không còn Ready cho traffic mới.
4. Các data plane như kube-proxy, CNI/eBPF dataplane, Ingress hoặc service mesh nhận thay đổi theo cơ chế riêng.
5. Request mới dần không còn được gửi đến Pod đó.

Quá trình này không phải một thao tác tức thời đồng bộ trên mọi node và proxy. Có độ trễ do probe interval, threshold, controller reconciliation, watch propagation, proxy programming và external load balancer health check.

Một lệnh kiểm tra:

~~~bash
kubectl get pods -n production -l app=catalog-api
kubectl get endpointslice -n production   -l kubernetes.io/service-name=catalog-api -o yaml
kubectl describe pod -n production <pod-name>
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Trong EndpointSlice, kiểm tra các điều kiện như Ready, Serving và Terminating. Endpoint terminating có thể vẫn được đánh dấu Serving trong thời gian đang drain, trong khi Ready không còn cho traffic thông thường. Hành vi xử lý endpoint terminating còn phụ thuộc proxy, Service traffic policy và dataplane; cần xác minh trên cluster thực tế.

Readiness false không tự đóng các connection đã thiết lập. Nó điều khiển việc chọn endpoint cho traffic mới. Connection draining và graceful shutdown cần được thực hiện riêng.

## 5. External load balancer có health check riêng

Trong môi trường cloud, load balancer có thể kiểm tra target bằng health check riêng. Trạng thái target ở load balancer không nhất thiết thay đổi cùng thời điểm với Pod Ready.

Có thể có nhiều lớp:

- Kubernetes readiness probe kiểm tra container/Pod.
- EndpointSlice phản ánh endpoint của Service.
- Ingress controller hoặc service mesh có endpoint health/ejection logic.
- Cloud load balancer kiểm tra node, NodePort hoặc Pod IP tùy target mode.
- DNS/global traffic manager có health check region hoặc endpoint riêng.

Ví dụ:

~~~mermaid
flowchart TD
    P["Pod readiness"] --> E["EndpointSlice"]
    E --> K["Kubernetes Service dataplane"]
    E --> I["Ingress / Service Mesh"]
    I --> L["Cloud Load Balancer target"]
    L --> C["Client traffic"]
    H["LB health probe riêng"] --> L
~~~

Cần xác định load balancer đang kiểm tra điều gì:

- Node có trả lời health check NodePort không?
- Pod IP/target có trả lời trực tiếp không?
- Health endpoint có kiểm tra readiness của ứng dụng không?
- Target group có deregistration delay hay connection draining không?
- Health threshold và interval là bao nhiêu?
- Có nhiều LB/region layers không?

Một target có thể Healthy ở external LB nhưng Pod readiness đã false nếu LB chỉ kiểm tra node hoặc một endpoint khác. Ngược lại, Pod Ready nhưng LB target chưa Healthy do health check chưa đủ số lần thành công hoặc cấu hình network/port sai.

Không gộp các trạng thái này thành một nhãn Healthy duy nhất trên dashboard. Hiển thị nguồn và thời điểm cập nhật của từng tín hiệu.

## 6. Ảnh hưởng của probe interval và threshold

Probe không phát hiện trạng thái ngay đúng thời điểm ứng dụng thay đổi. Thời gian phản ứng phụ thuộc:

- periodSeconds: khoảng thời gian giữa các lần probe.
- timeoutSeconds: thời gian tối đa chờ một lần probe.
- failureThreshold: số lần thất bại liên tiếp để coi probe thất bại.
- successThreshold: số lần thành công liên tiếp để phục hồi readiness.
- initialDelaySeconds: thời gian chờ trước probe đầu tiên.
- Startup probe budget: giới hạn startup trước khi container bị restart.

Ví dụ readiness:

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
~~~

Nếu endpoint bắt đầu lỗi ngay sau một lần probe vừa thành công, hệ thống có thể cần khoảng vài chu kỳ probe mới đánh dấu NotReady. Không coi phép tính failureThreshold nhân periodSeconds là thời gian chính xác tuyệt đối vì lịch probe, timeout, scheduling và controller propagation có thể làm thay đổi thời gian thực tế.

Một số lưu ý:

- Readiness có thể dùng successThreshold lớn hơn 1 để tránh endpoint chập chờn được đưa vào traffic ngay sau một lần trả lời tốt.
- Liveness và startup probe yêu cầu successThreshold là 1.
- Timeout quá ngắn có thể gây false negative khi node hoặc CPU đang bận.
- Period quá ngắn làm tăng tải health endpoint và có thể khuếch đại sự cố.
- Failure threshold quá thấp dễ tạo flapping; quá cao làm chậm phát hiện instance lỗi.

Nên kiểm thử thời gian từ lúc chủ động làm readiness fail đến lúc request mới ngừng đến Pod. Đó mới là withdrawal latency thực tế của đường đi.

## 7. Thiết kế endpoint health check

Một ứng dụng có thể cung cấp endpoint riêng:

| Endpoint | Ý nghĩa | Nội dung phù hợp |
|---|---|---|
| /startup | Initialization đã hoàn tất | Config đã nạp, listener và thành phần bắt buộc đã sẵn sàng |
| /ready | Có thể nhận request mới | Không draining, handler chính có thể phục vụ, local prerequisites đạt |
| /live | Process có thể tiếp tục chạy | Event loop/worker chính còn tiến triển, không bị deadlock |

Không nhất thiết phải dùng đúng ba URL này; quan trọng là tách rõ semantics.

Health endpoint nên:

- Trả kết quả nhanh, có timeout ngắn và predictable.
- Ít phụ thuộc vào tài nguyên dùng chung.
- Không thực hiện truy vấn nặng hoặc thay đổi dữ liệu.
- Không tiết lộ credential, connection string, topology hoặc lỗi nhạy cảm.
- Có status code phù hợp: thành công khi đạt, mã lỗi khi không đạt.
- Có thể quan sát riêng số lần probe và lý do NotReady.
- Không yêu cầu authentication phức tạp khiến kubelet/LB không gọi được; giới hạn truy cập ở network hoặc endpoint policy phù hợp.

Không trả 200 chỉ vì process đang chạy. Nhưng cũng không kiểm tra mọi dependency ở mọi lần probe nếu việc đó tạo tải lớn hoặc gây cascade.

## 8. Có nên kiểm tra database và dependency trong readiness?

Đây là quyết định kiến trúc, không có câu trả lời chung cho mọi ứng dụng.

Readiness có thể kiểm tra một dependency nếu request không thể được xử lý có ý nghĩa khi dependency đó không khả dụng. Ví dụ API ghi đơn hàng không thể nhận request nếu database primary không thể commit. Tuy nhiên, nếu tất cả Pod cùng kiểm tra một database đang lỗi và đều chuyển NotReady, Service có thể không còn endpoint nào để trả lỗi có kiểm soát hoặc cung cấp fallback.

Cần cân nhắc:

- Dependency có bắt buộc cho tất cả route không?
- Ứng dụng có degraded mode hoặc cache/fallback không?
- Lỗi dependency có cục bộ hay toàn hệ thống?
- Readiness failure có làm mất khả năng phục vụ health/diagnostic endpoint không?
- Việc probe dependency có tạo thêm tải trong lúc dependency đang quá tải không?
- Khi dependency hồi phục, Pod có thể tự phục hồi mà không cần restart không?

Một mẫu phù hợp là readiness đánh giá khả năng phục vụ tổng thể của instance dựa trên trạng thái đã được theo dõi/cached, thay vì mỗi probe tạo một loạt truy vấn mới. Liveness chỉ kiểm tra khả năng tiến triển của process, không dùng để restart Pod chỉ vì database bên ngoài mất kết nối.

Nếu API có nhiều route với dependency khác nhau, một readiness gate duy nhất có thể quá thô. Có thể cần tách service, route hoặc traffic class theo khả năng phục vụ, thay vì rút toàn bộ Pod khỏi mọi loại request vì một dependency không liên quan.

## 9. Traffic admission: khi nào Pod mới bắt đầu nhận traffic?

Khi Pod mới khởi động, các bước admission thường gồm:

1. Container chạy và startup probe thành công.
2. Ứng dụng hoàn tất initialization cần thiết.
3. Readiness probe thành công đủ số lần.
4. Pod Ready condition chuyển True.
5. EndpointSlice cập nhật endpoint Ready.
6. Service dataplane, Ingress, mesh hoặc external LB nhận thay đổi.
7. Endpoint bắt đầu được chọn cho request mới.

Thời điểm traffic thực sự đến Pod phụ thuộc đường đi. Với Service nội bộ, kube-proxy hoặc dataplane cập nhật endpoint. Với cloud LB, còn có target registration và health threshold. Với service mesh, proxy có thể cần nhận endpoint update và áp dụng policy.

### 9.1. Readiness pass chưa chắc đã warm-up xong

Một Pod có thể trả /ready thành công nhưng vẫn chưa đủ năng lực nhận tải:

- Cache còn lạnh.
- JIT compilation chưa hoàn tất.
- Connection pool chưa đạt số lượng mong muốn.
- Model/index mới nạp một phần.
- Background refresh chưa xong.
- Local rate limit hoặc worker pool chưa ổn định.

Nếu đưa Pod vào traffic quá sớm, một phần request đầu tiên có thể có latency cao hoặc lỗi. Có thể dùng readiness condition bổ sung để chỉ báo Ready sau khi warm-up hoàn tất; hoặc dùng slow-start/gradual traffic ramp ở proxy/LB nếu có hỗ trợ.

Không nên dùng sleep cố định thay cho tín hiệu sẵn sàng thực tế. Warm-up cần có timeout, metric và tiêu chí hoàn tất.

### 9.2. Readiness gate và minReadySeconds

Kubernetes hỗ trợ readiness gates để thêm điều kiện vào Pod Ready condition, ví dụ một controller bên ngoài xác nhận target đã được đăng ký hoặc một bước chuẩn bị đã hoàn tất. Cần controller cập nhật condition tương ứng; chỉ khai báo gate mà không có controller sẽ khiến Pod không đạt Ready.

Deployment có minReadySeconds để một Pod phải duy trì trạng thái Ready trong một khoảng thời gian trước khi được tính là Available cho tiến trình rollout. Điều này giúp rollout controller đánh giá độ ổn định, nhưng **không tự trì hoãn traffic admission**: Pod có thể đã Ready và được Service đưa vào endpoint trước khi đủ minReadySeconds.

Nếu mục tiêu là trì hoãn nhận traffic, phải điều khiển readiness hoặc traffic routing riêng, không dựa vào minReadySeconds.

## 10. Traffic withdrawal: khi nào Pod ngừng nhận request mới?

Pod có thể bị rút khỏi traffic khi:

- Readiness probe thất bại.
- Ứng dụng chủ động chuyển sang draining.
- Pod bắt đầu termination.
- Controller loại endpoint khỏi Service.
- External LB đánh dấu target unhealthy.
- Service mesh eject endpoint do outlier detection.
- Operator thay đổi routing hoặc rollout policy.

Khi rút traffic, cần phân biệt ba thời điểm:

1. **Withdrawal decision:** hệ thống quyết định endpoint không nhận request mới.
2. **Data-plane convergence:** proxy/LB/node đã nhận cấu hình mới.
3. **Connection drain complete:** request/connection đang tồn tại đã hoàn tất hoặc bị đóng theo policy.

Readiness false chủ yếu tác động đến lựa chọn endpoint mới. Nó không đảm bảo connection hiện hữu đã biến mất.

Một Pod có thể không còn nhận request mới nhưng vẫn có active HTTP keep-alive, WebSocket, gRPC stream hoặc request dài. Ứng dụng cần ngừng nhận stream mới, cho request hiện tại hoàn tất và đóng connection trước khi hết grace period.

## 11. Phối hợp readiness với graceful shutdown

Một chu trình shutdown an toàn thường có:

1. Ứng dụng nhận tín hiệu bắt đầu drain hoặc Pod có deletion timestamp.
2. Ứng dụng chuyển readiness sang false.
3. EndpointSlice và proxy/LB lan truyền thay đổi.
4. Ứng dụng ngừng nhận request mới; nếu cần, gửi GOAWAY cho HTTP/2/gRPC.
5. Request đang chạy được hoàn tất trong drain window.
6. Worker không nhận job mới; job đang chạy hoàn tất hoặc checkpoint/ack theo policy.
7. Ứng dụng flush dữ liệu và đóng connection pool.
8. Process thoát trước khi termination grace period kết thúc.

Có thể dùng preStop hook để phối hợp một khoảng propagation buffer, nhưng hook chạy trong termination grace period. Không giả định sleep một số giây cố định sẽ bảo đảm mọi load balancer đã ngừng gửi traffic. Phải đo thời gian propagation thực tế và dùng cơ chế drain của proxy/ứng dụng.

Readiness failure không thay thế connection draining. Ngược lại, chỉ đóng listener mà không cập nhật readiness/endpoint có thể khiến proxy tiếp tục chọn Pod và nhận connection reset.

## 12. Health check và Rolling Update

Deployment controller dùng trạng thái Pod Ready/Available để điều phối rollout.

Các tham số quan trọng:

- maxSurge: số Pod có thể tạo vượt desired replicas trong rollout.
- maxUnavailable: số Pod có thể không Available trong rollout.
- minReadySeconds: thời gian Pod phải Ready liên tục trước khi tính Available.
- progressDeadlineSeconds: thời gian rollout được phép không tiến triển trước khi báo lỗi tiến trình.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Trong ví dụ, startup probe cho phép thời gian khởi động xấp xỉ tối đa theo 30 lần kiểm tra cách nhau 5 giây, cộng ảnh hưởng timeout/scheduling. Đây là cấu hình minh họa, cần điều chỉnh theo startup latency đo được.

Với maxUnavailable bằng 0, rollout cần Pod mới trở thành Available trước khi giảm Pod cũ theo policy. Nếu readiness không bao giờ đạt, rollout có thể bị kẹt và không tiến thêm. Nếu readiness quá dễ dãi, Pod chưa đủ năng lực có thể nhận traffic và Deployment vẫn đánh giá Available.

**minReadySeconds không phải traffic warm-up delay.** Service có thể đưa Pod vào endpoint khi Pod Ready; minReadySeconds chỉ ảnh hưởng cách Deployment tính Available.

## 13. Health check quá nghiêm ngặt hoặc quá dễ dãi

| Cấu hình/vấn đề | Tác động đến traffic | Hậu quả có thể xảy ra |
|---|---|---|
| Readiness quá nghiêm ngặt | Pod bị rút khỏi endpoint | Giảm capacity, không còn endpoint, rollout bị kẹt |
| Readiness quá dễ dãi | Pod nhận traffic quá sớm | Request lỗi, latency cao, overload |
| Liveness kiểm tra dependency dùng chung | Nhiều Pod restart đồng thời khi dependency lỗi | Restart storm và phục hồi chậm |
| Probe interval quá ngắn | Trạng thái thay đổi liên tục | Endpoint flapping và tăng tải health endpoint |
| Failure threshold quá thấp | Rút traffic vì một đợt chậm ngắn | Capacity dao động, rollout gián đoạn |
| Success threshold quá thấp | Pod trở lại traffic ngay sau một lần tốt | Traffic admission khi instance chưa ổn định |
| Timeout probe quá ngắn | Probe timeout khi node bận | False unhealthy |
| Health endpoint làm query nặng | Probe tạo tải lên dependency | Khuếch đại sự cố đang diễn ra |
| Không có startup probe | Liveness bắt đầu quá sớm | Restart trước khi initialization hoàn tất |
| Không có drain | Endpoint bị rút nhưng connection bị cắt | Reset request, lỗi stream hoặc job bị lặp |

Health check phải cân bằng giữa thời gian phát hiện và độ ổn định. Đặt ngưỡng dựa trên tải và latency thực tế, không chỉ theo ví dụ mặc định.

## 14. Tác động của health check lên Canary và Blue-Green

### 14.1. Canary

Canary cần hai loại tín hiệu:

- Health của Pod/target để biết instance có thể nhận traffic.
- Metric của release/variant để biết phiên bản mới có thực sự phục vụ tốt hay không.

Pod Ready chỉ chứng minh health check đạt, không chứng minh business outcome tốt. Canary vẫn cần theo dõi error rate, latency, saturation, business metric và rollback guardrail.

Khi Candidate trở nên NotReady, traffic router cần ngừng gửi traffic mới đến Candidate. Nếu Candidate vẫn Ready nhưng error rate cao, health endpoint có thể không phát hiện lỗi nghiệp vụ; cần metric-based analysis và quyết định giảm weight/rollback.

### 14.2. Blue-Green

Blue-Green thường giữ hai môi trường và chuyển traffic giữa chúng. Trước cutover:

- Green phải đạt startup/readiness.
- External LB target và route của Green phải Healthy.
- Warm-up và synthetic check phải hoàn tất.
- Database/API compatibility phải cho phép Green phục vụ.
- Blue cần tiếp tục sẵn sàng trong rollback window.

Sau cutover, nếu Green mất readiness, routing có thể cần chuyển về Blue. Tuy nhiên, nếu Green đã ghi dữ liệu theo schema mà Blue không hiểu, rollback traffic có thể không an toàn dù Blue target Healthy.

Health check xác nhận khả năng phục vụ kỹ thuật; nó không thay thế kiểm tra tương thích dữ liệu hoặc rollback readiness.

## 15. Readiness của worker và background job

Với worker, readiness thường không đồng nghĩa với HTTP traffic. Nó có thể quyết định worker có nhận job mới từ queue hay không.

Một worker đang drain cần:

- Ngừng poll hoặc ngừng nhận message mới.
- Hoàn tất job hiện tại hoặc checkpoint.
- Ack/commit chỉ sau khi side effect đã an toàn.
- Gia hạn visibility timeout/lease nếu job còn chạy.
- Đóng consumer connection sau khi không còn job in-flight.

Nếu readiness chuyển NotReady nhưng worker vẫn poll queue, health signal không thực sự ngăn job mới. Cần tích hợp readiness/drain state với queue consumer loop.

Liveness của worker nên kiểm tra tiến triển của vòng xử lý, không chỉ việc process vẫn trả lời HTTP. Một worker không xử lý message vì queue rỗng không phải là unhealthy.

## 16. Quan sát và đo hiệu quả health check

Dashboard nên tách các tín hiệu theo lớp:

| Tín hiệu | Nguồn | Câu hỏi |
|---|---|---|
| Startup probe result | Kubelet/Pod status | Initialization đã hoàn tất chưa? |
| Readiness result | Kubelet/Pod condition | Pod có được xem là Ready không? |
| Liveness result/restart count | Kubelet/container status | Process có bị restart do health check không? |
| EndpointSlice Ready/Serving/Terminating | Kubernetes API | Service đang xem endpoint như thế nào? |
| Proxy endpoint state | Ingress/service mesh | Proxy đã nhận endpoint update chưa? |
| LB target health | Cloud LB | Target đã được admission/withdrawal chưa? |
| Active connections/in-flight | Application/proxy | Còn request nào đang chạy không? |
| Traffic share | Access logs/metrics | Request mới thực tế đang đến version/Pod nào? |
| Warm-up duration | Application metrics | Pod cần bao lâu để đạt năng lực phục vụ? |
| Withdrawal latency | Correlated timestamps | Mất bao lâu từ readiness failure đến request cuối? |
| Admission latency | Correlated timestamps | Mất bao lâu từ readiness success đến request đầu? |

Nên gắn các dimension như cluster, region, service, release ID, Pod và probe type trong logs/traces. Với metrics, tránh label cardinality cao như request ID hoặc user ID.

### 16.1. Đo admission và withdrawal latency

Ghi các mốc thời gian:

~~~text
Admission:
  t0 = startup completed
  t1 = readiness first success
  t2 = Pod Ready condition true
  t3 = EndpointSlice endpoint Ready
  t4 = proxy/LB target healthy
  t5 = first production request

Admission latency = t5 - t1

Withdrawal:
  w0 = readiness first failure or drain requested
  w1 = Pod Ready condition false
  w2 = EndpointSlice endpoint no longer Ready
  w3 = proxy/LB stops selecting target
  w4 = last new request received
  w5 = last in-flight connection/request completed

Withdrawal latency = w4 - w0
Drain duration = w5 - w4
~~~

Tách withdrawal latency khỏi drain duration để biết request mới đã ngừng đến lúc nào và connection cũ còn sống bao lâu. Nếu chỉ nhìn Pod Ready=False, chưa thể kết luận load balancer đã ngừng gửi traffic.

## 17. Runbook kiểm chứng health check trong rollout

**Bước 1 – Lập bản đồ health signals**

- Liệt kê startup/readiness/liveness probe.
- Liệt kê Ingress, service mesh và cloud LB health check.
- Ghi endpoint, port, interval, timeout và threshold.
- Xác định component nào thực sự điều khiển traffic.

**Bước 2 – Định nghĩa semantics**

- Startup chỉ báo initialization hoàn tất.
- Readiness chỉ báo có thể nhận request/job mới.
- Liveness chỉ báo process cần restart hay có thể tự phục hồi.
- Xác định degraded mode và dependency bắt buộc.

**Bước 3 – Đặt probe budget**

- Chọn period/timeout/threshold từ latency đo được.
- Tính thời gian phát hiện lỗi và phục hồi gần đúng.
- Kiểm tra startup budget và restart behavior.
- Tránh probe quá dày hoặc query dependency nặng.

**Bước 4 – Kiểm tra traffic admission**

- Tạo Pod mới trong staging.
- Quan sát startup success, readiness success và Pod Ready.
- Theo dõi EndpointSlice, proxy và LB target health.
- Gửi request tổng hợp để xác định request đầu tiên.
- Kiểm tra warm-up và slow-start nếu có.

**Bước 5 – Kiểm tra traffic withdrawal**

- Chủ động làm readiness thất bại trong staging.
- Ghi thời gian Pod condition và EndpointSlice thay đổi.
- Quan sát proxy/LB ngừng chọn target.
- Xác nhận không còn request mới đến Pod.
- Theo dõi active request/connection đến khi drain hoàn tất.

**Bước 6 – Kiểm tra liveness và startup**

- Mô phỏng process bị treo trong môi trường thử nghiệm.
- Xác nhận liveness restart đúng lúc.
- Mô phỏng startup kéo dài.
- Xác nhận startup probe bảo vệ container khỏi liveness restart quá sớm.
- Kiểm tra restart không tạo tải đồng loạt.

**Bước 7 – Đánh giá rollout**

- Chạy Rolling Update với maxSurge/maxUnavailable đã chọn.
- Xác minh Pod Ready và Available được hiểu đúng.
- Kiểm tra minReadySeconds không bị dùng nhầm làm traffic delay.
- So sánh admission/withdrawal latency với SLO.
- Lưu bằng chứng và điều chỉnh policy.

## 18. Bài thực hành: đo tác động health check lên traffic

Thực hiện trong lab hoặc staging với một Deployment có ít nhất ba replica, Service, Ingress hoặc load balancer và endpoint health riêng. Không cố ý làm unhealthy trên production.

**Bước 1 – Thiết lập baseline**

- Tạo /startup, /ready và /live với semantics riêng.
- Cấu hình probe period, timeout và threshold.
- Ghi số Pod Ready, EndpointSlice và target health.
- Gửi traffic tổng hợp liên tục để quan sát phân phối.

**Bước 2 – Admission Pod mới**

- Tạo một Pod mới với warm-up có kiểm soát.
- Giữ readiness false trong giai đoạn warm-up.
- Chuyển readiness true khi initialization hoàn tất.
- Ghi thời điểm Pod Ready, EndpointSlice update, LB healthy và request đầu tiên.
- Tính admission latency.

**Bước 3 – Withdrawal Pod**

- Chuyển readiness false có chủ đích.
- Theo dõi số lần probe thất bại và thời điểm Pod NotReady.
- Quan sát EndpointSlice và proxy/LB.
- Ghi request cuối cùng được gửi đến Pod.
- Tính withdrawal latency.

**Bước 4 – Drain connection**

- Tạo request dài hoặc WebSocket/gRPC stream.
- Bắt đầu drain Pod.
- Xác minh request mới không đến, connection hiện hữu được hoàn tất/đóng theo policy.
- Đo drain duration và SIGTERM-to-exit.

**Bước 5 – Thử probe failure**

- Tạo lỗi dependency dùng chung nhưng giữ process hoạt động.
- Xác nhận liveness không restart toàn bộ Pod chỉ vì dependency lỗi.
- Quan sát readiness theo degraded-mode policy.
- Khôi phục dependency và đo thời gian Pod quay lại Ready.

**Bước 6 – Rolling Update**

- Triển khai version mới theo maxSurge/maxUnavailable.
- Quan sát rollout có bị kẹt do readiness không.
- Xác nhận Pod mới chỉ nhận traffic sau khi đạt gate.
- So sánh error rate và latency trước/sau admission.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Probe design | Startup/readiness/liveness endpoint và ý nghĩa |
| Probe settings | Period, timeout, failure/success threshold |
| Startup | Initialization duration và restart count |
| Admission | Pod Ready, EndpointSlice, LB healthy, first request |
| Withdrawal | Probe failure, NotReady, endpoint update, last new request |
| Draining | Active connections, in-flight request, drain duration |
| Dependency failure | Readiness behavior và liveness restart behavior |
| Rollout | maxSurge, maxUnavailable, minReadySeconds và progress |
| Traffic | Request share, error rate và latency theo version |
| Kết luận | Pass / Fail / Inconclusive và thay đổi cần thiết |

## 19. Tiêu chí hoàn thành

Một hệ thống sử dụng health check để điều khiển traffic an toàn khi nhóm vận hành chứng minh được:

- Startup, readiness và liveness có mục tiêu riêng, không bị dùng thay thế lẫn nhau.
- Readiness phản ánh khả năng nhận traffic mới và không gây cascade do dependency dùng chung.
- Liveness phát hiện trạng thái process không thể tự phục hồi, không restart vì lỗi dependency thông thường.
- Startup probe bảo vệ ứng dụng khởi động lâu.
- Probe interval, timeout và threshold phù hợp với latency thực tế.
- EndpointSlice, proxy/service mesh và external LB được quan sát riêng.
- Pod chỉ nhận traffic sau khi initialization và warm-up cần thiết hoàn tất.
- Pod bị rút khỏi traffic mới khi không còn Ready hoặc bắt đầu drain.
- Connection đang tồn tại được xử lý theo drain policy; readiness không bị nhầm là đóng connection.
- Rolling Update dùng readiness/availability đúng cách; minReadySeconds không bị hiểu nhầm là traffic delay.
- Canary/Blue-Green kết hợp health check với metric nghiệp vụ và data compatibility.
- Admission latency, withdrawal latency và drain duration được đo bằng timestamp.
- Có runbook để dừng rollout, phục hồi endpoint và rollback khi guardrail thất bại.

Health check là một phần của cơ chế điều khiển traffic. Startup xác nhận ứng dụng đã khởi tạo, readiness quyết định instance có thể nhận việc mới, còn liveness quyết định process có cần restart. Khi các tín hiệu này được phối hợp với EndpointSlice, proxy, load balancer, warm-up và connection draining, hệ thống có thể đưa phiên bản mới vào traffic đúng lúc và rút phiên bản lỗi ra mà không tạo ra một đợt gián đoạn ngoài dự kiến.
