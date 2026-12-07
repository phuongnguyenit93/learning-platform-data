# Thiết lập SLI, SLO và cảnh báo theo mức ảnh hưởng

> **Chương:** Giám sát vận hành. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này hướng dẫn thiết kế chỉ số mức dịch vụ (SLI), mục tiêu mức dịch vụ (SLO), error budget và cảnh báo theo mức ảnh hưởng tới người dùng khi sử dụng InfluxDB làm nền tảng dữ liệu giám sát. Trọng tâm là chọn đúng tín hiệu, tính đúng tỷ lệ, phát hiện mức tiêu hao error budget và chuyển cảnh báo tới đúng người trực.

Một hệ thống có CPU 95% chưa chắc người dùng gặp lỗi; một hệ thống có CPU 20% vẫn có thể trả lỗi 500 hàng loạt. SLI/SLO giúp đội vận hành đo những gì người dùng thực sự cảm nhận, đặt mục tiêu có thể kiểm chứng và quyết định khi nào cần đánh thức người trực. InfluxDB lưu và xử lý chuỗi thời gian để tính các chỉ số đó; cách tạo check, rule và notification phụ thuộc thế hệ InfluxDB đang chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt SLI, SLO, SLA và error budget.
2. Chọn SLI phù hợp cho availability, latency, throughput, freshness và correctness.
3. Xác định mẫu số, tử số, cửa sổ thời gian và điều kiện loại trừ của từng SLI.
4. Tính SLO, error budget và burn rate bằng ví dụ số.
5. Phân biệt cảnh báo triệu chứng người dùng với cảnh báo nguyên nhân hạ tầng.
6. Phân cấp cảnh báo theo phạm vi ảnh hưởng, tốc độ tiêu hao budget và hành động cần thực hiện.
7. Thiết kế metric/tag/field trong InfluxDB để tính SLI chính xác.
8. Dùng threshold check, deadman check, Flux monitor.check() và notification rules trong InfluxDB 2.x.
9. Dùng Kapacitor/TICKscript để cảnh báo trong hệ InfluxDB 1.x.
10. Dùng Processing Engine, threshold/deadman plugin và notifier plugin trong InfluxDB 3 Core/Enterprise.
11. Chống alert fatigue bằng grouping, deduplication, state-change notification, cooldown và runbook.
12. Kiểm thử cảnh báo, giám sát chính pipeline cảnh báo và tổ chức diễn tập.

## 2. SLI, SLO, SLA và error budget

### 2.1. SLI — Service Level Indicator

SLI là chỉ số định lượng thể hiện một khía cạnh chất lượng dịch vụ mà người dùng quan tâm. SLI phải có định nghĩa rõ ràng, dữ liệu đo được và phép tính nhất quán.

| Khía cạnh | Ví dụ SLI | Cách biểu diễn |
| --- | --- | --- |
| Availability | Tỷ lệ request hợp lệ được xử lý thành công | Successful eligible requests / total eligible requests |
| Latency | Tỷ lệ request hoàn thành dưới ngưỡng thời gian | Requests dưới 300 ms / eligible requests |
| Throughput | Tỷ lệ tải hợp lệ được xử lý đúng tốc độ | Processed events / expected events hoặc requests/s |
| Freshness | Tỷ lệ dữ liệu đến trước giới hạn trễ | Events đến trong 60 giây / expected events |
| Correctness | Tỷ lệ kết quả đúng theo tiêu chí nghiệp vụ | Correct results / checked results |
| Durability | Tỷ lệ dữ liệu đã xác nhận ghi vẫn đọc lại được | Verified retained records / acknowledged records |

SLI tốt hướng tới trải nghiệm người dùng. CPU, RAM, disk IOPS, queue depth và số connection là các tín hiệu chẩn đoán hữu ích, nhưng thường là chỉ số nguyên nhân/hạ tầng chứ không tự động là SLI.

### 2.2. SLO — Service Level Objective

SLO là mục tiêu cho một SLI trong một cửa sổ thời gian được xác định.

Ví dụ:
- 99,9% request hợp lệ của API checkout thành công trong rolling 30 ngày.
- 99% request hợp lệ hoàn thành trong dưới 300 ms trong rolling 7 ngày.
- 99,5% event telemetry đến kho dữ liệu trong vòng 60 giây trong mỗi tháng.

Một SLO cần nêu đủ:
1. Service và phạm vi endpoint/workload.
2. SLI và công thức tử số/mẫu số.
3. Target, ví dụ 99,9%.
4. Evaluation window, ví dụ rolling 30 ngày hoặc tháng lịch.
5. Nguồn đo và cách xử lý dữ liệu thiếu.
6. Điều kiện loại trừ, ví dụ health probe nội bộ hoặc request bị client hủy trước khi tới service.
7. Chủ sở hữu và hành động khi budget cạn.

Không ghi mục tiêu mơ hồ như “API phải nhanh” hoặc “database phải ổn định”.

### 2.3. SLA — Service Level Agreement

SLA là cam kết dịch vụ giữa nhà cung cấp và khách hàng, thường kèm điều khoản, phạm vi, cách đo và biện pháp khi không đạt. SLO là mục tiêu vận hành nội bộ hoặc mục tiêu được công bố; SLI là phép đo dùng để đánh giá mục tiêu. Không mặc định mọi SLO đều là cam kết hợp đồng.

### 2.4. Error budget

Error budget là phần lỗi được phép xảy ra trong cửa sổ SLO:

\[
ErrorBudget = 1 - SLO
\]

Với SLO availability 99,9%:

\[
ErrorBudget = 1 - 0.999 = 0.001 = 0.1\%
\]

Nếu SLO là request-based và có 10.000.000 request hợp lệ trong kỳ, số request lỗi được phép xấp xỉ:

\[
10{,}000{,}000 \times 0.001 = 10{,}000
\]

Nếu SLO là time-based availability trong 30 ngày, budget 0,1% tương đương:

\[
30 \times 24 \times 60 \times 0.001 = 43.2\ phút
\]

Hai cách tính có mẫu số khác nhau. Không chuyển 10.000 request lỗi thành 43,2 phút downtime nếu chưa chứng minh workload và cách đo tương đương.

Error budget giúp quyết định mức độ chấp nhận rủi ro phát hành. Khi budget còn nhiều, đội có thể tiếp tục thay đổi trong giới hạn quy trình; khi budget cạn hoặc burn quá nhanh, cần ưu tiên khắc phục reliability và cân nhắc hạn chế thay đổi có rủi ro.

