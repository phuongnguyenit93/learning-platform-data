# Đọc Event, Condition và Audit log theo khả năng cụm

Khi một workload Kubernetes không đạt trạng thái mong muốn, thông báo `Pending`, `NotReady` hoặc `ProgressDeadlineExceeded` chỉ cho biết **hệ thống đang ở đâu**. Để tìm nguyên nhân, cần ghép ba nguồn chứng cứ: **Event** mô tả diễn biến mà thành phần Kubernetes báo cáo; **Condition** ghi nhận kết luận hiện tại của một tài nguyên; **Audit log** (nếu được bật và có quyền truy cập) cho biết yêu cầu nào đã đi qua Kubernetes API server, từ danh tính nào và kết quả ra sao.

Bài này nằm trong phần **Quan sát hệ thống** của lộ trình điều phối Kubernetes. Mục tiêu là đọc được các tín hiệu từ Pod, Deployment và Node; đối chiếu chúng theo thời gian và tài nguyên; xác định giới hạn quan sát của mỗi cụm; sau đó đưa ra bước khắc phục hoặc chuyển tuyến dựa trên bằng chứng. Các lệnh minh họa mang tính **đọc/kiểm tra**, phù hợp khi điều tra trên cụm dùng chung.

## 1. Ba nguồn dữ liệu trả lời ba câu hỏi khác nhau

| Tín hiệu | Câu hỏi trả lời tốt nhất | Nơi lấy thông tin | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Event** | “Điều gì vừa xảy ra với Pod/Node/Deployment?” | API Event, `kubectl get events`, `kubectl events`, `kubectl describe` | Thường lưu ngắn hạn; có thể gộp các lần lặp, đến muộn hoặc bị bỏ sót |
| **Condition** | “Bộ điều khiển hiện đánh giá tài nguyên thế nào, vì sao?” | `.status.conditions` trong đối tượng Kubernetes | Là trạng thái gần nhất do controller/agent cập nhật, không phải lịch sử đầy đủ |
| **Audit log** | “Ai hoặc thành phần nào gọi API, thao tác gì, được phép hay bị từ chối?” | Log audit của API server hoặc nền tảng logging do nhà cung cấp quản lý | Không mặc nhiên được bật/cho phép đọc; chỉ phản ánh hoạt động API theo chính sách audit |

Sơ đồ sau cho thấy ba tín hiệu hình thành ở những điểm khác nhau:

```mermaid
flowchart LR
    U["Người dùng / CI / Controller"] -->|Yêu cầu API| A["Kubernetes API server"]
    A -->|Nếu có audit policy và backend| L["Audit log"]
    A <--> O["Đối tượng: spec + status"]
    C["Scheduler / Controller / Kubelet"] -->|Quan sát, reconcile| O
    C -->|Ghi nhận diễn biến| E["Event API"]
    E --> K["kubectl events / describe"]
    O --> D["kubectl get -o yaml / jsonpath"]
```

**Nguyên tắc đọc:** bắt đầu từ đối tượng đang lỗi và các Condition của nó, lần sang Event để hiểu diễn biến, rồi dùng Audit log khi câu hỏi liên quan đến **thay đổi cấu hình, danh tính thao tác hoặc quyền truy cập API**. Một nguồn riêng lẻ thường không đủ để khẳng định nguyên nhân.

## 2. Kiểm tra khả năng quan sát của cụm trước khi điều tra

Không phải người vận hành nào cũng có quyền xem tất cả namespace, Node hay log của control plane. Trước hết xác minh đúng context và namespace:

```bash
kubectl config current-context
kubectl get namespaces
kubectl auth can-i get deployments -n app
kubectl auth can-i get pods -n app
kubectl auth can-i list events -n app
kubectl auth can-i get nodes
kubectl auth can-i list events --all-namespaces
```

Trong bài, `app` là namespace ví dụ, `web` là tên Deployment, `web-xxxxx-yyyyy` là tên Pod; thay bằng giá trị thực tế của cụm. Không dùng lệnh sửa cấu hình trong lúc đang thu thập bằng chứng, trừ khi quy trình ứng phó sự cố cho phép.

Phân biệt ba mức khả năng:

1. **Có quyền đọc tài nguyên trong namespace:** xem Pod, Deployment, ReplicaSet, Condition và Event trong namespace; thường đủ để tìm lỗi workload thông dụng.
2. **Có quyền đọc rộng hơn:** xem Event nhiều namespace và Condition của Node; giúp phát hiện thiếu tài nguyên, sự cố Node, admission hoặc networking có phạm vi lớn.
3. **Có audit log và quyền xem log:** đối chiếu được tác nhân và kết quả của các API request. Với cụm tự quản lý, quản trị viên cấu hình audit policy và backend. Với cụm managed, log có thể nằm trong dịch vụ logging của nhà cung cấp và cần bật riêng, cấp quyền IAM/nhóm tương ứng.

Lệnh `kubectl auth can-i` kiểm tra quyền **Kubernetes RBAC** đối với tài nguyên API. Nó **không** chứng minh bạn có quyền xem audit log trong CloudWatch, Cloud Logging, Azure Monitor hoặc hệ thống SIEM. Nếu không có audit, ghi nhận giới hạn đó và tiếp tục điều tra bằng Condition, Event, trạng thái resource và log ứng dụng.

## 3. Đọc Event: dòng sự kiện ngắn hạn của thành phần Kubernetes

### 3.1. Liệt kê và khoanh vùng

```bash
# Event trong namespace, sắp theo thời điểm tạo đối tượng Event.
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# Ưu tiên các cảnh báo (Warning).
kubectl -n app get events --field-selector type=Warning

# Xem cả cụm nếu có quyền.
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Xem các Event liên quan Pod, kèm trạng thái Pod.
kubectl -n app describe pod web-xxxxx-yyyyy

# Trên phiên bản kubectl có lệnh "events":
kubectl -n app events --for pod/web-xxxxx-yyyyy
kubectl -n app events --for pod/web-xxxxx-yyyyy --watch
```

`kubectl describe pod` rất hữu ích vì đặt Event bên cạnh tình trạng container, probe, scheduling và volume của **cùng Pod**. Khi chỉ quan sát Event qua `kubectl get events`, hãy đối chiếu cột đối tượng liên quan (thường hiển thị là `OBJECT`) để tránh lấy nhầm Pod cũ có tên gần giống.

Một Event có thể chứa các thành phần sau:

| Trường / khái niệm | Cách diễn giải |
| --- | --- |
| `type` | Thường là `Normal` hoặc `Warning`; Warning là dấu hiệu cần xem xét, không tự chứng minh có sự cố |
| `reason` | Mã ngắn như `FailedScheduling`, `FailedMount`, `BackOff`, `Pulled` |
| `message` / `note` | Mô tả do thành phần phát Event cung cấp; đọc nguyên văn để tìm tài nguyên và lý do |
| `involvedObject` / `regarding` | Object liên quan; tên trường khác nhau giữa Event API cũ và `events.k8s.io/v1` |
| `source` / `reportingController` | Thành phần báo cáo (scheduler, kubelet, controller...) |
| `count` / `series.count` | Số lần được tổng hợp; một dòng không nhất thiết tương ứng một lần xảy ra |
| `lastTimestamp` / `series.lastObservedTime` | Mốc lặp gần đây nếu được cung cấp; có thể khác thời điểm tạo Event |

Ví dụ kết quả minh họa:

```text
TYPE      REASON             OBJECT                      MESSAGE
Warning   FailedScheduling   pod/web-abcde-12345         0/4 nodes are available: 4 Insufficient cpu.
Normal    Scheduled          pod/web-fghij-67890         Successfully assigned app/web-fghij-67890 to worker-2
Warning   Failed             pod/web-fghij-67890         Failed to pull image "registry.example/web:2.0.0" ...
Warning   BackOff            pod/web-fghij-67890         Back-off pulling image "registry.example/web:2.0.0"
```

