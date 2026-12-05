# Điều chỉnh giới hạn tải bằng phép đo và kiểm thử ổn định

Rate limit, concurrency limit và queue capacity không nên được chọn chỉ bằng cảm giác hoặc sao chép cấu hình từ một service khác. Cùng một số worker có thể hoạt động tốt với payload nhỏ nhưng làm cạn heap khi payload lớn; cùng một concurrency có thể an toàn với cache nhưng làm database bão hòa khi mỗi operation giữ một connection trong thời gian dài.

Muốn điều chỉnh giới hạn tải, cần đo hệ thống dưới workload đại diện, xác định điểm mà throughput bắt đầu không tăng tương xứng trong khi latency, lỗi hoặc mức sử dụng tài nguyên tăng nhanh, rồi đặt giới hạn vận hành thấp hơn điểm bão hòa đó với headroom phù hợp. Load test phải kiểm tra cả lúc tăng tải, giữ tải ổn định, vượt capacity và phục hồi sau overload.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học kết nối phép đo với CPU, heap/off-heap, thread, queue, socket, connection pool và downstream service. Mục tiêu là tìm giới hạn có thể duy trì theo SLO, không chỉ đạt một con số throughput đẹp trong vài giây.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định SLI, SLO và workload model trước khi đo capacity.
- Phân biệt throughput, goodput, latency, concurrency và saturation.
- Chọn open-loop hoặc closed-loop load model phù hợp.
- Tránh coordinated omission và hiểu ảnh hưởng của load generator.
- Thiết kế smoke, ramp, load, stress, spike, soak và recovery test.
- Tìm saturation knee và xác định sustainable capacity.
- Dùng Little's Law để ước lượng concurrency và queue budget.
- Đọc CPU throttling, GC, direct memory, thread, socket và pool metrics.
- Điều chỉnh rate, concurrency, queue và byte limits theo bottleneck.
- So sánh kết quả qua nhiều lần chạy có thể tái lập.
- Triển khai giới hạn mới bằng canary và theo dõi sau thay đổi.

## 1. Điều chỉnh tải là bài toán đo lường

Một cấu hình giới hạn tải phải trả lời ba câu hỏi:

1. Hệ thống có thể nhận bao nhiêu công việc trong khi giữ SLO?
2. Công việc đang chờ hoặc thực thi giữ bao nhiêu tài nguyên?
3. Khi vượt capacity, hệ thống từ chối hoặc truyền backpressure như thế nào?

Không tối ưu một chỉ số riêng lẻ. Tăng worker có thể làm throughput tăng trong một thời gian nhưng đồng thời làm database connection wait, GC pause và p99 latency tăng. Tăng queue có thể giảm rejection tức thời nhưng kéo dài thời gian chờ và giữ thêm object trong heap.

### 1.1. Định nghĩa capacity theo SLO

Capacity hữu ích là tải cao nhất mà service duy trì được trong một khoảng thời gian đủ dài trong khi các điều kiện vận hành vẫn đạt:

- Latency p95/p99 nằm trong ngưỡng.
- Error rate và timeout rate nằm trong ngưỡng.
- Goodput đạt mục tiêu.
- CPU, memory, file descriptor, socket và dependency pool còn headroom.
- Queue không tăng liên tục.
- Không có GC thrashing, throttling hoặc resource leak.

Không lấy throughput cực đại tức thời làm capacity. Nếu throughput không tăng nhưng latency và queue tăng mạnh, hệ thống đã qua vùng vận hành ổn định.

### 1.2. SLI và SLO

SLI là chỉ số quan sát; SLO là mục tiêu cho chỉ số đó trong một cửa sổ đo.

| SLI | Ví dụ cách dùng |
|---|---|
| Request rate | Số request được nhận mỗi giây |
| Goodput | Số operation hoàn tất đúng nghiệp vụ mỗi giây |
| Latency p50/p95/p99 | Phân bố thời gian từ nhận tới hoàn tất |
| Error/timeout rate | Tỷ lệ operation thất bại hoặc hết deadline |
| Queue wait | Thời gian task nằm chờ trước khi chạy |
| Rejection rate | Tỷ lệ bị từ chối bởi rate/concurrency/queue limit |
| Resource saturation | Mức bão hòa CPU, heap, thread, socket và pool |

Ví dụ SLO minh họa: 99% request đọc hoàn tất dưới 300 ms, error rate dưới 0,5%, và database connection wait p95 dưới 40 ms. SLO thực tế phải xuất phát từ cam kết sản phẩm và dependency, không sao chép các con số minh họa này.

### 1.3. Throughput và goodput

Throughput thường đếm số operation được xử lý hoặc response được trả. Goodput chỉ đếm operation hoàn tất đúng kết quả mong muốn.

