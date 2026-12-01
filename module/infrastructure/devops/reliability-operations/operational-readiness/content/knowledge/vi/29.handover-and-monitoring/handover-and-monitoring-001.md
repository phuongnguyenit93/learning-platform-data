# Xác định phạm vi trách nhiệm được chuyển giao giữa các nhóm

Một dịch vụ có thể được xây dựng bởi một nhóm, triển khai bởi nhóm nền tảng, vận hành bởi đội SRE và hỗ trợ người dùng bởi service desk. Khi dịch vụ chuyển từ dự án sang production, hoặc khi một phần hoạt động được chuyển sang nhóm khác, cần xác định rõ ai chịu trách nhiệm cho từng công việc. Nếu chỉ gửi runbook và thông báo “đã bàn giao”, những việc như nhận alert, phê duyệt thay đổi, quản lý quyền truy cập, liên hệ nhà cung cấp hoặc khôi phục dữ liệu có thể không có người nhận.

**Handover** là quá trình chuyển giao có kiểm soát một phạm vi công việc, quyền thực hiện, thông tin và nghĩa vụ vận hành từ nhóm bàn giao sang nhóm tiếp nhận. Handover không tự động chuyển mọi trách nhiệm về chất lượng, kiến trúc, rủi ro nghiệp vụ hoặc quyết định sản phẩm. Những trách nhiệm được giữ lại, chuyển giao hoặc chia sẻ phải được ghi rõ để không tạo khoảng trống hoặc hai nhóm cùng nghĩ nhóm kia đang xử lý.

Trong Operational Readiness, việc xác định phạm vi bàn giao cần làm rõ dịch vụ nào được chuyển, hoạt động nào nằm trong phạm vi, quyền và công cụ nào đi kèm, điều kiện chấp nhận, đầu mối escalation và trách nhiệm còn giữ lại. Operational Readiness Review (ORR) cần có bằng chứng rằng nhóm nhận đã hiểu, có năng lực và đã chấp nhận phạm vi cụ thể.

## 1. Mục tiêu của việc xác định phạm vi bàn giao

Một handover tốt cần trả lời:

1. Chính xác thành phần, môi trường và hoạt động nào được chuyển giao?
2. Nhóm bàn giao tiếp tục chịu trách nhiệm về những nội dung nào?
3. Nhóm tiếp nhận có quyền và năng lực thực hiện những công việc nào?
4. Những công việc nào cần hai nhóm phối hợp hoặc phê duyệt?
5. Ai chịu trách nhiệm khi sự cố đi qua ranh giới giữa các nhóm?
6. Tài liệu, công cụ, quyền truy cập và dữ liệu vận hành nào phải được bàn giao?
7. Điều kiện nào chứng minh nhóm nhận đã sẵn sàng?
8. Khi nào trách nhiệm chuyển giao có hiệu lực và ai xác nhận?
9. Trong giai đoạn chuyển tiếp, escalation và hỗ trợ từ nhóm cũ được tổ chức ra sao?
10. Cách xử lý thay đổi phạm vi hoặc tranh chấp trách nhiệm sau bàn giao là gì?

Kết quả không chỉ là một danh sách tên nhóm. Cần có service boundary, responsibility matrix, acceptance record, contact route, knowledge transfer evidence và ngày hiệu lực.

## 2. Phân biệt service ownership và operational responsibility

Một dịch vụ thường có nhiều loại trách nhiệm:

- **Service ownership:** chịu trách nhiệm tổng thể về mục tiêu, chất lượng, rủi ro và vòng đời dịch vụ.
- **Product/business ownership:** quyết định giá trị, ưu tiên chức năng và mức tác động nghiệp vụ có thể chấp nhận.
- **Engineering ownership:** thiết kế, phát triển, sửa lỗi và duy trì tính đúng đắn của phần mềm.
- **Platform/infrastructure ownership:** cung cấp và vận hành hạ tầng, runtime, network hoặc nền tảng dùng chung.
- **Operational responsibility:** giám sát, nhận cảnh báo, xử lý sự cố, thực hiện runbook và duy trì hoạt động thường nhật.
- **Data ownership:** chịu trách nhiệm về ý nghĩa, chất lượng, quyền sử dụng và vòng đời dữ liệu.
- **Security responsibility:** kiểm soát truy cập, xử lý sự kiện bảo mật và đáp ứng yêu cầu an toàn.

Các vai trò có thể nằm trong cùng một nhóm ở tổ chức nhỏ hoặc được phân chia ở tổ chức lớn. Điều quan trọng là không mặc định chuyển operational responsibility đồng nghĩa với chuyển service ownership hoặc quyền quyết định nghiệp vụ.

