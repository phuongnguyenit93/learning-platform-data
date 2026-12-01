# Kiểm tra ma trận định tuyến và chuyển cấp tự động

Trong DEVOPS_ALERTING_STRATEGY, một cảnh báo chỉ tạo ra giá trị khi nó tới đúng đội, đúng người trực và đúng thời điểm. Khi hệ thống có nhiều dịch vụ, môi trường, mức độ nghiêm trọng và lịch trực, việc định tuyến bằng một receiver mặc định hoặc vài điều kiện rời rạc rất dễ gửi nhầm cảnh báo, bỏ sót đội sở hữu hoặc page đồng thời nhiều nhóm không cần thiết.

Ma trận định tuyến mô tả cách chuyển một alert đã chuẩn hóa tới đội và kênh nhận dựa trên phạm vi ảnh hưởng, severity, service, environment và ownership. Chuyển cấp tự động xác định điều gì xảy ra khi người nhận chưa acknowledge trong thời hạn, chẳng hạn gọi người trực dự phòng hoặc incident commander. Hai cơ chế liên quan nhưng khác nhau: routing chọn nơi nhận đầu tiên; escalation tiếp tục điều phối khi phản hồi chưa đạt yêu cầu.

Bài học này hướng dẫn thiết kế ma trận, xác định thứ tự ưu tiên, xây fallback, cấu hình route trong Alertmanager/Grafana Alerting, nối với hệ thống on-call, và kiểm thử cả trường hợp bình thường lẫn ngoại lệ trước khi đưa vào production.

## 1. Phân biệt định tuyến, thông báo và chuyển cấp

Một luồng xử lý cảnh báo có thể gồm các bước:

1. Rule đánh giá tín hiệu và tạo alert instance.
2. Nhãn và annotation được chuẩn hóa để xác định dịch vụ, môi trường, severity và đội sở hữu.
3. Routing policy chọn receiver hoặc contact point đầu tiên.
4. Notification được gửi qua một kênh như paging, chat, email hoặc ticket.
5. Người trực acknowledge hoặc hệ thống xác nhận delivery theo khả năng của kênh.
6. Nếu không có acknowledge trong thời hạn, escalation policy chuyển tới người hoặc đội tiếp theo.
7. Khi nguồn xác nhận điều kiện đã hết, alert chuyển resolved; incident chỉ đóng khi đáp ứng quy tắc hoàn tất.

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Routing | Ai nhận cảnh báo này đầu tiên? | Alert critical của checkout production tới đội Commerce on-call. |
| Notification | Gửi qua kênh nào? | Paging cho critical, chat/ticket cho warning. |
| Acknowledgement | Có người nhận trách nhiệm xử lý chưa? | Kỹ sư trực xác nhận incident và bắt đầu triage. |
| Escalation | Nếu chưa ai nhận, bước tiếp theo là gì? | Sau thời hạn, page người trực dự phòng rồi incident commander. |
| Resolution | Điều kiện hoặc sự cố đã kết thúc chưa? | Alert resolved và incident được xác nhận hoàn tất. |

Không coi HTTP 2xx từ webhook hoặc trạng thái “notification sent” là acknowledge của con người. Delivery thành công chỉ chứng minh nhà cung cấp đã nhận yêu cầu theo hợp đồng của họ. Cần tín hiệu acknowledge riêng từ hệ thống on-call hoặc incident management.

Alertmanager và Grafana Alerting có thể group, route và gửi notification. Chúng không mặc nhiên cung cấp đầy đủ lịch trực, xác nhận của con người và chuỗi gọi người dự phòng trong mọi cấu hình. Khi cần escalation dựa trên acknowledge hoặc thời gian phản hồi, tích hợp với hệ thống on-call/incident phù hợp hoặc một automation có trạng thái và audit rõ ràng.

## 2. Chuẩn hóa dữ liệu trước khi định tuyến

Ma trận chỉ đáng tin cậy nếu mọi nguồn sử dụng cùng ý nghĩa cho các nhãn. Tối thiểu nên chuẩn hóa:

