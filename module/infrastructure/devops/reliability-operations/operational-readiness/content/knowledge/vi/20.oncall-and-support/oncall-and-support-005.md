# Xác định thời gian phản hồi cùng cách xử lý khi không có người nhận

Một cảnh báo production chỉ có giá trị khi có người nhận trách nhiệm và bắt đầu xử lý trong thời gian phù hợp. Nếu page được gửi nhưng không ai xác nhận, incident có thể kéo dài trong khi hệ thống tiếp tục suy giảm. Nếu lịch trực có khoảng trống, người trực nghỉ nhưng không có người thay thế, hoặc hệ thống paging gặp lỗi, cảnh báo có thể bị bỏ quên dù rule đã hoạt động đúng.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần xác định thời gian phản hồi theo mức độ ảnh hưởng, tổ chức lịch trực có người chịu trách nhiệm rõ ràng và thiết kế cơ chế escalation khi không có người nhận. Quy trình phải nêu rõ thời điểm bắt đầu tính thời gian, ý nghĩa của acknowledgement, thời điểm chuyển cấp, người nhận tiếp theo, cách xử lý khi toàn bộ tuyến liên lạc thất bại và bằng chứng dùng để xác minh. Mục tiêu là bảo đảm mọi cảnh báo cần hành động đều có đường đi đến một người có khả năng xử lý.

## Phân biệt notification, acknowledgement và response

Ba khái niệm này thường bị dùng lẫn nhau nhưng biểu thị các mốc khác nhau:

- **Notification:** hệ thống đã gửi hoặc cố gửi thông báo đến một kênh như ứng dụng paging, SMS, cuộc gọi, email hoặc chat.
- **Acknowledgement (ACK):** một người có trách nhiệm đã xác nhận nhận incident/page và nhận vai trò xử lý ban đầu.
- **Response:** người nhận đã bắt đầu hành động phù hợp, chẳng hạn mở dashboard, đánh giá impact, gọi thêm owner hoặc thực hiện bước giảm thiểu được phép.

Notification delivery không chứng minh con người đã nhìn thấy cảnh báo. ACK không chứng minh sự cố đã được khắc phục. Response cũng không nhất thiết đồng nghĩa đã có root cause hoặc resolution.

Một quy trình trực cần theo dõi riêng các mốc:

| Mốc | Ý nghĩa | Bằng chứng |
|---|---|---|
| Alert fired | Điều kiện cảnh báo bắt đầu thỏa | Alert event và timestamp |
| Page created | Incident/page được tạo | Incident ID |
| Notification attempted | Hệ thống bắt đầu gửi đến kênh | Delivery attempt |
| Notification delivered | Nhà cung cấp/kênh xác nhận tiếp nhận | Delivery receipt nếu có |
| Acknowledged | Người trực nhận trách nhiệm | User ID và ACK timestamp |
| First response | Có hành động xử lý đầu tiên | Incident timeline, note hoặc action log |
| Mitigated | Impact được giảm hoặc dừng lan rộng | SLI/business metric phục hồi một phần |
| Resolved | Điều kiện sự cố đã được xác minh là hết | Resolve event và validation |

Không nên lấy thời điểm email được gửi làm thời điểm ACK. Nếu công cụ không thể chứng minh delivery hoặc ACK, hãy ghi rõ giới hạn và dùng một kênh dự phòng có thể kiểm tra.

## Xác định thời gian phản hồi theo mức độ ảnh hưởng

Thời gian phản hồi cần dựa trên mức độ ảnh hưởng đến người dùng, dữ liệu, nghĩa vụ kinh doanh và khả năng phục hồi. Không nên đặt một SLA duy nhất cho mọi alert.

Một mô hình tham khảo:

| Mức độ | Tình huống minh họa | ACK mục tiêu | Hành động ban đầu |
|---|---|---:|---|
| SEV-1 / Critical | Dịch vụ chính ngừng hoạt động diện rộng, mất dữ liệu đang diễn ra, rủi ro an toàn nghiêm trọng | 5 phút | Page ngay, mở incident bridge, gọi incident commander và owner liên quan |
| SEV-2 / High | Chức năng quan trọng suy giảm đáng kể, SLO burn nhanh, chưa có workaround đủ tốt | 15 phút | ACK, xác định impact, gọi owner và bắt đầu mitigation |
| SEV-3 / Medium | Một phần chức năng suy giảm, có workaround, impact giới hạn | 30 phút trong giờ trực đã công bố | ACK, đánh giá và lên kế hoạch xử lý |
| SEV-4 / Low | Lỗi nhỏ, cảnh báo capacity sớm hoặc việc cần theo dõi | Trong ca làm việc hoặc theo ticket policy | Tạo/nhận ticket, phân công và theo dõi |

Các con số trên chỉ là ví dụ để xây dựng policy. Tổ chức cần thống nhất mục tiêu với business owner, SRE, support và nhóm trực; đồng thời xác định rõ đó là mục tiêu ACK, first response hay mitigation. Với SEV-1, ACK trong 5 phút không có nghĩa phải khôi phục hoàn toàn trong 5 phút.

### Xác định mốc bắt đầu tính thời gian

Policy cần chọn mốc bắt đầu rõ ràng, thường là thời điểm page được tạo hoặc alert được chuyển thành incident cần người phản hồi. Nếu hệ thống paging có hàng đợi, cần đo cả thời gian từ alert fired đến page created và thời gian từ page created đến ACK.

Ví dụ:

~~~text
T0: Alert condition fired
T1: Alert routed and incident created
T2: Primary notification attempted
T3: Primary acknowledged
T4: First response action recorded
T5: Incident mitigated
T6: Incident resolved and validated
~~~

Để đo ACK time, dùng T3 - T1 nếu page created là mốc chính sách. Để đo detection-to-acknowledgement, dùng T3 - T0. Không trộn hai phép đo trong cùng một báo cáo.

### Mục tiêu phản hồi và mục tiêu khắc phục

ACK target, response target và restoration target là các cam kết khác nhau:

- ACK target: thời gian tối đa để một người nhận trách nhiệm.
- First-response target: thời gian để bắt đầu bước điều tra hoặc mitigation phù hợp.
- Mitigation target: thời gian để giảm impact hoặc khôi phục chức năng quan trọng.
- Resolution target: thời gian để xử lý nguyên nhân và xác minh hoàn tất; có thể dài hơn nhiều.

Một incident có thể được mitigate nhanh bằng cách rollback hoặc chuyển traffic, trong khi root cause cần điều tra sau đó. Dashboard và báo cáo cần giữ riêng các mốc này để không làm sai lệch hiệu quả on-call.

## Thiết kế severity và quy tắc paging

Severity phải gắn với impact và urgency. Không dùng severity chỉ dựa trên mức metric vượt ngưỡng.

Các yếu tố đánh giá:

- Số người dùng, tenant hoặc giao dịch bị ảnh hưởng.
- Mức độ critical của hành trình nghiệp vụ.
- Availability, latency, correctness và freshness so với SLO.
- Tốc độ tiêu thụ error budget.
- Có workaround hay không và workaround có an toàn không.
- Nguy cơ mất dữ liệu, sai lệch dữ liệu hoặc vi phạm nghĩa vụ.
- Phạm vi vùng, cluster, dependency và thời gian kéo dài.
- Khả năng lan rộng nếu không hành động.

Một CPU alert có thể chỉ là warning nếu không ảnh hưởng SLI. Ngược lại, tỷ lệ thanh toán thất bại tăng mạnh có thể là page ngay cả khi tài nguyên hạ tầng bình thường.

### Page và ticket

Page dành cho điều kiện cần người trực phản hồi trong thời gian ngắn. Ticket dành cho công việc có thể xử lý theo kế hoạch hoặc giờ làm việc. Nếu mọi cảnh báo đều tạo page, người trực dễ mệt mỏi và giảm khả năng phản hồi với incident thực sự.

Một alert nên được page khi:

- Có impact hiện tại hoặc nguy cơ sắp xảy ra với người dùng/dữ liệu.
- Có hành động cụ thể mà người trực cần thực hiện.
- Thời gian trì hoãn làm tăng đáng kể thiệt hại.
- Có owner và runbook hoặc đường escalation.