## 3. Chọn SLI đúng với hành vi người dùng

### 3.1. Availability theo request

Định nghĩa:

\[
AvailabilitySLI =
\frac{SuccessfulEligibleRequests}
{TotalEligibleRequests}
\]

Ví dụ request được coi là thành công khi:
- Service trả kết quả đúng theo hợp đồng API.
- Không trả lỗi server-side được quy định là lỗi dịch vụ.
- Hoàn thành trong giới hạn thời gian nếu latency là một phần của định nghĩa thành công.

Phải quyết định rõ mã HTTP nào được tính là thành công. Ví dụ 2xx là thành công; 5xx là lỗi; 4xx có thể là lỗi đầu vào của client và thường không nằm trong mẫu số, nhưng một số lỗi 4xx do authorization/configuration phía service có thể là lỗi trải nghiệm. Định nghĩa phải theo hợp đồng API, không chọn status code chỉ để làm đẹp SLI.

### 3.2. Latency theo tỷ lệ request đạt ngưỡng

Đừng chỉ dùng mean latency. Trung bình có thể che khuất một nhóm request rất chậm.

Ví dụ SLO: 99% request hợp lệ hoàn thành trong dưới 300 ms:

\[
LatencySLI =
\frac{RequestsWithLatency < 300ms}
{EligibleRequests}
\]

Có thể dùng histogram buckets để tính tỷ lệ request dưới ngưỡng. Nếu chỉ lưu p95/p99, cần hiểu cách tính percentile và độ chính xác của thuật toán; không lấy trung bình các p99 từng host để suy ra p99 toàn fleet.

### 3.3. Freshness cho pipeline và telemetry

Với dữ liệu sensor, pipeline có thể vẫn ghi đều nhưng dữ liệu đã cũ do backlog. Một SLI freshness có thể là:

\[
FreshnessSLI =
\frac{EventsArrivingWithin60s}
{ExpectedEvents}
\]

Đo thời gian từ event timestamp/source timestamp tới lúc dữ liệu có thể query được. Không chỉ đo timestamp InfluxDB nhận write nếu yêu cầu nghiệp vụ quan tâm tuổi dữ liệu từ thiết bị.

### 3.4. Correctness và durability

Đối với dữ liệu quan trọng, request ghi thành công chưa đủ. Có thể đo tỷ lệ record được xác nhận ghi và đọc lại đúng, hoặc tỷ lệ phép kiểm tra đối soát không sai lệch.

Không chạy kiểm tra đọc lại quá nặng trên toàn bộ production data chỉ để tạo SLI. Dùng sampling, canary records hoặc reconciliation theo batch với chi phí có kiểm soát.

### 3.5. Phân loại workload và mẫu số

Nếu interactive API và bulk ingestion có kỳ vọng khác nhau, nên có SLO riêng. Một job batch kéo dài 20 phút không nên làm sai lệch latency SLI của API tương tác. Tương tự, request nội bộ health-check không nên chi phối availability SLI công khai nếu người dùng không phụ thuộc vào chúng.

## 4. Mô hình dữ liệu SLI trong InfluxDB

### 4.1. Đưa dữ liệu đã định nghĩa vào line protocol

Ứng dụng hoặc telemetry pipeline nên phát metric có cấu trúc ổn định. Ví dụ mỗi phút ghi một point tổng hợp cho checkout:

~~~text
http_sli,service=checkout,route=/orders,region=ap-southeast-1 good_requests=998i,total_requests=1000i,availability_ratio=0.998 1735689600000000000
~~~

Ý nghĩa:
- Measurement http_sli.
- Tags service, route, region dùng để phân nhóm/định tuyến.
- Fields good_requests, total_requests là bộ đếm trong cửa sổ.
- Field availability_ratio là tỷ lệ đã tính cho cửa sổ đó.
- Timestamp là thời điểm của bucket đo.

Nếu nhiều cửa sổ có traffic khác nhau, tính tỷ lệ từ tổng tử số/tổng mẫu số. Không lấy trung bình đơn giản các tỷ lệ từng phút khi số request mỗi phút không bằng nhau.

Ví dụ latency SLI:

~~~text
http_latency_sli,service=checkout,route=/orders le_300ms=992i,eligible_requests=1000i,latency_good_ratio=0.992 1735689600000000000
~~~

Ví dụ freshness:

~~~text
telemetry_freshness,source=plant-01 seconds_since_last_event=12.4,events_within_60s=98i,expected_events=100i 1735689600000000000
~~~

### 4.2. Chọn tag và field

Tag phù hợp:
- service, environment, region, route_template, team, status_class.
- Nhãn có tập giá trị kiểm soát và thực sự dùng để filter/group/route alert.

Field phù hợp:
- Counter, ratio, latency, duration, error count, queue lag.
- Giá trị đo thay đổi liên tục.

Không đưa request_id, trace_id, email hoặc URL đầy đủ có ID động vào tag. Những giá trị này làm series cardinality tăng nhanh. Với route, dùng route template như /orders/{id} thay vì URL /orders/849202.

### 4.3. Không trộn counter tuyệt đối với delta

Nếu ứng dụng ghi counter tích lũy từ lúc process khởi động, restart có thể làm counter reset. Khi đó cần xử lý reset đúng trước khi tính rate. Một cách đơn giản là ghi delta count theo mỗi interval; cách khác là dùng counter semantics và phép tính derivative/rate phù hợp.

Không cộng các giá trị counter tích lũy qua nhiều timestamp như thể mỗi điểm là số request mới; kết quả sẽ đếm trùng.

### 4.4. Gắn service ownership

Mỗi metric SLI nên có định danh ổn định cho service, môi trường và workload. Thêm tag team hoặc owner nếu được quản trị theo danh mục có giới hạn. Notification rule có thể dùng tag để định tuyến tới team sở hữu; runbook nên được gắn với cùng service ID.

## 5. Tính SLO và burn rate

### 5.1. Ví dụ availability 99,9% trong 30 ngày

Giả sử rolling 30 ngày có 10.000.000 request hợp lệ, trong đó 9.985.000 request thành công:

\[
AvailabilitySLI = 9{,}985{,}000 / 10{,}000{,}000 = 99.85\%
\]

