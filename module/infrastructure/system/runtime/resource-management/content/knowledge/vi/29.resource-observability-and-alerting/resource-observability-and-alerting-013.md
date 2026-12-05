# Đặt cảnh báo theo xu hướng cạn tài nguyên và ảnh hưởng dịch vụ

## Vì sao cần cảnh báo theo xu hướng?

Một resource thường không cạn ngay lập tức. CPU có thể tăng dần, heap sau mỗi chu kỳ tải không trở về baseline, file descriptor bị giữ lâu, connection pool ngày càng nhiều borrower chờ hoặc disk tạm giảm dần dung lượng. Nếu chỉ cảnh báo khi chạm hard limit, đội vận hành thường nhận tín hiệu khi request đã timeout, lỗi hoặc process bị kill.

Mục tiêu của resource alerting là phát hiện sớm quá trình tiến gần giới hạn, ước lượng thời gian còn lại trước khi cạn và liên hệ mức sử dụng tài nguyên với ảnh hưởng lên dịch vụ. Một cảnh báo tốt phải trả lời:

- Resource nào đang có nguy cơ cạn và ở instance/workload nào?
- Mức sử dụng đang tăng, ổn định hay giảm?
- Tốc độ tăng hiện tại có thể dẫn tới exhaustion khi nào?
- Request latency, error rate, throughput hoặc SLO đã bị ảnh hưởng chưa?
- Người trực cần kiểm tra dashboard, log, trace hay runbook nào?

Không nên page chỉ vì một gauge cao trong một lần scrape. Cần xem capacity, xu hướng, thời gian duy trì, độ tin cậy của phép đo và tín hiệu ảnh hưởng dịch vụ. Một resource có utilization cao nhưng throughput/latency ổn định có thể là hoạt động bình thường; ngược lại một queue nhỏ nhưng wait duration tăng nhanh có thể báo hiệu sự cố sớm.

## 1. Các khái niệm nền tảng

### 1.1. Capacity, usage, utilization và saturation

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Capacity | Giới hạn hoặc khả năng phục vụ hữu ích | 100 connection, 4 GiB memory limit |
| Usage | Lượng resource đang được sử dụng | 72 connection đang active |
| Utilization | Tỷ lệ usage trên capacity có thể đo được | 72% connection capacity |
| Saturation | Mức nhu cầu vượt khả năng phục vụ, thường thể hiện bằng queue/wait/rejection | 40 borrower đang chờ connection |
| Headroom | Phần capacity còn lại | Còn 28 connection |
| Exhaustion | Không còn capacity hữu ích hoặc đã chạm hard limit | Hết file descriptor, OOM, queue reject |

Utilization cao không tự động có nghĩa là saturation. CPU có thể chạy 85% nhưng vẫn đáp ứng latency; connection pool có thể active 100% nhưng transaction ngắn và không có pending borrower. Ngược lại, pool mới 60% active nhưng request chờ một lock cụ thể có thể đã vi phạm SLO.

### 1.2. Leading indicator và lagging indicator

- Leading indicator báo trước nguy cơ: tốc độ tăng heap, queue wait, pending connection, file descriptor growth, GC pause trend hoặc disk free-space slope.
- Lagging indicator cho biết hậu quả đã xảy ra: request timeout, 5xx, OOM, rejected task, connection acquisition failure hoặc SLO burn.

Nên dùng cả hai. Leading indicator tạo thời gian xử lý; lagging indicator xác nhận tác động và quyết định mức độ khẩn cấp.

### 1.3. Alert, warning và dashboard

- Dashboard giúp người vận hành khám phá trạng thái và xu hướng.
- Warning tạo việc cần điều tra nhưng chưa nhất thiết đánh thức on-call.
- Page/critical alert yêu cầu phản ứng ngay vì dịch vụ đang hỏng hoặc có nguy cơ hỏng trong thời gian ngắn.

Không biến mọi metric thành alert. Alert chỉ nên tồn tại khi có hành động rõ ràng, owner rõ và runbook có ích.

## 2. Chọn nguồn dữ liệu và phạm vi đo

### 2.1. Xác định resource owner

Trước khi viết rule, ghi rõ ai sở hữu resource và nơi lấy capacity:

