# Quan sát độ trễ lập lịch, thời gian khởi động và số lần khởi động lại

Một Pod được tạo thành công chưa có nghĩa ứng dụng đã sẵn sàng phục vụ. Pod có thể chờ scheduler chọn node, chờ autoscaler cấp node mới, chờ kéo image, mount volume, chạy init container hoặc hoàn tất quá trình khởi động ứng dụng. Sau khi chạy, container còn có thể bị restart nhiều lần vì lỗi tiến trình, thiếu bộ nhớ hoặc health check không phù hợp.

Để chẩn đoán chính xác, cần quan sát riêng ba nhóm thời gian và trạng thái:

- **Độ trễ lập lịch (scheduling latency):** từ khi Pod được API server ghi nhận tới khi scheduler gán Pod vào node.
- **Thời gian khởi động (startup duration):** từ khi Pod được tạo hoặc được schedule tới khi container và ứng dụng đạt trạng thái sẵn sàng.
- **Số lần khởi động lại (restart count):** số lần container trong cùng Pod bị khởi động lại, kèm nguyên nhân và thời điểm.

Các mốc này giúp phân biệt vấn đề capacity/scheduler với image, storage, init container, cấu hình ứng dụng hoặc lỗi runtime. Nếu chỉ nhìn trạng thái tổng quát như Pending, Running hay Ready, đội vận hành dễ xử lý nhầm tầng và bỏ sót nguyên nhân gốc.

## 1. Vòng đời Pod và các mốc cần đo

Một Pod đi qua nhiều bước trước khi phục vụ traffic. Các bước có thể chồng lấn hoặc thay đổi thứ tự chi tiết tùy workload, nhưng có thể dùng chuỗi sau để tổ chức quan sát:

~~~mermaid
flowchart TD
    A[Pod object được tạo] --> B[Admission và lưu API]
    B --> C[Scheduler tìm node phù hợp]
    C -->|Chưa có node phù hợp| D[Pending / FailedScheduling]
    D --> E[Điều chỉnh capacity hoặc điều kiện]
    E --> C
    C --> F[PodScheduled và bind node]
    F --> G[Volume attach/mount, sandbox và network]
    G --> H[Kéo image và chuẩn bị container]
    H --> I[Chạy init containers]
    I --> J[Khởi động application containers]
    J --> K[Startup/readiness probes]
    K -->|Chưa sẵn sàng| K
    K -->|Đạt Ready| L[Service có thể gửi traffic]
    J --> M[Container kết thúc hoặc lỗi]
    M --> N[Restart theo restartPolicy hoặc Job controller]
    N --> J
~~~

Những mốc quan trọng trong Pod status:

| Mốc | Nguồn dữ liệu | Ý nghĩa |
| --- | --- | --- |
| Pod creation | .metadata.creationTimestamp | API server đã lưu Pod object |
| Pod scheduled | Condition PodScheduled=True, lastTransitionTime | Scheduler đã gán Pod vào node |
| Node assignment | .spec.nodeName | Node được chọn |
| Pod start time | .status.startTime | Mốc bắt đầu vòng đời Pod theo status |
| Container started | .status.containerStatuses[].state.running.startedAt | Container hiện tại bắt đầu chạy |
| Container restart | .status.containerStatuses[].restartCount | Số lần container đã restart trong Pod này |
| Last termination | .status.containerStatuses[].lastState.terminated | Kết quả lần kết thúc gần nhất |
| Containers ready | Condition ContainersReady=True | Các container cần thiết đã Ready |
| Pod ready | Condition Ready=True, lastTransitionTime | Pod đáp ứng điều kiện Ready, gồm cả readiness gates nếu có |

Init container có trạng thái riêng trong .status.initContainerStatuses[]. Không nên chỉ xem containerStatuses nếu workload có init container hoặc sidecar dạng init container.

### 1.1. Phân biệt trạng thái Pod và trạng thái container

Pod phase thường là Pending, Running, Succeeded, Failed hoặc Unknown. Đây là trạng thái tổng quát, không mô tả đủ tiến độ khởi động.

Ví dụ:

- Pod Pending có thể đang chờ scheduler, PVC, image hoặc node; cần đọc condition và Events.
- Pod Running có thể vẫn chưa Ready, vì readiness probe chưa thành công.
- Pod Running có thể chứa container CrashLoopBackOff đang chờ lần restart tiếp theo.
- Pod Succeeded thường là kết quả bình thường của Job hoàn tất.
- Pod Failed có thể do container exit, eviction hoặc deadline; cần xem reason và exit code.

