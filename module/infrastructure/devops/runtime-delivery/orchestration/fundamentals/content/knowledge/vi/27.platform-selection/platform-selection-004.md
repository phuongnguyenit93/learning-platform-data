# Đánh giá khả năng mạng, lưu trữ, lập lịch và mở rộng cần thiết

## Vì sao phải đánh giá nền tảng theo workload?

Một nền tảng orchestration có thể chạy được Kubernetes API nhưng chưa chắc đáp ứng được yêu cầu vận hành của ứng dụng. Workload có thể cần kết nối nhiều vùng mạng, volume có độ trễ thấp, lịch chạy GPU, hoặc tự mở rộng nhanh khi lưu lượng tăng. Nếu chỉ so sánh số tính năng trong tài liệu sản phẩm, nhóm triển khai dễ chọn nền tảng có nhiều tính năng nhưng thiếu đúng năng lực mà ứng dụng cần.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, việc lựa chọn nền tảng cần bắt đầu từ đặc điểm workload và mục tiêu dịch vụ. Bốn nhóm năng lực ảnh hưởng trực tiếp tới khả năng chạy workload là:

- **Mạng:** Pod giao tiếp với nhau, với Service, người dùng và hệ thống bên ngoài như thế nào.
- **Lưu trữ:** dữ liệu tồn tại qua vòng đời Pod ra sao, cần hiệu năng và độ bền nào.
- **Lập lịch:** scheduler đặt Pod lên node phù hợp dựa trên tài nguyên, topology và chính sách nào.
- **Mở rộng:** hệ thống phản ứng ra sao khi tải tăng hoặc giảm ở cả tầng Pod lẫn node.

Đánh giá cần kết hợp yêu cầu định lượng, giới hạn kỹ thuật, khả năng vận hành và thử nghiệm với workload đại diện. Một nền tảng phù hợp là nền tảng đáp ứng được các yêu cầu bắt buộc với chi phí và độ phức tạp có thể quản lý trong suốt vòng đời cluster.

## 1. Bắt đầu từ hồ sơ workload và mục tiêu dịch vụ

Trước khi so sánh nền tảng, hãy lập hồ sơ cho từng nhóm workload. Một ứng dụng stateless nhận HTTP request có đặc điểm khác với database stateful, worker xử lý queue hoặc batch job chạy GPU.

| Nhóm workload | Nhu cầu mạng | Nhu cầu lưu trữ | Nhu cầu scheduling và scaling |
|---|---|---|---|
| Web/API stateless | Ingress, service discovery, egress tới dependency | Thường ít hoặc không cần volume persistent | Nhiều replica, HPA theo CPU hoặc request metrics |
| Database/stateful | Kết nối ổn định, kiểm soát truy cập, latency thấp | Persistent volume, IOPS/throughput, snapshot và backup | Placement theo zone/node, scale có kiểm soát |
| Queue worker | Kết nối broker và dependency | Có thể cần checkpoint hoặc scratch storage | Scale theo queue depth/age và giới hạn concurrency |
| Batch job | Egress tới nguồn/đích dữ liệu, có thể chạy lâu | Dung lượng tạm lớn hoặc shared dataset | Scheduling theo tài nguyên, deadline và lịch chạy |
| GPU/AI workload | Mạng throughput cao hoặc liên node | Dataset lớn, local NVMe hoặc shared storage | GPU resources, node labels/taints, quota và scale node |
| Monitoring/logging | Thu thập telemetry từ nhiều namespace/node | Retention và throughput ghi cao | DaemonSet, gateway và capacity theo ingest rate |

Với mỗi workload, ghi lại:

- Peak và steady request rate, concurrency và kích thước payload.
- Latency mục tiêu, error budget, availability và thời gian phục hồi.
- Số replica tối thiểu/tối đa, thời gian khởi động và thời gian scale.
- CPU, memory, GPU, ephemeral storage và tài nguyên đặc thù.
- Dung lượng dữ liệu, tốc độ đọc/ghi, IOPS, throughput và tăng trưởng.
- Số vùng sẵn sàng cần hỗ trợ, yêu cầu khôi phục và khả năng chịu lỗi node/zone.
- Luồng ingress/egress, protocol, port, DNS và dependency bên ngoài.
- Yêu cầu bảo mật, tenant isolation, encryption và quyền quản trị.

### Phân biệt yêu cầu bắt buộc và mong muốn

Không phải mọi tiêu chí đều có mức quan trọng như nhau. Có thể chia thành:

- **Must-have:** không đáp ứng thì workload không thể chạy hoặc vi phạm yêu cầu dịch vụ.
- **Should-have:** ảnh hưởng đáng kể tới hiệu năng, vận hành hoặc chi phí nhưng có phương án thay thế.
- **Nice-to-have:** giúp tăng tiện ích nhưng không quyết định khả năng đáp ứng.

Ví dụ, workload database có thể yêu cầu volume persistent được hỗ trợ ở nhiều zone và snapshot nhất quán. Hỗ trợ giao diện dashboard đẹp là tiện ích, nhưng không thể thay thế các yêu cầu storage bắt buộc.

## 2. Khung đánh giá tổng thể

Đánh giá bốn năng lực chính theo cùng một cấu trúc:

1. Xác định tình huống sử dụng và mức tải đại diện.
2. Xác định tính năng Kubernetes hoặc interface nền tảng cần có.
3. Đặt ngưỡng chấp nhận có thể đo được.
4. Kiểm tra giới hạn, phụ thuộc và điều kiện cấp phép.
5. Thử nghiệm trên cluster có cấu hình gần production.
6. Ghi nhận bằng chứng, rủi ro và phương án vận hành.

