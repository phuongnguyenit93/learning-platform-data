# Phân biệt thay đổi quyết định lập lịch với cân bằng lại workload đang chạy

Trong Kubernetes, scheduler chọn node cho Pod chưa được gán node. Sau khi Pod được gán và chạy trên một node, scheduler mặc định không liên tục tính toán lại vị trí của Pod để chuyển nó sang node khác mỗi khi cluster thay đổi. Vì vậy, **một quyết định lập lịch mới** và **cân bằng lại workload đang chạy** là hai hoạt động khác nhau.

Sự khác biệt này giải thích nhiều tình huống vận hành. Khi thêm node mới, Pod đang `Pending` có thể được đặt lên node đó, nhưng các Pod đang chạy thường vẫn ở node cũ. Khi một node trở nên quá tải, scheduler không tự động di chuyển các Pod hiện có để chia tải. Muốn thay đổi vị trí của workload đang chạy, hệ thống cần một hành động tạo Pod thay thế, eviction có kiểm soát hoặc một cơ chế cân bằng chuyên biệt.

## 1. Scheduling và rebalancing giải quyết hai bài toán khác nhau

Hãy hình dung cluster có hai node. Node A đang chạy nhiều Pod, node B mới được thêm vào và còn nhiều tài nguyên. Khi một Deployment tăng số replica, các Pod mới cần được lập lịch. Scheduler có thể chọn node B nếu node này đáp ứng các yêu cầu và có điểm phù hợp. Những Pod cũ trên node A không tự chuyển sang node B chỉ vì node B vừa xuất hiện.

| Nội dung | Quyết định lập lịch (scheduling) | Cân bằng lại workload (rebalancing) |
| --- | --- | --- |
| Đối tượng chính | Pod chưa được gán node | Pod đã được lập lịch hoặc đang chạy |
| Câu hỏi | Pod mới có thể chạy ở node nào? | Có nên di chuyển hoặc tạo lại workload để phân bố tốt hơn không? |
| Thời điểm | Khi có Pod cần được lập lịch | Khi có chính sách hoặc thao tác yêu cầu thay đổi vị trí workload hiện có |
| Cơ chế điển hình | kube-scheduler filter và score các node rồi bind Pod | Eviction, drain, controller tạo Pod thay thế, Descheduler hoặc công cụ điều phối bổ sung |
| Tác động | Gán Pod vào một node | Pod cũ có thể bị kết thúc; Pod thay thế được lập lịch lại |
| Rủi ro cần xét | Pod không có node phù hợp, tài nguyên hoặc ràng buộc không đáp ứng | Gián đoạn dịch vụ, giới hạn gián đoạn, volume detach/attach và khả năng tái lập lịch |

Một Pod đã được bind vào node không được scheduler mặc định chuyển sang node khác. Nếu cần thay đổi vị trí, thông thường Pod cũ phải được evict hoặc xóa, sau đó workload controller tạo Pod mới. Pod mới có UID khác và đi qua một quyết định lập lịch mới.

## 2. Scheduler ra quyết định cho Pod chưa được gán node

### 2.1. Pod được đưa vào hàng đợi

Khi API server nhận một Pod mới mà chưa có `spec.nodeName`, Pod có thể được scheduler theo dõi và đưa vào hàng đợi lập lịch. Scheduler theo dõi các thay đổi liên quan đến Pod, node, tài nguyên và các đối tượng phụ thuộc để xác định thời điểm thử lập lịch.

Nếu một Pod được khai báo sẵn `spec.nodeName`, Pod được gán trực tiếp vào node đó và bỏ qua quy trình chọn node thông thường của kube-scheduler. Đây là cách gán đích tường minh, không phải cách yêu cầu scheduler tìm node phù hợp; người vận hành phải tự chịu trách nhiệm về tính hợp lệ của lựa chọn.

