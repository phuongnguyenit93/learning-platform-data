# Xác nhận nguồn lực trực, đầu mối phụ thuộc và kênh điều phối

Một kế hoạch go-live chỉ khả thi khi những người cần hành động có mặt, biết trách nhiệm của mình và có thể liên lạc được trong suốt thời gian triển khai cũng như giai đoạn theo dõi sau triển khai. Một service có dashboard, runbook và lịch phát hành đầy đủ vẫn có thể gặp sự cố kéo dài nếu primary on-call đang nghỉ, specialist database không có trong rotation, đầu mối nhà cung cấp không hỗ trợ ngoài giờ hoặc kênh điều phối chỉ truy cập được bằng hệ thống đang gặp sự cố.

Trước go-live, nhóm cần xác nhận ba phần liên kết với nhau:

- **Nguồn lực trực:** ai chịu trách nhiệm giám sát, nhận page, điều tra, quyết định và thực hiện hành động.
- **Đầu mối phụ thuộc:** ai có thể hỗ trợ từng nền tảng, dịch vụ nội bộ và nhà cung cấp mà workload phụ thuộc.
- **Kênh điều phối:** nơi nhóm tập hợp, cập nhật trạng thái, ghi quyết định và liên lạc với các bên liên quan.

Việc xác nhận phải dựa trên lịch trực thực tế, kiểm tra khả năng liên hệ, quyền truy cập, quy trình escalation và phương án dự phòng. Tên người trong một tài liệu tĩnh chưa chứng minh người đó đang trực hoặc có thể xử lý sự cố. Trong Operational Readiness Review (ORR), cần có bằng chứng rằng đội vận hành có thể tập hợp đúng người và phối hợp được khi dịch vụ gặp vấn đề vào bất kỳ thời điểm nào đã cam kết hỗ trợ.

## 1. Mục tiêu của việc xác nhận nguồn lực go-live

Việc xác nhận nhằm trả lời:

1. Ai chịu trách nhiệm chính cho dịch vụ trong thời gian go-live?
2. Ai nhận cảnh báo đầu tiên và ai thay thế nếu người đó không phản hồi?
3. Những chuyên gia nào cần tham gia khi lỗi nằm ở database, network, identity, security hoặc dependency?
4. Ai có quyền quyết định dừng rollout, rollback, failover hoặc kích hoạt incident process?
5. Đầu mối nội bộ và nhà cung cấp có sẵn sàng trong khung giờ triển khai không?
6. Kênh nào dùng để điều phối kỹ thuật, ghi nhận quyết định và thông báo trạng thái?
7. Nếu SSO, email, chat hoặc nền tảng incident chính bị lỗi, nhóm liên lạc bằng cách nào?
8. Ca trực được bàn giao như thế nào khi go-live kéo dài qua nhiều múi giờ hoặc nhiều ngày?

Kết quả cần là một kế hoạch staffing và communication có owner, khung giờ, contact route, escalation path, backup và bằng chứng kiểm tra. Kế hoạch phải phù hợp với mức hỗ trợ đã cam kết cho dịch vụ.

## 2. Xác định thời gian cần có người trực

Không phải mọi go-live đều cần cùng một mức coverage. Cần xác định thời gian từ lúc bắt đầu chuẩn bị đến khi kết thúc giai đoạn hypercare hoặc chuyển sang vận hành thường nhật.

Các khoảng thời gian cần xem xét:

- Readiness check trước giờ triển khai.
- Change/deployment window.
- Observation window sau rollout.
- Thời gian theo dõi traffic tăng dần hoặc mở rộng tenant.
- Hypercare sau go-live.
- Thời gian bàn giao sang rotation vận hành chuẩn.
- Các mốc batch, settlement hoặc hoạt động nghiệp vụ đầu tiên sau khi bật dịch vụ.

Một lịch trực chỉ bao phủ giờ triển khai có thể chưa đủ. Lỗi có thể chỉ xuất hiện khi batch chạy, traffic tăng hoặc dữ liệu tích lũy sau vài giờ. Cần xác định thời điểm kết thúc coverage dựa trên risk và tín hiệu ổn định, không chỉ dựa trên thời điểm deployment command hoàn tất.

Ghi rõ:

- Ngày bắt đầu và kết thúc.
- Giờ bắt đầu/kết thúc theo UTC và múi giờ địa phương.
- Service tier và mức hỗ trợ yêu cầu.
- Khoảng thời gian có primary, secondary và specialist coverage.
- Khoảng thời gian có vendor support.
- Người có quyền gia hạn hypercare hoặc gọi thêm nguồn lực.

## 3. Xây dựng mô hình trực phù hợp với service tier

