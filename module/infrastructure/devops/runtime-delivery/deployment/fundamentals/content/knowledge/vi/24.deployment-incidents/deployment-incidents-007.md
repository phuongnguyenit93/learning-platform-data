# Thiếu tài nguyên, vượt hạn mức và lỗi chỉ xuất hiện khi có tải

## 1. Vì sao lỗi chỉ xuất hiện khi hệ thống chịu tải?

Một ứng dụng có thể khởi động thành công, vượt health check và xử lý tốt vài request thử nghiệm nhưng vẫn thất bại khi nhận lưu lượng production. Khi số request đồng thời tăng, CPU có thể bị throttling, memory vượt giới hạn, connection pool cạn, queue tích tụ hoặc dịch vụ phụ thuộc từ chối request do quota. Các lỗi này thường không xuất hiện trong kiểm tra đơn giản vì tải chưa đủ lớn hoặc chưa kéo dài đủ lâu.

Sự cố thiếu tài nguyên (resource exhaustion) xảy ra khi một thành phần cần nhiều tài nguyên hơn mức có thể cấp hoặc sử dụng. Vượt hạn mức (quota/rate limit exhaustion) xảy ra khi hệ thống chạm giới hạn được đặt bởi nền tảng, tài khoản, tenant, dịch vụ bên ngoài hoặc chính sách vận hành. Lỗi chỉ xuất hiện khi có tải (load-induced failure) có thể là kết quả của cả hai, hoặc do tương tác giữa concurrency, timeout, retry và dependency.

Ví dụ, orders-api có thể xử lý 100 request/giây trong staging. Khi production tăng lên 1.500 request/giây, số request đồng thời tăng làm connection pool database đạt giới hạn. Request bắt đầu chờ lấy connection, latency tăng, client timeout rồi retry. Retry làm số request tăng thêm, khiến pool càng thiếu. Hệ thống có thể chuyển từ chậm sang lỗi hàng loạt dù CPU vẫn chưa đạt 100%.

Sự cố kiểu này cần được điều tra theo toàn bộ đường đi của công việc, không chỉ CPU và memory của ứng dụng. Cần xem cả gateway, service, runtime, node, database, cache, broker, API ngoài, quota và các giới hạn logic.

Bài học này tập trung vào cách nhận diện và xử lý:

- Thiếu CPU, memory, disk, ephemeral storage, network và file descriptor.
- Hết connection, thread, worker slot, queue capacity hoặc concurrency.
- Vượt quota của cluster, namespace, cloud account, API provider hoặc tenant.
- Autoscaling không theo kịp tốc độ tăng tải hoặc bị chặn bởi quota.
- Rolling deployment làm tăng tạm thời số replica và nhu cầu tài nguyên.
- Retry storm, queue backlog và dependency saturation.
- Lỗi chỉ xuất hiện ở traffic peak, batch window hoặc một cohort cụ thể.
- Thiếu capacity headroom, load test không đại diện và ngưỡng cảnh báo không phù hợp.

## 2. Phân biệt resource capacity, quota, rate limit và concurrency limit

Các giới hạn có liên quan nhưng không giống nhau. Phân loại đúng giúp chọn biện pháp xử lý phù hợp.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Resource capacity | Năng lực vật lý hoặc logic có thể cung cấp | CPU core, RAM, disk IOPS, network bandwidth |
| Resource request/reservation | Mức tài nguyên workload yêu cầu hoặc được bảo đảm | Pod request 500m CPU và 1 GiB memory |
| Resource limit | Mức tối đa workload được phép sử dụng | Container memory limit 2 GiB |
| Quota | Hạn mức tổng theo account, project, namespace hoặc resource type | Tối đa 100 Pod hoặc 20 load balancer |
| Rate limit | Số thao tác được phép trong một khoảng thời gian | 500 API calls/phút |
| Concurrency limit | Số thao tác đang chạy đồng thời tối đa | 40 request hoặc 10 worker job |
| Admission limit | Điều kiện chấp nhận tài nguyên mới vào nền tảng | Namespace hết quota nên Pod mới bị từ chối |
| Service capacity | Lượng công việc service có thể xử lý mà vẫn đạt mục tiêu | 1.000 request/giây ở p95 dưới 200 ms |

Capacity thường là giới hạn của tài nguyên hoặc năng lực xử lý. Quota là chính sách giới hạn quyền sử dụng capacity. Rate limit giới hạn tốc độ yêu cầu. Concurrency limit giới hạn số việc đang thực thi tại một thời điểm.

Một service có thể còn CPU nhưng vẫn vượt quota API ngoài. Cluster có thể còn tổng RAM nhưng namespace đã hết quota. API gateway có thể còn capacity nhưng tenant đã chạm rate limit. Worker có thể có đủ CPU nhưng concurrency bị giới hạn vì database chỉ cho phép một số connection nhất định.

### Hard limit và soft limit

Hard limit được thực thi cứng: request vượt mức bị từ chối, process bị kill hoặc resource không được cấp. Soft limit có thể là ngưỡng cảnh báo hoặc mức sử dụng có thể vượt trong thời gian ngắn. Cần biết nền tảng đang áp dụng loại nào và hành vi khi vượt ngưỡng.

Không nên coi một soft limit là capacity có thể sử dụng vô thời hạn. Nếu vượt ngưỡng kéo dài, hệ thống có thể bị throttling, eviction hoặc chi phí tăng nhanh.

## 3. Xây dựng mô hình capacity theo đường đi của request

