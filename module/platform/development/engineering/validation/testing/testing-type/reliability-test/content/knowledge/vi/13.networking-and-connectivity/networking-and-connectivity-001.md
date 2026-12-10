# Độ trễ, jitter, mất gói và giới hạn băng thông

Chất lượng kết nối mạng ảnh hưởng trực tiếp đến khả năng đáp ứng của dịch vụ. Một dependency có thể vẫn hoạt động nhưng phản hồi chậm, thời gian phản hồi dao động, một phần packet bị mất hoặc đường truyền không đủ băng thông cho tải hiện tại. Các vấn đề này làm tăng latency, timeout, retry và backlog; khi nhiều thành phần cùng phụ thuộc vào một đường mạng, sự suy giảm có thể lan thành sự cố diện rộng.

Kiểm thử độ tin cậy cần tạo và đo riêng từng dạng suy giảm để biết dịch vụ phản ứng ra sao. Bài học này tập trung vào độ trễ (latency), độ dao động trễ (jitter), mất gói (packet loss) và giới hạn băng thông (bandwidth constraint), đồng thời liên hệ với mất kết nối và phân vùng mạng. Mục tiêu là xây dựng kịch bản có thể tái lập, đo từ góc nhìn client và server, xác minh SLI/SLO, retry, timeout, circuit breaker, failover và tính đúng đắn dữ liệu.

## 1. Bốn đặc tính mạng cần phân biệt

### 1.1. Latency — thời gian truyền và phản hồi

Latency là thời gian cần để dữ liệu đi qua một đường truyền hoặc để một thao tác hoàn tất. Trong ứng dụng, cần phân biệt:

- **One-way delay:** thời gian packet đi từ nguồn đến đích. Muốn đo chính xác thường cần đồng bộ đồng hồ giữa hai đầu.
- **Round-trip time (RTT):** thời gian từ lúc gửi đến lúc nhận phản hồi. RTT thường dễ đo hơn vì chỉ cần đồng hồ ở một đầu.
- **Network latency:** phần thời gian do truyền và xử lý ở các thiết bị mạng.
- **Application response time:** tổng thời gian ứng dụng xử lý, bao gồm network, queue, CPU, dependency và serialization.

Một request API có thể mất 300 ms dù RTT giữa hai service chỉ 20 ms, vì phần còn lại nằm ở hàng đợi hoặc xử lý phía server. Ngược lại, một request rất nhẹ vẫn có thể chậm nếu RTT cao hoặc phải đi qua nhiều chặng.

Latency thường được báo cáo bằng phân vị như p50, p95 và p99. Trung bình có thể che khuất một nhóm nhỏ request rất chậm. Với kiểm thử độ tin cậy, p95/p99 thường quan trọng vì timeout và trải nghiệm kém thường tập trung ở đuôi phân bố.

### 1.2. Jitter — độ dao động của độ trễ

Jitter mô tả sự thay đổi latency hoặc thời gian đến giữa các packet liên tiếp. Cách định nghĩa và tính toán phụ thuộc giao thức và công cụ. Trong thực tế, có thể theo dõi:

- Chênh lệch RTT giữa các lần đo liên tiếp.
- Độ lệch chuẩn hoặc phân vị của latency trong một cửa sổ.
- Biến thiên thời gian giữa các packet đến (inter-arrival variation).
- Jitter theo định nghĩa của giao thức media/real-time đang sử dụng.

Hai đường mạng có RTT trung bình 40 ms nhưng hành vi khác nhau: đường thứ nhất ổn định quanh 40 ms; đường thứ hai dao động từ 10 ms đến 200 ms. Đường thứ hai có jitter cao, có thể gây khó cho hệ thống thời gian thực, làm buffer phải tăng hoặc khiến deadline của request bị vượt không dự đoán được.

Jitter đặc biệt quan trọng với thoại, video, game, streaming, telemetry thời gian thực và các luồng cần xử lý theo thứ tự. Với API thông thường, jitter có thể biểu hiện qua p99 latency tăng dù median vẫn ổn định.

