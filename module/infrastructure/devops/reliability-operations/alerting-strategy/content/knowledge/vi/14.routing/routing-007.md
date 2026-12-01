# Thiết kế đường chuyển tiếp khi đội nhận không còn hoạt động

Một cảnh báo chỉ có giá trị khi tới được người có trách nhiệm và người đó có thể bắt đầu xử lý. Trong thực tế, đội sở hữu có thể không có ai trực, người trực chính không xác nhận, lịch on-call bị cấu hình sai hoặc hệ thống gửi thông báo gặp lỗi. Nếu đường định tuyến chỉ có một đích nhận, cảnh báo có thể dừng lại ở một nhóm chat không ai theo dõi trong khi sự cố tiếp tục ảnh hưởng người dùng.

Với `DEVOPS_ALERTING_STRATEGY`, đường chuyển tiếp (fallback/escalation path) cần xác định rõ ai nhận cảnh báo khi đội chính không hoạt động, điều kiện nào kích hoạt chuyển cấp, thời gian chờ bao lâu và làm thế nào xác nhận thông báo đã tới người có thể hành động. Cần phân biệt việc chọn receiver, việc xác nhận page và việc khắc phục sự cố; mỗi bước có cơ chế và bằng chứng riêng.

## 1. Phân biệt routing, delivery, acknowledgement và escalation

Một luồng cảnh báo thường gồm nhiều chặng:

| Chặng | Câu hỏi | Thành phần thường chịu trách nhiệm |
| --- | --- | --- |
| Routing | Alert thuộc service/team/environment nào và nên gửi tới receiver nào? | Prometheus labels và Alertmanager route tree |
| Delivery | Receiver hoặc nền tảng paging có nhận được sự kiện không? | Alertmanager integration, webhook, email/chat/pager provider |
| Acknowledgement | Có người trực xác nhận đang tiếp nhận sự cố không? | Paging hoặc incident-management platform |
| Escalation | Nếu không ai xác nhận đúng hạn, ai là người tiếp theo cần được gọi? | Escalation policy và on-call schedule |
| Response | Người nhận đã bắt đầu điều tra hoặc giảm thiểu chưa? | Đội sở hữu, incident commander và runbook |

Alertmanager chủ yếu chọn receiver, gom nhóm và gửi notification. Một route tĩnh không biết người trực của team có đang online hay không và không tự hiểu rằng một người đã acknowledge page. Việc kiểm tra lịch trực, đếm thời gian chờ xác nhận và chuyển sang người tiếp theo thường thuộc paging/incident platform hoặc một dịch vụ điều phối có trạng thái.

Đây là điểm thiết kế quan trọng: route tới `payments-oncall` không có nghĩa Alertmanager tự động chuyển sang `central-ops` khi không ai nhận. Muốn có chuyển cấp theo xác nhận, receiver phải kết nối tới hệ thống có on-call schedule và escalation policy, hoặc có một cơ chế điều phối riêng được kiểm thử.

## 2. Nhận diện các tình huống đội chính không còn hoạt động

Không phải mọi trường hợp không có phản hồi đều giống nhau. Hãy phân loại trước khi chọn fallback:

| Tình huống | Dấu hiệu | Hành động phù hợp |
| --- | --- | --- |
| Không có người trực được phân công | Paging platform báo không có on-call trong lịch hiện tại | Chuyển ngay tới đội dự phòng hoặc central operations; không chờ hết ack timeout |
| Có người trực nhưng không acknowledge | Page đã được giao nhưng chưa có người xác nhận trong thời hạn | Escalate tới secondary on-call, sau đó tới đội điều phối |
| Người trực đã acknowledge nhưng chưa có tiến triển | Incident đã được nhận nhưng chưa có hành động hoặc cập nhật trong thời hạn đã thống nhất | Theo dõi progress timer; gọi incident commander hoặc service owner khi cần |
| Receiver không gửi được notification | Webhook timeout, lỗi xác thực, provider từ chối hoặc endpoint không truy cập được | Retry theo chính sách delivery và kích hoạt kênh dự phòng độc lập |
| Team/route không tồn tại hoặc label không hợp lệ | Alert thiếu `team`, team code không có route hoặc receiver chưa được khai báo | Dùng default route tới central operations và phát cảnh báo cấu hình |
| Kênh nhận hoạt động nhưng không được theo dõi | Message vào chat/email nhưng không ai có nghĩa vụ phản hồi | Không coi delivery là acknowledgement; chuyển page qua kênh có xác nhận |

