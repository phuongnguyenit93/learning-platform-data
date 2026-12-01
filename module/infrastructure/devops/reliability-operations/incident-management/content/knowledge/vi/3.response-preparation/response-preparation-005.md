# Chuẩn bị danh bạ, lịch trực và tuyến chuyển cấp

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Lúc 02:17, tỷ lệ giao dịch thanh toán thất bại tăng cao. Cảnh báo đã phát nhưng không ai xác nhận: lịch trực trỏ đến một nhân sự đã chuyển nhóm, đường liên hệ dự phòng nằm trong tài liệu cũ, còn người quản lý không biết ai có quyền rollback. Đội vận hành mất thêm nhiều phút tìm người trước khi có thể đánh giá ảnh hưởng, tổ chức Incident Command và giảm thiểu sự cố. Một hệ thống giám sát tốt vẫn có thể thất bại trong ứng phó nếu **không gọi đúng người, đúng lúc, bằng kênh hoạt động được**.

Chuẩn bị danh bạ, lịch trực và tuyến chuyển cấp (escalation) là công việc thiết kế **đường đi từ tín hiệu sự cố tới con người có khả năng hành động**. Nó gồm định danh dịch vụ và đội sở hữu, dữ liệu liên hệ đáng tin cậy, lịch trực đã xác nhận, quy tắc gọi chính/dự phòng, cơ chế chuyển giao ca, đường huy động Incident Commander (IC) và phương án khi hệ thống liên lạc bị lỗi. Những đường đi đó cần được kiểm thử như một thành phần của năng lực khôi phục dịch vụ.

Sau bài học, người học có thể:

1. Phân biệt **danh bạ vận hành**, **lịch trực**, **tuyến cảnh báo**, **chuyển cấp chức năng** và **chuyển cấp quản lý**.
2. Thiết kế bản ghi liên hệ liên kết mã dịch vụ, đội chịu trách nhiệm, vai trò trực, kênh liên lạc và quyền thao tác.
3. Tạo lịch trực có người chính, người dự phòng, quy tắc thay ca và kiểm soát các khoảng trống ngoài giờ.
4. Xây dựng chuỗi chuyển cấp khi không xác nhận cảnh báo, thiếu chuyên môn, sự cố lan rộng hoặc cần quyết định vượt quyền.
5. Kết nối việc gọi người với phân cấp severity, Incident Command, điều tra, giảm thiểu, truyền thông và xác nhận khôi phục.
6. Kiểm tra tính khả dụng và an toàn của danh bạ/lịch trực qua diễn tập, số đo và postmortem không đổ lỗi.

## 1. Năm đối tượng thường bị nhầm với nhau

| Đối tượng | Trả lời câu hỏi | Ví dụ | Điều không nên suy diễn |
| --- | --- | --- | --- |
| **Danh bạ vận hành (operational directory)** | Nhóm/vai trò nào chịu trách nhiệm và tìm ở đâu? | Dịch vụ Checkout thuộc đội Commerce Reliability; link kênh trực và runbook | Tên người trong danh bạ không cho biết ai đang trực lúc này |
| **Lịch trực (on-call schedule/rotation)** | Ai đang gánh ca trực theo thời gian? | Tuyến Commerce Primary trực từ 08:00 ngày này đến 08:00 ngày sau | Có tên trên lịch chưa chắc đã nhận được cuộc gọi |
| **Tuyến cảnh báo (paging route)** | Cảnh báo sẽ được gửi tới lịch trực/kênh nào? | Alert service_id=checkout-api → commerce-primary | Gửi thành công tới công cụ không đồng nghĩa con người đã xác nhận |
| **Chính sách chuyển cấp (escalation policy)** | Khi điều kiện nào xảy ra, gọi ai tiếp và khi nào? | Sau 5 phút chưa nhận → Commerce Backup; sau 10 phút → duty coordinator | Chuyển cấp không nhất thiết là đổi người sở hữu lâu dài |
| **Chuyển giao (handoff)** | Khi đổi ca hoặc đổi đội, ai đã tiếp nhận trách nhiệm? | Người trực mới xác nhận đã nhận các incident đang mở | Gắn tên người mới vào ticket không đồng nghĩa họ đã biết bối cảnh |

Nên dùng các thuật ngữ thống nhất trong toàn đội:

- **Primary on-call:** Người/tuyến nhận trang báo động đầu tiên cho một phạm vi được xác định.
- **Secondary/backup on-call:** Người/tuyến có thể nhận thay khi primary không phản hồi, không đủ quyền hoặc cần hỗ trợ.
- **Acknowledgement (ACK):** Người được gọi xác nhận đã **nhận trách nhiệm xem xét cảnh báo**; ACK không có nghĩa lỗi đã được xử lý.
- **Engagement:** Người được gọi thực sự tham gia điều tra/hành động, có quyền và công cụ cần thiết.
- **Functional escalation:** Huy động đội có chuyên môn hoặc quyền thao tác phù hợp, ví dụ từ Checkout sang đội cơ sở dữ liệu.
- **Hierarchical/management escalation:** Huy động người có thẩm quyền điều phối, cấp nguồn lực hoặc phê duyệt, ví dụ duty manager.
- **Incident declaration:** Quyết định kích hoạt quy trình điều phối sự cố theo chính sách; có thể xảy ra trước khi biết nguyên nhân.
- **Incident Commander:** Người điều phối mục tiêu khôi phục và các vai trò trong incident, không mặc nhiên là chuyên gia sâu nhất của mọi dịch vụ.

**Sở hữu vận hành** là trách nhiệm ổn định của một nhóm đối với dịch vụ; **người trực** thay đổi theo ca. Danh bạ phải giúp tìm tuyến on-call đang hiệu lực, thay vì sao chép danh sách số điện thoại cá nhân vào nhiều tài liệu tĩnh.

## 2. Xác định đường đi từ dịch vụ đến người có thể hành động

### 2.1. Bắt đầu từ mã dịch vụ, không bắt đầu từ danh sách nhân sự

Với mỗi dịch vụ production, đội cần trả lời được:

1. **service_id** là gì và dùng thống nhất trên alert, metric, log, trace và service catalog chưa?
2. **Đội sở hữu vận hành chính** nào chịu trách nhiệm bảo đảm có người tiếp nhận?
3. **Lịch trực chính** và **lịch dự phòng** là những tuyến nào trong công cụ on-call?
4. Hệ thống có được hỗ trợ **24/7** hay trong khung giờ đã thỏa thuận? Ngoài giờ làm việc, sự cố khẩn đi theo tuyến nào?
5. Những nhóm nào phải tham gia với các loại lỗi chuyên biệt: database, network, identity, security, vendor, dữ liệu thanh toán?
6. Ai có quyền **rollback, failover, tạm ngừng một phương thức thanh toán hoặc phê duyệt thay đổi rủi ro cao**?
7. Khi dịch vụ không có owner rõ ràng hoặc tuyến trực không hoạt động, cơ chế phân xử và tiếp nhận tạm thời là gì?

Việc gán **một owner vận hành chính** giúp tránh cảnh “mọi người đều thấy cảnh báo nhưng không ai chịu trách nhiệm”. Với incident có nhiều dịch vụ, mỗi đội tiếp tục chịu trách nhiệm phần mình; IC điều phối các nhóm cùng hướng tới khôi phục trải nghiệm người dùng.

### 2.2. Sơ đồ chuỗi liên kết

~~~mermaid
flowchart LR
    ALERT["Alert / phản ánh người dùng"] --> LABEL["service_id + environment + region"]
    LABEL --> CATALOG["Hồ sơ dịch vụ"]
    CATALOG --> ROUTE["Tuyến cảnh báo"]
    ROUTE --> PRIMARY["Lịch trực chính"]
    PRIMARY --> BACKUP["Lịch trực dự phòng nếu cần"]
    BACKUP --> DUTY["Điều phối viên / quản lý trực"]
    CATALOG --> RUNBOOK["Runbook, dashboard, quyền thao tác"]
    CATALOG --> DEP["Phụ thuộc và đội chuyên môn"]
    DEP --> EXPERT["Tuyến trực đội hỗ trợ"]
    DUTY --> IC["Incident Commander khi cần"]
~~~

Mỗi khối phải dẫn đến **nguồn đang hoạt động**. Link on-call cần mở ra ca trực hiện thời, không trỏ vào ảnh chụp lịch tuần trước. Tuyến hỗ trợ theo phụ thuộc cần được xác nhận giữa hai đội để tránh chuyển cảnh báo sang nhóm không nhận trách nhiệm.

### 2.3. Định nghĩa phạm vi trách nhiệm của từng loại đầu mối

