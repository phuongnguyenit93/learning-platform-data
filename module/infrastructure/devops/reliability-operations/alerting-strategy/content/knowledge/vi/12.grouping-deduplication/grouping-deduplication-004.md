# Thiết lập khoảng nhắc lại theo mức khẩn cấp

Một cảnh báo vẫn firing trong nhiều giờ không có nghĩa người trực cần nhận cùng một thông báo liên tục với tần suất giống nhau. Sự cố cần can thiệp ngay có thể cần nhắc lại sau một khoảng ngắn nếu chưa được acknowledge; một suy giảm có thể xử lý trong giờ làm việc chỉ cần cập nhật thưa hơn; một ticket theo dõi không nên tạo thêm công việc mới mỗi lần Alertmanager gửi lại notification.

Trong DEVOPS_ALERTING_STRATEGY, khoảng nhắc lại phải phù hợp với mức khẩn cấp, tác động tới người dùng và cách đội trực tiếp nhận thông báo. Với Alertmanager, `repeat_interval` điều khiển thời gian tối thiểu giữa các lần gửi lại notification cho một alert group vẫn còn hoạt động. Cần hiểu nó cùng `group_wait` và `group_interval`, đồng thời phân biệt nhắc lại với retry khi gửi lỗi và escalation khi không có người acknowledge.

## 1. Ba khoảng thời gian trong Alertmanager

Alertmanager dùng ba cấu hình thời gian chính để điều phối notification group:

| Cấu hình | Chức năng | Khi nào tác động |
|---|---|---|
| `group_wait` | Chờ sau khi group mới xuất hiện trước notification đầu tiên | Cho các alert liên quan có thời gian tham gia cùng group và tránh gửi nhiều tin ngay lập tức |
| `group_interval` | Khoảng chờ trước khi gửi notification cập nhật cho group đã được thông báo | Khi group thay đổi, ví dụ có alert mới được thêm hoặc alert hiện tại được cập nhật/loại bỏ |
| `repeat_interval` | Khoảng thời gian tối thiểu trước khi gửi lại notification cho group vẫn firing và không có thay đổi cần thông báo | Khi group vẫn còn hoạt động nhưng đã lâu chưa có notification mới |

Ba khoảng này giải quyết ba việc khác nhau. `group_wait` điều khiển lần gửi đầu; `group_interval` điều khiển cập nhật của group; `repeat_interval` điều khiển nhắc lại khi group vẫn còn tồn tại. `for` trong Prometheus alert rule lại là thời gian điều kiện phải đúng trước khi alert chuyển sang firing; nó không phải một phần của lịch nhắc lại Alertmanager.

Ví dụ một group mới xuất hiện lúc 10:00, có `group_wait: 30s`, nên notification đầu tiên có thể được gửi khoảng 10:00:30. Nếu group thay đổi sau đó, `group_interval: 5m` điều tiết thời điểm gửi bản cập nhật. Nếu group không thay đổi và vẫn firing, `repeat_interval: 1h` đặt khoảng nhắc lại tối thiểu xấp xỉ một giờ sau notification trước đó, tùy thời điểm đánh giá và xử lý của Alertmanager.

```mermaid
flowchart TD
    A[Alert chuyển sang firing] --> B[Alertmanager nhận alert]
    B --> C{Group đã tồn tại?}
    C -- Chưa --> D[Chờ group_wait]
    D --> E[Notification đầu tiên]
    C -- Đã có --> F{Group có thay đổi?}
    F -- Có --> G[Chờ group_interval]
    G --> H[Notification cập nhật]
    F -- Không --> I{Đã tới repeat_interval?}
    I -- Chưa --> J[Tiếp tục chờ]
    J --> I
    I -- Rồi --> K[Notification nhắc lại]
    E --> L{Group còn firing?}
    H --> L
    K --> L
    L -- Có --> F
    L -- Không --> M[Resolved notification theo cấu hình]
```

Sơ đồ mô tả luồng khái quát. Thời điểm thực tế còn phụ thuộc chu kỳ xử lý, trạng thái notification log, receiver, silence và inhibition.

## 2. `repeat_interval` thực sự có ý nghĩa gì?