Capacity của hệ thống phụ thuộc vào thành phần giới hạn đầu tiên trên đường đi của request hoặc công việc. Tăng CPU cho ứng dụng không giúp nếu database connection pool đã đầy hoặc API ngoài đang trả 429.

Một request có thể đi qua:

1. Client hoặc edge gateway.
2. Load balancer, ingress hoặc API gateway.
3. Application instance và runtime.
4. Thread pool, event loop hoặc connection pool.
5. Database, cache, message broker hoặc object storage.
6. Dịch vụ bên ngoài.
7. Worker xử lý bất đồng bộ và hệ thống lưu kết quả.

Với mỗi bước, xác định:

- Giới hạn concurrency hoặc throughput.
- Resource request/limit và quota.
- Queue hoặc buffer có thể tích tụ.
- Timeout, retry và backpressure.
- Metric thể hiện saturation.
- Hành vi khi quá tải: queue, reject, shed load hay degrade.
- Khả năng scale và thời gian để có thêm capacity.

### Bottleneck và capacity tổng thể

Nếu một request cần gọi tuần tự ba dependency, throughput của toàn luồng bị giới hạn bởi dependency có năng lực thấp nhất hoặc bởi tổng thời gian xử lý. Nếu gọi song song, throughput và latency còn phụ thuộc concurrency, fan-out và giới hạn của từng dependency.

Ví dụ service có thể xử lý 2.000 request/giây nhưng database chỉ chịu được 800 query/giây. Nếu mỗi request tạo hai query, mức request an toàn lý thuyết thấp hơn nhiều so với năng lực riêng của service. Cần đo calls per operation thay vì chỉ đo request rate.

Capacity phải được xác minh trong điều kiện thực tế: payload size, query mix, cache hit ratio, số dependency call, TLS, logging và background jobs đều ảnh hưởng.

## 4. CPU exhaustion và throttling

CPU có thể trở thành bottleneck khi số request đồng thời, thuật toán tốn CPU, serialization, compression, cryptography hoặc garbage collection tăng. Trong container, CPU limit có thể làm workload bị throttling dù node vẫn còn CPU.

Các dấu hiệu:

- CPU usage liên tục gần giới hạn.
- CPU throttled time hoặc throttled periods tăng.
- Request queue hoặc event loop lag tăng.
- p95/p99 latency tăng cùng với throughput chững lại.
- Autoscaler tăng replica nhưng mỗi replica vẫn bị giới hạn quá thấp.
- Một số instance nóng hơn các instance khác do traffic phân phối lệch.

### CPU usage và CPU throttling

CPU usage cho biết mức CPU đã tiêu thụ. CPU throttling cho biết container bị giới hạn không được chạy dù còn công việc cần xử lý. Chỉ nhìn phần trăm CPU trung bình có thể bỏ qua throttling theo thời gian ngắn nhưng gây tail latency.

Kiểm tra cả container, node và process. Nếu node CPU bão hòa, thêm Pod có thể không giúp vì scheduler không tìm được CPU. Nếu node còn CPU nhưng container bị limit thấp, có thể điều chỉnh limit sau khi đánh giá fairness và tác động lên workload khác.

### Cách giảm thiểu

- Tối ưu code path, serialization, query và thuật toán.
- Xác định CPU request/limit dựa trên load test.
- Scale ngang khi workload có thể phân tán.
- Giảm concurrency nếu mỗi request tạo quá nhiều CPU work.
- Giới hạn tác vụ nền và batch khi traffic tương tác tăng.
- Kiểm tra traffic skew và noisy neighbor.
- Dùng profiling để tìm hàm tốn CPU thay vì chỉ tăng limit.

Không tăng CPU limit một cách mù quáng. Nếu node không có headroom, limit cao hơn có thể làm các workload khác bị ảnh hưởng hoặc khiến Pod không được schedule.

## 5. Memory pressure, leak và OOM

Memory exhaustion có thể làm process bị kill, container restart, node eviction hoặc garbage collector hoạt động quá mức. Memory pressure đôi khi xuất hiện chỉ sau vài giờ vì leak, cache tăng không giới hạn hoặc queue giữ payload trong bộ nhớ.

Theo dõi:

- Working set và resident memory.
- Heap used, heap committed và garbage collection.
- Native/direct buffer và memory ngoài heap.
- Container limit và memory headroom.
- OOM kill, restart count và exit reason.
- Page fault, swap và node memory pressure.
- Cache size, eviction và object retention.
- Memory theo version và theo từng replica.

### Phân biệt memory leak và workload growth

Memory tăng không nhất thiết là leak. Traffic, cache warm-up hoặc batch lớn có thể làm memory tăng theo tải. Leak thường biểu hiện xu hướng memory không trở về mức ổn định sau khi tải giảm hoặc sau các chu kỳ xử lý. Cần quan sát theo thời gian và tương quan với số request, số object, queue depth và GC.

### Giảm thiểu

- Giới hạn cache và queue buffer.
- Giảm batch size hoặc concurrency.
- Tối ưu object lifetime và streaming thay vì nạp toàn bộ payload.
- Điều chỉnh heap trong giới hạn container.
- Tách workload có memory profile khác nhau.
- Scale ngang nếu state và workload cho phép.
- Xác định memory request đủ để scheduler đặt Pod trên node phù hợp.

Nếu OOM xảy ra sau deploy, so sánh heap/native memory, payload và object allocation giữa phiên bản cũ và mới. Rollback có thể giảm memory nhưng cần xác minh dữ liệu và dependency vẫn tương thích.

## 6. Storage, ephemeral storage và inode