Nếu alert chỉ cung cấp thông tin hoặc không có hành động rõ ràng, cân nhắc dashboard, ticket hoặc báo cáo định kỳ.

## Tổ chức lịch trực có coverage liên tục

On-call schedule phải chỉ rõ ai là primary, ai là secondary và nhóm nào có trách nhiệm ở từng khung thời gian. Không chỉ lưu tên người trực; cần ghi múi giờ, thời điểm bắt đầu/kết thúc, kênh liên lạc và người thay thế.

Một lịch trực tối thiểu cần có:

- Primary on-call cho từng service/team hoặc phạm vi hỗ trợ.
- Secondary on-call có thể tiếp nhận khi primary không ACK hoặc cần hỗ trợ.
- Escalation contact/manager hoặc incident commander theo severity.
- Backup coverage cho nghỉ phép, ngày lễ, đào tạo và thay đổi nhân sự.
- Time zone được ghi rõ và chuyển đổi lịch không có khoảng trống.
- Handover giữa ca trực với incident đang mở, maintenance và rủi ro đã biết.
- Owner chịu trách nhiệm cập nhật lịch và xác minh coverage.

Không để một cá nhân là điểm lỗi duy nhất cho dịch vụ critical. Nếu primary và secondary cùng không sẵn sàng, policy cần có tuyến cấp cao hơn và một kênh vận hành độc lập.

### Primary và secondary có trách nhiệm khác nhau

Primary là người nhận page đầu tiên, xác nhận incident và bắt đầu triage theo runbook. Secondary là người dự phòng hoặc hỗ trợ khi primary không ACK, quá tải hoặc cần chuyên môn bổ sung. Secondary không nên chỉ là tên trên lịch mà không có kênh liên lạc hoạt động.

Với incident lớn, primary có thể gọi incident commander để điều phối; secondary có thể đảm nhận điều tra kỹ thuật hoặc hỗ trợ workload. Cần nêu rõ ai được phép chuyển vai trò để tránh hai người cùng giả định người kia đang xử lý.

### Handover giữa các ca

Khi thay người trực, cần bàn giao:

- Incident đang mở, severity và trạng thái hiện tại.
- Impact người dùng và các SLI đang suy giảm.
- Hành động đã thực hiện, quyết định và lý do.
- Việc đang chờ, deadline và stop condition.
- Silence/maintenance đang có hiệu lực.
- Dependency hoặc release có rủi ro.
- Người liên hệ và escalation đã được gọi.

Người nhận cần ACK việc bàn giao. Không coi việc gửi tin nhắn vào chat là bàn giao hoàn tất nếu không có xác nhận của người nhận.

## Quy trình khi primary không ACK

Escalation phải tự động hoặc có hướng dẫn rõ ràng khi primary không ACK trong thời gian quy định. Không phụ thuộc vào việc người gửi page nhớ gọi tiếp.

Một luồng mẫu:

~~~mermaid
flowchart TD
    A[Alert cần page] --> B[Page primary on-call]
    B --> C{Primary ACK trong T1?}
    C -- Có --> D[Primary triage và phản hồi]
    C -- Không --> E[Page secondary on-call]
    E --> F{Secondary ACK trong T2?}
    F -- Có --> G[Secondary nhận xử lý hoặc hỗ trợ]
    F -- Không --> H[Gọi escalation contact / manager]
    H --> I{Có người nhận?}
    I -- Có --> J[Chỉ định incident lead]
    I -- Không --> K[Kích hoạt fallback contact và incident command]
    K --> L[Tiếp tục paging qua kênh dự phòng]
    J --> M[Theo dõi, mitigate và cập nhật incident]
    D --> M
    G --> M
~~~

Ví dụ thời gian:

| Mốc | Hành động |
|---|---|
| T+0 | Page primary qua app và push notification |
| T+2 phút | Nếu chưa ACK, gửi SMS/cuộc gọi primary và page secondary |
| T+5 phút | Nếu vẫn chưa có ACK, gọi escalation contact/manager |
| T+8 phút | Nếu chưa có người nhận, kích hoạt fallback roster/incident commander |
| T+10 phút | Nếu incident critical, mở kênh điều phối khẩn cấp và thông báo service owner theo policy |

