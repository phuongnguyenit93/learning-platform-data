# Xác định người cần biết, người cần quyết định và người cần hành động

09:17 UTC. Một lỗi ở luồng xác nhận thanh toán khiến một nhóm giao dịch bị treo. Incident Commander (IC) đăng thông báo vào kênh kỹ thuật với nội dung “Payment API đang lỗi, mọi người kiểm tra giúp”. Mười lăm người đọc tin nhưng không ai được giao kiểm tra hàng đợi. Business Owner không biết mình cần quyết định có tạm dừng retry hay không. Nhóm Customer Support nhận được ba ETA khác nhau từ ba kỹ sư. Lãnh đạo hỏi liệu có cần thông báo khách hàng, nhưng chưa ai tổng hợp phạm vi ảnh hưởng và mức độ chắc chắn của dữ kiện.

Vấn đề không nằm ở việc thiếu người trong nhóm chat. Vấn đề là thông tin chưa được gửi đúng người, yêu cầu chưa gắn với quyền quyết định, và hành động chưa có owner chịu trách nhiệm. Một thông báo gửi cho quá nhiều người có thể vẫn bỏ sót người có quyền chốt. Một người được CC không có nghĩa là họ đã nhận trách nhiệm. Một người có chuyên môn không nhất thiết có quyền chấp thuận rủi ro kinh doanh.

Trong quản lý sự cố, mỗi thông điệp nội bộ cần trả lời ba câu hỏi: **ai cần biết để hiểu tình hình; ai có thẩm quyền quyết định; ai phải thực hiện hành động cụ thể?** Ba nhóm có thể giao nhau, nhưng không được mặc định là một. Phân biệt đúng ba nhóm giúp Incident Command giảm độ trễ, tránh thông báo tràn lan và giữ trách nhiệm rõ ràng trong suốt vòng đời sự cố.

Bài học thuộc chương **Truyền thông nội bộ** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào việc xác định audience và quyền hạn trước khi soạn thông điệp, để mỗi người nhận biết rõ mình cần hiểu, cần chốt hay cần làm gì.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt người cần biết, người cần quyết định và người cần hành động trong một major incident.
2. Xác định stakeholder từ phạm vi dịch vụ, dependency, tác động kinh doanh và trách nhiệm vận hành.
3. Lập stakeholder map theo vai trò, quyền hạn, mức ảnh hưởng, kênh liên hệ và người thay thế.
4. Xác định decision owner theo từng loại quyết định, không suy quyền từ chức danh hoặc mức độ senior.
5. Viết yêu cầu quyết định có câu hỏi rõ, lựa chọn, tác động, khuyến nghị và deadline.
6. Giao action với một accountable owner, đầu ra, thời hạn, điều kiện dừng và cách xác nhận hoàn thành.
7. Điều chỉnh mức chi tiết, kênh và nhịp cập nhật theo audience.
8. Thiết lập escalation khi người có quyền quyết định không phản hồi hoặc không có mặt.
9. Duy trì một nguồn thông tin chuẩn, tránh nhiều phiên bản status và các cam kết mâu thuẫn.
10. Đo lường độ phủ audience, thời gian quyết định, tỷ lệ ACK và chất lượng bàn giao để cải tiến quy trình.

## 2. Ba nhóm audience và ba mục đích giao tiếp

### 2.1. Người cần biết — Need to know

Đây là người cần thông tin đủ để hiểu tình hình và thực hiện trách nhiệm giám sát, chuẩn bị hoặc phối hợp của họ. Họ không nhất thiết phải quyết định hay trực tiếp thực hiện một task kỹ thuật.

Ví dụ:
- Quản lý vận hành cần biết một dịch vụ đang degraded để điều phối ca trực.
- Bộ phận hỗ trợ khách hàng cần biết nhóm khách hàng nào bị ảnh hưởng và script đã được duyệt.
- Chủ sở hữu một dịch vụ phụ thuộc cần biết có nguy cơ ảnh hưởng dây chuyền.
- Lãnh đạo đơn vị cần biết tác động, xu hướng và khi nào cần can thiệp.

Một người thuộc nhóm này cần biết:
- Sự cố nào, dịch vụ nào và mức độ hiện tại.
- Tác động đã xác minh, phạm vi còn chưa rõ.
- Điều gì đang được thực hiện ở mức phù hợp với vai trò.
- Họ có cần thay đổi hoạt động, chuẩn bị nguồn lực hoặc chuyển tiếp câu hỏi không.
- Lần cập nhật tiếp theo và nơi xem thông tin chuẩn.

Không đưa toàn bộ log, giả thuyết kỹ thuật hay thông tin cá nhân vào thông báo chỉ để chứng minh rằng người nhận đã được cập nhật.

### 2.2. Người cần quyết định — Need to decide

Đây là người có thẩm quyền được giao để chấp thuận, từ chối hoặc lựa chọn giữa các phương án có ảnh hưởng đến dịch vụ, khách hàng, kinh doanh, bảo mật hoặc nguồn lực.

Ví dụ:
- Business Owner quyết định tạm dừng một luồng nghiệp vụ hoặc áp dụng workaround có ảnh hưởng khách hàng.
- Service/Technical Owner chấp thuận rollback hoặc thay đổi cấu hình thuộc phạm vi chịu trách nhiệm.
- Security Incident Lead quyết định biện pháp containment theo quy trình bảo mật.
- Người có thẩm quyền kinh doanh chấp thuận mức rủi ro hoặc kích hoạt continuity plan.
- Executive Sponsor phê duyệt huy động nguồn lực đặc biệt hoặc chấp nhận rủi ro vượt ngưỡng ủy quyền.

Một yêu cầu quyết định phải nói rõ:
- Câu hỏi nào cần chốt?
- Ai là decision owner theo policy?
- Các lựa chọn thực tế và hệ quả?
- Dữ kiện đã xác minh, giả thuyết và unknowns?
- Khuyến nghị của nhóm chuyên môn?
- Deadline và lý do deadline?
- Nếu chưa có quyết định thì phương án an toàn tạm thời là gì?
- Quyết định sẽ được ghi ở đâu và ai thông báo cho các nhóm bị ảnh hưởng?

Không gửi một câu “FYI” rồi kỳ vọng người nhận tự hiểu rằng cần phê duyệt. Cũng không hỏi toàn bộ kênh “mọi người thấy sao?” khi chỉ một vai trò có quyền chốt.

### 2.3. Người cần hành động — Need to act

Đây là người hoặc nhóm được giao thực hiện một việc cụ thể nhằm giảm tác động, điều tra, khôi phục hoặc hỗ trợ người bị ảnh hưởng.

Ví dụ:
- Database on-call kiểm tra replication lag và báo evidence.
- Network engineer xác minh route hoặc packet loss.
- Service owner thực hiện rollback theo change procedure.
- Support lead áp dụng script đã được duyệt và tổng hợp số case.
- Scribe cập nhật timeline và decision register.
- Vendor Liaison mở case theo hợp đồng và theo dõi phản hồi.

Một action request phải có:
- Một owner chịu trách nhiệm cập nhật.
- Đầu ra có thể kiểm chứng.
- Deadline hoặc thời điểm cập nhật tiếp theo.
- Dependency và quyền truy cập cần thiết.
- Điều kiện dừng/escalation.
- Nơi ghi kết quả và cách báo hoàn tất.

“Team Platform kiểm tra” là một yêu cầu yếu nếu không có người nhận cụ thể. Có thể nhiều người cùng thực hiện, nhưng phải có một owner chịu trách nhiệm điều phối và báo kết quả.

### 2.4. Một người có thể thuộc nhiều nhóm

Ba nhóm là ba mục đích giao tiếp, không phải ba danh sách nhân sự loại trừ nhau.

