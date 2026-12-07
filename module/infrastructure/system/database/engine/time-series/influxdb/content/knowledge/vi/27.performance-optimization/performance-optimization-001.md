# Xác định tải ghi, tải truy vấn, độ trễ mục tiêu và mức đồng thời

> **Chương:** Tối ưu hiệu năng. **Phạm vi:** định lượng workload InfluxDB trước khi chọn cấu hình máy chủ hoặc điều chỉnh engine; đo tải ghi, tải đọc, độ trễ và mức đồng thời; xây SLO theo percentile; thiết kế benchmark có dữ liệu và truy vấn đại diện. Nội dung phân biệt TSM của InfluxDB 1.x/2.x với engine InfluxDB 3 dựa trên WAL, Parquet và DataFusion.

Không thể chọn cấu hình InfluxDB chỉ từ số lượng thiết bị hoặc số point mỗi giây. Hai hệ thống cùng ingest 10.000 point/s có thể có chi phí rất khác nhau nếu một hệ thống ghi point nhỏ, ít tag và chỉ có vài truy vấn tổng hợp; hệ thống kia ghi nhiều field, tag cardinality lớn, chạy dashboard liên tục và có truy vấn lịch sử nặng.

Bài toán sizing phải trả lời bốn câu hỏi bằng số liệu:

1. **Tải ghi:** mỗi giây có bao nhiêu point, bao nhiêu byte Line Protocol, bao nhiêu request/batch, bao nhiêu writer và peak kéo dài bao lâu?
2. **Tải truy vấn:** mỗi loại query chạy bao nhiêu lần, đọc khoảng thời gian nào, lọc bao nhiêu series/table/column, trả bao nhiêu row và tiêu thụ bao nhiêu CPU/RAM/I/O?
3. **Độ trễ mục tiêu:** write acknowledgment, query response và độ mới của dữ liệu cần đạt p50/p95/p99 bao nhiêu?
4. **Mức đồng thời:** tại giờ cao điểm có bao nhiêu write request và query cùng chạy; chúng chờ trong queue bao lâu và có cạnh tranh CPU, RAM, disk hoặc object storage không?

Không có một con số points/s hay query concurrency đúng cho mọi triển khai. Hãy xác định workload, đặt SLO, benchmark trên cấu hình gần production, rồi mới tăng tài nguyên hoặc chỉnh tham số engine.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt point rate, write request rate, byte rate, active series và series cardinality.
2. Tính tải ghi trung bình, tải peak và kích thước batch từ số thiết bị cùng chu kỳ gửi.
3. Phân loại tải query theo dashboard, alert, API, ad-hoc và batch analytics.
4. Ước lượng lượng dữ liệu được đọc và kết quả trả về của mỗi query class.
5. Đặt write latency, query latency và data freshness SLO bằng percentile.
6. Dùng định luật Little để ước lượng số request đang chạy đồng thời.
7. Xây workload mix gồm write-only, query-only và mixed workload.
8. Thiết kế benchmark có warm-up, ramp-up, peak, soak và recovery.
9. Đọc các chỉ số CPU, RAM, disk I/O, network, queue, WAL và cache.
10. Phân biệt giới hạn query/concurrency của InfluxDB 1.x, 2.x và 3.x.
11. Chọn batch size theo engine TSM hoặc InfluxDB 3 thay vì áp dụng một giá trị chung.
12. Nhận diện bottleneck do cardinality, schema, time range, aggregation và query fan-out.
13. Tạo capacity plan có headroom và dự báo tăng trưởng.
14. Lập runbook điều tra khi throughput giảm hoặc p95/p99 tăng.

## 2. Xây dựng workload model

### 2.1 Tách nguồn tải

Liệt kê mọi thành phần gửi dữ liệu hoặc truy vấn vào InfluxDB:

| Nguồn | Mẫu hoạt động | Tác động chính |
|---|---|---|
| Telegraf agents | Gửi metrics theo chu kỳ | Write throughput, batch, số writer |
| Sensor gateway | Gửi telemetry theo event hoặc batch | Burst, out-of-order, network |
| Application SDK | Ghi event/metrics từ ứng dụng | Write concurrency, payload size |
| Grafana dashboards | Refresh panel theo chu kỳ | Query rate, time range, fan-out |
| Grafana alert rules | Evaluate theo interval | Query rate đều, latency ổn định |
| API/backend | Query theo request người dùng | Burst, concurrent reads |
| Scheduled jobs | Downsample, export, report | Query scan lớn, CPU/RAM/I/O |
| Backfill/import | Ghi lịch sử theo lô | Write burst, shard/file creation, compaction |

Không chỉ đếm số người dùng hoặc số agent. Một dashboard có 12 panel, mỗi panel chạy hai query, refresh mỗi 30 giây có thể tạo nhiều request hơn dashboard có hai panel. Một alert rule có query A, B và expression có thể tạo nhiều thao tác hơn một query đơn.

### 2.2 Xác định ba mức tải

Ghi nhận riêng:

- **Average load:** tải trung bình trong giờ/ngày bình thường.
- **Peak load:** tải cao nhất trong khung thời gian ngắn có ý nghĩa, ví dụ 1 phút hoặc 5 phút.
- **Sustained peak:** tải cao có thể duy trì 15–60 phút hoặc lâu hơn.

Peak ngắn và sustained peak gây áp lực khác nhau. Một burst 20 giây có thể được hấp thụ bởi buffer; một peak kéo dài có thể làm queue tăng liên tục, cache miss nhiều hơn và compaction/snapshot không theo kịp.

Ghi cả tốc độ tăng tải theo thời gian. Hệ thống chạy ổn ở 5.000 points/s nhưng tăng đột ngột lên 50.000 points/s có thể cần buffer khác với hệ thống tăng đều trong nhiều giờ.

### 2.3 Chọn khoảng đo

Dùng các cửa sổ đo đủ ngắn để thấy burst và đủ dài để thấy xu hướng:

| Cửa sổ | Mục đích |
|---|---|
| 1 giây | Burst, request spike, queue ngắn |
| 1 phút | Throughput, p95/p99 theo phút |
| 5 phút | Peak vận hành và so sánh giữa workload |
| 1 giờ | Biến động theo giờ, compaction/snapshot |
| 24 giờ | Chu kỳ ngày, batch job và retention |

Đừng lấy trung bình cả ngày để kết luận hệ thống đáp ứng peak. Cũng không dùng một mẫu 1 giây để dự báo nhu cầu capacity dài hạn.

## 3. Định lượng tải ghi

### 3.1 Point rate

Nếu có N thiết bị, mỗi thiết bị gửi một sample sau mỗi T giây và mỗi sample tạo một point:

\[
R_{points} = \frac{N}{T}
\]

Nếu một sample được tách thành nhiều measurement/point, nhân thêm số point trên mỗi sample. Nếu một point chứa nhiều fields, point rate không đổi nhưng payload bytes tăng.

Ví dụ: 50.000 cảm biến gửi một point mỗi 10 giây:

\[
R_{avg} = \frac{50.000}{10} = 5.000\ points/s
\]

Nếu giờ cao điểm có 2 lần số thiết bị hoạt động hoặc chu kỳ gửi dồn lại, peak có thể cao hơn nhiều so với trung bình. Đo thực tế thay vì giả định mọi thiết bị phân bố đều theo thời gian.

### 3.2 Write request rate

Batch size quyết định số request cần gửi:

\[
R_{requests} \approx \frac{R_{points}}{B}
\]

Trong đó B là số dòng Line Protocol trung bình trong một batch.

Với 5.000 points/s:

- Batch 1.000 dòng tạo khoảng 5 request/s.
- Batch 5.000 dòng tạo khoảng 1 request/s.
- Batch 10.000 dòng tạo khoảng 0,5 request/s.

Đây là ước lượng khi batch đầy đều. Batch thực tế còn phụ thuộc timer flush, kích thước payload, số writer và burst.

Batch lớn giảm overhead HTTP và request parsing nhưng có thể tăng thời gian chờ flush, bộ nhớ phía client và độ trễ khi tải thưa. Chọn batch size cùng flush interval, không tối ưu riêng từng tham số.

### 3.3 Byte rate và payload size

Point/s không cho biết đầy đủ tải mạng. Đo kích thước Line Protocol thực tế:

\[
R_{bytes} = R_{points} \times S_{avg}
\]

Trong đó \(S_{avg}\) là số byte trung bình mỗi dòng trước nén. Nếu 5.000 points/s, mỗi dòng trung bình 120 byte:

\[
R_{bytes} = 600.000\ bytes/s \approx 0,6\ MB/s
\]

Cộng thêm HTTP/TLS overhead và tính riêng kích thước batch. Gzip có thể giảm băng thông đáng kể, nhưng tỷ lệ nén phụ thuộc nội dung và CPU client/server; benchmark bằng dữ liệu thật.

Không dùng Line Protocol bytes/s làm disk bytes/s. Storage còn chịu ảnh hưởng của encoding, compression, index, WAL, TSM/Parquet, compaction và replication.

### 3.4 Active series và cardinality

Theo dõi:

- Tổng số series duy nhất.
- Số series đang được ghi trong khoảng gần đây.
- Tốc độ tạo series mới.
- Số tag key và số giá trị duy nhất của từng tag.
- Số point/series và mật độ ghi của từng measurement/table.

Trong TSM 1.x/2.x, series cardinality có tác động trực tiếp tới index và RAM. Tag chứa request ID, UUID hoặc chuỗi ngẫu nhiên có thể làm số series tăng nhanh. TSI giúp lưu index ra disk để phục vụ cardinality lớn hơn, nhưng không làm cho tag cardinality trở nên miễn phí.

Trong InfluxDB 3, không áp dụng máy móc mô hình chi phí in-memory series index của TSM. Engine columnar/Parquet có cách tổ chức và tối ưu khác; tuy vậy schema quá rộng, sparse hoặc nhiều tag value vẫn làm tăng lượng dữ liệu, chi phí lọc, metadata và truy vấn. Hãy đo theo engine và query thực tế.

### 3.5 Batch size theo thế hệ

| Engine | Điểm xuất phát theo tài liệu | Lưu ý |
|---|---|---|
| InfluxDB 1.x/2.x (TSM) | Khoảng 5.000 dòng/batch; tài liệu v1 cũng nêu 5.000–10.000 cho import | Sort tag key, dùng timestamp precision phù hợp, gzip khi có lợi |
| InfluxDB 3 Core | 10.000 dòng hoặc 10 MB, ngưỡng nào đạt trước | Sort tag theo query priority ở lần ghi đầu tiên vào table |
| InfluxDB 3 Enterprise/Cloud/Clustered | Tham khảo hướng dẫn đúng product và release | Không suy ra mọi giới hạn từ Core |

Đây là giá trị khởi điểm để thử nghiệm, không phải yêu cầu bắt buộc. Với point lớn, batch có thể đạt 10 MB trước 10.000 dòng; với workload cần write latency thấp, batch nhỏ hơn có thể phù hợp hơn.

### 3.6 Ví dụ Telegraf và write load

Giả sử Telegraf thu thập 50.000 host, mỗi host gửi một point CPU mỗi 10 giây. Average load là 5.000 points/s. Nếu một batch 5.000 dòng được gửi mỗi giây, client tạo khoảng một write request/s khi tải đều.

Khi benchmark, ghi lại:

- Số agent đang hoạt động và số writer trên mỗi agent.
- Batch size và flush interval.
- Điểm/s, request/s, bytes/s.
- Write acknowledgment p50/p95/p99.
- Số retry, timeout, HTTP 429/5xx và buffer queue ở Telegraf.
- Tỷ lệ sample bị drop hoặc bị từ chối.

Không kết luận server yếu nếu Telegraf bị nghẽn CPU, DNS, TLS handshake hoặc network trước khi request đến InfluxDB.

