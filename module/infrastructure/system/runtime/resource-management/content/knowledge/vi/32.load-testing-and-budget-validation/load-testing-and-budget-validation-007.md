# Kiểm chứng giới hạn queue, pool, buffer và concurrency

Kiểm thử tải chỉ có giá trị khi cho biết hệ thống có thể tiếp nhận bao nhiêu công việc, giữ bao nhiêu công việc đang xử lý, chờ bao lâu trước khi bị từ chối và phục hồi ra sao sau một đợt tải vượt công suất. Với ứng dụng JVM, queue, connection pool, buffer và concurrency limiter cùng quyết định lượng công việc được giữ trong hệ thống. Nếu chỉ đo throughput hoặc CPU, bài kiểm thử có thể bỏ sót hàng đợi tăng vô hạn, kết nối bị giữ quá lâu, bộ nhớ off-heap phình to hoặc số tác vụ đồng thời vượt ngân sách của downstream.

Bài học này trình bày cách biến các giới hạn đó thành ngân sách định lượng, thiết kế kịch bản tải để kiểm chứng, quan sát hành vi ở điểm bão hòa và xác nhận hệ thống từ chối hoặc tạo backpressure đúng cách. Phạm vi bao gồm hàng đợi tác vụ, executor, connection pool, buffer trong bộ nhớ, concurrency của request và các giới hạn dùng chung giữa nhiều replica/container.

## 1. Mục tiêu và phạm vi kiểm chứng

Một giới hạn tài nguyên cần được kiểm chứng ở ba khía cạnh:

1. **Giới hạn có hiệu lực:** hệ thống thực sự chặn số phần tử, số byte hoặc số tác vụ đang hoạt động ở mức đã cấu hình.
2. **Hành vi khi chạm giới hạn:** request được chờ, từ chối, giảm tốc, drop hay chuyển sang fallback theo đúng chính sách.
3. **Tác động có thể dự đoán:** queue wait, acquisition wait, độ trễ, memory, thread, CPU và tải downstream vẫn nằm trong ngân sách đã đặt.

Ví dụ, cấu hình queue capacity bằng 1.000 chưa chứng minh queue được giới hạn ở 1.000. Cần tạo tải đủ để queue đạt ngưỡng, xác nhận số phần tử không vượt ngưỡng, kiểm tra hành vi khi enqueue tiếp và đo xem queue có rút về sau khi tải giảm hay không.

Tương tự, cấu hình connection pool tối đa 40 không có nghĩa database chỉ nhận tối đa 40 kết nối từ toàn dịch vụ. Nếu có 5 replica, tổng số kết nối lý thuyết có thể là 200, chưa tính worker nền, migration, monitoring và ứng dụng khác. Kiểm thử phải tính giới hạn ở cả cấp instance và cấp downstream.

### 1.1. Các câu hỏi phải trả lời

| Thành phần | Giới hạn cần chứng minh | Hành vi khi chạm giới hạn | Chỉ số xác nhận |
|---|---|---|---|
| Queue | Số phần tử và/hoặc số byte tối đa | Block, reject, drop hoặc backpressure | Depth, capacity, queue age, rejected |
| Connection pool | Số kết nối active tối đa và tổng kết nối toàn hệ thống | Chờ lấy kết nối, timeout hoặc từ chối | Active, idle, pending, acquire wait, timeout |
| Buffer | Byte hoặc số buffer đang giữ | Không cấp phát thêm, block, drop hoặc trả buffer | Used bytes, capacity, allocation, release, direct memory |
| Concurrency | Số request/task đang chạy đồng thời | Semaphore wait, reject, defer hoặc giảm tốc | In-flight, active workers, permits, queue wait |
| Executor | Worker count, queue capacity và tổng task outstanding | Rejection hoặc chính sách caller-runs đã chọn | Active threads, queue size, completed, rejected |
| Downstream | Budget tài nguyên dành cho dịch vụ gọi tới | Rate limit hoặc circuit breaker | Kết nối, request đồng thời, latency, error |

Trước khi chạy tải, ghi rõ giới hạn nằm ở đâu: trong thư viện, trong tiến trình, trong container, tại node, ở database hay ở dịch vụ dùng chung. Một phép đo ở cấp ứng dụng không thay thế được số liệu từ hệ thống sở hữu tài nguyên.

### 1.2. Phân biệt capacity, concurrency và throughput

- **Capacity** là lượng công việc có thể được giữ tại một thời điểm, ví dụ 500 phần tử trong queue hoặc 256 MiB buffer.
- **Concurrency** là số công việc đang được xử lý đồng thời, ví dụ 32 worker hoặc 40 kết nối đang được mượn.
- **Throughput** là tốc độ hoàn tất công việc, ví dụ 700 request/giây.
- **Latency** là thời gian một công việc đi qua hệ thống hoặc một giai đoạn cụ thể.
- **Backlog** là lượng công việc đã đến nhưng chưa hoàn tất.

Một hệ thống có thể có queue capacity lớn nhưng throughput thấp. Khi đó queue chỉ trì hoãn thời điểm từ chối và làm tăng độ trễ. Một hệ thống có concurrency cao cũng không chắc throughput cao nếu các worker chủ yếu chờ I/O hoặc tranh chấp lock.

## 2. Xác định ngân sách trước khi tạo tải

Ngân sách phải xuất phát từ SLO, năng lực downstream, giới hạn runtime/container và mức tải dự kiến. Không chọn số queue, pool hay thread chỉ vì đó là giá trị mặc định của framework.

Với mỗi thành phần, ghi:

- Giới hạn cứng của nền tảng hoặc dependency.
- Ngân sách được phân bổ cho dịch vụ.
- Phần dự phòng dành cho tác vụ nền, vận hành và các client khác.
- Mức sử dụng mục tiêu trong điều kiện bình thường và đỉnh dự kiến.
- Hành vi khi vượt ngân sách.
- Chỉ số và ngưỡng dừng bài kiểm thử.

### 2.1. Bảng ngân sách tài nguyên

Dùng bảng sau để thống nhất giả định trước khi kiểm thử:

| Ngân sách | Giá trị | Phạm vi | Nguồn xác nhận |
|---|---:|---|---|
| Arrival rate mục tiêu | request/s hoặc task/s | Toàn dịch vụ | Kế hoạch tải/SLO |
| Concurrency tối đa | tác vụ | Toàn dịch vụ và mỗi replica | Limiter/executor |
| Queue capacity | phần tử và byte | Mỗi queue | Cấu hình và runtime metric |
| Pool max | kết nối | Mỗi replica và toàn dịch vụ | Pool config/database |
| Buffer budget | byte | Heap, direct/off-heap, từng pipeline | JVM/container/config |
| Container memory limit | byte | Mỗi container | Cgroup/orchestrator |
| CPU quota | core tương đương | Mỗi container | Cgroup/orchestrator |
| Downstream connection budget | kết nối | Toàn bộ client cùng dùng dependency | Owner của dependency |
| Queue wait budget | thời gian | Từng loại công việc | SLO nghiệp vụ |
| Request deadline | thời gian | Toàn request và từng dependency | Hợp đồng API |