### 1.3. Packet loss — mất gói

Packet loss xảy ra khi packet được gửi nhưng không đến đích hoặc không được nhận diện hợp lệ. Nguyên nhân có thể là:

- Congestion làm queue trên router, switch hoặc network interface đầy.
- Lỗi vật lý, nhiễu hoặc chất lượng đường truyền.
- MTU không tương thích hoặc vấn đề fragmentation.
- Firewall, ACL hoặc thiết bị trung gian loại packet.
- Network interface hoặc kernel không xử lý kịp packet.
- Route thay đổi hoặc một phần mạng mất kết nối.

Với TCP, mất packet thường dẫn đến retransmission, làm tăng RTT hiệu dụng và có thể giảm tốc độ truyền. Với UDP, packet loss thường được ứng dụng hoặc giao thức tầng trên tự xử lý nếu cần; nếu không, dữ liệu có thể bị thiếu. Vì vậy, cùng một tỷ lệ packet loss có thể gây tác động khác nhau tùy giao thức và loại workload.

Không đồng nhất packet loss với request error rate. TCP có thể retransmit thành công nên request vẫn hoàn tất nhưng chậm hơn. Ngược lại, một request có thể thất bại do timeout ở ứng dụng dù số packet loss đo được thấp.

### 1.4. Bandwidth — giới hạn tốc độ truyền

Bandwidth là năng lực truyền dữ liệu tối đa của một đường truyền trong điều kiện nhất định, thường được biểu diễn bằng bit/giây. Throughput là tốc độ dữ liệu thực tế được truyền; goodput là tốc độ dữ liệu hữu ích của ứng dụng sau khi loại overhead và retransmission.

Ví dụ, một link 100 Mbit/s không có nghĩa ứng dụng luôn nhận được 100 Mbit/s payload. Phần dung lượng còn bị chia sẻ bởi nhiều luồng, protocol overhead, retransmission, mã hóa và các hoạt động khác. Nếu nhiều dịch vụ cùng sử dụng một link, throughput của từng dịch vụ còn phụ thuộc cách chia sẻ và congestion control.

Khi bandwidth bị giới hạn:

- Transfer lớn mất nhiều thời gian hơn.
- Queue trên thiết bị mạng có thể tăng.
- RTT có thể tăng do queueing (bufferbloat).
- TCP giảm tốc độ khi phát hiện congestion hoặc loss.
- Retry có thể tiêu thụ thêm băng thông.
- Các luồng nhỏ, cần độ trễ thấp có thể bị ảnh hưởng bởi luồng lớn.

Bandwidth constraint không nhất thiết làm packet loss ngay lập tức. Một đường truyền có thể giữ packet trong queue, làm latency tăng trước khi queue đầy và bắt đầu drop.

## 2. Các đặc tính mạng tương tác với nhau

Latency, jitter, loss và bandwidth thường không xuất hiện riêng lẻ. Ví dụ:

1. Bandwidth bị giới hạn trong khi tải tăng.
2. Queue trên thiết bị mạng dài ra, làm RTT tăng.
3. Queue đầy, packet bắt đầu bị drop.
4. TCP retransmit và giảm congestion window.
5. Throughput giảm, thời gian truyền kéo dài và jitter tăng.
6. Ứng dụng chạm timeout, retry thêm request và tạo tải mới.

Đây là vòng lặp khuếch đại: retry làm tăng lưu lượng đúng lúc mạng đã thiếu năng lực. Nếu nhiều tầng cùng retry, một sự cố mạng nhỏ có thể gây retry storm và làm dependency quá tải sau khi đường truyền đã bắt đầu phục hồi.

Mất kết nối hoặc network partition là trường hợp nghiêm trọng hơn: một phần hoặc toàn bộ đường truyền không còn khả dụng. Tuy nhiên, partition cũng có thể không đối xứng. Service A có thể gọi được B nhưng B không gọi ngược được A; một vùng có thể truy cập database nhưng không truy cập được identity provider. Kiểm thử phải xác định hướng lưu lượng và dependency cụ thể bị ảnh hưởng.

