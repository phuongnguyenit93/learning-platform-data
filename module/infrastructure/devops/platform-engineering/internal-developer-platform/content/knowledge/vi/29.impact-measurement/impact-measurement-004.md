# Theo dõi số bước thủ công và nhu cầu hỗ trợ còn lại

Một developer muốn tạo service mới từ golden path. Họ mở portal, chọn template, điền form và gửi request. Sau đó họ phải nhắn platform engineer để xin quyền repository, hỏi ai sở hữu database provisioning, chờ người khác thêm secret reference, tự sửa CI workflow và mở ticket vì không biết deployment bị chặn ở đâu. Cuối cùng service chạy được, nhưng journey đó chưa phải self-service theo nghĩa platform đã giúp developer tự hoàn thành công việc.

Một dashboard chỉ ghi “service creation succeeded” có thể bỏ sót phần lớn công sức con người ở phía sau. Ngược lại, đếm mọi lần developer trao đổi với platform team như một bước thủ công cũng có thể phóng đại vấn đề: có những quyết định cần review chuyên môn, approval theo policy hoặc hỗ trợ có chủ đích. Muốn cải thiện IDP, cần biết **bước thủ công nào còn tồn tại, ai phải thực hiện, vì sao cần làm, mất bao nhiêu công sức và nhu cầu hỗ trợ nào lặp lại**.

Bài này tập trung vào **theo dõi số bước thủ công và nhu cầu hỗ trợ còn lại** trong Internal Developer Platform (IDP). Hai nhóm chỉ số liên quan nhưng khác nhau:

- **Manual steps:** các hành động con người phải thực hiện trong journey để hoàn thành công việc, bao gồm thao tác ngoài platform, nhập lại dữ liệu, xin quyền, chạy script, handoff hoặc kiểm tra thủ công.
- **Support demand:** nhu cầu trợ giúp phát sinh khi developer không thể tự tìm hiểu, hoàn tất hoặc khắc phục journey bằng self-service và tài liệu hiện có.

Mục tiêu không phải loại bỏ mọi tương tác con người. Mục tiêu là làm rõ công việc nào có thể được chuẩn hóa hoặc tự động hóa, công việc nào cần quyết định chuyên môn, và developer có nhận được hướng dẫn đủ tốt để tiếp tục hay không.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, hướng dẫn xây dựng taxonomy, event, denominator, dashboard và vòng lặp cải tiến cho manual effort và support demand.

Các event, công thức, schema, bảng số liệu và tình huống trong bài là ví dụ minh họa. Cần điều chỉnh theo quy trình support, identity, change governance và hệ thống telemetry của tổ chức.

> **Nguyên tắc:** Đếm công việc con người thực sự phải làm, không đếm mọi click; phân biệt manual work bắt buộc với workaround có thể loại bỏ; đo cả số lần, thời gian, effort và kết quả; kết hợp support demand với completion, quality và guardrails để không tối ưu bằng cách từ chối trợ giúp hoặc bỏ kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt manual step, human decision, approval, support interaction và automated operation.
2. Xây dựng taxonomy cho manual work và support demand trong IDP.
3. Xác định journey, stage, actor, beneficiary và executor.
4. Định nghĩa manual-step rate, assisted journey rate, support contact rate và support resolution.
5. Chọn denominator theo eligible journeys, completed journeys, service hoặc opportunity.
6. Đo số bước, thời gian, effort, handoff, rework và repeat contacts.
7. Thu thập tín hiệu hỗ trợ từ ticket, chat, office hours, escalation và operator intervention.
8. Phân biệt support demand được ghi nhận với nhu cầu chưa được ghi nhận.
9. Thiết kế event taxonomy, correlation IDs và data model.
10. Phân tích theo capability, persona, team maturity, service class và platform version.
11. Bảo vệ privacy và tránh dùng metric để đánh giá năng suất cá nhân.
12. Đo self-service success và deflection mà không khuyến khích giấu ticket.
13. Thiết lập dashboard, baseline, SLO và quality guardrails.
14. Ưu tiên cải tiến theo effort, frequency, impact và automation feasibility.
15. Đánh giá thay đổi bằng cohort, experiment và feedback định tính.

## 2. Manual work và support demand là gì?

### 2.1. Manual step

Một manual step là hành động cần người thực hiện để journey tiến tới kết quả. Ví dụ:

- Gửi ticket để được cấp quyền repository.
- Nhờ platform engineer tạo database thay vì dùng provisioning form.
- Sao chép thông tin từ catalog sang một hệ thống khác.
- Chạy script thủ công để bootstrap CI.
- Tự tìm secret owner và xin binding.
- Nhập lại thông tin đã có trong service catalog.
- Gửi bằng chứng qua chat để approver xem xét.
- Nhờ operator sửa cấu hình sau khi policy check thất bại.
- Thực hiện smoke test bằng tay vì platform chưa có verification.

Không phải mọi thao tác người dùng đều là manual step cần loại bỏ. Developer chọn template, xem diff hoặc xác nhận destructive action có thể là thao tác tương tác cần thiết của sản phẩm. Cần đo **công việc ngoài luồng chuẩn hoặc phần việc con người phải làm thêm để đạt outcome**.

### 2.2. Support demand

Support demand là nhu cầu người dùng cần một người hoặc nhóm khác giúp họ hiểu, thực hiện, khắc phục hoặc quyết định một vấn đề liên quan tới platform.

Các dạng thường gặp:
- Hỏi cách bắt đầu hoặc chọn template.
- Xin quyền hoặc nhờ giải thích access denied.
- Hỏi trạng thái request đang pending.
- Nhờ sửa lỗi provisioning/CI/deployment.
- Hỏi ai là owner hoặc approver.
- Nhờ thực hiện thao tác mà portal/API chưa hỗ trợ.
- Escalate incident hoặc yêu cầu exception.
- Yêu cầu tài liệu, ví dụ hoặc capability mới.

Support demand có thể được giải quyết qua ticket, chat, office hours, incident bridge, pair-debugging hoặc trao đổi trực tiếp. Nếu chỉ đếm ticket, platform sẽ bỏ qua phần lớn hỗ trợ phi chính thức.

### 2.3. Human decision không đồng nghĩa toil

Một production approver xem xét risk evidence có thể là control có chủ đích. Một security engineer đánh giá exception có thể là quyết định chuyên môn cần thiết. Ngược lại, một operator copy-paste YAML cho mỗi request thường là công việc lặp có khả năng tự động hóa.

### 2.4. Phân biệt các loại hoạt động

| Hoạt động | Ví dụ | Cách xem xét |
| --- | --- | --- |
| User interaction | Chọn template, điền form | UX behavior; không tự động coi là toil |
| Required human decision | Approve production change | Governance work; đo wait/effort riêng |
| Manual workaround | Chạy script ngoài portal | Toil/friction cần điều tra |
| Support contact | Hỏi cách sửa lỗi CI | Support demand |
| Operator execution | Platform engineer tạo resource hộ | Assisted journey |
| Automated operation | Controller provision resource | Automation; vẫn cần theo dõi reliability |
| Verification | Smoke test do service owner chạy tay | Manual verification nếu chưa tự động hóa |
| Incident response | Người trực xử lý outage | Operational response; phân loại riêng |

## 3. Vì sao chỉ đếm ticket là chưa đủ?

