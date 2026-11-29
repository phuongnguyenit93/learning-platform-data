# Các bước lọc node, chấm điểm và gán Pod của scheduler

Khi tạo một Pod trong Kubernetes, bạn khai báo **trạng thái mong muốn**: container nào cần chạy, cần bao nhiêu CPU/bộ nhớ, có yêu cầu node, vùng địa lý, volume hay chính sách đặt gần/xa những Pod khác không. Kubernetes phải trả lời câu hỏi: **Pod này sẽ chạy trên node nào?**

Câu trả lời không đơn giản là chọn node còn nhiều CPU nhất. **kube-scheduler** phải tìm những node **thỏa các điều kiện bắt buộc**, sau đó so sánh các node hợp lệ bằng nhiều tiêu chí **ưu tiên**, cuối cùng **gán Pod cho node**. Chỉ sau đó kubelet ở node được chọn mới thực hiện các bước tạo sandbox, mount volume, kéo image và chạy container.

Bài học thuộc chương **Lập lịch Pod** của lộ trình Kubernetes, kết nối kiến thức Pod/Deployment/Service, networking, storage, scheduling, RBAC và autoscaling với hoạt động triển khai, giám sát và khắc phục sự cố workload. Trọng tâm là chuỗi **lọc (Filter) → chấm điểm (Score) → gán (Bind)** trong Scheduling Framework và cách sử dụng bằng chứng thực tế để tìm nguyên nhân Pod `Pending`.

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **Pod chưa được lập lịch**, **Pod đã được gán node** và **Pod đã sẵn sàng phục vụ**.
- Mô tả các pha chính của một chu kỳ lập lịch, từ hàng đợi tới `Filter`, `Score` và `Bind`.
- Nhận diện điều kiện **cứng** như requests, taints, node selector, required affinity, topology, PVC; phân biệt với điều kiện **mềm**.
- Hiểu cách scheduler cân nhắc điểm số, trọng số plugin và các ràng buộc triển khai thực tế.
- Quan sát `PodScheduled`, `spec.nodeName` và Events; thực hành chẩn đoán `FailedScheduling` mà **không thay đổi node production**.
- Xác định vấn đề nằm ở scheduler, admission, storage, image pull hay kubelet, tránh xử lý nhầm.

## 1. Scheduler đứng ở đâu trong kiến trúc Kubernetes?

Một Deployment yêu cầu ba replica nhưng không tự chọn node. Deployment controller quản lý ReplicaSet, ReplicaSet tạo Pod, scheduler quyết định **node phù hợp cho từng Pod chưa được gán**, sau đó kubelet trên node được chọn thực thi Pod.

~~~mermaid
flowchart TB
    U["Người dùng/CI áp dụng Deployment"] --> API["API server"]
    API --> D["Deployment controller"]
    D --> RS["ReplicaSet controller"]
    RS --> P["Pod chưa có spec.nodeName"]
    P --> S["kube-scheduler"]
    S --> F["Filter: node nào hợp lệ?"]
    F --> SC["Score: node nào ưu tiên?"]
    SC --> B["Bind Pod vào một node"]
    B --> K["kubelet trên node"]
    K --> R["Container runtime / CNI / CSI"]
    R --> C["Container chạy, probe kiểm tra"]
~~~

Điểm quan trọng:

- **API server** tiếp nhận và lưu trạng thái đối tượng, áp authentication/authorization/admission.
- **Controllers** cố tạo tài nguyên để đạt số replica hoặc điều kiện mong muốn.
- **Scheduler** chọn nơi đặt Pod, không trực tiếp chạy container.
- **Kubelet** trên node được gán thực hiện Pod spec, phối hợp container runtime, mạng và volume.
- **CNI/CSI** và các bộ điều khiển khác có thể làm Pod kẹt ở bước tạo container dù scheduler đã chọn được node.

Mặc định, một Pod không khai báo scheduler riêng thường được xử lý bởi scheduler tên `default-scheduler`. Nếu `spec.schedulerName` trỏ tới một scheduler khác, scheduler mặc định không tự nhận thay công việc đó.

### 1.1. Ba trạng thái dễ bị nhầm

| Tình trạng | Bằng chứng | Điều đã xảy ra | Điều chưa chắc xảy ra |
| --- | --- | --- | --- |
| **Chưa được gán node** | `spec.nodeName` rỗng; `PodScheduled=False` với reason phù hợp | Pod có trong API nhưng chưa tìm/gán node thành công | Container chưa chắc được tạo |
| **Đã được gán node** | `spec.nodeName` có giá trị; `PodScheduled=True` | Scheduler (hoặc cơ chế gán khác) đã chọn node | Image có thể chưa kéo, volume chưa mount, Pod chưa Ready |
| **Ready** | `Ready=True`, container readiness phù hợp | Pod đã đạt điều kiện sẵn sàng do kubelet/probes báo | Không tự chứng minh ứng dụng không lỗi nghiệp vụ |

Trong `kubectl get pod`, cột `STATUS` như `Pending`, `ContainerCreating`, `ImagePullBackOff` là thông tin tổng hợp hữu ích, nhưng không thể thay thế `spec.nodeName`, Pod Conditions và Events.

Một Pod có thể **Pending nhưng đã có nodeName** vì image pull hoặc mount volume lỗi. Khi đó tăng CPU hoặc sửa node affinity chưa chắc giải quyết được lỗi.

## 2. Từ Pod object đến hàng đợi scheduler

Khi một Pod được tạo và được scheduler xử lý theo cấu hình, điều kiện thông thường là Pod **chưa có `spec.nodeName`**. Scheduler quan sát Pod qua API/informer, lưu thông tin các node và Pod liên quan trong cache, rồi đưa Pod vào hàng đợi chờ lập lịch.

### 2.1. API admission xảy ra trước scheduler

Trước khi Pod tồn tại hợp lệ trong API, admission có thể áp chính sách:

- `ResourceQuota` giới hạn tài nguyên tổng trong namespace.
- `LimitRange` áp giá trị mặc định hoặc kiểm tra giới hạn tài nguyên.
- Pod Security Admission hoặc ValidatingAdmissionPolicy từ chối cấu hình không hợp lệ.
- Mutating admission có thể bổ sung sidecar, requests, scheduling constraints.
- RBAC có thể từ chối yêu cầu `create pods` ngay từ đầu.

**Nếu lệnh tạo Pod bị API từ chối**, không có Pod mới để scheduler lọc/chấm điểm. Phải xử lý lỗi admission/RBAC trước, không điều tra `FailedScheduling` trên một object chưa tồn tại.

### 2.2. QueueSort, backoff và unschedulable Pods

Scheduler không nhất thiết xử lý Pod theo thứ tự thời gian tạo đơn giản. Scheduling Framework có phần mở rộng **`QueueSort`**; độ ưu tiên Pod và chiến lược hàng đợi có thể ảnh hưởng thứ tự.

Một Pod không chọn được node có thể được đưa vào cơ chế **unschedulable/backoff**, rồi được thử lại khi có thay đổi đáng quan tâm như node mới, Pod khác bị xóa, ràng buộc cập nhật hoặc đến thời điểm retry.

Do đó:

- Pod `Pending` không có nghĩa scheduler đã bỏ quên nó.
- Một Pod có priority cao có thể được xét trước Pod priority thấp, nhưng vẫn phải thỏa ràng buộc.
- Việc có thêm node phù hợp có thể giúp Pod được lập lịch **không cần xóa/tạo lại Pod**.
- Việc scheduler retry không đồng nghĩa ràng buộc cứng sai sẽ tự biến mất.

Trong một số phiên bản và cấu hình, **`spec.schedulingGates`** có thể giữ Pod ngoài quá trình xét lịch thông thường cho tới khi gate được gỡ. Pod bị gating không nên bị chẩn đoán giống Pod đã qua `Filter` và không có node phù hợp.

