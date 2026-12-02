# Điều tra rollout bị kẹt do thiếu dung lượng hoặc phiên bản mới không sẵn sàng

> **Chương:** Sự cố và chẩn đoán  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một rollout bị kẹt thường rơi vào hai nhóm nguyên nhân lớn. Nhóm thứ nhất là **không cấp phát được capacity cho phiên bản mới**: Pod ở Pending vì thiếu CPU/memory request, quota, node phù hợp, IP hoặc volume. Nhóm thứ hai là **phiên bản mới đã được tạo nhưng chưa sẵn sàng phục vụ**: image/config lỗi, container crash, startup kéo dài, readiness probe thất bại hoặc ứng dụng không tương thích dependency. Hai nhóm có thể xuất hiện cùng lúc và cần được phân biệt bằng trạng thái Deployment, ReplicaSet, Pod, scheduler events và log ứng dụng.

Trong Rolling Update, controller điều phối việc tăng ReplicaSet mới và giảm ReplicaSet cũ theo ngân sách maxSurge và maxUnavailable. Nếu Pod mới không schedule hoặc không đạt Available, controller có thể giữ lại Pod cũ và không thể tiến tới revision mới. Điều tra đúng giúp đội vận hành chọn giữa bổ sung capacity, sửa cấu hình/ứng dụng, điều chỉnh batch, pause rollout hoặc rollback có kiểm soát.

Sau bài học, người học có thể:

- Đọc trạng thái Deployment, ReplicaSet, Pod và rollout condition để tìm bước đang bị chặn.
- Phân biệt Pod Pending do scheduler với Pod đã chạy nhưng chưa Ready/Available.
- Tính tác động của maxSurge và maxUnavailable lên capacity trong rollout.
- Điều tra CPU/memory request, node allocatable, ResourceQuota, scheduling constraints, storage và Pod IP.
- Chẩn đoán image pull, ConfigMap/Secret, init container, startup/readiness/liveness probe và lỗi ứng dụng.
- Phân biệt lỗi readiness thật với probe cấu hình sai hoặc dependency không cần thiết.
- Hiểu vai trò của minReadySeconds và progressDeadlineSeconds.
- Xử lý rollout bị kẹt trên Kubernetes hoặc nhóm VM/cloud.
- Chọn pause, pre-scale, thay batch, roll-forward hoặc rollback dựa trên bằng chứng.
- Thực hành runbook và ghi nhận quyết định phục hồi có thể kiểm chứng.

## 1. Nhận diện rollout đang kẹt ở đâu

Không bắt đầu bằng việc restart hoặc xóa Pod. Trước hết, xác định Deployment đang chờ điều kiện nào và target mới đang ở trạng thái gì.

### 1.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Câu hỏi tiếp theo |
|---|---|---|
| Desired replicas | Số replica được yêu cầu trong spec | HPA/GitOps có đang thay đổi số này không? |
| Updated replicas | Replica thuộc Pod template mới | ReplicaSet mới đã được tạo và scale chưa? |
| Ready replicas | Pod có readiness condition True | Probe hoặc ứng dụng đang chặn Ready vì sao? |
| Available replicas | Pod Ready liên tục đủ minReadySeconds | Pod mới đã ổn định đủ lâu chưa? |
| Unavailable replicas | Replica chưa Available | Thiếu Pod, Pending, NotReady hay đang chờ ổn định? |
| Progressing condition | Deployment controller ghi nhận tiến độ | Condition/reason/message nói gì? |
| ProgressDeadlineExceeded | Không ghi nhận tiến triển trong thời hạn cấu hình | Pod nào hoặc ReplicaSet nào đang chặn rollout? |

Một Pod ở phase **Running** không đồng nghĩa Pod Ready. Pod Ready cũng chưa chắc đã Available nếu minReadySeconds chưa hết. Một Deployment có thể có đủ updatedReplicas nhưng chưa đủ availableReplicas.

### 1.2. Các trạng thái Pod thường gặp

| Pod state/reason | Dấu hiệu thường thấy | Hướng điều tra |
|---|---|---|
| **Pending** | Pod chưa được gán node hoặc chưa khởi tạo xong | Scheduler events, quota, node capacity, PVC, IP |
| **ContainerCreating** | Đã schedule nhưng container chưa chạy | Image pull, volume mount, CNI, secret/config |
| **ErrImagePull / ImagePullBackOff** | Không tải được image | Image name/digest, registry, pull secret, network |
| **CreateContainerConfigError** | Không dựng được container config | ConfigMap/Secret/key/env/volume reference |
| **Init:Error / Init:CrashLoopBackOff** | Init container thất bại | Init logs, dependency, migration/init script |
| **CrashLoopBackOff** | Container khởi động rồi thoát lặp lại | Current/previous logs, exit code, config, resource |
| **Running, Ready=False** | Process chạy nhưng không được coi là sẵn sàng | Readiness probe, readiness gate, app health |
| **Terminating kéo dài** | Pod cũ chưa kết thúc | preStop, SIGTERM, grace period, stuck node |

### 1.3. Bốn lệnh bắt đầu

~~~bash
kubectl get deployment <deployment-name> -n <namespace> -o wide
kubectl describe deployment <deployment-name> -n <namespace>
kubectl get rs -n <namespace> -l app=<app-label>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
~~~

Thay placeholder bằng tên Deployment, namespace và label thực tế. Dùng cùng một label selector để so sánh ReplicaSet cũ/mới và các Pod thuộc workload.

