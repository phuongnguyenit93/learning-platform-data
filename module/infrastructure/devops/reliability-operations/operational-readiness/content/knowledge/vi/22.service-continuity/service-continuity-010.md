# Duy trì lịch diễn tập cùng trách nhiệm cập nhật phương án

Một kế hoạch liên tục dịch vụ có thể được phê duyệt đầy đủ nhưng vẫn thất bại khi cần dùng nếu danh sách liên hệ đã cũ, người phụ trách đã chuyển nhóm, dependency đã thay đổi hoặc các bước phục hồi chưa từng được thực hành. Kế hoạch chỉ phản ánh trạng thái tại thời điểm viết. Kiến trúc, nhà cung cấp, dữ liệu, nhân sự, mục tiêu phục hồi và quy trình vận hành tiếp tục thay đổi; vì vậy lịch diễn tập và trách nhiệm cập nhật phải được quản lý như một hoạt động vận hành thường xuyên.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần xây dựng chương trình diễn tập liên tục dịch vụ có lịch, mục tiêu, người chịu trách nhiệm và bằng chứng rõ ràng. Mỗi kế hoạch phải có owner, chu kỳ review, sự kiện kích hoạt cập nhật, quy trình phê duyệt và lịch sử phiên bản. Mỗi bài diễn tập phải kiểm tra một năng lực cụ thể, ghi nhận kết quả, tạo action item và xác nhận các thay đổi cần thiết đã được đưa trở lại kế hoạch.

## Phân biệt kế hoạch liên tục, phục hồi thảm họa và ứng phó sự cố

Các kế hoạch thường liên quan đến nhau nhưng giải quyết những câu hỏi khác nhau:

| Loại kế hoạch | Câu hỏi chính | Ví dụ nội dung |
|---|---|---|
| Business Continuity Plan (BCP) | Hoạt động kinh doanh thiết yếu tiếp tục thế nào khi có gián đoạn? | Quy trình thay thế, ưu tiên dịch vụ, nhân sự dự phòng, địa điểm hoặc kênh làm việc thay thế |
| Disaster Recovery Plan (DRP) | Hạ tầng, dữ liệu và hệ thống được khôi phục thế nào sau thảm họa? | Failover, restore, rebuild, replication, RTO/RPO, thứ tự phục hồi |
| Incident Response Plan | Phát hiện, phân loại, điều phối và giảm thiểu sự cố thế nào? | Incident roles, severity, triage, escalation, containment, communication |
| Crisis Communication Plan | Ai thông báo điều gì, cho ai và vào thời điểm nào? | Stakeholder, khách hàng, nhà cung cấp, cơ quan quản lý, thông điệp được phê duyệt |
| Service Recovery Runbook | Một dịch vụ hoặc thành phần cụ thể được khôi phục bằng các bước nào? | Lệnh, điều kiện đầu vào, quyền, validation, rollback và bằng chứng |

BCP có thể quy định một quy trình nghiệp vụ tạm thời khi hệ thống không dùng được; DRP hướng dẫn phục hồi nền tảng và dữ liệu; incident plan điều phối người và quyết định trong lúc sự cố diễn ra. Các tài liệu phải liên kết và thống nhất thuật ngữ, owner, ngưỡng kích hoạt và kênh liên lạc.

Không phải mọi service đều cần một tài liệu riêng cho từng loại kế hoạch. Có thể dùng một bộ tài liệu tích hợp nếu ranh giới, owner và quy trình được xác định rõ. Điều quan trọng là người thực hiện biết phải mở kế hoạch nào, ai có quyền kích hoạt và khi nào chuyển từ xử lý incident thông thường sang continuity hoặc disaster recovery.

## Thiết lập chương trình diễn tập liên tục dịch vụ

Một chương trình diễn tập là lịch hoạt động lặp lại để chứng minh năng lực duy trì hoặc khôi phục dịch vụ. Chương trình cần liên kết với criticality, business impact, dependency, RTO/RPO, threat model và các rủi ro đã biết.

### Xác định mục tiêu diễn tập

Mỗi lần diễn tập nên kiểm tra một hoặc một số mục tiêu có thể quan sát, ví dụ:

- Người trực có thể nhận diện điều kiện kích hoạt DR và gọi đúng incident commander.
- Nhóm có thể khôi phục database trong RTO/RPO đã phê duyệt.
- Traffic có thể chuyển sang region dự phòng mà không làm mất dữ liệu vượt RPO.
- Nhóm nghiệp vụ có thể tiếp tục xử lý đơn hàng bằng quy trình thủ công đã chuẩn bị.
- Liên hệ vendor và mở support case theo đúng mức ưu tiên.
- Các stakeholder nhận thông tin nhất quán qua kênh dự phòng.
- Nhóm mới có thể thực hiện runbook sau khi thay đổi ownership.
- Backup restore được kiểm tra cả tính toàn vẹn và khả năng ứng dụng đọc dữ liệu.

