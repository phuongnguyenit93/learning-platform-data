# Tính nhu cầu tài nguyên khi phiên bản cũ và mới cùng tồn tại

**Chương: Năng lực và chi phí**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Nội dung đặt việc tính capacity trong bối cảnh so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Khi triển khai trên Kubernetes hoặc cloud, phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian để giữ availability, kiểm tra Candidate hoặc cho phép rollback nhanh. Trong khoảng đó, hệ thống có thể cần nhiều CPU, memory, node, IP, connection, cache, storage và quota hơn trạng thái steady state.

Không nên tính tài nguyên chỉ bằng số replica mong muốn sau khi deploy. Phải tính **đỉnh tài nguyên đồng thời** trong từng giai đoạn: Pod mới khởi động, Pod cũ còn terminating, Candidate warm-up, traffic được chuyển dần, background worker chạy song song và rollback reserve được giữ sẵn. Chi phí cũng phụ thuộc thời gian overlap, loại tài nguyên tính phí và số node thực sự phải bổ sung.

Mục tiêu của bài là xây dựng mô hình sizing có thể giải thích và kiểm chứng: dự báo tải, đo throughput an toàn trên mỗi replica, tính số replica của từng version, cộng phần overhead và headroom, kiểm tra khả năng placement/quota, rồi ước tính chi phí của cả rollout window.

## 1. Vì sao phải tính capacity cho thời gian overlap?

Trong trạng thái bình thường, một service có thể chạy 10 Pod để đáp ứng tải. Khi phát hành phiên bản mới, hệ thống có thể cần đồng thời:

- Pod Stable đang phục vụ request hiện tại.
- Pod Candidate đang startup, warm cache hoặc chạy smoke test.
- Pod cũ đang drain connection và chờ termination grace period.
- Worker cũ và mới cùng tồn tại trong lúc chuyển consumer ownership.
- Replica bổ sung để giữ availability theo maxSurge và maxUnavailable.
- Node mới được cấp phát để có chỗ schedule Pod.
- Database connection pool, cache namespace hoặc message consumer của cả hai version.
- Hệ thống quan sát, logging và tracing nhận thêm telemetry trong rollout.

Nếu cluster chỉ đủ tài nguyên cho steady state, rollout có thể bị Pending, HPA/Cluster Autoscaler scale chậm, Pod bị CPU throttling/OOM hoặc Candidate không đủ capacity khi nhận traffic. Trong Blue-Green, môi trường cũ có thể phải giữ nguyên năng lực để nhận lại 100% traffic khi rollback. Trong Canary, pool Stable phải có phương án hấp thụ traffic Candidate nếu cần rút Canary nhanh.

Do đó, capacity planning phải trả lời hai câu hỏi riêng:

1. Tài nguyên tối đa cần có trong lúc chuyển đổi là bao nhiêu?
2. Tài nguyên đó phải được giữ trong bao lâu và có thể giải phóng ở thời điểm nào?

## 2. Thu thập đầu vào trước khi sizing

Không bắt đầu từ số Pod hiện tại rồi nhân đôi một cách máy móc. Thu thập đầu vào theo workload, release và hạ tầng.

| Nhóm | Dữ liệu cần có | Vì sao cần |
|---|---|---|
| Traffic | Peak RPS, concurrency, request mix, burst, seasonality | Xác định tải thực tế cần phục vụ |
| Workload | CPU/request, memory working set, payload, I/O, job rate | Ước lượng tài nguyên theo công việc |
| Pod benchmark | Throughput an toàn/Pod tại SLO, startup time, warm-up time | Tính số replica cho từng version |
| Kubernetes | Requests/limits, desired replicas, HPA min/max, maxSurge/maxUnavailable | Tính Pod và scheduling demand |
| Node pool | Allocatable CPU/memory, pod capacity, taints, zones, spare capacity | Xác định có thể schedule hay cần node mới |
| Dependencies | DB connection, cache, broker, external API, storage IOPS | Tránh chỉ đủ compute nhưng thiếu dependency |
| Rollout | Traffic weights, wave duration, drain/termination time, rollback window | Tính thời gian overlap |
| Policy | SLO, headroom, quota, PDB, topology spread | Đặt điều kiện an toàn và giới hạn |
| Cost | Node-hour, storage, network egress, LB, logging, license | Ước tính chi phí tăng thêm |

Dữ liệu cần đại diện cho giờ cao điểm và workload phức tạp. Không lấy CPU trung bình của ngày yên tĩnh để sizing một release diễn ra trong giờ peak. Với job theo lịch, phải tính thời điểm rollout có thể trùng batch, backup, ETL hoặc campaign.

## 3. Dự báo tải và xác định tải thiết kế

Gọi:

- **λ_peak**: peak request rate dự báo trong rollout window.
- **g**: tỷ lệ tăng trưởng tải dự kiến trong kỳ sizing.
- **b**: hệ số burst nếu chưa được phản ánh trong peak đã đo.
- **q_safe**: throughput an toàn của một Pod trong khi vẫn đạt SLO.

