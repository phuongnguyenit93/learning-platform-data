# Đo thời gian phát hiện và xác nhận theo từng loại sự cố

Một cảnh báo có thể firing rất nhanh sau khi metric vượt ngưỡng nhưng vẫn phát hiện tác động khách hàng muộn. Một page có thể được gửi đúng lúc nhưng nằm trong hàng đợi notification, hoặc đã tới thiết bị trực mà chưa có ai nhận trách nhiệm. Nếu chỉ đo một con số chung như MTTD hay MTTA, đội vận hành khó biết cần cải thiện rule, đường truyền hay quy trình trực.

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo cần phản ánh sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, thời gian phát hiện và xác nhận phải được đo theo từng loại sự cố, với mốc bắt đầu và kết thúc được định nghĩa rõ. Một sự cố availability, latency, saturation hay dependency có dấu hiệu khởi phát khác nhau; nếu dùng cùng một cách xác định thời điểm bắt đầu, số liệu giữa các nhóm sẽ không thể so sánh công bằng.

Sau bài học này, người học có thể:

- Phân biệt thời gian phát hiện, gửi thông báo, giao nhận, acknowledge, xác nhận sự cố, bắt đầu giảm thiểu và phục hồi.
- Xác định mốc thời gian bắt đầu phù hợp cho từng loại sự cố.
- Thiết kế event timeline có timestamp, nguồn dữ liệu và định danh để tính chỉ số đáng tin cậy.
- Đặt mục tiêu phát hiện và xác nhận theo severity, SLO và tác động khách hàng.
- Phân tích median, percentile, tỷ lệ đạt mục tiêu và các trường hợp chưa được acknowledge.
- Dùng kết quả đo để cải thiện ngưỡng, grouping, routing, runbook và năng lực đội trực.

## 1. Định nghĩa rõ các khoảng thời gian

Một incident có nhiều mốc. Cần giữ chúng tách biệt để xác định nút thắt nằm ở khâu quan sát, đánh giá rule, chuyển notification hay phản ứng của con người.

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| **Time to Detect (TTD/MTTD)** | `first_valid_detection_at - impact_started_at` | Thời gian từ lúc tác động bắt đầu đến lúc hệ thống phát hiện hợp lệ |
| **Alert Evaluation Delay** | `alert_fired_at - first_signal_observed_at` | Thời gian từ khi có tín hiệu quan sát đến khi rule chuyển sang firing |
| **Notification Delivery Time** | `notification_delivered_at - alert_fired_at` | Thời gian chuyển alert tới receiver hoặc thiết bị nhận |
| **Time to Acknowledge (TTA/MTTA)** | `acknowledged_at - notification_delivered_at` | Thời gian từ khi page được giao nhận tới khi một người trực nhận trách nhiệm |
| **Time to Confirm** | `incident_confirmed_at - acknowledged_at` | Thời gian từ acknowledge đến khi người xử lý xác nhận loại sự cố, phạm vi và tác động |
| **Time to Mitigate** | `mitigation_started_at - impact_started_at` | Thời gian từ lúc tác động bắt đầu đến hành động đầu tiên làm giảm ảnh hưởng |
| **Time to Restore** | `customer_impact_ended_at - impact_started_at` | Thời gian từ lúc tác động bắt đầu đến khi khách hàng hết bị ảnh hưởng |
| **Time to Resolve** | `incident_resolved_at - impact_started_at` | Thời gian đến khi incident được xác minh và đóng theo quy trình |

Các tổ chức có thể dùng tên MTTD/MTTA khác nhau. Trong bài học này, TTD tính đến lần phát hiện hợp lệ đầu tiên; TTA tính từ lúc notification được giao nhận tới lúc có người nhận trách nhiệm. Nếu hệ thống không có delivery receipt, có thể dùng thời điểm gửi làm mốc thay thế, nhưng phải đánh dấu đây là proxy và không trộn với số liệu có delivery receipt.

