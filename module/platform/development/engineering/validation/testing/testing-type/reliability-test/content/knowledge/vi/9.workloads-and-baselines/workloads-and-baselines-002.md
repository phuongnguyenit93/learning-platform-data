# Phân biệt mức tải bình thường, cao điểm và gần giới hạn

Một dịch vụ có thể hoạt động ổn định ở tải thông thường nhưng bắt đầu tăng độ trễ khi traffic đạt giờ cao điểm. Khi tải tiến gần giới hạn xử lý, queue có thể tích tụ, connection pool cạn, autoscaling không theo kịp hoặc một dependency trở thành nút thắt. Nếu nhóm chỉ kiểm thử ở một mức tải trung bình, kết quả không cho biết hệ thống sẽ phản ứng ra sao khi nhu cầu tăng mạnh hoặc khi một thành phần dự phòng phải tiếp nhận thêm traffic.

Thiết kế workload cho kiểm thử độ tin cậy cần phân biệt ít nhất ba vùng: **tải bình thường (normal load)**, **tải cao điểm (peak load)** và **tải gần giới hạn (near-limit load)**. Mỗi vùng trả lời một câu hỏi khác nhau. Tải bình thường giúp xác lập baseline và phát hiện suy giảm trong vận hành thường ngày; tải cao điểm xác minh dịch vụ đáp ứng nhu cầu lớn nhưng có thể dự đoán; tải gần giới hạn giúp tìm điểm bão hòa, biên an toàn và cách hệ thống suy giảm khi năng lực xử lý gần cạn.

Bài học này thuộc chương **Workload và baseline** của module **kiểm thử độ tin cậy**. Mục tiêu là xây dựng profile tải đại diện, xác định ranh giới giữa các mức tải, đo năng lực và headroom, rồi sử dụng các mức đó để thiết kế kịch bản reliability có thể so sánh và lặp lại.

## 1. Workload là gì và cần mô tả những gì?

Workload là tập hợp hoạt động mà hệ thống phải xử lý trong một khoảng thời gian. Nó không chỉ là số request mỗi giây. Một workload thực tế còn có loại thao tác, tỷ lệ đọc/ghi, kích thước payload, số người dùng đồng thời, phân bố thời gian đến, thời lượng phiên, dữ liệu được truy cập và các dependency được gọi.

Một workload profile nên ghi ít nhất:

- **Arrival rate:** tốc độ request hoặc transaction đến hệ thống, ví dụ request/second (RPS).
- **Concurrency:** số request hoặc phiên đang hoạt động cùng lúc.
- **Throughput:** số request/transaction hệ thống hoàn tất trong một đơn vị thời gian.
- **Operation mix:** tỷ lệ các loại thao tác, ví dụ 70% đọc, 20% cập nhật và 10% tạo mới.
- **Payload/data shape:** kích thước request, response, số bản ghi và phân bố dữ liệu.
- **User behavior:** thời gian suy nghĩ, số bước trong một hành trình, retry của client và session duration.
- **Temporal pattern:** tải đều, tăng dần, burst, theo giờ, theo ngày hoặc theo mùa.
- **Dependency profile:** tỷ lệ gọi database, cache, queue, API bên ngoài và các dịch vụ khác.
- **Duration:** thời gian ramp-up, cửa sổ steady-state, soak và ramp-down.
- **Environment:** phiên bản, topology, quota, cấu hình autoscaling và giới hạn tài nguyên.

Hai bài test cùng chạy 1.000 RPS vẫn có thể tạo áp lực rất khác nhau. Một bài chỉ đọc cache với payload nhỏ; bài khác ghi database, phát message, gọi payment provider và thực hiện nhiều truy vấn. Vì vậy, RPS phải đi cùng operation mix và hành vi người dùng.

### 1.1. Phân biệt arrival rate, concurrency và throughput

Ba đại lượng thường bị dùng thay thế cho nhau:

- **Arrival rate** là tốc độ công việc đến.
- **Concurrency** là số công việc đang được xử lý hoặc đang chờ tại cùng thời điểm.
- **Throughput** là tốc độ công việc hoàn tất.

Khi hệ thống ổn định và không có backlog tăng liên tục, định luật Little có thể mô tả quan hệ trung bình:

\[
L = \lambda W
\]