Hai Pod trong ví dụ gặp **hai lỗi khác nhau**: Pod thứ nhất không được scheduler đặt lên Node vì thiếu CPU theo yêu cầu tài nguyên; Pod thứ hai đã được đặt nhưng không tải được image. Không gộp mọi `Pending` thành lỗi scheduler.

### 3.2. Không coi Event là nhật ký lịch sử hoàn chỉnh

Event là thông tin vận hành *best effort*, thường có thời gian lưu tương đối ngắn (thời gian cụ thể phụ thuộc cấu hình API server và nền tảng). Một chuỗi lỗi lặp có thể bị gộp vào một Event có `count` tăng dần; thuật toán giới hạn tốc độ hoặc việc thay thế Pod cũng có thể khiến lịch sử thiếu đoạn.

`--sort-by=.metadata.creationTimestamp` sắp theo **thời điểm tạo object Event**, không chắc phản ánh lần lặp gần nhất. Khi cần xác định sự kiện vừa lặp lại, xem thêm `lastTimestamp` hoặc `series.lastObservedTime` tùy API. Không suy luận “không có Event nghĩa là không có lỗi”: Event có thể đã hết hạn, chưa được phát, không truy cập được, hoặc nằm ở namespace/đối tượng khác.

Trường của Event giữa API `v1` cũ và `events.k8s.io/v1` có thể khác; sử dụng `kubectl describe` hoặc xem YAML/JSON đúng API để đọc ý nghĩa thay vì dựa cố định vào tên một trường.

## 4. Đọc Condition: kết luận trạng thái của bộ điều khiển

Condition thường là một phần của `status`, gồm `type`, `status` (`True`, `False` hoặc `Unknown`), `reason`, `message` và thời điểm chuyển trạng thái nếu loại tài nguyên cung cấp. Với một số kiểu Condition chuẩn hóa, có thể có `observedGeneration` để cho biết Condition phản ánh đời cấu hình nào.

`status: "False"` **không luôn là bất thường**. Ví dụ, Node có `MemoryPressure=False` là không có áp lực bộ nhớ, trong khi Pod có `Ready=False` nghĩa là Pod chưa sẵn sàng nhận lưu lượng theo điều kiện readiness.

### 4.1. Deployment: tách trạng thái rollout và khả dụng

```bash
kubectl -n app get deployment web -o yaml
kubectl -n app describe deployment web
kubectl -n app rollout status deployment/web --timeout=90s

# So sánh đời cấu hình mong muốn và đời cấu hình đã được controller quan sát.
kubectl -n app get deployment web -o jsonpath='{.metadata.generation}{" / "}{.status.observedGeneration}{"\n"}'

# In các Condition của Deployment.
kubectl -n app get deployment web -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Các Condition thường gặp của Deployment:

| Condition | Cách hiểu |
| --- | --- |
| `Available=True` | Deployment đáp ứng mức khả dụng tối thiểu mà controller đánh giá |
| `Available=False` | Chưa đạt mức khả dụng đó; kiểm tra Pod Ready, replica, surge/unavailable |
| `Progressing=True` | Controller ghi nhận quá trình tiến triển hoặc đã có ReplicaSet mới khả dụng; cần đọc kèm `reason` |
| `Progressing=False` với `reason=ProgressDeadlineExceeded` | Tiến trình rollout chưa đạt mốc thành công trong `progressDeadlineSeconds` |
| `ReplicaFailure=True` | Có lỗi khi tạo/xóa replica, thường dẫn đến kiểm tra ReplicaSet, quota, admission |

Nếu `metadata.generation > status.observedGeneration`, controller có thể **chưa quan sát cấu hình mới** tại thời điểm lấy mẫu; đừng coi Condition cũ là kết quả cuối cùng của thay đổi vừa áp dụng. `observedGeneration` không hiện diện ở mọi Condition của mọi resource; với Deployment thường kiểm tra ở `status.observedGeneration` của object.

Khi rollout chưa thành công, xem cả `spec.replicas`, `status.updatedReplicas`, `status.readyReplicas`, `status.availableReplicas` và ReplicaSet của Deployment:

```bash
kubectl -n app get deployment web -o wide
kubectl -n app get replicasets
kubectl -n app get pods -o wide
```

Một Deployment có `Progressing=True` không đồng nghĩa tất cả Pod đã Ready. Luôn đối chiếu điều kiện `Available` và số replica thực tế.

### 4.2. Pod: tách lỗi scheduling, khởi tạo và readiness

```bash
kubectl -n app get pod web-xxxxx-yyyyy -o yaml
kubectl -n app describe pod web-xxxxx-yyyyy
kubectl -n app get pod web-xxxxx-yyyyy -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\n"}{end}'
```

Một số Condition của Pod:

- `PodScheduled=False`, `reason=Unschedulable`: chưa tìm được Node đáp ứng ràng buộc, hãy đọc Event `FailedScheduling`.
- `Initialized=False`: bước khởi tạo còn vướng; xem init containers và các Event liên quan.
- `ContainersReady=False`: một hoặc nhiều container chưa đạt readiness; kiểm tra `containerStatuses`, image pull, trạng thái chạy và readiness probe.
- `Ready=False`: Pod chưa sẵn sàng làm endpoint cho Service theo cơ chế readiness thông thường; có thể do container, readiness gate hoặc các điều kiện khác.

`phase=Running` không đồng nghĩa `Ready=True`. Tương tự, một Pod `Pending` có thể do chưa được scheduling, đang lấy image, đang tạo sandbox hoặc đang mount volume. Xem `status.conditions` **cùng** `status.containerStatuses`, `initContainerStatuses` và Event.

### 4.3. Node: đọc đúng dấu của từng loại Condition

```bash
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl get node worker-2 -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\n"}{end}'
```

`Ready=True` thể hiện Node được nhận định sẵn sàng; `Ready=False` hoặc `Unknown` cần kiểm tra kết nối/heartbeat, kubelet và hạ tầng. Các Condition `MemoryPressure`, `DiskPressure`, `PIDPressure` nếu `True` mới chỉ ra áp lực tương ứng. Không đọc `DiskPressure=False` thành lỗi.

Với cụm bị giới hạn quyền Node, điều tra từ Event `FailedScheduling` và trạng thái Pod trước, sau đó cung cấp bằng chứng để quản trị viên kiểm tra Node.

## 5. Đọc Audit log: lần vết yêu cầu tới API server

Audit của Kubernetes ghi lại request đến API server theo chính sách và backend được cấu hình. Nó giúp trả lời:

- Ai, service account nào hoặc thành phần nào gọi API?
- Họ thực hiện `create`, `update`, `patch`, `delete`, `get`... trên tài nguyên nào, ở namespace nào?
- API server trả thành công hay lỗi như `403 Forbidden`, `409 Conflict`?
- Hành động xảy ra lúc nào, có liên quan lần Deployment đổi cấu hình không?

**Audit log không phải log ứng dụng, không trực tiếp ghi mọi hoạt động bên trong container, và không đảm bảo phản ánh nguyên nhân của lỗi tại kubelet.** Nếu image registry không truy cập được, Event có thể ghi lỗi trong khi audit chỉ cho biết Pod/Deployment được tạo hoặc sửa qua API.

### 5.1. Điều kiện để có log audit

Với control plane **tự quản lý**, API server cần audit policy và một backend thích hợp như tệp log hoặc webhook. Các cấp ghi phổ biến:

| Audit level | Dữ liệu có thể ghi | Khi nào phù hợp |
| --- | --- | --- |
| `None` | Không ghi sự kiện tương ứng | Loại trừ chủ đích; phải cân nhắc mất dấu vết |
| `Metadata` | Metadata request/response, danh tính, đối tượng, mã phản hồi; không có body | Điểm khởi đầu cho truy vết hoạt động API |
| `Request` | Thêm request body nếu áp dụng | Điều tra thay đổi chi tiết khi chính sách cho phép |
| `RequestResponse` | Thêm request và response body nếu áp dụng | Chẩn đoán sâu nhưng tăng dung lượng và rủi ro chứa dữ liệu nhạy cảm |

Các stage có thể xuất hiện gồm `RequestReceived`, `ResponseStarted` (đặc biệt với request kéo dài), `ResponseComplete` và `Panic`. Policy có thể bỏ một số stage. Một request có thể sinh nhiều bản ghi theo stage, nhận diện bằng `auditID`. Không đếm mỗi dòng log là một hành động độc lập.

Với control plane **managed**, audit thường được xuất ra hệ thống log do nhà cung cấp vận hành. Cần kiểm tra **dịch vụ log, loại log, tình trạng bật log, retention, quyền xem và độ trễ chuyển tiếp** theo chính cụm. Không giả định mọi cụm EKS/GKE/AKS đều có cùng category hoặc hiển thị cùng lượng dữ liệu.

### 5.2. Nhận diện các trường cốt lõi

Bản ghi JSON dưới đây **minh họa** một yêu cầu thay đổi Deployment được API server chấp nhận; không phải log thực của cụm:

```json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "11111111-2222-4333-8444-555555555555",
  "stage": "ResponseComplete",
  "requestURI": "/apis/apps/v1/namespaces/app/deployments/web",
  "verb": "patch",
  "user": {"username": "alice@example.com"},
  "objectRef": {
    "resource": "deployments",
    "namespace": "app",
    "name": "web",
    "apiGroup": "apps",
    "apiVersion": "v1"
  },
  "responseStatus": {"code": 200},
  "requestReceivedTimestamp": "2026-11-29T02:00:00Z",
  "stageTimestamp": "2026-11-29T02:00:00.090Z"
}
```

Cách đọc: vào thời điểm UTC nêu trên, danh tính `alice@example.com` gửi yêu cầu `patch` tới Deployment `app/web`; stage `ResponseComplete` có mã `200`. **Không suy ra nội dung field được sửa từ log cấp `Metadata`**. Để biết image hoặc số replica hiện tại, phải đọc spec của Deployment; muốn biết chính xác payload thay đổi trong quá khứ, cần audit level phù hợp hoặc lịch sử thay đổi đáng tin cậy khác (GitOps, CI/CD, version control).

Đối với backend ghi tệp trên control plane tự quản lý, có thể lọc JSON line bằng `jq` nếu người vận hành có quyền truy cập hợp lệ:

```bash
jq -c '
  select(.objectRef.namespace == "app"
         and .objectRef.resource == "deployments"
         and .objectRef.name == "web")
  | {
      at: .stageTimestamp,
      user: .user.username,
      verb: .verb,
      stage: .stage,
      code: .responseStatus.code,
      auditID: .auditID
    }
