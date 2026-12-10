# Thiết kế workload cho latency, throughput và mức sử dụng tài nguyên

Kiểm thử hiệu năng chỉ có ý nghĩa khi workload đại diện được cách hệ thống sẽ được sử dụng. Một con số như 500 request mỗi giây không mô tả đầy đủ tải nếu chưa biết request nào được gửi, dữ liệu có kích thước ra sao, người dùng đến theo nhịp nào, có bao nhiêu thao tác đồng thời và thời gian chạy kéo dài bao lâu. Cùng một throughput có thể tạo ra latency và mức tiêu thụ tài nguyên rất khác nhau tùy cơ cấu thao tác, cache hit, kích thước payload, truy vấn database và hành vi retry.

**Workload** là mô hình công việc mà hệ thống phải xử lý trong một khoảng thời gian. Thiết kế workload cần mô tả số lượng và loại thao tác, phân bố thời gian đến, mức đồng thời, dữ liệu đầu vào, trạng thái hệ thống và các hành vi của client. Sau đó, test đo latency, throughput, tỷ lệ lỗi và mức sử dụng tài nguyên để đánh giá hệ thống có đáp ứng yêu cầu phi chức năng hay không.

Trong module **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu hiệu năng thành test case có đầu vào, expected result và khả năng truy vết. Bài học tập trung vào cách mô hình hóa workload để đo ba nhóm kết quả liên quan chặt chẽ: latency, throughput và resource utilization.

## 1. Bắt đầu từ yêu cầu phi chức năng

Trước khi tạo tải, cần chuyển yêu cầu định tính thành tiêu chí đo được. Những câu như “API phải nhanh”, “hệ thống chịu được nhiều người dùng” hoặc “không được tốn quá nhiều CPU” chưa đủ để làm oracle.

Một yêu cầu hiệu năng nên xác định:

- Hành động hoặc endpoint thuộc phạm vi.
- Loại người dùng hoặc client tạo tải.
- Cơ cấu thao tác và dữ liệu.
- Mức tải dự kiến và mức tải đỉnh.
- Khoảng thời gian cần duy trì tải.
- Chỉ số cần đo và cách tính.
- Ngưỡng chấp nhận.
- Điều kiện môi trường và trạng thái ban đầu.
- Tỷ lệ lỗi hoặc giới hạn tài nguyên được phép.

Ví dụ yêu cầu có thể viết:

> Với workload gồm 70% truy vấn đọc danh sách, 20% xem chi tiết và 10% cập nhật hồ sơ, khi tốc độ đến ổn định ở 300 request/giây trong 30 phút, p95 latency của các request thành công phải không vượt 400 ms, tỷ lệ lỗi dưới 0,5% và CPU của cụm ứng dụng không duy trì trên 80%.

Đây là ví dụ minh họa. Ngưỡng thật phải đến từ SLO, yêu cầu sản phẩm, năng lực hạ tầng và quyết định của chủ sở hữu dịch vụ.

### 1.1. Phân biệt mục tiêu, tải và giới hạn

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| SLI | Đo điều gì? | p95 latency, goodput, error rate |
| SLO hoặc acceptance criteria | Mức nào được xem là đạt? | p95 dưới 400 ms |
| Workload | Hệ thống phải xử lý công việc nào? | 70% read list, 20% detail, 10% update |
| Load profile | Tải thay đổi theo thời gian ra sao? | Ramp-up rồi giữ 300 request/giây |
| Resource budget | Tài nguyên được phép dùng bao nhiêu? | CPU trung bình, memory và connection pool |
| Test environment | Đo trong điều kiện nào? | Số instance, cấu hình database, cache state |

Không nên dùng một chỉ số đơn lẻ để thay thế tất cả yêu cầu. Latency thấp khi chỉ có một request đồng thời không chứng minh hệ thống đáp ứng tải mục tiêu. Throughput cao nhưng error rate tăng mạnh cũng không phải kết quả tốt.

### 1.2. Đặt phạm vi đo

Phải xác định latency bắt đầu và kết thúc ở đâu:

- Client gửi request đến khi nhận response hoàn chỉnh.
- Gateway nhận request đến khi trả response.
- Service bắt đầu xử lý đến khi hoàn tất.
- Một dependency call riêng lẻ.
- Một workflow gồm nhiều API hoặc message.

Các phạm vi này không thể thay thế nhau. Client-side latency phản ánh trải nghiệm đầu cuối, còn server-side latency giúp định vị phần thời gian nằm trong ứng dụng. Nên lưu correlation ID hoặc trace ID để nối hai góc nhìn.

## 2. Ba nhóm chỉ số chính

### 2.1. Latency

Latency là thời gian một thao tác mất từ mốc bắt đầu đến mốc kết thúc đã định nghĩa. Với API, latency thường được đo từ lúc client bắt đầu gửi request đến khi client nhận đủ response.

Latency có thể gồm:

- Thời gian chờ trong client hoặc connection pool.
- DNS, kết nối TCP và TLS nếu nằm trong phạm vi đo.
- Thời gian qua gateway hoặc load balancer.
- Thời gian chờ trong queue.
- Thời gian xử lý trong ứng dụng.
- Thời gian truy vấn cache, database hoặc dịch vụ ngoài.
- Thời gian truyền response về client.

Không nên chỉ đo thời gian xử lý nội bộ nếu mục tiêu là trải nghiệm người dùng đầu cuối.

### 2.2. Throughput

Throughput là số lượng công việc được xử lý trong một đơn vị thời gian. Cần nói rõ đang đo request được gửi, request được nhận, request hoàn tất hay thao tác nghiệp vụ thành công.

Các cách đo thường gặp:

- Offered request rate: tốc độ client cố gắng gửi request.
- Accepted rate: tốc độ hệ thống nhận request.
- Completed throughput: tốc độ request hoàn tất.
- Goodput: tốc độ thao tác hoàn tất hợp lệ theo tiêu chí nghiệp vụ.

Nếu client gửi 1.000 request/giây nhưng hệ thống chỉ hoàn tất 700 request/giây, không thể báo throughput đạt 1.000 request/giây.

### 2.3. Resource utilization

Resource utilization mô tả mức sử dụng tài nguyên trong thời gian chạy workload.

Các tài nguyên thường đo:

- CPU utilization và CPU throttling.
- Memory resident set, heap, allocation rate và garbage collection.
- Disk I/O, IOPS, throughput và queue depth.
- Network bandwidth, packet rate, retransmission và connection count.
- Database connections, active queries, lock waits và buffer/cache.
- Thread, worker, event loop và task count.
- Queue depth, consumer lag và thời gian chờ.
- File descriptor, socket và connection pool.

