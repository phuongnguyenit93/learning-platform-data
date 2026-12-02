# Phân biệt chỉ định node trực tiếp với cơ chế lựa chọn node của scheduler

Giả sử một Pod phải chạy trên máy có GPU, ổ đĩa cục bộ hoặc thiết bị đặc thù. Bạn có thể khai báo `spec.nodeName: worker-gpu-01` để chỉ định thẳng một node, hoặc mô tả điều kiện như `nodeSelector`, `nodeAffinity` và để Kubernetes scheduler lựa chọn. Hai cách có thể đưa Pod đến cùng một node, nhưng **khác nhau về cơ chế và mức độ an toàn**.

**`spec.nodeName` là chỉ định đích trực tiếp:** Pod được gắn với một Node object cụ thể mà **không trải qua quá trình Filter/Score/Bind thông thường của scheduler**. **`nodeSelector` và `nodeAffinity` là ràng buộc dành cho scheduler:** scheduler vẫn xem xét CPU/memory requests, taints, topology, volume và các điều kiện khác rồi mới chọn node. Vì thế, “muốn chạy trên node A” không luôn đồng nghĩa “nên gán thẳng `nodeName: A`”.

Bài học thuộc chương **Lập lịch Pod** trong lộ trình điều phối Kubernetes, liên hệ Pod/Deployment/Service với networking, lưu trữ, scheduling, RBAC, autoscaling và xử lý sự cố workload theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Sau khi học, bạn sẽ có thể:

- Phân biệt chính xác `nodeName`, `nodeSelector`, node affinity **required/preferred**, `schedulerName` và Binding API.
- Giải thích scheduler làm gì khi được quyền chọn node, và những bước nào bị bỏ qua khi Pod có sẵn `nodeName`.
- Phân tích tác động lên tài nguyên, taints, topology, Pod anti-affinity, PVC và node autoscaling.
- Chẩn đoán vì sao Pod đã có `nodeName` vẫn `Pending` hoặc không `Ready`.
- Thực hành đối chiếu Pod do scheduler lựa chọn với Pod được chỉ định node trực tiếp, **không chỉnh sửa nhãn hay taint của node**.
- Lựa chọn phương án placement thích hợp cho Deployment, StatefulSet, Job và workload có thiết bị đặc thù.

## 1. “Đặt lên node nào” có hai cách trả lời

### 1.1. Để scheduler lựa chọn

Bạn mô tả **đặc tính mong muốn** của node, ví dụ:

~~~yaml
spec:
  nodeSelector:
    workload-tier: general
~~~

Scheduler lấy danh sách node, kiểm tra các điều kiện bắt buộc và chấm điểm những node còn khả thi. Nếu có nhiều node gắn nhãn `workload-tier=general`, scheduler vẫn lựa chọn dựa trên các thông tin khác như requests, taints, affinity, topology và plugin cấu hình của cluster.

~~~mermaid
flowchart TD
    P["Pod chưa có spec.nodeName"] --> Q["Hàng đợi của scheduler"]
    Q --> F["Filter: requests, selector,<br/>taints, volume, topology..."]
    F --> D{"Có node hợp lệ?"}
    D -->|Không| U["Pending / FailedScheduling<br/>chờ retry hoặc thay đổi điều kiện"]
    D -->|Có| S["Score: xếp hạng node hợp lệ"]
    S --> B["Reserve / Permit / PreBind / Bind"]
    B --> N["spec.nodeName được gán"]
    N --> K["Kubelet bắt đầu thực thi Pod"]
~~~

**Lợi ích:** scheduler có cơ hội tránh node không đạt điều kiện và tối ưu placement theo chính sách đang vận hành.

### 1.2. Chỉ định node trực tiếp

Bạn đặt sẵn Node object name:

~~~yaml
spec:
  nodeName: worker-gpu-01
~~~

Khi Pod được tạo với `spec.nodeName` đã có giá trị, **scheduler mặc định không thực hiện quá trình chọn node** cho Pod đó. Kubelet trên node được chỉ định, nếu node tồn tại và nhận được Pod, sẽ cố gắng chạy nó.

~~~mermaid
flowchart TD
    P["Pod đã có spec.nodeName"] --> API["API server lưu Pod"]
    API --> SKIP["Bỏ qua Filter / Score / Bind<br/>của scheduler thông thường"]
    SKIP --> K["Kubelet tại nodeName<br/>cố gắng thực thi"]
    K --> D{"Có thực thi được?"}
    D -->|Có| R["Pod chạy / readiness kiểm tra"]
    D -->|Không| W["Pending, Waiting hoặc Failed<br/>phụ thuộc nguyên nhân"]
~~~

**Đánh đổi:** bỏ qua khâu lựa chọn của scheduler đồng nghĩa bạn tự chịu trách nhiệm lớn hơn về tính phù hợp của node. Pod có thể được trỏ tới node thiếu tài nguyên, node sai topology volume, node đang bảo trì hoặc tên node không tồn tại.

Điều này **không bỏ qua toàn bộ Kubernetes**: API admission, RBAC, kubelet, container runtime, CNI, CSI và các cơ chế kiểm soát khác vẫn có thể từ chối hoặc làm việc thực thi thất bại.

## 2. Bảng so sánh nhanh các cách chọn node

| Cách | Trường API | Ai quyết định node cuối cùng? | Có qua Filter/Score của scheduler tương ứng? | Trường hợp nên dùng |
| --- | --- | --- | --- | --- |
| **Chỉ định trực tiếp** | `spec.nodeName` | Người/công cụ tạo Pod | **Không**, khi Pod đã có nodeName | Tình huống đặc biệt được kiểm soát, debug có chủ đích |
| **Nhãn bắt buộc** | `spec.nodeSelector` | Scheduler | **Có** | Chọn lớp node có đặc tính bắt buộc |
| **Node affinity bắt buộc** | `requiredDuringSchedulingIgnoredDuringExecution` | Scheduler | **Có** | Điều kiện phức tạp, nhiều nhãn/giá trị |
| **Node affinity ưu tiên** | `preferredDuringSchedulingIgnoredDuringExecution` | Scheduler | **Có** | Thích node nào đó nhưng chấp nhận phương án khác |
| **Taint/toleration** | `spec.tolerations` kết hợp taint node | Scheduler xét khả năng chọn node | **Có**, khi scheduler là bên chọn | Cho phép Pod dùng node bị hạn chế; không tự bắt buộc chọn node |
| **Scheduler tùy biến** | `spec.schedulerName` | Scheduler được đặt tên | **Tùy implementation** của scheduler ấy | Cụm có scheduler/profile chính thức riêng |
| **Binding API** | Subresource `pods/binding` | Thành phần có quyền thực hiện binding | Có thể là kết quả của scheduler hoặc công cụ được cấp quyền | Hạ tầng lập lịch/controller có trách nhiệm rõ ràng |

**`schedulerName` không phải `nodeName`**: một trường chọn **bộ lập lịch** có trách nhiệm tìm node, trường kia chọn **chính node đích**.

### 2.1. Cùng node nhưng không cùng mức bảo đảm

Ví dụ scheduler chọn `worker-a` vì Pod yêu cầu:

- Node có nhãn `disktype=ssd`.
- Node đủ requests CPU, memory và ephemeral storage.
- Không có taint `NoSchedule` mà Pod không chịu được.
- Volume có thể bind với topology tương ứng.
- Có phân bố phù hợp với Pod anti-affinity/topology spread.

Khi bạn gán thẳng `nodeName: worker-a`, Kubernetes **không chạy lại đầy đủ những điều kiện Filter/Score trên để quyết định có nên chọn worker-a hay không**. Node vẫn có thể chạy Pod nếu các lớp bên dưới cho phép, nhưng các mục tiêu placement đã không được scheduler thẩm định.

