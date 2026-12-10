# Kiểm tra độ trễ hoặc tỷ lệ lỗi tăng dần theo thời gian

Một dịch vụ có thể vượt qua load test ngắn nhưng suy giảm sau nhiều giờ vận hành. Độ trễ p95 có thể tăng từ từ, tỷ lệ timeout nhích lên theo từng cửa sổ đo, queue tích tụ, connection pool ngày càng bận hoặc bộ nhớ tăng sau mỗi chu kỳ xử lý. Những thay đổi này thường khó thấy nếu chỉ nhìn một ảnh chụp metric hoặc chỉ kiểm tra kết quả trung bình của toàn bộ lần chạy.

Kiểm thử chạy dài hạn (soak test hoặc endurance test) giúp phát hiện các vấn đề tích lũy và xu hướng suy giảm theo thời gian. Trọng tâm là quan sát một workload đại diện đủ lâu, ghi nhận metric theo cửa sổ nhất quán, phân biệt xu hướng thật với biến động ngẫu nhiên và tìm nguyên nhân trước khi hệ thống vi phạm SLO.

Bài học này thuộc chương **Chạy dài hạn** của module **kiểm thử độ tin cậy**. Mục tiêu là thiết kế bài test có thể phát hiện độ trễ hoặc tỷ lệ lỗi tăng dần, xác định tín hiệu cần theo dõi, phân tích xu hướng và lưu bằng chứng để tái hiện cũng như khắc phục.

## 1. Vì sao cần kiểm tra xu hướng theo thời gian?

Một lỗi tích lũy có thể không làm hệ thống thất bại ngay. Ban đầu dịch vụ vẫn đáp ứng tốt, nhưng mỗi request hoặc mỗi chu kỳ tạo thêm một lượng tài nguyên chưa được giải phóng. Sau một khoảng thời gian, phần tài nguyên còn lại không đủ để duy trì hiệu năng.

Một số ví dụ:

- **Memory leak:** bộ nhớ tăng dần sau mỗi request hoặc batch; đến một ngưỡng thì garbage collection kéo dài hoặc tiến trình bị OOM kill.
- **Connection leak:** connection không được trả về pool; số connection đang sử dụng tăng dần, cuối cùng request phải chờ hoặc timeout.
- **Queue accumulation:** tốc độ message đến cao hơn tốc độ xử lý trong thời gian dài; backlog và tuổi message tăng dù hệ thống chưa quá tải tức thời.
- **Retry accumulation:** dependency chậm khiến request retry nhiều lần; lưu lượng nội bộ tăng, làm latency và error rate tăng theo.
- **Cache growth hoặc churn:** cache tăng kích thước, eviction diễn ra thường xuyên hoặc tỷ lệ hit giảm dần khi working set thay đổi.
- **Storage degradation:** log, file tạm, dữ liệu test hoặc index tăng làm disk gần đầy và I/O chậm hơn.
- **Database contention:** transaction dài, lock tồn tại lâu hoặc connection pool bị chiếm; thời gian chờ tăng theo khối lượng dữ liệu.
- **Resource fragmentation:** heap, memory hoặc storage bị phân mảnh, khiến chi phí cấp phát và xử lý tăng.
- **Credential hoặc session lifecycle:** token, session, certificate hoặc lease hết hạn theo chu kỳ làm phát sinh lỗi sau một khoảng thời gian.
- **Clock, scheduler hoặc background task:** công việc định kỳ trùng nhau, tạo ra những đợt tăng tải lặp lại.

Một bài kiểm thử ngắn có thể kết thúc trước khi các điều kiện trên tích lũy đủ để bộc lộ. Vì vậy, thời lượng test phải được chọn dựa trên chu kỳ vận hành và cơ chế lỗi cần phát hiện, không chỉ dựa trên thời gian chạy thuận tiện.

## 2. Phân biệt tăng dần với spike, step change và chu kỳ

Trước khi kết luận có regression theo thời gian, cần nhận diện hình dạng của dữ liệu.