Mục tiêu chung như “kiểm tra DR plan” chưa đủ cụ thể. Hãy viết điều kiện thành công và bằng chứng cần thu trước khi diễn tập bắt đầu.

### Chọn phạm vi theo rủi ro

Không nhất thiết mọi service đều diễn tập cùng tần suất. Xếp hạng dựa trên:

- Mức criticality và business impact nếu gián đoạn.
- RTO/RPO và khả năng chấp nhận downtime/data loss.
- Mức độ tập trung dependency hoặc shared platform.
- Mức phức tạp của recovery và số nhóm cần phối hợp.
- Tần suất thay đổi kiến trúc, dữ liệu, nhà cung cấp và nhân sự.
- Incident, near miss, audit finding và action item còn mở.
- Yêu cầu hợp đồng, pháp lý hoặc chính sách nội bộ.

Service có RTO ngắn, dữ liệu quan trọng, nhiều dependency hoặc recovery phức tạp cần được diễn tập thường xuyên và sâu hơn. Một ứng dụng ít quan trọng có thể dùng walkthrough hoặc tabletop theo chu kỳ dài hơn nếu có cơ sở rủi ro và owner chấp nhận.

### Các hình thức diễn tập

| Hình thức | Cách thực hiện | Năng lực kiểm tra |
|---|---|---|
| Plan review / walkthrough | Owner và người thực hiện đọc, kiểm tra từng phần của kế hoạch | Tính đầy đủ, link, contact, trigger, owner và tính nhất quán |
| Tabletop exercise | Người tham gia thảo luận một kịch bản theo các inject lần lượt | Quyết định, vai trò, escalation, communication và trade-off |
| Simulation | Mô phỏng trạng thái hệ thống hoặc sự kiện mà không tác động production | Phân tích tình huống, phối hợp và lựa chọn phương án |
| Technical recovery test | Thực hiện restore, failover, rebuild hoặc chuyển traffic trong môi trường kiểm soát | Tính khả thi của lệnh và thời gian phục hồi |
| Integrated exercise | Nhiều team, business function và vendor cùng tham gia | End-to-end coordination, dependency và handoff |
| Live failover / resilience test | Chuyển tải hoặc vô hiệu hóa một thành phần trong phạm vi được duyệt | Khả năng chịu lỗi và phục hồi trong điều kiện gần thực tế |

Một bài tabletop không chứng minh được thời gian restore thực tế. Một bài restore kỹ thuật cũng không chứng minh rằng business owner, support và communications có thể phối hợp. Chương trình cần phối hợp nhiều hình thức để kiểm tra cả con người, quy trình, công nghệ và nhà cung cấp.

## Xác định lịch diễn tập theo chu kỳ và sự kiện

Lịch phải thể hiện bài nào sẽ diễn ra, ai tham gia, phạm vi, mục tiêu, người tổ chức, thời gian dự kiến và điều kiện an toàn. Dùng chu kỳ cố định để bảo đảm không quên; dùng trigger theo sự kiện để diễn tập lại khi rủi ro thay đổi.

### Lịch tham khảo theo mức độ quan trọng

Ví dụ dưới đây chỉ là điểm khởi đầu. Tần suất cuối cùng phải được điều chỉnh theo criticality, RTO/RPO, khả năng thay đổi và yêu cầu của tổ chức.

| Hoạt động | Service critical | Service quan trọng | Service thông thường |
|---|---|---|---|
| Kiểm tra owner, contact, link và version | Hàng tháng | Hàng quý | 6–12 tháng |
| Tabletop incident/continuity | Hàng quý | 6 tháng | Hàng năm |
| Backup restore test | Theo chính sách dữ liệu, thường ít nhất hàng quý | Theo risk và data policy | Theo risk và data policy |
| Technical failover hoặc recovery test | 6–12 tháng hoặc sau thay đổi lớn | Hàng năm hoặc theo thay đổi | Theo risk |
| Integrated exercise với business/vendor | Hàng năm | Theo dependency và contract | Khi có yêu cầu |
| Review action item và cập nhật kế hoạch | Sau mỗi bài; theo dõi hàng tháng | Sau mỗi bài; theo dõi hàng quý | Sau mỗi bài; theo dõi theo risk |

Không diễn giải các mốc tham khảo thành tiêu chuẩn bắt buộc cho mọi ngành. Một tổ chức có thể cần diễn tập thường xuyên hơn vì yêu cầu quản lý, hợp đồng hoặc mức impact. Ngược lại, có thể dùng kiểm tra tự động liên tục cho một số nội dung thay vì tổ chức bài tập thủ công lặp lại.

### Trigger ngoài lịch định kỳ

Phải đánh giá lại kế hoạch và quyết định có cần diễn tập ngoài lịch khi xảy ra:

- Thay đổi kiến trúc, topology, region, cluster hoặc nền tảng cloud.
- Thêm, bỏ hoặc thay nhà cung cấp critical.
- Thay database engine, schema, replication mode hoặc backup mechanism.
- Thay đổi RTO/RPO, SLO, business process hoặc mức criticality.
- Chuyển ownership, tái cấu trúc team hoặc thay on-call roster.
- Thay đổi contact, escalation, support contract hoặc emergency channel.
- Incident lớn, restore thất bại, near miss hoặc bài diễn tập không đạt.
- Thay đổi bảo mật, IAM, encryption, key management hoặc network boundary.
- Thay đổi dữ liệu, retention, compliance hoặc yêu cầu địa lý.
- Thay đổi quy trình triển khai, rollback hoặc failover.

Trigger không nhất thiết làm phát sinh một bài diễn tập toàn diện. Owner đánh giá phạm vi thay đổi, xác định phần kế hoạch bị ảnh hưởng và chọn walkthrough, targeted test hoặc integrated exercise phù hợp.

## Xây dựng lịch diễn tập có owner và trạng thái

Một calendar tốt không chỉ có ngày. Mỗi mục cần tối thiểu:

- Exercise ID và tên.
- Service/business process trong phạm vi.
- Criticality và mục tiêu kiểm tra.
- Hình thức diễn tập.
- Scenario hoặc failure mode.
- Ngày dự kiến, thời lượng và timezone.
- Exercise owner và facilitator.
- Các nhóm, vendor và business participant.
- Prerequisites, change window và safety constraints.
- Evidence cần thu.
- Trạng thái: planned, ready, in progress, completed, rescheduled hoặc cancelled.
- Kết quả, action owner và ngày review lại.

### Ví dụ lịch theo năm

| Thời điểm | Bài tập | Phạm vi | Owner chính | Kết quả cần có |
|---|---|---|---|---|
| Tháng 1 | Review contact, escalation và plan version | Toàn bộ service critical | Service continuity coordinator | Contact được xác nhận, link và owner đúng |
| Tháng 3 | Tabletop mất region | Orders, identity, platform, business | Incident commander | Quyết định failover, stakeholder và business workaround |
| Tháng 5 | Restore database | Orders data platform | Database owner | Restore evidence, integrity validation, RTO/RPO thực tế |
| Tháng 7 | Tabletop vendor outage | Payment, support, procurement | Payment service owner | Vendor escalation và fallback business process |
| Tháng 9 | Technical failover | Một service critical | Platform/SRE owner | Failover, traffic, data consistency và rollback evidence |
| Tháng 11 | Integrated continuity exercise | Service, business, support, communications | Continuity coordinator | End-to-end handoff và action plan |

Đây là lịch minh họa. Không thực hiện live failover hoặc thay đổi production chỉ vì lịch đến hạn; phải qua risk assessment, change approval, readiness check và safety gate riêng.

## Phân công trách nhiệm duy trì chương trình và cập nhật kế hoạch

Lịch diễn tập chỉ bền vững khi có vai trò chịu trách nhiệm rõ ràng. Không giao toàn bộ trách nhiệm cho một coordinator nếu coordinator không có quyền yêu cầu service owner cập nhật nội dung.

### Các vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Accountable về tính đúng và khả năng vận hành của kế hoạch cho service |
| Business continuity owner | Liên kết yêu cầu hoạt động kinh doanh, ưu tiên quy trình và workaround |
| DR/technical recovery owner | Duy trì kỹ thuật restore, failover, rebuild và validation |
| Exercise coordinator | Duy trì calendar, tổ chức, theo dõi participant và evidence |
| Exercise facilitator | Điều phối inject, giữ phạm vi và không để người tham gia bỏ qua mục tiêu |
| Evaluator/observer | Quan sát, ghi nhận thời gian, quyết định, điểm mạnh và gap |
| Incident commander | Xác nhận incident command, escalation và quyết định trong bài tập |
| Business process owner | Xác nhận quy trình thay thế, data reconciliation và tiêu chí tiếp tục hoạt động |
| Security/IAM owner | Xác minh quyền khẩn cấp, credential, logging và security constraints |
| Vendor/service provider owner | Duy trì contact, contract, support tier và khả năng tham gia |
| Document owner/reviewer | Kiểm soát phiên bản, review, approval và lưu trữ |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng phải tránh xung đột: người viết kế hoạch không nên tự đánh giá độc lập toàn bộ bài diễn tập của chính mình khi rủi ro yêu cầu kiểm chứng độc lập.

### Ma trận RACI tham khảo

