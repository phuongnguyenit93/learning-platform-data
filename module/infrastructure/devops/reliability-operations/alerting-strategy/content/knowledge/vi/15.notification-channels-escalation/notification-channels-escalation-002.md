# Thiết lập chuỗi chuyển cấp khi chưa có người xác nhận

Một cảnh báo page chỉ có giá trị khi có người nhận trách nhiệm xử lý. Notification được gửi thành công tới điện thoại hoặc ứng dụng chưa chứng minh rằng người trực đã nhìn thấy và nhận xử lý. Nếu primary đang ngủ, mất kết nối, nghỉ đột xuất hoặc không phản hồi, sự cố có thể tiếp tục ảnh hưởng người dùng trong khi alert vẫn nằm ở trạng thái firing. Vì vậy, hệ thống trực cần một **chuỗi chuyển cấp (escalation chain)** có thời hạn rõ ràng và người nhận kế tiếp được xác định trước.

Trong **DEVOPS_ALERTING_STRATEGY**, escalation nối định tuyến cảnh báo với lịch trực, kênh thông báo, acknowledgement và quy trình incident response. Mục tiêu là bảo đảm cảnh báo có mức khẩn cấp cao được một người có trách nhiệm xác nhận trong thời gian quy định; nếu chưa có xác nhận, hệ thống chuyển tới người hoặc vai trò tiếp theo. Chuỗi này cần có owner, lịch dự phòng, điều kiện dừng, xử lý khi receiver lỗi và kiểm thử định kỳ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt notification delivery, acknowledgement, ownership và resolution.
2. Thiết kế chuỗi primary, secondary và escalation target khi không có người xác nhận.
3. Chọn kênh thông báo theo severity, mức độ khẩn cấp và khả năng tiếp cận người trực.
4. Đặt thời hạn acknowledgement và chuyển cấp dựa trên tác động người dùng cùng mục tiêu phản hồi.
5. Phân biệt trách nhiệm của Alertmanager với nền tảng on-call/incident management.
6. Xử lý lịch trực, thay ca, nghỉ phép, receiver lỗi, alert lặp và bàn giao sự cố.
7. Kiểm thử end-to-end từ alert firing tới acknowledgement hoặc escalation thành công.

## 1. Phân biệt gửi notification, acknowledgement và resolution

Ba trạng thái thường bị nhầm lẫn nhưng có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Điều nó không chứng minh |
|---|---|---|
| **Delivery** | Hệ thống notification đã gửi hoặc provider đã chấp nhận thông điệp | Người trực đã đọc, hiểu hoặc nhận xử lý |
| **Acknowledgement (ack)** | Một người trực xác nhận rõ ràng rằng họ nhận trách nhiệm xử lý | Sự cố đã được khắc phục hoặc alert đã resolved |
| **Resolution** | Điều kiện cảnh báo đã hết hoặc incident được đóng theo quy trình | Người trực đã ack trước đó, trừ khi hệ thống ghi nhận riêng |

Ví dụ, webhook trả HTTP 200 chỉ cho biết endpoint nhận request. Push notification được đánh dấu delivered cũng không chắc người trực đã mở ứng dụng. Một page chỉ được xem là acknowledged khi nền tảng on-call ghi nhận hành động ack của một người dùng hoặc vai trò được phép.

Ack thường dừng việc chuyển cấp tự động cho incident đó, nhưng không tự động xóa alert hoặc khắc phục dịch vụ. Người đã ack vẫn phải điều tra, cập nhật incident và theo dõi cho tới khi bàn giao hoặc xử lý xong. Khi metric trở về bình thường, Prometheus/Alertmanager có thể gửi trạng thái resolved; đó là sự kiện khác với ack.

## 2. Chuỗi escalation hoạt động như thế nào?

Một chuỗi cơ bản có thể gồm:

1. **Primary on-call:** người trực chính nhận page đầu tiên và có thời hạn xác nhận.
2. **Secondary/backup on-call:** nhận page nếu primary không ack trước thời hạn.
3. **Team lead hoặc service owner:** được chuyển cấp nếu cả primary và backup chưa nhận trách nhiệm hoặc sự cố cần quyền quyết định cao hơn.
4. **Incident commander / central on-call:** điều phối khi phạm vi ảnh hưởng lớn, chưa rõ owner hoặc cần phối hợp nhiều đội.

Ví dụ thời gian minh họa cho một page production nghiêm trọng:

| Mốc | Hành động | Người nhận |
|---|---|---|
| T+0 | Tạo incident và gửi page đầu tiên | Primary on-call |
| T+5 phút | Nếu chưa ack, gửi page tiếp theo | Secondary on-call |
| T+10 phút | Nếu vẫn chưa ack, chuyển cấp | Team lead hoặc service owner |
| T+15 phút | Nếu vẫn chưa có người nhận, báo central on-call/incident commander | Vai trò điều phối |

Các mốc này không phải tiêu chuẩn áp dụng cho mọi tổ chức. Hãy chọn theo mức độ ảnh hưởng, tốc độ tiêu thụ error budget, thời gian người dùng có thể chịu ảnh hưởng và cam kết phản hồi. Một sự cố thanh toán trên diện rộng có thể cần thời hạn ngắn hơn cảnh báo suy giảm nhẹ của một chức năng ít quan trọng.

Escalation chain phải xác định rõ ai nhận ở mỗi bước, kênh nào được dùng, thời hạn tính từ mốc nào và điều gì xảy ra nếu người nhận tiếp theo cũng không phản hồi. Một danh sách tên người mà không gắn với lịch trực hiện hành sẽ nhanh chóng lỗi thời.

## 3. Alertmanager và nền tảng on-call có trách nhiệm khác nhau

Alertmanager xử lý labels, routing, grouping, inhibition, silence và lịch gửi notification. Các tham số như `group_wait`, `group_interval` và `repeat_interval` điều khiển thời điểm gom nhóm, gửi cập nhật và nhắc lại notification.

Alertmanager không tự quản lý lịch trực theo ca và không có cơ chế acknowledgement-aware escalation đầy đủ chỉ bằng `repeat_interval`. Việc “nếu primary chưa ack sau 5 phút thì page secondary” thường thuộc nền tảng on-call hoặc incident management. Nền tảng đó quản lý người trực, lịch ca, ack, escalation policy, trạng thái incident và bàn giao.

Một luồng điển hình:

~~~mermaid
flowchart TD
    A[Prometheus đánh giá alert rule] --> B[Alertmanager nhận alert]
    B --> C[Route theo service và severity]
    C --> D[Pager / on-call integration]
    D --> E[Tạo incident và page primary]
    E --> F{Có acknowledgement?}
    F -- Có --> G[Primary nhận trách nhiệm]
    F -- Không --> H[Hết ack timeout]
    H --> I[Page secondary]
    I --> J{Có acknowledgement?}
    J -- Có --> K[Secondary nhận trách nhiệm]
    J -- Không --> L[Chuyển cấp team lead / incident commander]
    G --> M[Điều tra, cập nhật và khắc phục]
    K --> M
    L --> M
    M --> N[Alert resolved / incident đóng theo policy]
~~~

Alertmanager gửi event tới nền tảng on-call; nền tảng on-call điều phối acknowledgement và escalation. Cần kiểm tra tích hợp cụ thể của tổ chức để biết trạng thái firing, resolved, dedup key và callback được ánh xạ ra sao.

## 4. Chọn kênh thông báo theo mức độ khẩn cấp

Không có một kênh duy nhất phù hợp cho mọi loại cảnh báo. Chọn kênh theo yêu cầu phản hồi và xác suất người trực tiếp nhận được thông điệp.

