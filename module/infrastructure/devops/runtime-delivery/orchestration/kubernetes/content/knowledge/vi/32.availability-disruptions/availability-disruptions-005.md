# Phối hợp rollout, readiness, kết thúc êm và điều kiện đủ dung lượng

## 1. Vì sao bốn yếu tố phải được thiết kế cùng nhau?

Trong Kubernetes, Deployment theo đuổi **trạng thái mong muốn**: số bản sao, phiên bản image và chiến lược cập nhật. Nhưng một rollout được Kubernetes đánh dấu thành công chưa tự nó bảo đảm người dùng không gặp lỗi. Sự liên tục của dịch vụ phụ thuộc đồng thời vào bốn điều kiện:

1. **Rollout có thứ tự thay thế an toàn:** kiểm soát số Pod cũ được ngừng và số Pod mới được tạo thêm.
2. **Readiness phản ánh khả năng nhận lưu lượng thật:** Pod chỉ trở thành endpoint phục vụ sau khi ứng dụng đủ điều kiện.
3. **Kết thúc êm (graceful termination):** Pod cũ ngừng nhận công việc mới và hoàn tất hoặc chuyển giao công việc đang xử lý trong khoảng thời gian hữu hạn.
4. **Đủ dung lượng để thực hiện kế hoạch:** cluster còn CPU, bộ nhớ, địa chỉ IP, khả năng gắn volume và điều kiện scheduling cho Pod tăng thêm hoặc Pod thay thế.

Chỉ cần thiếu một điều kiện, rollout có thể bị treo, giảm số endpoint hữu dụng, trả lỗi 502/503, cắt kết nối đang xử lý hoặc không thể di chuyển Pod khi bảo trì node.

**Tình huống xuyên suốt:** một API đơn giản chạy 4 replicas sau Service. Nhóm muốn nâng phiên bản mà vẫn giữ cả 4 Pod sẵn sàng phục vụ. Khi đó cần chọn chiến lược tạo thêm một Pod, chờ nó thực sự sẵn sàng rồi mới giảm Pod cũ; đồng thời phải chừa tài nguyên để Pod thứ năm được schedule.

## 2. Những trạng thái dễ bị nhầm lẫn

| Khái niệm | Ý nghĩa vận hành | Điều không được suy diễn |
| --- | --- | --- |
| Pod **Running** | Pod đã được gán node và có container đang chạy. | Ứng dụng đã hoàn tất khởi tạo hoặc có thể nhận request. |
| Pod **Ready** | Điều kiện Ready của Pod thỏa mãn; Service thường chỉ đưa endpoint đủ điều kiện vào đường phục vụ thông thường. | Mọi dependency bên ngoài đều khỏe mãi mãi, hoặc không thể phát sinh lỗi. |
| Replica **available** của Deployment | Replica Ready liên tục ít nhất **minReadySeconds**; nếu bằng 0 thì không cần khoảng chờ bổ sung. | Endpoint vừa mới Ready đã đủ thời gian ổn định khi minReadySeconds lớn hơn 0. |
| **Liveness** | Tín hiệu để kubelet cân nhắc khởi động lại container bị kẹt/hỏng. | Tín hiệu kiểm soát routing. |
| **Startup** | Cho ứng dụng thời gian khởi động; khi probe này chưa thành công, kubelet chưa chạy liveness/readiness probe. | Thay thế logic readiness cho ứng dụng đã khởi động. |
| **PDB** | Giới hạn các eviction tự nguyện qua Eviction API, chẳng hạn khi drain node. | Chặn Deployment rolling update hoặc bảo vệ khỏi node hỏng đột ngột. |

Đặc biệt, **readinessProbe** kiểm soát thời điểm Pod được coi là có thể nhận lưu lượng. **minReadySeconds** là điều kiện *bổ sung* để Deployment coi replica là available và tiếp tục các bước rollout. Chúng giải quyết hai thời điểm khác nhau trong cùng một quá trình.

## 3. Đường đi của một rolling update

Với Deployment, chiến lược **RollingUpdate** dùng hai tham số:

- **maxSurge:** số Pod được phép tạo thêm so với số replicas mong muốn trong quá trình rollout; số phần trăm được làm tròn lên.
- **maxUnavailable:** số replicas được phép không available trong quá trình rollout; số phần trăm được làm tròn xuống.

Giả sử replicas = 4, maxSurge = 1, maxUnavailable = 0 và minReadySeconds = 10:

