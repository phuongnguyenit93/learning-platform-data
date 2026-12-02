# Quản lý phiên bản, chủ sở hữu và lịch rà soát tài liệu

Một runbook có thể mô tả đúng quy trình khi được viết nhưng trở nên nguy hiểm sau vài lần đổi kiến trúc, quyền truy cập, dashboard hoặc công cụ triển khai. Người trực mở tài liệu cũ, chạy lệnh đã đổi tham số hoặc gọi nhầm đội chịu trách nhiệm. Một playbook có thể vẫn tồn tại trong kho tài liệu nhưng không ai biết ai được quyền phê duyệt, lần diễn tập gần nhất là khi nào hoặc nội dung nào đã bị thay thế. Trong incident, những khoảng trống này làm chậm quyết định và tăng nguy cơ thao tác sai.

**Quản lý phiên bản, chủ sở hữu và lịch rà soát tài liệu** là năng lực duy trì runbook/playbook chính xác, dễ tìm, có người chịu trách nhiệm và được kiểm tra trong suốt vòng đời. Mỗi tài liệu cần một nguồn chuẩn, phiên bản có thể truy vết, owner chịu trách nhiệm về nội dung và một lịch review phù hợp với rủi ro. Thay đổi quan trọng phải được review và phê duyệt; tài liệu phải được kiểm tra bằng cách mở link, xác minh quyền, chạy qua các bước an toàn hoặc diễn tập khi phù hợp. Khi tài liệu không còn đúng, phải sửa, thay thế hoặc retire có kiểm soát.

Quản lý tài liệu không dừng ở việc ghi ngày “last reviewed”. Một trang được mở và đọc lại nhưng không kiểm tra lệnh, owner, dependency hoặc khả năng thực hiện thì chưa chứng minh được tính sẵn sàng. Một tài liệu có phiên bản mới nhưng không thông báo tới người trực vẫn có thể gây nhầm lẫn. Mục tiêu là để responder tìm đúng hướng dẫn, biết tài liệu áp dụng cho hệ thống nào, tin được trạng thái của nó và thực hiện đúng trong giới hạn authority.

Bài học thuộc chương **Runbook và playbook** của module DEVOPS_INCIDENT_MANAGEMENT. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung này tập trung vào governance và vòng đời của tài liệu ứng cứu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt runbook, playbook, policy, procedure và reference documentation.
2. Chọn một canonical source và quản lý phiên bản có lịch sử thay đổi.
3. Xác định document owner, technical reviewer, approver, maintainer và người sử dụng.
4. Thiết lập trạng thái vòng đời từ draft tới active, review, deprecated và retired.
5. Xây dựng lịch rà soát theo mức độ rủi ro, tần suất thay đổi và hậu quả khi hướng dẫn sai.
6. Xác định các trigger yêu cầu review ngoài lịch định kỳ.
7. Kiểm tra tính chính xác, quyền truy cập, link, lệnh, dependency và khả năng thực hiện.
8. Liên kết version, change record, incident và kết quả diễn tập.
9. Thông báo thay đổi và ngăn responder dùng nhầm tài liệu lỗi thời.
10. Đo freshness, coverage, review compliance và khả năng sử dụng của tài liệu.

## 1. Runbook và playbook cần được quản lý như một operational control

Runbook/playbook là một phần của hệ thống ứng cứu. Khi responder làm theo hướng dẫn, tài liệu có thể ảnh hưởng trực tiếp tới traffic, dữ liệu, quyền truy cập, hạ tầng và khách hàng. Vì vậy, tài liệu cần owner, quy trình thay đổi, bằng chứng kiểm tra và cơ chế retire.

### 1.1. Phân biệt các loại tài liệu

| Loại | Mục đích | Nội dung thường có |
|---|---|---|
| Runbook | Hướng dẫn xử lý một tình trạng vận hành cụ thể | Điều kiện, chẩn đoán, bước hành động, xác minh, rollback/escalation |
| Playbook | Điều phối một tình huống hoặc nhóm sự cố có nhiều workstream | Trigger, vai trò, decision points, communications, handoff |
| Procedure/SOP | Quy trình chuẩn lặp lại | Trình tự, role, approval và record bắt buộc |
| Policy | Quy định và nguyên tắc có thẩm quyền | Phạm vi, nghĩa vụ, quyền, exception |
| Reference | Thông tin tra cứu | Architecture, dependency, service map, schema, contact |

Một playbook có thể liên kết nhiều runbook. Ví dụ playbook “Regional service outage” điều phối IC, communications và decision points; các runbook riêng hướng dẫn kiểm tra DNS, traffic shift, database failover hoặc queue recovery.

### 1.2. Tài liệu là một phần của control chain

Một alert chỉ có thể chuyển thành phản ứng tốt nếu người nhận có hướng dẫn phù hợp, truy cập được và có quyền thực hiện. Runbook lỗi thời có thể biến một alert tốt thành hành động nguy hiểm. Do đó, chất lượng tài liệu ảnh hưởng đến:

- Thời gian từ alert tới hành động đầu tiên.
- Tính nhất quán giữa các ca trực.
- Khả năng chuyển giao giữa đội/service.
- Rủi ro thao tác phá hoại hoặc vượt authority.
- Khả năng phục hồi và xác minh.
- Khả năng đào tạo người mới và diễn tập.

### 1.3. Không dùng tài liệu để thay thế quyền hạn

Một runbook có thể mô tả bước failover, revoke credential hoặc restore backup nhưng điều đó không tự cấp quyền thực hiện. Mỗi hành động có tác động phải nêu rõ prerequisite, approval/authority, blast radius, stop condition và verification. Nếu quyền hạn phụ thuộc policy khác, liên kết đến nguồn chuẩn thay vì tự diễn giải khác đi.

## 2. Chọn canonical source và quản lý bản sao

Mỗi tài liệu cần một nguồn chuẩn được xác định. Có thể là repository được version control, knowledge base nội bộ hoặc hệ thống tài liệu có audit/version history. Công cụ cụ thể phụ thuộc tổ chức; nguyên tắc là người dùng biết bản nào có hiệu lực.

### 2.1. Canonical source cần bảo đảm