Support có thể diễn ra qua nhiều kênh:

~~~mermaid
flowchart TD
    DEV["Developer encounters friction"] --> PORTAL["Portal feedback / help"]
    DEV --> TICKET["Support ticket"]
    DEV --> CHAT["Chat / team channel"]
    DEV --> OFFICE["Office hours / pairing"]
    DEV --> INCIDENT["Incident / escalation"]
    PORTAL --> DEMAND["Support demand record"]
    TICKET --> DEMAND
    CHAT --> DEMAND
    OFFICE --> DEMAND
    INCIDENT --> DEMAND
    DEMAND --> TRIAGE["Classify reason and journey"]
    TRIAGE --> RESOLVE["Resolve / workaround / product fix"]
~~~

### 3.1. Ticket volume có thể giảm vì nhiều lý do

- Portal đã dễ dùng hơn.
- Developer hỏi trong chat thay vì mở ticket.
- Team không biết kênh support.
- Ticket bị đóng tự động hoặc bị chuyển sang backlog khác.
- Developer tự workaround và không báo lại.
- Nhu cầu bị dồn vào một platform champion.

Vì vậy ticket count giảm không tự chứng minh support demand giảm.

### 3.2. Support demand có thể tăng khi platform adoption tăng

Khi nhiều team onboard, số support contacts có thể tăng dù tỷ lệ support trên mỗi journey giảm. Luôn xem cả volume tuyệt đối và normalized rate.

### 3.3. Contact không phải case

Một vấn đề có thể tạo nhiều contact: ticket, chat follow-up, office hours và escalation. Cần phân biệt:
- **Contact:** một lần người dùng tìm trợ giúp.
- **Case/issue:** một vấn đề cần giải quyết.
- **Journey:** công việc mà vấn đề ảnh hưởng.
- **Intervention:** một hành động hỗ trợ cụ thể.
- **Resolution:** kết quả khắc phục hoặc hướng dẫn.

Không cộng tất cả thành số issue duy nhất.

## 4. Taxonomy cho manual steps

Một taxonomy hữu ích phân loại theo nguyên nhân và loại công việc:

| Nhóm | Ví dụ | Cơ hội cải tiến |
| --- | --- | --- |
| Identity/access | Xin group, role, repo permission | Role mapping, delegated access workflow |
| Discovery/navigation | Hỏi template, owner, docs | Catalog metadata, search, guided path |
| Data re-entry | Nhập lại service/team/environment info | Reuse canonical metadata |
| Provisioning | Operator tạo resource hộ | Self-service API/controller |
| Configuration | Copy/paste YAML, env vars | Template, validated form, config generation |
| CI/CD | Chỉnh pipeline, runner, secret refs | Golden pipeline, diagnostics |
| Policy/approval | Tìm approver, gom evidence | Policy explanation, routing, evidence automation |
| Integration | Tạo DNS, network, IAM binding thủ công | Orchestration/API integration |
| Verification | Chạy smoke test bằng tay | Automated verification |
| Recovery | Operator sửa trạng thái hoặc retry | Idempotency, reconciliation, runbook |
| Handoff | Chuyển việc giữa nhiều team | Ownership, status, workflow orchestration |
| Documentation | Hỏi lại vì docs thiếu hoặc cũ | Contextual docs, examples, feedback loop |

### 4.1. Phân loại theo khả năng thay thế

Có thể thêm nhãn:
- **Automatable:** có thể thực hiện qua API/controller theo policy.
- **Guidable:** cần con người nhưng có thể làm rõ bằng checklist/evidence.
- **Delegatable:** cần người có quyền, nhưng có thể route tới đúng owner.
- **Irreducible decision:** cần judgment chuyên môn hoặc approval độc lập.
- **Legacy workaround:** tồn tại do thiếu integration hoặc contract.
- **Unknown:** chưa đủ dữ liệu để phân loại.

### 4.2. Không gán nhãn “manual” chỉ vì có người bấm nút

Một người submit request là actor, nhưng controller thực hiện phần lớn công việc. Hành động submit là interaction; manual work có thể là chuẩn bị file, xin quyền, hoặc thao tác hậu kiểm ngoài workflow.

### 4.3. Taxonomy phải ổn định

Định nghĩa category/subcategory và owner. Khi thay đổi taxonomy, version nó và map category cũ sang category mới để giữ trend.

## 5. Định nghĩa manual-step metrics

### 5.1. Manual steps per journey

Số manual interventions cần thiết để hoàn thành một journey:

~~~text
Manual steps per journey =
  total qualifying manual interventions
  / unique eligible journeys
~~~

Báo median, p90 và phân phối; average có thể bị một số journey rất nhiều bước kéo lệch.

### 5.2. Manual-step journey rate

Tỷ lệ journey cần ít nhất một manual step ngoài tương tác chuẩn:

~~~text
Manual-step journey rate =
  journeys with one or more qualifying manual steps
  / eligible started journeys
  * 100%
~~~

### 5.3. Manual effort

Số bước không nói được mức công sức. Hai journey đều có một manual step nhưng một bước mất 2 phút, bước khác cần 3 giờ của nhiều chuyên gia.

~~~text
Manual effort =
  sum of human active-work minutes across interventions
~~~

Có thể báo effort theo role/team và category, không dùng để đánh giá cá nhân.

### 5.4. Handoff count

Số lần một journey chuyển từ một người/nhóm sang nhóm khác để tiếp tục. Handoff nhiều có thể tạo queue và mất ngữ cảnh.

### 5.5. Rework rate

Tỷ lệ intervention phải làm lại do thiếu input, lỗi hướng dẫn, sai owner hoặc automation không idempotent.

### 5.6. Manual intervention intensity

Một score tổng hợp có thể dùng để phân tích, nhưng không nên thay các metric gốc. Nếu xây score, công bố trọng số, normalization và version; giữ số bước, effort, handoffs và outcome riêng.

## 6. Định nghĩa support-demand metrics

| Metric | Công thức/định nghĩa | Câu hỏi |
| --- | --- | --- |
| Support contact rate | Unique journeys with support contact / eligible journeys | Bao nhiêu journey cần trợ giúp? |
| Support contacts per 100 journeys | Contacts / journeys × 100 | Tần suất liên hệ chuẩn hóa |
| Support cases per 100 services | Unique cases / services × 100 | Vấn đề theo service base |
| Assisted journey rate | Journeys with human assistance / started journeys | Bao nhiêu việc cần người làm hộ? |
| First-contact resolution | Cases resolved at first contact / resolved cases | Có cần nhiều vòng trao đổi? |
| Repeat-contact rate | Cases with 2+ contacts / cases | Vấn đề có kéo dài? |
| Time to first response | First response time - contact time | Người dùng chờ phản hồi bao lâu? |
| Time to resolution | Resolved time - case opened time | Bao lâu mới giải quyết xong? |
| Support effort | Active human support minutes | Tốn bao nhiêu công sức? |
| Escalation rate | Cases escalated / cases | Tỷ lệ cần chuyên gia/owner |
| Self-service resolution rate | Eligible issues resolved without human intervention / eligible issues | Khả năng tự xử lý |
| Unmet support demand | Observed unresolved/friction signals without recorded case | Có nhu cầu chưa được ghi nhận? |

### 6.1. Normalize theo cơ hội

