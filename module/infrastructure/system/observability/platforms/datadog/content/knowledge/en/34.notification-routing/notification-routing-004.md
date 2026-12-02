# Tích hợp email, Slack, Microsoft Teams và công cụ trực vận hành

Một monitor Datadog có thể phát hiện độ trễ tăng đúng lúc nhưng sự cố vẫn chậm được xử lý nếu thông báo tới sai nhóm, nằm trong kênh không ai theo dõi hoặc không có người nhận trách nhiệm. Tích hợp thông báo cần nối được tín hiệu kỹ thuật với người có khả năng hành động.

Bài học thuộc chương **Định tuyến thông báo**, tập trung kết nối email, Slack, Microsoft Teams và công cụ trực vận hành với monitor Datadog. Các địa chỉ, handle, service và timeline dưới đây là giả định cho lab. Nội dung hướng dẫn thao tác để người học thực hiện trong phạm vi được giao; bài viết không tự kết nối tài khoản, cài ứng dụng, sửa monitor, tạo Page hay gửi thông báo thử.

## 1. Hiểu đường đi của thông báo

Có thể hình dung luồng xử lý như sau:

```mermaid
flowchart LR
    A[Metric, log hoặc trace] --> B[Monitor đánh giá]
    B --> C[Chọn người nhận và nội dung]
    C --> D[Integration chuyển tới đích]
    D --> E[Người phụ trách nhận và xử lý]
```

Mỗi đoạn trả lời một câu hỏi khác nhau:

| Đoạn cần xác minh | Câu hỏi vận hành |
|---|---|
| Tín hiệu → monitor | Query có phát hiện đúng tình huống, đúng service và environment không? |
| Monitor → người nhận | Transition này render ra handle nào; có rule bổ sung recipient không? |
| Người nhận → integration | Handle có ánh xạ tới đúng tài khoản, tenant, channel hoặc paging service không? |
| Integration → đích | Có bằng chứng tin đã xuất hiện ở đích cần kiểm tra không? |
| Đích → người xử lý | Ai nhận trách nhiệm, theo lịch nào và làm gì khi không có phản hồi? |

“Tin xuất hiện trong Slack” mới là một phần của đường đi. Nó không tự chứng minh người trực đang thức, có quyền mở log/APM hoặc đã bắt đầu điều tra. Tương tự, monitor ALERT và Page đang được acknowledge là hai trạng thái thuộc hai lớp xử lý khác nhau.

Trong module quan sát hệ thống, notification nên đưa người nhận tới đúng dashboard, log và trace để kiểm chứng giả thuyết. Không cần chép toàn bộ telemetry vào tin nhắn: scope rõ và đường dẫn điều tra hữu ích thường giúp bắt đầu nhanh hơn một thông báo rất dài.

## 2. Chọn vai trò của từng kênh trước khi cấu hình

Không có yêu cầu mọi monitor phải gửi vào cả bốn loại đích. Chọn đích theo việc người nhận cần làm và thời gian phản hồi đã thống nhất.

| Đích | Vai trò phù hợp trong thiết kế giả định | Điều phải xác minh |
|---|---|---|
| Email | Theo dõi, lưu dấu trao đổi hoặc nhận thông tin có thể xử lý theo quy trình hộp thư | Hộp thư/nhóm thư còn chủ sở hữu và có người xử lý |
| Slack | Cộng tác nhanh trong kênh mà nhóm vận hành đang dùng | Đúng workspace, channel, thành viên và app |
| Microsoft Teams | Cộng tác trong team/channel của tổ chức | Đúng tenant, team, channel và đường tích hợp hiện hành |
| Công cụ trực vận hành | Giao việc khẩn, định tuyến theo lịch và chuyển cấp khi chưa được tiếp nhận | Đúng đội, lịch trực, escalation và phương thức liên lạc của người trực |

Ví dụ tự dựng:

- Lỗi checkout ảnh hưởng khách hàng: paging cho đội đang trực; chat là nơi nhóm cùng theo dõi điều tra.
- Dung lượng lab gần đầy nhưng chưa cần phản ứng ngoài giờ: thông báo tới kênh lab và hộp thư phụ trách theo quy ước của nhóm.
- Chất lượng telemetry suy giảm: gửi cho đội sở hữu đường thu thập, cùng thông tin về nguồn bị mất quan sát.

Đây là cách phân công của ví dụ, không phải mapping severity mặc định của sản phẩm. Một hộp thư có quy trình xử lý chặt chẽ có thể là đích chính cho một loại công việc; một kênh chat đông người vẫn có thể không có ai chịu trách nhiệm.

Khi dùng nhiều đích, ghi rõ ai là **người xử lý chính**, ai chỉ cần biết và kênh nào ghi nhận việc nhận trách nhiệm. Tránh để mỗi nơi nghĩ nơi còn lại sẽ xử lý.

## 3. Tách tên handle khỏi danh tính đích thật

Handle là tên Datadog dùng để chọn recipient. Nó không chứng minh endpoint phía sau còn đúng. Một tên như `lab-checkout` có thể bị ánh xạ nhầm sang channel cũ hoặc paging service thuộc đội khác nếu cấu hình thay đổi.

