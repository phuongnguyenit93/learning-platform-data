# Thiết lập đường cơ sở cho độ trễ, thông lượng và mức sử dụng tài nguyên

Một dịch vụ có thể vượt qua kiểm thử chức năng nhưng vẫn không đáp ứng được tải production. Khi số người dùng tăng, thời gian phản hồi có thể kéo dài, hàng đợi tích tụ, connection pool cạn hoặc CPU bị throttling. Nếu nhóm không biết hệ thống hoạt động ra sao trong điều kiện bình thường và bắt đầu suy giảm ở mức tải nào, rất khó dự báo năng lực, đặt cảnh báo hoặc quyết định có thể phát hành an toàn hay không.

**Performance baseline (đường cơ sở hiệu năng)** là tập hợp số đo đại diện cho hành vi của dịch vụ dưới một workload và điều kiện môi trường được mô tả rõ. Baseline thường tập trung vào ba nhóm tín hiệu: độ trễ, thông lượng và mức sử dụng tài nguyên. Nó giúp nhóm so sánh các phiên bản, phát hiện suy giảm, ước lượng capacity và đặt ngưỡng vận hành dựa trên bằng chứng.

Baseline không phải một con số duy nhất và cũng không tự động là SLO. Một baseline đáng tin phải gắn với kịch bản tải, dữ liệu, cấu hình hạ tầng, phiên bản phần mềm, dependency và thời điểm đo. Trong Operational Readiness, nhóm cần có baseline đủ đại diện để chứng minh dịch vụ có thể phục vụ tải dự kiến trong giới hạn chất lượng đã thống nhất.

## 1. Ba nhóm chỉ số cốt lõi

### Độ trễ (Latency)

Latency là thời gian từ khi một thao tác bắt đầu tới khi kết quả được trả về hoặc hoàn tất theo định nghĩa đo. Với API đồng bộ, có thể đo từ lúc request tới điểm vào dịch vụ đến khi response được gửi. Với xử lý nền, cần xác định thời gian từ lúc công việc được chấp nhận đến lúc hoàn tất.

Latency thường được biểu diễn bằng millisecond hoặc second. Cần ghi rõ điểm bắt đầu, điểm kết thúc và có bao gồm thời gian chờ ở gateway, queue hoặc dependency hay không.

### Thông lượng (Throughput)

Throughput là lượng công việc hệ thống hoàn thành trong một đơn vị thời gian. Tùy dịch vụ, có thể đo bằng request/second (RPS), transaction/second (TPS), message/second, job/minute hoặc record/second.

Phân biệt số request nhận vào với số request hoàn tất thành công. Một hệ thống có thể nhận 5.000 request/second nhưng chỉ xử lý xong 3.000 request/second; phần còn lại đang chờ, timeout hoặc thất bại. Với capacity, thông lượng hoàn tất và chất lượng của kết quả quan trọng hơn số request được đẩy vào.

### Mức sử dụng tài nguyên (Resource Utilization)

Resource utilization mô tả mức tài nguyên mà workload đang tiêu thụ so với khả năng được cấp hoặc giới hạn. Những tài nguyên thường theo dõi gồm:

- CPU usage, CPU throttling và run queue.
- Memory working set, heap, garbage collection và OOM events.
- Disk capacity, IOPS, throughput, latency và queue depth.
- Network bandwidth, packet loss, connection count và retransmission.
- Database connections, query latency, locks, I/O và replication lag.
- Thread pool, connection pool, worker concurrency và queue depth.
- Container requests/limits, node allocatable resources và pod scheduling.

Utilization cao không phải lúc nào cũng là lỗi; một hệ thống có thể sử dụng CPU hiệu quả ở mức cao khi latency vẫn ổn định. Ngược lại, utilization thấp không chứng minh dịch vụ khỏe nếu request đang chờ lock, bị giới hạn quota hoặc phụ thuộc vào một hệ thống bên ngoài chậm.

## 2. Baseline khác gì với SLO và capacity limit?

Ba khái niệm liên quan nhưng phục vụ mục đích khác nhau:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Performance baseline | Hệ thống đang hoạt động thế nào dưới workload và môi trường đã mô tả? | p95 latency 180 ms ở 800 RPS, CPU 55% |
| SLO | Mức chất lượng nào dịch vụ cần duy trì? | 99% request hoàn tất dưới 300 ms trong 30 ngày |
| Capacity limit | Hệ thống có thể xử lý tới đâu trước khi vi phạm chất lượng hoặc cạn tài nguyên? | Khoảng 1.200 RPS trước khi p95 vượt 300 ms |