| Hoạt động | Service owner | Continuity coordinator | Recovery/Platform | Business owner | Security/Vendor |
|---|---|---|---|---|---|
| Xác định criticality và mục tiêu | A/R | C | C | C | I |
| Lập lịch diễn tập tổng thể | C | A/R | C | C | C |
| Duy trì service recovery plan | A | C | R | C | C |
| Duy trì business workaround | C | C | I | A/R | C |
| Tổ chức tabletop | R | A | C | R | C |
| Thực hiện technical recovery test | A | C | R | I | C |
| Phê duyệt thay đổi production cho bài tập | A theo service | C | R/C | I | C |
| Ghi nhận và theo dõi action | A cho action service | R theo dõi chương trình | R theo action | R theo action | R theo action |
| Phê duyệt cập nhật kế hoạch | A theo tài liệu | C | R/C | A theo phần nghiệp vụ | A theo phần chuyên môn |

RACI phải được điều chỉnh theo operating model. Với mỗi tài liệu, chỉ định một document owner accountable cho việc giữ phiên bản được phê duyệt. Nội dung chuyên môn có thể cần nhiều approver, nhưng không để việc review bị bỏ ngỏ vì mọi người nghĩ người khác chịu trách nhiệm.

## Xác định nội dung phải được duy trì trong kế hoạch

Kế hoạch liên tục cần đủ thông tin để người thực hiện hành động trong điều kiện áp lực và thiếu dữ liệu. Những phần sau phải được owner rà soát:

### Kích hoạt và quyết định

- Phạm vi sự kiện và điều kiện activation.
- Ai có quyền tuyên bố incident lớn, continuity event hoặc disaster.
- Tiêu chí chuyển từ incident response sang DR/BCP.
- Cấp độ phê duyệt và cách xử lý khi người quyết định không liên lạc được.
- Điều kiện dừng, rollback hoặc chuyển sang phương án thay thế.

### Mục tiêu và ưu tiên phục hồi

- Business criticality và quy trình ưu tiên.
- RTO và RPO đã được business/data owner phê duyệt.
- Maximum tolerable downtime hoặc ngưỡng gián đoạn tương ứng nếu tổ chức sử dụng.
- Thứ tự khôi phục service và dependency.
- Mức degraded mode được chấp nhận.
- Tiêu chí xác nhận dữ liệu và dịch vụ đã phục hồi.

RTO là mục tiêu thời gian khôi phục; RPO là mức mất dữ liệu tối đa theo thời gian có thể chấp nhận. Cần xác định cách đo mốc bắt đầu và kết thúc, ví dụ RTO tính từ lúc business continuity/disaster được tuyên bố đến khi service đạt điều kiện phục hồi đã định nghĩa. Không tuyên bố đạt RTO chỉ vì máy chủ đã khởi động.

### Dependency và tài nguyên

- Service map, data flow, network, DNS, identity và third-party dependency.
- Region, zone, account, cluster, storage và recovery environment.
- Backup location, replication topology và key management.
- Resource quota, capacity, license và access dependency.
- Shared platform hoặc thành phần có thể trở thành single point of failure.

### Vai trò, liên hệ và giao tiếp

- Primary/secondary on-call và incident commander.
- Business owner, support, security, legal, communications và vendor contact.
- Kênh chính, kênh dự phòng và cách liên lạc ngoài băng.
- Thông điệp cho nhân viên, khách hàng, đối tác và cơ quan liên quan khi áp dụng.
- Quy trình handover giữa ca trực và giữa nhóm.

### Thực thi và xác minh phục hồi

- Preconditions, quyền và target context.
- Lệnh/tool hoặc workflow được hỗ trợ.
- Thứ tự restore/failover và dependency gate.
- Data integrity, reconciliation và validation.
- Security checks sau phục hồi.
- Quy trình chuyển traffic về primary hoặc kết thúc degraded mode.
- Bằng chứng, log và quyết định cần lưu.

Không đưa secret, private key hoặc token vào kế hoạch. Chỉ nêu secret manager, principal, owner và cách lấy quyền hợp lệ.

## Quy trình cập nhật kế hoạch có kiểm soát

Kế hoạch cần được cập nhật theo một workflow có thể audit, không sửa trực tiếp bản đã phê duyệt mà không ghi lịch sử.

~~~mermaid
flowchart TD
    A[Trigger: lịch review, change, incident hoặc exercise] --> B[Đánh giá phần kế hoạch bị ảnh hưởng]
    B --> C[Chỉ định owner và reviewer]
    C --> D[Cập nhật nội dung, dependency và contact]
    D --> E[Kiểm tra kỹ thuật và nghiệp vụ]
    E --> F{Đạt yêu cầu?}
    F -- Không --> D
    F -- Có --> G[Phê duyệt và version]
    G --> H[Phát hành và thông báo người dùng kế hoạch]
    H --> I[Diễn tập phần thay đổi nếu cần]
    I --> J[Lưu evidence và lịch review tiếp theo]
~~~

### Các bước cập nhật

