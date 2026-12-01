# Kết hợp triệu chứng dịch vụ với tín hiệu tài nguyên để chẩn đoán

CPU cao, bộ nhớ gần đầy hoặc đĩa có độ sử dụng lớn không tự động có nghĩa dịch vụ đang gặp sự cố. Ngược lại, một API có thể trả lỗi và tăng độ trễ dù CPU vẫn thấp vì đang chờ database, cạn connection pool, bị giới hạn bởi quota hoặc phụ thuộc bên ngoài không phản hồi. Chẩn đoán tốt bắt đầu từ triệu chứng người dùng nhìn thấy, sau đó kết hợp các tín hiệu tài nguyên để tìm cơ chế gây ra triệu chứng.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo vận hành cần phản ánh sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Các tín hiệu tài nguyên giúp giải thích vì sao latency, traffic, errors hoặc saturation thay đổi; chúng cần được đặt trong cùng dòng thời gian, cùng phạm vi service/instance/region và cùng bối cảnh triển khai. Bài học này trình bày cách kết hợp hai nhóm tín hiệu để chẩn đoán có căn cứ, tránh kết luận nguyên nhân chỉ từ một biểu đồ tài nguyên.

## 1. Bắt đầu từ triệu chứng dịch vụ

Triệu chứng dịch vụ mô tả kết quả mà người dùng hoặc hệ thống phụ thuộc đang trải nghiệm. Những câu hỏi đầu tiên nên là:

- Request có thành công không? Tỷ lệ lỗi tăng ở loại request, API hoặc hành trình nào?
- Người dùng phải chờ bao lâu? Latency p50, p95, p99 có thay đổi không?
- Có bao nhiêu request hoặc giao dịch bị ảnh hưởng? Lưu lượng đang tăng, giảm hay bị dồn hàng đợi?
- Sự cố ảnh hưởng toàn dịch vụ hay chỉ một region, tenant tier, phiên bản hoặc một dependency?
- SLI/SLO nào đang vi phạm và ngân sách lỗi bị tiêu thụ với tốc độ nào?

Các triệu chứng phổ biến gồm:

| Triệu chứng | Tín hiệu cần xem | Câu hỏi chẩn đoán ban đầu |
|---|---|---|
| Tỷ lệ lỗi tăng | HTTP 5xx, timeout, lỗi nghiệp vụ, failed jobs | Lỗi xảy ra ở bước nào và có tập trung theo route/region không? |
| Latency tăng | p50/p95/p99, timeout, request duration | Thời gian nằm ở xử lý ứng dụng, queue hay dependency? |
| Throughput giảm | Request rate, completed jobs, accepted events | Nhu cầu giảm hay năng lực xử lý bị nghẽn? |
| Queue backlog tăng | Queue depth, oldest message age, processing rate | Consumer thiếu năng lực, bị lỗi hay đang chờ dependency? |
| Giao dịch không hoàn tất | Success rate theo business outcome, trạng thái workflow | HTTP có thể thành công nhưng bước nghiệp vụ cuối có thất bại không? |
| Kết nối chập chờn | Connection errors, reset, DNS/TLS failures | Lỗi nằm ở client, network, service hay dependency? |

Không bắt đầu bằng việc tìm node có CPU cao nhất rồi giả định đó là nguyên nhân. Trước tiên xác định triệu chứng, phạm vi và thời điểm; sau đó mới tìm tín hiệu tài nguyên có thể giải thích diễn biến đó.

## 2. Kết hợp RED và USE

Hai cách nhìn bổ sung nhau:

- **RED** tập trung vào request hoặc giao dịch của dịch vụ: Rate (tốc độ), Errors (lỗi), Duration (thời gian xử lý).
- **USE** tập trung vào tài nguyên: Utilization (mức sử dụng), Saturation (mức tranh chấp/quá tải), Errors (lỗi tài nguyên).

RED trả lời dịch vụ đang hoạt động ra sao; USE giúp tìm nơi tài nguyên bị bão hòa hoặc lỗi. Cần xem hai nhóm cùng thời gian và phạm vi.

