# Drain, Eviction API và tương tác với PDB

Khi cần nâng cấp hệ điều hành, thay phần cứng, cập nhật kubelet hoặc đưa một node ra khỏi cluster, người vận hành không nên chỉ tắt máy. Các Pod đang phục vụ có thể nhận request, ghi dữ liệu hoặc duy trì phiên kết nối; nếu nhiều Pod mất cùng lúc, ứng dụng có thể gián đoạn ngay cả khi Deployment vẫn khai báo đúng số replica. Kubernetes cung cấp quy trình **cordon → drain → bảo trì → uncordon** để chủ động di chuyển workload, trong đó **Eviction API** và **PodDisruptionBudget (PDB)** phối hợp giới hạn số Pod được phép gián đoạn tại một thời điểm.

Bài thuộc chương **Vận hành node** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Module hướng tới quản trị Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; chủ đề này áp dụng trực tiếp nguyên tắc **trạng thái mong muốn** và **vận hành an toàn** khi thay đổi khả năng nhận workload của node. Kết thúc bài, bạn có thể nhận biết điều kiện để drain, đọc lỗi Eviction API, xử lý PDB đang chặn bảo trì và xác minh cluster vẫn phục vụ sau khi node quay lại.

## 1. Cordon, drain và uncordon khác nhau thế nào?

| Thao tác | Ảnh hưởng tới node và Pod | Dùng khi nào |
| --- | --- | --- |
| `kubectl cordon NODE` | Đặt `node.spec.unschedulable=true`; scheduler thông thường không gán **Pod mới** vào node. Pod đang chạy **không bị xóa** | Ngăn Pod mới lên node trước khi kiểm tra hoặc chuẩn bị bảo trì |
| `kubectl drain NODE` | Cordon node, sau đó tìm và yêu cầu loại những Pod có thể di chuyển, mặc định qua **Eviction API**, rồi chờ Pod tương ứng chấm dứt | Bảo trì, thay thế hoặc loại node có kiểm soát |
| `kubectl uncordon NODE` | Đặt `node.spec.unschedulable=false` để node có thể nhận Pod mới theo scheduler | Sau khi bảo trì hoàn tất và node đã khỏe |

`cordon` **không phải** lệnh đưa node về trạng thái `NotReady`; node vẫn có thể `Ready,SchedulingDisabled`, tiếp tục chạy Pod hiện có và nhận traffic tới các Pod đó. Cũng không phải mọi Pod đều bị ngăn sau cordon: DaemonSet và một số Pod có ràng buộc/đường tạo đặc biệt có thể không tuân theo hành vi scheduler thông thường. `uncordon` chỉ cho phép scheduling trở lại; nó không tự chuyển toàn bộ Pod đã di chuyển về node cũ.

### Đường đi của yêu cầu drain

```mermaid
flowchart TD
    A[Kiểm tra workload, PDB và capacity] --> B[Cordon node]
    B --> C[Drain chọn các Pod cần di chuyển]
    C --> D[POST tới pods/eviction]
    D --> E{PDB cho phép gián đoạn?}
    E -->|Có| F[Eviction được chấp nhận]
    E -->|Không| G[API từ chối, thường HTTP 429]
    F --> H[Pod termination theo grace period]
    H --> I[Controller tạo hoặc duy trì Pod thay thế]
    I --> J[Scheduler chọn node khác; Pod Ready]
    J --> K[Kiểm tra budget và tiếp tục drain]
    G --> L[Kiểm tra PDB, readiness, scheduling]
    L --> K
    K --> M{Node đã hết Pod cần evict?}
    M -->|Chưa| C
    M -->|Rồi| N[Bảo trì node]
    N --> O[Kiểm tra node và uncordon]
```

Sơ đồ trình bày luồng điển hình với workload được controller quản lý. Thứ tự tạo Pod thay thế, việc Pod cũ thực sự biến mất và thời điểm ngân sách PDB được cập nhật có thể chồng lấn tùy controller/cluster. `drain` không tự tăng capacity, không bảo đảm Pod thay thế được lập lịch và không giải quyết lỗi ứng dụng khiến Pod mới không `Ready`.