| Đầu mối | Khi nào huy động? | Trách nhiệm cần rõ |
| --- | --- | --- |
| **Service primary** | Khi có cảnh báo hoặc phản ánh liên quan dịch vụ | ACK, xác minh ảnh hưởng, bắt đầu runbook, quyết định có cần tuyên bố incident |
| **Service backup** | Primary không ACK; không đủ khả năng xử lý; cần làm song song | Tiếp nhận chính thức hoặc hỗ trợ, kiểm tra tình trạng và nối tiếp timeline |
| **Domain SME / đội phụ thuộc** | Có tín hiệu hoặc giả thuyết cần chuyên môn sâu | Xác minh phần thuộc miền chuyên môn, đề xuất giảm thiểu trong quyền hạn |
| **Duty coordinator/manager** | Không có người nhận, thiếu nguồn lực, tranh chấp trách nhiệm hoặc cần quyền quản lý | Huy động người, giải quyết tắc nghẽn và bảo đảm có owner tiếp tục |
| **IC/on-call IC** | Major incident hoặc sự cố cần điều phối theo chính sách | Duy trì nhận thức tình huống, phân công, phân cấp, lịch cập nhật, chuyển giao điều phối |
| **Communications lead** | Có yêu cầu thông tin nội bộ rộng hoặc bên ngoài | Tập hợp dữ kiện đã xác minh; cập nhật theo lịch và quyền phê duyệt |
| **Security/privacy/legal** | Có dấu hiệu xâm phạm, dữ liệu nhạy cảm hoặc nghĩa vụ chuyên trách | Xử lý theo quy trình riêng, phối hợp với IC và bảo toàn bằng chứng |
| **Vendor liaison** | Phụ thuộc ngoài tổ chức có thể ảnh hưởng dịch vụ | Mở ticket khẩn, cung cấp thông tin kỹ thuật cần thiết, theo dõi phản hồi và phương án thay thế |

Một người có thể kiêm nhiều vai trò trong sự cố nhỏ. Khi sự cố lan rộng, nên **tách người điều phối khỏi người thao tác chính** để không làm gián đoạn phân tích và khôi phục.

## 3. Thiết kế danh bạ vận hành có thể tra cứu

### 3.1. Các trường tối thiểu

| Nhóm dữ liệu | Trường gợi ý | Mục đích |
| --- | --- | --- |
| Nhận diện | **service_id**, tên hiển thị, environment, mô tả | Tìm đúng dịch vụ từ cảnh báo |
| Chủ sở hữu | **operational_owner_team**, đội hỗ trợ, người duy trì bản ghi | Gắn trách nhiệm dài hạn |
| Tiếp nhận khẩn | **primary_route**, **backup_route**, coverage, link lịch trực | Gọi được người ở ca hiện tại |
| Chuyển cấp | Quy tắc không ACK, tuyến cấp tiếp, người chịu trách nhiệm khi không có owner | Tránh cảnh báo rơi vào khoảng trống |
| Incident Command | Link tuyến IC, điều kiện kích hoạt, communications route | Huy động điều phối khi có major incident |
| Tác nghiệp | Runbook, dashboard, log/trace, quyền thao tác cần có | Giúp người nhận cảnh báo bắt đầu xử lý |
| Phụ thuộc | Service IDs, owner các nền tảng dùng chung, vendor liaison | Gọi thêm đội phù hợp khi điều tra |
| Quản trị | Nguồn dữ liệu chuẩn, trạng thái, thời điểm xác minh, người xác nhận | Biết bản ghi có tin cậy không |

Đối với mỗi vai trò hoặc nhóm, nên có **tên nhóm thống nhất, phạm vi nhiệm vụ, tuyến liên hệ khẩn chính/dự phòng, kênh cộng tác và đường tìm người đang trực**. Với bên ngoài, thêm **mã hợp đồng/tài khoản hỗ trợ được quản lý an toàn**, mức hỗ trợ và giờ tiếp nhận; không để số hợp đồng hoặc thông tin bí mật ở bản công khai.

### 3.2. Ví dụ bản ghi danh bạ

Đây là dữ liệu **giả định** để minh họa cấu trúc; URI và tuyến trực phải được thay bằng nguồn thật khi triển khai.

~~~yaml
service_id: checkout-api
display_name: Checkout API
environment: production
criticality: C1
operational_owner_team: commerce-reliability
directory_maintainer: commerce-reliability

coverage:
  critical_incidents: 24x7
  routine_requests: business-hours
  timezone: Asia/Ho_Chi_Minh

contact_routes:
  primary_oncall: commerce/checkout-primary
  backup_oncall: commerce/checkout-secondary
  no_response_escalation: engineering/duty-coordinator
  incident_commander: incident-command/duty
  communications: incident-comms/duty

dependencies:
  - service_id: payment-adapter
    owner_team: payments-reliability
    oncall_route: payments/primary
  - service_id: order-database
    owner_team: data-platform
    oncall_route: data-platform/primary

resources:
  runbook: docs://runbooks/checkout-api
  service_dashboard: observability://services/checkout-api
  dependency_map: catalog://services/checkout-api/dependencies
  security_reporting: security://incident-intake

metadata:
  verified_at: "2026-11-20"
  verified_by_team: commerce-reliability
  lifecycle: active
~~~

**Điểm quan trọng:** Trường **primary_oncall** là ID của tuyến lịch trực, không phải tên người trực ở ngày viết tài liệu. Tên và số liên lạc cá nhân nên được quản lý trong hệ thống paging có phân quyền. Liên kết **verified_at** cho biết khi nào metadata được rà soát; nó không thay thế việc truy vấn **lịch hiện tại**.

### 3.3. Một nguồn chuẩn cho từng loại dữ liệu

Có thể tổ chức như sau:

- **Service catalog** là nguồn chuẩn cho service_id, đội sở hữu, phạm vi vận hành và liên kết.
- **Hệ thống on-call** là nguồn chuẩn cho người đang trực, lịch thay ca, ACK và chuyển cấp tự động.
- **Hệ thống IAM** là nguồn chuẩn cho quyền thao tác và nhóm truy cập.
- **Runbook repository** là nguồn chuẩn cho thao tác giảm thiểu và kiểm tra khôi phục.
- **Incident tracker** là nguồn chuẩn cho IC của incident đang mở, timeline, quyết định và người nhận đầu việc.

Nếu dữ liệu được đồng bộ qua API hoặc cấu hình, cần thiết kế phát hiện **ID không còn tồn tại, route không có người trực, owner không còn thuộc tổ chức và link lỗi**. Tránh sao chép tên/số điện thoại từ hệ thống on-call sang Markdown vì dễ sai khi đổi ca hoặc đổi nhân sự.

## 4. Thiết kế lịch trực khả thi

### 4.1. Lịch trực là một cam kết vận hành

Một lịch trực cần rõ **thời gian phủ, người chịu trách nhiệm, khả năng phản hồi, phương thức gọi, thời gian thay ca, dự phòng và quyền thao tác**. Lịch tạo ra trên phần mềm nhưng người nhận chưa được đào tạo, không có quyền xem dashboard hoặc không được trang bị kênh nhận cảnh báo thì chưa thể coi là sẵn sàng.

Cần quyết định trước:

| Quyết định | Câu hỏi kiểm tra | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Giờ trực** | 24/7, giờ hành chính hay chỉ khẩn ngoài giờ? | Người dùng tưởng có hỗ trợ nhưng không ai nhận |
| **Thời lượng ca** | Ca theo ngày/tuần có phù hợp tải cảnh báo và thời gian nghỉ? | Mệt mỏi, chậm phản hồi hoặc thao tác sai |
| **Thời gian chuẩn** | Dùng múi giờ IANA và thời điểm tuyệt đối nào khi đổi ca? | Nhầm giờ khi đội ở nhiều quốc gia hoặc có DST |
| **Người dự phòng** | Ai thực sự có khả năng nhận thay và có độc lập với primary không? | Hai tuyến cùng tới một người không khả dụng |
| **Đổi ca** | Khi nào người mới xác nhận đã nhận và đọc công việc đang mở? | Incident rơi giữa hai ca |
| **Vắng mặt** | Nghỉ phép/ốm đột xuất, lịch đổi khẩn được phê duyệt ra sao? | Trực “trên giấy” nhưng không gọi được |
| **Quyền thực hiện** | Người trực có thể xem log, rollback hoặc gọi ai có quyền? | ACK nhưng không giảm được tác động |
| **Độ bền thiết bị/kênh** | Điện thoại, push, voice/SMS, mạng và pin có dự phòng? | Công cụ báo “đã gửi” nhưng người trực không biết |

Một đội làm việc nhiều múi giờ có thể dùng **follow-the-sun** (bàn giao giữa các khu vực theo giờ hoạt động). Khi đó càng phải xác định điểm giao ca bằng **timestamp có múi giờ**, trạng thái incident chưa đóng và người nhận trách nhiệm thực tế. Không dùng tên giờ mơ hồ như “8 giờ sáng” nếu đội phân tán.

### 4.2. Primary, secondary và vai trò dự phòng phải độc lập

Ví dụ một lịch trực giả định theo giờ Việt Nam:

| Khoảng thời gian | Primary | Secondary | Điều kiện chuyển giao |
| --- | --- | --- | --- |
| Thứ Hai 08:00 → Thứ Ba 08:00 | Người trực A | Người trực B | Người B xác nhận sẵn sàng làm dự phòng |
| Thứ Ba 08:00 → Thứ Tư 08:00 | Người trực C | Người trực D | A bàn giao những việc đang mở cho C |
| Thứ Tư 08:00 → Thứ Năm 08:00 | Người trực B | Người trực A | Hệ thống cập nhật theo lịch, kiểm tra tránh trùng ca |

Các tên chỉ là ký hiệu minh họa. Trong cấu hình thực, **secondary không nên phụ thuộc cùng một điểm lỗi** với primary, chẳng hạn cùng thiết bị duy nhất, cùng tài khoản bị khóa hoặc cùng đường liên lạc không có dự phòng. Nên tránh phân công một người đồng thời là primary và secondary của cùng tuyến nếu mục tiêu là độc lập khi không phản hồi.

Lịch cũng phải có quy tắc cho **ngày lễ, nghỉ đột xuất, hội nghị, người mới vào đội, số lượng sự cố cao** và thời điểm đội thiếu nhân sự. Khi không đủ người đảm bảo 24/7, cần thay đổi cam kết hỗ trợ hoặc bổ sung năng lực thật; không tự ghi 24/7 nếu không thể thực hiện.

### 4.3. Bàn giao ca có xác nhận

Một bàn giao tối thiểu trả lời:

1. Ai là primary và backup của ca mới, bắt đầu/kết thúc lúc nào?
2. Có incident nào đang mở, **severity**, IC, người giữ vai trò kỹ thuật và liên kết timeline là gì?
3. Biện pháp nào đang được áp dụng: rollback, tắt feature, giới hạn traffic, failover; rủi ro và điều kiện hoàn tác?
4. Có cảnh báo đã ACK nhưng chưa giải quyết, queue backlog, giao dịch pending, thay đổi cần giám sát không?
5. Những hệ thống nào đang có maintenance, thay đổi lớn hoặc vendor đang gặp vấn đề?
6. Ai nhận trách nhiệm tiếp theo; đã xác nhận bằng kênh nào và vào thời điểm nào?

**Không để incident chỉ sống trong trí nhớ người kết thúc ca.** Nếu vẫn trong giai đoạn khẩn, IC cần quyết định lịch bàn giao điều phối và đầu mối kỹ thuật; các vai trò phải được **người mới xác nhận**. Khi người mới chưa xác nhận, người cũ hoặc tuyến dự phòng được định nghĩa vẫn giữ trách nhiệm theo chính sách.

### 4.4. Tải công việc, nghỉ ngơi và chất lượng trực

Chất lượng lịch trực bị ảnh hưởng bởi số lần bị đánh thức, cảnh báo trùng, công việc ban đêm và tỷ lệ ca phải xử lý thực sự. Nên theo dõi số page trên mỗi ca/người và thời gian hồi phục, dùng tự động hóa để giảm cảnh báo không hành động được, sắp xếp nghỉ bù khi cần và tập huấn người mới trước khi vào lịch trực độc lập.

Đây là **yêu cầu độ tin cậy của hệ thống con người**, không chỉ vấn đề tiện ích nhân sự. Một tuyến có 100% người được gán nhưng bị gọi quá nhiều sẽ khó duy trì phản hồi tốt trong incident thực.

## 5. Xây dựng tuyến chuyển cấp theo điều kiện

### 5.1. Ba lý do chuyển cấp khác nhau

| Tình huống | Loại chuyển cấp | Ví dụ hành động |
| --- | --- | --- |
| **Không ai ACK cảnh báo** | Chuyển cấp vì không phản hồi | Gọi secondary rồi duty coordinator theo timer |
| **Đã ACK nhưng cần chuyên môn/quyền khác** | Chuyển cấp chức năng | Gọi data-platform để kiểm tra database; security cho nghi lộ dữ liệu |
| **Sự cố lớn, cần nguồn lực/quyết định và truyền thông** | Chuyển cấp điều phối/quản lý | Tuyên bố incident, huy động IC, communications và chủ sở hữu nghiệp vụ |

Không dùng một chuỗi “đợi 5 phút rồi gọi cấp trên” cho tất cả trường hợp. Khi ảnh hưởng lớn hoặc nghi mất dữ liệu, **phải gọi ngay những vai trò bắt buộc**, kể cả khi primary đã ACK. Ngược lại, nếu primary đã nhận và đang xử lý trong phạm vi quyền thì không nhất thiết tiếp tục gọi mọi cấp chỉ vì bộ đếm thời gian đã chạy.

### 5.2. Quy trình chuyển cấp khi không ACK

Ví dụ minh họa cho một dịch vụ yêu cầu ứng phó 24/7:

| Thời điểm tính từ cảnh báo | Điều kiện | Tuyến gọi | Trạng thái kỳ vọng |
| --- | --- | --- | --- |
| **T+0** | Cảnh báo đã qua phân tuyến | Primary on-call | Người trực nhận và xác minh |
| **T+5 phút** | Chưa có **ACK hợp lệ** | Secondary on-call; giữ liên kết cùng incident | Có người dự phòng nhận trách nhiệm |
| **T+10 phút** | Vẫn chưa có người nhận | Duty coordinator/manager, có thể dùng kênh gọi khác | Huy động người có khả năng xử lý |
| **Ngay khi phát hiện ảnh hưởng nghiêm trọng** | Trigger major incident hoặc rủi ro đặc biệt | Kích hoạt IC và các tuyến chuyên trách **song song**, theo chính sách | Điều phối nhiều đội không phụ thuộc ACK của một tuyến |

Các mốc **5/10 phút chỉ là ví dụ thiết kế**, phải điều chỉnh theo loại dịch vụ, severity, thời gian chịu tác động, khả năng thực tế của đội và cam kết hỗ trợ. Có thể dùng nhịp khác cho cảnh báo không khẩn. Tránh timer không rõ điểm bắt đầu: cần quy định tính từ **lúc công cụ nhận alert, lúc gửi page hay lúc bắt đầu ảnh hưởng**; các mốc này không đồng nhất.

### 5.3. ACK đúng nghĩa là gì?

Một **ACK có ích** xác nhận người trực đã thấy tín hiệu, hiểu phạm vi và sẽ bắt đầu xử lý hoặc chủ động chuyển giao. Nó không đồng nghĩa:

- Dịch vụ đã phục hồi;
- Đã xác định root cause;
- Người ACK có đủ quyền thực hiện mọi biện pháp;
- Không cần IC hoặc đội hỗ trợ;
- Có thể đóng ticket hoặc tắt alert.

Quy trình cần phân biệt trạng thái **delivered**, **ACK**, **engaged**, **mitigated** và **resolved**. Một cảnh báo được ACK nhưng không có tiến triển, người nhận mất liên lạc hoặc đã vượt khả năng kỹ thuật cần được **chuyển cấp theo điều kiện tiến độ**, thay vì để hệ thống coi như “đã giải quyết”.

Ví dụ: primary ACK lúc 02:19, nhưng sau 10 phút vẫn không thể xem Order Database do thiếu quyền. Người trực phải gọi tuyến data-platform và cập nhật IC; **không chờ cảnh báo tự chuyển cấp vì ACK đã xảy ra**.

### 5.4. Cây quyết định chuyển cấp

~~~mermaid
flowchart TD
    S["Cảnh báo có service_id, environment, impact"] --> P["Gọi primary theo tuyến trực hiện tại"]
    P --> A{"Có người ACK và nhận việc?"}
    A -->|"Không, quá ngưỡng"| B["Gọi secondary"]
    B --> C{"Đã có người nhận?"}
    C -->|"Không"| D["Duty coordinator và kênh liên lạc dự phòng"]
    C -->|"Có"| E["Xác minh ảnh hưởng và khả năng xử lý"]
    A -->|"Có"| E
    E --> F{"Có trigger major incident / rủi ro lớn?"}
    F -->|"Có"| G["Tuyên bố incident, huy động IC và vai trò cần thiết"]
    F -->|"Không"| H["Owner điều tra theo runbook, tiếp tục theo dõi"]
    E --> I{"Thiếu chuyên môn, quyền hoặc phụ thuộc lỗi?"}
    I -->|"Có"| J["Chuyển cấp chức năng sang đúng owner"]
    I -->|"Không"| K["Tiếp tục xử lý trong phạm vi được phép"]
    D --> M["Duty coordinator huy động người tiếp nhận; xác nhận bàn giao"]
    M --> E
    J --> K
~~~

Lưu ý: Sơ đồ chỉ minh họa các **đường ra quyết định**; thực tế việc đánh giá ảnh hưởng, paging phụ thuộc và kích hoạt IC có thể diễn ra **song song**. Không yêu cầu đợi cho hết chuỗi no-ACK mới kiểm tra severity.

