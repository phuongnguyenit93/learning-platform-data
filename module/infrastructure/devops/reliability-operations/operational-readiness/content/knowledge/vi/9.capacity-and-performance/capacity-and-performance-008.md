# Đặt dự phòng năng lực theo rủi ro và thời gian phản ứng

Một dịch vụ có thể hoạt động ổn định ở tải hiện tại nhưng vẫn chưa sẵn sàng cho production nếu không còn đủ năng lực khi lưu lượng tăng, một vùng triển khai bị mất, phụ thuộc trở nên chậm hoặc đội vận hành cần thời gian để mở rộng hệ thống. Dự phòng năng lực (capacity headroom hoặc capacity reserve) tạo khoảng đệm giữa nhu cầu dự kiến và giới hạn mà hệ thống có thể phục vụ an toàn. Khoảng đệm này phải được xác định theo rủi ro, tốc độ biến động nhu cầu và thời gian cần để phát hiện, quyết định, cấp phát và đưa năng lực mới vào phục vụ.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, dự phòng capacity là một phần của đánh giá khả năng vận hành trước production. Đội ngũ cần chứng minh hệ thống chịu được tải đỉnh hợp lý, tăng trưởng trong thời gian phản ứng, một số lỗi thành phần hoặc vùng theo thiết kế, và có thể mở rộng trước khi người dùng chịu ảnh hưởng. Chỉ nói “có autoscaling” hoặc “còn 30% CPU” chưa đủ: phải biết bottleneck nằm ở đâu, autoscaling mất bao lâu, quota còn bao nhiêu và phần dự phòng có sẵn sau khi một miền lỗi bị mất hay không.

Không có một tỷ lệ dự phòng đúng cho mọi dịch vụ. Dịch vụ giao dịch quan trọng với tải biến động nhanh và thời gian cấp tài nguyên dài cần cách dự phòng khác một batch job có thể trì hoãn vài giờ. Mục tiêu là chọn mức capacity có thể giải thích bằng dữ liệu và rủi ro, sau đó kiểm chứng bằng load test, diễn tập và số liệu vận hành.

## 1. Hiểu capacity, headroom và reserve

### 1.1. Capacity và demand

**Capacity** là lượng công việc hệ thống có thể xử lý trong những điều kiện đã xác định mà vẫn đáp ứng tiêu chí chất lượng, chẳng hạn độ trễ, tỷ lệ lỗi và tính nhất quán. **Demand** là lượng công việc mà người dùng, hệ thống phụ thuộc hoặc lịch tác vụ tạo ra trong cùng khoảng thời gian.

Capacity không chỉ là số máy hoặc số pod. Nó có thể được đo bằng:

- Request mỗi giây, transaction mỗi giây hoặc job mỗi phút.
- CPU core, memory, số worker và số kết nối đồng thời.
- IOPS, throughput, dung lượng lưu trữ và tốc độ ghi dữ liệu.
- Số partition, consumer, message mỗi giây và độ sâu hàng đợi.
- Băng thông, số kết nối mạng, connection tracking hoặc giới hạn load balancer.
- Quota API, rate limit, concurrency, license hoặc giới hạn của nhà cung cấp.

Một dịch vụ có nhiều CPU vẫn có thể hết capacity nếu database connection pool đầy, storage IOPS chạm trần hoặc nhà cung cấp giới hạn request. Capacity đầu cuối bị giới hạn bởi thành phần nút thắt của luồng nghiệp vụ.

### 1.2. Headroom và capacity reserve

Headroom là phần năng lực còn lại trước khi hệ thống chạm giới hạn vận hành đã chọn. Capacity reserve là phần headroom được giữ có chủ đích để hấp thụ tải tăng, bất định hoặc lỗi đã dự liệu. Hai thuật ngữ thường được dùng gần nhau; trong bài này, headroom mô tả phần còn lại có thể đo được, còn reserve là phần được phân bổ và bảo vệ cho một mục tiêu rủi ro cụ thể.

Ví dụ, một nhóm đã kiểm thử một cụm có thể xử lý an toàn 1.000 request/giây ở tiêu chí độ trễ đã thống nhất. Nếu tải đỉnh dự kiến là 700 request/giây, headroom danh nghĩa là 300 request/giây. Nhưng nếu 200 request/giây trong phần đó cần được giữ cho tăng trưởng và lỗi một node, phần capacity có thể dùng cho một đợt tăng tải bất thường chỉ còn 100 request/giây.

Không nên tính headroom từ giới hạn lý thuyết hoặc cấu hình tối đa. Cần dùng safe capacity đã được đo ở ngưỡng chất lượng chấp nhận được. Khi CPU đạt 100% nhưng độ trễ đã vượt SLO từ 65%, safe capacity phải được xác định quanh vùng 65% đó, không phải lấy 100% làm mốc.

### 1.3. Utilization, saturation và bottleneck

Utilization mô tả mức sử dụng tài nguyên so với năng lực được cấp. Saturation phản ánh mức tranh chấp hoặc hàng đợi tích tụ khi nhu cầu vượt khả năng xử lý tức thời. Hai dịch vụ có utilization trung bình 60% có thể có rủi ro khác nhau: một dịch vụ có tải đều, dịch vụ kia có burst ngắn khiến queue và latency tăng mạnh.

Theo dõi cả:

- Giá trị trung bình và percentile cao như p95/p99 theo cửa sổ phù hợp.
- Thời gian ở gần ngưỡng, số lần chạm ngưỡng và tốc độ tăng.
- Queue depth, wait time, connection pool wait và retry rate.
- Latency và error rate của luồng nghiệp vụ khi tài nguyên tăng tải.
- Tài nguyên phụ thuộc và quota ở các lớp ngoài ứng dụng.

Bottleneck có thể thay đổi theo tải. Khi tăng số pod, database có thể trở thành nút thắt; khi mở rộng database, giới hạn API của nhà cung cấp có thể xuất hiện. Vì vậy, đánh giá capacity phải theo luồng đầu cuối và kịch bản, không tối ưu một chỉ số riêng lẻ.

