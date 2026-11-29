# Theo dõi số Pod mong muốn, sẵn sàng và node chưa được bao phủ

> **Chương:** DaemonSet  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes duy trì **trạng thái mong muốn** qua các controller. Deployment thường đặt mục tiêu "cần N replica cho ứng dụng", còn **DaemonSet** đặt mục tiêu khác: "trên **mỗi node đủ điều kiện**, cần có một Pod của tác nhân này". Vì thế, theo dõi DaemonSet phải trả lời được không chỉ *bao nhiêu Pod đang chạy* mà còn *node nào phải có Pod, node nào đã có, node nào có Pod nhưng chưa Ready và node nào bị chạy sai phạm vi*. Đây là kỹ năng quan trọng khi vận hành agent thu thập logs/metrics, thành phần mạng, bảo mật hoặc quản lý node.

## Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Giải thích sự khác biệt giữa **DaemonSet**, **Deployment**, **Pod**, scheduler và kubelet.
2. Xác định **node đủ điều kiện** để chạy DaemonSet bằng selector/affinity, taints/tolerations, trạng thái node và chính sách cụm.
3. Đọc đúng `status.desiredNumberScheduled`, `currentNumberScheduled`, `numberReady`, `numberAvailable`, `updatedNumberScheduled`, `numberUnavailable` và `numberMisscheduled`.
4. Phân biệt **thiếu Pod trên node**, **Pod đã có nhưng chưa Ready**, **Pod cũ chưa cập nhật** và **Pod nằm trên node không còn được chọn**.
5. Dùng `kubectl get/describe`, Pod/node labels, Events và logs để đối chiếu **từng node** thay vì chỉ nhìn tổng số.
6. Hiểu ảnh hưởng của RollingUpdate, `maxUnavailable`, `maxSurge`, `minReadySeconds`, taints và tài nguyên lên khả năng bao phủ.
7. Triển khai DaemonSet thực hành **không đặc quyền**, chỉ chọn node lab được gắn nhãn, rồi mô phỏng Pod NotReady có kiểm soát.
8. Thiết lập cách diễn giải metric/cảnh báo và quy trình khắc phục sự cố không gây gián đoạn các agent hệ thống.

## 1. DaemonSet khác Deployment ở câu hỏi "bao nhiêu Pod?"

Với Deployment, số Pod mong muốn thường do `spec.replicas` hoặc Horizontal Pod Autoscaler (HPA) chi phối. Bạn có thể yêu cầu ba replica và scheduler phân bố chúng trên node tùy điều kiện scheduling.

Với DaemonSet, **không có `spec.replicas`**. Controller xác định **tập node phù hợp** rồi cố duy trì một Pod cho DaemonSet trên **mỗi node trong tập đó**. Khi thêm node đủ điều kiện, số Pod mong muốn có thể tăng; khi loại node khỏi tập đủ điều kiện, số Pod mong muốn có thể giảm.

~~~text
Cluster gồm 5 node:

  worker-a   eligible=yes   → agent-a  Ready
  worker-b   eligible=yes   → agent-b  Ready
  worker-c   eligible=yes   → agent-c  NotReady
  worker-d   eligible=yes   → chưa có agent
  control-1  eligible=no    → không mong đợi agent

DaemonSet:
  DESIRED = 4 node cần agent
  CURRENT = 3 node đã có Pod agent phù hợp
  READY = 2 node có agent Ready
  "Chưa được bao phủ" phải điều tra:
    worker-d: thiếu Pod
    worker-c: có Pod, nhưng chưa Ready
~~~

**Điều quan trọng:** `DESIRED=4` không phải "cluster có bốn node" hay "người vận hành đặt replicas=4"; đó là **bốn node mà DaemonSet controller xác định nên có Pod**. Tập node có thể thay đổi theo labels, affinity, taints, tolerations, trạng thái node và thay đổi hạ tầng.

### 1.1. Kiến trúc điều khiển

~~~mermaid
flowchart TD
    A["DaemonSet spec: selector, template, node constraints"] --> B["DaemonSet controller"]
    N["Nodes, labels, taints, topology"] --> B
    B --> E["Tập node nên chạy DaemonSet"]
    E --> PA["Pod cho node A"]
    E --> PB["Pod cho node B"]
    E --> PC["Pod cho node C"]
    PA --> S["Scheduler / kubelet / runtime"]
    PB --> S
    PC --> S
    S --> R["Pod readiness, image, network, volume"]
    R --> ST["DaemonSet status: desired/current/ready/available/updated"]
~~~

DaemonSet controller quyết định **node nào cần có Pod** và tạo Pod dành cho node đó. Trong cơ chế scheduling hiện đại, DaemonSet controller thường tạo Pod với ràng buộc node affinity phù hợp, sau đó **scheduler** xử lý việc gán node; kubelet chạy container. Không nên đồng nhất hành vi controller với việc trực tiếp khởi chạy container.

### 1.2. Các ví dụ sử dụng DaemonSet

| Loại agent | Vì sao thích hợp với DaemonSet? | Điều cần thận trọng |
| --- | --- | --- |
| Agent thu thập log theo node | Muốn có một agent trên mỗi node cần thu log | Quyền đọc host logs, volume, dung lượng và độ nhạy dữ liệu |
| Node metrics exporter | Một điểm quan sát tài nguyên trên mỗi node | Tài nguyên agent, host network/ports, quyền truy cập procfs |
| Network node agent | Thiết lập hoặc quan sát dataplane/CNI trên node | Có thể thuộc hạ tầng thiết yếu; không tự xóa/restart |
| Security/EDR agent | Cần giám sát node được phê duyệt | Có thể cần quyền cao, tác động hiệu năng và bảo mật |
| Storage node plugin | Cung cấp chức năng CSI hoặc device/node integration | Phụ thuộc storage, hostPath, mount và phiên bản driver |
| Node-local proxy/cache | Muốn endpoint gần workload trên từng node | Có thể yêu cầu `hostNetwork`, `hostPort` hoặc ràng buộc node |

**Không phải agent nào cũng cần chạy trên mọi node**. Ví dụ, image-node plugin chỉ cần ở worker Linux có loại ổ phù hợp, không nhất thiết chạy trên control-plane node hoặc node Windows.

### 1.3. So sánh nhanh

| Đặc điểm | Deployment | DaemonSet |
| --- | --- | --- |
| Mục tiêu | Duy trì N Pod của workload | Duy trì Pod trên từng node đủ điều kiện |
| Trường số lượng | `spec.replicas` | **Không có** `spec.replicas` |
| Khi thêm node | Replica không tự tăng chỉ do node tăng | `DESIRED` có thể tăng nếu node mới đủ điều kiện |
| Khi xóa một Pod | ReplicaSet tạo bù theo nhu cầu | DaemonSet controller cố phục hồi Pod trên node tương ứng |
| Lớp sở hữu Pod | Deployment → ReplicaSet → Pod | **DaemonSet → Pod**, không cần ReplicaSet |
| Cập nhật | RollingUpdate/Recreate của Deployment | RollingUpdate/OnDelete của DaemonSet |
| Khi dùng | HTTP API, stateless worker | Node agent, log/metric/network/storage plugin |

## 2. Hiểu đúng "node đủ điều kiện" trước khi đếm Pod

Nếu chỉ lấy **tổng node của cluster** rồi so với số Pod DaemonSet, bạn rất dễ báo động giả. Một DaemonSet có thể chọn **chỉ Linux worker**, **chỉ node có accelerator** hoặc **chỉ nhóm node được quản lý**.

### 2.1. `nodeSelector` và node affinity

Ví dụ:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        workload-pool: observability
~~~

DaemonSet có thể chỉ nhắm tới node thỏa **tất cả** cặp label. Node Windows hoặc node không thuộc `observability` không được tính là cần agent theo lựa chọn này.

Khi yêu cầu linh hoạt hơn, Pod template có thể có `affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution`. Với DaemonSet, controller và scheduler cần phối hợp ràng buộc này khi tạo Pod cho node cụ thể. Ràng buộc kiểu **preferred** thể hiện ưu tiên, khác với **required**. Đừng dùng một nhãn đơn lẻ làm bằng chứng toàn bộ logic eligibility nếu template còn những điều kiện khác.

~~~bash
# Chỉ đọc: labels và phân bố node.
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get nodes -l kubernetes.io/os=linux -o wide

# Xem ràng buộc thực tế trên DaemonSet và Pod template.
kubectl -n kube-system get daemonset TEN_DAEMONSET -o yaml
~~~

`TEN_DAEMONSET` là **placeholder**, phải thay bằng tên có thật, trong namespace mà bạn có quyền xem. Đừng áp dụng/xóa tài nguyên ở `kube-system` để thử lý thuyết.

### 2.2. Taints và tolerations

**Taint** trên node có thể hạn chế những Pod được phép schedule tới node. **Toleration** trên Pod cho biết Pod có thể chấp nhận một taint, nhưng **không tự bắt Pod phải chạy trên node đó**.

Ví dụ một node có:

~~~text
node-role.kubernetes.io/control-plane:NoSchedule
~~~

