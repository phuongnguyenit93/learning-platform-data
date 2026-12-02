# Deployment không tiến triển hoặc có Pod cũ không kết thúc

Trong Kubernetes, **Deployment** mô tả trạng thái mong muốn của ứng dụng; Deployment controller điều phối các **ReplicaSet**, còn ReplicaSet duy trì số **Pod** tương ứng. Khi thay đổi image, cấu hình Pod template hoặc chạy `kubectl rollout restart`, Kubernetes cố gắng đưa workload sang phiên bản mới theo chiến lược cập nhật. Một rollout chậm có thể là cơ chế bảo vệ tính sẵn sàng, nhưng cũng có thể phản ánh lỗi tạo Pod, lập lịch, khởi động, probe hoặc kết thúc Pod.

Bài này thuộc phần **Chẩn đoán workload** trong hành trình vận hành Kubernetes: từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là dựa trên **trạng thái mong muốn so với trạng thái thực tế** để xác định nơi rollout bị chặn, sửa đúng nguyên nhân và kiểm tra lại một cách an toàn.

## 1. Nhận diện chính xác hiện tượng

Hai biểu hiện thường bị gộp làm một nhưng cần xử lý khác nhau:

| Biểu hiện | Điều đang xảy ra | Bằng chứng nên kiểm tra |
| --- | --- | --- |
| Deployment chưa hoàn tất rollout | ReplicaSet mới chưa đạt đủ số Pod đã cập nhật và **Available** theo yêu cầu | `kubectl rollout status`, `kubectl describe deployment`, Pod mới, event |
| Pod cũ vẫn `Running` và ReplicaSet cũ còn `DESIRED > 0` | Controller có thể đang **giữ Pod cũ để bảo đảm khả dụng** vì Pod mới chưa sẵn sàng | Số replica của ReplicaSet cũ/mới, `maxSurge`, `maxUnavailable`, readiness |
| ReplicaSet cũ đã giảm `DESIRED` về `0`, Pod cũ vẫn `Terminating` | Pod đã được yêu cầu xóa nhưng quá trình termination chưa hoàn tất | `deletionTimestamp`, `finalizers`, event, node/kubelet, vòng đời tiến trình |
| Pod mang nhãn ứng dụng vẫn chạy nhưng không thuộc ReplicaSet của Deployment | Pod có thể thuộc workload khác, là Pod tạo thủ công hoặc bị orphan | `metadata.ownerReferences`, tên ReplicaSet, selector thực tế |

**Lưu ý:** ReplicaSet cũ còn tồn tại dưới dạng đối tượng với `DESIRED=0` thường là bình thường vì Deployment giữ lịch sử phiên bản để rollback. Không xóa ReplicaSet chỉ vì nó xuất hiện trong `kubectl get rs`. Trạng thái hiển thị `Terminating` của Pod là thông tin từ quá trình xóa (thường có `deletionTimestamp`), không phải một `status.phase` độc lập của Kubernetes.

### Cơ chế RollingUpdate ảnh hưởng đến Pod cũ

Deployment mặc định dùng chiến lược `RollingUpdate`:

- `maxSurge`: số Pod được phép tạo **vượt** số replica mong muốn trong quá trình cập nhật; phần trăm được làm tròn lên.
- `maxUnavailable`: số Pod tối đa có thể **không sẵn sàng** trong quá trình cập nhật; phần trăm được làm tròn xuống.
- `minReadySeconds`: thời gian Pod phải duy trì trạng thái Ready liên tục trước khi được tính là Available.
- `progressDeadlineSeconds`: thời hạn để controller nhận thấy tiến triển; khi quá hạn có thể ghi điều kiện `Progressing=False` với reason `ProgressDeadlineExceeded`. Nó **không tự rollback** hay tự ngừng controller thử điều phối.

Ví dụ `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`: khi rollout, số Pod có thể tăng lên 4, nhưng phải giữ đủ 3 Pod khả dụng. Nếu Pod mới liên tục `Pending` hoặc `Ready=False`, controller có thể tiếp tục giữ cả 3 Pod cũ. Đây là lý do quan trọng khiến một Deployment nhìn như “không chịu xóa Pod cũ”.