`Acknowledge` không chỉ là mở email, xem dashboard hoặc nhấn nút bất kỳ. Nó phải thể hiện một người hoặc một vai trò trực đã nhận trách nhiệm xử lý. `Confirm` là bước triage xác nhận tín hiệu là sự cố thực, xác định loại, phạm vi và mức độ ảnh hưởng. Hai mốc này khác nhau: người trực có thể acknowledge một page trong vài giây nhưng cần thêm thời gian để xác định đây là lỗi ứng dụng hay dependency.

Không dùng `incident_created_at` làm mốc bắt đầu tác động nếu sự cố đã tồn tại trước đó. Thời điểm tạo incident phụ thuộc quy trình; thời điểm tác động bắt đầu phải dựa trên bằng chứng từ SLI, synthetic check, telemetry hoặc dữ liệu nghiệp vụ.

## 2. Xác định mốc bắt đầu theo loại sự cố

Mốc `impact_started_at` phải phản ánh lúc dịch vụ hoặc khách hàng bắt đầu chịu ảnh hưởng. Có thể lưu thêm `cause_started_at` để theo dõi thời điểm nguyên nhân kỹ thuật xuất hiện. Hai mốc không phải lúc nào cũng trùng nhau: một node có thể bắt đầu thiếu tài nguyên trước khi latency của API vượt SLO.

| Loại sự cố | Mốc bắt đầu tác động nên dùng | Tín hiệu phát hiện phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Availability | Request đủ điều kiện đầu tiên thất bại kéo dài hoặc synthetic journey không hoàn tất theo tiêu chí | Availability SLI, probe, health check, tỷ lệ request thành công | Phân biệt một probe lỗi đơn lẻ với vi phạm có ý nghĩa theo cửa sổ và số mẫu |
| Error rate | Thời điểm đầu tiên cửa sổ đánh giá hợp lệ vượt ngưỡng lỗi đã định | Error ratio, SLO burn rate, mã lỗi theo service/region | Lưu request volume; tỷ lệ cao trên vài request không tương đương sự cố ở tải lớn |
| Latency | Thời điểm đầu tiên SLI latency vượt mục tiêu theo cửa sổ đã thống nhất | Histogram, p95/p99, synthetic transaction | Dùng đúng percentile, loại request và hành trình nghiệp vụ; không so metric khác định nghĩa |
| Saturation/capacity | Lưu riêng thời điểm tài nguyên bắt đầu vượt ngưỡng rủi ro và thời điểm dịch vụ bắt đầu bị ảnh hưởng | CPU throttling, memory pressure, disk forecast, connection pool, queue age | Capacity warning có thể xuất hiện trước impact; không tính nó là thời điểm khách hàng bị ảnh hưởng nếu chưa có bằng chứng |
| Dependency failure | Thời điểm dịch vụ phụ thuộc bắt đầu bị ảnh hưởng, đồng thời lưu thời điểm dependency gặp lỗi | Timeout, connection error, dependency SLI, trace và error budget | Một dependency unhealthy chưa chắc đã gây impact nếu có cache, retry hoặc failover hoạt động |
| Region/network impairment | Thời điểm request hoặc hành trình tại vùng bắt đầu thất bại hay suy giảm | SLI theo region, synthetic probe, edge/network telemetry | Không dùng thời điểm network alert firing thay cho thời điểm khách hàng bị ảnh hưởng nếu có độ trễ |
| Queue/backlog | Thời điểm tuổi message hoặc thời gian xử lý vượt mục tiêu nghiệp vụ | Queue age, consumer lag, throughput, deadline miss | Queue depth có thể tăng hợp lệ; tuổi message hoặc SLA thường phản ánh impact tốt hơn |
| Telemetry/alert pipeline | Thời điểm hệ thống bỏ lỡ heartbeat, scrape hoặc delivery heartbeat theo chính sách | Freshness, missing samples, queue delivery, receiver probe | Đây là sự cố quan sát/đường cảnh báo; đo riêng với sự cố dịch vụ mà nó có thể che khuất |

