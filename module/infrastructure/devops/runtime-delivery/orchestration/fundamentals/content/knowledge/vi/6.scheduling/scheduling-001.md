# Chuyển nhu cầu của workload thành ràng buộc chọn nút

## Từ yêu cầu ứng dụng đến quyết định lập lịch

Một workload có thể cần một lượng CPU và bộ nhớ nhất định, một loại GPU, dữ liệu nằm ở vùng lưu trữ cụ thể, hoặc phải chạy gần các dịch vụ mà nó thường xuyên giao tiếp. Những nhu cầu này cần được chuyển thành các thuộc tính và ràng buộc mà Kubernetes scheduler có thể đánh giá khi chọn node cho Pod.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, lập lịch là cầu nối giữa khai báo workload và việc thực thi container trên cluster. Người vận hành mô tả tài nguyên cùng điều kiện placement trong Pod specification; scheduler lọc các node không phù hợp, chấm điểm các node còn lại và gán Pod vào một node. Kubelet trên node được chọn sau đó mới phối hợp với container runtime để chạy Pod.

Một cách làm có hệ thống là chuyển từng yêu cầu vận hành thành một loại ràng buộc:

| Nhu cầu của workload | Cơ chế Kubernetes thường dùng |
|---|---|
| Cần đủ CPU, bộ nhớ hoặc dung lượng lưu trữ tạm | Container resource requests |
| Cần GPU, FPGA hoặc tài nguyên phần cứng do plugin cung cấp | Extended resources và device plugin |
| Chỉ chạy trên node có nhãn hoặc đặc tính nhất định | nodeSelector hoặc node affinity |
| Cho phép chạy trên node được dành riêng bằng taint | Toleration kết hợp với điều kiện chọn node phù hợp |
| Cần gần hoặc tránh một nhóm Pod khác | Pod affinity hoặc pod anti-affinity |
| Cần phân bố bản sao theo node, zone hoặc miền lỗi | Topology spread constraints |
| Volume chỉ gắn được ở một vùng hoặc tập node | Storage topology, PV node affinity và volume binding |
| Cần được ưu tiên khi cluster thiếu tài nguyên | Pod priority và cơ chế preemption |

Không phải mọi mong muốn đều nên trở thành điều kiện bắt buộc. Ràng buộc cứng giúp bảo đảm một yêu cầu không bị vi phạm nhưng có thể làm Pod ở trạng thái Pending nếu cluster không có node phù hợp. Ràng buộc mềm giúp scheduler ưu tiên lựa chọn tốt hơn mà vẫn cho phép chạy ở nơi khác khi cần. Cần xác định rõ yêu cầu nào là bắt buộc và yêu cầu nào chỉ là ưu tiên.

## 1. Scheduler chọn node như thế nào?

Kubernetes lập lịch Pod, không lập lịch từng container riêng lẻ. Khi một Pod mới chưa có node đích được tạo, kube-scheduler theo dõi Pod đó và tìm node đáp ứng các điều kiện của Pod.

Quá trình lập lịch có thể mô tả qua các giai đoạn chính:

1. **Filtering:** kiểm tra từng node và loại node không đáp ứng điều kiện bắt buộc, chẳng hạn thiếu tài nguyên theo requests, không khớp node selector, không vượt qua taint hoặc không đáp ứng ràng buộc volume.
2. **Scoring:** chấm điểm các node còn lại theo các plugin và chính sách lập lịch đang bật. Các tiêu chí có thể cân nhắc mức phân bổ tài nguyên, affinity, topology và những ưu tiên khác.
3. **Binding:** ghi nhận node được chọn vào Pod thông qua Kubernetes API. Kubelet trên node đó quan sát Pod đã được gán và bắt đầu thực thi.