~~~mermaid
flowchart TD
    W[Workload profile and SLO] --> R[Required capabilities]
    R --> N[Network evaluation]
    R --> S[Storage evaluation]
    R --> P[Scheduling evaluation]
    R --> A[Scaling evaluation]
    N --> T[Representative proof of concept]
    S --> T
    P --> T
    A --> T
    T --> E[Measure and record evidence]
    E --> D[Decision, risks and operating model]
~~~

Không nên đánh giá mỗi tính năng theo kiểu có/không. Ví dụ, hai nền tảng đều có NetworkPolicy nhưng một nền tảng có thể không thực thi policy ở một số đường traffic hoặc có giới hạn với hostNetwork. Cần đánh giá semantics, phạm vi hỗ trợ, hiệu năng và cách xác minh.

## 3. Đánh giá năng lực mạng

Mạng quyết định workload có thể tìm thấy và giao tiếp với dependency đúng cách hay không. Năng lực cần kiểm tra gồm Pod networking, Service networking, ingress, egress, network isolation, IP addressing và khả năng quan sát luồng.

### Pod networking và Service networking

Kiểm tra:

- Mỗi Pod có địa chỉ IP có thể giao tiếp theo mô hình mạng mà nền tảng công bố hay không.
- Traffic giữa Pod cùng node và khác node có hoạt động nhất quán không.
- ClusterIP Service có phân phối kết nối tới endpoint Ready theo kỳ vọng không.
- DNS có phân giải tên Service, namespace và external domain không.
- Hệ thống hỗ trợ IPv4, IPv6 hoặc dual-stack theo nhu cầu không.
- Có giới hạn số Pod trên node, số IP subnet hoặc khả năng mở rộng CIDR không.
- Khi Pod được reschedule, endpoint và địa chỉ có được cập nhật đúng không.

Nếu cluster dùng VPC-native networking hoặc cấp IP Pod trực tiếp từ subnet cloud, cần kiểm tra giới hạn địa chỉ IP và cách mở rộng subnet. Nếu CNI dùng overlay, cần đo overhead, MTU, encapsulation và hành vi khi traffic đi qua node hoặc network ngoài.

### CNI và khả năng thực thi NetworkPolicy

CNI không chỉ cấp IP cho Pod; tùy implementation, nó có thể cung cấp routing, policy enforcement, encryption, observability hoặc thay thế một phần dataplane Service.

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| NetworkPolicy | Có hỗ trợ ingress/egress policy chuẩn và thực thi trên mọi node không? |
| Policy mở rộng | Có cần FQDN policy, L7 policy hoặc policy theo identity không? |
| Pod-to-Pod encryption | Có mã hóa traffic liên node hoặc liên zone không? |
| IPAM | Có quản lý IP pool, mở rộng CIDR và tránh cạn địa chỉ không? |
| MTU | Có phù hợp với overlay, VPN, service mesh và đường mạng thực tế không? |
| Observability | Có flow log, policy trace, drop reason và metric không? |
| Upgrade | Nâng CNI có yêu cầu drain node hoặc gây gián đoạn kết nối không? |
| Scale | Dataplane xử lý được số Pod, Service, endpoint và rule dự kiến không? |

NetworkPolicy chuẩn chủ yếu kiểm soát traffic L3/L4. Nếu yêu cầu cần lọc HTTP path, xác thực workload hoặc mã hóa mTLS, cần đánh giá thêm service mesh, gateway hoặc tính năng riêng của CNI. Không nên coi việc có NetworkPolicy API là bằng chứng mọi nhu cầu bảo mật mạng đều được đáp ứng.

### Ingress, Gateway và load balancing

Kiểm tra đường traffic từ client tới workload:

- Có hỗ trợ Ingress hoặc Gateway API phù hợp với mô hình triển khai không?
- Load balancer được cấp phát tự động hay phải cấu hình bên ngoài?
- Có hỗ trợ internal/external load balancer, static IP và health check không?
- TLS certificate được cấp, lưu, rotate và renew theo quy trình nào?
- Có hỗ trợ host/path routing, TCP/UDP routing hoặc gRPC theo yêu cầu không?
- Có thể triển khai nhiều ingress controller hoặc gateway class cho các tenant không?
- Có giới hạn số listener, route, target hoặc load balancer không?

Đo thời gian từ khi tạo Ingress/Gateway tới khi endpoint có thể phục vụ. Kiểm tra cả thay đổi cấu hình và sự cố controller, certificate hoặc load balancer.

### Egress và kết nối hệ thống bên ngoài

Workload có thể cần truy cập API đối tác, database managed, object storage hoặc hệ thống on-premises. Kiểm tra:

- NAT gateway, egress gateway, proxy và firewall có đáp ứng throughput không.
- Có thể giữ source IP ổn định khi đối tác yêu cầu allowlist không.
- DNS và routing tới private endpoint có hoạt động không.
- Có hỗ trợ private connectivity, VPN, peering hoặc dedicated link không.
- Có kiểm soát egress theo namespace, Pod, FQDN hoặc identity không.
- Có log/metric để truy tìm kết nối bị drop không.

Với endpoint có IP thay đổi, allowlist CIDR thủ công có thể tạo gánh nặng vận hành. Cần xác định ai sở hữu cập nhật DNS, firewall và policy khi endpoint thay đổi.

### Kiểm thử mạng đại diện

Thử ít nhất:

1. Pod-to-Pod cùng node và khác node.
2. Service discovery qua DNS và kết nối qua ClusterIP.
3. NetworkPolicy cho phép và chặn đúng luồng.
4. Ingress qua load balancer/Gateway và TLS.
5. Egress tới private endpoint và dịch vụ bên ngoài.
6. Kết nối khi Pod bị reschedule hoặc node bị drain.
7. Throughput, latency, packet loss và kết nối đồng thời ở tải mục tiêu.