Một cách tính tải thiết kế:

~~~text
λ_design = λ_peak × (1 + g) × b
~~~

Chỉ áp dụng hệ số burst khi dữ liệu peak hiện tại chưa bao gồm burst cần bảo vệ. Tránh cộng nhiều hệ số an toàn trùng nhau khiến capacity bị phóng đại mà không có căn cứ.

Nếu workload có nhiều loại request, tách theo route hoặc class. Ví dụ request đọc catalog có thể rẻ hơn checkout hoặc export. Có thể quy đổi thành weighted request unit nếu đã benchmark được chi phí tương đối; nếu chưa, sizing từng pool theo workload class an toàn hơn.

Với background worker, dùng job rate, thời gian xử lý/job và concurrency thay cho RPS. Ví dụ nếu một worker xử lý an toàn 20 job/giây và tải đỉnh là 150 job/giây, cần ít nhất 8 worker trước khi cộng min replicas và headroom.

## 4. Đo throughput an toàn trên mỗi Pod

q_safe không phải throughput tối đa khi CPU chạm 100%. Đây là throughput mà Pod có thể duy trì trong điều kiện kiểm thử tương đương production mà vẫn đạt latency, error rate và resource guardrail.

Quy trình benchmark:

1. Dùng cùng image, request/limit, runtime setting và dependency tương tự production.
2. Tạo traffic mix gần với thực tế.
3. Tăng tải từng bước và giữ mỗi bước đủ lâu để ổn định.
4. Đo p95/p99 latency, error rate, CPU throttling, memory working set, GC và connection pool.
5. Xác định điểm đầu tiên vi phạm SLO hoặc guardrail.
6. Chọn operating point thấp hơn điểm bão hòa làm throughput an toàn.
7. Lặp lại với cache nóng/lạnh, payload lớn và dependency chậm nếu đó là tình huống có thật.

Ví dụ một Pod đạt 150 RPS ở p95 dưới 250 ms, nhưng ở 180 RPS p95 vượt 500 ms và CPU throttling tăng. Nếu service cần p95 dưới 300 ms, không dùng 180 RPS làm capacity. Có thể chọn 120 RPS làm q_safe để có khoảng dự phòng.

Cần benchmark Stable và Candidate riêng. Code mới có thể tăng CPU/request, memory footprint hoặc số downstream call. Không giả định hai version có cùng capacity chỉ vì cùng số replica.

## 5. Công thức tính replica và tài nguyên

Với một pool có tải λ_pool và throughput an toàn q_safe:

~~~text
N_capacity = ceil(λ_pool / q_safe)

N_required = max(N_min, N_capacity)

If N_required <= N_max:
    N_planned = N_required
Else:
    capacity_plan = INFEASIBLE
~~~

Nếu N_required lớn hơn N_max, cấu hình autoscaling không thể đáp ứng tải thiết kế; cần điều chỉnh max replicas, capacity per Pod, node quota hoặc tải.

Tài nguyên yêu cầu của pool:

~~~text
CPU_request_total = N_planned × CPU_request_per_pod
Memory_request_total = N_planned × Memory_request_per_pod
Ephemeral_request_total = N_planned × Ephemeral_request_per_pod
~~~

Tính riêng requests và limits. Scheduler dùng requests để quyết định placement; limits giới hạn mức sử dụng runtime. Tổng request của Pod không phải dự báo chính xác usage thực tế, nhưng là cơ sở quan trọng để kiểm tra khả năng schedule. Với CPU limit thấp, Pod có thể bị throttling dù node còn CPU. Với memory limit thấp, Pod có thể bị OOMKilled.

Nếu có sidecar, init container, agent hoặc ephemeral storage, cộng chúng theo semantics tính tài nguyên của Kubernetes. Init container có thể ảnh hưởng scheduling request khác với container chạy thường; cần dùng công thức Kubernetes tương ứng khi tính chính xác Pod request.

## 6. Tính số replica đồng thời theo chiến lược

Gọi N là số replica cần để một version phục vụ toàn bộ tải thiết kế.

| Chiến lược | Mô hình overlap điển hình | Peak replica ước tính |
|---|---|---:|
| Recreate | Dừng pool cũ rồi mới tạo pool mới | Gần N_new; hai pool không phục vụ song song |
| Rolling Update | Pod mới tăng dần trong khi Pod cũ giảm dần | Tối đa khoảng N + maxSurge theo cấu hình |
| Blue-Green | Giữ hai pool đủ năng lực để chuyển traffic qua lại | Gần N_blue + N_green, thường khoảng 2N |
| Canary | Stable và Candidate cùng nhận traffic theo tỷ lệ | N_stable + N_candidate, cộng rollback reserve nếu giữ Stable đủ tải |

Đây là mô hình khái quát. Số Pod thực tế còn phụ thuộc HPA, min/max replicas, Pod startup, termination grace period, node placement, traffic routing và worker behavior.

