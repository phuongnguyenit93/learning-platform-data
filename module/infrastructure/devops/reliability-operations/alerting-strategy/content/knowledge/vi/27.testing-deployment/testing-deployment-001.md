# Xây dựng bộ dữ liệu kiểm thử cho bình thường, lỗi và phục hồi

Một quy tắc cảnh báo có thể chạy đúng cú pháp nhưng vẫn thất bại khi vận hành: ngưỡng quá nhạy với dao động bình thường, phát hiện lỗi quá muộn, tiếp tục page sau khi dịch vụ đã phục hồi hoặc bỏ sót tác động ở một vùng. Kiểm thử bằng một vài giá trị tự tạo không đủ để phát hiện các vấn đề này. Cần có bộ dữ liệu đại diện cho trạng thái bình thường, các dạng lỗi và quá trình phục hồi, kèm nhãn kỳ vọng để kiểm tra toàn bộ đường truyền cảnh báo.

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo phải dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Bộ dữ liệu kiểm thử vì vậy cần thể hiện được cả metric kỹ thuật lẫn tác động dịch vụ, thời điểm bắt đầu/kết thúc sự cố, vùng bị ảnh hưởng, trạng thái alert và hành động dự kiến. Một bộ dữ liệu tốt giúp trả lời: rule có phát hiện đúng lúc không, có báo nhầm trong điều kiện bình thường không, có gửi tới đúng đội không, và có ngừng page khi tín hiệu đã phục hồi không?

Sau bài học này, người học có thể:

- Thiết kế schema thống nhất cho metric sample, alert event và ground truth của sự cố.
- Tạo các tập dữ liệu bình thường, lỗi, phục hồi và dữ liệu biên có thể tái lập.
- Mô phỏng nhiều dạng lỗi về availability, latency, error rate, saturation, telemetry và dependency.
- Kiểm tra grouping, deduplication, inhibition, routing và vòng đời firing/resolved.
- Đánh giá false positive, false negative, detection delay, recovery delay và độ chính xác định tuyến.
- Quản lý fixture an toàn, không chứa dữ liệu khách hàng hoặc bí mật thật.

## 1. Xác định mục tiêu và phạm vi kiểm thử

Trước khi tạo dữ liệu, xác định bộ dữ liệu sẽ kiểm tra điều gì. Không nên bắt đầu bằng việc sinh hàng triệu dòng metric rồi mới tìm cách dùng chúng. Mỗi kịch bản phải gắn với một câu hỏi vận hành và một kết quả mong đợi.

| Mục tiêu | Câu hỏi kiểm thử | Kết quả cần quan sát |
|---|---|---|
| Phát hiện trạng thái bất thường | Khi SLI vi phạm ngưỡng hoặc SLO burn nhanh, alert có firing không? | Đúng alert, severity, owner và thời điểm |
| Không báo nhầm | Khi tải tăng hợp lệ hoặc metric dao động bình thường, alert có giữ trạng thái bình thường không? | Không phát page ngoài chính sách |
| Phát hiện đúng phạm vi | Lỗi chỉ xảy ra ở một region hoặc service, nhãn có giữ đúng phạm vi không? | Không gộp nhầm vùng/dịch vụ |
| Giảm nhiễu | Nhiều event cùng nguyên nhân có được group hoặc deduplicate đúng không? | Một notification phù hợp, vẫn giữ đủ event thành viên |
| Inhibition an toàn | Alert hệ quả có bị ức chế đúng phạm vi và alert impact vẫn được gửi không? | Target đúng bị suppression; tín hiệu cần hành động vẫn tới owner |
| Phục hồi | Khi metric trở lại bình thường, alert có resolved và incident có được xác minh không? | Không page kéo dài; trạng thái chuyển đúng |
| Đường truyền | Webhook, receiver và incident integration có xử lý retry/lỗi không? | Không mất event, không tạo bản ghi trùng |

Phạm vi kiểm thử nên được ghi lại cùng phiên bản rule, cấu hình Alertmanager, dashboard, service catalog và phiên bản dữ liệu. Nếu một rule thay đổi, cần biết kết quả nào thuộc phiên bản nào để so sánh có ý nghĩa.