SLO 99,9% cho phép tối đa 0,1% lỗi, tương đương 10.000 lỗi trong cùng số request. Thực tế có 15.000 lỗi, vượt budget 5.000 request. Budget đã bị tiêu thụ hết.

### 5.2. Burn rate

Burn rate cho biết error budget đang bị tiêu hao nhanh hơn tốc độ cho phép bao nhiêu lần:

\[
BurnRate =
\frac{ObservedErrorRatio}
{AllowedErrorRatio}
\]

Với SLO 99,9%, allowed error ratio là 0,001. Nếu error ratio thực tế là 1%:

\[
BurnRate = 0.01 / 0.001 = 10
\]

Burn rate 1 có nghĩa nếu tốc độ lỗi giữ nguyên suốt cửa sổ thì vừa hết budget vào cuối kỳ. Burn rate 10 tiêu budget nhanh gấp 10 lần tốc độ cho phép.

### 5.3. Budget consumption theo cửa sổ

Tỷ lệ budget bị tiêu thụ trong một cửa sổ:

\[
BudgetConsumed =
BurnRate \times
\frac{WindowDuration}{SLOPeriod}
\]

Ví dụ SLO 30 ngày, burn rate 14,4 trong một giờ:

\[
14.4 \times (1/720) = 0.02 = 2\%
\]

Nghĩa là chỉ trong một giờ, service đã tiêu thụ 2% error budget của kỳ 30 ngày.

### 5.4. Multi-window, multi-burn-rate

Một phương pháp phổ biến là chỉ phát page khi cả cửa sổ dài và cửa sổ ngắn đều vượt ngưỡng. Cửa sổ dài xác nhận lỗi có đủ mức tiêu hao budget; cửa sổ ngắn xác nhận sự cố vẫn đang diễn ra.

Ví dụ khởi điểm cho SLO 99,9% / 30 ngày:

| Mức xử lý | Cửa sổ dài | Cửa sổ ngắn | Burn rate | Budget tiêu thụ xấp xỉ |
| --- | --- | --- | ---: | ---: |
| Page | 1 giờ | 5 phút | 14,4x | 2% |
| Page | 6 giờ | 30 phút | 6x | 5% |
| Ticket | 3 ngày | 6 giờ | 1x | 10% |

Đây là điểm bắt đầu tham khảo, không phải ngưỡng dùng chung cho mọi service. Điều chỉnh theo traffic, độ quan trọng, lịch trực, mức nhiễu và thời gian cần để khắc phục.

### 5.5. Tách availability budget và latency budget

Nếu một request trả 200 nhưng mất 8 giây, availability có thể vẫn đạt nhưng trải nghiệm vẫn tệ. Theo dõi latency SLI riêng hoặc định nghĩa “good request” bao gồm cả status và latency.

Nếu tính cả hai vào một availability SLI, ghi rõ điều kiện: good = response_success AND latency < threshold. Không cộng hai error ratio một cách tùy tiện vì cùng một request có thể vừa lỗi vừa chậm.

## 6. Thiết kế cảnh báo theo mức ảnh hưởng

### 6.1. Cảnh báo triệu chứng và cảnh báo nguyên nhân

Cảnh báo triệu chứng cho biết người dùng đang bị ảnh hưởng:
- Availability SLI giảm.
- Latency SLI không đạt.
- Error budget burn nhanh.
- Freshness vượt giới hạn.
- Tỷ lệ dữ liệu bị từ chối hoặc không đọc lại được tăng.

Cảnh báo nguyên nhân giúp khoanh vùng:
- CPU/RAM/disk saturation.
- Queue lag, connection pool exhausted.
- WAL/compaction chậm.
- Database write/query error.
- Telegraf buffer hoặc dropped metrics tăng.

Ưu tiên page theo triệu chứng và mức ảnh hưởng. Nguyên nhân hạ tầng thường tạo ticket hoặc cảnh báo bổ sung; chỉ page trực tiếp khi có bằng chứng nó sắp gây hoặc đang gây ảnh hưởng nghiêm trọng.

### 6.2. Ma trận mức độ

| Mức | Điều kiện điển hình | Kênh và hành động |
| --- | --- | --- |
| SEV1 / Critical | Dịch vụ chính không dùng được, nhiều khách hàng bị ảnh hưởng, burn rate rất cao hoặc mất dữ liệu quan trọng | Page on-call ngay; incident commander/runbook |
| SEV2 / High | Một luồng quan trọng hoặc một region bị suy giảm đáng kể, budget đang cạn nhanh | Page đội sở hữu; điều tra trong ca trực |
| SEV3 / Warning | SLI tiến gần ngưỡng, budget tiêu hao chậm, ảnh hưởng giới hạn | Ticket hoặc kênh team; xử lý theo SLA nội bộ |
| Info | Xu hướng bất thường chưa gây tác động hoặc cảnh báo bảo trì | Dashboard, log hoặc báo cáo định kỳ |

Tên severity cần ánh xạ vào quy trình incident thực tế của tổ chức. Không page chỉ vì một metric CPU vượt 90% trong vài giây nếu người dùng vẫn nhận dịch vụ bình thường và chưa có tín hiệu nguy cơ rõ ràng.

### 6.3. Đặt điều kiện dựa trên impact

Một alert tốt trả lời được:
- Service/workload nào bị ảnh hưởng?
- Người dùng hoặc tenant nào bị ảnh hưởng?
- Phạm vi là một host, một region hay toàn hệ thống?
- SLI nào đang vi phạm?
- Burn rate và budget còn lại bao nhiêu?
- Cần page, ticket hay chỉ ghi nhận?

Alert nên có service, environment, region, severity, owner và liên kết runbook. Tránh gửi một cảnh báo chung chung như “threshold exceeded”.

### 6.4. Hysteresis và chống chập chờn

Một giá trị vừa vượt ngưỡng không nhất thiết cần mở incident. Có thể:
- Aggregate theo cửa sổ phù hợp.
- Yêu cầu nhiều lần vi phạm liên tiếp.
- Dùng ngưỡng recovery khác ngưỡng trigger (hysteresis).
- Chỉ gửi khi trạng thái đổi.
- Thêm cooldown cho các cảnh báo lặp.
- Giữ một alert active cho cùng service/region/condition thay vì tạo một alert cho mỗi host nếu impact giống nhau.