## 3. Scheduler thật sự làm gì khi không có nodeName?

Trong cơ chế mặc định, một Pod mới hợp lệ và chưa được gán node được scheduler đưa vào hàng đợi. Scheduling Framework gồm các extension points như `QueueSort`, `PreFilter`, `Filter`, `PostFilter`, `PreScore`, `Score`, `Reserve`, `Permit`, `PreBind`, `Bind` và `PostBind`. Không phải plugin nào cũng chạy ở mọi extension point trên mọi cluster.

### 3.1. Filter là cửa kiểm tra ràng buộc cứng

| Nhóm điều kiện | Ví dụ | Nếu không đạt |
| --- | --- | --- |
| Tài nguyên có thể cấp | `resources.requests.cpu: 500m`, memory, số Pod tối đa, extended resources | Node bị loại vì không đủ khả năng phân bổ theo mô hình scheduler |
| Nhãn node | `nodeSelector: {disktype: ssd}` | Node không có nhãn phù hợp bị loại |
| Node affinity bắt buộc | `requiredDuringSchedulingIgnoredDuringExecution` | Node không thỏa biểu thức bị loại |
| Taint `NoSchedule` | Node `dedicated=gpu:NoSchedule` | Pod không toleration phù hợp không được đặt |
| Pod affinity/anti-affinity bắt buộc | Trải các replica ra node hoặc zone khác nhau | Không thỏa topology thì bị loại |
| Topology spread cứng | `whenUnsatisfiable: DoNotSchedule` | Node làm vi phạm skew yêu cầu bị loại |
| Storage | PV node affinity, PVC binding, StorageClass topology | Node không phù hợp với volume |
| Host port | `hostPort` đã bị sử dụng trên node | Node có thể bị loại |

Nếu **không còn node khả thi**, scheduler có thể thực hiện `PostFilter` (trong đó có preemption khi phù hợp), hoặc đưa Pod vào hàng đợi chờ điều kiện thay đổi. Pod thường xuất hiện `Pending` và Event `FailedScheduling`.

### 3.2. Score chỉ chấm những node đã hợp lệ

Scheduler có thể cộng điểm theo ưu tiên node affinity, phân bổ requests, topology spread, image locality, tránh taint mềm và các plugin/trọng số được cấu hình.

Ví dụ **giả định**, cả node A và B đều vượt Filter:

| Tiêu chí điểm minh họa | Node A | Node B |
| --- | ---: | ---: |
| Điểm tài nguyên | 80 | 60 |
| Điểm ưu tiên vùng | 20 | 90 |
| Điểm phân bố replica | 40 | 80 |
| Tổng giả định với trọng số bằng nhau | 140 | 230 |

Trong mô hình này node B được chọn dù điểm tài nguyên của A cao hơn. **Đây không phải công thức điểm cố định của kube-scheduler**: plugin, normalization, trọng số và cách giải quyết đồng điểm phụ thuộc cấu hình/phiên bản.

### 3.3. Binding hoàn tất quyết định placement

Sau khi chọn node, scheduler có thể `Reserve`, `Permit`, `PreBind` rồi thực hiện `Bind` qua API. Khi binding thành công, `spec.nodeName` có tên node được chọn. Kubelet mới tiếp tục phần khởi chạy Pod.

Vì vậy, **nhìn thấy `spec.nodeName` trên Pod chưa đủ để biết node đó do scheduler chọn**. Phải biết Pod được tạo với `nodeName` có sẵn hay đã được gán qua scheduling/binding.

Nếu cần chứng cứ, xem:

- Manifest/Pod template từ nguồn triển khai.
- Pod Events, ví dụ Event `Scheduled` nếu được scheduler phát và còn lưu.
- Scheduler name, scheduler metrics/audit logs theo quyền được cấp.
- Lịch sử thay đổi Pod/admission và controller sở hữu.

Không phải Pod được gán trực tiếp nào cũng có Event `Scheduled` từ default scheduler; thiếu Event đơn lẻ cũng chưa đủ làm bằng chứng tuyệt đối vì Events có thể hết hạn.

## 4. spec.nodeName: bản chất và giới hạn

### 4.1. nodeName phải là tên Node object

Khi khai báo:

~~~yaml
spec:
  nodeName: worker-a
~~~

`worker-a` cần khớp **`metadata.name` của một Node object**, không phải:

- Địa chỉ IP node.
- Tên worker pool hoặc node group của cloud.
- Nhãn môi trường như `pool=high-memory`.
- Giá trị `kubernetes.io/hostname` nếu nó **không trùng** Node object name.

Trong nhiều cluster, hostname label và Node name có vẻ giống nhau, nhưng **không được giả định luôn trùng**. Kiểm tra rõ:

~~~bash
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/hostname
kubectl get node TEN_NODE -o jsonpath='{.metadata.name}{"\n"}'
~~~

Nếu tên node gõ sai hoặc node không còn tồn tại, Pod được chỉ định trực tiếp có thể không bao giờ được kubelet phù hợp nhận chạy. Scheduler không tự tìm node thay thế chỉ vì `nodeName` không tồn tại.

### 4.2. nodeName bypass scheduler nhưng không bypass API admission

Pod có `nodeName` vẫn có thể bị từ chối **trước khi tạo** bởi:

- RBAC không cho phép `create pods`.
- `ResourceQuota` hoặc `LimitRange`.
- Pod Security Admission hoặc ValidatingAdmissionPolicy.
- Quy định image, ServiceAccount, namespace hoặc securityContext từ admission webhook.

Nếu manifest bị API server từ chối, Pod **chưa được tạo**. Đây là lỗi admission/authorization, không phải lỗi node scheduling. Ngược lại, khi Pod được API nhận với `nodeName`, scheduler mặc định không quyết định lại node đích.

### 4.3. nodeName không phải “đặt chỗ” tài nguyên

Giả sử node có 4 CPU allocatable và các Pod hiện tại đã khai báo tổng requests 3,8 CPU. Một Pod mới requests 1 CPU:

~~~text
Node allocatable:        4000m
Tổng requests đã tính:   3800m
Pod mới requests:        1000m
Nếu thêm Pod:            4800m
~~~

Nếu để scheduler chọn, node này thường bị loại vì `4800m > 4000m` trong ví dụ CPU đơn giản. Nếu gán thẳng `nodeName`, scheduler không thực hiện phép Filter đó để quyết định placement. **Không được suy ra Pod chắc chắn khởi chạy thành công**: kubelet, runtime, cgroups, tình trạng tài nguyên và cơ chế eviction vẫn có thể cản trở hoặc ảnh hưởng workload.

Hậu quả tiềm tàng là quá tải, OOM kill, CPU throttling, eviction hoặc tranh chấp tài nguyên ngoài dự kiến. Vì vậy `nodeName` không phù hợp để “ép Pod chạy” khi scheduler báo `Insufficient cpu`.

### 4.4. nodeName và Node không sẵn sàng

Nếu node đang `NotReady`, bị cordon, không còn kubelet hoạt động hoặc mất kết nối API server, việc gán `nodeName` **không làm node đó khỏe lại**. Pod có thể đứng ở trạng thái chờ dù API object đã chứa node đích.

`spec.unschedulable` trên Node thường được scheduler tôn trọng khi chọn Pod mới; việc gán thẳng nodeName bỏ qua **quyết định chọn node đó của scheduler**. Nhưng các controller/taints, kubelet và hệ thống hạ tầng có thể vẫn xử lý node theo chính sách riêng.

### 4.5. nodeName sau khi Pod đã gán không phải tham số có thể đổi tùy ý