| Resource | Usage/capacity source | Saturation signal |
|---|---|---|
| CPU | Process/JVM, host hoặc container quota | CPU throttling, run queue, request latency |
| Heap | JVM memory pools và GC | Old-gen occupancy, allocation pressure, GC pause |
| Off-heap/native | BufferPoolMXBean, NMT, RSS/cgroup | Direct buffer usage, native growth, memory pressure |
| Threads | ThreadMXBean, executor, OS/cgroup PID | Active workers, queue wait, PID headroom |
| File descriptors | OS process metrics | Open FD ratio, EMFILE, FD growth |
| Sockets | OS/network metrics, client/server pools | Connection count, pending connect, TIME_WAIT |
| Connection pools | Pool MBeans/metrics | Active=max, pending borrowers, acquire latency |
| Queues/buffers | Application/queue metrics | Queue depth, age, wait time, dropped messages |
| Disk/temp files | Filesystem/container metrics | Free bytes/inodes, growth rate, write latency |

Ghi rõ metric là process-level, container-level, host-level hay dependency-level. Không so sánh usage từ một scope với capacity từ scope khác, ví dụ process RSS với host memory limit.

### 2.2. Chuẩn hóa identity và dimensions

Mỗi time series cần dimensions ổn định như service, environment, region, cluster, instance, resource type, pool hoặc dependency. Dùng instance identity có vòng đời rõ để tìm đúng process; dùng service-level aggregation để thấy blast radius toàn dịch vụ.

Tránh label theo request ID, user ID, raw URL, SQL, exception message hoặc thread ID. Cardinality cao có thể làm hệ thống metrics tốn RAM/CPU và chính telemetry trở thành nguồn cạn tài nguyên.

### 2.3. Thu thập với tần suất phù hợp

Scrape interval phải ngắn hơn đáng kể so với tốc độ mà resource có thể cạn, nhưng không cần lấy mẫu quá dày. Một disk còn 10 GiB với tốc độ tăng 1 MiB/phút không cần scrape mỗi giây; một queue có thể đầy trong vài giây cần sampling nhanh hơn.

Chọn interval theo thời gian phản ứng, thời gian cạn dự kiến và chi phí telemetry. Giữ raw data đủ chi tiết cho incident ngắn và roll-up dài hạn cho capacity trend.

## 3. Xây baseline và ngưỡng cảnh báo

### 3.1. Không dùng một ngưỡng chung cho mọi service

Ngưỡng phụ thuộc resource limit, traffic pattern, workload mix, replica count, SLO và thời gian cần để scale/mitigate. CPU 80% có thể bình thường cho batch job nhưng nguy hiểm với service interactive đã có queue wait tăng. Heap 75% ngay sau peak load có thể bình thường nếu GC thu hồi được; old-gen occupancy tăng qua nhiều chu kỳ mới đáng lo.

Xác định ngưỡng theo:

- Capacity thực tế và headroom bắt buộc.
- Baseline theo giờ/ngày và chu kỳ batch.
- Tốc độ thay đổi và thời gian tới exhaustion.
- Queue/wait/rejection và latency/error rate.
- Thời gian đội vận hành cần để phản ứng.

### 3.2. Static threshold

Static threshold dễ hiểu và phù hợp với hard limit hoặc capacity đã biết. Ví dụ:

- Cảnh báo khi file descriptor usage vượt 80% soft limit.
- Cảnh báo khi cgroup PID usage vượt 85% pids.max.
- Cảnh báo khi disk free dưới mức tối thiểu đã tính cho cleanup/rotation.
- Cảnh báo khi connection pool pending borrowers lớn hơn zero kéo dài.

Các tỷ lệ chỉ là điểm khởi đầu. Phải đo trên production-like load và tính headroom cho deployment, burst, rolling restart và thời gian xử lý.

### 3.3. Baseline theo thời gian

Một service có pattern khác nhau giữa giờ cao điểm và ban đêm. Baseline có thể dùng rolling median, percentile hoặc seasonal window cùng thời điểm trong ngày/tuần. Median ít bị outlier chi phối hơn mean; percentile giúp nhìn tail.

Không tự động học baseline từ mọi dữ liệu. Sự cố kéo dài có thể bị hệ thống học thành trạng thái bình thường. Loại trừ incident window, maintenance, deployment và thay đổi capacity khỏi baseline hoặc đánh dấu chúng rõ ràng.

### 3.4. Dynamic threshold và anomaly detection

Dynamic threshold hữu ích khi workload có seasonality và ngưỡng tĩnh tạo nhiều false positive. Tuy nhiên anomaly score không thay thế hard limit. Kết hợp:

- Anomaly so với baseline.
- Ngưỡng tuyệt đối gần capacity.
- Tốc độ tăng hoặc time-to-exhaustion.
- Service symptom như latency, errors hoặc rejection.

