# Phân biệt lập lịch thông thường với ưu tiên và thu hồi tài nguyên

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, scheduling là quá trình chọn node phù hợp để chạy một Pod. Ở chế độ thông thường, scheduler chỉ xét các node đáp ứng yêu cầu tài nguyên và ràng buộc của Pod rồi chọn node có điểm phù hợp. Khi cluster thiếu chỗ, Pod có thể tiếp tục ở trạng thái `Pending` cho tới khi tài nguyên được giải phóng hoặc cluster được mở rộng.

Kubernetes còn có cơ chế ưu tiên và preemption. Người vận hành gán mức ưu tiên cho Pod thông qua `PriorityClass`. Pod có ưu tiên cao được đưa lên trước trong hàng đợi scheduling; nếu không node nào đáp ứng, scheduler có thể chọn một node và thu hồi các Pod có ưu tiên thấp hơn để tạo chỗ. Cơ chế này khác với eviction do kubelet khi node bị áp lực tài nguyên. Phân biệt đúng các cơ chế giúp dự đoán workload nào có thể bị gián đoạn và thiết kế chính sách ưu tiên phù hợp.

## 1. Lập lịch thông thường chọn node như thế nào?

Kubernetes scheduler theo dõi các Pod chưa được gán node. Khi nhận một Pod cần lập lịch, scheduler đánh giá những node trong cluster và tìm node đáp ứng các điều kiện bắt buộc. Quá trình khái niệm thường gồm ba phần:

1. **Filter:** loại các node không phù hợp.
2. **Score:** chấm điểm các node còn lại theo những tiêu chí ưu tiên.
3. **Bind:** ghi nhận Pod được gán vào node đã chọn thông qua Kubernetes API.

Các phiên bản Kubernetes hiện đại triển khai các bước này bằng framework scheduler và nhiều plugin. Có thể hình dung luồng cơ bản như sau:

```mermaid
flowchart TD
    A[Pod chưa được gán node] --> B[Đưa vào hàng đợi scheduling]
    B --> C[Filter: loại node không phù hợp]
    C --> D{Còn node khả thi?}
    D -->|Không| E[Pod tiếp tục Pending]
    D -->|Có| F[Score: chấm điểm node]
    F --> G[Chọn node có điểm phù hợp]
    G --> H[Bind Pod vào node]
    H --> I[Kubelet trên node nhận Pod]
```

Filter kiểm tra các điều kiện cứng. Ví dụ, node phải có đủ tài nguyên theo `requests`; nhãn node phải khớp với `nodeSelector` hoặc node affinity bắt buộc; Pod phải toleration được các taint liên quan; ràng buộc Pod affinity/anti-affinity, topology, cổng host và volume phải có thể thỏa mãn. Một node có nhiều CPU trống vẫn có thể bị loại nếu Pod yêu cầu zone khác hoặc không chấp nhận taint của node.

Score được dùng sau khi đã tìm được các node khả thi. Scheduler có thể ưu tiên node phân bố Pod cân bằng, phù hợp với affinity dạng preferred, tận dụng tài nguyên hợp lý hoặc đáp ứng các tiêu chí của plugin đang bật. Điểm cao hơn biểu thị node phù hợp hơn theo chính sách hiện hành; nó không phải cam kết hiệu năng của ứng dụng.

Bind ghi nhận quyết định scheduling. Scheduler không tự chạy container. Kubelet trên node được gán sẽ nhận mô tả Pod, phối hợp với container runtime để tải image và khởi chạy container. Vì vậy, Pod đã được bind vẫn có thể gặp lỗi image, volume, cấu hình hoặc readiness sau đó.

## 2. Requests quyết định khả năng đặt Pod

Scheduler chủ yếu dùng resource requests để tính khả năng đặt Pod lên node. `requests` biểu thị lượng CPU và bộ nhớ mà workload yêu cầu để được lập lịch; `limits` đặt giới hạn sử dụng ở tầng thực thi. Một node có thể đang dùng CPU thực tế thấp nhưng không còn đủ CPU request chưa được phân bổ để nhận Pod mới.

