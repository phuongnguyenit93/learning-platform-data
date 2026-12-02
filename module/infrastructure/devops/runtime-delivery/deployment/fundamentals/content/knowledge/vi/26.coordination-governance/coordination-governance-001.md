# Chủ sở hữu dịch vụ, người phê duyệt và người trực vận hành

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một lần triển khai không chỉ là thao tác cập nhật artifact. Nó là một thay đổi có thể ảnh hưởng đến người dùng, dữ liệu, dependency, chi phí và khả năng vận hành của dịch vụ. Để quyết định đúng, nhóm cần biết ai chịu trách nhiệm về kết quả của dịch vụ, ai có thẩm quyền chấp thuận thay đổi và ai đang trực tiếp theo dõi, xử lý hệ thống khi có tín hiệu bất thường.

Ba vai trò này thường được gọi là **service owner**, **approver** và **on-call**. Chúng có thể thuộc cùng một nhóm nhưng đại diện cho những trách nhiệm khác nhau. Service owner chịu trách nhiệm lâu dài về sức khỏe và vòng đời dịch vụ. Approver xác nhận một thay đổi đáp ứng các điều kiện về rủi ro, kiểm thử, bảo mật và thời điểm phát hành. On-call là người hoặc nhóm nhận cảnh báo, đánh giá tác động và điều phối phản ứng ban đầu khi hệ thống có vấn đề.

Nếu vai trò không rõ, thay đổi có thể được triển khai mà không ai chịu trách nhiệm về hậu quả; approver có thể duyệt một kế hoạch không đủ bằng chứng; hoặc người trực có thể nhận cảnh báo nhưng không biết ai có quyền quyết định rollback. Quản trị triển khai hiệu quả cần gắn quyền quyết định với trách nhiệm, thông tin và khả năng hành động tương ứng.

Sau bài học này, người học có thể:

- Phân biệt trách nhiệm của service owner, change/release approver và on-call.
- Xác định các vai trò kỹ thuật, nghiệp vụ, bảo mật, dữ liệu và nền tảng cần tham gia.
- Dùng RACI hoặc ma trận quyết định để tránh bỏ sót và chồng chéo trách nhiệm.
- Thiết kế approval gate theo mức rủi ro và loại thay đổi.
- Tổ chức lịch trực, escalation, incident command và handover.
- Phân biệt quyền phê duyệt thay đổi với quyền thực thi kỹ thuật.
- Ghi nhận quyết định, bằng chứng và trách nhiệm sau triển khai hoặc sự cố.

## 1. Vì sao cần xác định owner, approver và on-call?

Triển khai tạo ra một chuỗi quyết định: thay đổi có cần phát hành không, artifact nào được dùng, môi trường nào bị tác động, thời điểm nào phù hợp, ai chấp thuận và ai phản ứng nếu kết quả không đạt. Những quyết định này không nhất thiết thuộc về cùng một người.

Ba vai trò giải quyết ba câu hỏi khác nhau:

| Vai trò | Câu hỏi chính | Trách nhiệm cốt lõi |
|---|---|---|
| Service owner | Ai chịu trách nhiệm lâu dài về dịch vụ? | Sức khỏe, SLO, rủi ro, roadmap vận hành và ownership |
| Approver | Ai có thẩm quyền chấp thuận thay đổi cụ thể? | Đánh giá bằng chứng, policy, phạm vi và rủi ro của release |
| On-call | Ai phản ứng khi dịch vụ hoặc release có dấu hiệu bất thường? | Triage, containment, escalation và khôi phục |

Một service owner có thể không trực tiếp phê duyệt mọi deployment. Một approver có thể là người quản lý thay đổi, technical lead hoặc người được ủy quyền theo policy. On-call có thể quyết định hành động giảm thiểu khẩn cấp theo runbook mà không cần chờ một cuộc họp phê duyệt.

Quản trị tốt không có nghĩa là thêm nhiều lớp ký duyệt. Mục tiêu là bảo đảm mỗi quyết định có người chịu trách nhiệm, tiêu chí rõ và con đường escalation khi người có thẩm quyền không sẵn sàng.

## 2. Service owner chịu trách nhiệm điều gì?