- Một định danh ổn định cho tài liệu.
- Version/revision và lịch sử thay đổi.
- Owner và trạng thái lifecycle.
- Quyền sửa, review và approve.
- Link có thể truy cập từ incident channel/on-call account.
- Khả năng xem version trước và khôi phục nội dung khi cần.
- Cách thông báo bản mới hoặc trạng thái deprecated.

### 2.2. Tránh nhiều bản sao cạnh tranh

Không duy trì một bản trong wiki, một bản trong repository, một bản PDF gửi qua chat và một bản copy trong ticket mà không có quy tắc đồng bộ. Nếu cần export hoặc mirror:

- Ghi rõ canonical source.
- Đánh dấu bản sao là generated/read-only.
- Hiển thị version và thời điểm export.
- Không sửa nội dung tại bản mirror.
- Có cách nhận biết khi bản mirror đã cũ.

### 2.3. Link bền vững

Alert và incident template nên trỏ tới URL/ID ổn định của tài liệu. Tránh link tới bản preview, file tạm hoặc một commit không còn phù hợp với production. Nếu cần pin version cho một release hoặc migration, ghi rõ điều kiện áp dụng và cách chuyển sang version mới.

### 2.4. Discoverability

Người trực phải tìm được tài liệu bằng:

- Tên service và thành phần.
- Alert name hoặc failure mode.
- Tên user journey.
- Từ khóa symptom phổ biến.
- Incident type hoặc dependency.
- Link từ service catalog/incident tooling.

Tên tài liệu chỉ có mã nội bộ hoặc tên tác giả sẽ khó tìm trong lúc khẩn cấp.

## 3. Định danh và metadata tối thiểu

Một tài liệu cần metadata đủ để người dùng xác định nó có áp dụng cho tình huống hiện tại hay không.

### 3.1. Các trường nên có

| Trường | Ý nghĩa |
|---|---|
| Document ID | Định danh ổn định, không đổi theo tiêu đề |
| Title | Tên mô tả symptom/service/task |
| Document type | Runbook, playbook, procedure hoặc reference |
| Service/component | Phạm vi kỹ thuật/nghiệp vụ |
| Environment/region | Production, staging, region hoặc scope áp dụng |
| Owner | Người/role chịu trách nhiệm nội dung |
| Reviewer/approver | Vai trò review và phê duyệt |
| Version/revision | Bản hiện tại |
| Status | Draft, active, review due, deprecated, retired |
| Created/updated | Thời điểm tạo và thay đổi |
| Last reviewed | Lần review nội dung gần nhất |
| Next review due | Hạn review tiếp theo |
| Criticality | Mức rủi ro nếu nội dung sai hoặc lỗi thời |
| Dependencies | Policy, dashboard, scripts, runbooks liên quan |
| Change history | Nội dung và lý do thay đổi |

### 3.2. Phân biệt updated và reviewed

updated_at là thời điểm nội dung thay đổi. last_reviewed_at là thời điểm owner/reviewer xác minh tài liệu vẫn đúng trong phạm vi đã định. Hai trường này không nhất thiết giống nhau.

Một tài liệu có thể không cần chỉnh sửa sau review. Khi đó, ghi review result và người thực hiện; không giả vờ rằng tài liệu có thay đổi chỉ để cập nhật timestamp.

### 3.3. Phạm vi áp dụng phải rõ

Ví dụ, một runbook failover chỉ áp dụng cho cluster có synchronous replication và đã bật fencing. Nếu tài liệu không nêu prerequisite này, responder có thể dùng nhầm cho một cluster khác. Ghi rõ:

- Version/architecture được hỗ trợ.
- Region/environment.
- Dependency và replication mode.
- Quyền cần có.
- Các trường hợp không áp dụng.

## 4. Quản lý phiên bản

Versioning giúp người đọc biết nội dung nào đang có hiệu lực, thay đổi gì và có thể quay lại bản trước nếu phát hiện lỗi.

### 4.1. Chọn chiến lược version

Có thể dùng một trong các cách:

- **Revision number:** v1, v2, v3; đơn giản cho tài liệu nội bộ.
- **Semantic-style version:** MAJOR.MINOR.PATCH khi cần phân biệt thay đổi không tương thích, nội dung bổ sung và sửa lỗi nhỏ.
- **Repository commit/tag:** commit hash hoặc release tag là nguồn truy vết; cần hiển thị version dễ đọc cho responder.

Không bắt buộc mọi tổ chức dùng SemVer cho tài liệu. Điều quan trọng là quy tắc rõ, có thể áp dụng nhất quán và biết bản nào đang active.

### 4.2. Ví dụ quy ước Semantic-style

| Thay đổi | Version minh họa | Ví dụ |
|---|---|---|
| MAJOR | 1.x → 2.0 | Đổi trình tự failover hoặc authority; bước cũ không còn an toàn |
| MINOR | 1.2 → 1.3 | Thêm nhánh xử lý một failure mode mới |
| PATCH | 1.2.1 → 1.2.2 | Sửa typo, link, label hoặc làm rõ câu chữ không đổi hành vi |

Đây là quy ước minh họa. Nếu một “sửa câu chữ” làm thay đổi ý nghĩa lệnh hoặc quyết định, phải phân loại theo rủi ro thực tế, không gọi là patch nhỏ.

### 4.3. Version của nội dung và version của hệ thống

Một runbook có thể áp dụng cho service version 4.x nhưng bản thân tài liệu đang ở revision 7. Ghi hai thông tin riêng:

- Document revision: phiên bản tài liệu.
- Applicability: service/cluster/config version mà tài liệu hỗ trợ.

Không dùng một trường version cho cả hai.

### 4.4. Change log

Mỗi thay đổi đáng kể nên ghi:

- Revision.
- Ngày.
- Người thay đổi.
- Reviewer/approver.
- Lý do.
- Tóm tắt thay đổi.
- Failure mode hoặc incident liên quan.
- Migration/deprecation note.

Change log nên mô tả ảnh hưởng đối với responder, ví dụ “Bổ sung xác minh replication fencing trước promote”, thay vì chỉ ghi “updated content”.

## 5. Quy trình thay đổi tài liệu

Thay đổi runbook/playbook nên đi qua một quy trình nhẹ nhưng có thể truy vết.