Nếu DaemonSet không có toleration tương ứng và không có chính sách đặc biệt cho phép, Pod thường **không chạy** trên control-plane node đó. Nhưng trên nhiều cluster thực tế, control-plane nodes còn có label/taint khác nhau; phải **đọc dữ liệu thật**, không giả định mọi cluster đều cùng cách cấu hình.

~~~bash
kubectl describe node TEN_NODE
kubectl -n demo get daemonset TEN_DAEMONSET -o yaml
kubectl -n demo get pod TEN_POD -o yaml
~~~

#### Tolerations đặc biệt của DaemonSet

Kubernetes tự bổ sung một số toleration cho Pod do DaemonSet tạo trong các trường hợp liên quan đến trạng thái node, chẳng hạn `not-ready`, `unreachable`, `disk-pressure`, `memory-pressure`, `pid-pressure` và `unschedulable` (với effect/semantics tương ứng); trường hợp `network-unavailable` có quy tắc riêng cho Pod dùng `hostNetwork`.

Vì vậy:

- **Node bị cordon** không nhất thiết làm DaemonSet dừng tạo/chạy Pod trên node đó.
- **Node NotReady** có thể vẫn có Pod DaemonSet trong API hoặc đủ điều kiện theo một số toleration, nhưng **Pod chưa chắc Ready**.
- **Control-plane taint** do quản trị đặt **không mặc nhiên** thuộc tập các taint DaemonSet tự toleration.
- Tập node thực tế còn phụ thuộc đặc điểm phiên bản Kubernetes, admission, policies và template.

**Đừng loại mọi node `NotReady` khỏi mẫu số bằng tay** khi đối chiếu `desiredNumberScheduled`. Controller có logic scheduling riêng; hãy đọc `status` và phân tích từng node thay vì đoán.

### 2.3. Cordon, drain và Node Ready

| Tình huống | Cần hiểu |
| --- | --- |
| `kubectl cordon` node | Đánh dấu node unschedulable cho scheduling thông thường; không bảo đảm DaemonSet mất eligibility |
| `kubectl drain` node | Thường cần xử lý Pod do DaemonSet quản lý riêng, ví dụ `--ignore-daemonsets`; lệnh không xóa DaemonSet Pod như các workload bị evict bình thường |
| Node `Ready=False/Unknown` | Kubelet/network có thể lỗi; Pod agent có thể không Ready, dù controller vẫn tính node thuộc tập nên chạy |
| Node vừa được thêm | DaemonSet có thể tạo Pod mới sau độ trễ discovery/controller/scheduler |
| Node bị xóa khỏi API | Tập node eligible và bộ đếm có thể thay đổi |

**Không thực hành `cordon` hoặc `drain` trên node production** chỉ để thử chỉ số DaemonSet. Những thao tác này ảnh hưởng nhiều workload, không chỉ DaemonSet đang xem.

### 2.4. Các điều kiện khác khiến Pod chưa tới node

Ngay cả khi node thỏa selector/taint:

- Không đủ CPU/memory/ephemeral storage requests.
- Admission policy, ResourceQuota hoặc Pod Security policy từ chối Pod.
- Image không phù hợp kiến trúc (amd64/arm64) hoặc không kéo được.
- Container runtime, CNI, CSI, host volume hay ServiceAccount chưa sẵn sàng.
- `hostPort`/`hostNetwork` bị xung đột với tiến trình/Pod khác trên node.
- Node mới chưa cài đầy đủ add-on cần thiết.

Những vấn đề này thường xuất hiện ở Events của DaemonSet/Pod hoặc trạng thái node, **không thể giải thích chỉ từ cột DESIRED**.

## 3. Các bộ đếm quan trọng trong trạng thái DaemonSet

Lệnh quan sát đầu tiên:

~~~bash
kubectl get daemonsets -A
kubectl -n demo get daemonset TEN_DAEMONSET
kubectl -n demo get daemonset TEN_DAEMONSET -o yaml
~~~

Một bảng **đầu ra minh họa**:

~~~text
NAME          DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR          AGE
node-monitor  5         4         3       3            2           workload-pool=agent   24m
~~~

Các cột CLI là cách hiển thị của những trường status. Với một số phiên bản/kết quả, có thể có thêm hoặc bớt cột; API YAML/JSON mới là nơi xem trường chính xác.

### 3.1. `desiredNumberScheduled` — số node nên được bao phủ

**Ý nghĩa:** số node mà DaemonSet controller xác định **nên chạy** một Pod của DaemonSet theo mẫu, các ràng buộc và trạng thái cluster đang quan sát.

Ví dụ:

~~~yaml
status:
  desiredNumberScheduled: 5
~~~

Tức là controller xác định **5 node** thuộc phạm vi mục tiêu; không có nghĩa đã tạo đủ 5 Pod hoặc 5 Pod đã Ready.

**Điểm dễ nhầm:** `desiredNumberScheduled: 0` có thể hoàn toàn hợp lệ nếu selector không khớp node nào, ví dụ agent chỉ dành cho pool GPU mà hiện không có node GPU. Nhưng cũng có thể là **sai nhãn hoặc sai scope**, khiến agent cần thiết không bao phủ node nào. Phải đối chiếu mục tiêu vận hành mới biết có phải lỗi.

### 3.2. `currentNumberScheduled` — số node cần chạy và đã có Pod

**Ý nghĩa:** số node **thuộc tập nên chạy DaemonSet** và hiện đang có ít nhất một DaemonSet Pod được tạo/scheduled trên node đó theo cách controller theo dõi.

Nếu `DESIRED=5`, `CURRENT=4`, có thể có **một node mục tiêu chưa có DaemonSet Pod đúng chỗ**. Nhưng đây là **tổng hợp**, chưa nói node nào. Cần ghép danh sách node đủ điều kiện với `spec.nodeName` và Pod statuses.

Đừng vội cộng `CURRENT` với `MISSCHEDULED` để suy ra tổng số Pod thực tế theo mọi tình huống: status được tổng hợp theo **node** và có thể có nhiều Pod tạm thời trên một node trong rollout hoặc trạng thái chuyển tiếp.

### 3.3. `numberReady` — số node có DaemonSet Pod Ready

**Ý nghĩa:** số node nên chạy DaemonSet và hiện có ít nhất một Pod tương ứng đáp ứng điều kiện **Ready**. Nó không nhất thiết bằng số Pod `Running`.

Ví dụ agent chạy container nhưng:

- Chưa vượt qua readiness probe.
- Đang `CrashLoopBackOff`.
- Container chưa load đủ cấu hình, chưa kết nối backend log/metrics.

thì node có thể có Pod nhưng **chưa được tính Ready**.

**Ready là điều kiện Kubernetes**, không phải chứng nhận nghiệp vụ. Một agent có Pod Ready nhưng đang mất dữ liệu logs do token ingest sai vẫn có thể không hoàn thành nhiệm vụ; cần metric ứng dụng bổ sung.

### 3.4. `numberAvailable` — số node có Pod đủ điều kiện Available

**Ý nghĩa:** số node có DaemonSet Pod được tính **Available**, gắn với điều kiện Ready và ngưỡng `minReadySeconds` nếu cấu hình.

Với:

~~~yaml
spec:
  minReadySeconds: 10
~~~

một Pod vừa Ready 2 giây có thể đã đóng góp vào `numberReady` nhưng **chưa** đóng góp vào `numberAvailable`. Nếu health probe dao động, thời gian Ready liên tục có thể chưa đủ.

**Tại sao quan trọng?** Trong rollout, một Pod mới bật Ready thoáng qua rồi lại lỗi không nên được coi ngay là một bản thay thế ổn định. Các chiến lược update sử dụng semantics Available khi xem tiến độ.

### 3.5. `updatedNumberScheduled` — node đã có Pod dùng template mới

**Ý nghĩa:** số node trong tập mục tiêu đã có DaemonSet Pod tương ứng với **Pod template đã cập nhật** theo cách controller đánh giá.

Ở giữa rolling update:

~~~text
DESIRED:     5
CURRENT:     5
READY:       5
UP-TO-DATE:  3
AVAILABLE:   5
~~~

Bạn có thể có đủ agent Ready nhưng **hai node vẫn chạy phiên bản cũ**. `READY=DESIRED` không đủ để khẳng định rollout hoàn tất.

Ngược lại, `UP-TO-DATE=DESIRED` cũng chưa chắc mọi agent Ready: image mới có thể được tạo trên các node nhưng readiness chưa đạt.

### 3.6. `numberUnavailable` — node thiếu Pod Available

**Ý nghĩa:** số node nên chạy DaemonSet nhưng **không có Pod tương ứng Available** theo trạng thái controller.

Các nguyên nhân có thể gồm:

- Chưa có Pod trên node.
- Pod đang chờ scheduling, image pull, mount hoặc init.
- Pod đã chạy nhưng NotReady.
- Pod vừa Ready nhưng chưa đủ `minReadySeconds`.

Do đó "unavailable" bao gồm nhiều tình huống hơn "không có Pod".

### 3.7. `numberMisscheduled` — Pod trên node không còn thuộc phạm vi

**Ý nghĩa:** số node **có DaemonSet Pod** trong khi theo đánh giá hiện tại **không nên có** DaemonSet Pod đó.

Ví dụ:

1. Ban đầu node `worker-b` có label `workload-pool=agent` nên DaemonSet tạo Pod.
2. Quản trị viên bỏ/đổi label trên node, khiến node không còn phù hợp với DaemonSet.
3. Trong giai đoạn controller đang xử lý thay đổi, Pod cũ có thể vẫn tồn tại tại node đó.
4. `numberMisscheduled` có thể lớn hơn 0 trước khi controller thu hồi Pod không còn thuộc mục tiêu.

**Không diễn giải `MISSCHEDULED=1` là "một Pod bị scheduler đưa nhầm node" trong mọi trường hợp.** Đó là **đánh giá lại node eligibility tại thời điểm controller ghi status**, có thể thay đổi do labels/taints/constraints, không chỉ do scheduler hoạt động sai.

### 3.8. `observedGeneration` — controller đã đọc bản spec nào?

Khi bạn thay DaemonSet spec, `metadata.generation` tăng. `status.observedGeneration` phản ánh thế hệ cấu hình mà controller đã quan sát/xử lý.

Nếu `observedGeneration` **thấp hơn** `metadata.generation`, status có thể đang chậm so với thay đổi mới; chưa nên kết luận các bộ đếm đã phản ánh đầy đủ phiên bản spec hiện tại.

Một số status còn có thông tin liên quan collision/history, nhưng với bài học theo dõi bao phủ, các bộ đếm node và thế hệ quan sát là trọng tâm.

## 4. Đọc bộ đếm bằng tình huống, không đọc từng số riêng lẻ

### 4.1. Ví dụ một DaemonSet chưa bao phủ đủ

Giả sử:

~~~yaml
status:
  desiredNumberScheduled: 5
  currentNumberScheduled: 4
  numberReady: 3
  numberAvailable: 2
  updatedNumberScheduled: 3
  numberUnavailable: 3
  numberMisscheduled: 1
~~~

Có thể hình dung một **ảnh chụp minh họa**:

| Node | Được chọn để chạy? | Pod hiện có? | Ready? | Available? | Template mới? |
| --- | --- | --- | --- | --- | --- |
| `worker-a` | Có | Có | Có | Có | Có |
| `worker-b` | Có | Có | Có | Có | Có |
| `worker-c` | Có | Có | Có | Chưa | Có |
| `worker-d` | Có | Có | Chưa | Chưa | Chưa |
| `worker-e` | Có | Không | Không | Không | Không |
| `worker-f` | **Không** | **Có Pod cũ** | Không xét vào Ready mục tiêu | Không | Không |

Từ bảng:

- `DESIRED=5`: worker-a đến worker-e là tập mục tiêu.
- `CURRENT=4`: a, b, c, d đã có Pod; e chưa có.
- `READY=3`: a, b, c đang Ready.
- `AVAILABLE=2`: a, b đã thỏa Available.
- `UPDATED=3`: a, b, c đang ở template mới.
- `UNAVAILABLE=3`: c, d, e chưa Available.
- `MISSCHEDULED=1`: f đang có Pod dù không còn là node mục tiêu.

Đây là **một mô hình trạng thái nhất quán để học**, không phải dữ liệu chạy thực tế. Bộ đếm do API/status cập nhật bất đồng bộ nên không dùng một ảnh chụp tức thời để yêu cầu tất cả đẳng thức số học luôn đúng trong mỗi khoảnh khắc.

### 4.2. Ba nhóm "chưa được bao phủ" phải phân biệt

**Nhóm A — thiếu Pod đúng node:** node nằm trong tập `DESIRED` nhưng không có Pod DaemonSet chạy/scheduled đúng node. Thường liên quan admission/quota, controller, scheduling, capacity, affinity hoặc độ trễ tạo Pod.

**Nhóm B — có Pod nhưng không khỏe:** node đã có Pod nhưng container đang Waiting, restart, probe thất bại hoặc `minReadySeconds` chưa đủ. Tập trung vào kubelet, image, node condition và ứng dụng.

**Nhóm C — đã khỏe nhưng còn phiên bản cũ:** `READY=DESIRED` hoặc `AVAILABLE=DESIRED`, nhưng `UPDATED<DESIRED`. Đây là vấn đề **rollout coverage**, không nhất thiết là thiếu agent đang hoạt động.

Một báo cáo vận hành rõ ràng nên tách **Coverage**, **Health** và **Version Convergence**:

| Khía cạnh | Câu hỏi | Chỉ dấu đầu tiên |
| --- | --- | --- |
| Coverage | Node mục tiêu nào chưa có Pod? | `desiredNumberScheduled` so với `currentNumberScheduled` và danh sách node |
| Health | Node nào có agent nhưng chưa phục vụ? | `numberReady`, `numberAvailable`, Pod/Events |
| Version | Node nào chưa nhận Pod template mới? | `updatedNumberScheduled`, image/ControllerRevision |
| Scope hygiene | Node nào còn Pod dù không thuộc mục tiêu? | `numberMisscheduled` và labels/taints |

### 4.3. Không bỏ qua trường hợp `DESIRED=0`

Nếu DaemonSet chỉ nhắm node có `workload-pool=agent` nhưng không node nào có nhãn đó:

~~~text
DESIRED=0, CURRENT=0, READY=0, AVAILABLE=0
~~~

Các bộ đếm có thể **hoàn toàn hợp lệ theo spec**, nhưng đối với mục tiêu "mọi worker phải có security agent" đây là lỗi phạm vi đáng báo động.

Vì vậy nên kết hợp hai kiểm tra:

1. **Daemons trên tất cả node đủ điều kiện theo trạng thái controller đã hội tụ**.
2. **Tập node đủ điều kiện có thực sự khớp chính sách vận hành tổ chức** hay không.

## 5. Bộ lệnh `kubectl` để theo dõi DaemonSet

### 5.1. Xác nhận context và namespace trước

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl get namespaces
kubectl get daemonsets -A
~~~

**Không tự động chọn `kube-system` để chỉnh sửa:** nhiều DaemonSet trong đó là CNI, kube-proxy hoặc thành phần vận hành trọng yếu. Các lệnh đọc được cấp quyền là phù hợp; lệnh thay đổi/xóa không thuộc bài quan sát này.

### 5.2. Đọc bảng và YAML status

~~~bash
NS="demo"
DS="node-monitor"

kubectl -n "$NS" get daemonset "$DS" -o wide
kubectl -n "$NS" describe daemonset "$DS"
kubectl -n "$NS" get daemonset "$DS" -o yaml
kubectl -n "$NS" get daemonset "$DS" -o json
~~~

Trong output YAML/JSON hãy tìm:

~~~text
metadata.generation
spec.selector
spec.template.metadata.labels
spec.template.spec.nodeSelector
spec.template.spec.affinity
spec.template.spec.tolerations
spec.template.spec.containers
spec.updateStrategy
spec.minReadySeconds
status.observedGeneration
status.desiredNumberScheduled
status.currentNumberScheduled
status.numberReady
status.numberAvailable
status.numberUnavailable
status.updatedNumberScheduled
status.numberMisscheduled
~~~

Đây là tên các trường cần xem, không phải cấu hình YAML áp dụng vào cluster.

### 5.3. In riêng các số quan trọng

Sử dụng `-o custom-columns` trên một DaemonSet:

~~~bash
kubectl -n "$NS" get daemonset "$DS" \
  -o custom-columns=NAME:.metadata.name,DESIRED:.status.desiredNumberScheduled,CURRENT:.status.currentNumberScheduled,READY:.status.numberReady,AVAILABLE:.status.numberAvailable,UPDATED:.status.updatedNumberScheduled,UNAVAILABLE:.status.numberUnavailable,MISSCHEDULED:.status.numberMisscheduled
~~~

Muốn kiểm tra thế hệ:

~~~bash
kubectl -n "$NS" get daemonset "$DS" \
  -o custom-columns=NAME:.metadata.name,GENERATION:.metadata.generation,OBSERVED:.status.observedGeneration
~~~

