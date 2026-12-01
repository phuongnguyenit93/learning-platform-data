# Kiểm tra cảnh báo được mở lại sau khi hết thời hạn

Silence giúp đội vận hành tạm ngừng thông báo trong một khoảng thời gian có chủ đích, chẳng hạn khi bảo trì, triển khai hoặc xử lý một incident đã được xác nhận. Nhưng hết thời hạn silence không có nghĩa dịch vụ đã phục hồi. Nếu điều kiện cảnh báo vẫn đúng, alert vẫn có thể ở trạng thái firing và đủ điều kiện gửi notification trở lại.

Trong `DEVOPS_ALERTING_STRATEGY`, cần kiểm tra vòng đời này để tránh hai tình huống: cảnh báo vẫn bị im lặng sau khi đội nghĩ rằng thời gian tạm tắt đã kết thúc, hoặc người trực tưởng rằng silence expiry tự động gửi page ngay lập tức trong khi notification còn phụ thuộc vào lịch group và trạng thái gửi trước đó. Bài học này giải thích trạng thái alert khi silence hết hạn, cách notification được mở lại, mối liên hệ với inhibition và repeat timing, cùng quy trình kiểm thử an toàn.

## 1. Silence tạm ngừng notification, không dừng alert rule

Silence là một quy tắc tạm thời trong Alertmanager để ngăn gửi notification cho những alert khớp các matcher đã khai báo. Trong thời gian silence có hiệu lực:

- Prometheus vẫn đánh giá alert rule theo chu kỳ bình thường.
- Alert vẫn có thể chuyển từ pending sang firing hoặc từ firing sang resolved.
- Alertmanager vẫn nhận và hiển thị trạng thái alert.
- Các notification khớp silence bị chặn trong khoảng thời gian silence có hiệu lực.
- Silence không sửa metric, không thay đổi ngưỡng và không khắc phục nguyên nhân sự cố.

Ví dụ, một cảnh báo `HighErrorRate` vẫn firing khi đội đang bảo trì gateway. Tạo silence trong 30 phút chỉ ngăn thông báo gửi tới receiver trong thời gian đó. Nếu tỷ lệ lỗi vẫn cao sau khi 30 phút kết thúc, alert vẫn firing và có thể được thông báo lại theo lịch notification.

Điểm cần nhớ: **silence hết hạn không làm alert chuyển từ resolved sang firing; alert có thể đã firing liên tục trong suốt thời gian bị silence.** Điều được mở lại là khả năng gửi notification.

## 2. Những mốc thời gian của một silence

Một silence thường có các thông tin:

- **Matchers:** điều kiện xác định alert nào bị tạm ngừng notification.
- **Starts at:** thời điểm silence bắt đầu có hiệu lực.
- **Ends at:** thời điểm silence hết hạn.
- **Created by:** người hoặc hệ thống tạo silence.
- **Comment:** lý do và ngữ cảnh của việc tạm ngừng.
- **Silence ID:** định danh để tra cứu, cập nhật hoặc kết thúc silence.

Ví dụ, đội trực tạo silence cho service checkout ở production trong vùng đang bảo trì:

```text
Matchers:
  service = "checkout"
  environment = "production"
  region = "ap-southeast-1"

Starts at: 2026-12-01 10:00 ICT
Ends at:   2026-12-01 10:30 ICT
Created by: payments-oncall
Comment: Bảo trì payment gateway theo change CHG-2048
```

Các mốc thời gian phải có timezone rõ ràng. Nếu lịch bảo trì được ghi theo UTC nhưng người trực đọc theo giờ địa phương, hãy lưu và hiển thị thời điểm có offset để tránh kết thúc silence sớm hoặc muộn ngoài dự kiến.

## 3. Điều gì xảy ra khi silence hết hạn?

Khi thời điểm `Ends at` đã qua, silence không còn khớp như một silence đang hoạt động. Alertmanager có thể xem các alert tương ứng là đủ điều kiện notification trở lại, nếu chúng vẫn firing và không bị silence hoặc inhibition khác chặn.

Ví dụ timeline:

| Thời điểm | Trạng thái alert | Trạng thái silence | Hành vi notification |
|---|---|---|---|
| 10:00 | `HighErrorRate` firing | Silence bắt đầu | Notification bị chặn |
| 10:15 | Alert vẫn firing | Silence còn hiệu lực | Notification tiếp tục bị chặn |
| 10:25 | Alert resolved | Silence còn hiệu lực | Không có page mới; alert đã phục hồi |
| 10:30 | Alert đã resolved | Silence hết hạn | Không có alert firing để gửi lại |

Trong trường hợp này, hết silence không tạo notification firing vì alert đã resolved trước đó. Receiver có thể đã không nhận notification resolved nếu notification đó cũng bị silence trong thời gian có hiệu lực; cần kiểm tra trạng thái trong Alertmanager hoặc incident system.

Trường hợp khác:

| Thời điểm | Trạng thái alert | Trạng thái silence | Hành vi notification |
|---|---|---|---|
| 10:00 | `HighErrorRate` firing | Silence bắt đầu | Notification bị chặn |
| 10:15 | Alert vẫn firing | Silence còn hiệu lực | Không gửi notification |
| 10:30 | Alert vẫn firing | Silence hết hạn | Alert đủ điều kiện notification trở lại |
| Sau 10:30 | Alert tiếp tục firing | Không còn silence | Notification có thể được gửi theo lịch group/repeat và notification log |

Không nên hứa rằng page sẽ được gửi đúng vào giây silence hết hạn. Thời điểm thực tế còn phụ thuộc group đã được thông báo trước đó hay chưa, `group_interval`, `repeat_interval`, notification log, route và receiver. Nếu yêu cầu vận hành là phải page ngay khi maintenance window kết thúc mà alert vẫn firing, hãy kiểm thử hành vi của phiên bản và cấu hình đang chạy, sau đó thiết kế một kiểm tra hoặc quy trình xác nhận riêng.

## 4. Silence hết hạn không giống alert resolved

Hai trạng thái cần được phân biệt rõ:

| Trạng thái | Ý nghĩa | Điều cần làm |
|---|---|---|
| Silence expired | Quy tắc tạm ngừng notification đã hết thời gian | Kiểm tra alert còn firing không và notification có được gửi lại không |
| Alert resolved | Điều kiện alert không còn đúng hoặc alert đã kết thúc theo dữ liệu nhận được | Xác nhận SLI ổn định và xử lý việc hậu kiểm còn lại |
| Incident closed | Quy trình incident đã được người có trách nhiệm đóng | Xác nhận không còn hành động bắt buộc hoặc ticket liên quan |

Silence expired không tự resolve alert. Alert resolved cũng không tự động đóng incident hoặc ticket. Hệ thống cần giữ rõ ba vòng đời này để không tạo cảm giác sự cố đã kết thúc chỉ vì thông báo bị tạm dừng hoặc điều kiện metric đã trở lại bình thường.

## 5. Kiểm tra alert còn firing trước khi hết silence

Không đợi tới sau khi silence hết hạn mới bắt đầu tìm hiểu. Trước khi kết thúc maintenance window, người tạo silence hoặc owner của dịch vụ nên kiểm tra:

1. Alert nào đang khớp silence và trạng thái hiện tại của từng alert.
2. SLI/SLO, error rate, latency và traffic có trở lại mức bình thường chưa.
3. Nguyên nhân dự kiến có được xử lý không, ví dụ dependency đã phục hồi hoặc rollout đã hoàn tất.
4. Có alert mới nào xuất hiện trong cùng service/region nhưng không thuộc kế hoạch bảo trì không.
5. Silence có matcher quá rộng khiến cảnh báo độc lập bị tạm ngừng không.
6. Có silence khác hoặc inhibition rule nào vẫn đang chặn notification không.
7. Owner trực tiếp đã xác nhận việc kết thúc maintenance chưa.

Nếu alert đã resolved, kiểm tra dữ liệu và notification resolved theo chính sách. Nếu alert vẫn firing, cần quyết định tiếp tục điều tra, gia hạn silence có lý do hoặc để notification trở lại. Không gia hạn chỉ để tránh nhận page khi chưa có người chịu trách nhiệm theo dõi.

