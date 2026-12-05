# Đặt tiêu chí hồi quy cho độ trễ và xu hướng tăng tài nguyên

Một lần load test chỉ có ý nghĩa khi kết quả dẫn đến quyết định rõ ràng: phiên bản mới có giữ được chất lượng dịch vụ và ngân sách tài nguyên đã cam kết hay không. Nếu chỉ nhìn throughput hoặc CPU ở một thời điểm, nhóm phát triển có thể bỏ sót tail latency tăng, heap sống tích lũy, connection pool tiến gần giới hạn hoặc thread tăng sau mỗi vòng xử lý.

Tiêu chí hồi quy cần mô tả cả mức chất lượng tuyệt đối và mức thay đổi so với baseline. Mức tuyệt đối bảo vệ SLO và giới hạn vận hành; so sánh baseline giúp phát hiện thay đổi đáng kể ngay cả khi hệ thống vẫn chưa vượt ngưỡng production. Với tài nguyên, cần đánh giá cả mức sử dụng ở tải ổn định và xu hướng tăng theo thời gian hoặc theo số chu kỳ. Một metric tăng tạm thời trong warm-up có thể chấp nhận được; một metric tiếp tục tăng sau khi tải đã ổn định cần được điều tra.

Sau bài học, người học có thể:

- Chọn metric và ngưỡng hồi quy phù hợp với từng loại workload.
- Kết hợp ngưỡng tuyệt đối, thay đổi tương đối và xu hướng theo thời gian.
- Đánh giá percentile độ trễ, throughput, lỗi và tài nguyên trong cùng một lần chạy.
- Phân biệt hồi quy thật với nhiễu đo, warm-up, cache và biến động môi trường.
- Xây dựng quy tắc pass, warn, fail và invalid để tích hợp vào CI.
- Lưu bằng chứng đủ để tái lập và truy nguyên một lần regression.

## 1. Tiêu chí hồi quy bảo vệ điều gì?

Một bộ tiêu chí tốt trả lời bốn câu hỏi:

1. **Người dùng có bị chậm hơn không?** Theo dõi latency distribution, đặc biệt p95/p99 và các operation quan trọng.
2. **Hệ thống có xử lý đủ tải không?** Theo dõi offered load, accepted/completed throughput, error rate, timeout và backlog.
3. **Hệ thống có tiêu thụ quá nhiều tài nguyên không?** Theo dõi CPU, heap, native/off-heap, thread, socket, file descriptor, connection pool và queue.
4. **Tài nguyên có tiếp tục tăng không?** Đo sau warm-up, trong steady state, sau drain và qua nhiều chu kỳ để phát hiện leak hoặc cache không có giới hạn.

Không nên gộp các câu hỏi này thành một điểm tổng hợp duy nhất. Một bài test có thể đạt throughput nhưng p99 xấu; latency có thể tốt trong vài phút đầu nhưng heap hoặc queue tăng liên tục; CPU có thể thấp vì request bị từ chối trước khi tới ứng dụng. Mỗi chiều cần điều kiện pass riêng, đồng thời cần kiểm tra quan hệ giữa chúng.

| Nhóm | Chỉ số thường dùng | Điều kiện cần bảo vệ |
|---|---|---|
| Latency | p50, p90, p95, p99, max; latency theo operation | Thời gian phản hồi nằm trong SLO và không tăng bất thường so với baseline |
| Throughput | Offered, accepted, completed requests/s; message/s | Ứng dụng xử lý được tải mục tiêu mà không âm thầm giảm tốc hoặc bỏ việc |
| Reliability | Error rate, timeout rate, retry rate, rejected request | Không tăng lỗi khi tải và concurrency giữ nguyên |
| CPU | CPU cores, CPU time/request, throttling | Có đủ headroom và không tiêu thụ CPU tăng mạnh cho cùng một công việc |
| Memory | Heap live after GC, RSS, direct/native memory, allocation rate | Nằm trong budget và đạt plateau sau warm-up |
| Concurrency | Live thread, virtual thread nếu có, queue depth, active/pending pool | Không tăng không giới hạn hoặc tiến gần giới hạn gây nghẽn |
| I/O | File descriptor, socket, connection, pool wait | Không rò rỉ và còn đủ headroom cho burst/failure |

## 2. Phân biệt SLO, budget và regression threshold

Ba loại ngưỡng có mục đích khác nhau:

- **SLO/giới hạn tuyệt đối:** chất lượng hoặc tài nguyên tối đa mà hệ thống phải đáp ứng. Ví dụ p95 không quá 300 ms ở workload đã định nghĩa, hoặc RSS không vượt 2 GiB trong container có giới hạn cụ thể.
- **Regression threshold:** mức thay đổi tối đa được chấp nhận so với baseline đã xác nhận. Ví dụ p95 không tăng quá 8% khi workload và môi trường tương đương.
- **Capacity headroom:** khoảng dự phòng trước khi chạm giới hạn kỹ thuật hoặc vận hành. Ví dụ connection pool không được duy trì ở mức 100% trong steady state vì cần chỗ cho burst và tác vụ nội bộ.

Một phiên bản chỉ pass khi thỏa các điều kiện bắt buộc của cả ba nhóm. Nếu baseline cũ đã vi phạm SLO, không nên biến baseline đó thành chuẩn hợp lệ chỉ vì phiên bản mới không xấu hơn. Cần có mục tiêu tuyệt đối độc lập với phép so sánh tương đối.

Ngưỡng regression cũng không nên được đặt bằng cách nhìn vào một lần chạy rồi chọn con số vừa đủ để pass. Hãy xác định ngưỡng từ SLO, budget, mức nhiễu đo đã quan sát và mức thay đổi có ý nghĩa đối với người dùng hoặc vận hành. Ngưỡng phải được ghi thành cấu hình có chủ sở hữu, lý do, ngày rà soát và phạm vi workload.

## 3. Chuẩn hóa phép so sánh trước khi đặt ngưỡng

Latency và tài nguyên thay đổi theo môi trường, dữ liệu và tải. Một phép so sánh không kiểm soát các yếu tố này dễ tạo false positive hoặc che regression.

Trước khi so sánh baseline với candidate, cố định hoặc ghi nhận:

- Phiên bản ứng dụng, JDK/runtime, framework, agent giám sát và cấu hình GC.
- CPU/memory limit, số replica, loại máy, container quota và giới hạn file descriptor.
- Phiên bản database/broker, topology mạng, TLS, connection pool và cấu hình dependency.
- Dataset, kích thước payload, cache state, hot key, tỷ lệ read/write và request mix.
- Offered load, concurrency, ramp-up, thời lượng warm-up và steady state.
- Load generator, vị trí chạy, số worker và việc generator có bị CPU/network saturation hay không.
- Instrumentation, profiler, log level và các tác vụ nền đang hoạt động.

Baseline và candidate nên chạy trên cùng loại môi trường, với cùng request mix và dữ liệu tương đương. Nếu môi trường thay đổi, cần tạo baseline mới hoặc đánh dấu kết quả là không so sánh trực tiếp. Không lấy kết quả từ một generator đang quá tải để kết luận ứng dụng đã cải thiện latency.

### 3.1. Tách warm-up, steady state và recovery

Đặt các giai đoạn trong kịch bản rõ ràng:

```mermaid
flowchart LR
    A[Warm-up] --> B[Steady load]
    B --> C[Drain]
    C --> D[Recovery / settle]
    D --> E[Evaluate thresholds]
```

Warm-up dùng để nạp class, JIT, cache và tạo các kết nối dự kiến. Không dùng toàn bộ giai đoạn này để tính latency steady state, nhưng vẫn cần ghi nhận nếu warm-up vượt startup budget. Steady state là khoảng tải và request mix đã ổn định để tính percentile và mức sử dụng tài nguyên. Drain dừng phát request mới và cho công việc đang chạy hoàn tất. Recovery/settle xác nhận queue, pool, thread và memory có trở về vùng ổn định hay không.

Nếu hệ thống có hành vi quan trọng trong ramp-up hoặc ramp-down, hãy đặt tiêu chí riêng cho các giai đoạn đó. Không trộn mẫu warm-up, spike và steady state vào một histogram rồi so sánh với baseline khác cách lấy mẫu.

### 3.2. Xác minh tải được tạo ra và tải được xử lý

Với open workload model, ghi offered arrival rate và số request bị từ chối hoặc không thể gửi. Với closed model, ghi số virtual user, thời gian think-time và concurrency thực tế. Luôn theo dõi completed throughput và error rate để biết hệ thống đã xử lý bao nhiêu công việc.

Nếu latency giảm nhưng completed throughput cũng giảm, kết quả có thể là do hệ thống từ chối hoặc không nhận đủ tải. Nếu offered rate của candidate thấp hơn baseline, phép so sánh không hợp lệ. Nếu generator bị giới hạn CPU, cần tăng năng lực generator hoặc giảm tải kịch bản trước khi đánh giá ứng dụng.

## 4. Đặt tiêu chí hồi quy cho độ trễ

Latency là phân phối, không phải một con số trung bình. Một số ít request rất chậm có thể ảnh hưởng mạnh đến p99 nhưng hầu như không làm thay đổi mean. Vì vậy, chọn percentile theo trải nghiệm và mức quan trọng của operation.