### 1.4. Dự phòng không đồng nghĩa với tài nguyên nhàn rỗi vô hạn

Giữ quá nhiều tài nguyên có thể tăng chi phí, năng lượng và độ phức tạp. Giữ quá ít làm hệ thống không có thời gian phản ứng trước khi suy giảm. Mức reserve hợp lý cân bằng giữa tác động của sự cố, xác suất xảy ra, thời gian mở rộng, độ chính xác của dự báo và chi phí giữ năng lực sẵn sàng.

Một số reserve có thể được cấp sẵn; một số được mở rộng tự động; một số được giữ dưới dạng quota hoặc capacity đã đặt trước với nhà cung cấp. Điều quan trọng là hiểu phần nào thực sự sẵn sàng trong thời gian cần thiết và phần nào chỉ tồn tại trên giấy dưới dạng quota chưa được phê duyệt.

## 2. Bắt đầu từ rủi ro và mục tiêu dịch vụ

### 2.1. Xác định luồng nghiệp vụ cần bảo vệ

Không phải mọi endpoint hoặc tác vụ đều có cùng mức ưu tiên. Xác định các luồng quan trọng, nhóm người dùng, thời điểm cao điểm và hậu quả nếu hệ thống chậm hoặc từ chối yêu cầu.

Với mỗi luồng, ghi rõ:

- Mức demand bình thường, đỉnh và burst dự kiến.
- Độ trễ và tỷ lệ lỗi mà người dùng có thể chấp nhận.
- Mức độ quan trọng khi mất một thành phần hoặc một vùng.
- Thời gian có thể duy trì bằng quy trình suy giảm hoặc thủ công.
- Mục tiêu phục hồi và mức hoạt động tối thiểu cần duy trì.
- Các phụ thuộc có quota hoặc giới hạn capacity riêng.

Một luồng thanh toán có thể cần reserve cao hơn báo cáo nền vì từ chối giao dịch tác động trực tiếp tới doanh thu. Tác vụ phân tích có thể được xếp hàng và xử lý sau nếu dữ liệu được bảo toàn.

### 2.2. Liên kết capacity với SLI/SLO và error budget

SLO xác định chất lượng dịch vụ cần đạt; capacity plan cần cho thấy ở mức demand nào SLI bắt đầu suy giảm. Ví dụ, SLO về tỷ lệ yêu cầu thành công và độ trễ p95 có thể được kiểm tra qua nhiều mức tải để tìm vùng safe capacity.

Nếu error budget đang tiêu thụ nhanh do latency hoặc lỗi tăng, đội ngũ có thể cần giảm rủi ro phát hành, tăng reserve hoặc trì hoãn công việc không thiết yếu. Tuy nhiên, error budget không thay thế capacity threshold: một dịch vụ có thể chưa tiêu hết error budget nhưng vẫn đang tiến gần saturation.

### 2.3. Phân loại kịch bản rủi ro

Capacity reserve cần được xem xét cho các tình huống riêng biệt:

| Kịch bản | Nhu cầu năng lực cần đánh giá |
|---|---|
| Tăng tải theo mùa hoặc chiến dịch | Peak demand và tốc độ tăng so với forecast |
| Burst đột ngột | Lưu lượng tăng trong vài giây/phút trước khi autoscaler phản ứng |
| Tăng trưởng tự nhiên | Demand tích lũy trong thời gian chờ mua hoặc cấp tài nguyên |
| Mất node hoặc instance | Khả năng phần còn lại tiếp nhận tải của node bị mất |
| Mất một zone | Năng lực còn lại sau khi chuyển tải khỏi zone lỗi |
| Mất region hoặc DR failover | Capacity ở vùng dự phòng, quota, dữ liệu và phụ thuộc đi kèm |
| Phụ thuộc chậm hoặc retry storm | Tải phát sinh thêm do timeout, retry và backlog |
| Batch hoặc backfill | Tải nền cạnh tranh CPU, I/O, database và network với giao dịch trực tuyến |
| Nhà cung cấp giảm quota | Khả năng tiếp tục luồng quan trọng trong giới hạn mới |

Không cộng tất cả kịch bản một cách máy móc nếu chúng không thể xảy ra đồng thời. Hãy xác định kịch bản thiết kế và các tổ hợp lỗi hợp lý theo mức rủi ro của dịch vụ.

### 2.4. Đánh giá blast radius

Một tài nguyên dùng chung có thể làm nhiều dịch vụ cùng tăng demand hoặc mất capacity. Ví dụ, một cụm database phục vụ nhiều ứng dụng có thể bị quá tải khi một dịch vụ tăng retry. Một vùng cloud dùng chung có thể làm nhiều workload cùng chuyển sang zone còn lại.

Capacity plan cần ghi các consumer dùng chung, quota tổng và phần capacity được phân bổ. Nếu nhiều dịch vụ cùng giả định rằng mình có thể sử dụng toàn bộ headroom, tổng cam kết có thể vượt năng lực thực tế. Owner nền tảng cần quản lý budget và ưu tiên khi thiếu capacity.

## 3. Dự báo demand và xác định safe capacity

### 3.1. Thu thập dữ liệu tải

Dùng dữ liệu metrics và logs của production nếu có, kết hợp dữ liệu thử nghiệm và dự báo nghiệp vụ. Thu thập đủ khoảng thời gian để nhận diện ngày thường, cuối tuần, mùa vụ, chiến dịch và các đợt tăng đột biến.

Các dữ liệu hữu ích gồm:

- Request rate, transaction rate, concurrent users và payload size.
- Tỷ lệ đọc/ghi, số truy vấn, số lời gọi phụ thuộc trên mỗi request.
- Queue arrival rate, processing rate và backlog age.
- Batch schedule, cron job, backup, ETL và tác vụ bảo trì.
- Tăng trưởng người dùng, dữ liệu và số tích hợp.
- Các sự kiện nghiệp vụ dự kiến như mở bán, ngày lễ hoặc chiến dịch marketing.