Mô hình trực cần phù hợp với mức độ quan trọng, SLO, RTO, RPO và cam kết hỗ trợ. Một dịch vụ 24x7 không thể dựa vào một người chỉ làm việc giờ hành chính.

Các mô hình thường gặp:

| Mô hình | Khi phù hợp | Điểm cần xác nhận |
|---|---|---|
| Business-hours support | Dịch vụ nội bộ hoặc mức criticality thấp có giờ hỗ trợ xác định | Ngoài giờ có thể chờ tới ca tiếp theo hay cần escalation khẩn cấp? |
| Extended-hours coverage | Dịch vụ hoạt động dài hơn giờ hành chính | Ai nhận page ngoài giờ và có backup không? |
| 24x7 on-call rotation | Dịch vụ cốt lõi hoặc có cam kết liên tục | Rotation, backup, fatigue, escalation và handover |
| Follow-the-sun | Nhóm phân tán theo múi giờ | Chuyển giao giữa khu vực và khoảng trống giữa ca |
| Dedicated go-live bridge | Thay đổi rủi ro cao hoặc lần ra mắt lớn | Vai trò, thời gian có mặt và điều kiện giải tán bridge |

Không chọn mô hình chỉ dựa trên số lượng nhân sự. Cần kiểm tra kỹ năng, quyền truy cập, khả năng ra quyết định và thời gian phản hồi.

## 4. Xác nhận primary và secondary on-call

Mỗi dịch vụ cần chỉ rõ người hoặc rotation chịu trách nhiệm đầu tiên và tuyến thay thế. Với mỗi ca trực, xác nhận:

- Primary on-call đang được gán đúng ngày và giờ.
- Secondary/backup on-call có thể được gọi khi primary không acknowledge.
- Lịch trực phản ánh nghỉ phép, ngày lễ, đổi ca và thời gian bàn giao.
- Paging policy dùng đúng service/team routing.
- Người trực có quyền truy cập vào dashboard, log, trace và runbook.
- Người trực biết cách mở incident, gọi specialist và liên hệ incident commander.
- Có phương án nếu cả primary và secondary không phản hồi.

Không chỉ xem tên trong lịch. Hãy kiểm tra một page test có kiểm soát hoặc quy trình xác minh tương đương để chứng minh notification tới đúng người và acknowledgement được ghi nhận. Thực hiện theo policy, tránh gửi page thử gây nhầm lẫn thành incident thật.

Nếu lịch trực do hệ thống bên ngoài quản lý, lưu reference tới schedule và xác nhận snapshot có thời điểm. Một file roster cũ không đủ làm bằng chứng cho ngày go-live.

## 5. Xác nhận năng lực và quyền hạn của người trực

Người nhận page cần có khả năng thực hiện bước đầu an toàn. Họ không nhất thiết tự sửa mọi loại lỗi, nhưng phải biết cách đánh giá mức độ, bảo vệ dịch vụ và gọi đúng chuyên gia.

Với từng vai trò, xác nhận:

- Hiểu service architecture và dependency chính.
- Biết SLI/SLO, alert threshold và dấu hiệu degradation.
- Có quyền truy cập production theo least privilege.
- Có thể dùng runbook và công cụ quan sát.
- Biết dừng rollout hoặc kích hoạt escalation theo thẩm quyền.
- Biết phân biệt hành động an toàn với hành động cần approval.
- Biết nơi ghi timeline, incident ID và quyết định.
- Biết liên hệ backup và specialist.

Nếu một người chỉ có kỹ năng nhưng không có quyền truy cập cần thiết, nguồn lực đó chưa sẵn sàng. Nếu người đó có quyền nhưng chưa biết rollback boundary hoặc cách xác minh data integrity, cần bổ sung rehearsal hoặc giới hạn phạm vi hành động.

## 6. Lập danh sách specialist và dependency owner

Một sự cố production có thể vượt khỏi phạm vi của service team. Cần lập danh sách đầu mối có thể hỗ trợ các miền phụ thuộc:

- Application/service team.
- Database và data platform.
- Network, DNS, CDN và load balancer.
- Cloud/platform/infrastructure.
- Identity, access management và certificate.
- Security/SOC và privacy.
- Messaging, queue và event platform.
- Storage, backup và disaster recovery.
- Observability và incident tooling.
- Customer support/service desk.
- Product/business owner.
- Vendor/provider support.

Với mỗi dependency, xác định owner chịu trách nhiệm kỹ thuật và đầu mối escalation. Không dùng tên nhóm chung nếu không biết cách gọi người trực cụ thể.

## 7. Lập dependency contact matrix

Một contact matrix nên liên kết thành phần với đầu mối, mức hỗ trợ và cách gọi:

| Dependency/miền | Primary contact | Backup/escalation | Coverage | Vai trò khi go-live |
|---|---|---|---|---|
| Checkout API | Application on-call | Service lead | 24x7 | Điều tra lỗi request và rollout |
| Database | DBA on-call | Data platform lead | Theo service tier | Replication, query, restore |
| Network/DNS | Network on-call | Infrastructure manager | Theo change window | Routing, DNS, connectivity |
| Identity | IAM on-call | Security lead | Theo service tier | Token, policy và access |
| Cloud platform | Platform on-call | Cloud provider support | 24x7 hoặc theo hợp đồng | Region, quota, control plane |
| Payment provider | Vendor support contact | Account escalation | Theo hợp đồng | Payment status và provider outage |

Các tên trong bảng là vai trò minh họa. Bản dùng thực tế cần có contact route cụ thể, không đưa dữ liệu cá nhân nhạy cảm vào tài liệu công khai. Có thể lưu số điện thoại hoặc thông tin liên hệ chi tiết trong hệ thống được kiểm soát quyền.

Với mỗi dependency, ghi:

- Tên service/provider và criticality.
- Owner nội bộ.
- Primary và backup contact route.
- Giờ hỗ trợ và timezone.
- SLA/support tier và thời gian phản hồi.
- Cách mở ticket/case.
- Cách escalation khi không có phản hồi.
- Runbook và dependency map liên quan.
- Ngày xác minh contact gần nhất.

## 8. Kiểm tra coverage của đầu mối phụ thuộc

Một contact matrix có thể đầy đủ về mặt tên gọi nhưng vẫn có khoảng trống:

- Team chỉ hỗ trợ trong giờ hành chính trong khi service chạy 24x7.
- Vendor support yêu cầu contract ID hoặc quyền account mà on-call không có.
- Người liên hệ nghỉ phép nhưng chưa có backup.
- Escalation contact chỉ nhận email, không có kênh khẩn cấp.
- Nhóm phụ thuộc có lịch trực nhưng không biết service mới đã go-live.
- Người trực không có quyền mời vendor vào bridge.

Tạo coverage map theo thời gian để phát hiện khoảng trống. Nếu dependency critical không có hỗ trợ trong một khung giờ, cần phương án thay thế: thay đổi thời điểm go-live, giảm phạm vi, có specialist standby hoặc chấp nhận rủi ro theo đúng thẩm quyền.

Không giả định hợp đồng có support 24x7 nếu điều khoản chỉ nêu response time trong business hours. Xác nhận support tier và escalation route thực tế.

## 9. Xác nhận vendor và bên thứ ba

Với provider bên ngoài, cần chuẩn bị thông tin để mở case nhanh:

- Customer/account/tenant identifier.
- Contract hoặc support plan.
- Service/product đang sử dụng.
- Region, endpoint và resource reference.
- Mức độ ảnh hưởng và thời điểm bắt đầu.
- Provider request ID hoặc correlation ID nếu có.
- Kênh portal/phone/escalation được phép.
- Người nội bộ có quyền mở case và phê duyệt thay đổi.
- Người có quyền trao đổi dữ liệu hoặc log với provider.

Trước go-live, xác nhận vendor biết lịch thay đổi nếu họ cần tham gia. Với dependency quan trọng, có thể cần mở support case chuẩn bị hoặc xác nhận maintenance window theo quy trình của nhà cung cấp.

Không gửi secret, token hoặc dữ liệu khách hàng không được phép vào ticket vendor. Cần dùng kênh bảo mật và dữ liệu đã mask.

## 10. Phân vai trong go-live và incident coordination

Một go-live có nhiều người tham gia cần vai trò rõ. Một người có thể kiêm nhiệm vai trò ở sự kiện nhỏ, nhưng phải chỉ định ai làm gì.

| Vai trò | Trách nhiệm |
|---|---|
| Go-live Lead | Điều phối tổng thể kế hoạch go-live và quyết định chuyển mốc theo thẩm quyền |
| Service Owner | Chịu trách nhiệm readiness và tác động dịch vụ |
| Technical Lead | Điều phối kỹ thuật và thứ tự thao tác |
| Change Implementer | Thực hiện bước triển khai được giao |
| Primary On-call | Nhận page và xử lý tuyến đầu |
| Secondary On-call | Hỗ trợ hoặc thay primary khi cần |
| Dependency Lead | Gọi và phối hợp các nhóm phụ thuộc |
| Incident Commander | Điều phối khi sự kiện trở thành incident |
| Scribe/Recorder | Ghi timeline, quyết định, owner và action |
| Communications Lead | Cập nhật stakeholder, khách hàng và support |
| Business Representative | Xác nhận business workflow và mức tác động |
| Vendor Coordinator | Quản lý case và escalation với provider |