Support contact rate trên 100 journeys thường hữu ích hơn ticket count. Với tác vụ hiếm, có thể đo trên service onboarding opportunities, deployment operations hoặc resource requests.

### 6.2. First-contact resolution cần định nghĩa

Một case được giải quyết ngay ở lần đầu nếu user có thể tiếp tục công việc và không cần follow-up trong một cửa sổ phù hợp. Ticket bị đóng bởi support agent không đủ chứng minh user đã được unblock.

### 6.3. Support resolution khác ticket closure

Ticket có thể được đóng với “documentation sent” nhưng developer vẫn mắc. Nếu có thể, ghi outcome:
- User unblocked.
- Workaround supplied.
- Product defect fixed.
- Access granted.
- Request declined with reason.
- Duplicate/invalid.
- No response/unknown.

### 6.4. Không tối ưu giảm ticket bằng cách làm support khó tiếp cận

Một support channel khó tìm có thể giảm contact count và tăng thời gian mắc kẹt. Luôn kết hợp support demand với completion, abandonment, satisfaction và unresolved journey age.

## 7. Journey-level measurement: nối manual work với kết quả

Một journey có thể có:
- Một parent journey ID.
- Nhiều operation IDs.
- Nhiều manual intervention records.
- Không hoặc nhiều support cases.
- Một hoặc nhiều human decisions.
- Một terminal outcome.

~~~mermaid
flowchart TD
    J["Self-service journey"] --> AUTO["Automated stages"]
    J --> MANUAL["Manual interventions"]
    J --> SUPPORT["Support contacts"]
    J --> APPROVAL["Required human decisions"]
    AUTO --> OUTCOME["Journey outcome"]
    MANUAL --> OUTCOME
    SUPPORT --> OUTCOME
    APPROVAL --> OUTCOME
    OUTCOME --> ANALYSIS["Completion, duration, effort, quality"]
~~~

### 7.1. Ví dụ journey tạo service

Một developer:
1. Chọn template và submit.
2. Nhờ platform team thêm repo permission.
3. Platform engineer chạy script tạo secret binding.
4. Developer mở ticket vì CI runner không tìm thấy credential.
5. Support engineer hướng dẫn cập nhật reference.
6. Pipeline pass và service đạt first deploy.

Journey có thể thành công, nhưng có hai manual interventions, một support case với hai contacts và một lần rework. Nếu chỉ ghi service creation completed, platform bỏ lỡ friction.

### 7.2. Actor và beneficiary

Phân biệt:
- **Requester:** người bắt đầu journey.
- **Actor:** người thực hiện intervention.
- **Beneficiary:** developer/team/service nhận giá trị.
- **Executor:** automation/service account.
- **Resolver:** người/nhóm xử lý support case.

Không tính operator action như developer self-service.

### 7.3. Journey outcome và assistance outcome

Một journey có thể completed nhưng assisted; completed với workaround; blocked; failed; hoặc abandoned. Đừng gộp tất cả completed thành “zero friction”.

## 8. Manual step hay human approval?

Một số human steps cần tồn tại vì risk, compliance hoặc ownership. Cần đo riêng thay vì gộp với workaround.

| Human activity | Phân loại | Metric nên theo dõi |
| --- | --- | --- |
| Approve production change theo policy | Required decision | Approval wait, reviewer effort |
| Review exception/data access | Required expert judgment | Decision time, exception volume |
| Platform engineer copy config cho từng request | Manual workaround | Steps, effort, automation candidate |
| Developer tìm owner qua chat | Discovery/support friction | Contact rate, time-to-owner |
| Operator chạy script để provision | Assisted execution | Assisted journey rate, execution effort |
| Developer xác nhận destructive action | User control | Confirmation friction, misoperation |
| Security reviewer kiểm tra evidence được tạo tự động | Human review | Review effort, evidence completeness |
| Nhập lại metadata đã có trong catalog | Duplicate work | Re-entry count, data integration gap |

### 8.1. Approval không phải lúc nào cũng cần tự động hóa

Có thể cải thiện bằng cách:
- Tự động thu thập evidence.
- Resolve approver theo ownership.
- Hiển thị policy và reason.
- Route request tới người có thẩm quyền.
- Áp dụng pre-approved policy cho request rủi ro thấp nếu governance cho phép.

### 8.2. Không dùng số manual steps làm KPI tuyệt đối

Một journey có một approval độc lập có thể an toàn hơn journey không có approval. Đánh giá manual work cùng risk, quality và policy correctness.

### 8.3. Phân biệt mandatory và avoidable

Mỗi intervention nên có classification:
- Mandatory control.
- User choice.
- Expert review.
- Missing automation.
- Missing integration.
- Documentation/UX gap.
- Incident response.
- Unknown.

## 9. Support demand ngoài ticketing system

Để không bỏ sót demand, cần một mô hình ghi nhận đa kênh với data minimization.

### 9.1. Kênh cần xem xét

- Support portal/ticket.
- Chat channel và direct message.
- Office hours.
- Pairing/debug session.
- Platform on-call/incident.
- Pull request review có nội dung support.
- Manual request được tạo trong workflow khác.
- Feedback form và “need help” action trong portal.

Không cần ingest toàn bộ nội dung chat. Có thể tạo support interaction record tối thiểu qua form, bot workflow hoặc người hỗ trợ tự ghi nhận category, journey reference và effort.

### 9.2. Support interaction record

Một record tối thiểu có:
- Interaction ID.
- Case ID nếu có.
- Journey ID nếu liên kết được.
- Channel category.
- Issue category/reason code.
- Actor/resolver role, có thể pseudonymous.
- Start/end hoặc effort estimate.
- Outcome.
- Created/resolved timestamps.
- Privacy classification.

### 9.3. Direct message và ad hoc help

Không phải mọi tin nhắn đồng nghiệp đều là support demand. Chỉ ghi nhận tương tác có mục đích hỗ trợ một platform task, có friction đáng kể hoặc tạo intervention. Không giám sát nội dung chat cá nhân để suy ra productivity.

### 9.4. Unrecorded demand

Có thể dùng tín hiệu gián tiếp:
- Journey pending quá lâu.
- Nhiều retries.
- Nhiều lần policy denied cùng reason.
- Developer rời journey ở cùng stage.
- Operator thực hiện action thay requester.
- FAQ/search queries không có kết quả.

Đây là **potential unmet demand**, cần xác minh qua research; không tự động coi mỗi tín hiệu là support case.

## 10. Support taxonomy và reason codes

Reason code ổn định giúp biết nhu cầu hỗ trợ đến từ đâu.

| Category | Reason code ví dụ | Hành động sản phẩm |
| --- | --- | --- |
| Access | missing-role, wrong-team-scope | Sửa role mapping/visibility |
| Catalog | owner-unknown, component-not-found | Bổ sung metadata/search |
| Template | no-matching-template, unclear-field | Cải thiện template discovery/schema |
| Provisioning | quota-denied, provider-timeout | Giải thích quota, reliability |
| CI/CD | runner-unavailable, secret-ref-invalid | Diagnostics/automation |
| Policy | requirement-unclear, evidence-missing | Policy explanation/evidence |
| Deployment | target-mismatch, rollout-failed | Preflight/health guidance |
| Observability | telemetry-not-connected, dashboard-missing | Golden path onboarding |
| Documentation | doc-not-found, stale-example | Content ownership/versioning |
| Ownership | wrong-owner, no-support-route | Catalog ownership governance |
| Platform defect | API-error, stale-state, integration-bug | Product/engineering fix |
| Training | unfamiliar-workflow, role-confusion | Guided onboarding |
| Exception | legitimate-policy-exception | Governance review |

