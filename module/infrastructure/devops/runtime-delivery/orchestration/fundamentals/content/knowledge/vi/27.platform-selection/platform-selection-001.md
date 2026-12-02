# Xây dựng tiêu chí từ loại workload, quy mô và yêu cầu vận hành

Chọn nền tảng điều phối workload là quyết định về cách ứng dụng được triển khai, lập lịch, kết nối, lưu trữ, mở rộng, bảo vệ và phục hồi trong suốt vòng đời. Kubernetes là một lựa chọn phổ biến khi cần điều phối container theo trạng thái mong muốn, nhưng việc chọn đúng nền tảng còn phụ thuộc vào loại workload, quy mô, mức sẵn sàng, kỹ năng đội ngũ, ràng buộc dữ liệu và chi phí vận hành.

Không nên bắt đầu bằng câu hỏi “dùng Kubernetes nào?”. Hãy bắt đầu từ workload cần chạy và kết quả vận hành cần đạt. Một API stateless có lưu lượng biến động, một database nhiều dữ liệu bền vững, một batch job chạy vài giờ và một agent phải có mặt trên từng node có những yêu cầu khác nhau. Nền tảng phù hợp phải đáp ứng được các yêu cầu quan trọng với độ phức tạp và chi phí có thể chấp nhận trong nhiều năm, kể cả khi nâng cấp, mở rộng hoặc chuyển đổi.

## Bắt đầu từ yêu cầu workload

Trước khi so sánh nền tảng, lập danh mục workload dự kiến. Mỗi workload cần mô tả ít nhất mục đích, mô hình xử lý, tài nguyên, trạng thái dữ liệu, tải, phụ thuộc và mức độ quan trọng.

### Phân loại workload

| Loại workload | Đặc điểm | Yêu cầu điều phối cần xem xét |
|---|---|---|
| API/web stateless | Replica có thể thay thế; dữ liệu chính nằm ở dịch vụ khác. | Rollout không gián đoạn, readiness, autoscaling, service discovery và ingress. |
| Worker bất đồng bộ | Đọc message/job từ queue; tải có thể tăng theo backlog. | Concurrency, graceful shutdown, retry/idempotency, scale theo queue metric và giới hạn downstream. |
| Stateful service | Cần identity, volume hoặc thứ tự khởi động ổn định. | Persistent storage, backup/restore, topology, replication, failover và consistency. |
| Batch/scheduled job | Chạy hữu hạn hoặc theo lịch; có thể tiêu thụ tài nguyên lớn trong thời gian ngắn. | Queueing, parallelism, deadline, retry, quota và ưu tiên thấp hơn dịch vụ tương tác. |
| Node-level agent | Cần chạy trên mỗi node hoặc một nhóm node. | DaemonSet, quyền truy cập host, toleration, cập nhật theo node và tài nguyên dành cho hệ thống. |
| Event-driven/scale-to-zero | Workload khởi chạy khi có event hoặc request. | Event source, cold start, concurrency, scale-to-zero và độ tin cậy của trigger. |
| GPU/HPC/parallel | Cần accelerator, topology hoặc giao tiếp hiệu năng cao. | Device plugin, node pool chuyên dụng, scheduling, driver, network và quota thiết bị. |
| Edge/remote site | Chạy ở địa điểm có kết nối hạn chế hoặc không ổn định. | Footprint nhỏ, quản trị từ xa, đồng bộ cấu hình, local autonomy và cập nhật an toàn. |

Một nền tảng có thể hỗ trợ nhiều loại workload, nhưng không có nghĩa mọi loại nên được đặt chung một cluster hoặc cùng chính sách. Database cần backup và phục hồi dữ liệu; batch cần kiểm soát mức chiếm dụng; node agent cần quyền host; API cần latency ổn định. Khác biệt về trust, failure domain và vòng đời có thể yêu cầu tách namespace, node pool hoặc cluster.

### Xác định yêu cầu chức năng và phi chức năng

Yêu cầu chức năng mô tả khả năng nền tảng phải cung cấp: triển khai container, service discovery, lưu trữ, scheduling, secret integration, job scheduling, autoscaling, rollout hoặc policy. Yêu cầu phi chức năng mô tả chất lượng cần đạt: availability, latency, throughput, bảo mật, khả năng phục hồi, khả năng quan sát, chi phí và thời gian vận hành.