Trong đó \(L\) là số request trung bình đang ở trong hệ thống, \(\lambda\) là arrival rate trung bình và \(W\) là thời gian trung bình một request ở trong hệ thống. Quan hệ này hữu ích để hiểu vì sao latency tăng có thể kéo concurrency lên ngay cả khi arrival rate không đổi.

Ví dụ, nếu hệ thống nhận 200 request/giây và thời gian xử lý trung bình là 0,5 giây, số request trung bình đang ở trong hệ thống xấp xỉ 100. Nếu latency tăng lên 2 giây mà arrival rate vẫn giữ 200 request/giây, concurrency trung bình có thể tăng lên khoảng 400. Khi connection pool hoặc thread pool có giới hạn, tải tích lũy có thể gây saturation.

Trong hệ thống quá tải, throughput có thể không tăng theo arrival rate. Request đến nhanh hơn khả năng hoàn tất, queue tăng, latency kéo dài và timeout/retry có thể làm tình trạng xấu hơn. Vì vậy, phải quan sát cả tốc độ đến, tốc độ hoàn tất và backlog.

## 2. Tải bình thường (normal load)

Tải bình thường mô tả nhu cầu thường gặp trong hoạt động hàng ngày. Nó là mốc để hiểu hệ thống vận hành trong điều kiện phổ biến và để phát hiện suy giảm so với baseline.

Không nên định nghĩa normal load chỉ bằng một con số RPS trung bình. Tải có thể thay đổi theo giờ, ngày trong tuần, loại khách hàng, chiến dịch, vùng địa lý và hành vi sử dụng. Một profile bình thường có thể bao gồm:

- Tải thấp vào giờ ít người dùng.
- Tải trung bình trong phần lớn thời gian hoạt động.
- Biến động ngắn theo hành vi người dùng.
- Tỷ lệ đọc/ghi và các hành trình nghiệp vụ thường gặp.
- Các background job hoặc scheduled task chạy trong ngày.

### 2.1. Cách xác định normal load

Nguồn tốt nhất là telemetry production đã được tổng hợp và xử lý phù hợp với chính sách dữ liệu. Hãy xem các cửa sổ đại diện trong nhiều ngày hoặc tuần, bao gồm:

- RPS hoặc transaction rate theo phút và theo giờ.
- Số người dùng/phiên đồng thời.
- Phân bố endpoint và operation mix.
- Latency p50/p95/p99 và error rate.
- Queue depth, consumer lag và throughput worker.
- CPU, memory, disk I/O, network và connection pool.
- Các job định kỳ có thể trùng với traffic người dùng.

Có thể dùng median của các cửa sổ đại diện làm một điểm tham chiếu, nhưng cần giữ phân bố và các biến động tự nhiên. Nếu dùng một giá trị duy nhất, profile dễ bỏ qua những giờ bình thường nhưng có tải cao hơn trung vị.

### 2.2. Vai trò của normal load trong reliability testing

Normal load hữu ích để:

- Tạo baseline trước khi tiêm lỗi.
- So sánh hiệu năng trước và sau deploy.
- Kiểm tra soak test và vấn đề tích lũy.
- Xác minh dependency timeout hoặc lỗi process có ảnh hưởng đến chức năng thường ngày không.
- Phát hiện memory leak, connection leak hoặc queue tăng dần.
- Xác minh phục hồi có thực sự trở lại trạng thái ban đầu không.

Ví dụ, nếu một service xử lý ổn định ở normal load nhưng memory tăng đều qua 6 giờ, bài soak test có thể phát hiện vấn đề mà một load test ngắn không bộc lộ.

## 3. Tải cao điểm (peak load)

Peak load mô tả mức nhu cầu cao mà hệ thống dự kiến phải phục vụ trong hoạt động bình thường hoặc trong một sự kiện đã biết trước. Peak có thể kéo dài theo giờ, theo ngày hoặc theo chiến dịch; nó cũng có thể tăng nhanh trong thời gian ngắn.

Cần phân biệt **peak sustained load** và **spike/burst load**:

- **Peak sustained load:** mức tải cao duy trì đủ lâu để đánh giá capacity, autoscaling, queue và tài nguyên.
- **Spike/burst load:** tải tăng đột ngột trong thời gian ngắn, dùng để kiểm tra khả năng hấp thụ biến động và phản ứng của hệ thống.