Một metric bất thường nhưng còn nhiều headroom và không có ảnh hưởng dịch vụ có thể là warning. Một metric chưa bất thường theo baseline nhưng sắp chạm hard limit cần cảnh báo cao hơn.

### 3.5. Hysteresis và thời gian duy trì

Để tránh alert chập chờn quanh threshold, dùng khác biệt giữa ngưỡng mở và ngưỡng đóng. Ví dụ alert mở khi usage trên 85% trong 5 phút và chỉ đóng khi usage xuống dưới 75% trong 10 phút.

Hysteresis giúp tránh flapping. Thời gian pending phải ngắn hơn thời gian còn lại trước exhaustion; không chờ 15 phút xác nhận nếu resource có thể cạn trong 3 phút.

### 3.6. Xử lý missing data và scrape failure

Metric không có dữ liệu không có nghĩa resource đang ở zero. Cần phân biệt:

- Target down hoặc exporter lỗi.
- Metric bị đổi tên sau deployment.
- Instance đã scale down hợp lệ.
- Query trả về empty do label/filter sai.

Thiết kế alert riêng cho telemetry target unavailable hoặc scrape failure. Tránh rule biến missing series thành zero rồi tự đóng alert resource.

## 4. Dùng trend và time-to-exhaustion

### 4.1. Tính tốc độ tăng

Với resource có capacity và usage tăng gần tuyến tính trong một cửa sổ:

    growthRate = (usageNow - usageBefore) / elapsedTime
    headroom = capacity - usageNow
    timeToExhaustion = headroom / growthRate

Chỉ dùng time-to-exhaustion khi growthRate dương và có ý nghĩa. Nếu growthRate bằng zero hoặc âm, không có dự báo cạn theo mô hình tuyến tính hiện tại.

Ví dụ filesystem còn 12 GiB, tăng 1.5 GiB mỗi giờ:

    timeToExhaustion = 12 / 1.5 = 8 hours

Nếu đội vận hành cần 2 giờ để điều tra và cleanup, alert nên phát trước khi time-to-exhaustion xuống thấp hơn response time cộng safety margin.

### 4.2. Ước lượng từ slope thay vì hai điểm

Hai điểm có thể bị nhiễu bởi scrape delay, GC, cleanup hoặc burst. Dùng regression/slope trên cửa sổ đủ dài, hoặc rate/derivative function của monitoring backend. Xem thêm:

- Slope trong cửa sổ ngắn để phát hiện tốc độ tăng đột ngột.
- Slope trong cửa sổ dài để thấy xu hướng nền.
- Percentile hoặc robust regression nếu có burst/outlier.
- Confidence và số lượng sample để không alert từ dữ liệu quá ít.

### 4.3. Chọn cửa sổ theo resource

| Resource | Cửa sổ ngắn | Cửa sổ dài |
|---|---|---|
| CPU | 1–5 phút | 30–60 phút |
| Heap/old gen | Nhiều GC cycle hoặc 5–15 phút | 1–6 giờ |
| File descriptors | 5–15 phút | 1–24 giờ |
| Disk/temp files | 15–60 phút | 6–24 giờ |
| Connection pool pending | 1–5 phút | 15–60 phút |
| Thread count | 5–15 phút | 1–6 giờ |

Đây là ví dụ để bắt đầu. Cửa sổ phải phù hợp với tốc độ biến động và khả năng phản ứng thực tế.

### 4.4. Dự báo cần tính headroom vận hành

Không dùng toàn bộ hard limit làm capacity có thể khai thác. Giữ headroom cho:

- Traffic burst và request fan-out.
- Rolling deployment hoặc autoscaling overlap.
- GC/native memory fluctuation.
- File rotation, temp file cleanup và log spike.
- Management/diagnostic operation trong incident.
- Thời gian phản ứng của người trực và thời gian scale.

Đặt safe capacity thấp hơn hard limit. Cảnh báo ở safe capacity hoặc khi time-to-exhaustion nhỏ hơn thời gian phản ứng, tùy điều kiện nào đến trước.

## 5. Liên hệ resource alert với SLO và ảnh hưởng dịch vụ

### 5.1. Resource usage không phải user impact

Resource metrics giải thích nguyên nhân tiềm năng; service metrics cho biết người dùng đang chịu ảnh hưởng. Các tín hiệu service thường gồm:

- Request latency p50/p95/p99.
- Error rate theo status hoặc error class.
- Throughput và tỷ lệ request bị từ chối.
- Queue age và end-to-end processing delay.
- Availability, successful request ratio và SLO error budget.

