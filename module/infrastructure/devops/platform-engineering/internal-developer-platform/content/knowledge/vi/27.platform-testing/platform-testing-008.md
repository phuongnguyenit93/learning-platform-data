# Đánh giá tải, giới hạn đồng thời và tác động của công việc chậm

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Các thao tác tự phục vụ thường đi qua nhiều lớp: portal, API, policy engine, workflow engine, queue, worker, provider adapter và hệ thống bên ngoài như cloud, Git, registry hoặc secret manager. Khi nhiều nhóm cùng sử dụng nền tảng, số request tăng lên và các tác vụ có thời gian xử lý rất khác nhau.

Một request đọc service catalog có thể hoàn tất trong vài chục mili giây; một request tạo repository có thể mất vài giây; provisioning một môi trường có thể kéo dài nhiều phút; một provider bị chậm có thể giữ worker lâu hơn dự kiến. Nếu chỉ kiểm thử một request đơn lẻ, nền tảng có thể trông ổn định nhưng vẫn quá tải khi nhiều request đến cùng lúc hoặc khi một nhóm công việc chậm chiếm hết worker và connection.

Đánh giá tải (load testing) cần đo khả năng xử lý dưới một mô hình sử dụng thực tế. Kiểm thử đồng thời (concurrency testing) cần xác định số request, operation hoặc worker có thể chạy song song mà vẫn đáp ứng giới hạn tài nguyên và SLO. Đánh giá tác động của công việc chậm cần tìm hiểu cách latency, queue backlog và thời gian giữ tài nguyên ảnh hưởng tới những công việc khác. Kết quả giúp đặt concurrency limit, quota, timeout, worker pool, queue policy và admission control phù hợp.

## 1. Mục tiêu kiểm thử tải cho IDP

Mục tiêu không chỉ là tìm số request mỗi giây lớn nhất. Một IDP cần phục vụ nhiều loại hành trình với đặc điểm khác nhau:

- Tra cứu service catalog và tài liệu.
- Tạo repository hoặc project từ template.
- Tạo, cập nhật hoặc thu hồi environment.
- Chạy build, scan, publish và deploy.
- Yêu cầu cấp secret hoặc rotate credential.
- Theo dõi operation và xem log/metric/trace.
- Thực hiện approval và các workflow vận hành.
- Đồng bộ inventory hoặc chạy tác vụ nền.

Mỗi hành trình sử dụng tài nguyên và dependency khác nhau. Một bài test tốt cần trả lời:

1. Nền tảng xử lý được bao nhiêu request hoặc operation trong điều kiện đã xác định?
2. Latency của từng loại hành trình thay đổi thế nào khi tải tăng?
3. Số công việc chạy đồng thời tối đa là bao nhiêu trước khi SLO suy giảm?
4. Thành phần nào trở thành bottleneck: API, database, queue, worker, provider hay network?
5. Công việc chậm có làm nghẽn công việc nhanh hoặc capability không liên quan không?
6. Queue backlog tăng và giảm ra sao khi tốc độ đến vượt tốc độ xử lý?
7. Concurrency limit và quota có bảo vệ được hệ thống không?
8. Khi tải giảm hoặc dependency phục hồi, hệ thống có trở lại trạng thái bình thường không?

Kết quả phải gắn với cấu hình thử nghiệm, loại workload, thời gian chạy, môi trường và giới hạn provider. Không có một con số capacity có ý nghĩa nếu không nói rõ điều kiện đo.

## 2. Phân biệt throughput, concurrency và latency

Ba đại lượng này liên quan nhưng không thể thay thế nhau.

- **Throughput:** số công việc hoàn tất trong một đơn vị thời gian, ví dụ request/giây hoặc operation/phút.
- **Concurrency:** số công việc đang được xử lý hoặc đang tồn tại trong hệ thống cùng một thời điểm.
- **Latency:** thời gian từ khi một công việc bắt đầu đến khi nó đạt mốc hoàn tất được định nghĩa.

Một hệ thống có thể có concurrency cao nhưng throughput thấp nếu mỗi công việc giữ tài nguyên lâu. Ngược lại, một API đọc nhanh có thể xử lý throughput cao với số request đang chạy thấp.

Cần xác định latency theo đúng ranh giới. Với API bất đồng bộ, thời gian trả HTTP 202 chỉ là admission latency; người dùng còn quan tâm thời gian từ submit tới operation completion. Nên đo riêng:

- Request latency: thời gian API phản hồi.
- Queue wait: thời gian công việc chờ worker.
- Execution time: thời gian worker thực hiện.
- Dependency time: thời gian chờ provider hoặc service khác.
- End-to-end completion time: từ submit tới khi postcondition được xác minh.