Ví dụ, node có 8 CPU và tổng CPU requests của các Pod hiện tại là 7 CPU. Một Pod mới yêu cầu 2 CPU sẽ không vừa theo phép tính scheduling thông thường, dù biểu đồ CPU usage hiện tại chỉ báo 30%. Scheduler phải dựa vào requests và các điều kiện khác, không dự đoán rằng ứng dụng sẽ luôn dùng ít CPU hơn mức đã yêu cầu.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: ghcr.io/example/report-worker:1.0.0
      resources:
        requests:
          cpu: "2"
          memory: 2Gi
        limits:
          cpu: "3"
          memory: 4Gi
```

Nếu không node nào còn đủ requests hoặc thỏa mãn ràng buộc, Pod có thể ở `Pending` với sự kiện `FailedScheduling`. Scheduler không tự động dừng Pod khác chỉ vì một Pod mới không vừa; đó là hành vi của lập lịch thông thường. Việc thu hồi tài nguyên chỉ diễn ra khi có chính sách preemption phù hợp hoặc một cơ chế eviction riêng được kích hoạt.

## 3. Ưu tiên Pod bằng PriorityClass

`PriorityClass` là tài nguyên cluster-scoped dùng để định nghĩa mức ưu tiên. Pod tham chiếu tới lớp này qua `spec.priorityClassName`. Giá trị số càng lớn thì mức ưu tiên càng cao. Nếu không khai báo PriorityClass, Pod thường nhận ưu tiên mặc định bằng 0; cluster có thể định nghĩa một lớp global default để áp dụng cho Pod không chỉ định lớp.

Ví dụ tạo hai lớp cho workload thông thường và dịch vụ quan trọng:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: batch-low
value: 100
globalDefault: false
description: "Tác vụ batch có thể chờ khi cluster thiếu tài nguyên."
---
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: production-critical
value: 100000
globalDefault: false
description: "Dịch vụ sản xuất cần được ưu tiên lập lịch."
```

Pod sử dụng lớp ưu tiên trong PodSpec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-api
spec:
  priorityClassName: production-critical
  containers:
    - name: api
      image: ghcr.io/example/checkout-api:3.2.0
      resources:
        requests:
          cpu: 500m
          memory: 512Mi
```

PriorityClass chỉ xác định thứ tự ưu tiên và khả năng tham gia preemption. Nó không tự cấp thêm CPU hoặc bộ nhớ, không dành sẵn node và không làm ứng dụng chạy nhanh hơn. Nếu mọi node đều thiếu tài nguyên hoặc không thỏa mãn ràng buộc cứng, Pod ưu tiên cao vẫn có thể `Pending`.

Giá trị priority cũng không thay thế QoS class. QoS (`Guaranteed`, `Burstable`, `BestEffort`) được xác định từ requests và limits của container; PriorityClass là chính sách ưu tiên scheduling. Một Pod `Guaranteed` không mặc nhiên có priority cao, và Pod priority cao không mặc nhiên là `Guaranteed`.

## 4. Priority ảnh hưởng đến hàng đợi scheduling

Scheduler dùng priority để sắp xếp các Pod đang chờ. Pod có priority cao hơn thường được xử lý trước Pod có priority thấp hơn. Điều này giúp workload quan trọng có cơ hội được xem xét sớm khi tài nguyên được giải phóng hoặc node mới được thêm vào cluster.

Tuy nhiên, ưu tiên trong hàng đợi không bảo đảm Pod sẽ được lập lịch trước mọi Pod đang chạy. Nếu một Pod ưu tiên cao không có node khả thi, scheduler có thể xem xét preemption. Nếu preemption không thể làm cho bất kỳ node nào phù hợp, Pod tiếp tục chờ.

Không nên gán priority cao cho tất cả workload. Nếu mọi ứng dụng đều được đánh dấu quan trọng, thứ tự ưu tiên mất ý nghĩa và các workload có thể cạnh tranh bằng cách đẩy nhau khỏi node. Nên phân loại theo mức độ ảnh hưởng nghiệp vụ, thời hạn xử lý và khả năng trì hoãn; các tác vụ batch, thử nghiệm hoặc có thể retry thường phù hợp với mức thấp hơn dịch vụ phục vụ người dùng.

## 5. Preemption: thu hồi Pod ưu tiên thấp để tạo chỗ

Preemption là cơ chế scheduler dùng khi một Pod có ưu tiên cao không thể được lập lịch trên node nào. Scheduler có thể tìm một node mà việc loại bỏ một hoặc nhiều Pod có priority thấp hơn sẽ khiến Pod đang chờ trở nên khả thi. Các Pod bị chọn được gọi là victim Pods.

Quy trình khái niệm:

1. Scheduler lấy Pod ưu tiên cao từ hàng đợi và thử Filter trên các node.
2. Nếu không có node khả thi, scheduler đánh giá khả năng preemption trên từng node.
3. Scheduler xem xét những Pod có priority thấp hơn trên node ứng viên và xác định tập victim có thể giải phóng đủ tài nguyên, đồng thời đánh giá ảnh hưởng tới các ràng buộc khác.
4. Scheduler chọn node phù hợp và đánh dấu node được đề cử cho Pod đang chờ; trường `status.nominatedNodeName` có thể phản ánh đề cử này.
5. Các victim được yêu cầu kết thúc theo quy trình xóa Pod và grace period. Sau khi tài nguyên được giải phóng và node vẫn khả thi, Pod ưu tiên cao có thể được bind.

```mermaid
flowchart TD
    A[Pod priority cao đang Pending] --> B[Không có node khả thi]
    B --> C[Đánh giá preemption trên các node]
    C --> D{Có node khả thi sau khi thu hồi Pod thấp hơn?}
    D -->|Không| E[Tiếp tục Pending]
    D -->|Có| F[Chọn node và tập victim]
    F --> G[Đề cử node, yêu cầu kết thúc victim]
    G --> H[Chờ grace period và tài nguyên được giải phóng]
    H --> I[Scheduling lại và bind nếu node vẫn phù hợp]
