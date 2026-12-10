# Giới hạn tài nguyên làm một phần hệ thống suy giảm

## Mục tiêu

Một hệ thống có thể vẫn trả lời request trong khi một phần chức năng đã suy giảm vì tài nguyên bị giới hạn. Ví dụ, CPU quota khiến worker xử lý chậm, connection pool cạn làm một số API phải chờ, disk IOPS thấp khiến ghi dữ liệu tăng latency, hoặc một tenant dùng hết quota khiến các tenant khác bị ảnh hưởng nếu tài nguyên chưa được cô lập. Service có thể chưa crash nhưng goodput giảm, queue backlog tăng và thời gian hoàn tất nghiệp vụ vượt deadline.

Giới hạn tài nguyên được đặt để bảo vệ hệ thống trước cạnh tranh và quá tải. Tuy nhiên, nếu giới hạn không phù hợp với workload hoặc các thành phần dùng chung tài nguyên mà không có isolation, một giới hạn cục bộ có thể gây suy giảm lan sang phần khác. Kiểm thử độ tin cậy cần chứng minh hệ thống phản ứng đúng khi CPU, memory, thread, connection, disk, network, queue hoặc quota chạm ngưỡng.

Bài học này thuộc chương **Tài nguyên và quá tải** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách nhận diện resource budget và saturation, phân biệt throttling với exhaustion, tìm điểm nghẽn và blast radius, thiết kế giới hạn theo chức năng/tenant, dùng bulkhead, admission control, backpressure và load shedding, rồi kiểm thử dưới resource pressure. Mục tiêu là xác minh chức năng quan trọng tiếp tục hoạt động trong capacity được định nghĩa, phần không thiết yếu suy giảm có kiểm soát và hệ thống phục hồi mà không tạo backlog hoặc lỗi dây chuyền.

## 1. Giới hạn tài nguyên và suy giảm một phần là gì?

Resource limit là giới hạn lượng tài nguyên mà một process, container, service, tenant hoặc workload được phép sử dụng. Limit có thể được áp dụng bởi runtime, operating system, orchestrator, database, broker, API provider hoặc chính ứng dụng.

Suy giảm một phần xảy ra khi một số chức năng, tenant, partition hoặc request class không còn đáp ứng mục tiêu chất lượng, trong khi các phần khác vẫn hoạt động. Ví dụ:
- API tìm kiếm chậm do CPU quota bị throttling, nhưng API đọc đơn vẫn hoạt động.
- Một worker pool đầy làm tác vụ báo cáo chờ, trong khi request thanh toán dùng pool riêng vẫn xử lý.
- Một tenant vượt rate quota và bị từ chối, nhưng tenant khác vẫn có capacity.
- Disk IOPS bị giới hạn khiến batch job chậm, còn read path dùng cache vẫn đáp ứng.
- Connection pool cho một dependency cạn, làm các operation phụ thuộc nó suy giảm.

Không phải mọi suy giảm đều là lỗi. Một hệ thống có thể chủ động từ chối chức năng ít ưu tiên để bảo vệ chức năng cốt lõi. Điều cần đánh giá là hành vi có nằm trong contract, SLO và giới hạn an toàn hay không.

### Ba trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Healthy | Tài nguyên đủ, latency và goodput trong mục tiêu | Worker xử lý nhanh hơn tốc độ message đến |
| Saturated | Tài nguyên gần hoặc đã đạt capacity, hàng đợi/latency bắt đầu tăng | Connection pool luôn đầy và wait time tăng |
| Exhausted/throttled | Yêu cầu mới bị từ chối, bị throttle hoặc không thể cấp thêm tài nguyên | Container bị OOM kill hoặc API trả 429 |

Saturation có thể xuất hiện trước exhaustion. Nếu chỉ theo dõi crash hoặc lỗi 5xx, nhóm có thể phát hiện quá muộn. Cần theo dõi pressure, wait time, queue age và goodput.

## 2. Lập bản đồ tài nguyên theo hành trình

Bắt đầu từ journey và dependency, rồi ghi tài nguyên mà từng bước tiêu thụ. Một request thường đi qua nhiều lớp và có thể giữ tài nguyên ở mỗi lớp.

Ví dụ:

~~~text
Client
  |
  v
API Gateway
  |-- connection slots
  |-- request concurrency
  |
  v
Application Service
  |-- CPU / memory
  |-- thread or event-loop slots
  |-- outbound connection pool
  |
  +------> Database
  |          |-- connection limit
  |          |-- CPU / memory
  |          |-- IOPS / storage
  |
  +------> Message Broker
  |          |-- quota / partition throughput
  |          |-- disk / network
  |
  +------> External API
             |-- rate quota
             |-- concurrent request limit
~~~

