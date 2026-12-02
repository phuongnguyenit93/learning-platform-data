# Thiết kế kết thúc êm và xử lý yêu cầu đang chạy

## Vì sao ứng dụng cần kết thúc có trật tự?

Trong Kubernetes, Pod có thể bị kết thúc khi Deployment rollout, scale giảm replica, node được drain hoặc người vận hành xóa workload. Khi Pod dừng đột ngột, các request đang xử lý có thể bị ngắt, giao dịch chưa hoàn tất có thể thất bại và message đang xử lý có thể bị mất hoặc chạy lặp lại. Một ứng dụng được thiết kế tốt cần nhận biết thời điểm kết thúc, ngừng nhận công việc mới và hoàn tất công việc đang chạy trong giới hạn thời gian cho phép.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, cập nhật ứng dụng không chỉ là tạo Pod phiên bản mới. Hệ thống còn phải thay thế Pod cũ mà vẫn giữ luồng phục vụ ổn định. Kubernetes cung cấp tín hiệu và khoảng thời gian để tiến trình dừng, nhưng chính ứng dụng phải triển khai logic graceful shutdown phù hợp với giao thức và loại công việc của nó.

Các mục tiêu của một quy trình kết thúc êm:

- Ngừng đưa request mới tới Pod sắp kết thúc.
- Cho các request hoặc message đã bắt đầu có thời gian hoàn tất.
- Đóng kết nối, flush dữ liệu và giải phóng tài nguyên theo thứ tự.
- Kết thúc tiến trình trước khi hết termination grace period.
- Giữ replica còn lại đủ khả năng phục vụ trong suốt rollout hoặc scale-down.

Kết thúc êm không bảo đảm mọi request đều thành công trong mọi tình huống. Client có thể mất kết nối do lỗi node, network partition hoặc hết thời gian chờ. Ứng dụng và client vẫn cần timeout, retry có kiểm soát và cơ chế idempotency cho thao tác có thể được gửi lại.

## 1. Những sự kiện có thể khiến Pod phải dừng

Một Pod có thể kết thúc vì nhiều nguyên nhân:

| Nguyên nhân | Ví dụ | Thành phần khởi tạo |
|---|---|---|
| Rolling update | Deployment thay image hoặc Pod template | Deployment controller |
| Scale down | Giảm replicas hoặc autoscaler thu hẹp workload | Deployment/ReplicaSet controller hoặc autoscaler |
| Xóa Pod | Người vận hành chạy kubectl delete pod | API request |
| Drain node | Bảo trì hoặc thay thế node | Người vận hành hoặc automation |
| Eviction | Node thiếu tài nguyên hoặc bị eviction theo policy | Kubelet hoặc eviction manager |
| Job hoàn tất hoặc bị dừng | Batch workload kết thúc hoặc bị xóa | Job controller hoặc API request |
| Node mất hoặc lỗi nghiêm trọng | Máy chủ tắt đột ngột, mất kết nối | Hạ tầng hoặc kubelet/node controller |

Graceful shutdown có thể hoạt động khi kubelet còn khả năng điều khiển container và runtime còn phản hồi. Nếu node mất điện hoặc kernel crash, tiến trình không có cơ hội xử lý SIGTERM. Vì vậy, không được dùng shutdown hook như biện pháp duy nhất để bảo vệ dữ liệu; cần transaction, checkpoint, replication và retry ở tầng ứng dụng.

## 2. Vòng đời kết thúc Pod trong Kubernetes

Khi API server nhận yêu cầu xóa Pod, Pod được đánh dấu đang kết thúc và có deletionTimestamp. Pod thường hiển thị trạng thái Terminating trong kubectl. Kubelet trên node thực hiện quy trình dừng container theo grace period của Pod.

Quy trình tổng quát:

1. API server ghi nhận yêu cầu xóa và thời điểm bắt đầu termination.
2. Các controller quan sát Pod đang kết thúc; EndpointSlice controller cập nhật condition của endpoint tương ứng.
3. Kubelet thực hiện lifecycle hook preStop nếu container có khai báo.
4. Sau khi preStop hoàn tất, kubelet yêu cầu runtime gửi tín hiệu kết thúc, thường là SIGTERM, tới tiến trình chính của container.
5. Ứng dụng ngừng nhận công việc mới, drain các request đang chạy và đóng tài nguyên.
6. Nếu tiến trình chưa kết thúc khi grace period hết, runtime có thể buộc kết thúc bằng SIGKILL.
7. Kubelet và runtime dọn dẹp container, Pod sandbox và tài nguyên liên quan.

~~~mermaid
sequenceDiagram
    participant API as API server
    participant ES as EndpointSlice controller
    participant K as Kubelet
    participant APP as Ứng dụng
    participant RT as Container runtime
    API->>API: Ghi deletionTimestamp và grace period
    API-->>ES: Pod chuyển sang terminating
    ES->>ES: Cập nhật endpoint conditions
    API-->>K: Pod cần kết thúc
    K->>APP: Chạy preStop nếu được khai báo
    APP-->>K: preStop hoàn tất
    K->>RT: Yêu cầu gửi SIGTERM
    RT->>APP: SIGTERM tới tiến trình chính
    APP->>APP: Ngừng nhận việc mới và drain công việc đang chạy
    APP-->>RT: Tiến trình thoát
    RT-->>K: Container đã dừng
~~~

Các hoạt động này có thể diễn ra đồng thời ở nhiều thành phần. Việc endpoint được cập nhật và kubelet chạy preStop không tạo thành một giao dịch đồng bộ trên toàn cluster. Cần thiết kế ứng dụng để chịu được khoảng chuyển tiếp khi một số proxy hoặc client vẫn còn biết địa chỉ Pod cũ.

## 3. EndpointSlice và việc ngừng đưa traffic mới tới Pod

Service chọn backend thông qua selector hoặc EndpointSlice được quản lý phù hợp. Khi Pod bắt đầu kết thúc, EndpointSlice controller cập nhật endpoint conditions:

- terminating=true cho biết endpoint đang trong quá trình kết thúc.
- ready=false cho biết endpoint không được xem là sẵn sàng cho traffic thông thường.
- serving có thể vẫn là true nếu ứng dụng còn phục vụ trong giai đoạn termination.

Endpoint terminating không còn là endpoint Ready thông thường. Một số dataplane có thể sử dụng endpoint đang terminating như lựa chọn dự phòng khi không còn endpoint khác phù hợp; hành vi cụ thể phụ thuộc phiên bản Kubernetes và implementation. Do đó, không nên giả định mọi proxy và load balancer lập tức ngừng gửi traffic tới Pod tại cùng một thời điểm.

EndpointSlice controller, kube-proxy hoặc dataplane thay thế, ingress controller và load balancer bên ngoài có chu kỳ quan sát/cập nhật khác nhau. Client cũng có thể giữ DNS cache, connection pool hoặc kết nối TCP đã mở. Vì vậy, graceful shutdown cần hai lớp bảo vệ:

1. Kubernetes và dataplane giảm việc chọn Pod đó cho kết nối mới.
2. Ứng dụng tự chuyển sang trạng thái draining, từ chối hoặc ngừng nhận công việc mới và bảo vệ các request đang chạy.

Có thể quan sát endpoint:

~~~bash
kubectl get endpointslices -n <namespace>
kubectl get endpointslices -n <namespace> -o yaml
kubectl describe service <service-name> -n <namespace>
~~~

Khi đọc EndpointSlice, kiểm tra địa chỉ endpoint và condition ready, serving, terminating. Đừng chỉ dựa vào việc endpoint còn xuất hiện trong danh sách để kết luận nó vẫn được chọn như backend Ready bình thường.

## 4. terminationGracePeriodSeconds: ngân sách thời gian dừng

Trường terminationGracePeriodSeconds trong Pod specification xác định khoảng thời gian tối đa dành cho việc kết thúc Pod một cách có trật tự. Giá trị mặc định thường là 30 giây. Khi hết thời gian này, các tiến trình container còn chạy có thể bị buộc dừng.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example/api:v1
~~~

Thời gian này cần đủ cho toàn bộ quy trình:

- Thời gian chạy preStop hook.
- Thời gian để trạng thái endpoint và dataplane lan truyền.
- Thời gian ứng dụng ngừng nhận request mới.
- Thời gian chờ request hoặc message đang chạy hoàn tất.
- Thời gian đóng kết nối, flush dữ liệu và giải phóng tài nguyên.

Thời gian chạy preStop được tính trong grace period, không phải một khoảng thời gian cộng thêm trước grace period. Nếu preStop mất 15 giây trong ngân sách 60 giây, ứng dụng còn khoảng 45 giây sau đó để xử lý tín hiệu và thoát. Không nên dựa vào phần gia hạn nhỏ mà kubelet có thể yêu cầu trong một số tình huống hook kéo dài; hãy thiết kế để hook kết thúc đúng hạn.

Nếu grace period quá ngắn, ứng dụng có thể bị SIGKILL khi vẫn còn request. Nếu quá dài, node giữ container và tài nguyên lâu hơn cần thiết, đồng thời thao tác drain hoặc rollout kéo dài. Hãy đo thời gian xử lý request dài nhất, thời gian flush và thời gian drain dưới tải thực tế để chọn giá trị.

## 5. preStop hook và SIGTERM phối hợp ra sao?

preStop là lifecycle hook được kubelet chạy trước khi gửi tín hiệu kết thúc cho tiến trình container. Hook có thể gọi HTTP endpoint, chạy lệnh trong container hoặc thực hiện hành động phù hợp với ứng dụng.

Ví dụ gọi endpoint nội bộ để bắt đầu drain:

~~~yaml
lifecycle:
  preStop:
    httpGet:
      path: /internal/drain
      port: 8080
      scheme: HTTP
~~~

Endpoint /internal/drain là logic do ứng dụng cung cấp. Khi nhận lệnh, ứng dụng có thể:

- Đặt cờ draining để readiness endpoint trả trạng thái không sẵn sàng.
- Ngừng nhận request hoặc message mới theo chính sách.
- Chờ một khoảng propagation buffer có giới hạn để proxy cập nhật.
- Theo dõi số request đang chạy và chờ chúng hoàn tất.
- Trả kết quả cho hook khi giai đoạn drain đã đạt điều kiện.

Sau khi hook hoàn tất, kubelet gửi SIGTERM. Ứng dụng vẫn cần xử lý SIGTERM như một đường kết thúc chính thức, kể cả khi preStop đã khởi động drain. Tránh thiết kế mà hook và signal handler cùng thực hiện hai lần thao tác không idempotent.

Một lựa chọn khác là không dùng preStop: ứng dụng nhận SIGTERM, lập tức chuyển readiness sang false, ngừng nhận việc mới và drain request đang chạy. Cách này đơn giản hơn nếu ứng dụng kiểm soát đầy đủ shutdown. Dù chọn cách nào, vẫn phải tính tới propagation bất đồng bộ của EndpointSlice và dataplane.

### Không dùng sleep thay cho logic drain

Một số cấu hình dùng preStop sleep để chờ endpoint propagation. Khoảng chờ có thể giúp giảm race condition nhưng không bảo đảm kết nối đang chạy được hoàn tất, cũng không làm ứng dụng ngừng nhận request mới.

Nếu cần propagation buffer, hãy đặt thời gian dựa trên quan sát thực tế của ingress/load balancer và kết hợp với cờ draining trong ứng dụng. Giữ buffer ngắn, có giới hạn và nằm trong grace period. Không dùng sleep dài như cách thay thế cho readiness, endpoint updates hoặc xử lý SIGTERM.

## 6. Xử lý SIGTERM đúng trong container

Kubelet yêu cầu runtime gửi tín hiệu kết thúc tới tiến trình chính của container. Trên Linux, tín hiệu mặc định thường là SIGTERM. Ứng dụng cần đăng ký signal handler hoặc dùng framework có hỗ trợ graceful shutdown.

Khi nhận SIGTERM, ứng dụng nên:

1. Chuyển trạng thái nội bộ sang draining.
2. Ngừng nhận kết nối hoặc công việc mới.
3. Để request/message đang xử lý hoàn tất trong giới hạn thời gian.
4. Đóng listener, connection pool và các dependency theo thứ tự phù hợp.
5. Flush log, metric hoặc dữ liệu cần bảo toàn.
6. Kết thúc process với exit code phù hợp.