Sau đó xem rollout:

~~~bash
kubectl rollout status deployment/<deployment-name> -n <namespace> --timeout=30s
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Timeout 30 giây ở lệnh status chỉ giới hạn thời gian chờ của lệnh quan sát; nó không tự dừng hay rollback rollout.

## 2. Hiểu ngân sách RollingUpdate

Hai tham số quyết định controller có thể tạo thêm bao nhiêu Pod và cho phép thiếu bao nhiêu Pod Available trong quá trình thay phiên bản.

- **maxSurge:** số Pod vượt trên desired replicas mà rollout được phép tạo.
- **maxUnavailable:** số Pod tối đa có thể unavailable so với desired replicas do rollout.

Với desired replicas \(D\), surge hiệu dụng \(S\) và unavailable hiệu dụng \(U\), giới hạn lập kế hoạch cơ bản là:

\[
P_{peak}\approx D+S
\]

\[
A_{min}\approx D-U
\]

Khi dùng phần trăm:

- maxSurge được làm tròn **lên**.
- maxUnavailable được làm tròn **xuống**.

Nếu không khai báo hai trường này, RollingUpdate dùng mặc định 25% cho mỗi trường. Với workload nhỏ, maxUnavailable 25% có thể làm tròn xuống 0: ví dụ 3 replicas cho unavailable bằng 0, trong khi surge 25% được làm tròn lên 1. Khi đó rollout cần tạo Pod mới trước khi giảm Pod cũ; nếu Pod mới không schedule được, tiến độ sẽ chờ.

Ví dụ 10 replicas với maxSurge 25% và maxUnavailable 25%: \(S=3\), \(U=2\). Controller có thể dùng tối đa 3 Pod surge và rollout có thể cho phép Available giảm tới 8 theo ngân sách. Đây là giới hạn điều phối, không phải bảo đảm scheduler cấp phát được Pod.

### 2.1. Vì sao maxUnavailable bằng 0 có thể làm rollout chờ?

Với 10 replicas, maxSurge 2, maxUnavailable 0, controller cần tạo Pod mới và chờ chúng Available trước khi giảm Pod cũ theo ngân sách unavailable bằng 0. Nếu hai Pod mới Pending do thiếu capacity, Pod cũ phải tiếp tục được giữ để duy trì availability; rollout không có thêm chỗ tiến triển.

Đây là hành vi bảo vệ capacity. Tăng maxSurge chỉ làm tăng nhu cầu tài nguyên. Nếu cluster không có headroom, cần pre-scale, bổ sung node phù hợp hoặc cân nhắc batch khác sau khi đánh giá SLO.

### 2.2. Hai giá trị không thể cùng bằng 0

RollingUpdate cần ít nhất một trong hai ngân sách cho phép controller tiến triển. Không đặt đồng thời maxSurge bằng 0 và maxUnavailable bằng 0.

### 2.3. Pod Terminating và số Pod quan sát được

Pod cũ có thể vẫn tồn tại trong trạng thái Terminating trong lúc process drain. Tổng Pod object quan sát được có thể cao hơn \(D+S\), vì giới hạn surge không tính Pod Terminating như Pod active thông thường. Khi lập capacity, vẫn tính request/tài nguyên của container chưa thoát cho tới khi tài nguyên được giải phóng.

### 2.4. Ví dụ cấu hình

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 10
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.test/payments@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "1"
              memory: 1Gi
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
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
~~~

Thay image digest placeholder bằng digest đã xác minh. Cấu hình probe cần phản ánh hành vi thực của ứng dụng; không sao chép nguyên các threshold mẫu vào production.

## 3. Nhánh A: Pod mới Pending do thiếu capacity hoặc không schedule được

Nếu Pod mới Pending, kiểm tra lý do scheduler và admission trước khi sửa ứng dụng. Scheduler đặt Pod dựa trên requests và điều kiện placement, không chỉ dựa vào CPU usage đang thấy trên dashboard.

### 3.1. Kiểm tra Pod và scheduler events

~~~bash
kubectl describe pod <new-pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl get nodes
kubectl describe node <node-name>
~~~

Trong phần Events, tìm các thông báo như:

- Insufficient cpu hoặc Insufficient memory.
- Too many pods.
- Không thỏa node affinity/selector.
- Untolerated taint.
- Không thỏa pod affinity/anti-affinity hoặc topology spread.
- PVC chưa Bound hoặc volume không attach/mount được.
- ResourceQuota vượt giới hạn.

Đọc toàn bộ event liên quan Pod mới; một Pod có thể gặp nhiều ràng buộc liên tiếp.

### 3.2. Requests và node allocatable

Scheduler chủ yếu dựa trên resource requests. Node có CPU usage thấp vẫn có thể từ chối Pod nếu requests đã allocate gần hết allocatable.

Phân biệt:

- **Capacity:** tổng tài nguyên phần cứng/VM mà node báo cáo.
- **Allocatable:** tài nguyên Kubernetes cho phép workload sử dụng sau khi trừ phần dành cho hệ thống/kubelet.
- **Requested/allocated:** tổng requests đã được scheduler tính cho các Pod trên node.
- **Actual usage:** CPU/memory đang dùng tại thời điểm quan sát.

~~~bash
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -n <namespace>
~~~

kubectl top hữu ích để xem usage nhưng không thay thế phần Allocated resources trong kubectl describe node. So sánh requests của Pod mới với allocatable còn lại trên từng node phù hợp.

