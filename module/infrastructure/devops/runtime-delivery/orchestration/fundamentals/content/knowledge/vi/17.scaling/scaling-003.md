# Phân biệt số bản sao mong muốn, đã được tạo và sẵn sàng

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, scaling không chỉ là tăng hoặc giảm số Pod. Người vận hành cần đọc đúng ba trạng thái: số bản sao mong muốn trong cấu hình, số Pod mà controller hiện đang duy trì và số Pod thực sự sẵn sàng phục vụ. Ba con số này thường khác nhau trong lúc scale, rollout, khởi động ứng dụng hoặc xử lý sự cố.

Với Deployment, số mong muốn được khai báo ở spec.replicas. Trạng thái controller báo lại gồm status.replicas, status.readyReplicas, status.availableReplicas và status.updatedReplicas. Mỗi trường trả lời một câu hỏi khác nhau. Nếu chỉ nhìn số Pod đang tồn tại hoặc chỉ nhìn số replica trong manifest, người vận hành có thể kết luận sai rằng dịch vụ đã đủ capacity.

## 1. Ba trạng thái cần phân biệt

- **Desired replicas (mong muốn):** số Pod mà người dùng hoặc autoscaler yêu cầu workload duy trì. Với Deployment, giá trị nằm trong spec.replicas.
- **Current/created replicas (đã được tạo và đang được controller quản lý):** số Pod hiện tại thuộc workload theo trạng thái controller. Với Deployment, status.replicas đếm các Pod không ở trạng thái terminating được Deployment nhắm tới.
- **Ready replicas (sẵn sàng):** số Pod có điều kiện Ready là True. Pod Ready có thể nhận loại traffic thông thường mà Service chọn nó phục vụ, tùy cấu hình endpoint và routing.

Deployment còn có availableReplicas: số Pod đã Ready liên tục ít nhất bằng minReadySeconds. Vì vậy, availableReplicas có thể thấp hơn readyReplicas trong khoảng thời gian Pod vừa chuyển sang Ready.

| Trạng thái | Trường Deployment | Câu hỏi được trả lời |
|---|---|---|
| Mong muốn | spec.replicas | Tôi yêu cầu bao nhiêu replica? |
| Đã tạo/hiện tại | status.replicas | Controller hiện có bao nhiêu Pod không terminating thuộc Deployment? |
| Sẵn sàng | status.readyReplicas | Có bao nhiêu Pod đang có condition Ready=True? |
| Sẵn sàng đủ thời gian | status.availableReplicas | Có bao nhiêu Pod đã Ready liên tục ít nhất minReadySeconds? |
| Theo phiên bản mới | status.updatedReplicas | Có bao nhiêu Pod thuộc ReplicaSet của template mới nhất? |

Ví dụ, cấu hình yêu cầu ba replica nhưng chỉ có hai Pod Ready. Điều đó có nghĩa controller chưa đạt đủ capacity sẵn sàng, dù có thể đã tạo đủ ba Pod. Pod còn lại có thể đang Pending, ContainerCreating, khởi động, chưa qua readiness probe hoặc gặp lỗi.

## 2. Desired state và controller reconciliation

Kubernetes dùng mô hình khai báo. Người dùng đặt trạng thái mong muốn; controller quan sát trạng thái thực tế và liên tục thực hiện hành động để đưa hai trạng thái gần nhau hơn.

Với Deployment, chuỗi quản lý thường là:

1. Người dùng tạo hoặc cập nhật Deployment với số replica mong muốn.
2. Deployment controller tạo hoặc cập nhật ReplicaSet phù hợp với Pod template.
3. ReplicaSet controller tạo hoặc xóa Pod để tiến gần số replica được yêu cầu.
4. Scheduler gán Pod chưa có node vào node phù hợp.
5. Kubelet và container runtime tạo sandbox, container và mount volume.
6. Startup/readiness probe và điều kiện Pod xác định khi nào Pod sẵn sàng.
7. Deployment controller cập nhật status để phản ánh tiến độ.