Đừng gộp các queue khác mục đích vào một con số. Queue request, queue executor, queue producer message và queue retry có tốc độ vào/ra, thời hạn sống và chính sách mất dữ liệu khác nhau. Một queue được giới hạn không bảo vệ được hệ thống nếu một queue khác không giới hạn.

### 2.2. Tính ngân sách từ giới hạn dùng chung

Với một dependency có giới hạn tổng là D, phần dành cho dịch vụ là:

\[
D_{service} = D - D_{other} - D_{reserve}
\]

Trong đó D_other là nhu cầu đã cam kết cho client khác và D_reserve là phần dự phòng để quản trị, failover hoặc tác vụ nền. Tổng cấu hình của mọi replica phải nằm trong D_service.

Nếu dịch vụ có N replica, mỗi replica có pool tối đa P, thì:

\[
P_{total} = N \times P
\]

Nếu autoscaling có thể tăng đến N_max, dùng N_max khi xác minh giới hạn tổng:

\[
N_{max} \times P + P_{background} \leq D_{service}
\]

Cần tính cả các pool khác kết nối cùng database, chẳng hạn pool đọc/ghi riêng, scheduled job, health check và consumer. Giới hạn per-pod không tự bảo vệ được giới hạn toàn database.

Ví dụ: database có 180 connection slot dành cho ứng dụng. Các client khác cần 30, tác vụ quản trị và failover cần giữ lại 20. Ngân sách của dịch vụ là 130. Nếu ứng dụng có thể scale đến 4 replica và có 10 kết nối nền, mỗi replica không thể được cấu hình 40 kết nối vì 4 × 40 + 10 = 170, vượt ngân sách. Giới hạn pool mỗi replica phải được tính lại theo ngân sách thực tế, đồng thời kiểm tra phân bố tải giữa các replica.

### 2.3. Dùng ngân sách bộ nhớ theo byte

Số phần tử trong buffer không phản ánh chính xác memory footprint. Nếu kích thước payload thay đổi, hãy tính theo byte:

\[
M_{buffer} \approx \sum_{i=1}^{n} size_i + overhead
\]

Overhead gồm object header, reference, metadata của queue, alignment, wrapper, bản sao dữ liệu và phần cấp phát của allocator. Đối với direct buffer, cần quan sát cả bộ nhớ native và giới hạn direct memory của JVM/container.

Ví dụ, 5.000 phần tử với payload trung bình 64 KiB đã chiếm khoảng 312,5 MiB dữ liệu thô. Nếu pipeline giữ thêm bản sao, metadata và buffer pool, mức sử dụng thực tế có thể cao hơn đáng kể. Đây là lý do phải đo byte thực tế cùng với số phần tử.

## 3. Xây dựng mô hình tải phù hợp

Kết quả kiểm thử chỉ có ý nghĩa khi mô hình tạo tải giống cách hệ thống nhận việc ngoài thực tế.

### 3.1. Closed workload và open workload

**Closed workload** có số lượng virtual user hoặc client cố định. Mỗi client đợi request trước hoàn tất rồi mới gửi request tiếp. Khi hệ thống chậm, tốc độ gửi tự giảm. Mô hình này phù hợp với một số tương tác người dùng nhưng có thể che giấu overload vì chính độ trễ làm giảm tải vào.

**Open workload** phát request theo arrival rate được định trước, độc lập với thời gian hoàn thành của request trước. Mô hình này phù hợp với hệ thống nhận sự kiện, API có lưu lượng đến từ nhiều client và bài kiểm tra khả năng chịu tải ổn định. Nếu hệ thống chậm, request đang chờ có thể tăng đúng như ngoài production.

Khi cần chứng minh queue và concurrency limit, open workload thường giúp quan sát điểm mà arrival rate vượt service rate. Với closed workload, cần theo dõi tốc độ gửi thực tế vì con số virtual user không đồng nghĩa với một arrival rate cố định.

### 3.2. Các kiểu tải nên chạy

| Kịch bản | Mục đích | Cách tạo tải | Điều cần quan sát |
|---|---|---|---|
| Smoke | Xác nhận môi trường và metric hoạt động | Tải rất thấp, thời gian ngắn | Lỗi cấu hình, baseline |
| Baseline | Đo trạng thái bình thường | Tải thấp ổn định | Latency, throughput, resource nền |
| Ramp | Tìm điểm bắt đầu suy giảm | Tăng tải theo bậc hoặc tuyến tính | Saturation, queue growth, latency |
| Step | Kiểm tra một mức tải cố định | Nhảy tới từng mức và giữ đủ lâu | Ổn định hay backlog tích lũy |
| Spike | Kiểm tra burst | Tăng nhanh rồi giảm | Hành vi overflow và recovery |
| Stress | Tìm giới hạn và cách thất bại | Tăng vượt tải mục tiêu có kiểm soát | Reject, timeout, memory, crash |
| Soak | Tìm tích lũy lâu dài | Giữ tải trong thời gian dài | Leak, buffer không release, queue drift |
| Recovery | Kiểm tra phục hồi | Giảm tải về dưới năng lực | Thời gian rút queue và trả tài nguyên |
| Dependency degradation | Kiểm tra khi tầng sau chậm/lỗi | Tăng latency hoặc lỗi downstream có kiểm soát | Pool wait, in-flight, retry, circuit breaker |

Một bài kiểm thử đầy đủ cần cả tải ổn định và burst. Capacity của queue thường chỉ có ý nghĩa trong giai đoạn burst hoặc trong thời gian ngắn mà service rate thấp hơn arrival rate. Nó không thể bù cho tình trạng arrival rate cao hơn service rate kéo dài.

### 3.3. Kiểm tra tính đại diện

Trước khi chạy, đối chiếu:

- Kích thước payload và phân bố payload nhỏ/lớn.
- Tỷ lệ request đọc/ghi, cache hit/miss và transaction.
- Số dependency được gọi trên mỗi request.
- Phân bố endpoint, tenant và key nóng.
- Tỷ lệ request thành công, lỗi, retry và timeout.
- Thời gian xử lý của downstream và độ biến động.
- Số replica, autoscaling policy và phân bố request.

Nếu mọi request trong bài test đều có payload nhỏ hoặc cache hit, kết quả buffer và pool có thể lạc quan hơn production. Nếu dùng một key duy nhất, test có thể tạo lock contention không đại diện. Nếu mỗi virtual user chỉ có một request outstanding, test có thể không tạo được concurrency cần kiểm chứng.

## 4. Các định luật và phép tính nền tảng

### 4.1. Định luật Little

Trong một hệ thống ổn định, quan hệ giữa số công việc trung bình đang ở trong hệ thống, tốc độ đến và thời gian ở trong hệ thống là:

\[
L = \lambda \times W
\]