| Vai trò | Cần biết | Cần quyết định | Cần hành động |
| --- | --- | --- | --- |
| Incident Commander | Trạng thái, impact, blockers | Ưu tiên điều phối, severity/escalation theo authority | Kích hoạt command, phân công liaison, giữ cadence |
| Technical Lead | Impact và các workstream liên quan | Quyết định kỹ thuật trong phạm vi được ủy quyền | Điều phối điều tra và mitigation |
| Business Owner | Ảnh hưởng quy trình và khách hàng | Chấp thuận workaround/chính sách nghiệp vụ | Huy động đơn vị nghiệp vụ, xác nhận tiêu chí kinh doanh |
| Security Lead | Dấu hiệu và phạm vi security | Containment/security response theo policy | Điều tra, bảo vệ evidence, phối hợp khắc phục |
| Communications Lead | Facts, audience, approved decisions | Phê duyệt nội dung theo authority được giao | Soạn, phát và theo dõi thông điệp |
| Support Lead | Impact và hướng dẫn đã duyệt | Có thể quyết định phân bổ nhân lực trong phạm vi | Điều phối agent, ghi nhận case |
| Executive Sponsor | Business impact và xu hướng | Nguồn lực, risk acceptance hoặc continuity theo delegation | Gỡ blocker cấp tổ chức |
| Scribe | Mọi quyết định/action cần ghi | Không mặc nhiên có quyền chốt | Duy trì timeline, decision và action register |

Bảng là ví dụ. Authority thật phải dựa vào incident policy, delegation, service ownership và quy trình bảo mật/kinh doanh của tổ chức.

### 2.5. Phân biệt thông báo, yêu cầu quyết định và yêu cầu hành động

| Loại thông điệp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Thông báo (inform) | Người nhận cần biết điều gì? | “Checkout đang degraded ở region A; next update lúc 09:45 UTC.” |
| Yêu cầu quyết định (decide) | Ai phải chọn phương án nào trước thời điểm nào? | “Business Owner xác nhận có tạm dừng retry giao dịch pending trước 09:35 UTC.” |
| Yêu cầu hành động (act) | Ai làm việc gì, đầu ra và deadline? | “Payments Lead kiểm tra trạng thái reconciliation của cohort X và báo evidence trước 09:30 UTC.” |
| Tham vấn (consult) | Cần chuyên môn nào trước khi quyết định? | “Security đánh giá liệu log này có chứa dữ liệu nhạy cảm trước khi chia sẻ cho provider.” |
| Xác nhận (acknowledge) | Người nhận đã tiếp nhận và hiểu trách nhiệm chưa? | “Reply ACK + owner + ETA; nếu không thể nhận task, báo ngay để reassign.” |

Đừng dùng ACK thay cho approval. “Đã đọc” không có nghĩa là “đồng ý”. “Đã nhận task” không có nghĩa là “đã hoàn thành”.

## 3. Xác định stakeholder từ impact và dependency

### 3.1. Bắt đầu từ dịch vụ và luồng nghiệp vụ

Đừng bắt đầu bằng cách gửi thông báo cho toàn bộ mailing list của phòng ban. Bắt đầu từ những câu hỏi:
1. Dịch vụ hoặc capability nào đang bị ảnh hưởng?
2. Người dùng, khách hàng, nhân viên hay hệ thống nào phụ thuộc vào dịch vụ?
3. Quy trình kinh doanh nào bị gián đoạn hoặc có nguy cơ?
4. Dịch vụ downstream/upstream nào có thể bị ảnh hưởng?
5. Ai sở hữu các quyết định vận hành, nghiệp vụ, security và truyền thông?
6. Ai đang trực và ai là người thay thế nếu primary không phản hồi?

Sử dụng các nguồn được tổ chức quản lý như service catalog, ownership registry, on-call schedule, dependency map, business continuity contact và escalation policy. Sơ đồ tổ chức có thể giúp tìm đầu mối, nhưng không đủ để xác định ai có quyền quyết định trong incident.

### 3.2. Xét nhiều chiều tác động

| Chiều tác động | Câu hỏi | Nhóm thường cần tham gia |
| --- | --- | --- |
| Khách hàng/người dùng | Ai không đăng nhập, mua hàng, truy cập hoặc hoàn thành tác vụ? | Business Owner, Support, Product |
| Tài chính/giao dịch | Có giao dịch pending, duplicate, thất thoát hoặc reconciliation risk? | Payments/Finance Owner, Business Owner |
| Vận hành nội bộ | Nhân viên hoặc quy trình nội bộ nào bị chặn? | Operations Manager, Workplace/IT |
| An toàn/bảo mật | Có dấu hiệu truy cập trái phép, mất dữ liệu hoặc integrity risk? | Security, Privacy, Legal theo policy |
| Phụ thuộc kỹ thuật | Database, identity, network, queue, provider nào liên quan? | Service Owner, Technical Leads |
| Hợp đồng/đối tác | SLA, support tier hoặc nghĩa vụ phối hợp nào bị kích hoạt? | Vendor/Partner Liaison, Procurement/Legal khi cần |
| Quy định/tuân thủ | Có nghĩa vụ báo cáo hoặc lưu bằng chứng? | Compliance, Privacy, Legal theo quy trình |
| Nguồn lực | Có cần mở rộng ca trực, chuyên gia hoặc continuity? | Incident Commander, Executive Sponsor |

Không phải mọi incident đều cần mọi vai trò. Kích hoạt theo bằng chứng, phạm vi, severity và policy; ghi rõ vai trò nào chưa cần và trigger nào sẽ bổ sung họ.

### 3.3. Mức độ ảnh hưởng quyết định độ rộng audience

Severity cao thường cần mở rộng nhóm cần biết và tăng nhịp cập nhật. Tuy nhiên, severity không tự động cấp quyền quyết định cho mọi người được thêm vào bridge.

| Tình trạng | Need to know | Need to decide | Need to act |
| --- | --- | --- | --- |
| Một component nội bộ degraded, workaround sẵn có | On-call, service owner, nhóm phụ thuộc trực tiếp | Domain owner nếu thay đổi/risk vượt ngưỡng | Nhóm kỹ thuật được giao |
| Nhiều người dùng không truy cập được | Command team, Business Owner, Support lead, service owners liên quan | Business/Technical owners cho workaround và mitigation | Incident workstreams, Support |
| Major incident ảnh hưởng nhiều dịch vụ/vùng | Executive liaison, Security/Legal nếu có trigger, các đơn vị phụ thuộc trọng yếu | Người có delegation về continuity, risk, customer/business policy | Các workstream, business operations, communications |
| Suspected security/privacy incident | Security và các vai trò bắt buộc theo policy; hạn chế audience chi tiết | Security/Privacy/Legal owners theo thẩm quyền | Incident responders được Security cho phép |

Đây là định hướng, không phải severity policy thay thế. Dùng định nghĩa severity và escalation của tổ chức.

### 3.4. Không suy diễn audience từ tên nhóm

Một group có tên “All Engineering” có thể chứa hàng trăm người nhưng thiếu đúng service owner. Một mailing list “Leadership” có thể gồm nhiều lãnh đạo không có delegation cho quyết định đang cần. Một người trong Support có thể là người cần hành động, còn Support Director chỉ cần biết xu hướng và nguồn lực.

Luôn kiểm tra role và authority cụ thể. Khi chưa biết người đúng, gửi yêu cầu tìm owner qua đầu mối được quản lý và giao một người chịu trách nhiệm xác nhận.

## 4. Stakeholder map: biến danh sách người thành bản đồ trách nhiệm

### 4.1. Trường thông tin tối thiểu