Đo p50/p95/p99 latency, throughput, connection errors, retransmits và resource usage của node/CNI. Chạy test đủ lâu để phát hiện giới hạn connection tracking, IP exhaustion hoặc suy giảm khi số endpoint tăng.

## 4. Đánh giá năng lực lưu trữ

Lưu trữ cần được đánh giá theo semantics dữ liệu và hiệu năng, không chỉ theo dung lượng volume. Một workload có thể cần block storage độ trễ thấp; workload khác cần shared filesystem hoặc object storage cho dữ liệu lớn.

### CSI và mô hình volume

Kubernetes dùng Container Storage Interface (CSI) để tích hợp storage backend với PersistentVolume và PersistentVolumeClaim. Cần kiểm tra:

- CSI driver có tương thích phiên bản Kubernetes và node OS/architecture không.
- StorageClass có provision volume động theo yêu cầu không.
- Hỗ trợ block volume, filesystem volume và volume mode phù hợp không.
- Hỗ trợ expansion, snapshot, clone và topology-aware provisioning không.
- Attach/detach có tự động và phục hồi đúng sau node failure không.
- Driver có metric, log, alert và quy trình upgrade rõ không.

Các access mode cần hiểu chính xác:

| Access mode | Ý nghĩa ở mức Kubernetes |
|---|---|
| ReadWriteOnce (RWO) | Volume có thể được mount read-write bởi một node tại một thời điểm; nhiều Pod trên cùng node vẫn có thể dùng tùy driver và cách triển khai |
| ReadOnlyMany (ROX) | Volume có thể được mount read-only bởi nhiều node nếu driver hỗ trợ |
| ReadWriteMany (RWX) | Volume có thể được mount read-write bởi nhiều node nếu driver hỗ trợ |
| ReadWriteOncePod (RWOP) | Giới hạn volume được mount read-write bởi một Pod; cần CSI driver và phiên bản Kubernetes hỗ trợ |

Không suy luận rằng RWO có nghĩa chỉ một Pod được truy cập. Nếu yêu cầu là một Pod duy nhất, cần xem RWOP và khả năng hỗ trợ của driver. Access mode mô tả khả năng mount; nó không thay thế khóa đồng thời hoặc cơ chế consistency của ứng dụng.

### Chọn block, file hay object storage

| Loại lưu trữ | Trường hợp thường phù hợp | Điểm cần đánh giá |
|---|---|---|
| Block volume | Database, volume cho một node hoặc workload cần I/O thấp latency | IOPS, throughput, latency, attach time, snapshot và zone |
| Shared file system | Nhiều Pod/node cần cùng filesystem | RWX, metadata performance, locking, throughput và mount recovery |
| Object storage | Artifact, backup, file lớn, dữ liệu phân tích | API compatibility, throughput, consistency semantics, lifecycle và IAM |
| Local ephemeral storage | Cache, scratch data, temporary processing | Tốc độ local, dung lượng, eviction và mất dữ liệu khi Pod/node thay đổi |

Object storage thường không được mount như một filesystem POSIX chuẩn nếu không có lớp gateway hoặc CSI adapter. Hãy kiểm tra semantics của ứng dụng trước khi chọn.

### Hiệu năng storage

Không đánh giá storage chỉ bằng con số IOPS tối đa quảng cáo. Cần đo theo kích thước block, queue depth, read/write mix và pattern thực tế.

Các chỉ số:

- IOPS: số thao tác đọc/ghi mỗi giây.
- Throughput: lượng dữ liệu đọc/ghi mỗi giây.
- Latency: thời gian hoàn thành một thao tác, nên xem cả p95/p99.
- Queue depth: số yêu cầu I/O đang chờ hoặc được xử lý.
- Availability/error rate: tỷ lệ lỗi đọc/ghi và thời gian gián đoạn.
- Attach/mount time: thời gian volume sẵn sàng sau khi Pod được schedule.

Thử workload với pattern gần production: random/sequential, read/write ratio, file size, concurrency và working set. Đo khi volume chạy một mình và khi nhiều workload chia sẻ backend để hiểu contention và noisy neighbor.

### Durability, availability và recovery

Hỏi rõ:

- Dữ liệu được replicate trong một zone hay nhiều zone?
- Snapshot có nhất quán crash-consistent hay application-consistent?
- Có thể restore volume sang zone hoặc cluster khác không?
- Reclaim policy là Delete hay Retain?
- Khi PVC bị xóa, PV/backend volume sẽ được giữ hay xóa?
- Có backup ngoài cluster và quy trình kiểm thử restore không?
- RPO và RTO thực tế là bao nhiêu?

PersistentVolume không tự đồng nghĩa với backup. Snapshot cũng không thay thế backup độc lập nếu snapshot và dữ liệu gốc cùng failure domain hoặc cùng quyền xóa.

### Topology và scheduling của volume

Một số storage backend gắn volume với zone hoặc node topology. Nếu Pod được schedule vào node không tương thích, volume có thể không attach/mount được.

Kiểm tra:

- StorageClass có volumeBindingMode phù hợp, ví dụ WaitForFirstConsumer khi cần scheduler chọn topology trước khi provision.
- CSI driver có topology keys và node affinity đúng không.
- Pod có thể được reschedule sang zone khác khi node/zone lỗi không.
- Multi-zone replication có đáp ứng yêu cầu consistency và latency không.
- StatefulSet rollout hoặc node drain có thể detach/attach volume trong thời gian cho phép không.

Ví dụ PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: commerce
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: balanced-rwo
  resources:
    requests:
      storage: 100Gi
~~~