| Kênh | Phù hợp khi | Giới hạn cần tính đến |
|---|---|---|
| **Ứng dụng on-call / push** | Page chính tới người đang trực, có ack trong ứng dụng | Phụ thuộc thiết bị, kết nối dữ liệu, quyền notification và cấu hình app |
| **Cuộc gọi thoại** | Cần thu hút chú ý khi push chưa được ack hoặc sự cố rất nghiêm trọng | Có thể bị chặn, chuyển voicemail hoặc làm phiền nếu severity đặt sai |
| **SMS** | Kênh dự phòng khi app hoặc dữ liệu di động không sẵn sàng | Có thể trễ, giới hạn nội dung và khó truyền đủ ngữ cảnh |
| **Chat channel** | Phối hợp nhóm, chia sẻ timeline và cập nhật incident | Tin nhắn có thể bị trôi; không nên là bằng chứng ack nếu không có tích hợp xác nhận |
| **Email** | Ticket, báo cáo và cảnh báo không cần phản hồi tức thời | Không phù hợp làm kênh page duy nhất |
| **Ticket / work queue** | Công việc cần theo dõi, có owner và hạn xử lý | Không thay thế page khi cần phản ứng ngay |

Với `page`, thường dùng ứng dụng on-call hoặc cuộc gọi có acknowledgement; SMS có thể là kênh bổ sung theo chính sách. Với `ticket` hoặc `warning`, ticket/email/chat có thể phù hợp hơn. Không gửi mọi alert qua mọi kênh cùng lúc nếu không có lý do: fan-out không kiểm soát làm người trực mệt mỏi và khó biết kênh nào cần phản hồi.

## 5. Thiết kế policy theo severity

Severity nên phản ánh tác động và thời gian phản hồi cần thiết, không dựa vào việc người trực đang rảnh hay không.

| Severity | Ví dụ tác động | Kênh và phản hồi gợi ý |
|---|---|---|
| `page` / critical | SLO bị tiêu thụ nhanh, giao dịch quan trọng thất bại trên diện rộng | Page primary ngay; ack timeout ngắn; escalation tới secondary và incident commander |
| `ticket` / high | Suy giảm cần xử lý sớm nhưng chưa cần đánh thức người trực | Tạo ticket có owner và SLA; notify đội trong giờ làm việc |
| `warning` | Xu hướng rủi ro hoặc capacity có thể chạm ngưỡng | Dashboard, chat hoặc ticket theo lịch review |
| `info` | Sự kiện vận hành không cần phản hồi | Ghi nhận hoặc dashboard |

Ví dụ, một page khi checkout error ratio vượt ngưỡng fast-burn cần người trực phản hồi ngay. Một cảnh báo dung lượng đĩa dự báo chạm ngưỡng trong hai tuần có thể tạo ticket. Không đặt escalation chain nhiều cấp cho `info`; điều đó làm loãng kênh khẩn cấp.

## 6. Xác định thời hạn acknowledgement

Ack timeout cần được tính từ một mốc có thể kiểm chứng, thường là lúc nền tảng on-call tạo incident hoặc gửi page thành công theo hợp đồng tích hợp. Cần quy định rõ hệ thống tính từ thời điểm tạo incident, lần gửi đầu hay lúc provider xác nhận nhận request.

Khi chọn thời hạn, cân nhắc:

- **Tác động người dùng:** lỗi đang làm người dùng không thể hoàn tất hành trình hay chỉ là tín hiệu sớm?
- **Tốc độ suy giảm:** error budget có thể cạn trong vài phút hay vài giờ?
- **Mức độ khẩn cấp:** page có cần người nhận trong vài phút hay có thể chờ trong giờ làm việc?
- **Khả năng tiếp nhận:** người trực có đủ thời gian để mở alert, xem ngữ cảnh và xác nhận không?
- **Độ tin cậy kênh:** push, voice, SMS có thể có độ trễ khác nhau.
- **Khả năng điều phối:** nếu primary không có mặt, secondary có thực sự sẵn sàng nhận không?