### Bảo đảm tín hiệu tới đúng process

Nếu image chạy shell wrapper làm PID 1 và shell khởi chạy ứng dụng như tiến trình con, tín hiệu có thể không được chuyển tiếp đúng cách. Dùng exec trong entrypoint để thay shell bằng tiến trình ứng dụng, hoặc dùng init process nhỏ có khả năng chuyển tiếp tín hiệu và thu gom zombie process.

Ví dụ entrypoint shell:

~~~sh
#!/bin/sh
set -eu

# Chuẩn bị môi trường nếu cần
exec /app/server
~~~

Lệnh exec thay shell bằng /app/server, giúp tiến trình ứng dụng nhận tín hiệu trực tiếp hơn. Cần kiểm tra hành vi của image thực tế, đặc biệt khi dùng shell script, process supervisor hoặc nhiều tiến trình trong một container.

Nếu ứng dụng cần chạy nhiều process độc lập, hãy dùng supervisor/init process được thiết kế để chuyển tín hiệu và quản lý tiến trình con. Không giả định mọi shell wrapper đều tự chuyển SIGTERM cho toàn bộ process tree.

## 7. Drain request HTTP đang chạy

Với HTTP server, graceful shutdown thường gồm việc ngừng nhận kết nối mới và cho các request đang xử lý hoàn tất:

1. Đặt trạng thái server thành draining.
2. Readiness endpoint trả trạng thái không sẵn sàng.
3. Ngừng accept kết nối mới trên listener hoặc yêu cầu proxy không gửi thêm request.
4. Giữ các request đang xử lý tiếp tục chạy.
5. Chờ đến khi số request in-flight bằng 0 hoặc hết drain timeout.
6. Đóng listener và connection pool.
7. Kết thúc tiến trình.

Đóng listener không nhất thiết làm ngắt các kết nối đã được chấp nhận. Cách server xử lý keep-alive, request pipelining và connection pool phụ thuộc framework.

### HTTP/1.1 keep-alive

Một client có thể giữ TCP connection mở và gửi nhiều request tuần tự trên cùng kết nối. Khi bắt đầu drain, server có thể ngừng nhận request mới trên connection đó, trả header Connection: close phù hợp và đóng kết nối sau khi response đang chạy hoàn tất. Cần tránh đóng socket ngay khi còn response chưa gửi xong.

### HTTP/2 và gRPC

HTTP/2 cho phép nhiều stream đồng thời trên một connection. Đóng TCP connection ngay có thể làm nhiều request/stream bị gián đoạn. Server hoặc proxy hỗ trợ graceful shutdown có thể gửi HTTP/2 GOAWAY để báo client không mở stream mới trên connection đó, sau đó chờ các stream hiện tại hoàn tất trong giới hạn.

Với gRPC, cần dùng cơ chế graceful stop/shutdown của thư viện server. Client cần có deadline, retry policy và xử lý lỗi UNAVAILABLE phù hợp. Không phải mọi retry đều an toàn; thao tác ghi dữ liệu cần idempotency key hoặc cơ chế chống thực hiện trùng.

### WebSocket và kết nối dài

WebSocket, server-sent events và các kết nối streaming có thể tồn tại lâu hơn request HTTP thông thường. Ứng dụng cần chính sách riêng: gửi close frame hoặc thông báo reconnect, đặt deadline cho thời gian drain và cho client kết nối lại tới Service. Nếu kết nối không thể kết thúc trong grace period, cần chấp nhận khả năng bị ngắt và thiết kế resume/checkpoint khi nghiệp vụ yêu cầu.

## 8. Xử lý request và transaction đang thực hiện

Không phải request nào cũng nên được phép chạy tới khi hoàn tất vô hạn. Ứng dụng cần giới hạn thời gian xử lý còn lại:

- Đặt deadline tối đa cho request và truyền deadline tới dependency.
- Không bắt đầu transaction mới sau khi chuyển sang draining.
- Cho transaction hiện tại commit hoặc rollback theo logic nghiệp vụ.
- Nếu kết quả commit không rõ do mất kết nối, client cần kiểm tra trạng thái hoặc dùng idempotency key trước khi retry.
- Đóng connection pool sau khi request in-flight đã hoàn tất.

