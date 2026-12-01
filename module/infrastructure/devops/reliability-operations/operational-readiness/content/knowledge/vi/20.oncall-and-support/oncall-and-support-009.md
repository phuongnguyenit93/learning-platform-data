# Kiểm chứng danh bạ liên lạc và kênh khẩn cấp

Khi dịch vụ production gặp sự cố nghiêm trọng, nhóm trực cần biết phải gọi ai, dùng kênh nào, ai có quyền ra quyết định và cách liên lạc thay thế khi kênh chính không hoạt động. Một danh bạ cũ có thể chuyển cuộc gọi đến nhân viên đã rời nhóm; một lịch trực không được cập nhật có thể không có người nhận; một kênh chat phụ thuộc vào chính hệ thống đang gặp sự cố có thể biến mất đúng lúc cần dùng. Khi đó, tổ chức có quy trình ứng phó nhưng không thể tập hợp đúng người để thực hiện.

**Danh bạ liên lạc vận hành (operational contact directory)** là nguồn thông tin được quản lý về vai trò, nhóm, người liên hệ, lịch trực, phương thức liên lạc và đường escalation. **Kênh khẩn cấp (emergency communication channel)** là phương tiện đã được chuẩn bị để thông báo, điều phối và xác nhận trách nhiệm trong tình huống cần phản ứng nhanh. Kiểm chứng danh bạ và kênh khẩn cấp là hoạt động xác minh thông tin còn chính xác, người nhận có thể tiếp cận, kênh có thể sử dụng, quyền truy cập còn hiệu lực và phương án dự phòng thực sự độc lập.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh danh bạ có owner và nguồn dữ liệu đáng tin cậy; các vai trò quan trọng có người thay thế; số điện thoại, email, lịch trực và nhóm liên lạc đã được xác minh; kênh chính và kênh dự phòng đã được thử; và quy trình cập nhật có thể xử lý thay đổi nhân sự, lịch trực, nhà cung cấp hoặc kiến trúc. Một danh sách tên trong tài liệu chưa đủ chứng minh khả năng liên lạc trong sự cố.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc kiểm chứng danh bạ và kênh khẩn cấp kết nối trách nhiệm on-call, incident response, business continuity và bàn giao dịch vụ. Mục tiêu là để người điều phối có thể tập hợp đúng vai trò, đúng thời điểm, qua một phương tiện còn hoạt động và có bằng chứng xác nhận.

## 1. Phân biệt danh bạ, lịch trực, escalation và kênh truyền thông

Các thành phần này bổ trợ nhau nhưng có nhiệm vụ khác nhau:

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Contact directory | Ai là đầu mối của vai trò hoặc nhóm? | Service owner, security lead, database team |
| On-call schedule | Ai đang trực tại thời điểm hiện tại? | Primary và secondary rotation |
| Escalation policy | Khi nào chuyển đến cấp tiếp theo? | Không acknowledge sau thời gian quy định |
| Communication channel | Gửi thông tin bằng phương tiện nào? | Pager, điện thoại, email, chat |
| Incident bridge | Những người tham gia điều phối sự cố ở đâu? | Conference bridge hoặc war room |
| Emergency contact tree | Gọi ai tiếp theo nếu tuyến đầu không phản hồi? | Primary, backup, manager, incident commander |
| Business continuity contact list | Ai quyết định và điều phối hoạt động duy trì nghiệp vụ? | Business owner, continuity lead |
| Vendor support directory | Liên hệ nhà cung cấp theo hợp đồng nào? | Support portal, hotline, escalation manager |

Danh bạ cung cấp đích liên hệ. Lịch trực xác định người đang chịu trách nhiệm. Escalation quy định bước tiếp theo khi không có phản hồi. Kênh truyền thông mang thông điệp đến người nhận. Incident bridge giúp các bên phối hợp. Nếu một thành phần thiếu, luồng liên lạc có thể dừng dù các thành phần khác vẫn tồn tại.

Không dùng một danh sách email chung thay cho tất cả. Ví dụ, email của team có thể hữu ích để trao đổi trong giờ làm việc nhưng không bảo đảm có người đọc lúc 03:00. Với cảnh báo cần phản ứng ngay, cần route đến lịch trực và phương thức có xác nhận.

## 2. Xác định mục đích và phạm vi danh bạ

Trước khi tạo danh bạ, xác định tình huống nào cần sử dụng và mức độ khẩn cấp tương ứng.

Phạm vi thường gồm:

- Service owner và technical owner.
- Primary và secondary on-call.
- Incident commander và deputy.
- Nhóm vận hành nền tảng, mạng, database, storage và cloud.
- Security operations và security incident lead.
- Business owner và người có quyền quyết định tác động nghiệp vụ.
- Data owner hoặc privacy contact khi có dữ liệu liên quan.
- Communications/public relations hoặc customer support lead.
- Business continuity và disaster recovery coordinator.
- Vendor support, account manager và escalation manager.
- Facility, physical security hoặc nhà cung cấp viễn thông khi dịch vụ phụ thuộc địa điểm.
- Legal, compliance hoặc regulator liaison theo quy trình được phê duyệt.

Không phải mọi incident đều cần gọi tất cả các vai trò. Danh bạ cần cho phép chọn đúng nhóm theo incident type, severity, service và vùng ảnh hưởng. Việc gửi đồng loạt mọi thông tin đến toàn bộ danh bạ có thể gây nhiễu, lộ thông tin và làm chậm điều phối.

### Phân loại contact theo mục đích

| Loại contact | Dùng khi |
|---|---|
| Operational/on-call | Khôi phục kỹ thuật và xử lý cảnh báo |
| Incident leadership | Điều phối sự cố lớn, ưu tiên và quyết định |
| Security response | Điều tra và containment sự cố bảo mật |
| Business decision | Quyết định suy giảm dịch vụ, ưu tiên nghiệp vụ và thông báo khách hàng |
| Communications | Soạn và phát thông tin nội bộ/bên ngoài |
| Continuity/DR | Kích hoạt phương án duy trì hoặc khôi phục sau thảm họa |
| Vendor/provider | Xử lý dependency hoặc nền tảng do bên thứ ba quản lý |
| Legal/compliance/privacy | Đánh giá nghĩa vụ và yêu cầu báo cáo |
| Executive escalation | Quyết định vượt thẩm quyền của nhóm xử lý |

## 3. Thiết lập nguồn dữ liệu có thẩm quyền

Danh bạ cần có một nguồn dữ liệu chính thức (source of truth), chẳng hạn service catalog, hệ thống quản lý nhân sự, on-call platform, CMDB hoặc contact management system được tổ chức chỉ định. Có thể nhiều hệ thống cung cấp các phần dữ liệu khác nhau, nhưng cần quy định nguồn nào có thẩm quyền cho từng trường.

Ví dụ:

| Dữ liệu | Nguồn có thẩm quyền nên được chỉ định |
|---|---|
| Tên và trạng thái nhân sự | HR directory hoặc identity directory |
| Team membership | Team directory hoặc identity group |
| Service owner | Service catalog |
| Primary/secondary on-call | On-call scheduling platform |
| Số hotline khẩn cấp | Contact management system được kiểm soát |
| Vendor support entitlement | Contract/vendor management record |
| Incident bridge | Incident management platform |
| Quyền truy cập kênh | Identity/group management |
| Người có quyền quyết định nghiệp vụ | Delegation of authority hoặc business continuity plan |

Không để mỗi runbook tự duy trì một bản sao độc lập của số điện thoại và tên người. Các tài liệu nên tham chiếu đến record chính thức hoặc được đồng bộ theo cơ chế có owner và ngày kiểm tra. Nếu cần bản offline, phải có quy trình phát hành, mã phiên bản, thời điểm tạo và thời điểm hết hiệu lực.

### Một nguồn không có nghĩa là một hệ thống duy nhất

Tổ chức có thể dùng nhiều công cụ. Điều quan trọng là xác định nguồn nào thắng khi dữ liệu mâu thuẫn, ai xử lý xung đột và cách đồng bộ. Ví dụ, service catalog quyết định team owner; on-call platform quyết định người đang trực; HR directory xác nhận tài khoản còn hoạt động. Danh bạ tổng hợp cần hiển thị nguồn và thời điểm đồng bộ.

## 4. Trường dữ liệu tối thiểu cho mỗi contact

Mỗi record cần đủ thông tin để người trực xác định vai trò và liên lạc mà không phải suy đoán.

| Trường | Mục đích |
|---|---|
| Contact ID | Định danh ổn định của người hoặc endpoint liên lạc |
| Display name | Tên hiển thị |
| Role | Vai trò trong incident hoặc vận hành |
| Team/organization | Nhóm chịu trách nhiệm |
| Service/scope | Dịch vụ, vùng hoặc chức năng phụ trách |
| Primary method | Phương thức liên hệ chính |
| Secondary method | Phương thức thay thế |
| On-call schedule | Lịch trực nếu có |
| Escalation target | Tuyến liên hệ tiếp theo |
| Availability window | Giờ hỗ trợ và timezone |
| Language/region | Hỗ trợ liên lạc theo khu vực khi cần |
| Authorization/authority | Phạm vi quyết định hoặc phê duyệt |
| Manager/deputy | Người thay thế khi không liên lạc được |
| Source record | Nguồn dữ liệu chính thức |
| Last verified | Lần kiểm chứng gần nhất |
| Verification owner | Người chịu trách nhiệm xác minh |
| Effective/expiry | Thời điểm record có hiệu lực và hết hiệu lực |
| Status | Active, inactive, pending verification hoặc retired |

Không lưu nhiều dữ liệu cá nhân hơn mức cần thiết. Contact ID hoặc role ID nên được dùng trong cấu hình và log; tên, số điện thoại cá nhân chỉ hiển thị cho người có quyền.

## 5. Danh bạ phải gắn với vai trò, không chỉ với tên người

Người giữ vai trò có thể thay đổi theo ca trực, nghỉ phép, chuyển nhóm hoặc rời tổ chức. Nếu runbook ghi một tên người cố định, tài liệu nhanh chóng lỗi thời.

Ưu tiên mô hình:

- Vai trò hoặc team là định danh ổn định.
- Lịch trực xác định người đang đảm nhiệm.
- Secondary hoặc deputy cung cấp phương án thay thế.
- Manager hoặc incident commander xử lý escalation.
- Danh bạ giữ contact method đã xác minh.
- Runbook mô tả vai trò cần tham gia, không phụ thuộc một cá nhân duy nhất.

Ví dụ, runbook nên yêu cầu "gọi Security Incident Lead qua security on-call schedule" thay vì ghi một số cá nhân không có lịch thay thế. Nếu một vai trò bắt buộc phải là cá nhân có thẩm quyền cụ thể, cần có deputy được ủy quyền và quy trình bàn giao.

## 6. Phân biệt contact point với người có quyền quyết định

Một người có thể nhận thông báo nhưng không có quyền phê duyệt quyết định. Ví dụ, service desk có thể nhận cuộc gọi đầu tiên nhưng không có quyền chấp nhận downtime kéo dài; technical lead có thể khắc phục nhưng không có quyền quyết định thông báo khách hàng.

Danh bạ cần ghi riêng:

- Người nhận thông tin.
- Người chịu trách nhiệm hành động.
- Người điều phối.
- Người phê duyệt hoặc chấp nhận rủi ro.
- Người phát ngôn hoặc được phép thông báo bên ngoài.

Khi incident commander không liên lạc được, cần biết ai là deputy có quyền tiếp quản. Khi business owner không phản hồi, cần biết cấp escalation nào được phép quyết định theo policy. Không để người nhận cuộc gọi tự suy ra quyền quyết định từ chức danh hoặc thâm niên.

## 7. Thiết kế emergency contact tree

Emergency contact tree mô tả thứ tự gọi và điều kiện chuyển tuyến. Cây liên lạc nên dựa trên role và severity, có giới hạn số lần thử và quy tắc dừng khi đã có người nhận trách nhiệm.

Ví dụ:

~~~text
Major incident detected
        |
        v
Incident Commander / Primary On-call
        |
        +-- acknowledged? -- yes --> open incident bridge
        |                              |
        |                              v
        |                       assign technical leads
        |
        no
        |
        v
Secondary On-call
        |
        +-- acknowledged? -- yes --> take incident lead
        |
        no
        |
        v
Duty Manager / Escalation Manager
        |
        v
Executive / Business Continuity escalation
~~~

Sơ đồ là ví dụ logic. Tổ chức cần định nghĩa thời gian, số lần thử, kênh và quyền tiếp quản trong escalation policy. Không nên đặt quá nhiều tầng khiến phản ứng bị trì hoãn.

### Các điều kiện cần quy định

- Severity hoặc trigger nào kích hoạt contact tree?
- Ai được phép khởi động cây liên lạc?
- Có cần xác minh danh tính người gọi không?
- Bao lâu không acknowledge thì chuyển tuyến?
- Bao nhiêu lần thử trên một phương thức?
- Khi nào chuyển sang phương thức thứ hai?
- Khi nào gọi deputy hoặc manager?
- Ai có quyền tuyên bố major incident?
- Ai dừng hoặc cập nhật thông báo khi incident kết thúc?
- Làm gì khi cả primary và secondary không phản hồi?

## 8. Xác định kênh chính, kênh dự phòng và kênh ngoài băng

Một kênh dự phòng chỉ có giá trị khi nó vẫn có thể sử dụng trong failure mode khiến kênh chính mất tác dụng.

Ví dụ:

| Kênh | Công dụng | Giới hạn cần xem xét |
|---|---|---|
| Pager/on-call app | Đánh thức người trực và theo dõi acknowledgment | Có thể phụ thuộc Internet, push service hoặc identity provider |
| Điện thoại di động/voice call | Liên hệ trực tiếp khi cần phản ứng nhanh | Sóng di động, roaming, pin, SIM hoặc carrier có thể lỗi |
| SMS | Gửi thông điệp ngắn đến thiết bị | Có giới hạn độ dài, độ trễ và xác nhận giao nhận |
| Email | Thông báo và lưu vết | Có thể bị chậm, spam filtering hoặc mailbox outage |
| Chat collaboration | Điều phối nhóm và chia sẻ cập nhật | Có thể phụ thuộc cùng SSO, DNS hoặc cloud tenant |
| Conference bridge | Thảo luận đồng bộ nhiều bên | Cần số gọi vào và mã truy cập hoạt động |
| Out-of-band channel | Liên lạc khi hệ thống IT chính không dùng được | Cần quản lý thiết bị, danh sách và quyền truy cập riêng |
| Vendor hotline | Hỗ trợ nền tảng bên thứ ba | Có thể yêu cầu contract ID hoặc support PIN |

Không coi hai ứng dụng khác tên là hai kênh độc lập nếu chúng cùng phụ thuộc một identity provider, một carrier hoặc cùng mạng truy cập. Cần lập bản đồ failure domain của từng kênh.

### Out-of-band communication

Kênh ngoài băng là phương tiện được chuẩn bị để liên lạc khi các dịch vụ cộng tác hoặc hạ tầng CNTT chính bị gián đoạn. Ví dụ có thể là hotline điện thoại độc lập, bridge do nhà cung cấp khác vận hành, thiết bị liên lạc dự phòng hoặc quy trình gọi trực tiếp đã được kiểm chứng.

Out-of-band không có nghĩa là dùng một nhóm chat cá nhân không được quản lý. Kênh này vẫn cần người sở hữu, quyền truy cập, quy tắc xác thực, danh sách thành viên, bảo mật thông tin và kiểm thử.

## 9. Phân tích độc lập giữa các kênh

Để biết kênh dự phòng có thực sự hoạt động, xác định dependency của từng kênh:

- Identity provider và SSO.
- DNS và certificate.
- Network path và Internet provider.
- Mobile carrier và roaming.
- Cloud region hoặc SaaS provider.
- Endpoint/device management.
- MFA method và recovery process.
- Power supply và thiết bị đầu cuối.
- Contact directory và hệ thống đồng bộ.
- Người vận hành có quyền truy cập.

Ví dụ, nếu chat, email và pager app đều dùng cùng SSO, một outage identity có thể làm mất cả ba. Một số điện thoại hotline có thể độc lập hơn nhưng vẫn phụ thuộc carrier hoặc điện thoại của người trực. Một kênh out-of-band cần được thử trong tình huống giả lập mất SSO hoặc mất mạng văn phòng để kiểm tra dependency thực tế.

## 10. Kiểm chứng từng phương thức liên lạc

Không chỉ kiểm tra cú pháp hoặc trạng thái "verified" trong hệ thống. Cần xác minh thông điệp thực sự đến đúng người và người đó biết cách phản hồi.

### Điện thoại và SMS

- Kiểm tra số có đúng định dạng quốc tế và mã vùng.
- Gọi hoặc gửi test theo cửa sổ đã thông báo.
- Xác nhận đúng người/đúng role nhận được.
- Kiểm tra voicemail hoặc người nhận thay thế.
- Xác nhận phương thức liên hệ khi roaming hoặc ngoài giờ.
- Xác minh cách cập nhật số khi đổi thiết bị hoặc SIM.
- Không để nội dung SMS chứa secret hoặc dữ liệu nhạy cảm.

### Email

- Gửi test đến mailbox hoặc distribution list.
- Xác minh người nhận thực tế và membership của group.
- Kiểm tra spam/quarantine và rule forwarding.
- Xác nhận mailbox được theo dõi ngoài giờ nếu dùng cho incident.
- Kiểm tra bounce, quota và account disabled.
- Không dùng email làm kênh duy nhất cho cảnh báo cần đánh thức.

### Pager/on-call application

- Phát test page theo quy trình có nhãn test.
- Xác nhận thiết bị nhận push/call.
- Kiểm tra acknowledgment và escalation.
- Kiểm tra lịch trực hiện hành, timezone và handoff.
- Xác nhận backup recipient.
- Kiểm tra fallback khi push notification bị chặn.

### Chat và conference bridge

- Kiểm tra link, channel ID, membership và quyền truy cập.
- Tạo test message hoặc bridge test theo lịch.
- Xác nhận người trực có thể tham gia từ thiết bị dự phòng.
- Kiểm tra dial-in number, PIN, host privileges và giới hạn participant.
- Xác minh bridge không phụ thuộc cùng service đang được xử lý nếu điều đó tạo single point of failure.

## 11. Quy trình kiểm chứng danh bạ theo từng contact

Một contact chỉ được xem là verified khi có bằng chứng phù hợp với mục đích liên lạc.

Quy trình tham khảo:

1. Lấy record từ nguồn có thẩm quyền.
2. Xác minh role, team, service scope và manager/deputy.
3. Kiểm tra trạng thái nhân sự hoặc tài khoản còn active.
4. Kiểm tra lịch trực và availability window.
5. Xác minh primary method.
6. Xác minh secondary method.
7. Thực hiện test có thông báo trước hoặc trong drill được phê duyệt.
8. Ghi kết quả: delivered, reached, acknowledged hoặc failed.
9. Ghi thời điểm, người kiểm tra và bằng chứng reference.
10. Sửa record sai và yêu cầu owner xác nhận.
11. Đánh dấu verified, pending hoặc failed theo tiêu chí.
12. Lên lịch kiểm tra lại theo mức criticality.

Không đánh dấu verified chỉ vì gửi email không bounce. Email được giao vào mailbox không chứng minh người có trách nhiệm đang đọc. Với contact critical, cần xác nhận người nhận đã phản hồi qua một phương thức phù hợp.

### Các trạng thái xác minh

| Trạng thái | Ý nghĩa |
|---|---|
| Verified | Đã xác nhận đúng người/role và phương thức có thể liên lạc |
| Delivered only | Provider báo đã chuyển, chưa có xác nhận từ người nhận |
| Acknowledged | Người nhận đã xác nhận và biết trách nhiệm |
| Pending | Chưa hoàn tất kiểm tra |
| Failed | Sai thông tin, không thể liên lạc hoặc người nhận không còn đảm nhiệm |
| Temporarily unavailable | Contact đúng nhưng tạm thời không sẵn sàng; cần dùng backup |
| Retired | Record đã hết hiệu lực và được giữ chỉ để audit |

Không gộp Delivered và Acknowledged. Sự khác biệt này rất quan trọng khi đánh giá khả năng huy động nhân sự trong incident.

## 12. Kiểm tra primary, secondary và coverage

Mỗi vai trò critical cần có coverage rõ ràng theo thời gian. Kiểm tra:

- Primary on-call được xác định cho mọi khoảng cần hỗ trợ.
- Secondary có lịch trực hoặc quy tắc gọi thay thế.
- Không có khoảng trống giữa các lần handoff.
- Múi giờ và ngày nghỉ được cấu hình đúng.
- Người trực đã xác nhận ca trực.
- Người trực có thiết bị và quyền truy cập cần thiết.
- Manager hoặc escalation contact còn hiệu lực.
- Có quy trình thay ca đột xuất.
- Có coverage cho kỳ nghỉ, lễ và thời gian ngoài giờ.
- Có người tiếp quản khi incident kéo dài qua nhiều ca.

