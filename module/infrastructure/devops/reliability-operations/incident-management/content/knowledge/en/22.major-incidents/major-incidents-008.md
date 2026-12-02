# Duy trì kênh phối hợp dự phòng khi công cụ nội bộ không hoạt động

02:13 UTC. Một major incident làm API đăng nhập của nền tảng nội bộ lỗi diện rộng. Công cụ chat doanh nghiệp không tải được; bảng incident và kho runbook yêu cầu cùng một identity provider nên phần lớn người trực không truy cập được. Một số kỹ sư vẫn nhìn thấy dashboard monitoring, nhưng không thể tìm được bridge link hoặc danh sách liên hệ. Alert vẫn phát, dịch vụ khách hàng vẫn chịu ảnh hưởng, còn nhóm ứng phó bắt đầu gọi nhau qua những số điện thoại cũ trong lịch cá nhân.

Đây là một sự cố kép: công cụ dùng để điều phối đang hỏng đúng lúc tổ chức cần phối hợp nhất. Nếu mọi người tự tạo nhóm chat mới, thông tin và quyết định sẽ phân tán. Nếu gửi toàn bộ log, danh sách khách hàng hay thông tin xác thực qua SMS hoặc ứng dụng cá nhân chưa được phê duyệt, tổ chức có thể biến một outage thành sự cố bảo mật. Nếu chờ công cụ chính trở lại mới tiếp tục Incident Command, thời gian gián đoạn và rủi ro sẽ tăng.

Vì vậy, **kênh dự phòng phải được thiết kế, phê duyệt, lưu trữ và diễn tập trước sự cố**. Không thể coi việc “có số điện thoại của nhau” là một kế hoạch liên lạc. Một cơ chế dự phòng tốt cần có đường truy cập độc lập với hệ thống đang lỗi, danh bạ theo vai trò, người có quyền kích hoạt, quy tắc xác thực người tham gia, cách ghi nhận quyết định khi không có ticket/chat, và quy trình đồng bộ trở lại khi công cụ chính phục hồi.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào việc **duy trì chỉ huy, liên lạc và ghi nhận quyết định khi công cụ phối hợp nội bộ không thể sử dụng hoặc không còn đáng tin cậy**.

> **Nguyên tắc cốt lõi:** Kênh dự phòng phải độc lập đủ với failure domain của kênh chính, được kích hoạt theo ngưỡng rõ ràng, chỉ dùng cho mục đích và mức dữ liệu đã phê duyệt, có người quản lý và có cách quay về một nguồn thông tin chuẩn. “Dự phòng” không đồng nghĩa “dùng bất kỳ ứng dụng nào còn mở được”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt sự cố công cụ cộng tác, sự cố danh tính, sự cố mạng và sự cố bảo mật làm mất độ tin cậy của kênh.
2. Phân tích dependency/failure domain để chọn kênh dự phòng thực sự độc lập.
3. Thiết kế channel matrix gồm primary, secondary, out-of-band, owner, audience, mức dữ liệu và giới hạn sử dụng.
4. Xác định ai được kích hoạt failover, tiêu chí chuyển kênh và điều kiện quay lại.
5. Tổ chức Incident Command bằng voice bridge, điện thoại hoặc phương thức offline được phê duyệt.
6. Xác thực người tham gia và chia sẻ thông tin theo least privilege khi kênh chính không khả dụng.
7. Duy trì incident log, decision register, action register và stakeholder updates trong chế độ degraded.
8. Giảm nhiễu, tránh nhiều nhóm chat/bridge song song và bảo đảm thông tin được ACK.
9. Đồng bộ lại quyết định, timeline và bằng chứng khi công cụ chính phục hồi.
10. Diễn tập, đo lường và cải tiến khả năng duy trì phối hợp khi xảy ra gián đoạn công cụ.

## 2. Nhận diện loại hỏng: không phải mọi “không vào được chat” đều giống nhau

Trước khi chuyển kênh, IC hoặc người được ủy quyền cần xác định **công cụ không khả dụng, đường truy cập không khả dụng hay chính kênh đã mất độ tin cậy**. Cách phân loại quyết định phương án an toàn.

### 2.1. Các failure mode phổ biến

| Failure mode | Dấu hiệu | Hệ quả đối với phối hợp | Hướng xử lý |
| --- | --- | --- | --- |
| Ứng dụng cộng tác outage | Chat/incident workspace timeout hoặc lỗi dịch vụ | Không gửi/đọc tin, không xem lịch sử | Chuyển sang kênh đã đăng ký độc lập |
| Identity/SSO outage | Ứng dụng còn hoạt động nhưng đăng nhập thất bại | Nhiều công cụ cùng lúc không truy cập được | Dùng phương thức out-of-band có xác thực và quyền riêng |
| Mạng/VPN/DNS lỗi | Chỉ một số địa điểm hoặc nhóm không kết nối | Liên lạc bị chia cắt theo vùng | Dùng voice/mobile hoặc kênh alternate network đã kiểm thử |
| Thiết bị hoặc endpoint lỗi | Một số người không dùng được laptop/softphone | Người trực bị cô lập | Backup device/contact method theo kế hoạch |
| Telecom/carrier outage | Gọi/SMS lỗi theo vùng hoặc nhà mạng | Phone tree/voice bridge mất một phần | Dùng provider/medium khác nếu đã phê duyệt |
| Cloud/provider outage | Nhiều dịch vụ SaaS có cùng dependency gặp lỗi | Primary và backup có thể cùng hỏng | Chọn đường độc lập về provider/identity/network |
| Kênh bị nghi xâm nhập | Tài khoản lạ, nội dung bị sửa, link đáng ngờ, cảnh báo bảo mật | Không còn tin cậy về confidentiality/integrity | Dừng dùng kênh nghi vấn; kích hoạt security response và out-of-band |
| Thiếu quyền/cấu hình | Người trực không có group, số gọi hoặc bridge PIN | Kênh tồn tại nhưng không thể dùng | Dùng backup contact và xử lý access sau incident |

### 2.2. Phân biệt unavailable với compromised

- **Unavailable:** hệ thống không phản hồi hoặc không thể truy cập. Có thể chuyển sang phương án khác mà không mặc định dữ liệu trên kênh đã bị lộ.
- **Degraded:** một phần tính năng hoặc một phần người dùng không truy cập được. Cần xác định phạm vi và quyết định có chuyển toàn bộ hay chỉ nhóm bị ảnh hưởng.
- **Compromised/suspected compromised:** có dấu hiệu mất confidentiality, integrity hoặc control. Không chỉ chuyển ứng dụng; phải ngừng tin cậy session, link, account, file, contact hoặc thông tin được cung cấp từ kênh nghi vấn theo hướng dẫn Security.

Khi nghi ngờ kênh bị xâm nhập, **không gửi bridge link mới hoặc mã truy cập qua chính kênh đó**. Dùng danh bạ và quy trình xác minh đã lưu độc lập, báo Security và bảo toàn bằng chứng theo quy trình. Không tự ý xóa lịch sử, reset thiết bị hay điều tra vượt quyền.

### 2.3. Câu hỏi chẩn đoán nhanh