~~~mermaid
flowchart TD
    P[Pod chưa được gán node] --> F[Filtering: loại node không phù hợp]
    F --> Q{Có node khả thi?}
    Q -- Không --> W[Pod tiếp tục Pending]
    W --> R[Đọc Events và điều chỉnh ràng buộc hoặc tài nguyên]
    R --> F
    Q -- Có --> S[Scoring: chấm điểm node khả thi]
    S --> B[Binding: gán Pod vào node]
    B --> K[Kubelet trên node nhận Pod]
    K --> C[Runtime tạo và chạy container]
~~~

Scheduler không đơn giản chọn node có CPU đang nhàn rỗi nhất. Nó đánh giá các requests đã được phân bổ, giới hạn và ràng buộc placement theo cấu hình scheduler. Nếu không có node nào vượt qua bước filtering, Pod không được gán node và thường ở trạng thái Pending. Events của Pod là nơi đầu tiên cần xem để biết điều kiện nào đang ngăn scheduling.

## 2. Chuyển nhu cầu CPU, bộ nhớ và tài nguyên thành requests

### Requests là cơ sở để scheduler đánh giá khả năng tiếp nhận

Container khai báo tài nguyên trong trường resources:

- **requests.cpu:** lượng CPU mà container yêu cầu được bảo đảm để lập lịch. CPU được biểu diễn theo core hoặc millicore; ví dụ 500m tương đương nửa core.
- **requests.memory:** lượng bộ nhớ yêu cầu, thường dùng đơn vị như Mi hoặc Gi.
- **requests.ephemeral-storage:** nhu cầu lưu trữ tạm trên node, ví dụ cho writable layer, log và dữ liệu tạm của Pod.
- **limits:** giới hạn sử dụng tài nguyên khi container chạy theo cơ chế thực thi của runtime và hệ điều hành.

Scheduler chủ yếu dùng requests để tính khả năng tiếp nhận Pod. Nó không dựa đơn thuần vào mức CPU hoặc bộ nhớ đang được tiến trình sử dụng tại thời điểm đó. Một node có vẻ đang ít tải vẫn có thể không nhận Pod nếu tổng requests đã phân bổ gần hết phần tài nguyên allocatable.

Node công bố **capacity** và **allocatable**. Allocatable là phần tài nguyên có thể phân bổ cho Pod sau khi dành chỗ cho hệ thống và các tiến trình cần thiết. Khi xét một Pod mới, scheduler tính đến requests của các Pod đã được gán và requests hiệu lực của Pod mới so với tài nguyên có thể phân bổ.

Ví dụ, node có 8 CPU capacity nhưng allocatable là 7 CPU. Nếu các Pod đang được tính là đã request tổng cộng 6,5 CPU, Pod mới request 1 CPU có thể không được lập lịch vào node đó dù mức CPU thực tế quan sát được chỉ là 30%.

### Requests và limits không thay thế nhau

| Khai báo | Vai trò chính | Tác động tới scheduling |
|---|---|---|
| requests.cpu | Mức CPU dự kiến được cấp cho container | Được tính khi đánh giá khả năng tiếp nhận |
| limits.cpu | Mức CPU tối đa container được dùng theo cơ chế runtime/kernel | Không phải phần CPU được scheduler dành trước thay cho requests |
| requests.memory | Mức bộ nhớ dự kiến cần cho container | Được tính khi đánh giá khả năng tiếp nhận |
| limits.memory | Giới hạn bộ nhớ của container | Không thay thế requests trong phép tính khả năng tiếp nhận |
| requests.ephemeral-storage | Nhu cầu dung lượng tạm | Có thể ảnh hưởng quyết định chọn node |

Nếu chỉ đặt limits mà không đặt requests, Kubernetes có thể điền requests theo quy tắc mặc định hoặc LimitRange của namespace. Vì vậy, cần kiểm tra Pod sau khi admission defaulting để hiểu giá trị hiệu lực. Không nên giả định requests luôn bằng một giá trị do người viết YAML tự suy ra.