- L là số công việc trung bình đang tồn tại trong phạm vi được đo.
- λ là tốc độ đến trung bình, đơn vị công việc/giây.
- W là thời gian trung bình một công việc ở trong phạm vi đó, tính bằng giây.

Với queue, nếu đo W là thời gian chờ trong queue thì L là backlog trung bình. Với connection pool, nếu đo W là thời gian giữ kết nối thì L là số kết nối trung bình đang được mượn. Phải giữ cùng phạm vi đo và đơn vị.

Ví dụ: 200 tác vụ/giây, mỗi tác vụ giữ một connection trung bình 0,15 giây:

\[
L = 200 \times 0.15 = 30
\]

Nhu cầu trung bình khoảng 30 kết nối. Đây là ước lượng tải trung bình, không phải cấu hình pool tối đa đã được chứng minh. Cần xét burst, phân bố thời gian giữ connection, các luồng nền và headroom của database.

Little's Law mô tả trạng thái ổn định. Nếu queue đang tăng liên tục vì arrival rate lớn hơn service rate, không dùng một giá trị backlog tại thời điểm bất kỳ để suy ra một W ổn định.

### 4.2. Tốc độ đến và tốc độ phục vụ

Ký hiệu:

- λ: arrival rate, số tác vụ đến mỗi giây.
- μ: service rate tổng, số tác vụ hoàn tất mỗi giây.
- Q: số tác vụ đang chờ.
- C: số worker/concurrency đang xử lý.

Khi λ nhỏ hơn μ trong một khoảng đủ dài, hệ thống có thể rút backlog và ổn định. Khi λ lớn hơn μ kéo dài, backlog tăng xấp xỉ:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

Nếu 600 task/giây đến trong khi worker chỉ hoàn tất 500 task/giây, queue tăng khoảng 100 task/giây. Queue capacity 2.000 có thể bị lấp sau khoảng 20 giây nếu điều kiện giữ nguyên và không có cơ chế khác.

Đối với C worker độc lập, mỗi worker có service rate trung bình μ_worker, năng lực lý thuyết gần bằng:

\[
\mu \approx C \times \mu_{worker}
\]

Năng lực thực tế có thể thấp hơn do contention, GC, I/O, lock, quota CPU hoặc downstream. Phải đo service rate tổng trong điều kiện cạnh tranh thực tế, không lấy tốc độ xử lý đơn lẻ rồi nhân lên mà không kiểm chứng.

### 4.3. Độ trễ queue và giới hạn backlog

Nếu service rate ổn định và queue FIFO, thời gian chờ gần đúng của một phần tử ở cuối backlog Q là:

\[
W_q \approx \frac{Q}{\mu}
\]

Đây là xấp xỉ, không thay thế histogram queue wait. Nếu queue có ưu tiên, batch, nhiều loại task hoặc service time khác nhau, công thức chỉ là ước lượng sơ bộ.

Với ngân sách queue wait W_q_budget, một giới hạn backlog ban đầu có thể suy ra:

\[
Q_{max} \leq \mu \times W_{q,budget}
\]

Ví dụ, service rate đo được là 500 task/giây và ngân sách chờ queue là 2 giây. Backlog ước lượng không nên vượt 1.000 task nếu mọi task có cùng mức ưu tiên và service rate giữ ổn định. Cần giảm con số này nếu có burst, task lớn, độ biến động service time hoặc deadline ngắn.

Queue capacity phải đáp ứng đồng thời hai điều kiện: không vượt ngân sách bộ nhớ và không làm queue wait vượt ngân sách nghiệp vụ.

### 4.4. Concurrency từ arrival rate và thời gian giữ tài nguyên

Với một giai đoạn downstream, số request đồng thời trung bình được ước tính bằng:

\[
C_{avg} = \lambda \times W_{hold}
\]

Nếu có 800 request/giây và mỗi request giữ connection trung bình 75 ms:

\[
C_{avg} = 800 \times 0.075 = 60
\]

Đây là concurrency trung bình tại dependency đó. Không dùng toàn bộ request latency nếu connection chỉ được giữ trong một phần request. Để đặt giới hạn, phải kiểm tra phân bố thời gian giữ, burst và ngân sách dependency.

Đối với request đi qua nhiều dependency, concurrency ở từng pool có thể khác nhau. Không cộng số kết nối của các pool thành số request đồng thời nếu một request không giữ chúng cùng lúc.

## 5. Kiểm chứng queue capacity và chính sách overflow

Queue có nhiệm vụ hấp thụ chênh lệch ngắn hạn giữa tốc độ đến và tốc độ xử lý. Queue không tạo thêm năng lực xử lý. Một queue quá lớn thường làm overload biểu hiện thành độ trễ và bộ nhớ tăng thay vì từ chối sớm.

### 5.1. Chọn loại giới hạn

Queue có thể được giới hạn theo:

- Số phần tử: dễ hiểu nhưng không phản ánh kích thước payload.
- Tổng byte: bảo vệ memory budget tốt hơn khi payload biến động.
- Số phần tử và byte đồng thời: phù hợp với queue có payload không đồng nhất.
- Tuổi phần tử/deadline: loại bỏ công việc đã quá hạn trước khi tiêu tốn thêm tài nguyên.

Với queue chứa object, giới hạn số phần tử cần được chuyển thành ước lượng memory footprint. Với queue chứa byte buffer, theo dõi số byte được cấp phát và số byte đang được giữ, không chỉ dung lượng logic của message.

### 5.2. Kiểm chứng chính sách khi queue đầy

Các chính sách phổ biến:

| Chính sách | Hành vi | Phù hợp khi | Rủi ro cần kiểm tra |
|---|---|---|---|
| Reject | Từ chối enqueue ngay | Caller có thể xử lý lỗi hoặc retry có kiểm soát | Retry storm, lỗi lan ngược |
| Block | Producer chờ đến khi có chỗ | Producer có thể bị backpressure | Giữ thread/request và gây deadlock nếu khóa tài nguyên |
| Caller-runs | Producer tự thực hiện task | Có thể làm chậm producer và task an toàn trên caller | Làm tăng latency của request gửi task |
| Drop newest | Bỏ phần tử mới | Dữ liệu mới ít quan trọng hơn hoặc có thể tái tạo | Mất dữ liệu mới |
| Drop oldest | Bỏ phần tử cũ | Chỉ cần trạng thái mới nhất | Mất công việc đã chờ lâu |
| Spill to disk | Chuyển backlog sang lưu trữ | Có yêu cầu bền vững và có giới hạn đĩa | I/O, disk exhaustion, replay storm |

Không có chính sách đúng cho mọi queue. Queue xử lý lệnh thanh toán có yêu cầu mất dữ liệu khác queue cập nhật trạng thái có thể tái tạo. Chính sách phải phù hợp với ngữ nghĩa nghiệp vụ, idempotency, thứ tự và deadline.

### 5.3. Kịch bản kiểm thử queue