Không đặt timeout quá ngắn khiến hệ thống page nhiều người trước khi primary có cơ hội phản hồi. Cũng không đặt quá dài khiến sự cố nghiêm trọng không được chú ý. Hãy đo thời gian acknowledgement thực tế và review theo dữ liệu sự cố.

Một chính sách nên ghi rõ:

- Ack timeout cho từng severity.
- Số lần thử hoặc thời gian chờ trước khi đổi kênh.
- Khi nào chuyển sang secondary.
- Khi nào chuyển tới manager hoặc incident commander.
- Hành vi khi người nhận bấm “decline” hoặc chuyển giao.
- Hành vi khi incident được resolve trước khi hết timeout.

## 7. Lịch trực và tính sẵn sàng của người nhận

Escalation chỉ hoạt động nếu hệ thống chọn đúng người tại đúng thời điểm. Lịch trực cần bao phủ múi giờ, ngày nghỉ, ngày lễ và thay ca.

Một lịch trực tốt cần:

- **Primary và secondary rõ ràng:** mỗi ca có người chính và người dự phòng.
- **Handover:** ca sau biết incident đang mở, cảnh báo đang firing và hành động còn dang dở.
- **Override có thời hạn:** nghỉ phép hoặc đổi ca phải có thời điểm bắt đầu/kết thúc và người thay thế xác nhận.
- **Fallback ngoài giờ:** có người nhận khi lịch chính trống hoặc không có người đủ điều kiện.
- **Quyền truy cập:** người trực có thể mở dashboard, runbook, log và hệ thống điều phối.
- **Kiểm tra liên lạc:** số điện thoại, push token và tài khoản được xác minh định kỳ.

Không nên hard-code tên cá nhân vào Alertmanager route. Route nên hướng tới service/team hoặc integration key; nền tảng on-call tra lịch để xác định người đang trực. Cách này giúp thay đổi lịch mà không phải sửa và reload cấu hình routing mỗi lần đổi ca.

## 8. Ví dụ route từ Alertmanager tới nền tảng on-call

Ví dụ sau minh họa một route gửi page cho service checkout tới receiver tích hợp với hệ thống on-call. Escalation schedule và acknowledgement timer được cấu hình trong nền tảng on-call theo policy của đội.

~~~yaml
route:
  receiver: central-triage
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

receivers:
  - name: central-triage
    # Cấu hình receiver ticket/chat theo môi trường thực tế.

  - name: checkout-oncall
    pagerduty_configs:
      - routing_key: "<ONCALL_INTEGRATION_ROUTING_KEY>"
        severity: critical
        description: "{{ .CommonAnnotations.summary }}"
        details:
          service: "{{ .CommonLabels.service }}"
          environment: "{{ .CommonLabels.environment }}"
          alert_group: "{{ .GroupKey }}"
          runbook: "{{ .CommonAnnotations.runbook_url }}"
        send_resolved: true
~~~

Đây là ví dụ minh họa cho một integration. Tên receiver, routing key và template phải được thay bằng cấu hình thực tế; không đưa secret thật vào file rule hoặc kho mã. Escalation policy kiểu “primary 5 phút, secondary 5 phút tiếp theo” không được tạo bởi đoạn YAML này. Nó phải được cấu hình trong nền tảng on-call, nơi có lịch trực và trạng thái acknowledgement.

Cần kiểm tra phiên bản Alertmanager và receiver integration đang dùng để xác nhận đúng schema cấu hình. Một số nền tảng dùng event orchestration hoặc webhook riêng; khi đó giữ nguyên nguyên tắc: gửi alert có dedup key ổn định tới nơi quản lý ack/escalation.

## 9. Các trạng thái và hành động trong vòng đời escalation

