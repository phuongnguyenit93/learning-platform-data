# Lọc nút không phù hợp rồi đánh giá các vị trí còn lại

Khi một Pod chưa được gán node, Kubernetes Scheduler phải chọn một node có thể chạy Pod đó. Việc lựa chọn không đơn giản là tìm node còn nhiều CPU hoặc bộ nhớ nhất. Scheduler cần kiểm tra yêu cầu tài nguyên, nhãn node, taint và toleration, quan hệ giữa các Pod, ràng buộc topology, volume cùng nhiều điều kiện khác.

Quá trình lựa chọn có hai bước quan trọng: **lọc (Filter)** để loại các node không đáp ứng điều kiện bắt buộc, sau đó **chấm điểm (Score)** những node còn lại để ưu tiên vị trí phù hợp hơn. Phân biệt hai bước này giúp thiết kế workload có chủ đích và hiểu vì sao Pod có thể ở trạng thái `Pending` dù cluster vẫn còn node.

## Scheduler chọn node như thế nào?

Scheduler theo dõi các Pod chưa có node đích thông qua API server. Khi đến lượt xử lý một Pod, scheduler thu thập thông tin về cluster và các yêu cầu của Pod, xác định tập node khả thi, rồi đánh giá các node đó.

Quy trình khái quát:

1. **Lấy Pod từ hàng đợi:** scheduler chọn Pod đang chờ lập lịch. Priority có thể ảnh hưởng thứ tự Pod được xử lý.
2. **Filter:** kiểm tra từng node theo các điều kiện bắt buộc; node không đạt một điều kiện sẽ bị loại.
3. **Score:** tính điểm cho các node vượt qua Filter theo những tiêu chí ưu tiên.
4. **Chọn node:** scheduler chọn node có điểm tổng hợp cao nhất trong số các node khả thi.
5. **Bind:** scheduler ghi nhận node đích vào Pod thông qua API server. Kubelet trên node đó sau đó tiếp tục chuẩn bị và chạy Pod.

```mermaid
flowchart TD
    A[Pod đang chờ lập lịch] --> B[Đọc yêu cầu Pod và trạng thái cluster]
    B --> C[Filter: kiểm tra điều kiện bắt buộc trên từng node]
    C --> D{Có node khả thi?}
    D -->|Không| E[Pod tiếp tục Pending; ghi sự kiện FailedScheduling]
    D -->|Có| F[Score: chấm điểm các node còn lại]
    F --> G[Chọn node có điểm tổng hợp cao nhất]
    G --> H[Bind Pod vào node qua API server]
    H --> I[Kubelet trên node nhận Pod và thực thi]
    E --> J[Chờ thay đổi hoặc lần thử lập lịch tiếp theo]
    J --> C
```

Filter trả lời câu hỏi “node này có đáp ứng mọi điều kiện bắt buộc không?”. Score trả lời “trong các node đáp ứng điều kiện, node nào phù hợp hơn với các ưu tiên?”. Score không thể cứu một node đã bị loại ở bước Filter. Một node có nhiều tài nguyên trống vẫn không được chọn nếu nó không đáp ứng ràng buộc cứng của Pod.

## Bước Filter: loại node không phù hợp

Filter áp dụng các kiểm tra về tài nguyên và ràng buộc. Một node chỉ được xem là khả thi khi vượt qua tất cả kiểm tra bắt buộc đang áp dụng.

### Tài nguyên còn có thể cấp phát

Scheduler xét lượng tài nguyên mà Pod yêu cầu so với phần `allocatable` còn lại trên node. Các loại tài nguyên thường gặp gồm CPU, memory, ephemeral storage và tài nguyên mở rộng như GPU. Pod cũng có thể có overhead do cấu hình runtime class.

Ví dụ, node có 8 CPU và 16 GiB RAM, nhưng các Pod hiện tại đã yêu cầu tổng cộng 7 CPU và 14 GiB RAM. Một Pod mới yêu cầu 2 CPU và 4 GiB RAM sẽ không vừa, dù mức sử dụng CPU thực tế tại thời điểm đó có thể thấp.