CrashLoopBackOff là trạng thái chờ với backoff sau các lần container kết thúc thất bại, không phải nguyên nhân gốc. Nguyên nhân thường nằm trong log, lastState.terminated, event hoặc tín hiệu node.

## 2. Định nghĩa các khoảng thời gian

Đo thời gian nhất quán giúp so sánh workload và phát hiện bước đang chiếm nhiều thời gian.

### 2.1. Scheduling latency

Với một Pod:

~~~text
scheduling_latency =
    PodScheduled.lastTransitionTime - metadata.creationTimestamp
~~~

Khoảng này bao gồm thời gian chờ trong scheduler và thời gian cần để có node phù hợp. Nếu Cluster Autoscaler phải tạo node mới, thời gian cấp máy và node đăng ký có thể nằm trong khoảng này. Vì vậy, scheduling latency cao chưa đủ kết luận scheduler chậm.

Để tách nguyên nhân, cần xem thêm:

- Thời điểm Pod được tạo và event FailedScheduling.
- Thời điểm autoscaler quyết định scale-up.
- Thời điểm node mới được tạo và chuyển Ready.
- Thời điểm scheduler bind Pod vào node.
- Các ràng buộc CPU/memory, taint, affinity, topology và PVC.

### 2.2. Startup duration

Không có một định nghĩa startup duy nhất cho mọi hệ thống. Nên ghi rõ đang đo khoảng nào:

| Chỉ số | Công thức | Dùng để đánh giá |
| --- | --- | --- |
| Pod scheduling latency | PodScheduled time − Pod creation time | Khả năng tìm node phù hợp |
| Pod-to-container-start | Container startedAt − Pod creation time | Thời gian từ tạo Pod tới khi container chạy |
| Scheduled-to-container-start | Container startedAt − PodScheduled time | Các bước sau khi bind node: volume, sandbox, image, init |
| Pod readiness latency | Ready condition time − Pod creation time | Thời gian tới khi Pod có thể nhận traffic |
| Scheduled-to-ready | Ready condition time − PodScheduled time | Thời gian chuẩn bị sau scheduling |
| Application startup | Mốc ứng dụng tự instrument tới mốc phục vụ request | Thời gian khởi tạo bên trong tiến trình |

Với Pod có nhiều container, phải xác định lấy container nào làm mốc. Nếu application container chỉ sẵn sàng sau sidecar proxy, readiness của Pod có thể bị chi phối bởi cả hai.

Ready=True không nhất thiết có nghĩa mọi dependency nghiệp vụ đều hoạt động hoàn hảo. Nó thể hiện hợp đồng readiness mà ứng dụng đã khai báo. Cần thiết kế probe phù hợp với chức năng thực tế.

### 2.3. Restart count và restart rate

restartCount là bộ đếm số lần container đã restart trong vòng đời của một Pod object. Nó không phải tổng số lần restart của workload qua mọi Pod.

Ví dụ:

- Một Pod có container restart 5 lần rồi bị xóa.
- ReplicaSet tạo Pod mới thay thế.
- Pod mới có restartCount bắt đầu lại từ 0.

Nếu chỉ đọc restart count của Pod hiện tại, có thể bỏ qua lịch sử của Pod cũ. Muốn quan sát theo Deployment/Job, cần liên kết Pod với owner reference, ReplicaSet/Job và giữ metrics/events/log tập trung.

Restart rate là số lần restart trong một khoảng thời gian, thường dùng increase() trên counter của kube-state-metrics. Nên theo dõi cả số tuyệt đối và tỷ lệ theo số Pod/replica để phân biệt một Pod lỗi lặp lại với nhiều Pod cùng lỗi.

## 3. Đọc trực tiếp Pod status

### 3.1. Xem Pod, node và trạng thái tổng quát

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
~~~

Trong output, chú ý:

- creationTimestamp và startTime.
- spec.nodeName.
- Conditions: PodScheduled, Initialized, ContainersReady, Ready.
- containerStatuses và initContainerStatuses.
- state, lastState, restartCount, ready, imageID.
- Events ở cuối kết quả describe.

### 3.2. Trích xuất các mốc bằng JSON và jq

Ví dụ sau in thời điểm tạo Pod, schedule, Ready, node và trạng thái/restart của từng application container:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o json | jq -r '
  .metadata.creationTimestamp as $created |
  (.status.conditions[]? |
    select(.type == "PodScheduled" and .status == "True") |
    .lastTransitionTime) as $scheduled |
  (.status.conditions[]? |
    select(.type == "Ready" and .status == "True") |
    .lastTransitionTime) as $ready |
  "created=\($created)",
  "scheduled=\($scheduled // "not-scheduled")",
  "ready=\($ready // "not-ready")",
  "node=\(.spec.nodeName // "unassigned")",
  (.status.containerStatuses[]? |
    "container=\(.name) restarts=\(.restartCount) ready=\(.ready) state=\(.state) lastState=\(.lastState)")