Một Pod có thể ở trạng thái `Pending` vì chưa có node phù hợp, đang chờ tài nguyên, chờ volume hoặc đang chờ các điều kiện khác. `Pending` không đồng nghĩa với scheduler đang cân bằng lại các Pod đang chạy.

### 2.2. Filter: loại các node không đáp ứng điều kiện

Ở giai đoạn filter, scheduler kiểm tra node nào đủ điều kiện để chạy Pod. Các điều kiện thường gặp gồm:

- Node có đủ CPU và memory allocatable theo resource requests của Pod hay không.
- Node có đáp ứng `nodeSelector` hoặc node affinity bắt buộc hay không.
- Taint của node có được Pod toleration hay không.
- Các ràng buộc về Pod affinity/anti-affinity và topology spread có được đáp ứng hay không.
- Cổng host được yêu cầu có bị xung đột trên node hay không.
- PersistentVolume có thể được gắn ở node hoặc vùng phù hợp hay không.
- Node có đang bị đánh dấu không cho nhận Pod mới hay không.

Node không qua được filter sẽ bị loại khỏi tập ứng viên. Nếu không còn node nào phù hợp, Pod chưa được bind và có thể tiếp tục `Pending`. Scheduler thường ghi nhận lý do trong event của Pod, giúp người vận hành tìm điều kiện chưa thỏa mãn.

### 2.3. Score: xếp hạng các node đủ điều kiện

Nếu có nhiều node vượt qua filter, scheduler đánh giá và xếp hạng chúng bằng các plugin scoring. Điểm số phản ánh các chính sách và tiêu chí đang được cấu hình, chẳng hạn mức phân bổ tài nguyên, topology, affinity hoặc các ưu tiên khác. Scheduler chọn node có điểm phù hợp nhất theo kết quả tổng hợp.

Scoring không có nghĩa scheduler sẽ tìm một vị trí tối ưu tuyệt đối cho toàn bộ cluster. Quyết định được thực hiện cho Pod đang chờ lập lịch, dựa trên trạng thái và plugin tại thời điểm đó. Nó cũng không đồng nghĩa với việc scheduler sẽ di chuyển các Pod khác để làm cho phân bố toàn cluster cân bằng hơn.

### 2.4. Bind: ghi nhận node được chọn

Sau khi chọn node, scheduler thực hiện bước bind bằng cách cập nhật thông tin gán node của Pod thông qua Kubernetes API. Kubelet trên node được chọn sau đó theo dõi Pod và phối hợp với container runtime để tạo container.

Chu trình khái quát:

```mermaid
flowchart TD
    A[Pod mới chưa có node] --> B[Scheduling queue]
    B --> C[Filter: loại node không phù hợp]
    C --> D{Còn node ứng viên?}
    D -->|Không| E[Pod tiếp tục Pending và phát sinh sự kiện]
    D -->|Có| F[Score: xếp hạng node]
    F --> G[Chọn node]
    G --> H[Bind Pod vào node]
    H --> I[Kubelet và runtime tạo container]
    I --> J[Pod được theo dõi trên node đã chọn]
```

Đây là luồng quyết định lập lịch cho một Pod. Nó không có bước quét và di chuyển tất cả Pod đang chạy để phân bố lại cluster.

## 3. Những thay đổi nào ảnh hưởng đến quyết định lập lịch mới?

Scheduler xem xét trạng thái và yêu cầu hiện hành khi lập lịch một Pod. Một số thay đổi có thể làm thay đổi kết quả của những quyết định tiếp theo:

| Thay đổi | Ảnh hưởng đến Pod chưa được lập lịch | Ảnh hưởng đến Pod đang chạy |
| --- | --- | --- |
| Thêm node mới | Node mới có thể trở thành ứng viên | Pod hiện có thường tiếp tục ở node cũ |
| Node có thêm hoặc giảm tài nguyên allocatable | Tập node vượt qua filter có thể thay đổi | Không tự động chuyển Pod chỉ vì tài nguyên thay đổi |
| Thay đổi nhãn node | Có thể làm thay đổi kết quả node selector/affinity | Pod hiện có không tự chuyển node khi nhãn thay đổi |
| Thêm taint hoặc bỏ taint | Có thể khiến node bị loại hoặc trở thành ứng viên tùy toleration | Tác động còn tùy effect; `NoExecute` có thể khiến Pod không toleration bị evict |
| Thay đổi resource requests trong Pod template | Pod mới được tạo từ template mới sẽ được xét theo request mới | Pod hiện tại không tự được scheduler tính lại; thay đổi Pod template có thể kích hoạt rollout |
| Thay đổi topology/affinity policy | Quyết định cho Pod mới có thể khác | Pod hiện có chỉ bị di chuyển nếu có cơ chế eviction hoặc thay thế phù hợp |
| Node bị cordon | Scheduler không chọn node đó cho Pod mới | Pod đang chạy vẫn ở node đó cho tới khi bị kết thúc hoặc di chuyển bằng thao tác khác |

Điểm quan trọng là scheduler không phải bộ điều khiển liên tục ép trạng thái đang chạy khớp với một phân bố mới. Một thay đổi có thể tác động đến lần lập lịch kế tiếp mà không làm thay đổi vị trí của Pod đã bind.

## 4. Resource requests và limits ảnh hưởng ra sao?

Khi lập lịch, scheduler chủ yếu dùng resource requests để tính khả năng đáp ứng của node. Request là lượng tài nguyên mà Pod yêu cầu được tính vào phân bổ. Limit đặt mức giới hạn sử dụng tài nguyên của container khi chạy, theo cách thực thi của runtime và kernel.

Ví dụ, một node có 8 CPU và 16 GiB memory allocatable. Các Pod đã được lập lịch có tổng requests là 6 CPU và 12 GiB. Một Pod mới yêu cầu 3 CPU và 2 GiB có thể không vừa node đó vì CPU request còn thiếu, dù mức sử dụng CPU thực tế tại thời điểm quan sát chỉ là 30%.

Ngược lại, một Pod đang chạy có thể dùng CPU thấp hơn nhiều so với request. Scheduler không tự chuyển Pod đó đi chỉ để giải phóng phần request đã đặt trước. Việc thay đổi phân bố cần một hành động điều phối riêng.

Phân biệt ba đại lượng:

- **Capacity:** tổng dung lượng tài nguyên mà node có.
- **Allocatable:** phần tài nguyên node có thể cung cấp cho Pod sau khi dành phần cần thiết cho hệ thống và các tiến trình quản lý.
- **Requests đã phân bổ:** tổng requests của các Pod đã được lập lịch trên node, được scheduler dùng khi xét Pod mới.

Mức sử dụng thực tế (usage) hữu ích cho giám sát và autoscaling, nhưng không thay thế requests trong phép kiểm tra tài nguyên của scheduler. Requests quá thấp có thể làm node bị quá tải thực tế; requests quá cao có thể khiến Pod khó tìm được node dù tài nguyên thực tế chưa được dùng hết.

## 5. Các ràng buộc ảnh hưởng đến vị trí Pod

### 5.1. Node selector và node affinity

`nodeSelector` yêu cầu Pod chỉ được lập lịch trên node có các nhãn nhất định. Node affinity cung cấp cách biểu đạt linh hoạt hơn, với điều kiện bắt buộc hoặc ưu tiên.

- `requiredDuringSchedulingIgnoredDuringExecution`: điều kiện phải được đáp ứng khi lập lịch. Nếu nhãn node thay đổi sau đó và không còn thỏa mãn, Pod đang chạy không tự bị di chuyển chỉ vì tên trường có `IgnoredDuringExecution`.
- `preferredDuringSchedulingIgnoredDuringExecution`: ưu tiên node phù hợp, nhưng có thể chọn node khác nếu cần.

