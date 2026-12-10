# Tăng cạnh tranh tài nguyên mà vẫn giữ workload đại diện

*Chương: Đồng thời và tranh chấp*

Kiểm thử độ tin cậy cần xác định hệ thống phản ứng thế nào khi nhiều thao tác cùng tranh chấp CPU, memory, connection pool, database lock, thread pool, queue và network. Tăng số request đơn thuần chưa đủ để tạo một bài test đáng tin cậy. Nếu đồng thời thay đổi concurrency, tỷ lệ đọc/ghi, payload, phân bố tenant và tốc độ request đến, nhóm không thể xác định yếu tố nào gây ra suy giảm. Nếu chỉ lặp một request giống nhau, test có thể bỏ qua các điểm nghẽn chỉ xuất hiện khi nhiều nghiệp vụ cùng chạy.

Mục tiêu của bài học là tăng mức cạnh tranh tài nguyên có kiểm soát trong khi giữ workload đại diện cho hành vi thực tế. Nhóm giữ ổn định các đặc điểm nghiệp vụ quan trọng, thay đổi có chủ đích concurrency ở từng bước, đo throughput, latency và saturation, rồi đối chiếu với SLI/SLO. Kết quả cần chỉ ra hệ thống chịu được mức đồng thời nào, tài nguyên nào trở thành bottleneck, nhóm request nào bị ảnh hưởng và dữ liệu có còn chính xác hay không.

Kỹ năng này thuộc VALIDATION_TESTING_TYPE_RELIABILITY_TEST: đánh giá khả năng duy trì dịch vụ khi workload hoặc phụ thuộc tăng tải, phát hiện tranh chấp trước khi nó gây vi phạm SLO, lỗi dữ liệu hoặc suy giảm dây chuyền.

## 1. Phân biệt concurrency, arrival rate và throughput

Ba khái niệm mô tả các khía cạnh khác nhau:

- **Concurrency** là số thao tác đang hoạt động cùng một thời điểm. Một request có thể đang xử lý hoặc chờ CPU, database, lock, network hay dependency.
- **Arrival rate** là tốc độ workload mới đi vào hệ thống, thường tính bằng request hoặc operation mỗi giây.
- **Throughput** là tốc độ hệ thống hoàn tất công việc, thường tính bằng operation/second hoặc transaction/second.

Tăng concurrency không đồng nghĩa với tăng arrival rate theo cùng tỷ lệ. Nếu request mất nhiều thời gian hơn vì chờ lock, số request đang hoạt động có thể tăng dù tốc độ request mới không đổi. Throughput có thể tăng khi concurrency tăng ở vùng tải thấp, đạt plateau khi tài nguyên bão hòa, rồi giảm khi contention và retry overhead quá lớn.

Định luật Little mô tả hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó L là số công việc trung bình đang ở trong hệ thống, λ là arrival rate hoặc throughput trung bình và W là thời gian trung bình một công việc ở trong hệ thống. Ví dụ, nếu hệ thống hoàn tất 100 operation/giây và thời gian lưu lại trung bình là 0,2 giây, số operation trung bình đang hoạt động xấp xỉ 20. Nếu latency tăng lên 1 giây mà throughput vẫn 100 operation/giây, concurrency trung bình tăng lên khoảng 100. Đây có thể là dấu hiệu request đang chờ tài nguyên.

Không dùng một con số concurrency duy nhất làm đại diện cho tải. Cần ghi đồng thời arrival rate, in-flight work, throughput, queue depth và latency.

## 2. Xác định workload đại diện trước khi tăng cạnh tranh

Workload đại diện mô tả cách hệ thống được sử dụng trong thực tế. Nó không cần tái tạo mọi request, nhưng phải giữ những đặc điểm có ảnh hưởng đến tài nguyên, thứ tự xử lý và kết quả nghiệp vụ.

### 2.1. Lập workload profile

Một profile nên mô tả tối thiểu:

| Đặc điểm | Nội dung cần xác định | Ví dụ |
|---|---|---|
| Loại operation | Các luồng nghiệp vụ chính | Đọc trạng thái, tạo giao dịch, cập nhật hồ sơ |
| Tỷ lệ operation | Phân bố giữa các loại request | 70% đọc, 20% ghi, 10% báo cáo |
| Arrival pattern | Tốc độ và hình dạng tải | Đều, burst, theo giờ hoặc theo sự kiện |
| Payload size | Kích thước request/response | Nhỏ, trung bình, lớn |
| Data cardinality | Số bản ghi và độ đa dạng | Tài khoản mới và tài khoản hoạt động lâu |
| Data skew | Mức tập trung vào một số khóa | Một số tenant hoặc sản phẩm có nhiều traffic |
| Session behavior | Chuỗi hành động người dùng | Đọc danh sách, mở chi tiết, cập nhật |
| Think time | Khoảng nghỉ giữa hành động | Chờ xem kết quả trước request tiếp theo |
| Background work | Công việc chạy đồng thời | Consumer, scheduler, cleanup, reconciliation |
| Dependency mix | Dịch vụ được gọi | Database, cache, identity, payment, object store |
| Failure behavior | Phản ứng khi lỗi | Retry, fallback, queue, circuit breaker |