'
~~~

Lệnh cần có jq; trường có thể vắng mặt nếu Pod chưa tới giai đoạn tương ứng. Với workload có init container, đọc thêm .status.initContainerStatuses[].

### 3.3. Xem trạng thái kết thúc gần nhất

~~~bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" finished="}{.lastState.terminated.finishedAt}{"\n"}{end}'
~~~

Các trường cần quan tâm:

- reason: ví dụ OOMKilled, Error, Completed.
- exitCode: mã thoát của tiến trình.
- finishedAt: thời điểm container kết thúc gần nhất.
- message: thông tin bổ sung nếu runtime cung cấp.
- startedAt: thời điểm container của lần chạy hiện tại bắt đầu.

lastState chỉ lưu lần kết thúc gần nhất. Muốn biết toàn bộ lịch sử, phải thu thập log và event liên tục trước khi dữ liệu cũ bị thay thế hoặc Pod bị xóa.

## 4. Events giúp giải thích vì sao Pod chờ lâu

Kubernetes Events thường cung cấp tín hiệu hữu ích theo từng bước:

| Event/reason thường gặp | Ý nghĩa có thể có |
| --- | --- |
| FailedScheduling | Không có node phù hợp: thiếu CPU/memory, taint, affinity, topology hoặc volume constraint |
| Scheduled | Pod đã được gán node |
| FailedAttachVolume / FailedMount | Volume không attach/mount được hoặc cấu hình storage sai |
| Pulling / Pulled | Đang kéo image hoặc kéo image thành công |
| Failed / ErrImagePull / ImagePullBackOff | Không lấy được image, registry/auth/tag/network có vấn đề |
| Created / Started | Container đã được tạo hoặc bắt đầu |
| Unhealthy | Startup/readiness/liveness probe thất bại |
| BackOff | Runtime đang backoff trước lần restart tiếp theo |
| Killing | Kubelet yêu cầu kết thúc container |
| Evicted | Pod bị eviction, thường liên quan node pressure hoặc policy |

Lấy Events theo namespace:

~~~bash
kubectl get events -n <namespace> \
  --sort-by=.metadata.creationTimestamp

kubectl get events -n <namespace> \
  --field-selector involvedObject.name=<pod-name> \
  --sort-by=.metadata.creationTimestamp
~~~

Events có retention ngắn và có thể được aggregate. Chúng không phải kho audit lâu dài. Nếu cần điều tra sau nhiều giờ/ngày, hãy chuyển Events tới hệ thống tập trung bằng event exporter hoặc collector tương ứng.

## 5. Quan sát scheduling latency

### 5.1. Các nguyên nhân thường gặp

**Thiếu tài nguyên request:** scheduler xét requests, không chỉ CPU/memory usage hiện thời. Node còn ít CPU usage nhưng đã hết allocatable theo requests vẫn có thể không nhận Pod mới.

**Taint và toleration:** Pod không tolerate taint sẽ không được đặt lên node đó.

**Node affinity/selector:** label không khớp làm giảm tập node đủ điều kiện.

**Pod affinity/anti-affinity:** ràng buộc đồng vị trí hoặc tránh đồng vị trí có thể làm không còn node phù hợp.

**Topology spread:** yêu cầu phân bố qua zone/hostname có thể chặn scheduling ở một failure domain dù tổng cluster còn capacity.

**PVC và volume topology:** volume chưa bind, attach chậm hoặc chỉ khả dụng ở zone cụ thể.

**Quota/admission:** Pod có thể bị từ chối trước khi được lưu; trường hợp này không tạo scheduling latency vì Pod object không tồn tại. Cần phân biệt lỗi tạo object với Pod Pending sau khi tạo.

**Autoscaler:** Pod Pending có thể khiến Cluster Autoscaler scale-up, nhưng node cần thời gian cấp máy, boot, đăng ký và chạy DaemonSet.

### 5.2. Các câu hỏi khi Pod Pending

1. Pod object đã được tạo chưa, hay request bị admission/quota từ chối?
2. PodScheduled đang False hay chưa có condition?
3. Event FailedScheduling nêu tài nguyên/ràng buộc nào?
4. Có node nào phù hợp nếu bỏ một ràng buộc cụ thể không?
5. Cluster Autoscaler có nhận diện Pod unschedulable và node group phù hợp không?
6. Node mới đã Ready chưa, DaemonSet có chạy xong không?
7. PVC đã Bound và có thể attach vào node/zone được chọn không?
8. Pod có bị giới hạn bởi quota hoặc policy của namespace không?

