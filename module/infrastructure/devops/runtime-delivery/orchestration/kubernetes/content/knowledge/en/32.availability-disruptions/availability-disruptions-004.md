# PDB kiểm soát eviction có chủ đích và các tình huống không được bảo vệ

Một hệ thống có ba Pod `Ready` vẫn có thể ngừng phục vụ nếu cả ba bị chuyển khỏi node cùng lúc. Trong Kubernetes, **PodDisruptionBudget (PDB)** giúp hạn chế số Pod đang phục vụ bị gián đoạn bởi **những thao tác tự nguyện sử dụng Eviction API**, chẳng hạn một lần bảo trì node với `kubectl drain`. Tuy nhiên, PDB **không bảo đảm ứng dụng luôn khả dụng** và không chặn được mọi cách Pod biến mất.

Bài này thuộc chương **Khả dụng và gián đoạn** của học phần `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Trong bối cảnh vận hành Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, chúng ta sẽ đọc PDB như một cơ chế bảo vệ **trạng thái khả dụng hiện tại** khi chuyển từ trạng thái mong muốn sang trạng thái mới. Trọng tâm là biết PDB bảo vệ điều gì, chỉ ra những trường hợp ngoài phạm vi của nó, và thực hiện bảo trì hoặc khắc phục sự cố workload theo cách an toàn.

## 1. Phân biệt eviction có chủ đích với gián đoạn ngoài ý muốn

Trong hệ thống Kubernetes, thuật ngữ *eviction* dễ gây nhầm lẫn vì có hai cơ chế khác nhau:

- **Eviction API**: một client gửi yêu cầu xóa Pod thông qua subresource `pods/eviction`. API server kiểm tra PDB áp dụng trước khi cho phép gián đoạn tự nguyện. Đây là trọng tâm của PDB.
- **Kubelet node-pressure eviction**: kubelet tự thu hồi Pod khi node thiếu tài nguyên, ví dụ memory, disk hoặc PID. Đây không phải yêu cầu qua Eviction API nên **PDB không ngăn được**.

Để biết PDB có thể bảo vệ hay không, đừng chỉ hỏi “Pod bị xóa không?”; hãy hỏi **ai tạo gián đoạn và đi qua API nào**.

| Tình huống | PDB kiểm soát? | Lý do |
| --- | --- | --- |
| `kubectl drain` sử dụng Eviction API (mặc định) | **Có**, với Pod khớp selector và được PDB quản lý | `drain` xin phép eviction; API có thể từ chối nếu vi phạm budget |
| Công cụ bảo trì/cluster autoscaler yêu cầu eviction qua Eviction API | **Có**, nếu thực sự dùng API đó | PDB được xét theo từng yêu cầu eviction |
| Một Pod bị `kubectl delete pod` trực tiếp | **Không** | Lệnh DELETE Pod không đi qua kiểm tra PDB của Eviction API |
| `kubectl drain --disable-eviction` | **Không** | Cờ này chuyển sang DELETE Pod, bỏ qua kiểm soát PDB |
| Deployment hoặc StatefulSet triển khai bản mới theo cơ chế cập nhật của controller | **Không trực tiếp chặn rollout** | Controller cập nhật workload không chịu giới hạn PDB qua Eviction API; Pod không Available do rollout vẫn ảnh hưởng số đếm của PDB |
| Node hỏng, mất điện, mất kết nối, lỗi zone | **Không** | Gián đoạn ngoài ý muốn; PDB không thể ngăn sự cố vật lý hoặc hạ tầng |
| Pod bị kubelet evict do thiếu RAM/disk | **Không** | Đây là node-pressure eviction, không phải Eviction API |
| Container crash hoặc `OOMKilled` | **Không** | PDB không kiểm soát việc tiến trình trong Pod bị lỗi; readiness chỉ ảnh hưởng việc tính Pod khỏe |
| Scheduler preemption để nhường tài nguyên cho Pod ưu tiên cao | **Không bảo đảm** | Scheduler có thể cân nhắc PDB theo hướng *best effort*, nhưng vẫn có thể preempt Pod vi phạm PDB |

PDB kiểm soát **lượng gián đoạn tự nguyện được cho phép tại thời điểm quyết định**; nó không nhân bản Pod, không tạo capacity mới, không sửa readiness probe và không giữ được node đang chết. Việc tạo Pod thay thế thuộc trách nhiệm của controller như Deployment, ReplicaSet hoặc StatefulSet, còn scheduler phải tìm được node phù hợp để đặt Pod mới.

## 2. PDB hoạt động ở đâu trong quy trình bảo trì node?

Khi một người vận hành dùng `kubectl drain`, quy trình thông thường là:

1. Đánh dấu node **unschedulable** (*cordon*) để scheduler không tiếp tục đặt Pod thường lên node đó.
2. Xác định các Pod cần di chuyển; các loại Pod đặc biệt như Pod do DaemonSet quản lý, static/mirror Pod hoặc Pod có dữ liệu local cần được xử lý theo quy tắc riêng của `drain`.
3. Gửi yêu cầu **Eviction API** cho Pod có thể evict.
4. API server đối chiếu PDB chọn Pod và trạng thái budget. Nếu không còn lượt gián đoạn, yêu cầu có thể bị từ chối, thường với `429 Too Many Requests`; `drain` thử lại thay vì vượt quyền bảo vệ.
5. Sau eviction được chấp nhận, Pod bắt đầu quá trình terminate; controller tạo/thay thế Pod theo trạng thái mong muốn và scheduler phân bổ tài nguyên. Readiness của Pod thay thế phải đạt thì budget mới có thể phục hồi.

```mermaid
flowchart TD
    A[Người vận hành yêu cầu drain node] --> B[Cordon node]
    B --> C[Drain gửi yêu cầu pods/eviction]
    C --> D{PDB còn gián đoạn được phép?}
    D -->|Có| E[Eviction được chấp nhận]
    D -->|Không| F[Trả lỗi hoặc chờ retry]
    E --> G[Pod cũ terminate]
    G --> H[Controller duy trì số replica mong muốn]
    H --> I[Scheduler đặt Pod mới lên node phù hợp]
    I --> J[Pod mới Ready, budget phục hồi]
    J --> C
    F --> K[Kiểm tra PDB, readiness và capacity]