Service owner là người hoặc nhóm chịu trách nhiệm cuối cùng về việc một dịch vụ có đáp ứng mục tiêu nghiệp vụ và vận hành hay không. Đây là ownership xuyên suốt vòng đời, không chỉ trong thời điểm triển khai.

Trách nhiệm thường gồm:

- Xác định mục tiêu dịch vụ, người dùng và phạm vi hỗ trợ.
- Duy trì service catalog, dependency map và thông tin liên hệ.
- Định nghĩa hoặc thống nhất SLI, SLO và các chỉ số vận hành.
- Bảo đảm có runbook, dashboard, alert và lịch on-call phù hợp.
- Xác định rủi ro chấp nhận được và các release gate của dịch vụ.
- Bảo đảm thay đổi schema, API và dependency có kế hoạch tương thích.
- Phân bổ nguồn lực cho bảo trì, capacity, bảo mật và reliability.
- Theo dõi incident, action item và nợ kỹ thuật sau sự cố.
- Xác định thời điểm cần dừng phát hành khi error budget hoặc điều kiện vận hành không đạt.
- Bảo đảm có kế hoạch hỗ trợ, khôi phục và kết thúc vòng đời dịch vụ.

Service owner có thể ủy quyền công việc cho technical lead, release manager, SRE hoặc platform team. Tuy nhiên, việc ủy quyền cần ghi rõ phạm vi và không làm mất trách nhiệm tổng thể về kết quả dịch vụ.

## 3. Approver chịu trách nhiệm điều gì?

Approver là cá nhân hoặc nhóm có thẩm quyền chấp thuận một thay đổi cụ thể. Họ xem xét kế hoạch, bằng chứng và policy trước khi cho phép thay đổi tiến đến môi trường hoặc giai đoạn tiếp theo.

Approver cần xác minh:

- Thay đổi có đúng service, environment và release window không.
- Artifact digest, config revision và migration ID có xác định rõ không.
- Test, security scan và compatibility checks có đạt không.
- Rollout strategy và blast radius có phù hợp không.
- Dashboard, health gate, rollback/roll-forward plan có sẵn không.
- Các dependency và nhóm bị ảnh hưởng đã được phối hợp chưa.
- Người thực hiện có quyền và năng lực phù hợp không.
- Có change freeze, maintenance window hoặc policy đặc biệt nào không.

Approver không cần kiểm tra lại từng dòng code nếu đó không phải nhiệm vụ của họ. Họ cần đánh giá bằng chứng phù hợp với mức rủi ro và biết khi nào phải yêu cầu thêm chuyên gia dữ liệu, bảo mật, mạng hoặc nền tảng.

Một approval tốt phải gắn với một kế hoạch cụ thể. Nếu artifact digest, môi trường, migration hoặc phạm vi thay đổi đổi sau khi duyệt, approval cũ cần được đánh giá lại theo policy thay vì mặc định tiếp tục có hiệu lực.

## 4. On-call chịu trách nhiệm điều gì?

On-call là người hoặc nhóm đang ở lượt trực để nhận cảnh báo và phản ứng với vấn đề vận hành. Họ cần hiểu dịch vụ đủ để xác định mức độ ảnh hưởng, thực hiện các bước containment an toàn và gọi đúng người hỗ trợ.

Trách nhiệm thường gồm:

- Theo dõi alert và xác nhận tín hiệu có thật.
- Đánh giá phạm vi người dùng, region, dependency và release liên quan.
- Mở incident hoặc thông báo theo quy trình khi vượt ngưỡng.
- Thực hiện runbook đã được phê duyệt.
- Tạm dừng rollout hoặc giảm traffic nếu có quyền và điều kiện phù hợp.
- Gọi secondary on-call, service owner hoặc chuyên gia liên quan.
- Ghi timeline, quyết định, hành động và kết quả.
- Xác minh dịch vụ ổn định trước khi kết thúc phản ứng.
- Bàn giao đầy đủ cho người tiếp nhận nếu incident kéo dài qua ca trực.