## 2. Xây schema dữ liệu kiểm thử thống nhất

Một bộ dữ liệu thường có ba lớp: chuỗi metric theo thời gian, event do hệ thống phát ra và nhãn ground truth do người xây kịch bản xác định. Không gộp ba lớp thành một cột `expected_alert` duy nhất, vì như vậy khó phân biệt dữ liệu đầu vào với kết quả mà hệ thống cần tạo ra.

### 2.1. Metric sample

Mỗi sample nên có tối thiểu các trường:

| Trường | Ý nghĩa |
|---|---|
| `timestamp` | Thời điểm quan sát theo UTC, ISO 8601; cần nhất quán độ chính xác giữa các sample |
| `service` | Dịch vụ được đo |
| `environment` | Môi trường, ví dụ `staging` hoặc `production-sim` |
| `region` | Vùng phát sinh hoặc phục vụ request |
| `metric` | Tên metric chuẩn |
| `value` | Giá trị số của sample |
| `unit` | Đơn vị như `requests/s`, `seconds`, `percent`, `count` |
| `scenario_id` | Kịch bản sinh sample để truy ngược nguồn dữ liệu |
| `phase` | `normal`, `fault`, `recovery` hoặc `edge` |

Giữ label ổn định và có cardinality hợp lý. Không dùng `request_id`, email, user ID hoặc timestamp làm label. Nếu cần chi tiết theo request để minh họa, dùng dữ liệu giả lập trong log fixture riêng và không đưa vào khóa nhóm alert.

### 2.2. Alert event

Event đầu vào hoặc event kỳ vọng nên có định danh và trạng thái rõ:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | ID duy nhất, ổn định qua các lần retry của cùng event |
| `alert_fingerprint` | Định danh alert theo bộ nhãn |
| `alertname` | Tên rule |
| `status` | `firing` hoặc `resolved` |
| `severity` | Mức độ như `warning` hoặc `page` |
| `service`, `environment`, `region`, `owner_team` | Ngữ cảnh định tuyến |
| `starts_at`, `ends_at` | Thời điểm alert bắt đầu và kết thúc nếu có |
| `group_key` | Khóa gom notification nếu hệ thống có sử dụng |
| `incident_id` | ID incident liên kết, nếu đã tạo hoặc tìm thấy incident |

### 2.3. Ground truth của kịch bản

Ground truth mô tả điều thực sự xảy ra trong dữ liệu mô phỏng, độc lập với output của rule:

- `scenario_id`, mô tả và mức độ nghiêm trọng.
- `fault_start`, `fault_end`, `recovery_start`, nếu kịch bản có phục hồi theo pha.
- `affected_services`, `regions`, `journeys` hoặc dependency liên quan.
- `expected_alerts`, `forbidden_alerts` và `expected_routes`.
- `expected_incident` hoặc lý do không cần tạo incident.
- `expected_suppression`, bao gồm target được phép ức chế và target bắt buộc tiếp tục gửi.
- `expected_recovery_window`, khoảng thời gian cần quan sát trước khi xác nhận ổn định.

Nhãn ground truth không được tạo từ kết quả của chính rule đang kiểm thử. Nếu lấy output rule làm nhãn đúng, bộ kiểm thử sẽ chỉ xác nhận lại hành vi cũ và không phát hiện false negative.

## 3. Phân chia dữ liệu theo trạng thái

Bộ dữ liệu tối thiểu phải có cả bình thường, lỗi và phục hồi. Trong thực tế, cần bổ sung dữ liệu biên, dữ liệu thiếu và các tình huống kết hợp.