| Dạng biến động | Biểu hiện | Ví dụ nguyên nhân | Cách điều tra |
|---|---|---|---|
| Gradual trend | Metric tăng hoặc giảm đều qua nhiều cửa sổ | Leak, backlog, cache churn, pool exhaustion | Phân tích slope và tương quan với tài nguyên |
| Spike | Tăng mạnh trong thời gian ngắn rồi trở lại | Batch job, traffic burst, GC pause, dependency hiccup | Đối chiếu event và metric trong cửa sổ spike |
| Step change | Metric chuyển sang mức mới rồi duy trì | Deploy, cấu hình, quota hoặc topology thay đổi | Tìm change event gần thời điểm chuyển mức |
| Periodic pattern | Tăng giảm theo chu kỳ | Cron job, backup, refresh token, batch schedule | So sánh theo chu kỳ và lịch tác vụ |
| Load-driven change | Metric tăng cùng arrival rate hoặc concurrency | Nhu cầu tăng thật | Chuẩn hóa theo tải và so sánh cùng profile |
| Noise | Dao động không có hướng ổn định | Sampling, traffic mix, số mẫu thấp | Tăng cửa sổ hoặc số quan sát; dùng thống kê robust |

Không phải mọi xu hướng tăng latency đều là lỗi tích lũy. Nếu arrival rate tăng theo thời gian hoặc operation mix chuyển sang nhiều giao dịch ghi hơn, latency có thể tăng vì workload đã thay đổi. Cần ghi lại tải đầu vào và cấu trúc request để phân biệt nguyên nhân.

Một dấu hiệu đáng chú ý là **metric suy giảm khi tải đầu vào giữ ổn định**. Ví dụ, arrival rate và operation mix gần như không đổi nhưng p95, queue age và connection wait tăng dần. Đây là tín hiệu cần điều tra resource leak, backlog, cache hoặc dependency.

## 3. Thiết kế workload chạy dài hạn

Soak test cần mô phỏng hoạt động có ý nghĩa trong một khoảng thời gian đủ để các vấn đề tích lũy xuất hiện.

### 3.1. Chọn profile tải đại diện

Workload nên phản ánh:

- Arrival rate hoặc concurrency thường gặp trong vận hành.
- Tỷ lệ đọc/ghi và các hành trình nghiệp vụ quan trọng.
- Kích thước payload và phân bố dữ liệu.
- Tần suất gọi database, cache, queue và dependency bên ngoài.
- Hành vi retry của client và worker.
- Session duration, think time và thao tác nền.
- Các tác vụ định kỳ có thể chạy trong thời gian test.

Không nên chỉ gửi một endpoint nhẹ liên tục nếu mục tiêu là đánh giá toàn bộ hành trình người dùng. Ví dụ, order flow có thể bao gồm đọc sản phẩm, kiểm tra tồn kho, tạo đơn, ghi database, phát message và cập nhật trạng thái. Mỗi bước tạo ra áp lực khác nhau lên hệ thống.

### 3.2. Giữ tải ổn định và có kiểm soát

Một test dài hạn thường có các giai đoạn:

1. **Warm-up:** đưa cache, connection pool và các thành phần nền vào trạng thái hoạt động đại diện.
2. **Baseline window:** ghi nhận metric khi workload đã ổn định trước khi bắt đầu cửa sổ đo chính.
3. **Sustained execution:** duy trì workload theo profile đã định.
4. **Observation checkpoints:** kiểm tra xu hướng và trạng thái theo từng khoảng thời gian.
5. **Recovery/ramp-down:** giảm tải có kiểm soát, quan sát backlog và tài nguyên có trở về mức bình thường không.
6. **Final reconciliation:** đối soát giao dịch, message, dữ liệu và tài nguyên còn lại.

Warm-up và baseline không nên bị gộp vào cửa sổ đo chính nếu chúng có trạng thái khác steady-state. Hãy lưu timestamp của từng giai đoạn để phân tích đúng.

### 3.3. Chọn thời lượng test

Thời lượng phụ thuộc cơ chế lỗi:

- Memory leak có thể cần nhiều giờ hoặc nhiều chu kỳ xử lý mới thể hiện rõ.
- Queue accumulation có thể bộc lộ nhanh nếu tốc độ tiêu thụ thấp hơn tốc độ đến.
- Session/token expiry cần chạy qua ít nhất một chu kỳ hết hạn có liên quan.
- Batch hoặc backup interaction cần bao phủ thời điểm tác vụ định kỳ chạy.
- Cache growth cần đủ thời gian để working set thay đổi và eviction xuất hiện.
- Database growth hoặc index degradation có thể cần dữ liệu lớn và thời gian dài hơn.