```

**Cordon không đồng nghĩa drain hoàn tất.** Node có thể đã ở trạng thái `SchedulingDisabled` trong khi một số Pod vẫn chạy vì PDB không cho phép eviction, Pod không chịu sự quản lý của controller, hoặc còn ràng buộc khác. Đừng cho rằng `kubectl drain` đã thành công chỉ vì node chuyển sang unschedulable.

Giới hạn bảo vệ này là **theo Pod thuộc một selector trong namespace**, không phải một cam kết cấp Service. Pod vẫn có thể có `Ready=True` nhưng ứng dụng lỗi logic, mất kết nối database hoặc phụ thuộc hỏng; PDB sẽ không tự phát hiện đầy đủ những lỗi đó.

## 3. Cấu hình PDB và cách tính ngân sách

Một PDB thường có `apiVersion: policy/v1`, `kind: PodDisruptionBudget`, `spec.selector` và **chính xác một** trong hai trường `minAvailable` hoặc `maxUnavailable`.

Giả sử Deployment `checkout` có ba replica với nhãn `app: checkout` trong namespace `shop`:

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

Nếu cả ba Pod đều được tính là khỏe, PDB cho phép **một** lần gián đoạn tự nguyện tại thời điểm đó. Sau khi một Pod không còn Ready, chỉ còn hai Pod khỏe, PDB không cho phép eviction tiếp theo cho đến khi số Pod khỏe được phục hồi theo budget.

Một cấu hình tương đương về ngưỡng với Deployment ba replica là:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: shop
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout
```

**Không khai báo đồng thời** `minAvailable` và `maxUnavailable`. Hai ví dụ là **hai phương án thay thế cho cùng một PDB**. `maxUnavailable` phù hợp khi các Pod chọn bởi PDB đều thuộc **cùng một controller** có số replica mong muốn xác định. Nếu một selector gom nhiều controller hoặc Pod không có controller, không nên dùng `maxUnavailable` theo cách đó; hãy thiết kế phạm vi PDB đúng workload, hoặc cân nhắc `minAvailable` khi cần thiết.

### Công thức và các trường hợp làm tròn

Với workload ổn định có `N` Pod kỳ vọng:

- `minAvailable: M`: yêu cầu ít nhất `M` Pod khỏe; nếu là phần trăm thì tính trên số Pod kỳ vọng và **làm tròn lên**.
- `maxUnavailable: U`: cho phép tối đa `U` Pod không khả dụng; nếu là phần trăm thì **làm tròn lên** số Pod có thể không khả dụng. Số Pod khỏe mong muốn xấp xỉ `N - U`.
- Khi không có disruption đang xử lý và trạng thái controller đã cập nhật, số lượt eviction thêm tối đa có thể hình dung là `max(0, currentHealthy - desiredHealthy)`. **Giá trị có thẩm quyền là `status.disruptionsAllowed`**, vì controller còn tính cả yêu cầu đang chờ, trạng thái Pod và số liệu quan sát được.

| Replica kỳ vọng | Cấu hình | Pod khỏe tối thiểu cần có | Nếu tất cả đang khỏe, có thể evict lần lượt bao nhiêu Pod trước khi cần chờ phục hồi? |
| ---: | --- | ---: | ---: |
| 3 | `minAvailable: 2` | 2 | 1 |
| 3 | `maxUnavailable: 1` | 2 | 1 |
| 3 | `minAvailable: "80%"` | 3 vì `ceil(2.4)=3` | 0 |
| 3 | `maxUnavailable: "30%"` | 2 vì `ceil(0.9)=1` được phép thiếu | 1 |
| 5 | `maxUnavailable: "30%"` | 3 vì `ceil(1.5)=2` được phép thiếu | 2 |
| 1 | `minAvailable: 1` | 1 | 0 |

Phần trăm được tính từ **quy mô mong muốn của workload**, không lấy phần trăm trên số Pod `Ready` ở thời điểm bất kỳ. Khi HPA hoặc controller scale số replica, ngân sách có thể thay đổi theo số replica mới. `minAvailable: "100%"` hoặc `maxUnavailable: 0` thường có nghĩa **không còn chỗ cho voluntary eviction** nếu workload đang ở đúng mức mong muốn.

### `selector` là điểm quyết định phạm vi bảo vệ

PDB chỉ chọn Pod **trong namespace của chính PDB**. Nên đặt nhãn selector đủ hẹp để chỉ bao trùm workload cần bảo vệ và tương ứng với nhãn Pod thực tế:

```bash
kubectl -n shop get deployment checkout --show-labels
kubectl -n shop get deployment checkout \
  -o jsonpath='{.spec.selector.matchLabels}{"\n"}'
kubectl -n shop get pods -l app=checkout -o wide --show-labels
kubectl -n shop get pdb checkout-pdb -o yaml
```

**Cảnh báo khi dùng `policy/v1`:** `spec.selector: {}` là selector rỗng và **chọn mọi Pod trong namespace**. Nó có thể vô tình khiến một PDB bảo vệ nhiều ứng dụng không liên quan. Điều này khác với cách selector rỗng từng được xử lý trong `policy/v1beta1`. Tránh dùng `{}` chỉ vì chưa biết nhãn chính xác. Nếu selector không chọn Pod nào, PDB không đem lại bảo vệ cho workload mà bạn tưởng đang được bảo vệ.

## 4. Đọc trạng thái PDB để biết lý do eviction bị chặn

Các thông tin quan trọng nằm ở `.status`, do bộ điều khiển Kubernetes cập nhật:

| Trường | Ý nghĩa khi chẩn đoán |
| --- | --- |
| `status.expectedPods` | Số Pod được kỳ vọng theo workload/controller được PDB chọn |
| `status.currentHealthy` | Số Pod đang được tính là khỏe, chủ yếu dựa trên trạng thái Pod `Ready` |
| `status.desiredHealthy` | Số Pod khỏe tối thiểu mà budget yêu cầu |
| `status.disruptionsAllowed` | Số eviction có chủ đích có thể chấp nhận thêm tại trạng thái hiện tại |
| `status.disruptedPods` | Các Pod đã được chấp nhận eviction gần đây nhưng quá trình cập nhật/xóa chưa hoàn tất |
| `metadata.generation` / `status.observedGeneration` | Đối chiếu controller đã quan sát cấu hình PDB mới hay chưa |

Kiểm tra từ tổng quan đến Pod cụ thể:

```bash
NS=shop
APP=checkout
PDB=checkout-pdb

kubectl -n "$NS" get pdb
kubectl -n "$NS" describe pdb "$PDB"
kubectl -n "$NS" get pdb "$PDB" -o yaml
kubectl -n "$NS" get deployment "$APP" -o wide
kubectl -n "$NS" get pods -l app=checkout -o wide
kubectl -n "$NS" get events --sort-by=.lastTimestamp

# Đọc riêng các số cần thiết khi xem budget.
kubectl -n "$NS" get pdb "$PDB" -o jsonpath='{.status.expectedPods}{" expected, "}{.status.currentHealthy}{" currentHealthy, "}{.status.desiredHealthy}{" desiredHealthy, "}{.status.disruptionsAllowed}{" disruptionsAllowed\n"}'
```