### 5.1. Các bước cơ bản

1. Tạo change request từ incident, postmortem, diễn tập, service change hoặc review định kỳ.
2. Xác định tài liệu, owner và phạm vi ảnh hưởng.
3. Sửa nội dung trong canonical source.
4. Peer review bởi người hiểu service và người hiểu quy trình vận hành.
5. Kiểm tra lệnh, link, permission, dependency và prerequisite.
6. Phê duyệt theo criticality/authority.
7. Publish version mới và ghi change log.
8. Thông báo tới người dùng tài liệu và cập nhật link phụ thuộc.
9. Kiểm tra lại trong môi trường phù hợp hoặc diễn tập.

### 5.2. Thay đổi khẩn cấp

Trong incident, có thể cần sửa nhanh một bước sai hoặc thêm cảnh báo nguy hiểm. Khi quy trình emergency documentation được phép:

- Ghi rõ đây là emergency change.
- Chỉ định người có authority phê duyệt.
- Gắn thời điểm và phạm vi áp dụng.
- Nêu bước cũ nào không còn được dùng.
- Thông báo trực tiếp tới incident responders.
- Đặt hạn post-review để hoàn thiện kiểm tra và change log.

Không để một chỉnh sửa tạm thời trở thành hướng dẫn vĩnh viễn mà không được review.

### 5.3. Review nội dung thay đổi

Reviewer cần kiểm tra:

- Tính đúng kỹ thuật.
- Tính an toàn và authority.
- Tính rõ ràng với người trực không phải tác giả.
- Các điều kiện tiên quyết và stop condition.
- Tác động lên các runbook/playbook phụ thuộc.
- Khả năng rollback/restore và verification.
- Tính nhất quán với policy hiện hành.

Một reviewer chỉ kiểm tra ngữ pháp không đủ cho một runbook có lệnh production.

## 6. Xác định chủ sở hữu và vai trò

Không có owner rõ ràng, tài liệu dễ stale khi team đổi tên, người viết chuyển việc hoặc service ownership thay đổi.

### 6.1. Các vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Document Owner | Chịu trách nhiệm cuối cùng về độ chính xác, phạm vi, lịch review và trạng thái |
| Technical Maintainer/Author | Cập nhật các bước kỹ thuật, lệnh, telemetry và dependency |
| Operational Reviewer | Kiểm tra khả năng sử dụng trong điều kiện trực/incident |
| Approver | Phê duyệt thay đổi theo policy và criticality |
| Service Owner | Xác nhận architecture, service boundary và ownership |
| Security/Data/DB Owner | Review các bước ảnh hưởng access, dữ liệu, database hoặc evidence |
| On-call User | Dùng tài liệu, báo lỗi, đề xuất cập nhật |
| Documentation Steward | Hỗ trợ taxonomy, metadata, discoverability và lifecycle |

Một người có thể kiêm nhiều vai trò ở đội nhỏ. Nhưng trách nhiệm owner và authority vẫn phải được nêu rõ.

### 6.2. RACI minh họa

| Hoạt động | Owner | Technical maintainer | Reviewer | Approver | On-call user |
|---|---|---|---|---|---|
| Tạo/sửa nội dung | A | R | C | I | C |
| Kiểm tra kỹ thuật | A | R | R/C | I | C |
| Phê duyệt critical runbook | R | C | C | A | I |
| Đặt lịch review | A/R | C | I | I | I |
| Báo lỗi tài liệu | A | R | C | I | R |
| Retire tài liệu | R | C | C | A | I |

RACI chỉ là ví dụ; tổ chức cần xác định một accountable owner cho mỗi hoạt động, tránh nhiều người cùng nghĩ người khác sẽ chịu trách nhiệm.

### 6.3. Owner là role, không chỉ là tên cá nhân

Metadata nên ghi:

- Team/role chịu trách nhiệm.
- Primary contact hoặc group.
- Backup owner.
- Cách chuyển giao khi owner rời team.

Tên cá nhân có thể hữu ích để liên hệ, nhưng ownership phải tồn tại qua thay đổi nhân sự.

### 6.4. Ownership theo domain

Một playbook có thể liên quan nhiều service. Chọn một coordinating owner cho toàn playbook và ghi technical owner của từng nhánh. Không giả định owner của service A có quyền phê duyệt thao tác trên service B.

## 7. Phân loại criticality để đặt yêu cầu governance

Không phải tài liệu nào cũng cần cùng cadence hoặc approval. Mức kiểm soát phải tương xứng với hậu quả nếu hướng dẫn sai.

### 7.1. Ví dụ phân loại

| Criticality | Ví dụ | Yêu cầu quản lý gợi ý |
|---|---|---|
| Critical | Data restore, payment integrity, security containment, regional failover | Owner rõ, peer review chuyên môn, approval, test/diễn tập và review thường xuyên |
| High | Service degradation, queue recovery, deployment rollback | Owner và reviewer, kiểm tra sau change/incident, review theo lịch ngắn hơn |
| Medium | Capacity investigation, routine dependency troubleshooting | Owner, version history, review định kỳ và sau thay đổi |
| Low | Reference/FAQ ít ảnh hưởng trực tiếp tới thao tác | Owner, link check và review theo mức thay đổi |

Đây là mô hình tham khảo; dùng classification và policy nội bộ nếu đã có.

### 7.2. Rủi ro khi xác định criticality

Đánh giá theo:

- Mức độ ảnh hưởng nếu hướng dẫn sai.
- Khả năng gây mất dữ liệu hoặc side effect không thể đảo ngược.
- Security/privacy/safety/regulatory implications.
- Phạm vi blast radius.
- Mức độ khẩn cấp và tần suất sử dụng.
- Khả năng tự phát hiện lỗi trong tài liệu.
- Mức độ phụ thuộc vào con người hoặc thao tác thủ công.

Một tài liệu hiếm khi dùng nhưng hướng dẫn restore financial ledger vẫn có criticality cao.

## 8. Thiết lập lịch rà soát theo rủi ro

Lịch review phải phù hợp với criticality, tốc độ thay đổi và hậu quả khi nội dung stale. Không nên chọn một chu kỳ duy nhất cho mọi tài liệu.