| Nhóm | Nội dung | Mục đích |
|---|---|---|
| Bình thường (`normal`) | Tải thấp/cao hợp lệ, dao động, giờ cao điểm, batch, deploy bình thường | Kiểm tra alert không firing ngoài ý muốn |
| Lỗi (`fault`) | Error rate tăng, latency cao, saturation, dependency lỗi, vùng mất kết nối | Kiểm tra phát hiện, severity và routing |
| Phục hồi (`recovery`) | Metric giảm dần, service healthy trở lại, backlog được xử lý, failover hoàn tất | Kiểm tra resolved, thời gian phục hồi và tránh page kéo dài |
| Biên (`edge`) | Volume rất thấp, spike ngắn, metric bằng 0, mất sample, counter reset | Kiểm tra guard và hành vi khi dữ liệu không hoàn hảo |
| Tương tác (`combined`) | Deploy cùng lúc với tải cao, lỗi dependency kèm failover, hai lỗi độc lập | Kiểm tra grouping, correlation và inhibition |

Không chia tập chỉ theo số lượng sample. Một triệu sample bình thường và một sample lỗi không tạo ra phép thử hữu ích cho alert quan trọng. Hãy cân bằng theo kịch bản và theo loại quyết định cần kiểm chứng. Với sự cố hiếm nhưng nghiêm trọng, chủ động tạo fixture có kiểm soát để bao phủ điều kiện kích hoạt.

## 4. Tạo chuỗi bình thường đủ đa dạng

Dữ liệu bình thường phải thể hiện biến động thực tế. Nếu chỉ tạo một đường thẳng ổn định, gần như mọi rule đều có vẻ hoạt động tốt nhưng sẽ báo nhầm khi gặp traffic thật.

Các dạng nên có:

- Tải thấp, trung bình và cao nhưng vẫn nằm trong capacity.
- Chu kỳ theo giờ hoặc ngày trong tuần.
- Spike ngắn do batch, cache warm-up hoặc traffic burst hợp lệ.
- Thay đổi traffic giữa các vùng do định tuyến bình thường.
- Deploy thành công có restart ngắn nhưng không gây vi phạm SLO.
- Tỷ lệ lỗi thấp nằm trong error budget.
- Metric dao động quanh ngưỡng nhưng không vi phạm đủ thời gian.
- Volume thấp khiến tỷ lệ phần trăm dao động, nhưng số mẫu chưa đủ để page.

Ví dụ chuỗi request rate và error ratio bình thường theo thời gian:

| Thời điểm UTC | Request rate (req/s) | Error ratio | Phase | Kỳ vọng |
|---|---:|---:|---|---|
| 09:00 | 120 | 0,10% | normal | Không page |
| 09:05 | 145 | 0,12% | normal | Không page |
| 09:10 | 310 | 0,18% | normal-burst | Không page nếu burst nằm trong giới hạn |
| 09:15 | 170 | 0,11% | normal | Không page |
| 09:20 | 90 | 0,20% | normal-low-volume | Áp dụng volume guard |

Không dùng bảng nhỏ này để xác định ngưỡng production. Nó chỉ minh họa cấu trúc và kỳ vọng. Bộ fixture thực tế cần đủ sample để bao phủ cửa sổ `rate()`, `for`, scrape interval và thời gian chờ notification.

## 5. Tạo dữ liệu lỗi theo dạng tác động

Không nên chỉ tạo một kịch bản “CPU cao”. Cảnh báo cần phản ánh nhiều dạng lỗi vì mỗi loại có dấu hiệu, độ trễ và hành động khác nhau.

| Dạng lỗi | Dữ liệu cần tạo | Alert kỳ vọng |
|---|---|---|
| Availability giảm | Request thất bại, health check lỗi, synthetic journey không hoàn tất | Availability/SLO burn hoặc endpoint unavailable |
| Error rate tăng | Counter 5xx tăng, tỷ lệ lỗi theo vùng/service vượt mục tiêu | High error ratio, SLO burn |
| Latency tăng | Histogram buckets hoặc quantile tăng theo cửa sổ | Latency/SLO alert |
| Saturation | CPU, memory, connection pool, queue hoặc disk tiến gần giới hạn | Capacity/saturation warning hoặc page theo tác động |
| Dependency failure | Timeout, connection refused, DNS failure, replication lag | Dependency alert và impact alert tương ứng |
| Region impairment | Một vùng mất mạng hoặc nhận traffic lỗi; vùng khác vẫn khỏe | Alert đúng region; không gộp hoặc ức chế chéo vùng |
| Data/telemetry loss | Metric mất sample, scrape lỗi, timestamp cũ | Alert pipeline/observability; không kết luận service healthy |
| Stuck workload | Queue không giảm, worker heartbeat dừng, job quá deadline | Alert stuck/lag theo chính sách |