Đừng đánh đồng thời hạn `--timeout=60s` của lệnh `kubectl rollout status` với `progressDeadlineSeconds` bên trong Deployment: một giá trị là thời gian chờ của **client**, giá trị kia là điều kiện tiến triển do **controller** theo dõi. Với Deployment đã `paused`, controller không áp dụng kiểm tra quá hạn tiến triển trong thời gian tạm dừng.

## 2. Quy trình chẩn đoán từ trên xuống

Giả sử namespace là `demo`, Deployment là `web`; thay bằng giá trị thực trong cluster:

```bash
NS=demo
DEP=web

# 1) Xem mục tiêu, trạng thái rollout và cấu hình chi phối cập nhật.
kubectl -n "$NS" get deployment "$DEP" -o wide
kubectl -n "$NS" rollout status deployment/"$DEP" --timeout=60s
kubectl -n "$NS" describe deployment "$DEP"
kubectl -n "$NS" get deployment "$DEP" -o yaml

# 2) Đọc selector từ Deployment; không đoán selector theo tên workload.
kubectl -n "$NS" get deployment "$DEP" -o jsonpath='{.spec.selector.matchLabels}{"\n"}'

# 3) So sánh ReplicaSet mới/cũ và Pod, kiểm tra owner cùng nhãn.
kubectl -n "$NS" get replicasets -o wide
kubectl -n "$NS" get pods -o wide --show-labels
kubectl -n "$NS" get events --sort-by=.lastTimestamp

# 4) Chọn đúng một Pod mới bị lỗi và một Pod cũ còn tồn tại để điều tra.
kubectl -n "$NS" describe pod <pod-moi>
kubectl -n "$NS" get pod <pod-cu> -o yaml
```

Trong ví dụ lệnh, `<pod-moi>` và `<pod-cu>` là chỗ cần thay bằng tên thực tế; không nhập nguyên dấu `< >` vào shell. Để lọc chỉ workload cần điều tra, lấy **đúng selector** từ `.spec.selector` (bao gồm `matchExpressions` nếu có), rồi sử dụng `kubectl get pod -l 'app=web'` khi selector thực tế tương đương `app=web`. Danh sách toàn namespace hữu ích để thấy Pod phụ thuộc và tránh nhầm Pod có nhãn giống nhau.

Nếu chưa có quyền xem đối tượng, kiểm tra quyền RBAC của chính người vận hành trước:

```bash
kubectl auth can-i get deployments -n demo
kubectl auth can-i list pods -n demo
kubectl auth can-i get events -n demo
```

Không kết luận “không có Pod/event” khi lệnh thực tế trả `Forbidden`.

### Những chỉ số quan trọng trong Deployment

| Thuộc tính | Ý nghĩa khi chẩn đoán |
| --- | --- |
| `metadata.generation` và `status.observedGeneration` | Nếu `observedGeneration` nhỏ hơn `generation`, controller chưa ghi nhận bản spec mới; trạng thái đang xem có thể còn cũ |
| `spec.replicas` | Số Pod mong muốn hiện tại; có thể chịu tác động của HPA hoặc công cụ quản lý cấu hình |
| `status.updatedReplicas` | Số Pod thuộc template mới |
| `status.readyReplicas` / `status.availableReplicas` | Số Pod Ready / Available; `minReadySeconds` có thể khiến hai số khác nhau |
| `status.unavailableReplicas` | Phần replica mong muốn chưa Available |
| `status.conditions` | `Progressing`, `Available`, `ReplicaFailure` cùng `reason` và `message` giúp xác định nút thắt |
| `spec.paused` | Nếu `true`, rollout đang tạm dừng; phải quyết định thời điểm `resume` |

Kiểm tra điều kiện mà không phải đọc toàn bộ YAML:

```bash
kubectl -n "$NS" get deployment "$DEP" \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{" message="}{.message}{"\n"}{end}'
kubectl -n "$NS" rollout history deployment/"$DEP"
```

