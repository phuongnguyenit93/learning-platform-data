# Cách chọn node bằng label, affinity và toleration

> **Chương: DaemonSet.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: hiểu cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm ở đây là xác định **node nào đủ điều kiện chạy Pod của DaemonSet** bằng nhãn node, `nodeSelector`, `nodeAffinity` và `tolerations`.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao DaemonSet duy trì Pod **theo node đủ điều kiện**, chứ không khai báo số replica cố định như Deployment.
2. Sử dụng nhãn node và `nodeSelector` để lựa chọn tập node chạy DaemonSet.
3. Viết `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` với `matchExpressions`, phân biệt điều kiện **bắt buộc** và **ưu tiên**.
4. Phân biệt **taint trên node** với **toleration trên Pod**; hiểu tác động của `NoSchedule`, `PreferNoSchedule` và `NoExecute`.
5. Phân tích cách Kubernetes kết hợp nodeSelector, node affinity, taint/toleration và những ràng buộc khác khi đặt Pod.
6. Tạo DaemonSet thực hành an toàn, kiểm tra `DESIRED/CURRENT/READY` và chẩn đoán các node không có Pod như mong đợi.

## 1. DaemonSet chọn node theo cách nào?

**DaemonSet** là Kubernetes controller bảo đảm rằng **mỗi node đủ điều kiện** có một Pod tương ứng với DaemonSet, tùy trạng thái điều phối thực tế. Ví dụ, một agent thu thập log có thể cần chạy trên mọi worker node Linux, còn agent GPU chỉ cần chạy trên những node có phần cứng GPU.

Khác Deployment:

| Đặc điểm | Deployment | DaemonSet |
|---|---|---|
| Mục tiêu số lượng | Thông thường dựa trên `spec.replicas` hoặc HPA. | Tính từ **tập node đủ điều kiện**, không dùng `spec.replicas`. |
| Phân bố Pod | Scheduler có thể đặt nhiều replica trên một node. | Controller hướng đến **một Pod của DaemonSet trên mỗi node phù hợp**. |
| Node mới xuất hiện | Không mặc nhiên tạo thêm replica. | DaemonSet xét node mới và tạo Pod nếu node đủ điều kiện. |
| Node bị loại khỏi phạm vi | Replica Deployment có thể được schedule ở node khác. | DaemonSet đối soát và loại bỏ Pod không còn phù hợp theo quy tắc controller. |
| Ví dụ | API web, worker xử lý hàng đợi. | Log collector, node exporter, CNI/CSI node agent. |

**“Mọi node” không có nghĩa tất cả node trong cluster vô điều kiện.** DaemonSet kiểm tra nhãn, affinity và các ràng buộc tương ứng để xác định tập node thích hợp. Taint/toleration, khả năng chạy trên node, yêu cầu tài nguyên và các cơ chế admission/scheduling cũng ảnh hưởng Pod có thể chạy thật hay không.

```mermaid
flowchart TD
    DS["DaemonSet: agent của từng node"] --> N["Liệt kê node trong cluster"]
    N --> L{"Node thỏa nodeSelector và required affinity?"}
    L -->|Không| X["Không tạo Pod cho node đó"]
    L -->|Có| T{"Các taint có được dung thứ?"}
    T -->|Không| X2["Node chưa phù hợp cho Pod theo các ràng buộc đó"]
    T -->|Có| E["Node nằm trong tập đủ điều kiện"]
    E --> S["Controller tạo Pod nhắm node cụ thể"]
    S --> K["Scheduler / kubelet / runtime xử lý"]
    K --> R{"Pod chạy và Ready?"}
    R -->|Có| OK["Một Pod DaemonSet sẵn sàng trên node"]
    R -->|Không| P["Kiểm tra capacity, image, policy, probes và events"]
```

Sơ đồ diễn đạt luồng logic tổng quát; cơ chế thực tế có nhiều vòng đối soát và có thể bất đồng bộ. **Một node đủ điều kiện không bảo đảm Pod trên node đó đã Ready.**

## 2. Hiểu đúng ba thành phần: label, affinity và toleration

Trước khi viết YAML, phân biệt **thuộc tính node**, **mong muốn Pod** và **rào cản của node**:

| Cơ chế | Đặt ở đâu? | Câu hỏi nó giải quyết | Bắt buộc/ưu tiên |
|---|---|---|---|
| **Node label** | `Node.metadata.labels` | Node thuộc nhóm nào? Hệ điều hành, pool, vùng, vai trò? | Nhãn tự nó không cho phép hay cấm Pod. |
| **nodeSelector** | `PodSpec.nodeSelector` | Pod chỉ chạy trên node có **đúng những nhãn** này? | Bộ lọc **bắt buộc**; các cặp key/value nối bằng AND. |
| **Required node affinity** | `PodSpec.affinity.nodeAffinity` | Chọn node qua điều kiện nhãn/field phức tạp hơn? | Bộ lọc **bắt buộc**. |
| **nodeAffinity.preferred...`** | `PodSpec.affinity.nodeAffinity` | Ưu tiên node nào nếu có lựa chọn? | Ràng buộc **mềm** ở bước scoring. |
| **Node taint** | `Node.spec.taints` | Node yêu cầu Pod phải chấp nhận một điều kiện để được đặt/ở lại? | Tùy effect của taint. |
| **Pod toleration** | `PodSpec.tolerations` | Pod có chấp nhận taint tương ứng không? | **Cho phép vượt rào cản taint**, không chủ động kéo Pod tới node đó. |

Một câu ngắn dễ nhớ:

> **Label/affinity nói “Tôi muốn node nào”; taint/toleration nói “Node này cho phép Pod nào”.**

Các lớp kiểm tra có quan hệ **đồng thời**, không thay thế nhau. Một Pod có toleration cho node GPU vẫn không có lý do tự chọn node GPU nếu thiếu nodeSelector/required nodeAffinity; ngược lại, Pod chọn node GPU qua label vẫn có thể không chạy ở đó nếu node đang có taint mà Pod không dung thứ.

## 3. Node label và cách chọn bằng `nodeSelector`

### 3.1 Quan sát nhãn node trước khi chọn

Kubernetes thường gắn một số nhãn node như:

- `kubernetes.io/os=linux` hoặc `kubernetes.io/os=windows`;
- `kubernetes.io/arch=amd64`, `arm64`...;
- `topology.kubernetes.io/zone` và `topology.kubernetes.io/region` khi môi trường cung cấp;
- các nhãn do nền tảng/nhóm quản trị định nghĩa, ví dụ `lab.example.com/pool=telemetry`.

Các nhãn cụ thể **khác nhau theo cluster và nhà cung cấp**. Đừng dựa vào tên node hoặc giả định mọi node đều có nhãn zone.

```bash
# Chỉ đọc, kiểm tra context trước:
kubectl config current-context
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,lab.example.com/pool -o wide
kubectl describe node <ten-node>
```

Ví dụ ở một cluster lab đã được thiết lập nhãn:

```text
NAME           OS      POOL
lab-worker-a   linux   telemetry
lab-worker-b   linux   telemetry
lab-worker-c   linux   frontend
lab-worker-d   windows telemetry
```

`POOL` trong bảng là **cột minh họa cho nhãn** `lab.example.com/pool`, không phải một field chuẩn tên `POOL`.

### 3.2 Bộ chọn đơn giản bằng nodeSelector

Đặt trong `spec.template.spec` của DaemonSet:

```yaml
nodeSelector:
  lab.example.com/pool: telemetry
