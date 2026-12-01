# Thiết kế chỉ số từ góc nhìn người dùng và tài nguyên hệ thống

Một dashboard có thể cho thấy CPU, bộ nhớ và số lượng request đều nằm trong ngưỡng, trong khi người dùng vẫn không thể hoàn tất giao dịch. Ngược lại, CPU có thể tăng cao trong một đợt xử lý batch nhưng các hành trình quan trọng vẫn đáp ứng mục tiêu. Nếu chỉ đo tài nguyên, đội vận hành khó biết dịch vụ có đang tạo ra kết quả đúng cho người dùng hay không. Nếu chỉ đo kết quả người dùng, đội kỹ thuật có thể phát hiện sự cố muộn và không biết thành phần nào đang cạn năng lực.

Thiết kế chỉ số quan sát cần kết nối hai góc nhìn:

- **Góc nhìn người dùng và nghiệp vụ:** người dùng có hoàn thành hành trình, nhận kết quả chính xác, đúng thời gian và có thể sử dụng dịch vụ hay không?
- **Góc nhìn hệ thống và tài nguyên:** các thành phần có đủ năng lực xử lý tải, còn headroom, không bị bão hòa và có thể duy trì hoạt động hay không?

Một bộ chỉ số tốt liên kết được kết quả người dùng với các tín hiệu kỹ thuật có khả năng giải thích kết quả đó. Chỉ số cần có định nghĩa, đơn vị, nguồn đo, phạm vi, cách tổng hợp, ngưỡng đánh giá và owner. Trong module DevOps Reliability Operations, đây là nền tảng để xác định SLI/SLO, phát hiện suy giảm, điều tra bottleneck, lập capacity plan và cung cấp bằng chứng cho Operational Readiness Review (ORR).

## 1. Bắt đầu từ hành trình người dùng

Chỉ số nên bắt đầu bằng câu hỏi người dùng cần hoàn thành việc gì. Một endpoint có thể trả HTTP 200 nhưng quy trình nghiệp vụ vẫn thất bại ở bước sau. Ví dụ, API tạo đơn trả về mã thành công nhưng đơn không được lưu bền vững, thanh toán chưa được xác nhận hoặc hàng không được giữ. Đo riêng HTTP status sẽ không phản ánh đầy đủ chất lượng mà người dùng nhận được.

### Xác định hành trình quan trọng

Một hành trình người dùng thường đi qua nhiều bước và nhiều thành phần:

1. Người dùng mở chức năng hoặc gửi yêu cầu.
2. Hệ thống xác thực và kiểm tra quyền.
3. Ứng dụng kiểm tra dữ liệu đầu vào và trạng thái nghiệp vụ.
4. Dịch vụ đọc hoặc ghi dữ liệu.
5. Các phụ thuộc như payment provider, inventory hoặc message broker được gọi.
6. Hệ thống xác nhận kết quả hoặc trả trạng thái đang xử lý.
7. Người dùng nhìn thấy kết quả cuối cùng.

Cần xác định điểm bắt đầu và điểm kết thúc của hành trình. Với luồng bất đồng bộ, request được chấp nhận chưa chắc đồng nghĩa công việc đã hoàn tất. Có thể cần hai chỉ số: thời gian tiếp nhận và thời gian hoàn tất nghiệp vụ.

### Chọn kết quả người dùng thực sự quan tâm

Các kết quả thường cần đo:

- **Success:** hành động hợp lệ hoàn tất theo định nghĩa nghiệp vụ.
- **Latency:** thời gian người dùng chờ để nhận kết quả hoặc trạng thái có thể sử dụng.
- **Availability:** khả năng hoàn thành hành động trong khoảng thời gian xác định.
- **Correctness:** kết quả đúng, không mất, không trùng và giữ invariant.
- **Freshness:** dữ liệu đủ mới cho quyết định đang thực hiện.
- **Continuity:** hành trình thiết yếu vẫn hoạt động khi một thành phần suy giảm.
- **Coverage:** tỷ lệ người dùng hoặc tenant thực sự có thể sử dụng chức năng cần thiết.

Không phải dịch vụ nào cũng cần mọi chỉ số. Hãy ưu tiên các hành trình quan trọng theo criticality và tác động kinh doanh.

### Bản đồ hành trình và điểm đo

| Hành trình | Kết quả cần bảo vệ | Điểm đo người dùng | Chỉ số kỹ thuật liên quan |
|---|---|---|---|
| Đăng nhập | Người dùng hợp lệ truy cập được | Tỷ lệ đăng nhập thành công, thời gian hoàn tất | Identity dependency latency, token validation errors, connection saturation |
| Tìm kiếm | Kết quả phù hợp được trả về | Tỷ lệ tìm kiếm thành công, p95 latency, freshness | Query latency, cache hit, search shard saturation |
| Tạo đơn | Đơn được ghi nhận đúng | Business success rate, completion latency | Database commit latency, lock wait, pool usage |
| Thanh toán | Giao dịch có trạng thái xác định và đúng | Tỷ lệ thanh toán hoàn tất, tỷ lệ trạng thái unknown | Provider latency, timeout, retry, queue age |
| Tải báo cáo | Báo cáo sẵn sàng và dữ liệu đúng | Completion time, freshness, failure rate | Worker utilization, storage I/O, queue backlog |
| Đồng bộ dữ liệu | Thay đổi đến consumer trong giới hạn | Propagation lag, stale-read rate | Replication lag, consumer lag, retry count |

Một chỉ số kỹ thuật cần được gắn với hành trình hoặc mục tiêu vận hành cụ thể. Nếu không biết chỉ số bảo vệ điều gì, đội có thể tối ưu metric mà không cải thiện trải nghiệm người dùng.

## 2. Phân biệt metric, SLI, SLO và KPI