`Available=True` **không đồng nghĩa** bản cập nhật mới đã hoàn tất: Deployment vẫn có thể đang phục vụ bằng Pod cũ. Luôn đối chiếu `updatedReplicas`, `availableReplicas`, ReplicaSet cũ và kết quả `rollout status`.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[Deployment rollout chưa hoàn tất] --> B{ReplicaSet mới tạo được Pod?}
    B -->|Không| C[Kiểm tra FailedCreate, quota, admission, replica, pause]
    B -->|Có| D{Pod mới có Available?}
    D -->|Không| E[Đọc Pod conditions, events, logs, probes và scheduling]
    D -->|Có| F{Pod cũ còn tồn tại?}
    F -->|ReplicaSet cũ vẫn cần replica| G[Đối chiếu strategy và mức khả dụng]
    F -->|Pod đang Terminating| H[Kiểm tra finalizer, shutdown và node]
    F -->|Không| I[Kiểm tra trạng thái rollout hoàn tất]
    C --> J[Sửa nguyên nhân rồi quan sát reconcile]
    E --> J
    G --> J
    H --> J
    J --> A
```

## 3. Khi Pod mới không được tạo hoặc không được lập lịch

Deployment có thể báo `ReplicaFailure=True` với reason như `FailedCreate`; hoặc ReplicaSet mới được tạo nhưng Pod mắc kẹt ở `Pending`.

| Dấu hiệu / event thường gặp | Nguyên nhân cần xác minh | Hướng xử lý |
| --- | --- | --- |
| `FailedCreate`, `exceeded quota` | Namespace vượt `ResourceQuota` về Pod/CPU/memory | `kubectl describe resourcequota -n <ns>`; giảm yêu cầu tài nguyên hợp lý hoặc bổ sung quota qua quy trình vận hành |
| `FailedCreate`, lỗi admission | Validating/mutating webhook, policy hoặc cấu hình Pod không hợp lệ | Đọc message ReplicaSet/event và sửa manifest theo policy; kiểm tra webhook nếu được giao quyền |
| `FailedScheduling: Insufficient cpu/memory` | Node không đủ tài nguyên theo **requests** | Kiểm tra requests/limits, capacity/allocatable và node; tăng capacity hoặc điều chỉnh yêu cầu có kiểm chứng |
| `untolerated taint`, `node affinity`, `pod affinity/anti-affinity` | Constraints không có node phù hợp | So sánh `nodeSelector`, affinity, tolerations, topology spread và nhãn/taint node |
| `unbound immediate PersistentVolumeClaims` | PVC chưa được bind hoặc lớp lưu trữ không cấp volume | Xem `kubectl describe pvc`, StorageClass, PV và CSI event |
| Pod không có dù `replicas > 0` | Deployment `paused`, selector/cấu hình không phù hợp, controller chưa quan sát spec | Xem `spec.paused`, generations, conditions và `kubectl describe rs` |

Lệnh kiểm tra theo nhánh:

```bash
kubectl -n "$NS" describe replicaset <replicaset-moi>
kubectl -n "$NS" describe pod <pod-pending>
kubectl -n "$NS" get resourcequota,limitrange
kubectl -n "$NS" get pvc
kubectl get nodes -o wide
kubectl describe node <node-phu-hop>
kubectl -n "$NS" get hpa
```

`kubectl top nodes` và `kubectl top pods -n "$NS"` (khi Metrics Server hoạt động) giúp quan sát mức sử dụng, nhưng scheduler quyết định chủ yếu bằng **requests và allocatable**, không chỉ CPU/RAM đang dùng. Nếu Deployment bị HPA quản lý, kiểm tra giá trị replicas thực tế và mục tiêu HPA trước khi scale thủ công: autoscaler có thể điều chỉnh lại.

Ví dụ cụ thể: Deployment có 3 replica, `maxSurge: 1`, `maxUnavailable: 0`. Pod mới yêu cầu thêm `500m` CPU nhưng mọi node đều thiếu CPU có thể cấp phát. Pod mới `Pending`; 3 Pod cũ vẫn chạy vì controller phải duy trì tối thiểu 3 Pod Available. Cách xử lý ưu tiên là tạo khả năng lập lịch cho Pod mới. Chỉ cân nhắc tăng `maxUnavailable` sau khi xác nhận hệ thống chấp nhận giảm số instance phục vụ trong thời gian rollout.

## 4. Khi Pod mới đã chạy nhưng không Available

Pod `Running` chưa chắc `Ready`. Readiness probe thất bại có thể giữ rollout đứng yên dù tiến trình ứng dụng vẫn hoạt động.

```bash
kubectl -n "$NS" describe pod <pod-moi>
kubectl -n "$NS" logs <pod-moi> -c <container-name> --tail=200
kubectl -n "$NS" logs <pod-moi> -c <container-name> --previous --tail=200
kubectl -n "$NS" get pod <pod-moi> -o jsonpath='{.status.containerStatuses}{"\n"}'
```

`--previous` đặc biệt hữu ích khi container vừa restart; có thể không có log trước đó nếu container chưa từng restart. Nếu Pod có nhiều container, chọn đúng `-c` vì init container, sidecar và container chính có thể mang các lỗi khác nhau.

| Trạng thái | Kiểm tra và biện pháp |
| --- | --- |
| `ImagePullBackOff` / `ErrImagePull` | Image/tag, registry endpoint, credentials của `imagePullSecrets`, quyền truy cập registry, DNS/proxy/network egress của node |
| `CrashLoopBackOff` | Exit code, log lần chạy trước, command/args, environment, ConfigMap/Secret, OOMKilled, startup/liveness probe |
| `Running` nhưng `Ready=False` | `readinessProbe` gọi đúng path/port chưa, app đã mở cổng chưa, phụ thuộc DB/DNS/Service/NetworkPolicy có hoạt động không |
| Pod Ready rồi lại NotReady | CPU/memory pressure, lỗi phụ thuộc, probe quá nhạy, GC pause hoặc lỗi ứng dụng không ổn định |
| `ContainerCreating` kéo dài | Mount volume, CSI, image pull, CNI hoặc trạng thái node; message/event sẽ chỉ điểm cụ thể |

**Phân biệt probe:** readiness quyết định Pod có được nhận traffic qua Service và được tính Ready hay không; liveness có thể kích hoạt restart container; startup probe giúp ứng dụng khởi động chậm tránh bị liveness xử lý quá sớm. Đừng xóa probe để “ép rollout xanh”; hãy sửa health endpoint hoặc các tham số `initialDelaySeconds`, `timeoutSeconds`, `periodSeconds`, `failureThreshold` dựa trên thời gian khởi động quan sát được.

Nếu health endpoint phụ thuộc vào database hoặc API bên ngoài, lỗi network/DNS/NetworkPolicy cũng có thể là nguyên nhân thực sự. Dùng log ứng dụng, event và các lệnh kiểm tra kết nối được phép trong môi trường để phân biệt lỗi app và lỗi hạ tầng.

## 5. Khi Pod cũ không kết thúc

Trước hết xác định **Pod cũ còn được ReplicaSet mong muốn duy trì hay đã nhận yêu cầu xóa**.

```bash
kubectl -n "$NS" get replicasets -o wide
kubectl -n "$NS" get pod <pod-cu> \
  -o jsonpath='{.metadata.name}{" owner="}{.metadata.ownerReferences[*].name}{" deleting="}{.metadata.deletionTimestamp}{" finalizers="}{.metadata.finalizers}{"\n"}'
