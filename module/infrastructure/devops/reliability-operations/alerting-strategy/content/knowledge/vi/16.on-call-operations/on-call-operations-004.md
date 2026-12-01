# Quy định thời gian xác nhận và thời gian chuyển cấp

Một page chỉ có giá trị khi có người nhận trách nhiệm đủ sớm để giảm thiểu tác động. Nếu notification đã được gửi nhưng không ai acknowledge, sự cố có thể tiếp tục kéo dài trong khi hệ thống vẫn ghi nhận “delivery thành công”. Vì vậy, quy trình on-call cần quy định rõ thời gian xác nhận (acknowledgment target), thời điểm bắt đầu tính giờ, người nhận ở từng cấp, điều kiện chuyển cấp và hành động khi kênh gửi thất bại.

Trong DEVOPS_ALERTING_STRATEGY, thời gian xác nhận và chuyển cấp phải gắn với mức độ ảnh hưởng tới người dùng, urgency, SLO và khả năng xử lý của đội trực. Một chính sách tốt phân biệt việc nhận trách nhiệm với việc bắt đầu điều tra và phục hồi; định nghĩa thời hạn theo từng mức; tự động gọi người dự phòng khi quá hạn; đồng thời lưu lịch sử để đánh giá độ tin cậy của toàn bộ đường truyền cảnh báo.

## 1. Phân biệt các mốc thời gian trong phản ứng sự cố

Không nên dùng một đồng hồ duy nhất để mô tả toàn bộ phản ứng. Các mốc sau có ý nghĩa khác nhau:

| Mốc | Ý nghĩa | Dùng để đo |
|---|---|---|
| `alert_fired_at` | Alert rule chuyển sang firing | Thời điểm hệ thống phát hiện điều kiện cảnh báo |
| `page_created_at` | Nền tảng on-call tạo page/incident cần người trực xử lý | Điểm bắt đầu của chính sách acknowledge trong hệ thống on-call |
| `send_attempt_at` | Sender bắt đầu gửi notification qua một kênh | Độ trễ xử lý ở notification pipeline |
| `provider_accepted_at` | Provider chấp nhận request theo hợp đồng API | Thời gian phản hồi của receiver/provider |
| `delivered_at` | Có bằng chứng thông báo tới đích đã định nghĩa | Độ trễ delivery nếu kênh hỗ trợ receipt |
| `acknowledged_at` | Một người trực xác nhận nhận trách nhiệm | Thời gian xác nhận (MTTA theo định nghĩa đã chọn) |
| `action_started_at` | Người xử lý bắt đầu điều tra hoặc giảm thiểu | Thời gian từ page/ACK tới hành động đầu tiên |
| `mitigated_at` | Tác động đã được giảm hoặc có workaround | Thời gian giảm thiểu |
| `resolved_at` | Điều kiện cảnh báo hoặc tác động được xác nhận đã phục hồi | Thời gian khôi phục theo định nghĩa |

Thời gian acknowledge nên được tính từ một mốc ổn định trong hệ thống on-call, thường là lúc page/incident được tạo hoặc lúc page đầu tiên được dispatch theo hợp đồng đã thống nhất. Không lấy `provider_accepted_at` làm thời điểm người trực nhận trách nhiệm. Nếu chỉ có Alertmanager mà chưa có nền tảng on-call, cần định nghĩa rõ mốc thay thế và ghi nhận giới hạn của phép đo.

Các mốc này giúp phân biệt những tình huống khác nhau: alert firing chậm, notification gửi chậm, provider chấp nhận nhưng thiết bị chưa nhận, người trực nhận page muộn, hoặc đã acknowledge nhưng chưa bắt đầu hành động. Chúng cần được lưu riêng trong incident timeline.

## 2. Acknowledge là gì và khi nào được xem là hợp lệ?

Acknowledgment (ACK) là hành động một người trực xác nhận đã nhận trách nhiệm với page hoặc incident. ACK cho biết đã có một người tiếp nhận công việc và là tín hiệu để hệ thống dừng hoặc điều chỉnh escalation theo chính sách.

Một ACK hợp lệ nên có:

- Actor đã được xác thực, không phải tài khoản dùng chung.
- Incident/page ID cụ thể được acknowledge.
- Thời điểm thao tác được ghi theo UTC.
- Trạng thái mới, ví dụ `acknowledged` hoặc `assigned_to_responder`.
- Người/đội chịu trách nhiệm tiếp theo và ghi chú ngắn nếu cần.
- Event history có thể truy vấn lại, không chỉ cập nhật một dòng trạng thái cuối.

ACK không có nghĩa dịch vụ đã phục hồi, nguyên nhân đã rõ hoặc hành động khắc phục đã hoàn tất. Người trực có thể acknowledge để báo “tôi nhận việc” rồi bắt đầu điều tra sau đó. Nếu tổ chức cần đo khoảng trễ giữa hai việc, hãy ghi thêm `action_started_at` hoặc trạng thái `investigating`.

Một thao tác tự động của bot hoặc webhook chỉ được xem là ACK nếu chính sách cho phép và bot thực sự nhận trách nhiệm xử lý theo một workflow cụ thể. Việc provider trả HTTP 200, tạo incident hoặc đánh dấu message delivered không phải ACK của người trực.

## 3. Định nghĩa đồng hồ xác nhận

Một chính sách phải quy định rõ thời điểm bắt đầu, thời điểm dừng và trường hợp đồng hồ bị tạm dừng:

**Bắt đầu:** khi nền tảng on-call tạo page hoặc dispatch page đầu tiên tới lịch trực đang có hiệu lực. Nếu page bị tạo nhưng chưa gửi được do provider lỗi, đồng hồ ACK vẫn chạy; lỗi delivery cần kích hoạt đường dự phòng riêng.

**Dừng:** khi một người có quyền acknowledge đúng incident và hệ thống ghi nhận actor cùng timestamp. Nếu ACK bị gửi trùng, chỉ lần chuyển trạng thái hợp lệ đầu tiên dừng đồng hồ; event trùng vẫn có thể được lưu để audit.

**Không tự dừng khi:** provider accepted, email relay accepted, chat message created, thiết bị nhận push nhưng chưa có ACK, người nhận đọc thông báo, hoặc alert condition resolved. Những sự kiện này không chứng minh người trực đã nhận trách nhiệm.

**Không tự reset khi:** notification được gửi lại, page được gửi sang kênh thứ hai hoặc một alert instance mới được group vào cùng incident. Các lần gửi lặp không được làm mới đồng hồ vô hạn và trì hoãn escalation.

Nếu page được đóng vì alert resolved trước khi có người ACK, ghi rõ `resolved_without_ack` hoặc kết quả tương đương. Không tính đây là ACK thành công; báo cáo cần phân biệt sự cố tự phục hồi với sự cố đã được người trực tiếp nhận.

## 4. Chọn thời gian xác nhận theo urgency và tác động

Không có một thời hạn phù hợp cho mọi dịch vụ. Hãy xác định urgency từ mức độ ảnh hưởng, tốc độ tiêu thụ ngân sách lỗi, khả năng lan rộng, thời gian còn lại trước deadline nghiệp vụ và khả năng workaround.

Bảng dưới đây là ví dụ khởi điểm cho một tổ chức có trực liên tục; cần được service owner và on-call lead phê duyệt trước khi áp dụng:

| Mức phản ứng | Tình huống điển hình | Mục tiêu ACK tham khảo | Hành động sau ACK |
|---|---|---:|---|
| P1 / Immediate | Hành trình thiết yếu ngừng trên diện rộng, nguy cơ mất dữ liệu hoặc burn rate rất cao | 5 phút | Bắt đầu điều tra/giảm thiểu ngay; gọi incident commander khi cần |
| P2 / High | Một region hoặc cohort quan trọng suy giảm mạnh, có nguy cơ nhanh chóng vi phạm SLO | 10 phút | Xác minh phạm vi, chọn workaround hoặc chuyển cấp tới đội phụ thuộc |
| P3 / Normal | Tác động giới hạn, có workaround và có thể chờ một khoảng ngắn | 30 phút trong ca trực hoặc theo giờ làm việc | Tạo/nhận ticket, lên kế hoạch điều tra |
| P4 / Low | Tín hiệu sớm hoặc rủi ro chưa tạo tác động hiện tại | Không page; ticket có hạn xử lý | Theo dõi xu hướng và xử lý theo backlog |