Một Pod đã được gán node thông thường **không thể di chuyển bằng cách sửa trực tiếp `spec.nodeName`**. Để chuyển workload sang node khác, cần tạo Pod thay thế thông qua controller hoặc quy trình triển khai phù hợp.

Nếu Pod thuộc Deployment, sửa Pod đang chạy **không phải nguồn mong muốn lâu dài**; ReplicaSet sẽ tạo Pod theo `spec.template` của Deployment. Muốn đổi chính sách placement, cập nhật template và rollout có kiểm soát.

## 5. nodeSelector: yêu cầu node có đặc tính, không chỉ định node bằng tên

`spec.nodeSelector` là map nhãn bắt buộc:

~~~yaml
spec:
  nodeSelector:
    disktype: ssd
    kubernetes.io/arch: amd64
~~~

Pod chỉ được scheduler cân nhắc trên node có **cả hai** nhãn/giá trị tương ứng. Nếu nhiều node đáp ứng, scheduler vẫn phải xét những điều kiện khác và chấm điểm để chọn.

| Tình huống | nodeSelector | nodeName |
| --- | --- | --- |
| Có ba node cùng `disktype=ssd` | Scheduler có thể chọn bất kỳ node phù hợp khác sau Filter/Score | Đích là **một** Node object đã đặt tên |
| Node được dự kiến mất kết nối | Scheduler có thể chọn node khác khớp nhãn | Pod vẫn trỏ nodeName cũ |
| Cluster thêm node mới cùng nhãn | Node mới thành ứng viên | Không thay đổi đích Pod đã chỉ định |
| Node không đủ requests | Scheduler có thể loại node | Không kiểm tra Filter đó trong lựa chọn |
| Pod anti-affinity bị vi phạm trên node | Scheduler có thể loại node | Có nguy cơ bỏ qua ý định phân bố Pod |

### 5.1. Chỉ có một node khớp selector thì sao?

Nếu chỉ một node có `hardware.example.com/gpu-model: a100`, `nodeSelector` vẫn **khác nodeName**:

- Scheduler kiểm tra **node đó có khả thi** theo các điều kiện khác.
- Nếu node đang thiếu tài nguyên hoặc bị taint không được toleration, Pod có thể Pending với `FailedScheduling`.
- Khi sau này có thêm node cùng nhãn và phù hợp, Pod có thể được scheduler đặt lên node mới.

Đây là lợi thế quan trọng của **khai báo yêu cầu thay vì địa chỉ cụ thể**.

### 5.2. Vì sao không nên tự đổi nhãn node để chữa lab?

Node labels ảnh hưởng nhiều workload. Một thao tác `kubectl label node` trên cluster dùng chung có thể:

- Cho phép workload không được thiết kế chạy vào node bảo vệ.
- Làm thay đổi phân bố Pod trong rollout tiếp theo.
- Phá chính sách topology/anti-affinity hoặc điều kiện storage.
- Bị cloud controller/provisioner ghi đè.

Trong bài thực hành, chỉ **đọc labels hiện tại** và chọn nhãn đã có. Không sửa nhãn hoặc taints của node.

## 6. Node affinity: bắt buộc hay ưu tiên mềm?

Node affinity có hai kiểu phổ biến dành cho scheduler.

### 6.1. RequiredDuringSchedulingIgnoredDuringExecution

~~~yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values: ["zone-a", "zone-b"]
              - key: node.kubernetes.io/instance-type
                operator: In
                values: ["compute-large"]
~~~

Trong **một** `nodeSelectorTerm`, các match expressions mang ý nghĩa **AND**. Nhiều term hoạt động tương tự **OR** giữa các term. Đây là điều kiện **cứng** khi scheduler xét node.

`IgnoredDuringExecution` có nghĩa thay đổi nhãn node sau khi Pod chạy **không tự khiến Kubernetes evict Pod chỉ vì affinity không còn thỏa**, dù các cơ chế khác như NoExecute taint hoặc node failure vẫn có thể tác động.

### 6.2. PreferredDuringSchedulingIgnoredDuringExecution

~~~yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: workload-tier
                operator: In
                values: ["general"]
~~~

Node có `workload-tier=general` được **ưu tiên theo điểm**, không bắt buộc. Một node không có nhãn này vẫn có thể được chọn nếu vượt Filter và đạt tổng điểm cao hơn theo các plugin/trọng số khác.

`weight: 80` là trọng số term affinity, **không phải 80 điểm chắc chắn ở kết quả Score cuối cùng**.

### 6.3. nodeSelector và nodeAffinity có thể cùng tồn tại

Nếu một Pod khai báo cả `nodeSelector` và `requiredDuringSchedulingIgnoredDuringExecution`, cả hai đều phải được thỏa theo quy tắc kết hợp tương ứng. Preferred affinity **không thể bù** cho một node vi phạm nodeSelector bắt buộc.

**Quy tắc lựa chọn:**

- Dùng `nodeSelector` khi chỉ cần vài nhãn chính xác đơn giản.
- Dùng required node affinity khi cần tập giá trị, toán tử biểu thức hoặc nhiều điều kiện.
- Dùng preferred node affinity khi muốn ưu tiên một nhóm node nhưng vẫn cho scheduler phương án dự phòng.
- Chỉ dùng `nodeName` khi bạn chủ đích **bỏ qua lựa chọn node của scheduler** và đã kiểm soát rủi ro.

## 7. Taints, topology và storage: ba lý do nguy hiểm khi bỏ qua scheduler

### 7.1. Taint NoSchedule không giống NoExecute

Giả sử node có taint:

~~~text
dedicated=database:NoSchedule
~~~

Scheduler thường loại node này đối với Pod không có toleration tương ứng. Nhưng Pod đã có `spec.nodeName` không qua lựa chọn node của scheduler, nên ràng buộc **NoSchedule không còn bảo vệ placement theo cùng cách**.

Không nên suy ra mọi taint đều bị vô hiệu hóa:

| Effect | Đối với Pod do scheduler chọn | Khi đặt nodeName trực tiếp |
| --- | --- | --- |
| `NoSchedule` | Scheduler không chọn node nếu thiếu toleration | Không được scheduler Filter; Pod có thể vẫn được gán tới node này |
| `PreferNoSchedule` | Tín hiệu tránh node khi Score | Không có bước Score để cân nhắc |
| `NoExecute` | Ảnh hưởng placement và Pod đang chạy theo toleration/eviction | Pod vẫn có thể bị **evict** nếu không toleration thích hợp |

Một Pod bị gán trực tiếp lên node có `NoExecute` mà không toleration phù hợp có thể không tồn tại đủ lâu để phục vụ. **`nodeName` không phải cơ chế vô hiệu hóa node taints/eviction**.

### 7.2. Pod anti-affinity và topology spread bị bỏ qua trong lựa chọn

Ứng dụng có ba replica cần trải trên ba node khác nhau để giảm rủi ro lỗi node. Required Pod anti-affinity hoặc `topologySpreadConstraints` có thể giúp scheduler giữ phân bố như mong muốn.

Nếu đặt thẳng `nodeName: worker-a` cho **cả ba** Pod:

~~~text
worker-a: pod-0, pod-1, pod-2
worker-b: (trống)
worker-c: (trống)
~~~

Bạn có thể phá ý định phân tán replica dù manifest vẫn khai báo affinity/spread. Scheduler không được quyền đánh giá và chọn điểm đặt khác cho những Pod đã gán node trước.

Nếu worker-a lỗi, cả ba replica có thể ngừng cùng lúc. Vì vậy **nodeName không thay thế** ràng buộc phân bố failure domain.

### 7.3. PVC với WaitForFirstConsumer là trường hợp đặc biệt quan trọng

Trong Kubernetes, StorageClass có thể dùng:

~~~yaml
volumeBindingMode: WaitForFirstConsumer
~~~