Controller reconciliation là quá trình lặp liên tục, không phải một lệnh chạy đúng một lần. Khi Pod bị xóa, ReplicaSet có thể tạo Pod thay thế. Khi desired replicas tăng, controller tạo thêm Pod. Khi desired replicas giảm, controller giảm số Pod theo chính sách của workload.

~~~~mermaid
flowchart TD
    A[spec.replicas: desired count] --> B[Deployment controller]
    B --> C[ReplicaSet]
    C --> D[Pod objects]
    D --> E[Scheduler và kubelet]
    E --> F[Container khởi động]
    F --> G[Startup và readiness checks]
    G --> H[Pod Ready]
    H --> I[Deployment status được cập nhật]
    I --> J{Current/Ready đã đạt mục tiêu?}
    J -->|Chưa| B
    J -->|Rồi| K[Trạng thái hội tụ]
~~~~

Desired replicas là yêu cầu; status là quan sát của controller tại thời điểm cập nhật gần nhất. Do controller, API, scheduler và kubelet hoạt động bất đồng bộ, các trường status không đổi đồng thời ngay khi spec được cập nhật.

## 3. Đọc một Deployment manifest

Ví dụ Deployment yêu cầu ba replica:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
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
          image: ghcr.io/example/catalog-api:2.0.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          resources:
            requests:
              cpu: 300m
              memory: 384Mi
~~~~

spec.replicas bằng 3 yêu cầu controller duy trì ba Pod. Nó không khẳng định ba Pod đã được tạo, đã khởi động hoặc đã sẵn sàng. readinessProbe giúp Kubernetes biết khi nào ứng dụng có thể nhận traffic; resource requests giúp scheduler đánh giá node có đủ tài nguyên để đặt Pod.

Nếu manifest không khai báo spec.replicas, API hoặc controller có thể áp dụng giá trị mặc định tùy loại tài nguyên và cách tạo. Với tài liệu vận hành, nên khai báo rõ replica count hoặc xác định HPA/GitOps controller nào chịu trách nhiệm đặt giá trị đó.

## 4. status.replicas: số Pod hiện tại không terminating

Trong Deployment status, replicas là số Pod không terminating được Deployment nhắm tới. Con số này phản ánh trạng thái hiện tại mà controller quan sát; nó không có nghĩa mọi Pod đã chạy container thành công.

Ví dụ status.replicas có thể bằng ba trong khi:

- Một Pod Ready.
- Một Pod đang chạy nhưng readiness probe thất bại.
- Một Pod đang Pending vì thiếu CPU hoặc node không thỏa affinity.

Khi đó, controller đã có ba Pod object phù hợp nhưng chỉ một Pod sẵn sàng. Nếu chỉ nhìn status.replicas, người vận hành có thể đánh giá quá cao capacity thực tế.

Pod đang Terminating có thể vẫn xuất hiện trong kubectl get pods trong thời gian grace period, preStop hook hoặc tháo volume. Vì vậy, số dòng Pod nhìn thấy trên terminal có thể khác status.replicas. Khi điều tra scale-down, cần phân biệt Pod không terminating với Pod đang kết thúc.

## 5. readyReplicas: số Pod có condition Ready

readyReplicas đếm số Pod mục tiêu có condition Ready=True. Pod chỉ được coi là Ready khi các container cần thiết sẵn sàng và các readiness gate được cấu hình cũng thỏa mãn.

Pod có phase Running chưa chắc Ready. Ví dụ:

- Container đang chạy nhưng readiness probe trả 503.
- Sidecar proxy chưa sẵn sàng.
- Ứng dụng chưa hoàn tất initialization.
- Pod readiness gate do một controller bên ngoài cung cấp chưa thành công.