Không lấy tỷ lệ traffic làm tỷ lệ tài nguyên một cách trực tiếp. Canary nhận 10% traffic không có nghĩa Candidate chỉ cần 10% tài nguyên: vẫn có min replicas, sidecar, cache, connection pool, startup overhead và khả năng burst. Đồng thời Stable có thể cần giữ capacity đủ nhận lại 100% traffic nếu rollback yêu cầu chuyển ngay.

## 7. Recreate: ít overlap compute nhưng có downtime

Recreate thường dừng Pod cũ trước khi tạo Pod mới. Nếu không chạy pool dự phòng ở nơi khác, peak application replica có thể gần bằng N_new, thấp hơn Rolling Update hoặc Blue-Green.

Tuy nhiên, cần tính:

- Pod cũ đang terminating và chưa giải phóng CPU/memory.
- Node có thể vẫn giữ image/cache hoặc volume attachment.
- Pod mới cần capacity startup và warm-up.
- Có thể cần capacity dự phòng ở region/cluster khác để giữ availability.
- Worker đang xử lý job phải drain/checkpoint trước khi dừng.
- Nếu rollback, phải tạo lại pool cũ và chờ startup.

Recreate phù hợp khi downtime được chấp nhận hoặc workload có cơ chế failover khác. Đừng chọn Recreate chỉ vì nó có peak replica thấp nếu downtime gây thiệt hại nghiệp vụ lớn hơn chi phí capacity.

## 8. Rolling Update: tính maxSurge và maxUnavailable

Rolling Update thay Pod cũ bằng Pod mới theo từng bước. Với Deployment Kubernetes:

- maxSurge là số Pod tối đa được tạo vượt desired replicas trong rollout.
- maxUnavailable là số Pod tối đa có thể unavailable trong rollout.
- Giá trị phần trăm của maxSurge được làm tròn lên.
- Giá trị phần trăm của maxUnavailable được làm tròn xuống.
- Không đặt đồng thời maxSurge và maxUnavailable bằng 0; ít nhất một trong hai phải cho phép rollout tiến triển.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 30%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          resources:
            requests:
              cpu: 600m
              memory: 1536Mi
            limits:
              cpu: "1"
              memory: 2Gi
~~~

Với 10 replica và maxSurge 30%, controller có thể tạo tối đa 3 Pod vượt desired count, tức khoảng 13 Pod trong giai đoạn surge. maxUnavailable: 0 yêu cầu giữ đủ số Pod available theo mục tiêu rollout, nhưng vẫn cần capacity để schedule Pod surge.

Pod cũ ở trạng thái Terminating có thể còn giữ tài nguyên trong thời gian grace period. Vì vậy, số Pod đang tồn tại trong một khoảng ngắn có thể cao hơn phép tính đơn giản N + maxSurge. Hãy kiểm tra termination duration và node usage trong thử nghiệm rollout thực tế.

### 8.1. Đánh đổi giữa surge và unavailable

- Surge cao hơn: rollout có thể nhanh hơn, nhưng cần thêm CPU/memory/node/IP/quota.
- Unavailable cao hơn: giảm nhu cầu peak compute, nhưng giảm capacity phục vụ trong rollout.
- Surge bằng 0: hạn chế số Pod bổ sung, nhưng thay thế thường cần Pod cũ giảm trước.
- Unavailable bằng 0: ưu tiên capacity phục vụ, nhưng đòi hỏi chỗ schedule cho Pod mới.

PodDisruptionBudget (PDB) điều khiển voluntary disruption trong các tình huống phù hợp; không thay thế maxUnavailable của Deployment và không tạo thêm capacity. Cần hiểu rõ controller nào đang điều phối disruption.

## 9. Blue-Green: giữ hai môi trường đủ khả năng nhận tải

Blue-Green duy trì pool Blue và Green riêng. Trước khi cutover, Blue phục vụ production còn Green được triển khai và kiểm tra. Sau khi chuyển traffic, Blue thường vẫn được giữ sẵn để rollback.

Nếu cả hai pool đều cần khả năng nhận toàn bộ tải thiết kế:

~~~text
N_blue = ceil(λ_design / q_safe_blue)
N_green = ceil(λ_design / q_safe_green)

N_peak = N_blue + N_green
~~~

Nếu hai version có cùng capacity và cùng số replica N, application compute có thể gần 2N trong thời gian overlap.

Ngoài Pod/VM, cần tính hai lần hoặc phần tăng thêm cho:

- Cache local và cache namespace.
- Connection pool tới database.
- Worker pool hoặc consumer.
- Load balancer target và IP.
- Image pull, startup I/O và telemetry.
- PVC/volume nếu mỗi environment dùng storage riêng.
- License hoặc quota tính theo instance.

Một số thành phần có thể dùng chung như database hoặc object storage, nhưng điều đó không có nghĩa chúng không tăng tải. Green có thể tạo thêm query, connection và cache miss trong lúc smoke test/warm-up.