Với cơ chế này, việc lựa chọn/bind volume được phối hợp với scheduler để bảo đảm volume và node phù hợp topology. **Pod đặt trực tiếp `spec.nodeName` có thể bỏ qua bước scheduler cần thiết cho volume binding**, khiến PVC nằm `Pending` và Pod không khởi chạy như mong muốn.

Ví dụ:

~~~text
PVC: Pending (WaitForFirstConsumer)
Pod: spec.nodeName = worker-a

Scheduler không chạy Filter/VolumeBinding cho Pod
→ Provisioner có thể chưa nhận được lựa chọn node phù hợp
→ PVC tiếp tục Pending, Pod chờ volume
~~~

**Giải pháp đúng cho mong muốn chỉ chạy trên worker-a nhưng vẫn phối hợp storage:** dùng `nodeSelector` dựa trên **`kubernetes.io/hostname` của node** hoặc required node affinity phù hợp, rồi để scheduler xử lý Pod và volume. Giá trị hostname label phải đọc từ cluster, không tự giả định trùng Node name.

Không tự sửa PVC, StorageClass hoặc xóa PV để “ép” Pod chạy trước khi xác định nguyên nhân và tác động dữ liệu.

### 7.4. Local PV và ràng buộc vùng

Một PersistentVolume có `nodeAffinity` buộc dữ liệu chỉ có thể dùng trên một node, hoặc có zone topology. Scheduler có plugin chọn node phối hợp với volume binding. `nodeName` gán thẳng tới node khác có thể dẫn tới mount lỗi hoặc volume không khả dụng.

Đặc biệt với workload stateful, không nên force-delete Pod hoặc gắn lại volume khi node cũ chưa được xác nhận dừng an toàn. Có thể phát sinh tranh chấp mount, split-brain hoặc hỏng dữ liệu ở tầng ứng dụng.

## 8. schedulerName: chọn bộ lập lịch, không chọn máy

Một Pod có thể khai báo:

~~~yaml
spec:
  schedulerName: default-scheduler
~~~

Đây là **tên scheduler** sẽ xử lý việc gán node cho Pod chưa có `nodeName`. Trong cluster có scheduler tùy biến, một Pod có thể chỉ định scheduler khác đã được tổ chức triển khai.

| Trường | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| `spec.schedulerName` | `default-scheduler` | Chọn thực thể/bộ lập lịch chịu trách nhiệm xét Pod |
| `spec.nodeName` | `worker-a` | Chọn Node object đích, bỏ qua chọn node thông thường |
| `spec.nodeSelector` | `workload-tier: general` | Yêu cầu scheduler chỉ xét node có nhãn |

### 8.1. Nếu schedulerName trỏ tới scheduler không tồn tại

Pod có thể tiếp tục `Pending` và chưa có `nodeName` dù cluster còn nhiều tài nguyên. Điều tra `spec.schedulerName` và tình trạng scheduler tương ứng, không vội thêm CPU.

Ngược lại, nếu Pod đã có `nodeName` từ đầu, scheduler mặc định không cần chọn node cho Pod đó; việc khai báo `schedulerName` không tự kích hoạt lại Filter/Score.

### 8.2. Binding API có giống gán thẳng nodeName?

`pods/binding` là subresource/API dùng để ghi nhận quyết định gán Pod cho node. Scheduler mặc định thường thực hiện quyết định của mình thông qua binding. Một scheduler/custom controller có quyền cũng có thể dùng Binding API theo kiến trúc riêng.

**Kết quả nhìn từ Pod** có thể cùng là `spec.nodeName` có giá trị, nhưng **quá trình ra quyết định khác nhau**:

- Scheduler chọn node sau khi kiểm tra các ràng buộc và tính điểm rồi Bind.
- Một thành phần đặc quyền có thể thực hiện binding theo logic riêng.
- Người viết manifest đặt `nodeName` từ đầu không cho scheduler cơ hội đánh giá như bình thường.

Không nên cấp rộng quyền quản lý Pod/binding cho ứng dụng không có trách nhiệm scheduling. Việc gán node là khả năng ảnh hưởng placement và chính sách tài nguyên của nhiều workload.

## 9. Quy trình chọn phương án đặt Pod

Khi có yêu cầu “Pod nên chạy ở đâu?”, hãy bắt đầu từ câu hỏi **điều gì thật sự bắt buộc?**

~~~mermaid
flowchart TD
    A["Workload cần điều kiện node"] --> B{"Bắt buộc một node cụ thể?"}
    B -->|Không| C{"Điều kiện nhãn đơn giản?"}
    C -->|Có| D["nodeSelector + scheduler"]
    C -->|Không| E{"Bắt buộc hay ưu tiên?"}
    E -->|Bắt buộc| F["required nodeAffinity + scheduler"]
    E -->|Ưu tiên| G["preferred nodeAffinity + scheduler"]
    B -->|Có| H{"Có thể biểu diễn bằng nhãn/affinity?"}
    H -->|Có| I["Ưu tiên nhãn node cụ thể + scheduler"]
    H -->|Không| J["Cân nhắc nodeName dưới quy trình đặc biệt"]
    J --> K["Kiểm tra requests, taints, PVC,<br/>node health và lifecycle"]
~~~

### 9.1. Ví dụ lựa chọn trong thực tế

| Nhu cầu | Cách khuyến nghị | Vì sao |
| --- | --- | --- |
| Tất cả Pod web trên node pool thông thường | `nodeSelector` hoặc required node affinity tới nhãn pool | Scheduler vẫn xét tài nguyên, topology và taint |
| Ưu tiên zone gần hệ thống phụ thuộc nhưng không bắt buộc | Preferred node affinity | Còn đường dự phòng khi zone đó quá tải |
| GPU bắt buộc, loại GPU phải khớp | Resource requests cho GPU qua device plugin, nhãn/affinity khi cần | Scheduler biết tài nguyên thiết bị và node khả thi |
| Cần tránh hai replica cùng node | Pod anti-affinity hoặc topology spread | Scheduler duy trì phân bố failure domain |
| PVC ràng buộc một zone/node | Affinity phù hợp + scheduler/VolumeBinding | Đồng bộ placement với storage |
| Nhắm một node để debug có kiểm soát | Có thể cân nhắc `nodeName` trên Pod lab | Chấp nhận bypass Filter/Score, không dùng đại trà |
| Dùng một scheduler độc lập do đội hạ tầng quản lý | `schedulerName` đúng | Chọn cơ chế scheduling, không chọn Node object |
| Workload node-specific chạy trên **mỗi node** | Thường xem xét DaemonSet | Controller dành cho phân bố Pod theo node, không cần hardcode danh sách nodeName |

**Ưu tiên mô tả khả năng/đặc tính thay vì tên máy.** Tên Node object có thể thay đổi khi autoscaler thay node, nâng cấp cluster hoặc di chuyển workload.

## 10. Thực hành: so sánh Pod do scheduler chọn và Pod có nodeName

Lab này **không thay đổi cấu hình của node**. Bạn tạo hai Pod BusyBox trong namespace thử nghiệm:

1. **`selector-demo`**: dùng `nodeSelector` khớp nhãn node đã có, để scheduler quyết định.
2. **`direct-demo`**: đặt `nodeName` chính xác của Node object đã được kiểm tra.

Mục tiêu là quan sát sự khác nhau về **manifest, `spec.nodeName`, Events, scheduler involvement** và trạng thái runtime. Lab không cố ý đặt tải lớn, không dùng hostNetwork, hostPath hoặc PVC.

### 10.1. Preflight và xác định node an toàn

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/hostname
kubectl get namespace node-placement-lab
~~~