Go-live Lead và Incident Commander có thể là hai người khác nhau. Khi xảy ra incident, cần chuyển quyền điều phối theo incident process và thông báo rõ ai đang giữ vai trò chỉ huy.

## 11. Xác định quyền quyết định và escalation

Trước go-live, thống nhất ai có quyền:

- Bắt đầu hoặc hoãn rollout.
- Dừng rollout hoặc đóng feature flag.
- Rollback/roll-forward.
- Chuyển traffic hoặc kích hoạt failover.
- Tạm dừng batch hoặc queue consumer.
- Kích hoạt incident severity cao.
- Mở vendor escalation.
- Gửi thông báo khách hàng.
- Gia hạn hypercare hoặc yêu cầu thêm nhân sự.

Không nên để nhiều người có quyền ra lệnh trái ngược trong cùng bridge. Với quyết định rủi ro cao, xác định người quyết định cuối cùng và người tư vấn kỹ thuật.

Escalation policy cần nêu trigger, người nhận, thời gian chờ, tuyến tiếp theo và hành động nếu không có phản hồi. Ví dụ: primary không acknowledge trong thời hạn paging policy thì hệ thống gọi secondary; nếu cả hai không phản hồi, escalation tới duty manager hoặc incident commander.

Các ngưỡng và thời gian phải theo policy thực tế của tổ chức. Không tự đặt một SLA phản hồi chung cho mọi service.

## 12. Chọn kênh điều phối chính

Kênh điều phối phải dễ tìm, dễ truy cập và phù hợp với mức độ nhạy cảm của thông tin.

Một bộ kênh thường gồm:

- **Incident bridge/voice:** trao đổi đồng bộ khi cần quyết định nhanh.
- **Coordination chat:** cập nhật ngắn, gọi người và chia sẻ trạng thái.
- **Incident/change record:** nguồn ghi nhận chính thức cho timeline, severity, quyết định và action.
- **Monitoring dashboard:** quan sát SLI, alert, logs, traces và business metrics.
- **Status communication channel:** cập nhật tới support, business và khách hàng theo policy.
- **Runbook/documentation:** hướng dẫn thao tác và thông tin dependency.

Không dùng chat làm nơi duy nhất lưu quyết định quan trọng. Nội dung cần được ghi vào incident/change record để có lịch sử và audit.

## 13. Kiểm tra quyền truy cập kênh trước go-live

Trước khi bắt đầu, xác minh:

- Tất cả người cần tham gia có thể mở bridge và chat.
- Tài khoản ngoài tổ chức hoặc vendor có cách tham gia được phê duyệt.
- Người trực có quyền xem dashboard và incident record.
- Scribe có thể cập nhật timeline và đính kèm evidence.
- Kênh có retention và audit phù hợp.
- Người thay thế có thể tiếp quản quyền điều phối.
- Kênh không phụ thuộc hoàn toàn vào hệ thống đang được triển khai hoặc có nguy cơ gặp sự cố.

Thực hiện một coordination test ngắn: mở bridge, xác nhận audio, kiểm tra quyền chat, gửi một thông điệp thử có đánh dấu rõ là test và đóng phiên. Không dùng thông báo thử gây nhầm lẫn với incident thật.

## 14. Chuẩn bị kênh dự phòng ngoài băng (out-of-band)

Nếu SSO, corporate chat, email hoặc mạng chính bị lỗi, nhóm vẫn cần phương án liên lạc. Out-of-band channel có thể là:

- Bridge phone dial-in được quản lý.
- Hệ thống paging độc lập với SSO chính.
- Contact tree hoặc emergency directory có quyền truy cập phù hợp.
- Kênh status/provider portal độc lập.
- Phương án liên lạc khẩn cấp được tổ chức phê duyệt.

Kênh dự phòng phải được bảo vệ. Không dùng nhóm chat cá nhân không được kiểm soát để chia sẻ thông tin khách hàng, credential hoặc dữ liệu nhạy cảm.

Kiểm tra:

- Ai được quyền sử dụng?
- Cách xác thực khi identity provider chính lỗi?
- Cách xác minh người gọi và tránh social engineering?
- Ai duy trì danh sách liên hệ?
- Khi nào kích hoạt kênh dự phòng?
- Cách ghi lại quyết định đã trao đổi ngoài băng?

## 15. Thiết lập cấu trúc incident bridge

Bridge nên có quy tắc đơn giản để tránh nhiều cuộc trao đổi song song không có điều phối:

1. Một người mở bridge và nêu mục tiêu.
2. Go-live Lead hoặc Incident Commander xác nhận vai trò.
3. Scribe ghi thời gian, trạng thái và quyết định.
4. Người tham gia nêu tên/nhóm và vai trò.
5. Các nhóm báo cáo theo dependency hoặc workstream.
6. Mọi hành động có owner và thời điểm cập nhật.
7. Quyết định quan trọng được đọc lại và xác nhận.
8. Communications Lead gửi thông tin ra các kênh bên ngoài bridge.
9. Khi kết thúc, ghi summary và chuyển action item.