1. Chỉ ứng dụng chat hỏng hay cả SSO, VPN, DNS, email?
2. Có nhóm/vùng nào vẫn truy cập được? Họ có thể làm relay an toàn hay không?
3. Kênh chính chỉ unavailable hay đã bị nghi xâm nhập?
4. Kênh dự phòng có dùng chung identity provider, mạng, thiết bị hoặc cloud region không?
5. Có phương thức liên lạc ngoài băng nào đã được phê duyệt và có sẵn danh bạ?
6. Người trực có thể nhận và xác nhận một thông điệp khẩn qua phương thức đó?
7. Có hạn chế privacy, data residency, customer confidentiality hoặc contract không?

Không mất quá nhiều thời gian tranh luận nguyên nhân của công cụ. Nếu major incident đang diễn ra và ngưỡng failover đã đạt, hãy chuyển kênh trong khi nhóm kỹ thuật tiếp tục điều tra dependency.

## 3. Kiến trúc kênh: primary, secondary và out-of-band

### 3.1. Ba lớp kênh

- **Primary channel:** công cụ mặc định cho Incident Command, incident room, timeline, action và decision records.
- **Secondary channel:** công cụ thay thế cho một phần hoặc toàn bộ chức năng primary; có thể là ứng dụng cộng tác thứ hai, bridge voice hoặc một hệ thống status khác đã được phê duyệt.
- **Out-of-band channel:** đường liên lạc không phụ thuộc vào hệ thống đang gặp lỗi; thường sử dụng một failure domain khác về identity, network, provider hoặc thiết bị. Đây là lớp đặc biệt quan trọng khi SSO/corporate network bị gián đoạn hoặc kênh chính không còn đáng tin cậy.

Một kênh chỉ khác tên ứng dụng nhưng dùng cùng SSO, cùng tenant, cùng DNS hoặc cùng đường mạng có thể **không phải phương án độc lập**.

### 3.2. Phân tích dependency và failure domain

Ví dụ sơ đồ:

~~~mermaid
flowchart TD
    IC["Incident Command"]
    P["Primary: collaboration suite"]
    ID["Corporate IdP / SSO"]
    NET["Corporate network / VPN / DNS"]
    B["Backup: alternate collaboration app"]
    VO["Out-of-band: approved voice bridge"]
    MOB["Mobile carrier / alternate device"]
    OFF["Offline contact tree / sealed runbook"]
    IC --> P
    P --> ID
    P --> NET
    IC --> B
    B --> ID
    B --> NET
    IC --> VO
    VO --> MOB
    IC --> OFF
    OFF --> MOB
~~~

Trong sơ đồ này, backup collaboration app vẫn phụ thuộc corporate IdP và network. Nếu sự cố là outage SSO hoặc VPN, B có thể hỏng cùng P. Voice bridge qua mobile carrier và offline contact tree có thể cung cấp failure domain khác, nhưng cũng phải kiểm tra phụ thuộc thiết bị, nhà mạng, nguồn điện và danh bạ.

### 3.3. Kiểm tra độc lập thực chất

Với mỗi kênh, ghi rõ:

- Identity/authentication: SSO, local account, certificate, MFA, guest access?
- Network: corporate LAN, VPN, public internet, mobile data, PSTN?
- Provider/region/tenant: có dùng chung nền tảng hoặc control plane?
- Endpoint: laptop, managed mobile, backup handset, fixed phone?
- Directory: contact list nằm ở cùng cloud drive hay có bản offline được bảo vệ?
- Power: thiết bị/điểm truy cập có phụ thuộc nguồn điện chung?
- Access: ai có quyền tạo bridge, cấp guest access, mở conference?
- Security: kênh được phê duyệt cho dữ liệu loại nào?

Không cần mọi đường phải độc lập tuyệt đối. Mục tiêu là biết failure domain nào được giảm thiểu, rủi ro chung còn lại là gì và phương án kế tiếp nếu cả hai đường thất bại.

### 3.4. Channel register mẫu

| ID | Mục đích | Kênh | Failure domain | Audience | Mức dữ liệu | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| CH-01 | Command và records | Primary incident workspace | SaaS + IdP + corporate network | Incident team | Theo phân loại nội bộ | Incident Tool Owner |
| CH-02 | Họp điều phối | Approved voice bridge | Voice provider + telephony | IC, leads, liaisons | Không đọc dữ liệu nhạy cảm không cần thiết | Bridge Coordinator |
| CH-03 | Gọi khẩn | Role-based phone tree | Mobile/PSTN carrier | Primary/backup responders | Chỉ thông tin kích hoạt và ACK | On-call Coordinator |
| CH-04 | Cập nhật ngắn | Approved secure mobile messaging | Provider/identity đã đánh giá | Incident roles | Chỉ status tối thiểu được phép | Communications Lead |
| CH-05 | Hồ sơ offline | Protected emergency contact pack | Bản sao được bảo vệ, ngoài primary workspace | Người được ủy quyền | Contact/role và hướng dẫn | Continuity Owner |
| CH-06 | Status cho người dùng | Approved public status channel | Public provider/CDN | Customers/partners | Nội dung đã duyệt | Communications Lead |

Tên CH và ví dụ công cụ chỉ minh họa cấu trúc. Tổ chức phải điền hệ thống thật, kiểm tra hợp đồng, security approval, data classification và contact owner. Không ghi bridge PIN, password hoặc recovery code trong channel register mở.

## 4. Quyền kích hoạt và trách nhiệm trong chế độ dự phòng

### 4.1. Incident Commander

IC hoặc người được ủy quyền theo policy:
- Quyết định kích hoạt chế độ phối hợp dự phòng khi đạt trigger.
- Chỉ định channel owner/bridge coordinator, Scribe và liaisons.
- Chọn mức chuyển: một workstream, toàn command team hay toàn tổ chức.
- Duy trì severity, impact, objectives, cadence và escalation.
- Xác nhận mọi quyết định quan trọng được ghi lại ở nơi phù hợp.
- Cho phép switchback khi công cụ chính được xác minh an toàn và ổn định.

IC không phải tự cấu hình mọi công cụ, cũng không tự phê duyệt ngoại lệ bảo mật hoặc chia sẻ dữ liệu.

### 4.2. Bridge Coordinator / Channel Owner

Người được giao quản lý kênh:
- Mở bridge theo quy trình, kiểm tra quyền truy cập và phương án host backup.
- Phát thông tin tham gia qua kênh đã phê duyệt.
- Xác minh người tham gia, quản lý join/leave và giữ bridge có trật tự.
- Nhắc cadence, yêu cầu người phát biểu nêu role và action.
- Không cho người lạ tự động nhận quyền host hoặc chia sẻ màn hình/ghi âm khi chưa được phép.
- Duy trì phương án bridge dự phòng nếu nhà cung cấp voice bị lỗi.

### 4.3. Scribe

Scribe giữ bản ghi tối thiểu nhưng có thể truy nguyên:
- Mốc thời gian UTC, sự kiện và nguồn.
- Impact, unknowns và confidence.
- Decision ID, người có quyền chốt, thời điểm và phạm vi.
- Action ID, owner, due time và trạng thái.
- Stakeholder updates đã gửi, audience và ACK.
- Thay đổi kênh, lý do, người kích hoạt và thời gian.

Nếu công cụ ghi nhận không hoạt động, dùng mẫu offline được bảo vệ. Không ghi bí mật hoặc dữ liệu cá nhân không cần thiết vào giấy/thiết bị cá nhân.

