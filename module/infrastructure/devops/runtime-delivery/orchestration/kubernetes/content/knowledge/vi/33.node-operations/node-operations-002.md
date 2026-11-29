# Cordon, uncordon và phân biệt với drain trong Kubernetes

Trong vận hành Kubernetes, một node có thể cần được bảo trì vì nâng cấp hệ điều hành, thay kubelet, sửa ổ đĩa, xử lý lỗi phần cứng hoặc giảm tải. Khi đó, câu hỏi không chỉ là “làm sao ngừng dùng node?”, mà còn là **có cho phép Pod mới đến node hay không**, **có cần di chuyển các workload đang chạy không** và **khi nào node được phép nhận workload trở lại**.

Ba lệnh `kubectl cordon`, `kubectl drain` và `kubectl uncordon` giải quyết những phần khác nhau của quy trình. Dùng nhầm chúng có thể khiến node vẫn còn Pod quan trọng khi chuẩn bị tắt máy, hoặc khiến ứng dụng gián đoạn do bị xóa Pod quá nhanh. Bài này thuộc chương **Vận hành node** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, kết nối cơ chế scheduler, controller trạng thái mong muốn, PodDisruptionBudget (PDB), Service networking và các nguyên tắc bảo trì an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích `spec.unschedulable` của Node và ý nghĩa của `SchedulingDisabled` khi xem `kubectl get nodes`.
- Phân biệt chính xác việc **chặn lập lịch Pod mới** (`cordon`), **yêu cầu di dời Pod hiện có** (`drain`) và **mở lại khả năng lập lịch** (`uncordon`).
- Hiểu vì sao drain thường sử dụng Eviction API, có thể bị PDB chặn và không bảo đảm Pod thay thế sẽ Ready.
- Chọn đúng cách xử lý DaemonSet, Pod không có controller, `emptyDir`, workload stateful và node không đủ năng lực tiếp nhận.
- Thực hiện một quy trình bảo trì có bước kiểm tra trước, theo dõi trong lúc thực hiện và xác nhận sau khi đưa node trở lại.
- Chẩn đoán trường hợp node còn `SchedulingDisabled`, drain bị kẹt, Pod Pending hoặc workload không được lập lịch lại.

## 2. Bức tranh tổng thể: scheduler và controller làm gì?

Kubernetes duy trì trạng thái mong muốn bằng các controller, ví dụ Deployment muốn có 4 replica, StatefulSet muốn có 3 Pod có danh tính ổn định. **Scheduler** chọn node cho những Pod chưa được gắn node. **Kubelet** trên node vận hành các Pod đã được gắn vào node ấy.

Khi thực hiện `cordon`, Kubernetes đánh dấu Node không đủ điều kiện nhận Pod mới qua scheduling thông thường. Các Pod đã chạy trên node **không bị tự động evict hay restart chỉ vì thao tác cordon**. Khi drain, công cụ cố gắng yêu cầu evict/xóa các Pod phù hợp; controller của workload có thể tạo Pod thay thế để khôi phục số replica. Khi uncordon, scheduler có thể chọn node trở lại nếu các điều kiện khác cho phép.

```mermaid
flowchart TD
    A["Node đang nhận Pod mới"] -->|"kubectl cordon"| B["spec.unschedulable=true"]
    B --> C["Pod đang chạy vẫn ở lại"]
    C -->|"kubectl drain"| D["Cordon + yêu cầu evict Pod đủ điều kiện"]
    D --> E{"Eviction được cho phép?"}
    E -->|"Có"| F["Pod kết thúc; controller tạo/thay replica"]
    E -->|"Bị PDB hoặc điều kiện khác chặn"| G["Drain chờ / báo lỗi; Pod còn lại"]
    F --> H["Scheduler tìm node khác phù hợp"]
    H --> I["Pod thay thế Ready khi điều kiện đáp ứng"]
    G --> J["Khắc phục rồi tiếp tục drain"]
    I --> K["Bảo trì node"]
    K -->|"kubectl uncordon"| L["spec.unschedulable=false"]
    L --> M["Node có thể nhận Pod mới nếu Ready và hợp lệ"]
```

Các thao tác này là **điều khiển thông qua Kubernetes API**. Chúng không tự sửa kernel, reboot máy, gỡ taint, thay cấu hình ứng dụng hay tạo thêm CPU/RAM.

## 3. Bảng phân biệt cordon, drain và uncordon

