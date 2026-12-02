# Lập phương án xử lý cụm bị thiếu năng lực, mất nút hoặc gián đoạn mạng

## 1. Vì sao cần phương án ứng phó cấp cụm?

Một Kubernetes cluster có thể gặp nhiều sự cố cùng lúc hoặc nối tiếp nhau: tải tăng vượt capacity, một node mất nguồn, cả node pool trong một zone không truy cập được, control plane mất kết nối với worker, hoặc mạng giữa các Pod bị phân vùng. Mỗi tình huống tác động tới một phần khác nhau của hệ thống và cần cách xử lý riêng.

Khi cluster thiếu năng lực, Pod có thể ở trạng thái Pending dù Deployment vẫn yêu cầu đủ replica. Khi node mất, workload trên node có thể ngừng phục vụ hoặc bị đánh dấu không sẵn sàng. Khi mạng bị chia cắt, một số thành phần vẫn chạy trong khi control plane không còn quan sát hoặc điều khiển được chúng. Nếu phản ứng bằng cách xóa Pod, scale replica hoặc khởi động writer mới mà chưa hiểu trạng thái cũ, sự cố có thể lan rộng thành mất dữ liệu, split-brain hoặc quá tải dây chuyền.

Phương án ứng phó cần trả lời bốn câu hỏi:

1. Thành phần nào đang lỗi và phạm vi ảnh hưởng nằm ở node, zone, network path hay toàn cluster?
2. Workload quan trọng nào cần được bảo vệ trước, và còn bao nhiêu capacity an toàn?
3. Dữ liệu, quorum và quyền ghi có còn nhất quán khi node hoặc mạng bị phân vùng không?
4. Cần khôi phục theo thứ tự nào, với điều kiện xác minh nào trước khi đưa cluster về hoạt động bình thường?

Mục tiêu vận hành là duy trì dịch vụ thiết yếu, hạn chế sự cố lan rộng, bảo vệ dữ liệu và phục hồi có kiểm chứng. Kubernetes cung cấp scheduling, self-healing, eviction, autoscaling và service discovery; các cơ chế đó không thay thế kế hoạch capacity, fencing, backup, quorum hoặc quy trình xử lý sự cố.

## 2. Phân loại failure domain và phạm vi ảnh hưởng

Trước khi chọn hành động, xác định failure domain. Một sự cố có thể ảnh hưởng một process, một Pod, một node, một zone, một đường mạng hoặc control plane.

| Failure domain | Dấu hiệu thường gặp | Ảnh hưởng có thể có |
|---|---|---|
| Container/process | Container restart, probe fail, application error | Một container hoặc Pod không phục vụ |
| Pod | Pod Pending, CrashLoopBackOff, NotReady | Một replica hoặc một workload |
| Node | Node NotReady, kubelet heartbeat mất, pressure condition | Nhiều Pod cùng node |
| Node pool | Nhiều node cùng thiếu capacity hoặc provisioning lỗi | Một nhóm workload hoặc vùng compute |
| Zone/failure domain | Nhiều node, storage hoặc network endpoint cùng mất | Replica tập trung trong zone bị ảnh hưởng |
| Pod-to-Pod network | DNS, routing, CNI hoặc policy lỗi | Giao tiếp service nội bộ |
| Node-to-control-plane | Node không gửi heartbeat hoặc API không truy cập được | Control plane mất khả năng quan sát/điều khiển node |
| Control plane/quorum | API server hoặc datastore control plane không sẵn sàng | Thao tác quản trị, scheduling và reconciliation bị gián đoạn |
| External dependency | Cloud API, registry, DNS, storage hoặc provider lỗi | Provisioning, startup hoặc request phụ thuộc dịch vụ ngoài |

Không kết luận toàn cluster đã sập chỉ vì API server không truy cập được. Workload hiện hữu có thể tiếp tục chạy và phục vụ traffic trong một thời gian dù control plane mất khả năng điều khiển. Ngược lại, API server vẫn hoạt động không chứng minh data plane hoặc mạng ứng dụng đang khỏe.

### 2.1. Tách control plane và data plane

- **Control plane:** API server, scheduler, controller manager và datastore của cluster. Nó lưu trạng thái mong muốn, tiếp nhận thao tác và điều phối thay đổi.
- **Data plane:** node, kubelet, container runtime, CNI, service routing và các process ứng dụng. Đây là nơi workload thực sự chạy và xử lý traffic.

Một node có thể mất kết nối tới API server nhưng container trên node vẫn chạy. Node khác có thể tiếp tục phục vụ traffic trong khi scheduler không thể cập nhật Pod. Khi mạng trở lại, trạng thái quan sát được có thể thay đổi nhanh do node gửi lại heartbeat và controller tiếp tục reconcile.

Khi control plane hoặc mạng bị gián đoạn, hãy phân biệt:
- API request có thực hiện được không?
- Pod hiện hữu có còn xử lý request không?
- Node có còn gửi heartbeat không?
- Các replica có giao tiếp được với nhau và với storage không?
- Hệ thống stateful có còn duy trì một leader/writer hợp lệ không?

## 3. Chuẩn bị trước sự cố: biết giới hạn capacity