Với mỗi loại, ghi nguồn xác định mốc bắt đầu và mức tin cậy. Nếu không thể biết chính xác impact onset, dùng mốc gần nhất có bằng chứng, gắn `start_time_quality` như `measured`, `estimated` hoặc `unknown`, và không trình bày ước lượng như thời gian chính xác.

## 3. Xác định mốc acknowledge và confirm

Đường xử lý thường đi qua nhiều hệ thống: rule evaluator, Alertmanager hoặc nền tảng alert, contact point, nhà cung cấp notification, thiết bị của người trực và hệ thống incident. Cần lưu timestamp ở các bước để không quy toàn bộ độ trễ cho người trực.

Một quy ước hữu ích:

1. `alert_fired_at`: rule chuyển trạng thái sang firing.
2. `notification_sent_at`: hệ thống bắt đầu gửi notification tới receiver.
3. `notification_delivered_at`: receiver hoặc nhà cung cấp xác nhận đã giao notification tới đích được hỗ trợ.
4. `acknowledged_at`: người trực nhận trách nhiệm qua thao tác acknowledge được xác thực.
5. `incident_confirmed_at`: người xử lý xác nhận incident là thật, phân loại và xác định phạm vi ban đầu.
6. `owner_assigned_at`: incident có owner chịu trách nhiệm chính, nếu hệ thống quản lý riêng mốc này.

Nếu notification provider chỉ trả HTTP 2xx khi nhận yêu cầu gửi, không coi đó là bằng chứng người trực đã nhận được page. Đặt tên chính xác là `provider_accepted_at` hoặc `notification_accepted_at`. Chỉ dùng `notification_delivered_at` khi có receipt đủ tin cậy theo khả năng của kênh.

Nếu một incident nhận nhiều alert, tính TTD theo tín hiệu hợp lệ đầu tiên gắn với impact và giữ danh sách các alert thành viên. TTA nên đo cho page/công việc cần người nhận trách nhiệm; không cộng nhiều lần acknowledge từ cùng một incident thành nhiều sự cố độc lập. Nếu nhiều đội phải phản ứng song song, có thể đo thêm TTA theo từng assignment/team.

## 4. Phân loại incident nhất quán

Để so sánh theo loại, taxonomy phải có định nghĩa và quy tắc gán nhãn ổn định. Không để người đóng incident tùy ý chọn loại dựa trên alert name nếu nguyên nhân và impact khác nhau.

Một incident có thể có:

- `primary_type`: loại tác động chính, ví dụ `availability`, `latency`, `error_rate`, `saturation`, `dependency`, `region`, `queue`, `telemetry`.
- `cause_type`: nguyên nhân kỹ thuật đã xác nhận, ví dụ `network`, `database`, `deployment`, `capacity`, `configuration`.
- `severity`: mức độ theo tác động và thời gian phản ứng cần thiết, không chỉ theo loại metric.
- `affected_services`, `regions`, `journeys` và `customer_scope` đã được tổng hợp an toàn.
- `detection_source`: rule, synthetic probe, user report, support ticket hoặc hệ thống khác.

Ví dụ, database timeout có thể là `cause_type=database`, nhưng nếu khách hàng không thể thanh toán thì `primary_type=availability` hoặc `error_rate` tùy taxonomy. Giữ cả hai giúp phân tích chất lượng phát hiện tác động và khả năng phát hiện nguyên nhân mà không trộn hai mục tiêu.

## 5. Thiết kế event timeline có thể kiểm toán

Một bản ghi timeline nên giữ định danh, timestamp nguồn, timestamp nhận, actor và nguồn dữ liệu. Ví dụ schema dưới đây chỉ minh họa các trường quan trọng:

```yaml
incident_id: INC-4821
primary_type: availability
cause_type: database
severity: page
service: checkout
region: region-a
time_quality:
  impact_started_at: measured
  cause_started_at: measured
timeline:
  cause_started_at: "2026-12-01T09:10:00Z"
  impact_started_at: "2026-12-01T09:12:00Z"
  first_signal_observed_at: "2026-12-01T09:12:10Z"
  alert_fired_at: "2026-12-01T09:14:30Z"
  notification_sent_at: "2026-12-01T09:14:32Z"
  notification_delivered_at: "2026-12-01T09:14:40Z"
  acknowledged_at: "2026-12-01T09:17:10Z"
  incident_confirmed_at: "2026-12-01T09:19:00Z"
  mitigation_started_at: "2026-12-01T09:22:00Z"
  customer_impact_ended_at: "2026-12-01T09:38:00Z"
  incident_resolved_at: "2026-12-01T09:45:00Z"
```

Trong hệ thống thật, không ghi đè timeline khi trạng thái thay đổi. Lưu event bất biến hoặc audit history để có thể tái tạo thứ tự sự kiện. Mỗi event nên có `event_id`, `incident_id`, `source`, `actor`, `occurred_at`, `recorded_at` và `correlation_id` nếu cần nối qua nhiều hệ thống.

`occurred_at` là thời điểm sự kiện thực sự xảy ra theo nguồn; `recorded_at` là lúc hệ thống nhận hoặc lưu sự kiện. Chênh lệch giữa hai mốc cho biết độ trễ ingest. Nếu chỉ lưu một timestamp, không thể phân biệt sự cố phát hiện muộn với telemetry đến muộn.

## 6. Chuẩn hóa đồng hồ và chất lượng timestamp

Đo thời gian giữa nhiều hệ thống chỉ đáng tin khi đồng hồ được đồng bộ. Dùng UTC và đồng bộ thời gian qua cơ chế được tổ chức hỗ trợ như NTP. Trong một tiến trình, monotonic clock phù hợp để đo duration vì không bị nhảy khi đồng hồ hệ thống được điều chỉnh; khi ghi event liên hệ thống, vẫn cần wall-clock timestamp UTC.

Các kiểm tra chất lượng nên có:

- Timestamp không nằm trong tương lai quá dung sai cho phép.
- `acknowledged_at` không trước `notification_delivered_at` trong cùng timeline, trừ khi event đến muộn và có giải thích.
- `impact_started_at` không sau `customer_impact_ended_at`.
- Event có `occurred_at` và `recorded_at` để phát hiện ingest delay.
- Clock skew theo nguồn được đo hoặc đánh dấu; không âm thầm sửa dữ liệu gốc.
- Event trùng được deduplicate bằng ID ổn định nhưng vẫn lưu dấu vết retry nếu cần.

Nếu timestamp sai thứ tự do clock skew, đánh dấu bản ghi không đủ chất lượng hoặc hiệu chỉnh bằng quy tắc đã ghi nhận. Không tự động clamp duration âm thành zero vì thao tác đó che lỗi đồng hồ và làm số liệu có vẻ tốt hơn thực tế.

## 7. Đặt mục tiêu riêng theo loại sự cố và severity

Không có một ngưỡng TTD/TTA phù hợp cho mọi loại incident. Mục tiêu phải dựa trên mức độ ảnh hưởng, SLO, error budget, tốc độ lan rộng, thời gian còn lại trước khi hậu quả nghiêm trọng và khả năng phản ứng của đội.