## 2. Eviction API: điểm kiểm soát PDB

Kubernetes có hai đường thao tác dễ bị nhầm:

1. **Eviction API**: client gửi yêu cầu tới subresource `pods/eviction`, ví dụ `POST /api/v1/namespaces/shop/pods/checkout-abc/eviction` với đối tượng `policy/v1` `Eviction`. API server kiểm tra ngân sách gián đoạn áp dụng cho Pod, rồi mới cho phép xóa theo cơ chế eviction.
2. **DELETE Pod thông thường**: client gửi lệnh xóa Pod trực tiếp. Đường này **không kiểm tra PDB như Eviction API**, dù Pod vẫn đi qua quy trình termination và controller có thể tạo Pod thay thế.

`kubectl drain` mặc định ưu tiên Eviction API khi server hỗ trợ, nhờ đó tránh xóa ồ ạt những Pod đang cần cho dịch vụ. Một yêu cầu có thể bị từ chối với `429 Too Many Requests` khi budget chưa cho phép; công cụ có thể thử lại. `429` trong hoàn cảnh này không nhất thiết là quota API hay lỗi mạng; đọc nguyên văn thông báo để xác định nguyên nhân.

Ví dụ hình dạng đối tượng Eviction, **chỉ để minh họa giao thức, không thực thi**:

```yaml
apiVersion: policy/v1
kind: Eviction
metadata:
  name: checkout-abc
  namespace: shop
```

Không tạo manifest Eviction rồi `kubectl apply` như một tài nguyên tồn tại lâu dài. Eviction là **yêu cầu gửi tới subresource** của Pod, không phải Deployment hay Job. Để bảo trì node nên dùng quy trình `kubectl drain`; để kiểm tra thì đọc Pod, PDB và trạng thái node trước. Quyền RBAC cho đường này gồm thao tác `create` đối với `pods/eviction` trong namespace Pod:

```bash
kubectl auth can-i create pods/eviction -n shop
kubectl auth can-i get pods -n shop
kubectl auth can-i list poddisruptionbudgets.policy -n shop
```

Lỗi `Forbidden` phản ánh quyền của người gọi hoặc chính sách admission; không thể kết luận PDB hết lượt chỉ từ lỗi RBAC. Ngoài việc giới hạn PDB, Eviction API vẫn phải tuân theo các quy tắc xóa Pod được API server áp dụng và grace period tương ứng.

## 3. PDB quyết định có cho evict Pod hay không như thế nào?

**PodDisruptionBudget** là tài nguyên theo namespace, dùng selector để chọn nhóm Pod cần bảo vệ trước **gián đoạn tự nguyện đi qua Eviction API**. Một PDB thường đặt một trong hai ngưỡng:

- `minAvailable`: số Pod tối thiểu cần duy trì trạng thái khỏe.
- `maxUnavailable`: số Pod tối đa được phép không khả dụng trong nhóm mong muốn; nên dùng cho các Pod thuộc cùng một controller có quy mô mong muốn rõ ràng.

Không khai báo đồng thời hai ngưỡng. Nhiều PDB chọn chồng lấn lên cùng một Pod làm việc xử lý eviction không xác định đúng một ngân sách; hãy tránh cấu hình này và rà soát selector trước khi drain.