Ví dụ kết quả đã ổn định:

```text
NAME           MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
checkout-pdb   2               N/A               1                     3d

expectedPods=3, currentHealthy=3, desiredHealthy=2, disruptionsAllowed=1
```

Nếu sau một eviction `currentHealthy=2`, `desiredHealthy=2` thì `disruptionsAllowed` thường trở về `0` và một lượt drain tiếp theo phải chờ. Nếu `currentHealthy=1` vì hai Pod đồng thời lỗi readiness, budget **không thể sửa lỗi đó**; nó chỉ ngăn các voluntary eviction tiếp theo nếu còn Pod được bảo vệ.

`status.disruptionsAllowed` có thể đổi giữa lúc bạn đọc và lúc công cụ gửi yêu cầu eviction. Một yêu cầu eviction vẫn có thể bị từ chối do tranh chấp thời điểm hoặc trạng thái đang cập nhật. Vì vậy, đọc `ALLOWED DISRUPTIONS: 1` là thông tin phục vụ điều tra, **không phải cam kết** rằng một thao tác drain lớn chắc chắn hoàn tất.

## 5. Khi `kubectl drain` bị kẹt: chẩn đoán có hệ thống

Giả sử cần bảo trì node `worker-2`. Trước khi drain, xem node đó đang chứa Pod gì và các PDB liên quan:

```bash
NODE=worker-2
kubectl get node "$NODE" -o wide
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A
kubectl -n shop describe pdb checkout-pdb
kubectl -n shop get pods -l app=checkout -o wide
```

Chỉ khi đã chuẩn bị bảo trì và đánh giá khả năng khôi phục, người vận hành mới thực hiện drain. Ví dụ lệnh vận hành thường gặp:

```bash
# Tác động trực tiếp lên workload: chỉ chạy trong cửa sổ bảo trì đã phê duyệt.
# --ignore-daemonsets bỏ qua Pod do DaemonSet quản lý.
kubectl drain worker-2 --ignore-daemonsets
```

Nếu drain báo lỗi dạng `Cannot evict pod as it would violate the pod's disruption budget`, đó là dấu hiệu rõ để kiểm tra PDB. Nhưng **không phải mọi lỗi drain đều là PDB**. Một node có thể không drain được vì Pod không có controller, Pod dùng `emptyDir`, Pod DaemonSet, static Pod hoặc một Pod bị giữ lâu ở `Terminating`.

| Dấu hiệu | Điều cần xác minh | Cách xử lý ưu tiên |
| --- | --- | --- |
| `ALLOWED DISRUPTIONS=0`, mọi Pod vẫn Ready | Budget quá chặt so với số replica, ví dụ một replica với `minAvailable: 1` | Tăng replica và bảo đảm replica mới Ready; chỉ thay budget khi hiểu mức mất khả dụng có thể chấp nhận |
| `currentHealthy < desiredHealthy` | Pod `NotReady`, `Pending`, `CrashLoopBackOff`, image pull, probe, PVC hoặc thiếu tài nguyên | Sửa nguyên nhân Pod không Ready, kiểm tra scheduler/capacity và phục hồi healthy count |
| PDB `expectedPods` không như dự tính | Selector chọn sai Pod, scale/HPA thay replica, controller ownership không phù hợp | Đối chiếu selector và ownerReferences, sửa phạm vi PDB tại nguồn quản lý cấu hình |
| PDB còn lượt nhưng drain vẫn bị từ chối | Budget cập nhật theo thời gian, eviction đang xử lý, nhiều Pod bị drain đồng thời | Đọc lại `disruptionsAllowed`, `.status.disruptedPods`, Pod và event; chờ thay thế đạt Ready |
| Pod không có controller hoặc có dữ liệu `emptyDir` | `drain` có quy tắc riêng để tránh xóa Pod/dữ liệu không thể phục hồi | Xác định owner và dữ liệu; chỉ dùng cờ phù hợp khi đã chấp nhận rủi ro |
| Pod DaemonSet vẫn trên node | `drain` không xóa Pod DaemonSet bằng Eviction API thông thường | Sử dụng `--ignore-daemonsets` nếu phù hợp; DaemonSet controller quản lý vòng đời riêng |
| Pod đang `Terminating` kéo dài | Hook `preStop`, grace period, finalizer, kubelet hoặc node/storage lỗi | Điều tra quá trình shutdown; đừng vội force delete nếu có dữ liệu hoặc lock |

