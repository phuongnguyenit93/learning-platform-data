# Thiết lập thời gian chờ nhóm và chu kỳ cập nhật nhóm

Trong **DEVOPS_ALERTING_STRATEGY**, grouping giúp gom nhiều alert liên quan thành một notification dễ xử lý. Hai tham số quan trọng của Alertmanager là `group_wait` và `group_interval`: `group_wait` trì hoãn notification đầu tiên để các alert cùng sự cố có thời gian xuất hiện và được gom chung; `group_interval` xác định khoảng chờ trước khi gửi bản cập nhật cho một nhóm đã được thông báo. Thiết lập hợp lý giúp giảm số lần đánh thức người trực mà vẫn giữ thông tin kịp thời khi phạm vi sự cố thay đổi.

Hai tham số này chỉ điều khiển thời điểm gửi notification. Chúng không thay đổi điều kiện alert firing, không thay thế `for` hoặc `keep_firing_for`, và không tự quyết định mức độ nghiêm trọng. Muốn chọn đúng giá trị, cần hiểu group được hình thành thế nào, notification đầu tiên được gửi lúc nào và những thay đổi nào cần được thông báo ngay.

## 1. Grouping hoạt động như thế nào?

Một alert thường có nhiều labels như `alertname`, `service`, `cluster`, `region`, `instance`, `severity` và `team`. Alertmanager dùng các label được chỉ định trong `group_by` để tạo nhóm notification.