Không có quy tắc rằng mọi soak test phải chạy 24 giờ hoặc 72 giờ. Chọn thời lượng dựa trên giả thuyết, chu kỳ vận hành và tốc độ tích lũy dự kiến. Nếu chưa biết chu kỳ, pilot run và dữ liệu vận hành có thể giúp ước lượng thời lượng ban đầu.

## 4. Định nghĩa metric và cửa sổ đo

Để nhận diện xu hướng, các lần đo phải có định nghĩa nhất quán. Mỗi metric cần có tên, đơn vị, phạm vi, nguồn và cách tổng hợp.

### 4.1. Độ trễ

Theo dõi ít nhất:

- p50: độ trễ trung vị.
- p95: ngưỡng mà 95% request có latency bằng hoặc thấp hơn.
- p99: giúp thấy đuôi phân phối và các request rất chậm.
- Timeout rate và thời gian chờ dependency.
- Latency theo endpoint, tenant hoặc hành trình quan trọng.

Không chỉ lưu average latency. Trung bình có thể che giấu một nhóm request rất chậm. Histogram hoặc dữ liệu phân vị theo cửa sổ giúp theo dõi đuôi phân phối tốt hơn.

Phải giữ cùng định nghĩa latency giữa các cửa sổ: client end-to-end, ingress, service processing hay dependency duration. Không so sánh p95 của client với p95 nội bộ rồi kết luận chúng thể hiện cùng một phép đo.

### 4.2. Tỷ lệ lỗi

Tỷ lệ lỗi cần có mẫu số rõ ràng:

\[
Error\ Rate = \frac{Failed\ Requests}{Eligible\ Requests}\times 100\%
\]

Nhóm cần định nghĩa request nào được tính vào Eligible Requests. Ví dụ, loại request không hợp lệ do client có thể được tách riêng; timeout do dependency hoặc lỗi server thường thuộc phạm vi reliability. Không thay đổi mẫu số giữa các cửa sổ vì điều đó có thể tạo xu hướng giả.

Nên phân loại lỗi:

- Server error và application exception.
- Timeout và deadline exceeded.
- Dependency error.
- Rate limit hoặc load shedding.
- Client cancellation.
- Data validation hoặc invariant violation.
- Retry exhaustion và dead-letter event.

Một error rate tổng hợp có thể che giấu loại lỗi đang tăng. Ví dụ, HTTP 5xx ổn định nhưng timeout dependency tăng, hoặc request thành công nhưng số giao dịch pending không đối soát được tăng.

### 4.3. Tín hiệu tài nguyên và hàng đợi

| Nhóm | Metric gợi ý | Dấu hiệu tích lũy |
|---|---|---|
| Memory | Heap, RSS, allocation rate, GC pause | Bộ nhớ nền tăng qua từng chu kỳ; GC kéo dài |
| CPU | Utilization, throttling, run queue | CPU tăng trong khi throughput không tăng |
| Connection | Active/idle, wait time, pool exhaustion | Active connection tăng, idle giảm, wait tăng |
| Thread/worker | Active thread, queue wait, worker count | Thread bị giữ lâu hoặc worker không giải phóng |
| Queue | Depth, oldest message age, consumer lag | Backlog và tuổi message tăng liên tục |
| Database | Lock wait, slow query, connection, replication lag | Transaction chờ lâu hoặc replica ngày càng tụt |
| Cache | Hit ratio, eviction, size, miss rate | Hit ratio giảm hoặc eviction tăng |
| Storage | Disk usage, IOPS, latency, temp files | Dung lượng tăng và I/O chậm |
| Network | Retransmission, packet loss, connection reset | Lỗi kết nối hoặc retry tăng theo thời gian |

Metric tài nguyên giúp giải thích nguyên nhân, còn SLI hướng đến người dùng cho biết tác động thực tế. Cần liên kết hai lớp này bằng cùng timestamp và Run ID.

## 5. Tạo time series có thể so sánh

Một time series là chuỗi quan sát của cùng metric theo thời gian. Với soak test, cần ghi metric theo cửa sổ cố định, chẳng hạn mỗi phút hoặc mỗi năm phút tùy tốc độ thay đổi và độ phân giải cần thiết.