| RED | USE | Ví dụ kết hợp |
|---|---|---|
| Request rate tăng | CPU utilization và throttling tăng | Nhu cầu tăng có thể làm ứng dụng chạm giới hạn CPU |
| p95 latency tăng | CPU thấp, DB pool gần cạn | Ứng dụng có thể đang chờ connection thay vì thiếu CPU |
| Error rate tăng | Memory working set tăng, OOM events xuất hiện | Áp lực bộ nhớ có thể gây restart hoặc allocation failure |
| Throughput giảm | Disk latency và I/O queue tăng | Worker có thể bị chặn bởi đọc/ghi lưu trữ chậm |
| Queue age tăng | Consumer CPU thấp, connection pool đầy | Consumer không làm việc vì đang chờ dependency |

Một tài nguyên có utilization cao nhưng không saturation và không có triệu chứng dịch vụ có thể chưa cần page. Một tài nguyên utilization trung bình nhưng latency của thao tác đã tăng mạnh có thể là dấu hiệu nghẽn sớm. Đừng dùng một ngưỡng utilization cố định làm đại diện duy nhất cho sức khỏe dịch vụ.

## 3. Dùng chung dòng thời gian và phạm vi

Tương quan có ý nghĩa khi các tín hiệu được so sánh trên cùng khoảng thời gian và đúng đối tượng. Trước khi kết luận, hãy kiểm tra:

1. Timestamp của metrics, logs, traces và deployment events đã đồng bộ chưa; dữ liệu có đến muộn hoặc bị scrape gap không?
2. Metric dịch vụ và metric tài nguyên có cùng `service`, `environment`, `region`, `cluster`, `namespace`, `pod` hoặc instance tương ứng không?
3. Có thay đổi rollout, cấu hình, traffic routing, quota, feature flag hoặc dependency trong cùng khoảng thời gian không?
4. Triệu chứng bắt đầu trước, cùng lúc hay sau tín hiệu tài nguyên?
5. Sự cố có tái diễn ở các instance khác hoặc biến mất khi chuyển traffic khỏi một nhóm instance không?

Ví dụ, p95 latency tăng lúc 10:05 và CPU throttling tăng lúc 10:04 trên cùng các pod checkout là một tương quan đáng điều tra. Nhưng nếu CPU metric lấy từ toàn cluster, còn latency lấy từ một region, hai biểu đồ cùng tăng chưa chứng minh cùng một nguyên nhân.

Luôn dùng UTC hoặc timezone có offset rõ ràng khi đối chiếu nhiều nguồn. Chú ý scrape interval, recording rule interval, event time và cửa sổ `rate()`/`increase()`; độ phân giải khác nhau có thể khiến hai đường biểu đồ lệch nhau vài phút.

## 4. CPU: utilization, saturation và throttling

CPU utilization cho biết lượng thời gian CPU đang được dùng so với khả năng được cấp. Nhưng với container có CPU limit, tín hiệu quan trọng có thể là throttling: tiến trình muốn chạy nhưng bị kernel giới hạn vì đã dùng hết quota trong chu kỳ.

Các tín hiệu nên kết hợp:

- CPU usage theo service/pod/container và theo node.
- CPU request/limit được cấu hình và tỷ lệ usage so với limit.
- CPU throttled periods hoặc throttled seconds.
- Run queue/load average trên node, nếu có ý nghĩa với runtime.
- Request rate, p95/p99 latency, timeout và error ratio cùng instance.

Ví dụ PromQL minh họa mức CPU sử dụng theo container:

```promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="production",
    container!="",
    container!="POD"
  }[5m])
)
```

Tỷ lệ throttled periods trên container (tùy metric/cAdvisor version):

```promql
sum by (namespace, pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="production",
    container!="",
    container!="POD"
  }[5m])
)
/
clamp_min(
  sum by (namespace, pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="production",
      container!="",
      container!="POD"
    }[5m])
  ),
  1e-9
)
```

Tên metric và label phụ thuộc phiên bản Kubernetes, cAdvisor và cách scrape. Cần xác minh metric thực tế trước khi dùng rule.

### Cách diễn giải

- CPU usage cao, throttling thấp, latency ổn định: tải cao nhưng có thể vẫn trong năng lực phục vụ.
- CPU usage chạm limit, throttling tăng và p95/p99 tăng cùng instance: có bằng chứng mạnh hơn về CPU quota gây chậm.
- CPU thấp nhưng latency tăng và queue age tăng: ứng dụng có thể đang chờ I/O, lock, connection pool hoặc dependency.
- CPU node cao nhưng pod của service thấp: kiểm tra noisy neighbor, system process, sidecar hoặc workload khác trên cùng node.