Manifest này chỉ minh họa yêu cầu PVC. StorageClass balanced-rwo, topology, encryption, snapshot và reclaim behavior phải được platform cung cấp và xác nhận trước khi workload dùng trong production.

## 5. Đánh giá năng lực lập lịch

Scheduler quyết định Pod có thể chạy trên node nào. Khả năng lập lịch ảnh hưởng trực tiếp tới việc sử dụng tài nguyên, độ sẵn sàng, cách phân tán replica và khả năng chạy workload đặc thù.

### Resource requests và limits

Scheduler chủ yếu dùng resource requests để đánh giá node có đủ capacity cho Pod hay không. Limits được kubelet/runtime dùng để giới hạn tài nguyên container theo cơ chế tương ứng; chúng không thay thế requests trong quyết định placement thông thường.

Kiểm tra:

- Node allocatable có phản ánh đúng tài nguyên dành cho Pod không.
- Requests/limits có được đặt theo workload profile không.
- Có hỗ trợ extended resources như GPU hoặc thiết bị đặc thù không.
- Có quota và LimitRange để kiểm soát mức tiêu thụ tenant không.
- Có thể xử lý Pod có memory/CPU lớn hoặc ephemeral storage lớn không.
- Có cơ chế phát hiện overcommit và resource pressure không.

Nếu requests thấp hơn nhiều so với nhu cầu thực, scheduler có thể đặt quá nhiều Pod lên một node, dẫn tới contention và throttling. Nếu requests quá cao, cluster có thể lãng phí capacity hoặc Pod Pending dù node còn tài nguyên thực tế chưa được khai báo.

### Node selector, affinity và taints/tolerations

Nền tảng cần hỗ trợ các primitive scheduling chuẩn:

- nodeSelector và node affinity để yêu cầu loại node hoặc thuộc tính topology.
- Pod affinity/anti-affinity để đặt Pod gần hoặc xa Pod khác.
- Taints/tolerations để dành node cho nhóm workload phù hợp.
- PriorityClass và preemption để xử lý workload có mức ưu tiên khác nhau.
- Topology spread constraints để phân tán replica qua node, zone hoặc topology domain.
- PodDisruptionBudget để giới hạn một số voluntary disruptions.

Các tính năng này cần được kiểm thử với label, taint và topology thật của node pool. Không chỉ xác nhận API server chấp nhận manifest; cần xem Pod được đặt đúng nơi và vẫn có thể schedule khi một node hoặc zone mất.

### Phân tán replica và failure domain

Với ứng dụng có nhiều replica, cần xác định chúng phải phân tán theo:

- Node để giảm ảnh hưởng khi một máy lỗi.
- Zone để giảm ảnh hưởng khi một vùng sẵn sàng gặp sự cố.
- Region hoặc cluster nếu yêu cầu disaster recovery ở phạm vi lớn hơn.

Pod topology spread constraints giúp kiểm soát mức chênh lệch số Pod giữa các topology domain. Anti-affinity cũng có thể buộc Pod tránh cùng node hoặc zone, nhưng rule quá chặt có thể khiến Pod Pending khi capacity không đủ.

Ví dụ:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout
~~~

Ví dụ yêu cầu phân tán Pod có label app=checkout giữa các zone với độ lệch tối đa 1. Nó chỉ hoạt động như mong muốn khi node có topology label hợp lệ và cluster có đủ domain/capacity. DoNotSchedule có thể để Pod Pending nếu không thể thỏa điều kiện; cần cân nhắc ScheduleAnyway khi ưu tiên placement linh hoạt hơn.

### Scheduling workload đặc thù

Với GPU, high-memory, low-latency hoặc batch workload, kiểm tra:

- Device plugin hoặc driver có quảng bá extended resource đúng không.
- Node labels/taints có phản ánh phần cứng và license không.
- Scheduler có đặt Pod lên node đúng loại và đúng topology không.
- Có quota hoặc fair sharing giữa tenant không.
- Có hỗ trợ gang scheduling/co-scheduling nếu workload phân tán cần nhiều Pod khởi chạy cùng nhau không.
- Có cơ chế queueing, priority, preemption hoặc admission phù hợp không.

Gang scheduling không phải hành vi mặc định của Kubernetes scheduler cho mọi workload; nếu là yêu cầu bắt buộc, phải kiểm tra scheduler plugin hoặc workload scheduler bổ sung và vận hành của nó.

### Multi-tenancy và fairness

Trong cluster dùng chung, cần đánh giá:

- Namespace isolation, ResourceQuota và LimitRange.
- PriorityClass và quyền tạo/sử dụng priority.
- Cơ chế giới hạn tenant chiếm toàn bộ node hoặc GPU.
- Khả năng phân tán noisy workload và workload latency-sensitive.
- Quy trình cấp quota, theo dõi usage và xử lý vượt quota.

Một nền tảng có scheduler tốt vẫn có thể bị mất công bằng nếu quota, priority và policy tenant không được thiết kế.

## 6. Đánh giá năng lực mở rộng

Mở rộng có hai tầng:

1. **Pod scaling:** tăng/giảm số replica hoặc thay đổi tài nguyên workload.
2. **Node scaling:** bổ sung hoặc thu hẹp capacity của cluster để có chỗ chạy Pod.

Hai tầng phối hợp nhưng không thay thế nhau. HPA tăng replica không tự tạo máy mới; node autoscaler không biết chính xác nhu cầu nghiệp vụ nếu Pod không thể schedule hoặc không có tín hiệu phù hợp.

### Horizontal Pod Autoscaler

HPA điều chỉnh số replica dựa trên metric như CPU, memory hoặc custom/external metrics. Cần đánh giá:

- Metrics API có sẵn và ổn định không.
- Custom/external metrics adapter có hỗ trợ nguồn dữ liệu cần thiết không.
- Metric có đủ nhanh và đúng label/target không.
- Có thể đặt min/max replicas và behavior scale-up/scale-down không.
- HPA có tương tác đúng với rollout, readiness và Pod disruption không.

Ví dụ HPA theo CPU:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

CPU utilization của HPA được tính tương đối với CPU requests của container liên quan. Nếu không có CPU requests phù hợp, metric utilization có thể không được tính như mong đợi. Giá trị 65% chỉ là ví dụ; cần load test để xác định target, min/max và behavior.

### Vertical Pod Autoscaler

VPA có thể phân tích usage và đề xuất hoặc điều chỉnh CPU/memory requests/limits tùy mode và cấu hình. Cần đánh giá:

- Có hỗ trợ phiên bản Kubernetes và workload controller đang dùng không.
- VPA hoạt động ở mode recommendation, initial hay auto như thế nào.
- Việc thay đổi request có gây eviction/restart Pod không.
- Có xung đột với HPA khi cả hai cùng điều khiển CPU/memory không.
- Có thể áp dụng policy theo container và giới hạn max/min không.

Không nên để HPA và VPA cùng điều khiển một metric theo cách gây dao động. Ví dụ HPA scale theo CPU utilization trong khi VPA liên tục thay CPU request có thể làm thay đổi mẫu số và hành vi scaling. Có thể dùng HPA theo custom metric hoặc tách vai trò điều khiển tùy thiết kế.

### Cluster Autoscaler và node provisioning

Node autoscaler bổ sung hoặc loại bỏ node dựa trên khả năng schedule và cấu hình node group. Các câu hỏi:

- Có hỗ trợ loại node, zone và instance family cần thiết không.
- Thời gian tạo node, bootstrap, cài CNI và trở thành Ready là bao lâu.
- Có giới hạn min/max node và quota cloud phù hợp không.
- Có thể scale down node an toàn khi Pod có PDB hoặc local storage không.
- Có hỗ trợ node pool riêng cho GPU, memory-optimized hoặc workload đặc thù không.
- Có thể scale từ zero cho node pool hay không, và điều kiện là gì.

Node provisioning controller có thể chọn loại máy theo Pod requirements thay vì chỉ tăng một node group cố định. Dù dùng giải pháp nào, phải đo thời gian từ lúc Pod Pending tới khi node mới Ready và Pod bắt đầu phục vụ.

### Scale-to-zero và workload theo sự kiện

Một số workload nền có thể muốn scale về zero khi không có việc. HPA thông thường có giới hạn và semantics riêng; scale-to-zero có thể cần event-driven autoscaler hoặc cơ chế khác. Kiểm tra:

- Có nguồn event/queue metric để kích hoạt scale từ zero không.
- Có thành phần luôn chạy để quan sát queue hay không.
- Thời gian cold start có đáp ứng deadline không.
- Có nguy cơ scale up/down liên tục khi queue dao động không.
- Khi scale về zero, có mất trạng thái hoặc kết nối cần thiết không.

Không giả định mọi nền tảng Kubernetes hỗ trợ scale-to-zero giống nhau hoặc mọi HPA có thể scale về zero chỉ bằng cách đặt minReplicas bằng 0.

## 7. Đo tốc độ và độ ổn định của scaling

Không chỉ đo số replica cuối cùng. Hãy đo toàn bộ chuỗi:

1. Tải tăng hoặc queue backlog xuất hiện.
2. Metric được thu thập và autoscaler nhận ra nhu cầu.
3. HPA cập nhật desired replicas.
4. Scheduler tìm node phù hợp.
5. Node autoscaler tạo capacity nếu cần.
6. Pod được kéo image, mount volume và khởi động.
7. Readiness đạt và Pod bắt đầu nhận traffic.

Các chỉ số cần ghi:

- Detection delay: từ khi tải tăng tới khi autoscaler phản ứng.
- Scheduling delay: từ khi Pod được tạo tới khi có node assignment.
- Node provisioning time: thời gian tạo và bootstrap node.
- Startup/readiness time: từ container start tới Pod Ready.
- Time-to-capacity: tổng thời gian để workload có đủ capacity phục vụ.
- Scale oscillation: tần suất tăng/giảm replica liên tục.
- Scale-down disruption: request lỗi, job bị ngắt hoặc volume detach trong lúc thu hẹp.

Một nền tảng có thể scale nhanh nhưng dao động nhiều, tạo chi phí và gây gián đoạn. Cần thử tải tăng/giảm theo nhiều profile và xác định hysteresis, stabilization window, cooldown hoặc behavior phù hợp.

## 8. Kiểm tra các tương tác giữa bốn năng lực

Network, storage, scheduling và scaling không hoạt động độc lập:

| Tình huống | Tương tác cần kiểm tra |
|---|---|
| HPA tăng replica | Scheduler cần node capacity; CNI phải cấp IP; Service/EndpointSlice phải cập nhật |
| Node autoscaler tạo node mới | Node bootstrap phải cài CNI/CSI; node labels/taints phải đúng để schedule |
| Stateful Pod reschedule | Scheduler phải tìm node tương thích volume topology; CSI phải detach/attach |
| Scale-down node | PDB, local storage, Pod disruption và volume detach ảnh hưởng khả năng drain |
| Workload nhiều zone | Network latency, storage replication và topology spread cùng ảnh hưởng |
| Default-deny network | DNS, metrics adapter, queue broker và telemetry collector có thể bị chặn |
| Scale-to-zero worker | Queue/event source và identity phải hoạt động ngay cả khi worker không chạy |