1. **Ghi nhận trigger:** nêu change, incident, exercise finding, audit finding hoặc ngày review định kỳ.
2. **Đánh giá impact:** xác định service, dependency, mục tiêu phục hồi, vai trò và phần tài liệu bị ảnh hưởng.
3. **Chỉ định người sửa:** document owner phân công subject matter expert và reviewer.
4. **Cập nhật nội dung:** sửa đúng phần, loại bỏ thông tin cũ, kiểm tra link, contact, lệnh và resource identifier.
5. **Review chéo:** service owner, business owner, recovery owner, security hoặc vendor owner kiểm tra phần liên quan.
6. **Phê duyệt:** người có thẩm quyền xác nhận nội dung và ngoại lệ còn lại.
7. **Phát hành:** tăng version, ghi ngày hiệu lực, thông báo người dùng và lưu bản trước.
8. **Xác minh:** chạy walkthrough hoặc targeted exercise nếu thay đổi ảnh hưởng đến bước phục hồi, contact hoặc quyền.
9. **Lập lịch tiếp theo:** cập nhật review date và exercise calendar.

### Versioning và kiểm soát bản đang hiệu lực

Mỗi kế hoạch nên có:

- Document ID, service, owner và scope.
- Version, trạng thái draft/approved/retired.
- Ngày tạo, ngày review, ngày phê duyệt và ngày hiệu lực.
- Người viết, reviewer, approver.
- Lý do thay đổi và change/incident/exercise reference.
- Summary nội dung thay đổi.
- Nơi lưu bản chính thức và bản dự phòng truy cập khi hệ thống chính lỗi.

Người trực cần dễ nhận biết bản nào đang có hiệu lực. Bản in hoặc bản offline có thể cần thiết cho continuity, nhưng phải có ngày snapshot và cách xác minh phiên bản mới nhất khi có thể. Khi phát hành bản mới, thu hồi hoặc đánh dấu bản cũ để tránh dùng nhầm.

## Gắn kết quả diễn tập với việc cập nhật kế hoạch

Một bài diễn tập không kết thúc khi facilitator đọc phần kết luận. Mọi finding phải được đánh giá xem có cần thay đổi kế hoạch, kiến trúc, công cụ, đào tạo hoặc lịch diễn tập hay không.

Phân loại kết quả:

- **Plan defect:** nội dung sai, thiếu, không rõ hoặc link không hoạt động.
- **Process gap:** vai trò, approval, escalation hoặc handover không rõ.
- **Technical gap:** restore/failover không đạt, automation lỗi hoặc thiếu capacity.
- **People/knowledge gap:** người tham gia không biết quy trình hoặc không có quyền.
- **Dependency/vendor gap:** nhà cung cấp, nền tảng hoặc nhóm khác không đáp ứng.
- **Measurement gap:** thiếu log, timestamp hoặc metric để xác định thành công.
- **Risk accepted:** vấn đề chưa thể giải quyết ngay nhưng có owner, biện pháp bù trừ và thời hạn review.

### Theo dõi action item

Mỗi action cần có:

- Finding ID và mô tả bằng chứng.
- Mức độ ảnh hưởng/risk.
- Hành động sửa cụ thể.
- Owner chịu trách nhiệm.
- Approver hoặc người chấp nhận rủi ro nếu có.
- Due date và trạng thái.
- Dependency/blocker.
- Bằng chứng hoàn tất.
- Cách xác minh hiệu quả sau sửa.

Không đóng action chỉ vì tài liệu đã được sửa. Nếu finding là restore thất bại, cần chạy lại restore test và xác minh dữ liệu. Nếu finding là contact sai, cần test page hoặc xác nhận đầu mối qua kênh đã định. Nếu finding là thiếu quyền, cần kiểm tra effective permission bằng principal thực tế.

### Ưu tiên action theo rủi ro

| Mức | Ví dụ | Xử lý |
|---|---|---|
| Critical | Không thể khôi phục dữ liệu trong RPO/RTO, không có owner hoặc không có kênh gọi incident | Escalate ngay, action trước khi chấp nhận readiness nếu ảnh hưởng critical |
| High | Failover không hoạt động, thiếu quyền recovery, vendor contact không phản hồi | Có owner và deadline ngắn; đánh giá điều kiện go-live |
| Medium | Một bước runbook chưa rõ hoặc dashboard thiếu thông tin hỗ trợ | Lập action theo thời hạn và xác minh trong bài tiếp theo |
| Low | Lỗi trình bày hoặc cải thiện nhỏ không ảnh hưởng khả năng thực thi | Đưa vào backlog có owner |

Mức phân loại cần theo risk framework của tổ chức. Không hạ severity chỉ để đạt tỷ lệ đóng action đẹp. Nếu risk được chấp nhận tạm thời, ghi rõ ai chấp nhận, đến khi nào và biện pháp giảm thiểu.

## Thiết kế kịch bản diễn tập có ích

Một scenario tốt phản ánh failure mode thực tế và buộc nhóm kiểm tra quyết định, không chỉ đọc từng dòng trong tài liệu.

### Các thành phần của scenario