Không tăng CPU limit ngay khi thấy throttling. Kiểm tra request/limit, số replica, concurrency, CPU profile, GC, lock contention và tải thực tế. Tăng limit có thể chuyển áp lực sang node hoặc làm giảm khả năng đặt lịch của workload khác.

## 5. Memory: working set, heap, GC và OOM

Memory usage cần được hiểu theo loại bộ nhớ và runtime. `container_memory_working_set_bytes` thường được dùng để theo dõi working set của container, nhưng không thay thế hoàn toàn heap metrics, RSS, cache hoặc memory pressure của node.

Kết hợp:

- Working set/RSS theo container với memory request/limit.
- Heap used/committed, allocation rate và GC pause nếu dùng JVM hoặc runtime có garbage collector.
- OOM kill events, container restart count và exit reason.
- Request rate, p99 latency, error ratio và số request đang xử lý.
- Node memory available, reclaim, swap (nếu được phép) và memory pressure.

Ví dụ PromQL kiểm tra working set so với limit:

```promql
container_memory_working_set_bytes{
  namespace="production",
  container!="",
  container!="POD"
}
/
clamp_min(
  kube_pod_container_resource_limits{
    namespace="production",
    resource="memory",
    unit="byte"
  },
  1
)
```

Metric resource limit có thể khác tên hoặc label tùy kube-state-metrics version. Cần kiểm tra vector matching để ghép đúng container/pod; nếu không, biểu thức có thể ghép nhầm hoặc không trả dữ liệu.

### Cách diễn giải

- Working set tăng dần, gần limit, restart/OOM xuất hiện và error rate tăng: nghi ngờ memory leak, cache tăng không giới hạn hoặc workload vượt giới hạn.
- Heap tăng nhưng working set ổn định và GC hoạt động bình thường: chưa đủ bằng chứng để kết luận sắp OOM.
- GC pause tăng, allocation rate cao và p99 latency tăng: áp lực heap có thể ảnh hưởng trực tiếp thời gian phản hồi.
- Node memory available giảm trên nhiều service: có thể là áp lực ở cấp node hoặc workload khác, không nhất thiết do service đang điều tra.

Không page chỉ vì heap đạt một tỷ lệ cao trong vài giây. Xem xu hướng, GC behavior, headroom, OOM và tác động lên request. Với container restart, kiểm tra `last_terminated_reason`, OOM events và thời điểm restart thay vì chỉ nhìn restart count tích lũy.

## 6. Disk và filesystem: dung lượng khác với độ trễ I/O

Hai dạng vấn đề thường bị nhầm:

- **Capacity exhaustion:** filesystem, inode hoặc ephemeral storage gần đầy; ghi file/log/cache có thể thất bại.
- **I/O saturation/latency:** thiết bị hoặc storage backend phản hồi chậm, queue tăng, throughput/IOPS đạt giới hạn.

Kết hợp disk usage/inodes với disk read/write latency, I/O time, queue depth, throughput và lỗi filesystem. Đối với ứng dụng, xem thêm thời gian ghi log, database fsync, volume latency và request duration.

Ví dụ truy vấn dung lượng filesystem từ node exporter:

```promql
100 * (
  1 - node_filesystem_avail_bytes{
    fstype!~"tmpfs|overlay",
    mountpoint!=""
  }
  /
  node_filesystem_size_bytes{
    fstype!~"tmpfs|overlay",
    mountpoint!=""
  }
)
```

Ví dụ tỷ lệ thời gian thiết bị bận:

```promql
rate(node_disk_io_time_seconds_total[5m])
```

Metric disk bận không phải lúc nào cũng tương đương latency cao, đặc biệt với thiết bị có thể xử lý song song nhiều I/O. Hãy kết hợp await/latency, queue depth và throughput theo loại thiết bị.

Nếu p99 API tăng cùng volume latency và DB fsync duration, storage là giả thuyết cần kiểm tra. Nếu filesystem gần đầy nhưng latency và error ratio vẫn bình thường, có thể tạo cảnh báo capacity sớm thay vì page người trực ngay; ngoại lệ là filesystem chứa dữ liệu/log quan trọng sắp đầy và có nguy cơ làm dịch vụ ngừng ghi.

