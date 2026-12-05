# Kiểm chứng thay đổi cấu hình GC bằng tải đại diện

## 1. Vì sao phải kiểm chứng bằng workload thực tế?

Thay đổi garbage collector (GC), kích thước heap hoặc tham số JVM có thể làm thay đổi pause time, throughput, CPU consumption và memory footprint. Một cấu hình giảm pause trong benchmark nhỏ chưa chắc cải thiện p99 latency của dịch vụ; một cấu hình tăng throughput có thể làm CPU hoặc RSS vượt ngân sách container khi chạy tải dài.

Vì vậy, quyết định cấu hình GC cần dựa trên một thử nghiệm có kiểm soát với workload đại diện. Mục tiêu là trả lời được ba câu hỏi:

1. Cấu hình mới có cải thiện chỉ tiêu dịch vụ đang cần cải thiện không?
2. Cải thiện đó có đạt được trong giới hạn CPU, heap, native memory và container không?
3. Kết quả có lặp lại được khi chạy lại với cùng điều kiện không?

Trong module `RUNTIME_RESOURCE_MANAGEMENT`, GC là một phần của quản lý CPU và bộ nhớ runtime. Việc kiểm chứng cần quan sát GC cùng ứng dụng, dependency và container. GC log riêng lẻ không thể cho biết toàn bộ trải nghiệm request hoặc khả năng chịu tải của hệ thống.

## 2. Bắt đầu bằng giả thuyết và tiêu chí chấp nhận

Không nên bắt đầu bằng cách thử ngẫu nhiên nhiều JVM flags. Trước tiên, mô tả vấn đề đang gặp và lý do tin rằng cấu hình GC có thể tác động đến nó.

Ví dụ về giả thuyết:

- p99 latency tăng do các đợt stop-the-world pause trùng với request quan trọng; thử nghiệm collector khác có thể giảm tail latency.
- GC dùng nhiều CPU làm giảm CPU còn lại cho application thread; điều chỉnh heap hoặc collector có thể giảm tổng CPU cost.
- Heap occupancy tăng nhanh và allocation stall xuất hiện trong burst; cần kiểm tra heap budget, allocation rate và khả năng thu gom trước khi đổi collector.
- Concurrent GC làm CPU throttling tăng trong container có quota thấp; collector khác hoặc ngân sách CPU lớn hơn có thể cải thiện độ ổn định.

Một giả thuyết tốt nêu rõ chỉ số hiện tại, nguyên nhân nghi ngờ, thay đổi dự kiến và điều kiện bác bỏ giả thuyết.

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Vấn đề | p99 latency, throughput, GC pause, CPU hay memory đang không đạt mục tiêu? |
| Phạm vi | Endpoint, batch job, service hay toàn bộ tiến trình? |
| Giả thuyết | Thay đổi GC sẽ tác động qua cơ chế nào? |
| Chỉ số chính | Metric nào quyết định thành công? |
| Guardrail | CPU, RSS, error rate, timeout hoặc memory headroom không được vượt ngưỡng nào? |
| Điều kiện dừng | Khi nào thử nghiệm phải dừng hoặc rollback? |

Tiêu chí chấp nhận phải được xác định trước khi chạy. Nếu chỉ chọn metric có lợi sau khi xem kết quả, rất dễ kết luận sai do chọn lọc số liệu.

## 3. Xây dựng workload đại diện

Workload đại diện mô phỏng những đặc điểm có ảnh hưởng đến allocation, live set, GC và thời gian phản hồi trong môi trường thật. Tăng số request mỗi giây nhưng dùng payload và đường xử lý khác production không tạo ra phép so sánh đáng tin cậy.

### 3.1. Đặc điểm nghiệp vụ và phân bố request

Thu thập hoặc mô tả:

- Tỷ lệ request theo endpoint và loại thao tác.
- Tỷ lệ đọc/ghi, cache hit/miss và các nhánh nghiệp vụ quan trọng.
- Kích thước payload trung bình, p95, p99 và trường hợp lớn nhất được phép.
- Phân bố kiểu dữ liệu, số phần tử trong collection và độ sâu object graph.
- Tỷ lệ thành công, lỗi, retry và cancellation.
- Tần suất tác vụ nền, scheduler, batch và xử lý bất đồng bộ.

Nếu production có nhiều loại request, load test chỉ gọi endpoint nhẹ nhất sẽ đánh giá thấp allocation và không đại diện cho contention giữa các luồng công việc.

### 3.2. Dữ liệu và trạng thái ứng dụng

Dữ liệu thử nghiệm phải có quy mô và phân bố tương tự dữ liệu thật. Dataset quá nhỏ có thể nằm hoàn toàn trong cache, làm giảm I/O và thay đổi allocation. Dataset quá đơn giản cũng có thể khiến JIT tối ưu một đường thực thi không đại diện.

Xác định rõ mỗi lần chạy sẽ:

- Khởi động với cache lạnh hay cache đã warm-up.
- Tái sử dụng hay tạo mới session, object và kết nối.
- Đọc dữ liệu đã có hay ghi dữ liệu mới.
- Dùng cùng một dataset hay một tập dữ liệu được làm mới.
- Có tác vụ nền hoặc lịch chạy định kỳ nào trùng với thời gian đo.

Nếu cache warm-up là một phần hoạt động bình thường, hãy đưa nó vào pha warm-up riêng. Không để trạng thái cache vô tình khác nhau giữa baseline và candidate.

### 3.3. Concurrency và thời gian giữ object

Concurrency ảnh hưởng số request, payload và object graph cùng tồn tại trên heap. Một workload có throughput giống production nhưng concurrency thấp hơn có thể có live set đỉnh thấp hơn đáng kể.

Đo hoặc ước lượng:

- Số request in-flight.
- Số worker đang hoạt động và số tác vụ đang chờ.
- Thời gian xử lý và thời gian chờ dependency.
- Kích thước dữ liệu được giữ trong suốt request.
- Thời gian giữ connection, buffer và context.

Cần tái tạo cả tải bình thường lẫn burst. Nếu dịch vụ thường xuyên có các đợt tăng tải ngắn, chỉ đo steady-state sẽ bỏ qua tình huống dễ gây allocation burst và GC pressure.

## 4. Chọn mô hình phát tải phù hợp

Hai mô hình phổ biến là open workload và closed workload. Chúng mô phỏng hai kiểu nguồn tải khác nhau.

### 4.1. Open workload

Open workload phát request theo arrival rate định trước, độc lập với response time của hệ thống. Ví dụ, load generator gửi 2.000 request mỗi giây dù dịch vụ đang phản hồi nhanh hay chậm.

Mô hình này phù hợp khi request đến từ người dùng, queue hoặc hệ thống bên ngoài và tốc độ đến không tự giảm ngay khi dịch vụ chậm. Nó giúp phát hiện backlog, queue growth và khả năng hệ thống duy trì throughput khi arrival rate cố định.

Nếu hệ thống không theo kịp, queue sẽ tăng, latency và rejection có thể tăng. Đây là tín hiệu quan trọng khi kiểm chứng GC trong tình huống quá tải.

### 4.2. Closed workload

Closed workload dùng số client ảo cố định. Một client gửi request tiếp theo sau khi request trước hoàn tất, có thể cộng thêm think time. Khi response time tăng, tốc độ gửi request tự giảm.

Mô hình này phù hợp với nhóm người dùng tương tác có số lượng phiên đồng thời hữu hạn. Tuy nhiên, nếu dùng nó để đại diện cho nguồn tải độc lập, tốc độ request có thể giảm đúng lúc hệ thống chậm và che khuất mức độ quá tải.

### 4.3. Dùng cả hai khi cần