Ví dụ một API nhận yêu cầu thanh toán có thể đã gửi giao dịch tới nhà cung cấp nhưng chưa nhận phản hồi khi Pod bị dừng. Nếu client tự retry mà không có idempotency key, giao dịch có thể được thực hiện hai lần. Graceful shutdown giảm khả năng bị ngắt nhưng không thay thế cơ chế chống trùng ở tầng nghiệp vụ.

### Request dài hơn termination grace period

Nếu một request có thể kéo dài nhiều phút nhưng grace period chỉ vài chục giây, request vẫn có nguy cơ bị ngắt. Có ba hướng thiết kế:

1. Giới hạn thời gian request để nó có thể hoàn tất trong drain budget.
2. Chuyển công việc dài thành job/message bất đồng bộ có checkpoint.
3. Cho phép client tiếp tục hoặc truy vấn trạng thái qua request mới sau khi kết nối cũ kết thúc.

Không nên tăng grace period vô hạn để bảo vệ một request không có giới hạn. Thời gian shutdown cần phù hợp với giới hạn vận hành của cluster và quy trình node maintenance.

## 9. Worker và message consumer: dừng nhận việc mới

Đối với worker xử lý queue, khái niệm request đang chạy tương đương message đã được nhận nhưng chưa hoàn tất.

Một quy trình shutdown an toàn:

1. Ngừng poll hoặc nhận message mới.
2. Không nhận thêm lease sau khi bắt đầu drain.
3. Hoàn tất message hiện tại nếu còn đủ thời gian.
4. Ghi kết quả và ACK sau khi xử lý thành công.
5. Nếu không thể hoàn tất, NACK hoặc để lease/visibility timeout hết theo semantics của queue để message được giao lại.
6. Đóng consumer, connection và kết thúc process.

Không ACK message trước khi dữ liệu nghiệp vụ được ghi bền vững nếu hệ thống yêu cầu xử lý ít nhất một lần. Nếu process bị dừng sau ACK nhưng trước khi commit, message có thể mất khỏi queue mà công việc chưa hoàn tất. Ngược lại, nếu commit xong nhưng chưa ACK, message có thể được gửi lại; consumer cần idempotent.

Với worker dùng lease, thời gian drain phải tính tới lease expiration và cơ chế gia hạn. Nếu ứng dụng cần nhiều thời gian hơn grace period, nên checkpoint hoặc chia công việc thành đơn vị nhỏ.

## 10. Thiết kế readiness trong giai đoạn drain

Readiness phản ánh việc Pod có nên nhận traffic mới hay không. Khi ứng dụng bắt đầu drain, readiness endpoint nên chuyển sang thất bại hoặc trạng thái chưa sẵn sàng. Việc này giúp EndpointSlice đánh dấu endpoint không Ready và dataplane giảm chọn Pod cho traffic thông thường.

Ví dụ readiness endpoint đọc trạng thái nội bộ:

~~~text
if process_is_starting:
    return NOT_READY

if process_is_draining:
    return NOT_READY

if required_dependencies_are_unavailable:
    return NOT_READY

return READY
~~~

Đây là logic minh họa; endpoint thật cần phản hồi nhanh và không thực hiện công việc nặng. Trạng thái draining nên được đặt một lần theo cơ chế thread-safe và không tự chuyển Ready trở lại trong quá trình kết thúc.

Readiness không đóng các connection đang tồn tại. Client có thể giữ keep-alive connection tới Pod ngay cả khi endpoint đã bị loại khỏi danh sách backend mới. Vì vậy, server vẫn cần logic từ chối request mới hoặc đóng connection theo giao thức trong khi hoàn tất request đang chạy.

Không dùng liveness để đánh dấu draining. Liveness thất bại sẽ dẫn tới restart, trong khi mục tiêu là cho process hoàn tất công việc và thoát có trật tự.

## 11. Ví dụ Deployment có preStop và grace period

Ví dụ dưới đây giả định ứng dụng có endpoint /internal/drain, readiness endpoint /health/ready và signal handler xử lý SIGTERM:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: commerce
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: example/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
~~~