Với mỗi workload, hãy ghi rõ:

- **Mức quan trọng:** ảnh hưởng đến người dùng, doanh thu, dữ liệu hoặc hoạt động nội bộ.
- **SLO:** availability, latency, tỷ lệ lỗi và thời gian xử lý cần đạt.
- **RPO/RTO:** lượng dữ liệu có thể mất và thời gian khôi phục chấp nhận được.
- **Tải:** tải trung bình, peak, tốc độ tăng, burst duration và mùa vụ.
- **Tài nguyên:** CPU, memory, disk, IOPS, network, GPU và số Pod/worker.
- **Dữ liệu:** ephemeral hay persistent, kích thước, tốc độ tăng, retention và yêu cầu consistency.
- **Phụ thuộc:** database, broker, DNS, API ngoài, identity provider, storage và network path.
- **Bảo mật:** phân loại dữ liệu, quyền truy cập, isolation, encryption, audit và yêu cầu tuân thủ.
- **Vận hành:** ai deploy, trực sự cố, nâng cấp, vá, backup, restore và chịu trách nhiệm chi phí.

Đừng chỉ ghi “high availability” hoặc “scale lớn”. Hãy chuyển thành mục tiêu đo được, ví dụ API cần availability 99,9% theo tháng, xử lý peak 2.000 request/giây, latency p95 dưới 250 ms và phục hồi trong 30 phút. Mục tiêu phải phản ánh nhu cầu thật và khả năng đầu tư.

## Tạo hồ sơ workload trước khi chọn nền tảng

Một workload profile ngắn giúp các nhóm so sánh trên cùng cơ sở. Ví dụ dưới đây là cấu trúc tài liệu nội bộ minh họa, không phải Kubernetes API resource:

```yaml
workload: order-api
class: stateless-api
criticality: high
availability_slo: 99.9%
latency_slo:
  p95: 250ms
traffic:
  average_rps: 300
  peak_rps: 2000
  burst_duration: 20m
scaling:
  min_replicas: 3
  max_replicas: 30
  signals: [cpu, request-rate]
resources_per_pod:
  cpu_request: 500m
  memory_request: 768Mi
state:
  type: external-database
  rpo: 5m
  rto: 30m
dependencies:
  - orders-db
  - payment-api
  - message-broker
security:
  data_classification: confidential
  identity: workload-identity
operations:
  owner: team-orders
  on_call: required
```

Các giá trị trong ví dụ chỉ để minh họa. Nên lấy tải từ metric hiện có, test tải hoặc ước lượng đã được owner xác nhận. Nếu chưa biết peak hoặc RPO/RTO, ghi rõ giả định và mức độ không chắc chắn thay vì xem con số ước lượng là cam kết.

## Đánh giá quy mô và hình dạng tải

Quy mô không chỉ là tổng số Pod. Cần hiểu số workload, số cluster, số node, mật độ Pod, số namespace, số object, tốc độ thay đổi trạng thái và tải lên control plane.

### Các chiều mở rộng

- **Horizontal workload scaling:** tăng/giảm replica hoặc worker.
- **Vertical workload scaling:** tăng CPU/memory cho mỗi Pod.
- **Node scaling:** thêm/bớt node hoặc thay đổi kích thước node.
- **Cluster scaling:** tăng số cluster, tách region hoặc tách failure domain.
- **Control-plane scaling:** khả năng API server, etcd, scheduler và controller xử lý object, watch và request.
- **Data/service scaling:** mở rộng database, broker, storage, NAT, ingress và dependency ngoài cluster.

Autoscaling ở một lớp không bảo đảm các lớp khác mở rộng theo. HPA có thể tăng replica nhưng database connection limit có thể bị chạm trước. Node autoscaler có thể thêm node nhưng vẫn không giải quyết được thiếu IP, quota cloud, storage attach limit hoặc node selector không có pool phù hợp.

### Ước lượng requests và node capacity

Với workload chạy trên Kubernetes, scheduler dùng resource requests để tính khả năng đặt Pod. Ước lượng ban đầu có thể dùng:

\[
TotalRequest = Replicas \times (AppRequest + SidecarRequest) + OtherPodOverhead
\]

