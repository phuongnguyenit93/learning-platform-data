# Bàn giao cảnh báo đang tồn tại khi đổi ca trực

Đổi ca trực không làm sự cố tự kết thúc. Một alert có thể đã firing nhiều giờ, một page có thể chưa được acknowledge, một silence có thể sắp hết hạn hoặc một incident có thể đang chờ xác minh phục hồi. Nếu người trực mới chỉ nhận danh sách alert mà không hiểu trạng thái, tác động và việc tiếp theo, trách nhiệm dễ bị đứt đoạn đúng lúc hệ thống cần được theo dõi liên tục.

Trong `DEVOPS_ALERTING_STRATEGY`, bàn giao cảnh báo đang tồn tại là một phần của vận hành độ tin cậy. Người giao ca phải chuyển giao **trạng thái hiện tại, phạm vi ảnh hưởng, người chịu trách nhiệm, hành động đang thực hiện, thời hạn tiếp theo và đường dẫn bằng chứng**. Người nhận ca cần xác nhận đã tiếp nhận và biết khi nào phải chuyển cấp. Bài học này trình bày cách chuẩn bị, thực hiện, xác nhận và kiểm tra bàn giao để alert và incident không bị bỏ quên giữa hai ca.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt alert đang firing, notification chưa acknowledge, incident đang mở và công việc hậu kiểm.
- Lập danh sách cảnh báo cần bàn giao theo mức độ, thời gian tồn tại và rủi ro.
- Chuyển giao owner, phạm vi ảnh hưởng, timeline, giả thuyết, hành động và bước tiếp theo.
- Bàn giao silence, inhibition, maintenance window và các escalation timer đang hoạt động.
- Xác nhận người nhận ca đã nhận trách nhiệm và có quyền truy cập công cụ cần thiết.
- Xử lý tình huống không có người nhận ca, thiếu thông tin hoặc hai bên chưa thống nhất trạng thái.
- Duy trì audit trail để ca sau và người điều phối incident có thể khôi phục ngữ cảnh.

## 1. Vì sao phải bàn giao alert đang tồn tại?

### Alert và incident có vòng đời dài hơn một ca trực

Một ca trực có thể kết thúc trong khi:

- Alert vẫn firing và điều kiện chưa phục hồi.
- Alert đã resolved nhưng người dùng vẫn còn giao dịch lỗi hoặc backlog cần xử lý.
- Page đã được gửi nhưng chưa có người acknowledge.
- Người trực đã acknowledge nhưng chưa xác định được nguyên nhân hoặc chưa giảm thiểu xong.
- Một nhóm alert đang bị grouping, inhibition hoặc silence.
- Silence sắp hết hạn và alert có thể gửi notification trở lại.
- Một thay đổi hoặc rollback đang chạy và cần theo dõi kết quả.
- SLI/SLO đang tiêu thụ error budget nhanh, dù chưa có incident lớn.

Nếu ca mới không biết các chi tiết này, họ có thể lặp lại điều tra, bỏ lỡ thời điểm chuyển cấp, gỡ nhầm silence hoặc cho rằng một alert đã kết thúc chỉ vì notification không còn xuất hiện.

### Bàn giao là chuyển trách nhiệm, không chỉ chuyển thông tin

Một bản ghi dài không đảm bảo bàn giao thành công. Người nhận phải biết rõ họ đang nhận quyền theo dõi hoặc điều phối việc gì, hành động nào đang chờ và lúc nào cần phản ứng. Người giao ca cần chỉ ra người hoặc vai trò chịu trách nhiệm tiếp theo cho từng incident/alert.

Hãy phân biệt:

- **Thông tin đã đọc:** người nhận đã xem nội dung.
- **Bàn giao đã xác nhận:** người nhận xác nhận hiểu trạng thái và nhận trách nhiệm.
- **Hành động đã hoàn tất:** công việc thực sự được thực hiện và có bằng chứng.

Một tin nhắn trong chat được gửi thành công không đồng nghĩa bàn giao đã được chấp nhận. Với incident nghiêm trọng, cần xác nhận trực tiếp hoặc qua tính năng handoff/acknowledgement của công cụ quản lý trực.

