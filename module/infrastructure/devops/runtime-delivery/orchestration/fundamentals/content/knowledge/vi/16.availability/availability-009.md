# Kiểm chứng mục tiêu sẵn sàng bằng thử nghiệm lỗi có kiểm soát

## Vì sao cần chủ động thử nghiệm lỗi?

Một workload có nhiều replica, readiness probe, PodDisruptionBudget và autoscaling chưa chắc đã đáp ứng mục tiêu sẵn sàng khi có sự cố. Những cấu hình này mô tả cách Kubernetes nên điều phối workload; chúng không tự chứng minh rằng người dùng vẫn truy cập được ứng dụng khi Pod bị mất, node ngừng hoạt động, mạng chập chờn hoặc database failover.

**Thử nghiệm lỗi có kiểm soát (controlled failure testing)** là cách chủ động tạo ra một tình huống lỗi có phạm vi và thời gian giới hạn để quan sát hành vi thực tế của hệ thống. Mục tiêu là kiểm chứng một giả thuyết cụ thể về khả năng duy trì dịch vụ và phục hồi, dựa trên chỉ số đo được. Cách tiếp cận này là một phần của chaos engineering, nhưng không có nghĩa là tạo lỗi ngẫu nhiên không giới hạn. Mỗi thử nghiệm cần có giả thuyết, điều kiện an toàn, tín hiệu quan sát, tiêu chí dừng và phương án khôi phục.

Trong Kubernetes, có thể bắt đầu bằng việc xóa một Pod trong môi trường thử nghiệm để xác minh Deployment tạo Pod thay thế và Service tiếp tục có endpoint sẵn sàng. Sau đó mở rộng sang drain node, giới hạn tài nguyên, làm chậm dependency, gây lỗi mạng hoặc thử khôi phục volume. Mỗi bước kiểm chứng một lớp khác nhau của tính sẵn sàng.

Một thử nghiệm chỉ có giá trị khi trả lời được câu hỏi: trong điều kiện lỗi đã định nghĩa, người dùng có còn thực hiện được chức năng quan trọng trong giới hạn SLO hay không, và hệ thống có phục hồi đúng thời gian kỳ vọng không?

## Bắt đầu từ SLI, SLO và ngân sách lỗi

Trước khi tạo lỗi, cần xác định mục tiêu cần kiểm chứng. Không nên dùng số Pod `Running` làm đại diện duy nhất cho tính sẵn sàng vì Pod có thể đang chạy nhưng không nhận traffic, không truy cập được database hoặc trả kết quả sai.

- **SLI (Service Level Indicator):** chỉ số đo chất lượng dịch vụ từ góc nhìn đã chọn, ví dụ tỷ lệ request thành công, độ trễ hoặc khả năng hoàn tất giao dịch.
- **SLO (Service Level Objective):** mục tiêu đặt cho SLI trong một cửa sổ thời gian, ví dụ 99,9% request hợp lệ thành công trong 30 ngày.
- **Error budget:** phần lỗi được phép trong cửa sổ SLO. Với SLO theo tỷ lệ thành công, ngân sách lỗi là phần request có thể thất bại mà không vượt mục tiêu.

Ví dụ, nếu SLI là tỷ lệ request hợp lệ trả kết quả thành công trong giới hạn 2 giây, có thể định nghĩa:

\[
\text{Availability SLI} = \frac{\text{Số request thành công trong ngưỡng}}{\text{Tổng request hợp lệ}} \times 100\%
\]

Nếu SLO là 99,9% trong cửa sổ 30 ngày, phần lỗi tối đa theo tỷ lệ là 0,1%. Với 30 ngày liên tục, tương đương khoảng 43,2 phút downtime nếu đo theo thời gian; với SLI dựa trên request, ngân sách được tính theo số request thất bại, không nhất thiết tương đương số phút downtime.

SLI cần phản ánh nghiệp vụ. Có thể loại trừ request sai định dạng hoặc bị từ chối do quyền người dùng nếu đó không phải lỗi dịch vụ; nhưng phải định nghĩa nhất quán. Với hệ thống xử lý đơn hàng, request trả HTTP 200 nhưng ghi dữ liệu sai không nên được tính là thành công. Có thể cần SLI riêng cho giao dịch hoàn tất đúng, latency, queue processing lag và khả năng đọc dữ liệu.