Một service có thể trả 500 response/giây nhưng phần lớn là 503 do overload. Throughput nhìn bề ngoài cao nhưng goodput thấp. Khi đánh giá capacity, tách:

- Offered load: tốc độ load generator cố gắng gửi.
- Accepted load: tốc độ service nhận vào.
- Completed throughput: tốc độ operation kết thúc.
- Goodput: tốc độ operation thành công và hợp lệ.

Không tính response lỗi nhanh như một operation thành công.

## 2. Xây dựng workload model đại diện

Load test chỉ có ý nghĩa khi workload gần với traffic thật hoặc mục tiêu dự kiến.

### 2.1. Mô tả request mix

Ghi lại:

- Tỷ lệ từng endpoint/operation.
- Tỷ lệ read/write và tác vụ CPU-bound/I/O-bound.
- Kích thước request/response p50/p95/p99 và hard maximum.
- Số downstream call trên mỗi request.
- Tỷ lệ cache hit/miss và phân bố hot key.
- Số tenant/user và mức skew giữa họ.
- Tần suất burst, giờ cao điểm và background job.
- Thời gian xử lý và thời gian chờ dependency.

Một workload chỉ gọi endpoint health nhẹ không đại diện cho service có upload, export, truy vấn database và streaming.

### 2.2. Dữ liệu kiểm thử

Dữ liệu cần có phân bố kích thước và độ phức tạp tương tự production:

- Bảng có số row và index gần thực tế.
- Payload nhỏ, trung bình và lớn.
- Key nóng và key phân tán.
- Cache warm và cold.
- Tenant có kích thước khác nhau.
- Kịch bản not-found, validation failure và retry.

Dataset quá nhỏ làm cache hit gần như 100%, index luôn nằm trong memory và không phản ánh database thật. Dataset quá lớn nhưng không có kế hoạch cleanup có thể làm hỏng môi trường dùng chung.

### 2.3. Trạng thái cache và lifecycle

Chạy riêng các trường hợp:

- Warm cache: đo steady state khi dữ liệu phổ biến đã được cache.
- Cold cache: đo sau restart hoặc cache flush được kiểm soát.
- Expiry/refresh: đo lúc nhiều entry hết hạn.
- Churn: key liên tục thay đổi và cache eviction diễn ra.

Không xóa cache hoặc reset database tùy tiện trên môi trường production để tạo cold test. Dùng môi trường kiểm thử hoặc traffic replay được phê duyệt.

### 2.4. Mô hình người dùng và arrival rate

Phân biệt:

- Số virtual users (VUs).
- Số request đang outstanding.
- Tốc độ request được phát ra.
- Thời gian think time giữa các thao tác.

Không đồng nhất số VU với request/giây. Một VU có thể tạo nhiều request nếu script chạy song song; một VU tuần tự có thể tạo ít request nếu response chậm.

## 3. Open-loop và closed-loop load model

Hai mô hình tạo tải có hành vi khác nhau khi service chậm.

### 3.1. Closed-loop

Mỗi virtual user gửi request tiếp theo sau khi request trước hoàn tất, có thể cộng thêm think time. Khi service chậm, số request mới tự giảm vì VU đang chờ response.

Ưu điểm:

- Mô phỏng người dùng tương tác tuần tự.
- Dễ gắn user journey và think time.
- Tự giới hạn số request outstanding theo số VU.

Hạn chế: khi service bắt đầu chậm, offered load giảm theo. Test có thể che giấu overload vì load generator không tiếp tục phát request theo tốc độ dự định.

### 3.2. Open-loop

Open-loop phát request theo arrival rate được cấu hình độc lập với response time. Ví dụ đặt 200 request/giây, load generator vẫn cố duy trì tốc độ đó dù service bắt đầu trả lời chậm.

Phù hợp để kiểm tra:

- Khả năng chịu arrival rate cố định.
- Queue growth khi arrival vượt service rate.
- Rate limit và rejection behavior.
- Tail latency khi có burst hoặc sustained overload.

Open-loop cần giới hạn số request outstanding và memory của chính load generator; nếu generator tự cạn tài nguyên thì kết quả không còn đại diện.

### 3.3. Coordinated omission

Nếu load generator chỉ gửi request tiếp theo sau khi request trước hoàn tất, khoảng thời gian service chậm sẽ làm generator gửi ít request hơn đúng lúc cần đo latency cao. Histogram có thể bỏ qua những request đáng lẽ đã đến trong thời gian hệ thống bị chậm. Hiện tượng này gọi là coordinated omission.

Để tránh:

- Dùng arrival-rate/open-loop model cho bài test cần giữ offered load cố định.
- Ghi nhận scheduled arrival time và latency từ thời điểm request đáng lẽ được gửi nếu công cụ hỗ trợ.
- Theo dõi dropped/late iterations của load generator.
- Không chỉ nhìn latency của các request đã thực sự được phát.

Closed-loop vẫn hữu ích cho user journey; open-loop phù hợp hơn khi cần đo hệ thống trước một arrival rate độc lập.

## 4. Chuẩn bị môi trường và load generator

### 4.1. Môi trường gần production

Để so sánh được kết quả, ghi lại:

- CPU core và CPU quota/container limit.
- JVM version, heap, direct memory và GC.
- Số replica và resource request/limit.
- Database/HTTP pool size.
- Network path, TLS và proxy.
- Cache topology và dữ liệu.
- Autoscaling policy.
- Feature flag và cấu hình runtime.

Môi trường khác đáng kể có thể tạo ra bottleneck khác. Một laptop có CPU không bị throttling không đại diện cho container có CPU quota thấp.

### 4.2. Load generator không được là bottleneck

Theo dõi CPU, memory, network, file descriptor, socket và dropped iteration của generator. Nếu generator đạt 100% CPU hoặc cạn ephemeral port, service có thể trông như có capacity cao hơn hoặc thấp hơn thực tế.

Với tải lớn, dùng nhiều generator và phân phối workload có kiểm soát. Tách metric generator khỏi metric service để xác định nơi xảy ra saturation.

### 4.3. Đồng bộ và ghi nhận cấu hình

Ghi timestamp, version ứng dụng, config hash, dataset version và test script version cho mỗi lần chạy. Đồng bộ đồng hồ giữa các máy nếu đối chiếu log/trace; dùng monotonic clock cho duration bên trong process.

Không thay đổi nhiều config giữa hai lần chạy rồi kết luận nguyên nhân chỉ từ một chỉ số. Mỗi experiment phải có biến thay đổi được ghi lại.

## 5. Các loại load test

Không có một bài test duy nhất trả lời mọi câu hỏi. Dùng nhiều profile để tìm lỗi khác nhau.

| Test | Mục đích | Cách chạy |
|---|---|---|
| Smoke | Xác nhận script và môi trường hoạt động | Tải rất thấp, ngắn |
| Baseline | Đo hành vi khi tải bình thường | Mức thấp/đại diện |
| Ramp/load | Tìm capacity theo từng bậc | Tăng tải từ từ và giữ mỗi bậc |
| Stress | Tìm vùng quá tải và failure mode | Tăng vượt capacity có kiểm soát |
| Spike | Kiểm tra burst đột ngột | Nhảy nhanh lên mức cao rồi giảm |
| Soak | Phát hiện leak/churn tích lũy | Giữ tải ổn định lâu |
| Recovery | Kiểm tra hồi phục sau overload | Giảm tải sau stress/spike |
| Failover | Kiểm tra khi dependency/replica mất | Làm gián đoạn một thành phần có kiểm soát |

### 5.1. Smoke test

Chạy tải nhỏ để xác nhận:

- Endpoint và auth hoạt động.
- Test data hợp lệ.
- Metric/tracing được thu.
- Không có lỗi cấu hình hoặc script.

Không dùng smoke test để kết luận capacity.

### 5.2. Ramp/load test

Tăng offered load theo từng bậc, ví dụ 50, 100, 150, 200 request/giây. Giữ mỗi bậc đủ lâu để queue và latency ổn định, rồi đo:

- Goodput.
- p50/p95/p99 latency.
- Error/rejection rate.
- Queue depth và queue wait.
- CPU, GC, heap và downstream pool.

Nếu chỉ tăng tải liên tục mà không giữ mỗi bậc, khó phân biệt phản ứng quá độ với saturation ổn định.

### 5.3. Stress test

Tiếp tục tăng vượt mức dự kiến để xác định failure mode:

- Rate limiter từ chối có kiểm soát?
- Queue giữ đúng capacity?
- Thread/connection pool có bị cạn?
- Heap có tăng không giới hạn?
- Service có phục hồi khi giảm tải?

Stress test phải có stop condition và môi trường an toàn. Không chạy tới khi làm sập hệ thống dùng chung nếu chưa có phê duyệt và kế hoạch phục hồi.

### 5.4. Spike test

Tạo burst đột ngột để kiểm tra token bucket burst capacity, autoscaling delay, queue absorption, cache stampede và downstream protection. Quan sát cả lúc spike kết thúc: queue drain có tạo đợt tải thứ hai không?

### 5.5. Soak test

Giữ tải đại diện trong thời gian dài để tìm:

- Heap hoặc direct memory tăng dần.
- Thread/socket/file descriptor leak.
- Connection pool không trả resource.
- Queue depth trôi lên dù arrival rate ổn định.
- GC pause và allocation rate xấu dần.
- Cache churn hoặc background task tích lũy.

Soak test cần đủ dài để thấy lifecycle định kỳ như eviction, refresh, scheduled cleanup và credential rotation.

### 5.6. Recovery test

Sau khi tạo overload, giảm arrival rate về mức bình thường. Hệ thống tốt phải:

- Drain queue trong thời gian dự kiến.
- Hạ unacked/in-flight count.
- Trả connection và semaphore permit.
- Hồi phục latency và error rate.
- Không tiếp tục retry storm hoặc reconnect storm.

Recovery time là một chỉ số quan trọng; service không thực sự ổn định nếu overload qua đi nhưng queue vẫn mất nhiều phút để thoát.

## 6. Tìm saturation knee

Saturation knee là vùng tải mà tăng offered load thêm nhưng goodput chỉ tăng ít hoặc không tăng, trong khi latency, queue wait, error hoặc resource saturation tăng nhanh.

~~~text
Goodput
  ^
  |                         _________
  |                    ____/
  |               ____/
  |          ____/
  |     ____/
  |____/________________________________> Offered load
       vùng tăng tốt       knee / plateau

Latency và queue wait thường tăng dốc sau vùng knee.
~~~

Đường cong thực tế có thể không mượt. Cache warm-up, autoscaling, GC và dependency có thể tạo nhiều vùng chuyển tiếp. Dùng các bậc tải và quan sát đồng thời nhiều metric.

### 6.1. Không chọn giới hạn đúng tại knee

Knee là vùng hệ thống bắt đầu mất headroom. Đặt hard limit ngay tại đó khiến burst nhỏ, replica mất hoặc dependency chậm cũng đẩy service qua saturation.

Chọn sustainable operating point thấp hơn knee. Mức headroom phụ thuộc biến động traffic, độ nhạy của dependency, khả năng autoscaling và thời gian phục hồi; không có tỷ lệ cố định phù hợp mọi service.

### 6.2. Tìm bottleneck trước khi tăng limit

| Dấu hiệu | Bottleneck có thể là | Kiểm tra tiếp |
|---|---|---|
| CPU cao, run queue tăng, throughput plateau | CPU-bound work hoặc throttling | CPU profile, container CPU quota, GC CPU |
| CPU thấp, DB pool pending cao | Database connection/query | Active/idle/pending, query latency, DB saturation |
| HTTP pool pending cao | Remote dependency | Remote latency, connection limit, timeout |
| Heap và GC pause tăng theo queue | Queue giữ object/payload | Queue depth, retained heap, allocation |
| Direct memory tăng | Buffer/native allocation | Direct buffer pool, lease/release, Netty ref count |
| Thread count cao, nhiều WAITING/BLOCKED | Blocking hoặc pool starvation | Thread dump, lock, queue, permit wait |
| Socket/file descriptor gần limit | Network/file resource | Open FD, connection churn, TIME_WAIT |
| Latency tăng nhưng service CPU thấp | Chờ dependency hoặc lock | Distributed trace, pool wait, lock contention |

Không tăng concurrency nếu bottleneck là database hoặc remote API. Việc đó thường chỉ tăng số caller đang chờ.

## 7. Dùng Little's Law để kiểm tra concurrency

Little's Law:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số operation trung bình trong hệ thống.
- \(\lambda\): throughput ổn định, operation/giây.
- \(W\): thời gian trung bình trong hệ thống, giây.

Nếu service hoàn tất 120 operation/giây và thời gian xử lý trung bình là 0,25 giây:

\[
L \approx 120 \times 0.25 = 30
\]

Khoảng 30 operation đang active hoặc chờ là mức trung bình theo điều kiện đo đó. Đây không phải khuyến nghị đặt concurrency bằng 30; cần tách active work và queue, đồng thời kiểm tra tail latency và resource cost.

### 7.1. Ước lượng worker concurrency

Với CPU/worker xử lý tuần tự, concurrency hữu ích phụ thuộc số worker và service time. Nếu có 8 worker và mỗi operation chiếm worker trung bình 100 ms, năng lực lý thuyết gần 80 operation/giây khi không có bottleneck khác.

Nếu operation chờ I/O, có thể có concurrency lớn hơn số core, nhưng giới hạn chặt có thể là socket, connection pool hoặc remote quota.

### 7.2. Queue budget theo latency

Nếu sustainable service rate là 100 task/giây và queue wait budget là 200 ms, số task chờ trung bình theo Little's Law xấp xỉ:

\[
L_q \approx 100 \times 0.2 = 20
\]

