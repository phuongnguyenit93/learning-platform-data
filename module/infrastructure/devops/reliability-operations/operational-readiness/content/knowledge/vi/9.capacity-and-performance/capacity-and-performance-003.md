# Kiểm thử tải thường, tải đỉnh và tải tăng đột ngột

Một dịch vụ có thể hoạt động tốt khi chỉ có vài người dùng thử nhưng vẫn quá tải khi đưa vào production. CPU trung bình thấp trong môi trường staging cũng không chứng minh hệ thống chịu được giờ cao điểm, một chiến dịch tăng traffic hoặc nhiều tác vụ nền chạy đồng thời. Để đánh giá năng lực trước go-live, nhóm cần kiểm thử theo các kiểu tải phản ánh cách dịch vụ được sử dụng: **tải thường**, **tải đỉnh** và **tải tăng đột ngột**.

Ba kiểu tải này trả lời những câu hỏi khác nhau. Tải thường cho biết hệ thống vận hành ổn định trong điều kiện phổ biến. Tải đỉnh cho biết dịch vụ có duy trì chất lượng ở mức nhu cầu cao nhưng có thể dự đoán hay không. Tải tăng đột ngột cho biết hệ thống phản ứng thế nào khi traffic tăng rất nhanh, trước khi autoscaling và các thành phần phụ thuộc kịp thích nghi. Một bài kiểm thử readiness cần mô hình hóa cả ba, xác định tiêu chí đạt trước khi chạy và liên hệ kết quả với SLI/SLO, capacity, cảnh báo và phương án suy giảm.

## 1. Phân biệt các kiểu tải cần kiểm thử

### Tải thường (normal/steady-state load)

Tải thường là lưu lượng và tỷ lệ giao dịch xuất hiện trong điều kiện hoạt động phổ biến. Mức tải này thường có biến động theo giờ, ngày hoặc nhóm người dùng, nhưng không nằm ở vùng cao nhất của dự báo.

Kiểm thử tải thường giúp xác nhận:

- Dịch vụ duy trì SLI/SLO trong điều kiện vận hành hằng ngày.
- CPU, memory, network, connection pool, worker và database có mức sử dụng hợp lý.
- Queue và tác vụ nền không tích lũy backlog theo thời gian.
- Cache, connection reuse và các cơ chế tối ưu hoạt động như dự kiến.
- Dashboard, alert và logging phản ánh đúng hoạt động bình thường.

Không nên chỉ chạy tải thường trong vài phút. Một bài test cần đủ thời gian để hệ thống đạt trạng thái ổn định, quan sát được chu kỳ xử lý nền và phát hiện rò rỉ tài nguyên hoặc backlog tăng dần.

### Tải đỉnh (peak load)

Tải đỉnh là mức lưu lượng cao nhất có thể dự đoán trong điều kiện kinh doanh bình thường hoặc theo sự kiện đã biết, ví dụ giờ cao điểm, đầu ngày làm việc, kỳ thanh toán, ngày mở bán hoặc chiến dịch đã lên lịch.

Kiểm thử tải đỉnh giúp xác nhận:

- Dịch vụ vẫn đáp ứng SLO hoặc mức suy giảm đã được chấp nhận tại mức tải dự kiến cao nhất.
- Capacity của ứng dụng và các phụ thuộc đủ cho lưu lượng đỉnh.
- Autoscaling, load balancing, database pool và quota không trở thành bottleneck.
- Phần headroom còn lại đủ để hấp thụ biến động và lỗi một phần hạ tầng.
- Chi phí và giới hạn vận hành ở tải cao vẫn nằm trong dự kiến.

Tải đỉnh không nhất thiết là một spike. Nó có thể duy trì trong hàng chục phút hoặc nhiều giờ. Hệ thống có thể vượt qua một đỉnh ngắn nhưng thất bại khi phải giữ mức tải cao liên tục do nhiệt, memory pressure, connection leak, storage IOPS hoặc queue backlog.

### Tải tăng đột ngột (spike/burst load)

Spike load là tình huống lưu lượng tăng nhanh từ mức thấp hoặc bình thường lên mức rất cao trong thời gian ngắn. Ví dụ, người dùng đồng loạt truy cập khi mở bán, một thông báo được gửi đến nhiều khách hàng cùng lúc hoặc nhiều worker retry sau khi phụ thuộc phục hồi.

Kiểm thử spike giúp xác nhận:

- Hệ thống có giữ được chức năng cốt lõi khi traffic tăng nhanh hơn tốc độ scale không.
- Load balancer, ingress, connection accept queue, thread pool và database có chịu được burst ban đầu không.
- Autoscaling có phát hiện và bổ sung capacity đủ nhanh không.
- Rate limit, queue, backpressure và graceful degradation có bảo vệ dịch vụ không.
- Khi spike kết thúc, hệ thống có xử lý hết backlog và trở về trạng thái ổn định không.