Ví dụ, SRE có thể nhận trực, giám sát và điều phối incident; nhóm phát triển vẫn sở hữu code, sửa defect và đánh giá thay đổi logic. Service Owner vẫn chịu trách nhiệm về SLO và risk acceptance theo thẩm quyền.

## 3. Xác định đối tượng và ranh giới bàn giao

Trước khi phân công, xác định chính xác đối tượng được bàn giao:

- Tên service và service tier.
- Môi trường: production, staging, DR hoặc sandbox.
- Region, cluster, namespace, account và tenant.
- API, worker, job, queue và integration.
- Database, schema, storage và data pipeline.
- Dashboard, alert, log, trace và monitoring rule.
- Runbook, automation và deployment pipeline.
- Secret, certificate, service account và quyền quản trị.
- Lịch trực, support route và hợp đồng nhà cung cấp.
- Các hoạt động vận hành theo ngày, tuần, tháng hoặc sự kiện.

Ranh giới cần thể hiện cả những gì **nằm trong phạm vi (in scope)** và những gì **ngoài phạm vi (out of scope)**. Ví dụ, đội vận hành có thể chịu trách nhiệm restart worker theo runbook nhưng không được tự ý thay đổi business rule hoặc chạy migration phá hủy.

Không dùng các cụm mơ hồ như “toàn bộ hệ thống” nếu không có danh mục thành phần. Với dependency dùng chung, nêu rõ nhóm nào vận hành nền tảng và nhóm nào chịu trách nhiệm cấu hình/tích hợp của dịch vụ.

## 4. Phân loại trách nhiệm theo hoạt động

Nên chia phạm vi thành các miền công việc để không bỏ sót:

| Miền | Ví dụ hoạt động cần phân công |
|---|---|
| Service operation | Theo dõi health, xử lý request lỗi, kiểm tra trạng thái |
| Incident management | Nhận page, phân loại, điều phối, cập nhật và khôi phục |
| Problem management | Phân tích nguyên nhân gốc và theo dõi corrective action |
| Change/release | Lập lịch, phê duyệt, triển khai, rollback và xác minh |
| Capacity/performance | Theo dõi tải, quota, saturation và forecast |
| Data operations | Backup, restore, reconciliation, retention và data correction |
| Security/access | Access review, credential rotation, security incident |
| Observability | Dashboard, alert rule, log/trace pipeline và telemetry quality |
| Vendor/dependency | Mở case, escalation, theo dõi SLA và phối hợp thay đổi |
| Continuity/DR | Failover, recovery exercise và kiểm tra RTO/RPO |
| Customer support | Tiếp nhận yêu cầu, thông báo và xử lý ticket |
| Governance | SLO review, risk acceptance, audit evidence và service review |

Mỗi hoạt động phải có một đầu mối chịu trách nhiệm cuối cùng. Có thể có nhiều nhóm thực hiện các bước khác nhau, nhưng không để một hoạt động quan trọng chỉ được ghi là “shared” mà không có người điều phối.

## 5. Xác định trách nhiệm được chuyển, giữ lại và chia sẻ

Một ma trận bàn giao nên phân biệt ba trạng thái:

- **Transferred:** nhóm nhận chịu trách nhiệm chính từ thời điểm hiệu lực đã xác định.
- **Retained:** nhóm bàn giao hoặc một owner khác tiếp tục chịu trách nhiệm.
- **Shared / coordinated:** hai hoặc nhiều nhóm có phần việc liên quan; cần chỉ rõ điểm giao và người điều phối.

Ví dụ:

| Hoạt động | Trước bàn giao | Sau bàn giao | Trạng thái |
|---|---|---|---|
| Nhận alert và page | Nhóm phát triển | SRE/on-call | Transferred |
| Sửa lỗi code | Nhóm phát triển | Nhóm phát triển | Retained |
| Restart worker theo runbook | Nhóm phát triển | SRE/on-call | Transferred |
| Thay đổi business rule | Product + engineering | Product + engineering | Retained |
| Phê duyệt production change | Service Owner/Change Approver | Theo change policy | Retained hoặc shared theo policy |
| Điều tra incident liên quan database | App team + DBA | SRE điều phối, DBA xử lý database, app team phân tích code | Shared |
| SLO và risk acceptance | Service Owner | Service Owner | Retained |
| Cập nhật runbook | App team | SRE vận hành, app team review kỹ thuật | Shared |