Không để toàn bộ người tham gia nói đồng thời. Các cập nhật nên theo cấu trúc: trạng thái hiện tại, bằng chứng, tác động, hành động tiếp theo, owner và thời điểm cập nhật tiếp.

## 16. Dùng một mẫu cập nhật trạng thái thống nhất

Trong bridge, có thể dùng mẫu:

~~~text
Timestamp:
Workstream/dependency:
Owner:
Current status:
Observed evidence:
Customer/business impact:
Action in progress:
Blocker/decision needed:
Next update at:
~~~

Mẫu giúp giảm việc hỏi lại và tạo timeline có thể tổng hợp. Với thông tin nhạy cảm, chỉ ghi reference tới evidence store có quyền truy cập.

## 17. Xác nhận lịch trực và handover

Go-live có thể kéo dài qua nhiều ca. Handover phải có nội dung và người nhận xác nhận, không chỉ gửi một tin nhắn rằng “đã bàn giao”.

Thông tin handover gồm:

- Trạng thái rollout và phần việc đã hoàn thành.
- SLI/SLO, alert và dashboard cần theo dõi.
- Incident, defect hoặc risk đang mở.
- Hành động đang chạy và owner.
- Rollback boundary và quyết định đã đưa ra.
- Dependency đang chờ phản hồi.
- Customer communication đã gửi.
- Thời điểm và điều kiện cập nhật tiếp.
- Người bàn giao và người nhận.

Người nhận cần xác nhận đã đọc, có quyền truy cập và hiểu hành động tiếp theo. Nếu không có người nhận đủ năng lực, cần escalation thay vì kết thúc ca trực.

## 18. Kiểm tra tải trực và tránh phụ thuộc một cá nhân

Một người có thể là chuyên gia duy nhất của một thành phần, nhưng điều đó tạo single point of failure về nhân sự.

Đánh giá:

- Có ít nhất một người backup đủ năng lực không?
- Runbook có đủ để người khác thực hiện bước an toàn không?
- Quyền truy cập có thể cấp cho backup theo quy trình không?
- Có specialist khác ở múi giờ hoặc team khác không?
- Vendor có support route thay thế không?
- Người trực có đang đồng thời trực quá nhiều service critical không?
- Có giới hạn fatigue và thời gian nghỉ sau ca trực không?

Không coi một người luôn sẵn sàng là kế hoạch coverage. Cần rotation bền vững, backup và knowledge sharing.

## 19. Phối hợp nhiều nhóm và nhiều múi giờ

Với follow-the-sun hoặc team đa quốc gia:

- Lưu lịch theo UTC và hiển thị giờ địa phương.
- Kiểm tra daylight saving time (DST) và ngày lễ.
- Xác định overlap time để handover trực tiếp.
- Có người chịu trách nhiệm trong khoảng không có overlap.
- Ghi rõ timezone của vendor support.
- Tránh đặt go-live vào lúc mọi specialist cùng hết giờ làm.
- Xác định ngôn ngữ giao tiếp chung và cách ghi thuật ngữ kỹ thuật.

Nếu không có overlap, cần có handover bằng văn bản và một người nhận xác nhận. Không giả định nhóm tiếp theo đã đọc mọi tin nhắn trong chat.

## 20. Chuẩn bị nguồn lực cho các kịch bản đặc biệt

Một số go-live cần chuyên gia hoặc đầu mối bổ sung:

| Kịch bản | Nguồn lực cần xác nhận |
|---|---|
| Database migration | DBA, application owner, data validation và người có quyền rollback |
| Network/DNS cutover | Network, DNS, security và provider/carrier |
| Identity/certificate change | IAM, security, certificate owner và service team |
| Region failover | Cloud/platform, database, network, service owner và incident commander |
| Payment integration | Payment engineer, finance/business representative và vendor support |
| Data migration | Data owner, DBA, reconciliation owner và business approver |
| Security-sensitive launch | Security/SOC, privacy, incident response và legal/compliance khi cần |

Nguồn lực phải có mặt ở các checkpoint cần quyết định, không nhất thiết ngồi trên bridge suốt toàn bộ cửa sổ nếu không có việc. Tuy nhiên, thời gian phản hồi khi được gọi cần được xác nhận.

## 21. Lập contact tree và escalation path

Contact tree mô tả cách gọi người theo thứ tự:

~~~text
Service alert/page
  -> Primary on-call
      -> Secondary on-call (if no acknowledgement)
          -> Service duty lead
              -> Incident Commander / Duty Manager
                  -> Dependency owner(s)
                  -> Security / Business / Communications
                  -> Vendor support escalation