## 6. Gia hạn hoặc kết thúc silence có kiểm soát

Silence có thể được gia hạn khi công việc bảo trì thực sự cần thêm thời gian, nhưng việc gia hạn phải có lý do, owner và thời hạn mới. Trước khi gia hạn:

- Xác nhận alert nào vẫn firing và vì sao.
- Xác định có đang che một tác động người dùng ngoài phạm vi bảo trì không.
- Kiểm tra SLO và error budget trong thời gian silence.
- Ghi comment cập nhật về công việc còn lại và người chịu trách nhiệm.
- Đặt `Ends at` mới ngắn nhất có thể theo kế hoạch thực tế.
- Lập bước kiểm tra lại trước khi hết hạn mới.

Nếu công việc hoàn thành sớm, có thể kết thúc silence trước `Ends at` để notification được phép hoạt động trở lại. Nếu silence đã hết hạn, không cần tạo một silence mới chỉ để “mở lại” alert; hãy xác minh trạng thái alert và đường notification.

Không tạo silence dài vô thời hạn hoặc không có comment. Một silence không có owner và thời điểm review sẽ biến thành điểm mù vận hành.

## 7. Phân biệt silence với inhibition

Silence và inhibition đều có thể ngăn notification, nhưng điều kiện và vòng đời khác nhau:

| Cơ chế | Khi nào chặn notification? | Khi nào được gỡ? |
|---|---|---|
| Silence | Khi alert khớp matcher và thời gian silence đang hiệu lực | Khi hết hạn hoặc được kết thúc/chỉnh sửa |
| Inhibition | Khi alert nguồn đang hoạt động và các nhãn liên quan khớp quy tắc | Khi alert nguồn không còn thỏa điều kiện inhibition hoặc quan hệ nhãn không còn khớp |

Ví dụ: alert `RegionDown` có thể inhibition các alert `ServiceUnhealthy` trong cùng region. Khi `RegionDown` resolved, các alert service-level vẫn firing có thể đủ điều kiện gửi notification trở lại. Việc đó không phụ thuộc silence expiry, trừ khi các alert cũng đang khớp một silence khác.

Một alert có thể đồng thời bị silence và inhibition. Khi silence hết hạn nhưng inhibition vẫn còn hiệu lực, notification vẫn bị chặn. Vì vậy, kiểm tra “silence đã hết hạn” chưa đủ để kết luận notification sẽ được gửi. Cần xem cả matcher, inhibition source và trạng thái alert.

## 8. Ảnh hưởng của group timing và notification log

Alertmanager gom alert theo route và `group_by`. Các mốc thời gian quan trọng gồm:

- `group_wait`: thời gian chờ trước notification đầu tiên của một group mới.
- `group_interval`: thời gian điều tiết notification cập nhật cho group đã được thông báo.
- `repeat_interval`: thời gian nhắc lại nếu group vẫn còn alert firing.

Silence expiry chỉ loại bỏ một điều kiện chặn notification. Nó không đặt lại mọi bộ đếm group và không xóa lịch sử notification đã gửi. Nếu group đã gửi page trước khi silence được tạo, lần thông báo tiếp theo có thể phụ thuộc vào lịch repeat và trạng thái notification log. Nếu group chưa từng gửi notification vì alert bị silence ngay từ đầu, lần gửi đầu tiên sau khi silence hết hạn có thể theo nhịp xử lý của group và route.

Do đó, hãy kiểm thử trên đúng phiên bản Alertmanager và receiver đang dùng. Không suy ra thời điểm page chỉ từ `Ends at` hoặc `repeat_interval` riêng lẻ.

## 9. Kiểm tra silence bằng giao diện và API

Trong giao diện Alertmanager, mở phần Silences và kiểm tra:

- Silence đang active, pending hay expired.
- Matcher chính xác và số alert đang khớp.
- Người tạo, comment và thời điểm kết thúc.
- Silence có bị thay thế hoặc gia hạn bởi một silence khác không.