Ví dụ Pod ưu tiên chạy trên node có nhãn `disk=ssd`:

```yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: disk
                operator: In
                values: ["ssd"]
  containers:
    - name: api
      image: example/api:1.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
```

Đây là ví dụ rút gọn các trường trong Pod spec. Vì affinity là ưu tiên, scheduler vẫn có thể chọn node không có `disk=ssd` nếu các tiêu chí khác và tập node ứng viên dẫn tới kết quả đó.

### 5.2. Pod affinity và anti-affinity

Pod affinity cho phép Pod ưu tiên hoặc bắt buộc được đặt gần Pod khác theo topology domain. Pod anti-affinity có thể hạn chế đặt các Pod có nhãn nhất định cùng một node hoặc cùng một vùng topology.

Các ràng buộc này giúp điều khiển vị trí workload theo quan hệ giữa các ứng dụng. Chúng có thể làm một Pod mới không tìm được node phù hợp nếu điều kiện bắt buộc quá chặt hoặc cluster không đủ node.

### 5.3. Topology spread constraints

Topology spread constraints giúp phân bố Pod qua các miền topology như zone hoặc hostname. Ví dụ, ứng dụng có thể yêu cầu replica được trải đều giữa các zone để giảm rủi ro khi một zone gặp sự cố.

Một ràng buộc spread được áp dụng khi Pod được lập lịch. Nếu muốn phân bố các Pod đang chạy lại sau khi topology hoặc nhãn node thay đổi, cần cơ chế riêng để tạo lại/evict Pod. Bản thân constraint không tự di chuyển Pod đã chạy.

### 5.4. Taints và tolerations

Taint được đặt trên node để kiểm soát Pod nào được phép hoặc được ưu tiên chạy trên node đó. Pod cần có toleration phù hợp để chấp nhận taint. Toleration không bắt buộc scheduler phải chọn node đó; nó chỉ loại bỏ rào cản do taint tương ứng.

Ba effect thường gặp:

- `NoSchedule`: không lập lịch Pod mới không toleration lên node.
- `PreferNoSchedule`: cố gắng tránh node với Pod không toleration, nhưng đây là ưu tiên mềm.
- `NoExecute`: Pod không toleration có thể bị evict khỏi node; Pod có toleration kèm `tolerationSeconds` có thể ở lại trong khoảng thời gian được chỉ định.

Do đó, thêm taint không phải lúc nào cũng chỉ ảnh hưởng đến Pod mới. Với `NoExecute`, taint có thể tác động đến Pod đang chạy và kích hoạt eviction. Đây là hành vi eviction do taint, không phải scheduler chủ động cân bằng lại cluster.

## 6. Cân bằng lại workload đang chạy cần cơ chế riêng

### 6.1. Kubernetes scheduler mặc định không tự rebalance Pod đang chạy

Khi node mới được thêm, Pod mới có thể được đặt lên node mới. Pod cũ vẫn chạy trên node hiện tại. Khi node A có mức sử dụng cao hơn node B, scheduler không tự động evict một Pod khỏi node A để đặt nó lên node B.

Hành vi này giúp tránh việc workload bị di chuyển liên tục do số liệu tài nguyên dao động. Di chuyển Pod có thể gây gián đoạn request, tái kết nối dịch vụ, detach/attach volume và mất dữ liệu tạm. Vì vậy, việc cân bằng lại cần chính sách và điều kiện an toàn rõ ràng.

### 6.2. Descheduler

Descheduler là một thành phần bổ sung có thể phân tích trạng thái Pod đang chạy và đề xuất hoặc thực hiện eviction theo các policy. Sau khi Pod bị eviction, controller quản lý workload có thể tạo Pod thay thế; Pod mới quay lại hàng đợi scheduler và được chọn node theo trạng thái hiện tại.