Nếu Blue bị scale-down trước cutover để tiết kiệm, rollback không còn tức thời. Cần tính thời gian scale-up và khả năng node quota đáp ứng. Mô tả chính xác Blue-Green là “giữ Blue đủ tải” hay “giữ Blue có thể scale lại trong X phút” trong recovery objective.

## 10. Canary: traffic nhỏ không đồng nghĩa resource nhỏ

Canary đưa một phần traffic đến Candidate trong khi Stable tiếp tục phục vụ phần còn lại. Với tỷ lệ Candidate là p:

~~~text
λ_candidate = p × λ_design
λ_stable = (1 - p) × λ_design
~~~

Số replica tối thiểu theo tải:

~~~text
N_candidate = max(N_min_candidate,
                  ceil(λ_candidate / q_safe_candidate))

N_stable = max(N_min_stable,
               ceil(λ_stable / q_safe_stable))
~~~

Nhưng nếu yêu cầu rollback nhanh, Stable có thể cần đủ capacity để nhận toàn bộ λ_design, không chỉ phần 1-p. Khi đó:

~~~text
N_stable_rollback = ceil(λ_design / q_safe_stable)

N_peak_canary = N_stable_rollback + N_candidate
~~~

Hoặc giữ Stable ở mức tải hiện tại và chấp nhận thời gian scale-up đã đo, nếu RTO cho phép. Đây là quyết định capacity/availability cần được ghi rõ trong rollout plan.

Candidate cũng có min replicas để kiểm tra readiness, warm-up và thu thập đủ telemetry. Với traffic thấp, Candidate có thể chạy 2 Pod dù chỉ nhận 1% traffic. Không giảm xuống một Pod nếu yêu cầu HA, topology spread hoặc failure-domain policy cần nhiều hơn.

## 11. Dự trữ capacity cho rollback

Rollback có thể đẩy traffic về Stable trong vài giây, trong khi HPA/Cluster Autoscaler cần thời gian để thêm Pod hoặc node. Nếu Stable chỉ đủ phục vụ 90% tải, chuyển 100% traffic về nó có thể tạo overload ngay lúc incident.

Có ba cách:

1. **Warm reserve:** giữ Stable đủ replica và node capacity để nhận toàn bộ tải.
2. **Fast scale reserve:** giữ node/instance capacity trống và kiểm chứng thời gian scale-up nằm trong RTO.
3. **Degraded rollback mode:** xác định rõ service có thể giảm tính năng hoặc throughput tạm thời nhưng vẫn giữ các luồng quan trọng.

Không cộng headroom hai lần. Nếu q_safe đã được benchmark ở mức utilization mục tiêu có safety margin, không tiếp tục nhân thêm một hệ số utilization mà không giải thích. Headroom còn lại nên dành cho burst, node failure, rollout overlap hoặc dependency uncertainty.

Với Blue-Green, Blue thường là rollback reserve. Với Canary, Stable có thể là rollback reserve. Với Rolling Update, số Pod cũ còn available trong rollout là một phần capacity, nhưng khi rollout đã hoàn tất thì cần chính sách riêng nếu muốn giữ rollback tức thời.

## 12. Tính tài nguyên ngoài CPU và memory

Compute không phải giới hạn duy nhất. Version overlap có thể làm tăng tải ở nhiều lớp:

| Tài nguyên | Cách tính/kiểm tra |
|---|---|
| CPU | Sum Pod requests/usage, throttling và runtime overhead |
| Memory | Working set, cache, heap, sidecar và peak RSS |
| Ephemeral storage | Image unpack, temp file, log buffer và writable layer |
| Pod/IP quota | Pod count, CNI IP, ENI hoặc subnet address capacity |
| Network | Ingress/egress bandwidth, cross-zone traffic, connection tracking |
| Load balancer | Target count, rule/weight, connection và request capacity |
| Database | Connection pool, query rate, lock, IOPS và replication |
| Cache | Memory, key namespace, miss rate và warm-up load |
| Broker | Consumer count, partition assignment, throughput và lag |
| Storage | Volume attachment, IOPS, throughput, snapshot và capacity |
| License | Số instance/agent/worker đồng thời được cấp phép |
| Observability | Log/trace volume, cardinality, retention và ingestion quota |

Một ví dụ thường bị bỏ sót là database connection. Nếu mỗi Pod có pool tối đa 40 connection, 10 Pod Stable cần tối đa 400; khi Rolling Update tăng lên 13 Pod, nhu cầu có thể lên 520. Nếu Blue-Green giữ 20 Pod, giới hạn lý thuyết có thể lên 800. Con số thực tế còn phụ thuộc pool lazy/eager, concurrency và giới hạn phía database; phải đo và đặt pool cap phù hợp.

## 13. Capacity của node và khả năng schedule

Tổng Pod request không tự động chuyển thành node count. Cần tính theo allocatable của node sau khi trừ hệ thống và DaemonSet, đồng thời xét bin packing và ràng buộc placement.

Ví dụ:

~~~text
Node allocatable CPU = 7.2 vCPU
Node allocatable memory = 28 GiB

Pod request:
  CPU = 600m
  Memory = 1.5 GiB

CPU fit per node = floor(7.2 / 0.6) = 12 Pods
Memory fit per node = floor(28 / 1.5) = 18 Pods

CPU là giới hạn chặt hơn => tối đa 12 Pods/node theo phép tính đơn giản.
~~~

Đây mới là upper bound lý thuyết. Thực tế còn có:

- DaemonSet và system workload.
- Pod density/IP limit.
- Taints/tolerations và node selector.
- Node affinity, anti-affinity và topology spread.
- Persistent volume zone binding.
- GPU/accelerator hoặc local SSD.
- PDB và node drain.
- Node fragmentation do Pod request không đồng đều.

Nếu rollout cần thêm 3 Pod nhưng các node hiện tại không còn allocatable phù hợp, scheduler có thể để Pod Pending dù tổng CPU usage trung bình nhìn còn thấp. Capacity planning phải dùng requests/allocatable và placement constraints, không chỉ CPU utilization dashboard.

## 14. HPA và Cluster Autoscaler không thay thế capacity reserve

HPA thay đổi số replica dựa trên metric. Cluster Autoscaler hoặc node autoscaling có thể thêm node khi Pod không schedule được. Cả hai đều có độ trễ:

1. Traffic tăng hoặc Candidate được tạo.
2. Metrics được scrape và HPA tính desired replicas.
3. Deployment tạo Pod.
4. Scheduler tìm node phù hợp.
5. Nếu thiếu node, autoscaler quyết định mở rộng.
6. Cloud provider cấp VM/node.
7. Node join cluster, image được pull, container startup.
8. Readiness đạt và Pod nhận traffic.

Nếu thời gian từ bước 1 đến 8 dài hơn thời gian hệ thống có thể chịu overload, phải giữ reserve capacity sẵn. Đừng dựa vào autoscaling để hấp thụ spike tức thời nếu chưa đo end-to-end scale latency.

Theo dõi desired/current/ready/available replicas, Pending Pod, node provisioning time, image pull time, startup duration và time-to-first-request. Candidate mới có thể tạo spike CPU/memory trong startup hoặc warm-up.

## 15. Headroom, failure domain và capacity khi mất một node

Không sizing chỉ cho tình huống mọi node đều healthy. Khi một node hoặc zone mất, workload phải vẫn có khả năng phục vụ theo SLO.

Tính các kịch bản:

- Normal peak, không rollout.
- Normal peak trong Rolling surge.
- Blue-Green overlap.
- Canary với rollback reserve.
- Một node mất trong lúc overlap.
- Một zone mất nếu service yêu cầu multi-zone resilience.
- Node drain/upgrade diễn ra cùng thời điểm rollout.
- Dependency giảm capacity hoặc tăng latency.

Topology spread và anti-affinity có thể làm tăng số node cần thiết nhưng giúp phân tán failure. Nếu Blue và Green đều bị schedule vào cùng một node/zone do thiếu capacity, mô hình Blue-Green không bảo vệ được khỏi failure domain đó.

Đặt policy tránh rollout lớn đồng thời với node upgrade, autoscaling event hoặc batch window nếu tổng capacity chưa đủ. Nếu bắt buộc, tính các peak cùng lúc.

## 16. Tính chi phí theo tài nguyên và thời gian overlap

Chi phí tăng thêm không chỉ phụ thuộc số Pod. Cloud thường tính theo node/VM-hour, storage, network, load balancer, license và telemetry.

Một mô hình tổng quát:

~~~text
C_total =
  C_compute
  + C_storage
  + C_network
  + C_load_balancer
  + C_database/cache/broker
  + C_license
  + C_observability
~~~

Chi phí compute trong một khoảng thời gian:

~~~text
C_compute = Σ(resource_unit_price × billed_quantity × duration)
~~~

Chi phí tăng thêm do rollout:

~~~text
ΔC_rollout = C_during_overlap - C_steady_state
~~~

Với node-based billing, một Pod surge có thể không làm chi phí tăng nếu còn allocatable trên node hiện tại; ngược lại, chỉ một Pod Pending có thể kích hoạt node mới và phát sinh cả node-hour. Vì vậy, cần mô phỏng bin packing và node scale threshold, không nhân đơn giá Pod một cách trực tiếp.

Thời gian overlap cũng quan trọng. Blue-Green giữ hai pool trong 20 phút có chi phí khác với giữ 24 giờ chờ sign-off. Canary giữ Candidate 10% trong một giờ có thể tốn ít hơn một lần Blue-Green, nhưng nếu giữ rollback reserve full-size thì phần compute vẫn lớn.

## 17. Ví dụ tính toán: service catalog 1.200 RPS

Giả sử service có các thông số đã benchmark trong môi trường gần production:

| Thông số | Giá trị |
|---|---:|
| Peak traffic thiết kế | 1.200 RPS |
| Throughput an toàn/Pod Stable | 120 RPS |
| Throughput an toàn/Pod Candidate | 120 RPS |
| CPU request/Pod | 600m |
| Memory request/Pod | 1.5 GiB |
| Stable min replicas | 2 |
| Candidate min replicas | 2 |
| Rolling maxSurge | 30% |
| Rolling maxUnavailable | 0 |
| Canary traffic | 10% |

Số replica đủ phục vụ toàn bộ tải:

~~~text
N = ceil(1,200 / 120) = 10 Pods
~~~

### 17.1. Recreate

Nếu chỉ một pool chạy tại một thời điểm:

- Old pool: 10 Pod trước khi dừng.
- New pool: 10 Pod sau khi khởi động.
- Peak compute của hai pool không cộng thành 20 vì Recreate dừng pool cũ trước khi tạo pool mới; Pod cũ vẫn có thể giữ tài nguyên trong giai đoạn shutdown.
- Downtime hoặc failover capacity cần được tính riêng.

New pool request: 6 vCPU và 15 GiB memory.

### 17.2. Rolling Update

Với 10 replica và maxSurge 30%:

~~~text
maxSurge = ceil(10 × 30%) = 3
Peak rollout replicas ≈ 10 + 3 = 13
CPU request = 13 × 0.6 = 7.8 vCPU
Memory request = 13 × 1.5 = 19.5 GiB
~~~

Phần tăng so với steady state: 1.8 vCPU và 4.5 GiB memory, chưa tính sidecar, terminating overlap và node/system overhead.

### 17.3. Blue-Green

Giữ Blue và Green đều đủ nhận 1.200 RPS:

~~~text
N_blue = 10
N_green = 10
N_peak = 20 Pods
CPU request = 12 vCPU
Memory request = 30 GiB
~~~

Application compute gần gấp đôi steady state trong cửa sổ hai pool cùng tồn tại. Database, cache, broker và telemetry cũng cần tính phần tải Green tạo ra trong smoke test/warm-up.

### 17.4. Canary 10%

Tải chia theo traffic weight:

~~~text
λ_candidate = 1,200 × 10% = 120 RPS
λ_stable = 1,200 × 90% = 1,080 RPS

N_candidate = max(2, ceil(120 / 120)) = 2
N_stable_for_current_load = ceil(1,080 / 120) = 9
~~~

Nếu giữ Stable đủ capacity để nhận lại toàn bộ traffic ngay khi rollback:

~~~text
N_stable_rollback = ceil(1,200 / 120) = 10
N_peak_canary = 10 + 2 = 12 Pods
CPU request = 7.2 vCPU
Memory request = 18 GiB
~~~

Nếu chỉ giữ Stable 9 Pod, cần chứng minh HPA/node reserve có thể bổ sung Pod thứ 10 trong thời gian RTO cho phép. Không coi Candidate weight 10% là lý do để bỏ qua rollback capacity.

### 17.5. So sánh kết quả

| Chiến lược | Peak Pod minh họa | CPU request | Memory request | Đặc điểm |
|---|---:|---:|---:|---|
| Recreate | 10 (tuần tự) | 6 vCPU | 15 GiB | Ít overlap giữa version, downtime cao hơn |
| Rolling Update | 13 | 7.8 vCPU | 19.5 GiB | Surge có kiểm soát |
| Blue-Green | 20 | 12 vCPU | 30 GiB | Hai pool đủ tải, rollback nhanh |
| Canary 10%, giữ Stable full | 12 | 7.2 vCPU | 18 GiB | Candidate nhỏ nhưng Stable giữ rollback reserve |

Các con số chỉ minh họa application Pod requests. Chúng chưa gồm node overhead, sidecar, cache/database, storage, network, log/trace và quota. Nếu Candidate có throughput hoặc memory khác Stable, phải tính bằng thông số riêng của Candidate.

## 18. Capacity của database, cache và background worker

### 18.1. Database connection

Công thức giới hạn trên đơn giản:

~~~text
DB_connections_peak =
  Σ(version_pool_replicas × max_connections_per_pod)
  + migration_connections
  + admin/monitoring_connections
  + other_services_connections
~~~

Nếu mỗi Pod có pool tối đa 40 connection và Rolling Update có 13 Pod, riêng service có thể mở tới 520 connection. Cần so với database max connections, connection reserved cho admin/replication và giới hạn proxy/pooler.

Không nhất thiết mọi pool đều mở đầy đủ ngay khi startup. Đo hành vi eager/lazy connection, reconnect storm và connection lifetime. Hai version cùng tồn tại có thể làm tăng connection count dù traffic không tăng.

### 18.2. Cache

Candidate có thể dùng cache namespace/key version mới, làm cache cold và tăng miss tới database. Blue-Green có thể cần hai local cache pool. Tính memory theo working set và theo dõi:

- Hit ratio theo release.
- Miss rate và backend QPS.
- Eviction và memory pressure.
- Warm-up request rate.
- Cache key compatibility khi rollback.