| Giai đoạn | Pod cũ available | Pod mới | Sự kiện quan trọng |
| --- | ---: | ---: | --- |
| Ban đầu | 4 | 0 | Service đang phục vụ qua các Pod cũ. |
| Tạo Pod mới | 4 | 1 đang khởi tạo | Scheduler phải tìm được chỗ cho Pod mới; image pull và startup có thể mất thời gian. |
| Pod mới Ready | 4 | 1 Ready | Service có thể gửi traffic đến Pod mới; Deployment chờ đủ minReadySeconds. |
| Pod mới available | 4 | 1 available | Controller có thể giảm một Pod cũ theo giới hạn maxUnavailable = 0. |
| Lặp lại | Giảm từng Pod cũ | Tăng dần Pod mới | Mỗi lần thay thế đều phụ thuộc readiness, thời gian ổn định và dung lượng. |
| Kết thúc | 0 | 4 available | Phiên bản mới chiếm đủ số replicas mong muốn. |

**Lưu ý:** số Pod còn ở trạng thái **Terminating** có thể tiếp tục tiêu thụ tài nguyên trong lúc Deployment tạo Pod mới. Vì thế, phép tính replicas + maxSurge hữu ích để dự trù Pod đang triển khai, nhưng **không phải trần tuyệt đối của số Pod đang chiếm CPU/bộ nhớ** tại mọi thời điểm.

Khi maxUnavailable = 0, rollout ưu tiên giữ đủ số replica available, nhưng không thể tự tạo dung lượng từ không khí: nếu Pod surge bị Pending, thay thế có thể đứng lại. Khi maxUnavailable > 0, rollout có thể diễn ra với ít endpoint hơn; chỉ chấp nhận điều đó nếu tải thực tế và mức dự phòng đáp ứng được.

## 4. Mẫu Deployment, Service và PodDisruptionBudget

Manifest bên dưới dùng cho một API minh họa có ba endpoint: **/live** (tiến trình còn hoạt động), **/ready** (ứng dụng sẵn sàng xử lý request), **/startup** (khởi tạo hoàn tất). Thay image, đường dẫn probe và requests theo ứng dụng thật trước khi dùng.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  revisionHistoryLimit: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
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
      terminationGracePeriodSeconds: 50
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: orders-api
~~~

**Cách các cấu hình phối hợp:**

- **startupProbe** cho ứng dụng tối đa khoảng 60 giây để bắt đầu phản hồi probe, tùy lịch thực thi và timeout thực tế. Nếu ứng dụng thường khởi động lâu hơn, phải đo và tăng ngưỡng thích hợp.
- **readinessProbe** chỉ nên trả HTTP 2xx–3xx khi instance có khả năng phục vụ. Dữ liệu khởi tạo, warm-up cache bắt buộc, kết nối phục vụ request hoặc đăng ký consumer cần hoàn tất theo hợp đồng của ứng dụng.
- **minReadySeconds: 10** giúp tránh việc controller coi một Pod chập chờn vừa Ready là đã available ngay.
- **maxSurge: 1, maxUnavailable: 0** yêu cầu có chỗ cho Pod thứ năm trong lần thay thế đầu; tại các bước kế tiếp cũng cần dung lượng cho Pod mới và Pod cũ đang thoát.
- **preStop** dành một khoảng đệm cho việc cập nhật tuyến traffic khi Pod bị xóa. Lệnh này yêu cầu image có **/bin/sh** và **sleep**; image distroless có thể không có và phải dùng cơ chế khác, chẳng hạn hook HTTP phù hợp.
- **terminationGracePeriodSeconds: 50** là ngân sách tổng cho quá trình dừng Pod, **bao gồm thời gian chạy preStop**. Với sleep 10 giây, ứng dụng còn khoảng 40 giây để phản ứng SIGTERM và hoàn tất request, chưa tính sai lệch thời gian thực thi.
- **PDB minAvailable: 3** cho phép tối đa một eviction tự nguyện khi cả bốn Pod được coi là healthy và không có điều kiện khác cản trở. PDB **không điều khiển** maxUnavailable của Deployment.

Liveness không nên phụ thuộc cứng vào tình trạng ngắn hạn của database hoặc một API khác: nếu dependency tạm lỗi mà kubelet liên tục restart mọi Pod, toàn dịch vụ có thể càng mất khả dụng. Readiness có thể kiểm tra dependency thiết yếu theo cách nhẹ, có timeout, cache trạng thái hợp lý và tránh gây bão kiểm tra.

## 5. Kết thúc êm phải xử lý cả đường truyền và công việc đang chạy

Khi xóa một Pod, Kubernetes bắt đầu quá trình chấm dứt có giới hạn thời gian. Thông tin endpoint cũng được cập nhật: trong EndpointSlice, endpoint của Pod đang terminating được đánh dấu **terminating** và **ready = false** cho đường phục vụ thông thường. Các thành phần như kube-proxy, ingress controller, load balancer và client có thể quan sát thay đổi ở những thời điểm khác nhau.