### 4.4. Security/IT Operations và Continuity Owner

- Security đánh giá kênh nghi bị xâm nhập, data sharing và identity verification.
- IT/Workplace Operations xác nhận outage phạm vi công cụ, khả năng truy cập và ETA nếu có căn cứ.
- Continuity Owner duy trì danh bạ dự phòng, bridge instructions, bản runbook offline và lịch diễn tập.
- Communications Lead duy trì nội dung phù hợp audience và correction path.
- Service/Business Liaisons tiếp tục cung cấp impact và decision needs.

### 4.5. Ma trận quyền tham khảo

| Hoạt động | IC | Channel Owner | Scribe | Security | Continuity/IT |
| --- | --- | --- | --- | --- | --- |
| Kích hoạt failover | A/R theo policy | C | I | C nếu có security concern | C |
| Mở bridge được phê duyệt | A | R | I | C nếu cần | C |
| Xác minh kênh compromised | C | I | I | A/R | C |
| Chọn loại dữ liệu được chia sẻ | C | I | I | A/C theo policy | C |
| Ghi quyết định/action | A về nội dung | C | R | C nếu liên quan | I |
| Cập nhật danh bạ và runbook | I | C | I | C | A/R |
| Chuyển về primary | A theo policy | R kiểm tra kênh | R đồng bộ records | C nếu security incident | C |

Ma trận phải được điều chỉnh theo authority thực tế. “A” trong ví dụ không cho phép bỏ qua phê duyệt Data Owner, Privacy, Legal hoặc Security.

## 5. Trigger và mức độ chuyển kênh

### 5.1. Định nghĩa trigger trước sự cố

Một trigger tốt có thể quan sát, có owner và có hành động rõ ràng. Ví dụ:

- Incident workspace không truy cập được từ hai đường mạng được hỗ trợ trong khoảng thời gian vượt ngưỡng nội bộ.
- SSO/IdP outage làm nhiều thành viên command không thể đăng nhập.
- Bridge chính mất host/audio và không có khôi phục trong thời hạn được quy định.
- Kênh có dấu hiệu bị xâm nhập hoặc tính toàn vẹn không còn bảo đảm.
- Một nhóm responder ở vùng ảnh hưởng không thể nhận task/ack qua primary.
- Kênh status nội bộ không thể cập nhật trong khi cần gửi hướng dẫn khẩn.

Không áp đặt một con số timeout chung cho mọi tổ chức. Xác định ngưỡng theo severity, tốc độ incident, khả năng chịu đựng và thời gian khôi phục của công cụ. Với security compromise, có thể cần dừng dùng ngay, không đợi timeout.

### 5.2. Ba mức failover

| Mức | Khi nào | Cách triển khai |
| --- | --- | --- |
| **Partial failover** | Một workstream hoặc nhóm người không truy cập primary | Nhóm đó dùng kênh alternate; liaison đưa status về command |
| **Command failover** | IC, leads hoặc Scribe không truy cập primary | Chuyển toàn bộ command team sang bridge/out-of-band; xác định một record keeper |
| **Organization-wide fallback** | Nhiều bộ phận/địa điểm không thể dùng công cụ nội bộ hoặc có BCP trigger | Kích hoạt contact tree, approved staff instructions và continuity process |

Không cần chuyển toàn tổ chức nếu chỉ một người quên quyền truy cập. Không duy trì primary và backup như hai command room độc lập mà không có một IC/record source thống nhất.

### 5.3. Quyết định chuyển kênh

Trước khi chuyển, IC/ủy quyền trả lời ngắn:
- Kênh nào đang mất và scope nào bị ảnh hưởng?
- Kênh nào sẽ trở thành command channel tạm thời?
- Ai là channel owner và Scribe?
- Người tham gia cần làm gì, qua đâu, trong bao lâu?
- Loại dữ liệu nào được phép trao đổi?
- Nhịp ACK và next checkpoint?
- Trigger nào khiến phải chuyển sang phương án kế tiếp?

## 6. Lựa chọn phương thức dự phòng và giới hạn của từng loại

Không có một kênh phù hợp cho mọi mục đích. Voice tốt cho đồng bộ nhanh nhưng không thay thế một decision log; SMS dễ tiếp cận nhưng không thích hợp cho dữ liệu nhạy cảm; một bản offline giúp giữ continuity nhưng có thể cũ.

| Phương thức | Phù hợp | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| Approved voice bridge/conference | Command checkpoint, quyết định cần trao đổi | Đồng bộ nhanh, ít phụ thuộc chat | Khó tìm lại lịch sử; audio/host có thể lỗi; người nói chồng lấn |
| Role-based phone tree | Kích hoạt responder, yêu cầu ACK | Tiếp cận được người không online | Gọi nối tiếp chậm; số cũ; voicemail không xác nhận |
| SMS/push đã duyệt | Alert ngắn, join instruction tối thiểu | Phù hợp khi data connection yếu | Giới hạn ký tự, lock-screen exposure, không phù hợp PII/secret |
| Approved secure mobile messaging | Status ngắn, coordination | Async, dễ ACK | Có thể dùng chung IdP/provider; cần kiểm soát guest/group |
| Alternate email | Thông báo có cấu trúc, brief | Có thể tìm kiếm, gửi tới nhiều người | Có thể cùng SSO/domain/DNS; latency; attachment risk |
| Public status page | Thông báo khách hàng/đối tác | Không cần đăng nhập nội bộ | Không phải kênh command; nội dung cần duyệt |
| Radio/điện thoại cố định | Địa điểm vận hành có trang bị | Có thể độc lập internet | Phạm vi hạn chế; cần thiết bị, tần số/giấy phép và huấn luyện phù hợp |
| Offline contact pack/runbook | Khi SaaS/SSO/network không dùng được | Còn dùng được khi online tools hỏng | Dễ cũ, dễ thất lạc; cần bảo vệ và kiểm soát phiên bản |
| Physical rendezvous point | Kế hoạch continuity tại địa điểm cụ thể | Hữu ích khi mất toàn bộ viễn thông | Không an toàn nếu yêu cầu di chuyển trong điều kiện nguy hiểm; cần quy trình địa điểm |

Chỉ sử dụng phương thức đã được tổ chức phê duyệt và diễn tập. Không tự chuyển sang tài khoản cá nhân, ứng dụng tiêu dùng, email cá nhân, public pastebin hoặc file share công cộng vì “đang tiện”. Nếu chưa có kênh được phê duyệt, dùng escalation/BCP path và giữ trao đổi ở mức tối thiểu an toàn.

## 7. Thiết kế danh bạ và gói ứng phó offline

### 7.1. Danh bạ theo vai trò, không chỉ theo tên

Danh bạ dự phòng phải cho biết:
- Role: IC, Deputy, Technical Lead, Business Owner, Scribe, Security, Communications, Vendor Liaison.
- Primary và backup contact.
- Phương thức liên lạc ưu tiên và alternate.
- Múi giờ/khung trực nếu phù hợp.
- Nhóm nào được gọi theo severity.
- Người có quyền tạo bridge và người thay thế.
- Ngày kiểm tra gần nhất và owner cập nhật.

Không để một người duy nhất nắm bridge host, PIN, contact list và mọi quyền. Có backup được ủy quyền, nhưng không phát tán credential cho cả tổ chức.