Capacity không chỉ là tổng CPU và RAM. Scheduler cần tài nguyên phù hợp với requests, topology, taints, volume, thiết bị và các giới hạn của node.

### 3.1. Capacity khả dụng khác với usage hiện tại

Các khái niệm cần phân biệt:

- **Capacity:** tổng tài nguyên phần cứng hoặc giới hạn mà node cung cấp.
- **Allocatable:** phần tài nguyên node dành cho Pod sau khi trừ phần giữ cho hệ điều hành và thành phần Kubernetes.
- **Requests:** lượng tài nguyên Pod yêu cầu để scheduler đặt Pod và tính mức cấp phát.
- **Limits:** mức giới hạn runtime cho CPU/memory hoặc tài nguyên tương ứng.
- **Usage:** mức sử dụng thực tế tại thời điểm đo.

Scheduler chủ yếu dùng requests và allocatable để đánh giá khả năng đặt Pod. Một node có CPU usage thấp vẫn có thể không nhận thêm Pod vì requests đã chiếm phần lớn allocatable. Ngược lại, requests quá thấp so với usage thực tế khiến node dễ bị quá tải khi tải tăng.

Ngoài CPU và memory, cần theo dõi:

- Số Pod tối đa trên node và giới hạn Pod density.
- IP address khả dụng trong subnet/CNI.
- Ephemeral storage và inode.
- Số volume có thể attach vào một node.
- Giới hạn IOPS/throughput của storage.
- GPU hoặc thiết bị chuyên dụng.
- Network bandwidth và connection tracking.
- Cloud quota, quota instance và giới hạn API provisioning.

### 3.2. Dự trữ headroom

Không lập kế hoạch để cluster luôn chạy sát 100% allocatable. Cần giữ headroom để hấp thụ burst, thay thế node lỗi, rollout và các Pod hệ thống.

Ví dụ minh họa: một cluster có 6 node giống nhau, mỗi node có 8 vCPU allocatable. Tổng allocatable là 48 vCPU. Nếu workload requests đang chiếm 32 vCPU, phần còn lại theo requests là 16 vCPU. Nếu mục tiêu là vẫn chịu được mất một node, cần kiểm tra sau khi mất 8 vCPU còn lại 40 vCPU có đủ cho workload thiết yếu và phần tăng tải hay không. Phép tính tổng này chỉ là bước đầu; topology, Pod slots, IP, affinity và storage có thể khiến capacity phân tán không thể sử dụng hết.

Headroom nên được xác định theo:
- Mức tăng tải đột biến và tốc độ tăng tải.
- Thời gian node pool cần để provision node mới.
- Mức capacity phải giữ lại khi mất một node hoặc một zone.
- Số replica tối thiểu để giữ SLO.
- Overhead của kube-system, DaemonSet và agent node-level.
- Giới hạn quota và subnet IP của nhà cung cấp.

### 3.3. Kiểm tra capacity bằng Kubernetes

```bash
kubectl get nodes -o wide
kubectl describe nodes
kubectl top nodes
kubectl get pods -A -o wide
kubectl get pods -A --field-selector=status.phase=Pending
```

`kubectl top` hiển thị usage hiện tại, thường cần Metrics Server. Nó không thay thế việc tính requests/allocatable hoặc kiểm tra scheduling constraints. Khi Pod Pending, xem event cụ thể bằng `kubectl describe pod` để biết scheduler đang thiếu CPU, memory, Pod slots, volume, taint tolerance hay topology.

## 4. Thiết kế ưu tiên workload khi capacity suy giảm

Khi cluster mất node hoặc thiếu tài nguyên, không phải workload nào cũng có mức quan trọng như nhau. Cần xác định thứ tự duy trì và cách giảm tải.

Một ma trận phân loại mẫu:

| Nhóm | Ví dụ | Hành động khi thiếu capacity |
|---|---|---|
| Tier 0: nền tảng thiết yếu | DNS, CNI, CSI, control-plane agent | Bảo vệ capacity và quyền chạy; theo dõi riêng |
| Tier 1: dịch vụ cốt lõi | API giao dịch, identity, service quan trọng | Giữ replica tối thiểu và SLO; ưu tiên khôi phục |
| Tier 2: xử lý nền quan trọng | Queue consumer, scheduler nghiệp vụ | Giảm concurrency có kiểm soát; giữ backlog trong giới hạn |
| Tier 3: không cấp thiết | Batch, report, analytics, staging | Tạm dừng, giảm replica hoặc hoãn lịch chạy |
| Tier 4: tác vụ có thể bỏ | Job thử nghiệm, workload tạm | Dừng hoặc xóa theo chính sách owner |

Phân loại phải dựa trên nghiệp vụ, dependency và hậu quả khi dừng. Không mặc định mọi Pod trong kube-system đều có cùng mức ưu tiên hoặc mọi workload production đều quan trọng ngang nhau.

### 4.1. PriorityClass và preemption

Kubernetes PriorityClass cho phép scheduler ưu tiên Pod có priority cao hơn. Khi không còn node phù hợp, scheduler có thể preempt Pod priority thấp hơn để tạo chỗ cho Pod ưu tiên cao.