Đây là điểm tham khảo cho trạng thái ổn định. Queue capacity phải được kiểm tra thêm với burst, phân bố service time, payload bytes và p95/p99 queue wait. Queue lớn hơn không làm tăng service rate.

## 8. Đo tài nguyên runtime

### 8.1. CPU và container throttling

Theo dõi:

- CPU usage theo process/container.
- CPU quota và throttled time/periods.
- Run queue và runnable thread.
- CPU time theo operation hoặc endpoint.
- GC CPU và application CPU.

CPU usage 100% của một core không giống 100% của toàn container nhiều core. Luôn đối chiếu với quota thực tế. Container có thể bị throttling dù host còn CPU rảnh.

### 8.2. Heap và garbage collection

Theo dõi:

- Heap used/committed/max.
- Allocation rate.
- Old-generation occupancy sau GC.
- GC pause p95/p99 và frequency.
- Promotion rate và humongous allocation nếu collector hỗ trợ.
- Object retention theo heap dump khi cần.

Heap used tăng trong load ramp chưa chắc là leak; điều quan trọng là xu hướng sau GC và sau khi tải giảm. Nếu old-gen tiếp tục tăng qua nhiều chu kỳ và không phục hồi, kiểm tra retained object và queue/cache.

### 8.3. Off-heap và direct memory

Theo dõi direct buffer pool, native memory tracking nếu bật, mapped memory và container RSS. JVM heap ổn định không chứng minh container memory an toàn.

Payload streaming, TLS buffer, Netty pooled buffer và native library có thể giữ memory ngoài heap. Tính byte budget theo allocation thực tế và kiểm tra release/ownership.

### 8.4. Thread và executor

Theo dõi:

- Thread count theo loại pool.
- Active worker và queue depth.
- Task wait/queue latency.
- Rejection và expired task.
- Blocked/waiting thread.
- Context switching và thread dump khi có stall.

Thread count thấp không đảm bảo service khỏe nếu mọi worker đang blocked trên một dependency. Thread count cao không nhất thiết là throughput cao.

### 8.5. Socket, file descriptor và connection pool

Theo dõi:

- Open file descriptor/socket.
- Connection established/closing/TIME_WAIT.
- Active/idle/pending connection.
- Acquire wait và timeout.
- Connection creation/close rate.
- Remote error và reset.

Pool có thể bão hòa trước khi đạt file descriptor limit. Đo pending waiter và acquire latency, không chỉ active connection count.

## 9. Tuning theo thứ tự

Khi có bottleneck, thay đổi một nhóm giới hạn có chủ đích và chạy lại cùng workload.

### 9.1. Rate limit

Đặt rate limit theo sustainable goodput và burst tolerance. Nếu rate limiter local trên nhiều replica, tính tổng fleet-wide quota. Nếu có tenant, bảo đảm fairness và reserved capacity.

Khi rate limit từ chối nhiều nhưng resource còn headroom, xác minh load model, quota scope và dependency trước khi tăng. Rejection có thể là dấu hiệu rate cap thấp hoặc caller gửi burst ngoài contract.

### 9.2. Concurrency limit

Đặt concurrency gần capacity của resource cần bảo vệ:

- CPU worker theo CPU quota và profiling.
- Database operation theo connection/query capacity.
- HTTP call theo remote service limit.
- Native allocation theo byte budget.

Tăng từng bước nhỏ. Nếu throughput không tăng mà pool wait hoặc latency tăng, quay lại giới hạn trước.

### 9.3. Queue capacity

Chọn queue đủ hấp thụ burst ngắn trong latency budget. Queue phải có hard count/byte cap và task deadline. Nếu queue thường xuyên đầy trong steady state, giảm offered load hoặc tăng service capacity ở bottleneck; không chỉ tăng queue.

### 9.4. Byte budget

Đặt max payload và tổng in-flight bytes. Khi task có kích thước biến động, weighted budget thường phản ánh memory pressure tốt hơn count-only queue.

### 9.5. Retry và timeout

Retry có thể làm offered load tăng nhiều lần. Dùng backoff, jitter, retry budget và deadline. Không giữ concurrency permit trong thời gian backoff; không release permit khi operation nền vẫn đang giữ resource.

### 9.6. Autoscaling

Autoscaling tăng replica nhưng có thể làm tổng connection tới database hoặc remote service tăng theo. Capacity planning phải tính tổng fleet-wide:

\[
C_{\text{fleet}} = C_{\text{per replica}} \times N_{\text{replicas}}
\]

Đặt global dependency budget hoặc quota lease để số replica tăng không làm vượt capacity downstream. Theo dõi scale-up delay và scale-down drain.

## 10. Ví dụ một vòng tuning