Nếu chỉ đo API latency, một nền tảng có thể trả 202 rất nhanh trong khi queue tăng vô hạn và operation hoàn tất sau hàng giờ.

## 3. Mô hình tải: arrival rate và virtual users

Có hai cách phổ biến để tạo tải.

**Closed workload model** dùng một số lượng user hoặc virtual user cố định. Mỗi user gửi request, chờ phản hồi, nghỉ theo think time rồi gửi tiếp. Khi hệ thống chậm, user đó tự động giảm tốc độ gửi request vì đang chờ response. Mô hình này phù hợp với một số hành vi tương tác nhưng có thể che giấu tình trạng quá tải vì arrival rate giảm theo latency.

**Open workload model** xác định tốc độ request đến độc lập với thời gian phản hồi, ví dụ 20 request mỗi giây. Nếu hệ thống chậm, request tiếp tục đến và hàng đợi thể hiện rõ tình trạng tích tụ. Mô hình này phù hợp để kiểm tra admission control, queueing và khả năng chịu tải của API.

Nên chọn mô hình theo câu hỏi cần trả lời. Nếu muốn mô phỏng số developer đang thao tác trên portal, closed model có thể phù hợp. Nếu muốn kiểm tra webhook, automation hoặc event burst tới platform API, open model thường phản ánh áp lực tốt hơn.

### Mô hình tải phải mô tả được hành vi

Một test profile cần khai báo:

- Số lượng user, client hoặc producer.
- Arrival rate và cách ramp-up.
- Tỷ lệ từng loại operation.
- Think time hoặc khoảng nghỉ.
- Burst pattern và thời gian duy trì.
- Tỷ lệ thành công/lỗi dự kiến.
- Kích thước payload và số resource mỗi operation.
- Dependency profile và giới hạn provider.
- Thời gian chạy và điều kiện dừng.

Không nên tạo hàng nghìn request giống hệt nhau nếu traffic thật có nhiều loại hành trình. Một workload mix hợp lý có thể gồm nhiều request đọc catalog, một tỷ lệ nhỏ tạo project, một số workflow provisioning và các request theo dõi operation.

## 4. Dùng định luật Little để hiểu concurrency

Định luật Little mô tả quan hệ giữa số công việc trung bình đang nằm trong hệ thống, tốc độ đến và thời gian lưu lại:

`L = λ × W`

Trong đó:

- L là số công việc trung bình trong hệ thống.
- λ là throughput hoặc arrival rate trung bình trong điều kiện ổn định.
- W là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống tiếp nhận trung bình 5 operation mỗi giây và mỗi operation mất trung bình 20 giây trong hệ thống, số operation đang tồn tại trung bình xấp xỉ 100. Đây là ước lượng cho trạng thái ổn định, không phải giới hạn an toàn hay cam kết capacity.

Nếu thời gian xử lý tăng từ 20 giây lên 60 giây trong khi arrival rate vẫn là 5 operation mỗi giây, số operation đang tồn tại trung bình có thể tăng lên khoảng 300. Khi pool hoặc queue có giới hạn nhỏ hơn, hệ thống phải bắt đầu từ chối, trì hoãn hoặc giảm tốc.

Little's Law giúp thấy rằng công việc chậm làm tăng concurrency ngay cả khi tốc độ request đến không đổi. Vì vậy, cần theo dõi cả arrival rate, completion rate, latency và số công việc đang chờ/chạy.

## 5. Đo latency bằng percentile

Giá trị trung bình thường che giấu trải nghiệm của nhóm request chậm. Nên đo phân phối latency và các percentile:

- **p50:** một nửa request nhanh hơn hoặc bằng giá trị này.
- **p90:** 90% request nhanh hơn hoặc bằng giá trị này.
- **p95:** 95% request nhanh hơn hoặc bằng giá trị này.
- **p99:** 99% request nhanh hơn hoặc bằng giá trị này.

Ví dụ, API catalog có p50 là 80 ms nhưng p99 là 4 giây. Phần lớn request nhanh, nhưng một nhóm nhỏ bị chậm nghiêm trọng. Với workflow provisioning, p95/p99 completion time giúp nhận diện operation bị kẹt do provider hoặc retry.

Cần phân biệt percentile của request, operation và từng bước. Percentile của tổng workflow không thể được suy ra bằng cách cộng percentile của từng bước. Nếu cần phân tích tail latency, hãy lưu span hoặc timing cho từng bước trong cùng operation.

## 6. Xác định baseline và capacity mục tiêu

Trước khi tăng tải, cần đo baseline ở tải thấp và ổn định. Baseline giúp biết overhead bình thường và phát hiện thay đổi sau này.

Nên ghi nhận:

- Throughput theo loại operation.
- p50, p95 và p99 latency.
- Error rate và timeout.
- CPU, memory, garbage collection và thread count.
- Database connections, query latency và lock wait.
- Queue depth, oldest message age và consumer lag.
- Worker active, idle, waiting và rejected.
- Provider latency, quota và throttling.
- Cache hit ratio và request volume.
- Operation completion time và số operation đang tồn tại.

Capacity mục tiêu cần dựa trên nhu cầu dự kiến, SLO, headroom và failure scenarios. Không nên đặt mục tiêu bằng đúng mức tải cao nhất vừa chạy được. Hệ thống cần dư năng lực để hấp thụ burst, deploy, node failure và provider slowdown.

Có thể định nghĩa operating envelope gồm tải bình thường, tải cao dự kiến, burst ngắn và mức tải mà tại đó hệ thống bắt đầu từ chối có kiểm soát.

## 7. Các loại kiểm thử tải

Mỗi loại test trả lời một câu hỏi khác nhau.

| Loại test | Mục đích | Ví dụ trong IDP |
|---|---|---|
| Load test | Xác minh SLO ở tải dự kiến | 30 operation provisioning/phút trong 30 phút |
| Stress test | Tìm điểm suy giảm và giới hạn | Tăng request tới khi API hoặc worker bão hòa |
| Spike test | Kiểm tra burst đột ngột | Nhiều team cùng tạo project đầu giờ |
| Soak test | Phát hiện rò rỉ và suy giảm dài hạn | Chạy workload hỗn hợp trong 8 giờ |
| Capacity test | Ước lượng throughput ổn định tối đa | Tăng concurrency theo từng nấc |
| Scalability test | Đo hiệu quả khi tăng tài nguyên | Tăng worker từ 4 lên 8 rồi 16 |
| Resilience/load test | Đo hành vi khi dependency chậm/lỗi | Provider tăng latency hoặc trả 429 |
| Recovery test | Kiểm tra phục hồi sau quá tải | Drain backlog sau khi provider trở lại |

Không nên gộp tất cả vào một bài test duy nhất. Mỗi test cần có hypothesis, profile, ngưỡng pass/fail và dữ liệu quan sát.

## 8. Tạo workload mix gần với sử dụng thực tế

IDP thường có workload đa dạng và có quan hệ dependency. Ví dụ, tạo project có thể kích hoạt repository creation, template rendering, CI bootstrap, catalog registration và secret provisioning. Một test chỉ gọi endpoint create project nhưng không thực hiện các bước downstream sẽ đánh giá thiếu tải.

Cần xác định tỷ lệ và chuỗi hành động thực tế:

| Hành trình | Tỷ lệ minh họa | Tác động chính |
|---|---:|---|
| Đọc catalog/search | 55% | API, cache, database |
| Xem operation status | 20% | API, operation store |
| Tạo project/repository | 10% | Template worker, SCM provider |
| Provision environment | 8% | Queue, cloud API, worker |
| Deploy service | 5% | Registry, cluster API |
| Secret/config operation | 2% | Identity, secret manager |

Các tỷ lệ chỉ là ví dụ. Cần dùng dữ liệu usage đã được tổng hợp và bảo vệ quyền riêng tư để xây dựng profile phù hợp. Nếu không có dữ liệu thực, ghi rõ giả định và chạy nhiều profile để kiểm tra độ nhạy.

Cũng cần mô phỏng các hành động đồng thời có liên quan: nhiều project cùng dùng một template, nhiều deployment cùng kéo image từ registry hoặc nhiều worker cùng gọi một provider quota chung.

## 9. Kiểm thử đồng thời tại từng tầng

Concurrency không chỉ nằm ở số HTTP request. IDP có nhiều giới hạn song song:

- API request concurrency.
- Database connection pool.
- Thread pool hoặc async task limit.
- Queue consumer concurrency.
- Worker process concurrency.
- Provider API concurrency/quota.
- Template renderer concurrency.
- Build runner slots.
- Per-tenant operation limit.
- Lock hoặc serialization theo resource.

Một tầng có thể tiếp nhận nhiều request hơn tầng sau xử lý được. Khi đó, backlog tích tụ tại queue hoặc pool. Cần đo từng tầng và xác định nơi giới hạn nên được áp dụng.

Ví dụ, API có thể nhận 500 request đồng thời nhưng chỉ có 20 worker provisioning. Nếu không có admission control, 480 request còn lại có thể nằm chờ, chiếm operation store và tạo trải nghiệm khó dự đoán.

Nên đặt giới hạn ở điểm gần tài nguyên khan hiếm nhất, đồng thời giữ giới hạn tổng thể để bảo vệ hệ thống. Các giới hạn cần có metrics và lý do từ chối rõ ràng.

## 10. Phân biệt concurrency limit, rate limit và quota