Một alert page thường cần service symptom hoặc nguy cơ exhaustion đủ gần để không còn thời gian phản ứng. Resource trend đơn lẻ thường phù hợp với warning/capacity ticket.

### 5.2. Kết hợp leading và lagging signals

| Resource signal | Service symptom | Cách diễn giải |
|---|---|---|
| CPU throttling tăng | p99 latency và timeout tăng | CPU quota đang ảnh hưởng request |
| Old-gen occupancy tăng sau mỗi GC | Latency/GC pause tăng hoặc OOM risk | Retained heap có thể đang tích lũy |
| Thread/worker gần max | Queue wait và request timeout tăng | Thread capacity đã bão hòa |
| Connection pool active=max, pending tăng | DB request latency tăng | Pool hoặc database đang là bottleneck |
| File descriptor gần limit | Socket/file open failure | Process sắp không mở thêm resource |
| Disk free giảm nhanh | Write failure hoặc queue backlog | Temp/log/storage có nguy cơ cạn |
| Native RSS/direct memory tăng | Container memory pressure hoặc OOMKilled | Off-heap đang ăn headroom |
| Message queue age tăng | Consumer lag và processing SLO fail | Consumer capacity thấp hơn arrival rate |

### 5.3. Khi nào cần AND và khi nào cần OR?

- Dùng AND khi một resource utilization cao có thể bình thường nhưng chỉ đáng page khi service symptom xuất hiện. Ví dụ CPU usage cao AND p99 latency vượt SLO trong cùng cửa sổ.
- Dùng OR khi một điều kiện tự nó đã là nguy cơ khẩn cấp. Ví dụ deadlock được xác nhận, file descriptor exhaustion hoặc time-to-exhaustion ngắn hơn thời gian phản ứng.
- Dùng warning riêng cho leading indicator trước khi có user impact. Ví dụ heap slope dương qua nhiều GC cycle nhưng error rate vẫn bình thường.

Không buộc mọi resource alert phải chờ user impact. Nếu process có thể OOM trong 2 phút, đợi error rate tăng có thể là quá muộn.

### 5.4. Error budget và burn rate

Với request-based SLO, định nghĩa bad event nhất quán, ví dụ request lỗi hoặc vượt latency objective. Burn rate là tốc độ tiêu thụ error budget so với tốc độ cho phép:

    burnRate = observedBadEventRatio / allowedBadEventRatio

Ví dụ availability SLO 99.9% cho phép bad-event ratio 0.1%. Nếu trong cửa sổ quan sát có 1% request lỗi, burn rate là 10 lần tốc độ cho phép.

Burn rate giúp phân biệt một đợt lỗi ngắn với sự cố kéo dài đang tiêu thụ budget nhanh. Resource alert có thể được gắn với burn-rate alert để xác định nguyên nhân, nhưng không nên thay thế SLO alert bằng utilization threshold.

### 5.5. Multi-window, multi-burn-rate

Dùng đồng thời cửa sổ ngắn và dài để phát hiện cả spike mạnh lẫn sự cố kéo dài. Ví dụ:

- Cửa sổ ngắn 5 phút để phát hiện tác động vừa xảy ra.
- Cửa sổ dài 1 giờ để xác nhận xu hướng đủ bền.
- Chỉ page khi burn rate vượt ngưỡng trong cả hai cửa sổ theo policy.

Ngưỡng burn rate phải được suy ra từ SLO period, phần error budget có thể chấp nhận tiêu thụ cho một alert và thời gian phản ứng. Không sao chép một con số cố định cho mọi SLO.

### 5.6. Gắn resource context vào SLO alert

Khi SLO alert kích hoạt, dashboard nên hiển thị resource metrics cùng thời điểm: CPU/throttling, heap/GC, thread/queue, connection pool, FD/socket, disk và downstream latency. Dùng correlation theo service, instance, dependency và time range; tránh join bằng request ID làm tăng cardinality.

## 6. Alert theo nhóm tài nguyên

### 6.1. CPU và CPU quota

CPU alert nên phân biệt process CPU, host CPU và CPU quota của container. Container có thể bị throttling dù host còn nhiều CPU nếu quota của container đã dùng hết trong period.

Theo dõi:

- Process CPU utilization và CPU time.
- Container CPU usage so với quota/limit.
- CPU throttled periods và throttled time.
- Run queue hoặc runnable thread count.
- Request latency, throughput và timeout.

Một rule thực tế có thể cảnh báo khi CPU throttling ratio tăng kéo dài AND p95/p99 latency vượt SLO. Nếu CPU utilization cao nhưng không có throttling, queue hoặc latency impact, thường chỉ cần dashboard/capacity warning.

