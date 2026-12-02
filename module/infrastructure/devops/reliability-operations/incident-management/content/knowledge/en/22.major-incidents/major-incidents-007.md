# Điều phối người phụ trách nghiệp vụ, lãnh đạo và nhà cung cấp

Một sự cố tại nền tảng đặt hàng khiến checkout timeout, trạng thái thanh toán cập nhật chậm và một số email xác nhận không đến đúng lúc. Đội kỹ thuật đang điều tra database và payment gateway. Business Owner muốn biết liệu có thể tiếp tục nhận đơn; lãnh đạo cần đánh giá tác động đến doanh thu, khách hàng và nghĩa vụ với đối tác; nhà cung cấp thanh toán báo đang điều tra một vùng; Customer Support cần hướng dẫn trả lời khách hàng. Mỗi bên đều có câu hỏi hợp lý, nhưng họ cần những loại thông tin và quyết định khác nhau.

Nếu IC chỉ gửi một dòng “đang xử lý”, Business Owner không thể chọn workaround, lãnh đạo không thể phân bổ nguồn lực và nhà cung cấp không nhận đủ bằng chứng để escalation. Nếu gửi toàn bộ log kỹ thuật cho mọi người, thông tin nhạy cảm có thể bị lộ và người nhận vẫn không biết cần quyết định điều gì. Nếu từng service owner tự hứa ETA hoặc thông báo nguyên nhân riêng, tổ chức sẽ có nhiều phiên bản sự thật.

Trong major incident, **điều phối stakeholder là một phần của Incident Command**. Incident Commander (IC) giữ bức tranh sự cố, ưu tiên và nhịp phối hợp; Business Owner giải thích hậu quả và giới hạn nghiệp vụ; lãnh đạo quyết định nguồn lực hoặc trade-off ở cấp tổ chức; nhà cung cấp xử lý phần dependency thuộc họ; Communications Lead điều chỉnh thông điệp theo người nhận; Scribe giữ lịch sử và bằng chứng. Các vai trò phối hợp qua một nguồn thông tin chuẩn, với quyền quyết định và giới hạn chia sẻ rõ ràng.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **điều phối người phụ trách nghiệp vụ, lãnh đạo và nhà cung cấp sao cho mỗi bên nhận đúng thông tin, tham gia đúng quyết định và không tạo thêm xung đột trong lúc ứng phó**.

> **Nguyên tắc:** Một incident có thể có nhiều stakeholder nhưng cần **một bức tranh trạng thái được đồng bộ**. Không có nghĩa mọi người cùng một quyền hoặc cùng một kênh. Hãy xác định ai chịu trách nhiệm cung cấp dữ kiện, ai có quyền chấp thuận, ai thực thi, ai cần được biết và thông tin nào không được chia sẻ. Mọi cập nhật cần có phạm vi, thời điểm, mức tin cậy, owner và bước tiếp theo.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Lập bản đồ stakeholder theo vai trò, mức ảnh hưởng, nhu cầu thông tin, quyền quyết định và thời điểm cần tham gia.
2. Phân biệt Incident Commander, Technical Lead, Business/Journey Owner, Executive Sponsor, Crisis Management Team, Communications Lead, Scribe và Vendor Liaison.
3. Xác định ranh giới giữa quyết định kỹ thuật, quyết định nghiệp vụ, quyết định điều hành và quyết định thuộc nhà cung cấp.
4. Thiết kế cơ chế liên lạc để lãnh đạo và Business Owner nhận thông tin hữu ích mà không làm gián đoạn nhóm kỹ thuật.
5. Trình bày tác động nghiệp vụ bằng hành trình, khách hàng, giao dịch, thời gian và mức độ chắc chắn thay vì chỉ đọc số liệu hạ tầng.
6. Đưa ra yêu cầu quyết định có lựa chọn, trade-off, owner, deadline và hậu quả nếu trì hoãn.
7. Phối hợp nhà cung cấp qua incident reference, evidence đã làm sạch, escalation path, quota/SLA và cập nhật có timestamp.
8. Giải quyết khi Business Owner, lãnh đạo và kỹ thuật có ưu tiên khác nhau mà vẫn giữ safety gates và quyền phê duyệt.
9. Quản lý thông tin nhạy cảm, cam kết thương mại, nghĩa vụ pháp lý và thông báo khách hàng theo đúng thẩm quyền.
10. Bàn giao stakeholder actions, quyết định và cam kết đang mở qua các ca trực; đưa bài học vào runbook và diễn tập.

## 2. Nhận diện các nhóm stakeholder trong major incident

Stakeholder không chỉ là người được thêm vào war room. Họ có thể là người bị ảnh hưởng, người sở hữu quy trình, người có quyền quyết định, người cung cấp dependency, người hỗ trợ ứng phó hoặc người phải nhận thông tin theo nghĩa vụ.

### 2.1. Nhóm stakeholder và nhu cầu của họ

| Nhóm | Quan tâm chính | Câu hỏi thường gặp | Đóng góp cần thiết |
| --- | --- | --- | --- |
| **Business/Journey Owner** | Hành trình khách hàng, doanh thu, nghĩa vụ, giới hạn workaround | Khách hàng nào bị ảnh hưởng? Có thể tiếp tục nhận đơn không? | BIA, criticality, business rules, chấp nhận degraded mode |
| **Executive Sponsor/Leadership** | Tác động toàn tổ chức, ưu tiên, nguồn lực, rủi ro chiến lược | Có cần quyết định cấp lãnh đạo? Cần hỗ trợ gì? | Quyết định nguồn lực, trade-off, escalation cấp cao |
| **Crisis Management Team (CMT)** | Khủng hoảng đa bộ phận, pháp lý, uy tín, nhân sự, khách hàng | Tổ chức cần ứng phó ở cấp nào? | Strategic direction và nghĩa vụ tổ chức |
| **Service/Technical Owners** | Tình trạng hệ thống, dependency, phương án khôi phục | Thao tác nào an toàn? Điều kiện gì chưa đạt? | Evidence, options, implementation, verification |
| **Customer Support/Success** | Cách trả lời và xử lý từng trường hợp | Nói gì với khách hàng? Case nào cần escalation? | Ticket patterns, customer signals, approved scripts |
| **Communications/PR** | Thông điệp nhất quán và thời điểm phát hành | Có thể công bố gì? Ai duyệt? | Soạn và điều phối thông tin theo audience |
| **Legal/Privacy/Compliance** | Nghĩa vụ thông báo, dữ liệu, hợp đồng, quy định | Có trigger pháp lý hoặc giới hạn chia sẻ không? | Review theo thẩm quyền và thời hạn |
| **Vendor/Cloud/Provider** | Phần dịch vụ họ vận hành và hỗ trợ | Có incident ID? Scope, timestamp, evidence nào? | Provider telemetry, escalation, mitigation và ETA nếu có căn cứ |
| **Partners/Resellers/Integrators** | Ảnh hưởng tới chuỗi cung ứng hoặc tích hợp | API/contract nào bị ảnh hưởng? Cần workaround gì? | Dependency context, customer coordination |
| **Employees/Operations** | Cách làm việc, quy trình tạm, an toàn và nhiệm vụ | Có thay đổi địa điểm/kênh/quy trình không? | Thực hiện BCP, xử lý yêu cầu, báo tín hiệu |
| **Regulator/Insurer/Auditor** | Nghĩa vụ theo luật, hợp đồng hoặc policy | Sự kiện nào phải báo và trong thời hạn nào? | Tiếp nhận thông tin đúng quy trình, không thay Incident Command |

Không phải mọi nhóm đều cần tham gia mọi sự cố. IC và Communications Lead nên **mời đúng vai trò theo impact, nghĩa vụ và quyết định cần chốt**, không mời toàn bộ danh sách liên hệ chỉ để “mọi người cùng biết”.

### 2.2. Phân biệt người bị ảnh hưởng, người cần biết và người có quyền

Ba khái niệm thường bị trộn:

- **Affected party:** người dùng, khách hàng, nhân viên hoặc đối tác chịu tác động.
- **Informed stakeholder:** cần nhận cập nhật để thực hiện công việc hoặc chuẩn bị phương án.
- **Decision authority:** có quyền phê duyệt/đưa ra quyết định thuộc phạm vi của họ.

Một lãnh đạo cấp cao có thể cần được thông tin nhưng không có quyền phê duyệt data restore. Một Data Owner có thể phê duyệt source of truth nhưng không phải người phát ngôn. Một nhà cung cấp có thể quyết định thao tác trong hệ thống của họ nhưng không có quyền chấp thuận thay đổi production của khách hàng.

### 2.3. Stakeholder map cần tối thiểu những trường nào?