| Nhãn | Mục đích | Ví dụ giá trị |
|---|---|---|
| service | Dịch vụ chịu ảnh hưởng | checkout, identity, payments |
| team | Đội sở hữu | commerce, platform, security |
| environment | Môi trường | production, staging, development |
| severity | Mức độ cần phản ứng | critical, warning, info |
| region hoặc cluster | Phạm vi hạ tầng | ap-southeast-1, prod-a |
| signal_type | Loại tín hiệu | slo, availability, capacity, security |
| customer_impact | Tác động người dùng đã xác định | broad, partial, none, unknown |

Không phải alert nào cũng cần tất cả nhãn. Chỉ dùng chiều có ý nghĩa định tuyến, grouping hoặc xác định phạm vi. Các giá trị phải thuộc danh mục có kiểm soát; không định tuyến dựa trên nội dung mô tả tự do, URL request hoặc nhãn do người dùng cuối tùy ý tạo.

### 2.1. Tách severity khỏi mức độ ưu tiên xử lý

Severity mô tả tính chất hoặc mức nghiêm trọng của điều kiện. Priority mô tả thứ tự công việc mà đội trực cần xử lý trong bối cảnh cụ thể. Một cảnh báo critical từ môi trường thử nghiệm không nhất thiết phải page như critical production; ngược lại, một lỗi nhỏ ở dịch vụ dùng chung có thể ảnh hưởng nhiều sản phẩm.

| Severity chuẩn | Ý nghĩa vận hành | Hành động mặc định |
|---|---|---|
| critical | SLO đang bị vi phạm nghiêm trọng, dịch vụ mất khả năng phục vụ hoặc tác động người dùng rộng | Page đội trực production; kích hoạt escalation nếu không acknowledge. |
| warning | Xu hướng xấu hoặc rủi ro cần xử lý trong ca, chưa cần phản ứng khẩn cấp | Chat/ticket theo ownership; page khi có điều kiện tác động bổ sung. |
| info | Thông tin vận hành hoặc thay đổi trạng thái | Dashboard, digest hoặc lưu lịch sử. |

Mức độ phải xuất phát từ tác động người dùng, SLO/error budget, phạm vi, tốc độ suy giảm và khả năng phục hồi. Không tự nâng mọi lỗi kỹ thuật thành critical.

### 2.2. Quy tắc xác định đội sở hữu

Ưu tiên service catalog hoặc registry được quản lý để ánh xạ service sang team. Không suy đội từ tên Pod, tên repository hoặc chuỗi tự do nếu không có quy tắc rõ. Với dịch vụ dùng chung, xác định đội vận hành nền tảng và đội sản phẩm liên quan; một alert có thể cần một primary owner cùng một collaborator, nhưng chỉ nên có một đầu mối chịu trách nhiệm điều phối.

Nếu thiếu team, service hoặc environment, đưa alert tới fallback triage có người chịu trách nhiệm và tạo tín hiệu chất lượng metadata. Không âm thầm drop hoặc chọn đội dựa trên phỏng đoán.

## 3. Thiết kế ma trận định tuyến

Ma trận nên thể hiện các chiều chính, receiver đầu tiên, kênh gửi, thời hạn acknowledge và đích escalation. Ví dụ dưới đây là mẫu khởi đầu; cần điều chỉnh theo danh mục đội, lịch trực và SLO nội bộ.

| Môi trường | Severity / điều kiện | Đội nhận đầu tiên | Kênh | Nếu không acknowledge |
|---|---|---|---|---|
| Production | Critical, tác động người dùng hoặc SLO burn cao | Đội sở hữu service | Page/on-call | Người trực dự phòng, sau đó incident commander |
| Production | Critical, hạ tầng dùng chung | Đội Platform/SRE | Page/on-call | Platform secondary, sau đó incident commander |
| Production | Warning | Đội sở hữu service | Chat hoặc ticket | Nhắc theo SLA ca trực; chuyển cấp nếu vượt ngưỡng rủi ro |
| Staging | Critical hoặc lỗi rollout cần chặn release | Đội sở hữu service/release | Chat/ticket release | Release owner nếu đang trong cửa sổ triển khai |
| Development | Warning/info | Nhóm phát triển hoặc dashboard | Digest/chat | Không page ngoài trường hợp được phê duyệt |
| Bất kỳ | Thiếu metadata hoặc không khớp route | Nhóm triage chung | Ticket và kênh giám sát | Điều phối viên triage; cảnh báo lỗi mapping |