### 4.1. Theo dõi nhiều percentile

- **p50:** mô tả trải nghiệm của request điển hình; hữu ích để phát hiện thay đổi phổ biến.
- **p90/p95:** phản ánh nhóm request chậm hơn và thường phù hợp với tiêu chí vận hành cho API tương tác.
- **p99:** phát hiện tail latency; quan trọng với hệ thống có fan-out, deadline chặt hoặc workload lớn.
- **Max:** hữu ích để tìm outlier và timeout, nhưng nhạy với một sự kiện đơn lẻ nên không nên dùng làm tiêu chí duy nhất.

Đo latency riêng theo route, operation, message type hoặc dependency quan trọng. Một endpoint nhanh có thể che việc operation thanh toán, ghi dữ liệu hoặc truy vấn báo cáo đã chậm đi. Không chỉ so sánh percentile tổng nếu request mix giữa hai lần chạy có thể khác nhau.

Histogram cần giữ bucket đủ chi tiết ở vùng gần SLO. Nếu hệ thống chỉ export average hoặc bucket quá rộng, p99 có thể không đáng tin. Khi tổng hợp nhiều instance, dùng histogram có thể merge đúng cách; không lấy trung bình các p99 của từng instance để tạo p99 toàn fleet.

### 4.2. Kết hợp ngưỡng tuyệt đối và tương đối

Với latency percentile `L`, có thể định nghĩa:

\[
L_{candidate} \leq L_{SLO}
\]

và:

\[
\frac{L_{candidate}-L_{baseline}}{L_{baseline}} \leq r_{max}
\]

Trong đó `r_max` là mức tăng tương đối tối đa được chấp nhận. Khi baseline rất nhỏ hoặc gần 0, tỷ lệ phần trăm có thể phóng đại thay đổi; khi đó dùng thêm ngưỡng chênh lệch tuyệt đối `ΔL_max`:

\[
L_{candidate}-L_{baseline} \leq \Delta L_{max}
\]

Ví dụ minh họa: p95 của operation quan trọng phải dưới 250 ms và không tăng quá 10% so với baseline; p99 phải dưới 600 ms và không tăng quá 15%. Đây chỉ là ví dụ cách kết hợp ngưỡng, không phải giá trị mặc định cho mọi dịch vụ. Ngưỡng thật phải dựa trên SLO, dữ liệu production và khả năng của dependency.

### 4.3. Đảm bảo percentile có đủ mẫu

Percentile ở vùng đuôi cần đủ số lượng quan sát. Nếu chỉ có vài trăm request, p99 có thể gần như đại diện cho một mẫu đơn lẻ. Tăng số mẫu, kéo dài steady state hoặc lặp lại nhiều lần khi cần. Lưu số lượng mẫu cùng percentile và đánh dấu invalid nếu không đủ dữ liệu để đánh giá theo độ tin cậy đã chọn.

Với load generator, tránh coordinated omission: một client chỉ gửi request tiếp theo sau khi request trước hoàn tất có thể không ghi nhận đầy đủ thời gian chờ khi hệ thống bị chậm. Chọn công cụ và workload model có cách đo phù hợp, ghi rõ offered schedule và cách tính latency. Không so sánh histogram từ hai phương pháp đo khác nhau mà không chuẩn hóa.

### 4.4. Độ trễ cần đi cùng throughput và lỗi

Một bộ điều kiện latency nên được ghép với:

- Completed throughput đạt tối thiểu mục tiêu trong cùng khoảng đo.
- Error/timeout/rejection rate không vượt budget.
- Offered rate và concurrency thực tế tương đương baseline.
- Queue depth và pool wait không tăng liên tục trong steady state.
- Không có retry storm làm tăng tải nội bộ nhưng bị che bởi response thành công cuối cùng.

Ví dụ, p95 tăng 12% có thể là regression ngay cả khi vẫn dưới SLO; p95 giảm 5% nhưng timeout tăng từ 0.1% lên 3% là fail. Tất cả các điều kiện phải được đọc cùng nhau.

## 5. Đặt tiêu chí cho xu hướng tăng tài nguyên

Mức sử dụng tài nguyên tại một thời điểm và tốc độ tăng tài nguyên trả lời hai câu hỏi khác nhau. Mức sử dụng cho biết headroom hiện tại; xu hướng tăng cho biết hệ thống có đang tích lũy tài nguyên hoặc tiến dần đến giới hạn hay không.