Giả sử test API báo cáo với workload mix cố định cho kết quả:

| Offered rate | Goodput | p99 latency | CPU container | DB pool pending |
|---:|---:|---:|---:|---:|
| 80 req/s | 80 req/s | 180 ms | 42% | 0 |
| 120 req/s | 119 req/s | 240 ms | 58% | 1 |
| 160 req/s | 154 req/s | 520 ms | 71% | 8 |
| 200 req/s | 158 req/s | 1.8 s | 74% | 25 |

Đây là số liệu giả định để minh họa. Goodput gần như plateau từ 160 lên 200 req/s, p99 tăng mạnh và DB pending tăng. Dấu hiệu chính là database path đang bão hòa, không phải CPU.

Quy trình:

1. Kiểm tra query latency, connection acquire wait và DB CPU/lock.
2. Không tăng application worker hoặc queue; điều đó sẽ tăng waiter.
3. Tối ưu query/index hoặc giảm số query mỗi report nếu đo xác nhận đây là bottleneck.
4. Đặt concurrency cap cho report theo số DB connection được phân bổ.
5. Đặt queue ngắn theo latency budget và trả overload khi đầy.
6. Chạy lại cùng load profile để so sánh goodput, p99 và DB pending.
7. Chạy soak test và recovery test để xác nhận không có queue/memory drift.

Nếu sau tối ưu DB, knee chuyển lên mức 180 req/s, giới hạn vận hành vẫn nên thấp hơn knee theo headroom cần thiết cho burst, replica failure và biến động dependency.

## 11. Tính headroom và fleet-wide capacity

Không phải mọi replica đều có thể chạy ở mức tối đa cùng lúc. Cần dự phòng:

- Replica restart hoặc rollout.
- Traffic skew giữa zone/tenant.
- Background job và scheduled task.
- GC pause hoặc CPU throttling.
- Dependency maintenance.
- Burst ngoài dự kiến.

### 11.1. N-1 capacity

Nếu service chạy N replica và cần giữ SLO khi mất một replica, kiểm tra:

\[
(N - 1) \times C_{\text{safe per replica}} \ge \lambda_{\text{peak}}
\]

Trong đó \(C_{\text{safe per replica}}\) là capacity an toàn đo được, không phải max throughput ngắn hạn. Nếu điều kiện không đạt, cần thêm replica/headroom, giảm peak load hoặc chấp nhận degraded mode có chủ đích.

### 11.2. Dependency budget

Nếu database chỉ cho service tối đa 60 connection, không cấu hình 20 connection cho mỗi replica rồi autoscale lên 10 replica mà không có global coordination. Tổng demand lý thuyết sẽ vượt database budget.

Chia pool budget theo replica, dùng proxy/pool tập trung hoặc giới hạn fleet-wide concurrency. Tính cả migration, admin và workload khác đang chia sẻ database.

### 11.3. Headroom không phải một phần trăm cố định

Headroom cần dựa trên biến động traffic, khả năng scale, thời gian phát hiện overload, recovery time và failure mode. Service có traffic ổn định và autoscaling nhanh có thể cần mức dự phòng khác service có burst đột ngột hoặc dependency khó mở rộng.

Ghi rõ giả định và lý do chọn operating limit để lần sau có thể đánh giá lại.

## 12. So sánh trước/sau tuning

Một experiment có giá trị phải giữ nguyên các điều kiện không liên quan:

- Cùng application build.
- Cùng dataset và cache state.
- Cùng request mix và arrival profile.
- Cùng số replica/CPU quota.
- Cùng dependency version và capacity.
- Cùng thời gian warm-up và measurement window.

Nếu bắt buộc thay đổi một điều kiện, ghi rõ để tránh so sánh sai.

### 12.1. Chỉ thay đổi một biến chính

Ví dụ:

1. Giữ rate limit và queue, thay concurrency từ 8 lên 10.
2. Chạy lại cùng profile.
3. So sánh goodput, p99, DB wait, CPU và memory.
4. Nếu cải thiện mà vẫn có headroom, tiếp tục thử mức kế tiếp.
5. Nếu xấu đi, revert và kiểm tra bottleneck.

Có thể dùng factorial/controlled experiment khi các tham số tương tác mạnh, nhưng cần thiết kế số lần chạy đủ để phân biệt hiệu ứng.

### 12.2. Lặp lại và báo độ biến động

Chạy nhiều lần sau warm-up và so sánh median cùng range/percentile của kết quả. Một lần chạy có thể bị ảnh hưởng bởi GC, noisy neighbor, network jitter hoặc cache state.

Không chỉ báo một p99 tổng hợp nếu sample size quá nhỏ. Ghi số request, thời lượng, dropped iteration và histogram.