### 6.2. Heap và garbage collection

Heap usage tức thời dao động theo allocation và GC. Không page chỉ vì heap used vượt một tỷ lệ trong một scrape. Quan sát:

- Old-gen occupancy sau major/mixed GC hoặc sau các chu kỳ GC tương đương.
- Allocation rate và promotion rate.
- GC pause p95/p99, frequency và concurrent GC duration.
- Time spent in GC hoặc GC overhead.
- Heap headroom so với Xmx và container memory budget.
- OOM event và allocation failure.

Một dấu hiệu đáng lo là old-gen post-GC baseline tăng liên tục qua nhiều chu kỳ trong khi allocation/retained object không giảm, hoặc GC pause tăng đồng thời throughput giảm. Dùng heap dump/JFR khi cần điều tra; alert chỉ nên kích hoạt diagnostic capture theo policy có giới hạn.

### 6.3. Container memory và native/off-heap

Heap không phải toàn bộ memory của process. Container còn dùng metaspace, code cache, thread stack, direct buffer, native library, mmap và memory allocator. Theo dõi:

- Process RSS và container/cgroup memory usage.
- Cgroup memory.current, memory.high, memory.max và memory.events khi có.
- Direct buffer pool usage và count.
- Native Memory Tracking summary/diff nếu đã bật.
- Heap committed/used/max và non-heap pools.

Alert sớm khi cgroup memory tiến gần memory.high/max hoặc RSS tăng nhanh dù heap ổn định. Không chờ OOMKilled mới page. Giữ headroom cho native allocation và rolling deployment.

### 6.4. Kết hợp heap và container memory

| Heap | RSS/cgroup | Cách diễn giải |
|---|---|---|
| Tăng | Tăng | Heap retention/allocation có thể là nguyên nhân chính |
| Ổn định | Tăng | Kiểm tra direct/native memory, thread stack, mmap hoặc allocator |
| Tăng | Ổn định | Có thể đang ở committed/reserved headroom; xem cgroup margin |
| Giảm sau GC | Không giảm | Native memory hoặc page cache/cgroup accounting có thể còn giữ |

Không cộng heap used với RSS vì RSS đã bao gồm các trang heap resident; đây là hai góc đo khác nhau. Dùng memory budget theo từng vùng để tránh double-count.

### 6.5. Threads và PID budget

Theo dõi live/peak/total-started platform thread, thread state, executor active/max, queue depth, rejection và OS/cgroup PID usage. Cảnh báo khi live count tăng không trở về baseline, total-started rate tăng bất thường hoặc PID headroom giảm nhanh.

Không dùng WAITING count đơn lẻ làm page signal vì worker idle thường WAITING/PARKED. Ghép state với queue wait, completed task rate, request latency và resource ownership. Với virtual threads, dùng tooling/JFR phù hợp JDK; ThreadMXBean count không phải tổng virtual thread.

### 6.6. File descriptor và socket

Theo dõi open FD so với process soft/hard limit, tốc độ tăng FD, socket state, connect failure và lỗi EMFILE/ENFILE. Cảnh báo sớm khi FD growth kéo dài hoặc headroom thấp hơn nhu cầu burst/diagnostic.

Phân biệt FD leak với connection churn. TIME_WAIT tăng có thể là dấu hiệu churn hoặc pattern đóng kết nối, không tự động là FD leak. Kết hợp FD count, socket state, connection pool, accept backlog và network error.

### 6.7. Connection pool và queue

Theo dõi active/idle/max connection, pending borrower, acquire latency p95/p99, timeout count và connection usage duration. Active=max chỉ là saturation signal mạnh khi đi cùng pending/wait hoặc acquire latency tăng.

Với queue, đo depth, capacity, oldest-message age, enqueue/dequeue rate, consumer lag và rejection/drop. Queue depth ổn định cao có thể không nguy hiểm nếu age thấp và throughput cân bằng; queue age tăng liên tục thường cho thấy consumer không theo kịp arrival rate.

### 6.8. Disk, temp file và inode

Theo dõi free bytes, free inode, write latency, I/O wait, tốc độ tăng log/temp files và thời gian dự kiến tới full disk. Một filesystem có thể hết inode trước khi hết byte, nên cần cả hai loại capacity.

Cảnh báo theo mount/path và container volume thực sự chứa dữ liệu. Không gộp mọi filesystem thành một gauge host-wide nếu workload dùng volume riêng.