Ba cơ chế kiểm soát tải giải quyết các vấn đề khác nhau:

- **Concurrency limit:** giới hạn số công việc đang chạy cùng lúc.
- **Rate limit:** giới hạn số request hoặc operation được bắt đầu trong một đơn vị thời gian.
- **Quota:** giới hạn tổng mức sử dụng trong một cửa sổ hoặc phạm vi, ví dụ số environment hoặc build minutes theo team.

Ví dụ, một team có thể được phép bắt đầu 10 provisioning operation mỗi phút, nhưng chỉ chạy tối đa 3 operation cùng lúc và có quota 20 environment đang hoạt động. Mỗi cơ chế bảo vệ một loại tài nguyên khác nhau.

| Cơ chế | Giới hạn | Dùng khi |
|---|---|---|
| Concurrency | Công việc đồng thời | Tài nguyên bị giữ trong suốt thời gian xử lý |
| Rate limit | Tốc độ bắt đầu | Provider có API quota hoặc hệ thống cần chống burst |
| Quota | Tổng mức tiêu thụ | Kiểm soát chi phí và phân bổ tài nguyên |
| Queue capacity | Số công việc chờ | Tránh backlog tăng không giới hạn |
| Timeout | Thời gian giữ tài nguyên | Ngăn công việc chờ vô hạn |

Không nên dùng rate limit thay cho concurrency limit. Một request mỗi giây nhưng mỗi request giữ worker 10 phút vẫn có thể làm đầy worker pool.

## 11. Đánh giá tác động của công việc chậm

Công việc chậm có thể chiếm worker, thread, connection hoặc slot mà các công việc khác cần. Một số nguyên nhân thường gặp:

- Provider API có latency cao hoặc throttling.
- Build/test chạy lâu do dependency tải chậm.
- Template generator xử lý repository lớn.
- Image scan hoặc artifact upload tiêu tốn I/O.
- Database query chậm hoặc lock kéo dài.
- Worker chờ approval hoặc callback.
- Job bị retry nhiều lần.
- Network call không có timeout.
- Operation bị kẹt ở trạng thái không terminal.

Cần đo thời gian theo từng bước và phân loại theo operation type. Một workflow tổng thể kéo dài 15 phút có thể gồm 30 giây xử lý nội bộ, 12 phút chờ provider và 2 phút queue wait. Nếu chỉ đo tổng thời gian, khó biết cần tối ưu code, provider, concurrency hay queue.

### Head-of-line blocking

Head-of-line blocking xảy ra khi một công việc chậm ở đầu hàng đợi hoặc giữ một tài nguyên dùng chung khiến các công việc khác phải chờ dù chúng có thể xử lý nhanh.

Ví dụ, queue FIFO chứa một job build kéo dài 20 phút trước nhiều request đọc metadata cần worker. Nếu cùng worker pool xử lý cả hai loại, tác vụ nhanh có thể bị chặn bởi tác vụ chậm.

Có thể giảm bằng cách tách queue theo loại công việc, dùng worker pool riêng, đặt concurrency cap theo class hoặc dùng scheduler có fairness. Không nên chỉ tăng số worker nếu dependency downstream đã bão hòa.

## 12. Queueing, queue wait và backlog

Queue giúp hấp thụ burst nhưng không tạo thêm capacity. Nếu arrival rate lâu dài lớn hơn completion rate, backlog sẽ tăng.

Các chỉ số cần theo dõi:

- Queue depth: số message/job đang chờ.
- Oldest message age: tuổi của công việc chờ lâu nhất.
- Enqueue rate và dequeue rate.
- Consumer lag.
- Queue wait time percentile.
- Retry và dead-letter count.
- Số operation hết hạn hoặc bị hủy.
- Backlog drain rate khi tải giảm.

Queue depth đơn lẻ chưa đủ. Một queue có 1.000 job có thể bình thường nếu worker xử lý 2.000 job/phút; queue 100 job có thể nguy hiểm nếu mỗi job mất 10 phút và deadline chỉ 5 phút. Oldest message age và estimated drain time giúp đánh giá ảnh hưởng thực tế.

Nếu arrival rate là 12 job/phút và completion rate là 8 job/phút, backlog tăng khoảng 4 job/phút trong thời gian đó. Hệ thống cần admission control hoặc tăng capacity có kiểm soát trước khi queue vượt giới hạn.

## 13. Định lượng ảnh hưởng của công việc chậm tới worker pool

Giả sử có 20 worker slot. Mỗi job bình thường mất 10 giây. Nếu một dependency chậm khiến một nhóm job mất 120 giây, những job đó chiếm slot lâu hơn 12 lần.

Nếu cả 20 slot bị chiếm bởi job chậm, công việc nhanh không thể bắt đầu dù bản thân nó chỉ cần vài giây. Đây là lý do cần phân loại task và đo slot occupancy.