Số node tối thiểu theo một tài nguyên có thể ước lượng:

\[
Nodes = \left\lceil \frac{TotalRequest}{AllocatablePerNode} \right\rceil
\]

Đây chỉ là ước lượng sơ bộ. Phải tính riêng CPU, memory, Pod slots, ephemeral storage, GPU, topology, taint/affinity, DaemonSet, system reservation và headroom. Scheduler không thể đặt một Pod nếu không có node thỏa tất cả điều kiện, dù tổng tài nguyên toàn cluster nhìn chung còn dư.

Ví dụ, 12 replica có mỗi Pod request 500m CPU và 768Mi memory; sidecar request 100m CPU và 128Mi memory. Tổng request xấp xỉ 7,2 CPU và 10,5Gi memory. Nếu mỗi node có allocatable 3,5 CPU và 14Gi memory, giới hạn CPU gợi ý cần ít nhất 3 node cho nhóm Pod này. Con số này chưa tính DaemonSet, workload khác, headroom, phân bố zone và khả năng mất một node. Nếu muốn chịu được mất một node mà vẫn giữ tải, phải tính lại capacity theo số node còn lại sau failure.

Không dùng CPU usage trung bình làm thay thế requests. Usage mô tả mức dùng tại thời điểm đo; request ảnh hưởng đến scheduling và khả năng đặt Pod. Đo peak và percentile trong nhiều chu kỳ tải, sau đó thử nghiệm tải để xác định mức request/limit phù hợp.

### Headroom và khả năng chịu lỗi

Cluster cần capacity dự phòng cho rollout, autoscaling, node maintenance và lỗi hạ tầng. Nếu mọi node luôn chạy gần allocatable tối đa, một Pod mới có thể Pending trong lúc rollout hoặc khi một node bị mất.

Hãy xác định:

- Mức headroom theo CPU, memory, Pod slots, IP, storage và network.
- Khả năng chịu mất một node hoặc một zone mà vẫn giữ SLO.
- Tài nguyên cần cho DaemonSet và system component trên mỗi node mới.
- Dung lượng tăng tạm thời do `maxSurge` trong rolling update.
- Khả năng node autoscaler tạo node đúng loại và đúng zone.
- Giới hạn quota và thời gian cấp phát node của cloud/provider.

Headroom quá thấp làm tăng nguy cơ gián đoạn; headroom quá cao làm tăng chi phí idle. Chọn theo SLO, thời gian cấp node, mô hình tải và chi phí của từng loại tài nguyên.

## Chọn mô hình nền tảng

Sau khi có workload profile và ước lượng tải, so sánh các mô hình cung cấp runtime. Tên gọi thương mại khác nhau giữa nhà cung cấp; cần so sánh trách nhiệm thực tế thay vì chỉ so sánh nhãn sản phẩm.

| Mô hình | Điểm mạnh | Đánh đổi và giới hạn | Phù hợp khi |
|---|---|---|---|
| Managed Kubernetes | Provider quản lý một phần control plane, tích hợp cloud IAM/network/storage và có thể cung cấp nâng cấp/backup control plane. | Vẫn cần quản lý workload, node pool theo mô hình dịch vụ, policy, dữ liệu và chi phí; có giới hạn theo provider. | Cần API Kubernetes và muốn giảm gánh nặng vận hành control plane. |
| Self-managed Kubernetes | Toàn quyền với control plane, network, runtime và cấu hình. | Đội ngũ phải vận hành HA, etcd, PKI, nâng cấp, backup, security và incident. | Có yêu cầu đặc thù, môi trường riêng hoặc năng lực SRE/platform đủ mạnh. |
| Kubernetes distribution/platform nội bộ | Có thể chuẩn hóa policy, developer workflow, observability và multi-tenancy. | Cần quản lý lifecycle của distribution, add-on và abstraction; có nguy cơ khóa vào cách triển khai riêng. | Nhiều team cần self-service nhất quán và guardrail dùng chung. |
| Container PaaS/serverless containers | Ít thao tác cluster, scale theo request/event, có thể scale-to-zero. | Ít quyền điều khiển scheduling/node/network; giới hạn runtime, thời gian chạy hoặc cấu hình. | Ứng dụng stateless, event-driven, tải biến động và không cần quyền Kubernetes sâu. |
| VM hoặc bare-metal orchestration | Mô hình vận hành quen thuộc, kiểm soát OS/runtime và có thể phù hợp ứng dụng legacy. | Cần tự quản lý deployment, service discovery, scaling và self-healing ở cấp ứng dụng. | Workload legacy, yêu cầu OS/kernel hoặc phần cứng đặc thù. |
| Hybrid/multi-cluster | Đáp ứng data residency, latency, region hoặc failure domain riêng. | Tăng độ phức tạp identity, networking, policy, observability, upgrade và DR. | Có yêu cầu bắt buộc về địa điểm, độc lập sự cố hoặc quản trị. |