### 10.1. Reason code và free text

Reason code hỗ trợ phân tích; free text có thể giúp hiểu nuance nhưng cần redaction, access control và retention. Không đưa raw chat/ticket body vào warehouse chung.

### 10.2. Unknown là một category hợp lệ

Nếu agent không biết lý do, dùng unknown và bổ sung follow-up sampling. Không ép chọn một category sai để đủ form.

### 10.3. Taxonomy có owner

Platform product owner và support lead review category định kỳ. Category quá rộng làm mất hành động; quá chi tiết làm người hỗ trợ không phân loại nhất quán.

## 11. Đo effort và toil có thể quy đổi

Số contacts không thể hiện công sức. Một case có thể cần 10 phút trả lời; một incident cần ba người trong hai giờ.

### 11.1. Active effort

Đo thời gian người hỗ trợ thực sự làm việc, tách khỏi wall-clock waiting:
- Time spent by resolver.
- Time spent by requester khi thực hiện workaround.
- Time spent by approver/reviewer.
- Time spent by operator.
- Time spent on rework/retry.

### 11.2. Support labor

Có thể tính:
- Tổng support effort theo category.
- Effort per 100 journeys.
- Effort per newly onboarded developer.
- Effort per service created.
- Effort theo team/platform capability.

### 11.3. Requester effort

Developer cũng tốn thời gian:
- Tìm đúng tài liệu.
- Thu thập thông tin.
- Chuyển ngữ cảnh.
- Chờ phản hồi.
- Thử workaround.
- Cập nhật lại request.

Requester effort khó đo chính xác nếu không có self-report hoặc task observation. Đừng suy ra từ wall-clock delay toàn bộ là active user effort.

### 11.4. Cost estimate có giới hạn

Có thể quy đổi effort thành capacity/cost estimate bằng rate nội bộ nếu được phép, nhưng đây là công cụ lập kế hoạch, không phải đo chính xác giá trị kinh tế. Nêu giả định và không công bố dữ liệu lương cá nhân.

## 12. Self-service success và assisted journey

Một platform cần biết developer thực sự tự hoàn thành được bao nhiêu công việc.

### 12.1. Self-service completion

Journey được tính self-service nếu:
- Requester hoặc automation được ủy quyền thực hiện action qua contract chuẩn.
- Không có người khác làm thay phần chính ngoài workflow.
- Required policy/approval vẫn được đáp ứng đúng quy trình.
- Completion được xác minh từ source có thẩm quyền.

### 12.2. Assisted completion

Journey có người can thiệp để hoàn tất. Chia mức:
- **Guided:** chỉ hướng dẫn, developer tự thực hiện.
- **Reviewed:** người khác review/approve theo policy.
- **Intervened:** operator thay đổi resource/config.
- **Executed-for-user:** platform/support thực hiện phần chính thay developer.
- **Recovered:** human intervention khắc phục automation failure.

### 12.3. Không gắn nhãn assistance như thất bại

Hướng dẫn đúng lúc là một phần sản phẩm tốt. Điều cần giảm là hỗ trợ lặp lại do UX, docs, API hoặc automation thiếu sót; không phải mọi expert review.

### 12.4. Deflection không phải tự phục vụ thành công

Deflection thường là user không mở ticket sau khi được cung cấp docs/bot answer. Nhưng họ có thể vẫn mắc kẹt. Đo resolution/success và task completion, không chỉ ticket avoidance.

### 12.5. Assisted rate theo journey type

Một production change có approval là expected human involvement. Một standard dev database request cần operator tạo hộ có thể là automation gap. Segment theo risk/capability.

## 13. Công thức và ví dụ metric

Giả sử trong một kỳ có 200 eligible journeys:
- 120 hoàn tất hoàn toàn self-service.
- 45 hoàn tất với hướng dẫn hoặc review.
- 25 cần operator intervention.
- 10 pending/unknown.
- Có 70 support contacts liên quan 50 cases.
- Có 180 manual interventions được ghi nhận.

Một số metric:

| Metric | Cách tính | Kết quả minh họa |
| --- | --- | ---: |
| Self-service completion share | 120 / 200 | 60% |
| Assisted completion share | 70 / 200 | 35% |
| Pending/unknown share | 10 / 200 | 5% |
| Support cases per 100 journeys | 50 / 200 × 100 | 25 |
| Support contacts per 100 journeys | 70 / 200 × 100 | 35 |
| Manual steps per journey | 180 / 200 | 0,9 |
| Journey with support rate | 50 / 200 | 25% |

Cần tránh giả định 45 guided/reviewed và 25 operator interventions là hoàn toàn tách biệt nếu một journey có thể vừa được hướng dẫn vừa được operator can thiệp. Ví dụ trên giả định các outcome buckets không overlap.

### 13.1. Manual steps có thể vượt một trên mỗi journey

Một journey có nhiều intervention. Báo median/p90, category mix và effort; không chỉ mean.

### 13.2. Unique cases và contacts

50 cases tạo ra 70 contacts. Nếu chỉ đếm contact, có thể nghĩ có 70 vấn đề; nếu chỉ đếm case, bỏ qua số vòng trao đổi. Cả hai đều hữu ích.

### 13.3. Assisted completion và completion rate

Một journey assisted vẫn có thể completed. Báo completion rate cùng self-service share, không loại assisted journeys khỏi outcome.

### 13.4. Pending/unknown

Không coi 10 journey này là self-service success hoặc failure nếu chưa xác minh. Theo dõi age và reconcile.

## 14. Event taxonomy cho manual work và support

Một tập event tham khảo:

| Domain | Event |
| --- | --- |
| Journey | journey.started, journey.completed, journey.blocked |
| Manual work | manual.intervention.started, manual.intervention.completed |
| Handoff | journey.handoff.created, journey.handoff.accepted |
| Support | support.contact.created, support.case.linked, support.case.resolved |
| Assistance | assistance.guidance.provided, assistance.operator-action.performed |
| Rework | manual.rework.started, manual.rework.completed |
| Approval | approval.requested, approval.decided |
| Self-service | self-service.action.completed, self-service.action.failed |
| Feedback | friction.reason.submitted, journey.feedback.submitted |

### 14.1. Event phát từ đâu?

- IDP orchestrator: journey state, request/correlation.
- Portal: help actions, form validation, user feedback.
- Support system: case/contact lifecycle.
- Chat/office-hour intake: interaction metadata tối thiểu.
- Operator workflow: intervention records.
- CI/CD/provisioning: automated vs manual operation outcomes.
- Approval service: required human decision timing.

### 14.2. Không phát manual event chỉ từ UI click

Một click “Need help” cho biết user yêu cầu trợ giúp, nhưng chưa chứng minh support đã xảy ra. Một support contact được tạo trong ticket/chat workflow hoặc được xác nhận bởi resolver mới là evidence.

### 14.3. Capture friction inline