### 2.3. Chu kỳ lập lịch và chu kỳ gán

Kubernetes Scheduling Framework phân biệt phần **scheduling cycle** để tìm node và phần **binding cycle** để hoàn tất gán Pod.

~~~text
Pod chưa được gán node
    |
    v
Hàng đợi (QueueSort)
    |
    v
Scheduling cycle:
  PreFilter → Filter → PostFilter (nếu không tìm được node)
                  |
           Có node hợp lệ
                  |
          PreScore → Score
                  |
          Chọn node ưu tiên
    |
    v
Binding cycle:
  Reserve → Permit → PreBind → Bind → PostBind
              |
          Kubelet thực thi
~~~

Đây là sơ đồ khái niệm; các plugin có thể không được bật ở mọi extension point, và có đường lỗi/rollback đặc biệt. Không nên diễn giải rằng mọi Pod nhất thiết được gọi qua mọi plugin liệt kê.

## 3. Bước Filter: loại các node không đáp ứng điều kiện bắt buộc

**Filter** là bước xác định node có **khả thi (feasible)** cho Pod hay không. Nếu một điều kiện bắt buộc không đạt, node không đi tiếp vào nhóm ứng viên để chấm điểm.

Ví dụ cluster có bốn node:

| Node | CPU allocatable còn theo **requests** | Nhãn và ràng buộc | Kết quả cho Pod yêu cầu 1 CPU + zone A |
| --- | --- | --- | --- |
| node-a | 2 CPU | `zone=A`, cho phép Pod thường | **Đạt Filter** |
| node-b | 0,5 CPU | `zone=A` | **Loại** vì không đủ CPU requests |
| node-c | 4 CPU | `zone=B` | **Loại** vì không đúng zone bắt buộc |
| node-d | 8 CPU | `zone=A` nhưng có taint `dedicated=system:NoSchedule` | **Loại** nếu Pod không toleration tương ứng |

Trong tình huống này scheduler có thể chọn node-a ngay cả khi node-c hoặc node-d có nhiều CPU hơn. **Node điểm cao không thể thắng một điều kiện hard constraint đã bị vi phạm.**

### 3.1. Các nhóm ràng buộc Filter thường gặp

| Nhóm | Ví dụ cấu hình hoặc hiện tượng | Vì sao node bị loại? |
| --- | --- | --- |
| Tài nguyên | `resources.requests.cpu/memory`, ephemeral storage, số Pod tối đa | Node không còn đủ **allocatable trừ requests đã tính** |
| Node selector | `nodeSelector: {disktype: ssd}` | Node không có nhãn tương ứng |
| Node affinity bắt buộc | `requiredDuringSchedulingIgnoredDuringExecution` | Node không thỏa biểu thức chọn nhãn |
| Taint và toleration | Node có `NoSchedule` mà Pod không toleration | Chính sách placement không cho chọn node |
| Pod affinity/anti-affinity bắt buộc | Yêu cầu đặt gần/xa Pod khác trong topology domain | Node không thỏa điều kiện nhóm Pod và labels |
| Topology spread bắt buộc | `whenUnsatisfiable: DoNotSchedule` | Đặt vào node làm vi phạm độ lệch spread |
| Volume/storage | PVC, PV node affinity, StorageClass topology | Volume không thể dùng với node hoặc chưa đáp ứng binding |
| Node condition/schedulability | Node `Unschedulable`, `NotReady`, điều kiện/tải do taint phản ánh | Node không thích hợp nhận Pod mới theo cơ chế liên quan |
| Host port | Pod yêu cầu `hostPort` đã bị chiếm trên node | Xung đột tài nguyên cổng host theo scheduler |

Danh sách không cố định cho mọi phiên bản/profiles. Scheduling Framework tổ chức kiểm tra bằng plugin; cluster có thể bật/tắt hoặc thay plugin, nhưng **ý tưởng hard constraints loại node trước khi Score** vẫn là nền tảng.

### 3.2. Filter đánh giá CPU và memory bằng requests, không bằng biểu đồ usage tức thời

Scheduler mặc định chủ yếu dựa vào **resource requests** và lượng tài nguyên đã được phân bổ theo requests trên node, thay vì chỉ nhìn CPU/RAM sử dụng trong vài giây gần nhất.

Ví dụ node có 4 CPU allocatable:

~~~text
Node allocatable CPU:              4000m
Requests của Pod đã được tính:     3500m
Pod mới yêu cầu:                    800m
Tổng requests nếu gán Pod:         4300m

4300m > 4000m → node không đủ điều kiện CPU.
~~~

Ngay cả khi `kubectl top node` cho thấy CPU thực tế mới dùng 15%, node vẫn có thể bị Filter loại vì requests đã vượt khả năng cấp phát theo mô hình scheduler.

Ngược lại, node được chấp nhận về requests vẫn có thể **thiếu tài nguyên runtime** nếu nhiều ứng dụng vượt requests, dùng bộ nhớ vượt dự báo hoặc node có tải đột biến. Filter không cam kết Pod sẽ không bị OOM, eviction hoặc throttling.

**Resources limits khác requests:** CPU limit ảnh hưởng cơ chế giới hạn runtime; memory limit có thể dẫn tới OOM kill. Scheduler không đơn thuần dùng `limits` để xếp Pod, nhưng nếu container chỉ khai báo limit mà không khai báo request và không bị admission thay đổi, Kubernetes có thể sử dụng limit như request tương ứng khi áp mặc định. Phải kiểm tra **Pod spec sau admission**, không chỉ YAML gốc.

### 3.3. Requests của init container và Pod overhead

Pod có init container cũng tiêu thụ tài nguyên được scheduler tính đến. Với mô hình init container thông thường, yêu cầu hiệu dụng cho mỗi loại tài nguyên có thể xét **mức lớn nhất** giữa tổng requests của app containers và requests của init container chạy tuần tự; Pod overhead cũng có thể được tính nếu RuntimeClass phù hợp.

Các cơ chế native sidecar dùng init container restartable có quy tắc tính khác, nên đừng cộng/trừ đơn giản khi có sidecar hiện đại. Muốn điều tra thiếu tài nguyên, đọc Pod spec đã được API lưu và Events, thay vì chỉ cộng requests của container chính.

### 3.4. Node selector: điều kiện cứng, không phải điểm ưu tiên

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/arch: amd64
~~~

Pod trên chỉ xét các node có nhãn `kubernetes.io/arch=amd64`. Nếu tất cả node đều `arm64`, scheduler không có node hợp lệ. Tăng `progressDeadlineSeconds` của Deployment hay restart Pod **không sửa được** nhãn/kiến trúc không khớp.

**Không tự gắn nhãn node để “làm cho lab chạy được”** trên cluster dùng chung. Nhãn placement có thể được nhiều workload dùng; thay đổi nó có thể chuyển hướng lịch của Pod khác.

### 3.5. Required node affinity: nhiều biểu thức hơn nodeSelector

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
              - key: kubernetes.io/arch
                operator: In
                values: ["amd64"]
~~~

Trong **một** `nodeSelectorTerm`, các `matchExpressions` được kết hợp như **AND**. Có nhiều `nodeSelectorTerms` thì có thể hiểu theo logic **OR** giữa các term. Node phải thỏa ràng buộc hard của Pod nếu scheduler định chọn node đó.

Hậu tố `IgnoredDuringExecution` nghĩa là sau khi Pod đã được gán/chạy, một thay đổi nhãn node **thông thường không tự đẩy Pod đi ngay** chỉ vì required affinity trước đó không còn đúng. Nó **không** có nghĩa scheduler bỏ qua ràng buộc khi chọn node.

### 3.6. Taints và tolerations

Một node có thể có taint `dedicated=system:NoSchedule`. Pod không có toleration phù hợp sẽ không được scheduler đặt lên node đó trong cách xét bình thường.

~~~yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: system
      effect: NoSchedule
~~~