| Trường | Mục đích |
| --- | --- |
| Stakeholder/role | Vai trò hoặc nhóm, tránh phụ thuộc vào một cá nhân |
| Primary/backup contact | Người chính và người thay thế |
| Interest/impact | Điều gì ảnh hưởng đến họ và họ có thể ảnh hưởng ngược lại điều gì |
| Decision rights | Quyết định nào họ được chốt |
| Information need | Loại dữ kiện và mức chi tiết cần nhận |
| Channel | Kênh liên lạc đã được phê duyệt |
| Cadence/trigger | Nhịp định kỳ hoặc sự kiện cần báo ngay |
| Liaison/owner | Ai trong incident chịu trách nhiệm liên hệ |
| Restrictions | NDA, privacy, security, contract, data residency |
| Acknowledgement | Người nhận đã xác nhận, lúc nào, còn yêu cầu gì |

Ví dụ:

~~~yaml
stakeholder_id: STK-BUSINESS-CHECKOUT
role: Checkout Business Owner
primary_contact_role: Duty Business Owner
backup_contact_role: Business Operations Manager
interest:
  - "Checkout completion and customer impact"
  - "Approved degraded-mode options"
decision_rights:
  - "Accept business process workaround within delegated policy"
  - "Escalate customer/commercial impact"
information:
  - "Affected journey, region, customer scope, verified outcomes"
  - "Decision request, trade-off, next update"
channel: "Approved incident stakeholder channel"
cadence: "At command checkpoints and on material impact change"
liaison_role: Business Liaison
restrictions:
  - "No raw payment credentials or unnecessary customer PII"
state: ACK_PENDING
~~~

Đây là ví dụ cấu trúc, không phải danh bạ thật hoặc cấp quyền. Dùng role-based contacts để khi đổi ca, người thay thế vẫn tiếp tục được.

## 3. Phân định vai trò: ai điều phối, ai quyết định, ai cung cấp thông tin?

### 3.1. Incident Commander (IC)

IC chịu trách nhiệm điều phối toàn incident trong phạm vi được giao:

- Duy trì severity, impact, mục tiêu ứng phó và ưu tiên.
- Bảo đảm Technical Lead, Business Owner, Verification, Comms, Scribe và các liaison có đầu mối.
- Yêu cầu quyết định đúng người khi có trade-off, blocker hoặc rủi ro vượt quyền.
- Giữ nhịp command update và escalation.
- Xác nhận các quyết định đã có owner, scope, conditions và verification.
- Điều phối handoff, de-escalation và closure.

IC không cần tự trả lời câu hỏi chuyên môn về database, hợp đồng, bồi thường hay pháp lý. IC cần biết **ai có quyền trả lời và khi nào cần họ**.

### 3.2. Business/Journey Owner

Business Owner chịu trách nhiệm giải thích hậu quả nghiệp vụ của sự cố và những phương án tổ chức có thể chấp nhận:

- Quy trình/journey nào bị gián đoạn, nhóm khách hàng nào quan trọng?
- Mức dịch vụ tối thiểu và workaround nào được phép?
- Deadline, cutoff, cam kết hoặc hậu quả theo thời gian?
- Có thể tạm dừng nhận đơn, giới hạn payment methods, chuyển kênh hay xử lý thủ công không?
- Dữ liệu nào phải được đối soát trước khi xác nhận hoàn tất?
- Hệ quả của từng lựa chọn đối với khách hàng, vận hành và đối tác?

Business Owner **không tự biến workaround thành thay đổi production** hoặc bỏ qua kiểm soát dữ liệu. Họ đưa ra yêu cầu nghiệp vụ, chấp nhận trade-off trong phạm vi thẩm quyền và phối hợp với Data/Security/Legal khi cần.

### 3.3. Executive Sponsor và lãnh đạo

Lãnh đạo cần được gọi khi quyết định vượt quá thẩm quyền vận hành thường ngày, chẳng hạn:

- Phân bổ nhân lực hoặc chi phí khẩn cấp giữa các đơn vị.
- Chấp nhận gián đoạn kéo dài hoặc giảm cấp dịch vụ có ảnh hưởng lớn.
- Ưu tiên khách hàng/địa bàn/đối tác theo chiến lược và nghĩa vụ.
- Kích hoạt crisis management hoặc BCP/DR theo quyền.
- Quyết định thông điệp/đối ngoại ở cấp tổ chức theo quy trình.
- Điều phối tranh chấp giữa các business units hoặc nhà cung cấp cấp cao.

Lãnh đạo **không cần chỉ đạo từng lệnh kỹ thuật**. Họ cần nhận được decision brief rõ ràng: tác động, lựa chọn, rủi ro, đề xuất, quyền cần chốt và thời điểm cần trả lời.

### 3.4. Vendor Liaison và Service Owner

Vendor Liaison là đầu mối trong tổ chức làm việc với nhà cung cấp. Người này:

- Mở hoặc theo dõi external support case.
- Gửi symptom, scope, UTC window và evidence đã làm sạch.
- Yêu cầu provider xác nhận receipt, incident reference, owner và next update.
- Theo dõi escalation path, support tier, SLA và dependency.
- Chuyển câu trả lời provider vào incident source of truth.
- Phối hợp các cuộc gọi kỹ thuật mà không để vendor tự đưa lệnh cho team nội bộ.

Service Owner vẫn chịu trách nhiệm dịch vụ nội bộ và quyết định trong quyền của mình. Vendor không thay Service Owner hoặc IC.

### 3.5. Communications Lead và Scribe

- **Communications Lead:** chuyển trạng thái đã xác minh thành thông tin phù hợp với từng audience; theo dõi approval, lịch cập nhật, correction và consistency.
- **Scribe:** ghi timeline, evidence, decision, action, unknown, stakeholder commitment, người duyệt và thời điểm.

Không để Communications Lead tự suy ra technical recovery từ một dashboard; không để Scribe thành cổng chặn cảnh báo khẩn. Cả hai hỗ trợ IC giữ một phiên bản trạng thái có thể truy nguyên.

## 4. Ma trận quyền quyết định và RACI tham khảo

RACI giúp làm rõ ai Responsible (thực hiện), Accountable (chịu trách nhiệm cuối), Consulted (được tham vấn), Informed (được thông tin). Trong incident, RACI không thay thế quyền chuyên môn hoặc policy phê duyệt.

| Quyết định/công việc | IC | Technical Lead/Service Owner | Business Owner | Executive/CMT | Vendor Liaison | Comms/Legal |
| --- | --- | --- | --- | --- | --- | --- |
| Khai báo/điều phối major incident | A/R theo policy | C | C | I hoặc C | I | I |
| Xác định kỹ thuật và mitigation | C/A về sequence | A/R | C | I | C | I |
| Chấp nhận workaround nghiệp vụ | C | C | A/R theo quyền | C/A nếu vượt ngưỡng | I | C |
| Phê duyệt data/security action | C về phối hợp | R/C | C | I/C | I | C theo policy |
| Huy động nguồn lực cấp tổ chức | C/R đề xuất | C | C | A/R theo quyền | I | I |
| Mở escalation với provider | A về coordination | C/R kỹ thuật | I/C | C nếu cấp cao | R | I |
| Phát hành thông tin khách hàng | C cung cấp status | C xác minh kỹ thuật | C/A theo nội dung | A nếu policy yêu cầu | C nếu liên quan provider | R/A theo authority |
| Chấp thuận cam kết thương mại/pháp lý | I/C | C | R/C | A theo delegation | C | R/C |
| Xác nhận phục hồi nghiệp vụ | C | R technical evidence | A/R business validation | I | C | I |
| Hạ incident/stand down | A theo policy | C | C/A với BCP | A nếu cấp tổ chức | I | C |

**A/R trong bảng chỉ là ví dụ**. Tổ chức phải thay bằng authority matrix thực. Một hành động có thể có hai loại approval: IC chốt trình tự ứng phó, Data Owner chấp thuận rủi ro dữ liệu, Business Owner chấp thuận degraded mode. Không gộp chúng thành một chữ “approved” không rõ nghĩa.

### 4.1. Ba lớp quyết định

1. **Operational decision:** thứ tự điều tra, phân công, nhịp báo cáo, triệu tập chuyên gia; IC/TL điều phối theo policy.
2. **Domain decision:** dữ liệu, security, thay đổi service, business process, hợp đồng; owner/approver đúng chuyên môn chấp thuận.
3. **Executive/crisis decision:** chi phí, ưu tiên chiến lược, nghĩa vụ, BCP/DR declaration, thông điệp cấp tổ chức; lãnh đạo/CMT theo quyền.

Một yêu cầu vượt quyền cần được **escalate**, không tự chuyển thành quyết định chỉ vì người có chức danh cao nhất đang ở trong cuộc gọi.

## 5. Thiết kế cấu trúc liên lạc và đường báo cáo

