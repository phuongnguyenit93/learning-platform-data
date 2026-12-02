# Theo dõi tiến độ rollout và hiểu giới hạn của progress deadline

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Kubernetes Deployment quản lý việc đưa Pod template mới vào chạy và thay dần các Pod của ReplicaSet cũ. Khi rollout, nhóm vận hành cần biết controller đã tạo ReplicaSet mới chưa, Pod mới có schedule và Ready không, số replica cũ đã giảm đến đâu và phiên bản mới đã thực sự phục vụ traffic chưa.

`progressDeadlineSeconds` giúp phát hiện một Deployment không có tiến triển trong khoảng thời gian quy định. Tuy nhiên, đây không phải thời hạn tối đa cho toàn bộ lần phát hành, không phải request timeout và cũng không tự động rollback khi hết hạn. Nó chỉ là một tín hiệu trạng thái để controller đánh dấu rollout bị stalled; người vận hành hoặc hệ thống delivery phải phân tích nguyên nhân và quyết định bước tiếp theo.

Bài học này hướng dẫn đọc trạng thái rollout, hiểu thế nào được tính là progress, chọn progress deadline phù hợp với startup và health check, phân biệt deadline của controller với timeout của lệnh CLI, chẩn đoán Deployment bị stalled và xác minh kết quả theo từng chiến lược Recreate, Rolling Update, Blue-Green và Canary.

## 1. Deployment rollout diễn ra như thế nào?

Một Deployment quản lý ReplicaSet; ReplicaSet quản lý số lượng Pod theo Pod template. Khi thay đổi Pod template, Deployment controller tạo ReplicaSet mới và điều chỉnh số replica giữa ReplicaSet mới với các ReplicaSet cũ theo rollout strategy.

Với Rolling Update, quá trình thường gồm:

1. Người dùng hoặc GitOps controller cập nhật Pod template, ví dụ image digest, environment hoặc cấu hình.
2. `metadata.generation` của Deployment tăng lên; controller quan sát generation mới.
3. Deployment controller tạo ReplicaSet mới cho Pod template mới.
4. ReplicaSet mới tạo Pod; scheduler tìm node phù hợp và kubelet kéo image, khởi động container.
5. Startup probe, readiness probe và các điều kiện khác quyết định Pod có thể nhận traffic hay chưa.
6. Deployment controller tăng replica mới và giảm replica cũ theo `maxSurge`/`maxUnavailable`.
7. Khi số replica mới đạt yêu cầu và đủ điều kiện Available, rollout hoàn tất.

```mermaid
flowchart TD
    A[Pod template được cập nhật] --> B[Deployment controller quan sát generation mới]
    B --> C[Tạo ReplicaSet mới]
    C --> D[Pod mới được tạo và schedule]
    D --> E[Image pull và container startup]
    E --> F[Startup / Readiness checks]
    F --> G{Pod mới Ready và Available?}
    G -->|Chưa| H[Điều tra pending, crash hoặc probe]
    H --> F
    G -->|Có| I[Tăng replica mới, giảm replica cũ theo strategy]
    I --> J{Đạt desired replicas?}
    J -->|Chưa| D
    J -->|Rồi| K[Rollout hoàn tất]
```

Recreate có thứ tự khác: Deployment scale ReplicaSet cũ về 0 trước rồi mới đưa ReplicaSet mới lên. Dù strategy khác nhau, trạng thái Pod, ReplicaSet, health và condition của Deployment vẫn cần được theo dõi.

## 2. Thế nào được tính là rollout có tiến triển?

Deployment controller xem một số thay đổi trạng thái là tiến triển, chẳng hạn:

- Deployment tạo ReplicaSet mới.
- ReplicaSet mới được scale up.
- ReplicaSet cũ được scale down.
- Replica mới trở nên Ready/Available và số lượng replica sẵn sàng tăng.

Điểm cần hiểu là controller theo dõi tiến triển của rollout ở cấp Deployment/ReplicaSet/Pod. Nó không đo trực tiếp chất lượng nghiệp vụ của request, tỷ lệ chuyển traffic ở ingress, tính đúng đắn của dữ liệu hay việc khách hàng có hoàn tất giao dịch hay không.