Các tỷ lệ trong ví dụ chỉ minh họa. Dùng log đã ẩn danh, telemetry, product analytics hoặc yêu cầu nghiệp vụ được phê duyệt để xây profile. Không suy ra workload chỉ từ một endpoint phổ biến.

### 2.2. Giữ phân bố, không chỉ giữ tổng request

Hai bài test cùng gửi 10.000 request có thể tạo áp lực hoàn toàn khác nhau. Request đọc khóa phân tán đều có thể chủ yếu gây áp lực CPU và cache. Request cập nhật cùng một tài khoản có thể gây lock contention và serialization. Payload lớn làm tăng network, memory và garbage collection. Request gọi chung một dependency có thể làm cạn connection pool hoặc quota. Request chia đều nhiều tenant có thể không bộc lộ hotspot của tenant lớn.

Vì vậy, profile cần giữ tỷ lệ request, phân bố key, kích thước dữ liệu và quan hệ phụ thuộc. Tổng request chỉ là một phần của mô hình.

### 2.3. Giữ tương quan giữa các bước nghiệp vụ

Nhiều hệ thống không nhận request độc lập. Một hành trình có thể gồm đăng nhập, đọc danh sách, mở chi tiết, cập nhật và truy vấn trạng thái. Nếu test chỉ gọi bước cập nhật mà không có bước đọc trước đó, cache hit ratio, session state và lock pattern sẽ khác.

Mô hình hóa chuỗi quan trọng thành user journey hoặc transaction group. Giữ correlation ID và quan hệ dữ liệu để các bước trong cùng hành trình tác động đến cùng entity khi phù hợp.

### 2.4. Dữ liệu có độ đa dạng và độ lệch hợp lý

Tạo dữ liệu test với nhiều tenant có quy mô khác nhau, bản ghi mới và cũ, partition hoặc shard có phân bố thực tế, khóa nóng và khóa ít được truy cập, payload nhỏ/lớn theo tỷ lệ đã đo, cùng quan hệ giữa entity để truy vấn join và cập nhật cạnh tranh giống thực tế.

Nếu mọi request dùng một ID duy nhất, test có thể phóng đại lock contention. Nếu mọi request dùng ID hoàn toàn ngẫu nhiên, test có thể loại bỏ hotspot vốn tồn tại trong production. Chọn phân bố có chủ đích và ghi rõ trong manifest.

## 3. Chọn mô hình tải phù hợp

### 3.1. Closed workload model

Trong mô hình closed, một số lượng virtual user cố định gửi request, chờ response, nghỉ theo think time rồi gửi request tiếp theo. Khi hệ thống chậm, các user này tự giảm tốc độ gửi request mới.

Mô hình phù hợp khi người dùng thực tế chờ kết quả trước khi tiếp tục, ví dụ một quy trình giao diện có các bước tuần tự. Nhưng nó có thể che giấu suy giảm: khi latency tăng, generator tự gửi ít request hơn, làm arrival rate giảm đúng lúc hệ thống đang chậm.

### 3.2. Open workload model

Trong mô hình open, request đến theo lịch arrival rate độc lập với thời gian phản hồi. Nếu hệ thống chậm, số request đang chờ có thể tăng. Mô hình phù hợp với event ingestion, webhook, message consumer, scheduled job hoặc API nhận traffic từ nhiều client độc lập.

Cần giới hạn queue và thời gian chạy để tránh tạo tải không kiểm soát. Khi arrival rate vượt khả năng phục vụ, quan sát queue growth, rejection, timeout và backpressure.

| Hành vi thực tế | Mô hình phù hợp | Điều cần giữ |
|---|---|---|
| Người dùng chờ response rồi thao tác tiếp | Closed | Số user, think time, journey |
| Event đến theo tốc độ bên ngoài | Open | Arrival rate, burst, payload distribution |
| Consumer xử lý queue liên tục | Arrival-driven | Message rate, batch size, redelivery |
| Batch job có số worker cố định | Concurrency-controlled | Worker count, batch size, schedule |
| Hệ thống hỗn hợp | Kết hợp nhiều profile | Từng nguồn tải và tỷ lệ đóng góp |

Một hệ thống có thể cần nhiều mô hình cùng lúc. Ví dụ API user traffic là closed workload, webhook là open workload và background consumer có worker concurrency cố định. Tách profile để hiểu đóng góp từng nguồn rồi mới chạy hỗn hợp.

### 3.3. Tránh coordinated omission

Coordinated omission xảy ra khi load generator chỉ đo latency của request mà nó thực sự gửi được. Nếu hệ thống chậm, generator cũng chậm gửi theo, nên các khoảng thời gian đáng lẽ có request nhưng không được phát sinh bị bỏ khỏi thống kê. Kết quả có thể làm latency tail trông tốt hơn thực tế.

Với open workload, ghi scheduled arrival time và actual send time. Đo queueing delay trước khi request đến service, service response time và end-to-end latency từ thời điểm request đáng lẽ phải được phát đến khi hoàn tất. Dùng công cụ có khả năng hiệu chỉnh coordinated omission hoặc tự ghi nhận missed/late arrivals. Báo cáo rõ cách tính latency.