### 7.2. Gói offline cần những gì?

- Incident activation criteria và escalation tree.
- Vai trò/backup contact, hướng dẫn liên lạc qua kênh đã duyệt.
- Bridge creation instructions (không để secret trong bản phổ biến).
- Channel matrix, classification rules và data-sharing restrictions.
- Template incident log, decision log, action log, stakeholder update.
- Hướng dẫn xác thực người tham gia và cách báo kênh nghi compromised.
- Hướng dẫn switchback và nơi lưu record sau incident.
- Thông tin vendor support path nếu được phép lưu.
- Phiên bản, ngày cập nhật, owner và hạn rà soát.

### 7.3. Bảo vệ danh bạ offline

Bản offline là tài sản nhạy cảm. Cần:
- Lưu trong vị trí/thiết bị được phê duyệt, mã hóa và giới hạn quyền.
- Duy trì bản dự phòng ở failure domain khác nhưng vẫn kiểm soát truy cập.
- Có bản giấy niêm phong ở nơi an toàn nếu BCP yêu cầu, kèm quy trình mở và kiểm kê.
- Không để bridge PIN, password, MFA seed, API key hoặc recovery code trong bản contact list thông thường.
- Theo dõi ai được truy cập và cách thu hồi bản cũ.
- Kiểm tra khả năng đọc được khi offline và phiên bản còn hợp lệ.
- Xử lý bản lỗi thời/không còn dùng theo retention và secure disposal policy.

### 7.4. Mẫu channel register có owner và kiểm tra

~~~yaml
channel_id: CH-VOICE-PRIMARY-BACKUP
purpose: "Major incident command bridge"
mode: "Approved voice conference"
owner_role: "Bridge Coordinator"
backup_owner_role: "Deputy Incident Coordinator"
audience:
  - "Incident Commander"
  - "Technical Leads"
  - "Business and Security Liaisons"
dependency:
  identity: "Documented approved access method"
  network: "Telephony/mobile path"
  provider: "Approved voice service"
data_classification: "Verbal coordination only; follow incident data policy"
activation_trigger: "Primary incident workspace unavailable for command team"
acknowledgement: "Verbal role/name check-in"
next_fallback: "Approved phone tree and offline incident pack"
last_tested: "YYYY-MM-DD"
review_owner: "Continuity Owner"
~~~

Các giá trị trong mẫu phải được thay bằng thông tin đã được phê duyệt. Không điền thông tin bí mật vào tài liệu đào tạo hoặc repo không phù hợp.

## 8. Kích hoạt failover: quy trình 10 phút đầu

### 8.1. Checklist hành động

**Bước 1 — Xác định và công bố trạng thái kênh**

- Ghi nhận công cụ nào lỗi, từ khi nào, scope nào.
- Phân biệt unavailable/degraded với suspected compromised.
- Không chờ biết root cause mới kích hoạt nếu trigger đã đạt.

**Bước 2 — IC chỉ định người quản lý kênh**

- Chỉ định Channel Owner/Bridge Coordinator.
- Chỉ định Scribe và backup.
- Ghi ai được quyền host, mute/unmute, admit participant và quản lý guest.

**Bước 3 — Mở kênh dự phòng**

- Dùng quy trình đã kiểm thử, từ thiết bị/network phù hợp.
- Kiểm tra audio, host backup, giới hạn participant và phương án dial-in.
- Nếu không mở được, chuyển phương án tiếp theo theo runbook; không tạo nhiều bridge không kiểm soát.

**Bước 4 — Phát thông báo chuyển kênh**

Thông báo qua phương thức độc lập và được phê duyệt. Chỉ gửi thông tin cần thiết:
- Incident ID và severity.
- Lý do chuyển kênh.
- Kênh/đầu mối mới và hướng dẫn tham gia an toàn.
- Ai phải ACK và trong thời hạn nào.
- Mốc cập nhật tiếp theo.
- Nhắc không dùng kênh cũ nếu có nghi ngờ compromise.

**Bước 5 — Xác minh roster**

- Người tham gia nói role và xác nhận họ đang tham gia đúng incident.
- Channel Owner/liaison xác minh qua contact đã đăng ký, không chỉ dựa vào display name hoặc caller ID.
- Đánh dấu người chưa ACK, gọi backup theo tree.
- Không đọc dữ liệu nhạy cảm khi chưa xác minh participant.

**Bước 6 — Thiết lập command cadence**

- IC nhắc objective, severity, current impact, workstreams, top risks và next checkpoint.
- Scribe mở incident log/decision/action register offline hoặc công cụ alternate.
- Mỗi workstream có owner và phương thức báo cáo.

**Bước 7 — Kiểm tra sau kích hoạt**

- Các vai trò critical đã ACK?
- Có ai bị cô lập vì carrier/device/time zone?
- Kênh có đủ capacity và audio rõ?
- Có nguy cơ lộ thông tin hoặc người lạ tham gia?
- Có cần gọi stakeholder/vendor qua liaison riêng?
- Next fallback nếu bridge bị mất là gì?

### 8.2. Mẫu thông báo kích hoạt

~~~text
[INCIDENT CHANNEL FAILOVER]
Incident ID:
Severity:
Issued at UTC:
Primary channel status: UNAVAILABLE / DEGRADED / SUSPECTED COMPROMISE
Decision owner: Incident Commander / delegated role
Temporary command channel: [approved channel reference]
Join method: [approved instruction; no shared secret in broad message]
Required roles: IC, Technical Lead, Scribe, relevant Liaisons
Action: Join and ACK using your registered role/contact
Do not: Share credentials, customer data or unapproved files
If unable to join: Use the registered backup contact path
Next checkpoint: [UTC]
Source of truth during failover: [protected log/location and owner]
~~~

Thông báo này là mẫu nội dung. Thông tin bridge thực tế chỉ được gửi qua kênh và audience phù hợp.

## 9. Xác thực người tham gia và bảo vệ thông tin khi dùng kênh dự phòng

### 9.1. Xác minh hai chiều

Khi primary directory hoặc SSO không truy cập được:
- Xác nhận người gọi qua role-based contact pack đã lưu độc lập.
- Gọi lại tới số đã đăng ký thay vì tin số hiển thị trong cuộc gọi đến.
- Yêu cầu người tham gia nêu role, team và incident reference.
- Với quyết định có tác động cao, dùng cơ chế xác minh thứ hai đã được tổ chức phê duyệt.
- Nếu thông tin không khớp, chỉ ghi nhận yêu cầu và chuyển Security/IC xác minh; không cấp quyền chỉ vì người đó tự nhận chức danh.

Không dùng câu hỏi bảo mật dễ đoán, thông tin cá nhân công khai hoặc mã bí mật tĩnh trong group chat làm cơ chế xác thực. Không gửi MFA code, password, recovery code hoặc access token cho bất kỳ người gọi nào.

### 9.2. Phân loại dữ liệu theo kênh