Một schedule có participant không đồng nghĩa participant có thể phản ứng. Cần kiểm tra người trực có nhận notification, có thể vào bridge và có quyền thao tác. Với các vai trò có quyền phê duyệt, xác minh người thay thế có thẩm quyền tương đương trong thời gian bàn giao.

## 13. Kiểm chứng vendor và bên thứ ba

Dịch vụ production có thể phụ thuộc cloud provider, ISP, DNS provider, payment processor, SaaS hoặc managed service. Danh bạ vendor cần phản ánh hợp đồng và mức hỗ trợ thực tế.

Thông tin nên có:

- Legal/vendor name và service/product liên quan.
- Contract ID hoặc customer/account reference.
- Support entitlement và tier.
- Portal URL và cách xác thực.
- Hotline và giờ hoạt động.
- Severity definition của vendor.
- SLA/response target theo hợp đồng.
- Support PIN hoặc cách xác minh tài khoản được lưu an toàn.
- Technical escalation manager.
- Account manager hoặc service delivery contact.
- Quy trình major incident và status page.
- Cách liên hệ khi portal hoặc SSO của vendor không hoạt động.
- Ngày xác minh gần nhất và người sở hữu record.

Không ghi support PIN, mật khẩu hoặc token vào danh bạ dạng văn bản. Chỉ ghi reference đến secret vault hoặc quy trình xác thực được kiểm soát. Không mặc định "24x7 support" nếu hợp đồng chỉ cho phép một số loại incident hoặc một mức severity nhất định.

### Thử vendor escalation

- Mở case test nếu hợp đồng và nhà cung cấp cho phép.
- Xác nhận account được nhận diện.
- Kiểm tra cách nâng severity.
- Xác nhận hotline hoạt động ngoài giờ.
- Kiểm tra quy trình khi support portal không truy cập được.
- Ghi response time thực tế nhưng phân biệt rõ với SLA cam kết.
- Không tạo ticket giả có thể kích hoạt xử lý sự cố thật ở vendor.

## 14. Kênh liên lạc theo mức độ sự cố

Mỗi severity nên có phương thức, người nhận và kỳ vọng phản hồi.

| Mức độ | Kênh khởi đầu | Người nhận | Hành động |
|---|---|---|---|
| Critical/major | Pager/voice call và incident bridge | Primary on-call, incident commander | Acknowledge, tập hợp nhóm và điều phối |
| High | Pager hoặc on-call app theo policy | Service on-call và specialist | Điều tra và phản hồi trong mục tiêu |
| Warning | Team operations channel hoặc ticket | Service operations | Theo dõi và xử lý theo giờ hỗ trợ |
| Informational | Dashboard, digest hoặc email | Nhóm sở hữu | Xem xét theo lịch |

Bảng chỉ là mẫu. Severity, thời gian phản hồi và phương thức cần theo chính sách của tổ chức. Không để một alert critical chỉ gửi vào chat channel không có acknowledgment.

## 15. Xác thực người liên hệ và chống giả mạo

Trong sự cố, người gọi có thể yêu cầu quyền truy cập, reset credential hoặc thay đổi cấu hình khẩn cấp. Kẻ tấn công cũng có thể giả danh vendor, nhân viên hoặc lãnh đạo để tạo áp lực.

Quy trình xác minh cần quy định:

- Dùng directory nội bộ hoặc số đã đăng ký để gọi ngược.
- Không tin số điện thoại hiển thị trên cuộc gọi đến.
- Không xác minh bằng secret dùng chung qua chat.
- Dùng challenge/response hoặc quy trình xác thực đã phê duyệt.
- Yêu cầu xác nhận hai người cho thao tác đặc quyền nếu policy quy định.
- Kiểm tra quyền và vai trò trong identity system.
- Ghi lại ai yêu cầu và ai phê duyệt.
- Escalate khi thông tin liên hệ không khớp.

Không để danh bạ khẩn cấp trở thành kênh bypass kiểm soát truy cập. Một cuộc gọi từ người có chức danh cao không tự cấp quyền thực hiện thao tác production.

## 16. Quy trình kích hoạt emergency channel

Runbook cần chỉ rõ khi nào sử dụng kênh khẩn cấp. Ví dụ trigger:

- Incident được phân loại major/critical.
- Kênh collaboration chính không khả dụng.
- Identity provider hoặc email bị outage.
- Có nguy cơ an toàn con người hoặc cơ sở vật chất.
- Nhiều dịch vụ cùng bị ảnh hưởng và cần điều phối liên nhóm.
- Security incident yêu cầu hạn chế kênh trao đổi.
- Nhà cung cấp hoặc mạng diện rộng bị gián đoạn.

Quy trình kích hoạt:

1. Người được ủy quyền tuyên bố kích hoạt emergency communication.
2. Chọn incident bridge hoặc out-of-band channel theo playbook.
3. Xác minh danh tính người điều phối và participant.
4. Gửi thông báo ban đầu gồm incident ID, severity, thời điểm và hướng dẫn tham gia.
5. Gọi primary và backup contact theo cây liên lạc.
6. Ghi nhận acknowledgment và người chịu trách nhiệm.
7. Chỉ định người cập nhật status và tần suất thông tin.
8. Kiểm soát nội dung, quyền truy cập và thông tin nhạy cảm.
9. Chuyển sang kênh dự phòng tiếp theo nếu channel lỗi.
10. Khi kết thúc, thông báo rõ kênh đã đóng và lưu audit record.

Thông điệp đầu tiên cần ngắn, có hành động cụ thể và không đưa kết luận chưa xác minh. Ví dụ: "INC-2041 / SEV1: Order API đang lỗi diện rộng. Incident bridge: [managed reference]. Primary service on-call xác nhận tham gia ngay; các nhóm khác chờ phân công từ incident commander."

## 17. Quản lý thông điệp trong emergency channel

Kênh khẩn cấp phải hỗ trợ thông tin rõ ràng và có kiểm soát.

Mỗi update nên có:
- Incident ID và severity.
- Timestamp và timezone.
- Người phát hành và vai trò.
- Trạng thái đã xác minh.
- Tác động đang biết.
- Quyết định hoặc hành động tiếp theo.
- Owner và thời hạn cập nhật kế tiếp.
- Link đến incident record hoặc bridge đã xác thực.

Quy tắc:
- Chỉ định incident commander hoặc người được ủy quyền phát hành cập nhật chính thức.
- Tách thông tin đã xác minh khỏi giả thuyết.
- Không chia sẻ credential, token, dữ liệu cá nhân hoặc exploit detail không cần thiết.
- Không dùng kênh công khai cho thông tin nội bộ.
- Ghi lại quyết định quan trọng trong incident record.
- Duy trì nhịp cập nhật, kể cả khi chưa có thay đổi.
- Dùng kênh riêng cho security incident khi cần hạn chế người xem.