Spike test cần mô phỏng tốc độ tăng tải, không chỉ tổng số request. Tăng từ 100 lên 2.000 request/giây trong 30 giây có thể tạo tác động khác với tăng dần lên cùng mức trong 20 phút.

### Các kiểu kiểm thử liên quan

| Kiểu kiểm thử | Mục tiêu | Khác biệt chính |
|---|---|---|
| Load test | Đo hành vi tại các mức tải dự kiến | Bao gồm tải thường, tải đỉnh và profile khác |
| Stress test | Tìm giới hạn hoặc điểm suy sụp | Tăng tải vượt mức thiết kế để quan sát cách hệ thống thất bại |
| Spike test | Kiểm tra phản ứng với thay đổi tải rất nhanh | Tập trung vào tốc độ tăng/giảm traffic và thời gian scale |
| Soak/endurance test | Phát hiện vấn đề tích lũy theo thời gian | Giữ tải ổn định trong thời gian dài |
| Scalability test | Đánh giá khả năng tăng năng lực khi tăng tài nguyên | So sánh throughput/latency khi scale ngang hoặc dọc |
| Capacity test | Xác định mức tải tối đa vẫn đáp ứng tiêu chí | Dùng để lập kế hoạch năng lực và headroom |

Các kiểu test có thể kết hợp, nhưng mục tiêu, profile tải và tiêu chí kết luận cần được ghi riêng để người review hiểu kết quả đang chứng minh điều gì.

## 2. Xây dựng mô hình workload từ hành vi thực tế

Một bài test chỉ có giá trị khi workload đủ gần với cách dịch vụ hoạt động trong production. Gửi một endpoint duy nhất với payload nhỏ có thể tạo throughput cao nhưng không phản ánh các giao dịch thật, nơi request đi qua xác thực, cache, database, broker và nhiều phụ thuộc.

### Xác định hành trình và tỷ lệ giao dịch

Liệt kê các luồng nghiệp vụ chính và tỷ trọng tương đối. Ví dụ với một hệ thống thương mại điện tử:

| Hành trình | Tỷ trọng giả định | Đặc điểm tải |
|---|---:|---|
| Xem danh mục/sản phẩm | 45% | Nhiều request đọc, có thể hưởng lợi từ cache |
| Tìm kiếm | 20% | Query đa dạng, tải lên search cluster |
| Đăng nhập/xác thực | 10% | Có thể tăng mạnh ở đầu chiến dịch |
| Tạo đơn hàng | 15% | Ghi dữ liệu, kiểm tra tồn kho và phát event |
| Thanh toán | 5% | Phụ thuộc bên ngoài, cần idempotency và timeout |
| Xem trạng thái đơn | 5% | Đọc dữ liệu và có thể gọi downstream |

Các tỷ lệ trên chỉ là ví dụ. Hãy dùng access log, analytics, tracing, số liệu kinh doanh hoặc dự báo đã được owner xác nhận. Nếu dữ liệu lịch sử chưa có, cần ghi rõ giả định và thử nhiều profile hợp lý.

### Mô hình hóa tốc độ request và concurrency

Hai đại lượng thường được dùng là:

- **Arrival rate:** số request hoặc giao dịch bắt đầu trong một đơn vị thời gian, ví dụ request/giây.
- **Concurrency:** số request đang được xử lý hoặc chờ tại cùng thời điểm.

Theo định luật Little trong điều kiện ổn định:

\[
L = \lambda \times W
\]

Trong đó \(L\) là số request trung bình đang ở trong hệ thống, \(\lambda\) là tốc độ request đến và \(W\) là thời gian trung bình hoàn thành. Ví dụ, nếu hệ thống nhận 500 request/giây và thời gian lưu lại trung bình là 0,2 giây, concurrency trung bình xấp xỉ 100 request. Khi latency tăng, concurrency cũng tăng nếu arrival rate không đổi.

Đừng đồng nhất số virtual user với request/giây. Một virtual user có thể chờ think time, gọi nhiều endpoint hoặc tạo nhiều request song song. Công cụ test cần cấu hình theo mô hình tải phù hợp với mục tiêu.

### Open workload và closed workload

- **Closed workload model:** số user đồng thời được giữ cố định; user thường chờ request hoàn tất rồi mới gửi tiếp. Khi hệ thống chậm, tốc độ gửi tự giảm theo, nên có thể che giấu việc hệ thống không đáp ứng arrival rate dự kiến.
- **Open workload model:** request bắt đầu theo arrival rate được cấu hình, ít phụ thuộc vào thời gian hoàn tất request trước. Mô hình này phù hợp khi muốn mô phỏng traffic đến độc lập từ người dùng hoặc hệ thống bên ngoài.