`--force` của `kubectl drain` cho phép xử lý một số Pod **không được controller quản lý**; nó **không phải** công tắc bỏ qua PDB. `--delete-emptydir-data` chấp nhận nguy cơ xóa dữ liệu tạm `emptyDir`; đây cũng không phải cách gỡ PDB. Ngược lại, `--disable-eviction` khiến `drain` dùng DELETE trực tiếp và **bỏ qua PDB**, nên không dùng như lựa chọn mặc định để giải quyết một budget đang bảo vệ workload.

Khi drain hoàn tất, node vẫn đang cordon; chỉ đưa node vào nhận workload trở lại sau khi công việc bảo trì đã xong và kiểm tra điều kiện node:

```bash
# Chỉ sau khi node an toàn để nhận workload trở lại.
kubectl uncordon worker-2
kubectl get nodes -o wide
```

## 6. Pod `NotReady` và `unhealthyPodEvictionPolicy`

Trường hợp khó xuất hiện khi một Pod trên node cần bảo trì đang `Running` nhưng `Ready=False` trong thời gian dài. Ví dụ một Deployment có ba replica, PDB `minAvailable: 2`, nhưng một Pod `CrashLoopBackOff`; `currentHealthy=2`, `desiredHealthy=2`. Việc evict một Pod khỏe phải bị chặn để giữ hai Pod còn phục vụ. Tuy nhiên, việc di chuyển **Pod đã không khỏe** khỏi node cũng có thể bị hạn chế tùy chế độ unhealthy-pod eviction.

PDB hỗ trợ `spec.unhealthyPodEvictionPolicy` với hai giá trị:

| Giá trị | Hành vi đối với Pod `Running` nhưng chưa `Ready` |
| --- | --- |
| `IfHealthyBudget` (mặc định) | Chỉ cho phép eviction của Pod đang không khỏe khi ứng dụng **chưa** bị suy giảm dưới budget (`currentHealthy >= desiredHealthy`) |
| `AlwaysAllow` | Cho phép evict Pod `Running` không khỏe để node có thể được drain dù budget đã suy giảm; các Pod khỏe vẫn chịu giới hạn PDB bình thường |

Cấu hình khi đã đánh giá phù hợp với workload:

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

`AlwaysAllow` hữu ích khi Pod đang lỗi và giữ node không thể bảo trì, nhưng **không làm Pod khỏe miễn nhiễm khỏi ngân sách** và không tự chữa bệnh ứng dụng. Nếu Pod đang `NotReady` thực chất vẫn xử lý công việc quan trọng hoặc readiness probe sai, cần đánh giá lại giả định về “không khỏe” trước khi sử dụng. Cũng không nên thay đổi policy này chỉ để làm mọi drain qua được mà không điều tra nguyên nhân ứng dụng mất readiness.

## 7. Những tình huống PDB không bảo vệ được

### 7.1 Rollout Deployment không chịu ràng buộc trực tiếp bởi PDB

Deployment có chiến lược `RollingUpdate` với `maxSurge`, `maxUnavailable` và `minReadySeconds`; chính các tham số đó điều chỉnh việc tăng/giảm ReplicaSet khi triển khai phiên bản mới. PDB **không trực tiếp ngăn Deployment controller** thu hẹp ReplicaSet cũ. Pod chưa Available do rollout vẫn làm giảm số Pod khỏe khi PDB tính khả năng tiếp nhận **các eviction khác** như drain.

Ví dụ Deployment ba replica với `maxUnavailable: 1`, PDB `minAvailable: 3`. Deployment có thể tiến hành rollout dựa trên strategy riêng, dù PDB đang không có quyền eviction. Nếu một replica mới chưa Ready, `disruptionsAllowed` của PDB sẽ càng thấp; drain cùng lúc có thể bị chặn. Thiết kế thời điểm bảo trì tránh trùng rollout và kiểm tra cả **Deployment rollout status** lẫn PDB.

```bash
kubectl -n shop get deployment checkout -o yaml
kubectl -n shop rollout status deployment/checkout --timeout=60s
kubectl -n shop get replicasets -o wide
kubectl -n shop get pdb checkout-pdb
```