Mỗi kịch bản nên xác định điều kiện bắt đầu, mức tăng/giảm, độ dài, vùng bị ảnh hưởng, metric liên quan và hành động có thể thực hiện. Có cả lỗi đột ngột và lỗi tăng dần; một rule có thể phát hiện tốt dạng này nhưng bỏ sót dạng kia.

## 6. Mô phỏng quá trình phục hồi, không chỉ trạng thái khỏe trở lại

Phục hồi không phải một điểm duy nhất khi metric chạm ngưỡng bình thường. Một dịch vụ có thể hết lỗi mới nhưng vẫn còn backlog, retry storm, latency cao hoặc capacity chưa được trả lại. Bộ dữ liệu cần mô tả quá trình phục hồi qua các pha:

1. **Mitigation bắt đầu:** traffic được chuyển hướng, rollback được thực hiện hoặc dependency được khôi phục.
2. **Triệu chứng chính giảm:** error rate và latency bắt đầu đi xuống.
3. **Backlog được xử lý:** queue depth và tuổi message giảm; worker bắt kịp tải.
4. **Ổn định:** SLI/SLO nằm trong giới hạn qua cửa sổ xác minh.
5. **Hoàn tất:** alert resolved, incident được đóng theo tiêu chí, task theo sau được ghi nhận.

Ví dụ, sau khi database được khôi phục, API error ratio có thể giảm ngay nhưng queue vẫn cao trong 20 phút. Nếu alert queue backlog tự resolved quá sớm hoặc incident đóng ngay khi database healthy, đội trực có thể bỏ sót phần tác động còn lại. Hãy tạo dữ liệu mà metric chính phục hồi trước, metric phụ phục hồi sau, để kiểm tra logic resolve và điều kiện đóng incident.

| Thời điểm UTC | Error ratio | Queue depth | Database health | Phase | Kỳ vọng |
|---|---:|---:|---|---|---|
| 10:00 | 12% | 8.000 | unhealthy | fault | Page impact và dependency |
| 10:05 | 7% | 9.500 | recovering | mitigation | Incident vẫn mở |
| 10:10 | 0,8% | 7.000 | healthy | recovery | Alert lỗi có thể resolved theo rule; theo dõi backlog |
| 10:20 | 0,2% | 2.000 | healthy | recovery | Chưa đóng nếu queue còn vi phạm ngưỡng |
| 10:30 | 0,1% | 100 | healthy | stable | Bắt đầu/xác nhận cửa sổ ổn định |

Thời gian và ngưỡng trong ví dụ là giả định. Trong bộ dữ liệu thật, chọn recovery window theo SLO, đặc tính queue, thời gian xử lý và yêu cầu nghiệp vụ.

## 7. Tạo fixture tái lập bằng JSONL và YAML

Fixture nhỏ có thể lưu bằng JSON Lines (mỗi dòng một event) hoặc YAML. JSONL tiện cho replay tuần tự; YAML tiện mô tả scenario và kỳ vọng. Giữ dữ liệu đầu vào tách khỏi expected output để test có thể phát hiện rule sai.

Ví dụ một scenario YAML:

```yaml
scenario_id: checkout-region-a-error-spike
description: Error rate tăng tại một vùng rồi phục hồi sau rollback
service: checkout
environment: staging
region: region-a
timeline:
  start: "2026-12-01T09:00:00Z"
  fault_start: "2026-12-01T09:10:00Z"
  mitigation_start: "2026-12-01T09:20:00Z"
  recovery_start: "2026-12-01T09:25:00Z"
  stable_at: "2026-12-01T09:40:00Z"
expected:
  alerts:
    - name: CheckoutHighHttp5xxRatio
      first_firing_by: "2026-12-01T09:17:00Z"
      severity: page
      owner_team: team-checkout
    - name: CheckoutHighHttp5xxRatio
      status: resolved
      after: "2026-12-01T09:25:00Z"
  forbidden_alerts:
    - UnrelatedRegionUnavailable
  incident:
    required: true
    close_after_stable: true
    stable_window_minutes: 10
```