kubectl -n "$NS" describe pod <pod-cu>
kubectl -n "$NS" get pod <pod-cu> -o yaml
```

### Trường hợp A: Pod cũ vẫn Running, chưa được yêu cầu xóa

Nếu ReplicaSet cũ vẫn có `DESIRED > 0`, việc giữ Pod cũ có thể hoàn toàn phù hợp `maxUnavailable` và mức Available của phiên bản mới. Ưu tiên sửa Pod mới, khắc phục capacity hoặc cấu hình update strategy, rồi để controller tự thu hẹp ReplicaSet cũ. Không nên xóa Pod cũ thủ công khi chưa hiểu availability budget và nguyên nhân Pod mới chưa sẵn sàng.

Nếu Pod cũ không có owner tương ứng ReplicaSet đang được Deployment quản lý, kiểm tra ownerReferences và lịch sử tạo Pod. Đối tượng “trông giống Pod cũ” có thể không thuộc rollout hiện tại; cần xử lý theo đúng controller sở hữu nó.

### Trường hợp B: Pod cũ đang Terminating quá lâu

Khi Pod bị xóa, API đánh dấu `deletionTimestamp`, kubelet trên node xử lý vòng đời termination: chạy hook `preStop` nếu cấu hình, gửi tín hiệu dừng cho container, chờ trong `terminationGracePeriodSeconds`, rồi buộc dừng nếu còn chạy. Một số môi trường cần thêm thời gian để tháo volume, dọn networking hoặc hoàn thành các bước cleanup. Kiểm tra:

1. **Thời điểm xóa và grace period:** `deletionTimestamp`, `terminationGracePeriodSeconds`, event Pod và thời gian `Terminating` thực tế.
2. **Ứng dụng và hook `preStop`:** có treo khi drain kết nối, flush công việc hoặc gọi dependency không phản hồi không; hook tiêu tốn thời gian trong ngân sách termination.
3. **`metadata.finalizers`:** nếu có, tài nguyên có thể đang chờ một controller hoàn thành cleanup. Xác minh chủ sở hữu finalizer và log/controller có trách nhiệm.
4. **Node/kubelet:** `kubectl get node`, `kubectl describe node` có báo `NotReady`, unreachable, pressure hoặc mất kết nối không. Một Pod trên node mất liên lạc có thể tồn tại lâu trong API ngay cả khi controller đã yêu cầu xóa.
5. **Volume và CSI:** event có lỗi unmount/detach hoặc storage driver không phản hồi không; đặc biệt quan trọng với ứng dụng ghi dữ liệu.

Ví dụ cấu hình rollout và ngân sách thời gian shutdown cho một ứng dụng web:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
            timeoutSeconds: 2
```