Đừng đổi PDB để sửa một Deployment rollout bị kẹt vì image, readiness hay tài nguyên. Khi Pod mới không Ready, nguyên nhân cần giải quyết là image/configuration, probe, scheduling, PVC hoặc Service phụ thuộc.

### 7.2 Xóa Pod trực tiếp và thao tác vượt Eviction API

`kubectl delete pod <pod>`, các controller có quyền DELETE và thao tác drain dùng `--disable-eviction` có thể bỏ qua kiểm soát ngân sách PDB. API server xử lý DELETE Pod theo quy trình xóa thông thường; PDB **không phải** một admission policy cấm mọi DELETE.

Các lệnh xóa/force-delete không phải phép thử an toàn để “xem PDB có hoạt động không”. Nếu Pod sử dụng persistent volume hoặc thực hiện giao dịch có trạng thái, force deletion còn có nguy cơ tạo hai instance cùng thao tác dữ liệu khi node cũ chưa thực sự dừng tiến trình.

### 7.3 Sự cố node, kubelet eviction và mất một vùng khả dụng

PDB không cứu được Pod khi node mất điện, kernel panic, storage hỏng, mất mạng giữa node và control plane hoặc một zone gặp sự cố. Nó cũng không ngăn kubelet loại Pod do node-pressure, hay ngăn container bị `OOMKilled`.

Nếu cả ba Pod của Deployment nằm trên cùng một node hoặc một zone, PDB `minAvailable: 2` **không cứu được hai Pod** khi failure domain đó mất. Khả dụng thực tế đòi hỏi replica đủ nhiều và **phân bố Pod** theo topology (zone/node), có capacity dự phòng và đường truy cập Service hoạt động.

### 7.4 PDB không thay thế readiness, capacity hoặc ứng dụng chịu lỗi

Pod `Ready=True` không chắc nghiệp vụ đã thành công; ứng dụng có thể trả HTTP 500 hoặc phản hồi sai. Ngược lại, liveness probe quá nhạy có thể restart container, làm mất availability dù PDB chưa từng cho phép eviction nào. Khi Pod thay thế `Pending` do thiếu CPU, ràng buộc anti-affinity, taint/toleration hay PVC, PDB không thể tự tạo node hoặc gắn volume giúp Pod Ready.

Với workload cần quorum như database/consensus cluster, ngưỡng PDB còn phải phản ánh **quorum và cách dữ liệu được sao chép**. Chỉ có đủ Pod Ready chưa chắc dữ liệu đã đồng bộ hoặc leader đã bầu xong. PDB là lớp bảo vệ bổ sung cho logic cluster; không thay thế việc ứng dụng tự hỗ trợ failover và đảm bảo tính nhất quán.

## 8. Thực hành phân tích ba ca sự cố

### Ca A — Single replica khiến drain bị chặn

**Trạng thái:** Deployment `billing` có `replicas: 1`, PDB `minAvailable: 1`, Pod duy nhất đang Ready trên `worker-2`. `kubectl get pdb` báo `ALLOWED DISRUPTIONS=0`.

**Giải thích:** Evict Pod duy nhất sẽ làm số Pod khỏe giảm từ 1 xuống 0, thấp hơn ngưỡng PDB. `kubectl drain` sử dụng Eviction API sẽ chờ/từ chối, dù Pod vẫn khỏe.

**Hướng xử lý:** Nếu ứng dụng cho phép chạy song song, nâng replicas lên ít nhất hai, bảo đảm Pod mới thật sự Ready ở node khác và budget có một lượt eviction. Nếu kiến trúc chỉ cho phép một instance, lên kế hoạch dừng dịch vụ hoặc chuyển vai trò theo runbook riêng; đừng giả vờ zero downtime bằng cách xóa PDB.

### Ca B — Ba replica nhưng chỉ hai Pod khỏe

**Trạng thái:** Deployment `checkout` có ba Pod: hai Ready và một `Pending` do `Insufficient cpu`. PDB `minAvailable: 2` cho `currentHealthy=2`, `desiredHealthy=2`, `disruptionsAllowed=0`. Bảo trì node chứa một Pod Ready bị chặn.

**Giải thích:** PDB đang đúng nhiệm vụ. Nếu evict thêm một Pod Ready, số instance phục vụ chỉ còn một. Việc thêm PDB hoặc sửa `maxSurge` tùy tiện không tạo ra capacity bị thiếu.