Ví dụ event JSONL (mỗi object là một dòng độc lập):

```jsonl
{"timestamp":"2026-12-01T09:00:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.001,"unit":"ratio","phase":"normal"}
{"timestamp":"2026-12-01T09:10:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.12,"unit":"ratio","phase":"fault"}
{"timestamp":"2026-12-01T09:20:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.07,"unit":"ratio","phase":"mitigation"}
{"timestamp":"2026-12-01T09:30:00Z","scenario_id":"checkout-region-a-error-spike","service":"checkout","environment":"staging","region":"region-a","metric":"http_error_ratio","value":0.002,"unit":"ratio","phase":"recovery"}
```

Các timestamp, tên service và giá trị trên chỉ dùng cho kiểm thử. Không trộn fixture staging với metric production hoặc gửi chúng tới receiver của lịch trực thật.

## 8. Bao phủ grouping, deduplication và inhibition

Một bộ dữ liệu kiểm thử cảnh báo phải có tình huống nhiều alert cùng xuất hiện. Nếu chỉ test từng rule riêng, không thể biết hệ thống xử lý nhiễu như thế nào khi một sự cố tạo ra nhiều triệu chứng.

| Kịch bản | Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|---|
| Webhook retry | Cùng `event_id` được gửi nhiều lần | Chỉ một event logic và không tạo incident/page trùng |
| Nhiều pod cùng lỗi một dependency | Nhiều fingerprint có cùng service, region, dependency | Group notification; giữ từng fingerprint trong incident |
| Nguyên nhân và hệ quả | Alert dependency unavailable cùng probe failures | Inhibition chỉ target hệ quả đúng phạm vi |
| Impact cùng lúc với nguyên nhân | SLO burn và dependency alert cùng firing | Impact alert vẫn được gửi tới owner dịch vụ |
| Hai vùng khác nhau | Region A lỗi, region B khỏe hoặc có lỗi độc lập | Không suppression hoặc grouping chéo vùng |
| Source resolved, target còn firing | Nguyên nhân đã phục hồi nhưng triệu chứng vẫn tồn tại | Target được thông báo lại theo chính sách và tiếp tục theo dõi |
| Silence hết hạn | Alert vẫn firing sau maintenance window | Notification quay lại route bình thường |

Trong fixture cần có cả `expected_suppressed` và `expected_not_suppressed`. Đừng chỉ xác nhận số notification giảm. Hãy kiểm tra event bị ức chế vẫn được lưu, alert impact vẫn được gửi và lý do suppression có thể truy xuất.

## 9. Thiết kế ma trận kịch bản có chủ đích

Ma trận giúp nhận biết khoảng trống bao phủ trước khi chạy test. Có thể bắt đầu bằng các chiều sau:

| Chiều dữ liệu | Giá trị nên có |
|---|---|
| Phase | normal, fault, mitigation, recovery, stable |
| Severity | info, warning, page |
| Region | một vùng, nhiều vùng, vùng failover |
| Traffic | thấp, bình thường, cao, burst hợp lệ |
| Failure mode | spike, sustained, gradual, intermittent, dependency, telemetry loss |
| Data quality | đầy đủ, missing, stale, reset, out-of-order |
| Alert interaction | độc lập, duplicate, grouped, inhibited, silenced |
| Delivery | thành công, retry, timeout, receiver unavailable |
| Recovery | nhanh, chậm, không hoàn toàn, tái phát |

Không nhất thiết tạo tích Descartes của mọi giá trị vì số lượng tổ hợp sẽ tăng rất nhanh. Dùng phân tích rủi ro để chọn tổ hợp quan trọng, thêm pairwise coverage cho các chiều tương tác và giữ riêng các kịch bản có hậu quả cao như mất một vùng, SLO burn nhanh hoặc telemetry pipeline mất dữ liệu.

