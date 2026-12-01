# Thiết lập thời điểm gửi thông báo kết thúc

Trong **DEVOPS_ALERTING_STRATEGY**, thông báo kết thúc (resolved notification) cho người trực biết rằng cảnh báo trước đó đã hết điều kiện kích hoạt theo quy tắc giám sát. Gửi thông báo quá sớm có thể khiến người nhận tin dịch vụ đã ổn định trong khi lỗi chỉ tạm giảm; gửi quá muộn hoặc không gửi khiến người trực tiếp tục điều tra một cảnh báo đã phục hồi. Vì vậy, cần thiết kế riêng hai quyết định: **khi nào alert được xem là resolved** và **khi nào hệ thống gửi thông báo resolved**.

Thời điểm phù hợp phụ thuộc vào chất lượng tín hiệu, thời gian ổn định cần thiết, mức độ ảnh hưởng tới người dùng, cách grouping và độ trễ của kênh thông báo. Với cảnh báo page, thông báo kết thúc thường rất hữu ích vì nó đóng vòng phản hồi cho người đã được đánh thức. Với cảnh báo thông tin hoặc ticket, có thể dùng cập nhật trạng thái trên dashboard hoặc hệ thống quản lý công việc thay vì gửi thêm một thông báo riêng.

## 1. Phân biệt alert resolved với resolved notification

Hai sự kiện này liên quan nhưng không xảy ra cùng một thời điểm:

- **Alert resolved:** biểu thức của alert rule không còn đúng, hoặc bộ máy cảnh báo kết thúc trạng thái firing theo logic vòng đời đã cấu hình.
- **Resolved notification:** Alertmanager hoặc nền tảng thông báo gửi một bản cập nhật tới receiver để báo rằng alert đã kết thúc.

Alert có thể đã resolved nhưng không có resolved notification nếu receiver không bật gửi thông báo kết thúc, nhóm notification bị điều khiển bởi chính sách khác hoặc kênh nhận không hỗ trợ loại thông báo này. Ngược lại, khi alert chuyển resolved, notification vẫn có thể đến trễ do `group_interval`, hàng đợi, retry hoặc độ trễ của provider.

Resolved notification cũng không phải bằng chứng rằng mọi công việc của incident đã hoàn tất. Nó chỉ xác nhận trạng thái của alert theo tín hiệu và logic đang dùng. Nếu còn backlog, giao dịch cần đối soát hoặc người dùng vẫn bị ảnh hưởng, incident có thể tiếp tục ở trạng thái monitoring sau khi alert đã resolved.

## 2. Quyết định khi nào điều kiện được xem là đã phục hồi

Trước khi cấu hình thời điểm gửi, hãy định nghĩa tiêu chí phục hồi. Không nên chỉ dựa vào một mẫu metric vừa giảm xuống dưới ngưỡng.

Một tiêu chí phục hồi có thể gồm:

1. **Tín hiệu trở lại vùng bình thường:** tỷ lệ lỗi, độ trễ hoặc burn rate giảm xuống dưới ngưỡng phục hồi.
2. **Ổn định đủ lâu:** điều kiện tốt được duy trì trong một khoảng để tránh firing/resolved liên tục.
3. **Có dữ liệu hợp lệ:** metric vẫn được thu thập, mẫu số đủ lớn và truy vấn không bị lỗi.
4. **Tác động người dùng đã chấm dứt:** luồng nghiệp vụ quan trọng hoạt động lại; có thể xác minh bằng request thật, synthetic check hoặc tín hiệu nghiệp vụ.
5. **Không còn tác vụ giảm thiểu khẩn cấp:** nếu alert chỉ đo triệu chứng kỹ thuật, cần kiểm tra backlog hoặc công việc tồn đọng trước khi thông báo sự cố đã hoàn toàn kết thúc.

Ví dụ, alert lỗi checkout firing khi tỷ lệ 5xx vượt 5%. Nếu tỷ lệ giảm còn 4,9% trong một lần scrape rồi tăng lại, đây chưa phải một dấu hiệu phục hồi đáng tin cậy. Có thể dùng cửa sổ truy vấn, `keep_firing_for` hoặc ngưỡng phục hồi riêng để tránh resolved quá sớm.

## 3. Dùng `keep_firing_for` để trì hoãn trạng thái resolved