Nên ghi:

- Worker busy/idle.
- Thời gian giữ slot theo operation type.
- Thời gian chờ slot.
- Số job bị từ chối do pool đầy.
- Thời gian dependency call trong mỗi job.
- Số job bị timeout hoặc cancel.
- Số job retry và tổng số attempt.

Tách pool theo task class giúp cô lập chậm trễ, nhưng cần phân bổ đủ capacity cho mỗi lớp. Một pool dành riêng cho tác vụ ít dùng có thể bị lãng phí; có thể dùng shared pool với reserved concurrency hoặc weighted scheduler nếu isolation vẫn được bảo đảm.

## 14. Timeout, deadline và cancellation cho công việc dài

Mỗi công việc cần có timeout phù hợp với loại operation và một deadline tổng thể. Deadline giúp giới hạn thời gian toàn bộ chuỗi bước, thay vì mỗi dependency có thể chờ một khoảng riêng rồi kéo dài vô hạn.

Ví dụ, một workflow có deadline 10 phút. Nếu đã dùng 8 phút cho queue wait và provider calls, các bước còn lại phải nhận biết thời gian còn lại. Không nên bắt đầu một bước mới có khả năng mất 5 phút khi chỉ còn 2 phút và không có phương án tiếp tục sau deadline.

Cancellation cũng cần semantics rõ:

- Hủy request trước khi worker bắt đầu.
- Hủy job đang chạy nếu provider hỗ trợ.
- Đánh dấu cancel requested và chờ bước hiện tại kết thúc an toàn.
- Thực hiện compensation cho các bước đã tạo side effect.
- Không coi việc client ngắt kết nối là lệnh hủy operation.

Timeout không đồng nghĩa provider đã hủy thao tác. Nếu request create resource bị timeout, worker cần kiểm tra trạng thái trước khi retry để tránh tạo resource trùng.

## 15. Admission control và load shedding

Admission control quyết định có tiếp nhận thêm công việc hay không dựa trên capacity, queue, quota, priority và dependency health. Load shedding từ chối hoặc trì hoãn một phần tải để giữ hệ thống ổn định.

Các lựa chọn:

- Trả 429 khi caller vượt rate limit.
- Trả 503 khi capability tạm thời không nhận thêm operation.
- Nhận request và trả operation ID nếu queue còn capacity.
- Giới hạn queue theo tenant hoặc operation class.
- Từ chối job có deadline đã không thể đáp ứng.
- Ưu tiên thao tác security-critical hoặc phục hồi theo policy.
- Giảm concurrency khi provider throttling.
- Tạm dừng background sync hoặc tác vụ ít ưu tiên.

Response nên có reason code, retry guidance hoặc Retry-After khi có thể. Không nên nhận mọi request rồi để chúng chờ vô hạn; điều đó chuyển lỗi từ API sang queue và khiến người dùng không biết khi nào công việc hoàn tất.

## 16. Backpressure và phối hợp tốc độ producer-consumer

Backpressure giúp producer giảm tốc khi consumer hoặc downstream không theo kịp. Trong IDP, producer có thể là portal API, webhook, scheduled workflow hoặc một integration khác; consumer là worker hoặc provider adapter.

Cần kiểm tra:

- Queue có giới hạn không?
- Producer có nhận được tín hiệu khi queue đầy không?
- Consumer concurrency có điều chỉnh theo provider capacity không?
- Retry có làm tăng producer pressure không?
- Có per-tenant backlog limit không?
- Có dead-letter và replay policy không?
- Khi phục hồi, backlog được drain theo tốc độ nào?

Nếu producer không hỗ trợ backpressure, API có thể áp dụng admission control tại điểm tiếp nhận. Nếu consumer giảm tốc vì provider 429, worker scheduler cần giảm số request mới tới provider thay vì tiếp tục lấy job và giữ chúng trong trạng thái chờ.

## 17. Tách worker pool và queue theo loại công việc

Các task có đặc điểm khác nhau nên được phân nhóm. Ví dụ:

- Interactive/fast: tra cứu trạng thái, validation, catalog sync nhỏ.
- Provisioning: tạo network, compute, database.
- Build/test: CPU và disk intensive.
- Artifact scan: I/O và CPU intensive.
- Deployment: cluster API và rollout.
- Maintenance: cleanup, reconciliation, periodic sync.

Có thể dùng queue riêng hoặc worker pool riêng cho từng nhóm. Với tác vụ dùng chung pool, cần giới hạn concurrency theo class để job build không chiếm toàn bộ worker slot của provisioning.

Một cấu hình minh họa:

~~~yaml
workerPools:
  catalog:
    concurrency: 16
    queueLimit: 500
  provisioning:
    concurrency: 8
    queueLimit: 200
  build:
    concurrency: 4
    queueLimit: 40
  cleanup:
    concurrency: 2
    queueLimit: 100
~~~

Các con số chỉ minh họa. Cần benchmark theo CPU, memory, provider quota và thời gian giữ slot. Không nên tăng concurrency mà không đo downstream saturation.

## 18. Fairness và giới hạn noisy neighbor

Một team có thể tạo nhiều build hoặc environment cùng lúc, làm các team khác phải chờ. Đây là vấn đề noisy neighbor.

Có thể áp dụng:

- Per-tenant concurrency limit.
- Per-tenant rate limit và quota.
- Weighted fair queue.
- Reserved capacity cho thao tác quan trọng.
- Priority theo operation class và deadline.
- Burst allowance có giới hạn.
- Maximum queue age theo tenant.
- Throttling khi một team vượt mức đã cấp.

Fairness không có nghĩa mọi team luôn có cùng số slot. Có thể phân bổ theo nhu cầu, criticality hoặc tier dịch vụ, nhưng quy tắc cần minh bạch và có thể giải thích.

Cần theo dõi thời gian chờ theo tenant. Một hệ thống có throughput tổng cao vẫn có thể bất công nếu một team liên tục chiếm worker và team khác không bao giờ được schedule.

## 19. Thiết kế test cho dependency chậm

Để hiểu tác động của công việc chậm, cần chủ động mô phỏng dependency latency và lỗi:

- Thêm độ trễ cố định.
- Thêm độ trễ có phân phối, gồm tail latency cao.
- Trả 429 theo quota.
- Trả 503 theo tỷ lệ.
- Ngắt kết nối sau khi provider nhận request.
- Trả response chậm nhưng hợp lệ.
- Làm database query chậm hoặc tạo lock.
- Giảm worker capacity.
- Dừng queue consumer.
- Tạo backlog rồi phục hồi dependency.

Nên thử từng dependency riêng trước, sau đó thử một số kết hợp thực tế. Mỗi test cần ghi rõ giả định và phạm vi. Không nên dùng delay đồng đều duy nhất vì nó có thể không thể hiện tail latency và burst behavior.

### Slow work có side effect

Nếu provider đã nhận lệnh nhưng response chậm hoặc bị mất, test phải xác minh idempotency và reconciliation. Một bài test chỉ đo response time có thể bỏ qua việc tạo tài nguyên trùng hoặc trạng thái operation không nhất quán.

## 20. Kịch bản kiểm thử tải theo giai đoạn

Một bài test có thể triển khai theo các giai đoạn:

1. **Warm-up:** tạo kết nối, nạp cache và khởi tạo worker.
2. **Baseline:** chạy tải thấp để xác định latency và resource use bình thường.
3. **Ramp-up:** tăng arrival rate hoặc virtual users theo từng nấc.
4. **Steady state:** giữ tải mục tiêu đủ lâu để quan sát ổn định.
5. **Burst:** tăng tải đột ngột trong khoảng ngắn.
6. **Slow dependency:** thêm latency hoặc throttling vào một provider.
7. **Recovery:** khôi phục dependency và quan sát backlog drain.
8. **Ramp-down:** giảm tải từ từ và xác minh tài nguyên được giải phóng.
9. **Cool-down:** kiểm tra hệ thống trở về baseline.

Mỗi giai đoạn cần timestamp để đối chiếu metrics, traces, logs và operation records. Nếu thay đổi cấu hình giữa các lần chạy, cần ghi lại để so sánh công bằng.

## 21. Ví dụ kịch bản kiểm thử API với k6

k6 có thể tạo tải cho endpoint đọc hoặc tiếp nhận operation. Ví dụ sau dùng một workload mở ở mức arrival rate cố định cho API tạo operation. Endpoint và payload cần thay bằng môi trường test của tổ chức.

~~~javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    create_environment: {
      executor: "constant-arrival-rate",
      rate: 10,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 20,
      maxVUs: 100
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"]
  }
};

export default function () {
  const payload = JSON.stringify({
    serviceId: "load-test-service",
    environment: "test",
    profile: "small"
  });

  const response = http.post(
    "https://idp-test.example.internal/platform/v1/operations",
    payload,
    {
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer TEST_TOKEN"
      },
      timeout: "3s"
    }
  );

  check(response, {
    "request accepted": (r) => r.status === 202
  });
}
~~~

Threshold 500 ms ở ví dụ là mục tiêu minh họa cho admission API, không phải thời gian hoàn tất provisioning. Cần đo operation completion qua endpoint status hoặc telemetry riêng. Token phải là credential test có scope giới hạn; không đưa token production vào script hoặc repository.