Ví dụ cấu hình:

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, cluster]
```

Các alert có cùng giá trị `alertname`, `service` và `cluster` sẽ được gom vào cùng một nhóm, dù chúng có thể khác `instance` hoặc một số label khác không nằm trong `group_by`.

Giả sử ba alert sau được phát ra:

| Alert | alertname | service | cluster | instance | Nhóm |
|---|---|---|---|---|---|
| A | High5xxRate | checkout | prod-a | pod-1 | checkout/prod-a/High5xxRate |
| B | High5xxRate | checkout | prod-a | pod-2 | checkout/prod-a/High5xxRate |
| C | High5xxRate | checkout | prod-b | pod-3 | checkout/prod-b/High5xxRate |

Alert A và B thuộc cùng nhóm; C thuộc nhóm khác vì cluster khác. Người trực có thể nhận một notification cho nhóm prod-a thay vì hai notification riêng cho từng pod.

Grouping không xóa các alert riêng lẻ. Mỗi alert vẫn có fingerprint và trạng thái riêng; notification nhóm chứa danh sách alert đang firing hoặc đã resolved theo cấu hình receiver. Điều này cho phép giảm số thông báo mà vẫn giữ chi tiết để điều tra.

## 2. Chọn `group_by` trước khi chọn thời gian

`group_wait` và `group_interval` chỉ có ý nghĩa khi ranh giới nhóm được thiết kế đúng. Nếu group quá rộng, một notification có thể trộn các sự cố không liên quan. Nếu group quá hẹp, người trực vẫn nhận quá nhiều notification.

Các nguyên tắc chọn label:

- **`alertname`:** thường giúp gom các instance cùng loại triệu chứng; bỏ label này có thể gom nhiều loại cảnh báo khác nhau vào cùng một nhóm.
- **`service`:** giúp gom các alert thuộc cùng dịch vụ và định tuyến tới đội sở hữu.
- **`cluster` hoặc `region`:** giữ phạm vi triển khai nếu sự cố ở các vùng cần được xử lý riêng.
- **`severity`:** thêm vào `group_by` nếu P1 và P3 cần notification riêng, ưu tiên và kênh nhận khác nhau.
- **`instance` hoặc `pod`:** chỉ thêm khi người trực cần xử lý từng instance riêng; nếu không, label này thường làm nhóm bị phân mảnh.
- **`team`:** hữu ích khi cùng một alertname có thể thuộc nhiều đội sở hữu khác nhau.

Không đưa giá trị thay đổi liên tục như request ID, timestamp, trace ID hoặc giá trị metric vào labels. Những label biến động làm thay đổi fingerprint và group key, gây nhiều nhóm nhỏ và làm giảm hiệu quả deduplication. Đặt dữ liệu thay đổi trong annotations để hiển thị trong notification.

Nếu muốn gửi từng alert riêng, Alertmanager hỗ trợ `group_by: ['...']` để nhóm theo toàn bộ labels. Cách này thường làm mất lợi ích gom nhóm và chỉ nên dùng khi người nhận thật sự cần từng alert độc lập.

## 3. `group_wait`: thời gian chờ trước notification đầu tiên

`group_wait` là khoảng thời gian Alertmanager chờ sau khi một nhóm mới được tạo trước khi gửi notification đầu tiên. Mục đích là cho các alert liên quan xuất hiện gần nhau có thể được gom vào cùng notification.

Ví dụ:

- 10:00:00, alert `High5xxRate` đầu tiên của checkout/prod-a đến Alertmanager và tạo nhóm mới.
- `group_wait` được cấu hình là 30 giây.
- 10:00:12, alert tương tự từ pod thứ hai đến và có cùng group key.
- 10:00:20, alert về latency của cùng service đến; nếu có cùng group key theo cấu hình, nó cũng được thêm vào nhóm.
- 10:00:30, Alertmanager gửi notification đầu tiên chứa các alert đã được gom trong nhóm.

Nếu không có thời gian chờ này, alert đầu tiên có thể gửi notification ngay lập tức, rồi các alert tiếp theo tạo thêm notification hoặc cập nhật ngay sau đó. `group_wait` tạo một khoảng đệm ngắn để gom các tín hiệu của cùng một đợt sự cố.

### Chọn `group_wait`

- Dùng giá trị ngắn cho page P1 khi từng giây đều quan trọng hoặc alert đầu tiên đã đủ để bắt đầu hành động.
- Dùng giá trị dài hơn một chút khi nhiều alert liên quan thường xuất hiện cách nhau vài giây và việc gom chúng giúp chẩn đoán tốt hơn.
- Không đặt quá dài nếu người trực cần phản ứng nhanh; thời gian này cộng trực tiếp vào độ trễ từ lúc alert được gửi tới Alertmanager đến notification đầu tiên.
- Xem xét thời gian lan truyền telemetry, chu kỳ đánh giá rule và độ trễ routing trước khi chọn.

Một lưu ý quan trọng: nếu alert đã resolved trước khi `group_wait` kết thúc, Alertmanager có thể không gửi notification nào cho nhóm đó. Vì vậy, không dùng `group_wait` dài cho cảnh báo mà notification đầu tiên là bằng chứng duy nhất người trực cần nhận về một sự cố ngắn nhưng nghiêm trọng.

## 4. `group_interval`: khoảng chờ trước khi gửi cập nhật nhóm

Sau khi notification đầu tiên của một nhóm đã được gửi, các thay đổi tiếp theo trong nhóm không nhất thiết tạo notification ngay lập tức. `group_interval` là khoảng chờ trước khi Alertmanager gửi notification cập nhật cho nhóm đó.

Ví dụ:

- 10:00:30, notification đầu tiên của nhóm checkout/prod-a được gửi.
- 10:01:00, một alert mới từ pod khác cùng group key xuất hiện.
- `group_interval` là 5 phút.
- Alertmanager chờ chu kỳ cập nhật của nhóm rồi gửi notification tiếp theo, thay vì gửi ngay một notification mới cho từng alert.

Khoảng chờ này cũng áp dụng khi nội dung nhóm thay đổi, ví dụ một alert trong nhóm resolved trong khi alert khác vẫn firing. Notification cập nhật giúp người trực thấy trạng thái mới mà không nhận một thông báo cho mỗi lần thay đổi nhỏ.

### Chọn `group_interval`

- **Ngắn:** cập nhật nhanh khi phạm vi sự cố tăng, thêm alert quan trọng hoặc có trạng thái resolved cần biết sớm; đổi lại số notification có thể tăng.
- **Dài:** gom được nhiều thay đổi và giảm nhiễu; đổi lại người trực có thể thấy thông tin mới muộn hơn.
- **Theo severity:** page P1 có thể dùng group interval ngắn; cảnh báo P3/P4 có thể dùng chu kỳ dài hơn hoặc không cần page.
- **Theo nhịp sự cố:** chọn sao cho thời gian cập nhật phù hợp với nhịp điều phối và thời hạn phản ứng.

Không dùng `group_interval` để che giấu cảnh báo mới cần định tuyến ngay. Nếu alert có severity khác hoặc thuộc đội khác, hãy xem lại route và grouping để chúng không bị trì hoãn trong một nhóm không phù hợp.

## 5. Phân biệt `group_wait`, `group_interval` và `repeat_interval`

Ba tham số thường bị nhầm lẫn:

| Tham số | Bắt đầu tính khi nào? | Mục đích | Tác động |
|---|---|---|---|
| `group_wait` | Khi nhóm mới được tạo | Gom alert trước notification đầu tiên | Trì hoãn page đầu để thu thập thêm alert liên quan |
| `group_interval` | Sau notification của nhóm, khi cần gửi cập nhật nhóm | Gom các thay đổi tiếp theo | Điều khiển độ trễ của notification cập nhật |
| `repeat_interval` | Sau notification trước đó khi alert vẫn firing và không có cập nhật mới cần gửi | Nhắc lại cảnh báo còn hoạt động | Gửi reminder sau một khoảng thời gian, không phải cập nhật thay đổi nhóm |

`repeat_interval` được làm tròn lên thành bội số gần nhất của `group_interval`. Ví dụ `group_interval: 4m` và `repeat_interval: 65m` có thể dẫn tới chu kỳ nhắc lại 68 phút. Nên chọn repeat interval là bội số rõ ràng của group interval để dễ dự đoán.

Đừng tăng `repeat_interval` để giải quyết notification cập nhật quá dày; hãy điều chỉnh `group_interval` và `group_by`. Cũng đừng tăng `group_interval` để thay thế repeat interval: một tham số điều khiển cập nhật nhóm, tham số còn lại điều khiển nhắc lại alert vẫn firing.

## 6. Cấu hình Alertmanager mẫu

Ví dụ dưới đây thiết lập mặc định cho nhóm service và một route riêng cho cảnh báo page:

```yaml
route:
  receiver: ops-notifications
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
  - matchers:
    - severity="page"
    receiver: oncall-pager
    group_wait: 10s
    group_interval: 2m
    repeat_interval: 30m