Ready cũng không phải lời bảo đảm tuyệt đối rằng mọi request nghiệp vụ sẽ thành công. Endpoint có thể trả 200 dù một tính năng phụ bị lỗi; dependency có thể hỏng ngay sau lần probe; hoặc traffic từ ngoài cluster có thể gặp lỗi DNS/Gateway. Readiness là tín hiệu điều khiển routing ở cấp Pod, cần kết hợp SLI, metrics và synthetic monitoring.

## 6. availableReplicas và minReadySeconds

Deployment có thể cấu hình minReadySeconds để yêu cầu Pod mới duy trì trạng thái Ready liên tục trong một khoảng thời gian trước khi được tính là Available.

~~~~yaml
spec:
  replicas: 3
  minReadySeconds: 20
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
          image: ghcr.io/example/catalog-api:2.0.0
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
~~~~

Nếu Pod vừa chuyển Ready cách đây năm giây, readyReplicas có thể đã tăng nhưng availableReplicas chưa tăng vì chưa đủ 20 giây. Nếu Pod mất Ready trong thời gian này, bộ đếm thời gian sẵn sàng bị ảnh hưởng và Pod chưa được xem là Available.

availableReplicas hữu ích khi đánh giá tiến độ rollout và độ ổn định ban đầu. minReadySeconds không thay thế readiness probe: readiness xác định Pod có thể nhận traffic, còn minReadySeconds yêu cầu trạng thái đó tồn tại đủ lâu trước khi tính Available.

## 7. updatedReplicas: phân biệt Pod phiên bản mới và cũ

Trong rolling update, Deployment có thể đồng thời quản lý Pod từ ReplicaSet cũ và ReplicaSet mới. updatedReplicas cho biết số Pod thuộc phiên bản Pod template mới nhất.

Ví dụ, Deployment yêu cầu ba replica và đang cập nhật image:

- spec.replicas = 3: mục tiêu tổng số replica.
- status.replicas = 4: có thể tạm thời tồn tại bốn Pod không terminating do maxSurge.
- status.updatedReplicas = 1: một Pod thuộc template mới đã được tạo.
- status.readyReplicas = 3: ba Pod hiện Ready, có thể gồm Pod cũ và Pod mới.
- status.availableReplicas = 2: chỉ hai Pod đã duy trì Ready đủ minReadySeconds.

Đây là ví dụ minh họa một thời điểm rollout; các con số thực tế phụ thuộc tốc độ tạo Pod, readiness, surge và việc xóa ReplicaSet cũ.

Không nên kết luận rollout hoàn tất chỉ vì readyReplicas bằng desired replicas. Cần kiểm tra updatedReplicas đã đạt mục tiêu, old ReplicaSet đã scale về 0 và Deployment condition báo tiến độ hoàn tất.

## 8. Scale-up: từ desired tăng tới Ready

Khi desired replicas tăng từ ba lên năm, controller không thể lập tức tạo ra hai Pod Ready. Quá trình gồm nhiều bước:

1. spec.replicas được cập nhật thành năm, ví dụ từ kubectl scale hoặc HPA.
2. Deployment controller yêu cầu ReplicaSet tăng số Pod.
3. ReplicaSet tạo hai Pod object mới.
4. Scheduler chọn node đủ CPU, memory, topology và các ràng buộc khác.
5. Kubelet tải image, tạo sandbox, mount volume và khởi động container.
6. Startup probe chờ initialization; readiness probe xác nhận khả năng nhận traffic.
7. readyReplicas tăng khi Pod Ready; availableReplicas tăng sau minReadySeconds.

Trong thời gian này, desired có thể là năm, current là năm nhưng ready chỉ là ba hoặc bốn. Nếu scheduler không tìm được node phù hợp, Pod mới ở Pending và current/created không nhất thiết hội tụ theo cách người vận hành mong muốn.