Datadog dùng các `@notification` trong cấu hình người nhận. Chọn recipient từ gợi ý của giao diện để đối chiếu handle đã cấu hình; xem [Notifications — Notification recipients](https://docs.datadoghq.com/monitors/notify/#notification-recipients).

Các dạng minh họa:

```text
Email:       @ops-lab@example.com
Slack:       @slack-lab-checkout
Teams:       @teams-lab-checkout
PagerDuty:   @pagerduty-lab-checkout
On-Call:     @oncall-lab-checkout
```

Những dòng này mô tả cú pháp, không xác nhận các đích đã tồn tại. Dòng email cần địa chỉ thực được phép sử dụng; những handle integration cần được cấu hình trước. Handle Slack thực tế có thể kèm tên account/workspace; sử dụng đúng lựa chọn hiện ra trong organization của mình.

Để quản lý ánh xạ trong bài tập, dùng bảng thiết kế như sau:

| Tên logic | Đích dự kiến | Chủ sở hữu xác nhận | Mục đích |
|---|---|---|---|
| `mail-checkout-lab` | Hộp thư nhóm lab | Nhóm checkout lab | Theo dõi và nhận recovery |
| `chat-checkout-lab` | Một Slack workspace/channel hoặc một Teams tenant/team/channel đã chọn | Nhóm cộng tác lab | Điều tra chung |
| `page-checkout-lab` | Đội/lịch paging lab | Người quản lý lịch trực lab | Nhận trách nhiệm và escalation |

Bảng không chứa token hoặc URL bí mật. Khi cần tham chiếu endpoint, dùng tên tài nguyên và vị trí cấu hình được quản lý, không dán credential vào mô tả monitor.

Hai channel trùng tên ở hai workspace không phải cùng một đích. Tương tự, Datadog Team, Microsoft Teams team và PagerDuty service là ba loại đối tượng khác nhau dù tên hiển thị giống nhau.

## 4. Email: xác minh hộp thư và người chịu trách nhiệm

Datadog hỗ trợ `@<EMAIL>` cho người nhận ngoài Datadog. Địa chỉ thuộc Datadog user đang pending invitation hoặc disabled không nhận notification; bộ lọc thư cũng có thể chặn tin. Đối chiếu [Notifications — Email](https://docs.datadoghq.com/monitors/notify/#email).

Một cách triển khai lab:

1. Chọn hộp thư hoặc danh sách phân phối do nhóm lab kiểm soát.
2. Xác minh người sở hữu hộp thư và ai đang đọc thư theo mục tiêu của lab.
3. Điền recipient vào monitor hoặc rule theo thiết kế đã thống nhất.
4. Khi được phép gửi thử, kiểm tra ở hộp thư đích và lưu dấu kết quả tối thiểu.
5. Kiểm tra cả thông báo ban đầu và thông báo kết thúc chu kỳ cần theo dõi.

Đừng nhầm “địa chỉ gõ đúng” với “mọi thành viên nhóm đã nhận”. Mailing list có thể đổi thành viên, chặn người gửi bên ngoài hoặc phân phối khác nhau theo chính sách tổ chức. Nếu tin xuất hiện trong hộp thư nhóm nhưng không tới một cá nhân, cần kiểm tra đường phân phối thư; sửa threshold của monitor không giải quyết đoạn này.

Email gửi tới một người cũng không tự cấp cho người đó quyền mở monitor, dashboard, log hay trace trong Datadog. Người học cần kiểm tra khả năng truy cập tài nguyên điều tra theo quyền phù hợp; không biến dashboard thành công khai chỉ để khắc phục một đường dẫn không mở được.

Với email, ưu tiên tiêu đề có service, environment và vấn đề; phần đầu nội dung nêu hành động cần làm. Tên cá nhân thay đổi theo ca trực nên có thể làm cấu hình recipient nhanh lỗi thời. Nếu quy trình đã có đội và lịch trực, dùng đúng cơ chế phân công của quy trình đó thay vì đoán một địa chỉ đang trực.

## 5. Slack: kết nối workspace và xác nhận channel

Với Datadog App for Slack, thêm workspace trong integration rồi cấp quyền theo quy trình quản trị. Channel nhận thông báo phải hiện trong integration tile. Với private channel, mời app vào channel; public channel có thể thêm qua tile hoặc mời app. Xem [Slack — Setup](https://docs.datadoghq.com/integrations/slack/#setup).

Sau đó chọn đúng recipient `@slack...` từ gợi ý. Không lấy tên channel nhìn thấy ở một workspace rồi tự coi đó là handle chính xác của workspace khác.

Ví dụ thiết kế lab có một workspace `Lab Operations` và channel `lab-checkout`. Người triển khai cần trả lời:

- Workspace được kết nối có đúng tổ chức dự kiến không?
- App có mặt tại channel và channel có xuất hiện trong cấu hình Datadog không?
- Người trực lab có thể xem channel, kể cả khi channel là private không?
- Thông báo có đủ service/environment để tránh nhầm với production không?
- Người nhận biết nơi nào để ghi nhận đã tiếp nhận công việc không?

Trong bước kiểm tra được phép, nhìn trực tiếp channel đích thay vì kết luận từ việc handle đã được lưu. Một người thấy tin trên máy mình chưa chứng minh tất cả người trực có cùng thiết lập notification của Slack.

Để giữ quá trình điều tra dễ theo dõi, có thể quy ước thảo luận dưới một thông báo gốc và ghi người phụ trách ở đầu thread. Quy ước làm việc của nhóm cần được ghi rõ, đặc biệt khi nhiều nhóm cùng đọc kênh.

Nếu dùng tính năng threading qua monitor notification rule, Datadog hỗ trợ gom notification theo alert cycle nhưng đây là best-effort; lỗi có thể khiến tin gửi riêng. Không dùng việc “tin phải nằm trong thread” làm dấu hiệu duy nhất chứng minh không có cảnh báo. Tham khảo [Slack — Threading notifications](https://docs.datadoghq.com/integrations/slack/#threading-notifications-in-slack).

## 6. Microsoft Teams: dùng đúng tenant, team và channel

Datadog hiện hướng dẫn Datadog App theo tenant: kết nối tenant, thêm app vào team, rồi tạo handle chọn team/channel. Recipient dùng `@teams-<HANDLE>`. Loại private/shared channel có điều kiện riêng cần đối chiếu phiên bản đang dùng. Xem [Microsoft Teams — Setup](https://docs.datadoghq.com/integrations/microsoft-teams/#setup).

Chuỗi danh tính cần ghi rõ trong lab:

```text
Datadog organization/site
→ Microsoft tenant đã kết nối
→ Microsoft Teams team
→ channel đích
→ notification handle
```

Có nhiều channel cùng tên là tình huống hoàn toàn có thể xảy ra trong thiết kế tổ chức. Việc chọn đúng tenant/team quan trọng ngang việc chọn tên channel. Trước khi chuyển cảnh báo thật, người sở hữu channel cần xác nhận đích và nhóm người được xem nội dung.

Microsoft xác nhận Office 365 Connectors, gồm connector-based Incoming Webhooks, đã retired tháng 5/2026. Không dùng hướng dẫn connector cũ để triển khai mới. Đường webhook hiện hành dùng Workflows; xem [Microsoft Learn — Create Incoming Webhooks](https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook).

Nếu dùng Microsoft Workflows Webhooks thay cho Datadog App, cấu hình workflow tương thích rồi tạo handle trong phần Workflows của integration theo [hướng dẫn Datadog Microsoft Teams](https://docs.datadoghq.com/integrations/microsoft-teams/#create-a-microsoft-workflows-webhook). URL webhook là thông tin cần bảo vệ, không đặt trong message hoặc tài liệu chia sẻ rộng.

Không giả định Workflows và Datadog App có cùng quyền tương tác, cùng khả năng hiển thị và cùng vòng đời quản lý. Chọn một đường tích hợp cụ thể cho lab, ghi rõ đường đang dùng và kiểm chứng thực tế tại đích.

## 7. Quản lý chủ sở hữu của đường Teams Workflows

Một workflow có thể gửi đúng trong ngày tạo nhưng dừng hoạt động khi người tạo rời nhóm hoặc connection mất hiệu lực. Microsoft lưu ý workflow gắn với owner cụ thể, không tự thuộc về Teams team/channel; có thể bổ sung co-owner để duy trì quản lý. Xem [Microsoft Learn — Workflows limitations](https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook#limitations).

Trong hồ sơ tích hợp, tách ba trách nhiệm:

| Trách nhiệm | Cần biết điều gì |
|---|---|
| Sở hữu nghiệp vụ của đích | Nhóm nào cần nhận notification và xử lý công việc? |
| Quản trị workflow/connection | Ai có thể sửa, khôi phục quyền hoặc bàn giao workflow? |
| Sở hữu cấu hình Datadog | Ai quản lý handle, monitor/rule và kiểm tra ánh xạ? |

Ba trách nhiệm có thể do cùng một nhóm đảm nhiệm, nhưng không nên bỏ trống chỉ vì “đã có URL webhook”. Một tên handle ổn định không tự giữ cho workflow phía sau hoạt động.

Với lab, ghi lại tên workflow, chủ sở hữu và đích bằng thông tin tham chiếu không chứa secret. Khi đổi owner, đổi connection hoặc thay channel, coi đây là thay đổi đường chuyển giao cần kiểm chứng lại. Không đợi tới một sự cố quan trọng mới phát hiện đường tích hợp đã phụ thuộc vào tài khoản không còn sử dụng.

Nếu tồn tại hai workflow cùng gửi tới một channel trong thời gian chuyển đổi, ghi rõ cái nào đang phục vụ và cái nào đang được kiểm tra. Tắt đường cũ chỉ sau khi đã chứng minh đường mới phù hợp với kế hoạch chuyển đổi và có cách quay lại; tránh để hai đường cùng tạo tác động mà người trực không biết.

## 8. PagerDuty: ánh xạ monitor tới đúng service trực vận hành

PagerDuty là một ví dụ công cụ paging bên ngoài Datadog. Theo [Datadog — PagerDuty](https://docs.datadoghq.com/integrations/pagerduty/#setup), cấu hình service và integration key phía PagerDuty, rồi thêm service tương ứng trong integration Datadog. Recipient có dạng `@pagerduty-<serviceName>`; phải có tên service, không dùng `@pagerduty` đơn lẻ.

Quy trình học trong môi trường được phép:

1. Người quản lý paging xác nhận service lab và đội chịu trách nhiệm.
2. Người có quyền cấu hình integration thực hiện kết nối bằng credential được quản lý.
3. Chọn handle service lab từ gợi ý trong cấu hình notification.
4. Đối chiếu lịch, người nhận và chính sách escalation phía paging theo mục tiêu của bài tập.
5. Khi được phép thử, kiểm chứng cả trigger và recovery trên cùng tình huống lab.

Một tên service PagerDuty không tự tương đương `service:checkout` trong telemetry. Tag telemetry hỗ trợ mô tả và định tuyến; handle integration chọn service phía paging. Cần xác minh quan hệ đó thay vì dựa vào tên giống nhau.

Không chép integration key vào message, runbook phổ biến hoặc ảnh chụp màn hình bàn giao. Người nhận notification chỉ cần biết vấn đề và nơi điều tra; họ thường không cần credential dùng để kết nối hai hệ thống.

Datadog nêu giới hạn 1.024 ký tự cho notification gửi PagerDuty, vì vậy mô tả có thể bị cắt. Đặt thông tin nhận diện và hành động đầu tiên ở đầu; nội dung dài đặt ở tài nguyên điều tra được cấp quyền. Tham khảo [PagerDuty — Sending monitor alerts](https://docs.datadoghq.com/integrations/pagerduty/#sending-monitor-alerts-to-pagerduty).

Đừng coi PagerDuty đã tạo incident là bằng chứng người trực đã acknowledge. Cần đọc trạng thái tương ứng ở hệ thống paging và theo quy trình của tổ chức.

## 9. Datadog On-Call: từ đội sở hữu tới người đang trực

Nếu organization dùng Datadog On-Call, Page được gửi tới đội đã onboard bằng handle `@oncall-<team-handle>`. Chẳng hạn đội lab có handle `lab-checkout` dùng `@oncall-lab-checkout`. Xem [On-Call — Trigger Pages from monitors](https://docs.datadoghq.com/incident_response/on-call/pages/#trigger-pages-from-monitors).

Một đội Datadog được gắn trên monitor để thể hiện ownership chưa tự chứng minh đội đó đã có cấu hình On-Call đầy đủ. Trước khi nhận một Page làm đầu ra mong đợi, xác minh đội, lịch trực, routing và escalation trong môi trường đang dùng.

Trong On-Call, Page có các trạng thái chính:

| Trạng thái Page | Ý nghĩa cần phân biệt |
|---|---|
| Triggered | Đang chờ có người nhận trách nhiệm |
| Acknowledged | Người phản hồi đã nhận việc |
| Resolved | Page đã được đóng |

Đối chiếu [Pages — Lifecycle](https://docs.datadoghq.com/incident_response/on-call/pages/). Việc acknowledge Page không có nghĩa metric đã về ngưỡng khỏe; monitor có thể vẫn ALERT trong lúc người trực điều tra. Đóng Page cũng cần đặt trong bối cảnh chính sách đóng, không tự thay bằng chứng kiểm tra business request.

Escalation policy của On-Call có thể chọn người, đội hoặc người đang trực theo schedule và đặt thời gian chuyển cấp. Xem [Escalation Policies](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/). Ví dụ thiết kế tự dựng:

| Tình huống lab | Đầu ra cần kiểm tra |
|---|---|
| Người trực chính nhận Page | Đúng người đang thuộc ca và có khả năng nhận trách nhiệm |
| Người chính chưa acknowledge | Đường chuyển cấp đã thống nhất có người dự phòng |
| Đổi ca giữa chừng | Quy trình bàn giao chỉ rõ ai đang chịu trách nhiệm |
| Đội có khoảng trống lịch | Người quản lý lịch nhận biết và có phương án xử lý |

Người trực còn cần kiểm tra notification preferences, contact method và khả năng nhận trên thiết bị. Khả năng phone/SMS phụ thuộc hỗ trợ địa điểm; không giả định mọi số đều dùng được. Xem [On-Call — Notification Preferences](https://docs.datadoghq.com/incident_response/on-call/notification_preferences/).

Nếu đồng thời gửi tới PagerDuty và Datadog On-Call, xác định rõ đó là lựa chọn có chủ đích, thử nghiệm chuyển đổi hay cấu hình trùng. Hai hệ thống có thể tạo hai Page/incident và hai chuỗi escalation; thêm một đích không tự tạo khả năng dự phòng được điều phối.

## 10. Thiết kế đầy đủ vòng đời trigger và recovery

Tích hợp ban đầu thường được kiểm tra bằng một thông báo ALERT. Tuy nhiên, người nhận còn cần biết khi nào điều kiện kết thúc và đối tượng paging nào cần được đóng.

Với PagerDuty và Datadog On-Call, tài liệu yêu cầu handle có mặt trong recovery notification để tự resolve đối tượng đã được monitor kích hoạt. Nếu handle chỉ nằm trong nhánh `is_alert`, auto-resolution không hoạt động theo cơ chế đó. Xem [PagerDuty — Severity mapping and recovery](https://docs.datadoghq.com/integrations/pagerduty/#severity-mapping-for-monitors-and-incidents) và [On-Call — Resolving Pages automatically](https://docs.datadoghq.com/incident_response/on-call/pages/#resolving-pages-automatically).

Để thiết kế vòng đời, lập bảng trước khi viết template:

| Transition giả định | Người cần biết | Kết quả cần kiểm chứng |
|---|---|---|
| OK → ALERT | Đội xử lý chính, channel điều tra | Đúng đích và có cơ chế nhận trách nhiệm |
| ALERT kéo dài/renotify | Theo chính sách đã chọn | Không nhầm là một incident mới nếu vẫn cùng vấn đề |
| ALERT → OK | Những đích cần biết recovery, gồm handle paging phù hợp | Thông báo có đủ handle và đối tượng tương ứng được xử lý đúng |
| ALERT → WARNING, nếu monitor có warning | Theo thiết kế riêng của transition này | Không mặc định đồng nhất với ALERT → OK |
| NO DATA, nếu có thông báo | Đội chịu trách nhiệm theo mục tiêu mất quan sát | Nội dung không gọi thiếu telemetry là business error đã xác nhận |

Renotification của monitor và escalation của công cụ trực là hai cơ chế khác nhau. Không cấu hình chúng bằng cách đoán rằng mỗi lần nhắc sẽ có tác dụng giống nhau ở mọi integration. Chọn một tình huống lab, ghi trạng thái trước/sau và đối chiếu hành vi công cụ đang dùng.

Recovery của monitor phản ánh logic được cấu hình, còn sự cố business có thể cần kiểm tra bổ sung. Khi kết thúc xử lý, người trực cần biết đang đóng một notification, một Page hay một incident rộng hơn. Những đối tượng này không phải lúc nào cũng có cùng thời điểm kết thúc.

## 11. Ví dụ message cho một lab ALERT → OK

Ví dụ dưới đây chỉ dành cho monitor lab được thiết kế có chu kỳ ALERT → OK, không có warning và không routing NO DATA tới paging trong bài thử này. Chọn **một** đích paging đã được phép; đoạn minh họa dùng PagerDuty cùng Slack.

```text
{{#is_alert}}
[LAB] Checkout cần điều tra
Service: checkout
Environment: lab
Hành động đầu tiên: mở monitor, kiểm tra dashboard lab và
đối chiếu log/trace trong cùng khoảng thời gian.
Nhóm xử lý chính: checkout lab.
@slack-lab-checkout @pagerduty-lab-checkout
{{/is_alert}}

{{#is_alert_recovery}}
[LAB] Monitor checkout chuyển từ ALERT về OK
Kiểm tra trạng thái đối tượng paging và kết quả xử lý lab.
@slack-lab-checkout @pagerduty-lab-checkout
{{/is_alert_recovery}}
```

Các handle là giả định, cần thay bằng recipient thực đã cấu hình và được phép thử. `is_alert_recovery` mô tả ALERT → OK; monitor có các transition khác cần thiết kế nhánh tương ứng. Tham khảo [Notification Variables — Conditional variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables).

Nếu chọn Datadog On-Call thay PagerDuty, thay handle paging bằng handle đội lab tương ứng **ở cả hai nhánh**. Đây là thay lựa chọn paging cho ví dụ, không phải chỉ dẫn gửi đồng thời tới hai công cụ.

Trước khi dùng message với monitor nhiều group, thay các dòng context tĩnh bằng biến phù hợp được hỗ trợ và kiểm tra giá trị render cho từng group. Một biến không tồn tại trong group có thể làm message thiếu thông tin. Không tự ghép tên channel hoặc địa chỉ từ tag chưa kiểm soát rồi coi đó là định tuyến đáng tin cậy.

Runbook nên hướng dẫn xác minh triệu chứng và tìm bằng chứng trong metrics, logs, traces trước khi hành động. Một message cảnh báo không nên tự chỉ định thao tác nguy hiểm như xóa dữ liệu hoặc restart hàng loạt khi chưa có bước kiểm chứng nguyên nhân.

Khi đọc mẫu, kiểm tra xem handle có nằm trong nhánh sẽ render hay không. Một tên recipient nhìn thấy trong source template chưa chứng minh recipient xuất hiện trong recovery thực tế.

## 12. Kết hợp integration với monitor notification rules

Integration xác định cách tới một đích; monitor notification rule xác định notification nào được thêm recipient. Rule match theo notification tagset và hỗ trợ recipient có điều kiện. Xem [Monitor Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/).

Trong lab, có thể thiết kế scope như:

```text
service:checkout AND env:lab
```

Đây là ví dụ điều kiện chọn phạm vi, không phải toàn bộ cấu hình rule. Người học còn phải chọn recipient, điều kiện trạng thái và kiểm chứng rule thực sự áp dụng cho notification cần thử.

Một thiết kế giả định:

| Phạm vi/điều kiện | Đích dự kiến |
|---|---|
| Checkout lab cần theo dõi | Channel lab đã chọn |
| Checkout lab ALERT trong bài thử paging | Handle paging lab đã được xác nhận |
| Checkout lab recovery tương ứng | Đích cần xử lý vòng đời recovery |
| Notification ngoài lab | Không được đi vào đích paging lab của bài tập |

Kiểm tra Recipient Summary và các rule áp dụng, không chỉ đọc message. Tài liệu nêu rule ảnh hưởng monitor được tạo/cập nhật sau khi lưu rule; monitor cũ cần được xác minh hiệu lực. Dynamic routing hiện là Preview và có điều kiện cấu hình; không mặc định organization nào cũng đã bật.

Khi một người bỏ handle khỏi message nhưng notification vẫn tới channel, hãy kiểm tra nguồn recipient từ rule. Ngược lại, tên đội được gắn cho ownership chưa đủ để kết luận tất cả thông báo tự đi đúng đích.

Monitor notification rules và Page routing rules của On-Call là hai lớp khác nhau. On-Call routing được cấu hình theo đội, có thứ tự từ trên xuống và fallback; xem [On-Call — Routing Rules](https://docs.datadoghq.com/incident_response/on-call/routing_rules/). Không sao chép giả định về thứ tự hoặc cú pháp của lớp này sang lớp kia.

Một đường đi rõ ràng cần trả lời cả hai câu: “notification nào chọn đội này?” và “sau khi tới đội, Page được giao cho ai?”.

## 13. Gửi đủ context để điều tra mà vẫn kiểm soát dữ liệu

Một notification hữu ích giúp người trực xác định vấn đề và bước tiếp theo. Trong ví dụ checkout lab, phần đầu nên trả lời:

- Service và environment nào đang bị ảnh hưởng?
- Group hoặc đối tượng nào cần điều tra?
- Monitor chuyển trạng thái gì, tại thời điểm nào?
- Triệu chứng cần kiểm chứng là lỗi, độ trễ hay thiếu telemetry?
- Đội nào xử lý chính và mở tài nguyên điều tra nào trước?

Khi dùng liên kết vào dashboard, logs hoặc APM, giữ phạm vi và thời gian phù hợp với cảnh báo. Người nhận phải hiểu liệu đang nhìn service chung, một endpoint hay một host. Một đường dẫn mở đúng Datadog site nhưng sai environment vẫn có thể đưa điều tra lệch hướng.

Đừng đánh đồng quyền xem channel với quyền xem tài nguyên nguồn. Có hai nhóm dữ liệu cần cân nhắc riêng:

| Dạng nội dung | Điều cần kiểm tra |
|---|---|
| Link tới tài nguyên Datadog | Người xử lý có quyền mở đúng tài nguyên và phạm vi cần thiết không? |
| Dữ liệu đã chép vào message/card/email | Những người có quyền đọc đích có được xem chính dữ liệu đó không? |

Ví dụ, một log chứa request payload được chép vào email đã trở thành bản sao ở hệ thống thư. Việc giới hạn quyền xem log trong Datadog không tự thu hồi bản sao đó. Với nội dung nhạy cảm, dùng mô tả đã giảm dữ liệu và link tới nơi điều tra được phân quyền.

Tên tag cũng có thể mang thông tin không nên đưa ra kênh rộng. Giữ các định danh vận hành cần thiết, tránh dùng email khách hàng, token hoặc toàn bộ URL có query nhạy cảm làm ngữ cảnh thông báo. Đừng thêm dữ liệu chỉ vì template có thể render được nó.

Để message dễ dùng trên nhiều đích, đặt thông tin quan trọng ở các dòng đầu, dùng định dạng đơn giản và kiểm tra cách hiển thị ở từng kênh. Không dùng màu, ảnh snapshot hoặc bảng nhiều cột làm cách duy nhất truyền đạt mức độ ảnh hưởng.

## 14. Kiểm tra ba lớp: render, delivery và phản hồi

Một bài kiểm tra thông báo nên phân biệt ba kết quả, vì mỗi kết quả chứng minh một điều khác nhau.

### Lớp 1: nội dung và recipient được render

Đọc template, điều kiện trạng thái, scope/group và nguồn recipient từ rule. Với từng transition định thử, liệt kê người nhận mong đợi trước khi gửi. Kiểm tra cả đích cần xuất hiện lẫn đích phải vắng mặt.

Ví dụ, test của `env:lab` cần được thiết kế để không gọi paging production. Nếu có rule rộng áp dụng thêm recipient, cần làm rõ trước khi coi template là đã cô lập.

### Lớp 2: thông báo xuất hiện đúng đích

Datadog **Test Notifications → Run Test** gửi thật tới người và service được liệt kê. Test tạo event có tiêu đề `[TEST]`; chọn transition/group phù hợp cấu hình. Xem [Notifications — Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications).

Chỉ thực hiện gửi khi đích, thời điểm và người tham gia bài thử đã được thống nhất. Nếu đích là paging, test có thể gây tác động vận hành theo cấu hình của hệ thống nhận. Nhãn `[TEST]` không biến nó thành thao tác chỉ xem trước.

Tại đích, đối chiếu:

| Bằng chứng cần ghi | Ví dụ kết quả hợp lệ trong lab |
|---|---|
| Đích cụ thể | Tin nằm trong đúng hộp thư, workspace/channel hoặc tenant/team/channel |
| Context | Service, environment và group không bị rỗng hoặc nhầm |
| Trạng thái | Nội dung phản ánh đúng transition đang thử |
| Đối tượng paging | Tạo/đóng đúng đối tượng mong đợi của bài thử |
| Thời gian | Có mốc bắt đầu và mốc quan sát được, kèm múi giờ |

Đừng chỉ ghi “đã bấm Run Test”. Ghi kết quả nhìn thấy và phần chưa xác minh. Việc một tin tới Slack không chứng minh Teams hoặc PagerDuty cũng đã nhận, dù chúng được chọn trong cùng một cấu hình.

### Lớp 3: người phụ trách có thể nhận và xử lý

Với mục tiêu paging, xác minh người nhận đúng ca, có phương thức liên lạc dùng được, biết cách acknowledge và có đường escalation đã thống nhất. Với mục tiêu theo dõi qua chat/email, xác minh ai đọc và xử lý theo quy trình đã chọn.

Notification test không thay cho kiểm chứng query phát hiện một incident thật. Nó cũng không tự chứng minh mọi chuyển cấp hoặc thay ca đều hoạt động. Phạm vi bài thử cần nói rõ đang kiểm tra nội dung, đường chuyển tin hay đầy đủ quy trình tiếp nhận.

Nếu chưa được phép gửi tới đích thật, vẫn có thể hoàn thành bảng thiết kế và đọc cấu hình; ghi “chưa kiểm chứng delivery”, không ghi “đã tích hợp thành công”.

## 15. Điều tra lỗi theo đoạn đường bị đứt

Khi không thấy notification, bắt đầu từ bằng chứng đã có rồi thu hẹp đoạn chưa chắc chắn. Bảng sau mô tả hướng điều tra, không khẳng định một nguyên nhân duy nhất cho mọi lỗi.

| Triệu chứng | Đoạn cần kiểm tra trước | Câu hỏi giúp phân biệt |
|---|---|---|
| Không có ALERT đúng lúc | Tín hiệu và evaluation | Monitor có thực sự phát hiện điều kiện thuộc scope không? |
| Có ALERT nhưng không thấy recipient mong đợi | Template và rule | Handle có render trong transition/group đó không? |
| Email không tới hộp thư | Địa chỉ và đường phân phối | Địa chỉ/user có hợp lệ; thư có bị chặn hoặc phân loại không? |
| Slack không có tin | Handle, workspace và channel | Đúng workspace; app và channel có được cấu hình không? |
| Teams không có tin | Tenant/team/channel và kiểu tích hợp | Đang dùng App, Workflows hay connector cũ; connection có còn hoạt động không? |
| Paging tới sai đội | Ánh xạ handle và cấu hình phía paging | Service/Team nào thực sự nhận; lịch/routing nào có hiệu lực? |
| Page tồn tại nhưng người trực chưa nhận được | Phương thức liên lạc và escalation | Ai đang được nhắm tới; có bằng chứng gửi/nhận ở lớp đó không? |
| Recovery có tin chat nhưng Page vẫn mở | Vòng đời recovery | Handle paging có mặt trong recovery và đối tượng cần đóng có khớp không? |
| Một người nhận lặp nhiều lần | Nguồn thông báo và vòng đời | Có nhiều monitor, nhiều đường integration, renotify hoặc escalation không? |
| Người nhận mở link bị từ chối | Quyền tài nguyên điều tra | Họ có quyền cần thiết và đang ở đúng organization/site không? |

Không thay threshold chỉ để làm một notification xuất hiện nếu đoạn lỗi nằm ở integration. Tương tự, việc gõ thêm handle nhiều lần không giải quyết credential mất hiệu lực.

Khi cần nhờ nhóm khác kiểm tra, cung cấp tên monitor/group, transition, thời gian, tên handle và đích mong đợi. Không gửi credential để chứng minh rằng mình đã cấu hình. Nếu bằng chứng có nội dung nhạy cảm, dùng bản đã giảm dữ liệu hoặc tham chiếu được cấp quyền.

Thông báo tới chậm cần có hai mốc rõ ràng: mốc monitor tạo điều kiện/notification liên quan và mốc quan sát tại đích. Mốc người dùng mở ứng dụng có thể muộn hơn lúc tin đã tới; không dùng hai mốc khác nghĩa để kết luận integration chậm bao nhiêu.

## 16. Kiểm soát trùng lặp và chuyển đổi kênh

Một cảnh báo gửi vào hai đích có thể có chủ đích: paging để giao việc, chat để cộng tác. Vấn đề xuất hiện khi đường đi không rõ khiến cùng người bị gọi nhiều lần hoặc recovery chỉ đóng được một phần.

Ví dụ tự dựng, monitor lab gửi trực tiếp tới `@pagerduty-lab-checkout`, đồng thời một đường khác cũng chuyển cùng tình huống tới hệ thống paging. Trước khi gọi đây là dự phòng, cần biết:

1. Hai đường tạo cùng đối tượng hay hai đối tượng riêng?
2. Nếu chỉ một đường nhận recovery thì đối tượng còn lại được xử lý thế nào?
3. Người trực acknowledge ở đâu, và đội còn lại nhìn thấy việc nhận trách nhiệm bằng cách nào?
4. Đường nào phải tiếp tục hoạt động khi một integration lỗi?
5. Ai xác nhận việc chuyển đổi đã xong và ai quản lý cấu hình cũ?

Không giả định có một cơ chế fallback tự động giữa email, Slack, Teams và paging chỉ vì cả bốn đã được kết nối. Nếu cần fallback, thiết kế và kiểm chứng cơ chế cụ thể cùng chủ sở hữu của nó.

Khi chuyển từ channel hoặc công cụ paging cũ sang mới, dùng một kế hoạch có thể đối chiếu:

| Giai đoạn | Bằng chứng cần có |
|---|---|
| Trước chuyển đổi | Đích cũ, recipient sources, đối tượng đang mở và cấu hình cần khôi phục |
| Chuẩn bị đích mới | Chủ sở hữu, quyền xem, lịch/escalation nếu có và handle đúng |
| Kiểm tra được phép | Trigger/recovery và tác động tới người tham gia lab |
| Chuyển routing | Phạm vi nhỏ đã xác định; biết cấu hình nào vừa đổi |
| Kết thúc | Không còn recipient cũ ngoài ý muốn; có người nhận trách nhiệm duy trì |

Giữ đặc biệt cẩn thận với monitor đang ALERT khi chuyển routing. Một trigger có thể đã tới hệ thống cũ trong khi recovery tương lai chỉ còn tới đích mới. Cần thống nhất cách xử lý đối tượng đang mở, không giả định đổi handle sẽ tự chuyển lịch sử và trạng thái giữa hai công cụ.

Số lượng notification còn chịu ảnh hưởng từ group, transition, renotify và escalation. Có thể dùng bảng liệt kê nhóm đích để ước lượng tải cho người trực; đây không phải công thức tính phí Datadog hoặc phí của nhà cung cấp paging. Nếu cần ước lượng chi phí, dựa vào usage và hợp đồng cụ thể của các sản phẩm đang dùng.

## 17. Bài thực hành: nối một monitor lab với chat và paging

Mục tiêu là giải thích được một đường thông báo hoàn chỉnh. Không bắt buộc một organization phải cài cả Slack lẫn Teams hoặc đồng thời có nhiều công cụ trực vận hành.

### Bước 1: chọn hai vai trò

Chọn một đích cộng tác: Slack **hoặc** Microsoft Teams theo môi trường hiện có. Chọn một đích paging nếu bài thực hành có quyền sử dụng: Datadog On-Call **hoặc** PagerDuty. Email có thể dùng để học cách nhận notification theo hộp thư nhóm.

Nếu chỉ được thiết kế mà chưa có quyền kết nối, giữ trạng thái bài tập là thiết kế và xác minh cấu hình đọc được. Không tạo integration bằng tài khoản cá nhân chỉ để hoàn thành một ô kiểm tra.

### Bước 2: viết ánh xạ và mục tiêu

Dùng các giá trị tự dựng sau để mô tả, rồi thay bằng tài nguyên lab thực khi được phép:

```text
Service: checkout
Environment: lab
Triệu chứng: monitor lỗi/độ trễ cần người lab điều tra
Đích chat: một channel lab đã chọn
Đích paging: một đội hoặc service paging lab
Người xử lý chính: đội checkout lab
Đích cần nhận recovery: chat và paging đã chọn
Không thuộc phạm vi: recipient production
```

Ghi chính xác tên đích và người sở hữu. Đừng bỏ qua tenant/workspace chỉ vì chỉ có một channel tên `lab-checkout` trong màn hình hiện tại.

### Bước 3: lập ma trận trước khi thử

| Trường hợp | Đầu ra mong đợi trong bài tập |
|---|---|
| ALERT của checkout lab | Tới chat lab và paging lab đã chọn |
| Recovery tương ứng | Tới các đích cần khép vòng đời; kiểm tra đối tượng paging |
| Một service ngoài phạm vi | Không đi vào routing dành riêng cho checkout lab |
| Cùng service nhưng environment ngoài lab | Không gọi đích paging lab bằng rule của bài tập |
| Người trực chưa acknowledge | Có hành vi chuyển cấp đúng với thiết kế được phép kiểm tra |
| App/workflow/handle thay đổi | Bài kiểm tra nhận ra cấu hình cần xác minh lại |

Những hàng ngoài scope nên được kiểm tra bằng đọc cấu hình hoặc dữ liệu giả phù hợp; không cần tạo cảnh báo production. Chỉ thực hiện hành động gửi, paging hoặc chuyển cấp trong phạm vi thực hành đã được giao.

### Bước 4: ghi nhận kết quả theo từng lớp

Tách bảng thiết kế, kết quả render và bằng chứng nhận tại đích. Nếu chỉ xác minh chat, ghi paging chưa kiểm chứng. Nếu Page đã tạo nhưng chưa kiểm tra người trực nhận được, không ghi toàn bộ quy trình đã đạt.

Khi có lỗi, đánh dấu đoạn đường cần điều tra theo phần trước và sửa nguyên nhân đã có bằng chứng. Sau một thay đổi, kiểm tra lại phần chịu tác động, gồm recovery nếu recipient hoặc template vừa đổi.

Đầu ra tốt của bài tập là người học có thể chỉ ra monitor/group nào, transition nào, recipient từ nguồn nào, integration tới tài nguyên nào và ai nhận trách nhiệm. Việc liệt kê bốn logo integration chưa chứng minh được điều đó.

## 18. Hồ sơ bàn giao và duy trì tích hợp

Đường notification cần được duy trì sau ngày cấu hình. Những thay đổi như đổi tên channel, tái cấu trúc đội, thay người sở hữu workflow, đổi lịch hoặc xoay credential có thể làm ánh xạ cũ không còn đúng.

Có thể dùng mẫu bàn giao ngắn sau:

```text
Mục tiêu và phạm vi monitor/group:
Datadog organization/site và environment:
Nguồn recipient: template, notification rule hoặc cấu hình khác:
Email: địa chỉ/nhóm thư và người sở hữu:
Chat: workspace hoặc tenant/team/channel; tên handle:
Kiểu tích hợp Teams nếu có: Datadog App hoặc Workflows:
Paging: công cụ, service/Team, lịch và escalation chịu trách nhiệm:
Các transition được routing và các đích nhận recovery:
Người xử lý chính; nơi ghi nhận acknowledge:
Tài nguyên điều tra và quyền truy cập cần có:
Mốc kiểm tra, phạm vi được thử và bằng chứng tối thiểu:
Phần chưa kiểm chứng hoặc giới hạn còn lại:
Chủ sở hữu cấu hình; điều kiện cần kiểm tra lại:
Cách xử lý đối tượng đang mở khi chuyển routing:
```

Hồ sơ không cần chứa token, integration key hoặc URL webhook. Nó cần đủ để người có thẩm quyền tìm cấu hình và biết ai chịu trách nhiệm khi đường thông báo thay đổi.

Tích hợp hoàn chỉnh nối được ba điều: monitor phát hiện đúng phạm vi, notification tới đúng đích và người phù hợp nhận được công việc. Kiểm tra riêng trigger, recovery và quá trình tiếp nhận giúp email, Slack, Microsoft Teams và công cụ trực vận hành trở thành một phần hữu ích của việc vận hành dựa trên metrics, logs và traces.