Chat là phương tiện phối hợp; incident record vẫn là nơi lưu trạng thái, quyết định và timeline chính thức.

## 18. Bảo mật và quyền riêng tư của danh bạ

Danh bạ có thể chứa số điện thoại cá nhân, email, lịch làm việc, vai trò và thông tin escalation. Những dữ liệu này cần được bảo vệ.

Kiểm soát:
- Chỉ người có nhu cầu vận hành được xem contact detail.
- Phân tách quyền xem, sửa, export và quản trị.
- Dùng group/role ID thay cho số cá nhân trong cấu hình automation khi có thể.
- Không đưa danh bạ đầy đủ vào repository public hoặc tài liệu có quyền truy cập rộng.
- Không lưu số cá nhân trong log alert nếu không cần.
- Không đưa credential hoặc support PIN vào record.
- Audit truy cập và thay đổi.
- Có retention và quy trình xóa/ẩn dữ liệu khi contact rời tổ chức.
- Bản offline được mã hóa và có kiểm soát phân phối.
- Không gửi toàn bộ contact list qua email không bảo vệ.

### Bản offline khẩn cấp

Một bản offline có thể cần thiết khi identity, network hoặc contact management system không truy cập được. Bản này cần:
- Chỉ chứa thông tin tối thiểu cần cho tình huống.
- Mã hóa khi lưu và khi truyền.
- Chỉ cấp cho vai trò được ủy quyền.
- Có version, created_at và expiry.
- Có người chịu trách nhiệm phát hành và thu hồi.
- Có cách cập nhật khẩn cấp khi số hoặc người liên hệ thay đổi.
- Có kiểm tra khả năng mở bản offline khi hệ thống chính bị mất.

Không dùng một bản PDF cũ được tải về từ lâu làm nguồn duy nhất. Bản offline cần có quy trình xác minh phiên bản và thời điểm hết hiệu lực.

## 19. Joiner, mover, leaver và thay đổi lịch trực

Danh bạ dễ lỗi khi nhân sự thay đổi. Cần gắn cập nhật với quy trình nhân sự và vận hành.

### Joiner
- Xác nhận người mới đã nhận vai trò.
- Cấp quyền vào on-call tool, bridge và runbook.
- Xác minh thiết bị và phương thức liên lạc.
- Huấn luyện quy trình acknowledge/escalation.
- Thực hiện test contact trước khi đưa vào rotation.

### Mover
- Cập nhật team, service scope và authority.
- Gỡ role cũ khi không còn trách nhiệm.
- Cấp role mới theo approval.
- Kiểm tra lịch trực và escalation tree.
- Chuyển giao incident đang mở và quyền truy cập.

### Leaver
- Gỡ người khỏi rotation và group.
- Thu hồi access token, app session và thiết bị do tổ chức quản lý.
- Chuyển quyền sở hữu record và tài liệu.
- Cập nhật contact tree, deputy và vendor authorization.
- Kiểm tra các alert route không còn trỏ đến người đã rời tổ chức.

### Thay ca
- Xác nhận người nhận ca.
- Chuyển giao incident và follow-up đang mở.
- Kiểm tra phương thức liên lạc của người nhận.
- Cập nhật schedule có hiệu lực theo thời điểm.
- Không để khoảng trống giữa ca cũ và ca mới.

## 20. Quy trình cập nhật và xác minh định kỳ

Một contact directory cần có chu kỳ review theo mức criticality và thay đổi. Không nên chờ đến khi xảy ra sự cố mới kiểm tra.

Chu kỳ tham khảo cần được tổ chức xác định:
- Critical role/on-call contact: xác minh theo mỗi lần thay đổi lịch và review định kỳ thường xuyên.
- Service owner và escalation manager: review theo chu kỳ quản trị dịch vụ.
- Vendor hotline và entitlement: xác minh theo hợp đồng, gia hạn và thay đổi vendor.
- Business continuity contact: test trong diễn tập liên tục kinh doanh.
- Out-of-band channel: test theo lịch diễn tập và sau mỗi thay đổi dependency.

Các sự kiện buộc phải review ngay:
- Thay đổi owner hoặc team.
- Nhân sự rời tổ chức.
- Đổi số điện thoại, email hoặc thiết bị.
- Thay đổi lịch trực hoặc timezone.
- Thay đổi nhà cung cấp hoặc hợp đồng.
- Đổi identity provider, collaboration platform hoặc network.
- Incident phát hiện contact sai hoặc channel lỗi.
- Thay đổi authority/delegation.

Mỗi lần review phải ghi người thực hiện, phạm vi, kết quả, exception và thời hạn xử lý.

## 21. Thiết kế contact verification campaign

Một chiến dịch kiểm chứng có phạm vi và bằng chứng rõ ràng:

1. Xác định danh sách role critical và service scope.
2. Lấy dữ liệu từ source of truth.
3. So sánh với on-call schedule, service catalog và vendor record.
4. Tạo test plan theo kênh và severity.
5. Thông báo trước thời gian test và cách nhận diện thông điệp test.
6. Gửi test đến từng role hoặc rotation.
7. Đo thời gian delivered và acknowledged.
8. Thử escalation nếu người nhận không phản hồi, trong môi trường test được kiểm soát.
9. Thử kênh dự phòng và bridge.
10. Ghi kết quả và phân loại lỗi.
11. Giao owner và due date cho record không hợp lệ.
12. Chạy lại test sau khi sửa.
13. Cập nhật evidence vào ORR hoặc operational readiness record.

Không test bằng cách tạo major incident giả trong production nếu có thể gây gián đoạn hoặc kích hoạt vendor response thật. Dùng test flag, staging, test schedule hoặc drill đã được phê duyệt. Người tham gia cần biết cách phân biệt test với incident thật.

## 22. Đo thời gian và chất lượng liên lạc

Các chỉ số giúp phát hiện danh bạ có vẻ đầy đủ nhưng không hoạt động.

| Metric | Ý nghĩa |
|---|---|
| Contact verification coverage | Tỷ lệ contact critical đã được kiểm chứng |
| Successful reach rate | Tỷ lệ test thực sự đến đúng người |
| Acknowledgment rate | Tỷ lệ người nhận xác nhận |
| Time to acknowledge | Thời gian từ lúc gửi đến lúc người nhận xác nhận |
| Escalation success rate | Tỷ lệ escalation tìm được người chịu trách nhiệm |
| Invalid contact count | Số record sai hoặc không còn hiệu lực |
| Stale record age | Tuổi của record chưa review |
| Channel availability | Tỷ lệ kênh khẩn cấp hoạt động |
| Backup channel success | Tỷ lệ test thành công của kênh dự phòng |
| Vendor response performance | Thời gian phản hồi thực tế của vendor |
| Coverage gap duration | Khoảng thời gian không có contact/on-call hợp lệ |
| Offline directory freshness | Tuổi phiên bản bản offline |

Định nghĩa rõ mẫu số và cửa sổ đo. Ví dụ, acknowledgment rate của một campaign chỉ tính các contact được yêu cầu acknowledge; không gộp message informational. Không dùng delivery success làm đại diện cho successful reach.