Một hệ thống có thể chịu được 2.000 RPS trong 30 phút nhưng vẫn thất bại khi tăng từ 300 lên 2.000 RPS trong vài giây. Ngược lại, hệ thống có thể hấp thụ burst ngắn nhờ queue nhưng không duy trì được peak kéo dài vì worker hoặc database dần bão hòa.

### 3.1. Cách xác định peak load

Peak cần dựa trên nhu cầu có thể xảy ra và phạm vi dự báo. Nguồn dữ liệu có thể gồm:

- Các đỉnh traffic lịch sử theo thời gian.
- Sự kiện theo mùa, ngày lễ hoặc chiến dịch.
- Dự báo tăng trưởng người dùng và giao dịch.
- Kế hoạch mở rộng thị trường hoặc tích hợp đối tác.
- Tải phát sinh từ batch job, báo cáo hoặc đồng bộ dữ liệu.
- Hành vi tập trung theo thời điểm, chẳng hạn mở bán hoặc chốt đơn.

Nên ghi rõ peak được chọn là đỉnh lịch sử, dự báo, mục tiêu SLO hay mức thiết kế. Không cộng các đỉnh độc lập một cách máy móc nếu chúng không thể xảy ra đồng thời; ngược lại, cũng không bỏ qua các hoạt động nền có thể trùng giờ cao điểm.

### 3.2. Điều cần xác minh ở peak load

- Tỷ lệ thành công và latency có nằm trong SLO không?
- Throughput hoàn tất có theo kịp arrival rate không?
- Queue depth và consumer lag có ổn định hay tăng liên tục?
- Autoscaling có phát hiện và bổ sung capacity kịp thời không?
- Database, cache, network và API bên ngoài có đủ năng lực không?
- Một dependency chậm có làm toàn bộ service bị kéo xuống không?
- Retry, timeout và circuit breaker có giữ được giới hạn không?
- Sau khi peak kết thúc, backlog có được xử lý và tài nguyên có trở về baseline không?

Peak load cần có thời lượng đủ để bộc lộ các vấn đề chậm xuất hiện. Một đỉnh tải 30 giây không chứng minh database có thể duy trì capacity trong một giờ.

## 4. Tải gần giới hạn (near-limit load)

Near-limit load là mức tải được chọn để đưa hệ thống đến gần vùng bão hòa hoặc gần giới hạn năng lực đã quan sát, nhưng vẫn nằm trong phạm vi thử nghiệm được kiểm soát. Mục tiêu là tìm **capacity boundary**: vùng mà latency, error rate, backlog hoặc tài nguyên bắt đầu tăng nhanh và hệ thống không còn đáp ứng mục tiêu đã đặt.

Near-limit không nhất thiết là tải production thường gặp. Đây là mức thử để hiểu headroom, xác định điểm suy giảm và kiểm tra cách hệ thống bảo vệ chức năng quan trọng khi nhu cầu vượt khả năng xử lý.

Cần phân biệt:

- **Peak:** nhu cầu cao được dự kiến hoặc cần phục vụ trong hoạt động thực tế.
- **Near-limit:** mức tải thử được chọn gần giới hạn bền vững của hệ thống.
- **Overload:** tải vượt khả năng xử lý, khiến backlog tăng, request bị từ chối hoặc SLI vi phạm.
- **Stress test:** phương pháp tăng tải hoặc tạo áp lực vượt mức thiết kế để tìm giới hạn và hành vi suy giảm.

Một peak load có thể thấp hơn nhiều so với near-limit nếu hệ thống có headroom lớn. Nếu peak load đã sát giới hạn, đó là dấu hiệu capacity margin mỏng và cần đánh giá rủi ro mở rộng, failover và biến động traffic.

### 4.1. Tìm điểm bão hòa

Không nên xác định near-limit chỉ bằng cách nhìn CPU đạt 90%. Một hệ thống có thể bị giới hạn trước bởi:

- Database connection pool hoặc giới hạn connection.
- Lock contention hoặc transaction duration.
- Queue consumer throughput.
- Thread pool, worker pool hoặc file descriptor.
- Network bandwidth, packet rate hoặc connection tracking.
- Rate limit hoặc quota của dịch vụ bên ngoài.
- Storage IOPS hoặc latency.
- Memory pressure, garbage collection hoặc cache eviction.
- Giới hạn autoscaling, quota và thời gian khởi động instance.

