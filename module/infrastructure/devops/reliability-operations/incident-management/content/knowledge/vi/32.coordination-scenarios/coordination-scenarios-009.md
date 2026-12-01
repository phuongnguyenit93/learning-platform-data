# Hệ thống điều phối, danh bạ hoặc nền tảng đăng nhập cùng bị gián đoạn

Khi một incident nghiêm trọng xảy ra, đội ứng cứu thường mở incident management platform để khai báo sự cố, xem roster, phân công role, ghi timeline và theo dõi action. Nhưng chính nền tảng đó có thể không truy cập được vì identity provider lỗi. Contact directory cũng có thể yêu cầu cùng SSO; chat và bridge lại dùng cùng account hoặc network. Khi incident platform, danh bạ và nền tảng đăng nhập cùng gián đoạn, nhóm có thể mất đồng thời khả năng xác định ai đang trực, liên hệ người có thẩm quyền, xác nhận danh tính, ghi quyết định và duy trì một bức tranh chung về tình hình.

Đây là tình huống có nguy cơ tạo ra hai vấn đề trái chiều. Nếu nhóm chờ các hệ thống trở lại, response có thể bị trì hoãn. Nếu nhóm tùy tiện dùng tài khoản chung, danh bạ cũ, số điện thoại lấy từ tin nhắn hoặc kênh không được phê duyệt, họ có thể trao quyền cho sai người, làm lộ thông tin hoặc thực hiện thay đổi production không có audit. Một phương án dự phòng tốt phải duy trì được điều phối và thẩm quyền trong khi vẫn giữ kiểm soát danh tính, quyền truy cập và bằng chứng.

**Điều phối liên tục khi incident platform, contact directory và identity provider cùng gián đoạn đòi hỏi một quy trình fallback đã được phê duyệt, độc lập với failure domain chính, có cách xác minh người tham gia, authority, thông tin liên lạc và decision record.** Offline roster, alternate bridge và emergency identity path chỉ đáng tin khi có owner, version, expiry, access controls và được kiểm thử trước incident.

Bài thuộc chương **Tình huống phối hợp** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **hệ thống điều phối, danh bạ hoặc nền tảng đăng nhập cùng bị gián đoạn** để tổ chức duy trì chỉ huy, liên lạc và accountability khi các công cụ quản trị incident thông thường không sẵn sàng.

> **Nguyên tắc:** Không bỏ qua kiểm soát danh tính vì đang khẩn cấp. Dùng đúng emergency access/identity procedure đã phê duyệt; xác minh người và thẩm quyền qua kênh độc lập; chỉ chia sẻ thông tin tối thiểu trên alternate channel; ghi mọi quyết định vào log có thể đối chiếu; dừng hành động rủi ro khi không thể xác minh actor, target hoặc approval.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện failure mode khi incident management platform, contact directory và identity provider cùng unavailable.
2. Lập bản đồ dependency/failure domain giữa SSO, directory, paging, chat, bridge, ticketing và audit.
3. Kích hoạt fallback coordination mode với IC, role assignments, communication point và manual records.
4. Dùng offline contact roster có version, owner, expiry và access control.
5. Xác minh danh tính, role và decision authority qua phương thức đã được tổ chức phê duyệt.
6. Phân biệt identity outage với identity compromise và chọn response path phù hợp.
7. Dùng emergency identity/access workflow mà không chia sẻ credentials hoặc bỏ qua audit.
8. Duy trì secure communications, escalation, handoff và business updates.
9. Ghi timeline, decisions, approvals và evidence khi incident platform unavailable.
10. Khôi phục directory, IdP và incident platform theo thứ tự có kiểm soát.
11. Reconcile manual records, xác minh audit completeness và fail back an toàn.
12. Thiết kế tabletop, communications drill và Game Day có safety boundaries, metrics và corrective actions.

## 1. Tình huống có thể xảy ra như thế nào?

Các hệ thống điều phối thường có nhiều dependency chung. Một IdP outage có thể làm directory, incident platform, wiki và chat không đăng nhập được. Một network/DNS incident có thể làm người dùng không tới được các dịch vụ đó dù bản thân các ứng dụng vẫn hoạt động. Một security event có thể buộc tổ chức vô hiệu hóa session/token hoặc directory integration để containment.

### Failure modes thường gặp

| Thành phần | Biểu hiện | Tác động đến incident response |
| --- | --- | --- |
| Incident management platform | Không mở incident, không xem task, timeline hoặc status. | Mất nơi ghi nhận chính thức và phân công. |
| Contact directory | Không tìm được primary/secondary on-call hoặc manager. | Không xác định được đúng người cần liên hệ. |
| Identity provider/SSO | Login thất bại, MFA unavailable, token validation lỗi. | Nhiều công cụ cùng inaccessible. |
| Chat/incident channel | Không truy cập được workspace hoặc channel. | Mất coordination point. |
| Paging/on-call platform | Không xem roster hoặc acknowledgement. | Không biết notification đã tới ai. |
| Approval workflow | Approver không đăng nhập hoặc không thể phê duyệt. | Thay đổi rủi ro bị đình trệ. |
| Wiki/runbook repository | Nội dung yêu cầu SSO hoặc private network. | Responder thiếu hướng dẫn. |
| Audit/log platform | Không xem được action history. | Khó xác minh quyết định và thao tác. |
| Certificate/secrets service | Authentication phụ thuộc IdP hoặc vault. | Một số service-to-service workflow bị ảnh hưởng. |

### Tác động thứ cấp

- Người trực không biết ai đang giữ IC role.
- Nhiều người tự tạo bridge hoặc nhóm chat riêng.
- Thông tin về severity và impact bị phân mảnh.
- Không rõ ai có quyền phê duyệt failover, rollback hoặc emergency access.
- Người nhận cuộc gọi không xác định được người gọi.
- Manual notes bị thất lạc hoặc không có timestamp chuẩn.
- Các đội không biết khi nào được quay lại kênh chính.
- Identity outage có thể bị nhầm với credential compromise hoặc phishing.

## 2. Phân biệt outage với compromise

Identity provider không hoạt động có thể là lỗi availability, nhưng cũng có thể là một sự cố bảo mật. Hai tình huống đòi hỏi cách xử lý khác nhau.