Tùy phiên bản và cấu hình, policy có thể xử lý những trường hợp như Pod vi phạm affinity/topology hiện hành, phân bố Pod lệch chính sách hoặc node utilization không phù hợp. Descheduler không phải thành phần bắt buộc trong mọi cluster và không nên được xem như cơ chế tự động di chuyển mọi Pod tới node ít tải nhất.

Trước khi bật policy eviction, cần xem xét:

- Pod có thuộc workload controller quản lý hay là Pod độc lập.
- Pod có dữ liệu cục bộ hoặc phụ thuộc vào volume gắn node không.
- Cluster còn node khác đáp ứng requests và affinity không.
- PodDisruptionBudget có cho phép gián đoạn tại thời điểm đó không.
- Việc tạo Pod mới có gây thêm tải hoặc làm gián đoạn ứng dụng không.
- Policy có giới hạn số lần eviction và tránh lặp lại liên tục không.

### 6.3. Cordon và drain

`kubectl cordon` đánh dấu node là không schedulable để ngăn Pod mới được lập lịch lên node. Lệnh này không di chuyển hoặc dừng các Pod đang chạy trên node.

`kubectl drain` thực hiện quy trình đưa workload ra khỏi node, thường thông qua eviction đối với các Pod phù hợp. Nếu Pod thuộc Deployment hoặc StatefulSet, controller có thể tạo Pod thay thế và scheduler chọn node khác. Drain có thể bị chặn bởi PodDisruptionBudget, Pod không được quản lý hoặc các điều kiện lưu trữ; một số loại Pod như DaemonSet cần được xử lý theo quy tắc riêng.

Ví dụ thao tác bảo trì node:

```bash
kubectl cordon worker-01
kubectl drain worker-01 --ignore-daemonsets
# Thực hiện bảo trì node theo quy trình vận hành
kubectl uncordon worker-01
```

Các lệnh trên có thể làm workload bị gián đoạn hoặc tạo Pod mới trên node khác. Chỉ thực hiện trong kế hoạch bảo trì đã kiểm tra PodDisruptionBudget, năng lực node còn lại, volume và mức độ sẵn sàng của ứng dụng. `uncordon` cho phép scheduler sử dụng node cho các Pod mới; nó không tự kéo các Pod đã chuyển đi quay trở lại node đó.

### 6.4. PodDisruptionBudget bảo vệ khả năng sẵn sàng

PodDisruptionBudget (PDB) đặt giới hạn gián đoạn tự nguyện cho một nhóm Pod, thường thông qua `minAvailable` hoặc `maxUnavailable`. PDB được dùng bởi các thao tác eviction tôn trọng chính sách disruption, chẳng hạn drain hoặc một số công cụ cân bằng.

PDB không ngăn mọi nguyên nhân Pod bị mất. Nó không bảo vệ trước lỗi node đột ngột, lỗi tiến trình hoặc mọi hành động xóa cưỡng bức. PDB cũng không tự bảo đảm ứng dụng khỏe; nó chỉ giới hạn số Pod có thể bị gián đoạn tự nguyện theo điều kiện hiện tại.

## 7. Autoscaling không đồng nghĩa với rebalance

### 7.1. Horizontal Pod Autoscaler

HPA điều chỉnh số replica của workload dựa trên metrics và mục tiêu được cấu hình. Khi tăng replica, các Pod mới được tạo và scheduler chọn node cho chúng. Những Pod hiện có thường tiếp tục ở vị trí cũ. Khi giảm replica, controller loại bỏ Pod theo quá trình scale down; đây không phải việc chuyển từng Pod sang node khác.

Do đó, HPA giúp thay đổi số lượng workload để đáp ứng tải. Nó không phải một thuật toán di chuyển Pod đang chạy để cân bằng CPU hoặc memory giữa các node.

### 7.2. Cluster Autoscaler

Cluster Autoscaler có thể tăng số node khi Pod không thể được lập lịch do thiếu tài nguyên và có node group phù hợp để mở rộng. Nó cũng có thể thu nhỏ node khi node có thể được giải phóng an toàn theo chính sách và ràng buộc.