Ví dụ Deployment `checkout` có ba replica, chạy trong namespace `shop` với nhãn Pod `app=checkout`. PDB dưới đây yêu cầu giữ ít nhất **hai Pod khỏe**:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
```

Giả sử controller đã ghi nhận đúng số replica và không có eviction đang xử lý:

| Trạng thái | `currentHealthy` | `desiredHealthy` | `disruptionsAllowed` | Kết quả mong đợi |
| --- | ---: | ---: | ---: | --- |
| 3 Pod Ready | 3 | 2 | 1 | Có thể chấp nhận một eviction tự nguyện |
| Sau khi một Pod bị evict, còn 2 Ready | 2 | 2 | 0 | Chưa được evict tiếp Pod khỏe |
| Pod thay thế Ready, trở lại 3 Ready | 3 | 2 | 1 | Budget phục hồi; có thể tiếp tục di chuyển |
| Một Pod `Pending` do thiếu CPU, chỉ 2 Ready | 2 | 2 | 0 | Drain phải chờ hoặc xử lý sự cố Pod/capacity trước |
| Hai Pod NotReady, còn 1 Ready | 1 | 2 | 0 | Workload đã suy giảm; PDB không tự chữa lỗi |

Giá trị chuẩn để đọc từ hệ thống là **`status.disruptionsAllowed`**, vì controller tính cả số Pod mong muốn, số Pod đang khỏe và các eviction đã chấp nhận nhưng chưa hoàn thành. Các con số trong bảng là ví dụ trạng thái ổn định; không dùng chúng để tính một cách chắc chắn trong lúc cluster đang thay đổi.

```bash
kubectl -n shop get pdb
kubectl -n shop describe pdb checkout-pdb
kubectl -n shop get pdb checkout-pdb -o yaml
kubectl -n shop get deployment checkout -o wide
kubectl -n shop get pods -l app=checkout -o wide --show-labels
```

Trong `kubectl describe pdb`, chú ý `Allowed disruptions`, `Current healthy`, `Desired healthy`, `Expected pods` và selector. **`currentHealthy` dựa vào trạng thái Pod Ready**, không chứng minh giao dịch nghiệp vụ thành công. Nếu readiness probe báo Ready sai, PDB cũng có thể đánh giá availability sai.

### Một số ranh giới quan trọng

- PDB bảo vệ **voluntary disruption có thể kiểm soát qua Eviction API**; nó không ngăn mất điện, node chết, kubelet evict do memory/disk pressure, container `OOMKilled` hoặc DELETE Pod trực tiếp.
- Rollout Deployment/StatefulSet theo controller **không bị PDB chặn trực tiếp**. Controller có chiến lược cập nhật riêng; Pod đang không Available vì rollout vẫn làm giảm ngân sách còn lại cho drain.
- PDB không tạo Pod thay thế; Deployment/StatefulSet và scheduler thực hiện việc đó. Capacity, affinity, taint, topology, PVC và health probe có thể làm ngân sách không phục hồi.
- PDB không thay thế phân bố Pod qua node/zone, replication dữ liệu, quorum, Service hay ứng dụng tự xử lý SIGTERM.
- Trong `policy/v1`, `selector: {}` chọn **toàn bộ Pod trong namespace**; không dùng selector rỗng để tránh vô tình bảo vệ nhiều workload. PDB phải khớp **nhãn Pod**, không phải chỉ nhãn metadata của Deployment.

## 4. Preflight trước khi drain một node thực tế

Giả sử chuẩn bị bảo trì `worker-2`. Thu thập thông tin theo thứ tự, không đổi trạng thái node vội:

```bash
NODE=worker-2

# Xác nhận đúng cluster/context và node.
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node "$NODE"

# Pod đang được gán trên node, bao gồm namespace và controller khác nhau.
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide

# Ngân sách toàn cluster và chi tiết workload quan trọng.
kubectl get pdb -A
kubectl -n shop describe pdb checkout-pdb
kubectl -n shop get deployment checkout -o wide
kubectl -n shop get pods -l app=checkout -o wide