| Loại sự cố | Mục tiêu phát hiện cần ưu tiên | Mục tiêu acknowledge cần ưu tiên | Cơ sở thiết lập |
|---|---|---|---|
| Availability page | Phát hiện nhanh khi hành trình quan trọng thất bại | Có người nhận trách nhiệm ngay theo lịch trực | SLO availability, mức critical của hành trình, blast radius |
| Error-rate/SLO burn | Phát hiện theo burn rate và cửa sổ ngắn/dài | Page theo mức tiêu thụ error budget | Error budget, traffic volume, thời gian phản ứng cần thiết |
| Latency | Phát hiện vi phạm p95/p99 có ý nghĩa với khách hàng | Ưu tiên theo journey và mức độ suy giảm | Latency SLO, loại request, mức ảnh hưởng theo vùng |
| Saturation/capacity | Cảnh báo sớm trước khi capacity ảnh hưởng dịch vụ; tách warning khỏi page impact | Warning có thể theo ticket; page khi tác động hoặc rủi ro tức thời cao | Thời gian cạn tài nguyên, tốc độ tăng tải, khả năng mở rộng |
| Dependency/region | Phát hiện nguyên nhân và impact theo từng vùng | Điều phối đúng đội sở hữu dependency và đội dịch vụ | Dependency map, failover, số dịch vụ/khách hàng bị ảnh hưởng |
| Queue/backlog | Phát hiện khi age/lag đe dọa SLA nghiệp vụ | Giao đúng đội xử lý consumer hoặc dependency | Deadline, message age, throughput và thời gian drain |
| Telemetry/alert delivery | Phát hiện mất khả năng quan sát hoặc chuyển page | Escalate tới đội platform/observability theo chính sách | Freshness SLO, delivery SLO và phương án giám sát độc lập |

Với từng tổ hợp `primary_type` và `severity`, định nghĩa target TTD, notification delay và TTA. Có thể có nhiều cấp: warning tạo ticket trong thời gian làm việc; page yêu cầu acknowledge theo lịch trực; critical incident có escalation nhanh hơn. Không gán target chỉ vì một con số dễ nhớ; hãy ghi lý do và kiểm chứng bằng lịch sử sự cố.

## 8. Ví dụ tính TTD, TTA và thời gian xác nhận

Giả sử incident `INC-4821` là lỗi availability của checkout tại `region-a`. Timeline cho biết:

| Mốc | Thời điểm UTC |
|---|---|
| Tác động khách hàng bắt đầu | 09:12:00 |
| Tín hiệu đầu tiên được quan sát | 09:12:10 |
| Alert firing | 09:14:30 |
| Notification được giao nhận | 09:14:40 |
| On-call acknowledge | 09:17:10 |
| Incident được xác nhận | 09:19:00 |
| Bắt đầu mitigation | 09:22:00 |
| Tác động khách hàng kết thúc | 09:38:00 |
| Incident resolved sau xác minh | 09:45:00 |

Từ các mốc này:

- TTD = 09:14:30 − 09:12:00 = **2 phút 30 giây**.
- Alert evaluation delay = 09:14:30 − 09:12:10 = **2 phút 20 giây**.
- Notification delivery time = 09:14:40 − 09:14:30 = **10 giây**.
- TTA = 09:17:10 − 09:14:40 = **2 phút 30 giây**.
- Time to confirm = 09:19:00 − 09:17:10 = **1 phút 50 giây**.
- Time to mitigate = 09:22:00 − 09:12:00 = **10 phút**.
- Time to restore = 09:38:00 − 09:12:00 = **26 phút**.
- Time to resolve = 09:45:00 − 09:12:00 = **33 phút**.

Ví dụ cho thấy alert phát hiện trong 2 phút 30 giây nhưng đội trực cần thêm 2 phút 30 giây để acknowledge. Nếu mục tiêu TTD đạt mà TTA không đạt, ưu tiên xem lịch trực, escalation, kênh nhận và quy trình xác nhận. Nếu TTA đạt mà time to restore dài, cần xem chất lượng runbook, quyền thao tác, dependency và khả năng mitigation.

## 9. Đo phân phối, không chỉ báo cáo trung bình

Thời gian sự cố thường có phân phối lệch: nhiều sự cố được phát hiện nhanh nhưng một số ít kéo dài rất lâu. Trung bình có thể bị chi phối bởi ngoại lệ và che khuất trải nghiệm phổ biến.

Nên báo cáo theo từng `primary_type`, `severity`, service, region và thời gian:

- **P50/median:** trải nghiệm điển hình.
- **P90 hoặc P95:** phần đuôi chậm, thường phản ánh các trường hợp khó phát hiện hoặc khó acknowledge.
- **Tỷ lệ đạt target:** số incident đạt TTD/TTA mục tiêu chia cho số incident đủ điều kiện.
- **Số lượng mẫu:** số incident được dùng để tính; tránh diễn giải percentile khi mẫu quá nhỏ.
- **Số chưa acknowledge:** page hết hạn hoặc escalation mà chưa có người nhận phải được hiển thị riêng, không bị loại khỏi mẫu.