Không warm toàn bộ cache cùng lúc nếu gây thundering herd.

### 18.3. Queue và worker

Nếu worker cũ và mới cùng chạy, cần tính concurrency và khả năng duplicate processing:

- Consumer replicas theo partition/queue concurrency.
- In-flight job và lease duration.
- Retry/DLQ capacity.
- Message throughput và processing time.
- Idempotency/leader election.
- Backlog khi worker mới startup hoặc rollback.

Không tăng worker replicas chỉ để tăng throughput nếu queue partition hoặc downstream database là bottleneck. Với scheduler, bảo đảm chỉ một owner chạy job không idempotent tại một thời điểm.

## 19. Tính thời gian overlap và thời điểm giải phóng tài nguyên

Tài nguyên bổ sung chỉ được giải phóng khi version cũ không còn giữ vai trò rollback hoặc xử lý công việc.

Một rollout timeline có thể gồm:

~~~mermaid
gantt
    title Ví dụ cửa sổ overlap của release
    dateFormat HH:mm
    axisFormat %H:%M
    section Stable
    Phục vụ 100% traffic       :a1, 10:00, 20m
    Giảm traffic / drain       :a2, 10:20, 10m
    Giữ rollback reserve       :a3, 10:30, 30m
    section Candidate
    Startup và warm-up         :b1, 10:10, 10m
    Canary / smoke test        :b2, 10:20, 15m
    Nhận 100% traffic          :b3, 10:35, 25m
~~~

Thời gian overlap thực tế chịu ảnh hưởng của:

- Pod startup và image pull.
- Readiness và warm-up.
- Observation window của Canary.
- Traffic drain và connection lifetime.
- Background job completion.
- Data replication/reconciliation.
- Approval/sign-off và rollback window.
- Scale-down stabilization window.

Nếu giữ Blue hoặc Stable thêm 30 phút sau cutover để rollback nhanh, chi phí phải bao gồm toàn bộ thời gian đó. Không terminate pool cũ trước khi rollback window kết thúc hoặc người có thẩm quyền chấp nhận mất khả năng rollback tức thời.

## 20. Theo dõi capacity trong rollout

Dashboard nên tách theo release/version và hiển thị cả demand lẫn capacity:

| Nhóm | Metrics gợi ý |
|---|---|
| Replica | Desired, current, ready, available, terminating |
| Scheduler | Pending Pod, unschedulable reason, placement |
| Node | Allocatable, requested, actual usage, pressure |
| CPU | Usage, throttling, CPU/request |
| Memory | Working set, RSS, OOM/restart |
| Traffic | RPS, concurrency, traffic share theo version |
| Efficiency | Throughput/Pod, CPU/request, memory/request |
| Dependencies | DB connection, query latency, cache hit, broker lag |
| Scaling | HPA desired/current, scale event, node provisioning time |
| Rollout | maxSurge, maxUnavailable, wave duration, drain time |
| Cost | Node-hour, storage, egress, LB, telemetry ingestion |

Theo dõi metric Candidate riêng. Metric tổng hợp có thể che việc Candidate tốn CPU hơn hoặc có error rate cao hơn Stable. Dùng release label có cardinality kiểm soát; tránh gắn Pod UID hoặc raw user ID vào mọi metric.

## 21. Runbook tính và xác nhận capacity trước rollout

**Bước 1 – Xác định tải thiết kế**

- Lấy peak RPS/concurrency/job rate và traffic mix.
- Cộng growth/burst factor có căn cứ.
- Xác định SLO và failure scenario phải chịu được.

**Bước 2 – Benchmark Stable và Candidate**

- Đo throughput an toàn/Pod theo SLO.
- Đo CPU/memory request và usage.
- Đo startup, warm-up, connection và downstream calls.
- Ghi khác biệt giữa hai version.

**Bước 3 – Tính overlap theo strategy**

- Recreate: capacity target và downtime/failover.
- Rolling: desired replicas + maxSurge + terminating overlap.
- Blue-Green: tổng hai pool và rollback reserve.
- Canary: stable/candidate traffic split và stable full-load reserve.

**Bước 4 – Kiểm tra cluster placement**

- Sum requests theo CPU/memory/ephemeral storage.
- Kiểm tra allocatable, Pod/IP quota và node pool.
- Kiểm tra zone spread, affinity, taint và volume constraints.
- Kiểm tra quota cloud và thời gian cấp node.

**Bước 5 – Kiểm tra dependency**

- DB max connections và query capacity.
- Cache memory/warm-up.
- Broker partitions/consumer/lag.
- Network, LB, storage IOPS và license.
- Log/trace ingestion và retention.

**Bước 6 – Xác định rollback reserve**

- Chọn giữ Stable full-size hay scale-up khi rollback.
- Đo thời gian scale-up end-to-end.
- Kiểm tra node quota và failure-domain headroom.
- Xác định degraded mode nếu không giữ đủ capacity.

**Bước 7 – Ước tính chi phí**