Ma trận cần có một primary receiver cho mỗi tổ hợp quan trọng. Nếu có nhiều nhóm cùng nhận, ghi rõ vai trò: primary owner, supporting team hay chỉ nhận bản sao thông tin. Không tạo nhiều đường page giống nhau khiến hai đội cùng nghĩ đội kia đang xử lý.

### 3.1. Xác định thứ tự ưu tiên khi nhiều điều kiện khớp

Một alert có thể đồng thời khớp environment=production, severity=critical, team=commerce và signal_type=slo. Quy tắc cần trả lời:

- Route cụ thể theo service/team có ưu tiên hơn route chung theo severity không?
- Alert hạ tầng dùng chung có chuyển tới Platform trước hay đội service trước?
- Một alert có được gửi tới nhiều receiver hay chỉ receiver cụ thể nhất?
- Khi thiếu một nhãn, hệ thống dùng fallback nào?
- Một alert được gửi bản sao cho collaborator có làm phát sinh escalation độc lập không?

Ưu tiên route cụ thể hơn route tổng quát. Tránh cấu hình các nhánh chồng lấn mà không xác định rõ việc có tiếp tục xét nhánh sau hay không. Với Alertmanager, thứ tự child routes và thuộc tính continue ảnh hưởng việc một alert có thể khớp nhiều route; với Grafana Notification Policies, hãy xác nhận semantics của policy tree và tùy chọn tiếp tục đánh giá trong phiên bản đang dùng. Không giả định hai sản phẩm có cú pháp và hành vi hoàn toàn giống nhau.

## 4. Ví dụ route trong Alertmanager

Ví dụ dưới đây minh họa một cây route theo environment, severity và team:

~~~yaml
route:
  receiver: triage-default
  group_by:
    - alertname
    - environment
    - cluster
    - service
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
        - severity="critical"
        - team="commerce"
      receiver: commerce-primary-page
      group_wait: 10s
      repeat_interval: 30m

    - matchers:
        - environment="production"
        - severity="critical"
        - team="platform"
      receiver: platform-primary-page
      group_wait: 10s
      repeat_interval: 30m

    - matchers:
        - environment="production"
        - severity="warning"
      receiver: production-warning

    - matchers:
        - environment=~"staging|development"
      receiver: nonproduction-notifications
~~~

Receiver names là tên minh họa cần khai báo trong phần receivers của cấu hình thực tế. Route gốc triage-default là fallback cho alert không khớp nhánh con. Hãy xác nhận các nhánh con, thứ tự, matcher và hành vi continue trên phiên bản Alertmanager đang triển khai. Ví dụ này chọn một receiver cụ thể cho từng nhánh; nếu cần gửi bản sao tới nhiều đích, hãy thiết kế có chủ đích và kiểm tra deduplication.

Alertmanager thực hiện routing và notification grouping. group_wait, group_interval và repeat_interval kiểm soát nhịp thông báo; chúng không phải bộ đếm thời gian acknowledge của người trực và không tự gọi người dự phòng khi không có phản hồi.

## 5. Cấu hình Notification Policies trong Grafana Alerting

Trong Grafana Alerting, contact point định nghĩa đích gửi notification; Notification Policy chọn contact point dựa trên labels và cây policy. Cách tổ chức nên tương ứng với ma trận ownership:

| Nhánh policy | Matcher minh họa | Contact point |
|---|---|---|
| Commerce production critical | environment=production, severity=critical, team=commerce | Commerce on-call integration |
| Platform production critical | environment=production, severity=critical, team=platform | Platform on-call integration |
| Production warning | environment=production, severity=warning | Production warning channel |
| Non-production | environment=staging hoặc development | Engineering notifications |
| Fallback | Không có nhánh cụ thể khớp | Central triage contact point |