Storage có nhiều giới hạn khác nhau: dung lượng, IOPS, throughput, latency, queue depth và inode. Một container có thể bị eviction do ephemeral storage đầy dù persistent volume còn dung lượng.

Các nguồn sử dụng storage:

- Container writable layer.
- Log file và temporary file.
- Cache và file upload tạm.
- Package/artifact download.
- Database data, WAL hoặc transaction log.
- Persistent volume và snapshot.
- Container image cache trên node.

Theo dõi dung lượng đã dùng, tốc độ tăng, inode, I/O latency, IOPS, queue depth và disk error. Log tăng nhanh hoặc file tạm không được dọn có thể gây lỗi chỉ khi tải lớn.

### Dung lượng và I/O capacity

Disk còn 40% dung lượng không có nghĩa I/O còn đủ năng lực. Khi IOPS hoặc throughput đạt trần, query và file operation có thể chậm dù volume chưa đầy. Ngược lại, I/O thấp nhưng dung lượng sắp cạn cũng có thể làm ứng dụng không ghi được.

### Giảm thiểu

- Thiết lập log rotation và retention.
- Dọn file tạm theo lifecycle an toàn.
- Đặt ephemeral storage request/limit phù hợp.
- Dùng storage class và volume có IOPS/throughput phù hợp.
- Giảm write amplification và batch I/O.
- Theo dõi WAL/log growth và dung lượng snapshot.
- Kiểm tra inode và file descriptor, không chỉ dung lượng byte.

Không xóa file dữ liệu hoặc log tùy tiện trong incident. Xác định owner và tác động trước khi dọn; ưu tiên mở rộng dung lượng hoặc áp dụng retention đã định.

## 7. Network, connection và file descriptor exhaustion

Network bottleneck có thể đến từ bandwidth, packet loss, retransmission, NAT/conntrack limit, ephemeral port exhaustion, DNS, TLS handshake hoặc số socket mở quá lớn.

Các dấu hiệu:

- Connection timeout hoặc reset tăng.
- Retransmission và packet loss tăng.
- DNS lookup chậm hoặc thất bại.
- Socket ở trạng thái TIME_WAIT hoặc connection count tăng bất thường.
- NAT gateway hoặc conntrack table gần giới hạn.
- TLS handshake latency tăng.
- Network throughput chạm trần hoặc traffic lệch một interface.

### Connection lifecycle

Connection không được tái sử dụng có thể tạo quá nhiều handshake và socket. Keep-alive hoặc connection pooling giảm overhead nhưng pool quá lớn có thể làm dependency quá tải. Cần đặt giới hạn connection, idle timeout, max lifetime và kiểm tra cleanup.

File descriptor limit cũng giới hạn socket, file và pipe mà process có thể mở. Khi cạn, ứng dụng có thể báo lỗi mở file hoặc tạo socket dù CPU/RAM vẫn còn.

### Giảm thiểu

- Dùng connection reuse và pool có giới hạn.
- Đặt timeout connect/read/write rõ ràng.
- Giới hạn concurrent outbound request.
- Kiểm tra NAT, conntrack và ephemeral port capacity.
- Giám sát DNS và TLS.
- Điều chỉnh file descriptor limit theo workload và host policy.
- Tránh tăng pool size mà không xem capacity của dependency.

## 8. Connection pool, thread pool và concurrency limits

Một service có thể có đủ CPU nhưng không xử lý được thêm request vì pool đã đầy. Connection pool database, HTTP client pool, thread pool, worker concurrency và event loop đều là tài nguyên logic có giới hạn.

Các metric nên theo dõi:

- Active, idle và maximum connections.
- Pending waiters và pool acquisition latency.
- Connection timeout và rejected acquisition.
- Active/queued/blocked threads.
- In-flight request count.
- Worker active slots và pending jobs.
- Event loop lag.
- Semaphore permits và rate limiter rejection.

### Pool saturation

Nếu connection pool có 50 connection và tất cả đều đang bận, request mới phải chờ. Khi thời gian chờ vượt timeout, request thất bại. Tăng pool lên 200 có thể chỉ chuyển bottleneck sang database, nơi phải xử lý nhiều query đồng thời hơn.

Chọn pool size theo tổng capacity của dependency và số replica. Nếu mỗi replica có pool tối đa 50 và có 20 replica, database có thể nhận tối đa 1.000 connection từ service này. Cần tính tổng fleet, không chỉ cấu hình một instance.

### Little's Law

Định luật Little mô tả mối quan hệ giữa số công việc đang ở trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó L là số request trung bình đang ở trong hệ thống, \(\lambda\) là arrival rate trung bình và W là thời gian trung bình một request ở trong hệ thống.

Nếu service nhận 500 request/giây và thời gian xử lý trung bình là 0,2 giây, số request in-flight trung bình xấp xỉ 100. Nếu latency tăng lên 1 giây trong khi arrival rate không đổi, số request in-flight có thể tăng lên khoảng 500. Điều này giải thích vì sao latency tăng có thể làm memory, connection và thread pressure tăng theo.

Định luật này áp dụng cho hệ thống ổn định trong khoảng đo phù hợp. Không dùng nó như dự báo chính xác khi tải thay đổi đột ngột hoặc queue chưa ổn định.

## 9. Queue backlog và worker saturation

Trong hệ thống bất đồng bộ, API có thể trả thành công sau khi enqueue message nhưng worker không xử lý kịp. Queue depth và oldest message age tăng dần; cuối cùng dữ liệu hoặc tác vụ đến muộn hơn cam kết nghiệp vụ.