Một chức năng có thể phụ thuộc vào tài nguyên dùng chung. Ví dụ, API đọc đơn và API tìm kiếm có thể dùng chung thread pool hoặc database connection pool. Nếu search request chậm và giữ connection lâu, nó có thể làm API đọc đơn bị đói tài nguyên.

### Resource map cần ghi

- Resource name và đơn vị đo.
- Resource owner và nơi áp dụng limit.
- Hard limit, soft limit, request/reservation và current usage.
- Workload hoặc tenant tiêu thụ tài nguyên.
- Chức năng phụ thuộc.
- Pool/partition/queue dùng chung.
- Thời gian cấp phát và giải phóng.
- Metric saturation, wait và rejection.
- Hành vi khi đạt ngưỡng.
- Cách phục hồi và cleanup.

Không chỉ ghi tổng CPU hoặc memory của cluster. Cần biết resource nào được chia sẻ và phần nào bị giới hạn riêng.

## 3. Các loại tài nguyên thường gây suy giảm

### CPU và CPU quota

CPU có thể bị giới hạn theo core, quota hoặc scheduler share. Khi workload vượt mức được cấp:
- Process bị throttling.
- Event loop xử lý callback chậm.
- Heartbeat hoặc health probe bị trễ.
- Request giữ connection lâu hơn.
- Queue processing rate giảm.
- Tail latency tăng dù CPU tổng của host chưa đạt 100%.

Cần phân biệt CPU utilization thấp với CPU throttling. Một container có thể bị giới hạn quota trong khi host còn CPU rảnh.

### Memory và memory limit

Memory pressure có thể gây:
- Garbage collection thường xuyên.
- Allocation failure.
- Cache eviction.
- Swap hoặc paging.
- OOM kill.
- Process restart và warm-up lại.
- State restore chậm sau restart.

Memory usage cao không tự động là leak. Cần phân biệt heap retained, cache có giới hạn, memory committed, RSS, page cache và memory bị giữ bởi native allocation.

### Thread, worker và event loop

Thread pool hoặc worker concurrency có thể bị cạn khi:
- Dependency chậm khiến thread bị block.
- Task giữ slot lâu.
- Một queue không có giới hạn.
- Callback chạy đồng bộ quá lâu.
- Thread bị deadlock hoặc starvation.

Event-loop bị block có thể làm nhiều chức năng không liên quan cùng suy giảm dù CPU chưa cao.

### Connection và file descriptor

Connection pool, socket, file descriptor và ephemeral port đều có giới hạn. Khi cạn:
- Request phải chờ connection.
- Connection acquisition timeout tăng.
- Socket creation thất bại.
- File open lỗi.
- Một dependency chậm giữ connection quá lâu.
- Connection leak làm capacity giảm dần.

### Disk, storage và IOPS

Disk có thể bị giới hạn theo:
- Capacity và free space.
- IOPS.
- Throughput.
- Latency.
- Inode count.
- Queue depth.
- Snapshot/backup bandwidth.

Disk còn nhiều dung lượng nhưng IOPS đã bão hòa vẫn có thể làm database hoặc log writer chậm. Hết inode có thể khiến tạo file thất bại dù byte capacity còn.

### Network và conntrack

Network resource gồm bandwidth, packet rate, socket buffer, connection tracking table và số connection đồng thời. Khi quá tải:
- Packet loss/retransmission tăng.
- Tail latency tăng.
- Connection establishment chậm.
- NAT/conntrack table đầy.
- Service ở một zone hoặc tenant bị ảnh hưởng nhiều hơn.

### Queue, broker và quota bên ngoài

Queue capacity, partition throughput, broker disk và provider quota có thể tạo giới hạn riêng. Khi producer nhanh hơn consumer trong thời gian dài, backlog tăng tới khi vượt retention hoặc storage capacity.

## 4. Hard limit, soft limit, request và reservation

Các nền tảng có thể dùng nhiều loại giới hạn:
- Hard limit: không thể vượt quá; yêu cầu mới bị từ chối hoặc process bị terminate/throttle.
- Soft limit: ngưỡng cảnh báo hoặc mức ưu tiên, có thể tạm vượt theo policy.
- Request: lượng tài nguyên scheduler dùng để placement hoặc reservation.
- Reservation: capacity được dành riêng cho workload.
- Quota: giới hạn tiêu thụ theo tenant, namespace, service hoặc account.
- Budget: lượng tài nguyên/attempt được phép dùng trong một cửa sổ.

Không được giả định tên trường trong orchestrator có semantics giống nhau. Ví dụ CPU request và CPU limit có vai trò khác; memory limit thường có thể dẫn tới OOM kill nếu vượt. Cần đọc contract của runtime và nền tảng triển khai thực tế.

### Những câu hỏi cần trả lời