Managed Kubernetes không có nghĩa provider chịu trách nhiệm cho toàn bộ ứng dụng. Phải đọc rõ ai quản lý control plane, node OS, CNI/CSI, upgrade window, backup, log/audit, support và khôi phục. Với self-managed, chi phí kỹ sư vận hành thường lớn hơn phần chi phí VM nhìn thấy trên hóa đơn.

### Có thật sự cần Kubernetes không?

Kubernetes có giá trị khi cần điều phối nhiều workload container, scheduling trên nhiều node, desired state reconciliation, service discovery, rollout, self-healing, policy và hệ sinh thái mở rộng. Tuy nhiên, với một service nhỏ, ít thay đổi và không cần các khả năng này, VM, container PaaS hoặc serverless có thể đáp ứng với ít thành phần vận hành hơn.

Hãy cân nhắc Kubernetes khi:

- Có nhiều service hoặc workload với vòng đời và tài nguyên khác nhau.
- Cần triển khai lặp lại trên nhiều môi trường hoặc cluster.
- Cần autoscaling, rollout, service discovery và self-healing có kiểm soát.
- Cần chuẩn hóa platform API cho nhiều đội phát triển.
- Có đội ngũ đủ năng lực vận hành hoặc có managed service phù hợp.

Hãy cân nhắc giải pháp đơn giản hơn khi:

- Workload ít, ổn định và không cần scheduling phức tạp.
- Một dịch vụ managed có thể đáp ứng SLO mà không cần quản lý cluster.
- Đội ngũ chưa có năng lực trực và xử lý sự cố Kubernetes.
- Chi phí control plane, node, observability và platform engineering lớn hơn lợi ích nhận được.

Không chọn Kubernetes chỉ vì ứng dụng đã được đóng gói thành container. Container là định dạng đóng gói; Kubernetes là hệ thống điều phối với các trách nhiệm và độ phức tạp riêng.

## Tiêu chí kỹ thuật cần kiểm tra

### Scheduling và tài nguyên

Nền tảng có hỗ trợ resource requests/limits, node labels, taints/tolerations, affinity/anti-affinity, topology spread, priority, quota và GPU/device scheduling cần thiết không? Có thể tách node pool theo workload class, kiến trúc CPU, zone và mức độ tin cậy không?

Kiểm tra cả giới hạn thực tế: Pod tối đa mỗi node, IP cấp cho Pod, số volume attach, tài nguyên mở rộng, thời gian autoscaler cấp node và quota của provider. Một nền tảng có API hỗ trợ GPU không có nghĩa region hoặc node type cần dùng đang có sẵn.

### Networking và service discovery

Xác định yêu cầu về Pod-to-Pod, Service, DNS, ingress/gateway, egress, private connectivity, load balancing, NetworkPolicy, IPv4/IPv6 và service mesh. Kiểm tra CNI có thực thi policy, hỗ trợ topology và đáp ứng throughput/latency cần thiết không.

Nếu workload gọi database hoặc API ngoài cluster, tính cả NAT, firewall, proxy, private link, DNS resolver, connection tracking và quota. Một cluster có network nội bộ tốt vẫn có thể bị nghẽn ở egress gateway hoặc dependency dùng chung.

### Storage và dữ liệu

Đánh giá CSI driver, StorageClass, volume mode/access mode, dynamic provisioning, snapshot, expansion, topology, encryption, IOPS, throughput và attach limits. Với StatefulSet, kiểm tra khả năng gắn PVC sau khi Pod reschedule và quy trình khôi phục dữ liệu.