## 4. Định lượng tải truy vấn

### 4.1 Phân loại query class

Không gộp mọi query thành một số trung bình. Chia thành nhóm có đặc điểm tương tự:

| Query class | Ví dụ | Đặc điểm |
|---|---|---|
| Last-value | Giá trị mới nhất của từng sensor | Time range ngắn, cần latency thấp |
| Dashboard overview | Trung bình CPU theo site trong 1 giờ | Nhiều series, aggregation |
| Drill-down | Một host trong 24 giờ | Filter hẹp, nhiều điểm |
| Alert evaluation | Max temperature trong 5 phút | Chạy định kỳ, độ trễ ổn định |
| Metadata | Danh sách tag/site/device | Cardinality và distinct |
| Historical analytics | Tổng hợp theo tháng/quý | Scan lớn, CPU/RAM/I/O |
| Export/backfill | Đọc dữ liệu để chuyển hệ thống | Throughput lớn, streaming/batch |

Với mỗi class, ghi query rate, concurrency, time range, filters, aggregation, output rows và latency percentile.

### 4.2 Ước lượng số point phải xử lý

Một truy vấn đọc dữ liệu mỗi giây trong 30 ngày cho một series có thể phải xem xét:

\[
30 \times 24 \times 60 \times 60 = 2.592.000\ points
\]

Nếu truy vấn 500 series với cùng độ phân giải, lượng point đầu vào lý thuyết có thể lên tới hơn 1,2 tỷ trước khi lọc/aggregate. Query engine có thể pushdown filter hoặc aggregation, nên số điểm thực sự đọc không luôn bằng phép nhân này; tuy nhiên phép tính giúp nhận ra truy vấn có nguy cơ quá rộng.

Đánh giá riêng:

- Time range.
- Số series/table partition/file liên quan.
- Số tag value được chọn.
- Số field/column cần đọc.
- Số row đầu vào và row sau aggregation.
- Sort, join, pivot, distinct hoặc function tốn CPU/RAM.
- Kích thước response và thời gian serialize/network.

### 4.3 Tải query từ dashboard

Ước lượng query rate theo số panel và chu kỳ refresh:

\[
QPS_{dashboard} \approx
\frac{U \times P \times K}{F}
\]

Trong đó:

- U: số dashboard session hoạt động.
- P: số panel thực sự query mỗi lần refresh.
- K: số query trung bình trên mỗi panel.
- F: refresh interval tính bằng giây.

Ví dụ 40 session, mỗi session có 8 panel query, mỗi panel 1 query, refresh mỗi 20 giây:

\[
QPS = \frac{40 \times 8 \times 1}{20} = 16\ queries/s
\]

Đây chỉ là mô hình ước lượng. Grafana có thể cache hoặc gộp request; panel có thể chạy nhiều query; người dùng mở/đổi dashboard tạo burst. Đo request thật tại datasource/server để xác nhận.

### 4.4 Tải từ alert rule

Nếu có 120 alert rules, mỗi rule evaluate mỗi 30 giây và phát sinh một query:

\[
QPS_{alerts} \approx \frac{120}{30} = 4\ queries/s
\]

Nếu mỗi rule có hai query datasource độc lập, tải có thể xấp xỉ 8 query/s. Reduce/Math expression không nhất thiết tạo query InfluxDB mới; cần đếm số request thực tế chứ không chỉ đếm số expression.

Alert query thường đều và liên tục, nên một tải nhỏ nhưng có deadline có thể quan trọng hơn một batch report lớn chạy ngoài giờ.

### 4.5 Query fan-out và output size

Một request API có thể tạo nhiều query song song tới nhiều database/table hoặc nhiều thiết bị. Phân biệt:

- **Request concurrency:** số request người dùng đang chờ.
- **Database query concurrency:** số query InfluxDB thực sự đang chạy.
- **Fan-out:** số query con do một thao tác phía trên tạo ra.

Nếu 10 API request đồng thời, mỗi request tạo 5 query, InfluxDB có thể nhận tới 50 query. Tính fan-out vào capacity plan, đặc biệt khi query client tự retry.

## 5. Đặt latency SLO và đo percentile

### 5.1 Ba loại độ trễ khác nhau

| Chỉ số | Bắt đầu/kết thúc | Ý nghĩa |
|---|---|---|
| Write acknowledgment latency | Client gửi batch → nhận response thành công | Client phải chờ bao lâu để biết write được chấp nhận |
| Query response latency | Client gửi query → nhận đủ kết quả cần dùng | Thời gian phục vụ dashboard/API/alert |
| Data freshness | Thời điểm hiện tại − timestamp của dữ liệu mới nhất | Dữ liệu trên dashboard trễ bao lâu so với sự kiện |

Write acknowledgment không đồng nghĩa dữ liệu đã được compact vào file lưu trữ cuối cùng. Data freshness cũng không bằng query latency: query có thể chạy 20 ms nhưng dữ liệu mới nhất trong database đã cũ 5 phút do collector bị ngắt.

### 5.2 Dùng p50, p95 và p99

- **p50:** một nửa request hoàn thành trong thời gian này hoặc nhanh hơn.
- **p95:** 95% request hoàn thành trong thời gian này hoặc nhanh hơn.
- **p99:** 99% request hoàn thành trong thời gian này hoặc nhanh hơn.

Không dùng average latency một mình. Ví dụ p50 = 80 ms nhưng p99 = 8 s có thể khiến dashboard thỉnh thoảng treo dù trung bình trông tốt.

Đo percentile riêng cho write, last-value, dashboard aggregate, alert và historical query. Không trộn query rất ngắn với query lịch sử nặng thành một histogram duy nhất.

### 5.3 Ví dụ SLO minh họa

SLO dưới đây là ví dụ để bắt đầu thảo luận với chủ hệ thống, không phải cam kết chung của InfluxDB:

| Workload | Mục tiêu minh họa | Điều kiện |
|---|---|---|
| Write acknowledgment | p95 ≤ 200 ms, p99 ≤ 500 ms | Batch và payload nằm trong profile đã thử |
| Last-value query | p95 ≤ 100 ms, p99 ≤ 300 ms | Một database/table, time range ngắn |
| Dashboard aggregate | p95 ≤ 1 s, p99 ≤ 3 s | Time range và số series giới hạn |
| Alert query | p95 ≤ 500 ms | Hoàn thành trước evaluation deadline |
| Data freshness | p95 ≤ 30 s | Collector gửi theo chu kỳ 10 s |

Nếu yêu cầu ứng dụng khác, thay các con số theo trải nghiệm người dùng, chu kỳ lấy mẫu, deadline cảnh báo và hạ tầng thực tế. Không lấy một SLO ví dụ làm tiêu chuẩn sizing cho production.

### 5.4 Đo từ phía client và phía server

Client-side timing bao gồm network, TLS, queue ở client, server processing và response transfer. Server-side timing giúp phân biệt thời gian query thực thi với thời gian truyền dữ liệu.

Ghi các trường:

- Query class và tên workload.
- Timestamp bắt đầu/kết thúc.
- Response status và số row/point.
- Database/table và time range.
- Client timeout/retry.
- p50/p95/p99 theo cửa sổ thời gian.

Không ghi token hoặc query parameter chứa dữ liệu nhạy cảm vào telemetry hiệu năng.

### 5.5 Data freshness

Với mỗi measurement/table, theo dõi timestamp mới nhất và chu kỳ mong đợi. Ví dụ sensor gửi mỗi 10 giây, freshness p95 có thể đặt 30 giây nếu chấp nhận hai chu kỳ trễ. Nếu thiết bị ngủ 5 phút/lần, SLO freshness phải khác.

Nếu timestamp do thiết bị tạo, đồng bộ NTP và theo dõi clock skew. Dữ liệu mới đến server nhưng event timestamp cũ không phải write latency cao; đó có thể là ingest lag hoặc đồng hồ thiết bị sai.

## 6. Xác định mức đồng thời bằng định luật Little

### 6.1 Công thức

Định luật Little mô tả số request trung bình đang nằm trong hệ thống:

\[
L = \lambda \times W
\]

Trong đó:

- L: số request đang xử lý/chờ trung bình.
- λ: tốc độ request đến (requests/second).
- W: thời gian lưu lại trung bình của request (seconds).

Ví dụ InfluxDB nhận 12 query/s và thời gian phục vụ trung bình là 0,5 giây:

\[
L = 12 \times 0,5 = 6
\]

Trung bình có khoảng 6 query đang xử lý hoặc tồn tại trong hệ thống. Đây là mức trung bình, không phải giới hạn concurrency cần cấu hình.

### 6.2 Thêm burst và headroom

Nếu query arrival rate tăng gấp đôi trong một đợt refresh dashboard, concurrency cũng có thể tăng tương ứng nếu latency giữ nguyên. Nếu latency tăng, số request đang tồn tại tăng tiếp, queue dài hơn và tạo hiệu ứng dây chuyền.

Lập ba giá trị:

- Concurrency trung bình theo Little's Law.
- Concurrency peak đo được ở p95/p99 của cửa sổ tải.
- Headroom dành cho burst, retry, scheduled job và tăng trưởng.

Ví dụ L trung bình là 6, benchmark peak cho thấy 18 query đồng thời, capacity plan có thể dùng peak 18 cộng headroom đã thống nhất thay vì đặt giới hạn đúng 6.

### 6.3 Tính write concurrency theo batch

Công thức tương tự áp dụng cho write request:

\[
W_{QPS} \approx \frac{R_{points}}{B}
\]

\[
C_{writes} \approx W_{QPS} \times W_{ack}
\]

Ví dụ 10.000 points/s, batch 5.000 dòng và write acknowledgment trung bình 0,2 giây:

- Write request rate khoảng 2 request/s.
- Số request ghi đồng thời trung bình khoảng 0,4.

Nếu có 100 agent flush đồng thời, burst thực tế có thể cao hơn ước lượng trung bình. Cấu hình jitter/flush scheduling và batch phân tán giúp tránh tất cả agent gửi cùng thời điểm.

### 6.4 Phân biệt concurrency với thread count

Một query có thể sử dụng nhiều worker threads; nhiều query cùng chạy cũng có thể chia sẻ pool. Vì vậy:

- 20 query đồng thời không có nghĩa cần 20 CPU cores.
- 8 DataFusion threads không có nghĩa chỉ chạy được 8 query.
- Thread count không phải một phép thay thế trực tiếp cho query concurrency.
- Giới hạn query concurrency bảo vệ tài nguyên và điều tiết admission; thread pool điều khiển song song xử lý.

Hãy theo dõi queue wait, active query count, CPU per core và memory trước khi thay đổi hai loại cấu hình này.

## 7. Thiết kế workload mix

### 7.1 Write-only baseline

Chạy ingest với schema, batch size, timestamp precision và số writer giống production. Tăng dần point rate cho tới khi:

- Write p95/p99 vượt SLO.
- Client retry/timeout tăng.
- WAL/buffer/queue tăng liên tục.
- CPU, disk I/O hoặc network chạm giới hạn.
- Số point bị reject/drop tăng.

Ghi throughput ổn định lớn nhất còn đáp ứng SLO, không lấy throughput cực đại trong vài giây khi hệ thống chưa kịp snapshot/compact.

### 7.2 Query-only baseline

Dùng dataset đủ lớn và query class đại diện:

- Last value theo tag.
- Aggregation theo time bucket.
- Filter nhiều tag.
- Query nhiều series.
- Query time range ngắn và dài.
- Sort/join/pivot/distinct nếu ứng dụng thực sự dùng.

Đo latency, rows/bytes trả về, CPU, RAM, cache hit/miss và số file/partition được đọc nếu engine cung cấp.

### 7.3 Mixed workload