```

Bộ chọn này yêu cầu node có nhãn **đúng** `lab.example.com/pool=telemetry`. Nếu khai báo thêm:

```yaml
nodeSelector:
  lab.example.com/pool: telemetry
  kubernetes.io/os: linux
```

thì node phải khớp **cả hai** điều kiện. Không dùng `nodeSelector` để viết “telemetry **hoặc** observability” trên cùng một key; nó chỉ hỗ trợ cặp key/value chính xác. Với danh sách giá trị hoặc logic phức tạp hơn, dùng `nodeAffinity`.

**Lưu ý về scope:** node label có phạm vi **toàn cluster**, còn DaemonSet là đối tượng **namespaced**. Namespace của DaemonSet không biến nhãn node thành nhãn của namespace và không tự giới hạn Pod ở một pool node. Mỗi Deployment/DaemonSet cũng cần selector riêng để chọn Pod, khác với nodeSelector chọn **Node**.

### 3.3 Gắn nhãn node trên môi trường lab

Lệnh sau **thay đổi metadata node trên cluster**, đòi hỏi quyền tương ứng. Chỉ chạy trên node lab do bạn quản trị, sau khi xác nhận nhãn chưa bị hệ thống hoặc nhóm khác sử dụng:

```bash
kubectl label node <lab-node-a> lab.example.com/pool=telemetry
kubectl label node <lab-node-b> lab.example.com/pool=telemetry
kubectl get nodes -l lab.example.com/pool=telemetry
```

Không dùng `--overwrite` tùy tiện: đổi nhãn đang được scheduler, autoscaler hoặc các workload khác sử dụng có thể làm thay đổi vị trí chạy ứng dụng. Tương tự, việc xóa label trên node không nên dùng như một “nút tắt an toàn” nếu chưa biết các DaemonSet/Deployment đang phụ thuộc nó.

### 3.4 Nhãn phục vụ bảo mật cần nguồn đáng tin

Không coi mọi nhãn node đều là một khẳng định tin cậy về tính tuân thủ. Trong một số cấu hình, kubelet/node có thể sửa các nhãn mà nó được phép quản lý. Nếu node isolation dựa vào nhãn, nền tảng cần xem **Node authorizer**, **NodeRestriction admission** và cách dùng nhãn có prefix được bảo vệ; đồng thời kiểm soát ai được gắn nhãn/taint. Nhãn `lab.example.com/pool` trong bài chỉ là **metadata phục vụ bài lab**, không phải nhãn chứng minh tuân thủ hoặc biên giới bảo mật.

## 4. Node affinity: điều kiện phức tạp và mức độ ưu tiên

Node affinity thuộc cấu hình `affinity.nodeAffinity` của Pod template. Nó mạnh hơn nodeSelector về cách viết tập nhãn, nhưng vẫn chỉ là **một trong các điều kiện scheduling**.

### 4.1 Required node affinity: điều kiện bắt buộc

Ví dụ chỉ chọn **node Linux** thuộc pool telemetry:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values:
                - linux
            - key: lab.example.com/pool
              operator: In
              values:
                - telemetry
```

Trong **một** `nodeSelectorTerm`, các `matchExpressions` được nối bằng **AND**. Nếu có **nhiều** `nodeSelectorTerms`, các term nối bằng **OR**. Vì vậy có thể viết “Linux ở pool telemetry **hoặc** Linux ở pool audit” như sau:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: [telemetry]
        - key: kubernetes.io/os
          operator: In
          values: [linux]
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: [audit]
        - key: kubernetes.io/os
          operator: In
          values: [linux]
```

Thực tế có thể gộp hai pool bằng `In: [telemetry, audit]`. Ví dụ hai term nhằm minh họa quy tắc OR. Nếu cấu hình **cả `nodeSelector` lẫn required nodeAffinity**, node phải đồng thời thỏa **nodeSelector AND required affinity**.

Các toán tử phổ biến của `matchExpressions`:

| Toán tử | Ý nghĩa |
|---|---|
| `In` | Key tồn tại và value thuộc danh sách. |
| `NotIn` | Key không tồn tại **hoặc** value không thuộc danh sách. |
| `Exists` | Key tồn tại; không cần `values`. |
| `DoesNotExist` | Key không tồn tại; không cần `values`. |
| `Gt`, `Lt` | So sánh giá trị nhãn được diễn giải là số nguyên; cần chú ý dữ liệu nhãn hợp lệ. |

**Đặt sai quy tắc AND/OR** có thể khiến DaemonSet chọn nhiều node không mong muốn hoặc không chọn node nào. Chỉ định `nodeSelectorTerms: []` rỗng trong required affinity không phải cách viết “chọn mọi node”; nó có thể tạo điều kiện **không khớp node nào**.

### 4.2 Preferred node affinity: chỉ là ưu tiên

Ví dụ cú pháp ưu tiên node có nhãn `lab.example.com/hardware=fast`:

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: lab.example.com/hardware
              operator: In
              values: [fast]
```