Mỗi scenario nên có ID ổn định, mô tả ngắn, mục tiêu test, seed nếu có dữ liệu sinh ngẫu nhiên, thời gian mô phỏng, phiên bản rule/config và expected outcome. Với dữ liệu tổng hợp ngẫu nhiên, cố định seed để kết quả có thể tái lập.

## 10. Gắn ground truth và chấm kết quả

Để đánh giá alert, cần ghép output thực tế với ground truth theo alert name, service, region, khoảng thời gian và mức độ nghiêm trọng. Không chỉ so khớp tên alert; cùng một alert có thể firing ở hai vùng hoặc nhiều lần trong một scenario.

Các khái niệm cơ bản:

- **True positive (TP):** cảnh báo được phát khi ground truth xác nhận điều kiện cần cảnh báo.
- **False positive (FP):** cảnh báo phát trong tình huống bình thường hoặc không cần hành động theo chính sách.
- **False negative (FN):** điều kiện cần cảnh báo xảy ra nhưng hệ thống không phát alert phù hợp trong thời hạn yêu cầu.
- **True negative (TN):** tình huống không cần cảnh báo và hệ thống không phát alert tương ứng.

Các chỉ số có thể tính:

\[
Precision = \frac{TP}{TP+FP}, \qquad Recall = \frac{TP}{TP+FN}
\]

Precision cao cho biết phần lớn alert phát ra là có lý do; recall cao cho biết ít tình huống cần cảnh báo bị bỏ sót. Với page, không tối ưu precision bằng cách hy sinh recall của sự cố nghiêm trọng. Cần phân tích riêng theo severity và loại scenario.

Ngoài precision/recall, đo:

- **Detection delay:** `first_firing_at - fault_start`.
- **Notification delay:** `notification_delivered_at - first_firing_at`.
- **Recovery delay:** `resolved_at - recovery_start` hoặc so với mốc stable theo định nghĩa test.
- **Duplicate notification rate:** số notification lặp cho cùng một hành động/incident.
- **Routing accuracy:** tỷ lệ alert tới đúng owner/receiver.
- **Suppression error:** số alert đáng lẽ phải gửi nhưng bị inhibition/silence/grouping che mất.

Định nghĩa rõ cách ghép một alert với một sự cố, khoảng dung sai thời gian và cách xử lý alert lặp. Nếu không, cùng một incident có thể bị tính thành nhiều TP hoặc FP tùy cách đếm.

## 11. Kiểm tra trạng thái firing, resolved và incident

Alert rule, notification và incident có vòng đời khác nhau. Bộ dữ liệu phải kiểm tra từng lớp:

1. Điều kiện metric vượt ngưỡng và duy trì đủ lâu thì alert chuyển `firing`.
2. Alert được gửi tới receiver đúng theo severity, owner, environment và region.
3. Event retry không tạo thêm alert/incident logic trùng.
4. Khi metric trở lại bình thường, alert chuyển `resolved` theo rule và chính sách giữ trạng thái.
5. Incident chỉ đóng khi tác động SLI/SLO phục hồi qua cửa sổ xác minh; không chỉ dựa vào một alert resolved.
6. Task theo sau có thể vẫn mở sau khi incident đóng và phải giữ owner riêng.

Thêm test cho các chuyển trạng thái nhanh: firing rồi resolved trước khi hết `group_wait`, firing lại sau một khoảng ngắn, hoặc source alert resolved trong khi target vẫn firing. Các trường hợp này giúp phát hiện notification bị gửi trễ, lặp hoặc bị mất khi trạng thái thay đổi.

## 12. Tạo dữ liệu thiếu và tình huống telemetry lỗi

Một hệ thống cảnh báo không được coi việc thiếu dữ liệu là khỏe mạnh. Hãy tạo fixture cho:

- Metric không xuất hiện trong một hoặc nhiều scrape interval.
- Timestamp cũ hơn ngưỡng freshness.
- Counter reset sau restart.
- Sample đến trễ hoặc sai thứ tự.
- Label bị thiếu hoặc đổi tên.
- Histogram thiếu bucket hoặc series tổng.
- Collector/exporter ngừng hoạt động trong khi service vẫn phục vụ request.

