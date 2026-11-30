# Lập kế hoạch dung lượng, dự phòng tài nguyên và kiểm thử ngưỡng quá tải

Một hệ thống có thể đáp ứng tốt khi lượng người dùng thấp nhưng chậm, lỗi hoặc ngừng phục vụ khi tải tăng. Nguyên nhân thường không chỉ là thiếu CPU hay RAM. Một dịch vụ có thể hết kết nối cơ sở dữ liệu, bão hòa I/O, đầy hàng đợi, chạm giới hạn file descriptor hoặc mất năng lực dự phòng khi một máy chủ hay một vùng triển khai gặp sự cố.

**Lập kế hoạch dung lượng (capacity planning)** là quá trình ước lượng nhu cầu tài nguyên trong hiện tại và tương lai, xác định năng lực hệ thống có thể duy trì theo các mục tiêu chất lượng dịch vụ, rồi chuẩn bị mức dự phòng phù hợp. **Headroom** là phần năng lực còn lại sau khi đáp ứng tải dự kiến. **Kiểm thử ngưỡng quá tải** giúp xác định hệ thống bắt đầu vi phạm mục tiêu hiệu năng ở mức tải nào và cách hệ thống suy giảm hoặc phục hồi khi nhu cầu vượt năng lực.

Ba hoạt động này gắn chặt với nhau. Dự báo tải cho biết cần bao nhiêu năng lực; dự phòng giúp hệ thống chịu được biến động và sự cố; kiểm thử xác nhận các giả định bằng số liệu đo được. Mục tiêu là tìm được mức tải có thể phục vụ ổn định, duy trì thời gian phản hồi và tỷ lệ lỗi trong giới hạn đã đặt, kể cả khi có tăng đột biến hoặc mất một phần tài nguyên.

## 1. Dung lượng là gì?

Dung lượng của hệ thống là lượng công việc mà hệ thống có thể xử lý trong một khoảng thời gian với chất lượng chấp nhận được. Không nên đồng nhất dung lượng với số CPU, dung lượng RAM hay băng thông ghi trên thông số thiết bị.

Ví dụ, một API có thể nhận 2.000 yêu cầu mỗi giây nhưng chỉ duy trì độ trễ thấp cho 700 yêu cầu mỗi giây. Ở mức cao hơn, hàng đợi tăng, thời gian chờ database kéo dài và tỷ lệ timeout tăng. Nếu mục tiêu dịch vụ quy định p95 dưới 300 ms và tỷ lệ lỗi dưới 1%, dung lượng bền vững của API phải được xác định tại mức tải vẫn thỏa các mục tiêu đó, chứ không phải tại mức thông lượng tối đa trước khi tiến trình sập.

Cần phân biệt một số khái niệm:

- **Nhu cầu tải (demand):** lượng công việc mà người dùng, ứng dụng hoặc hệ thống phụ trợ yêu cầu trong một khoảng thời gian.
- **Năng lực danh nghĩa (nominal capacity):** năng lực theo cấu hình hoặc thông số lý thuyết của tài nguyên.
- **Năng lực đo được (measured capacity):** năng lực quan sát trong điều kiện thử nghiệm cụ thể.
- **Năng lực bền vững (sustainable capacity):** mức tải hệ thống có thể phục vụ liên tục mà vẫn thỏa các SLI/SLO và giới hạn vận hành.
- **Năng lực dự phòng (reserve capacity):** phần năng lực được giữ lại để hấp thụ burst, tăng trưởng, biến động hoặc sự cố.
- **Điểm bão hòa (saturation point):** vùng mà tài nguyên hoặc thành phần bắt đầu không thể đáp ứng thêm nhu cầu mà không làm hàng đợi, độ trễ hoặc lỗi tăng nhanh.

Một hệ thống có thể có năng lực CPU còn dư nhưng vẫn hết dung lượng dịch vụ do database đã chạm giới hạn kết nối. Vì vậy, cần đo năng lực theo toàn bộ đường đi của yêu cầu và xác định thành phần giới hạn trước khi quyết định mở rộng.

## 2. Bắt đầu từ mục tiêu dịch vụ và mô hình tải

Lập kế hoạch dung lượng nên bắt đầu bằng câu hỏi hệ thống cần phục vụ loại công việc nào và chất lượng tối thiểu cần duy trì. Một con số request per second riêng lẻ không thể mô tả đầy đủ trải nghiệm của người dùng.

### 2.1. SLI, SLO và ngưỡng chấp nhận

**SLI (Service Level Indicator)** là chỉ số đo chất lượng dịch vụ, ví dụ:

- Throughput: số yêu cầu hoặc giao dịch hoàn thành mỗi giây.
- Latency: thời gian từ khi nhận đến khi hoàn tất yêu cầu.
- Error rate: tỷ lệ yêu cầu thất bại hoặc trả kết quả sai.
- Availability: tỷ lệ thời gian hoặc yêu cầu dịch vụ có thể sử dụng.
- Saturation: mức độ tài nguyên hoặc hàng đợi đang tiến gần giới hạn.

**SLO (Service Level Objective)** là mục tiêu đặt cho một hoặc nhiều SLI. Ví dụ, p95 latency dưới 300 ms, p99 dưới 800 ms và tỷ lệ lỗi dưới 0,5% trong cửa sổ đo đã thống nhất.

SLO giúp xác định dung lượng có ý nghĩa. Nếu hệ thống tăng throughput nhưng p99 tăng lên vài giây, mục tiêu dịch vụ có thể đã bị vi phạm. Khi đó, mức throughput đo được không thể coi là dung lượng bền vững.

Nên ghi rõ phạm vi của từng mục tiêu: loại yêu cầu nào được đo, cửa sổ thời gian, cách xử lý timeout, lỗi từ client và các trường hợp loại trừ. Mục tiêu cũng cần phản ánh workload thực tế; một API đọc dữ liệu có thể có đặc tính rất khác API tạo đơn hàng hoặc xử lý ảnh.

### 2.2. Mô hình hóa workload

Workload mô tả công việc hệ thống thực hiện. Các thuộc tính quan trọng gồm:

- Số người dùng đồng thời và số phiên hoạt động.
- Tốc độ yêu cầu trung bình, đỉnh và mức tăng trong thời gian ngắn.
- Tỷ lệ giữa thao tác đọc, ghi, cập nhật và truy vấn phức tạp.
- Kích thước request/response và phân bố dữ liệu.
- Mức độ cache hit, cache miss và tỷ lệ truy cập dữ liệu nóng/lạnh.
- Tỷ lệ công việc đồng bộ và bất đồng bộ.
- Chu kỳ tải theo giờ, ngày, mùa hoặc chiến dịch.
- Thời gian xử lý và mức độ song song của từng loại yêu cầu.

Không nên chỉ dùng trung bình ngày để lập kế hoạch. Hai hệ thống có cùng tổng số yêu cầu mỗi ngày có thể có nhu cầu tài nguyên rất khác nếu một hệ thống phân bố đều còn hệ thống kia tập trung trong vài phút.

Một mô hình tải nên có ít nhất ba kịch bản:

| Kịch bản | Ý nghĩa | Cách dùng |
|---|---|---|
| Bình thường | Tải thường gặp trong vận hành | Lập ngân sách tài nguyên cơ sở |
| Cao điểm | Tải theo mùa, chiến dịch hoặc giờ cao điểm | Xác định năng lực phục vụ đỉnh |
| Căng thẳng/sự cố | Burst bất thường, tăng trưởng nhanh hoặc mất một phần hạ tầng | Kiểm tra headroom và khả năng suy giảm có kiểm soát |

Có thể bổ sung kịch bản tăng trưởng dự kiến trong 3, 6 hoặc 12 tháng, tùy chu kỳ đầu tư và tốc độ thay đổi workload.

## 3. Xác định năng lực bền vững và bottleneck

Năng lực của một hệ thống nhiều tầng bị giới hạn bởi thành phần không theo kịp nhu cầu. Một API có thể xử lý nhanh ở tầng ứng dụng nhưng phải chờ database; một dịch vụ có thể có CPU thấp nhưng bão hòa network hoặc storage.

### 3.1. Utilization, saturation và latency

Ba khái niệm thường được dùng khi đánh giá tài nguyên:

- **Utilization (mức sử dụng):** tỷ lệ năng lực đang được dùng, ví dụ CPU utilization 65%.
- **Saturation (mức bão hòa):** mức độ công việc phải chờ vì tài nguyên không đáp ứng kịp, thể hiện qua run queue, queue depth, pending requests hoặc connection wait.
- **Latency (độ trễ):** thời gian hoàn tất công việc, bao gồm thời gian xử lý và thời gian chờ.

Utilization cao không phải lúc nào cũng là lỗi nếu hệ thống vẫn giữ latency và error rate trong SLO. Ngược lại, utilization trung bình có thể che giấu một lõi CPU bị bão hòa, một ổ đĩa có hàng đợi dài hoặc một pool kết nối đã cạn.