Kubernetes quản lý vòng đời object volume theo integration đã cấu hình; nó không tự hiểu tính nhất quán nghiệp vụ của database. Cần backup/restore ở cấp ứng dụng hoặc database, kiểm thử failover và xác định RPO/RTO. Snapshot không tự động thay thế backup độc lập.

### Availability và disaster recovery

Xác định control plane, worker, storage và network có phân bố theo zone/region không. Kiểm tra cách nền tảng xử lý node failure, control-plane upgrade, maintenance, cluster outage và region failure. Đối với multi-cluster, xác định traffic failover, data replication, identity, DNS và thứ tự phục hồi dependency.

Một cluster trải trên nhiều zone không tự tạo DR hoàn chỉnh. Nếu database, registry, DNS hoặc secret manager vẫn chỉ có một failure domain, toàn hệ thống vẫn có điểm lỗi chung. Thiết kế DR phải bao gồm dữ liệu và dịch vụ phụ thuộc, không chỉ số lượng cluster.

### Bảo mật và multi-tenancy

Đánh giá RBAC, OIDC/SSO, ServiceAccount, workload identity, Secret encryption, audit log, admission policy, Pod Security, image verification, NetworkPolicy và node isolation. Xác định có cần tách namespace, node pool hay cluster theo trust boundary và data classification.

Namespace hỗ trợ phân quyền và quota nhưng không phải ranh giới kernel mạnh cho workload không đáng tin cậy. Nếu yêu cầu isolation cao, cân nhắc sandboxed runtime, dedicated node hoặc cluster riêng. Kiểm tra khả năng quản lý key, rotation, image supply chain và phản ứng khi credential bị lộ.

### Observability và vận hành

Nền tảng cần tích hợp metrics, logs, traces, events, audit, alerting và dashboard. Xác định ai nhận alert, dữ liệu được lưu bao lâu, chi phí telemetry ra sao và có thể truy vết request xuyên service không.

Kiểm tra workflow vận hành: deploy, rollback, upgrade, node drain, certificate rotation, backup, restore, capacity planning, incident response và access break-glass. Nếu nền tảng không hỗ trợ automation hoặc audit cho các hoạt động thường xuyên, gánh nặng vận hành sẽ tăng nhanh theo số workload.

## Đánh giá năng lực đội ngũ và mô hình ownership

Nền tảng phù hợp trên giấy vẫn có thể thất bại nếu không có người vận hành. Hãy xác định rõ trách nhiệm của:

- **Platform team:** cluster lifecycle, node pool, networking/storage integration, identity, policy, observability và capacity.
- **Application team:** image, manifest, resource requests, probes, rollout, dependency behavior và SLO của service.
- **Data/service owner:** database, broker, backup, restore, quota và consistency.
- **Cloud/provider:** các thành phần được quản lý theo hợp đồng dịch vụ, support và giới hạn nền tảng.
- **Security team:** baseline, identity, vulnerability policy, audit và exception.

Mỗi khả năng phải có owner. Ví dụ, ai gia hạn certificate ingress? Ai restore PVC? Ai xử lý node pool hết quota? Ai quyết định rollback khi schema đã thay đổi? Nếu không có câu trả lời, đó là khoảng trống vận hành cần giải quyết trước khi chọn.

Đánh giá năng lực hiện có về Linux, networking, storage, Kubernetes, security, automation, SRE và incident management. Nếu chọn self-managed Kubernetes, cần tính trực on-call và khả năng xử lý sự cố control plane, etcd, CNI/CSI, certificate và upgrade. Nếu dùng managed service, vẫn cần năng lực vận hành workload và hiểu giới hạn của provider.

## Tính tổng chi phí sở hữu (TCO)

Giá node không phải toàn bộ chi phí nền tảng. TCO cần tính cả chi phí trực tiếp và chi phí vận hành:

| Nhóm chi phí | Thành phần cần tính |
|---|---|
| Compute | Control-plane fee nếu có, worker node, GPU, node dự phòng, idle headroom và autoscaling burst. |
| Storage | Persistent volume, snapshot, backup, IOPS, throughput và data retention. |
| Network | Load balancer, NAT, egress traffic, private link, firewall và cross-zone/cross-region transfer. |
| Observability | Metrics ingestion/retention, log volume, tracing, alerting và SIEM/audit. |
| Platform add-ons | Registry, service mesh, ingress, policy engine, secret manager, backup operator và support. |
| People | Platform engineering, SRE/on-call, security, upgrade, incident response và training. |
| Reliability | DR environment, replication, backup copies, failover drills và capacity dự phòng. |
| Migration/exit | Chuyển workload, dữ liệu, network, CI/CD, đào tạo và thời gian chạy song song. |