1. Chạy baseline dưới arrival rate thấp và xác nhận queue depth gần mức nền.
2. Tăng arrival rate qua service rate đo được, giữ tải đến khi queue tiến gần capacity.
3. Xác nhận queue không vượt giới hạn count và byte.
4. Tiếp tục enqueue để kích hoạt chính sách overflow; ghi số reject/drop/block và thời gian chờ producer.
5. Giảm arrival rate xuống thấp hơn service rate; đo thời gian queue rút về nền.
6. Lặp lại với payload lớn, task chậm, downstream latency và nhiều producer.
7. Chạy soak để tìm queue tăng chậm hoặc phần tử không được giải phóng.

Các phép đo bắt buộc gồm queue depth, capacity, bytes, oldest item age, enqueue/dequeue rate, processing time, rejected/dropped, producer wait, memory và số worker active.

### 5.4. Điều kiện đạt cho queue

- Queue count và bytes không vượt giới hạn cấu hình.
- Overflow xảy ra theo đúng chính sách và được đếm bằng metric.
- Queue wait p95/p99 nằm trong ngân sách nghiệp vụ ở tải mục tiêu.
- Backlog rút về trong thời gian recovery đã xác định sau khi tải giảm.
- Producer không bị block vô hạn và không giữ lock/tài nguyên khác trong lúc chờ queue.
- Drop/reject không làm mất dữ liệu quan trọng hoặc tạo retry storm.
- Memory trở về mức nền sau khi queue được xử lý.

Một queue đầy nhưng reject đúng, có cảnh báo và không làm suy giảm các request quan trọng có thể là hành vi đạt yêu cầu. Một queue không đầy nhưng queue age vượt deadline là thất bại về ngân sách.

## 6. Kiểm chứng connection pool

Pool giới hạn số tài nguyên đắt tiền được mượn đồng thời, ví dụ database connection hoặc HTTP connection. Pool cần được kiểm tra ở cả vòng đời kết nối, thời gian chờ lấy kết nối và tổng nhu cầu giữa các replica.

### 6.1. Chỉ số cần quan sát

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Active | Kết nối đang được mượn | Liên tục chạm max |
| Idle | Kết nối rảnh sẵn sàng dùng | Luôn bằng 0 khi tải không cao |
| Pending/waiting | Request đang chờ connection | Tăng kéo dài |
| Acquire latency | Thời gian lấy connection | p95/p99 tăng |
| Usage/hold time | Thời gian giữ connection | Tăng do query hoặc transaction chậm |
| Timeout | Không lấy được connection đúng hạn | Tăng theo pending |
| Creation/close rate | Tốc độ tạo và đóng connection | Dao động lớn hoặc tạo lại liên tục |
| Leak detection | Connection bị giữ lâu hơn ngưỡng | Cảnh báo lặp lại |

Chỉ số active chạm max cần được đọc cùng pending và acquire latency. Nếu active bằng max nhưng pending bằng 0, có thể pool đang hoạt động đúng ở mức tải đó. Nếu pending tăng, acquisition wait vượt budget và request timeout, pool trở thành điểm nghẽn.

### 6.2. Tính giới hạn pool

Giới hạn pool phải thỏa:

\[
\sum_{i=1}^{N_{max}} P_i + P_{background} \leq D_{service}
\]

Trong đó P_i là max pool của replica i, P_background là kết nối nền do dịch vụ tạo ra, D_service là ngân sách kết nối dành cho dịch vụ sau khi trừ client khác và reserve.

Nếu mọi replica có cấu hình giống nhau:

\[
P \leq \frac{D_{service} - P_{background}}{N_{max}}
\]

Công thức cho giới hạn tối đa, không phải mục tiêu sử dụng. Pool nhỏ hơn có thể đủ nếu thời gian giữ kết nối ngắn và throughput yêu cầu thấp. Pool lớn hơn có thể làm database quá tải dù ứng dụng giảm được thời gian chờ.

### 6.3. Kịch bản kiểm thử pool

- **Saturation:** tăng số request cùng cần connection đến khi active chạm max; xác nhận pending và acquire wait.
- **Slow query:** làm query chậm có kiểm soát trong môi trường test; xác nhận thời gian giữ connection tăng và pool wait phản ứng đúng.
- **Connection leak:** mô phỏng nhánh code không trả connection trong test cô lập; xác nhận leak detection và timeout có hiệu lực.
- **Connection churn:** làm kết nối bị đóng hoặc reset có kiểm soát; xác nhận pool tạo lại trong giới hạn và không tạo connection storm.
- **Replica scale-out:** tăng số replica đến N_max; xác nhận tổng connection không vượt ngân sách database.
- **Downstream failure:** database từ chối hoặc chậm phản hồi; xác nhận request deadline, pool timeout và circuit breaker không giữ tài nguyên vô hạn.

Không mô phỏng leak bằng cách làm rò rỉ kết nối trên production. Dùng test harness hoặc môi trường cô lập, đặt giới hạn số lần chạy và có cleanup.

### 6.4. Điều kiện đạt cho pool

- Tổng connection từ mọi replica và tác vụ nền nằm trong budget.
- Acquire wait p95/p99 thấp hơn ngân sách dành cho pool.
- Pool timeout xuất hiện đúng khi hết capacity và được xử lý theo hợp đồng lỗi.
- Kết nối được trả về sau cả success, exception, cancellation và timeout.
- Hold time phù hợp với phân bố đã dùng khi tính capacity.
- Khi downstream phục hồi, pool tái sử dụng kết nối và pending rút về nền.
- Không tạo retry hoặc reconnect storm khi database chậm hoặc mất kết nối.

Nếu pool được cấu hình đúng nhưng query giữ connection lâu, sửa query/transaction có thể tăng năng lực hiệu quả hơn việc tăng pool. Mọi thay đổi pool phải được thử với tải database tương ứng và quan sát lock, CPU, I/O, active session.

## 7. Kiểm chứng buffer và ngân sách bộ nhớ

Buffer hấp thụ dữ liệu giữa producer và consumer, gom batch hoặc giảm số lần cấp phát. Buffer không được giới hạn có thể chiếm heap, direct memory hoặc native memory cho đến khi container OOM.

### 7.1. Phân loại buffer

- Heap buffer: dữ liệu nằm trong heap và chịu tác động của GC.
- Direct/off-heap buffer: dữ liệu nằm ngoài heap; vẫn tiêu thụ memory của tiến trình/container.
- Pooled buffer: vùng nhớ được tái sử dụng; cần theo dõi cả vùng đã cấp phát và vùng đang được giữ.
- Batch buffer: gom nhiều phần tử trước khi gửi; tăng throughput nhưng làm tăng latency và memory.
- Network buffer: lưu byte đang gửi/nhận; bị ảnh hưởng bởi tốc độ peer và backpressure.

### 7.2. Ngân sách buffer

Tính tổng ngân sách cho mọi pipeline đồng thời:

\[
M_{total} = \sum_{j=1}^{k} M_{buffer,j}
\]