Nếu production có cả lưu lượng người dùng tương tác và producer gửi sự kiện liên tục, nên thử cả hai kiểu. Ghi rõ arrival rate, virtual users, think time và cách load generator xử lý request bị chậm.

Load generator phải đủ năng lực phát tải. Theo dõi CPU, memory, network và queue của máy phát tải; nếu chính load generator bị bão hòa thì số đo throughput của ứng dụng không còn đáng tin cậy.

## 5. Cố định môi trường so sánh

Để biết chênh lệch đến từ cấu hình GC, giữ các điều kiện khác nhất quán giữa baseline và candidate.

| Yếu tố | Cần giữ hoặc ghi lại |
|---|---|
| JVM | Cùng vendor, phiên bản JDK và build |
| Runtime flags | Ghi toàn bộ flags; chỉ thay đổi nhóm cần kiểm chứng |
| CPU | Cùng loại node, core topology, quota và CPU limit |
| Memory | Cùng container memory limit và ngân sách tổng |
| Heap | Giữ `-Xms`/`-Xmx` tương đương khi so sánh collector nếu phù hợp; ghi rõ nếu thay đổi |
| Ứng dụng | Cùng artifact, dependency và cấu hình nghiệp vụ |
| Dữ liệu | Cùng dataset, phân bố và trạng thái ban đầu |
| Dependency | Cùng database, cache, network path và giới hạn dịch vụ |
| Load generator | Cùng máy, phiên bản, script và cấu hình |
| Quan sát | Cùng cách thu GC logs, JFR, metrics và traces |

Khi so sánh hai collector, việc giữ heap budget và container limit tương đương giúp tránh gán nhầm lợi ích do candidate được cấp nhiều bộ nhớ hơn. Một số collector có yêu cầu hoặc trade-off memory khác nhau; nếu candidate cần heap khác, hãy ghi đó là một phần của cấu hình thử nghiệm và đánh giá tổng memory footprint.

Không đổi đồng thời collector, heap size, thread pool, connection pool và workload. Nếu nhiều yếu tố thay đổi cùng lúc, không thể biết yếu tố nào tạo ra kết quả.

### 5.1. Ghi nhận cấu hình đầy đủ

Mỗi lần chạy nên lưu:

- Commit hoặc version artifact.
- JDK vendor/version và JVM flags.
- Tên collector và cấu hình heap.
- Container CPU/memory request, limit hoặc quota.
- Phiên bản image, node và hệ điều hành.
- Dataset, workload script, arrival rate và concurrency.
- Thời gian warm-up, measurement và soak.
- Phiên bản dependency và trạng thái cache.

Flags GC có thể thay đổi theo JDK hoặc vendor. Không sao chép flag từ một bài viết cũ nếu chưa xác minh nó còn được hỗ trợ trong runtime đang dùng.

## 6. Thiết lập baseline trước khi thay đổi

Baseline là kết quả đo của cấu hình hiện tại trong điều kiện đã xác định. Không dùng một lần chạy đơn lẻ làm baseline nếu hệ thống có biến động lớn.

Quy trình baseline:

1. Khởi động một process JVM mới với cấu hình hiện tại.
2. Chờ ứng dụng sẵn sàng và hoàn tất warm-up theo tiêu chí đã định.
3. Chạy workload đại diện ở tải mục tiêu.
4. Đo throughput, latency percentile, error rate, CPU, memory và GC.
5. Chạy thêm burst hoặc soak nếu chúng nằm trong mục tiêu kiểm chứng.
6. Lặp lại qua nhiều process/fork độc lập.
7. Ghi phân bố kết quả và độ biến động giữa các lần chạy.

Tách riêng cold-start, warm-up và steady-state. Nếu startup time là một SLO, đo nó như một bài kiểm tra riêng; không trộn thời gian khởi động với steady-state throughput.

Baseline phải đạt được trạng thái ổn định tương đương giữa các lần chạy. Nếu cache, JIT compilation hoặc background task còn biến động mạnh, hãy tìm nguyên nhân trước khi dùng số liệu làm mốc.