Tạo contact point theo đội hoặc kênh nhận dùng chung thay vì một contact point cho từng alert rule. Điều này giúp thay đổi kênh nhận mà không phải sửa từng rule. Dùng labels thống nhất với service catalog và đặt default/fallback route có người theo dõi.

Grafana Alerting có các tính năng grouping, mute timing và notification policy tùy cấu hình. Những tính năng này điều chỉnh nơi và thời điểm gửi notification. Để chuyển cấp dựa trên acknowledge của con người, tích hợp contact point với nền tảng on-call/incident hỗ trợ escalation hoặc dùng một workflow riêng có state, timeout, retry và audit. Kiểm tra khả năng của Grafana Cloud workspace và integration cụ thể; không suy ra escalation đã hoạt động chỉ vì contact point gửi webhook thành công.

## 6. Thiết kế chuỗi chuyển cấp tự động

Một escalation policy phải nêu rõ trigger, thời hạn, người nhận tiếp theo và điều kiện kết thúc. Ví dụ:

| Thời điểm tính từ page đầu | Điều kiện | Hành động |
|---|---|---|
| T+0 | Alert critical được route | Page primary on-call |
| T+5 phút | Chưa có acknowledge hợp lệ | Page secondary on-call |
| T+10 phút | Vẫn chưa acknowledge | Báo incident commander hoặc engineering manager theo quy định |
| T+15 phút | Chưa có người nhận trách nhiệm | Kích hoạt quy trình major incident và kênh dự phòng |
| Sau acknowledge | Có người nhận trách nhiệm | Dừng escalation do thiếu acknowledge; tiếp tục theo dõi trạng thái và SLA xử lý |
| Khi resolved và được xác nhận | Điều kiện phục hồi đạt | Đóng escalation, lưu timeline và kết quả |

Các mốc thời gian trên chỉ là ví dụ. Xác định theo severity, mức tác động, SLA phản hồi, lịch trực và khả năng liên hệ thực tế. Với critical có ảnh hưởng rộng, thời gian chờ có thể ngắn hơn; warning thường không cần cùng chuỗi page.

### 6.1. Định nghĩa acknowledge hợp lệ

Acknowledge phải gắn với incident hoặc alert group cụ thể, người thực hiện và thời điểm. Một click mở link, HTTP 200 từ chat bot hoặc notification delivery receipt không phải acknowledge nếu người trực chưa nhận trách nhiệm. Hệ thống cần phân biệt:

- **Delivered:** kênh nhận xác nhận đã nhận notification.
- **Acknowledged:** một người trực đã nhận trách nhiệm.
- **In progress:** đã bắt đầu điều tra hoặc hành động.
- **Resolved:** điều kiện nguồn đã phục hồi.
- **Closed:** incident được đóng theo quy trình.

Nếu một alert được gửi cho nhiều người, acknowledge của một người có thể dừng page cho nhóm primary, nhưng phải ghi lại ai nhận và đảm bảo người điều phối nhìn thấy trạng thái. Không để acknowledge vô tình xóa incident hoặc làm các alert liên quan biến mất.

### 6.2. Retry và escalation không phải cùng một việc

Retry gửi lại notification khi endpoint không nhận hoặc trả lỗi theo hợp đồng giao nhận. Escalation chuyển trách nhiệm tới người/đội khác khi không có phản hồi phù hợp. Một webhook có thể trả 2xx nhưng không ai acknowledge; ngược lại, một lần gửi có thể timeout dù người trực đã nhận được page. Dùng delivery receipt và acknowledge event riêng, kết hợp idempotency để tránh tạo incident mới khi retry.

### 6.3. Tránh escalation vô hạn

- Giới hạn số tầng và số lần lặp; quy định đích cuối như incident commander hoặc kênh major incident.
- Không tiếp tục page cả primary lẫn secondary theo chu kỳ ngắn vô hạn.
- Có xử lý khi lịch trực không có người, số điện thoại/kênh không hợp lệ hoặc nhà cung cấp paging lỗi.
- Nếu escalation service không hoạt động, dùng kênh dự phòng độc lập và cảnh báo cho đội vận hành pipeline.
- Giữ lịch sử mỗi lần chuyển cấp, lý do, người nhận và kết quả.