Các thuật ngữ này có liên quan nhưng có vai trò khác nhau.

- **Metric** là phép đo có tên, giá trị, thời điểm và các thuộc tính đi kèm. Ví dụ: số request hoàn tất mỗi giây, CPU utilization hoặc p95 latency.
- **SLI (Service Level Indicator)** là chỉ báo đo chất lượng của một khía cạnh dịch vụ từ góc nhìn đã xác định. SLI thường được tính từ một hoặc nhiều metric.
- **SLO (Service Level Objective)** là mục tiêu nội bộ cho SLI trong một cửa sổ thời gian.
- **SLA (Service Level Agreement)** là cam kết dịch vụ với khách hàng hoặc bên liên quan, có thể kèm điều khoản và hậu quả khi không đạt.
- **KPI (Key Performance Indicator)** là chỉ số theo dõi kết quả hoặc mục tiêu kinh doanh. KPI có thể liên quan đến reliability nhưng không tự động là SLI.

Ví dụ, tổng số đơn hàng mỗi ngày là KPI hoặc business metric. Tỷ lệ đơn hợp lệ được tạo thành công trong thời gian quy định có thể là SLI. Mục tiêu 99,9% trong cửa sổ 30 ngày là SLO. Cam kết được ghi trong hợp đồng với điều khoản cụ thể có thể là SLA.

### Metric trở thành SLI khi có ngữ nghĩa rõ

Một metric chỉ trở thành SLI hữu ích khi xác định:

- Hành động hoặc đối tượng được đo.
- Điều kiện nào được tính vào mẫu số.
- Điều kiện nào được tính là thành công.
- Nguồn dữ liệu và ranh giới đo.
- Cửa sổ thời gian.
- Cách xử lý request bị hủy, timeout, retry hoặc không đủ dữ liệu.
- Phạm vi dịch vụ, region, tenant hoặc nhóm người dùng.
- Owner và mục tiêu liên quan.

Không nên dùng một metric CPU hoặc memory làm SLI trực tiếp cho trải nghiệm người dùng. Chúng là tín hiệu sức khỏe tài nguyên, giúp giải thích hoặc dự báo rủi ro.

## 3. Thiết kế SLI theo tỷ lệ kết quả và phân bố thời gian

Nhiều SLI được xây dựng dưới dạng tỷ lệ giữa số thao tác tốt và tổng số thao tác hợp lệ. Cách định nghĩa mẫu số rất quan trọng.

### Availability hoặc success rate

Một SLI phổ biến:

\[
SLI_{\text{success}} =
\frac{\text{Successful eligible events}}
{\text{Total eligible events}} \times 100\%
\]

Cần định nghĩa eligible event. Ví dụ, request sai cú pháp có thể bị loại khỏi success SLI của backend nhưng vẫn được theo dõi riêng như validation failure. Request timeout do server hoặc dependency thường phải được tính là không thành công. Request bị client hủy có thể cần phân loại riêng tùy mục tiêu.

Với một hành trình nhiều bước, success cần phản ánh kết quả cuối cùng. Nếu tạo đơn thành công nhưng ghi nhận thanh toán sai, hành trình thanh toán không được tính là thành công chỉ vì endpoint đầu tiên trả 2xx.

### Latency SLI

Latency có thể đo theo thời gian hoàn tất của một thao tác. Cần xác định:

- Bắt đầu tại client, gateway hay server?
- Kết thúc khi response được gửi, dữ liệu được commit hay nghiệp vụ hoàn tất?
- Có tính thời gian chờ queue hoặc dependency không?
- Request retry được đo như một lần hay một hành trình?
- Thời gian timeout được ghi nhận thế nào?

Với người dùng, end-to-end latency thường có ý nghĩa hơn thời gian xử lý nội bộ của một service. Tuy nhiên, cần đo thêm latency ở từng hop để điều tra.

### Percentile và tail latency

Latency thường có phân bố lệch. Average có thể che giấu một nhóm request rất chậm. Các percentile thường dùng:

- p50: mức trung vị.
- p90: 90% thao tác hoàn tất không chậm hơn giá trị này.
- p95: 95% thao tác nằm dưới ngưỡng.
- p99: tail latency của 1% thao tác chậm nhất.

Nếu p95 là 300 ms, điều đó không có nghĩa mọi request đều hoàn tất trong 300 ms. Cần chọn percentile theo hành trình và mức độ quan trọng. Với lượng request thấp, percentile có thể dao động mạnh; cần cửa sổ đủ lớn hoặc kết hợp kiểm tra synthetic.

### Correctness SLI

Một hành trình có thể nhanh và trả thành công về mặt giao thức nhưng vẫn tạo dữ liệu sai. Có thể cần đo:

- Tỷ lệ giao dịch có trạng thái cuối hợp lệ.
- Tỷ lệ event được xử lý đúng một lần về mặt tác dụng nghiệp vụ.
- Tỷ lệ bản ghi được đối soát khớp.
- Tỷ lệ cập nhật đến consumer trong freshness budget.
- Tỷ lệ request không vi phạm invariant.

Correctness metric thường đến từ business event, ledger, reconciliation hoặc validation pipeline. Không nên chỉ suy ra tính đúng đắn từ HTTP status.

## 4. Dùng Golden Signals để quan sát dịch vụ

Golden Signals là bốn nhóm tín hiệu thường dùng để đánh giá sức khỏe của một service:

1. **Latency:** thời gian xử lý request.
2. **Traffic:** lượng công việc đi vào hệ thống.
3. **Errors:** số lượng hoặc tỷ lệ thao tác thất bại.
4. **Saturation:** mức độ tài nguyên hoặc hàng đợi tiến gần giới hạn.

Bốn tín hiệu tạo khung cơ bản để phát hiện suy giảm. Chúng cần được bổ sung bằng business outcome và metric theo đặc thù dịch vụ.