## 3. Đo lường từ đúng góc nhìn

### 3.1. Đo ở client và server

Để phân biệt network delay với application processing time, cần quan sát cả hai đầu:

- Client ghi thời điểm bắt đầu, kết thúc, timeout và kết quả request.
- Server ghi thời điểm nhận request, bắt đầu xử lý, gọi dependency và gửi response.
- Network probe đo RTT, loss và đường đi nếu có thể.
- Telemetry ở proxy/load balancer cho biết queue, connection, reset và upstream latency.
- Dependency ghi thời gian nhận request và thời gian trả kết quả.

Đồng bộ đồng hồ giúp đối chiếu sự kiện giữa nhiều máy. Nếu không thể đảm bảo đồng bộ đủ tốt, dùng RTT hoặc duration được đo trong cùng tiến trình để tránh suy luận sai từ timestamp lệch.

### 3.2. Chỉ số cần thu thập

| Nhóm | Chỉ số |
|---|---|
| Latency | RTT, one-way delay nếu đáng tin cậy, request duration, p50/p95/p99 |
| Jitter | Độ biến thiên RTT, inter-arrival variation, phân bố latency theo cửa sổ |
| Packet | Packet loss, retransmission, duplicate, out-of-order và connection reset |
| Bandwidth | Link capacity, throughput, goodput, bytes in/out và utilization |
| Queue | Queue depth, queueing delay, drops, buffer occupancy |
| Transport | TCP handshake time, retransmission timeout, congestion window nếu có |
| Ứng dụng | Timeout, retry, error rate, in-flight requests và connection pool |
| Dependency | Upstream latency, quota, availability và lỗi theo endpoint |
| Người dùng | Request success rate, thao tác nghiệp vụ hoàn tất và SLO |

Không phải môi trường nào cũng cung cấp tất cả metric. Ghi rõ nguồn đo, đơn vị, chu kỳ lấy mẫu và giới hạn. Ví dụ, packet loss từ một probe ICMP không nhất thiết đại diện cho lưu lượng TCP/UDP của ứng dụng; một firewall có thể xử lý ICMP khác với traffic API.

### 3.3. Phân biệt network delay với server delay

Nếu client đo request duration 500 ms nhưng server xử lý trong 80 ms, phần chênh lệch có thể nằm ở network, proxy, queue trước server hoặc thời gian chờ trước khi server ghi nhận request. Cần thêm timestamp ở gateway và dependency để chia nhỏ đường đi.

Không lấy phép trừ hai đồng hồ khác máy nếu chưa biết sai số đồng bộ. Dùng trace span duration, RTT hoặc timestamp được đồng bộ có độ chính xác phù hợp.

## 4. Xây dựng baseline trước khi tạo lỗi

Baseline cho biết hành vi bình thường của đường mạng và ứng dụng. Trước fault injection:

1. Chọn workload đại diện: request nhỏ/lớn, đọc/ghi, streaming hoặc giao thức thời gian thực.
2. Ghi route, vùng, instance, dependency, giao thức và kích thước payload.
3. Đo latency p50/p95/p99, RTT, jitter, loss, throughput và goodput.
4. Ghi timeout, retry, connection reuse và số request đồng thời.
5. Kiểm tra máy tạo tải không bị giới hạn CPU, network hoặc file descriptor.
6. Lặp lại đủ để hiểu biến động tự nhiên theo thời gian.

Baseline phải được đo trên cùng đường đi dự kiến dùng khi tạo fault. Nếu bình thường traffic đi qua load balancer nhưng thử nghiệm bỏ qua load balancer, kết quả không đại diện cho người dùng.

Nên phân biệt baseline ở tải thấp với baseline ở tải gần capacity. Một đường truyền có thể ổn định khi chỉ có 10 request/giây nhưng xuất hiện bufferbloat hoặc loss khi truyền dữ liệu lớn ở mức tải cao.