Không dùng thời gian chờ dài một cách máy móc. Một outage ngắn có thể tiêu nhiều error budget; multi-window burn-rate thường phản ánh tác động tốt hơn một bộ đếm thời lượng cố định.

## 7. Các lớp cảnh báo cần có cho dịch vụ dùng InfluxDB

### 7.1. SLI dịch vụ

Theo dõi:
- Availability request success ratio.
- Latency good-request ratio hoặc p95/p99.
- Ingest freshness và missing event.
- Correctness/reconciliation nếu dữ liệu quan trọng.
- SLO burn rate trên nhiều cửa sổ.

### 7.2. InfluxDB server

Theo dõi:
- /health và khả năng query/write thực tế.
- Write request success/reject rate.
- Query error/timeout và latency.
- Disk free, WAL/cache, compaction và storage I/O.
- Memory/RSS, CPU, restart/OOM.
- Series/table growth và metadata query.
- Backup/restore verification.

Với InfluxDB 1.x, dữ liệu self-monitoring có thể đến từ _internal, SHOW STATS, SHOW DIAGNOSTICS và endpoint /metrics. InfluxDB 1.x tạo _internal mặc định nếu bật system monitoring; retention mặc định của database này là 7 ngày. Không coi việc có _internal là đủ để giám sát chính server đang ghi dữ liệu đó.

### 7.3. Telegraf và pipeline ingest

Theo dõi:
- Agent heartbeat và thời gian kể từ metric cuối.
- Buffer usage, dropped metrics, retry và flush duration.
- Tỷ lệ input/output error.
- Số event dự kiến so với số event thực tế.
- Độ trễ giữa source timestamp và queryable timestamp.

Một deadman alert cho agent mất kết nối phải có ngoại lệ cho host đã nghỉ bảo trì hoặc sensor có lịch phát không liên tục.

### 7.4. Watcher of watchers

Pipeline alerting cũng có thể hỏng. Cần có giám sát độc lập cho:
- Check/task/trigger có chạy đúng lịch không.
- Notification endpoint có gửi thành công không.
- Alert history có trạng thái mới không.
- Token/webhook có hết hạn hoặc bị thu hồi không.
- Hệ thống nhận cảnh báo có phản hồi/ack được không.

Không dựa duy nhất vào chính InfluxDB để cảnh báo khi InfluxDB ngừng hoạt động. Dùng health check ngoài tiến trình, synthetic probe hoặc hệ thống giám sát độc lập để phát hiện server và alert pipeline cùng bị gián đoạn.

## 8. InfluxDB 2.x: checks, notification rules và endpoints

### 8.1. Luồng xử lý alert

Trong InfluxDB OSS 2.x, luồng monitoring/alerting gồm ba thành phần:

1. **Check:** query dữ liệu và gán status crit, warn, info hoặc ok.
2. **Notification rule:** đọc status, lọc theo status/tag và quyết định khi nào gửi.
3. **Notification endpoint:** kết nối tới Slack, PagerDuty hoặc HTTP webhook.

Check ghi kết quả vào measurement statuses trong system bucket _monitoring; notification được ghi vào measurement notifications trong _monitoring. Đây là pipeline riêng với chart threshold trên dashboard. https://docs.influxdata.com/influxdb/v2/monitor-alert/

### 8.2. Threshold check và deadman check

- **Threshold check:** đánh giá giá trị cao hơn/thấp hơn/nằm trong/ngoài ngưỡng.
- **Deadman check:** đặt status khi một series hoặc group không gửi dữ liệu trong thời gian quy định.

Threshold phù hợp cho disk usage, SLI ratio, queue lag hoặc error rate. Deadman phù hợp cho heartbeat, sensor và pipeline cần dữ liệu liên tục.

### 8.3. Tạo threshold check trong UI

1. Mở **Alerts > Alerts**.
2. Chọn **Create** và loại **Threshold Check**.
3. Chọn bucket, measurement, field và tag set cần giám sát.
4. Nếu cần, chọn aggregate function và interval.
5. Chọn **Submit** để preview kết quả.
6. Sang phần Configure Check, đặt Schedule Every, Offset, tags và status message.
7. Cấu hình các ngưỡng CRIT, WARN, INFO, OK.
8. Lưu check.

Offset trì hoãn lúc chạy để chờ dữ liệu đến muộn; offset phải ngắn hơn check interval. Thêm custom tags để notification rule có thể lọc theo service, team, environment hoặc region.

### 8.4. Tạo notification endpoint và rule

Tạo endpoint:
1. Mở Alerts > Alerts > Notification Endpoints.
2. Chọn HTTP, Slack hoặc PagerDuty.
3. Điền URL/webhook, credential hoặc integration key theo loại endpoint.
4. Lưu và kiểm tra endpoint history.

Tạo notification rule:
1. Mở Notification Rules.
2. Chọn Create.
3. Đặt tên và mô tả.
4. Đặt Schedule Every và Offset.
5. Chọn status, ví dụ crit, và tag filter như service=checkout.
6. Chọn endpoint.
7. Tạo rule và kiểm tra notification history.

Rule kiểm tra status được ghi bởi check; check và notification rule là hai cấu hình khác nhau. Nếu check có status crit nhưng không có rule phù hợp hoặc endpoint lỗi, người trực sẽ không nhận thông báo.

### 8.5. Flux custom check với monitor.check()

Khi cần điều kiện tùy chỉnh hoặc cần chuẩn hóa SLI trước khi đánh giá, có thể tạo Flux task dùng monitor.check().

Ví dụ metric service_sli đã được tính trước, có field availability_ratio:

~~~flux
import "influxdata/influxdb/monitor"

from(bucket: "service_metrics")
    |> range(start: -5m)
    |> filter(fn: (r) =>
        r._measurement == "service_sli" and
        r._field == "availability_ratio" and
        r.service == "checkout"
    )
    |> last()
    |> monitor.check(
        crit: (r) => r._value < 0.99,
        warn: (r) => r._value < 0.999,
        ok: (r) => r._value >= 0.999,
        messageFn: (r) =>
            "checkout availability ratio is " + string(v: r._value),
        data: {
            _check_id: "checkout-availability",
            _check_name: "Checkout availability SLI",
            _type: "threshold",
            tags: {service: "checkout"},
        },
    )
~~~