| Lệnh | Thay đổi cốt lõi | Ảnh hưởng Pod đã chạy | Ảnh hưởng Pod mới | Dùng khi |
| --- | --- | --- | --- | --- |
| `kubectl cordon NODE` | Đặt `Node.spec.unschedulable=true`. | Pod hiện có vẫn chạy; không evict chỉ vì cordon. | Scheduler thông thường tránh chọn node này cho Pod chưa được gắn node. | Muốn ngăn workload mới tới node trong lúc đánh giá/bảo trì. |
| `kubectl drain NODE` | Cordon node rồi cố gắng evict/xóa các Pod có thể di dời. | Pod được chọn sẽ bắt đầu kết thúc khi yêu cầu được chấp nhận; một số loại Pod được bỏ qua hoặc chặn drain. | Node vẫn không nhận Pod mới từ scheduler thông thường. | Cần sơ tán workload trước khi đưa node ra khỏi dịch vụ hoặc reboot. |
| `kubectl uncordon NODE` | Đặt `Node.spec.unschedulable=false`. | Không đưa Pod trước đó trở về; không khởi động lại Pod hiện có. | Scheduler có thể chọn node lại, nếu Ready và thỏa điều kiện lập lịch. | Kết thúc bảo trì và muốn node tham gia nhận workload mới. |

**Điều rất dễ nhầm:** `uncordon` không phải “đảo ngược drain”. Drain đã khiến Pod bị loại khỏi node; các Pod do controller quản lý có thể đang chạy trên node khác và không tự chuyển ngược khi bạn uncordon.

## 4. Hiểu đúng trạng thái node: `Ready` khác `SchedulingDisabled`

Ví dụ kết quả:

```text
NAME       STATUS                     ROLES    AGE    VERSION
worker-a   Ready                      <none>   20d    v1.xx.x
worker-b   Ready,SchedulingDisabled   <none>   20d    v1.xx.x
worker-c   NotReady                   <none>   20d    v1.xx.x
```

Các giá trị và tên chỉ là minh họa.

- `Ready` là Node condition do kubelet và control plane phản ánh khả năng hoạt động của node; không đơn giản là công tắc lập lịch.
- `SchedulingDisabled` là cách `kubectl get nodes` biểu diễn việc Node bị đánh dấu `spec.unschedulable=true`. **Nó không phải một Node condition tên “SchedulingDisabled”.**
- Một node có thể đồng thời `Ready` và `SchedulingDisabled`: node còn hoạt động, Pod cũ có thể vẫn phục vụ, nhưng scheduler không đặt Pod mới thông thường vào đó.
- Một node `NotReady` có thể có `spec.unschedulable=false`; uncordon sẽ không sửa lỗi kubelet, mạng hoặc health của node. Scheduler còn xét điều kiện và taint liên quan.

Kiểm tra cụ thể:

```bash
kubectl get nodes -o wide
kubectl describe node worker-a
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get node worker-a -o yaml
```

Giá trị `spec.unschedulable` có thể là `true`, `false` hoặc không được hiển thị nếu trường chưa khai báo; điều quan trọng là hành vi scheduling.

### 4.1. Cordon không giống taint

Taint như `node.kubernetes.io/not-ready:NoSchedule` hay `dedicated=infra:NoSchedule` là một cơ chế điều kiện lập lịch riêng, kết hợp với toleration của Pod. Cordon dùng trường `spec.unschedulable` trên Node. Một Pod có toleration phù hợp với một taint **không đồng nghĩa** nó vượt qua mọi ràng buộc `unschedulable`, affinity, tài nguyên hoặc policy.

DaemonSet và một số đường đặt Pod đặc biệt có ngoại lệ trong thực tế: DaemonSet controller thường thiết lập toleration cần thiết để quản lý Pod trên node; Pod được gắn trực tiếp bằng `spec.nodeName` có thể bỏ qua bước quyết định của scheduler. Vì vậy, đừng coi cordon là cơ chế cô lập tuyệt đối hoặc một biện pháp an ninh ngăn mọi Pod xuất hiện trên node.

### 4.2. Cordon không ngắt traffic đến Pod đang chạy

Service định tuyến đến các endpoint đủ điều kiện, thường gắn với Pod Ready. Một Pod vẫn Ready trên node vừa cordon có thể tiếp tục nhận request bình thường. Cordon không tự đánh dấu Pod NotReady, không rút Pod khỏi EndpointSlice và không ra lệnh cho ứng dụng ngừng phục vụ.

Nếu muốn bảo trì có tắt máy hoặc khởi động lại node, chỉ cordon thường **chưa đủ**; cần kế hoạch sơ tán workload và kiểm tra tác động khi chúng ngừng hoạt động.

## 5. `kubectl cordon`: khi nào và kiểm tra ra sao?

### 5.1. Chặn scheduling trước khi bắt đầu thay đổi

Trong ví dụ sau, `worker-a` là node dự kiến bảo trì:

```bash
kubectl cordon worker-a
kubectl get node worker-a
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
```