Một trình tự thực tế cần thiết kế như sau:

1. **Bắt đầu loại Pod khỏi đường phục vụ:** Kubernetes đánh dấu Pod terminating, cập nhật endpoint; controller mạng đồng bộ thay đổi theo cơ chế riêng.
2. **Chạy preStop nếu cấu hình:** dùng khoảng đệm có giới hạn để routing hội tụ. preStop và việc cập nhật endpoint không có bảo đảm thứ tự đồng bộ tuyệt đối.
3. **Ứng dụng nhận SIGTERM:** chuyển sang trạng thái draining; ngừng nhận công việc mới, hoàn tất request đang xử lý, đóng consumer/connection theo giao thức.
4. **Thoát có kiểm soát:** tiến trình trả mã thoát phù hợp trước khi hết grace period. Nếu chưa thoát, kubelet có thể gửi SIGKILL và request chưa xong có nguy cơ bị cắt.

Một **sleep trong preStop không tự tạo graceful shutdown**. Ứng dụng phải bắt SIGTERM, ngừng nhận việc mới và xử lý tài nguyên đang mở. Nếu framework có cơ chế graceful shutdown, cần cấu hình timeout của nó **nhỏ hơn phần thời gian grace còn lại**.

Các luồng xử lý cần xét riêng:

| Loại workload | Cần làm khi draining |
| --- | --- |
| HTTP request ngắn | Dừng nhận kết nối/request mới, hoàn tất request đang xử lý trong timeout; kiểm tra keep-alive của server và client. |
| HTTP streaming, WebSocket, gRPC | Báo đóng/GOAWAY khi giao thức hỗ trợ, đặt deadline; cân nhắc kết nối sống lâu hơn grace period. |
| Queue consumer/worker | Dừng lấy job mới, ack chỉ sau khi xử lý xong; cấu hình retry, visibility timeout và idempotency cho job chưa hoàn tất. |
| Tác vụ nền định kỳ | Dừng tạo tác vụ mới; lưu checkpoint hoặc dùng cơ chế leader election/lease nếu yêu cầu một người thực thi. |
| Stateful workload | Xử lý flush/replication/quorum và thứ tự thành viên; không áp máy móc chính sách của API stateless. |

**Ví dụ:** API có timeout request tối đa 25 giây, preStop đợi 10 giây, grace period 50 giây. Khi đó ước lượng còn khoảng 40 giây cho handler sau preStop, có biên cho đóng kết nối. Nếu request thực tế có thể mất 2 phút, cấu hình 50 giây không bảo đảm hoàn thành: cần giảm thời lượng request, cho phép resume/retry hoặc tăng grace period có kiểm chứng.

Một số ingress/load balancer có thời gian deregistration, connection draining hoặc idle timeout riêng. Phải đo thời gian hội tụ và phối hợp chúng với ứng dụng; không có một giá trị sleep mặc định an toàn cho mọi cluster. Khi scale down, node drain, rolling update hay xóa Pod thủ công, các giới hạn dừng vẫn phải được kiểm thử trên đường traffic thật.

## 6. Dung lượng thực tế quyết định rollout có chạy được không

Scheduler dựa chủ yếu vào **resource requests** và các ràng buộc scheduling, không dựa vào mức sử dụng CPU hiện tại của Pod. Đừng chỉ nhìn biểu đồ CPU “còn trống” rồi kết luận chắc chắn schedule được.

Với mẫu trên:

- **N = 4** replicas và **S = 1** surge: cần chỗ cho ít nhất **5 Pod** của workload ở thời điểm triển khai tương ứng.
- Mỗi Pod request **250m CPU** và **256Mi memory**: 5 Pod cần tổng request **1.25 CPU** và **1280Mi memory** (*chỉ riêng workload này*).
- Nếu HPA tăng mong muốn lên **8 replicas**, với maxSurge cố định là 1, kế hoạch có thể cần **9 Pod**, tương ứng **2.25 CPU** và **2304Mi memory** theo requests.
- Các Pod **Terminating** có thể còn chiếm tài nguyên ngoài số Pod mà kế hoạch surge dự tính. Cần dự trữ thêm biên cho điều này và các workload khác.

Đây là **tổng request cần được bố trí**, không phải công thức để suy ra số node từ CPU/memory danh nghĩa. Phải dùng **allocatable** còn lại trên từng node sau khi trừ workload đang chạy, DaemonSet, thành phần hệ thống và phần cần dành cho vận hành.