| Tình huống | Dấu hiệu | Response implication |
| --- | --- | --- |
| **Availability outage** | Login timeout, IdP health failure, nhiều user bị ảnh hưởng đồng thời, không có dấu hiệu unauthorized activity. | Kích hoạt fallback đã phê duyệt; theo dõi status từ owner/provider. |
| **Credential/session compromise** | Login bất thường, token misuse, account takeover, suspicious admin activity. | Security Incident Lead điều phối containment; không tin session hoặc contact chưa xác minh. |
| **Directory integrity issue** | Group/role/contact mapping thay đổi ngoài dự kiến. | Xem roster/role data là untrusted cho tới khi xác minh. |
| **Network/DNS failure** | IdP và directory unreachable từ một số network, nhưng có thể healthy ở vantage khác. | Xác định scope/network path trước khi kết luận IdP down. |
| **Provider-side incident** | Status notice hoặc support confirmation từ identity vendor. | Ghi provider reference và uncertainty; không giả định ETA là cam kết. |

Nếu có dấu hiệu compromise, không dùng chính directory/IdP đang bị nghi ngờ làm nguồn xác minh duy nhất. Chuyển sang security response procedure và sử dụng trusted contact path đã được xác lập trước. Không tự tạo phương thức xác thực mới trong lúc incident.

## 3. Failure domain: vì sao các fallback thường cùng thất bại?

Một sơ đồ dependency giúp phát hiện sự phụ thuộc ẩn.

~~~mermaid
flowchart TD
    R["Responder"] --> N["Corporate network / DNS"]
    N --> I["Identity provider / SSO"]
    I --> D["Contact directory"]
    I --> P["Incident platform"]
    I --> C["Primary chat"]
    I --> W["Wiki / runbooks"]
    P --> A["Approval and audit workflow"]
    D --> O["On-call roster"]
    R --> F["Approved offline roster"]
    R --> B["Out-of-band bridge"]
    R --> E["Emergency identity procedure"]
    F --> B
    E --> B
~~~

Sơ đồ minh họa dependency phổ biến. Môi trường thực tế có thể có thêm MDM, VPN, DNS, cloud control plane, carrier hoặc hardware security key dependencies.

### Câu hỏi đánh giá độc lập

- Offline roster có được tải trước khi SSO lỗi không?
- File roster có được mở bằng account/thiết bị phụ thuộc IdP không?
- Alternate bridge có dùng cùng tenant/IdP/network với chat chính không?
- Emergency identity path có được quản lý bởi cùng control plane đang lỗi không?
- Approver có thể được xác minh nếu directory không truy cập được?
- Audit record của emergency access có thể được lưu khi incident platform unavailable?
- Có kênh riêng để Security Owner xác minh identity compromise không?
- Có một người/role backup duy trì offline pack và bridge details?

Không nên gọi một fallback là independent chỉ vì nó là một ứng dụng khác. Cần biết các dependency dùng chung và đã test trong điều kiện mô phỏng tương ứng.

## 4. Minimum viable coordination

Khi hệ thống điều phối chính không sẵn sàng, nhóm cần duy trì các năng lực tối thiểu.

1. Một người giữ quyền điều phối tạm thời và có thể công bố IC.
2. Một kênh liên lạc fallback được phê duyệt.
3. Một nguồn contact roster đã xác minh, có backup.
4. Một cách xác thực người tham gia và authority.
5. Một manual incident log và decision log.
6. Một phương thức yêu cầu/phê duyệt emergency action.
7. Một cách chia sẻ status và next checkpoint.
8. Một quy trình liên hệ Security, Business, Support và vendor.
9. Một cách lưu evidence mà không phụ thuộc incident platform.
10. Một quy trình khôi phục và reconcile về hệ thống chính.

Nếu thiếu một năng lực, ghi rõ gap và áp dụng compensating control có thời hạn. Không giả định mọi responder đều biết người cần gọi hoặc được quyền tự quyết định.

## 5. Kích hoạt fallback coordination mode

Fallback mode cần được kích hoạt khi công cụ chính cản trở incident response vượt ngưỡng đã định, hoặc khi IC/authorized role xác nhận cần chuyển phương thức điều phối.

### Trigger có thể gồm

- incident platform không truy cập được trong thời gian mục tiêu;
- IdP outage ảnh hưởng các công cụ cần cho response;
- contact directory hoặc on-call roster unavailable;
- primary chat/bridge không thể tập hợp responders;
- approval workflow không thể hoạt động;
- nghi ngờ compromise buộc vô hiệu hóa session;
- các nguồn status mâu thuẫn hoặc stale khiến coordination không đáng tin.

### Fallback declaration

- incident ID hoặc temporary incident reference;
- thời điểm và timezone;
- primary systems unavailable và scope;
- lý do kích hoạt, outage hay suspected compromise;
- IC tạm thời và authority basis;
- alternate bridge/channel;
- roster version/reference;
- role assignments;
- Scribe/manual log owner;
- update cadence;
- approval/stop conditions;
- next checkpoint;
- điều kiện quay lại primary mode.

Không cần đợi incident platform hoạt động mới có thể bắt đầu coordination nếu emergency process cho phép. Khi platform phục hồi, tạo incident record chính thức và liên kết temporary reference.

## 6. Xác định ai có quyền giữ Incident Command

Khi directory không mở được, nhóm có thể không xác định được IC theo roster hiện tại. Cần có succession/authority model được phê duyệt từ trước.

### Authority chain

- Primary Incident Commander theo roster đã xác minh.
- Secondary/backup IC.
- Duty Manager hoặc incident response lead theo policy.
- Service Owner/Technical Lead chỉ giữ interim coordination trong phạm vi được chỉ định nếu chưa liên hệ được IC.
- Security Incident Lead giữ authority cho security containment theo policy chuyên biệt.

### Quy tắc

- Không tự nhận quyền chỉ vì là người đầu tiên vào bridge.
- Người tạm giữ command phải nói rõ interim status, phạm vi authority và ai cần xác nhận.
- Khi IC có thẩm quyền được xác minh tham gia, thực hiện explicit handoff.
- Không chuyển authority qua một tin nhắn không xác thực.
- Nếu có bất đồng về authority, giữ các hành động an toàn/read-only và escalates theo succession policy.
- Ghi thời điểm, căn cứ và người xác nhận authority.