| Loại thông tin | Voice bridge | SMS | Secure mobile channel | Offline log |
| --- | --- | --- | --- | --- |
| Incident ID/severity | Có, nếu participant đã xác minh | Có, tối thiểu | Có | Có |
| High-level service impact | Có, theo audience | Tóm tắt không nhạy cảm | Có, theo policy | Có |
| Technical hypothesis | Có, theo nhóm kỹ thuật | Không phù hợp | Chỉ nếu được duyệt | Theo quyền |
| Customer PII/payment data | Không đọc tràn lan; dùng kênh hạn chế phù hợp | Không | Chỉ qua kênh được duyệt chuyên biệt | Không ghi nếu không cần |
| Credentials/secrets/MFA | Không | Không | Không | Không |
| Legal/security-sensitive details | Chỉ nhóm có quyền, theo quy trình | Không | Restricted channel nếu được duyệt | Protected record theo policy |

Voice không mặc nhiên an toàn vì “không có file đính kèm”. Nội dung nói ra có thể bị người không được phép nghe, ghi âm hoặc chuyển tiếp. Channel Owner cần kiểm soát participant, ghi âm theo policy và không chia sẻ chi tiết quá mức.

### 9.3. Khi kênh primary bị nghi compromise

- Ngừng dùng kênh đó cho coordination nhạy cảm theo hướng dẫn Security.
- Không tái sử dụng meeting links, documents hoặc contact details lấy từ nguồn nghi vấn nếu chưa xác minh.
- Dùng trusted contact pack/out-of-band path đã thiết lập từ trước.
- Báo Security và giữ bằng chứng theo quy trình.
- Không yêu cầu người tham gia gửi screenshot, logs hoặc secrets qua một ứng dụng cá nhân khác.
- Không xóa dữ liệu, revoke account hoặc thay đổi hệ thống ngoài quyền.
- Ghi lại phạm vi kênh bị ảnh hưởng và các quyết định sử dụng thông tin đã nhận từ kênh đó.

### 9.4. Nguyên tắc tối thiểu hóa dữ liệu

Kênh dự phòng chủ yếu để điều phối, không phải kho dữ liệu thứ hai. Dùng Incident ID, service, scope, owner và evidence reference thay vì sao chép log/PII. Chỉ gửi file khi kênh, người nhận, mục đích và retention đã được duyệt. Sau incident, xử lý bản ghi tạm theo retention/security policy.

## 10. Duy trì Incident Command khi không có chat hoặc ticket

### 10.1. Cấu trúc voice bridge

Một bridge có thể tổ chức theo nhịp:
1. IC nêu objective, impact và priority.
2. Mỗi workstream báo theo thứ tự: verified fact, hypothesis, action, risk, ask.
3. IC chốt quyết định hoặc chỉ định domain owner chốt.
4. Scribe đọc lại decision/action ID, owner và due time.
5. IC xác nhận next checkpoint và ai cần được cập nhật.

Dùng round-robin có giới hạn thời gian. Tránh để mọi người nói chồng hoặc chuyển thành cuộc họp điều tra dài không có action.

### 10.2. Protocol báo cáo ngắn

~~~text
[WORKSTREAM UPDATE]
Incident ID:
Role / Owner:
Timestamp UTC:
Verified facts:
Current hypothesis (confidence):
Action completed / in progress:
Risk or blocker:
Decision needed (approver + deadline):
Next update:
~~~

Người báo cáo phân biệt rõ:
- **Fact:** đã xác minh từ nguồn cụ thể.
- **Hypothesis:** giả thuyết và confidence.
- **Action:** đã làm, đang làm hay chỉ đề xuất.
- **Decision:** ai chấp thuận, scope và điều kiện.
- **Unknown:** dữ kiện còn thiếu.

### 10.3. Offline incident log

Khi không thể dùng incident management tool, Scribe có thể dùng biểu mẫu offline được phê duyệt:

~~~text
[OFFLINE INCIDENT LOG]
Incident ID:
Document version:
Custodian / Scribe:
Storage location and protection:
Time standard: UTC

| Time UTC | Type | Summary | Source/Decision ID | Owner | Next step |
|----------|------|---------|--------------------|-------|-----------|
|          |      |         |                    |       |           |

Types: OBSERVATION / DECISION / ACTION / RISK / UPDATE / HANDOFF
~~~

Ghi từng sự kiện riêng, không ghi đè lịch sử. Nếu phải sửa, giữ bản gốc và ghi correction, người sửa, timestamp và lý do. Với giấy, đánh số trang, giữ người custody và bảo quản theo policy. Với thiết bị offline, sử dụng storage mã hóa và quyền truy cập phù hợp.

### 10.4. Decision register

~~~text
[DECISION RECORD]
Decision ID:
Incident ID:
Time UTC:
Question:
Options considered:
Decision:
Approver / authority:
Conditions and scope:
Risk accepted / residual risk:
Related actions:
Communicated to:
Scribe / evidence reference:
~~~

Sau khi quyết định được nói trên bridge, Scribe đọc lại để xác nhận. Người có quyền chốt phải nói rõ “approve/reject/hold” và scope; không suy diễn từ im lặng hoặc câu “nghe có vẻ ổn”.

### 10.5. Action register

| Action ID | Việc cần làm | Owner | Due UTC | Trạng thái | Evidence/ACK |
| --- | --- | --- | --- | --- | --- |
| A-01 | Xác nhận bridge roster | Channel Owner | 02:25 | IN_PROGRESS | Chờ 2 responder |
| A-02 | Kiểm tra SSO outage scope | Identity Lead | 02:30 | IN_PROGRESS | E-02 |
| A-03 | Tổng hợp customer impact | Business Liaison | 02:35 | PENDING | Chờ event metrics |
| A-04 | Gọi backup Security contact | IC | 02:20 | DONE | ACK 02:18 |

Ví dụ chỉ minh họa. Mỗi action cần một owner duy nhất chịu trách nhiệm cập nhật; có thể có nhiều người thực hiện nhưng không để trách nhiệm mơ hồ.

### 10.6. Khi bridge không thể ghi âm

Không tự bật recording để “khỏi phải ghi chép”. Nếu recording không được phê duyệt hoặc không an toàn, Scribe ghi note có cấu trúc. Nếu policy cho phép ghi âm, phải tuân thủ notice, consent/authority, retention, access và data handling. Bản ghi không thay thế decision/action register.

## 11. Duy trì stakeholder communication và vendor coordination

### 11.1. Một đầu mối cho mỗi audience

- Business Liaison báo impact, workaround và decision needs.
- Executive Liaison gửi decision brief và resource request.
- Vendor Liaison quản lý provider case và bridge.
- Communications Lead cập nhật staff/customer theo nội dung đã duyệt.
- Scribe duy trì timeline, decision/action register.

Không để từng kỹ sư gọi riêng cho lãnh đạo hoặc khách hàng với các ETA khác nhau. Kênh dự phòng không làm thay đổi authority matrix.

### 11.2. Cùng sự thật, khác mức chi tiết

Một bản cập nhật có thể nêu:
- Incident ID, severity và timestamp UTC.
- Kênh primary đang lỗi và phương thức tạm thời.
- Impact đã xác minh và unknowns.
- Mitigation/next action.
- Quyết định hoặc ACK cần thiết.
- Next update time.

Không nói công cụ chat lỗi là nguyên nhân của customer outage nếu chưa có bằng chứng. Nếu hai sự cố có liên quan, ghi riêng incident tool outage và service incident, rồi nêu mối quan hệ đã xác minh.

### 11.3. Liên hệ nhà cung cấp khi portal/ticketing nội bộ không vào được