Một message được gửi thành công tới Slack hoặc email không chứng minh đã có người nhận trách nhiệm. Tương tự, acknowledgement chỉ chứng minh có người tiếp nhận; nó không đồng nghĩa dịch vụ đã phục hồi.

## 3. Xây dựng chuỗi người nhận và điều kiện chuyển cấp

Mỗi dịch vụ quan trọng nên có một chuỗi người nhận có thứ tự và có người chịu trách nhiệm cuối cùng. Ví dụ cho page production:

| Thứ tự | Người/đội nhận | Điều kiện | Mục tiêu minh họa |
| --- | --- | --- | --- |
| 1 | Primary on-call của service | Có lịch trực hợp lệ | Gửi ngay; chờ acknowledge tối đa 5 phút |
| 2 | Secondary on-call của service | Primary không acknowledge hoặc không có người trực | Gửi page và chờ tối đa 5 phút |
| 3 | Central operations / incident commander | Secondary không acknowledge hoặc sự cố vượt phạm vi service | Gửi page và bắt đầu điều phối |
| 4 | Service owner hoặc engineering manager | Không có người phản hồi ở các cấp trước hoặc cần quyết định về nguồn lực/rủi ro | Chuyển cấp theo chính sách sự cố nghiêm trọng |

Các mốc 5 phút chỉ là ví dụ. Hãy đặt timeout theo severity, SLO, mức độ tác động và khả năng phản ứng của tổ chức. Một sự cố giao dịch diện rộng có thể cần chu kỳ ngắn hơn; cảnh báo warning không nên dùng cùng chuỗi page như critical.

Chuỗi cần có điều kiện kết thúc rõ ràng. Khi một người acknowledge, hệ thống dừng chuyển cấp vì đã có người nhận trách nhiệm. Nếu incident vẫn chưa có tiến triển, dùng một tiêu chí escalation riêng dựa trên thời gian hoặc cập nhật trạng thái. Không tiếp tục gọi tất cả cấp sau chỉ vì dịch vụ chưa resolved nếu đã có incident commander điều phối và đang thực hiện kế hoạch giảm thiểu.

Nếu paging platform phát hiện không có người trực trong lịch, có thể chuyển thẳng tới fallback thay vì đợi 5 phút. Nếu page không thể được giao do lỗi provider, cần đường delivery dự phòng khác với đường routing logic.

## 4. Thiết kế Alertmanager route tree có đường mặc định

Route tree cần có receiver mặc định luôn được giám sát để xử lý alert thiếu label, team code không hợp lệ hoặc chưa có nhánh route cụ thể. Ví dụ rút gọn:

```yaml
route:
  receiver: central-ops-fallback
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
        - environment="production"
        - severity="critical"
      receiver: payments-oncall-integration

    - matchers:
        - team="identity"
        - environment="production"
        - severity="critical"
      receiver: identity-oncall-integration

    - matchers:
        - severity=~"warning|info"
      receiver: service-ticket
```

Trong ví dụ, `central-ops-fallback` là receiver của route gốc và nhận alert không khớp route con. Các route service gửi page tới integration tương ứng với hệ thống paging; integration đó cần áp dụng lịch trực và escalation policy của team. Route warning/info đi tới ticket hoặc kênh theo dõi phù hợp.

Default receiver xử lý trường hợp route không match. Nó không tự động nhận một alert đã match `payments-oncall-integration` nhưng không được ai acknowledge. Chuyển cấp do không có người nhận phải được cấu hình trong paging platform hoặc dịch vụ điều phối. Không dùng `continue: true` như một cách giả lập escalation: thuộc tính này có thể khiến alert được gửi tới nhiều route khớp ngay từ đầu, gây fan-out và page trùng thay vì chờ một cấp không phản hồi.