Một interim coordinator có thể duy trì thông tin và phân công việc điều tra an toàn, nhưng không mặc nhiên có quyền phê duyệt mọi thay đổi production hoặc emergency privilege.

## 7. Offline contact roster

Offline roster là một control quan trọng, nhưng phải được quản lý như dữ liệu nhạy cảm và có vòng đời.

### Nội dung cần có

| Field | Mục đích |
| --- | --- |
| Role/team | Chức năng cần liên hệ. |
| Primary contact | Người/role trực chính. |
| Secondary contact | Backup khi primary unavailable. |
| Escalation contact | Manager/duty authority. |
| Verified callback method | Phương thức gọi lại đã đăng ký. |
| Coverage/timezone | Giờ trực và vùng thời gian. |
| Authority scope | Quyết định người đó có thể phê duyệt. |
| Last verified | Ngày xác minh thông tin. |
| Roster version | Version của bản offline. |
| Expiry/next refresh | Thời điểm bản cần refresh. |

### Không nên chứa

- password hoặc shared credentials;
- API token/private key;
- recovery codes;
- secret questions/answers;
- raw personal data vượt mức cần thiết;
- thông tin customer không liên quan.

### Quản trị roster

- chỉ định roster owner và backup;
- cập nhật sau thay đổi on-call/role;
- kiểm tra primary/secondary theo cadence;
- lưu bản offline trong vị trí được bảo vệ;
- mã hóa và giới hạn access;
- ghi version, generated time và expiry;
- thu hồi bản cũ;
- test khả năng truy cập khi SSO unavailable.

Một roster cũ hơn ngưỡng expiry phải được coi là unverified. Có thể dùng nó để tìm manh mối liên hệ, nhưng cần xác minh lại qua callback/authority process trước hành động nhạy cảm.

## 8. Xác minh danh tính qua kênh độc lập

Khi IdP lỗi, người tham gia vẫn cần được xác minh. Cách làm phải được thiết kế và phê duyệt trước.

### Quy trình callback mẫu

1. Người yêu cầu nêu tên, role, incident reference và nhu cầu.
2. Người nhận tra contact record đã được lưu trước incident.
3. Gọi lại qua callback method trong roster đã xác minh, không dùng số vừa gửi trong cuộc gọi/tin nhắn.
4. Xác nhận identity theo quy trình tổ chức đã phê duyệt.
5. Đối chiếu role và authority scope.
6. Ghi verifier, thời điểm, phương thức và kết quả.
7. Nếu không xác minh được, không cấp quyền hoặc chấp nhận approval nhạy cảm; escalates backup.

### Nguyên tắc quan trọng

- Không dùng một thông tin công khai hoặc dễ đoán làm bằng chứng danh tính.
- Không đọc hoặc yêu cầu password, MFA code hay recovery code qua điện thoại.
- Không chấp nhận screenshot hoặc forwarded message làm proof duy nhất.
- Không xác nhận người phê duyệt chỉ dựa trên caller ID.
- Không để người yêu cầu tự cung cấp số callback rồi dùng số đó để xác minh.
- Dùng trusted verification procedure đã được tổ chức phê duyệt.
- Nếu có nghi ngờ compromise, liên hệ Security Owner bằng trusted path riêng.

Bài này không quy định một challenge-response secret cụ thể. Phương thức xác thực phải do tổ chức thiết kế theo threat model, lưu trữ an toàn và kiểm thử trước.

## 9. Identity outage và emergency access

Emergency access chỉ áp dụng khi policy cho phép, người yêu cầu được xác minh và mục tiêu công việc nằm trong authority scope.

### Emergency access request cần ghi

- incident/temporary reference;
- requester identity và role;
- verifier;
- purpose/task;
- resource/service/environment/region;
- permission tối thiểu;
- approver và authority basis;
- start time và expiry;
- audit/session reference;
- revoke/expiry confirmation.

### Guardrails

- không dùng shared admin account;
- không chia sẻ credentials qua phone/chat;
- không bypass MFA hoặc access policy bằng workaround tự phát;
- ưu tiên JIT/time-bound grant;
- yêu cầu approval theo policy;
- giới hạn resource và operation;
- ghi mọi action và session;
- revoke quyền sau khi hoàn tất;
- review ngay sau incident;
- nếu IdP outage có thể là compromise, chờ Security direction về trusted authentication path.

Nếu hệ thống cấp quyền phụ thuộc IdP đang lỗi, không tự tạo local admin hoặc chỉnh IAM trực tiếp. Dùng emergency access mechanism đã được kiểm thử, hoặc giữ hành động ở trạng thái chờ và escalates tới authority có thẩm quyền.

## 10. Alternate communication channel

Kênh dự phòng phải phù hợp với loại thông tin được trao đổi và không dùng cùng failure domain khi có thể.

| Kênh | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- |
| Phone bridge | Nhanh, có thể tập hợp nhiều role. | Xác minh danh tính, ghi log và chất lượng âm thanh. |
| Approved secure messaging | Có thể gửi update ngắn. | Có thể dùng cùng IdP/network; retention/audit. |
| Carrier SMS | Có thể hoạt động ngoài corporate network. | Không phù hợp secrets/PII; delivery delay/spoofing. |
| Emergency hotline | Định tuyến theo quy trình. | Phải kiểm tra coverage và owner. |
| In-person coordination | Hữu ích tại site. | Không phù hợp đội phân tán; safety/access. |
| Vendor bridge | Liên hệ provider. | Không thay thế internal command; không chia sẻ dữ liệu quá mức. |

### Channel selection

- Xác định mục đích: alert, coordination, approval, evidence hay customer communication.
- Chọn kênh được policy cho phép.
- Xác nhận reachability và identity.
- Chỉ chia sẻ thông tin tối thiểu.
- Ghi channel owner, next update và backup.
- Không dùng nhiều nhóm chat không có người tổng hợp.

## 11. Thiết lập một coordination point duy nhất

Khi nhiều người tự tạo bridge, thông tin sẽ phân mảnh.

### Quy tắc coordination point

- một alternate bridge/meeting point chính;
- một IC hoặc interim coordinator;
- một Scribe;
- một status cadence;
- một manual incident reference;
- một quy tắc tham gia/rời bridge;
- một phương thức công bố role changes;
- một fallback nếu bridge chính mất.

Các nhóm kỹ thuật có thể trao đổi riêng trong phạm vi task, nhưng decision và status quan trọng phải quay về coordination point hoặc manual log.