Trước thử nghiệm, ghi lại baseline: tỷ lệ thành công, p95/p99 latency, throughput, số endpoint Ready, số replica khả dụng, lỗi dependency và mức sử dụng tài nguyên. Không có baseline thì khó biết thử nghiệm đã làm hệ thống suy giảm đến đâu.

## Viết giả thuyết có thể kiểm chứng

Giả thuyết nên mô tả rõ sự kiện, phạm vi ảnh hưởng và kết quả mong đợi. Tránh câu chung chung như “cluster vẫn hoạt động khi có lỗi”.

Ví dụ giả thuyết tốt:

> Khi xóa một Pod API trong Deployment có ba replica ở staging, Service vẫn có ít nhất hai endpoint Ready, tỷ lệ request thành công không giảm dưới ngưỡng đã định, Pod thay thế trở thành Ready trong vòng 90 giây và không có giao dịch bị ghi trùng.

Một giả thuyết khác:

> Khi một node được drain theo quy trình bảo trì, các Pod bị eviction sẽ được lập lịch lại trên node còn đủ tài nguyên; PDB giữ số replica khả dụng tối thiểu theo thiết kế và SLO không bị vượt ngân sách trong thử nghiệm.

Mỗi giả thuyết cần có:

1. **Sự kiện lỗi:** xóa Pod, drain node, chặn kết nối dependency, tăng latency hoặc mất một miền lỗi.
2. **Phạm vi:** namespace, workload, số replica, node/zone và môi trường bị ảnh hưởng.
3. **Trạng thái ổn định:** các chỉ số phải duy trì hoặc được phép suy giảm trong giới hạn nào.
4. **Thời gian phục hồi:** bao lâu để traffic, replica, queue hoặc dữ liệu trở lại trạng thái bình thường.
5. **Tiêu chí đạt:** SLI/SLO, dữ liệu, endpoint và trạng thái workload phải đạt điều kiện cụ thể.
6. **Tiêu chí dừng:** ngưỡng lỗi hoặc điều kiện khiến thử nghiệm phải dừng ngay.

## Thiết lập điều kiện an toàn trước khi tiêm lỗi

Thử nghiệm lỗi có thể làm gián đoạn dịch vụ thật nếu phạm vi không được giới hạn. Trước khi bắt đầu, xác minh:

- Đang làm việc đúng cluster, namespace và workload; xác nhận context của `kubectl`.
- Dữ liệu thử nghiệm có thể khôi phục hoặc không chứa dữ liệu khách hàng quan trọng ngoài phạm vi cho phép.
- Có đủ replica và node dự phòng để chịu lỗi được mô phỏng.
- Các dependency, quota, capacity và autoscaler không ở trạng thái suy giảm trước thử nghiệm.
- Có dashboard, log, tracing và người theo dõi sự kiện trong suốt thời gian chạy.
- Có quyền dừng thử nghiệm, xóa cấu hình fault injection và khôi phục tài nguyên ngay lập tức.
- Các nhóm liên quan biết lịch thử nghiệm và phạm vi ảnh hưởng; thử nghiệm production cần quy trình phê duyệt vận hành phù hợp.

Nên bắt đầu ở dev hoặc staging có cấu hình gần production, sau đó mới thử ở production với phạm vi rất nhỏ nếu có lý do rõ ràng. Không chạy thử nghiệm đồng thời với rollout lớn, backup, migration hoặc sự kiện tải cao nếu các yếu tố đó làm khó phân biệt nguyên nhân.

### Chọn blast radius

Blast radius là phạm vi tài nguyên và người dùng có thể bị ảnh hưởng. Có thể giới hạn theo thứ tự:

1. Một Pod cụ thể trong namespace thử nghiệm.
2. Một replica trong một Deployment.
3. Một workload trong một node pool.
4. Một node trong cluster staging.
5. Một zone hoặc một nhóm dependency mô phỏng.
6. Một nhóm người dùng hoặc tỷ lệ traffic nhỏ trong production.