### 8.1. Ví dụ cadence tham khảo

| Criticality | Cadence tham khảo | Điều kiện bổ sung |
|---|---|---|
| Critical | Mỗi 3 tháng | Review ngay sau incident, drill, architecture/permission change |
| High | Mỗi 6 tháng | Review sau change ảnh hưởng bước xử lý hoặc dependency |
| Medium | Mỗi 12 tháng | Review khi service/API/tooling thay đổi |
| Low | Mỗi 12–24 tháng | Kiểm tra link/owner và review khi có thay đổi |

Các khoảng thời gian trên chỉ là ví dụ để thiết kế policy. Owner và governance lead cần điều chỉnh theo risk, compliance requirement và khả năng vận hành. Một tài liệu critical có thể cần review thường xuyên hơn; một reference ổn định có thể cần ít hơn.

### 8.2. Review theo sự kiện

Không chờ tới ngày đến hạn nếu có:

- Incident/postmortem phát hiện hướng dẫn sai, thiếu hoặc khó dùng.
- Diễn tập thất bại hoặc responder không hoàn thành được bước.
- Service architecture, dependency hoặc data flow thay đổi.
- API, CLI, dashboard, alert hoặc script được thay đổi.
- Permission model, IAM role hoặc on-call ownership thay đổi.
- Backup, replication, failover hoặc recovery strategy thay đổi.
- Policy Security/Privacy/Compliance thay đổi.
- Service chuyển region, tenant model hoặc deployment platform.
- Vendor/provider thay đổi hành vi hoặc contract.
- Link bị lỗi, script bị xóa hoặc tool không còn được hỗ trợ.

### 8.3. Review theo lịch và review sau change

Review định kỳ kiểm tra tài liệu có còn đúng không. Review sau change kiểm tra nội dung có bị ảnh hưởng bởi một thay đổi cụ thể không. Hai cơ chế bổ sung cho nhau.

Ví dụ: lịch review sáu tháng không có nghĩa được phép chờ sáu tháng sau khi database đổi replication mode làm runbook failover không còn an toàn.

## 9. Quy trình review có bằng chứng

Review phải kiểm tra nội dung và khả năng thực hiện, không chỉ mở trang và xác nhận “đã đọc”.

### 9.1. Checklist review nội dung

- Tên, mục tiêu và phạm vi có còn đúng?
- Service/component và version applicability có đúng?
- Trigger/entry criteria có rõ?
- Preconditions, permissions và approvals có đúng?
- Lệnh, API, parameter và script có còn tồn tại?
- Dashboard, alert và log query có hoạt động?
- Dependency/contact/owner có còn chính xác?
- Các bước có thứ tự và expected output rõ?
- Stop condition, rollback và escalation có phù hợp?
- Recovery verification có đo business outcome?
- Có cảnh báo rủi ro dữ liệu, security và privacy?
- Các link và tài liệu liên quan có còn hiệu lực?

### 9.2. Kiểm tra thực thi

Tùy criticality:

- Đọc walkthrough cùng một responder không phải tác giả.
- Chạy các lệnh read-only trong môi trường phù hợp.
- Kiểm tra link và permission bằng account on-call.
- Chạy script trong staging/test environment.
- Tabletop exercise với decision points.
- Game day/failure injection có kiểm soát.
- Restore/failover drill theo quy trình được phê duyệt.

Không chạy destructive production action chỉ để “test runbook”. Test phải có environment, authority, scope, stop condition và recovery plan.

### 9.3. Ghi review result

Review record nên có:

- Document ID và version đã review.
- Reviewer và ngày.
- Scope/sections đã kiểm tra.
- Cách kiểm chứng (desk review, command test, drill).
- Kết quả: pass, pass with actions, fail, blocked.
- Findings và action owner.
- Hạn xử lý và ngày review lại.

Nếu review không thể kiểm tra một dependency, ghi blocked/unknown và tạo action. Không đánh dấu pass chỉ vì không có thời gian.

## 10. Trạng thái vòng đời của tài liệu

Dùng lifecycle state rõ để người dùng biết có thể tin và sử dụng tài liệu hay không.

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Draft | Đang soạn, chưa phê duyệt | Không dùng làm hướng dẫn production |
| In review | Đang được review | Chỉ reviewer/author làm việc |
| Approved | Đã được phê duyệt, chờ publish hoặc rollout | Chưa coi là active nếu chưa phát hành |
| Active | Bản chuẩn hiện hành | Có thể sử dụng trong phạm vi ghi rõ |
| Review due | Đến hạn rà soát | Owner phải review; có thể tiếp tục dùng theo policy và risk |
| Overdue | Quá hạn review | Hiển thị cảnh báo và xử lý theo criticality |
| Deprecated | Có bản thay thế hoặc không khuyến nghị dùng | Hiển thị replacement link và hạn retire |
| Retired | Không còn hiệu lực | Không dùng để ứng cứu; giữ history theo policy |
| Archived | Lưu trữ phục vụ truy vết | Read-only, không xuất hiện như hướng dẫn hiện hành |

Không dùng “review due” như đồng nghĩa “invalid”. Policy phải quy định tài liệu critical quá hạn sẽ bị xử lý thế nào, ví dụ yêu cầu owner xác nhận trước khi dùng.

### 10.1. Chuyển trạng thái

Mỗi transition nên có điều kiện:

- Draft → In review: có author, owner và phạm vi.
- In review → Approved: review đạt và findings critical được xử lý.
- Approved → Active: version publish, link và audience được thông báo.
- Active → Review due/Overdue: tới hạn theo policy.
- Active → Deprecated: có replacement hoặc quyết định ngừng sử dụng.
- Deprecated → Retired: người dùng đã được chuyển đổi, link cũ có redirect/notice.
- Retired → Archived: lịch sử được lưu theo retention.

### 10.2. Hiển thị trạng thái nổi bật

Tài liệu deprecated/retired cần có banner hoặc metadata rõ ở đầu trang. Không chỉ đổi trạng thái trong một bảng registry mà để người trực mở trang cũ không nhận ra.

## 11. Quản lý tài liệu phụ thuộc lẫn nhau

Runbook thường tham chiếu:

- Alert rule và dashboard.
- Script/CLI/API.
- Service catalog và architecture diagram.
- Access policy/IAM role.
- Change procedure.
- Backup/restore policy.
- Incident communications template.
- Runbook của dependency hoặc downstream team.

### 11.1. Dependency map

Ghi những tài liệu hoặc thành phần phụ thuộc vào mỗi runbook. Khi API/CLI/alert thay đổi, có thể xác định tài liệu nào cần review.

Ví dụ:

| Thành phần thay đổi | Tài liệu cần rà soát |
|---|---|
| Alert name/label | Alert runbook, dashboard index, incident template |
| Database topology | Failover, backup, connection troubleshooting |
| IAM role | Access recovery, break-glass, security response |
| Queue consumer group | Backlog, replay, DLQ handling |
| Deployment pipeline | Rollback, canary, release incident playbook |
| Payment provider API | Payment reconciliation, timeout/unknown outcome |

### 11.2. Broken-link và reference check

Có thể tự động kiểm tra:

- Link nội bộ.
- File/script tồn tại.
- Alert name tồn tại.
- Dashboard UID còn hợp lệ.
- Service owner/contact còn tồn tại.
- Metadata bắt buộc không rỗng.

Automated link check không chứng minh nội dung đích đúng hoặc người trực có quyền truy cập. Cần kiểm tra bằng account/role thực tế.

## 12. Quản lý lệnh và script trong runbook

Các hướng dẫn có thể thực thi cần mức kiểm soát cao hơn nội dung giải thích thông thường.

### 12.1. Mỗi command cần có ngữ cảnh

- Mục đích.
- Environment/region.
- Preconditions.
- Role/permission cần thiết.
- Read-only hay mutation.
- Expected output.
- Cách xác minh.
- Rủi ro/side effect.
- Stop condition.
- Rollback/recovery path.

### 12.2. Tách lệnh kiểm tra và lệnh thay đổi

Đánh dấu rõ:

- Read-only inspection.
- Reversible change.
- Potentially disruptive action.
- Destructive/irreversible action.

Không để một block command trộn truy vấn read-only với thao tác xóa, promote, revoke hoặc restore mà không có phân cách và approval.

### 12.3. Không lưu secret trong tài liệu

Runbook nên tham chiếu secret manager hoặc access workflow, không chứa:

- Password/token.
- Private key.
- API secret.
- Recovery code.
- Raw payment credentials.

Định nghĩa cách truy cập có audit và break-glass theo policy.

### 12.4. Version compatibility

Ghi phiên bản CLI/API/schema cần thiết. Nếu script phụ thuộc service version hoặc flag, nêu cách kiểm tra compatibility trước khi chạy. Không giữ lệnh cũ chỉ vì nó vẫn xuất hiện trong một trang archived.

## 13. Phối hợp với change management và release

Một thay đổi production có thể làm runbook lỗi thời ngay khi release hoàn tất.

### 13.1. Documentation impact trong change request

Change request nên hỏi:

- Runbook/playbook nào bị ảnh hưởng?
- Alert/dashboard/metric name có đổi?
- CLI/API/parameter có đổi?
- IAM/permission có đổi?
- Rollback/restore procedure có đổi?
- Service owner/on-call có đổi?
- Tài liệu nào cần cập nhật trước release?

### 13.2. Documentation as part of Definition of Done

Với thay đổi ảnh hưởng vận hành, tiêu chí hoàn tất có thể yêu cầu:

- Runbook cập nhật và được review.
- Alert metadata/link đã kiểm tra.
- Dashboard và service catalog đã cập nhật.
- On-call được thông báo.
- Recovery/rollback path đã được thử khi phù hợp.

Không phải mọi code change đều cần sửa runbook. Nhưng change owner phải đánh giá impact và ghi kết quả.

### 13.3. Đồng bộ version và rollout

Nếu tài liệu mới chỉ áp dụng sau khi service version mới được triển khai, nêu rõ compatibility window. Trong rollout hỗn hợp, runbook cần chỉ dẫn cách nhận biết runtime version và chọn bước phù hợp.

## 14. Thông báo và đào tạo người dùng tài liệu

Một version mới không có ích nếu responder vẫn dùng bản cũ.

### 14.1. Thông báo thay đổi

Thông báo cần nêu:

- Document ID/title.
- Version cũ và mới.
- Thời điểm có hiệu lực.
- Thay đổi ảnh hưởng tới responder.
- Bước cũ cần ngừng sử dụng.
- Link canonical.
- Owner/contact cho câu hỏi.

Với thay đổi critical, yêu cầu acknowledgement hoặc briefing theo policy.

### 14.2. Discoverability trong incident workflow

Liên kết tài liệu từ:

- Alert annotations.
- Service catalog.
- Incident type/template.
- On-call handoff.
- Deployment/change record.
- Internal search taxonomy.

Không yêu cầu responder nhớ tên file hoặc folder.

### 14.3. Đào tạo theo thay đổi có rủi ro

Khi playbook thay đổi vai trò, decision authority hoặc thứ tự thao tác, gửi briefing/tabletop. Một email “đã cập nhật tài liệu” có thể không đủ để người trực hiểu một quy trình mới.

## 15. Deprecation, replacement và retirement

Tài liệu cũ cần được xử lý để không xuất hiện như lựa chọn hợp lệ.

### 15.1. Khi nào deprecate?

- Service/component đã ngừng.
- Quy trình được thay bằng workflow mới.
- Command/API không còn hỗ trợ.
- Architecture hoặc dependency thay đổi lớn.
- Có một runbook mới hợp nhất nhiều tài liệu cũ.
- Tài liệu không còn an toàn hoặc không thể xác minh.

### 15.2. Quy trình retire

1. Xác định replacement hoặc lý do không còn cần.
2. Xác định người dùng và link phụ thuộc.
3. Thông báo owner/on-call/stakeholder.
4. Thêm banner deprecated và ngày retire.
5. Redirect link nếu có thể.
6. Gỡ khỏi alert/service catalog/search kết quả active.
7. Lưu bản cũ read-only theo retention.
8. Ghi decision và approver.

### 15.3. Không xóa lịch sử tùy tiện