~~~~mermaid
sequenceDiagram
    participant User as User/HPA
    participant DC as Deployment controller
    participant RS as ReplicaSet
    participant SCH as Scheduler
    participant KL as Kubelet
    User->>DC: spec.replicas = 5
    DC->>RS: Scale ReplicaSet
    RS->>RS: Tạo 2 Pod mới
    SCH->>SCH: Chọn node khả thi
    SCH->>KL: Bind Pod vào node
    KL->>KL: Tạo container và chạy probes
    KL-->>DC: Pod Ready condition
    DC-->>User: Cập nhật readyReplicas/availableReplicas
~~~~

Thời gian từ khi desired tăng tới khi Pod Ready phụ thuộc image pull, node capacity, startup, volume, dependency và probe. HPA có thể phát hiện tải tăng nhanh hơn tốc độ tạo Pod; vì vậy workload cần headroom để chịu burst trong thời gian scale-up.

## 9. Scale-down: desired giảm không làm Pod biến mất tức thì

Khi desired replicas giảm từ năm xuống ba, controller chọn Pod cần kết thúc và gửi yêu cầu xóa qua API. Pod chuyển sang Terminating, preStop hook có thể chạy, container nhận SIGTERM và có thời gian graceful shutdown theo terminationGracePeriodSeconds. Sau đó kubelet kết thúc container và tháo volume theo quy trình.

Trong quá trình scale-down:

- spec.replicas đã là ba.
- status.replicas dần giảm khi Pod không terminating còn lại hội tụ về ba.
- Pod Terminating vẫn có thể xuất hiện trong danh sách kubectl get pods.
- readyReplicas có thể giảm khi Pod bị đánh dấu không Ready hoặc kết thúc.
- EndpointSlice được cập nhật để ngừng đưa endpoint đó vào traffic thông thường; connection đang mở vẫn cần drain.

Ứng dụng cần xử lý SIGTERM, ngừng nhận công việc mới, hoàn tất request hoặc transaction đang chạy và đóng kết nối có kiểm soát. Nếu Pod bị kết thúc trước khi hoàn tất công việc, client/worker cần retry an toàn và xử lý idempotency.

## 10. Rolling update và maxSurge

Deployment RollingUpdate cho phép tạo Pod phiên bản mới trong khi Pod cũ vẫn tồn tại. Hai tham số quan trọng:

- maxSurge: số Pod bổ sung tối đa vượt desired replicas trong quá trình update.
- maxUnavailable: số Pod tối đa có thể không khả dụng trong quá trình update.

Ví dụ:

~~~~yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~~

Deployment có thể tạm thời tạo tối đa một Pod vượt mục tiêu bốn replica. Với maxUnavailable bằng 0, controller cố gắng giữ đủ bốn Pod Available trong quá trình update. Nếu không còn node capacity để chạy Pod surge, Pod mới có thể Pending và rollout chậm.

Trong rollout, status.replicas có thể lớn hơn spec.replicas do surge. updatedReplicas tăng khi Pod mới được tạo; readyReplicas và availableReplicas tăng theo trạng thái sức khỏe của Pod. Chỉ khi phiên bản mới đạt số lượng cần thiết và ReplicaSet cũ được thu hẹp thì rollout mới hoàn tất.

## 11. HPA điều khiển desired replicas

Horizontal Pod Autoscaler không trực tiếp tạo Pod. HPA tính số replica mong muốn từ metric rồi cập nhật scale subresource của workload. Deployment/ReplicaSet controller sau đó tạo hoặc xóa Pod để đạt con số mới.

~~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~~

Trong ví dụ, HPA duy trì desired replicas trong khoảng ba đến mười hai dựa trên CPU utilization. Khi tải tăng, HPA có thể yêu cầu tám replica; lúc đó spec.replicas của Deployment được cập nhật và controller bắt đầu tạo Pod. HPA status cũng có currentReplicas và desiredReplicas để thể hiện quan sát và quyết định của autoscaler.