Nên định nghĩa một danh mục team code ổn định và kiểm tra label `team` có mặt ở các alert cần route. Với team không hợp lệ hoặc thiếu owner, route mặc định phải tạo một tín hiệu có thể điều tra; không để alert rơi vào receiver không được giám sát.

## 5. Kết nối route với on-call schedule và escalation policy

Receiver cho page nên chuyển sự kiện tới một hệ thống có khả năng:

- Tra cứu người trực hiện tại theo team và thời điểm.
- Tính đến timezone, ngày nghỉ, lịch override và ca bàn giao.
- Gửi page qua nhiều kênh phù hợp và ghi nhận trạng thái delivery.
- Nhận acknowledgement từ người trực.
- Chuyển cấp theo thứ tự khi hết timeout hoặc không có người trực.
- Gắn cùng một incident/event key để các lần gửi lặp không tạo nhiều incident độc lập.
- Ghi lại lịch sử gửi, acknowledge, escalation và resolve để phục vụ review.

Ví dụ một escalation policy khái niệm:

```yaml
team: payments
severity: critical
escalation:
  - target: primary_on_call
    wait_for_ack: 5m
  - target: secondary_on_call
    wait_for_ack: 5m
  - target: central_operations
    wait_for_ack: 5m
  - target: incident_commander
    action: declare_or_coordinate_incident
no_active_on_call:
  target: central_operations
  action: immediate_fallback
```

Đây là YAML mô tả chính sách để trao đổi, không phải schema native của Alertmanager hay của một paging provider cụ thể. Khi triển khai, chuyển các bước này sang escalation policy của nền tảng đang dùng và kiểm thử cả trường hợp không có lịch trực.

Không nên hard-code tên cá nhân hoặc số điện thoại trong Prometheus rule. Lịch trực cần được quản lý tại hệ thống on-call để có thể thay đổi ca, nghỉ phép và override mà không phải sửa alert rule.

## 6. Dùng label để route đúng người và giữ fallback an toàn

Các label thường cần cho routing:

| Label | Dùng để | Ví dụ |
| --- | --- | --- |
| `team` | Chọn đội sở hữu | `payments`, `identity` |
| `service` | Xác định dịch vụ và khóa incident/dedup phù hợp | `checkout` |
| `environment` | Phân biệt production với staging/dev | `production` |
| `severity` | Chọn mức phản ứng và chính sách page | `critical`, `warning` |
| `region` | Xác định phạm vi ảnh hưởng và đội trực vùng nếu có | `ap-southeast-1` |

Label phải có giá trị chuẩn, ổn định và được kiểm tra. Ví dụ `team="payment"` không nên âm thầm rơi khỏi route dành cho `team="payments"`. Một default route có thể nhận alert đó, nhưng cần hiển thị rõ label không hợp lệ và tạo công việc sửa schema.

Fallback không nên trở thành nơi nhận mọi cảnh báo mãi mãi. Central operations cần có khả năng điều phối, tra service owner và chuyển sự cố về đúng đội. Nếu số alert rơi vào fallback tăng, đó là tín hiệu chất lượng routing đang suy giảm.

## 7. Phân biệt fallback do không acknowledge và fallback do lỗi delivery

Hai trường hợp cần cơ chế khác nhau:

**Không acknowledge:** alert đã được paging platform nhận và page đã được gửi tới người trực, nhưng không có xác nhận. Hệ thống escalation dùng timer để gọi cấp tiếp theo. Cần theo dõi timestamp page được gửi, người nhận và thời điểm acknowledge.

**Lỗi delivery:** Alertmanager không gửi được tới receiver, webhook trả lỗi, DNS/network không tới được endpoint hoặc provider từ chối request. Chưa có bằng chứng page đã tới người trực, vì vậy không nên bắt đầu ack timeout như thể người nhận đã được gọi. Cần retry theo chính sách integration và có kênh dự phòng độc lập.