### 5.1. Một command channel, các kênh chuyên trách

Cấu trúc tham khảo:

~~~mermaid
flowchart TD
    IC["Incident Commander<br/>incident source of truth"] --> TL["Technical Lead"]
    IC --> BL["Business Liaison / Business Owner"]
    IC --> EL["Executive Liaison"]
    IC --> VL["Vendor Liaison"]
    IC --> CL["Communications Lead"]
    IC --> SC["Scribe"]
    TL --> WS["Service workstreams"]
    BL --> BO["Business Process Owners"]
    EL --> CMT["Executive / Crisis Management"]
    VL --> VP["Provider support / vendor incident team"]
    CL --> AUD["Staff / Support / Customer channels"]
    SC --> LOG["Timeline / Decisions / Actions / Commitments"]
    TL -. "urgent technical risk" .-> IC
    BL -. "business risk/deadline" .-> IC
    VL -. "provider status / escalation" .-> IC
~~~

Sơ đồ thể hiện luồng phối hợp, không yêu cầu mọi người cùng một phòng. Mỗi nhóm chuyên trách có thể làm việc trong channel riêng, nhưng kết quả ảnh hưởng quyết định phải được đưa về nguồn thông tin chuẩn.

### 5.2. Không biến IC thành tổng đài chuyển tiếp

Một thiết kế hiệu quả phân công:

- Technical Lead tổng hợp các workstreams kỹ thuật.
- Business Liaison tổng hợp impact, workaround và quyết định nghiệp vụ.
- Executive Liaison chuẩn bị brief và câu hỏi cần lãnh đạo chốt.
- Vendor Liaison theo external case, SLA, provider updates và escalation.
- Communications Lead quản lý thông điệp.
- Scribe ghi nguồn, timestamp, decisions/actions/commitments.

IC nhận **bản tóm tắt đủ để quyết định**, không phải tất cả raw messages. Tuy vậy, tín hiệu khẩn về data integrity, security, blast radius hoặc hành động gây hại phải có đường escalation trực tiếp tới IC/authority thích hợp, không chờ qua nhiều tầng.

### 5.3. Quy tắc cập nhật trong kênh

- Main incident channel: impact, decisions, actions, risks, blockers, next checkpoint.
- Technical workstream: logs, traces, hypotheses và truy vấn chi tiết.
- Business channel: customer impact, workaround, business deadlines, case handling.
- Vendor channel/bridge: dữ kiện đã làm sạch, external incident ID, yêu cầu kỹ thuật.
- Executive channel: decision brief, risk, resource request, strategic implications.
- Customer/staff channels: nội dung đã duyệt, đúng scope, next update.
- Restricted security/legal channel: dữ liệu chỉ người có quyền cần biết.

Mọi channel phải có **liaison/owner**. Nếu một quyết định được chốt trong cuộc gọi phụ, Scribe hoặc decision owner cập nhật main/source of truth ngay khi có thể.

## 6. Phối hợp với Business Owner: biến tín hiệu kỹ thuật thành tác động nghiệp vụ

### 6.1. Câu hỏi cần hỏi Business Owner

- Hành trình nào bị chặn: đăng nhập, đặt hàng, thanh toán, hoàn tiền, tra cứu, hỗ trợ?
- Có bao nhiêu khách hàng/đơn vị/địa bàn bị ảnh hưởng theo nguồn đã biết?
- Có nhóm khách hàng không có phương án thay thế?
- Có cutoff, lịch giao hàng, settlement window hoặc cam kết hợp đồng?
- Workaround nào đã được thử và được phép?
- Nếu tiếp tục nhận yêu cầu, có nguy cơ tạo trùng/sai dữ liệu?
- Khi nào phải dừng nhận đơn hoặc giới hạn một chức năng?
- Ai chấp thuận rủi ro nghiệp vụ còn lại và cách thông báo?

Business Owner giúp giải thích **hậu quả của thời gian**. Ví dụ, một outage login 15 phút trong giờ thấp điểm có thể khác outage cùng thời lượng ngay trước cutoff thanh toán. Nhưng không dùng ước tính doanh thu để phủ nhận rủi ro data/security.

### 6.2. Business impact statement

Một câu mô tả impact nên nêu:

- Journey/process bị ảnh hưởng.
- Scope: region, customer cohort, product, transaction window.
- Số liệu có numerator/denominator hoặc nguồn tổng hợp.
- Hậu quả thực tế và điều chưa biết.
- Workaround hiện có và giới hạn.
- Deadline/cutoff nếu được xác nhận.
- Owner và thời điểm cập nhật tiếp.

Ví dụ:

> “Trong 10:00–10:10 UTC, checkout tại prod/sg không hoàn tất 180/900 attempts theo business event đã lọc. Các attempt có thể thuộc cùng người dùng và chưa được đối chiếu với payment provider. Business Owner xác nhận chương trình bán hàng còn 40 phút; chưa có workaround thanh toán thay thế được duyệt. Payments Lead đang đối soát pending transactions; quyết định có giới hạn nhận đơn cần chốt trước 10:20 UTC.”

Câu này giúp lãnh đạo hiểu tình hình mà không nhầm attempts thành khách hàng duy nhất hoặc coi payment outcomes đã rõ.

### 6.3. Workaround phải có giới hạn và owner

Business Owner có thể đề xuất:
- Tạm dừng một payment method.
- Chuyển sang hotline hoặc kênh bán khác.
- Tiếp nhận yêu cầu nhưng chưa xác nhận kết quả.
- Chuyển xử lý sang địa điểm/nhóm dự phòng.
- Ưu tiên một loại khách hàng hoặc transaction theo policy.

Mỗi workaround phải có:
- Phạm vi, thời hạn và ai được áp dụng.
- Cách xác minh khách hàng/giao dịch.
- Data handling, access, audit và deduplication.
- Hướng dẫn hiển thị cho khách hàng.
- Cách đối soát khi hệ thống trở lại.
- Điều kiện dừng và người phê duyệt.

Không dùng biểu mẫu thủ công chứa payment credentials hoặc dữ liệu nhạy cảm ngoài hệ thống được phép. Không hứa một giao dịch đã thành công khi chỉ mới nhận yêu cầu.

## 7. Làm việc với lãnh đạo: đưa ra quyết định thay vì chỉ báo cáo trạng thái

### 7.1. Khi nào cần executive escalation?

Escalate khi:
- Nguồn lực/capacity cần huy động vượt quyền của IC.
- Nhiều business units tranh một nguồn lực hoặc thứ tự ưu tiên.
- Tác động đến khách hàng/đối tác lớn hoặc có nghĩa vụ công bố.
- Có nguy cơ vượt MTPD/RTO, cần kích hoạt BCP/DR/Crisis Management.
- Có trade-off chiến lược như dừng bán hàng, chấp nhận degraded mode hoặc tạm ngưng một thị trường.
- Chi phí khẩn cấp hoặc cam kết thương mại vượt delegation.
- Cần điều phối provider executive escalation hoặc đối tác cấp cao.

Không escalate chỉ để lãnh đạo “biết thêm” mọi log. Hãy nói rõ **cần quyết định gì, trước thời điểm nào và hậu quả nếu không có quyết định**.

### 7.2. Executive brief một trang

~~~text
[EXECUTIVE INCIDENT BRIEF]
Incident ID / severity / updated at UTC:
Business services and journeys affected:
Customer/partner impact (scope, source, confidence):
What has been verified:
What remains unknown:
Current mitigation and recovery outlook:
Top risks (data, security, legal, commercial, operational):
Decision required:
  Option A:
  Option B:
  Recommended option:
  Trade-offs / residual risk:
  Required approver:
  Decision deadline and cost of delay:
Resources/support requested:
Next update at UTC:
Incident owner / executive liaison:
~~~

### 7.3. Ví dụ brief có yêu cầu quyết định

> **Tình hình 10:15 UTC:** Checkout tại prod/sg có tỷ lệ không hoàn tất tăng trong cửa sổ đã đo; số liệu chưa được quy đổi thành khách hàng duy nhất. Payment provider P đang điều tra latency, chưa xác nhận root cause. Một phần giao dịch pending đang được Payments đối soát.
>
> **Quyết định cần chốt trước 10:25 UTC:** Có tạm dừng nhận payment method P cho cohort C1 và chuyển một phần traffic sang Q sau khi Payments/Network xác nhận idempotency và capacity hay không?
>
> **Khuyến nghị:** Chuẩn bị phương án chuyển theo từng bước, chỉ thực hiện khi các điều kiện dữ liệu và capacity được xác nhận. Nếu chưa đạt, dùng thông báo/flow degraded đã được duyệt và tiếp tục kiểm tra.
>
> **Trade-off:** Có thể giảm checkout completion ngắn hạn, nhưng tránh chuyển toàn phần sang provider chưa được kiểm chứng.
>
> **Cần hỗ trợ:** Executive Sponsor xác nhận ưu tiên nguồn lực Network/Payments và Business Owner chấp thuận giới hạn nghiệp vụ trong scope được nêu.