**Toleration chỉ cho phép xét node có taint, không bắt scheduler phải chọn node đó.** Nếu muốn Pod bắt buộc chạy trên một nhóm node, thường kết hợp với node affinity/nodeSelector phù hợp.

| Taint effect | Tác động điển hình |
| --- | --- |
| `NoSchedule` | Pod không toleration bị loại khỏi lịch trên node đó |
| `PreferNoSchedule` | Ưu tiên **tránh** node, không phải ràng buộc tuyệt đối |
| `NoExecute` | Có thể ảnh hưởng cả Pod đã chạy; Pod không toleration phù hợp có thể bị evict |

Việc taint/toleration có được xử lý theo các plugin cụ thể và điều kiện node vẫn phụ thuộc cấu hình cluster. Không dùng toleration rộng kiểu `operator: Exists` cho mọi taint chỉ để giải quyết Pending mà chưa hiểu hậu quả về node được bảo vệ.

## 4. Pod affinity, anti-affinity và topology spread trong bước Filter

Scheduler còn phải xét **mối quan hệ giữa Pod mới với Pod đang tồn tại** và topology của node.

### 4.1. Pod affinity: muốn ở gần nhóm Pod khác

Ví dụ workload cần chạy cùng zone với những Pod mang nhãn `app=cache`:

~~~yaml
affinity:
  podAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: cache
        topologyKey: topology.kubernetes.io/zone
~~~

Điều kiện này có thể buộc Pod ở cùng topology domain (zone) với ít nhất một Pod phù hợp, tùy namespace selector/label và tình trạng thực tế. Nếu không có Pod `app=cache` phù hợp, yêu cầu cứng có thể khiến Pod chờ lập lịch.

### 4.2. Pod anti-affinity: tránh đặt cùng failure domain

Ví dụ:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: payment-api
        topologyKey: kubernetes.io/hostname
~~~

Mục tiêu là không đặt hai Pod `app=payment-api` cùng một hostname domain trong phạm vi match có hiệu lực. Nếu bạn yêu cầu ba replica nhưng cluster chỉ có hai node phù hợp, replica thứ ba có thể `Pending`. Đây có thể là **hành vi đúng của chính sách chống dồn Pod**, không phải scheduler treo.

### 4.3. Topology spread constraints

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: payment-api
~~~

Với `whenUnsatisfiable: DoNotSchedule`, scheduler coi độ lệch phân bố theo các topology domain hợp lệ là ràng buộc cứng. Với `ScheduleAnyway`, ràng buộc chuyển sang tín hiệu **ưu tiên khi chấm điểm**, không buộc mọi Pod phải cân bằng tuyệt đối.

Độ lệch `maxSkew` và tập domain đủ điều kiện còn phụ thuộc `minDomains`, node affinity policy, taints policy và phiên bản/feature của cluster. Không nên tự suy luận kết quả chỉ từ đếm tổng node; hãy quan sát labels, existing Pods và scheduler Events.

### 4.4. Storage topology có thể quyết định node hợp lệ

Một Pod dùng PVC có thể bị giới hạn node bởi:

- `PersistentVolume.spec.nodeAffinity`, đặc biệt với local PV.
- StorageClass topology/allowedTopologies và thông số CSI driver.
- Access mode, điều kiện attach/multi-attach và việc volume đang gắn nơi khác.
- `volumeBindingMode: Immediate` so với `WaitForFirstConsumer`.

Với **`WaitForFirstConsumer`**, quá trình chọn/bind volume có thể phối hợp với scheduler để lựa chọn node phù hợp cả **Pod constraints và storage topology**. PVC `Pending` ngay sau khi tạo không nhất thiết là lỗi nếu chưa có Pod sử dụng; nhưng Pod chờ lâu vẫn cần đọc Events để biết vì sao không thể chọn node/volume.

**PVC `Bound` cũng không cam kết kubelet mount thành công.** Nếu Pod đã có `spec.nodeName` nhưng `ContainerCreating` với `FailedMount`, đó có thể là lỗi tại bước gắn/mount hoặc CSI trên node sau khi scheduler đã gán Pod.

## 5. Filter không tìm thấy node: PostFilter và preemption

Nếu **không có node khả thi**, scheduler có thể chạy phần mở rộng `PostFilter`. Một cơ chế được sử dụng là **preemption**: trong điều kiện phù hợp, Pod có độ ưu tiên cao có thể khiến một số Pod ưu tiên thấp bị loại để giải phóng tài nguyên và đạt scheduling constraints.

Điều đó **không** có nghĩa mọi Pod Pending đều có thể được chữa bằng preemption.

| Nguyên nhân không thể schedule | Preemption có thể giúp? | Vì sao |
| --- | --- | --- |
| Node thiếu CPU requests do Pod ưu tiên thấp | **Có thể** | Evict Pod ưu tiên thấp giúp giải phóng requests trên node |
| Tất cả node sai `nodeSelector` | **Không** | Xóa Pod khác không thay đổi nhãn node |
| Pod không toleration taint `NoSchedule` | **Không** | Preemption không loại bỏ taint |
| Không có node đúng architecture | **Không** | Phải có node phù hợp hoặc sửa workload |
| Ràng buộc anti-affinity với Pod ưu tiên thấp | **Có thể**, tùy ngữ nghĩa và lựa chọn nạn nhân | Cần đảm bảo kết quả vẫn thỏa ràng buộc |
| PVC chỉ gắn được một zone không có node hợp lệ | Thường **không đủ** | Vấn đề topology/storage không đơn giản là thiếu requests |

### 5.1. PriorityClass và preemptionPolicy

`PriorityClass` có thể gán số priority cho Pod. Scheduler dùng priority trong việc xét hàng đợi và khả năng preemption. Pod có `preemptionPolicy: Never` có thể vẫn được ưu tiên xét lịch theo priority nhưng **không chủ động preempt** các Pod khác theo cơ chế mặc định.

Preemption **không phải lệnh “nhường node ngay lập tức”**: Pod nạn nhân cần được kết thúc; Pod khác có thể giành tài nguyên khi node trống; ràng buộc có thể thay đổi; kubelet có thể chậm. Scheduler có thể chỉ báo rằng preemption đang được xem xét.

PodDisruptionBudget được scheduler cân nhắc khi chọn nạn nhân trong những tình huống preemption hỗ trợ, nhưng **không nên xem PDB như bảo đảm tuyệt đối ngăn mọi preemption**. Quy tắc eviction thông thường và preemption có thể khác nhau.

Không tăng priority hoặc tạo PriorityClass đặc quyền trong lab nếu chưa được quản trị viên phê duyệt; đây là chính sách toàn cluster có thể ảnh hưởng workload khác.

## 6. Bước Score: so sánh những node đã vượt Filter

Sau khi có các node hợp lệ, scheduler tính **điểm ưu tiên**. Scheduling Framework dùng nhiều **Score plugins**, mỗi plugin đánh giá một khía cạnh, có thể chuẩn hóa điểm, rồi tổng hợp theo trọng số của scheduler profile.

Các yếu tố phổ biến:

- Sử dụng requests/tỷ lệ phân bổ CPU và memory để ưu tiên phân bố hoặc gom tài nguyên theo chiến lược cấu hình.
- **Preferred node affinity**: node phù hợp hơn với nhãn ưu tiên có thể được cộng điểm.
- **Preferred pod affinity/anti-affinity**: ưu tiên đặt gần hoặc xa những Pod tương ứng.
- **Topology spread dạng mềm**: ưu tiên giảm độ lệch phân bố.
- **Taint `PreferNoSchedule`**: có thể bị giảm ưu tiên.
- **Image locality** và những plugin được bật trong scheduler profile.
- Những plugin tùy biến của tổ chức, nếu có.

### 6.1. Preferred không phải required

Ví dụ ưu tiên node có nhãn `workload-tier=general` nhưng vẫn cho phép node khác:

~~~yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 70
        preference:
          matchExpressions:
            - key: workload-tier
              operator: In
              values: ["general"]
~~~

`weight: 70` ở đây là **trọng số của một preferred scheduling term**, không có nghĩa node được cộng **đúng 70 điểm cuối cùng**. Plugin có thể tính tổng các term rồi chuẩn hóa, sau đó scheduler lại kết hợp điểm từ nhiều plugin với trọng số cấu hình riêng.

Node không có nhãn `workload-tier=general` **vẫn có thể được chọn**, miễn nó vượt các ràng buộc Filter.

### 6.2. Ví dụ tính điểm mang tính minh họa

Giả sử ba node A, B, C đều qua Filter. Để dễ hiểu, ta giả định scheduler profile có **chỉ ba nhóm điểm** và trọng số riêng:

| Node | Điểm phân bổ tài nguyên | Điểm node affinity | Điểm topology spread |
| --- | ---: | ---: | ---: |
| A | 80 | 30 | 60 |
| B | 55 | 100 | 90 |
| C | 95 | 0 | 50 |

Giả sử trọng số nhóm tương ứng là `2`, `1` và `1`:

\[
Score(node)=2 \times ResourceScore+1 \times AffinityScore+1 \times SpreadScore
\]

| Node | Điểm tổng giả định | Kết quả |
| --- | ---: | --- |
| A | `2×80+30+60=250` | Thấp hơn B |
| B | `2×55+100+90=300` | Cao nhất |
| C | `2×95+0+50=240` | Thấp hơn A và B |

Theo **mô hình giả định**, scheduler chọn **node B**, dù C có điểm tài nguyên cao nhất. Các con số này **không phải công thức mặc định cố định của Kubernetes**; plugin và trọng số cụ thể phụ thuộc phiên bản và cấu hình scheduler.

### 6.3. Một node có thể thắng điểm dù không có nhiều CPU trống nhất

Scheduler có thể cân bằng nhiều mục tiêu: tránh dồn replica vào một node, khuyến khích locality, tận dụng image đã có hoặc sử dụng tài nguyên có hiệu quả. Vì vậy cách đoán “Pod luôn chạy vào node có usage thấp nhất” là không chính xác.

**`kubectl top node` không phải bảng điểm của scheduler.** Metrics-server báo usage quan sát; Filter và nhiều Score plugin chủ yếu dựa trên requests, Pod/node labels, topology và cache trạng thái điều khiển. Chỉ khi bạn biết scheduler profile đang chạy và dữ liệu đầu vào của từng plugin mới có thể giải thích đầy đủ vì sao một node được chọn.

### 6.4. NormalizeScore, plugin weights và tie-breaking

Score plugin có thể trả điểm trong miền xác định, đồng thời có `NormalizeScore` để chuẩn hóa. Scheduler kết hợp các điểm theo trọng số plugin được cấu hình, và chọn một node đứng đầu theo thuật toán triển khai.

Nếu nhiều node có điểm tổng tương đương, không nên viết ứng dụng phụ thuộc vào **một thứ tự hostname cố định** để giải quyết tie. Quyết định cuối có thể thay đổi qua phiên bản, cấu hình hoặc trạng thái cluster; đây không phải API guarantee cho phân bố workload.

## 7. Từ Score đến Bind: chọn node không phải là khởi chạy Pod

Sau khi chọn node, scheduler thực hiện phần **binding cycle**, nơi có thể có các extension point:

| Bước | Mục tiêu | Ví dụ rủi ro hoặc hành vi |
| --- | --- | --- |
| `Reserve` | Đánh dấu tài nguyên lựa chọn là đã được dự trù trong cache scheduler | Tránh hai chu kỳ đồng thời dùng cùng một tài nguyên logic theo cách không kiểm soát |
| `Permit` | Cho phép, từ chối hoặc yêu cầu chờ trước khi bind | Plugin/gang scheduling có thể giữ Pod chờ một điều kiện |
| `PreBind` | Thực hiện chuẩn bị cần thiết trước khi hoàn tất bind | Volume binding hoặc tích hợp plugin có thể thất bại |
| `Bind` | Gửi yêu cầu gán Pod cho node được chọn qua API | Binding có thể thất bại nếu trạng thái thay đổi/xung đột |
| `PostBind` | Thực thi hook/thông tin sau bind khi phù hợp | Có thể ghi nhận hoặc hậu xử lý |
| `Unreserve` | Hoàn tác dự trù khi binding cycle thất bại sau Reserve | Giải phóng trạng thái đã dự trù trước đó |

Các extension point cho phép các plugin phối hợp với scheduler. Không phải tất cả đều thực hiện công việc thấy được ở mọi cluster.

### 7.1. Bind thay đổi điều gì trong Pod?

Khi binding thành công, Pod được gán node và `spec.nodeName` có tên node.

~~~text
Trước bind:
  Pod: api-7d8f...
  spec.nodeName: (rỗng)
  PodScheduled: False/Unknown tùy giai đoạn

Sau bind:
  Pod: api-7d8f...
  spec.nodeName: worker-2
  PodScheduled: True
~~~

Sau bind, kubelet tại node `worker-2` mới cố:

1. Tạo hoặc chuẩn bị sandbox Pod và networking theo CNI.
2. Gắn/mount volume qua kubelet/CSI và các plugin lưu trữ liên quan.
3. Kéo image nếu cần và khởi chạy container qua runtime.
4. Chạy startup, readiness, liveness probes theo cấu hình.
5. Báo Pod/Container status cho API server.

**`PodScheduled=True` không cam kết `Ready=True`.** Nó chỉ thể hiện Pod đã được gán node.

### 7.2. Vì sao Pod có nodeName vẫn Pending?

Ví dụ:

~~~text
PodScheduled: True
spec.nodeName: worker-2
Pod phase: Pending
Container state: Waiting
Reason: ImagePullBackOff
~~~

Scheduler đã làm xong công việc chính của nó. Lỗi hiện tại thuộc pull image/registry/credentials/network của node. Xóa nhãn node hoặc tăng priority sẽ không sửa image tag không tồn tại.

Tương tự, `FailedMount` sau khi đã gán node thường cần điều tra CSI, PV/PVC, permission hoặc backend storage.

### 7.3. Tạo Pod có spec.nodeName thủ công sẽ ra sao?

Có thể thấy manifest khai báo thẳng:

~~~yaml
spec:
  nodeName: worker-2
~~~

Khi `spec.nodeName` đã được đặt, Pod thường **bỏ qua quá trình lựa chọn node của scheduler mặc định**. Đây không phải cách ưu tiên node theo Score; nó bypass phần lớn quyết định Filter/Score/Binder của scheduler.

**Không dùng `nodeName` để chữa Pending một cách tùy tiện**: bạn có thể gán Pod tới node không đủ tài nguyên/không phù hợp, bỏ qua logic quản lý topology của scheduler và đối mặt lỗi runtime hoặc bảo mật. Nếu muốn hard/soft placement, dùng `nodeSelector`, node affinity, taints/tolerations và topology constraints đúng ngữ nghĩa.

## 8. Scheduling Framework: luồng đầy đủ và xử lý lỗi

Để liên hệ các khái niệm, xem chuỗi tổng quát:

~~~mermaid
flowchart TD
    A["Pod không có nodeName"] --> Q["Hàng đợi / QueueSort"]
    Q --> PF["PreFilter"]
    PF --> F["Filter từng node"]
    F --> D{"Còn node khả thi?"}
    D -->|Không| POST["PostFilter / preemption nếu phù hợp"]
    POST --> RET["Unschedulable/backoff/retry"]
    RET --> Q
    D -->|Có| PS["PreScore"]
    PS --> S["Score + NormalizeScore"]
    S --> PICK["Chọn node"]
    PICK --> RES["Reserve"]
    RES --> PER["Permit"]
    PER --> PB["PreBind"]
    PB --> B["Bind"]
    B --> DONE["PostBind / PodScheduled"]
    DONE --> K["Kubelet thực thi"]
    PER -->|Thất bại/từ chối| UN["Unreserve"]
    PB -->|Thất bại| UN
    B -->|Thất bại| UN
    UN --> RET