Ví dụ bảng review theo loại sự cố:

| Loại | Số incident | TTD P50 | TTD P95 | TTA P50 | TTA P95 | Tỷ lệ đạt target |
|---|---:|---:|---:|---:|---:|---:|
| Availability | 18 | 2,4 phút | 8,2 phút | 1,8 phút | 6,5 phút | 94% |
| Error rate | 24 | 3,1 phút | 11 phút | 2,0 phút | 9,0 phút | 88% |
| Latency | 12 | 5,5 phút | 18 phút | 2,6 phút | 12 phút | 83% |
| Saturation | 9 | 14 phút | 42 phút | 8 phút | 31 phút | 78% |

Các số trong bảng là dữ liệu minh họa, không phải benchmark hoặc cam kết chung. Khi mẫu ít, hiển thị số lượng và khoảng thời gian quan sát; tránh kết luận một đội kém chỉ từ một percentile của vài incident.

Không gộp mọi loại sự cố thành một MTTA toàn module rồi xếp hạng đội. Sự cố capacity có thể được phát hiện sớm hơn vì có forecast; sự cố availability đột ngột có thể có cửa sổ phát hiện ngắn hơn. Hãy so sánh các nhóm có định nghĩa, severity và phạm vi tương đương.

## 10. Xử lý incident chưa acknowledge và dữ liệu bị kiểm duyệt

Một page chưa được acknowledge không có TTA hoàn chỉnh. Không loại bỏ nó khỏi phép tính vì điều đó làm MTTA trông tốt giả tạo. Ghi trạng thái `unacknowledged`, thời điểm escalation, timeout và kết quả cuối cùng. Khi báo cáo, nêu tỷ lệ chưa acknowledge và thời gian chờ đến mốc kết thúc cửa sổ báo cáo.

Với incident vẫn đang mở, TTD có thể đã biết nhưng time to restore/time to resolve chưa hoàn tất. Đây là dữ liệu censored/right-censored. Không gán duration bằng thời điểm hiện tại rồi coi như thời gian hoàn tất; báo riêng incident đang mở và thời gian đã trôi qua. Khi tính percentile hoàn tất, ghi rõ chỉ dùng incident đã kết thúc và theo dõi riêng nhóm chưa kết thúc.

Nếu alert không được giao nhận vì provider lỗi, TTA của con người chưa bắt đầu theo định nghĩa delivery-based. Báo riêng notification delivery failure và thời gian từ send tới provider receipt/timeout. Không coi lỗi chuyển page là lỗi phản ứng của on-call.

## 11. Tránh các sai lệch thường gặp

- **Bắt đầu đồng hồ ở thời điểm incident được tạo:** làm TTD ngắn giả nếu incident được mở muộn. Dùng impact onset có bằng chứng.
- **Dùng alert firing thay cho impact onset:** không thấy rule phát hiện trễ. Lưu riêng cả hai mốc.
- **Dùng provider HTTP 2xx làm acknowledge:** request được nhận bởi nhà cung cấp không chứng minh người trực đã nhận trách nhiệm.
- **Tính mỗi alert thành một incident:** một sự cố có thể phát nhiều alert do grouping hoặc nhiều tầng; cần correlation và incident ID.
- **Bỏ các page không ai nhận:** làm MTTA đẹp giả; báo rõ timeout/unacknowledged.
- **Gộp warning và page:** hai kênh có kỳ vọng phản ứng khác nhau; phân tầng severity.
- **Không tách loại sự cố:** một metric tổng hợp che khuất nhóm có TTD/TTA kém.
- **Bỏ qua clock skew và ingest delay:** làm duration âm hoặc sai thứ tự; giữ timestamp nguồn và timestamp nhận.
- **Chỉ tối ưu thời gian:** page nhanh nhưng sai người, sai severity hoặc tạo nhiễu vẫn là chất lượng cảnh báo kém.