' /var/log/kubernetes/audit.log
```

Đường dẫn trên **chỉ là ví dụ**: vị trí tệp phụ thuộc cờ cấu hình API server; nhiều cụm managed không cho truy cập filesystem control plane. Nếu log nằm trong dịch vụ tập trung, chuyển tiêu chí lọc tương đương sang cú pháp truy vấn của dịch vụ: khoảng thời gian, `objectRef.namespace`, `objectRef.resource`, `objectRef.name`, `verb`, `responseStatus.code` và `user.username`.

Để điều tra lỗi quyền, tìm request bị `403` theo user/service account và tài nguyên. Để điều tra thay đổi gây rollout, tìm `patch/update` của Deployment ở gần thời điểm `metadata.generation` tăng. Tên người dùng trong audit có thể là service account hoặc controller; diễn giải theo đúng chủ thể và luồng tự động hóa.

### 5.3. Khi audit không sẵn có

Không tự bật audit hoặc tăng level ghi trong lúc xử lý một sự cố nếu chưa có quy trình vận hành: việc thay policy có thể cần thao tác control plane, ảnh hưởng tải log và phát sinh dữ liệu nhạy cảm. Có thể:

1. Ghi rõ “audit chưa bật”, “không được phân quyền”, hoặc “ngoài retention” trong biên bản để tránh kết luận thiếu căn cứ.
2. Kiểm tra spec, Condition, Event và lịch sử triển khai trên pipeline/GitOps nếu được cấp quyền.
3. Xem `managedFields` của object khi phù hợp, ví dụ:

   ```bash
   kubectl -n app get deployment web -o yaml --show-managed-fields
   ```

   `managedFields.manager` gợi ý công cụ/controller quản lý một số field; **không chứng minh người cụ thể đã thực hiện thao tác**, và không thay thế audit log.
4. Nhờ nhóm vận hành control plane hoặc logging cung cấp truy vấn theo khoảng thời gian và tài nguyên cụ thể.

## 6. Ghép ba tín hiệu để tìm nguyên nhân

Đừng ghép chỉ theo tên Pod vì Deployment có thể liên tục tạo Pod mới. Khi có thể, đối chiếu **namespace + loại object + tên + UID**, mối liên hệ Deployment → ReplicaSet → Pod, và một khoảng thời gian nhất quán (ưu tiên UTC trong log tập trung). Với audit, `auditID` giúp nối các stage của **cùng API request**, còn UID/tên object và timestamp giúp liên kết với Event và Condition.

### Tình huống A: Pod Pending vì thiếu CPU

1. `kubectl -n app get pods -o wide` cho thấy Pod `Pending` chưa được gán Node.
2. `kubectl -n app describe pod <pod>` có Event `FailedScheduling`: “Insufficient cpu”.
3. `PodScheduled=False` với `reason=Unschedulable` xác nhận Pod chưa qua scheduling.
4. Nếu cần biết **ai thay đổi yêu cầu CPU/affinity trước đó**, truy audit cho `patch/update` của Deployment/Pod; audit không cần thiết để xác nhận triệu chứng thiếu CPU.

Hướng xử lý cần được phê duyệt theo chính sách cụm: kiểm tra `requests.cpu`, quota, node allocatable, taint/toleration, affinity và khả năng scale node. Chỉ giảm request khi số liệu sử dụng và yêu cầu ứng dụng cho phép.

### Tình huống B: Rollout chưa khả dụng do không kéo được image

1. Deployment có `Available=False`; rollout có thể xuất hiện `Progressing=False` với `ProgressDeadlineExceeded` nếu quá deadline.
2. Pod mới đã `PodScheduled=True` nhưng `ContainersReady=False`, `Ready=False`.
3. Event của Pod có `Failed` hoặc `BackOff`, message nói rõ lỗi registry, xác thực hoặc image tag.
4. Đọc image đang khai báo bằng:

   ```bash
   kubectl -n app get deployment web -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'
   kubectl -n app describe pod web-xxxxx-yyyyy
   ```

5. Nếu image vừa đổi qua CD, audit cấp `Metadata` có thể cho biết request `patch` thành công của service account triển khai; cần đối chiếu pipeline/GitOps để biết chính xác commit hoặc image digest.

Không kết luận “Service hỏng” chỉ vì endpoint trống: Service có thể hoạt động bình thường nhưng không có Pod Ready để nhận lưu lượng.

### Tình huống C: Lệnh triển khai bị Forbidden

1. Người triển khai nhận `Error from server (Forbidden)` khi chạy yêu cầu thay đổi.
2. Deployment `generation` và Condition không đổi; có thể **không xuất hiện Event** mới trên workload vì request bị từ chối trước khi lưu thay đổi.
3. Nếu audit bật, bản ghi request với `responseStatus.code=403`, `user.username`, `verb` và `objectRef` giúp phân biệt thiếu quyền của user/service account với lỗi vận hành khác.
4. Kiểm tra read-only:

   ```bash
   kubectl auth can-i patch deployments -n app
   kubectl auth can-i update deployments -n app
   ```

Chỉnh RBAC là thay đổi quyền nhạy cảm; cần xác định verb, resource, namespace thực sự cần trước khi đề xuất cấp quyền.

### Bảng nhận diện nhanh

| Dấu hiệu ban đầu | Condition cần xem | Event cần tìm | Audit có ích khi |
| --- | --- | --- | --- |
| Pod `Pending`, chưa có Node | `PodScheduled` | `FailedScheduling` | Cần biết ai sửa resource requests/affinity |
| Pod không lên vì volume | `Initialized`, `Ready`, trạng thái container | `FailedMount`, `FailedAttachVolume` | Cần truy việc tạo/sửa PVC/Pod |
| Pod crash lặp | `ContainersReady`, `Ready`; container status | `BackOff` | Cần truy ai đổi image/config; xem thêm `kubectl logs --previous` |
| Rollout quá deadline | `Available`, `Progressing`, `ReplicaFailure` | Event của Deployment/ReplicaSet/Pod | Cần truy request triển khai |
| Node không sẵn sàng | Node `Ready`, các Pressure Condition | Event của Node/Pod liên quan | Cần truy thao tác cordon/taint qua API nếu có log |
| Yêu cầu API bị từ chối | Có thể không đổi | Có thể không có | Kiểm tra `403`, danh tính, verb, resource |

## 7. Quy trình đọc tín hiệu khi có sự cố

Đối với một Deployment không khả dụng, có thể dùng chuỗi đọc bằng chứng sau:

```bash
# 1. Đúng cluster và ảnh chụp trạng thái mong muốn/thực tế.
kubectl config current-context
kubectl -n app get deployment web -o wide
kubectl -n app describe deployment web