Mỗi điểm dữ liệu nên có:

- Timestamp UTC hoặc timestamp có offset rõ ràng.
- Run ID và experiment ID.
- Metric name, unit và aggregation window.
- Service, endpoint, tenant hoặc failure domain.
- Load profile, arrival rate và operation mix tương ứng.
- Phiên bản ứng dụng và cấu hình.
- Nguồn dữ liệu và trạng thái chất lượng.

Ví dụ bảng quan sát:

| Thời điểm | Arrival rate | p95 latency | Error rate | Queue depth | Heap sau GC |
|---|---:|---:|---:|---:|---:|
| 00:10 | 500 RPS | 180 ms | 0,10% | 120 | 1,8 GiB |
| 00:30 | 500 RPS | 185 ms | 0,11% | 125 | 1,9 GiB |
| 00:50 | 502 RPS | 205 ms | 0,14% | 180 | 2,1 GiB |
| 01:10 | 498 RPS | 230 ms | 0,20% | 310 | 2,4 GiB |
| 01:30 | 501 RPS | 275 ms | 0,32% | 520 | 2,8 GiB |

Đây là dữ liệu minh họa. Tải đầu vào gần như giữ ổn định trong khi latency, error rate, queue và heap tăng. Tổ hợp này gợi ý một vấn đề tích lũy cần điều tra. Chỉ từ bảng chưa thể kết luận memory leak; cần xem heap sau GC, allocation, connection, trace và các sự kiện nền.

## 6. Phân tích xu hướng thay vì nhìn từng điểm

Một điểm metric tăng không đủ chứng minh regression. Hãy xem xu hướng qua nhiều cửa sổ và đánh giá mức tăng có ý nghĩa vận hành hay không.

### 6.1. So sánh các cửa sổ

Có thể chia test thành các cửa sổ cùng độ dài, ví dụ 10 phút:

- Baseline: cửa sổ ổn định trước khi bắt đầu đo.
- Early: phần đầu của sustained execution.
- Middle: giai đoạn giữa.
- Late: giai đoạn cuối.

So sánh median, p95, error rate, queue age và resource metrics giữa các cửa sổ. Cần giữ cùng tải, operation mix và điều kiện môi trường. Nếu metric tăng đều qua nhiều cửa sổ, khả năng có xu hướng tích lũy cao hơn một spike đơn lẻ.

Một cách đơn giản là tính mức thay đổi tương đối:

\[
Relative\ Change = \frac{Late-Baseline}{Baseline}\times100\%
\]

Công thức phù hợp khi baseline dương và metric có ý nghĩa so sánh theo tỷ lệ. Với metric có baseline gần 0, nên dùng mức chênh lệch tuyệt đối hoặc ngưỡng nghiệp vụ thay vì phần trăm có thể phóng đại.

### 6.2. Ước lượng slope

Có thể ước lượng xu hướng bằng hồi quy tuyến tính trên các điểm theo thời gian:

\[
y_t = \beta_0 + \beta_1t + \epsilon_t
\]

Trong đó:
- \(y_t\) là metric ở thời điểm t.
- \(\beta_0\) là mức nền ước lượng.
- \(\beta_1\) là slope, tức mức thay đổi theo đơn vị thời gian.
- \(\epsilon_t\) là phần biến động chưa giải thích.

Nếu slope dương với latency hoặc error rate, metric có xu hướng tăng. Tuy nhiên, slope chỉ hữu ích khi điều kiện tương đối ổn định và mô hình phù hợp. Một trend phi tuyến, spike hoặc chu kỳ có thể khiến hồi quy tuyến tính gây hiểu nhầm.

Với dữ liệu có outlier, có thể dùng median theo cửa sổ hoặc phương pháp robust như Theil–Sen để ước lượng slope ít nhạy với điểm bất thường. Hãy ghi rõ phương pháp được dùng và đơn vị, ví dụ milliseconds per hour hoặc percentage points per hour.

### 6.3. Phân biệt phần trăm và percentage points

Nếu error rate tăng từ 0,1% lên 0,2%, đó là:
- Tăng 0,1 percentage point.
- Tăng 100% theo tỷ lệ tương đối.