Ví dụ, Pod mới có thể liên tục được tạo và chuyển sang Ready, nên Deployment có tiến triển theo góc nhìn controller. Nhưng phiên bản mới vẫn có thể trả lỗi 500 cho một route cụ thể hoặc ghi dữ liệu sai. Ngược lại, một Pod Pending do thiếu tài nguyên có thể khiến rollout không tiến triển dù ứng dụng cũ vẫn phục vụ tốt.

Vì vậy, cần kết hợp:

- **Deployment progress:** ReplicaSet, replica count, condition và deadline.
- **Pod health:** scheduling, container state, startup/readiness/liveness probe.
- **Traffic health:** request thực tế theo version, route và region.
- **Business health:** giao dịch, dữ liệu, queue và các chỉ số nghiệp vụ.

## 3. `progressDeadlineSeconds` có ý nghĩa gì?

`spec.progressDeadlineSeconds` là khoảng thời gian tối đa Deployment được phép không có tiến triển trước khi controller đánh dấu rollout là stalled. Giá trị mặc định của Kubernetes là 600 giây (10 phút) nếu không khai báo.

Giá trị này phải là số dương và không được nhỏ hơn `minReadySeconds`. Khi chọn deadline, cần tính đến thời gian Pod phải duy trì Ready để được xem là Available. Mỗi khi controller ghi nhận một bước tiến triển mới, mốc theo dõi khoảng không tiến triển được cập nhật; vì vậy deadline không phải đồng hồ đếm tổng thời gian kể từ lúc bắt đầu release.

Khi không có tiến triển trong khoảng này, Deployment nhận condition với reason `ProgressDeadlineExceeded`. Đây là tín hiệu để người vận hành điều tra; Kubernetes Deployment controller tiếp tục xử lý Deployment và retry theo trạng thái hiện tại.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  progressDeadlineSeconds: 600
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Trong ví dụ, startup probe cho phép thời gian khởi tạo xấp xỉ `36 × 5 = 180` giây. Progress deadline 600 giây tạo thêm thời gian cho scheduling, rollout và các bước tiến triển khác. Đây là ví dụ cấu hình; cần điều chỉnh theo startup distribution, số replica, capacity và SLO của service.

### 3.1. Khi deadline bị vượt

Khi Deployment không tiến triển trong thời gian đã cấu hình, condition có thể cho biết:

```text
Type:    Progressing
Reason:  ProgressDeadlineExceeded
Message: Deployment has timed out progressing.
```

Thông điệp cụ thể phụ thuộc phiên bản Kubernetes và trạng thái rollout. Cần đọc toàn bộ condition, ReplicaSet, Pod và Events để xác định nguyên nhân.

Các điểm quan trọng:

- `ProgressDeadlineExceeded` không tự động xóa ReplicaSet mới.
- Kubernetes không tự động chạy `kubectl rollout undo`.
- Controller vẫn tiếp tục reconcile và có thể ghi nhận tiến triển sau khi nguyên nhân được khắc phục.
- Pipeline/automation có thể dùng condition này làm tín hiệu Fail/Hold/Incident, nhưng phải có logic riêng để quyết định rollback.
- Nếu Deployment đang pause, controller không đánh giá progress theo cách thông thường trong thời gian pause; cần xem trạng thái pause trước khi diễn giải deadline.

### 3.2. Deadline không phải tổng thời gian rollout

Một nhầm lẫn phổ biến là đặt `progressDeadlineSeconds: 600` rồi cho rằng toàn bộ rollout phải hoàn tất trong 10 phút. Ý nghĩa thực tế là giới hạn khoảng thời gian không có tiến triển.

Nếu mỗi batch Pod tiếp tục tiến triển đều đặn, một rollout có thể kéo dài hơn 10 phút mà không bị xem là stalled. Ngược lại, nếu Pod mới không schedule hoặc không Ready và không có tiến triển trong khoảng 10 phút, Deployment có thể bị đánh dấu stalled dù tổng thời gian từ lúc bắt đầu chưa phải vấn đề duy nhất.

Muốn giới hạn tổng thời gian của pipeline/release, cần thêm timeout ở hệ thống CI/CD hoặc delivery controller. Timeout đó độc lập với `progressDeadlineSeconds`.

## 4. Phân biệt các loại timeout và thời gian liên quan