- Tính node-hour và thời gian overlap.
- Cộng storage, network, LB, database/cache và telemetry.
- So sánh chi phí với RTO, downtime và blast radius.
- Xác định thời điểm có thể scale-down pool cũ.

**Bước 8 – Quan sát và cập nhật**

- Theo dõi Pending/Terminating Pod và node pressure.
- So sánh traffic/throughput theo version.
- Dừng rollout nếu capacity hoặc dependency guardrail vi phạm.
- Ghi actual peak và duration để cải thiện lần sizing sau.

## 22. Bài thực hành: so sánh peak capacity của bốn chiến lược

Thực hiện trong lab/staging với service mẫu, hai image version và traffic tổng hợp. Không tạo tải vượt giới hạn trên production.

**Bước 1 – Đo baseline**

- Chạy Stable ở tải thấp, trung bình và peak mô phỏng.
- Xác định throughput an toàn/Pod.
- Ghi CPU/memory request, usage và p95.
- Ghi DB connection, cache hit và queue lag.

**Bước 2 – Tính Rolling Update**

- Đặt desired replicas và maxSurge/maxUnavailable.
- Tính số Pod peak theo phần trăm và quy tắc làm tròn.
- Thực hiện rollout trong lab.
- Ghi số Pod Running/Ready/Terminating và node request peak.

**Bước 3 – Tính Blue-Green**

- Tạo pool Green đủ capacity theo traffic thiết kế.
- Giữ Blue làm rollback reserve.
- Đo tổng Pod, CPU/memory, DB connection và cache footprint.
- Chuyển traffic trong lab và kiểm tra rollback route.

**Bước 4 – Tính Canary**

- Đặt traffic Candidate ở 10%.
- Tính Stable/Candidate replicas theo throughput riêng.
- Thử hai phương án: Stable đủ full traffic và Stable chỉ đủ 90% tải.
- Mô phỏng rollback traffic về Stable; đo thời gian scale-up và latency.

**Bước 5 – So sánh cost**

- Ghi thời gian overlap của từng chiến lược.
- Ước tính node-hour và dependency cost.
- Tính phần tăng so với steady state.
- Nêu trade-off giữa chi phí, downtime, rollback time và failure risk.

**Bước 6 – Rà soát failure scenario**

- Giả lập một node không khả dụng trong rollout.
- Kiểm tra Pod có schedule được không.
- Quan sát HPA/Cluster Autoscaler và Pending duration.
- Xác định chiến lược nào thiếu headroom và vì sao.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Load model | Peak RPS, growth, burst, traffic mix |
| Pod benchmark | Safe throughput, CPU, memory, startup/warm-up |
| Stable pool | Desired/min/max replicas và full-load capacity |
| Candidate pool | Traffic share, replicas và capacity |
| Rollout config | maxSurge, maxUnavailable, wave duration |
| Cluster | Allocatable, requests, spare node/IP/quota |
| Dependencies | DB connections, cache, queue, network, storage |
| Rollback reserve | Full-size warm reserve hoặc measured scale-up time |
| Cost | Incremental node-hour/storage/network/dependency cost |
| Result | Peak demand, bottleneck và strategy trade-off |

## 23. Tiêu chí hoàn thành

Một kế hoạch capacity/cost cho rollout đạt yêu cầu khi nhóm vận hành chứng minh được:

- Tải thiết kế phản ánh peak, growth, burst và traffic mix.
- Throughput an toàn của Stable và Candidate được benchmark theo SLO.
- Replica count được tính riêng cho từng pool/version.
- Rolling Update tính đúng maxSurge/maxUnavailable và terminating overlap.
- Blue-Green tính đủ hai pool khi cần rollback tức thời.
- Canary không suy ra resource demand trực tiếp từ traffic percentage và có rollback reserve rõ ràng.
- CPU, memory, ephemeral storage, Pod/IP quota và node allocatable đều được kiểm tra.
- Placement constraints và failure-domain headroom được đưa vào sizing.
- HPA/Cluster Autoscaler scale latency được đo, không giả định là tức thời.
- Database connection, cache, queue, network, storage, LB, license và observability được tính.
- Chi phí được tính theo tài nguyên thực sự bị tính phí và thời gian overlap.
- Có runbook, guardrail và thời điểm giải phóng tài nguyên cũ.
- Kết quả rollout được đối chiếu với dự báo để cập nhật mô hình sizing.

Khi phiên bản cũ và mới cùng tồn tại, peak demand phụ thuộc vào cách chuyển traffic, số replica tối thiểu, surge, rollback reserve và thời gian giữ môi trường cũ. Recreate thường giảm overlap compute nhưng có thể tăng downtime; Rolling Update cần phần surge; Blue-Green có thể gần gấp đôi application pool; Canary cần sizing cả hai pool và khả năng Stable nhận lại toàn bộ traffic. Tính đúng capacity phải bao gồm node placement, dependency và chi phí theo thời gian, để rollout đạt SLO mà không bị thiếu tài nguyên hoặc giữ capacity dư quá lâu.