Không nên bắt đầu bằng việc làm mất cả zone hoặc ngắt mạng toàn cluster. Phạm vi phải đủ nhỏ để kiểm soát nhưng vẫn đủ đại diện cho giả thuyết. Nếu muốn kiểm chứng khả năng chịu lỗi zone, cần môi trường và kế hoạch riêng để không vô tình ảnh hưởng các workload ngoài mục tiêu.

## Thử nghiệm mất một Pod

Đây là thử nghiệm đơn giản để xác minh Deployment, ReplicaSet, readiness và Service phối hợp đúng.

### Điều kiện trước thử nghiệm

- Deployment có ít nhất ba replica hoặc số replica đủ để duy trì tải trong lúc một Pod bị mất.
- Các Pod đang Ready và Service có endpoint tương ứng.
- Ứng dụng không giữ trạng thái quan trọng chỉ trong bộ nhớ của một Pod.
- Có probe và metrics để xác định thời gian mất endpoint, thời gian Pod mới sẵn sàng và lỗi request.

### Ví dụ kiểm tra trong staging

```bash
# Xác nhận context và namespace
kubectl config current-context
kubectl get deploy orders-api -n staging

# Kiểm tra số Pod và node đang chạy
kubectl get pods -n staging -l app=orders-api -o wide

# Kiểm tra endpoint của Service trước thử nghiệm
kubectl get endpointslice -n staging -l kubernetes.io/service-name=orders-api

# Chọn đúng một Pod thuộc workload thử nghiệm rồi xóa Pod đó
kubectl delete pod <pod-name> -n staging

# Quan sát Pod thay thế và trạng thái rollout
kubectl get pods -n staging -l app=orders-api -w
kubectl rollout status deployment/orders-api -n staging
```

Lệnh `kubectl delete pod` chỉ tác động đến Pod được chỉ định. ReplicaSet của Deployment sẽ tạo Pod thay thế để đạt số replica mong muốn. Đây là thử nghiệm trên staging; không thay `<pod-name>` bằng Pod production nếu chưa có kế hoạch được duyệt.

### Tiêu chí đánh giá

- Số endpoint Ready có giảm trong thời gian chuyển tiếp không?
- Tỷ lệ request thành công và p95/p99 latency có nằm trong ngưỡng đặt trước không?
- Pod mới có được lập lịch và trở thành Ready trong thời gian kỳ vọng không?
- Request đang xử lý có bị mất hoặc xử lý lặp không?
- Có lỗi image pull, volume mount, scheduling hoặc readiness khiến Pod thay thế không hoạt động không?

Nếu Pod mới chạy nhưng không Ready, không nên chỉ kết luận ReplicaSet đã phục hồi thành công. Tính sẵn sàng cần được đánh giá từ endpoint và request thực tế.

## Thử nghiệm bảo trì node và PodDisruptionBudget

Node drain mô phỏng việc đưa một node ra khỏi phục vụ theo quy trình bảo trì. `kubectl drain` đánh dấu node không nhận Pod mới và sử dụng cơ chế eviction để loại các Pod có thể bị eviction khỏi node. Workload controller sau đó tạo Pod thay thế; scheduler chọn node khác nếu còn node đáp ứng đủ điều kiện. PodDisruptionBudget (PDB) giới hạn số Pod có thể bị gián đoạn tự nguyện trong một khoảng thời gian.

Ví dụ PDB giữ tối thiểu hai Pod khả dụng cho một ứng dụng ba replica:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: staging
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

PDB áp dụng cho Pod khớp selector trong namespace. Nó bảo vệ các thao tác eviction tự nguyện đi qua Eviction API, chẳng hạn `kubectl drain`. PDB không ngăn mọi hình thức xóa Pod, không bảo vệ trước lỗi node đột ngột và không tự tạo thêm capacity. Nếu cluster không có node phù hợp để chạy Pod thay thế, drain có thể bị chặn hoặc workload giảm số replica khả dụng lâu hơn dự kiến.

Trong staging, có thể thực hiện drain một node đã xác định:

```bash
# Xem Pod trên node trước khi drain
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Kiểm tra ngân sách gián đoạn trước khi drain
kubectl get pdb -n staging
kubectl describe pdb orders-api-pdb -n staging

# Drain node; lệnh có thể chờ nếu PDB không cho phép eviction
kubectl drain <node-name> --ignore-daemonsets

# Sau khi kiểm thử xong và node đã sẵn sàng nhận workload
kubectl uncordon <node-name>
```

Không thêm tùy chọn bỏ qua eviction hoặc ép xóa Pod để vượt PDB trong một thử nghiệm đang kiểm chứng PDB; làm vậy sẽ vô hiệu hóa chính cơ chế cần đánh giá. Cần xử lý riêng các Pod có local storage, DaemonSet và workload không thể eviction theo mặc định. Node chỉ nên được uncordon khi nguyên nhân bảo trì đã được xử lý.

### PDB có giới hạn gì?

- PDB không bảo vệ trước node crash, mất điện hoặc network partition (involuntary disruption).
- PDB không bảo đảm Pod thay thế được lập lịch; cluster vẫn cần đủ tài nguyên và topology phù hợp.
- PDB không thay thế replica, anti-affinity, topology spread hoặc health checks.
- PDB không bảo đảm ứng dụng có dữ liệu nhất quán hoặc database primary còn hoạt động.
- PDB giới hạn eviction tự nguyện, không phải bộ điều khiển tự động khôi phục workload.

Thử nghiệm drain cần đo thời gian eviction, số replica Ready, khả năng lập lịch lại, mức suy giảm SLI và trạng thái PDB. Nếu drain bị chặn, hãy xác định đó là hành vi bảo vệ mong đợi hay do cấu hình PDB quá chặt.

## Thử nghiệm mất node hoặc miền lỗi

Node failure khác node drain. Drain là gián đoạn có kế hoạch thông qua API; node failure là sự kiện không chủ động, có thể khiến kubelet không gửi được trạng thái hoặc không dừng tiến trình theo quy trình bình thường.

Một thử nghiệm node failure cần xác minh:

- Node chuyển sang `NotReady` hoặc `Unknown` theo quan sát của control plane.
- Pod trên node được xử lý theo node lifecycle và toleration.
- Workload controller tạo Pod thay thế khi phù hợp.
- Scheduler chọn node khác có đủ tài nguyên, label, volume topology và các ràng buộc affinity.
- Service loại endpoint không còn sẵn sàng và đưa endpoint mới vào khi Pod Ready.
- Ứng dụng không tạo hai writer hoặc làm hỏng dữ liệu khi node cũ vẫn còn chạy nhưng mất liên lạc với control plane.

Không nên giả lập mất node production bằng cách tắt máy hoặc chặn mạng tùy tiện. Dùng môi trường riêng và công cụ fault injection được phê duyệt để mô phỏng lỗi node/network; trước đó xác minh fencing, storage behavior và khả năng cô lập node cũ. Với workload stateful, cần kiểm tra cả tính nhất quán dữ liệu, không chỉ thời gian Pod mới xuất hiện.

Để kiểm chứng khả năng chịu lỗi zone, workload cần được phân bố qua nhiều zone bằng topology spread hoặc pod anti-affinity, còn storage và dependency cũng phải có khả năng phục hồi tương ứng. Nếu tất cả replica hoặc database volume đều nằm trong cùng zone, việc có nhiều Pod không giúp chịu lỗi zone.

## Thử nghiệm dependency chậm hoặc không truy cập được

Một dịch vụ có thể còn chạy nhưng phụ thuộc bên ngoài gặp timeout, lỗi DNS hoặc failover. Thử nghiệm này xác minh ứng dụng có cô lập lỗi và phục hồi kết nối thay vì tạo restart cascade.

Các dạng lỗi có thể mô phỏng trong môi trường thử nghiệm:

- Tăng độ trễ database hoặc API ngoài thêm một khoảng xác định.
- Tạo tỷ lệ lỗi 5xx hoặc từ chối kết nối có kiểm soát.
- Tạm thời chặn kết nối từ một nhóm Pod đến dependency qua proxy thử nghiệm.
- Làm chậm DNS hoặc trả lời lỗi trong một namespace kiểm thử.
- Làm broker ngừng nhận message hoặc trì hoãn acknowledgment.