### Cách đặt ngưỡng

Ngưỡng phụ thuộc criticality, severity và cam kết nội bộ. Một vai trò major incident có thể cần xác nhận trong vài phút, trong khi contact business support có thể có thời gian dài hơn. Đừng dùng một SLA duy nhất cho tất cả role và channel.

## 23. Kiểm thử kênh dự phòng và failure mode

Một test bình thường chỉ chứng minh kênh hoạt động trong điều kiện bình thường. Cần kiểm tra các failure mode có thể làm mất kênh chính.

Kịch bản:
- Identity provider/SSO không khả dụng.
- Email hoặc collaboration SaaS outage.
- DNS hoặc certificate lỗi.
- Internet tại văn phòng bị gián đoạn.
- Mobile carrier lỗi hoặc thiết bị không có sóng.
- Push notification bị tắt.
- Pager provider lỗi.
- On-call schedule rỗng.
- Contact directory không truy cập được.
- Người primary không phản hồi.
- Bridge link hết hạn hoặc host không thể mở.
- Vendor support portal không truy cập được.
- Bản offline không mở được hoặc đã cũ.

Với mỗi kịch bản, xác định:
- Kênh nào vẫn hoạt động?
- Ai kích hoạt fallback?
- Có cần xác minh danh tính lại không?
- Contact nào được gọi?
- Thông điệp tối thiểu là gì?
- Ai ghi nhận acknowledgment?
- Khi nào chuyển sang phương án tiếp theo?
- Có thể quay về kênh chính lúc nào?
- Bằng chứng nào chứng minh fallback thành công?

Không cần làm gián đoạn hệ thống thật để thử. Có thể mô phỏng dependency failure hoặc dùng test tenant/bridge riêng, miễn là đường liên lạc được kiểm tra đủ thực tế.

## 24. Diễn tập liên lạc khẩn cấp

Tabletop hoặc drill kiểm tra khả năng phối hợp của con người và công cụ.

Một drill nên có:
- Mục tiêu và phạm vi.
- Kịch bản, severity và trigger.
- Người điều phối và người quan sát.
- Danh sách role tham gia.
- Kênh chính và kênh dự phòng cần thử.
- Thời gian bắt đầu/kết thúc.
- Expected acknowledgement và escalation.
- Quy tắc dừng nếu test gây ảnh hưởng thật.
- Cách ghi kết quả và follow-up.

Ví dụ kịch bản: SSO và chat chính không khả dụng trong khi Order API bị lỗi diện rộng. Người điều phối phải gọi primary on-call qua pager/voice, mở bridge dự phòng, tập hợp database và platform leads, thông báo business owner và ghi nhận ai đã acknowledge. Người quan sát ghi thời gian, lỗi liên lạc và điểm phụ thuộc chung.

### Tiêu chí thành công

- Đúng người nhận được thông báo.
- Người nhận xác nhận trong mục tiêu.
- Secondary được gọi khi primary không phản hồi.
- Incident commander hoặc deputy tiếp quản.
- Bridge dự phòng mở được.
- Business contact được thông báo đúng phạm vi.
- Kênh không tiết lộ thông tin vượt quyền.
- Timeline và quyết định được ghi lại.
- Các lỗi được chuyển thành action có owner và deadline.

## 25. Quyền truy cập và khả năng tham gia bridge

Người nhận được thông báo nhưng không vào được bridge hoặc dashboard thì vẫn không thể đóng góp.

Kiểm tra:
- Participant có tài khoản hoạt động.
- Group membership đúng.
- MFA và thiết bị xác thực sẵn sàng.
- Có quyền join bridge, channel và incident record.
- Có quyền truy cập runbook và dashboard cần thiết.
- Vendor participant được mời qua quy trình được phê duyệt.
- Temporary access có thời hạn và audit.
- Quyền bị thu hồi khi role kết thúc.

Không chia sẻ bridge PIN hoặc link quản trị trong một danh sách công khai. Với bridge khẩn cấp, xác định host/backup host và cách cấp quyền khi identity system gặp lỗi.

## 26. Bảo đảm liên lạc trong security incident

Security incident có thể yêu cầu kênh hạn chế người tham gia để tránh lộ dữ liệu điều tra hoặc làm lộ phương án containment.

Cần quy định:
- Security incident commander và deputy.
- Security operations contact.
- Forensics/IR provider contact.
- Legal/privacy/compliance contact.
- Service owner và platform owner cần tham gia.
- Kênh trao đổi được phê duyệt và phân quyền.
- Phương thức xác thực participant.
- Quy tắc lưu evidence và hạn chế export.
- Kênh liên lạc thay thế nếu collaboration tenant bị compromise.

Không dùng tenant, email hoặc endpoint có thể đã bị xâm nhập làm kênh duy nhất để điều phối sự cố bảo mật. Chọn out-of-band channel theo incident response plan và xác minh danh tính trước khi chia sẻ chi tiết nhạy cảm.

## 27. Bảo đảm liên lạc khi disaster recovery hoặc mất cơ sở hạ tầng

Khi mất region, văn phòng hoặc network, contact directory và bridge phải sẵn sàng từ một failure domain khác.

Kiểm tra:
- Danh bạ có thể truy cập từ thiết bị ngoài văn phòng.
- Kênh liên lạc không phụ thuộc region bị sự cố.
- Có hotline hoặc bridge độc lập.
- Người tham gia có thiết bị và nguồn điện dự phòng cần thiết.
- Vendor và continuity contact có thể tham gia.
- Có cách xác minh người nhận khi hệ thống identity chính mất.
- Bản offline có thể truy cập an toàn.
- Có danh sách vai trò được phép kích hoạt DR.
- Có phương án liên lạc với nhân viên ở vùng bị ảnh hưởng.

Business continuity plan cần liên kết với incident communication plan. Một dịch vụ có thể khôi phục kỹ thuật nhưng không thể vận hành nếu thiếu người có thẩm quyền quyết định hoặc thiếu liên lạc với bên phụ thuộc.

## 28. Runbook khi không liên lạc được primary contact

1. Xác định incident ID, severity, service và role cần gọi.
2. Kiểm tra on-call schedule tại thời điểm hiện tại.
3. Xác minh contact method và trạng thái delivery.
4. Thử lại theo số lần và khoảng thời gian được policy quy định.
5. Chuyển sang secondary method.
6. Gọi secondary on-call hoặc deputy.
7. Nếu không có acknowledgment, chuyển đến duty manager/escalation manager.
8. Kích hoạt incident commander hoặc business continuity escalation khi đạt trigger.
9. Dùng out-of-band channel nếu kênh chính có lỗi.
10. Ghi lại thời điểm, phương thức, kết quả và người tiếp quản.
11. Sau incident, sửa contact record và chạy lại verification.

Không gọi ngẫu nhiên nhiều người hoặc gửi dữ liệu nhạy cảm đến một nhóm rộng. Thực hiện theo cây liên lạc và quyền được phê duyệt.

## 29. Runbook khi kênh khẩn cấp chính bị lỗi