Với buffer theo byte, capacity tổng phải nằm trong phần bộ nhớ được phân bổ sau khi dành chỗ cho heap live set, thread stack, metaspace, code cache, native library và headroom container.

Nếu một request có thể tạo nhiều buffer, hãy tính theo số request đang in-flight và kích thước buffer mỗi request:

\[
M_{inflight} \approx C_{request} \times B_{per-request}
\]

Đây là ước lượng sơ bộ; nếu request có nhiều giai đoạn hoặc buffer được chia sẻ, cần đo số buffer thực tế. Không cộng cùng một vùng nhớ nhiều lần.

### 7.3. Kịch bản kiểm thử buffer

1. Chạy tải baseline và ghi heap, direct memory, RSS, memory cgroup cùng số buffer đang sử dụng.
2. Tăng kích thước payload theo nhiều mức để tìm quan hệ giữa payload và memory.
3. Tăng concurrency để kiểm tra số buffer đồng thời.
4. Làm chậm consumer hoặc network peer để kiểm tra backpressure và thời gian giữ buffer.
5. Gây cancellation, timeout và exception ở từng giai đoạn để kiểm tra buffer có được release.
6. Chạy soak với tải ổn định để tìm mức sử dụng tăng đơn điệu.
7. Giảm tải và xác nhận vùng buffer được trả về pool hoặc được giải phóng theo hành vi dự kiến.

Theo dõi bytes allocated, bytes in-use, pool hit/miss, allocation rate, release count, direct buffer count/capacity, heap live set, RSS và memory.current. Với pooled allocator, bộ nhớ đã reserve có thể không trả ngay cho OS; phân biệt allocated, used, reserved và released.

### 7.4. Điều kiện đạt cho buffer

- Tổng bytes đang giữ không vượt budget ở tải mục tiêu và burst đã định nghĩa.
- Payload lớn không tạo ra allocation không giới hạn.
- Consumer chậm làm producer giảm tốc hoặc từ chối đúng chính sách.
- Cancellation, timeout, lỗi và disconnect không làm buffer bị giữ lại.
- Sau khi tải giảm, used bytes và số buffer đang mượn trở về mức nền trong thời gian quy định.
- RSS/direct memory không tăng liên tục trong soak dưới tải ổn định.
- Khi buffer budget cạn, hệ thống báo lỗi có kiểm soát và không làm container OOM.

## 8. Kiểm chứng concurrency và executor

Concurrency limit bảo vệ CPU, thread, pool và downstream khỏi số tác vụ đồng thời vượt năng lực. Một limiter đặt ở sai tầng có thể không bảo vệ được tài nguyên: giới hạn request tổng thể không đủ nếu một request fan-out thành nhiều call downstream.

### 8.1. Xác định phạm vi concurrency

Ghi rõ limiter áp dụng cho:

- Toàn dịch vụ hay mỗi replica.
- Mỗi endpoint, tenant, loại tác vụ hay dependency.
- Request đang chạy, request đang chờ hay tổng outstanding.
- Tác vụ đồng bộ, asynchronous task, scheduled job hay message consumer.
- Tất cả replica hay một process riêng lẻ.

Nếu mỗi request tạo 4 downstream call đồng thời, concurrency 100 request có thể tạo 400 call. Nếu một limiter nằm sau fan-out, nó có thể kiểm soát số call thực tế tốt hơn. Nếu limiter ở trước fan-out, phải tính fan-out factor vào ngân sách.

### 8.2. Thread pool và queue liên quan nhau

Với executor có C worker và queue capacity Q, tổng số task được giữ gần bằng C + Q, chưa tính task đang ở caller hoặc được scheduler giữ ở nơi khác. Khi queue đầy, chính sách rejection quyết định hành vi producer.

Tăng worker count có thể làm tăng thread stack, context switching và concurrency tới downstream. Tăng queue capacity có thể kéo dài thời gian chờ và memory. Vì vậy, worker count và queue capacity phải được kiểm chứng cùng nhau.

Virtual thread giảm chi phí tạo thread ở nhiều workload blocking, nhưng không làm database connection, file descriptor, CPU hoặc downstream trở nên vô hạn. Vẫn cần giới hạn concurrency ở tài nguyên có capacity hữu hạn. Nếu virtual thread cùng chờ một semaphore hoặc pool, số virtual thread có thể rất lớn nhưng số tài nguyên thực được mượn vẫn phải nằm trong budget.

### 8.3. Kịch bản kiểm thử concurrency

- Tăng arrival rate để limiter đạt ngưỡng và xác nhận số in-flight không vượt giới hạn.
- Gây chậm một dependency để kiểm tra limiter có giữ số call đồng thời trong budget.
- Tạo fan-out nhiều nhánh để xác nhận budget ở mỗi downstream.
- Gửi tải từ nhiều tenant để kiểm tra fairness và tránh một tenant chiếm hết permits.
- Hủy request khi đang chờ permit để kiểm tra permit được giải phóng đúng.
- Gây exception, timeout và cancellation khi đang giữ permit để phát hiện permit leak.
- Scale replica và kiểm tra concurrency tổng không vượt ngân sách downstream.
- Chạy tải hỗn hợp CPU-bound và I/O-bound để kiểm tra thread pool và queue không gây starvation.

### 8.4. Điều kiện đạt cho concurrency

- In-flight ở đúng phạm vi không vượt limit đã cấu hình.
- Permit được trả trong mọi nhánh success, failure, timeout và cancellation.
- Queue wait hoặc limiter wait nằm trong deadline.
- Reject/limit response có mã và metric rõ ràng để caller xử lý.
- Một tenant hoặc endpoint không chiếm toàn bộ budget ngoài chính sách.
- Số thread, CPU, pool active và downstream in-flight nằm trong giới hạn.
- Tăng replica không làm tổng concurrency vượt ngân sách dùng chung.

## 9. Kiểm thử phối hợp giữa queue, pool, buffer và concurrency

Các giới hạn riêng lẻ có thể đều đạt nhưng hệ thống tổng thể vẫn thất bại do chúng xếp nối tiếp nhau. Ví dụ, request vào queue, lấy worker, lấy database connection, tạo buffer rồi gọi downstream. Nếu mỗi tầng giữ tài nguyên trong khi chờ tầng sau, hệ thống có thể giữ nhiều tài nguyên cùng lúc.

### 9.1. Vẽ đường đi và thời gian giữ tài nguyên

Mô tả một request hoặc task qua từng giai đoạn:

1. Đến ingress và xin concurrency permit.
2. Chờ trong request queue nếu limiter đã đạt ngưỡng.
3. Lấy worker hoặc executor slot.
4. Mượn connection từ pool.
5. Cấp phát buffer để đọc/ghi payload.
6. Gọi downstream và chờ kết quả.
7. Trả connection, buffer, worker và permit.
8. Ghi kết quả hoặc đưa vào retry queue nếu được phép.