## 7. Thiết kế thử nghiệm thay đổi GC

Mỗi thử nghiệm nên trả lời một câu hỏi rõ ràng. Ví dụ: “Với cùng workload và memory limit, candidate có giảm p99 latency trong khi CPU và RSS vẫn nằm trong guardrail không?”

Một trình tự thử nghiệm có thể gồm:

1. **Baseline:** cấu hình đang chạy.
2. **Candidate A:** thay đổi collector, giữ các yếu tố khác cố định.
3. **Candidate B:** nếu cần, thay đổi một tham số heap hoặc GC có chủ đích.
4. **Repeat:** chạy lại các cấu hình theo thứ tự khác nhau nếu có thể để giảm ảnh hưởng của thời gian, node và dependency.
5. **So sánh:** đánh giá metric chính và tất cả guardrail.

Không cần thử tất cả collector có trong tài liệu JVM. Chỉ chọn những candidate phù hợp với mục tiêu latency/throughput, phiên bản JDK và ngân sách CPU/memory của hệ thống.

### 7.1. Thay collector

Khi so sánh collector, giữ nguyên workload, JDK, heap budget, CPU quota và container limit nếu có thể. Ghi lại các tham số mặc định hoặc tham số bắt buộc của mỗi collector. Một collector có thể có concurrent work và memory overhead khác; các khác biệt này là một phần của kết quả cần đo.

### 7.2. Thay heap size

Nếu nghi ngờ heap quá nhỏ hoặc quá lớn, thử thay heap size trong một thí nghiệm riêng. Heap lớn hơn có thể giảm tần suất collection nhưng cũng làm tăng memory commitment hoặc thay đổi thời gian/chi phí collection. Heap nhỏ hơn có thể giảm footprint nhưng tăng allocation pressure và GC frequency.

Không kết luận rằng heap lớn hơn tốt hơn chỉ vì số lần GC giảm. Cần kiểm tra pause, throughput, CPU, RSS và memory headroom.

### 7.3. Thay mục tiêu pause hoặc tham số collector

Các tham số như pause-time goal thường là mục tiêu điều khiển/heuristic, không phải cam kết mọi pause đều nhỏ hơn giá trị đặt. Tăng áp lực để đạt pause ngắn có thể làm collector dùng nhiều CPU hoặc thay đổi throughput. Chỉ thay một nhóm tham số khi đã hiểu mục đích và semantics theo phiên bản JDK.

## 8. Các pha tải cần kiểm chứng

Một phép thử đầy đủ thường không chỉ có một pha steady-state.

| Pha | Mục tiêu | Điều cần quan sát |
|---|---|---|
| Smoke | Xác nhận ứng dụng khởi động và xử lý request | Lỗi cấu hình, startup, readiness |
| Warm-up | Làm nóng JIT, cache và pool | Compilation, allocation, GC và xu hướng latency |
| Ramp-up | Tăng tải theo bậc | Điểm bắt đầu bão hòa, queue và throughput |
| Steady-state | Giữ tải mục tiêu đủ lâu | Throughput, latency, GC CPU, live set |
| Burst | Tăng tải ngắn hạn | Allocation burst, pause, queue growth và recovery |
| Stress | Vượt tải mục tiêu có kiểm soát | Rejection, timeout, OOM risk và hành vi suy giảm |
| Soak | Giữ tải dài hạn | Heap trend, leak, native memory và GC cycle |
| Recovery | Giảm tải sau burst/stress | Queue drain, heap/live set và latency phục hồi |

Không phải môi trường nào cũng cần chạy stress đến mức OOM. Mục tiêu là hiểu giới hạn và hành vi từ chối trong phạm vi kiểm soát, không làm hỏng dependency dùng chung hoặc môi trường khác.

## 9. Đo các chỉ số ứng dụng và GC cùng nhau