- **Purpose:** năng lực cần kiểm tra.
- **Scope:** service, region, business process và dependency liên quan.
- **Assumptions:** điều kiện giả định và giới hạn của bài.
- **Scenario narrative:** sự kiện khởi đầu và tác động ban đầu.
- **Injects:** thông tin mới được đưa vào theo thời gian.
- **Expected decisions/actions:** quyết định hoặc hành động cần quan sát.
- **Success criteria:** tiêu chí định lượng/định tính.
- **Safety boundaries:** điều không được thực hiện trong bài.
- **Evidence plan:** người ghi chép, timestamp, log và tài liệu cần thu.

### Ví dụ inject cho tabletop mất region

1. Alert cho thấy primary region không thể phục vụ request.
2. Dashboard cho thấy một phần queue đang ở trạng thái chưa xác nhận.
3. Vendor thông báo một dependency dùng chung bị degraded.
4. Người trực primary không thể liên lạc; secondary vừa nhận ca.
5. Business owner hỏi có thể tiếp tục nhận đơn mới không.
6. Khi failover, replication lag cao hơn RPO đã phê duyệt.
7. Sau khi chuyển traffic, một số giao dịch có trạng thái không rõ ràng.

Facilitator quan sát nhóm có dừng failover khi RPO không đạt không, ai có quyền quyết định, business workaround được kích hoạt thế nào và ai chịu trách nhiệm reconciliation. Mục tiêu không phải đoán trước mọi inject mà kiểm tra kế hoạch hỗ trợ quyết định khi tình huống thay đổi.

### An toàn khi diễn tập kỹ thuật

Live test có thể tác động production. Trước khi thực hiện:

- Xác định blast radius và failure domain.
- Có change record, approver và người điều phối.
- Chọn thời gian phù hợp với traffic và dependency.
- Có precondition, stop condition và rollback/recovery path.
- Xác minh backup, replica, capacity và quyền.
- Thông báo các nhóm liên quan và xác định kênh incident thật.
- Phân biệt tín hiệu của bài tập với incident thực tế.
- Có quyền dừng bài bất kỳ lúc nào khi xuất hiện impact ngoài dự kiến.
- Xác minh trạng thái hệ thống sau khi kết thúc.

Không cố tình gây lỗi destructive hoặc làm mất dữ liệu thật nếu không có phương án bảo vệ và phê duyệt tương xứng. Có thể dùng fault injection có giới hạn, sandbox hoặc mô phỏng khi live test không an toàn.

## Đo lường hiệu quả của chương trình

Đo số lượng bài tập đã tổ chức là chưa đủ. Cần đo xem tổ chức có thể thực hiện mục tiêu phục hồi và cập nhật kế hoạch sau khi phát hiện gap hay không.

Các chỉ số hữu ích:

- Tỷ lệ service critical có owner và plan được review đúng hạn.
- Tỷ lệ bài diễn tập hoàn thành so với lịch đã duyệt.
- Tỷ lệ scenario coverage theo service, dependency và failure mode.
- Tỷ lệ participant/owner quan trọng tham gia hoặc có người thay thế.
- Tỷ lệ contact được xác minh còn hoạt động.
- Tỷ lệ restore/failover test đạt mục tiêu RTO/RPO.
- RTO/RPO thực tế so với mục tiêu và sai lệch.
- Thời gian từ trigger đến khi kế hoạch được cập nhật/phê duyệt.
- Tỷ lệ action item critical/high hoàn tất đúng hạn.
- Tỷ lệ action đã đóng được xác minh hiệu quả.
- Số finding lặp lại qua nhiều bài diễn tập.
- Tỷ lệ dependency/vendor được đưa vào scenario.
- Số service có coverage gap hoặc plan quá hạn.

Không dùng một tỷ lệ hoàn thành lịch cao để che giấu bài diễn tập không có mục tiêu hoặc không kiểm tra được recovery. Nên xem cả coverage, chất lượng kết quả và khả năng đóng gap.

## Ví dụ: chương trình liên tục dịch vụ cho nền tảng đơn hàng

Giả sử nền tảng đơn hàng gồm `orders-api`, worker, PostgreSQL, message broker và payment provider. Business yêu cầu tiếp tục nhận đơn trong một sự cố region, đồng thời hạn chế mất dữ liệu và tránh ghi nhận thanh toán trùng.

### Phân công

- Orders service owner chịu trách nhiệm kế hoạch service và SLO.
- Business process owner xác định quy trình nhận đơn thay thế và ưu tiên xử lý.
- Database owner duy trì backup, replication và restore procedure.
- Platform/SRE owner duy trì failover, network và runtime.
- Payment owner phối hợp provider và quy trình reconciliation.
- Continuity coordinator duy trì lịch, facilitator và action register.

### Lịch mẫu