Khi thành công, node được đánh dấu không cho scheduling thông thường. Các Pod hiện tại vẫn tồn tại:

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
```

Tập Pod trả về có thể bao gồm Deployment, StatefulSet, DaemonSet, static Pod, các Pod đang kết thúc hoặc các loại workload khác. **Không kết luận node đã trống chỉ từ kết quả cordon.**

### 5.2. Dùng cordon để điều tra hoặc giữ node ổn định

Ví dụ node có dấu hiệu lỗi disk hoặc mạng. Cordon có thể hạn chế scheduler đẩy thêm Pod thông thường vào node trong lúc kiểm tra, giảm biến động trạng thái. Tuy nhiên, nếu node đang chứa Pod nhạy cảm, những Pod đó vẫn chịu rủi ro cho tới khi được di dời hoặc khôi phục bằng chiến lược phù hợp.

Cordon là thao tác có thể lặp lại về mặt trạng thái mong muốn: khi node đã `unschedulable=true`, mục đích vẫn là giữ node không nhận scheduling mới. Khi làm việc nhóm, nên ghi lại lý do và thời gian bảo trì qua quy trình quản lý thay đổi để tránh node bị cordon rồi bị bỏ quên.

## 6. `kubectl drain`: vì sao khác cordon?

`kubectl drain` được dùng trước các tác vụ cần đưa node ra khỏi dịch vụ, thường là bảo trì hoặc thay thế node. Lệnh này thực hiện **cordon node** trước rồi tìm cách loại các Pod hiện có theo loại và điều kiện phù hợp. Đường mặc định cho các Pod có thể eviction là **Eviction API**, cho phép hệ thống đánh giá PDB liên quan.

Ví dụ lệnh thường gặp khi đã kiểm tra an toàn:

```bash
kubectl drain worker-a --ignore-daemonsets --timeout=10m
```

Giải thích:

1. Node bị đặt `SchedulingDisabled`, tránh scheduler đưa thêm workload thông thường vào node đang sơ tán.
2. Drain liệt kê Pod trên node, nhận diện Pod được quản lý bởi controller và các trường hợp đặc biệt.
3. Với Pod đủ điều kiện, drain gửi yêu cầu eviction. Nếu PDB không cho phép, API có thể từ chối; drain chờ/thử lại cho đến khi ngân sách cho phép hoặc timeout.
4. Sau eviction, Pod bắt đầu kết thúc theo cơ chế lifecycle; controller của Deployment/StatefulSet có thể tạo/thay Pod để duy trì số replica mong muốn.
5. Scheduler tìm node khác hợp lệ. Nếu thiếu tài nguyên, ràng buộc node affinity, topology hoặc volume, Pod thay thế có thể Pending; drain có thể không tiến triển như kế hoạch.

### 6.1. Eviction API và PodDisruptionBudget

PDB giới hạn số gián đoạn tự nguyện thông qua Eviction API. Giả sử Deployment có 4 replica Ready, PDB `minAvailable: 3`. Ngân sách thường cho phép **1 Pod bị evict** tại một thời điểm. Khi một Pod bị evict và chưa có Pod thay thế Ready, số Pod khỏe còn 3, ngân sách thường giảm về 0; eviction tiếp theo phải chờ.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: shop
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: orders
```

PDB trên là ví dụ, yêu cầu namespace `shop` và workload được gắn nhãn `app: orders`. Selector cần khớp đúng Pod cần bảo vệ; PDB không tự tạo replica, không khắc phục Pod lỗi readiness và không bảo đảm có node khác chứa Pod thay thế.

Theo dõi:

```bash
kubectl get pdb -n shop
kubectl describe pdb orders-pdb -n shop
kubectl get pdb orders-pdb -n shop -o yaml
kubectl get pods -n shop -l app=orders -o wide
```

Các trường `status.currentHealthy`, `status.desiredHealthy` và `status.disruptionsAllowed` giúp giải thích drain có thể thực hiện bao nhiêu eviction. Không chỉ dùng công thức trên giấy: controller còn tính Pod đang trong quá trình eviction và trạng thái đồng bộ. Khi PDB bằng 0, cần điều tra ứng dụng, node và scheduling trước khi nới ngân sách.

### 6.2. Những Pod nào cần xử lý đặc biệt?

| Trường hợp | Hành vi/thách thức khi drain | Hướng xử lý |
| --- | --- | --- |
| Pod thuộc Deployment/ReplicaSet/StatefulSet | Thường có controller thay replica; eviction có thể chịu PDB. | Xác nhận replica thay thế có thể chạy và Ready, volume/quorum phù hợp. |
| Pod DaemonSet | Drain không loại chúng như Pod workload thông thường; nếu có DaemonSet, cần `--ignore-daemonsets` để bỏ qua và tiếp tục. | Chấp nhận DaemonSet Pod còn trên node cho tới khi node thật sự ngừng hoạt động/được xử lý riêng. |
| Static Pod hoặc mirror Pod | Không thể được quản lý/xóa giống Pod do API controller tạo; drain bỏ qua mirror Pod. | Kiểm tra manifest static Pod và vai trò node, nhất là control plane. |
| Pod không có controller phù hợp | Drain thường từ chối vì xóa sẽ không có controller tự thay. | Chỉ cân nhắc `--force` khi hiểu rõ cách khôi phục Pod/dữ liệu; cần kế hoạch cụ thể. |
| Pod dùng `emptyDir` | Dữ liệu `emptyDir` gắn với vòng đời Pod, có thể mất khi Pod bị xóa. | Kiểm tra dữ liệu; nếu chấp nhận mất mới dùng `--delete-emptydir-data`. |
| Pod có PVC/PV | Volume cần detach/attach hoặc tuân thủ zone/node affinity; StatefulSet có thể cần thời gian. | Kiểm tra topology lưu trữ, quyền truy cập, tiến trình flush và khả năng khôi phục. |
| Pod không Ready | Có thể khiến PDB không còn ngân sách; policy eviction của Pod không khỏe có ảnh hưởng. | Kiểm tra readiness/log và `unhealthyPodEvictionPolicy` trước khi quyết định. |