Kết quả mong đợi có thể là alert riêng về telemetry, hoặc trạng thái “không đủ dữ liệu” trong dashboard. Không được tự suy ra `resolved` chỉ vì query không còn trả series. Cần xác định semantics của từng metric và hệ thống đánh giá alert, ví dụ dùng `absent()`/`absent_over_time()` khi phù hợp, kèm nhãn phạm vi rõ.

Kiểm tra cả trường hợp metric bằng 0 và trường hợp metric không tồn tại. Hai trạng thái này khác nhau: zero có thể là một phép đo hợp lệ; missing có thể là lỗi instrumentation hoặc pipeline.

## 13. Quy trình chạy test an toàn và tái lập

Một quy trình thực tế có thể gồm:

1. Chọn scenario ID và fixture version; xác nhận dữ liệu chỉ thuộc môi trường test.
2. Kiểm tra schema, timestamp, đơn vị, nhãn bắt buộc và ground truth.
3. Khởi chạy rule evaluator/Alertmanager trong môi trường cô lập hoặc route test.
4. Replay sample theo tốc độ thời gian phù hợp; nếu tăng tốc thời gian, giữ đúng semantics của cửa sổ và `for`.
5. Thu output alert, notification, incident và log tích hợp vào thư mục kết quả của pipeline test.
6. Ghép output với ground truth, tính chỉ số và kiểm tra expected/forbidden alerts.
7. Lưu phiên bản rule/config, fixture hash, seed và thời gian chạy để có thể tái lập.
8. Dọn dữ liệu test theo chính sách lưu trữ và xác nhận receiver thử nghiệm không còn gửi notification.

Không replay fixture vào production receiver hoặc lịch trực thật. Nếu phải kiểm tra tích hợp ngoài hệ thống, dùng receiver sandbox, nhãn test riêng và xác nhận route không thể match vào page production. Tránh dùng email, số điện thoại, token, webhook URL hoặc dữ liệu cá nhân thật trong fixture.

Khi mô phỏng thời gian, chú ý `group_wait`, `group_interval`, `repeat_interval`, `for` và scrape interval. Nếu tua nhanh quá mức, evaluator có thể không nhận đủ sample hoặc không mô phỏng đúng thời gian duy trì. Ghi rõ test chạy theo wall clock hay simulated clock.

## 14. Kiểm thử end-to-end theo các nhóm bắt buộc

| Nhóm test | Kịch bản tối thiểu | Tiêu chí pass |
|---|---|---|
| Bình thường | Tải ổn định, burst hợp lệ, deploy không ảnh hưởng SLO | Không có page ngoài chính sách |
| Lỗi | Error ratio, latency, saturation hoặc dependency vượt ngưỡng | Alert đúng tên, severity, owner và thời hạn phát hiện |
| Phục hồi | Metric giảm, backlog được xử lý, SLI ổn định | Alert resolved đúng lúc; incident đóng sau cửa sổ xác minh |
| Nhiều vùng | Một vùng lỗi, vùng khác khỏe hoặc nhận traffic failover | Đúng region; không gộp/suppression chéo vùng |
| Nhiều alert | Duplicate, group, inhibition | Giảm page lặp nhưng giữ event và impact alert |
| Telemetry | Missing/stale/reset/out-of-order | Phát hiện lỗi dữ liệu; không coi thiếu dữ liệu là khỏe |
| Delivery | Retry, timeout, receiver/API unavailable | Không mất event, không tạo incident trùng, lỗi tích hợp có thể quan sát |
| Biên | Volume thấp, spike ngắn, ngưỡng dao động | Volume guard và `for` hoạt động theo thiết kế |

## 15. Ví dụ một bộ fixture hoàn chỉnh theo ba pha

Scenario `api-latency-recovery-01` mô phỏng API có baseline bình thường, latency tăng kéo dài rồi phục hồi sau khi rollback. Fixture cần có nhiều sample trước, trong và sau lỗi để evaluator xử lý được cửa sổ thời gian.