Một incident có thể đi qua các trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `triggered` | Alert đủ điều kiện tạo incident | Tạo incident và page primary |
| `notified` | Provider đã gửi hoặc chấp nhận notification | Theo dõi ack timer |
| `acknowledged` | Một người nhận trách nhiệm | Dừng escalation theo policy; tiếp tục xử lý |
| `declined` / `reassigned` | Người nhận không thể xử lý hoặc chuyển người khác | Page người tiếp theo và ghi nhận lý do |
| `escalated` | Hết ack timeout hoặc điều kiện chuyển cấp xảy ra | Gửi tới secondary/manager/incident commander |
| `resolved` | Alert condition hết hoặc incident được đóng theo policy | Gửi cập nhật resolved và kết thúc timer phù hợp |

Tên trạng thái cụ thể phụ thuộc nền tảng. Quan trọng là định nghĩa hành vi và sự kiện tương ứng. Nếu primary ack rồi nhưng sau đó bàn giao cho secondary, hệ thống phải ghi nhận người nhận mới và bảo đảm trách nhiệm không bị mất.

Không tự động coi alert resolved là bằng chứng incident đã được xử lý đầy đủ nếu quy trình yêu cầu post-incident follow-up. Ngược lại, khi alert đã resolved trước khi người nhận ack, nền tảng cần có chính sách hủy page/escalation còn chờ để tránh đánh thức người trực vì sự cố đã kết thúc.

## 10. Khi nào escalation dừng và khi nào tiếp tục?

Một policy cần quy định rõ các điều kiện dừng:

- **Có acknowledgement hợp lệ:** dừng chuyển cấp tự động, giữ incident mở cho tới khi xử lý hoặc bàn giao.
- **Alert resolved trước khi ack:** hủy các bước page đang chờ theo policy; lưu sự kiện resolved.
- **Người nhận decline:** chuyển ngay tới người kế tiếp thay vì chờ hết timeout, nếu policy cho phép.
- **Incident được reassigned:** cập nhật owner và lịch sử bàn giao; xác nhận người mới nhận.
- **Incident commander tiếp quản:** dừng escalation cá nhân nếu vai trò điều phối đã nhận trách nhiệm, nhưng vẫn giữ thông báo cho service owner khi cần.
- **Notification delivery failure:** thử kênh dự phòng hoặc receiver dự phòng; không đánh dấu acknowledged chỉ vì đã retry.

Ack không phải nút “đóng cảnh báo”. Người nhận cần tiếp tục cập nhật trạng thái, hành động giảm thiểu và bàn giao rõ ràng. Nếu không có ack nhưng alert tự resolved, ghi nhận thời gian và kiểm tra xem có cần postmortem hoặc follow-up hay không.

## 11. Escalation khi kênh hoặc receiver gặp lỗi

Một chuỗi chỉ dựa vào push notification có thể thất bại nếu thiết bị mất mạng hoặc ứng dụng bị tắt quyền. Một chuỗi chỉ dựa vào email có thể không đáp ứng thời gian page. Vì vậy, hãy thiết kế fallback theo cả người nhận và kênh:

1. Gửi push tới primary.
2. Nếu chưa ack, gọi voice hoặc gửi SMS theo policy.
3. Sau timeout, page secondary qua kênh on-call đã xác minh.
4. Nếu provider không giao được notification, thử integration/endpoint dự phòng và báo lỗi delivery qua kênh độc lập.
5. Nếu cả primary lẫn secondary không nhận, chuyển tới central on-call/incident commander.

Phân biệt “không có acknowledgement” với “không giao được notification”. Trường hợp đầu là vấn đề tiếp nhận; trường hợp sau là lỗi kênh hoặc integration. Cả hai đều cần được phát hiện, nhưng cách khắc phục khác nhau.

Không nên dùng cùng một kênh đang lỗi làm đường báo lỗi của chính nó. Ví dụ, nếu webhook chat bị lỗi, cảnh báo delivery failure không nên chỉ được gửi vào cùng webhook đó.

## 12. Grouping, deduplication và escalation cùng hoạt động