`repeat_interval` là khoảng chờ trước khi Alertmanager gửi lại notification cho một group đã được gửi thành công và vẫn còn firing. Nó không phải bộ đếm thời gian từ lúc alert bắt đầu firing trong mọi trường hợp, cũng không phải thời hạn để người trực acknowledge.

Các điểm cần nhớ:

- Khoảng nhắc lại được áp dụng cho **notification group**, không nhất thiết cho từng alert instance riêng lẻ.
- Group phải còn hoạt động và notification trước đó đã được xử lý theo cơ chế notification log.
- Nếu group thay đổi, Alertmanager có thể gửi notification cập nhật theo `group_interval` thay vì đợi `repeat_interval`.
- Khi alert được resolved, group không tiếp tục nhắc lại như một group firing; resolved notification được xử lý theo cấu hình receiver và trạng thái group.
- `repeat_interval` không chứng minh người trực đã nhận hoặc đọc thông báo. Nó chỉ điều khiển việc gửi lại notification.

Alertmanager điều chỉnh `repeat_interval` để trở thành bội số của `group_interval`. Nếu `repeat_interval` nhỏ hơn `group_interval`, nó được nâng lên ít nhất bằng `group_interval`. Vì vậy, cấu hình `repeat_interval: 7m` với `group_interval: 5m` không nên được hiểu là cam kết chính xác gửi lại sau đúng 7 phút. Hãy chọn hai giá trị tương thích và xác nhận hành vi theo phiên bản Alertmanager đang vận hành.

### Nhắc lại khác retry gửi lỗi

Nếu webhook timeout, trả lỗi hoặc không thể kết nối, Alertmanager có thể thử gửi lại notification theo cơ chế retry của notification pipeline. Đây là xử lý lỗi delivery, khác với `repeat_interval` vốn nhắc lại một group vẫn firing sau khi notification trước đã được gửi thành công.

Không tăng `repeat_interval` để chữa lỗi webhook, cũng không giảm nó để buộc retry nhanh hơn. Hãy theo dõi riêng số lần gửi lỗi, thời gian retry, phản hồi HTTP, timeout, TLS, xác thực và sức khỏe receiver.

### Nhắc lại khác escalation

Repeat notification gửi lại tới receiver/route đã cấu hình. Escalation là chuyển trách nhiệm hoặc thông báo tới người nhận khác khi chưa có ai acknowledge trong thời gian quy định. Alertmanager không tự hiểu rằng người trực đã đọc hoặc nhận trách nhiệm chỉ vì notification được gửi thành công.

Nếu cần page người trực chính rồi chuyển sang người trực dự phòng sau 5 phút không acknowledge, hãy cấu hình escalation trong nền tảng on-call có hỗ trợ acknowledgment. Có thể giữ `repeat_interval` như cơ chế nhắc lại bổ sung, nhưng không dùng nó thay cho escalation policy.

## 3. Xác định mức khẩn cấp trước khi chọn khoảng nhắc

Mức khẩn cấp (urgency) cho biết người vận hành cần bắt đầu phản ứng nhanh tới mức nào. Nó khác severity: severity mô tả độ lớn của hậu quả, còn urgency mô tả thời gian có thể chờ trước khi hậu quả tăng lên.

Ví dụ một thang urgency:

| Mức khẩn cấp | Tình huống điển hình | Hành động |
|---|---|---|
| `immediate` | Hành trình thiết yếu đang gián đoạn, lỗi lan rộng hoặc ngân sách lỗi bị tiêu thụ rất nhanh | Page ngay, acknowledge và bắt đầu giảm thiểu |
| `high` | Một khu vực hoặc cohort quan trọng suy giảm rõ rệt, có nguy cơ sớm vi phạm SLO | Page đội sở hữu trong ca trực, điều tra và theo dõi sát |
| `normal` | Suy giảm có giới hạn, có workaround, cần điều tra nhưng có thể chờ một khoảng ngắn | Tạo ticket ưu tiên hoặc thông báo tới nhóm vận hành |
| `low` | Xu hướng/rủi ro sớm, chưa có tác động tức thời | Ticket backlog hoặc dashboard, không đánh thức người trực |

Tên mức và chính sách phải được tổ chức thống nhất. Một dịch vụ có thể dùng P1/P2 hoặc SEV1/SEV2; điều quan trọng là route và người nhận hiểu cùng một ý nghĩa.

