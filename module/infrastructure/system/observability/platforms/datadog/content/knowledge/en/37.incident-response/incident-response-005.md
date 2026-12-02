# Datadog On-Call và quy trình nhận, chuyển, leo thang cảnh báo

Một cảnh báo chỉ có giá trị vận hành khi tới được người có thể tiếp nhận và hành động. Đường đi từ monitor tới người trực phải trả lời được: ai được gọi trước, khi nào gọi người tiếp theo, người nhận đã thực sự nhận trách nhiệm chưa và việc bàn giao có bỏ rơi vấn đề hay không.

Bài học thuộc chương **Ứng phó sự cố**, hướng dẫn dùng Datadog On-Call để tổ chức quá trình đó và kết nối với việc điều tra bằng metrics, logs, APM traces và dashboard. Tên đội, người trực, lịch và thời gian dưới đây đều tự dựng cho lab. Nội dung minh họa không gửi Page, thử số điện thoại, thay lịch trực hay chạy API trên tài khoản thật.

## 1. Phân biệt monitor, Page và incident

| Thành phần | Vai trò | Câu hỏi chính |
|---|---|---|
| Monitor | Đánh giá tín hiệu theo điều kiện đã cấu hình | Có điều gì cần chú ý? |
| On-Call Page | Yêu cầu người ứng phó tiếp nhận | Ai đang chịu trách nhiệm phản hồi? |
| Incident | Tập hợp bối cảnh và phối hợp ứng phó sự cố | Tác động là gì, các đội đang làm gì? |
| Schedule | Xác định ca trực theo thời gian | Ai thuộc ca đang có hiệu lực? |
| Escalation policy | Quy định các tầng gọi hỗ trợ | Không có phản hồi thì tiếp tục tới đâu? |
| Routing rule | Chọn cách xử lý đầu vào của đội | Sự kiện này đi theo đường nào? |