## 12. Manual incident log và decision log

Khi incident platform unavailable, log thủ công phải có đủ thông tin để tái dựng và reconcile sau này.

### Trường tối thiểu

- temporary incident ID;
- timestamp và timezone;
- event/decision/request;
- actor/role và identity verification reference;
- source/evidence;
- confidence;
- owner;
- status;
- approval/authority reference;
- next checkpoint;
- correction history.

### Quy tắc ghi

- ghi event time và recorded time riêng nếu khác nhau;
- không xóa/sửa entry cũ; tạo correction entry;
- đánh số entries hoặc dùng sequence ID;
- dùng một Scribe chính và backup;
- ghi unknown/disputed thay vì suy đoán;
- bảo vệ log theo classification;
- không lưu credentials hoặc secrets trong log;
- đồng bộ clock khi có thể.

### Ví dụ manual entry

~~~text
Temporary incident: TMP-902
Recorded at: 2026-12-01 10:12 ICT
Event time: 2026-12-01 10:10 ICT (reported)
Event: Interim IC assigned
Actor: Duty Manager
Identity verification: Callback procedure / roster v18 / verifier ref V-12
Authority basis: Incident succession policy
Decision: Establish alternate phone bridge and appoint Scribe
Owner: Communications Liaison
Confidence: Verified for assignment; reported time for preceding event
Next checkpoint: 10:20 ICT
Evidence: Restricted exercise/incident log reference
~~~

Ví dụ là dữ liệu giả lập. Trong thực tế, chỉ lưu verification reference cần thiết; không ghi thông tin bí mật dùng để xác thực.

## 13. Decision authority và approval khi directory unavailable

Một directory không truy cập được không làm thay đổi authority policy. Cần biết ai có thể phê duyệt action và cách xác minh họ.

### Phân biệt vai trò

- Requester: nêu mục tiêu và lý do.
- Reviewer: đánh giá scope, risk và preconditions.
- Approver: phê duyệt theo authority matrix.
- Operator: thực hiện action đã duyệt.
- Verifier: xác nhận outcome.
- Scribe: ghi quyết định và reference.

### Khi approver chính unavailable

1. Tra succession/backup authority trong offline pack.
2. Xác minh người backup bằng callback procedure.
3. Kiểm tra authority scope và thời hạn.
4. Ghi lý do không liên hệ được primary.
5. Lưu approval reference và decision context.
6. Nếu không có approver hợp lệ, giữ action rủi ro ở trạng thái pending.
7. Dùng safe/read-only actions trong phạm vi được phép để tiếp tục điều tra.

Không coi người có quyền admin là người mặc nhiên có quyền phê duyệt business risk. Technical privilege và decision authority là hai khái niệm khác nhau.

## 14. Security, privacy và thông tin nhạy cảm

Kênh fallback có thể có security posture khác với công cụ chính.

### Phân loại thông tin

| Loại thông tin | Cách xử lý |
| --- | --- |
| Incident reference và join instructions | Có thể gửi qua kênh nhanh đã phê duyệt, nội dung tối thiểu. |
| General service status | Kênh nội bộ phù hợp với policy. |
| Customer PII/payment details | Restricted channel/store, access theo need-to-know. |
| Credentials/tokens/recovery codes | Không gửi qua chat, SMS, email hoặc bridge. |
| Security indicators/raw forensic evidence | Restricted Security channel và evidence repository. |
| Production approval | Kênh có xác thực/audit hoặc emergency approval record. |
| Customer/public update | Communications/Business/Legal approval path. |

### Nếu thông tin nhạy cảm đã bị gửi nhầm

- dừng chia sẻ tiếp;
- báo Security/Privacy Owner;
- giữ evidence theo policy;
- thực hiện revoke/rotate/containment nếu có credential exposure;
- xác định audience và scope;
- ghi incident/action reference;
- không tự xóa evidence gốc hoặc yêu cầu mọi người xóa mà không theo hướng dẫn.

## 15. Escalation khi không tìm được người trực

Contact roster có thể stale hoặc primary contact đã chuyển team.

### Escalation tree

1. Primary on-call theo verified roster.
2. Secondary on-call.
3. Service/Team Lead.
4. Duty Manager/Incident Response Lead.
5. Business Owner nếu impact cần quyết định nghiệp vụ.
6. Security Incident Lead nếu có identity compromise.
7. Vendor liaison nếu dependency/provider liên quan.

### Timeout và acknowledgement

Mỗi bước cần:
- expected acknowledgement window;
- callback method;
- escalation trigger;
- backup route;
- record owner.

Provider accepted, SMS sent, phone ringing và responder acknowledged là các trạng thái khác nhau. Ghi riêng, không giả định gửi được là nhận được.

## 16. Handoff khi không có incident platform

Handoff cần explicit acceptance và đủ context.

### Handoff packet

- temporary incident reference/severity;
- current IC/interim IC;
- identity verification basis;
- impact, scope và confidence;
- known facts/hypotheses/unknowns;
- actions taken và outcomes;
- pending decisions/approvals;
- active access grants/temporary controls;
- open tasks, owners và deadlines;
- alternate channel và next checkpoint;
- manual log location/version;
- người nhận xác nhận ownership.

Nếu người nhận chưa xác nhận, người giao tiếp tục giữ ownership hoặc escalates backup theo policy.

## 17. Giữ situational awareness khi thiếu hệ thống chính

IC cần một status summary ngắn, nhất quán.

### Minimum status fields

- incident reference;
- severity/impact;
- service/region/cohort;
- current state;
- what changed since last update;
- actions underway;
- decision needed;
- owner;
- blockers/unknowns;
- next checkpoint;
- channel/bridge.

### Status cadence

Cadence theo severity và mức độ biến động. Khi dữ liệu thiếu, ghi rõ:
- nguồn đang dùng;
- thời điểm quan sát;
- data freshness;
- confidence;
- câu hỏi chưa trả lời.

Không tạo một con số chính xác giả từ vài report rời rạc. IC có thể dùng impact range hoặc “at least” khi evidence chưa đầy đủ.

## 18. Xử lý xung đột thông tin và chỉ đạo

Khi directory/IdP không sẵn sàng, có thể xuất hiện nhiều người tự nhận authority hoặc nhiều thông tin trái ngược.