HPA không bảo đảm tất cả Pod mới Ready. Nếu node thiếu capacity, resource quota hết, image lỗi hoặc readiness thất bại, desired có thể là tám trong khi readyReplicas chỉ là năm. Khi đó cần điều tra scheduling và startup, không chỉ tăng maxReplicas.

Khi HPA quản lý workload, không nên liên tục chạy kubectl scale hoặc để một manifest GitOps ghi đè spec.replicas theo cách xung đột. Cần xác định rõ HPA hay hệ thống khai báo nào là nguồn điều khiển replica count, và cấu hình quy trình deploy để tránh tranh chấp.

## 12. Desired, current và ready trong trạng thái HPA

HPA có trạng thái riêng:

- currentReplicas: số replica hiện tại mà HPA quan sát từ target.
- desiredReplicas: số replica HPA tính toán muốn có.
- conditions: trạng thái như AbleToScale, ScalingActive và ScalingLimited.

Đây không phải cùng một trường với Deployment status. HPA desiredReplicas là quyết định của autoscaler; Deployment spec.replicas là desired state được ghi trên workload; Deployment status.replicas/readyReplicas là quan sát từ controller Deployment. Các controller cập nhật bất đồng bộ, nên có thể tồn tại độ trễ giữa các giá trị.

Ví dụ, HPA đã tính desiredReplicas bằng tám nhưng Deployment spec.replicas vẫn tạm thời là sáu do cập nhật chưa tới API hoặc quan sát chưa đồng bộ. Sau khi scale subresource được cập nhật, Deployment controller mới tạo thêm Pod. Khi đọc trạng thái, hãy xem cả HPA và Deployment thay vì chỉ dựa trên một con số.

## 13. Resource quota và scheduling làm current/ready thấp hơn desired

Nếu desired replicas là tám nhưng namespace chỉ còn quota cho sáu Pod, ReplicaSet có thể không tạo đủ Pod và xuất hiện sự kiện FailedCreate. Nếu Pod object được tạo nhưng không có node phù hợp, Pod sẽ Pending với FailedScheduling.

Các nguyên nhân thường gặp:

- Insufficient CPU hoặc memory theo requests.
- Node taint không có toleration tương ứng.
- Node affinity, pod affinity/anti-affinity hoặc topology spread không thỏa.
- ResourceQuota hoặc LimitRange chặn tạo Pod hoặc cấp tài nguyên.
- PVC chưa bind, volume topology không phù hợp hoặc CSI attach/mount lỗi.
- Pod IP/ENI hoặc giới hạn số Pod trên node đã đạt ngưỡng.
- ImagePullBackOff, thiếu quyền registry hoặc secret image pull.

Vì vậy, desired cao hơn current có thể là vấn đề controller/API/quota; current cao hơn ready thường là vấn đề scheduling, startup, probe, dependency hoặc ứng dụng.

## 14. Pod Ready nhưng chưa chắc đã Available

Pod Ready=True có thể được tính vào readyReplicas. Với Deployment có minReadySeconds lớn hơn 0, Pod phải giữ Ready liên tục đủ khoảng thời gian đó mới được tính vào availableReplicas.

Ví dụ Deployment có:

- desired replicas = 4
- readyReplicas = 4
- minReadySeconds = 30
- availableReplicas = 2

Điều này có thể xảy ra khi hai Pod vừa chuyển Ready chưa đủ 30 giây, trong khi hai Pod còn lại đã Available. Đây là lý do không nên đọc READY và AVAILABLE như hai tên gọi đồng nghĩa.

Available phản ánh tiêu chí ổn định trong Deployment rollout; nó không đo trực tiếp latency hoặc thành công nghiệp vụ. Một Pod có thể Available theo probe nhưng vẫn xử lý chậm do database. SLO và application metrics vẫn cần được quan sát.

## 15. StatefulSet có thêm các bộ đếm revision

StatefulSet cũng có desired replicas và trạng thái thực tế, nhưng còn các trường phản ánh revision:

- replicas: số Pod được StatefulSet controller quản lý theo trạng thái hiện tại.
- readyReplicas: số Pod Ready.
- currentReplicas: số Pod thuộc current revision.
- updatedReplicas: số Pod thuộc update revision.
- currentRevision và updateRevision: định danh revision hiện hành và revision đích.

StatefulSet có thể tạo Pod theo thứ tự ordinal và giữ identity ổn định như database-0, database-1. Một Pod mới có thể dùng lại tên ordinal nhưng có UID mới. Việc Pod Ready không đồng nghĩa database đã đủ quorum hoặc có thể nhận write; readiness cần phản ánh đúng vai trò và trạng thái đồng bộ của ứng dụng.

Không nên tăng StatefulSet replicas tùy tiện nếu phần mềm database yêu cầu thay đổi membership hoặc replication topology. Bộ đếm replica của Kubernetes không thay thế trạng thái member/quorum do database quản lý.

## 16. Deployment conditions và observedGeneration

Deployment status có conditions giúp hiểu tiến độ:

- Progressing: Deployment đang tiến triển, ví dụ tạo ReplicaSet hoặc scale Pod.
- Available: Deployment có đủ số Pod Available theo tiêu chí của controller.
- ReplicaFailure: có lỗi khi tạo hoặc cập nhật replica, ví dụ quota hoặc admission từ chối.

spec.generation tăng khi spec thay đổi. status.observedGeneration cho biết controller đã quan sát generation nào. Nếu observedGeneration thấp hơn generation hiện tại, controller có thể chưa xử lý xong thay đổi mới.

Nếu rollout không tiến triển trong khoảng progressDeadlineSeconds, Deployment có thể báo condition Progressing=False với reason ProgressDeadlineExceeded. Điều này giúp phát hiện rollout bị kẹt; Deployment không tự động rollback chỉ vì deadline này bị vượt. Người vận hành cần kiểm tra nguyên nhân và quyết định rollback hoặc sửa cấu hình.

## 17. Dùng kubectl để xem các bộ đếm

Các lệnh sau giúp kiểm tra desired/current/ready/available và Pod thực tế:

~~~~bash
# Xem READY, UP-TO-DATE và AVAILABLE
kubectl get deployment catalog-api -n shop

# Xem toàn bộ status và conditions của Deployment
kubectl describe deployment catalog-api -n shop

# Xem các trường status chính xác
kubectl get deployment catalog-api -n shop -o yaml

# Xem ReplicaSet cũ và mới trong rollout
kubectl get replicasets -n shop -l app=catalog-api

# Xem Pod, node, IP và trạng thái
kubectl get pods -n shop -l app=catalog-api -o wide

# Xem HPA current/desired và conditions
kubectl get hpa catalog-api -n shop
kubectl describe hpa catalog-api -n shop

# Theo dõi rollout
kubectl rollout status deployment/catalog-api -n shop

# Xem lịch sử rollout
kubectl rollout history deployment/catalog-api -n shop

# Xem endpoint Service được công bố
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Xem events liên quan scheduling và tạo Pod
kubectl get events -n shop --sort-by=.lastTimestamp
~~~~

Output mặc định của kubectl get deployment thường có các cột READY, UP-TO-DATE và AVAILABLE. READY hiển thị số Pod Ready so với desired; UP-TO-DATE phản ánh Pod thuộc template mới nhất; AVAILABLE phản ánh Pod đã đủ điều kiện Available. Để biết số hiện tại và nguyên nhân lệch, dùng describe hoặc output YAML.

## 18. Diễn giải các tình huống thường gặp