Không dùng trung bình ngày để đại diện cho tải đỉnh. Cũng không chỉ dùng peak tuyệt đối của một sự kiện bất thường nếu sự kiện đó không còn phù hợp với tương lai. Ghi nguồn, thời gian và giới hạn của dữ liệu forecast.

### 3.2. Xây dựng mô hình demand

Một mô hình đơn giản có thể gồm baseline, peak, burst và tăng trưởng:

```text
Demand thiết kế
  = demand peak dự kiến
  + phần tăng trong thời gian phản ứng
  + burst allowance
  + phần bất định của forecast
```

Các thành phần phải được định nghĩa để tránh đếm trùng. Nếu peak forecast đã bao gồm chiến dịch sắp tới, không cộng lại toàn bộ chiến dịch như một burst riêng. Nếu kịch bản mất zone đã làm thay đổi demand do retry, phần retry cần được tính trong kịch bản đó.

Với tăng trưởng dài hạn, có thể dùng dự báo theo tốc độ tăng trưởng:

\[
D(t)=D_0(1+g)^t
\]

Trong đó (D_0) là demand tại thời điểm hiện tại, (g) là tốc độ tăng trưởng theo kỳ và (t) là số kỳ. Công thức này chỉ phù hợp khi giả định tăng trưởng lũy thừa tương đối ổn định; cần hiệu chỉnh bằng dữ liệu thực tế và kế hoạch nghiệp vụ.

### 3.3. Đo safe capacity bằng kiểm thử

Safe capacity là mức tải cao nhất mà hệ thống duy trì được các tiêu chí đã thống nhất trong điều kiện thử nghiệm xác định. Đo bằng load test, stress test, spike test và endurance test, theo dõi đồng thời ứng dụng và phụ thuộc.

Một bài kiểm thử cần ghi:

- Artifact, commit, cấu hình, topology và kích thước dữ liệu.
- Mô hình tải, ramp-up, thời lượng, concurrency và payload.
- Môi trường, giới hạn quota và khác biệt so với production.
- Throughput, latency p50/p95/p99, error rate và saturation.
- CPU, memory, disk I/O, network, connection pool, queue và quota.
- Điểm bắt đầu suy giảm và điều kiện dừng kiểm thử.

Không kết luận capacity chỉ từ thông lượng cực đại. Nếu hệ thống xử lý 2.000 request/giây nhưng p99 vượt ngưỡng hoặc tỷ lệ lỗi tăng mạnh, mức đó không phải safe capacity.

### 3.4. Xác định giới hạn ở từng lớp

Đo capacity của từng lớp trong luồng:

| Lớp | Chỉ số/giới hạn cần xem |
|---|---|
| Load balancer/ingress | Connection, request rate, TLS handshake, bandwidth, timeout |
| Application | Throughput, worker/thread, CPU, heap, GC, memory, event loop |
| Database | Connection, query latency, lock, IOPS, CPU, storage, replication lag |
| Cache | Memory, eviction, hit ratio, connection, command latency |
| Queue/broker | Produce/consume rate, partition, consumer lag, retention, disk |
| Network | Bandwidth, packet loss, connection tracking, NAT port, DNS throughput |
| External API | Rate limit, concurrency, quota, latency và SLA nhà cung cấp |
| Platform | Node quota, pod limit, IP allocation, storage class, control-plane limits |

Khi tăng capacity một lớp, kiểm tra lớp tiếp theo có chịu được demand mới không. Tăng worker có thể làm database connection tăng; tăng retry có thể làm queue hoặc API ngoài quá tải. Mọi thay đổi cần được đánh giá theo tác động dây chuyền.

## 4. Tính headroom và reserve

### 4.1. Tính theo safe capacity

Với một đơn vị tài nguyên, có thể dùng cách tính đơn giản:

```text
Headroom = Safe capacity - Demand hiện tại hoặc demand thiết kế
Reserve ratio = Headroom / Safe capacity
```

Ví dụ, safe capacity đã đo là 1.200 request/giây và demand peak thiết kế là 900 request/giây. Headroom là 300 request/giây, tương đương 25% safe capacity. Con số này chỉ có ý nghĩa nếu safe capacity được đo trong cùng điều kiện latency, error rate và cấu hình production dự kiến.

Với tài nguyên như CPU hoặc memory, cần quy đổi sang mức sử dụng tương ứng và xem giới hạn thực tế. Không lấy tỷ lệ CPU còn trống để suy ra trực tiếp số request có thể tăng nếu bottleneck nằm ở database hoặc network.

### 4.2. Tính reserve cho thời gian phản ứng

Nếu demand tăng trong khi đội ngũ hoặc autoscaler đang chuẩn bị capacity mới, phần headroom hiện có phải hấp thụ mức tăng đó. Với tốc độ tăng gần tuyến tính trong một khoảng ngắn:

```text
Reserve tối thiểu cho thời gian phản ứng
  >= tốc độ tăng demand x thời gian phản ứng
     + burst allowance
     + biên bất định
```

Ví dụ, demand có thể tăng thêm 40 request/giây mỗi phút. Từ lúc phát hiện tới khi capacity mới sẵn sàng mất 5 phút. Chỉ riêng phần tăng trong thời gian phản ứng đã là khoảng 200 request/giây. Nếu burst allowance là 100 request/giây và biên bất định là 50 request/giây, reserve cần xem xét ít nhất 350 request/giây cho kịch bản này.

Đây là mô hình gần đúng. Nếu demand tăng theo cấp số nhân, có burst không dự báo được hoặc autoscaling có thời gian biến thiên lớn, hãy dùng mô hình forecast và phân phối thời gian thực tế thay vì chỉ nhân một tốc độ trung bình.

### 4.3. Đo thời gian headroom có thể che phủ