Utilization cao không tự động đồng nghĩa hệ thống lỗi. Cần đối chiếu với latency, throughput, error rate và giới hạn vận hành. CPU 90% có thể vẫn ổn nếu latency đáp ứng SLO và không có throttling; nhưng CPU thấp cùng latency cao có thể chỉ ra queue, lock hoặc dependency đang chặn.

## 3. Mô hình workload

Workload cần mô tả cả nội dung công việc lẫn cách công việc đến hệ thống.

Một mô hình cơ bản có các thành phần:

1. Operation mix: tỷ lệ từng loại thao tác.
2. Arrival pattern: request đến theo nhịp nào.
3. Concurrency: có bao nhiêu thao tác đang hoạt động cùng lúc.
4. Payload profile: kích thước và đặc điểm dữ liệu.
5. User behavior: think time, session và chuỗi thao tác.
6. Data state: kích thước database, cache và mức độ phân tán dữ liệu.
7. Duration: thời gian ramp-up, steady state và ramp-down.
8. Environment: cấu hình máy, instance, network và dependency.

### 3.1. Operation mix

Một hệ thống thường có nhiều loại request với chi phí xử lý khác nhau. Workload nên mô tả tỷ lệ theo nghiệp vụ.

Ví dụ ứng dụng quản lý đơn hàng:

| Operation | Tỷ lệ | Đặc điểm chi phí |
|---|---:|---|
| GET danh sách đơn | 50% | Đọc nhiều row, phân trang |
| GET chi tiết đơn | 25% | Đọc order và các quan hệ |
| POST tạo đơn | 10% | Validate, ghi database, phát event |
| PATCH cập nhật trạng thái | 10% | Ghi dữ liệu và audit |
| GET báo cáo | 5% | Truy vấn tổng hợp, có thể nặng CPU hoặc I/O |

Nếu chỉ benchmark GET đơn giản rồi kết luận toàn bộ hệ thống chịu được tải, kết quả sẽ thiếu đại diện.

### 3.2. Operation mix có thể thay đổi theo thời gian

Tỷ lệ thao tác có thể khác nhau theo giờ hoặc sự kiện:

- Giờ làm việc: nhiều thao tác tra cứu.
- Cuối ngày: nhiều báo cáo.
- Đầu ngày: nhiều thao tác đăng nhập và đồng bộ.
- Đợt mở bán: nhiều request đặt chỗ và thanh toán.
- Sau một đợt lỗi: nhiều request tra cứu trạng thái và retry.

Có thể thiết kế nhiều workload profile thay vì ép tất cả hành vi vào một tỷ lệ trung bình.

### 3.3. Payload profile

Kích thước payload ảnh hưởng đến network, parsing, allocation, serialization và database.

Nên mô tả:

- Kích thước request và response.
- Số lượng field hoặc phần tử trong collection.
- Tỷ lệ dữ liệu rỗng, nhỏ, trung bình và lớn.
- Kích thước file upload/download.
- Độ dài chuỗi và mức độ lồng nhau của JSON.
- Số quan hệ cần tải hoặc cập nhật.
- Tỷ lệ bản ghi nóng so với bản ghi phân tán.

Một workload chỉ dùng payload nhỏ có thể bỏ sót memory pressure hoặc giới hạn request body.

## 4. Arrival rate và concurrency

Hai khái niệm này có liên quan nhưng không giống nhau.

- Arrival rate là tốc độ request mới đến hệ thống.
- Concurrency là số request đang được xử lý hoặc đang tồn tại trong hệ thống tại một thời điểm.

Nếu latency tăng trong khi arrival rate không đổi, số request đang chờ hoặc đang xử lý thường tăng. Ngược lại, nếu test cố định số virtual users, arrival rate có thể giảm khi latency tăng.

### 4.1. Closed workload model

Trong closed model, mỗi virtual user gửi một request, chờ response, nghỉ think time rồi mới gửi request tiếp theo.

Ví dụ:

~~~text
User 1: request -> wait response -> think 2s -> request
User 2: request -> wait response -> think 2s -> request
User 3: request -> wait response -> think 2s -> request
~~~

Khi server chậm, các user hoàn tất request chậm hơn và tốc độ gửi request mới tự giảm. Mô hình này phù hợp với hành vi người dùng tương tác tuần tự, nhưng có thể che giấu việc hệ thống không đáp ứng một arrival rate cố định.

### 4.2. Open workload model

Trong open model, request đến theo arrival schedule độc lập với thời gian hoàn tất request trước đó.

Ví dụ:

~~~text
0 ms:    request A
10 ms:   request B
20 ms:   request C
30 ms:   request D
...
~~~

Nếu hệ thống chậm, request vẫn tiếp tục đến theo lịch. Queue và concurrency tăng, cho thấy khả năng xử lý tải đến ổn định hoặc điểm quá tải.

Mô hình này phù hợp khi arrival rate được quyết định bởi bên ngoài như người dùng độc lập, webhook, sự kiện hoặc producer.

### 4.3. Chọn model theo mục tiêu

| Mục tiêu | Model thường phù hợp | Lý do |
|---|---|---|
| Mô phỏng người dùng thao tác tuần tự | Closed | Think time phụ thuộc response |
| Kiểm tra API chịu arrival rate mục tiêu | Open | Tốc độ đến không tự giảm khi server chậm |
| Đo tải của consumer từ message broker | Open hoặc arrival replay | Producer tạo tốc độ message độc lập |
| Kiểm tra hệ thống tương tác có session | Closed hoặc hybrid | Có think time và chuỗi thao tác |
| Tìm điểm bão hòa | Open ramping arrival rate | Quan sát queue, latency và goodput khi tăng tải |

Một workload hybrid có thể mô hình hóa session người dùng ở tầng cao và arrival rate của request ở tầng service. Điều quan trọng là ghi rõ model và cách sinh tải.

### 4.4. Little's Law

Little's Law liên hệ số lượng công việc trung bình trong hệ thống, throughput và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình, tính theo công việc/giây.
- \(W\): thời gian trung bình một công việc ở trong hệ thống, tính bằng giây.

Ví dụ nếu hệ thống hoàn tất trung bình 200 request/giây và mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình trong hệ thống là khoảng 50:

\[
L = 200 \times 0.25 = 50
\]

Đây là quan hệ trung bình trong điều kiện ổn định và cách định nghĩa phạm vi nhất quán. Không dùng công thức này để suy ra p95 concurrency hoặc dự đoán chính xác hành vi khi hệ thống đang tăng queue mất kiểm soát.