Khi user cần workaround, portal có thể cho chọn reason code hoặc mở support case đã gắn journey ID. Cần giữ thao tác nhẹ, tránh bắt user điền form dài trong lúc họ đang mắc kẹt.

## 15. Event schema cho intervention và support contact

Ví dụ manual intervention event:

~~~json
{
  "eventId": "evt-manual-001",
  "eventName": "manual.intervention.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T10:20:00Z",
  "source": "platform-operator-workflow",
  "journeyId": "jny-42",
  "interventionId": "int-17",
  "actor": {
    "principalType": "human",
    "roleGroup": "platform-operator"
  },
  "beneficiaryTeamId": "team-rentals",
  "category": "access-binding",
  "classification": "avoidable-workaround",
  "activeEffortMinutes": 12,
  "outcome": "completed"
}
~~~

Ví dụ support contact event:

~~~json
{
  "eventId": "evt-support-001",
  "eventName": "support.contact.created",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T10:22:00Z",
  "source": "support-intake",
  "caseId": "case-88",
  "contactId": "contact-91",
  "journeyId": "jny-42",
  "channel": "office-hours",
  "category": "ci-cd",
  "reasonCode": "secret-ref-invalid",
  "requesterType": "developer",
  "status": "open"
}
~~~

### 15.1. Data minimization

Không đưa raw chat body, ticket description, secret, command output hoặc source code vào event analytics. Lưu reason code và link reference có access control nếu cần điều tra.

### 15.2. Pseudonymous identities

Dùng pseudonymous actor/requester/resolver IDs khi cần cohort/effort attribution. Dashboard product mặc định aggregate, không hiển thị leaderboard cá nhân.

### 15.3. Event time và ingestion time

Giữ occurredAt và ingestedAt để xử lý late events. Event support có thể được ghi sau khi cuộc trao đổi chat đã diễn ra; nếu có thể, ghi thời điểm thực và recordedAt riêng.

## 16. Correlation và data model

Một model phân tích có thể gồm:

- Journey fact: một row cho một parent journey.
- Intervention fact: một row cho mỗi manual intervention.
- Support case fact: một row cho mỗi issue/case.
- Contact fact: một row cho mỗi support interaction.
- Stage fact: một row cho mỗi stage/attempt.
- Identity/team dimension: effective-dated mapping.
- Capability/service dimension: owner, class, platform version.

### 16.1. Correlation IDs

Dùng:
- journeyId cho công việc đầu-cuối.
- operationId cho backend operation.
- interventionId cho manual work.
- caseId cho support issue.
- contactId cho mỗi contact.
- componentId/serviceId cho beneficiary resource.
- teamId cho context.
- traceId cho distributed tracing.

Không dùng caseId thay journeyId: một case có thể ảnh hưởng nhiều journey; một journey có thể tạo nhiều cases.

### 16.2. Data grain

Không join raw interventions và contacts vào journey table rồi đếm trực tiếp mà không aggregate trước; một journey có 4 interventions và 3 contacts sẽ tạo 12 rows. Tạo aggregates theo journey trước khi join.

### 16.3. Effective-dated ownership

Team owner, resolver group và component owner có thể thay đổi. Lưu mapping theo thời điểm event, tránh gán intervention lịch sử cho owner hiện tại.

### 16.4. Outcome model

Journey outcome, support case outcome và intervention outcome là ba trạng thái khác nhau. Case có thể resolved nhưng journey vẫn blocked; intervention có thể completed nhưng service verification chưa pass.

## 17. Support demand chưa được ghi nhận và unmet need

Không phải mọi developer đều mở ticket. Một số tự xử lý workaround, hỏi teammate hoặc bỏ journey.

### 17.1. Tín hiệu phát hiện unmet demand

- Journey dừng lâu ở một stage.
- User retry nhiều lần với cùng reason.
- Nhiều request bị denied cùng một policy reason.
- Operator action xuất hiện mà không có linked request.
- Template được chọn rồi abandon.
- Support contact xuất hiện sau khi journey đã failed.
- Search query không có kết quả hoặc help link được mở nhiều lần.
- Developer quay lại cùng issue trong thời gian ngắn.

### 17.2. Tín hiệu không phải kết luận

Một request pending có thể là bình thường; nhiều retries có thể do user đang thử cấu hình; search không có kết quả có thể do query typo. Dùng sampling/interview để xác minh.

### 17.3. Unmet demand estimate

Có thể tạo một category “potential support need” từ các friction signals. Không cộng nó vào confirmed support cases; hiển thị riêng mức độ confidence và phương pháp ước lượng.

### 17.4. Cần kênh support rõ ràng

Nếu portal không chỉ ra nơi xin trợ giúp, support demand sẽ đi vào DM và không được ghi nhận. Hiển thị owner, support route, expected response và context link.

## 18. Segmentation và phân tích nguyên nhân

Phân nhóm theo:

| Dimension | Câu hỏi |
| --- | --- |
| Capability | Provisioning, template, deploy, catalog nào cần hỗ trợ nhiều? |
| Persona | Developer, owner, SRE, approver có nhu cầu khác nhau? |
| Team maturity | Team mới có nhiều manual steps hơn? |
| Service class | Stateful service có nhiều intervention hơn API stateless? |
| Environment/risk | Production cần human approval nào? |
| Template/platform version | Release nào làm tăng support contacts? |
| Support channel | Ticket, chat, office hours có khác resolution? |
| Reason code | Lý do nào lặp lại? |
| Outcome | Journey completed, assisted, blocked, failed? |
| Ownership | Team/system nào có thể sửa root cause? |

### 18.1. Normalize theo volume

Một team có 100 journeys và 20 contacts có rate 20%; team có 5 journeys và 2 contacts có rate 40%. Cần hiển thị rate cùng volume và uncertainty.

### 18.2. Simpson's paradox

Tổng support rate có thể giảm vì nhiều journey đơn giản hơn, trong khi từng capability đều không cải thiện. Luôn xem breakdown.

### 18.3. Small sample và privacy

Team nhỏ hoặc một resolver duy nhất có thể bị nhận diện. Áp minimum group size, suppression và access controls. Không hiển thị bảng xếp hạng người cần hỗ trợ hoặc người hỗ trợ.

### 18.4. Phân tích theo lifecycle

Support demand của team mới onboard khác support demand của team mature sau platform migration. Dùng cohort và platform version để nhận diện regression.

## 19. Dashboard manual work và support demand

### 19.1. Executive/product overview

- Manual-step journey rate.
- Manual steps per 100 journeys.
- Self-service completion share.
- Assisted journey rate.
- Support cases per 100 journeys.
- Support effort per 100 journeys.
- First-contact resolution.
- Repeat-contact rate.
- Unresolved support demand.

### 19.2. Journey analysis

- Journey completion/blocked/failed/pending.
- Manual interventions theo stage/category.
- Handoff count.
- Rework/retry count.
- Requester effort và support effort.
- Assisted vs self-service.

### 19.3. Support operations

- Contacts by channel/category.
- Time to first response/resolution.
- Escalation rate.
- Case reopen/repeat contact.
- Backlog age.
- Unlinked support contacts.
- Cases without user-unblocked confirmation.

### 19.4. Product opportunity

- Top avoidable manual work.
- Top repeated reason codes.
- Template/API capability gaps.
- Documentation gaps.
- Manual operations with high effort/frequency.
- Automation candidates and owner.