Thời gian chỉ là ví dụ. Với SEV-1, các mốc có thể ngắn hơn; với ticket severity thấp, không cần escalation qua điện thoại. Tất cả thời gian cần được định nghĩa theo lịch trực và severity.

### Điều kiện ACK hợp lệ

ACK phải gắn với một người cụ thể và incident cụ thể. Nếu hệ thống cho phép bất kỳ ai bấm ACK, có thể xảy ra tình huống người không đủ quyền nhận page nhưng không thực sự xử lý. Policy cần xác định:

- Người ACK có thuộc roster hoặc escalation group được phép không?
- ACK có gán ownership hoặc chỉ xác nhận đã xem?
- Có cần ghi ETA hoặc trạng thái tiếp nhận không?
- Khi nào được chuyển ownership cho người khác?
- Nếu người ACK không có năng lực xử lý, họ phải gọi ai?

ACK không nên đóng hoặc resolve alert. Chỉ resolve khi điều kiện cảnh báo đã hết và trạng thái dịch vụ được xác minh.

## Khi không có người nhận ở bất kỳ tuyến nào

Đây là trường hợp quan trọng nhất cần thiết kế trước. Nếu primary, secondary và manager đều không ACK, quy trình phải có fallback độc lập với roster chính.

Các phương án:

- Gọi service owner hoặc engineering manager theo danh sách khẩn cấp.
- Gọi incident commander hoặc operations duty manager.
- Chuyển đến centralized NOC/operations center nếu tổ chức có.
- Dùng emergency contact tree được lưu ở nơi truy cập được khi hệ thống chính lỗi.
- Kích hoạt quy trình business continuity hoặc major incident.
- Với sự cố ảnh hưởng khách hàng, gọi customer support/communications lead theo policy.

Không giả định một số điện thoại dự phòng luôn hoạt động. Danh sách phải được kiểm tra định kỳ, có owner và có bản truy cập offline hoặc hệ thống độc lập phù hợp.

### Không có người nhận khác với không có người trực

Hai tình huống cần xử lý riêng:

- **Có người trực nhưng không ACK:** hệ thống cần retry, chuyển cấp và ghi nhận vi phạm response target.
- **Không có người được xếp lịch:** đây là coverage gap; cần phát hiện trước khi bắt đầu ca và escalates tới owner/manager để bổ sung người thay thế.

Không để một ca trực critical bắt đầu khi chưa có primary và fallback đã xác nhận. Nếu tổ chức chấp nhận ngoại lệ tạm thời, phải ghi nhận phạm vi dịch vụ, thời hạn, rủi ro, người phê duyệt và biện pháp thay thế.

### Khi hệ thống paging bị lỗi

Paging platform, push service, SMS gateway hoặc identity provider có thể gặp sự cố. Cần có phương án ngoài băng:

- Một số hotline/bridge độc lập với nền tảng paging.
- Danh sách liên lạc khẩn cấp có bản sao truy cập được.
- Kênh chat/voice dự phòng đã được kiểm thử.
- Alert heartbeat giám sát việc gửi notification và trạng thái integration.
- Hướng dẫn chuyển sang nhà cung cấp/kênh dự phòng nếu chính sách cho phép.
- Quy trình xác minh lại các page bị queue hoặc mất trong thời gian outage.

Không dùng cùng một dependency duy nhất cho cả kênh chính và kênh dự phòng. Ví dụ, nếu mọi thông báo đều phụ thuộc vào một chat workspace đang outage thì fallback không thực sự độc lập.

## Escalation theo chuyên môn và phạm vi sự cố

Escalation không chỉ là gọi cấp quản lý. Nó còn là chuyển đến người có chuyên môn hoặc quyền thực hiện cần thiết.

Ví dụ tuyến hỗ trợ:

| Loại sự cố | Primary | Secondary/chuyên gia | Escalation |
|---|---|---|---|
| API availability/latency | Service on-call | SRE/platform | Engineering manager/incident commander |
| Database availability/replication | Database on-call | DBA/platform | Data/platform owner |
| Network/DNS/TLS | Network on-call | Cloud/platform | Infrastructure duty manager |
| Security incident/credential exposure | Security on-call | IAM/security engineering | Security incident commander |
| Payment provider degradation | Payments/service on-call | Vendor management | Business owner và incident commander |
| Data correctness/consistency | Data service owner | DBA/application owner | Data incident lead |

Runbook cần chỉ ra tiêu chí gọi chuyên gia. Ví dụ, khi nghi ngờ replication split-brain hoặc data corruption, không tiếp tục thao tác ghi theo runbook thông thường; gọi database owner và incident commander.

## Thông tin phải có trong page

Page cần đủ ngữ cảnh để người trực đánh giá nhanh mà không phải tìm lại alert gốc:

- Service, environment, region và severity.
- Alert/incident title có mô tả điều kiện bất thường.
- Thời điểm bắt đầu và thời gian đã kéo dài.
- Impact hoặc hành trình nghiệp vụ có thể bị ảnh hưởng.
- SLI/SLO liên quan, giá trị hiện tại và ngưỡng.
- Dashboard link với filter/time range phù hợp.
- Runbook link và hành động triage đầu tiên.
- Dependency hoặc release gần đây có liên quan.
- Incident ID và cách ACK/escalate.
- Owner/team nhận trách nhiệm.

Không đưa secret, token, dữ liệu cá nhân hoặc payload nhạy cảm vào notification. Nếu cần thông tin chi tiết, link đến hệ thống được kiểm soát quyền.

Một page mơ hồ như “CPU high” không cho biết người trực cần làm gì. Có thể ghi “orders-api p95 vượt 1,2 giây trong 10 phút tại production ap-southeast-1; checkout completion giảm 8%; xem dashboard và runbook checkout-degraded”. Nội dung cụ thể giúp giảm thời gian triage.

## Định nghĩa quy trình ACK, ownership và escalation

Một incident cần một owner hiện tại. Nếu primary ACK rồi chuyển cho secondary hoặc specialist, hệ thống phải ghi lại thời điểm và người nhận mới.

Quy trình chuyển giao nên gồm:

1. Người đang giữ incident nêu lý do chuyển và trạng thái hiện tại.
2. Người nhận xác nhận có khả năng tiếp nhận.
3. Ownership được cập nhật trong incident tool.
4. Timeline ghi actor, thời điểm và nội dung bàn giao.
5. Người chuyển xác nhận người mới đã nhận; không đóng page trước khi chuyển thành công.

Nếu không có người nhận, owner hiện tại vẫn chịu trách nhiệm cho đến khi incident commander chỉ định người khác hoặc policy quy định fallback. Tránh trạng thái “đã chuyển cho team khác” nhưng không có ai xác nhận.

## Cấu hình escalation policy minh họa

Một policy có thể mô tả các bước, thời gian chờ và nhóm nhận như sau:

~~~yaml
escalation_policy:
  service: orders-api
  timezone: Asia/Ho_Chi_Minh
  severity:
    SEV1:
      ack_target: 5m
      steps:
        - after: 0m
          notify: primary_oncall
          channels: [push, voice]
        - after: 2m
          notify: secondary_oncall
          channels: [push, sms, voice]
        - after: 5m
          notify: incident_commander
          channels: [voice]
        - after: 8m
          notify: operations_duty_manager
          channels: [voice, fallback_hotline]
    SEV2:
      ack_target: 15m
      steps:
        - after: 0m
          notify: primary_oncall
          channels: [push, voice]
        - after: 5m
          notify: secondary_oncall
          channels: [push, sms]
        - after: 10m
          notify: engineering_manager
          channels: [voice]
  no_recipient_action:
    - open_major_incident
    - call_fallback_roster
    - notify_service_owner
~~~

Đây là cấu trúc minh họa, không phải cấu hình có thể áp dụng trực tiếp cho mọi paging platform. Cần xác định rõ các mốc là thời điểm kể từ lúc page tạo hay kể từ lần notification trước. Tránh cộng dồn sai thời gian khi cấu hình các step. Phải kiểm thử hành vi khi một người ACK, khi người nhận bận, khi kênh gửi lỗi và khi escalation group không có thành viên trực.