Quan sát timeout, retry, exponential backoff, jitter, circuit breaker, connection pool, queue depth và tỷ lệ request lỗi. Liveness probe không nên thất bại chỉ vì dependency tạm thời không truy cập được; readiness có thể thay đổi theo hợp đồng phục vụ của ứng dụng, nhưng cần tránh loại tất cả replica nếu ứng dụng vẫn có thể phục vụ một phần chức năng.

Một thử nghiệm có thể đặt giả thuyết: “Khi database chậm thêm 500 ms trong 60 giây ở staging, API giới hạn số request chờ, không tăng restart count, queue không tăng vượt ngưỡng và SLI phục hồi trong vòng hai phút sau khi bỏ fault.” Các con số phải được chọn từ yêu cầu và baseline của hệ thống thực tế.

## Thử nghiệm mạng và service discovery

Network failure có thể xuất hiện ở nhiều lớp: Pod-to-Pod, Pod-to-Service, node-to-node, DNS, egress đến managed service hoặc đường vào qua Ingress/Gateway. Một thử nghiệm cần chọn đúng lớp thay vì chặn mạng toàn cluster.

Ví dụ các câu hỏi cần kiểm chứng:

- Nếu một Pod không thể gọi một Pod peer, ứng dụng có timeout và tiếp tục hoạt động với replica còn lại không?
- Nếu CoreDNS tạm không trả lời, client có cache kết quả hợp lý và phục hồi sau khi DNS hoạt động lại không?
- Nếu một endpoint bị lỗi, Service dataplane có ngừng gửi kết nối mới đến endpoint đó sau khi readiness thay đổi không?
- Nếu đường egress đến database bị gián đoạn, ứng dụng có xử lý transaction chưa rõ kết quả an toàn không?
- Nếu Ingress/Gateway hoặc load balancer không sẵn sàng, có điểm vào dự phòng và cảnh báo phù hợp không?

Có thể dùng proxy lỗi hoặc công cụ chaos chuyên dụng để thêm latency, packet loss hoặc connection reset trong phạm vi namespace/Pod được chọn. NetworkPolicy dùng để kiểm soát lưu lượng; thay đổi policy có thể kiểm tra khả năng phân vùng và phát hiện cấu hình, nhưng không phải công cụ tạo mọi dạng latency/loss. Cần ghi rõ rule được thêm và xóa sau thử nghiệm.

## Thử nghiệm storage và tính toàn vẹn dữ liệu

Storage failure có thể biểu hiện thành mount chậm, I/O timeout, volume detach/attach lỗi, filesystem read-only hoặc backend không truy cập được. Các thử nghiệm này có rủi ro cao hơn xóa Pod vì có thể ảnh hưởng trực tiếp dữ liệu.

Nên bắt đầu với volume dùng dữ liệu giả lập và có snapshot/backup đã xác minh. Có thể mô phỏng latency hoặc lỗi I/O ở lớp test proxy/driver nếu công cụ hỗ trợ, hoặc thử quy trình restore trên volume mới. Không cố tình detach volume production hoặc làm hỏng filesystem để kiểm tra phản ứng.

Đánh giá:

- Pod có bị `Pending` do volume topology hoặc attach conflict không?
- Kubelet/CSI báo lỗi gì và có retry an toàn không?
- Ứng dụng có dừng ghi khi storage không bảo đảm kết quả commit không?
- Sau khi storage phục hồi, dữ liệu có đọc được và invariant nghiệp vụ còn đúng không?
- Thời gian restore và kiểm tra dữ liệu có đạt RTO/RPO không?

Một Pod chuyển sang `Running` sau khi volume mount thành công không chứng minh dữ liệu đúng. Cần kiểm tra checksum, transaction log, số bản ghi hoặc kiểm tra nghiệp vụ phù hợp với ứng dụng.

## Ma trận thử nghiệm tham khảo