Ví dụ:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: business-critical
value: 100000
globalDefault: false
description: "Dành cho workload nghiệp vụ cốt lõi đã được phê duyệt"
```

Pod tham chiếu class:

```yaml
spec:
  priorityClassName: business-critical
```

PriorityClass không tạo thêm capacity và không bảo đảm Pod sẽ schedule được nếu thiếu node phù hợp, quota, IP hoặc storage. Preemption cũng có thể gây gián đoạn workload bị chọn làm nạn nhân. Không gán priority cao cho mọi team vì khi tất cả cùng ưu tiên cao, cơ chế không còn phân biệt được thứ tự.

Trước khi bật preemption, xác định:
- Workload nào được phép bị preempt.
- Pod nào có PDB và replica thay thế.
- Stateful workload có thể chịu disruption không.
- Pod ưu tiên cao có thực sự cần CPU/memory/placement tương ứng không.
- Cơ chế quota và admission có ngăn team tự nâng priority không.

PDB có thể ảnh hưởng quyết định chọn victim của scheduler nhưng không nên coi PDB là bảo đảm tuyệt đối rằng preemption không gây gián đoạn. Cần kiểm thử hành vi trên phiên bản cluster thực tế.

### 4.2. Giảm tải trước khi scale

Nếu dependency đã bão hòa, scale mọi Pod lên có thể làm tình hình tệ hơn. Các biện pháp giảm tải:

- Giảm concurrency ở API hoặc consumer.
- Dùng rate limit và backpressure để giới hạn request/message mới.
- Tạm dừng batch hoặc workload không cấp thiết.
- Giảm mức fan-out hoặc tắt tính năng không thiết yếu theo feature flag.
- Cache hoặc phục vụ dữ liệu stale trong giới hạn nghiệp vụ cho phép.
- Giới hạn retry để tránh retry storm.
- Giữ queue backlog trong ngưỡng có thể drain sau sự cố.

Không xóa Job hoặc giảm replica tùy tiện khi chưa xác định side effect, dữ liệu và cách khôi phục.

## 5. Ứng phó khi cluster thiếu năng lực

Dấu hiệu thiếu capacity có thể xuất hiện dưới nhiều dạng: Pod Pending, CPU throttling, memory pressure, OOMKilled, DiskPressure, queue backlog tăng, request latency cao hoặc node autoscaler không tạo được node mới.

### 5.1. Xác định loại thiếu hụt

| Dấu hiệu | Khả năng | Hướng kiểm tra |
|---|---|---|
| Pod Pending, Insufficient CPU | CPU requests vượt allocatable còn lại | Node allocatable, requests, quota, workload không thiết yếu |
| Pod Pending, Insufficient memory | Không đủ memory theo requests | Requests, node pool, memory reservation |
| OOMKilled | Container vượt memory limit hoặc node chịu áp lực memory | Container memory, limit, node pressure, leak |
| CPU throttling cao | CPU limit quá thấp hoặc workload tăng tải | CPU usage, throttling, requests/limits |
| DiskPressure | Disk hoặc inode node thiếu | Image cache, container logs, ephemeral storage, volume |
| Pod không lấy được IP | CNI/subnet hết địa chỉ hoặc lỗi IPAM | Pod IP usage, subnet free IP, CNI events |
| Volume attach fail | Đạt giới hạn attach hoặc CSI/storage lỗi | Volume attachment, node limit, CSI controller |
| Autoscaler không thêm node | Cloud quota, node pool max, subnet hoặc scheduling constraint | Autoscaler logs/events, provider quota, node pool |
| Latency tăng nhưng CPU thấp | Dependency/network/lock/pool bottleneck | Trace, database, queue và external service |

Đọc event và metric cùng timestamp. Không kết luận thiếu CPU chỉ vì API chậm; có thể API đang chờ database hoặc mạng.

### 5.2. Khôi phục capacity theo thứ tự

Một thứ tự xử lý phổ biến:

1. **Ổn định tải:** giảm retry, áp dụng rate limit/backpressure và dừng batch không thiết yếu.
2. **Bảo vệ nền tảng:** xác nhận DNS, CNI, CSI, node agent và control plane còn đủ tài nguyên.
3. **Giải phóng capacity an toàn:** scale down hoặc pause workload Tier 3/4 theo owner/runbook.
4. **Khôi phục node capacity:** sửa node lỗi hoặc provision node mới.
5. **Kiểm tra ràng buộc placement:** affinity, taints, topology spread, Pod slots, IP và volume.
6. **Khôi phục replica quan trọng:** scale workload cốt lõi theo giới hạn dependency.
7. **Quan sát ổn định:** latency, error rate, queue age, resource pressure và restart.
8. **Mở lại workload bị hoãn:** theo từng nhóm và theo dõi tác động.

Không scale API và consumer đồng thời lên mức tối đa nếu database, provider hoặc connection pool chưa có headroom. Capacity của cluster và capacity của dependency phải được đánh giá cùng nhau.

### 5.3. Autoscaler có thể không giúp ngay

Cluster Autoscaler hoặc node provisioning controller chỉ thêm node khi cấu hình và hạ tầng cho phép. Những nguyên nhân thường khiến node mới không xuất hiện:

- Node pool đã đạt max size.
- Cloud account hết quota instance hoặc quota CPU.
- Subnet hết IP.
- Không có instance type phù hợp.
- Zone đang gặp sự cố hoặc provider không có capacity.
- Pod yêu cầu node label, taint, GPU hoặc volume topology không có trong node pool.
- Autoscaler không nhận diện được Pod Pending là có thể schedule trên node mới.
- Provisioning hoặc bootstrap node mất nhiều thời gian.

Khi autoscaler không tăng được node, kiểm tra event/log của autoscaler và giới hạn phía provider. Không lặp lại yêu cầu scale bằng tay nếu nguyên nhân là quota hoặc subnet; cần xử lý đúng giới hạn đó.

## 6. Ứng phó khi mất một node hoặc một nhóm node

Node có thể mất do power failure, kernel panic, disk failure, kubelet/runtime crash, network isolation hoặc cloud instance bị terminate.

### 6.1. Phát hiện node mất

```bash
kubectl get nodes -o wide
kubectl describe node worker-07
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-07
kubectl get events -A --sort-by=.lastTimestamp
```

Các trạng thái cần chú ý:

- `Ready=False`: node báo điều kiện không sẵn sàng.
- `Ready=Unknown`: control plane không nhận được heartbeat hoặc status update trong thời gian theo dõi.
- `MemoryPressure`, `DiskPressure`, `PIDPressure`: node chịu áp lực tài nguyên tương ứng.
- `NetworkUnavailable`: mạng node chưa được cấu hình hoặc không sẵn sàng theo báo cáo của thành phần mạng.

Node controller có thể thêm taint như `node.kubernetes.io/not-ready` hoặc `node.kubernetes.io/unreachable`. Thời gian phát hiện và eviction phụ thuộc cấu hình controller, toleration của Pod và phiên bản cluster. Không dựa vào một mốc thời gian cố định nếu chưa xác minh cấu hình.

### 6.2. Phân biệt node chết với node bị cô lập mạng

Đây là phân biệt quan trọng nhất trước khi xử lý workload stateful:

- **Node chết thật:** máy đã tắt hoặc runtime/process không thể tiếp tục chạy.
- **Node bị cô lập:** máy vẫn chạy nhưng không giao tiếp được với control plane hoặc các node khác.
- **Node chập chờn:** heartbeat và traffic lúc có lúc mất; Pod có thể restart hoặc network session bị gián đoạn.
- **Control plane mất kết nối tới node:** API không quan sát được trạng thái thực, dù process trên node có thể vẫn hoạt động.

Khi node bị cô lập, API server có thể đánh dấu Pod trên node không còn sẵn sàng và controller có thể tạo Pod thay thế ở nơi khác. Nhưng Pod cũ có thể vẫn đang chạy. Với ứng dụng stateless, rủi ro có thể được giới hạn bằng việc ngừng route traffic tới replica cũ. Với ứng dụng stateful, hai writer cùng hoạt động có thể gây split-brain hoặc hỏng dữ liệu.

Không force-delete Pod stateful hoặc attach volume vào node khác chỉ vì Pod cũ hiển thị Unknown. Trước tiên cần xác minh node cũ đã bị fence hoặc không còn quyền ghi.

### 6.3. Xử lý workload stateless

Với Deployment stateless:

1. Kiểm tra replica Ready trên các node còn lại.
2. Kiểm tra Service/EndpointSlice chỉ route tới endpoint sẵn sàng.
3. Xác nhận Pod thay thế có thể schedule.
4. Nếu capacity thiếu, giảm workload không thiết yếu hoặc thêm node.
5. Kiểm tra error rate và latency sau khi traffic dồn vào replica còn lại.

Readiness probe cần phản ánh đúng khả năng nhận traffic. Liveness probe không nên quá nhạy đến mức restart hàng loạt khi dependency chậm.

### 6.4. Xử lý workload stateful

Với StatefulSet/database/message broker:

- Kiểm tra leader, follower, quorum và replication lag.
- Xác định node cũ có còn chạy process hoặc giữ volume không.
- Kiểm tra fencing ở tầng compute/storage/database.
- Chỉ failover khi hệ thống xác nhận writer cũ đã bị thu hồi quyền ghi.
- Xác minh volume attachment và fencing token nếu storage/database hỗ trợ.
- Khôi phục từ replica hoặc backup theo RPO/RTO đã định.
- Kiểm tra consistency sau khi hệ thống lên lại.

Không giả định StatefulSet bảo đảm dữ liệu an toàn chỉ vì Pod có ordinal và PVC. StatefulSet cung cấp identity và lifecycle có thứ tự; tính nhất quán và failover phụ thuộc ứng dụng/database/storage.

## 7. Quorum, fencing và nguy cơ split-brain

Hệ thống phân tán thường cần quorum để chọn leader hoặc xác nhận ghi. Với mô hình majority voting đơn giản, cụm có N voter cần ít nhất floor(N/2)+1 voter để có đa số.

Ví dụ:

| Số voter | Majority cần có |
|---:|---:|
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |

Một cụm ba voter có thể chịu mất một voter mà vẫn có majority. Nếu chỉ còn một voter, hệ thống thường phải dừng ghi để tránh hai phía cùng tự nhận là hợp lệ. Chi tiết phụ thuộc giao thức consensus và sản phẩm.

### 7.1. Fencing là gì?

Fencing là cơ chế bảo đảm một node/process đã mất quyền truy cập tài nguyên trước khi node khác được phép tiếp quản. Cơ chế có thể gồm:

- Tắt hoặc terminate instance qua cloud/hypervisor API.
- STONITH hoặc power fencing trong hạ tầng hỗ trợ.
- Thu hồi lease/lock và dùng fencing token tăng đơn điệu.
- Storage chỉ chấp nhận writer có token/epoch mới nhất.
- Database consensus protocol xác nhận leader term mới.
- Thu hồi volume attachment theo cơ chế bảo đảm exclusive access.

Xóa Pod object khỏi API server không phải fencing. Lệnh delete không chứng minh process trên node unreachable đã dừng.

### 7.2. Phương án khi quorum mất

Nếu không còn quorum:

1. Ngừng thao tác có thể tạo thêm writer hoặc thay đổi topology.
2. Giữ nguyên dữ liệu và trạng thái còn lại.
3. Xác định voter nào còn hoạt động và voter nào bị cô lập.
4. Khôi phục liên lạc hoặc phục hồi node theo tài liệu của hệ thống.
5. Nếu cần phục hồi từ backup, xác định rõ dữ liệu sẽ mất theo RPO.
6. Chỉ khởi động lại quorum theo quy trình chính thức của sản phẩm.
7. Xác minh consistency và replication trước khi mở traffic ghi.

Không tự thay đổi membership hoặc ép một node cũ tham gia cụm chỉ để đạt đủ số lượng. Hành động đó có thể làm mất dữ liệu hoặc phá vỡ consensus.

## 8. Ứng phó khi mạng bị gián đoạn hoặc phân vùng

Network partition xảy ra khi các thành phần không thể giao tiếp qua một số đường mạng. Không phải mọi partition đều giống nhau.

### 8.1. Các kiểu partition

| Kiểu gián đoạn | Dấu hiệu | Tác động |
|---|---|---|
| Pod-to-Pod | Một số service không gọi được nhau | Request lỗi, retry, timeout |
| Pod-to-Service/DNS | DNS lookup hoặc ClusterIP routing lỗi | Service discovery và kết nối nội bộ lỗi |
| Node-to-control-plane | Node heartbeat/API request mất | Node có thể bị đánh dấu Unknown/Unreachable |
| Node-to-node | Overlay routing, MTU hoặc firewall lỗi | Pod liên node không giao tiếp được |
| Node-to-storage | Volume timeout, I/O error | Stateful workload có thể treo hoặc lỗi |
| Zone-to-zone | Route, peering hoặc backbone lỗi | Mất liên lạc giữa failure domain |
| Control-plane endpoint | API server không truy cập được | Deploy, scheduling và thao tác quản trị bị gián đoạn |

### 8.2. Phân biệt control-plane partition và data-plane partition

Nếu node mất kết nối tới API server nhưng các Pod vẫn giao tiếp được với nhau và với client, workload có thể tiếp tục phục vụ trong thời gian control plane gián đoạn. Tuy nhiên, trạng thái node và Pod không được cập nhật đầy đủ; rollout, autoscaling và self-healing có thể bị trì hoãn.

Nếu data plane bị partition, API server có thể vẫn khỏe nhưng traffic giữa các service hoặc tới dependency bị lỗi. Khi đó cần điều tra CNI, route, DNS, firewall, security group, NetworkPolicy, service proxy/eBPF và MTU.

### 8.3. Khoanh vùng network

Kiểm tra theo lớp:

1. **DNS:** Pod có resolve service name và external name không?
2. **Service discovery:** EndpointSlice có endpoint Ready đúng không?
3. **Routing:** Pod CIDR, node CIDR, route table và overlay tunnel có đúng không?
4. **CNI:** agent trên node có Ready, log có lỗi IPAM/tunnel không?
5. **NetworkPolicy:** policy ingress/egress có chặn luồng hợp lệ không?
6. **Firewall/security group:** cổng cần thiết giữa node, control plane và storage có được phép không?
7. **MTU:** packet fragmentation/drop có xảy ra trên overlay hoặc VPN không?
8. **External network:** NAT, egress gateway, load balancer và DNS resolver có sẵn sàng không?

Một số lệnh hỗ trợ:

```bash
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get services,endpointslices -A
kubectl get networkpolicies -A
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
```

Dùng ephemeral debug Pod hoặc công cụ network diagnostic đã được phê duyệt để kiểm tra DNS, TCP connection, route và MTU. Không cài công cụ tùy tiện lên node production trong lúc incident nếu chưa đánh giá ảnh hưởng.

### 8.4. Giảm tác động khi mạng chưa phục hồi

- Giới hạn retry và dùng exponential backoff kèm jitter.
- Đặt timeout/deadline theo latency budget.
- Dùng circuit breaker để fail fast khi dependency không thể truy cập.
- Tách queue để hấp thụ tải tạm thời nếu nghiệp vụ cho phép.
- Giảm concurrency để tránh tạo thêm áp lực khi mạng chập chờn.
- Duy trì readiness phản ánh đúng khả năng phục vụ.
- Tránh restart hàng loạt Pod nếu nguyên nhân là network path dùng chung.
- Không thay đổi NetworkPolicy diện rộng khi chưa xác định luồng bị chặn.

Nếu service mesh hoặc CNI có control plane riêng, xác minh cả trạng thái agent và control plane của thành phần đó. Một số luồng có thể tiếp tục theo cấu hình cache trong khi policy/config mới chưa được phân phối.

## 9. Kế hoạch phục hồi theo RTO, RPO và thứ tự dependency

Một phương án ứng phó cần có mục tiêu phục hồi rõ ràng:

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục dịch vụ.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, biểu diễn theo thời gian hoặc checkpoint.
- **SLO:** mức chất lượng dịch vụ cần đạt trong một khoảng thời gian.

Thứ tự phục hồi nên dựa trên dependency. Ví dụ một API cần DNS, CNI, storage, database và identity service. Khởi động API trước khi database hoặc identity sẵn sàng có thể tạo retry storm và làm chậm quá trình phục hồi.

Một trình tự mẫu:

```mermaid
flowchart TD
    A[Phát hiện và phân loại sự cố] --> B[Ổn định tải, dừng thay đổi rủi ro]
    B --> C[Khôi phục control plane và mạng nền tảng]
    C --> D[Khôi phục node và storage capacity]
    D --> E[Khôi phục quorum / stateful dependency]
    E --> F[Khôi phục service nền tảng và identity]
    F --> G[Khôi phục workload cốt lõi]
    G --> H[Khôi phục queue consumer và batch]
    H --> I[Xác minh SLO, dữ liệu và backlog]
    I --> J[Mở lại traffic và tác vụ bị hoãn]