### 9.1. Chỉ số ứng dụng

- Throughput thành công: số request hoặc tác vụ hoàn tất thành công mỗi giây.
- Response time: p50, p95, p99 và nếu cần p99.9.
- Error rate: lỗi ứng dụng, timeout, rejection và retry.
- Queue depth và tuổi công việc lâu nhất.
- Số request in-flight và concurrency thực tế.

Đo request hoàn tất, không chỉ request được gửi vào. Nếu hệ thống trả nhiều lỗi hoặc retry, throughput gửi vào có thể tăng trong khi throughput nghiệp vụ hữu ích giảm.

### 9.2. Chỉ số GC và heap

- GC count, loại collection, cause và duration.
- STW pause distribution, pause max và tổng pause time.
- Concurrent cycle duration và CPU tiêu thụ cho GC nếu có thể tách.
- Heap used, committed, max và occupancy.
- Live-set estimate sau collection.
- Allocation rate và allocation theo class/site.
- Promotion, evacuation failure hoặc allocation stall tùy collector.

Số lần GC cao không tự động là xấu. Cần xem mỗi chu kỳ thu hồi bao nhiêu, pause bao lâu và throughput/latency có bị ảnh hưởng không.

### 9.3. CPU và container

- Process/container CPU usage.
- CPU time của application thread và GC/compiler thread nếu công cụ hỗ trợ.
- CPU throttling và thời gian bị throttle.
- RSS/working set, memory limit và OOM events.
- Direct buffer, native memory, thread count và các pool liên quan.

Concurrent GC có thể giảm pause nhưng tiêu thụ CPU song song với application. Trong container quota thấp, điều này có thể làm application thread bị tranh chấp hoặc bị throttling.

### 9.4. Bảng metric và cách diễn giải

| Metric | Ý nghĩa | Không nên kết luận chỉ từ metric này |
|---|---|---|
| GC pause p99 | Đuôi phân bố thời gian pause của GC event | Không bằng p99 response time của request |
| Total GC time | Thời gian GC tiêu thụ trong khoảng đo | Không tự cho biết request nào bị ảnh hưởng |
| Heap after GC | Ước lượng mức object còn sống | Không đại diện toàn bộ RSS/native memory |
| Allocation rate | Tốc độ tạo object | Không chứng minh memory leak |
| Process CPU | CPU tổng của tiến trình | Không tách riêng application và GC nếu không có profiling |
| RSS/container memory | Bộ nhớ resident/working set theo môi trường | Không thay thế heap used/committed |
| Throughput | Số công việc hoàn tất | Cần đọc cùng error rate và latency |
| p99 latency | Tail latency của request | Cần liên hệ với GC pause, dependency và queue |

## 10. Tính các chỉ số so sánh

### 10.1. Tỷ lệ thay đổi

Với metric có giá trị baseline \(B\) và candidate \(C\):

\[
\text{Change (\%)} = \frac{C-B}{B}\times 100
\]

Với metric càng thấp càng tốt như p99 latency hoặc CPU time/op, số âm là giảm. Với throughput, số dương thường là tăng. Luôn ghi rõ chiều tốt/xấu của từng metric.

### 10.2. Tỷ lệ thời gian pause

Có thể ước lượng phần thời gian đo bị dừng bởi các GC pause bằng:

\[
\text{Pause ratio} = \frac{\text{Total STW pause time}}{\text{Elapsed measurement time}}\times 100\%
\]

Đây là tỷ lệ tổng thời gian pause theo log, không thay thế phân bố pause hoặc request latency. Một số pause ngắn nhưng trùng với request quan trọng vẫn có thể ảnh hưởng p99.

### 10.3. CPU cost trên mỗi request

Nếu có CPU time của tiến trình trong khoảng đo và số request hoàn tất thành công:

\[
\text{CPU seconds/request} =
\frac{\Delta \text{Process CPU time}}{\text{Successful completed requests}}
\]