Lệnh đọc namespace có thể trả `NotFound`. Nếu cluster là production hoặc namespace đã có chủ sở hữu khác, **không tạo Pod thử nghiệm**.

Chọn một node:

- Có `Ready=True` và được quản trị viên cho phép chạy workload thử nghiệm.
- Không phải node chuyên trách control-plane hoặc node bảo vệ cho dịch vụ dữ liệu quan trọng.
- Không đang bảo trì/cordon, không có taint mà Pod lab không được phép chịu.
- Có thể kéo image `busybox:1.36` hoặc mirror được tổ chức cho phép.
- Có **Node object name** và **giá trị nhãn `kubernetes.io/hostname`** được ghi lại riêng.

Đọc thêm cho node đã chọn:

~~~bash
kubectl describe node TEN_NODE
kubectl get node TEN_NODE -o yaml
~~~

Hai lệnh này chỉ đọc. Khi cluster ít node, có thể không có node thích hợp cho bài lab; khi đó ghi `BLOCKED: no permitted schedulable node` và chỉ học phần manifest. **Không sửa taint, label hay uncordon node chỉ để chạy lab.**

### 10.2. Chuẩn bị namespace

Nếu context và quyền đều phù hợp:

~~~bash
kubectl create namespace node-placement-lab
kubectl auth can-i create pods -n node-placement-lab
kubectl auth can-i get pods -n node-placement-lab
kubectl auth can-i delete pods -n node-placement-lab
kubectl auth can-i get pods/log -n node-placement-lab
~~~

Nếu không có quyền tạo namespace, dùng namespace lab do quản trị viên cấp sẵn và **thay namespace trong mọi lệnh**. Không nâng RBAC tùy tiện.

### 10.3. Pod A: nodeSelector và scheduler

Lưu file `selector-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: selector-demo
  labels:
    app: placement-lab
    placement-mode: selector
spec:
  restartPolicy: Never
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_HOSTNAME_LABEL
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "selector demo started"
          echo "hostname=$(hostname)"
          sleep 1800
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

**Trước khi apply**, thay `REPLACE_WITH_HOSTNAME_LABEL` bằng giá trị **thật** ở cột `KUBERNETES.IO/HOSTNAME` của node lab. Nếu không có nhãn này, dùng một nhãn có sẵn phù hợp được xác minh bằng `kubectl get nodes --show-labels` và chỉnh đồng thời key/value.

Không thay bằng Node object name nếu hai giá trị không trùng. Giá trị phải khớp label thực tế.

Áp dụng và đọc:

~~~bash
kubectl -n node-placement-lab apply -f selector-demo.yaml
kubectl -n node-placement-lab get pod selector-demo -o wide
kubectl -n node-placement-lab describe pod selector-demo
kubectl -n node-placement-lab get events --sort-by=.lastTimestamp
~~~

Nếu node được chọn phù hợp, scheduler có thể gán Pod đến node đó. Nếu Pod `Pending` và `FailedScheduling`, đọc **message của Event**; nhãn khớp vẫn chưa đủ khi thiếu requests, gặp taint hoặc các ràng buộc khác.

### 10.4. Pod B: nodeName chỉ định thẳng Node object

Lưu file `direct-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: direct-demo
  labels:
    app: placement-lab
    placement-mode: direct
spec:
  restartPolicy: Never
  nodeName: REPLACE_WITH_NODE_OBJECT_NAME
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "direct demo started"
          echo "hostname=$(hostname)"
          sleep 1800
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

**Trước khi apply**, thay `REPLACE_WITH_NODE_OBJECT_NAME` bằng giá trị **`metadata.name` của Node** đã xác minh. Bài lab này cố tình dùng node **được cho phép và đủ tài nguyên**, không cố gán tới node không khỏe.

~~~bash
kubectl -n node-placement-lab apply -f direct-demo.yaml
kubectl -n node-placement-lab get pod direct-demo -o wide
kubectl -n node-placement-lab describe pod direct-demo
kubectl -n node-placement-lab get events --sort-by=.lastTimestamp
~~~

Pod có sẵn `spec.nodeName` ngay khi object được lưu, vì manifest đã khai báo nó. **Không cần Event `Scheduled` của scheduler mặc định** để Pod được giao cho kubelet tương ứng.

### 10.5. Đối chiếu kết quả

~~~bash
kubectl -n node-placement-lab get pods -o wide
kubectl -n node-placement-lab get pod selector-demo \
  -o jsonpath='{.spec.schedulerName}{" scheduler; node="}{.spec.nodeName}{"\n"}'
kubectl -n node-placement-lab get pod direct-demo \
  -o jsonpath='{.spec.schedulerName}{" scheduler; node="}{.spec.nodeName}{"\n"}'
kubectl -n node-placement-lab get pod selector-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
kubectl -n node-placement-lab get pod direct-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
~~~

Trong PowerShell, viết mỗi lệnh `kubectl ... -o jsonpath=...` **trên một dòng**, thay vì dùng dấu `\` nối dòng của Bash.

Sau khi container chạy (nếu image và node khỏe):

~~~bash
kubectl -n node-placement-lab wait --for=condition=Ready pod/selector-demo --timeout=120s
kubectl -n node-placement-lab wait --for=condition=Ready pod/direct-demo --timeout=120s
kubectl -n node-placement-lab logs pod/selector-demo
kubectl -n node-placement-lab logs pod/direct-demo
~~~

| Quan sát | Pod selector-demo | Pod direct-demo |
| --- | --- | --- |
| `spec.nodeName` trong file manifest | **Không khai báo** | Đã khai báo sẵn |
| Node selection | Scheduler kiểm tra và chọn | Người/công cụ tạo Pod chọn |
| Filter/Score | Được áp theo scheduler profile | **Bỏ qua** quá trình chọn thông thường |
| `spec.nodeName` sau khi Pod tồn tại | Có sau khi scheduling thành công | Có ngay từ lúc tạo |
| `Scheduled` Event | Có thể xuất hiện | Không mặc định do scheduler phát |
| `Ready` | Chỉ đạt khi kubelet/container đáp ứng | Cũng cần kubelet/container đáp ứng |

**PASS chính của lab:** chứng minh hai phương thức khác nhau về **thời điểm và chủ thể gán node**, không phải chứng minh nodeName luôn nhanh hơn hoặc an toàn hơn. Hai Pod có thể cuối cùng chạy trên cùng một node, nhưng quá trình ra quyết định không giống nhau.

Nếu direct-demo đã có nodeName nhưng `ImagePullBackOff`, ghi **đã chỉ định node, runtime chưa chạy thành công**. Nếu selector-demo có `FailedScheduling`, ghi **selector có thể đúng nhưng còn một hard constraint khác chưa đạt**. Không force-delete hoặc sửa node để tạo kết quả giả.

### 10.6. Lab phụ: nodeSelector sai và FailedScheduling

Để thấy cơ chế scheduler *từ chối* một ràng buộc cứng, kiểm tra trước nhãn giả sau **không có trên bất kỳ node nào**:

~~~bash
kubectl get nodes -l training.example.com/placement=absent-in-lab
~~~

Kỳ vọng `No resources found`. Nếu có node khớp, chọn một value khác chưa tồn tại. Lưu `no-match-selector.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-match-selector
spec:
  restartPolicy: Never
  nodeSelector:
    training.example.com/placement: absent-in-lab
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
~~~

~~~bash
kubectl -n node-placement-lab apply -f no-match-selector.yaml
kubectl -n node-placement-lab get pod no-match-selector -o wide
kubectl -n node-placement-lab describe pod no-match-selector
~~~

**Kỳ vọng:** Pod chưa có `nodeName`, có thể `Pending` với `FailedScheduling` về node selector/affinity. **Không thêm `nodeName` vào Pod này để “vượt qua” lỗi**; như vậy chỉ che ràng buộc đang sai. Xóa Pod lab sau khi quan sát:

~~~bash
kubectl -n node-placement-lab delete pod no-match-selector --ignore-not-found
~~~

## 11. Tình huống phản ví dụ: nodeName có thể bỏ qua điều kiện bạn tưởng bắt buộc

Giả sử Pod spec đồng thời có:

~~~yaml
spec:
  nodeName: worker-a
  nodeSelector:
    workload-tier: restricted
~~~

Nhưng `worker-a` không có nhãn `workload-tier=restricted`. Nếu Pod chưa được gán node, scheduler sẽ loại node không khớp selector. **Khi Pod đã có `nodeName`**, scheduler mặc định không thực hiện Filter ràng buộc selector để chọn node; kubelet có thể cố chạy Pod trên worker-a nếu các điều kiện khác cho phép.

Đây là ví dụ về **sai lệch giữa ý định placement và cơ chế thực thi**, không phải lời khuyên kết hợp hai trường để né chính sách.

Tương tự, `nodeName` có thể vô tình bỏ qua:

- `requiredDuringSchedulingIgnoredDuringExecution` trong quá trình chọn.
- Hard Pod anti-affinity hoặc topology spread dự định phân bố replica.
- Kiểm tra `NoSchedule` taint ở bước scheduling.
- Điều phối storage topology/`WaitForFirstConsumer`.
- Cân nhắc mức độ sử dụng requests của scheduler.

**Không biến ví dụ này thành lab trên node thực có workload quan trọng.** Nếu tổ chức cần bảo đảm placement mạnh hơn, phải sử dụng RBAC/admission policy và cơ chế quản trị node/workload phù hợp; ràng buộc chỉ do scheduler áp dụng không nên được coi là hàng rào bảo mật chống lại người có quyền đặt `nodeName` tùy ý.

## 12. Khi direct-demo không chạy: xác định lỗi thuộc lớp nào

Hãy đi theo cây quyết định thay vì sửa đồng thời nhiều cấu hình:

~~~mermaid
flowchart TD
    A["Pod chưa Running/Ready"] --> B{"Pod có tồn tại trong API?"}
    B -->|Không| C["RBAC / admission / quota / YAML"]
    B -->|Có| D{"spec.nodeName có giá trị?"}
    D -->|Không| E["SchedulerName, Filter, Score,<br/>FailedScheduling và scheduling gates"]
    D -->|Có| F{"Node object tồn tại và khỏe?"}
    F -->|Không| G["nodeName sai, node NotReady,<br/>kubelet mất liên lạc"]
    F -->|Có| H{"Pod có lỗi container/volume?"}
    H -->|Có| I["Image pull, CNI, CSI, resource,<br/>NoExecute taint, runtime"]
    H -->|Không| J["Readiness/app health/logs"]
~~~

### 12.1. Bộ lệnh điều tra không phá hủy

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Nếu Pod có nodeName, kiểm tra đúng Node:

~~~bash
kubectl get node TEN_NODE
kubectl describe node TEN_NODE
kubectl get node TEN_NODE -o jsonpath='{.spec.unschedulable}{"\n"}'
~~~

Đối chiếu thêm image, Secret pull credentials, network, CSI/PV/PVC và security policy khi có sự kiện tương ứng. Lệnh `describe node` có thể bị giới hạn RBAC; không yêu cầu mở quyền cluster-wide chỉ để debug Pod của mình khi đã có công cụ vận hành phù hợp.

### 12.2. Ma trận phân biệt trực tiếp và scheduler

| Hiện tượng | Phân loại | Nguyên nhân thường gặp | Điều nên làm |
| --- | --- | --- | --- |
| Pod không tồn tại; API báo `Forbidden` | Chưa tới scheduler | RBAC/admission từ chối | Kiểm tra quyền, policy và manifest |
| Pod không có nodeName, Event `FailedScheduling` | Scheduler đã thử nhưng không tìm node | Requests, selector, affinity, taints, topology | Đọc Event, sửa hard constraints/capacity |
| Pod không có nodeName, `schedulerName` không quen | Scheduler tùy biến chưa xử lý | Scheduler không hoạt động/không nhận Pod | Kiểm tra schedulerName và owner vận hành |
| Pod có nodeName trỏ tới node không tồn tại | Gán trực tiếp sai đích | Sai tên Node object hoặc node đã bị xóa | Sửa nguồn manifest, tạo Pod mới hợp lệ |
| Pod có nodeName, node `NotReady` | Lỗi node/kubelet | Node mất kết nối hoặc lỗi runtime | Báo đội hạ tầng, không ép node chạy |
| Pod có nodeName, `ImagePullBackOff` | Sau scheduling | Sai image/tag, registry auth/network | Đọc Pod Events, imagePullSecrets và logs phù hợp |
| Pod có nodeName, `FailedMount` | Sau scheduling/binding | CSI/PV/PVC/topology/multi-attach | Đọc Events, PVC/PV, storage driver |
| Pod có nodeName, `CreateContainerError` | Sau scheduling | Runtime, quyền, cấu hình container | Describe Pod và container state |
| Pod chạy nhưng `Ready=False` | Ứng dụng/probe | Readiness sai, dependency chưa sẵn sàng | Kiểm tra log, readiness, Service |
| Pod bị evict vì `NoExecute` | Taint/eviction | Không có toleration hoặc hết tolerationSeconds | Đánh giá chính sách node và Pod |
| PVC `WaitForFirstConsumer` chờ mãi với nodeName | Có thể bypass VolumeBinding scheduler | Không có quyết định chọn node do scheduler cung cấp | Dùng selector/affinity thay vì nodeName |
| Deployment liên tục tạo Pod lên một node lỗi | Template hardcode nodeName | ReplicaSet lặp lại cấu hình sai | Sửa Deployment Pod template và rollout |

### 12.3. Đọc đúng PodScheduled và Events

`PodScheduled=True` cho thấy Pod đã được gán node theo trạng thái controller/kubelet tương ứng; `spec.nodeName` là bằng chứng trực tiếp hơn để biết Pod được chỉ tới node nào. Nhưng:

- Nếu Pod được tạo với `nodeName`, không mặc định có Event `Scheduled` từ scheduler.
- Nếu Event `Scheduled` không còn vì TTL của Events, điều đó **không chứng minh** Pod được gán thẳng.
- Nếu Pod đã có nodeName rồi vẫn `Pending`, lỗi có thể nằm ở kubelet, image, CNI, CSI hoặc tài nguyên runtime.
- Nếu Pod hoàn toàn không có nodeName, kiểm tra schedulerName, gating và `FailedScheduling` trước.

**Đừng nhìn riêng cột `NODE` trong `kubectl get pods -o wide` rồi kết luận placement đã được scheduler thẩm định.**

## 13. nodeName ảnh hưởng thế nào tới controller và autoscaling?

### 13.1. Deployment và ReplicaSet

Đặt `nodeName` dưới `spec.template.spec` của Deployment khiến **mọi Pod được tạo theo template đó** được chỉ định cùng một node, trừ khi template thay đổi:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: bad-hardcoded-example
spec:
  replicas: 3
  selector:
    matchLabels:
      app: bad-hardcoded-example
  template:
    metadata:
      labels:
        app: bad-hardcoded-example
    spec:
      nodeName: worker-a
      containers:
        - name: app
          image: example.invalid/company/app:v1
~~~

**Đây là anti-pattern để phân tích, không phải manifest nên apply.** Image `example.invalid` không có thật. Nếu worker-a gặp sự cố, controller có thể tiếp tục duy trì ba Pod trong API nhưng chúng vẫn nhắm đúng worker-a, thay vì được scheduler phân bố sang node khỏe khác.