Hai cách diễn đạt không giống nhau. Báo cáo cần nói rõ đang mô tả mức chênh lệch tuyệt đối hay thay đổi tương đối để tránh phóng đại hoặc làm nhẹ tác động.

## 7. Phát hiện xu hướng bằng các phương pháp thống kê

Không nhất thiết phải dùng mô hình phức tạp. Chọn phương pháp theo mục tiêu, độ nhiễu và số lượng dữ liệu.

### 7.1. Moving average và moving median

Moving average làm mượt dao động ngắn bằng cách lấy trung bình trên một cửa sổ trượt. Moving median dùng trung vị nên ít bị ảnh hưởng bởi spike đơn lẻ.

Ví dụ, với p95 latency được ghi mỗi phút, moving median 10 phút giúp quan sát mức nền gần đây. Cửa sổ quá ngắn sẽ phản ứng với noise; cửa sổ quá dài có thể phát hiện chậm. Chọn kích thước cửa sổ theo thời gian phản ứng cần thiết và chu kỳ của hệ thống.

### 7.2. EWMA

Exponentially Weighted Moving Average (EWMA) đặt trọng số lớn hơn cho quan sát gần đây:

\[
EWMA_t = \alpha x_t + (1-\alpha)EWMA_{t-1}
\]

Trong đó \(0<\alpha\leq1\). Alpha lớn phản ứng nhanh với thay đổi mới nhưng nhạy với noise; alpha nhỏ làm mượt hơn nhưng phát hiện chậm hơn. Cần chọn alpha bằng pilot và xác minh trên dữ liệu lịch sử.

### 7.3. CUSUM

Cumulative Sum (CUSUM) tích lũy độ lệch so với mức tham chiếu để phát hiện thay đổi nhỏ nhưng kéo dài. Phương pháp này hữu ích khi từng điểm riêng lẻ chưa vượt threshold nhưng sai lệch lặp lại theo cùng hướng.

CUSUM cần tham số tham chiếu và ngưỡng cảnh báo phù hợp. Không nên lấy cấu hình mặc định mà không kiểm tra false positive và detection delay trên dữ liệu của dịch vụ.

### 7.4. Threshold kết hợp thời lượng

Một quy tắc vận hành dễ hiểu là cảnh báo khi metric vượt ngưỡng trong nhiều cửa sổ liên tiếp. Ví dụ: p95 vượt mục tiêu trong 5 cửa sổ một phút liên tiếp, đồng thời error rate hoặc queue age cũng xấu đi.

Cách này giảm alert do spike ngắn. Tuy nhiên, nếu cửa sổ quá dài, cảnh báo sẽ đến muộn. Cần cân bằng giữa tốc độ phát hiện, độ nhiễu và mức ảnh hưởng.

Không dùng một threshold duy nhất cho mọi workload. Baseline, peak, near-limit và degraded/failover có thể cần ngưỡng riêng đã được xác định trước.

## 8. Chuẩn hóa theo tải và kiểm soát yếu tố gây nhiễu

Độ trễ tăng dần có thể chỉ là hệ quả của tải tăng. Để xác định vấn đề tích lũy, cần so sánh các cửa sổ có tải và operation mix tương đương hoặc chuẩn hóa theo tải.

Theo dõi cùng lúc:
- Arrival rate và concurrency.
- Completed throughput.
- Operation mix và payload size.
- Tỷ lệ cache hit/miss.
- Background job và batch schedule.
- Autoscaling event và replica count.
- Phiên bản, cấu hình và dependency health.

Nếu arrival rate tăng 20% và p95 tăng 15%, chưa thể kết luận có leak. Nếu arrival rate ổn định nhưng p95 tăng 50%, queue age và connection wait cùng tăng, cần điều tra sâu hơn.

Có thể dùng một nhóm control hoặc chạy cùng workload trên một baseline environment để so sánh. Nếu không có control, lưu baseline trước test và ghi các event có thể gây nhiễu. Không thay đổi cấu hình giữa chừng mà không đánh dấu; nếu cần thay đổi để điều tra, hãy tách giai đoạn hoặc run riêng.

## 9. Liên kết latency và error rate với nguyên nhân tích lũy