Baseline cung cấp dữ liệu quan sát. SLO thể hiện mục tiêu chất lượng. Capacity limit là giới hạn thực tế cần xác định qua kiểm thử và vận hành. Không nên lấy baseline hiện tại làm SLO mà chưa xem xét nhu cầu người dùng, cũng không nên lấy giới hạn lý thuyết của hạ tầng làm capacity có thể cam kết.

## 3. Xác định workload trước khi đo

Số đo chỉ có ý nghĩa khi biết hệ thống đang làm công việc gì. Hai lần kiểm thử cùng RPS có thể tạo kết quả rất khác nếu một lần chỉ đọc cache còn lần kia thực hiện ghi database, gọi payment provider và phát message.

Trước khi xây dựng baseline, hãy mô tả workload:

1. **Tỷ lệ thao tác:** phần trăm read/write, API endpoint, giao dịch hoặc loại job.
2. **Kích thước dữ liệu:** request payload, response size, record count và phân bố dữ liệu.
3. **Mức đồng thời:** số user, connection, worker hoặc request đang hoạt động cùng lúc.
4. **Mẫu lưu lượng:** steady load, burst, peak hour, batch window và mùa vụ.
5. **Tính phân bố:** traffic theo tenant, vùng, nhóm người dùng hoặc loại giao dịch.
6. **Dependency:** số lần gọi, timeout, retry, cache hit ratio và mức tải phát sinh ở hệ thống phụ thuộc.
7. **Hành vi người dùng:** think time, session length, tỷ lệ bỏ request và cách client retry.
8. **Điều kiện dữ liệu:** kích thước database, cache warm/cold, index và mức độ phân mảnh.

Nên chọn các kịch bản đại diện cho luồng nghiệp vụ quan trọng và các trường hợp có chi phí xử lý khác nhau. Ví dụ, với Order API, tạo đơn có thể gây ghi database và gọi thanh toán; tra cứu đơn chủ yếu đọc dữ liệu; báo cáo tổng hợp có thể tạo truy vấn nặng. Không nên dùng một endpoint nhẹ để đại diện cho toàn bộ dịch vụ.

## 4. Đo latency đúng cách

### Không chỉ nhìn giá trị trung bình

Latency trung bình dễ hiểu nhưng có thể che khuất một nhóm request rất chậm. Ví dụ, 95% request hoàn tất trong 100 ms nhưng 5% còn lại mất 3 giây; trung bình có thể không cho thấy rõ trải nghiệm của nhóm bị ảnh hưởng.

Nên theo dõi phân phối latency và các percentile:

- **p50:** một nửa số request hoàn tất trong hoặc dưới giá trị này; thể hiện trải nghiệm điển hình.
- **p90:** 90% request hoàn tất trong hoặc dưới giá trị này.
- **p95:** 95% request hoàn tất trong hoặc dưới giá trị này; thường hữu ích để theo dõi đuôi phân phối.
- **p99:** 99% request hoàn tất trong hoặc dưới giá trị này; nhạy với những request rất chậm.
- **Maximum:** request chậm nhất trong tập đo; dễ bị ảnh hưởng bởi một outlier nhưng có thể giúp điều tra.

Percentile cần được tính từ dữ liệu phân phối đủ chi tiết, chẳng hạn histogram hoặc raw observations phù hợp. Không lấy trung bình p95 của từng instance để suy ra p95 toàn hệ thống. Khi tổng hợp nhiều instance hoặc vùng, cần dùng histogram có bucket tương thích hoặc phương pháp thống kê giữ đúng phân phối.

### Đo ở đúng điểm người dùng trải nghiệm

Latency tại ứng dụng có thể thấp nhưng người dùng vẫn chờ lâu vì thời gian DNS, TLS handshake, gateway, mạng, queue hoặc client. Nên phân biệt:

- End-to-end latency từ góc nhìn người dùng.
- Server-side request latency tại service.
- Dependency latency cho database, cache, API bên ngoài và broker.
- Queue wait time và processing time đối với công việc bất đồng bộ.