### 3.3. Tính request hiệu dụng của Pod

Khi lập kế hoạch, cộng requests của các container chạy đồng thời, xem xét request lớn nhất của init container theo quy tắc scheduler và cộng Pod overhead nếu có. Các phiên bản Kubernetes có thể xử lý restartable init sidecar theo semantics riêng; dùng tài liệu đúng phiên bản cluster để tính chính xác.

Ví dụ đơn giản với Pod có hai container chạy đồng thời:

- App container: 500m CPU, 768Mi memory.
- Sidecar: 100m CPU, 128Mi memory.

Request đồng thời tối thiểu của hai container là 600m CPU và 896Mi memory, trước khi tính init-container effective request và Pod overhead. Nếu chỉ nhìn app container, dự báo capacity sẽ thấp hơn thực tế.

Không giảm requests chỉ để Pod schedule được nếu chưa xác minh mức dùng thực tế và SLO. Request thấp hơn usage có thể làm node overcommit và gây eviction/throttling khi tải tăng.

### 3.4. ResourceQuota và LimitRange

Namespace quota có thể chặn Pod surge dù cluster còn node capacity.

~~~bash
kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>
kubectl get limitrange -n <namespace>
kubectl describe limitrange -n <namespace>
~~~

Kiểm tra quota cho:

- Tổng CPU/memory requests và limits.
- Số Pod.
- PVC/storage request.
- Các resource khác được namespace quản lý.

LimitRange có thể áp giá trị mặc định hoặc từ chối Pod nếu request/limit không hợp lệ. Sửa quota cần dựa trên capacity cluster và policy, không chỉ tăng quota để bỏ qua giới hạn node thực.

### 3.5. Node selector, affinity và taints

Pod có thể Pending dù cluster còn CPU/memory vì không node nào thỏa placement:

- nodeSelector trỏ tới label không còn tồn tại.
- Required node affinity không khớp node.
- Node có taint mà Pod không có toleration.
- Required pod anti-affinity không cho đặt gần Pod khác.
- Topology spread constraint không thể thỏa skew hoặc zone.
- Node pool cần thiết chưa có node hoặc đang ở giới hạn.

~~~bash
kubectl get nodes --show-labels
kubectl describe node <node-name>
kubectl get pods -n <namespace> -o wide
~~~

Không xóa affinity/toleration một cách tùy tiện. Các ràng buộc có thể đang bảo vệ zone redundancy, isolation hoặc license boundary. Xác minh ý nghĩa của constraint với kiến trúc workload trước khi thay đổi.

### 3.6. Pod limit và IP capacity

Node có giới hạn số Pod; CNI/IPAM cũng có thể hết địa chỉ. Một node còn CPU/memory nhưng đã đạt Pod limit hoặc không cấp được IP thì Pod mới vẫn không chạy.

Kiểm tra:

- Số Pod đang chạy trên từng node.
- CNI/IPAM events và subnet IP utilization.
- ENI/IP address limit theo instance type/cloud provider.
- Pod density và cấu hình max Pods per node.
- Node pool có thể scale thêm trong đúng subnet/zone không.

### 3.7. PVC, PV và volume attachment

Storage có thể chặn scheduling hoặc container startup:

- PVC chưa Bound.
- StorageClass/provisioner lỗi.
- PV topology không phù hợp zone/node.
- Volume attach limit của node đã đạt.
- Access mode không hỗ trợ cách nhiều Pod cùng mount.
- Filesystem mount hoặc permission lỗi.

~~~bash
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get pv
kubectl get storageclass
~~~

Không xóa PVC/PV hoặc detach volume để “thử lại” khi chưa xác minh dữ liệu và trạng thái writer. Với stateful workload, dùng runbook storage/controller tương ứng.

### 3.8. Image pull và admission không phải lúc nào cũng là capacity

Pod đã được schedule nhưng vẫn ở ContainerCreating hoặc ImagePullBackOff có thể bị nhầm là thiếu capacity. Kiểm tra image digest/name, registry reachability, imagePullSecrets, rate limit, admission webhook và policy. Scheduler đã chọn node không có nghĩa container đã khởi chạy thành công.

## 4. Nhánh B: Pod đã chạy nhưng phiên bản mới chưa Ready

Nếu Pod ở Running nhưng Ready=False, xem Pod conditions và probe events trước khi điều chỉnh rollout strategy. Ứng dụng có thể chưa khởi động xong, chưa nạp config, chưa kết nối dependency hoặc endpoint readiness đang trả lỗi.

### 4.1. Phân biệt ba probe

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet tiếp tục kiểm tra startup; liveness/readiness chưa được thực thi cho tới khi startup thành công |
| Readiness | Pod có thể nhận traffic ngay bây giờ không? | Pod bị đánh dấu NotReady và không được đưa vào Service endpoints thông thường |
| Liveness | Process có còn hoạt động theo tiêu chí phục hồi không? | Kubelet restart container sau số lần thất bại cấu hình |

Không dùng liveness để kiểm tra dependency chập chờn nếu kết quả là restart toàn bộ Pod. Một dependency tạm lỗi thường nên ảnh hưởng readiness hoặc request handling theo thiết kế, không nhất thiết khiến process restart.

### 4.2. Startup probe và ứng dụng khởi động chậm

