# Kiểm thử kéo dài để phát hiện rò rỉ và suy giảm tích lũy

Một dịch vụ có thể vượt qua bài kiểm thử tải trong 30 phút nhưng bắt đầu chậm sau vài giờ, tăng bộ nhớ qua từng ngày hoặc hết kết nối sau nhiều chu kỳ xử lý. Những vấn đề này thường không xuất hiện ngay khi hệ thống vừa khởi động. Chúng tích lũy theo thời gian do tài nguyên không được giải phóng, hàng đợi tăng dần, cache không có giới hạn, log và file tạm phình to, connection pool bị cạn hoặc một tác vụ định kỳ làm trạng thái hệ thống xấu đi sau mỗi lần chạy.

Kiểm thử kéo dài (soak testing hoặc endurance testing) chạy hệ thống trong một khoảng thời gian đủ dài với tải và chu kỳ hoạt động gần với thực tế để quan sát hành vi tích lũy. Mục tiêu là phát hiện rò rỉ tài nguyên, xu hướng suy giảm hiệu năng và các lỗi chỉ xuất hiện sau nhiều giờ hoặc nhiều chu kỳ xử lý.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, kiểm thử kéo dài cung cấp bằng chứng về khả năng duy trì dịch vụ ổn định trong điều kiện vận hành dự kiến. Kết quả giúp nhóm đánh giá capacity, headroom, SLI/SLO, cảnh báo và runbook trước khi đưa dịch vụ vào production hoặc sau một thay đổi lớn.

## 1. Kiểm thử kéo dài trả lời câu hỏi gì?

Kiểm thử tải thông thường thường tập trung vào việc hệ thống xử lý được bao nhiêu request tại một thời điểm hoặc ở mức tải cao nhất. Kiểm thử kéo dài bổ sung một câu hỏi khác: **hệ thống có giữ được hành vi chấp nhận được khi tải tiếp tục diễn ra trong thời gian dài không?**

Một lần kiểm thử ngắn có thể bỏ qua:

- Bộ nhớ tăng dần sau mỗi request hoặc mỗi chu kỳ xử lý nhưng chưa chạm giới hạn trong thời gian thử.
- File descriptor, socket, thread, goroutine hoặc connection không được đóng.
- Hàng đợi nhận việc nhanh hơn tốc độ xử lý và backlog tăng chậm qua nhiều giờ.
- Cache, map hoặc cấu trúc lưu trữ trong bộ nhớ tăng theo số khóa và không có chính sách eviction hữu hiệu.
- Log, file tạm, trace hoặc dữ liệu spool tích lũy làm đầy disk.
- Connection pool bị rò rỉ hoặc giữ kết nối lâu khiến số kết nối khả dụng giảm dần.
- Garbage collection ngày càng thường xuyên, thời gian pause tăng hoặc bộ nhớ sau GC không trở về mức ổn định.
- Tác vụ định kỳ, rotation, backup, compaction hoặc cleanup xung đột với tải người dùng.
- Latency p95/p99 và tỷ lệ lỗi xấu dần dù throughput ban đầu vẫn đạt.
- Autoscaling, retry hoặc circuit breaker tạo dao động kéo dài và không trở về trạng thái ổn định.

Kiểm thử kéo dài không chỉ tìm “memory leak”. Nó quan sát toàn bộ hệ thống và các phụ thuộc để tìm những xu hướng làm dịch vụ suy giảm theo thời gian.

### Phân biệt với các loại kiểm thử hiệu năng khác

| Loại kiểm thử | Câu hỏi chính | Đặc điểm tải |
|---|---|---|
| Load test | Hệ thống đáp ứng tải dự kiến như thế nào? | Tải đại diện cho mức sử dụng bình thường hoặc đỉnh dự kiến |
| Stress test | Hệ thống hỏng hoặc suy giảm ra sao khi vượt năng lực? | Tăng tải vượt mức thiết kế để tìm giới hạn và cách thất bại |
| Spike test | Hệ thống phản ứng thế nào với thay đổi tải đột ngột? | Tăng hoặc giảm tải nhanh trong thời gian ngắn |
| Soak/endurance test | Hệ thống có duy trì chất lượng khi tải kéo dài không? | Tải ổn định hoặc biến thiên theo chu kỳ trong thời gian dài |
| Scalability test | Năng lực thay đổi ra sao khi thêm tài nguyên? | Thử nhiều mức tài nguyên và so sánh throughput, latency, chi phí |

Các loại thử nghiệm có thể kết hợp. Một bài soak có thể chứa chu kỳ tải bình thường, giờ cao điểm, giai đoạn idle và một số tác vụ định kỳ. Tuy nhiên, cần giữ mục tiêu chính rõ ràng để không biến một bài kiểm thử thành nhiều loại thử nghiệm khó diễn giải.

## 2. Xác định giả thuyết và phạm vi trước khi chạy

Một bài kiểm thử kéo dài có giá trị khi nhóm biết mình đang tìm dấu hiệu gì và sẽ dùng kết quả để quyết định điều gì. Bắt đầu bằng giả thuyết có thể kiểm tra, ví dụ:

- Heap hoặc RSS tăng liên tục dù tải và tập dữ liệu đã ổn định.
- Số connection đang mở tăng sau mỗi chu kỳ và không giảm về mức nền.
- Queue age tăng dần vì tốc độ xử lý thấp hơn tốc độ tiếp nhận.
- Latency p99 tăng theo thời gian dù request rate không đổi.
- Disk usage tăng do log hoặc file tạm mà cleanup không thu hồi được.
- Thời gian GC hoặc CPU dành cho GC tăng dần sau nhiều giờ.
- Sau mỗi lần chạy batch, số thread hoặc handle tăng và không được giải phóng.