Distributed tracing giúp phân rã thời gian theo từng span. Tuy nhiên, sampling có thể bỏ qua một số request và trace không thay thế metric tổng hợp để theo dõi xu hướng.

### Phân đoạn dữ liệu

Không nên chỉ xem latency tổng nếu một endpoint hoặc tenant quan trọng có thể bị che bởi phần traffic còn lại. Có thể phân đoạn theo route, loại giao dịch, vùng, phiên bản, status code hoặc tier dịch vụ. Tránh tạo label có cardinality quá cao hoặc chứa dữ liệu cá nhân.

## 5. Đo throughput và chất lượng xử lý

Throughput nên được đo ở điểm công việc thực sự hoàn tất. Với API, có thể tách:

- Incoming request rate.
- Completed request rate.
- Successful request rate.
- Failed hoặc timed-out request rate.
- Retry rate và rejected request rate.

Với hệ thống bất đồng bộ, theo dõi:

- Message hoặc job được publish.
- Message hoặc job được consume và hoàn tất.
- Processing rate theo consumer group.
- Queue depth và tuổi của message lâu nhất.
- Dead-letter count và retry count.

Throughput cao không đồng nghĩa với capacity cao nếu hệ thống đang tạo lỗi, bỏ message hoặc tích tụ backlog. Một worker có thể tiêu thụ message nhanh nhưng xử lý không đúng nghiệp vụ; cần kết hợp số lượng hoàn tất với tính đúng đắn và SLI của luồng.

Trong kiểm thử, cần tránh chỉ đo tốc độ producer gửi dữ liệu. Hãy đo tốc độ hệ thống hoàn tất công việc và thời gian backlog trở về mức bình thường sau burst.

## 6. Đo mức sử dụng và saturation

Utilization cho biết tài nguyên được dùng bao nhiêu; saturation cho biết tài nguyên có đang bị tranh chấp hoặc có công việc phải chờ hay không. Hai khái niệm nên được xem cùng nhau.

| Tài nguyên | Chỉ số cần quan sát | Dấu hiệu suy giảm |
|---|---|---|
| CPU | Usage, throttling, run queue, load | CPU throttling kéo dài, runnable queue tăng, latency tăng |
| Memory | Working set, heap, GC pause, OOM | GC liên tục, memory pressure, container bị OOMKilled |
| Disk | IOPS, throughput, latency, queue depth, free space | I/O wait tăng, queue dài, hết dung lượng hoặc inode |
| Network | Bandwidth, packet loss, retransmit, connection | Mất gói, retransmission, băng thông hoặc connection saturation |
| Database | Active connections, pool wait, query latency, lock wait | Pool cạn, lock kéo dài, query chậm, replication lag |
| Thread/worker | Active threads, queue wait, rejected tasks | Pool bão hòa, task chờ lâu hoặc bị từ chối |
| Message broker | Queue depth, consumer lag, disk và partition usage | Backlog tăng liên tục, message age vượt deadline |
| Kubernetes | Pod resource, node pressure, pending pods, restart | Pod pending, throttling, eviction hoặc node thiếu tài nguyên |

Một ví dụ: CPU ở mức 45% nhưng request latency tăng mạnh có thể do database connection pool bị cạn. Nếu chỉ đặt alert CPU, nhóm sẽ không phát hiện nguyên nhân chính. Baseline cần bao phủ các tài nguyên và điểm chờ có liên quan tới luồng nghiệp vụ.

## 7. Chuẩn hóa điều kiện đo

Để so sánh baseline giữa các lần chạy, cần giữ hoặc ghi lại những điều kiện có thể ảnh hưởng tới kết quả:

- Phiên bản ứng dụng, commit, image digest và cấu hình.
- Instance type, số replica, CPU/memory limit và autoscaling policy.
- Phiên bản runtime, hệ điều hành, database và middleware.
- Region, availability zone, network topology và loại storage.
- Kích thước dữ liệu, trạng thái cache và index.
- Phiên bản dependency, quota và giới hạn bên ngoài.
- Generator tải, vị trí chạy và cấu hình mạng của load generator.
- Thời gian chạy, warm-up, measurement window và thời điểm thu thập.

Nếu thay đổi một trong các điều kiện này, cần ghi lại trong kết quả. Không nên kết luận một phiên bản nhanh hơn chỉ từ hai lần đo chạy trên cấu hình hoặc dữ liệu khác nhau.