Với dịch vụ nhận traffic theo tốc độ đến, open model thường giúp đánh giá chính xác hơn hành vi ở arrival rate cố định. Cần chú ý hiện tượng *coordinated omission*: nếu công cụ chỉ gửi request mới sau khi request trước hoàn tất, các khoảng thời gian hệ thống bị chậm sẽ ít được lấy mẫu và latency đo được có thể thấp hơn trải nghiệm thực tế.

### Payload, dữ liệu và tính đa dạng

Workload nên có payload và dữ liệu đủ đại diện:

- Kích thước request/response trung bình và phân bố kích thước lớn/nhỏ.
- Số bản ghi, cardinality, index, độ nóng của key và kích thước bảng.
- Tỷ lệ cache hit/miss và dữ liệu mới so với dữ liệu đã được cache.
- Phân bố tenant, user, quyền truy cập và các điều kiện nghiệp vụ.
- Tỷ lệ thành công, lỗi nghiệp vụ, timeout và request bị hủy.
- Tác vụ nền như cleanup, report, consumer, scheduler và backup nếu chúng chạy đồng thời.

Không nên dùng cùng một user hoặc một key cho mọi request nếu điều đó tạo cache hit giả, lock contention hoặc hot partition không giống thực tế. Đồng thời, không dùng dữ liệu production nhạy cảm nếu chưa có quy trình bảo vệ; có thể tạo dữ liệu tổng hợp hoặc đã ẩn danh.

## 3. Thiết kế profile cho tải thường, tải đỉnh và spike

Một test profile mô tả mức tải, thời gian, tỷ lệ giao dịch, tốc độ tăng/giảm và điều kiện giữ tải. Cần lưu profile để có thể chạy lại và so sánh sau thay đổi.

### Profile tải thường

Ví dụ một profile giả định:

1. Warm-up ở 20% tải thường trong 5 phút.
2. Tăng dần đến 100% tải thường trong 10 phút.
3. Giữ tải trong 45 phút để đạt steady state.
4. Quan sát thêm các tác vụ nền và queue drain.
5. Giảm tải và xác nhận tài nguyên trở về mức bình thường.

Mục tiêu là xác định baseline latency, throughput, error rate và saturation; phát hiện rò rỉ memory, connection hoặc backlog tích lũy.

### Profile tải đỉnh

Profile tải đỉnh nên có ramp-up đủ nhanh để phản ánh cách traffic thường tăng, sau đó giữ tải trong khoảng thời gian dài hơn một đỉnh tức thời. Ví dụ:

1. Warm-up ở 30% tải thường.
2. Tăng lên 100% tải đỉnh theo lịch traffic dự kiến.
3. Giữ tải đỉnh trong 60–90 phút hoặc đủ lâu để quan sát chu kỳ nền.
4. Đưa một phụ thuộc vào trạng thái chậm có kiểm soát nếu cần đánh giá headroom.
5. Giảm tải và theo dõi thời gian hồi phục.

Không dùng một con số peak chung cho mọi endpoint. Giao dịch ghi, tìm kiếm và đọc cache có thể có giới hạn khác nhau. Kiểm tra cả tổng tải và phân bố theo luồng.

### Profile spike

Profile spike cần xác định rõ độ dốc tăng tải và thời gian giữ burst. Ví dụ:

1. Giữ baseline 100 request/giây trong 10 phút.
2. Tăng nhanh lên 1.500 request/giây trong 20 giây.
3. Giữ burst trong 3 phút.
4. Giảm về 100 request/giây trong 30 giây.
5. Theo dõi queue, autoscaling, connection pool và thời gian drain cho đến khi ổn định.

Nhóm nên thử nhiều dạng spike: tăng đột ngột toàn bộ traffic, tăng riêng một endpoint, tăng một tenant lớn hoặc nhiều job nền đồng thời. Một spike chỉ kéo dài vài giây có thể chủ yếu kiểm tra connection accept và cache; burst kéo dài vài phút còn kiểm tra autoscaling, database và queue.

### Ví dụ profile so sánh

| Thuộc tính | Tải thường | Tải đỉnh | Tải tăng đột ngột |
|---|---:|---:|---:|
| Arrival rate giả định | 300 req/s | 900 req/s | 100 → 1.500 req/s |
| Ramp-up | 10 phút | 15 phút | 20 giây |
| Thời gian giữ | 45 phút | 90 phút | 3 phút |
| Ramp-down | 5 phút | 10 phút | 30 giây |
| Câu hỏi chính | Hoạt động ổn định không? | Chịu được peak kéo dài không? | Hấp thụ burst và hồi phục thế nào? |