## 7. Network và kết nối

Network có thể gây lỗi dù CPU, memory và disk đều bình thường. Các tín hiệu hữu ích gồm:

- Bytes/packets in/out và throughput so với giới hạn NIC hoặc link.
- Packet drops, errors, retransmits và TCP resets.
- Connection establishment latency, active connections và connection tracking pressure.
- DNS lookup latency/failure, TLS handshake errors và certificate validation.
- Network latency/loss giữa service và dependency theo từng zone/region.
- Socket backlog, ephemeral port exhaustion hoặc conntrack table usage nếu nền tảng có cung cấp.

Kết hợp với request timeout, gRPC status, upstream connect time, dependency latency và số connection pool đang sử dụng. Ví dụ, API p99 tăng nhưng CPU thấp; trace cho thấy phần lớn thời gian ở upstream connect; đồng thời TCP retransmit tăng trên một zone. Đây là dấu hiệu hướng điều tra network path, nhưng cần kiểm tra endpoint, node và dependency cụ thể.

Không kết luận network congestion chỉ từ bytes/s cao. Một link có throughput cao vẫn có thể hoạt động tốt nếu không có packet loss/queueing; một link utilization thấp vẫn có thể lỗi do DNS, MTU, route hoặc firewall.

## 8. Connection pool, thread pool và queue là tài nguyên hữu hạn

Không phải tài nguyên quan trọng nào cũng là CPU, memory hoặc disk. Pool và queue trong ứng dụng thường là nơi bộc lộ saturation đầu tiên:

- Database connection pool: active/idle connections, pending borrowers, wait time, acquisition timeout.
- HTTP client pool: connections in use, pending requests, connection reuse và upstream timeout.
- Thread/worker pool: active threads, queue length, rejected tasks và task wait time.
- Message queue: depth, oldest message age, enqueue/dequeue rate, consumer lag và retry/dead-letter count.
- Lock/semaphore: contention, wait duration và số waiter.
- File descriptor/socket: open count, limit và lỗi `too many open files`.

Ví dụ, checkout p95 tăng và error ratio có timeout DB. CPU ứng dụng chỉ 35%, memory ổn định, nhưng active DB connections đạt max và pending acquisition tăng. Nguyên nhân gần nhất có thể là pool cạn hoặc database chậm khiến connection bị giữ lâu; tăng CPU không giải quyết được vấn đề.

Khi queue depth tăng, hãy xem cả tốc độ enqueue và dequeue. Queue depth cao nhưng oldest message age ổn định có thể chỉ là buffer được thiết kế để hấp thụ burst. Oldest age tăng liên tục và completion rate thấp hơn arrival rate cho thấy backlog đang tích lũy và có thể sắp vi phạm deadline nghiệp vụ.

## 9. Dependency và tín hiệu tài nguyên ở nhiều tầng

Một dịch vụ phân tán thường phụ thuộc database, cache, message broker, identity provider, payment gateway hoặc API nội bộ. Triệu chứng ở service có thể là hậu quả của tài nguyên hoặc lỗi ở dependency.

Nên dựng một chuỗi quan sát:

```text
User request
  -> API gateway / ingress
  -> application handler
  -> local pool / queue
  -> database / cache / broker / external API
  -> response hoặc business completion
```

Với mỗi bước, thu thập latency, error, timeout, retry, saturation và resource metrics phù hợp. Distributed tracing giúp xác định span nào chiếm thời gian; metrics theo service/route giúp biết vấn đề phổ biến đến đâu; logs cung cấp chi tiết lỗi; resource signals giúp giải thích vì sao một bước chậm.

Ví dụ: API inventory tăng p99. Trace cho thấy span Redis chiếm 80% tổng thời gian. Redis command latency và CPU ổn định, nhưng connection pool phía client có nhiều waiter và connection acquisition time tăng. Điều này hướng điều tra về pool/client hoặc số kết nối, không nên lập tức tăng CPU Redis.

Nếu dependency bên ngoài không cung cấp metrics, dùng client-side latency, timeout, retry và error code để quan sát. Không giả định dependency khỏe chỉ vì dashboard của chính nó không có cảnh báo.

## 10. Quy trình chẩn đoán theo triệu chứng

Một trình tự thực hành giúp tránh đi từ biểu đồ này sang biểu đồ khác mà không có giả thuyết:

1. **Xác nhận triệu chứng:** xác định SLI, route, business outcome, latency percentile, error ratio và thời điểm bắt đầu.
2. **Khoanh vùng tác động:** phân đoạn theo service, region, cluster, version, tenant tier, endpoint hoặc dependency; kiểm tra số mẫu.
3. **Xây timeline:** đánh dấu deployment, config change, traffic shift, incident dependency và thời điểm tài nguyên thay đổi.
4. **Kiểm tra RED:** rate, errors, duration để hiểu dịch vụ đang thất bại, chậm hay mất throughput.
5. **Kiểm tra USE:** utilization, saturation, errors của CPU, memory, disk, network và các pool/queue.
6. **Theo trace và dependency:** tìm span chậm nhất, timeout, retry hoặc bước nghiệp vụ cuối bị thất bại.
7. **So sánh instance tốt và xấu:** cùng phiên bản, cùng traffic class, cùng region; tìm khác biệt tài nguyên hoặc cấu hình.
8. **Kiểm tra thay đổi gần đây:** rollout, quota, autoscaling, config, schema, traffic routing, secret/certificate hoặc dependency.
9. **Thử nghiệm giả thuyết an toàn:** rollback canary, chuyển traffic, tăng replica có kiểm soát hoặc chạy synthetic test nếu được phép.
10. **Xác nhận phục hồi:** kiểm tra SLI, tài nguyên, queue age và dependency; không chỉ chờ CPU giảm.

Mỗi bước nên tạo ra giả thuyết có thể kiểm chứng. Ví dụ: “p95 tăng vì CPU throttling trên phiên bản mới” cần được kiểm tra bằng cách so sánh pod/version, throttling, request rate và latency trước/sau rollout.

## 11. Các mẫu tương quan thường gặp

| Triệu chứng dịch vụ | Tín hiệu tài nguyên đi kèm | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|---|
| p95/p99 tăng, throughput giảm | CPU limit và throttling tăng | CPU quota hoặc CPU contention | So sánh pod, profile, run queue và request rate |
| Error rate tăng, restart tăng | Memory sát limit, OOM events | Memory leak hoặc workload vượt limit | Heap dump/profile, working set, GC và restart reason |
| API chậm, CPU thấp | DB pool active=max, waiters tăng | Cạn pool hoặc DB query chậm | Pool acquisition time, DB query latency, lock/wait events |
| Job backlog tăng | Consumer lag tăng, worker rejected tasks | Worker capacity thấp hoặc xử lý lỗi | Arrival/dequeue rate, task duration, dead-letter queue |
| API timeout theo region | Retransmit/drop hoặc DNS latency tăng | Network path hoặc DNS bất ổn | Probe theo zone, packet metrics, resolver logs |
| Ghi dữ liệu lỗi | Filesystem/inode gần đầy hoặc volume latency cao | Storage capacity hoặc I/O bottleneck | Free bytes/inodes, volume latency, write error |
| Latency tăng sau rollout | Một phiên bản có heap/CPU/pool khác biệt | Regression trong release hoặc config | Canary comparison, trace, profile và rollback test |
| Tỷ lệ lỗi tăng nhưng resource ổn định | Dependency timeout/retry tăng | Phụ thuộc ngoài hoặc lỗi giao thức | Upstream span, provider status, circuit breaker metrics |

Đây là các mẫu gợi ý, không phải luật nhân quả. Một triệu chứng có thể có nhiều nguyên nhân và một tín hiệu tài nguyên có thể là hệ quả của sự cố thay vì nguyên nhân ban đầu.

## 12. Ví dụ điều tra: API chậm dù CPU thấp

Giả sử API checkout có p95 latency tăng từ 180 ms lên 1,8 giây trong 10 phút. Error ratio tăng lên 4%, trong khi CPU trung bình chỉ 32% và memory không đổi.

**Bước 1 — Xác nhận phạm vi.** Lỗi tập trung ở endpoint `POST /checkout` tại production region `ap-southeast-1`; endpoint đọc catalog vẫn bình thường. Traffic không tăng đáng kể.

**Bước 2 — Xem trace.** Phần lớn thời gian request nằm ở span lấy dữ liệu từ PostgreSQL; application handler và validation mất ít thời gian.