Nếu chạy những dòng xuống hàng trên Windows PowerShell, ký tự `\` của ví dụ Bash không có cùng tác dụng nối dòng. Hãy viết thành **một dòng** hoặc dùng cú pháp xuống dòng phù hợp với shell của bạn.

### 5.4. Liệt kê Pod cùng node thật sự

Lấy selector thực từ `spec.selector` thay vì đoán theo tên DaemonSet. Ví dụ label Pod là `app=node-monitor`:

~~~bash
kubectl -n "$NS" get pods -l app=node-monitor -o wide
kubectl -n "$NS" get pods -l app=node-monitor --show-labels
kubectl -n "$NS" get pods -l app=node-monitor \
  -o custom-columns=POD:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase,READY:.status.containerStatuses[*].ready
~~~

Quan sát cột `NODE` là điểm mấu chốt để nối từ **Pod** sang **node**. Pod `Pending` có thể chưa có `spec.nodeName`; trường `NODE=<none>` không phải "một node tên none".

Để chứng minh Pod thuộc DaemonSet cần xem `metadata.ownerReferences` của Pod, không chỉ dựa vào nhãn có thể trùng giữa nhiều controller:

~~~bash
kubectl -n "$NS" get pod TEN_POD -o yaml
kubectl -n "$NS" describe pod TEN_POD
~~~

Pod của DaemonSet thường có ownerReference trỏ trực tiếp tới DaemonSet, không qua ReplicaSet.

### 5.5. Xem tập node và ràng buộc thực tế

~~~bash
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get nodes -l workload-pool=agent -o wide
kubectl describe node TEN_NODE
~~~

Lệnh `get nodes -l ...` chỉ lọc **nhãn**, không tự tính đủ mọi quy tắc taints, tolerations, node affinity, admission và trạng thái node. Với runbook quan trọng, phải đánh giá **đúng template hiện tại** thay vì đồng nhất "node có label" với "node eligible".

### 5.6. Xem Events, logs và cập nhật DaemonSet

~~~bash
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
kubectl -n "$NS" describe daemonset "$DS"
kubectl -n "$NS" describe pod TEN_POD
kubectl -n "$NS" logs TEN_POD -c TEN_CONTAINER --tail=100
kubectl -n "$NS" logs TEN_POD -c TEN_CONTAINER --previous --tail=100

# Theo dõi tiến trình rollout, nếu đang cập nhật.
kubectl -n "$NS" rollout status daemonset/"$DS" --timeout=180s
kubectl -n "$NS" rollout history daemonset/"$DS"
~~~

`logs --previous` chỉ khả dụng khi có container instance trước và log còn tồn tại; nếu Pod chưa start vì image pull/volume, nên đọc Events trước. Lệnh `rollout status` cho biết tiến độ controller theo API, **không bảo đảm agent đang gửi dữ liệu logs/metrics đúng tới backend**.

## 6. Tìm tên node chưa được bao phủ: quy trình đối chiếu

DaemonSet status chỉ cho **số lượng**, không trả thẳng một trường `uncoveredNodes[]`. Bạn cần xây bảng theo node từ nhiều nguồn.

### Bước 1 — Xác định phạm vi dự kiến

Ghi lại các điều kiện từ DaemonSet:

- Namespace và DaemonSet name.
- `spec.selector` và Pod template labels.
- `nodeSelector` / node affinity; node OS/architecture nếu có.
- Taints/tolerations (gồm tolerations được thêm tự động khi phù hợp).
- Chính sách riêng: chỉ workers, nhóm GPU, node pool, zone, môi trường production/lab.

**Nếu tổ chức yêu cầu mọi Linux worker có agent, hãy xác định rõ "Linux worker" dựa trên labels/role đáng tin trong cluster đó.** Không thể suy ra mọi node trừ control plane chỉ bằng tên chứa chữ "worker".

### Bước 2 — Liệt kê node mục tiêu

~~~bash
# Đây chỉ là bộ lọc nhãn minh họa:
kubectl get nodes -l workload-pool=agent -o wide
kubectl get nodes -l workload-pool=agent --show-labels
~~~

Nếu DaemonSet còn affinity/taints, phải bổ sung đối chiếu từ `get daemonset -o yaml` và `describe node`. Tốt nhất lấy kết quả **controller DESIRED** làm chuẩn tổng số sau khi `observedGeneration` bắt kịp, còn danh sách node từ nhãn/taints làm đầu vào phân tích tên.

### Bước 3 — Liệt kê DaemonSet Pod theo node

~~~bash
kubectl -n "$NS" get pods -l app=node-monitor -o wide
kubectl -n "$NS" get daemonset "$DS" -o yaml
~~~

Đối chiếu `spec.nodeName` của Pod với từng node mục tiêu. Nếu một node mục tiêu không xuất hiện trong danh sách Pod, đánh dấu **MISSING**. Nếu có Pod mà `READY=0/N`, đánh dấu **PRESENT_NOT_READY**. Nếu Pod trên node không thuộc mục tiêu, đánh dấu **OUT_OF_SCOPE**.

### Bước 4 — Xem nguyên nhân trên node/Pod cụ thể

| Nhóm node | Lệnh điều tra | Dấu hiệu |
| --- | --- | --- |
| **MISSING** | `describe ds`, `get events`, `describe node` | Admission, taint, capacity, policy, controller chưa hội tụ |
| **PRESENT_NOT_READY** | `describe pod`, `logs -c`, `describe node` | ImagePull, CrashLoop, readiness, CNI, volume, disk pressure |
| **PRESENT_READY_NOT_AVAILABLE** | `get ds -o yaml`, `describe pod` | `minReadySeconds` hoặc readiness dao động |
| **PRESENT_OLD_VERSION** | `rollout history`, Pod image/ControllerRevision | Rollout chưa hoàn tất, node drain/taint/capacity |
| **OUT_OF_SCOPE** | `get node --show-labels`, `describe node` | Node label/taint thay đổi, controller đang thu hồi Pod |

### Bước 5 — Ghi báo cáo theo từng node

Ví dụ **mẫu báo cáo**, không phải output thực thi:

| Node | Eligible | Pod | Pod Ready | Image/revision | Kết luận |
| --- | --- | --- | --- | --- | --- |
| worker-a | Có | node-monitor-a12 | 1/1 | v2 | COVERED_UPDATED |
| worker-b | Có | node-monitor-b13 | 0/1 | v2 | PRESENT_NOT_READY |
| worker-c | Có | — | — | — | MISSING |
| worker-d | Có | node-monitor-d14 | 1/1 | v1 | COVERED_OLD |
| control-1 | Không | — | — | — | EXCLUDED_EXPECTED |
| worker-e | Không | node-monitor-e15 | 1/1 | v1 | MISSCHEDULED |

**Không gộp** `MISSING`, `PRESENT_NOT_READY` và `COVERED_OLD` thành một nhãn "lỗi DaemonSet": mỗi trường hợp cần hướng xử lý khác.

## 7. DaemonSet update có thể tạm giảm coverage

Khi thay Pod template (image, env, probe, resource requests...), DaemonSet controller có thể dùng chiến lược `RollingUpdate` để thay dần Pod cũ bằng Pod mới trên các node phù hợp.

### 7.1. `RollingUpdate` và `OnDelete`

| Chiến lược | Cách thay Pod hiện có | Khi cần chú ý |
| --- | --- | --- |
| `RollingUpdate` | Controller chủ động thay Pod theo giới hạn rollout | Availability, capacity, hostPort, image/CNI readiness |
| `OnDelete` | Controller không tự động thay tất cả Pod cũ sau khi template đổi; Pod được thay theo thao tác xóa hoặc sự kiện khác | Phải điều phối cập nhật từng node theo runbook |

Không nhầm **DaemonSet update** với Deployment update: DaemonSet nhắm tới *từng node*, không phải một pool Pod bất kỳ có thể chuyển qua node khác mà không ảnh hưởng mục tiêu coverage.

### 7.2. `maxUnavailable` và `maxSurge`

Trên những phiên bản Kubernetes hỗ trợ, `RollingUpdate` của DaemonSet có thể cấu hình:

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
~~~

Giải thích:

- **`maxUnavailable`** giới hạn số lượng node mục tiêu được phép thiếu DaemonSet Pod **Available** trong quá trình controller chủ động rollout.
- **`maxSurge`** cho phép bổ sung Pod cập nhật trên node trước khi xóa Pod cũ trong phạm vi thích hợp, với các điều kiện/cảnh báo riêng.
- Không đặt đồng thời cả hai bằng 0.
- Nếu dùng tỷ lệ phần trăm, Kubernetes áp dụng quy tắc làm tròn theo semantics của từng trường; với DaemonSet thường làm tròn lên theo số node mục tiêu.

**Cảnh báo `hostPort`/host networking:** Nếu agent dùng cổng host cố định hoặc tài nguyên chỉ cho một instance/node, tạo thêm Pod trên cùng node (`maxSurge > 0`) có thể gây xung đột. Trước khi bật surge, cần xem giới hạn của ứng dụng và bản Kubernetes đang dùng.

### 7.3. `minReadySeconds`, readiness và update coverage

Một DaemonSet có:

~~~yaml
spec:
  minReadySeconds: 10
~~~

thì Pod mới cần Ready ổn định đủ khoảng thời gian trước khi được tính **Available**. Trong rollout:

~~~text
DESIRED = 4
CURRENT = 4
READY = 4
AVAILABLE = 3
UPDATED = 2
~~~

điều đó có thể chỉ ra một Pod mới vừa Ready nhưng chưa đủ thời gian, trong khi hai node còn chạy revision cũ. Vì vậy điều kiện hoàn thành nên xét **cả availability lẫn số node updated**, không chỉ cột READY.

### 7.4. ControllerRevision và lịch sử rollout

DaemonSet có thể sử dụng đối tượng **ControllerRevision** để lưu lịch sử thay đổi Pod template phục vụ rollback. Nó **không tạo ReplicaSet** như Deployment.

~~~bash
kubectl -n "$NS" rollout history daemonset/"$DS"
kubectl -n "$NS" get controllerrevisions
kubectl -n "$NS" describe daemonset "$DS"
~~~

Một số phiên bản kubectl hỗ trợ:

~~~bash
# Chỉ khi có owner/quy trình thay đổi phù hợp và revision còn tồn tại:
# kubectl -n "$NS" rollout undo daemonset/"$DS"
~~~

Rollback template không tự sửa lỗi node, CNI, disk, Secret hoặc dữ liệu ngoài Pod. Với DaemonSet CNI/CSI/system, rollback phải theo runbook và kiểm soát dependency, **không thử bằng cách undo tùy tiện**.

### 7.5. Node mới tham gia trong lúc rollout

Khi một node mới được thêm và đủ điều kiện:

- `DESIRED` có thể tăng.
- Controller phải tạo Pod DaemonSet cho node mới.
- Pod có thể cần pull image và hoàn thành readiness, nên `CURRENT/READY/AVAILABLE` tạm chưa khớp.
- Việc rollout template mới đang diễn ra khiến `UPDATED` và `AVAILABLE` thay đổi động.

Do đó nên theo dõi **khoảng thời gian** và sự ổn định của node inventory, không đặt cảnh báo quá nhạy với một mẫu quan sát trong vài giây.

## 8. Thực hành an toàn: chỉ chạy agent trên node lab được chọn

Mục tiêu lab:

1. Dùng DaemonSet để tạo **một Pod trên mỗi node lab có nhãn chỉ định**, không ảnh hưởng mọi node cluster.
2. Quan sát DESIRED/CURRENT/READY/AVAILABLE và vị trí Pod.
3. Mô phỏng agent **NotReady nhưng container vẫn chạy** bằng một file readiness tạm; thấy tại sao `CURRENT` có thể giữ nguyên trong khi `READY` giảm.
4. Phục hồi readiness mà **không xóa Pod**.
5. Dọn tài nguyên đúng phạm vi.

### 8.1. Điều kiện và cảnh báo

Lab dùng namespace `ds-observe` và label node riêng `training.example.com/daemonset-lab=true`. Chỉ thực hiện khi:

- Bạn có **cluster học tập** và quyền tạo namespace/DaemonSet/Pod.
- Có **node riêng của lab** mà bạn được phép thêm/xóa nhãn; không thay nhãn node production/shared.
- Cluster kéo được image BusyBox, đáp ứng Pod Security phù hợp và có CPU/RAM khả dụng.
- Bạn đã ghi nhận trạng thái/nhãn node trước đó và biết cách dọn.

**Nếu không có quyền `update/patch nodes`, không thử vượt quyền.** Bạn vẫn có thể học hoàn toàn ở chế độ **chỉ đọc** bằng các lệnh Mục 5–6 với một DaemonSet có sẵn, hoặc yêu cầu quản trị viên tạo pool lab phù hợp.

### 8.2. Manifest DaemonSet không đặc quyền

Lưu thành `node-coverage-lab.yaml` ở máy thực hành:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-coverage-lab
  namespace: ds-observe
  labels:
    app: node-coverage-lab
spec:
  selector:
    matchLabels:
      app: node-coverage-lab
  minReadySeconds: 5
  revisionHistoryLimit: 3
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: node-coverage-lab
    spec:
      nodeSelector:
        training.example.com/daemonset-lab: "true"
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: agent
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Start agent $POD_NAME on node $NODE_NAME"
              touch /health/ready
              while true; do
                echo "heartbeat: pod=$POD_NAME node=$NODE_NAME at=$(date -u)"
                sleep 20
              done
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /health/ready"]
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: health
              mountPath: /health
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: health
          emptyDir: {}
~~~

**Vì sao không dùng privileged/hostPath/hostNetwork?** Agent lab chỉ cần in heartbeat và kiểm tra một file trong `emptyDir`. Nó không cần đọc filesystem node hoặc thay đổi mạng node. Các agent production thật có thể cần quyền đặc biệt, nhưng không được sao chép quyền cao đó sang lab quan sát chỉ số.

**Giải thích về `fsGroup`:** container chạy non-root; `fsGroup` giúp group của tiến trình có quyền thích hợp trên những volume được hỗ trợ (ở đây là `emptyDir`), để tạo và xóa file `/health/ready`. Nếu cluster có chính sách bảo mật hay image khác dẫn tới lỗi quyền, xem Events và mount permissions; đừng bỏ toàn bộ security context để "chữa" lỗi.

### 8.3. Chọn và gắn nhãn đúng node lab

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide

# Thay bằng tên node RIÊNG CỦA LAB đã được phép thay labels.
LAB_NODE="worker-lab-1"

# Chỉ đọc trước khi gắn nhãn:
kubectl get node "$LAB_NODE" --show-labels
kubectl describe node "$LAB_NODE"

# Chỉ khi node thuộc quyền quản lý của bạn và nhãn này chưa tồn tại:
kubectl label node "$LAB_NODE" training.example.com/daemonset-lab=true
~~~

Nếu node đã có nhãn cùng key, **không dùng `--overwrite`** khi chưa biết lý do và owner. Tên `worker-lab-1` là placeholder, không phải node mặc định của Kubernetes.

Để tạo namespace lab riêng nếu chưa có và được phép:

~~~bash
kubectl create namespace ds-observe
kubectl apply -f node-coverage-lab.yaml
~~~

Nếu namespace đã tồn tại do bạn tạo trước, không cần tạo lại. Nếu namespace thuộc người khác, không được áp manifest hoặc xóa nó; chọn namespace khác đã được cấp phép và sửa `metadata.namespace` trong file.

### 8.4. Đọc coverage khi một node được chọn

~~~bash
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe describe daemonset node-coverage-lab
kubectl -n ds-observe get pods -l app=node-coverage-lab -o wide
kubectl get nodes -l training.example.com/daemonset-lab=true -o wide
~~~

Sau khi controller/scheduler/kubelet hội tụ, với **chính xác một node đủ điều kiện**, bạn có thể thấy:

~~~text
DESIRED=1  CURRENT=1  READY=1  UP-TO-DATE=1  AVAILABLE=1
~~~

Nếu `DESIRED=0` dù node đã mang nhãn, kiểm tra taints, selector, affinity và điều kiện cluster. Nếu `CURRENT=1 READY=0`, kiểm tra Pod/Events và probe.

### 8.5. Mô phỏng agent NotReady nhưng không crash

Lấy **tên Pod lab thật**:

~~~bash
kubectl -n ds-observe get pods -l app=node-coverage-lab -o wide
~~~

Đặt biến theo tên từ output và chỉ chạy khi xác minh Pod thuộc **node-coverage-lab**:

~~~bash
LAB_POD="node-coverage-lab-THAY_TEN_THAT"

# Xóa một file kiểm tra trong volume tạm (không phải dữ liệu node).
kubectl -n ds-observe exec "$LAB_POD" -c agent -- \
  rm -f /health/ready

# Chờ qua vài chu kỳ readiness probe rồi quan sát.
kubectl -n ds-observe get pods -l app=node-coverage-lab
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe describe pod "$LAB_POD"
~~~

Trong lúc file không tồn tại:

- Container **vẫn chạy** và in heartbeat.
- Readiness probe thất bại nên Pod **NotReady** sau ngưỡng cấu hình.
- `CURRENT` thường vẫn là 1 (node vẫn có DaemonSet Pod).
- `READY`/`AVAILABLE` có thể giảm về 0.
- `restartCount` **không nhất thiết tăng** vì lab **không có liveness probe**; readiness thất bại không trực tiếp restart container.

Đây là tình huống quan trọng để phân biệt **coverage theo sự hiện diện** với **coverage theo khả năng phục vụ**.

### 8.6. Khôi phục readiness tại chỗ

~~~bash
kubectl -n ds-observe exec "$LAB_POD" -c agent -- \
  touch /health/ready

kubectl -n ds-observe get pods -l app=node-coverage-lab -w
~~~

Nhấn Ctrl+C khi Ready trở lại. Sau đó:

~~~bash
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe logs "$LAB_POD" -c agent --tail=10
~~~

`READY` có thể về 1 trước `AVAILABLE` vì `minReadySeconds: 5`. Việc tạo lại file readiness không có nghĩa agent production được phép tự báo Ready bất kể khả năng hoạt động; đây chỉ là **mô phỏng** để hiểu DaemonSet counters.

### 8.7. Tùy chọn: mở rộng coverage lên hai node lab

Chỉ nếu có **node thứ hai** do bạn sở hữu và được phép sửa label, gắn cùng nhãn:

~~~bash
# Tùy chọn, chỉ trên node lab thứ hai được phê duyệt.
# SECOND_LAB_NODE="worker-lab-2"
# kubectl label node "$SECOND_LAB_NODE" training.example.com/daemonset-lab=true

# Quan sát khi tập node mục tiêu thay đổi:
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe get pods -l app=node-coverage-lab -o wide
~~~

`DESIRED` có thể tăng từ 1 lên 2, sau đó `CURRENT/READY/AVAILABLE` hội tụ. **Không dùng control-plane node hoặc node shared** để tăng số cho đẹp. Nếu cluster chỉ có một node lab, không cần thực hiện bước này.

### 8.8. Dọn lab có kiểm soát

Trước khi dọn, khôi phục readiness (nếu chưa), xem DaemonSet chỉ có Pod lab, rồi:

~~~bash
# Chỉ xóa đúng DaemonSet của bài.
kubectl -n ds-observe delete -f node-coverage-lab.yaml

# Kiểm tra đã không còn Pod do DaemonSet này sở hữu.
kubectl -n ds-observe get pods -l app=node-coverage-lab

# Chỉ gỡ label do CHÍNH BẠN đã thêm trên node lab và không dùng cho mục đích khác.
kubectl label node "$LAB_NODE" training.example.com/daemonset-lab-

# Nếu đã tự gắn label lên node lab thứ hai, gỡ đúng nhãn đó tại node thứ hai.
# kubectl label node "$SECOND_LAB_NODE" training.example.com/daemonset-lab-
~~~

Nếu namespace `ds-observe` hoàn toàn do bạn tạo và **không còn đối tượng khác**, có thể cân nhắc xóa namespace theo quy trình lab; không xóa namespace được chia sẻ.

**Không xóa những DaemonSet thật trong `kube-system`**, không dùng `kubectl delete ds --all -A` và không gỡ nhãn của node khác. Bài học này **không yêu cầu** làm gián đoạn mạng hoặc agent bảo mật trên cluster thật.

## 9. Theo dõi bằng metrics và cảnh báo

`kubectl get` phù hợp để chẩn đoán tương tác, còn production cần metrics theo thời gian. Nếu cluster cài **kube-state-metrics**, một số metric quen thuộc cho DaemonSet status có thể bao gồm:

~~~text
kube_daemonset_status_desired_number_scheduled
kube_daemonset_status_current_number_scheduled
kube_daemonset_status_number_ready
kube_daemonset_status_number_available
kube_daemonset_status_updated_number_scheduled
kube_daemonset_status_number_misscheduled
~~~

Tên, labels và độ đầy đủ metric có thể thay đổi theo phiên bản/bộ thu thập; **kiểm tra dữ liệu thực** trước khi viết rule. `kube-state-metrics` phản ánh Kubernetes object status, không trực tiếp đo lưu lượng logs/metrics thật từ agent đến backend.

### 9.1. Tỷ lệ coverage và availability

Với `DESIRED > 0`:

\[
\text{Presence coverage} =
\frac{\text{currentNumberScheduled}}{\text{desiredNumberScheduled}}
\]

\[
\text{Ready coverage} =
\frac{\text{numberReady}}{\text{desiredNumberScheduled}}
\]

\[
\text{Available coverage} =
\frac{\text{numberAvailable}}{\text{desiredNumberScheduled}}
\]

\[
\text{Version coverage} =
\frac{\text{updatedNumberScheduled}}{\text{desiredNumberScheduled}}
\]

Ví dụ `DESIRED=10`, `CURRENT=9`, `READY=8`, `AVAILABLE=7` và `UPDATED=8`:

| Chỉ số | Giá trị |
| --- | --- |
| Presence coverage | 9/10 = **90%** |
| Ready coverage | 8/10 = **80%** |
| Available coverage | 7/10 = **70%** |
| Version coverage | 8/10 = **80%** |

**Chú ý mẫu số 0:** khi `DESIRED=0`, **không chia cho 0** hoặc tự mặc định "100% khỏe". Trạng thái đúng phải phụ thuộc chính sách: không có node mục tiêu là **EXPECTED_EMPTY** hay **UNEXPECTED_ZERO_TARGETS**?

**Không thay tỉ lệ bằng số Pod thô** nếu node count biến động do autoscaler. Một agent Ready trên 8 node khi cluster còn 8 eligible nodes khác với 8 agent Ready trên 20 eligible nodes.

### 9.2. Mẫu ý tưởng cảnh báo

Có thể xây các cảnh báo theo hướng:

| Cảnh báo | Điều kiện khái niệm | Vì sao cần khoảng thời gian chờ? |
| --- | --- | --- |
| **Coverage missing** | `desiredNumberScheduled > currentNumberScheduled` | Node mới vào cluster/controller đang hội tụ |
| **Unhealthy agent** | `currentNumberScheduled > numberReady` hoặc `desired > available` | Image pull/startup/`minReadySeconds` có độ trễ |
| **Rollout incomplete** | `desiredNumberScheduled > updatedNumberScheduled` kéo dài ngoài window rollout | Có thể đang thực hiện update bình thường |
| **Out-of-scope Pod** | `numberMisscheduled > 0` kéo dài | Node labels/taints vừa đổi, controller đang cleanup |
| **Unexpected zero desired** | `desiredNumberScheduled = 0` trong pool được yêu cầu có agent | Sai selector hoặc node pool rỗng do lỗi |
| **Agent not delivering** | Log/metric ingest rate hoặc heartbeat nghiệp vụ biến mất | Pod Ready không bảo đảm dữ liệu đến đích |

Không phải lúc nào `desired > ready` cũng cần page khẩn cấp: với DaemonSet phục vụ security/CNI có SLO khác agent log thử nghiệm. Cần xác định **mức độ nghiêm trọng**, số node chịu ảnh hưởng, thời gian lỗi và hậu quả thực trước khi đặt ngưỡng.

### 9.3. Một số truy vấn PromQL minh họa

Giả sử kube-state-metrics có các metric trên với labels `namespace` và `daemonset` như cấu hình phổ biến:

~~~promql
# Các node mục tiêu đang thiếu Pod theo tổng hợp trạng thái.
kube_daemonset_status_desired_number_scheduled{namespace="ds-observe",daemonset="node-coverage-lab"}
-
kube_daemonset_status_current_number_scheduled{namespace="ds-observe",daemonset="node-coverage-lab"}
~~~

~~~promql
# Node mục tiêu chưa có Pod Ready.
kube_daemonset_status_desired_number_scheduled{namespace="ds-observe",daemonset="node-coverage-lab"}
-
kube_daemonset_status_number_ready{namespace="ds-observe",daemonset="node-coverage-lab"}
~~~

~~~promql
# Có Pod đang nằm trên node ngoài phạm vi DaemonSet.
kube_daemonset_status_number_misscheduled{namespace="ds-observe",daemonset="node-coverage-lab"} > 0
~~~

Đây là **ý tưởng truy vấn** để học. PromQL production nên kiểm tra labels thực tế, bảo vệ khỏi missing series, đặc điểm nhiều cluster và đặt `for:` phù hợp trong alert rule. Không dùng một biểu thức trừ đơn giản làm kết luận tuyệt đối trong lúc status có độ trễ hoặc metric chưa cập nhật đồng bộ.

### 9.4. Theo dõi theo node hay theo DaemonSet?

Metric tổng hợp DaemonSet cho biết **có vấn đề**, nhưng để biết **node nào** cần ánh xạ Pod → `spec.nodeName` và trạng thái Pod. Nếu muốn dashboard chi tiết, có thể kết hợp:

- Node readiness, taints, labels và inventory node.
- Kubernetes Pod info/owner, Pod readiness, container waiting reason, restartCount.
- DaemonSet status và revision/image được rollout.
- Metric ứng dụng: log events forwarded, scrape success, backlog, buffer/queue size.

**Đừng dùng `numberReady` làm đại diện duy nhất cho thành công của collector**. Agent có thể chạy khỏe nhưng vẫn không gửi được dữ liệu vì credential, TLS, NetworkPolicy hoặc backend quá tải.

## 10. Troubleshooting: DaemonSet chưa bao phủ đủ node

### 10.1. Quy trình quyết định

~~~mermaid
flowchart TD
    A["DESIRED/CURRENT/READY/AVAILABLE chưa đạt"] --> B["Kiểm tra context, namespace, DaemonSet generation"]
    B --> C["Đối chiếu node selector, affinity, taints/tolerations"]
    C --> D{"Node mục tiêu có DaemonSet Pod?"}
    D -->|Không| E["Controller events, admission, quota, scheduler, capacity"]
    D -->|Có| F{"Pod đã được schedule tới đúng node?"}
    F -->|Chưa| G["Events FailedScheduling, constraints, resource"]
    F -->|Rồi| H{"Pod/container Ready?"}
    H -->|Không| I["Describe Pod, logs, image pull, probe, volume/CNI"]
    H -->|Có| J{"Available và template đã updated?"}
    J -->|Chưa| K["minReadySeconds, rolling update, revision, hostPort conflict"]
    J -->|Có| L["Kiểm tra agent thực sự gửi/thu thập dữ liệu"]
~~~

### 10.2. Tình huống A — `DESIRED=0` dù cluster có node

**Hiện tượng:** DaemonSet có 0 desired/current/ready; người dùng nghĩ nó "không chạy được".

**Khả năng:**

- `nodeSelector` chọn nhãn không tồn tại hoặc khác giá trị.
- Tất cả node hiện tại ngoài phạm vi affinity/taints/tolerations.
- Cluster không có node thuộc pool/OS/architecture được chỉ định.
- Tên cluster/context đang trỏ sai môi trường.

**Kiểm tra:**

~~~bash
kubectl config current-context
kubectl -n "$NS" get daemonset "$DS" -o yaml
kubectl get nodes --show-labels
kubectl get nodes -o wide
~~~

**Cách xử lý:** xác nhận **phạm vi mục tiêu theo yêu cầu vận hành** trước khi sửa nhãn hoặc selector; không gắn nhãn đại trà mọi node để ép DESIRED tăng. Nếu pool đó vốn tạm thời rỗng, 0 có thể hợp lệ.

### 10.3. Tình huống B — `DESIRED=6 CURRENT=5`

**Hiện tượng:** một node mục tiêu chưa có Pod agent.

**Cách làm:** đối chiếu danh sách node mục tiêu với Pod `-o wide` để tìm node thiếu. Nếu đã có Pod `Pending` chưa gán node, xem `describe pod` và Events. Nếu hoàn toàn không có Pod cho node đó, xem `describe daemonset` và lỗi tạo Pod/admission/quota.

Không kết luận thiếu Pod nào bằng cách lấy **số thứ tự trong danh sách Pod**, vì tên Pod DaemonSet không mặc định chứa tên node một cách dễ đọc.

### 10.4. Tình huống C — `CURRENT=DESIRED` nhưng `READY` thấp

**Hiện tượng:** Pod đã được tạo ở mọi node mục tiêu nhưng một số chưa sẵn sàng.

| Dấu hiệu Pod | Nên điều tra |
| --- | --- |
| `ImagePullBackOff` | Registry, tag/digest, credentials, DNS/network từ node |
| `CrashLoopBackOff` | Process exit, config, OOM, liveness/startup, logs `--previous` |
| `Running` nhưng `0/1 Ready` | Readiness probe, app dependency, cổng/path/health command |
| `Pending`, `FailedMount` | CSI/volume host permissions, node disk |
| `ContainerCreating` kéo dài | Runtime, CNI, pull image, mounts |
| `Evicted` | Memory/disk pressure trên node, kubelet eviction |

`READY` thấp không được chữa bằng cách thay `spec.replicas` (DaemonSet không có trường đó). Phải điều tra **Pod trên node cụ thể** và điều kiện runtime.

### 10.5. Tình huống D — `READY=DESIRED` nhưng `AVAILABLE` thấp

**Hiện tượng:** Pod đều Ready, nhưng DaemonSet vẫn chưa Available hoàn toàn.

**Giải thích phổ biến:** `minReadySeconds` yêu cầu Pod giữ Ready liên tục đủ lâu; hoặc status/controller/metrics chưa đồng bộ ngay trong thời điểm bạn xem. Đọc `spec.minReadySeconds`, Pod readiness transitions, Events và quan sát lại sau thời gian hợp lý.

Đừng tăng tài nguyên hoặc restart hàng loạt Pod khi chúng mới Ready trong lúc rollout.

### 10.6. Tình huống E — `UP-TO-DATE` thấp

**Hiện tượng:** agent v1 vẫn chạy trên vài node dù DaemonSet template đã đổi sang v2.

Kiểm tra:

~~~bash
kubectl -n "$NS" get daemonset "$DS" -o yaml
kubectl -n "$NS" rollout status daemonset/"$DS" --timeout=180s
kubectl -n "$NS" rollout history daemonset/"$DS"
kubectl -n "$NS" get pods -l app=node-monitor -o wide
~~~

Xem `updateStrategy`: nếu là `OnDelete`, controller có thể đang **chờ người vận hành thay Pod có kiểm soát**. Nếu RollingUpdate, xem `maxUnavailable`, `maxSurge`, readiness, capacity và hostPort. Không ép cập nhật CNI/security agent bằng cách xóa mọi Pod cùng lúc.

### 10.7. Tình huống F — `MISSCHEDULED>0`

**Hiện tượng:** Pod agent đang có trên node mà DaemonSet hiện không nên chạy.

Khả năng:

- Node vừa đổi label làm hết khớp selector.
- Node taint/policy đổi; controller đang thu hồi Pod cũ.
- Template và Pod cũ còn khác version/constraints, gây trạng thái chuyển tiếp.

Hướng xử lý là tìm **đúng node có Pod out-of-scope**, xem labels/taints, DaemonSet selector và ownerReferences. Nếu chưa quá thời gian hội tụ, theo dõi controller. Không vội xóa Pod thuộc DaemonSet hạ tầng quan trọng mà không biết tác động.

### 10.8. Tình huống G — Agent không chạy trên control-plane node

Nếu node control-plane mang taint `node-role.kubernetes.io/control-plane:NoSchedule` hoặc bị loại qua nodeSelector, DaemonSet có thể **không nhắm** tới node đó. Đây có thể là thiết kế chủ ý.

Trước khi thêm toleration, hỏi:

1. Agent có thật sự cần chạy trên control plane?
2. Nó có quyền đọc host/privileged/hostNetwork gây rủi ro không?
3. Dung lượng CPU/RAM của control-plane node có đủ không?
4. Nhà cung cấp managed Kubernetes có cho phép schedule Pod lên control plane không?

Trên nhiều dịch vụ managed, control-plane nodes không hiện như worker nodes có thể schedule. Không thể "tăng coverage control-plane" bằng cách patch DaemonSet trong trường hợp đó.

### 10.9. Tình huống H — Node autoscaling liên tục làm coverage dao động

Khi Cluster Autoscaler hoặc cơ chế cấp phát node tự động thêm/xóa node:

- DESIRED tăng/giảm theo tập node đủ điều kiện.
- Agent cần thời gian để kéo image và Ready.
- Node được drain/xóa có thể khiến Pod chuyển trạng thái trong khoảng ngắn.

Cảnh báo nên có cửa sổ chờ thích hợp và theo dõi **độ trễ agent hội tụ sau khi node Ready**. Đừng đặt alert chỉ dựa một snapshot `desired != available` mà không xét node churn và SLO.

## 11. Case study: agent bảo mật không có trên một worker Linux

Một cluster có sáu node:

~~~text
linux-a  workload-pool=security  Ready
linux-b  workload-pool=security  Ready
linux-c  workload-pool=security  Ready
linux-d  workload-pool=security  Ready
linux-e  workload-pool=security  NotReady
control  role=control-plane, tainted
~~~

Chính sách yêu cầu agent ở **mọi worker có `workload-pool=security`**, không chạy trên control plane. DaemonSet báo:

~~~text
DESIRED=5 CURRENT=4 READY=3 UP-TO-DATE=4 AVAILABLE=3
~~~

### 11.1. Điều tra coverage

Đầu tiên đối chiếu Pod với node:

| Node | Được chọn? | Pod agent | Ready | Nhận định |
| --- | --- | --- | --- | --- |
| linux-a | Có | Có | Có | Covered |
| linux-b | Có | Có | Có | Covered |
| linux-c | Có | Có | Có | Covered |
| linux-d | Có | Có | **Không** | Present but unhealthy |
| linux-e | Có | **Không** | Không | Missing Pod |
| control | Không | Không | — | Excluded đúng chính sách |

### 11.2. Điều tra nguyên nhân khác nhau

**linux-d:** đọc Pod Events cho thấy readiness probe thất bại vì agent chưa kết nối đến backend. Cần xem proxy, TLS, NetworkPolicy, credential và endpoint backend. Không cần tạo thêm một Pod trên node này.

**linux-e:** node đang NotReady, chưa thấy Pod agent. Cần kiểm tra Node conditions, taints, kubelet connectivity, scheduling/Pod creation. Không nên chỉ vì node NotReady mà tự bỏ node khỏi phép kiểm đếm nếu controller vẫn xác định nó cần agent.

**control:** không thuộc yêu cầu, nên không cần agent. Tăng số Pod chỉ để bằng số node cluster sẽ làm sai mục tiêu thiết kế.

### 11.3. Kết quả báo cáo tốt

~~~text
DaemonSet: security-agent
Expected scope: 5 Linux workers (label workload-pool=security)
Desired: 5
Current: 4
Ready: 3
Available: 3
Missing on: linux-e (Node NotReady; đang điều tra kubelet/network)
Unhealthy on: linux-d (Pod present; readiness/backend connection)
Excluded intentionally: control
Next actions:
  - Khôi phục Node conditions và khả năng chạy Pod trên linux-e
  - Kiểm tra kết nối agent → backend trên linux-d
  - Xác minh ingestion/heartbeat sau khi READY và AVAILABLE hội tụ
~~~

Đây là **bản mẫu phân tích**, không phải trạng thái thực tế của hệ thống người học. Nó minh họa rằng hai node không được bao phủ hoàn chỉnh có thể cần **hai cách sửa hoàn toàn khác nhau**.

## 12. Bài tập tự kiểm tra

### Bài tập 1 — Vì sao DaemonSet không có `replicas`?

Một cluster có bốn node, trong đó ba worker mang label `node-pool=observability`. DaemonSet chọn label này. Hỏi số Pod mong muốn là bao nhiêu và ai quyết định?

**Gợi ý đáp án:** Sau khi controller hội tụ và không có ràng buộc khác loại trừ node, **DESIRED=3**. DaemonSet controller xác định theo tập node mục tiêu, không dùng `spec.replicas`.

### Bài tập 2 — `CURRENT` và `READY`

DaemonSet báo `DESIRED=6 CURRENT=6 READY=4`. Có chắc đang thiếu hai Pod không?

**Gợi ý đáp án:** Không. Pod có thể đã hiện diện trên cả sáu node mục tiêu, nhưng hai node có Pod **NotReady**. Kiểm tra Pod/container readiness, logs, Events và node health.

### Bài tập 3 — `AVAILABLE` thấp hơn `READY`

DaemonSet có `minReadySeconds: 15`, báo `DESIRED=3 READY=3 AVAILABLE=2`. Vì sao?

**Gợi ý đáp án:** Có thể một Pod vừa Ready nhưng chưa duy trì đủ 15 giây, hoặc status chưa đồng bộ. Cần quan sát thời gian readiness và điều kiện Pod thay vì tạo Pod bù.

### Bài tập 4 — `UP-TO-DATE` thấp nhưng mọi agent đều Ready

DaemonSet `DESIRED=10 READY=10 UPDATED=7`. Điều này nói gì về rollout?

**Gợi ý đáp án:** Hiện có agent Ready trên tất cả node mục tiêu, nhưng **ba node chưa được ghi nhận có Pod template mới**. Xem update strategy, Pod image/revision và tiến độ rollout.

### Bài tập 5 — `MISSCHEDULED=2`

Hai node mới bị bỏ label `workload-pool=agent` nhưng vẫn còn Pod agent trong ít phút. Status có thể thay đổi ra sao?

**Gợi ý đáp án:** Node có Pod nhưng không còn thỏa phạm vi có thể làm `numberMisscheduled` tăng tạm thời. Controller cần thời gian đánh giá và thu hồi Pod; kiểm tra nhãn/taints, owner và tiến độ.

### Bài tập 6 — Desired bằng 0

Một DaemonSet bảo mật báo `DESIRED=0 CURRENT=0 READY=0`. Có thể đánh giá 100% khỏe không?

**Gợi ý đáp án:** Không tự kết luận. Cần biết chính sách phải bảo vệ những node nào; nếu không node nào đủ điều kiện theo thiết kế thì có thể là expected, nhưng nếu cluster có Linux workers cần bảo vệ thì đó là lỗi coverage phạm vi.

### Bài tập 7 — Pod trên node control plane

Một DaemonSet không chạy trên control-plane node có taint `NoSchedule`, dù container image phù hợp. Nên làm gì trước khi thêm toleration?

**Gợi ý đáp án:** Xác nhận agent có cần trên control plane, nhà cung cấp có cho schedule không, quyền/hiệu năng, các ràng buộc selector/affinity. Không thêm toleration chỉ để tăng DESIRED.

### Bài tập 8 — Pod NotReady có làm tăng restartCount không?

Lab `node-coverage-lab` xóa `/health/ready`; container vẫn in heartbeat. `READY` giảm. Bộ đếm restart có bắt buộc tăng không?

**Gợi ý đáp án:** Không. **Readiness failure** không trực tiếp restart container; `CURRENT` có thể không đổi, `READY/AVAILABLE` giảm. Liveness/startup hoặc process exit mới có thể dẫn tới restart theo chính sách.

### Bài tập 9 — Node mới vào cluster

DaemonSet đang `DESIRED=5 READY=5`. Node worker thứ sáu vào cluster và đủ điều kiện; ngay lúc đó `DESIRED=6 READY=5`. Đây luôn là incident nghiêm trọng?

**Gợi ý đáp án:** Chưa chắc. Controller cần tạo Pod, scheduler chọn node, runtime kéo image và probes chạy. Cần đo thời gian hội tụ và SLO, tránh cảnh báo ngay theo một ảnh chụp đơn.

### Bài tập 10 — DaemonSet trên node có hai Pod khi rollout

Trong lúc cập nhật, bạn nhìn thấy hai Pod thuộc cùng DaemonSet trên một node. Có chắc controller lỗi không?

**Gợi ý đáp án:** Không nhất thiết. Nếu chiến lược và phiên bản cho phép `maxSurge>0`, có thể có Pod cũ/mới cùng tồn tại tạm thời trên node. Kiểm tra `updateStrategy`, revision, hostPort conflict và status. Đừng dùng tổng Pod làm phép đo duy nhất cho số node được bao phủ.

### Bài tập 11 — Cordon node

Bạn cordon một worker để bảo trì nhưng DaemonSet vẫn chạy và sau đó vẫn được tạo Pod trên node. Có phải DaemonSet phớt lờ scheduler?

**Gợi ý đáp án:** Không. DaemonSet có những toleration đặc biệt, bao gồm trường hợp unschedulable trong cơ chế hiện đại; behavior phụ thuộc scheduling/node policies. Cordon không tương đương xóa/loại node khỏi DaemonSet.

### Bài tập 12 — Tìm node thiếu agent

Bạn có `DESIRED=4 CURRENT=3` nhưng bảng DaemonSet không hiển thị tên node thiếu. Cần ghép những nguồn dữ liệu nào?

**Gợi ý đáp án:** DaemonSet spec selector/affinity/tolerations, danh sách node/labels/taints, Pod labels/ownerReferences, `spec.nodeName`, Pod readiness và Events. Đối chiếu từng node mục tiêu với sự hiện diện Pod để tìm **MISSING**.

### Bài tập 13 — Agent Ready nhưng không có dữ liệu

Tất cả node có agent Ready, `AVAILABLE=DESIRED`, nhưng hệ thống logging trung tâm không nhận log từ ba node. Kết luận?

**Gợi ý đáp án:** Kubernetes readiness chỉ phản ánh probe được định nghĩa; cần kiểm tra metric/log ingestion, buffer, TLS, NetworkPolicy, backend và credential. **Coverage infrastructure không đảm bảo business outcome của collector.**

### Bài tập 14 — Không nên làm gì với DaemonSet CNI?

DaemonSet CNI trong `kube-system` có một Pod NotReady. Một bạn đề xuất `kubectl delete ds cni-plugin -n kube-system` rồi tạo lại. Điều gì nguy hiểm?

**Gợi ý đáp án:** CNI là thành phần mạng hạ tầng; xóa toàn bộ DaemonSet có thể làm gián đoạn networking trên nhiều node. Cần theo runbook, điều tra node/Pod cụ thể, đánh giá tác động và chỉ sửa có kiểm soát.

## 13. Checklist vận hành và tổng kết

### 13.1. Checklist mỗi lần đánh giá coverage

- [ ] Xác nhận context, namespace, DaemonSet name và RBAC quan sát.
- [ ] Xác định chính sách **node nào phải được bao phủ**; không dùng tổng node cluster làm mẫu số nếu có loại trừ.
- [ ] Đọc `nodeSelector`, affinity, tolerations và labels/taints của node.
- [ ] Đọc `metadata.generation` và `status.observedGeneration`.
- [ ] Ghi các chỉ số **DESIRED, CURRENT, READY, AVAILABLE, UPDATED, UNAVAILABLE, MISSCHEDULED**.
- [ ] Đối chiếu Pod với node bằng `kubectl get pods -o wide` và `spec.nodeName`.
- [ ] Phân loại theo node: **MISSING**, **PRESENT_NOT_READY**, **READY_NOT_AVAILABLE**, **COVERED_OLD**, **MISSCHEDULED** hoặc **COVERED_UPDATED**.
- [ ] Xem Events, image pull, container logs, node conditions, readiness và tài nguyên.
- [ ] Nếu đang rollout, xem `updateStrategy`, `minReadySeconds`, `maxUnavailable`, `maxSurge` và Pod revision.
- [ ] Đánh giá độ trễ sau node autoscaling/rollout trước khi báo sự cố.
- [ ] Xác nhận **agent thật sự thực hiện nhiệm vụ** bằng metric/heartbeat/log ingest, không chỉ Pod Ready.
- [ ] Không xóa/restart DaemonSet hệ thống hoặc đổi nhãn/taint node ngoài phạm vi.

### 13.2. Bốn câu hỏi quyết định

| Câu hỏi | Chỉ số/quan sát cần dùng | Ý nghĩa |
| --- | --- | --- |
| **Node nào phải có Pod?** | Node policy + DaemonSet selector/taints/affinity + `DESIRED` | Xác định mẫu số hợp lệ |
| **Node nào đã có Pod?** | `CURRENT` + Pod `spec.nodeName`/owner | Xác định thiếu Pod thật |
| **Pod đó hoạt động được chưa?** | `READY`, `AVAILABLE` + probes/logs/Events | Xác định chất lượng bao phủ |
| **Node đã đúng phiên bản/phạm vi chưa?** | `UPDATED`, `MISSCHEDULED` + template/image/labels | Xác định rollout và placement |

**Nguyên tắc cốt lõi:** DaemonSet muốn có Pod trên **mỗi node đủ điều kiện**, không phải số replica cố định. Vì vậy, chỉ số **`DESIRED`** xác định phạm vi mục tiêu, **`CURRENT`** đo sự hiện diện, **`READY/AVAILABLE`** đo sức khỏe theo Kubernetes, **`UPDATED`** đo mức hội tụ của phiên bản, còn **`MISSCHEDULED`** cảnh báo Pod nằm ngoài phạm vi hiện tại.

Để tìm **node chưa được bao phủ**, luôn phải nối **DaemonSet spec → tập node đủ điều kiện → Pod trên từng node → readiness/availability → tình trạng agent thực**. Đây là cách theo dõi trạng thái mong muốn có thể kiểm chứng, tránh nhầm Pod chạy với Pod phục vụ được, đồng thời bảo đảm vận hành DaemonSet an toàn cùng các thành phần networking, storage, scheduling, RBAC, autoscaling và troubleshooting của cluster Kubernetes.