Đo ít nhất ba mốc: sau warm-up, trong steady state và sau drain/settle. Với bài soak hoặc repeated lifecycle test, lấy snapshot theo khoảng thời gian hoặc sau từng chu kỳ. Giữ workload tương đương để so sánh.

### 5.1. Heap, RSS và off-heap

Không dùng riêng heap committed hoặc RSS để kết luận leak. Heap committed có thể được JVM giữ lại để tái sử dụng; RSS còn bao gồm metaspace, code cache, direct memory, native allocation, thread stack và vùng memory map.

Các tiêu chí nên tách riêng:

- **Heap live/retained sau GC:** theo dõi xu hướng object còn sống và retained size; tăng liên tục qua các vòng lặp cần heap histogram hoặc heap dump.
- **Heap allocation rate:** đo bytes allocated trên giây hoặc trên request để phát hiện thay đổi chi phí cấp phát.
- **GC:** theo dõi pause p95/p99, số lần GC, thời gian CPU dành cho GC và promotion/old generation. Tăng GC time có thể là nguyên nhân latency tăng.
- **RSS/container memory:** đặt hard budget theo memory limit và headroom cần thiết; theo dõi peak và steady state.
- **Direct/native memory:** theo dõi BufferPoolMXBean, NMT hoặc metric thư viện; đặt giới hạn và kiểm tra plateau sau drain.
- **Metaspace/class loader:** theo dõi xu hướng sau reload hoặc tạo application context lặp lại.

Ví dụ tiêu chí có thể yêu cầu RSS steady state dưới 70% memory limit, heap live sau settle không tăng quá một tolerance so với baseline và direct buffer không tăng theo số vòng. Tỷ lệ và tolerance phải được xác định theo container, GC, workload và mức headroom thực tế.

### 5.2. CPU và chi phí trên mỗi đơn vị công việc

CPU utilization cao có thể chấp nhận trong load test nếu vẫn giữ latency và throughput trong budget, nhưng cần đủ headroom cho burst, GC, retry và tác vụ nền. Theo dõi CPU throttling nếu chạy trong container; CPU quota bị throttling có thể làm tail latency tăng dù average utilization không quá cao.

Ngoài CPU cores hoặc CPU time tổng, tính chi phí chuẩn hóa:

\[
CPU/request = \frac{CPU\ time\ trong\ khoảng\ đo}{completed\ requests}
\]

Tương tự, có thể theo dõi allocated bytes/request, bytes transferred/request hoặc số connection acquire/request. Chỉ số chuẩn hóa giúp phân biệt hệ thống dùng nhiều CPU vì xử lý nhiều request hơn với hệ thống tốn nhiều CPU hơn cho cùng một request mix.

### 5.3. Thread, queue và connection pool

Theo dõi live platform thread, virtual thread nếu runtime hỗ trợ, số task pending, queue depth, active/idle/pending connection và pool acquisition wait. Đặt ngưỡng theo giới hạn pool/executor và headroom cần thiết.

Một queue tăng trong giai đoạn ramp-up có thể bình thường, nhưng queue phải đạt trạng thái ổn định khi arrival rate và service rate cân bằng. Nếu queue tiếp tục tăng trong steady state, hệ thống không theo kịp tải. Nếu queue không giảm sau drain, cần kiểm tra consumer, worker và cancellation.

Pool không nên được đánh giá chỉ bằng tổng connection. Hãy đo active lease, idle connection, pending acquire, timeout và thời gian chờ. Pool có 100% connection active trong thời gian dài có thể gây tail latency dù số connection vẫn nằm trong cấu hình. Một pool có nhiều idle connection sau khi dừng có thể là shared pool hợp lệ; xác định rõ owner trước khi fail.

### 5.4. File descriptor, socket và network

Đặt budget cho file descriptor dựa trên giới hạn process/container và nhu cầu đồng thời của listener, client, log, file và thư viện nền. Theo dõi số descriptor mở, socket theo trạng thái, connection churn, retransmission và network throughput.

Một số socket ở TIME_WAIT sau khi đóng là hành vi TCP bình thường. Tiêu chí leak nên tập trung vào descriptor còn được process giữ, socket CLOSE_WAIT kéo dài, listener/connection của instance đã dừng và xu hướng mở socket không giảm sau settle. Đặt headroom để hệ thống vẫn hoạt động khi dependency retry hoặc khi số connection tăng tạm thời.

### 5.5. Đặt tiêu chí tăng trưởng theo thời gian và chu kỳ

Gọi `R(t)` là metric tài nguyên tại thời điểm `t` sau warm-up. Với một đoạn steady state hoặc soak test, ước lượng xu hướng:

\[
growth\ rate = \frac{R(t_2)-R(t_1)}{t_2-t_1}
\]