- Limit được áp dụng ở process, container, node, cluster hay provider?
- Có overcommit không?
- Scheduler có reservation hay chỉ dùng request để placement?
- Khi vượt limit, hệ thống throttle, queue, reject hay kill?
- Limit có thể thay đổi động không?
- Có burst allowance không?
- Resource quota có tính theo tenant hoặc toàn service?
- Limit có được giữ nhất quán khi failover/scale không?

Báo cáo kiểm thử cần ghi effective limit đang áp dụng, không chỉ cấu hình mong muốn.

## 5. Saturation và queueing

Khi tài nguyên đạt capacity, công việc mới phải chờ, bị từ chối hoặc được xử lý ở tốc độ thấp hơn tốc độ đến.

Nếu arrival rate là \(\lambda\) và service rate là \(\mu\):
- Khi \(\lambda < \mu\), hệ thống có thể xử lý ổn định nếu còn headroom.
- Khi \(\lambda\) tiến sát \(\mu\), queue wait và tail latency có thể tăng mạnh.
- Khi \(\lambda > \mu\) kéo dài, backlog tăng theo thời gian.

Với queue ban đầu \(Q_0\), nếu tốc độ đến và xử lý tương đối ổn định, backlog tăng xấp xỉ:

\[
Q(t) = Q_0 + (\lambda - \mu)t
\]

Khi dependency hoặc resource recovery làm \(\mu\) thay đổi, phải dùng dữ liệu theo thời gian thay vì giả định một tốc độ cố định.

### Vì sao utilization cao không đủ để kết luận?

CPU 90% có thể là mức sử dụng hiệu quả nếu latency và goodput vẫn đạt. CPU 40% vẫn có thể có bottleneck nếu một core nóng, lock contention hoặc thread pool bị cạn. Cần kết hợp:
- Utilization.
- Saturation/queue depth.
- Wait time.
- Throttling/rejection.
- Verified goodput.
- SLI và tail latency.

## 6. Tài nguyên dùng chung và blast radius

Một giới hạn cục bộ có thể gây ảnh hưởng rộng nếu nhiều chức năng dùng chung tài nguyên.

Ví dụ:
1. Search request gọi dependency chậm.
2. Search giữ connection trong thời gian dài.
3. Connection pool dùng chung cạn.
4. Order lookup không lấy được connection.
5. Request timeout và retry tăng.
6. Retry tiếp tục giữ thêm tài nguyên.
7. Nhiều journey cùng suy giảm.

### Phân loại phạm vi

- Instance-level: một process/container bị giới hạn.
- Pool-level: một connection/thread pool bị cạn.
- Partition-level: một partition hoặc shard bị hot.
- Tenant-level: một tenant tiêu thụ hết quota.
- Node-level: nhiều workload trên cùng node bị ảnh hưởng.
- Cluster-level: shared control plane, storage hoặc network bị bão hòa.
- Region-level: failure domain hoặc capacity dự phòng không đủ.

Cần xác định tài nguyên chia sẻ và các dependency ngược. Một service có thể không trực tiếp gọi database nhưng vẫn bị ảnh hưởng nếu database làm cạn shared pool ở tầng gateway.

## 7. Đặt resource budget theo chức năng và mức ưu tiên

Một service nên xác định budget cho các loại request hoặc workload khác nhau thay vì để mọi chức năng cạnh tranh không giới hạn.

Ví dụ:
- Reserved concurrency cho checkout.
- Giới hạn riêng cho search.
- Worker pool riêng cho report.
- Queue capacity riêng cho notification.
- Tenant quota cho batch export.
- Giới hạn connection tới từng dependency.
- Capacity reserve cho health/recovery operation.

### Resource budget cần có

- Tổng capacity quan sát được.
- Capacity dành cho chức năng P0/P1.
- Capacity tối đa cho P2/P3/background.
- Headroom cho burst và recovery.
- Giới hạn per-tenant.
- Maximum queue wait.
- Admission/rejection policy.
- Alert và action khi budget gần cạn.

Không đặt tổng reservation lớn hơn capacity backend. Reserved capacity cũng cần được đo mức sử dụng để tránh lãng phí hoặc starvation.

## 8. Bulkhead: cô lập pool và failure domain

Bulkhead chia tài nguyên thành các pool độc lập để một nhóm request không chiếm hết capacity của nhóm khác.

Có thể cô lập theo:
- Dependency.
- Request class.
- Business journey.
- Tenant hoặc tier.
- Priority.
- Region/zone.
- Background so với interactive workload.

Ví dụ, search dùng tối đa 20 concurrent outbound calls; checkout có pool riêng 40 slots; background export chỉ được dùng pool 10 slots. Các con số cần dựa trên capacity và test, không sao chép trực tiếp.