Load generator cũng có thể trở thành bottleneck. Nếu máy tạo tải hết CPU, network hoặc connection trước khi dịch vụ đạt giới hạn, kết quả sẽ đánh giá thấp capacity của hệ thống. Cần kiểm tra generator và có thể phân tán tải qua nhiều worker.

## 8. Quy trình xây dựng baseline

Một quy trình có thể thực hiện theo các bước:

1. **Chọn hành trình quan trọng:** xác định endpoint, giao dịch hoặc job đại diện cho người dùng.
2. **Mô tả workload:** tỷ lệ thao tác, payload, concurrency, traffic pattern và dependency.
3. **Chọn chỉ số:** latency percentiles, throughput hoàn tất, error rate, utilization và saturation.
4. **Xác định môi trường:** ghi phiên bản, cấu hình, tài nguyên, dữ liệu và điều kiện mạng.
5. **Làm nóng hệ thống:** cho cache, JIT, connection pool và runtime đạt trạng thái ổn định nếu phù hợp.
6. **Chạy workload ổn định:** duy trì tải đủ lâu để thu thập phân phối đại diện, tránh chỉ lấy vài giây đầu.
7. **Tăng tải có kiểm soát:** quan sát điểm latency, error rate hoặc saturation bắt đầu xấu đi.
8. **Lặp lại:** chạy nhiều lần hoặc ở các thời điểm phù hợp để đánh giá độ biến động.
9. **Phân tích:** tìm bottleneck, xác định capacity dưới điều kiện chất lượng yêu cầu.
10. **Lưu baseline:** ghi kết quả, điều kiện, giới hạn, giả định, owner và ngày đo.

Baseline nên có cả số đo trung bình lẫn phân phối và mức biến động. Với workload thay đổi theo giờ hoặc ngày, có thể xây dựng baseline theo từng profile thay vì một giá trị duy nhất.

## 9. Các loại kiểm thử hiệu năng

| Loại kiểm thử | Mục đích | Cách chạy |
|---|---|---|
| Smoke performance test | Xác nhận dịch vụ đạt mức hiệu năng tối thiểu sau build/deploy | Tải nhỏ, thời gian ngắn, kiểm tra lỗi cấu hình rõ ràng |
| Load test | Đo hành vi ở tải dự kiến hoặc tải bình thường/đỉnh đã biết | Tăng tới mức mục tiêu, giữ tải ổn định và đo latency/throughput |
| Stress test | Tìm giới hạn và hành vi khi vượt tải thiết kế | Tăng tải vượt mức dự kiến, quan sát degradation và recovery |
| Spike test | Kiểm tra phản ứng với burst đột ngột | Tăng tải nhanh từ nền thấp lên đỉnh rồi giảm |
| Soak test | Phát hiện vấn đề tích lũy theo thời gian | Giữ tải ổn định trong thời gian dài, theo dõi memory, leak, queue và resource |
| Scalability test | Đánh giá hiệu quả khi tăng tài nguyên hoặc replica | Tăng capacity theo từng bước và so sánh throughput/latency |
| Failover/performance test | Kiểm tra hiệu năng khi một phần hệ thống mất khả năng phục vụ | Loại bỏ có kiểm soát node/zone/dependency trong môi trường phù hợp |

Các loại test trả lời những câu hỏi khác nhau. Load test giúp xác nhận tải dự kiến; stress test tìm điểm gãy; soak test tìm lỗi tích lũy; scalability test cho biết tăng tài nguyên có tạo thêm năng lực hay không. Không nên dùng một lần load test ngắn để kết luận dịch vụ đủ sức chạy ổn định nhiều ngày.

## 10. Tìm bottleneck theo đường đi của request

Khi latency tăng hoặc throughput không tăng dù tải tiếp tục tăng, cần xác định thành phần giới hạn toàn hệ thống. Một request có thể đi qua gateway, application, cache, database, message broker và API bên ngoài. Bottleneck ở một thành phần có thể làm các thành phần khác chờ và tiêu thụ tài nguyên.

Một cách điều tra:

1. So sánh end-to-end latency với thời gian từng span trong trace.
2. Kiểm tra queue wait, thread pool, connection pool và lock wait.
3. So sánh throughput vào, throughput hoàn tất và error rate ở từng tầng.
4. Kiểm tra CPU, memory, I/O, network và throttling tại node/container.
5. Kiểm tra dependency latency, quota và retry.
6. Xác định resource nào bão hòa trước và thời điểm nó bắt đầu.
7. Thay đổi một yếu tố mỗi lần trong thử nghiệm có kiểm soát để kiểm chứng giả thuyết.

Không nên chỉ tăng CPU hoặc replica ngay khi thấy latency cao. Nếu bottleneck là database lock hoặc API bên ngoài, thêm application instance có thể làm số request cạnh tranh tăng lên và khiến tình hình xấu hơn.

## 11. Ước lượng capacity và headroom

Capacity nên được xác định ở mức tải cao nhất mà dịch vụ vẫn đáp ứng chất lượng đã đặt, không phải mức tải lớn nhất mà tiến trình chưa crash.

Một mô hình đơn giản có thể dùng:

\[
\text{Required Capacity} =
\text{Forecast Peak Load}
\times (1 + \text{Growth Allowance})
\]

Sau đó cần so sánh với năng lực đo được trong điều kiện SLO vẫn đạt, đồng thời giữ headroom cho biến động và lỗi một phần hạ tầng.

Ví dụ, peak forecast là 800 RPS và nhóm dự kiến tăng trưởng 25% trong kỳ lập kế hoạch. Tải thiết kế cần xem xét ít nhất là 1.000 RPS. Nếu một replica chỉ duy trì được 150 RPS trong khi p95 vẫn nằm trong ngưỡng, phép chia đơn giản cho ra khoảng 7 replica; nhưng production còn cần headroom, phân bố tải, giới hạn node, dependency và khả năng mất một replica hoặc zone. Vì vậy, số replica cuối cùng phải được kiểm chứng bằng test và capacity model tổng thể.

Headroom là phần năng lực dự phòng giữa tải hiện tại/dự báo và giới hạn an toàn. Cần xác định headroom theo từng tài nguyên quan trọng, không chỉ CPU. Ví dụ, CPU còn dư nhưng database connection hoặc storage IOPS đã gần giới hạn thì dịch vụ vẫn không có capacity hữu dụng.

Khi lập kế hoạch, hãy xem xét:

- Tăng trưởng người dùng, dữ liệu và số tenant.
- Peak theo giờ, ngày, mùa vụ và chiến dịch.
- Burst do retry, batch hoặc đồng bộ dữ liệu.
- Năng lực khi mất một node, replica hoặc availability zone.
- Thời gian cần để scale và giới hạn quota của nền tảng.
- Tốc độ tăng dữ liệu và nhu cầu storage/backup.
- Tải phát sinh từ observability, security scanning và maintenance.

## 12. Little's Law và quan hệ giữa latency, throughput, concurrency

Trong một hệ thống ổn định, Little's Law mô tả quan hệ giữa số công việc trung bình đang ở trong hệ thống, throughput và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số request hoặc công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình, tính theo công việc mỗi giây.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu dịch vụ hoàn tất 200 request/second và thời gian trung bình mỗi request là 0,25 giây, số request trung bình đang xử lý hoặc chờ trong hệ thống xấp xỉ 50.

Quan hệ này giúp hiểu vì sao latency tăng có thể làm số request đồng thời tăng, giữ nhiều thread và connection hơn, từ đó tăng áp lực lên bộ nhớ và pool. Tuy nhiên, Little's Law giả định hệ thống ổn định và dùng số đo trung bình trên cùng phạm vi; không dùng nó để suy ra p95 hoặc dự báo chính xác hành vi trong burst chưa ổn định.

## 13. Xây dựng ngưỡng và cảnh báo từ baseline

Baseline giúp đặt ngưỡng cảnh báo dựa trên hành vi thực tế. Không nên chọn một ngưỡng chung cho mọi dịch vụ hoặc chỉ cảnh báo khi CPU vượt 90%.

Nên kết hợp:

- SLI/SLO: tỷ lệ request thành công, latency dưới ngưỡng, freshness hoặc job completion.
- Saturation: pool wait, queue depth, CPU throttling, memory pressure, disk latency.
- Burn rate: tốc độ tiêu thụ Error Budget.
- Capacity trend: tăng trưởng lưu lượng và thời gian còn lại trước khi chạm ngưỡng.
- Anomaly: thay đổi đáng kể so với baseline theo cùng khung thời gian, nếu dữ liệu đủ ổn định.