| Lớp lỗi | Fault injection | Kết quả cần quan sát | Câu hỏi về SLO |
|---|---|---|---|
| Pod | Xóa một Pod trong Deployment | ReplicaSet tạo Pod mới, EndpointSlice cập nhật, traffic tiếp tục | Request success và latency có nằm trong ngưỡng? |
| Container | Kết thúc tiến trình trong một container thử nghiệm | Kubelet restart container theo restartPolicy | Thời gian phục hồi và lỗi request là bao lâu? |
| Node | Drain một node | Eviction theo PDB, Pod được lập lịch lại | Có đủ capacity và số replica Ready không? |
| Node failure | Mô phỏng node mất liên lạc | Node condition, Pod replacement, fencing | Có split-brain hoặc stale writer không? |
| Zone | Mô phỏng mất một failure domain | Replica và dependency còn lại phục vụ | SLO có giữ được khi mất một zone không? |
| Dependency | Tăng latency hoặc trả lỗi database/API | Timeout, retry, circuit breaker, readiness | Có restart cascade hoặc retry storm không? |
| Network/DNS | Packet loss, reset hoặc DNS failure có phạm vi | Kết nối mới, cache DNS và phục hồi | Thời gian gián đoạn có trong ngân sách lỗi không? |
| Storage | I/O latency hoặc restore volume thử nghiệm | Attach/mount, retry và integrity check | RPO/RTO có đạt và dữ liệu còn nhất quán không? |
| Capacity | Giảm tài nguyên node hoặc tăng tải có giới hạn | Pending Pod, HPA, scheduling và queue | Hệ thống có suy giảm có kiểm soát không? |

Không cần chạy mọi thử nghiệm cùng lúc. Chọn thử nghiệm theo rủi ro lớn nhất và giả thuyết cần kiểm chứng; sau mỗi lần thử, khôi phục trạng thái và phân tích kết quả trước khi mở rộng blast radius.

## Đo lường kết quả trong suốt thử nghiệm

Kết hợp số liệu từ ứng dụng, Kubernetes và dependency. Chỉ xem `kubectl get pods` không đủ để đánh giá tính sẵn sàng từ góc nhìn người dùng.

### Chỉ số ứng dụng

- Request rate và throughput theo chức năng.
- Tỷ lệ request thành công, lỗi 5xx, timeout và lỗi nghiệp vụ.
- p50, p95 và p99 latency.
- Số giao dịch bị từ chối, xử lý trùng hoặc không thể đối soát.
- Queue depth, consumer lag và thời gian xử lý message.

### Chỉ số Kubernetes

- Desired, updated, available và ready replicas của Deployment.
- Pod condition, container restart count và lý do restart.
- EndpointSlice và số endpoint Ready.
- Node condition, allocatable capacity, CPU/memory pressure.
- Pod Pending, scheduling events, volume attach/mount events.
- HPA desired/current replicas và trạng thái scale.
- PDB disruptionsAllowed và các eviction bị chặn.

### Chỉ số dependency và hạ tầng

- Database connection count, query latency, error rate, replication lag.
- DNS latency và tỷ lệ truy vấn lỗi.
- Network packet loss, connection reset, retransmission và latency.
- Storage IOPS, throughput, I/O latency, attach/detach và lỗi filesystem.
- Load balancer target health và gateway route status.

Nên dùng metrics và traces có timestamp đồng bộ để đối chiếu thời điểm fault được kích hoạt, thời điểm lỗi đầu tiên, thời điểm controller phản ứng và thời điểm dịch vụ phục hồi. Ghi lại cả lỗi ngắn bị dashboard trung bình hóa che khuất.

## Tiêu chí dừng và khôi phục thử nghiệm

Mỗi thử nghiệm phải định nghĩa điều kiện dừng trước khi tạo lỗi. Ví dụ:

- Tỷ lệ request lỗi vượt ngưỡng an toàn trong một khoảng liên tục.
- SLI bắt đầu tiêu thụ error budget nhanh hơn mức được phép.
- Số replica Ready xuống dưới mức tối thiểu.
- Database, queue hoặc dependency ngoài phạm vi bắt đầu suy giảm.
- Có dấu hiệu mất dữ liệu, giao dịch trùng hoặc sai lệch tính toàn vẹn.
- Fault injection vượt phạm vi đã chọn hoặc không thể tự động dừng.
- Không thể quan sát được trạng thái hệ thống hoặc liên lạc với người chịu trách nhiệm thử nghiệm.