Khi dùng API hoặc công cụ quản trị, hãy truy vấn theo Silence ID hoặc matcher cụ thể. Không dựa vào một danh sách silence tổng quát mà không xác nhận alert mục tiêu có thực sự khớp hay không. Một silence có thể còn active nhưng không còn khớp alert mới do label đã thay đổi; ngược lại, matcher rộng có thể khớp nhiều alert hơn dự kiến.

Nếu có nhiều replica Alertmanager, kiểm tra trạng thái silence trên cluster và tình trạng đồng bộ giữa các replica theo cấu hình HA. Notification có thể bị trùng hoặc bị chặn không nhất quán nếu cluster membership hoặc gossip chưa ổn định.

## 10. Thiết kế matcher đủ hẹp

Silence nên nhắm đúng phạm vi công việc. Ví dụ matcher:

```text
alertname = "CheckoutHighErrorRate"
service = "checkout"
environment = "production"
region = "ap-southeast-1"
```

Tránh chỉ dùng matcher `service="checkout"` nếu silence chỉ phục vụ một vùng hoặc một alert cụ thể. Matcher quá rộng có thể chặn cả alert độc lập, ví dụ lỗi database hoặc security alert của cùng service.

Nếu dùng regex, kiểm tra tập giá trị thực tế mà regex sẽ khớp. Matcher có thể hỗ trợ exact, regex và trạng thái match-empty tùy cú pháp/phiên bản; hãy xác nhận trong tài liệu Alertmanager của phiên bản đang triển khai. Không dùng matcher có thể khớp label vắng mặt nếu mục tiêu là một giá trị cụ thể.

## 11. Ví dụ quy trình maintenance có thời hạn

Giả sử đội Payments bảo trì dependency gateway từ 10:00 đến 10:30 ICT. Trước khi tạo silence:

1. Tạo change record và chỉ định người phụ trách.
2. Xác định chính xác alert dự kiến bị ảnh hưởng.
3. Kiểm tra các SLI khác vẫn cần giám sát trong maintenance.
4. Tạo silence với matcher cụ thể, comment chứa change ID và thời gian kết thúc.
5. Theo dõi dashboard trong suốt maintenance; silence không thay thế giám sát.
6. Trước 10:30, xác nhận gateway đã khỏe và test giao dịch tổng hợp.
7. Nếu alert đã resolved, kiểm tra notification và SLI phục hồi.
8. Nếu alert còn firing, không mặc định gia hạn; xác minh tác động và quyết định để notification trở lại hoặc gia hạn có phê duyệt.
9. Sau khi silence hết hạn, xác nhận alert firing còn lại được gửi tới đúng receiver.
10. Ghi nhận kết quả vào change/incident record.

Thông báo cho đội trực về thời điểm silence hết hạn và người chịu trách nhiệm kiểm tra. Với page quan trọng, nên có một bước nhắc trước khi hết hạn để tránh khoảng trống giám sát do mọi người nghĩ rằng silence tự xử lý trạng thái alert.

## 12. Ví dụ kiểm thử alert được thông báo lại

Một bài kiểm thử có thể dùng alert thử nghiệm `SilenceExpiryTest` với label riêng để không ảnh hưởng cảnh báo production:

```yaml
groups:
  - name: silence-lifecycle-test
    rules:
      - alert: SilenceExpiryTest
        expr: vector(1)
        labels:
          service: alerting-test
          environment: staging
          severity: warning
          team: observability
        annotations:
          summary: "Kiểm thử notification sau silence expiry"
          runbook: "/runbooks/observability/silence-expiry-test"
```

Trong môi trường staging:

1. Nạp rule và xác nhận alert chuyển firing.
2. Tạo silence ngắn, ví dụ một hoặc hai phút, khớp chính xác `alertname`, `service` và `environment`.
3. Xác nhận notification bị chặn trong thời gian silence.
4. Giữ biểu thức `vector(1)` tiếp tục đúng để alert vẫn firing.
5. Đợi silence hết hạn và quan sát trạng thái alert, notification log, receiver và thời điểm notification thực tế.
6. Xác nhận notification được gửi lại theo hành vi group/repeat của cấu hình đang chạy.
7. Thay biểu thức để alert resolved và kiểm tra notification resolved nếu receiver bật `send_resolved`.
8. Xóa rule thử nghiệm sau khi hoàn tất và xác nhận không còn alert test.