Ngưỡng cần có thời gian duy trì để tránh cảnh báo vì một spike rất ngắn, nhưng không được trì hoãn cảnh báo tới mức người dùng đã chịu ảnh hưởng lâu. Với tài nguyên critical, có thể có cảnh báo sớm khi headroom giảm, sau đó cảnh báo nghiêm trọng khi SLI suy giảm.

Mỗi alert cần có owner, mức độ, dashboard, runbook và hành động đầu tiên. Cảnh báo capacity nên dẫn tới một quyết định: scale, giảm tải, điều tiết traffic, dừng batch hoặc điều tra bottleneck.

## 14. Theo dõi baseline qua các phiên bản

Hiệu năng có thể thay đổi sau khi cập nhật code, runtime, dependency, database schema hoặc hạ tầng. Nên lưu baseline theo version và so sánh các lần phát hành trong cùng điều kiện.

Các chỉ số so sánh có thể gồm:

- p50/p95/p99 latency.
- Completed throughput và success rate.
- CPU/memory per request hoặc per transaction.
- Connection, thread và queue wait.
- Database query latency và I/O.
- Cost hoặc resource consumption trên mỗi đơn vị công việc.

Có thể đặt performance regression budget, ví dụ giới hạn mức tăng p95 hoặc mức giảm throughput được chấp nhận trong pipeline. Ngưỡng cụ thể phải dựa trên mức biến động tự nhiên và yêu cầu SLO. Nếu kết quả thay đổi nhỏ hơn độ nhiễu của phép đo, không nên kết luận regression chỉ từ một lần chạy.

Khi phát hiện regression, cần xác định thay đổi đến từ mã nguồn, cấu hình, dependency, dữ liệu hay môi trường test. Canary và progressive rollout giúp quan sát sự khác biệt trên một phần traffic trước khi mở rộng.

## 15. Ví dụ: thiết lập baseline cho Order API

Giả sử Order API có ba luồng chính: tạo đơn, tra cứu đơn và nhận cập nhật trạng thái từ message broker. Nhóm mô tả workload production dự kiến gồm 60% tra cứu, 25% tạo đơn và 15% cập nhật trạng thái. Payload, dữ liệu và dependency được chuẩn bị gần với môi trường thật.

Sau warm-up và khi chạy steady load ở 800 RPS, nhóm ghi nhận:

| Chỉ số | Baseline mẫu |
|---|---:|
| p50 latency | 75 ms |
| p95 latency | 180 ms |
| p99 latency | 310 ms |
| Completed throughput | 799,6 request/second |
| Success rate | 99,95% |
| Application CPU | 55% |
| Memory working set | 62% giới hạn |
| Database connection pool usage | 68% |
| Queue age cao nhất | 1,2 giây |

Đây là số liệu giả định để minh họa cách ghi baseline, không phải target áp dụng cho mọi API. Nhóm cần lưu điều kiện test và xác minh các chỉ số với workload thật.

Khi tăng tải lên 1.100 RPS, p95 tăng lên 420 ms, pool wait tăng và success rate giảm. CPU application vẫn dưới 70%. Trace cho thấy thời gian chờ database tăng mạnh. Nhóm xác định database connection/IO là bottleneck trước khi CPU application bão hòa.

Từ kết quả này, nhóm không nên chỉ tăng application replica. Cần kiểm tra query, index, transaction duration, pool sizing và capacity database. Sau khi tối ưu, chạy lại test để xác nhận throughput tăng mà p95, error rate và database saturation vẫn nằm trong giới hạn.

## 16. Đưa performance baseline vào Operational Readiness Review