| Cơ chế | Phạm vi | Hết thời gian thì sao? |
|---|---|---|
| `progressDeadlineSeconds` | Khoảng không có tiến triển của một Deployment | Deployment condition báo `ProgressDeadlineExceeded`; không tự rollback |
| `kubectl rollout status --timeout` | Thời gian client CLI chờ rollout status | Lệnh CLI dừng và trả lỗi timeout; không thay đổi Deployment spec |
| CI/CD job timeout | Thời gian pipeline chờ bước deploy/analysis | Job có thể fail/cancel; hành động trên cluster phụ thuộc pipeline logic |
| `startupProbe` budget | Thời gian container được phép hoàn tất startup | Container bị restart nếu startup probe thất bại liên tiếp đủ ngưỡng |
| `readinessProbe` | Kiểm tra khả năng nhận traffic | Pod chuyển NotReady khi thất bại đủ ngưỡng; không tự restart container |
| `livenessProbe` | Kiểm tra process có thể tiếp tục hoạt động không | Container bị restart khi thất bại đủ ngưỡng |
| `minReadySeconds` | Thời gian Pod phải duy trì Ready trước khi được tính Available | Làm chậm thời điểm replica được tính Available |
| `terminationGracePeriodSeconds` | Thời gian tiến trình được phép shutdown | Hết hạn, container có thể bị kết thúc cưỡng bức |

Ví dụ:

```bash
kubectl rollout status deployment/checkout-api --timeout=8m
```

Lệnh trên chỉ đợi tối đa 8 phút cho client hiện tại. Nếu lệnh timeout, Deployment vẫn có thể tiếp tục chạy trong cluster. `progressDeadlineSeconds` vẫn được điều khiển bởi spec của Deployment.

## 5. Các trường status cần đọc

Khi xem `kubectl get deployment`, không chỉ nhìn cột `READY`. Cần đối chiếu desired state, observed state và condition.

| Trường | Ý nghĩa |
|---|---|
| `metadata.generation` | Generation mới nhất của spec do người dùng/controller cập nhật |
| `status.observedGeneration` | Generation mà Deployment controller đã quan sát/xử lý |
| `status.replicas` | Tổng số replica hiện tại thuộc Deployment |
| `status.updatedReplicas` | Số replica đang dùng Pod template mới nhất |
| `status.readyReplicas` | Số replica đang Ready |
| `status.availableReplicas` | Số replica được tính Available theo readiness và `minReadySeconds` |
| `status.unavailableReplicas` | Số replica chưa Available so với trạng thái mong muốn |
| `status.conditions` | Các condition như Progressing, Available và ReplicaFailure |

Một số cách đọc condition:

| Condition/reason | Ý nghĩa thực tế |
|---|---|
| `Progressing=True`, `NewReplicaSetAvailable` | Deployment đã hoàn tất rollout theo tiêu chí controller |
| `Progressing=True`, `ReplicaSetUpdated` hoặc reason tiến triển tương ứng | Controller đang ghi nhận rollout có tiến triển |
| `ProgressDeadlineExceeded` | Không có tiến triển trong deadline đã cấu hình |
| `Available=True`, `MinimumReplicasAvailable` | Đủ số replica Available tối thiểu theo yêu cầu Deployment |
| `ReplicaFailure=True`, `FailedCreate` | ReplicaSet không tạo được Pod, thường cần xem Events/quota/admission |

Condition có thể tồn tại đồng thời và message cụ thể thay đổi theo tình huống. `Available=True` không có nghĩa mọi replica mới đã sẵn sàng; Deployment có thể vẫn còn một phần capacity cũ phục vụ traffic.

### 5.1. So sánh generation để tránh đọc trạng thái cũ

Nếu `metadata.generation` lớn hơn `status.observedGeneration`, controller chưa xử lý xong spec mới nhất. Không nên kết luận rollout bị treo chỉ dựa trên status cũ trong khoảng ngắn sau khi cập nhật.

Khi observed generation đã bắt kịp, tiếp tục đọc replica counts, conditions và events. Một Deployment có observed generation mới nhưng `updatedReplicas` không tăng có thể đang mắc ở scheduling, image pull, admission hoặc việc tạo Pod.

## 6. Những tham số ảnh hưởng tốc độ rollout

### 6.1. `maxSurge` và `maxUnavailable`

Với Rolling Update:

- `maxSurge` giới hạn số Pod có thể vượt quá desired replicas trong quá trình rollout.
- `maxUnavailable` giới hạn số Pod có thể không Available so với desired replicas trong quá trình rollout.
- Nếu khai báo phần trăm, `maxSurge` được làm tròn lên và `maxUnavailable` được làm tròn xuống.
- Không thể đặt cả `maxSurge` và `maxUnavailable` bằng 0.

Ví dụ Deployment có 4 replicas, `maxSurge: 1` và `maxUnavailable: 0`: controller có thể tạo thêm một Pod mới nhưng không chủ động giảm số Pod Available dưới desired count theo giới hạn strategy. Nếu cluster không còn CPU/memory hoặc quota cho Pod surge, Pod mới có thể Pending và rollout không tiến triển.

### 6.2. `minReadySeconds`

`minReadySeconds` là thời gian Pod phải duy trì trạng thái Ready liên tục trước khi Deployment tính Pod đó là Available. Giá trị mặc định là 0.

Đặt giá trị lớn hơn 0 có thể giúp tránh coi một Pod vừa Ready trong vài giây rồi crash là đã ổn định. Tuy nhiên, nó làm chậm thời điểm tăng `availableReplicas` và có thể kéo dài rollout. Cần đưa khoảng này vào kế hoạch tiến độ và deadline.

### 6.3. `revisionHistoryLimit`

`revisionHistoryLimit` quy định số ReplicaSet revision cũ được giữ lại để phục vụ rollout history/rollback. Nó không làm rollout nhanh hơn và không thay thế backup dữ liệu. Nếu đặt quá thấp, nhóm có thể không còn revision mong muốn để `kubectl rollout undo`; nếu đặt cao, cần cân nhắc số lượng ReplicaSet cũ được lưu.

### 6.4. Replica count và tài nguyên cluster

Số replicas, resource requests/limits, node capacity, quota, topology spread, affinity, taints/tolerations và volume attachment đều ảnh hưởng thời gian Pod mới được schedule. `progressDeadlineSeconds` không tự tạo thêm tài nguyên và không giải quyết thiếu capacity.

Nếu rollout thường xuyên Pending do thiếu tài nguyên, cần điều chỉnh capacity, surge strategy hoặc lịch triển khai; tăng deadline chỉ làm hệ thống chờ lâu hơn trước khi báo stalled.

## 7. Tính deadline theo thời gian tiến triển thực tế

Vì `progressDeadlineSeconds` đo khoảng không có tiến triển, hãy ước lượng khoảng thời gian dài nhất hợp lý để một bước tiến triển xảy ra, không chỉ cộng thời gian toàn bộ rollout.

Với Pod đầu tiên của ReplicaSet mới, các thành phần có thể gồm:

- Thời gian controller và scheduler xử lý Pod.
- Thời gian kéo image nếu node chưa cache image.
- Thời gian init container và container startup.
- Thời gian startup probe cho phép ứng dụng khởi tạo.
- Thời gian readiness probe xác nhận Pod nhận traffic được.
- Thời gian `minReadySeconds` trước khi replica được tính Available, nếu tiêu chí progress/availability cần chờ.

Một cách lập kế hoạch bảo thủ:

\[
T_{first\ progress}=T_{schedule}+T_{image}+T_{init}+T_{startup}+T_{readiness}+T_{stability}
\]

Sau đó cộng biên dự phòng cho biến động hạ tầng và chọn `progressDeadlineSeconds` lớn hơn khoảng này. Công thức chỉ là mô hình ước lượng; không phải mọi thành phần luôn diễn ra tuần tự hoặc đều cần thiết trong mọi lần rollout.

Ví dụ:

| Thành phần | Ngân sách dự kiến |
|---|---:|
| Scheduling và admission | 20 giây |
| Image pull | 45 giây |
| Init container | 30 giây |
| Application startup | 120 giây |
| Readiness và xác nhận ổn định | 25 giây |
| Tổng ước lượng | 240 giây |

Nếu cold start p99 khoảng 4 phút và node đôi khi phải kéo image, deadline 5–6 phút có thể là điểm bắt đầu để kiểm thử. Với service khởi động 20 giây, đặt deadline 30 phút có thể làm chậm cảnh báo khi Pod không thể schedule. Cần đo p95/p99 startup và quan sát deadline exceeded qua nhiều lần phát hành.

