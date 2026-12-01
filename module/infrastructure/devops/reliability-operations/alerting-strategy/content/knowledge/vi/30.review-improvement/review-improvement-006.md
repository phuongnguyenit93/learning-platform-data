# Phân tích số lần gọi trực ngoài giờ và tải nhận thông báo

Một đội có thể đáp ứng mọi SLA nhưng vẫn chịu tải cảnh báo ngoài giờ quá lớn. Điện thoại rung liên tục, nhiều notification cho cùng một incident, cảnh báo warning bị đẩy thành page hoặc một người trực nhận phần lớn cuộc gọi đều làm giảm khả năng tập trung và tăng nguy cơ bỏ lỡ sự cố thật. Muốn cải thiện, cần đo được số lần bị đánh thức, số thông báo phải xử lý, thời gian bị gián đoạn và tỷ lệ cảnh báo thực sự cần hành động.

Bài học này thuộc chương **Đánh giá và cải tiến** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là phân tích cuộc gọi trực và notification ngoài giờ bằng dữ liệu đã chuẩn hóa, hiểu tải theo đội/ca trực và loại sự cố, rồi chọn biện pháp giảm nhiễu mà vẫn bảo vệ khả năng phát hiện sự cố.

Sau bài học, bạn có thể:

- Định nghĩa chính xác “ngoài giờ” theo lịch trực, múi giờ và ngày nghỉ.
- Phân biệt cuộc gọi thoại, page, push, SMS, notification cập nhật và incident duy nhất.
- Đo số lần bị đánh thức, tải notification, thời gian xử lý và mức độ phân bố tải.
- Chuẩn hóa số liệu theo số ca trực, số người trực và lưu lượng dịch vụ.
- Phân tích nguyên nhân tạo tải cao như alert trùng, flapping, routing sai hoặc ngưỡng thiếu phù hợp.
- Xây dashboard, báo cáo định kỳ và backlog cải tiến có thể kiểm chứng.

## 1. Phân biệt cuộc gọi trực và tải notification

Không nên dùng một con số “số alert” để đại diện cho mọi loại gián đoạn. Một incident có thể tạo ra nhiều notification, nhiều lần retry và một cuộc gọi thoại; ngược lại, một notification có thể chứa nhiều alert đã được group.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Alert instance | Một điều kiện cảnh báo cho một tập label cụ thể | `CheckoutErrorRateHigh` ở region `ap-southeast-1` |
| Notification event | Một lần hệ thống gửi thông báo | Một message Slack, email, push hoặc SMS |
| Page | Thông báo có mức khẩn cấp yêu cầu người trực phản ứng | Push critical hoặc page qua hệ thống paging |
| Voice call | Cuộc gọi điện thoại thực tế tới người trực | Cuộc gọi tự động từ paging provider |
| Incident | Một sự cố được quản lý như một đơn vị xử lý | `INC-4821` có nhiều alert liên quan |
| Escalation | Chuyển hoặc mở rộng thông báo sang cấp/người trực tiếp theo | Không ACK trong thời hạn nên gọi primary/secondary |
| Repeat / retry | Thông báo nhắc lại hoặc gửi lại | Alert còn firing nên provider gọi lại sau 10 phút |

Ví dụ, một incident database mất kết nối có thể làm 8 alert instance firing. Notification policy group chúng thành một page, sau đó provider gọi hai lần vì người trực chưa acknowledge. Đây là một incident, một notification group ban đầu và hai cuộc gọi. Nếu đếm 8 alert như 8 incident hoặc coi hai cuộc gọi là hai sự cố, báo cáo sẽ phóng đại số lần sự cố; nếu chỉ đếm incident, báo cáo lại bỏ qua tải cuộc gọi thực tế.

Vì vậy, hãy duy trì các góc nhìn riêng:

- **Incident load:** số sự cố độc lập cần xử lý.
- **Notification load:** số lần thông báo được gửi tới các kênh.
- **Interruption load:** số lần người trực bị làm gián đoạn, đặc biệt là cuộc gọi và page ngoài giờ.
- **Workload duration:** thời gian từ lúc tiếp nhận đến lúc xử lý/đóng, nếu dữ liệu có thể đo đáng tin cậy.