### 5.3. Lệnh kiểm tra node capacity và scheduler events

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl top nodes
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
~~~

kubectl top hiển thị usage gần thời điểm đo, không thay thế requests/allocatable mà scheduler dùng. Đọc phần Allocated resources trong describe node và so sánh requests với allocatable.

## 6. Quan sát thời gian khởi động

Sau khi Pod được schedule, nhiều bước vẫn có thể làm chậm startup.

### 6.1. Image pull

Image lớn, registry xa, thiếu cache trên node hoặc rate limit có thể kéo dài thời gian trước khi container bắt đầu. Theo dõi event Pulling, Pulled, ErrImagePull và ImagePullBackOff.

Các điểm kiểm tra:

- Image size và số layer.
- Registry latency, throttling và authentication.
- Image tag có tồn tại và có immutable digest không.
- Node có cache image phù hợp không.
- imagePullPolicy có phù hợp với chiến lược release không.

Không dùng tag thay đổi liên tục cho production nếu cần tái lập chính xác phiên bản. Ghim digest giúp xác định image đã chạy.

### 6.2. Volume attach và mount

Pod dùng PVC có thể chờ CSI attach/mount, provision volume hoặc đồng bộ dữ liệu. Kiểm tra PVC/PV, StorageClass, CSI controller/node plugin và event FailedMount/FailedAttachVolume.

Với volume có topology, node được scheduler chọn phải tương thích với zone và vị trí volume. Tổng capacity cluster không đảm bảo volume attach được ở mọi node.

### 6.3. Init containers

Init container chạy trước application container và có thể chạy tuần tự. Một init container chờ migration, tải dữ liệu hoặc đợi dependency sẽ làm tăng startup duration của Pod.

Theo dõi trạng thái từng init container, log và restartCount. Nếu init container thất bại, application container chưa bắt đầu; tăng thời gian readiness của application sẽ không giải quyết nguyên nhân.

### 6.4. Application initialization

Sau khi container bắt đầu, ứng dụng có thể cần:

- Đọc config và Secret.
- Khởi tạo connection pool.
- Chạy migration hoặc kiểm tra schema.
- Nạp cache/model/dữ liệu.
- Đăng ký service discovery.
- Khởi tạo worker và mở cổng phục vụ.

Instrument các mốc bên trong ứng dụng như process_started, config_loaded, dependencies_connected, server_listening và ready. Nhờ đó, có thể phân biệt container runtime chậm với ứng dụng khởi tạo chậm.

### 6.5. Startup, readiness và liveness probe

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Kubelet tiếp tục chờ trong giới hạn cấu hình; khi vượt ngưỡng sẽ restart container |
| Readiness | Container có thể nhận traffic chưa? | Pod không được xem là Ready để nhận traffic qua Service |
| Liveness | Tiến trình có cần được restart để phục hồi không? | Kubelet restart container |

Startup probe giúp ứng dụng khởi động chậm không bị liveness probe kết luận lỗi quá sớm. Readiness nên phản ánh khả năng phục vụ operation chính. Liveness không nên phụ thuộc một dịch vụ dùng chung bên ngoài nếu restart Pod không thể khắc phục dependency đó; nếu mọi Pod cùng liveness fail khi database lỗi, có thể tạo restart storm.

Ví dụ cấu hình:

~~~yaml
containers:
  - name: api
    image: example/api:1.2.0
    startupProbe:
      httpGet:
        path: /startupz
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

Các giá trị là ví dụ. Chọn failureThreshold, periodSeconds, timeoutSeconds và initialDelaySeconds theo startup time thực tế, tránh đặt quá ngắn gây restart liên tục hoặc quá dài làm phát hiện lỗi chậm.

## 7. Quan sát số lần restart và nguyên nhân

### 7.1. Các nguyên nhân thường gặp

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| OOMKilled | Container vượt memory limit hoặc node thiếu memory | lastState.terminated, memory working set, limit và node memory pressure |
| Exit code khác 0 | Ứng dụng tự kết thúc với lỗi | Log hiện tại và log previous, exit code, application metrics |
| CrashLoopBackOff | Container liên tục kết thúc, runtime áp dụng backoff | Last termination reason, exit code, log trước restart, probe events |
| Unhealthy rồi restart | Liveness/startup probe fail | Probe path, timeout, threshold, application startup và node latency |
| Evicted | Node pressure hoặc eviction policy | Node conditions, ephemeral storage, memory/disk pressure và events |
| ImagePullBackOff | Registry, credential, tag hoặc network | Events, image reference, imagePullSecret và registry status |
| CreateContainerConfigError | ConfigMap/Secret/env/volume reference sai | Pod events và spec reference |
| Init container restart | Script/init dependency lỗi hoặc chưa sẵn sàng | Init container logs/status và dependency events |