Scheduler chủ yếu dựa trên **requests** được khai báo, không dựa vào mức CPU hoặc memory đang sử dụng tức thời và cũng không lấy `limits` làm lượng tài nguyên đặt trước. Vì vậy, khai báo requests quá thấp có thể khiến scheduler xếp quá nhiều Pod lên node; khai báo quá cao có thể khiến tài nguyên bị giữ chỗ và Pod khó được lập lịch.

```yaml
resources:
  requests:
    cpu: "1500m"
    memory: "2Gi"
  limits:
    cpu: "2"
    memory: "3Gi"
```

Trong ví dụ, scheduler dùng request `1500m` CPU và `2Gi` memory để đánh giá khả năng đặt Pod. Limit quy định giới hạn thực thi ở runtime theo cơ chế tài nguyên của container.

### Node selector và node affinity bắt buộc

Node có thể mang label để mô tả vùng, loại máy, kiến trúc CPU hoặc mục đích sử dụng. Pod có thể yêu cầu node có các label phù hợp.

`nodeSelector` là cách đơn giản để yêu cầu node có đủ các cặp key/value được khai báo:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    workload-tier: general
```

Pod chỉ phù hợp với node có cả hai label trên. Nếu không có node nào thỏa mãn, Pod sẽ không được lập lịch.

`nodeAffinity` cung cấp biểu thức linh hoạt hơn. `requiredDuringSchedulingIgnoredDuringExecution` đặt điều kiện bắt buộc khi lập lịch; `preferredDuringSchedulingIgnoredDuringExecution` mô tả ưu tiên mềm.

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/arch
              operator: In
              values:
                - amd64
            - key: workload-tier
              operator: In
              values:
                - general
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

Trong `nodeSelectorTerms`, các điều kiện trong cùng một term được kết hợp theo AND; nhiều term được kết hợp theo OR. `nodeSelector` và required node affinity nếu cùng được khai báo thì cả hai đều phải thỏa mãn. Trọng số của một preference nằm trong khoảng 1 đến 100 và chỉ ảnh hưởng đến mức ưu tiên, không tạo ra điều kiện bắt buộc.

Tên `IgnoredDuringExecution` nhấn mạnh rằng Kubernetes đánh giá điều kiện này khi lập lịch. Nếu label node thay đổi sau khi Pod đã chạy, riêng loại affinity này không tự động đẩy Pod ra khỏi node.

### Taints và tolerations

Taint được đặt trên node để hạn chế Pod không phù hợp. Pod cần có toleration tương ứng mới có thể vượt qua kiểm tra taint.

Ba effect phổ biến:

| Effect | Tác động |
|---|---|
| `NoSchedule` | Không lập lịch Pod mới nếu Pod không tolerate taint. |
| `PreferNoSchedule` | Cố gắng tránh node nếu có lựa chọn khác; đây là tín hiệu ưu tiên mềm. |
| `NoExecute` | Ngăn Pod không tolerate được lập lịch và có thể khiến Pod đang chạy bị đẩy khỏi node. Toleration có thể giới hạn thời gian chịu đựng bằng `tolerationSeconds`. |

Ví dụ, node dành cho workload batch có taint `dedicated=batch:NoSchedule`. Pod batch có thể khai báo:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: batch
      effect: NoSchedule
```

Toleration chỉ cho phép Pod đặt lên node mang taint tương ứng. Nó không buộc scheduler phải chọn node đó. Nếu muốn Pod chỉ chạy trên node batch, cần kết hợp toleration với node selector hoặc node affinity để mô tả đúng mục tiêu.

### Quan hệ giữa Pod và topology

Một workload có thể yêu cầu các Pod được đặt gần nhau để giảm độ trễ hoặc tránh đặt tất cả replica vào cùng node/vùng để tăng khả năng chịu lỗi.

- **Pod affinity** ưu tiên hoặc bắt buộc đặt Pod gần những Pod có label phù hợp trong cùng một topology domain.
- **Pod anti-affinity** ưu tiên hoặc bắt buộc tránh đặt Pod gần những Pod có label phù hợp.
- **Topology spread constraints** kiểm soát cách phân bố Pod theo miền như node, zone hoặc region.