## 5. Thiết kế fault injection cho từng đặc tính

### 5.1. Tăng latency

Mục tiêu là xác minh ứng dụng phản ứng khi dependency hoặc network path chậm hơn bình thường.

Thiết kế:

- Chèn độ trễ cố định để kiểm tra timeout và deadline.
- Chèn độ trễ ngẫu nhiên để kiểm tra phân bố latency.
- Chỉ làm chậm một hướng nếu công cụ hỗ trợ, nhằm kiểm tra bất đối xứng.
- Tăng dần độ trễ qua nhiều mức, giữ mỗi mức đủ lâu để đo.
- Chạy cả request nhỏ và request có nhiều dependency call.

Kỳ vọng:

- Timeout được áp dụng đúng ở từng lớp.
- Deadline được truyền xuống dependency và không bị reset tùy tiện.
- Worker và connection không bị giữ vô hạn.
- Retry có giới hạn và backoff.
- Circuit breaker mở khi slow-call đạt chính sách.
- SLI và fallback phản ánh đúng kết quả.

### 5.2. Tăng jitter

Mục tiêu là kiểm tra hệ thống khi latency dao động mạnh nhưng trung bình chưa chắc tăng nhiều.

Thiết kế:

- Dùng phân bố delay có độ biến thiên rõ ràng.
- Giữ cùng RTT trung bình ở hai lượt nhưng thay đổi độ dao động để tách tác động jitter.
- Thử workload nhạy với thời gian như streaming hoặc request có deadline ngắn.
- Quan sát p95/p99 và độ trễ giữa các packet.

Kỳ vọng:

- Buffer hoặc cơ chế reorder hoạt động trong giới hạn.
- Request không bị timeout chỉ vì một số đợt trễ ngắn nếu deadline còn đủ.
- Luồng thời gian thực không tích lũy độ trễ vô hạn.
- Ứng dụng phát hiện và báo cáo chất lượng kết nối suy giảm.

### 5.3. Tạo packet loss

Mục tiêu là xác minh hành vi retransmission, timeout, retry và tính toàn vẹn dữ liệu khi packet bị mất.

Thiết kế:

- Tăng loss theo các mức thấp đến cao.
- Thử loss ngẫu nhiên và burst loss nếu công cụ hỗ trợ.
- Tách loss chiều request và chiều response khi cần.
- Chạy riêng TCP và UDP nếu hệ thống dùng cả hai.
- Theo dõi retransmission, RTT, goodput và application error.

Kỳ vọng:

- TCP retransmission có giới hạn thời gian và không làm request vượt deadline quá mức.
- UDP hoặc giao thức ứng dụng xử lý mất packet theo hợp đồng.
- Message hoặc giao dịch không bị mất âm thầm.
- Retry không tạo số lần gọi tăng ngoài ngân sách.
- Khi loss được gỡ, kết nối phục hồi và backlog được xử lý có kiểm soát.

### 5.4. Giới hạn bandwidth

Mục tiêu là xác minh ứng dụng khi đường truyền không đủ capacity cho lưu lượng hiện tại.

Thiết kế:

- Giới hạn băng thông ở một mức thấp hơn tải baseline.
- Chạy luồng nhỏ và luồng truyền dữ liệu lớn đồng thời.
- Tăng concurrency để quan sát queueing và fairness.
- Thử giới hạn theo chiều gửi, chiều nhận hoặc cả hai.
- Quan sát goodput, queue, RTT và packet drops.

Kỳ vọng:

- Luồng lớn không chiếm toàn bộ năng lực nếu hệ thống có chính sách ưu tiên.
- Queue và buffer có giới hạn.
- Timeout và backpressure hoạt động.
- Dịch vụ giảm tải hoặc từ chối công việc phù hợp khi không thể đáp ứng.
- Không có retry storm làm tăng thêm lưu lượng.

### 5.5. Mất kết nối và network partition