### Lợi ích và chi phí

Lợi ích:
- Giới hạn blast radius.
- Giữ capacity cho chức năng cốt lõi.
- Dễ đặt timeout và concurrency riêng.
- Dễ xác định pool gây saturation.

Chi phí:
- Capacity có thể bị nhàn rỗi ở pool này trong khi pool khác đầy.
- Nhiều pool làm tăng tổng connection nếu không tính global cap.
- Cấu hình phức tạp hơn.
- Có thể gây starvation nếu reservation không hợp lý.

Bulkhead cần cả local limit lẫn global limit để tổng tải tới backend không vượt capacity.

## 9. Admission control và load shedding

Admission control quyết định request nào được nhận vào hệ thống dựa trên capacity còn lại, queue age, priority hoặc quota. Load shedding chủ động từ chối hoặc trì hoãn công việc khi hệ thống không thể phục vụ an toàn.

### Các tín hiệu để admission

- Current concurrency.
- Queue depth và oldest age.
- Connection pool waiters.
- CPU throttling.
- Memory pressure.
- Disk latency/queue depth.
- Dependency error rate.
- Retry budget.
- Tenant quota.
- Remaining request deadline.

### Chính sách

- Từ chối request mới trước khi queue vượt giới hạn.
- Ưu tiên request P0/P1 theo contract.
- Tạm dừng batch và background job.
- Giảm concurrency tới dependency đang quá tải.
- Trả 429/503 với retry guidance.
- Áp dụng per-tenant quota để một tenant không chiếm toàn bộ capacity.
- Dành headroom cho recovery, health probe và reconciliation.

Không nhận request vào queue vô hạn rồi hy vọng xử lý sau. Queue là tài nguyên có giới hạn.

### Từ chối có chủ đích

Một request bị reject trước khi hệ thống nhận trách nhiệm có thể là hành vi đúng. Response cần phân biệt:
- Rejected: chưa nhận xử lý.
- Accepted/pending: đã nhận nhưng chưa hoàn tất.
- Committed: thay đổi đã bền vững theo contract.
- Completed: business workflow đã đạt trạng thái cuối.

Không trả success cho operation chỉ mới được xếp hàng.

## 10. Backpressure và kiểm soát tốc độ producer

Backpressure truyền tín hiệu ngược tới producer để giảm tốc độ khi consumer hoặc dependency không theo kịp.

Cách triển khai có thể gồm:
- Pull-based consumption với batch/concurrency giới hạn.
- Bounded queue.
- Flow control hoặc credits.
- Pause/resume partition.
- Rate limit theo producer.
- Retry-After hoặc response chứa thời điểm thử lại.
- Dynamic concurrency theo latency và saturation.
- Giảm batch size khi resource pressure tăng.

Backpressure hiệu quả khi producer thực sự tuân thủ tín hiệu. Nếu producer bỏ qua hoặc retry ngay, backlog vẫn tăng.

### Điều cần kiểm tra

- Producer giảm tốc trong thời gian bao lâu?
- Có giữ request quá lâu trong memory không?
- Có làm starvation tenant khác không?
- Backpressure có tạo deadlock giữa các queue không?
- Sau khi capacity hồi phục, tốc độ tăng lại có từ từ không?
- Có metric cho throttled, paused và resumed workload không?

## 11. CPU quota và throttling

CPU quota có thể làm service chậm mà không crash. Khi process bị throttling:
- Request duration tăng.
- Scheduler delay tăng.
- Heartbeat hoặc poll bị trễ.
- Garbage collection kéo dài.
- Worker completion rate giảm.
- Autoscaler có thể phản ứng sai nếu chỉ nhìn CPU utilization.

### Kiểm thử CPU pressure

- Giảm quota theo từng mức trong môi trường cô lập.
- Chạy workload cố định và workload burst.
- Theo dõi throttled time, run queue, event-loop lag và goodput.
- Quan sát các request class có pool riêng.
- Kiểm tra health probe có false failure không.
- Xác minh khi quota được khôi phục, backlog drain có kiểm soát.

Không chỉ dùng CPU utilization để đánh giá. Cần metric throttling và latency theo request class.

## 12. Memory limit và memory pressure

Memory limit có thể gây degradation trước khi OOM:
- GC pause tăng.
- Cache eviction nhiều.
- Allocation latency tăng.
- Native memory hoặc direct buffer chạm giới hạn.
- Page fault/swap tăng.
- Process bị OOM kill.

### Phân biệt các loại memory

- Heap used.
- Heap committed.
- Retained/live heap sau GC.
- RSS.
- Native/direct memory.
- Page cache.
- Container memory usage.
- Memory limit và OOM events.

Một cache có thể dùng memory lớn nhưng vẫn có eviction policy và không phải leak. Leak thường thể hiện retained object hoặc resource count tăng không hồi phục qua nhiều chu kỳ tải và cleanup.