## 2. Những gì cần có trong danh sách bàn giao

### Phân loại đối tượng cần bàn giao

Không chỉ bàn giao alert đang có trạng thái Firing. Hãy rà soát các nhóm sau:

| Nhóm | Nội dung cần kiểm tra | Vì sao phải bàn giao |
|---|---|---|
| Alert firing | Tên alert, labels, giá trị hiện tại, thời điểm bắt đầu và severity | Điều kiện có thể vẫn đang ảnh hưởng người dùng |
| Page chưa acknowledge | Người nhận hiện tại, số lần thử, thời gian còn lại trước escalation | Cần đảm bảo có người tiếp nhận ngay |
| Incident đang mở | Incident commander, severity, tác động, timeline, quyết định đã đưa ra | Cần duy trì điều phối và tránh mất ngữ cảnh |
| Alert pending | Điều kiện đang đúng nhưng chưa đủ `for` hoặc thời gian xác nhận | Có thể chuyển firing ngay sau khi đổi ca |
| Alert đã resolved nhưng còn việc | Backlog, giao dịch treo, đối soát, xác minh dữ liệu | Metric phục hồi không đồng nghĩa hậu quả đã hết |
| SLO burn / error budget | Burn rate, cửa sổ, phần budget đã dùng và xu hướng | Có thể cần chuyển cấp nếu tốc độ tiêu thụ tăng |
| Silence | Matcher, owner, reason, start/end, review time | Có thể che notification hoặc hết hạn giữa ca |
| Inhibition / grouping đặc biệt | Alert nguồn, matcher, nhóm bị chặn và phạm vi | Có thể làm thay đổi những notification ca mới nhìn thấy |
| Change / maintenance | Change ID, trạng thái rollout, rollback plan và thời điểm kết thúc | Thay đổi có thể tạo hoặc làm nặng thêm cảnh báo |
| Follow-up / ticket | Owner, deadline, điều kiện hoàn tất | Công việc chưa khẩn cấp vẫn cần được theo dõi |

### Ưu tiên nội dung theo rủi ro

Đưa các mục cần hành động ngay lên đầu danh sách. Một cách sắp xếp thực tế:

1. SEV1/SEV2 hoặc alert page có tác động đang tăng.
2. Page chưa acknowledge hoặc escalation sắp tới hạn.
3. Incident đã giảm thiểu nhưng chưa xác minh phục hồi.
4. Silence hoặc maintenance sắp hết hạn.
5. SLO burn kéo dài, pending alert có nguy cơ firing và công việc cần theo dõi trong ca.
6. Ticket và follow-up không cần phản ứng tức thời.

Không sắp xếp chỉ theo thời điểm alert được tạo. Một alert mới có thể nghiêm trọng hơn một alert tồn tại lâu; một alert cũ đã được giảm thiểu có thể chỉ còn việc hậu kiểm.

## 3. Chuẩn bị trước thời điểm đổi ca

### Rà soát dashboard và nguồn dữ liệu

Trước khi bàn giao, người giao ca nên xem:

- Alertmanager hoặc nền tảng quản lý alert: trạng thái firing, pending, resolved gần đây và notification delivery.
- On-call application: page chưa acknowledge, lịch trực, escalation đang chờ và incident assignment.
- Dashboard SLI/SLO: tỷ lệ thành công, latency, burn rate, error budget và phân đoạn theo region/operation.
- Synthetic monitoring và RUM: kiểm tra hành trình người dùng từ bên ngoài và dữ liệu trải nghiệm thực tế.
- Logs/traces: lỗi mới, dependency đang suy giảm và dấu hiệu nguyên nhân.
- Queue, backlog và job: công việc tồn đọng, tuổi message, dead-letter queue và deadline.
- Change/deployment system: rollout, rollback, maintenance và thay đổi cấu hình đang diễn ra.
- Silence list: matcher, owner, comment, thời hạn và số alert đang bị khớp.

Nếu dữ liệu telemetry bị thiếu hoặc stale, hãy ghi rõ điều đó. Không mô tả dịch vụ là khỏe chỉ vì dashboard không còn hiển thị alert.