Có thể ước tính thời gian trước khi headroom bị dùng hết:

```text
Time to exhaustion = Headroom / tốc độ tăng demand
```

Nếu còn 300 request/giây headroom và demand tăng 60 request/giây mỗi phút, thời gian headroom có thể che phủ xấp xỉ 5 phút. Nếu phát hiện, phê duyệt và cấp capacity cần 8 phút, hệ thống có nguy cơ chạm giới hạn trước khi capacity mới sẵn sàng.

So sánh time to exhaustion với tổng thời gian phản ứng thực tế, gồm phát hiện, xác nhận, phê duyệt, cấp quota, provisioning, warm-up và đưa traffic vào. Nếu khoảng đệm không đủ, cần tăng reserve có sẵn, tự động hóa hoặc rút ngắn quy trình.

### 4.4. Tính capacity sau khi mất một miền lỗi

Với kiến trúc nhiều node hoặc zone, cần đánh giá năng lực còn lại sau khi mất thành phần theo kịch bản thiết kế. Nếu có (N) node đồng năng lực và một node có thể mất, capacity còn lại danh nghĩa là:

\[
C_{remaining}=(N-1)\times C_{node}
\]

Tuy nhiên, cần trừ giới hạn về network, storage, database, load balancer và khả năng phân phối tải. Với nhiều zone, không chỉ chia đều node; kiểm tra mỗi zone có đủ capacity và quota để tiếp nhận traffic chuyển sang hay không.

Ví dụ, ba zone mỗi zone xử lý an toàn 400 request/giây cho tổng demand peak 900 request/giây. Nếu mất một zone, hai zone còn lại chỉ có 800 request/giây, thấp hơn demand peak. Cấu hình ba zone chưa đủ N+1 cho kịch bản đó; cần tăng capacity mỗi zone, giảm demand khi failover hoặc định nghĩa mức suy giảm nghiệp vụ được chấp nhận.

### 4.5. Reserve theo từng loại tài nguyên

Không thể gộp mọi reserve thành một tỷ lệ duy nhất. Một dịch vụ có thể có 40% CPU headroom nhưng chỉ còn 5% storage, hoặc đủ compute nhưng gần chạm database connection limit. Theo dõi reserve riêng cho từng bottleneck và các giới hạn không thể scale tức thời.

Đối với dung lượng lưu trữ, có thể ước tính thời gian tới ngưỡng:

```text
Time to storage threshold
  = dung lượng còn lại trước ngưỡng cảnh báo / tốc độ tăng dung lượng
```

Nếu database tăng 200 GB mỗi tuần và chỉ còn 600 GB trước ngưỡng vận hành, khoảng thời gian còn lại xấp xỉ 3 tuần. Nếu mua thêm storage và mở rộng cần 4 tuần, phải hành động sớm hơn hoặc thay đổi cách lưu trữ.

## 5. Dự phòng theo thời gian phản ứng

### 5.1. Phân rã response time

Thời gian phản ứng không chỉ là thời gian máy tạo tài nguyên. Nó có thể gồm:

1. Phát hiện metric vượt ngưỡng hoặc dự báo demand.
2. Đánh giá tín hiệu, xác nhận sự kiện và phân loại mức độ.
3. Quyết định tự động hoặc phê duyệt của con người.
4. Kiểm tra quota, đặt mua hoặc yêu cầu nhà cung cấp tăng giới hạn.
5. Provision compute, storage, network hoặc replica.
6. Khởi động ứng dụng, tải image, warm cache và đồng bộ dữ liệu.
7. Health check, kiểm tra tải và đưa traffic vào.

Đo từng giai đoạn từ log hoặc diễn tập. Dùng p95 hoặc một percentile phù hợp của thời gian phản ứng, không chỉ dùng lần nhanh nhất. Khi demand tăng nhanh, một quy trình đôi khi mất 3 phút nhưng có lúc mất 20 phút cần được thiết kế dựa trên trường hợp có rủi ro hơn.

### 5.2. Các dạng reserve theo tốc độ sẵn sàng

| Dạng dự phòng | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Pre-provisioned headroom | Tài nguyên đã chạy và có thể nhận tải ngay | Burst nhanh, tác động cao, provisioning chậm |
| Warm capacity | Tài nguyên đã tạo nhưng cần warm-up hoặc mở rộng một phần | Tải tăng có thể dự báo trước vài phút hoặc vài chục phút |
| On-demand autoscaling | Nền tảng tạo thêm capacity khi metric hoặc policy kích hoạt | Tải biến động vừa phải và thời gian cấp phát nằm trong headroom |
| Reserved quota/capacity | Quota hoặc capacity đã được nhà cung cấp giữ sẵn | Giới hạn cloud/vendor có thể chặn scale khi cần |
| Manual expansion | Người vận hành phê duyệt và thực hiện tăng capacity | Thay đổi đắt tiền, hiếm gặp hoặc cần đánh giá rủi ro thủ công |
| Degraded mode | Giảm hoặc tắt chức năng ít quan trọng để bảo vệ luồng cốt lõi | Kịch bản vượt reserve hoặc phụ thuộc bị giới hạn |

Một hệ thống có thể kết hợp nhiều dạng. Ví dụ giữ sẵn headroom cho burst ngắn, autoscale cho tăng trưởng kéo dài và dùng degraded mode nếu vùng dự phòng bị mất.

### 5.3. Autoscaling và độ trễ mở rộng

Autoscaling cần được đánh giá theo toàn bộ thời gian từ tín hiệu tới capacity có ích. Một pod mới có thể mất thời gian chờ scheduler, kéo image, khởi tạo JVM, tải cache, kết nối database và vượt qua readiness probe. Nếu metric chỉ kích hoạt khi CPU đã gần 100%, hệ thống có thể suy giảm trước khi pod mới sẵn sàng.

Thiết kế autoscaling cần xem:

- Metric kích hoạt: CPU, memory, request rate, queue depth, concurrency hoặc metric nghiệp vụ.
- Ngưỡng scale-up và thời gian duy trì trước khi kích hoạt.
- Min/max replicas, quota, node autoscaling và giới hạn provider.
- Provisioning, image pull, startup, warm-up và readiness duration.
- Cooldown, stabilization window và scale-down policy.
- Hành vi khi metric source hoặc autoscaler không khả dụng.
- Tác động của tăng replica tới database, queue, cache và API phụ thuộc.

Scale-down quá nhanh có thể làm mất reserve ngay trước burst tiếp theo. Scale-up quá chậm hoặc ngưỡng quá cao làm headroom không đủ. Cần thử các mẫu tải tăng, giảm và dao động để hiệu chỉnh.

### 5.4. Human-in-the-loop và quota nhà cung cấp

Một số thay đổi cần approval hoặc nhà cung cấp can thiệp, như tăng quota, mở rộng database tier, tăng partition hoặc cấp thêm IP. Thời gian này có thể tính bằng giờ hoặc ngày, dài hơn nhiều so với autoscaling.

Với các giới hạn như vậy, không thể dựa vào việc “sẽ xin thêm khi cần”. Cần xác nhận quota trước production, duy trì reserve đủ cho thời gian xử lý yêu cầu, đặt cảnh báo sớm và có phương án giảm demand nếu quota chưa được tăng. Với dịch vụ quan trọng, nên xác minh cơ chế hỗ trợ khẩn cấp và SLA của nhà cung cấp.

### 5.5. Capacity khi chuyển vùng hoặc DR

Nếu một vùng mất, traffic có thể dồn vào vùng còn lại. Capacity reserve cần tính cho demand sau failover, không chỉ demand bình thường của từng vùng. Kiểm tra quota compute, database replica promotion, network, NAT, IP, DNS, KMS, secrets, observability và phụ thuộc bên ngoài tại vùng dự phòng.

Một vùng DR chỉ có đủ compute trên giấy chưa chắc có thể phục vụ production. Nếu quota chưa được cấp, image không thể tải, database chưa đồng bộ hoặc provider API giới hạn, thời gian phản ứng sẽ dài hơn kế hoạch. Diễn tập failover giúp xác minh capacity thực tế và thời gian đưa traffic vào.

## 6. Dự phòng cho hàng đợi và công việc nền

### 6.1. Arrival rate và processing rate

Với hệ thống bất đồng bộ, demand không chỉ là request đến API mà còn là tốc độ thông điệp được đưa vào hàng đợi. Gọi arrival rate là λ và processing rate là μ. Khi λ lớn hơn μ kéo dài, backlog tăng; khi μ lớn hơn λ, hệ thống có thể xử lý backlog.

Nếu backlog hiện tại là (B) message và tốc độ xử lý cao hơn tốc độ đến là μ-λ, thời gian drain lý tưởng xấp xỉ:

\[
T_{drain}=\frac{B}{\mu-\lambda},\quad \mu>\lambda
\]

Ví dụ, queue có 120.000 message; consumer xử lý 1.000 message/giây trong khi vẫn có 400 message/giây mới đến. Tốc độ drain ròng là 600 message/giây, thời gian xử lý backlog xấp xỉ 200 giây. Nếu consumer chỉ xử lý 350 message/giây, backlog tiếp tục tăng vì processing rate thấp hơn arrival rate.

Đây là ước lượng đơn giản. Thực tế cần tính phân bố kích thước message, retry, poison message, partition skew, downstream rate limit và thời gian xử lý khác nhau.

### 6.2. Reserve consumer và downstream

Tăng consumer không phải lúc nào cũng tăng throughput. Database có thể hết connection, API phụ thuộc có thể chạm rate limit hoặc partition không đủ để phân phối tải. Reserve cho worker phải đi cùng capacity của downstream và giới hạn concurrency.

Thiết kế cần xác định:

- Consumer lag và tuổi message tối đa có thể chấp nhận.
- Tốc độ xử lý an toàn ở mức downstream còn khỏe.
- Số consumer tối đa, partition và giới hạn concurrency.
- Retry/backoff, dead-letter queue và cách xử lý poison message.
- Cách tăng tốc drain sau outage mà không gây overload hệ thống phụ thuộc.
- Ưu tiên giữa giao dịch mới và backlog cũ.

### 6.3. Batch, backup và tác vụ định kỳ

Batch job, backup, ETL, compaction và báo cáo có thể cạnh tranh tài nguyên với giao dịch trực tuyến. Lịch chạy nên tránh các cửa sổ peak hoặc dùng resource pool/priority riêng. Nếu batch phải chạy trong thời gian giới hạn, capacity plan cần bao gồm cả tải nền này.

Không nên chỉ tắt mọi batch khi có tải cao nếu chúng phục vụ yêu cầu dữ liệu hoặc phục hồi quan trọng. Cần xác định tác vụ nào có thể trì hoãn, tác vụ nào phải chạy và giới hạn tài nguyên của từng nhóm.

## 7. Chiến lược dự phòng theo loại rủi ro

### 7.1. Burst ngắn và spike traffic

Burst có thể đến từ chiến dịch, bot, retry storm hoặc một client lỗi. Nếu autoscaling không thể phản ứng đủ nhanh, giữ headroom chạy sẵn, dùng rate limiting, queue buffering, admission control và degraded mode. Cần phân biệt burst hợp lệ với traffic bất thường hoặc tấn công.

### 7.2. Tăng trưởng kéo dài

Với tăng trưởng theo tuần hoặc tháng, dùng forecast, capacity review và kế hoạch mua/cấp tài nguyên. Đặt ngưỡng cảnh báo theo time-to-exhaustion để có đủ thời gian xử lý. Theo dõi cả dung lượng, quota và lead time mua sắm.

### 7.3. Mất node hoặc zone