On-call không nên phải tự giải quyết mọi vấn đề. Một mô hình trực tốt có escalation path, người hỗ trợ và quyền ra quyết định rõ. Nếu người trực chỉ nhận trách nhiệm nhưng không có quyền pause rollout, truy cập dashboard hoặc gọi người có thẩm quyền, quy trình sẽ chậm và dễ thất bại.

## 5. Những vai trò liên quan trong một release

Ngoài ba vai trò chính, release có thể cần nhiều nhóm tham gia:

| Vai trò | Đóng góp |
|---|---|
| Product owner | Xác nhận mục tiêu nghiệp vụ, phạm vi và thời điểm ra mắt |
| Technical lead | Đánh giá thiết kế, compatibility và tác động kỹ thuật |
| Developer/release implementer | Chuẩn bị artifact, cấu hình và thực hiện các bước đã duyệt |
| QA/test owner | Xác nhận test plan, kết quả và tiêu chí chấp nhận |
| SRE/operations | Đánh giá SLO, capacity, monitoring và recovery |
| Security owner | Đánh giá thay đổi IAM, secret, network, vulnerability hoặc trust boundary |
| Data owner/DBA | Đánh giá schema migration, data integrity, backup và recovery |
| Platform/network owner | Đánh giá cluster, gateway, DNS, certificate và hạ tầng dùng chung |
| Incident commander | Điều phối phản ứng khi incident cần nhiều nhóm |
| Change manager | Điều phối lịch, hồ sơ thay đổi và policy approval nếu tổ chức áp dụng |

Không phải release nào cũng cần tất cả vai trò. Danh sách người tham gia phụ thuộc loại thay đổi, blast radius và policy. Điều quan trọng là biết trước ai cần được tham vấn hoặc phê duyệt khi một rủi ro cụ thể xuất hiện.

## 6. RACI: phân định người thực hiện và người chịu trách nhiệm

RACI là cách mô tả trách nhiệm theo từng hoạt động:

- **R — Responsible:** người trực tiếp thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng về kết quả; nên có một A cho mỗi quyết định hoặc đầu việc.
- **C — Consulted:** người cần được tham vấn trước khi quyết định.
- **I — Informed:** người cần được thông báo về kết quả.

Ví dụ ma trận cho một release thông thường:

| Hoạt động | Service owner | Implementer | Approver | QA | On-call |
|---|---|---|---|---|---|
| Xác định phạm vi release | A | R | I | C | I |
| Chuẩn bị artifact/config | A | R | I | C | I |
| Xác nhận test evidence | A | R | I | R | I |
| Đánh giá release risk | A | C | R/A theo policy | C | C |
| Chấp thuận production | C | I | A | C | I |
| Thực hiện deployment | A | R | I | I | C |
| Theo dõi sau rollout | A | R | I | C | R |
| Xử lý incident | A | C | I | C | R |
| Chấp nhận khôi phục và đóng incident | A | C | I | C | R/C |

Đây là ví dụ; một tổ chức có thể phân công khác. Không nên gán A cho nhiều người trong cùng một quyết định vì sẽ không rõ ai có quyền chốt. Nếu một hoạt động cần hai phê duyệt độc lập, hãy mô tả thành hai điều kiện riêng, ví dụ service approval và security approval.

RACI cũng không thay thế runbook hoặc policy. Nó chỉ làm rõ vai trò; quy trình vẫn cần chỉ ra đầu vào, tiêu chí và hành động.

## 7. Phân tách quyền thực thi và quyền phê duyệt

Separation of duties (SoD) giảm nguy cơ một cá nhân tự tạo thay đổi, tự xác nhận và tự thực thi một hành động có tác động lớn mà không có kiểm tra độc lập.

Một mô hình thường dùng:

- Người tạo release chuẩn bị artifact và change request.
- CI xác minh test, scan, provenance và digest.
- Approver đánh giá bằng chứng và chấp thuận môi trường.
- Pipeline hoặc GitOps controller thực thi theo identity được cấp.
- On-call theo dõi rollout và có quyền containment theo runbook.
- Service owner chịu trách nhiệm kết quả và quyết định escalation.