Bảng chỉ là ví dụ. Mỗi tổ chức phải điều chỉnh theo mô hình vận hành và quyền thực tế.

## 6. Dùng RACI để làm rõ vai trò

RACI là cách mô tả vai trò trong từng hoạt động:

- **R — Responsible:** người/nhóm trực tiếp thực hiện.
- **A — Accountable:** người chịu trách nhiệm cuối cùng cho kết quả; nên có một A rõ ràng cho mỗi hoạt động.
- **C — Consulted:** nhóm cần được tham vấn trước hoặc trong khi thực hiện.
- **I — Informed:** nhóm cần được thông báo về kết quả hoặc thay đổi.

Ví dụ RACI cho một số hoạt động sau bàn giao:

| Hoạt động | Service Owner | SRE/Operations | Engineering | Security | Data/DBA |
|---|---|---|---|---|---|
| Nhận alert và triage | I | A/R | C | C khi liên quan | C khi liên quan |
| Sửa lỗi ứng dụng | I | C | A/R | C nếu security | C nếu data |
| Thực hiện restore database | A theo policy | R hoặc điều phối | C | C | R |
| Phê duyệt risk nghiệp vụ | A | C | C | C | C |
| Access review | A theo policy | R | C | R/C | C |
| Cập nhật runbook vận hành | A | R | R/C | C | C |

RACI cần được đọc cùng quy trình và quyền hạn. RACI không tự cấp quyền production hoặc thay thế approval workflow. Nếu có nhiều nhóm Responsible, vẫn cần nêu ai điều phối và ai xác nhận hoàn tất.

## 7. Xác định ranh giới quyết định và quyền thực hiện

Trách nhiệm chỉ thực tế khi đi kèm quyền phù hợp. Với mỗi hoạt động, xác định:

- Ai được xem metric, log, trace và dữ liệu vận hành?
- Ai được restart, scale, drain hoặc chuyển traffic?
- Ai được thay đổi cấu hình và feature flag?
- Ai được triển khai hoặc rollback release?
- Ai được truy cập database và thực hiện restore?
- Ai được rotate secret/certificate?
- Ai được mở vendor case hoặc trao đổi evidence?
- Ai phê duyệt thao tác có rủi ro cao?
- Ai có quyền kích hoạt incident, DR hoặc emergency change?

Phân quyền theo least privilege và separation of duties. Nhóm nhận cần đủ quyền để thực hiện nhiệm vụ đã nhận; không cấp quyền rộng chỉ để giải quyết sự bất tiện của quy trình.

Nếu một hành động cần approval từ nhóm khác, ghi rõ approver, kênh yêu cầu, thời gian phản hồi và cách xử lý khi approver không sẵn sàng.

## 8. Xác định điểm giao giữa các nhóm

Nhiều vấn đề xảy ra tại ranh giới trách nhiệm:

- SRE phát hiện latency tăng nhưng chỉ app team có thể sửa query.
- App team thấy timeout nhưng network team quản lý routing.
- DBA khôi phục database nhưng app team phải xác minh business invariant.
- Security cô lập credential nhưng service owner quyết định mức dịch vụ degraded.
- Vendor xác nhận outage nhưng nhóm nội bộ chịu trách nhiệm customer communication.

Với mỗi interface, ghi:

- Trigger hoặc điều kiện chuyển việc.
- Thông tin phải cung cấp khi chuyển.
- Nhóm nhận và thời hạn acknowledge.
- Nhóm điều phối khi nhiều dependency cùng lỗi.
- Người quyết định hành động có tác động rộng.
- Điều kiện đóng hoặc chuyển lại cho nhóm khác.
- Nơi ghi nhận trạng thái và evidence.

Không để incident bị chuyển qua lại chỉ vì mỗi nhóm cho rằng nguyên nhân nằm ngoài phạm vi của mình. Cần một incident coordinator hoặc Service Owner chịu trách nhiệm giữ bức tranh tổng thể.

## 9. Phân định trách nhiệm trong incident management

Handover cần làm rõ ai thực hiện từng giai đoạn incident:

1. Detection: ai sở hữu alert và phát hiện sự kiện?
2. Acknowledgement: ai nhận page và xác nhận?
3. Triage: ai phân loại severity và đánh giá blast radius?
4. Coordination: ai giữ vai trò Incident Commander?
5. Investigation: nhóm nào phân tích từng dependency?
6. Mitigation: ai có quyền thực hiện hành động giảm tác động?
7. Recovery: ai xác minh dịch vụ và dữ liệu đã phục hồi?
8. Communication: ai cập nhật khách hàng, business và support?
9. Closure: ai xác nhận incident kết thúc?
10. Follow-up: ai sở hữu problem record và corrective action?