~~~

Đây là luồng tham khảo. Contact tree thực tế cần theo severity, service tier và policy. Có sự cố cần gọi Security/SOC ngay từ đầu; không nên luôn đợi hết mọi tuyến kỹ thuật mới escalation.

Với mỗi tuyến, xác định:

- Trigger gọi.
- Kênh gọi.
- Thời hạn acknowledge.
- Người hoặc rotation nhận tiếp.
- Điều kiện đóng escalation.
- Cách ghi nhận lần gọi không thành công.

## 22. Kiểm thử quy trình liên lạc trước ngày go-live

Một bài contact verification có thể gồm:

1. Kiểm tra roster theo ngày/giờ go-live.
2. Xác nhận primary và secondary.
3. Thực hiện page test theo quy trình được phép.
4. Xác nhận người nhận acknowledge.
5. Thử gọi một dependency owner quan trọng.
6. Xác nhận vendor portal/case route và support hours.
7. Mở bridge và kiểm tra quyền truy cập.
8. Kiểm tra out-of-band channel.
9. Xác nhận scribe có thể cập nhật incident/change record.
10. Ghi kết quả, gap và action owner.

Nếu contact verification thất bại, xử lý trước go-live hoặc đánh giá lại phạm vi/thời điểm. Không đánh dấu contact đã xác minh chỉ vì email gửi đi không báo lỗi.

## 23. Quản lý thông tin liên hệ và bảo mật

Contact list có thể chứa số điện thoại, địa chỉ email nội bộ, lịch trực và thông tin escalation. Cần:

- Lưu trong hệ thống có kiểm soát quyền.
- Chỉ chia sẻ với người cần biết.
- Không commit số điện thoại cá nhân hoặc thông tin nhạy cảm vào repository công khai.
- Dùng group/rotation alias khi có thể thay cho tên cá nhân.
- Cập nhật khi đổi ca, nghỉ phép hoặc thay đổi tổ chức.
- Có owner và ngày xác minh gần nhất.
- Audit quyền truy cập nếu danh sách chứa thông tin nhạy cảm.
- Có bản truy cập khẩn cấp theo policy khi hệ thống chính không hoạt động.

Trong runbook công khai, nên tham chiếu tới contact directory được kiểm soát thay vì sao chép thông tin cá nhân.

## 24. Quản lý thay đổi nhân sự trong thời gian go-live

Lịch trực có thể thay đổi ngay trước go-live do nghỉ bệnh, sự cố cá nhân hoặc thay đổi ca. Cần quy trình cập nhật:

- Người rời ca thông báo cho scheduler/rotation owner.
- Rotation owner chỉ định người thay thế đủ kỹ năng.
- Change Owner cập nhật contact matrix và bridge roster.
- Service Owner đánh giá ảnh hưởng nếu thiếu specialist.
- Các nhóm phụ thuộc và Communications Lead nhận cập nhật.
- Readiness checklist được đánh dấu lại nếu thay đổi ảnh hưởng điều kiện go/no-go.

Không để một tin nhắn trong chat là nguồn duy nhất cho thay đổi nhân sự. Cập nhật hệ thống lịch trực và hồ sơ go-live.

## 25. Điều kiện go/no-go về nguồn lực và điều phối

Trước khi bắt đầu, xác nhận:

- Primary và secondary on-call có mặt hoặc có coverage đã duyệt.
- Các specialist bắt buộc đã xác nhận thời gian phản hồi.
- Vendor contact và support tier phù hợp với cửa sổ.
- Go-live Lead, Technical Lead và decision owner đã được chỉ định.
- Incident Commander có thể được gọi theo escalation path.
- Communications Lead và scribe đã sẵn sàng.
- Tất cả người tham gia có quyền truy cập vào bridge, chat, dashboard và runbook.
- Kênh dự phòng hoạt động.
- Contact tree và page routing đã được kiểm thử.
- Không có khoảng trống coverage trong observation/hypercare.

Nếu một nguồn lực critical không sẵn sàng, lựa chọn có thể là hoãn, giảm phạm vi, chuyển cửa sổ hoặc có mitigation được người có thẩm quyền phê duyệt. Không tự động cho phép go-live chỉ vì deployment team đã sẵn sàng.

## 26. Theo dõi nguồn lực trong hypercare

Trong hypercare, xác nhận nguồn lực vẫn phù hợp với mức độ hoạt động:

- Ai theo dõi dashboard và alert?
- Ai xử lý defect hoặc customer report?
- Khi nào gọi dependency specialist?
- Ai quyết định giảm traffic hoặc tắt feature?
- Khi nào chuyển từ dedicated bridge về quy trình incident thông thường?
- Điều kiện nào cho phép kết thúc hypercare?