Các số liệu trên là ví dụ minh họa, không phải ngưỡng khuyến nghị chung. Dùng dự báo traffic và yêu cầu dịch vụ để thiết kế profile thực tế.

## 4. Xác định tiêu chí đạt trước khi chạy

Nếu chỉ chạy test rồi xem biểu đồ, nhóm có thể chọn cách diễn giải phù hợp với kết quả mong muốn. Trước khi test, cần ghi tiêu chí pass/fail và ngưỡng dừng.

Các tiêu chí thường gồm:

- **Throughput:** đạt ít nhất mức request/giây hoặc giao dịch/giây đã dự báo.
- **Latency:** p95/p99 nằm trong ngưỡng của hành trình quan trọng.
- **Error rate:** tỷ lệ lỗi kỹ thuật và lỗi nghiệp vụ không vượt giới hạn đã xác định.
- **Availability/SLI:** không vi phạm SLO trong cửa sổ và điều kiện test đã định.
- **Saturation:** CPU, memory, disk I/O, network, connection pool và worker không chạm giới hạn nguy hiểm kéo dài.
- **Queue:** backlog và tuổi message không tăng vô hạn; thời gian drain phù hợp với yêu cầu freshness.
- **Autoscaling:** thời gian phát hiện, provision, readiness và scale-in nằm trong kỳ vọng.
- **Recovery:** dịch vụ trở về baseline sau khi tải giảm hoặc phụ thuộc phục hồi.
- **Cost/capacity:** số replica, loại instance, quota và chi phí ước tính nằm trong ngân sách.

Tiêu chí cần gắn với phạm vi: một endpoint có thể đạt throughput nhưng luồng thanh toán vẫn thất bại do provider timeout. Cần đánh giá giao dịch đầu cuối và từng phụ thuộc quan trọng.

### SLO và error budget trong load test

Nếu dịch vụ có SLO latency hoặc availability, dùng cùng định nghĩa SLI trong bài test. Ví dụ, SLO có thể yêu cầu 99% request hợp lệ hoàn thành dưới 500 ms trong cửa sổ 30 ngày; trong test, cần ghi rõ cách đo percentile, mẫu số và thời gian lấy mẫu. Không suy luận rằng một test 60 phút chứng minh SLO 30 ngày được đáp ứng; nó chỉ cung cấp bằng chứng cho profile và thời lượng đã thử.

Với bài test có fault injection, xác định trước mức lỗi tạm thời được chấp nhận và điều kiện dừng để không gây ảnh hưởng ngoài phạm vi.

## 5. Chuẩn bị môi trường và dữ liệu kiểm thử

Môi trường test cần đủ giống production ở những yếu tố ảnh hưởng đến kết quả:

- CPU, memory, instance type, node count, storage class và network topology.
- Số replica, autoscaling rule, quota, load balancer và service mesh.
- Database engine, cấu hình connection, index, kích thước dữ liệu và replication mode.
- Cache size, TTL, eviction policy và tỷ lệ hit/miss.
- Message broker, partition, consumer concurrency và retention.
- Timeout, retry, rate limit, circuit breaker và connection pool.
- Phiên bản ứng dụng, runtime, agent, sidecar và cấu hình observability.

Nếu staging nhỏ hơn production, kết quả có thể hữu ích để tìm bottleneck nhưng không thể quy đổi tuyến tính nếu kiến trúc, quota hoặc phụ thuộc khác nhau. Ghi rõ khác biệt và giới hạn kết luận. Một số phụ thuộc bên ngoài không cho phép tạo tải cao; cần dùng sandbox, mock có mô hình latency/throughput phù hợp hoặc phối hợp nhà cung cấp.

### Tạo và làm sạch dữ liệu test

Dữ liệu cần đủ lớn để tránh mọi request đều được phục vụ từ cache hoặc một tập nhỏ trong memory. Cần xác định quy trình tạo, reset và làm sạch dữ liệu sau test. Với luồng ghi, dùng ID riêng, idempotency key và môi trường không thể phát sinh giao dịch thật. Không để test tạo email, SMS, thanh toán hoặc webhook đến người dùng thật.

## 6. Công cụ tạo tải và cách kiểm soát test

Công cụ tạo tải cần có đủ năng lực để không trở thành bottleneck. Nếu generator chỉ dùng một máy yếu hoặc một network interface nhỏ, kết quả sẽ phản ánh giới hạn của generator thay vì dịch vụ.

Trước test, xác nhận:

- Generator có đủ CPU, memory, network và số socket/port.
- Load được phân bố qua đủ máy hoặc vùng nếu cần mô phỏng traffic phân tán.
- Đồng hồ hệ thống được đồng bộ để đối chiếu trace và log.
- Công cụ đo latency không gây coordinated omission.
- Có thể xuất kết quả theo percentile, status code, endpoint và thời gian.
- Có khả năng dừng tải ngay khi vượt tiêu chí an toàn.
- Không tạo traffic từ một IP hoặc tenant duy nhất nếu điều đó kích hoạt rate limit không giống thực tế.

Với hệ thống cần đo open workload, chọn công cụ có thể duy trì arrival rate độc lập với response time. Ghi lại phiên bản công cụ, script, seed dữ liệu, tham số và kết quả để lần chạy sau có thể so sánh.

## 7. Theo dõi chỉ số trong khi chạy

Không chỉ nhìn CPU. Một dịch vụ có thể CPU thấp nhưng vẫn không nhận được request do hết connection, cạn ephemeral port, database lock hoặc queue đầy.

| Lớp | Chỉ số cần theo dõi | Dấu hiệu cần chú ý |
|---|---|---|
| Người dùng/API | Request rate, p50/p95/p99, success rate, timeout, status code | Latency tăng, error spike hoặc endpoint cụ thể suy giảm |
| Runtime | CPU, heap, GC pause, memory, thread, event loop lag | CPU saturation, GC kéo dài, thread pool cạn hoặc memory tăng liên tục |
| Network | Throughput, packet loss, retransmission, connection reset, NAT/conntrack | Tăng retransmission, cạn port, drops hoặc kết nối chập chờn |
| Database | Active connections, pool wait, query latency, lock, IOPS, replication lag | Pool exhaustion, lock contention, storage saturation |
| Cache | Hit ratio, eviction, latency, memory, hot key | Cache miss tăng, eviction liên tục hoặc hot partition |
| Messaging | Queue depth, consumer lag, oldest message age, DLQ | Backlog tăng nhanh hơn tốc độ xử lý |
| Platform | Pod Pending/restart, node pressure, quota, autoscaling events | Không scale được, thiếu node hoặc chạm quota |
| Business | Giao dịch hoàn tất, duplicate, abandoned flow, freshness | Throughput kỹ thuật cao nhưng kết quả nghiệp vụ sai hoặc thiếu |

Đặt dashboard theo cùng timeline và profile test. Gắn marker thời điểm warm-up, ramp-up, peak, spike, ramp-down và fault injection để đối chiếu thay đổi chỉ số với hành động thử.

## 8. Đọc saturation và tìm bottleneck

Bottleneck là thành phần giới hạn throughput hoặc làm latency tăng khi tải tăng. Một số dấu hiệu thường gặp:

- CPU gần bão hòa và run queue tăng: thiếu compute hoặc có xử lý tốn CPU.
- Memory tăng liên tục, GC pause hoặc OOM: leak, cache không giới hạn hoặc working set vượt tài nguyên.
- Connection pool wait tăng: pool quá nhỏ, connection giữ lâu hoặc database không xử lý kịp.
- Database query latency/lock/IOPS tăng: query, index, transaction hoặc storage là giới hạn.
- Network throughput chạm trần, retransmission hoặc drops: đường truyền, NAT, load balancer hoặc interface có vấn đề.
- Queue depth tăng và consumer lag kéo dài: downstream xử lý chậm hoặc consumer concurrency thấp.
- Autoscaling không tăng replica: metric không nhạy, cooldown dài, quota hoặc node capacity không đủ.

Không tăng replica ngay khi thấy CPU cao mà chưa xác định bottleneck. Nếu database là giới hạn, tăng số API instance có thể làm số connection và query tăng thêm, khiến hệ thống suy giảm nhanh hơn. Cần phân tích critical path và dependency saturation trước khi thay đổi.

### Capacity headroom

Headroom là năng lực dự phòng còn lại sau khi đáp ứng tải hiện tại. Nhóm có thể tính utilization theo tài nguyên hoặc throughput. Ví dụ, nếu một cụm có năng lực kiểm chứng 1.200 request/giây và tải đỉnh dự kiến 900 request/giây, headroom lý thuyết là 300 request/giây, tương đương 25% capacity tổng. Tuy nhiên, con số chỉ có ý nghĩa nếu năng lực 1.200 request/giây đạt các tiêu chí latency/error và mọi phụ thuộc cũng có đủ capacity.

Nên kiểm tra headroom trong các điều kiện:

- Tải đỉnh dự kiến.
- Tải đỉnh cộng tăng trưởng đã dự báo.
- Mất một node hoặc một AZ nếu kiến trúc cam kết chịu được.
- Tác vụ nền hoặc backup chạy đồng thời.
- Phụ thuộc chậm làm request giữ tài nguyên lâu hơn.