Tài liệu cũ có thể cần để hiểu một incident, change hoặc quyết định trước đây. Retire khỏi operational use nhưng giữ history theo retention/access policy. Nếu có nội dung nguy hiểm, đặt warning và ngăn người dùng thực thi.

## 16. Review backlog và xử lý tài liệu quá hạn

Review due/overdue cần được quản lý như một backlog có ưu tiên, không chỉ là báo cáo thống kê.

### 16.1. Ưu tiên backlog

Ưu tiên cao khi:

- Criticality cao.
- Tài liệu có lệnh mutation/destructive.
- Service vừa thay đổi architecture/ownership.
- Incident gần đây cho thấy tài liệu sai.
- Tài liệu được gọi bởi page alert.
- Owner không còn tồn tại.
- Có policy/compliance deadline.

### 16.2. Xử lý khi owner không phản hồi

- Escalate tới service owner/manager theo policy.
- Chỉ định interim owner có năng lực.
- Đánh dấu tài liệu review overdue.
- Thêm warning hoặc giới hạn sử dụng nếu rủi ro cao.
- Tạo replacement/update plan có thời hạn.

Không tự gia hạn review date chỉ để dashboard compliance đạt 100%.

### 16.3. Tài liệu không còn được dùng

Usage thấp có thể do tài liệu không cần thiết hoặc do người dùng không tìm thấy. Trước khi retire, kiểm tra alert references, rare but critical failure modes, compliance requirements và drill schedule.

## 17. Đo sức khỏe của hệ thống tài liệu

Metrics giúp owner nhận biết tài liệu nào cần chú ý và governance có hoạt động không.

### 17.1. Coverage

- Tỷ lệ critical service có runbook cho các alert/page chính.
- Tỷ lệ incident type có playbook.
- Tỷ lệ critical runbook có owner và backup owner.
- Tỷ lệ tài liệu có link canonical từ alert/service catalog.
- Tỷ lệ command/action có prerequisite và verification.

### 17.2. Freshness và review compliance

- Tỷ lệ review đúng hạn theo criticality.
- Số tài liệu overdue theo risk.
- Tuổi trung vị của last review.
- Tỷ lệ review có evidence/test.
- Số broken links và stale references.
- Số owner/contact không còn hợp lệ.

### 17.3. Usability

- Thời gian tìm đúng runbook trong diễn tập.
- Tỷ lệ responder hoàn thành task theo tài liệu.
- Số bước phải hỏi tác giả để làm rõ.
- Số lần dùng sai version.
- Findings từ tabletop/game day.
- Feedback của on-call sau incident.

### 17.4. Không tối ưu số liệu hình thức

Một tài liệu được review đúng hạn nhưng không test không đồng nghĩa usable. Một tài liệu ít được mở có thể vẫn rất quan trọng cho sự cố hiếm. Đánh giá cùng criticality, evidence và outcome, không chỉ page views hoặc tỷ lệ review.

## 18. Ví dụ: quản lý runbook database failover

**Bối cảnh giả định:** Runbook database failover được dùng trong incident production. Database chuyển từ asynchronous sang semi-synchronous replication; IAM role và dashboard cũng thay đổi.

### 18.1. Rủi ro

- Lệnh promote cũ có thể chọn replica chưa đủ dữ liệu.
- Người trực thiếu quyền xem replication status mới.
- Dashboard link trỏ tới cluster cũ.
- Owner trong trang tài liệu đã chuyển team.
- Chưa có test cho fencing và split-brain prevention.

### 18.2. Quản lý thay đổi

1. Database Service Owner tạo documentation impact trong change request.
2. Document Owner xác định runbook và playbook liên quan.
3. Database maintainer cập nhật preconditions, replication checks, fencing và promote sequence.
4. Security/IAM reviewer xác minh role mới và break-glass.
5. On-call reviewer thực hiện walkthrough bằng account trực.
6. DBA/Platform tổ chức failover drill trong môi trường kiểm soát.
7. Approver xác nhận evidence và publish version mới.
8. Alert annotations/service catalog cập nhật canonical link.
9. Version cũ chuyển deprecated, ghi replacement link và ngày retire.

### 18.3. Acceptance criteria

- Người trực xác định được cluster/replication mode trước khi hành động.
- Runbook chặn bước promote nếu prerequisite/fencing chưa đạt.
- Dashboard và query mở được với quyền on-call.
- Drill chứng minh không promote replica thiếu dữ liệu theo policy.
- Có owner, backup owner, review date và change history.

## 19. Ví dụ: playbook payment reconciliation

**Bối cảnh giả định:** Playbook xử lý payment timeout được cập nhật sau incident phát hiện unknown commit outcome và duplicate retry.

### 19.1. Thay đổi cần quản lý

- Thêm trạng thái pending/unknown.
- Yêu cầu tra cứu theo logical operation ID và idempotency reference.
- Thay đổi escalation tới Payment Owner.
- Bổ sung cảnh báo không retry mù.
- Liên kết reconciliation dashboard mới.
- Thêm approval trước compensation/refund.

### 19.2. Review và publish

- Payment Owner xác nhận semantics provider/ledger.
- Service Owner kiểm tra caller retry behavior.
- Security/Data reviewer kiểm tra evidence handling và privacy.
- Support Lead kiểm tra wording hướng dẫn khách hàng.
- Incident Commander/approver xác nhận decision authority.
- Tabletop mô phỏng timeout sau khi provider đã capture.

### 19.3. Điều kiện review sớm

- Provider đổi API/idempotency behavior.
- Retention của provider references thay đổi.
- Ledger schema hoặc state machine đổi.
- Support workflow thay đổi.
- Incident mới phát hiện duplicate side effect.

## 20. Mẫu metadata cho runbook/playbook

YAML dưới đây là ví dụ metadata. Thay schema và các giá trị theo document registry của tổ chức.