### Kiểm thử

- Tăng workload và payload size theo bước.
- Giới hạn memory trong môi trường thử nghiệm.
- Theo dõi GC, allocation, cache eviction và OOM.
- Xác minh chức năng cốt lõi vẫn có headroom.
- Restart/recovery và đo thời gian warm-up.
- Kiểm tra queue backlog không làm memory tăng vô hạn.

## 13. Thread pool, worker concurrency và event-loop starvation

Thread pool cạn có thể làm một phần service dừng tiến triển dù process còn sống.

Nguyên nhân:
- Blocking I/O trên worker pool dùng chung.
- Dependency timeout quá dài.
- Lock contention.
- Task không kết thúc.
- Queue task không giới hạn.
- Thread leak.
- Callback chạy lâu trên event loop.

### Guardrail

- Pool size theo loại workload.
- Bounded task queue.
- Queue wait timeout.
- Per-dependency semaphore.
- Task deadline và cancellation.
- Thread dump/profiling khi saturation.
- Event-loop lag metric.
- Reserved worker cho control/recovery operation.

Không tăng thread count vô hạn để xử lý queue wait. Nhiều thread hơn có thể làm context switching, memory usage và contention tăng.

## 14. Connection pool và file descriptor exhaustion

Connection pool giúp tái sử dụng kết nối nhưng cũng là giới hạn capacity. Khi dependency chậm, connection bị giữ lâu và pool có thể cạn.

Theo dõi:
- Pool size/max.
- Active/idle connection.
- Waiter count.
- Acquisition wait duration.
- Connection timeout.
- Connection lifetime.
- Leak detection.
- Backend connection count.
- File descriptor usage và limit.

### Tính tổng connection

Nếu mỗi instance có pool tối đa C và có N instance, tổng connection tiềm năng là:

\[
Connections_{\mathrm{max}} = N \times C
\]

Cần cộng cả background worker, migration, monitoring, admin và failover replica. Autoscaling có thể làm tổng connection vượt capacity database dù mỗi instance riêng lẻ nằm trong limit.

### Kiểm thử

- Làm chậm query để giữ connection.
- Tăng concurrency có kiểm soát.
- Quan sát waiter và acquisition timeout.
- Xác minh pool của chức năng khác vẫn hoạt động.
- Kiểm tra connection được trả lại sau cancellation/error.
- Kiểm tra restart không để lại session/transaction treo.

## 15. Disk capacity, IOPS và storage latency

Storage pressure có thể làm hệ thống suy giảm theo nhiều cách:
- Free space thấp.
- Inode hết.
- IOPS đạt limit.
- Throughput bị throttle.
- Write latency tăng.
- Filesystem journal hoặc compaction tạo burst.
- Snapshot/backup cạnh tranh với foreground I/O.
- Log growth chiếm dung lượng.

### Không chỉ kiểm tra free space

Một volume có 70% dung lượng trống vẫn có thể bị IOPS saturation. Một volume còn nhiều byte nhưng hết inode vẫn không tạo được file mới. Database có thể chậm do fsync latency dù CPU và memory bình thường.

### Kiểm thử storage

- Tạo I/O load riêng trong môi trường thử.
- Giảm IOPS/throughput quota theo profile.
- Theo dõi disk queue depth, await/latency, fsync và free inode.
- Đo write/read path theo journey.
- Kiểm tra log rotation và retention.
- Xác minh backup/restore không chiếm hết foreground capacity.
- Khi khôi phục quota, đo catch-up và backlog drain.

Không cố tình lấp đầy production disk để kiểm tra hành vi. Dùng volume/namespace thử nghiệm với giới hạn và stop condition.

## 16. Network bandwidth, socket và connection tracking

Network pressure có thể làm một phần đường đi bị ảnh hưởng theo zone hoặc dependency.

Theo dõi:
- Throughput in/out.
- Packet drop và retransmission.
- TCP connect time.
- Socket count và state.
- Ephemeral port usage.
- Conntrack table occupancy.
- DNS latency/failure.
- Network queue/buffer drops.
- Per-destination connection count.

Một service có thể còn bandwidth tổng nhưng một destination hoặc network path cụ thể bị nghẽn. Phân tầng theo dependency, zone và endpoint.

### Kiểm thử

- Giới hạn bandwidth hoặc thêm latency/loss cho một path.
- Tăng số connection đồng thời.
- Kiểm tra connection reuse và timeout.
- Xác minh retry không làm tăng socket exhaustion.
- Theo dõi các dependency khác dùng chung network.
- Khôi phục network và quan sát reconnect storm.

## 17. Quota của broker, database và external provider