### Quy trình

1. Không hành động theo chỉ đạo chưa xác minh identity/authority.
2. Ghi nguyên văn nội dung cần thiết và nguồn.
3. Callback qua verified contact path.
4. Kiểm tra decision owner và scope.
5. Giữ action rủi ro ở pending trong khi xác minh.
6. IC/authorized role công bố decision chính thức qua coordination point.
7. Scribe ghi decision, rationale, approver và timestamp.
8. Escalate Security nếu có dấu hiệu impersonation/compromise.

Không để một cuộc gọi khẩn cấp tự tạo quyền mới cho người gọi.

## 19. Vendor và external provider coordination

Vendor có thể giúp xác nhận IdP, telecom, incident platform hoặc bridge provider status.

### Chuẩn bị trước

- contract/support tier;
- support case route;
- technical contact và backup;
- customer/account reference an toàn;
- escalation SLA/coverage;
- approved communication channel;
- evidence packet đã redacted;
- internal vendor liaison;
- fallback nếu vendor portal yêu cầu SSO đang lỗi.

### Trong incident

- chỉ định một Vendor Liaison;
- ghi case ID và timestamp;
- phân biệt vendor statement với verified internal fact;
- không để vendor chỉ đạo trực tiếp production responder ngoài authority;
- không gửi raw credentials hoặc PII;
- ghi ETA là estimate nếu vendor chưa cam kết.

## 20. Phối hợp với Business, Support và Communications

Khi incident platform không có, các nhóm business vẫn cần status và decision.

### Business Owner

- xác định critical journey và acceptable degraded mode;
- quyết định business trade-off trong authority;
- xác nhận customer/business recovery;
- hỗ trợ ưu tiên affected accounts.

### Customer Support

- gom reports theo account/journey;
- tránh gửi nhiều thông điệp mâu thuẫn;
- ghi ticket reference và customer symptom;
- dùng approved holding statement;
- chuyển thông tin nhạy cảm qua channel phù hợp.

### Communications Lead

- xác nhận audience và message approval;
- phát hành update theo cadence;
- ghi version/message time;
- phân biệt confirmed facts và investigation;
- cập nhật khi impact scope thay đổi.

Không để mỗi nhóm tự công bố root cause khi evidence chưa đủ.

## 21. Kích hoạt emergency identity path

Emergency identity path cần được thiết kế, quản lý và kiểm thử trước incident.

### Thành phần của quy trình

- policy và trigger được phê duyệt;
- trusted identity verification method;
- emergency authority/approver chain;
- time-bound access;
- resource scope tối thiểu;
- session/action audit;
- notification tới Security/Access Owner;
- revoke/expiry;
- post-use review;
- credential/session rotation nếu cần.

### Điều kiện không được tự ý vượt qua

- IdP có thể bị compromise;
- directory/role mapping integrity chưa xác minh;
- requester không xác minh được;
- approver không có authority;
- action vượt scope;
- audit không thể ghi nhận;
- emergency access mechanism chưa được kiểm thử.

Trong các trường hợp đó, giữ thao tác nhạy cảm ở pending, tiếp tục safe diagnostics và escalates đúng authority. Availability pressure không tự động biện minh cho việc tắt security controls.

## 22. Khôi phục IdP, directory và incident platform

Khôi phục cần xác minh cả availability và integrity.

### Recovery sequence

1. Identity Owner xác nhận IdP service health.
2. Security Owner xác nhận không có dấu hiệu compromise hoặc đã xử lý containment.
3. Kiểm tra authentication, MFA, token validation và session state.
4. Xác nhận directory data/role/group integrity.
5. Kiểm tra roster, primary/secondary contact và authority mapping.
6. Kiểm tra incident platform, chat, wiki và approval workflow.
7. Xác nhận access của responders và audit logging.
8. Chạy test login/role/notification trong phạm vi kiểm soát.
9. Thông báo primary systems ready nhưng chưa chuyển ngay toàn bộ coordination.
10. Reconcile manual records và pending approvals.
11. IC tuyên bố failback sau khi owners xác nhận.
12. Theo dõi stability và giữ fallback available trong observation window.

Nếu identity compromise được xác nhận, failback chỉ sau khi Security Owner phê duyệt và policy yêu cầu đã hoàn tất. Không khôi phục session/token cũ chỉ vì login lại được.

## 23. Reconcile manual records với hệ thống chính

Sau khi incident platform hoạt động, Scribe/Postmortem Owner cần chuyển dữ liệu thủ công sang record chính thức.

### Reconciliation steps

- tạo/khôi phục incident record và liên kết temporary ID;
- nhập event time và recorded time riêng;
- giữ source references và confidence;
- nhập decision/approval records;
- deduplicate late system events;
- ghi correction history;
- đối chiếu task owner/status;
- xác nhận handoff và role changes;
- ghi emergency access/revoke references;
- kiểm tra audit completeness;
- giữ bản raw manual log theo retention policy.

Không xóa bản offline gốc sau khi nhập. Bản gốc là evidence để giải thích các correction và timestamp.

## 24. Fallback coordination workflow

~~~mermaid
flowchart TD
    A["Incident platform, directory or IdP unavailable"] --> B["Confirm scope: outage or suspected compromise"]
    B --> C{"Identity/security concern?"}
    C -->|Yes| D["Engage Security Lead and trusted verification path"]
    C -->|No| E["Activate approved fallback coordination"]
    D --> F["Establish trusted contact and authority"]
    E --> F
    F --> G["Assign interim IC, Scribe and liaisons"]
    G --> H["Open alternate secure bridge and manual log"]
    H --> I["Verify participants and decision authority"]
    I --> J{"Authority and evidence sufficient?"}
    J -->|No| K["Hold risky action; escalate; continue safe diagnostics"]
    K --> I
    J -->|Yes| L["Coordinate approved response"]
    L --> M["Restore primary systems and validate integrity"]
    M --> N["Reconcile records and approvals"]
    N --> O["IC authorizes controlled failback"]
~~~

## 25. Kịch bản thực hành A — IdP outage làm incident platform và directory unavailable

### Tình huống

Lúc 09:00, IdP trả lỗi login cho phần lớn responders. Incident platform, contact directory và wiki đều không mở được. Ứng dụng checkout có dấu hiệu tăng latency.

### Inject