### Latency

Đo latency ở các percentile và theo loại hành trình. Tách latency thành các thành phần khi cần:

- Queue wait.
- Application processing.
- Database query/commit.
- External dependency.
- Serialization và network.
- Client-perceived end-to-end time.

Nếu chỉ đo trung bình toàn service, một endpoint chậm có thể bị che bởi nhiều endpoint nhanh. Nhưng nếu tạo metric riêng cho mọi URL động hoặc mọi request ID, cardinality sẽ tăng quá cao. Nên dùng route template và nhóm thao tác ổn định.

### Traffic

Traffic thể hiện lượng công việc mà hệ thống nhận. Có thể đo:

- Request/s hoặc operations/s.
- Số giao dịch nghiệp vụ.
- Bytes in/out.
- Số message được publish/consume.
- Batch size và job arrival rate.
- Số active sessions hoặc concurrent users khi định nghĩa rõ.

Traffic giúp phân biệt hệ thống đang chậm vì tải tăng hay vì hiệu năng giảm ở cùng mức tải. Cần đo cả offered traffic và completed traffic để phát hiện request bị từ chối hoặc không được xử lý.

### Errors

Errors có thể là:

- HTTP 5xx.
- Timeout.
- Dependency failure.
- Validation hoặc business rejection.
- Retry exhaustion.
- Queue dead-letter.
- Transaction rollback.
- Kết quả nghiệp vụ không hợp lệ.

Nên phân loại lỗi theo nguyên nhân và tác động. Một HTTP 4xx do người dùng nhập sai không nhất thiết là lỗi reliability của backend, nhưng có thể là tín hiệu chất lượng sản phẩm. Một HTTP 200 với business outcome thất bại vẫn cần được tính theo định nghĩa hành trình.

### Saturation

Saturation thể hiện hệ thống gần chạm giới hạn. Có thể quan sát:

- CPU utilization và CPU throttling.
- Memory pressure, working set, heap và garbage collection.
- Disk I/O latency, queue depth và free space.
- Network throughput, drops và retransmits.
- Database connections, lock waits và query queues.
- Thread pool, worker pool và in-flight requests.
- Queue depth, oldest message age và consumer lag.
- Rate limit, quota và số request bị admission control từ chối.

Saturation thường tăng trước khi service ngừng hoạt động hoàn toàn. Cần xem xu hướng và thời gian còn lại trước khi chạm giới hạn, không chỉ giá trị tức thời.

## 5. Dùng RED cho request và USE cho tài nguyên

Golden Signals có thể được cụ thể hóa bằng hai khung quan sát thường dùng.

### RED: Rate, Errors, Duration

RED phù hợp với service hoặc endpoint xử lý request:

- **Rate:** tốc độ request hoặc operation.
- **Errors:** số lượng hoặc tỷ lệ lỗi.
- **Duration:** phân bố thời gian xử lý.

Ví dụ cho Order API:

| RED signal | Metric gợi ý | Cách đọc |
|---|---|---|
| Rate | orders_api_requests_total | Traffic đang tăng, giảm hay ổn định |
| Errors | orders_api_failures_total / request count | Tỷ lệ thao tác thất bại |
| Duration | orders_api_request_duration_seconds | p50/p95/p99 của thời gian xử lý |

Cần tách route hoặc operation bằng label có cardinality kiểm soát. Với request bất đồng bộ, duration có thể gồm thời gian chờ hoàn tất nghiệp vụ, không chỉ thời gian API nhận message.

### USE: Utilization, Saturation, Errors

USE phù hợp với tài nguyên hoặc thành phần hạ tầng:

- **Utilization:** phần tài nguyên đang được sử dụng trong khoảng thời gian.
- **Saturation:** lượng công việc chờ hoặc nhu cầu vượt khả năng phục vụ ngay.
- **Errors:** lỗi liên quan đến tài nguyên.

Ví dụ:

| Tài nguyên | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | CPU usage | Run queue, throttling | CPU throttled periods |
| Memory | Working set / available memory | Swap, reclaim pressure | OOM kills, allocation failures |
| Disk | IOPS, throughput, used space | I/O queue depth, latency | Read/write errors |
| Network | Bandwidth usage | Interface queue, congestion | Drops, retransmits |
| Database pool | Active / max connections | Waiting clients | Connection timeout |
| Worker pool | Busy workers / total | Pending tasks | Rejected or failed tasks |

Utilization cao không phải lúc nào cũng là vấn đề; hệ thống có thể được thiết kế để sử dụng tài nguyên hiệu quả. Saturation, latency và error giúp đánh giá liệu mức sử dụng đó đã ảnh hưởng đến khả năng phục vụ hay chưa.

### Kết hợp RED và USE

RED trả lời service đang phục vụ request như thế nào. USE trả lời tài nguyên nào đang giới hạn service. Kết hợp hai khung giúp chuyển từ phát hiện triệu chứng sang điều tra nguyên nhân.

Ví dụ, p99 latency của API tăng trong khi rate ổn định. RED cho thấy duration xấu đi nhưng errors chưa tăng. USE cho thấy database connection wait tăng và connection pool gần đầy. Đây là manh mối cho thấy request đang chờ connection, dù CPU ứng dụng chưa cao.

## 6. Đo tài nguyên hệ thống theo đúng ngữ nghĩa

Metric tài nguyên cần có đơn vị và cách diễn giải chính xác. Một con số không có context dễ dẫn đến kết luận sai.

### CPU

Các metric có thể gồm:

- CPU usage theo core hoặc tỷ lệ.
- CPU throttling trong container.
- Run queue hoặc runnable threads.
- CPU time theo process hoặc cgroup.
- System/user/steal time tùy môi trường.