### 19.5. Ví dụ dashboard summary

| Metric | Kỳ này | Kỳ trước | Diễn giải |
| --- | ---: | ---: | --- |
| Eligible journeys | 500 | 430 | Volume tăng |
| Journeys with avoidable manual work | 145 | 150 | Rate giảm từ 34,9% xuống 29% |
| Manual interventions | 260 | 290 | Tổng bước giảm |
| Support cases | 90 | 88 | Volume gần như giữ nguyên |
| Cases per 100 journeys | 18 | 20,5 | Rate giảm |
| Support contacts | 145 | 160 | Ít vòng liên hệ hơn |
| First-contact resolution | 62% | 55% | Cải thiện |
| Assisted completion share | 21% | 25% | Giảm |
| Support effort per 100 journeys | 310 phút | 380 phút | Effort giảm |
| Pending without linked owner | 14 | 9 | Cần xử lý ownership |

Số liệu minh họa. Support case volume có thể gần như không đổi trong khi normalized rate và effort giảm do journey volume tăng; cần đọc cả absolute và normalized values.

## 20. Baseline, target và guardrails

### 20.1. Baseline trước khi đặt target

Thu thập đủ chu kỳ và các kênh support. Kiểm tra:
- Contact capture coverage.
- Journey correlation coverage.
- Manual intervention recording coverage.
- Category consistency.
- Eligible denominator.
- Duplicate cases/contacts.
- Privacy and access policy.

### 20.2. Target theo capability

Standard service creation có thể hướng tới rất ít operator intervention; production IAM change vẫn cần review. Đặt target riêng cho avoidable work, required review và support resolution.

### 20.3. Không đặt target “zero support”

Zero support có thể có nghĩa developer không biết cách xin trợ giúp. Mục tiêu nên là giảm support lặp lại do friction, tăng resolution và tăng self-service completion.

### 20.4. Guardrail metrics

Khi manual steps/support demand giảm, kiểm tra:
- Unauthorized access.
- Policy bypass/exception.
- Misconfigured resource.
- Deployment failure/incident.
- Security findings.
- False success.
- User satisfaction and trust.
- Unresolved/abandoned journeys.

### 20.5. Deflection guardrail

Nếu bot trả lời để user không mở ticket, cần xác minh task đã hoàn tất. Theo dõi helpfulness/resolution, repeat search/contact và abandonment sau câu trả lời.

## 21. Ưu tiên automation và cải tiến

Một cơ hội cải tiến có thể được đánh giá theo:

~~~text
Opportunity priority =
  frequency of the manual step
  x affected journey volume
  x effort or delay impact
  x confidence that the step is avoidable
  / implementation cost and risk
~~~

Đây là heuristic để sắp xếp backlog, không phải công thức giá trị tuyệt đối.

### 21.1. Automation candidates

- Auto-provision resource qua self-service API.
- Tự resolve owner/approver từ catalog.
- Sinh repository/CI config từ template.
- Tự gắn secret references theo policy.
- Preflight validation trước submit.
- Tự động kiểm tra readiness và smoke tests.
- Hiển thị status và next action theo reason code.
- Đồng bộ metadata giữa catalog, SCM và deployment system.

### 21.2. Documentation/UX candidates

- Contextual help tại field gây lỗi.
- Template comparison và examples.
- Error messages có reason, owner và remediation.
- Progress timeline cho async operation.
- Search docs theo capability/service class.
- Hướng dẫn support route ngay trong portal.

### 21.3. Governance candidates

- Policy-as-code và pre-approved low-risk paths.
- Approval routing theo ownership.
- Evidence auto-collection.
- Delegated approvals trong scope.
- Exception workflow có expiry/audit.

### 21.4. Không tự động hóa judgment không thể chuẩn hóa

Nếu quyết định cần đánh giá data sensitivity hoặc business risk, tự động hóa việc thu thập evidence và routing; giữ người có thẩm quyền đưa ra quyết định.

## 22. Experimentation: xác minh support demand có giảm thật

Ví dụ hypothesis:

“Thêm owner và next action trực tiếp vào policy denial message sẽ giảm support cases thuộc nhóm access/policy trên 100 journeys, tăng blocked-to-resolved rate và không làm tăng policy bypass.”

### 22.1. Primary metrics

- Support cases per 100 eligible journeys.
- Manual intervention rate.
- Support effort per 100 journeys.
- Blocked-to-resolved conversion.
- Self-service completion share.

### 22.2. Guardrails

- Unauthorized access.
- Incorrect policy decisions.
- Abandoned journeys.
- Repeat contacts.
- Developer satisfaction.
- False self-service classification.

### 22.3. Experiment unit

Nếu team chia sẻ docs/template, thử theo team hoặc cohort. Với portal help text, có thể staged rollout. Ghi contamination và các thay đổi đồng thời.

### 22.4. Không kết luận từ ticket count trước/sau

Ticketing channel có thể thay đổi, support intake có thể được cải tiến, hoặc số journeys tăng. Normalize theo eligible opportunities và kiểm tra capture coverage.

## 23. Privacy và responsible support analytics

Support records thường chứa nội dung nhạy cảm: error logs, repo names, security findings, user identifiers và đôi khi secrets.

### 23.1. Data minimization

Analytics cần:
- Category/reason code.
- Channel type.
- Journey/case/contact reference.
- Role group.
- Effort/duration.
- Outcome.
- Capability/team context theo scope.

Không đưa raw chat transcripts, ticket body, secret, tokens, source code hoặc customer data vào dataset analytics mặc định.

### 23.2. Purpose limitation

Dùng dữ liệu để cải thiện platform và support process. Không dùng để xếp hạng developer theo số ticket, hay xếp hạng support engineer theo số case đóng.

### 23.3. Pseudonymization và aggregation

Dùng pseudonymous IDs khi cần link journey/case; aggregate theo team/capability. Hạn chế quyền xem raw support content và audit access.

### 23.4. Retention

Raw support content, interaction metadata, aggregate metrics và security incidents có retention khác nhau. Giữ raw content theo support policy; chỉ giữ derived category/effort cần cho product analytics trong thời hạn đã định.

### 23.5. Access controls

Resolver có thể cần đọc nội dung case; product analyst thường chỉ cần reason code, category và outcome. Tách quyền theo purpose.

## 24. Data quality và metric governance

Kiểm tra:
- Unique journey/case/contact/intervention IDs.
- Duplicate/reopened cases.
- Journey-to-case correlation coverage.
- Support channels coverage.
- Manual intervention capture coverage.
- Actor/beneficiary/resolver classification.
- Category/reason-code completeness.
- Active effort vs wall-clock duration.
- Event timestamp and ingestion lag.
- Effective-dated team/ownership mapping.
- Outcome resolution semantics.
- Denominator and opportunity snapshot.
- Privacy classification and access audit.

### 24.1. Missing channel coverage

Nếu chat/office hours không được ghi nhận, support demand sẽ thấp giả. Công bố capture coverage và không so sánh các kỳ có cách ghi nhận khác nhau mà không hiệu chỉnh.

### 24.2. Duplicate and reopened cases

Một case có thể được reopen hoặc tạo ticket follow-up. Định nghĩa case identity và repeat-contact window. Không đếm reopened status như issue mới nếu cùng vấn đề.

### 24.3. Metric versioning