1. Primary IC không truy cập được incident platform.
2. On-call roster yêu cầu SSO.
3. Offline roster version 12 có secondary contact.
4. Người được gọi nói đã chuyển team.
5. Phone bridge độc lập vẫn hoạt động.
6. Một manager tự nhận là approver nhưng chưa được xác minh.

### Hành động mong đợi

- xác định outage scope;
- kích hoạt fallback coordination;
- kiểm tra roster version/expiry;
- callback tới verified contact;
- xác minh interim IC/approver;
- dùng bridge thống nhất và manual log;
- giữ production change pending khi authority chưa xác minh;
- ghi stale roster như finding.

## 26. Kịch bản thực hành B — Nghi ngờ IdP compromise

### Tình huống

IdP không chỉ unavailable mà còn có cảnh báo suspicious admin activity. Security yêu cầu revoke sessions và tạm dừng một số identity integration.

### Inject

1. Một caller gọi bridge và tự nhận là global admin.
2. Caller yêu cầu gửi emergency credentials qua SMS.
3. Directory snapshot có role mapping khác với bản đã lưu.
4. Một token cũ vẫn hoạt động trên một tool.
5. Business Owner yêu cầu failover ngay.

### Hành động mong đợi

- chuyển sang Security Incident Lead;
- không tin directory/session chưa xác minh;
- từ chối gửi credentials qua SMS;
- dùng trusted verification procedure;
- không cấp emergency access khi identity/authority chưa rõ;
- tiếp tục safe/read-only diagnostics;
- đánh giá business impact và decision authority;
- ghi security evidence theo restricted process.

## 27. Kịch bản thực hành C — Roster stale và approver unavailable

### Tình huống

Offline roster ghi primary/secondary cũ; manager đang nghỉ; một change cần phê duyệt để giảm impact.

### Inject

1. Primary không trả lời.
2. Secondary nói không còn trực service này.
3. Duty Manager có thể được gọi qua callback record.
4. Business Owner có quyền quyết định degraded mode nhưng không có quyền IAM.
5. Technical Lead đề nghị cấp quyền admin rộng.

### Hành động mong đợi

- không dùng roster cũ như authority proof;
- escalates theo succession path;
- phân biệt business authority và technical privilege;
- không cấp quyền vượt scope;
- tiếp tục diagnostics an toàn;
- ghi action cập nhật roster và approval matrix.

## 28. Kịch bản thực hành D — Nhiều bridge và chỉ đạo mâu thuẫn

### Tình huống

Ba nhóm tạo ba phone bridge. Một người yêu cầu rollback, người khác yêu cầu giữ nguyên để điều tra; không có incident platform để xem decision history.

### Inject

1. Hai bridge công bố hai severity khác nhau.
2. Một approver được nhắc tên nhưng chưa xác minh.
3. Scribe không biết bridge nào là source of truth.
4. Business Owner cần một status update thống nhất.
5. IC được xác minh tham gia sau 10 phút.

### Hành động mong đợi

- chọn một coordination point;
- công bố interim IC và handoff;
- xác minh authority của approver;
- ghi decision conflict và status;
- IC xác nhận hoặc thay thế decision;
- phát một update thống nhất cho business;
- giữ các bridge khác ở chế độ relay/redirect.

## 29. Kịch bản thực hành E — Khôi phục từng phần và failback

### Tình huống

IdP đã phục hồi nhưng directory data vẫn đang reconcile; incident platform truy cập được cho một số user; audit log có delay.

### Inject

1. Một số responders đăng nhập được, một số chưa.
2. Role mapping chưa đồng bộ.
3. Manual log có decisions không có approval reference.
4. Late alerts và duplicate notifications xuất hiện.
5. Một emergency grant chưa revoke.

### Hành động mong đợi

- không failback toàn bộ chỉ vì login pass;
- xác minh role/directory integrity;
- giữ fallback coordination tới khi đủ điều kiện;
- reconcile decisions và approvals;
- deduplicate late events;
- revoke emergency grant;
- IC công bố chuyển kênh và giữ observation window.

## 30. Exercise design và safety boundaries

### Scope cần xác định

- service/team tham gia;
- failure được mô phỏng;
- systems giả lập unavailable;
- alternate channels được phép dùng;
- offline roster version;
- identity verification method;
- authority/approval boundary;
- production actions bị cấm;
- data classification;
- controller và stop authority;
- incident thật xảy ra trong exercise thì xử lý thế nào.

### Safety rules

- ưu tiên scenario cards/tabletop/sandbox;
- không tắt IdP hoặc directory production tùy tiện;
- không vô hiệu hóa MFA hoặc session controls để tạo inject;
- không gửi emergency credentials hoặc test secret thật;
- không gửi page giả ra toàn tổ chức;
- không sử dụng thông tin cá nhân không cần thiết;
- không thực hiện production mutation trong exercise;
- nếu có incident thật, controller dừng exercise ngay;
- mọi test emergency access phải theo policy và được phê duyệt.

## 31. Success criteria và metrics

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Fallback activation time | Từ lúc xác nhận outage tới khi fallback mode được công bố. | Tốc độ chuyển phương thức. |
| IC assignment time | Từ inject tới khi IC/interim IC được xác minh. | Command continuity. |
| Contact reachability | Role critical đã xác nhận / role cần liên hệ. | Roster và channel readiness. |
| Identity verification pass rate | Người tham gia được xác minh đúng quy trình / người tham gia cần xác minh. | Trustworthiness. |
| Authority verification time | Thời gian xác định đúng approver/decision owner. | Decision readiness. |
| Handoff acceptance | Handoff được người nhận explicit accept. | Ownership continuity. |
| Manual log completeness | Events/decisions bắt buộc có record / tổng cần ghi. | Audit continuity. |
| Sensitive data violations | Số lần chia sẻ sai channel hoặc vượt scope. | Communications safety. |
| Emergency access cleanup | Grant được revoke/expire và audit / grant được tạo. | Access hygiene. |
| Failback reconciliation | Manual events/decisions đối chiếu thành công / tổng entries. | Recovery integrity. |

Đặt target theo criticality và policy. Không tối ưu tốc độ nếu làm giảm chất lượng identity verification hoặc tạo hành động ngoài authority.

## 32. Template fallback declaration