Theo dõi:

- Enqueue rate và consume rate.
- Queue depth và oldest message age.
- Consumer lag và processing latency.
- Worker concurrency và utilization.
- Retry rate, retry delay và dead-letter count.
- Message size và thời gian xử lý.
- Số partition/consumer và phân bố tải.

### Arrival rate lớn hơn service rate

Nếu producer gửi 1.000 message/giây nhưng consumer chỉ xử lý 700 message/giây, backlog tăng khoảng 300 message/giây khi các điều kiện khác không đổi. Tăng worker concurrency có thể giúp nếu bottleneck là worker capacity, nhưng có thể làm database hoặc API downstream quá tải.

### Poison message và retry loop

Một message lỗi liên tục có thể được retry nhiều lần và chiếm worker slot. Retry không có backoff hoặc giới hạn có thể tạo vòng lặp tải. Dùng retry có giới hạn, exponential backoff với jitter, dead-letter queue và quy trình replay có kiểm soát.

Không xóa backlog để làm dashboard xanh. Cần xác định message nào lỗi, tác động dữ liệu và cách replay an toàn.

## 10. Quota và rate limit ở nền tảng hoặc dịch vụ bên ngoài

Quota có thể áp dụng theo account, project, region, namespace, tenant hoặc loại tài nguyên. Rate limit thường áp dụng theo API key, user, IP, client hoặc endpoint.

Ví dụ:

- Cloud account đạt quota số VM hoặc IP public.
- Namespace hết quota CPU/memory requests hoặc số Pod.
- Registry giới hạn pull request hoặc băng thông.
- API payment provider trả 429 khi vượt request/minute.
- Database đạt giới hạn connection hoặc transaction.
- Tenant vượt quota lưu trữ hoặc số tác vụ đồng thời.
- Certificate authority giới hạn số lần cấp certificate.
- Load balancer hoặc gateway đạt quota resource.

### Nhận diện quota exhaustion

Dấu hiệu có thể gồm mã lỗi 429, 403 hoặc lỗi provider-specific; thông báo quota exceeded; resource creation bị từ chối; autoscaler không thể tạo node; hoặc API trả retry-after.

Cần ghi lại quota name, scope, current usage, limit, reset window và request ID của provider. Không suy luận quota chỉ từ HTTP status vì một số provider dùng mã khác nhau cho policy, authentication hoặc capacity.

### Xử lý rate limit

- Tôn trọng Retry-After hoặc thông tin reset window.
- Dùng token bucket/leaky bucket hoặc client-side limiter khi phù hợp.
- Giảm concurrency và request rate.
- Cache hoặc batch request nếu contract cho phép.
- Ưu tiên request quan trọng, shed tải không thiết yếu.
- Tránh retry đồng loạt khi quota vừa reset.
- Xin tăng quota trước đợt traffic hoặc rollout đã dự báo.

Nếu quota là hard limit, scale thêm replica có thể làm số request vượt quota nhanh hơn. Cần tính tổng traffic toàn fleet và giới hạn client-side theo budget chung.

## 11. Autoscaling và giới hạn của scale-out

Autoscaling tăng hoặc giảm số instance theo metric như CPU, memory, request rate hoặc queue depth. Nhưng autoscaling không tạo capacity tức thời và có thể bị giới hạn bởi quota, node capacity, image pull hoặc thời gian startup.

Các yếu tố cần xem:

- Scale-up delay và thời gian scheduling.
- Pod pending do thiếu CPU/memory trên node.
- Cluster autoscaler bị chặn bởi quota VM/IP hoặc subnet.
- Image pull và startup time.
- Readiness delay trước khi instance nhận traffic.
- Metric trễ hoặc target utilization sai.
- Max replica limit quá thấp.
- HPA tăng replica nhưng database pool/connection tổng vượt capacity.
- Scale-down quá nhanh làm request dài bị gián đoạn.

### Scale theo đúng bottleneck

CPU-based scaling không giải quyết được queue backlog nếu worker bị giới hạn bởi downstream rate limit. Request-rate scaling có thể làm tăng database load vượt khả năng. Queue-depth scaling có thể tạo quá nhiều worker cùng lúc.

Chọn metric scale gần với bottleneck và đặt max concurrency phù hợp. Có thể kết hợp nhiều tín hiệu, ví dụ queue oldest age và worker utilization, đồng thời đặt giới hạn tổng số worker theo capacity database.

### Warm capacity và headroom

Nếu cần scale nhanh, duy trì một mức capacity dự phòng hoặc pre-scale trước traffic peak. Headroom phải được tính theo cả tài nguyên node, quota cloud, IP/subnet, load balancer, database connection và dependency quota.

Không nên dựa hoàn toàn vào autoscaling để xử lý một đợt tăng tải đột ngột nếu thời gian khởi động dài hơn thời gian hệ thống có thể chịu backlog.

## 12. Capacity trong rolling deployment và surge

Rolling deployment thường chạy đồng thời replica cũ và mới trong một giai đoạn. Điều này làm nhu cầu tài nguyên tăng tạm thời, nhất là khi cấu hình maxSurge cho phép tạo thêm Pod trước khi xóa Pod cũ.

Cần tính:

- Replica hiện tại và replica tối đa trong rollout.
- CPU/memory requests và limits của cả hai phiên bản.
- Node capacity và scheduling constraints.
- Image cache và network pull bandwidth.
- Readiness/startup duration.
- Database connections từ cả hai fleet.
- Queue consumers hoặc scheduled jobs chạy song song.
- Pod disruption budget và capacity cho node drain.