## 4. Tăng mức cạnh tranh theo từng bước

Mục tiêu là tìm quan hệ giữa concurrency và kết quả hệ thống mà vẫn giữ workload profile không đổi.

### 4.1. Baseline

Chạy workload ở mức thấp để xác minh operation đúng chức năng, dữ liệu test và dependency hoạt động, request mix khớp profile, load generator còn dư capacity, latency/throughput/resource metrics thu thập được và không có lỗi cấu hình hoặc dữ liệu khiến kết quả sai.

Baseline là mốc đối chiếu cho các mức concurrency tiếp theo.

### 4.2. Ramp-up có kiểm soát

Tăng concurrency theo các nấc định trước, ví dụ 10, 20, 40, 60, 80 và 100 worker. Các nấc chỉ là ví dụ; chọn bước đủ nhỏ để xác định điểm bắt đầu suy giảm.

Tại mỗi nấc:
1. Giữ nguyên operation mix và data distribution.
2. Chờ hệ thống ổn định sau khi tăng tải.
3. Đo trong cửa sổ đủ dài.
4. Ghi arrival rate, in-flight work, throughput, latency và saturation.
5. Kiểm tra error rate và business invariant.
6. Chỉ chuyển nấc khi điều kiện ổn định được đáp ứng.

Nếu cần thay đổi arrival rate, payload mix hoặc data skew, thực hiện trong experiment riêng hoặc ghi thành biến độc lập có chủ đích.

### 4.3. Step-load

Step-load giữ một mức tải cố định trong một khoảng thời gian rồi tăng lên mức kế tiếp. Cách này giúp so sánh throughput và latency ở từng mức cạnh tranh.

Quan sát throughput có tăng tương ứng với concurrency không, latency p95/p99 bắt đầu tăng ở nấc nào, queue depth có tiếp tục tăng dù arrival rate giữ nguyên không, pool/CPU/memory/lock wait chạm ngưỡng nào và khi giảm tải hệ thống có phục hồi nhanh không.

### 4.4. Burst và spike

Burst kiểm tra khả năng hấp thụ một đợt tải tăng nhanh. Giữ nguyên mix, data skew và payload distribution; thay đổi tốc độ arrival trong khoảng ngắn.

Đo thời gian nhận và xếp hàng request, tăng worker hoạt động, chạm giới hạn pool hoặc queue, trở về latency bình thường và drain queue còn tồn đọng. Burst test cần giới hạn và stop condition để không làm mất khả năng thu thập bằng chứng.

### 4.5. Soak ở mức cạnh tranh ổn định

Sau khi xác định mức tải mục tiêu, chạy dài hơn để phát hiện connection leak, memory growth, garbage collection kéo dài, lock hoặc transaction bị giữ lâu, queue backlog tích lũy, cache eviction, retry tăng dần và background job tranh chấp với traffic chính.

Mức concurrency không cần cực đại; nó phải đại diện cho mức tải dự kiến và headroom cần xác nhận.

## 5. Các loại tài nguyên dễ xảy ra contention

### 5.1. CPU và scheduler

Nhiều worker runnable có thể tranh CPU. Khi CPU gần bão hòa, context switching, run queue và thời gian chờ tăng. Theo dõi CPU utilization theo process/container và host, CPU throttling, run queue, context switches và CPU time theo operation nếu có.

CPU cao không tự chứng minh CPU là nguyên nhân gốc. Một thread có thể tiêu tốn CPU do retry loop, serialization, compression hoặc logging. So sánh profile theo operation và mức tải.

### 5.2. Memory và garbage collection

Concurrency cao làm tăng số request state, buffer, object và response đang sống. Memory pressure có thể dẫn đến GC thường xuyên, pause dài, paging hoặc OOM.

Theo dõi heap/working set và memory limit, allocation rate, GC frequency và pause duration, object retention, buffer/cache size và OOM/restart count. Giữ payload size distribution ổn định khi tăng concurrency để phân biệt tác động của số request đồng thời với kích thước dữ liệu.

### 5.3. Thread pool và task executor

Nếu số task vượt số thread hoặc queue capacity, thời gian chờ executor tăng. Thread pool quá lớn cũng có thể làm tăng context switching và số connection downstream.

Ghi configured pool size, active thread, queued task, rejected task, task wait time và task execution time. Không tăng thread pool chỉ để làm biến mất queue mà chưa xác định giới hạn CPU và downstream.

### 5.4. Database connection pool

Mỗi request có thể cần một hoặc nhiều connection. Khi pool cạn, request chờ lấy connection dù database CPU chưa cao. Theo dõi active/idle connection, pending borrower, acquisition wait, timeout, connection lifetime và số connection thực tế ở database.

Nếu tăng worker count nhưng giữ pool size cố định, pool contention có thể là chủ đích của experiment. Ghi rõ điều này. Nếu thay pool size cùng lúc, không thể quy kết thay đổi latency chỉ do concurrency.

### 5.5. Lock, latch và transaction

Các request cập nhật cùng row, index page, aggregate hoặc tài nguyên dùng chung có thể serialize. Đo lock wait, deadlock, transaction duration, row conflict, optimistic retry và serialization failure.