Mỗi giả thuyết cần chỉ ra metric, nguồn đo, khoảng thời gian quan sát và ngưỡng hoặc xu hướng được coi là bất thường. Không nên đặt giả thuyết chung như “kiểm tra xem hệ thống có ổn định không” mà không định nghĩa ổn định nghĩa là gì.

### Xác định phạm vi hệ thống

Ghi rõ các thành phần nằm trong bài thử:

- Ứng dụng, phiên bản, cấu hình và feature flag.
- Runtime, container, VM, node pool và giới hạn CPU/bộ nhớ.
- Database, cache, message broker, object storage và dịch vụ phụ thuộc.
- Load balancer, API gateway, service mesh và mạng.
- Telemetry pipeline, log collector, metrics backend và hệ thống tạo tải.
- Tác vụ định kỳ như batch, backup, compaction, rotation và cleanup.

Nếu chỉ đo ứng dụng mà bỏ qua database hoặc hàng đợi, nhóm có thể bỏ sót nơi tích lũy thực sự. Nếu bài thử chạy qua một load generator dùng chung với hệ thống khác, chính generator có thể trở thành nút thắt hoặc nguồn rò rỉ.

### Xác định mức độ đại diện

Môi trường thử nghiệm cần đủ tương đồng với production ở những yếu tố ảnh hưởng đến kết quả:

- Phiên bản phần mềm, runtime, thư viện và cấu hình.
- Số instance, loại máy, giới hạn container, pool và quota.
- Kích thước, phân bố và cardinality của dữ liệu.
- Topology, vùng, network latency và các phụ thuộc.
- Cơ chế autoscaling, health check, retry, timeout và circuit breaker.
- Cấu hình log, metrics, trace và retention.

Không nhất thiết phải sao chép toàn bộ production. Nếu môi trường thử nhỏ hơn, cần ghi rõ tỷ lệ và giới hạn suy luận. Ví dụ, một database có 5% dữ liệu production có thể không bộc lộ vấn đề index, cache hoặc vacuum xuất hiện ở quy mô thật.

## 3. Thiết kế tải kéo dài gần với vận hành thực tế

Tải cần đủ đại diện để kích hoạt các đường xử lý quan trọng và tạo ra sự tích lũy có thể quan sát. Chỉ gửi một request lặp đi lặp lại có thể bỏ qua các luồng nghiệp vụ khác nhau, cache key cardinality, loại dữ liệu và tác vụ nền.

### 3.1. Xây dựng workload profile

Một workload profile nên mô tả:

- Tỷ lệ request theo endpoint hoặc luồng nghiệp vụ.
- Tỷ lệ đọc/ghi, truy vấn đơn giản/phức tạp và kích thước payload.
- Tốc độ request hoặc số người dùng đồng thời.
- Phân bố tenant, người dùng, khóa cache và loại dữ liệu.
- Tỷ lệ lỗi, retry, timeout và request bị hủy trong điều kiện thử.
- Tần suất batch, scheduled job, cleanup và tác vụ bảo trì.
- Chu kỳ tải cao điểm, tải thấp và khoảng idle.

Ví dụ với dịch vụ checkout, workload có thể gồm xem giỏ hàng, tính phí, kiểm tra tồn kho, tạo đơn, gọi payment provider và truy vấn trạng thái. Nếu chỉ lặp endpoint health check, bài thử không phản ánh số lượng connection, cache key và luồng ghi dữ liệu thực tế.

### 3.2. Dùng tải ổn định và tải theo chu kỳ

Tùy mục tiêu, có thể thiết kế:

- **Tải ổn định:** giữ request rate hoặc concurrency gần một mức xác định để quan sát xu hướng tài nguyên.
- **Tải theo chu kỳ:** lặp các giai đoạn bình thường, cao điểm, thấp điểm và idle giống nhịp vận hành.
- **Tải có batch:** kết hợp traffic người dùng với tác vụ nền chạy theo lịch.
- **Tải tăng nhẹ theo thời gian:** mô phỏng tăng trưởng hoặc kiểm tra xem mức suy giảm có phụ thuộc vào tải tích lũy không.

Không nên tăng tải liên tục mà không phân biệt soak với stress test. Nếu mục tiêu là phát hiện leak ở tải dự kiến, giữ tải trong phạm vi đó và ghi rõ mọi giai đoạn vượt ngưỡng. Có thể thêm một đợt cao điểm có kiểm soát để kiểm tra hành vi khi tài nguyên đã hoạt động lâu.

### 3.3. Chọn thời lượng hợp lý

Không có một thời lượng cố định phù hợp với mọi hệ thống. Bài thử cần đủ dài để bao phủ:

- Nhiều chu kỳ garbage collection, cache eviction và connection reuse.
- Tác vụ định kỳ như backup, log rotation, compaction hoặc cleanup.
- Các chu kỳ batch và lịch nghiệp vụ có liên quan.
- Thời gian để một xu hướng tăng chậm có thể phân biệt với dao động bình thường.
- Giai đoạn sau khi tải ổn định để xem tài nguyên có quay về mức nền hay không.

Một ứng dụng stateless có thể bộc lộ leak sau vài giờ; một hệ thống xử lý batch theo ngày hoặc backup hàng tuần có thể cần thời gian thử dài hơn hoặc một bài thử riêng mô phỏng tác vụ đó. Hãy chọn thời lượng dựa trên chu kỳ vận hành, tốc độ tích lũy dự kiến và mức độ quan trọng của dịch vụ, không dùng một con số chung làm tiêu chuẩn.

### 3.4. Warm-up và giai đoạn đo