### 12.3. Statistical confidence

Tail percentile cần đủ mẫu. Nếu chỉ có vài trăm request, p99 được suy ra từ rất ít điểm và có thể không ổn định. Tăng measurement duration hoặc load generator capacity để có số mẫu đủ lớn cho percentile cần kiểm tra.

## 13. Kiểm soát chất lượng phép đo

### 13.1. Warm-up và JIT

JVM có JIT compilation, class loading, connection establishment và cache warm-up. Tách warm-up khỏi measurement window. Không đo ngay từ lần request đầu tiên rồi so với steady state.

### 13.2. GC và allocation

Theo dõi allocation rate, GC frequency/pause và old-gen after collection. Nếu chỉ tăng heap để che queue retention, capacity có thể tăng ngắn hạn nhưng vấn đề overload vẫn còn.

### 13.3. Trace sampling và metric cardinality

Trace mọi request trong test lớn có thể tạo overhead và làm telemetry backend bão hòa. Dùng sampling có chủ đích, giữ metric aggregate và tránh label theo request ID/user ID có cardinality lớn.

### 13.4. Load generator có thể che latency

Kiểm tra dropped iteration, scheduler lag và request generation delay. Nếu generator không gửi đúng lịch, offered load thực tế thấp hơn cấu hình.

## 14. Tuning adaptive limits

Adaptive concurrency có thể điều chỉnh limit theo latency, queue wait và congestion signal. Tuy nhiên, controller cần được đo như một phần của hệ thống.

### 14.1. AIMD và gradient-based controller

Một controller kiểu AIMD tăng limit từ từ khi ổn định và giảm nhanh khi congestion. Một số controller dùng gradient giữa latency hiện tại và baseline để ước lượng mức concurrency phù hợp.

Dù dùng thuật toán nào:

- Có min/max hard cap.
- Giới hạn tốc độ thay đổi.
- Dùng smoothing/hysteresis để tránh dao động.
- Không tăng limit khi dependency đang lỗi.
- Ghi metric limit hiện tại và lý do điều chỉnh.
- Có manual override và safe default khi telemetry mất.

### 14.2. Không để nhiều controller đánh nhau

Nếu autoscaler tăng replica, adaptive concurrency tăng per-replica limit và client retry cũng tăng, tổng fleet load có thể tăng đột biến. Xem các controller cùng một hệ thống và tính tổng capacity.

### 14.3. Rollout adaptive controller

Chạy shadow mode để so sánh limit đề xuất với cấu hình hiện tại. Sau đó canary trên một nhóm nhỏ, so sánh SLO, rejection và dependency pressure. Có cơ chế rollback nếu controller làm limit dao động hoặc giảm goodput.

## 15. Tiêu chí dừng test

Đặt stop condition trước khi bắt đầu:

- Error/timeout rate vượt ngưỡng an toàn.
- Database hoặc remote dependency chạm hard limit.
- Heap/direct memory vượt ngưỡng vận hành.
- Queue hoặc pending bytes vượt hard cap.
- CPU throttling hoặc latency vượt ngưỡng trong thời gian định trước.
- Load generator mất khả năng phát đúng offered rate.
- Có dấu hiệu ảnh hưởng môi trường dùng chung.

Stop test không phải thất bại; nó bảo vệ môi trường và xác định failure boundary. Ghi lại tải, metric và thời điểm dừng.

## 16. Checklist trước, trong và sau load test

### Trước test

- [ ] SLO và success criteria được xác định.
- [ ] Workload mix, payload size và tenant distribution đại diện.
- [ ] Open/closed model được chọn đúng mục tiêu.
- [ ] Dataset/cache state được ghi nhận.
- [ ] Environment, build và config hash được lưu.
- [ ] Load generator đủ CPU/network/file descriptor.
- [ ] Dashboard và tracing đã sẵn sàng.
- [ ] Stop condition và người chịu trách nhiệm được xác định.
- [ ] Test data, side effect và cleanup có kế hoạch.

### Trong test

- [ ] Offered/accepted/completed/goodput được theo dõi riêng.
- [ ] p50/p95/p99 và error rate được ghi theo bậc tải.
- [ ] Queue depth và queue wait không bị bỏ qua.
- [ ] CPU quota/throttling, heap, direct memory và GC được quan sát.
- [ ] Thread, socket, file descriptor và connection pool được đo.
- [ ] Downstream latency và saturation được đối chiếu.
- [ ] Generator dropped/late iterations được theo dõi.
- [ ] Test dừng khi chạm safety threshold.

### Sau test