~~~

Đây là sơ đồ **học thuật hóa**, không phải biểu diễn mọi nhánh triển khai từng phiên bản. Một số bước có thể bị skip, có cơ chế retry đặc biệt, và queueing hints/events có thể thay đổi giữa các phiên bản. Các ý bất biến để chẩn đoán:

- **Filter thất bại:** chưa có node nào phù hợp.
- **Score:** so sánh node đã đủ điều kiện, không làm một node không hợp lệ trở nên hợp lệ.
- **Reserve/Permit/PreBind/Bind thất bại:** Pod đã có ứng viên nhưng chưa hoàn tất gán; cần xem scheduler Events/log/volume state.
- **Đã Bind:** các lỗi container/volume tiếp theo phần lớn thuộc kubelet và các thành phần sau scheduling.

### 8.1. Một chu kỳ scheduling có thể chọn node nhưng binding vẫn lỗi

Trạng thái cluster thay đổi liên tục. Giữa lúc scheduler chấm điểm và API ghi binding, một tài nguyên có thể biến đổi, plugin có thể từ chối, Pod có thể đã bị xóa hoặc một bước volume binding gặp lỗi.

Scheduler có cơ chế hoàn tác dự trù và thử lại khi phù hợp. Vì vậy khi nhìn thấy Event liên quan `FailedScheduling`, cần đọc **message hiện tại và lịch sử liên quan**, không chỉ suy luận “node thiếu CPU”.

### 8.2. Nhiều scheduler và scheduler profile

Một Pod có thể chỉ định:

~~~yaml
spec:
  schedulerName: default-scheduler
~~~

Trên các cluster có nhiều scheduler, Pod trỏ tới `schedulerName` của scheduler khác sẽ do scheduler tương ứng xử lý. Nếu scheduler đó **không chạy** hoặc cấu hình sai, Pod có thể nằm Pending dù node đủ tài nguyên. Scheduling Framework hỗ trợ nhiều **profiles**/plugin weights và cấu hình; quy tắc Score có thể khác nhau giữa môi trường.

Không tự thay `schedulerName` của workload production để thử nghiệm khi chưa hiểu scheduler được tổ chức quản lý và các policy liên quan.

## 9. Thực hành 1: theo dõi một Pod được lập lịch thành công

Lab chạy trong **namespace thử nghiệm**, không sửa nhãn/taint/cordon của node. Chỉ cần cluster có ít nhất một node cho phép Pod thông thường, đủ requests và có thể tải image `busybox:1.36` (hoặc mirror được quản trị viên chấp thuận).

### 9.1. Preflight

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get namespace scheduling-lab
~~~

Lệnh đọc namespace có thể trả `NotFound`. Chỉ tạo namespace `scheduling-lab` nếu bạn sở hữu tên này hoặc đang làm trên cluster lab riêng. Nếu thiếu quyền tạo Namespace, hãy dùng namespace được cấp riêng và thay tên trong mọi lệnh tiếp theo.

~~~bash
kubectl create namespace scheduling-lab
kubectl auth can-i create pods -n scheduling-lab
kubectl auth can-i get pods -n scheduling-lab
kubectl auth can-i delete pods -n scheduling-lab
kubectl auth can-i create pods/exec -n scheduling-lab
~~~

Nếu `create pods` hoặc quyền đọc bị `no`, không nên tự tăng quyền. Kết quả `auth can-i` cũng không thay thế admission; cluster có thể có policy riêng chặn image hoặc yêu cầu securityContext.

### 9.2. Tạo manifest Pod dễ quan sát

Lưu tệp `pod-scheduled.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduled-demo
  labels:
    app: scheduling-demo
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo scheduler-lab-started; sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Trong Pod này không có `nodeSelector` hoặc affinity riêng. Scheduler tự chọn một node đáp ứng điều kiện thông thường, nhưng **không có bảo đảm** Pod sẽ chạy lên node có CPU usage thấp nhất.

Áp dụng:

~~~bash
kubectl -n scheduling-lab apply -f pod-scheduled.yaml
kubectl -n scheduling-lab get pod scheduled-demo -o wide
kubectl -n scheduling-lab describe pod scheduled-demo
~~~

### 9.3. Quan sát dấu mốc gán node

~~~bash
kubectl -n scheduling-lab get pod scheduled-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n scheduling-lab get pod scheduled-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
kubectl -n scheduling-lab get pod scheduled-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].reason}{"\n"}'
kubectl -n scheduling-lab get events --sort-by=.lastTimestamp
~~~

Đối với PowerShell, hãy đặt mỗi lệnh `kubectl ... -o jsonpath=...` trên **một dòng** thay vì dùng `\` nối dòng của Bash.

Khi scheduler gán thành công, `spec.nodeName` sẽ có tên node, condition `PodScheduled` thường là `True`. Lệnh sau chờ trạng thái ứng dụng:

~~~bash
kubectl -n scheduling-lab wait --for=condition=Ready pod/scheduled-demo --timeout=120s
kubectl -n scheduling-lab get pod scheduled-demo -o wide
kubectl -n scheduling-lab logs scheduled-demo
~~~

**PASS:** Pod có nodeName và Ready, log in `scheduler-lab-started`. Nếu Pod đã có nodeName nhưng chờ `ImagePullBackOff`, hãy ghi nhận **Scheduling PASS, Runtime BLOCKED**; sự cố image registry không chứng minh Filter/Score sai.

### 9.4. Xem requests của node nhưng không suy diễn điểm Score

Để xem khả năng phân bổ tài nguyên:

~~~bash
kubectl describe nodes
~~~

Các khối `Allocatable` và `Allocated resources` giúp thấy requests/limits và điều kiện node. Với cluster lớn, lọc một node cụ thể bằng `kubectl describe node TEN_NODE`.

Không dựa vào thứ tự node trong `kubectl get nodes` hoặc một giá trị `kubectl top nodes` để kết luận scheduler đã chấm bao nhiêu điểm cho từng node. Nếu cần biết plugin profile/trọng số chính xác, cần cấu hình và log/metrics scheduler do đội quản trị cung cấp.

## 10. Thực hành 2: dùng nodeSelector bắt buộc để quan sát FailedScheduling

Bài tập này **không thay đổi bất kỳ nhãn node nào**. Ta cố tình yêu cầu một nhãn hiếm không có trong cluster; scheduler sẽ không chọn được node và Pod `Pending`. Trước khi chạy, kiểm tra để chắc chắn node trong cluster **không có** nhãn/value đã chọn.

### 10.1. Xác nhận selector dùng cho lab chưa xuất hiện

~~~bash
kubectl get nodes -l training.example.com/scheduling-lesson=never-present
~~~

**Kỳ vọng:** `No resources found`. Nếu bất kỳ node nào khớp, **không dùng giá trị này**; đổi value thành chuỗi lab riêng đã xác minh là không tồn tại. Đừng xóa/sửa label node để tạo tình huống Pending.

### 10.2. Pod có ràng buộc không thể thỏa

Lưu tệp `pod-unschedulable.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: unschedulable-demo
  labels:
    app: scheduling-demo
spec:
  nodeSelector:
    training.example.com/scheduling-lesson: never-present
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo should-not-run; sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Áp dụng trên namespace lab:

~~~bash
kubectl -n scheduling-lab apply -f pod-unschedulable.yaml
kubectl -n scheduling-lab get pod unschedulable-demo -o wide
kubectl -n scheduling-lab describe pod unschedulable-demo
~~~

### 10.3. Xác minh Filter loại mọi node