Latency và error rate thường liên hệ với nhau. Khi request chờ lâu, deadline có thể hết hạn, client retry và tỷ lệ lỗi tăng. Tuy nhiên, cũng có trường hợp error rate tăng trước latency, ví dụ connection pool bị cạn khiến request bị từ chối nhanh.

Một số mẫu hình thường gặp:

| Quan sát | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| p95 tăng, heap sau GC tăng | Memory leak hoặc working set tăng | Heap trend, allocation profile, object retention |
| p95 tăng, active connections tăng, idle giảm | Connection leak hoặc pool sizing | Pool metrics, connection lifecycle, stack trace |
| Error rate và queue age cùng tăng | Consumer chậm hoặc downstream bị nghẽn | Arrival/completion rate, consumer lag, dependency latency |
| Retry tăng trước error rate | Dependency chậm, timeout hoặc retry policy quá rộng | Retry count, trace, timeout budget |
| p99 tăng theo chu kỳ | GC, batch job, backup hoặc scheduled task | GC log, scheduler event, disk/network metrics |
| Cache hit giảm, DB latency tăng | Cache churn, working set thay đổi hoặc invalidation | Hit ratio, eviction, query rate |
| Latency tăng nhưng CPU thấp | Lock wait, network, storage hoặc dependency wait | DB lock, network retransmission, I/O wait, trace |
| Error rate tăng nhưng latency không tăng | Fast failure, rate limit hoặc circuit breaker | Error class, breaker state, rejected request |

Đây là các giả thuyết chẩn đoán, không phải kết luận tự động. Một nguyên nhân có thể tạo nhiều dấu hiệu và một metric có thể tăng do nhiều nguyên nhân khác nhau.

## 10. Thiết kế checkpoint và điều kiện dừng

Một bài test dài hạn cần có checkpoint định kỳ để phát hiện sớm xu hướng nguy hiểm.

Mỗi checkpoint có thể ghi:
- SLI và latency percentiles.
- Error rate theo loại lỗi.
- Resource usage và xu hướng sau GC.
- Queue depth, oldest message age và consumer lag.
- Connection/thread pool utilization.
- Dependency latency và retry.
- Data invariant và số transaction pending.
- Event mới kể từ checkpoint trước.

Điều kiện dừng nên được xác định trước. Ví dụ:

- Critical SLI vi phạm ngưỡng an toàn trong thời gian quy định.
- Error rate vượt giới hạn đã phê duyệt.
- Queue age hoặc backlog tiếp tục tăng và không có dấu hiệu ổn định.
- Memory, disk hoặc connection tiến gần giới hạn có thể làm môi trường mất an toàn.
- Dữ liệu bị ghi trùng, mất hoặc sai invariant.
- Fault hoặc workload vượt phạm vi tenant/môi trường.
- Monitoring mất khả năng quan sát hoặc không thể gỡ fault.

Không nên chờ đến khi process crash mới dừng. Mục tiêu là thu thập bằng chứng về xu hướng trong điều kiện an toàn, không phải phá hủy môi trường để chứng minh giới hạn.

## 11. Ví dụ phân tích: latency và error rate tăng dần

Giả sử soak test giữ arrival rate khoảng 500 RPS và operation mix ổn định. Theo từng cửa sổ 20 phút, nhóm quan sát:

| Cửa sổ | p95 latency | Error rate | Queue oldest age | Active DB connections |
|---|---:|---:|---:|---:|
| 0–20 phút | 180 ms | 0,10% | 0,4 s | 45 |
| 20–40 phút | 190 ms | 0,11% | 0,6 s | 52 |
| 40–60 phút | 215 ms | 0,15% | 1,2 s | 61 |
| 60–80 phút | 250 ms | 0,22% | 2,8 s | 72 |
| 80–100 phút | 310 ms | 0,38% | 6,5 s | 86 |

Arrival rate và operation mix ổn định, nhưng p95, error rate, queue age và active connection đều tăng. Đây là dấu hiệu suy giảm tích lũy.

Quy trình điều tra:

1. Kiểm tra completed throughput có theo kịp arrival rate không.
2. Xem connection pool: số active, idle, wait time, timeout và connection được trả về.
3. Đối chiếu trace để xác định request chờ ở database, lock hay dependency.
4. Kiểm tra transaction duration và query plan có thay đổi theo kích thước dữ liệu không.
5. Kiểm tra retry và timeout có làm tăng số lần gọi nội bộ không.
6. Xem heap sau GC, thread count và background task để loại trừ các nguyên nhân khác.
7. So sánh với baseline run hoặc control environment nếu có.