Đối với Pod có nhiều container, scheduler tính requests của Pod theo quy tắc tài nguyên hiệu lực của Pod, bao gồm cách xử lý init containers và các trường tài nguyên ở cấp Pod nếu được sử dụng. Vì vậy, không phải lúc nào cũng chỉ cộng requests của các container ứng dụng đang chạy đồng thời. Khi workload có init container nặng, cần tính cả yêu cầu tài nguyên trong giai đoạn khởi tạo.

### Ví dụ khai báo tài nguyên

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: example/report-worker:v1
      resources:
        requests:
          cpu: 500m
          memory: 512Mi
          ephemeral-storage: 1Gi
        limits:
          cpu: "1"
          memory: 1Gi
          ephemeral-storage: 2Gi
~~~

Trong ví dụ, scheduler dùng requests để đánh giá node có đủ tài nguyên phân bổ hay không. Limits đặt giới hạn khi container chạy. Nếu khai báo requests quá thấp so với nhu cầu thật, workload có thể được dồn lên node nhưng sau đó chịu tranh chấp tài nguyên hoặc bị OOMKilled. Nếu requests quá cao, nhiều node có thể bị loại dù ứng dụng không thường xuyên dùng hết tài nguyên đã yêu cầu.

## 3. Chọn node theo nhãn: nodeSelector và node affinity

Node có thể được gắn nhãn để mô tả nhóm phần cứng, môi trường, vùng địa lý, loại node hoặc vai trò vận hành. Pod dùng các nhãn này để giới hạn hoặc ưu tiên nơi chạy.

Một số nhãn chuẩn thường gặp:

| Label key | Ý nghĩa thường dùng |
|---|---|
| kubernetes.io/arch | Kiến trúc CPU, ví dụ amd64 hoặc arm64 |
| kubernetes.io/os | Hệ điều hành node |
| topology.kubernetes.io/region | Vùng địa lý hoặc region |
| topology.kubernetes.io/zone | Availability zone |
| kubernetes.io/hostname | Tên node |
| node.kubernetes.io/instance-type | Loại máy hoặc instance type |

Các nhãn tùy biến như **node-pool=general** hoặc **accelerator=nvidia** có thể được tổ chức dùng để biểu diễn nhóm node. Nhãn cần được quản lý nhất quán; nếu workload dựa vào nhãn mà node không có nhãn đó, scheduler sẽ không tìm được node phù hợp.

### nodeSelector: điều kiện đơn giản và bắt buộc

nodeSelector yêu cầu node có tất cả các cặp key/value được khai báo. Đây là cách ngắn gọn để chọn nhóm node:

~~~yaml
spec:
  nodeSelector:
    node-pool: general
    kubernetes.io/arch: amd64
~~~

Pod chỉ có thể được lập lịch trên node có cả nhãn **node-pool=general** và **kubernetes.io/arch=amd64**, đồng thời phải thỏa mãn các điều kiện khác như tài nguyên và taints. nodeSelector là ràng buộc cứng; nếu không có node khớp, Pod sẽ Pending.

### node affinity: biểu diễn điều kiện linh hoạt hơn

Node affinity hỗ trợ biểu thức và hai mức yêu cầu:

- **requiredDuringSchedulingIgnoredDuringExecution:** điều kiện bắt buộc khi scheduling. Node không thỏa mãn sẽ bị loại. Nếu nhãn node thay đổi sau khi Pod đã chạy, riêng điều kiện này không tự động khiến Pod bị đuổi khỏi node.
- **preferredDuringSchedulingIgnoredDuringExecution:** điều kiện ưu tiên. Scheduler cộng điểm cho node phù hợp nhưng vẫn có thể chọn node khác nếu không có lựa chọn tốt hơn.

Ví dụ, workload bắt buộc chạy trong nhóm node general nhưng ưu tiên kiến trúc amd64:

~~~yaml
spec:
  nodeSelector:
    node-pool: general
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                  - amd64
~~~

Các toán tử thường dùng trong matchExpressions:

| Operator | Ý nghĩa |
|---|---|
| In | Giá trị của nhãn nằm trong danh sách chỉ định |
| NotIn | Giá trị không nằm trong danh sách |
| Exists | Nhãn có tồn tại |
| DoesNotExist | Nhãn không tồn tại |
| Gt | Giá trị dạng số lớn hơn giá trị so sánh |
| Lt | Giá trị dạng số nhỏ hơn giá trị so sánh |

Trong một nodeSelectorTerm, các biểu thức được kết hợp theo AND. Nhiều nodeSelectorTerms trong cùng required node affinity được kết hợp theo OR. Có thể kết hợp nodeSelector với node affinity; khi đó các điều kiện của cả hai đều phải được thỏa mãn.

Trường **weight** của preferred affinity nằm trong khoảng 1 đến 100 và ảnh hưởng điểm ưu tiên tương ứng. Nó không phải phần trăm xác suất và cũng không bảo đảm node đó luôn được chọn.

Tên trường có hậu tố **IgnoredDuringExecution** nhắc rằng Kubernetes kiểm tra điều kiện trong lúc lập lịch. Nó không phải cơ chế liên tục đuổi Pod khỏi node nếu nhãn thay đổi sau đó. Nếu cần thay đổi vị trí workload, người vận hành phải dùng quy trình rollout hoặc điều phối phù hợp.

## 4. Taint và toleration: dành node cho nhóm workload phù hợp

Node affinity chọn node dựa trên nhãn. **Taint** làm node từ chối hoặc hạn chế Pod không có toleration tương ứng. Cơ chế này thường dùng để dành node cho workload đặc biệt, như GPU, tác vụ nhạy cảm hoặc node có vai trò riêng.

Ba effect chính:

| Effect | Hành vi |
|---|---|
| NoSchedule | Không lập lịch Pod mới nếu Pod không có toleration khớp |
| PreferNoSchedule | Cố gắng tránh node đối với Pod không có toleration, nhưng đây là ưu tiên mềm |
| NoExecute | Pod không có toleration phù hợp có thể bị đuổi khỏi node; Pod có tolerationSeconds có thể được giữ trong khoảng thời gian đó |

Ví dụ, quản trị viên đánh dấu một node GPU:

~~~bash
kubectl taint nodes node-gpu-01 workload=gpu:NoSchedule
kubectl label nodes node-gpu-01 accelerator=nvidia
~~~

Pod cần GPU có thể khai báo:

~~~yaml
spec:
  nodeSelector:
    accelerator: nvidia
  tolerations:
    - key: workload
      operator: Equal
      value: gpu
      effect: NoSchedule
~~~

Hai cơ chế có vai trò khác nhau. Toleration chỉ cho phép Pod được cân nhắc trên node mang taint; nó không tự chọn node đó và cũng không bảo đảm node có đủ GPU. nodeSelector hoặc node affinity giúp chọn đúng nhóm node. Requests tài nguyên và các điều kiện khác vẫn phải thỏa mãn.

Không nên thêm toleration cho mọi taint một cách máy móc. Điều đó có thể khiến workload chạy trên node được dành riêng cho hệ thống hoặc nhóm ứng dụng khác. Toleration nên phản ánh nhu cầu có lý do của workload.

## 5. Đặt Pod gần nhau hoặc tránh cùng vị trí

Một số ứng dụng cần các Pod gần nhau để giảm độ trễ, hoặc cần phân tán bản sao để tránh một node hay miền lỗi làm hỏng toàn bộ dịch vụ. Kubernetes có hai nhóm cơ chế liên quan tới vị trí tương đối giữa Pod.

### Pod affinity

Pod affinity cho phép Pod ưu tiên hoặc bắt buộc được đặt trong cùng topology domain với các Pod khớp selector. Ví dụ, một worker cần chạy gần Pod cache để giảm lưu lượng liên node. Topology domain được xác định bởi topologyKey như hostname hoặc zone.