Vendor Liaison dùng support path đã đăng ký trước:
- Số hỗ trợ/bridge/alternate portal đã xác minh.
- External case reference hoặc cách mở case theo hợp đồng.
- Internal incident ID và scope đã làm sạch.
- Technical contact và backup.
- Requested next update time và escalation tier.
- Quy tắc chia sẻ dữ liệu, NDA và secure transfer.

Không dùng số điện thoại hoặc URL do một email đáng ngờ gửi tới trong lúc incident. Xác minh contact từ nguồn độc lập đã phê duyệt.

### 11.4. Mẫu thông báo tới stakeholder

~~~text
[STAKEHOLDER FALLBACK UPDATE]
Incident ID / severity:
Updated at UTC:
Primary internal collaboration tools: [unavailable/degraded]
Temporary coordination method: [approved method]
Service/customer impact: [verified scope + unknowns]
Actions underway:
Decision/ACK needed:
Audience-specific instruction:
Next update:
Owner / contact role:
~~~

Thông báo không cần công khai bridge detail cho mọi audience. Customer-facing status không chứa số điện thoại cá nhân, link bridge nội bộ, internal hypothesis hoặc dữ liệu chưa được duyệt.

## 12. Chuyển lại kênh chính (switchback) và đồng bộ hồ sơ

Khi primary tool hồi phục, không đóng bridge ngay. Khôi phục ứng dụng không đồng nghĩa identity, permissions, data integrity và security đã an toàn.

### 12.1. Điều kiện switchback

- Service owner/IT xác nhận primary đã ổn định đủ theo policy.
- Identity/Security xác nhận đăng nhập, session, quyền và trust status phù hợp.
- Kênh primary không còn dấu hiệu compromise chưa được xử lý.
- Incident workspace và record storage có thể truy cập/ghi được.
- Channel Owner thử read/write và kiểm tra người dùng đại diện.
- IC chấp thuận thời điểm switchback và chỉ định người điều phối.
- Có kế hoạch đưa offline logs/decisions/actions vào source of truth.

### 12.2. Quy trình switchback

1. Channel Owner thông báo primary đã sẵn sàng kiểm tra, chưa yêu cầu mọi người rời bridge.
2. Một nhóm nhỏ được chỉ định xác minh access, permission, record integrity và notification.
3. IC công bố timestamp switchback và nơi tiếp tục command.
4. Scribe nhập hoặc đính kèm offline timeline, decision/action records theo quy trình; giữ timestamp gốc.
5. Mỗi owner xác nhận action/commitment đang mở đã được chuyển.
6. Liaison gửi lại status cần thiết cho stakeholder; không gửi lặp hàng loạt nếu không cần.
7. Channel Owner xác nhận bridge có thể stand down và lưu lại reference/notes.
8. Nếu primary lỗi lại hoặc có security concern, quay về fallback theo trigger đã định.

### 12.3. Reconciliation: tránh mất hoặc nhân đôi quyết định

| Dữ liệu offline | Cách đồng bộ | Kiểm soát |
| --- | --- | --- |
| Timeline | Nhập theo UTC và source | Giữ timestamp gốc, không sửa lịch sử |
| Decision | Tạo record với Decision ID | Giữ approver, scope, điều kiện |
| Action | Chuyển owner, due time, status | Incoming owner ACK |
| Stakeholder update | Lưu audience, timestamp, message version | Tránh gửi lại như thông tin mới |
| Vendor case | Liên kết external case reference | Không mở ticket trùng |
| Channel/security event | Ghi trigger và kênh đã dùng | Security review nếu có nghi ngờ compromise |

Không coi bản nhập sau switchback là thời điểm quyết định thực sự được đưa ra. Dùng trường “recorded at” riêng với “event/decision time” nếu công cụ hỗ trợ.

## 13. Tình huống xuyên suốt: chat, SSO và incident workspace cùng gián đoạn

Tình huống dưới đây **hoàn toàn giả định**, dùng để luyện failover. Các mã, thời gian và số liệu không phải cấu hình hoặc SLA thật của tổ chức.

### 13.1. Bối cảnh

02:00 UTC, dịch vụ thanh toán của một nền tảng thương mại điện tử bắt đầu timeout tại một vùng. IC muốn mở incident workspace nhưng SSO đang lỗi. Chat doanh nghiệp trên cùng IdP cũng không cho người trực đăng nhập. Alert qua hệ thống monitoring vẫn phát. Một vài responder còn đang ở session cũ, nhưng không chắc session đó có tiếp tục tin cậy nếu sự cố identity chưa rõ.

Channel register giả định đã xác định:
- Primary: incident workspace và chat nội bộ.
- Backup: approved voice bridge có đường truy cập qua telephony/mobile.
- Out-of-band: role-based phone tree và offline contact pack.
- Customer status: public status channel do Communications quản lý.

### 13.2. Timeline và hành động

| UTC | Sự kiện | Quyết định/hành động |
| --- | --- | --- |
| 02:00 | Alert payment timeout tăng | On-call mở quy trình major incident |
| 02:03 | SSO lỗi; chat và workspace không truy cập được | IC xác nhận trigger command failover |
| 02:05 | Channel Owner mở approved voice bridge | Ghi bridge owner và backup host |
| 02:07 | Phone tree gọi các role critical | Responder ACK bằng role/contact đã đăng ký |
| 02:10 | Roster xác nhận thiếu Data Owner | Gọi backup theo contact pack |
| 02:12 | Scribe bắt đầu offline incident log | Ghi UTC, Incident ID, impact, unknowns |
| 02:15 | Technical Lead báo payment provider latency | Mở vendor support path đã phê duyệt |
| 02:20 | Business Owner yêu cầu hướng dẫn xử lý đơn pending | Business Liaison xin decision, không gửi customer PII lên bridge |
| 02:25 | IC chốt next checkpoint và action owners | Scribe đọc lại decision/action ID |
| 02:40 | Primary chat hoạt động nhưng SSO vẫn chập chờn | Chưa switchback; tiếp tục bridge |
| 03:00 | IT/Security xác nhận access ổn định theo policy | Nhóm thử read/write và permission |
| 03:10 | IC công bố switchback | Đồng bộ offline records, giữ bridge đến khi ACK |
| 03:20 | Các owner xác nhận action đã chuyển | Stand down bridge, lưu log theo retention |

### 13.3. Mẫu mở bridge và kiểm tra roster

Channel Owner:
> “Đây là bridge dự phòng cho INC-20261201-021. Primary chat/workspace không truy cập được do sự cố identity đang được xác minh. Tôi là Bridge Coordinator; IC là Duty Incident Commander; Scribe sẽ ghi bản log offline. Vui lòng nêu role và xác nhận tham gia theo contact đã đăng ký. Không đọc customer data, credential hoặc secret trên bridge.”

Scribe:
> “02:10 UTC — roster: IC ACK, Technical Lead ACK, Payments Lead ACK, Business Liaison ACK, Security backup ACK. Communications Lead chưa ACK; action A-07 giao Executive Liaison gọi backup. Next roster check 02:15 UTC.”

### 13.4. Quyết định trong chế độ dự phòng

Business Owner hỏi có thể hướng dẫn khách hàng thử thanh toán lại không. Payments Lead chưa xác nhận pending transaction state. IC không tự quyết định business policy, cũng không để người gọi quyết định thay Data/Payments Owner.