Chạy đồng thời write và query. Đây là test quan trọng nhất với dashboard/alert production vì ingest và query có thể cạnh tranh:

- CPU cho parsing, aggregation và compaction.
- RAM cho cache, query execution và buffer.
- Disk I/O cho WAL, snapshot, TSM/Parquet và compaction.
- Network cho writer, query response và object storage.

So sánh query p95 và write p95 ở cùng write rate. Nếu query-only đạt 200 ms nhưng mixed workload tăng lên 2 s, cần xác định contention ở tài nguyên nào trước khi tăng query timeout.

### 7.4 Thêm scheduled jobs và backfill

Một hệ thống bình thường có thể bị ảnh hưởng bởi job chạy mỗi giờ hoặc mỗi ngày. Thêm các job này vào benchmark ở đúng thời điểm:

- Downsample hoặc rollup.
- Export dữ liệu lịch sử.
- Reindex/maintenance nếu sản phẩm có.
- Backfill dữ liệu từ thiết bị mất kết nối.
- Retention/deletion/compaction.

Đừng chạy chỉ dashboard và ingest rồi kết luận capacity đã đủ cho toàn bộ lịch vận hành.

## 8. Thiết kế benchmark có thể lặp lại

### 8.1 Chuẩn bị dataset

Dataset test cần giống production ở các yếu tố:

- Số measurement/table và field.
- Tag cardinality, phân bố tag value.
- Số active series và tốc độ tạo series mới.
- Kích thước Line Protocol và số field/point.
- Tần suất ghi và timestamp distribution.
- Tỷ lệ dữ liệu out-of-order hoặc late arrival nếu có.
- Thời gian lưu trữ và lượng dữ liệu lịch sử.

Một benchmark với 100 series nhỏ không đại diện cho production có hàng triệu series. Một benchmark dùng dữ liệu giả nén rất tốt cũng có thể làm sai kết quả disk/network.

### 8.2 Ma trận thử nghiệm

| Bài test | Writer | Query concurrency | Mục đích |
|---|---:|---:|---|
| Baseline write | Tăng dần | 0 | Xác định write ceiling |
| Baseline query | 0 | Tăng dần | Xác định query capacity |
| Mixed nominal | Theo average | Theo average | Xác nhận tải thường ngày |
| Mixed peak | Theo peak | Theo peak | Xác nhận giờ cao điểm |
| Burst | Spike ngắn | Spike ngắn | Đo khả năng hấp thụ burst |
| Soak | 80–100% tải mục tiêu | Tải mục tiêu | Phát hiện queue/compaction tích lũy |
| Recovery | Giảm tải sau peak | Giảm tải sau peak | Đo thời gian queue và latency trở lại bình thường |

Mỗi lần chỉ thay đổi một biến quan trọng như batch size, writer count, query concurrency hoặc cache size. Ghi lại cấu hình trước/sau và lặp lại đủ lần để tránh kết luận từ một lần chạy may mắn.

### 8.3 Các giai đoạn benchmark

1. **Warm-up:** làm nóng cache, connection pool và query plan.
2. **Ramp-up:** tăng tải từng bước, ví dụ 25%, 50%, 75%, 100%.
3. **Steady state:** giữ mỗi mức đủ lâu để latency/queue ổn định.
4. **Peak:** chạy burst như giờ cao điểm.
5. **Soak:** giữ tải mục tiêu trong khoảng thời gian đủ dài để thấy snapshot/compaction và cache behavior.
6. **Recovery:** giảm tải và đo thời gian giải phóng backlog.

Với test cold-cache, khởi động từ cache rỗng hoặc dataset chưa được đọc. Với warm-cache, chạy lặp cùng query để mô phỏng dashboard hoạt động thường xuyên. Báo cáo rõ loại test; không so sánh cold-cache với warm-cache như cùng một điều kiện.

### 8.4 Tránh coordinated omission

Nếu load generator chỉ gửi request tiếp theo sau khi request trước hoàn tất, khi server chậm nó tự giảm tốc độ gửi. Kết quả có thể che giấu latency của hệ thống dưới tải đến cố định.

Dùng load model phù hợp với thực tế: dashboard refresh có thể là closed-loop theo người dùng; telemetry ingest thường là scheduled/open-loop theo chu kỳ agent. Ghi cả offered load (tải dự kiến gửi) và achieved load (tải server thực sự xử lý).

## 9. Chọn chỉ số theo dõi

### 9.1 Write metrics

| Chỉ số | Ý nghĩa |
|---|---|
| Points/s | Throughput dữ liệu |
| Write requests/s | Tần suất HTTP/API request |
| Bytes/s | Tải network và payload |
| Batch lines/bytes | Kích thước batch |
| Write p50/p95/p99 | Độ trễ phía client |
| HTTP 4xx/5xx, 429 | Lỗi/reject/backpressure |
| Retry và timeout | Tín hiệu quá tải hoặc network |
| Buffer/queue depth | Backlog đang tích lũy |
| Ingest lag | Chênh lệch event time và receive time |

### 9.2 Query metrics

| Chỉ số | Ý nghĩa |
|---|---|
| Queries/s | Arrival rate |
| Active queries | Query đang chạy |
| Queued queries / queue wait | Nhu cầu vượt concurrency admission |
| Query p50/p95/p99 | Độ trễ theo query class |
| Rows/bytes returned | Chi phí response |
| Query range và series count | Độ rộng dữ liệu cần đọc |
| CPU time / memory peak | Chi phí thực thi |
| Cache hit/miss | Hiệu quả cache |
| Timeout/cancel/error | Query không đáp ứng SLO |

### 9.3 Host và storage metrics

- CPU utilization theo core/thread.
- RAM, memory pool, page cache, swap và OOM.
- Disk throughput, IOPS, latency và I/O wait.
- Network throughput, retransmission và latency.
- Object storage request latency nếu triển khai dùng object storage.
- Tốc độ tăng WAL, snapshot, TSM/Parquet files và compaction backlog.