Nếu connection wait tăng và connection không được trả về sau khi request hoàn tất, có thể nghi ngờ connection leak. Nếu connection tăng vì transaction dài do lock contention, nguyên nhân khác và biện pháp sửa cũng khác. Chỉ metric tổng hợp không đủ để phân biệt hai trường hợp.

## 12. Ghi nhận kết quả theo từng run

Mỗi lần soak test cần có Run ID, cấu hình, tải và chuỗi metric theo thời gian. Không chỉ lưu giá trị đầu và cuối.

Một manifest có thể chứa:

~~~yaml
experiment_id: REL-SOAK-TREND-006
run_id: REL-SOAK-TREND-006-R01
scenario: sustained-load-latency-drift
environment:
  application_version: "3.4.2"
  topology: "3 replicas across 3 hosts"
  dataset_version: "orders-seed-v5"
  load_profile: "normal-mix-500rps"
  arrival_rate_target_rps: 500
  operation_mix_version: "checkout-mix-v2"

schedule:
  warmup_minutes: 15
  baseline_minutes: 10
  sustained_minutes: 120
  checkpoint_interval_minutes: 10
  rampdown_minutes: 5

metrics:
  latency:
    - request_p50
    - request_p95
    - request_p99
  errors:
    - eligible_request_count
    - failed_request_count
    - error_rate
    - timeout_rate
  resources:
    - heap_after_gc
    - active_db_connections
    - connection_wait_time
    - cpu_utilization
  queues:
    - queue_depth
    - oldest_message_age
    - consumer_lag

trend_rules:
  p95_increase_percent: 30
  error_rate_absolute_limit_percent: 1.0
  consecutive_breaching_windows: 3
  require_load_stability: true

stop_conditions:
  - critical_slo_breach
  - data_invariant_violation
  - resource_safety_threshold
  - test_scope_escape

evidence:
  metrics_run_id: REL-SOAK-TREND-006-R01
  logs_run_id: REL-SOAK-TREND-006-R01
  traces_run_id: REL-SOAK-TREND-006-R01
  checkpoint_report: soak-checkpoints/R01
  reconciliation_report: reconciliation/R01

result:
  trend_detected: null
  suspected_cause: []
  hypothesis_status: pending-review
~~~

Các ngưỡng trong mẫu chỉ minh họa cấu trúc. Dự án cần xác định threshold từ SLO, baseline, mức rủi ro và đặc tính của metric. Không lấy 30% hoặc 1% làm ngưỡng chung cho mọi dịch vụ.

## 13. Phân tích kết quả và kết luận

Sau khi kết thúc, hãy trả lời theo thứ tự:

1. **Workload có hợp lệ không?** Arrival rate, concurrency, operation mix và thời lượng có đạt kế hoạch không?
2. **Baseline có ổn định không?** Có event hoặc thay đổi ngoài dự kiến trước cửa sổ đo không?
3. **Xu hướng có tồn tại không?** Metric tăng qua nhiều cửa sổ hay chỉ có spike/step change?
4. **Tác động người dùng là gì?** SLI, latency, error và hành trình nghiệp vụ có suy giảm không?
5. **Nguyên nhân được hỗ trợ bởi bằng chứng nào?** Metric tài nguyên, trace, log, event và dữ liệu có nhất quán không?
6. **Sau ramp-down, hệ thống có phục hồi không?** Queue, memory, connection, cache và SLI có trở về vùng ổn định không?
7. **Còn giới hạn nào?** Test có bao phủ đủ chu kỳ, dữ liệu, tải và dependency không?

Kết luận có thể chia thành:

- **No sustained trend observed:** không phát hiện xu hướng tăng bền vững trong phạm vi và thời lượng đã thử.
- **Trend detected:** có xu hướng tăng có ý nghĩa; cần xác định nguyên nhân và mức ảnh hưởng.
- **Inconclusive:** workload, telemetry hoặc thời lượng chưa đủ để phân biệt trend với noise.
- **Test invalid:** precondition hoặc load profile không đạt nên không dùng kết quả để đánh giá giả thuyết.