## 9. Đánh giá autoscaling và khả năng hồi phục sau burst

Autoscaling không phản ứng tức thời. Hệ thống có thể trải qua một khoảng thời gian thiếu capacity trước khi metric vượt ngưỡng, controller quyết định scale, node được cấp phát và pod trở nên Ready.

Đo từng giai đoạn:

1. Thời gian từ khi tải tăng đến khi metric phát hiện.
2. Thời gian controller đưa ra quyết định scale.
3. Thời gian provision node hoặc capacity mới.
4. Thời gian schedule, pull image, start process và readiness probe.
5. Thời gian load balancer bắt đầu gửi traffic đến replica mới.
6. Thời gian scale-in sau khi tải giảm và ảnh hưởng đến queue/connection.

Nếu spike ngắn hơn thời gian scale-out, dịch vụ cần đủ baseline capacity, queue hoặc rate limit để hấp thụ burst. Không nên giả định autoscaling sẽ cứu mọi spike.

Với workload bất đồng bộ, queue có thể hấp thụ traffic tạm thời, nhưng cần tính dung lượng, retention, tốc độ consumer và thời gian drain. Nếu tốc độ đến là \(\lambda_{in}\) và tốc độ xử lý là \(\lambda_{out}\), backlog tăng khi \(\lambda_{in} > \lambda_{out}\). Sau khi burst kết thúc, thời gian drain phụ thuộc vào phần capacity dư so với arrival rate nền. Nếu consumer chỉ xử lý vừa đủ tải nền, backlog có thể không bao giờ giảm.

## 10. Kiểm thử khả năng suy giảm và phụ thuộc

Load test readiness nên xem xét các phụ thuộc quan trọng thay vì chỉ test API khi mọi thứ hoàn hảo. Có thể chạy các tình huống có kiểm soát:

- Một database query chậm hơn baseline.
- Cache hit ratio giảm hoặc cache tạm thời không khả dụng.
- Message consumer xử lý chậm.
- API bên ngoài có latency cao hoặc rate limit.
- Một node/replica bị loại trong khi tải đỉnh đang diễn ra.
- Một AZ mất capacity nếu kiến trúc yêu cầu chịu lỗi AZ.

Quan sát xem timeout, retry, circuit breaker, bulkhead, queue và fallback có giới hạn blast radius không. Kiểm tra cả chức năng cốt lõi và chức năng phụ trợ. Khi một phụ thuộc lỗi, dịch vụ có thể cần giảm tính năng thay vì cố tiếp tục mọi luồng và làm sập toàn bộ hệ thống.

Các thử nghiệm này cần kế hoạch, phạm vi và tiêu chí dừng. Không tạo tải lớn lên API bên thứ ba hoặc production nếu chưa có phê duyệt, sandbox hoặc phối hợp phù hợp.

## 11. Quy trình thực hiện load test

Một quy trình có thể lặp lại gồm:

```mermaid
flowchart TD
    A[Xác định SLO và câu hỏi cần kiểm chứng] --> B[Mô hình hóa workload và profile tải]
    B --> C[Chuẩn bị môi trường, dữ liệu và generator]
    C --> D[Validate script và baseline nhỏ]
    D --> E[Chạy tải thường]
    E --> F[Chạy tải đỉnh]
    F --> G[Chạy spike và tình huống suy giảm]
    G --> H[Phân tích latency, error, saturation và capacity]
    H --> I{Đạt tiêu chí?}
    I -->|Không| J[Xác định bottleneck và tạo action item]
    J --> K[Điều chỉnh rồi chạy lại profile bị ảnh hưởng]
    K --> H
    I -->|Có| L[Lưu kết quả, giới hạn và bằng chứng ORR]
```

### Chuẩn bị

Ghi mục tiêu, phạm vi, profile, dữ liệu, phiên bản ứng dụng, cấu hình hạ tầng, phụ thuộc và tiêu chí pass/fail. Xác định người theo dõi, người có quyền dừng test và kênh liên lạc.

### Kiểm tra generator và baseline

Chạy một lượng tải nhỏ để xác nhận script, dữ liệu, xác thực, metric và log hoạt động. Đảm bảo generator không chạm giới hạn trước dịch vụ. Ghi baseline khi không có tải và ở tải thấp.

### Chạy theo từng profile

Chạy tải thường, tải đỉnh và spike theo đúng profile đã định. Giữa các lần chạy, cho hệ thống trở về trạng thái đủ ổn định hoặc ghi rõ nếu cần giữ trạng thái liên tục. Không thay nhiều tham số cùng lúc vì sẽ khó xác định nguyên nhân kết quả thay đổi.