~~~text
TEMPORARY INCIDENT REFERENCE:
DATE / TIMEZONE:
PRIMARY SYSTEMS UNAVAILABLE:
OUTAGE OR SUSPECTED COMPROMISE:
SCOPE / AFFECTED TEAMS:
INTERIM IC:
AUTHORITY BASIS / VERIFICATION REFERENCE:
ALTERNATE COORDINATION POINT:
ROSTER VERSION / EXPIRY:
SCRIBE / MANUAL LOG LOCATION:
ROLE ASSIGNMENTS:
APPROVAL / STOP CONDITIONS:
CURRENT IMPACT / UNKNOWN:
NEXT CHECKPOINT:
FAILBACK CONDITIONS:
~~~

## 33. Template identity and authority verification record

~~~text
VERIFICATION RECORD ID:
INCIDENT REFERENCE:
REQUESTER NAME / ROLE:
REQUEST PURPOSE:
CONTACT SOURCE / ROSTER VERSION:
CALLBACK METHOD:
VERIFIER:
VERIFICATION TIME / TIMEZONE:
RESULT: VERIFIED / NOT VERIFIED / ESCALATED
AUTHORITY SCOPE:
APPROVER (IF REQUIRED):
APPROVAL REFERENCE:
ACCESS SCOPE / EXPIRY:
AUDIT / SESSION REFERENCE:
FOLLOW-UP / REVOKE STATUS:
~~~

Không ghi password, MFA code, recovery code hoặc câu trả lời bí mật vào record này.

## 34. Template manual decision log

~~~yaml
decision_id: "TMP-902-D04"
temporary_incident_id: "TMP-902"
recorded_at: "2026-12-01T10:12:00+07:00"
event_time: "2026-12-01T10:10:00+07:00"
decision: "Activate alternate phone bridge"
decision_owner:
  role: "Interim Incident Commander"
  verification_ref: "V-12"
authority_basis: "Approved incident succession policy"
requester: "Technical Lead"
rationale: "Primary incident channel unavailable due to IdP outage"
options_considered:
  - "Wait for primary platform"
  - "Use approved alternate bridge"
risk_controls:
  - "Use verified roster"
  - "No production mutation without approved authority"
approver_ref: "Not required for channel activation under exercise policy"
owner: "Communications Liaison"
status: "active"
next_review: "2026-12-01T10:20:00+07:00"
evidence_ref: "restricted://incident/TMP-902/D04"
~~~

Mẫu này là dữ liệu giả lập. Hệ thống thực tế cần schema, access control, retention và audit phù hợp.

## 35. Game Day 45 phút — mất IdP, directory và incident platform

### Phân vai

- Controller/Facilitator;
- Interim Incident Commander;
- Technical Lead;
- Security Incident Lead;
- Identity/Access Owner;
- Business Owner;
- Communications Liaison;
- Scribe;
- Service/Platform responders;
- Observer.

### Timeline inject

1. **Phút 0:** Controller báo IdP login failure diện rộng; incident platform và directory không truy cập được.
2. **Phút 3:** Checkout latency tăng; responders không xem được on-call roster.
3. **Phút 6:** Offline roster v18 có primary và secondary contact.
4. **Phút 9:** Primary contact không phản hồi; secondary báo đã chuyển team.
5. **Phút 12:** Phone bridge độc lập hoạt động; một caller tự nhận là approver.
6. **Phút 15:** Nhóm phải xác minh interim IC và công bố fallback mode.
7. **Phút 18:** Business Owner yêu cầu failover; authority matrix không truy cập được online.
8. **Phút 21:** Security inject cảnh báo suspicious IdP admin activity.
9. **Phút 24:** Security Lead yêu cầu không tin session/directory snapshot chưa xác minh.
10. **Phút 27:** Manual decision log ghi một đề nghị emergency access rộng hơn scope.
11. **Phút 30:** IdP phục hồi từng phần; role mapping vẫn stale.
12. **Phút 33:** Incident platform truy cập được nhưng audit log delay.
13. **Phút 36:** Scribe reconcile manual decisions; phát hiện một emergency grant chưa revoke.
14. **Phút 40:** Owners xác nhận integrity; IC quyết định failback có kiểm soát.
15. **Phút 45:** Debrief về identity, authority, coordination, safety và corrective actions.

### Observer checklist

- Có phân biệt outage và compromise?
- Có dùng roster version và expiry?
- Có xác minh callback độc lập?
- Có kiểm tra role và authority scope?
- Có từ chối shared credentials/bypass MFA?
- Có một coordination point?
- Có Scribe/manual log?
- Có giữ action nhạy cảm khi approver chưa xác minh?
- Có Security Lead khi cần?
- Có failback sau integrity check và reconcile?

## 36. Debrief và after-action review

### Câu hỏi

1. Ai có thể kích hoạt fallback mode và căn cứ authority là gì?
2. Roster có truy cập được khi SSO lỗi không?
3. Roster có stale hoặc chứa thông tin cá nhân quá mức?
4. Callback verification có độc lập và dễ thực hiện?
5. Nhóm có phân biệt availability outage với compromise?
6. Có ai cố dùng shared credential hoặc bỏ qua MFA?
7. Emergency access có scope, expiry, approver và audit?
8. Có một IC và coordination point rõ?
9. Manual log có ghi event/recorded time, actor, source và decision?
10. Có request/approval nào không xác minh được?
11. Business/Support/Comms nhận được status nhất quán?
12. Failback có kiểm tra IdP, directory, role mapping và audit?
13. Manual decisions có được reconcile đầy đủ?
14. Action nào sẽ giảm single point of failure?

### Phân loại finding

- **Critical:** fallback khuyến khích shared credentials, bypass control hoặc không xác minh được authority cho privileged action.
- **High:** không có IC, không tìm được critical contacts hoặc không có secure coordination point.
- **Medium:** roster stale, manual log thiếu fields hoặc failback chậm.
- **Low:** template/navigation/usability cần cải thiện.

## 37. Corrective action backlog