| Pha | Latency p95 (ms) | Error ratio | Request rate (req/s) | Expected alert |
|---|---:|---:|---:|---|
| Normal | 180 | 0,2% | 220 | Không page |
| Normal burst | 260 | 0,3% | 520 | Không page nếu vẫn trong SLO |
| Fault start | 850 | 2,0% | 230 | Warning nếu điều kiện duy trì |
| Fault sustained | 1.600 | 9,0% | 210 | Page theo SLO/latency rule |
| Mitigation | 900 | 3,0% | 215 | Incident vẫn mở |
| Recovery | 320 | 0,5% | 225 | Alert có thể resolved theo rule; xác minh ổn định |
| Stable | 190 | 0,2% | 220 | Không page; incident đủ điều kiện đóng |

Expected outcome của scenario nên quy định thêm `first_firing_deadline`, owner, runbook, incident requirement, recovery window và alert không được phép firing. Không chỉ lưu các giá trị metric; cần lưu timeline chính xác để tính detection delay và recovery delay.

## 16. Duy trì chất lượng bộ dữ liệu

Bộ dữ liệu kiểm thử sẽ lỗi thời khi service thay đổi metric, SLO, topology hoặc chính sách routing. Mỗi lần cập nhật cần:

- Version hóa schema và scenario; không âm thầm đổi nghĩa một field cũ.
- Review ground truth cùng người sở hữu dịch vụ và SLO.
- Thêm fixture cho incident thực tế đã được ẩn danh hoặc tái tạo an toàn.
- Loại bỏ sample sai đơn vị, timestamp không nhất quán hoặc label lỗi.
- Giữ seed và hash để tái lập dữ liệu tổng hợp.
- Kiểm tra không có bí mật, PII hoặc payload production nhạy cảm.
- Chạy regression suite trước khi merge thay đổi rule hoặc Alertmanager config.

Khi chuyển một incident thật thành fixture, chỉ giữ đặc điểm cần cho kiểm thử. Thay tên khách hàng, ID, URL nội bộ và dữ liệu nhạy cảm bằng giá trị giả định; giảm độ chi tiết nếu tổ hợp thuộc tính có thể nhận diện cá nhân hoặc tổ chức.

## 17. Checklist trước khi chấp nhận bộ dữ liệu

- [ ] Có scenario bình thường, lỗi, mitigation, recovery và stable.
- [ ] Có đủ sample cho mọi cửa sổ metric, `for` và thời gian grouping được kiểm tra.
- [ ] Có ground truth độc lập với output của rule.
- [ ] Có service, environment, region, timestamp, unit và scenario ID nhất quán.
- [ ] Có positive case và negative case cho từng alert quan trọng.
- [ ] Có duplicate, grouping, inhibition, retry và routing case.
- [ ] Có missing/stale telemetry, counter reset và volume thấp.
- [ ] Có kỳ vọng về firing, resolved, incident và recovery window.
- [ ] Có cách tính precision, recall, detection delay, recovery delay và routing accuracy.
- [ ] Replay trong môi trường cô lập, không gửi page production.
- [ ] Fixture được version hóa, tái lập và không chứa dữ liệu nhạy cảm.

## 18. Tiêu chí hoàn thành

Một bộ dữ liệu kiểm thử sẵn sàng dùng khi nó đại diện cho các trạng thái dịch vụ quan trọng, có ground truth rõ ràng, tái lập được và kiểm tra được cả tín hiệu đúng lẫn tín hiệu không nên xuất hiện. Bộ dữ liệu cần cho thấy rule phát hiện sự cố trong thời hạn, tránh page trong điều kiện bình thường, giữ đúng phạm vi vùng, xử lý grouping/inhibition an toàn và xác nhận phục hồi dựa trên SLI/SLO.

Khi bình thường, lỗi và phục hồi đều có dữ liệu cùng kết quả kỳ vọng, đội vận hành có thể kiểm tra thay đổi alert như một phần của quy trình triển khai. Nhờ đó, mỗi lần sửa ngưỡng hoặc routing đều có bằng chứng về việc phát hiện tốt hơn mà không tạo thêm nhiễu hoặc che mất sự cố.