Những điều kiện khác khiến Pod Pending hoặc không thể phục vụ:

| Tín hiệu | Nguyên nhân có thể xảy ra | Điều cần kiểm tra |
| --- | --- | --- |
| **Pending: Insufficient cpu/memory** | Node không đủ tài nguyên schedulable theo requests. | Requests của Pod, node allocatable, quota, dư địa cho surge, khả năng scale node. |
| **Pending vì affinity/taint/topology** | Pod chỉ hợp lệ ở một nhóm node hoặc zone bị hạn chế. | nodeSelector, affinity, tolerations, topologySpreadConstraints, số node phù hợp. |
| **Pending vì volume** | PVC chưa bind, PV không thể gắn ở node/zone, giới hạn attach. | PVC/PV, StorageClass, topology zone, attach limits. |
| **ContainerCreating/ImagePullBackOff** | Pod đã có node nhưng chưa khởi tạo được container. | Registry, image tag, secret, pull policy, network, event của Pod. |
| **Running nhưng NotReady** | Probe thất bại, ứng dụng chưa warm-up hoặc thiếu dependency. | Pod conditions, endpoint probe, app logs, cấu hình đường dẫn/port, startup duration. |
| **Rollout đứng dù Pod mới Ready** | Chưa đủ minReadySeconds, controller đang chờ Pod cũ thoát hoặc điều kiện khác. | Deployment conditions, rollout status, Pod đang Terminating, events. |

**Capacity planning** cần tính cả các tình huống bảo trì: nếu đang dồn tối đa bốn Pod lên một node, một lần drain có thể cần node khác nhận số Pod thay thế. Mức dự phòng tối thiểu phụ thuộc mục tiêu chịu lỗi node/zone, thông lượng trên mỗi replica, requests và hạn chế scheduling. Với ứng dụng cần chịu lỗi một node, phân tán replicas bằng **topologySpreadConstraints** hoặc anti-affinity phù hợp, và kiểm tra tài nguyên thực tế sau khi mất node đó.

**Cluster Autoscaler** (hoặc hệ thống tự bổ sung node tương đương) có thể tạo thêm node cho Pod unschedulable nếu cấu hình cho phép. Tuy nhiên việc này có độ trễ, giới hạn node pool, quota hạ tầng và các ràng buộc topology; không nên giả định autoscaling sẽ bảo đảm rollout tức thì. **HPA** lại tăng/giảm số replicas theo metric, nên kế hoạch surge phải tính trên mức replicas có thể đạt được trong tải cao, không chỉ số replicas ở thời điểm yên tĩnh.

## 7. PDB hỗ trợ bảo trì, không thay thế chiến lược rollout

**PodDisruptionBudget** áp dụng cho eviction tự nguyện, thường gặp khi dùng **kubectl drain**. PDB không bảo vệ khỏi mọi tình huống mất node và không trực tiếp giới hạn tiến độ của **Deployment RollingUpdate**. Chính cấu hình **maxSurge**, **maxUnavailable**, readiness và số replicas điều khiển số replica có thể available trong quá trình update.

Ví dụ PDB **minAvailable: 3** ở workload 4 replicas:

- Khi 4 Pod healthy, một eviction tự nguyện có thể được cho phép.
- Khi còn 3 Pod healthy, eviction tiếp theo có thể bị chặn cho đến khi số healthy tăng lại.
- Nếu node drain cùng lúc ở nhiều node, PDB có thể khiến một số eviction phải chờ. Đây là hành vi cần dự tính, không phải lỗi của PDB.
- Nếu PDB đặt **minAvailable: 4**, việc drain có thể bị chặn lâu cho tới khi có đủ Pod thay thế và healthy; cần thiết kế cùng số replicas và capacity.

Khi bảo trì, dùng Eviction API thông qua thao tác drain chuẩn để tôn trọng PDB; tránh cưỡng bức xóa Pod chỉ vì eviction bị chặn, trừ khi đã phân tích tác động và có quyết định vận hành rõ ràng.

## 8. Triển khai và kiểm chứng theo một chu trình

Các lệnh sau giả định manifest ở tệp **orders-api.yaml** trong namespace hiện tại.

~~~bash
# Áp dụng manifest mẫu (sau khi đã thay image và probe thật)
kubectl apply -f orders-api.yaml

# Xác minh replica, trạng thái rollout, Service và PDB
kubectl get deployment orders-api
kubectl rollout status deployment/orders-api --timeout=5m
kubectl get pods -l app=orders-api -o wide
kubectl get service orders-api
kubectl get pdb orders-api-pdb