Mức tách biệt cần theo rủi ro. Một thay đổi tài liệu hoặc deployment preview có thể tự động hoàn toàn. Một migration phá hủy dữ liệu hoặc thay đổi IAM production có thể cần review độc lập và phê duyệt từ owner chuyên môn.

Không nên dùng SoD máy móc để buộc mọi thay đổi nhỏ phải chờ nhiều người. Approval quá nặng có thể làm người vận hành tìm đường vòng. Hãy tự động hóa kiểm tra khách quan và dành phê duyệt con người cho quyết định có rủi ro hoặc khó đảo ngược.

## 8. Phân loại thay đổi và mức phê duyệt

Có thể chia thay đổi theo mức rủi ro để xác định gate phù hợp.

| Nhóm thay đổi | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Standard/low risk | Thay đổi nhỏ, lặp lại, đã có quy trình kiểm chứng | Pre-approved policy, CI gate và audit |
| Normal | Thay đổi ứng dụng thông thường lên production | Test evidence, service approval hoặc release policy |
| High risk | Database migration, network, IAM, certificate hoặc thay đổi nhiều service | Review chuyên môn, staged rollout và approval bổ sung |
| Emergency | Khắc phục incident đang gây tác động nghiêm trọng | Emergency authorization, ghi nhận lý do và retrospective |

Phân loại cần xét blast radius, mức độ nhạy cảm của dữ liệu, khả năng rollback, dependency, thời điểm và mức độ trưởng thành của automation. Một thay đổi ít dòng code vẫn có thể có rủi ro cao nếu nó thay đổi authorization hoặc schema dùng chung.

Standard change chỉ nên được pre-approve khi phạm vi và điều kiện được định nghĩa cụ thể, có lịch sử thực hiện ổn định và vẫn có cơ chế dừng khi precondition không đạt.

## 9. Approval gate trong quy trình CI/CD

Approval nên nằm ở vị trí có đủ bằng chứng để người duyệt ra quyết định. Một pipeline có thể dùng các gate:

1. **Artifact gate:** digest, signature và provenance hợp lệ.
2. **Quality gate:** test, scan và policy checks đạt.
3. **Environment gate:** môi trường, capacity và dependency sẵn sàng.
4. **Compatibility gate:** migration, API và config tương thích với phiên bản đang chạy.
5. **Change gate:** phạm vi, lịch và owner đã xác nhận.
6. **Production approval:** người có thẩm quyền chấp thuận plan cụ thể.
7. **Health gate:** rollout chỉ tiếp tục khi SLI và business metric đạt.

Một approval request cần hiển thị service, môi trường, release ID, artifact digest, config revision, migration, phạm vi traffic, rủi ro, test evidence, dashboard và recovery plan. Approver cần biết điều gì sẽ xảy ra khi nhấn approve.

Nếu điều kiện thay đổi sau approval, ví dụ digest bị thay hoặc migration được thêm vào, workflow cần chạy lại các kiểm tra và yêu cầu approval mới khi policy yêu cầu.

## 10. Quyền quyết định trong lúc rollout

Không phải mọi quyết định trong rollout đều cần chờ cùng một người.

| Tình huống | Người/nhóm quyết định thường gặp | Hành động |
|---|---|---|
| Preflight thất bại | Pipeline policy / implementer | Dừng trước khi thay đổi |
| Canary metric vượt ngưỡng | Automation theo policy hoặc on-call | Pause hoặc giảm traffic |
| Lỗi nghiệp vụ có tác động lớn | On-call + service owner | Containment, escalation, rollback/roll-forward |
| Migration có nguy cơ mất dữ liệu | Data owner + service owner | Dừng bước dữ liệu và chọn phương án phục hồi |
| Certificate hoặc network lỗi | Platform/security owner | Khắc phục tại lớp sở hữu |
| Release cần mở rộng traffic | Approver hoặc release owner theo policy | Chấp thuận giai đoạn tiếp theo |
| Incident nghiêm trọng nhiều nhóm | Incident commander | Điều phối ưu tiên và quyết định incident |

Cần xác định trước quyền pause, rollback và emergency action. On-call có thể cần quyền dừng rollout ngay khi SLO bị vi phạm; việc phê duyệt cho một release mới không nên cản trở hành động containment đã được policy cho phép.