Nếu taxonomy đổi, mapping reason code cũ/mới phải rõ. Nếu manual step definition thay đổi, tạo metric version và annotate time series.

### 24.4. Metric owner

Platform product owner chịu trách nhiệm metric meaning/action; support lead xác nhận case/contact semantics; domain owners xác nhận manual operation; analytics/data owner đảm bảo model/quality.

## 25. Runbooks khi manual work hoặc support demand tăng

### 25.1. Nhiều request cần operator tạo resource hộ

1. Xác định capability và service class.
2. Kiểm tra API/self-service contract có hỗ trợ use case không.
3. Xem policy/quota reason và owner.
4. Phân biệt mandatory approval với workaround.
5. Đề xuất API/controller hoặc guided flow.
6. Theo dõi assisted rate và resource correctness sau cải tiến.

### 25.2. Support contact tăng ở bước CI bootstrap

1. Segment theo template/platform version.
2. Phân loại runner, secret reference, permission và workflow errors.
3. Đối chiếu CI source events với support cases.
4. Kiểm tra examples và preflight validation.
5. Sửa template/diagnostics hoặc integration.
6. Đo cases per 100 journeys và repeat-contact rate.

### 25.3. Ticket giảm nhưng journey abandonment tăng

1. Kiểm tra support channel/capture coverage.
2. Xem pending/abandoned journey theo stage.
3. Kiểm tra help links và discoverability.
4. Interview/sample developer trong cohort bị ảnh hưởng.
5. Cải thiện route to help và next actions.
6. Không tuyên bố support demand giảm khi unresolved need tăng.

### 25.4. Manual interventions không có journey link

1. Xác định operation source và actor role group.
2. Tạo correlation/reference khi có thể.
3. Phân loại intervention type.
4. Reconcile với request/case records.
5. Thêm event capture vào operator workflow.
6. Theo dõi unlinked intervention rate.

### 25.5. Support effort tăng dù case count giảm

1. Xem case complexity và escalations.
2. Phân tích active effort theo role/category.
3. Kiểm tra repeat contacts và reopen.
4. Xác định incident/exception mix.
5. Tách effort bắt buộc khỏi avoidable toil.
6. Điều chỉnh staffing hoặc cải tiến root cause.

## 26. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ đếm ticket | Bỏ sót chat/office hours | Multi-channel support metadata |
| Coi mọi click là manual step | Phóng đại toil | Chỉ tính qualifying human work |
| Gộp approval với workaround | Động cơ bỏ control | Tách required decision/avoidable work |
| Đếm contact thành case | Issue volume bị thổi phồng | Separate case/contact grain |
| Ticket đóng = user unblocked | False resolution | Capture outcome/confirmation |
| Deflection = success | User vẫn mắc kẹt | Task completion/resolution guardrail |
| Mục tiêu zero support | Ngăn user hỏi trợ giúp | Reduce repetitive friction, preserve help |
| Không normalize theo journeys | So sánh sai khi volume đổi | Rate per 100 eligible journeys |
| Không đo requester effort | Bỏ phần việc developer | Effort sampling/feedback |
| Không ghi operator actions | Self-service giả | Intervention events |
| Manual step count là KPI duy nhất | Một bước rủi ro bị xem như xấu | Effort/risk/outcome breakdown |
| Không phân loại mandatory | Tự động hóa sai chỗ | Mandatory vs avoidable taxonomy |
| Join raw tables trực tiếp | Fan-out đếm trùng | Aggregate by journey first |
| Chỉ lấy ticket system | Support rate thấp giả | Channel coverage |
| Raw chat vào analytics | Privacy/security exposure | Minimal metadata/restricted source |
| Xếp hạng người hỏi support | Mất niềm tin | Aggregate product analytics |
| Xếp hạng resolver theo case closed | Khuyến khích đóng case sớm | Resolution quality/effort |
| Không link case với journey | Không tìm được friction stage | Correlation IDs |
| Unknown ép vào category | Root cause sai | Unknown + follow-up |
| Giảm ticket nhưng abandonment tăng | Unmet need bị che | Joint support/completion metrics |
| Tự động hóa mọi approval | Policy risk | Risk-based automation |
| Taxonomy đổi âm thầm | Trend mất comparability | Versioned taxonomy/metrics |
| Không có owner cho root cause | Vấn đề lặp lại | Action owner and review loop |

## 27. Bài thực hành: đo manual work và support demand cho Rental App

**Bối cảnh:** IDP của Rental App có 500 journeys trong tháng, gồm service creation, provisioning và deployment:
- 300 journeys hoàn tất qua self-service không cần operator intervention.
- 100 journeys hoàn tất với hướng dẫn hoặc review.
- 60 journeys cần operator thay đổi resource/config.
- 25 journeys đang pending/unknown.
- 15 journeys failed/cancelled.
- 90 support cases được ghi nhận, tạo ra 145 contacts.
- 210 manual interventions; trong đó 80 là required approvals/reviews, 90 là avoidable workarounds và 40 chưa phân loại.
- 420 giờ active effort của platform/support roles.
- 30 operator actions chưa liên kết được với journey ID.

### 27.1. Nhiệm vụ A — Phân loại

1. Tách required human decisions và avoidable workarounds.
2. Phân biệt guided, reviewed, intervened và executed-for-user.
3. Xác định case/contact/intervention/journey grains.
4. Xác định 40 intervention chưa phân loại cần xử lý thế nào.
5. Phân loại 30 operator actions chưa link.

### 27.2. Nhiệm vụ B — Tính metric

1. Tính self-service completion share trên 500 journeys.
2. Tính assisted completion share nếu guided/reviewed và operator-intervened là hai nhóm không overlap.
3. Tính support cases per 100 journeys.
4. Tính contacts per 100 journeys.
5. Tính manual interventions per 100 journeys.
6. Tính support effort per 100 journeys.
7. Giải thích tại sao không tính 80 required approvals là avoidable toil.

### 27.3. Nhiệm vụ C — Root cause

1. Phân nhóm 90 avoidable workarounds theo access, template, CI, provisioning, policy và documentation.
2. Chọn 3 cơ hội automation có tần suất/effort cao.
3. Xác định support demand chưa được ghi nhận.
4. Thiết kế correlation từ support case tới journey/stage.
5. Chọn primary và guardrail metrics cho một experiment.

### 27.4. Nhiệm vụ D — Governance

1. Thiết kế privacy-safe intervention event.
2. Định nghĩa reason code taxonomy.
3. Quy định minimum group size và access tới raw support data.
4. Đặt metric owner cho manual work/support.
5. Viết runbook khi ticket giảm nhưng abandonment tăng.

### 27.5. Đáp án định hướng

- Self-service completion share = 300/500 = **60%**.
- Assisted completion share = 160/500 = **32%** nếu 100 guided/reviewed và 60 operator-intervened không overlap.
- Pending/unknown = 25/500 = **5%**.
- Failed/cancelled = 15/500 = **3%**.
- Support cases per 100 journeys = 90/500 × 100 = **18**.
- Contacts per 100 journeys = 145/500 × 100 = **29**.
- Manual interventions per 100 journeys = 210/500 × 100 = **42**.
- Support effort per 100 journeys = 420 giờ/500 × 100 = **84 giờ**.
- 80 required approvals/reviews thuộc human governance work; chỉ đưa vào avoidable toil nếu evidence cho thấy quy trình không cần thiết hoặc bị lặp lại do lỗi.
- 40 unclassified interventions và 30 unlinked operator actions là data-quality gaps; cần điều tra, không tự gán vào self-service hoặc avoidable category.
- Nếu guided/reviewed và operator intervention overlap, phải deduplicate theo journey ID trước khi tính assisted share.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Manual step có đồng nghĩa mọi click của con người?  
**Đáp án:** Không. Chỉ tính công việc con người phải làm thêm/ngoài luồng chuẩn theo taxonomy.