CPU utilization 90% có thể bình thường với một worker batch được thiết kế chạy gần hết core. Nhưng nếu CPU throttling cao, request latency tăng và queue tích tụ, hệ thống có thể thiếu CPU allocation. Cần phân biệt host utilization với container quota và workload share.

### Memory

Nên đo:

- Working set hoặc resident memory.
- Heap used/committed và allocation rate.
- Garbage collection pause và frequency.
- Cache memory.
- Available memory và memory pressure.
- Swap, page faults và OOM kills.

Không nên chỉ dùng heap used để kết luận ứng dụng sắp hết RAM. Runtime có thể giữ heap đã cấp phát để tái sử dụng; container memory limit, native memory và page cache cũng ảnh hưởng đến tổng sử dụng.

### Storage và filesystem

Các tín hiệu quan trọng:

- Used bytes và free bytes.
- Inode usage.
- Read/write IOPS và throughput.
- I/O latency.
- Queue depth.
- Filesystem errors.
- Database data/log volume growth.

Free disk thấp có thể làm database không ghi được transaction log hoặc ứng dụng không tạo được file tạm. Một hệ thống có dung lượng lớn nhưng inode cạn vẫn có thể thất bại khi tạo file.

### Network

Theo dõi:

- Bytes/s và packets/s.
- Connection count và connection churn.
- Retransmission, packet drops và errors.
- Socket state và backlog.
- DNS lookup latency.
- TLS handshake latency.
- Egress throughput và quota.

Network utilization thấp không loại trừ vấn đề kết nối. Một dịch vụ có thể gặp DNS timeout, connection exhaustion hoặc packet loss ở một đường cụ thể trong khi tổng bandwidth vẫn còn nhiều.

### Database và connection pool

Các metric cần cân nhắc:

- Active, idle và max connections.
- Connection acquisition wait và timeout.
- Query latency theo nhóm query.
- Lock wait, deadlock và transaction duration.
- Buffer/cache hit ratio.
- Replication lag.
- WAL/binlog generation.
- Storage IOPS và free space.

Connection pool có thể đầy dù database CPU thấp. Điều này thường xảy ra khi transaction giữ connection lâu, query chậm hoặc downstream call được thực hiện trong lúc giữ transaction.

### Queue và worker

Với hệ thống bất đồng bộ, số message trong queue chưa đủ để mô tả khả năng phục vụ. Cần đo:

- Queue depth.
- Oldest message age.
- Arrival rate và processing rate.
- Consumer lag.
- Active/idle workers.
- Retry và dead-letter count.
- Thời gian xử lý mỗi message.
- Tỷ lệ hoàn tất trước deadline nghiệp vụ.

Queue depth có thể giảm nhưng oldest message age vẫn cao nếu các message cũ bị kẹt. Ngược lại, queue lớn trong thời gian ngắn có thể chấp nhận được nếu consumer xử lý nhanh và deadline chưa bị đe dọa.

## 7. Liên kết chỉ số người dùng với tài nguyên

Mục tiêu không phải tạo hai dashboard tách biệt mà là liên kết chúng để giải thích mối quan hệ giữa triệu chứng và nguyên nhân.

### Chuỗi tương quan

Một luồng phân tích thường đi theo:

1. Người dùng gặp latency cao hoặc hành trình thất bại.
2. Service metric cho thấy endpoint hoặc operation cụ thể bị ảnh hưởng.
3. Trace cho thấy thời gian tập trung ở database, queue hoặc dependency.
4. Resource metric xác nhận connection pool, CPU, I/O hoặc queue đang bão hòa.
5. Log và event cung cấp chi tiết lỗi hoặc thay đổi cấu hình.
6. Đội vận hành đối chiếu với deploy, traffic spike hoặc sự cố phụ thuộc.

### Không suy luận nhân quả chỉ từ tương quan

CPU tăng cùng lúc với latency tăng chưa chứng minh CPU là nguyên nhân. Có thể một dependency chậm khiến request giữ thread lâu, hoặc retry làm CPU tăng sau khi latency đã xấu đi. Cần trace, event timeline, resource wait và thử nghiệm để xác định quan hệ.

Metric hữu ích cho phát hiện và thu hẹp phạm vi. Log và trace giúp điều tra chi tiết. Event thay đổi deployment/configuration giúp nối sự cố với thay đổi gần thời điểm xảy ra.

### Correlation dimensions

Các chiều liên kết hữu ích có thể gồm:

- service và operation.
- environment và region.
- deployment version.
- dependency name.
- outcome/error category.
- workload class hoặc tenant tier.
- trace ID trong log/trace, không dùng làm metric label.
- release/change reference.

Cần dùng cùng quy ước tên và thời gian để dashboard, alert và trace có thể đối chiếu. Không đưa mọi định danh vào metric label vì cardinality sẽ tăng nhanh.

## 8. Thiết kế metric name, type và label

Metric cần có semantics ổn định để các đội hiểu và truy vấn đúng.

### Metric types

| Loại | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| Counter | Giá trị chỉ tăng, có thể reset khi process restart | Tổng request, lỗi, message xử lý |
| Gauge | Giá trị có thể tăng hoặc giảm | Active connections, queue depth, memory |
| Histogram | Phân phối các quan sát theo bucket | Request duration, payload size |
| Summary | Tóm tắt phân vị hoặc thống kê tại nơi đo tùy implementation | Latency quantiles trong một process |
| Derived / recording metric | Giá trị tính từ metric khác | Error ratio, saturation ratio, SLI |

Counter thường cần dùng rate hoặc increase trong một cửa sổ thay vì đọc giá trị tuyệt đối. Gauge cần diễn giải theo thời điểm hoặc xu hướng. Histogram hỗ trợ tổng hợp phân phối qua nhiều instance nếu bucket được thiết kế nhất quán.

### Quy ước tên

Tên metric nên:

- Mô tả đại lượng được đo.
- Có đơn vị rõ ràng, thường thể hiện trong suffix.
- Dùng nhất quán giữa các service.
- Không nhúng giá trị động vào tên.
- Phân biệt tổng số, tỷ lệ và thời lượng.

Ví dụ:

~~~text
http_server_requests_total
http_server_request_duration_seconds
process_cpu_seconds_total
process_resident_memory_bytes
db_pool_connections_active
db_pool_connections_waiting
queue_messages_ready
queue_oldest_message_age_seconds
business_orders_completed_total
business_payment_failures_total
~~~

Tên cụ thể cần tuân theo convention của hệ thống metrics đang sử dụng.

### Chọn label có cardinality kiểm soát

Label giúp phân tách metric theo chiều có ý nghĩa, nhưng mỗi tổ hợp label tạo thêm time series. Cardinality tăng theo tích số lượng giá trị của từng label.

Ví dụ, metric có 5 region, 20 service, 10 operation và 4 outcome có tối đa 4.000 tổ hợp trước khi tính các label khác. Nếu thêm user ID hoặc request ID với hàng triệu giá trị, số series có thể tăng rất nhanh.

Nên dùng các label ổn định như:

- service.
- environment.
- region.
- operation hoặc route template.
- status class.
- dependency.
- workload type.

Tránh label có giá trị không giới hạn như:

- user ID.
- request ID.
- session ID.
- raw URL hoặc query string.
- email hoặc số điện thoại.
- exception message.
- SQL statement đầy đủ.
- timestamp hoặc giá trị ngẫu nhiên.

Các định danh chi tiết phù hợp hơn với log hoặc trace có access control và retention phù hợp.

### Không gộp các đại lượng khác ngữ nghĩa

Không nên dùng cùng metric cho số request nhận vào và số request hoàn tất. Cũng không nên trộn lỗi do client, lỗi nghiệp vụ và lỗi hạ tầng nếu cần quyết định khác nhau. Có thể có metric tổng hợp, nhưng cần giữ metric thành phần để giải thích.

## 9. Chọn cách tổng hợp và percentile đúng

Aggregation có thể làm mất thông tin nếu dùng sai. Một average toàn hệ thống có thể che giấu một region hoặc tenant đang gặp vấn đề.

### Tổng hợp counter

Counter thường được tính rate trong một cửa sổ thời gian:

\[
\text{Request rate} =
\frac{\Delta \text{request counter}}{\Delta t}
\]

Cần xử lý reset counter khi process restart. Dùng rate/increase theo đúng semantics của hệ thống metrics thay vì trừ hai điểm tùy ý nếu có restart hoặc scrape gap.

### Histogram và latency percentile

Histogram lưu số quan sát trong các bucket. Khi bucket được định nghĩa thống nhất, dữ liệu có thể được tổng hợp qua nhiều instance rồi tính percentile gần đúng.

Summary thường tính quantile tại process hoặc instance; không thể cộng các quantile độc lập để tạo percentile toàn hệ thống. Không lấy trung bình p95 của các instance để kết luận p95 tổng thể.

Khi cần percentile toàn service, nên dùng histogram hoặc phương pháp tổng hợp phân phối có hỗ trợ merge.

### Chọn bucket

Bucket cần tập trung quanh ngưỡng SLO và phân bố latency thực tế. Nếu SLO là 300 ms nhưng bucket chỉ có 100 ms và 1 giây, độ chính xác tại ngưỡng có thể không đủ. Bucket quá dày làm tăng storage và query cost; cần cân bằng độ phân giải với cardinality.

### Phân tách theo nhóm có ý nghĩa

Có thể tổng hợp theo:

- Service tổng thể.
- Operation quan trọng.
- Region hoặc zone.
- Dependency.
- Workload class.
- Tenant tier.

Chỉ phân tách khi có câu hỏi vận hành cụ thể. Không tạo dashboard cho mọi chiều có thể tưởng tượng nếu không có người dùng hoặc hành động tương ứng.

## 10. Thiết kế dashboard từ tổng quan đến điều tra

Dashboard cần giúp người xem trả lời nhanh: người dùng có bị ảnh hưởng không, chức năng nào bị ảnh hưởng, từ khi nào, mức độ ra sao và tài nguyên nào đang giới hạn hệ thống.

### Dashboard cấp dịch vụ

Nên ưu tiên:

- SLI/SLO của hành trình quan trọng.
- Request rate và business throughput.
- Error ratio và business failure rate.
- p50/p95/p99 latency.
- Saturation và headroom.
- Dependency health.
- Queue age hoặc replication lag nếu có.
- Deployment/change timeline.
- Error budget consumption.

### Dashboard cấp tài nguyên

Có thể gồm:

- CPU, throttling và run queue.
- Memory, GC, OOM và pressure.
- Disk, inode, IOPS và I/O latency.
- Network throughput, drops và retransmits.
- Connection pool, lock wait và database latency.
- Worker utilization, queue depth và oldest age.
- Autoscaling, quota và replica count.

### Dashboard điều tra

Dashboard điều tra có thể drill down từ service sang:

- Operation/route.
- Region/zone.
- Dependency.
- Instance hoặc pod.
- Deployment version.
- Trace exemplar hoặc correlation ID.
- Log error category.

Không nên đặt mọi metric lên một màn hình. Dashboard quá nhiều panel làm chậm việc nhận biết triệu chứng. Hãy tổ chức theo câu hỏi và vai trò của người xem.

### Ví dụ cấu trúc dashboard

~~~mermaid
flowchart TD
    A["Service overview"] --> B["User journey SLI / SLO"]
    A --> C["RED: rate, errors, duration"]
    A --> D["Dependency health"]
    A --> E["USE: resource utilization, saturation, errors"]
    B --> F["Drill down by operation / region"]
    C --> F
    D --> G["Dependency trace and logs"]
    E --> H["Instance, pool, queue and host metrics"]
    F --> I["Correlate with deploy and change events"]
    G --> I
    H --> I