### Pod anti-affinity

Pod anti-affinity cho phép Pod tránh cùng topology domain với các Pod đã tồn tại khớp selector. Ví dụ, các replica của một dịch vụ có thể được yêu cầu nằm trên các node khác nhau:

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: payments
          topologyKey: kubernetes.io/hostname
~~~

Đây là điều kiện cứng theo hostname. Nếu cluster chỉ có một node phù hợp, replica tiếp theo có thể không được lập lịch. Dùng preferred anti-affinity nếu chỉ muốn khuyến khích phân tán và chấp nhận chạy cùng node khi cần.

Pod affinity và anti-affinity có thể dùng namespaceSelector hoặc namespaces để xác định phạm vi Pod được xét. Cần chọn selector và phạm vi namespace chính xác; selector quá rộng có thể tạo ràng buộc placement ngoài dự kiến.

## 6. Phân bố bản sao theo topology

Pod anti-affinity có thể phân tán replica, nhưng với nhiều workload hoặc nhiều miền lỗi, **topologySpreadConstraints** thường diễn đạt mục tiêu phân bố rõ ràng hơn.

Các trường quan trọng:

- **maxSkew:** độ chênh lệch tối đa cho phép giữa số Pod khớp selector trong các topology domain được xét.
- **topologyKey:** nhãn node xác định miền, ví dụ hostname hoặc zone.
- **whenUnsatisfiable:** cách xử lý khi việc thêm Pod sẽ vi phạm maxSkew. DoNotSchedule là cứng; ScheduleAnyway là ưu tiên mềm.
- **labelSelector:** xác định tập Pod được đếm để tính phân bố.
- **minDomains:** trong các cấu hình phù hợp, quy định số topology domain tối thiểu cần có để đánh giá skew; cần hiểu rõ hành vi khi cluster thiếu domain.

Ví dụ yêu cầu ba replica web phân bố cân bằng theo zone:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: nginx:1.27
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

Với các node đủ điều kiện ở hai zone, mục tiêu maxSkew bằng 1 hướng phân bố như 2 replica ở zone thứ nhất và 1 replica ở zone thứ hai, thay vì dồn cả ba vào một zone. Khi dùng DoNotSchedule, nếu topology domain hoặc node phù hợp không đủ, Pod có thể Pending. Hãy kiểm tra node labels, taints, affinity và các điều kiện tài nguyên cùng lúc.

Topology spread chỉ tính các Pod khớp labelSelector trong những domain đủ điều kiện theo quy tắc của scheduler. Nhãn **topology.kubernetes.io/zone** cần được gắn đúng trên node. Nếu cluster chỉ có một zone hoặc các node trong zone khác bị loại bởi ràng buộc khác, mục tiêu phân bố có thể không đạt.

Khi yêu cầu phân tán chỉ là ưu tiên, **ScheduleAnyway** cho phép scheduler tiếp tục chọn node và tính thêm điểm để giảm skew. Cách này giúp tránh việc một topology constraint quá chặt làm dừng scheduling, nhưng không bảo đảm phân bố tuyệt đối.

## 7. Kết hợp scheduling với lưu trữ

Một Pod dùng PersistentVolume có thể bị giới hạn vị trí bởi nơi volume tồn tại. Ví dụ, một volume block chỉ gắn được với node trong một availability zone. Nếu scheduler chọn node ở zone khác, Pod không thể mount volume dù CPU và bộ nhớ còn đủ.

Kubernetes có thể biểu diễn giới hạn vị trí của PersistentVolume thông qua node affinity. Scheduler cần xét ràng buộc của Pod cùng ràng buộc của volume để tìm node tương thích.

Với StorageClass có volume binding mode **Immediate**, volume có thể được provision hoặc bind trước khi biết Pod sẽ chạy ở node nào. Điều này có thể tạo xung đột topology khi volume chỉ tồn tại trong một zone.

