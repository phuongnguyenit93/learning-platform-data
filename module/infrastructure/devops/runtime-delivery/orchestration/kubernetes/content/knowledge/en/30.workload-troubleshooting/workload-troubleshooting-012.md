# Thu thập log, event, manifest và thời điểm thay đổi để tái hiện lỗi

## 1. Mục tiêu: chuyển một sự cố thoáng qua thành bằng chứng có thể kiểm chứng

Trong Kubernetes, Pod có thể bị tạo lại, chuyển node, restart hoặc biến mất sau rollout. Nếu chỉ kiểm tra trạng thái hiện tại, một sự cố đã xảy ra vài phút trước có thể không còn dấu vết rõ ràng. Ví dụ, Deployment `checkout` vừa cập nhật image, một số Pod mới liên tục restart, sau đó HPA tăng số replica. Đến lúc kỹ sư mở terminal, các Pod lỗi đã bị thay thế và lệnh `kubectl get pods` chỉ còn hiển thị Pod khỏe.

Để khắc phục sự cố workload an toàn, cần thu thập và liên kết **bốn loại bằng chứng**:

1. **Log:** Tiến trình ứng dụng/container thực sự đã làm gì và trả lỗi nào?
2. **Event:** Kubernetes ghi nhận hành động, điều kiện hoặc thất bại nào trong vòng đời đối tượng?
3. **Manifest và trạng thái đối tượng:** Hệ thống *mong muốn* những gì (`spec`), đã *quan sát* được gì (`status`), và các tài nguyên liên quan được cấu hình ra sao?
4. **Thời điểm thay đổi:** Triệu chứng bắt đầu lúc nào, xảy ra sau thay đổi image, ConfigMap, Secret, replica, policy, node hoặc dependency nào?

Kết hợp bốn lớp này giúp xây dựng giả thuyết có thể kiểm tra, tạo một kịch bản tái hiện trong môi trường kiểm soát và xác minh rằng bản sửa thật sự giải quyết nguyên nhân.

**Kết quả học tập:** Sau bài này, bạn có thể chụp bằng chứng kịp thời, phân biệt `current` và `previous` container log, đọc Event đúng ngữ cảnh, đối chiếu `spec/status` và lịch sử rollout, chuẩn hóa timeline UTC, viết bước tái hiện có điều kiện đầu vào rõ ràng và tránh làm lộ dữ liệu nhạy cảm khi chia sẻ hồ sơ sự cố.

## 2. Bốn nguồn bằng chứng bổ sung cho nhau

| Nguồn | Trả lời tốt nhất | Giới hạn cần nhớ |
| --- | --- | --- |
| **Container log** | Ứng dụng đã báo lỗi gì, trong request/thao tác nào? | Có thể bị rotate, mất sau khi Pod bị xóa; log ứng dụng không tự giải thích scheduler |
| **Kubernetes Event** | Scheduler, kubelet, controller đã ghi nhận sự kiện nào? | Không phải audit trail hoàn chỉnh; Event có thể bị gộp, cập nhật hoặc hết hạn |
| **Manifest + object status** | Cấu hình mong muốn và trạng thái đang được API Server báo cáo là gì? | Manifest hiện tại không tự chứng minh nội dung tại thời điểm xảy ra lỗi |
| **Change timeline** | Những thay đổi nào trùng thời điểm triệu chứng? | Tương quan thời gian chưa đủ để kết luận quan hệ nhân quả |

Ví dụ:

| Bằng chứng | Phát hiện |
| --- | --- |
| Log của container trước restart | `ERROR: required setting PAYMENT_ENDPOINT is empty` |
| Event của Pod | `BackOff restarting failed container` |
| Deployment/Pod spec | Container image vừa đổi thành `checkout:1.8.4` và thiếu cấu hình cần thiết |
| Timeline rollout | ReplicaSet mới xuất hiện hai phút trước khi số lỗi 5xx tăng |

Từ đây có thể đặt giả thuyết: *phiên bản mới yêu cầu một biến cấu hình không được khai báo*. Cần thử lại trong staging với chính image/config đã xác minh trước khi khẳng định nguyên nhân.

### 2.1. Luồng điều tra

```mermaid
flowchart TD
  A["Phát hiện lỗi hoặc SLO giảm"] --> B["Xác định cluster, namespace,<br/>workload, khoảng thời gian"]
  B --> C["Chụp log hiện tại / trước restart"]
  B --> D["Chụp Pod / workload Events"]
  B --> E["Chụp manifest, spec/status,<br/>ReplicaSet và phụ thuộc"]
  C --> F["Chuẩn hóa mốc UTC + Pod UID"]
  D --> F
  E --> F
  F --> G["Đối chiếu rollout, GitOps,<br/>audit log và thay đổi hạ tầng"]
  G --> H["Giả thuyết và điều kiện tái hiện"]
  H --> I["Tái hiện có kiểm soát trong lab/staging"]
  I --> J["Sửa nguyên nhân, xác minh bằng<br/>log, event, trạng thái và metric"]
```

Không có loại bằng chứng nào tự đủ để kết luận. Ví dụ `BackOff` là biểu hiện kubelet đang thử khởi động lại container, còn nguyên nhân có thể nằm trong log ứng dụng, image, volume, probe hoặc dependency.

## 3. Khoanh vùng sự cố trước khi thu thập