Một stakeholder map có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| Stakeholder ID | Mã role/group ổn định trong incident |
| Role/team | Vai trò thực tế, không chỉ chức danh |
| Service/business scope | Dịch vụ hoặc quy trình họ sở hữu |
| Audience purpose | Know / Decide / Act / Consult |
| Decision authority | Loại quyết định được phép chốt và giới hạn |
| Action responsibility | Task/workstream có thể nhận |
| Impact relevance | Vì sao họ cần tham gia |
| Primary contact | Contact/on-call đã được xác minh |
| Backup/delegate | Người thay thế và điều kiện kích hoạt |
| Preferred approved channel | Kênh được phép sử dụng |
| Classification/access | Mức dữ liệu được phép nhận |
| ACK/status | Chưa gửi, sent, delivered, acknowledged, accepted, unavailable |
| Last verified | Thời điểm kiểm tra contact/authority |
| Owner of mapping | Người cập nhật bản đồ trong incident |

Không đưa số điện thoại cá nhân, dữ liệu nhạy cảm hoặc thông tin xác thực vào tài liệu mở. Tham chiếu đến contact registry được bảo vệ.

### 4.2. Ví dụ stakeholder map

| Role | Purpose | Cần nhận thông tin | Có thể quyết định | Có thể hành động |
| --- | --- | --- | --- | --- |
| IC | Know + Decide + Act | Impact, severity, blockers, status | Ưu tiên và điều phối theo policy | Kích hoạt command, phân công |
| Payments Owner | Know + Decide + Act | Pending/failed transactions, reconciliation risk | Retry/hold policy trong delegation | Điều phối reconciliation |
| Database Lead | Know + Decide + Act | DB health, replication, write path | Mitigation DB trong phạm vi | Kiểm tra và thực hiện action |
| Support Lead | Know + Act | Cohort ảnh hưởng, script, case volume | Phân bổ agent theo quyền | Điều phối support và báo số liệu |
| Security Lead | Know + Decide + Act khi có trigger | Dấu hiệu compromise, evidence | Containment theo policy | Bảo toàn evidence, điều tra |
| Executive Sponsor | Know + Decide khi escalation | Business impact, options, risk | Nguồn lực/risk/continuity theo delegation | Gỡ blocker tổ chức |
| Communications Lead | Know + Act | Facts, audience, approved decision | Duyệt nội dung theo authority | Phát thông báo và theo dõi ACK |

### 4.3. Quy trình lập map trong 5 bước

1. **Xác định capability bị ảnh hưởng:** service, region, tenant, operation và business process.
2. **Liệt kê owner theo dependency:** service owner, technical owner, business owner, security owner, vendor liaison.
3. **Gắn mục đích audience:** mỗi role cần biết, quyết định, hành động hay tham vấn điều gì.
4. **Xác minh người và backup:** on-call schedule, delegate, contact path, timezone và quyền truy cập.
5. **Review theo thay đổi impact:** thêm/bớt audience khi scope thay đổi; ghi lý do và thời điểm.

Stakeholder map là tài liệu sống trong incident. Không nên giữ nguyên danh sách ban đầu nếu phạm vi tác động mở rộng hoặc thu hẹp.

## 5. Xác định ai có quyền quyết định

### 5.1. Quyền quyết định gắn với loại quyết định

Không tồn tại một “người quyết định tất cả” trong mọi incident. IC điều phối và duy trì command; domain owner chịu trách nhiệm quyết định chuyên môn trong phạm vi; Business Owner chốt chính sách nghiệp vụ; Security owner quản lý các quyết định security theo policy; executive có thể chấp thuận nguồn lực hoặc rủi ro vượt ngưỡng delegation.

| Loại quyết định | Decision owner thường gặp | Người cần tham vấn | Ví dụ |
| --- | --- | --- | --- |
| Severity, command cadence, escalation | IC theo incident policy | Technical/Business Liaisons | Nâng severity, mở thêm workstream |
| Rollback/mitigation kỹ thuật | Service/Technical Owner theo change authority | IC, SRE, Security nếu liên quan | Rollback release, disable feature |
| Thay đổi nghiệp vụ/workaround | Business Owner | Product, Support, Finance, Legal khi cần | Tạm dừng retry, xử lý đơn pending |
| Security containment | Security Incident Lead theo policy | Service Owner, IC, Privacy/Legal | Cô lập credential/endpoint |
| Privacy/legal notification assessment | Privacy/Legal/Compliance authority | Security, Business Owner | Đánh giá nghĩa vụ thông báo |
| Huy động nguồn lực/continuity | Executive hoặc continuity authority | IC, Business Owner | Gọi thêm chuyên gia, kích hoạt BCP |
| Nội dung thông báo | Communications approver được chỉ định | Domain owners, Legal/Security nếu cần | Phát staff update |

Các vai trò và ranh giới phải khớp policy nội bộ. Khi quyền hạn chưa rõ, dừng trước hành động có tác động cao, escalation tới authority đã định và chọn biện pháp tạm thời an toàn trong phạm vi được phép.

### 5.2. Phân biệt IC, approver, executor và verifier

- **IC:** giữ bức tranh tổng thể, xác định ưu tiên, điều phối và theo dõi quyết định.
- **Approver/Decision Owner:** chấp thuận lựa chọn trong phạm vi authority.
- **Executor/Action Owner:** thực hiện hành động và báo kết quả.
- **Verifier:** kiểm tra bằng chứng cho thấy kết quả đạt tiêu chí.
- **Scribe:** ghi lại nội dung, thời điểm, authority và evidence reference.

Một người có thể giữ nhiều vai trò trong sự cố nhỏ, nhưng phải nói rõ vai trò họ đang thực hiện. Người thực hiện thay đổi không nên tự coi hành động của mình đã được phê duyệt chỉ vì họ là chuyên gia kỹ thuật. Nếu policy yêu cầu kiểm tra độc lập, phải có verifier riêng.

### 5.3. Không có phản hồi không có nghĩa là được chấp thuận

Im lặng, đã xem tin, emoji hoặc ACK không phải approval trừ khi policy quy định rõ. Khi người có quyền không phản hồi:
1. Nhắc lại decision request với deadline và impact của việc chậm.
2. Liên hệ delegate/backup đã xác định.
3. Escalate tới authority tiếp theo.
4. Duy trì biện pháp tạm thời an toàn đã được cho phép.
5. Ghi rõ quyết định chưa được đưa ra và rủi ro còn lại.

Không tự biến “không có câu trả lời” thành quyền tự chấp thuận thay đổi.

### 5.4. Decision brief mẫu

~~~text
[DECISION REQUEST]
Incident ID / severity:
Decision ID:
Decision required by (role):
Question to decide:
Why now / deadline UTC:
Verified facts:
Unknowns / confidence:
Options:
A. [Option, expected benefit, risk]
B. [Option, expected benefit, risk]
Recommendation and rationale:
Customer/business/technical impact:
Rollback/stop condition:
Authority / consulted roles:
If no decision by deadline:
Decision and conditions:
Recorded by / timestamp UTC:
Who must be informed:
~~~

Brief nên ngắn đủ để người có quyền đọc và chốt trong thời gian phù hợp. Tài liệu phân tích chi tiết có thể đính kèm qua kho được phép, nhưng phần câu hỏi và hệ quả phải xuất hiện ngay trong thông điệp.

## 6. Giao hành động và xác nhận ownership

### 6.1. Một action, một accountable owner

Action tốt không phải một câu “điều tra nguyên nhân”. Nó xác định:
- Động từ và đối tượng cụ thể.
- Phạm vi, cohort, region hoặc component.
- Bằng chứng/đầu ra mong đợi.
- Owner chịu trách nhiệm.
- Deadline hoặc checkpoint UTC.
- Dependency, access và người cần hỗ trợ.
- Stop condition và escalation trigger.
- Cách xác nhận hoàn tất.

Ví dụ yếu:
> Platform team xem lại queue.