# Xem node khác có thể nhận workload hay không.
kubectl get nodes -o wide
kubectl -n shop get pods -l app=checkout -o wide --show-labels
```

Trước khi tiến hành, trả lời các câu hỏi: node nằm trong zone nào; có bao nhiêu Pod phục vụ cùng một nghiệp vụ trên node đó; PDB còn bao nhiêu lượt; Pod nào cần PVC đặc biệt hoặc `emptyDir`; còn node nào đủ CPU/memory **requests** để nhận Pod thay thế; affinity/anti-affinity/topology spread có ngăn lập lịch không? Nếu HPA hay cluster autoscaler đang hoạt động, kiểm tra cả xu hướng scale và kế hoạch thu hẹp node.

Để kiểm tra ownership của một Pod cụ thể:

```bash
kubectl -n shop get pod <pod-name> \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
kubectl -n shop describe pod <pod-name>
```

Các đoạn `<pod-name>` là chỗ thay bằng tên Pod thực tế. `ownerReferences` thường trỏ Pod tới ReplicaSet/StatefulSet; ReplicaSet tiếp tục do Deployment quản lý. Pod độc lập không có controller có thể bị mất hẳn nếu bị xóa, nên cần kế hoạch riêng.

**Điều kiện bắt đầu:** workload quan trọng đang khỏe; phương án rollback và cửa sổ bảo trì rõ ràng; đủ capacity cho Pod thay thế; không có rollout hoặc sự cố khác khiến PDB đang cạn. Với ứng dụng có trạng thái, xác nhận đồng bộ dữ liệu, leader/quorum, tình trạng volume và quy trình failover trước.

## 5. Thực hiện cordon → drain → bảo trì → uncordon

`kubectl drain` tự cordon node; thực hiện `cordon` tách riêng chỉ khi muốn ngăn scheduling từ trước để quan sát và kiểm tra. Ví dụ thao tác vận hành:

```bash
# Các lệnh này THAY ĐỔI cluster, chỉ chạy trong đợt bảo trì được phép.
NODE=worker-2

kubectl cordon "$NODE"
kubectl get node "$NODE"

# --ignore-daemonsets cho phép drain bỏ qua Pod do DaemonSet quản lý.
kubectl drain "$NODE" --ignore-daemonsets --timeout=15m

# Sau khi drain hoàn tất, xác minh Pod workload đã di chuyển.
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A