```yaml
document:
  id: "RB-DB-FAILOVER"
  title: "Database failover - production"
  type: "runbook"
  service: "database-platform"
  scope:
    environments: ["production"]
    regions: ["region-a", "region-b"]
    applicability: "Replication topology v3"

  lifecycle:
    status: "active"
    version: "2.1.0"
    created_at: "2026-04-10"
    updated_at: "2026-11-20"
    published_at: "2026-11-21"
    last_reviewed_at: "2026-11-20"
    next_review_due: "2027-02-20"

  governance:
    criticality: "critical"
    owner_team: "database-platform"
    owner_role: "Database Service Owner"
    backup_owner: "SRE Platform On-call"
    technical_maintainer: "Database Reliability"
    reviewers:
      - "Database Operations"
      - "SRE"
      - "Security/IAM"
    approver_role: "Database Operations Lead"

  dependencies:
    - "DB replication dashboard"
    - "Break-glass access procedure"
    - "Regional failover playbook"
    - "Backup and restore policy"

  verification:
    last_walkthrough: "2026-11-20"
    last_drill: "2026-10-15"
    drill_result: "passed_with_follow_up"
    open_findings:
      - "Clarify replica lag threshold source"

  change_history:
    - version: "2.1.0"
      date: "2026-11-21"
      summary: "Added replication fencing verification"
      change_ref: "CHG-EXAMPLE-104"
      approved_by: "Database Operations Lead"
```

Metadata không nên chứa secret hoặc thông tin nhạy cảm. Owner role, status và review date phải được cập nhật từ nguồn governance chuẩn.

## 21. Mẫu change log và review record

### 21.1. Change log

```yaml
change:
  document_id: "RB-DB-FAILOVER"
  from_version: "2.0.0"
  to_version: "2.1.0"
  changed_at: "2026-11-21T10:00:00Z"
  author_role: "Database Reliability Engineer"
  reviewer_roles:
    - "Database Operations"
    - "SRE"
  approver_role: "Database Operations Lead"
  reason: "Replication topology and fencing procedure changed"
  incident_or_change_refs:
    - "CHG-EXAMPLE-104"
  operational_impact:
    - "New precondition before replica promotion"
    - "Updated dashboard and IAM references"
  migration_note: "Do not use v2.0.0 for topology v3"
```

### 21.2. Review record

```yaml
review:
  document_id: "RB-DB-FAILOVER"
  reviewed_version: "2.1.0"
  reviewed_at: "2026-11-20T15:00:00Z"
  reviewer_role: "Database Operations"
  method:
    - "Content review"
    - "On-call permission check"
    - "Staging walkthrough"
  result: "PASS_WITH_ACTIONS"
  findings:
    - id: "F-01"
      description: "Replica lag threshold needs authoritative source link"
      severity: "medium"
      owner: "Database Service Owner"
      due_date: "2026-12-05"
  next_review_due: "2027-02-20"
```

Review result phải phản ánh đúng phần đã kiểm tra. Nếu finding critical chưa được xử lý, không publish/giữ active theo cách khiến responder nghĩ tài liệu đã an toàn.

## 22. Quy trình review và publish

```mermaid
flowchart TD
    A["Incident, change hoặc lịch review tạo yêu cầu"] --> B["Document Owner xác định scope và criticality"]
    B --> C["Author/Maintainer cập nhật canonical source"]
    C --> D["Technical + Operational review"]
    D --> E{"Findings critical đã xử lý?"}
    E -->|Chưa| F["Giữ draft/in review; giao action owner"]
    F --> C
    E -->|Rồi| G["Approval theo policy"]
    G --> H["Publish version và change log"]
    H --> I["Thông báo người dùng và cập nhật dependency links"]
    I --> J["Walkthrough/drill hoặc post-publish verification"]
    J --> K["Đặt next review date và theo dõi lifecycle"]
```

Với thay đổi khẩn cấp, có thể có đường emergency approval riêng nhưng phải có audit trail và post-review.

## 23. Xử lý khi runbook sai trong lúc incident

Nếu responder phát hiện hướng dẫn không đúng trong incident:

1. Dừng tại bước có rủi ro; không tiếp tục dựa trên lệnh chưa xác minh.
2. Thông báo IC và owner của tài liệu/service.
3. Ghi version, bước, output và điều kiện thực tế.
4. Tìm canonical source hoặc hướng dẫn đã được xác nhận thay thế.
5. Chỉ thực hiện workaround khi authority và domain owner chấp thuận.
6. Sau incident, tạo urgent documentation change và review evidence.
7. Đánh dấu version lỗi/deprecated để ngăn người khác dùng tiếp.

Không âm thầm sửa tài liệu đang được dùng trong incident mà không thông báo người tham gia. Thay đổi có thể làm các responder đang theo version cũ hiểu sai trạng thái.

## 24. Những lỗi thường gặp trong document governance

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Không có canonical source | Nhiều bản khác nhau | Chỉ định nguồn chuẩn và mirror read-only |
| Owner là cá nhân đã rời team | Không ai duy trì | Owner theo role/team và backup |
| Chỉ cập nhật modified date | Không biết nội dung đã được review chưa | Tách updated và reviewed |
| Review chỉ đọc lướt | Lệnh/link/permission vẫn sai | Review evidence và walkthrough |
| Một cadence cho mọi tài liệu | Critical runbook có thể stale lâu | Cadence theo risk và event trigger |
| Review date được gia hạn tự động | Tạo cảm giác an toàn giả | Ghi kết quả và bằng chứng thực |
| Version không có change log | Không biết điều gì đổi | Ghi impact và migration note |
| Bản cũ không được retire | Responder mở nhầm | Banner, redirect và loại khỏi active search |
| Alert link trỏ tới trang tạm | Không tìm được trong incident | Canonical stable URL |
| Lệnh thiếu prerequisite/authority | Gây thao tác sai hoặc vượt quyền | Nêu scope, role, approval, stop condition |
| Không test bằng account on-call | Link/permission có thể 403 | Kiểm tra bằng role thực tế |
| Change không rà soát tài liệu | Architecture đổi nhưng runbook không đổi | Documentation impact trong change process |
| Không có dependency map | Bỏ sót tài liệu liên quan | Theo dõi links và components phụ thuộc |
| Chỉ số page views được dùng làm chất lượng | Tài liệu quan trọng ít dùng bị retire nhầm | Đo usability, criticality và drill outcomes |
| Không thông báo version mới | Người trực tiếp tục dùng bản cũ | Change summary và acknowledgement khi cần |
| Không có post-review cho emergency edit | Tài liệu tạm thành chuẩn không kiểm chứng | Đặt deadline và owner cho post-review |