Ví dụ rõ:
> Queue On-call (owner: Linh/role Payments Queue On-call) kiểm tra oldest-message age và consumer lag của queue checkout-prod trong 5 phút gần nhất; gửi hai metric, timestamp UTC và nhận định backlog có tiếp tục tăng hay không trước 09:32 UTC. Nếu backlog vượt ngưỡng vận hành, báo IC ngay và không purge/replay message khi chưa có approval của Payments Owner.

Ví dụ dùng role thay tên cá nhân trong tài liệu học. Trong incident thật, dùng danh tính từ on-call registry và kênh được duyệt.

### 6.2. Action lifecycle

~~~mermaid
flowchart TD
    A["IC / Lead tạo action"] --> B["Chỉ định một owner"]
    B --> C["Owner ACK và xác nhận scope"]
    C --> D{"Có thể nhận task?"}
    D -- "Không" --> E["Báo blocker, reassign/escalate"]
    E --> B
    D -- "Có" --> F["Thực hiện và cập nhật evidence"]
    F --> G{"Đạt acceptance criteria?"}
    G -- "Chưa" --> H["Báo kết quả/risks, đề xuất next action"]
    H --> F
    G -- "Đạt" --> I["Verifier/Lead xác nhận"]
    I --> J["Scribe đóng action và liên kết evidence"]
~~~

ACK cần thể hiện owner đã nhận trách nhiệm và hiểu scope. Nếu owner không đủ quyền hoặc năng lực, phải nói rõ để reassign; không để action nằm ở trạng thái “assigned” nhưng không ai thực sự nhận.

### 6.3. Action request mẫu

~~~text
[ACTION REQUEST]
Incident ID:
Action ID:
Owner (one accountable role/person):
Task and scope:
Expected output / acceptance criteria:
Due UTC / next checkpoint:
Dependencies / support:
Risk and stop condition:
Where to report:
ACK requested by:
Status: PENDING / ACCEPTED / IN_PROGRESS / BLOCKED / DONE / VERIFIED
~~~

### 6.4. Trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa |
| --- | --- |
| SENT | Thông điệp đã được gửi từ hệ thống |
| DELIVERED | Hệ thống báo đã chuyển tới thiết bị/tài khoản |
| ACKNOWLEDGED | Người nhận xác nhận đã đọc/nhận |
| ACCEPTED | Owner nhận trách nhiệm thực hiện task |
| IN_PROGRESS | Công việc đang diễn ra |
| BLOCKED | Có blocker được nêu rõ và cần xử lý |
| DONE | Owner báo đã hoàn thành |
| VERIFIED | Evidence/acceptance criteria đã được người có trách nhiệm xác nhận |

Delivered không chứng minh người đã đọc. Acknowledged không chứng minh task được nhận. Done không chứng minh service đã phục hồi. Dùng trạng thái phù hợp để IC biết cần follow-up gì.

## 7. Ma trận audience theo vai trò và loại thông điệp

### 7.1. Ví dụ ma trận truyền thông nội bộ

| Audience | Mục tiêu | Nội dung cần nhận | Thông điệp/nhịp phù hợp | Phản hồi cần có |
| --- | --- | --- | --- | --- |
| Core Incident Command | Điều phối chung | Impact, facts, unknowns, decisions, actions, risks | Bridge/workspace liên tục theo cadence incident | ACK, decision, action status |
| Technical workstreams | Điều tra/mitigation | Component, evidence, hypothesis, task, stop condition | Workstream channel và checkpoint | Evidence, blockers, next ETA |
| Business Owner/Operations | Giữ hoạt động nghiệp vụ | Cohort, transaction state, workaround, customer impact | Decision brief khi cần chốt; status theo mốc | Approval/decline, business impact |
| Customer Support | Hướng dẫn người dùng | Affected cohort, approved script, escalation path | Bản hướng dẫn có version; update khi thay đổi | ACK, case trend, confusing cases |
| Security/Privacy/Legal | Quản lý rủi ro chuyên biệt | Facts liên quan, evidence reference, scope, uncertainty | Restricted channel theo policy | Assessment, containment/notification decision |
| Executive Sponsor | Quyết định cấp tổ chức | Business impact, options, risk, resource need, trend | Brief ngắn tại trigger và checkpoint | Decision/resource commitment |
| Managers của nhóm liên quan | Điều phối nhân sự | Vai trò cần trực, workload, expected duration nếu có căn cứ | Role-based update, tránh broadcast chi tiết | Staffing/backup ACK |
| Scribe/Incident Coordinator | Bảo đảm records | Tất cả decision/action và timestamp | Source of truth | Record completeness, handoff |

### 7.2. Điều chỉnh thông điệp theo audience

Cùng một sự kiện có thể cần nhiều cách diễn đạt:
- Kỹ sư cần component, metric, query/evidence reference và action.
- Business Owner cần transaction/customer impact, lựa chọn và risk.
- Executive cần xu hướng, mức ảnh hưởng, quyết định và nguồn lực cần thiết.
- Support cần ai bị ảnh hưởng, điều gì được phép nói và khi nào escalates.
- Security cần evidence, phạm vi truy cập, integrity và chain of custody theo policy.

Không làm thay đổi sự thật giữa các phiên bản. Chỉ thay đổi độ sâu, ngôn ngữ và câu hỏi dành cho từng audience.

### 7.3. Need-to-know không có nghĩa là giấu thông tin cần thiết

Nguyên tắc need-to-know giúp giới hạn dữ liệu theo vai trò và mục đích, đặc biệt với PII, credentials, security findings hoặc thông tin pháp lý. Nó không được dùng để loại một owner có trách nhiệm ra khỏi quyết định hoặc ngăn responder nhận evidence cần thiết.

Nếu chưa chắc người nhận có quyền xem dữ liệu:
- Gửi thông báo tối thiểu với Incident ID và mô tả không nhạy cảm.
- Tham chiếu evidence trong kho hạn chế quyền.
- Xin xác nhận từ Data/Security Owner theo policy.
- Ghi lại ai được cấp quyền, mục đích và thời điểm.

## 8. Nhịp cập nhật và điều kiện mở rộng audience

### 8.1. Thiết lập cadence theo tốc độ incident

Không có một chu kỳ cập nhật duy nhất cho mọi sự cố. Cadence phụ thuộc severity, tốc độ thay đổi impact, nhu cầu quyết định và policy nội bộ.

Cần xác định:
- Core command checkpoint.
- Workstream update cadence.
- Business/executive update cadence.
- Support/staff update trigger.
- Sự kiện khiến phải cập nhật ngay, không chờ checkpoint.
- Người chịu trách nhiệm gửi và ghi nhận ACK.

Trigger cập nhật ngay có thể gồm:
- Severity tăng/giảm.
- Impact mở rộng sang region, tenant hoặc business process khác.
- Phát hiện dữ kiện làm thay đổi giả thuyết chính.
- Mitigation bắt đầu, thất bại hoặc gây side effect.
- Cần quyết định trước một deadline.
- Có thay đổi về customer guidance hoặc workaround.
- Phát hiện security/privacy concern.
- Khôi phục được xác nhận hoặc xuất hiện regression.

### 8.2. Khi nào thêm hoặc bỏ audience?

Thêm audience khi:
- Một dependency mới bị ảnh hưởng.
- Scope vượt qua boundary dịch vụ hoặc đơn vị.
- Cần authority mới để quyết định.
- Có trigger security, privacy, compliance hoặc continuity.
- Một nhóm phải thay đổi hoạt động hoặc hướng dẫn người dùng.

Bỏ khỏi cadence chi tiết khi:
- Vai trò không còn cần hành động hoặc quyết định.
- Scope đã thu hẹp và họ chỉ cần final/periodic status.
- Workstream đã bàn giao và owner mới ACK.
- Dữ liệu chi tiết không còn cần chia sẻ.

Không xóa người khỏi records hoặc che giấu lịch sử. Điều chỉnh subscription/attendance và ghi lý do.