Một số hệ thống paging trả HTTP success khi đã nhận event vào hệ thống nhưng chưa giao được page tới thiết bị người trực. Điều đó chỉ chứng minh integration endpoint nhận event; phải xem trạng thái delivery trong paging platform để xác nhận quá trình page.

Để tăng khả năng phát hiện lỗi delivery:

- Giám sát metric lỗi gửi notification và thời gian xử lý của Alertmanager.
- Theo dõi webhook endpoint, queue và rate limit của provider.
- Có synthetic alert định kỳ đi qua đúng tuyến production-like nhưng tới receiver thử nghiệm.
- Có cảnh báo độc lập khi Alertmanager, integration hoặc provider không khả dụng.
- Xem xét một kênh dự phòng không phụ thuộc cùng DNS, credential hoặc network path nếu mức độ quan trọng yêu cầu.

Không nên giả định rằng cấu hình hai receiver trong cùng một notification tự động tạo failover có xác nhận. Gửi song song có thể tạo duplicate page; retry delivery cũng không chứng minh người trực đã nhận. Thiết kế phải ghi rõ cơ chế nào chịu trách nhiệm retry, deduplicate và escalation.

## 8. Giữ deduplication khi chuyển cấp

Một alert có thể được gửi lại do retry, repeat interval, route thay đổi hoặc escalation. Nếu mỗi lần gửi tạo một incident mới, người trực và đội fallback sẽ nhận nhiều bản ghi cho cùng sự cố.

Hãy dùng một event/incident key ổn định dựa trên các chiều nhận diện sự cố, chẳng hạn:

```text
alertname + service + environment + region
```

Khóa thực tế cần phù hợp với cách phân biệt sự cố của dịch vụ. Không thêm `pod`, timestamp hoặc giá trị metric thay đổi liên tục nếu mục tiêu là cùng một sự cố service-level. Ngược lại, nếu hai region có thể gặp sự cố độc lập và cần xử lý riêng, giữ `region` trong key.

Khi escalation sang secondary hoặc central operations, hãy cập nhật người nhận của cùng incident thay vì tạo incident mới nếu paging platform hỗ trợ. Notification tới nhiều cấp cần mang cùng incident ID, trạng thái và liên kết dashboard/runbook để các nhóm phối hợp trên một nguồn sự thật.

Khi một incident được resolve, cần đồng bộ trạng thái resolve về paging platform và Alertmanager theo đúng integration. Không để fallback tiếp tục gọi người trực sau khi sự cố đã kết thúc chỉ vì trạng thái resolve không được truyền tới nơi quản lý escalation.

## 9. Quy định timeout theo severity và mục tiêu dịch vụ

Timeout cần đủ ngắn để bảo vệ SLO nhưng cũng đủ thực tế để người trực có thể nhận và xác nhận. Ví dụ minh họa:

| Mức | Kênh ban đầu | Ack target minh họa | Nếu không acknowledge |
| --- | --- | ---: | --- |
| `critical` | Pager primary on-call | 5 phút | Secondary, rồi central operations/incident commander |
| `high` | Pager hoặc thông báo trực tiếp trong ca | 15 phút | Secondary hoặc service owner theo chính sách |
| `warning` | Ticket/chat đội | Theo SLA xử lý trong giờ làm việc | Nhắc ticket hoặc chuyển owner; không tự động page nếu chưa có tác động |
| `info` | Event/dashboard | Không yêu cầu ack | Lưu để tham khảo |

Các giá trị trên chỉ là ví dụ. Hãy tính từ thời gian phát hiện và phản ứng đã cam kết, độ trễ gửi, mức ảnh hưởng và khả năng có người trực. Nếu SLO có thể bị vi phạm trong 8 phút, một ack timeout 10 phút cho critical là quá dài.

Không dùng cùng timeout cho mọi service. Một dịch vụ giao dịch trực tiếp và một job báo cáo ban đêm có thể có lịch trực, deadline và mức độ ảnh hưởng rất khác nhau.