```

Thứ tự thực tế có thể khác tùy kiến trúc. DNS và CNI thường cần thiết để các service khác giao tiếp; database có thể phải được phục hồi trước API; queue consumer có thể cần mở sau khi database đã có headroom.

## 10. Quy trình incident response cấp cluster

### Bước 1: Xác nhận và phân loại

- Xác định thời điểm bắt đầu, triệu chứng và service bị ảnh hưởng.
- Phân biệt capacity shortage, node loss, network partition hay sự cố control plane.
- Kiểm tra có thay đổi gần đây về deploy, node pool, route, CNI, policy hoặc cloud infrastructure không.
- Ghi nhận failure domain và mức độ ảnh hưởng.

### Bước 2: Ổn định hệ thống

- Tạm dừng rollout hoặc thay đổi hạ tầng có thể làm tăng rủi ro.
- Giới hạn retry, traffic hoặc consumer concurrency.
- Tạm dừng batch/analytics không thiết yếu.
- Bảo vệ DNS, CNI, CSI và control-plane component.
- Không xóa Pod stateful hoặc thay đổi quorum trong khi chưa rõ node cũ còn hoạt động không.

### Bước 3: Xác định capacity còn lại

- Kiểm tra Node Ready và node pressure.
- Tính requests/allocatable trên node còn sống.
- Kiểm tra Pod Pending, IP, storage attach và quota.
- Xác định workload nào cần ưu tiên, workload nào có thể tạm dừng.
- Kiểm tra autoscaler và provider quota.

### Bước 4: Khôi phục failure domain

- Node hỏng: sửa hoặc thay node, kiểm tra fencing nếu có stateful workload.
- Zone mất: xác nhận replica ở zone khác, capacity và storage topology.
- Network partition: khôi phục route/CNI/DNS/firewall theo đúng phạm vi.
- Control plane lỗi: dùng quy trình khôi phục control plane/etcd của nền tảng.
- Dependency ngoài lỗi: áp dụng fallback, cache hoặc queue nếu nghiệp vụ cho phép.

### Bước 5: Phục hồi workload theo thứ tự

- Khôi phục quorum và storage trước workload ghi dữ liệu.
- Đưa replica cốt lõi lên Ready.
- Kiểm tra service endpoint và traffic routing.
- Mở consumer theo concurrency tăng dần.
- Mở batch và workload không cấp thiết sau cùng.

### Bước 6: Xác minh ổn định

- Error rate, latency và throughput trở về ngưỡng mục tiêu.
- Node không còn pressure condition.
- Pod Pending/CrashLoopBackOff giảm về mức bình thường.
- Queue backlog có xu hướng giảm và oldest message age nằm trong SLO.
- Database quorum, replication và consistency ổn định.
- Không có network drop hoặc timeout bất thường.

### Bước 7: Kết thúc incident và học hỏi

- Ghi timeline, quyết định và bằng chứng.
- Xác định nguyên nhân gốc và các yếu tố khuếch đại.
- Tạo hành động khắc phục có owner và thời hạn.
- Cập nhật capacity plan, runbook, alert và game day.
- Kiểm tra backup/restore và fencing bằng diễn tập định kỳ.

## 11. Lệnh chẩn đoán nhanh theo tình huống

### 11.1. Cluster thiếu capacity

```bash
kubectl get nodes
kubectl top nodes
kubectl get pods -A --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n <namespace>
kubectl describe resourcequota -n <namespace>
kubectl get events -A --sort-by=.lastTimestamp
```

Đọc event để phân biệt thiếu CPU/memory, taint, affinity, volume hoặc admission. Kiểm tra cả node pool max size, provider quota và subnet IP.

### 11.2. Node mất hoặc NotReady

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get events -A --sort-by=.lastTimestamp
```