### 8.3. Không để người nhận tự đoán deadline

Nếu yêu cầu phản hồi trước 09:35 UTC, ghi rõ timezone. Nếu deadline phụ thuộc sự kiện, nêu trigger. Nếu chỉ cần biết, nói “FYI, không yêu cầu hành động”. Nếu cần quyết định, dùng từ “DECISION REQUIRED”. Nếu cần action, ghi owner và acceptance criteria.

## 9. Cấu trúc thông điệp nội bộ có thể hành động

### 9.1. Status update tối thiểu

Một status update hữu ích có:
1. Incident ID, severity, timestamp UTC.
2. Dịch vụ và phạm vi ảnh hưởng đã xác minh.
3. Facts, unknowns và confidence.
4. Mitigation/action đang diễn ra.
5. Decision cần chốt hoặc action cần nhận.
6. Owner và deadline/checkpoint.
7. Next update time và source of truth.

Không đưa ETA phục hồi nếu chưa có evidence đủ tin cậy. Có thể nói rõ “chưa có ETA đáng tin cậy” và cho biết mốc cập nhật tiếp theo.

### 9.2. Mẫu thông báo cho người cần biết

~~~text
[INTERNAL INCIDENT UPDATE — FYI]
Incident ID / severity:
Updated at UTC:
Affected service / scope:
Verified impact:
What is known / unknown:
Current mitigation:
What this audience should do (or "No action required"):
Escalation/contact role:
Next update:
Source of truth:
~~~

### 9.3. Mẫu yêu cầu quyết định

~~~text
[DECISION REQUIRED]
Incident ID:
Decision owner:
Decision question:
Deadline UTC and consequence of delay:
Verified facts:
Options and trade-offs:
Recommended option:
Risk/rollback/stop condition:
Consulted roles:
If no response:
Decision record location:
~~~

### 9.4. Mẫu yêu cầu hành động

~~~text
[ACTION REQUIRED]
Incident ID:
Action ID:
Owner:
Task/scope:
Expected result/evidence:
Due UTC:
Dependencies:
Stop/escalation condition:
ACK required:
Update location:
~~~

### 9.5. Mẫu cập nhật cho lãnh đạo

~~~text
[EXECUTIVE BRIEF]
Incident ID / severity / as-of UTC:
Business/customer impact:
Trend since last update:
What is confirmed / what remains unknown:
Mitigation and recovery path:
Decision or resource request:
Decision deadline:
Risk if delayed:
Next update:
Incident Commander / liaison:
~~~

### 9.6. Mẫu bàn giao audience và trách nhiệm

~~~text
[COMMUNICATION HANDOFF]
Incident ID:
Outgoing role / incoming role:
Handoff time UTC:
Audience currently informed:
Open decision requests (owner / deadline):
Open actions (owner / status / due):
Approved guidance and version:
Unconfirmed claims to avoid repeating:
Next update commitments:
Incoming owner ACK:
Scribe record reference:
~~~

## 10. RACI và decision/action register

### 10.1. RACI minh họa

RACI dùng để làm rõ trách nhiệm cho một hoạt động. Nó không thay thế delegation hoặc incident policy. Mỗi hoạt động nên có một accountable role rõ ràng; có thể có nhiều người Responsible, Consulted hoặc Informed tùy cấu trúc.

| Hoạt động | IC | Technical Lead | Business Owner | Security Lead | Comms Lead | Scribe |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định severity/command cadence | A/R | C | C | C khi có trigger | I | R ghi nhận |
| Điều tra kỹ thuật | I | A | I | C | I | I |
| Mitigation kỹ thuật | C | A/R theo authority | C nếu ảnh hưởng nghiệp vụ | C/A nếu security scope | I | R ghi nhận |
| Chọn workaround nghiệp vụ | C | C | A/R | C khi liên quan | C | R ghi nhận |
| Security containment | C | C | I/C | A/R theo policy | I/C | R ghi nhận |
| Executive escalation | A/R điều phối | C | C | C | I | R ghi nhận |
| Soạn staff update | C | C xác minh facts | C xác minh business impact | C khi liên quan | A/R | I |
| Giao/đóng action | A về điều phối | R theo workstream | R theo business task | R theo security task | R theo comms task | R ghi nhận |

RACI không có nghĩa IC có thể phê duyệt mọi thay đổi kỹ thuật, hoặc Communications Lead có thể tự công bố mọi nội dung. Kiểm tra policy cho từng quyết định có rủi ro cao.

### 10.2. Decision register mẫu

| Decision ID | Câu hỏi | Owner/authority | Deadline UTC | Trạng thái | Kết quả/điều kiện |
| --- | --- | --- | --- | --- | --- |
| D-01 | Có tạm dừng retry cohort pending? | Payments Business Owner | 09:35 | PENDING | Chờ reconciliation evidence |
| D-02 | Có rollback release mới? | Service Owner | 09:40 | APPROVED | Rollback theo change procedure |
| D-03 | Có kích hoạt Security Incident? | Security Lead | 09:30 | UNDER_ASSESSMENT | Chờ kiểm tra access evidence |

Đây là ví dụ minh họa. Mọi record thực tế cần Incident ID, timestamp, người chốt, scope, rationale và người được thông báo.

### 10.3. Action register mẫu

| Action ID | Task | Owner | Due UTC | ACK | Status/evidence |
| --- | --- | --- | --- | --- | --- |
| A-01 | Đo queue backlog và consumer lag | Payments Queue On-call | 09:32 | Yes | IN_PROGRESS |
| A-02 | Đối chiếu trạng thái giao dịch pending | Payments Operations | 09:35 | Yes | PENDING |
| A-03 | Xác minh rollback readiness | Service Owner | 09:38 | Yes | IN_PROGRESS |
| A-04 | Chuẩn bị Support script theo decision | Support Lead | 09:42 | No | WAITING_ACK |

Action register phải có owner chịu trách nhiệm và evidence. Không dùng bảng này để thay thế ticketing lâu dài nếu tổ chức yêu cầu hệ thống quản lý công việc chính thức.

## 11. Escalation khi thiếu owner, thiếu ACK hoặc chậm quyết định

### 11.1. Ba loại blocker

- **Không tìm được đúng owner:** service/dependency ownership chưa rõ hoặc contact registry cũ.
- **Owner không ACK/không nhận task:** không liên lạc được, thiếu quyền, quá tải hoặc không thuộc phạm vi.
- **Decision bị chậm:** authority đã nhận yêu cầu nhưng chưa chốt, hoặc chưa xác định được người có quyền.

Mỗi blocker cần một người điều phối follow-up và deadline. Không để câu “đang chờ phản hồi” tồn tại mà không có escalation path.

### 11.2. Escalation path

1. Gửi tới primary role/contact qua kênh đã đăng ký.
2. Nếu không ACK trong ngưỡng theo severity, gọi backup/delegate.
3. Nếu backup không khả dụng hoặc authority không rõ, escalate theo service/incident policy tới manager hoặc duty authority.
4. IC đánh giá impact của việc chậm, ghi risk và biện pháp tạm thời trong phạm vi được phép.
5. Khi decision owner xuất hiện, trình bày lại câu hỏi, facts, deadline và trạng thái hiện tại; không giả định họ đã đọc lịch sử.
6. Scribe ghi thời điểm escalation, người nhận và kết quả.

### 11.3. Khi không có người quyết định

- Không tự nâng quyền cho người đang có mặt.
- Xác định delegation hoặc emergency authority đã được phê duyệt.
- Chọn biện pháp tạm thời có thể đảo ngược trong phạm vi quyền hiện có.
- Nếu không có phương án an toàn được ủy quyền, escalate và nêu rõ rủi ro của việc chờ.
- Ghi decision gap như một vấn đề governance cần cải tiến sau incident.

### 11.4. Escalation message mẫu