### Chụp trạng thái tại một thời điểm rõ ràng

Ghi thời điểm cập nhật cuối cùng và múi giờ, ví dụ `2026-12-01 18:45 UTC`. Với mỗi alert, ghi giá trị và cửa sổ đo, chẳng hạn error ratio 7,2% trên 5 phút gần nhất, điều kiện đã duy trì 4 phút. Tránh dùng câu “vẫn cao” mà không có số đo hoặc timestamp.

Nếu alert thay đổi trong lúc viết handoff, cập nhật lại trạng thái trước khi gửi. Nếu không thể lấy số liệu mới nhất, ghi thời điểm cuối cùng dữ liệu được xác nhận và ai sẽ kiểm tra lại.

### Chuẩn bị quyền truy cập và liên kết

Người nhận ca cần mở được:

- Alert hoặc incident record.
- Dashboard SLI/SLO và dashboard dịch vụ.
- Runbook, change request và ticket liên quan.
- Kênh chat hoặc incident bridge.
- Logs/traces hoặc truy vấn đã dùng trong điều tra.
- Lịch trực, escalation policy và silence list.

Không đưa mật khẩu, token, API key hoặc thông tin xác thực vào handoff. Nếu người nhận chưa có quyền, ghi rõ hệ thống nào bị thiếu quyền, ai có thể cấp và phương án liên lạc trong lúc chờ.

## 4. Nội dung bắt buộc cho từng alert hoặc incident

Một mục bàn giao có thể dùng cấu trúc sau:

| Trường | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Alert/Incident ID | Đối tượng nào đang được bàn giao? | `INC-2048`, `CheckoutHighErrorRatio` |
| Severity / priority | Mức độ hiện tại và phản ứng yêu cầu? | `SEV2`, page acknowledged |
| Service / environment | Dịch vụ, môi trường, region, operation? | `checkout / production / ap-southeast-1` |
| State | Pending, firing, resolved, incident open hay follow-up? | `Firing từ 17:52 UTC` |
| Impact | Ai hoặc hành trình nào đang bị ảnh hưởng? | 12% giao dịch checkout tại một vùng |
| Current evidence | Giá trị, ngưỡng, cửa sổ, timestamp? | 7,2% 5xx trên 5m; ngưỡng 5% |
| Timeline | Điều gì đã xảy ra và khi nào? | Deploy 17:30, alert 17:52, rollback 18:10 |
| Actions taken | Đã làm gì và kết quả? | Đã rollback; lỗi giảm nhưng chưa về baseline |
| Current hypothesis | Nguyên nhân đang nghi ngờ và độ tin cậy? | Connection pool sau deploy; đang xác minh |
| Owner | Ai đang điều phối và ai nhận việc tiếp theo? | Incident commander; Commerce on-call |
| Next action | Bước tiếp theo cụ thể là gì? | So sánh p95 và transaction success lúc 19:00 |
| Deadline / trigger | Khi nào phải làm hoặc chuyển cấp? | Nếu error ratio vẫn trên 5% sau 10m, page Platform |
| Links | Bằng chứng và hướng dẫn ở đâu? | Dashboard, runbook, trace, change, incident |

Ghi rõ điều gì đã xác minh và điều gì mới là giả thuyết. Không trình bày giả thuyết như nguyên nhân đã được xác nhận.

## 5. Bàn giao theo trạng thái cảnh báo

### Alert đang Firing

Với alert đang firing, bàn giao tối thiểu:

- Thời điểm bắt đầu và thời lượng firing.
- Giá trị hiện tại, threshold, query window và thời gian `for` nếu có.
- Số alert instance, region/operation bị ảnh hưởng và nhóm notification.
- Notification đã gửi qua kênh nào, ai đã acknowledge.
- Hành động giảm thiểu đã thực hiện và kết quả quan sát.
- Điều kiện để resolve và cách xác nhận phục hồi thật.

Nếu alert vẫn firing nhưng đã có người nhận xử lý, ghi người đó và thời điểm cập nhật tiếp theo. Nếu alert bị silence, nêu rõ notification bị chặn nhưng rule vẫn đang được đánh giá.