# Thực hiện bảo trì node qua runbook của nền tảng.
# Chỉ sau khi node đã khỏe, đưa node trở lại pool scheduling.
kubectl uncordon "$NODE"
kubectl get node "$NODE" -o wide
```

`--timeout=15m` chỉ giới hạn thời gian **client chờ drain**; hết timeout không có nghĩa node được trả về trạng thái schedulable, Pod đã an toàn hoặc PDB đã phục hồi. Nếu drain chưa hoàn tất, node thường vẫn ở trạng thái cordon; điều tra nguyên nhân trước khi tiếp tục hoặc uncordon.

Không giả định mỗi node là nơi đặt duy nhất một loại workload. `kubectl drain` có thể chạm tới nhiều namespace, nhiều PDB và các Pod do controller khác nhau quản lý. Việc bảo trì một node có thể chờ **nhiều lượt eviction tuần tự** nếu những Pod được bảo vệ cùng chia một ngân sách.

### Các cờ `kubectl drain` phải hiểu trước khi sử dụng

| Cờ | Tác dụng | Lưu ý vận hành |
| --- | --- | --- |
| `--ignore-daemonsets` | Bỏ qua Pod do DaemonSet quản lý | DaemonSet thường tiếp tục có Pod trên node; drain không xóa chúng và cần quy trình bảo trì riêng |
| `--delete-emptydir-data` | Cho phép xóa Pod sử dụng dữ liệu cục bộ trong `emptyDir` | Nội dung `emptyDir` trên Pod bị xóa sẽ mất; cần xác nhận dữ liệu đó có thể tạo lại |
| `--force` | Cho phép xử lý Pod không có controller hoặc controller không được công nhận trong một số trường hợp | **Không** phải cờ vô hiệu hóa PDB; có thể khiến Pod độc lập mất mà không được tái tạo |
| `--disable-eviction` | Dùng DELETE Pod thay Eviction API | **Bỏ qua kiểm tra PDB**; không nên dùng để ép drain thành công khi budget đang bảo vệ dịch vụ |
| `--grace-period=N` | Chỉ định thời gian chờ graceful termination của Pod theo giây | `0` có thể bỏ qua shutdown bình thường; với workload có trạng thái/phiên dài phải cân nhắc kỹ |
| `--timeout=DURATION` | Giới hạn thời gian lệnh chờ drain | Timeout không rollback việc cordon hoặc các Pod đã bắt đầu bị xóa |
| `--pod-selector=...` | Chỉ chọn một phần Pod khớp nhãn để drain | Có thể để lại workload khác trên node; không được hiểu là node đã trống hoàn toàn |

**DaemonSet:** `drain` không xóa Pod do DaemonSet quản lý theo cách thường dùng; DaemonSet có thể duy trì Pod dù node được cordon. **Mirror/static Pod:** những Pod phản ánh static Pod do kubelet quản lý không thể được drain xóa như Pod thông thường. Cần xác minh node thực sự an toàn để bảo trì, dù lệnh đã bỏ qua chúng.

**PDB và cờ xóa:** `--force` khác hoàn toàn `--disable-eviction`. Một lệnh dùng `--force` vẫn có thể bị PDB từ chối; lệnh `--disable-eviction` đi vòng qua cơ chế PDB, có thể làm mất số replica tối thiểu và đi ngược mục tiêu bảo trì an toàn.

## 6. Chẩn đoán khi drain không hoàn tất

Triệu chứng “drain kẹt” chưa xác định được nguyên nhân. Đọc nguyên văn stderr của `kubectl drain`, đối chiếu Pod còn lại trên node và trạng thái PDB. Phân loại theo bảng:

| Dấu hiệu | Nguyên nhân thường gặp | Bước xử lý ưu tiên |
| --- | --- | --- |
| `Cannot evict pod as it would violate the pod's disruption budget` hoặc lỗi HTTP `429` liên quan PDB | `disruptionsAllowed=0`, Pod không khỏe, budget đang dành cho eviction khác | Đọc PDB và Pod Ready, chờ hoặc sửa nguyên nhân thiếu replica khỏe |
| `ALLOWED DISRUPTIONS=0`, tất cả Pod Ready | Single replica với `minAvailable: 1`, PDB quá chặt hoặc quy mô mong muốn không đủ | Tăng replicas nếu ứng dụng cho phép, đảm bảo Pod mới Ready; nếu không thể, lên kế hoạch gián đoạn có kiểm soát |
| Pod mới `Pending`, event `FailedScheduling` | Node khác thiếu CPU/memory requests, affinity, taint, topology hoặc PVC | Điều tra scheduler/node/volume và bổ sung khả năng đặt Pod |
| Pod `CrashLoopBackOff` hoặc `Ready=False` | Image/config, probe, ứng dụng hoặc dependency lỗi | Kiểm tra logs, events, readiness/liveness, sửa Pod mới trước khi drain tiếp |
| Báo Pod không có controller | Pod standalone hoặc owner không được công cụ nhận diện | Xác minh owner và cách tái tạo; chỉ dùng `--force` nếu đã chấp nhận rủi ro |
| Báo Pod có local storage | Pod dùng `emptyDir` và thao tác chưa cho phép xóa dữ liệu tạm | Xác minh loại dữ liệu rồi mới cân nhắc `--delete-emptydir-data` |
| DaemonSet chặn drain | Pod do DaemonSet quản lý | Sử dụng `--ignore-daemonsets` sau khi hiểu đặc thù agent node |
| Pod `Terminating` kéo dài | `preStop`, `terminationGracePeriodSeconds`, finalizer, kubelet, volume hoặc node lỗi | Kiểm tra `deletionTimestamp`, owner/finalizer, sự kiện và trạng thái node; tránh force delete tùy tiện |
| API trả `Forbidden` | Thiếu RBAC cho get/list/delete/evict hoặc admission policy từ chối | Kiểm tra `kubectl auth can-i`, quyền và thông báo cụ thể |

Lệnh khoanh vùng ví dụ:

```bash
NODE=worker-2
NS=shop
APP=checkout

kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A
kubectl -n "$NS" describe pdb checkout-pdb
kubectl -n "$NS" get pdb checkout-pdb \
  -o jsonpath='{.status.currentHealthy}{" currentHealthy; "}{.status.desiredHealthy}{" desiredHealthy; "}{.status.disruptionsAllowed}{" disruptionsAllowed\n"}'
kubectl -n "$NS" get pods -l app="$APP" -o wide
kubectl -n "$NS" get events --sort-by=.lastTimestamp
kubectl -n "$NS" rollout status deployment/"$APP" --timeout=60s
kubectl describe node "$NODE"
```