### 3.1. Xác định đúng ngữ cảnh cluster

Các lệnh dưới đây minh họa một Deployment `checkout` trong namespace `shop-prod`. Thay tên theo hệ thống thực, và kiểm tra quyền truy cập trước khi chạy:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace shop-prod
kubectl -n shop-prod get deployment checkout -o wide
kubectl -n shop-prod get pods -l app=checkout -o wide
```

Phải ghi lại ít nhất: **cluster/context, namespace, workload, tên Pod, Pod UID, node, image/phiên bản và cửa sổ thời gian**. Nhiều cluster có cùng namespace và cùng tên Deployment; nếu thiếu cluster thì bằng chứng dễ bị gán nhầm.

Pod name có thể thay đổi sau rollout, còn **`metadata.uid`** định danh một đời Pod cụ thể. ReplicaSet/Deployment cũng có UID riêng. Không dùng mỗi tên Pod để nối một Event hoặc log đã lưu lâu với Pod hiện tại khi đối tượng đã bị tạo lại.

### 3.2. Ghi nhận thời gian và tác động

Ghi thời điểm bắt đầu/khôi phục theo UTC (ISO 8601 hoặc RFC 3339) và loại triệu chứng:

- Lỗi `CrashLoopBackOff`, `ImagePullBackOff`, `Pending` hay Pod `Running` nhưng `NotReady`?
- Deployment đang rollout, thiếu replica khả dụng hay HPA đang thay đổi desired replicas?
- Người dùng nhận 5xx, timeout, latency tăng, message queue bị dồn hay batch Job thất bại?
- Lỗi xảy ra với mọi Pod hay chỉ một image version, node, availability zone hoặc phiên bản ứng dụng?

Đặt cửa sổ thu thập gồm cả **trước khi phát hiện, trong lúc lỗi và sau khắc phục**. Ví dụ: nếu hệ thống báo động lúc `10:15 UTC`, kiểm tra từ `10:00 UTC` để tìm thay đổi sớm hơn. Đừng mặc định mốc "lúc tôi xem dashboard" là thời điểm lỗi bắt đầu.

## 4. Thu thập log: đúng Pod, container và vòng đời

### 4.1. Log hiện tại

`kubectl logs` đọc log container qua Kubernetes API/kubelet. Với Pod một container:

```bash
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  --timestamps --since=30m --tail=300
```

Với Pod nhiều container, chỉ rõ container để tránh đọc nhầm sidecar:

```bash
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 \
  -o jsonpath='{.spec.containers[*].name}'

kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --timestamps --since=30m --tail=300
```

Các lựa chọn hữu ích:

| Tham số | Tác dụng | Lưu ý |
| --- | --- | --- |
| `-c <container>` | Chọn container | Thiết yếu nếu có app container và sidecar |
| `--timestamps` | Hiển thị timestamp của từng dòng | Giúp nối log với Event/rollout; kiểm tra timezone |
| `--since=30m` | Lọc log gần đây theo khoảng thời gian tương đối | Khoảng phụ thuộc thời điểm chạy lệnh |
| `--since-time=...` | Lọc từ mốc RFC 3339 cố định | Dùng khi nhiều người cùng điều tra cùng cửa sổ |
| `--tail=300` | Hạn chế số dòng | Có thể bỏ sót lỗi trước đó; điều chỉnh theo tình huống |
| `-f` | Theo dõi log mới | Chỉ quan sát từ lúc kết nối, không thay snapshot lịch sử |
| `--previous` | Log của *lần chạy container trước đó* | Chỉ có nếu runtime/kubelet còn giữ log của instance trước |

Ví dụ dùng mốc UTC:

```bash
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --timestamps --since-time=2026-11-29T10:00:00Z
```

Mốc thời gian ở đây chỉ minh họa; chọn mốc phù hợp với sự cố thực tế.

### 4.2. Log trước khi container restart

Đối với `CrashLoopBackOff`, phần hữu ích nhất thường nằm trong **log của container trước khi exit**:

```bash
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --previous --timestamps --tail=500

kubectl -n shop-prod describe pod checkout-7db6cc9d8b-abc12
```

Trong `describe pod`, chú ý `Last State`, `Reason`, `Exit Code`, `Started`, `Finished` và `Restart Count`. Ví dụ, `Reason: OOMKilled` có giá trị chẩn đoán khác `Exit Code: 1` do ứng dụng tự thoát. Exit code và log cần diễn giải trong ngữ cảnh container cụ thể.

**Giới hạn:** `--previous` thường chỉ xem được log của *instance container ngay trước hiện tại*, không phải kho lịch sử vô hạn các lần restart. Nếu Pod bị xóa, node bị thay thế, log bị rotate hoặc runtime đã dọn, log cũ có thể không còn trong kubelet. Vì vậy:

- Thu log **ngay khi phát hiện**, trước khi rollout/scale xóa Pod cũ nếu có thể.
- Dùng hệ thống log tập trung có retention phù hợp để tra cứu nhiều đời Pod.
- Ghi lại Pod UID, container name, image/container ID nếu cần phân biệt các instance.
- Không suy rằng "không tìm thấy log" nghĩa là "ứng dụng không chạy" hoặc "không có lỗi".

### 4.3. Thu log nhiều Pod nhưng không trộn mất nguồn

Với Deployment có nhiều Pod:

```bash
kubectl -n shop-prod get pods -l app=checkout -o wide