receivers:
- name: ops-notifications
  webhook_configs:
  - url: "https://notify.example.invalid/ops"
    send_resolved: true
- name: oncall-pager
  webhook_configs:
  - url: "https://pager.example.invalid/alerts"
    send_resolved: true
```

Trong ví dụ:

- Nhóm mặc định chờ 30 giây trước notification đầu, chờ 5 phút giữa các cập nhật nhóm và nhắc lại sau 4 giờ nếu alert vẫn firing.
- Route `severity="page"` dùng thời gian ngắn hơn để page nhanh hơn.
- Child route kế thừa `group_by` từ route cha nếu không ghi đè; các tham số thời gian được đặt lại cho route con theo cấu hình.
- `send_resolved: true` yêu cầu receiver gửi notification kết thúc khi alert được resolved.

Đây là cấu hình minh họa. Cần thay endpoint receiver, matcher và nhãn theo môi trường thật; kiểm tra cú pháp bằng công cụ kiểm tra cấu hình Alertmanager trước khi triển khai.

## 7. Đọc timeline của một nhóm notification

Giả sử một nhóm có `group_wait: 30s`, `group_interval: 4m` và `repeat_interval: 1h`:

| Thời điểm | Sự kiện | Hành vi dự kiến |
|---|---|---|
| 09:00:00 | Alert A tạo nhóm mới | Bắt đầu `group_wait` |
| 09:00:10 | Alert B có cùng group key xuất hiện | Thêm vào nhóm đang chờ |
| 09:00:30 | Hết `group_wait` | Gửi notification đầu gồm A và B |
| 09:01:00 | Alert C cùng nhóm xuất hiện | Ghi nhận thay đổi, chờ `group_interval` |
| 09:04:30 | Đến chu kỳ cập nhật tiếp theo | Gửi notification cập nhật có C và trạng thái hiện tại của nhóm |
| 09:05:00 | Alert A resolved, B và C vẫn firing | Ghi nhận thay đổi; không gửi ngay lập tức |
| 09:08:30 | Đến chu kỳ cập nhật tiếp theo | Có thể gửi notification thể hiện A resolved, B/C firing nếu receiver gửi resolved |
| Sau đó | Không có thay đổi, B/C vẫn firing | Gửi reminder theo `repeat_interval` |

Các thời điểm trong bảng là mô hình minh họa để hiểu thứ tự. Thời điểm gửi thật phụ thuộc lúc Alertmanager nhận alert, chu kỳ xử lý nhóm, trạng thái các alert, retry và độ trễ receiver. Hãy đo end-to-end trong môi trường staging để xác nhận lịch thực tế.

## 8. Xử lý alert resolved trong lúc chờ nhóm

Một số tình huống cần được kiểm thử riêng:

- **Alert resolved trước khi hết `group_wait`:** notification đầu tiên có thể bị bỏ qua vì nhóm đã kết thúc trước khi được gửi. Với cảnh báo quan trọng, hãy dùng `group_wait` ngắn và kiểm tra hành vi thực tế.
- **Một alert trong nhóm resolved, alert khác còn firing:** nhóm vẫn còn hoạt động; notification cập nhật có thể chứa cả danh sách firing và resolved tùy receiver và template.
- **Tất cả alert trong nhóm resolved sau notification đầu:** Alertmanager có thể gửi một notification cuối để báo nhóm đã kết thúc nếu integration bật `send_resolved`.
- **Alert resolved trong silence hoặc bị inhibition:** chính sách chặn notification có thể ảnh hưởng việc người nhận thấy cập nhật. Không giả định resolved message luôn vượt qua các cơ chế này.

Trong template notification, có thể tách alert đang firing và alert đã resolved để người nhận hiểu chính xác:

```gotemplate
{{ if .Alerts.Firing }}
Đang hoạt động: {{ len .Alerts.Firing }} alert
{{ range .Alerts.Firing }}
- {{ .Labels.alertname }} / {{ .Labels.service }}
{{ end }}
{{ end }}