SRE có thể điều phối incident trong khi engineering, DBA và security chịu trách nhiệm xử lý chuyên môn. Vai trò Incident Commander không nhất thiết là người trực tiếp chạy lệnh.

## 10. Phân định change và release responsibility

Sau bàn giao, cần làm rõ:

- Ai đăng ký change và xác định scope?
- Ai đánh giá risk và dependency?
- Ai phê duyệt theo change policy?
- Ai chuẩn bị artifact và release notes?
- Ai thực hiện deployment?
- Ai theo dõi observation window?
- Ai quyết định rollback?
- Ai cập nhật service inventory và runbook?
- Ai thông báo kết quả và đóng change?

Một mô hình phổ biến là engineering sở hữu code và release artifact, platform/operations cung cấp deployment mechanism và giám sát, còn Service Owner hoặc approver chịu trách nhiệm quyết định theo policy. Tuy nhiên, không có mô hình chung phù hợp mọi tổ chức; cần ghi rõ mô hình đã thống nhất.

## 11. Phân định trách nhiệm dữ liệu

Dữ liệu thường đi qua nhiều hệ thống và nhiều nhóm. Bàn giao cần xác định:

- Data Owner chịu trách nhiệm về ý nghĩa, quyền sử dụng và chất lượng dữ liệu.
- DBA/Data Platform chịu trách nhiệm vận hành engine, backup và restore theo phạm vi.
- Engineering chịu trách nhiệm logic ghi/đọc và schema migration.
- Operations chịu trách nhiệm theo dõi job, pipeline và alert được giao.
- Security/Privacy xác định yêu cầu bảo vệ, retention và xử lý sự cố dữ liệu.
- Business Owner xác nhận reconciliation và tính đúng đắn nghiệp vụ.

Ví dụ, SRE có thể khởi chạy quy trình restore đã được phê duyệt nhưng không tự quyết định xóa hoặc sửa dữ liệu nghiệp vụ. Data Owner/Business Owner cần xác nhận tính hợp lệ của dữ liệu sau phục hồi.

## 12. Phân định security và access responsibility

Không để việc chuyển giao làm mất owner của security control:

- Ai phê duyệt quyền production?
- Ai cấp, thu hồi và review quyền?
- Ai quản lý secret, certificate và key?
- Ai xử lý security alert?
- Ai quyết định cô lập workload hoặc credential?
- Ai làm việc với SOC và incident response?
- Ai giữ evidence phục vụ audit?
- Ai chịu trách nhiệm thông báo theo quy định?

Nhóm tiếp nhận có thể vận hành access workflow nhưng Security/IAM vẫn giữ quyền kiểm soát policy. Cần xác định trách nhiệm cho break-glass access, thời hạn quyền khẩn cấp và audit sau sử dụng.

## 13. Phạm vi monitoring sau bàn giao

Monitoring là một phần của trách nhiệm vận hành, nhưng cần xác định ai sở hữu từng lớp:

- Service-level SLI/SLO và business metrics.
- Infrastructure metrics và platform health.
- Log/trace instrumentation trong ứng dụng.
- Alert rule, routing và escalation.
- Dashboard và quyền truy cập.
- Telemetry pipeline và retention.
- Synthetic check và end-to-end probe.
- Alert tuning, suppression và review.

Một nhóm có thể vận hành monitoring platform nhưng service team vẫn chịu trách nhiệm định nghĩa metric có ý nghĩa nghiệp vụ. Handover cần ghi ai tạo rule, ai duyệt threshold, ai nhận page và ai điều tra khi telemetry bị mất.

Không coi dashboard tồn tại là bằng chứng monitoring đã được bàn giao. Cần kiểm tra alert route, owner, notification và quy trình xử lý.

## 14. Danh mục tài liệu và tài sản cần chuyển giao

Tài liệu bàn giao cần đủ để nhóm nhận vận hành mà không phụ thuộc hoàn toàn vào trí nhớ của nhóm cũ.

Danh mục thường gồm:

- Service overview và architecture diagram.
- Dependency map và data flow.
- Service catalog, owner và support tier.
- SLI/SLO, error budget và alert catalog.
- Runbook, playbook và troubleshooting guide.
- Incident history và known error.
- Deployment/change/rollback procedure.
- Backup/restore và DR plan.
- Capacity, quota và performance baseline.
- Security controls, access model và threat considerations.
- Vendor contract reference, support tier và contact route.
- On-call roster, escalation tree và communication plan.
- Dashboard, log query, trace view và synthetic check.
- Risk register, limitation và exception đang mở.
- Lịch bảo trì, batch và các operational calendar.