## Quản lý coverage gap và thay đổi lịch trực

Coverage gap xảy ra khi lịch không có người chịu trách nhiệm trong một khoảng thời gian hoặc người được xếp lịch không thể tiếp nhận. Các nguyên nhân thường gặp:

- Nghỉ phép, bệnh, ngày lễ hoặc thay đổi múi giờ.
- Lịch trực bị cập nhật trễ hoặc không đồng bộ.
- Người trực đổi team nhưng roster chưa đổi.
- Secondary không được chỉ định.
- Một người bị xếp hai lịch trực chồng lấn.
- On-call quá tải do nhiều service hoặc nhiều page cùng lúc.
- Không có người đủ chuyên môn cho dependency critical.

Kiểm soát:

- Tự động phát hiện khoảng trống trong lịch và cảnh báo trước khi ca bắt đầu.
- Yêu cầu primary/secondary xác nhận lịch hoặc cung cấp cơ chế swap có audit.
- Có backup roster được owner phê duyệt.
- Giới hạn số service/shift mà một người có thể trực cùng lúc.
- Theo dõi số page, thời gian trực ngoài giờ và workload để tránh quá tải.
- Có chính sách handover và thời gian nghỉ sau incident nghiêm trọng.
- Kiểm tra coverage trước kỳ nghỉ lễ và thay đổi nhân sự.

Không xem việc có tên trên lịch là đủ. Cần xác nhận người đó có quyền truy cập, công cụ, thiết bị, MFA, VPN và kiến thức runbook để thực hiện nhiệm vụ.

## Theo dõi hiệu quả thời gian phản hồi

Các chỉ số giúp đánh giá liệu policy có hoạt động:

- **Time to acknowledge (TTA):** thời gian từ mốc page/incident được quy định đến ACK.
- **Time to first response:** thời gian đến hành động xử lý đầu tiên.
- **Time to mitigate:** thời gian đến khi impact được giảm.
- **Time to restore:** thời gian đến khi dịch vụ phục hồi mục tiêu.
- **Escalation rate:** tỷ lệ page phải chuyển cấp.
- **No-ack rate:** tỷ lệ page không được ACK trong mục tiêu.
- **Coverage gap duration:** tổng thời gian không có người trực đủ điều kiện.
- **Notification delivery failure rate:** tỷ lệ gửi thông báo thất bại.
- **False/no-action page rate:** tỷ lệ page không dẫn đến hành động cần thiết.
- **After-hours page load:** số page và thời gian xử lý ngoài giờ theo người/team.

Không chỉ xem trung bình. Phân vị p50, p90 và p95 giúp thấy các page chậm nhất. Một nhóm có TTA trung bình tốt nhưng p95 rất cao có thể vẫn bỏ lỡ các incident nghiêm trọng.

Phân đoạn theo severity, service, time zone, ngày thường/ngày lễ, kênh và nhóm trực. Không dùng số liệu cá nhân để trừng phạt người trực; hãy tìm nguyên nhân hệ thống như alert thiếu ngữ cảnh, lịch thiếu coverage, paging provider lỗi hoặc workload không bền vững.

### Phân biệt ACK tốt và phản hồi có chất lượng

TTA thấp không đảm bảo incident được xử lý tốt. Người trực có thể ACK nhanh nhưng không có quyền, không biết runbook hoặc không gọi đúng specialist. Kết hợp số liệu thời gian với:

- Tỷ lệ page được route đúng owner.
- Tỷ lệ incident có first response note.
- Tỷ lệ escalation đúng chuyên môn.
- Số lần chuyển ownership không có ACK.
- Thời gian xác định impact và mitigation.
- Kết quả diễn tập và phản hồi từ người trực.

## Runbook khi page không được ACK

### Bước 1: Kiểm tra incident và kênh gửi

- Xác nhận page/incident ID, severity và timestamp.
- Kiểm tra notification attempt, delivery receipt và trạng thái integration.
- Kiểm tra primary có trong roster tại thời điểm đó không.
- Xác định page bị pending, failed hay đã gửi nhưng chưa ACK.