## 7. Lịch trực, giờ làm việc và chuyển giao

Ma trận cần xác định thời điểm route có phụ thuộc giờ làm việc hay không:

- Critical production thường phải có primary on-call liên tục, kể cả cuối tuần và ngày lễ.
- Warning có thể route tới đội trong giờ làm việc và chuyển sang ticket/digest ngoài giờ.
- Staging hoặc release alert có thể route tới release owner trong cửa sổ triển khai; ngoài cửa sổ đó cần fallback tới đội sở hữu.
- Maintenance window chỉ mute đúng phạm vi và thời gian đã phê duyệt; không dùng mute để bỏ qua cảnh báo SLO độc lập.

Lịch trực phải có timezone rõ ràng, quy tắc ngày lễ, đổi ca và người thay thế. Kiểm thử thời điểm giao ca để bảo đảm alert đang mở không bị mất người chịu trách nhiệm. Nếu người trực thay đổi giữa chuỗi escalation, hệ thống cần áp dụng chính sách đã định nghĩa: giữ incident owner hiện tại, chuyển người nhận hoặc gửi lại cho ca mới.

Không dựa vào tên nhóm chat để suy ra người trực hiện tại. Contact point có thể gửi tới một kênh chung; hệ thống on-call mới cần xác định người trực theo lịch đã đồng bộ.

## 8. Fallback, lỗi metadata và sự cố của chính hệ thống định tuyến

Một ma trận tốt phải xác định hành vi khi dữ liệu không hoàn chỉnh hoặc thành phần routing gặp lỗi.

| Trường hợp | Hành vi mong muốn |
|---|---|
| Thiếu team | Route tới central triage; tạo cảnh báo metadata thiếu. |
| service chưa có trong catalog | Route tới nhóm service onboarding/triage, không đoán đội. |
| Severity không hợp lệ | Áp dụng mức mặc định an toàn đã phê duyệt và ghi nhận lỗi mapping; không tự nâng tất cả thành page. |
| Không có route cụ thể khớp | Dùng default receiver có người theo dõi. |
| Contact point lỗi | Retry có giới hạn, báo delivery failure và dùng kênh dự phòng nếu được cấu hình. |
| On-call provider không phản hồi | Escalate qua đường dự phòng và phát cảnh báo cho đội nền tảng. |
| Hai route cùng khớp | Áp dụng thứ tự/continue đã kiểm thử; tránh page trùng nếu không có chủ đích. |
| Lịch trực rỗng hoặc hết hạn | Route tới duty manager/central triage và cảnh báo cấu hình lịch. |

Hệ thống routing cần được giám sát độc lập. Theo dõi số alert không có owner, số alert rơi vào fallback, route mismatch, notification failure, escalation timeout và thời gian từ firing tới acknowledge. Nếu mọi cảnh báo đều được gửi qua cùng một contact point, hãy có cách phát hiện khi chính contact point hoặc gateway ngừng hoạt động.

## 9. Kiểm thử ma trận định tuyến

Không chỉ kiểm tra từng nhánh riêng lẻ. Cần kiểm tra tổ hợp labels, thứ tự route, fallback và các trường hợp biên.

### 9.1. Bộ ca kiểm thử cơ bản