Mỗi tài liệu cần owner, version, ngày review và nơi lưu chính thức. Không bàn giao bản sao rời rạc mà không chỉ ra nguồn chuẩn.

## 15. Bàn giao quyền truy cập và công cụ

Nhóm nhận cần xác minh có thể truy cập:

- Monitoring, alerting và incident management.
- Production console và deployment system theo role.
- Log, trace, metric và audit event.
- Runbook/documentation repository.
- Secret manager và certificate workflow theo quyền.
- Backup/restore console hoặc quy trình yêu cầu.
- Change management và service catalog.
- Vendor portal và support case.
- Contact directory và paging system.

Kiểm tra quyền bằng tài khoản và role thực tế. Không dùng credential cá nhân của người bàn giao để chứng minh nhóm nhận đã sẵn sàng.

Sau khi chuyển giao, thu hồi quyền tạm thời không còn cần thiết của nhóm dự án theo access policy. Nếu nhóm cũ vẫn cần hỗ trợ trong hypercare, cấp quyền có phạm vi và thời hạn rõ ràng.

## 16. Knowledge transfer và xác minh năng lực

Knowledge transfer có thể gồm:

- Architecture walkthrough.
- Demo dashboard và alert.
- Runbook walkthrough.
- Incident simulation hoặc tabletop.
- Deployment/rollback rehearsal.
- Backup/restore walkthrough.
- Review dependency và vendor escalation.
- Giải thích known issues và workaround.

Chỉ tổ chức buổi trình bày không chứng minh nhóm nhận có thể thực hiện. Nên yêu cầu người nhận thực hiện một số thao tác đại diện hoặc diễn giải lại quyết định quan trọng.

Ví dụ, nhóm nhận cần chứng minh có thể tìm alert, xác định service owner, mở runbook, kiểm tra health, gọi đúng dependency owner và ghi nhận incident. Với thao tác rủi ro cao, chỉ walkthrough hoặc simulation trong môi trường an toàn; không thử trực tiếp trên production nếu chưa có change approval.

## 17. Điều kiện chấp nhận bàn giao

Acceptance criteria phải được thống nhất trước khi chuyển trách nhiệm. Có thể bao gồm:

- Scope và responsibility matrix đã được phê duyệt.
- Service inventory và dependency map chính xác.
- Owner và escalation route đã được chỉ định.
- On-call coverage phù hợp service tier.
- Nhóm nhận có quyền truy cập tối thiểu cần thiết.
- Runbook và dashboard có thể sử dụng.
- Alert route và paging đã được kiểm thử.
- Backup/restore và recovery process có bằng chứng phù hợp.
- Known issue, defect và risk được công khai.
- Nhóm nhận hoàn tất knowledge transfer.
- Nhóm nhận xác nhận có thể thực hiện nhiệm vụ được chuyển.
- Handover record có ngày hiệu lực và người chấp nhận.

Không chấp nhận bàn giao chỉ vì tài liệu đã được gửi. Nếu còn gap, cần quyết định rõ: hoàn tất trước khi nhận, nhận có điều kiện với mitigation và deadline, hay từ chối/chuyển lịch.

## 18. Phân biệt readiness acceptance và operational ownership transfer

Hai quyết định này có thể diễn ra ở thời điểm khác nhau:

- **Readiness acceptance:** nhóm nhận xác nhận dịch vụ và tài liệu đáp ứng tiêu chí để tiếp nhận.
- **Operational ownership transfer:** trách nhiệm vận hành chuyển sang nhóm nhận từ một thời điểm hiệu lực.

Có thể hoàn tất readiness acceptance trước ngày go-live nhưng ownership chỉ chuyển sau khi release ổn định. Ngược lại, một tổ chức có thể tiếp nhận ownership trước rồi duy trì hypercare với hỗ trợ của nhóm cũ.

Hồ sơ phải nêu rõ thời điểm và điều kiện hiệu lực. Tránh trạng thái “đã bàn giao một phần” mà không nói phần nào đã chuyển và phần nào còn giữ.

## 19. Tổ chức giai đoạn chuyển tiếp (transition/hypercare)

Với dịch vụ mới hoặc thay đổi lớn, nên có giai đoạn chuyển tiếp để nhóm nhận tăng dần mức tự chủ:

1. Nhóm bàn giao demo và hướng dẫn.
2. Nhóm nhận shadow hoạt động và quan sát incident.
3. Nhóm nhận thực hiện dưới sự giám sát của nhóm cũ.
4. Nhóm nhận làm primary; nhóm cũ ở vai trò escalation.
5. Hai bên đánh giá tiêu chí ổn định.
6. Chuyển sang vận hành thường nhật.

Giai đoạn này cần:

- Thời gian bắt đầu/kết thúc.
- Nhiệm vụ nào đã chuyển.
- Nhóm cũ còn hỗ trợ những gì.
- Thời gian phản hồi của nhóm hỗ trợ.
- Điều kiện gọi lại specialist.
- Cách xử lý incident trong giai đoạn này.
- Exit criteria và người quyết định kết thúc hypercare.

Không để hypercare kéo dài vô hạn. Nếu tiêu chí chưa đạt, gia hạn có quyết định, owner và kế hoạch khắc phục.

## 20. Quản lý trách nhiệm còn giữ lại của nhóm bàn giao

Nhóm cũ có thể tiếp tục giữ:

- Sửa defect trong code do nhóm sở hữu.
- Thực hiện thay đổi kiến trúc hoặc business logic.
- Hỗ trợ incident có nguyên nhân trong phần code/dependency họ quản lý.
- Cung cấp kiến thức chuyên sâu và lịch sử thiết kế.
- Xử lý action item còn mở.
- Hỗ trợ audit hoặc giải thích quyết định trước đây.

Các trách nhiệm retained cần có thời hạn hoặc trigger review nếu chỉ mang tính chuyển tiếp. Nếu nhóm cũ tiếp tục sở hữu code lâu dài, cần ghi rõ support model và thời gian phản hồi.

Không mặc định nhóm nhận có thể sửa mọi vấn đề chỉ vì đã nhận trực. Cũng không để nhóm cũ giữ quyền can thiệp không giới hạn sau khi ownership đã chuyển.

## 21. Xử lý tranh chấp hoặc việc nằm ngoài phạm vi

Khi có yêu cầu không rõ owner:

1. Ghi nhận incident/request và tác động hiện tại.
2. Xác định thành phần, workflow và responsibility boundary liên quan.
3. Dùng matrix và service catalog để tìm accountable owner.
4. Nếu ranh giới chưa rõ, Service Owner hoặc incident coordinator giữ trách nhiệm điều phối tạm thời.
5. Các nhóm liên quan phối hợp containment để bảo vệ dịch vụ.
6. Sau khi ổn định, cập nhật responsibility matrix và runbook.

Không trì hoãn containment chỉ vì đang tranh luận team nào phải chịu trách nhiệm. Trách nhiệm điều phối tạm thời phải được xác định trước để không có sự cố bị bỏ mặc.

## 22. Quản lý thay đổi phạm vi sau bàn giao

Phạm vi bàn giao có thể thay đổi khi:

- Thêm service, region, tenant hoặc dependency.
- Chuyển workload sang nền tảng khác.
- Thay đổi service tier hoặc support hours.
- Tổ chức lại team hoặc on-call rotation.
- Thêm vendor hoặc thay hợp đồng.
- Chuyển thêm quyền production.
- Thay đổi SLO, RTO, RPO hoặc compliance obligation.
- Tách/ghép service hoặc thay đổi data ownership.

Mọi thay đổi trọng yếu cần review lại RACI, contact matrix, access, runbook và acceptance. Không để trách nhiệm mới phát sinh tự động rơi vào nhóm nhận chỉ vì nhóm đó đang trực.

## 23. Mẫu responsibility handover matrix

Một ma trận có thể sử dụng cấu trúc:

~~~yaml
handover:
  service: checkout-service
  effective_at: "2026-12-15T00:00:00Z"
  from_team: application-delivery
  to_team: sre-operations
  scope:
    included:
      - production-alert-triage
      - routine-runbook-execution
      - deployment-observation
    excluded:
      - business-rule-changes
      - application-code-maintenance
      - risk-acceptance
  responsibilities:
    - activity: acknowledge-and-triage-alert
      state: transferred
      accountable: sre-operations
      responsible: sre-oncall
    - activity: fix-application-defect
      state: retained
      accountable: application-engineering
      responsible: application-team
    - activity: database-restore
      state: shared
      accountable: service-owner
      responsible: database-oncall
      consulted:
        - sre-operations
        - data-owner
  transition:
    start: "2026-12-08T00:00:00Z"
    end: "2026-12-15T00:00:00Z"
    support_from_team: application-delivery
    exit_criteria: "SRE completes supervised on-call and runbook rehearsal"
  acceptance:
    receiving_owner: sre-manager
    service_owner: checkout-service-owner
    status: accepted-with-conditions
    open_actions:
      - ACT-OPS-102
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Thay tên team, thời gian, nhiệm vụ và trạng thái bằng dữ liệu đã được hai bên thống nhất. Mỗi activity cần có accountable owner và tiêu chí chấp nhận tương ứng.