Một CPU trung bình 50% không loại trừ bottleneck: một thread có thể 100% trong khi các core khác rảnh. Theo dõi từng core và từng runtime.

### 9.4 Ví dụ đo points/s trên InfluxDB 1.x

Khi monitor service và database _internal được bật, có thể dùng phép đạo hàm của pointReq để ước lượng tốc độ ghi gần đây:

```bash
influx -execute 'select derivative(pointReq, 1s) from "write" where time > now() - 5m' -database '_internal' -precision 'rfc3339'
```

Đây là ví dụ riêng cho InfluxDB 1.x có monitor service; không dùng nguyên câu lệnh này như API metrics chung cho 2.x hoặc 3.x. Đối chiếu kết quả với số point phía Telegraf/client và write request log để phát hiện chênh lệch do retry, reject hoặc cấu hình monitor.

## 10. Khác biệt tải và concurrency theo thế hệ InfluxDB

### 10.1 InfluxDB 1.x và 2.x: TSM engine

TSM ghi qua WAL/cache và snapshot/compaction. Workload chịu ảnh hưởng bởi:

- Số series và chi phí index.
- Tag cardinality và lựa chọn in-memory index hay TSI.
- Số shard và shard group duration.
- Cache pressure, TSM compaction và disk throughput.
- Số điểm cần đọc, số series và số time bucket của query.

InfluxDB 1.x có các giới hạn coordinator như max-concurrent-queries, query-timeout, max-select-point, max-select-series và max-select-buckets. Giá trị mặc định 0 của một số giới hạn có nghĩa không giới hạn; điều đó không đồng nghĩa server có capacity vô hạn.

Với Flux trong InfluxDB 1.8+/2.x, Flux controller có các thiết lập riêng như query concurrency, query memory và queue size. Các giá trị 0 trong cấu hình có thể mang nghĩa unlimited. Phải kiểm tra đúng cấu hình của phiên bản và product đang chạy.

### 10.2 InfluxDB 3 Core: WAL, Parquet và DataFusion

InfluxDB 3 Core dùng IO threads để xử lý HTTP request và parse Line Protocol; DataFusion threads thực thi query, aggregation và các tác vụ xử lý dữ liệu. Cả hai runtime mặc định có thể sử dụng các core khả dụng; chỉ giới hạn thread khi có lý do về resource sharing hoặc quan sát thấy imbalance.

Các yếu tố cần đo:

- Write latency khi chờ WAL confirmation.
- WAL flush interval và số buffered writes.
- Snapshot/persistence thành Parquet.
- Execution memory pool.
- Data file cache và working set.
- Số Parquet files cần đọc cho mỗi query.
- CPU per IO/DataFusion thread.

Tài liệu InfluxDB 3 Core nêu WAL flush interval mặc định 1 giây; với local disk, 100 ms được khuyến nghị trong cấu hình tham khảo. Giảm interval có thể giảm thời gian chờ xác nhận WAL nhưng thay đổi tần suất I/O; phải benchmark độ bền, latency và throughput trên storage thật.

### 10.3 Query concurrency trong InfluxDB 3.12+

Từ InfluxDB 3.12, max-concurrent-queries có default hữu hạn và query vượt giới hạn được xếp hàng để chờ admission. Giá trị mặc định được tài liệu mô tả theo effective query parallelism và có thể khác theo CPU/num-datafusion-threads.

Không sao chép giá trị concurrency từ một máy khác. Đo active query, queue wait, memory pool và DataFusion utilization trước khi điều chỉnh. Đặt quá thấp có thể serialize workload; đặt quá cao có thể khiến nhiều query tranh RAM/CPU và làm p99 tăng.

### 10.4 InfluxDB 3 Core và giới hạn query range

Với cấu hình mặc định, InfluxDB 3 Core giới hạn query range khoảng 72 giờ thông qua query-file limit và generation duration. Tăng query-file limit có thể cho phép đọc nhiều file hơn nhưng cũng tăng memory, I/O và nguy cơ OOM. InfluxDB 3 Enterprise có khả năng truy vấn lịch sử và tối ưu storage khác; không áp dụng giới hạn Core cho mọi product InfluxDB 3.

Nếu dashboard cần nhiều tháng lịch sử trên Core, cân nhắc downsample/rollup hoặc chọn product phù hợp thay vì chỉ tăng giới hạn file.

## 11. Tối ưu tải ghi sau khi đã đo

### 11.1 Điều chỉnh batch và flush

Với TSM, bắt đầu benchmark quanh 5.000 dòng/batch. Với InfluxDB 3 Core, bắt đầu quanh 10.000 dòng hoặc 10 MB. Sau đó thử nhỏ hơn/lớn hơn và đo đồng thời:

- Write acknowledgment p95/p99.
- Points/s và bytes/s.
- CPU client/server.
- Buffer/queue và retry.
- Memory peak.
- Thời gian dữ liệu trở nên queryable theo SLO ứng dụng.

Không tăng batch vô hạn để giảm request count. Batch quá lớn có thể làm một request chậm, tốn bộ nhớ, dễ timeout và tăng lượng dữ liệu phải retry.

### 11.2 Timestamp precision và compression

Dùng precision thô nhất vẫn giữ đúng độ chính xác nghiệp vụ. Nếu cảm biến chỉ đo mỗi giây, nanosecond precision không tự tạo thêm thông tin. Gzip giảm bytes truyền qua mạng nhưng cần CPU để nén/giải nén; đo hiệu quả với payload thật.

Đồng bộ clock bằng NTP. Timestamp sai có thể tạo phân bố dữ liệu bất thường và làm query theo time range khó dự đoán.

### 11.3 Giảm chi phí schema

Với TSM, xem lại tag cardinality và loại bỏ dimensions có giá trị gần như duy nhất nếu không cần filter/group. Với InfluxDB 3, thiết kế schema theo query: tránh wide/sparse schema, dùng kiểu dữ liệu phù hợp và sắp tag theo query priority trong lần ghi đầu tiên vào table.