Quy trình khôi phục nên có thứ tự rõ ràng:

1. Dừng fault injection hoặc gỡ cấu hình gây lỗi.
2. Khôi phục network rule, node scheduling hoặc dependency về trạng thái bình thường.
3. Xác minh Pod, Service endpoint, volume và dependency đã phục hồi.
4. Kiểm tra dữ liệu và giao dịch có nhất quán không.
5. Theo dõi SLI đến khi trở lại baseline; không kết thúc chỉ vì Pod đã `Running`.
6. Ghi nhận thời điểm dừng, nguyên nhân, hành động khôi phục và tác động thực tế.

Nếu fault injection không thể dừng hoặc trạng thái cluster không rõ, ưu tiên khôi phục an toàn và kích hoạt quy trình incident của môi trường. Không tiếp tục mở rộng thử nghiệm để “xem chuyện gì xảy ra”.

## Ví dụ kế hoạch thử nghiệm: mất một Pod API

Một kế hoạch ngắn có thể được ghi lại như sau:

| Mục | Giá trị minh họa |
|---|---|
| Môi trường | `staging` |
| Workload | Deployment `orders-api`, 3 replica |
| Fault | Xóa một Pod được chọn |
| Giả thuyết | Service tiếp tục có ít nhất 2 endpoint Ready; request success không dưới 99%; Pod mới Ready trong 90 giây |
| Baseline | 10 phút request rate, error rate và p95 latency trước thử nghiệm |
| Theo dõi | Dashboard ứng dụng, EndpointSlice, Deployment status, Pod events và logs |
| Điều kiện dừng | Error rate trên 5% trong 1 phút hoặc endpoint Ready dưới 1 |
| Khôi phục | Không cần sửa thủ công nếu ReplicaSet tạo Pod thay thế; kiểm tra Pod mới Ready và SLI về baseline |
| Bằng chứng | Timeline fault, số endpoint, request errors, thời gian Ready và kết luận |

Các ngưỡng 99%, 90 giây và 5% chỉ là ví dụ để minh họa cách viết giả thuyết; cần thay bằng SLO, baseline và ngưỡng an toàn của hệ thống thật. Nếu không có đủ ba replica hoặc node dự phòng, không áp dụng nguyên xi kế hoạch này.

## Game day và diễn tập liên nhóm

Game day là buổi diễn tập có kế hoạch, trong đó các nhóm vận hành và phát triển cùng quan sát một hoặc nhiều kịch bản lỗi. Mục tiêu không chỉ là kiểm tra controller có tạo Pod mới hay không, mà còn xác minh con người có phát hiện, chẩn đoán, phối hợp và phục hồi được dịch vụ.

Một game day hiệu quả cần:

- Kịch bản và giả thuyết được công bố cho người tham gia.
- Người điều phối chịu trách nhiệm kích hoạt/dừng thử nghiệm.
- Người quan sát theo dõi SLI, metrics, logs, events và timeline.
- Runbook ghi rõ thao tác, điều kiện dừng, rollback và người liên hệ.
- Phạm vi tác động và dữ liệu thử nghiệm được xác định trước.
- Debrief sau thử nghiệm để phân biệt lỗi kỹ thuật, thiếu quan sát và thiếu quy trình.

Có thể bắt đầu bằng một kịch bản đơn giản như Pod bị xóa, rồi chuyển sang dependency timeout hoặc node drain. Không nên kết hợp nhiều lỗi mới trong một lần đầu tiên vì sẽ khó xác định nguyên nhân của kết quả.

## Phân tích kết quả và chuyển thành cải tiến

Kết quả thử nghiệm không chỉ là PASS hoặc FAIL. Cần ghi lại:

1. **Giả thuyết:** điều gì được kỳ vọng trước khi thử.
2. **Fault thực tế:** thời điểm, phạm vi và thời lượng lỗi.
3. **Tác động:** SLI, latency, error rate, số replica Ready, queue và dữ liệu.
4. **Phản ứng của hệ thống:** scheduler, controller, kubelet, autoscaler, Service và ứng dụng đã làm gì.
5. **Thời gian phát hiện và phục hồi:** so sánh với RTO/SLO đã đặt.
6. **Khoảng trống:** thiếu capacity, thiếu anti-affinity, readiness sai, retry storm, cảnh báo trễ hoặc runbook không rõ.
7. **Hành động tiếp theo:** thay đổi cấu hình, bổ sung test, dashboard, cảnh báo hoặc quy trình.

Nếu thử nghiệm thất bại, không nên lập tức tăng số replica. Hãy tìm đúng nguyên nhân: Pod mới không được lập lịch vì thiếu CPU, volume chỉ ở một zone, PDB chặn drain, readiness phụ thuộc quá rộng, database hết connection hay Ingress không cập nhật endpoint. Mỗi nguyên nhân cần biện pháp tương ứng.

Sau khi sửa, chạy lại cùng kịch bản để xác minh cải tiến. Có thể thêm thử nghiệm vào quy trình release hoặc game day định kỳ để tránh hồi quy. Lưu lại phiên bản manifest, cluster configuration, công cụ fault injection và dashboard đã dùng để kết quả có thể tái lập.

## Những hiểu lầm thường gặp

- **Pod mới được tạo nghĩa là dịch vụ đã phục hồi:** Pod có thể chưa Ready, chưa có endpoint hoặc ứng dụng chưa xử lý request được.
- **PDB bảo vệ trước mọi sự cố:** PDB chủ yếu giới hạn voluntary eviction qua Eviction API, không chặn node crash hay mọi thao tác xóa.
- **Nhiều replica đồng nghĩa chịu lỗi zone:** replica có thể cùng nằm trong một zone hoặc cùng phụ thuộc một database đơn vùng.
- **HPA tự giải quyết mọi thiếu capacity:** HPA tăng số Pod nhưng node có thể không đủ tài nguyên và dependency có thể quá tải.
- **Thử nghiệm không có lỗi nghĩa là SLO được bảo đảm:** thử nghiệm chỉ bao phủ các tình huống và điều kiện đã kiểm tra.
- **Chaos engineering là phá hoại ngẫu nhiên:** thử nghiệm có ích cần giả thuyết, blast radius, đo lường và điều kiện dừng.
- **Chỉ cần kiểm tra trạng thái Kubernetes:** tính sẵn sàng phải được đo từ request và kết quả nghiệp vụ, không chỉ từ trạng thái control plane.
- **Khôi phục Pod đồng nghĩa khôi phục dữ liệu:** dữ liệu có thể bị mất, trùng hoặc không nhất quán dù workload đã Running.

## Quy trình chuẩn để kiểm chứng mục tiêu sẵn sàng

1. Xác định chức năng quan trọng và SLI/SLO tương ứng.
2. Đo baseline và xác nhận hệ thống đang ổn định.
3. Viết giả thuyết cụ thể với phạm vi, thời gian và tiêu chí đạt.
4. Chọn một loại lỗi và blast radius nhỏ nhất đủ kiểm chứng.
5. Xác minh capacity, dữ liệu, quyền thao tác, dashboard và phương án dừng.
6. Kích hoạt fault injection và ghi timestamp.
7. Quan sát request, endpoint, replica, node, dependency và dữ liệu.
8. Dừng lỗi theo điều kiện đã định hoặc khi xuất hiện dấu hiệu nguy hiểm.
9. Khôi phục môi trường và xác minh SLI trở lại baseline.
10. Đối chiếu kết quả với giả thuyết, tạo hành động cải tiến và chạy lại sau khi sửa.

Thử nghiệm lỗi có kiểm soát biến tuyên bố “hệ thống có tính sẵn sàng cao” thành bằng chứng có thể đo và lặp lại. Khi kiểm tra từ Pod, node, network, dependency đến storage, đội ngũ hiểu rõ giới hạn phục hồi thực tế, phát hiện các điểm lỗi chung và cải thiện thiết kế trước khi sự cố xảy ra với người dùng. Giá trị của thử nghiệm nằm ở giả thuyết rõ, phạm vi an toàn, số liệu tin cậy và hành động cụ thể sau mỗi lần diễn tập.