Mục tiêu là kiểm tra khi đường truyền bị cắt hoàn toàn hoặc chỉ một phần.

Thiết kế:

- Chặn kết nối đến một dependency thử nghiệm.
- Cắt một hướng lưu lượng để tạo partition bất đối xứng.
- Ngắt kết nối hiện hữu và thử kết nối mới riêng biệt.
- Làm mất DNS resolution hoặc thay đổi route trong môi trường kiểm thử.
- Phục hồi kết nối sau một khoảng thời gian đã định.

Kỳ vọng:

- Timeout kết thúc trong giới hạn.
- Circuit breaker và failover hoạt động đúng.
- Không có hai phía cùng ghi nếu kiến trúc yêu cầu single-writer.
- Request chưa rõ kết quả được xử lý qua idempotency hoặc reconciliation.
- Khi mạng phục hồi, connection pool và DNS cache được cập nhật đúng.

## 6. Ma trận kịch bản và tiêu chí

| Kịch bản | Tác động mong muốn | Bằng chứng chính |
|---|---|---|
| Latency cố định tăng | Request chậm nhưng có giới hạn | RTT, p99, timeout, deadline |
| Jitter tăng | Latency dao động, đuôi phân bố rộng hơn | RTT variation, p95/p99, inter-arrival |
| Packet loss tăng | Retransmission hoặc lỗi theo giao thức | Loss, retransmission, reset, goodput |
| Bandwidth giảm | Throughput bị giới hạn, queue tăng | Link utilization, goodput, queueing delay |
| Burst loss | Một số khoảng liên tiếp bị gián đoạn | Loss theo cửa sổ, timeout và recovery |
| Một chiều bị chặn | Kết nối bất đối xứng | Probe hai chiều, handshake và response |
| Dependency mất kết nối | Breaker mở hoặc failover | Breaker state, dependency calls, RTO |
| Mạng phục hồi | Traffic trở lại ổn định | Connection success, queue drain, SLI |

Mỗi lượt cần ghi giả thuyết, biến thay đổi, mức fault, thời gian, workload, tiêu chí đạt và điều kiện dừng. Nếu đồng thời tăng latency, loss và giảm bandwidth, sẽ khó xác định yếu tố nào gây ra kết quả.

## 7. Tác động đến TCP, UDP và giao thức ứng dụng

### 7.1. TCP

TCP cung cấp truyền dữ liệu có thứ tự và cơ chế retransmission. Khi packet mất, TCP có thể retransmit, giảm congestion window hoặc điều chỉnh tốc độ gửi. Vì vậy:

- Packet loss có thể làm throughput giảm ngay cả khi link bandwidth danh nghĩa không đổi.
- RTT cao làm tăng thời gian xác nhận và có thể ảnh hưởng throughput.
- Jitter có thể làm thời gian hoàn tất biến động.
- Một kết nối bị half-open hoặc blackhole có thể chỉ kết thúc sau timeout.
- Connection pool có thể giữ connection không còn hữu ích nếu health detection chậm.

Kiểm thử nên quan sát cả thời gian thiết lập kết nối, thời gian truyền dữ liệu và thời gian phát hiện kết nối hỏng.

### 7.2. UDP

UDP không tự bảo đảm retransmission, thứ tự hoặc delivery. Ứng dụng có thể xây dựng cơ chế riêng hoặc chấp nhận mất một phần dữ liệu. Vì vậy, tiêu chí cần dựa trên hợp đồng của giao thức:

- Media stream có thể che giấu một số packet loss bằng concealment.
- Telemetry có thể chấp nhận mất mẫu trong giới hạn.
- Giao thức nghiệp vụ trên UDP có thể cần sequence number, acknowledgment và retry.

Không áp dụng tiêu chí “mọi packet phải đến” cho mọi workload. Cần xác định mức loss cho phép và tác động nghiệp vụ.

### 7.3. HTTP, RPC và service-to-service