Đừng hy sinh chiều truy vấn thiết yếu chỉ để giảm tag count. Thử schema mới trên dataset đại diện và so sánh query latency, write throughput và memory.

### 11.4 Tránh gửi lại dữ liệu không cần thiết

Nếu collector gửi cùng một sample nhiều lần, kiểm tra retry semantics và event identity. Dùng batch/retry có giới hạn, backoff và tránh retry storm khi server đang trả 429/503. Theo dõi queue ở agent; một queue không giới hạn chỉ chuyển sự cố từ server sang RAM của collector.

## 12. Tối ưu tải query sau khi đã đo

### 12.1 Thu hẹp time range và chọn đúng cột

Luôn đặt time filter phù hợp. Chỉ chọn field/column cần dùng. Tránh SELECT * trong dashboard nếu chỉ cần time, site và một giá trị đo.

Với InfluxDB 2.x/Flux, đưa range() và các filter có thể pushdown lên đầu pipeline. Sau khi một operation không pushdown kéo dữ liệu về xử lý trong memory, các bước tiếp theo có thể tốn CPU/RAM đáng kể.

### 12.2 Aggregate trước khi trả về dashboard

Nếu dashboard hiển thị một điểm mỗi phút, không cần trả mọi sample mỗi giây. Dùng aggregate/window hoặc downsample theo use case. Chọn bucket interval dựa trên độ phân giải panel và thời gian range.

Với truy vấn dài hạn, dùng dữ liệu đã downsample/rollup thay vì scan raw data mỗi lần refresh.

### 12.3 Kiểm soát query fan-out và sort

Giảm số series được truy vấn khi người dùng chọn một site hoặc device cụ thể. Hạn chế sort, join, pivot, distinct trên tập dữ liệu rất lớn nếu có thể thay bằng schema/query đơn giản hơn.

Trong InfluxDB 3, query theo time range và filter tag phù hợp giúp giảm file/partition phải đọc. Chỉ chọn các column cần thiết để tận dụng columnar storage.

### 12.4 Đo query thay vì đoán

Với Flux, dùng Flux profiler để xem thống kê query và từng operator. Với InfluxDB 3 SQL, dùng EXPLAIN ANALYZE VERBOSE để xem logical/physical plan, số row, runtime metrics và bước xử lý tốn thời gian. Với InfluxQL v1, dùng slow query log và query management để xác định query chạy lâu.

Không tối ưu cú pháp theo cảm giác. Giữ lại query gốc, query đã tối ưu, cùng dataset, time range và concurrency để so sánh.

Ví dụ bật profiler cho query Flux trên InfluxDB 2.x:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Ví dụ xem execution plan của một truy vấn InfluxDB 3 SQL:

```sql
EXPLAIN ANALYZE VERBOSE
SELECT time, temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time;
```

Đọc số row và runtime của từng bước để biết chi phí nằm ở scan, filter, aggregate hay sort. Chạy query trên cùng time range và cùng dataset trước/sau khi sửa để so sánh có ý nghĩa.

## 13. Ví dụ capacity plan hoàn chỉnh

Một hệ thống telemetry có:

- 50.000 sensor.
- Mỗi sensor gửi một point mỗi 10 giây.
- Average ingest: 5.000 points/s.
- Peak dự kiến: 2 lần average trong 5 phút.
- Kích thước Line Protocol trung bình: 120 byte/point.
- 40 dashboard sessions, 8 panel/session, refresh mỗi 20 giây.
- 120 alert rules, evaluate mỗi 30 giây, một query/rule.
- Query dashboard average latency: 0,5 giây.
- Query alert average latency: 0,25 giây.

### 13.1 Tải ghi

Average bytes/s:

\[
5.000 \times 120 = 600.000\ bytes/s
\]

Peak:

\[
10.000\ points/s,\quad 1.200.000\ bytes/s
\]

Đây là payload Line Protocol chưa nén, chưa tính overhead và không phải disk write rate.

Với batch 5.000 dòng, average write request rate khoảng 1 request/s; peak khoảng 2 request/s. Nếu chọn InfluxDB 3 Core, bắt đầu thử batch 10.000 dòng hoặc 10 MB và đo write latency/throughput.

### 13.2 Tải query

Dashboard:

\[
QPS_{dashboard} = \frac{40 \times 8}{20} = 16
\]

Alert:

\[
QPS_{alerts} = \frac{120}{30} = 4
\]

Tổng query rate ước lượng là 20 queries/s, chưa tính API, metadata, retry hoặc query con của mỗi panel/rule.

### 13.3 Concurrency trung bình

\[
L_{dashboard} = 16 \times 0,5 = 8
\]

\[
L_{alerts} = 4 \times 0,25 = 1
\]

Tổng trung bình khoảng 9 query in-flight. Capacity test cần xác nhận peak concurrency thực tế, queue wait và p95/p99; không cấu hình giới hạn query đúng 9.

### 13.4 Kết luận benchmark

Tạo workload mixed với 10.000 points/s peak, 20 queries/s nominal và burst dashboard cao hơn. Chạy soak test đủ dài để quan sát snapshot/compaction, cache và queue. Nếu p99 tăng trong khi CPU thấp, kiểm tra disk/object storage latency, query range, queue admission và network trước khi tăng CPU.

Bảng capacity plan phải được cập nhật bằng kết quả benchmark thực tế: throughput đạt được, latency percentiles, resource peak, số lỗi và headroom còn lại.

## 14. Tuning theo bottleneck quan sát được