### Page chưa acknowledge

Đây là mục cần ưu tiên cao. Ghi:

- Thời điểm page đầu tiên được gửi.
- Primary và secondary hiện được định tuyến.
- Các lần retry/call đã thực hiện.
- Thời điểm bước escalation kế tiếp sẽ chạy.
- Người nhận ca mới có cần acknowledge ngay hay cần gọi escalation contact.

Không giả định người nhận cũ đã xử lý chỉ vì notification được gửi thành công. Nếu chưa có acknowledgement, chuyển trách nhiệm rõ ràng cho người nhận ca và kiểm tra chuỗi escalation không bị dừng nhầm.

### Alert Pending

Pending có thể chuyển sang firing ngay sau khi đổi ca. Ghi biểu thức, cửa sổ dữ liệu, thời gian `for`, thời điểm điều kiện bắt đầu đúng và khoảng thời gian còn lại ước tính. Nêu rõ liệu alert có cần page nếu chuyển firing hay không.

Đừng bỏ qua pending alert chỉ vì chưa có notification. Với điều kiện có thể gây ảnh hưởng nghiêm trọng, người nhận ca nên theo dõi sát dashboard và biết sẵn người cần gọi.

### Alert đã Resolved nhưng incident còn mở

Ghi rõ tín hiệu nào đã phục hồi và việc gì chưa hoàn tất. Ví dụ:

- API error ratio đã trở về baseline nhưng queue vẫn còn 12.000 message.
- Synthetic checkout đã pass nhưng các giao dịch timeout cần đối soát.
- Database latency ổn định nhưng replication lag chưa giảm.
- Alert đã resolved nhưng change vẫn đang trong giai đoạn theo dõi sau rollback.

Không đóng incident chỉ vì alert resolve. Bàn giao owner và deadline cho phần hậu quả còn lại.

## 6. Bàn giao SLO và error budget

Với alert dựa trên SLO, cần chuyển cả tỷ lệ quan sát và ý nghĩa ngân sách:

- SLI và SLO target đang được theo dõi.
- Cửa sổ SLO, ví dụ rolling 30 ngày.
- Burn rate trên từng cửa sổ dài/ngắn.
- Phần error budget đã tiêu thụ và xu hướng.
- Nhóm người dùng hoặc operation có ảnh hưởng.
- Điều kiện cảnh báo fast burn/slow burn và hành động tương ứng.

Ví dụ handoff:

```text
SLO: checkout transaction success >= 99.9% / rolling 30d
Current burn: 8.0x over 1h; 11.2x over 5m
Budget consumed: 18% in the current 30d window
Impact: payment confirmation failures in ap-southeast-1
Alert: pending fast-burn confirmation; both windows remain above threshold
Next: recheck in 2m; if still firing, page Commerce and Payment on-call
```

Nêu rõ giá trị được lấy lúc nào. Nếu burn rate được tính trên hai cửa sổ, đừng chỉ ghi một con số tổng hợp khiến người nhận không biết điều kiện nào đang vượt ngưỡng.

## 7. Bàn giao silence, inhibition và maintenance

### Silence đang hoạt động

Với mỗi silence còn hiệu lực, ghi:

- Silence ID hoặc liên kết trực tiếp.
- Matcher đầy đủ và số alert hiện khớp.
- `startsAt`, `endsAt` và múi giờ.
- Owner, comment, change/incident ID.
- Lý do notification đang bị chặn.
- Thời điểm rà soát trước khi hết hạn.
- Điều kiện để expire sớm hoặc gia hạn.

Đặc biệt, nêu rõ alert vẫn có thể firing trong khi notification bị silence. Nếu silence hết hạn mà alert còn firing, notification có thể được gửi lại. Người nhận ca phải biết ai sẽ theo dõi thời điểm đó.

### Inhibition và grouping

Ghi alert nguồn đang firing và loại alert phụ nào bị inhibition. Nếu alert nguồn resolve, các alert phụ vẫn còn firing có thể được gửi notification. Nêu group key và nơi xem toàn bộ alert instance để người nhận không nhầm một notification đã gom nhóm với một alert đơn lẻ.