### Bước 2: Chuyển cấp theo policy

- Kích hoạt secondary sau thời gian chờ quy định.
- Dùng SMS/cuộc gọi nếu push hoặc chat không được xác nhận.
- Gọi incident commander/manager theo severity.
- Ghi lại từng lần thử, người nhận và kết quả.

### Bước 3: Kích hoạt fallback nếu không có người nhận

- Gọi fallback roster hoặc operations duty manager.
- Mở major incident nếu severity và impact yêu cầu.
- Dùng hotline/bridge độc lập nếu paging platform gặp lỗi.
- Thông báo service owner và các team liên quan theo policy.
- Tiếp tục kiểm tra các kênh dự phòng đến khi có người nhận trách nhiệm.

### Bước 4: Bảo đảm incident có owner

Người đầu tiên nhận trách nhiệm phải ghi ACK, xác nhận role và cập nhật incident timeline. Nếu họ không phải chuyên gia phù hợp, họ vẫn giữ vai trò điều phối ban đầu cho đến khi specialist nhận chuyển giao.

### Bước 5: Hậu kiểm

Sau incident, xác định nguyên nhân không ACK:

- Lịch trực thiếu hoặc sai.
- Người trực không nhận được thông báo.
- Kênh notification lỗi.
- Alert bị route sai hoặc thiếu severity.
- Người nhận không có quyền hoặc thiết bị cần thiết.
- Page thiếu ngữ cảnh hoặc không có hành động.
- Workload on-call quá cao.

Tạo action item có owner và deadline. Nếu no-ack là sự kiện lặp lại, xem xét thay đổi policy, coverage hoặc hệ thống paging thay vì chỉ nhắc nhở cá nhân.

## Diễn tập tình huống no-ack và paging outage

Trước khi bàn giao production, hãy thử các tình huống:

| Tình huống | Kết quả mong đợi |
|---|---|
| Primary ACK đúng hạn | Incident được gán owner và escalation dừng |
| Primary không ACK | Secondary được page đúng thời điểm |
| Primary ACK sau khi secondary đã nhận | Không tạo hai owner mâu thuẫn; ownership được xác nhận |
| Secondary cũng không ACK | Manager/incident commander được gọi |
| Roster không có primary | Coverage gap được phát hiện trước ca trực hoặc fallback kích hoạt |
| Push notification lỗi | Kênh SMS/voice được dùng theo policy |
| Paging provider outage | Kênh ngoài băng hoạt động |
| Người ACK không đủ quyền/chuyên môn | Gọi specialist và chuyển giao có xác nhận |
| Người nhận rời ca giữa incident | Handover có ACK và timeline |
| SEV-1 đồng thời nhiều service | Incident command phân bổ người và tránh một người bị quá tải |
| Page bị duplicate | Deduplication không làm mất incident gốc hoặc escalation |
| Incident resolved nhưng alert vẫn firing | Người trực xác minh trạng thái và xử lý alert rule, không đóng mù quáng |

Diễn tập phải đo thực tế thời gian từ page đến ACK và first response, kiểm tra log, route, fallback contact và người nhận. Chỉ đọc tài liệu hoặc xem cấu hình không chứng minh đường liên lạc hoạt động.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Severity model gắn với business impact và quy tắc page/ticket.
- ACK, first response, mitigation và resolution được định nghĩa riêng.
- Mục tiêu phản hồi theo severity có owner và được thống nhất.
- On-call roster có primary, secondary, timezone và coverage liên tục.
- Lịch trực có người thay thế cho nghỉ phép, ngày lễ và coverage gap.
- Escalation policy có timer, thứ tự, kênh và người nhận rõ ràng.
- Quy trình khi không có người nhận ở mọi tuyến được mô tả.
- Fallback contact/bridge độc lập với paging platform chính.
- Paging integration có heartbeat, delivery monitoring và alert khi lỗi.
- Page chứa impact, SLI/SLO, dashboard, runbook, owner và incident ID.
- ACK không tự động resolve incident; ownership transfer có xác nhận.
- Handover giữa ca trực được diễn tập và có audit trail.
- Quyền, thiết bị, MFA, VPN và công cụ của người trực đã được xác minh.
- Kết quả diễn tập primary no-ack, secondary no-ack và paging outage.
- Dashboard đo TTA, first response, mitigation, no-ack, escalation và coverage gap.
- Workload trực được theo dõi để phát hiện quá tải và rủi ro fatigue.
- Ngoại lệ coverage có approver, thời hạn và biện pháp bù trừ.