## 11. Thiết kế lịch on-call và coverage

Một lịch trực tốt phải bao phủ thời gian dịch vụ cần hỗ trợ và phù hợp với khả năng phản ứng của đội ngũ.

Các yếu tố cần xác định:

- Primary on-call và secondary on-call.
- Giờ trực, múi giờ và ngày nghỉ.
- Phạm vi service hoặc component mà mỗi rotation sở hữu.
- Thời gian phản hồi mục tiêu theo mức độ nghiêm trọng.
- Kênh liên lạc và escalation khi không nhận alert.
- Người thay thế khi nghỉ phép hoặc không thể trực.
- Coverage cho region hoặc dependency có múi giờ khác.
- Giới hạn số service một người phải trực cùng lúc.
- Quy trình handover giữa ca trực.

Primary thường nhận và xử lý alert đầu tiên. Secondary hỗ trợ khi incident phức tạp, primary không phản hồi hoặc cần chuyên môn bổ sung. Với service quan trọng, có thể cần platform/database/network on-call riêng.

Lịch trực cần được công bố ở nơi dễ tìm và đồng bộ với alerting system. Không nên chỉ lưu lịch trong tài liệu tĩnh mà không có người chịu trách nhiệm cập nhật.

## 12. Alert, severity và escalation path

Alert cần cho biết vấn đề nào đang xảy ra, mức ảnh hưởng và hành động tiếp theo. Một alert tốt liên kết với dashboard, runbook và service owner.

Ví dụ phân loại severity:

| Mức | Tác động | Phản ứng |
|---|---|---|
| SEV1/Critical | Mất dịch vụ diện rộng, mất dữ liệu hoặc rủi ro bảo mật nghiêm trọng | Kích hoạt incident response ngay, gọi incident commander |
| SEV2/High | Suy giảm lớn, một luồng nghiệp vụ quan trọng lỗi hoặc nhiều người dùng bị ảnh hưởng | Primary on-call xử lý và escalation sớm |
| SEV3/Moderate | Tác động giới hạn, có workaround | On-call hoặc owner xử lý theo thời hạn |
| SEV4/Low | Cảnh báo không gây tác động tức thời | Tạo task theo dõi và xử lý theo lịch |

Severity nên dựa trên tác động người dùng và nghiệp vụ, không chỉ dựa trên loại alert hoặc số lượng Pod restart. Một lỗi nhỏ ở hệ thống nội bộ có thể là SEV1 nếu nó làm lộ dữ liệu nhạy cảm; một alert CPU cao có thể chưa phải incident nếu SLO vẫn đạt.

Escalation path cần có điều kiện rõ: không phản hồi trong bao lâu, mức độ nào cần gọi secondary, khi nào cần service owner, security hoặc incident commander. Kênh liên lạc khẩn cấp phải được kiểm tra định kỳ.

## 13. Incident commander và phối hợp nhiều nhóm

Khi incident cần nhiều nhóm, incident commander (IC) điều phối hoạt động để người xử lý kỹ thuật không bị phân tán bởi việc cập nhật tình hình, gọi người và ghi timeline.

IC thường chịu trách nhiệm:

- Xác định mục tiêu phản ứng và ưu tiên giảm tác động.
- Chọn người phụ trách từng workstream.
- Duy trì timeline và decision log.
- Điều phối trao đổi giữa service, platform, security và business.
- Bảo đảm có người phụ trách truyền thông theo policy.
- Theo dõi action item và thời điểm đánh giá lại.
- Chuyển giao quyền chỉ huy rõ ràng nếu đổi ca hoặc thay người.

IC không nhất thiết là người hiểu sâu nhất về code. Người xử lý kỹ thuật (technical lead) đề xuất và thực hiện biện pháp chuyên môn; IC điều phối và giữ bức tranh tổng thể. Với incident bảo mật hoặc dữ liệu, cần mời security/data owner theo quy trình riêng.

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng khi số lượng nhóm và quyết định tăng, cần tách vai trò để tránh quá tải.

## 14. Handover giữa ca trực và chuyển giao ownership