Startup probe phù hợp với ứng dụng cần thời gian nạp model, warm cache hoặc khởi tạo runtime. Nếu không có startup probe, liveness probe có thể restart ứng dụng trước khi startup hoàn tất. Database migration nên được quản lý như bước triển khai có kiểm soát, tránh để mọi replica tự chạy migration đồng thời trong lúc khởi động.

Kiểm tra:

- Endpoint/path/port startup có đúng không.
- failureThreshold nhân periodSeconds có đủ thời gian startup thực tế không.
- Init container có hoàn tất không.
- Image pull và mount có kéo dài không.
- Startup có bị chặn bởi DNS, secret, certificate hoặc dependency không.

Không tăng threshold vô hạn để che giấu startup treo. So sánh với thời gian startup bình thường và log ứng dụng.

### 4.3. Readiness probe

Readiness nên phản ánh khả năng phục vụ request của Pod. Kiểm tra:

- Đúng scheme, host, path và port.
- Endpoint không yêu cầu authentication sai cấu hình.
- Ứng dụng bind đúng interface.
- Timeout đủ cho probe nhưng không quá dài.
- Response status và body đúng contract.
- Dependency nào thực sự bắt buộc để nhận traffic.

Readiness không nên phụ thuộc mọi dịch vụ tùy chọn theo cách khiến toàn bộ replica đồng loạt NotReady khi một dịch vụ phụ bị lỗi. Ngược lại, nếu database là dependency bắt buộc để xử lý request, readiness có thể cần phản ánh khả năng phục vụ khi database không khả dụng. Chọn theo semantics ứng dụng và tránh health check tạo tải lớn.

### 4.4. minReadySeconds

minReadySeconds yêu cầu Pod phải duy trì Ready liên tục trong một khoảng thời gian trước khi Deployment tính Pod là Available. Ví dụ Pod Ready nhưng cấu hình minReadySeconds 30 thì rollout cần đợi đủ 30 giây ổn định trước khi tính replica đó Available.

Nếu readiness chập chờn, bộ đếm ổn định có thể phải bắt đầu lại. Vì vậy rollout có thể chậm dù Pod đã từng chuyển sang Ready=True.

### 4.5. Kiểm tra trạng thái và events

~~~bash
kubectl get pod <new-pod-name> -n <namespace> -o yaml
kubectl describe pod <new-pod-name> -n <namespace>
kubectl logs <new-pod-name> -n <namespace> -c <container-name>
kubectl logs <new-pod-name> -n <namespace> -c <container-name> --previous
~~~

Lệnh --previous hữu ích khi container đã restart và cần xem log của lần chạy trước. Nếu Pod có init container, đọc log đúng container init.

## 5. Nhánh C: container crash hoặc ứng dụng không khởi động

### 5.1. CrashLoopBackOff

CrashLoopBackOff là trạng thái chờ với backoff giữa các lần restart; nó không tự mô tả nguyên nhân. Đọc exit code, termination reason và previous logs.

~~~bash
kubectl describe pod <new-pod-name> -n <namespace>
kubectl logs <new-pod-name> -n <namespace> --all-containers=true
kubectl logs <new-pod-name> -n <namespace> -c <container-name> --previous
~~~

Nguyên nhân thường gặp:

- Command/entrypoint sai hoặc binary không tồn tại.
- Environment variable/config sai.
- Secret/credential hết hạn hoặc thiếu key.
- Permission, filesystem hoặc certificate lỗi.
- Process bind sai port/interface.
- Schema/API dependency không tương thích.
- Memory limit quá thấp dẫn đến OOMKilled.
- Liveness probe cấu hình sai khiến container restart liên tục.

### 5.2. Image và artifact

Xác minh image reference và digest:

- Registry/repository có tồn tại không?
- Tag có bị thay đổi hoặc trỏ sang artifact khác không?
- Digest có đúng artifact đã được phê duyệt không?
- Node có network/credential để pull image không?
- Image architecture tương thích node không?
- Image có entrypoint và user/permission như mong đợi không?

Ưu tiên image digest bất biến. Tránh dùng tag mutable như latest cho release cần audit và rollback chính xác.

### 5.3. ConfigMap và Secret

Kiểm tra tên resource, namespace, key, volume mount và env reference. Một Pod có thể được tạo nhưng không start nếu tham chiếu Secret/ConfigMap không tồn tại hoặc thiếu key bắt buộc.

Không in secret value ra terminal, log hoặc ticket. Chỉ xác minh resource tồn tại, key name, version/rotation metadata và quyền truy cập theo quy trình an toàn.

### 5.4. Init container và migration

Init container có thể chặn application container khởi động. Đọc logs/events để xác định init đang chờ dependency, chạy migration hay thất bại vì permission/network. Nếu migration được đặt trong init container, xác minh cơ chế lock, idempotency và hành vi khi nhiều Pod cùng khởi tạo.

Nếu migration thay đổi schema, xác minh tính tương thích với phiên bản cũ còn đang phục vụ. Không chạy lại migration thủ công hoặc rollback schema chỉ vì rollout bị kẹt; migration phải có idempotency, lock và recovery plan.

### 5.5. Dependency và network

Ứng dụng có thể chạy nhưng không Ready do không kết nối được database, cache, broker, DNS hoặc external API. Kiểm tra từ chính Pod/network namespace nếu có quyền:

- DNS resolution và service discovery.
- NetworkPolicy, security group và route.
- TLS certificate, trust store và clock.
- Database authentication, connection pool và schema.
- Broker topic/ACL và consumer group.
- External API quota/rate limit.