## 10. Khi người nhận đã acknowledge nhưng chưa xử lý

Acknowledgement ngăn escalation do “không ai nhận”, nhưng không đảm bảo sự cố đang được giảm thiểu. Với sự cố critical, cần có quy tắc tiến triển riêng:

- Người acknowledge phải trở thành incident owner hoặc chỉ rõ ai đang điều phối.
- Incident cần có trạng thái, mức độ, phạm vi ảnh hưởng và hành động tiếp theo.
- Nếu không có cập nhật hoặc hành động trong thời hạn, hệ thống có thể thông báo incident commander hoặc service owner.
- Nếu sự cố vượt quyền hoặc vượt phạm vi chuyên môn, người nhận phải chuyển giao trách nhiệm rõ ràng.

Không nên gửi lại page vô hạn cho cùng người chỉ vì alert vẫn firing. Cần phân biệt thời gian xác nhận, thời gian bắt đầu giảm thiểu và thời gian phục hồi. Mỗi mục tiêu có người chịu trách nhiệm và tiêu chí escalation riêng.

## 11. Kiểm thử toàn bộ đường chuyển tiếp

Kiểm thử routing chỉ xác nhận alert khớp route nào. Để chứng minh fallback hoạt động, cần kiểm thử cả delivery, acknowledgement và escalation:

1. **Primary đang trực:** alert critical được route tới đúng team và primary nhận page.
2. **Primary acknowledge đúng hạn:** escalation dừng, incident giữ cùng ID và người nhận được ghi nhận.
3. **Primary không acknowledge:** secondary nhận page sau đúng timeout.
4. **Không có người trực:** hệ thống phát hiện lịch rỗng và chuyển ngay tới central operations.
5. **Secondary không acknowledge:** central operations hoặc incident commander được gọi theo chuỗi.
6. **Sai team label:** alert đi tới default receiver và được đánh dấu là lỗi routing.
7. **Webhook/provider lỗi:** delivery retry hoặc kênh dự phòng hoạt động; không nhầm lỗi delivery với no-ack.
8. **Alert lặp:** các lần gửi lặp được deduplicate vào cùng incident.
9. **Alert resolved trong lúc escalation:** chuyển cấp dừng hoặc incident được cập nhật resolved theo chính sách.
10. **Acknowledged nhưng không tiến triển:** progress escalation tới đúng vai trò mà không tạo incident trùng.
11. **Ngoài giờ và ngày nghỉ:** lịch override/timezone được áp dụng chính xác.
12. **Fallback không khả dụng:** có cảnh báo độc lập hoặc đường điều phối thứ hai để không mất page.

Thử nghiệm phải dùng receiver và số liên lạc test. Không dùng page test tới thiết bị production của người trực nếu chưa có cửa sổ và người nhận đã thống nhất.

## 12. Đo lường sức khỏe của routing và escalation

Một hệ thống định tuyến cần tự giám sát. Theo dõi tối thiểu:

- Tỷ lệ alert được route tới receiver đúng.
- Số alert rơi vào default/fallback route và nguyên nhân.
- Số lần không có active on-call theo team và thời điểm.
- Tỷ lệ page được acknowledge trong mục tiêu.
- Thời gian từ delivery tới acknowledgement và từ acknowledgement tới hành động đầu tiên.
- Số lần escalation tới secondary, central operations và incident commander.
- Tỷ lệ webhook/provider delivery failure, retry và notification delay.
- Số incident trùng do event key hoặc deduplication sai.
- Số alert critical không tới được người có khả năng hành động.

Rà soát các chỉ số này theo team và service. Nếu một đội thường xuyên không acknowledge, cần xem lịch trực, khối lượng page, chất lượng nội dung hoặc khả năng tiếp cận thiết bị. Nếu fallback thường xuyên nhận alert thiếu owner, cần sửa service catalog/label/routing thay vì coi central operations là nơi xử lý lâu dài mọi sự cố.

## 13. Ví dụ tổng hợp: checkout không có người trực chính