## 5. Latency distribution và percentile

Latency không phải một giá trị duy nhất. Mỗi request có thời gian khác nhau, nên cần xem phân bố.

Các thống kê thường dùng:

- Mean: trung bình cộng.
- Median hoặc p50: 50% request có latency không vượt giá trị này.
- p90: 90% request có latency không vượt giá trị này.
- p95: 95% request có latency không vượt giá trị này.
- p99: 99% request có latency không vượt giá trị này.
- Maximum: latency lớn nhất quan sát được trong mẫu.

### 5.1. Vì sao mean không đủ?

Giả sử có 100 request:

- 95 request hoàn tất trong 100 ms.
- 5 request hoàn tất trong 2.000 ms.

Mean latency là:

\[
\frac{95 \times 100 + 5 \times 2000}{100} = 195\text{ ms}
\]

Mean 195 ms không cho biết rõ 5% request bị chậm tới 2 giây. Median vẫn có thể ở gần 100 ms. p95 hoặc p99 giúp nhìn thấy tail latency.

### 5.2. Percentile là ngưỡng của phân bố

Nếu p95 = 400 ms, có nghĩa khoảng 95% quan sát có latency không vượt 400 ms theo phương pháp tính percentile đã chọn. Khoảng 5% còn lại có thể cao hơn.

Percentile không có nghĩa mỗi request phải nhỏ hơn ngưỡng. SLO cần định nghĩa cửa sổ đo và cách xử lý lỗi, timeout, request bị hủy.

### 5.3. Chọn percentile theo trải nghiệm và rủi ro

| Chỉ số | Dùng để quan sát |
|---|---|
| p50 | Trải nghiệm điển hình ở giữa phân bố |
| p90 | Đuôi chậm vừa phải |
| p95 | Tail latency cho phần lớn người dùng |
| p99 | Các request chậm hiếm nhưng có ảnh hưởng |
| Maximum | Outlier và sự cố cực trị trong mẫu |

Không nên chọn percentile chỉ vì công cụ benchmark có sẵn. Chọn theo tác động nghiệp vụ và số lượng request trong cửa sổ đo.

### 5.4. Percentile phụ thuộc kích thước mẫu

Trong một test có rất ít request, p99 không ổn định và có thể gần với maximum. Cần đủ số quan sát để đánh giá tail latency đáng tin cậy. Báo cáo nên nêu số request, thời gian đo và phương pháp percentile.

### 5.5. Histogram tốt hơn trung bình khi phân tích phân bố

Histogram latency giữ số lượng request theo các bucket thời gian. Có thể dùng histogram để tính percentile gần đúng và so sánh phân bố giữa các giai đoạn.

Khi tổng hợp nhiều instance, không nên lấy trung bình các percentile riêng lẻ rồi gọi đó là percentile toàn hệ thống. Nên tổng hợp histogram hoặc dữ liệu quan sát phù hợp từ các instance.

## 6. Coordinated omission và cách tạo tải

Một benchmark có thể đánh giá thấp tail latency nếu generator chỉ gửi request tiếp theo sau khi request trước hoàn tất.

Hiện tượng này thường được gọi là coordinated omission: khi hệ thống chậm, chính bộ phát tải cũng giảm tốc độ gửi, nên các khoảng thời gian hệ thống đáng lẽ phải nhận request mới không được ghi nhận đầy đủ.

### 6.1. Ví dụ

Giả sử test muốn gửi một request mỗi 100 ms. Server bị treo 2 giây.

- Generator open-loop vẫn có lịch request đến trong khoảng 2 giây đó.
- Generator closed-loop chỉ có một request đang chờ; nó không gửi các request kế tiếp cho đến khi request hiện tại hoàn tất.

Kết quả closed-loop có thể bỏ qua phần lớn thời gian mà người dùng mới đáng lẽ phải chờ.

### 6.2. Biện pháp giảm sai lệch

- Dùng open workload khi mục tiêu là kiểm tra arrival rate cố định.
- Ghi scheduled time và actual send time.
- Theo dõi generator có đủ CPU và network để phát tải không.
- Ghi số request bị trễ, bỏ lịch hoặc không phát được.
- Dùng công cụ có cách hiệu chỉnh coordinated omission được hiểu rõ.
- Báo cáo offered load và achieved load riêng.

Không nên cộng bù latency một cách mù quáng. Cần hiểu công cụ đang đo từ thời điểm nào và request có thực sự được gửi theo lịch hay không.

## 7. Throughput, goodput và error rate

Throughput nên được đo cùng với kết quả nghiệp vụ. Một hệ thống có thể tăng số request hoàn tất bằng cách trả lỗi nhanh, nhưng điều đó không có nghĩa hệ thống xử lý được nhiều công việc hữu ích hơn.

### 7.1. Phân biệt các tốc độ

| Chỉ số | Cách hiểu |
|---|---|
| Offered rate | Số request generator dự định gửi mỗi giây |
| Sent rate | Số request thực sự gửi được mỗi giây |
| Accepted rate | Số request được hệ thống nhận |
| Completion rate | Số request kết thúc mỗi giây, gồm cả thành công và lỗi tùy cách định nghĩa |
| Success throughput | Số request hoàn tất thành công mỗi giây |
| Goodput | Số thao tác nghiệp vụ hợp lệ hoàn tất mỗi giây |

Ví dụ một request tạo đơn trả HTTP 200 nhưng đơn bị tạo thiếu dòng hàng thì không nên tính là goodput thành công nếu tiêu chí nghiệp vụ yêu cầu đầy đủ.

### 7.2. Error rate

Error rate có thể được tính:

\[
\text{Error rate} =
\frac{\text{Số request lỗi}}{\text{Tổng request hoàn tất hoặc được đánh giá}}
\times 100\%
\]

Phải định nghĩa mẫu số. Một số báo cáo tính timeout và cancellation là lỗi; một số phân loại riêng. Request bị generator bỏ lỡ không nên âm thầm biến mất khỏi báo cáo offered load.

### 7.3. Throughput có thể giảm khi tăng tải

Khi hệ thống tiến gần bão hòa:

- Queue tăng.
- Thread hoặc connection bị chiếm lâu hơn.
- Lock contention tăng.
- Garbage collection hoặc I/O chậm lại.
- Timeout và retry làm tăng thêm tải.

Throughput hữu ích có thể chững lại hoặc giảm dù offered rate tiếp tục tăng. Đây là tín hiệu quan trọng để tìm capacity limit.