Hãy tăng tải theo từng bước và theo dõi đồng thời:

1. Arrival rate và completed throughput.
2. Latency p50/p95/p99.
3. Error rate, timeout và retry.
4. Queue depth, consumer lag và backlog age.
5. CPU, memory, network, disk và pool utilization.
6. Autoscaling events và thời gian bổ sung capacity.
7. SLI/SLO của hành trình nghiệp vụ.

Điểm bão hòa thường biểu hiện khi throughput không tăng tương ứng với arrival rate, trong khi latency và backlog tăng nhanh. Một số hệ thống có ngưỡng cứng như connection limit; một số khác suy giảm từ từ. Cần xác định theo nhiều tín hiệu, không dựa vào một metric riêng lẻ.

### 4.2. Xác định giới hạn bền vững

**Maximum sustainable throughput** là mức throughput cao nhất hệ thống có thể duy trì trong cửa sổ đo đã định mà vẫn đáp ứng các tiêu chí về latency, error rate, dữ liệu và backlog.

Đây không nhất thiết là throughput lớn nhất từng đạt trong một vài giây. Một hệ thống có thể xử lý 5.000 RPS trong 10 giây nhưng chỉ duy trì 3.000 RPS trong 30 phút mà không vi phạm SLO. Trong trường hợp đó, capacity bền vững phải dựa trên cửa sổ dài hơn và điều kiện ổn định.

Khi tìm giới hạn, cần định nghĩa trước:
- Cửa sổ steady-state.
- Mức latency và error rate chấp nhận.
- Backlog có được phép tăng tạm thời không và phải giảm trong bao lâu.
- Mức sử dụng tài nguyên tối đa.
- Hành vi từ chối hoặc degraded mode được chấp nhận.
- Điều kiện dừng an toàn.

## 5. So sánh ba mức tải

| Tiêu chí | Bình thường | Cao điểm | Gần giới hạn |
|---|---|---|---|
| Mục đích | Baseline và hành vi hàng ngày | Xác minh đáp ứng nhu cầu cao dự kiến | Tìm saturation, capacity boundary và headroom |
| Nguồn chọn tải | Telemetry đại diện | Peak lịch sử hoặc forecast | Tăng tải có kiểm soát dựa trên năng lực quan sát |
| Cường độ | Phổ biến | Cao nhưng dự kiến | Tiệm cận giới hạn bền vững |
| Thời lượng | Cửa sổ đại diện hoặc dài hạn | Đủ duy trì peak dự kiến | Theo từng bậc tăng tải và cửa sổ ổn định |
| Tín hiệu trọng tâm | Baseline, drift, resource trend | SLO, autoscaling, queue và dependency | Saturation, latency cliff, error, backlog |
| Kết quả mong đợi | Hành vi ổn định và có thể lặp lại | Đáp ứng mục tiêu peak | Xác định điểm suy giảm và hành vi bảo vệ |
| Rủi ro chính | Baseline không đại diện | Không đủ capacity khi nhu cầu tăng | Tác động ngoài phạm vi hoặc quá tải kéo dài |

Ba mức không phải ba con số cố định cho mọi hệ thống. Chúng là ba vùng vận hành/kiểm thử được xác định từ dữ liệu, mục tiêu và capacity của dịch vụ.

## 6. Xây dựng workload profile thực tế

Một profile tốt phải mô tả cả cường độ và hình dạng tải. Ví dụ với một dịch vụ đặt hàng:

| Thuộc tính | Tải bình thường | Tải cao điểm | Gần giới hạn |
|---|---:|---:|---:|
| Arrival rate | 400 RPS | 1.200 RPS | Tăng theo bậc đến gần saturation |
| Concurrent sessions | 600 | 1.800 | Tăng theo phản ứng của latency |
| Read/write mix | 80/20 | 75/25 | Giữ mix đại diện hoặc thử riêng từng bottleneck |
| Duration steady-state | 30 phút | 45 phút | 10–15 phút mỗi bậc, theo điều kiện ổn định |
| Mục tiêu | Baseline | Đạt SLO ở peak | Tìm knee và giới hạn bền vững |