Trọng số `weight` có giá trị từ `1` đến `100`. Scheduler có thể sử dụng ưu tiên khi **chấm điểm những node còn phù hợp**. Tuy nhiên, với DaemonSet, controller đã chọn **từng node đủ điều kiện** để tạo Pod; do đó preferred affinity **không phải công cụ chuẩn để giảm số node mà DaemonSet chạy**. Nếu chỉ muốn DaemonSet trên một nhóm node cụ thể, hãy dùng `nodeSelector` hoặc `requiredDuringSchedulingIgnoredDuringExecution`.

Đặc biệt, đừng suy rằng “ưu tiên zone A” sẽ làm DaemonSet chỉ chạy trên zone A. Nó vẫn hướng tới một Pod trên **mỗi node đủ điều kiện** nếu không có bộ lọc bắt buộc khác.

### 4.3 Ý nghĩa của `IgnoredDuringExecution`

`requiredDuringSchedulingIgnoredDuringExecution` nghĩa là điều kiện được dùng lúc xác định/schedule Pod; riêng scheduler không lập tức đuổi một Pod đang chạy chỉ vì nhãn node thay đổi sau đó. Tuy nhiên **DaemonSet controller vẫn liên tục đối soát tập node đủ điều kiện** và có thể xóa/điều chỉnh Pod khi node không còn đáp ứng selector/affinity của DaemonSet.

Vì vậy không hứa rằng Pod sẽ tiếp tục tồn tại mãi trên node có nhãn mới. Khi đổi nhãn node, phải quan sát cả **DaemonSet desiredNumberScheduled, numberMisscheduled, Pod lifecycle** và sự thay đổi thực tế.

## 5. Taint và toleration: node chủ động hạn chế workload

Một **taint** thuộc `Node.spec.taints`, biểu thị điều kiện mà Pod phải chấp nhận. Ví dụ:

```text
lab.example.com/reserved=telemetry:NoSchedule
```

Cấu trúc là **`key=value:effect`**. Node có taint này không muốn nhận Pod mới **không có toleration tương ứng**; nó không tự thu hút những Pod có toleration.

### 5.1 Ba effect chính

| Effect | Với Pod không dung thứ taint | Ý nghĩa vận hành |
|---|---|---|
| `NoSchedule` | Scheduler không đặt Pod mới vào node. | Bảo vệ node dành cho nhóm workload nhất định. |
| `PreferNoSchedule` | Scheduler **cố gắng tránh** node, không phải lệnh cấm tuyệt đối. | Ưu tiên mềm, khi thiếu node phù hợp vẫn có thể chọn node này. |
| `NoExecute` | Không nên đặt Pod không dung thứ vào node và có thể **evict** Pod đang chạy nếu không dung thứ. | Tác động cả lịch placement lẫn Pod hiện hữu. |

Không đánh đồng `NoSchedule` với firewall hoặc quyền truy cập vào node. Taint là cơ chế scheduling/eviction, **không phải kiểm soát mạng, RBAC hoặc ranh giới an ninh độc lập**.

### 5.2 Toleration tương ứng đặt ở Pod template

```yaml
tolerations:
  - key: lab.example.com/reserved
    operator: Equal
    value: telemetry
    effect: NoSchedule
```

Toleration này cho phép Pod chấp nhận taint `lab.example.com/reserved=telemetry:NoSchedule`. Nó **không** buộc Pod chạy trên node bị taint. Nếu muốn chỉ chạy trên các node dành cho telemetry, phải bổ sung **nhãn + nodeSelector/required affinity** như phần trước.

Một kiểu khác là `operator: Exists`:

```yaml
tolerations:
  - key: lab.example.com/reserved
    operator: Exists
    effect: NoSchedule
```

Kiểu này dung thứ mọi **giá trị** của cùng key/effect, nên phạm vi rộng hơn `Equal`. Với `operator: Exists` và **không có key**, toleration có thể khớp mọi key trong phạm vi effect được chọn; đây là cấu hình rất rộng. Không sao chép `operator: Exists` một cách vô điều kiện chỉ để Pod chạy được.

Nếu bỏ `effect` trong toleration, nó có thể khớp **mọi effect** của taint có key/value tương ứng. Với `NoExecute`, có thể dùng `tolerationSeconds` để giới hạn thời gian Pod được ở lại sau khi taint xuất hiện; nếu dung thứ `NoExecute` mà không đặt giới hạn thời gian thì thường được dung thứ **không thời hạn** đối với taint khớp.

### 5.3 DaemonSet đã được thêm những toleration nào?

Pod do DaemonSet tạo có các **toleration tự động** giúp các agent chạy ở các tình huống trạng thái node đặc biệt. Trong các phiên bản Kubernetes hiện đại, những toleration thường gặp gồm:

| Taint của node | Effect | Hành vi thường gặp của DaemonSet Pod |
|---|---|---|
| `node.kubernetes.io/not-ready` | `NoExecute` | Tự động dung thứ **không giới hạn thời gian**. |
| `node.kubernetes.io/unreachable` | `NoExecute` | Tự động dung thứ **không giới hạn thời gian**. |
| `node.kubernetes.io/disk-pressure` | `NoSchedule` | Được tự động dung thứ. |
| `node.kubernetes.io/memory-pressure` | `NoSchedule` | Được tự động dung thứ. |
| `node.kubernetes.io/pid-pressure` | `NoSchedule` | Được tự động dung thứ. |
| `node.kubernetes.io/unschedulable` | `NoSchedule` | Được tự động dung thứ. |
| `node.kubernetes.io/network-unavailable` | `NoSchedule` | Được tự động dung thứ **khi DaemonSet Pod dùng `hostNetwork: true`**. |

Các toleration này tồn tại vì nhiều DaemonSet mang tính hạ tầng như log/network agent. **Không** có nghĩa Pod chắc chắn sẽ chạy khỏe khi node bị pressure, bị unreachable hay thiếu tài nguyên. DaemonSet cũng không mặc nhiên dung thứ **mọi taint do tổ chức tự tạo**.

Ví dụ node control plane thường có taint `node-role.kubernetes.io/control-plane:NoSchedule` (cluster cũ có thể dùng `node-role.kubernetes.io/master:NoSchedule`). Nếu muốn DaemonSet chạy trên control plane, cần **đánh giá có thực sự cần** và xác định toleration/phân quyền phù hợp; không mặc nhiên thêm toleration rộng cho mọi control-plane taint. Nhiều cluster managed không cho phép hoặc không hiển thị control plane như worker node thông thường.

### 5.4 Tại sao toleration chưa đủ?

Xét node có:

```text
Labels: lab.example.com/pool=frontend, kubernetes.io/os=linux
Taint:  lab.example.com/reserved=telemetry:NoSchedule
```

Pod có toleration `lab.example.com/reserved=telemetry:NoSchedule` nhưng `nodeSelector` yêu cầu `lab.example.com/pool=telemetry` thì **vẫn không đủ điều kiện** chạy trên node này. Toleration chỉ giải quyết **một rào cản taint**, không hủy bộ lọc nhãn.

Ngoài ra, nếu một node có **nhiều taint**, mọi taint gây cản trở phải được dung thứ tương ứng theo effect, hoặc Pod vẫn có thể bị chặn/evict. Toleration của một key không “cấp vé” cho mọi taint khác.

## 6. Tổng hợp logic chọn node với ví dụ cụ thể

Giả sử DaemonSet được khai báo:

- `nodeSelector: lab.example.com/pool=telemetry`;
- required node affinity: `kubernetes.io/os In [linux]`;
- toleration: `lab.example.com/reserved=telemetry:NoSchedule`.

Đối chiếu các node:

| Node | Labels | Taints liên quan | Kết luận |
|---|---|---|---|
| `lab-a` | `pool=telemetry`, `os=linux` | Không có. | **Phù hợp**, nếu các điều kiện scheduling khác cho phép. |
| `lab-b` | `pool=telemetry`, `os=linux` | `reserved=telemetry:NoSchedule` | **Phù hợp**, nhờ toleration tương ứng. |
| `lab-c` | `pool=frontend`, `os=linux` | Không có. | **Không phù hợp**, sai `nodeSelector`. |
| `lab-d` | `pool=telemetry`, `os=windows` | Không có. | **Không phù hợp**, sai required node affinity. |
| `lab-e` | `pool=telemetry`, `os=linux` | `lab.example.com/special=finance:NoSchedule` | **Không phù hợp**, thiếu toleration cho taint riêng. |

Trong bảng, `pool` viết tắt `lab.example.com/pool`; `os` viết tắt `kubernetes.io/os`; `reserved` viết tắt `lab.example.com/reserved`. Đây là **dữ liệu minh họa**, không phải kết quả đọc cluster thật.

Phân tích thêm:

1. Nếu thêm Pod vào một namespace khác nhưng giữ DaemonSet cùng selector/affinity, **namespace không thay đổi điều kiện node**.
2. Nếu một node mới `lab-f` xuất hiện với nhãn Linux và telemetry, DaemonSet có thể tạo Pod cho nó **không cần tăng replica thủ công**.
3. Nếu `lab-a` mất nhãn pool, DaemonSet có thể điều chỉnh/xóa Pod không còn đúng tập node; đừng dựa vào `IgnoredDuringExecution` để bỏ qua DaemonSet reconciliation.
4. Nếu `lab-b` bị thiếu tài nguyên, Pod vẫn có thể `Pending` hoặc `NotReady` dù tập điều kiện nhãn/taint đã thỏa.
5. Nếu `lab-b` có thêm taint không được dung thứ với effect `NoSchedule`, việc scheduling Pod mới lên node này có thể bị chặn.

## 7. Ví dụ manifest DaemonSet hoàn chỉnh, không đặc quyền

Ví dụ minh họa một agent in log nhẹ trên các node Linux được dán nhãn `lab.example.com/pool=telemetry`. Nó **không** đọc log host, không mount `hostPath`, không dùng `hostNetwork` và không chạy privileged; do đó thích hợp hơn cho bài lab về scheduling thay vì sao chép một agent hệ thống nhạy cảm.

Lưu tệp `node-observer.yaml` sau, thay namespace/nhãn theo lab nếu cần:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-observer
  namespace: telemetry-lab
  labels:
    app.kubernetes.io/name: node-observer