Các chỉ số này bổ sung cho nhau. Không cộng email, Slack digest và cuộc gọi thoại thành một “lần bị đánh thức” nếu chúng không có cùng mức gián đoạn.

## 2. Định nghĩa ngoài giờ theo lịch trực

“Ngoài giờ” phải được tính theo lịch làm việc và lịch on-call có hiệu lực tại thời điểm sự kiện xảy ra. Không nên mặc định mọi sự kiện sau 18:00 hoặc trước 09:00 đều ngoài giờ cho tất cả đội.

Một định nghĩa cần làm rõ:

- Múi giờ của đội hoặc lịch trực, ví dụ `Asia/Ho_Chi_Minh`.
- Khung giờ làm việc theo ngày trong tuần.
- Cuối tuần, ngày nghỉ lễ và lịch nghỉ riêng đã được công bố.
- Ca trực bắt đầu/kết thúc và thời điểm bàn giao.
- Lịch trực thay thế, primary/secondary và override tạm thời.
- Sự kiện ở đúng ranh giới ca được tính cho ca nào.

Với đội vận hành toàn cầu, một người có thể làm việc ban ngày theo múi giờ của họ trong khi dịch vụ phát sinh sự cố lúc nửa đêm ở múi giờ khác. Báo cáo tải trực nên dùng múi giờ của lịch on-call nhận page; báo cáo tác động người dùng có thể dùng múi giờ dịch vụ hoặc khu vực khách hàng. Ghi rõ quy ước trong dashboard.

Để tránh sai lệch do daylight saving time, lưu timestamp ở UTC và chuyển đổi bằng timezone IANA (ví dụ `America/Los_Angeles`) tại thời điểm tính báo cáo. Không lưu offset cố định như `UTC-7` cho lịch có đổi giờ mùa hè. Nếu lịch on-call được quản lý bởi paging provider, ưu tiên lấy thông tin ca trực thực tế từ provider thay vì tự tái tạo bằng lịch giờ hành chính.

### Phân loại theo thời điểm và loại ca

Có thể dùng các nhóm:

| Nhóm | Cách hiểu |
|---|---|
| Business hours | Trong giờ làm việc đã công bố của đội |
| After-hours weekday | Ngoài giờ vào ngày làm việc |
| Weekend / holiday | Cuối tuần hoặc ngày nghỉ theo lịch của đội |
| Scheduled on-call shift | Bất kỳ thời điểm nào người đó đang ở ca trực, kể cả giờ hành chính |
| Unscheduled interruption | Cuộc gọi/notification khẩn cấp ngoài lịch hoặc ngoài phạm vi trách nhiệm dự kiến |

Một page trong ca trực ban đêm là tải trực ngoài giờ; một page lúc 14:00 ngày làm việc có thể vẫn là tải on-call nhưng không phải ngoài giờ. Hãy giữ hai thuộc tính `is_on_call_shift` và `is_after_hours` riêng nếu muốn so sánh cả tải trực lẫn tải ngoài giờ.

## 3. Xác định nguồn dữ liệu và mô hình sự kiện

Các nguồn thường dùng gồm paging provider, incident management, Grafana/Alertmanager notification history, lịch on-call, hệ thống ticket và deployment/change log. Mỗi nguồn có thể ghi một phần vòng đời; cần xác định khóa liên kết trước khi tổng hợp.

Một mô hình sự kiện tối thiểu có thể gồm:

| Field | Mục đích |
|---|---|
| `event_id` | ID duy nhất của notification/call/action |
| `occurred_at` | Thời điểm sự kiện theo UTC |
| `event_type` | `page_sent`, `voice_call`, `push_sent`, `acknowledged`, `resolved`, `escalated` |
| `incident_id` | ID incident duy nhất nếu có |
| `alert_fingerprint` | Liên kết alert instance |
| `notification_group_id` | Liên kết notification đã group |
| `recipient_id` | ID nội bộ của người nhận, có quyền truy cập giới hạn |
| `team` / `service` | Đội và dịch vụ chịu trách nhiệm |
| `severity` | Mức độ khẩn cấp tại thời điểm gửi |
| `channel` | `voice`, `push`, `sms`, `email`, `chat`, `webhook` |
| `delivery_result` | `delivered`, `failed`, `cancelled`, `unknown` |
| `schedule_id` / `shift_id` | Ca trực áp dụng tại thời điểm sự kiện |
| `environment` / `region` | Phạm vi ảnh hưởng |
| `source` | Grafana, Alertmanager, paging provider hoặc incident platform |