Manifest chỉ minh họa quan hệ giữa `maxSurge`, `maxUnavailable`, `minReadySeconds`, deadline và Pod termination; cần điều chỉnh image, probe và thời gian shutdown theo ứng dụng thực. Việc nâng `terminationGracePeriodSeconds` **không** chữa được một `preStop` bị treo vô hạn hoặc node không phản hồi; phải xác định nguyên nhân trước.

### Khi nào mới cân nhắc force delete?

`kubectl delete pod <pod> --force --grace-period=0` là **biện pháp cuối cùng**. API server có thể xóa đối tượng Pod mà **không bảo đảm** tiến trình trên node mất kết nối đã dừng. Với workload có ghi dữ liệu, giữ lock hoặc không cho phép hai tiến trình cùng hoạt động, hậu quả có thể là hai bản ứng dụng chạy đồng thời và làm hỏng trạng thái. Tương tự, tự ý xóa `finalizers` có thể bỏ qua cleanup cần thiết. Chỉ thực hiện sau khi xác minh node/tiến trình, ảnh hưởng dữ liệu, người chịu trách nhiệm cleanup và phương án phục hồi.

**PDB không phải lời giải mặc định:** `PodDisruptionBudget` giới hạn các yêu cầu eviction tự nguyện qua Eviction API, nhưng rollout do Deployment/ReplicaSet điều phối không bị PDB chặn trực tiếp theo cách một lệnh `kubectl drain` có thể bị chặn. Khi thấy Pod cũ còn lại, hãy kiểm tra rollout strategy và readiness trước; chỉ phân tích PDB nếu thao tác liên quan eviction/drain.

## 6. Sửa nguyên nhân và chọn hành động phục hồi