```

Ví dụ, node có 8 CPU requests. Các Pod đang chiếm 7 CPU requests, trong đó có một Pod batch priority thấp yêu cầu 2 CPU. Pod API ưu tiên cao cần 2 CPU nên không thể vừa. Nếu loại Pod batch đó, tổng requests còn lại là 5 CPU; Pod API có thể được đặt nếu bộ nhớ, taint, affinity, volume và các điều kiện khác cũng phù hợp.

Preemption không phải lúc nào cũng chọn đúng một Pod hoặc luôn thành công. Scheduler có thể cần xem xét nhiều victim, Pod có thể mất thời gian kết thúc, node có thể bị một Pod khác chiếm chỗ trước khi bind, hoặc các ràng buộc vẫn không thể thỏa mãn sau khi thu hồi. Khi đó Pod ưu tiên cao vẫn có thể Pending.

## 6. `preemptionPolicy`: Pod nào được phép thu hồi Pod khác?

Mặc định, Pod có thể preempt các Pod có priority thấp hơn. Trường `preemptionPolicy` cho phép tắt khả năng chủ động preempt của một Pod bằng giá trị `Never`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: important-batch
spec:
  priorityClassName: production-critical
  preemptionPolicy: Never
  containers:
    - name: job
      image: ghcr.io/example/important-batch:1.0.0
      resources:
        requests:
          cpu: "1"
          memory: 1Gi
```

Pod này vẫn có mức ưu tiên cao trong hàng đợi scheduling nhưng không chủ động thu hồi Pod ưu tiên thấp hơn để tạo chỗ. Nó vẫn có thể bị một Pod có priority cao hơn preempt. Chính sách này phù hợp khi muốn đưa workload lên trước trong hàng đợi nhưng không muốn nó làm gián đoạn các workload đang chạy.

Preemption không diễn ra giữa các Pod cùng priority theo cơ chế ưu tiên thông thường. Một Pod priority cao hơn cũng không thể preempt Pod có priority bằng hoặc cao hơn nó. Nếu cluster thiếu tài nguyên và không có victim phù hợp, giải pháp có thể là chờ, giảm requests, thay đổi ràng buộc hoặc bổ sung node.

## 7. PodDisruptionBudget và giới hạn bảo vệ victim

PodDisruptionBudget (PDB) mô tả mức gián đoạn tự nguyện mà một ứng dụng có thể chấp nhận, thường thông qua `minAvailable` hoặc `maxUnavailable`. Scheduler preemption có xét tới PDB khi chọn victim và cố gắng hạn chế vi phạm ngân sách. Tuy nhiên, đây là nỗ lực tốt nhất: nếu không có cách preempt nào đáp ứng được Pod ưu tiên cao mà không vi phạm PDB, scheduler vẫn có thể thực hiện preemption gây vi phạm PDB.