Decision record giả định:
- Question: Có hướng dẫn retry cho giao dịch pending không?
- Evidence: Chưa có reconciliation xác nhận kết quả cuối.
- Decision: Không hướng dẫn retry cho giao dịch pending; Support tạo case reference và chuyển Payments reconciliation.
- Authority: Business/Payments owners theo policy.
- Scope: Cohort/region bị ảnh hưởng trong incident.
- Next review: Sau khi Payments có evidence.
- Communication: Communications Lead phát hành script đã duyệt.

### 13.5. Điều gì sẽ xảy ra nếu bridge cũng lỗi?

Runbook quy định Channel Owner không mở hàng loạt bridge mới. Họ chuyển sang phone tree và chỉ định một cuộc gọi điều phối theo thứ tự trong contact pack. IC/backup IC xác nhận roster critical, giao Scribe giữ offline log, đặt checkpoint bằng mốc UTC. Nếu voice và mobile đều không dùng được, áp dụng continuity plan tại từng địa điểm theo quy trình an toàn; không yêu cầu nhân viên di chuyển tới một địa điểm nếu có nguy cơ an toàn hoặc hạn chế di chuyển.

### 13.6. Kết luận tình huống

- Failover được kích hoạt vì command team không truy cập primary, không cần chờ root cause.
- Kênh backup được chọn theo failure domain, không phải theo mức độ quen thuộc.
- Roster được xác minh theo contact đã đăng ký; người chưa ACK được gọi qua backup path.
- Scribe giữ timeline và decision records ngoài workspace bị lỗi.
- Business Owner, Payments và Communications vẫn giữ domain authority.
- Switchback chỉ diễn ra sau khi primary access/trust được xác nhận.
- Offline records được đồng bộ mà không làm mất timestamp hoặc tạo quyết định trùng.

## 14. Diễn tập, kiểm thử và đo lường channel resilience

### 14.1. Các kiểu diễn tập

| Bài diễn tập | Kịch bản | Điều cần kiểm tra |
| --- | --- | --- |
| Tabletop | Chat nội bộ không truy cập được | Trigger, quyền kích hoạt, roster và cadence |
| Functional test | Mở voice bridge dự phòng | Host backup, join, audio, participant controls |
| Phone-tree drill | Một số primary contact không trả lời | Backup contact, ACK, thời gian gọi |
| Identity outage drill | SSO/IdP giả lập unavailable | Kênh thực sự độc lập, access và MFA policy |
| Security scenario | Kênh primary bị nghi compromise | Trusted contact pack, verification, data minimization |
| Multi-region drill | Một địa điểm mất internet/telecom | Alternate path và coordination giữa các vùng |
| Switchback exercise | Primary phục hồi sau 30 phút | Reconciliation, action ACK, stand-down |

Chỉ thử trên hệ thống, dữ liệu và thiết bị được phép. Không cố tình vô hiệu hóa production SSO, telecom hoặc collaboration platform để diễn tập nếu không có kế hoạch thay đổi và phê duyệt.

### 14.2. Metrics gợi ý

- **Failover activation time:** từ lúc trigger đạt đến lúc kênh dự phòng được tuyên bố hoạt động.
- **Critical role acknowledgement rate:** tỷ lệ vai trò critical ACK trong ngưỡng mục tiêu.
- **Roster completion time:** thời gian xác nhận đủ người/backup cần thiết.
- **Channel independence coverage:** tỷ lệ kênh backup không chia sẻ các dependency quan trọng với primary.
- **Bridge availability:** tỷ lệ bridge test thành công theo lịch.
- **Decision capture completeness:** tỷ lệ quyết định quan trọng có approver, timestamp, scope và owner.
- **Action continuity:** tỷ lệ action được bàn giao và ACK sau switchback.
- **Switchback reconciliation time:** thời gian đưa offline records vào source of truth.
- **Stale contact rate:** tỷ lệ contact sai/hết hạn trong drill.
- **Unauthorized sharing events:** số lần phát hiện gửi dữ liệu sai kênh trong exercise/incident.

Không tối ưu một chỉ số đơn lẻ. Ví dụ, rút ngắn activation time bằng cách bỏ xác thực có thể làm tăng rủi ro giả mạo. Mục tiêu là vừa nhanh vừa an toàn, có thể kiểm chứng.

### 14.3. Kịch bản diễn tập 30 phút

**Phút 0–5:** Facilitator tuyên bố major incident, chat và incident workspace unavailable; IC phải quyết định có failover không.

**Phút 5–10:** Channel Owner mở bridge, phone tree gọi responder; facilitator giả lập một contact không còn đúng và một người không ACK.

**Phút 10–15:** Technical Lead báo impact; Business Owner yêu cầu quyết định; Scribe ghi decision/action offline.

**Phút 15–20:** Facilitator đưa tình huống suspected compromise của primary chat; Security yêu cầu không dùng link cũ; nhóm phải xác minh trusted contact và giới hạn dữ liệu.

**Phút 20–25:** Primary phục hồi một phần; nhóm phải quyết định giữ bridge hay switchback, thử read/write và phân quyền.

**Phút 25–30:** Đồng bộ offline records, incoming owners ACK, stand down và ghi lesson learned.

Debrief:
- Trigger có rõ và không chậm?
- Kênh backup có thật sự độc lập?
- Có ai không thể tham gia do quyền, thiết bị hoặc contact?
- Có người lạ/participant chưa xác minh?
- Decision/action records có đủ thông tin?
- Có dữ liệu nào được nói/gửi sai kênh?
- Switchback có giữ nguyên timeline và owner?

## 15. Các lỗi thường gặp và cách khắc phục

| Lỗi | Tại sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Backup app dùng cùng SSO với primary | Một lỗi identity làm cả hai cùng hỏng | Vẽ dependency map và kiểm thử failure domain |
| Chỉ lưu số liên hệ trong cloud drive nội bộ | Không lấy được khi cloud/SSO outage | Contact pack độc lập, được bảo vệ và có owner |
| Ai cũng tự mở bridge/group chat | Thông tin và command phân mảnh | IC chỉ định một bridge owner và command source |
| Dùng ứng dụng cá nhân không được duyệt | Lộ dữ liệu, mất kiểm soát retention/access | Dùng approved channel hoặc BCP path |
| Gửi bridge link qua kênh bị nghi compromise | Kẻ tấn công có thể tham gia | Trusted out-of-band contact và xác minh |
| Tin caller ID/display name | Dễ giả mạo danh tính | Callback tới contact đã đăng ký và xác minh role |
| Đọc customer data trên bridge đông người | Participant không cần biết vẫn nghe được | Phân loại audience, dùng evidence reference |
| Không có Scribe/backup Scribe | Mất quyết định và timeline | Chỉ định trước, có offline template |
| Bridge không có host backup | Host rớt là mất command | Kiểm tra co-host/backup host và dial-in |
| Không có ACK | Không biết ai nhận được lệnh | Role-based ACK và phone-tree escalation |
| Ghi timestamp theo giờ địa phương lẫn lộn | Timeline sai khi nhiều vùng tham gia | Chuẩn UTC và lưu timezone khi cần |
| Coi status page là command channel | Không có owner, action, decision | Status page chỉ dành cho audience update |
| Switchback ngay khi app mở lại | SSO/permissions/security có thể chưa ổn | Read/write test và security/IT confirmation |
| Copy log nhưng bỏ decision time | Timeline bị sai | Giữ event time và recorded time riêng |
| Không kiểm tra danh bạ | Số sai, người trực không nhận được cuộc gọi | Rà soát và drill định kỳ |
| Dùng voice bridge để thay toàn bộ ticketing | Không theo dõi được action dài hạn | Dùng log tạm và reconciliation |
| Ghi âm không được phép | Rủi ro pháp lý/privacy | Scribe note hoặc áp dụng recording policy |
| Đưa PIN/password vào bản offline phổ biến | Credential có thể bị lộ | Tách secret storage và access control |