Chỉ số này phản ánh CPU tổng của tiến trình, có thể bao gồm GC, JIT và background task. Nếu muốn tách GC CPU, cần công cụ cung cấp số đo riêng theo thread hoặc event; không lấy tổng thời gian GC pause để thay cho GC CPU time.

### 10.4. Headroom bộ nhớ

\[
\text{Memory headroom} =
\text{Container memory limit} - \text{Observed peak memory}
\]

Đo peak trong burst và soak, không chỉ lấy giá trị trung bình. Headroom phải đủ cho biến động, native allocation, thread stack và hoạt động runtime ngoài heap.

## 11. Lặp lại và xử lý nhiễu đo

GC và hiệu năng JVM có thể biến động theo JIT profile, cache, CPU frequency, background task, node contention và trạng thái dependency. Một lần chạy tốt chưa đủ chứng minh candidate tốt hơn.

Các nguyên tắc giảm nhiễu:

- Dùng process JVM mới cho từng lần chạy để tránh profile và heap state của lần trước ảnh hưởng lần sau.
- Chạy nhiều lần độc lập; số lần phụ thuộc mức biến động và chi phí thử nghiệm.
- Nếu có thể, đảo thứ tự baseline/candidate giữa các lượt để giảm ảnh hưởng theo thời gian.
- Dùng cùng thời lượng warm-up và measurement, cùng workload và dataset.
- Ghi lại CPU throttling, node contention và tình trạng load generator.
- Báo cáo median, percentile hoặc khoảng biến động giữa các lần chạy, không chỉ một giá trị trung bình.
- Không loại bỏ outlier nếu chưa xác định nguyên nhân và quy tắc loại bỏ trước khi phân tích.

Nếu hai cấu hình có kết quả chênh lệch nhỏ hơn độ biến động giữa các lần chạy, chưa có bằng chứng đủ mạnh để chọn cấu hình mới. Có thể cần thêm lượt chạy hoặc tăng độ dài measurement.

## 12. Ví dụ: latency giảm nhưng CPU và memory tăng

Giả sử một dịch vụ có SLO p99 response time dưới 150 ms, throughput mục tiêu ít nhất 4.900 request/giây, CPU dưới 85% và RSS dưới 3,6 GiB. Hai cấu hình được đo với cùng workload và container limit.

| Chỉ số | Baseline: G1 | Candidate: ZGC |
|---|---:|---:|
| Throughput thành công | 5.000 req/s | 4.950 req/s |
| p99 response time | 180 ms | 125 ms |
| p99 STW pause | 42 ms | 1,8 ms |
| Process CPU | 72% | 79% |
| Peak RSS | 3,1 GiB | 3,4 GiB |
| Error rate | 0,08% | 0,09% |

Tỷ lệ thay đổi của p99 response time:

\[
\frac{125-180}{180}\times100 \approx -30,6\%
\]

Throughput giảm khoảng 1%, CPU tăng 7 điểm phần trăm và peak RSS tăng 0,3 GiB. Candidate cải thiện p99 và vẫn nằm trong các guardrail giả định, nhưng memory headroom còn khoảng 0,2 GiB so với ngưỡng RSS 3,6 GiB đã đặt.

Không nên kết luận chỉ từ bảng này. Cần kiểm tra thêm:

- Kết quả có lặp lại qua nhiều JVM process không?
- Candidate có giữ được p99 khi soak và burst không?
- RSS/native memory có tiếp tục tăng theo thời gian không?
- CPU throttling có tăng trong giờ cao điểm không?
- Error, retry và queue có thay đổi đáng kể không?
- Các request quan trọng có cùng mức cải thiện không?

Nếu candidate chỉ tốt ở steady-state nhưng mất headroom trong burst, cấu hình chưa đáp ứng yêu cầu vận hành. Có thể cần điều chỉnh heap budget, concurrency hoặc giới hạn tải, rồi kiểm chứng lại như một candidate mới.