Khi Pod bị kết thúc, preStop gọi endpoint drain. Ứng dụng đặt trạng thái draining, readiness chuyển NotReady và server ngừng nhận công việc mới theo thiết kế. Hook có thể chờ trong giới hạn cho phép để các request hiện tại hoàn tất. Sau đó kubelet gửi SIGTERM; signal handler hoàn tất shutdown nếu còn công việc hoặc đóng các tài nguyên còn lại.

Ví dụ không khai báo thời gian sleep cố định vì ứng dụng có thể tự theo dõi số request đang chạy và quyết định khi nào drain hoàn tất. Nếu cần chờ propagation của proxy, có thể thêm một khoảng đệm ngắn, đo được và nằm trong 60 giây tổng grace period.

maxUnavailable: 0 giúp Deployment duy trì số replica available trong rollout bằng cách tạo Pod mới trước khi giảm Pod cũ, nếu cluster có đủ tài nguyên cho surge. Điều này không thay thế graceful shutdown; khi Pod cũ kết thúc, ứng dụng vẫn phải xử lý request đang chạy.

## 12. Sidecar proxy và thứ tự kết thúc container

Một Pod có thể chứa ứng dụng cùng sidecar như service mesh proxy, log collector hoặc agent. Khi Pod kết thúc, ứng dụng và sidecar cần phối hợp để tránh proxy đóng kết nối trước khi ứng dụng hoàn tất request.

Với sidecar proxy:

- Proxy cần ngừng nhận connection mới hoặc cập nhật trạng thái endpoint theo cơ chế của mesh.
- Ứng dụng cần hoàn tất request đang xử lý trước khi proxy đóng connection.
- Thời gian drain của proxy và ứng dụng cần tương thích với termination grace period.
- Nếu sidecar kết thúc quá sớm, request đang chạy qua proxy có thể bị ngắt dù ứng dụng vẫn còn sống.

Kubernetes hỗ trợ native sidecar container thông qua init container có restartPolicy: Always trong các phiên bản hỗ trợ. Với mô hình này, kubelet có thể áp dụng thứ tự shutdown phù hợp để sidecar kết thúc sau các container ứng dụng chính. Hành vi phụ thuộc phiên bản cluster và cách khai báo; sidecar được triển khai theo mẫu cũ như container thông thường không nên mặc định có thứ tự kết thúc mong muốn.

Hãy kiểm tra tài liệu của service mesh hoặc sidecar đang dùng. Một số hệ thống có annotation hoặc endpoint riêng để điều khiển proxy drain; các cơ chế đó không phải trường Kubernetes chuẩn dùng chung cho mọi implementation.

## 13. Rolling update và ngân sách gián đoạn

Trong Deployment RollingUpdate, controller tạo Pod mới và giảm Pod cũ theo maxSurge và maxUnavailable. Khi Pod cũ bị kết thúc, graceful shutdown giúp giảm lỗi trong lúc request chuyển sang replica mới.

| Trường | Tác động |
|---|---|
| maxSurge | Số Pod bổ sung tối đa trong rollout; tạo thêm capacity nhưng có thể tăng tải khởi động |
| maxUnavailable | Số Pod tối đa không available trong rollout; giá trị thấp giúp duy trì capacity |
| minReadySeconds | Thời gian Pod cần giữ Ready trước khi được tính là Available |
| terminationGracePeriodSeconds | Thời gian dành cho mỗi Pod kết thúc có trật tự |
| progressDeadlineSeconds | Thời gian Deployment chờ rollout tiến triển; hết hạn sẽ đánh dấu rollout không tiến triển, không tự động rollback |

PodDisruptionBudget (PDB) giúp giới hạn voluntary disruptions như eviction khi drain node. PDB không thay thế readiness, connection draining hoặc SIGTERM handling; nó cũng không ngăn gián đoạn do node failure hoặc lỗi ứng dụng.

Khi rollout, cần tính tổng thời gian cập nhật và kết thúc. Nếu mỗi Pod cần 45 giây drain và rollout thay nhiều Pod tuần tự, tiến trình có thể kéo dài. Cần chọn progressDeadlineSeconds phù hợp và theo dõi kubectl rollout status.