Trong Prometheus, `keep_firing_for` giữ alert ở trạng thái firing thêm một khoảng sau khi biểu thức không còn đúng. Nó giúp tránh cảnh báo kết thúc khi metric chỉ tạm thời trở lại bình thường.

Ví dụ:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHighErrorRate
    expr: |
      sum(rate(http_requests_total{
        service="checkout", environment="production", status=~"5.."
      }[5m]))
      /
      sum(rate(http_requests_total{
        service="checkout", environment="production"
      }[5m])) > 0.05
    for: 3m
    keep_firing_for: 2m
    labels:
      severity: page
      service: checkout
    annotations:
      summary: "Tỷ lệ lỗi checkout vượt 5%"
```

Trong ví dụ này, `for: 3m` yêu cầu điều kiện lỗi kéo dài đủ ba phút trước khi alert firing. Sau khi biểu thức không còn đúng, `keep_firing_for: 2m` giữ alert firing thêm hai phút. Nếu lỗi tái xuất hiện trong khoảng giữ này, alert không tạo một chu kỳ resolved rồi firing mới.

Chọn `keep_firing_for` theo đặc tính phục hồi:

- Dùng khoảng ngắn khi metric ổn định và người trực cần biết nhanh khi đã phục hồi.
- Dùng khoảng dài hơn khi tín hiệu thường dao động hoặc có độ trễ dữ liệu đáng kể.
- Không dùng thời gian giữ quá dài để che giấu metric nhiễu; hãy sửa truy vấn, ngưỡng hoặc instrumentation nếu có thể.
- Không trì hoãn resolved cho sự cố mà người trực cần biết ngay rằng điều kiện đã thay đổi để chuyển sang bước ứng phó khác.

`keep_firing_for` ảnh hưởng thời điểm alert kết thúc, không phải bộ hẹn giờ gửi notification. Sau khi alert thực sự resolved, Alertmanager vẫn áp dụng chính sách grouping và receiver.

## 4. Bật gửi resolved notification ở receiver

Với Prometheus Alertmanager, gửi thông báo resolved được cấu hình ở receiver integration. Ví dụ webhook:

```yaml
route:
  receiver: default-receiver
  group_by: [alertname, service, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
- name: default-receiver
  webhook_configs:
  - url: "https://notify.example.invalid/alerts"
    send_resolved: true
```

`send_resolved: true` yêu cầu integration gửi notification khi alert được resolved. Nếu đặt `false` hoặc không bật theo mặc định của integration, người nhận có thể chỉ nhận page ban đầu và các lần nhắc lại mà không nhận thông báo kết thúc. Hãy cấu hình tường minh và kiểm tra hành vi của từng loại receiver, vì khả năng và mặc định có thể khác nhau giữa webhook, email, Slack hoặc các integration khác.

Không phải mọi notification đều cần gửi resolved. Có thể bật cho page tới người trực nhưng tắt cho kênh log hoặc thông báo tần suất cao. Cần thống nhất chính sách theo từng receiver để tránh gửi quá nhiều thông báo kết thúc không có giá trị.

## 5. Hiểu tác động của `group_wait`, `group_interval` và `repeat_interval`

Các tham số này điều khiển thời điểm Alertmanager gửi notification cho một nhóm alert. Chúng không thay thế `for` hay `keep_firing_for`.

| Tham số | Vai trò | Ảnh hưởng tới thông báo kết thúc |
|---|---|---|
| `group_wait` | Chờ gom các alert mới trước notification đầu tiên của nhóm | Nếu alert resolved trước khi hết thời gian chờ ban đầu, nhóm có thể không gửi notification nào; không nên dựa vào resolved message để bù cho một page chưa từng được gửi |
| `group_interval` | Khoảng chờ trước khi gửi cập nhật cho nhóm đã tồn tại | Khi trạng thái alert trong nhóm thay đổi, cập nhật resolved có thể phải đợi chu kỳ nhóm tiếp theo |
| `repeat_interval` | Khoảng thời gian nhắc lại notification khi alert vẫn còn hoạt động | Điều khiển nhắc lại firing; không phải thời gian trì hoãn resolved |
| `send_resolved` | Cho phép integration gửi trạng thái kết thúc | Quyết định receiver có nhận bản cập nhật resolved hay không |

Ví dụ một page đã được gửi lúc 10:00. Alert chuyển resolved lúc 10:02. Nếu nhóm notification chỉ được cập nhật theo `group_interval: 5m`, resolved notification có thể được gửi ở lần cập nhật nhóm tiếp theo, tùy trạng thái nhóm và lịch xử lý của Alertmanager. Người thiết kế cần kiểm thử thời điểm thực tế thay vì giả định resolved được gửi ngay khi metric vừa phục hồi.

`repeat_interval` chủ yếu quyết định lúc nhắc lại một alert vẫn firing. Không đặt repeat interval quá ngắn chỉ để tăng tốc độ gửi resolved; điều đó làm tăng notification khi sự cố còn hoạt động mà không giải quyết độ trễ của thông báo kết thúc.

## 6. Thiết kế chính sách theo mức độ cảnh báo

Không phải cảnh báo nào cũng cần cùng một cách gửi thông báo kết thúc. Có thể dùng chính sách như sau:

| Loại cảnh báo | Chính sách resolved gợi ý | Lý do |
|---|---|---|
| P1 – Page ngoài giờ | Bật resolved notification tới người đã được page và incident channel | Người trực cần biết khi tình trạng khẩn cấp kết thúc |
| P2 – Cảnh báo ưu tiên cao | Gửi resolved tới nhóm sở hữu; có thể cập nhật ticket/incident | Giúp đội nhận biết đã hết điều kiện cần phản ứng |
| P3 – Cảnh báo theo giờ làm việc | Có thể chỉ cập nhật trạng thái trên ticket hoặc dashboard | Tránh notification riêng cho mọi thay đổi nhỏ |
| P4 – Thông tin hoặc telemetry thường xuyên | Thường không gửi resolved riêng | Khối lượng thông báo có thể lớn hơn giá trị thông tin |

Đối với P1, nên gửi thông báo kết thúc tới đúng nhóm đã nhận page, kèm thời điểm phục hồi, thời lượng firing và liên kết dashboard/runbook. Nếu có incident đang mở, cập nhật incident theo trạng thái alert nhưng giữ quyền quyết định resolve/close ở quy trình incident.

## 7. Grouping và nhiều alert cùng kết thúc

Alertmanager gửi notification theo nhóm. Một nhóm có thể chứa nhiều alert cùng service hoặc cùng incident. Vì vậy, một resolved notification có thể phản ánh một alert đã kết thúc trong khi các alert khác trong nhóm vẫn firing, hoặc thông báo cả nhóm đã resolved khi không còn alert nào đang hoạt động.

Khi chọn `group_by`, hãy cân bằng giữa giảm nhiễu và giữ thông tin đủ cụ thể:

- Group theo `alertname`, `service`, `cluster` hoặc nhãn incident để gom các alert cùng sự cố.
- Tránh group quá rộng khiến một resolved message khó xác định thành phần nào đã phục hồi.
- Tránh group quá hẹp theo instance hoặc pod nếu người trực chỉ cần một cập nhật ở cấp dịch vụ.
- Giữ nhãn định danh ổn định để alert firing và resolved được ghép vào đúng nhóm.

Ví dụ, nếu ba replica cùng phát `HighErrorRate` cho checkout, người trực có thể cần một page tổng hợp và một resolved notification tổng hợp. Nếu một replica đã khỏe nhưng hai replica còn lỗi, thông báo cần thể hiện nhóm vẫn còn alert firing; không nên diễn giải rằng toàn bộ checkout đã phục hồi.

## 8. Xử lý silence, inhibition và thông báo kết thúc

Silence và inhibition ảnh hưởng việc gửi notification, không nhất thiết thay đổi trạng thái alert:

- **Silence:** chặn notification cho alert khớp điều kiện trong một khoảng thời gian. Alert vẫn có thể firing hoặc resolved ở tầng đánh giá.
- **Inhibition:** ngăn gửi alert phụ khi alert chính có mức độ nghiêm trọng cao hơn đang hoạt động và thỏa điều kiện liên quan.
- **Resolved notification:** là cập nhật trạng thái kết thúc được gửi qua receiver nếu chính sách cho phép.

Nếu alert được resolved trong thời gian silence hoặc đang bị inhibition, người trực có thể không nhận được thông báo kết thúc như mong đợi, tùy quy tắc notification và trạng thái nhóm. Không giả định một resolved message sẽ luôn vượt qua silence/inhibition. Với page P1, cần xác định ai chịu trách nhiệm theo dõi silence, thời hạn silence và cách thông báo khi silence hết hạn.

Nên đặt lý do, người tạo và thời hạn rõ ràng cho silence. Tránh silence dài hạn để giảm nhiễu mà không có người chịu trách nhiệm. Khi tạo silence để bảo trì, xác định liệu có cần gửi một thông báo kết thúc bảo trì hoặc cập nhật incident riêng sau khi công việc hoàn tất.

## 9. Phân biệt phục hồi thật với no-data

Một lỗi thường gặp là coi việc metric biến mất như bằng chứng alert đã phục hồi. Query có thể trả về vector rỗng vì service không còn traffic, target bị xóa, scrape thất bại hoặc exporter dừng hoạt động. Khi đó alert có thể chuyển resolved dù tình trạng dịch vụ chưa được xác minh.

Trước khi gửi thông báo kết thúc cho page quan trọng, nên kiểm tra:

- Mẫu số còn dữ liệu và đủ lớn để tính tỷ lệ.
- Target/exporter vẫn được scrape thành công.
- Không có lỗi query hoặc datasource.
- Synthetic check hoặc request kiểm tra độc lập xác nhận dịch vụ có thể phục vụ người dùng.
- Các tín hiệu nghiệp vụ như giao dịch thành công, backlog hoặc tuổi hàng đợi đã trở về mức bình thường nếu chúng thuộc tác động của sự cố.

Tạo alert riêng cho telemetry missing và route tới đội sở hữu nền tảng quan sát. Nếu mất dữ liệu làm mất khả năng xác minh phục hồi, hãy ghi trạng thái là “không đủ dữ liệu” hoặc “đang xác minh”, không gửi nội dung khẳng định dịch vụ đã khỏe.

## 10. Nội dung cần có trong resolved notification

Một thông báo kết thúc tốt giúp người nhận hiểu alert nào đã kết thúc, kết thúc khi nào và có cần làm bước tiếp theo hay không. Nên gồm:

- Tên alert, service, environment và severity.
- Thời điểm bắt đầu firing và thời điểm resolved.
- Thời lượng alert ở trạng thái firing.
- Giá trị/tín hiệu phục hồi hoặc cửa sổ xác nhận, nếu có.
- Phạm vi ảnh hưởng đã biết và liên kết dashboard.
- Incident liên quan, runbook và trạng thái theo dõi tiếp theo.

Ví dụ nội dung webhook hoặc message:

```text
RESOLVED: CheckoutHighErrorRate
Service: checkout
Environment: production
Severity: page
Started: 10:00 UTC
Resolved: 10:08 UTC
Duration: 8 minutes
Recovery evidence: 5xx ratio stayed below 1% for the verification window
Incident: INC-2048 (Monitoring)
Dashboard: https://monitoring.example.invalid/checkout
Next step: Verify payment backlog before closing the incident
```

Không đưa thông tin nhạy cảm hoặc dữ liệu người dùng vào notification. Link nên trỏ tới dashboard/runbook có quyền truy cập phù hợp.

## 11. Ví dụ timeline cho thời điểm gửi thông báo kết thúc

Giả sử alert `CheckoutHighErrorRate` có `for: 3m`, `keep_firing_for: 2m`, Alertmanager `group_wait: 30s`, `group_interval: 5m` và receiver bật `send_resolved: true`:

| Thời điểm | Diễn biến | Ý nghĩa |
|---|---|---|
| 10:00 | Điều kiện lỗi bắt đầu vượt ngưỡng | Alert chuyển pending |
| 10:03 | Điều kiện vẫn đúng đủ `for` | Alert chuyển firing |
| 10:03:30 | Hết `group_wait`, page đầu tiên được gửi | Người trực nhận cảnh báo |
| 10:05 | Metric bắt đầu xuống dưới ngưỡng | Chưa resolved ngay; `keep_firing_for` bắt đầu |
| 10:07 | Điều kiện vẫn tốt hết thời gian giữ | Alert chuyển resolved |
| Sau đó | Alertmanager xử lý cập nhật nhóm theo `group_interval` và receiver | Resolved notification được gửi theo lịch xử lý thực tế |

Thời điểm trên là ví dụ minh họa; lịch gửi chính xác còn phụ thuộc thời điểm Alertmanager nhận alert, trạng thái các alert khác trong group, chu kỳ xử lý nhóm, retry và độ trễ receiver. Cần đo end-to-end trong môi trường staging để xác định độ trễ thực tế.

## 12. Kiểm thử resolved notification

Kiểm thử cả điều kiện chuyển trạng thái lẫn thời điểm notification tới người nhận:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Alert chưa từng firing vì điều kiện hết trước `for` | Không gửi page hoặc resolved notification không cần thiết |
| Alert firing rồi phục hồi ổn định | Gửi resolved nếu receiver bật `send_resolved` |
| Metric chỉ phục hồi thoáng qua | `keep_firing_for` hoặc logic phục hồi giữ alert firing; không gửi resolved quá sớm |
| Alert resolved nhưng receiver tắt `send_resolved` | Alert state kết thúc nhưng không có resolved notification ở receiver đó |
| Nhiều alert trong một group, một alert resolved | Notification phản ánh đúng alert còn firing và alert đã resolved theo cấu hình group |
| Tất cả alert trong group resolved | Gửi thông báo nhóm kết thúc nếu chính sách receiver cho phép |
| Alert resolved trong thời gian silence | Xác minh hành vi thực tế; không giả định resolved message luôn được gửi |
| Query trả về rỗng hoặc scrape mất | Phát hiện no-data/telemetry missing; không khẳng định dịch vụ phục hồi |
| Receiver hoặc webhook lỗi | Retry/fallback và ghi nhận delivery failure theo khả năng nền tảng |
| Alert tái phát ngay sau resolved | Tạo lại firing notification theo fingerprint/grouping, không làm mất lịch sử sự cố |

Checklist trước khi bật:

- [ ] Có tiêu chí phục hồi rõ ràng và có dữ liệu xác minh.
- [ ] `keep_firing_for` phù hợp với độ dao động và mục tiêu thông báo.
- [ ] Receiver đã bật/tắt `send_resolved` theo đúng chính sách.
- [ ] `group_wait`, `group_interval` và `repeat_interval` được hiểu đúng và đã kiểm thử.
- [ ] Grouping giữ đủ thông tin để hiểu alert nào đã resolved.
- [ ] Silence/inhibition không làm mất thông báo kết thúc quan trọng mà không có quy trình thay thế.
- [ ] No-data và lỗi telemetry được phân biệt với phục hồi thật.
- [ ] Resolved message có thời điểm, thời lượng, bằng chứng và liên kết hữu ích.
- [ ] Đường truyền notification đã được kiểm thử từ alert rule tới thiết bị/kênh nhận.
- [ ] Có cách theo dõi notification gửi trễ, thất bại hoặc bị lặp.

## 13. Đo chất lượng thời điểm gửi thông báo kết thúc

Theo dõi các chỉ số sau để điều chỉnh vòng đời:

- **Resolve detection delay:** thời gian từ lúc tín hiệu thực tế đạt tiêu chí phục hồi tới lúc alert chuyển resolved.
- **Resolved notification delay:** thời gian từ lúc alert resolved tới lúc receiver gửi và người nhận nhận được thông báo.
- **Premature resolve rate:** tỷ lệ alert resolved rồi firing lại trong một khoảng ngắn.
- **Missing resolved rate:** tỷ lệ alert page đã kết thúc nhưng người nhận không có thông báo kết thúc theo chính sách.
- **Notification delivery failure:** số resolved notification không gửi được hoặc bị retry kéo dài.
- **Noise ratio:** số thông báo kết thúc không tạo giá trị hoặc gây nhầm lẫn cho người nhận.

Nếu resolved notification đến quá muộn, kiểm tra `group_interval`, hàng đợi, retry và receiver latency. Nếu thông báo đến quá sớm rồi alert tái phát, xem lại điều kiện phục hồi, `keep_firing_for` và độ ổn định của metric. Nếu người trực không nhận được thông báo kết thúc, kiểm tra `send_resolved`, silence/inhibition và trạng thái delivery của integration.

Thông báo kết thúc nên được gửi sau khi alert có đủ bằng chứng để chuyển sang resolved và theo đúng lịch xử lý notification của hệ thống. Khi tách bạch thời điểm phục hồi với thời điểm gửi, đồng thời kiểm thử cả hai, đội trực sẽ biết khi nào điều kiện cảnh báo đã kết thúc mà không nhầm lẫn điều đó với việc toàn bộ incident đã được đóng.