Do đó, PDB không phải lá chắn tuyệt đối chống preemption. PDB cũng không tạo thêm tài nguyên, không bảo đảm Pod thay thế đã sẵn sàng ngay và không thay thế việc phân bổ capacity cho workload quan trọng. Cần kết hợp PDB với requests thực tế, số replica dự phòng, topology spread và kế hoạch capacity.

Ví dụ PDB cho dịch vụ có ba replica:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
```

PDB này yêu cầu duy trì tối thiểu hai Pod khả dụng đối với các thao tác disruption được PDB hỗ trợ. Nếu một victim thuộc dịch vụ này bị preempt, scheduler cố gắng chọn phương án khác ít vi phạm ngân sách hơn. Khi không có lựa chọn khác, PDB vẫn có thể bị vi phạm; vì vậy không nên coi `minAvailable` là cam kết rằng không Pod nào bị thu hồi.

## 8. Phân biệt preemption với eviction do node pressure

Trong vận hành Kubernetes, từ “eviction” có thể mô tả nhiều cơ chế. Cần phân biệt ít nhất ba tình huống:

| Cơ chế | Thành phần khởi tạo | Lý do | Mục tiêu |
|---|---|---|---|
| Scheduling thông thường | kube-scheduler | Pod chưa được gán node | Tìm node phù hợp mà không thu hồi Pod đang chạy |
| Scheduler preemption | kube-scheduler | Pod ưu tiên cao không có node khả thi | Thu hồi Pod priority thấp hơn để Pod ưu tiên cao có thể được lập lịch |
| Node-pressure eviction | kubelet trên node | Node thiếu bộ nhớ, dung lượng đĩa, inode hoặc tài nguyên cục bộ khác | Bảo vệ node bằng cách kết thúc Pod để giảm áp lực tài nguyên |

Node-pressure eviction không phải là scheduler preemption. Kubelet theo dõi các ngưỡng áp lực tài nguyên và có thể evict Pod khi node vượt ngưỡng. Việc lựa chọn Pod bị evict xét tới trạng thái sử dụng tài nguyên so với requests và priority theo quy tắc eviction của kubelet. Mục tiêu là giữ node hoạt động, không phải tạo chỗ cho một Pod ưu tiên cao đang chờ ở node khác.

Eviction do node pressure là dạng gián đoạn không tự nguyện và không được PDB ngăn chặn. Kubelet có thể cấp thời gian kết thúc cho Pod tùy loại eviction và cấu hình; trong tình huống khẩn cấp như thiếu bộ nhớ nghiêm trọng, tiến trình có thể bị kết thúc nhanh. Pod do Deployment hoặc StatefulSet quản lý có thể được controller tạo lại, nhưng Pod mới cần được lập lịch và vẫn có thể Pending nếu cluster thiếu capacity.

## 9. Phân biệt eviction với thao tác drain node

`kubectl drain` là thao tác bảo trì node thông qua Eviction API. Nó yêu cầu di chuyển hoặc kết thúc các Pod phù hợp trước khi node được bảo trì. Đây là voluntary disruption và thường phải tôn trọng PDB. `kubectl drain` không phải scheduler preemption và cũng không phải node-pressure eviction.

Ba cơ chế có thể cùng xuất hiện trong một cluster nhưng xuất phát từ nguyên nhân khác nhau:

- Scheduler preemption: cần chỗ cho Pod ưu tiên cao.
- Node-pressure eviction: node cần giải phóng tài nguyên để tự bảo vệ.
- Drain/eviction API: người vận hành chủ động đưa Pod khỏi node để bảo trì hoặc thay đổi hạ tầng.

Khi đọc Events, cần xác định ai khởi tạo hành động và lý do cụ thể. Chỉ dựa vào việc Pod bị xóa hoặc trạng thái `Failed` không đủ để biết nó bị preempt, bị node-pressure eviction hay bị drain.

## 10. Priority không thay thế capacity planning

Priority và preemption giúp phân bổ tài nguyên trong tình huống cạnh tranh, nhưng không tạo thêm tài nguyên vật lý. Nếu Pod ưu tiên cao yêu cầu 6 CPU trong khi mỗi node chỉ có tối đa 4 CPU khả dụng, preemption trên các node đó không thể làm Pod vừa. Tương tự, preemption không sửa được lỗi image, volume không thể attach, taint không có toleration hoặc node affinity không có node đáp ứng.

Các lựa chọn xử lý khi Pod ưu tiên cao vẫn Pending gồm:

- Kiểm tra `requests` có phản ánh nhu cầu thực tế và có thể tối ưu mà vẫn an toàn không.
- Xác minh node selector, affinity, taint/toleration, topology và volume constraints.
- Bổ sung node hoặc dùng Cluster Autoscaler nếu cluster có cấu hình hỗ trợ.
- Đặt quota và giới hạn số workload theo nhóm để workload ưu tiên cao có capacity phù hợp.
- Giảm hoặc tạm dừng workload thấp ưu tiên theo chính sách vận hành đã thống nhất.

Không nên dùng priority cao để bù cho việc thiếu capacity kéo dài. Nếu một dịch vụ luôn cần được phục vụ, cần dành capacity dự phòng, theo dõi headroom và kiểm thử kịch bản mất node. Preemption nên là cơ chế bảo vệ trong tình huống cạnh tranh, không phải chiến lược capacity duy nhất.

## 11. Chọn chính sách ưu tiên hợp lý

Một mô hình phân lớp đơn giản có thể gồm:

| Nhóm workload | Mức ưu tiên tương đối | Cách xử lý khi thiếu tài nguyên |
|---|---|---|
| Control plane và thành phần hệ thống thiết yếu | Rất cao, dùng các lớp hệ thống do nền tảng định nghĩa | Bảo vệ theo hướng dẫn của nhà cung cấp cluster; không tự gán lớp hệ thống cho ứng dụng thông thường. |
| API phục vụ giao dịch người dùng | Cao | Có capacity dự phòng; có thể preempt workload batch thấp hơn khi cần. |
| Worker nghiệp vụ có deadline | Trung bình | Chờ hoặc preempt workload có ưu tiên thấp hơn nếu chính sách cho phép. |
| Batch, báo cáo, phân tích có thể chạy lại | Thấp | Có thể chờ tài nguyên hoặc bị preempt; cần retry/checkpoint an toàn. |
| Tác vụ thử nghiệm, phát triển | Thấp nhất | Chạy khi còn capacity và chấp nhận bị gián đoạn. |

Các lớp hệ thống như `system-cluster-critical` và `system-node-critical` dành cho thành phần thiết yếu của Kubernetes hoặc node. Không nên gán chúng cho ứng dụng nghiệp vụ để “đảm bảo” scheduling; làm vậy có thể khiến ứng dụng đẩy workload hệ thống hoặc thành phần khác ra khỏi node.

Nên ghi rõ chủ sở hữu PriorityClass, mục đích, giá trị và quy trình thay đổi. Tránh tạo nhiều lớp có giá trị gần nhau mà không có khác biệt chính sách rõ ràng. Một lớp ưu tiên chỉ hữu ích khi tổ chức hiểu workload nào có thể bị thu hồi để nhường chỗ cho workload nào.

## 12. Quan sát và chẩn đoán scheduling/preemption

Khi Pod ở `Pending`, trước tiên hãy đọc Events để phân biệt không có node phù hợp, thiếu tài nguyên hay đang chờ preemption. Các lệnh sau thường hữu ích:

```bash
# Xem Pod và node được gán
kubectl get pods -A -o wide