**Bước 3 — Xem pool.** DB connection pool đạt giới hạn 80 connections; số request chờ connection tăng, acquisition timeout xuất hiện. CPU ứng dụng thấp vì nhiều request đang chờ pool.

**Bước 4 — Xem database.** Database query latency tăng, lock wait xuất hiện sau một truy vấn mới được triển khai. Số connection active cao và transaction duration dài.

**Bước 5 — Hành động.** Đội trực dùng runbook để xác định truy vấn gây lock, dừng rollout hoặc rollback thay đổi liên quan theo quy trình đã phê duyệt, sau đó theo dõi pool wait và SLI.

**Bước 6 — Xác nhận.** Query latency và lock wait giảm, pool wait trở lại bình thường, p95 checkout phục hồi và error ratio xuống dưới ngưỡng. CPU không cần tăng mới giải quyết được sự cố.

Ví dụ cho thấy tài nguyên cần được đọc theo cơ chế: CPU thấp có thể là kết quả của việc request bị block, còn pool saturation và dependency wait giải thích trực tiếp hơn cho latency.

## 13. Ví dụ điều tra: CPU và throttling cùng tăng sau rollout

Một phiên bản mới của service search được rollout tới 20% traffic. p99 latency của nhóm phiên bản mới tăng gấp ba; nhóm phiên bản cũ vẫn ổn. CPU usage của pod mới chạm limit và throttled periods tăng; request rate theo pod không cao hơn nhiều so với nhóm cũ.

Trình tự kiểm tra:

1. So sánh cùng route và traffic class giữa hai version để tránh khác biệt tải.
2. Xác nhận pod mới có CPU request/limit giống pod cũ hay không.
3. Kiểm tra profile và trace để tìm đoạn code tiêu thụ CPU hoặc vòng lặp/retry mới.
4. Kiểm tra GC, lock contention và sidecar usage.
5. Dùng canary analysis hoặc rollback có kiểm soát để xem latency và throttling có trở lại mức cũ không.

Nếu rollback làm p99 và throttling cùng giảm, giả thuyết regression trong release được củng cố. Nếu throttling vẫn cao trên node sau rollback, cần điều tra noisy neighbor hoặc capacity node. Không nên chỉ tăng CPU limit trước khi xác định nguyên nhân và tác động tới scheduler.

## 14. Phân biệt tương quan, nguyên nhân và hiệu ứng dây chuyền

Hai tín hiệu cùng thay đổi không đủ chứng minh một tín hiệu gây ra tín hiệu kia. Có thể tồn tại nguyên nhân thứ ba, hoặc tín hiệu tài nguyên là hậu quả của triệu chứng.

Ví dụ:

- Traffic tăng làm CPU tăng và latency tăng: traffic là yếu tố tải, CPU có thể là giới hạn năng lực.
- Database chậm làm connection bị giữ lâu, pool cạn và API timeout: pool saturation có thể là hệ quả của database latency.
- API retry quá nhiều làm traffic nội bộ và CPU tăng: retry storm là nguyên nhân gần, CPU cao là hậu quả.
- Một region mất network tới database làm request timeout; CPU ứng dụng giảm vì request không hoàn tất: CPU thấp không chứng minh service khỏe.

Để củng cố quan hệ nhân quả, tìm bằng chứng theo thứ tự thời gian, phạm vi instance, trace/span, log lỗi, thay đổi gần đây và kết quả can thiệp an toàn. Nếu có thể, so sánh nhóm chịu ảnh hưởng với nhóm đối chứng không chịu ảnh hưởng. Không chạy thử nghiệm gây tải hoặc thay đổi production ngoài quyền hạn/runbook.

## 15. Thiết kế cảnh báo kết hợp triệu chứng và tài nguyên

Nên tách cảnh báo tác động người dùng với cảnh báo tài nguyên:

- **Service symptom alert:** page khi SLI/error budget hoặc hành trình quan trọng bị ảnh hưởng đủ nghiêm trọng.
- **Resource risk alert:** cảnh báo sớm khi headroom, saturation hoặc capacity có nguy cơ cạn trước khi người dùng bị ảnh hưởng.
- **Diagnostic context:** đưa tín hiệu tài nguyên liên quan vào annotation, dashboard hoặc runbook để giúp điều tra; không nhất thiết tạo thêm page.