Với mỗi bước, ghi tài nguyên được lấy, thời điểm lấy, thời điểm trả, timeout và metric. Kiểm tra xem một bước chờ có giữ tài nguyên của bước trước hay không. Ví dụ, request giữ worker trong khi chờ connection có thể làm worker pool bão hòa ngay cả khi CPU thấp.

### 9.2. Tìm điểm nghẽn đầu tiên

Trong một bài ramp test, quan sát thời điểm từng chỉ số bắt đầu đổi hướng:

- Pool acquire wait tăng trước khi queue depth tăng: pool có thể là điểm nghẽn đầu tiên.
- Executor queue tăng trong khi worker active bằng max: service rate của worker không theo kịp.
- Buffer bytes tăng cùng consumer lag: consumer hoặc downstream chậm.
- In-flight tăng nhưng throughput không tăng: concurrency đang tạo thêm công việc chờ.
- CPU throttling tăng trước latency: quota CPU có thể giới hạn service rate.
- Retry rate tăng sau timeout: retry có thể khuếch đại điểm nghẽn ban đầu.

Thứ tự xuất hiện là bằng chứng quan trọng. Không kết luận queue là nguyên nhân chỉ vì queue đầy nếu queue đầy sau khi database đã chậm trước đó.

### 9.3. Tránh deadlock do thứ tự giữ tài nguyên

Một tình huống nguy hiểm là request giữ một permit hoặc worker trong khi chờ queue/connection, còn tác vụ cần tài nguyên đó lại không thể chạy vì chính limiter đã bị giữ hết. Kiểm tra:

- Có giữ lock khi block enqueue hoặc chờ pool không?
- Có giữ connection khi gọi một dependency khác cần connection cùng pool không?
- Callback/cancellation có thể chạy trên executor đang bị bão hòa không?
- Retry có chạy trên cùng pool đã đầy không?
- Tác vụ cleanup có cần worker hoặc permit đã bị giữ hết không?

Kiểm thử phải có timeout và điều kiện abort. Không chạy kịch bản có nguy cơ deadlock không giới hạn trên production.

## 10. Thiết kế bộ kiểm thử có thể lặp lại

### 10.1. Chuẩn bị

- Chốt phiên bản ứng dụng, JVM, container image và cấu hình.
- Xác nhận test data và payload đại diện.
- Xác định số replica tối thiểu, tối đa và autoscaling policy.
- Kiểm tra dashboard/metrics cho từng queue, pool, buffer và limiter.
- Đồng bộ timestamp giữa load generator, ứng dụng và dependency.
- Đặt ngưỡng abort cho error rate, latency, memory, CPU throttling và downstream.
- Ghi baseline trước khi tạo tải.
- Xác nhận môi trường test được phép tạo burst và dependency không ảnh hưởng khách hàng thật.

### 10.2. Ma trận kiểm thử

| ID | Kịch bản | Biến thay đổi | Kết quả cần xác nhận |
|---|---|---|---|
| Q-01 | Queue ramp | Arrival rate | Queue depth, queue age và overflow đúng |
| Q-02 | Queue recovery | Arrival rate giảm | Backlog rút trong budget |
| Q-03 | Queue payload | Payload size | Byte cap và memory cap đúng |
| P-01 | Pool saturation | Số request cần connection | Active, pending và acquire timeout đúng |
| P-02 | Slow dependency | Query/response time | Hold time và pool wait phản ứng đúng |
| P-03 | Scale-out | Replica count | Tổng connection không vượt downstream budget |
| B-01 | Buffer growth | Payload và concurrency | Buffer bytes nằm trong budget |
| B-02 | Slow consumer | Consumer rate | Backpressure và release đúng |
| B-03 | Cancellation | Timeout/disconnect | Buffer được giải phóng |
| C-01 | Concurrency ramp | Arrival rate | In-flight không vượt limit |
| C-02 | Fan-out | Số call mỗi request | Per-dependency budget được giữ |
| C-03 | Permit lifecycle | Exception/cancel | Không rò rỉ permit |
| X-01 | Combined saturation | Nhiều biến cùng tăng theo profile | Tìm bottleneck đầu tiên và bảo vệ tầng sau |
| X-02 | Soak | Tải ổn định kéo dài | Không có backlog hoặc memory drift |

Không nhất thiết chạy tất cả trong một lần. Mỗi case nên có mục tiêu, giả thuyết, biến thay đổi, điều kiện dừng và kết quả mong đợi riêng. Sau khi kiểm tra từng giới hạn, chạy combined test để xác nhận tương tác.

### 10.3. Pseudocode cho một kịch bản arrival-rate

Ví dụ logic load generator theo arrival rate cố định; cú pháp cụ thể phụ thuộc công cụ:

~~~text
rate = 400 requests_per_second
duration = 10 minutes
max_in_flight = 1000

for each scheduled arrival:
    if in_flight >= max_in_flight:
        record_generator_limit
        continue

    start request asynchronously
    increment in_flight

    on completion:
        record latency, status, queue/acquire wait
        decrement in_flight

record actual_arrival_rate
record completed_rate
record dropped_by_generator
record in_flight_over_time
~~~

Load generator phải đủ năng lực để tạo tải. Nếu chính generator bị giới hạn CPU, socket, file descriptor hoặc số kết nối, bài test có thể báo sai rằng service đã đạt capacity. Ghi actual arrival rate và dropped_by_generator để phân biệt lỗi generator với lỗi ứng dụng.

### 10.4. Ví dụ cấu hình ngân sách kiểm thử

Đây là mẫu để diễn đạt budget trong tài liệu test; các giá trị phải được thay bằng số liệu của dịch vụ:

~~~yaml
load_test:
  profile:
    arrival_rate_per_second: 400
    duration: 10m
    ramp_step_per_second: 50
  concurrency:
    service_max_in_flight: 120
    dependency_max_in_flight: 48
    executor_workers_per_instance: 32
    max_replicas: 3
  queue:
    scope: service_total
    max_items: 800
    max_bytes: 67108864
    max_wait: 2s
    overflow_policy: reject
  connection_pool:
    per_instance_max: 16
    max_replicas: 3
    background_connections: 0
    total_budget: 48
    acquire_timeout: 500ms
  buffer:
    scope: service_total
    max_bytes: 134217728
    release_after_cancel: true
  acceptance:
    request_deadline: 4s
    queue_wait_p99: 2s
    acquire_wait_p99: 500ms
    error_rate_max: 0.01
~~~

Mẫu này chỉ minh họa cấu trúc. Các giá trị cần nhất quán: dependency_max_in_flight không được vượt tổng connection budget; per_instance_max nhân max_replicas phải nằm trong ngân sách database; queue byte cap và buffer cap phải nằm trong memory budget; timeout ở từng tầng phải nằm trong request deadline.

## 11. Thu thập và đọc metrics

### 11.1. Metrics tối thiểu