Với repeated lifecycle test, nếu `R(i)` là metric sau chu kỳ thứ `i`:

\[
growth\ per\ cycle = \frac{R(n)-R(k)}{n-k}
\]

Chỉ tính slope trên đoạn sau warm-up và sau khi điều kiện tải đã ổn định. Dùng nhiều điểm đo, không chỉ hai snapshot, để giảm ảnh hưởng của một spike. Có thể dùng hồi quy tuyến tính đơn giản, median slope hoặc robust regression tùy mức nhiễu. Cần xem cả đường dữ liệu thô để phát hiện bước nhảy, chu kỳ GC hoặc cache warm-up.

Tiêu chí tăng trưởng phải gắn với ý nghĩa của metric:

| Metric | Cách đặt tiêu chí xu hướng |
|---|---|
| Heap live sau GC | Không tăng liên tục qua các chu kỳ giống nhau; retained object của instance cũ phải được giải thích |
| RSS/native memory | Slope sau warm-up nằm trong tolerance và peak còn headroom so với container limit |
| Direct buffer | Count/bytes đạt plateau hoặc tuân theo giới hạn pool đã cấu hình |
| Thread thuộc instance | Sau shutdown không còn thread của instance; tổng thread nền được phép giữ ổn định |
| File descriptor thuộc instance | Resource đã đóng; số descriptor process trở về vùng nền có tolerance |
| Queue depth | Không có slope dương kéo dài trong steady state; sau drain phải về mức mục tiêu |
| Active/pending connection | Active lease của instance bằng 0 sau shutdown; pending acquire không tích lũy |
| CPU/request và allocation/request | Không tăng quá regression budget khi workload và throughput tương đương |

Nếu metric tăng rồi đạt plateau, xác định giới hạn cache/pool và kiểm tra plateau có nằm trong budget. Nếu metric tăng gần tuyến tính theo thời gian hoặc số vòng, đó là tín hiệu mạnh hơn của leak hoặc backlog không được tiêu thụ. Không coi mọi slope dương là lỗi nếu metric có bản chất tích lũy hợp lệ và đã có giới hạn rõ ràng.

## 6. Xây dựng bảng tiêu chí pass/warn/fail

Một bảng tiêu chí có thể chứa metric, phạm vi, điều kiện đo, ngưỡng tuyệt đối, ngưỡng regression, hành động khi vi phạm và chủ sở hữu. Ví dụ dưới đây chỉ minh họa cấu trúc:

| Metric | Điều kiện đo | Pass | Warn | Fail |
|---|---|---|---|---|
| p95 latency | Steady state, theo operation chính | Dưới SLO và regression trong budget | Gần ngưỡng hoặc tăng sát budget | Vượt SLO hoặc regression threshold |
| p99 latency | Steady state, đủ mẫu | Dưới tail-latency SLO | Dao động cao, cần chạy lại | Vượt SLO hoặc tăng vượt budget đã duyệt |
| Error/timeout rate | Cùng offered load | Trong error budget | Tăng nhưng chưa chạm budget | Vượt error budget hoặc có lỗi nghiêm trọng |
| Completed throughput | Cùng request mix | Đạt mục tiêu | Sát mức tối thiểu | Thấp hơn mục tiêu hoặc giảm vượt tolerance |
| CPU/request | Cùng workload và throughput | Trong budget | Tăng gần ngưỡng regression | Tăng vượt budget hoặc CPU throttling làm vi phạm SLO |
| Heap live/RSS | Sau warm-up và settle | Dưới budget, xu hướng ổn định | Tăng sát tolerance | Vượt hard limit hoặc tăng không ổn định |
| Thread/FD/pool lease | Sau shutdown | Resource riêng instance đã đóng | Có sai lệch đo cần xác minh | Resource còn mở sau deadline hoặc vượt giới hạn |
| Queue depth | Steady state và sau drain | Không tích lũy; drain về mục tiêu | Có spike nhưng phục hồi chậm | Tăng liên tục hoặc không drain được |

Quy tắc quyết định nên được định nghĩa rõ:

- **PASS:** tất cả điều kiện bắt buộc nằm trong budget, dữ liệu hợp lệ và workload đạt mục tiêu.
- **WARN:** chưa vi phạm hard limit nhưng tiến gần budget, kết quả có độ biến động cao hoặc có tín hiệu cần theo dõi. WARN không được tự động coi là PASS nếu metric đó là gate bắt buộc.
- **FAIL:** vi phạm SLO, regression threshold, hard resource limit hoặc invariant về cleanup.
- **INVALID:** tải không đạt, generator bị bão hòa, thiếu mẫu, dependency/environment khác baseline hoặc instrumentation lỗi khiến phép so sánh không đáng tin.