## 8. Resource utilization và saturation

Utilization cho biết tài nguyên đang được dùng bao nhiêu; saturation cho biết có công việc phải chờ vì tài nguyên không đáp ứng kịp. Hai khái niệm liên quan nhưng không đồng nhất.

Ví dụ:

- CPU utilization cao và run queue tăng: CPU có thể là bottleneck.
- CPU thấp nhưng connection pool luôn cạn: request đang chờ connection.
- Memory tăng liên tục qua nhiều giờ: có thể có leak hoặc cache không giới hạn.
- Disk utilization không cao nhưng I/O latency tăng: storage có thể đang chậm.
- Network bandwidth thấp nhưng retransmission cao: vấn đề có thể ở packet loss hoặc congestion.
- Worker utilization thấp nhưng queue depth tăng: worker có thể bị block ở dependency.

### 8.1. CPU

Đo:

- CPU utilization theo instance và toàn cụm.
- CPU throttling nếu chạy trong container.
- Run queue hoặc số thread runnable.
- User CPU và system CPU.
- CPU theo service hoặc process.

Kết hợp CPU với latency và throughput. CPU cao nhưng throughput tăng tương ứng có thể là sử dụng hiệu quả; CPU cao kéo dài trong khi goodput không tăng cho thấy bão hòa hoặc chi phí xử lý không hữu ích.

### 8.2. Memory và garbage collection

Đo:

- RSS hoặc working set.
- Heap used và heap committed.
- Allocation rate.
- Garbage collection frequency và pause time.
- Object retention hoặc cache size.
- OOM, swap hoặc memory pressure.

Workload cần kéo dài đủ lâu để quan sát xu hướng memory. Một bài test ngắn có thể không phát hiện leak tích lũy hoặc GC pause theo chu kỳ.

### 8.3. Disk và storage

Đo:

- Read/write throughput.
- IOPS.
- I/O latency.
- Queue depth.
- Disk space và tốc độ tăng file.
- Temporary file và log volume.

Một workload ghi nhiều dữ liệu nhỏ có thể có đặc tính khác workload ghi ít file lớn. Payload profile và operation mix cần phản ánh điều đó.

### 8.4. Network

Đo:

- Inbound và outbound bandwidth.
- Số connection.
- Connection establishment rate.
- Retransmission và packet loss.
- TLS handshake time nếu thuộc phạm vi.
- Response size và request size.

Generator cũng có thể trở thành bottleneck network. Cần đo cả máy phát tải để không nhầm giới hạn generator với giới hạn hệ thống.

### 8.5. Database và connection pool

Đo:

- Active, idle và waiting connections.
- Connection acquisition latency.
- Query latency theo nhóm.
- Lock wait và deadlock.
- Transaction duration.
- Buffer/cache hit.
- Replication lag nếu có.
- CPU, memory và I/O của database.

Nếu ứng dụng chờ lấy connection, server-side handler latency có thể chưa bắt đầu hoặc chưa bao gồm thời gian chờ. Cần phân biệt client latency, pool wait và query execution.

### 8.6. Queue và worker

Đo:

- Queue depth.
- Oldest message age.
- Consumer lag.
- Worker active/idle.
- Processing duration.
- Retry count và dead-letter count.
- Thời gian chờ từ enqueue đến bắt đầu xử lý.

Throughput của producer cao hơn consumer trong thời gian dài sẽ làm backlog tăng. Một hệ thống có thể chưa trả lỗi nhưng không còn đáp ứng thời hạn nghiệp vụ.

## 9. Bottleneck và saturation point

Bottleneck là thành phần giới hạn tốc độ hoặc khả năng xử lý của toàn hệ thống. Saturation point là vùng tải mà thêm offered load không còn tạo thêm goodput tương ứng, thường kèm latency hoặc error rate tăng.

### 9.1. Dấu hiệu thường gặp

| Quan sát | Bottleneck có thể liên quan |
|---|---|
| CPU cao, run queue tăng, goodput chững | CPU hoặc lock contention |
| Pool wait tăng, DB connections chạm giới hạn | Connection pool hoặc database capacity |
| Query latency tăng, DB I/O cao | Database storage hoặc query plan |
| Queue depth tăng liên tục | Consumer capacity hoặc dependency downstream |
| Memory tăng dần, GC pause dài | Allocation pressure, cache hoặc leak |
| Network retransmission tăng | Network path hoặc peer |
| CPU thấp, latency cao, thread blocked | Dependency wait, lock hoặc pool |
| Error 429/503 tăng | Rate limit hoặc capacity protection |

Đây là giả thuyết chẩn đoán, không phải kết luận. Cần trace và metric ở đúng thành phần để xác nhận.

### 9.2. Tìm bottleneck bằng cách tăng tải có kiểm soát

Tăng offered load theo các bậc:

1. Baseline thấp.
2. Mức tải dự kiến.
3. Mức tải cao hơn.
4. Mức gần giới hạn.
5. Mức vượt giới hạn nếu môi trường cho phép.

Ở mỗi bậc, ghi latency distribution, goodput, error rate, resource utilization và saturation signals. Nếu goodput chững trong khi latency tăng nhanh, hệ thống có thể đã chạm bottleneck.

### 9.3. Không chỉ quan sát CPU

CPU thường dễ nhìn thấy nhưng không phải lúc nào cũng là giới hạn. Một service có thể dùng ít CPU nhưng bị chặn bởi database lock, pool, rate limit hoặc network. Phân tích cần kết hợp các metric và trace.

## 10. Các dạng workload test

Mỗi dạng workload trả lời một câu hỏi khác nhau.

| Dạng test | Mục tiêu | Đặc điểm tải |
|---|---|---|
| Baseline | Đo hành vi ở tải thấp, làm mốc so sánh | Tải nhỏ, ổn định |
| Load test | Xác minh yêu cầu ở tải dự kiến | Workload đại diện, giữ tải đủ lâu |
| Stress test | Tìm giới hạn và cách hệ thống suy giảm | Tăng tải vượt mức mục tiêu |
| Spike test | Quan sát phản ứng trước đợt tăng tải đột ngột | Tăng nhanh, giảm nhanh hoặc giữ ngắn |
| Soak / endurance test | Phát hiện leak và suy giảm dài hạn | Tải ổn định trong thời gian dài |
| Capacity test | Xác định năng lực xử lý dưới tiêu chí đã định | Tăng tải có kiểm soát đến ngưỡng |
| Scalability test | Đo thay đổi năng lực khi thêm tài nguyên | So sánh nhiều cấu hình |
| Volume test | Kiểm tra khối lượng dữ liệu lớn | Dataset lớn, truy vấn và cập nhật thực tế |