**Đừng đồng nhất một flag với “bỏ qua mọi bảo vệ”:**

- `--ignore-daemonsets`: bỏ qua sự hiện diện của DaemonSet Pod để quá trình drain tiếp tục; nó **không di dời DaemonSet Pod**.
- `--force`: cho phép tiếp tục xử lý Pod không được quản lý bởi các controller mà drain nhận diện; không phải lựa chọn mặc định để vượt PDB.
- `--delete-emptydir-data`: chấp nhận xóa Pod có dữ liệu `emptyDir`, nghĩa là chấp nhận rủi ro mất dữ liệu cục bộ đó.
- `--disable-eviction`: dùng thao tác xóa Pod thay cho Eviction API và do đó **bỏ qua kiểm tra PDB**; có thể gây gián đoạn dịch vụ, không nên dùng để xử lý nhanh drain bị chặn.
- `--timeout=10m`: giới hạn thời gian đợi của lệnh; nếu hết thời gian, drain có thể mới hoàn thành một phần.

Các flag có thể khác giữa các phiên bản `kubectl`; xem `kubectl drain --help` trên máy vận hành nếu cần. Không thêm `--force`, `--delete-emptydir-data` hay `--disable-eviction` chỉ vì lệnh mặc định báo lỗi.

### 6.3. Drain không phải thao tác “một lần là xong”

Một node có 5 Pod có thể đã evict thành công 2 Pod rồi bị PDB hoặc Pod không được quản lý chặn ở Pod thứ ba. Khi đó:

- Node **đã bị cordon** và có thể vẫn còn Pod khác.
- Hai Pod bị evict không tự quay lại node khi drain thất bại.
- Một số replica thay thế có thể đã chạy trên node khác, hoặc vẫn Pending.
- Lệnh timeout không tự rollback workload và cũng không tự uncordon node.

Vì vậy, khi drain không hoàn tất, phải **đọc lại hiện trạng** trước khi chạy lại lệnh hoặc khôi phục node vào phục vụ.

## 7. `kubectl uncordon`: mở lại scheduling, không hoàn tác việc di dời

Sau khi hạ tầng đã được kiểm tra và node đủ điều kiện nhận workload, dùng:

```bash
kubectl uncordon worker-a
kubectl get node worker-a -o wide
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
```

Uncordon đặt `spec.unschedulable=false`. Scheduler có thể xem node như một lựa chọn trở lại **nếu node Ready, đủ tài nguyên và thỏa các ràng buộc khác**. Thao tác này:

- Không tự khôi phục Pod đã bị drain về node cũ.
- Không tự sửa `NotReady`, taint, lỗi kubelet/CNI, disk pressure, memory pressure hoặc volume lỗi.
- Không bảo đảm Pod Pending được chọn lên node ngay lập tức; scheduler còn phải xét affinity, topology, resource request, taint/toleration và các điều kiện khác.
- Không thay đổi số replica mong muốn của Deployment/StatefulSet.

Nếu một node từng bị cordon để cách ly vì lỗi chưa được khắc phục, uncordon sớm có thể khiến Pod mới tiếp tục rơi vào node lỗi. Cần xem lại reason ban đầu và các tín hiệu quan sát trước khi mở scheduling.

## 8. Runbook bảo trì node an toàn

Giả sử cluster có các worker `worker-a`, `worker-b`, `worker-c`. Deployment `orders` trong namespace `shop` có 4 replica, PDB yêu cầu `minAvailable: 3`. Mục tiêu là bảo trì `worker-a` với gián đoạn tối thiểu.

### Bước 1: Xác định node và phạm vi ảnh hưởng

```bash
kubectl get nodes -o wide
kubectl describe node worker-a
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
kubectl get pdb -A
kubectl get deployment,statefulset -n shop
kubectl get pods -n shop -o wide
```

Ghi nhận node đang `Ready` hay `NotReady`, hiện có bao nhiêu Pod và loại controller nào, PDB đang bảo vệ workload nào. Xác nhận tên node để tránh cordon/drain nhầm hệ thống. Đặc biệt cẩn thận với node control plane có static Pod quan trọng; không mặc định áp dụng cùng quy trình worker node.

### Bước 2: Xác minh năng lực tiếp nhận

Kiểm tra các node còn lại có đủ CPU, memory, disk, mạng, đường tới registry, quota và điều kiện đặt Pod hay không. Resource requests, node affinity, taints/tolerations, topology spread, PVC/PV zone và anti-affinity có thể khiến Pod thay thế không có nơi chạy dù cluster còn tổng tài nguyên.