# 2. Xem ReplicaSet, Pod và vị trí Node.
kubectl -n app get replicasets
kubectl -n app get pods -o wide

# 3. Đọc trạng thái cụ thể của Pod đang lỗi.
kubectl -n app describe pod web-xxxxx-yyyyy
kubectl -n app get pod web-xxxxx-yyyyy -o yaml

# 4. Quét Event có liên quan; lưu ý thời điểm tạo và lặp.
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Sau đó thực hiện lần lượt:

1. **Xác định triệu chứng và object:** ghi namespace, Deployment, ReplicaSet, Pod, UID (nếu cần), cluster/context và thời điểm phát hiện.
2. **Đọc Condition và các bộ đếm:** điều gì đang `False`/`Unknown`, `reason`/`message` nói gì, controller đã quan sát generation mới chưa?
3. **Đọc Event của đúng object:** tìm Warning gần thời gian lỗi, đọc cả message và số lần lặp; đi tiếp đến Node, PVC, ReplicaSet khi cần.
4. **Truy nguyên thay đổi bằng audit nếu có:** lọc theo object/namespace/thời gian, kiểm tra user/service account, verb, status code; đối chiếu GitOps/CI/CD.
5. **Kiểm chứng giả thuyết:** ví dụ thiếu CPU phải có bằng chứng scheduling; lỗi image phải có bằng chứng pull; lỗi RBAC phải có thông báo Forbidden hoặc bản ghi 403.
6. **Đề xuất hành động cụ thể và xác minh sau thay đổi:** đối chiếu Condition, replica, Event mới, log ứng dụng, readiness và lưu lượng. Tách quyền điều tra khỏi quyền sửa cụm.

Khi sự cố diễn ra nhanh, hãy lưu ngay các kết quả quan trọng vào hệ thống incident/ticket được phép, vì Event có thể hết hạn hoặc bị thay thế. Loại bỏ token, Secret, thông tin cá nhân và trường nhạy cảm khỏi ảnh chụp/log trước khi chia sẻ.

## 8. Những bẫy thường gặp và thực hành vận hành an toàn

- **Chỉ nhìn cột `STATUS`:** `Running` không bảo đảm Pod Ready; `Progressing=True` không bảo đảm Deployment Available. Cần đọc Condition chi tiết, replica và nguyên nhân.
- **Xem Event là sự thật tuyệt đối:** Event có thể thiếu, lặp hoặc hết TTL; không thấy Event không loại trừ lỗi.
- **Nhầm `False` luôn là hỏng:** `Node.DiskPressure=False` là trạng thái bình thường; phải hiểu nghĩa Condition theo loại resource.
- **Đọc Condition cũ sau khi vừa apply:** so `metadata.generation` với `status.observedGeneration` và chờ controller reconcile.
- **Nhầm audit với log container:** Audit trả lời *ai yêu cầu API làm gì*; lỗi runtime cần thêm Pod/Node Event, container status, log ứng dụng hoặc log kubelet (nếu được phép).
- **Đánh đồng có cấu hình audit và có dữ liệu truy cập:** backend có thể không được bật, bị giới hạn policy, hết retention, trễ chuyển tiếp hoặc thiếu quyền xem.
- **Bật `RequestResponse` cho mọi thứ:** có thể thu body chứa Secret hoặc dữ liệu nhạy cảm, gây tăng dung lượng. Áp dụng mức ghi tối thiểu đáp ứng yêu cầu, kiểm soát truy cập, lọc/redact phù hợp và chính sách retention.
- **Coi mọi request thành công là rollout thành công:** HTTP `200` xác nhận API server đã xử lý yêu cầu; việc controller đưa workload đến trạng thái mong muốn vẫn diễn ra bất đồng bộ và phải xác minh bằng Condition/Event.

Trong Kubernetes, **desired state** được khai báo ở `spec`; các controller liên tục reconcile rồi phản ánh ở `status`. Event giải thích nhiều bước trong quá trình đó, còn Audit log bổ sung lịch sử **yêu cầu vào API server** khi cụm có khả năng ghi và truy cập. Đọc đúng cả ba lớp giúp chuyển từ “Pod lỗi” sang kết luận kiểm chứng được như “scheduler không tìm được Node đủ CPU”, “kubelet không pull được image”, hoặc “pipeline bị RBAC từ chối”, và chọn bước xử lý phù hợp với quyền vận hành hiện có.
# Đọc Event, condition và audit log theo khả năng cụm

## Mục tiêu

Trong chương **Quan sát hệ thống**, vận hành Kubernetes an toàn không dừng ở việc xem Pod có đang `Running` hay không. Khi một Deployment không sẵn sàng, Pod bị kẹt `Pending` hoặc cấu hình thay đổi bất ngờ, người vận hành cần phối hợp **Event**, **condition** và **audit log** để trả lời ba câu hỏi khác nhau:

- **Điều gì vừa xảy ra với tài nguyên?** Xem Kubernetes Event.
- **Trạng thái hiện tại của tài nguyên có đáp ứng mong muốn không?** Xem các condition.
- **Ai đã thực hiện yêu cầu gì lên Kubernetes API, vào lúc nào và kết quả ra sao?** Tra audit log **nếu cụm có cấu hình ghi và cho phép truy cập**.

Sau bài học, bạn sẽ biết đọc, lọc, đối chiếu ba nguồn này; áp dụng vào điều tra lỗi scheduling, rollout và thay đổi tài nguyên; nhận ra giới hạn về thời gian lưu giữ, quyền truy cập và mức độ quan sát của từng cluster. Nội dung gắn với mục tiêu module Kubernetes: triển khai, cập nhật, giám sát, khắc phục sự cố workload theo trạng thái mong muốn và nguyên tắc vận hành an toàn.

## 1. Ba nguồn dữ liệu bổ trợ nhau