HTTP/RPC thường chạy trên TCP hoặc transport khác. Ứng dụng cần timeout theo toàn request, timeout từng dependency, retry budget, idempotency và circuit breaker.

Một request có thể gọi nhiều dependency tuần tự hoặc song song. Nếu gọi tuần tự ba dependency, latency tổng có thể tích lũy; nếu gọi song song, request có thể chờ dependency chậm nhất. Kiểm thử cần dùng trace để xác định dependency nào chi phối p99.

## 8. Bufferbloat, queueing và giới hạn năng lực

Khi thiết bị mạng giữ quá nhiều packet trong buffer, packet không bị drop nhưng phải chờ lâu. Hiện tượng này thường gọi là bufferbloat. Nó có thể làm RTT tăng mạnh dưới tải dù packet loss vẫn thấp.

Các dấu hiệu:

- RTT khi idle thấp nhưng tăng mạnh khi upload/download.
- Throughput vẫn cao nhưng tương tác nhỏ trở nên chậm.
- Queueing delay tăng cùng buffer occupancy.
- Latency giảm trở lại khi tải truyền dữ liệu lớn kết thúc.

Kiểm thử nên đo RTT cả khi idle và khi link bão hòa. Không chỉ đánh giá bandwidth đạt bao nhiêu Mbit/s; cần kiểm tra latency của request nhỏ trong khi luồng lớn chiếm băng thông.

Queueing cũng xuất hiện ở application gateway, proxy và connection pool. Nếu chỉ đo ở network interface, có thể bỏ sót thời gian chờ trong các lớp phía trên. Trace và metric queue giúp phân biệt các điểm này.

## 9. Timeout, retry, circuit breaker và backpressure

### 9.1. Timeout theo ngân sách

Một request tổng thể có deadline. Các lời gọi con phải chia sẻ ngân sách thời gian còn lại. Nếu mỗi dependency được cấp timeout dài hơn deadline tổng, request có thể tiếp tục xử lý sau khi caller đã bỏ cuộc.

Ví dụ, API có deadline 2 giây và gọi hai dependency tuần tự. Nếu dependency đầu mất 1,5 giây, dependency thứ hai không nên được cấp thêm 2 giây. Cần truyền thời gian còn lại hoặc deadline tuyệt đối theo cơ chế đáng tin cậy.

### 9.2. Retry có giới hạn

Retry có thể giúp vượt qua lỗi ngắn, nhưng khi loss hoặc latency kéo dài, retry tạo thêm lưu lượng. Chính sách nên có:

- Số lần thử tối đa.
- Backoff tăng dần và jitter.
- Retry budget theo request hoặc service.
- Chỉ retry lỗi có khả năng phục hồi.
- Idempotency cho thao tác ghi.
- Không retry đồng thời ở nhiều lớp mà không tính tổng số lần gọi.

### 9.3. Circuit breaker và backpressure

Circuit breaker chặn lời gọi đến dependency khi tỷ lệ lỗi hoặc slow-call đạt ngưỡng. Backpressure yêu cầu upstream giảm tốc độ hoặc chờ khi downstream không đủ năng lực. Load shedding từ chối phần công việc không thể xử lý an toàn.

Khi tạo fault mạng, kiểm tra cả ba cơ chế:

- Breaker có mở đúng khi dependency chậm hoặc mất kết nối không?
- Upstream có giảm tốc độ hoặc nhận phản hồi từ chối không?
- Queue có giới hạn và không tăng vô hạn không?
- Sau khi mạng phục hồi, probe và admission có mở lại từ từ không?

## 10. Quy trình thực hiện một chiến dịch kiểm thử mạng

**Bước 1 — Xác định mục tiêu.** Chọn dependency, loại workload, SLI/SLO và đặc tính mạng cần kiểm tra. Xác định liệu cần kiểm tra request API, stream, giao dịch hay failover.

**Bước 2 — Lập sơ đồ đường đi.** Ghi client, proxy, load balancer, gateway, service, dependency, DNS, route và vùng. Xác định chiều request/response và các điểm có thể tạo fault.