Ví dụ deployment có 20 replica, mỗi replica request 1 CPU và 2 GiB RAM. Nếu rollout cho phép thêm 25% replica, cần capacity cho khoảng 25 replica trong giai đoạn surge, tức 25 CPU và 50 GiB RAM theo requests, chưa tính daemonset và workload khác.

### Rollout bị kẹt vì capacity

Pod mới có thể ở Pending vì không đủ CPU/memory, quota hoặc node affinity. Controller có thể chờ mãi trong khi Pod cũ chưa bị thay thế. Cần phân biệt rollout failure do ứng dụng không healthy với rollout không thể schedule do thiếu capacity.

### Tránh tự gây quá tải

- Tính surge capacity trước release.
- Chọn maxSurge/maxUnavailable phù hợp.
- Giới hạn rollout song song giữa nhiều service.
- Điều phối node drain và deployment window.
- Theo dõi database/queue load từ hai phiên bản.
- Pre-pull image nếu image lớn và registry có quota.
- Xác minh autoscaler có thể mở rộng trước khi rollout.

## 13. Retry storm, timeout và cascading failure

Khi dependency chậm, client thường timeout và retry. Nếu nhiều client retry cùng lúc, tải có thể tăng mạnh đúng lúc dependency đang yếu nhất. Đây là retry storm và có thể gây cascading failure.

Một chuỗi thường gặp:

1. Database chậm làm request latency tăng.
2. Client timeout trước khi server hoàn tất.
3. Client retry tạo request mới.
4. Server vẫn xử lý request cũ hoặc đã ghi side effect.
5. Số request đồng thời và connection tăng.
6. Database càng quá tải, error rate và timeout tiếp tục tăng.

### Thiết kế retry an toàn

- Chỉ retry lỗi tạm thời và thao tác có thể retry an toàn.
- Dùng exponential backoff và jitter.
- Giới hạn số lần retry và tổng retry budget.
- Tôn trọng Retry-After.
- Dùng idempotency key cho thao tác ghi.
- Đặt timeout tổng thể và timeout theo từng dependency.
- Không retry đồng thời ở mọi tầng nếu đã có retry ở tầng khác.
- Dùng circuit breaker hoặc load shedding khi dependency không thể phục vụ.

### Timeout phải phù hợp với deadline

Nếu gateway timeout sau 2 giây nhưng ứng dụng tiếp tục xử lý 30 giây, server có thể tiếp tục giữ thread và connection cho request mà client đã bỏ. Timeout cần được truyền theo deadline hoặc được phối hợp giữa các tầng.

Timeout quá dài giữ tài nguyên lâu; timeout quá ngắn tạo retry và lỗi giả. Chọn timeout dựa trên latency distribution, SLO và dependency contract.

## 14. Load shedding, backpressure và graceful degradation

Khi hệ thống không thể phục vụ mọi request, cố gắng nhận tất cả có thể khiến toàn bộ service sụp đổ. Load shedding từ chối sớm một phần công việc để giữ khả năng phục vụ các request quan trọng. Backpressure làm chậm producer hoặc hạn chế lượng công việc đi vào consumer. Graceful degradation giảm tính năng không thiết yếu để bảo vệ luồng chính.

Các kỹ thuật:

- Giới hạn concurrent request hoặc in-flight work.
- Queue có capacity và từ chối khi đầy.
- Ưu tiên critical path và tenant theo policy.
- Tắt tác vụ nền hoặc tính năng tùy chọn.
- Cache response hoặc dữ liệu đọc khi phù hợp.
- Giảm payload hoặc bỏ bước xử lý không thiết yếu.
- Áp dụng admission control trước khi cấp resource.
- Trả 429/503 kèm Retry-After khi có thể retry an toàn.

### Không tạo hàng đợi vô hạn

Queue không giới hạn chỉ chuyển overload thành memory/disk exhaustion và latency rất lớn. Đặt maximum depth, message age và retention. Khi đầy, phải có hành vi rõ ràng: reject, dead-letter, shed hoặc giảm producer rate.

### Ưu tiên công việc

Trong incident, có thể giữ request đăng nhập hoặc thanh toán và giảm tải báo cáo, export hoặc batch. Quy tắc ưu tiên phải được thiết kế trước, tránh để một tenant hoặc loại công việc chiếm hết capacity.

## 15. Lỗi chỉ xuất hiện ở traffic peak hoặc workload đặc biệt

Không phải mọi sự cố tải đều xảy ra khi tổng request rate cao. Một số lỗi phụ thuộc vào mix request, payload, tenant hoặc thời điểm.

Ví dụ:

- Một endpoint báo cáo chạy query nặng nhưng chỉ được gọi vào cuối ngày.
- Payload lớn làm memory tăng đột biến.
- Một tenant có dữ liệu lớn tạo hot partition.
- Batch job chạy trùng giờ với traffic tương tác.
- Cache cold sau deploy làm database QPS tăng.
- Token/certificate refresh đồng loạt tạo spike.
- Cron job bị chạy lại sau outage và tạo backlog.
- Một vùng nhận traffic lệch do failover.
- Một tính năng mới làm tăng fan-out đến dependency.

Cần phân tích theo operation, payload class, tenant tier, region, time window và workload type. Không dùng ID cá nhân hoặc order ID làm metric label; dùng nhóm đã chuẩn hóa và log/trace có kiểm soát để điều tra chi tiết.

### Cache warm-up và cold start