~~~

## 11. Từ metric đến alert có hành động

Không phải mọi metric đều cần alert. Dashboard phục vụ khám phá và xu hướng; alert cần chỉ ra tình trạng đòi hỏi hành động trong một khoảng thời gian phù hợp.

### Alert theo triệu chứng người dùng

Ưu tiên cảnh báo khi:

- SLI success hoặc availability giảm dưới ngưỡng.
- p95/p99 vượt SLO trong cửa sổ đủ dài.
- Hành trình nghiệp vụ không hoàn tất.
- Freshness hoặc queue age vượt deadline.
- Error budget burn rate tăng nhanh.

Alert theo triệu chứng phản ánh tác động thực tế và giúp ưu tiên xử lý.

### Alert theo tài nguyên

Alert tài nguyên giúp phát hiện nguy cơ trước khi người dùng bị ảnh hưởng:

- Disk free sắp cạn theo tốc độ tăng.
- Connection pool waiting tăng liên tục.
- Queue oldest age tăng.
- CPU throttling hoặc memory pressure kéo dài.
- Database lock wait và replication lag tăng.
- Autoscaling chạm max replica hoặc quota.

Không nên alert chỉ vì CPU vượt một ngưỡng tức thời nếu không có bằng chứng nó cần hành động. Có thể dùng duration, trend, saturation hoặc kết hợp với user-facing signal.

### Alert phải có owner và hành động

Mỗi alert nên nêu:

- Điều kiện kích hoạt và cửa sổ đánh giá.
- Mức độ nghiêm trọng.
- Dịch vụ hoặc hành trình bị ảnh hưởng.
- Người hoặc đội nhận.
- Dashboard và runbook liên quan.
- Hành động ban đầu và điều kiện escalation.
- Cách xác nhận alert đã hết.
- Cách tránh lặp hoặc nhiễu.

Một cảnh báo không có hành động rõ ràng làm tăng tải cho on-call mà không cải thiện reliability.

### Multi-window burn rate

Với SLO dựa trên error budget, có thể cảnh báo theo tốc độ tiêu thụ ngân sách lỗi trong nhiều cửa sổ. Cửa sổ ngắn phát hiện sự cố nghiêm trọng; cửa sổ dài giúp xác nhận xu hướng và giảm false positive. Ngưỡng cụ thể cần phù hợp với SLO, traffic volume và chính sách trực.

## 12. Tránh metric gây hiểu nhầm

Một bộ metric có thể trông đầy đủ nhưng vẫn dẫn đến quyết định sai nếu định nghĩa hoặc nguồn đo không đúng.

### Average che giấu tail

Average latency có thể thấp trong khi một nhóm request rất chậm. Cần percentile hoặc histogram, đặc biệt cho hành trình quan trọng.

### CPU thấp không có nghĩa còn capacity

Request có thể chờ connection, lock, queue, I/O hoặc dependency. Cần quan sát wait time và saturation ở các tài nguyên liên quan.

### Request thành công không đồng nghĩa nghiệp vụ thành công

HTTP 200 có thể chỉ xác nhận request đã được nhận. Cần đo business outcome và trạng thái cuối.

### Queue depth thấp không đảm bảo queue khỏe

Queue có thể chứa một message bị kẹt lâu. Cần oldest message age và processing rate.

### Cache hit ratio cao không chứng minh dữ liệu đúng

Cache có thể trả dữ liệu stale hoặc cache sai key. Cần freshness và correctness signal.

### Metric thiếu dữ liệu không phải là zero

Collector lỗi hoặc scrape gap có thể khiến dashboard hiển thị null hoặc không có điểm. Không được diễn giải thiếu telemetry là không có lỗi. Cần theo dõi telemetry pipeline health.

### Aggregation che giấu nhóm bị ảnh hưởng

Một region lớn khỏe có thể che giấu region nhỏ đang lỗi. Cần phân tách theo chiều vận hành có ý nghĩa và đặt ngưỡng phù hợp cho từng nhóm.

## 13. Quy trình thiết kế bộ chỉ số

Có thể triển khai theo các bước:

1. **Chọn hành trình quan trọng.** Xác định người dùng, kết quả và mức criticality.
2. **Định nghĩa outcome.** Mô tả thành công, thất bại, latency, correctness và freshness.
3. **Chọn SLI.** Chọn tỷ lệ hoặc phân bố có thể đo, cùng mẫu số và nguồn dữ liệu.
4. **Lập bản đồ service path.** Xác định các thành phần và dependency tham gia hành trình.
5. **Chọn Golden Signals/RED.** Đo latency, traffic, errors và saturation ở service boundary.
6. **Chọn USE.** Đo utilization, saturation và errors cho tài nguyên quan trọng.
7. **Định nghĩa metric semantics.** Tên, type, unit, labels, cardinality và aggregation.
8. **Liên kết telemetry.** Kết nối metric với trace, log và change event bằng dimensions phù hợp.
9. **Thiết kế dashboard.** Tổ chức tổng quan, service, resource và drill-down.
10. **Đặt alert.** Chọn triệu chứng, ngưỡng, cửa sổ, owner và runbook.
11. **Kiểm chứng.** Tạo tải, mô phỏng lỗi và xác nhận metric phản ánh đúng hành vi.
12. **Ghi vào ORR.** Lưu SLI/SLO, dashboard, alert, owner, giới hạn và bằng chứng.