Khi tài nguyên tiến gần bão hòa, độ trễ thường tăng nhanh do công việc phải chờ trong hàng đợi. Điều này giải thích vì sao một hệ thống có thể hoạt động tốt ở 60% tải nhưng phản hồi xấu rõ rệt khi tăng lên 90% hoặc 95%.

### 3.2. Tài nguyên cần lập kế hoạch

| Tài nguyên | Chỉ số cần theo dõi | Dấu hiệu gần giới hạn |
|---|---|---|
| CPU | Utilization theo lõi, run queue, throttling, thời gian CPU theo request | Run queue tăng, CPU throttling, latency tăng |
| RAM | Working set, RSS, page fault, cache, memory limit | Swap/paging tăng, OOM kill, GC kéo dài |
| Storage | IOPS, throughput, latency, queue depth, dung lượng | I/O wait, hàng đợi dài, thời gian ghi/đọc tăng |
| Network | Băng thông, packet rate, retransmission, drop, connection count | Interface bão hòa, packet loss, retransmission tăng |
| Database | Connection pool, query latency, lock wait, IOPS, replication lag | Pool cạn, truy vấn chờ, lock contention |
| Runtime | Thread/worker, file descriptor, heap, GC, event loop lag | Worker queue tăng, GC pause, lỗi cấp phát |
| Queue/broker | Message backlog, consumer lag, tốc độ xử lý | Backlog tăng liên tục, tuổi message tăng |
| Giới hạn nền tảng | Quota, pod limit, API rate limit, số địa chỉ IP | Không tạo thêm instance hoặc bị throttling |

Phải đo cả tài nguyên của từng thành phần và tài nguyên toàn cụm. Ví dụ, CPU trung bình của cụm có thể chỉ 45%, nhưng một node chứa các pod nóng có thể đã throttling. Tương tự, tổng RAM còn trống không bảo đảm một container có thể cấp phát thêm nếu nó đã chạm memory limit.

### 3.3. Tìm bottleneck theo đường đi yêu cầu

Một yêu cầu thường đi qua nhiều thành phần: load balancer, API gateway, ứng dụng, cache, database và dịch vụ bên ngoài. Nên đo thời gian ở từng chặng để tìm nơi tạo ra độ trễ hoặc hàng đợi.

~~~mermaid
flowchart LR
    U["Client"] --> LB["Load balancer"]
    LB --> A["Application"]
    A --> C["Cache"]
    A --> DB["Database"]
    A --> Q["Message broker"]
    DB --> S["Storage"]
~~~

Ví dụ, p95 của API tăng từ 150 ms lên 900 ms. Trace cho thấy 700 ms nằm trong truy vấn database, trong khi CPU ứng dụng chỉ 40%. Tăng số replica ứng dụng có thể làm số kết nối database tăng và khiến tình trạng xấu hơn. Biện pháp đúng cần xem query plan, index, lock, pool kết nối hoặc năng lực database.

Cần xác định bottleneck theo nhiều phép đo, không chỉ dựa vào một biểu đồ utilization. Thử nghiệm thay đổi một yếu tố trong điều kiện kiểm soát có thể giúp xác nhận giả thuyết: nếu tăng CPU không cải thiện throughput nhưng giảm thời gian chờ storage thì có thể storage mới là giới hạn.

## 4. Lập kế hoạch headroom và dự phòng tài nguyên

**Headroom** là phần năng lực còn lại giữa năng lực bền vững và nhu cầu dự kiến. Headroom cho phép hệ thống hấp thụ burst, sai số dự báo, biến động workload và một phần sự cố mà không lập tức vi phạm SLO.

Có thể mô tả đơn giản:

\[
H=C-D
\]

Trong đó:

- \(C\) là năng lực bền vững đã đo trong điều kiện và SLO xác định.
- \(D\) là nhu cầu tải dự kiến trong cùng đơn vị thời gian.
- \(H\) là headroom còn lại.

Tỷ lệ headroom so với năng lực là:

\[
H_r=\frac{C-D}{C}\times 100\%
\]

Ví dụ, nếu một dịch vụ có năng lực bền vững 1.000 request/giây và tải cao điểm dự kiến là 700 request/giây, headroom là 300 request/giây, tương đương 30% năng lực.

Các công thức này là cách biểu diễn đơn giản. Trong hệ thống thực, năng lực không phải một con số cố định: nó phụ thuộc loại request, phân bố dữ liệu, cache hit, số replica, trạng thái phụ thuộc và SLO. Nên tính riêng cho từng tài nguyên giới hạn và kiểm tra năng lực đầu cuối của toàn hệ thống.

### 4.1. Chọn mức headroom