Một POC chỉ kiểm tra riêng từng tính năng có thể bỏ sót lỗi tích hợp. Ví dụ, CSI driver hoạt động trên node hiện tại nhưng node mới do autoscaler tạo không có quyền attach volume; hoặc Pod được scale lên nhưng CNI hết IP.

## 9. Ma trận tiêu chí và trọng số

Có thể dùng scorecard để so sánh nhiều nền tảng. Trọng số cần dựa trên mức quan trọng của workload, không lấy một bộ trọng số cố định cho mọi tổ chức.

Ví dụ:

| Nhóm | Tiêu chí | Trọng số minh họa |
|---|---|---:|
| Network | Pod/Service networking, CNI scale, IPAM | 10 |
| Network | NetworkPolicy, egress control, observability | 8 |
| Network | Ingress/Gateway, load balancer, private connectivity | 7 |
| Storage | CSI compatibility, dynamic provisioning, topology | 9 |
| Storage | Performance, durability, snapshot/restore | 10 |
| Scheduling | Resource fit, affinity, topology spread, taints | 8 |
| Scheduling | GPU/extended resources, quota và multi-tenancy | 6 |
| Scaling | HPA/custom metrics và behavior | 8 |
| Scaling | Node autoscaling, provisioning time và quota | 9 |
| Scaling | Stability, scale-down safety và cost | 7 |
| Operations | Upgrade, observability, support và recovery | 8 |

Chấm mỗi tiêu chí theo thang 0-5:

| Điểm | Diễn giải |
|---:|---|
| 0 | Không hỗ trợ hoặc không có phương án đáp ứng |
| 1 | Có thể làm nhưng cần giải pháp ngoài nền tảng, rủi ro cao |
| 2 | Hỗ trợ hạn chế hoặc cần nhiều workaround |
| 3 | Đáp ứng yêu cầu cơ bản với giới hạn đã biết |
| 4 | Đáp ứng tốt, có bằng chứng kiểm thử và quy trình vận hành |
| 5 | Đáp ứng đầy đủ, đã kiểm thử ở tải mục tiêu và có vận hành ổn định |

Điểm có trọng số có thể tính:

\[
\text{Score} = \frac{\sum_i w_i s_i}{5\sum_i w_i}\times 100
\]

Trong đó \(w_i\) là trọng số tiêu chí và \(s_i\) là điểm từ 0 đến 5. Điểm tổng giúp so sánh, nhưng không được dùng để bù trừ một tiêu chí bắt buộc bị fail. Nếu nền tảng không đáp ứng một must-have như NetworkPolicy enforcement hoặc storage recovery, cần loại hoặc ghi rõ giải pháp bổ sung trước khi quyết định.

### Ví dụ bảng đánh giá

| Tiêu chí | Nền tảng A | Nền tảng B | Bằng chứng cần có |
|---|---:|---:|---|
| NetworkPolicy enforcement | 4 | 3 | Test allow/deny trên nhiều node |
| Dual-stack | 5 | 2 | Pod, Service và external route IPv4/IPv6 |
| CSI snapshot/restore | 4 | 4 | Restore volume và kiểm tra dữ liệu |
| RWX workload | 3 | 5 | Concurrent read/write test |
| Topology spread | 4 | 4 | Pod placement khi một zone thiếu capacity |
| GPU scheduling | 2 | 5 | Device plugin và workload GPU thực tế |
| Node scale-up time | 4 | 3 | Đo Pending-to-Ready dưới tải |
| Custom metric HPA | 5 | 4 | Scale theo queue depth |

Điểm trong bảng chỉ minh họa cách ghi kết quả, không đại diện cho sản phẩm hoặc nhà cung cấp cụ thể.

## 10. Thiết kế proof of concept có thể so sánh

POC nên chạy cùng một bộ workload, cùng phiên bản ứng dụng, cùng dataset và profile tải trên từng nền tảng. Nếu môi trường khác nhau quá nhiều, kết quả khó so sánh.

### Bộ workload tối thiểu

1. API stateless có ingress, Service, readiness và HPA.
2. Worker xử lý queue với custom metric và scale-down.
3. Stateful workload dùng PVC, snapshot và restore.
4. Job batch dùng CPU/memory lớn hoặc GPU nếu đó là nhu cầu.
5. Monitoring/logging để đo resource usage và thời gian phản ứng.

### Kịch bản thử nghiệm

| Kịch bản | Hành động | Kết quả cần ghi |
|---|---|---|
| Network baseline | Gọi Pod-to-Pod và Service cùng/khác node | Latency, throughput, packet loss |
| Network isolation | Bật default-deny rồi mở đúng policy | Luồng allow/deny và khả năng quan sát |
| Ingress failover | Drain node chứa backend hoặc restart gateway | Request errors và recovery time |
| Storage performance | Chạy I/O pattern đại diện | IOPS, throughput, p95/p99 latency |
| Storage recovery | Xóa Pod, reschedule và restore snapshot | Data integrity, attach time, RPO/RTO |
| Scheduling pressure | Tạo Pod vượt capacity hoặc có affinity/taint | Pending reason và placement correctness |
| Zone failure | Làm một topology domain không khả dụng trong môi trường test | Pod reschedule, volume behavior và availability |
| Pod scale-up | Tăng request rate hoặc queue depth | Detection delay và time-to-capacity |
| Node scale-up | Tạo Pod không schedule được do thiếu node | Node provisioning time và quota behavior |
| Scale-down | Giảm tải và thu hẹp replica/node | Disruption, job completion và resource release |
| Upgrade | Nâng phiên bản CNI/CSI hoặc node pool theo kế hoạch | Downtime, compatibility và rollback |