| Tình huống đã xác minh | Hành động phù hợp | Điều cần cân nhắc |
| --- | --- | --- |
| Manifest mới có lỗi image, port, probe hoặc environment | Sửa cấu hình tại nguồn triển khai (GitOps/CI/CD/Helm), áp dụng lại và theo dõi ReplicaSet mới | Tránh chỉnh tay live object nếu hệ thống quản lý sẽ ghi đè |
| Phiên bản mới lỗi và cần quay về bản đã hoạt động | Kiểm tra `rollout history`, rồi dùng `kubectl rollout undo deployment/<name>` khi revision cũ còn khả dụng | Xác minh tương thích DB/schema và trạng thái ứng dụng trước rollback |
| Không đủ khả năng lập lịch do `maxSurge` | Tăng capacity, giảm request hợp lý hoặc cân nhắc `maxUnavailable` phù hợp SLO | Tăng `maxUnavailable` có thể giảm số replica phục vụ trong thời gian cập nhật |
| Deployment bị `paused` theo chủ ý | Sau khi kiểm tra thay đổi, `kubectl rollout resume deployment/<name>` | Xác nhận đúng Deployment và lý do pause trước khi resume |
| Pod cũ kẹt graceful shutdown | Sửa handler SIGTERM, hook, grace period hoặc sự cố node/storage | Theo dõi lưu lượng và giao dịch đang xử lý; tránh force delete ngay |
| HPA liên tục thay đổi replicas | Xem HPA target, metrics và sự kiện scale cùng thời điểm rollout | Manual scale có thể bị HPA hoặc GitOps ghi đè |

Một số thao tác hay dùng khi đã có căn cứ:

```bash
# Chỉ xem revision và nội dung thay đổi trước khi quyết định rollback.
kubectl -n "$NS" rollout history deployment/"$DEP"
kubectl -n "$NS" rollout history deployment/"$DEP" --revision=2

# Chỉ dùng nếu đã xác minh revision trước là phương án phục hồi an toàn.
kubectl -n "$NS" rollout undo deployment/"$DEP"

# Chỉ resume khi Deployment đang paused và việc tiếp tục là chủ ý.
kubectl -n "$NS" rollout resume deployment/"$DEP"
```

Đừng xóa ngẫu nhiên các Pod mới để “ép” controller thử lại nếu cấu hình gốc vẫn lỗi: ReplicaSet sẽ tạo lại Pod theo cùng template và lỗi có thể lặp vô hạn. Đồng thời tránh thay `maxUnavailable` hay scale xuống 0 để làm sạch Pod cũ mà chưa tính tác động đến khả dụng.

## 7. Xác minh đã khôi phục trạng thái mong muốn

Sau khi sửa, theo dõi cho đến khi controller quan sát generation hiện tại và rollout hoàn tất:

```bash
kubectl -n "$NS" rollout status deployment/"$DEP" --timeout=5m
kubectl -n "$NS" get deployment "$DEP" -o wide
kubectl -n "$NS" get replicasets -o wide
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" describe deployment "$DEP"
```

Tiêu chí hoàn tất thông thường:

1. `status.observedGeneration` đã bắt kịp `metadata.generation`, Deployment không bị pause ngoài dự kiến.
2. `updatedReplicas` đạt số replicas mong muốn; số Pod Ready/Available đáp ứng yêu cầu, có tính đến `minReadySeconds`.
3. ReplicaSet cũ đã về `DESIRED=0` (trừ khi có rollout/scale mới đang diễn ra), không còn Pod cũ bị kẹt `Terminating`.
4. Service vẫn có endpoint sẵn sàng, người dùng truy cập được và chỉ số lỗi/latency của ứng dụng không xấu đi.
5. Các event lỗi mới dừng xuất hiện; cảnh báo rollout, capacity, probe và node được xử lý hoặc ghi nhận có chủ sở hữu.

Với ứng dụng cần kiểm chứng end-to-end, hãy kiểm tra thêm luồng thực tế thông qua Service/Ingress và metric ứng dụng, vì `rollout status` thành công chỉ xác nhận điều kiện ở phía Kubernetes, không bảo đảm mọi chức năng kinh doanh đều đúng.