### 5.5. Không để sự cố bị đẩy qua lại giữa các đội

Nếu Checkout bị lỗi vì Payment Adapter, đội Checkout vẫn là đầu mối chịu trách nhiệm theo dõi **hành trình checkout** cho tới khi có chuyển giao được xác nhận. Đội Payment chịu trách nhiệm phục hồi phần adapter. IC (khi có) điều phối cả hai và ghi rõ:

- ai đang giữ vai trò technical lead cho vấn đề nào;
- ai có quyền quyết định biện pháp giảm thiểu;
- ai theo dõi tác động người dùng và dữ liệu;
- thời điểm và nội dung bên nhận mới **đã xác nhận**.

Không gắn trạng thái “assigned to Team B” rồi tự coi trách nhiệm Team A đã chấm dứt. Việc chuyển giao phải bảo đảm **không có khoảng trống trách nhiệm**.

## 6. Gắn tuyến liên hệ với severity và Incident Command

Severity đánh giá **ảnh hưởng thực tế của incident**, không đồng nhất với độ trọng yếu của dịch vụ. Chính sách tổ chức cần chỉ rõ tổ hợp tuyến gọi theo mức ảnh hưởng. Ví dụ:

| Bối cảnh | Điều phối | Tuyến gọi cần cân nhắc | Cách duy trì liên lạc |
| --- | --- | --- | --- |
| Cảnh báo có thể xử lý trong một đội, ảnh hưởng hạn chế | Service on-call | Primary, backup nếu không ACK | Ticket và kênh đội |
| Incident cần hai hoặc nhiều đội phối hợp | IC hoặc người điều phối được chỉ định | Primary dịch vụ bị ảnh hưởng, đội phụ thuộc, IC | Kênh incident chung và timeline |
| Gián đoạn hành trình cốt lõi diện rộng | Major incident command | IC, technical leads, communications, owner nghiệp vụ, các đội phụ thuộc | Nhịp cập nhật rõ, thông tin về impact và khôi phục |
| Nghi rủi ro bảo mật hoặc dữ liệu | Điều phối theo chính sách dịch vụ và quy trình chuyên trách | Security/privacy/data owner, IC nếu cần, pháp lý theo quy định | Kênh phân quyền phù hợp và bảo toàn bằng chứng |
| Sự cố vendor | Service on-call và vendor liaison, IC nếu ảnh hưởng lớn | Vendor support theo hợp đồng, owner nội bộ và đội giảm thiểu | Cập nhật theo cả nguồn vendor và tín hiệu của hệ thống mình |

**Không để công cụ paging tự quyết định severity chỉ từ tên alert.** Có thể dùng nhãn alert để chọn route ban đầu, nhưng việc tuyên bố và cập nhật mức nghiêm trọng phải dựa trên tác động người dùng, dữ liệu, phạm vi và chính sách.

### 6.1. Tuyến Incident Commander cũng cần lịch trực

Không chỉ các dịch vụ kỹ thuật mới cần on-call. Nếu tổ chức sử dụng major incident process, cần quy định:

- Ai là **IC chính/dự phòng** theo giờ hỗ trợ và cách gọi khi chưa có IC?
- Ai có quyền **khởi tạo incident** khi IC chưa phản hồi?
- Khi IC phải rời ca, ai nhận lại kênh, tình trạng, severity và những quyết định đang chờ?
- Nếu IC kiêm người kỹ thuật lúc đầu, khi nào phải **chuyển vai trò kỹ thuật** để tập trung điều phối?
- Khi nào cần mời Communications Lead, Customer Support, Product/Business Owner và các nhóm chuyên trách?

Quy trình không nên khiến đội phải chờ IC xuất hiện mới được **thực hiện biện pháp giảm ảnh hưởng an toàn đã được ủy quyền**. Người phát hiện có quyền kích hoạt theo chính sách; IC bổ sung năng lực điều phối khi được huy động.

## 7. Chính sách chuyển cấp trong tài liệu cấu trúc

Ví dụ dưới là **schema YAML minh họa**, không phải định dạng tự động được một nền tảng paging cụ thể hỗ trợ. Tuyến, timer và timezone phải ánh xạ/kiểm thử trong công cụ thật.

~~~yaml
policy_id: checkout-production-page
service_id: checkout-api
environment: production
owner_team: commerce-reliability
coverage: 24x7
timezone: Asia/Ho_Chi_Minh

routes:
  primary: commerce/checkout-primary
  secondary: commerce/checkout-secondary
  duty_coordinator: engineering/duty-coordinator
  incident_commander: incident-command/duty
  payments_specialist: payments/primary
  data_specialist: data-platform/primary

acknowledgement:
  ack_required: true
  ack_meaning: accepted_for_triage_not_resolved
  notify_secondary_after_minutes_without_ack: 5
  notify_duty_after_minutes_without_ack: 10
  preserve_original_incident_reference: true

immediate_parallel_escalation:
  on_credible_major_impact:
    - incident-command/duty
    - incident-comms/duty
  on_suspected_payment_data_inconsistency:
    - payments/primary
    - data-platform/primary
  on_suspected_security_or_privacy_issue:
    - security/incident-intake

handoff:
  require_acceptance_by_next_responder: true
  include_active_incidents: true
  include_mitigations_and_pending_work: true

fallback:
  if_paging_unavailable:
    use: approved-emergency-contact-procedure
    owner: engineering/duty-coordinator

references:
  service_catalog: catalog://services/checkout-api
  runbook: docs://runbooks/checkout-api/high-error-rate
  dependency_map: catalog://services/checkout-api/dependencies
  recovery_check: docs://runbooks/checkout-api/verify

review:
  on_schedule_change: true
  on_team_transfer: true
  after_misrouted_incident: true
  verified_at: "2026-11-20"
~~~

### 7.1. Khi chuyển cấu hình sang công cụ paging

Công cụ on-call khác nhau có thể hỗ trợ số tầng chuyển cấp, chu kỳ lặp, đồng thời gọi nhiều người, lịch override, ACK timeout và cơ chế de-dup khác nhau. Người cấu hình cần kiểm tra:

1. Route có tồn tại và được gắn với đúng lịch đang có người trực?
2. Đồng hồ chuyển cấp bắt đầu từ lúc nào và có dừng khi ACK không?
3. Nếu primary và secondary cùng là một người vào một ca, hệ thống xử lý ra sao?
4. Khi người trực bị vô hiệu hóa tài khoản hoặc nghỉ phép, route thay thế có hoạt động không?
5. Cảnh báo có thể được tạo trùng bởi nhiều nguồn; chúng có tạo hàng chục cuộc gọi không?
6. Ai có quyền chỉnh sửa policy, lịch và override; thay đổi có audit trail không?
7. Hệ thống có ghi rõ **đã gửi, đã giao, đã ACK, đã chuyển cấp, đã đóng** để kiểm chứng không?
8. Nếu hệ thống paging/SSO gặp sự cố, ai mở được danh bạ khẩn và có đường gọi ngoài hệ thống đó?

Những thông tin này phải được **kiểm thử bằng sự kiện giả lập có kiểm soát**, không chỉ xác nhận rằng cấu hình trông hợp lý trong giao diện.

## 8. Bản đồ chuyển cấp theo loại sự cố

Không phải tất cả page đều đi tới cùng một nhóm. Để giảm thời gian điều tra, chuẩn bị bảng định tuyến theo loại triệu chứng cùng với service ID:

| Tín hiệu | Người nhận đầu | Đội/đầu mối bổ sung có thể cần | Lưu ý |
| --- | --- | --- | --- |
| 5xx cao tại Checkout | Checkout primary | Payment, Identity, data-platform theo telemetry | Không mặc định lỗi do một dependency |
| Database commit lỗi hoặc replication lag | Owner dịch vụ bị ảnh hưởng | Database/data-platform primary | Xác định dữ liệu và quyền failover trước khi hành động |
| DNS/TLS/network lỗi nhiều dịch vụ | Owner các dịch vụ bị ảnh hưởng | Network/platform primary, IC khi phạm vi lớn | Có thể là một điểm lỗi dùng chung |
| Queue age vượt hạn nghiệp vụ | Owner của hành trình | Messaging/worker on-call | Phân biệt “API đã nhận” với “tác vụ hoàn tất” |
| Lỗi xác thực hoặc phân quyền | Service owner | Identity/platform; security nếu có dấu hiệu sai quyền | Không vô hiệu hóa kiểm soát truy cập tùy tiện |
| Nghi mất/sai dữ liệu, thanh toán trùng | Service owner | Data owner, payments, security/privacy khi phù hợp | Bảo toàn dữ kiện, đối soát trước khi retry |
| Vendor báo gián đoạn | Owner dịch vụ tích hợp | Vendor liaison, owner hành trình, IC nếu impact lớn | Đo ảnh hưởng người dùng của hệ thống mình |
| Không có người nhận hoặc tranh chấp owner | Người phát hiện ban đầu | Duty coordinator/manager | Giữ trách nhiệm cho tới khi có người nhận chính thức |