Incident hoặc rollout có thể kéo dài qua nhiều ca trực. Handover cần bảo đảm người tiếp nhận hiểu trạng thái, rủi ro và hành động tiếp theo mà không phải dựng lại toàn bộ lịch sử.

Một handover nên có:

- Incident/release ID và mức severity.
- Tác động người dùng và phạm vi hiện tại.
- Trạng thái service, revision, artifact và config.
- Những gì đã thử và kết quả.
- Quyết định đã đưa ra cùng người chịu trách nhiệm.
- Rủi ro đang mở và giả định chưa được xác minh.
- Hành động tiếp theo, owner và deadline.
- Dashboard, log, runbook và kênh trao đổi.
- Điều kiện escalation hoặc kết thúc incident.

Người bàn giao cần xác nhận người nhận đã tiếp quản. Chỉ gửi một tin nhắn hoặc cập nhật ticket mà không có xác nhận có thể tạo khoảng trống coverage.

Service ownership cũng cần được chuyển giao khi team thay đổi hoặc service chuyển sang nhóm khác. Việc chuyển giao phải bao gồm repository, deployment permission, alert routing, on-call rotation, SLO, dependency và tài liệu phục hồi.

## 15. Emergency change và break-glass

Trong incident nghiêm trọng, có thể cần thay đổi khẩn cấp ngoài lịch phát hành thông thường. Quy trình emergency change phải cho phép hành động nhanh nhưng vẫn có giới hạn và bằng chứng.

Một quy trình tham khảo:

1. Xác định tác động và lý do khẩn cấp.
2. Chọn người có quyền emergency authorization theo policy.
3. Ghi service, environment, artifact/config và hành động dự kiến.
4. Dùng break-glass identity có thời hạn và scope giới hạn.
5. Thực hiện hành động containment hoặc recovery tối thiểu cần thiết.
6. Xác minh kết quả và theo dõi side effect.
7. Thu hồi quyền khẩn cấp sau khi hoàn tất.
8. Ghi change record và retrospective sau incident.

Break-glass không nên là tài khoản dùng chung không kiểm soát. Cần xác thực mạnh, audit, thời hạn ngắn, cảnh báo khi sử dụng và kiểm tra sau sự kiện. Nếu có thể, một người thực hiện và một người giám sát độc lập nên được chỉ định cho hành động có tác động lớn.

Emergency process không miễn trừ việc lưu bằng chứng. Ghi nhận có thể được hoàn tất ngay sau khi dịch vụ ổn định nếu việc ghi trước đó làm chậm containment, nhưng không được bỏ qua.

## 16. Service catalog và ownership metadata

Service catalog là nơi tra cứu thông tin vận hành của mỗi dịch vụ. Một bản ghi hữu ích nên có:

| Trường | Nội dung |
|---|---|
| Service name/ID | Tên định danh duy nhất |
| Description | Mục đích và luồng nghiệp vụ được phục vụ |
| Business owner | Người chịu trách nhiệm nghiệp vụ |
| Technical/service owner | Nhóm chịu trách nhiệm kỹ thuật |
| Primary/secondary on-call | Rotation và liên hệ |
| Approver group | Nhóm có quyền duyệt thay đổi |
| Repositories | Source, config và IaC repository |
| Runtime | Cluster, namespace, account, region |
| Dependencies | Database, queue, API và platform service |
| SLO/SLI | Mục tiêu và cách đo độ tin cậy |
| Runbooks/dashboards | Hướng dẫn xử lý và quan sát |
| Data classification | Mức nhạy cảm của dữ liệu |
| Recovery objectives | RTO, RPO và phương án phục hồi |
| Escalation path | Nhóm và điều kiện gọi hỗ trợ |

Metadata phải có owner và ngày review. Một service catalog cũ có thể nguy hiểm hơn không có catalog vì alert sẽ gọi nhầm người hoặc deployment dùng quyền đã lỗi thời.

Nên tự động kiểm tra các trường bắt buộc, phát hiện service không có on-call, dashboard hoặc runbook, và cảnh báo khi ownership không còn hợp lệ.

## 17. Phối hợp service owner với SLO và error budget