Khởi động hệ thống có thể làm tăng bộ nhớ và CPU do JIT compilation, tạo connection pool, nạp cache, tải schema hoặc khởi tạo thread. Nếu tính toàn bộ giai đoạn này vào xu hướng ổn định, nhóm có thể kết luận sai rằng hệ thống bị leak.

Chia bài thử thành các giai đoạn:

1. **Khởi tạo:** deploy đúng phiên bản, kiểm tra health và cấu hình telemetry.
2. **Warm-up:** tạo tải để runtime, cache và pool đạt trạng thái hoạt động thông thường.
3. **Đo ổn định:** giữ workload profile và thu thập metric theo chu kỳ đã định.
4. **Chu kỳ đặc biệt:** chạy batch, backup, rotation hoặc giai đoạn peak nếu thuộc phạm vi.
5. **Giảm tải/idle:** quan sát tài nguyên có được giải phóng hoặc trở về mức nền không.
6. **Kết thúc:** dừng generator có kiểm soát, lưu dữ liệu và kiểm tra cleanup.

Thời điểm bắt đầu đo và lý do loại bỏ warm-up phải được ghi lại. Không loại bỏ một đoạn thời gian chỉ vì metric xấu; mọi khoảng bị loại cần có lý do rõ và vẫn được lưu để điều tra.

## 4. Theo dõi các dấu hiệu rò rỉ tài nguyên

Leak không chỉ là bộ nhớ. Một tài nguyên bị cấp phát nhưng không được giải phóng có thể làm hệ thống cạn dần một giới hạn hữu hạn hoặc khiến chi phí tăng không kiểm soát.

### 4.1. Bộ nhớ heap, RSS và garbage collection

Các tín hiệu cần quan sát:

- Heap used trước và sau GC, heap committed và heap maximum.
- RSS hoặc working set của process/container.
- Tốc độ allocation và số lượng object nếu runtime hỗ trợ.
- GC frequency, pause duration, concurrent GC time và mức CPU dành cho GC.
- Số lần OOM, container restart và memory throttling.

Một dấu hiệu đáng chú ý là mức heap sau GC tăng dần qua các cửa sổ có tải tương đương. Tuy nhiên, không phải mọi tăng trưởng đều là leak. Cache có thể đang warm-up hoặc giữ dữ liệu trong giới hạn; runtime có thể giữ vùng nhớ đã cấp phát để tái sử dụng; RSS có thể không giảm ngay cả khi object đã được giải phóng.

Hãy so sánh các chỉ số phù hợp với runtime và xem xu hướng qua nhiều chu kỳ. Với JVM, có thể xem heap sau GC, old generation, allocation rate và GC pause. Với container, xem thêm working set và giới hạn cgroup. Với runtime khác, dùng metric tương đương và công cụ profiler phù hợp.

### 4.2. File descriptor, socket và connection

Theo dõi:

- Số file descriptor hoặc handle đang mở.
- Số socket ở từng trạng thái, đặc biệt connection tồn tại lâu hoặc TIME_WAIT bất thường.
- Connection pool active, idle, pending và timeout.
- Database connection count, transaction đang mở và thời gian giữ connection.
- HTTP client connection, stream và session chưa đóng.

Nếu số connection tăng theo số request hoặc theo từng batch nhưng không quay về mức ổn định, có thể có connection leak hoặc pool không được quản lý đúng. Cũng cần kiểm tra connection được giữ hợp lệ do keep-alive, cache hoặc transaction dài; đối chiếu với cấu hình và thời gian sống dự kiến.

### 4.3. Thread, goroutine, task và queue

Số thread hoặc goroutine tăng liên tục có thể do tác vụ bị kẹt, vòng lặp tạo worker, callback không hoàn tất hoặc timer không được hủy. Theo dõi số lượng, trạng thái, stack sample và thời gian tồn tại.

Với hàng đợi, quan sát đồng thời:

- Queue depth hoặc backlog.
- Tuổi của thông điệp cũ nhất (oldest message age).
- Tốc độ enqueue và dequeue/ack.
- Số consumer đang hoạt động, retry và dead-letter.
- Thời gian xử lý mỗi message và tỷ lệ thất bại.

Queue depth tăng nhẹ rồi ổn định có thể là hành vi bình thường. Queue depth và message age cùng tăng qua các cửa sổ là dấu hiệu năng lực xử lý không theo kịp tốc độ tiếp nhận hoặc consumer đang suy giảm.

### 4.4. Disk, log, cache và cấu trúc dữ liệu

Theo dõi disk usage, inode, file tạm, log spool, trace buffer, snapshot và dữ liệu local. Một tiến trình có thể không leak memory nhưng vẫn làm đầy disk vì log debug, file tạm hoặc retry payload không được dọn.

Với cache hoặc cấu trúc dữ liệu trong bộ nhớ, quan sát:

- Số entry và cardinality của key.
- Hit ratio, eviction rate và kích thước value.
- TTL thực tế và số entry quá hạn chưa được loại bỏ.
- Số label hoặc time series của metrics.
- Số subscription, listener, callback hoặc object giữ tham chiếu.

Cardinality tăng có thể làm chi phí memory và telemetry tăng nhanh. Một metric gắn nhãn bằng user ID hoặc request ID có thể tạo số time series gần như không giới hạn. Cần kiểm tra chính sách label và aggregation trong suốt bài thử.

### 4.5. Tài nguyên bên ngoài

Leak có thể nằm ngoài process:

- Database session, prepared statement, cursor hoặc transaction.
- Cloud resource được tạo mà không xóa sau mỗi lần chạy.
- Temporary object, multipart upload hoặc snapshot.
- Lease, lock, subscription hoặc consumer group.
- Quota API của nhà cung cấp hoặc tài nguyên tính phí.