```bash
kubectl describe node worker-b
kubectl describe node worker-c
kubectl get pods -n shop -l app=orders -o wide
kubectl describe pdb orders-pdb -n shop
```

Nếu cluster có Metrics API, `kubectl top nodes` và `kubectl top pods -n shop` giúp xem mức dùng tài nguyên hiện tại. Tuy vậy, **scheduler quyết định từ resource requests và các ràng buộc**, không chỉ từ CPU/RAM đang sử dụng tại một thời điểm.

### Bước 3: Cordon node

```bash
kubectl cordon worker-a
kubectl get nodes
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
```

Node chuyển sang `Ready,SchedulingDisabled` nếu vẫn Ready. Quan sát Pod hiện có để xác nhận cordon chưa di dời chúng. Trước khi tiếp tục, kiểm tra workload nhạy cảm có replica đủ khỏe và storage phù hợp.

### Bước 4: Drain và quan sát liên tục

Khi điều kiện bảo trì đã thỏa:

```bash
kubectl drain worker-a --ignore-daemonsets --timeout=10m
```

Ở cửa sổ terminal khác, theo dõi:

```bash
kubectl get pods -n shop -l app=orders -w
kubectl get pdb orders-pdb -n shop -w
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Một luồng khả thi với PDB `minAvailable: 3`:

| Mốc | Số Pod `orders` Ready | PDB thường còn cho phép | Diễn biến |
| --- | ---: | ---: | --- |
| Trước drain | 4 | 1 | Có thể chấp nhận một eviction. |
| Eviction một Pod đã được chấp nhận | Khoảng 3 | 0 | Chờ replica thay thế. |
| Pod mới lên node còn lại và Ready | 4 | 1 | Có thể evict tiếp Pod phù hợp nếu cần. |
| Có lỗi scheduling, Pod mới Pending | 3 hoặc ít hơn | 0 | Drain bị chặn cho đến khi phục hồi điều kiện. |

Đây là mô hình minh họa. `status.disruptionsAllowed` có thể giảm ngay khi eviction được chấp nhận, trước khi cột `READY` thay đổi. Không dựa trên đồng hồ cố định để tính khi nào được evict tiếp.

### Bước 5: Xác nhận node được sơ tán phù hợp

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
kubectl get pods -n shop -o wide
kubectl get pdb orders-pdb -n shop -o yaml
kubectl get endpointslice -n shop -l kubernetes.io/service-name=orders
```

Sau drain thành công, một số Pod thuộc DaemonSet hoặc static Pod có thể còn xuất hiện; hiểu rõ loại và vai trò của chúng. Kiểm tra workload ứng dụng đủ Ready, EndpointSlice có backend ready và request thực tế qua Service/Ingress/Gateway vẫn thành công. Việc drain báo hoàn thành **không đảm bảo SLA** nếu ứng dụng lỗi hoặc backend không phục vụ được.

### Bước 6: Bảo trì node theo quy trình hạ tầng

Chỉ lúc này mới thực hiện thao tác ngoài Kubernetes như reboot, cập nhật OS, thay ổ, nâng cấp runtime/kubelet hoặc sửa network theo quy trình tổ chức. Với node đặc biệt (control plane, storage chuyên dụng), cần runbook riêng phù hợp khả năng chịu lỗi của hệ thống.

### Bước 7: Đưa node trở lại và kiểm chứng

Khi node đã khởi động ổn định, `Ready`, runtime/CNI/storage/agent cần thiết hoạt động và không còn lỗi hạ tầng đang điều tra:

```bash
kubectl get node worker-a -o wide
kubectl describe node worker-a
kubectl uncordon worker-a
kubectl get node worker-a -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get pods -n shop -o wide
kubectl get pdb orders-pdb -n shop
```

Sau uncordon, quan sát trong một khoảng phù hợp: Pod mới có thể đặt vào node bình thường, các Pod hiện có vẫn khỏe, tỷ lệ lỗi và độ trễ phục vụ request ổn định, PDB không còn bị mắc kẹt vì sự cố. Không kỳ vọng các Pod đã di dời quay trở lại `worker-a` ngay.

## 9. Chẩn đoán khi các thao tác không đạt kỳ vọng

### 9.1. Cordon thành công nhưng vẫn thấy Pod mới xuất hiện

**Dấu hiệu:** Node hiển thị `SchedulingDisabled` nhưng vẫn có Pod mới được tạo trên node.