StorageClass dùng **WaitForFirstConsumer** trì hoãn việc bind hoặc provision volume cho tới khi có Pod sử dụng. Khi đó scheduler có thể phối hợp lựa chọn topology của Pod và volume, giúp volume được tạo ở vị trí phù hợp hơn với node có thể chạy Pod.

Ví dụ cấu hình StorageClass minh họa:

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-wffc
provisioner: example.csi.storage.k8s.io
volumeBindingMode: WaitForFirstConsumer
~~~

Tên provisioner trong ví dụ là placeholder, cần thay bằng CSI driver của môi trường. Không nên sao chép trực tiếp cấu hình này vào cluster nếu chưa xác minh driver và topology mà storage backend hỗ trợ.

Khi Pod dùng PVC ở trạng thái Pending, cần kiểm tra cả scheduler events, trạng thái PVC/PV, StorageClass, CSI provisioner và node affinity của volume. Chỉ tăng CPU hoặc bỏ node affinity sẽ không giải quyết được xung đột vùng lưu trữ.

## 8. Tài nguyên phần cứng đặc biệt và node chuyên dụng

GPU, FPGA và một số thiết bị khác được Kubernetes biểu diễn dưới dạng **extended resources** do device plugin hoặc cơ chế tích hợp tương ứng công bố. Node hiển thị lượng tài nguyên có thể phân bổ; Pod yêu cầu đúng tên tài nguyên.

Ví dụ phần khai báo container cần một GPU:

~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~

Tên tài nguyên phụ thuộc plugin và môi trường. Node chỉ được xem là phù hợp nếu đã công bố tài nguyên tương ứng và còn đủ lượng có thể phân bổ. Toleration có thể cần thiết nếu node GPU mang taint; node affinity hoặc selector có thể được dùng để chọn nhóm GPU cụ thể.

Ngoài GPU, workload có thể cần kiến trúc CPU cụ thể, thiết bị mạng, hugepages hoặc tài nguyên mở rộng khác. Cần kiểm tra:

- Node có công bố đúng resource key và allocatable quantity không?
- Device plugin hoặc driver trên node có hoạt động không?
- Image có hỗ trợ kiến trúc CPU và hệ điều hành của node không?
- Workload có khai báo requests, limits và toleration cần thiết không?
- Chính sách phân bổ thiết bị có giới hạn việc chia sẻ hoặc truy cập thiết bị không?

Khai báo resource chỉ giúp scheduler tìm node có tài nguyên được công bố. Nó không chứng minh driver, thư viện trong image hoặc ứng dụng đã sẵn sàng sử dụng thiết bị.

## 9. Priority và preemption khi cluster thiếu tài nguyên

Khi không có node nào đủ tài nguyên cho Pod, scheduler có thể cân nhắc **preemption** nếu Pod có priority cao hơn và chính sách cho phép. Preemption có thể khiến một hoặc nhiều Pod priority thấp bị kết thúc để giải phóng tài nguyên cho Pod ưu tiên cao.

Priority được biểu diễn bằng PriorityClass và trường priorityClassName trong Pod. Ví dụ:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: critical-batch
value: 100000
globalDefault: false
description: "Ưu tiên cho batch workload quan trọng"
~~~

Pod tham chiếu:

~~~yaml
spec:
  priorityClassName: critical-batch
~~~

Giá trị priority cao hơn có thể khiến Pod được ưu tiên khi scheduling và có thể preempt Pod có priority thấp hơn nếu việc preemption giúp Pod khả thi. Preemption không bảo đảm giải quyết mọi Pending: nó không thể khắc phục node affinity không khớp, taint không được tolerate, volume topology xung đột hoặc thiếu tài nguyên không thể giải phóng. Có thể dùng **preemptionPolicy: Never** nếu muốn Pod được ưu tiên scheduling nhưng không được preempt Pod khác.