Không thay đổi rule inhibition hoặc matcher trong lúc bàn giao nếu chưa có quy trình thay đổi được phê duyệt. Nếu phát hiện suppression quá rộng, ghi rủi ro và giao owner xử lý.

### Maintenance hoặc change đang diễn ra

Ghi change ID, người thực hiện, bước hiện tại, thời gian dự kiến kết thúc, tiêu chí rollback và các alert có thể xuất hiện. Nếu bảo trì vượt cửa sổ đã duyệt, người nhận cần biết ai có quyền gia hạn silence và cách thông báo cho các bên liên quan.

## 8. Thực hiện bàn giao trực tiếp

### Trước giờ chuyển ca

1. Người giao ca rà soát dashboard, alert list, incident list, page chưa acknowledge, silence và change đang mở.
2. Cập nhật timestamp và số liệu mới nhất cho từng mục có rủi ro.
3. Sắp xếp danh sách theo mức độ và thời hạn hành động.
4. Chuẩn bị liên kết, timeline, quyết định đã đưa ra và giả thuyết chưa xác minh.
5. Chỉ rõ owner hiện tại và owner đề xuất tiếp nhận.

### Trong cuộc bàn giao

1. Bắt đầu bằng các incident nghiêm trọng và page chưa acknowledge.
2. Giải thích tác động hiện tại, điều đã làm và điều chưa hoàn tất.
3. Chỉ ra bước tiếp theo, deadline và trigger chuyển cấp.
4. Mở trực tiếp dashboard, runbook hoặc incident record cho các mục quan trọng.
5. Để người nhận đặt câu hỏi và đọc lại các hành động quan trọng.
6. Xác nhận người nhận có quyền truy cập, thiết bị và kênh liên lạc cần thiết.

### Sau khi bàn giao

1. Người nhận xác nhận từng incident/alert đã tiếp nhận.
2. Cập nhật owner trong hệ thống on-call hoặc incident management.
3. Kiểm tra page chưa acknowledge và escalation timer vẫn chạy đúng.
4. Ghi thời điểm bàn giao, người giao và người nhận.
5. Người giao ca chỉ kết thúc trách nhiệm sau khi đã có xác nhận theo chính sách.

Với incident SEV1 hoặc SEV2, nên có khoảng thời gian overlap giữa hai ca. Không chuyển trách nhiệm bằng một tin nhắn duy nhất nếu sự cố đang diễn ra và cần phối hợp đồng bộ.

## 9. Nếu không có người nhận hoặc bàn giao chưa đầy đủ

Không để incident trở thành “không có owner” khi ca cũ kết thúc. Quy trình dự phòng cần nêu:

- Người nhận chính không có mặt: chuyển cho secondary on-call hoặc incident commander.
- Không ai acknowledge: escalation tới quản lý trực hoặc nhóm chỉ huy theo policy.
- Thiếu quyền truy cập: dùng kênh khẩn cấp đã xác định, đồng thời mở yêu cầu cấp quyền với owner.
- Thiếu dữ liệu: ghi rõ phần chưa biết, thời điểm kiểm tra tiếp theo và ai chịu trách nhiệm xác minh.
- Hai bên không thống nhất severity: tạm áp dụng mức phản ứng an toàn hơn theo policy và yêu cầu incident commander quyết định.
- Người giao ca phải rời đi đột xuất: dùng handoff record có cấu trúc và liên hệ trực tiếp người nhận/backup.

Nếu không có người nhận ca được chỉ định, trách nhiệm phải chuyển theo escalation policy đã phê duyệt. Không tự mặc định rằng cả đội đều đã nhận việc chỉ vì bản ghi được đăng vào channel chung.

## 10. Ví dụ bàn giao một incident checkout

Giả sử checkout bị lỗi sau một đợt triển khai. Alert đã firing, rollback đã giảm lỗi nhưng chưa xử lý hết giao dịch tồn đọng.