Không đặt deadline quá sát startup budget. Một lần probe timeout, image pull chậm hoặc node pressure có thể khiến rollout bị đánh dấu stalled dù ứng dụng chỉ cần thêm ít thời gian hợp lệ.

## 8. Đọc rollout bằng kubectl

Các lệnh thường dùng:

```bash
# Theo dõi rollout; timeout ở đây chỉ thuộc client CLI
kubectl rollout status deployment/checkout-api --timeout=8m

# Xem trạng thái và replica counts
kubectl get deployment checkout-api -o wide

# Xem condition, strategy, events và ReplicaSet liên quan
kubectl describe deployment checkout-api

# Xem các ReplicaSet của service
kubectl get rs -l app=checkout-api -o wide

# Xem Pod, node, readiness và trạng thái container
kubectl get pods -l app=checkout-api -o wide

# Xem lịch sử revision
kubectl rollout history deployment/checkout-api

# Xem events mới nhất trong namespace
kubectl get events --sort-by=.lastTimestamp
```

Để theo dõi một revision cụ thể, có thể dùng:

```bash
kubectl rollout status deployment/checkout-api --revision=7 --timeout=8m
```

Nếu rollout mới bắt đầu trong lúc đang theo dõi mà không pin revision, `kubectl rollout status` có thể theo dõi rollout mới nhất thay vì rollout ban đầu. Dùng `--revision` khi cần kiểm tra một revision cụ thể.

### 8.1. Xem điều kiện và replica count dạng YAML

```bash
kubectl get deployment checkout-api -o yaml
```

Tập trung vào:

- `metadata.generation` và `status.observedGeneration`.
- `status.updatedReplicas`, `readyReplicas`, `availableReplicas`, `unavailableReplicas`.
- `status.conditions[].type`, `status`, `reason`, `message`, `lastUpdateTime` và `lastTransitionTime`.
- `spec.progressDeadlineSeconds`, `minReadySeconds` và `strategy`.

### 8.2. Lưu change cause và revision history

Revision history có ích hơn khi mỗi lần cập nhật có change cause dễ hiểu. Tùy cách triển khai, có thể ghi annotation:

```bash
kubectl annotate deployment/checkout-api \
  kubernetes.io/change-cause="Deploy checkout-api v2.4.1; change CHG-2048"
```

Annotation chỉ là metadata hỗ trợ người vận hành; nó không thay thế release record chứa artifact digest, commit, analysis và quyết định traffic. Tránh ghi secret hoặc thông tin nhạy cảm vào annotation.

## 9. Chẩn đoán Deployment bị stalled theo giai đoạn

Khi thấy `ProgressDeadlineExceeded`, đừng chỉ tăng deadline ngay. Tìm bước gần nhất đã tiến triển và bước tiếp theo đang bị chặn.

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra tiếp |
|---|---|---|
| Không tạo ReplicaSet mới | Selector/template lỗi, admission/policy hoặc controller chưa quan sát generation | `describe deployment`, conditions, controller events và manifest |
| ReplicaSet mới tồn tại nhưng không tạo được Pod | Quota, admission webhook, service account hoặc cấu hình Pod không hợp lệ | `describe rs`, namespace events, quota và webhook |
| Pod Pending | Thiếu CPU/memory, node selector/affinity, taint/toleration, PVC chưa bind | `describe pod`, scheduler events, node capacity và storage |
| `ImagePullBackOff` | Image/tag/digest sai, registry auth hoặc network | Pod events, image reference, imagePullSecrets và registry |
| `CrashLoopBackOff` | App crash, config/secret thiếu, command lỗi hoặc dependency startup | Container logs, previous logs, config reference và startup probe |
| Startup probe fail | Startup budget thấp, app khởi động lỗi hoặc endpoint sai | Startup histogram, probe path/port, logs và dependency |
| Readiness probe fail | App chưa nhận request được, route/pool chưa sẵn sàng hoặc endpoint health sai | Readiness endpoint, dependency cần thiết, EndpointSlice và logs |
| Pod Ready rồi lại NotReady | Flapping, CPU pressure, GC pause, dependency chập chờn | Probe latency, restart count, resource saturation và readiness transitions |
| Pod mới Available nhưng rollout không hoàn tất | Replica cũ chưa giảm, desired replicas thay đổi, rollout khác bắt đầu hoặc controller đang chờ | ReplicaSet counts, HPA events, strategy và rollout revision |
| Rollout chậm khi scale down | Request dài, `preStop`, termination grace hoặc volume detach | Pod termination timeline, in-flight request và node/storage events |