Mốc 5/10/30 phút chỉ là ví dụ, không phải tiêu chuẩn phổ quát. Nếu một hợp đồng khách hàng yêu cầu phản ứng nhanh hơn, chính sách của dịch vụ phải phản ánh cam kết đó. Nếu đội không thể thực hiện mục tiêu đã đặt, cần điều chỉnh roster, routing hoặc mức page; không nên ghi một SLA đẹp nhưng không có khả năng đáp ứng.

## 5. Tách thời gian ACK khỏi thời gian bắt đầu hành động

Đội trực có thể acknowledge nhanh nhưng không bắt đầu xử lý trong thời gian hợp lý. Ngược lại, một kỹ sư có thể đang điều tra qua kênh incident commander nhưng quên bấm ACK. Để nhìn đúng tình hình, cần theo dõi cả hai mốc.

Ví dụ chính sách:

- P1: ACK trong 5 phút; cập nhật trạng thái `investigating` hoặc ghi nhận hành động đầu tiên trong 5 phút tiếp theo.
- P2: ACK trong 10 phút; xác nhận phạm vi và bước điều tra đầu tiên trong 15 phút tiếp theo.
- P3: ACK trong 30 phút làm việc; nhận ticket và ghi kế hoạch/ETA theo quy trình nhóm.

Các thời gian sau ACK là mục tiêu vận hành riêng. Không tự động escalation sang quản lý chỉ vì chưa có `action_started_at` nếu người trực đã thông báo đang chờ phụ thuộc hoặc đang phối hợp. Hãy định nghĩa trạng thái trung gian như `investigating`, `waiting_for_dependency`, `mitigating` và yêu cầu cập nhật lý do/ETA khi công việc bị chặn.

## 6. Thiết kế các cấp chuyển cấp

Escalation là chuyển thông báo hoặc trách nhiệm sang người/đội khác khi không có ACK hoặc khi sự cố vượt phạm vi xử lý của cấp hiện tại. Một chính sách thường có các cấp:

1. **Primary on-call:** người trực chính của dịch vụ nhận page đầu tiên.
2. **Secondary on-call:** người trực dự phòng nhận page nếu primary không ACK đúng hạn hoặc không thể xử lý.
3. **Service owner/technical lead:** nhận escalation khi cần quyết định kỹ thuật, rollback, thay đổi cấu hình hoặc điều phối phụ thuộc.
4. **Incident commander/operations lead:** điều phối sự cố diện rộng, phân vai và giao tiếp liên nhóm.
5. **Management/business escalation:** chỉ dùng khi mức tác động, nghĩa vụ hoặc quyết định kinh doanh đòi hỏi; không phải bước mặc định cho mọi page.

Mỗi cấp phải có người nhận, kênh liên lạc, lịch trực, điều kiện kích hoạt và hành động mong đợi. “Escalate to team” mà không có roster hoặc endpoint cụ thể không phải một đường chuyển cấp có thể kiểm thử.

### Escalation do không có ACK

Đây là trường hợp page đã được tạo nhưng chưa có người nhận trách nhiệm trong thời hạn:

- P1: page primary; nếu hết 5 phút chưa ACK, page secondary và thông báo incident commander theo policy.
- P2: page primary; nếu hết 10 phút chưa ACK, page secondary hoặc service lead.
- P3: nếu không được nhận trong thời gian làm việc mục tiêu, chuyển ticket tới queue/owner dự phòng và báo team lead.

Thời gian và cấp nhận cụ thể phải khớp lịch trực. Nếu primary đang unavailable hoặc lịch trực thiếu người, hệ thống cần chọn secondary ngay thay vì chờ hết toàn bộ timeout của primary.

### Escalation do mức độ sự cố tăng

Không cần chờ timeout ACK nếu tác động tăng đột ngột. Ví dụ, cảnh báo ban đầu P2 có thể chuyển P1 khi nhiều region mất khả năng thanh toán hoặc error budget burn vượt ngưỡng nghiêm trọng. Khi severity/urgency tăng, gửi page ngay tới các vai trò cần thiết và ghi lại lý do nâng mức. Đồng hồ escalation theo mức mới phải được định nghĩa rõ, không để một ACK cũ ngăn chuyển cấp khi trách nhiệm hoặc phạm vi thay đổi đáng kể.