## 7. Thiết kế severity, routing và deduplication

### 7.1. Phân cấp severity theo thời gian và tác động

| Severity | Điều kiện điển hình | Kỳ vọng phản ứng |
|---|---|---|
| Info | Thay đổi baseline hoặc capacity event không cần hành động ngay | Lưu dashboard/event, không page |
| Warning | Leading indicator xấu kéo dài nhưng còn đủ headroom | Điều tra trong giờ làm việc hoặc theo ca |
| Critical/Page | SLO đang bị vi phạm hoặc exhaustion có thể xảy ra trước khi xử lý kịp | On-call phản ứng ngay |
| Ticket/Capacity | Xu hướng tăng dài hạn cần scale, tối ưu hoặc mua capacity | Lập kế hoạch theo owner và deadline |

Định nghĩa severity bằng policy của tổ chức. Một warning có owner và due date vẫn cần thiết; nếu không ai xử lý, nó sẽ trở thành alert noise.

### 7.2. Routing theo owner và blast radius

Route alert tới team sở hữu service/resource. Một lỗi database shared có thể ảnh hưởng nhiều service; alert root cause nên tới database/platform owner, còn symptom theo từng service được nhóm hoặc liên kết để thấy blast radius.

Bao gồm service, environment, region, cluster, instance, resource/pool, severity và runbook URL trong labels/annotations phù hợp. Không route mọi alert về một kênh chung nếu không có owner chịu trách nhiệm.

### 7.3. Grouping và deduplication

Khi một cluster có 40 replica cùng vượt CPU threshold, không cần gửi 40 page riêng nếu nguyên nhân và hành động giống nhau. Group theo service, environment, region, resource type hoặc dependency; giữ instance list trong alert details để điều tra.

Dùng fingerprint ổn định và deduplication window. Không group quá rộng khiến nhiều nguyên nhân khác nhau bị gộp thành một alert; không group quá hẹp khiến cùng một incident tạo hàng trăm notification.

### 7.4. Inhibition và dependency-aware alerts

Nếu alert root cause đã firing, có thể inhibit symptom alert phụ thuộc trực tiếp để giảm noise, nhưng vẫn giữ số liệu và link tới symptom. Ví dụ database unavailable có thể inhibit hàng loạt pool acquire timeout alert; không inhibit user-impact SLO page nếu đó là tín hiệu quan trọng.

### 7.5. Annotation phải chỉ ra hành động

Một alert nên có:

- Summary ngắn mô tả resource và trạng thái.
- Description có usage, capacity, threshold, slope/time-to-exhaustion và service symptom.
- Instance/pool/dependency bị ảnh hưởng và link dashboard.
- Runbook với bước xác minh và mitigation an toàn.
- Owner/team, severity, thời điểm bắt đầu và deployment/version liên quan nếu có.

Không chỉ ghi CPU high hoặc memory high. Ghi rõ CPU throttling 35% trong 10 phút, p99 latency 2.4 giây so với SLO 800 ms, hoặc file descriptor còn 8% headroom với slope dự báo 20 phút tới limit.

### 7.6. Silence và maintenance window

Silence dùng để tạm ngừng notification trong maintenance có kế hoạch, không xóa metric hay lịch sử alert. Đặt scope hẹp theo service/instance/resource và thời gian hết hạn tự động. Sau maintenance, kiểm tra alert được resume và dữ liệu không bị bỏ qua.

Không dùng silence dài hạn để che một alert không có owner hoặc threshold sai. Sửa rule hoặc chuyển thành ticket có trách nhiệm rõ.

### 7.7. Theo dõi alert fatigue

Theo dõi số page, warning, duplicate notification, false positive, thời gian acknowledge và tỷ lệ alert không có hành động. Review định kỳ rule không hữu ích, gộp alert trùng và điều chỉnh threshold theo dữ liệu production. Alert volume tăng đột ngột cũng có thể là một symptom của telemetry/cardinality problem.

## 8. Mẫu rule cảnh báo

Các biểu thức dưới đây là giả mã độc lập với monitoring backend. Thay metric name, aggregation và duration theo exporter thực tế.

### 8.1. CPU throttling kèm latency

    WARN when cpu_throttled_ratio(service) > baseline_threshold for 5 minutes

    PAGE when cpu_throttled_ratio(service) > critical_threshold
         AND request_p99(service) > latency_slo for 5 minutes

Nếu container không có CPU quota, throttled ratio có thể không có ý nghĩa. Khi đó dùng process CPU, runnable queue, host contention và service latency.