Managed service có thể giảm công việc vận hành control plane nhưng vẫn có chi phí node, storage, network, telemetry và support. Self-managed có thể giảm một số khoản phí dịch vụ nhưng tăng nhân lực và rủi ro vận hành. Hãy tính TCO theo workload và theo năm, gồm cả peak, tăng trưởng và chi phí khi workload nhàn rỗi.

Một so sánh công bằng cần cùng giả định: cùng SLO, số zone, headroom, retention, backup, throughput và support level. Nếu một phương án chỉ rẻ vì không tính DR, on-call hoặc observability, kết quả so sánh sẽ gây hiểu lầm.

## Dùng ma trận trọng số để so sánh phương án

Sau khi xác định tiêu chí, có thể chấm điểm từng phương án theo thang 1–5. Trọng số phản ánh tầm quan trọng; điểm số cần có bằng chứng từ tài liệu, thử nghiệm hoặc cam kết dịch vụ.

| Tiêu chí | Trọng số minh họa | Bằng chứng cần tìm |
|---|---:|---|
| Fit với loại workload | 20% | Stateful/batch/daemon/GPU, scheduling và runtime compatibility. |
| Reliability và DR | 20% | SLO, zone/region design, backup/restore, failover và support. |
| Security và compliance | 15% | IAM, isolation, encryption, audit, image policy và data residency. |
| Vận hành và kỹ năng | 15% | Upgrade, troubleshooting, automation, ownership và on-call. |
| Scale và hiệu năng | 10% | Peak capacity, autoscaling, network/storage throughput và limits. |
| TCO | 15% | Compute, network, storage, observability, support và nhân lực. |
| Portability/exit | 5% | API compatibility, data export, IaC và phụ thuộc dịch vụ độc quyền. |

Điểm tổng có thể tính:

\[
Score = \sum_{i=1}^{n}(Weight_i \times Rating_i)
\]

Nếu trọng số dùng phần trăm, chuẩn hóa tổng trọng số bằng 1 hoặc 100% trước khi tính. Ví dụ, một phương án đạt điểm 4/5 ở tiêu chí trọng số 20% đóng góp 0,8 điểm trên thang tổng 5.

Trọng số trong bảng chỉ là ví dụ. Với workload dữ liệu nhạy cảm, security/data residency có thể quan trọng hơn TCO; với batch nội bộ, throughput và chi phí có thể chiếm tỷ trọng cao. Không chọn phương án chỉ vì tổng điểm cao nếu nó không đáp ứng một yêu cầu bắt buộc.

### Tách tiêu chí bắt buộc và tiêu chí tối ưu

Trước khi chấm điểm, xác định **hard constraints**: yêu cầu mà phương án không đáp ứng thì bị loại, ví dụ region được phép lưu dữ liệu, RPO tối đa, loại GPU, kết nối private hoặc chứng nhận tuân thủ bắt buộc.

Các tiêu chí còn lại là **trade-offs** để tối ưu: chi phí, mức tự động hóa, portability, độ dễ dùng, thời gian triển khai và mức tùy biến. Tách hai nhóm giúp tránh bù trừ sai, chẳng hạn một điểm TCO tốt không thể bù cho việc vi phạm data residency.

## Thử nghiệm POC theo workload thật

Proof of Concept (POC) cần xác minh các rủi ro lớn nhất bằng workload đại diện, không chỉ chạy một Pod mẫu. Nên chọn một stateless API, một workload stateful hoặc tích hợp storage, và một job/worker nếu đó là nhóm quan trọng của hệ thống.

Kịch bản POC nên gồm:

1. **Deploy:** build/pull image, cấu hình Secret, rollout và rollback.
2. **Scheduling:** requests/limits, node affinity, taints, topology spread và Pod Pending.
3. **Scale:** HPA theo metric, node autoscaler, scale-down và giới hạn downstream.
4. **Network:** DNS, Service discovery, ingress, egress, NetworkPolicy và private endpoint.
5. **Storage:** PVC provisioning, attach/mount, snapshot, restore và kiểm tra dữ liệu.
6. **Failure:** kill Pod, mất node, mất zone giả lập, dependency chậm và network partition có kiểm soát.
7. **Security:** RBAC, workload identity, Secret rotation, image signature và admission policy.
8. **Observability:** metrics/logs/traces, alert routing, dashboard và runbook.
9. **Operations:** upgrade, node drain, certificate rotation, backup và khôi phục.
10. **Cost:** đo usage, idle capacity, egress, telemetry và effort vận hành.

Ghi lại kết quả đo, cấu hình, phiên bản, giả định, giới hạn và lỗi gặp phải. POC phải có tiêu chí pass/fail trước khi chạy; nếu không, nhóm dễ diễn giải kết quả theo cảm nhận.

## Ví dụ chọn nền tảng cho ba nhóm workload

### Nhóm A: API stateless và worker bất đồng bộ

API cần rollout, service discovery, HPA và ingress; worker cần scale theo queue depth, xử lý shutdown có kiểm soát và idempotency. Managed Kubernetes có thể phù hợp nếu đội ngũ cần Kubernetes API, có nhiều service và đã có năng lực platform. Container PaaS/event-driven service có thể phù hợp hơn nếu workload đơn giản và không cần scheduling sâu.

Các tiêu chí quan trọng là latency, scale-up time, connection pool đến database, rate limit của broker và chi phí khi tải thấp. POC cần thử burst traffic, queue backlog, rollout trong lúc xử lý request và dependency bị chậm.

### Nhóm B: Database và workload stateful

Database cần volume bền vững, backup, restore, replication, consistency và failover. StatefulSet giúp quản lý identity và volume claim theo Pod; nó không tự cung cấp database replication hoặc backup hợp lệ. Nếu đội dữ liệu đã có managed database đáp ứng SLO, dùng dịch vụ đó có thể giảm gánh nặng vận hành hơn việc tự chạy database trong cluster.

Nếu phải chạy database trên Kubernetes, đánh giá CSI, topology, storage performance, operator maturity, backup/restore, upgrade compatibility, fencing và quy trình phục hồi. POC phải đo IOPS/latency, thử node failure và restore dữ liệu, không chỉ xác nhận PVC được mount.

### Nhóm C: Batch và workload tính toán lớn

Batch có thể tiêu thụ CPU/memory/GPU lớn nhưng không cần latency tương tác. Kubernetes Job/CronJob, quota, priority và node pool chuyên dụng có thể phù hợp. Nếu có hàng nghìn job cần queueing/fairness, gang scheduling hoặc phân bổ accelerator phức tạp, cần đánh giá scheduler/plugin hoặc batch platform chuyên dụng.

Các tiêu chí quan trọng là throughput, thời gian chờ, mức sử dụng node, khả năng preemption/retry, quota theo nhóm và chi phí idle. POC cần thử nhiều job đồng thời, job lỗi, node bị mất và workload tương tác chạy song song.

## Kiến trúc tham chiếu cho nền tảng điều phối

Một nền tảng Kubernetes dùng chung thường có các lớp sau:

```mermaid
flowchart TD
    A[Developer / CI pipeline] --> B[Artifact registry và release metadata]
    B --> C[GitOps hoặc deployment API]
    C --> D[Cluster API / control plane]
    D --> E[Scheduler và controllers]
    E --> F[Node pools / container runtime]
    F --> G[Pods và workloads]
    G --> H[Service discovery / CNI / Gateway]
    G --> I[CSI / persistent storage]
    G --> J[Metrics / logs / traces]
    K[Identity / RBAC / policy] --> C
    K --> D
    K --> G
    L[Autoscaler / capacity manager] --> E
    L --> F
    J --> M[Alerting / SLO / operations]
```

Sơ đồ thể hiện các capability cần xem xét khi chọn nền tảng, không phải yêu cầu mọi thành phần phải đến từ cùng một nhà cung cấp. Cần kiểm tra khả năng tích hợp, tương thích phiên bản và ownership ở ranh giới giữa các lớp.

## Lập kế hoạch triển khai và mở rộng theo giai đoạn