## 13. Diễn giải kết quả theo tình huống

| Quan sát | Giả thuyết cần kiểm tra | Hướng tiếp theo |
|---|---|---|
| Pause giảm, p99 không đổi | Request chậm do dependency, queue hoặc lock | Dùng trace và thread profiling để tìm phần chờ |
| Pause giảm, CPU tăng mạnh | Concurrent GC dùng thêm CPU hoặc quota quá chặt | Xem GC thread CPU và throttling; kiểm tra headroom CPU |
| Throughput tăng nhưng p99 xấu đi | Hệ thống gần bão hòa hoặc tail request bị kéo dài | Giảm tải mục tiêu, xem queue và service time |
| GC count giảm nhưng heap peak tăng | Chu kỳ ít hơn nhưng mỗi chu kỳ để heap occupancy cao hơn | Kiểm tra live set, allocation stall và RSS |
| Heap after GC tăng qua soak | Object retention, cache/queue growth hoặc tải tăng | Heap histogram, dump, dominator tree và path to GC roots |
| RSS tăng nhưng heap ổn định | Native/direct memory, thread stack hoặc mapping tăng | NMT, direct buffer metrics và container memory |
| Candidate tốt trong test ngắn nhưng xấu ở soak | Leak, cache growth, fragmentation hoặc thermal/CPU contention | Kéo dài thử nghiệm và so sánh xu hướng theo thời gian |
| Throughput giảm cùng throttling tăng | CPU quota không đủ cho application cộng GC | Đo CPU demand, giảm contention hoặc đánh giá quota |

Bảng này đưa ra giả thuyết để kiểm tra, không phải kết luận tự động. Một triệu chứng có thể có nhiều nguyên nhân cùng lúc.

## 14. Kiểm chứng trong production bằng canary

Sau khi candidate đạt yêu cầu trong môi trường thử nghiệm, triển khai canary trên một phần nhỏ lưu lượng hoặc một nhóm instance có thể quan sát và rollback.

Quy trình canary:

1. Chọn nhóm instance có tải và dependency tương đương nhóm baseline.
2. Triển khai candidate với cấu hình được ghi nhận và có khả năng rollback nhanh.
3. So sánh cùng khoảng thời gian và cùng loại workload.
4. Theo dõi p95/p99, throughput thành công, error rate, GC pause, CPU, throttling, RSS và OOM.
5. Mở rộng tỷ lệ lưu lượng từng bước khi guardrail vẫn đạt.
6. Rollback nếu metric chính hoặc guardrail vượt ngưỡng đã định.

Không so sánh một canary chạy giờ thấp điểm với baseline chạy giờ cao điểm rồi quy chênh lệch cho GC. Nếu không thể phân phối tải đồng đều, cần chuẩn hóa theo loại request, arrival rate và trạng thái dependency.

### 14.1. Điều kiện rollback

Định nghĩa trước các điều kiện như:

- p99 hoặc error rate vượt SLO trong một khoảng thời gian xác định.
- Throughput thành công giảm dưới ngưỡng.
- CPU throttling tăng vượt ngân sách.
- RSS tiến gần memory limit hoặc xuất hiện OOM event.
- Queue không drain sau burst hoặc recovery quá lâu.
- GC pause hoặc allocation stall tăng bất thường.

Rollback cần đưa instance về cấu hình đã biết là ổn định. Ghi nhận thời điểm, phiên bản và metric trước/sau để phục vụ phân tích.

## 15. Mẫu báo cáo thử nghiệm

Một báo cáo có thể dùng cấu trúc sau:

| Mục | Nội dung cần ghi |
|---|---|
| Mục tiêu | Vấn đề và giả thuyết cần kiểm chứng |
| Candidate | Collector, heap size và flags đã thay đổi |
| Runtime | JDK vendor/version, artifact và container image |
| Môi trường | CPU/memory limit, node, dependency và load generator |
| Workload | Request mix, dataset, arrival rate, concurrency và payload |
| Quy trình | Warm-up, ramp-up, steady-state, burst, soak và số lần lặp |
| Kết quả ứng dụng | Throughput, p50/p95/p99, errors, retries và queue |
| Kết quả GC | Pause distribution, total pause, cycle duration, allocation và live set |
| Tài nguyên | CPU, throttling, RSS, native memory và headroom |
| Kết luận | Đạt/không đạt tiêu chí, trade-off và giới hạn còn lại |
| Quyết định | Giữ baseline, thử candidate khác, canary hay rollback |

Báo cáo phải lưu cả cấu hình và workload script để người khác có thể tái tạo kết quả. Không chỉ lưu ảnh dashboard hoặc một con số p99 cuối cùng.

## 16. Những sai lầm thường gặp

- Chỉ chạy benchmark nhỏ hoặc synthetic workload không đại diện.
- Thay nhiều JVM flags và tham số ứng dụng cùng lúc.
- So sánh các lần chạy với JDK, quota CPU, dataset hoặc dependency khác nhau.
- Đo ngay sau startup mà không tách warm-up/JIT.
- Chỉ xem GC pause mà bỏ qua request latency và throughput.
- Chỉ xem heap mà bỏ qua RSS, direct/native memory và container limit.
- Dùng closed workload để mô phỏng nguồn tải open mà không nhận ra tốc độ gửi tự giảm khi hệ thống chậm.
- Dùng một lần chạy hoặc một giá trị trung bình để kết luận.
- Bỏ qua CPU throttling và tình trạng load generator.
- Chọn candidate có latency tốt hơn dù error rate hoặc memory headroom không đạt.
- Không kiểm chứng burst, soak và recovery.
- Không có guardrail và rollback plan trước canary.

## 17. Checklist trước khi chấp nhận cấu hình GC

- [ ] Giả thuyết và metric chính được xác định trước.
- [ ] Workload, dataset, request mix và concurrency đại diện cho production.
- [ ] Mô hình open/closed phù hợp với nguồn tải.
- [ ] JDK, artifact, CPU quota, memory limit và dependency được giữ nhất quán.
- [ ] Warm-up tách biệt với measurement.
- [ ] Có baseline và nhiều lần chạy độc lập.
- [ ] Đo throughput thành công, latency percentile, errors và queue.
- [ ] Đo GC pause, cycle, allocation rate, live set và GC CPU nếu có.
- [ ] Đo process/container CPU, throttling, RSS và native memory.
- [ ] Candidate đáp ứng SLO và mọi guardrail trong steady-state, burst và soak.
- [ ] Kết quả lặp lại được và có độ biến động được báo cáo.
- [ ] Canary có điều kiện rollback rõ ràng.

## 18. Nguyên tắc áp dụng

- Thay đổi cấu hình GC là một giả thuyết cần được kiểm chứng bằng tải đại diện.
- Giữ môi trường, workload và ngân sách tài nguyên nhất quán để kết quả có thể so sánh.
- Đánh giá GC cùng throughput, latency, CPU, memory và error rate.
- Tách cold-start, warm-up, steady-state, burst, soak và recovery.
- Dùng nhiều lần chạy độc lập và báo cáo độ biến động.
- Chọn cấu hình theo SLO và guardrail tổng thể, không tối ưu một metric riêng lẻ.
- Canary và rollback là một phần của quá trình kiểm chứng trước khi mở rộng triển khai.

Một cấu hình GC chỉ đáng chọn khi nó cải thiện mục tiêu dịch vụ trong workload đại diện, vẫn nằm trong ngân sách CPU và memory, và cho kết quả lặp lại được. Thử nghiệm có kiểm soát giúp phân biệt cải thiện thực sự với nhiễu đo, đồng thời cho thấy những trade-off mà hệ thống sẽ phải chịu khi chạy production.