## 4. Chọn khoảng nhắc lại theo urgency

Bảng dưới đây là điểm khởi đầu minh họa cho một dịch vụ có người trực liên tục. Các giá trị cần được hiệu chỉnh theo thời gian phản ứng mục tiêu, mức độ page fatigue, cách provider xử lý notification và chính sách on-call.

| Urgency | `group_wait` tham khảo | `group_interval` tham khảo | `repeat_interval` tham khảo | Cách xử lý |
|---|---:|---:|---:|---|
| `immediate` | 10–15 giây | 2 phút | 10–15 phút | Page ngay; nếu chưa acknowledge, escalation riêng theo on-call policy |
| `high` | 30 giây | 5 phút | 30 phút | Page đội sở hữu; nhắc lại vừa phải và theo dõi diễn biến |
| `normal` | 1–2 phút | 10–15 phút | 4–8 giờ | Tạo/cập nhật ticket hoặc thông báo nhóm vận hành |
| `low` | 2–5 phút | 30 phút | 12–24 giờ | Ticket backlog hoặc báo cáo định kỳ |

Không phải cứ urgency cao là phải nhắc liên tục. Nếu nền tảng on-call đã thực hiện escalation và xác nhận acknowledge, các lần nhắc từ Alertmanager có thể trở nên thừa. Ngược lại, nếu kênh không có acknowledgment, repeat notification có thể là một cơ chế nhắc nhưng phải kiểm soát tần suất và có đường xử lý khi delivery lỗi.

Với receiver tạo ticket, repeat interval dài hơn thường phù hợp. Integration cần cập nhật ticket đang mở theo một khóa ổn định thay vì tạo ticket mới ở mỗi lần nhắc. Có thể đặt nhắc lại khi ticket chưa được nhận hoặc sắp tới hạn, nhưng logic đó thường thuộc hệ thống quản lý công việc.

## 5. Tính khoảng nhắc dựa trên thời gian phản ứng

Đừng chọn repeat interval chỉ bằng cảm giác. Hãy xác định:

1. Người nhận cần bao lâu để nhìn thấy và acknowledge notification?
2. Nếu chưa acknowledge, bao lâu nữa cần chuyển cấp?
3. Người đang xử lý có cần nhận bản nhắc trong lúc đang điều tra không?
4. Notification lặp có cung cấp thông tin mới hay chỉ lặp lại cùng nội dung?
5. Kênh có giới hạn tần suất, gộp tin hoặc tự retry không?
6. Một alert group có thể chứa bao nhiêu instance và bao nhiêu người nhận?

Ví dụ, nếu mục tiêu acknowledge page là 5 phút, escalation sang người trực dự phòng diễn ra ở phút thứ 5, thì repeat notification sau 10 phút có thể là nhắc bổ sung sau escalation chứ không thay thế nó. Nếu repeat sau 2 phút trong khi người trực đang đọc runbook, thông báo có thể gây nhiễu mà không làm phản ứng nhanh hơn.

Một nguyên tắc thực tế: notification đầu tiên phải tới đủ nhanh để còn giá trị; escalation phải dựa trên acknowledgment; repeat interval nên dài đủ để người nhận có cơ hội hành động và ngắn đủ để một sự cố chưa được xử lý không bị quên.

## 6. Cấu hình route riêng theo mức khẩn cấp

Alert rule nên gắn nhãn `urgency` ổn định dựa trên tác động và thời gian phản ứng. Alertmanager sau đó có thể áp dụng thời gian khác nhau ở từng child route.

Ví dụ cấu hình:

```yaml
route:
  receiver: operations-ticket
  group_by: [alertname, service, environment, urgency]
  group_wait: 2m
  group_interval: 15m
  repeat_interval: 8h
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-immediate
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 10m

    - matchers:
        - urgency="high"
      receiver: oncall-high
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 30m

    - matchers:
        - urgency="normal"
      receiver: operations-ticket
      group_wait: 2m
      group_interval: 15m
      repeat_interval: 8h

    - matchers:
        - urgency="low"
      receiver: backlog-ticket
      group_wait: 5m
      group_interval: 30m
      repeat_interval: 24h

receivers:
  - name: oncall-immediate
    webhook_configs:
      - url: https://oncall.example/api/immediate
        send_resolved: true
  - name: oncall-high
    webhook_configs:
      - url: https://oncall.example/api/high
        send_resolved: true
  - name: operations-ticket
    webhook_configs:
      - url: https://tickets.example/api/operations
        send_resolved: true
  - name: backlog-ticket
    webhook_configs:
      - url: https://tickets.example/api/backlog
        send_resolved: true
```