Không kết luận “không có leak” chỉ vì metric cuối cùng chưa vượt giới hạn. Nếu heap tăng đều nhưng chưa đến OOM trong thời lượng test, kết quả vẫn cho thấy xu hướng cần điều tra hoặc cần chạy dài hơn.

## 14. Những sai lầm thường gặp

- **Chỉ so sánh metric đầu và cuối:** bỏ lỡ spike, chu kỳ, step change và thời điểm xu hướng bắt đầu.
- **Chỉ theo dõi average latency:** đuôi phân phối có thể xấu đi trong khi trung bình gần như ổn định.
- **Không giữ tải đầu vào ổn định:** workload thay đổi bị nhầm với suy giảm theo thời gian.
- **Dùng error rate thiếu mẫu số:** thay đổi request volume hoặc cách lọc làm tỷ lệ không còn so sánh được.
- **Bỏ qua queue age:** queue depth có thể ổn định nhưng message cũ vẫn bị trì hoãn lâu.
- **Chỉ nhìn CPU và memory:** bottleneck có thể nằm ở lock, network, storage, connection hoặc dependency.
- **Đặt cửa sổ quá ngắn:** noise làm phát sinh false positive.
- **Đặt cửa sổ quá dài:** xu hướng có thể bị phát hiện muộn và các giai đoạn khác nhau bị trộn.
- **Xóa outlier:** một lần suy giảm nghiêm trọng có thể là failure mode quan trọng.
- **Không theo dõi sau ramp-down:** backlog và retry có thể tiếp tục làm dịch vụ suy giảm.
- **Kết luận quá rộng từ một run:** một bài test không chứng minh mọi tải, dữ liệu hoặc chu kỳ vận hành đều an toàn.
- **Không lưu Run ID và cấu hình:** kết quả không thể truy vết hoặc tái hiện.

## 15. Checklist kiểm tra xu hướng trong long-running test

- [ ] Giả thuyết nêu rõ metric nào có thể tăng và cơ chế tích lũy dự kiến.
- [ ] Workload, operation mix, dữ liệu và thời lượng có tính đại diện.
- [ ] Có warm-up, baseline window, sustained execution và ramp-down.
- [ ] Arrival rate, concurrency và completed throughput được ghi riêng.
- [ ] Latency p50/p95/p99 được ghi theo cửa sổ nhất quán.
- [ ] Error rate có mẫu số, phân loại lỗi và ngưỡng mẫu tối thiểu.
- [ ] Queue depth, oldest message age và consumer lag được theo dõi.
- [ ] Memory sau GC, connection pool, thread, database và storage được quan sát.
- [ ] Metric gắn với timestamp, Run ID, phiên bản và topology.
- [ ] Có phân tích trend qua nhiều cửa sổ, không chỉ so sánh hai điểm.
- [ ] Đã kiểm soát tải, operation mix, deployment và background job.
- [ ] Threshold và stop condition được xác định trước.
- [ ] Outlier được điều tra và giữ dữ liệu gốc.
- [ ] Sau ramp-down đã kiểm tra backlog, dữ liệu và trạng thái phục hồi.
- [ ] Kết luận ghi rõ phạm vi, thời lượng, giới hạn và bằng chứng.

## 16. Ghi nhớ

Kiểm tra độ trễ hoặc tỷ lệ lỗi tăng dần cần một workload ổn định, thời lượng phù hợp với cơ chế tích lũy và chuỗi metric được ghi theo cửa sổ nhất quán. Hãy phân biệt gradual trend với spike, step change, chu kỳ và biến động do tải; theo dõi latency percentiles, error rate có mẫu số, queue age, tài nguyên và tín hiệu nghiệp vụ.

Khi phát hiện xu hướng, dùng metric, log, trace và sự kiện hệ thống để tìm nguyên nhân. Sau khi giảm tải hoặc gỡ fault, tiếp tục xác minh backlog, connection, cache, dữ liệu và SLI có phục hồi hay không. Kết luận chỉ áp dụng cho workload, thời lượng và môi trường đã thử; nếu chưa đủ bằng chứng, hãy ghi rõ điều chưa biết và điều kiện cần kiểm tra tiếp.