Phân biệt lock contention, hot key, long transaction, lock convoy và deadlock. Ghi lock owner, wait duration, resource/key class và query/operation type theo cách không làm lộ dữ liệu nhạy cảm.

### 5.6. Cache và distributed coordination

Cache có thể giảm database load nhưng cũng có hotspot khi nhiều request cùng đọc/ghi một key. Cache miss đồng loạt có thể tạo stampede. Distributed lock hoặc lease có thể trở thành điểm serialize.

Theo dõi hit/miss, eviction, key concentration, refresh concurrency, lock wait và lease expiry. Kiểm tra behavior khi cache cold, warm hoặc mất một phần node.

### 5.7. Network và dependency pool

Connection limit, socket exhaustion, DNS, TLS handshake, bandwidth và downstream rate limit đều có thể giới hạn throughput. Theo dõi connection reuse, pending request, timeout, retransmission, dependency latency và quota rejection.

Không kết luận service nội bộ bị chậm nếu phần lớn thời gian request đang chờ dependency. Tách queueing time, local processing time và downstream wait.

## 6. Giữ workload đại diện trong khi thay đổi concurrency

Một experiment hợp lệ cần phân biệt biến được điều khiển và biến được quan sát.

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Biến điều khiển | Concurrency level | Tăng theo lịch đã định |
| Workload invariant | Operation mix, payload mix, data skew | Giữ ổn định giữa các nấc |
| Môi trường | Build, config, replica count, DB tier | Giữ nguyên hoặc ghi rõ thay đổi |
| Quan sát | Throughput, latency, queue, saturation | Thu thập cùng cửa sổ |
| Correctness | Duplicate, missing update, invariant violation | Kiểm tra sau mỗi nấc |
| Nhiễu | Background job, deploy, noisy neighbor | Ghi nhận và đánh dấu run không hợp lệ |

### 6.1. Giữ nguyên tỷ lệ operation

Nếu workload profile có 70% đọc, 20% ghi và 10% truy vấn báo cáo, giữ tỷ lệ đó ở mọi mức concurrency. Không để generator chuyển thành 100% request đọc khi worker ghi bị chậm, trừ khi đó là hành vi client thực tế cần mô phỏng.

### 6.2. Giữ phân bố key và tenant

Dùng seed hoặc tập dữ liệu cố định để tái tạo data skew. Mỗi run nên lưu seed, phân bố tenant, key hotness và số entity được sử dụng. Nếu test thay đổi random seed, cần đủ run để đánh giá variance và không so sánh một run may mắn với một run bất lợi.

### 6.3. Giữ payload và response size

Payload size ảnh hưởng parsing, allocation, network và storage. Giữ histogram payload size theo profile. Response size và số record trả về cũng cần tương ứng; chỉ giữ request size có thể bỏ sót chi phí serialization chiều trả về.

### 6.4. Giữ session và think time

Nếu người dùng thực tế chờ kết quả rồi mới thao tác, giữ think time hoặc hành vi session. Nếu workload là event-driven, không thêm think time giả. Mô hình phải khớp nguồn phát tải thực tế.

### 6.5. Giữ tải nền

Background consumer, compaction, backup, scheduler, cleanup và reconciliation có thể tranh CPU, disk, network hoặc connection. Quyết định rõ test có chạy chúng hay không. Nếu production thường có các công việc đó, nên có profile riêng hoặc mixed-load run bao gồm chúng.

## 7. Thiết kế dữ liệu và tính đúng đắn dưới contention

Tăng concurrency có thể làm lộ race condition, lost update, duplicate write và thứ tự sự kiện sai. Không chỉ đo performance; phải xác minh business invariant.

Ví dụ:
- Số dư không được âm nếu nghiệp vụ cấm âm.
- Một idempotency key chỉ tạo tối đa một giao dịch.
- Tổng số reservation không vượt capacity.
- Version entity không bị lùi.
- Cập nhật đồng thời không làm mất thay đổi đã commit.
- Event không được áp dụng hai lần nếu consumer contract yêu cầu dedup.
- Quan hệ parent-child và ledger phải nhất quán sau khi workload hoàn tất.

Dùng unique constraint, optimistic version, row lock, atomic update, idempotency key và reconciliation phù hợp. Test phải kiểm tra kết quả ở nguồn dữ liệu chuẩn sau khi queue drain và transaction hoàn tất.

### 7.1. Hot-key scenario

Chạy profile có tỷ lệ request tập trung vào một nhóm key đã xác định, đồng thời giữ tỷ lệ các operation khác. So sánh với profile phân bố đều để xác định mức suy giảm do skew.

Không dùng một key duy nhất nếu production có nhiều hot key. Ghi rõ số key nóng, tỷ lệ traffic tập trung và thời gian giữ lock.

### 7.2. Read/write contention

Chạy đồng thời reader và writer trên cùng entity hoặc tập entity liên quan. Quan sát read latency, write latency, lock wait, version conflict và stale read nếu có replica.

Kiểm tra consistency contract: read-after-write, monotonic read hoặc eventual consistency tùy hệ thống. Không xem mọi stale read là bug nếu contract cho phép eventual consistency; phải đo độ trễ hội tụ và xác minh giới hạn đã công bố.