Các URL và khoảng thời gian là ví dụ. Trong môi trường thật, cần xác thực endpoint, cấu hình TLS, timeout, retry và quan sát lỗi gửi. Route mặc định phải được chọn có chủ đích; alert thiếu nhãn urgency không nên vô tình đi vào receiver page.

### Vì sao đưa urgency vào `group_by`?

Nếu alert có urgency khác nhau bị gộp chung một group, chúng có thể chia sẻ một lịch notification. Một alert `immediate` và một alert `low` không nên vô tình nhận cùng khoảng nhắc chỉ vì trùng `alertname` hoặc `service`. Đưa `urgency` vào `group_by` giúp tách group theo chính sách phản ứng.

Chỉ thêm các nhãn có ý nghĩa vận hành. Có thể thêm `region` nếu các khu vực có đội trực hoặc hành động khác nhau. Không thêm `pod`, `request_id` hoặc nhãn biến động cao chỉ để phân biệt từng instance, vì grouping sẽ mất tác dụng và tạo nhiều notification.

## 7. Ví dụ alert rule gắn urgency

Prometheus alert rule có thể gắn urgency sau khi đánh giá tác động và SLO:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutPaymentUnavailable
        expr: checkout:payment_error_ratio:rate5m > 0.20
        for: 1m
        labels:
          service: checkout
          environment: production
          severity: critical
          urgency: immediate
        annotations:
          summary: "Thanh toán checkout đang gián đoạn"
          description: "Tỷ lệ lỗi thanh toán vượt 20% trong cửa sổ 5 phút."

      - alert: CheckoutLatencyDegraded
        expr: checkout:p95_latency_seconds:rate15m > 0.8
        for: 10m
        labels:
          service: checkout
          environment: production
          severity: warning
          urgency: normal
        annotations:
          summary: "Độ trễ checkout tăng kéo dài"
          description: "SLO chưa bị vi phạm; cần điều tra trong giờ vận hành."