Ví dụ, không muốn hai replica cùng ứng dụng nằm trên một node:

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: api
        topologyKey: kubernetes.io/hostname
```

Điều kiện này có thể làm Pod không được lập lịch nếu cluster không có đủ node phù hợp. Dùng anti-affinity bắt buộc có thể tăng khả năng tách lỗi nhưng cũng làm giảm tính linh hoạt khi tài nguyên hạn chế.

Topology spread constraints cho phép đặt giới hạn độ lệch giữa các miền:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: api
```

Với `DoNotSchedule`, nếu việc đặt Pod làm độ lệch vượt giới hạn thì node có thể bị loại ở bước Filter. Với `ScheduleAnyway`, scheduler vẫn có thể đặt Pod nhưng cố gắng ưu tiên node giúp phân bố cân bằng hơn. Các label topology phải tồn tại nhất quán trên những node được xét; nếu thiếu label, kết quả có thể khác mong đợi.

### Volume và ràng buộc lưu trữ

Pod dùng PersistentVolumeClaim có thể bị giới hạn bởi vị trí của PersistentVolume, StorageClass hoặc topology của CSI driver. Ví dụ, volume thuộc một zone có thể chỉ gắn được vào node trong zone đó. Scheduler cần tính đến những giới hạn này khi chọn node.

Với StorageClass dùng `volumeBindingMode: WaitForFirstConsumer`, việc bind hoặc cấp phát volume được trì hoãn cho đến khi có Pod sử dụng. Nhờ đó, quyết định lưu trữ có thể phối hợp với vị trí Pod, thay vì cấp volume ở một zone không phù hợp trước khi scheduler chọn node.

Nếu Pod không thể được lập lịch do volume, hãy kiểm tra PVC có trạng thái `Bound` chưa, StorageClass, topology và sự kiện của Pod/PVC. Một node có đủ CPU và memory vẫn có thể bị loại vì không thể sử dụng volume mà Pod yêu cầu.

### Các điều kiện khác

Scheduler còn có thể xét node đã được đánh dấu `unschedulable`, cổng hostPort bị chiếm, giới hạn số Pod trên node, yêu cầu thiết bị hoặc plugin tùy chỉnh. `nodeName` là trường hợp đặc biệt: khi Pod chỉ định trực tiếp `spec.nodeName`, Pod được gán node mà không đi qua quy trình chọn node thông thường của scheduler. Cách này bỏ qua nhiều kiểm tra lập lịch và thường không phù hợp để thay thế cơ chế scheduling chuẩn.

## Bước Score: đánh giá các node còn khả thi

Sau Filter, scheduler chỉ chấm điểm những node đã vượt qua các điều kiện bắt buộc. Các plugin Score có thể xem xét mức sử dụng tài nguyên, độ gần của Pod liên quan, topology, image đã có trên node và các ưu tiên cấu hình khác.

Mỗi plugin có thể trả về điểm trong một thang điểm chuẩn hóa; scheduler kết hợp điểm từ các plugin theo trọng số được cấu hình trong scheduler profile. Node có tổng điểm cao hơn sẽ được ưu tiên. Các plugin và trọng số mặc định có thể thay đổi theo phiên bản Kubernetes và cấu hình cụm.

Một số tiêu chí thường gặp:

| Tiêu chí chấm điểm | Ý nghĩa |
|---|---|
| NodeResourcesFit | Đánh giá mức phù hợp tài nguyên theo chiến lược như `LeastAllocated`, `MostAllocated` hoặc `RequestedToCapacityRatio`. |
| ImageLocality | Ưu tiên node đã có một phần hoặc toàn bộ image cần thiết trong cache, giúp giảm thời gian tải. |
| NodeAffinity | Tăng điểm cho node đáp ứng các preference mềm trong node affinity. |
| PodTopologySpread | Ưu tiên node giúp phân bố Pod đồng đều hơn giữa các topology domain. |
| InterPodAffinity | Đánh giá mức phù hợp với các preference về quan hệ Pod affinity/anti-affinity. |
| TaintToleration | Có thể tính đến taint mang effect `PreferNoSchedule` như một yếu tố ưu tiên. |