| Chu kỳ | Bài tập | Mục tiêu |
|---|---|---|
| Hàng tháng | Xác minh contact, roster, dashboard và link kế hoạch | Phát hiện thông tin lỗi thời |
| Hàng quý | Tabletop mất region hoặc payment provider outage | Kiểm tra quyết định, escalation và business workaround |
| 6 tháng | Restore PostgreSQL trên môi trường recovery | Đo RTO/RPO và xác minh dữ liệu |
| Hàng năm | Integrated failover exercise có business và vendor | Kiểm tra end-to-end continuity |
| Sau thay đổi lớn | Targeted exercise cho thành phần thay đổi | Xác minh kế hoạch vẫn đúng |

### Một finding và cách cập nhật

Trong tabletop, nhóm phát hiện danh sách liên hệ vendor payment dùng số hotline cũ. Coordinator ghi finding, payment owner xác nhận, cập nhật support contact trong plan và vendor register, reviewer kiểm tra, sau đó thực hiện test contact theo kênh chính thức. Bài diễn tập tiếp theo thêm inject vendor outage để kiểm tra escalation mới.

Trong restore test, database phục hồi trong 70 phút trong khi mục tiêu RTO là 60 phút. Nhóm không chỉ sửa con số trong kế hoạch. Database owner phân tích thời gian provisioning, restore throughput và validation; platform team tối ưu recovery environment; sau đó chạy lại bài test. Chỉ khi có bằng chứng đạt mục tiêu mới cập nhật trạng thái action là verified.

## Mẫu lịch diễn tập và record kết quả

Một calendar có thể được quản lý bằng YAML hoặc công cụ governance. Ví dụ:

~~~yaml
continuity_program:
  service: orders-platform
  program_owner: service-continuity-coordinator
  review_cycle: quarterly
  plan:
    document_id: DRP-ORDERS-001
    owner: orders-service-owner
    version: 3.2
    last_reviewed: "2026-11-15"
    next_review_due: "2027-02-15"
  exercises:
    - id: EX-ORDERS-2027-01
      name: Region loss tabletop
      type: tabletop
      planned_date: "2027-03-10"
      owner: orders-service-owner
      facilitator: continuity-coordinator
      participants:
        - orders-oncall
        - platform-sre
        - database-owner
        - business-owner
      objectives:
        - validate_activation_decision
        - validate_business_workaround
        - validate_stakeholder_communications
      status: planned
      evidence_location: continuity/evidence/EX-ORDERS-2027-01
    - id: EX-ORDERS-2027-02
      name: Database restore test
      type: technical_recovery
      planned_date: "2027-05-12"
      owner: database-owner
      status: planned
      success_criteria:
        rto_minutes_max: 60
        rpo_minutes_max: 5
        data_integrity_check: passed
  action_tracking:
    system_of_record: operations-risk-register
    review_owner: continuity-coordinator
~~~

Record sau diễn tập có thể lưu:

~~~yaml
exercise_result:
  exercise_id: EX-ORDERS-2027-02
  executed_at: "2027-05-12T09:00:00+07:00"
  facilitator: continuity-coordinator
  outcome: needs_improvement
  measured:
    actual_rto_minutes: 70
    actual_rpo_minutes: 3
    data_integrity_check: passed
  findings:
    - id: FIND-104
      severity: high
      description: "Restore exceeded approved RTO by 10 minutes"
      action: "Optimize recovery provisioning and repeat restore test"
      owner: database-owner
      due_date: "2027-06-15"
      status: open
  plan_update_required: true
  next_validation: "2027-06-20"
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của mọi công cụ. Tên trường, trạng thái và ngày tháng cần được chuẩn hóa trong hệ thống quản lý thực tế. Record phải liên kết với evidence gốc và action register; không lưu dữ liệu nhạy cảm hoặc credential trong YAML.

## Quản lý thay đổi kế hoạch và ngoại lệ

Có những phần không thể cập nhật ngay, ví dụ vendor chưa cung cấp kênh hỗ trợ mới hoặc recovery environment cần ngân sách. Khi đó:

- Ghi rõ nội dung chưa đáp ứng và ảnh hưởng.
- Chỉ định owner có quyền xử lý.
- Đặt deadline và mốc review.
- Xác định workaround hoặc biện pháp bù trừ.
- Ghi người có thẩm quyền chấp nhận rủi ro.
- Giới hạn thời gian hiệu lực của ngoại lệ.
- Đưa ngoại lệ vào ORR và risk register.

Không thay đổi RTO/RPO chỉ để làm kết quả diễn tập có vẻ đạt. Mục tiêu phục hồi phải do business/data owner phê duyệt dựa trên impact. Nếu mục tiêu không khả thi, cần điều chỉnh năng lực kỹ thuật hoặc chính thức chấp nhận mức rủi ro khác với bằng chứng và quyết định phù hợp.