ORR cần kiểm tra baseline có đại diện cho tải dự kiến và có thể truy xuất lại hay không. Một ảnh chụp dashboard không có workload, version và điều kiện đo sẽ khó dùng làm bằng chứng.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Workload | Kịch bản có đại diện cho hành trình và tải production không? | Workload profile, traffic mix, payload và concurrency |
| Measurement | Latency, throughput và utilization được đo ở đâu? | Metric definitions, dashboard, trace và load test report |
| Distribution | Có percentile và error rate, không chỉ average không? | Histogram, p50/p95/p99 và success/failure breakdown |
| Environment | Điều kiện test có gần với production và được ghi lại không? | Version, instance, config, data size, region và dependency |
| Capacity | Đã xác định điểm suy giảm và headroom chưa? | Load/stress test, capacity model, quota và forecast |
| Saturation | Có theo dõi bottleneck ngoài CPU không? | Pool, queue, I/O, memory, network và database metrics |
| Resilience | Hệ thống giữ chất lượng thế nào khi mất một phần tài nguyên? | Failover/performance test và recovery evidence |
| Regression | Có so sánh hiệu năng giữa các release không? | Baseline theo version, CI result và rollout guardrail |
| Operations | Ai nhận cảnh báo và hành động khi headroom giảm? | Alert policy, dashboard, runbook và owner |

Trước buổi review, Technical Owner nên chuẩn bị workload profile, kết quả load test, baseline có version, giới hạn đã biết, capacity forecast, các bottleneck còn mở và kế hoạch theo dõi sau phát hành.

Nếu chưa thể chạy tải production-like, hãy nêu rõ giới hạn của môi trường test, giả định cần xác minh và kế hoạch đo sau khi triển khai. Không nên trình bày số đo staging như bằng chứng chắc chắn cho capacity production nếu tài nguyên hoặc dependency khác biệt đáng kể.

## 17. Những sai lầm thường gặp

- **Chỉ ghi latency trung bình:** không thấy đuôi phân phối và nhóm request rất chậm.
- **Đo request nhận vào thay cho request hoàn tất:** throughput có vẻ cao dù backlog và lỗi đang tăng.
- **Chỉ theo dõi CPU:** bỏ sót database pool, lock, disk I/O, network hoặc queue saturation.
- **Dùng workload không đại diện:** chỉ test endpoint nhẹ hoặc payload quá nhỏ.
- **Không ghi điều kiện môi trường:** không thể so sánh kết quả giữa các lần chạy.
- **Bỏ qua warm-up hoặc cache state:** kết quả dao động do JIT, cache và connection pool chưa ổn định.
- **Để load generator thành bottleneck:** kết quả phản ánh máy tạo tải thay vì dịch vụ.
- **Dùng một ngưỡng cho mọi service:** không xét SLO, workload và mức độ quan trọng.
- **Coi utilization thấp là đủ capacity:** có thể tồn tại bottleneck ở dependency hoặc quota.
- **Tăng replica mà không tìm bottleneck:** có thể làm tăng tải lên database hoặc shared component.
- **Không chạy soak hoặc spike test:** bỏ sót leak, backlog và hành vi khi traffic tăng đột ngột.
- **Không lưu baseline theo version:** khó phát hiện regression sau release.

## 18. Checklist thiết lập baseline trước production

1. Đã xác định luồng nghiệp vụ và workload profile đại diện.
2. Ghi rõ traffic mix, payload, concurrency, burst, dữ liệu và dependency.
3. Có latency p50/p95/p99, throughput hoàn tất, success/error rate.
4. Có resource utilization và saturation cho CPU, memory, disk, network, database, pool và queue.
5. Đo ở điểm người dùng trải nghiệm và phân tách thời gian theo dependency khi cần.
6. Ghi phiên bản ứng dụng, cấu hình, hạ tầng, dữ liệu và điều kiện chạy test.
7. Load generator đủ năng lực và không giới hạn kết quả.
8. Đã chạy load test ở tải dự kiến; stress/spike/soak test theo mức rủi ro.
9. Xác định bottleneck và capacity tại mức chất lượng yêu cầu.
10. Có headroom cho tăng trưởng, burst và lỗi một phần hạ tầng.
11. Có baseline theo version và cách phát hiện performance regression.
12. Alert có owner, ngưỡng, dashboard và runbook.
13. Capacity forecast, giới hạn quota và kế hoạch scale đã được ghi nhận.
14. Rủi ro và giới hạn của môi trường test được ghi rõ trong ORR.

Một performance baseline có thể sử dụng được khi nhóm biết workload nào đã tạo ra số đo, hệ thống được cấu hình ra sao, giới hạn xuất hiện ở đâu và chất lượng bắt đầu suy giảm khi nào. Từ đó, nhóm có thể dự báo capacity, đặt cảnh báo phù hợp và đưa ra quyết định production readiness dựa trên dữ liệu thay vì cảm giác.