| Nhóm | Metrics |
|---|---|
| Load generator | Actual arrival rate, completed rate, in-flight, dropped request, latency histogram |
| Service | Throughput, error rate, p50/p95/p99, timeout, cancellation |
| Queue | Depth, capacity, bytes, oldest age, enqueue/dequeue rate, rejected/dropped |
| Pool | Active, idle, pending, acquire latency, hold time, timeout, creation/close |
| Buffer | Allocated/in-use/reserved bytes, buffer count, allocation/release, pool hit/miss |
| Concurrency | In-flight, permits used/available, wait, rejected, active workers |
| JVM | Heap used/committed/max, GC pause/time, allocation rate, thread count |
| Container | CPU usage/throttling, memory.current/max, OOM events, pids.current/max |
| Dependency | Latency, active session/connection, error, queue/lock, saturation |

Gắn nhãn theo service, version, replica, endpoint hoặc pool name ở mức cardinality có kiểm soát. Tránh gắn request ID, user ID hoặc key có độ cardinality rất cao vào metric.

### 11.2. Tính tốc độ và tỷ lệ đúng cách

Với counter, dùng rate hoặc delta theo thời gian thay vì đọc giá trị tuyệt đối. Khi process restart, counter reset; tách các đoạn dữ liệu qua restart. Với gauge, dùng giá trị theo thời gian và histogram để hiểu phân bố.

Một bộ metric cần cho thấy cả số lượng và thời gian. Queue depth 500 không đủ nếu không biết phần tử cũ nhất đã chờ 10 ms hay 30 giây. Pool active 40 không đủ nếu không biết request phải chờ acquire bao lâu. Buffer count 1.000 không đủ nếu payload có kích thước khác nhau.

### 11.3. Dashboard theo thời gian

Trên cùng một trục thời gian, hiển thị:

- Actual arrival rate và completed rate.
- In-flight và concurrency limit.
- Queue depth, capacity và oldest item age.
- Pool active/max, pending và acquire p99.
- Buffer bytes in-use và budget.
- CPU, throttling, heap, direct memory và cgroup memory.
- Error rate, timeout, retry và latency p99.
- Các mốc thay đổi tải, scale replica, cấu hình và fault injection.

Dashboard đồng bộ giúp nhìn ra chỉ số nào đổi trước. Đánh dấu chính xác thời điểm tăng tải, giảm tải, bật fault và phục hồi.

## 12. Tiêu chí pass/fail và điều kiện dừng

Đặt tiêu chí trước khi chạy để tránh diễn giải kết quả theo cảm tính sau khi thấy biểu đồ.

### 12.1. Tiêu chí pass

Một bài test chỉ đạt khi:

1. Giới hạn count/bytes/in-flight thực tế không vượt cấu hình.
2. Overflow, timeout, reject hoặc backpressure diễn ra đúng chính sách.
3. Queue wait, pool acquire wait và request latency nằm trong budget ở tải mục tiêu.
4. Downstream không vượt connection, CPU, session hoặc rate budget.
5. Heap, direct memory, RSS và container memory có headroom theo yêu cầu.
6. Sau khi giảm tải, queue, buffer, permit và pool trở về trạng thái nền.
7. Không có retry storm, permit leak, connection leak hoặc buffer leak.
8. Kết quả lặp lại được trong các lần chạy tương đương.

Một lần chạy đạt không chứng minh mọi điều kiện đều đạt. Phải ghi rõ profile, thời gian, replica count, payload và dependency behavior.

### 12.2. Điều kiện abort

Dừng hoặc giảm tải ngay khi có một trong các điều kiện đã được xác định trước:

- Error rate hoặc latency vượt ngưỡng an toàn.
- Container tiến sát memory limit hoặc xuất hiện OOM event.
- CPU throttling kéo dài làm ảnh hưởng workload khác.
- Database/session/connection đạt giới hạn an toàn.
- Queue hoặc buffer tăng nhanh hơn khả năng thu hồi.
- Retry hoặc reconnect tăng bất thường.
- Load generator không còn tạo được arrival rate đã định.
- Bài test ảnh hưởng hệ thống ngoài phạm vi cho phép.

Ngưỡng cụ thể phụ thuộc SLO và môi trường. Người điều phối test phải có quyền dừng và biết cách giảm tải. Không đợi đến khi process crash mới kết luận đã tìm thấy capacity.

### 12.3. Định nghĩa kết quả

| Kết quả | Ý nghĩa |
|---|---|
| PASS | Đạt mọi acceptance criteria ở profile đã định |
| PASS WITH LIMIT | Đạt trong một phạm vi tải/cấu hình được ghi rõ |
| FAIL | Vi phạm một hoặc nhiều budget hoặc hành vi overflow sai |
| INVALID | Load generator, telemetry hoặc dependency không đáp ứng điều kiện đo |
| ABORTED | Dừng theo safety threshold trước khi hoàn thành |

INVALID và ABORTED không được báo cáo như một lần test thành công. Nếu generator không tạo đủ tải, phải sửa điều kiện đo rồi chạy lại.

## 13. Ví dụ tổng hợp: queue, worker và database pool

Giả sử một service nhận 600 task/giây. Mỗi task cần một worker và có giai đoạn gọi database. Load test đo được:

- Mỗi worker hoàn tất trung bình 50 task/giây khi không bị downstream giới hạn.
- Executor có 10 worker, nên service rate lý thuyết là 500 task/giây.
- Queue capacity là 2.000 task.
- Mỗi task giữ database connection trung bình 0,01 giây khi database khỏe.
- Database budget cho service là 4 kết nối.

### 13.1. Dự đoán trước khi test

Năng lực worker lý thuyết:

\[
\mu = 10 \times 50 = 500 \text{ task/s}
\]

Với 4 kết nối và thời gian giữ connection trung bình 0,01 giây, năng lực lý thuyết của pool/database là:

\[
\mu_{db} = \frac{4}{0.01} = 400 \text{ task/s}
\]

Năng lực hữu hiệu là mức thấp hơn giữa worker và pool/database, tức khoảng 400 task/giây theo giả định của ví dụ. Tốc độ đến vượt năng lực:

\[
600 - 400 = 200 \text{ task/s}
\]

Queue 2.000 phần tử có thể đầy sau khoảng:

\[
2000 / 200 = 10 \text{ s}
\]

Nhu cầu connection trung bình ở 600 task/giây:

\[
C_{avg} = 600 \times 0.01 = 6
\]

Nhu cầu trung bình ước tính 6 kết nối vượt budget 4. Với một truy vấn cho mỗi task và thời gian giữ connection 0,01 giây, bốn kết nối có năng lực lý thuyết khoảng 400 truy vấn/giây. Vì vậy pool/database là điểm giới hạn trước worker trong profile này. Đo active, pending, acquire wait và completed rate để xác nhận giả định; năng lực thực tế còn phụ thuộc khả năng xử lý truy vấn của database.

### 13.2. Chạy test và diễn giải