### 9.1. Pod Pending do thiếu capacity

Với `maxSurge: 1`, Kubernetes cần thêm capacity để tạo Pod mới trước khi giảm Pod cũ. Nếu cluster đã đầy, Pod mới Pending. Tăng `progressDeadlineSeconds` không làm scheduler tìm được CPU/memory.

Các lựa chọn có thể cân nhắc:

- Bổ sung node/capacity hoặc điều chỉnh autoscaler.
- Xem lại resource requests nếu đang khai báo quá cao so với nhu cầu đo được.
- Điều chỉnh `maxSurge`/`maxUnavailable` nếu SLO cho phép.
- Chọn thời điểm rollout khi cluster ít tải hơn.
- Kiểm tra affinity, topology spread và quota có đang loại bỏ node phù hợp không.

Không giảm request resource một cách tùy tiện chỉ để Pod schedule được; điều đó có thể tạo CPU throttling hoặc OOM khi nhận traffic.

### 9.2. Readiness không đạt

Pod có thể chạy container nhưng không Ready. Kiểm tra endpoint readiness có trả đúng trạng thái không, dependency nào là thiết yếu, connection pool đã tạo chưa và startup probe có hoàn tất không.

Readiness probe không nên gọi hàng loạt dependency tùy chọn. Nếu một dịch vụ phụ bị lỗi làm mọi Pod NotReady, toàn bộ traffic có thể bị dồn sang nơi khác và tạo cascading failure. Hãy phân biệt readiness của khả năng phục vụ với health của mọi dependency.

### 9.3. Liveness restart loop

Liveness thất bại sẽ restart container. Nếu liveness phụ thuộc database hoặc API ngoài, outage dependency có thể làm tất cả Pod restart đồng loạt. Kiểm tra `lastState`, restart count, container logs và probe failure events. Liveness nên phát hiện process không thể tự phục hồi; readiness dùng để điều khiển traffic khi instance tạm thời không thể phục vụ.

## 10. `kubectl rollout status` và pipeline timeout không giống nhau

Một pipeline có thể có ba mốc độc lập:

1. `progressDeadlineSeconds` trong Deployment: phát hiện không có progress.
2. `kubectl rollout status --timeout`: giới hạn thời gian một lệnh CLI chờ.
3. Job timeout của CI/CD: giới hạn thời gian pipeline step/job được phép chạy.

Ví dụ, Deployment có progress deadline 10 phút, lệnh CLI timeout 5 phút và CI job timeout 15 phút. Sau 5 phút, lệnh CLI có thể thoát dù Deployment vẫn tiếp tục tiến triển. Pipeline có thể retry hoặc tiếp tục kiểm tra theo policy; không được mặc định rằng CLI timeout đồng nghĩa rollout đã thất bại trong cluster.

Ngược lại, Deployment có thể báo `ProgressDeadlineExceeded` trước khi CI job hết thời gian. Pipeline nên đọc condition và thực hiện policy Hold/Fail/Incident thay vì chỉ đợi đến job timeout.

Một pipeline robust cần:

- Theo dõi đúng Deployment/revision và cluster/namespace.
- Đọc `observedGeneration` trước khi đánh giá trạng thái.
- Xử lý `ProgressDeadlineExceeded` như một tín hiệu cần phân tích.
- Có timeout tổng của release riêng.
- Không tự động rollback nếu chưa kiểm tra tính tương thích dữ liệu và side effect.
- Ghi lại artifact digest, config revision, analysis evidence và quyết định.

## 11. Progress deadline trong từng chiến lược triển khai

`progressDeadlineSeconds` thuộc một Deployment cụ thể. Nó không tự quản lý toàn bộ quy trình nhiều Deployment hoặc bước chuyển traffic ở tầng khác.