## 14. Những giới hạn và tình huống không thể graceful shutdown

Graceful shutdown chỉ có thể hoạt động nếu tiến trình còn cơ hội thực thi. Một số trường hợp có thể bỏ qua hoặc rút ngắn quá trình:

- Node bị mất điện, kernel crash hoặc bị reset cưỡng bức.
- Tiến trình bị SIGKILL từ hệ điều hành hoặc runtime.
- Hết termination grace period trước khi ứng dụng drain xong.
- Người vận hành xóa Pod với grace period bằng 0 hoặc force deletion.
- Ứng dụng không nhận SIGTERM do entrypoint/process wrapper.
- preStop hook lỗi hoặc chờ vô hạn.
- Sidecar/proxy đóng connection trước khi ứng dụng hoàn tất.

Force deletion chỉ xóa đối tượng Pod khỏi API theo cách cưỡng bức; nó không chứng minh process trên node đã dừng. Nếu node vẫn hoạt động nhưng mất liên lạc với control plane, tiến trình cũ có thể tiếp tục chạy. Với workload có ghi dữ liệu hoặc giữ lock, cần có cơ chế fencing và bảo vệ đồng thời ở tầng ứng dụng/storage.

Không dùng force deletion như cách xử lý thường ngày cho Pod Terminating lâu. Trước hết kiểm tra kubelet, runtime, hook, volume teardown và trạng thái node.

## 15. Chẩn đoán request bị ngắt khi rollout hoặc scale-down

Bắt đầu bằng cách quan sát Deployment, Pod, endpoint và log ứng dụng:

~~~bash
# Theo dõi rollout
kubectl rollout status deployment/checkout -n commerce
kubectl describe deployment checkout -n commerce

# Xem Pod, node và thời điểm tạo
kubectl get pods -n commerce -l app=checkout -o wide

# Xem trạng thái và sự kiện của Pod đang Terminating
kubectl describe pod <pod-name> -n commerce

# Xem EndpointSlice conditions
kubectl get endpointslices -n commerce -o yaml

# Xem log ứng dụng trước và trong shutdown
kubectl logs <pod-name> -n commerce -c app --since=10m
kubectl logs <pod-name> -n commerce -c app --previous

# Xem sự kiện của namespace
kubectl get events -n commerce --sort-by=.lastTimestamp
~~~

Các dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Request mới vẫn tới Pod Terminating | Endpoint/dataplane chưa cập nhật hoặc client giữ connection | EndpointSlice, ingress/LB logs, keep-alive và drain state |
| Request đang chạy bị reset | Server đóng socket sớm, grace period ngắn hoặc SIGKILL | App shutdown logs, in-flight count, timeout và termination grace |
| Pod Terminating lâu | preStop chờ, ứng dụng drain vô hạn hoặc process không thoát | Hook, SIGTERM handler, active request và kubelet events |
| Pod mới Ready chậm, rollout kéo dài | Startup/readiness chưa đạt hoặc thiếu tài nguyên | Probe, logs, events, requests và surge capacity |
| Một số request lỗi đúng lúc rollout | Client retry thiếu kiểm soát hoặc endpoint propagation có độ trễ | Correlate request ID, Pod termination time và proxy logs |
| Worker xử lý message trùng | Message đã commit nhưng chưa ACK trước khi dừng | Idempotency, ACK ordering, lease và checkpoint |
| Container dừng ngay dù có grace period | Entrypoint không chuyển signal hoặc ứng dụng thoát đột ngột | PID 1, shell script, process supervisor và exit code |
| Sidecar kết thúc trước ứng dụng | Cơ chế shutdown sidecar không được phối hợp | Sidecar logs, service mesh drain config và container ordering |

Không nên chỉ tăng terminationGracePeriodSeconds khi chưa biết request nào bị ngắt và ở bước nào. Hãy đo thời gian từ lúc Pod nhận deletionTimestamp tới khi endpoint ngừng được chọn, thời điểm SIGTERM, thời điểm request cuối hoàn tất và thời điểm process thoát.

## 16. Thiết kế client để chịu được thay đổi endpoint