Nên liên kết bảng với **bản đồ phụ thuộc** và hồ sơ vận hành, vì khi kiến trúc thay đổi thì loại sự cố và đội chuyên môn cũng thay đổi. Không biến bảng này thành danh sách các cá nhân cố định.

## 9. Tích hợp danh bạ, lịch trực và phân tuyến cảnh báo

### 9.1. Nhãn cảnh báo đủ để tìm owner

Một cảnh báo nên cung cấp ít nhất:

~~~yaml
# Du lieu minh hoa cua mot alert
alertname: CheckoutJourneySuccessLow
service_id: checkout-api
environment: production
region: ap-southeast-1
journey_id: paid-checkout
impact_hint: user-journey-failure
owner_team: commerce-reliability
oncall_route_ref: commerce/checkout-primary
runbook_ref: docs://runbooks/checkout-api/high-error-rate
dashboard_ref: observability://services/checkout-api
~~~

Các trường **impact_hint** hoặc alert severity chỉ hỗ trợ định tuyến, **không tự thay quyết định severity của incident**. Đường dẫn là ví dụ; cần thay bằng URL hệ thống thật có quyền phù hợp.

Không nên phân tuyến một cảnh báo quan trọng dựa **duy nhất** vào tên host hoặc pod có thể đổi khi deploy. Nếu thiếu service_id, phải có quy tắc alias hoặc người chịu trách nhiệm tiếp nhận tạm thời, rồi sửa nguồn metadata.

### 9.2. Giảm cảnh báo lặp nhưng không che mất sự cố

Nhiều tín hiệu có thể đến từ một lỗi chung: Checkout timeout làm API 5xx, latency tăng, queue chậm và database connection bão hòa. Nếu mỗi alert gọi độc lập vào các nhóm khác nhau, đội có thể mất thời gian nhận hàng chục cuộc gọi.

Công cụ nên hỗ trợ:

- **Grouping/deduplication:** Gộp các alert có liên quan theo service, environment và dấu hiệu có ý nghĩa, giữ một incident reference.
- **Inhibition/suppression có kiểm soát:** Tắt cảnh báo phụ khi đã biết nguồn lỗi; không tắt chỉ số kết quả người dùng khiến incident bị bỏ sót.
- **Rate limiting:** Tránh trang báo động lặp vô hạn, nhưng giữ đường gọi cho tình huống quan trọng mới hoặc mức ảnh hưởng tăng.
- **Maintenance windows:** Chỉ tắt những cảnh báo được phê duyệt trong bảo trì, có phạm vi và thời điểm kết thúc.
- **Acknowledgement state:** Khi người nhận ACK, các bước no-ACK tạm dừng theo chính sách nhưng đường gọi hỗ trợ/IC vẫn sẵn có.
- **Audit:** Ghi tuyến, thời gian gửi, người ACK, chuyển cấp và tình trạng sau đó.

**Không tắt page chỉ để dashboard sạch.** Nếu một cảnh báo liên tục không hành động được, đó là vấn đề cần sửa rule, threshold, runbook hoặc quyền hạn, và nên được phân tích sau sự cố.

### 9.3. Khi người nhận không đủ quyền hoặc không thể vào công cụ

Ví dụ một người trực ACK cảnh báo nhưng không mở được database dashboard vì phân quyền đã thay. Chính sách cần hướng dẫn họ:

1. Ghi nhận blocker và ảnh hưởng, không tự xin/chia sẻ mật khẩu qua chat.
2. Gọi owner hạ tầng hoặc tuyến cấp quyền khẩn đã phê duyệt.
3. Nếu cần, kích hoạt cơ chế **break-glass** có kiểm toán và phạm vi tối thiểu.
4. Thông báo IC về tác động của việc thiếu quyền lên thời gian khôi phục.
5. Sau incident, sửa quyền hoặc runbook để tránh lặp lại.

**ACK nhưng không thể hành động** là một lỗi sẵn sàng ứng phó cần đo lường.

## 10. Liên hệ với nhà cung cấp và các đội ngoài tổ chức

Phụ thuộc vào hệ thống bên thứ ba không làm mất trách nhiệm nội bộ. Đối với mỗi vendor quan trọng, danh bạ nên xác định:

| Nội dung | Yêu cầu tối thiểu |
| --- | --- |
| **Owner nội bộ** | Người/đội chịu trách nhiệm theo dõi impact và liên hệ vendor |
| **Phạm vi dịch vụ** | Endpoint, sản phẩm, region và hành trình sử dụng |
| **Kênh hỗ trợ** | Portal, hotline/ticket khẩn, giờ hỗ trợ, chính sách quyền truy cập |
| **Mức dịch vụ** | Cam kết hỗ trợ theo hợp đồng, thời gian phản hồi và giới hạn thực tế |
| **Thông tin cần cung cấp** | Incident ID, timestamp có timezone, request IDs đã loại dữ liệu nhạy cảm, lỗi, impact |
| **Liên hệ dự phòng** | Kênh khác khi portal/SSO của vendor lỗi |
| **Phương án giảm ảnh hưởng** | Provider dự phòng, degrade an toàn, rollback cấu hình, ngừng tính năng |
| **Người quyết định** | Ai được phép chuyển vendor hoặc thay đổi tuyến giao dịch có rủi ro |

Không nhầm **thời gian vendor xác nhận ticket** với **thời gian khôi phục dịch vụ của mình**. Trong incident thanh toán, vendor có thể trả lời “đang điều tra” nhưng người trực vẫn cần xác định tác động thực tế, hướng dẫn khách hàng và quản lý giao dịch pending. Khi liên hệ vendor, cung cấp dữ liệu đủ phân tích nhưng tránh đưa thông tin tài khoản/thẻ hoặc bí mật vào hệ thống hỗ trợ thiếu bảo đảm.

### 10.1. Khi cần nhiều bên tham gia

Nếu payment provider có dấu hiệu lỗi đồng thời Order Database commit chậm, IC có thể phân công:

- Commerce on-call đo ảnh hưởng hành trình trả trước;
- Payments on-call điều tra adapter và phối hợp với vendor;
- Data-platform kiểm tra commit, replication và tính nhất quán;
- Communications cập nhật CS/khách hàng theo dữ kiện;
- Scribe ghi timeline, người nhận từng action và kết quả.

Danh bạ phải tìm được **cả nhóm** và **tuyến đang trực** cho từng vai trò. Việc có tên một chuyên gia trong wiki không đảm bảo họ được quyền hoặc sẵn sàng tham gia ngoài giờ.

## 11. Kênh thông tin trong khi incident diễn ra

**Kênh paging** dùng để đánh thức và xác nhận có người nhận việc. **Kênh điều phối incident** dùng để chia sẻ dữ kiện, quyết định, nhiệm vụ và timeline. **Kênh truyền thông bên ngoài** dùng để cập nhật người dùng/đối tác theo quyền phê duyệt. Không sử dụng một chat nhóm duy nhất thay thế cả ba chức năng.

### 11.1. Quy ước các kênh

| Kênh | Mục đích | Bằng chứng cần giữ |
| --- | --- | --- |
| On-call/pager | Gửi alert, ACK, chuyển cấp tự động | Alert ID, thời điểm phát, route, ACK và escalation |
| Incident bridge/chat | IC điều phối, phân công, công bố kết quả điều tra | Ai làm gì, lúc nào, giả thuyết và quyết định |
| Incident tracker/timeline | Nguồn ghi nhận chính thức của sự cố | First impact, detected, declared, mitigation, recovered, closed |
| Dashboard/runbook | Dữ kiện kỹ thuật và hướng dẫn thao tác | URL, thời điểm dữ liệu, trạng thái sau thay đổi |
| Status page/khách hàng | Thông tin đã xác minh cho bên ngoài | Bản cập nhật, thời gian, người phê duyệt, lịch tiếp |

Chính sách nên yêu cầu mọi cuộc gọi chuyển cấp có **đầu mối nhận trách nhiệm** và một ghi chú ngắn trong incident tracker; không để quyết định quan trọng chỉ nằm trong cuộc gọi riêng.

### 11.2. Hệ thống liên lạc cũng có thể hỏng

Giả sử hệ thống SSO không hoạt động: on-call không mở được lịch trực, chat và wiki đều yêu cầu đăng nhập SSO. Nếu không có phương án dự phòng, sự cố identity đồng thời làm tê liệt ứng phó.

Giải pháp được kiểm soát có thể gồm:

1. Một **bản danh bạ khẩn tối thiểu** hoặc tuyến gọi dự phòng có phân quyền, chỉ chứa những thông tin thiết yếu và cơ chế cập nhật rõ.
2. Đường truy cập **break-glass** đã được chấp thuận, xác thực/kiểm toán độc lập phù hợp mức rủi ro.
3. Một kênh liên lạc thay thế không cùng điểm lỗi với kênh chính, được thử định kỳ.
4. Quy tắc sử dụng bản dự phòng khi nguồn chuẩn không truy cập được và cách **đối chiếu lại** sau khi khôi phục.
5. Người có thẩm quyền kích hoạt đường dự phòng được ghi trong chính sách.

**Không** công bố toàn bộ số điện thoại cá nhân, mật khẩu khẩn hoặc khóa truy cập trong trang wiki mở rộng để có “backup”. Khả năng truy cập khẩn phải cân bằng **tính sẵn sàng, kiểm soát quyền, bảo mật và dấu vết sử dụng**.

## 12. Bảo vệ danh bạ và thông tin cá nhân

Danh bạ ứng phó có thể chứa dữ liệu nhạy cảm như số điện thoại, thông tin ca trực, vị trí liên hệ và tên người có quyền quản trị hạ tầng. Dữ liệu này phải được xử lý theo chính sách bảo vệ thông tin của tổ chức.

**Nguyên tắc quản trị:**

- Chỉ lưu trường **thật sự cần** để gọi người và xác định vai trò; bản công khai nên ưu tiên **tên đội, route ID và link**.
- Lưu số liên hệ cá nhân trong **hệ thống on-call/IAM có phân quyền**, không sao chép vào tài liệu chia sẻ rộng.
- Phân quyền theo nhu cầu công việc, có **audit log** cho thay đổi và truy cập nhạy cảm.
- Có quy trình **thu hồi và cập nhật** khi nhân sự chuyển đội, nghỉ việc, mất thiết bị hoặc đổi liên hệ.
- Không đưa mật khẩu, token, khóa API, số thẻ hay dữ liệu cá nhân của khách hàng vào route, message template hoặc runbook công khai.
- Chính sách lưu giữ/đồng bộ danh bạ phải phù hợp quy định nội bộ và pháp luật áp dụng.
- Phân biệt **contact để hỗ trợ thông thường** với **emergency paging**; không biến danh bạ thành phương tiện gọi người bất kỳ lúc nào ngoài phạm vi cam kết.

Chất lượng phân tuyến phụ thuộc dữ liệu chuẩn xác, nhưng việc phơi bày quá nhiều thông tin cá nhân cũng tạo rủi ro. Thiết kế tốt dùng **định danh vai trò và route**, chỉ giải quyết thành cá nhân ở hệ thống có quyền phù hợp.

## 13. Kiểm thử tuyến liên hệ trước khi có sự cố thật

Không nên đợi incident production đầu tiên mới biết rằng secondary route đã rỗng hoặc số điện thoại không nhận cuộc gọi. Kiểm thử có thể theo nhiều cấp:

| Cấp kiểm thử | Mục tiêu | Cách thực hiện |
| --- | --- | --- |
| **Kiểm tra dữ liệu tĩnh** | service_id có route, owner, link đúng; không có lịch rỗng | Validation định kỳ giữa catalog và công cụ on-call |
| **Kiểm tra quy tắc lịch** | Ca phủ thời gian hỗ trợ; primary và backup có người khác nhau khi cần | Kiểm tra overlap, holiday, override, timezone |
| **Thử thông báo có kiểm soát** | Người đang trực thật sự nhận và ACK qua kênh quy định | Page test đã lên lịch, có nhãn TEST, tránh gây báo động giả |
| **Kiểm tra no-ACK** | Khi không ACK, hệ thống chuyển cấp đúng người/đúng thời hạn | Diễn tập trong lịch được phê duyệt hoặc môi trường thử |
| **Kiểm tra chức năng** | Người ACK mở được dashboard, log, runbook, quyền cần thiết | Tabletop hoặc thao tác kiểm tra an toàn |
| **Kiểm tra thay ca** | Incident và công việc pending không mất khi rotate | Diễn tập handoff có người nhận xác nhận |
| **Kiểm tra mất liên lạc** | Khi paging, chat hoặc SSO hỏng, có tuyến thay thế | Game day có kiểm soát với quy tắc break-glass |
| **Kiểm tra major incident** | IC/communications và owner phụ thuộc được gọi song song | Tabletop nhiều đội theo kịch bản severity cao |

### 13.1. Quy trình một lần diễn tập no-ACK

1. Đặt thời gian, người quan sát và thông báo trước cho đội có liên quan, trừ khi tổ chức đã có **diễn tập bất ngờ được phê duyệt**.
2. Gửi alert giả lập đến một route thử nghiệm có logic tương đương production.
3. Ghi timestamp phát cảnh báo, thời điểm hệ thống gửi trang báo động và người nhận.
4. Mô phỏng không ACK theo kịch bản, kiểm tra hệ thống gọi secondary rồi duty coordinator.
5. Người tiếp nhận mở hồ sơ dịch vụ, dashboard và runbook thử; kiểm tra quyền, link và cách báo lại.
6. Kiểm tra trường hợp primary đã ACK nhưng cần **functional escalation** sang đội phụ thuộc.
7. Dừng diễn tập, xác nhận không để lại cảnh báo giả hoặc ticket mở gây nhầm lẫn; lưu kết quả.
8. Giao các hành động cải tiến có owner/hạn, sau đó chạy lại đúng nhánh đã thất bại.

**Không** thực hiện việc cố ý bỏ qua page production ngoài lịch diễn tập đã được chấp thuận. Kiểm thử phải tránh khiến người trực bị bỏ lỡ sự cố thật.

### 13.2. Kiểm thử các tình huống biên

Nên đưa vào kế hoạch thử các trường hợp:

- chuyển ca đúng thời điểm alert mới phát;
- người trực nghỉ đột xuất hoặc thay lịch sát giờ;
- secondary trùng người với primary;
- ngày lễ hoặc timezone có chuyển giờ mùa hè nếu đội toàn cầu;
- một người trực nhiều tuyến cùng lúc trong sự cố diện rộng;
- incident đã ACK nhưng người nhận hết ca hoặc mất kết nối;
- kênh chính được báo gửi thành công nhưng thiết bị không nhận;
- tài khoản on-call/SSO bị vô hiệu hóa;
- route không có owner do thay đổi tổ chức;
- vendor portal không truy cập được và cần đường gọi dự phòng;
- paging storm khi một phụ thuộc chung hỏng;
- IC đang tham gia một incident khác hoặc không có khả năng tiếp nhận.

Các tình huống này phát hiện **điểm lỗi tổ chức** mà chỉ nhìn vào số lượng lịch trực không thấy được.

## 14. Số đo để quản trị hiệu quả liên hệ và chuyển cấp

| Chỉ số | Cách định nghĩa tham khảo | Cách sử dụng |
| --- | --- | --- |
| **Độ phủ owner** | Số dịch vụ production có owner đã xác nhận / tổng dịch vụ production | Phát hiện dịch vụ bị bỏ rơi |
| **Độ phủ trực chính/dự phòng** | Số dịch vụ thuộc phạm vi cần trực có hai route hợp lệ / tổng dịch vụ cần trực | Phát hiện khoảng trống trước incident |
| **Lịch có người thực tế** | Tỷ lệ cửa sổ hỗ trợ có primary và backup sẵn sàng | Đánh giá chất lượng rotation, kể cả ngày nghỉ |
| **Tỷ lệ page nhận được** | Page có bằng chứng được chuyển tới người theo kênh quy định / tổng page hợp lệ | Phát hiện vấn đề nhà cung cấp paging/thiết bị |
| **Tỷ lệ ACK đúng ngưỡng** | Page được người có trách nhiệm ACK trong mục tiêu / tổng page cần ACK | Kiểm tra khả năng phản hồi |
| **Thời gian tới ACK** | ACK at – Page sent at, báo cáo phân vị và theo severity | Phân biệt delay do route, ca trực và kênh |
| **Thời gian tới tham gia xử lý** | Engaged at – Page sent at | Đo khoảng trễ sau ACK do thiếu quyền hoặc bối cảnh |
| **Tỷ lệ chuyển cấp đúng tuyến** | Lần chuyển cấp tới đúng đội/nhóm theo chính sách / tổng lần chuyển cấp | Tìm metadata và route sai |
| **Số lần không có owner/không người nhận** | Incident phải tìm người thủ công hoặc bị đẩy qua lại | Ưu tiên bổ sung owner, chính sách giao nhận |
| **Tỷ lệ handoff có xác nhận** | Ca/incident cần bàn giao có người nhận và nội dung đầy đủ / tổng lần cần bàn giao | Phát hiện rủi ro mất thông tin giữa ca |
| **Độ mới danh bạ** | Bản ghi còn trong hạn kiểm chứng; link/route còn hoạt động | Duy trì dữ liệu, tránh lệ thuộc trí nhớ |