Không nên gọi mọi test gửi nhiều request là load test. Hãy nêu rõ câu hỏi mà test cần trả lời.

## 11. Thiết kế load profile theo thời gian

Một test cần có các giai đoạn:

1. Setup và xác minh hệ thống sẵn sàng.
2. Warm-up.
3. Ramp-up.
4. Steady state.
5. Ramp-down.
6. Cool-down và thu thập kết quả cuối.

### 11.1. Warm-up

Warm-up cho phép hệ thống ổn định cache, JIT, connection pool, database buffer hoặc các cơ chế khởi tạo. Không nên trộn số liệu warm-up vào kết quả steady-state nếu mục tiêu là đo trạng thái ổn định.

Warm-up cũng có thể là một phần yêu cầu nếu người dùng thực tế thường truy cập ngay sau khi deploy hoặc scale từ zero. Khi đó cần một test riêng cho cold start.

### 11.2. Ramp-up

Ramp-up tăng tải từ từ để tránh một spike ngoài ý muốn. Ví dụ:

| Giai đoạn | Offered rate |
|---|---:|
| Phút 0-2 | 50 request/giây |
| Phút 2-4 | 100 request/giây |
| Phút 4-6 | 200 request/giây |
| Phút 6-8 | 300 request/giây |

Đây là ví dụ. Mỗi bước cần đủ thời gian để đo được trạng thái có ý nghĩa.

### 11.3. Steady state

Steady state là giai đoạn duy trì workload tương đối ổn định để đo SLO và resource usage. Cần xác định:

- Offered rate hoặc concurrency mục tiêu.
- Thời lượng.
- Khoảng warm-up được loại khỏi báo cáo.
- Điều kiện dừng sớm khi hệ thống mất an toàn.
- Metric và sampling interval.

### 11.4. Ramp-down

Ramp-down giảm tải có kiểm soát. Giai đoạn này giúp quan sát queue drain, worker shutdown, connection release và thời gian phục hồi. Không nên kết thúc test ngay khi ngừng phát request nếu còn backlog.

## 12. Workload đại diện cho người dùng

Workload cần mô tả hành vi, không chỉ endpoint.

Ví dụ một session mua hàng:

1. Xem danh mục.
2. Tìm kiếm sản phẩm.
3. Xem chi tiết.
4. Thêm vào giỏ.
5. Cập nhật số lượng.
6. Tạo đơn.
7. Tra cứu trạng thái.

Các bước có thể có think time và xác suất rẽ nhánh. Một số người dùng chỉ xem sản phẩm, một số hoàn tất mua hàng. Nếu mọi virtual user đều chạy cùng một chuỗi, workload có thể không đại diện.

### 12.1. Session mix

| Session | Tỷ lệ giả định | Chuỗi thao tác |
|---|---:|---|
| Browse only | 55% | Danh mục, tìm kiếm, chi tiết |
| Cart activity | 25% | Browse, thêm giỏ, cập nhật giỏ |
| Purchase | 15% | Browse, giỏ, checkout, tạo đơn |
| Order tracking | 5% | Đăng nhập, tra cứu đơn |

Tỷ lệ cần lấy từ analytics hoặc giả định được chủ sản phẩm xác nhận. Không nên dùng tỷ lệ tùy ý rồi coi là lưu lượng thực tế.

### 12.2. Think time

Think time là thời gian người dùng chờ hoặc suy nghĩ giữa các thao tác. Có thể mô hình bằng một phân bố thay vì một giá trị cố định.

Ví dụ:

- Nhanh: 1-3 giây.
- Thông thường: 3-10 giây.
- Dài: 10-30 giây.

Các khoảng này chỉ minh họa. Dữ liệu thực tế có thể lấy từ analytics hoặc nghiên cứu người dùng. Think time làm giảm request rate trong closed model và thay đổi concurrency.

### 12.3. Dữ liệu người dùng và cache locality

Nếu mọi virtual user truy cập cùng một bản ghi, cache hit rate có thể cao bất thường. Nếu mọi request dùng dữ liệu hoàn toàn ngẫu nhiên, cache hit rate có thể thấp hơn thực tế.

Workload nên mô tả:

- Số user và session.
- Phân bố user theo tenant.
- Tỷ lệ truy cập dữ liệu nóng.
- Tỷ lệ truy cập dữ liệu lạnh.
- Phân bố key theo Zipf hoặc phân bố gần thực tế nếu có căn cứ.
- Tỷ lệ cache hit kỳ vọng.

Không dùng một key cố định cho tất cả request nếu mục tiêu là mô phỏng truy cập phân tán.

## 13. Workload dữ liệu và trạng thái hệ thống

Kết quả hiệu năng phụ thuộc vào dataset. Database chỉ có vài trăm row có thể cho kết quả khác xa database có hàng chục triệu row.

Mô tả dataset:

- Tổng số bản ghi.
- Kích thước bảng và index.
- Số tenant hoặc partition.
- Phân bố bản ghi theo thời gian.
- Tỷ lệ bản ghi active/archived.
- Cardinality của trường lọc.
- Tỷ lệ join và quan hệ.
- Số lượng bản ghi nóng.
- Tỷ lệ dữ liệu cache.

### 13.1. Dataset nhỏ và lớn

| Dataset | Có thể phát hiện | Có thể bỏ sót |
|---|---|---|
| Nhỏ | Lỗi chức năng, baseline đơn giản | Index lớn, partition, storage pressure |
| Gần production | Query plan và cache behavior thực tế hơn | Một số tình huống cực lớn hoặc hiếm |
| Synthetic lớn | Capacity và volume behavior | Phân bố dữ liệu không giống production |

Dataset cần đủ đại diện và tuân thủ chính sách dữ liệu. Không nên sao chép dữ liệu cá nhân production vào môi trường test nếu chưa được phép và bảo vệ phù hợp.

### 13.2. Data skew

Data skew xảy ra khi một số key hoặc partition nhận phần lớn request. Nó có thể tạo hotspot dù tổng tải không cao.

Ví dụ 30% request truy cập một tenant lớn hoặc một SKU phổ biến. Test cần có workload hotspot nếu sản phẩm có đặc điểm đó.

### 13.3. Read/write ratio

Tỷ lệ đọc/ghi ảnh hưởng đến lock, cache invalidation, replication và I/O.

Ví dụ:

- 90% read / 10% write.
- 70% read / 30% write.
- 50% read / 50% write.