Một brief tốt không yêu cầu lãnh đạo chọn giữa hai khẩu hiệu. Nó trình bày các lựa chọn khả thi, điều kiện, người có quyền và thời hạn quyết định.

### 7.4. Nhịp cập nhật cho lãnh đạo

Nhịp cập nhật phụ thuộc tốc độ thay đổi và policy, ví dụ:
- Khi khai báo major incident: gửi brief đầu tiên sau khi có scope và owner sơ bộ.
- Sau mỗi command checkpoint hoặc khi có thay đổi material.
- Ngay khi cần quyết định vượt quyền hoặc xuất hiện rủi ro chiến lược.
- Khi BCP/DR được đề xuất, invoke, chuyển giai đoạn hoặc stand down.
- Khi tác động được xác minh phục hồi hoặc xuất hiện hậu quả mới.

Không gửi báo cáo dày chỉ để chứng minh đang hoạt động. Mỗi bản update cần cho biết **điều gì thay đổi, quyết định nào cần, ai chịu trách nhiệm tiếp theo**.


## 8. Điều phối nhà cung cấp và đối tác trong incident

Nhà cung cấp có thể là cloud provider, payment gateway, DNS/CDN, identity provider, SaaS, telecom, email/SMS provider, data processor hoặc đơn vị vận hành một phần hạ tầng. Một major incident có thể phụ thuộc vào nhiều nhà cung cấp cùng lúc. Nếu mỗi team tự mở ticket và gửi dữ kiện khác nhau, provider khó ghép các triệu chứng; nội bộ lại không biết câu trả lời nào là mới nhất.

### 8.1. Xác định vai trò của nhà cung cấp trong dependency chain

Trước khi gọi provider, làm rõ:

- Dịch vụ/provider cụ thể nào liên quan tới user journey bị ảnh hưởng?
- Đây là direct dependency hay qua reseller/integrator/another provider?
- Scope là region, endpoint, tenant, account, product hay API operation nào?
- Provider chịu trách nhiệm phần nào; phần nào thuộc cấu hình hoặc client của tổ chức?
- Có external incident reference, status page hoặc support case đang mở không?
- Ai là technical contact, account owner, escalation manager và backup?
- Hợp đồng/SLA/support tier có yêu cầu kênh hoặc thông tin nào?
- Dữ liệu nào được phép chia sẻ và qua kênh nào?

Không giả định provider là nguyên nhân chỉ vì request timeout tại endpoint của họ. Client DNS, network egress, credentials, quota, retry policy hoặc downstream integration cũng có thể góp phần.

### 8.2. Một Vendor Liaison, một external case owner

Vendor Liaison chịu trách nhiệm theo dõi **đầu mối liên lạc** và đưa thông tin provider về incident. Technical Lead/Service Owner chịu trách nhiệm đánh giá ý nghĩa kỹ thuật của câu trả lời.

Quy ước:
- Một internal owner quản lý external case ID, contact và follow-up.
- Mỗi service team có thể cung cấp evidence cho liaison, nhưng không mở nhiều case trùng nếu policy không yêu cầu.
- Provider có thể có incident commander riêng; liaison ghi nhận tên/role và thời điểm bàn giao.
- Câu trả lời từ provider phải có source/time và mức độ xác nhận.
- Mọi đề xuất thay đổi nội bộ từ provider cần được đánh giá qua quyền và quy trình của tổ chức.
- Escalation cấp cao của provider đi qua account/contract owner; không để kỹ sư phải tự thương lượng điều khoản trong war room.

### 8.3. Gói thông tin gửi provider

Một yêu cầu hỗ trợ kỹ thuật nên ngắn, có thể tái tạo và không lộ dữ liệu nhạy cảm:

~~~text
[PROVIDER INCIDENT REQUEST]
Internal incident ID:
External case/reference:
Service/product/region:
Affected endpoint or operation:
First observed UTC / latest observed UTC:
Customer/business impact (aggregate and scoped):
Symptoms and error classes:
Request/trace references (sanitized):
Expected vs actual behavior:
What we have already checked:
Recent relevant changes (if verified):
Questions requiring provider confirmation:
Requested priority / support tier:
Internal technical liaison:
Next requested update time:
Data-sharing restrictions:
~~~

Gửi evidence theo đúng kênh hỗ trợ được duyệt. Không gửi raw Authorization headers, cookies, API keys, private keys, customer payloads hoặc danh sách giao dịch chứa PII nếu không có cơ sở, phê duyệt và kênh phù hợp.

### 8.4. Chất lượng evidence gửi provider

| Thành phần | Ví dụ tốt | Ví dụ yếu |
| --- | --- | --- |
| Thời gian | UTC start/end, timezone và clock source | “Từ sáng nay” |
| Phạm vi | prod/sg/account class/API operation | “Toàn hệ thống” khi chưa xác minh |
| Lỗi | HTTP status/error class, latency percentile, rate và count | Một ảnh dashboard không có trục |
| Mẫu | Count/denominator, sampling, cohort | “Rất nhiều request” |
| Trace | Correlation/request IDs đã làm sạch | Raw headers/secret |
| Thay đổi gần đây | Deployment/config version và thời điểm đã xác minh | “Chắc do release mới” |
| Tác động | Journey/customer outcome và workaround | Chỉ liệt kê hostname |
| Yêu cầu | “Xác nhận region incident, affected endpoint và next update” | “Fix ASAP” |

Provider có thể cần log chi tiết hơn; chia sẻ qua kênh bảo mật và theo điều khoản. Ghi lại **đã chia sẻ loại dữ liệu gì, với ai và lúc nào** nếu policy yêu cầu.

### 8.5. Quản lý external incident bridge

Nếu provider mở bridge riêng:
- Chỉ cử người có thể cung cấp và tiếp nhận thông tin kỹ thuật cần thiết.
- Vendor Liaison ghi external bridge reference, người tham gia, timestamp và next checkpoint.
- Người dự bridge không phát chỉ thị production trực tiếp cho service team nội bộ nếu chưa qua quy trình.
- Kết quả ảnh hưởng decision phải quay lại incident source of truth.
- Nếu provider đề xuất workaround, Technical Lead/Service Owner đánh giá compatibility, blast radius và approvals.
- Không ghi nhận “provider confirmed root cause” nếu họ chỉ đang điều tra hoặc xác nhận symptom.

### 8.6. SLA, status page và ETA

SLA thường quy định nghĩa vụ hỗ trợ hoặc service credits; nó không đảm bảo thời điểm khôi phục. Status page có thể cập nhật trễ hoặc chỉ phản ánh một product/region. Cần phân biệt:

- **Provider statement:** điều họ đã xác nhận.
- **Provider hypothesis:** giả thuyết đang điều tra.
- **Provider mitigation:** thao tác đã thực hiện và scope.
- **Provider ETA:** chỉ ghi nếu provider đưa ra, có timestamp và confidence; vẫn có thể thay đổi.
- **Internal impact:** kết quả đo trên hệ thống và người dùng của tổ chức.

Không biến ETA của provider thành lời hứa với khách hàng. Không mặc định “SLA breach” là việc cần xử lý đầu tiên trong lúc có nguy cơ dữ liệu hoặc outage.

### 8.7. Khi nhiều nhà cung cấp đổ trách nhiệm cho nhau

Ví dụ Cloud Provider cho rằng network egress của khách hàng có lỗi; Network Carrier nói upstream cloud region có packet loss; SaaS provider chỉ thấy request timeout. Đừng để incident biến thành cuộc tranh luận trách nhiệm.

Làm theo:
1. Chốt một cửa sổ UTC và tập request/trace đại diện.
2. So sánh cùng scope qua các điểm quan sát độc lập.
3. Xác định boundary mỗi provider chịu trách nhiệm và bằng chứng cần từ từng bên.
4. Yêu cầu mỗi provider trả lời câu hỏi cụ thể, có source và thời điểm.
5. Technical Lead duy trì giả thuyết song song; không gộp thành root cause khi chưa đủ.
6. IC tiếp tục giảm tác động theo phương án nội bộ an toàn, không chờ các provider thống nhất nguyên nhân.
7. Ghi external dependency và quyết định chuyển hướng nếu provider chưa thể đáp ứng.

### 8.8. Escalation path của nhà cung cấp