Không có một tỷ lệ headroom phù hợp với mọi hệ thống. Mức dự phòng phụ thuộc vào:

- Độ biến động và khả năng dự báo của workload.
- Tốc độ autoscaling hoặc thời gian cần để bổ sung máy chủ.
- Mức độ quan trọng của dịch vụ và hậu quả khi vi phạm SLO.
- Khả năng chịu lỗi khi mất node, zone hoặc một thành phần phụ trợ.
- Thời gian khôi phục, thời gian mua/cấp phát tài nguyên và giới hạn ngân sách.
- Độ tin cậy của số liệu benchmark và độ giống nhau giữa môi trường thử nghiệm với production.

Dịch vụ có tải biến động mạnh hoặc thời gian mở rộng dài cần headroom lớn hơn. Dịch vụ có autoscaling nhanh, workload ổn định và khả năng giảm tải tốt có thể vận hành với mức dự phòng khác. Quyết định phải dựa trên dữ liệu kiểm thử và mục tiêu kinh doanh.

### 4.2. Dự phòng N+1 và khả năng chịu lỗi

Dự phòng N+1 nghĩa là hệ thống có đủ năng lực để đáp ứng tải mục tiêu khi mất một đơn vị tài nguyên đã xác định, chẳng hạn một node hoặc một instance. Nếu mỗi instance có năng lực bền vững \(c\), tải dự kiến là \(D\), và mục tiêu sử dụng tối đa là \(u\), số instance hoạt động tối thiểu để phục vụ tải là:

\[
N=\left\lceil\frac{D}{c\,u}\right\rceil
\]

Nếu cần chịu được mất một instance mà vẫn phục vụ đủ tải, tổng số instance cần có ít nhất:

\[
N_{N+1}=N+1
\]

Ví dụ, một API cần phục vụ 800 request/giây. Mỗi instance đã được kiểm thử có thể duy trì 250 request/giây trong SLO. Nhóm vận hành đặt mục tiêu tải không vượt 65% năng lực bền vững để giữ headroom:

\[
N=\left\lceil\frac{800}{250\times0.65}\right\rceil
=\lceil4.92\rceil=5
\]

Cần 5 instance để phục vụ tải mục tiêu trong điều kiện bình thường. Nếu phải chịu mất một instance mà vẫn duy trì cùng mục tiêu, cần 6 instance. Khi một instance mất, 5 instance còn lại có tổng năng lực theo giả định là 1.250 request/giây; mức sử dụng theo năng lực bền vững là 64%.

Phép tính này giả định các instance có năng lực tương đương và không có bottleneck dùng chung. Nếu database, network hoặc load balancer không có dự phòng tương ứng, thêm một instance ứng dụng chưa tạo ra khả năng chịu lỗi đầu cuối.

### 4.3. Dự phòng theo vùng và phụ thuộc

N+1 ở cấp instance không tương đương khả năng chịu mất cả một availability zone. Nếu 6 instance được phân bố 5 ở zone A và 1 ở zone B, mất zone A vẫn làm mất phần lớn năng lực. Với yêu cầu chịu lỗi theo zone, cần tính số instance còn lại sau khi mất zone lớn nhất và kiểm tra capacity của network, database, storage, load balancer và các dịch vụ phụ thuộc.

Một số câu hỏi cần trả lời:

- Sau khi mất một node, số pod còn lại có đủ CPU và RAM không?
- Pod có thể được lập lịch sang node còn sống hay bị giới hạn bởi quota?
- Database có replica đủ năng lực đọc/ghi và cơ chế failover đã được kiểm thử chưa?
- Storage có chịu được số IOPS tăng thêm khi node hoặc zone khác mất không?
- Đường mạng và load balancer có còn đủ băng thông không?
- DNS, secrets, registry và control plane có tạo ra điểm lỗi chung không?

Dự phòng phải bao gồm cả tài nguyên và đường phục hồi. Một hệ thống có đủ máy dự phòng nhưng không thể khởi động workload trên đó vì thiếu IP, quota hoặc dung lượng storage vẫn không đạt mục tiêu chịu lỗi.

## 5. Dự báo tăng trưởng và lập kế hoạch theo kịch bản

Dự báo dung lượng cần kết hợp dữ liệu vận hành, kế hoạch sản phẩm và mức tăng trưởng dự kiến. Có thể bắt đầu từ chuỗi thời gian của request rate, số người dùng, kích thước dữ liệu, throughput queue và tài nguyên tiêu thụ.

Một phương pháp đơn giản là dùng tốc độ tăng trưởng kép:

\[
D_t=D_0(1+g)^t
\]