Thêm các mốc `acknowledged_at`, `resolved_at`, `closed_at` hoặc lưu chúng thành event riêng để tính thời gian. Không dùng một field `status` hiện tại làm nguồn duy nhất cho báo cáo lịch sử vì trạng thái có thể bị cập nhật và ghi đè.

### Liên kết sự kiện mà không đếm trùng

Ưu tiên khóa bền vững theo thứ tự:

1. `incident_id` do hệ thống incident quản lý.
2. `dedup_key` hoặc incident key được thống nhất giữa alert và paging provider.
3. `notification_group_id` để nhóm các alert trong cùng một lần gửi.
4. `alert_fingerprint` để nhận diện một alert instance.
5. `event_id` để đếm từng lần gửi hoặc từng cuộc gọi riêng.

Không suy ra incident duy nhất chỉ từ `alertname`; nhiều sự cố độc lập có thể cùng firing một loại alert. Nếu không có `incident_id`, hãy xây quy tắc tương quan dựa trên service, environment, region, thời gian và fingerprint, đồng thời ghi rõ đây là ước lượng. Tránh gộp hai incident khác nguyên nhân chỉ vì xảy ra gần nhau.

## 4. Các chỉ số đo tải ngoài giờ

Một dashboard tốt không chỉ đếm tổng số lần gọi. Hãy xem ít nhất các nhóm chỉ số sau:

| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| After-hours voice calls | Số event `voice_call` được provider xác nhận đã gửi/đổ chuông ngoài giờ | Số lần gọi trực thực tế |
| After-hours pages | Số page ngoài giờ, loại trừ message không yêu cầu phản ứng khẩn cấp theo định nghĩa | Tải đánh thức người trực |
| After-hours incidents | Số `incident_id` duy nhất có page ngoài giờ | Số sự cố ngoài giờ độc lập |
| Notifications per incident | Tổng notification event chia số incident | Mức độ lặp/gom thông báo |
| Repeat-call rate | Số cuộc gọi lặp sau cuộc gọi đầu chia tổng số incident có voice call | Khả năng ACK hoặc routing đang gây gọi lại |
| Escalation rate | Số incident escalated chia số incident được page | Mức độ cần chuyển cấp |
| Acknowledgement time | `acknowledged_at - first_page_at` | Thời gian người trực tiếp nhận |
| Resolution time | `resolved_at - first_page_at` | Thời gian từ page tới khi alert hết, không nhất thiết bằng thời gian khắc phục |
| Unactionable rate | Page được phân loại không cần hành động chia tổng page đã review | Chất lượng tín hiệu cảnh báo |
| Off-hours interruption duration | Tổng thời lượng gián đoạn được ước lượng theo quy ước đã công bố | Gánh nặng thời gian, không chỉ số lượng |

Ví dụ công thức:

\[
\text{Repeat-call rate} =
\frac{\text{Incident có từ hai cuộc gọi trở lên}}
{\text{Incident có ít nhất một cuộc gọi}}
\times 100\%
\]

\[
\text{Notifications per incident} =
\frac{\text{Tổng notification event}}
{\text{Số incident duy nhất được liên kết}}
\]

\[
\text{After-hours page rate} =
\frac{\text{Page ngoài giờ}}
{\text{Số ca trực ngoài giờ}}
\]

Mẫu số phải được ghi rõ. “Page mỗi ca” có thể dùng để so sánh qua các tháng khi số ca trực thay đổi; “page mỗi người” có thể hữu ích nhưng dễ tạo kết luận sai nếu lịch trực không chia đều. Không dùng số lần gọi thô để so sánh đội có số người, số dịch vụ hoặc phạm vi trách nhiệm khác nhau.

## 5. Đo tải theo người, đội và ca trực một cách công bằng