Đây là ví dụ ngưỡng minh họa. SLI được tính ở pipeline trước; monitor.check() gán _level và _message, sau đó ghi status vào _monitoring. Notification rule riêng sẽ chọn status và endpoint. Với SLO thực tế, hãy dùng burn-rate và cửa sổ đánh giá đã định nghĩa, không thay toàn bộ SLO bằng một giá trị last() duy nhất.

### 8.6. Cẩn thận với dữ liệu không có

Nếu query không trả row, threshold check có thể không tạo status mới; đừng giả định “không có dữ liệu” đồng nghĩa ok. Tạo deadman check riêng để phát hiện metric mất hẳn. Với workload có traffic theo giờ, điều chỉnh deadman duration theo lịch phát thực tế.

## 9. InfluxDB 1.x: Kapacitor và TICK stack

### 9.1. Vai trò của từng thành phần

Trong hệ TICK:
- Telegraf: thu thập và chuyển metric.
- InfluxDB: lưu trữ và query chuỗi thời gian.
- Chronograf: dashboard và giao diện quản trị/khám phá.
- Kapacitor: xử lý stream/batch, phát hiện điều kiện và gửi alert.

InfluxDB 1.x OSS có self-monitoring qua _internal, nhưng alert logic thường được triển khai bằng Kapacitor/TICKscript. Không lấy giao diện Checks/Notification Rules của InfluxDB 2.x rồi áp dụng nguyên xi vào InfluxDB 1.x.

### 9.2. TICKscript threshold alert

Ví dụ minh họa cho metric http_sli:

~~~text
var data = stream
    |from()
        .measurement('http_sli')
        .where(lambda: "service" == 'checkout')
    |window()
        .period(1m)
        .every(1m)

data
    |alert()
        .warn(lambda: "availability_ratio" < 0.999)
        .crit(lambda: "availability_ratio" < 0.99)
        .stateChangesOnly()
        .message('Checkout availability SLI is below target')
        .slack()
~~~

TICKscript trên là khung threshold minh họa. Cần cấu hình Slack handler trong kapacitor.conf hoặc thay bằng handler phù hợp. stateChangesOnly() giới hạn thông báo vào thời điểm trạng thái đổi, bao gồm lúc recovery, giúp tránh gửi một message mỗi interval trong suốt sự cố.

Với SLO burn-rate, nên tính các cửa sổ và điều kiện tương ứng trong batch/query task rồi gửi trạng thái qua alert node; không chỉ so sánh một giá trị point với target dài hạn.

### 9.3. Deadman trong Kapacitor

Deadman phát hiện throughput giảm dưới ngưỡng trong một interval. Ví dụ:

~~~text
var data = stream
    |from()
        .measurement('telegraf')
    |where(lambda: "host" == 'sensor-gateway-01')

data
    |deadman(100.0, 10s)
    |slack()
~~~

Ví dụ giả định gateway thường gửi ít nhất 100 point mỗi 10 giây. Chọn threshold theo baseline của từng workload; không áp dụng cùng một số point cho tất cả sensor hoặc host. Nếu có giờ nghỉ/bảo trì, cần điều kiện lịch hoặc filter để không phát deadman sai.

### 9.4. Alert handler và state change

Kapacitor hỗ trợ event handlers như Slack, email, PagerDuty và HTTP tùy cấu hình/phiên bản. Có thể định nghĩa handler file theo topic để quản lý route tập trung. Dùng changed() hoặc stateChangesOnly() để chỉ gửi khi trạng thái thay đổi; kiểm tra cả thông báo recovery để người trực biết sự cố đã kết thúc.

## 10. InfluxDB 3 Core/Enterprise: Processing Engine và plugins

### 10.1. Mô hình khác với InfluxDB 2.x

InfluxDB 3 Core/Enterprise có Processing Engine và hệ plugin Python. Alerting có thể được xây bằng trigger và plugin; không giả định có nguyên bộ Checks/Notification Rules/_monitoring pipeline giống InfluxDB 2.x.

Hai plugin chính trong ví dụ:
- **Threshold Deadman Checks:** kiểm tra ngưỡng và dữ liệu mất/missing, hỗ trợ scheduled trigger và data-write trigger.
- **Notifier:** nhận request thông báo và gửi tới Slack, Discord, HTTP webhook, SMS hoặc WhatsApp qua Twilio.

### 10.2. Điều kiện triển khai

Processing Engine cần được bật khi khởi chạy InfluxDB 3 Core, ví dụ với --plugin-dir. Threshold/deadman plugin cần các Python packages theo tài liệu plugin, gồm influxdata-plugin-utils và requests; notifier cần httpx, và twilio nếu gửi SMS/WhatsApp.

Ví dụ khởi chạy:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir ~/.plugins
~~~

Đường dẫn plugin, cách cài package và cấu hình object store phụ thuộc deployment. Kiểm tra phiên bản Core/Enterprise đang chạy và tài liệu plugin tương ứng.

### 10.3. Scheduled threshold/deadman trigger

Ví dụ trigger chạy mỗi 10 phút, kiểm tra measurement cpu, trung bình temp theo cửa sổ và đồng thời phát hiện dữ liệu mất:

~~~bash
influxdb3 create trigger \
  --database mydb \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "every:10m" \
  --trigger-arguments "measurement=cpu,senders=slack,field_aggregation_values=temp:avg@>=30-ERROR,window=10min,trigger_count=3,deadman_check=true,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  threshold_scheduler

influxdb3 enable trigger --database mydb threshold_scheduler
~~~

trigger_count=3 yêu cầu số lần vi phạm liên tiếp theo logic plugin trước khi alert. Với deadman, số lần được tính theo các lần scheduled run không có dữ liệu. Điều chỉnh window, interval, lịch chạy và trigger_count sao cho khớp cadence ingest; nếu check chạy nhanh hơn tốc độ phát sensor, sẽ tạo false positive.

### 10.4. Data-write trigger

Nếu cần đánh giá field ngay khi dữ liệu được ghi, plugin hỗ trợ trigger all_tables:

~~~bash
influxdb3 create trigger \
  --database mydb \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "all_tables" \
  --trigger-arguments "measurement=cpu,field_conditions=temp>30-WARN:status==ok-INFO,senders=slack,trigger_count=2,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  threshold_datawrite

influxdb3 enable trigger --database mydb threshold_datawrite
~~~