Các con số chỉ minh họa cách mô tả profile; cần lấy số liệu thật của dịch vụ trước khi sử dụng. Không nên coi một concurrency cố định tương đương một RPS cố định vì thời gian xử lý có thể thay đổi khi hệ thống bị quá tải.

### 6.1. Giữ operation mix đại diện

Nếu traffic production gồm nhiều loại hành trình, workload test cần tái hiện tỷ lệ có ý nghĩa. Ví dụ:

- 55% tra cứu sản phẩm.
- 20% xem giỏ hàng.
- 15% tạo hoặc cập nhật đơn.
- 10% kiểm tra trạng thái thanh toán.

Nếu chỉ chạy endpoint đọc nhẹ, kết quả không đại diện cho tải có nhiều thao tác ghi, lock và message. Ngược lại, nếu mục tiêu là cô lập bottleneck database write, có thể dùng workload chuyên biệt, nhưng cần ghi đó là profile chẩn đoán thay vì traffic mix tổng thể.

### 6.2. Giữ data shape và locality phù hợp

Cùng một operation mix vẫn có thể tạo tải khác nhau nếu dữ liệu không đại diện. Hãy xem kích thước bảng, phân bố key, tỷ lệ cache hit, số bản ghi mỗi truy vấn, tenant skew và số lượng transaction đồng thời.

Một bài test chỉ dùng vài ID nóng có thể tạo cache hit cao bất thường. Một bài dùng dữ liệu hoàn toàn ngẫu nhiên có thể làm cache miss nhiều hơn production. Cần chọn dữ liệu và locality phù hợp với mục tiêu, đồng thời tránh sử dụng dữ liệu nhạy cảm ngoài chính sách.

## 7. Định lượng headroom và capacity margin

Headroom là phần năng lực dự phòng còn lại so với nhu cầu hoặc mức sử dụng hiện tại. Nó giúp đánh giá hệ thống còn khả năng tiếp nhận traffic tăng, sự cố hoặc failover hay không.

Một cách biểu diễn đơn giản khi đã xác định capacity bền vững:

\[
Headroom = \frac{C-L}{C}\times 100\%
\]

Trong đó \(C\) là capacity bền vững theo cùng đơn vị và cùng điều kiện, còn \(L\) là tải hiện tại hoặc tải mục tiêu.

Ví dụ, nếu capacity bền vững là 2.000 RPS và peak dự kiến là 1.400 RPS:

\[
Headroom = \frac{2000-1400}{2000}\times100\%=30\%
\]

Điều đó có nghĩa peak đang dùng khoảng 70% capacity bền vững theo profile đã đo. Tuy nhiên, capacity chỉ có ý nghĩa nếu operation mix, topology, dependency, thời lượng và SLO tương đương. Không lấy CPU capacity để suy ra RPS headroom nếu chưa có quan hệ đo được.

### 7.1. Headroom sau failover

Một hệ thống active-active có thể có đủ capacity khi tất cả replica đang chạy nhưng thiếu capacity khi một zone hoặc node mất. Khi đó tải chuyển sang các replica còn lại.

Ví dụ:
- Bình thường ba zone chia đều 1.200 RPS, mỗi zone xử lý khoảng 400 RPS.
- Khi một zone mất, hai zone còn lại phải xử lý khoảng 600 RPS mỗi zone.
- Nếu mỗi zone chỉ có capacity bền vững 550 RPS, hệ thống có thể vượt giới hạn sau failover dù tổng capacity trước sự cố đủ.

Vì vậy, capacity planning cần kiểm tra cả trạng thái bình thường, peak và trạng thái degraded/failover. Headroom cần được tính theo failure scenario, không chỉ theo toàn bộ cụm khi khỏe mạnh.

## 8. Chọn cách tạo tải phù hợp

Có hai mô hình tạo tải thường gặp:

- **Closed workload model:** số người dùng hoặc phiên đồng thời được giữ gần cố định; mỗi phiên gửi request tiếp theo sau khi thao tác trước hoàn tất hoặc sau think time.
- **Open workload model:** request đến theo arrival rate định trước, không giảm tự động chỉ vì response chậm.

Closed model phù hợp khi mô phỏng một tập người dùng đồng thời. Tuy nhiên, khi hệ thống chậm, số request mới có thể tự giảm vì các phiên đang chờ. Điều này đôi khi che giấu quá tải.