Nên phân tích **theo dịch vụ, loại cảnh báo, khung giờ và severity**; không so sánh một sự cố rất lớn với cảnh báo thông thường mà bỏ bối cảnh. Mục tiêu cuối không phải “ACK nhanh bằng mọi giá” mà là **gọi đúng người, bắt đầu xử lý có hiệu quả và giảm ảnh hưởng người dùng**. Nếu ACK nhanh nhưng không có quyền thao tác, nên tập trung cải thiện access và runbook.

**Không dùng KPI làm cơ chế quy lỗi cá nhân.** Trong postmortem, đặt câu hỏi: lịch có khoảng trống không, điện thoại có nhận page không, policy có chuyển cấp không, quyền có bị thiếu không? Hành động cải tiến tập trung vào hệ thống và điều kiện làm việc.

## 15. Tình huống thực tế: Sự cố thanh toán lúc 02:17

### 15.1. Bối cảnh

Nền tảng có **Checkout API**, **Payment Adapter**, **Order Database** và **Notification Worker**. Checkout thuộc Commerce Reliability, Payment Adapter thuộc Payments, dữ liệu đơn thuộc Data Platform. Tại production, từ 02:17:

- Tỷ lệ hoàn tất đơn trả trước giảm từ 98% xuống 71% ở một region.
- Payment Adapter timeout tăng nhưng chưa xác định nguyên nhân.
- Bộ phận hỗ trợ nhận phản ánh người dùng đã bị trừ tiền nhưng chưa thấy mã đơn.
- Primary của Commerce không ACK vì thiết bị không nhận page.
- Secondary có quyền rollback Checkout nhưng không có quyền thay cấu hình Payment Adapter.

### 15.2. Các mốc ứng phó minh họa

| Thời điểm | Hệ thống/người thực hiện | Cách chính sách vận hành |
| --- | --- | --- |
| **02:17** | Alert theo journey và service_id kích hoạt Commerce primary | Cảnh báo có impact, environment, dashboard và runbook |
| **02:22** | Hết ngưỡng no-ACK giả định 5 phút | Secondary nhận page thay, ACK và mở incident record |
| **02:24** | Secondary xác minh giao dịch đang bị ảnh hưởng | Có dấu hiệu rủi ro dữ liệu nên tuyên bố incident, không cần biết root cause |
| **02:25** | Duty IC được gọi, Payments và Data Platform được gọi song song | Chuyển cấp điều phối và chức năng theo hậu quả, không chỉ theo no-ACK |
| **02:29** | Payments kiểm tra provider; Data Platform kiểm tra commit và pending transaction | Phân công theo thẩm quyền, giữ một timeline |
| **02:34** | Technical leads đánh giá rollback/chuyển provider theo runbook | Tránh retry thanh toán khi trạng thái chưa rõ; xác định cách kiểm tra |
| **02:43** | Biện pháp giảm thiểu có hiệu quả, tỷ lệ hoàn tất đơn mới cải thiện | Thông báo “đang khôi phục”, tiếp tục đối soát giao dịch cũ |
| **03:05** | Kiểm thử end-to-end và kiểm tra dữ liệu/backlog | Xác định phạm vi đã phục hồi, hạ mức/đóng theo chính sách |
| **Sau incident** | Các owner rà soát tuyến trực, thiết bị và runbook | Sửa lỗi hệ thống liên lạc; postmortem không đổ lỗi |

Mọi thời điểm chỉ dùng cho bài tập, **không phải mục tiêu SLA chung**. Severity phải được quyết định theo ảnh hưởng và rủi ro thực tế. Việc primary không ACK cho thấy cần kiểm tra cả **đường giao tin, cấu hình thiết bị và phương án secondary**, không đơn giản quy lỗi con người.

### 15.3. Điều gì sẽ xảy ra nếu ACK bị hiểu sai?

Giả sử secondary ACK lúc 02:22 rồi phát hiện chưa có quyền xem hệ thống thanh toán. Nếu công cụ ngừng chuyển cấp ngay sau ACK, sự cố có thể đứng yên. Quy trình đúng là secondary **giữ vai trò điều phối ban đầu**, ghi blocker và gọi Payments; khi IC vào cuộc, người trực bàn giao tình hình và tiếp tục theo dõi Checkout. **Không bỏ trách nhiệm trước khi người nhận mới xác nhận.**

### 15.4. Truyền thông trong tình huống này

Một cập nhật ban đầu có thể là:

> Từ khoảng 02:17, một phần khách hàng dùng thanh toán trả trước tại region bị ảnh hưởng có thể chưa hoàn tất đặt hàng. Nhóm ứng phó đang kiểm tra trạng thái giao dịch và các phụ thuộc thanh toán; chưa xác nhận nguyên nhân. Khách hàng có giao dịch chưa rõ kết quả không nên tự lặp lại thanh toán trước khi kiểm tra trạng thái. Chúng tôi sẽ cập nhật tiếp theo lịch đã công bố.

Thông tin phải do vai trò truyền thông phù hợp duyệt và gửi qua kênh chính thức. Người trực cung cấp dữ kiện; **IC và Communications** thống nhất cách cập nhật. Không công bố danh bạ riêng, thông tin nhạy cảm hoặc kết luận chưa có bằng chứng.

### 15.5. Từ liên hệ tới khôi phục

Danh bạ và lịch trực chỉ là **điểm đầu**. Sau khi huy động đúng người, đội phải:

1. Xác minh ảnh hưởng bằng tỷ lệ hoàn tất checkout và phản ánh người dùng.
2. Đánh giá severity, mở Incident Command nếu phù hợp.
3. Điều tra dựa trên trace, metric, log và đồ thị phụ thuộc.
4. Giảm thiểu bằng phương án an toàn, có quyền phê duyệt và điều kiện rollback.
5. Xác nhận **hành trình thanh toán** thành công, không có thu tiền trùng, xử lý giao dịch pending và backlog.
6. Ghi những điểm sai của phân tuyến/lịch trực trong postmortem và sửa runbook, alert, rota.

Một tuyến trực đạt mục tiêu kỹ thuật chỉ khi giúp **người có khả năng hành động tham gia kịp thời vào quá trình khôi phục**, không chỉ làm đủ bước gửi thông báo.

## 16. Quy trình xây dựng từ con số không

### Bước 1 — Lấy danh sách dịch vụ và rủi ro

Từ danh mục dịch vụ production, liệt kê các dịch vụ cần trực khẩn, hành trình trọng yếu, vùng triển khai và phụ thuộc quan trọng. Phân biệt dịch vụ cần 24/7 với dịch vụ hỗ trợ theo giờ hành chính; làm rõ trường hợp ngoại lệ.

**Đầu ra:** Tập dịch vụ có coverage cần thiết, service_id và owner đã xác nhận.

### Bước 2 — Chuẩn hóa đầu mối theo vai trò

Gán mỗi dịch vụ một owner vận hành chính và route primary/backup; chỉ ra chuyên môn bắt buộc, tuyến duty coordinator, IC, communications và các tuyến bảo mật/dữ liệu. Không dùng tên cá nhân làm owner duy nhất.

**Đầu ra:** Danh bạ vai trò có nguồn chuẩn và link truy cập.

### Bước 3 — Thiết kế ca trực và bàn giao

Chọn mô hình luân phiên, khung giờ hỗ trợ, người dự phòng, nghỉ phép, lịch override và điều kiện xử lý giờ cao điểm. Kiểm tra quyền truy cập, thiết bị và đào tạo người mới. Mô tả bàn giao incident đang mở.

**Đầu ra:** Lịch có người nhận trách nhiệm thực sự và hướng dẫn handoff.

### Bước 4 — Viết chính sách chuyển cấp

Xác định điều kiện no-ACK, mốc thời gian, cách gọi secondary/manager; điều kiện cần SME, IC, communications hoặc đội chuyên trách **song song**. Làm rõ quyền tuyên bố, cách xử lý khi không rõ owner và trách nhiệm tiếp tục sau ACK.

**Đầu ra:** Escalation policy đã được review với các bên liên quan.

### Bước 5 — Kết nối cảnh báo và tài liệu

Đồng bộ service_id, environment, route với cảnh báo. Từ alert phải mở được hồ sơ dịch vụ, lịch trực, dashboard, runbook và bản đồ phụ thuộc. Kiểm tra de-dup, inhibition và cảnh báo không bị gửi vào route rỗng.

**Đầu ra:** Đường đi alert → đúng người → công cụ xử lý, có kiểm toán.

### Bước 6 — Kiểm tra đường dự phòng và an toàn

Thiết kế cách tiếp nhận khi primary, paging provider, chat, SSO hoặc vendor portal không hoạt động. Kiểm tra quyền sử dụng break-glass và lưu giữ danh bạ tối thiểu theo chính sách bảo vệ thông tin.

**Đầu ra:** Kế hoạch liên lạc khẩn có thể thực thi.

### Bước 7 — Diễn tập và duy trì theo thay đổi