Thay vào đó, với ứng dụng stateless cần node pool:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: general
~~~

Đây là đoạn dưới Deployment, chưa phải manifest đầy đủ. Controller vẫn duy trì replica còn scheduler được chọn node dựa trên pool và những điều kiện khác.

### 13.2. StatefulSet và PVC

StatefulSet quản lý danh tính Pod và PVC theo ordinal. Gán `nodeName` vào template có thể làm các ordinal phụ thuộc cùng một node và bỏ qua điều phối volume topology. Với local PV hoặc database có yêu cầu quorum, đây là rủi ro về **khả năng sẵn sàng và dữ liệu**.

StatefulSet không tự sao chép PVC, không tự tạo fencing và không sửa vấn đề node placement chỉ nhờ tên Pod ổn định. Cần phối hợp node affinity, storage topology, Pod anti-affinity, application replication/quorum và quy trình restore.

### 13.3. Job/CronJob

Job tạo Pod để thực hiện công việc hữu hạn; CronJob tạo Job theo lịch. Nếu template Job hardcode nodeName, mọi lượt chạy có thể phụ thuộc một node dễ bị thay thế hoặc đang bảo trì, khiến batch backlog tăng.

Đặc biệt, nếu Job dùng PVC có `WaitForFirstConsumer`, bypass scheduler có thể khiến công việc không bao giờ bắt đầu. Với các tác vụ cần phần cứng đặc biệt, ưu tiên mô tả nhãn, device resources và yêu cầu storage thay vì tên một node.

### 13.4. HPA và node autoscaler

HPA có thể tăng số Pod mong muốn theo metrics; Deployment tạo thêm Pod, nhưng **không tự thay nodeName hardcoded**. Scheduler mới là thành phần thường làm placement của Pod mới trên năng lực node hiện có.

Node autoscaler/provisioner có thể thêm node phù hợp khi có Pod unschedulable. Nếu Pod đã bị chỉ định trực tiếp tới một node không tồn tại hoặc không phù hợp, cơ chế đó **không còn nhận tín hiệu scheduling bình thường theo cách mong đợi**. Đừng giả định node autoscaler sẽ thay tên node hoặc di chuyển Pod giúp bạn.

| Thành phần | Trách nhiệm trong triển khai thông thường |
| --- | --- |
| Deployment/ReplicaSet | Duy trì số Pod mong muốn |
| HPA | Điều chỉnh số replica theo metrics |
| Scheduler | Tìm node thỏa constraints cho Pod chưa được gán |
| Node autoscaler | Thay đổi năng lực node theo cơ chế riêng |
| Kubelet | Chạy Pod đã được giao cho node |

Nếu hardcode nodeName trong Pod template, bạn đã loại bỏ một phần quan trọng của mô hình tự điều phối khi số replica hoặc node thay đổi.

## 14. RBAC, admission và an toàn khi dùng nodeName

### 14.1. nodeName không phải tính năng riêng của quản trị viên

Trong nhiều cấu hình Kubernetes, một principal có quyền tạo Pod có thể cung cấp `spec.nodeName` trong manifest nếu không bị admission policy hạn chế. Điều này có thể cho phép họ **né một số chính sách chỉ được áp ở scheduler**, như ràng buộc NoSchedule hoặc phân bố node.

Vì thế, nếu tổ chức dùng node pool riêng cho workload nhạy cảm, không nên coi taint `NoSchedule` **một mình** là hàng rào bảo mật chống lại principal có quyền tạo Pod tùy ý.

### 14.2. Cần kiểm soát ở nhiều lớp

- **RBAC:** chỉ cấp quyền tạo/sửa Pod hoặc controller workload cho danh tính thực sự cần.
- **Admission policy:** kiểm tra/giới hạn `nodeName` và đặc tính Pod theo quy định tổ chức; có thể từ chối việc đặt nodeName trực tiếp ngoại trừ đối tượng được phê duyệt.
- **Node isolation:** kiểm soát taints, labels, runtime, security boundaries và quyền truy cập node.
- **Quota/LimitRange:** tránh requests/limits không hợp lý; nhớ rằng quota không thay thế Filter của scheduler.
- **Audit:** theo dõi Pod spec đặc biệt, thay đổi controller template và việc gán node không theo quy trình.
- **ServiceAccount/Secrets:** không cho workload không đáng tin cậy truy cập credential hoặc quyền node-level không cần thiết.

Không cần thử “vượt NoSchedule” trên node control-plane hoặc node dữ liệu nhạy cảm để chứng minh vấn đề. Sơ đồ và phân tích trong bài là đủ cho khái niệm; thử nghiệm bảo mật phải diễn ra trong môi trường cô lập và được cho phép.

## 15. Các hiểu lầm thường gặp

**“Đặt nodeName là một loại node affinity cứng.”** Không. Affinity cứng vẫn để scheduler đánh giá; nodeName là gán đích trực tiếp.

**“nodeSelector luôn chọn đúng một node.”** Không. Nó khớp theo nhãn, có thể nhiều node cùng đạt.

**“nodeName được kiểm tra Filter trước khi kubelet chạy.”** Không trong luồng lựa chọn node của scheduler khi nodeName đã có từ đầu. Những kiểm soát ở API/kubelet vẫn áp dụng theo trách nhiệm của chúng.

**“nodeName giúp Pod thắng lỗi Insufficient cpu.”** Không an toàn. Nó có thể bypass quyết định Filter nhưng không cấp thêm CPU/RAM thực tế.

**“Pod có nodeName là đã Running.”** Sai. Nó có thể Pending vì node không tồn tại, runtime, image hoặc volume.

**“NoSchedule bảo vệ tuyệt đối node khỏi mọi Pod.”** Không. Taint NoSchedule được scheduler xử lý; cần admission và quyền phù hợp nếu không muốn người tạo Pod tự chỉ định node.

**“NoExecute cũng bị bỏ qua như NoSchedule.”** Sai. Cơ chế eviction của NoExecute vẫn có thể tác động tới Pod đã gán.

**“Nếu Pod có cả nodeName và nodeSelector, selector luôn được scheduler kiểm tra.”** Không khi scheduler bị bypass.

**“schedulerName là tên node.”** Sai. Đây là tên bộ lập lịch.

**“Hostname label chắc chắn bằng Node metadata.name.”** Không phải bảo đảm; phải đọc cả hai.

**“PodScheduled=True đồng nghĩa Ready.”** Sai. Kubelet, CNI/CSI, image và health còn ở phía sau.

**“Gán nodeName giúp PVC WaitForFirstConsumer bind nhanh hơn.”** Có thể ngược lại: bypass VolumeBinding làm PVC chờ mãi.

**“Hardcode nodeName trong Deployment giúp replica luôn ổn định.”** Nó làm Pod phụ thuộc vào một tên node; không tạo HA.

**“Thêm node sẽ sửa được Pod có nodeName trỏ sai tên.”** Node mới không tự làm Pod đổi `nodeName` sang tên khác.

## 16. Bài tập tự đánh giá