~~~text
[ESCALATION — OWNER / DECISION UNAVAILABLE]
Incident ID / severity:
Missing role or decision:
Original request time UTC:
Impact of delay:
Primary contact result:
Backup/delegate contacted:
Decision/action deadline:
Safe interim measure (if authorized):
Authority needed:
Requested response:
Escalated by / timestamp:
~~~

## 12. Quản lý tính nhất quán, bảo mật và lượng thông tin

### 12.1. Một source of truth

Status có thể được phát qua nhiều kênh, nhưng nội dung chuẩn cần có một nơi được chỉ định:
- Incident record hoặc workspace chính.
- Decision register.
- Action register.
- Timeline.
- Approved stakeholder update.

Nếu kênh chat chỉ dùng để thông báo, hãy liên kết tới record có quyền truy cập phù hợp. Không để một bản brief trong email, một bản trong chat và một bản trong spreadsheet có severity hoặc ETA khác nhau.

### 12.2. Facts, hypotheses và unknowns

Dùng nhãn rõ:
- **CONFIRMED:** được kiểm chứng từ evidence.
- **HYPOTHESIS:** giải thích có thể đúng, đang kiểm tra.
- **UNKNOWN:** chưa đủ dữ liệu.
- **DECIDED:** đã có authority chốt.
- **ACTION IN PROGRESS:** đang thực hiện.
- **VERIFIED RECOVERY:** đã đạt recovery criteria và được xác nhận.

Không chuyển một giả thuyết trong kênh kỹ thuật thành thông tin chắc chắn khi gửi executive hoặc Support.

### 12.3. Phân loại và tối thiểu hóa dữ liệu

- Chia sẻ đúng mức dữ liệu mà audience cần để thực hiện trách nhiệm.
- Không gửi password, MFA code, token hoặc secret trong incident message.
- Không đưa PII, payment details hoặc dữ liệu khách hàng vào broadcast.
- Với Security/Privacy/Legal, dùng restricted channel và evidence reference theo policy.
- Kiểm tra người nhận, group membership, guest access và retention trước khi gửi file.
- Ghi lại việc cấp quyền ngoại lệ nếu policy cho phép.

### 12.4. Tránh notification fatigue

- Dùng một update có cấu trúc thay vì nhiều tin ngắn không có nội dung mới.
- Chỉ tag đúng role cần phản hồi.
- Phân biệt FYI với DECISION REQUIRED và ACTION REQUIRED.
- Không nhắc toàn bộ người nhận ở mỗi dòng trao đổi kỹ thuật.
- Dùng digest hoặc checkpoint cho audience không trực tiếp xử lý.
- Phát update ngay khi impact/decision thay đổi trọng yếu; không gửi lặp chỉ để tạo cảm giác đang làm việc.

## 13. Tình huống xuyên suốt: thanh toán pending và nguy cơ retry trùng

Tình huống này hoàn toàn giả định. Tên role, thời gian và số liệu chỉ dùng để học cách phân nhóm audience.

### 13.1. Bối cảnh

09:17 UTC, monitoring phát hiện tỷ lệ timeout của Payment Confirmation tăng. Một số giao dịch đã được gửi tới provider nhưng response nội bộ chưa được ghi nhận. Có nguy cơ người dùng thử lại và tạo giao dịch trùng, nhưng chưa có bằng chứng rằng mọi giao dịch pending đều bị charge.

IC mở major incident. Các nhóm cần phối hợp gồm Payments Engineering, Database, Business Operations, Customer Support, Security và lãnh đạo đơn vị.

### 13.2. Stakeholder map ban đầu

| Role | Audience | Thông tin/yêu cầu |
| --- | --- | --- |
| IC | Know + Decide + Act | Tổng hợp impact, phân workstream, escalation |
| Payments Technical Lead | Know + Decide + Act | Xác minh timeout, queue, provider response |
| Payments Business Owner | Know + Decide | Quyết định tạm dừng retry và xử lý pending |
| Database On-call | Act | Kiểm tra transaction state và replication |
| Support Lead | Know + Act | Chuẩn bị script, theo dõi case; chưa tự hướng dẫn retry |
| Security Lead | Know + Consult/Decide nếu có trigger | Đánh giá dấu hiệu integrity/access bất thường |
| Executive Sponsor | Know; Decide khi vượt authority | Nhận impact/risk, quyết định nguồn lực nếu cần |
| Communications Lead | Know + Act | Soạn nội dung theo quyết định đã duyệt |
| Scribe | Know + Act | Ghi timeline, decision và action |

### 13.3. Ba thông điệp khác nhau từ cùng một bộ facts

**Cho người cần biết — Support Lead**

~~~text
[INTERNAL FYI]
INC-EXAMPLE-017 | Major
09:25 UTC
Payment Confirmation đang timeout; một nhóm giao dịch có trạng thái pending chưa được reconciliation.
Chưa xác nhận có giao dịch bị charge trùng.
Tạm thời không hướng dẫn khách hàng tự retry giao dịch pending.
Support Lead: ACK hướng dẫn này và báo số case liên quan trước 09:35 UTC.
Next update: 09:35 UTC.
~~~

**Cho người cần quyết định — Payments Business Owner**

~~~text
[DECISION REQUIRED]
INC-EXAMPLE-017 | D-01
Cần chốt trước 09:30 UTC: có tạm dừng retry tự động cho cohort giao dịch pending không?
Facts: provider request có thể đã được nhận; response nội bộ timeout; reconciliation chưa hoàn tất.
Option A: hold retry cho cohort bị ảnh hưởng, giảm nguy cơ duplicate nhưng có thể tăng giao dịch chậm.
Option B: tiếp tục retry theo policy hiện tại, giảm pending time nhưng giữ nguyên duplicate risk.
Recommendation: hold retry có giới hạn cho cohort đã xác định, chờ reconciliation evidence.
Decision owner: Payments Business Owner.
Nếu chưa chốt: IC tiếp tục biện pháp tạm thời đã được policy cho phép và escalate theo authority.
~~~

**Cho người cần hành động — Database On-call**

~~~text
[ACTION REQUIRED]
INC-EXAMPLE-017 | A-02
Owner: Database On-call
Task: kiểm tra trạng thái transaction record và replication lag cho cohort được Payments Lead cung cấp.
Output: số record pending, số record đã commit, timestamp UTC, query/evidence reference.
Due: 09:28 UTC.
Không sửa dữ liệu hoặc replay giao dịch trong task này.
Nếu thấy inconsistency hoặc access anomaly, dừng và báo IC/Security ngay.
ACK nhận task trong bridge.
~~~

Ba thông điệp khác nhau về độ chi tiết và yêu cầu, nhưng phải dùng cùng một bộ facts và cùng trạng thái đã xác minh.

### 13.4. Timeline quyết định và hành động

| UTC | Sự kiện | Audience/owner | Kết quả |
| --- | --- | --- | --- |
| 09:17 | Alert timeout tăng | IC, Payments On-call | Incident được mở |
| 09:20 | Xác định payment confirmation pending | Technical Lead | Tạo workstream |
| 09:23 | Chưa rõ giao dịch đã được provider xử lý hay chưa | Payments Business Owner | Gửi D-01 |
| 09:25 | Support nhận hướng dẫn tạm thời | Support Lead | ACK và theo dõi case |
| 09:28 | Database cung cấp evidence | Database On-call | Cập nhật transaction state |
| 09:30 | Business Owner chốt hold retry có giới hạn | Payments Business Owner | D-01 APPROVED |
| 09:32 | Kỹ thuật triển khai mitigation theo change authority | Payments Technical Lead | A-05 IN_PROGRESS |
| 09:38 | Support nhận script đã duyệt | Communications/Support | Version 2 phát hành |
| 09:45 | Impact giảm, reconciliation tiếp tục | IC, Business Owner | Status update |
| Sau khôi phục | Xác nhận giao dịch và action còn mở | Owners/Verifier | Handoff và postmortem |