Nếu `rollout status` hết thời gian chờ, đó là dấu hiệu cần kiểm tra rollout; không tự chứng minh PDB đã làm rollout kẹt. Deployment controller thường không gọi Eviction API để xử lý RollingUpdate, nên phải kiểm tra `maxSurge`, `maxUnavailable`, scheduling, readiness và các Pod mới một cách độc lập.

### Pod NotReady và `unhealthyPodEvictionPolicy`

Pod `Running` nhưng `Ready=False` có thể khiến một đợt drain không thể kết thúc. PDB có `spec.unhealthyPodEvictionPolicy` để xử lý riêng các Pod đang chạy nhưng không khỏe:

| Giá trị | Hành vi cần hiểu |
| --- | --- |
| `IfHealthyBudget` (mặc định) | Cho phép evict Pod không khỏe khi ứng dụng vẫn đạt budget (`currentHealthy >= desiredHealthy`) |
| `AlwaysAllow` | Cho phép evict Pod không khỏe đang `Running`, kể cả khi budget đã suy giảm; Pod khỏe vẫn chịu PDB bình thường |

Ví dụ đặt `AlwaysAllow` sau khi đã xác nhận đây là hành vi mong muốn:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: shop
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout
```

Đừng dùng `AlwaysAllow` để che giấu một readiness probe cấu hình sai. Nếu Pod mang dữ liệu cần phục hồi hoặc vẫn xử lý công việc dù `Ready=False`, việc cho phép xóa sớm có thể mất dữ liệu. Đây là lựa chọn vận hành cần phù hợp với hợp đồng shutdown của ứng dụng.

## 7. Vì sao Pod thay thế không sẵn sàng dù eviction hợp lệ?

Eviction thành công chỉ là **bắt đầu chấm dứt Pod cũ**. Việc ứng dụng phục hồi phụ thuộc các controller và hạ tầng khác:

| Thành phần | Điều cần quan sát | Hệ quả với bảo trì |
| --- | --- | --- |
| ReplicaSet/Deployment hoặc StatefulSet | Replica mong muốn, Pod mới đã tạo hay chưa, rollout đang dở không | Controller chịu trách nhiệm duy trì workload, không phải drain |
| Scheduler | `FailedScheduling`, request/allocatable, taint/toleration, affinity, topology spread | Pod thay thế Pending khiến PDB hết lượt lâu |
| Readiness probe | Pod có `Ready=True`, app đã sẵn sàng xử lý chưa | Pod chưa Ready không phục hồi `currentHealthy` |
| Service/EndpointSlice | Endpoint Ready đã được cập nhật, traffic chuyển đúng đích chưa | Còn Pod Healthy chưa bảo đảm client gọi thành công |
| Storage/CSI | PVC bound, volume detach/attach, zone affinity | Stateful Pod có thể chờ mount lâu hoặc không thể chuyển zone |
| PDB | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Khi có đủ Pod khỏe, drain mới có thể tiếp tục với Pod tiếp theo |
| Node và network | Node Ready, CNI chạy tốt, đường nối Pod-to-Pod/Service hoạt động | Pod có thể chạy nhưng mất kết nối ứng dụng |

Khi `drain` đang chờ, ưu tiên khôi phục Pod mới và readiness thay vì giảm `minAvailable` hoặc dùng DELETE. Nếu Cluster Autoscaler đang thu nhỏ node cùng lúc với bảo trì thủ công, cần phối hợp để tránh nhiều gián đoạn tự nguyện ăn cùng một ngân sách. Với ứng dụng có quorum, việc giữ đủ số Pod Ready theo PDB chỉ là một phần: cũng phải xác minh leader, replication và sự an toàn của dữ liệu.

## 8. Tình huống thực hành

### Tình huống A: Một replica khiến bảo trì bị chặn

Deployment `billing` có `replicas: 1`. PDB chọn Pod đó với `minAvailable: 1`. Khi drain node đang chứa Pod, PDB báo `disruptionsAllowed=0` dù Pod Ready. Đây là kết quả hợp lý: loại Pod duy nhất sẽ khiến số Pod khỏe xuống 0.

**Hướng xử lý:** Nếu ứng dụng hỗ trợ nhiều instance, scale lên ít nhất hai replica, kiểm tra Pod bổ sung đã Ready và ở node khác, rồi đọc lại PDB trước khi drain. Nếu ứng dụng chỉ có thể chạy một instance, lên lịch gián đoạn hoặc chuyển vai trò theo quy trình chuyên biệt; PDB không thể tạo ra zero downtime từ một Pod duy nhất.

### Tình huống B: Có budget nhưng replacement bị Pending

Deployment `checkout` có ba replica, PDB `minAvailable: 2`. Ban đầu `disruptionsAllowed=1`, một Pod được evict qua drain. ReplicaSet tạo Pod thay thế, nhưng scheduler báo `Insufficient cpu` trên các node còn lại; hai Pod Ready vẫn đang phục vụ và `disruptionsAllowed=0`.

**Hướng xử lý:** Dừng mở rộng đợt bảo trì. Kiểm tra requests/allocatable và khả năng tăng node; điều chỉnh affinity/toleration hoặc capacity khi có bằng chứng. Chỉ tiếp tục sau khi Pod thay thế Ready, budget hồi phục và request thực tế qua Service ổn định.

### Tình huống C: Drain đã cordon nhưng bị lỗi do Pod độc lập

Node `worker-2` có một Pod do Deployment quản lý và một Pod được tạo trực tiếp từ manifest Pod, không có owner controller. Drain báo không thể xóa Pod không được quản lý. Node đã `SchedulingDisabled` nhưng Pod độc lập vẫn chạy.

**Hướng xử lý:** Xác định Pod độc lập có trạng thái/dữ liệu không thể tái tạo hay không. Chuyển nó sang controller quản lý nếu phù hợp hoặc lập kế hoạch dừng riêng; chỉ cân nhắc `--force` khi có cách khôi phục và đã chấp nhận mất Pod. Không nhầm `--force` với cách vượt PDB cho các Pod khác.

### Tình huống D: Nhiều Pod bị mất ngoài ý muốn dù có PDB

Ba Pod có PDB `minAvailable: 2`. Drain hợp lệ loại một Pod, nhưng trước khi Pod mới Ready, node chứa một Pod khác bị mất điện. Ứng dụng chỉ còn một Pod Ready. PDB không thể ngăn sự cố node ngoài ý muốn và không đảm bảo lúc nào cũng còn hai Pod đang phục vụ.

**Hướng xử lý:** Đảm bảo dự phòng node/zone, phân tán Pod với topology spread hoặc anti-affinity, theo dõi capacity và trạng thái Service, không phối hợp bảo trì nhiều node khi chưa hồi phục budget. PDB là một hàng rào đối với eviction tự nguyện, không phải hệ thống dự phòng lỗi hạ tầng.

## 9. Quy trình nghiệm thu sau drain và sau bảo trì

Sau khi drain thành công và thực hiện bảo trì, đừng dựa duy nhất vào việc lệnh trả exit code `0`. Xác minh cả **node**, **workload** và **luồng traffic**:

```bash
NODE=worker-2
NS=shop
APP=checkout