Sau deploy, restart hoặc scale-out, cache có thể rỗng. Nếu toàn bộ replica mới cùng tải dữ liệu, database có thể nhận spike. Có thể pre-warm cache, stagger startup, giới hạn warm-up concurrency và theo dõi cache hit ratio.

### Batch và cron

Batch job có thể tạo tải lớn trong thời gian ngắn. Cần giới hạn batch size, concurrency, thời gian chạy và ưu tiên so với request tương tác. Job cần checkpoint và khả năng resume để không tạo lại toàn bộ tải sau khi thất bại.

## 16. Capacity planning và headroom

Capacity planning ước lượng tài nguyên và throughput cần thiết cho tải dự kiến, gồm tải bình thường, peak, burst, rollout surge và tình huống một phần hạ tầng mất khả năng phục vụ.

Các đầu vào:

- Traffic trung bình, peak và tăng trưởng dự kiến.
- Request mix, payload size và calls per operation.
- Latency SLO và concurrency.
- CPU/memory per request hoặc per worker.
- Database query rate và connection budget.
- Queue arrival/service rate.
- External API quota.
- Replica count và resource requests.
- Thời gian scale-up và image/startup.
- Failure scenario như mất một zone hoặc node pool.

### Headroom

Headroom là phần capacity còn dư sau khi phục vụ tải hiện tại. Không có một tỷ lệ headroom đúng cho mọi hệ thống. Service stateless có thể scale nhanh và có quota rộng; database hoặc dịch vụ ngoài có thể scale chậm hoặc giới hạn cứng.

Đặt headroom dựa trên:

- Biến động traffic và burst duration.
- Thời gian cần để scale hoặc xin quota.
- Mức suy giảm chấp nhận được khi mất node/zone.
- Nhu cầu surge trong rolling deployment.
- Khả năng dependency chịu tải đồng thời.
- Chi phí duy trì capacity nhàn rỗi.

Không dùng utilization thấp làm mục tiêu duy nhất. Hệ thống tối ưu 95-100% utilization có thể rất hiệu quả về chi phí nhưng ít khả năng hấp thụ burst và thường có tail latency cao.

### Dự báo và kiểm tra lại

Capacity model cần được cập nhật sau thay đổi code, traffic mix, dependency, instance type hoặc quota. So sánh dự báo với production telemetry để hiệu chỉnh. Ghi rõ giả định và giới hạn, không coi số liệu staging là đại diện nếu cấu hình hoặc dữ liệu khác production.

## 17. Load testing, stress testing, spike testing và soak testing

Kiểm thử tải giúp phát hiện bottleneck trước production. Mỗi loại test trả lời câu hỏi khác nhau.

| Loại test | Mục tiêu | Ví dụ |
|---|---|---|
| Load test | Kiểm tra tải dự kiến trong điều kiện bình thường/peak | 1.000 request/giây trong 30 phút |
| Stress test | Tìm điểm hệ thống bắt đầu suy giảm hoặc thất bại | Tăng tải đến khi latency/error vượt ngưỡng |
| Spike test | Kiểm tra phản ứng với tăng tải đột ngột | Từ 200 lên 2.000 request/giây trong vài giây |
| Soak test | Phát hiện leak, tích tụ queue hoặc suy giảm kéo dài | Duy trì 70% peak trong nhiều giờ |
| Capacity test | Đo năng lực tối đa trong SLO đã định | Tìm throughput tối đa với p95 dưới mục tiêu |
| Failover/load test | Xác minh tải khi một phần hạ tầng mất | Chạy peak khi một zone bị loại |

### Thiết kế workload đại diện

Load test cần mô phỏng request mix, payload, cache state, concurrency, think time, authentication, dependency và background jobs. Một bài test chỉ gọi health endpoint không đại diện cho nghiệp vụ thực tế.

Tăng tải theo bậc để nhận diện điểm bão hòa. Ghi throughput, latency percentiles, error rate, resource utilization, queue wait, dependency metrics và quota response. Chạy đủ lâu để cache, GC, connection pool và batch behavior thể hiện.

### Kiểm soát tác động

Không chạy stress test vào production hoặc dependency dùng chung nếu chưa có phê duyệt và giới hạn. Dùng dữ liệu thử nghiệm, tenant riêng và sandbox phù hợp. Kiểm tra load generator không trở thành bottleneck; nhiều test chỉ đo năng lực của chính generator.

### Kiểm thử autoscaling

Đo thời gian từ lúc metric vượt target đến khi replica/node mới ready và nhận traffic. Kiểm tra quota, image pull, scheduling, startup, warm-up và scale-down. Autoscaler chỉ hữu ích nếu capacity mới đến trước khi backlog hoặc error budget bị tiêu thụ quá mức.

## 18. Observability cho resource và quota exhaustion

Dashboard cần nối tín hiệu người dùng với tài nguyên và giới hạn nền tảng.

Các panel quan trọng:

| Lớp | Metric |
|---|---|
| User impact | Error rate, p95/p99 latency, successful operations |
| Traffic | Request rate, concurrency, payload, traffic distribution |
| Application | In-flight, thread/worker pool, event loop lag, retry |
| CPU/memory | Usage, throttling, working set, GC, OOM/restart |
| Storage | Free space, inode, IOPS, latency, queue depth |
| Network | Throughput, packet loss, retransmission, connection count |
| Dependency | DB connections/query latency, cache, broker lag, API 429 |
| Platform | Pending Pod, quota usage, node allocatable, autoscaler events |
| Deployment | Surge replica, rollout progress, image pull, startup time |