Không chạy kiểm thử này trên production bằng matcher rộng hoặc receiver paging thật. Dùng receiver staging, label riêng và người nhận đã được thông báo trước.

## 13. Kiểm thử inhibition được gỡ

Silence expiry không kiểm tra được đầy đủ trường hợp inhibition. Hãy tạo hai alert thử nghiệm:

- `TestParentDown` đại diện alert nguồn.
- `TestChildDegraded` đại diện alert bị inhibition khi `TestParentDown` đang firing và các nhãn `service`/`region` khớp.

Quy trình:

1. Cho child firing trước và xác nhận notification child được gửi nếu chưa có parent.
2. Cho parent firing và xác nhận child bị inhibition theo rule.
3. Giữ child firing, sau đó làm parent resolved.
4. Quan sát child có trở lại trạng thái đủ điều kiện notification không.
5. Kiểm tra group timing và notification log để xác định thời điểm gửi thực tế.
6. Xác nhận alert độc lập ở region khác không bị inhibition nhầm.

Alert phụ vẫn tồn tại khi bị inhibition. Khi alert nguồn kết thúc, child có thể được thông báo lại nếu còn firing và không bị silence hoặc điều kiện khác chặn.

## 14. Những lỗi thường gặp

- **Nghĩ silence expiry resolve alert:** silence chỉ tạm ngừng notification; alert rule vẫn hoạt động.
- **Giả định page gửi đúng lúc `Ends at`:** thời điểm gửi còn phụ thuộc group timing, notification log, route và receiver.
- **Không kiểm tra inhibition:** silence hết hạn nhưng alert vẫn bị alert nguồn khác inhibition.
- **Gia hạn silence mà không xác nhận tác động:** có thể che một incident đang tiếp diễn.
- **Matcher quá rộng:** alert độc lập cùng service hoặc region bị tạm ngừng ngoài ý muốn.
- **Không có owner/comment:** không ai biết vì sao silence tồn tại hoặc ai phải kiểm tra khi hết hạn.
- **Nhầm resolved alert với incident đóng:** metric phục hồi nhưng việc hậu kiểm có thể còn mở.
- **Không bật hoặc kiểm tra resolved notification:** người nhận không thấy thông tin phục hồi qua receiver.
- **Chỉ thử silence, không thử inhibition:** hai cơ chế có điều kiện gỡ khác nhau.
- **Không kiểm tra HA:** trạng thái silence hoặc notification có thể không đồng nhất giữa các replica nếu cluster lỗi.

## 15. Danh sách kiểm tra trước và sau khi silence hết hạn

Trước khi tạo hoặc gia hạn:

- Matcher có giới hạn đúng alert, service, environment và region không?
- Lý do, owner, change/incident ID và `Ends at` có rõ ràng không?
- Các SLI/SLO và cảnh báo độc lập nào vẫn phải được theo dõi?
- Có lịch nhắc và người chịu trách nhiệm kiểm tra trước khi hết hạn không?

Khi gần hết hạn hoặc sau khi hết hạn:

- Silence đã expired hay vẫn active do được gia hạn?
- Alert mục tiêu còn firing, đã resolved hay mất dữ liệu?
- Có silence khác hoặc inhibition nào vẫn đang chặn không?
- Group đã được thông báo trước đó chưa; `group_interval` và `repeat_interval` ảnh hưởng thế nào?
- Notification có tới đúng receiver và người trực không?
- Incident/ticket có được cập nhật đúng trạng thái không?
- Có cần điều chỉnh matcher, thời hạn hoặc quy trình nhắc trước khi hết hạn không?

Kiểm tra cảnh báo được mở lại sau khi hết thời hạn giúp bảo đảm việc tạm ngừng notification có điểm kết thúc rõ ràng. Khi alert state, silence state, inhibition và notification timing được kiểm tra riêng, đội vận hành có thể kết thúc maintenance mà không để cảnh báo quan trọng tiếp tục bị che khuất hoặc kỳ vọng sai rằng hết silence đồng nghĩa dịch vụ đã phục hồi.