Một số giới hạn được thực thi ở dependency:
- Database max connections, transaction rate hoặc IOPS.
- Broker quota theo producer, consumer, byte rate hoặc partition.
- API provider request rate/concurrency.
- Object storage request rate hoặc bandwidth.
- Search cluster shard/queue limit.
- Tenant-level storage hoặc compute quota.

### Hành vi khi bị quota

- HTTP 429 hoặc broker throttling.
- Request bị queue.
- Connection bị từ chối.
- Operation bị reject.
- Consumer lag tăng.
- Provider trả Retry-After.
- Quota được reset theo cửa sổ.

Cần xác minh ứng dụng nhận diện quota error đúng, giảm tốc và không retry đồng bộ. Một quota limit có thể là policy bảo vệ có chủ đích; lỗi nằm ở việc service không xử lý đúng contract.

## 18. Giới hạn theo tenant và công bằng tài nguyên

Noisy neighbor xảy ra khi một tenant hoặc workload tiêu thụ tài nguyên khiến tenant khác bị suy giảm.

Có thể dùng:
- Per-tenant concurrency.
- Rate quota.
- Weighted fair queue.
- Per-tenant storage budget.
- Request cost units.
- Priority tier.
- Separate pool cho tenant lớn.
- Burst allowance có giới hạn.

### Đánh giá fairness

Không chỉ xem tổng throughput. Đo:
- Goodput theo tenant.
- p95/p99 latency theo tenant.
- Rejection/throttling theo tenant.
- Share tài nguyên.
- Queue age.
- Starvation duration.
- Tác động khi một tenant chạy burst.

Fairness không nhất thiết chia đều tuyệt đối. Có thể dùng weighted share theo tier, nhưng policy cần minh bạch và không để một tenant vượt budget gây ảnh hưởng toàn hệ thống.

## 19. Resource pressure trong failover và recovery

Sau failover, workload có thể tập trung vào số node ít hơn. Replica được promote có thể có capacity khác; cache cold; connection pool cần mở lại; backup restore và reconciliation cạnh tranh với foreground traffic.

Cần kiểm tra:
- Capacity dự phòng của region/zone.
- Resource budget sau khi mất một failure domain.
- Database connection count sau promotion.
- CPU/memory headroom cho recovery.
- Replica catch-up bandwidth.
- Queue backlog và consumer concurrency.
- Restore/backup I/O.
- Reconciliation workload.
- Thời gian đạt stable goodput.

Một hệ thống đủ capacity khi mọi node khỏe có thể không đủ capacity sau khi mất một zone. Đánh giá N-1 hoặc failure mode đã định nghĩa, không chỉ steady state bình thường.

### RTO và RPO liên quan

Resource limit có thể làm RTO tăng do:
- Restore bị giới hạn IOPS.
- Replica catch-up bị giới hạn bandwidth.
- Consumer backlog drain chậm.
- Connection pool không đủ sau failover.

RPO có thể bị ảnh hưởng gián tiếp nếu resource pressure làm replication lag tăng hoặc acknowledgement policy không đáp ứng durability contract. Phải đo transaction thực tế và đối soát dữ liệu, không suy ra RPO chỉ từ utilization.

## 20. Thiết kế fault injection cho resource limit

Mỗi thí nghiệm nên cô lập một loại resource trước, sau đó thử phối hợp nếu cần đánh giá cascading failure.

| Scenario | Cách tạo pressure | Điều cần xác minh |
|---|---|---|
| CPU quota thấp | Giảm CPU quota | Throttling, latency, goodput và heartbeat |
| Memory limit | Giảm memory budget | GC, eviction, OOM và recovery |
| Worker pool saturation | Giới hạn worker/concurrency | Queue bounded, critical path còn capacity |
| Connection pool exhaustion | Giữ connection bằng dependency delay | Wait/reject đúng, không leak |
| Disk IOPS limit | Tạo I/O cạnh tranh | Write latency và foreground isolation |
| Disk space/inode | Dùng volume thử có quota thấp | Alert, stop write an toàn, cleanup |
| Network bandwidth | Shape traffic một path | Partial degradation và reconnect |
| Broker quota | Áp dụng throttling | Backpressure, lag và retry |
| Provider 429 | Giả lập quota response | Retry-After và budget |
| Tenant burst | Tăng tải một tenant | Noisy neighbor được cô lập |
| N-1 capacity | Loại một node/zone | Remaining capacity và SLO |
| Recovery contention | Chạy restore/catch-up cùng foreground | Recovery không làm service sập lại |

### Quy trình thí nghiệm