Trong đó \(D_0\) là nhu cầu hiện tại, \(g\) là tốc độ tăng trưởng theo kỳ và \(t\) là số kỳ dự báo. Nếu tải tăng trung bình 5% mỗi tháng, nhu cầu sau 6 tháng được ước lượng bằng \(D_0(1.05)^6\). Đây chỉ là mô hình xu hướng; cần điều chỉnh khi có mùa vụ, chiến dịch, thay đổi sản phẩm hoặc thay đổi hiệu quả phần mềm.

Nên xây dựng các kịch bản:

| Kịch bản | Giả định | Quyết định cần chuẩn bị |
|---|---|---|
| Cơ sở | Tăng trưởng gần xu hướng hiện tại | Ngân sách và lịch bổ sung tài nguyên |
| Cao | Tăng trưởng nhanh hoặc chiến dịch thành công | Mở rộng trước, tăng quota, kiểm tra database và network |
| Xấu | Burst lớn, tăng lỗi phụ thuộc hoặc mất node/zone | Dự phòng, load shedding, ưu tiên chức năng quan trọng |
| Cải thiện | Tối ưu code, cache hoặc query làm giảm tài nguyên mỗi request | Cập nhật benchmark và có thể trì hoãn mở rộng |

Cần xem xét cả tăng trưởng theo số yêu cầu và tăng trưởng chi phí trên mỗi yêu cầu. Một phiên bản mới có thể làm mỗi request tốn gấp đôi CPU hoặc tạo thêm truy vấn database. Khi đó, số người dùng không đổi nhưng nhu cầu tài nguyên vẫn tăng.

Kế hoạch nên có mốc kích hoạt cụ thể, chẳng hạn khi forecast 90 ngày vượt 75% năng lực bền vững, khi p95 tiến gần SLO hoặc khi lead time cấp tài nguyên dài hơn thời gian headroom còn lại. Các ngưỡng này cần được hiệu chỉnh theo dữ liệu của hệ thống.

## 6. Kiểm thử tải và xác định ngưỡng quá tải

Benchmark đơn lẻ không đủ để xác định dung lượng. Cần kiểm thử với workload đại diện, quan sát chất lượng theo từng mức tải và xác định điểm mà hệ thống không còn thỏa SLO.

### 6.1. Các loại kiểm thử

| Loại kiểm thử | Mục tiêu | Đặc điểm tải |
|---|---|---|
| Baseline test | Đo trạng thái cơ sở và kiểm tra môi trường | Tải thấp, ổn định |
| Load test | Xác nhận hệ thống chịu được tải dự kiến | Tăng đến mức mục tiêu và duy trì |
| Stress test | Tìm giới hạn và cách suy giảm khi vượt năng lực | Tăng tải vượt mức dự kiến |
| Spike test | Kiểm tra burst đột ngột | Tăng rất nhanh rồi giảm |
| Soak/endurance test | Phát hiện rò rỉ và suy giảm dài hạn | Duy trì tải trong nhiều giờ hoặc lâu hơn |
| Breakpoint/capacity test | Xác định ngưỡng bắt đầu vi phạm mục tiêu | Tăng theo bậc, đo SLO ở mỗi bậc |
| Failover test | Kiểm tra dự phòng khi mất tài nguyên | Tạo tải và loại bỏ một node/zone/phụ thuộc theo kịch bản |

Load test trả lời hệ thống có phục vụ tải dự kiến không. Stress test cho biết điều gì xảy ra khi vượt giới hạn. Soak test tìm lỗi chỉ xuất hiện sau thời gian dài. Failover test xác nhận năng lực còn lại sau sự cố. Những phép thử này bổ sung cho nhau.

### 6.2. Thiết kế workload đại diện

Một bài kiểm thử có ý nghĩa cần mô phỏng:

- Tỷ lệ các loại yêu cầu gần với production.
- Kích thước payload và phân bố dữ liệu thực tế.
- Tỷ lệ cache hit/miss và dữ liệu nóng/lạnh.
- Số người dùng đồng thời, think time và tốc độ phát yêu cầu.
- Quá trình đăng nhập, tạo phiên, đọc, ghi và các thao tác phụ thuộc.
- Các mẫu burst, retry và timeout có thể xảy ra.
- Thời gian warm-up để cache, JIT, connection pool và autoscaling ổn định.

Nếu chỉ gửi một endpoint đơn giản với dữ liệu nhỏ, kết quả có thể đánh giá quá cao năng lực của hệ thống. Ví dụ, API đọc một bản ghi cache có thể xử lý rất nhiều request/giây, nhưng workload tạo đơn hàng phải ghi database, phát message và thực hiện kiểm tra tồn kho nên có năng lực thấp hơn.