## 12. Tạo dashboard và báo cáo theo loại sự cố

Dashboard review nên cho phép lọc theo `primary_type`, `cause_type`, `severity`, service, region, owner team, detection source và khoảng thời gian. Mỗi biểu đồ tổng hợp cần dẫn tới danh sách incident để người xem kiểm tra mẫu, timeline và ngoại lệ.

Các biểu đồ hữu ích:

- Phân phối TTD P50/P90/P95 theo loại và severity.
- Phân phối TTA và tỷ lệ page chưa acknowledge theo đội trực.
- Notification delivery delay và tỷ lệ delivery failure theo receiver/provider.
- Time to confirm và time to mitigate theo cause type.
- Time to restore và tỷ lệ incident phục hồi trong mục tiêu SLO.
- Số incident theo loại, vùng và detection source.
- Tỷ lệ incident có `impact_started_at` đo được so với ước lượng/không rõ.

Khi so sánh theo thời gian, dùng cùng định nghĩa, bộ lọc và cửa sổ. Đánh dấu thay đổi taxonomy, alert rule, lịch trực hoặc provider để giải thích bước nhảy trong số liệu. Nếu thay đổi cách gán `primary_type`, không nối chuỗi lịch sử như thể định nghĩa không đổi.

## 13. Chuyển số liệu thành cải tiến

TTD dài có thể do thiếu SLI, ngưỡng quá cao, cửa sổ `for` quá dài, thiếu synthetic check, metric scrape chậm hoặc vùng không có telemetry. TTA dài có thể do routing sai, lịch trực không cập nhật, notification không tới thiết bị, escalation thiếu người dự phòng hoặc thông điệp không đủ rõ để nhận diện mức độ khẩn cấp. Time to confirm dài có thể do runbook thiếu, dashboard không có dữ liệu phân tách hoặc incident thiếu owner điều phối.

Trong buổi review, chọn một số incident có TTD/TTA ở đuôi phân phối và truy lại timeline. Hỏi:

1. Tín hiệu đầu tiên xuất hiện khi nào và có thể phát hiện impact sớm hơn không?
2. Rule có đủ nhạy nhưng không tạo false page trong dữ liệu bình thường không?
3. Alert có tới đúng receiver, có receipt và có escalation khi không acknowledge không?
4. Nội dung page có nêu service, region, severity, SLO và runbook không?
5. Người trực có quyền và thông tin để xác nhận, mitigation và chuyển owner không?
6. Sự cố phục hồi khi nào theo SLI/SLO, và alert/incident có đóng đúng lúc không?

Mỗi cải tiến cần có owner, hạn xử lý và cách đo lại. Ví dụ, nếu TTA P95 của dependency page dài vì receiver route tới đội không trực, sửa lịch/route rồi kiểm tra lại bằng test notification. Nếu TTD latency dài vì chỉ đo metric toàn vùng, bổ sung SLI theo journey/region và replay fixture trước khi đưa rule mới vào production.

Không đặt mục tiêu giảm MTTA bằng cách yêu cầu người trực acknowledge mọi page mà chưa đọc hoặc chưa nhận trách nhiệm. Điều đó làm số liệu tốt hơn nhưng không cải thiện phản ứng. Acknowledge phải có ý nghĩa vận hành; xác nhận giả hoặc tự động acknowledge để dừng escalation cần được phát hiện và phân biệt với con người nhận xử lý.

## 14. Kiểm thử toàn tuyến các mốc thời gian

Tạo scenario có ground truth và timestamp kỳ vọng cho từng loại. Chạy trong staging hoặc receiver thử nghiệm để kiểm tra mốc thời gian từ tín hiệu tới phản ứng.