~~~bash
kubectl -n scheduling-lab get pod unschedulable-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n scheduling-lab get pod unschedulable-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].reason}{"\n"}'
kubectl -n scheduling-lab get pod unschedulable-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].message}{"\n"}'
kubectl -n scheduling-lab get events --sort-by=.lastTimestamp
~~~

**Kỳ vọng:**

- `spec.nodeName` còn rỗng.
- Pod chưa `PodScheduled=True`; reason có thể là `Unschedulable`.
- `describe pod` có Event `FailedScheduling` nêu không có node phù hợp, có thể chứa thông điệp kiểu `node(s) didn't match Pod's node affinity/selector`.
- Không có log `should-not-run`, vì container chưa được scheduler giao cho kubelet để chạy.

Thông điệp Event có thể khác nhau theo Kubernetes version, số node và ràng buộc khác đang tồn tại. Mục tiêu là nhận diện **nguyên nhân selector không khớp**, không đòi chuỗi lỗi phải giống hệt ví dụ.

**Không phải lỗi plugin Score:** vì không còn node khả thi sau Filter, scheduler **chưa có tập ứng viên để chấm điểm**. Tăng trọng số preferred affinity, xóa Pod cũ hoặc nâng priority không biến node thiếu nhãn thành node phù hợp.

### 10.4. Khôi phục lab mà không sửa node

Thay vì gắn nhãn lên node thật, xóa Pod demo không thể schedule và tạo Pod hợp lệ đã dùng ở lab 1:

~~~bash
kubectl -n scheduling-lab delete pod unschedulable-demo --ignore-not-found
kubectl -n scheduling-lab get pods
~~~

Làm như vậy giữ nguyên trạng thái node cho các workload khác. Trong production, để sửa selector sai, hãy thay đổi **Pod template ở Deployment/StatefulSet/Job** và rollout có kiểm soát; sửa một Pod được controller tạo thường không phải nguồn cấu hình lâu dài.

## 11. Thực hành bổ sung: preferred node affinity không bảo đảm một node cụ thể

Nếu cluster của bạn có ít nhất hai node có thể scheduling và đã xác định nhãn phân biệt, có thể thực hành **ưu tiên mềm**. Không cần thêm label: dùng nhãn hostname có sẵn `kubernetes.io/hostname`.

### 11.1. Chọn hostname mục tiêu từ kết quả thực tế

~~~bash
kubectl get nodes -L kubernetes.io/hostname
~~~

Chọn một giá trị hostname có thật trong cụm của bạn để thay `TEN_HOSTNAME`. Ví dụ sau là **mảnh Pod spec minh họa**, chưa phải Pod hoàn chỉnh:

~~~yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - TEN_HOSTNAME
~~~

Nếu có hai node hợp lệ, một node khớp preferred hostname có thể được ưu tiên. Nhưng nếu node đó không vượt `Filter` (thiếu CPU, bị taint, ràng buộc volume sai), scheduler có thể chọn node khác. Ngay cả khi cả hai đều hợp lệ, kết quả còn phụ thuộc các **Score plugins khác**; `weight: 80` không phải bảo đảm tuyệt đối.

### 11.2. Không nên dựa trên một lần đặt Pod

Chạy một Pod duy nhất rồi thấy nó lên node yêu thích **không chứng minh** preferred affinity luôn chi phối mọi lựa chọn. Để đánh giá hành vi, cần hiểu profile plugin, trọng số, node labels, requests của các Pod khác và biến động cluster. Trong lab chỉ nên xem đây là **quan sát cơ chế ưu tiên**, không phải benchmark về thuật toán.

## 12. Khi Pod Pending: xác định đúng lớp sự cố

Một quy trình chẩn đoán hiệu quả bắt đầu từ **Pod đã được API tạo chưa và đã có nodeName chưa**:

~~~mermaid
flowchart TD
    A["Pod không Ready / rollout chậm"] --> B{"Pod tồn tại trong API?"}
    B -->|Không| C["RBAC/admission/Quota/manifest"]
    B -->|Có| D{"spec.nodeName có giá trị?"}
    D -->|Không| E{"Pod có schedulingGates?"}
    E -->|Có| F["Đọc gates và controller sở hữu"]
    E -->|Không| G["PodScheduled, FailedScheduling Events"]
    G --> H["Filter hard constraints / schedulerName / capacity"]
    D -->|Có| I{"Container đã chạy?"}
    I -->|Không| J["kubelet, image pull, CSI mount, CNI sandbox"]
    I -->|Có| K["Readiness, liveness, ứng dụng, Service/network"]
~~~

### 12.1. Bộ lệnh quan sát an toàn

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Nên ghi nhận:

- Pod `metadata.uid`, namespace, ownerReferences, `schedulerName` và `schedulingGates`.
- `spec.nodeName` và condition `PodScheduled`.
- Tất cả `resources.requests` hiệu dụng, affinity, nodeSelector, tolerations, topology spread.
- PVC/volume tham chiếu, StorageClass và PV node affinity.
- Event `FailedScheduling` cùng **message nguyên nhân** và thời gian.
- Node Conditions, taints, allocatable, requests đã phân bổ.

Không dùng một screenshot `kubectl get pods` để kết luận scheduler hỏng: cần dữ liệu điều kiện và Event cụ thể.

### 12.2. Ma trận các lỗi hay gặp

| Dấu hiệu / Event | Khả năng gốc rễ | Hướng xử lý |
| --- | --- | --- |
| `0/N nodes are available: Insufficient cpu` | Requests mới vượt allocatable còn lại | Kiểm tra request thật, node capacity, Pod khác; scale cluster hoặc điều chỉnh request dựa đo đạc |
| `Insufficient memory` | Memory requests/Pod overhead, init container hoặc node đã đầy phân bổ | Xem resource requests, node và admission defaults |
| `didn't match Pod's node affinity/selector` | Sai label hoặc required affinity quá chặt | Đối chiếu labels và Pod template; không sửa node production tùy tiện |
| `had untolerated taint` | Pod không toleration một taint bắt buộc | Xác định ý nghĩa taint và có được phép dùng node đó không |
| `node(s) were unschedulable` | Node bị cordon hoặc không chấp nhận Pod mới | Kiểm tra `kubectl get nodes`, chính sách bảo trì, không tự uncordon |
| Pod anti-affinity không thỏa | Không đủ node/topology domain để trải replica | Xem số node, labels, affinity hard/soft, failure-domain design |
| Topology spread `DoNotSchedule` chặn | Chưa có topology domain đủ để thỏa `maxSkew` | Đối chiếu zone labels, hiện trạng Pod và giới hạn spread |
| `pod has unbound immediate PersistentVolumeClaims` | PVC/PV không bind được theo chế độ Immediate | `describe pvc`, StorageClass/PV, backend provisioning |
| Không có node phù hợp volume topology | Local PV/CSI zone hoặc binding constraints | Đối chiếu PV affinity, Node labels, CSI/StorageClass |
| Scheduler không xử lý Pod, `schedulerName` lạ | Scheduler tùy biến không chạy hoặc cấu hình sai | Kiểm tra schedulerName và controller quản trị scheduler |
| `schedulingGates` còn | Pod bị chặn trước lịch theo chủ đích | Tìm controller/điều kiện gỡ gate, không xóa gate tùy tiện |
| Event có `preemption is not helpful` | Xóa Pod ưu tiên thấp không làm ràng buộc trở nên hợp lệ | Xác định hard constraints, đừng tăng priority vô căn cứ |
| `ContainerCreating`, có nodeName | Mount volume, CNI, runtime hoặc image setup sau bind | Chẩn đoán kubelet/Events/CSI, không điều chỉnh Score |
| `ImagePullBackOff`, có nodeName | Image/tag, registry network, pull credentials | Kiểm tra Events và imagePullSecrets; scheduler đã gán thành công |
| `Running` nhưng `0/1 Ready` | Readiness/khởi tạo hoặc phụ thuộc ứng dụng | Kiểm tra probes/log, không nhầm với FailedScheduling |