Phân tích tải nên phục vụ cải thiện hệ thống và bảo vệ sức khỏe đội trực, không dùng để xếp hạng hoặc đổ lỗi cá nhân. Người nhận nhiều page hơn có thể đang phụ trách dịch vụ có lưu lượng lớn, ca có lịch sự cố dày hoặc là người được escalation sau khi người khác không ACK.

Các cách chuẩn hóa hữu ích:

- **Per on-call shift:** page hoặc call trên mỗi ca trực đủ điều kiện.
- **Per on-call hour:** page trên mỗi giờ trực thực tế, hữu ích khi ca dài ngắn khác nhau.
- **Per service exposure:** page trên mỗi service-week hoặc theo lượng traffic, nếu muốn đánh giá chất lượng cảnh báo tương đối với quy mô dịch vụ.
- **Per incident:** số notification/call lặp trên mỗi incident.
- **Team distribution:** phân bố tải giữa các ca và vai trò primary/secondary, không chỉ tổng của cả đội.

Ví dụ, đội A nhận 30 page trong tháng với 30 ca trực; đội B nhận 20 page với 10 ca trực. Tổng page của đội A cao hơn, nhưng tải trung bình là 1 page/ca so với 2 page/ca ở đội B. Vẫn cần xem mức độ nghiêm trọng, thời lượng và số người trực để hiểu đầy đủ.

Không công bố bảng xếp hạng cá nhân dựa trên số page. Nếu cần phân tích công bằng lịch trực, tổng hợp theo đội/ca trước; chỉ truy cập dữ liệu cá nhân khi có mục đích vận hành hợp lệ, quyền phù hợp và thông báo rõ cho nhân viên. Tuân thủ chính sách riêng tư, retention và quy định lao động áp dụng.

## 6. Phân tích xu hướng và phân bố, không chỉ nhìn trung bình

Tải trực thường có phân bố lệch: nhiều ca không có page, một số ca có một page, và một vài đêm có sự cố lớn tạo ra nhiều cuộc gọi. Trung bình có thể che khuất những đợt quá tải.

Hãy theo dõi:

- Tổng theo tuần/tháng và đường xu hướng 4–12 tuần.
- Median và percentile 90/95 của page mỗi ca.
- Số ca có ít nhất một page và số ca có nhiều hơn ngưỡng cảnh báo nội bộ.
- Tỷ lệ incident tạo ra nhiều hơn một cuộc gọi.
- Phân bố theo giờ trong đêm, ngày trong tuần, ngày nghỉ và thời điểm bàn giao.
- Tỷ lệ tải theo severity, service, region và nguồn alert.
- Thời gian ACK và escalation theo khung giờ, tránh chỉ dùng trung bình.

So sánh cùng kỳ để giảm ảnh hưởng mùa vụ, release lớn, chiến dịch traffic hoặc ngày nghỉ. Một tháng có số page tăng có thể do traffic tăng 50%; xem thêm tỷ lệ lỗi, số request, số incident và page trên mỗi ca trước khi kết luận chất lượng alert xấu đi.

### Phát hiện đợt tăng bất thường

Một quy tắc khởi đầu đơn giản là so sánh page ngoài giờ tuần này với median của 8 tuần trước. Có thể dùng rolling baseline và cảnh báo khi số liệu vượt ngưỡng tương đối, nhưng phải tránh phản ứng với biến động nhỏ ở nhóm có số ca ít.

Ví dụ:

```text
baseline = median(after_hours_pages_per_week over previous 8 complete weeks)
alert if current_week_pages > max(2 * baseline, baseline + 5)
```

Đây chỉ là heuristic minh họa, không phải ngưỡng chuẩn. Nếu baseline bằng 0, điều kiện cộng thêm giúp tránh phép nhân vô nghĩa; vẫn cần review sự kiện cụ thể. Với dữ liệu ít, xem từng incident và dùng cửa sổ dài hơn thay vì coi một lần tăng là xu hướng.

## 7. Phân tích nguyên nhân tạo tải cao

Khi tải ngoài giờ tăng, hãy phân loại từng page/incident theo nguyên nhân gốc hoặc nguyên nhân trực tiếp tạo thông báo:

| Nhóm nguyên nhân | Dấu hiệu | Hướng cải tiến |
|---|---|---|
| Alert false positive | Điều kiện firing không phản ánh tác động thật | Sửa SLI, lọc traffic không hợp lệ, hiệu chỉnh ngưỡng |
| Alert không actionable | Người nhận không có bước xử lý hoặc không có owner | Chuyển thành dashboard/ticket hoặc bổ sung runbook/owner |
| Duplicate alert | Nhiều rule báo cùng một triệu chứng | Grouping, deduplication, inhibition theo phạm vi sự cố |
| Flapping | Alert firing/resolved liên tục | Điều chỉnh `for`, recovery hold, cửa sổ và hysteresis |
| Repeat notification | Một incident tạo nhiều page/call do thiếu ACK hoặc repeat interval quá ngắn | Kiểm tra delivery, ACK flow, retry và repeat policy |
| Routing sai | Page tới đội không sở hữu hoặc escalation không hợp lý | Chuẩn hóa label, notification policy và lịch trực |
| Dependency cascade | Một lỗi upstream tạo hàng loạt alert downstream | Cảnh báo nguyên nhân gốc, inhibition có giới hạn |
| Thiếu năng lực/độ bền | Capacity hoặc dependency thật sự suy giảm ngoài giờ | Cải thiện reliability, capacity planning và failover |
| Lỗi notification path | Provider gửi lặp, trễ hoặc không nhận ACK | Kiểm tra integration, webhook, credential và provider status |

Không tự động gắn nhãn “false positive” chỉ vì người trực không thực hiện thay đổi. Có những page cần xác minh nhưng vẫn có giá trị vì giúp loại trừ rủi ro nghiêm trọng. Phân loại nên có các giá trị như `actionable`, `non_actionable`, `duplicate`, `expected_maintenance`, `test`, `unknown`; `unknown` cần được review thay vì mặc định là nhiễu.

## 8. Ví dụ truy vấn tổng hợp notification ngoài giờ

Giả sử dữ liệu đã được chuẩn hóa vào bảng `paging_events`, trong đó mỗi dòng là một sự kiện gửi/nhận hoặc thao tác, timestamp lưu UTC và bảng `on_call_shifts` có ca trực cùng múi giờ. Có thể tính số cuộc gọi ngoài giờ theo tuần và đội như sau:

```sql
SELECT
  date_trunc('week', e.occurred_at AT TIME ZONE s.timezone) AS local_week,
  e.team,
  COUNT(*) FILTER (
    WHERE e.event_type = 'voice_call'
      AND e.delivery_result = 'delivered'
  ) AS delivered_voice_calls,
  COUNT(DISTINCT e.incident_id) FILTER (
    WHERE e.event_type IN ('voice_call', 'page_sent')
      AND e.delivery_result = 'delivered'
  ) AS paged_incidents,
  COUNT(*) FILTER (
    WHERE e.event_type = 'page_sent'
      AND e.delivery_result = 'delivered'
  ) AS delivered_pages
FROM paging_events e
JOIN on_call_shifts s
  ON e.shift_id = s.shift_id
WHERE e.occurred_at >= :start_utc
  AND e.occurred_at < :end_utc
  AND e.is_after_hours = TRUE
GROUP BY 1, 2
ORDER BY 1, 2;
```

Truy vấn giả định `is_after_hours` đã được tính theo lịch và múi giờ có hiệu lực tại thời điểm sự kiện. Nếu chưa có field này, cần join với lịch ca và lịch làm việc, chuyển đổi timestamp bằng timezone IANA rồi xác định khung giờ. Không dùng `AT TIME ZONE` trên một offset cố định nếu lịch có daylight saving time.

Lưu ý về cách đếm:

- `COUNT(*)` ở `delivered_voice_calls` đếm từng cuộc gọi đã gửi/đổ chuông theo event model. Nếu provider ghi nhiều event cho cùng một cuộc gọi, cần lọc event cuối hoặc group theo `call_id`.
- `COUNT(DISTINCT incident_id)` đếm incident được page, không đếm alert instance. Loại bỏ `NULL` incident ID hoặc xử lý chúng trong nhóm “unlinked” để không che dữ liệu thiếu.
- `delivered_pages` đếm lần gửi page; một incident có thể có nhiều lần gửi.
- Nếu cần đo số người bị gián đoạn, cần event delivery/ack từ thiết bị hoặc provider và định nghĩa rõ “delivered” có nghĩa là push được chấp nhận, điện thoại đổ chuông hay người dùng thực sự nghe máy.