| Desired | Current | Ready | Available | Cách hiểu ban đầu |
|---:|---:|---:|---:|---|
| 3 | 3 | 3 | 3 | Đã hội tụ và đủ điều kiện Available |
| 3 | 3 | 2 | 2 | Đã có ba Pod, một Pod chưa Ready |
| 3 | 2 | 2 | 2 | Controller mới duy trì được hai Pod; có thể đang tạo Pod thứ ba hoặc bị lỗi tạo |
| 5 | 3 | 3 | 3 | Đang scale-up hoặc không tạo/lập lịch được hai Pod còn thiếu |
| 3 | 4 | 3 | 2 | Có thể đang rollout với surge; một Pod mới chưa Ready hoặc chưa đủ minReadySeconds |
| 3 | 3 | 3 | 2 | Tất cả Ready nhưng một Pod chưa duy trì Ready đủ minReadySeconds |
| 3 | 3 | 1 | 1 | Nhiều Pod chưa Ready; cần kiểm tra startup, probes, dependency và node |

Bảng là các trạng thái minh họa, không phải quy tắc chẩn đoán duy nhất. Cùng một bộ số có thể xuất hiện vì nhiều nguyên nhân; cần đọc ReplicaSet, Pod conditions, Events và EndpointSlice để xác định.

## 19. Tình huống: scale-up nhưng Ready không tăng

Một HPA tăng desired replicas từ bốn lên tám do request rate tăng. Deployment spec.replicas chuyển thành tám, nhưng status.replicas chỉ lên sáu và readyReplicas vẫn là bốn.

Trình tự điều tra:

1. Kiểm tra HPA có ScalingLimited hoặc thiếu metric không.
2. Kiểm tra ReplicaSet desired/current và Events FailedCreate.
3. Nếu Pod chưa được tạo, kiểm tra ResourceQuota, admission và controller.
4. Nếu Pod Pending, xem FailedScheduling, requests, taints, affinity và node capacity.
5. Nếu Pod đã chạy nhưng chưa Ready, kiểm tra startup/readiness probe, log, dependency và thời gian initialization.
6. Khi Pod Ready, kiểm tra EndpointSlice và latency/error rate thực tế.

Không nên tiếp tục nâng maxReplicas khi node group, quota hoặc database đã đạt giới hạn. Scale thêm có thể làm tăng số Pod Pending hoặc làm dependency quá tải.

## 20. Tình huống: desired giảm nhưng Pod vẫn hiển thị

Một Deployment giảm từ sáu xuống ba replica. spec.replicas đã là ba, nhưng kubectl get pods vẫn hiển thị năm dòng trong một khoảng thời gian.

Có thể ba Pod đang tiếp tục chạy, còn hai Pod đã ở Terminating và thực hiện graceful shutdown. Pod terminating vẫn hiện trong API cho tới khi quá trình xóa hoàn tất. Controller có thể đã cập nhật status.replicas theo số Pod không terminating, trong khi danh sách Pod còn hiển thị đối tượng đang kết thúc.

Kiểm tra:

- Pod deletionTimestamp và trạng thái Terminating.
- preStop hook, SIGTERM handler và terminationGracePeriodSeconds.
- EndpointSlice conditions và connection drain.
- Volume detach hoặc finalizer làm chậm xóa Pod.
- ReplicaSet desired count và Deployment status.

Không force delete chỉ để làm số dòng Pod khớp với spec.replicas. Cần xác định lý do Pod chưa kết thúc và nguy cơ process cũ vẫn đang hoạt động.

## 21. Tình huống: rollout có current lớn hơn desired

Deployment yêu cầu bốn replica, maxSurge bằng một. Trong rollout, ReplicaSet mới có thể tạo thêm Pod trước khi ReplicaSet cũ giảm số lượng. Vì vậy current replicas có thể tạm thời là năm. Nếu Pod mới chưa Ready, readyReplicas có thể vẫn là bốn; availableReplicas cũng có thể thấp hơn do minReadySeconds.

Để xác nhận rollout:

- updatedReplicas có tăng theo phiên bản mới không?
- readyReplicas và availableReplicas có đủ theo strategy không?
- ReplicaSet cũ có giảm dần không?
- Deployment condition Progressing có tiến triển không?
- Pod mới có lỗi image, probe hoặc scheduling không?