| Cấp | Khi nào sử dụng | Thông tin cần có |
| --- | --- | --- |
| Standard support | Incident mới, cần xác nhận symptom | Case ID, scope, evidence |
| Priority/critical support | Ảnh hưởng nghiêm trọng, cần response nhanh theo hợp đồng | Impact, severity, business journey, requested action |
| Technical escalation | Cần chuyên gia sản phẩm/region/network/data | Trace, reproduction, architecture boundary |
| Account/service executive | Cần phối hợp nguồn lực hoặc quyết định thương mại | Business impact, timeline, support history |
| Contract/legal escalation | Nghĩa vụ, data handling, SLA hoặc notification | Hợp đồng, incident facts, authorized contact |

Sử dụng đúng support entitlement và contract. Không đe dọa hoặc hứa service credits trong kênh kỹ thuật; chuyển vấn đề thương mại cho người có thẩm quyền.

## 9. Truyền thông theo audience: cùng sự thật, mức chi tiết khác nhau

### 9.1. Khung cập nhật thống nhất

Một status update có thể dùng sáu trường:

1. **When:** mốc UTC và cửa sổ đo.
2. **What changed:** sự kiện mới kể từ bản trước.
3. **Impact:** journey, scope, khách hàng/đơn vị, số liệu và confidence.
4. **Action:** mitigation đã thực hiện/đang chạy/được đề xuất.
5. **Risk/unknown:** điều chưa biết hoặc có thể thay đổi quyết định.
6. **Next:** owner, decision request và mốc cập nhật.

Không nhất thiết mọi audience nhận đủ sáu trường. Nhưng mọi thông điệp phải có thể truy về cùng một nguồn sự thật.

### 9.2. Ma trận thông tin theo audience

| Audience | Chi tiết phù hợp | Nhịp/trigger |
| --- | --- | --- |
| IC/Technical Leads | Evidence refs, technical scope, options, actions, risks | Command cadence và escalation ngay |
| Business Owner | Journey impact, volume, workaround, cutoff, decision needed | Khi impact đổi và trước business decision |
| Executive/CMT | Business risk, choices, resources, obligations, confidence | Checkpoint và quyết định cấp cao |
| Vendor | Sanitized technical evidence, external scope, questions | Theo support tier và provider checkpoint |
| Support/Customer Success | Approved script, affected journeys, case handling, workaround | Mỗi khi hướng dẫn hoặc scope thay đổi |
| Employees | Việc cần làm, kênh, địa điểm, quyền và an toàn | Khi BCP/operational instruction thay đổi |
| Customers | Chức năng bị ảnh hưởng, cách xử lý, status và next update | Theo communication policy |
| Legal/Privacy/Regulator | Facts và records theo nghĩa vụ, đúng thẩm quyền | Theo trigger/thời hạn quy định |

### 9.3. Không dùng một bản kỹ thuật gửi cho tất cả

- Lãnh đạo không cần raw stacktrace; họ cần lựa chọn và trade-off.
- Business Owner không cần tất cả hypothesis; họ cần impact và giới hạn quy trình.
- Provider không cần customer list; họ cần sanitized trace và scope.
- Support không cần nội bộ tranh luận root cause; họ cần script được duyệt.
- Khách hàng không cần tên service nội bộ; họ cần hành trình và trạng thái.
- Security/Legal cần evidence phù hợp quyền; không đưa raw data vào channel rộng.

### 9.4. Ví dụ các bản cập nhật cùng một thời điểm

**Cho Technical Command:**

> “10:30 UTC — E21 cho thấy timeout tăng trên route P trong prod/sg; 320/400 traces có nhãn region, 80 trace thiếu nhãn. Provider case V-882 đã nhận scope và đang kiểm tra. Checkout success giảm theo business event; chưa xác nhận provider là root cause. Network Lead giữ P02 ở trạng thái chuẩn bị, chờ Payments idempotency và target quota. Next review 10:35 UTC.”

**Cho Business Owner:**

> “Trong 10:20–10:30 UTC, checkout tại prod/sg tiếp tục không hoàn tất ở một phần attempts được đo. Giao dịch pending đang được Payments đối soát; chưa có kết luận về duplicate. Workaround hiện tại là tạm ẩn payment method P cho cohort đã được phê duyệt; các phương thức khác tiếp tục được theo dõi. Cần Business Owner xác nhận giới hạn tiếp nhận đơn cho cohort C1 trước 10:35 UTC.”

**Cho Executive:**

> “Tác động hiện tại tập trung vào checkout tại sg; phạm vi người dùng duy nhất và kết quả thanh toán cuối cùng còn đang xác minh. Đội đang kiểm tra một tuyến provider thay thế có giới hạn, với điều kiện Payments/Network xác nhận dữ liệu và capacity. Cần lãnh đạo hỗ trợ duy trì ưu tiên nguồn lực Payments/Network trong 30 phút tiếp theo. Chưa có căn cứ đưa ra ETA phục hồi toàn phần.”

**Cho Provider:**

> “We observe elevated timeout rates for payment operation X in production region sg between 10:20–10:30 UTC. We have sanitized request references and aggregate counts for the affected endpoint. Please confirm whether there is a regional incident, affected service boundary, mitigation status and next update time. Internal case: INC-…; provider case: V-882.”

**Cho Support:**

> “Nếu khách hàng báo checkout đang xử lý, không hướng dẫn gửi lại thanh toán khi chưa xác minh trạng thái giao dịch. Tạo case reference theo quy trình, chuyển Payments Support để đối soát và dùng nội dung status đã duyệt. Không hứa hoàn tiền hoặc xác nhận giao dịch thành công khi chưa có kết quả.”

Cả năm bản khác nhau về mức chi tiết nhưng **không mâu thuẫn về sự thật**.

### 9.5. Nhịp cập nhật và thông báo ngay

Cập nhật định kỳ phục vụ nhịp làm việc; escalation khẩn không chờ cadence. Những trigger cần báo ngay gồm:
- Data loss, duplicate payment hoặc transaction state không nhất quán.
- Security/privacy exposure hoặc unauthorized access đáng tin.
- Blast radius mở sang region/customer cohort khác.
- Mitigation tạo regression hoặc target dependency mất khả dụng.
- ETA/commitment đã thông báo không còn đúng.
- Business cutoff hoặc MTPD sắp bị vượt.
- Provider xác nhận incident có ảnh hưởng khác dự kiến.
- Executive decision cần chốt trước một deadline có hậu quả thực.

### 9.6. Correction và thông điệp sai

Nếu đã gửi sai status:
1. Giữ bản gốc, timestamp, audience và người duyệt.
2. Xác định chính xác câu nào sai và evidence mới.
3. Communications Lead phối hợp IC, Business, Legal/Security tùy nội dung.
4. Gửi correction qua audience/kênh phù hợp.
5. Ghi rõ thay đổi, không âm thầm sửa rồi giả định mọi người đã đọc bản mới.
6. Theo dõi các quyết định hoặc hành động mà người nhận đã thực hiện dựa trên thông tin cũ.

## 10. Quản lý cam kết, quyết định và yêu cầu từ stakeholder

### 10.1. Commitment register

Một stakeholder có thể yêu cầu:
- “Gửi ETA sau 15 phút.”
- “Xác nhận các giao dịch đã an toàn.”
- “Khôi phục chức năng trước cutoff.”
- “Cung cấp danh sách khách hàng bị ảnh hưởng.”
- “Chuyển traffic sang provider Q.”
- “Báo cho đối tác cấp cao.”

Mỗi cam kết phải có **người chịu trách nhiệm, căn cứ, audience, deadline và trạng thái**. Không để lời hứa trong cuộc gọi trôi mất khi đổi ca.

| Commitment ID | Yêu cầu/cam kết | Owner | Audience | Due UTC | Status/evidence |
| --- | --- | --- | --- | --- | --- |
| CMT-01 | Cập nhật checkout impact | Business Liaison | Business Owner | 10:35 | PENDING |
| CMT-02 | Provider response về region P | Vendor Liaison | IC/TL | 10:40 | WAITING_EXTERNAL |
| CMT-03 | Reconciliation status | Payments Lead | IC/Business | 10:45 | IN_PROGRESS |
| CMT-04 | Customer status update | Communications Lead | Customers | 10:50 | DRAFT_REVIEW |
| CMT-05 | Resource allocation decision | Executive Liaison | IC/TL | 10:30 | DECISION_REQUIRED |

Nếu chưa thể đáp ứng, owner phải cập nhật trước deadline, giải thích lý do và đề xuất thời điểm/đầu ra thay thế. **Không đổi due date âm thầm**.

### 10.2. Decision request khác với status update

Một request tốt có dạng:

> “Cần Business Owner chấp thuận tạm ngừng payment method P cho cohort C1 trong 20 phút, hoặc chọn tiếp tục với cảnh báo và giới hạn nhận đơn. Phương án A giảm nguy cơ giao dịch chưa xác minh nhưng có thể giảm completion; phương án B giữ trải nghiệm nhưng chấp nhận rủi ro pending lớn hơn. Payments Owner chưa chấp thuận mở rộng traffic cho tới khi idempotency được kiểm tra. Cần quyết định trước 10:35 UTC vì business cutoff; IC điều phối, Business Owner chấp thuận workaround theo policy.”

Không gửi “Xin ý kiến gấp” mà không nêu câu hỏi, lựa chọn, quyền, thời hạn và hậu quả nếu chờ.

### 10.3. Quản lý yêu cầu ngoài phạm vi

Trong major incident, stakeholder có thể đưa nhiều yêu cầu không trực tiếp giúp giảm tác động, ví dụ truy vấn báo cáo lịch sử, phân tích chi phí dài hạn hoặc thay đổi roadmap. Ghi nhận vào backlog/parking lot, chỉ giữ trong active command nếu nó ảnh hưởng quyết định hiện tại, nghĩa vụ hoặc rủi ro. Điều này giúp nhóm kỹ thuật không bị kéo khỏi mục tiêu khôi phục.

### 10.4. Khi stakeholder yêu cầu bỏ qua safety gate

Business Owner có thể muốn tiếp tục thanh toán bất chấp ledger chưa đối soát; Executive có thể yêu cầu chuyển toàn bộ traffic ngay; Provider có thể đề nghị tắt một kiểm tra client-side. IC cần:
- Ghi rõ rủi ro và quyền domain liên quan.
- Đưa request tới Data/Security/Service Owner có thẩm quyền.
- Đề xuất lựa chọn khác có phạm vi nhỏ hơn.
- Escalate theo authority path nếu có bất đồng.
- Không coi áp lực hoặc chức danh là phê duyệt thay cho policy.

## 11. Tình huống xuyên suốt: phối hợp Business, lãnh đạo và payment provider

Tình huống dưới đây **hoàn toàn giả định**, nhằm luyện cách điều phối nhiều stakeholder trong một major incident. Các mã, giờ và số liệu không phải dữ liệu thật hay SLA của nhà cung cấp.

### 11.1. Bối cảnh và dữ kiện ban đầu

Ngày 01/12/2026, một nền tảng thương mại điện tử đang trong chiến dịch bán hàng. Checkout tại prod/sg timeout tăng, payment provider P có latency bất thường, order status cập nhật chậm và notification queue tồn. Một số giao dịch đang pending.

| UTC | Observation | Evidence | Giới hạn |
| --- | --- | --- | --- |
| 10:00 | Checkout noncompletion tăng trong cohort C1 | E01 | Attempts chưa quy đổi thành unique users |
| 10:03 | Payment route P timeout tăng | E02 | Trace sampled; chưa xác nhận provider root cause |
| 10:05 | Order status lag tăng | E03 | Chưa biết dữ liệu sai hay chỉ đọc chậm |
| 10:07 | Support nhận case “đã bị trừ tiền nhưng đơn pending” | E04 | Cần đối soát, chưa xác nhận duplicate |
| 10:09 | IC khai báo major incident theo policy giả định | D01 | Command active |
| 10:10 | Provider P mở case V-882, trạng thái investigating | E05 | Chưa có ETA |
| 10:12 | Business Owner báo cutoff chiến dịch còn 45 phút | E06 | Deadline đã xác minh |
| 10:14 | Executive yêu cầu phương án và nguồn lực | CMT-01 | Cần decision brief |

### 11.2. Thiết lập stakeholder roles

| Role | Owner giả định | Kênh | Trách nhiệm |
| --- | --- | --- | --- |
| IC | Duty Incident Commander | Main incident channel | Impact, priority, decisions |
| Technical Lead | Checkout Technical Lead | Technical channel | Tổng hợp app/network/data dependencies |
| Business Owner | Commerce Operations Lead | Business liaison | Cutoff, workaround, order acceptance |
| Executive Sponsor | Duty Executive | Executive brief channel | Nguồn lực, trade-off vượt quyền |
| Vendor Liaison | Integration Manager | Provider case/bridge | V-882, evidence, escalation |
| Payments/Data Owner | Payments Lead | Restricted data channel | Pending transaction reconciliation |
| Communications Lead | Customer Communications | Approved status channels | Customer/staff updates |
| Scribe | Incident Coordinator | Source of truth | Timeline, decision, commitments |

### 11.3. Hai vấn đề cần quyết định riêng

**Vấn đề A — Có tạm dừng payment method P không?**

Business Owner muốn giữ doanh thu trong cutoff; Payments Owner cảnh báo giao dịch pending chưa rõ; Network Lead đề xuất chuyển một phần traffic sang Q nhưng capacity chưa được xác nhận.

Decision request:
- Option A: tạm ẩn P cho cohort C1, tiếp tục phương thức khác đã xác minh.
- Option B: giữ P với giới hạn/monitoring theo policy trong khi đối soát.
- Option C: chuyển một phần sang Q sau khi capacity/idempotency được xác nhận.

IC không tự chấp nhận rủi ro thanh toán; Business Owner chấp thuận phạm vi workaround trong quyền, Payments/Data Owner chấp thuận điều kiện giao dịch, Network Owner xác nhận route.

**Vấn đề B — Có cần Executive Sponsor phân bổ thêm người không?**

Payments và Network cùng cần chuyên gia; một SRE đang hỗ trợ shared DB. IC yêu cầu Executive Sponsor hỗ trợ một backup engineer có quyền phù hợp hoặc phê duyệt điều chuyển người từ nhóm khác. Đây là quyết định nguồn lực, không phải quyết định lệnh production.

### 11.4. Vendor Liaison gửi request

~~~text
[PROVIDER CASE UPDATE]
Internal incident: INC-20261201-501
Provider case: V-882
Service: Payment API / production / sg
Window: 2026-12-01 10:00–10:15 UTC
Symptom: Elevated timeout and latency on operation X
Impact: Checkout completion degraded in cohort C1
Evidence: Sanitized request refs E02-A through E02-F
Checked internally: client DNS, credential validity, retry rate and route config
Requested:
  - Confirm affected region/product boundary
  - Confirm whether a provider incident is declared
  - State mitigation performed and observed scope
  - Provide next update time and escalation owner
Liaison: Integration Manager
Restrictions: No raw cardholder data or credentials shared
~~~

Vendor Liaison cập nhật khi provider phản hồi: “đang điều tra elevated latency ở một region”. Đây là provider statement, chưa phải root cause hoặc ETA. TL tiếp tục kiểm tra client/network và IC giữ các phương án nội bộ.

### 11.5. Executive brief và quyết định

> **10:20 UTC — Tác động:** Checkout tại prod/sg suy giảm ở cohort C1; một số giao dịch pending đang được Payments đối soát. Order status chậm nhưng chưa xác định có sai dữ liệu. Provider P đang điều tra latency, chưa xác nhận nguyên nhân hoặc thời điểm khôi phục.
>
> **Quyết định cần hỗ trợ:** Phân bổ backup Network/Payments engineer trong 30 phút tiếp theo và xác nhận Business Owner có thể tạm giới hạn payment method P cho cohort C1.
>
> **Khuyến nghị:** Giữ traffic P trong giới hạn hiện tại nếu không có tín hiệu dữ liệu nguy hiểm; chuẩn bị chuyển một phần sang Q chỉ sau khi Payments/Network xác nhận idempotency và capacity. Không mở rộng toàn phần.
>
> **Rủi ro nếu chờ:** Cutoff chiến dịch tiến gần, pending transactions tăng và thời gian đối soát kéo dài.
>
> **Next review:** 10:30 UTC hoặc sớm hơn khi có data integrity alert.

Executive Sponsor xác nhận điều chuyển nhân lực; Business Owner chấp thuận workaround trong quyền; Payments Owner giữ safety gate; IC ghi D02 về thứ tự và nguồn lực. Mỗi quyết định có owner và mốc đánh giá riêng.

### 11.6. Provider và Business cập nhật khác nhau nhưng không mâu thuẫn

- Provider: “đang điều tra elevated latency ở một region”.
- Business: “checkout đang suy giảm trong cohort C1; payment method P có thể bị giới hạn theo quyết định đã duyệt”.
- Executive: “đã phân bổ thêm người; phương án Q đang chuẩn bị, chưa chuyển toàn phần”.
- Customer Support: “không hướng dẫn khách hàng retry giao dịch pending; chuyển case theo mã tham chiếu”.
- Technical Command: E/D/A refs, route metrics, provider response và reconciliation.

Tất cả đều nói cùng một điều: **có suy giảm, đang kiểm tra, có workaround giới hạn, chưa xác nhận root cause hoặc tất cả giao dịch**.

### 11.7. Sau khi dịch vụ phục hồi