```

Đây là ví dụ minh họa, không phải ngưỡng mặc định. `severity` mô tả hậu quả, còn `urgency` điều khiển thời gian phản ứng và route. Không gắn `immediate` chỉ dựa vào một con số metric nếu chưa xem xét SLI, lưu lượng, phạm vi và khả năng workaround.

## 8. Ảnh hưởng của grouping và số lượng alert trong group

Repeat interval áp dụng theo group. Nếu một group có nhiều alert instance, notification lặp có thể chứa toàn bộ alert đang firing trong group. Điều này giúp người nhận có bối cảnh chung, nhưng cũng có thể làm payload tăng nhanh khi group quá rộng.

Hãy cân nhắc:

- Group theo `alertname`, `service`, `environment` và `urgency` để gộp cùng loại sự cố có cùng cách phản ứng.
- Thêm `region` hoặc `cluster` nếu đội trực cần hành động riêng theo khu vực.
- Tránh group các dịch vụ có owner khác nhau chỉ vì chúng cùng có `severity`.
- Đặt giới hạn payload và tóm tắt số lượng instance; cung cấp liên kết tới dashboard để xem chi tiết.
- Khi group thay đổi, notification cập nhật có thể được gửi theo `group_interval`; không nhầm nó với repeat notification.

Nếu một alert mới được thêm vào group đã thông báo, người nhận có thể nhận update trước khi tới repeat interval. Vì vậy, khi kiểm thử cần tạo cả trường hợp group không đổi và trường hợp group thay đổi.

## 9. Silence, inhibition và resolved notification

Silence chặn notification phù hợp với matcher trong thời gian đã định. Trong thời gian silence, alert có thể vẫn firing nhưng không gửi notification theo route bị chặn. Khi silence hết hạn, nếu alert vẫn firing, notification có thể được gửi theo trạng thái group và notification log hiện tại.

Inhibition chặn notification của alert đích khi alert nguồn đang hoạt động và các nhãn `equal` khớp. Alert bị inhibit vẫn tồn tại; nó không được coi là resolved và không nên bị xóa khỏi lịch sử.

Khi alert resolved, Alertmanager có thể gửi resolved notification nếu receiver bật `send_resolved`. Đây là thông báo về thay đổi trạng thái, không phải một lần repeat firing. Với receiver tạo ticket, resolved event nên cập nhật ticket hiện tại hoặc đánh dấu alert đã phục hồi theo chính sách; không tạo ticket mới.

Không dùng silence dài hạn để thay thế một repeat interval hợp lý. Nếu cảnh báo thường xuyên bị silence vì nhắc quá nhiều, hãy sửa tần suất, ngưỡng, grouping hoặc nội dung. Silence cần lý do, người sở hữu và thời hạn hết rõ ràng.

## 10. Ngăn ticket và page bị nhân bản

Notification nhắc lại có thể bị tích hợp xử lý sai thành nhiều ticket hoặc incident. Receiver nên có cơ chế idempotency và cập nhật đối tượng đang mở.

Một cách triển khai:

- Dùng fingerprint/group key hoặc một khóa ổn định gồm alert name, service, environment và phạm vi để tìm ticket/incident hiện tại.
- Khi nhận notification lặp, thêm comment hoặc cập nhật `last_seen_at`, giá trị SLI và trạng thái hiện tại.
- Chỉ tạo ticket mới khi không có đối tượng đang mở tương ứng hoặc khi có một occurrence mới theo quy tắc đã định nghĩa.
- Khi nhận resolved notification, cập nhật trạng thái/ghi nhận phục hồi; không đóng ticket hậu kiểm nếu vẫn còn việc cần làm.
- Lưu notification ID, provider response và event history để điều tra duplicate.

Không dùng nội dung văn bản notification làm khóa deduplication vì summary có thể thay đổi theo số liệu hoặc template. Dùng định danh ổn định từ alert/group và phạm vi sự cố.

## 11. Theo dõi hiệu quả của khoảng nhắc lại

Để biết repeat interval có phù hợp, đo các chỉ số theo từng mức urgency:

| Chỉ số | Câu hỏi |
|---|---|
| Notification count trên mỗi incident | Một sự cố tạo bao nhiêu lần nhắc? |
| Time to acknowledge | Người trực mất bao lâu để nhận trách nhiệm? |
| Escalation rate | Bao nhiêu page cần chuyển cấp? |
| Delivery failure rate | Bao nhiêu lần gửi thất bại hoặc retry? |
| Duplicate ticket/incident rate | Nhắc lại có tạo đối tượng trùng không? |
| Repeat notifications after acknowledge | Có tiếp tục nhắc dù đã được acknowledge không? |
| Repeat notifications after resolved | Có gửi nhắc firing sau khi alert đã resolved không? |
| Alert fatigue feedback | Người nhận có bỏ qua hoặc tắt thông báo vì quá nhiều không? |

Nếu page thường được acknowledge trong vòng một phút nhưng lặp mỗi hai phút, tần suất có thể quá dày. Nếu page không được acknowledge trong thời gian dài và escalation không hoạt động, chỉ tăng repeat notification có thể không giải quyết được vấn đề người nhận. Nếu ticket bị tạo trùng, sửa integration deduplication thay vì chỉ kéo repeat interval ra xa.

## 12. Những lỗi cấu hình thường gặp

- **Đặt repeat quá ngắn:** tạo page fatigue, đặc biệt khi group chứa nhiều alert instance.
- **Đặt repeat quá dài:** sự cố firing có thể bị quên nếu người nhận chưa acknowledge và không có escalation.
- **Nhầm repeat với retry:** delivery lỗi không được xử lý đúng vì chỉ điều chỉnh `repeat_interval`.
- **Nhầm repeat với escalation:** cùng một receiver nhận lặp nhưng không có người dự phòng được gọi khi chưa acknowledge.
- **Bỏ qua group_interval:** chọn repeat nhỏ hơn group interval và kỳ vọng notification gửi theo đúng số phút đã nhập.
- **Group urgency khác nhau:** alert cần phản ứng ngay bị gộp với alert có thể chờ và dùng chung lịch nhắc.
- **Ticket integration không idempotent:** mỗi repeat tạo một ticket mới.
- **Không xem xét update:** group thay đổi nhưng đội vận hành tưởng đó là lần nhắc lại định kỳ.
- **Không xử lý resolved:** receiver không cập nhật trạng thái ticket/incident khi alert phục hồi.
- **Dùng silence thay cho sửa cấu hình:** cảnh báo gây nhiễu bị che lâu dài, làm giảm khả năng phát hiện.

## 13. Kiểm thử khoảng nhắc theo mức urgency

Trước khi bật cấu hình mới, kiểm thử trên môi trường thử nghiệm hoặc receiver không gây ảnh hưởng tới người trực thật:

1. **Notification đầu tiên:** tạo group mới; xác nhận `group_wait` phù hợp với mức urgency.
2. **Group không đổi:** giữ alert firing; đo thời gian từ notification thành công đầu tới notification repeat và đối chiếu `repeat_interval`.
3. **Group thay đổi:** thêm alert instance hoặc cập nhật alert; xác nhận notification update tuân theo `group_interval`.
4. **Các urgency khác nhau:** tạo `immediate`, `high`, `normal`, `low`; xác nhận mỗi nhóm dùng route và lịch nhắc riêng.
5. **Alert cùng service nhưng khác urgency:** xác nhận `group_by` tách nhóm và không dùng chung lịch nhắc.
6. **Repeat nhỏ hơn group interval:** thử cấu hình không tương thích trong môi trường kiểm thử; xác nhận hành vi điều chỉnh và cập nhật cấu hình theo quy tắc hỗ trợ.
7. **Delivery failure:** làm receiver timeout hoặc trả lỗi; xác nhận retry và repeat notification được quan sát riêng.
8. **Acknowledge và escalation:** acknowledge qua nền tảng on-call; xác nhận escalation dừng theo policy và không nhầm với việc alert đã resolved.
9. **Silence/inhibition:** áp dụng silence hoặc inhibition; xác nhận notification bị chặn trong phạm vi nhưng alert vẫn tồn tại.
10. **Resolved:** làm điều kiện hết firing; xác nhận resolved notification cập nhật đúng ticket/incident và không có repeat firing sau đó.
11. **Deduplication:** để group gửi nhiều lần; xác nhận receiver cập nhật cùng ticket/incident thay vì tạo bản sao.
12. **Page fatigue:** mô phỏng một incident kéo dài; nhờ người trực đánh giá tần suất, nội dung và mức hữu ích của mỗi lần nhắc.

Sau kiểm thử, ghi nhận thời gian thực tế giữa các notification, số lần lặp, số lần delivery retry, thời gian acknowledge, số lần escalation và phản hồi của người trực. Điều chỉnh từng mức urgency dựa trên dữ liệu và chính sách phản ứng đã thống nhất.

## 14. Mẫu đặc tả chính sách nhắc lại

Sử dụng mẫu này để thống nhất cấu hình giữa chủ sở hữu dịch vụ, SRE và đội trực:

```text
Tên alert / service:
SLI/SLO và tác động người dùng:
Severity:
Urgency:
Receiver và đội sở hữu:
Hành động mong đợi sau notification đầu tiên:
group_by và phạm vi notification group:
group_wait:
group_interval:
repeat_interval:
Mục tiêu acknowledge:
Escalation policy khi chưa acknowledge:
Retry/delivery policy khi receiver lỗi:
Hành vi khi group thay đổi:
Hành vi khi silence hoặc inhibition:
Hành vi khi alert resolved:
Khóa idempotency/deduplication cho ticket hoặc incident:
Giới hạn tần suất và tiêu chí page fatigue:
Dashboard, runbook và lịch sử notification:
Kịch bản kiểm thử theo từng urgency:
Người phê duyệt và ngày xem xét lại:
```

Trước khi đưa vào production, hãy xác nhận `group_wait` điều khiển lần gửi đầu, `group_interval` điều khiển cập nhật group, `repeat_interval` điều khiển nhắc lại group vẫn firing; các urgency khác nhau có route và lịch phù hợp; retry và escalation có cơ chế riêng; receiver xử lý notification lặp một cách idempotent; và resolved event được đồng bộ đúng. Khoảng nhắc lại tốt giúp cảnh báo còn được chú ý trong suốt sự cố mà không làm người trực hoặc backlog bị ngập bởi thông báo trùng.