Hypercare không nên trở thành một trạng thái kéo dài không có điểm kết thúc. Đặt thời hạn, tiêu chí ổn định, owner và kế hoạch chuyển giao. Nếu tiêu chí chưa đạt, gia hạn theo quyết định có thẩm quyền và cập nhật lịch trực.

## 27. Mẫu go-live contact plan

Một bản kế hoạch có thể dùng cấu trúc:

~~~yaml
go_live:
  service: checkout-service
  window:
    start: "2026-12-08T15:00:00Z"
    end: "2026-12-08T17:00:00Z"
    timezone_display: "Asia/Ho_Chi_Minh"
  coverage:
    primary_on_call: "checkout-primary-rotation"
    secondary_on_call: "checkout-secondary-rotation"
    service_owner: "checkout-service-owner"
    go_live_lead: "release-duty-lead"
    incident_commander: "duty-manager-rotation"
  dependencies:
    - name: database
      owner: "database-on-call"
      backup: "data-platform-duty"
      coverage: "24x7"
    - name: payment-provider
      owner: "vendor-support-portal"
      escalation: "contracted-critical-support"
      coverage: "per-support-contract"
  coordination:
    bridge: "approved-incident-bridge-reference"
    chat: "approved-go-live-channel"
    incident_record: "incident-management-system"
    fallback: "approved-out-of-band-contact-route"
  checks:
    page_test: passed
    bridge_test: passed
    dependency_contacts_confirmed: true
    handover_owner_assigned: true
~~~

Đây là ví dụ về cấu trúc, không phải schema bắt buộc. Reference phải trỏ tới hệ thống thật có quyền truy cập phù hợp; không dùng placeholder như thể đó là contact đã xác minh.

## 28. Ví dụ: go-live có payment provider phụ thuộc

Một dịch vụ checkout triển khai tích hợp payment provider mới vào tối thứ Sáu. Luồng thanh toán có thể cần hỗ trợ từ application team, database team, network/security và provider.

Trước go-live:

1. Xác nhận primary/secondary checkout on-call trong toàn bộ change và observation window.
2. Xác nhận payment engineer và DBA có thể tham gia khi được gọi.
3. Xác minh provider có critical support trong giờ đó và ai có quyền mở case.
4. Kiểm tra page route và escalation khi primary không acknowledge.
5. Mở bridge, xác nhận vendor có thể tham gia qua kênh được duyệt.
6. Chỉ định Incident Commander, scribe và Communications Lead.
7. Kiểm tra dashboard payment success, timeout, duplicate authorization và reconciliation.
8. Xác nhận rollback/feature flag decision owner.

Nếu provider chỉ hỗ trợ business hours, nhóm cần đổi cửa sổ hoặc phê duyệt một phương án khác có thể thực thi. Không coi contact account manager là tương đương với critical incident support.

## 29. Ví dụ: thiếu specialist trong ngày go-live

Một migration database cần DBA có quyền thực hiện bước promotion và xác minh replication. Trước go-live một ngày, DBA primary báo nghỉ và backup chưa từng thực hiện thao tác này.

Nhóm cần:

- Cập nhật roster và xác định backup thực sự có kỹ năng.
- Kiểm tra quyền truy cập và break-glass nếu cần.
- Rehearse các bước cần thiết với người thay thế.
- Đánh giá lại thời gian và rollback boundary.
- Quyết định hoãn hoặc giảm phạm vi nếu không có người đủ năng lực.
- Cập nhật bridge roster, contact matrix và stakeholder notice.

Không giữ nguyên lịch chỉ vì change đã được phê duyệt. Readiness phụ thuộc nguồn lực thực tế tại thời điểm bắt đầu.

## 30. Những lỗi thường gặp

- **Chỉ ghi tên primary:** không có backup khi người trực không phản hồi.
- **Roster lỗi thời:** lịch không phản ánh nghỉ phép hoặc đổi ca.
- **Không kiểm tra paging:** alert gửi tới alias sai hoặc không có người acknowledge.
- **Thiếu specialist:** service team không thể xử lý dependency critical.
- **Nhầm account manager với support escalation:** vendor không có tuyến hỗ trợ khẩn cấp.
- **Không xác nhận quyền truy cập:** người trực có mặt nhưng không thể xem dashboard hoặc thao tác.
- **Chỉ dùng một kênh chat:** hệ thống chat/SSO lỗi làm mất điều phối.
- **Không có out-of-band route:** mọi phương tiện liên lạc phụ thuộc cùng một hệ thống.
- **Không có người ghi nhận:** quyết định và timeline bị thất lạc.
- **Không phân biệt Go-live Lead và Incident Commander:** quyền điều phối mơ hồ khi có incident.
- **Không handover giữa ca:** người nhận không biết risk và hành động đang mở.
- **Hypercare không có tiêu chí kết thúc:** nguồn lực bị kéo dài hoặc kết thúc quá sớm.
- **Lưu thông tin cá nhân không kiểm soát:** contact directory tạo rủi ro bảo mật.