Nếu còn quyền truy cập node qua console/SSH theo quy trình, kiểm tra kubelet, container runtime, disk, memory, kernel và network. Khi node unreachable, không giả định Pod object bị xóa đồng nghĩa process cũ đã dừng.

### 11.3. Network partition

```bash
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get services,endpointslices -A
kubectl get networkpolicies -A
kubectl describe pod <pod-name> -n <namespace>
```

Kiểm tra DNS, endpoint, CNI, route, firewall và đường tới storage/control plane theo phạm vi bị lỗi. Nếu chỉ một namespace bị ảnh hưởng, kiểm tra NetworkPolicy và selector trước khi thay đổi mạng toàn cluster.

## 12. Ví dụ: mất một node trong cluster ba node

Một cluster có ba worker node tương đương. Workload chính gồm:
- API: ba replica, yêu cầu hai replica Ready để giữ SLO.
- Database: ba voter, cần quorum hai.
- Queue consumer: bốn replica, có thể giảm concurrency trong thời gian incident.
- Batch analytics: có thể tạm dừng.

Một worker đột ngột mất heartbeat.

Phân tích ban đầu:

1. Kiểm tra Node Ready/Unknown và event; xác định node mất nguồn hay chỉ mất network.
2. Kiểm tra API còn bao nhiêu replica Ready và traffic có còn route đúng không.
3. Kiểm tra database còn bao nhiêu voter, leader và quorum.
4. Tính capacity hai node còn lại theo requests, Pod slots và storage.
5. Kiểm tra Pod thay thế có Pending vì thiếu CPU/memory hoặc topology không.