Phân biệt dependency không khả dụng với ứng dụng xử lý lỗi dependency sai cách. Một ứng dụng nên có timeout, retry budget, circuit breaker và readiness behavior rõ ràng.

## 6. Điều tra Deployment condition và progress deadline

### 6.1. Progressing condition

Deployment controller cập nhật condition để báo tiến độ. Xem:

~~~bash
kubectl describe deployment <deployment-name> -n <namespace>
kubectl get deployment <deployment-name> -n <namespace> -o yaml
~~~

Đọc các trường:

- status.conditions[].type
- status.conditions[].status
- status.conditions[].reason
- status.conditions[].message
- status.observedGeneration
- status.updatedReplicas
- status.readyReplicas
- status.availableReplicas
- status.unavailableReplicas

observedGeneration giúp biết controller đã quan sát spec generation mới chưa. Nếu spec thay đổi liên tục do HPA, GitOps hoặc pipeline, so sánh desired state và generation tại thời điểm điều tra.

### 6.2. ProgressDeadlineExceeded

progressDeadlineSeconds quy định thời gian tối đa Deployment có thể không ghi nhận tiến triển trước khi đặt condition ProgressDeadlineExceeded. Đây là tín hiệu rollout không tiến triển đủ nhanh, không phải nguyên nhân gốc.

Kubernetes không tự rollback Deployment chỉ vì condition này. Controller tiếp tục reconciliation theo trạng thái hiện tại; người vận hành hoặc release automation phải quyết định pause, sửa nguyên nhân, rollback hoặc roll-forward.

Không chỉ tăng deadline để làm condition biến mất. Trước hết tìm Pod/ReplicaSet đang chặn tiến độ; tăng deadline chỉ hợp lý khi startup bình thường đã được đo và thời hạn cũ quá ngắn.

### 6.3. Rollout status và history

~~~bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get rs -n <namespace> -l app=<app-label> -o wide
~~~

Đối chiếu revision, image digest, Pod template và số replica ở từng ReplicaSet. Revision history giúp xác định phiên bản trước nhưng không tự chứng minh phiên bản đó tương thích với schema/config hiện tại.

## 7. Tương tác với HPA, PDB và autoscaler

### 7.1. HPA thay đổi desired replicas

HPA có thể tăng/giảm spec.replicas trong khi rollout. Khi desired replicas thay đổi, số Pod surge/unavailable hiệu dụng theo phần trăm cũng có thể thay đổi. Hãy theo dõi HPA desired/current replicas và metric trong cùng timeline với Deployment.

~~~bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>
~~~

Nếu GitOps/pipeline đồng thời ghi spec.replicas, có thể xảy ra tranh chấp desired state. Dùng một cơ chế sở hữu rõ ràng cho replica count.

### 7.2. PodDisruptionBudget không phải maxUnavailable

PDB bảo vệ voluntary disruption thông qua Eviction API, ví dụ drain node. Deployment controller dùng maxSurge/maxUnavailable cho RollingUpdate; PDB không phải cơ chế giới hạn trực tiếp số Pod Deployment xóa trong rollout thông thường.

Không mặc định PDB là nguyên nhân khiến Deployment RollingUpdate bị kẹt. Kiểm tra đúng API/action đang bị từ chối và event cụ thể.

### 7.3. Cluster/node autoscaler

Pod Pending do thiếu node capacity có thể kích hoạt node autoscaler, nhưng scale-out có độ trễ và điều kiện. Kiểm tra:

- Node pool đã bật autoscaling chưa.
- Min/max node và giới hạn scale-out.
- Cloud quota và instance capacity trong zone.
- Node group có phù hợp Pod requests, labels, taints và architecture không.
- Subnet còn IP để tạo node/Pod không.
- Pod có PVC/topology constraint khiến node mới không hữu ích không.
- Autoscaler log/event có ghi lý do không scale không.

Nếu node pool đạt max hoặc cloud quota hết, Pod có thể Pending lâu dù autoscaler đang hoạt động.

## 8. Khắc phục nhánh thiếu capacity

Chọn giải pháp theo nguyên nhân đã xác minh:

| Nguyên nhân | Biện pháp | Kiểm tra trước khi tiếp tục |
|---|---|---|
| Node thiếu CPU/memory request | Pre-scale node pool hoặc thêm node phù hợp | Allocatable, quota, zone capacity |
| Namespace quota hết | Điều chỉnh quota theo policy/capacity | Tổng request/limit và tenant fairness |
| maxSurge quá cao so với headroom | Giảm surge hoặc chia batch nhỏ | Capacity và thời gian rollout |
| maxUnavailable bằng 0, surge không schedule được | Bổ sung headroom; cân nhắc unavailable nhỏ nếu SLO cho phép | Tải trên replica còn lại |
| Node affinity/taint không khớp | Sửa constraint hoặc node labels/tolerations đúng thiết kế | Isolation và failure-domain policy |
| Pod IP/Pod limit hết | Mở rộng IPAM/subnet hoặc node pool phù hợp | CNI limits và subnet free IP |
| PVC/volume attach limit | Giải quyết storage topology/attachment | Data integrity và access mode |
| Pod requests không thực tế | Đo lại và hiệu chỉnh requests/limits | Usage peak, SLO và OOM/throttling |

### 8.1. Khi nào giảm maxSurge?