Đưa metric của các phụ thuộc vào cùng timeline với ứng dụng để biết tài nguyên tăng ở đâu và sau sự kiện nào. Nếu số liệu bên ngoài không có, kết luận về readiness phải ghi rõ giới hạn quan sát.

## 5. Phát hiện suy giảm hiệu năng tích lũy

Leak thường làm tài nguyên tăng dần; suy giảm tích lũy có thể xuất hiện ngay cả khi không có leak rõ ràng. Ví dụ, cache miss tăng theo cardinality, database index phân mảnh, queue age kéo dài, GC chiếm nhiều CPU hoặc retry làm tăng tải phụ thuộc.

### 5.1. Chỉ số hiệu năng cần theo dõi

| Nhóm | Chỉ số gợi ý | Dấu hiệu cần điều tra |
|---|---|---|
| Trải nghiệm | p50/p95/p99 latency, timeout, error rate | Latency đuôi tăng dần, timeout tăng dù request rate không đổi |
| Thông lượng | Requests/second, transactions/second, completed jobs | Throughput giảm trong khi tải đầu vào giữ nguyên |
| Bão hòa | CPU, memory, disk I/O, network, connection pool | Mức sử dụng tăng theo thời gian hoặc headroom giảm |
| Runtime | GC pause, allocation rate, thread count, restart | Chi phí runtime tăng, pause dài hoặc restart lặp lại |
| Queue | Backlog, oldest age, enqueue/dequeue rate | Tồn đọng tăng và thời gian hoàn tất kéo dài |
| Database | Query latency, lock wait, active session, replication lag | Truy vấn chậm dần, lock hoặc session tích lũy |
| Phụ thuộc | Error rate, timeout, quota, circuit breaker state | Một phụ thuộc suy giảm và kéo theo retry hoặc fallback |
| Dữ liệu vận hành | Disk growth, log volume, cache cardinality | Tài nguyên lưu trữ tăng không có giới hạn hoặc cleanup hiệu quả |

Không dùng CPU thấp làm bằng chứng duy nhất rằng dịch vụ còn headroom. Một hệ thống có thể bị giới hạn bởi connection pool, lock, quota hoặc một thread đơn lẻ dù CPU tổng thấp.

### 5.2. So sánh theo cửa sổ thời gian

Chia thời gian đo thành các cửa sổ có độ dài phù hợp, ví dụ 15 phút hoặc một giờ tùy tần suất metric và nhịp workload. So sánh các cửa sổ có tải tương đương, không so sánh một giờ peak với một giờ idle rồi kết luận có xu hướng.

Với mỗi cửa sổ, tính hoặc ghi nhận:

- Trung vị và phân vị của latency.
- Tỷ lệ lỗi và timeout.
- Throughput thực tế và tải đầu vào.
- Mức tài nguyên trung bình, đỉnh và giá trị sau giai đoạn cleanup/GC.
- Số lượng resource handle, connection, thread và queue age.
- Headroom còn lại so với giới hạn.

Một xu hướng tăng chậm cần được xem cùng độ biến thiên. Nếu resource count dao động theo chu kỳ rồi trở lại mức cũ, đó có thể là hành vi hợp lệ. Nếu đáy của mỗi chu kỳ ngày càng cao, cần điều tra sự tích lũy.

### 5.3. Ước lượng tốc độ tăng và thời gian chạm giới hạn

Khi một tài nguyên có xu hướng tăng gần tuyến tính trong khoảng quan sát, có thể ước lượng tốc độ tăng bằng độ dốc của chuỗi thời gian. Nếu mức hiện tại là (R), giới hạn vận hành là (L) và tốc độ tăng ước lượng là (s) đơn vị mỗi giờ, thời gian ước tính đến giới hạn có thể biểu diễn gần đúng:

\[
T_{limit} \approx \frac{L-R}{s}, \quad s>0
\]

Đây là tín hiệu cảnh báo sớm, không phải dự báo chắc chắn. Tốc độ tăng có thể thay đổi khi cache đạt giới hạn, autoscaling hoạt động hoặc workload thay đổi. Không ngoại suy xa ngoài khoảng dữ liệu đã quan sát. Nếu tốc độ tăng không ổn định, dùng các mô hình hoặc phân tích phù hợp hơn và ghi rõ bất định.

### 5.4. Tìm quan hệ giữa triệu chứng và nguyên nhân

Một metric tăng không tự chứng minh nguyên nhân. Ví dụ, RSS tăng có thể do cache, nhưng cũng có thể do workload generator, sidecar hoặc agent. Hãy đối chiếu timeline của:

- Deployment, config change, autoscaling và restart.
- Batch, backup, rotation, compaction và scheduled job.
- Traffic mix, request rate, payload size và tenant distribution.
- GC, connection pool, queue backlog và database latency.
- Thay đổi của dependency, quota hoặc network.
- Log error, trace chậm và các sự kiện cảnh báo.

Nếu cần, dùng heap dump, allocation profile, thread dump, connection diagnostic hoặc trace sampling trong môi trường an toàn. Các artifact này có thể chứa dữ liệu nhạy cảm và phải được xử lý theo chính sách truy cập, lưu trữ và xóa.

## 6. Thiết lập telemetry và công cụ cho bài soak

Telemetry phải đủ chi tiết để quan sát xu hướng nhưng không tạo ra tải đáng kể hoặc làm thay đổi hành vi hệ thống. Thu thập quá nhiều trace, label cardinality cao hoặc log debug liên tục có thể khiến chính hệ thống giám sát trở thành nguồn tiêu thụ tài nguyên.

### 6.1. Bộ metric nền tảng

Một dashboard kiểm thử kéo dài thường cần:

- Request rate, throughput, error rate, timeout và latency percentiles.
- CPU, memory, disk, network và restart theo instance/container.
- Heap/GC hoặc runtime metric tương ứng.
- File descriptor, socket, connection pool và thread/goroutine.
- Queue depth, oldest message age, consumer rate và dead-letter count.
- Database connection, query latency, lock wait và replication lag.
- Cache size, hit/miss, eviction và cardinality.
- Log volume, disk growth, telemetry ingestion và dropped samples.
- Load generator CPU, memory, network, queue và error rate của chính generator.

Metric cần có nhãn vừa đủ để phân biệt instance, version, zone và workload class. Tránh gắn nhãn có cardinality không giới hạn như user ID, session ID hoặc request ID vào metric time series.

### 6.2. Giữ timestamp và tương quan nhất quán

Các nguồn cần đồng bộ thời gian để có thể đặt deployment, batch, alert và resource trend trên cùng timeline. Chuẩn hóa timestamp lưu trữ theo UTC, ghi rõ timezone khi báo cáo và bảo đảm đồng hồ của generator, ứng dụng và hệ thống phụ thuộc không lệch quá mức ảnh hưởng đến phân tích.

Gắn run ID, test phase, build version và workload profile vào dữ liệu đo. Nhờ vậy, nhóm có thể tách một bài thử khỏi traffic nền và so sánh nhiều lần chạy.

### 6.3. Kiểm tra chất lượng telemetry

Theo dõi độ trễ pipeline, số mẫu bị drop, scrape failure, collector restart và dung lượng backend. Nếu telemetry ngừng nhận dữ liệu trong một giai đoạn, không thể kết luận hệ thống ổn định trong khoảng đó. Đánh dấu khoảng thiếu dữ liệu và điều tra nguyên nhân.

Đảm bảo log hoặc profile không chứa secret, token hay dữ liệu cá nhân không cần thiết. Heap dump và core dump có thể chứa dữ liệu trong bộ nhớ; cần giới hạn quyền, mã hóa nơi lưu và đặt thời hạn xóa.

## 7. Quy trình thực hiện một bài kiểm thử kéo dài

Một quy trình có thể tổ chức theo các bước sau:

### Bước 1: Chốt mục tiêu và tiêu chí chấp nhận

Chọn giả thuyết, thành phần, workload, thời lượng, metric và ngưỡng dừng. Nêu rõ mục tiêu là phát hiện leak, kiểm tra độ ổn định sau batch hay xác minh khả năng duy trì SLO ở tải dự kiến.

### Bước 2: Chuẩn bị môi trường và dữ liệu

Triển khai đúng artifact, cấu hình và topology dự kiến. Chuẩn bị dữ liệu có phân bố và cardinality đại diện; dùng dữ liệu thử phù hợp, tránh đưa dữ liệu production nhạy cảm vào môi trường thử nếu chưa có kiểm soát. Xác minh quota, backup, quyền và cách dọn tài nguyên sau thử nghiệm.

### Bước 3: Xác minh công cụ tạo tải và telemetry

Chạy thử ngắn để xác nhận generator đạt request rate, không bị giới hạn CPU/network, và metric được thu thập đầy đủ. Kiểm tra đồng bộ thời gian, dashboard, alert routing và khả năng gắn run ID.

### Bước 4: Ghi baseline và warm-up

Ghi trạng thái tài nguyên ban đầu, khởi động workload và chờ hệ thống đạt trạng thái hoạt động thông thường. Lưu cả dữ liệu warm-up để có thể giải thích, nhưng tách khỏi cửa sổ đánh giá ổn định nếu kế hoạch đã định nghĩa như vậy.

### Bước 5: Chạy tải kéo dài và quan sát

Giữ workload profile trong thời lượng đã chọn. Theo dõi dashboard và cảnh báo định kỳ; ghi nhận batch, deployment, restart, autoscaling hoặc sự kiện ngoài dự kiến. Không chỉnh cấu hình giữa bài thử nếu mục tiêu là đánh giá một cấu hình cố định, trừ khi phải dừng để bảo vệ môi trường.

### Bước 6: Dừng có kiểm soát và quan sát phục hồi

Giảm tải, để các request và job đang chạy hoàn tất theo kế hoạch. Quan sát resource có được giải phóng, queue có được xử lý hết và disk/cache có trở về trạng thái mong đợi không. Không xóa dữ liệu hoặc restart ngay lập tức trước khi thu thập bằng chứng cần thiết.

### Bước 7: Phân tích xu hướng và lặp lại khi cần

So sánh các cửa sổ tải tương đương, tìm xu hướng và tương quan với sự kiện. Nếu kết quả bất thường, tái hiện với một thay đổi được cô lập hoặc profile hẹp hơn để xác định nguyên nhân. Một lần chạy thất bại không nên được “làm đẹp” bằng cách bỏ qua dữ liệu; ghi lại điều kiện và chạy lại sau khi sửa.

### Bước 8: Lưu kết quả và hành động

Ghi kết luận, giới hạn thử nghiệm, artifact, dashboard, metric, lỗi, giả thuyết được xác nhận hoặc bác bỏ, owner và hành động tiếp theo. Nếu phát hiện leak, cần có issue sửa chữa và một lần kiểm thử xác nhận sau khi sửa.