spec:
  selector:
    matchLabels:
      app: node-observer
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: node-observer
        app.kubernetes.io/name: node-observer
    spec:
      nodeSelector:
        lab.example.com/pool: telemetry
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - linux
      tolerations:
        - key: lab.example.com/reserved
          operator: Equal
          value: telemetry
          effect: NoSchedule
      containers:
        - name: observer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "node-observer heartbeat"
                sleep 30
              done
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
```

### 7.1 Đọc từng khối trong manifest

| Khối | Tác dụng |
|---|---|
| `spec.selector.matchLabels.app: node-observer` | Chọn **Pod** do DaemonSet quản lý; phải khớp `spec.template.metadata.labels`. |
| `spec.template.spec.nodeSelector` | Giới hạn node ở pool telemetry. |
| `requiredDuringSchedulingIgnoredDuringExecution` | Chỉ chọn node có nhãn OS Linux. |
| `tolerations` | Cho phép Pod qua taint riêng `reserved=telemetry:NoSchedule` nếu node có taint đó. |
| `updateStrategy: RollingUpdate` | Điều khiển cập nhật DaemonSet Pod khi **Pod template** thay đổi, không phải bộ lọc node. |
| `resources.requests` | Nêu ngân sách CPU/memory để scheduler đánh giá khả năng đặt Pod. |
| `securityContext` | Hạn chế đặc quyền trong container demo; không thay thế policy toàn cluster. |

**Chú ý:** Image `busybox:1.36` là lựa chọn minh họa; phiên bản image, mirror/registry, kiến trúc CPU, Pod Security Admission, chính sách signature và runtime support cần được xác minh trong môi trường thật. Pod có thể không chạy nếu registry bị chặn, image không tương thích architecture hoặc policy cluster yêu cầu khác. Trong production nên pin image digest và áp dụng policy bảo mật đã được tổ chức chuẩn hóa.

Không có trường `spec.replicas` trong DaemonSet. Nếu chỉ **hai node** phù hợp, controller hướng đến hai Pod; nếu có **năm node** phù hợp, nó hướng đến năm Pod.

### 7.2 Những trường hợp không dùng ngay manifest này

Agent CNI, CSI hoặc thu thập log host thực tế đôi khi cần mount hostPath, namespace mạng host, service account đặc quyền hoặc quyền kernel. **Không** tự thêm `privileged: true`, `hostPID` hay `hostPath: /` chỉ để pod chạy khi gặp lỗi scheduling. Mỗi quyền phải được đánh giá theo use case, security policy và tài liệu của agent.

Manifest demo không có Service vì mục tiêu chỉ là quan sát Pod trên các node. Nếu agent cung cấp endpoint scrape, cần thiết kế cách khám phá từng Pod/node, Service, NetworkPolicy và phân quyền phù hợp; DaemonSet không tự cung cấp ClusterIP.

## 8. Thực hành trên cluster lab

> Các lệnh `create`, `label`, `taint`, `apply` và `delete` **ghi thay đổi lên cluster**. Chỉ chạy trong lab với node chuyên dùng, đúng quyền và được phép tác động. Đặc biệt, gắn taint lên node đang chứa workload khác có thể ảnh hưởng khả năng schedule Pod mới.

### Bước 1 — Kiểm tra context và tình trạng node (chỉ đọc)

```bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,lab.example.com/pool -o wide
kubectl get namespaces
kubectl get namespace telemetry-lab
```

Nếu namespace chưa có và được phép tạo trên lab:

```bash
kubectl create namespace telemetry-lab
```

Nếu không có quyền tạo namespace, sử dụng namespace lab đã được cấp và sửa `metadata.namespace` của DaemonSet tương ứng. DaemonSet là đối tượng **namespaced**, còn Node là đối tượng cấp cluster.

### Bước 2 — Gắn nhãn hai node Linux dành cho lab

Kiểm tra `kubectl describe node <lab-node-a>` và `<lab-node-b>` trước. Thay placeholder bằng **tên node lab thật**, không sửa node đang phục vụ workload production:

```bash
kubectl label node <lab-node-a> lab.example.com/pool=telemetry
kubectl label node <lab-node-b> lab.example.com/pool=telemetry

kubectl get nodes -l lab.example.com/pool=telemetry -o wide
```

Nếu node đã có nhãn này, không cần ghi lại. Nếu label cùng key có giá trị khác, không dùng `--overwrite` khi chưa hiểu ảnh hưởng. Nếu thiếu quyền `update nodes`, hãy yêu cầu quản trị viên thiết lập nhãn hoặc dùng node/pool lab có nhãn sẵn.

### Bước 3 — Thử taint riêng trên một node (tùy chọn)

Chỉ khi `<lab-node-b>` **không có** taint trùng key do hệ thống khác quản lý và là node dành riêng cho bài thực hành:

```bash
kubectl taint node <lab-node-b> lab.example.com/reserved=telemetry:NoSchedule
kubectl describe node <lab-node-b>
```

Taint này sẽ **chặn Pod mới thiếu toleration** tương ứng lên node B. Pod của ví dụ có toleration `Equal` cho chính key/value/effect đó nên về mặt taint riêng này nó được phép đặt vào node; nó vẫn phải thỏa nodeSelector, affinity, tài nguyên và các điều kiện khác.

Nếu không được phép taint node, **bỏ bước này**. Bạn vẫn có thể học nodeSelector/affinity với manifest. Không thử `NoExecute` trên node chia sẻ để quan sát eviction vì có thể ảnh hưởng Pod hiện hữu.

### Bước 4 — Kiểm tra manifest trước khi triển khai

Lưu file `node-observer.yaml` từ phần 7, sau đó kiểm tra:

```bash
kubectl explain daemonset.spec.template.spec.nodeSelector
kubectl explain daemonset.spec.template.spec.affinity.nodeAffinity
kubectl explain daemonset.spec.template.spec.tolerations

kubectl apply --dry-run=client -f node-observer.yaml -o yaml
kubectl apply --dry-run=server -f node-observer.yaml
kubectl diff -f node-observer.yaml
```

Server-side dry-run cần namespace tồn tại, kết nối tới API server, RBAC và webhook tương thích. `kubectl diff` có thể trả exit code `1` do **khác biệt dự kiến**, không nhất thiết là lỗi. Dry-run thành công không chứng minh node có tài nguyên đủ hoặc Pod sẽ Ready.

### Bước 5 — Triển khai và quan sát Pod theo node

```bash
# Lệnh ghi; chỉ chạy khi đã xác nhận đúng cluster lab.
kubectl apply -f node-observer.yaml