## 16. Postmortem và cải tiến runbook

### 16.1. Câu hỏi hậu kiểm

- Kênh chính hỏng ở dependency nào: SaaS, IdP, DNS, VPN, network, endpoint hay telecom?
- Kênh dự phòng có cùng failure domain không? Điều gì chứng minh?
- Trigger có được nhận ra và kích hoạt đúng lúc?
- Ai có quyền kích hoạt, có backup hay không?
- Danh bạ offline có đúng, cập nhật và truy cập được?
- Bridge có host backup, participant verification và capacity phù hợp?
- Có người/địa điểm nào bị cô lập?
- Có dữ liệu nhạy cảm nào bị gửi hoặc nói sai kênh?
- Scribe có giữ đủ timeline, decision, action và stakeholder ACK?
- Khi switchback, record có được đồng bộ đầy đủ, giữ timestamp?
- Có tool/provider nào cần thay đổi hợp đồng hoặc phương án dự phòng?
- Drill tiếp theo sẽ kiểm tra failure mode nào?

### 16.2. Action item có acceptance criteria

| Khoảng trống | Cải tiến | Owner role | Tiêu chí nghiệm thu |
| --- | --- | --- | --- |
| Backup phụ thuộc cùng IdP | Bổ sung voice/out-of-band path đã duyệt | Continuity Owner | Identity outage drill thành công |
| Contact pack lỗi thời | Rà soát primary/backup theo lịch | On-call Coordinator | Phone-tree test đạt tỷ lệ ACK mục tiêu |
| Bridge không có backup host | Cấp quyền co-host và diễn tập | Collaboration Tool Owner | Host failover test thành công |
| Thiếu offline log | Phê duyệt template và nơi lưu | Incident Program Owner | Tabletop tạo đủ decision/action records |
| Không rõ security compromise | Bổ sung trusted-channel procedure | Security Incident Lead | Exercise không dùng lại kênh nghi vấn |
| Switchback thiếu kiểm soát | Thêm checklist read/write/reconciliation | Incident Tool Owner | Drill giữ nguyên timestamp và owners |
| Thiếu alternate carrier | Đánh giá vùng phủ và phương án BCP | Workplace/Continuity | Multi-region drill có đường liên lạc dự phòng |
| Không có metric | Ghi nhận activation/ACK/switchback time | Reliability Lead | Review có baseline và target |

### 16.3. Runbook mẫu: “Internal collaboration unavailable”

~~~markdown
# Major incident — collaboration channel failover

## A. Detection and trigger
- Incident ID / severity / UTC:
- Primary tool(s) unavailable:
- Scope (users/regions/functions):
- Failure mode: UNAVAILABLE / DEGRADED / SUSPECTED COMPROMISE
- Trigger met and evidence:
- IC / delegated authority:

## B. Temporary command setup
- Temporary command channel ID:
- Channel Owner / backup:
- Bridge reference (share only via approved path):
- Scribe / backup:
- Source of truth during failover:
- Next checkpoint UTC:
- Next fallback if this channel fails:

## C. Roster and verification
| Role | Primary contact | Backup contact | Method | ACK time UTC |
| --- | --- | --- | --- | --- |
| IC | ... | ... | ... | ... |
| Technical Lead | ... | ... | ... | ... |
| Business Liaison | ... | ... | ... | ... |
| Security | ... | ... | ... | ... |
| Scribe | ... | ... | ... | ... |
| Vendor Liaison | ... | ... | ... | ... |
| Communications | ... | ... | ... | ... |

## D. Security and data handling
- Is primary channel suspected compromised?
- Trusted contact source:
- Participant verification completed:
- Approved data classification:
- Restricted information not to share:
- Security contact / escalation:

## E. Command records
- Current impact / verified facts / unknowns:
- Workstreams and owners:
- Decisions (ID, approver, scope, timestamp):
- Actions (ID, owner, due time, status):
- Stakeholder updates and ACK:
- Vendor references and next update:

## F. Switchback
- Primary service/access verified by:
- Security/identity confirmation:
- Read/write and permissions test:
- Switchback approved by IC at UTC:
- Offline records reconciled:
- Open actions/commitments transferred and ACK:
- Bridge stand-down time:
- Postmortem owner:
~~~

### 16.4. Checklist nhanh cho người trực

**Trước sự cố**
- [ ] Biết primary, secondary và out-of-band channel.
- [ ] Biết trigger và người có quyền kích hoạt.
- [ ] Contact pack truy cập được khi offline và còn phiên bản hợp lệ.
- [ ] Có primary/backup contact, bridge host và Scribe.
- [ ] Kênh dự phòng đã được phê duyệt cho mức dữ liệu dự kiến.
- [ ] Đã kiểm thử failure domain và phương án nếu backup cũng hỏng.

**Khi primary lỗi**
- [ ] Xác định unavailable/degraded/compromised.
- [ ] Kích hoạt đúng mức failover.
- [ ] Mở kênh dự phòng qua phương thức đã phê duyệt.
- [ ] Xác minh participant và roster ACK.
- [ ] Chỉ định Channel Owner, Scribe và backup.
- [ ] Công bố Incident ID, UTC, next checkpoint và data rules.
- [ ] Duy trì decision/action log có owner và timestamp.
- [ ] Báo Security nếu có dấu hiệu compromise hoặc chia sẻ sai kênh.

**Khi switchback**
- [ ] Primary/identity/security được xác minh ổn định.
- [ ] Read/write, permissions và notification được kiểm tra.
- [ ] IC công bố thời điểm và nơi tiếp tục command.
- [ ] Offline logs, decisions, actions và ACK được đồng bộ.
- [ ] Incoming owners xác nhận các việc còn mở.
- [ ] Bridge stand down sau khi không còn dependency cần thiết.
- [ ] Ghi action items và lịch diễn tập tiếp theo.

**Ghi nhớ:** Một major incident không được phép mất command chỉ vì chat, ticket hay SSO không hoạt động. Kênh dự phòng phải có owner, danh bạ độc lập, trigger, xác thực, giới hạn dữ liệu, cách ghi quyết định và switchback. Chọn kênh dựa trên failure domain chứ không dựa vào sự tiện lợi; dùng một command source, một Scribe và các liaison rõ ràng; không chia sẻ secret/PII qua phương thức chưa được duyệt. Khi công cụ chính phục hồi, xác minh độ tin cậy trước khi quay lại và đồng bộ đầy đủ records. Khả năng duy trì phối hợp chỉ đáng tin khi đã được kiểm thử bằng diễn tập thực tế, kể cả tình huống kênh dự phòng đầu tiên cũng thất bại.