1. Xác định kênh lỗi và dependency nghi ngờ.
2. Xác minh đây là lỗi provider, identity, network hay endpoint.
3. Chuyển sang kênh dự phòng đã được chỉ định.
4. Gửi incident ID, severity, bridge reference và hướng dẫn tham gia.
5. Xác nhận participant đã nhận và xác minh danh tính.
6. Giao một người quản lý danh sách người tham gia và acknowledgment.
7. Nếu kênh dự phòng cũng lỗi, chuyển sang phương án out-of-band tiếp theo.
8. Giữ incident record hoặc timeline ở nơi còn truy cập được.
9. Thông báo trạng thái kênh chính khi phục hồi.
10. Ghi post-incident action để xử lý dependency hoặc thay thế provider.

Không phụ thuộc vào cùng một SaaS để thông báo rằng SaaS đó đang bị outage. Phương án dự phòng cần được lưu ở nơi có thể truy cập trong failure mode đã xác định.

## 30. Runbook khi phát hiện danh bạ sai hoặc đã cũ

1. Đánh dấu record là failed/pending verification theo quy tắc.
2. Xác định role/service bị ảnh hưởng và khoảng thời gian có thể mất coverage.
3. Dùng source of truth để tìm owner hoặc người thay thế.
4. Liên hệ manager/team owner để xác nhận người đang đảm nhiệm.
5. Cập nhật contact method và schedule trong hệ thống có thẩm quyền.
6. Kiểm tra các bản sao trong runbook, offline directory và vendor record.
7. Gửi test notification đến contact mới.
8. Xác nhận acknowledgment và quyền truy cập.
9. Đóng action với evidence và thời điểm.
10. Đánh giá có incident hoặc alert nào đã bị bỏ lỡ do record sai hay không.

Không sửa một bản sao cục bộ rồi để nguồn chính giữ dữ liệu cũ. Cập nhật source of truth và để các tài liệu tham chiếu đồng bộ theo quy trình.

## 31. Mẫu thông điệp test liên lạc

Test message phải dễ phân biệt với incident thật, nhưng vẫn kiểm tra đúng đường truyền và hành vi acknowledge.

~~~text
[TEST - DO NOT OPEN INCIDENT]
Test ID: CONTACT-DRILL-2026-014
Role: Order API Primary On-call
Channel: Pager + backup voice
Sent at: 2026-12-01 09:00 UTC
Action: Acknowledge this test using the approved test workflow.
No production action is required.
Coordinator: Operational Readiness Team
~~~

Không dùng nội dung giả lập có thể khiến người nhận tưởng đang có sự cố thật. Test label phải được hỗ trợ ở cả notification, dashboard và incident management workflow. Sau test, xác nhận test alert đã resolve và không còn ticket/incident giả đang mở.

## 32. Mẫu contact directory record

Ví dụ YAML dưới đây minh họa cấu trúc. Dữ liệu là giả định; không đưa số điện thoại, email cá nhân hoặc secret thật vào ví dụ.

~~~yaml
contact_record:
  contact_id: role-order-api-primary
  display_name: Order API Primary On-call
  role: primary_on_call
  team_id: commerce-platform
  service_ids:
    - order-api
  environment: production
  schedule_ref: commerce-platform-primary
  primary_channel:
    type: pager
    target_ref: oncall-schedule-commerce-primary
  secondary_channel:
    type: voice
    target_ref: restricted-contact-vault-ref
  escalation:
    next_role: order-api-secondary-on-call
    policy_ref: order-api-critical-escalation
  availability:
    coverage: 24x7
    timezone: UTC
  authority:
    may_acknowledge: true
    may_declare_major_incident: false
  verification:
    status: verified
    last_verified_at: "2026-12-01T09:00:00Z"
    verified_by: operational-readiness-owner
  lifecycle:
    effective_at: "2026-12-01T00:00:00Z"
    expires_at: null
    source_ref: service-catalog-and-oncall-platform
~~~

Trong triển khai thật, không lưu số cá nhân hoặc secret trực tiếp trong YAML nếu repository có phạm vi truy cập rộng. Dùng reference đến contact vault hoặc hệ thống identity được bảo vệ. Trường coverage và timezone phải theo lịch trực thực tế.

## 33. Mẫu kiểm chứng kênh khẩn cấp

| Trường | Giá trị cần ghi |
|---|---|
| Test ID | Định danh duy nhất |
| Service/role | Dịch vụ và vai trò được kiểm tra |
| Scenario | Tình huống giả lập |
| Primary channel | Kênh chính |
| Backup channel | Kênh dự phòng |
| Dependency under test | Identity, network, carrier, provider |
| Expected recipient | Role hoặc schedule |
| Sent timestamp | Thời điểm gửi |
| Delivery result | Thành công/thất bại |
| Acknowledgement | Người nhận và thời điểm |
| Escalation result | Tuyến đã kích hoạt |
| Bridge result | Join/host/backup host |
| Evidence reference | Log, ticket hoặc drill report |
| Finding | Sai thông tin, quyền, độ trễ hoặc dependency |
| Owner/due date | Người sửa và thời hạn |
| Retest result | Kết quả kiểm tra lại |

Mỗi test phải có kết luận. "Đã gửi" chỉ là một trạng thái kỹ thuật; cần ghi rõ có đúng người nhận và có xác nhận hay không.

## 34. Quản lý thay đổi danh bạ và kênh

Thay đổi contact, channel, provider hoặc bridge có thể làm hỏng quy trình ứng phó. Các thay đổi quan trọng cần có:
- Requester và lý do.
- Role/service bị ảnh hưởng.
- Source of truth cần cập nhật.
- Security/access review.
- Kế hoạch chuyển tiếp và thời điểm hiệu lực.
- Test trước hoặc sau thay đổi.
- Cập nhật runbook và offline copy.
- Owner xác nhận.
- Rollback/fallback nếu kênh mới không hoạt động.

Không xóa kênh cũ trước khi kênh mới được kiểm thử và các nhóm liên quan đã nhận thông báo. Khi đổi vendor, kiểm tra entitlement và hotline trước ngày chuyển đổi. Khi đổi identity provider, test cả primary và out-of-band path.

## 35. Theo dõi chất lượng danh bạ và kênh theo service

Dashboard có thể tổng hợp:
- Contact critical chưa verified.
- Role không có primary hoặc secondary.
- Schedule có coverage gap.
- Contact method bị bounce hoặc fail.
- Acknowledgment chậm hơn mục tiêu.
- Kênh dự phòng chưa test.
- Vendor contact sắp hết entitlement.
- Bridge link hoặc PIN sắp hết hiệu lực.
- Offline directory quá hạn.
- Record không có owner hoặc last verified.
- Finding quá hạn sau drill.
- Service có nhiều incident do liên lạc chậm.

Nên hiển thị theo service criticality và severity. Một record lỗi cho vai trò business continuity có thể quan trọng hơn nhiều contact informational chưa review. Không dùng tỷ lệ tổng hợp cao để che giấu một role critical đang không có coverage.

## 36. Bằng chứng cần có trong ORR