Không chạy fault injection trên production nếu chưa có phê duyệt, phạm vi và kế hoạch phục hồi. POC có thể dùng cluster riêng với cấu hình tương đương để thử các tình huống lỗi.

## 11. Thu thập bằng chứng trong POC

Mỗi lần thử cần lưu:

- Cluster/provider version, node type, zone và CNI/CSI version.
- Manifest, resource requests/limits, labels, taints và policy.
- StorageClass, volume type, size và topology.
- Autoscaler configuration, metric source và min/max.
- Load generator profile, concurrency, duration và dataset.
- Metrics p50/p95/p99, throughput, errors, resource usage và scaling time.
- Kubernetes Events, controller logs, application logs và traces.
- Thời gian khôi phục, dữ liệu mất hoặc sai khác, thao tác thủ công cần thiết.

Nên lưu raw result cùng với cách đo và điều kiện chạy. Một con số latency không có thông tin về payload, concurrency, region và thời gian chạy không đủ để đưa ra quyết định.

### Định nghĩa tiêu chí pass/fail trước khi chạy

Ví dụ:

- Pod-to-Pod p99 latency dưới ngưỡng được workload chấp nhận ở tải mục tiêu.
- NetworkPolicy chặn được luồng không được phép và cho phép luồng cần thiết trên mọi node.
- PVC attach/mount trong thời gian mục tiêu sau khi Pod reschedule.
- Snapshot restore đáp ứng RPO/RTO và dữ liệu qua kiểm tra integrity.
- Pod được đặt đúng zone/node theo topology và resource constraints.
- HPA đạt đủ replica trong thời gian scale mục tiêu mà không dao động kéo dài.
- Node autoscaler bổ sung capacity trước khi queue age hoặc request latency vượt SLO.

Các ngưỡng phải lấy từ workload SLO và operational requirements. Không dùng các ví dụ này làm giá trị chuẩn chung cho mọi cluster.

## 12. Các rủi ro và chi phí cần đưa vào quyết định

Chi phí nền tảng không chỉ là giá node:

- Network egress, NAT, load balancer, IP address và cross-zone traffic.
- Storage capacity, IOPS tier, snapshot, replication và backup.
- Node idle capacity để bảo đảm scale-up nhanh.
- Telemetry ingest, retention và flow logging.
- License hoặc support cho CNI, scheduler, storage hoặc autoscaler bổ sung.
- Nhân lực nâng cấp, xử lý sự cố, kiểm thử và quản lý nhiều control plane.

Một lựa chọn có chi phí hạ tầng thấp nhưng cần nhiều workaround có thể tạo tổng chi phí sở hữu cao. Ngược lại, tính năng managed có thể giảm vận hành nhưng giới hạn tùy biến hoặc phụ thuộc nhà cung cấp.

Đánh giá cả:

- Chi phí theo steady state và peak.
- Chi phí khi scale lên và khi workload nhàn rỗi.
- Chi phí backup/restore và lưu dữ liệu lâu dài.
- Chi phí chuyển dữ liệu hoặc chuyển workload sang nền tảng khác.
- Khả năng giữ manifest Kubernetes chuẩn và giảm lock-in.
- Hỗ trợ, SLA, escalation và thời gian xử lý sự cố.

## 13. Lựa chọn managed hay self-managed

Managed Kubernetes thường giảm công việc vận hành control plane và tích hợp cloud, nhưng vẫn cần quản lý workload, policy, node capacity, CNI/CSI behavior và ứng dụng. Một số thành phần được provider quản lý có thể giới hạn khả năng thay đổi hoặc yêu cầu dùng add-on được hỗ trợ.

Self-managed Kubernetes cho phép kiểm soát sâu hơn nhưng nhóm vận hành phải chịu trách nhiệm cho control plane, etcd, certificates, upgrades, backup, HA, CNI, CSI và recovery. Cần đánh giá năng lực trực ca, automation và quy trình xử lý sự cố trước khi chọn.

| Tiêu chí | Managed Kubernetes | Self-managed Kubernetes |
|---|---|---|
| Control plane | Provider thường vận hành | Tổ chức vận hành |
| Tùy biến control plane | Có thể bị giới hạn | Linh hoạt hơn |
| Upgrade | Có workflow/provider support | Tổ chức lập kế hoạch và thực hiện |
| CNI/CSI | Thường có lựa chọn tích hợp được hỗ trợ | Tổ chức chọn, cài và duy trì |
| Backup control plane | Phụ thuộc provider và dịch vụ | Tổ chức thiết kế và kiểm thử |
| Operational burden | Thấp hơn ở control plane, vẫn còn ở workload/node | Cao hơn trên toàn stack |
| Lock-in | Có thể cao hơn ở network, identity, storage integration | Có thể kiểm soát hơn nhưng phụ thuộc lựa chọn kỹ thuật |

Không có lựa chọn mặc định tốt nhất. Cần xem năng lực đội ngũ, yêu cầu compliance, hạ tầng hiện tại, workload đặc thù và chi phí vòng đời.

## 14. Ví dụ ra quyết định theo workload

### Nền tảng cho API stateless

Yêu cầu:

- Ingress qua load balancer, TLS và route theo hostname.
- Service discovery ổn định.
- NetworkPolicy cô lập frontend/API/database.
- HPA theo CPU hoặc request rate.
- Node autoscaler bổ sung capacity khi cần.

Ưu tiên kiểm tra ingress failover, network policy, IP capacity, p99 latency và time-to-capacity. Nếu không có state local, storage có thể không phải tiêu chí trọng yếu.

### Nền tảng cho database stateful

Yêu cầu:

- CSI driver ổn định, volume topology phù hợp.
- IOPS và latency đáp ứng workload.
- Snapshot, backup và restore đã kiểm chứng.
- Pod reschedule sau node/zone failure.
- Scheduling giữ workload ở topology tương thích.