### Phân tích và lặp lại có mục tiêu

Đối chiếu kết quả với tiêu chí, xác định bottleneck và thay đổi một nhóm yếu tố có giả thuyết rõ. Sau thay đổi, chạy lại profile bị ảnh hưởng và các luồng có nguy cơ hồi quy. Lưu cả kết quả trước và sau để người review thấy tác động.

## 12. An toàn khi kiểm thử tải

Kiểm thử tải có thể gây tác động thật nếu chạy nhầm môi trường hoặc gọi nhầm phụ thuộc. Trước khi chạy:

- Xác nhận endpoint, account, namespace, region và dữ liệu thuộc môi trường test.
- Dùng sandbox hoặc mock cho thanh toán, email, SMS, webhook và dịch vụ bên ngoài.
- Đặt giới hạn traffic, concurrency, thời lượng và ngưỡng tự dừng.
- Thông báo cho nhóm vận hành và owner phụ thuộc có liên quan.
- Kiểm tra quota, chi phí cloud, log ingest và giới hạn của công cụ tạo tải.
- Có cách dừng generator và làm sạch dữ liệu/test artifact.
- Không dùng dữ liệu cá nhân hoặc secret production trong script và báo cáo.

Nếu test trên production được tổ chức cho phép, cần có kế hoạch riêng, phạm vi canary hoặc tenant test, thời điểm, giám sát trực tiếp, điều kiện dừng và người chịu trách nhiệm. Không mặc định rằng một bài test staging có thể thay thế mọi kiểm tra trên production.

## 13. Ví dụ: đánh giá API đặt hàng trước chiến dịch

Một API đặt hàng hiện nhận tải thường 300 request/giây. Dự báo chiến dịch cho thấy tải có thể đạt 900 request/giây trong 90 phút và có khả năng tăng đột ngột lên 1.500 request/giây trong 3 phút khi mở bán.

Nhóm xây workload theo tỷ lệ đọc sản phẩm, tìm kiếm, đăng nhập, tạo đơn và thanh toán. Các request ghi dùng dữ liệu riêng, idempotency key và payment sandbox. Generator được phân bố trên nhiều máy để không trở thành bottleneck.

Kết quả thử tải thường đạt p95 180 ms, error rate thấp và queue ổn định. Ở tải đỉnh, p95 tăng lên 320 ms nhưng vẫn dưới ngưỡng 400 ms; database connection utilization đạt 75% và còn headroom. Trong spike, p99 vượt 1 giây, connection pool chạm giới hạn trước khi autoscaling bổ sung replica. Queue thanh toán tăng nhanh, nhưng consumer drain backlog chậm sau khi burst kết thúc.

Nhóm điều tra thấy pool connection được cấu hình quá thấp so với số replica mới và consumer concurrency không tăng theo backlog. Họ điều chỉnh giới hạn dựa trên capacity database, đặt giới hạn tổng connection, cải thiện metric autoscaling và bổ sung cảnh báo oldest message age. Sau khi thay đổi, nhóm chạy lại spike profile và kiểm tra tải đỉnh để bảo đảm cải thiện không làm database quá tải.

Trong ORR, nhóm trình bày workload assumptions, test profile, kết quả trước/sau, p95/p99, error rate, database saturation, autoscaling delay, queue drain time và các giới hạn chưa kiểm chứng. Nếu spike vẫn vượt ngưỡng nhưng có cơ chế rate limit và hàng chờ được nghiệp vụ chấp nhận, điều kiện suy giảm phải được ghi rõ và người có thẩm quyền chấp nhận trước go-live.

## 14. Báo cáo kết quả và bằng chứng cho ORR

Một báo cáo load test nên cho phép người khác tái hiện và đánh giá kết luận. Tối thiểu cần có:

| Nhóm | Thông tin cần lưu |
|---|---|
| Mục tiêu | Câu hỏi kiểm chứng, SLI/SLO và tiêu chí pass/fail |
| Workload | Tỷ lệ giao dịch, payload, dữ liệu, arrival rate, concurrency và think time |
| Profile | Tải thường/đỉnh/spike, ramp-up, hold, ramp-down và thời lượng |
| Môi trường | Phiên bản ứng dụng, cấu hình, instance, node, quota, database và topology |
| Generator | Công cụ, phiên bản, số máy, script, seed và giới hạn generator |
| Kết quả | Throughput, p50/p95/p99, error rate, saturation, queue age và autoscaling events |
| Phân tích | Bottleneck, nguyên nhân, tác động, giả định và giới hạn kết luận |
| Hành động | Thay đổi, owner, thời hạn, kết quả chạy lại và rủi ro còn lại |
| Vận hành | Dashboard, alert, runbook, điều kiện dừng và kế hoạch capacity |