| Test case | Input | Kết quả mong đợi |
|---|---|---|
| T01 | production + critical + commerce | Commerce primary on-call nhận page. |
| T02 | production + critical + platform | Platform primary on-call nhận page. |
| T03 | production + warning + commerce | Commerce warning channel/ticket; không page mặc định. |
| T04 | staging + critical + commerce | Kênh staging/release owner; không route production page. |
| T05 | development + info | Digest hoặc dashboard. |
| T06 | production + critical nhưng thiếu team | Central triage nhận và phát hiện metadata thiếu. |
| T07 | team không tồn tại trong catalog | Fallback có người theo dõi; không drop alert. |
| T08 | Hai matcher chồng lấn | Receiver và hành vi tiếp tục xét route đúng theo thiết kế. |
| T09 | Alert group có nhiều service | Grouping không làm mất ownership hoặc gửi nhầm toàn bộ group. |
| T10 | Contact point chính lỗi | Retry/fallback hoạt động và có delivery failure event. |
| T11 | Primary không acknowledge | Secondary nhận escalation đúng thời hạn. |
| T12 | Primary acknowledge trước timeout | Không page secondary do thiếu acknowledge. |
| T13 | Acknowledge sau khi escalation đã bắt đầu | Dừng các tầng tiếp theo theo policy, giữ audit timeline. |
| T14 | Alert resolved trước timeout | Không chuyển cấp một incident đã phục hồi; gửi resolved đúng đích. |
| T15 | Firing mới sau resolved | Incident/generation mới vẫn được route và page bình thường. |
| T16 | Đổi ca trong lúc incident đang mở | Có owner tiếp nhận, không mất trạng thái hoặc tạo page trùng không cần thiết. |
| T17 | Notification delivery thành công nhưng không acknowledge | Escalation vẫn diễn ra sau timeout. |
| T18 | On-call provider không khả dụng | Kênh dự phòng được kích hoạt và lỗi pipeline được báo. |

### 9.2. Kiểm thử cấu hình và mô phỏng thực tế

- Với Alertmanager, dùng công cụ kiểm tra cấu hình phù hợp phiên bản, ví dụ amtool check-config, và công cụ kiểm thử route như amtool config routes test nếu phiên bản hỗ trợ. Xác nhận flags và matcher syntax bằng trợ giúp của bản cài đặt.
- Với Grafana Alerting, tạo rule/policy thử trong staging hoặc folder thử nghiệm; gửi alert mẫu có labels đại diện và kiểm tra notification log, contact point cùng đích nhận.
- Với hệ thống on-call, mô phỏng primary không phản hồi, acknowledge sát thời hạn, lịch trực rỗng, đổi ca và provider timeout.
- Kiểm tra payload firing và resolved, duplicate webhook, retry, out-of-order và alert group có nhiều instance.
- Dùng receiver giả lập hoặc kênh thử nghiệm để xác minh đường gửi trước khi page số điện thoại thật.
- Lưu expected receiver, actual receiver, thời điểm gửi, delivery receipt, acknowledge và escalation event cho từng ca.

Không coi cấu hình hợp lệ về cú pháp là bằng chứng ma trận đúng. Cần xác minh cả route thực tế và hành vi con người nhận được thông báo.

## 10. Kiểm thử chuyển cấp tự động

Một escalation test nên có đồng hồ kiểm thử và sự kiện rõ ràng:

1. Tạo alert critical có fingerprint cố định và xác nhận route tới primary.
2. Giữ primary ở trạng thái chưa acknowledge; xác nhận secondary được gọi sau đúng timeout.
3. Gửi acknowledge từ primary trong một test khác; xác nhận escalation dừng.
4. Thử acknowledge sau khi secondary đã được page; xác nhận policy xử lý đúng và timeline vẫn lưu cả hai sự kiện.
5. Để alert resolved trước timeout; xác nhận không tạo escalation không cần thiết.
6. Tạo firing generation mới sau resolve; xác nhận incident mới không bị trạng thái cũ đóng.
7. Làm contact point trả lỗi hoặc chậm; xác nhận retry giao nhận và escalation do thiếu acknowledge được phân biệt.
8. Tắt endpoint on-call thử nghiệm; xác nhận fallback và cảnh báo pipeline.
9. Kiểm tra lịch trực chuyển ca khi incident vẫn mở.
10. Xác nhận audit record có người nhận, thời điểm, kết quả và lý do mỗi lần chuyển cấp.

Đặt timeout trong test ngắn hơn production nếu cần, nhưng giữ nguyên logic trạng thái. Không dùng test notification tới người trực thật hoặc gây page ngoài lịch đã phê duyệt.

## 11. Ví dụ vận hành: cảnh báo SLO checkout

Một rule phát hiện error-budget burn cao của checkout trong production. Alert có labels service=checkout, team=commerce, environment=production, severity=critical, cluster=prod-a. Notification policy định tuyến tới Commerce on-call. Hệ thống paging xác nhận đã gửi, nhưng sau năm phút chưa có acknowledge từ người trực.