### Tính tải theo ca trực

Sau khi tổng hợp event, kết hợp với bảng ca trực để tính page mỗi ca:

```sql
SELECT
  s.team,
  s.shift_id,
  s.primary_oncall_id,
  COUNT(*) FILTER (
    WHERE e.event_type IN ('page_sent', 'voice_call')
      AND e.delivery_result = 'delivered'
      AND e.is_after_hours = TRUE
  ) AS after_hours_interruptions
FROM on_call_shifts s
LEFT JOIN paging_events e
  ON e.shift_id = s.shift_id
WHERE s.shift_start_utc >= :start_utc
  AND s.shift_end_utc < :end_utc
GROUP BY s.team, s.shift_id, s.primary_oncall_id
ORDER BY after_hours_interruptions DESC;
```

Đây là truy vấn minh họa; nếu một notification tạo cả `page_sent` và `voice_call`, phép đếm trên có thể đếm hai loại gián đoạn. Hãy giữ hai cột riêng hoặc xây một bảng `interruptions` với một dòng cho mỗi lần gián đoạn được định nghĩa. Không cộng hai event type nếu chưa thống nhất quy tắc.

## 9. Xây dashboard tải trực

Một dashboard review hàng tuần/tháng có thể chia thành các hàng:

**Tổng quan tải:**

- Voice calls ngoài giờ.
- Pages ngoài giờ.
- Incident duy nhất được page.
- Page mỗi ca trực và mỗi giờ trực.
- Tỷ lệ repeat call và escalation.

**Phân bố:**

- Theo đội, service, severity, region và nguồn alert.
- Theo giờ trong ngày, ngày trong tuần và ngày nghỉ.
- Theo primary/secondary và số ca trực.
- Median, p90 và số ca có tải vượt ngưỡng nội bộ.

**Chất lượng cảnh báo:**

- Actionable/non-actionable/duplicate/unknown.
- Notification trên mỗi incident.
- Incident có từ hai cuộc gọi trở lên.
- Tỷ lệ ACK trong mục tiêu.
- Alert flapping và alert thiếu owner/runbook.

**Xu hướng và tác động:**

- So sánh 4–12 tuần.
- Tải ngoài giờ trước/sau một thay đổi alert rule hoặc routing.
- Các service tạo nhiều page nhất.
- Tỷ lệ lỗi, SLO burn rate và traffic cùng thời kỳ để hiểu bối cảnh.

Dashboard nên có bộ lọc thời gian, team, service, environment, region và severity; hiển thị múi giờ đang áp dụng. Mỗi panel cần định nghĩa metric, nguồn và mẫu số trong description. Tránh hiển thị dữ liệu định danh cá nhân cho người không cần truy cập.

## 10. Chuyển phân tích thành cải tiến cụ thể

Sau khi xác định nguồn tạo tải, hãy chuyển thành backlog có owner, mức ưu tiên và chỉ số xác minh. Ví dụ:

| Phát hiện | Hành động cải tiến | Cách đo kết quả |
|---|---|---|
| Một incident tạo 6 cuộc gọi do không ACK | Kiểm tra push delivery, lịch trực, thời gian escalation và quy trình backup | Repeat-call rate và số call/incident giảm; không tăng incident bị bỏ lỡ |
| 30% page là duplicate cùng nguyên nhân | Sửa grouping/dedup/inhibition và nhãn correlation | Notifications per incident giảm, alert gốc vẫn được gửi |
| Một rule flapping nhiều lần mỗi đêm | Hiệu chỉnh cửa sổ, `for`, recovery hold và điều kiện dữ liệu tối thiểu | Số lần firing/resolved lặp giảm, thời gian phát hiện không vượt SLO |
| Page thường tới nhầm team | Chuẩn hóa `team`, service owner và routing policy | Tỷ lệ reassign giảm, ACK đúng đội nhanh hơn |
| Warning ngoài giờ tạo voice call | Điều chỉnh severity/channel; chỉ page khi tác động đạt ngưỡng | Voice calls giảm mà critical incident vẫn được phát hiện |
| Một service chiếm phần lớn tải | Cải thiện reliability, capacity, dependency hoặc quy trình deploy | Page/service-week giảm và SLO cải thiện |
| Thiếu dữ liệu phân loại | Bổ sung incident ID, reason code, event type và shift ID | Tỷ lệ event `unknown` giảm |