Data-write trigger phù hợp threshold gần realtime. Với SLO theo rolling window, cần aggregation/burn-rate theo thời gian; một row vượt ngưỡng đơn lẻ không thay thế phép tính error budget.

### 10.5. Notifier plugin

Notifier là HTTP trigger riêng. Ví dụ đăng ký endpoint:

~~~bash
influxdb3 create trigger \
  --database mydb \
  --path "gh:influxdata/notifier/notifier_plugin.py" \
  --trigger-spec "request:notify" \
  notification_trigger

influxdb3 enable trigger --database mydb notification_trigger
~~~

Sau khi bật, plugin cung cấp endpoint /api/v3/engine/notify trên processing engine port. Ví dụ gửi Slack:

~~~bash
curl -X POST http://localhost:8181/api/v3/engine/notify \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "notification_text": "[SEV1] Checkout availability SLO is burning rapidly",
    "senders_config": {
      "slack": {
        "slack_webhook_url": "'"$SLACK_WEBHOOK_URL"'"
      }
    }
  }'
~~~

Giữ token và webhook trong secret store/environment; không ghi credential vào TICKscript, file cấu hình commit hoặc log. Notifier có retry với exponential backoff, nhưng vẫn cần theo dõi log và xác minh endpoint nhận message.

### 10.6. Trigger logs và vận hành

Kiểm tra log của Processing Engine trong system table của database theo schema/version hiện hành, ví dụ:

~~~sql
SELECT *
FROM system.processing_engine_logs
WHERE trigger_name = 'threshold_scheduler'
ORDER BY event_time DESC
LIMIT 50;
~~~

Nếu tên cột khác ở bản phát hành đang dùng, xem schema system table bằng query trước khi viết dashboard/log alert. Không chỉ nhìn việc trigger đã được enable; cần xác nhận nó thực sự chạy, đọc được dữ liệu và gửi notification thành công.

## 11. Routing, grouping và giảm alert fatigue

### 11.1. Một incident, một cảnh báo có ngữ cảnh

Nếu 200 host cùng lỗi do một database endpoint, tạo 200 page riêng sẽ khiến người trực bỏ sót nguyên nhân chung. Group alert theo:
- Service và environment.
- Region/cluster.
- SLI hoặc symptom.
- Incident/correlation key.
- Owner/team.

Giữ danh sách host/tenant bị ảnh hưởng trong payload hoặc dashboard drill-down, nhưng chỉ page một incident đại diện nếu hành động khắc phục giống nhau.

### 11.2. Deduplication và suppression

- Dùng fingerprint ổn định theo service/condition/region.
- Gộp alert trùng trong một khoảng thời gian.
- Suppress alert phụ thuộc khi alert cấp cao hơn đã active.
- Không gửi lại mỗi evaluation nếu state chưa đổi.
- Gửi recovery event khi điều kiện trở lại bình thường.
- Có cooldown nhưng vẫn gửi lại nếu sự cố tái diễn sau một khoảng đủ dài.

Không suppress cảnh báo độc lập có tác động khác nhau chỉ vì chúng cùng xuất hiện lúc một incident lớn.

### 11.3. Page hay ticket?

Page khi:
- Người dùng đang bị ảnh hưởng đáng kể.
- Burn rate cho thấy budget sẽ cạn nhanh.
- Có hành động khẩn cấp mà người trực có thể thực hiện.

Ticket khi:
- Budget bị tiêu hao chậm nhưng có xu hướng kéo dài.
- Một capacity risk cần xử lý trong giờ làm việc.
- Metric hạ tầng bất thường nhưng chưa gây suy giảm SLI.

Dashboard/info khi:
- Chỉ số biến động trong giới hạn chấp nhận.
- Sự kiện bảo trì đã được lên lịch.
- Chưa cần con người hành động.

### 11.4. Nội dung alert bắt buộc

Một alert tốt nên có:
- Tên service, môi trường, region và severity.
- SLI/SLO bị ảnh hưởng.
- Giá trị hiện tại, target và cửa sổ đo.
- Burn rate và phần budget đã dùng/còn lại nếu có.
- Thời điểm bắt đầu, lần cập nhật gần nhất.
- Dashboard và runbook.
- Owner và hành động đầu tiên.

## 12. Runbook và phản ứng theo mức ảnh hưởng

### 12.1. SEV1

1. Xác nhận synthetic check và SLI có cùng cho thấy outage.
2. Xác định phạm vi: toàn bộ service, region, tenant hay một route.
3. Kiểm tra deployment/config change gần nhất.
4. Kiểm tra dependency và database health.
5. Chọn rollback, failover, disable feature hoặc giảm tải theo runbook.
6. Cập nhật incident channel và trạng thái khách hàng theo quy trình.
7. Sau recovery, xác minh SLI và error budget trở lại ổn định.

### 12.2. SEV2

1. Xác định workload/region cụ thể.
2. Kiểm tra latency, error rate và traffic volume.
3. So sánh host/zone và dependency.
4. Điều chỉnh capacity hoặc traffic routing theo quy trình.
5. Mở ticket follow-up nếu nguyên nhân không thể xử lý ngay.

### 12.3. SEV3

1. Xác định xu hướng SLI/budget theo ngày.
2. Kiểm tra cardinality, disk growth, queue lag hoặc agent buffer.
3. Lập kế hoạch capacity/schema/config change.
4. Theo dõi sau khi triển khai và đóng ticket khi metric ổn định.

### 12.4. Sau incident

- Ghi lại thời gian phát hiện, acknowledge, mitigation và recovery.
- Đối chiếu error budget thực tế.
- Xác định alert nào thiếu, trùng hoặc quá nhạy.
- Bổ sung test để tái hiện symptom.
- Cập nhật runbook, owner và dashboard.
- Điều chỉnh SLI/SLO chỉ qua quy trình review; không hạ target để che một incident vừa xảy ra.

## 13. Bài lab: SLO availability cho API checkout

### 13.1. Yêu cầu

API checkout có:
- 10.000.000 request hợp lệ trong rolling 30 ngày.
- SLO availability 99,9%.
- SLI latency: 99% request dưới 300 ms.
- Cần page khi error budget burn nhanh và tạo ticket khi burn chậm nhưng kéo dài.
- Telegraf/ứng dụng ghi metric tổng hợp theo phút vào bucket service_metrics.

### 13.2. Chuẩn hóa metric

Ứng dụng phát point mỗi phút:

~~~text
http_sli,service=checkout,route=/orders,region=ap-southeast-1 good_requests=998i,total_requests=1000i,availability_ratio=0.998 1735689600000000000
http_latency_sli,service=checkout,route=/orders le_300ms=992i,eligible_requests=1000i,latency_good_ratio=0.992 1735689600000000000
~~~

Kiểm tra:
- good_requests không lớn hơn total_requests.
- availability_ratio = good_requests / total_requests.
- le_300ms không lớn hơn eligible_requests.
- Metric có timestamp đúng bucket và không ghi trùng delta.
- service, route, region là tag có cardinality được kiểm soát.

### 13.3. Tính budget

Budget availability:
- Allowed error ratio: 0,001.
- Với 10 triệu request, cho phép 10.000 request lỗi.
- Nếu có 15.000 lỗi, vượt budget 5.000 request.

Nếu error ratio hiện tại là 1%:
- Burn rate = 0,01 / 0,001 = 10x.
- Trong 6 giờ, mức tiêu budget lý thuyết = 10 × 6/720 = 8,33%.

### 13.4. Tạo alert trong InfluxDB 2.x

1. Tạo threshold/custom check trên availability_ratio.
2. Tạo check thứ hai cho latency_good_ratio.
3. Tạo deadman check cho metric http_sli nếu API cần phát metric liên tục.
4. Tạo notification endpoint Slack/PagerDuty/HTTP.
5. Tạo notification rule cho crit với tag service=checkout.
6. Tạo rule warn route tới ticket hoặc team channel.
7. Dùng custom task để tính rolling burn rate trên cửa sổ 1h, 5m, 6h, 30m, 3d và 6h tương ứng.
8. Chỉ page khi cả cửa sổ dài và ngắn vượt burn threshold đã chọn.
9. Kiểm tra status/notification history.

### 13.5. Kiểm thử tình huống

- Bình thường: availability 99,99%, không có page.
- Suy giảm nhẹ: availability 99,85% trong một khoảng ngắn, tạo warning theo chính sách.
- Suy giảm mạnh: error ratio 1,44% kéo dài qua cửa sổ 1h và 5m, thỏa burn 14,4x cho SLO 99,9%; page.
- Không có metric: deadman check phát cảnh báo pipeline/telemetry.
- Recovery: SLI trở lại ngưỡng và alert chuyển về OK; thông báo recovery được gửi.

Không dùng ví dụ này làm ngưỡng production nếu service có traffic thấp hoặc phân bố request khác. Khi request volume quá nhỏ, một lỗi có thể làm ratio dao động mạnh; hãy đặt minimum sample count hoặc kết hợp synthetic probe.

### 13.6. Tiêu chí nghiệm thu

- [ ] SLI có tử số, mẫu số, đơn vị và điều kiện loại trừ.
- [ ] SLO có target và cửa sổ đo rõ.
- [ ] Error budget được tính đúng.
- [ ] Burn rate được tính từ error ratio chia allowed error ratio.
- [ ] Alert có long window và short window khi dùng multi-window.
- [ ] Page/ticket được định tuyến tới đúng owner.
- [ ] Alert có runbook và dashboard link.
- [ ] Deadman kiểm tra missing telemetry riêng.
- [ ] Đã thử threshold breach, recovery, no-data và endpoint failure.
- [ ] Có watcher độc lập kiểm tra alert pipeline.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| CPU cao nhưng không có user impact | Alert theo nguyên nhân thay vì SLI | Dùng CPU làm diagnostic; chỉ page khi có symptom/budget impact |
| Availability SLI luôn 100% dù API lỗi | Mẫu số hoặc status classification sai | Kiểm tra request denominator và mapping status |
| SLI nhảy mạnh ở traffic thấp | Sample size quá nhỏ | Minimum request count, rolling window hoặc synthetic probe |
| Average latency tốt nhưng user phàn nàn | Tail latency bị che | Dùng histogram/threshold good-request ratio hoặc percentile phù hợp |
| Không có alert khi Telegraf ngừng gửi | Không có deadman check | Tạo heartbeat/missing-data alert riêng |
| Notification rule không gửi | Không có status phù hợp, tag filter sai hoặc endpoint lỗi | Kiểm tra status history, rule schedule và endpoint history |
| Alert gửi lặp mỗi phút | Không dedup hoặc state-change notification | Group theo fingerprint, dùng state-change/cooldown |
| Một sự cố tạo hàng trăm page | Không group theo service/region/incident | Group alert và giữ chi tiết host trong payload |
| Alert quá trễ | Check interval/offset dài hoặc query range sai | Đo end-to-end detection latency; chỉnh cadence theo ingest |
| False deadman khi sensor nghỉ | Không tính lịch phát hoặc bảo trì | Đặt lịch, filter maintenance và duration theo cadence |
| Burn rate sai | Lấy mean các ratio thay vì tổng good/total | Cộng tử số và mẫu số rồi mới chia |
| Không thấy alert khi InfluxDB ngừng | Alert pipeline phụ thuộc cùng InfluxDB | Dùng watcher độc lập/synthetic probe |
| InfluxDB 3 trigger không chạy | Processing Engine/plugin/dependency chưa bật | Kiểm tra plugin-dir, packages, trigger enabled và processing logs |
| InfluxDB 3 notification thất bại | Notifier chưa bật hoặc secret/webhook sai | Kiểm tra request endpoint, token, sender config và logs |

## 15. Checklist đưa SLO alerting vào production

- [ ] SLI đo hành vi người dùng, không chỉ metric hạ tầng.
- [ ] SLO được thống nhất với product/service owner.
- [ ] Định nghĩa rõ eligible request và exclusions.
- [ ] Tính ratio từ tổng numerator/denominator.
- [ ] Có latency/freshness/correctness SLI nếu nghiệp vụ cần.
- [ ] Có rolling window và error budget được công bố.
- [ ] Có burn-rate alerts cho tiêu hao nhanh và chậm.
- [ ] Severity phản ánh mức ảnh hưởng và tốc độ tiêu budget.
- [ ] Page chỉ khi có hành động cần người trực.
- [ ] Có ticket cho vấn đề kéo dài nhưng không cần đánh thức trực.
- [ ] Alert được group/dedup và có recovery.
- [ ] Endpoint/token/webhook được bảo vệ và kiểm thử.
- [ ] Có runbook, owner, dashboard và incident link.
- [ ] Deadman phát hiện mất telemetry.
- [ ] Có watcher độc lập cho InfluxDB và notification pipeline.
- [ ] Đã diễn tập alert, endpoint failure và service outage.
- [ ] Review SLO/budget định kỳ và sau incident.

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt SLI/SLO