### 8.2. Heap retention và container memory

    WARN when post_gc_old_gen_slope > allowed_growth_rate
         AND condition holds across several GC cycles

    PAGE when cgroup_memory_headroom < required_response_headroom
         OR OOM / allocation_failure event occurs

Không dùng heap used đơn lẻ làm điều kiện page. Dùng post-GC trend và cgroup memory để phân biệt heap retention với native memory pressure.

### 8.3. File descriptor và disk exhaustion

    WARN when fd_usage_ratio > 0.80 for 10 minutes

    PAGE when fd_headroom < burst_and_diagnostic_reserve
         OR disk_time_to_full < response_time + safety_margin

Theo dõi cả free bytes và free inodes. Dùng process FD limit và đúng filesystem mount làm capacity denominator.

### 8.4. Connection pool và queue saturation

    WARN when pool_pending_borrowers > 0 for 2 minutes

    PAGE when pool_acquire_timeout_rate > error_budget_threshold
         OR queue_oldest_age > processing_slo

Active connection bằng max mà không có pending/wait chưa chắc là sự cố. Luôn đối chiếu acquire latency, borrower duration, query latency và service symptom.

### 8.5. Thread/PID pressure

    WARN when thread_growth_rate > baseline AND live_threads rising for 15 minutes

    PAGE when pid_headroom < native_thread_reserve
         OR native_thread_creation_failure occurs

Không dùng thread count tăng trong startup window làm page nếu startup đang scale theo kế hoạch và còn đủ PID headroom.

## 9. Runbook xử lý cảnh báo resource exhaustion

Khi nhận warning hoặc page, đi theo trình tự:

1. Xác định service, environment, region, instance, resource và thời điểm bắt đầu.
2. Xem metric hiện tại, baseline, slope, headroom và time-to-exhaustion; xác nhận capacity denominator đúng scope.
3. Kiểm tra service impact: p95/p99 latency, error rate, throughput, rejected request, queue age và SLO burn rate.
4. So sánh các instance/replica để phân biệt một instance lỗi với toàn service hoặc shared dependency.
5. Kiểm tra deployment, autoscaling, traffic burst, batch job, maintenance và thay đổi limit gần thời điểm alert.
6. Mở runbook chuyên biệt cho resource: CPU profile/throttling, GC/heap, thread dump, FD/socket, pool pending hoặc disk/inode.
7. Áp dụng mitigation có giới hạn: giảm admission, pause batch, scale có kiểm soát, cleanup an toàn hoặc chuyển traffic.
8. Theo dõi resource và service symptom sau mitigation; xác nhận headroom tăng và SLO phục hồi.
9. Ghi nguyên nhân, hành động, duration, capacity impact và follow-up owner.

### 9.1. Khi trend dự báo sắp cạn nhưng chưa có symptom

Xác nhận slope có đủ sample và không bị một burst/GC/cleanup event làm sai lệch. Kiểm tra response time cần thiết so với time-to-exhaustion. Nếu còn đủ headroom, mở capacity ticket hoặc warning với owner và due date; nếu exhaustion có thể đến trước thời gian phản ứng, nâng severity và mitigation ngay.

### 9.2. Khi resource còn headroom nhưng service đã bị ảnh hưởng

Ưu tiên user impact. Tìm saturation signal chưa phản ánh bằng utilization tổng: một shard/pool riêng, lock contention, queue age, downstream latency hoặc CPU throttling. Không hạ severity chỉ vì tổng usage dưới threshold.

### 9.3. Sau khi sự cố được xử lý

Đảm bảo alert clear theo recovery threshold và hysteresis, không chỉ vì một sample giảm. Xác nhận queue/pending trở về mức bình thường, thread/connection/FD được trả, memory trend ổn định và SLO không còn burn nhanh. Ghi lại thời gian từ alert đến action và từ action đến recovery để cải thiện threshold lần sau.

## 10. Kiểm thử và rollout alert

### 10.1. Kiểm thử dữ liệu và rule

Trước khi bật notification, xác nhận metric tồn tại, unit đúng, labels đúng và capacity denominator cùng scope.

Các kiểm tra tiếp theo:

1. Kiểm tra rule khi usage thấp, vừa threshold, vượt threshold và khi metric missing.
2. Dùng dữ liệu replay hoặc test fixture để xác nhận alert mở/đóng đúng theo window và hysteresis.
3. Kiểm tra scale up/down, rolling deployment và instance replacement không tạo alert giả.
4. Kiểm tra aggregation khi nhiều replica cùng firing và deduplication khi cùng incident lặp lại.
5. Kiểm tra maintenance window và silence expiration.
6. Xác nhận annotation có owner, dashboard, threshold value, current value và runbook.