Xác định mức dự phòng N+1 hoặc mức tương đương dựa trên kịch bản. N+1 có nghĩa hệ thống có thể chịu mất một đơn vị năng lực đã xác định mà vẫn duy trì mức dịch vụ yêu cầu. Nhưng phải làm rõ đơn vị đó là node, rack, zone hay một instance group; và kiểm tra các phụ thuộc dùng chung.

### 7.4. Mất region

Capacity tại DR region cần đáp ứng demand mục tiêu sau chuyển vùng. Nếu chỉ duy trì môi trường nhỏ, ghi rõ thời gian scale-up và reserve đã được giữ. Kiểm tra quota, network, data replication, secrets, certificates, DNS và quyền vận hành trong bài diễn tập.

### 7.5. Lỗi phụ thuộc và retry amplification

Khi phụ thuộc chậm, retry có thể làm tăng số request và tiêu thụ capacity của cả hai phía. Dùng timeout, retry budget, exponential backoff với jitter, circuit breaker, bulkhead và giới hạn concurrency. Reserve phải tính tới phần tải tăng do retry trong kịch bản lỗi, không chỉ demand người dùng.

### 7.6. Degraded mode và ưu tiên tải

Khi reserve không đủ, hệ thống cần biết chức năng nào được ưu tiên. Có thể tạm tắt báo cáo, đề xuất, đồng bộ không thiết yếu hoặc giảm chất lượng một số chức năng để bảo vệ giao dịch cốt lõi. Chính sách ưu tiên cần được chủ nghiệp vụ phê duyệt và được kiểm thử.

Rate limit và admission control nên trả lỗi có kiểm soát khi vượt khả năng, tránh để mọi request cùng timeout và gây retry storm. Nếu có queue, phải giới hạn backlog và có cảnh báo tuổi message.

## 8. Mô hình ví dụ: tính reserve cho Checkout API

Giả sử Checkout API có tải peak dự báo 800 request/giây. Load test trên cấu hình mục tiêu cho thấy hệ thống duy trì SLO về latency và error rate tới 1.200 request/giây. Demand có thể tăng 30 request/giây mỗi phút trong một chiến dịch; từ lúc cảnh báo tới khi pod mới sẵn sàng mất 4 phút. Nhóm còn dự kiến burst allowance 100 request/giây.

**Bước 1 – Tính phần tăng trong response time:** 30 request/giây mỗi phút nhân 4 phút bằng 120 request/giây.

**Bước 2 – Tính reserve cho kịch bản tăng tải:** 120 cộng 100 burst allowance bằng 220 request/giây, chưa tính biên bất định. Demand thiết kế ngắn hạn là 800 + 220 = 1.020 request/giây.

**Bước 3 – Kiểm tra headroom:** safe capacity 1.200 request/giây trừ demand thiết kế 1.020 còn 180 request/giây. Biên này phải được so với sai số forecast và các tải đồng thời khác.

**Bước 4 – Kiểm tra phụ thuộc:** nếu database chỉ an toàn tới 900 request/giây, Checkout API không thể dùng toàn bộ safe capacity 1.200. Nhóm phải tối ưu database, cache, query hoặc giới hạn tải trước khi tuyên bố có reserve 180 request/giây.

**Bước 5 – Kiểm tra mất zone:** giả sử capacity còn lại sau khi mất một zone chỉ là 850 request/giây. Demand peak 800 có thể được đáp ứng trong điều kiện bình thường nhưng gần như không còn headroom cho burst. Cần tăng capacity mỗi zone hoặc định nghĩa degraded mode có thể giảm demand trong sự cố.

**Bước 6 – Kiểm tra thời gian phản ứng:** đo cả thời gian phát hiện, autoscaler, node provisioning, image pull, startup và readiness. Nếu một lần thử mất 4 phút nhưng p95 là 7 phút, phải dùng thời gian phản ứng phù hợp hơn khi tính reserve.

Các con số trên chỉ minh họa phương pháp. Quyết định thật phải dùng load test, demand forecast, topology, quota và SLO đã xác nhận của dịch vụ.

## 9. Theo dõi capacity và cảnh báo sớm

### 9.1. Dashboard capacity

Dashboard nên kết hợp demand, safe capacity, utilization, saturation và thời gian phản ứng. Các góc nhìn quan trọng:

- Demand hiện tại, peak theo cửa sổ, forecast và growth rate.
- Headroom còn lại theo từng bottleneck.
- CPU, memory, disk, IOPS, network và connection pool.
- Queue arrival/processing rate, lag và backlog age.
- Autoscaling events, provisioning time và ready capacity.
- Quota sử dụng, quota còn lại và thời gian tăng quota.
- Capacity sau khi mất node/zone/region theo mô hình đã kiểm thử.
- Latency, error rate và SLI/SLO trong cùng khoảng thời gian.

Không chỉ hiển thị phần trăm CPU. Một dashboard hữu ích phải giúp người trực trả lời “còn bao lâu trước khi chạm giới hạn?” và “nếu mất một zone thì năng lực còn lại là bao nhiêu?”.

### 9.2. Cảnh báo theo time-to-exhaustion

Ngưỡng cảnh báo cố định như CPU 80% có thể không đủ nếu demand đang tăng nhanh. Kết hợp ngưỡng utilization với tốc độ tăng và thời gian phản ứng. Cảnh báo cần kích hoạt khi time-to-exhaustion thấp hơn thời gian cần để mở rộng cộng biên an toàn.

Ví dụ, nếu cần 20 phút để tăng quota và triển khai capacity, cảnh báo phải phát ra đủ sớm để còn ít nhất 20 phút cộng biên xử lý. Nếu quota đã gần chạm trần, không chờ CPU cao mới cảnh báo.

### 9.3. Cảnh báo saturation và hành động

Mỗi cảnh báo quan trọng cần có:

- Điều kiện và phạm vi tài nguyên/kịch bản.
- Mức độ ảnh hưởng và owner nhận cảnh báo.
- Hành động đầu tiên, dashboard và runbook liên quan.
- Ngưỡng dừng scale hoặc điều kiện chuyển sang degraded mode.
- Đường chuyển cấp khi quota hoặc phụ thuộc do nhóm khác quản lý.
- Cách xác nhận capacity đã phục hồi và cảnh báo có thể đóng.

Tránh cảnh báo lặp dày đặc cho cùng một triệu chứng. Nhóm cần điều chỉnh ngưỡng và grouping để người trực nhận được tín hiệu có hành động.

## 10. Kiểm thử và bằng chứng năng lực

### 10.1. Các loại kiểm thử

- **Load test:** đo hành vi ở các mức tải dự kiến và peak.
- **Stress test:** tăng tải tới khi xác định giới hạn và cách hệ thống suy giảm.
- **Spike test:** tăng tải đột ngột để đo khả năng hấp thụ burst và thời gian scale.
- **Soak/endurance test:** duy trì tải lâu để phát hiện memory leak, storage growth hoặc saturation tích lũy.
- **Failover test:** mất node/zone hoặc chuyển region để đo capacity còn lại.
- **Quota exercise:** xác minh giới hạn nền tảng và quy trình tăng quota.
- **Queue recovery test:** tạo backlog có kiểm soát và đo tốc độ drain mà không quá tải downstream.

Mỗi bài kiểm thử phải có tiêu chí thành công, giới hạn an toàn, điều kiện dừng và owner. Không thực hiện fault injection trên production nếu chưa có phê duyệt và guardrail phù hợp.

### 10.2. Đo thời gian phản ứng thực tế

Ghi timestamp từ khi metric vượt ngưỡng tới khi capacity mới nhận được traffic. Tách các mốc: detect, alert, acknowledge, approve, provision, warm-up, ready và traffic shifted. So sánh thời gian trung bình với p95 hoặc percentile phù hợp.

Nếu thời gian phản ứng biến thiên lớn, tìm nguyên nhân như image pull chậm, node pool hết quota, approval ngoài giờ, database connection warm-up hoặc dependency rate limit. Capacity reserve cần che được khoảng thời gian rủi ro, không chỉ thời gian lý tưởng.

### 10.3. Bằng chứng cần lưu

| Bằng chứng | Nội dung cần ghi |
|---|---|
| Demand forecast | Nguồn dữ liệu, cửa sổ quan sát, peak, growth và sự kiện nghiệp vụ |
| Safe capacity | Cấu hình, tiêu chí latency/error, throughput và bottleneck |
| Reserve calculation | Kịch bản, response time, burst allowance, headroom và giả định |
| Autoscaling | Metric, threshold, min/max, quota, provisioning và warm-up time |
| Failure scenario | Capacity còn lại sau khi mất node/zone/region và degraded mode |
| Queue capacity | Arrival/processing rate, lag, backlog và drain time |
| Quota | Mức sử dụng, giới hạn, lead time tăng quota và xác nhận provider |
| Monitoring | Dashboard, alert, owner, route và runbook |
| Test result | Artifact, môi trường, tải, timeline, kết quả và giới hạn ngoại suy |

Bằng chứng phải gắn với đúng phiên bản, cấu hình, môi trường và thời điểm. Nếu staging có kích thước nhỏ hơn production, cần giải thích cách quy đổi và những điểm không thể suy ra từ bài thử.

## 11. Quản trị chi phí và reserve

### 11.1. Định giá rủi ro

Chi phí reserve cần được so với tác động của việc thiếu capacity: doanh thu mất, giao dịch thất bại, vi phạm cam kết, dữ liệu tồn đọng, nhân lực xử lý sự cố và ảnh hưởng uy tín. Dịch vụ càng quan trọng hoặc demand càng khó dự báo thì giá trị của capacity sẵn sàng càng cao.

Không chỉ so sánh giá compute. Chi phí có thể gồm storage, IOPS, network egress, license, database tier, reserved instance, standby region và phí nhà cung cấp. Một phương án compute rẻ hơn có thể làm database hoặc network trở thành bottleneck.

### 11.2. Tối ưu mà không làm mất reserve

Có thể giảm chi phí bằng cách:

- Dùng autoscaling cho phần demand biến động nhưng giữ minimum capacity đủ an toàn.
- Tách workload batch khỏi luồng giao dịch quan trọng.
- Tối ưu query, cache, payload và thuật toán để tăng safe capacity.
- Đặt lịch cho tác vụ nặng và giới hạn concurrency.
- Dùng tier lưu trữ phù hợp và lifecycle policy.
- Theo dõi resource requests/limits để giảm cấp phát dư nhưng không gây throttling.
- Định kỳ kiểm tra quota và capacity dự phòng đã không còn cần thiết.

Không scale-down reserve chỉ dựa trên utilization thấp trong một khoảng thời gian ngắn. Cần xem seasonality, sự kiện sắp tới, kịch bản failover và thời gian có thể cấp lại tài nguyên.

### 11.3. Gắn trách nhiệm và ngân sách

Service owner chịu trách nhiệm về demand và mức độ quan trọng của dịch vụ. Platform owner quản lý capacity nền tảng, quota và shared reserve. Finance hoặc cost owner hỗ trợ đánh giá chi phí. Các nhóm cần thống nhất ai phê duyệt giữ capacity, ai chịu chi phí và ai có quyền sử dụng reserve trong sự cố.

Với shared platform, reserve phải được phân bổ hoặc có quy tắc ưu tiên. Không để nhiều dịch vụ cùng giả định rằng cùng một phần capacity nhàn rỗi luôn dành riêng cho mình.

## 12. Bằng chứng ORR và tiêu chí quyết định

Trong ORR, người đánh giá cần xác minh rằng capacity plan phản ánh rủi ro và thời gian phản ứng thực tế.