{{ if .Alerts.Resolved }}
Đã kết thúc: {{ len .Alerts.Resolved }} alert
{{ range .Alerts.Resolved }}
- {{ .Labels.alertname }} / {{ .Labels.service }}
{{ end }}
{{ end }}
```

Template cần được kiểm tra với payload thật của receiver; không chỉ hiển thị “resolved” nếu một phần nhóm vẫn còn alert firing.

## 9. Giữ grouping ổn định khi định tuyến nhiều đội

Grouping được áp dụng trong ngữ cảnh route. Một alert có thể đi qua route cha rồi khớp route con theo severity hoặc team. Thiết kế route cần bảo đảm các alert cùng sự cố được gom tại receiver phù hợp và alert của đội khác không bị gom chung ngoài ý muốn.

Các nguyên tắc:

- Định tuyến theo nhãn ổn định như `team`, `service`, `severity` hoặc `environment`.
- Đặt `group_by` ở route cha cho mặc định chung; chỉ ghi đè ở route con khi có lý do rõ ràng.
- Không gom P1 và P3 vào cùng một notification nếu chính sách phản ứng khác nhau.
- Nếu cùng một sự cố phát nhiều alertname, cân nhắc grouping theo `service`, `cluster` và nhãn incident thay vì chỉ `alertname`.
- Nếu một route con cần gửi notification tới nhiều receiver, hiểu rõ hành vi `continue` và tránh gửi trùng ngoài ý muốn.

Ví dụ, các alert `High5xxRate`, `HighLatency` và `QueueBacklog` của checkout có thể cùng phản ánh một incident. Nếu grouping chỉ theo `alertname`, người trực có thể nhận ba page riêng. Nếu grouping theo `service` và `cluster`, chúng có thể được gom lại; tuy nhiên cần bảo đảm alert có cùng severity và cùng đội nhận để notification vẫn dễ hành động.

## 10. Chọn giá trị theo mức độ và đặc tính dịch vụ

Không có một bộ thời gian tối ưu cho mọi alert. Dùng các giá trị khởi đầu sau để thử nghiệm, sau đó điều chỉnh theo thời gian phát hiện và mức nhiễu:

| Loại thông báo | `group_wait` tham khảo | `group_interval` tham khảo | Lý do |
|---|---:|---:|---|
| P1 page, ảnh hưởng lớn và cần phản ứng ngay | 5–15 giây | 1–2 phút | Giảm độ trễ page và cập nhật quan trọng |
| P2, nhiều tín hiệu liên quan cần gom | 20–45 giây | 3–5 phút | Cân bằng tốc độ với ngữ cảnh tổng hợp |
| P3/P4, không cần phản ứng ngoài giờ | 1–2 phút hoặc theo digest | 10–15 phút hoặc theo chính sách kênh | Giảm thông báo dày cho thay đổi nhỏ |

Các giá trị trên chỉ là điểm bắt đầu, không phải chuẩn bắt buộc. Một alert P1 rất rõ ràng có thể dùng `group_wait: 0s` hoặc rất ngắn. Một nhóm nhiều alert noisy có thể cần thời gian gom lâu hơn, nhưng phải kiểm tra rằng không làm lỡ mục tiêu phản ứng.

Khi chọn giá trị, tính tổng độ trễ:

\[
T_{notify} = T_{detect} + T_{route/group} + T_{delivery}
\]

Trong đó `T_detect` bao gồm scrape/evaluation và thời gian `for`; `T_route/group` bao gồm `group_wait` cho notification đầu hoặc `group_interval` cho cập nhật; `T_delivery` là thời gian provider chuyển thông báo tới người nhận. Đây là mô hình lập ngân sách thời gian, không phải công thức chính xác cho mọi đường đi.

Nếu mục tiêu P1 là người trực nhận page trong vòng 1 phút, đừng chỉ kiểm tra `group_wait`. Cần đo cả thời gian phát hiện, rule evaluation, Alertmanager, webhook/pager và thiết bị nhận.

## 11. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| `group_wait` quá dài | Page đầu tới muộn; alert ngắn có thể resolved trước khi gửi | Rút ngắn cho severity cao, kiểm tra timeline thực tế |
| `group_wait` quá ngắn | Nhiều notification liên tiếp cho cùng đợt sự cố | Tăng nhẹ nếu alert liên quan thường đến gần nhau |
| `group_interval` quá ngắn | Cập nhật nhóm quá dày, người trực bị nhiễu | Tăng interval hoặc cải thiện grouping/labels |
| `group_interval` quá dài | Alert mới hoặc trạng thái resolved được thông báo muộn | Rút ngắn cho route quan trọng hoặc tách route |
| Group theo `instance` không cần thiết | Một sự cố dịch vụ tạo nhiều nhóm theo pod | Bỏ label biến thiên khỏi `group_by` nếu không cần xử lý riêng |
| Group quá rộng | Alert khác severity/team bị trộn trong một notification | Bổ sung label phân tách hoặc thiết kế route riêng |
| Dùng `repeat_interval` để điều khiển cập nhật | Thay đổi nhóm không được thông báo đúng lúc | Dùng `group_interval` cho cập nhật và repeat cho reminder |
| Thêm request ID vào labels | Group key/fingerprint thay đổi liên tục | Chuyển dữ liệu biến động sang annotations |

## 12. Kiểm thử thời gian nhóm và chu kỳ cập nhật

Trước khi bật cấu hình cho production, hãy kiểm thử các trường hợp sau:

- [ ] Alert đầu tiên tạo group và notification được gửi sau `group_wait` như dự kiến.
- [ ] Alert cùng group key xuất hiện trong `group_wait` được gom vào notification đầu.
- [ ] Alert khác group key tạo nhóm riêng và đi đúng route.
- [ ] Alert mới trong nhóm đã thông báo được cập nhật theo `group_interval`.
- [ ] Một alert resolved trong khi alert khác firing được thể hiện đúng trong notification cập nhật.
- [ ] Alert resolved trước khi hết `group_wait` có hành vi đúng với chính sách page.
- [ ] Tất cả alert trong nhóm resolved tạo thông báo kết thúc nếu receiver bật `send_resolved`.
- [ ] `repeat_interval` nhắc lại đúng lịch và là bội số phù hợp của `group_interval`.
- [ ] Route con kế thừa hoặc ghi đè grouping/timing đúng như dự kiến.
- [ ] Silence/inhibition không vô tình che mất thông báo quan trọng mà không có quy trình thay thế.
- [ ] Kênh receiver có retry/fallback và ghi nhận lỗi giao nhận.
- [ ] Đo được thời gian từ lúc alert phát sinh tới lúc notification thực sự tới thiết bị người trực.

Có thể tạo một bộ alert giả lập cùng nhãn và khác nhãn để kiểm tra group key. Thử lần lượt alert xuất hiện sát nhau, xuất hiện sau notification đầu tiên, resolved từng phần và resolved toàn nhóm. Lưu timeline để so sánh với `group_wait` và `group_interval` đã cấu hình.

## 13. Theo dõi và hiệu chỉnh sau triển khai

Đánh giá hiệu quả grouping dựa trên các chỉ số:

- **First notification latency:** thời gian từ khi Alertmanager nhận alert đầu tiên tới notification đầu tiên.
- **Group update latency:** thời gian từ khi nhóm thay đổi tới notification cập nhật.
- **Notifications per incident:** số notification trung bình cho một incident.
- **Group size:** số alert trong mỗi nhóm và mức độ liên quan thực tế của chúng.
- **Missed/late page:** sự cố cần page nhưng bị trì hoãn bởi `group_wait`, `group_interval` hoặc grouping quá rộng.
- **Duplicate notification rate:** notification lặp lại cho cùng group state mà không có thông tin mới.
- **Resolved update delay:** thời gian từ lúc alert resolved tới khi người nhận được cập nhật kết thúc.

Nếu số notification vẫn cao, xem lại labels và group key trước khi tăng mọi khoảng chờ. Nếu page tới muộn, xác định phần độ trễ đến từ phát hiện, `group_wait`, `group_interval` hay delivery. Nếu notification nhóm quá khó hiểu, thu hẹp grouping hoặc cải thiện template để tách firing/resolved và hiển thị phạm vi.

Thiết lập `group_wait` và `group_interval` tốt là cân bằng giữa tốc độ và ngữ cảnh. `group_wait` cho các alert liên quan cơ hội xuất hiện trước thông báo đầu tiên; `group_interval` gom các thay đổi sau đó thành bản cập nhật có kiểm soát. Khi group key phản ánh đúng sự cố và các khoảng chờ phù hợp với severity, người trực nhận ít thông báo trùng hơn mà vẫn biết kịp thời khi tình hình thay đổi.