- [ ] Queue, in-flight work và connection trở về baseline.
- [ ] Heap/direct memory và thread count phục hồi theo kỳ vọng.
- [ ] Không còn task hoặc resource từ test bị bỏ sót.
- [ ] So sánh nhiều lần chạy cùng điều kiện.
- [ ] Ghi lại knee, sustainable capacity và headroom.
- [ ] Ghi lý do chọn rate/concurrency/queue/byte limit.
- [ ] Thử canary và rollback trước khi áp dụng toàn fleet.

## 17. Các lỗi thường gặp

- **Chọn limit theo max throughput ngắn hạn:** bỏ qua latency và error sau saturation knee.
- **Chỉ dùng closed-loop:** offered load tự giảm khi service chậm, che overload.
- **Không đo goodput:** response lỗi nhanh bị tính như throughput hữu ích.
- **Không đo queue wait:** queue tăng nhưng chỉ nhìn active worker.
- **Dùng dataset quá nhỏ:** cache/database không giống production.
- **Load generator bị bão hòa:** test không phát đúng tốc độ cấu hình.
- **Đo ngay lúc JVM chưa warm-up:** JIT và connection setup làm sai baseline.
- **Tăng worker để chữa database saturation:** tăng waiter và pool pressure.
- **Tăng queue để giảm rejection:** latency và memory retention tăng.
- **Không tính replica failure:** per-replica cap cộng lại không đủ N-1 capacity.
- **Chỉ nhìn heap:** bỏ qua direct/native memory và container RSS.
- **Chỉ chạy ramp test:** không phát hiện leak trong soak hoặc recovery chậm.
- **Thay nhiều biến cùng lúc:** không biết thay đổi nào tạo kết quả.
- **Không ghi config hash:** lần chạy sau không tái lập được.
- **Không có stop condition:** stress test có thể làm ảnh hưởng môi trường khác.

## 18. Quy trình điều chỉnh giới hạn tải

**1. Chốt SLO và workload.** Định nghĩa goodput, latency, error, request mix, payload và arrival model.

**2. Lập baseline.** Chạy smoke/baseline và ghi mọi resource/dependency metric.

**3. Ramp theo bậc.** Giữ mỗi mức đủ lâu để xác định throughput, queue và latency có ổn định hay không.

**4. Tìm knee.** Xác định nơi goodput plateau hoặc latency/error/resource tăng dốc.

**5. Tìm bottleneck.** Dùng CPU, GC, queue, pool wait, socket và trace để xác định resource thực sự bão hòa.

**6. Chọn operating point.** Đặt rate/concurrency/queue thấp hơn knee với headroom dựa trên burst, N-1 và recovery requirement.

**7. Thay một giới hạn chính.** Chạy lại cùng workload; không tăng queue/concurrency nếu bottleneck không nằm ở đó.

**8. Stress và spike.** Xác minh rejection/backpressure hoạt động khi vượt capacity.

**9. Soak và recovery.** Kiểm tra leak, churn, queue drain và thời gian phục hồi.

**10. Triển khai có kiểm soát.** Canary, theo dõi SLO và dependency budget, rồi mới mở rộng.

## 19. Checklist vận hành

- [ ] Capacity được định nghĩa theo SLO, goodput và headroom.
- [ ] Workload model đại diện request mix và payload distribution.
- [ ] Open-loop/closed-loop được chọn đúng và hiểu coordinated omission.
- [ ] Load generator không phải bottleneck.
- [ ] Test có warm-up, measurement window và repeatability.
- [ ] Đã chạy ramp, stress, spike, soak và recovery phù hợp.
- [ ] Saturation knee được xác định từ nhiều metric.
- [ ] Rate, concurrency, queue và byte budget được đánh giá riêng.
- [ ] Queue capacity dựa trên latency budget và service rate.
- [ ] CPU quota/throttling, heap, direct memory, GC và container RSS được đo.
- [ ] Thread, socket, file descriptor và connection pool được đo.
- [ ] Downstream capacity và fleet-wide/N-1 budget được tính.
- [ ] Retry, autoscaling và adaptive controller không khuếch đại tải.
- [ ] Có stop condition và cleanup sau test.
- [ ] Đã lặp lại test và ghi config/build/data version.
- [ ] Limit mới được canary và có rollback.

Điều chỉnh giới hạn tải là một vòng lặp đo, tìm bottleneck, thay đổi có kiểm soát và xác nhận lại. Rate limit kiểm soát arrival, concurrency limit bảo vệ resource đang dùng, queue giới hạn công việc chờ; giá trị của chúng phải được chọn từ workload và SLO thực tế. Khi tìm được saturation knee, hãy đặt operating point thấp hơn với headroom đủ cho burst, dependency variation và replica failure, rồi xác nhận bằng stress, soak và recovery test.