Ví dụ quy tắc kết hợp: page khi p95 vượt ngưỡng và CPU throttling cao trên cùng service/version trong nhiều cửa sổ. Tuy nhiên, không nên yêu cầu tài nguyên bất thường làm điều kiện bắt buộc cho mọi page: sự cố dependency, network hoặc lỗi nghiệp vụ có thể gây tác động lớn dù CPU/memory bình thường.

Ví dụ PromQL minh họa tạo tín hiệu CPU throttling theo pod:

```promql
(
  sum by (namespace, pod) (
    rate(container_cpu_cfs_throttled_periods_total{
      namespace="production",
      container!="",
      container!="POD"
    }[5m])
  )
  /
  clamp_min(
    sum by (namespace, pod) (
      rate(container_cpu_cfs_periods_total{
        namespace="production",
        container!="",
        container!="POD"
      }[5m])
    ),
    1e-9
  )
) > 0.20
```

Có thể ghi rule tài nguyên với severity warning/ticket và liên kết tới service dashboard. Khi thiết kế biểu thức kết hợp, cần ghép đúng labels và đảm bảo service symptom cũng được tính theo cùng pod/service/version. Không join một vector tổng hợp toàn service với metric pod mà không có khóa phù hợp.

### Ví dụ alert rule kết hợp

```yaml
groups:
  - name: checkout-diagnostic-alerts
    rules:
      - alert: CheckoutLatencyAndCpuThrottling
        expr: |
          (checkout:p95_latency_seconds:rate5m > 1)
          and on (namespace, pod)
          (checkout:cpu_throttled_ratio:rate5m > 0.20)
        for: 5m
        labels:
          severity: warning
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout chậm cùng lúc CPU throttling tăng"
          description: "Kiểm tra pod, CPU limit, profile và trace trước khi kết luận nguyên nhân."
          runbook_url: "https://runbooks.example/checkout-diagnostics"
```

Đây là ví dụ cấu trúc. Recording rule, metric và label `namespace/pod` phải được định nghĩa nhất quán. Tùy mức ảnh hưởng, alert này có thể tạo ticket điều tra; page người trực vẫn nên dựa trên SLI/SLO hoặc tác động quan trọng, kể cả khi tín hiệu CPU không tăng.

## 16. Dashboard chẩn đoán nên tổ chức như thế nào?

Một dashboard hữu ích đặt triệu chứng dịch vụ ở vị trí đầu và các tín hiệu giải thích bên dưới:

1. **Tác động:** success/error ratio, latency p50/p95/p99, request rate, business completion và SLO/error budget.
2. **Phạm vi:** region, version, route, tenant tier, pod/instance và dependency.
3. **Tài nguyên compute:** CPU usage, limit, throttling, memory working set, heap/GC, restarts và OOM.
4. **Storage/network:** disk capacity/inodes/latency, network errors/retransmits, DNS/TLS và connection status.
5. **Pool/queue:** DB/client pool usage, wait time, thread pool, queue depth, oldest age, consumer lag và retry.
6. **Dependency/traces:** upstream latency, error code, span duration, query/lock wait và provider health.
7. **Thay đổi:** deployment, config, quota, autoscaling, feature flag và maintenance window.

Các panel nên dùng cùng time range và cho phép drill-down từ service tới instance. Hãy cung cấp annotation deployment trên timeline và liên kết từ alert tới dashboard/runbook. Tránh một dashboard có hàng chục biểu đồ không cùng phạm vi hoặc đơn vị khiến người trực phải tự ghép bằng mắt.

## 17. Kiểm soát chất lượng telemetry và tránh bẫy diễn giải

Trước khi dùng tài nguyên để chẩn đoán, kiểm tra chính dữ liệu đo:

- Counter có reset sau restart không; dùng `rate()`/`increase()` phù hợp.
- Gauge có bị scrape thiếu, stale hoặc trùng series do nhiều exporter không?
- Label có nhất quán giữa app metrics, kube-state-metrics, cAdvisor và node exporter không?
- Metric container có bao gồm sidecar, pause container hoặc container rỗng không?
- Unit có đúng không: bytes so với GiB, seconds so với milliseconds, cores so với millicores?
- Aggregation có che mất một pod hoặc region lỗi không?
- Recording rule có cùng evaluation interval và cửa sổ không?
- Histogram latency có đủ bucket và query quantile đúng cách không?