Hồ sơ readiness nên chứng minh cả dữ liệu, người, kênh và hành vi khi xảy ra lỗi.

| Bằng chứng | Nội dung cần chứng minh |
|---|---|
| Contact directory inventory | Role, owner, source of truth, scope và trạng thái |
| Ownership mapping | Service/team owner và người thay thế |
| On-call schedule | Primary/secondary, timezone, handoff và coverage |
| Escalation tree | Thứ tự, trigger, timeout và authority |
| Contact verification results | Test đến đúng người và acknowledgment |
| Channel inventory | Kênh chính, dự phòng, owner và dependency |
| Out-of-band plan | Phương án khi identity/network/collaboration lỗi |
| Bridge instructions | Link, dial-in, host, backup host và quyền |
| Vendor support record | Entitlement, hotline, escalation và hợp đồng |
| Access review | Participant có quyền cần thiết và quyền được thu hồi đúng |
| Privacy/security controls | Quyền xem, export, retention và bảo vệ contact data |
| Drill report | Kịch bản, timeline, participant, kết quả và action |
| Offline directory evidence | Version, expiry, encryption và phân phối |
| Update/change record | Joiner/mover/leaver, schedule và channel change |
| Runbook | No-response, channel outage, stale contact và fallback |
| Metrics/dashboard | Coverage, reach, acknowledgment và finding aging |

Một screenshot của danh sách contact không đủ. Cần bằng chứng test thực tế và kiểm tra nhánh không phản hồi hoặc kênh chính không khả dụng.

## 37. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Danh bạ có nguồn dữ liệu chính thức không? | Có source of truth và owner cho từng trường |
| Mỗi service có owner và deputy không? | Role và người thay thế được xác định |
| Lịch trực có coverage liên tục không? | Primary/secondary và handoff đã kiểm tra |
| Contact method đã được xác minh chưa? | Có kết quả reach và acknowledgment |
| Có kênh khẩn cấp chính và dự phòng không? | Có owner, dependency và test |
| Kênh dự phòng có độc lập failure domain không? | Đã phân tích SSO, network, carrier và provider |
| Có out-of-band channel không? | Có hướng dẫn và quyền truy cập khi IT chính lỗi |
| Vendor contact có đúng entitlement không? | Hotline, contract ID và escalation đã xác nhận |
| Người tham gia có quyền vào bridge không? | Access và backup host đã test |
| Có quy trình xác thực người gọi không? | Có callback và identity verification |
| Danh bạ có được bảo vệ không? | Least privilege, audit và retention |
| Joiner/mover/leaver có cập nhật không? | Có workflow và retest |
| Có diễn tập định kỳ không? | Có report, action owner và retest |
| Có bản offline còn hiệu lực không? | Có mã phiên bản, encryption và expiry |
| Có runbook khi primary/channel lỗi không? | Có fallback và escalation đã kiểm tra |
| ORR có bằng chứng end-to-end không? | Có delivery, acknowledgment, escalation và bridge test |

Nếu role critical không có người thay thế, contact chưa được xác minh, hoặc kênh dự phòng phụ thuộc cùng failure domain với kênh chính, đây là khoảng trống readiness cần được giải quyết trước khi bàn giao.

## 38. Những sai lầm thường gặp

**Chỉ lưu tên và email trong runbook.** Không biết ai đang trực hoặc ai có quyền quyết định. Liên kết danh bạ với role, schedule và authority.

**Dùng một số cá nhân làm điểm liên hệ duy nhất.** Người đó có thể nghỉ, đổi số hoặc không sẵn sàng. Có secondary và deputy được xác nhận.

**Cho rằng email delivered nghĩa là người nhận đã biết.** Mailbox có thể không được đọc. Đo acknowledgment và escalation.

**Dùng cùng một nền tảng cho tất cả kênh.** SSO hoặc SaaS outage có thể làm mất mọi phương tiện. Phân tích failure domain và chuẩn bị out-of-band.

**Không thử kênh dự phòng.** Một hotline có thể đã ngừng, bridge link hết hạn hoặc người tham gia không có quyền. Thực hiện drill định kỳ.

**Để contact list offline không có version/expiry.** Bản cũ tiếp tục được dùng trong incident. Mã hóa, version hóa, giới hạn thời hạn và thu hồi bản cũ.

**Ghi thông tin nhạy cảm trong danh bạ.** Số cá nhân, support PIN hoặc secret bị lộ. Giới hạn dữ liệu và dùng vault reference.

**Không cập nhật khi nhân sự rời nhóm.** Alert và escalation tiếp tục gửi đến người không còn trách nhiệm. Gắn danh bạ với joiner/mover/leaver.

**Không phân biệt contact với risk/incident authority.** Người nhận cuộc gọi có thể không được phép quyết định. Ghi rõ quyền và người thay thế.

**Gọi vendor qua hotline không đúng entitlement.** Ticket bị từ chối hoặc xử lý sai mức độ. Xác minh contract ID, support tier và escalation.

**Không ghi kết quả drill.** Tổ chức không biết lỗi nào đã xảy ra và ai sửa. Ghi evidence, owner, due date và retest.

**Đưa tất cả mọi người vào mọi kênh.** Tạo nhiễu và lộ thông tin. Chọn participant theo role, incident type và need-to-know.

## 39. Tiêu chí hoàn tất kiểm chứng danh bạ và kênh khẩn cấp

Bước đánh giá có thể được xem là hoàn tất khi:

- Mỗi dịch vụ có contact directory gắn với source of truth và owner chịu trách nhiệm.
- Các role critical có primary, secondary hoặc deputy cùng quyền tiếp quản cần thiết.
- On-call schedule có coverage, timezone và handoff rõ.
- Contact method đã được thử và có bằng chứng người nhận đúng đã acknowledge.
- Escalation tree quy định trigger, timeout, thứ tự gọi và điểm dừng.
- Kênh chính, kênh dự phòng và out-of-band channel có owner và dependency được ghi nhận.
- Failure domain của các kênh đã được phân tích, có phương án khi identity, network, carrier hoặc provider lỗi.
- Vendor contact và support entitlement đã được xác minh.
- Bridge, participant access, host và backup host đã được thử.
- Danh bạ được bảo vệ bằng least privilege, audit, retention và quy tắc xử lý dữ liệu cá nhân.
- Joiner/mover/leaver và thay đổi lịch trực cập nhật danh bạ theo workflow.
- Drill kiểm tra primary, secondary, escalation và fallback có report và action owner.
- Bản offline được mã hóa, version hóa, có expiry và có thể truy cập trong failure mode đã xác định.
- Runbook xử lý được no-response, stale contact và emergency channel outage.
- ORR lưu evidence, metrics, owner và rủi ro còn lại.

Khi người điều phối có thể tìm đúng role từ nguồn dữ liệu được quản lý, liên lạc được với người đang trực, nhận được acknowledgment, chuyển tuyến khi không có phản hồi và tiếp tục điều phối qua kênh độc lập khi hệ thống chính gặp lỗi, danh bạ và kênh khẩn cấp mới có đủ bằng chứng để được chấp nhận trong ORR.