| Triệu chứng | Kiểm tra trước | Hướng xử lý thử nghiệm |
|---|---|---|
| Write p95 tăng, query ổn | Batch, IO threads, disk/WAL, client retries | Điều chỉnh batch/flush, IO và storage |
| Query p95 tăng khi write peak | CPU, memory, I/O contention | Tách workload, giảm query scan hoặc cân bằng thread/resource |
| CPU một core 100%, core khác rảnh | Thread pool và runtime allocation | Kiểm tra IO/DataFusion thread settings |
| RAM tăng theo số series trên TSM | Cardinality, tag values, index | Thiết kế lại tag; xem xét TSI |
| Query Flux dùng nhiều RAM | Pushdown, range, operator, pivot/join | Đưa range/filter lên đầu, aggregate sớm, profiler |
| InfluxDB 3 query chậm với lịch sử rộng | Số Parquet files, cache, query plan | Thu hẹp range, downsample, kiểm tra product capability |
| Queue query tăng | Active queries, concurrency cap, query duration | Giảm query cost, điều chỉnh admission có kiểm soát |
| 429 khi ghi v3 | WAL buffer đầy, flush/persistence chậm | Retry có backoff, theo dõi WAL và storage |
| Disk I/O wait cao | WAL, compaction/snapshot, object storage | Kiểm tra disk throughput/latency và lịch maintenance |
| Network bão hòa | Bytes/s, compression, response size | Gzip, giảm payload/result set, đặt writer gần server |

Mỗi lần thay đổi chỉ một nhóm tham số. Ghi lại giá trị trước/sau, benchmark cùng workload và giữ cấu hình cũ để rollback.

## 15. Runbook khi p95/p99 vượt SLO

1. Xác nhận SLO bị vi phạm ở client hay server; xem query/write class nào tăng.
2. Kiểm tra offered load và achieved load để biết generator/client có tự giảm tốc không.
3. So sánh point/s, request/s, bytes/s và query/s với baseline.
4. Kiểm tra retry, timeout, 429/5xx và queue ở Telegraf/SDK.
5. Kiểm tra active/queued query, query duration và query fan-out.
6. Kiểm tra CPU per core, RAM, memory pool, swap, disk I/O wait và network.
7. Xem cardinality/series growth với TSM; xem Parquet files/cache/query plan với InfluxDB 3.
8. Phân loại query chậm theo time range, number of series, fields/columns và operation.
9. Kiểm tra snapshot/compaction/WAL hoặc object storage latency.
10. Giảm tải query không thiết yếu hoặc batch job trước khi thay giới hạn concurrency.
11. Điều chỉnh một tham số, chạy lại cùng workload và so sánh p50/p95/p99.
12. Xác nhận queue/backlog giảm và latency phục hồi trước khi đóng incident.

Nếu hệ thống đang quá tải, tăng concurrency hoặc timeout một cách mù quáng có thể làm nhiều request cùng giữ RAM/CPU lâu hơn và kéo dài sự cố. Ưu tiên giảm công việc không cần thiết, giới hạn query nặng và bảo vệ đường ingest quan trọng.

## 16. Checklist capacity planning

- [ ] Đã liệt kê mọi nguồn write và query.
- [ ] Đã đo average, peak và sustained peak theo các cửa sổ phù hợp.
- [ ] Đã tính points/s, write requests/s và bytes/s.
- [ ] Đã đo batch size, flush interval và writer concurrency.
- [ ] Đã đo active series/cardinality phù hợp với engine.
- [ ] Đã phân loại query theo dashboard, alert, API, metadata và batch.
- [ ] Đã tính query rate từ panel, refresh interval và fan-out.
- [ ] Đã tính alert evaluation rate và số query thực tế mỗi rule.
- [ ] Đã đặt write acknowledgment, query latency và data freshness SLO riêng.
- [ ] Đã theo dõi p50, p95 và p99 thay vì chỉ average.
- [ ] Đã ước lượng concurrency bằng arrival rate và service time.
- [ ] Đã thêm peak/burst/headroom từ benchmark.
- [ ] Đã benchmark write-only, query-only và mixed workload.
- [ ] Đã chạy warm-cache, cold-cache, burst, soak và recovery test.
- [ ] Dataset benchmark có schema/cardinality/time distribution gần production.
- [ ] Đã theo dõi CPU per core, RAM, disk/network và queue.
- [ ] Đã xác định đúng engine TSM hay InfluxDB 3 và batch recommendation tương ứng.
- [ ] Đã kiểm tra query limits/concurrency đúng phiên bản.
- [ ] Đã thử giảm query range, pushdown, aggregation hoặc downsampling khi phù hợp.
- [ ] Đã ghi lại cấu hình, workload, kết quả và kế hoạch rollback.
- [ ] Capacity plan có headroom cho tăng trưởng và scheduled jobs.

## 17. Kết luận

Xác định capacity InfluxDB bắt đầu bằng workload model chứ không bắt đầu bằng việc chọn CPU/RAM. Tính point rate, write request rate, bytes/s, series/cardinality và peak ingest; phân loại query, đo query rate, scan volume và output size; đặt SLO riêng cho write acknowledgment, query response và data freshness. Dùng p50/p95/p99 để nhìn thấy tail latency, và dùng định luật Little để ước lượng số request đồng thời trước khi kiểm chứng bằng load test.

Khác biệt engine phải được tính vào benchmark. TSM 1.x/2.x nhạy với series index, cardinality, shard và compaction; InfluxDB 3 dùng WAL, Parquet và DataFusion với IO/query thread pools, execution memory, file cache và query admission riêng. Batch size, query concurrency hay thread count trong tài liệu chỉ là điểm xuất phát. Chỉ benchmark trên schema, dữ liệu, query mix và peak gần production mới cho biết capacity thực tế và headroom cần giữ.

### Tài liệu chính thức

- [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
- [InfluxDB 3 Core — Configuration options and resource limits](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Optimize SQL and InfluxQL queries](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/optimize-queries/).
- [InfluxDB 3 Core — EXPLAIN ANALYZE VERBOSE](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/).
- [InfluxDB OSS 2.x — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [InfluxDB OSS 2.x — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
- [InfluxDB OSS 1.x — Configure query management and concurrency](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB OSS 1.x — Performance metrics commands](https://docs.influxdata.com/influxdb/v1/administration/monitor/performance-metrics-commands/).
- [InfluxDB OSS 1.x — Schema layout and shard groups](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