### 13.5. Điểm học từ tình huống

- Support cần biết điều gì được phép hướng dẫn; không cần toàn bộ query kỹ thuật.
- Business Owner cần một câu hỏi có lựa chọn và deadline, không chỉ một status dài.
- Database On-call cần task có scope và acceptance criteria; không được giao chung chung “kiểm tra”.
- Security được đưa vào khi evidence hoặc policy tạo trigger, không phải broadcast toàn bộ chi tiết nhạy cảm.
- Executive nhận impact, trend, risk và resource request khi có nhu cầu quyết định cấp tổ chức.
- IC điều phối nhưng không thay domain owner quyết định chính sách thanh toán.
- Scribe ghi ai chốt, ai làm, ai xác minh và ai đã được thông báo.

## 14. Các lỗi phổ biến và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gửi một thông điệp giống nhau cho mọi người | Người nhận thiếu hoặc thừa thông tin | Phân audience theo know/decide/act |
| CC lãnh đạo nhưng không nêu decision owner | Không ai chốt hoặc nhiều người chốt khác nhau | Nêu role có authority và deadline |
| Giao việc cho cả team | Không có accountable owner | Chỉ định một owner, có backup |
| Nhầm ACK với approval | Thay đổi có thể bị coi là đã duyệt sai | Dùng trạng thái và từ ngữ riêng |
| Nhầm delivered với read/accepted | IC tưởng đã có người xử lý | Theo dõi ACK và ownership acceptance |
| Dùng chức danh senior để suy quyền | Quyết định vượt delegation | Kiểm tra authority matrix |
| Gửi toàn bộ technical log cho business | Khó hiểu, có nguy cơ lộ dữ liệu | Tóm tắt impact và evidence reference |
| Không cập nhật Support sau quyết định | Hướng dẫn cũ tiếp tục được dùng | Communications Lead phát version mới và thu ACK |
| Không có backup decision owner | Quyết định bị treo khi primary vắng mặt | Xác định delegate trong runbook |
| Không có deadline | Yêu cầu trôi trong chat | Ghi deadline UTC và escalation trigger |
| Mỗi workstream đưa ETA khác nhau | Mất niềm tin và gây nhầm lẫn | Một source of truth, ETA có owner/evidence |
| Không phân biệt fact và hypothesis | Lan truyền thông tin sai | Gắn nhãn và cập nhật confidence |
| Không mở rộng audience khi impact lan | Nhóm phụ thuộc không chuẩn bị | Trigger-based stakeholder review |
| Giữ quá nhiều người trong bridge | Nhiễu, lộ thông tin | Core command nhỏ; liaison cho audience rộng |
| Bỏ audience quá sớm | Người cần tiếp tục hành động bị bỏ sót | Chỉ giảm cadence sau handoff/ACK |
| Dùng FYI để yêu cầu quyết định | Không ai nhận ra cần phản hồi | Gắn DECISION REQUIRED hoặc ACTION REQUIRED |
| Không ghi người chốt và điều kiện | Không truy nguyên được trách nhiệm | Decision register có authority, scope, rationale |
| Không kiểm tra người nhận và quyền truy cập | Lộ thông tin | Xác minh group, role và classification |

## 15. Runbook: xác định và quản lý audience trong major incident

~~~markdown
# Internal incident audience and ownership runbook

## A. Incident context
- Incident ID / severity:
- Service / business capability:
- Scope (region / tenant / cohort / operation):
- Verified impact:
- Unknowns / confidence:
- IC / Deputy / Scribe:
- Source of truth:

## B. Stakeholder discovery
- Service Owner:
- Technical Leads / on-call:
- Business Owner:
- Security / Privacy / Legal (if triggered):
- Support / Operations:
- Communications:
- Executive / Continuity authority (if triggered):
- Dependencies / vendor liaison:
- Primary and backup contacts verified:

## C. Audience map
| Role | KNOW / DECIDE / ACT / CONSULT | Information or decision/task | Owner/contact | Backup | ACK |
| --- | --- | --- | --- | --- | --- |

## D. Decision requests
| Decision ID | Question | Authority | Deadline UTC | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |

## E. Actions
| Action ID | Task/output | One owner | Due UTC | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- |

## F. Communication cadence
- Core command checkpoint:
- Workstream cadence:
- Business/executive update:
- Support/staff update:
- Immediate update triggers:
- Next update time UTC:
- Communications owner:

## G. Security and information handling
- Audience access checked:
- Data classification:
- Restricted evidence location:
- Approved channels:
- Sensitive data excluded from broadcast:
- Security escalation if required:

## H. Escalation and handoff
- Missing owner / no ACK:
- Backup/delegate contacted:
- Escalation authority:
- Open decisions/actions:
- Incoming owner ACK:
- Next checkpoint:
- Scribe record reference:
~~~

### 15.1. Checklist cho Incident Commander

**Khi kích hoạt**
- [ ] Xác định service, business capability và phạm vi ảnh hưởng.
- [ ] Xác định core command và các owner trực tiếp.
- [ ] Phân biệt audience cần biết, quyết định, hành động và tham vấn.
- [ ] Xác minh primary/backup contact và authority.
- [ ] Chỉ định Scribe, Communications Liaison và workstream leads.
- [ ] Thiết lập source of truth và next checkpoint.

**Trong quá trình xử lý**
- [ ] Mỗi decision request có đúng authority, câu hỏi và deadline.
- [ ] Mỗi action có một owner, đầu ra và acceptance criteria.
- [ ] ACK, accepted, done và verified được phân biệt.
- [ ] Mở rộng/thu hẹp audience khi impact thay đổi.
- [ ] Thông điệp phân biệt confirmed, hypothesis và unknown.
- [ ] Support/Business/Executive nhận đúng mức chi tiết.
- [ ] Escalate khi owner vắng mặt hoặc decision bị trễ.
- [ ] Ghi lại decision, rationale, scope và người được thông báo.

**Khi bàn giao/khôi phục**
- [ ] Các decision/action còn mở có incoming owner ACK.
- [ ] Audience nhận status phù hợp và hướng dẫn hiện hành.
- [ ] Các cam kết update tiếp theo có owner.
- [ ] Source of truth được cập nhật.
- [ ] Thu hồi quyền truy cập tạm thời nếu có theo policy.
- [ ] Ghi bài học về audience, authority, contact và cadence.

## 16. Đo lường và cải tiến

### 16.1. Metrics hữu ích

| Metric | Cách hiểu | Câu hỏi cải tiến |
| --- | --- | --- |
| Critical audience coverage | Tỷ lệ role bắt buộc được xác định và liên hệ | Có bỏ sót owner hoặc backup không? |
| Time to identify decision owner | Thời gian từ lúc phát sinh decision need đến lúc xác định đúng authority | Ownership registry có rõ không? |
| Decision latency | Thời gian từ decision request đủ thông tin đến quyết định | Brief, deadline và escalation có hiệu quả? |
| Action acceptance latency | Thời gian từ assign đến owner ACK/accept | Task có rõ và owner có sẵn sàng? |
| Critical action ownership coverage | Tỷ lệ action quan trọng có một owner | Có task nào chỉ giao cho team? |
| Audience ACK rate | Tỷ lệ người/role bắt buộc xác nhận đã nhận | Kênh, contact hoặc cadence có vấn đề? |
| Update timeliness | Tỷ lệ update phát đúng checkpoint/trigger | Có thiếu Communications Owner? |
| Stale recipient rate | Tỷ lệ contact/group không còn đúng | Contact registry cần rà soát? |
| Over-notification rate | Tỷ lệ thông điệp broadcast không tạo hiểu biết/decision/action cần thiết | Audience có quá rộng? |
| Handoff completeness | Tỷ lệ decision/action/commitment có incoming owner ACK | Bàn giao có đầy đủ? |