**Kiểm tra:** đó là Pod DaemonSet, static Pod, Pod gắn trực tiếp `spec.nodeName` hay Pod đã được gắn node trước khi cordon nhưng sau đó mới chạy? Đối chiếu `metadata.creationTimestamp`, `spec.nodeName`, `ownerReferences` và Events. Cordon ngăn quyết định lập lịch thông thường của scheduler; nó không chặn mọi cơ chế tạo/bắt đầu Pod.

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-a
kubectl describe pod POD_NAME -n NAMESPACE
```

### 9.2. Drain báo vi phạm PodDisruptionBudget

**Dấu hiệu:**

```text
Cannot evict pod as it would violate the pod's disruption budget
```

**Lý do:** một lần eviction nữa sẽ không đáp ứng ngân sách PDB, thường vì số Pod Ready không đủ hoặc đã có eviction đang xử lý.

**Điều tra:**

```bash
kubectl get pdb -A
kubectl describe pdb orders-pdb -n shop
kubectl get pods -n shop -l app=orders -o wide
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Kiểm tra số replica mong muốn, Pod `Ready`, Pod `Pending`, tình trạng startup/probe, scheduler Events và cấu hình PDB. Nếu nguồn gốc là thiếu node phù hợp, bổ sung năng lực/khắc phục scheduling hoặc trì hoãn bảo trì. Thay `minAvailable` hay bỏ PDB chỉ phù hợp khi đã tính toán được tác động đến mức độ sẵn sàng; không dùng `--disable-eviction` để vượt chặn theo phản xạ.

### 9.3. Drain từ chối vì Pod không có controller

**Dấu hiệu:** công cụ cảnh báo Pod không thuộc ReplicationController, ReplicaSet, StatefulSet, DaemonSet, Job hoặc controller mà công cụ nhận diện.

**Lý do:** xóa một Pod đơn lẻ có thể làm workload mất hẳn, không có controller tạo lại. **`--force` không biến Pod đó thành Pod có replica tự phục hồi.**

**Điều tra:** xem `ownerReferences`, manifest khởi tạo, Service và dữ liệu đi kèm. Chuyển workload vào controller phù hợp hoặc chuẩn bị phương án thay thế/khôi phục rồi mới quyết định xóa.

### 9.4. Drain yêu cầu xử lý Pod dùng `emptyDir`

**Dấu hiệu:** drain từ chối xóa Pod chứa dữ liệu local `emptyDir` khi chưa được cho phép.

**Lý do:** dữ liệu `emptyDir` tồn tại trong vòng đời Pod; xóa Pod thường mất dữ liệu đó. Cần phân biệt cache có thể tái tạo với dữ liệu tạm chưa được ghi ra nơi lưu bền vững.

**Điều tra:** đọc Pod volumes/mounts, xác định ứng dụng có flush dữ liệu và cơ chế khôi phục không. Chỉ khi thật sự chấp nhận mất dữ liệu local mới cân nhắc `--delete-emptydir-data`.

### 9.5. Pod thay thế Pending sau drain

**Dấu hiệu:** Deployment vẫn `replicas: 4` nhưng có 1–2 Pod Pending, PDB `disruptionsAllowed: 0`.

**Lý do có thể:** không đủ resource requests, taint/toleration, nodeSelector/affinity, topology spread, PVC zone mismatch, quota hoặc scheduler/controller chưa hội tụ.

```bash
kubectl get pods -n shop -o wide
kubectl describe pod PENDING_POD_NAME -n shop
kubectl get nodes -o wide
kubectl describe node worker-b
kubectl get pvc -n shop
```

Đọc `FailedScheduling` trong Events và giải quyết đúng nguyên nhân. Uncordon một node đã được sửa chữa có thể tăng lựa chọn của scheduler, nhưng nếu node đang bảo trì chưa an toàn, cần ưu tiên bổ sung/thay đổi capacity phù hợp thay vì mở node lỗi.

### 9.6. Uncordon xong nhưng không có Pod nào quay lại

Đó có thể là **hành vi đúng**. Kubernetes không tự cân bằng lại tất cả Pod đang chạy chỉ vì một node mới khả dụng. Nếu ứng dụng hiện đáp ứng trạng thái mong muốn, controller không có lý do tạo thêm Pod chỉ để phủ đều các node.

Muốn đạt mục tiêu phân bố từ đầu, thiết kế `topologySpreadConstraints` hoặc affinity/anti-affinity theo yêu cầu. Các chiến lược điều phối lại Pod đang chạy (nếu có) là một quy trình riêng, cần đánh giá chi phí và PDB; đừng cố xóa Pod thủ công hàng loạt chỉ để nhìn node cân bằng.

### 9.7. Node NotReady nhưng đã uncordon

`uncordon` chỉ thay `spec.unschedulable`. Nếu Node `NotReady` do kubelet ngừng báo heartbeat, lỗi mạng, mất runtime/CNI, áp lực tài nguyên hoặc lỗi hạ tầng, hãy khắc phục nguyên nhân đó. Node condition/taint vẫn có thể khiến scheduler tránh node. Khi kiểm tra cần phân biệt lỗi node với giới hạn scheduling của Pod.

## 10. Các tình huống thực tế để chọn đúng lệnh