### Cảnh báo theo ngưỡng và xu hướng

Cảnh báo khi quota usage tiến gần giới hạn, không đợi tới lúc request bị từ chối. Có thể dùng ngưỡng phần trăm kết hợp tốc độ tăng và thời gian dự kiến chạm limit. Với disk, dự báo thời gian tới khi đầy hữu ích hơn chỉ báo 80% cố định.

Với quota có reset window, hiển thị current usage, limit, reset time và scope. Với autoscaler, cảnh báo Pod Pending, node scale failure và quota error.

### Cardinality và freshness

Dùng labels có cardinality giới hạn như service, environment, version, region, route template và dependency name. Không dùng request ID hoặc tenant ID tùy ý làm metric label. Nếu metric collector mất dữ liệu, trạng thái cần là UNKNOWN; giá trị cũ không được xem như trạng thái hiện tại.

## 19. Quy trình ứng phó sự cố thiếu tài nguyên hoặc vượt quota

Khi sự cố xảy ra, ưu tiên giảm tác động và giữ bằng chứng. Không bắt đầu bằng việc tăng mọi limit vì có thể làm hệ thống khác bị quá tải.

Quy trình gợi ý:

1. Xác nhận user impact: error rate, latency, traffic và business failure.
2. Xác định phạm vi: service, region, tenant, endpoint, worker hoặc dependency.
3. Kiểm tra thời điểm bắt đầu và release/config change gần nhất.
4. Phân loại resource exhaustion, quota/rate limit, concurrency hoặc lỗi khác.
5. Kiểm tra saturation, quota usage, pending resource và provider error.
6. Áp dụng containment: hold rollout, giảm traffic, load shed hoặc tắt tính năng tùy chọn.
7. Giảm retry/concurrency nếu đang khuếch đại tải.
8. Khôi phục capacity hoặc quota theo đúng dependency và policy.
9. Xác minh service phục hồi bằng synthetic checks và metric.
10. Ghi incident timeline, nguyên nhân, hành động, owner và follow-up.

### Containment trước khi scale

Nếu database đã bão hòa, scale thêm application replica có thể làm tình trạng tệ hơn. Giảm concurrency, giới hạn pool hoặc tạm dừng batch có thể giúp database phục hồi. Nếu namespace hết quota do Pod phụ, cần xác định workload nào có thể giảm hoặc dọn theo policy trước khi xin tăng quota.

### Chọn hành động theo loại sự cố

| Sự cố | Hành động ngắn hạn | Hướng xử lý lâu dài |
|---|---|---|
| CPU throttling | Giảm tải hoặc tăng capacity node nếu có | Tối ưu code và điều chỉnh request/limit |
| OOM | Giảm batch/concurrency, tăng memory nếu capacity cho phép | Sửa leak, giới hạn cache và payload |
| DB pool exhausted | Giảm request concurrency và retry | Tối ưu query, pool budget và database capacity |
| Queue backlog | Throttle producer hoặc scale worker có kiểm soát | Điều chỉnh service rate và dead-letter handling |
| API quota 429 | Tôn trọng Retry-After, giảm rate | Xin quota, cache/batch và client-side limiter |
| Pod Pending | Giảm surge hoặc bổ sung node/quota | Capacity plan và scheduling review |
| Disk full | Áp dụng retention đã duyệt hoặc mở rộng volume | Log lifecycle, storage forecast và alert |
| Network/FD exhausted | Giảm connection churn và concurrency | Pooling, network capacity và descriptor budget |

## 20. Rollout, rollback và capacity guardrails

Deployment có thể làm tăng tải ngay cả khi traffic người dùng không đổi. Hai phiên bản cùng chạy, cache cold, migration, image pull và worker overlap đều tiêu thụ capacity. Vì vậy, pre-deployment checks nên xác minh capacity cho cả rollout và trạng thái phục vụ.

Guardrails cần xác định:

- Maximum surge replica và tổng resource request trong rollout.
- Maximum rollout concurrency giữa service.
- Database connection budget cho cả fleet cũ và mới.
- Worker concurrency và queue threshold.
- API quota budget cho canary và production traffic.
- Headroom node, IP, storage và load balancer.
- Stop threshold về error rate, latency, saturation và quota.
- Điều kiện giảm traffic hoặc dừng rollout.
- Rollback capacity và tài nguyên cần để chạy phiên bản cũ song song.

### Rollback cũng cần capacity

Rollback có thể cần tạo lại replica cũ, pull image cũ, warm cache hoặc chạy lại worker. Nếu cluster đang cạn capacity, rollback có thể không schedule được. Giữ đủ capacity dự phòng và bảo đảm artifact cũ còn trong registry là một phần của recovery plan.

### Không rollback mù quáng khi dependency đã bão hòa

Nếu sự cố là database quá tải do traffic, rollback app có thể không giải quyết nếu traffic và query volume không đổi. Nếu phiên bản mới làm tăng calls per request, rollback có thể giảm tải; cần xác minh metric trước và sau. Trong incident, có thể hold rollout, giảm concurrency và sau đó quyết định rollback hoặc forward-fix.

## 21. Ví dụ: lỗi chỉ xuất hiện khi traffic tăng sau canary

Một nhóm triển khai catalog-api phiên bản 7.5.0. Smoke test và readiness đều đạt. Canary nhận 10% traffic, sau đó p99 latency tăng từ 350 ms lên 1,4 giây. Error rate tăng và database connection pool wait bắt đầu xuất hiện.

Telemetry cho thấy:

- Request rate tổng ổn định.
- Phiên bản 7.5.0 tạo trung bình nhiều query hơn trên mỗi request.
- Connection pool của mỗi replica gần đầy.
- Database connection count toàn fleet tăng vì rolling update chạy đồng thời nhiều replica.
- Retry từ gateway làm số attempt tăng thêm.
- CPU application vẫn dưới 60%, nên CPU không phải bottleneck đầu tiên.

Nhóm giữ traffic canary ở 10%, dừng mở rộng rollout, giảm concurrency và giới hạn retry. Sau khi database ổn định, nhóm xác minh query mới, điều chỉnh truy vấn và kiểm thử tải ở môi trường đại diện.

| Tín hiệu | Trước deploy | Canary | Diễn giải |
|---|---:|---:|---|
| p99 latency | 350 ms | 1.400 ms | Tail latency tăng mạnh |
| Error rate | 0,2% | 2,1% | Người dùng bị ảnh hưởng |
| CPU application | 45% | 58% | Chưa bão hòa CPU |
| DB pool wait p95 | 5 ms | 240 ms | Connection pool là bottleneck |
| Queries/request | 3 | 8 | Phiên bản mới tăng fan-out |
| Retry attempts | Baseline | 2,4 lần baseline | Retry đang khuếch đại tải |

Nếu phiên bản 7.4.0 còn tương thích schema và dữ liệu, nhóm có thể rollback sau khi kiểm tra preconditions. Nếu migration hoặc dữ liệu mới không tương thích, nhóm giữ traffic thấp và triển khai forward-fix. Sau khi sửa, load test cần xác nhận calls per request, pool wait và p99 trở lại ngưỡng.

Ví dụ này cho thấy lỗi chỉ xuất hiện dưới tải có thể bắt nguồn từ một thay đổi nhỏ trong dependency usage, rồi khuếch đại qua pool, retry và rollout surge. Tăng CPU hoặc thêm replica không giải quyết được bottleneck database.

## 22. Checklist phòng ngừa và xử lý resource/quota incidents

**Capacity và giới hạn:**

- [ ] Lập mô hình request path và xác định bottleneck từng tầng.
- [ ] Ghi CPU, memory, storage, network, connection, thread và worker budgets.
- [ ] Kiểm tra quota theo account, region, namespace, tenant và provider.
- [ ] Tính tổng connection/concurrency trên toàn fleet.
- [ ] Xác định hard limit, soft limit, rate limit và reset window.
- [ ] Duy trì headroom cho peak, burst, failover và rollout surge.
- [ ] Kiểm tra autoscaler max replica, node quota và thời gian scale-up.

**Trước rollout:**

- [ ] Xác minh capacity cho replica cũ và mới chạy đồng thời.
- [ ] Kiểm tra database, broker và API ngoài chịu được tải cộng thêm.
- [ ] Đặt maxSurge/maxUnavailable và rollout concurrency phù hợp.
- [ ] Xác minh image pull, startup, cache warm-up và readiness.
- [ ] Chạy load/stress/spike/soak test phù hợp với rủi ro.
- [ ] Xác định stop conditions và rollback capacity.
- [ ] Kiểm tra retry, timeout, backoff và idempotency.

**Trong incident:**

- [ ] Xác nhận user impact và đúng phạm vi.
- [ ] Phân biệt zero traffic với missing telemetry.
- [ ] Kiểm tra saturation, quota response, pending resource và dependency.
- [ ] Hold rollout hoặc giảm traffic khi cần.
- [ ] Không scale application nếu downstream đã bão hòa.
- [ ] Giới hạn retry, concurrency và queue growth.
- [ ] Khôi phục capacity/quota theo đúng scope và policy.
- [ ] Xác minh bằng metric và synthetic checks sau containment.

**Sau incident:**

- [ ] Ghi timeline, release/config revision và bằng chứng.
- [ ] Xác định root cause và yếu tố khuếch đại.
- [ ] Cập nhật capacity model và quota forecast.
- [ ] Bổ sung load test cho workload hoặc payload gây lỗi.
- [ ] Điều chỉnh alert, autoscaler và rollout guardrails.
- [ ] Theo dõi action owner và thời hạn hoàn tất.

## 23. Kết nối capacity management với độ tin cậy triển khai

Thiếu tài nguyên, vượt quota và lỗi chỉ xuất hiện khi có tải là vấn đề của toàn bộ đường đi công việc. CPU và memory chỉ là một phần; connection pool, queue, disk I/O, network, external API quota và concurrency có thể trở thành bottleneck trước khi ứng dụng chạm giới hạn phần cứng.

Một quy trình đáng tin cậy kết hợp capacity model, quota inventory, headroom, load testing và telemetry theo version. Trước rollout, cần tính cả surge capacity và tải phát sinh từ hai phiên bản cùng chạy. Trong rollout, so sánh error, latency, traffic, saturation và dependency signals theo cohort; nếu có dấu hiệu quá tải, hold traffic, giảm concurrency hoặc shed tải trước khi lỗi lan rộng.

Autoscaling chỉ hiệu quả khi có quota và capacity ở các tầng phụ thuộc. Retry cần backoff và budget; queue cần giới hạn; pool cần được tính theo tổng fleet. Sau incident, kết quả điều tra phải cập nhật capacity plan, load test, alert và rollout guardrails. Khi các giới hạn được biết trước và có hành vi quá tải rõ ràng, hệ thống có thể hấp thụ burst tốt hơn và tránh biến một bottleneck cục bộ thành sự cố diện rộng.