Không lấy trung bình latency của các p95 theo pod để tính p95 toàn service. Với histogram, tổng hợp bucket trước rồi mới tính quantile. Không chia các counter/gauge khi label vector không tương thích. Một biểu đồ trống có thể là telemetry lỗi, không phải tài nguyên bằng 0.

## 18. Kiểm thử quy trình chẩn đoán

Hãy tạo các kịch bản có triệu chứng tương tự nhưng nguyên nhân khác nhau để kiểm tra liệu dashboard, alert và runbook có giúp phân biệt được hay không:

1. **CPU quota:** tạo tải thử có kiểm soát khiến throttling tăng và latency tăng; xác nhận metric theo đúng pod/version.
2. **Dependency chậm:** làm database/query hoặc mock dependency chậm trong môi trường thử; xác nhận pool wait, trace và service latency liên kết được.
3. **Memory pressure:** mô phỏng memory growth/OOM trong môi trường cô lập; xác nhận working set, restart reason và SLI timeline.
4. **Disk I/O:** tạo workload I/O thử để kiểm tra latency/queue; xác nhận phân biệt dung lượng đầy với I/O chậm.
5. **Network fault:** mô phỏng packet loss/DNS delay theo vùng thử; xác nhận không nhầm với CPU hoặc app error.
6. **Queue backlog:** tăng arrival rate hoặc giảm consumer capacity; xác nhận oldest message age và completion rate thể hiện nguy cơ deadline.
7. **Retry storm:** mô phỏng dependency lỗi và client retry; xác nhận phân biệt traffic tăng do retry với nhu cầu người dùng thật.
8. **Lỗi telemetry:** dừng exporter hoặc tạo scrape gap; xác nhận dashboard đánh dấu dữ liệu thiếu thay vì biểu diễn bằng 0.
9. **Canary regression:** chỉ một version bị ảnh hưởng; xác nhận phân đoạn version và so sánh nhóm tốt/xấu.
10. **Không có resource anomaly:** mô phỏng lỗi nghiệp vụ hoặc provider; xác nhận page theo SLI vẫn hoạt động dù CPU/memory bình thường.

Sau mỗi diễn tập, đo thời gian từ symptom alert tới giả thuyết có bằng chứng, số lần mở dashboard/truy vấn cần thiết, tỷ lệ kết luận sai và thời gian xác nhận phục hồi. Cập nhật runbook nếu người trực không thể tìm thấy panel, label hoặc query cần thiết.

## 19. Mẫu ghi nhận chẩn đoán sự cố

Mẫu sau giúp đội trực ghi lại mối liên hệ giữa triệu chứng và tài nguyên:

```text
Service / environment / region:
Hành trình hoặc API bị ảnh hưởng:
Impact start và alert fired time:
SLI/SLO bị ảnh hưởng:
Rate / error ratio / p95 / p99:
Số request hoặc giao dịch bị ảnh hưởng:
Phạm vi version / pod / node / dependency:
CPU usage / limit / throttling / run queue:
Memory working set / heap / GC / OOM / restart:
Disk capacity / inode / I/O latency / queue:
Network loss / retransmit / DNS / TLS / connection:
Pool / thread / queue depth / oldest age:
Dependency span latency / timeout / retry:
Deployment/config/traffic changes trong cùng timeline:
Giả thuyết nguyên nhân và bằng chứng ủng hộ:
Bằng chứng phản bác hoặc dữ liệu còn thiếu:
Hành động thử nghiệm/giảm thiểu và kết quả:
SLI, tài nguyên và queue sau phục hồi:
Runbook/dashboard/query liên quan:
Owner và follow-up cần tạo:
```

Trước khi kết luận nguyên nhân, hãy xác nhận triệu chứng và phạm vi người dùng; đối chiếu các mốc thời gian; kiểm tra RED và USE; lần theo trace/dependency; so sánh instance tốt và xấu; rồi kiểm chứng giả thuyết bằng dữ liệu hoặc thử nghiệm an toàn. Tín hiệu tài nguyên giúp giải thích triệu chứng khi được đặt đúng ngữ cảnh. Cách tiếp cận này giúp cảnh báo phản ánh tác động thật, đồng thời cung cấp cho người trực bằng chứng cần thiết để tìm nguyên nhân và khôi phục dịch vụ.