| Kịch bản | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Availability đột ngột | Impact onset, first signal, firing và page delivery | TTD và delivery delay nằm trong mục tiêu của severity |
| Error rate tăng dần | Cửa sổ đánh giá, volume guard, burn rate | Mốc impact và alert firing được ghi đúng; không page vì volume quá thấp |
| Latency theo vùng | SLI theo region/journey và routing | Đúng vùng phát hiện và đúng owner nhận page |
| Saturation chưa impact | Warning/forecast và impact SLI | Ghi nhận cảnh báo capacity sớm; không gán nhầm impact onset |
| Dependency lỗi có cache/failover | Cause onset so với customer impact onset | Có thể ghi nhận nguyên nhân mà không tạo incident impact sai khi khách hàng chưa bị ảnh hưởng |
| Queue phục hồi chậm | Alert resolved, backlog drain và stable window | Không đóng incident trước khi queue/SLA phục hồi |
| Không có acknowledge | Page hết timeout và escalation | Ghi `unacknowledged`, không bỏ khỏi báo cáo |
| Notification provider chậm/lỗi | Sent, accepted, delivered hoặc timeout | Phân biệt delivery delay với TTA của con người |
| Clock skew | occurred_at và recorded_at không nhất quán | Phát hiện timestamp lỗi; không tạo duration âm âm thầm |
| Một incident có nhiều alert | Correlation và deduplication | Một incident, nhiều event; TTD/TTA không bị đếm lặp |

Với test, lưu phiên bản rule, route, fixture, receiver và thời điểm chạy. Không gửi page test tới lịch trực production. Nếu mô phỏng thời gian, ghi rõ dùng wall clock hay simulated clock và bảo đảm evaluator nhận đủ sample cho `for`, scrape interval và `group_wait`.

## 15. Checklist chất lượng phép đo

- [ ] Định nghĩa impact onset theo từng loại sự cố và lưu riêng cause onset.
- [ ] Có mốc alert firing, notification sent/accepted/delivered, acknowledge và confirm.
- [ ] Acknowledge thể hiện người nhận trách nhiệm, không phải chỉ mở hoặc đọc notification.
- [ ] Có timestamp UTC, nguồn, actor, event ID và recorded time.
- [ ] Phân biệt delivery failure với thời gian phản ứng của on-call.
- [ ] Phân loại incident theo impact, cause, severity, service và region.
- [ ] Báo cáo P50/P90/P95, tỷ lệ đạt target, số lượng mẫu và unacknowledged.
- [ ] Incident đang mở và chưa acknowledge không bị loại bỏ hoặc gán thời gian hoàn tất giả.
- [ ] Mục tiêu được thiết lập theo SLO, severity và khả năng phản ứng của đội.
- [ ] Có test cho từng loại sự cố, phục hồi, retry, clock skew và nhiều alert trong một incident.
- [ ] Dashboard dẫn tới timeline và bằng chứng gốc để điều tra ngoại lệ.
- [ ] Mỗi cải tiến có owner, hạn và cách đo lại.

## 16. Tiêu chí hoàn thành

Hệ thống đo TTD và TTA đạt yêu cầu khi mỗi loại sự cố có mốc impact onset và tiêu chí phát hiện được định nghĩa; notification delivery, acknowledge và confirm được ghi riêng; timestamp có nguồn và chất lượng; kết quả được phân tích theo severity/service/region bằng percentile và tỷ lệ đạt mục tiêu; incident chưa acknowledge hoặc chưa phục hồi vẫn được phản ánh trung thực; và số liệu được dùng để cải thiện rule, routing, runbook cùng quy trình trực.

Đo đúng từng khoảng thời gian giúp đội biết cần cải thiện ở đâu. Phát hiện nhanh hơn đòi hỏi tín hiệu và rule tốt; acknowledge nhanh hơn đòi hỏi routing, kênh nhận và ownership rõ; xác nhận nhanh hơn đòi hỏi ngữ cảnh, dashboard và runbook đủ dùng. Khi các mốc này được giữ riêng và phân tích theo loại sự cố, việc cải tiến cảnh báo dựa trên bằng chứng thay vì một con số tổng hợp khó giải thích.