**Câu 2.** Approval production có luôn là avoidable toil?  
**Đáp án:** Không. Có thể là control bắt buộc; đo riêng decision/wait/effort.

**Câu 3.** Ticket count giảm chứng minh support demand giảm?  
**Đáp án:** Không. Hỗ trợ có thể chuyển sang chat/office hours hoặc unmet demand tăng.

**Câu 4.** Contact và case khác nhau thế nào?  
**Đáp án:** Một case có thể có nhiều contacts.

**Câu 5.** Journey completed có thể vẫn assisted?  
**Đáp án:** Có. Outcome và assistance classification là hai dimension riêng.

**Câu 6.** Deflection có đồng nghĩa self-service success?  
**Đáp án:** Không. Cần xác minh task completion/resolution.

**Câu 7.** Vì sao cần manual effort ngoài step count?  
**Đáp án:** Vì các bước có độ dài và số người tham gia khác nhau.

**Câu 8.** Platform operator tạo resource hộ có được tính self-service?  
**Đáp án:** Không. Đó là assisted execution.

**Câu 9.** Có nên gộp required review và workaround?  
**Đáp án:** Không. Chúng có mục đích/risk khác nhau.

**Câu 10.** Một journey có nhiều interventions và contacts được đếm thế nào?  
**Đáp án:** Một journey, nhiều intervention/contact records; giữ đúng grain.

**Câu 11.** Vì sao cần link support case với journey?  
**Đáp án:** Để biết friction xảy ra ở stage/capability nào.

**Câu 12.** Một support case đóng có nghĩa user đã unblock?  
**Đáp án:** Chưa chắc. Cần resolution outcome hoặc evidence tiếp tục journey.

**Câu 13.** Có nên ingest toàn bộ chat transcript vào analytics?  
**Đáp án:** Không. Dùng metadata/reason codes tối thiểu và giữ raw content theo quyền riêng.

**Câu 14.** Vì sao cần normalized support rate?  
**Đáp án:** Để so sánh khi journey volume thay đổi.

**Câu 15.** Manual step count giảm có luôn tốt?  
**Đáp án:** Không nếu bỏ mất approval hoặc verification cần thiết.

**Câu 16.** Unknown intervention nên gán category nào?  
**Đáp án:** Giữ unknown và điều tra; không đoán.

**Câu 17.** Ticket giảm nhưng abandonment tăng nghĩa là gì?  
**Đáp án:** Có thể người dùng không tìm được support; cần kiểm tra unmet demand.

**Câu 18.** Có nên xếp hạng developer theo số support tickets?  
**Đáp án:** Không. Dùng aggregate để cải thiện sản phẩm.

**Câu 19.** Vì sao cần actor, beneficiary và resolver?  
**Đáp án:** Để phân biệt ai thao tác, ai nhận giá trị và ai hỗ trợ.

**Câu 20.** Khi automation làm giảm manual work, cần giữ metric nào?  
**Đáp án:** Completion, correctness, policy/security guardrails, reliability và developer satisfaction.

## 29. Checklist theo dõi manual steps và support demand

- [ ] Manual step, human decision, approval, support contact và automated operation được định nghĩa riêng.
- [ ] Taxonomy có category, reason code, classification và owner.
- [ ] Mandatory controls tách khỏi avoidable workarounds.
- [ ] Journey, intervention, case và contact có grain/ID riêng.
- [ ] Actor, requester, beneficiary, executor, resolver được phân biệt.
- [ ] Manual-step journey rate và steps per journey có denominator rõ.
- [ ] Active effort được tách khỏi wall-clock wait.
- [ ] Handoff, retry, rework và manual intervention được ghi nhận.
- [ ] Support demand được thu thập từ các kênh phù hợp, không chỉ ticket.
- [ ] Support cases và contacts được đếm riêng.
- [ ] Resolution xác nhận user được unblock, không chỉ ticket closed.
- [ ] Self-service, guided, reviewed, intervened và executed-for-user được phân loại.
- [ ] Deflection không được coi là success nếu journey chưa hoàn tất.
- [ ] Support demand được normalize theo eligible journeys/opportunities.
- [ ] Unmet demand signals được xác minh, không cộng như confirmed cases.
- [ ] Event schema có journeyId/caseId/contactId/interventionId.
- [ ] Raw chat/ticket content không vào analytics mặc định.
- [ ] Pseudonymization, aggregation, access và retention được định nghĩa.
- [ ] Data quality theo dõi channel coverage, unlinked events và unknown category.
- [ ] Dashboard có volume, normalized rate, effort, resolution và completion.
- [ ] Automation backlog ưu tiên theo frequency, effort, impact, confidence và risk.
- [ ] Required approval/security controls không bị bỏ để đạt zero manual work.
- [ ] Experiments có primary metrics và guardrails.
- [ ] Metric/taxonomy có version, owner và review cadence.
- [ ] STEP 4/readback không đồng nghĩa support telemetry đã triển khai hoặc QA học thuật.

## 30. Tổng kết

**Theo dõi số bước thủ công và nhu cầu hỗ trợ còn lại** giúp nhìn thấy phần công việc con người mà một dashboard completion đơn giản thường bỏ qua. Manual steps phản ánh thao tác ngoài luồng chuẩn, workaround, rework và handoff; support demand phản ánh nhu cầu trợ giúp qua ticket, chat, office hours, escalation hoặc các tín hiệu friction chưa được ghi nhận. Hai nhóm cần được đo theo journey, capability và eligible opportunity.

Một metric framework đáng tin phải phân biệt journey, intervention, support case và contact; phân loại required human decisions với avoidable toil; đo số bước, active effort, wait, repeat contacts và resolution. Self-service completion cần xác minh bằng domain outcome, không chỉ ticket deflection. Journey có thể completed nhưng assisted; ticket có thể closed nhưng user chưa unblock. Những trạng thái này phải được biểu diễn riêng.

Mục tiêu là giảm công việc lặp lại, chuyển hỗ trợ thành hướng dẫn đúng lúc, cải thiện template/API/integration và làm rõ ownership. Đồng thời giữ các approval, security review và expert judgment thực sự cần thiết. Theo dõi completion, quality, privacy, satisfaction và unresolved demand để tránh tạo động cơ che giấu hỗ trợ.

Khi service catalog cung cấp metadata đáng tin, template và self-service API giảm thao tác lặp, workflow ghi nhận intervention/support với correlation rõ, dashboard chỉ ra nguyên nhân và owner, **Internal Developer Platform trở thành sản phẩm nội bộ giúp developer hoàn thành công việc với ít thao tác thủ công có thể tránh, ít vòng hỗ trợ lặp lại và mức tự phục vụ cao hơn mà vẫn giữ guardrails**.