~~~mermaid
flowchart TD
    A["User journey and business outcome"] --> B["Define success, latency, correctness, freshness"]
    B --> C["Choose SLI and measurement boundary"]
    C --> D["Map service path and dependencies"]
    D --> E["Instrument RED / Golden Signals"]
    D --> F["Instrument USE for critical resources"]
    E --> G["Metric schema, labels and aggregation"]
    F --> G
    G --> H["Correlate metrics, logs, traces and change events"]
    H --> I["Build dashboards and actionable alerts"]
    I --> J["Load / failure validation"]
    J --> K["Evidence and ownership in ORR"]
~~~

## 14. Ví dụ: thiết kế chỉ số cho hành trình thanh toán

Một nền tảng thương mại điện tử có hành trình thanh toán gồm: tạo yêu cầu, xác minh đơn, gọi payment provider, ghi trạng thái giao dịch và thông báo kết quả.

### Chỉ số từ góc nhìn người dùng

| Chỉ số | Định nghĩa minh họa | Mục đích |
|---|---|---|
| Payment completion rate | Giao dịch hợp lệ có trạng thái hoàn tất / tổng giao dịch hợp lệ đủ điều kiện | Đo khả năng hoàn tất thanh toán |
| Payment completion latency | Thời gian từ lúc người dùng xác nhận đến khi có kết quả cuối hoặc trạng thái rõ ràng | Đo thời gian chờ |
| Unknown payment state rate | Giao dịch chưa xác định kết quả / giao dịch đã gửi provider | Phát hiện trạng thái cần đối soát |
| Duplicate charge rate | Giao dịch bị ghi nhận hoặc thu tiền trùng / tổng giao dịch | Bảo vệ correctness |
| Confirmation freshness | Thời gian từ provider confirmation đến khi trạng thái hiển thị cho người dùng | Đo độ mới dữ liệu |

Định nghĩa cần làm rõ giao dịch pending có được coi là chưa hoàn tất hay được đánh giá riêng theo thời hạn nghiệp vụ. Không được loại các giao dịch unknown khỏi mẫu số chỉ để làm đẹp success rate.

### Chỉ số từ góc nhìn service và dependency

| Thành phần | Metric |
|---|---|
| Payment API | Request rate, error ratio, p95/p99 duration |
| Order service | Commit latency, transaction failures, lock wait |
| Payment provider | Request rate, timeout, provider error, latency |
| Database pool | Active, idle, waiting connections, acquire timeout |
| Message broker | Publish failures, queue depth, oldest event age |
| Worker | Processing rate, retries, dead-letter count |
| Network | Connection errors, retransmits, DNS/TLS latency |

### Chỉ số tài nguyên

- CPU usage và throttling của payment worker.
- Memory working set và GC pause.
- Database connection pool saturation.
- Database I/O latency và lock wait.
- Queue oldest message age.
- Network connection count và provider timeout.

### Cách điều tra một tình huống

Nếu payment completion latency tăng nhưng request rate ổn định:

1. Kiểm tra p95/p99 của hành trình.
2. Phân tách thời gian ở payment API, provider và database.
3. Xem provider latency và timeout.
4. Kiểm tra connection pool waiting và worker concurrency.
5. Xem queue age nếu xác nhận được xử lý bất đồng bộ.
6. Đối chiếu deployment hoặc thay đổi cấu hình gần thời điểm bắt đầu.
7. Kiểm tra unknown payment state và reconciliation để bảo đảm không có giao dịch sai.

Bộ chỉ số cần giúp đội xác định người dùng bị ảnh hưởng, vị trí chậm và hành động tiếp theo, thay vì chỉ hiển thị một con số tổng hợp.

## 15. Kiểm thử chất lượng của bộ chỉ số

Metric instrumentation cần được kiểm chứng như một phần của dịch vụ. Một dashboard có thể hiển thị số liệu nhưng đo sai ranh giới hoặc bỏ sót một nhóm request.

### Kiểm thử định nghĩa

- Mẫu số có bao gồm đúng request đủ điều kiện không?
- Timeout, retry, cancellation và duplicate được tính nhất quán không?
- Business success được xác nhận ở điểm cuối nào?
- Metric có đơn vị và semantics rõ không?
- Counter reset và scrape gap được xử lý đúng không?
- Label có cardinality được kiểm soát không?

### Kiểm thử bằng tải và fault injection

Có thể tạo các tình huống:

- Tăng traffic để xác minh rate và saturation.
- Tăng latency dependency để xác minh duration và trace breakdown.
- Trả lỗi có kiểm soát để xác minh error ratio.
- Làm chậm consumer để kiểm tra queue age và lag.
- Giới hạn connection pool để kiểm tra waiting và timeout.
- Tăng CPU load hoặc I/O để xác minh resource signals.
- Tắt collector hoặc scrape target để xác minh telemetry health.
- Deploy một phiên bản mới để xác minh change event và dashboard correlation.

Chỉ thực hiện fault injection trong môi trường được phép và có điều kiện dừng rõ ràng.

### Đối chiếu nguồn đo

So sánh metric với nguồn độc lập khi phù hợp:

- Request counter với gateway access log.
- Business completion với transaction ledger.
- Queue depth với broker console hoặc consumer offset.
- Database connection metrics với pool telemetry.
- Error rate với incident samples.
- Resource usage với host/container platform metrics.

Mục tiêu là phát hiện metric bị thiếu, double count hoặc định nghĩa không khớp.

## 16. Đưa bộ chỉ số vào Operational Readiness Review

ORR cần xác nhận đội vận hành có thể nhìn thấy tình trạng dịch vụ từ trải nghiệm người dùng đến tài nguyên và dependency.

Các câu hỏi cần trả lời:

- Hành trình người dùng quan trọng đã được xác định chưa?
- Success, failure, latency và correctness có định nghĩa rõ không?
- SLI có đo đúng điểm cuối của hành trình nghiệp vụ không?
- Golden Signals hoặc RED có đủ cho các service boundary quan trọng không?
- USE có bao phủ tài nguyên và pool có thể trở thành bottleneck không?
- Metric có unit, type, owner và label semantics rõ không?
- Cardinality có giới hạn và được theo dõi không?
- Percentile và histogram có phù hợp với latency SLO không?
- Dashboard có liên kết user outcome với dependency/resource metrics không?
- Alert có actionable, có owner và runbook không?
- Telemetry pipeline health có được quan sát độc lập không?
- Các chỉ số đã được kiểm chứng bằng load/failure test chưa?
- Có metric nào bị sampling, aggregation hoặc missing data làm sai lệch không?

Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến metric design |
|---|---|
| **Ready** | Hành trình quan trọng có SLI; tài nguyên và dependency có metric; dashboard, alert và owner đã được kiểm chứng |
| **Ready with actions** | Còn khoảng trống không chặn chức năng thiết yếu, có biện pháp bù, owner và thời hạn |
| **Not ready** | Không đo được kết quả người dùng quan trọng, không phát hiện được saturation hoặc không có alert/runbook cho rủi ro lớn |

Một dịch vụ có nhiều metric không đồng nghĩa đã sẵn sàng. ORR cần xem liệu metric có giúp người trực đưa ra quyết định đúng và kịp thời hay không.

## 17. Mẫu metric catalog

Mẫu sau minh họa cách ghi metric contract. Tên và ngưỡng cần điều chỉnh theo hệ thống telemetry thực tế.

~~~yaml
metrics:
  - name: checkout_completion_ratio
    description: "Tỷ lệ checkout hợp lệ hoàn tất nghiệp vụ"
    perspective: user
    type: ratio
    numerator: completed_eligible_checkouts
    denominator: total_eligible_checkouts
    unit: ratio
    owner: commerce-checkout
    sli: true
    dimensions:
      - region
      - checkout_method
      - outcome

  - name: checkout_duration_seconds
    description: "Thời gian hoàn tất hành trình checkout"
    perspective: user
    type: histogram
    unit: seconds
    owner: commerce-checkout
    sli: true
    dimensions:
      - region
      - checkout_method

  - name: payment_provider_request_duration_seconds
    description: "Thời gian gọi payment provider"
    perspective: dependency
    type: histogram
    unit: seconds
    owner: payments
    dimensions:
      - provider
      - outcome

  - name: db_pool_connections_waiting
    description: "Số client đang chờ connection"
    perspective: resource
    type: gauge
    unit: connections
    owner: commerce-platform
    dimensions:
      - service
      - pool

  - name: worker_queue_oldest_message_age_seconds
    description: "Tuổi message cũ nhất chưa xử lý"
    perspective: resource
    type: gauge
    unit: seconds
    owner: order-processing
    dimensions:
      - queue
      - consumer_group
~~~

Metric catalog nên bổ sung nguồn đo, scrape/collection interval, aggregation rule, retention, alert link và tài liệu định nghĩa. Không đưa định danh người dùng hoặc request ID vào dimension metric nếu không có cardinality budget và lý do vận hành cụ thể.

## 18. Những sai lầm thường gặp

**Chỉ đo CPU, memory và disk.** Các chỉ số này không cho biết người dùng có hoàn thành hành trình hay không. Cần SLI theo outcome và latency.

**Chỉ đo HTTP status.** Response 2xx có thể không phản ánh business success. Cần đo trạng thái cuối và invariant.

**Dùng average latency làm mục tiêu duy nhất.** Tail latency có thể xấu trong khi average vẫn thấp. Cần percentile hoặc histogram.

**Gộp mọi endpoint thành một metric.** Một route lỗi có thể bị traffic route khác che lấp. Cần phân tách theo operation có ý nghĩa.

**Dùng label không giới hạn.** User ID, request ID hoặc raw URL làm cardinality tăng nhanh. Cần chuyển định danh chi tiết sang log/trace.

**Nhầm utilization với saturation.** Tài nguyên được sử dụng cao chưa chắc đã bão hòa. Cần đo queue, wait, throttling và ảnh hưởng đến latency.

**Chỉ đo queue depth.** Queue cũ có thể bị kẹt dù depth thấp. Cần oldest message age và processing rate.

**Tính SLI từ sampled telemetry mà không điều chỉnh.** Sampling có thể làm sai tỷ lệ lỗi hoặc latency. Cần đo SLI từ nguồn phù hợp hoặc dùng phương pháp sampling-aware.

**Không đo telemetry pipeline.** Collector hoặc scrape có thể mất dữ liệu khiến dashboard yên tĩnh giả tạo. Cần monitor ingestion và dropped data.

**Không gắn alert với hành động.** Alert không có owner, runbook hoặc escalation tạo nhiễu và tăng tải trực.

**Không kiểm chứng metric.** Instrumentation có thể double count, bỏ request hoặc đo sai ranh giới. Cần đối chiếu với nguồn độc lập và thử bằng fault injection.

## Kết luận

Thiết kế chỉ số cần bắt đầu từ hành trình và kết quả người dùng, sau đó liên kết với service, dependency và tài nguyên có thể giới hạn khả năng phục vụ. SLI mô tả chất lượng cần bảo vệ; Golden Signals và RED cho biết service đang phục vụ request ra sao; USE giúp tìm tài nguyên đang bão hòa. Các metric phải có semantics, đơn vị, label, aggregation và owner rõ ràng.

Một bộ chỉ số có giá trị vận hành khi nó phát hiện được tác động người dùng, hỗ trợ xác định nguyên nhân, tạo alert có hành động và cung cấp bằng chứng cho SLO/ORR. Kết hợp business outcome với resource telemetry giúp đội vận hành biết không chỉ hệ thống đang dùng bao nhiêu tài nguyên mà còn liệu tài nguyên đó có đang tạo ra dịch vụ đúng chất lượng hay không.