### 7.3. Transaction size

Transaction dài giữ lock và connection lâu. So sánh transaction nhỏ/lớn chỉ khi đó là biến của experiment. Ghi số row, thời gian transaction, số statement và lock duration. Không trộn thay đổi transaction size với concurrency nếu mục tiêu là xác định riêng tác động của contention.

## 8. Quy trình chạy một experiment

**Bước 1 — Viết giả thuyết.** Ví dụ: “Khi tăng concurrency từ 40 lên 80 trong workload profile chuẩn, throughput tăng nhưng p99 của thao tác cập nhật tăng do lock wait trên nhóm account nóng. Không có duplicate hoặc lost update.” Giả thuyết phải dự đoán metric và resource có thể bị ảnh hưởng.

**Bước 2 — Chốt workload manifest.** Ghi build/commit, cấu hình service, replica count, resource limit, database tier, pool size, index version, operation mix, arrival model, payload/data distribution, random seed, session/think time, background workload, dependency version/quota, concurrency steps, ramp duration, measurement window, SLO và stop condition.

**Bước 3 — Kiểm tra generator.** Đảm bảo load generator có đủ CPU, memory, network và connection. Chạy baseline nhỏ rồi tăng generator capacity riêng để xác nhận nó không phải bottleneck. Nếu generator bão hòa, kết quả service không đáng tin.

**Bước 4 — Warm-up.** Làm nóng service, connection pool, runtime, cache và database buffer theo quy trình nhất quán. Không đưa warm-up vào steady-state measurement nếu mục tiêu là trạng thái ổn định. Nếu cold-start là mục tiêu, thiết kế experiment riêng.

**Bước 5 — Tăng concurrency.** Tăng từng nấc, giữ workload invariant. Mỗi nấc có ramp period, stabilization period, measurement window, cooldown và stop condition.

**Bước 6 — Thu thập evidence.** Thu log, trace, metrics, queue statistics, database statistics, operation result và fault/event timeline. Đồng bộ timestamp giữa các thành phần. Gắn run ID và scenario ID để truy xuất cùng experiment.

**Bước 7 — Đối soát correctness.** Đếm operation đã nhận, hoàn tất, thất bại và pending; kiểm tra duplicate/missing side effect; kiểm tra invariant dữ liệu; đối chiếu retry/redelivery; tìm transaction mở hoặc lock giữ bất thường.

**Bước 8 — Phân tích và kết luận.** Xác định nấc đầu tiên có SLO violation hoặc saturation. Tìm resource wait tương ứng. So sánh baseline và run lặp lại. Nếu evidence không đủ để xác định nguyên nhân, đánh dấu inconclusive thay vì suy đoán.

## 9. Metrics cần theo dõi

### 9.1. Workload và kết quả

| Metric | Vì sao cần |
|---|---|
| Scheduled arrival rate | Nhu cầu tải dự định phát |
| Actual arrival rate | Tốc độ request thực sự gửi |
| In-flight requests | Mức concurrency thực tế |
| Completed throughput/goodput | Công việc hợp lệ hoàn tất |
| Queue depth và queue age | Công việc đang chờ và độ trễ chờ |
| p50/p90/p95/p99 latency | Phân bố response time |
| Timeout/error/rejection rate | Chất lượng phục vụ |
| Retry attempts per operation | Chi phí retry và khuếch đại tải |
| Missed/late arrivals | Generator không theo kịp lịch |

Goodput chỉ tính operation hợp lệ hoàn tất, không tính retry duplicate hoặc response lỗi được trả nhanh.

### 9.2. Resource saturation

Theo dõi CPU utilization/throttling/run queue; memory working set, allocation rate, GC pause và OOM; thread pool active/queued/rejected; database connection active/idle/pending/acquire wait; lock wait, deadlock, transaction duration và serialization retry; cache hit/miss/eviction/hot-key; network throughput/socket/retransmission; disk IOPS/latency/queue depth; dependency latency/quota/timeout/error rate.

### 9.3. Fairness và phân nhóm

Một workload tổng thể có thể đạt SLO trong khi tenant lớn hoặc operation ít phổ biến bị suy giảm. Phân tích theo operation type, tenant/traffic class, payload size class, hot-key versus cold-key, read versus write và interactive versus background.

Dùng label có cardinality được kiểm soát. Định danh chi tiết đưa vào trace/log, không đưa mọi operation ID vào metrics.

### 9.4. Tail latency

Average latency có thể che giấu nhóm request chờ lock rất lâu. Dùng percentile và histogram có đủ độ phân giải ở vùng tail. Báo số mẫu trong mỗi cửa sổ; p99 từ tập mẫu rất nhỏ có độ bất định cao. So sánh cùng cách tính percentile giữa các run và không gộp histogram sai cách.

## 10. Phát hiện load generator trở thành bottleneck

Generator có thể hết CPU, cạn socket, thiếu file handle, bị giới hạn network hoặc không tạo được lịch arrival. Khi đó service có vẻ chịu tải tốt vì thực tế chưa nhận đủ tải.