Giả sử 10:50 UTC, checkout success cải thiện ở cohort được kiểm tra, provider P giảm latency nhưng pending transactions còn một phần. IC không lập tức tuyên bố “đã khắc phục hoàn toàn”. Cần:
- Verification Owner kiểm tra journey và traffic theo scope.
- Payments Owner hoàn tất reconciliation hoặc giao pending items có owner.
- Business Owner xác nhận cutoff/workaround có thể kết thúc.
- Vendor Liaison yêu cầu provider post-incident summary theo hợp đồng.
- Communications Lead cập nhật trạng thái đã xác minh và các việc còn lại.
- Executive Sponsor được thông báo quyết định nguồn lực có thể giải phóng.
- Scribe ghi decision/action/commitment và bàn giao postmortem.

### 11.8. Kết luận case

- Stakeholder tham gia vì có **quyền hoặc thông tin cần thiết**, không phải vì chức danh.
- Business Owner cung cấp hậu quả và giới hạn quy trình; Executive quyết định nguồn lực/trade-off cấp tổ chức.
- Vendor Liaison là một đầu mối external, nhưng Technical/Service Owner vẫn đánh giá nội dung.
- Provider statement không thay internal evidence.
- Mọi thông điệp có thể khác mức chi tiết nhưng không được khác sự thật.
- Commitments và decisions phải có owner, timestamp và trạng thái để bàn giao.

## 12. Bài tập thực hành và đáp án gợi ý

### 12.1. Bài tập A — ai cần tham gia, ai có quyền chốt?

Một incident làm login, checkout và Support portal suy giảm. Business Owner muốn tiếp tục nhận đơn thủ công; Data Owner lo giao dịch trùng; Executive yêu cầu biết tác động và cần thêm người; nhà cung cấp Identity nói chưa có incident toàn vùng.

**Yêu cầu:**
1. Lập stakeholder map tối thiểu sáu vai trò.
2. Phân biệt ai informed, consulted, accountable và ai có quyền domain.
3. Nêu thông tin cần gửi từng nhóm.
4. Xác định ai có thể approve workaround và ai có thể phê duyệt data action.
5. Viết một decision request có deadline và cost of delay.

**Đáp án gợi ý:** IC điều phối; Technical Lead tổng hợp service impact; Business Owner chấp thuận quy trình nhận đơn trong phạm vi; Data Owner đánh giá idempotency/ledger; Executive phân bổ nguồn lực; Vendor Liaison quản lý case Identity; Communications/Support chuyển hướng dẫn. Không để Business Owner tự duyệt data mutation hoặc provider tự ra lệnh cho hệ thống nội bộ.

### 12.2. Bài tập B — provider không nhận root cause

Provider nói “không có incident được công bố”, nhưng nội bộ thấy timeout ở route họ. Network team cho rằng provider đang né trách nhiệm; Account Manager muốn escalation lên lãnh đạo ngay.

**Yêu cầu:**
- Soạn evidence package đủ để provider điều tra.
- Nêu các kiểm tra nội bộ song song.
- Viết escalation request không kết luận trách nhiệm.
- Xác định khi nào cần account/executive escalation.
- Chọn phương án giảm impact không phụ thuộc provider thừa nhận root cause.

**Đáp án gợi ý:** Dùng UTC window, endpoint, count/denominator, trace refs đã làm sạch, region/account và expected behavior. Kiểm tra DNS, egress, credentials, quota, retry, route/config và downstream. Escalate theo support tier/contract; IC tiếp tục mitigation an toàn và không đợi tranh luận trách nhiệm.

### 12.3. Bài tập C — Executive muốn ETA ngay

Lãnh đạo yêu cầu “cho tôi thời gian chính xác để báo khách hàng”. Technical Lead chỉ có hai giả thuyết và provider chưa có ETA. Business Owner cần quyết định trước cutoff.

**Yêu cầu:**
1. Viết executive brief phân biệt recovery ETA và next update time.
2. Đưa ra decision options có trade-off.
3. Xác định ai approve thông điệp khách hàng.
4. Nêu cách cập nhật nếu ETA provider thay đổi.
5. Tránh hứa chắc hoặc đổ lỗi provider.

**Đáp án gợi ý:** Không bịa ETA. Nêu “chưa có recovery ETA đáng tin; sẽ cập nhật lúc X UTC hoặc sớm hơn khi có evidence”. Trình bày options/workaround và deadline business. Communications/Business/Legal approvers theo policy duyệt thông điệp.

### 12.4. Bài tập D — thông tin nhạy cảm và vendor bridge

Provider yêu cầu raw payment request, trong đó có customer identifiers và token. Kỹ sư muốn gửi thẳng vào bridge để rút ngắn thời gian.

**Yêu cầu:**
- Xác định rủi ro chia sẻ.
- Đưa ra evidence package đã làm sạch.
- Nêu ai quyết định dữ liệu nào được chia sẻ và qua kênh nào.
- Xác định cách ghi nhận dữ liệu đã chia sẻ.
- Viết phản hồi cho provider.

**Đáp án gợi ý:** Không gửi raw token/credential/PII qua bridge rộng. Security/Privacy/Data Owner xác định scope và kênh được phép; dùng request IDs, aggregate, redacted fields hoặc secure transfer được phê duyệt. Ghi người nhận, loại dữ liệu, mục đích và timestamp theo policy.

### 12.5. Bài tập E — cam kết bị bỏ lỡ khi đổi ca

Vendor Liaison hứa provider sẽ cập nhật lúc 10:45 UTC; Business Owner chờ impact report; Comms có draft chờ duyệt. Ca trực sắp đổi.

**Yêu cầu:**
- Tạo commitment register và handoff.
- Ai phải ACK từng việc?
- Nếu provider chưa phản hồi lúc 10:45, ai cập nhật ai?
- Khi nào phải escalation?
- Làm sao tránh một người nhận hai lời hứa mâu thuẫn?

**Đáp án gợi ý:** Vendor Liaison bàn giao external case, contact và next follow-up; Business Liaison bàn giao impact report/owner; Comms bàn giao draft và approvals. Incoming owners ACK và ghi thời điểm. Nếu provider trễ, Vendor Liaison cập nhật IC/TL và đề xuất escalation; Communications không tự phát hành ETA.

### 12.6. Tiêu chí tự đánh giá

Một bài làm đạt khi:
- Stakeholder được phân loại theo interest, impact, decision rights và information needs.
- IC không bị biến thành tổng đài; có liaison cho business, executive, vendor và communications.
- Business impact statement có scope, source, UTC, count/denominator và unknowns.
- Executive brief có lựa chọn, trade-off, deadline, cost of delay và resource request.
- Vendor request có evidence sạch, external case ID, support tier và next update.
- Không nhầm provider statement với internal verified fact.
- Cam kết có owner, due time, audience và trạng thái.
- Thông tin nhạy cảm chỉ chia sẻ theo quyền và kênh.
- Handoff không làm mất decision/commitment hoặc tạo lời hứa trùng.
- Postmortem xem xét hệ thống liên lạc, quyền và quy trình, không đổ lỗi.

## 13. Những lỗi điều phối stakeholder thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Mời mọi lãnh đạo vào war room | Tăng nhiễu, làm gián đoạn kỹ thuật | Executive brief và liaison riêng |
| Không có Business Owner | Mitigation kỹ thuật không phù hợp quy trình | Gọi owner của journey/process và xác định backup |
| IC tự trả lời mọi câu hỏi nghiệp vụ/pháp lý | Vượt quyền, thông tin thiếu chính xác | Đưa câu hỏi tới domain authority |
| Gửi cùng một bản raw log cho mọi người | Lộ dữ liệu, quá tải thông tin | Audience-specific summary và evidence refs |
| Mỗi service team mở ticket provider riêng | Case trùng, provider nhận scope mâu thuẫn | Vendor Liaison quản external case |
| Coi provider status page là sự thật duy nhất | Bỏ sót account/region-specific impact | So sánh internal telemetry và provider evidence |
| Không ghi timestamp/timezone | Không đối chiếu được trace | UTC window, source và clock context |
| Đưa customer PII/secret vào bridge | Rủi ro privacy/security | Sanitization, approved secure channel |
| Hứa ETA từ cảm tính | Mất niềm tin và tạo cam kết sai | Tách recovery ETA với next update time |
| Executive brief chỉ có “đang xử lý” | Không ra quyết định được | Nêu option, trade-off, owner, deadline |
| Business Owner ra lệnh thay đổi production | Bỏ qua domain/technical approval | Business decision tách technical execution |
| Provider đề xuất workaround được chạy ngay | Thay đổi không phù hợp hệ nội bộ | Service Owner/TL review, approvals |
| Cam kết không có owner | Bị quên khi đổi ca | Commitment register và ACK |
| Không báo khi provider ETA thay đổi | Stakeholder dùng thông tin cũ | Event-driven update và correction |
| Hạ incident nhưng không báo Business/Support | Workaround tiếp tục sai hoặc case bị bỏ | Stand-down communication và handoff |
| Tranh luận blame với provider | Mất thời gian, chậm giảm tác động | Evidence, boundary và mitigation song song |
| Mọi request đều “urgent” | Mất tín hiệu escalation | Định nghĩa trigger và deadline thực |
| Postmortem chỉ phê bình người liên lạc | Bỏ qua contact tree, authority, tooling | Blameless review và measurable actions |