Không nên gộp INVALID thành PASS. Khi test invalid, sửa điều kiện đo và chạy lại; không dùng kết quả invalid để chấp nhận release.

## 7. Định lượng thay đổi và xử lý nhiễu

Với metric có giá trị baseline `B` và candidate `C`, thay đổi tương đối thường được tính:

\[
change\ percent = \frac{C-B}{B} \times 100\%
\]

Với metric mà giá trị thấp hơn tốt hơn như latency hoặc CPU/request, số dương thường là regression. Với metric mà giá trị cao hơn tốt hơn như throughput, dấu và ngưỡng cần đảo chiều. Với error rate hoặc resource growth, cần so sánh cả mức tuyệt đối lẫn mức thay đổi.

Nếu baseline gần 0, phần trăm không ổn định; dùng absolute delta. Nếu metric có phân phối lệch hoặc outlier, không chỉ so sánh mean. Dùng histogram, median của nhiều lần chạy, percentile và khoảng tin cậy phù hợp. Với các lần chạy độc lập, có thể bootstrap để ước lượng khoảng tin cậy của chênh lệch percentile; cần đủ mẫu và cùng cách lấy mẫu.

### 7.1. Ước lượng noise floor

Chạy baseline nhiều lần trong cùng môi trường để biết mức dao động bình thường. Nếu p95 dao động 5% giữa các lần chạy, ngưỡng regression 2% có thể tạo nhiều false positive. Cần giảm nhiễu môi trường, tăng số lần chạy hoặc chọn ngưỡng có ý nghĩa thực tế hơn.

Các nguồn nhiễu thường gặp:

- CPU contention từ tiến trình khác, noisy neighbor và throttling.
- GC, JIT, class loading, page cache và filesystem cache.
- Database checkpoint, compaction, replication hoặc background maintenance.
- Network jitter, DNS, TLS handshake và load balancer routing.
- Test runner thay đổi số worker hoặc bị giới hạn tài nguyên.
- Logging/profiling/agent làm thay đổi allocation hoặc CPU.

Nếu baseline và candidate đều có biến động lớn, đừng chỉ tăng tolerance cho đến khi mọi thứ pass. Hãy cải thiện tính ổn định của môi trường và cách chạy test trước.

### 7.2. Tránh nhiều ngưỡng tạo false positive

Một test có thể theo dõi hàng chục metric. Nếu mọi metric đều có một phép kiểm định độc lập, xác suất có ít nhất một cảnh báo giả sẽ tăng. Phân nhóm metric thành gate bắt buộc và metric chẩn đoán; xác định trước metric nào quyết định release. Có thể yêu cầu nhiều lần chạy xác nhận khi một metric nhiễu vi phạm nhẹ, nhưng không trì hoãn xử lý invariant như file descriptor bị leak hoặc hard memory limit bị vượt.

Khi có nhiều operation, xác định trước danh sách operation quan trọng và cách tổng hợp. Không chọn operation sau khi đã xem kết quả để làm cho candidate pass. Nếu một operation ít traffic nhưng quan trọng, tạo workload riêng để thu đủ mẫu.

## 8. Ví dụ cấu hình regression policy

Một policy nên để ngưỡng cạnh metric và nêu rõ workload, giai đoạn đo, baseline, điều kiện invalid và hành động. JSON sau chỉ minh họa cấu trúc; các giá trị phải được thay bằng SLO và budget đã được nhóm sở hữu phê duyệt.

```json
{
  "policy": "runtime-load-regression-v1",
  "workload": {
    "profile": "steady-api-mix",
    "phase": "steady-state",
    "offered_rate_rps": 800,
    "minimum_completed_rate_rps": 780,
    "minimum_samples_per_operation": 20000
  },
  "latency": {
    "checkout": {
      "p95_max_ms": 250,
      "p95_regression_max_percent": 10,
      "p99_max_ms": 600,
      "p99_regression_max_percent": 15
    }
  },
  "reliability": {
    "error_rate_max_percent": 0.2,
    "timeout_rate_max_percent": 0.05
  },
  "resources": {
    "container_rss_max_bytes": 1610612736,
    "cpu_per_request_regression_max_percent": 8,
    "post_stop_owned_threads": 0,
    "post_stop_owned_descriptors": 0,
    "steady_state_queue_growth_max_per_minute": 0
  },
  "validity": {
    "require_same_runtime_and_limits": true,
    "require_generator_headroom": true,
    "require_baseline_id": true
  }
}
```