| Nguồn | Dữ liệu điển hình | Câu hỏi trả lời tốt nhất | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Kubernetes Event** | `FailedScheduling`, `FailedMount`, `Pulled`, `BackOff`; thời điểm, loại, lý do, thông điệp, đối tượng liên quan | “Vừa có chuyện gì xảy ra trong quá trình điều phối/vận hành?” | Event thường tồn tại ngắn hạn, có thể được gộp hoặc lược bỏ; **không phải nhật ký kiểm toán đầy đủ**. |
| **Condition** trong `status` | `Ready=False`, `PodScheduled=False`, `Available=False`, `DiskPressure=True` kèm `reason` và `message` | “Đối tượng hiện đang ở trạng thái nào, và vì sao?” | Chủ yếu là **ảnh chụp trạng thái hiện tại**, không cung cấp toàn bộ lịch sử chuyển trạng thái. |
| **API audit log** | Người gọi, nhóm, địa chỉ nguồn, hành động API, đối tượng, thời điểm, mã phản hồi | “Ai gọi API để đọc/tạo/sửa/xóa tài nguyên?” | Chỉ có khi control plane được cấu hình audit và policy ghi sự kiện phù hợp; vị trí truy cập phụ thuộc loại cluster. |

```mermaid
flowchart TB
    I["Sự cố: Deployment chưa sẵn sàng"] --> E["Event<br/>FailedScheduling / FailedMount / BackOff"]
    I --> C["Condition<br/>Ready / PodScheduled / Available"]
    I --> A["Audit log (nếu có)<br/>Ai patch/update/delete qua API?"]
    E --> T["Đối chiếu Pod, namespace,<br/>thời gian, UID"]
    C --> T
    A --> T
    T --> D["Khoanh vùng nguyên nhân<br/>và quyết định bước xử lý"]
```

Ba nguồn có ngữ nghĩa khác nhau:

- Event là **đối tượng API Kubernetes**, thường do scheduler, kubelet hoặc controller phát sinh.
- Condition là **trường bên trong tài nguyên**, phổ biến ở `.status.conditions[]`, do controller hoặc thành phần liên quan cập nhật.
- Audit log là bản ghi về **yêu cầu tới API server**, chịu sự chi phối của cấu hình audit policy và backend lưu trữ. Đây không phải loại Event có thể xem đồng nhất bằng `kubectl get events`.

Một sự cố có thể có Event và condition nhưng không có audit record tương ứng; ngược lại, một yêu cầu API thành công có thể có audit record nhưng không tạo Event đáng chú ý.

## 2. Xác nhận đúng cluster, namespace và quyền đọc

Trước khi điều tra, hãy kiểm tra context để tránh phân tích nhầm cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl get pods -n shop
```

Trong các ví dụ tiếp theo, `shop` là namespace minh họa; hãy thay bằng namespace thực tế. Tên `checkout-api` và `checkout-api-abc123` cũng là ví dụ, không phải đối tượng chắc chắn có trong cluster của bạn.

Kiểm tra quyền đang có của danh tính kubectl:

```bash
kubectl auth can-i list events -n shop
kubectl auth can-i get pods -n shop
kubectl auth can-i get deployments -n shop
kubectl auth can-i get nodes
```

Kết quả `yes` hay `no` phản ánh khả năng thực hiện hành động được hỏi bằng **danh tính hiện tại**. Quyền truy cập audit log thường được kiểm soát ngoài lệnh `kubectl auth can-i`, ví dụ qua quyền của nền tảng quản lý cluster hoặc hệ thống thu thập log.

Nếu nhận `Forbidden`, hãy xác định quyền cần thiết để yêu cầu người quản trị cấp theo nguyên tắc tối thiểu. Không tự giả định bạn có thể truy cập control plane hoặc nhật ký audit.

## 3. Đọc Kubernetes Event

### 3.1. Xem Event theo namespace và phạm vi

Các lệnh thường dùng:

```bash
# Event của một namespace, xếp theo thời điểm tạo đối tượng Event
kubectl get events -n shop --sort-by=.metadata.creationTimestamp

# Chỉ những Event loại Warning
kubectl get events -n shop \
  --field-selector type=Warning \
  --sort-by=.metadata.creationTimestamp

# Event của toàn cluster nếu có quyền list trên các namespace
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Xem chi tiết một đối tượng và các Event liên quan được liệt kê
kubectl describe pod checkout-api-abc123 -n shop
```

Khi cần lọc Event liên quan tới một Pod, với giao diện trường của **core/v1 Event** có thể dùng:

```bash
kubectl get events -n shop \
  --field-selector involvedObject.kind=Pod,involvedObject.name=checkout-api-abc123 \
  --sort-by=.metadata.creationTimestamp
```

Kubernetes còn có API `events.k8s.io/v1`, dùng các trường như `regarding` và `eventTime` thay cho một số trường cũ. Vì vậy, các đường dẫn trường trong bộ lọc hoặc bản YAML/JSON có thể khác theo API được truy vấn. Nếu bộ lọc không hỗ trợ trên cluster, `kubectl describe pod` là điểm xuất phát dễ dùng để xem Event của đối tượng.

Các bản `kubectl` hỗ trợ lệnh `kubectl events` còn có cú pháp tập trung vào Event:

```bash
# Dùng khi bản kubectl của bạn hỗ trợ kubectl events
kubectl events -n shop --types=Warning
kubectl events -n shop --for pod/checkout-api-abc123
kubectl events -n shop --types=Warning --watch
```

Kiểm tra `kubectl events --help` nếu bản client không nhận một cờ. Với `kubectl get events -w`, bạn cũng có thể xem các thay đổi Event mới được quan sát khi kết nối còn mở. Cả hai cách theo dõi đều phụ thuộc quyền `watch` và không phục hồi lịch sử đã hết hạn.

### 3.2. Hiểu các trường trong Event

Ví dụ bảng kết quả minh họa:

```text
LAST SEEN   TYPE      REASON             OBJECT                         MESSAGE
18s         Warning   FailedScheduling   pod/checkout-api-abc123       0/3 nodes are available: ...
10s         Normal    Scheduled          pod/checkout-api-abc123       Successfully assigned ...
5s          Warning   FailedMount        pod/checkout-api-abc123       MountVolume.SetUp failed ...
```

Đọc theo chiều:

1. **Object/Regarding**: sự kiện gắn với tài nguyên nào; xác định namespace và Pod cụ thể.
2. **Type**: thường là `Normal` hoặc `Warning`. `Warning` giúp ưu tiên điều tra nhưng không có nghĩa mọi `Normal` đều không quan trọng.
3. **Reason**: mã ngắn do thành phần phát Event cung cấp, ví dụ `FailedScheduling`.
4. **Message/Note**: diễn giải chi tiết, chẳng hạn node không khớp `nodeSelector`, không mount được volume, hoặc pull image thất bại.
5. **Thời gian và số lần**: các Event tương tự có thể được tổng hợp, tăng bộ đếm và cập nhật lần quan sát cuối.

Các trường cụ thể tùy phiên bản API; ví dụ, core/v1 có thể cung cấp `firstTimestamp`, `lastTimestamp`, `count`, `involvedObject`, còn `events.k8s.io/v1` dùng `eventTime`, `series`, `regarding`. Có thể kiểm tra cấu trúc thực tế:

```bash
kubectl get events -n shop -o yaml
kubectl get events -n shop -o json
```

**Chú ý thời gian:** `--sort-by=.metadata.creationTimestamp` sắp xếp theo **thời gian tạo đối tượng Event**, không nhất thiết phản ánh lần xuất hiện mới nhất của một Event đã được gộp nhiều lần. Dùng trường “last seen” hoặc timestamp thực tế nếu cần dựng timeline chính xác.

### 3.3. Event phù hợp cho điều gì và thiếu điều gì?

Một số tín hiệu quen thuộc:

| Event reason | Hướng điều tra ban đầu |
| --- | --- |
| `FailedScheduling` | Tài nguyên CPU/RAM, taint/toleration, node affinity, node selector, quota hoặc hạn chế scheduling |
| `FailedMount` | PVC, Secret/ConfigMap, CSI driver, quyền mount hoặc node |
| `ErrImagePull` / `ImagePullBackOff` | Tên image, registry, quyền kéo image, mạng đến registry |
| `BackOff` | Container khởi động lại liên tục; xem `kubectl logs --previous` và trạng thái container |
| `Unhealthy` | Liveness/readiness/startup probe không đạt; xem cấu hình probe và ứng dụng |
| `Killing` | Kubelet dừng container; phải xem lý do và bối cảnh trước khi kết luận |

Đừng coi Event là dữ liệu điều tra dài hạn. Kubernetes có thể cấu hình thời gian lưu Event ngắn, ví dụ khoảng một giờ trong thiết lập API server thường gặp; giá trị thực phụ thuộc cụm. Khi Event hết hạn, bị dọn dẹp hoặc hệ thống không phát Event, `kubectl get events` có thể không cho thấy điều đã xảy ra trước đó.

## 4. Đọc condition của Pod, Deployment và Node

### 4.1. Condition là một phần của trạng thái tài nguyên

Một condition thường có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `type` | Loại điều kiện, ví dụ `Ready`, `Available`, `PodScheduled` |
| `status` | `True`, `False` hoặc `Unknown` |
| `reason` | Lý do ngắn, do thành phần cập nhật trạng thái cung cấp |
| `message` | Thông điệp bổ sung để giải thích hoặc chẩn đoán |
| `lastTransitionTime` | Mốc gần nhất giá trị condition chuyển trạng thái, nếu API tài nguyên có trường này |
 
Các condition không phải một danh sách sự kiện lịch sử. Một condition có thể hiện `False` trong nhiều phút; `lastTransitionTime` thường không đổi trong khoảng đó dù controller tiếp tục kiểm tra. Một số tài nguyên có thêm `observedGeneration` để biết trạng thái được tính dựa trên phiên bản spec nào.

### 4.2. Pod conditions

Xem trạng thái tổng quan:

```bash
kubectl get pod checkout-api-abc123 -n shop -o wide
kubectl describe pod checkout-api-abc123 -n shop
```

Liệt kê rõ từng condition, trạng thái, lý do và thông điệp:

```bash
kubectl get pod checkout-api-abc123 -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Các Pod condition phổ biến gồm:

- `PodScheduled`: scheduler đã xếp Pod lên node hay chưa.
- `Initialized`: các init container bắt buộc đã hoàn tất điều kiện khởi tạo hay chưa (ngữ nghĩa có thể phụ thuộc sidecar kiểu init container).
- `ContainersReady`: các container ứng dụng đã sẵn sàng hay chưa.
- `Ready`: Pod sẵn sàng nhận lưu lượng theo cơ chế readiness và điều kiện bổ sung nếu được cấu hình.

**`phase=Running` không đồng nghĩa `Ready=True`.** Container có thể đang chạy nhưng readiness probe chưa đạt nên Service chưa nên định tuyến lưu lượng đến Pod.

Ví dụ minh họa kết quả đã giản lược:

```text
PodScheduled     False   Unschedulable   0/3 nodes are available: ...
Initialized      True
Ready            False   ContainersNotReady   containers with unready status: [app]
```

Trong thực tế, một số condition có thể chưa xuất hiện hoặc giá trị khác ví dụ; điều này phụ thuộc tiến trình điều phối và API resource.

### 4.3. Deployment conditions và tiến độ rollout

```bash
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop

kubectl get deployment checkout-api -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl rollout status deployment/checkout-api -n shop --timeout=90s
```

Các condition Deployment thường gặp:

| Condition | Gợi ý cách đọc |
| --- | --- |
| `Available` | `True` khi Deployment đạt mức availability tối thiểu theo chiến lược và số replica đang có |
| `Progressing` | Phản ánh quá trình tiến triển rollout; cần xem cả `reason` và số replica thực tế |
| `ReplicaFailure` | Controller gặp lỗi khi tạo/xóa replica, có thể liên quan quota hoặc permission |

Điều quan trọng là so sánh **mong muốn** và **quan sát được**: `.spec.replicas`, `.status.replicas`, `.status.readyReplicas`, `.status.availableReplicas`, `.status.updatedReplicas`.

```bash
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'

kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.metadata.generation}{" spec generation / "}{.status.observedGeneration}{" observed generation\n"}'
```

Nếu `observedGeneration` nhỏ hơn `metadata.generation`, controller có thể chưa xử lý xong spec mới; đừng vội coi các condition đang thấy là kết luận cuối cùng cho thay đổi vừa gửi.

### 4.4. Node conditions

Trong lỗi scheduling hoặc node bất ổn, condition Node có thể bổ sung ngữ cảnh:

```bash
kubectl get nodes
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Các điều kiện thường gặp: `Ready`, `MemoryPressure`, `DiskPressure` và `PIDPressure`. `Ready=False/Unknown` có thể chỉ node không hoạt động bình thường; `DiskPressure=True` cho biết node đang chịu áp lực đĩa. Cần đọc cả `reason`, `message`, Event và dữ liệu node để hiểu nguyên nhân.

Việc đọc Node là quyền ở phạm vi cluster và có thể bị giới hạn bởi RBAC.

### 4.5. Chờ điều kiện thay vì tự đọc kết quả nhiều lần

Khi bạn cần xác nhận readiness của một Pod cụ thể:

```bash
kubectl wait -n shop --for=condition=Ready \
  pod/checkout-api-abc123 --timeout=90s
```

Hoặc chờ điều kiện Deployment:

```bash
kubectl wait -n shop --for=condition=Available \
  deployment/checkout-api --timeout=90s