Thực hiện test page, no-ACK, handoff và multi-team incident. Cập nhật rota khi đổi nhân sự, đổi owner, mở vùng mới, đổi vendor hoặc thay dịch vụ. Sau incident, đánh giá đường gọi thực tế và ưu tiên sửa các bước tạo trễ.

**Đầu ra:** Biên bản diễn tập, số đo và action item có owner/hạn.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ lưu số điện thoại của “người giỏi nhất” | Người đó nghỉ phép/chuyển việc, không ai nhận | Gắn owner nhóm và route trực theo ca, backup có năng lực |
| Primary/backup cùng một người | Tầng dự phòng không có giá trị | Kiểm tra lịch tự động, thay người dự phòng độc lập |
| Route không có giờ hỗ trợ hoặc người trực | Page rơi vào khoảng trống | Xác nhận coverage thật và ngoại lệ ngoài giờ |
| Chỉ có group chat để gọi khẩn | Tin nhắn bị bỏ lỡ, không đo được ACK | Dùng hệ thống paging, kênh dự phòng và kiểm thử |
| ACK bị coi là resolved | Cảnh báo bị im lặng khi chưa có ai xử lý | Phân biệt delivered, ACK, engaged, mitigated, resolved |
| No-ACK chuyển cấp nhưng major incident vẫn phải chờ | Chậm huy động IC và đội quan trọng | Tạo trigger gọi song song theo ảnh hưởng/rủi ro |
| Đẩy ticket sang đội khác mà chưa nhận chuyển giao | Tranh chấp ownership, mất thông tin | Yêu cầu bên nhận xác nhận, giữ timeline và owner tạm |
| Cập nhật lịch chỉ trên file tĩnh | Ca thực tế không khớp danh bạ | Dùng nguồn on-call chuẩn và link từ catalog |
| Không kiểm tra quyền, runbook và thiết bị | Người trực nhận được page nhưng không thể hành động | Diễn tập functional access và kênh liên lạc |
| Quá nhiều page vô nghĩa | Mệt mỏi, tăng khả năng bỏ qua page thật | Chỉnh alert theo tác động, de-dup và hậu kiểm |
| Sao chép số cá nhân/secrets vào wiki | Lộ thông tin, dữ liệu lỗi thời | Phân quyền hệ thống liên lạc; tài liệu dùng route ID |
| Không có đường gọi khi SSO/pager lỗi | Sự cố hạ tầng làm tê liệt ứng phó | Break-glass và danh bạ khẩn được kiểm soát, thử định kỳ |

## 18. Bài tập thực hành

**Bối cảnh:** Một nền tảng đặt lịch khám gồm Appointment API, Identity, Slot Database, Payment Adapter và Notification Worker. Appointment API có trực 24/7. Identity do một đội khác sở hữu; Payment Adapter gọi nhà cung cấp ngoài. Cuối tuần có lịch phát hành; ca trực chuyển lúc **08:00 Asia/Ho_Chi_Minh**. Hệ thống đang có các lỗ hổng:

- Appointment primary và secondary vô tình được gán cùng một người tối Thứ Bảy.
- Một kỹ sư đã chuyển nhóm vẫn được liệt kê làm owner của Identity.
- Slot Database chỉ có đầu mối trong giờ hành chính; chưa có tuyến xử lý khẩn ngoài giờ.
- Nhà cung cấp thanh toán có portal hỗ trợ nhưng không có liên hệ dự phòng.
- Tất cả danh bạ và lịch trực chỉ mở được qua SSO nội bộ.
- Sau khi page được ACK, hệ thống tự dừng chuyển cấp dù người trực có thể chưa có quyền thao tác.

**Yêu cầu:**

1. Xác định những lỗ hổng có thể làm **không ai nhận việc**, những lỗ hổng khiến **đã ACK nhưng không xử lý được**, và những điểm gây **mất liên lạc đồng thời**.
2. Tạo danh bạ mẫu cho ba dịch vụ quan trọng nhất; ghi service_id, owner, route chính/dự phòng, khung hỗ trợ và đội cần gọi theo phụ thuộc. Không dùng số điện thoại cá nhân trong bài.
3. Thiết kế một lịch trực có primary và secondary độc lập cho cuối tuần, gồm quyền truy cập và bàn giao lúc 08:00. Diễn đạt cách xử lý nghỉ đột xuất.
4. Vẽ **escalation policy** từ alert tới primary, secondary, duty coordinator; chọn timer **giả định**, giải thích căn cứ chọn timer.
5. Định nghĩa khi nào cần gọi **IC, Security, Data Platform hoặc vendor** ngay, thay vì chờ hết no-ACK timer.
6. Đề xuất cách xử lý nếu SSO không hoạt động lúc incident nghiêm trọng về xác thực; làm rõ phương án break-glass có kiểm toán.
7. Đưa ra một kịch bản **đã ACK nhưng cần chuyển cấp chức năng** và cách bàn giao trách nhiệm qua hai đội.
8. Lập kế hoạch tabletop với các inject: thay ca đúng lúc có alert, primary mất mạng, vendor portal không hoạt động, xuất hiện giao dịch trùng và người được gọi thiếu quyền. Xác định dữ liệu cần ghi.
9. Đề xuất ít nhất năm KPI về độ phủ, ACK, thời gian tham gia xử lý, tuyến gọi đúng, chất lượng handoff và quyền truy cập.
10. Viết hai hành động cải tiến sau diễn tập có **owner, hạn, bằng chứng hoàn thành**, theo tinh thần postmortem không đổ lỗi.

**Gợi ý tự đối chiếu:** Primary trùng secondary là dự phòng không độc lập. Identity owner lỗi thời làm sai định tuyến dù hệ thống paging chạy bình thường. Slot Database thiếu tuyến ngoài giờ có thể cản trở khôi phục Appointment API. Khi SSO lỗi, đường truy cập khẩn phải được chuẩn bị trước. Với giao dịch trùng, huy động đội dữ liệu và thanh toán sớm; không tự retry khi chưa biết trạng thái thật. Một ACK không chứng minh người nhận có quyền và năng lực thao tác.

## 19. Checklist nghiệm thu trước khi đưa vào vận hành

- [ ] Mỗi dịch vụ thuộc phạm vi có **service_id ổn định**, owner vận hành chính đã xác nhận và bản ghi danh bạ dễ tìm.
- [ ] Có **primary, secondary, coverage và tuyến chuyển cấp** được định nghĩa theo vai trò; route không rỗng và không trùng người trái mục đích.
- [ ] Các trường liên hệ khẩn dẫn tới **lịch trực đang hiệu lực**, không chỉ danh sách nhân sự tĩnh.
- [ ] Cửa sổ trực, timezone, ngày nghỉ, ca đổi đột xuất và **quy tắc bàn giao có xác nhận** rõ ràng.
- [ ] Có cơ chế khi **không ACK**, khi **đã ACK nhưng không có tiến triển**, hoặc khi thiếu chuyên môn/quyền thao tác.
- [ ] Có tiêu chí gọi **IC, communications, security/privacy, data owner, đội phụ thuộc và vendor** theo ảnh hưởng/rủi ro.
- [ ] Người trực có link tới **dashboard, log/trace, runbook, bản đồ phụ thuộc và quy trình xác nhận khôi phục**.
- [ ] Nhãn alert phân tuyến theo đúng **service_id, environment và route**; có giảm nhiễu và audit quá trình ACK/chuyển cấp.
- [ ] Có **kênh liên lạc dự phòng** và đường truy cập khẩn được kiểm soát khi SSO, chat hoặc công cụ paging hỏng.
- [ ] Dữ liệu cá nhân, quyền truy cập và các kênh khẩn được quản trị an toàn; không lưu secrets trong danh bạ chia sẻ rộng.
- [ ] Đã kiểm thử **page thật có kiểm soát, no-ACK, lịch thay ca, chuyển cấp chức năng và major incident**.
- [ ] Có phép đo **độ phủ tuyến, thời gian tới ACK, thời gian tham gia, lỗi định tuyến và chất lượng handoff**.
- [ ] Sau thay đổi tổ chức, cấu hình hoặc incident, danh bạ và lịch trực được **cập nhật và xác nhận lại**.
- [ ] Các điểm thiếu được ghi thành hành động cải tiến có **người phụ trách, hạn và phép kiểm tra**, theo tinh thần không đổ lỗi.

**Ghi nhớ:** Kết quả cần đạt không phải chỉ là “có danh bạ và có lịch trực”, mà là **từ một tín hiệu có tác động, có thể gọi được đúng người, có người xác nhận trách nhiệm, có quyền và công cụ để hành động, biết khi nào huy động thêm đội/IC, và bàn giao không mất thông tin**. Kiểm thử chuỗi đó trước incident giúp tổ chức phát hiện, phân cấp, điều phối, giảm thiểu và xác nhận khôi phục nhanh hơn khi hệ thống thật gặp sự cố.