Định nghĩa metric cần nêu rõ denominator, event timestamps, loại incident và cách xử lý missing data. Không dùng ACK rate đơn lẻ để đánh giá cá nhân; người nhận có thể không ACK vì contact sai, ca trực quá tải hoặc công cụ không chuyển được tin. Hãy tìm nguyên nhân hệ thống và cải tiến không đổ lỗi.

### 16.2. Hậu kiểm truyền thông

Sau incident, hỏi:
- Có ai cần biết nhưng bị bỏ sót? Tác động nào khiến họ cần tham gia?
- Có người được gửi thông tin nhưng không cần biết chi tiết đó?
- Decision request có đến đúng authority và đủ facts/options/deadline?
- Có quyết định nào bị chậm vì không có delegate?
- Action nào không có owner hoặc acceptance criteria?
- Có nhầm ACK với approval hoặc done với verified?
- Support/Business có nhận được hướng dẫn đúng version?
- Có nhiều ETA/status khác nhau không? Vì sao?
- Handoff có chuyển cả responsibility và context?
- Contact/authority registry, runbook hoặc training nào cần cập nhật?

### 16.3. Action item tốt sau postmortem

| Finding | Improvement | Owner role | Acceptance criteria |
| --- | --- | --- | --- |
| Không tìm được Payments decision owner | Cập nhật service ownership và delegation | Payments Service Owner | Tabletop tìm đúng primary và backup trong mục tiêu |
| Support nhận hướng dẫn chậm | Tạo audience template và approval path | Support/Comms Lead | Exercise phát đúng script và ACK |
| Action không có owner | Thêm owner + due + acceptance vào action template | Incident Program Owner | Audit sample không còn task critical thiếu owner |
| Executive nhận quá nhiều log | Chuẩn hóa decision brief | Executive Liaison | Tabletop chốt được quyết định từ brief |
| Contact list cũ | Rà soát theo lịch và khi đổi on-call | Continuity Owner | Contact drill xác nhận primary/backup |
| Status khác nhau giữa các nhóm | Chuẩn hóa source of truth và update version | Incident Coordinator | Drill không phát hiện ETA mâu thuẫn |

## 17. Bài tập thực hành và đáp án gợi ý

### Bài tập 1 — Ai cần biết?

Một lỗi DNS làm một API nội bộ chập chờn. Chỉ nhóm triển khai và hai dịch vụ phụ thuộc bị ảnh hưởng; chưa có customer impact.

**Yêu cầu:** Xác định nhóm cần biết và nhóm chưa cần nhận chi tiết.

**Đáp án gợi ý:** IC/on-call, DNS/network owner, service owner, technical owner của hai dependency và người trực vận hành liên quan cần biết. Business Owner có thể nhận FYI nếu quy trình kinh doanh bị ảnh hưởng hoặc có risk trigger. Không cần broadcast toàn công ty hay gửi log DNS cho mọi manager.

### Bài tập 2 — Ai có quyền quyết định?

Một rollback có thể làm mất một feature nhưng khôi phục luồng đăng nhập. Technical Lead đề xuất rollback; Product Manager và Service Owner có ý kiến khác nhau.

**Yêu cầu:** Xác định authority cần kiểm tra và nội dung decision brief.

**Đáp án gợi ý:** Kiểm tra change authority và service ownership. Technical/Service Owner chốt kỹ thuật trong delegation; Product/Business Owner đánh giá impact feature; IC điều phối và ghi nhận. Brief nêu impact login, trade-off feature, rollback risk, options, recommendation, deadline và stop condition. Chức danh cao hơn không tự động thay policy.

### Bài tập 3 — Ai cần hành động?

Queue backlog tăng. Trong chat có câu “Platform team investigate”.

**Yêu cầu:** Viết lại action.

**Đáp án gợi ý:** Chỉ định Queue On-call làm owner, nêu queue/environment, metric cần trả, khoảng thời gian, deadline UTC, nơi báo kết quả và trigger cần escalate. Nếu cần thay đổi consumer concurrency, tách thành decision/action riêng với approver.

### Bài tập 4 — Không có ACK

Decision Owner không phản hồi trong thời gian yêu cầu; backup đang offline. Incident impact tăng.

**Yêu cầu:** Nêu bước tiếp theo.

**Đáp án gợi ý:** Xác minh request đã tới đúng contact; gọi backup qua path đã đăng ký; escalate theo authority matrix; IC ghi risk và dùng biện pháp tạm thời đã được phép. Không mặc định im lặng là approval.

### Bài tập 5 — Audience thay đổi

Ban đầu chỉ một region bị lỗi, sau đó lỗi lan sang hai region và ảnh hưởng Support volume.

**Yêu cầu:** Những role nào cần thêm và thông tin nào cần cập nhật?

**Đáp án gợi ý:** Thêm Business/Operations owner của các region, Support lead và executive liaison nếu severity/escalation trigger yêu cầu. Cập nhật scope, trend, customer impact, staffing need, decision requests và next update. Không phát lại toàn bộ technical logs.

### Bài tập 6 — Need-to-know và Security

Một log chứa email khách hàng và session identifier. Support cần biết cohort bị ảnh hưởng nhưng không cần giá trị định danh.

**Yêu cầu:** Cách chia sẻ.

**Đáp án gợi ý:** Chia sẻ cohort, số lượng, thời gian và hướng dẫn xử lý đã làm sạch; lưu log trong restricted evidence store; chỉ cấp quyền cho Security/authorized responders. Không gửi log gốc vào broadcast.

### Bài tập 7 — Handoff

Ca trực sắp kết thúc. Có hai action đang chạy, một decision đang chờ và Support đang dùng script version 2.

**Yêu cầu:** Thông tin bắt buộc trong handoff.

**Đáp án gợi ý:** Incoming IC/owners, severity/impact, facts/unknowns, open decisions + deadline, actions + owner/status/evidence, script version và audience đã nhận, next checkpoint, risk/stop conditions. Incoming owner phải ACK.

### Bài tập 8 — Đo lường

Trong một incident, 100% message được gửi nhưng chỉ 40% critical roles ACK. Có nhiều group alias cũ.

**Yêu cầu:** Đề xuất metric và cải tiến.

**Đáp án gợi ý:** Đo delivery, ACK và action acceptance riêng; phân tích theo role/channel/shift; đo stale recipient rate và time to identify owner. Cập nhật contact registry, kiểm thử backup và xác định phương thức callback. Không kết luận người nhận thiếu trách nhiệm chỉ từ ACK rate.

## 18. Ghi nhớ

Truyền thông nội bộ trong incident hiệu quả khi mỗi người nhận hiểu rõ vai trò của mình. Người cần biết cần một status chính xác và hành động cần thiết cho vai trò; người cần quyết định cần một câu hỏi, authority, lựa chọn, trade-off và deadline; người cần hành động cần owner, scope, đầu ra, acceptance criteria và điều kiện dừng.

Hãy bắt đầu từ impact và dependency, xác minh ownership và delegation, lập stakeholder map, rồi mới chọn audience và soạn thông điệp. Dùng một source of truth, phân biệt facts với hypotheses, ACK với approval, assigned với accepted, done với verified. Khi thiếu owner hoặc quyết định bị chậm, kích hoạt backup/escalation đã định và ghi rõ rủi ro. Mỗi lần thay đổi impact, audience hoặc quyết định phải được xem xét lại. Sau incident, dùng evidence để cải thiện contact registry, decision rights, action template và cadence.

Mục tiêu không phải gửi nhiều thông báo hơn. Mục tiêu là để đúng người nhận đúng thông tin, đúng người chốt đúng quyết định và đúng owner thực hiện đúng hành động vào đúng thời điểm.