1. Xác định resource, scope và effective limit.
2. Ghi baseline với workload đại diện.
3. Xác định chức năng thiết yếu và guardrail.
4. Tăng pressure theo từng bước nhỏ.
5. Đo saturation, wait, rejection và goodput.
6. Xác định điểm bắt đầu suy giảm.
7. Kiểm tra isolation và load shedding.
8. Dừng thí nghiệm khi chạm stop condition.
9. Gỡ fault và xác minh resource được giải phóng.
10. Đo recovery, backlog drain và invariant.
11. Lưu cấu hình, timeline và evidence.

Thử nghiệm cần có phạm vi cô lập, owner, kill switch và ngưỡng dừng. Không dùng resource exhaustion ngoài môi trường được kiểm soát.

## 21. Test case mẫu: connection pool của chức năng phụ làm ảnh hưởng chức năng cốt lõi

**ID:** RESOURCE-BULKHEAD-CONNECTION-01

**Mục tiêu:** chứng minh search workload không thể chiếm hết database connection capacity dành cho order lookup.

**Tiền điều kiện:**
- Search và order lookup có thể được đo riêng.
- Có connection pool hoặc giới hạn concurrency quan sát được.
- Có synthetic dataset.
- Có thể tạo query chậm ở môi trường thử.
- Có baseline SLI cho hai journey.
- Có stop condition và kill switch.

**Thực hiện:**
1. Chạy baseline cho search và order lookup.
2. Ghi pool size, active connection, wait time, p99 và goodput.
3. Tạo search workload với query chậm có kiểm soát.
4. Tăng search concurrency theo từng bước.
5. Quan sát pool saturation và order lookup.
6. Áp dụng bulkhead/per-function limit theo candidate config.
7. Lặp lại cùng workload và điều kiện.
8. Xác minh search bị giới hạn hoặc suy giảm theo contract.
9. Xác minh order lookup vẫn có reserved capacity và đạt target.
10. Gỡ fault, kiểm tra connection được trả lại.
11. Đo backlog/latency trở về baseline.
12. Đối soát dữ liệu và lỗi phát sinh.

**Tiêu chí đạt:**
- Search không chiếm vượt budget đã định.
- Order lookup giữ SLO hoặc degraded target đã phê duyệt.
- Pool không có connection leak.
- Rejection/fallback có trạng thái rõ.
- Goodput của order không sụp khi search bị pressure.
- Sau khi gỡ fault, pool và latency phục hồi trong recovery window.
- Evidence có config version, workload, pool metric và Run ID.

## 22. Đo lường resource pressure và partial degradation

Một dashboard cần thể hiện mối quan hệ giữa resource pressure và business outcome.

### Resource metrics

- CPU utilization và throttled time.
- Memory usage, retained heap, GC pause và OOM events.
- Thread/worker active, queue wait và event-loop lag.
- Connection pool active/idle/waiters/timeouts.
- File descriptor/socket usage.
- Disk free space, inode, IOPS, throughput và latency.
- Network throughput, packet loss/retransmission và conntrack.
- Broker quota/throttling và partition lag.
- Provider 429/Retry-After.
- Tenant quota usage.

### Saturation và outcome

- Queue depth và oldest message age.
- Admission rejection/load shedding.
- Retry/initial request ratio.
- Verified goodput.
- SLI success và tail latency theo journey.
- Pending/unresolved operation.
- Error budget consumption.
- Recovery time và backlog drain.
- Data invariant violation.

Không gắn mọi metric vào một dashboard tổng hợp mà thiếu phân tầng. Cần drill-down theo service, instance, tenant, dependency, request class và failure domain.

### Leading và lagging indicators

Leading indicators có thể gồm queue wait, throttling, pool waiters và resource headroom. Lagging indicators gồm request failure, deadline miss, OOM restart và SLO violation. Dùng leading indicator để cảnh báo trước khi người dùng bị ảnh hưởng.

## 23. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Resource budget | Limit và reservation được định nghĩa, quan sát được | Effective limit không rõ hoặc vượt capacity backend |
| Isolation | Một workload không chiếm hết tài nguyên chức năng khác | Blast radius lan ngoài scope dự kiến |
| Admission | Request bị từ chối trước khi queue/resource cạn | Queue tăng không giới hạn |
| Backpressure | Producer giảm tốc theo policy | Producer tiếp tục đẩy tải không kiểm soát |
| Correctness | Side effect và invariant vẫn đúng | Duplicate, mất dữ liệu hoặc success giả |
| Critical path | Chức năng thiết yếu giữ target đã định | Chức năng phụ làm critical path suy giảm |
| Recovery | Resource được giải phóng và goodput phục hồi | Leak, backlog hoặc throttling kéo dài |
| Fairness | Tenant/workload tuân quota và fairness policy | Noisy neighbor chiếm capacity ngoài budget |
| Failover | Capacity N-1 đáp ứng recovery objective | Remaining nodes quá tải sau failover |
| Observability | Saturation và business impact truy nguyên được | Chỉ phát hiện khi service crash |