# Xem nguyên nhân scheduling của Pod
kubectl describe pod <pod-name>

# Xem các lớp ưu tiên
kubectl get priorityclass
kubectl describe priorityclass production-critical

# Xem PDB và trạng thái khả dụng của ứng dụng
kubectl get pdb -A

# Xem capacity và tình trạng node
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -A

# Xem sự kiện mới nhất trong cluster
kubectl get events -A --sort-by=.lastTimestamp
```

Có thể xem thêm priority và node được đề cử của Pod:

```bash
kubectl get pod <pod-name> -o jsonpath='{.spec.priorityClassName}{"\t"}{.spec.priority}{"\t"}{.status.nominatedNodeName}{"\n"}'
```

`nominatedNodeName` cho biết scheduler đã đề cử node cho Pod trong quá trình preemption; nó không đồng nghĩa Pod đã được bind hoặc chắc chắn sẽ chạy ở node đó. Scheduler có thể đánh giá lại nếu trạng thái node thay đổi hoặc một Pod khác chiếm tài nguyên trước.

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| `FailedScheduling: Insufficient cpu` hoặc `Insufficient memory` | Requests còn thiếu capacity; xem có preemption khả thi hay không. |
| Event đề cập preemption hoặc victim | Xác định Pod nào bị thu hồi, priority của chúng và ảnh hưởng tới dịch vụ. |
| Pod có `nominatedNodeName` nhưng vẫn Pending | Scheduler đang chờ victim kết thúc hoặc đang đánh giá lại node. |
| Pod Pending dù có node còn CPU | Kiểm tra memory, taint, affinity, topology, volume và các ràng buộc cứng khác. |
| Pod bị `Evicted` và node báo `MemoryPressure`/`DiskPressure` | Kiểm tra node-pressure eviction, usage, requests, log và dung lượng node. |
| Pod bị kết thúc khi `kubectl drain` | Kiểm tra thao tác Eviction API, PDB và Events của node. |

## 13. Tình huống thực tế: API ưu tiên cao và batch ưu tiên thấp

Một cluster có một node còn 2 CPU requests chưa phân bổ. Dịch vụ API cần 2 CPU nhưng Pod mới chưa được lập lịch vì một Pod batch priority thấp đang chiếm phần capacity còn lại. Scheduler xem xét preemption và xác định rằng nếu Pod batch bị kết thúc thì API có thể vừa trên node, với điều kiện các ràng buộc khác đều phù hợp.

Scheduler chọn victim, đề cử node và yêu cầu Pod batch kết thúc. Pod batch nhận quy trình graceful termination theo grace period của nó. Khi tài nguyên được giải phóng, scheduler có thể bind Pod API vào node. Controller của batch workload có thể tạo Pod thay thế nếu số replica mong muốn chưa đổi; Pod thay thế sẽ chờ scheduling theo priority của nó.

Để batch không mất kết quả, ứng dụng cần lưu checkpoint hoặc ghi kết quả theo cách idempotent trước khi thoát. Để API không chiếm hết cluster, tổ chức cần giới hạn số Pod priority cao và giữ capacity cho workload hệ thống. Cả hai phía đều cần chính sách rõ ràng: API được ưu tiên vì tác động người dùng; batch có thể bị gián đoạn vì có thể chạy lại.

## 14. Những điểm cần nắm vững

- Scheduling thông thường gồm filter, score và bind; scheduler chọn node phù hợp mà không tự thu hồi Pod đang chạy.
- Requests là cơ sở quan trọng để scheduler đánh giá khả năng đặt Pod; usage thực tế thấp không đồng nghĩa node còn capacity theo requests.
- PriorityClass xác định thứ tự ưu tiên và khả năng preemption; nó không tạo thêm CPU, bộ nhớ hoặc node.
- Scheduler preemption có thể thu hồi Pod có priority thấp hơn để đặt Pod ưu tiên cao; Pod bằng hoặc cao hơn không bị preempt theo cơ chế này.
- `preemptionPolicy: Never` giữ ưu tiên trong hàng đợi nhưng ngăn Pod chủ động preempt workload khác.
- PDB được scheduler cân nhắc khi chọn victim nhưng không phải bảo đảm tuyệt đối chống preemption.
- Node-pressure eviction do kubelet khởi tạo để bảo vệ node; nó khác scheduler preemption và không được PDB ngăn chặn.
- Drain node qua Eviction API là voluntary disruption, có tương tác với PDB và khác hai cơ chế trên.
- Priority cần đi cùng capacity planning, quota, giám sát và thiết kế retry/checkpoint cho workload có thể bị thu hồi.

Khi phân biệt được scheduling thông thường, ưu tiên, preemption và eviction do node pressure, người vận hành có thể giải thích vì sao Pod đang chờ, vì sao một Pod đang chạy bị thu hồi và cách bảo vệ workload quan trọng mà vẫn sử dụng cluster hiệu quả.