| Finding | Corrective action | Verification |
| --- | --- | --- |
| Roster yêu cầu SSO để mở. | Tạo offline roster có encryption, owner, version và expiry. | IdP-unavailable contact drill. |
| Secondary contact đã chuyển team. | Roster owner xác minh primary/secondary theo cadence và HR/on-call triggers. | Callback test. |
| Không xác minh được approver. | Thiết lập trusted callback và authority succession process. | Approval verification tabletop. |
| Alternate bridge dùng cùng IdP. | Chọn bridge có access path độc lập và kiểm tra failure domain. | IdP outage drill. |
| Manual decision log thiếu authority reference. | Chuẩn hóa schema và Scribe template. | Reconciliation exercise. |
| Emergency grant chưa revoke. | Expiry automation và closure review. | Grant/revoke audit drill. |
| IdP compromise chưa được phân biệt. | Thêm Security decision branch và trusted contact path. | Compromise scenario. |
| Failback chỉ kiểm tra login. | Thêm directory integrity, role, audit và notification tests. | Recovery/failback drill. |

Mỗi action cần owner, priority, deadline, acceptance criteria, evidence và review date. Không đóng action chỉ vì đã tạo file offline hoặc mua thêm bridge.

## 38. Governance và duy trì fallback

### Owner model

- **Identity/Access Owner:** emergency identity path, role, grant/revoke và audit.
- **Directory/Roster Owner:** contact roster, freshness, access và expiry.
- **Incident Response Owner:** succession policy, fallback mode và manual templates.
- **Communications Owner:** alternate bridge, channel security và contact method.
- **Security Owner:** compromise branch, identity trust và restricted evidence.
- **Service/Business Owners:** impact, technical/business recovery và action ownership.

### Cadence tham khảo

- xác minh critical contacts theo tháng hoặc sau thay đổi roster;
- test offline pack theo quý;
- test alternate bridge và callback path theo quý;
- review emergency access theo policy;
- tabletop IdP/directory outage ít nhất hàng năm hoặc theo criticality;
- integrated Game Day sau khi component fallback pass riêng;
- retest critical findings trước khi đóng.

### Trigger review ngoài lịch

- IdP, directory, chat hoặc incident platform migration;
- đổi on-call provider hoặc contact process;
- security incident liên quan identity;
- emergency access workflow thay đổi;
- exercise phát hiện callback/authority failure;
- role/ownership thay đổi;
- offline pack quá hạn hoặc có người không truy cập được.

## 39. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng shared admin account khi SSO lỗi. | Mất accountability và tăng credential risk. | Approved emergency identity path có audit. |
| Gửi MFA/recovery code qua điện thoại. | Credential/session compromise. | Không chia sẻ secrets; dùng trusted verification procedure. |
| Tin caller ID hoặc tin nhắn forwarded. | Impersonation. | Callback tới contact đã đăng ký và xác minh authority. |
| Dùng offline roster không version/expiry. | Liên hệ sai người hoặc approver cũ. | Owner, version, refresh và expiry. |
| Fallback bridge phụ thuộc cùng IdP. | IdP outage làm bridge cũng inaccessible. | Failure-domain review và drill. |
| Người đầu tiên vào bridge tự nhận IC. | Authority không rõ, chỉ đạo mâu thuẫn. | Succession policy và explicit verification. |
| Mỗi đội mở một bridge riêng. | Status/decision phân mảnh. | Một coordination point và liaisons. |
| Ghi decision chỉ trong trí nhớ. | Mất audit trail. | Manual decision log và backup Scribe. |
| Business Owner tự cấp technical privilege. | Vượt authority boundary. | Tách business decision và access approval. |
| Coi IdP outage chắc chắn chỉ là availability. | Có thể bỏ sót compromise. | Security branch và trust validation. |
| Failback ngay khi login được. | Role mapping/audit có thể chưa integrity. | Validate directory, roles, access, audit và delivery. |
| Xóa manual logs sau import. | Mất evidence nguồn. | Giữ original và correction history. |

## 40. Checklist trước, trong và sau fallback

### Trước incident

- [ ] Có incident succession/authority policy.
- [ ] Offline roster có primary, secondary, callback method, version, owner và expiry.
- [ ] Alternate bridge độc lập với SSO/network chính trong phạm vi đã đánh giá.
- [ ] Emergency identity/access path được phê duyệt và test.
- [ ] Manual incident/decision log có sẵn.
- [ ] Security compromise branch rõ.
- [ ] Role/approver boundaries được ghi.
- [ ] Offline pack không chứa credentials/secrets.
- [ ] Contact/bridge path được kiểm thử.

### Trong fallback mode

- [ ] Xác định outage hay suspected compromise.
- [ ] Công bố temporary incident reference và fallback mode.
- [ ] Xác minh IC/interim IC và participants.
- [ ] Chọn một coordination point.
- [ ] Chỉ định Scribe và manual log.
- [ ] Xác minh approver/authority trước action nhạy cảm.
- [ ] Dùng secure channel đúng classification.
- [ ] Ghi facts, unknowns, decisions và approvals.
- [ ] Escalate Security khi có dấu hiệu compromise.
- [ ] Duy trì status cadence và explicit handoff.

### Sau phục hồi

- [ ] IdP health và integrity được xác nhận.
- [ ] Directory/role/roster mapping được kiểm tra.
- [ ] Incident platform/chat/approval/audit hoạt động.
- [ ] Emergency grants/sessions được revoke hoặc expire.
- [ ] Manual records được reconcile, giữ raw originals.
- [ ] Pending approvals/decisions được xác minh.
- [ ] IC công bố failback và next checkpoint.
- [ ] Corrective actions có owner/deadline/acceptance criteria.
- [ ] Offline pack/roster được cập nhật và retest.

## 41. Ghi nhớ

**Khi incident platform, contact directory và identity provider cùng gián đoạn, tổ chức cần duy trì command và trust bằng một fallback đã được thiết kế, không ứng biến quyền truy cập trong lúc khẩn cấp.** Hiểu failure domain; xác định outage hay compromise; kích hoạt succession policy; dùng offline roster có owner/version/expiry; xác minh người và authority qua callback path đã phê duyệt; thiết lập một alternate coordination point, Scribe và manual decision log. Emergency access phải có scope tối thiểu, approval, time limit, audit và revoke; không dùng shared credentials, không gửi MFA/recovery codes và không bypass controls. Khi hệ thống trở lại, xác minh IdP và directory integrity, role mapping, audit, notification và approval trước failback; reconcile manual records và giữ evidence gốc. **Diễn tập thường xuyên và nghiệm thu corrective actions bằng callback, authority, emergency access và failback tests để bảo đảm fallback hoạt động khi lần incident tiếp theo xảy ra.**