PriorityClass cần được quản trị cẩn thận. Nếu nhiều workload tự khai báo priority rất cao, chính sách ưu tiên mất ý nghĩa và có thể gây gián đoạn cho các workload khác.

## 10. Ví dụ chuyển yêu cầu workload thành cấu hình

Giả sử một dịch vụ web có các yêu cầu:

- Chạy ba bản sao để phục vụ liên tục.
- Chỉ chạy trên node pool general.
- Ưu tiên node amd64.
- Phân bố replica theo zone để giảm rủi ro một zone gặp sự cố.
- Mỗi Pod cần tối thiểu 200m CPU và 256Mi bộ nhớ.

Trước hết, người vận hành phải bảo đảm node pool đã được gắn nhãn **node-pool=general**, node có nhãn zone phù hợp và các node đó có đủ allocatable resources. Manifest Deployment có thể biểu diễn các yêu cầu trên như sau:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      nodeSelector:
        node-pool: general
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: kubernetes.io/arch
                    operator: In
                    values:
                      - amd64
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: nginx:1.27
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
~~~

Trong cấu hình này:

1. **replicas** đặt mục tiêu ba Pod.
2. **nodeSelector** loại các node ngoài pool general.
3. **preferred node affinity** tăng điểm cho node amd64 nhưng không biến kiến trúc thành điều kiện bắt buộc.
4. **topologySpreadConstraints** yêu cầu phân bố replica theo zone với skew tối đa bằng 1.
5. **resources.requests** cung cấp nhu cầu tài nguyên để scheduler tính khả năng tiếp nhận.
6. **limits** giới hạn mức sử dụng khi container chạy.

Nếu ứng dụng chỉ có image amd64 và không thể chạy trên kiến trúc khác, điều kiện kiến trúc phải chuyển thành required node affinity hoặc nodeSelector. Nếu cluster chỉ có một zone, topology constraint cứng có thể khiến mục tiêu phân bố không đạt; cần điều chỉnh yêu cầu hoặc bổ sung hạ tầng trước khi triển khai.

## 11. Chẩn đoán Pod không được lập lịch

Khi Pod ở trạng thái Pending, hãy đọc Events trước để biết scheduler đã loại node vì lý do nào:

~~~bash
# Xem Pod và node được gán
kubectl get pods -o wide

# Xem chi tiết Pod, điều kiện và Events
kubectl describe pod <pod-name> -n <namespace>

# Xem nhãn và taint của node
kubectl get nodes --show-labels
kubectl describe node <node-name>

# Xem nhãn topology, pool và kiến trúc ở dạng cột
kubectl get nodes -L node-pool,topology.kubernetes.io/zone,kubernetes.io/arch

# Xem events mới nhất trong namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Kiểm tra quota, limit và storage
kubectl get resourcequota,limitrange -n <namespace>
kubectl get pvc -n <namespace>
kubectl get storageclass
~~~

Một số thông báo thường gặp:

| Dấu hiệu trong Events | Điều cần kiểm tra |
|---|---|
| Insufficient cpu | Requests CPU của Pod và tổng requests trên các node |
| Insufficient memory | Requests bộ nhớ, allocatable và workload đang chiếm tài nguyên |
| Insufficient ephemeral-storage | Nhu cầu lưu trữ tạm và dung lượng node |
| node(s) didn't match Pod's node affinity/selector | Node labels, nodeSelector và required node affinity |
| node(s) had untolerated taint | Taints trên node và tolerations của Pod |
| topology spread constraint | Số domain đủ điều kiện, nhãn topology, selector và maxSkew |
| node(s) had volume node affinity conflict | Zone hoặc node affinity của PV không tương thích với Pod |
| pod has unbound immediate PersistentVolumeClaims | PVC, StorageClass và provisioner |

Không nên xóa mọi ràng buộc khi gặp Pending. Hãy xác định yêu cầu nào là bắt buộc theo ứng dụng và yêu cầu nào chỉ là ưu tiên. Nếu workload cần GPU hoặc dữ liệu chỉ có ở một zone, bỏ ràng buộc có thể làm Pod chạy ở nơi không thể hoạt động đúng.