Không nên lưu policy chỉ dưới dạng các con số mà thiếu đơn vị, phase và operation. `p95_max_ms` cần biết thuộc operation nào; RSS cần biết đo ở process hay container; queue growth cần biết đo trong khoảng steady state nào; owned thread cần có quy tắc xác định owner. Policy thực tế cũng cần ghi cách lấy baseline, tolerance, số lần chạy xác nhận và nơi lưu artifact.

## 9. Quy trình đánh giá một candidate

Một quy trình có thể triển khai trong CI như sau:

1. Kiểm tra cấu hình và điều kiện môi trường; xác nhận baseline tương thích.
2. Khởi động candidate, đợi readiness và chạy warm-up.
3. Chạy workload cố định, ghi offered/accepted/completed rate, latency histogram, lỗi và metric tài nguyên.
4. Drain workload, đợi resource settle và ghi snapshot cuối.
5. Kiểm tra tính hợp lệ của dữ liệu: đủ mẫu, generator còn headroom, dependency không có sự cố ngoài dự kiến.
6. So sánh SLO tuyệt đối, regression threshold và resource budget.
7. Gán PASS/WARN/FAIL/INVALID và lưu báo cáo cùng artifact.
8. Nếu vi phạm nhẹ ở metric nhiễu, chạy lại theo chính sách xác nhận đã định trước; không chạy lặp tùy ý cho đến khi có kết quả pass.

Ví dụ báo cáo nên ghi cả baseline và candidate:

| Metric | Baseline | Candidate | Thay đổi | Kết quả minh họa |
|---|---:|---:|---:|---|
| Checkout p95 | 180 ms | 198 ms | +10% | WARN nếu budget cho phép tối đa 10%; cần xem quy tắc biên |
| Checkout p99 | 420 ms | 510 ms | +21.4% | FAIL nếu regression budget là 15% |
| Error rate | 0.08% | 0.07% | -0.01 điểm % | PASS theo ví dụ |
| Completed throughput | 800 req/s | 798 req/s | -0.25% | PASS nếu đạt minimum 780 req/s |
| CPU/request | 1.8 ms | 1.95 ms | +8.3% | FAIL nếu budget tối đa 8% |
| RSS steady state | 1.1 GiB | 1.25 GiB | +13.6% | Kiểm tra cả hard budget và mức tăng cho phép |
| Owned thread sau stop | 0 | 1 | +1 | FAIL theo invariant cleanup |

Các số liệu là ví dụ giả định để minh họa cách ra quyết định. Nếu ngưỡng là `<= 10%`, kết quả đúng 10% được xử lý theo toán tử đã khai báo; cần quy định rõ `<` hay `<=` trong policy để không có tranh luận giữa các hệ thống CI.

## 10. Phân tích tương quan khi latency và tài nguyên cùng thay đổi

Khi p95 tăng cùng CPU/request, có thể code path mới tốn CPU hơn, lock contention tăng hoặc GC làm gián đoạn xử lý. Khi p99 tăng cùng pool wait và pending acquire, có thể pool quá nhỏ hoặc connection giữ quá lâu. Khi latency tăng cùng queue depth, arrival rate có thể vượt service rate. Khi RSS tăng nhưng heap live ổn định, xem direct/native memory, metaspace, thread stack và memory mapping.

| Dấu hiệu kết hợp | Hướng điều tra |
|---|---|
| p95/p99 tăng, CPU/request tăng | CPU profile, allocation hot path, lock contention, throttling |
| p99 tăng, pool wait/pending tăng | Connection leak, pool sizing, downstream latency, transaction duration |
| Latency tăng, queue slope dương | Arrival/service rate, consumer concurrency, backpressure và downstream bottleneck |
| RSS tăng, heap live ổn định | Direct buffer, native allocation, metaspace, thread stack, mmap |
| Heap live và old-gen tăng qua vòng | Retained object, cache eviction, listener, ThreadLocal, queue |
| Thread tăng và context reload lặp lại | Executor, scheduler, thread context class loader và shutdown hook |
| Error/timeout tăng nhưng CPU thấp | Dependency/network failure, circuit breaker, request rejection hoặc generator thiếu tải |
| Throughput giảm, latency có vẻ tốt hơn | Offered load, request rejection, timeout bị loại khỏi histogram, coordinated omission |

Tương quan không tự chứng minh quan hệ nhân quả. Hãy đối chiếu timestamp và trace/span, sau đó thay đổi một yếu tố hoặc chạy một thí nghiệm có kiểm soát để xác nhận nguyên nhân.

## 11. Các lỗi thường gặp khi đặt regression gate