CrashLoopBackOff là waiting reason, còn OOMKilled thường là termination reason. Hai tín hiệu có thể xuất hiện cùng một Pod nhưng không cùng ý nghĩa.

### 7.2. Xem log của lần chạy trước

~~~bash
kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --previous

kubectl logs <pod-name> -n <namespace> \
  -c <container-name> --timestamps
~~~

Tham số --previous lấy log của instance container trước đó trong cùng Pod nếu runtime còn giữ. Nếu Pod đã bị xóa và tạo mới, log đó cần được lưu tập trung để truy xuất.

### 7.3. Restart count không thay thế trạng thái workload

Một Pod có restart count cao nhưng vẫn Ready có thể là lỗi đã phục hồi hoặc một lỗi lặp lại ngắn hạn. Một Pod mới có restart count bằng 0 nhưng workload vẫn có thể đang thay Pod liên tục do rollout, eviction hoặc node failure.

Theo dõi cùng lúc:

- Restart count theo container.
- Pod creation rate và Pod deletion rate.
- ReplicaSet/Job owner.
- Ready/available replica.
- Container waiting/terminated reason.
- Node condition và eviction events.

Với Deployment, phân biệt container restart bên trong Pod với việc Deployment tạo Pod mới do rollout hoặc ReplicaSet thay thế. Với Job, phân biệt restart trong cùng Pod (restartPolicy: OnFailure) với lần thử mới do Job controller tạo Pod khác (restartPolicy: Never).

## 8. Thu thập metrics bằng kube-state-metrics và Prometheus

Kubernetes API lưu trạng thái mong muốn và trạng thái quan sát được. kube-state-metrics chuyển nhiều trường object/status thành Prometheus metrics; Prometheus scrape các metrics đó để truy vấn, dashboard và alert.

Các metric thường hữu ích gồm:

| Metric | Mục đích |
| --- | --- |
| kube_pod_created | Timestamp tạo Pod |
| kube_pod_status_scheduled | Pod đã được schedule hay chưa |
| kube_pod_status_scheduled_time | Timestamp Pod được schedule, nếu phiên bản/cấu hình đang dùng cung cấp |
| kube_pod_start_time | Timestamp Pod start theo status |
| kube_pod_status_ready | Pod Ready condition |
| kube_pod_container_status_restarts_total | Counter restart của container |
| kube_pod_container_status_waiting_reason | Lý do container đang chờ |
| kube_pod_container_status_last_terminated_reason | Reason của lần termination gần nhất |
| kube_pod_container_status_last_terminated_timestamp | Timestamp lần termination gần nhất, nếu metric được expose |

Tên metric, label và mức độ ổn định có thể thay đổi theo phiên bản kube-state-metrics. Hãy kiểm tra endpoint /metrics và tài liệu của đúng phiên bản đang chạy trước khi viết dashboard/alert.

### 8.1. Tính scheduling latency từ timestamp metrics

Nếu kube-state-metrics expose cả kube_pod_created và kube_pod_status_scheduled_time, có thể xem chênh lệch timestamp cho các Pod còn được scrape:

~~~promql
kube_pod_status_scheduled_time
  - on (namespace, pod, uid)
    kube_pod_created
~~~

Kết quả là số giây từ khi tạo Pod tới khi schedule. Đây là phép đo trên các Pod còn hiện diện trong metrics; nó không tự tạo histogram lịch sử. Để tính p50/p95 theo thời gian, cần thu thập duration vào histogram bằng event processor, telemetry collector hoặc instrumentation phù hợp.

### 8.2. Tìm Pod chưa được schedule quá lâu

Nếu metric kube_pod_status_scheduled được expose với label condition, có thể lọc Pod chưa scheduled. Cú pháp selector cụ thể phụ thuộc phiên bản:

~~~promql
kube_pod_status_scheduled{condition="false"} == 1
~~~

Để cảnh báo theo tuổi Pod, kết hợp với kube_pod_created theo namespace, pod và uid, sau đó lọc các Pod có tuổi vượt ngưỡng. Không áp dụng cùng một ngưỡng cho mọi loại workload; batch job, scale-from-zero và service latency-sensitive có đặc tính khác nhau.

### 8.3. Theo dõi restart trong cửa sổ thời gian

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[15m])
)
~~~