## 12. Những lựa chọn cần cân nhắc khi thiết kế ràng buộc

| Lựa chọn | Lợi ích | Rủi ro nếu cấu hình quá chặt |
|---|---|---|
| Requests sát nhu cầu | Scheduler phân bổ tài nguyên hợp lý | Requests quá cao làm giảm khả năng đặt Pod; quá thấp gây tranh chấp |
| Required node affinity | Bảo đảm workload chỉ chạy trên node đáp ứng điều kiện | Node thiếu nhãn hoặc không đủ số lượng sẽ làm Pod Pending |
| Preferred node affinity | Hướng workload tới node mong muốn nhưng vẫn linh hoạt | Không bảo đảm Pod luôn chạy ở nhóm node ưu tiên |
| Toleration | Cho phép workload dùng node mang taint phù hợp | Toleration rộng có thể đưa workload lên node không mong muốn |
| Pod anti-affinity cứng | Tách replica theo topology key | Cluster thiếu node/domain có thể không lập lịch được replica |
| Topology spread cứng | Kiểm soát chênh lệch số replica giữa các domain | Thiếu zone hoặc node đủ điều kiện có thể làm Pod Pending |
| Volume topology | Giữ Pod và dữ liệu ở vị trí có thể gắn volume | Ràng buộc storage và node có thể xung đột |
| Priority cao | Tăng khả năng được lập lịch khi tranh chấp | Preemption có thể làm gián đoạn workload ưu tiên thấp |

Một thiết kế tốt bắt đầu từ yêu cầu ứng dụng, chọn cơ chế ít phức tạp nhất đáp ứng yêu cầu đó, sau đó kiểm tra trên cluster thực tế. Tránh dùng nhiều điều kiện cứng chồng lên nhau nếu không có lý do rõ ràng.

## 13. Tự kiểm tra mức độ hiểu

1. Scheduler dùng requests hay mức CPU đang sử dụng để đánh giá khả năng tiếp nhận Pod? **Scheduler dùng requests hiệu lực cùng tài nguyên allocatable và các ràng buộc khác; mức sử dụng tức thời không thay thế requests.**
2. nodeSelector và required node affinity khác nhau thế nào? **nodeSelector biểu diễn các cặp nhãn bắt buộc đơn giản; required node affinity hỗ trợ biểu thức linh hoạt hơn.**
3. Toleration có buộc Pod chạy trên node mang taint tương ứng không? **Không. Toleration chỉ cho phép Pod được cân nhắc trên node đó; cần selector hoặc affinity để chọn nhóm node.**
4. Khi nào nên dùng topology spread? **Khi cần kiểm soát phân bố Pod theo node, zone hoặc miền lỗi bằng giới hạn chênh lệch rõ ràng.**
5. Vì sao PVC có thể làm Pod Pending dù node còn CPU và bộ nhớ? **Volume có thể bị giới hạn bởi topology hoặc chưa bind/provision; scheduler cần tìm node tương thích cả Pod lẫn volume.**
6. Preemption có giải quyết được mọi lý do Pending không? **Không. Nó chỉ có thể giải phóng tài nguyên trong một số tình huống; không sửa được selector, affinity, taint hay volume topology không tương thích.**

Chuyển nhu cầu workload thành ràng buộc scheduling là quá trình làm rõ tài nguyên tối thiểu, loại node, vị trí tương đối, topology lưu trữ và mức ưu tiên. Requests giúp scheduler tính khả năng tiếp nhận; labels và affinity xác định node phù hợp; taints/tolerations kiểm soát workload nào được phép dùng node; pod affinity và topology spread điều chỉnh cách phân bố. Khi Pod Pending, hãy lần theo Events và kiểm tra từng điều kiện để tìm đúng nguyên nhân trước khi thay đổi cấu hình.