## 8. Tình huống thực hành

**Bối cảnh:** Deployment `checkout` có `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`. Sau khi đổi image, `kubectl rollout status` báo chờ; có 3 Pod phiên bản cũ `Running`, 1 Pod mới `Pending`.

**Dấu vết:** `kubectl describe pod <pod-moi>` ghi `FailedScheduling: 0/3 nodes are available: 3 Insufficient cpu`. ReplicaSet mới có `DESIRED=1, READY=0`; ReplicaSet cũ có `DESIRED=3, READY=3`.

**Phân tích:** Không có bằng chứng Pod cũ bị treo khi terminate. Pod mới không thể được lập lịch; với `maxUnavailable: 0`, controller giữ Pod cũ để tránh giảm số instance phục vụ.

**Khắc phục:** Xác minh CPU requests, node allocatable và sức chứa autoscaler. Bổ sung node hoặc chỉnh requests nếu workload có dữ liệu đo lường đủ tin cậy; tiếp tục quan sát Pod mới chuyển `Pending → Running → Ready → Available`. Khi đủ availability, controller mới lần lượt giảm ReplicaSet cũ. Nếu buộc phải triển khai trong capacity hạn chế, chỉ thay `maxUnavailable` sau khi nhóm vận hành chấp nhận khoảng giảm khả dụng theo SLO.

**Kết quả cần thu được:** rollout status thành công, `updatedReplicas=3`, Pod mới đáp ứng probe, ReplicaSet cũ `DESIRED=0`, không có Pod `Terminating` kéo dài và request qua Service vẫn thành công.

## 9. Ngăn sự cố tái diễn

- Đặt **resource requests** dựa trên mức sử dụng đo được; thử rollout với capacity dự phòng đủ cho `maxSurge`, tính cả affinity/topology và PVC.
- Thiết kế readiness/startup/liveness probe phản ánh đúng hành vi ứng dụng; kiểm tra timeouts theo thời gian khởi động thật.
- Ứng dụng phải xử lý `SIGTERM` và drain kết nối/công việc có giới hạn thời gian; đo thời gian shutdown để đặt grace period phù hợp.
- Cấu hình `progressDeadlineSeconds` lớn hơn `minReadySeconds` và đủ cho thời gian startup hợp lý; theo dõi cảnh báo `ProgressDeadlineExceeded` và tình trạng Pod `Terminating` kéo dài.
- Giữ bản triển khai có thể rollback, quản lý cấu hình qua nguồn chuẩn và triển khai từng bước khi rủi ro cao.
- Quan sát cùng lúc Deployment conditions, ReplicaSet, Pod events, node, PVC, Service endpoints và metrics: một triệu chứng ở Deployment thường bắt nguồn từ tầng thấp hơn.

### Câu hỏi tự kiểm tra

1. Vì sao ba Pod cũ có thể vẫn `Running` trong khi một Pod mới đã được tạo nhưng còn `Pending` với `maxUnavailable: 0`?
2. Dựa vào hai dữ kiện nào để phân biệt Pod cũ đang được ReplicaSet giữ lại và Pod đã nhận yêu cầu xóa nhưng kẹt `Terminating`?
3. `ProgressDeadlineExceeded` có tự rollback không? `--timeout` của `kubectl rollout status` có cùng chức năng không?
4. Vì sao force delete trên node `NotReady` có thể nguy hiểm với ứng dụng ghi dữ liệu?
5. Ngoài `kubectl rollout status` thành công, cần xác minh điều gì về Service và trải nghiệm người dùng?

### Tài liệu tham khảo chính thức

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): chiến lược RollingUpdate, điều kiện tiến triển, rollback.
- [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): trạng thái Pod, termination, tín hiệu dừng và grace period.
- [Kubernetes — Debug running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): sự kiện, logs và chẩn đoán container.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): node selector, affinity và ràng buộc scheduling.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): phân biệt disruption tự nguyện, PDB và rollout do controller quản lý.