### Ví dụ so sánh điểm

Giả sử ba node A, B và C đều vượt qua Filter. Scheduler profile đang dùng các tiêu chí ưu tiên tài nguyên, image locality và topology spread. Bảng sau minh họa điểm đã chuẩn hóa của các plugin và tổng điểm có trọng số; đây là số liệu giả định để giải thích cách tính, không phải điểm mặc định của Kubernetes.

| Node | Tài nguyên (trọng số 2) | Image locality (trọng số 1) | Topology spread (trọng số 2) | Tổng điểm |
|---|---:|---:|---:|---:|
| A | 70 | 100 | 40 | 320 |
| B | 80 | 40 | 90 | 380 |
| C | 60 | 70 | 70 | 330 |

Điểm tổng được tính bằng tổng điểm plugin nhân với trọng số tương ứng. Node B có điểm cao nhất nên được ưu tiên, dù image chưa có sẵn đầy đủ như ở node A. Điều này cho thấy kết quả phụ thuộc vào mục tiêu và trọng số của scheduler profile; không có quy tắc đơn giản rằng node nhiều tài nguyên nhất hoặc có image cache luôn thắng.

Nếu hai node có tổng điểm bằng nhau, scheduler có thể chọn một trong các node có điểm cao nhất theo cơ chế lựa chọn của nó. Không nên dựa vào thứ tự node trong danh sách để dự đoán vị trí chạy lâu dài.

## Kết hợp điều kiện cứng và ưu tiên mềm

Một cấu hình scheduling tốt phân biệt rõ điều kiện nào bắt buộc và điều kiện nào chỉ nên ưu tiên. Dùng quá nhiều ràng buộc cứng làm giảm tập node khả thi; dùng preference mềm cho điều kiện bắt buộc có thể khiến workload chạy ở vị trí không đáp ứng yêu cầu.

Ví dụ dưới đây yêu cầu Pod chạy trên Linux, thuộc nhóm node dành cho workload thông thường, có tài nguyên đủ, đồng thời ưu tiên zone `zone-a` và phân bố replica theo zone:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
  labels:
    app: api-example
spec:
  nodeSelector:
    kubernetes.io/os: linux
    workload-tier: general
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
  tolerations:
    - key: dedicated
      operator: Equal
      value: general
      effect: NoSchedule
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: api-example
  containers:
    - name: api
      image: registry.example.com/team/api:v1.0.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
        limits:
          cpu: "1"
          memory: "1Gi"
```

Trong ví dụ, `nodeSelector` là điều kiện bắt buộc; toleration cho phép Pod chạy trên node có taint `dedicated=general:NoSchedule`; node affinity và topology spread cung cấp ưu tiên mềm. Pod vẫn cần một node còn đủ request CPU/memory và vượt qua các kiểm tra khác của scheduler.

## Priority và preemption khi không có node phù hợp

Nếu Filter không tìm thấy node khả thi, scheduler có thể chạy bước `PostFilter`. Cơ chế preemption có thể xem xét loại bỏ một số Pod có priority thấp hơn trên node để tạo chỗ cho Pod có priority cao hơn. Việc này chỉ có ích nếu loại bỏ Pod đó thực sự làm node trở nên khả thi.

Preemption không giải quyết được mọi nguyên nhân. Nó không thể tự tạo label còn thiếu, xóa taint mà Pod không tolerate, thay đổi yêu cầu volume hoặc làm cho một topology constraint bất khả thi trở nên hợp lệ. Việc chọn Pod bị loại còn cân nhắc PriorityClass và các yếu tố như PodDisruptionBudget, nhưng không nên xem PDB là bảo đảm tuyệt đối rằng preemption không làm gián đoạn Pod.

Priority ảnh hưởng thứ tự xử lý và có thể tham gia preemption; nó không thay thế Filter hoặc bảo đảm Pod được đặt lên node mong muốn. Nếu cluster không có node đáp ứng điều kiện cứng, tăng priority không làm xuất hiện vị trí phù hợp.

## Vì sao Pod vẫn Pending dù cluster còn tài nguyên?

Thông báo `FailedScheduling` thường cho biết một hoặc nhiều nguyên nhân khiến các node bị loại. Một số trường hợp thường gặp:

- `Insufficient cpu` hoặc `Insufficient memory`: tổng requests đã chiếm phần allocatable còn lại.
- `node(s) didn't match Pod's node affinity/selector`: label node không đáp ứng node selector hoặc required node affinity.
- `node(s) had untolerated taint`: Pod thiếu toleration phù hợp.
- Ràng buộc Pod affinity/anti-affinity hoặc topology spread không thể thỏa mãn.
- PVC chưa bind, volume không tương thích zone hoặc CSI chưa sẵn sàng.
- Node bị đánh dấu unschedulable hoặc đạt giới hạn số Pod.

Một node có CPU usage thấp vẫn có thể bị loại vì requests đã đặt trước gần hết allocatable. Một node có nhiều bộ nhớ trống vẫn không phù hợp nếu sai kiến trúc CPU hoặc không thể gắn volume. Cần đọc nguyên nhân scheduling cụ thể thay vì chỉ nhìn biểu đồ sử dụng tài nguyên.

## Chẩn đoán bằng kubectl

Bắt đầu bằng cách xem Pod và sự kiện lập lịch:

```bash
# Xem Pod và node đã được gán (NODE trống nếu chưa schedule)
kubectl get pods -n production -o wide