Giả sử `CheckoutHighErrorRate` firing ở production và được gắn `team=payments`, `severity=critical`. Alertmanager route tới `payments-oncall-integration`. Paging platform tra lịch và phát hiện primary đang được phân công.

1. Platform gửi page tới primary và ghi nhận delivery status.
2. Nếu primary acknowledge trong 5 phút, escalation dừng; incident được gán cho primary và có link dashboard, query, runbook.
3. Nếu không có acknowledgement, platform page secondary và giữ nguyên incident ID.
4. Nếu secondary cũng không acknowledge, central operations được gọi để điều phối; incident commander có thể được chỉ định.
5. Nếu ngay từ đầu không có active on-call, platform chuyển thẳng tới central operations thay vì chờ timeout.
6. Nếu webhook tới paging platform lỗi, Alertmanager/integration retry theo chính sách và đường delivery dự phòng phát tín hiệu lỗi độc lập. Không giả định rằng primary đã được gọi.
7. Khi một người nhận trách nhiệm, họ xác nhận phạm vi, bắt đầu runbook và cập nhật incident. Nếu không có tiến triển theo thời hạn riêng, incident commander được thông báo.
8. Khi SLI phục hồi và alert resolved, trạng thái được đồng bộ để dừng repeat/escalation.

Thiết kế này có ba lớp bảo vệ: route đúng team, escalation theo lịch và acknowledgement, cùng giám sát độc lập cho đường delivery. Không lớp nào thay thế hai lớp còn lại.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ có một receiver của team | Alert dừng ở nhóm không có người trực | Có escalation policy và central fallback |
| Cho rằng Alertmanager tự phát hiện no-ack | Không có ai được gọi tiếp khi primary im lặng | Dùng paging/incident platform có acknowledgement timer |
| Dùng default route như no-ack escalation | Alert đã match child route không tự chuyển về root receiver | Cấu hình escalation trong hệ thống paging |
| Dùng `continue: true` để giả lập fallback | Cùng alert bị gửi song song nhiều receiver, tạo page trùng | Dùng escalation tuần tự có trạng thái |
| Coi webhook HTTP success là người đã nhận page | Integration nhận event nhưng không có người acknowledge | Theo dõi delivery và acknowledgement riêng |
| Không có default receiver được giám sát | Alert thiếu label hoặc route mới có thể bị bỏ sót | Route gốc tới central operations và cảnh báo route miss |
| Fallback dùng cùng một kênh đang lỗi | Sự cố notification làm hỏng cả đường chính và dự phòng | Chọn kênh dự phòng độc lập khi cần |
| Mỗi lần escalate tạo incident mới | Nhiều nhóm xử lý cùng một sự cố trong các ticket khác nhau | Giữ incident/event key ổn định và cập nhật assignee |
| Ack được coi là đã khắc phục | Sự cố không có tiến triển nhưng escalation dừng mãi | Có progress timer và vai trò điều phối riêng |

## 15. Nguyên tắc cần ghi nhớ

- Phân biệt route selection, delivery, acknowledgement, escalation và response.
- Alertmanager route tới receiver; lịch trực và no-ack escalation cần paging/incident platform hoặc bộ điều phối có trạng thái.
- Có default receiver được giám sát để xử lý alert thiếu label hoặc không có route phù hợp.
- Khi không có active on-call, chuyển thẳng tới fallback; khi có người nhưng không acknowledge, chuyển cấp theo timeout.
- Tách lỗi delivery khỏi no-ack; HTTP success của webhook không chứng minh người trực đã nhận page.
- Dùng escalation tuần tự, incident ID ổn định và deduplication để tránh page/ticket trùng.
- Acknowledge chỉ xác nhận tiếp nhận; cần theo dõi tiến triển và thời gian bắt đầu giảm thiểu riêng.
- Chọn timeout theo severity, SLO và thời gian còn lại để can thiệp.
- Kiểm thử cả lịch rỗng, no-ack, delivery failure, route miss, after-hours, resolved và fallback failure.
- Đo sức khỏe của chính routing/escalation để phát hiện alert không tới được người có khả năng hành động.