| Tình huống | Hành động phù hợp | Vì sao |
| --- | --- | --- |
| Muốn tạm ngăn scheduler thêm Pod lên node đang bị nghi lỗi disk, chưa sẵn sàng di dời | `cordon`, sau đó thu thập bằng chứng | Giữ Pod cũ để điều tra, giảm thêm workload mới. |
| Chuẩn bị reboot worker node cho bản vá OS | Kiểm tra capacity/PDB → `cordon`/`drain` → bảo trì → `uncordon` | Đưa workload có thể di dời đi trước khi node tắt. |
| Node đã drain xong và đã sửa xong, muốn nhận Pod mới | `uncordon` sau khi xác nhận node Ready | Mở scheduling trở lại; không cần kéo Pod cũ về. |
| Node có DaemonSet agent chạy, drain báo cần `--ignore-daemonsets` | Kiểm tra loại Pod rồi dùng flag phù hợp | DaemonSet quản lý Pod cấp node; drain không thay chúng bằng replica ở node khác như Deployment. |
| Drain báo PDB violation | Kiểm tra Ready, PDB, Pending/scheduling, khôi phục capacity | PDB đang bảo vệ ngưỡng khả dụng; phải hiểu rủi ro trước khi bỏ qua. |
| Một node chứa StatefulSet có volume ràng buộc một zone | Kiểm tra PVC/PV, zone, quorum, shutdown rồi mới drain | Pod thay thế có thể không khởi động trên node khác ngay. |
| Cluster chỉ có một replica của dịch vụ thiết yếu | Tăng độ dư thừa hoặc lập kế hoạch downtime | Cordon không di dời, drain có thể làm dịch vụ ngừng. |

## 11. Những giới hạn vận hành cần nhớ

### 11.1. Không dùng drain như công cụ “cân bằng lại” đơn thuần

Drain là thao tác phá vỡ vị trí chạy hiện tại của workload, có thể gây churn, mất cache, gián đoạn kết nối và attach/detach volume. Nếu mục tiêu là tối ưu sử dụng tài nguyên hoặc phân bố replica, hãy xem scheduling constraints và cơ chế điều phối phù hợp. Drain để bảo trì nên có lý do hạ tầng cụ thể.

### 11.2. Số replica và PDB chưa đủ nếu không có capacity

Deployment có 4 replica và PDB `minAvailable: 3` chỉ giúp giới hạn eviction tự nguyện. Nếu cả 4 replica đang ở một node, node đó gặp sự cố đột ngột vẫn có thể làm gián đoạn toàn bộ. Thiết kế thêm topology spread, nhiều node/zone, đủ tài nguyên dự phòng, kiểm tra readiness và đường mạng để bảo vệ tính khả dụng.

### 11.3. Rolling update, scaling và drain là các luồng khác nhau

Deployment controller thực hiện rolling update theo `maxSurge`/`maxUnavailable` của Deployment; PDB không trực tiếp giới hạn từng bước rolling update như với Eviction API. Scaling/HPA cũng thay đổi số replica theo cơ chế riêng. Các thao tác đó có thể làm số Pod Ready giảm, khiến PDB tạm thời hết ngân sách và **drain bị chặn gián tiếp**. Tránh lên lịch rollout lớn cùng lúc với bảo trì nhiều node nếu không có kiểm soát khả dụng.

### 11.4. Graceful termination vẫn do ứng dụng chịu trách nhiệm

Eviction chấp thuận không có nghĩa request đang xử lý được hoàn tất. Ứng dụng cần xử lý `SIGTERM`, thời gian `terminationGracePeriodSeconds` phù hợp, readiness và đóng kết nối. Service/EndpointSlice và các proxy có thể cần một khoảng để ngừng chuyển request tới Pod kết thúc. Với workload stateful, cần xét cơ chế flush, transaction, replication và quorum.

### 11.5. Quyền truy cập và audit

Cordon/uncordon làm thay đổi tài nguyên `nodes`; drain còn tác động đến Pod thông qua eviction/deletion và có thể liên quan quyền đọc nhiều namespace. RBAC có thể chặn một phần thao tác dù người vận hành xem được node. Nếu gặp `Forbidden`, xác minh quyền được phân bổ cho tài khoản vận hành và theo quy trình cấp quyền tối thiểu; không mở rộng `cluster-admin` như cách sửa nhanh.

Ghi lại người thực hiện, node, giờ bắt đầu/kết thúc, lý do bảo trì, tình trạng PDB/replica trước và sau. Đây là bằng chứng hữu ích khi cần điều tra sự cố hoặc khôi phục kế hoạch.

## 12. Bài thực hành

### Bài 1: Dự đoán trạng thái sau từng lệnh

Cluster có 3 node worker. Node `worker-a` đang `Ready`, chứa 2 Pod của Deployment `api` và 1 DaemonSet Pod. Deployment `api` có 4 replica tổng cộng, PDB `minAvailable: 3`; cả 4 Pod đang Ready.