**Hướng xử lý:** Kiểm tra `kubectl describe pod <pending-pod>`, request/allocatable, affinity, taint và khả năng tăng node. Khi Pod thứ ba Ready, budget tăng lên 1 và có thể drain từng node theo kế hoạch.

### Ca C — Bảo trì thành công nhưng sự cố vẫn xảy ra

**Trạng thái:** Ba Pod có PDB `minAvailable: 2` được đặt trên ba node. Một drain dùng Eviction API di chuyển an toàn một Pod. Ngay sau đó một node khác bị mất điện, khiến chỉ còn một Pod Ready.

**Giải thích:** PDB chỉ điều tiết eviction tự nguyện ở thời điểm được kiểm tra; nó **không ngăn** node khác gặp sự cố ngoài ý muốn. Availability budget là một hàng rào trong kế hoạch vận hành, không phải cam kết rằng phần còn lại của cluster sẽ không hỏng.

**Hướng xử lý:** Cần capacity dự phòng, replica phân bố theo node/zone, theo dõi readiness và alert sự cố node; khi thực hiện bảo trì, quan sát Pod replacement và hệ thống đủ khỏe **trước khi** tiếp tục thao tác trên node khác.

## 9. Thiết kế PDB cùng những cơ chế khả dụng khác

PDB nên được xây dựng từ nhu cầu nghiệp vụ, không phải copy một giá trị chung cho mọi Deployment.

| Cơ chế | Bảo vệ điều gì | Liên hệ với PDB |
| --- | --- | --- |
| Replicas + controller | Duy trì số Pod mong muốn khi Pod bị mất | Nếu không có Pod thay thế, budget không thể phục hồi |
| Readiness probe | Báo Pod có đủ điều kiện nhận traffic | Ảnh hưởng `currentHealthy`; probe sai làm số đếm không phản ánh ứng dụng thực |
| `topologySpreadConstraints` / pod anti-affinity | Trải Pod qua node/zone theo ràng buộc | Giảm nguy cơ nhiều Pod bị mất cùng một failure domain |
| Deployment `maxUnavailable` / `maxSurge` | Điều tiết rollout phiên bản mới | Có thể làm giảm available Pods dù PDB không trực tiếp chặn rollout |
| HPA và Cluster Autoscaler | Điều chỉnh số replica và capacity | HPA thay quy mô PDB; autoscaler cần xét drain/eviction khi rút node |
| Pod termination + `preStop` + `terminationGracePeriodSeconds` | Giúp Pod ngừng nhận traffic và hoàn tất công việc đang xử lý | Eviction được chấp nhận vẫn cần shutdown an toàn |
| Service + EndpointSlice | Định tuyến tới các endpoint phù hợp | PDB không đảm bảo Service đã có endpoint khả dụng hoặc request thành công |

Ví dụ cho dịch vụ web cần ít nhất hai instance còn hoạt động: triển khai ba replica, đặt PDB `minAvailable: 2`, phân bố Pod qua ít nhất hai node bằng topology spread, cấu hình readiness phản ánh khả năng phục vụ, chuẩn bị đủ resource cho Pod thay thế và drain tuần tự. Nếu traffic/quorum đòi tối thiểu ba instance, cần tăng tổng số replica hoặc chấp nhận cửa sổ bảo trì, thay vì giữ ba replica với PDB đòi cả ba luôn Available.

Một cấu hình workload và PDB phải được xem **cùng nhau**. Chỉ sửa `minAvailable` thành `0` để unblock drain có thể giải quyết thao tác bảo trì nhưng đồng thời phá mục tiêu khả dụng. Khi cần ngoại lệ có rủi ro, phải xác định phạm vi ảnh hưởng và phương án khôi phục trước khi thay đổi.

## 10. Quy trình vận hành an toàn trước, trong và sau bảo trì

### Trước bảo trì

1. Kiểm tra workload phục vụ người dùng và số Pod Ready, PDB, chủ sở hữu Pod, topology và node sắp bảo trì.
2. Đối chiếu yêu cầu nghiệp vụ: dịch vụ chịu được mất bao nhiêu instance, có leader/quorum, persistent volume hoặc session local không?
3. Xác minh node khác còn tài nguyên/scheduling capacity cho Pod thay thế; rà soát affinity, topology spread, PVC, requests và HPA.
4. Đảm bảo không có rollout, migration hoặc sự cố khác làm giảm availability cùng lúc; chờ budget phục hồi khi cần.
5. Kiểm tra quyền vận hành qua RBAC và kế hoạch rollback; `kubectl auth can-i create pods/eviction -n shop` giúp xác minh quyền gửi yêu cầu eviction theo namespace.