```

`kubectl wait` kết thúc theo điều kiện/timeout; nó không giải thích nguyên nhân lỗi. Nếu timeout, quay về `describe`, condition và Event để phân tích.

## 5. Đọc Kubernetes API audit log khi cụm có hỗ trợ

### 5.1. Audit log ghi nhận hoạt động nào?

Audit của Kubernetes API server ghi lại các yêu cầu gửi vào API server theo **audit policy**. Bản ghi có thể giúp xác định:

- Người gọi: `user.username`, `user.groups`; danh tính có thể là tài khoản người dùng, ServiceAccount hoặc thành phần hệ thống.
- Hành động: `verb` như `get`, `list`, `create`, `update`, `patch`, `delete`.
- Đối tượng: `objectRef.resource`, `objectRef.namespace`, `objectRef.name`; hoặc `requestURI` nếu không có objectRef đầy đủ.
- Thời điểm và kết quả: `requestReceivedTimestamp`, `stageTimestamp`, `responseStatus.code`, `stage`.
- Nguồn truy cập: `sourceIPs`, `userAgent`; dữ liệu có sẵn tùy ngữ cảnh yêu cầu.

Ví dụ **minh họa đã làm giả dữ liệu** của một bản ghi audit tại mức `Metadata`:

```json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "6e317514-4f6a-44fb-8ce4-2dfd0187dc25",
  "stage": "ResponseComplete",
  "requestURI": "/apis/apps/v1/namespaces/shop/deployments/checkout-api",
  "verb": "patch",
  "user": {
    "username": "operator@example.com",
    "groups": ["developers"]
  },
  "sourceIPs": ["192.0.2.10"],
  "objectRef": {
    "resource": "deployments",
    "namespace": "shop",
    "name": "checkout-api",
    "apiGroup": "apps",
    "apiVersion": "v1"
  },
  "responseStatus": {
    "metadata": {},
    "code": 200
  },
  "requestReceivedTimestamp": "2026-11-29T02:10:15Z",
  "stageTimestamp": "2026-11-29T02:10:15Z"
}
```

Bản ghi trên cho thấy một yêu cầu `patch` Deployment đã được API server xử lý với mã `200`. Nó **không tự chứng minh** rằng các Pod mới đã đạt readiness: điều đó cần xem rollout, Deployment condition, Pod condition và Event sau thời điểm thay đổi.

### 5.2. Phụ thuộc policy, backend và loại cluster

Audit log có thể **không tồn tại** nếu hệ thống không bật cơ chế audit, policy không ghi yêu cầu tương ứng hoặc dữ liệu đã hết hạn lưu trữ. Kubernetes hỗ trợ các mức audit policy chính:

| Audit level | Thông tin có thể được ghi |
| --- | --- |
| `None` | Không ghi bản ghi audit cho yêu cầu khớp policy |
| `Metadata` | Metadata của yêu cầu và phản hồi, không ghi nội dung request/response body |
| `Request` | Metadata cộng nội dung request, không gồm nội dung response |
| `RequestResponse` | Metadata và nội dung request/response (khi phù hợp) |

Audit có các giai đoạn như `RequestReceived`, `ResponseStarted`, `ResponseComplete` và `Panic`. Policy có thể bỏ qua một số stage; mỗi yêu cầu có thể tạo nhiều bản ghi theo stage nếu cấu hình cho phép. Không nên đếm số dòng audit như số lượng thao tác duy nhất mà chưa đối chiếu `auditID` và `stage`.

Cách tìm log phụ thuộc mô hình vận hành:

| Mô hình cluster | Điểm tìm audit log |
| --- | --- |
| **Self-managed** | Kiểm tra cấu hình kube-apiserver `--audit-policy-file` và audit backend file (chẳng hạn `--audit-log-path`) hoặc webhook; xem nơi log được gửi đến theo quyền quản trị |
| **Managed Kubernetes** | Kiểm tra tài liệu và bảng điều khiển của nhà cung cấp; audit control plane thường cần được bật/chọn loại log, gửi đến dịch vụ log tương ứng |
| **Cluster tích hợp logging/SIEM** | Tra kho dữ liệu đã thu thập, theo tenant/cluster, thời gian và quyền truy cập được cấp |

**Không có một lệnh `kubectl get audit-logs` chuẩn áp dụng cho mọi cluster.** `kubectl get events` hiển thị Kubernetes Event, không truy vấn audit log. `kubectl logs` đối với Pod ứng dụng cũng không phải cách mặc định để lấy audit log từ control plane, đặc biệt ở managed cluster.

Khi không có quyền xem cấu hình control plane, hãy hỏi quản trị viên: cụm có bật API audit không, policy ghi resource/verb nào, backend lưu ở đâu, giữ bao lâu và ai được quyền truy cập.

### 5.3. Đọc audit log theo một câu hỏi cụ thể

Ví dụ câu hỏi: **“Ai đã sửa Deployment `checkout-api` trong khoảng 09:00–09:15?”**

Từ hệ thống audit logging được cấp quyền truy cập:

1. Chọn đúng **cluster** và cửa sổ thời gian, đồng nhất múi giờ.
2. Lọc `objectRef.namespace=shop`, `objectRef.resource=deployments`, `objectRef.name=checkout-api`. Nếu objectRef thiếu, xét thêm `requestURI`.
3. Tìm `verb=patch` hoặc `update`; cân nhắc `create`/`delete` nếu điều tra thay thế tài nguyên.
4. Đọc `user.username`, `sourceIPs`, `userAgent`, `responseStatus.code`; ưu tiên stage `ResponseComplete` để xem kết quả.
5. Dùng `auditID` để gộp các stage của cùng yêu cầu; đối chiếu thời điểm với `.metadata.generation`, rollout, Pod mới và các Event.

Nếu đã có file audit **JSON Lines** được xuất hợp lệ và máy cục bộ có `jq`, có thể lọc theo các trường chuẩn:

```bash
jq 'select(.objectRef.namespace == "shop"
  and .objectRef.resource == "deployments"
  and .objectRef.name == "checkout-api"
  and (.verb == "patch" or .verb == "update"))
  | {stageTimestamp, auditID, stage, verb, user: .user.username,
     code: .responseStatus.code}' audit.jsonl
```

Ví dụ chỉ dành cho bản log JSON Lines sẵn có; không phải lệnh truy cập audit trực tiếp từ mọi cluster. Một số dịch vụ đám mây bọc audit trong schema riêng, khi đó cần chuyển đổi hoặc lọc theo trường tương đương.

### 5.4. Các giới hạn và rủi ro khi đọc audit

- **Policy quyết định độ bao phủ.** Không tìm thấy bản ghi không chứng minh không có người gọi API.
- **Mã phản hồi quyết định kết quả ở tầng API.** `403` thường phản ánh yêu cầu bị từ chối quyền; `200` hoặc `201` cho thấy API đã xử lý thành công, nhưng workload có thể vẫn chưa đạt trạng thái mong muốn.
- **Nội dung audit có thể nhạy cảm.** Các mức `Request` hoặc `RequestResponse` có nguy cơ ghi nội dung tài nguyên, bao gồm thông tin nhạy cảm tùy policy. Cần áp dụng chính sách phân quyền, che dữ liệu và lưu giữ phù hợp.
- **Audit không bao phủ mọi thay đổi ngoài API.** Sự cố node, tiến trình nội bộ hoặc log ứng dụng cần thêm nguồn quan sát tương ứng.
- **Phạm vi retention hữu hạn.** Muốn điều tra xuyên ngày hoặc phục vụ kiểm toán, cần cấu hình xuất và lưu giữ đáp ứng nhu cầu.

## 6. Quy trình chẩn đoán kết hợp

### Tình huống A — Pod `Pending` quá lâu

1. `kubectl get pod` và `kubectl describe pod` để xác định node đã được gán hay chưa.
2. Đọc `PodScheduled` và `reason`; nếu `False/Unschedulable`, ghi lại thông điệp.
3. Xem `FailedScheduling` trong Event để biết lý do cụ thể như thiếu tài nguyên, taint hay node selector.
4. Kiểm tra Node condition, labels, taints và tài nguyên (trong phạm vi quyền).
5. Điều chỉnh cấu hình workload hoặc năng lực cluster theo quy trình thay đổi; sau đó theo dõi condition/Event mới.

Ở đây audit log thường không phải bước đầu tiên. Nếu có nghi vấn ai vừa thay đổi `nodeSelector` hoặc `tolerations`, tra audit tương ứng nếu khả dụng.

### Tình huống B — Deployment rollout nhưng Pod không sẵn sàng

```bash
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get events -n shop --field-selector type=Warning \
  --sort-by=.metadata.creationTimestamp