# Đọc điều kiện và sự kiện của Pod
kubectl describe pod api-example -n production

# Xem các sự kiện FailedScheduling gần đây
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Tiếp theo, kiểm tra label, taint và tài nguyên của node:

```bash
# Xem label và trạng thái node
kubectl get nodes --show-labels

# Xem taint, allocatable và điều kiện node
kubectl describe node <node-name>

# Xem requests/limits của workload trong namespace
kubectl describe pod api-example -n production
```

Nếu Pod dùng PVC, kiểm tra thêm:

```bash
kubectl get pvc -n production
kubectl describe pvc <claim-name> -n production
kubectl get pv
kubectl get storageclass
```

Khi cần kiểm tra PriorityClass hoặc topology, có thể dùng:

```bash
kubectl get priorityclass
kubectl get pods -A -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
```

Nên xử lý theo nguyên nhân được xác nhận:

1. Nếu thiếu tài nguyên, điều chỉnh requests sau khi đo nhu cầu thực tế, tăng node capacity hoặc mở rộng node pool.
2. Nếu selector/affinity không khớp, xác minh label hiện có rồi sửa manifest hoặc bổ sung label theo chính sách quản trị node.
3. Nếu taint không phù hợp, xác định workload có thực sự được phép chạy trên node đó trước khi thêm toleration.
4. Nếu volume bị ràng buộc, kiểm tra zone, StorageClass, PVC và CSI driver.
5. Nếu topology quá chặt, cân nhắc chuyển một số điều kiện từ bắt buộc sang ưu tiên mềm hoặc bổ sung miền lỗi/node phù hợp.

Không nên thêm toleration hoặc nới ràng buộc một cách máy móc chỉ để Pod chuyển sang `Running`. Các ràng buộc có thể đang bảo vệ workload quan trọng, dữ liệu hoặc vùng tài nguyên chuyên dụng.

## Ghi nhớ

Kubernetes Scheduler trước tiên lọc node theo các điều kiện bắt buộc, sau đó chấm điểm những node còn khả thi theo ưu tiên đã cấu hình. Filter quyết định node có đủ điều kiện để chạy Pod hay không; Score quyết định node nào phù hợp hơn trong tập đã vượt qua Filter.

Khi thiết kế workload, hãy dùng requests sát nhu cầu, phân biệt node selector/required affinity với preference mềm, hiểu tác động của taint/toleration, topology và volume. Khi Pod ở `Pending`, đọc sự kiện `FailedScheduling`, đối chiếu label, taint, allocatable, PVC và ràng buộc Pod trước khi thay đổi cấu hình. Điều đó giúp workload được đặt đúng nơi và cluster sử dụng tài nguyên có kiểm soát.