Truy vấn này ước lượng số restart tăng trong 15 phút cho từng container. Có thể tổng hợp theo namespace hoặc workload sau khi join owner labels từ kube-state-metrics. Nếu Pod bị thay thế, series gắn với UID cũ sẽ kết thúc; cần giữ lịch sử đủ lâu để quan sát cả Pod cũ và mới.

### 8.4. Tìm container đang ở CrashLoopBackOff

~~~promql
kube_pod_container_status_waiting_reason{
  reason="CrashLoopBackOff"
} == 1
~~~

Đây là tín hiệu trạng thái hiện tại. Kết hợp với restart increase, last termination reason, Pod owner và log để xác định phạm vi. Không alert chỉ dựa trên một lần restart đơn lẻ nếu ứng dụng có cơ chế tự phục hồi hợp lệ.

### 8.5. Dùng histogram cho startup duration

Để có phân vị chính xác, nên ghi nhận mỗi lần Pod/workload startup như một observation:

~~~text
pod_scheduling_duration_seconds
pod_scheduled_to_container_start_seconds
pod_creation_to_ready_seconds
application_initialization_duration_seconds
~~~

Các metric này có thể được tạo bởi collector theo dõi Pod condition/status hoặc instrumentation của ứng dụng. Dùng histogram với label có cardinality giới hạn như cluster, namespace, workload, container, node_pool và result. Không thêm pod_uid, request ID hoặc timestamp vào label histogram lâu dài vì mỗi giá trị tạo một time series mới.

Ví dụ truy vấn p95 từ histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, namespace, workload) (
    rate(pod_creation_to_ready_seconds_bucket[15m])
  )
)
~~~

Tên metric minh họa cần được thay bằng metric thực tế của collector. Nếu collector không tạo histogram, không thể lấy p95 chính xác chỉ từ một gauge timestamp tại thời điểm hiện tại.

## 9. Correlate Pod với Deployment, node và release

Một Pod không nên được phân tích riêng lẻ nếu muốn tìm nguyên nhân ở cấp workload.

Liên kết Pod với:

- Owner reference: ReplicaSet, Deployment, StatefulSet, DaemonSet hoặc Job.
- Namespace, labels và annotations của workload.
- Node name, zone, node pool và node conditions.
- Image name/digest, application version và rollout revision.
- PVC/PV, StorageClass và CSI events.
- HPA desired/current replicas và thời điểm scale.
- Cluster Autoscaler scale-up/scale-down events.
- Application logs, traces và business metrics.

Ví dụ, nếu mọi Pod mới của một Deployment đều có scheduled-to-container-start cao trên một node pool, có thể tập trung điều tra image pull, CNI, CSI hoặc node initialization của pool đó. Nếu chỉ một image version có startup time tăng, hãy kiểm tra thay đổi dependency, migration hoặc initialization trong ứng dụng.

Khi rollout, so sánh Pod của revision cũ và mới. Đừng gộp restart count của Pod cũ vào số lần restart container của Pod mới nếu không giữ UID/owner mapping.

## 10. Dashboard và cảnh báo

Một dashboard hữu ích nên chia thành các lớp:

### 10.1. Workload overview

- Desired, updated, ready và available replicas.
- Số Pod Pending, Running, Ready và Failed.
- Pod creation/deletion rate.
- Rollout duration và thời gian đạt đủ available replicas.

### 10.2. Scheduling

- Scheduling latency p50/p95/p99 theo workload.
- Số Pod chưa schedule và tuổi của Pod Pending.
- FailedScheduling events theo reason.
- Node allocatable so với requests đã phân bổ.
- Node provisioning duration và node Ready time.
- PVC pending/attach/mount duration.

### 10.3. Startup

- Pod creation-to-container-start duration.
- Scheduled-to-container-start duration.
- Pod creation-to-Ready duration.
- Image pull duration và lỗi registry.
- Init container duration/failure.
- Application initialization duration.
- Startup/readiness probe failure count.

### 10.4. Restarts

- Restart count và restart rate theo container/workload.
- Số Pod có CrashLoopBackOff.
- Số lần OOMKilled và Evicted.
- Last termination reason và exit code.
- Pod replacement rate và số ReplicaSet revision.

### 10.5. Alerting

Ví dụ nhóm cảnh báo cần cân nhắc:

| Alert | Điều kiện gợi ý | Phản ứng |
| --- | --- | --- |
| Pod scheduling chậm | Pod quan trọng chưa scheduled vượt ngưỡng thời gian theo SLO | Kiểm tra FailedScheduling, quota, node pool, topology và PVC |
| Startup duration tăng | p95 creation-to-Ready vượt baseline/SLO trong nhiều cửa sổ | So sánh image, init, probe, volume và node |
| Restart tăng đột biến | Restart rate tăng ở nhiều replica hoặc một container liên tục restart | Kiểm tra logs, termination reason, OOM và rollout |
| CrashLoopBackOff kéo dài | Container waiting reason tồn tại qua nhiều lần scrape | Kiểm tra log previous, config, dependency và probe |
| Node pressure | Memory/Disk/PID pressure hoặc eviction tăng | Kiểm tra node capacity, image filesystem và workload requests |

Ngưỡng phải dựa trên SLO và baseline của workload. Alert nên yêu cầu một khoảng thời gian duy trì để tránh nhiễu do một Pod khởi động chậm đơn lẻ, nhưng không được trì hoãn quá lâu với workload quan trọng.

## 11. Chẩn đoán theo triệu chứng

| Triệu chứng | Tầng nghi ngờ đầu tiên | Bằng chứng tiếp theo |
| --- | --- | --- |
| Pod Pending, chưa có node | Scheduler/capacity/constraint | FailedScheduling, requests, taints, affinity, quota |
| Pod Pending trong lúc CA scale-up | Node provisioning | Autoscaler events, cloud instance, node registration, DaemonSet |
| Pod đã scheduled nhưng chưa start | Kubelet/runtime/storage/network/image | FailedMount, image pull, sandbox/CNI, node conditions |
| Init container chạy lâu | Init logic/dependency | Init logs, restart count, external service latency |
| Container start nhanh nhưng Ready chậm | Application startup/probe/dependency | Startup milestones, readiness logs, dependency calls |
| Ready rồi liên tục restart | Runtime/application/probe | lastState, exit code, OOMKilled, liveness events |
| Restart count thấp nhưng Pod thay liên tục | Controller/rollout/eviction | Owner references, ReplicaSet revision, deletion reason, node events |
| Nhiều workload cùng khởi động chậm | Shared infrastructure | Registry, DNS, CNI, CSI, node pool, control plane |

### 11.1. Runbook cho Pod Pending

1. Xác nhận Pod object đã tồn tại và ghi lại creation timestamp.
2. Kiểm tra PodScheduled condition.
3. Đọc event FailedScheduling và xác định constraint cụ thể.
4. So sánh requests với node allocatable, quota và topology.
5. Kiểm tra autoscaler/node group nếu thiếu node.
6. Kiểm tra PVC và volume topology.
7. Sau khi sửa nguyên nhân, xác nhận Pod được schedule và đo lại latency.

### 11.2. Runbook cho startup chậm

1. Lấy creation, scheduled, container started và Ready timestamps.
2. Xác định phần thời gian lớn nhất: trước scheduling hay sau scheduling.
3. Đọc events theo thứ tự thời gian.
4. Kiểm tra image pull, volume mount, init containers và CNI.
5. Đọc startup/readiness probe failures.
6. Đối chiếu application initialization logs/traces.
7. So sánh với Pod cùng workload trên node/image version khác.

### 11.3. Runbook cho restart tăng

1. Xác định container và Pod UID có restart.
2. Đọc restartCount, lastState.terminated.reason, exit code và finishedAt.
3. Lấy log bằng kubectl logs --previous.
4. Kiểm tra OOM, CPU throttling, node pressure và eviction.
5. Kiểm tra probe configuration và dependency latency.
6. So sánh thời điểm restart với rollout/config change.
7. Xác nhận restart rate giảm sau khi sửa nguyên nhân và Pod Ready ổn định.

## 12. Các sai lầm khi diễn giải số liệu

- **Coi Pending đồng nghĩa scheduler chậm.** Pod có thể chờ quota, PVC hoặc node mới; cần đọc event và condition.
- **Dùng thời điểm container start làm thời điểm Pod Ready.** Ứng dụng còn có thể khởi tạo và chạy readiness probe.
- **Dùng Ready timestamp như thời điểm người dùng chắc chắn truy cập được.** EndpointSlice và proxy/network propagation có thể có độ trễ riêng.
- **Coi Running là Ready.** Pod Running nhưng container chưa sẵn sàng vẫn có thể không nhận traffic.
- **Coi CrashLoopBackOff là nguyên nhân.** Đây là trạng thái backoff; xem termination reason và logs để tìm nguyên nhân.
- **Coi restartCount là tổng lịch sử workload.** Counter thuộc một container trong một Pod object; Pod mới bắt đầu lại.
- **Nhầm Pod replacement với container restart.** Rollout, eviction và node failure có thể tạo Pod mới mà restartCount của Pod mới bằng 0.
- **Chỉ nhìn log hiện tại.** Dùng --previous và centralized logging để lấy log của lần chạy trước.
- **Dựa vào Events lâu sau sự cố.** Events có retention ngắn; cần export nếu cần lịch sử dài.
- **Dùng kubectl top để kết luận scheduler còn capacity.** Scheduler dựa trên requests và allocatable, không chỉ usage hiện tại.
- **Dùng gauge timestamp để tính percentile lịch sử.** Muốn p95/p99 đáng tin cậy, cần ghi duration thành histogram.
- **Thêm Pod UID làm label metrics dài hạn.** Cardinality tăng nhanh; giữ UID trong logs/traces hoặc event store.
- **Alert mọi restart đơn lẻ.** Một lần restart có thể tự phục hồi; nên alert theo rate, mức độ và ảnh hưởng workload.
- **Liveness probe gọi dependency ngoài.** Dependency lỗi có thể làm mọi Pod restart đồng loạt và mở rộng sự cố.