1. Chạy baseline 200 task/giây; xác nhận queue gần 0, worker active phù hợp và pool không pending.
2. Tăng lên 450 task/giây; xác nhận pool gần bão hòa, pending/acquire wait bắt đầu tăng và queue không ổn định nếu arrival vượt 400 task/giây.
3. Tăng lên 600 task/giây; đo queue growth và worker completed rate.
4. Theo dõi pool active, pending, acquire wait và database latency để xác định pool có phải bottleneck đầu tiên.
5. Khi queue gần 2.000, xác nhận reject policy; không chờ memory tăng đến ngưỡng nguy hiểm.
6. Hạ tải xuống 300 task/giây; nếu service rate duy trì khoảng 400 task/giây, backlog rút khoảng 100 task/giây; đo thời gian queue trở về nền.
7. Lặp lại với database latency tăng có kiểm soát để xác nhận concurrency/pool limiter bảo vệ dependency.

Nếu queue tăng ở 600 task/giây nhưng pool active thấp và worker luôn bận, executor/worker capacity là điểm nghẽn. Nếu worker rảnh nhưng pending connection tăng, pool hoặc database là điểm nghẽn. Nếu buffer bytes tăng dù queue depth ổn định, payload hoặc vòng đời buffer cần được điều tra riêng.

### 13.3. Thay đổi và kiểm chứng lại

Không tăng worker, queue và pool cùng lúc. Mỗi thay đổi cần có dự đoán:

- Tăng worker: completed rate có tăng không, CPU và database có chịu được không?
- Giảm queue: reject có xuất hiện sớm hơn nhưng queue wait và memory có giảm không?
- Giảm payload hoặc batch size: buffer bytes và latency có cải thiện không?
- Giới hạn concurrency: downstream có ổn định hơn, reject có nằm trong chính sách không?
- Tăng replica: tổng pool/concurrency có vượt ngân sách toàn hệ thống không?

Sau mỗi thay đổi, chạy lại profile giống nhau và so sánh cùng các chỉ số. Ghi cả throughput, latency, reject, resource usage và thời gian recovery.

## 14. Báo cáo kết quả kiểm chứng

Báo cáo phải giúp người khác tái tạo được phép đo và hiểu giới hạn đã chứng minh.

~~~text
TEST ID:
Service / version / commit:
JVM / container image:
Environment / node / replica count:
Ngày giờ và timezone:
Người thực hiện:

Mục tiêu:
Giả thuyết:
Profile tải (arrival rate, duration, payload, mix):
Load generator và actual arrival rate:
Dependency behavior / fault injection:

Queue:
  capacity count / bytes:
  overflow policy:
  max depth / max bytes:
  queue wait p95 / p99:
  rejected / dropped:
  recovery time:

Connection pool:
  max per replica / max replicas:
  total connection budget:
  active / idle / pending:
  acquire wait p95 / p99:
  hold time:
  timeout / leak:

Buffer:
  budget bytes:
  max in-use / reserved:
  allocation / release:
  memory after recovery:

Concurrency / executor:
  max in-flight:
  active workers:
  queue wait:
  rejected:
  permit lifecycle:

JVM / container:
  heap / GC:
  direct memory / RSS:
  CPU / throttling:
  memory limit / OOM events:
  thread / PID:

Acceptance criteria:
Observed results:
PASS / PASS WITH LIMIT / FAIL / INVALID / ABORTED:
Bottleneck đầu tiên:
Evidence links / dashboard:
Thay đổi trong test:
Giới hạn chưa kiểm chứng:
Hành động tiếp theo / owner / deadline:
~~~

Báo cáo phải phân biệt kết quả đo được và suy luận. Nếu không có metric buffer bytes, không thể khẳng định buffer nằm trong memory budget chỉ từ queue depth. Nếu test chỉ chạy một replica, không thể khẳng định tổng pool an toàn khi autoscaling lên nhiều replica.

## 15. Những lỗi thường gặp khi xác minh budget

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn queue size | Bỏ sót queue age và payload lớn | Đo count, bytes và oldest age |
| Chỉ test một replica | Bỏ sót tổng connection/concurrency | Test đến N_max và tính budget toàn dịch vụ |
| Dùng closed workload mà không ghi actual rate | Tải tự giảm khi hệ thống chậm | Dùng open workload hoặc ghi tốc độ gửi thực tế |
| Chỉ đo throughput | Không thấy latency và backlog tăng | Ghép latency histogram, queue depth và completed rate |
| Queue quá lớn để tránh reject | Giữ request quá lâu và chiếm memory | Tính queue từ wait budget và memory budget |
| Tăng pool khi database chậm | Làm downstream quá tải hơn | Đo hold time, DB capacity và active session |
| Không test cancellation | Permit, connection hoặc buffer bị giữ | Test success, exception, timeout và cancel |
| Không chạy soak | Bỏ sót leak và memory drift | Giữ tải đủ lâu và theo dõi xu hướng |
| Bỏ qua generator limit | Kết luận sai về capacity service | Theo dõi CPU/socket/in-flight của generator |
| Không test recovery | Không biết backlog và resource có được trả | Đo thời gian rút queue và release |
| Thay nhiều thông số cùng lúc | Không xác định được nguyên nhân cải thiện | Thay đổi có kiểm soát và chạy lại profile |
| Chỉ test mức trung bình | Bỏ sót burst và tail latency | Test spike, payload lớn và p95/p99 |

## 16. Checklist trước khi chấp nhận giới hạn

- [ ] Đã xác định giới hạn count và byte cho từng queue/buffer.
- [ ] Đã tính tổng pool/concurrency qua số replica tối đa.
- [ ] Đã trừ phần tài nguyên dành cho client khác và tác vụ nền.
- [ ] Đã xác định queue wait, acquire wait và request deadline.
- [ ] Đã chọn open/closed workload phù hợp và đo actual arrival rate.
- [ ] Đã chạy baseline, ramp, spike, stress, soak và recovery theo phạm vi cần thiết.
- [ ] Đã kích hoạt overflow, reject, backpressure và timeout để kiểm tra hành vi.
- [ ] Đã thử payload lớn, downstream chậm, cancellation và lỗi.
- [ ] Đã đo queue age, pool wait, buffer bytes, in-flight và resource usage.
- [ ] Đã xác nhận không có leak connection, buffer hoặc concurrency permit.
- [ ] Đã xác nhận backlog rút và tài nguyên trở về nền sau giảm tải.
- [ ] Đã ghi pass/fail, giới hạn đã chứng minh, profile và bằng chứng.
- [ ] Đã có owner cho mọi budget chưa được kiểm chứng.

Một giới hạn chỉ được coi là đã xác minh khi bài test tạo được điều kiện chạm giới hạn, quan sát được hành vi đúng tại điểm bão hòa và chứng minh được hệ thống phục hồi sau khi tải giảm. Queue, pool, buffer và concurrency phải được đánh giá cùng nhau theo ngân sách của toàn dịch vụ và dependency, vì một giới hạn cục bộ có thể chuyển áp lực sang tầng kế tiếp.