Open model hữu ích khi muốn giữ arrival rate như nhu cầu bên ngoài và quan sát queue/backlog khi hệ thống không theo kịp. Nhưng nếu không giới hạn generator, tải có thể tăng quá nhanh và làm môi trường thử bị ảnh hưởng.

Hãy chọn model theo hành vi thật và câu hỏi kiểm thử. Có thể dùng cả hai trong các thí nghiệm khác nhau để thấy hệ thống phản ứng với concurrency và arrival rate ra sao.

## 9. Thiết kế ramp-up, steady-state và ramp-down

Một bài test không nên nhảy thẳng đến mức tải mục tiêu nếu chưa xác minh generator và hệ thống sẵn sàng.

- **Ramp-up:** tăng tải dần đến mức cần thử. Giúp quan sát điểm bắt đầu suy giảm và cho autoscaler thời gian phản ứng nếu đó là hành vi cần kiểm tra.
- **Steady-state:** giữ tải ở mức mục tiêu đủ lâu để quan sát ổn định, queue và xu hướng tài nguyên.
- **Ramp-down:** giảm tải có kiểm soát và quan sát backlog, retry, connection cùng tài nguyên có trở lại baseline không.

Với near-limit, nên tăng tải theo bậc thay vì tăng đột ngột đến mức không kiểm soát. Mỗi bậc cần có thời gian ổn định và điều kiện dừng. Nếu latency hoặc error rate vượt guardrail, không tiếp tục tăng chỉ để tìm một con số cực đại.

## 10. Đo lường ở mỗi mức tải

Các metric cần gắn với hành trình người dùng và từng dependency:

| Nhóm | Chỉ số | Điều cần quan sát |
|---|---|---|
| Nhu cầu | Arrival rate, concurrency, session count | Generator có tạo đúng profile không? |
| Kết quả | Completed throughput, success rate | Hệ thống có hoàn tất công việc theo tốc độ đến không? |
| Độ trễ | p50, p95, p99, timeout | Đuôi latency tăng ở mức tải nào? |
| Lỗi | HTTP/application error, retry, rejected request | Hệ thống lỗi hay từ chối có kiểm soát? |
| Queue | Queue depth, consumer lag, oldest message age | Backlog có ổn định và được xử lý sau peak không? |
| Compute | CPU, memory, GC, thread pool | Tài nguyên nào bão hòa trước? |
| Data | DB connections, lock wait, replication lag | Database có trở thành bottleneck hoặc mất consistency không? |
| Network/storage | Bandwidth, packet loss, IOPS, storage latency | Có giới hạn ở hạ tầng không? |
| Autoscaling | Scale event, time to ready, replica count | Capacity có được bổ sung kịp thời không? |
| Business | Đơn trùng, giao dịch pending, invariant | Tải cao có làm sai dữ liệu hoặc nghiệp vụ không? |

Không dùng CPU thấp để kết luận hệ thống còn nhiều capacity nếu database đã bão hòa hoặc request đang chờ dependency. Ngược lại, CPU cao nhưng throughput và SLO vẫn ổn định có thể là hành vi thiết kế bình thường. Hãy tìm bottleneck thực tế bằng nhiều tín hiệu.

## 11. Ví dụ: xây ba profile cho order service

Giả sử nhóm có telemetry trong nhiều tuần và xác định:
- Normal load đại diện khoảng 400 RPS.
- Peak load dự kiến khoảng 1.200 RPS trong một chiến dịch.
- Qua thử nghiệm tăng tải, throughput bền vững dưới SLO khoảng 1.700 RPS.

Các profile có thể được thiết kế như sau:

### Normal load

- Ramp-up đến 400 RPS.
- Giữ operation mix đại diện trong 30 phút.
- Ghi baseline latency, success rate, resource usage và queue.
- Lặp soak dài hơn nếu mục tiêu là phát hiện memory leak hoặc drift.
- Tiêu chí: SLI nằm trong mục tiêu và tài nguyên không tăng bất thường.

### Peak load

- Ramp-up đến 1.200 RPS.
- Duy trì trong thời lượng gần với peak thực tế, ví dụ 45 phút.
- Giữ mix nghiệp vụ và data locality đại diện.
- Theo dõi autoscaling, dependency, queue và p95/p99.
- Tiêu chí: hành trình quan trọng đáp ứng SLO; backlog không tăng không kiểm soát và được xử lý sau khi tải giảm.