| Chiến lược | Cách hiểu progress | Giới hạn cần nhớ |
|---|---|---|
| Recreate | Deployment scale workload cũ xuống rồi tạo/đưa ReplicaSet mới lên | Có thể có khoảng không có Pod Available; deadline không đo downtime khách hàng trực tiếp |
| Rolling Update | ReplicaSet mới scale up, Pod mới Ready/Available và ReplicaSet cũ scale down | Deadline không đảm bảo request theo version mới có chất lượng tốt |
| Blue-Green | Thường có hai Deployment riêng; mỗi Deployment có progress deadline riêng | Deployment Green hoàn tất không có nghĩa route đã chuyển; switch traffic là bước khác |
| Canary | Có thể dùng Deployment riêng cho canary hoặc công cụ progressive delivery | Deadline của Deployment không đánh giá analysis window, sample size hay quyết định tăng weight |

Với Blue-Green, một Deployment Green có thể hoàn tất rollout nhưng load balancer vẫn route 100% về Blue. Với Canary, Pod canary có thể Ready nhưng metric theo version chưa đủ mẫu. Cần một release controller ghi nhận cả trạng thái Kubernetes lẫn traffic/analysis.

## 12. Health check và tiến độ rollout không đồng nghĩa

Readiness probe quyết định Pod có thể nhận traffic. `minReadySeconds` quyết định Pod phải duy trì Ready bao lâu mới được tính Available. Deployment rollout status dùng trạng thái replica và condition để đánh giá hoàn tất.

Nhưng health check có giới hạn:

- Endpoint `/readyz` có thể trả 200 trong khi một route nghiệp vụ lỗi.
- Pod có thể Ready nhưng kết nối đến dependency bị suy giảm sau đó.
- Readiness không chứng minh dữ liệu ghi ra đúng hoặc không có duplicate side effect.
- Deployment có thể hoàn tất dù error rate theo version cao nếu probe không phát hiện.
- Probe có thể quá nhạy và khiến Pod flapping dù ứng dụng vẫn phục vụ phần lớn request.

Vì vậy, kết hợp progress status với request error rate, latency, saturation, trace và chỉ số nghiệp vụ. Với Canary, phân tách stable/candidate bằng version label và kiểm tra freshness/sample adequacy trước khi promote.

## 13. Rollback khi progress deadline bị vượt

`ProgressDeadlineExceeded` là tín hiệu rollout bị stalled, không phải quyết định rollback tự động. Trước khi quay về revision cũ, kiểm tra:

- Phiên bản cũ có đọc được schema và dữ liệu mà phiên bản mới đã ghi không?
- Message/event mới có tương thích với consumer cũ không?
- Session, token, signing key và credential có còn tương thích không?
- Side effect bên ngoài đã xảy ra có cần reconciliation hoặc compensation không?
- Rollback có đáp ứng RTO/RPO và không làm mất write hợp lệ không?

Nếu rollback an toàn, có thể dùng runbook đã kiểm thử:

```bash
# Xem revision history
kubectl rollout history deployment/checkout-api

# Xem chi tiết một revision
kubectl rollout history deployment/checkout-api --revision=6

# Quay về revision đã chọn sau khi xác minh tương thích
kubectl rollout undo deployment/checkout-api --to-revision=6

# Theo dõi rollout phục hồi
kubectl rollout status deployment/checkout-api --timeout=8m
```

`kubectl rollout undo` thay Pod template của Deployment về revision trước; nó không tự hoàn tác database migration, message đã publish, thanh toán hoặc thay đổi ở hệ thống bên ngoài.

Nếu rollback không an toàn, dừng promote và giới hạn blast radius. Có thể tắt feature flag nếu tương thích dữ liệu, giữ traffic ở mức hiện tại, sửa config, phát hành hotfix hoặc migration forward. Ghi decision và evidence thay vì chỉ sửa tag image.

## 14. Ví dụ thực hành: rollout checkout-api bị stalled

Giả sử `checkout-api` có 4 replicas, Rolling Update với `maxSurge: 1`, `maxUnavailable: 0`, `minReadySeconds: 10` và `progressDeadlineSeconds: 420`. Bản mới dùng image digest mới và cần khoảng 2 phút để khởi động khi cache lạnh.

**Bước 1 — Theo dõi trạng thái.** Pipeline chạy `kubectl rollout status` và quan sát Deployment. Sau vài phút, `updatedReplicas` vẫn bằng 0; `metadata.generation` đã lớn hơn `status.observedGeneration` trong một khoảng ngắn.