**Bước 3 — Thiết lập baseline.** Đo RTT, latency phân vị, jitter, loss, throughput/goodput, queue và application error ở các mức tải đại diện.

**Bước 4 — Chọn một biến fault.** Tăng latency, jitter, packet loss hoặc giới hạn bandwidth theo từng lượt. Nếu kiểm tra partition, ghi rõ hướng và endpoint bị ảnh hưởng.

**Bước 5 — Tăng mức có kiểm soát.** Bắt đầu ở mức nhẹ, tăng dần và giữ mỗi mức đủ lâu. Không vượt điều kiện dừng đã xác định.

**Bước 6 — Quan sát phản ứng.** Đối chiếu network metric với request success, p95/p99, timeout, retry, breaker, queue và tài nguyên.

**Bước 7 — Kiểm tra dữ liệu.** Đối soát request ghi, message, transaction và trạng thái chưa xác định. Xác minh retry không tạo tác dụng phụ trùng.

**Bước 8 — Gỡ fault và xác nhận phục hồi.** Kiểm tra đường truyền, kết nối mới, DNS, breaker, queue drain và SLI sau phục hồi.

**Bước 9 — Báo cáo.** Ghi cấu hình fault, phạm vi, thời gian, kết quả, giới hạn và bằng chứng. Nêu rõ điều gì đã được kiểm chứng và điều gì chưa.

## 11. Ví dụ: API gọi dịch vụ tồn kho qua đường mạng suy giảm

Một API đơn hàng gọi inventory service để giữ hàng. Baseline:

- RTT giữa hai service: 15 ms.
- Inventory response p99: 90 ms.
- API request p99: 180 ms.
- Success rate: 99,95%.
- Timeout dependency: 800 ms.
- Retry tối đa: một lần cho lỗi có thể phục hồi.

Thử nghiệm A: thêm 250 ms latency cho mỗi chiều. RTT tăng khoảng 500 ms cộng thời gian xử lý; API p99 tiến gần deadline. Cần xác minh timeout tổng không vượt ngân sách và request không giữ worker quá lâu.

Thử nghiệm B: thêm jitter với delay biến thiên. RTT trung bình có thể vẫn ở mức chấp nhận được nhưng p99 tăng mạnh. Kiểm tra phân vị, không chỉ nhìn trung bình; xác định request nào vượt deadline.

Thử nghiệm C: packet loss 2% trên đường thử. TCP retransmission có thể khiến response chậm mà không tạo lỗi HTTP ngay. Theo dõi retransmission, RTT, goodput và timeout ở ứng dụng.

Thử nghiệm D: giới hạn bandwidth xuống thấp hơn lưu lượng tổng. Một tác vụ đồng bộ dữ liệu lớn có thể làm request giữ hàng tồn kho bị chậm. Kiểm tra queueing delay, fairness và ưu tiên luồng giao dịch.

Thử nghiệm E: chặn hoàn toàn kết nối inventory. Breaker cần mở sau khi đạt ngưỡng; request mới phải fast-fail hoặc đi theo fallback được nghiệp vụ cho phép. Không được tự xác nhận đã giữ hàng nếu inventory chưa xác nhận.

Sau mỗi lượt, khôi phục mạng, xác minh breaker chuyển HALF-OPEN rồi CLOSED theo chính sách, queue được xử lý và trạng thái reservation được đối soát. Một reservation timeout có thể đã được tạo ở inventory nhưng response bị mất; cần truy vấn theo idempotency key trước khi gửi lại yêu cầu giữ hàng.

## 12. Điều kiện dừng và an toàn khi fault injection

Trước khi tạo fault:

- Chỉ dùng môi trường và endpoint thử nghiệm đã xác định.
- Giới hạn phạm vi theo workload, namespace, proxy hoặc route.
- Ghi lại cách gỡ fault và thời điểm tự hết hiệu lực.
- Đặt giới hạn tải, thời lượng và mức suy giảm tối đa.
- Có người theo dõi SLI và có thể dừng thử.
- Bảo đảm dữ liệu thử không tạo tác dụng phụ ngoài phạm vi.