## 14. Postmortem và cải tiến stakeholder coordination

### 14.1. Câu hỏi hậu kiểm

- Stakeholder map có đúng vai trò và backup không?
- Business Owner có được gọi đủ sớm để đánh giá workaround/cutoff?
- Lãnh đạo có nhận decision brief đúng lúc hay chỉ nhận log?
- Có quyết định nào bị chậm vì không rõ authority?
- Vendor Liaison có một external case owner và evidence đủ chất lượng?
- Provider status/ETA có được ghi nguồn và timestamp?
- Có thông tin nhạy cảm nào bị chia sẻ quá mức hoặc sai kênh?
- Có cam kết nào không có owner hoặc bị bỏ lỡ khi handoff?
- Support/customer messages có phản ánh đúng scope và trạng thái?
- Khi các team có thông tin mâu thuẫn, ai phân giải và ghi nhận?
- Có cơ chế correction khi thông điệp đã phát hành không còn đúng?
- Các cuộc gọi/bridge có tạo ra action và decision records hay chỉ trao đổi miệng?

### 14.2. Action items có tiêu chí nghiệm thu

| Khoảng trống | Cải tiến | Owner vai trò | Acceptance criteria |
| --- | --- | --- | --- |
| Không rõ Business Owner backup | Cập nhật role/contact matrix | Business Continuity Owner | Contact drill có người ACK |
| Executive brief quá kỹ thuật | Mẫu decision brief theo audience | Incident Program + Comms | Tabletop chốt được quyết định bằng brief |
| Vendor case trùng lặp | Vendor Liaison ownership và case log | Vendor Management | Drill có một external reference và follow-up owner |
| Thiếu sanitized evidence template | Chuẩn hóa provider evidence package | Security + Integration | Review xác nhận không lộ secret/PII |
| Cam kết bị mất khi đổi ca | Commitment register và ACK | Scribe/Incident Tool Owner | Handoff giữ đủ due time/status/owner |
| Không có quyền phát ngôn rõ | Approval matrix và correction workflow | Comms/Legal/Business | Exercise không phát claim chưa duyệt |
| Không có contact ngoài corporate email | Alternate contact/bridge plan | Operations/Continuity | Contact test khi email chính không dùng được |
| Business impact thiếu denominator | Journey impact reporting | Observability + Business Owner | Báo cáo phân biệt attempts/users/transactions |
| Provider escalation chậm | Support tier/contract path trong runbook | Vendor Manager | Exercise đạt đúng escalation contact |
| Nhiều status mâu thuẫn | Một source of truth và liaison protocol | IC Program Owner | Tabletop có status thống nhất qua các audience |

## 15. Runbook mẫu và checklist điều phối stakeholder

### 15.1. Runbook “Business, executive and vendor coordination”

~~~markdown
# Major incident — stakeholder coordination

## A. Incident command
- Incident ID / severity / mode / UTC:
- IC / Deputy / Technical Lead / Scribe:
- Source-of-truth document and main channel:
- Business Liaison / Executive Liaison / Vendor Liaison / Comms:
- Next command checkpoint:

## B. Stakeholder map
| Role/group | Primary | Backup | Interest/impact | Decision rights | Channel | Liaison |
| --- | --- | --- | --- | --- | --- | --- |
| Business Owner | ... | ... | ... | ... | ... | ... |
| Executive/CMT | ... | ... | ... | ... | ... | ... |
| Provider | ... | ... | ... | ... | ... | ... |
| Support/Customers | ... | ... | ... | ... | ... | ... |

## C. Business impact
- Affected journeys/processes and scope:
- Counts/denominators, source, UTC, confidence:
- Business deadlines/cutoffs/contractual obligations:
- Workaround/degraded mode and limits:
- Business decision required / owner / due UTC:

## D. Executive decision
- Decision requested:
- Options and trade-offs:
- Recommended option and rationale:
- Data/security/domain approvals:
- Resource request:
- Cost of delay / deadline:
- Decision ID / approver / timestamp:

## E. Vendor coordination
- Provider/product/region/endpoint:
- External case/incident ID:
- Internal Vendor Liaison and backup:
- Sanitized evidence package:
- Provider statement vs hypothesis:
- Escalation tier/contact:
- Requested response/next update:
- Data-sharing restrictions:

## F. Communications and commitments
- Audience / message / source facts:
- Required approvals:
- Next update UTC:
- Correction path:
| Commitment ID | Owner | Audience | Due UTC | State | Evidence |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## G. Handoff and closure
- Incoming liaison/owner ACK:
- Open decisions and pending approvals:
- Provider follow-up:
- Business workaround/reconciliation:
- Customer/support commitments:
- Next review and postmortem actions:
~~~

### 15.2. Checklist trước khi mở rộng stakeholder coordination

- **Vai trò:** Đã có IC, Technical Lead, Business Owner, Scribe và các liaison cần thiết?
- **Quyền:** Ai có quyền kỹ thuật, nghiệp vụ, executive, security, legal và provider?
- **Backup:** Primary/backup contacts có hoạt động và có kênh thay thế?
- **Scope:** Business impact có journey, region, cohort, time và confidence?
- **Decision:** Câu hỏi cần lãnh đạo/Business Owner chốt đã nêu lựa chọn và deadline?
- **Vendor:** Có external case owner, evidence sạch và support tier?
- **Privacy:** Data/secret được chia sẻ theo đúng quyền?
- **Comms:** Ai duyệt thông điệp theo từng audience?
- **Commitment:** Mỗi lời hứa có owner, due time, audience và status?
- **Source of truth:** Các kênh phụ có liaison cập nhật lại main?
- **Cadence:** Nhịp cập nhật và trigger báo ngay đã rõ?
- **Handoff:** Người nhận đã ACK, quyết định/commitment còn mở được bàn giao?

### 15.3. Checklist trong incident

- Business impact và technical status được đối chiếu định kỳ.
- Lãnh đạo nhận decision brief khi cần quyết định, không chỉ status.
- Provider case có follow-up, source, timestamp và escalation owner.
- Provider statements được phân biệt với internal facts.
- Không gửi raw PII/secrets ngoài kênh được duyệt.
- Workaround có Business Owner và technical/data approvals phù hợp.
- Customer Support dùng script đã duyệt.
- ETA và commitments được cập nhật khi thay đổi.
- Mọi decision/action có ID, owner và timestamp.
- Rủi ro khẩn được escalation ngay, không chờ cadence.

### 15.4. Checklist khi handoff/stand-down

- Incoming IC/liaisons/business owner/vendor owner đã ACK?
- Stakeholder map và contact backup còn đúng?
- Các quyết định chờ lãnh đạo/approver có trạng thái và deadline?
- External provider case và next update được bàn giao?
- Workaround và customer cases có owner/điều kiện kết thúc?
- Commitments đã hoàn tất hay chuyển người chịu trách nhiệm?
- Customer/staff/executive messages đã cập nhật?
- Provider summary, post-incident report hoặc commercial follow-up có owner?
- Các risk/legal/privacy actions được bàn giao đúng kênh?
- Postmortem có action items, owner và acceptance criteria?

**Ghi nhớ:** Điều phối stakeholder tốt giúp Incident Command biến nhiều nhu cầu khác nhau thành một kế hoạch có thể thực hiện. Business Owner làm rõ hậu quả và giới hạn nghiệp vụ; lãnh đạo giải quyết nguồn lực và trade-off vượt quyền; nhà cung cấp chịu trách nhiệm phần dependency của họ; Technical Lead đánh giá giải pháp; IC giữ ưu tiên và nhịp quyết định; Communications Lead và Scribe bảo đảm thông tin nhất quán, có thể truy nguyên. Hãy giao đúng vai trò, gửi đúng mức chi tiết, yêu cầu quyết định bằng lựa chọn và deadline, quản lý mọi cam kết và giữ các safety gates. Khi ca trực đổi hoặc incident hạ cấp, stakeholder actions không được biến mất. Một nguồn thông tin chuẩn cùng các liaison rõ ràng giúp tổ chức phản ứng nhanh, minh bạch và không làm tăng rủi ro trong lúc xử lý sự cố.