Một sự cố có thể tạo nhiều alert instance, ví dụ error rate, latency và dependency timeout cùng firing. Grouping và deduplication giúp tránh tạo nhiều incident cho cùng một vấn đề, còn escalation bảo đảm incident đã tạo được người nhận.

Các nguyên tắc:

- Dùng labels ổn định để cùng một alert có dedup identity ổn định.
- Group các alert liên quan theo service, environment hoặc cluster nếu cùng một đội xử lý.
- Giữ alert độc lập khi chúng có owner hoặc hành động khác nhau.
- Dùng dedup key ổn định ở integration để cập nhật incident hiện có thay vì tạo incident mới mỗi lần gửi lại.
- Đảm bảo notification update không reset ack timer ngoài ý muốn.
- Khi có alert mới làm tăng severity hoặc phạm vi, policy cần xác định có page lại hoặc escalation hay không.

Không phải mọi notification lặp đều là page mới. Một reminder, một alert instance mới và một cập nhật của incident hiện tại có ý nghĩa khác nhau. Template và integration cần giữ đủ event type để nền tảng on-call phân biệt.

## 13. Ví dụ chuỗi escalation cho checkout production

Giả sử SLO checkout đang fast-burn và alert có severity `page`.

**Policy minh họa:**

| Bước | Người/vai trò | Kênh | Điều kiện |
|---|---|---|---|
| 1 | Primary Commerce On-call | Push, sau đó voice nếu chưa ack | Ngay khi incident được tạo |
| 2 | Secondary Commerce On-call | Push + voice | Primary chưa ack sau 5 phút |
| 3 | Commerce Service Owner | Voice + incident update | Secondary chưa ack sau 5 phút tiếp theo |
| 4 | Central Incident Commander | Page qua central schedule | Chưa có người nhận hoặc phạm vi ảnh hưởng lan rộng |

Khi primary ack, nền tảng dừng bước 2–4 theo policy và ghi primary là incident owner. Nếu primary không thể xử lý, họ có thể reassignment hoặc gọi secondary; việc chuyển giao phải có người nhận mới xác nhận.

Nếu alert resolved trước khi bước 2 bắt đầu, các page đang chờ được hủy. Nếu alert vẫn firing sau khi primary ack, không tiếp tục page secondary chỉ vì điều kiện alert còn đúng; thay vào đó, dùng reminder hoặc escalation theo mức độ nghiêm trọng và trạng thái incident. Điều này tránh nhầm lẫn giữa “chưa có người nhận” và “đã có người xử lý nhưng sự cố chưa hết”.

## 14. Theo dõi hiệu quả của escalation

Để biết chuỗi chuyển cấp có hoạt động, theo dõi các chỉ số:

- **Time to acknowledge (TTA):** thời gian từ lúc page/incident được tạo tới acknowledgement hợp lệ.
- **Time to first human response:** thời gian tới hành động đầu tiên có ý nghĩa, nếu nền tảng ghi nhận.
- **Escalation rate:** tỷ lệ incident phải chuyển tới secondary hoặc cấp cao hơn.
- **Unacknowledged rate:** tỷ lệ page không có ack trong giới hạn policy.
- **Delivery failure rate:** tỷ lệ push/voice/SMS/webhook không được giao thành công.
- **False escalation rate:** tỷ lệ chuyển cấp dù primary thực tế đã nhận nhưng ack bị lỗi hoặc trễ ghi nhận.
- **Handover failure:** số incident bị mất owner hoặc không có người nhận khi đổi ca.

Phân tích theo severity, service, khung giờ và kênh. Nếu nhiều page chuyển cấp vào một khung giờ, có thể lịch trực chưa đủ người hoặc kênh push không đáng tin cậy. Nếu primary thường ack nhưng không hành động, cần xem lại định nghĩa ack, tải công việc và chất lượng runbook.