# Trong khi node còn cordon, kiểm tra các Pod workload đã chuyển đi.
kubectl get node "$NODE" -o wide
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl -n "$NS" get deployment "$APP" -o wide
kubectl -n "$NS" get pods -l app="$APP" -o wide
kubectl -n "$NS" get pdb

# Nếu ứng dụng dùng Service, kiểm tra EndpointSlice và yêu cầu thực tế.
kubectl -n "$NS" get services
kubectl -n "$NS" get endpointslices

# Sau khi bảo trì node và xác minh node đủ điều kiện hoạt động:
kubectl uncordon "$NODE"
kubectl get nodes -o wide
```

Đối với môi trường có giám sát, đọc thêm metrics error rate, latency, restart count, pending Pods, PDB disruptions và log ứng dụng. Pod `Ready` không đảm bảo request nghiệp vụ thành công; một Service có EndpointSlice cũng chưa chắc ứng dụng đang xử lý chính xác mọi yêu cầu.

Checklist nghiệm thu:

1. Workload đang chạy đủ replica/Ready/Available theo nhu cầu và không có rollout bất thường.
2. PDB phù hợp số replica hiện tại; `disruptionsAllowed` phục hồi đến mức dự kiến trước khi tiếp tục bảo trì node khác.
3. EndpointSlice/Ingress và các phép thử chức năng chính từ client đạt; không xuất hiện tăng lỗi/độ trễ.
4. Pod stateful đã gắn volume thành công, dữ liệu/quorum/leader an toàn, các bước shutdown/khởi động không để lại giao dịch dở.
5. Node đã bảo trì có điều kiện `Ready`, CNI/kubelet/storage vận hành bình thường trước `uncordon`; sau đó không còn `SchedulingDisabled` ngoài chủ ý.
6. Ghi nhận pod/node bị ảnh hưởng, thời gian chờ PDB, eviction bị từ chối, nguyên nhân và giải pháp để cải thiện lần bảo trì sau.

## 10. Các sai lầm thường gặp

- **Nhầm cordon với drain:** `cordon` chặn scheduling mới nhưng không di chuyển Pod đang chạy; cần quy trình drain để làm rỗng workload có thể di chuyển.
- **Dùng `--disable-eviction` để hết kẹt:** cờ này đi vòng qua PDB. Hãy điều tra số Pod khỏe và khả năng đặt Pod thay thế trước.
- **Dùng `--force` như công tắc vượt PDB:** `--force` chỉ liên quan các Pod không có controller/owner không được nhận diện; PDB vẫn có thể chặn eviction.
- **Quên `emptyDir` và StatefulSet:** dữ liệu local có thể mất, PVC có thể detach/attach chậm hoặc bị ràng buộc zone, khiến Pod mới Pending.
- **Không kiểm tra PDB ở các namespace khác:** một node chứa Pod của nhiều workload; drain thành công hay thất bại phụ thuộc tất cả Pod đang bị ảnh hưởng.
- **Đọc `ALLOWED DISRUPTIONS=1` rồi drain đồng thời nhiều node:** budget thay đổi trong thời gian thực; một eviction được duyệt có thể khiến lượt tiếp theo bị chặn.
- **Giả định Pod mới Running là an toàn:** phải kiểm tra Ready, Service, tình trạng ứng dụng, phụ thuộc mạng và dữ liệu.
- **Uncordon ngay khi drain timeout:** cần xác định Pod nào đã và chưa bị evict, node có an toàn hay không và kế hoạch bảo trì tiếp theo.

### Câu hỏi tự kiểm tra

1. Điều gì thay đổi trên node khi chạy `cordon`, và Pod đang chạy bị ảnh hưởng như thế nào?
2. Vì sao `kubectl drain` có thể bị từ chối với HTTP `429` dù bạn có quyền xóa Pod?
3. Nếu PDB có `minAvailable: 2`, ba Pod đang Ready và một Pod vừa bị evict, tại sao drain Pod tiếp theo phải chờ?
4. `--force` và `--disable-eviction` khác nhau ở đâu? Vì sao không nên dùng chúng để chữa mọi lỗi drain?
5. Một Pod thay thế Pending do node thiếu CPU làm gián đoạn quá trình bảo trì theo cách nào?
6. Pod độc lập, Pod DaemonSet và static Pod có điểm gì đặc biệt trong quy trình drain?
7. Vì sao PDB không ngăn được downtime khi node khác bất ngờ mất điện giữa một đợt drain?
8. Cần xác minh những tín hiệu nào trước khi uncordon và tiếp tục bảo trì node khác?

### Tài liệu tham khảo chính thức

- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): cordon, drain, uncordon và hành vi đối với các loại Pod đặc biệt.
- [kubectl drain — CLI Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/): các cờ `--ignore-daemonsets`, `--force`, `--disable-eviction`, `--delete-emptydir-data` và timeout.
- [Kubernetes — API-initiated Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/): cách Eviction API tương tác PDB và kết quả từ chối eviction.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): giới hạn PDB và phân biệt gián đoạn tự nguyện/ngoài ý muốn.
- [Kubernetes — Specify a Disruption Budget for your Application](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): chọn selector, `minAvailable`, `maxUnavailable`, unhealthy Pod eviction policy.