Khi scale up, Pod đang `Pending` có thể được scheduler đặt lên node mới. Khi scale down, Cluster Autoscaler có thể cần drain/evict Pod khỏi node sắp xóa và để controller tạo Pod thay thế ở nơi khác. Điều đó khác với việc liên tục phân phối lại mọi Pod chỉ để đạt mức sử dụng đồng đều.

### 7.3. Preemption không phải cân bằng tải

Nếu Pod có priority cao không thể được lập lịch vì thiếu tài nguyên, scheduler có thể xem xét preemption: loại bỏ một hoặc nhiều Pod priority thấp hơn khỏi node để tạo chỗ cho Pod ưu tiên cao. Đây là cơ chế giúp Pod quan trọng được lập lịch trong điều kiện thiếu tài nguyên.

Preemption không nhằm cân bằng tải giữa các node. Nó là quyết định phục vụ một Pod đang chờ lập lịch và có thể gây gián đoạn workload bị chọn làm nạn nhân. Cần thiết kế priority class và PDB phù hợp với mức độ quan trọng của ứng dụng.

## 8. Ví dụ: node mới xuất hiện và workload không di chuyển

Giả sử cluster ban đầu có hai node:

| Node | CPU allocatable | CPU requests đã phân bổ | Pod đang chạy |
| --- | ---: | ---: | --- |
| `worker-a` | 8 CPU | 7 CPU | `api-1`, `api-2`, `worker-1` |
| `worker-b` | 8 CPU | 3 CPU | `api-3` |

Sau đó thêm `worker-c` với 8 CPU allocatable và chưa có request nào được phân bổ. Các Pod hiện có vẫn tiếp tục chạy trên node cũ. Khi Deployment tăng thêm hai replica, scheduler có thể chọn `worker-c` cho Pod mới nếu node này vượt qua các filter và có điểm phù hợp.

Nếu mục tiêu vận hành là phân bố lại cả `api-1`, `api-2` và `worker-1`, chỉ thêm node hoặc tăng replica chưa đủ. Cần xác định có thực sự cần rebalance không, chọn công cụ hoặc quy trình eviction phù hợp, kiểm tra PDB và volume, rồi để controller cùng scheduler tạo và đặt Pod thay thế.

## 9. Chẩn đoán Pod Pending và phân bố workload

Khi Pod mới không được lập lịch, hãy tập trung tìm điều kiện khiến scheduler không thể bind Pod:

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes --show-labels
kubectl describe node <node-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Đọc phần Events của Pod để tìm thông báo như `Insufficient cpu`, `Insufficient memory`, node selector không phù hợp, taint không được toleration hoặc volume chưa sẵn sàng. Kiểm tra requests và node allocatable thay vì chỉ nhìn CPU/memory usage tức thời.

Khi workload đang chạy nhưng phân bố không như mong muốn, hãy kiểm tra theo hướng khác:

1. Xác định yêu cầu thực tế: cần phân bố qua zone, tránh đồng vị trí, giảm tải node hay phục vụ bảo trì?
2. Xem Pod đang ở node nào, requests, affinity, topology spread và taint/toleration.
3. Xác định Pod có được controller quản lý và có thể tạo lại an toàn không.
4. Kiểm tra PDB, readiness, số replica sẵn sàng, volume và năng lực node thay thế.
5. Chọn thao tác có chủ đích: thay đổi template để rollout, cordon/drain bảo trì, dùng descheduler policy hoặc điều chỉnh autoscaling.
6. Theo dõi Pod cũ bị evict, Pod mới được tạo và scheduler bind vào node nào; xác minh dịch vụ vẫn đáp ứng.