Dấu hiệu:
- Actual arrival rate thấp hơn scheduled arrival rate.
- CPU hoặc network của generator chạm giới hạn.
- Request generation lag tăng theo thời gian.
- Số worker client active đạt trần.
- Generator có lỗi socket hoặc timeout cục bộ.
- Throughput service không tăng dù chưa thấy saturation ở service.
- Latency đo từ service và latency end-to-end khác biệt bất thường.

Biện pháp:
1. Theo dõi generator như một thành phần của test system.
2. Dùng nhiều generator khi cần và phân phối tải có kiểm soát.
3. Đo scheduled/actual arrival và generation lag.
4. Tách metric phía client, network và service.
5. Chạy thử workload nhỏ hơn để xác định giới hạn generator.
6. Đánh dấu run không hợp lệ nếu generator không đáp ứng lịch.

Không cộng throughput từ nhiều generator nếu có overlap request hoặc retry duplicate. Mỗi request cần run ID và attempt ID để deduplicate khi tổng hợp.

## 11. Kiểm soát biến gây nhiễu

| Yếu tố | Cách kiểm soát |
|---|---|
| Deploy hoặc config change | Pin build/config trong toàn bộ run |
| Database maintenance/backup | Ghi lịch và trạng thái; tách profile có/không có maintenance |
| Cache cold/warm | Chuẩn hóa warm-up hoặc tách cold-cache experiment |
| Background jobs | Giữ lịch hoặc ghi rõ job chạy trong run |
| Noisy neighbor | Theo dõi host/node contention |
| Data drift | Snapshot hoặc tái tạo dataset theo manifest |
| Dependency quota | Ghi quota và response rate |
| Clock skew | Đồng bộ clock hoặc dùng monotonic duration |
| Generator saturation | Theo dõi scheduled/actual arrival và resource generator |
| Retry policy khác nhau | Pin policy/version giữa các nấc |

Nếu một yếu tố thay đổi ngoài kế hoạch, đánh dấu run bị ảnh hưởng. Không bỏ qua outlier chỉ vì nó làm kết quả xấu; giải thích nguyên nhân và quyết định có chạy lại hay không.

## 12. Stop condition và an toàn khi chạy tải

Trước khi chạy, đặt giới hạn concurrency, arrival rate, queue depth/age, error rate, timeout, CPU/memory/disk/network, database connection và lock wait, thời gian chạy, ngưỡng dữ liệu sai/duplicate và điều kiện dừng khẩn cấp.

Dừng tăng tải khi SLO vi phạm liên tục theo cửa sổ đã định, queue tăng không drain, error/timeout tăng nhanh, resource chạm giới hạn an toàn, có dấu hiệu duplicate/lost update/corruption, generator hoặc telemetry không đáng tin, hoặc dependency dùng chung vượt quota được cấp.

Test phải chạy trên môi trường và dữ liệu được phép. Dùng tenant, account, namespace và credential dành cho test. Có cơ chế cleanup và xác minh sau run. Không để test tạo giao dịch thật hoặc tác dụng phụ không thể đảo ngược.

## 13. Ví dụ: tăng concurrency cho workload API hỗn hợp

Giả sử service xử lý ba loại operation: đọc trạng thái đơn hàng, cập nhật trạng thái xử lý và tạo reservation cho tài nguyên có capacity giới hạn. Workload profile giả định là 65% đọc, 25% cập nhật và 10% reservation. Request đọc phân bố trên nhiều order; update tập trung một phần vào nhóm order đang hoạt động; reservation tập trung vừa phải vào một số resource phổ biến. Background consumer xử lý event cùng lúc.

Thiết kế experiment:
1. Tạo snapshot dataset với tenant và key distribution được ghi lại.
2. Cố định tỷ lệ operation, payload size và think time.
3. Warm-up cache và connection pool theo quy trình.
4. Chạy baseline ở concurrency 20.
5. Tăng lên 40, 60, 80 và 100; mỗi nấc giữ measurement window cố định.
6. Theo dõi p95/p99 theo operation, DB pool wait, lock wait, CPU, queue age và generator lag.
7. Sau mỗi nấc, đối soát reservation capacity và trạng thái order.
8. Chạy lại các nấc gần điểm suy giảm để đánh giá variance.

Giả thuyết: ở concurrency cao, reservation có thể bị serialize trên resource nóng. Nếu lock wait tăng cùng reservation p99 trong khi read latency ổn định, evidence ủng hộ contention ở reservation path. Nếu mọi operation cùng chậm và CPU throttling tăng, bottleneck có thể ở compute hoặc host.

Không kết luận chỉ từ tương quan. Dùng trace, database wait event và run lặp để xác minh. Nếu thay pool size hoặc index giữa các nấc, phải xem đó là experiment khác.

## 14. Mẫu workload manifest

Mẫu YAML dưới đây ghi các biến cần giữ ổn định và các nấc concurrency. Giá trị là placeholder, cần thay bằng dữ liệu đã xác nhận.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "VALIDATION_TESTING_TYPE_RELIABILITY_TEST"
  scenario: "representative-workload-resource-contention"
  environment: "<approved-test-environment>"
  build: "<commit-or-image-digest>"
  config_revision: "<config-version>"