## 24. Ví dụ: chuyển vận hành ứng dụng từ dự án sang SRE

Nhóm delivery hoàn tất một API xử lý đơn hàng. SRE nhận trách nhiệm trực và vận hành thường nhật; delivery team tiếp tục sở hữu code và sửa lỗi.

Phạm vi chuyển:

- Nhận alert, triage và điều phối incident.
- Theo dõi SLI/SLO và dashboard.
- Thực hiện restart/scale theo runbook đã duyệt.
- Quan sát deployment và kích hoạt escalation khi cần.
- Quản lý lịch trực và service operation record.

Phạm vi giữ lại:

- Sửa lỗi logic và code.
- Phê duyệt thay đổi business rule.
- Thiết kế schema và migration.
- Quyết định product priority.

Trách nhiệm phối hợp:

- SRE là incident coordinator.
- Delivery team điều tra lỗi ứng dụng.
- DBA xử lý database.
- Service Owner quyết định mức tác động và risk acceptance.

Trước ngày hiệu lực, SRE thực hiện supervised on-call, test paging, walkthrough runbook và kiểm tra quyền truy cập. Delivery team duy trì escalation support trong hai tuần đầu theo lịch đã xác nhận. Handover chỉ được đóng khi các acceptance criteria đạt và action còn lại có owner.

## 25. Ví dụ: chuyển trách nhiệm backup/restore

Một nhóm database platform vận hành công cụ backup, SRE nhận trách nhiệm theo dõi backup job và khởi tạo quy trình restore, còn Data Owner xác nhận dữ liệu phục hồi đúng nghiệp vụ.

Phân chia:

- Database Platform: backup infrastructure, retention, restore mechanism và engine-level validation.
- SRE: theo dõi job, nhận alert, mở incident và điều phối restore theo approval.
- Engineering: xác minh application compatibility và migration state.
- Data Owner/Business Owner: xác nhận dữ liệu, reconciliation và chấp nhận trạng thái nghiệp vụ.
- Security: xác nhận quyền truy cập, encryption key và audit.

Nếu chỉ chuyển runbook restore mà không xác định ai có quyền phê duyệt, ai cấp key và ai xác minh dữ liệu, trách nhiệm thực tế vẫn chưa được chuyển giao đầy đủ.

## 26. Theo dõi chất lượng handover

Sau bàn giao, có thể theo dõi:

- Tỷ lệ acceptance criteria hoàn tất đúng hạn.
- Số lần incident bị chuyển sai team.
- Thời gian từ page tới đúng owner.
- Số lần thiếu quyền hoặc thiếu tài liệu cản trở xử lý.
- Số action item chuyển tiếp còn mở.
- Số incident phải gọi lại nhóm cũ.
- Tỷ lệ runbook được nhóm nhận thực hiện thành công.
- Số khoảng trống coverage hoặc dependency contact.
- Thời gian hoàn tất hypercare.
- Số lần responsibility matrix phải sửa do scope không rõ.

Chỉ số cần được dùng để cải thiện quy trình, không nhằm đổ lỗi cho nhóm nhận hoặc nhóm bàn giao. Nhiều lần chuyển sai team có thể cho thấy boundary chưa rõ hoặc service catalog chưa cập nhật.

## 27. Những lỗi thường gặp khi xác định phạm vi bàn giao

- **Bàn giao tên service thay vì hoạt động:** nhóm nhận không biết phải làm gì.
- **Không ghi in-scope/out-of-scope:** hai nhóm có cách hiểu khác nhau.
- **Đồng nhất trực với ownership:** nhóm nhận bị giao cả quyền quyết định ngoài thẩm quyền.
- **Dùng “shared” không có coordinator:** việc quan trọng không có người chịu trách nhiệm cuối.
- **Chuyển trách nhiệm nhưng không chuyển quyền:** nhóm nhận không thể thực hiện nhiệm vụ.
- **Chỉ gửi tài liệu:** chưa kiểm tra người nhận có thể dùng runbook.
- **Không kiểm tra paging/contact:** alert vẫn đi tới nhóm cũ.
- **Không ghi retained responsibilities:** nhóm cũ ngừng hỗ trợ code hoặc dependency quá sớm.
- **Không xác định effective date:** không rõ thời điểm ai chịu trách nhiệm.
- **Hypercare không có exit criteria:** hỗ trợ chuyển tiếp kéo dài không kiểm soát.
- **Không cập nhật sau thay đổi kiến trúc:** responsibility matrix lỗi thời.
- **Không có owner cho gap:** điều kiện chưa đạt bị bỏ quên.