**Bước 2 — Kiểm tra ReplicaSet và Pod.** Khi controller đã quan sát generation mới, ReplicaSet mới xuất hiện nhưng Pod Pending. `kubectl describe pod` cho thấy scheduler không tìm được node đủ memory theo resource request.

**Bước 3 — Phân biệt nguyên nhân.** Đây là vấn đề capacity/scheduling, không phải startup probe hay lỗi ứng dụng. Progress deadline chưa giúp tạo thêm tài nguyên; tăng deadline chỉ kéo dài thời gian chờ.

**Bước 4 — Khắc phục có kiểm soát.** Nhóm bổ sung node capacity hoặc điều chỉnh rollout window theo chính sách. Giữ `maxUnavailable: 0` để không chủ động giảm capacity hiện tại. Pod mới được schedule, image pull và khởi động.

**Bước 5 — Xác minh tiến triển.** Startup probe thành công, readiness đạt, Pod duy trì Ready đủ `minReadySeconds`, `availableReplicas` tăng và ReplicaSet cũ giảm dần. Theo dõi condition để xác nhận Deployment hoàn tất.

**Bước 6 — Kiểm tra ứng dụng.** Dù rollout hoàn tất, nhóm tiếp tục so sánh 5xx, p95/p99, saturation và payment reconciliation theo version. Nếu metric nghiệp vụ xấu, dừng mở rộng hoặc rollback theo compatibility runbook.

Nếu Pod Pending kéo dài vượt 420 giây và condition báo `ProgressDeadlineExceeded`, controller không tự rollback. Pipeline tạo incident/decision Hold, lưu events và artifact/config revision, rồi thực hiện bước phục hồi sau khi xác định nguyên nhân.

## 15. Checklist theo dõi rollout và progress deadline

### Trước khi rollout

- [ ] Xác định Deployment, namespace, cluster, artifact digest và revision.
- [ ] Đo startup p95/p99, image pull, init container và readiness duration.
- [ ] Chọn `progressDeadlineSeconds` có dự phòng cho khoảng không tiến triển hợp lệ.
- [ ] Kiểm tra `maxSurge`, `maxUnavailable`, `minReadySeconds` và capacity.
- [ ] Health endpoint đúng mục tiêu; readiness/liveness không tạo dependency cascade.
- [ ] Có timeout tổng ở CI/CD riêng với progress deadline.

### Trong khi rollout

- [ ] Theo dõi `metadata.generation` và `status.observedGeneration`.
- [ ] Theo dõi `updatedReplicas`, `readyReplicas`, `availableReplicas` và `unavailableReplicas`.
- [ ] Đọc condition Progressing, Available, ReplicaFailure và Events.
- [ ] Kiểm tra ReplicaSet/Pod theo từng revision khi tiến độ dừng.
- [ ] Phân biệt Pending, ImagePullBackOff, CrashLoopBackOff và readiness failure.
- [ ] So sánh desired traffic với observed traffic nếu có routing ngoài Deployment.
- [ ] Theo dõi metric ứng dụng và nghiệp vụ theo version.

### Khi deadline bị vượt

- [ ] Xác định lần progress cuối và giai đoạn đang bị chặn.
- [ ] Kiểm tra scheduling, quota, image registry, init container, probe và dependency.
- [ ] Không giả định `ProgressDeadlineExceeded` tự rollback.
- [ ] Không nhầm CLI timeout hoặc CI job timeout với controller deadline.
- [ ] Đánh giá database/message/session/key/side-effect compatibility trước rollback.
- [ ] Nếu rollback không an toàn, containment và roll-forward theo runbook.
- [ ] Ghi release decision, evidence, owner và bước xác minh sau phục hồi.

`progressDeadlineSeconds` là bộ phát hiện Deployment không có tiến triển, không phải công tắc tự rollback hay giới hạn tổng thời gian của toàn bộ release. Hãy đọc condition cùng generation, replica counts, Pod events và health check để tìm đúng giai đoạn bị chặn; sau đó kết hợp metric ứng dụng và khả năng tương thích dữ liệu trước khi chọn tiếp tục, giữ rollout, rollback hoặc roll-forward.