workload:
  model: "open"
  arrival_rate_per_second: "<baseline-arrival-rate>"
  operation_mix:
    read_status: 0.65
    update_status: 0.25
    create_reservation: 0.10
  payload_profile: "<payload-distribution-reference>"
  data_snapshot: "<dataset-reference>"
  random_seed: "<seed>"
  tenant_distribution: "<tenant-profile-reference>"
  hot_key_distribution: "<key-skew-profile>"
  think_time: "<duration-or-not-applicable>"
  background_jobs: "<enabled-jobs-and-schedule>"

concurrency:
  levels: [20, 40, 60, 80, 100]
  ramp_duration: "<duration>"
  stabilization_window: "<duration>"
  measurement_window: "<duration>"
  cooldown_window: "<duration>"

environment_profile:
  service_replicas: "<count>"
  cpu_limit: "<limit>"
  memory_limit: "<limit>"
  thread_pool_size: "<count>"
  database_pool_size: "<count>"
  database_tier: "<tier>"
  dependency_quota: "<approved-limit>"

observability:
  metrics_dashboard: "<reference>"
  trace_query: "<reference>"
  log_query: "<reference>"
  generator_metrics: "<reference>"
  correctness_query: "<reference>"

guardrails:
  max_arrival_rate: "<approved-limit>"
  max_queue_depth: "<approved-limit>"
  max_error_rate: "<threshold>"
  max_resource_utilization: "<threshold>"
  max_run_duration: "<duration>"
  stop_on_data_invariant_violation: true

assertions:
  no_duplicate_business_effects: true
  no_lost_updates: true
  reservation_within_capacity: true
  operation_mix_within_tolerance: "<tolerance>"
  actual_arrival_matches_schedule: "<tolerance>"
  generator_has_headroom: true

assessment:
  result: "pass | fail | inconclusive"
  first_slo_violation_level: "<concurrency-or-none>"
  saturated_resource: "<resource-or-unknown>"
  evidence_refs: ["<artifact-reference>"]
  limitations: ["<known-limitation>"]
~~~

Không điền giá trị đoán vào manifest. Mọi placeholder phải được thay bằng số liệu hoặc reference có thể kiểm chứng. Nếu không đo được một trường, ghi unavailable và nêu ảnh hưởng đến kết luận.

## 15. Cách đọc kết quả và xác định bottleneck

Khi concurrency tăng, xem đồng thời ba nhóm tín hiệu:

**Hiệu quả công việc:** throughput/goodput, tỷ lệ operation hoàn tất, queue drain rate và tỷ lệ retry.

**Trải nghiệm:** latency p50/p95/p99, timeout, rejection và deadline miss theo operation type.

**Áp lực tài nguyên:** CPU, memory, pool wait, lock wait, queue age, network và dependency latency.

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Throughput plateau, DB pool wait tăng | Pool hoặc database connection là bottleneck |
| Update p99 tăng, lock wait/deadlock tăng | Row/key/index contention |
| Tất cả operation chậm, CPU throttling tăng | Compute capacity hoặc CPU-heavy work |
| Request queue tăng, worker active đạt trần | Executor/consumer concurrency giới hạn |
| Service latency thấp nhưng end-to-end latency cao | Queue trước service hoặc network/gateway |
| Actual arrival thấp hơn scheduled arrival | Load generator không phát đủ tải |
| Read latency tăng sau burst, cache miss tăng | Cache churn hoặc stampede |
| Throughput giảm cùng retry tăng | Retry amplification hoặc dependency degradation |
| Tenant lớn chậm hơn nhiều | Fairness hoặc tenant-specific hotspot |

Đây là hướng điều tra, không phải kết luận tự động. Xác nhận bằng trace, wait event, profile và run lặp. Resource utilization cao chưa chắc là bottleneck nếu nó không tạo wait hoặc giới hạn goodput.

### 15.1. Tìm điểm saturation

Điểm saturation là vùng mà thêm concurrency không còn tăng goodput đáng kể nhưng làm latency hoặc error tăng. Xác định bằng throughput tăng rất ít giữa hai nấc, p95/p99 tăng nhanh, queue age tiếp tục tăng, resource wait tăng, retry/rejection tăng hoặc hệ thống cần thời gian drain backlog sau khi giảm tải.

Ghi mức concurrency ngay trước saturation và mức đầu tiên vi phạm SLO. Capacity planning cần headroom dưới vùng saturation, không đặt giới hạn vận hành bằng chính điểm bắt đầu quá tải.

### 15.2. Đánh giá fairness

So sánh latency và success rate theo tenant, operation type và traffic class. Nếu workload tổng thể đạt SLO nhưng một nhóm bị starvation, hệ thống chưa chắc đáp ứng mục tiêu reliability.

Ghi rõ fairness policy: FIFO, weighted fair queue, per-tenant limit, priority class hoặc best-effort. Kiểm tra một nhóm tải không chiếm hết pool hoặc queue dùng chung.

## 16. PASS, FAIL và INCONCLUSIVE

**PASS** khi workload profile nằm trong tolerance, generator phát đủ tải, concurrency tăng theo kế hoạch, không có business invariant violation, SLI/SLO đạt ở mức tải mục tiêu và evidence xác định được resource headroom.