Nếu một page critical có thể dừng ở hộp thư hoặc push notification mà không có escalation, hoặc không có người dự phòng khi primary không ACK, quy trình on-call chưa đủ tin cậy để bàn giao. ORR cần ghi rõ khoảng trống, phạm vi dịch vụ bị ảnh hưởng và điều kiện phải hoàn tất trước khi go-live.

## Những sai lầm thường gặp

- **Coi notification là ACK:** hệ thống đã gửi nhưng chưa có người nhận trách nhiệm.
- **Coi ACK là resolution:** người trực xác nhận nhưng dịch vụ vẫn đang lỗi.
- **Một SLA cho mọi severity:** cảnh báo ít quan trọng chiếm cùng nguồn lực với incident critical.
- **Không định nghĩa mốc bắt đầu:** số liệu phản hồi không nhất quán giữa các team.
- **Chỉ có primary:** người đó nghỉ hoặc không phản hồi thì page bị bỏ lỡ.
- **Secondary không được kiểm thử:** có tên trong lịch nhưng không nhận được page.
- **Escalation chỉ bằng email:** kênh không phù hợp cho incident cần phản hồi nhanh.
- **Không có fallback ngoài băng:** paging platform lỗi kéo theo toàn bộ liên lạc lỗi.
- **Lịch trực có khoảng trống:** không ai chịu trách nhiệm trong một khung giờ.
- **Handover không ACK:** incident bị bỏ giữa hai ca.
- **ACK không gắn owner:** nhiều người tưởng người khác đang xử lý.
- **Chỉ đo TTA trung bình:** che giấu các trường hợp phản hồi rất chậm.
- **Không theo dõi fatigue:** page dày đặc làm giảm khả năng phản hồi và tăng sai sót.
- **Escalation không có người nhận cuối:** quy trình chuyển cấp nhưng vẫn có thể kết thúc ở một group không ai trực.

## Duy trì lịch trực và chính sách phản hồi sau go-live

Service owner chịu trách nhiệm về coverage và mục tiêu phản hồi; on-call coordinator duy trì roster, swap và handover; SRE/operations duy trì paging integration, escalation và dashboard; incident commander điều phối incident lớn; engineering manager bảo đảm có nguồn lực và fallback; business/support owner xác nhận mức độ ưu tiên và kênh thông báo khi khách hàng bị ảnh hưởng.

Rà soát lịch khi thay đổi nhân sự, team, múi giờ, ngày lễ hoặc kiến trúc service. Kiểm tra lại escalation khi thêm dependency, đổi severity, thay paging provider hoặc thay kênh liên lạc. Sau mỗi no-ack hoặc paging outage, kiểm tra delivery, roster, quyền và fallback; không chỉ đóng ticket sau khi gọi được người trực.

Định kỳ thực hiện test page có kiểm soát để xác minh primary, secondary, escalation contact và kênh dự phòng. Ghi nhận người nhận, thời gian ACK và kết quả. Cập nhật số liên lạc ở nơi có kiểm soát truy cập và có bản dự phòng phù hợp. Không để thông tin liên lạc cá nhân được sao chép tùy tiện vào tài liệu công khai.

Xác định thời gian phản hồi cùng cách xử lý khi không có người nhận giúp bảo đảm cảnh báo cần hành động không bị dừng ở bước gửi thông báo. Khi severity gắn với impact, ACK và response được đo riêng, roster có coverage liên tục, escalation tự động và fallback đã diễn tập, tổ chức có bằng chứng rõ ràng về khả năng hỗ trợ dịch vụ production trong Operational Readiness Review.