## 28. Đưa phạm vi bàn giao vào Operational Readiness Review

ORR cần xác nhận phạm vi chuyển giao đầy đủ, có người nhận và có bằng chứng chấp nhận.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Service boundary | Service, component, environment và hoạt động nào nằm trong phạm vi? | Service inventory và scope statement |
| In/out of scope | Việc nào chuyển, giữ lại hoặc không thuộc phạm vi? | Handover scope và responsibility matrix |
| Ownership | Mỗi hoạt động có accountable owner không? | RACI và service ownership record |
| Decision rights | Nhóm nhận có đúng quyền thực hiện và escalation không? | Access matrix và authority record |
| Interfaces | Điểm giao giữa app, platform, data, security và vendor có rõ không? | Dependency map và interface agreement |
| Incident/change | Ai nhận page, điều phối, sửa lỗi, phê duyệt và đóng? | Incident/change RACI và runbook |
| Documentation | Tài liệu và nguồn chuẩn đã được chuyển chưa? | Handover inventory và document links |
| Tool/access | Người nhận truy cập được monitoring, console và vendor portal không? | Access verification và tool test |
| Competency | Nhóm nhận đã thực hành nhiệm vụ đại diện chưa? | Knowledge transfer/rehearsal record |
| Acceptance | Tiêu chí, người nhận và effective date có được xác nhận không? | Handover acceptance record |
| Transition | Hypercare có scope, owner và exit criteria không? | Transition plan và support roster |
| Residual gaps | Gap và retained duties có owner/deadline không? | Action/risk register |

Trước buổi review, Service Owner nên chuẩn bị scope statement, RACI, contact/escalation matrix, access matrix, handover inventory, training/rehearsal evidence, acceptance criteria và transition plan. Nhóm nhận cần xác nhận các nhiệm vụ được chuyển phù hợp với năng lực và quyền thực tế.

Nếu một hoạt động critical chưa có accountable owner hoặc nhóm nhận chưa có quyền/công cụ cần thiết, ORR cần ghi nhận là gap. Việc chuyển giao chỉ có hiệu lực khi điều kiện đã thống nhất được đáp ứng hoặc ngoại lệ được chấp nhận đúng thẩm quyền.

## 29. Checklist xác định phạm vi trách nhiệm được chuyển giao

1. Service, component, environment, region và tenant được xác định rõ.
2. In-scope và out-of-scope được ghi cụ thể.
3. Service ownership được phân biệt với operational responsibility.
4. Trách nhiệm transferred, retained và shared được phân loại.
5. Mỗi hoạt động quan trọng có accountable owner.
6. RACI phản ánh người thực hiện, phê duyệt, tham vấn và nhận thông tin.
7. Decision rights và giới hạn quyền thực hiện được ghi rõ.
8. Điểm giao giữa các nhóm có trigger, handoff data và acknowledgement.
9. Incident, change, data, security, monitoring và vendor duties được phân công.
10. Tài liệu, runbook, dashboard và service inventory có nguồn chuẩn.
11. Quyền truy cập của nhóm nhận đã được kiểm tra.
12. Knowledge transfer có walkthrough hoặc rehearsal phù hợp.
13. Nhóm nhận chứng minh năng lực thực hiện nhiệm vụ đại diện.
14. Acceptance criteria có thể kiểm chứng.
15. Effective date và người xác nhận được ghi nhận.
16. Transition/hypercare có thời hạn, support scope và exit criteria.
17. Retained responsibilities của nhóm bàn giao có owner và thời hạn phù hợp.
18. Gap, risk và action còn mở có owner, deadline và quyết định.
19. Thay đổi scope kích hoạt review lại responsibility matrix.
20. ORR lưu evidence và acceptance record có thể truy vết.

Xác định rõ phạm vi trách nhiệm được chuyển giao giúp các nhóm hiểu ai thực hiện, ai quyết định và ai chịu trách nhiệm khi dịch vụ cần hỗ trợ. Khi ranh giới công việc, quyền hạn, điểm phối hợp và điều kiện chấp nhận được ghi nhận bằng bằng chứng, việc chuyển từ nhóm phát triển sang vận hành trở nên có kiểm soát và dịch vụ có thể được hỗ trợ liên tục sau go-live.