Khi thay đổi một phần kế hoạch, kiểm tra tác động đến tài liệu liên quan. Ví dụ đổi primary region có thể ảnh hưởng network runbook, DNS, certificate, data residency, vendor endpoint và business communication. Cập nhật một trang mà không rà soát các phụ thuộc có thể tạo ra kế hoạch mâu thuẫn.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Danh mục BCP/DRP/incident/recovery plan có owner và phạm vi rõ.
- Mỗi kế hoạch có version, trạng thái, ngày review gần nhất và ngày review tiếp theo.
- Lịch diễn tập dựa trên criticality, RTO/RPO, dependency và risk.
- Lịch có exercise owner, facilitator, participant, mục tiêu, scenario và evidence location.
- Có trigger ngoài lịch khi kiến trúc, vendor, ownership, RTO/RPO hoặc nhân sự thay đổi.
- Vai trò service owner, business owner, recovery owner, coordinator và document approver được phân công.
- RACI xác định người accountable cho nội dung và hoạt động diễn tập.
- Contact, roster, vendor channel và emergency communication đã được kiểm tra.
- Kết quả tabletop, restore, failover hoặc integrated exercise có timestamp và evidence.
- RTO/RPO thực tế được so sánh với mục tiêu đã phê duyệt.
- Finding có severity, action, owner, due date và verification evidence.
- Thay đổi kế hoạch có review, approval, version history và thông báo người dùng.
- Bản kế hoạch đang hiệu lực và bản dự phòng có thể truy cập trong tình huống hệ thống chính không dùng được.
- Action item critical/high có cơ chế escalation và risk acceptance rõ.
- Bài diễn tập live có change approval, safety boundary, stop condition và rollback/recovery path.
- Có chỉ số theo dõi coverage, overdue review, test success, action closure và finding lặp lại.

Nếu lịch diễn tập không có owner, kế hoạch không có ngày review, hoặc finding không dẫn đến cập nhật và xác minh lại, tổ chức chưa chứng minh được năng lực duy trì continuity. ORR cần ghi rõ khoảng trống, service bị ảnh hưởng, người chịu trách nhiệm và điều kiện phải hoàn tất trước khi bàn giao.

## Những sai lầm thường gặp

- **Lập lịch chỉ để đủ số lượng:** bài tập không có mục tiêu hoặc không thu evidence.
- **Dùng một chu kỳ cho mọi service:** không phản ánh criticality và recovery complexity.
- **Chỉ diễn tập tabletop:** không biết restore/failover có thực sự hoạt động.
- **Chỉ kiểm thử kỹ thuật:** bỏ sót business workaround, communication và decision authority.
- **Không có trigger ngoài lịch:** kế hoạch lỗi thời sau thay đổi lớn.
- **Không chỉ định document owner:** mọi người nghĩ người khác sẽ cập nhật.
- **Owner không có reviewer:** sai sót trong plan không được phát hiện.
- **Không kiểm tra contact:** số điện thoại, roster hoặc vendor escalation đã hết hiệu lực.
- **Đóng finding khi sửa tài liệu:** chưa chứng minh năng lực thực tế đã được cải thiện.
- **Đổi RTO/RPO để hợp thức hóa kết quả:** che giấu khoảng cách giữa yêu cầu kinh doanh và năng lực phục hồi.
- **Diễn tập live không có safety gate:** bài kiểm tra trở thành incident thật.
- **Không lưu bản offline hoặc backup:** kế hoạch không truy cập được khi hệ thống chính gặp sự cố.
- **Không theo dõi action quá hạn:** cùng một finding xuất hiện qua nhiều chu kỳ.
- **Không thông báo bản mới:** người trực tiếp tục dùng runbook cũ.

## Duy trì chương trình liên tục dịch vụ sau go-live

Service owner chịu trách nhiệm về khả năng phục hồi của service; business owner duy trì yêu cầu liên tục và workaround; recovery/technical owner duy trì các bước restore/failover; continuity coordinator quản lý calendar, exercise records và action register; document owner kiểm soát version và approval; SRE/operations tổ chức diễn tập kỹ thuật; security, vendor và communications owner duy trì phần trách nhiệm chuyên môn.

Sau mỗi bài diễn tập, incident hoặc thay đổi lớn, quyết định rõ kế hoạch nào cần cập nhật, ai thực hiện, ai review và khi nào phải kiểm chứng lại. Định kỳ rà soát lịch tổng thể, service mới, dependency dùng chung, contact, RTO/RPO và action tồn đọng. Khi owner hoặc team thay đổi, chuyển cả trách nhiệm cập nhật kế hoạch và tổ chức bài tập tiếp theo; không chỉ chuyển file tài liệu.

Duy trì lịch diễn tập cùng trách nhiệm cập nhật phương án giúp kế hoạch liên tục dịch vụ luôn phản ánh kiến trúc, con người và dependency hiện tại. Khi lịch dựa trên rủi ro, mỗi bài có mục tiêu và evidence, mỗi kế hoạch có owner và chu kỳ review, còn finding được chuyển thành action đã xác minh, tổ chức có cơ sở để chứng minh năng lực duy trì và phục hồi dịch vụ trong Operational Readiness Review.