**FAIL** khi workload đại diện gây SLO violation trước mức concurrency yêu cầu, queue không drain trong giới hạn, có duplicate/lost update/capacity violation, một traffic class bị starvation ngoài contract hoặc hệ thống không phục hồi sau khi giảm tải.

**INCONCLUSIVE** khi generator bão hòa, workload mix lệch ngoài tolerance, môi trường thay đổi không kiểm soát, telemetry thiếu, dataset không đại diện hoặc có nhiễu khiến không thể quy kết nguyên nhân.

Một run có throughput cao nhưng tạo dữ liệu sai là FAIL. Một run không đạt scheduled arrival do generator cạn CPU là INCONCLUSIVE cho capacity của service, không phải PASS.

## 17. Những sai lầm thường gặp

- **Chỉ tăng số worker:** có thể làm thay đổi đồng thời arrival rate và concurrency, khiến nguyên nhân suy giảm không rõ.
- **Dùng một request lặp lại:** bỏ qua operation mix, session và data distribution.
- **Dùng một key duy nhất:** phóng đại hotspot hoặc lock contention không đại diện.
- **Dùng key ngẫu nhiên hoàn toàn:** xóa mất hot-key pattern thực tế.
- **Đổi payload và concurrency cùng lúc:** tạo confounding variable.
- **Chỉ đo average latency:** che giấu tail latency và request bị starvation.
- **Không ghi scheduled arrival:** bỏ sót coordinated omission và generator lag.
- **Không đo load generator:** nhầm giới hạn generator thành capacity service.
- **Tăng pool size để che queue:** có thể đẩy áp lực xuống database hoặc dependency.
- **Bỏ background workload:** bỏ qua tranh chấp xảy ra trong vận hành thật.
- **Không kiểm tra business invariant:** performance tốt nhưng dữ liệu có thể sai.
- **Chạy một lần duy nhất:** không đánh giá được variance hoặc scheduling-dependent race.
- **Không có stop condition:** có thể làm môi trường test mất ổn định và mất evidence.
- **Gộp mọi operation thành một latency:** không thấy operation type hoặc tenant nào bị ảnh hưởng.
- **Kết luận bottleneck chỉ từ utilization:** cần bằng chứng wait, queue hoặc saturation tương ứng.

## 18. Checklist trước khi kết luận

- [ ] Workload profile có nguồn gốc và được ghi trong manifest.
- [ ] Operation mix giữ ổn định giữa các mức concurrency.
- [ ] Payload size và data cardinality được kiểm soát.
- [ ] Data skew và hot-key distribution được mô tả.
- [ ] Session, think time và background workload phù hợp nguồn traffic.
- [ ] Open/closed model được chọn theo hành vi thực tế.
- [ ] Scheduled arrival, actual arrival và generation lag được ghi.
- [ ] Baseline và warm-up được thực hiện nhất quán.
- [ ] Concurrency tăng theo nấc có stabilization và measurement window.
- [ ] CPU, memory, thread pool, connection pool và lock wait được theo dõi.
- [ ] Queue depth, queue age, retry và dependency pressure được ghi.
- [ ] Latency percentile và goodput được phân tích theo operation.
- [ ] Load generator có đủ headroom.
- [ ] Tenant fairness và hot-key impact được xem xét.
- [ ] Business invariant và dữ liệu sau run được đối soát.
- [ ] Stop condition và cleanup đã được định nghĩa.
- [ ] Các biến gây nhiễu và giới hạn của run được ghi lại.
- [ ] Kết luận bottleneck dựa trên trace/wait evidence và run lặp.
- [ ] Capacity target có headroom dưới điểm saturation.
- [ ] Kết quả được phân loại PASS, FAIL hoặc INCONCLUSIVE theo tiêu chí đã định.

## 19. Tiêu chí hoàn tất bài kiểm thử

Một bài kiểm thử tăng cạnh tranh tài nguyên mà vẫn giữ workload đại diện phải trả lời được các câu hỏi:

1. Workload nào được mô phỏng và vì sao nó đại diện?
2. Operation mix, payload, data skew, session và background load có được giữ ổn định không?
3. Concurrency và arrival rate được điều khiển, đo và phân biệt ra sao?
4. Mức tải nào làm throughput plateau hoặc SLO bắt đầu vi phạm?
5. Resource nào bão hòa, và evidence nào chứng minh nó là bottleneck?
6. Operation type hoặc tenant nào bị ảnh hưởng nhiều nhất?
7. Có duplicate, lost update, starvation hoặc invariant violation không?
8. Generator có phát đủ tải và telemetry có đủ tin cậy không?
9. Hệ thống có drain queue và phục hồi sau khi giảm tải không?
10. Mức concurrency vận hành an toàn có đủ headroom so với saturation không?

Khi các câu hỏi này được trả lời bằng workload manifest, metric, trace, database evidence và kết quả đối soát, nhóm có thể phân biệt giới hạn tài nguyên thật với sai lệch của test. Tăng concurrency khi giữ nguyên workload profile giúp xác định tác động của tranh chấp một cách có thể lặp lại, đồng thời cho biết hệ thống còn duy trì được SLI/SLO và tính đúng đắn nghiệp vụ ở mức tải mục tiêu hay không.