kubectl -n shop-prod logs deployment/checkout \
  -c checkout --all-pods=true --prefix=true \
  --timestamps --since=15m
```

Tùy phiên bản `kubectl`, tùy chọn `--all-pods` có thể không được hỗ trợ hoặc hành vi của `logs deployment` có thể chỉ chọn một Pod. Khi gặp khác biệt, liệt kê các Pod rồi thu log từng Pod. Luôn giữ **tiền tố nguồn Pod/container** hoặc lưu file riêng để không gán nhầm lỗi của bản phát hành cũ sang Pod mới.

Không chạy `kubectl logs --all-containers=true` trên Pod chứa sidecar đặc biệt rồi tự động chia sẻ nguyên nội dung: log proxy, agent, security sidecar cũng có thể chứa thông tin mạng và metadata nhạy cảm.

### 4.4. Thiết kế log giúp tái hiện

Ưu tiên log có cấu trúc và trường tương quan:

```json
{
  "timestamp": "2026-11-29T10:14:03.218Z",
  "level": "ERROR",
  "service": "checkout",
  "event": "startup_configuration_error",
  "error_code": "MISSING_PAYMENT_ENDPOINT",
  "service_version": "1.8.4",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Log không nhất thiết phải tự mang Pod UID nếu hệ thống thu log đã gắn metadata Pod/namespace. Khi ghép từ nhiều nguồn, kiểm tra metadata do collector gắn phản ánh đúng Pod vào thời điểm log được phát.

**Không ghi** token, secret, password, Authorization/Cookie header, toàn bộ request body, dữ liệu cá nhân hoặc biến môi trường chứa thông tin nhạy cảm chỉ để tăng tính tái hiện. Thay bằng mã lỗi/nhóm đầu vào và dữ liệu giả ở môi trường thử nghiệm.

## 5. Thu thập Event: Kubernetes đã quan sát gì?

### 5.1. Đọc Event theo namespace và đối tượng

`kubectl describe` thường hiển thị các Event liên quan ở cuối kết quả. Có thể xem Event riêng:

```bash
kubectl -n shop-prod get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n shop-prod describe deployment checkout
kubectl -n shop-prod describe pod checkout-7db6cc9d8b-abc12
```

Event thường có các thông tin: loại `Normal/Warning`, reason, message/note, reporting component, đối tượng liên quan, số lần xuất hiện và thời gian. Ví dụ:

```text
Warning  FailedScheduling  ...  0/3 nodes are available: Insufficient cpu
Warning  Failed            ...  Failed to pull image
Warning  Unhealthy         ...  Readiness probe failed
Warning  BackOff           ...  Back-off restarting failed container
Normal   Pulled            ...  Container image already present on machine
```

Những reason này hướng cuộc điều tra:

- `FailedScheduling` → requests, taints/tolerations, node affinity, quota, node capacity.
- `Failed` khi pull image → image reference, registry access, imagePullSecrets, network.
- `Unhealthy` → readiness/liveness/startup probe, port/path, thời gian khởi động, phụ thuộc.
- `BackOff` → tiến trình exit, OOM hoặc lỗi startup; xem container log và termination state.
- `FailedMount` → PVC, CSI, ConfigMap, Secret hoặc volume mount.

Lưu ý các chuỗi ví dụ là minh họa: nội dung Event cụ thể do component và phiên bản Kubernetes quyết định.

### 5.2. Event là tín hiệu ngắn hạn, không phải lịch sử đầy đủ

Event Kubernetes có thể được gộp khi lặp lại; số đếm và thời điểm quan sát gần nhất được cập nhật. Field thời gian phụ thuộc API/schema và công cụ hiển thị, như `metadata.creationTimestamp`, `eventTime`, `series.lastObservedTime` hoặc `lastTimestamp` của Event legacy. `AGE` trong bảng `kubectl get events` chỉ là thời gian tương đối tại lúc xem, không phải mốc UTC tuyệt đối cho timeline.

Event cũng có **thời hạn lưu trữ** do API Server cấu hình; nhiều cluster giữ ngắn, và Event có thể mất khi quá hạn. Không nên:

- Suy rằng không thấy `Warning` thì Kubernetes chưa từng gặp lỗi.
- Dựa chỉ vào thứ tự dòng Event để khẳng định quan hệ nhân quả.
- Xem `count: 12` như 12 lỗi độc lập có 12 timestamp chính xác.

Để dựng timeline dài, cần hệ thống thu Event tập trung, Kubernetes audit log, lịch sử thay đổi từ CD/GitOps và các nguồn thời gian khác. Event cho biết **điều gì được ghi nhận**, không thay thế được dữ liệu về thao tác thay đổi đối tượng hoặc lời gọi API.

## 6. Thu thập manifest và trạng thái đối tượng

### 6.1. Tách desired state khỏi observed state

Trong Kubernetes:

- **`spec`** là cấu hình hoặc ý định hiện tại, ví dụ image, số replica, probe, resource requests/limits, volume và placement rules.
- **`status`** là trạng thái được component/controller ghi nhận, ví dụ Pod phase, container state, available replicas hoặc conditions.
- **`metadata`** giúp xác định đối tượng, namespace, UID, labels, annotations, owner references và generation.

Hai đối tượng có thể trông giống nhau về tên nhưng khác UID, spec hoặc revision. Vì vậy, khi có sự cố nên chụp các lớp liên quan:

```bash
kubectl -n shop-prod get deployment checkout -o yaml
kubectl -n shop-prod get replicasets -l app=checkout -o wide
kubectl -n shop-prod get pods -l app=checkout -o wide
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 -o yaml
kubectl -n shop-prod get hpa -o wide
```

Tùy triệu chứng có thể cần thêm:

| Triệu chứng | Đối tượng bổ sung nên đối chiếu |
| --- | --- |
| Pod `Pending` | Node, requests/limits, PriorityClass, quota, affinity/taints, PVC |
| Pod `Running` nhưng không Ready | Readiness/startup/liveness probes, container ports, dependency |
| Service trả 503 dù Pod Running | Service selector, Pod labels/readiness, EndpointSlice, ingress/gateway |
| Volume mount thất bại | PVC, PV, StorageClass, CSI driver và Event |
| Chỉ lỗi sau rollout | Deployment, ReplicaSet cũ/mới, image digest, ConfigMap/Secret references |
| Replica tăng nhưng vẫn thiếu capacity | HPA, node allocatable, quota, autoscaler/scheduler Event |
| Lỗi RBAC | ServiceAccount, Role/ClusterRole, binding, audit/forbidden log |

Ví dụ chỉ đọc các đối tượng Service và EndpointSlice:

```bash
kubectl -n shop-prod get service checkout -o yaml
kubectl -n shop-prod get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
```

Service `spec.selector` có thể không khớp Pod labels; EndpointSlice có thể cho biết endpoint readiness phù hợp. Nếu Pod chưa Ready, việc Service không đưa Pod đó vào endpoints sẵn sàng thường là hành vi đúng của Kubernetes chứ không phải sự cố Service độc lập.

### 6.2. Kiểm tra trạng thái và generation

`metadata.generation` tăng khi những trường mong muốn của đối tượng được cập nhật theo quy tắc của resource. Với các controller hỗ trợ, `status.observedGeneration` cho biết generation mà controller đã quan sát. Nếu giá trị observed còn thấp, controller có thể chưa xử lý spec mới; điều này hữu ích khi phân biệt chậm hội tụ với lỗi cấu hình.

Ví dụ kiểm tra bằng JSONPath:

```bash
kubectl -n shop-prod get deployment checkout \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
```

Đừng coi `generation` là timestamp hoặc lịch sử chính xác của các lần thay đổi. Nó là bộ đếm phiên bản spec (theo semantics của resource), không phải cơ sở dữ liệu lưu diff từng revision.

### 6.3. Manifest đang chạy khác gì manifest từ Git/CD?

Cần so sánh ít nhất ba lớp khi có:

1. **Desired manifest từ GitOps/CD:** cấu hình dự định áp dụng của release cụ thể.
2. **Live manifest từ API Server:** spec và status đã lưu tại thời điểm truy vấn.
3. **Đối tượng Pod/ReplicaSet được tạo:** template/image/env/probe thật gắn với vòng đời Pod đang gặp lỗi.

Sự khác biệt có thể đến từ admission webhook, defaulting, Helm/Kustomize rendering, controller/operator, HPA, chỉnh sửa thủ công hoặc một bản rollout khác với release dự kiến. **Git HEAD hiện tại** không nhất thiết là commit đã được triển khai tại thời điểm xảy ra sự cố.

Để xem lịch sử rollout của Deployment:

```bash
kubectl -n shop-prod rollout history deployment/checkout

# Chỉ thực hiện khi revision 7 có trong lịch sử được giữ lại.
kubectl -n shop-prod rollout history deployment/checkout --revision=7

kubectl -n shop-prod describe deployment checkout
```

`rollout history` và các ReplicaSet còn giữ không phải bản sao đầy đủ của mọi manifest cũ: `revisionHistoryLimit`, garbage collection và controller có thể xóa bản cũ. Có thể cần hệ thống CD/GitOps và audit log để truy ra chính xác commit, image digest, ConfigMap/Secret version và người/automation đã thay đổi.

### 6.4. Đừng làm lộ cấu hình nhạy cảm khi lưu bằng chứng

`kubectl get ... -o yaml` có thể chứa:

- Biến môi trường khai báo trực tiếp với giá trị nhạy cảm.
- Annotation hoặc argument chứa endpoint, credential, đường dẫn nội bộ.
- Tham chiếu tới Secret/ConfigMap, tên tài nguyên và thông tin hạ tầng.

**Không thu thập hoặc chia sẻ nguyên YAML của Secret** chỉ để chứng minh một Pod tham chiếu Secret nào. Secret `data` được biểu diễn bằng Base64, không phải đã được bảo mật bằng mã hóa. Với Secret, thường đủ ghi **tên resource/key tham chiếu và kết quả kiểm tra tồn tại/quyền đọc phù hợp**, không cần giá trị.

Lưu snapshot trong khu vực có quyền truy cập hạn chế; làm sạch dữ liệu trước khi đính kèm ticket, gửi chat hoặc đưa vào công cụ phân tích. Việc che dữ liệu khi hiển thị không xóa bản sao đã lưu ở nơi khác.

## 7. Thời điểm thay đổi: tìm "điều gì thay đổi trước lỗi?"

### 7.1. Nguồn mốc thời gian

| Mốc cần ghi | Nguồn thông thường | Độ tin cậy và hạn chế |
| --- | --- | --- |
| Request bắt đầu lỗi / latency tăng | Metric, trace, access log, alert | Có độ trễ scrape/evaluation; sampling trace có thể bỏ sót |
| Image hoặc spec được triển khai | CD/GitOps deployment record, Kubernetes audit log, rollout metadata | Cần lịch sử ngoài cluster hoặc lưu vết đủ lâu |
| Pod/ReplicaSet được tạo | `metadata.creationTimestamp` | Biết mốc tạo đối tượng, không chứng minh nguyên nhân |
| Container bắt đầu/kết thúc | `status.containerStatuses[*].state` hoặc `lastState` | Chỉ giữ trạng thái hiện tại/gần nhất |
| Scheduler/kubelet gặp lỗi | Event | Có thể gộp, TTL ngắn, trễ so với sự kiện thực tế |
| ConfigMap/Secret thay đổi | Audit log, GitOps/CD hoặc hệ quản lý secret | Kubernetes object hiện tại không mặc định lưu lịch sử giá trị |
| Rollback hoặc hồi phục | CD logs, status transition, SLI metrics | Phải phân biệt thời điểm thao tác và thời điểm hệ thống phục hồi |

Ví dụ đọc timestamp của Pod và trạng thái container:

```bash
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.creationTimestamp}{"\n"}'

kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state}{"\t"}{.lastState}{"\n"}{end}'
```

Trong YAML/JSON của Pod, `containerStatuses` cho biết `startedAt`, `finishedAt` hoặc `terminated.reason` khi tương ứng có trạng thái đó. Không phải Pod nào cũng có đầy đủ những trường này.

### 7.2. Chuẩn hóa UTC và thứ tự sự kiện

Dùng **timestamp tuyệt đối kèm timezone**, tốt nhất ISO 8601 UTC:

```text
2026-11-29T10:12:00Z  CD bắt đầu áp dụng image checkout:1.8.4
2026-11-29T10:12:16Z  ReplicaSet mới tạo Pod (Pod UID: ...)
2026-11-29T10:12:32Z  Container checkout exit 1 (log trước restart)
2026-11-29T10:12:36Z  Kubelet ghi Event BackOff
2026-11-29T10:13:00Z  Metric 5xx ratio vượt ngưỡng cảnh báo
2026-11-29T10:14:10Z  Kỹ sư bắt đầu điều tra
```

Đây là **timeline minh họa**, không phải một sự cố có thật. Chỉ dùng mốc đã có nguồn bằng chứng. Trong báo cáo thực, thêm cột `source` và `confidence` khi một mốc chỉ suy ra từ interval scrape, log hoặc người báo lỗi.

Chú ý:

- Thời gian từ log ứng dụng phụ thuộc clock của tiến trình/node; cần đồng bộ thời gian.
- `kubectl get events` thường hiển thị thời gian tương đối. Khi cần timestamp, đọc JSON/YAML hoặc hệ Event tập trung.
- Metric có chu kỳ scrape, alert có chu kỳ evaluate/`for`; thời điểm alert bắn có thể muộn hơn sự cố.
- Rollout gồm nhiều giai đoạn: manifest được áp dụng, controller tạo ReplicaSet, Pod được schedule, image được pull, readiness thành công, endpoint được cập nhật. Không gộp tất cả thành một mốc "deploy".

### 7.3. Phân biệt đồng thời và nguyên nhân

Nếu lỗi tăng ngay sau rollout, đó là giả thuyết ưu tiên nhưng chưa đủ kết luận. Cùng thời điểm có thể xảy ra database failover, node drain, thay đổi ingress route, Secret rotation hoặc spike lưu lượng.

Đối chiếu:

- Pod/ReplicaSet lỗi có chung version, node, zone, namespace hay config?
- Các Pod thuộc phiên bản cũ có tiếp tục thành công không?
- Log bắt đầu lỗi **trước hay sau** mốc rollout thực tế?
- Một dependency dùng chung có lỗi ở các service khác không?
- Nếu rollback ở staging làm hết lỗi, có tái hiện lại khi áp dụng config/version gây lỗi không?

Hệ thống theo desired state có thể tự sửa triệu chứng bằng cách tạo lại Pod. Điều này không tự chứng minh root cause đã biến mất; nếu điều kiện gây lỗi vẫn tồn tại, Pod mới có thể gặp lại vấn đề.

## 8. Thu thập gói bằng chứng theo thứ tự ưu tiên

Với workload đang có sự cố, **thu trước những thứ dễ mất**: log trước restart, Pod UID/state, Event. Sau đó bổ sung spec và lịch sử thay đổi.

### 8.1. Những lệnh đọc nhanh

```bash
# Kiểm tra đúng cluster và namespace.
kubectl config current-context
kubectl -n shop-prod get deployment checkout -o wide
kubectl -n shop-prod get pods -l app=checkout -o wide

# Ghi trạng thái đối tượng và event.
kubectl -n shop-prod describe deployment checkout
kubectl -n shop-prod get events \
  --sort-by=.metadata.creationTimestamp

# Kiểm tra một Pod lỗi (thay tên Pod thực tế).
kubectl -n shop-prod describe pod checkout-7db6cc9d8b-abc12
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --timestamps --tail=500
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --previous --timestamps --tail=500

# Chụp manifest và lịch sử rollout.
kubectl -n shop-prod get deployment checkout -o yaml
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 -o yaml
kubectl -n shop-prod get replicasets -l app=checkout -o wide
kubectl -n shop-prod rollout history deployment/checkout
```

Các lệnh `logs --previous` có thể báo lỗi nếu chưa từng restart hoặc runtime không còn log; ghi rõ **không có dữ liệu** cùng lý do, không biến kết quả trống thành bằng chứng "không lỗi".

### 8.2. Chụp ra thư mục chứng cứ có quyền truy cập hạn chế

Ví dụ chạy từ terminal Bash trên máy điều tra có quyền phù hợp. Lệnh chỉ đọc dữ liệu từ cluster và ghi **file cục bộ**; lệnh vẫn có thể thu thập dữ liệu nhạy cảm, vì vậy dùng thư mục bảo mật và không đưa lên Git.

```bash
set -euo pipefail
umask 077
CASE_DIR="incident-checkout-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$CASE_DIR"

date -u +%Y-%m-%dT%H:%M:%SZ > "$CASE_DIR/captured-at-utc.txt"
kubectl config current-context > "$CASE_DIR/context.txt"

kubectl -n shop-prod get deployment checkout -o yaml \
  > "$CASE_DIR/deployment-live.yaml"
kubectl -n shop-prod get replicasets -l app=checkout -o yaml \
  > "$CASE_DIR/replicasets-live.yaml"
kubectl -n shop-prod get pods -l app=checkout -o yaml \
  > "$CASE_DIR/pods-live.yaml"
kubectl -n shop-prod get events -o yaml \
  > "$CASE_DIR/events-live.yaml"
kubectl -n shop-prod rollout history deployment/checkout \
  > "$CASE_DIR/rollout-history.txt"

# Thay bằng tên Pod thực tế trong ca điều tra.
POD_NAME="checkout-7db6cc9d8b-abc12"
kubectl -n shop-prod describe pod "$POD_NAME" \
  > "$CASE_DIR/pod-describe.txt"
kubectl -n shop-prod logs pod/"$POD_NAME" -c checkout \
  --timestamps --since=1h > "$CASE_DIR/container-current.log"

# Nếu container chưa restart, lệnh này có thể thất bại;
# không làm mất những file đã chụp ở trên.
kubectl -n shop-prod logs pod/"$POD_NAME" -c checkout \
  --previous --timestamps --since=1h \
  > "$CASE_DIR/container-previous.log" \
  || echo "Previous container log unavailable" \
  > "$CASE_DIR/container-previous-unavailable.txt"
```

**Lưu ý vận hành:** `kubectl get pods -o yaml` hoặc `get deployment -o yaml` có thể có env/annotation chứa thông tin nhạy cảm. Các file này phải được kiểm soát và làm sạch trước khi gửi cho người khác. Nếu nguồn log lớn, dùng khung thời gian và giới hạn số dòng phù hợp để tránh tạo bộ chứng cứ quá lớn; ghi lại cách lọc để người khác đánh giá độ bao phủ.

Mẫu trên dùng `umask 077` để giới hạn quyền với file mới tạo trên hệ thống hỗ trợ; chính sách truy cập nền tảng, mã hóa ổ đĩa và quyền chia sẻ thư mục vẫn cần được kiểm tra. Không tải snapshot trực tiếp lên repository công khai hoặc đính kèm bí mật vào issue.

## 9. Từ bằng chứng tới kịch bản tái hiện tối thiểu

Một kịch bản tái hiện tốt cần chỉ ra **điều kiện ban đầu, thao tác tạo lỗi, hành vi quan sát, hành vi kỳ vọng và tiêu chí xác nhận**. Tránh viết "deploy lại và xem có lỗi không" vì thiếu yếu tố kiểm soát.

### 9.1. Tình huống ví dụ: phiên bản mới thiếu biến cấu hình

Giả sử ứng dụng `checkout` có bản `1.8.4` đọc biến `PAYMENT_ENDPOINT` khi khởi động. Một Deployment được cập nhật image nhưng quên cấu hình biến này.

**Bằng chứng minh họa:**

| Nguồn | Dấu hiệu |
| --- | --- |
| Pod/Deployment | ReplicaSet mới có image `checkout:1.8.4`; Pod liên tục restart |
| Current/previous log | `MISSING_PAYMENT_ENDPOINT` và tiến trình exit 1 |
| Event | `BackOff` khi kubelet khởi động lại container |
| Manifest | Pod template thiếu `PAYMENT_ENDPOINT` trong env/envFrom |
| Timeline | Lỗi xuất hiện sau khi CD triển khai revision mới; các Pod phiên bản cũ không có lỗi |

**Giả thuyết:** build `1.8.4` yêu cầu biến `PAYMENT_ENDPOINT`, trong khi manifest của bản triển khai không cung cấp biến này.

**Bản khai báo tối giản dùng trong lab/staging (minh họa):**

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-lab
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-lab
  template:
    metadata:
      labels:
        app: checkout-lab
    spec:
      containers:
        - name: checkout
          image: registry.example.test/checkout@sha256:<immutable-digest>
          # Cố ý thiếu PAYMENT_ENDPOINT để tái hiện lỗi khởi động.
          # Image thực tế phải là build 1.8.4 có kiểm tra biến này.
```

`<immutable-digest>` là chỗ giữ chỗ, không phải giá trị image digest hợp lệ; phải thay bằng digest build thực tế trong môi trường lab. Không áp dụng nguyên mẫu này vào production. Nếu image không có logic kiểm tra `PAYMENT_ENDPOINT`, nó có thể không lỗi: tái hiện cần dùng **đúng build và cấu hình tương ứng**.

**Quy trình lab:**

1. Tạo namespace và triển khai image thử nghiệm trong **cluster lab/staging được phép sử dụng**; tuyệt đối không cố tình phá workload production để kiểm chứng giả thuyết.
2. Quan sát Pod trạng thái `CrashLoopBackOff` hoặc container exit lặp lại, lấy `logs --previous`, Event và status.
3. Bổ sung `PAYMENT_ENDPOINT` với giá trị giả/an toàn phù hợp hệ thống test, tạo phiên bản Pod template mới và xác minh startup thành công.
4. Chạy kiểm thử nghiệp vụ tối thiểu để chắc chắn "Pod chạy" đồng thời "request thành công".
5. So sánh trước/sau: log không còn mã lỗi, restart không tăng, desired/available replicas hội tụ, service latency/error trở lại ngưỡng kỳ vọng.

**Kết luận có bằng chứng** khi chuỗi *thiếu cấu hình → lỗi tái hiện → thêm cấu hình → lỗi biến mất* được chứng minh trong môi trường kiểm soát; vẫn cần xem có yếu tố khác cùng thay đổi hay không.

### 9.2. Một mẫu ticket tái hiện có thể sử dụng

```text
Tiêu đề: checkout v1.8.4 restart do thiếu PAYMENT_ENDPOINT

Cluster / namespace: <cluster-id> / shop-prod
Workload: Deployment/checkout
Pod UID: <uid-cua-pod-bi-loi>
Ảnh hưởng: tỷ lệ lỗi startup và số replica khả dụng bị giảm
Thời gian bắt đầu: <UTC timestamp> (+/- sai số giám sát)

Triệu chứng:
  - Last State: Terminated, Exit Code: 1
  - Log: MISSING_PAYMENT_ENDPOINT (không chứa secret)
  - Event: BackOff restarting failed container

Thay đổi liên quan:
  - CD release ID / Git commit: <id>
  - Image digest: <digest>
  - Pod template revision: <revision>

Điều kiện tái hiện:
  - Môi trường staging riêng
  - Cùng image digest
  - Thiếu biến PAYMENT_ENDPOINT
  - Phiên bản dependency/config test tương ứng

Bước tái hiện:
  1. Deploy bản thử nghiệm với cấu hình thiếu biến.
  2. Quan sát log, exit code và Event.
  3. Bổ sung cấu hình test và rollout lại.

Kỳ vọng: process khởi động, readiness OK, request test thành công.
Thực tế trước sửa: process exit 1, Pod restart.
Kết quả sau sửa: <bằng chứng log, status, SLI và timestamp>

Nguồn chứng cứ: <đường dẫn nội bộ có phân quyền>
Điểm chưa xác minh: <nếu có>
```

Mẫu ticket không chứa Secret value, body người dùng hoặc credential. Đường dẫn vào nơi lưu bằng chứng phải được phân quyền, không biến ticket thành một bản sao dữ liệu nhạy cảm.

## 10. Định hướng điều tra theo trạng thái thường gặp

| Triệu chứng | Bằng chứng nên ưu tiên | Điều không nên kết luận vội |
| --- | --- | --- |
| `Pending` | `describe pod`, `FailedScheduling`, requests/quota/affinity/taints/PVC | "Ứng dụng lỗi" khi container chưa được chạy |
| `ImagePullBackOff` | Event pull image, image ref/digest, imagePullSecrets reference, registry/network | "Code lỗi" khi image chưa được khởi chạy |
| `CrashLoopBackOff` | `logs --previous`, exit code, Last State, Event BackOff | "BackOff" là root cause; thực chất đó là cơ chế retry |
| `OOMKilled` | Last State, memory limit, memory usage/history, node pressure | Mẫu memory usage hiện tại thấp loại trừ đỉnh bộ nhớ cũ |
| `Running` nhưng `NotReady` | Probe path/port, startup time, app log, dependency | "Running" nghĩa là Service đã chuyển traffic |
| Service 503 / endpoint rỗng | Service selector, Pod labels/ready condition, EndpointSlice | Restart Service sẽ sửa được sai selector |
| Rollout đứng | Deployment conditions, ReplicaSet mới, desired/available, Pod Events | Nhìn một Pod khỏe nghĩa là toàn rollout đã thành công |
| Job/CronJob thất bại | Job/Pod owner, restartPolicy, logs, Event, schedule/concurrency | Deployment rollout history áp dụng được cho mọi loại workload |
| Chỉ lỗi một node | Pod node assignment, kubelet/volume/network symptoms, node conditions | Lỗi luôn do application image |

Trong thực tế, một vấn đề có thể có nhiều tác động: ví dụ PVC mount chậm khiến Pod không Ready, Deployment thiếu replica và Service tăng lỗi. Cần nối chuỗi dấu hiệu thay vì sửa từng triệu chứng riêng lẻ.

## 11. Khi không thể tái hiện ngay

Một số lỗi chỉ xuất hiện dưới tải cao, khi node bị thay thế, với dữ liệu nhất định hoặc tại khoảng giao nhau của nhiều thay đổi. Nếu thử một lần trong lab không thấy lỗi:

- **Kiểm tra độ tương đương:** image digest, container arguments, feature flags, ConfigMap/Secret *phiên bản* (không lấy giá trị production), CPU/memory request/limit, probe và dependency.
- **Đối chiếu topology:** số replica, HPA, node pool, zone, CNI/network policy, CSI/storage, Service/Ingress routing.
- **Xem yếu tố thời gian:** TTL cache, token hết hạn, giờ chạy CronJob, thời gian khởi động, startup/readiness, thay đổi đồng thời do autoscaling.
- **Xem tải và cạnh tranh:** tần suất request, queue depth, retry, connection pool, resource throttling, OOM và các điều kiện race.
- **Tập trung vào sự kiện hiếm:** khi log đã mất, mở rộng sang metrics lịch sử, trace còn giữ, audit log, log tập trung và bản ghi CD.
- **Ghi rõ khoảng trống:** chưa có previous logs, Event đã hết hạn hay không lưu image digest; không lấp bằng giả định.

Để tái hiện lỗi mạng hoặc scheduling, ưu tiên môi trường có mô hình sát thực tế hoặc các bài test fault injection được phép; đừng tùy tiện làm node production mất kết nối, xóa Pod hay rút PVC để tạo sự cố. Khi production đang ảnh hưởng người dùng, ưu tiên phục hồi theo runbook đã được kiểm soát và tiếp tục thu bằng chứng không làm tăng tác động.

## 12. Bảo toàn chứng cứ và làm việc nhóm

Một gói bằng chứng có ích khi người khác biết **nó được thu từ đâu, lúc nào, bằng lệnh gì và có thiếu phần nào**.

Nên ghi trong hồ sơ:

- Cluster/context, namespace, workload kind/name, Pod name/UID, node và container name.
- Thời gian chụp UTC và cửa sổ lọc log/metric/trace.
- Lệnh/phiên bản công cụ dùng để thu (ví dụ `kubectl version --client`), thông tin người thực hiện theo quy trình tổ chức.
- Manifest live, image digest, revision, commit/release ID nếu có; phân biệt cấu hình mong muốn và đã quan sát.
- Liên kết tới log, Event, metric, trace và nguồn thay đổi được cấp quyền.
- Trạng thái chứng cứ: đầy đủ, bị cắt bởi `--tail`, không có `--previous`, Event hết hạn hoặc telemetry bị sampling.
- Các giả thuyết đã kiểm tra, điều kiện tái hiện, kết quả trước/sau và điểm chưa chắc chắn.

Nếu quy trình tổ chức cần xác thực tính toàn vẹn file, có thể tạo checksum cho **bản chứng cứ đã kiểm soát truy cập**, lưu checksum cùng metadata thu thập. Checksum giúp phát hiện file thay đổi kể từ khi tính, nhưng tự nó không chứng minh nội dung ban đầu đầy đủ, đúng nguồn hoặc không bị sửa trước khi thu.

Giữ bằng chứng theo chính sách retention và phân quyền phù hợp; hạn chế sao chép dữ liệu người dùng. Khi chia sẻ nội dung đã biên tập, ghi rõ trường nào bị che để người nhận không nhầm "không xuất hiện" với "nguồn chưa từng có".

## 13. Checklist thực hành trước khi kết luận root cause

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã kiểm tra đúng cluster và namespace? | Context/namespace được ghi rõ |
| Đã xác định Pod cụ thể và đời Pod? | Pod UID, container, image/digest, node |
| Đã thu log current và previous khi có restart? | Log có timestamp; nếu thiếu, ghi nguyên nhân thiếu |
| Đã đọc Event cùng Pod/Deployment? | Reason, message, thời điểm, đối tượng và giới hạn retention |
| Đã phân biệt spec, status và desired/available replicas? | Manifest live + điều kiện controller |
| Đã đối chiếu lịch sử change từ CD/GitOps/audit? | Release/commit, revision, thời điểm |
| Đã chuẩn hóa timeline UTC? | Phân biệt mốc đo, mốc deploy và mốc alert |
| Đã tạo giả thuyết kiểm chứng được? | Dấu hiệu dự kiến nếu giả thuyết đúng/sai |
| Đã tái hiện trong lab/staging phù hợp? | Cùng image/config quan trọng; bước và kết quả rõ ràng |
| Đã xác minh sửa lỗi trên nhiều tín hiệu? | Log, Event, trạng thái Pod/Deployment, metric ứng dụng |
| Đã bảo vệ dữ liệu nhạy cảm? | Không xuất Secret, credential hay dữ liệu khách hàng trong ticket |

## 14. Tổng kết

Chẩn đoán workload Kubernetes không dừng ở việc tìm một dòng lỗi. **Log** mô tả hành vi của tiến trình; **Event** cho biết Kubernetes nhận thấy gì; **manifest + status** giải thích desired state so với trạng thái thực; **timeline thay đổi** nối các triệu chứng với rollout, cấu hình và điều kiện hạ tầng. Thu sớm các dữ liệu dễ mất, gắn với đúng Pod UID và mốc UTC, sau đó dựng giả thuyết và tái hiện có kiểm soát sẽ giúp xác định nguyên nhân rõ ràng hơn và vận hành cluster an toàn.