# Các lệnh quan sát:
kubectl get daemonsets -n telemetry-lab
kubectl describe daemonset node-observer -n telemetry-lab
kubectl get pods -n telemetry-lab -l app=node-observer -o wide
kubectl rollout status daemonset/node-observer -n telemetry-lab --timeout=120s
kubectl get events -n telemetry-lab --sort-by=.metadata.creationTimestamp
```

Các cột thường dùng của `kubectl get ds`:

| Trường | Ý nghĩa |
|---|---|
| `DESIRED` / `status.desiredNumberScheduled` | Số node controller đánh giá nên chạy DaemonSet Pod. |
| `CURRENT` / `status.currentNumberScheduled` | Số node hiện có ít nhất một Pod của DaemonSet theo trạng thái controller. |
| `READY` / `status.numberReady` | Số node có Pod DaemonSet Ready theo controller. |
| `UP-TO-DATE` / `status.updatedNumberScheduled` | Số node có Pod đúng revision/template cập nhật. |
| `AVAILABLE` / `status.numberAvailable` | Số node có Pod đủ điều kiện Available; có thể khác Ready do thời gian và rollout. |
| `MISSCHEDULED` / `status.numberMisscheduled` | Pod được đặt trên những node mà DaemonSet hiện đánh giá không nên có. |

Các số này **không phải** các chỉ số giống `DESIRED/CURRENT/READY` của Deployment/ReplicaSet dù tên cột gần nhau: DaemonSet đếm **node đủ điều kiện và node có Pod**, không chỉ số bản sao cố định.

Quan sát trường chi tiết:

```bash
kubectl get daemonset node-observer -n telemetry-lab -o yaml
kubectl get pods -n telemetry-lab -l app=node-observer -o wide
```

Nếu `DESIRED=2`, `CURRENT=2`, `READY=1`, có thể một Pod đang `Pending`, bị chặn vì image policy hoặc gặp lỗi runtime. Không tăng replica vì DaemonSet **không có** `spec.replicas`.

### Bước 6 — Kiểm tra điều kiện lên Pod thực tế

Chọn một Pod từ danh sách, rồi đọc:

```bash
kubectl get pod -n telemetry-lab <ten-pod> -o yaml
kubectl describe pod -n telemetry-lab <ten-pod>
kubectl logs -n telemetry-lab <ten-pod> -c observer
```

**Chi tiết triển khai đáng biết:** Với cách triển khai DaemonSet hiện đại, DaemonSet controller xác định node phù hợp, rồi **thay node affinity gốc trên Pod được tạo** bằng điều kiện nhắm **tên node cụ thể** (ví dụ `metadata.name` qua `matchFields`) để scheduler đặt Pod đúng node. Vì vậy khi xem `Pod.spec.affinity.nodeAffinity` thực tế, bạn có thể thấy khác với `DaemonSet.spec.template.spec.affinity.nodeAffinity`. Đây là hành vi dự kiến của DaemonSet controller, **không nhất thiết là ai đó sửa nhầm manifest**.

Hãy kiểm tra cả **DaemonSet template**, **Pod.spec.nodeName**, **Node labels/taints** và **Pod events** thay vì chỉ so sánh một trường affinity.

### Bước 7 — Dọn tài nguyên lab và phục hồi node

Chỉ khi đã xác nhận không còn nhóm khác phụ thuộc DaemonSet/nhãn/taint trong bài thử:

```bash
# Xóa đúng DaemonSet lab, không xóa namespace chia sẻ:
kubectl delete daemonset node-observer -n telemetry-lab

# Nếu chính bạn đã thêm taint ở bước 3, gỡ đúng taint đó:
kubectl taint node <lab-node-b> lab.example.com/reserved:NoSchedule-