Đừng thay đổi tỷ lệ này mà không ghi vào test definition. Hai workload cùng 200 request/giây nhưng tỷ lệ ghi khác nhau có thể tạo resource profile khác biệt lớn.

## 14. Mức tải, concurrency và số người dùng ảo

Số virtual users không phải là throughput. Một user có thể gửi nhiều request trong một giây hoặc rất ít request tùy think time và latency.

Trong closed model, quan hệ gần đúng:

\[
\text{Throughput} \approx
\frac{\text{Concurrent users}}
{\text{Response time} + \text{Think time}}
\]

Ví dụ 100 user, response time trung bình 0,5 giây và think time 1,5 giây:

\[
\text{Throughput} \approx \frac{100}{0.5+1.5}=50
\]

Khoảng 50 iteration/giây theo mô hình đơn giản. Một iteration có thể gồm nhiều request nên request throughput còn phụ thuộc số request trong mỗi iteration.

Đây là ước lượng, không thay thế đo thực tế. Khi response time thay đổi, closed model tự thay đổi tốc độ gửi.

### 14.1. Không suy số user từ request rate nếu thiếu hành vi

Muốn chuyển từ 300 request/giây sang số user ảo, cần biết:

- Mỗi user có bao nhiêu request trong một iteration.
- Think time.
- Response time.
- Session mix.
- Tỷ lệ user đang hoạt động.

Nếu thiếu dữ liệu, nên báo rõ giả định thay vì đưa ra một số user có vẻ chính xác.

### 14.2. Concurrent requests khác concurrent users

Một user có thể mở nhiều request song song. Một request có thể tạo nhiều call nội bộ hoặc fan-out tới dependency. Cần phân biệt:

- Concurrent sessions.
- Concurrent client requests.
- In-flight server requests.
- Active worker tasks.
- Database connections.
- Concurrent dependency calls.

Các con số này có thể khác nhau đáng kể.

## 15. Kết hợp latency, throughput và resource utilization

Ba nhóm chỉ số phải được đọc cùng nhau.

| Latency | Goodput | Resource | Diễn giải có thể có |
|---|---|---|---|
| Thấp | Tăng theo tải | Còn headroom | Hệ thống đang xử lý tốt |
| Tăng nhẹ | Tăng | Utilization tăng | Tải tăng nhưng chưa bão hòa |
| Tăng nhanh | Chững | CPU hoặc I/O gần giới hạn | Có thể đã chạm bottleneck |
| Tăng nhanh | Giảm | Queue và error tăng | Bão hòa hoặc overload |
| Cao | Thấp | CPU thấp | Dependency wait, lock, pool hoặc network |
| Thấp | Cao | Memory tăng liên tục | Có thể có leak hoặc cache tăng không giới hạn |
| Thấp ở p50, cao ở p99 | Ổn định | GC pause hoặc queue spikes | Tail latency do sự kiện gián đoạn |

Không kết luận bottleneck từ một snapshot. Cần xem chuỗi thời gian và tương quan giữa metric.

## 16. Thiết kế test profile

Nên duy trì nhiều profile để trả lời những câu hỏi khác nhau.

### 16.1. Profile A: tải thường ngày

Mục tiêu: xác minh SLO trong điều kiện đại diện.

- Operation mix dựa trên analytics.
- Arrival pattern theo giờ bình thường.
- Dataset gần với production.
- Warm-up và steady state rõ ràng.
- Đo p50, p95, p99, goodput, error rate và tài nguyên.

### 16.2. Profile B: giờ cao điểm

Mục tiêu: xác minh năng lực khi traffic tăng.

- Tăng arrival rate theo ramp-up.
- Tăng tỷ lệ thao tác tạo đơn hoặc truy vấn phổ biến nếu có căn cứ.
- Dùng data skew và cache locality phù hợp.
- Theo dõi queue, pool wait và saturation.

### 16.3. Profile C: spike

Mục tiêu: kiểm tra phản ứng khi traffic tăng đột ngột.

- Tăng nhanh từ baseline lên mức đỉnh.
- Giữ tải trong khoảng xác định.
- Hạ tải và quan sát recovery.
- Đo thời gian drain backlog và phục hồi latency.

### 16.4. Profile D: soak

Mục tiêu: phát hiện suy giảm theo thời gian.

- Duy trì workload ổn định trong thời gian dài.
- Theo dõi memory, file handles, connection pool, queue và GC.
- So sánh metric đầu, giữa và cuối test.
- Kiểm tra error accumulation và resource leak.

### 16.5. Profile E: stress

Mục tiêu: tìm giới hạn và cách hệ thống suy giảm.

- Tăng tải từng bước vượt mục tiêu.
- Quan sát goodput plateau, latency tail và error.
- Kiểm tra overload protection, rate limit và graceful degradation.
- Dừng theo guardrail để bảo vệ môi trường.

## 17. Xác định điểm dừng và guardrail

Stress test hoặc spike test có thể gây quá tải. Test plan cần nêu trước điều kiện dừng.

Ví dụ guardrail:

- Error rate vượt ngưỡng trong một khoảng liên tục.
- Latency p99 vượt giới hạn an toàn.
- Database connection pool cạn.
- Memory tiến gần giới hạn container.
- Disk còn dưới ngưỡng an toàn.
- Queue backlog vượt mức có thể phục hồi.
- Dependency ngoài bắt đầu rate limit hoặc trả lỗi.

Guardrail cần có người chịu trách nhiệm và cách dừng generator. Không nên để test tiếp tục vô hạn chỉ vì mục tiêu là tìm điểm gãy.

## 18. Đo latency chính xác

### 18.1. Dùng đồng hồ phù hợp

Đo duration trong cùng process nên dùng monotonic clock để tránh thay đổi giờ hệ thống làm sai thời lượng. Khi nối sự kiện giữa nhiều máy, cần trace hoặc timestamp đồng bộ và hiểu sai số clock.

### 18.2. Tách client-side và server-side

Ghi nhận:

- Client start.
- Request sent.
- Gateway received.
- Service started.
- Dependency started/finished.
- Service finished.
- Response received.

Các mốc giúp phân rã latency thành network, queue, application và dependency time.

### 18.3. Timeout cần được tính vào kết quả

Request timeout không nên bị loại khỏi báo cáo latency. Nó là một kết quả có ý nghĩa. Có thể báo timeout count và timeout rate riêng, nhưng không được chỉ tính các request nhanh đã thành công rồi kết luận p95 tốt.

### 18.4. Request bị hủy

Cancellation có thể đến từ client hoặc hệ thống. Cần phân loại:

- Client hủy vì người dùng rời trang.
- Generator hủy do deadline.
- Server hủy do overload hoặc shutdown.
- Dependency timeout dẫn đến hủy workflow.

Phân loại giúp hiểu error rate và latency distribution.

## 19. Kiểm tra tính hợp lệ của generator

Bộ phát tải có thể trở thành bottleneck hoặc sinh tải không giống dự kiến.

Theo dõi:

- CPU và memory của generator.
- Network utilization.
- Số socket và file descriptor.
- Số request scheduled, sent và completed.
- Scheduler lag.
- Connection reuse và TLS behavior.
- DNS cache.
- Queue nội bộ của generator.

Nếu generator không phát được tải mục tiêu, test không chứng minh server đã chịu được tải đó.

### 19.1. Distributed load generation

Khi cần nhiều generator:

- Chia rõ phần tải mỗi node.
- Đồng bộ thời gian và cấu hình.
- Tránh các node dùng chung một bottleneck ngoài ý muốn.
- Tổng hợp histogram đúng cách.
- Thu thập lỗi và scheduler lag từ từng node.
- Ghi lại phiên bản script và seed.

Không cộng đơn giản các p95 của từng node để tạo p95 toàn cục.

## 20. Kiểm soát môi trường và khả năng tái lập

Kết quả benchmark chỉ có thể so sánh nếu biết điều kiện tạo ra nó.

Ghi lại:

- Phiên bản ứng dụng và commit.
- Cấu hình instance, CPU, memory và autoscaling.
- Database version, schema và index.
- Cache state.
- Dataset size và seed.
- Network topology.
- Dependency versions và quota.
- Load generator version và script revision.
- Operation mix và arrival schedule.
- Warm-up, ramp-up, steady state và ramp-down.
- Thời điểm test và các hoạt động nền.

Nếu autoscaling được bật, ghi lại số instance theo thời gian. Nếu cache warm/cold thay đổi giữa hai lần chạy, so sánh latency có thể không công bằng.

## 21. Thiết kế test case workload

Một test case workload nên có:

| Trường | Nội dung |
|---|---|
| Test ID | Mã định danh |
| Requirement ID | Yêu cầu phi chức năng nguồn |
| Risk | Hậu quả nếu không đạt |
| Target service | Service hoặc endpoint |
| Operation mix | Tỷ lệ từng thao tác |
| Arrival model | Open, closed hoặc hybrid |
| Arrival rate | Request hoặc iteration mỗi giây |
| Concurrency | In-flight request hoặc user mục tiêu |
| Payload profile | Kích thước và phân bố dữ liệu |
| Dataset | Kích thước, skew và cache state |
| Duration | Warm-up, ramp-up, steady state, ramp-down |
| Expected latency | Percentile và ngưỡng |
| Expected throughput | Goodput hoặc success throughput |
| Expected resources | CPU, memory, pool, queue và giới hạn |
| Error budget | Tỷ lệ lỗi được phép |
| Guardrails | Điều kiện dừng |
| Evidence | Histogram, metrics, traces và log |
| Environment | Phiên bản và cấu hình |

### 21.1. Test case mẫu: tải API ổn định

| Trường | Nội dung |
|---|---|
| Test ID | TC-NFR-LOAD-001 |
| Requirement | REQ-API-LATENCY-01 |
| Mục tiêu | Xác minh latency và goodput ở tải thường ngày |
| Workload | 70% list, 20% detail, 10% update |
| Arrival model | Open |
| Offered rate | 300 request/giây |
| Duration | Warm-up 5 phút, steady state 30 phút |
| Payload | Phân bố nhỏ/vừa/lớn theo profile đã chốt |
| Dataset | Dataset gần production, có hot key |
| Expected latency | p95 không vượt 400 ms |
| Expected throughput | Goodput đạt ngưỡng đã phê duyệt |
| Expected resources | CPU không duy trì trên budget; memory ổn định |
| Error criteria | Error rate dưới 0,5% |
| Oracle | Histogram, success count, resource metrics và trace |

### 21.2. Test case mẫu: tìm saturation point

| Trường | Nội dung |
|---|---|
| Test ID | TC-NFR-STRESS-002 |
| Requirement | REQ-SERVICE-CAPACITY-02 |
| Mục tiêu | Xác định vùng goodput chững và latency tăng nhanh |
| Workload | Operation mix giờ cao điểm |
| Arrival model | Open |
| Load steps | Tăng arrival rate theo các bậc đã định |
| Duration | Mỗi bậc giữ đủ lâu để đo |
| Expected | Xác định mức tải tối đa còn đáp ứng SLO |
| Guardrail | Dừng khi vượt error, memory hoặc queue limit |
| Oracle | Goodput, p95/p99, error rate, CPU, memory, queue và DB |

### 21.3. Test case mẫu: soak và resource leak

| Trường | Nội dung |
|---|---|
| Test ID | TC-NFR-SOAK-003 |
| Requirement | REQ-SERVICE-STABILITY-03 |
| Mục tiêu | Phát hiện suy giảm tài nguyên theo thời gian |
| Workload | Operation mix ổn định |
| Arrival model | Theo profile production |
| Duration | Ví dụ 8 giờ hoặc thời lượng được phê duyệt |
| Expected latency | Percentile không suy giảm vượt ngưỡng |
| Expected throughput | Goodput duy trì ổn định |
| Expected resources | Memory, connection và handle không tăng không giới hạn |
| Oracle | Time-series metrics, histogram, pool stats và error logs |

## 22. Phân tích kết quả và chẩn đoán

Khi test không đạt, nên đi theo thứ tự:

1. Xác minh generator đã phát đúng workload.
2. Xác minh dữ liệu và environment đúng profile.
3. Xác định thời điểm latency bắt đầu tăng.
4. So sánh offered rate, completed throughput và goodput.
5. Xem error rate, timeout và retry.
6. Đối chiếu CPU, memory, I/O, network, pool và queue.
7. Dùng trace để xác định thành phần chiếm thời gian.
8. Kiểm tra autoscaling, throttling và dependency limit.
9. Tái chạy cùng profile sau khi thay đổi.

### 22.1. Ví dụ phân tích

Tình huống:

- Offered rate tăng từ 200 lên 400 request/giây.
- Goodput tăng đến 300 rồi gần như giữ nguyên.
- p95 tăng từ 250 ms lên 1,2 giây.
- CPU ứng dụng chỉ khoảng 45%.
- Connection pool có nhiều request chờ.
- Database active connections chạm giới hạn.