Khi rollout hoàn tất, updatedReplicas thường bằng desired replicas, ReplicaSet cũ không còn Pod phục vụ và Deployment báo Available/Progressing theo điều kiện hoàn thành. Các Pod terminating có thể còn xuất hiện trong danh sách trong thời gian cleanup.

## 22. Không nhầm replica count với capacity phục vụ

Một Pod Ready không có nghĩa mọi request sẽ thành công. Capacity thực tế phụ thuộc:

- Throughput an toàn mỗi Pod ở latency/error rate mục tiêu.
- CPU/memory usage, CPU throttling và garbage collection.
- Số connection tới database, broker và API ngoài.
- Queue depth, concurrency và thời gian xử lý.
- Service/EndpointSlice, Gateway, NetworkPolicy và đường mạng.
- Sự phân bố Pod qua node/zone và số failure domain độc lập.

Ví dụ, bốn Pod Ready nhưng mỗi Pod chỉ xử lý an toàn 100 request/giây thì tổng capacity xấp xỉ 400 request/giây theo giả định tải phân bố đều. Nếu tải là 600 request/giây, Deployment có thể đủ Ready replicas theo spec nhưng vẫn thiếu capacity. Cần kết hợp sizing và autoscaling, không chỉ đọc trạng thái Ready.

## 23. Checklist đọc trạng thái workload

- Desired replicas được đặt ở spec.replicas hay do HPA quản lý?
- HPA currentReplicas/desiredReplicas có khớp với Deployment không?
- status.replicas đã hội tụ với desired chưa?
- readyReplicas có đủ để nhận traffic không?
- availableReplicas có thấp hơn readyReplicas do minReadySeconds không?
- updatedReplicas có phản ánh template mới trong rollout không?
- observedGeneration đã theo kịp spec.generation chưa?
- Pod Pending/NotReady/Terminating nào đang làm bộ đếm lệch?
- ReplicaSet cũ và mới có đang cùng tồn tại do rollout không?
- EndpointSlice có công bố đúng endpoint Ready không?
- Node capacity, quota, storage và dependency có giới hạn scale không?
- Metric nghiệp vụ có xác nhận dịch vụ đủ capacity và đạt SLO không?

## 24. Những điểm cần nắm vững

- spec.replicas là số bản sao mong muốn, không phải số Pod đã chạy hoặc sẵn sàng.
- Deployment status.replicas phản ánh số Pod không terminating được Deployment nhắm tới.
- readyReplicas đếm Pod có condition Ready=True; Pod Running không nhất thiết Ready.
- availableReplicas tính các Pod đã Ready liên tục ít nhất minReadySeconds.
- updatedReplicas cho biết số Pod thuộc template mới nhất; cần theo dõi trong rolling update.
- Scale-up cần controller, scheduler, kubelet, image, volume, startup và readiness; desired tăng không làm Ready tăng tức thì.
- Scale-down có thời gian Terminating, graceful shutdown và connection drain; Pod có thể còn hiển thị sau khi desired giảm.
- HPA tính desired replicas và cập nhật scale target; Deployment controller mới tạo hoặc xóa Pod.
- Quota, node capacity, affinity, storage topology và dependency có thể khiến current/ready thấp hơn desired.
- StatefulSet có revision và identity riêng; replica count của Kubernetes không thay thế quorum/membership của ứng dụng.
- Cần đọc conditions, Events, ReplicaSet, Pod và EndpointSlice để giải thích chênh lệch giữa các bộ đếm.

Khi phân biệt rõ số bản sao mong muốn, đã được tạo và sẵn sàng, người vận hành có thể biết scaling đang ở bước nào, xác định vì sao capacity chưa đạt mục tiêu và tránh kết luận sai từ một con số replica đơn lẻ.