Ưu tiên kiểm tra data integrity, recovery time, volume attach/detach, multi-zone behavior và backup độc lập. Không chọn storage chỉ dựa trên dung lượng hoặc access mode.

### Nền tảng cho worker theo queue

Yêu cầu:

- Kết nối ổn định tới broker.
- Custom/external metrics cho queue depth hoặc message age.
- HPA hoặc event-driven scaling.
- Node autoscaler và scale-down không làm mất message.
- Graceful shutdown, lease/visibility timeout và idempotency.

Ưu tiên đo queue age, time-to-capacity, cold start, retry rate, duplicate processing và hành vi khi scale về zero.

## 15. Quy trình chọn nền tảng

Một quy trình ra quyết định có thể gồm:

1. Thu thập workload profiles và SLO từ các nhóm ứng dụng.
2. Phân loại must-have, should-have và nice-to-have.
3. Xác định interface Kubernetes cần dùng và tính năng mở rộng bắt buộc.
4. Lập danh sách nền tảng ứng viên và kiểm tra compatibility/version/support.
5. Chấm scorecard sơ bộ dựa trên tài liệu và bằng chứng hiện có.
6. Thiết kế POC cho các tiêu chí rủi ro cao và must-have.
7. Chạy cùng bộ workload, tải và fault scenario trên từng ứng viên.
8. Tổng hợp performance, reliability, operational burden và cost.
9. Ghi rõ giới hạn, workaround, owner và kế hoạch giảm rủi ro.
10. Chọn nền tảng, xác định kiến trúc tham chiếu và kế hoạch rollout theo giai đoạn.

Không nên để điểm trung bình che giấu một điểm fail nghiêm trọng. Tiêu chí bắt buộc phải được đánh giá theo pass/fail trước, sau đó mới so sánh điểm và chi phí giữa các phương án đạt yêu cầu.

## 16. Những sai lầm thường gặp khi đánh giá

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chọn theo số lượng tính năng | Không biết tính năng có đáp ứng workload thật không | Dùng workload profile và test có số đo |
| Chỉ test Pod cùng node | Bỏ sót vấn đề overlay, routing và cross-zone | Test cùng node, khác node và khác zone |
| Xem RWO là một Pod duy nhất | Chọn sai storage semantics | Phân biệt RWO với RWOP và xác minh CSI |
| Chỉ đo IOPS tối đa | Không phản ánh latency và pattern thực tế | Đo p95/p99, queue depth và read/write mix |
| Chỉ kiểm tra HPA | Bỏ qua node capacity và provisioning delay | Đo từ metric tới Pod Ready |
| Chọn topology spread quá chặt | Pod Pending khi thiếu zone/node capacity | Thử khi một domain mất và đánh giá policy |
| Coi snapshot là backup | Dữ liệu có thể mất cùng failure domain | Backup độc lập và restore drill |
| Không kiểm tra scale-down | Job bị ngắt, volume detach hoặc request lỗi | Thử giảm tải và drain có kiểm soát |
| Không đo chi phí cross-zone/egress | Chi phí thực tế cao hơn dự tính | Đo traffic pattern và billing model |
| Bỏ qua upgrade/operational burden | Nền tảng khó duy trì sau khi chọn | Đánh giá lifecycle, support và năng lực đội ngũ |

## 17. Tự kiểm tra mức độ hiểu

1. Vì sao cần bắt đầu từ workload profile? **Vì API, database, worker và GPU workload có yêu cầu mạng, storage, scheduling và scaling khác nhau.**
2. NetworkPolicy API tồn tại có chứng minh CNI thực thi policy không? **Không. Cần xác minh implementation và thử luồng allow/deny thực tế.**
3. RWO có nghĩa chỉ một Pod được mount volume không? **Không. RWO giới hạn mount read-write ở một node; nhiều Pod trên cùng node vẫn có thể sử dụng tùy driver.**
4. Vì sao storage snapshot không thay thế backup? **Snapshot có thể cùng failure domain hoặc cùng quyền xóa với dữ liệu gốc và chưa chắc đáp ứng application consistency.**
5. Scheduler dùng requests hay limits để đặt Pod? **Thông thường scheduler dùng resource requests để đánh giá capacity; limits được thực thi ở runtime/kubelet theo loại tài nguyên.**
6. HPA có tạo node mới không? **Không. HPA điều chỉnh replica; scheduler và node autoscaler/provisioner xử lý capacity node.**
7. Nên đo điều gì khi đánh giá scaling? **Detection delay, scheduling delay, node provisioning, startup/readiness và time-to-capacity.**
8. Vì sao cần test tương tác giữa CNI, CSI và autoscaler? **Node mới hoặc Pod reschedule có thể làm lộ lỗi IPAM, driver, topology, permission hoặc attach volume.**
9. Có thể dùng điểm tổng scorecard để bỏ qua một must-have bị fail không? **Không. Must-have phải đạt trước khi so sánh tổng điểm.**

Lựa chọn nền tảng orchestration cần dựa trên khả năng đáp ứng workload thật. Hãy đánh giá mạng theo đường traffic và policy enforcement; lưu trữ theo semantics, hiệu năng và khả năng phục hồi; lập lịch theo tài nguyên, topology và fairness; mở rộng theo toàn bộ thời gian từ tín hiệu tải tới capacity sẵn sàng. Dùng scorecard để cấu trúc so sánh, nhưng xác minh must-have bằng POC có số đo và fault scenario. Quyết định cuối cùng cần tính cả khả năng vận hành, chi phí vòng đời và rủi ro tích hợp giữa các năng lực.