Mỗi thay đổi cần có giả thuyết rõ. Ví dụ: “Grouping theo `service`, `region` và `alertname` sẽ giảm notification trùng ít nhất 30% trong khi số incident critical bị bỏ lỡ không tăng.” Sau khi triển khai, so sánh một khoảng thời gian đủ dài và cùng điều kiện; không chỉ đo số notification giảm.

### Đặt guardrail cho việc giảm page

Giảm số cuộc gọi không phải mục tiêu duy nhất. Cần theo dõi đồng thời:

- Số incident critical được phát hiện.
- Thời gian từ lỗi bắt đầu tới page.
- Thời gian ACK và escalation.
- Số incident bị bỏ lỡ hoặc phát hiện qua phản ánh người dùng.
- SLO, error budget và mức tác động.
- Tỷ lệ resolved sai hoặc alert bị suppress quá lâu.

Nếu page giảm nhưng sự cố nghiêm trọng được phát hiện chậm hơn, cải tiến đã làm suy yếu hệ thống. Mục tiêu là loại bỏ thông báo không cần thiết và làm cho mỗi page còn lại có khả năng hành động cao.

## 11. Quy trình review tải trực định kỳ

Một buổi review có thể thực hiện theo trình tự:

1. **Xác nhận dữ liệu:** kiểm tra provider export, incident mapping, lịch trực, timezone và event delivery status. Ghi rõ khoảng dữ liệu thiếu.
2. **Xem xu hướng tổng thể:** so sánh page, voice call, incident và page/shift với các tuần trước.
3. **Tìm điểm tập trung:** xác định service, alert rule, time window hoặc loại notification tạo tải lớn.
4. **Review mẫu incident:** chọn các incident có nhiều cuộc gọi, escalation hoặc ACK chậm; đọc timeline và reason code.
5. **Phân loại nguyên nhân:** actionable, duplicate, flapping, routing, provider, maintenance hoặc unknown.
6. **Chọn cải tiến:** xác định thay đổi rule, policy, runbook, capacity hoặc lịch trực; chỉ định owner và hạn hoàn thành.
7. **Đặt guardrail:** ghi rõ chỉ số không được xấu đi như critical detection latency, missed incident và SLO.
8. **Đánh giá sau thay đổi:** so sánh trước/sau trong cửa sổ tương đương và ghi nhận kết quả.

Không yêu cầu người trực ghi chú dài cho mọi notification. Dùng reason code ngắn, form incident có cấu trúc hoặc tự động liên kết event; chỉ yêu cầu ghi thêm khi có hành động hoặc phân loại bất thường. Mục tiêu là dữ liệu đủ dùng mà không tạo thêm tải hành chính cho người trực.

## 12. Sức khỏe đội trực và quản trị dữ liệu cá nhân

Tải trực cao kéo dài có thể làm giảm khả năng tập trung, tăng gián đoạn giấc ngủ và làm tăng nguy cơ sai sót. Báo cáo nên giúp quản lý nhận ra khi một đội hoặc ca trực cần cải thiện hệ thống, tăng coverage hoặc điều chỉnh lịch. Không dùng dữ liệu notification như thước đo năng suất cá nhân.

Các thực hành phù hợp:

- Công bố mục đích thu thập và cách sử dụng dữ liệu on-call.
- Tổng hợp theo team/shift khi đánh giá xu hướng; giới hạn truy cập dữ liệu cá nhân.
- Không lưu nội dung cuộc gọi hoặc ghi âm trừ khi có mục đích, căn cứ và chính sách riêng được phê duyệt.
- Lưu ID nhân sự dưới dạng pseudonymous trong phân tích khi không cần danh tính trực tiếp.
- Đặt retention và xóa dữ liệu theo chính sách nội bộ/pháp lý.
- Xem xét tải phân bố không đều và ca có nhiều lần gián đoạn liên tiếp.
- Có cơ chế phản hồi từ người trực về alert fatigue, nhưng không yêu cầu họ tự chịu trách nhiệm cho nhiễu do hệ thống tạo ra.