Sau khi chọn phương án, triển khai theo các giai đoạn có thể đo lường:

1. **Foundation:** network, identity, node pool, storage, registry, observability và policy baseline.
2. **Pilot:** một nhóm workload đại diện, owner rõ ràng và SLO đo được.
3. **Operational readiness:** runbook, on-call, backup/restore, upgrade, quota và cost reporting.
4. **Migration waves:** chuyển workload theo mức rủi ro và dependency; giữ khả năng rollback trong từng đợt.
5. **Scale-out:** bổ sung team, namespace, node pool và automation sau khi policy ổn định.
6. **Continuous improvement:** review capacity, security, SLO, TCO và platform experience định kỳ.

Không chuyển toàn bộ workload cùng lúc chỉ để hoàn tất migration nhanh. Workload stateful, hệ thống có nhiều dependency hoặc yêu cầu RPO/RTO nghiêm ngặt cần kế hoạch dữ liệu và cutover riêng.

## Khả năng portability và chiến lược rời nền tảng

Portability không chỉ là dùng Kubernetes API. Workload có thể phụ thuộc vào cloud IAM, load balancer annotation, storage class, ingress controller, DNS, secret manager, monitoring agent hoặc dịch vụ dữ liệu độc quyền.

Để giảm rủi ro chuyển đổi:

- Version hóa manifest và IaC; tách cấu hình môi trường khỏi application image.
- Ghi lại dependency provider-specific và API không chuẩn.
- Dùng image OCI và artifact digest có thể lưu giữ/di chuyển theo chính sách.
- Có phương án export dữ liệu, backup và restore ở nền tảng đích.
- Kiểm tra tương thích StorageClass, LoadBalancer, ingress, identity và NetworkPolicy.
- Định kỳ thử triển khai workload mẫu ở môi trường thay thế nếu portability là yêu cầu quan trọng.
- Tính chi phí egress và thời gian chạy song song khi di chuyển dữ liệu.

Không nên tối ưu portability bằng cách cấm mọi tích hợp đặc thù. Một dịch vụ managed có thể giảm đáng kể gánh nặng vận hành; hãy chấp nhận phụ thuộc có chủ đích khi lợi ích lớn hơn chi phí thoát nền tảng và có kế hoạch dữ liệu rõ ràng.

## Những dấu hiệu cho thấy phương án chưa phù hợp

- Không thể đáp ứng hard constraint về data residency, identity, network hoặc RPO/RTO.
- Workload stateful không có quy trình backup/restore đã kiểm thử.
- HPA tăng replica nhưng downstream không chịu được tải hoặc không có connection budget.
- Node autoscaler không thể tạo loại node cần thiết trong thời gian SLO cho phép.
- Không có người chịu trách nhiệm certificate, upgrade, incident hoặc cost.
- Policy multi-team chỉ dựa vào namespace nhưng không có quota, RBAC và network controls.
- Chi phí quan sát, egress, support hoặc nhân lực bị bỏ ngoài TCO.
- POC chỉ chứng minh “Pod chạy được”, chưa thử failure, rollout, scale, storage và restore.
- Không có cách export dữ liệu hoặc xử lý phụ thuộc provider khi cần rời nền tảng.

## Ghi nhớ

Chọn nền tảng từ workload profile và yêu cầu vận hành: loại workload, tải, tài nguyên, dữ liệu, SLO, RPO/RTO, bảo mật, dependency, kỹ năng đội ngũ và TCO. Phân biệt hard constraints với tiêu chí có thể đánh đổi; dùng ma trận trọng số để so sánh nhưng yêu cầu bắt buộc không được bù bằng điểm ở tiêu chí khác.

Kubernetes phù hợp khi cần điều phối container trên nhiều node với desired state, scheduling, discovery, rollout, self-healing và policy. Managed Kubernetes giảm một phần gánh nặng control plane; self-managed tăng quyền kiểm soát nhưng cần năng lực vận hành; container PaaS/serverless hoặc VM có thể phù hợp hơn với workload đơn giản hoặc đặc thù. Xác minh lựa chọn bằng POC có failure, scale, storage, security và restore; sau đó triển khai theo giai đoạn với owner, SLO, runbook và kế hoạch rời nền tảng rõ ràng.