Datadog On-Call kết nối Teams, routing rules, escalation policies và schedules để đưa Page tới người ứng phó. Team là điểm tổ chức của luồng này; một nhãn owner trong metadata không tự thay cho cấu hình On-Call. [Tài liệu On-Call](https://docs.datadoghq.com/incident_response/on-call/)

Một incident có thể cần nhiều Page để mời các đội tham gia. Một Page cũng có thể được xử lý mà không cần mở incident nếu vấn đề nhỏ và quy trình tổ chức cho phép.

Không dùng số lượng Page làm số lượng sự cố một cách máy móc. Một vấn đề có thể phát nhiều tín hiệu; ngược lại, nhiều vấn đề độc lập có thể xuất hiện trong cùng ca trực.

```mermaid
flowchart LR
    A["Monitor hoặc nguồn phát"] --> B["On-Call Team"]
    B --> C["Routing rule"]
    C --> D["Escalation policy"]
    D --> E["Schedule / user / team"]
    E --> F["Notification preferences"]
    F --> G["Người nhận Page"]
    G --> H["Nhận xử lý hoặc chuyển / leo thang"]
```

Sơ đồ thể hiện luồng điển hình qua escalation policy, không khẳng định mọi target routing đều phải đi qua từng khối.

## 2. Chuẩn bị Team trước khi dựa vào paging

On-Call Team mở rộng Datadog Team và cần được onboard để có cấu hình tiếp nhận. Quy trình onboarding cho phép dùng đội có sẵn hoặc tạo đội, thiết lập escalation policy và lịch trực. [Tài liệu Onboard a Team](https://docs.datadoghq.com/incident_response/on-call/teams/)

Một thiết kế lab có thể bắt đầu bằng:

```text
Team: checkout-lab
Phạm vi trách nhiệm: luồng tạo và xác nhận đơn hàng trong bài tập
Primary: người kiểm tra đầu tiên
Secondary: người hỗ trợ khi primary không phản hồi hoặc cần chuyên môn
Đầu mối phối hợp: điều phối incident khi tác động cần nhiều đội
```

Các tên Primary, Secondary và đầu mối phối hợp trong ví dụ là vai trò vận hành của nhóm. Cần liên kết chúng với resource thực tế; việc viết tên vào mô tả chưa tạo lịch hoặc tuyến thông báo.

Trước khi coi đội đã sẵn sàng, kiểm tra bốn lớp:

1. **Con người:** có người nhận trách nhiệm trong ca và người thay thế.
2. **Thời gian:** lịch đang có hiệu lực, đúng múi giờ và không có khoảng trống ngoài chủ đích.
3. **Đường đi:** nguồn phát có thể tới đúng Team, rule và policy.
4. **Khả năng nhận:** người trực có phương thức liên hệ và notification preferences phù hợp.

Kiểm tra được một lớp không chứng minh ba lớp còn lại hoạt động. Một schedule hiển thị tên đúng vẫn có thể đi cùng số liên hệ cũ; một thông báo gửi thành công vẫn có thể tới đội không có quyền điều tra hệ thống đó.

Ghi phạm vi trách nhiệm đủ rõ để giảm chuyển nhầm: đội checkout xử lý lỗi ở luồng đặt hàng nào, điều kiện nào cần đội nền tảng hoặc thanh toán tham gia, ai quyết định huy động thêm.

## 3. Schedule xác định người trực theo thời gian thực

Datadog schedules có các layer, múi giờ, thời điểm bắt đầu, handoff, điều kiện thời gian và override. Cần xem **Final Schedule** để biết kết quả hợp nhất; layer thấp hơn có độ ưu tiên cao hơn layer phía trên. Override dùng cho thay đổi tạm thời như đổi ca hoặc nghỉ phép. [Tài liệu Schedules](https://docs.datadoghq.com/incident_response/on-call/schedules/)

Ví dụ tự dựng:

| Khoảng thời gian lab | Người dự kiến | Điều cần xác minh |
|---|---|---|
| 09:00–13:00 +07:00 | An | Layer đã có hiệu lực chưa? |
| 13:00–17:00 +07:00 | Bình | Handoff có đúng 13:00 không? |
| 14:00–15:00 +07:00 | Chi thay Bình | Override đã được áp dụng vào Final Schedule chưa? |

Các mốc trên là dữ liệu huấn luyện, không phải lịch đã tạo. Khi đánh giá một Page lúc 14:30, đừng chỉ nhìn tên Bình trong rotation gốc rồi kết luận sai người được gọi.

Khi nhiều nhóm làm việc ở các múi giờ khác nhau, ghi ngày, giờ và timezone trong bàn giao. `2026-11-29T14:30:00+07:00` tương ứng `2026-11-29T07:30:00Z`. “Chiều nay” không đủ rõ cho người trực ở nơi khác.

Lịch có timezone áp dụng giờ mùa hè cần được xem ở cả thời điểm chuyển mùa. Không suy ra một ca bắt đầu theo giờ địa phương sẽ luôn giữ nguyên giờ UTC quanh năm.

Đổi lịch cho các Page sắp tới và chuyển trách nhiệm một Page đang mở là hai việc cần kiểm tra riêng. Không giả định việc handoff ca tự hoàn tất bàn giao mọi vấn đề đang điều tra.

## 4. Routing đưa đúng đầu vào vào đúng đường ứng phó

Routing rules của Datadog được cấu hình theo Team, xét từ trên xuống và cần rule fallback cuối. Cú pháp phân biệt hoa thường; thuộc tính có thể gồm `tags`, `groups`, `priority`, `alert_status`. [Tài liệu Routing Rules](https://docs.datadoghq.com/incident_response/on-call/routing_rules/)

Ví dụ các biểu thức được tài liệu hỗ trợ:

```text
tags.env:prod
priority:(1 OR 2)
groups.service:checkout-lab
alert_status:(error OR warn)
```

Các dòng là ví dụ điều kiện riêng, không phải một file cấu hình hoàn chỉnh. Dữ liệu đầu vào thực tế phải có đúng thuộc tính và giá trị. Không lấy một tag thấy trong Logs Explorer rồi mặc định alert gửi vào On-Call cũng chứa tag đó.

Thiết kế logic lab:

| Trường hợp đầu vào | Hướng xử lý dự kiến |
|---|---|
| Production, chức năng trọng yếu, cần xử lý ngay | Policy ứng phó liên tục |
| Suy giảm nhẹ được nhóm cho phép xử lý trong giờ hỗ trợ | Đường xử lý ít khẩn hơn theo chính sách |
| Metadata thiếu hoặc không khớp điều kiện cụ thể | Fallback có người chịu trách nhiệm xem xét |

Đây là ý định thiết kế, không phải cấu hình Datadog đã áp dụng. Trước khi dùng, chuyển ý định thành các điều kiện và target được site hỗ trợ, sau đó xác minh bằng dữ liệu lab đã biết.

Một fallback hữu ích giúp phát hiện cảnh báo chưa phân loại. Nó không phải nơi để đẩy các vấn đề không ai muốn nhận. Cần có người xem lại vì sao đầu vào rơi vào fallback và chỉnh metadata hoặc thiết kế tuyến khi phù hợp.

## 5. Urgency và support hours ảnh hưởng cách gọi

Urgency của Page khác severity của incident và priority của monitor. Một giá trị có thể được dùng làm đầu vào để quyết định giá trị khác, nhưng cần có cấu hình rõ.

Routing có thể đặt urgency HIGH, LOW hoặc DYNAMIC. Với DYNAMIC từ monitor, trạng thái warn tương ứng low và error tương ứng high. [Tài liệu urgency trong routing](https://docs.datadoghq.com/incident_response/on-call/routing_rules/#routing-rule-examples)

Không tự hiểu mọi cảnh báo production đều high hoặc mọi cảnh báo cảnh báo sớm đều có thể để tới sáng. Quyết định phụ thuộc tác động và thời gian cần phản ứng.

Support hours có hai cách xử lý ngoài giờ: bật giữ thông báo thì Page được tạo nhưng hoãn escalation notifications tới cửa sổ tiếp theo; nếu không bật giữ, rule bị bỏ qua để xét rule tiếp. [Tài liệu Support hours](https://docs.datadoghq.com/incident_response/on-call/routing_rules/#support-hours)

Vì vậy, việc không nhận cuộc gọi ngoài giờ có thể là hành vi đã cấu hình, chưa chắc lỗi gửi. Cũng không được mặc định mọi cảnh báo ngoài giờ sẽ được xếp hàng; phải xem lựa chọn cụ thể.

Bài tập nên có hai trường hợp riêng: một đầu vào được phép chờ và một đầu vào bắt buộc phản ứng ngay. Kiểm tra đường đi của từng trường hợp cả trong giờ, ngoài giờ và sát ranh giới chuyển cửa sổ.

## 6. Notification preferences quyết định người trực nhận bằng cách nào

Trong My On-Call Profile, người dùng cấu hình contact methods và notification preferences theo urgency. Datadog hỗ trợ push qua ứng dụng di động, email, SMS và cuộc gọi; khả năng dùng số điện thoại phụ thuộc quốc gia được hỗ trợ. [Tài liệu Notification Preferences](https://docs.datadoghq.com/incident_response/on-call/notification_preferences/)

Phân biệt:

| Lớp | Nội dung |
|---|---|
| Contact method | Địa chỉ email, số điện thoại hoặc thiết bị có thể dùng |
| Notification preference | Thứ tự và thời gian dùng phương thức đó khi được page |
| Escalation policy | Khi nào chuyển việc gọi sang tầng ứng phó khác |
| Routing urgency | Chọn nhóm preference phù hợp với Page |

Có một contact method chưa chứng minh preference đang dùng nó. Có preference cũng chưa chứng minh thiết bị thực sự có thể hiển thị hoặc phát âm thanh lúc người trực cần nhận.

Thiết kế lab tự dựng có thể ghi “push trước, rồi phương thức liên hệ thứ hai nếu chưa tiếp nhận”. Đây là ý tưởng cần cân nhắc với điều kiện sử dụng thực tế, không phải mặc định Datadog.

Tài liệu có chức năng thử contact method và fallback email cho trường hợp high urgency chưa có preferences. Fallback không thay cho việc chuẩn bị và kiểm chứng đường nhận của ca trực. [Tài liệu contact methods và high urgency](https://docs.datadoghq.com/incident_response/on-call/notification_preferences/)

Một lần thử SMS hoặc cuộc gọi có thể liên hệ người thật. Trong bài đọc, chỉ ghi kế hoạch và kết quả mẫu; nếu tổ chức thực hành thực tế, thống nhất người nhận, thời gian và phương thức trước khi gửi.
## 7. Nhận Page và acknowledge có trách nhiệm

Page có các trạng thái Triggered, Acknowledged và Resolved. Acknowledge thể hiện nhận xử lý và dừng escalation thông thường. [Tài liệu vòng đời Page](https://docs.datadoghq.com/incident_response/on-call/pages/)

Một người đọc được email hoặc tin nhắn chưa đồng nghĩa hệ thống đã ghi nhận acknowledge. Cần xác minh thao tác trên đúng Page và đọc lại trạng thái, người nhận cùng timeline.

Quy trình tiếp nhận đề xuất:

1. Mở đúng Page từ đường dẫn hoặc khu vực On-Call > Pages.
2. Xác định nguồn, thời điểm, environment, service và phạm vi ban đầu.
3. Nếu có khả năng tiếp nhận, acknowledge bằng thao tác được giao diện cung cấp.
4. Đọc lại kết quả và bắt đầu kiểm tra bằng chứng.
5. Ghi điều đang làm, điều chưa biết và mốc cập nhật tiếp theo.

Đây là quy trình làm việc của bài học; tên và bố trí thao tác có thể thay đổi theo giao diện. Trọng tâm là trách nhiệm được xác nhận, không phải tốc độ bấm một nút.

Ví dụ ghi nhận lab:

```text
09:02 +07:00 — An tiếp nhận PAGE-LAB-01.
Nguồn: monitor checkout timeout, env:prod, region:lab-a.
Đang kiểm tra tỷ lệ lỗi, traces và thay đổi phiên bản gần thời điểm phát hiện.
Chưa xác định ảnh hưởng giao dịch; cập nhật tiếp lúc 09:07 hoặc khi phạm vi tăng.
```

Acknowledge không chứng minh service đã phục hồi, root cause đã được tìm ra hoặc incident đã được điều phối. Người nhận cần có khả năng làm việc tiếp hoặc tổ chức hỗ trợ.

Nếu đang không thể xử lý, đừng acknowledge chỉ để làm im chuông rồi bỏ đó. Chọn cách chuyển trách nhiệm hoặc gọi hỗ trợ theo quy trình, đồng thời giữ rõ ai đang tiếp tục theo dõi.

## 8. Reassign là bàn giao đúng đích

Trong Datadog, Reassign áp dụng với Page Triggered hoặc Acknowledged, giữ lịch sử và thông báo ngay cho user hoặc Team mới. [Tài liệu Reassign a Page](https://docs.datadoghq.com/incident_response/on-call/pages/#reassign-a-page)

Việc chuyển bản ghi và việc người mới hiểu tình huống là hai phần của bàn giao. Không nên coi một thao tác thành công là đủ để người cũ rời cuộc điều tra mà không kiểm tra tiếp nhận.

Nội dung bàn giao tối thiểu:

```text
Page: PAGE-LAB-01
Chuyển từ: checkout-lab
Chuyển tới: payment-lab
Lý do: bằng chứng mới chỉ ra cần kiểm tra đường gọi xác nhận thanh toán.

Đã xác nhận:
Checkout timeout trong một tập request production tại region lab-a.

Đã kiểm tra:
Không thấy cùng triệu chứng ở tập staging; đã mở trace lỗi và thành công
theo cùng cửa sổ thời gian.

Chưa kết luận:
Payment là root cause; chưa đối chiếu trạng thái giao dịch.

Cần người nhận:
Kiểm tra đường gọi thanh toán và xác nhận tiếp nhận trách nhiệm.
Người theo dõi trong lúc chuyển:
An, tới khi đầu mối mới xác nhận theo quy trình lab.
```

Ví dụ là mẫu trao đổi nội bộ, không phải nội dung đã gửi. Không chuyển chỉ vì thấy dependency có tên một đội khác; cần giải thích vì sao đội đó có thông tin hoặc quyền cần thiết.

Nếu vấn đề cần cả hai đội cùng điều tra, có thể cần huy động thêm qua incident thay vì chuyển qua lại một Page. Quyết định phải giữ được trách nhiệm và tránh tạo vòng lặp “đội này nói thuộc đội kia”.

Đừng resolve Page rồi tạo một Page mới chỉ để đổi người nhận nếu việc đó làm mất liên hệ diễn biến. Dùng khả năng chuyển phù hợp và giữ lại bằng chứng cùng lý do.

## 9. Leo thang tự động và yêu cầu hỗ trợ chủ động

Escalation policy có các bước, target và thời gian chờ acknowledge; target có thể là user, team hoặc người đang trực trong schedule. Có thể cấu hình lặp các bước khi chưa ai nhận. [Tài liệu Escalation Policies](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/)

Ví dụ chính sách lab, không phải mặc định Datadog:

| Bước | Đối tượng dự kiến | Thời gian chờ lab |
|---|---|---|
| 1 | Schedule primary | 5 phút để tiếp nhận |
| 2 | Schedule secondary | 5 phút để tiếp nhận |
| 3 | Đầu mối ứng phó đã chỉ định | Theo chính sách lab |
| Cuối chuỗi | Có lặp hay kết thúc | Phải ghi rõ khi thiết kế |

Các khoảng chờ mô tả thời gian tìm người tiếp nhận, không phải cam kết service được sửa xong trong cùng khoảng đó.

Người đã nhận có thể cần hỗ trợ trước khi bộ đếm kết thúc: thiếu quyền, tác động mở rộng, chuyên môn khác hoặc quá nhiều công việc đồng thời. Khi giao diện có Escalate, kiểm tra hành động, policy và target liên quan trước khi thực hiện; sau đó xem timeline để biết hệ thống đã gọi tới đâu.

Datadog cũng cung cấp thao tác API riêng cho escalation. Điều này phân biệt yêu cầu leo thang với yêu cầu reroute; không dùng tên hai thao tác thay thế cho nhau trong tích hợp. [Tài liệu API Escalate On-Call Page](https://docs.datadoghq.com/api/latest/on-call-paging/escalate-on-call-page/)

Leo thang paging không tự làm severity của incident tăng. Severity cần được đánh giá bằng tác động và chính sách incident; nhu cầu gọi thêm người có thể xuất hiện ngay cả khi severity không đổi.

Một thông tin yêu cầu hỗ trợ hữu ích nêu điều cần giúp, bằng chứng và mức khẩn cấp. “Cần người có quyền đọc cấu hình pool kết nối để xác minh giả thuyết” cụ thể hơn “nhờ ai đó xem giúp”.

## 10. Snooze là tạm hoãn, không phải tiếp nhận

Snooze dành cho responder đang được thông báo; Page vẫn Triggered, escalation tạm dừng rồi báo lại tầng hiện tại khi hết hạn. [Tài liệu Snooze a Page](https://docs.datadoghq.com/incident_response/on-call/pages/#snooze-a-page)

Snooze có thể phù hợp với một sự chờ ngắn đã biết và được quy trình cho phép. Cần có lý do, thời điểm kết thúc và người theo dõi; không dùng nó để né một vấn đề đang ảnh hưởng khách hàng mà chưa có ai chịu trách nhiệm.

Bảng chọn hành động theo mục đích:

| Mục đích | Hành động cần cân nhắc |
|---|---|
| Tôi bắt đầu chịu trách nhiệm điều tra | Acknowledge |
| Đầu mối nhận ban đầu không phù hợp | Reassign, có nội dung bàn giao |
| Cần tầng hỗ trợ tiếp theo hoặc thêm nguồn lực | Escalate hoặc huy động theo quy trình incident |
| Tạm chờ ngắn, chưa nhận ownership, có thời điểm xem lại | Snooze nếu đủ điều kiện |
| Vấn đề được xử lý và đủ bằng chứng kết thúc | Resolve theo quy trình |

Đây là bảng hỗ trợ quyết định của bài học. Quyền, trạng thái Page và cấu hình thực tế vẫn quyết định hành động nào khả dụng.

Snooze một Page, downtime một monitor và giới hạn support hours giải quyết những vấn đề khác nhau. Không dùng từ “mute” chung cho cả ba rồi mặc định tác động giống nhau tới lịch, trạng thái hoặc nguồn đánh giá.

## 11. Phân biệt các bộ đếm thời gian

Một luồng paging có thể có nhiều đồng hồ độc lập:

| Đồng hồ | Mục đích | Cần đọc ở đâu trong thiết kế |
|---|---|---|
| Chu kỳ đánh giá monitor | Khi nào tín hiệu được phát hiện | Cấu hình monitor |
| Renotification monitor | Khi nào nguồn nhắc lại | Cấu hình monitor |
| Khoảng chờ của escalation step | Khi nào thử tầng tiếp theo nếu chưa nhận | Escalation policy |
| Notification preferences | Khi nào dùng phương thức tiếp theo cho người đang được gọi | Profile người nhận |
| Acknowledgment timeout | Khi nào Page đã nhận nhưng chưa resolve bị kích hoạt lại | Routing có target policy |
| Snooze | Khoảng tạm dừng được yêu cầu cho Page | Hành động và timeline Page |
| Support hours | Cửa sổ cho phép thông báo theo rule | Routing rule |

Datadog cho phép cấu hình acknowledgment timeout: Page đã acknowledge nhưng chưa resolve trong thời gian đặt sẽ trở lại Triggered và thông báo lại người trực đang hoạt động. [Tài liệu Acknowledgment timeout](https://docs.datadoghq.com/incident_response/on-call/routing_rules/#acknowledgment-timeout)

Tên này dễ bị nhầm với thời gian chờ acknowledge ở từng escalation step. Một cái xử lý việc chưa có người nhận; cái kia xử lý Page đã được nhận nhưng còn mở quá thời gian cấu hình.

Ví dụ tự dựng:

```text
09:00 — Page bắt đầu.
09:02 — Người trực nhận và bắt đầu điều tra.
09:07 — Người trực cập nhật bằng chứng, vấn đề vẫn tồn tại.
```

Nếu policy lab có bước chờ 5 phút, không được suy ra rằng 09:05 luôn phải gọi secondary dù đã có người nhận lúc 09:02. Ngược lại, đừng suy ra Page sẽ im vô thời hạn sau 09:02: nguồn nhắc lại hoặc acknowledgment timeout có thể tạo diễn biến mới.

Khi giải thích một thông báo, dùng timeline và cấu hình đang có thay vì cộng các con số từ những bộ đếm khác nhau thành một công thức duy nhất. Thời gian chờ cố ý ngoài support hours cũng cần tách khỏi độ trễ gửi không mong muốn.

## 12. Round Robin, khoảng trống lịch và cuối chuỗi

Notify All gọi đồng thời các target của bước. Round Robin phân phối Page luân phiên giữa target; không nhận đúng hạn thì đi sang bước policy tiếp theo, không mặc định sang người kế tiếp trong rotation đó. Schedule không có ai trực có thể bị bỏ qua. Policy còn có tùy chọn tự resolve sau khi hết các bước và lượt lặp. [Tài liệu các kiểu thông báo và hành vi escalation](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/)

Các lựa chọn này cần được ghi rõ trong contract vận hành:

- Một bước gọi nhiều người có tạo quá nhiều gián đoạn không?
- Khi một schedule trống, đầu mối tiếp theo có thực sự tồn tại không?
- Nếu hết mọi bước mà chưa ai nhận, nhóm phát hiện bằng cách nào?
- Nếu tự resolve cuối chuỗi, người xem có phân biệt đó với khôi phục dịch vụ không?

Một Page đã đóng vì hết chuỗi không phải bằng chứng vấn đề kỹ thuật đã biến mất. Quy trình cần giữ được lý do đóng và phát hiện các trường hợp không ai tiếp nhận.

Round Robin giúp phân phối tải, nhưng không thay cho backup khi một target không thể nhận. Nếu thiết kế mong muốn người kế tiếp được gọi khi người đầu không phản hồi, phải kiểm tra policy thực tế đáp ứng điều đó; không chỉ nhìn có chữ Round Robin rồi kết luận.

Khoảng trống lịch cũng không được che bằng số lượng thành viên Team. Có nhiều người trong đội chưa chứng minh ở thời điểm Page phát có ai thuộc schedule đang được dùng.

## 13. Recovery và renotification phải khớp luồng

Monitor recovery tự resolve Page khi thông báo recovery có mention On-Call Team. Chỉ đặt mention trong nhánh `is_alert` không đủ. [Tài liệu Resolving Pages automatically](https://docs.datadoghq.com/incident_response/on-call/pages/#resolving-pages-automatically)

Ví dụ template minh họa:

```text
{{#is_alert}}
Checkout timeout tăng; mở bằng chứng theo environment và region.
{{/is_alert}}

{{#is_recovery}}
Tín hiệu monitor đã recovery; kiểm tra chức năng trước khi kết luận tác động hết.
{{/is_recovery}}

@oncall-checkout-lab
```

Đây là minh họa cho vị trí mention xuất hiện trong cả hai loại thông báo, không phải template hoàn chỉnh cho mọi trạng thái monitor. Team handle là dữ liệu lab; gắn vào một monitor thật có thể gọi người thật.

Renotification của monitor có thể retrigger một Page đã acknowledge và tiếp tục policy từ bước đã dừng. [Tài liệu Monitor renotification](https://docs.datadoghq.com/incident_response/on-call/pages/#monitor-renotification)

Vì vậy, khi có người nói “tôi đã nhận rồi nhưng vẫn bị gọi”, kiểm tra nguồn nhắc lại và acknowledgment timeout trước khi cho rằng hệ thống bỏ qua thao tác acknowledge. Đồng thời xác minh có phải cùng Page hay một Page khác.

Recovery của một monitor chỉ phản ánh điều kiện được monitor đó đo. Nếu còn giao dịch chưa đối chiếu hoặc luồng người dùng chưa phục hồi, tiếp tục theo dõi công việc liên quan qua incident hay hồ sơ ứng phó; không lấy trạng thái Page làm bằng chứng đầy đủ về tác động khách hàng.
## 14. Kết nối Page với quy trình incident

Khi cần phối hợp nhiều đội, theo dõi tác động hoặc truyền thông có tổ chức, Page là đầu vào để mở rộng ứng phó. Không để toàn bộ cuộc điều tra chỉ nằm trong thông báo trên điện thoại của một người.

Datadog Incident Management tích hợp On-Call để huy động người ứng phó và liên kết hoạt động paging với incident. Trong incident, phần Pages hỗ trợ gọi team hoặc user và có thể gắn vai trò cho người acknowledge. [Tài liệu Trigger a Page from an incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/notification/#trigger-a-page-from-an-incident)

Thiết kế phối hợp lab:

| Trách nhiệm | Người hoặc nhóm trong tình huống |
|---|---|
| Theo dõi Page và tiếp nhận ban đầu | Người trực checkout |
| Xác nhận tác động tới chức năng | Đầu mối ứng dụng và nguồn nghiệp vụ |
| Điều phối nhiều đội | Incident Commander được chỉ định |
| Kiểm tra hạ tầng hoặc dependency | Đội có chuyên môn, quyền và bằng chứng phù hợp |
| Cập nhật tình hình | Người được giao theo quy trình incident |

Người acknowledge đầu tiên không tự trở thành chuyên gia của mọi dependency hoặc người được phép thao tác production. Phân công cần phù hợp với năng lực và quyền hiện có.

Nếu gọi thêm một đội từ incident, cung cấp câu hỏi cụ thể, phạm vi và liên kết bằng chứng. Không gửi cùng một Page tới nhiều đội chỉ để “chắc có người xem” mà không rõ ai điều phối.

Khi một Page resolve, kiểm tra riêng trạng thái và công việc còn lại của incident. Một đơn vị paging kết thúc chưa chứng minh toàn bộ quá trình ứng phó, hậu kiểm hay remediation đã hoàn tất.

## 15. Bàn giao ca trực cần cả lịch và vấn đề đang mở

Bàn giao lịch giải quyết ai sẽ nhận Page mới. Bàn giao điều tra giải quyết ai tiếp tục công việc đã nhận. Cần có đủ cả hai để tránh khoảng trống trách nhiệm.

Mẫu nội dung bàn giao lab:

```text
Ca cũ / ca mới:
An -> Bình, mốc 17:00 +07:00 ngày 2026-11-29.

Page còn mở:
PAGE-LAB-01, đang kiểm tra checkout timeout tại region lab-a.
Trạng thái thực tế: đọc lại trước khi bàn giao.

Đã biết:
Tập request checkout có timeout; chưa khẳng định dependency là nguyên nhân.

Đã thực hiện:
Các truy vấn điều tra được liên kết theo cùng cửa sổ, environment và version.

Còn phải làm:
Đối chiếu nguồn nghiệp vụ và kiểm tra đường gọi thanh toán.

Các bộ đếm cần chú ý:
Renotification, acknowledgment timeout, snooze hoặc thời gian giữ thông báo nếu có.

Quyết định bàn giao:
Ai giữ trách nhiệm tới khi người mới tiếp nhận?
Có cần chuyển Page hoặc huy động thêm người theo quy trình không?

Mốc cập nhật tiếp:
17:10 +07:00 hoặc sớm hơn nếu tác động tăng.
```

Không ghi “đã bàn giao” chỉ vì tin nhắn được gửi. Cần xác nhận người mới hiểu việc đang mở, có thể truy cập bằng chứng và biết hành động tiếp theo.

Nếu người thay ca chưa sẵn sàng, kích hoạt phương án backup theo quy trình thay vì để lịch mới tạo cảm giác đã có người nhận. Việc này cần được xử lý trước ca nếu có thể, không đợi một Page khẩn cấp tới mới phát hiện.

Với override, kiểm tra khoảng thời gian bắt đầu/kết thúc và Final Schedule sau thay đổi. Một yêu cầu đổi ca trong chat chưa tự chứng minh lịch đã cập nhật đúng.

Thông tin handoff nên giúp người mới tiếp tục điều tra mà không lặp lại toàn bộ bước đã làm. Ghi cả giả thuyết bị bác bỏ và giới hạn bằng chứng để tránh mất thời gian vào cùng một ngõ cụt.

## 16. Phân biệt các thao tác trong API hoặc tích hợp

API paging có các thao tác riêng cho acknowledge, escalate, resolve và reroute. Đường dẫn được tài liệu liệt kê dưới nhóm On-Call Paging; host phụ thuộc Datadog site và không nên suy ra từ API sản phẩm khác. [Tài liệu API On-Call Paging](https://docs.datadoghq.com/api/latest/on-call-paging/)

Các đường dẫn dưới đây chỉ là bản tham chiếu để đọc:

```text
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/acknowledge
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/escalate
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/resolve
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/reroute
```

Không thay placeholder bằng dữ liệu tài khoản thật trong một bài tập đọc. Khi xây tích hợp thực tế, dùng tài liệu hiện hành của site, cơ chế xác thực, quyền và chính sách quản lý thông tin bí mật của tổ chức.

Ví dụ body reroute tự dựng:

```json
{
  "data": {
    "type": "reroute",
    "attributes": {
      "comment": "Lab: cần đội thanh toán kiểm tra đường gọi; giữ liên kết bằng chứng.",
      "target": {
        "type": "team_handle",
        "identifier": "payment-lab"
      }
    }
  }
}
```

API reroute mô tả target bằng loại và identifier; `team_handle`, `team_id`, `user_id` là các kiểu được hỗ trợ. Không thay UUID, tên hiển thị và handle cho nhau một cách tùy ý. [Tài liệu API Reroute On-Call Page](https://docs.datadoghq.com/api/latest/on-call-paging/reroute-on-call-page/)

Endpoint acknowledge trả Accepted theo tài liệu. Một response được chấp nhận không chứng minh người được gọi đã đọc bối cảnh hoặc dịch vụ đã khôi phục; cần readback trạng thái và timeline phù hợp. [Tài liệu API Acknowledge On-Call Page](https://docs.datadoghq.com/api/latest/on-call-paging/acknowledge-on-call-page/)

Tích hợp nên lưu đủ ngữ cảnh để biết request nào tác động Page nào, lỗi nào cần xử lý và kết quả nào đã được xác minh. Không ghi token vào log điều tra hoặc retry liên tục một thao tác có thể tạo thêm thông báo mà chưa hiểu kết quả lần trước.

## 17. Bài thực hành: từ cảnh báo tới người xử lý phù hợp

Bài tập có thể thực hiện bằng bản nháp. Nếu tổ chức cho chạy paging thật trong sandbox, cần thống nhất người nhận và thời gian trước; các thao tác Page có thể liên hệ người thật.

### 17.1. Định nghĩa cấu hình lab

```text
Team nguồn: checkout-lab
Đầu vào: monitor timeout cho luồng checkout
Environment / region mô phỏng: prod / lab-a

Policy lab:
Bước 1: primary, chờ 5 phút nếu chưa có người nhận.
Bước 2: secondary, chờ theo cấu hình lab.
Cuối chuỗi: ghi rõ cách lặp/kết thúc và cách phát hiện chưa ai nhận.

Người trực theo Final Schedule:
09:00–13:00 +07:00: An.
13:00–17:00 +07:00: Bình.
Backup: Chi theo thiết kế bài tập.

Nguồn bằng chứng:
Metrics lỗi và độ trễ, logs, traces cùng cửa sổ và bộ lọc.
```

Đây là contract tự dựng, chưa phải policy hoặc schedule được tạo. Mỗi người học cần mô tả các giả định của mình trước khi suy ra diễn biến.

### 17.2. Nhánh A: primary tiếp nhận

Diễn biến giả định:

| Thời điểm +07:00 | Dữ kiện lab | Việc cần ghi |
|---|---|---|
| 09:00 | Tín hiệu checkout phát | Đúng nguồn, Team, environment và region |
| 09:01 | An nhận được thông báo | Chưa coi là acknowledge nếu chỉ thấy tin nhắn |
| 09:02 | An tiếp nhận Page | Trạng thái readback, người nhận, mốc cập nhật |
| 09:05 | Đang điều tra, tác động chưa hết | Tiến độ và bằng chứng; không resolve để tắt chuông |
| 09:07 | Cần quyền/chuyên môn từ đội khác | Yêu cầu hỗ trợ có câu hỏi cụ thể |

Giải thích vì sao việc có người tiếp nhận thay đổi cách tìm người phản hồi, nhưng không chứng minh lỗi đã được sửa. Chỉ ra cấu hình nào có thể làm Page bị kích hoạt lại sau đó.

### 17.3. Nhánh B: primary không phản hồi

Giữ riêng nhánh này với nhánh A. Giả sử từ 09:00 chưa có người acknowledge.

Người học phải xác định:

- Bước nào được kỳ vọng tiếp theo theo contract lab.
- Final Schedule và target nào cần kiểm tra ở thời điểm đó.
- Có support hours, snooze, khoảng trống lịch hoặc lỗi phương thức nhận nào giải thích diễn biến không.
- Timeline cho thấy policy đang chạy, bị giữ hay bỏ qua một bước.
- Khi nào quy trình tổ chức cần người can thiệp thay vì tiếp tục chờ.

Không kết luận “An không làm việc” chỉ từ một thông báo chưa được nhận. Có thể là sai lịch, sai routing, thiết bị không nhận, Page ngoài phạm vi hoặc một sự chờ đã cấu hình. Điều tra luồng trước khi gán nguyên nhân cho con người.

### 17.4. Nhánh C: chuyển đúng đội nhưng giữ trách nhiệm

Giả sử An đã nhận, sau đó thấy bằng chứng cần đội `payment-lab` kiểm tra. Chọn giữa chuyển Page và huy động thêm qua incident theo mục tiêu phối hợp.

Viết nội dung bàn giao với:

1. Tác động đã xác nhận và phần còn chưa biết.
2. Bằng chứng dẫn tới nhu cầu đội khác tham gia.
3. Công việc cụ thể cần người nhận.
4. Người theo dõi trong lúc chờ tiếp nhận.
5. Mốc cập nhật và cách phát hiện việc chuyển chưa hoàn tất.

Không ghi payment là root cause nếu chỉ mới thấy span chờ lâu. Cần trao câu hỏi điều tra, không chỉ chuyển một kết luận chưa kiểm chứng.

### 17.5. Nhánh D: tín hiệu recovery

Giả sử monitor recovery lúc 09:20. Kiểm tra luồng recovery, trạng thái Page và bằng chứng chức năng đã ổn định.

Người học phải phân biệt:

- Hệ thống đã ghi nhận tín hiệu recovery hay chưa.
- Page đóng do hành động nào hoặc cấu hình nào.
- Luồng nghiệp vụ đã hết tác động hay còn việc cần đối chiếu.
- Incident và các công việc theo dõi còn cần xử lý gì.

Không tạo thêm tác động bằng việc thử gọi backup chỉ để hoàn tất bài tập. Bản nháp đủ để đánh giá khả năng giải thích nếu môi trường chưa được chuẩn bị cho thử nghiệm thật.

## 18. Điều tra khi luồng paging không như kỳ vọng

Bắt đầu từ thời điểm và Page cụ thể. Đừng chỉnh nhiều lớp cấu hình cùng lúc vì sẽ khó biết thay đổi nào giải quyết vấn đề.

| Hiện tượng | Các lớp cần kiểm tra |
|---|---|
| Monitor báo nhưng không thấy Page kỳ vọng | Nguồn gửi, Team handle, metadata, rule và điều kiện ngoài giờ |
| Page có nhưng chưa gọi người | Policy, support hours, snooze, schedule và target |
| Gọi sai người | Final Schedule, timezone, override, target trực tiếp trong policy |
| Gọi đúng người nhưng họ không nhận được | Contact methods, preferences, thiết bị, khả năng phương thức được hỗ trợ |
| Đã tiếp nhận rồi vẫn bị gọi | Cùng Page hay Page khác, renotification, acknowledgment timeout, timeline |
| Chuyển rồi không rõ ai xử lý | Target chuyển, lịch sử, thông báo và xác nhận tiếp nhận |
| Một bước không chờ đủ như dự kiến | Schedule có người không, trạng thái bước, nguồn triggering đặc thù |
| Page đóng nhưng monitor vẫn lỗi | Ai đóng, policy cuối chuỗi, tín hiệu nguồn và lý do resolve |
| Recovery nhưng Page còn mở | Thông báo recovery có đúng mention và ngữ cảnh không |
| Ca đổi rồi vấn đề còn người cũ giữ | Bàn giao điều tra có được thực hiện và readback không |

Bảng là hướng điều tra, không khẳng định mỗi hiện tượng chỉ có một nguyên nhân. Lưu dữ kiện trước khi sửa để có thể giải thích điều đã xảy ra.

Cần kiểm tra quyền riêng cho schedule, policy và routing. Datadog có granular access control cho các resource này; việc thuộc Team hoặc có tên trên lịch không tự chứng minh có quyền chỉnh mọi cấu hình. [Tài liệu On-Call granular access control](https://docs.datadoghq.com/incident_response/on-call/#granular-access-control)

Trong lúc sự cố đang diễn ra, ưu tiên duy trì một đầu mối phản hồi phù hợp. Việc sửa tận gốc lịch hoặc routing có thể là công việc tiếp theo, nhưng cần ghi rõ biện pháp tạm thời và người theo dõi.

Sau thay đổi, xác minh đúng lớp vừa sửa và đọc lại cấu hình cùng kết quả có liên quan. Không coi việc lưu form thành công là bằng chứng toàn bộ đường paging đã hoạt động.

## 19. Đo chất lượng phản hồi và giữ hồ sơ bàn giao

Datadog On-Call Analytics hỗ trợ xem số Page, thời gian acknowledge/resolve và các sự kiện như escalated, reassigned, notification sent, shift change. Có thể dùng dữ liệu đó để phân tích tải và diễn biến phản hồi. [Tài liệu On-Call Analytics](https://docs.datadoghq.com/incident_response/on-call/analytics/)

Ví dụ truy vấn lọc Team trong Explorer:

```text
page.target.team_handle:checkout-lab
```

Cần chọn đúng event type và cửa sổ thời gian theo câu hỏi. Đếm Notification Sent không giống đếm số Page; một Page có thể tạo nhiều lần liên hệ.

Các câu hỏi cải thiện hữu ích:

- Page nào mất nhiều thời gian mới có người tiếp nhận, và vì sao?
- Bao nhiêu lần chuyển do sai owner hoặc metadata thiếu?
- Có ca nào thường xuyên thiếu người hoặc phương thức nhận chưa sẵn sàng?
- Có monitor phát nhiều Page nhưng ít yêu cầu hành động?
- Có Page đóng mà chưa ai tiếp nhận, và lý do có phù hợp không?
- Các biện pháp giảm gián đoạn có làm chậm phản ứng cho tác động quan trọng không?

Không tối ưu thời gian acknowledge bằng cách khuyến khích bấm nhận hàng loạt khi không thể xử lý. Một chỉ số thấp cần đi cùng trách nhiệm rõ và chất lượng ứng phó; Page resolve nhanh cũng chưa tự chứng minh tác động khách hàng ngắn.

Tài liệu On-Call lưu ý việc thử nghiệm nên tách khỏi môi trường production và resource paging được giữ cho lịch sử. Chuẩn bị sandbox phù hợp trước khi thực hành có gửi Page, thay vì dựa vào việc sẽ xóa lịch sử sau. [Tài liệu bắt đầu sử dụng On-Call](https://docs.datadoghq.com/incident_response/on-call/#start-using-datadog-on-call)

Mẫu bàn giao cuối bài:

```text
Page / nguồn phát:
Team và phạm vi trách nhiệm:
Routing rule / urgency / support hours liên quan:
Escalation policy, target và khoảng chờ:
Final Schedule, timezone, override cần biết:
Người đang theo dõi:
Trạng thái và bằng chứng readback:
Việc đã làm / điều đã loại trừ:
Việc còn lại / người cần hỗ trợ:
Reassign hoặc escalation: lý do và kết quả:
Các bộ đếm có thể tạo thông báo tiếp:
Điều kiện resolve / bằng chứng phục hồi:
Incident hoặc công việc liên quan:
Mốc cập nhật và người nhận bàn giao:
```

Người học hoàn thành bài khi có thể theo dõi đường đi từ nguồn cảnh báo tới người tiếp nhận, chọn đúng giữa nhận xử lý, chuyển và leo thang, đồng thời giải thích các bộ đếm tạo diễn biến mới. Mục tiêu của quy trình là giữ được trách nhiệm liên tục và đưa đủ bằng chứng tới đúng người để hệ thống được xử lý.