Không tối ưu chỉ số TTA bằng cách khuyến khích ack ngay mà không đọc cảnh báo. Ack phải thể hiện một người thực sự nhận trách nhiệm. Chất lượng phản hồi cần được đánh giá cùng thời gian khắc phục, mức độ tác động và việc bàn giao.

## 15. Kịch bản kiểm thử escalation

Kiểm thử trong môi trường staging hoặc lịch trực thử nghiệm, với người tham gia đã biết trước:

1. **Primary ack đúng hạn:** chỉ primary nhận page; escalation dừng.
2. **Primary không ack:** secondary nhận page sau đúng timeout.
3. **Primary decline:** hệ thống chuyển cấp ngay theo policy.
4. **Primary mất kết nối:** kiểm tra kênh fallback và secondary.
5. **Secondary cũng không ack:** team lead hoặc central on-call nhận page.
6. **Alert resolved trước timeout:** các bước escalation còn chờ được hủy.
7. **Alert resolved sau khi ack:** incident được cập nhật resolved theo policy.
8. **Receiver trả lỗi:** delivery failure được ghi nhận và kênh dự phòng được thử.
9. **Alert được gửi lặp:** cùng dedup key cập nhật incident hiện có, không tạo incident mới ngoài ý muốn.
10. **Đổi ca trong lúc incident mở:** người trực mới được thông báo và owner hiện tại được giữ rõ ràng.
11. **Nhiều alert trong cùng sự cố:** grouping/dedup không tạo nhiều chuỗi escalation độc lập.
12. **Severity tăng:** policy xử lý việc page lại hoặc tăng cấp mà không làm mất lịch sử ack.

Ghi lại timestamp của từng sự kiện: alert firing, incident created, notification sent, delivery result, ack, escalation, reassignment và resolved. So sánh với thời hạn đã định nghĩa. Chỉ kiểm tra cấu hình policy mà không chạy thử kênh thực tế sẽ không phát hiện lỗi push token, số điện thoại, permission hoặc receiver.

## 16. Checklist trước khi đưa escalation vào production

- [ ] Mỗi severity có chính sách kênh và thời hạn phản hồi rõ ràng.
- [ ] Primary và secondary được lấy từ lịch trực hiện hành, không hard-code tên cá nhân trong route.
- [ ] Có vai trò tiếp nhận cuối cùng khi các cấp trước không ack.
- [ ] Ack là hành động xác nhận trách nhiệm, không đồng nghĩa delivery hoặc resolution.
- [ ] Ack timeout được tính từ mốc sự kiện rõ ràng.
- [ ] Decline, reassignment, resolved và delivery failure có hành vi riêng.
- [ ] Push/voice/SMS/chat/email được dùng đúng mức khẩn cấp.
- [ ] Alertmanager route tới đúng integration; nền tảng on-call quản lý lịch và escalation.
- [ ] Dedup key ổn định và grouping không tạo incident trùng.
- [ ] Lịch trực bao phủ múi giờ, ngày nghỉ, đổi ca và người dự phòng.
- [ ] Có runbook cho primary, secondary và incident commander.
- [ ] Đã thử các kịch bản không ack, receiver lỗi, alert resolved và handover.
- [ ] Theo dõi TTA, escalation rate, delivery failure và unacknowledged rate.

## Kết luận

Chuỗi chuyển cấp bảo đảm page chưa được xác nhận sẽ tiếp tục tới người có khả năng nhận trách nhiệm. Hãy phân biệt delivery, acknowledgement và resolution; xác định primary, secondary và vai trò điều phối; chọn kênh cùng thời hạn theo severity và tác động người dùng. Alertmanager đảm nhiệm routing và notification timing, còn nền tảng on-call/incident management thường quản lý lịch trực, acknowledgement và escalation. Khi policy có điều kiện dừng rõ ràng, xử lý được lỗi kênh, duy trì bàn giao và được kiểm thử end-to-end, cảnh báo không bị mắc kẹt ở một người không phản hồi.