Dừng thử nếu:

- Fault ảnh hưởng nhầm đến hệ thống ngoài phạm vi.
- Tỷ lệ lỗi hoặc latency vượt giới hạn dừng.
- Tài nguyên hoặc queue tăng không kiểm soát.
- Công cụ fault injection hoặc kênh quản trị mất khả năng điều khiển.
- Dữ liệu thử xuất hiện sai lệch nghiêm trọng.
- Hết thời lượng thử đã định.

Sau khi dừng, gỡ fault và xác minh từ chính service under test rằng đường mạng hoạt động lại. Không giả định việc tắt rule đồng nghĩa mọi connection cũ, DNS cache hoặc route đã được làm mới.

## 13. Checklist cho báo cáo

| Nhóm | Câu hỏi xác minh |
|---|---|
| Phạm vi | Client, service, dependency, route, vùng và giao thức đã được ghi rõ chưa? |
| Baseline | RTT, latency p95/p99, jitter, loss, throughput và goodput đã được đo chưa? |
| Fault | Đã tạo loại fault nào, mức nào, chiều nào và trong bao lâu? |
| Network evidence | Có packet loss, retransmission, queue, bandwidth và connection metric không? |
| Application evidence | Có timeout, retry, error rate, in-flight và dependency latency không? |
| SLI/SLO | Request success, latency và thao tác nghiệp vụ có đạt mục tiêu không? |
| Resilience | Timeout, retry, breaker, backpressure, load shedding và failover có hoạt động đúng không? |
| Data correctness | Request chưa rõ kết quả, message và transaction có được đối soát không? |
| Recovery | Fault đã gỡ; connection, DNS, queue và SLI đã trở lại ổn định chưa? |
| Giới hạn | Máy tạo tải, probe, telemetry hoặc môi trường có giới hạn nào làm sai lệch kết quả không? |
| Bằng chứng | Timestamp, request ID, experiment ID, cấu hình fault và kết quả đã được lưu chưa? |

## 14. Mẫu kết luận

**Mục tiêu:** [đặc tính mạng, dependency và SLI/SLO cần xác minh].

**Đường đi và workload:** [client, proxy, service, dependency, giao thức, payload và mức tải].

**Baseline:** [RTT, p50/p95/p99, jitter, packet loss, throughput/goodput và queue].

**Fault injection:** [latency/jitter/loss/bandwidth/partition, mức, chiều, phạm vi và thời lượng].

**Phản ứng ứng dụng:** [timeout, retry, breaker, backpressure, shedding, failover và SLI].

**Tính đúng đắn dữ liệu:** [giao dịch đã xác nhận, trạng thái chưa rõ, message và đối soát].

**Phục hồi:** [thời điểm gỡ fault, kết nối trở lại, queue drain và SLI ổn định].

**Giới hạn và kết luận:** [điều đã chứng minh, điều chưa thử, sai lệch phép đo và bước tiếp theo].

## 15. Ghi nhớ

Latency đo thời gian; jitter đo độ dao động của thời gian; packet loss đo phần packet không đến đích; bandwidth mô tả năng lực truyền tối đa. Chúng tương tác với queueing, congestion, retransmission, timeout và retry nên cần được kiểm thử riêng trước khi kết hợp.

Một bài kiểm thử mạng đáng tin cậy cần baseline, đường đi rõ ràng, fault injection có phạm vi, phép đo ở cả client và server, cùng bằng chứng về hành vi ứng dụng và dữ liệu. Đánh giá không chỉ dựa trên packet metric: cần chứng minh SLI/SLO, timeout, retry, circuit breaker, failover và khả năng phục hồi đều đúng theo thiết kế. Sau khi gỡ fault, phải xác nhận kết nối, backlog và trạng thái nghiệp vụ đã trở lại an toàn.