Các chuỗi Event có thể khác nhau qua phiên bản Kubernetes và scheduler plugin. Luôn dùng nguyên nhân cụ thể trong cụm đang vận hành.

### 12.3. Request và quota khác nhau ở đâu?

Nếu namespace hết `ResourceQuota`, API admission có thể từ chối tạo Pod. Nếu quota cho phép tạo Pod nhưng một node không đủ CPU **theo requests**, Pod có thể tồn tại rồi `Pending` vì scheduler.

| Lớp | Lỗi ví dụ | Pod có được tạo chưa? |
| --- | --- | --- |
| RBAC/admission/ResourceQuota | `exceeded quota`, `Forbidden`, Pod Security violation | **Có thể chưa** |
| Scheduler Filter | `Insufficient cpu`, selector/taint mismatch | **Có**, nhưng chưa có nodeName |
| Kubelet/CSI/CNI | `FailedMount`, `ImagePullBackOff` | **Có** và thường **đã có nodeName** |
| Readiness ứng dụng | Probe 503, kết nối DB không sẵn sàng | Pod đã chạy nhưng chưa Ready |

Sự phân lớp này giúp tránh phản ứng sai như tăng `progressDeadlineSeconds` của Deployment để chữa một lỗi `FailedScheduling` do thiếu node phù hợp.

## 13. Scheduler và các cơ chế tự động mở rộng

**Horizontal Pod Autoscaler (HPA)** có thể tăng `spec.replicas` của Deployment dựa trên metrics. ReplicaSet tạo thêm Pod, nhưng scheduler vẫn cần **node phù hợp**. HPA không tự bảo đảm rằng mỗi Pod mới được đặt ngay.

Khi có hệ thống **node autoscaling** như Cluster Autoscaler hoặc giải pháp provision node phù hợp, các Pod unschedulable có thể là tín hiệu để thêm năng lực. Tuy nhiên:

- Autoscaler chỉ có thể giúp nếu nó có node group/loại node đáp ứng **requests và hard constraints**.
- Selector yêu cầu nhãn mà không node group nào cung cấp có thể giữ Pod Pending dù hệ thống có khả năng mở rộng.
- PVC/local PV/topology, quota cloud hoặc giới hạn số node có thể cản việc thêm node hữu ích.
- Không phải mọi scheduler plugin hoặc chính sách tùy biến đều được autoscaler mô phỏng chính xác theo cùng cách.
- Khi Pod được gán node, khởi tạo container và readiness vẫn cần thời gian riêng.

### 13.1. Scheduling và scaling giải những bài toán khác nhau

| Thành phần | Trách nhiệm |
| --- | --- |
| Deployment/ReplicaSet | Duy trì **số Pod mong muốn** |
| HPA | Điều chỉnh **số replica** theo metrics |
| kube-scheduler | Chọn **node cho mỗi Pod** theo ràng buộc và điểm ưu tiên |
| Node autoscaler / provisioner | Bổ sung hoặc thu hẹp **năng lực node** theo chính sách |
| Kubelet | Chạy container và báo trạng thái trên node đã gán |

Nếu có mười Pod Pending vì hard affinity chỉ cho phép một node đặc biệt, tạo thêm mười node không có nhãn đó cũng không giải quyết được tình trạng. Cần đồng bộ **thiết kế workload constraint** với **năng lực node group**.

## 14. Tác động của scheduling tới availability và rollout

Trong rolling update của Deployment:

1. Controller tạo Pod mới theo Pod template.
2. Scheduler phải tìm node phù hợp cho Pod mới.
3. Kubelet khởi chạy container, readiness probe xác định mức sẵn sàng.
4. Deployment tính khả dụng/tiến độ rollout, điều chỉnh ReplicaSet cũ/mới.

Nếu `maxSurge: 1` mà cluster không có node đáp ứng requests của Pod surge, Pod mới có thể `Pending`. Nếu `maxUnavailable: 0`, Deployment muốn giữ Pod cũ còn khả dụng, do đó rollout có thể chưa thể tiếp tục giảm Pod cũ.

**`minReadySeconds` và `progressDeadlineSeconds` không thay thế scheduler.** Chúng là các trường đánh giá tính ổn định/tiến độ Deployment, không làm node thiếu tài nguyên trở thành hợp lệ.

Đối với StatefulSet, required affinity hoặc local PVC có thể giữ Pod Pending ở node/zone nhất định. **Đừng xóa PVC hoặc force-delete Pod stateful chỉ để ép scheduler chọn node khác** nếu chưa hiểu ràng buộc storage, replication, quorum và fencing của ứng dụng.

### 14.1. Vì sao không dùng nodeName cho workload production tùy tiện?

Việc tự gán `nodeName` làm mất lợi ích của Filter/Score và làm workload phụ thuộc node tĩnh. Nếu node đó bị cordon, thiếu tài nguyên hoặc mất kết nối, Pod có thể kẹt mà không có quá trình lựa chọn node bình thường.

Khi thật sự cần node cụ thể (ví dụ thiết bị đặc thù), hãy mô tả yêu cầu qua **labels/affinity, taints/tolerations, device plugin và resource requests**, để scheduler còn kiểm chứng những ràng buộc khác.

## 15. Những hiểu lầm phổ biến

**“Node có nhiều RAM trống nhất sẽ được chọn.”** Không nhất thiết. Filter dựa vào requests và hard constraints; Score kết hợp nhiều plugin/trọng số, không chỉ RAM usage.

**“Pod Pending chắc chắn là do scheduler.”** Sai. Pod có `nodeName` rồi nhưng vẫn Pending vì image pull, CNI hoặc CSI.

**“PodScheduled=True nghĩa là Service đã phục vụ được.”** Sai. Readiness và EndpointSlice/Service là lớp kế tiếp.

**“Preferred affinity là lệnh bắt buộc.”** Sai. Nó là tín hiệu chấm điểm, không phải hard Filter.

**“Toleration buộc Pod lên node có taint.”** Sai. Nó chỉ cho phép scheduler xét node đó nếu các điều kiện khác đạt.

**“Tăng CPU limit giúp Pod dễ được scheduling hơn.”** Không trực tiếp. Scheduler xét requests hiệu dụng; tăng limit còn có thể khiến request mặc định tăng tùy admission/cấu hình.

**“Preemption có thể chữa mọi lỗi FailedScheduling.”** Sai. Preemption không tự thay labels, taints hay storage topology.

**“Scale node thêm sẽ chữa selector sai.”** Không, nếu node mới cũng không có label bắt buộc.

**“`spec.nodeName` và `nodeSelector` giống nhau.”** Không. `nodeName` chỉ định node, thường bypass scheduler; nodeSelector là ràng buộc được scheduler đánh giá.

**“Score plugin chọn node thì Pod nhất định chạy được.”** Không. Binding còn có thể thất bại, và kubelet/CNI/CSI/registry vẫn có thể gặp lỗi.

**“Lỗi `kubectl rollout status --timeout` chứng minh scheduler bị kẹt.”** Không. Phải phân biệt client timeout, Deployment progress deadline, scheduling và readiness.

## 16. Bài tập vận dụng