Escalation policy page secondary on-call. Người này acknowledge và nhận trách nhiệm; incident commander được thêm vào nếu tác động tiếp tục vượt ngưỡng hoặc thời gian khắc phục vượt mục tiêu. Dashboard thể hiện SLO burn, request error rate, latency và dependency. Khi SLO trở lại vùng mục tiêu, alert resolved được gửi về cùng incident; người điều phối xác nhận phục hồi và đóng incident.

Nếu primary đã acknowledge ở phút thứ ba, secondary không bị page chỉ vì notification delivery receipt đến chậm. Nếu alert resolved ở phút thứ hai, escalation chưa bắt đầu sẽ bị hủy theo policy; lịch sử vẫn ghi lại alert đã firing và phục hồi. Nếu một sự cố mới xuất hiện sau đó, generation mới được xử lý như một incident mới.

## 12. Theo dõi chất lượng định tuyến và chuyển cấp

Đo các chỉ số theo severity, team, environment và nguồn:

| Chỉ số | Ý nghĩa |
|---|---|
| Correct routing rate | Tỷ lệ alert tới đúng primary owner theo ma trận. |
| Unrouted / fallback rate | Tỷ lệ alert thiếu metadata hoặc không khớp route. |
| Notification delivery success | Tỷ lệ thông báo được kênh nhận xác nhận. |
| Time to acknowledge | Thời gian từ page đầu tới acknowledge hợp lệ. |
| Escalation rate | Tỷ lệ incident phải chuyển lên tầng tiếp theo. |
| Escalation timeout accuracy | Tỷ lệ chuyển cấp diễn ra đúng timeout và đúng người. |
| Duplicate page rate | Tỷ lệ page trùng không tạo thêm hành động. |
| Unowned incident duration | Thời gian incident không có người chịu trách nhiệm. |
| Route mismatch count | Số lần actual receiver khác expected receiver. |

Phân tích escalation rate theo ca trực, service và severity. Tỷ lệ cao có thể do timeout quá ngắn, lịch trực sai, notification tới sai kênh hoặc người nhận không đủ quyền xử lý. Không tối ưu bằng cách kéo dài timeout đơn thuần; xác định nguyên nhân gây chậm acknowledge trước.

## 13. Checklist trước khi bật routing/escalation production

- [ ] Các nguồn đã chuẩn hóa service, team, environment và severity.
- [ ] Service catalog có owner chính và owner dự phòng cho dịch vụ quan trọng.
- [ ] Ma trận xác định receiver đầu tiên cho các tổ hợp severity/environment/team.
- [ ] Có default route và fallback triage cho metadata thiếu hoặc route không khớp.
- [ ] Thứ tự matcher, hành vi tiếp tục xét route và grouping đã được kiểm thử.
- [ ] Contact point và notification policy phản ánh đúng đội/kênh nhận.
- [ ] Có hệ thống on-call hoặc workflow riêng để xác nhận acknowledge và chuyển cấp.
- [ ] Delivery receipt được phân biệt với acknowledge của con người.
- [ ] Timeout, số tầng, lịch trực, ngày lễ và đích cuối escalation đã rõ.
- [ ] Resolved, duplicate, retry và firing mới không làm đóng/mở incident sai.
- [ ] Có kênh dự phòng khi contact point hoặc on-call provider lỗi.
- [ ] Đã chạy ma trận test với expected receiver và actual receiver.
- [ ] Có dashboard cho fallback, route mismatch, delivery, acknowledge và escalation.
- [ ] Có audit trail và runbook để điều tra khi route hoặc chuyển cấp sai.

Ma trận định tuyến tốt giúp cảnh báo đi tới đúng người chịu trách nhiệm ngay từ đầu. Chuyển cấp tự động chỉ phát huy tác dụng khi dựa trên acknowledge có ý nghĩa, có timeout và lịch trực được kiểm chứng, có đường dự phòng và giữ đầy đủ lịch sử. Kiểm thử cả tổ hợp route lẫn chuỗi phản hồi giúp đội vận hành tin cậy rằng một cảnh báo quan trọng sẽ không bị bỏ quên giữa nhiều công cụ và nhóm trực.