“99,9% request hợp lệ thành công trong rolling 30 ngày” là SLI hay SLO?

**Đáp án:** Đây là SLO; SLI là tỷ lệ request thành công được đo bằng dữ liệu thực tế.

### Bài 2 — Error budget

SLO 99,9% có error budget bao nhiêu?

**Đáp án:** 0,1% lỗi trong cửa sổ SLO.

### Bài 3 — Request budget

Có 2.000.000 request hợp lệ trong kỳ và SLO 99,9%. Số request lỗi được phép là bao nhiêu?

**Đáp án:** 2.000.000 × 0,001 = 2.000 request.

### Bài 4 — Burn rate

SLO 99,9%, error ratio thực tế 0,5%. Burn rate là bao nhiêu?

**Đáp án:** 0,005 / 0,001 = 5x.

### Bài 5 — Tính ratio có trọng số

Bucket A có 10 request và 100% tốt; bucket B có 1.000 request và 99% tốt. Vì sao không lấy trung bình 100% và 99%?

**Đáp án:** Hai bucket có mẫu số khác nhau. Phải cộng good requests và total requests rồi chia để có ratio có trọng số.

### Bài 6 — Threshold và deadman

Threshold check và deadman check khác nhau thế nào?

**Đáp án:** Threshold đánh giá giá trị vượt/ngang ngưỡng; deadman phát hiện series/group không gửi dữ liệu trong thời gian quy định.

### Bài 7 — InfluxDB 2.x pipeline

Ba thành phần chính trong pipeline alert của InfluxDB 2.x là gì?

**Đáp án:** Check, notification rule và notification endpoint.

### Bài 8 — InfluxDB 1.x

Thành phần nào trong TICK stack thường thực thi alert logic cho InfluxDB 1.x?

**Đáp án:** Kapacitor, thông qua TICKscript/AlertNode và event handlers.

### Bài 9 — InfluxDB 3 Core

Plugin threshold/deadman của InfluxDB 3 cần thành phần nào được bật?

**Đáp án:** Processing Engine và plugin runtime/dependencies cần thiết.

### Bài 10 — Page hay ticket

Một burn rate thấp nhưng kéo dài, chưa cần hành động ngay trong vài phút. Nên dùng page hay ticket?

**Đáp án:** Thường là ticket theo chính sách; page dành cho tác động đang diễn ra và cần người trực hành động khẩn cấp.

### Bài 11 — CPU alert

CPU 95% nhưng availability, latency và freshness đều đạt SLO. Có nên tự động page không?

**Đáp án:** Không nhất thiết. Theo dõi CPU như tín hiệu nguyên nhân/capacity; page khi có impact hoặc nguy cơ rõ ràng theo chính sách.

### Bài 12 — Watcher of watchers

Vì sao cần giám sát alert pipeline từ bên ngoài InfluxDB?

**Đáp án:** Nếu InfluxDB hoặc notification pipeline ngừng, chính hệ thống đó có thể không gửi được cảnh báo. Cần watcher độc lập.

## 17. Ghi nhớ

- SLI là phép đo chất lượng; SLO là target trên SLI trong cửa sổ xác định; SLA là cam kết với khách hàng.
- Error budget bằng 1 - SLO; burn rate bằng observed error ratio chia allowed error ratio.
- Tính availability/latency theo eligible requests và mẫu số rõ ràng.
- Cộng numerator và denominator trước khi chia; không trung bình các ratio không cùng trọng số.
- Cảnh báo nên ưu tiên symptom và error-budget burn; CPU/RAM là tín hiệu chẩn đoán.
- Multi-window, multi-burn-rate giúp phát hiện nhanh mà giảm cảnh báo khi sự cố đã kết thúc.
- InfluxDB 2.x dùng checks, notification rules và endpoints; status được lưu trong _monitoring.
- InfluxDB 1.x thường dùng Kapacitor/TICKscript cho alerting.
- InfluxDB 3 Core/Enterprise dùng Processing Engine triggers/plugins; threshold/deadman và notifier là các plugin riêng.
- Deadman kiểm tra missing telemetry; threshold kiểm tra giá trị.
- Grouping, deduplication, state-change, recovery, runbook và watcher độc lập là phần thiết yếu của vận hành.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v2 — Monitor data and send alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/)
2. [InfluxDB OSS v2 — Create checks: threshold, deadman, schedule và status](https://docs.influxdata.com/influxdb/v2/monitor-alert/checks/create/)
3. [InfluxDB OSS v2 — Create notification rules](https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/create/)
4. [InfluxDB OSS v2 — Notification endpoints](https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-endpoints/)
5. [Flux — monitor.check(): custom status và _monitoring](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/)
6. [Flux — monitor.deadman(): detect groups that stop reporting](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/monitor/deadman/)
7. [InfluxDB 1 OSS — Monitor InfluxDB and the TICK stack](https://docs.influxdata.com/influxdb/v1/administration/monitor/)
8. [Kapacitor — AlertNode, stateChangesOnly and deadman](https://docs.influxdata.com/kapacitor/v1/nodes/alert_node/)
9. [Kapacitor — Slack event handler](https://docs.influxdata.com/kapacitor/v1/reference/event_handlers/slack/)
10. [InfluxDB 3 Core — Threshold Deadman Checks plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/threshold-deadman-checks/)
11. [InfluxDB 3 Core — Notifier plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/notifier/)
12. [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/)
13. [Google SRE Workbook — Alerting on SLOs and multi-window burn rates](https://sre.google/workbook/alerting-on-slos/)
14. [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)

*Các bước UI/checks và Flux monitor.check() trong bài áp dụng cho InfluxDB OSS 2.x/Cloud TSM theo tài liệu tương ứng. InfluxDB 1.x dùng Kapacitor/TICK stack; InfluxDB 3 Core/Enterprise dùng Processing Engine plugins/triggers và có cấu hình khác. Các burn-rate window là giá trị tham khảo từ Google SRE Workbook, cần điều chỉnh theo traffic, SLO period và chính sách trực của từng service. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