```mermaid
flowchart TD
    A[Chọn giả thuyết và tiêu chí] --> B[Chuẩn bị môi trường, dữ liệu và workload]
    B --> C[Kiểm tra generator và telemetry]
    C --> D[Ghi baseline và warm-up]
    D --> E[Chạy tải kéo dài]
    E --> F[Theo dõi resource trend và SLI/SLO]
    F --> G{Có ngưỡng dừng hoặc bất thường nghiêm trọng?}
    G -->|Có| H[Dừng an toàn, bảo toàn bằng chứng]
    G -->|Không| I[Hoàn tất thời lượng và giảm tải]
    I --> J[Quan sát cleanup và phục hồi]
    H --> K[Phân tích nguyên nhân và hành động]
    J --> K
    K --> L{Đạt tiêu chí?}
    L -->|Chưa| M[Sửa, tinh chỉnh hoặc thu hẹp giả thuyết]
    M --> B
    L -->|Đạt| N[Lưu bằng chứng và cập nhật readiness]
```

## 8. Tiêu chí chấp nhận và ngưỡng dừng

Tiêu chí cần được thống nhất trước khi chạy. Nếu chỉ quyết định sau khi xem kết quả, nhóm dễ điều chỉnh tiêu chuẩn để hợp thức hóa một bài thử không đạt.

### 8.1. Tiêu chí chấp nhận tham khảo

Một bài soak có thể được xem là đạt khi:

- SLI/SLO quan trọng nằm trong mục tiêu hoặc trong giới hạn thử nghiệm đã phê duyệt.
- Latency p95/p99, error rate và throughput không suy giảm theo xu hướng vượt ngưỡng.
- Bộ nhớ sau các chu kỳ GC/cleanup ổn định trong một dải có thể giải thích, không tăng vô hạn.
- File descriptor, connection, thread, goroutine và handle không tăng không giới hạn.
- Queue backlog và oldest age ổn định hoặc được xử lý về mức mục tiêu.
- Disk, log, cache và telemetry có tốc độ tăng nằm trong giới hạn retention/capacity.
- Không có restart, OOM, deadlock, pool exhaustion hoặc lỗi nghiêm trọng chưa giải thích.
- Headroom còn đủ cho biến động tải và các tác vụ định kỳ.
- Hệ thống và generator đều hoạt động đúng; telemetry không có khoảng thiếu làm mất khả năng kết luận.
- Các cảnh báo và runbook được xác minh trong phạm vi bài thử.

Không nhất thiết mọi metric phải phẳng. Cache warm-up, autoscaling và batch có thể tạo dao động hợp lệ. Cần định nghĩa dải ổn định và hành vi mong đợi cho từng metric, thay vì đòi hỏi mọi đường biểu diễn nằm ngang.

### 8.2. Ngưỡng dừng an toàn

Ví dụ về điều kiện dừng:

- Error rate hoặc latency vượt ngưỡng ảnh hưởng người dùng trong thời gian quy định.
- Memory, disk, connection hoặc file descriptor tiến gần giới hạn an toàn.
- Queue age tăng nhanh và không có dấu hiệu phục hồi.
- Database hoặc phụ thuộc bị bão hòa, ảnh hưởng đến môi trường dùng chung.
- Generator không đạt profile hoặc telemetry mất dữ liệu kéo dài.
- Có nguy cơ mất dữ liệu, ảnh hưởng hệ thống ngoài phạm vi hoặc chi phí vượt giới hạn.

Phải xác định người có quyền dừng bài thử, cách dừng generator, cách giảm tải và cách bảo toàn log/profile. Nếu bài thử chạy trong môi trường dùng chung, cần thông báo đội vận hành và các owner liên quan trước khi bắt đầu.

### 8.3. Diễn giải kết quả chưa đạt

Kết quả chưa đạt không đồng nghĩa toàn bộ dịch vụ không thể production. Cần phân loại:

- Lỗi xác định được và có thể sửa trước phát hành.
- Xu hướng chưa rõ cần thêm dữ liệu hoặc thử nghiệm cô lập.
- Giới hạn môi trường thử khiến kết quả không đại diện.
- Thiếu telemetry nên không đủ bằng chứng để kết luận.
- Rủi ro đã biết cần giảm thiểu, giới hạn phạm vi hoặc được người có thẩm quyền chấp nhận.

Không được coi “không phát hiện leak” là chứng minh tuyệt đối không có leak. Kết luận phải nêu thời lượng, workload, dữ liệu và phạm vi đã thử.

## 9. Phân tích kết quả và tìm nguyên nhân gốc

Khi phát hiện xu hướng, hãy phân tích từ dấu hiệu đến nguồn phát sinh thay vì lập tức tăng giới hạn tài nguyên.

### 9.1. Ví dụ: heap sau GC tăng dần

Nếu heap used sau GC tăng qua từng cửa sổ có tải tương đương:

1. Xác nhận workload và số instance không tăng bất thường.
2. Kiểm tra cache size, key cardinality và object retention.
3. So sánh allocation rate, old generation và GC behavior.
4. Lấy heap dump hoặc profile ở các thời điểm có kiểm soát.
5. So sánh object type và reference path để tìm cấu trúc giữ tham chiếu.
6. Sửa nguyên nhân, chạy lại cùng workload và xác nhận đường xu hướng thay đổi.

Tăng heap limit có thể trì hoãn OOM nhưng không chứng minh leak đã được xử lý. Chỉ tăng giới hạn khi có lý do capacity rõ ràng và vẫn phải kiểm tra xu hướng dài hạn.

### 9.2. Ví dụ: queue backlog tăng chậm

Nếu enqueue rate cao hơn dequeue rate trong nhiều cửa sổ:

- Kiểm tra thời gian xử lý message và tỷ lệ retry.
- Kiểm tra số consumer, concurrency, partition và phân bố key.
- Xem database hoặc API phụ thuộc có tăng latency không.
- Xác minh dead-letter và poison message không chiếm worker.
- Kiểm tra autoscaling có đủ nhanh và quota có cho phép mở rộng không.

Tăng consumer count chỉ hữu ích nếu phụ thuộc phía sau còn capacity. Nếu database đã bão hòa, thêm consumer có thể làm queue tăng nhanh hơn do retry và contention.