Service owner cần dùng SLO để quyết định mức độ rủi ro của release. Nếu dịch vụ đang tiêu thụ error budget nhanh, nhóm có thể giảm tốc độ phát hành hoặc yêu cầu kiểm soát cao hơn.

Các nguyên tắc:

- SLO phản ánh trải nghiệm người dùng hoặc nghiệp vụ quan trọng.
- Error budget cho biết mức độ lỗi còn có thể chấp nhận trong kỳ đo.
- Release gate nên xét tình trạng SLO trước và sau triển khai.
- Canary cần so sánh metric của phiên bản mới với baseline.
- Một release làm SLO suy giảm cần có quyết định tiếp tục, pause hoặc rollback rõ ràng.
- Việc tạm dừng release nên có owner, thời điểm đánh giá lại và tiêu chí mở lại.

Không nên dùng error budget như một con số duy nhất để tự động cấm mọi thay đổi. Một bản vá bảo mật khẩn cấp có thể cần triển khai ngay cả khi error budget đã cạn; khi đó cần đánh giá rủi ro tổng thể và chọn phương án giảm blast radius.

## 18. Ghi nhận quyết định và audit trail

Một quyết định triển khai cần có thể truy vết sau nhiều ngày hoặc nhiều tháng. Audit trail không chỉ ghi ai bấm approve; nó cần cho biết người đó đã duyệt điều gì và dựa trên bằng chứng nào.

Thông tin nên lưu:

- Change/release ID.
- Service và environment.
- Artifact digest, config revision và migration ID.
- Người yêu cầu và người thực hiện.
- Approver, thời điểm và policy áp dụng.
- Test, scan, compatibility và health evidence.
- Phạm vi rollout và thời gian quan sát.
- Các lần pause, resume, rollback hoặc roll-forward.
- Incident link và action item nếu có.
- Kết quả cuối cùng và người chấp nhận release.

Audit log cần được bảo vệ khỏi sửa hoặc xóa trái phép và tuân thủ retention policy. Không ghi secret, token hoặc dữ liệu cá nhân không cần thiết vào change record.

## 19. Ví dụ: điều phối release Checkout API

Một nhóm chuẩn bị phát hành Checkout API phiên bản 4.2.0. Thay đổi bao gồm endpoint mới, migration bổ sung cột payment_reference và tích hợp nhà cung cấp thanh toán.

**Service owner:** Checkout team chịu trách nhiệm về SLO checkout success, dependency map, migration compatibility, runbook và lịch on-call. Owner xác nhận release có kế hoạch giảm rủi ro và các nhóm phụ thuộc đã được thông báo.

**Implementer:** Developer/release engineer tạo artifact, chạy test, scan, kiểm tra digest và chuẩn bị config revision. CI tạo release record và deployment plan.

**Approver:** Release approver xem test evidence, migration plan, capacity, canary scope, dashboard và rollback/roll-forward plan. Data owner được tham vấn về migration; security owner xem xét credential và callback endpoint. Approver chấp thuận production canary theo policy.

**On-call:** Primary on-call theo dõi checkout success, payment authorization, latency, error rate và queue lag. Nếu metric vượt ngưỡng, người trực pause rollout, giảm traffic hoặc kích hoạt runbook containment. Secondary được gọi nếu cần điều tra database hoặc payment integration.

**Incident commander:** Nếu lỗi ảnh hưởng nhiều service hoặc cần nhiều nhóm, IC điều phối workstream, timeline và cập nhật trạng thái. Technical lead đề xuất biện pháp; service owner xác nhận mức chấp nhận rủi ro và hướng phục hồi.

**Kết thúc:** Khi rollout đạt 100%, business flow ổn định trong cửa sổ quan sát và không còn alert liên quan, service owner hoặc người được ủy quyền chấp nhận release. Change record lưu digest, approver, kết quả và các action item còn lại.