## 25. Tình huống thực hành

**Tình huống A — Owner đã chuyển team.** Runbook production vẫn ghi tên người cũ.

*Gợi ý:* Chỉ định owner role/team, backup owner và escalation; rà soát service ownership và cập nhật contact.

**Tình huống B — CLI đổi parameter.** Runbook có lệnh cũ nhưng command vẫn chạy với behavior khác.

*Gợi ý:* Tạo urgent change, xác định version applicability, review command output và thông báo người trực; retire hướng dẫn cũ.

**Tình huống C — Có hai bản wiki và repository.**

*Gợi ý:* Chọn canonical source, đánh dấu mirror read-only, thêm version và redirect.

**Tình huống D — Runbook critical quá hạn review.**

*Gợi ý:* Đánh giá risk, owner xác nhận applicability, ưu tiên walkthrough; xử lý theo policy nếu chưa thể xác minh.

**Tình huống E — Playbook được dùng trong incident nhưng không có approval authority.**

*Gợi ý:* Bổ sung role/decision matrix, không tự cấp quyền trong tài liệu; review với IC và service owners.

**Tình huống F — Một link dashboard bị 403 với on-call.**

*Gợi ý:* Kiểm tra permission bằng account trực, cập nhật link/role và test sau publish.

**Tình huống G — Architecture thay đổi nhưng lịch review còn bốn tháng.**

*Gợi ý:* Event-triggered review ngay; cadence định kỳ không thay thế change-trigger.

**Tình huống H — Review pass nhưng không có bằng chứng.**

*Gợi ý:* Đổi review result thành blocked/needs evidence, thực hiện walkthrough hoặc test phù hợp.

**Tình huống I — Runbook cũ vẫn xuất hiện trong alert.**

*Gợi ý:* Cập nhật alert annotation/canonical link, deprecate bản cũ và test từ alert thực tế.

**Tình huống J — Emergency edit trong incident.**

*Gợi ý:* Ghi emergency change, authority, phạm vi, thông báo ngay và đặt post-review deadline.

**Tình huống K — Tài liệu ít được dùng nhưng hướng dẫn restore dữ liệu.**

*Gợi ý:* Giữ criticality cao theo hậu quả, review và diễn tập theo risk; không retire chỉ dựa trên page views.

**Tình huống L — Một playbook có nhiều service owner.**

*Gợi ý:* Chọn coordinating owner, chỉ định owner từng nhánh và làm rõ authority của từng thao tác.

**Tình huống M — Một runbook có secret trong ví dụ lệnh.**

*Gợi ý:* Xử lý như exposure theo policy, loại bỏ secret khỏi tài liệu, rotate nếu cần và chuyển sang secret manager reference.

**Tình huống N — Review phát hiện command destructive không có stop condition.**

*Gợi ý:* Giữ tài liệu ở trạng thái chưa được duyệt/đánh dấu warning, thiết kế prerequisite, approval, scope và recovery verification trước publish.

**Tình huống O — Service version mới chạy song song version cũ.**

*Gợi ý:* Ghi applicability, compatibility matrix và cách xác định runtime version; không phát hành một hướng dẫn mơ hồ cho cả hai.

**Tình huống P — Owner không phản hồi review overdue.**

*Gợi ý:* Escalate, chỉ định interim owner, đánh giá hạn chế sử dụng và ghi action có thời hạn; không tự gia hạn.

## 26. Checklist quản lý phiên bản, chủ sở hữu và lịch rà soát

**Định danh và nguồn chuẩn**

- [ ] Có document ID ổn định, title và type rõ.
- [ ] Canonical source được chỉ định.
- [ ] Mirror/export được đánh dấu read-only và có version.
- [ ] Scope service/environment/region/applicability rõ.
- [ ] Link từ alert/service catalog/incident template hoạt động.

**Version và change**

- [ ] Có revision/version và change history.
- [ ] Thay đổi có author, reviewer và approver phù hợp.
- [ ] Breaking/behavioral changes có migration/deprecation note.
- [ ] Version tài liệu tách khỏi version service/tool.
- [ ] Emergency changes có audit trail và post-review.

**Ownership và lifecycle**

- [ ] Có document owner theo role/team và backup owner.
- [ ] Technical maintainer, operational reviewer và approver được xác định.
- [ ] Lifecycle status hiển thị rõ.
- [ ] Deprecated/retired có replacement link hoặc lý do.
- [ ] Bản cũ không xuất hiện như hướng dẫn active.

**Review**

- [ ] Criticality/risk được phân loại.
- [ ] Cadence có rationale và phù hợp policy.
- [ ] Event-triggered review được kích hoạt sau incident/change/drill.
- [ ] Review kiểm tra nội dung, lệnh, links, permission và dependency.
- [ ] Có evidence, result, findings, owner và next review date.
- [ ] Overdue được xử lý theo risk, không tự gia hạn.

**Usability và safety**

- [ ] Responder tìm được tài liệu trong incident workflow.
- [ ] Command có prerequisite, authority, expected output và stop condition.
- [ ] Secret/PII không nằm trong tài liệu.
- [ ] Runbook được walkthrough/test bằng role thực tế.
- [ ] Critical playbook được tabletop/game day khi phù hợp.
- [ ] Feedback từ incident và diễn tập quay lại backlog cải tiến.

## Ghi nhớ

**Runbook/playbook chỉ đáng tin khi có nguồn chuẩn, version truy vết được, owner chịu trách nhiệm và review có bằng chứng.** Phân loại criticality để chọn cadence; review ngay khi incident, drill, architecture, permission, tooling hoặc ownership thay đổi; kiểm tra cả nội dung lẫn khả năng thực thi; thông báo version mới; retire bản cũ để responder không dùng nhầm.

Đừng coi một timestamp mới là bằng chứng tài liệu đã được kiểm tra. Hãy ghi rõ ai review, review phần nào, test bằng cách nào, kết quả và findings còn mở. Khi tài liệu được quản lý như một operational control có vòng đời, đội ứng cứu có thể tìm đúng hướng dẫn, hiểu giới hạn và hành động nhất quán ngay cả khi người viết ban đầu không còn trực.