### 9.3. Ví dụ: file descriptor tăng dần

Nếu số file descriptor tăng theo request hoặc batch:

- Phân loại descriptor theo socket, file, pipe hoặc loại handle.
- Xem process nào tạo và giữ descriptor.
- Kiểm tra đường lỗi hoặc timeout có bỏ qua close/finally/defer không.
- Kiểm tra connection pool, client lifecycle và cleanup khi shutdown.
- Sau khi sửa, chạy lại với cùng số lượng request và xác nhận số descriptor trở về dải nền.

### 9.4. Phân biệt leak với tăng trưởng hợp lệ

Một số hệ thống giữ tài nguyên để tối ưu hiệu năng. Cache có thể tăng đến max size rồi ổn định; connection pool có thể mở rộng đến mức cấu hình; runtime có thể giữ memory arena đã cấp. Để phân biệt:

- So sánh với giới hạn cấu hình và chính sách eviction.
- Quan sát đáy sau cleanup/GC chứ không chỉ giá trị đỉnh.
- Kiểm tra liệu số lượng resource có plateau hay tiếp tục tăng.
- Thay đổi cardinality dữ liệu có kiểm soát và xem mức tài nguyên phản ứng thế nào.
- Chạy giai đoạn idle hoặc giảm tải để xem resource được giải phóng theo thiết kế không.
- So sánh nhiều lần chạy độc lập và nhiều instance.

Nếu tài nguyên tăng theo số người dùng hoặc dữ liệu nhưng không có giới hạn, đó có thể không phải leak theo nghĩa kỹ thuật nhưng vẫn là rủi ro capacity cần xử lý.

## 10. Ví dụ kế hoạch kiểm thử kéo dài cho checkout

Giả sử dịch vụ checkout xử lý giao dịch, gọi Order Service và Payment Provider, ghi database và phát message sang queue. Nhóm muốn xác minh hệ thống duy trì hiệu năng qua một ngày hoạt động mô phỏng và các tác vụ nền.

**Phạm vi:** phiên bản ứng dụng và cấu hình dự kiến production; topology gần production; database và queue thử nghiệm có dữ liệu đại diện; secret và credential thử riêng; không gửi giao dịch thật đến nhà cung cấp thanh toán.

**Workload:** kết hợp xem giỏ hàng, tạo đơn, kiểm tra trạng thái và giao dịch thanh toán giả lập. Tỷ lệ đọc/ghi và phân bố payload lấy từ mô hình sử dụng đã được phê duyệt. Tải có giai đoạn bình thường, các đợt peak ngắn và khoảng giảm tải. Một batch đối soát và một chu kỳ cleanup được chạy trong bài.

**Giả thuyết:** heap sau GC, số connection, queue age và disk usage sẽ ổn định trong dải đã định sau warm-up. Latency p95/p99 và error rate không suy giảm theo thời gian ở cùng mức tải. Nếu cache tăng, kích thước phải plateau theo max size và eviction policy.

**Quan sát:** dashboard hiển thị request rate, SLI giao dịch, latency, GC, RSS, connection pool, database sessions, queue backlog, oldest age, cache entries, disk và log volume. Mỗi metric gắn run ID, version và instance.

**Ngưỡng dừng:** dừng khi error rate/latency vượt ngưỡng, database connection gần giới hạn, disk sắp đầy, queue age tăng vượt giới hạn hoặc telemetry không còn đáng tin cậy. Incident/change contact và người điều khiển generator được chỉ định trước.

**Kết quả giả định:** sau vài giờ, heap sau GC tăng nhẹ rồi ổn định; connection count tăng theo peak nhưng trở về dải nền; queue backlog tăng trong peak rồi giảm; disk log tăng đều nhưng nằm trong retention/capacity. Nếu oldest message age tiếp tục tăng sau peak, nhóm điều tra consumer throughput trước khi kết luận đạt.

**Bằng chứng:** lưu workload profile, phiên bản, cấu hình, thời lượng, dashboard, log, alert event, kết quả đối chiếu, sự kiện batch, phân tích xu hướng và các action. Nếu phát hiện vấn đề, ghi issue, owner và lần chạy xác nhận sau sửa.

Ví dụ cấu hình kế hoạch dưới đây minh họa cách mô tả bài thử; giá trị tải và ngưỡng phải được xác định theo dịch vụ thật:

```yaml
test:
  name: checkout-endurance
  service: checkout
  environment: performance
  build: "checkout-2026.12.1"
  duration: "24h"
  warmup: "60m"
  workload_profile: "checkout-mixed-v3"
  phases:
    - name: steady
      duration: "6h"
      target_rps: 180
    - name: peak_cycles
      duration: "12h"
      pattern: "normal-and-peak"
    - name: background_jobs
      duration: "4h"
      jobs: ["reconciliation", "cleanup"]
    - name: cool_down
      duration: "2h"
      target_rps: 0
  observations:
    - heap_after_gc
    - process_rss
    - open_file_descriptors
    - active_database_connections
    - queue_oldest_message_age
    - p95_latency
    - p99_latency
    - error_rate
    - disk_usage
  stop_conditions:
    - "Service SLO threshold exceeded"
    - "Database connection headroom below approved minimum"
    - "Disk capacity safety threshold reached"
    - "Telemetry data unavailable beyond allowed interval"
  owners:
    test: performance-engineering
    service: checkout-service-owner
    operations: production-operations
```

Thời lượng 24 giờ ở ví dụ chỉ minh họa. Nếu hệ thống có batch chạy hàng tuần hoặc kỳ đối soát cuối tháng, cần mô phỏng hoặc lập bài thử bổ sung cho chu kỳ đó.