Giảm maxSurge khi cluster không thể cấp phát nhiều Pod mới cùng lúc và workload chấp nhận tiến độ chậm hơn. Nếu maxUnavailable bằng 0, surge nhỏ vẫn yêu cầu một phần headroom để tạo Pod mới trước khi scale down Pod cũ.

### 8.2. Khi nào tăng maxUnavailable?

Chỉ tăng maxUnavailable khi ứng dụng có đủ capacity dự phòng để phục vụ tải với ít replica hơn. Tính theo sustainable capacity tại SLO, không dựa trên CPU usage tức thời. Với workload ít replica, một Pod unavailable có thể là tỷ lệ rất lớn.

### 8.3. Không hạ requests mù quáng

Hạ CPU/memory requests có thể làm Pod schedule được nhưng gây overcommit. Khi tải thật tăng, Pod có thể bị throttling, OOMKilled hoặc eviction. Thay đổi request phải dựa trên đo đạc và được kiểm tra lại dưới load test.

## 9. Khắc phục nhánh phiên bản mới không sẵn sàng

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Startup chậm | Startup probe chưa thành công | Đo thời gian khởi động, kiểm tra dependency/init, điều chỉnh probe hợp lý |
| Readiness sai | Running nhưng Ready=False | Kiểm tra endpoint/port/timeout và app readiness contract |
| CrashLoopBackOff | Container restart lặp lại | Previous logs, exit code, config, permission, OOM |
| Image pull | ErrImagePull/ImagePullBackOff | Digest, registry, pull secret, network, architecture |
| Config/Secret | CreateContainerConfigError hoặc mount error | Resource/key/namespace/reference và RBAC |
| Dependency lỗi | Logs có DNS/TLS/DB/broker timeout | Route, credential, quota, schema và retry behavior |
| minReadySeconds dài | Pod Ready nhưng chưa Available | Chờ đủ thời gian ổn định; xác minh có cần duration đó không |
| App regression | Probe có thể xanh nhưng business SLI lỗi | Synthetic/business test, canary và rollback/roll-forward |

### 9.1. Probe không nên che giấu lỗi

Không làm readiness luôn trả 200 để rollout tiếp tục. Điều đó có thể đưa Pod không phục vụ được traffic vào Service. Cũng không để liveness phụ thuộc vào một database chập chờn nếu restart process không thể sửa dependency.

Probe phải kiểm tra đúng trạng thái mà nó đại diện:

- Startup: initialization đã hoàn tất.
- Readiness: Pod có thể nhận request.
- Liveness: process cần được restart hay vẫn có thể tự phục hồi.

### 9.2. Kiểm tra business health

Health endpoint kỹ thuật có thể xanh trong khi luồng nghiệp vụ hỏng. Sau khi Pod Ready, chạy synthetic test hoặc kiểm tra metric nghiệp vụ phù hợp: transaction success, queue completion, data integrity và downstream result.

## 10. Pause, rollback hay roll-forward?

### 10.1. Pause rollout

Pause khi cần ngăn controller tiếp tục thay Pod trong lúc điều tra. Ví dụ:

~~~bash
kubectl rollout pause deployment/<deployment-name> -n <namespace>
~~~

Pause không tự sửa Pod hiện tại và không thay thế việc drain/quarantine target unhealthy. Ghi lại trạng thái trước khi pause và bảo đảm release automation/GitOps không lập tức ghi đè trạng thái điều phối.

### 10.2. Resume sau khi sửa nguyên nhân

~~~bash
kubectl rollout resume deployment/<deployment-name> -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace> --timeout=5m
~~~

Chỉ resume khi đã có đủ capacity, Pod template hợp lệ và health gate được đáp ứng. Theo dõi từng ReplicaSet/Pod trong quá trình tiếp tục.

### 10.3. Rollback

Rollback phù hợp khi release mới gây lỗi và revision trước vẫn tương thích với schema, dữ liệu, config và dependency hiện tại.

~~~bash
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl rollout undo deployment/<deployment-name> -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace> --timeout=5m
~~~

Nếu cần chọn revision cụ thể, xác minh revision và artifact trước khi dùng tùy chọn --to-revision. Không rollback chỉ dựa vào số revision mà chưa kiểm tra database migration và side effect. Với GitOps, cập nhật/revert desired manifest trong repository theo quy trình của tổ chức; nếu chỉ undo trực tiếp trên cluster, GitOps controller có thể reconcile về revision đang lưu trong Git.

### 10.4. Roll-forward

Roll-forward phù hợp khi version cũ không còn tương thích với schema/data đã thay đổi hoặc bản sửa mới ít rủi ro hơn rollback. Kiểm tra release mới có thể chạy cùng các Pod cũ trong giai đoạn chuyển tiếp hay không.

### 10.5. Rebuild hoặc thay node

Nếu node/VM hỏng, image/OS không thể phục hồi hoặc capacity pool không còn khả năng đáp ứng, có thể cần thay node/instance. Với stateful workload, xác minh fencing, quorum, persistent volume và backup trước khi thay. Không force-delete Pod hoặc detach disk khi chưa biết writer cũ còn hoạt động hay không.

## 11. Runbook: rollout bị kẹt trong production

Runbook này dùng để điều phối incident. Thay namespace, workload, threshold và kênh liên lạc theo service thực tế.

### 11.1. Containment