### Near-limit load

- Bắt đầu từ mức thấp hơn peak và tăng theo bậc, ví dụ mỗi bậc thêm 100–150 RPS.
- Giữ mỗi bậc đủ lâu để latency, throughput và queue thể hiện xu hướng.
- Dừng khi throughput không tăng tương ứng, latency vượt guardrail hoặc tài nguyên tiến gần ngưỡng an toàn.
- Ghi lại mức cao nhất duy trì được theo SLO và mức bắt đầu suy giảm.
- Không tiếp tục đẩy tải khi điều kiện dừng đã kích hoạt.

Nếu capacity bền vững được đo là 1.700 RPS, headroom tại peak 1.200 RPS xấp xỉ 29,4%. Nhưng nếu một zone mất và capacity còn lại chỉ 1.100 RPS, hệ thống không đủ headroom cho peak trong trạng thái failover. Đây là phát hiện quan trọng để điều chỉnh phân bố replica hoặc kế hoạch capacity.

## 12. Dùng workload levels trong kiểm thử độ tin cậy

Ba mức tải cần được kết hợp với failure mode:

| Failure mode | Normal | Peak | Near-limit |
|---|---|---|---|
| Dependency timeout | Đo ảnh hưởng cơ bản và recovery | Xem timeout/retry có làm vi phạm SLO khi nhu cầu cao | Kiểm tra retry storm và cạn pool khi hệ thống ít headroom |
| Một replica dừng | Xác minh failover cơ bản | Kiểm tra replica còn lại có đủ capacity | Xác định liệu failover có đẩy hệ thống qua saturation |
| Database latency tăng | Đo tác động nền | Kiểm tra queue và connection pool ở tải dự kiến | Xác định điểm nghẽn và cơ chế từ chối/backpressure |
| Queue backlog | Kiểm tra consumer xử lý bình thường | Kiểm tra tốc độ drain sau peak | Kiểm tra backlog tăng và thời gian phục hồi |
| Autoscaling delay | Quan sát scale từ baseline | Kiểm tra capacity có theo kịp peak | Xác định giới hạn quota và thời gian khởi động |
| Network packet loss | Đo độ nhạy của request | Kiểm tra retry và dependency khi tải cao | Kiểm tra lỗi dây chuyền và bảo vệ tài nguyên |

Không phải lúc nào cũng nên chạy near-limit cùng fault injection. Nếu mục tiêu là cô lập tác động của một lỗi, hãy bắt đầu ở normal hoặc peak để hiểu hành vi. Chỉ kết hợp fault với near-limit khi có giả thuyết cụ thể, guardrail chặt và môi trường đủ cô lập. Kết hợp nhiều điều kiện cùng lúc có thể làm khó xác định nguyên nhân khi kết quả không đạt.

## 13. Mẫu workload profile

Có thể mô tả ba mức tải trong một manifest để các run dùng cùng định nghĩa:

~~~yaml
service: order-api
profile_version: 1
operation_mix:
  browse: 0.55
  cart_update: 0.20
  create_order: 0.15
  payment_status: 0.10

normal:
  source: representative-production-window
  arrival_rate_rps: 400
  duration_minutes: 30
  ramp_up_minutes: 5
  objective: establish-baseline
  acceptance:
    - critical-journey-slo-met
    - queue-depth-stable

peak:
  source: forecasted-campaign-peak
  arrival_rate_rps: 1200
  duration_minutes: 45
  ramp_up_minutes: 10
  objective: validate-expected-high-demand
  acceptance:
    - critical-journey-slo-met
    - no-unbounded-backlog
    - recovery-to-baseline-after-load

near_limit:
  method: stepped-arrival-rate
  start_rps: 900
  step_rps: 100
  step_duration_minutes: 10
  stop_conditions:
    - latency-p99-exceeds-approved-threshold
    - error-rate-exceeds-safety-threshold
    - sustained-throughput-stops-increasing
    - resource-guardrail-reached
  objective: identify-saturation-knee-and-sustainable-capacity

environment:
  topology: recorded-per-run
  dataset_version: orders-fixture-v3
  generator_model: open-arrival-rate
  run_id_required: true
~~~