## 31. Đưa nguồn lực và kênh điều phối vào Operational Readiness Review

ORR cần xác nhận đội vận hành, nhóm phụ thuộc và phương tiện điều phối đủ khả năng hỗ trợ dịch vụ trong khung giờ đã cam kết.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Coverage window | Nguồn lực có bao phủ deployment, observation và hypercare không? | Go-live roster và coverage calendar |
| Primary/backup | Có primary, secondary và tuyến escalation không? | On-call schedule và paging test |
| Competency/access | Người trực có kỹ năng, quyền và runbook cần thiết không? | Access check, training/rehearsal record |
| Dependency contacts | Mỗi dependency critical có owner và backup không? | Dependency contact matrix |
| Vendor support | Support tier, giờ hỗ trợ và escalation đã xác minh chưa? | Contract/support plan và case route |
| Decision rights | Ai có quyền go/no-go, rollback, failover và incident activation? | RACI, authority matrix và change record |
| Coordination channel | Bridge, chat, incident record và dashboard có truy cập được không? | Coordination test và channel references |
| Out-of-band | Có phương án liên lạc khi SSO/chat/email lỗi không? | Fallback procedure và test evidence |
| Handover | Ca trực tiếp theo nhận đủ trạng thái và action không? | Handover template và acknowledgement |
| Communications | Khách hàng, support và business biết kênh cập nhật chưa? | Communication plan và notice |
| Hypercare | Có owner, staffing và exit criteria không? | Hypercare plan và readiness gate |
| Governance | Contact list có owner, access control và review date không? | Contact directory metadata và review record |

Trước buổi review, Service Owner nên chuẩn bị on-call roster, contact matrix, coverage map, page test, vendor support confirmation, RACI, escalation tree, coordination channel references, out-of-band procedure và hypercare plan. Người review cần kiểm tra bằng chứng gần ngày go-live, vì roster và support availability có thể thay đổi.

Nếu dependency critical không có đầu mối hoặc kênh điều phối chưa được kiểm thử, ORR cần ghi nhận gap, owner và điều kiện đóng trước khi cho phép go-live theo mức rủi ro.

## 32. Checklist xác nhận nguồn lực và điều phối

1. Coverage window bao gồm readiness, deployment, observation và hypercare.
2. Mô hình trực phù hợp service tier và cam kết hỗ trợ.
3. Primary và secondary on-call được xác nhận theo lịch thực tế.
4. Page routing và acknowledgement được kiểm tra.
5. Người trực có kỹ năng, quyền truy cập và runbook cần thiết.
6. Dependency critical có owner, backup và escalation route.
7. Vendor support hours, tier và contact được xác nhận theo hợp đồng.
8. Contact matrix có timezone, ngày xác minh và owner cập nhật.
9. Go-live Lead, Technical Lead, Incident Commander, scribe và Communications Lead được chỉ định.
10. Quyền go/no-go, rollback, failover và incident activation được ghi rõ.
11. Bridge, chat, incident record, dashboard và runbook có thể truy cập.
12. Coordination test được thực hiện trước go-live.
13. Out-of-band channel hoạt động và có kiểm soát bảo mật.
14. Contact tree có trigger, thời hạn acknowledge và tuyến tiếp theo.
15. Handover giữa các ca có người bàn giao và người nhận xác nhận.
16. Nguồn lực không phụ thuộc vào một cá nhân duy nhất.
17. Timezone, DST, ngày nghỉ và vendor coverage được tính đến.
18. Hypercare có staffing, owner, thời hạn và exit criteria.
19. Thay đổi nhân sự được cập nhật vào roster và go-live record.
20. Contact information được lưu và chia sẻ theo policy bảo mật.
21. Gap về nguồn lực hoặc kênh có owner và quyết định go/no-go rõ.
22. ORR lưu evidence và residual risk có người chịu trách nhiệm.

Xác nhận nguồn lực trực, đầu mối phụ thuộc và kênh điều phối giúp kế hoạch go-live có thể thực hiện trong điều kiện thực tế. Khi từng ca có người nhận trách nhiệm, dependency có tuyến hỗ trợ, quyết định có người sở hữu và mọi nhóm có kênh liên lạc đã kiểm tra, tổ chức có thể phản ứng nhanh hơn, tránh khoảng trống hỗ trợ và bàn giao dịch vụ an toàn vào vận hành thường nhật.