Ví dụ cho thấy approval, execution và on-call là những trách nhiệm liên kết nhưng không đồng nhất. Một người có thể đảm nhận nhiều vai trò trong nhóm nhỏ, nhưng quyền và quyết định vẫn cần được ghi rõ.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Service không có owner rõ ràng | Không ai chịu trách nhiệm về SLO, dependency và recovery | Đăng ký owner trong service catalog |
| Approver chỉ bấm duyệt theo yêu cầu | Không đánh giá được scope và risk | Cung cấp release evidence và decision criteria |
| Người trực không có quyền containment | Mất thời gian chờ phê duyệt khi tác động đang tăng | Định nghĩa quyền pause/mitigate theo runbook |
| Một người vừa tạo vừa duyệt mọi thay đổi rủi ro cao | Thiếu kiểm tra độc lập | Áp dụng SoD theo risk tier |
| Approval cho mọi thay đổi nhỏ | Release chậm và tạo đường vòng | Pre-approve standard change có policy |
| Không có secondary on-call | Incident bị đình trệ khi primary không sẵn sàng | Thiết kế escalation và backup |
| Alert không có owner hoặc runbook | Tốn thời gian tìm người và điều tra | Liên kết alert với service metadata |
| Handover không có xác nhận | Incident có thể không còn người theo dõi | Dùng checklist và acknowledgement |
| Break-glass không hết hạn | Quyền khẩn cấp trở thành đường truy cập thường trực | TTL, audit và revoke |
| Không ghi quyết định rollback | Khó hiểu lý do và lặp lại sai lầm | Decision log và incident timeline |
| RACI có nhiều Accountable | Không rõ ai chốt quyết định | Một A cho mỗi đầu việc/quyết định |
| Ownership metadata lỗi thời | Alert và approval gửi nhầm nhóm | Review định kỳ và tự động kiểm tra |

## 21. Checklist quản trị release và vận hành

### Ownership và trách nhiệm

- [ ] Service có business owner và technical/service owner.
- [ ] Approver group và phạm vi thẩm quyền được xác định.
- [ ] Primary/secondary on-call có lịch trực và escalation.
- [ ] RACI hoặc decision matrix có một Accountable cho từng quyết định.
- [ ] Các owner dữ liệu, bảo mật, nền tảng và dependency được xác định.

### Approval và release

- [ ] Change request gắn với service, environment và release ID.
- [ ] Artifact digest, config revision và migration ID rõ ràng.
- [ ] Test, scan, compatibility và health evidence có sẵn.
- [ ] Approval phù hợp với risk tier và gắn với plan cụ thể.
- [ ] Emergency change có policy và break-glass procedure.
- [ ] Quyền pause, rollback và escalation được xác định trước.

### On-call và incident response

- [ ] Alert có severity, owner, dashboard và runbook.
- [ ] Primary/secondary coverage được kiểm tra.
- [ ] Incident commander và technical lead có vai trò rõ.
- [ ] Handover ghi trạng thái, quyết định và next action.
- [ ] Người trực có quyền containment phù hợp.
- [ ] Sau incident có timeline, retrospective và action owner.

### Governance và audit

- [ ] Service catalog có metadata cập nhật.
- [ ] SLO, error budget và release gate được liên kết.
- [ ] Audit ghi actor, approver, thời điểm và bằng chứng.
- [ ] Quyền được cấp theo least privilege.
- [ ] Ownership và approval policy được review định kỳ.
- [ ] Không lưu secret hoặc dữ liệu nhạy cảm không cần thiết trong change record.

## 22. Kết luận

Service owner, approver và on-call tạo thành ba điểm trách nhiệm quan trọng trong quản trị triển khai. Service owner chịu trách nhiệm lâu dài về sức khỏe và rủi ro của dịch vụ; approver xác nhận một thay đổi cụ thể đáp ứng policy và có bằng chứng phù hợp; on-call phản ứng với tín hiệu vận hành, containment và escalation khi có sự cố.

Các vai trò chỉ hiệu quả khi gắn với quyền hạn, thông tin và quy trình rõ ràng. RACI giúp phân định người thực hiện và người chịu trách nhiệm; risk tiering giúp chọn mức approval phù hợp; lịch on-call và escalation bảo đảm có người phản ứng; incident command và handover duy trì phối hợp; audit trail giúp truy vết quyết định. Khi ownership được duy trì xuyên suốt vòng đời dịch vụ, release có thể diễn ra nhanh mà vẫn có người chịu trách nhiệm và khả năng phục hồi rõ ràng.