Giá trị chỉ là ví dụ. Profile thật cần phản ánh dữ liệu vận hành, SLO, thời lượng peak và giới hạn an toàn đã thống nhất. Không dùng profile này làm tải mặc định cho môi trường khác.

## 14. Những sai lầm thường gặp

- **Đồng nhất normal với average:** trung bình có thể che giấu các khoảng tải cao thường xuyên hoặc các hành trình nặng.
- **Coi peak là burst:** peak kéo dài và spike ngắn tạo áp lực khác nhau lên autoscaling, queue và tài nguyên.
- **Chọn peak chỉ từ một ngày:** có thể bỏ qua mùa vụ, chiến dịch hoặc lịch batch job.
- **Dùng RPS làm mô tả workload duy nhất:** operation mix, payload, concurrency và dependency mới quyết định phần lớn áp lực thực tế.
- **Coi near-limit là một phần trăm CPU cố định:** bottleneck có thể ở database, network, queue, memory hoặc quota.
- **Dùng throughput cực đại trong vài giây làm capacity:** cần kiểm tra khả năng duy trì trong cửa sổ steady-state.
- **Bỏ qua tải sau failover:** hệ thống có thể đủ capacity khi khỏe nhưng thiếu headroom khi một zone hoặc replica mất.
- **Chỉ theo dõi hạ tầng:** CPU/memory ổn định không chứng minh hành trình nghiệp vụ hoặc dữ liệu đúng.
- **Tăng tải quá nhanh:** generator hoặc môi trường có thể bị quá tải trước khi đo được giới hạn của dịch vụ.
- **Không đặt stop condition:** near-limit test có thể làm backlog hoặc lỗi lan ra ngoài phạm vi.
- **Không kiểm tra ramp-down:** queue và retry có thể tiếp tục gây suy giảm sau khi tải giảm.
- **So sánh profile không tương đương:** thay đổi dataset, topology hoặc operation mix làm kết quả giữa các run không còn trực tiếp so sánh được.

## 15. Checklist thiết kế normal, peak và near-limit workload

- [ ] Normal load được xác định từ cửa sổ vận hành đại diện, không chỉ từ một giá trị trung bình.
- [ ] Peak load có nguồn rõ ràng: lịch sử, forecast, chiến dịch hoặc yêu cầu thiết kế.
- [ ] Peak sustained và spike/burst được phân biệt.
- [ ] Near-limit được xác định bằng capacity và SLO, không chỉ bằng CPU utilization.
- [ ] Arrival rate, concurrency, throughput và backlog được định nghĩa riêng.
- [ ] Operation mix, payload, data shape và dependency profile có tính đại diện.
- [ ] Ramp-up, steady-state, duration và ramp-down được xác định.
- [ ] SLI/SLO và tiêu chí đạt được ghi cho từng profile.
- [ ] Có metric cho latency, error, queue, resource và business invariant.
- [ ] Capacity bền vững được đo trong cửa sổ đủ dài.
- [ ] Headroom được tính theo cùng workload profile và điều kiện topology.
- [ ] Đã xem xét capacity sau failover hoặc khi mất một failure domain.
- [ ] Near-limit có guardrail và stop condition được thống nhất trước.
- [ ] Mọi run ghi phiên bản, cấu hình, topology, dữ liệu và Run ID.
- [ ] Sau khi giảm tải, backlog và hành trình nghiệp vụ trở lại trạng thái ổn định.

## 16. Ghi nhớ

Normal load mô tả nhu cầu thường gặp và tạo baseline. Peak load mô tả nhu cầu cao dự kiến cần được phục vụ trong một khoảng thời gian có ý nghĩa. Near-limit load đưa hệ thống đến gần vùng bão hòa để tìm capacity boundary, headroom và cách suy giảm. Spike/burst là dạng biến động nhanh cần được mô hình hóa riêng khi có liên quan.

Một workload profile có ý nghĩa phải bao gồm arrival rate, concurrency, throughput, operation mix, dữ liệu, dependency và thời lượng. Đánh giá từng mức bằng SLI/SLO, queue, latency, error, tài nguyên và tính đúng đắn nghiệp vụ. Khi lập kế hoạch capacity, hãy kiểm tra cả trạng thái bình thường, peak và degraded/failover; capacity còn lại sau sự cố mới cho biết hệ thống có đủ headroom để tiếp tục phục vụ hay không.