### Trong bảo trì

Thực hiện drain theo runbook và quan sát tiến trình. Nếu bị `429` hay báo vi phạm PDB, **kiểm tra** trạng thái và nguyên nhân Pod không Ready thay vì dùng `--disable-eviction` để ép thành công. Với workload stateful, chỉ dịch chuyển node khi việc đồng bộ dữ liệu/failover được xác nhận an toàn.

```bash
kubectl -n shop get pdb -w
# Ở terminal khác, theo dõi Pod và node sau khi drain đã được cho phép.
kubectl -n shop get pods -l app=checkout -o wide -w
kubectl get nodes -o wide
```

`-w` là chế độ theo dõi thay đổi, có thể dừng bằng Ctrl+C. Số `ALLOWED DISRUPTIONS` có thể tạm bằng 0 trong lúc Pod mới chưa Ready; đừng lặp drain lên nhiều node dựa trên số replicas mong muốn mà bỏ qua trạng thái thực.

### Sau bảo trì

Xác minh Pod mới Ready/Available, ReplicaSet hoặc StatefulSet đạt trạng thái mong muốn, Service có EndpointSlice sẵn sàng, request nghiệp vụ thực tế thành công và các chỉ số lỗi/latency không tăng. Đọc lại PDB để đảm bảo budget phục hồi; chỉ `uncordon` node đã bảo trì khi node khỏe và đã được trả về pool theo quy trình. Ghi nhận thời gian drain, số Pod bị evict, các lần bị PDB từ chối và sự cố cần cải thiện.

## 11. Những ngộ nhận cần tránh

- **“Có PDB thì Pod không bao giờ chết.”** Sai: PDB chỉ hạn chế eviction có chủ đích qua Eviction API; node hỏng, OOM, kubelet pressure và DELETE trực tiếp vẫn có thể làm Pod mất.
- **“Drain bị kẹt thì thêm `--force` là vượt PDB.”** Sai: `--force` xử lý Pod không có controller; `--disable-eviction` mới bỏ qua PDB và có rủi ro mất khả dụng.
- **“PDB bảo đảm rollout không gây downtime.”** Sai: rollout có chiến lược riêng; cần cấu hình `maxUnavailable`, `maxSurge`, probes và capacity.
- **“`ALLOWED DISRUPTIONS=1` nghĩa là mọi Pod trên node đều có thể xóa.”** Sai: số này áp dụng cho các Pod PDB đang bảo vệ, biến động theo thời gian và không xử lý những cản trở drain khác.
- **“Cứ đặt `minAvailable: 100%` là an toàn nhất.”** Giá trị này có thể khiến bảo trì không thể tiến hành; cần quyết định theo số replica, SLO, quorum và khả năng tạo Pod thay thế.
- **“PDB thay thế đa vùng hoặc backup.”** Sai: PDB không dự phòng node, zone, storage và dữ liệu; phải có thiết kế failure domain, khôi phục và đồng bộ riêng.

### Câu hỏi tự kiểm tra

1. Vì sao `kubectl drain` có thể bị PDB chặn nhưng `kubectl delete pod` vẫn xóa được cùng Pod đó?
2. Deployment có ba replica, `minAvailable: 2`, nhưng một Pod `Ready=False`. `disruptionsAllowed` thường là bao nhiêu và cần điều tra điều gì?
3. Khác biệt nào giữa `kubectl drain --force` và `kubectl drain --disable-eviction`?
4. Tại sao PDB `minAvailable: 3` không ngăn Deployment ba replica thực hiện RollingUpdate?
5. Trường `unhealthyPodEvictionPolicy: AlwaysAllow` giải quyết tình huống gì và không giải quyết được điều gì?
6. Vì sao một PDB tốt vẫn không bảo vệ được ứng dụng nếu toàn bộ Pod cùng nằm trên một node hoặc zone?

### Tài liệu tham khảo chính thức

- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions, PDB và cơ chế Eviction API.
- [Kubernetes — Specifying a Disruption Budget for your Application](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): thiết kế `minAvailable`, `maxUnavailable`, selector và lưu ý vận hành.
- [Kubernetes — API-initiated Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/): điều kiện cho phép eviction và hành vi khi bị PDB từ chối.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): cordon, drain, các Pod đặc biệt và cờ thao tác.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate và điều kiện Ready/Available.