Đừng dùng `kubectl delete pod` như một cách cân bằng chung. Nếu Pod được controller quản lý, controller có thể tạo Pod thay thế nhưng scheduler vẫn ra quyết định theo các điều kiện hiện tại; nếu không có điều kiện buộc thay đổi, Pod mới có thể được đặt lại trên cùng node.

## 10. Các khái niệm dễ nhầm

| Khái niệm | Chức năng | Có tự di chuyển Pod đang chạy không? |
| --- | --- | --- |
| kube-scheduler | Chọn node cho Pod chưa được gán node | Không |
| HPA | Thay đổi số replica theo metrics | Không; Pod mới được lập lịch, Pod bị scale down bị loại bỏ |
| Cluster Autoscaler | Thêm/bớt node theo khả năng lập lịch và chính sách scale down | Có thể cần eviction khi thu nhỏ node, không phải rebalance liên tục |
| Descheduler | Evict Pod theo policy để Pod thay thế có thể được lập lịch lại | Có, thông qua eviction và tạo Pod thay thế |
| `cordon` | Ngăn Pod mới được lập lịch lên node | Không |
| `drain` | Evict workload phù hợp khỏi node để bảo trì | Có thể dẫn đến Pod thay thế ở node khác |
| PDB | Giới hạn gián đoạn tự nguyện của nhóm Pod | Không; chỉ kiểm soát một số thao tác eviction |
| Preemption | Giải phóng tài nguyên cho Pod priority cao đang chờ | Có thể evict Pod khác, nhưng không nhằm cân bằng tải |

## 11. Checklist ra quyết định

Trước khi thay đổi vị trí workload, hãy tự hỏi:

- [ ] Pod đang cần lập lịch mới hay Pod đã chạy cần được di chuyển?
- [ ] Nếu Pod mới `Pending`, event và filter condition nào đang ngăn nó được bind?
- [ ] Resource requests có phản ánh nhu cầu thực tế và node allocatable còn đủ không?
- [ ] Node selector, affinity, taint/toleration và topology spread có phù hợp với mục tiêu không?
- [ ] Nếu cần eviction, workload controller có tạo Pod thay thế không?
- [ ] PDB và số replica sẵn sàng có cho phép gián đoạn không?
- [ ] Volume có thể detach/attach và mount ở node thay thế không?
- [ ] Hành động có thể gây rollout, mất dữ liệu tạm hoặc gián đoạn kết nối không?
- [ ] Sau khi thao tác, Pod mới có được scheduler đặt đúng nơi và ứng dụng có Ready không?

## 12. Bài tập tự kiểm tra

1. Cluster vừa thêm một node mới còn nhiều tài nguyên. Vì sao các Pod đang chạy không tự chuyển sang node mới?
2. Một Pod mới ở trạng thái `Pending` với event `Insufficient cpu`. Scheduler đã kiểm tra điều gì và cần xem những thông tin nào trên node?
3. `kubectl cordon` khác `kubectl drain` ở điểm nào? Lệnh nào có thể làm Pod đang chạy bị eviction?
4. HPA tăng replica từ ba lên sáu. Điều gì xảy ra với Pod mới và Pod cũ?
5. Một node có taint `NoSchedule`. Pod có toleration tương ứng có chắc chắn được scheduler chọn vào node đó không? Vì sao?
6. Khi nào nên cân nhắc Descheduler? Cần kiểm tra những điều kiện an toàn nào trước khi bật eviction policy?
7. Vì sao preemption không nên được xem là cơ chế cân bằng lại tải của cluster?

Người học nắm vững chủ đề khi có thể xác định Pod nào cần quyết định lập lịch, giải thích cách scheduler lọc và xếp hạng node, và nhận biết khi nào cần một cơ chế eviction hoặc cân bằng riêng để thay đổi vị trí workload đang chạy. Sự phân biệt này giúp tránh kỳ vọng sai về hành vi scheduler và hỗ trợ lập kế hoạch mở rộng, bảo trì, tự phục hồi và vận hành cluster an toàn.