Ngay cả khi Pod drain tốt, client vẫn có thể gặp lỗi mạng trong lúc kết nối chuyển backend. Client nên:

- Đặt timeout kết nối và timeout tổng cho request.
- Retry lỗi tạm thời với exponential backoff và jitter.
- Không retry vô hạn hoặc đồng loạt khi toàn bộ backend đang quá tải.
- Dùng idempotency key cho thao tác ghi có thể được gửi lại.
- Hỗ trợ reconnect đối với WebSocket, gRPC stream hoặc kết nối dài.
- Phân biệt lỗi có thể retry với lỗi nghiệp vụ không thể retry.

Nếu client gọi Service DNS, DNS chỉ giúp tìm địa chỉ Service; kết nối đã mở không tự chuyển sang Pod khác khi endpoint cũ kết thúc. Retry thường tạo một kết nối mới, để dataplane chọn endpoint khác nếu còn backend phù hợp.

## 17. Chỉ số cần theo dõi khi shutdown

Để biết drain có hiệu quả, nên quan sát:

- Số request đang chạy trên từng Pod.
- Số kết nối TCP/HTTP/2/WebSocket đang mở.
- Thời gian từ khi nhận SIGTERM tới khi process thoát.
- Thời gian chạy preStop và tỷ lệ hook thất bại.
- Số request bị reset, timeout hoặc retry trong rollout.
- Số endpoint Ready, serving và terminating.
- Số message đang xử lý, số ACK/NACK và số message được giao lại.
- Số lần container kết thúc do SIGKILL hoặc vượt grace period.
- Thời gian rollout và số replica Available.

Log shutdown nên có các mốc rõ ràng như drain_started, listener_closed, inflight_zero, connections_closed và shutdown_complete. Không ghi payload request, token hoặc dữ liệu nhạy cảm vào log chỉ để chẩn đoán shutdown.

## 18. Tự kiểm tra mức độ hiểu

1. Kubelet chạy preStop trước hay sau khi gửi SIGTERM? **preStop được chạy trước; thời gian hook nằm trong termination grace period.**
2. Pod bị đánh dấu Terminating có nghĩa mọi proxy đã ngừng gửi traffic ngay lập tức không? **Không.** EndpointSlice và dataplane cập nhật bất đồng bộ; client cũng có thể giữ kết nối đã mở.
3. Readiness=false có đóng các connection đang tồn tại không? **Không.** Ứng dụng vẫn cần logic drain theo giao thức.
4. Vì sao phải xử lý SIGTERM ở tiến trình chính? **Để ứng dụng có thể ngừng nhận việc mới, hoàn tất công việc đang chạy và đóng tài nguyên trước khi bị buộc dừng.**
5. Vì sao shell entrypoint nên dùng exec? **Để tiến trình ứng dụng thay thế shell và nhận tín hiệu kết thúc trực tiếp hơn.**
6. Worker queue nên ACK message vào thời điểm nào? **Sau khi công việc và dữ liệu cần bảo toàn đã được ghi bền vững; nếu chưa hoàn tất, cần cơ chế giao lại hoặc checkpoint.**
7. PDB có thay thế graceful shutdown không? **Không.** PDB giới hạn voluntary disruption; ứng dụng vẫn phải drain request và xử lý SIGTERM.
8. Điều gì xảy ra nếu grace period hết khi request vẫn chạy? **Container có thể bị buộc kết thúc, khiến request bị ngắt; cần đặt timeout và drain budget phù hợp.**

Thiết kế kết thúc êm cần phối hợp endpoint readiness, EndpointSlice, dataplane và logic shutdown của ứng dụng. Kubernetes tạo thời gian để preStop và SIGTERM được xử lý, nhưng ứng dụng phải tự ngừng nhận việc mới, drain request hoặc message đang chạy và kết thúc trước khi grace period hết. Với HTTP, gRPC, WebSocket và queue worker, cách drain khác nhau; tất cả đều cần timeout, quan sát và khả năng xử lý retry an toàn. Kết hợp các cơ chế này với rollout strategy giúp cập nhật workload mà giảm nguy cơ ngắt request và mất công việc đang xử lý.