Một phần chức năng bị shed hoặc throttle có thể là hành vi đạt nếu policy đã định và chức năng cốt lõi vẫn được bảo vệ. Một service trả 200 nhưng queue age vượt deadline hoặc invariant bị vi phạm vẫn là không đạt.

## 24. Những sai lầm thường gặp

**Chỉ nhìn CPU và memory tổng.** Bottleneck có thể nằm ở một core, pool, partition hoặc tenant. Phân tầng theo resource scope.

**Tăng limit để giải quyết mọi vấn đề.** Có thể chuyển overload sang database hoặc dependency. Xác định bottleneck và global capacity.

**Tăng thread pool vô hạn.** Tạo context switching, memory pressure và backend overload. Dùng bounded concurrency.

**Dùng queue không giới hạn.** Chỉ trì hoãn outage và làm cạn storage. Đặt capacity, TTL và admission control.

**Không tính autoscaling vào tổng connection.** Nhiều instance nhân pool max. Tính global connection budget.

**Nhầm RSS cao với memory leak.** Runtime có thể giữ memory đã cấp. Kiểm tra retained memory và trend sau GC.

**Không kiểm tra inode/IOPS.** Disk còn byte nhưng không thể tạo file hoặc ghi kịp. Theo dõi mọi dimension storage.

**Dùng một pool cho mọi request class.** Workload phụ có thể làm chức năng cốt lõi bị đói. Áp dụng bulkhead.

**Không kiểm tra noisy neighbor.** Aggregate metric có thể che tenant bị ảnh hưởng. Đo theo tenant và fairness.

**Không thử N-1 capacity.** Hệ thống đủ tải khi mọi node khỏe nhưng không đủ sau failover. Kiểm tra failure domain.

**Chỉ đo utilization.** Utilization cao có thể vẫn ổn; utilization thấp có thể che wait/lock. Đo saturation và goodput.

**Khôi phục traffic ngay khi limit được nới.** Có thể tạo burst và overload lại. Ramp-up theo capacity.

**Không xác minh cleanup.** Connection, file, task hoặc queue có thể còn bị giữ sau fault. Đo resource release và recovery.

## 25. Checklist giới hạn tài nguyên và suy giảm một phần

### Thiết kế và giới hạn

- [ ] Resource map gắn với journey và dependency.
- [ ] Hard/soft limit, request, reservation và quota được phân biệt.
- [ ] Effective limit và owner được ghi.
- [ ] CPU, memory, thread, connection, disk, network và queue được xem xét.
- [ ] Shared resource và blast radius được xác định.
- [ ] Budget theo priority class/tenant được đặt.
- [ ] Bulkhead có local và global cap.
- [ ] Admission control, backpressure và load shedding có policy.
- [ ] Queue có capacity, TTL và maximum age.
- [ ] Capacity N-1 và recovery reserve được đánh giá.

### Kiểm thử

- [ ] CPU throttling và memory pressure.
- [ ] Worker/thread/event-loop saturation.
- [ ] Connection pool và file descriptor exhaustion.
- [ ] Disk capacity, inode, IOPS và latency.
- [ ] Network bandwidth/socket/conntrack pressure.
- [ ] Broker/provider quota và throttling.
- [ ] Noisy neighbor và tenant burst.
- [ ] Shared-pool bulkhead và critical path.
- [ ] Failover khi capacity giảm.
- [ ] Recovery/catch-up dưới resource contention.

### Bằng chứng và phục hồi

- [ ] Resource pressure được liên kết với SLI/goodput.
- [ ] Wait, queue age, throttling và rejection được lưu.
- [ ] Effective config và limit được ghi theo Run ID.
- [ ] Chức năng thiết yếu giữ acceptance target.
- [ ] Side effect và invariant được đối soát.
- [ ] Resource được giải phóng sau fault.
- [ ] Backlog drain và settling window đạt mục tiêu.
- [ ] RTO/RPO được đo nếu recovery path nằm trong scope.
- [ ] Stop condition, kill switch và owner được ghi.
- [ ] Residual risk và giới hạn thí nghiệm được báo cáo.

Giới hạn tài nguyên làm một phần hệ thống suy giảm là tình huống cần được thiết kế và đo lường chủ động. Khi resource budget phản ánh capacity thực, các chức năng được cô lập, request được admission hoặc shed theo ưu tiên, producer nhận backpressure, và thí nghiệm theo dõi cả saturation lẫn business goodput, nhóm có thể chứng minh một workload hoặc dependency bị quá tải không kéo toàn bộ hệ thống xuống. Bằng chứng phục hồi cần cho thấy tài nguyên được giải phóng, backlog được xử lý trong deadline và các invariant vẫn được giữ.