- **Chỉ so sánh average latency:** bỏ sót tail latency và nhóm operation chậm. Dùng percentile theo operation cùng histogram đủ mẫu.
- **Chỉ dùng ngưỡng tương đối:** baseline đã xấu vẫn có thể pass. Luôn giữ SLO và hard budget tuyệt đối.
- **Chỉ dùng ngưỡng tuyệt đối:** thay đổi đáng kể có thể bị bỏ qua khi hệ thống còn xa SLO. Bổ sung regression threshold so với baseline.
- **Không cố định request mix:** thay đổi tỷ lệ read/write hoặc payload khiến phép so sánh sai. Ghi và kiểm tra workload profile.
- **Chụp memory ngay sau startup:** JIT/cache/warm-up tạo tăng trưởng hợp lệ. Đo sau warm-up và theo dõi xu hướng steady state.
- **Dùng RSS làm đại diện duy nhất cho heap:** bỏ sót native hoặc diễn giải sai memory được JVM giữ lại. Tách heap, direct/native, metaspace và RSS.
- **Không kiểm tra generator:** generator bão hòa có thể làm offered load giảm và latency trông tốt hơn. Đặt validity gate cho generator.
- **Chạy lại tùy ý đến khi pass:** tạo selection bias và che flaky regression. Quy định trước số lần xác nhận và cách tổng hợp.
- **Đặt ngưỡng không có owner:** policy dần lỗi thời khi workload hoặc SLO thay đổi. Mỗi threshold cần chủ sở hữu và lịch rà soát.
- **Bỏ qua cleanup sau test:** test runner giữ connection hoặc thread và làm sai snapshot. Đo owner của ứng dụng và owner của harness riêng biệt.

## 12. Duy trì baseline và quản lý thay đổi ngưỡng

Baseline là một artifact có phiên bản, không phải một con số được ghi tay trong ticket. Lưu ID commit, build, runtime, cấu hình, workload, môi trường, timestamp, metric histogram và resource snapshot. Baseline chỉ được cập nhật khi có lý do rõ ràng, chẳng hạn thay đổi SLO, phần cứng, dependency hoặc workload profile.

Khi thay đổi ngưỡng:

- Ghi metric, đơn vị, operation, phase và loại ngưỡng (absolute, relative, slope hoặc invariant).
- Ghi lý do thay đổi, bằng chứng đo và tác động tới SLO/capacity.
- Có người sở hữu dịch vụ và người chịu trách nhiệm budget xác nhận.
- Giữ lịch sử policy để có thể giải thích vì sao một build cũ pass còn build mới fail.
- Đặt thời điểm rà soát khi traffic, kiến trúc, runtime hoặc giới hạn hạ tầng thay đổi.

Không tự động nâng baseline sau mỗi lần build vì như vậy một regression nhỏ nhưng liên tục có thể trở thành chuẩn mới. Nếu cần adaptive baseline cho môi trường nhiều biến động, giới hạn tốc độ cập nhật, yêu cầu nhiều mẫu hợp lệ và giữ một guardrail tuyệt đối độc lập.

## 13. Checklist trước khi bật gate trong CI

- [ ] Mỗi metric có đơn vị, operation/resource owner, phase và nguồn đo.
- [ ] Có SLO hoặc hard limit tuyệt đối cùng regression threshold so với baseline.
- [ ] Workload, dataset, request mix, offered rate và concurrency có thể tái lập.
- [ ] Warm-up, steady state, drain và recovery được tách rõ.
- [ ] Percentile có đủ mẫu; histogram và cách tính không gây coordinated omission.
- [ ] Throughput và error rate được kiểm tra cùng latency.
- [ ] CPU, heap live, RSS, direct/native, thread, FD/socket, pool và queue có budget phù hợp.
- [ ] Có tiêu chí slope theo thời gian hoặc chu kỳ cho metric cần phát hiện tích lũy.
- [ ] Generator và dependency được kiểm tra để đánh dấu kết quả INVALID khi phép đo không đáng tin.
- [ ] PASS/WARN/FAIL/INVALID và số lần chạy xác nhận được quy định trước.
- [ ] Baseline có version, owner, lý do và lịch rà soát.
- [ ] Báo cáo lưu histogram, snapshot, cấu hình và artifact chẩn đoán để tái lập.

Tiêu chí hồi quy hữu ích phải đủ nhạy để phát hiện thay đổi có ý nghĩa, đủ ổn định để không chặn build vì nhiễu và đủ rõ để người nhận biết bước tiếp theo. Kết hợp latency distribution, throughput, error rate, mức sử dụng tài nguyên và slope tăng trưởng sẽ giúp nhóm phát hiện cả suy giảm trải nghiệm lẫn áp lực tài nguyên tích lũy trước khi chúng vượt giới hạn production.