## 7. Ma trận thời gian và hành động chuyển cấp

Một ma trận tham khảo:

| Mức | Lần gửi đầu | Nếu chưa ACK | Nếu vẫn chưa ACK | Nếu ACK nhưng không có tiến triển |
|---|---|---|---|---|
| P1 | Primary on-call ngay | Sau 5 phút: secondary + incident commander | Sau 5 phút tiếp theo: operations lead/manager theo policy | Sau thời gian action-start target: yêu cầu cập nhật trạng thái và hỗ trợ phụ thuộc |
| P2 | Primary on-call ngay | Sau 10 phút: secondary hoặc service lead | Sau 10 phút tiếp theo: incident commander nếu phạm vi tăng | Kiểm tra workaround, ETA và nguy cơ vi phạm SLO |
| P3 | Ticket/queue của owner | Sau 30 phút làm việc chưa nhận: queue dự phòng | Quá hạn xử lý: team lead | Chuyển thành incident/page nếu tác động hoặc urgency tăng |
| P4 | Backlog hoặc báo cáo định kỳ | Theo SLA backlog | Quá hạn: review priority | Nâng mức khi có bằng chứng tác động mới |

Đây là ví dụ minh họa. Tránh escalation quá nhiều cấp trong vài phút nếu người nhận không thể hành động nhanh hơn. Mỗi bước phải bổ sung năng lực, thẩm quyền hoặc khả năng điều phối; nếu chỉ lặp lại cùng một page tới nhiều người, đó là fan-out chứ chưa chắc là escalation hữu ích.

## 8. Cấu hình escalation trong nền tảng on-call

Prometheus và Alertmanager phát hiện, group, route và gửi notification. Chúng không tự cung cấp đầy đủ quy trình xác nhận của con người và escalation theo ACK. Thời hạn ACK, roster, chuyển cấp và incident state thường được cấu hình trong nền tảng on-call hoặc workflow tích hợp.

Một policy giả lập để diễn đạt logic (không phải cú pháp của nhà cung cấp cụ thể):

```yaml
policy_name: checkout-production
timezone: UTC
levels:
  - urgency: immediate
    acknowledge_within: 5m
    targets:
      - primary_on_call
    on_timeout:
      - notify: secondary_on_call
      - notify: incident_commander
    action_start_target: 5m

  - urgency: high
    acknowledge_within: 10m
    targets:
      - primary_on_call
    on_timeout:
      - notify: secondary_on_call
      - notify: service_owner
    action_start_target: 15m

  - urgency: normal
    acknowledge_within: 30m
    targets:
      - service_queue
    on_timeout:
      - notify: team_lead
    business_hours_only: true
```

Đây là cấu hình minh họa để thảo luận chính sách; tên field, biểu diễn duration và hỗ trợ timezone phụ thuộc nền tảng on-call. Cần chuyển policy sang định dạng chính thức của công cụ đang dùng và kiểm thử bằng incident thử nghiệm trước khi bật production.

Alertmanager route có thể phân loại receiver theo severity hoặc urgency:

```yaml
route:
  receiver: operations-ticket
  group_by: [alertname, service, environment, urgency]
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-primary
    - matchers:
        - urgency="high"
      receiver: oncall-primary
    - matchers:
        - urgency="normal"
      receiver: operations-ticket
```

Các receiver trên cần trỏ tới integration có khả năng tạo page/incident và trả về định danh ổn định. Việc chuyển từ primary sang secondary do on-call platform thực hiện theo ACK state; không mô phỏng escalation bằng cách chỉ gửi cùng một webhook tới nhiều người mà không theo dõi trách nhiệm.

## 9. Lịch trực, timezone và ngày nghỉ

Thời gian xác nhận chỉ có ý nghĩa nếu hệ thống biết ai đang trực ở thời điểm page được tạo. Roster cần có primary, secondary, lịch bắt đầu/kết thúc, timezone, vùng phủ dịch vụ và người thay thế khi nghỉ hoặc đổi ca.

Các quy tắc cần xác định:

- Dùng một timezone chuẩn cho lưu trữ timestamp, thường là UTC; hiển thị theo timezone của lịch trực hoặc người nhận.
- Xử lý daylight saving time nếu roster dùng khu vực có DST; tránh tạo khoảng trống hoặc hai người cùng được xem là primary ngoài ý muốn.
- Quy định thời điểm bàn giao ca và người chịu trách nhiệm với incident đang mở.
- Có quy trình swap ca và phê duyệt thay đổi roster; cập nhật số liên lạc và kênh dự phòng.
- Có người nhận dự phòng khi primary/secondary nghỉ, mất kết nối hoặc không thể acknowledge.
- Không áp dụng “business hours” cho page P1 nếu sự cố cần phản ứng 24/7; ticket P3/P4 có thể theo giờ làm việc.

Nếu lịch trực không tìm được người nhận, phải coi đây là lỗi routing/on-call coverage và chuyển sang đường dự phòng đã định nghĩa. Không để page nằm trong queue vô thời hạn.

## 10. Xử lý delivery failure riêng với no-ack

Có hai tình huống khác nhau:

**Delivery failure:** sender không thể gửi hoặc provider từ chối request. Không nên chờ hết ACK timeout mới hành động. Cần retry theo policy, kiểm tra idempotency, chuyển kênh dự phòng và cảnh báo đội sở hữu notification platform.

**No-ack:** notification đã được gửi hoặc provider chấp nhận theo hợp đồng nhưng chưa có người acknowledge trong thời hạn. Cần chuyển cấp theo roster/on-call policy.

Nếu trạng thái delivery là `unknown` do timeout, hệ thống nên truy vấn provider bằng request ID/idempotency key trước khi gửi lặp để tránh tạo page/incident trùng. Tuy nhiên, việc truy vấn không được làm trì hoãn quá lâu đường dự phòng cho P1.

Không coi HTTP 2xx hoặc message ID là ACK. Không coi một delivery receipt là bằng chứng người trực đã nhận trách nhiệm. Hai bộ đếm cần theo dõi riêng: thời gian delivery và thời gian acknowledge.

## 11. Handoff khi người trực đổi ca

Một page đã được acknowledge không nên tự động quay lại trạng thái chưa có owner khi hết ca. Người đang xử lý phải bàn giao trách nhiệm rõ ràng cho người nhận ca:

- Incident nào vẫn mở và mức urgency hiện tại.
- Ai đang là owner, ai là secondary hoặc incident commander.
- Tình trạng SLI/SLO, phạm vi ảnh hưởng và diễn biến gần nhất.
- Hành động đã thực hiện, kết quả và giả thuyết đang kiểm tra.
- Việc tiếp theo, thời hạn, điều kiện escalation và phụ thuộc đang chờ.
- Silence, maintenance window hoặc thay đổi routing đang hoạt động.

Người nhận ca cần xác nhận đã tiếp nhận incident. Ghi `handoff_at`, `from_actor`, `to_actor` và `accepted_at`. Nếu không có người nhận ca xác nhận, escalation theo policy phải tiếp tục tới secondary hoặc team lead. Không đóng incident chỉ vì người trực hiện tại hết ca.

## 12. Ví dụ timeline P1 và cách tính thời gian

Giả sử checkout production có sự cố P1, mục tiêu ACK là 5 phút:

```text
10:00:00  Alert chuyển firing
10:00:02  On-call platform tạo page INC-8421
10:00:03  Notification gửi tới primary
10:00:05  Provider chấp nhận request
10:01:00  Có delivery receipt tới thiết bị
10:05:02  Hết ACK target 5 phút tính từ page_created_at
10:05:03  Hệ thống page secondary và incident commander
10:06:10  Secondary acknowledge incident
10:06:40  Secondary bắt đầu điều tra
10:09:00  Primary xác nhận không thể xử lý và bàn giao
10:18:00  Rollback hoàn tất, SLI bắt đầu phục hồi
10:23:00  Alert resolved
```

Từ timeline này:

- Provider acceptance latency = 3 giây kể từ send attempt (10:00:03 → 10:00:05).
- Delivery latency = 56 giây kể từ provider accepted nếu receipt phản ánh đúng delivery tới thiết bị.
- ACK latency = 6 phút 8 giây từ page creation tới ACK của secondary (10:00:02 → 10:06:10).
- ACK target 5 phút bị vi phạm vì primary không ACK trước 10:05:02; escalation được kích hoạt đúng thời điểm.
- Action-start latency từ page creation tới hành động đầu tiên = 6 phút 38 giây.

Không tính ACK latency từ thời điểm Alert firing nếu mục tiêu chính sách bắt đầu tại `page_created_at`. Có thể báo cáo thêm detection-to-ACK để đo toàn hành trình, nhưng phải đặt tên chỉ số riêng và giữ định nghĩa ổn định.

## 13. Những tình huống đặc biệt cần quy định trước

### Page được acknowledge rồi người xử lý mất kết nối

Nếu người trực ACK nhưng không thể tiếp tục, họ cần chuyển incident cho secondary hoặc người thay thế và ghi lý do. Nếu nền tảng phát hiện người nhận không còn online, có thể kích hoạt reassign theo policy. Không tự coi ACK cũ là bảo đảm incident vẫn có owner.

### Nhiều người cùng acknowledge

Khi nhiều người ACK gần như đồng thời, hệ thống cần xác định một owner chính và lưu các actor khác là người tham gia. Không để thao tác thứ hai ghi đè owner mà không có audit. Có thể cho phép team ACK chung nếu có cơ chế assign một người chịu trách nhiệm tiếp theo.

### Incident được group từ nhiều alert

Một incident có thể chứa nhiều alert instance. ACK incident có thể dừng escalation cho group nếu toàn bộ alert thuộc cùng một vấn đề và owner có trách nhiệm với tất cả. Nếu alert mới có phạm vi/đội khác, cần tách incident hoặc chuyển cấp phù hợp; không để ACK cũ che một sự cố độc lập.

### Alert resolved trước khi có ACK

Ghi nhận `resolved_without_ack`, giữ timeline và phân biệt với một page đã được xử lý. Nếu tác động lớn hoặc có giao dịch tồn đọng, có thể vẫn cần người xác nhận và hậu kiểm dù metric đã phục hồi.

### Severity tăng trong khi incident đã được ACK

Gửi update tới owner hiện tại và gọi thêm vai trò cần thiết. ACK ban đầu không miễn trừ việc chuyển cấp khi mức độ sự cố thay đổi. Lưu lý do nâng mức, thời điểm và người quyết định.

## 14. Các lỗi thiết kế thời gian xác nhận và chuyển cấp

- **Không định nghĩa điểm bắt đầu đồng hồ:** các nhóm tính ACK từ alert firing, provider accepted hoặc incident creation khác nhau nên số liệu không thể so sánh.
- **Dùng delivery làm ACK:** provider trả 2xx nhưng không ai nhận trách nhiệm; hệ thống dừng escalation quá sớm.
- **Đặt mục tiêu không khả thi:** ACK 2 phút nhưng roster không có coverage hoặc kênh gửi mất nhiều phút.
- **Timeout giống nhau cho mọi urgency:** page P1 bị chậm hoặc ticket P3 tạo áp lực không cần thiết.
- **Retry làm reset ACK timer:** thông báo lặp khiến escalation bị trì hoãn vô hạn.
- **Không có secondary:** primary không phản hồi thì incident bị bỏ quên.
- **Escalation chỉ gửi lại cùng một người:** tăng nhiễu mà không thay đổi năng lực xử lý.
- **Không phân biệt no-ack và delivery failure:** chờ ACK timeout dù notification chưa tới provider.
- **Không ghi action started:** ACK nhanh tạo cảm giác tốt dù điều tra chưa bắt đầu.
- **ACK tự động không có owner:** bot hoặc integration dừng escalation dù không ai chịu trách nhiệm.
- **Hết ca làm mất owner:** incident mở nhưng không được bàn giao.
- **Đóng incident khi alert resolved:** công việc còn lại và tác động tồn đọng bị bỏ qua.

## 15. Kiểm thử chính sách ACK và escalation

Kiểm thử phải chạy từ alert tới người nhận và xác minh các mốc thời gian thực tế:

1. **ACK đúng hạn:** page primary và acknowledge trước target; xác nhận escalation dừng và actor/timestamp được lưu.
2. **Không ACK:** để primary không phản hồi; xác nhận secondary được page đúng hạn và đồng hồ không bị reset bởi repeat notification.
3. **Không có primary trong roster:** xác nhận hệ thống chọn fallback hoặc báo lỗi coverage ngay, không chờ timeout vô ích.
4. **Delivery failure:** làm provider từ chối hoặc timeout; xác nhận retry/fallback được kích hoạt độc lập với no-ack timer.
5. **Provider accepted nhưng không có ACK:** xác nhận hệ thống không đánh đồng accepted với acknowledged.
6. **ACK nhưng không bắt đầu hành động:** xác nhận action-start target được theo dõi và có cơ chế cập nhật/escalation phù hợp.
7. **Severity tăng:** nâng P2 lên P1; xác nhận vai trò cần thiết được thông báo ngay và lịch sử ghi nhận thay đổi.
8. **Resolved trước ACK:** xác nhận trạng thái `resolved_without_ack` và báo cáo không tính nhầm thành ACK đúng hạn.
9. **Nhiều người ACK:** xác nhận owner chính, participant và audit không bị ghi đè.
10. **Đổi ca:** bàn giao incident đang mở; xác nhận người nhận ca accept và trách nhiệm không bị bỏ trống.
11. **Timezone/DST:** kiểm tra lịch trực qua ranh giới ngày, timezone và DST nếu có.
12. **Incident group:** ACK một incident có nhiều alert; xác nhận alert độc lập không bị che.
13. **Escalation storm:** tạo nhiều page cùng lúc; xác nhận grouping, rate limit và ưu tiên P1 vẫn hoạt động.
14. **Kênh dự phòng:** làm kênh chính lỗi; xác nhận fallback tới đúng người và không tạo incident trùng.

Sau diễn tập, đo tỷ lệ ACK đúng hạn theo urgency, p50/p90/p95 acknowledgment latency, action-start latency, escalation rate, delivery failure rate, số page không có owner và số incident được resolved mà không có ACK. Phân tích theo dịch vụ, ca trực, khu vực và kênh để tìm điểm nghẽn. Không chỉ tối ưu thời gian ACK; phải xác nhận việc chuyển cấp giúp incident có người đủ năng lực bắt đầu hành động.

## 16. Mẫu chính sách thời gian xác nhận và chuyển cấp

Mẫu sau giúp service owner, SRE và on-call lead thống nhất trước khi cấu hình:

```text
Dịch vụ / hành trình người dùng:
SLI/SLO và tiêu chí phân loại severity/urgency:
Mức P1/P2/P3/P4 và điều kiện kích hoạt:
Mốc bắt đầu đồng hồ ACK:
Mốc dừng đồng hồ ACK:
Mục tiêu ACK theo từng mức:
Mục tiêu action-start sau ACK:
Primary on-call và roster:
Secondary on-call và roster:
Service owner / technical lead:
Incident commander / operations escalation:
Thời gian chờ mỗi cấp:
Điều kiện nâng severity và chuyển cấp ngay:
Delivery failure và kênh dự phòng:
Quy tắc retry, idempotency và không reset ACK timer:
Xử lý resolved_without_ack:
Quy trình handoff khi đổi ca:
Timezone, business hours và ngày nghỉ:
Dashboard, audit event và chỉ số theo dõi:
Runbook và hành động đầu tiên:
Kịch bản kiểm thử, người phê duyệt và ngày xem xét lại:
```

Trước khi đưa chính sách vào production, hãy xác nhận mốc bắt đầu/dừng đồng hồ được định nghĩa nhất quán; mục tiêu ACK phù hợp với urgency và năng lực roster; delivery failure có đường xử lý riêng; no-ack chuyển tới người có khả năng hành động; ACK không bị hiểu nhầm là phục hồi; và incident đang mở luôn có owner qua các lần escalation, đổi ca và thay đổi severity. Khi từng mốc được ghi lại và kiểm thử, đội vận hành có thể biết page đã được tiếp nhận đúng hạn hay chưa, ai đang chịu trách nhiệm và khi nào cần gọi cấp hỗ trợ tiếp theo.