# Nếu chính bạn đã thêm nhãn và không workload khác dùng, mới gỡ:
kubectl label node <lab-node-a> lab.example.com/pool-
kubectl label node <lab-node-b> lab.example.com/pool-
```

Không mặc định xóa namespace `telemetry-lab` sau bài thử: namespace có thể chứa workload của người khác. Gỡ taint/label trên node đang vận hành có thể mở rộng khả năng đặt Pod mới và thay đổi tập node được DaemonSet khác chọn; trước khi dọn phải rà soát quyền sở hữu và tác động.

## 9. Chẩn đoán DaemonSet không chạy ở node mong muốn

Đi theo thứ tự: **node labels → required constraints → taints/tolerations → Pod events → runtime/ready**.

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra |
|---|---|---|
| `DESIRED=0` dù cluster có node | Không node nào thỏa `nodeSelector`/required affinity; có thể thêm ràng buộc taint hoặc config. | `kubectl get nodes --show-labels`; `kubectl describe ds`; so chính xác key/value và taints. |
| Pod chỉ chạy ở worker A, không ở worker B | B thiếu nhãn pool, khác OS/architecture hoặc taint chưa được dung thứ. | So `kubectl describe node A/B` với Pod template. |
| Đã có toleration nhưng vẫn không chạy trên node | Toleration không thay nodeSelector/affinity; còn taint khác hoặc thiếu tài nguyên. | Đối chiếu **toàn bộ** điều kiện; đọc Pod events nếu có Pod. |
| `Pod Pending` / `FailedScheduling` | Node không đủ CPU/memory, volume constraints, thiếu toleration hoặc scheduling rule. | `kubectl describe pod` và events; kiểm tra requests/quota/topology. |
| Pod được tạo nhưng `ImagePullBackOff` | Image/registry/credentials/architecture không phù hợp. | Pod events, imagePullSecret, policy và platform node. |
| `CURRENT=DESIRED` nhưng `READY` thấp | Pod tồn tại nhưng container chưa Ready, bị crash hoặc probe lỗi. | Pod status, logs, readiness probe, resource pressure. |
| Thêm node mới nhưng chưa thấy Pod | Chưa có nhãn, controller chưa đối soát, scheduling hoặc admission gặp lỗi. | Node labels/taints, DaemonSet status/events và API/controller health. |
| Pod DaemonSet vẫn có mặt sau khi node đổi nhãn | Có độ trễ reconciliation, `IgnoredDuringExecution` không phải eviction của scheduler. | So node hiện tại với DaemonSet template, quan sát controller và MISSCHEDULED. |
| Pod xuất hiện trên node cordon | DaemonSet thường tự dung thứ taint unschedulable. | Xem các toleration được inject, `Node.spec.unschedulable` và nhu cầu agent hạ tầng. |
| DaemonSet không chạy trên control plane | Node có taint dành cho control plane, selector không phù hợp hoặc provider hạn chế. | Kiểm tra Node labels/taints và chính sách; chỉ thêm toleration khi có lý do. |
| `kubectl get pod -o yaml` có node affinity chỉ tên node | Controller DaemonSet thay affinity gốc trên Pod để nhắm node đã chọn. | So `DaemonSet.spec.template` với `Pod.spec.affinity`; đây có thể là hành vi đúng. |
| Tăng số node làm tăng tải hệ thống | Mỗi node đủ điều kiện có thêm Pod và requests/limits riêng. | Theo dõi capacity, node pressure, memory/CPU per-node và observability agent. |

### 9.1 Quy trình tìm nguyên nhân khi `DESIRED` khác kỳ vọng

1. **Đúng cluster/namespace chưa?** Đọc `kubectl config current-context` và tên DaemonSet.
2. **Đúng node nào cần chạy?** Liệt kê node, nhãn OS/pool, trạng thái Ready, taints.
3. **Có điều kiện bắt buộc nào loại node?** `nodeSelector`, `required nodeAffinity`, giới hạn OS/architecture.
4. **Có taint chưa được dung thứ?** Xem mọi `key/value/effect`; chú ý `NoExecute`, taint control plane và các toleration mặc định của DaemonSet.
5. **Controller đã tạo Pod chưa?** Kiểm tra `DESIRED/CURRENT/MISSCHEDULED`, Pod ownership và events.
6. **Pod đã được scheduler gán node chưa?** Đọc `spec.nodeName`, `FailedScheduling` và requests/capacity.
7. **Pod chạy được và Ready chưa?** Xem pull image, admission, PSP/Pod Security policy áp dụng, init container, readiness/liveness, logs.
8. **Agent có hoạt động đúng chức năng?** Ví dụ log collector phải thực sự đọc và gửi log; `Ready` của Pod chỉ là một tín hiệu, không phải bảo đảm nghiệp vụ end-to-end.

Nếu DaemonSet cần can thiệp vùng hạ tầng, tránh thay đồng loạt toleration/privilege trên production. Xác định nguyên nhân, kiểm thử trên pool nhỏ, đo tác động và triển khai dần.

## 10. Thiết kế vận hành và bảo mật khi dùng node selection

### 10.1 Mỗi node thêm một Pod là một ngân sách tài nguyên

Một DaemonSet log collector dùng `50m CPU` và `100Mi memory` request trên mỗi node. Nếu tập node đủ điều kiện tăng từ 10 lên 100, tổng request tương ứng tăng gấp 10. Nhưng điều đó không có nghĩa CPU/memory thật luôn bằng request, cũng không đảm bảo agent sống khi node bị memory pressure.

Nên khai báo `requests/limits` hợp lý, giám sát DaemonSet Pod theo node, kiểm tra sự tương thích image với architecture và đảm bảo số lượng node phù hợp kế hoạch capacity. Không nên đưa quá nhiều daemon phụ trợ lên các node nhỏ chỉ vì “mọi node đều phải có agent”.

### 10.2 Taint/toleration không thay phân quyền

Dung thứ taint không cấp quyền đọc log hệ thống, mount ổ đĩa host hay truy cập Kubernetes API. Những quyền đó đến từ ServiceAccount/RBAC, securityContext, hostPath, admission policies và quyền hệ điều hành/host. Nếu agent yêu cầu quyền mạnh, cần chính sách tối thiểu, audit, kiểm thử image và giám sát đặc biệt.

### 10.3 Node OS, architecture và phiên bản image

Chọn `kubernetes.io/os=linux` là ràng buộc hợp lý nếu container image và agent chỉ hỗ trợ Linux. Nếu chỉ một số architecture được hỗ trợ, có thể thêm `kubernetes.io/arch In [amd64]` hoặc cung cấp image đa kiến trúc đúng chuẩn. **Không** gắn nhãn giả mạo OS/architecture để ép Pod chạy: điều đó có thể làm runtime không chạy được image và khiến node/agent mất ổn định.

### 10.4 DaemonSet trên control plane hay node đặc biệt

Nhiều DaemonSet hệ thống cần bao phủ nhiều node (network, monitoring), nhưng ứng dụng tùy biến không nên tự động chạy trên control plane. Nếu có node GPU, storage hoặc control plane chuyên dụng, phải phối hợp với đội nền tảng trước khi thêm nhãn/toleration và đánh giá tài nguyên, blast radius, quyền host. Sử dụng **label đủ đặc thù + required affinity + toleration tối thiểu**, không thêm toleration với `operator: Exists` cho mọi taint chỉ vì muốn “chạy ở khắp nơi”.

## 11. Tình huống áp dụng

**Bối cảnh:** Cluster lab có bốn worker node: hai node Linux dành cho telemetry, một node Linux cho frontend và một node Windows phục vụ job khác. Node telemetry thứ hai được taint `lab.example.com/reserved=telemetry:NoSchedule`. Nhóm muốn chạy một log agent trên **đúng hai node Linux telemetry**.

1. Đặt quy ước label node: `lab.example.com/pool=telemetry` cho hai node đích. Node Linux frontend giữ `pool=frontend`, Windows giữ hệ điều hành Windows.
2. Chọn `nodeSelector` để chỉ pool telemetry.
3. Chọn `required nodeAffinity` để bảo đảm `kubernetes.io/os In [linux]`.
4. Thêm toleration **cụ thể** cho taint `reserved=telemetry:NoSchedule`.
5. Giải thích vì sao **chỉ** thêm toleration sẽ không khiến agent chạy đúng hai node.
6. Triển khai trên lab, quan sát `DESIRED` dự kiến bằng hai; nếu `CURRENT=2, READY=1`, xác định bước debug phù hợp.
7. Thêm một node Linux telemetry thứ ba. Dự đoán sự thay đổi số Pod mong muốn, không sửa `spec.replicas`.
8. Sau thử nghiệm, dọn DaemonSet và khôi phục đúng những nhãn/taint do bạn đã tạo; xác minh không ảnh hưởng workload khác.

**Gợi ý kết quả:** Các điều kiện nhãn và required affinity lọc đúng hai node; toleration cho phép Pod chạy trên node thứ hai dù có taint đã chỉ định. `CURRENT=2, READY=1` cho biết Pod trên một node chưa sẵn sàng, cần xem logs/events/probe/resource, không phải cứ thêm toleration. Khi có node Linux telemetry thứ ba phù hợp và đủ tài nguyên, `DESIRED` sẽ tăng tương ứng.

## 12. Câu hỏi tự kiểm tra

1. DaemonSet khác Deployment như thế nào về số lượng Pod mong muốn?
2. `nodeSelector` và `spec.selector.matchLabels` trên DaemonSet khác nhau ra sao?
3. Vì sao một Pod có toleration cho taint GPU không nhất thiết chạy trên node GPU?
4. Điều kiện trong một `nodeSelectorTerm` được kết hợp AND hay OR? Nhiều term kết hợp thế nào?
5. `nodeSelector` và required nodeAffinity có thể dùng đồng thời không? Nếu có, node phải thỏa điều kiện nào?
6. `preferredDuringSchedulingIgnoredDuringExecution` có đảm bảo chỉ chạy DaemonSet trên một pool hay không?
7. Khác biệt giữa `NoSchedule`, `PreferNoSchedule` và `NoExecute`?
8. Nếu DaemonSet Pod thiếu một toleration cho taint `NoSchedule`, chuyện gì có thể xảy ra?
9. Vì sao DaemonSet Pod có thể có các toleration `not-ready/unreachable` dù bạn không khai báo?
10. Tại sao khi xem Pod thực tế có thể thấy node affinity chỉ rõ tên node thay vì affinity gốc trong template DaemonSet?
11. `DESIRED=4, CURRENT=4, READY=2` có chứng minh DaemonSet cần thêm hai Pod hay không?
12. Node được gắn lại label trong lúc Pod chạy: `IgnoredDuringExecution` có đảm bảo DaemonSet không xóa Pod không?
13. Những rủi ro nào xuất hiện khi thêm `tolerations: [{operator: Exists}]` quá rộng cho agent tự phát triển?
14. Khi nào nên thêm điều kiện OS/arch cùng với node pool label?
15. Vì sao phải kiểm tra quyền/giám sát nếu DaemonSet dùng `hostPath` hoặc `hostNetwork`?

**Đáp án ngắn:** (1) DaemonSet hướng đến một Pod trên mỗi node đủ điều kiện, không `spec.replicas`. (2) `nodeSelector` chọn **Node**; `spec.selector` chọn **Pod** của controller. (3) Toleration chỉ cho phép chứ không thu hút. (4) AND trong term, OR giữa các term. (5) Có; node phải thỏa cả hai. (6) Không, chỉ ưu tiên mềm và không xác định tập eligible node. (7) Cấm schedule mới, cố gắng tránh, và có thể evict Pod đang chạy. (8) Pod mới không được đặt vào node bởi taint đó, trừ các cơ chế ngoại lệ được hỗ trợ. (9) DaemonSet tự được bổ sung các toleration hệ thống cho tác vụ node-level. (10) Controller DaemonSet tạo Pod nhắm node cụ thể để scheduler gán. (11) Không; hai Pod chưa Ready cần chẩn đoán. (12) Không, controller vẫn đối soát eligibility. (13) Có thể chạy ngoài pool dự định và tăng blast radius/rủi ro vận hành. (14) Khi image hoặc agent phụ thuộc hệ điều hành/kiến trúc. (15) Quyền host mở rộng phạm vi ảnh hưởng, không tự an toàn chỉ vì dùng DaemonSet.

## Tài liệu tham khảo chính thức

- [Kubernetes: DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — cơ chế chọn node, scheduling, automatic tolerations, cập nhật DaemonSet.
- [Kubernetes: Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — `nodeSelector`, node affinity, required/preferred rules.
- [Kubernetes: Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — các taint effect, toán tử và dung thứ.
- [Kubernetes: Well-Known Labels, Annotations and Taints](https://kubernetes.io/docs/reference/labels-annotations-taints/) — những nhãn/taint thông dụng của node.
- [Kubernetes: Node Isolation/Restriction](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/#node-isolation-restriction) — sử dụng nhãn bảo vệ cho mục tiêu tách workload cần tin cậy.

## Kết luận

**Node label** mô tả node; **nodeSelector** và **required nodeAffinity** xác định **node bắt buộc phải phù hợp**; **toleration** cho phép Pod vượt qua **taint** tương ứng nhưng không chọn node thay cho các bộ lọc nhãn. DaemonSet dựa vào những điều kiện đó để duy trì Pod trên **mỗi node đủ điều kiện**, không dùng một con số replica cố định. Khi số Pod chưa như kỳ vọng, kiểm tra lần lượt labels, affinity, taints/tolerations, DaemonSet status, scheduler events, tài nguyên và readiness. Để vận hành an toàn, hãy giới hạn phạm vi node và quyền host, kiểm tra rủi ro node đặc biệt, dùng cấu hình khai báo có kiểm soát và theo dõi hành vi thực trên cluster.