1. Một Pod có `requests.cpu=800m`. Node A còn 500m theo requests nhưng CPU usage chỉ 10%; node B còn 1200m theo requests nhưng CPU usage là 70%. Node nào có thể qua điều kiện CPU Filter trong mô hình đơn giản? Vì sao?
2. Pod yêu cầu `nodeSelector: {disktype: ssd}`. Cluster chỉ có node `disktype=hdd`. Thêm `preferredDuringSchedulingIgnoredDuringExecution` cho `disktype=hdd` có giúp Pod được gán không?
3. Node X có taint `dedicated=system:NoSchedule`, Pod Y có toleration phù hợp. Điều đó có bắt Pod Y chạy trên X không? Cần thêm cơ chế gì nếu muốn ràng buộc?
4. Một Deployment cần 3 replica với required pod anti-affinity theo hostname, nhưng chỉ có hai node đủ điều kiện. Vì sao replica thứ ba Pending? Hai hướng giải quyết an toàn là gì?
5. Pod có `spec.nodeName=worker-a` và condition `PodScheduled=True` nhưng `ImagePullBackOff`. Bạn nên điều tra scheduler hay registry/kubelet trước?
6. So sánh `requiredDuringSchedulingIgnoredDuringExecution` với `preferredDuringSchedulingIgnoredDuringExecution` của node affinity.
7. Tại sao `Score(node)=điểm CPU còn trống` không phải mô hình chung chính xác của kube-scheduler?
8. Nếu một Pod có `schedulingGates`, tại sao nó có thể chưa có `FailedScheduling` mặc dù chờ lâu?
9. Với PVC dùng `WaitForFirstConsumer`, vì sao PVC Pending ngay sau tạo có thể là bình thường? Khi nào cần điều tra tiếp?
10. Một Pod ưu tiên cao Pending do node selector trỏ sai architecture. Preemption có hữu ích không? Vì sao?
11. Giải thích vai trò của `Reserve`, `Permit`, `PreBind` và `Bind` sau khi node được chọn.
12. Một cluster vừa tăng HPA từ 4 lên 8 replica nhưng bốn Pod mới Pending do requests quá cao. Ba thành phần nào cần phối hợp để đáp ứng replica mong muốn?
13. Vì sao `PodScheduled=True` không bảo đảm volume sẽ mount được hoặc Service endpoint đã Ready?
14. Giả sử node label đổi sau khi Pod đã chạy, còn node affinity là `requiredDuringSchedulingIgnoredDuringExecution`. Kubernetes có luôn evict Pod ngay không? Vì sao?
15. Khi thấy `FailedScheduling`, hãy nêu thứ tự kiểm tra tối thiểu năm nguồn thông tin trước khi quyết định sửa manifest hay thêm node.

### Gợi ý đối chiếu

- **Câu 1:** node B qua điều kiện CPU đơn giản vì còn 1200m requests; node A không đủ 800m. Usage tức thời không phải dữ liệu Filter chính.
- **Câu 2:** không. Node selector cứng vẫn phải đạt trước khi Score.
- **Câu 3:** không. Toleration cho phép, còn muốn bắt buộc cần selector/required node affinity tương ứng.
- **Câu 4:** không đủ ba failure domain hostname; thêm node phù hợp hoặc thay đổi anti-affinity hard thành soft khi đánh giá được rủi ro availability.
- **Câu 5:** Pod đã được gán; kiểm tra image/tag/pull credentials, DNS/registry và kubelet Events trước.
- **Câu 6:** required là điều kiện Filter bắt buộc tại thời điểm lịch; preferred là tín hiệu Score có thể bị các tiêu chí khác lấn át.
- **Câu 7:** nhiều plugin và trọng số: affinity, topology, taint mềm, tài nguyên và cấu hình scheduler.
- **Câu 8:** gate có thể chặn Pod vào hàng đợi scheduling; cần controller gỡ gate theo thiết kế.
- **Câu 9:** scheduler có thể phối hợp chọn node rồi provision/bind volume; điều tra nếu Pod/PVC không tiến triển và Events báo lỗi.
- **Câu 10:** không; preemption không sửa nhãn architecture hoặc nodeSelector.
- **Câu 11:** dự trù tài nguyên, chờ/phê duyệt, chuẩn bị trước bind và gán node qua API; khi thất bại có thể `Unreserve`.
- **Câu 12:** HPA/Deployment tạo số Pod, scheduler chọn node, node autoscaler/provisioner bổ sung capacity; ứng dụng/kubelet còn phải Ready.
- **Câu 13:** bind xong chưa kéo image, gắn volume hoặc qua readiness.
- **Câu 14:** không tự evict chỉ vì label đổi theo semantics `IgnoredDuringExecution`; các cơ chế khác vẫn có thể evict.
- **Câu 15:** Pod tồn tại/nodeName, PodScheduled condition, describe/Events, requests/node allocatable, selector/affinity/taints, PVC/topology, schedulerName/gates, controller owner.

## 17. Checklist vận hành scheduling an toàn

| Cần xác nhận | Bằng chứng nên có |
| --- | --- |
| Context và namespace chính xác | `kubectl config current-context`; dùng `-n` tường minh |
| Pod đã qua API admission | Pod tồn tại và spec được lưu; không có lỗi RBAC/quota/admission |
| Scheduler phù hợp đang chạy | `spec.schedulerName` đúng và có controller xử lý |
| Không bị scheduling gate giữ lại | `spec.schedulingGates` và controller quản lý gate |
| Requests/overhead hợp lý | CPU, memory, ephemeral storage, extended resources, init containers |
| Hard affinity/selector đúng | Node labels hiện hành, đủ node/failure domains |
| Taint/toleration được phê duyệt | Không vô tình dùng node bảo vệ hoặc node control plane |
| Pod affinity/topology spread có thể thỏa | Số node/zone và replica đủ điều kiện |
| Storage topology phù hợp | PVC/PV/StorageClass, CSI, node affinity và attach rules |
| Score được hiểu là ưu tiên, không cam kết | Plugin/profile và preferred terms rõ ràng |
| Bind và kubelet được phân biệt | `PodScheduled`, `nodeName`, Events/Container states |
| Capacity có chỗ cho surge/scaling | Deployment/HPA, autoscaler và node allocatable |
| Preemption không gây tác động ngoài dự kiến | PriorityClass, PDB, workload quan trọng và quyền thay đổi |
| Có công cụ quan sát | Scheduler Events, Node Conditions, Pod status và ứng dụng metrics |
| Có phương án rollback/khôi phục | Không cần xóa Pod/PVC stateful hoặc sửa node production tùy tiện |

## 18. Dọn dẹp hai bài lab

Chỉ thực hiện khi đã xác nhận `scheduling-lab` là namespace **do bạn tạo hoặc được giao riêng**, không có workload của người khác:

~~~bash
kubectl -n scheduling-lab get pods
kubectl -n scheduling-lab delete pod scheduled-demo unschedulable-demo --ignore-not-found
kubectl -n scheduling-lab get pods
~~~

Nếu namespace chỉ dành riêng cho bài lab và không chứa tài nguyên cần giữ:

~~~bash
kubectl -n scheduling-lab get pvc
kubectl -n scheduling-lab get secrets,configmaps
kubectl delete namespace scheduling-lab
~~~

**Không xóa namespace dùng chung.** Xóa namespace có thể xóa nhiều loại tài nguyên namespaced (kể cả PVC và Secret), và `kubectl get all` không liệt kê đầy đủ mọi object. Không cần xóa/đổi nhãn node, chỉnh taints, `uncordon` hoặc thay PriorityClass để hoàn thành bài lab này.

## Ghi nhớ

**Scheduler đưa Pod chưa có nodeName vào hàng đợi, dùng `Filter` loại các node vi phạm ràng buộc cứng, dùng `Score` so sánh node hợp lệ, rồi qua các bước reserve/permit/prebind để `Bind` Pod vào một node.** Filter xem xét requests, nodeSelector/required affinity, taints, quan hệ Pod, topology và storage; Score cân nhắc ưu tiên mềm và plugin weights, không phải chỉ CPU usage. Nếu không còn node hợp lệ, Pod có thể `Pending` với `FailedScheduling`, và preemption chỉ hữu ích trong một số trường hợp. **`PodScheduled=True` là kết quả gán node, không phải đảm bảo container đã chạy hoặc ứng dụng Ready**. Muốn xử lý đúng sự cố, hãy đọc Pod `spec.nodeName`, conditions, Events và ranh giới API admission → scheduler → kubelet/CNI/CSI, rồi điều chỉnh manifest hoặc năng lực cluster theo nguyên tắc vận hành an toàn.