# Xem các endpoint và sự kiện điều phối
kubectl get endpointslices -l kubernetes.io/service-name=orders-api
kubectl describe deployment orders-api
kubectl get events --sort-by=.lastTimestamp

# Ví dụ thay phiên bản trong môi trường đã được phép cập nhật
kubectl set image deployment/orders-api api=registry.example.com/orders-api:1.2.1
kubectl rollout status deployment/orders-api --timeout=5m

# Nếu phát hiện hồi quy và quyết định rollback
kubectl rollout undo deployment/orders-api
~~~

Nếu rollout bị treo, điều tra theo thứ tự **Pod mới có schedule được không → container có khởi động không → readiness có đạt không → minReadySeconds có qua không → Pod cũ có thoát đúng hạn không**. Lệnh chẩn đoán bổ sung:

~~~bash
kubectl describe pod <ten-pod>
kubectl logs <ten-pod> -c api --previous
kubectl get deployment orders-api -o yaml
kubectl get pods -l app=orders-api -w
~~~

**progressDeadlineSeconds** giúp Deployment báo điều kiện **ProgressDeadlineExceeded** khi không tiến triển đúng hạn. Nó **không tự rollback** phiên bản lỗi. Người vận hành hoặc hệ thống triển khai phải quyết định tiếp tục, sửa nguyên nhân hoặc dùng **rollout undo**. Một lần **kubectl rollout status** hết timeout cũng chưa đủ để kết luận vì sao rollout đứng; cần xem conditions/events.

Để xác nhận không gián đoạn, vừa cập nhật vừa gửi lưu lượng thử giống thực tế và quan sát:

- Tỷ lệ 5xx, timeout, connection reset, latency p95/p99 và số request đang xử lý.
- Số endpoints Ready, Deployment available replicas, Pod Pending/Terminating và thời gian giữa từng bước.
- Log ứng dụng khi nhận SIGTERM, thời lượng drain thực tế, job bị xử lý lại, số kết nối bị cắt.
- Tính ổn định khi có một node bị drain **trong phạm vi PDB và dung lượng đã dự trù**; nên thử trên môi trường có khả năng mô phỏng tải và khôi phục.

Các thử nghiệm cần bao gồm **Pod mới khởi động chậm**, **readiness thất bại**, **surge không đủ chỗ**, **request dài hơn dự kiến** và **node drain cùng thời điểm tải cao**. Mỗi trường hợp nên có tiêu chí chấp nhận đo được, chẳng hạn ngưỡng 5xx, p99 và số endpoint phục vụ tối thiểu.

## 9. Quy tắc quyết định khi thiết kế

| Yêu cầu hoặc rủi ro | Cấu hình/cơ chế ưu tiên | Câu hỏi cần chứng minh |
| --- | --- | --- |
| Không giảm số replica available khi nâng cấp | maxUnavailable = 0, maxSurge > 0, readiness đúng, minReadySeconds có chủ đích. | Có đủ chỗ cho surge và Pod đang thoát không? |
| Không gửi traffic vào Pod chưa khởi tạo xong | startupProbe + readinessProbe phù hợp. | Readiness có tương ứng với xử lý request thật không? |
| Không cắt request khi Pod bị xóa | SIGTERM handler, preStop có chủ đích, grace period đủ, drain ở ingress/ứng dụng. | Request dài nhất, kết nối dài và job nền sẽ ra sao? |
| Bảo trì node có kiểm soát | PDB, replicas phân tán, dung lượng thay thế, dùng eviction chuẩn. | Nếu một node mất đi, các Pod thay thế có schedule và Ready được không? |
| Scale khi tải cao vẫn rollout được | Requests hợp lý, HPA/cluster autoscaling, capacity cho replicas tối đa + surge. | Node pool/quota/topology có chịu được đỉnh tải và thời gian cấp node không? |
| Phát hiện và xử lý bản phát hành lỗi | Theo dõi rollout, events, SLO, kế hoạch rollback. | Ai/cái gì ra quyết định rollback, và dữ liệu migration có tương thích không? |

**Ghi nhớ:** rollout an toàn là một chuỗi điều kiện có thể kiểm chứng: **có chỗ để tạo Pod mới → Pod mới thật sự Ready và ổn định → traffic chuyển được → Pod cũ kết thúc êm → dung lượng và mức dự phòng vẫn đáp ứng khi có gián đoạn**. Kubernetes điều phối trạng thái mong muốn, nhưng hợp đồng readiness, hành vi SIGTERM, thông lượng trên mỗi replica và ngân sách tài nguyên vẫn phải do người xây dựng hệ thống thiết kế và đo lường.