## 11. Lưu bằng chứng cho Operational Readiness Review

ORR cần đánh giá khả năng duy trì dịch vụ trong thời gian dài, không chỉ một ảnh chụp hiệu năng tại thời điểm tải cao. Một gói bằng chứng soak test có thể gồm:

| Bằng chứng | Nội dung cần xác nhận | Owner thường phù hợp |
|---|---|---|
| Test plan | Giả thuyết, phạm vi, workload, thời lượng, warm-up và ngưỡng dừng | Performance Engineer / Service Owner |
| Môi trường và phiên bản | Build, config, topology, quota, dataset và phụ thuộc | Development / Platform |
| Workload generator | Profile, run ID, request rate, tính ổn định và metric của generator | Performance Engineer |
| Telemetry | Dashboard, metric, log, trace, độ đầy đủ và timestamp | Observability / Operations |
| Resource trend | Memory, GC, FD, connection, thread, queue, disk và cache | Development / Platform |
| SLI/SLO | Latency, error rate, throughput và chất lượng nghiệp vụ theo thời gian | Service Owner / Operations |
| Alert và runbook | Alert event, người nhận, hành động và kết quả diễn tập | Operations |
| Phân tích bất thường | Timeline, giả thuyết, profile/diagnostic và nguyên nhân | Owner của thành phần liên quan |
| Kết luận và action | Tiêu chí đạt/chưa đạt, giới hạn thử, owner và hạn xử lý | Service Owner |

### Checklist readiness sau soak test

- [ ] Workload profile đại diện cho các luồng và chu kỳ vận hành quan trọng.
- [ ] Môi trường, phiên bản, cấu hình và dữ liệu thử được ghi lại.
- [ ] Thời lượng bao phủ các chu kỳ runtime và tác vụ định kỳ liên quan.
- [ ] Load generator không phải nút thắt và được theo dõi riêng.
- [ ] Telemetry đủ đầy, timestamp nhất quán và có thể liên kết với run ID.
- [ ] Memory, file descriptor, socket, thread, connection và handle không có xu hướng tăng không kiểm soát.
- [ ] Queue backlog, oldest age, disk, log, cache và cardinality nằm trong giới hạn.
- [ ] Latency, error rate, throughput và SLI/SLO không suy giảm ngoài tiêu chí.
- [ ] Headroom còn đủ ở cuối bài thử và sau các chu kỳ peak/batch.
- [ ] Cảnh báo được kích hoạt và chuyển đến đúng người trong phạm vi thử.
- [ ] Các bất thường có phân tích, owner, hành động và kết quả kiểm tra lại.
- [ ] Giới hạn của bài thử và các chu kỳ chưa được mô phỏng được ghi rõ.

Nếu thiếu dữ liệu hoặc bài thử không bao phủ chu kỳ quan trọng, trạng thái nên là chưa đủ bằng chứng thay vì mặc định đạt. Người có thẩm quyền cần xem xét rủi ro còn lại và quyết định có cần thêm kiểm thử, giới hạn rollout hoặc biện pháp giám sát tăng cường.

## 12. Những sai lầm thường gặp

- **Chạy bài thử quá ngắn:** không bao phủ chu kỳ cleanup, batch hoặc leak chậm. Chọn thời lượng theo nhịp vận hành và tốc độ tích lũy có thể quan sát.
- **Dùng workload không đại diện:** lặp một endpoint đơn giản không kích hoạt các đường xử lý và phụ thuộc quan trọng. Mô phỏng tỷ lệ nghiệp vụ và dữ liệu phù hợp.
- **Không theo dõi load generator:** generator bị nghẽn có thể khiến tải thực thấp hơn kế hoạch và tạo kết quả tốt giả.
- **Bỏ qua warm-up hoặc loại dữ liệu tùy tiện:** JIT và cache warm-up có thể làm méo xu hướng; cần tách giai đoạn theo kế hoạch và lưu dữ liệu gốc.
- **Chỉ xem memory:** leak có thể nằm ở socket, file descriptor, thread, queue, disk, database session hoặc cloud resource.
- **Chỉ xem giá trị trung bình:** p95/p99 và oldest queue age có thể xấu đi trong khi average vẫn ổn.
- **Không so sánh cửa sổ tải tương đương:** thay đổi workload có thể bị nhầm thành suy giảm tích lũy.
- **Tăng giới hạn để che leak:** tăng heap hoặc connection limit có thể trì hoãn lỗi nhưng không loại bỏ nguyên nhân.
- **Không quan sát sau khi giảm tải:** giai đoạn idle/cleanup giúp phân biệt tài nguyên được giữ hợp lệ với tài nguyên bị rò rỉ.
- **Bỏ qua tác vụ định kỳ:** backup, compaction, rotation và batch có thể tạo vấn đề chỉ xuất hiện theo chu kỳ.
- **Không lưu giới hạn thử nghiệm:** kết quả tốt trong môi trường nhỏ hoặc thiếu một phụ thuộc không chứng minh production tương đương.
- **Không chạy lại sau khi sửa:** một lần sửa code hoặc cấu hình chưa chứng minh leak đã được giải quyết.

Kiểm thử kéo dài cung cấp góc nhìn theo thời gian về sức khỏe và năng lực của dịch vụ. Khi workload đại diện, telemetry đáng tin cậy, tiêu chí được thống nhất trước và xu hướng tài nguyên được phân tích qua nhiều chu kỳ, nhóm có thể phát hiện sớm leak và suy giảm tích lũy. Kết quả đó giúp Service Owner, Development, Platform và Operations quyết định dịch vụ đã có đủ headroom, cảnh báo và quy trình hỗ trợ để vận hành production hay cần khắc phục thêm.