1. Ghi incident ID, release ID, namespace, Deployment và thời điểm bắt đầu.
2. Xác định số replica desired/updated/ready/available.
3. Pause rollout nếu tiếp tục thay Pod có thể tăng blast radius.
4. Kiểm tra load balancer/backend health và SLO hiện tại.
5. Giữ Pod cũ đang healthy phục vụ nếu policy và compatibility cho phép.
6. Không xóa Pod/PVC hoặc restart hàng loạt khi chưa có bằng chứng nguyên nhân.

### 11.2. Phân loại

1. Pod mới Pending: đọc scheduler events, requests, quota, node, topology, IP và PVC.
2. Pod ContainerCreating: kiểm tra image pull, secret/config, CNI và volume mount.
3. Pod Running/NotReady: kiểm tra startup/readiness probe, logs và dependency.
4. Pod CrashLoopBackOff: kiểm tra current/previous logs, exit code, OOM và config.
5. Pod Ready nhưng Deployment chưa Available: kiểm tra minReadySeconds và condition.
6. Deployment ProgressDeadlineExceeded: tìm nguyên nhân gốc; không chờ controller tự rollback.

### 11.3. Chọn biện pháp

- Thiếu capacity: pre-scale, sửa node pool/quota/topology hoặc điều chỉnh batch sau khi tính SLO.
- Probe sai: sửa endpoint/threshold theo thời gian startup và readiness thực tế.
- App/config lỗi: sửa artifact/config hoặc rollback nếu tương thích.
- Dependency lỗi: khôi phục dependency hoặc roll-forward với retry/backoff đúng thiết kế.
- Storage/network lỗi: dùng runbook nền tảng và bảo vệ data/identity.

### 11.4. Verification

1. Pod mới schedule được và không còn Pending.
2. Container không restart bất thường.
3. Startup/readiness/liveness phản ánh đúng trạng thái.
4. Pod đạt Ready và Available đủ thời gian.
5. Deployment updated/available replicas hội tụ.
6. Runtime image digest và config revision đúng.
7. Synthetic/business test đạt.
8. Error rate, p95/p99, queue và dependency ổn định qua bake window.
9. Rollout status hoàn tất và target inventory được đối chiếu.
10. Ghi nguyên nhân, evidence, action và follow-up.

## 12. Cloud VM và managed instance group

Với VM/instance group, khái niệm tương đương thường là desired capacity, healthy instance count, launch template/image version, instance lifecycle và health check. Tên trạng thái và chính sách khác nhau giữa cloud provider, nhưng cách điều tra vẫn theo lớp.

### 12.1. Capacity không tạo được

Kiểm tra:

- Autoscaling group/managed instance group đã đạt max size chưa.
- Account/project quota cho VM, vCPU, disk, IP hoặc NIC còn không.
- Instance type có capacity trong region/zone không.
- Subnet còn địa chỉ IP không.
- Launch template/image version có hợp lệ không.
- IAM/service account/instance profile có quyền khởi động không.
- Disk snapshot/volume attach có thành công không.

### 12.2. Instance tạo được nhưng unhealthy

Phân biệt:

- Provider/system health check.
- Guest OS boot/agent health.
- Application health check của load balancer.
- Deployment agent/reporting status.

Một instance Running ở control plane nhưng guest boot lỗi vẫn không phục vụ. Một instance SSH được nhưng application health check fail cũng không nên nhận traffic.

### 12.3. Rolling policy và minimum healthy capacity

Managed instance group thường có cấu hình max surge, max unavailable hoặc minimum healthy percentage tương đương. Đọc đúng semantics của provider và kiểm tra:

- Số instance được phép tạo vượt desired capacity.
- Số instance có thể tạm thời unhealthy/được thay.
- Health check grace period.
- Warmup/cooldown và lifecycle hook.
- Instance refresh status và failure reason.
- Quota/zone capacity khi cần tạo surge.

Không giả định tên tham số hoặc cách làm tròn giống Kubernetes. Dùng tài liệu của provider và giá trị thực tế trong operation/event.

### 12.4. Startup và health check của VM

Kiểm tra cloud-init/user-data, systemd/Windows service, deployment agent, image version, secret/certificate, boot log và application listener. Health check grace period quá ngắn có thể đánh dấu instance unhealthy trước khi app khởi động xong; quá dài có thể trì hoãn phát hiện lỗi thật.

### 12.5. Khôi phục fleet

Pause instance refresh nếu nền tảng hỗ trợ và chính sách cho phép. Xác minh target healthy, artifact version và traffic trước khi tiếp tục. Nếu rollback launch template, kiểm tra image/OS cũ có tương thích với data volume và config hiện tại.

## 13. Ma trận chẩn đoán nhanh

| Quan sát | Nhóm nguyên nhân ưu tiên | Bằng chứng cần lấy | Quyết định ban đầu |
|---|---|---|---|
| Pod mới Pending, event Insufficient CPU | Capacity/request | Node allocatable, requests, quota | Pre-scale hoặc điều chỉnh batch |
| Pod Pending, node selector/taint mismatch | Placement | Node labels, taints, affinity | Sửa constraint đúng thiết kế |
| Pod Pending, PVC unbound | Storage | PVC/PV/StorageClass events | Sửa storage provision/topology |
| Pod ContainerCreating/ImagePullBackOff | Artifact/registry | Pod events, pull secret, digest | Sửa image/auth/network |
| Pod Running, Ready=False | Probe/app health | Conditions, probe events, logs | Sửa readiness/app |
| Pod CrashLoopBackOff/OOMKilled | Runtime/resource/config | Previous logs, exit code, memory | Sửa app/config/resources |
| Pod Ready nhưng chưa Available | Stability window | minReadySeconds, Ready transition | Chờ hoặc xem readiness flap |
| ProgressDeadlineExceeded | Rollout không tiến triển | Deployment condition + Pod/RS events | Sửa nguyên nhân; không chờ auto-rollback |
| VM Running nhưng target unhealthy | Guest/app | Boot log, agent, LB health | Quarantine và điều tra |
| Không tạo được VM mới | Cloud quota/capacity | Operation error, quota, zone | Tăng quota/chọn zone/type phù hợp |