Giả thuyết ban đầu: giới hạn connection hoặc database capacity có thể là bottleneck. Cần kiểm tra pool wait, query duration và database metrics để xác nhận. Chỉ tăng CPU ứng dụng có thể không giải quyết vấn đề.

### 22.2. So sánh trước và sau thay đổi

Khi đánh giá tối ưu:

- Dùng cùng workload revision.
- Dùng cùng dataset hoặc seed.
- Giữ cấu hình generator và environment tương đương.
- Chạy đủ warm-up và steady state.
- So sánh histogram, goodput, error và resource time series.
- Lặp lại để đánh giá độ biến thiên.

Không chọn một lần chạy tốt nhất nếu các lần còn lại không ổn định.

## 23. Báo cáo kết quả workload

Một báo cáo có thể gồm:

### Workload definition

- Mục tiêu test.
- Operation mix.
- Arrival model và rate.
- Concurrency.
- Payload và dataset.
- Thời lượng từng giai đoạn.

### Environment

- Phiên bản ứng dụng.
- Cấu hình hạ tầng.
- Database và dependency.
- Generator nodes.

### Results

- Offered, sent, accepted và completed rate.
- Goodput.
- p50, p90, p95, p99 và maximum latency.
- Error, timeout và cancellation rate.
- CPU, memory, GC, disk, network, pool và queue.
- Saturation point hoặc giới hạn quan sát được.

### Interpretation

- Tiêu chí nào đạt hoặc không đạt.
- Khoảng thời gian xảy ra suy giảm.
- Bottleneck đã xác nhận và giả thuyết chưa xác nhận.
- Rủi ro và giới hạn của phép đo.
- Test hoặc thay đổi tiếp theo.

### Traceability

~~~text
REQ-NFR-API-01
  -> SLO: p95 <= 400 ms at target workload
  -> Workload: 70/20/10 operation mix, 300 req/s
  -> Test: TC-NFR-LOAD-001
  -> Evidence: latency histogram, goodput, resource metrics
  -> Result: PASS / FAIL with run identifier
~~~

## 24. Những sai lầm thường gặp

- **Chỉ ghi số virtual users:** không mô tả arrival rate và hành vi.
- **Không phân biệt open và closed model:** có thể che giấu quá tải.
- **Chỉ báo mean latency:** bỏ sót tail latency.
- **Bỏ request timeout khỏi kết quả:** làm số liệu đẹp giả tạo.
- **Chỉ đo server CPU:** bỏ qua pool, database, queue và network.
- **Chỉ dùng một endpoint:** workload không đại diện operation mix.
- **Chỉ dùng payload nhỏ:** bỏ sót memory và serialization cost.
- **Dataset quá nhỏ:** query và cache behavior không giống môi trường thật.
- **Một key cho mọi user:** tạo cache locality bất thường.
- **Không kiểm tra generator:** nhầm giới hạn generator với giới hạn server.
- **Không có warm-up hoặc trộn warm-up vào steady state:** kết quả khó so sánh.
- **Chạy quá ngắn:** bỏ sót leak và suy giảm dài hạn.
- **Không đặt guardrail:** stress test có thể làm hỏng môi trường.
- **Cộng trung bình percentile của từng node:** tạo thống kê tổng hợp sai.
- **Không ghi phiên bản và cấu hình:** không tái lập được benchmark.
- **Chỉ tối ưu throughput:** bỏ qua latency và tỷ lệ lỗi.
- **Nhầm utilization cao với bottleneck:** không xem saturation và queue.

## 25. Checklist review workload

| Nhóm | Câu hỏi |
|---|---|
| Requirement | Ngưỡng latency, throughput, error và resource có rõ không? |
| Scope | Đo client-side, server-side hay workflow? |
| Operation mix | Các loại thao tác có đại diện không? |
| Arrival | Open, closed hay hybrid? Vì sao chọn? |
| Rate | Offered rate và achieved rate có được tách không? |
| Concurrency | Đo concurrent user, request, worker hay connection? |
| Think time | Hành vi session có think time hợp lý không? |
| Payload | Có phân bố kích thước và cấu trúc dữ liệu không? |
| Dataset | Kích thước, skew và cache state có phù hợp không? |
| Duration | Warm-up, ramp-up, steady state và ramp-down đã rõ chưa? |
| Latency | Có p50, p95, p99 và timeout không? |
| Throughput | Có success throughput hoặc goodput không? |
| Resources | Có CPU, memory, I/O, network, pool và queue không? |
| Generator | Generator có đủ năng lực phát tải không? |
| Guardrails | Điều kiện dừng có rõ không? |
| Environment | Version và cấu hình có được ghi lại không? |
| Evidence | Histogram, metrics, traces và logs có liên kết được không? |
| Traceability | Test có nối requirement, risk và SLO không? |

## 26. Quy trình thực hành

Khi thiết kế workload cho latency, throughput và resource utilization:

1. Đọc yêu cầu phi chức năng và xác định SLI, SLO hoặc acceptance criteria.
2. Xác định service, endpoint hoặc workflow thuộc phạm vi.
3. Thu thập operation mix và hành vi người dùng từ nguồn có căn cứ.
4. Chọn open, closed hoặc hybrid workload model.
5. Xác định arrival rate, concurrency, think time và session mix.
6. Xác định payload profile, dataset size, data skew và cache state.
7. Thiết kế warm-up, ramp-up, steady state và ramp-down.
8. Chọn latency percentile, goodput, error rate và resource metrics.
9. Kiểm tra generator có thể phát tải và ghi nhận scheduled load.
10. Đặt guardrail và điều kiện dừng.
11. Chạy baseline, load, stress, spike hoặc soak theo câu hỏi cần trả lời.
12. Đối chiếu latency, throughput, resource và saturation theo cùng timeline.
13. Dùng trace và metrics để xác nhận bottleneck.
14. Lưu environment, script revision, seed và kết quả để tái lập.
15. Liên kết workload, test case và evidence với requirement và risk.

Workload tốt mô tả được công việc thực tế, nhịp request đến, mức đồng thời và dữ liệu mà hệ thống phải xử lý. Latency cho biết mỗi thao tác phải chờ bao lâu; throughput cho biết hệ thống hoàn tất được bao nhiêu công việc; resource utilization và saturation cho biết năng lực đang được sử dụng ở đâu và giới hạn nằm ở đâu. Khi đo cả ba nhóm trên cùng một workload có thể tái lập, nhóm kiểm thử có thể xác định hệ thống đáp ứng SLO ở mức tải nào, suy giảm ra sao khi quá tải và cần cải thiện thành phần nào.