### 10.2. Rollout theo từng bước

1. Chạy rule ở chế độ query/shadow để quan sát firing history mà chưa gửi notification.
2. Bật warning hoặc ticket trước, theo dõi false positive và số lần alert.
3. Diễn tập với on-call: kiểm tra alert có actionable và runbook có đủ thông tin.
4. Chỉ bật page sau khi xác nhận severity, routing, deduplication và response path.
5. Rollout theo service/region/canary trước khi áp dụng rộng.
6. Review sau incident và sau mỗi thay đổi capacity, autoscaling hoặc runtime version.

## 11. Những lỗi thiết kế alert thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ alert khi chạm hard limit | Không còn thời gian phản ứng | Dùng safe capacity, slope và time-to-exhaustion |
| Page chỉ vì utilization cao | False positive với workload bình thường | Ghép saturation và service symptom |
| Chỉ dùng service error rate | Phát hiện muộn khi resource sắp cạn | Thêm leading resource indicators |
| Dùng một threshold cho mọi service | Không phù hợp workload/SLO | Baseline và capacity theo service |
| Không có hysteresis | Alert flapping | Ngưỡng mở/đóng khác nhau và pending window |
| Missing metric được hiểu là zero | Alert tự đóng khi exporter down | Alert telemetry unavailable riêng |
| Dùng host capacity cho container usage | Sai utilization ratio | Cùng scope process/container/host |
| Gộp mọi instance thành một average | Che mất một replica đang cạn | Theo dõi max/percentile và instance detail |
| Không tính rolling deployment | Connection/thread spike ngoài dự kiến | Tính overlap replica và surge capacity |
| Mọi alert đều page | Alert fatigue | Severity, routing và owner rõ ràng |
| Không deduplicate | Một incident tạo nhiều notification | Group theo root cause và blast radius |
| Alert không có runbook/owner | Không có hành động cụ thể | Annotation có owner, dashboard và bước xử lý |
| Baseline học cả incident | Sự cố thành trạng thái bình thường | Exclude incident/maintenance khỏi baseline |
| Scrape quá dày hoặc cardinality cao | Monitoring tự tạo tải | Chọn interval và dimensions có giới hạn |

## 12. Checklist review production

Trước khi đưa resource alert vào production, xác nhận:

1. Mỗi metric có unit, owner, scope và capacity denominator rõ ràng không?
2. Có cả leading indicators và service-impact indicators không?
3. Baseline có tính seasonality, deployment và maintenance không?
4. Có static hard-limit guardrail bên cạnh dynamic threshold không?
5. Có slope/time-to-exhaustion và response headroom không?
6. Có hysteresis, pending duration và recovery condition không?
7. Missing data/scrape failure có alert riêng không?
8. Có phân biệt process, container, host và dependency metrics không?
9. Có SLO/error-budget burn-rate alert cho user impact không?
10. Alert có severity, owner, routing, grouping và deduplication không?
11. Annotation có current value, threshold, dashboard và runbook không?
12. Có kiểm thử rule với missing data, scale event và alert storm không?
13. Có shadow/warning rollout trước khi bật page không?
14. Có review alert fatigue và false-positive rate định kỳ không?

## Kết luận

Resource alerting cần phát hiện xu hướng trước khi chạm hard limit và liên hệ nguy cơ đó với ảnh hưởng dịch vụ. Phân biệt capacity, usage, utilization và saturation; dùng baseline, static guardrail, slope và time-to-exhaustion cùng hysteresis và xử lý missing data. Giữ headroom cho burst, deployment và thời gian phản ứng.

Thiết kế alert theo từng resource nhưng đánh giá trong bối cảnh SLO: CPU quota/throttling, heap sau GC, container/native memory, thread/PID, FD/socket, connection pool, queue, disk và inode. Dùng leading indicators để cảnh báo sớm, lagging indicators và burn rate để xác nhận user impact. Alert khẩn cấp có thể dựa vào nguy cơ exhaustion ngay cả trước khi latency/error rate tăng.

Severity, routing, grouping, deduplication, inhibition và annotation quyết định alert có hành động được hay không. Mỗi alert cần owner, dashboard và runbook. Kiểm thử với missing data, scaling, burst và alert storm; rollout từ shadow/warning lên page sau khi xác nhận. Theo dõi false positive và alert fatigue để hệ thống cảnh báo tiếp tục đáng tin cậy.