1. Sau `kubectl cordon worker-a`, có bao nhiêu Pod trên node bị evict ngay? Service còn có thể gửi request đến 2 Pod trên `worker-a` hay không?
2. Khi chạy `kubectl drain worker-a --ignore-daemonsets`, có thể evict cả 2 Pod `api` cùng lúc khi chưa có Pod nào thay thế Ready không? Vì sao?
3. Drain hoàn tất thì DaemonSet Pod có nhất thiết bị xóa không?
4. Sau khi bảo trì và `uncordon worker-a`, 2 Pod `api` có tự quay lại node không?

**Đáp án định hướng:** (1) Không Pod nào bị evict chỉ vì cordon; nếu Ready, Pod cũ vẫn có thể nhận traffic. (2) Với `minAvailable: 3`, thường chỉ cho phép một eviction khi cả 4 Ready; cần chờ Pod thay thế Ready trước khi cho phép thêm lần nữa. (3) DaemonSet Pod có thể còn, vì `--ignore-daemonsets` bỏ qua nó. (4) Không có cơ chế tự đưa Pod cũ trở về; node chỉ được mở khả năng lập lịch lại.

### Bài 2: Drain bị chặn vì thiếu node phù hợp

Một StatefulSet cần 3 replica, mỗi Pod dùng PVC có ràng buộc zone. Node `worker-a` thuộc zone `z1` sắp bảo trì; chỉ có các node còn lại ở zone `z2`. Sau một lần eviction, Pod thay thế Pending, Event báo không tìm thấy node phù hợp với volume node affinity; PDB yêu cầu `minAvailable: 2`.

Hãy cho biết:

- Nguyên nhân gốc nằm ở PDB hay ở yêu cầu scheduling/storage?
- Vì sao giảm PDB từ 2 xuống 1 có thể khiến dịch vụ rơi dưới ngưỡng cần thiết?
- Trước khi drain tiếp, cần thêm node trong zone phù hợp, di chuyển dữ liệu/volume theo khả năng storage hay thay đổi kế hoạch bảo trì?

**Đáp án định hướng:** PDB đang ngăn thêm gián đoạn khi replica thay thế chưa khỏe; nguyên nhân phục hồi chậm là placement của volume và capacity. Cần giải quyết khả năng lên lịch/attach volume, kiểm tra quorum và khả năng phục hồi trước khi hạ ngưỡng. Một lệnh uncordon lên node chưa bảo trì xong không phải giải pháp an toàn.

### Bài 3: Đọc sự cố từ trạng thái

Bạn thấy:

```text
NAME       STATUS                     ROLES    AGE
worker-a   Ready,SchedulingDisabled   <none>   18d
worker-b   Ready                      <none>   18d
```

Trên `worker-a` vẫn còn DaemonSet Pod và một Pod không có controller. Đồng thời một ReplicaSet có Pod Pending vì thiếu CPU.

**Câu hỏi:** Có thể kết luận drain đã thành công hay không? Cần đọc gì trước khi uncordon?

**Đáp án định hướng:** Không thể kết luận chỉ từ `SchedulingDisabled`. Cần xem lịch sử drain, Pod còn lại và chủ sở hữu, kết quả Eviction API, PDB, Pod Pending Events, năng lực node và tình trạng bảo trì. `SchedulingDisabled` có thể do cordon đơn lẻ hoặc drain chưa hoàn tất. Chỉ uncordon khi hạ tầng và kế hoạch vận hành cho phép.

## 13. Checklist thao tác tại hiện trường

- [ ] Xác nhận đúng tên node, lý do bảo trì, thời gian và người chịu trách nhiệm.
- [ ] Phân biệt Node `Ready/NotReady` với `spec.unschedulable` và `SchedulingDisabled`.
- [ ] Liệt kê Pod trên node, controller sở hữu và dữ liệu/phụ thuộc quan trọng.
- [ ] Xác minh PDB, replica Ready, capacity của node còn lại, taint/affinity/topology và volume.
- [ ] Dùng `cordon` để ngăn scheduling mới trước thao tác cần ổn định node.
- [ ] Dùng `drain` khi thực sự cần sơ tán workload; hiểu tác động của Eviction API, DaemonSet, Pod không controller, `emptyDir`.
- [ ] Nếu drain lỗi hoặc timeout, kiểm tra Pod đã bị evict và phần còn lại; không giả định rollback.
- [ ] Chỉ bắt đầu bảo trì hạ tầng khi mức độ sơ tán và khả dụng đáp ứng yêu cầu.
- [ ] Chỉ `uncordon` khi node đã sửa xong, Ready và không còn nguyên nhân cách ly.
- [ ] Kiểm chứng Pod Ready, EndpointSlice/Service, PDB, request thật, độ trễ và tỷ lệ lỗi sau bảo trì.

**Ghi nhớ:** `cordon` là **khóa cửa nhận Pod mới**, `drain` là **sơ tán Pod đang có bằng các quy tắc an toàn**, và `uncordon` là **mở lại khả năng nhận Pod mới**. Hiểu đúng ba thao tác này giúp bảo trì node mà vẫn tôn trọng trạng thái mong muốn, PDB, scheduling và giới hạn phục hồi thực tế của workload.