```

Đọc `Available`/`Progressing` của Deployment, đối chiếu `readyReplicas` và `observedGeneration`. Chọn đúng Pod mới để xem `Ready`, `ContainersReady` và Event. Nếu container crash, đọc thêm log ứng dụng, gồm `kubectl logs -p` khi có phiên trước. Nếu nghi rollout bắt nguồn từ thao tác ngoài kế hoạch, mới chuyển sang audit để xem `patch`/`update` của Deployment.

### Tình huống C — Tài nguyên bị xóa ngoài dự kiến

Event và condition thường **không đủ** để khôi phục lịch sử sau khi đối tượng đã biến mất. Kiểm tra trạng thái controller và tài nguyên thay thế, sau đó tra audit log theo `delete`, `objectRef`, `auditID` nếu policy/retention cho phép. Có thể đối chiếu thêm lịch sử GitOps, CI/CD hoặc change management nếu tổ chức sử dụng.

### Bảng chọn tín hiệu khi điều tra

| Câu hỏi | Nguồn ưu tiên | Nguồn bổ sung |
| --- | --- | --- |
| “Vì sao Pod chưa được scheduling?” | `PodScheduled` và Event `FailedScheduling` | Node condition, Node labels/taints |
| “Vì sao Pod Running mà không nhận traffic?” | `Ready`, `ContainersReady`, readiness probe | Event `Unhealthy`, log ứng dụng, Service/EndpointSlice |
| “Vì sao rollout chưa hoàn tất?” | Deployment condition và số replica | Pod condition, Event, container logs |
| “Ai đã patch Deployment?” | API audit log **nếu được bật và lưu** | Lịch sử CD/GitOps, trạng thái sau thay đổi |
| “Yêu cầu API bị Forbidden do ai gửi?” | Audit `user`, `verb`, `responseStatus` nếu có | `kubectl auth can-i` cho danh tính đang kiểm tra |

## 7. Thực hành: tái hiện `FailedScheduling` và đọc condition/Event

Bài lab tạo một Pod không thể schedule vì `nodeSelector` không khớp node. Nó không cần cố ý phá container hoặc thay đổi Node. Chỉ chạy trên cluster học tập nơi bạn được cấp quyền tạo namespace/Pod.

### 7.1. Tạo môi trường

```bash
kubectl create namespace observability-lab
```

Lưu manifest sau thành `pending-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pending-demo
  namespace: observability-lab
  labels:
    app: observability-demo
spec:
  nodeSelector:
    training.example.invalid/schedule: "never-matched"
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

Áp dụng:

```bash
kubectl apply -f pending-demo.yaml
kubectl get pod pending-demo -n observability-lab -o wide
```

Đầu vào này giả định không Node nào có label `training.example.invalid/schedule=never-matched`; nếu một Node tình cờ có label đó, hãy chọn một cặp label/value khác chưa có. Khi không khớp, Pod ở `Pending` và không được scheduler gán node.

### 7.2. Đối chiếu Event và condition

```bash
# Đọc chi tiết Pod và mục Events
kubectl describe pod pending-demo -n observability-lab

# Đọc Event theo thứ tự tạo
kubectl get events -n observability-lab \
  --sort-by=.metadata.creationTimestamp

# Đọc các Pod condition
kubectl get pod pending-demo -n observability-lab \
  -o jsonpath='{range .status.conditions[*]}{.type}{" = "}{.status}{"; "}{.reason}{"; "}{.message}{"\n"}{end}'
```

Quan sát dự kiến sau khi scheduler đã xử lý:

- Condition `PodScheduled=False` có `reason=Unschedulable`.
- Event `Warning/FailedScheduling` có thông điệp về Node không phù hợp selector/affinity (câu chữ và số lượng node thay đổi theo cluster).
- `kubectl get pod` hiển thị `Pending` nhưng một mình trạng thái này không cho biết đủ nguyên nhân.

Các condition có thể cập nhật trước hoặc sau khi Event hiển thị; nếu chưa thấy dữ liệu, hãy kiểm tra lại sau khi scheduler thực hiện vòng scheduling và xem quyền `get/list`.

### 7.3. Minh họa dấu vết audit có điều kiện

Thêm annotation vào Pod; hành động này thay đổi metadata qua API nhưng **không nhằm làm Pod được scheduling**:

```bash
kubectl annotate pod pending-demo -n observability-lab \
  exercise=reviewed --overwrite
```

Nếu cụm có audit logging, policy ghi các yêu cầu `patch` Pod và bạn có quyền truy cập backend audit, hãy lọc theo namespace `observability-lab`, tên `pending-demo`, `verb=patch` và thời gian thực hiện. Từ đó kiểm tra danh tính thực thi cùng mã phản hồi.

Nếu không có audit log phù hợp, **không coi bài lab là thất bại**: đó là giới hạn hoặc cấu hình quan sát của cluster, cần được ghi nhận rõ. Annotation thay đổi thành công cũng không bắt buộc tạo Kubernetes Event liên quan.

### 7.4. Dọn dẹp tài nguyên lab

```bash
kubectl delete pod pending-demo -n observability-lab
kubectl delete namespace observability-lab
```

Chỉ xóa namespace khi bạn đã tạo riêng namespace này cho bài lab và không có tài nguyên khác cần giữ.

## 8. Các lỗi diễn giải thường gặp

| Hiện tượng | Điều cần kiểm chứng |
| --- | --- |
| Không thấy Event nào | Có đúng cluster/namespace không? Event đã hết hạn hoặc controller chưa phát Event? Có đủ quyền `list` không? |
| Event `FailedScheduling` đã hết nhưng Pod vẫn `Pending` | Event có thể bị gộp/hết hạn; đọc `PodScheduled` và trạng thái scheduler hiện tại. |
| `Ready=True` trong một Pod nhưng Deployment vẫn thiếu replica | Xem các Pod còn lại, `readyReplicas`, `availableReplicas`, `observedGeneration` và Deployment conditions. |
| Deployment `Progressing=True` nhưng rollout chưa xong | `Progressing` không bảo đảm rollout đã hoàn tất; xem `reason`, các replica và `kubectl rollout status`. |
| Không có audit record cho thao tác đã biết | Kiểm tra audit policy, backend, cluster, khoảng thời gian, retention, stage và quyền truy cập. |
| Có nhiều audit lines cho một thao tác | Một API request có thể sinh nhiều stage; dùng `auditID` để đối chiếu. |
| Dữ liệu ba nguồn có timestamp khác nhau | Kiểm tra UTC/múi giờ, thời điểm tạo so với thời điểm quan sát gần nhất, và độ trễ thu thập. |
| `Forbidden` khi xem events hoặc nodes | Xác định quyền `get/list/watch` phù hợp và yêu cầu cấp quyền tối thiểu. |

Để bảo vệ môi trường production, hãy dùng lệnh đọc (`get`, `describe`) trước; mọi thao tác `annotate`, `apply` hay `delete` trong lab đều phải thực hiện ở môi trường được phép. Khi chia sẻ kết quả điều tra, che token, địa chỉ IP nội bộ, danh tính nhạy cảm và các trường request/response có dữ liệu bí mật.

## 9. Ghi nhớ nhanh

| Mục đích | Lệnh hoặc nơi cần xem |
| --- | --- |
| Liệt kê Event | `kubectl get events -n <ns> --sort-by=.metadata.creationTimestamp` |
| Chỉ Event cảnh báo | `kubectl get events -n <ns> --field-selector type=Warning` |
| Event liên quan Pod | `kubectl describe pod <pod> -n <ns>` |
| Condition của Pod | `kubectl get pod <pod> -n <ns> -o jsonpath='{.status.conditions}'` |
| Condition của Deployment | `kubectl describe deployment <name> -n <ns>` |
| Condition của Node | `kubectl describe node <node>` |
| Ai gọi API để sửa/xóa tài nguyên? | Truy vấn backend **API audit log nếu cluster đã bật, ghi và cho phép truy cập** |
| Theo dõi Pod sẵn sàng | `kubectl wait --for=condition=Ready pod/<pod> -n <ns> --timeout=90s` |

Khi điều tra, hãy giữ cùng **cluster, namespace, tên/UID tài nguyên và khoảng thời gian** trên tất cả nguồn. Event giải thích triệu chứng phát sinh, condition cho biết trạng thái đang được controller báo cáo, còn audit log hỗ trợ truy nguyên thao tác API theo khả năng thực tế của cluster.

### Tài liệu tham khảo Kubernetes

- [Kubernetes Events (`kubectl events`)](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_events/)
- [`kubectl describe`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_describe/)
- [Pod Conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-conditions)
- [Nodes and Conditions](https://kubernetes.io/docs/concepts/architecture/nodes/#condition)
- [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