Nếu một người liên tục nhận nhiều page hơn phần còn lại, hãy xem lịch ca, service ownership, escalation path và mức độ ổn định của workload trước khi kết luận về cá nhân. Mục tiêu là điều chỉnh thiết kế cảnh báo và phân công để tải có thể duy trì lâu dài.

## 13. Các lỗi phân tích thường gặp

- **Đếm alert instance như incident:** một sự cố tạo nhiều alert và làm số incident phình lên. Dùng incident ID/dedup key để đếm sự cố duy nhất.
- **Đếm notification như cuộc gọi:** push, email và voice có mức gián đoạn khác nhau. Giữ channel riêng.
- **Không xét repeat call:** một incident có thể gọi nhiều lần vì ACK hoặc provider retry. Phân tích call ID và escalation timeline.
- **Định nghĩa ngoài giờ cố định:** sai với timezone, ngày nghỉ và lịch trực toàn cầu. Dùng lịch thực tế và timezone IANA.
- **So sánh tổng giữa đội:** bỏ qua số ca, số người, số service và traffic. Chuẩn hóa theo shift/hour/exposure.
- **Chỉ nhìn trung bình:** che khuất một số ca quá tải. Xem median, p90/p95 và phân bố.
- **Gắn false positive cho mọi page không có hành động:** bỏ qua cảnh báo có giá trị xác minh. Dùng taxonomy và review bằng chứng.
- **Giảm page bằng cách tăng ngưỡng vô điều kiện:** có thể làm chậm phát hiện sự cố. Theo dõi SLO và missed incident cùng lúc.
- **Dùng dữ liệu cá nhân để xếp hạng:** tạo hành vi đổ lỗi và làm giảm chất lượng báo cáo. Ưu tiên tổng hợp theo hệ thống và đội.
- **Không ghi nhận khoảng trống dữ liệu:** báo cáo có vẻ giảm tải chỉ vì provider export lỗi. Theo dõi completeness và delivery failure.

## 14. Checklist trước khi công bố báo cáo tải ngoài giờ

- [ ] Định nghĩa ngoài giờ theo lịch on-call, giờ làm việc, ngày nghỉ và timezone.
- [ ] Timestamp được lưu UTC và chuyển đổi bằng timezone IANA.
- [ ] Phân biệt alert instance, notification, page, voice call, escalation và incident.
- [ ] Có event ID, incident/dedup key, channel, delivery result và shift ID.
- [ ] Không đếm retry hoặc nhiều event của một cuộc gọi thành nhiều cuộc gọi độc lập.
- [ ] Báo cáo riêng số incident, notification, page và voice call.
- [ ] Chuẩn hóa theo ca trực/giờ trực và bối cảnh traffic khi so sánh.
- [ ] Xem median, percentile và phân bố, không chỉ tổng hoặc trung bình.
- [ ] Phân loại actionable, duplicate, flapping, routing, provider và unknown.
- [ ] Dashboard có định nghĩa metric, mẫu số, timezone và cảnh báo thiếu dữ liệu.
- [ ] Mỗi cải tiến có owner, giả thuyết, chỉ số kết quả và guardrail SLO.
- [ ] Giảm page không làm tăng missed critical incident hoặc detection latency.
- [ ] Dữ liệu người trực được giới hạn quyền, retention và mục đích sử dụng.
- [ ] Có review định kỳ và xác minh tác động sau mỗi thay đổi.

Phân tích tải trực có ý nghĩa khi ta biết **bao nhiêu sự cố độc lập đã xảy ra, bao nhiêu lần người trực thực sự bị gọi hoặc đánh thức, tải được phân bố ra sao và nguyên nhân nào có thể sửa**. Khi dữ liệu được chuẩn hóa theo incident, channel và lịch trực, đội có thể giảm notification không cần thiết, bảo vệ thời gian nghỉ và vẫn giữ khả năng phát hiện, phản ứng với sự cố nghiêm trọng.