1. Pod A dùng `nodeSelector: {pool: batch}`, Pod B dùng `nodeName: worker-3`. Những điều kiện nào vẫn được scheduler xem xét cho Pod A nhưng không được dùng để chọn node cho Pod B?
2. Cả ba node đều có nhãn `pool=batch`. Vì sao Pod dùng nodeSelector có thể được đặt vào node khác nhau ở những thời điểm khác nhau?
3. Node `worker-1` có taint `dedicated=database:NoSchedule`. Một Pod không toleration nhưng có `nodeName: worker-1` có thể bị điều gì? Vì sao không nên dùng điều đó để vượt chính sách?
4. Taint `NoExecute` khác `NoSchedule` thế nào đối với Pod đã được gán trực tiếp?
5. Pod có `nodeName=worker-2` nhưng `ImagePullBackOff`. Đây là lỗi Filter/Score hay runtime? Cần đọc bằng chứng nào?
6. Pod có `nodeSelector` khớp đúng một node nhưng node đó thiếu CPU requests. Scheduler có thể đặt Pod lên node khác không khớp selector không? Nếu không, chuyện gì xảy ra?
7. Phân biệt `schedulerName` với `nodeName`. Khi một custom scheduler không chạy, Pod có thể hiện triệu chứng gì?
8. PVC dùng `WaitForFirstConsumer` và Pod hardcode `nodeName`. Vì sao PVC có thể `Pending`?
9. Nếu mục tiêu là “ưu tiên zone-a nhưng có thể chạy zone-b”, nên dùng required hay preferred affinity?
10. Pod được đặt trực tiếp lên node A mặc dù required Pod anti-affinity không cho hai replica cùng hostname. Điều gì đã bị bỏ qua trong cơ chế scheduler?
11. Vì sao việc thấy `spec.nodeName` trên Pod **không đủ** chứng minh scheduler đã chấm điểm node?
12. Trong Deployment có ba replica và `template.spec.nodeName=worker-x`, điều gì có thể xảy ra nếu worker-x được thay bằng node mới tên khác?
13. Khi phải giữ workload trên GPU node, vì sao nên sử dụng resource requests của device plugin và affinity thay vì chỉ `nodeName`?
14. Nếu Pod của bạn đã `Ready=True`, có thể kết luận node được scheduler chọn không? Tại sao?
15. Một người có quyền tạo Pod nhưng không được phép dùng node bảo vệ. Tổ chức cần lớp kiểm soát nào ngoài taint NoSchedule?
16. Hãy nêu những điều cần xác minh trước khi dùng nodeName trong một Pod thử nghiệm mà không ảnh hưởng hệ thống thật.

### Gợi ý đối chiếu

- **Câu 1:** requests, taints, hard affinity/selector, topology spread/anti-affinity, volume binding và các plugin Score.
- **Câu 2:** scheduler còn xét capacity, scores, topology và trạng thái cluster thay đổi.
- **Câu 3:** scheduler không Filter taint NoSchedule; Pod có thể được giao node trái ý định chính sách, nhưng kubelet/admission vẫn có thể từ chối vì lý do khác.
- **Câu 4:** NoExecute có thể evict Pod đang chạy/đã gán nếu không có toleration phù hợp.
- **Câu 5:** sau gán node; điều tra image/tag, registry, imagePullSecret và Pod Events.
- **Câu 6:** không; nodeSelector cứng. Pod chờ FailedScheduling cho tới khi có node phù hợp hoặc ràng buộc/capacity đổi.
- **Câu 7:** schedulerName chọn scheduler; nodeName chọn node. Scheduler tùy biến không hoạt động có thể làm Pod không có nodeName và Pending.
- **Câu 8:** việc gán PV/PVC có thể cần scheduler VolumeBinding phối hợp node topology; nodeName bypass quá trình đó.
- **Câu 9:** preferred affinity; required sẽ chặn zone khác.
- **Câu 10:** Filter hard anti-affinity/placement bị bypass.
- **Câu 11:** Pod có thể mang nodeName từ manifest hoặc được một binding component khác gán.
- **Câu 12:** controller vẫn tạo Pod có nodeName cũ; chúng có thể kẹt thay vì được phân bố lên node mới.
- **Câu 13:** scheduler hiểu tài nguyên thiết bị, constraints và node thay thế; hardcode tên máy không thay thế resource allocation.
- **Câu 14:** không; Pod direct nodeName cũng có thể chạy và Ready.
- **Câu 15:** RBAC/admission policy và node isolation phù hợp.
- **Câu 16:** context/namespace, Node name/Ready/taints, khả năng kéo image, tài nguyên, chính sách RBAC, rủi ro PVC, quyền sở hữu và bước cleanup.

## 17. Checklist trước khi triển khai workload có ràng buộc node

| Kiểm tra | Bằng chứng kỳ vọng |
| --- | --- |
| Đúng cluster và namespace | `kubectl config current-context`, dùng `-n` rõ ràng |
| Có thực sự cần nodeName không? | Mô tả tại sao selector/affinity không đáp ứng nhu cầu |
| Tên Node object chính xác | `kubectl get node TEN_NODE -o yaml`, không nhầm hostname label |
| Node khỏe và cho phép workload | Ready condition, taints, `spec.unschedulable` |
| Requests/limits phù hợp | `Allocatable`, `Allocated resources` và nhu cầu workload |
| Có ràng buộc hard nào bị bypass? | nodeSelector/affinity, taints, anti-affinity, topology spread |
| PVC/CSI phù hợp | `WaitForFirstConsumer`, PV nodeAffinity, zone, attach mode |
| Có device plugin/extended resource | Requests thiết bị và node capability rõ ràng |
| PodScheduled khác Ready | Theo dõi `spec.nodeName`, Conditions, Events, logs |
| Controller hỗ trợ failover | Deployment/StatefulSet/Job không phụ thuộc máy tĩnh tùy tiện |
| Node autoscaling vẫn có ý nghĩa | Không chặn scheduler tạo tín hiệu Pod unschedulable |
| RBAC/admission kiểm soát placement | Không cho principal ngoài phạm vi hardcode nodeName lên node nhạy cảm |
| Có phương án khôi phục | Sửa template, rollout, không ép sửa trực tiếp nodeName của Pod đã gán |
| Có kế hoạch dọn lab | Xóa Pod/namespace riêng, không chạm labels, taints, PVC của người khác |

## 18. Dọn dẹp bài thực hành

Trước khi dọn:

~~~bash
kubectl -n node-placement-lab get pods
kubectl -n node-placement-lab get pvc
kubectl -n node-placement-lab get events --sort-by=.lastTimestamp
~~~

Nếu namespace đang dùng chung, chỉ xóa **các Pod lab do chính bạn tạo**:

~~~bash
kubectl -n node-placement-lab delete pod selector-demo direct-demo no-match-selector --ignore-not-found
~~~

Chỉ khi `node-placement-lab` là namespace do bạn tạo riêng, đã kiểm tra **không có tài nguyên nào khác cần giữ**, mới xóa namespace:

~~~bash
kubectl delete namespace node-placement-lab
~~~

**Không xóa namespace có workload của người khác.** Không cần chỉnh sửa Node labels, taints, cordon/uncordon, PriorityClass hoặc storage của cluster. `kubectl get all` không liệt kê mọi loại đối tượng, nên không dùng nó làm bằng chứng duy nhất để xóa namespace.

## Ghi nhớ

**`spec.nodeName` chỉ định trực tiếp một Node object, khiến Pod bỏ qua bước lựa chọn node qua Filter/Score/Bind thông thường của scheduler; `nodeSelector` và node affinity mô tả ràng buộc hoặc ưu tiên để scheduler tự quyết định node phù hợp.** Gán thẳng node không tạo thêm CPU/RAM, không sửa node không khỏe và không bảo đảm volume/image/runtime hoạt động. Nó còn có thể bỏ qua hard constraints về taints `NoSchedule`, anti-affinity, topology spread và volume binding, đặc biệt nguy hiểm với PVC `WaitForFirstConsumer`. `schedulerName` chọn **bộ lập lịch**, không chọn node. Trong workload thật, hãy **ưu tiên khai báo đặc tính và tài nguyên node**, để Kubernetes điều phối theo trạng thái mong muốn; chỉ dùng nodeName cho trường hợp đặc biệt được kiểm soát, có kiểm chứng và phương án khôi phục rõ ràng.