Hướng xử lý:

1. Tạm dừng batch analytics và giảm concurrency consumer.
2. Nếu node thực sự chết, xác nhận fencing/storage đã an toàn trước khi failover database.
3. Nếu node chỉ bị cô lập mạng, giữ nguyên writer cũ cho tới khi có bằng chứng fencing hoặc consensus đã thu hồi quyền.
4. Khôi phục database quorum và xác minh replication.
5. Scale API trong giới hạn capacity còn lại; không vượt quá ngân sách database.
6. Provision node thay thế nếu quota và subnet còn khả dụng.
7. Khi node mới Ready, khôi phục consumer từng phần rồi mở lại batch.
8. Theo dõi API p95/p99, DB replication, queue age và node pressure.

Nếu database chỉ còn một voter, không tự ép voter mới hoặc tạo writer khác để cố phục hồi nhanh. Bảo toàn dữ liệu và dùng quy trình phục hồi của database là ưu tiên.

## 13. Ví dụ: network partition giữa hai zone

Cluster có hai zone, mỗi zone chứa một phần API replica và database voter. Một lỗi route khiến zone A không giao tiếp được với zone B, nhưng mỗi zone vẫn có thể truy cập một phần client hoặc dependency riêng.

Rủi ro:

- Hai phía có thể có quan sát khác nhau về trạng thái service.
- Node ở zone A có thể mất heartbeat với control plane đặt ở zone B.
- Database consensus có thể chỉ cho phía giữ majority tiếp tục ghi.
- API ở phía không có database leader có thể tăng timeout/retry.
- Control plane có thể tạo Pod thay thế khi không biết process cũ vẫn chạy.