## 13. Thực hành instrumentation và quan sát

### Bài 1: Đo scheduling latency

Tạo một Deployment trong namespace lab. Ghi creationTimestamp, PodScheduled.lastTransitionTime và node được chọn. Sau đó giới hạn CPU requests hoặc thêm taint trong môi trường thử nghiệm để Pod phải chờ.

Trả lời:

- Scheduling latency tăng bao nhiêu?
- Event nào giải thích thời gian chờ?
- Cluster Autoscaler có tham gia không?

### Bài 2: Đo các pha startup

Triển khai image có kích thước khác nhau và một init container có thời gian chạy biết trước. Ghi thời điểm Pod create, schedule, container start và Ready. So sánh Pod trên node đã cache image với node mới.

Trả lời: Pha nào đóng góp nhiều nhất vào startup duration?

### Bài 3: Phân biệt restart và Pod replacement

Tạo container lab tự thoát sau một khoảng thời gian với restartPolicy: Always. Quan sát restartCount và lastState. Sau đó xóa Pod để controller tạo Pod mới, so sánh UID và restartCount.

Trả lời: Vì sao restart count của Pod mới không thể hiện các lần restart của Pod cũ?

### Bài 4: Phân tích OOMKilled và CrashLoopBackOff

Trong namespace lab, cấu hình memory limit thấp cho một workload thử nghiệm. Quan sát reason, exit code, restart count và log previous. Sau đó sửa memory request/limit hoặc mức sử dụng ứng dụng và xác nhận.

### Bài 5: Xây dashboard

Thu thập kube-state-metrics và tạo dashboard cho scheduling, startup, readiness, restart và waiting reason. Tạo histogram duration từ collector hoặc instrumentation để xem p50/p95.

Trả lời: Metric nào là timestamp gauge, metric nào là counter và metric nào cần histogram?

## 14. Checklist vận hành

- [ ] Pod creation timestamp và PodScheduled transition time có được thu thập không?
- [ ] Đã tách scheduling latency khỏi node provisioning và các bước startup sau bind chưa?
- [ ] Có theo dõi container startedAt, init container và Pod Ready time không?
- [ ] Startup duration có định nghĩa rõ điểm bắt đầu/kết thúc không?
- [ ] Pod owner, node, zone, image digest và rollout revision có thể correlate không?
- [ ] Events có được export trước khi hết retention không?
- [ ] Restart count có được theo dõi cùng last termination reason, exit code và log previous không?
- [ ] Đã phân biệt container restart với Pod replacement/rollout chưa?
- [ ] Có metric cho OOMKilled, CrashLoopBackOff, Evicted và probe failures không?
- [ ] Kube-state-metrics metrics có đúng với phiên bản đang cài không?
- [ ] Duration có được ghi thành histogram nếu cần p50/p95/p99 không?
- [ ] Labels metrics có cardinality giới hạn không?
- [ ] Alert có gắn với SLO/baseline và tránh nhiễu do restart đơn lẻ không?
- [ ] Liveness có tránh phụ thuộc shared dependency ngoài khả năng phục hồi bằng restart không?
- [ ] Có runbook riêng cho Pending, startup chậm và restart tăng không?
- [ ] Đã diễn tập lỗi scheduler capacity, image pull, volume mount, OOM và probe chưa?

Người học nắm vững chủ đề khi có thể đọc Pod conditions/status để tính scheduling latency, phân rã startup duration thành các pha có thể điều tra và phân biệt restart container với việc controller tạo Pod mới. Mục tiêu là dùng timestamp, Events, metrics và logs để xác định đúng tầng gây chậm hoặc restart, sau đó theo dõi hiệu quả khắc phục ở cấp workload và cluster.