Biểu đồ cần có đơn vị, khoảng thời gian và marker profile. Báo cáo không nên chỉ ghi “test passed”; cần nêu mức tải đã thử, thời gian giữ, tiêu chí nào đạt, tiêu chí nào chưa đạt và điều gì chưa được kiểm tra.

### Câu hỏi review trước go-live

- Workload có đại diện cho hành trình, tỷ lệ giao dịch, payload và dữ liệu production không?
- Tải thường, tải đỉnh và spike có profile riêng với arrival rate và tốc độ tăng tải rõ ràng không?
- Công cụ tạo tải có đủ capacity và tránh coordinated omission không?
- p95/p99, error rate và throughput có đáp ứng SLO/tiêu chí đã thống nhất không?
- Database, cache, broker, network, connection pool và quota có headroom không?
- Autoscaling có đủ nhanh; hệ thống có baseline capacity để sống qua khoảng trễ scale-out không?
- Queue có giới hạn, retention và drain time phù hợp sau burst không?
- Khi phụ thuộc chậm hoặc một phần hạ tầng mất, dịch vụ có bảo vệ được chức năng cốt lõi không?
- Có cảnh báo, runbook và điều kiện dừng/rollback dựa trên kết quả test không?
- Các giả định, giới hạn và rủi ro còn lại có owner và người chấp nhận không?

## 15. Những sai lầm thường gặp

- **Chỉ chạy một mức tải:** không biết dịch vụ phản ứng ra sao khi peak hoặc spike.
- **Tăng virtual user và coi đó là request/giây:** tốc độ request còn phụ thuộc think time, số lời gọi và mô hình tải.
- **Dùng closed model cho mọi tình huống:** tốc độ gửi có thể tự giảm khi hệ thống chậm và che giấu overload.
- **Chỉ đo latency trung bình:** tail latency có thể vượt timeout dù trung bình vẫn tốt.
- **Test một endpoint đơn giản:** không phản ánh critical path, database, cache và phụ thuộc nghiệp vụ.
- **Dữ liệu test quá nhỏ:** cache hit hoặc working set không giống production, kết quả lạc quan giả.
- **Generator trở thành bottleneck:** giới hạn công cụ bị hiểu nhầm là giới hạn dịch vụ.
- **Giả định autoscaling tức thời:** hệ thống cần thời gian phát hiện, provision, start và readiness.
- **Chỉ nhìn CPU:** database, connection, NAT, IOPS hoặc queue có thể là bottleneck.
- **Test đạt nghĩa là SLO dài hạn đạt:** một bài test chỉ chứng minh profile và thời lượng đã chạy.
- **Không kiểm tra sau spike:** backlog và connection có thể không phục hồi dù traffic đã giảm.
- **Không ghi lại cấu hình và script:** kết quả không thể tái hiện hoặc so sánh sau thay đổi.

## 16. Checklist kiểm thử tải trước go-live

1. SLO, mức độ quan trọng, dự báo traffic và tiêu chí pass/fail đã được xác nhận chưa?
2. Workload có tỷ lệ giao dịch, payload, dữ liệu và phụ thuộc đại diện không?
3. Có profile riêng cho tải thường, tải đỉnh và spike với arrival rate, ramp-up, hold và ramp-down không?
4. Mô hình open/closed có phù hợp; công cụ có tránh coordinated omission không?
5. Generator, môi trường và dữ liệu có đủ năng lực, an toàn và gần production ở các yếu tố quan trọng không?
6. Đã đo throughput, p50/p95/p99, error rate, business success và saturation chưa?
7. Database, cache, broker, network, connection pool, quota và downstream có headroom không?
8. Autoscaling delay, scale-in, queue backlog và drain time đã được kiểm tra chưa?
9. Đã thử tình huống phụ thuộc chậm hoặc mất một phần capacity trong phạm vi an toàn chưa?
10. Có dashboard, alert, runbook và điều kiện dừng/rollback phù hợp với kết quả không?
11. Báo cáo lưu script, profile, version, cấu hình, dữ liệu, kết quả và giới hạn chưa?
12. Các bottleneck và rủi ro còn lại có owner, thời hạn và quyết định chấp nhận phù hợp chưa?

Kiểm thử tải thường, tải đỉnh và tải tăng đột ngột giúp nhóm hiểu dịch vụ hoạt động ra sao ở các điều kiện traffic khác nhau. Khi workload có cơ sở, tiêu chí được xác định trước và kết quả được đối chiếu với SLI/SLO cùng saturation của các phụ thuộc, ORR có thể đánh giá năng lực production bằng bằng chứng cụ thể và chỉ ra giới hạn cần xử lý trước go-live.