Cách xử lý:

1. Xác định phạm vi route/peering bị lỗi và thành phần nào còn liên lạc được.
2. Xác định zone nào đang giữ quorum database theo giao thức thực tế.
3. Không khởi động writer độc lập ở phía thiểu số.
4. Giới hạn traffic tới endpoint không thể phục vụ và giảm retry.
5. Khôi phục network path hoặc chuyển traffic theo thiết kế failover đã kiểm thử.
6. Xác minh database term/leader, replication và data consistency.
7. Khi mạng trở lại, kiểm tra node heartbeat, Pod trùng lặp và endpoint cũ trước khi mở toàn bộ traffic.

Hai zone không tự bảo đảm khả năng chịu lỗi nếu quorum hoặc dependency tập trung không đúng cách. Với majority quorum, phân bố voter phải được thiết kế để failure domain dự kiến vẫn giữ được majority.

## 14. Chuẩn bị runbook và diễn tập

Runbook cần đủ cụ thể để người trực ca có thể hành động trong điều kiện áp lực:

- Sơ đồ node pool, zone, subnet, control plane và dependency.
- Danh sách workload Tier 0/Tier 1 và owner.
- Capacity tối thiểu sau khi mất một node/zone.
- RTO/RPO và điều kiện failover cho database/storage.
- Quy trình fencing và xác nhận writer cũ đã dừng.
- Các lệnh chẩn đoán đã được kiểm tra.
- Điều kiện dừng, rollback và escalation.
- Người có quyền thay đổi route, node pool, quorum hoặc policy.
- Kênh cập nhật trạng thái incident theo quy trình tổ chức.