### 6.3. Closed-loop và open-loop load

Trong mô hình **closed-loop**, mỗi virtual user gửi yêu cầu tiếp theo sau khi yêu cầu trước hoàn tất. Khi hệ thống chậm, tốc độ phát yêu cầu tự giảm. Cách này phù hợp mô phỏng người dùng có think time, nhưng có thể che giấu mức tải mà hệ thống thực sự phải đối mặt.

Trong mô hình **open-loop**, bộ tạo tải phát yêu cầu theo tốc độ định trước, độc lập với thời gian phản hồi. Cách này hữu ích khi kiểm tra dịch vụ nhận event hoặc request theo dòng đến. Nếu hệ thống không xử lý kịp, hàng đợi tăng và độ trễ phản ánh rõ sự thiếu năng lực.

Khi chọn mô hình cần ghi rõ cách tạo tải. Một bài kiểm thử không kiểm soát được tốc độ phát yêu cầu có thể dẫn đến kết luận sai về throughput và latency. Cần tránh coordinated omission: nếu bộ tạo tải ngừng gửi trong lúc hệ thống chậm, phép đo có thể bỏ sót những khoảng thời gian mà người dùng thực tế vẫn phải chờ.

## 7. Xác định ngưỡng quá tải và hành vi suy giảm

Ngưỡng quá tải không nhất thiết là thời điểm tiến trình crash. Trong vận hành, hệ thống đã quá tải khi không còn thỏa mục tiêu dịch vụ, ví dụ p95 vượt 300 ms, error rate vượt 1% hoặc hàng đợi tăng liên tục dù tải đầu vào ổn định.

Có thể xác định ngưỡng theo quy trình:

1. Chạy baseline ở mức tải thấp để kiểm tra tính đúng đắn và đo chi phí cơ sở.
2. Tăng tải theo từng bậc, ví dụ 20%, 40%, 60%, 80%, 100% và cao hơn so với tải mục tiêu.
3. Giữ mỗi bậc đủ lâu để hàng đợi và tài nguyên đạt trạng thái quan sát được.
4. Ghi throughput hoàn thành, p50/p95/p99 latency, error rate, CPU, memory, I/O, network và queue depth.
5. Xác định mức cao nhất vẫn thỏa SLO trong khoảng duy trì đã chọn.
6. Tăng tiếp để quan sát điểm bão hòa và cách hệ thống thất bại.
7. Giảm tải để kiểm tra thời gian phục hồi và khả năng xóa backlog.

Năng lực bền vững là mức tải cao nhất mà hệ thống duy trì được trong thời gian xác định mà vẫn đáp ứng SLO và không tạo backlog tăng không kiểm soát. Điểm quá tải có thể xuất hiện sớm hơn điểm crash.

### 7.1. Hàng đợi và định luật Little

Khi tốc độ yêu cầu đến gần hoặc vượt tốc độ xử lý, công việc tích tụ trong hàng đợi. Định luật Little mô tả quan hệ trong một hệ thống ổn định:

\[
L=\lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình trong hệ thống, gồm cả công việc đang xử lý và đang chờ.
- \(\lambda\) là throughput trung bình của hệ thống trong trạng thái ổn định.
- \(W\) là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu một dịch vụ hoàn tất trung bình 200 yêu cầu/giây và thời gian trung bình từ lúc vào đến lúc ra là 0,25 giây, số yêu cầu trung bình đang ở trong hệ thống là khoảng 50.

Nếu tốc độ đến lớn hơn tốc độ xử lý trong thời gian kéo dài, hệ thống không còn ở trạng thái ổn định và backlog sẽ tăng. Hàng đợi không giới hạn có thể tiêu thụ bộ nhớ, làm tăng latency và cuối cùng gây lỗi dây chuyền. Vì vậy, cần giới hạn hàng đợi, đặt timeout, áp dụng backpressure và từ chối sớm khi không còn năng lực.

### 7.2. Hành vi khi quá tải

Một hệ thống được thiết kế tốt cần có hành vi suy giảm có kiểm soát:

- **Backpressure:** báo ngược cho thành phần gửi rằng hệ thống đang bận để giảm tốc độ đưa thêm công việc.
- **Load shedding:** từ chối hoặc loại bỏ công việc ít quan trọng khi vượt ngưỡng.
- **Rate limiting:** giới hạn tốc độ theo người dùng, tenant, API hoặc loại thao tác.
- **Bulkhead:** giới hạn tài nguyên riêng cho từng nhóm chức năng để một nhóm không chiếm hết tài nguyên của nhóm khác.
- **Bounded queue:** giới hạn kích thước hàng đợi và xác định cách xử lý khi đầy.
- **Timeout và retry có kiểm soát:** giới hạn thời gian chờ, dùng exponential backoff và jitter để tránh retry storm.
- **Graceful degradation:** tắt tính năng phụ hoặc trả kết quả rút gọn để duy trì chức năng quan trọng.

Không nên retry mọi lỗi ngay lập tức. Khi dịch vụ đã quá tải, retry đồng loạt có thể làm lượng yêu cầu tăng thêm và kéo dài sự cố. Client nên phân biệt lỗi có thể thử lại với lỗi không thể phục hồi, dùng deadline và giới hạn số lần thử.

## 8. Ví dụ tính dung lượng và headroom

Giả sử một dịch vụ đặt hàng có workload cao điểm dự kiến 800 request/giây. Kiểm thử với dữ liệu đại diện cho thấy một instance duy trì được 250 request/giây trong SLO. Đội vận hành đặt mục tiêu mức sử dụng không vượt 65% năng lực bền vững ở trạng thái bình thường.

Số instance cần thiết khi không tính dự phòng sự cố:

\[
N=\left\lceil\frac{800}{250\times0.65}\right\rceil=5
\]

Để chịu được mất một instance, triển khai 6 instance. Khi tất cả hoạt động, tổng năng lực bền vững danh nghĩa là 1.500 request/giây. Mục tiêu tải 800 request/giây tương đương khoảng 53,3% tổng năng lực. Khi mất một instance, còn 1.250 request/giây năng lực; tải 800 request/giây tương đương 64%.

Tuy nhiên, phép tính này chỉ hợp lệ nếu:

- Các instance có năng lực tương đương trong workload thực tế.
- Load balancer phân phối tải tương đối đều.
- Database, cache, broker và network chịu được tải khi còn 5 instance.
- Việc mất một instance không làm mất thêm một tài nguyên dùng chung.
- Benchmark được thực hiện trong môi trường gần production và với cùng giới hạn CPU/memory.

Nếu database chỉ chịu được 600 request/giây, thêm instance ứng dụng không làm hệ thống đạt 800 request/giây. Cần đo và mở rộng bottleneck ở database hoặc giảm chi phí truy vấn trước.

## 9. Quy trình kiểm thử ngưỡng quá tải an toàn

Kiểm thử stress có thể làm cạn tài nguyên hoặc gây ảnh hưởng đến người dùng nếu chạy không kiểm soát. Trước khi thử nghiệm cần xác định phạm vi, môi trường, thời gian, giới hạn tải và điều kiện dừng.

Một quy trình có thể gồm:

1. **Xác định mục tiêu:** đo năng lực bền vững, xác định bottleneck, kiểm tra autoscaling hay kiểm tra failover.
2. **Chọn môi trường:** ưu tiên môi trường thử nghiệm có cấu hình, dữ liệu và phụ thuộc gần production. Nếu thử trên production, cần quy trình phê duyệt và giới hạn tác động riêng.
3. **Chuẩn bị dữ liệu:** dùng dữ liệu đại diện, tránh dữ liệu cá nhân hoặc bí mật thật nếu không cần thiết.
4. **Thiết lập tải:** chọn mô hình open-loop/closed-loop, tỷ lệ request, concurrency, ramp-up và thời gian giữ tải.
5. **Đặt ngưỡng dừng:** dừng khi error rate, latency, CPU, memory, queue depth hoặc ảnh hưởng dịch vụ vượt giới hạn an toàn.
6. **Giám sát toàn đường đi:** thu thập metric ở client, load balancer, ứng dụng, database, broker, storage và network.
7. **Thử vượt ngưỡng có kiểm soát:** chỉ tăng tải sau khi mức trước ổn định và không có dấu hiệu gây hại ngoài dự kiến.
8. **Giảm tải và xác nhận phục hồi:** kiểm tra backlog, kết nối, memory, error rate và latency trở lại bình thường.
9. **Lưu kết quả:** ghi phiên bản ứng dụng, cấu hình, loại dữ liệu, số instance, tải phát, SLO và các giới hạn đã gặp.

Nên có người chịu trách nhiệm dừng bài test và một kênh liên lạc vận hành trong suốt thử nghiệm. Không nên chạy nhiều bài stress đồng thời lên cùng một database hoặc storage nếu chưa đánh giá tác động cộng dồn.

## 10. Đọc kết quả và chuyển thành kế hoạch dung lượng

Sau kiểm thử, kết quả cần chuyển thành quyết định cụ thể thay vì chỉ lưu một biểu đồ throughput.

Một báo cáo dung lượng nên nêu:

- Workload và cấu hình thử nghiệm.
- Năng lực bền vững theo SLO.
- Bottleneck đã xác định và bằng chứng đo.
- Headroom hiện tại và headroom sau khi tăng tải.
- Năng lực còn lại khi mất node hoặc zone theo kịch bản.
- Tốc độ tăng trưởng dự báo và thời điểm cần mở rộng.
- Chi phí mở rộng và phương án tối ưu trước khi thêm tài nguyên.
- Các giới hạn và giả định chưa được kiểm chứng.

Có thể đặt ngưỡng hành động như sau:

| Tín hiệu | Hành động gợi ý |
|---|---|
| Dự báo tải 90 ngày vượt 75% năng lực bền vững | Lập kế hoạch mở rộng hoặc tối ưu |
| p95 tiến gần SLO trong giờ cao điểm | Tìm bottleneck và kiểm tra headroom |
| Queue backlog tăng liên tục | Kiểm tra tốc độ consumer, giới hạn hàng đợi và backpressure |
| Một node vượt ngưỡng trong khi cụm còn dư | Cân bằng tải hoặc phân bố lại workload |
| Mất một node làm vi phạm SLO | Tăng dự phòng hoặc điều chỉnh phân bố tài nguyên |
| Chi phí tăng nhanh hơn nhu cầu | Kiểm tra hiệu quả mỗi request, cache, query và quyền sử dụng tài nguyên |

Các ngưỡng trong bảng chỉ là ví dụ để xây dựng quy tắc vận hành; mỗi hệ thống cần đặt giá trị dựa trên SLO, lead time và dữ liệu thực tế. Nên tự động hóa cảnh báo theo xu hướng và forecast, nhưng vẫn cần xem xét thay đổi workload và các đợt triển khai trước khi mở rộng.

## 11. Kết nối capacity planning với autoscaling

Autoscaling có thể bổ sung instance hoặc tăng tài nguyên khi tải tăng. Tuy nhiên, autoscaling không loại bỏ nhu cầu lập kế hoạch dung lượng.

Autoscaling có độ trễ: hệ thống phải thu thập metric, đưa ra quyết định, cấp tài nguyên, khởi động instance và chờ instance ready. Nếu burst xảy ra nhanh hơn thời gian mở rộng, headroom hiện có phải hấp thụ tải trong khoảng chờ đó.

Một chính sách autoscaling cần xem xét:

- Metric kích hoạt: CPU, memory, request rate, queue depth hoặc custom metric.
- Ngưỡng và cửa sổ quan sát để tránh scale liên tục.
- Thời gian khởi động instance và thời gian warm-up.
- Giới hạn min/max replica, quota và năng lực vùng triển khai.
- Khả năng database và phụ thuộc chịu được số replica tăng thêm.
- Scale-in an toàn, drain traffic và hoàn tất công việc đang xử lý.

Scale out ứng dụng có thể làm tăng kết nối database hoặc tốc độ tiêu thụ message. Nếu database là bottleneck, tăng replica ứng dụng có thể làm database quá tải nhanh hơn. Autoscaling nên được thiết kế theo năng lực toàn chuỗi và có giới hạn để tránh khuếch đại sự cố.

## Kết luận

Lập kế hoạch dung lượng bắt đầu từ workload và mục tiêu dịch vụ, sau đó đo năng lực bền vững, tìm bottleneck và ước lượng headroom. Dự phòng N+1 hoặc dự phòng theo zone giúp hệ thống tiếp tục phục vụ khi mất một phần tài nguyên, nhưng cần tính cả database, network, storage, quota và đường phục hồi.

Kiểm thử tải, stress, spike, soak, breakpoint và failover cung cấp bằng chứng để xác định ngưỡng quá tải. Hệ thống cần giữ latency, error rate và throughput trong SLO, đồng thời có hàng đợi giới hạn, backpressure, load shedding và retry có kiểm soát để suy giảm an toàn khi vượt năng lực.

Khi chuyển kết quả thử nghiệm thành kế hoạch vận hành, hãy ghi rõ tải đại diện, năng lực bền vững, headroom, kịch bản sự cố, giả định và ngưỡng mở rộng. Việc kết hợp dự báo, dự phòng và kiểm thử định kỳ giúp hệ thống đáp ứng tăng trưởng mà vẫn duy trì hiệu năng và độ tin cậy.