```text
SHIFT HANDOFF — 2026-12-01 18:45 UTC
Outgoing: Commerce On-call A
Incoming: Commerce On-call B

INCIDENT: INC-2048
Severity: SEV2 — remains open
Service: checkout / production
Alert: CheckoutHighErrorRatio — FIRING since 17:52 UTC

CURRENT IMPACT
- Error ratio: 2.8% over the last 5m (threshold 5%)
- Peak during incident: 12.4%
- Scope: ap-southeast-1; checkout confirmation requests
- 340 transactions timed out; reconciliation is incomplete

TIMELINE / ACTIONS
- 17:30 UTC: release checkout-api v4.18
- 17:52 UTC: 5xx ratio crossed threshold; page acknowledged by A
- 18:10 UTC: rollback started
- 18:18 UTC: error ratio began falling
- 18:32 UTC: synthetic checkout passed; backlog still elevated

CURRENT STATUS
- Alert still FIRING because recovery confirmation window has not elapsed
- Queue age: 9m; target < 5m
- No active silence
- Payment dependency stable; data reconciliation remains open

NEXT ACTIONS
1. Recheck error ratio and queue age at 18:55 UTC
2. Confirm all 340 timed-out transactions are reconciled
3. If error ratio rises above 5% for 3m, page Payment On-call
4. Do not close INC-2048 until reconciliation owner confirms completion

OWNER
- Incoming: Commerce On-call B
- Reconciliation: Payments Operations, ticket PAY-7712
- Incident commander: Platform IC

LINKS
- Dashboard: <checkout-sli-dashboard>
- Runbook: <checkout-incident-runbook>
- Incident: <INC-2048>
- Change: <CHG-9017>

ACKNOWLEDGEMENT
- Incoming responder confirms ownership and next review time in incident record.
```

Các con số trong ví dụ là giả định. Mục tiêu của mẫu là làm rõ trạng thái alert, trạng thái incident, tác động, hành động tiếp theo và người chịu trách nhiệm. Alert có thể resolve sau đó, nhưng incident vẫn mở cho đến khi giao dịch tồn đọng được xử lý.

## 11. Mẫu handoff có cấu trúc

Có thể dùng mẫu sau trong incident record, on-call tool hoặc tài liệu bàn giao của đội:

```yaml
shift_handoff:
  handoff_at: "2026-12-01T18:45:00Z"
  outgoing_responder: "commerce-oncall-a"
  incoming_responder: "commerce-oncall-b"
  incoming_acknowledged: false

  active_items:
    - id: "INC-2048"
      type: incident
      severity: SEV2
      service: checkout
      environment: production
      state: open
      alerts:
        - name: CheckoutHighErrorRatio
          state: firing
          started_at: "2026-12-01T17:52:00Z"
          current_value: "2.8% over 5m"
          condition: "> 5% for 3m"
      impact: "Checkout confirmation requests in ap-southeast-1"
      actions_taken:
        - "Rolled back checkout-api v4.18"
        - "Synthetic checkout passed"
      remaining_work:
        - "Reconcile 340 timed-out transactions"
      next_action: "Recheck error ratio and queue age at 18:55 UTC"
      escalation_trigger: "Error ratio > 5% for 3m"
      owner: "commerce-oncall-b"
      links:
        dashboard: "checkout-sli-dashboard"
        runbook: "checkout-incident-runbook"
        ticket: "PAY-7712"

  active_silences: []
  pending_pages: []
  active_changes:
    - id: "CHG-9017"
      state: "rollback complete; monitoring"
      owner: "release-oncall"

  next_review_at: "2026-12-01T18:55:00Z"
```

Đây là mẫu tham khảo, không phải schema bắt buộc của một nền tảng cụ thể. Không để `incoming_acknowledged: false` sau khi bàn giao hoàn tất; cập nhật theo trạng thái xác nhận thực tế trong hệ thống quản lý.

## 12. Kiểm tra chất lượng bàn giao

Một handoff tốt phải cho phép người nhận tiếp tục công việc mà không cần người giao kể lại từ đầu. Hãy kiểm tra:

- [ ] Tất cả SEV1/SEV2 và incident đang mở đã được liệt kê.
- [ ] Page chưa acknowledge và thời hạn escalation được nêu rõ.
- [ ] Alert pending có nguy cơ firing sau khi đổi ca đã được nêu.
- [ ] Giá trị, ngưỡng, cửa sổ và timestamp đủ mới.
- [ ] Phạm vi người dùng/region/operation và xu hướng được mô tả.
- [ ] Hành động đã làm, kết quả và giả thuyết chưa xác minh được phân biệt.
- [ ] Owner mới, next action, deadline và escalation trigger được chỉ định.
- [ ] Silence, inhibition, maintenance và change đang hoạt động được bàn giao.
- [ ] Alert resolved nhưng hậu quả còn tồn đọng vẫn có owner.
- [ ] Người nhận có quyền truy cập dashboard, runbook và incident record.
- [ ] Người nhận đã xác nhận tiếp nhận; thời điểm và người giao được ghi lại.

## 13. Đo lường và cải thiện quy trình bàn giao

Đội vận hành có thể theo dõi một số chỉ số để đánh giá chất lượng:

- Tỷ lệ incident đang mở có owner được xác nhận sau mỗi lần đổi ca.
- Số page chưa acknowledge tại thời điểm bàn giao.
- Số alert hoặc action bị bỏ lỡ do thiếu thông tin bàn giao.
- Thời gian từ bắt đầu ca đến khi người nhận xác nhận các mục ưu tiên.
- Số lần người nhận phải hỏi lại thông tin đã có trong hệ thống.
- Số silence hết hạn mà không có owner theo dõi.
- Số incident bị đóng sớm dù backlog hoặc hậu quả chưa được xử lý.
- Số lần escalation bị dừng hoặc lặp sai do handoff không cập nhật owner.

Sau incident lớn, hỏi cả hai ca: thông tin nào thiếu, điều gì khó tìm, ai chưa rõ trách nhiệm và có quyết định nào không được ghi lại? Cập nhật template hoặc runbook dựa trên các tình huống thực tế.

## 14. Bài tập thực hành

Giả sử bạn kết thúc ca trong khi có ba mục đang mở:

1. Một alert SLO fast burn đang firing, primary đã acknowledge và đội đang rollback.
2. Một page của database chưa acknowledge, escalation tới secondary sẽ chạy sau 4 phút.
3. Một silence bảo trì sẽ hết hạn sau 12 phút, owner cũ đã kết thúc ca.

Hãy chuẩn bị một bản handoff:

- Xếp thứ tự ưu tiên và giải thích mục nào cần xử lý trước.
- Ghi trạng thái, giá trị, cửa sổ, phạm vi và timeline của từng mục.
- Chỉ định người nhận và bước tiếp theo, kèm deadline hoặc trigger escalation.
- Bàn giao silence ID, matcher, lý do, end time và người có quyền expire/gia hạn.
- Xác định cách xác nhận người nhận đã tiếp quản page database.
- Viết một đoạn xác nhận handoff có tên người giao, người nhận và timestamp.

Nhờ một người khác đóng vai ca mới. Họ có thể tiếp tục xử lý cả ba mục mà không cần suy đoán owner hoặc thời hạn không? Nếu chưa, bổ sung thông tin và kiểm tra lại.

## Checklist xác nhận kết thúc bàn giao

Người giao ca chỉ nên coi việc bàn giao hoàn tất khi:

1. Các mục ưu tiên đã được trình bày và liên kết tới nguồn bằng chứng.
2. Người nhận đã xác nhận nhận trách nhiệm cho incident/alert được giao.
3. Page chưa acknowledge đã được tiếp quản hoặc escalation tới backup.
4. Silence và change có owner cùng thời hạn rõ.
5. Các bước tiếp theo và trigger chuyển cấp có người chịu trách nhiệm.
6. Hệ thống on-call/incident record đã cập nhật owner và timestamp.

Bàn giao tốt giúp ca mới tiếp tục từ trạng thái thực tế của hệ thống, giữ liên tục trách nhiệm và tránh bỏ sót cảnh báo. Khi mỗi mục có trạng thái, bằng chứng, owner và hành động kế tiếp rõ ràng, đội trực có thể duy trì phản ứng nhất quán qua nhiều ca mà không phụ thuộc vào trí nhớ của người vừa kết thúc ca.