Diễn tập nên bao gồm:
- Drain hoặc mất một node trong staging.
- Giả lập node không gửi heartbeat.
- Chặn tạm một network path trong môi trường thử nghiệm.
- Tăng tải tới mức node autoscaler phải thêm capacity.
- Làm queue backlog tăng và xác minh backpressure.
- Kiểm tra restore database từ backup và quy trình fencing.

Không diễn tập network partition hoặc node termination trên production nếu chưa có kế hoạch blast radius, approval và rollback phù hợp.

## 15. Checklist sẵn sàng ứng phó sự cố

Trước khi xảy ra sự cố, xác nhận:

- Có capacity headroom để mất ít nhất failure domain đã cam kết.
- Requests/limits phản ánh gần đúng nhu cầu thực tế.
- Node pool, cloud quota, subnet IP và volume attach limits đã được kiểm tra.
- Workload được phân bố qua node/zone bằng topology spread hoặc anti-affinity phù hợp.
- PriorityClass và quy trình preemption có owner, scope và test.
- PDB phù hợp với số replica và mục tiêu availability.
- Database có quorum, backup, restore và fencing đã kiểm thử.
- Network path, DNS, CNI, firewall và control-plane connectivity được giám sát.
- Queue có backpressure, retry budget và DLQ.
- Alert phân biệt capacity shortage, node loss, network partition và dependency failure.
- Runbook có điều kiện dừng và người chịu trách nhiệm.
- Game day kiểm chứng RTO/RPO và thứ tự phục hồi.

## 16. Tự kiểm tra

1. Vì sao API server không truy cập được không đồng nghĩa workload hiện hữu đã dừng?
2. Capacity, allocatable, requests, limits và usage khác nhau thế nào?
3. Vì sao CPU usage thấp không bảo đảm scheduler có thể đặt thêm Pod?
4. Khi node bị cô lập mạng, vì sao force-delete Pod stateful có thể gây split-brain?
5. PDB có bảo vệ được trước node crash hoặc network partition không?
6. PriorityClass giúp gì khi cluster thiếu capacity? Nó không giải quyết giới hạn nào?
7. Vì sao Cluster Autoscaler có thể không tạo được node mới dù Pod Pending?
8. Quorum majority cần bao nhiêu voter trong cụm ba và năm voter?
9. Fencing khác việc xóa Pod object như thế nào?
10. Control-plane partition và data-plane partition có biểu hiện khác nhau ra sao?
11. Vì sao nên giảm retry và consumer concurrency khi network chập chờn?
12. RTO và RPO dùng để quyết định điều gì?
13. Vì sao cần phục hồi database quorum trước khi mở lại toàn bộ consumer?
14. Những điều kiện nào cần xác minh trước khi failover writer?
15. Cần diễn tập những tình huống nào để kiểm chứng phương án ứng phó cấp cluster?

**Gợi ý trả lời:**

1. API server thuộc control plane. Kubelet/container runtime trên node có thể tiếp tục chạy process và phục vụ traffic dù không nhận được lệnh mới.
2. Capacity là tổng tài nguyên; allocatable là phần dành cho Pod; requests là nhu cầu scheduler dùng để đặt Pod; limits là giới hạn runtime; usage là mức tiêu thụ thực tế.
3. Scheduler xét requests, allocatable và các ràng buộc placement. Usage thấp không làm giảm requests đã được khai báo.
4. Node cũ có thể vẫn chạy và giữ quyền ghi. Nếu writer mới khởi động trước khi writer cũ bị fence, hai writer có thể cùng thay đổi dữ liệu.
5. Không. PDB chủ yếu kiểm soát voluntary eviction qua Eviction API; node crash và partition là involuntary disruption.
6. PriorityClass giúp scheduler ưu tiên và có thể preempt workload thấp hơn. Nó không tạo capacity, IP, storage hoặc quota mới.
7. Node pool có thể đạt max size, cloud quota hết, subnet hết IP hoặc Pod không phù hợp với loại node có thể provision.
8. Ba voter cần hai; năm voter cần ba theo majority voting.
9. Xóa Pod object thay đổi trạng thái trong API; fencing bảo đảm process/node cũ thực sự mất quyền sử dụng tài nguyên hoặc ghi dữ liệu.
10. Control-plane partition làm mất khả năng quan sát/điều khiển; data-plane partition làm Pod/service không giao tiếp được dù API có thể vẫn khỏe.
11. Retry đồng loạt khuếch đại traffic khi network/dependency yếu; giảm concurrency giúp tránh quá tải và tạo thời gian phục hồi.
12. RTO đặt mục tiêu thời gian phục hồi; RPO đặt mức dữ liệu có thể chấp nhận mất.
13. Consumer có thể tạo write load và retry. Nếu database chưa có quorum/consistency, mở consumer có thể làm hỏng dữ liệu hoặc kéo dài sự cố.
14. Phải xác minh leader/quorum, fencing writer cũ, volume ownership, replication state và recovery point.
15. Mất node, mất zone, network partition, capacity exhaustion, autoscaler/provider quota failure, database quorum loss, queue backlog và restore từ backup.