## 14. Bài thực hành: điều tra rollout bị kẹt

Thực hiện trên namespace staging hoặc cluster lab. Không tạo lỗi cố ý trên production.

1. **Tạo baseline.** Deploy một ứng dụng stateless với 4 replicas, resource requests hợp lý và readiness probe.
2. **Quan sát bình thường.** Ghi Deployment, ReplicaSet, Pod conditions, Available replicas và rollout duration.
3. **Mô phỏng thiếu capacity.** Trong cluster lab, giới hạn node/quota hoặc tăng request để Pod surge không schedule được.
4. **Đọc scheduler events.** Xác định rõ lỗi CPU/memory, quota, topology, Pod limit hay storage.
5. **Thử maxSurge/maxUnavailable.** So sánh cấu hình maxSurge 1, maxUnavailable 0 với một cấu hình cho phép unavailable nếu workload lab chịu được.
6. **Khôi phục capacity.** Bổ sung node hoặc trả quota về mức hợp lệ; xác minh Pod Pending schedule được.
7. **Mô phỏng readiness fail.** Deploy image có readiness endpoint không đạt hoặc cấu hình probe sai trong lab.
8. **Đọc log và condition.** Phân biệt Pod Running/NotReady với CrashLoopBackOff.
9. **Thử minReadySeconds.** Đặt thời gian ổn định và quan sát Pod Ready trước khi Available.
10. **Quan sát progress deadline.** Dùng deadline ngắn trong lab để xem condition ProgressDeadlineExceeded; xác minh Deployment không tự rollback.
11. **Pause và phục hồi.** Pause rollout, sửa nguyên nhân, xác minh compatibility rồi resume hoặc rollback.
12. **Báo cáo.** Ghi symptom, evidence, root cause, action, SLO impact và verification.

### 14.1. Bảng ghi nhận

| Thời điểm | Deployment/RS state | Pod state/reason | Event/log evidence | Capacity/health | Action |
|---|---|---|---|---|---|
| Baseline | … | … | … | … | … |
| Rollout start | … | … | … | … | … |
| Stuck | … | … | … | … | … |
| Containment | … | … | … | … | … |
| Recovery | … | … | … | … | … |
| Verified | … | … | … | … | … |

### 14.2. Tiêu chí hoàn thành

- Phân biệt được ít nhất một lỗi scheduler/capacity và một lỗi readiness/runtime.
- Chỉ ra được event/condition/log cụ thể chứng minh nguyên nhân.
- Giải thích tác động của maxSurge/maxUnavailable lên rollout.
- Chọn biện pháp khắc phục không làm mất availability hoặc dữ liệu ngoài dự kiến.
- Xác minh Pod mới Ready/Available và runtime release đúng.
- Giải thích vì sao ProgressDeadlineExceeded không tự rollback.
- Ghi lại quyết định và kết quả theo runbook.

## 15. Checklist trước khi tiếp tục rollout

- [ ] Deployment desired/updated/ready/available replicas đã được đối chiếu.
- [ ] ReplicaSet mới và cũ được xác định đúng revision/image digest.
- [ ] Pod Pending/NotReady/CrashLoop được phân loại theo events và logs.
- [ ] Node allocatable và requests còn đủ cho batch tiếp theo.
- [ ] ResourceQuota/LimitRange còn headroom.
- [ ] Affinity, taints, topology spread và Pod limit đã được kiểm tra.
- [ ] CNI/IPAM, subnet IP và volume attach capacity đủ.
- [ ] Image pull, registry auth, ConfigMap/Secret và admission policy đạt.
- [ ] Startup/readiness/liveness probe đúng contract và thời gian.
- [ ] minReadySeconds/progressDeadlineSeconds phù hợp số đo.
- [ ] HPA/autoscaler không tranh quyền ghi hoặc bị chặn bởi max/quota.
- [ ] Database/schema/config tương thích với version đang phục vụ.
- [ ] Load balancer health và synthetic/business test đạt.
- [ ] SLO, dependency, queue và retry ổn định qua bake window.
- [ ] Rollback/roll-forward đã được đánh giá theo compatibility.
- [ ] Release owner ghi nhận bằng chứng trước khi cho phép batch tiếp theo.

**Nguyên tắc vận hành:** rollout chỉ tiến triển khi Pod/instance mới vừa được cấp phát, vừa đạt trạng thái sẵn sàng và được xác minh ở runtime. Hãy dùng scheduler events để chẩn đoán capacity, probe/logs để chẩn đoán phiên bản mới, rồi kiểm tra lại SLO và dependency sau khi khắc phục. ProgressDeadlineExceeded là tín hiệu cần điều tra; nó không tự phục hồi hoặc rollback thay cho người vận hành.