Với open model, cần theo dõi dropped iterations hoặc VU exhaustion vì load generator có thể không tạo đủ arrival rate yêu cầu. Nếu generator bão hòa, kết quả không còn phản ánh capacity của IDP.

## 22. Kiểm thử queue và worker concurrency

API load test không đủ để xác định worker capacity. Cần tạo operation hợp lệ qua đường tiếp nhận hoặc fixture có kiểm soát, sau đó đo queue và worker.

Một test worker nên ghi:

- Arrival rate theo operation class.
- Worker concurrency cấu hình và thực tế.
- Queue wait time.
- Execution time theo từng step.
- Dependency latency.
- Retry và attempt count.
- Operation completion rate.
- Oldest message age.
- Số operation blocked, failed hoặc reconciliation required.

Có thể tăng concurrency từ 1, 2, 4, 8, 16 theo từng nấc. Ở mỗi nấc, giữ tải đủ lâu để đo throughput và latency. Điểm tối ưu thường nằm trước khi throughput ngừng tăng nhưng latency và error rate bắt đầu tăng nhanh.

Nếu throughput không tăng khi tăng worker, bottleneck có thể nằm ở provider quota, database, network hoặc lock. Tăng worker thêm có thể làm queue và dependency quá tải hơn.

## 23. Đánh giá database và connection pool

Database thường là điểm giới hạn của platform API và workflow engine. Cần kiểm tra:

- Connection acquisition latency.
- Active/idle connections.
- Pool waiters và timeout.
- Query latency theo loại truy vấn.
- Lock wait và deadlock.
- Transaction duration.
- CPU, I/O và replication lag.
- Số connection từ từng service/worker class.

Nếu pool có 50 connection nhưng 100 worker cùng cần database, một nửa có thể chờ. Nếu mỗi worker giữ connection trong lúc gọi provider chậm, pool bị giữ dù database query thực tế rất ngắn.

Nên tránh giữ transaction hoặc connection trong suốt một lời gọi mạng dài. Đọc/ghi trạng thái operation ở transaction ngắn, giải phóng connection trước khi gọi provider và cập nhật kết quả sau đó. Cần bảo đảm consistency bằng state transition và idempotency thay vì giữ transaction xuyên qua nhiều hệ thống.

## 24. Theo dõi tài nguyên và saturation

Saturation cho biết tài nguyên đã gần hoặc vượt khả năng đáp ứng. Một hệ thống có CPU trung bình thấp vẫn có thể quá tải do connection pool, thread pool, queue hoặc provider quota.

Theo dõi:

| Tài nguyên | Chỉ số |
|---|---|
| CPU | Utilization, throttling, run queue |
| Memory | Working set, heap, GC pause, OOM |
| Threads/tasks | Active, queued, blocked |
| Database | Active connections, pool wait, lock |
| HTTP client | Connection pool, pending acquire, timeout |
| Queue | Depth, oldest age, consumer lag |
| Worker | Busy slots, execution duration, rejection |
| Provider | Rate limit, quota, latency, error |
| Storage | IOPS, throughput, free space |
| Network | Throughput, retransmit, connection error |

Cần xem correlation giữa latency và saturation. Nếu p99 tăng cùng queue wait và worker pool full, tăng API instance có thể không giúp vì bottleneck ở worker. Nếu provider 429 tăng, cần giảm concurrency tới provider chứ không tăng worker.

## 25. Định nghĩa SLO và pass/fail criteria

Một bài test cần tiêu chí rõ trước khi chạy. Ví dụ:

- API admission latency p95 dưới một ngưỡng.
- Operation completion p95 trong thời gian mục tiêu theo class.
- Error rate dưới ngưỡng.
- Queue oldest age không vượt deadline.
- Worker pool không giữ trên ngưỡng saturation kéo dài.
- Không có tenant nào vượt quota.
- Catalog read vẫn đáp ứng SLO khi provisioning provider chậm.
- Operation không tạo resource trùng sau timeout/retry.
- Hệ thống drain backlog trong khoảng thời gian đã định sau khi provider phục hồi.

SLO cần tách theo capability và operation type. API read, provisioning, build và deployment có latency distribution khác nhau; không nên gộp vào một percentile chung.

Có thể dùng error budget để đánh giá tác động của tải và thay đổi. Nếu một capability thường xuyên vượt SLO ở tải dự kiến, cần cải thiện capacity hoặc giới hạn admission trước khi mở rộng adoption.

## 26. An toàn khi chạy load test

Load test có thể tạo tài nguyên, phát sinh chi phí, gửi thông báo hoặc tác động provider thật. Cần có môi trường và scope được kiểm soát.

Các nguyên tắc:

- Dùng tenant, account, project và cluster test riêng.
- Không dùng production secret hoặc dữ liệu cá nhân thật.
- Đặt quota và budget chi phí trước test.
- Gắn tag nhận diện tài nguyên test.
- Có cleanup workflow và xác minh sau test.
- Giới hạn network egress và provider API scope.
- Không vượt rate limit provider bên ngoài nếu chưa được cho phép.
- Có kill switch và người giám sát.
- Dừng test khi health hoặc blast radius vượt ngưỡng.
- Ghi rõ load generator và test data.
- Không chạy spike/chaos test production ngoài quy trình được phê duyệt.

Nếu cần kiểm tra giới hạn provider thật, nên phối hợp quota test hoặc sandbox chính thức. Không nên giả định provider sẽ tự bỏ qua chi phí hoặc giới hạn chỉ vì request xuất phát từ test.

## 27. Phân tích kết quả và tìm bottleneck

Sau mỗi test, cần so sánh throughput, latency, error và saturation theo từng giai đoạn. Một quy trình phân tích:

1. Xác nhận load generator đạt arrival rate mong muốn.
2. So sánh request accepted, completed và rejected.
3. Xem p50/p95/p99 theo endpoint và operation class.
4. Xác định queue wait và execution time.
5. Tìm dependency có latency/error cao nhất.
6. Đối chiếu worker, connection pool và resource saturation.
7. Kiểm tra retry, timeout và operation reconciliation.
8. So sánh giữa tenant để phát hiện noisy neighbor.
9. Xem hệ thống phục hồi sau khi giảm tải hoặc provider hồi phục.
10. Đề xuất thay đổi có thể kiểm chứng bằng lần chạy tiếp theo.

Không nên chỉ tăng timeout để làm giảm số lỗi. Điều đó có thể làm worker bị giữ lâu hơn và tăng concurrency. Cũng không nên chỉ tăng worker khi provider đã ở giới hạn quota. Cần sửa bottleneck ở đúng tầng.

## 28. Những sai lầm cần tránh

- **Chỉ đo request/giây:** bỏ qua latency, queue và operation completion.
- **Chỉ dùng closed workload:** hệ thống chậm làm arrival rate giảm và che giấu backlog.
- **Chỉ dùng average latency:** không thấy tail latency.
- **Chỉ load test API:** không đo worker, provider và queue.
- **Tăng concurrency không giới hạn:** có thể làm downstream quá tải.
- **Dùng rate limit thay concurrency limit:** công việc chậm vẫn chiếm slot lâu.
- **Queue không có giới hạn:** backlog có thể tăng vô hạn.
- **Không phân loại operation:** tác vụ dài chặn tác vụ nhanh.
- **Giữ database connection trong lúc gọi provider:** pool bị cạn không cần thiết.
- **Retry mọi timeout:** có thể tạo side effect trùng.
- **Không kiểm tra generator saturation:** kết quả đo sai do load generator không đủ sức.
- **Chạy test trên production tùy tiện:** có thể gây chi phí và outage.
- **Không đo recovery:** hệ thống có thể chịu tải nhưng không drain được backlog.
- **Không kiểm tra fairness:** throughput tổng tốt nhưng một tenant bị đói tài nguyên.

## 29. Tiêu chí của một quy trình load và concurrency testing đáng tin cậy

Một IDP có quy trình đánh giá tải tốt thường đáp ứng:

- Workload model mô tả arrival rate, concurrency, mix, burst và thời gian chạy.
- Throughput, request latency và operation completion được đo riêng.
- Percentile và tail latency được theo dõi theo capability.
- Baseline và operating envelope được xác định.
- Concurrency, rate limit, quota và queue capacity có mục tiêu rõ.
- Worker pool được phân loại theo loại công việc và dependency.
- Slow dependency, timeout, throttling và partial failure được mô phỏng.
- Queue wait, oldest age, backlog drain và reconciliation được đo.
- Database/HTTP pool và tài nguyên được theo dõi saturation.
- Admission control, backpressure, load shedding và fairness được kiểm thử.
- Operation có idempotency, deadline và cancellation semantics.
- Test có pass/fail criteria, scope và guardrail.
- Load generator được kiểm tra để bảo đảm tạo đủ tải.
- Recovery sau burst và provider outage được xác minh.
- Kết quả có thể tái lập và liên kết với cấu hình, version, metrics và traces.

Khi đánh giá tải cùng giới hạn đồng thời và công việc chậm, đội nền tảng có thể xác định mức concurrency an toàn cho từng capability, hiểu điểm nghẽn ở API, queue, worker hay provider và dự báo thời gian hoàn tất operation. IDP có thể tiếp nhận tải theo capacity thực, bảo vệ công việc nhanh khỏi tác vụ chậm, phân bổ tài nguyên công bằng và giữ trạng thái operation minh bạch khi hệ thống tiến gần giới hạn.