| Tiêu chí | Câu hỏi đánh giá | Bằng chứng |
|---|---|---|
| Demand | Forecast có bao gồm peak, burst và tăng trưởng không? | Metrics lịch sử, forecast, xác nhận nghiệp vụ |
| Safe capacity | Ngưỡng có dựa trên SLO và kiểm thử không? | Load/stress test, latency, error và bottleneck |
| Reserve | Phần headroom có đủ cho response time và kịch bản đã chọn không? | Reserve calculation, giả định, time-to-exhaustion |
| Autoscaling | Capacity mới có sẵn trước khi headroom cạn không? | Timeline detect-to-ready, quota và scaling exercise |
| Failure tolerance | Mất node/zone có còn đủ capacity không? | Failover test, topology, capacity còn lại |
| Dependencies | Database, queue, network và provider có đủ năng lực không? | Dependency limits, quota, connection và lag metrics |
| Recovery | Có thể xử lý backlog và khôi phục trong mục tiêu không? | Queue drain test, DR exercise và RTO/RPO evidence |
| Operations | Người trực biết cảnh báo và hành động cần thiết không? | Alert test, runbook, lịch trực và diễn tập |
| Cost/risk | Reserve được phê duyệt và có owner không? | Capacity plan, ngân sách, risk acceptance |

Có thể phân loại kết quả:

- **Đạt:** reserve đáp ứng demand thiết kế và kịch bản rủi ro, có bằng chứng đo lường.
- **Đạt có điều kiện:** còn khoảng trống nhưng biện pháp giảm thiểu đã triển khai, có owner, thời hạn và ngưỡng theo dõi.
- **Chưa đạt:** capacity sau kịch bản quan trọng thấp hơn nhu cầu, thời gian mở rộng dài hơn headroom có thể che phủ, hoặc thiếu bằng chứng cho một giới hạn trọng yếu.

Quyết định Go/No-go cần xét mức ảnh hưởng và quyền chấp nhận rủi ro. Không chuyển một khoảng trống nghiêm trọng thành “cải thiện sau phát hành” chỉ vì autoscaling đã được bật.

## 13. Checklist đặt dự phòng capacity

### Nhu cầu và rủi ro

- [ ] Đã xác định luồng nghiệp vụ quan trọng và tiêu chí SLI/SLO.
- [ ] Demand forecast gồm baseline, peak, burst, growth và tác vụ nền.
- [ ] Đã chọn kịch bản mất node/zone/region và lỗi phụ thuộc phù hợp.
- [ ] Shared consumers và blast radius được ghi nhận.

### Capacity và reserve

- [ ] Safe capacity được đo bằng kiểm thử với tiêu chí latency/error rõ ràng.
- [ ] Bottleneck được xác định ở compute, database, storage, network, queue và quota.
- [ ] Headroom được tính theo demand thiết kế, không dựa vào giới hạn lý thuyết.
- [ ] Reserve bao phủ demand tăng trong thời gian phản ứng cộng burst và biên bất định.
- [ ] Capacity sau khi mất miền lỗi vẫn đáp ứng mức dịch vụ yêu cầu hoặc có degraded mode.
- [ ] Quota và lead time của provider đã được xác minh.

### Phản ứng và vận hành

- [ ] Đã đo detect-to-ready, gồm approval, provisioning, warm-up và traffic shift.
- [ ] Autoscaling có min/max, metric, cooldown, quota và giới hạn phụ thuộc.
- [ ] Queue backlog và thời gian drain được đo.
- [ ] Dashboard thể hiện headroom, time-to-exhaustion và capacity sau failover.
- [ ] Cảnh báo có owner, runbook và escalation path.
- [ ] Đội trực đã diễn tập mở rộng hoặc chuyển sang degraded mode.

### Bằng chứng và quản trị

- [ ] Load/stress/spike/failover test gắn với đúng artifact và môi trường.
- [ ] Các giả định và giới hạn ngoại suy được ghi rõ.
- [ ] Reserve có owner, ngân sách và quy tắc sử dụng.
- [ ] Phát hiện chưa đạt có biện pháp, thời hạn và người chấp nhận rủi ro.
- [ ] Capacity plan có lịch rà soát và trigger khi demand/kiến trúc thay đổi.

## 14. Duy trì capacity plan trong vòng đời dịch vụ

Capacity plan cần được cập nhật khi có chiến dịch lớn, thay đổi sản phẩm, tăng trưởng người dùng, thêm phụ thuộc, đổi kiến trúc, tăng kích thước dữ liệu hoặc thay đổi quota. Sau sự cố, xem lại demand thực tế, retry amplification, time-to-exhaustion và khả năng scale để điều chỉnh reserve.

Định kỳ so sánh forecast với actual demand, safe capacity đã đo với năng lực hiện tại, và thời gian phản ứng thực tế với giả định trong kế hoạch. Nếu dự báo sai lệch kéo dài, tìm nguyên nhân thay vì chỉ tăng tỷ lệ dự phòng. Nếu utilization thấp nhưng thời gian mở rộng dài, có thể cần giữ một phần warm capacity; nếu demand ổn định và provisioning nhanh, có thể giảm phần pre-provisioned sau khi kiểm thử.

Hồ sơ dịch vụ nên liên kết tới capacity model, load test, quota, dashboard, alert, runbook và quyết định chấp nhận rủi ro. Người nhận bàn giao cần biết ngưỡng nào báo thiếu capacity, ai có thể mở rộng, phần reserve nào được giữ cho sự cố và khi nào phải giảm tải.

Đặt dự phòng năng lực theo rủi ro và thời gian phản ứng là một quyết định có thể giải thích: demand nào cần bảo vệ, capacity nào đã được đo an toàn, thời gian nào cần để bổ sung năng lực và hậu quả gì xảy ra nếu dự phòng không đủ. Khi các giả định được ghi lại và kiểm thử, đội ngũ có thể đưa ra quyết định production dựa trên bằng chứng và duy trì chất lượng dịch vụ khi tải hoặc điều kiện hạ tầng thay đổi.
