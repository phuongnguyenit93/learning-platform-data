# Áp dụng chính sách tại lúc yêu cầu, lúc thực thi và trong quá trình vận hành

Một Internal Developer Platform (IDP) phục vụ nhiều team cần áp dụng chính sách nhất quán từ lúc developer gửi yêu cầu đến khi tài nguyên được tạo và tiếp tục vận hành. Một request có thể hợp lệ khi được gửi nhưng không còn hợp lệ trước khi worker thực thi: quota đã cạn, approver thu hồi quyết định, người yêu cầu đổi team, môi trường chuyển sang freeze hoặc policy mới cấm loại tài nguyên đó. Một tài nguyên được tạo đúng policy cũng có thể trở nên không tuân thủ sau đó vì cấu hình bị sửa, chứng thư hết hạn, owner thay đổi hoặc mức phân loại dữ liệu tăng lên.

Policy không nên chỉ là một bước kiểm tra trong form self-service. IDP cần đánh giá chính sách tại ba thời điểm liên kết với nhau:

- **Lúc yêu cầu (request time):** xác định người yêu cầu có được phép đề xuất hành động đó trên target cụ thể hay không; request có đáp ứng điều kiện đầu vào, quota và approval không.
- **Lúc thực thi (execution time):** kiểm tra lại quyền, approval, policy version, trạng thái tài nguyên và các điều kiện có thể đã thay đổi trước khi tạo hoặc sửa resource.
- **Trong quá trình vận hành (runtime):** phát hiện trạng thái không còn phù hợp, đánh giá lại khi context thay đổi và thực hiện hành động theo policy như cảnh báo, hạn chế, thu hồi quyền hoặc yêu cầu remediation.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, các team cần quyền tự chủ để phát triển service theo nhu cầu, trong khi tổ chức vẫn duy trì guardrail về bảo mật, chi phí, độ tin cậy và ownership. Một mô hình tốt kết hợp chính sách cấp tổ chức, platform và team; quyết định được giải thích; quyền được giới hạn theo subject, action, resource và context; mọi side effect đều được kiểm tra lại trước khi thực hiện.

## 1. Ba thời điểm áp dụng chính sách

Policy cần gắn với vòng đời của một request và resource. Ba thời điểm có mục tiêu khác nhau nhưng phải dùng cùng một ngôn ngữ về identity, resource, action và context.

| Thời điểm | Câu hỏi chính | Ví dụ | Kết quả |
|---|---|---|---|
| Request time | Có được gửi yêu cầu này không? | Team Commerce yêu cầu database production | Allow, deny, needs approval hoặc request changes |
| Execution time | Có còn được phép thực hiện ngay lúc này không? | Worker sắp tạo database sau khi request được duyệt | Permit có giới hạn, defer, re-evaluate hoặc cancel |
| Runtime | Resource có tiếp tục đáp ứng policy không? | Database bị mở public hoặc owner rời team | Compliant, finding, restrict, remediate hoặc exception |

### 1.1. Request-time evaluation

Khi developer gửi yêu cầu, IDP đã biết một phần context: identity, team, service, environment, loại resource, cấu hình đề xuất và mục đích. Policy engine có thể kiểm tra quyền, schema, quota, allowed profile, data classification và approval requirement.

Đánh giá ở thời điểm này giúp người dùng nhận phản hồi nhanh, tránh gửi request chắc chắn bị từ chối và hiển thị các bước cần hoàn tất. Tuy nhiên, quyết định chỉ phản ánh context tại thời điểm đánh giá.

### 1.2. Execution-time evaluation

Request có thể nằm trong queue vài giây hoặc vài giờ. Trước khi worker gọi provider API hoặc thực hiện thay đổi, hệ thống phải xác minh lại những điều kiện có thể thay đổi: user còn active, approval còn hiệu lực, request revision không đổi, target vẫn đúng, quota còn đủ và policy hiện hành vẫn cho phép.

Đây là thời điểm quan trọng để ngăn tình huống kiểm tra quyền ở một thời điểm rồi thực hiện side effect ở thời điểm khác với context đã thay đổi (time-of-check to time-of-use, TOCTOU).

### 1.3. Runtime evaluation

Sau khi resource được tạo, policy vẫn cần được kiểm tra theo event hoặc chu kỳ. Ví dụ, một bucket ban đầu private có thể bị đổi thành public; service có thể mất owner; certificate có thể sắp hết hạn; image đang chạy có thể bị đánh dấu vulnerable; budget có thể vượt ngưỡng.

Runtime evaluation có thể phát hiện vấn đề, nhưng không phải mọi vi phạm đều nên tự động sửa. Policy phải quy định severity, thời gian khắc phục, hành động được phép và cách xử lý ngoại lệ.

## 2. Những thách thức khi áp dụng policy cho nhiều team

Nhiều team có mức độ rủi ro, workload và năng lực vận hành khác nhau. Một policy quá chung có thể không phù hợp với use case; một policy riêng cho từng team lại dễ tạo ra hàng trăm biến thể khó kiểm soát.

Các thách thức phổ biến:

- Team sở hữu nhiều service và môi trường với mức độ nhạy cảm khác nhau.
- Một service có thể phụ thuộc shared database, queue, network hoặc identity do team khác vận hành.
- Quyền tạo resource và quyền vận hành resource có thể thuộc các team khác nhau.
- Policy cấp tổ chức có thể nghiêm ngặt hơn nhu cầu của một team.
- Quota và budget được chia sẻ giữa các team.
- Team có thể thay đổi owner, cấu trúc hoặc trách nhiệm theo thời gian.
- Request có thể chờ approval trong lúc policy hoặc context thay đổi.
- Resource đang chạy có thể không tương thích với policy version mới.
- Ngoại lệ cần hỗ trợ migration hoặc incident nhưng phải có giới hạn.
- Một policy engine bị lỗi có thể ảnh hưởng nhiều workflow self-service.

IDP cần phân định rõ policy nào là guardrail bắt buộc, policy nào team được cấu hình trong phạm vi cho phép và policy nào phải được approver chấp thuận.

## 3. Mô hình quyết định: subject, action, resource và context

Một policy decision cần có đủ thông tin để giải thích tại sao một hành động được cho phép hoặc từ chối.

### 3.1. Subject

Subject là danh tính thực hiện hoặc đại diện cho hành động:
- User identity và trạng thái tài khoản.
- Team, role và service ownership.
- Workload identity hoặc automation principal.
- Nhóm on-call hoặc incident assignment.
- Delegated authority và thời hạn ủy quyền.
- Authentication assurance, MFA và device posture nếu có.

Không nên tin team hoặc role do client tự gửi. Những thuộc tính này cần lấy từ identity provider, team directory hoặc nguồn có thẩm quyền và có timestamp/version.

### 3.2. Action

Action mô tả thao tác cụ thể:
- Create, update, delete hoặc import resource.
- Deploy, scale, restart hoặc expose service.
- Read, write hoặc export data.
- Grant/revoke access.
- Open interactive session.
- Change network policy hoặc secret.
- Renew hoặc retire environment.
- Execute migration hoặc cleanup workflow.

Tránh dùng action quá rộng như admin hoặc manage nếu có thể tách thành các thao tác cụ thể.

### 3.3. Resource

Resource là đối tượng chịu tác động:
- Organization, team, project hoặc service.
- Environment, cluster, namespace hoặc VM.
- Database, bucket, queue hoặc network.
- Dataset, secret, certificate hoặc identity.
- Request, deployment hoặc runtime session.

Resource cần stable identity và metadata về owner, environment, data classification, region, criticality và lifecycle state.

### 3.4. Context

Context mô tả điều kiện tại thời điểm quyết định:
- Thời gian và change window.
- Request purpose, incident ID hoặc ticket.
- Approval status và revision.
- Quota, budget và capacity hiện tại.
- Source network hoặc device posture.
- Environment freeze hoặc maintenance state.
- Policy version và exception còn hiệu lực.
- Trạng thái provider, dependency và resource.
- Data residency hoặc compliance boundary.

### 3.5. Ví dụ policy input

~~~yaml
subject:
  id: user-1842
  active: true
  team: commerce
  roles:
    - service-developer
  mfa_verified: true
action:
  name: create
  type: managed-database
resource:
  service: checkout-api
  environment: staging
  owner_team: commerce
  region: ap-southeast
  data_classification: internal
context:
  request_id: req-72a1
  purpose: integration-testing
  quota_available: true
  change_freeze: false
  policy_version: 12
~~~

Đây là input minh họa. Trong hệ thống thật, policy input cần được tạo từ nguồn đáng tin cậy; client không được tự quyết định rằng quota còn, MFA đã hoàn tất hoặc resource thuộc team của mình.

## 4. Kiến trúc policy decision và enforcement

Một kiến trúc phổ biến tách nơi đánh giá policy khỏi nơi thực thi quyết định.

- **Policy Decision Point (PDP):** đánh giá input và trả decision cùng lý do, nghĩa vụ hoặc điều kiện.
- **Policy Enforcement Point (PEP):** chặn hoặc cho phép request/operation dựa trên decision.
- **Policy Administration Point (PAP):** quản lý policy, version, review và phát hành.
- **Policy Information Point (PIP):** cung cấp thuộc tính từ identity, catalog, inventory, quota và context.

~~~mermaid
flowchart TD
    USER[Developer / automation] --> PEP[API gateway or workflow PEP]
    PEP --> PIP[Identity, catalog, quota and context]
    PIP --> PDP[Policy decision point]
    PAP[Policy administration and versioning] --> PDP
    PDP -->|Decision + obligations| PEP
    PEP -->|Allowed operation| ORCH[Workflow orchestrator]
    ORCH --> W[Execution worker]
    W --> EP[Provider adapter / runtime PEP]
    EP --> PDP
    EP --> CLOUD[Cloud, Kubernetes and shared services]
    CLOUD --> INV[Inventory and runtime signals]
    INV --> PIP
    INV --> MON[Continuous compliance evaluator]
    MON --> FIND[Findings and remediation workflow]
~~~

PDP có thể là một dịch vụ tập trung hoặc thư viện được nhúng tại một số enforcement point. PEP có thể nằm ở API gateway, orchestrator, worker, Kubernetes admission controller, cloud adapter hoặc runtime controller.

### 4.1. Không chỉ kiểm tra ở API gateway

Nếu chỉ kiểm tra khi request đi qua portal, một worker hoặc automation path khác có thể gọi adapter trực tiếp và bỏ qua policy. Mọi đường có side effect cần một enforcement point phù hợp.

Một cách thực hiện là chỉ cho provider adapter nhận operation từ orchestrator có identity được xác thực; adapter tự kiểm tra permit hoặc gọi PDP trước side effect. Các đường quản trị trực tiếp cần được inventory, audit và giới hạn riêng.

### 4.2. Decision có thể chứa obligations

Policy decision không chỉ là allow/deny. Nó có thể yêu cầu:
- Thêm tag owner và cost center.
- Bật encryption hoặc private endpoint.
- Đặt TTL tối đa.
- Gắn approval reference.
- Ghi audit với retention cụ thể.
- Dùng image hoặc runtime profile được phê duyệt.
- Giới hạn region, size hoặc network exposure.
- Chạy post-provision verification.

PEP phải thực thi obligations trước khi coi operation là hoàn tất. Nếu không thể đáp ứng obligation bắt buộc, operation cần bị từ chối hoặc chuyển sang review.

## 5. Áp dụng policy tại lúc yêu cầu

Request-time là điểm tương tác chính với developer. Portal nên thu thập thông tin đủ để đánh giá, nhưng không buộc người dùng hiểu mọi rule nội bộ.

### 5.1. Validate request schema

Trước policy evaluation, xác thực:
- Field bắt buộc và kiểu dữ liệu.
- Resource type/profile có được hỗ trợ.
- Region và environment hợp lệ.
- Size nằm trong giới hạn.
- Owner/service tồn tại.
- Tham chiếu dependency hợp lệ.
- Input không chứa field do client không được phép điều khiển.

Schema validation phát hiện request sai định dạng. Nó không thay thế authorization; một request hợp lệ về schema vẫn có thể không được phép.

### 5.2. Evaluate authorization và guardrail

Policy kiểm tra requester có quyền trên service không, resource có thuộc phạm vi team không, profile có được phép trong environment đó không, dữ liệu có được đặt ở region yêu cầu không và action có vượt quota hoặc budget không.

Có thể trả về các trạng thái:
- **Allow:** đủ điều kiện và có thể tiếp tục.
- **Deny:** vi phạm hard guardrail hoặc thiếu quyền không thể bổ sung bằng approval thông thường.
- **NeedsApproval:** request hợp lệ về cấu trúc nhưng cần approver.
- **NeedsChanges:** có thể tiếp tục sau khi điều chỉnh cấu hình.
- **Defer:** điều kiện tạm thời chưa đạt, ví dụ quota hoặc capacity đang chờ.
- **Indeterminate:** không đủ dữ liệu hoặc policy service không thể đưa ra quyết định.

Không nên biến mọi lỗi thành Deny chung chung. Phân loại giúp developer biết cần sửa input, chờ quota, xin approval hay liên hệ owner.

### 5.3. Trả lời có thể giải thích

Một decision response nên gồm:
- Decision và reason code.
- Policy ID/version đã đánh giá.
- Thuộc tính hoặc điều kiện không đạt.
- Obligations nếu được phép.
- Approval cần thiết và vai trò approver.
- Thời điểm decision và thời hạn nếu có.
- Link tới hướng dẫn hoặc quy trình tiếp theo.

Không tiết lộ toàn bộ rule nhạy cảm hoặc dữ liệu của team khác. Giải thích cần đủ để người dùng hành động mà không làm lộ thông tin không thuộc quyền truy cập.

### 5.4. Request snapshot

Khi request được submit, lưu một snapshot có version của:
- Request payload đã chuẩn hóa.
- Subject identity và team context.
- Resource target và owner.
- Policy version.
- Decision result.
- Approval requirement.
- Quota/capacity observation.
- Timestamp và correlation ID.

Snapshot giúp audit vì sao request được cho phép tại thời điểm đó. Nó không phải giấy phép thực thi vô thời hạn; worker vẫn phải revalidate trước side effect.

## 6. Approval là một phần của policy decision

Approval thường cần cho production, dữ liệu nhạy cảm, quyền đặc biệt, public exposure hoặc vượt quota. Policy xác định khi nào cần approval và ai có quyền phê duyệt.

Một approval record cần:
- Request ID và revision.
- Scope resource/action cụ thể.
- Requester và approver identity.
- Vai trò hoặc authority của approver.
- Decision, reason và timestamp.
- Policy version.
- Expiry và điều kiện.
- Bằng chứng hoặc ticket liên quan.

### 6.1. Approval không thay thế policy

Một approver không thể hợp thức hóa mọi hành động nếu tổ chức có hard deny, ví dụ region bị cấm hoặc loại dữ liệu không được phép chuyển. Policy có thể cho phép exception workflow riêng với authority cao hơn, nhưng phải được mô tả rõ và audit.

### 6.2. Thay đổi request làm mất hiệu lực approval

Nếu requester thay target, tăng quyền, đổi region, thêm dataset hoặc kéo dài thời gian sau khi được duyệt, request revision tăng. Approval cũ chỉ có hiệu lực với revision đã duyệt. PEP phải từ chối thực thi revision mới cho đến khi policy đánh giá lại.

### 6.3. Approval delegation

Team lead có thể ủy quyền phê duyệt trong một phạm vi và thời hạn. Delegation cần xác định delegate, scope, action, expiry và nguồn authority. Không dùng membership trong team như bằng chứng tự động rằng mọi thành viên đều có quyền approve.

## 7. Áp dụng policy tại lúc thực thi

Giữa request và execution, context có thể thay đổi. Worker cần revalidate trước khi tạo side effect.

### 7.1. Kiểm tra lại các điều kiện động

Ngay trước operation, xác minh:
- User hoặc automation principal còn active.
- Team membership và service ownership còn hợp lệ.
- Approval còn hiệu lực và đúng request revision.
- Policy version hiện hành có cho phép operation.
- Quota, budget và capacity còn đủ.
- Environment chưa vào freeze hoặc maintenance restriction.
- Resource target vẫn đúng identity và state.
- Exception chưa hết hạn.
- Credential và workload identity có scope phù hợp.
- Request chưa bị cancel hoặc superseded.

Không phải mọi thuộc tính đều cần đọc lại ở mọi step. Thiết kế cần phân biệt thuộc tính bất biến của request với thuộc tính động cần kiểm tra ngay trước side effect.

### 7.2. Permit giới hạn

Sau khi revalidation thành công, hệ thống có thể tạo execution permit hoặc decision token ngắn hạn, gắn với:
- Request ID và revision.
- Subject hoặc workload identity.
- Action và target resource.
- Policy version.
- Approval reference.
- Obligations.
- Expiry ngắn.
- Nonce hoặc operation ID chống replay.

Permit không nên là bearer token quyền rộng dùng cho nhiều resource. Nếu worker cần thực hiện nhiều bước, mỗi step có side effect nên có scope riêng hoặc một execution context được giới hạn rõ.

### 7.3. TOCTOU và resource state

Một resource có thể bị thay đổi sau khi policy kiểm tra nhưng trước khi provider nhận lệnh. Dùng optimistic concurrency, generation, etag hoặc version check khi provider hỗ trợ. Nếu resource version đã thay đổi, dừng operation và đánh giá lại.

Với thao tác create, dùng idempotency key và stable external reference để tránh tạo trùng khi retry. Với update/delete, xác minh owner và resource identity trước side effect.

### 7.4. Policy change giữa lúc chờ và thực thi

Có hai lựa chọn thường gặp:
- **Evaluate-current:** worker luôn dùng policy version hiện hành. Phù hợp guardrail bảo mật và compliance cần hiệu lực ngay.
- **Pinned-policy:** một số quyết định được gắn với policy version lúc request/approval. Phù hợp workflow đã được duyệt theo hợp đồng ổn định, nhưng cần quy định khi policy mới có hard deny.

Một mô hình thực tế có thể pin request semantics và approval, nhưng vẫn áp dụng hard guardrail hiện hành tại execution. Quy tắc này phải minh bạch; không nên để worker tự chọn version theo tiện lợi.

### 7.5. Không bỏ qua policy khi retry

Retry là một lần thực thi mới. Trước khi lặp side effect, worker cần kiểm tra permit còn hiệu lực, approval và policy vẫn hợp lệ, resource chưa thay đổi và operation trước chưa thành công. Không dùng decision token hết hạn để tiếp tục một operation sau thời gian dài.

## 8. Áp dụng policy trong quá trình vận hành

Runtime policy đánh giá trạng thái thực tế của resource và hoạt động, không chỉ request tạo ban đầu.

### 8.1. Event-driven evaluation

Có thể kích hoạt đánh giá khi:
- Resource được tạo hoặc thay đổi.
- Team owner hoặc service ownership thay đổi.
- Người dùng bị disable hoặc rời team.
- Policy version được phát hành.
- Secret/certificate sắp hết hạn hoặc bị revoke.
- Image bị phát hiện vulnerability mới.
- Data classification thay đổi.
- Quota hoặc budget vượt ngưỡng.
- Environment hết TTL.
- Một incident hoặc security event được mở.

Event giúp phản ứng nhanh nhưng có thể đến trùng, trễ hoặc sai thứ tự. Consumer cần idempotency, event version và khả năng xử lý event cũ.

### 8.2. Periodic evaluation

Một evaluator định kỳ quét inventory để phát hiện event bị mất hoặc resource không phát event. Chu kỳ có thể khác nhau theo risk:
- Security boundary và public exposure: đánh giá nhanh.
- Certificate, image và patch: theo lịch hoặc event từ scanner.
- Ownership, tag và quota: chu kỳ phù hợp với mức thay đổi.
- Cost anomaly: theo billing data và threshold.
- Retention/TTL: dựa trên expiry và lifecycle scheduler.

Không nên quét mọi thuộc tính liên tục nếu provider API có quota giới hạn. Dùng event, cache có freshness rõ ràng và scan theo batch.

### 8.3. Runtime finding và enforcement action

Kết quả runtime có thể là:
- Compliant: trạng thái đáp ứng policy.
- Warning: có nguy cơ nhưng chưa vi phạm hard rule.
- Non-compliant: đã vi phạm policy.
- Unknown/Stale: không đủ dữ liệu mới để kết luận.
- Exception: có miễn trừ hợp lệ và còn hạn.
- Remediating: đang xử lý.
- Resolved: đã kiểm tra lại và đạt.

Hành động có thể gồm:
- Notify owner.
- Create ticket hoặc incident.
- Block deployment hoặc thay đổi tiếp theo.
- Restrict access hoặc network.
- Quarantine workload.
- Revert cấu hình an toàn.
- Require owner attestation.
- Suspend resource hoặc schedule decommission.

Không tự động xóa production resource chỉ vì một finding. Enforcement cần xét impact, data retention, dependency và recovery plan.

## 9. Policy hierarchy cho tổ chức nhiều team

Một mô hình phân cấp thường có các lớp:

1. **Organization policy:** yêu cầu bắt buộc về bảo mật, dữ liệu, region, identity và audit.
2. **Platform policy:** quy định runtime profile, template, resource limit, network pattern và lifecycle.
3. **Team policy:** tiêu chuẩn riêng của team trong phạm vi được ủy quyền.
4. **Service policy:** yêu cầu theo service, data class hoặc criticality.
5. **Environment policy:** khác biệt giữa dev, test, staging và production.
6. **Request-specific condition:** điều kiện gắn với một operation cụ thể, approval hoặc incident.

### 9.1. Quy tắc kết hợp policy

Không nên để policy cấp thấp tự ý nới lỏng guardrail cấp cao. Có thể áp dụng:
- Organization hard constraints không thể bị override bởi team.
- Platform policy có thể đặt giới hạn kỹ thuật và baseline.
- Team policy được phép chặt hơn hoặc chọn trong danh mục đã phê duyệt.
- Service/environment policy bổ sung điều kiện theo risk.
- Exception chỉ có hiệu lực qua authority được chỉ định và không được vượt hard deny.

Ví dụ, organization cấm public database. Team có thể yêu cầu private database với retention dài hơn, nhưng không thể bật public access bằng team policy. Một service có thể yêu cầu encryption key riêng hoặc backup frequency cao hơn baseline.

### 9.2. Xung đột policy

Khi nhiều policy áp dụng đồng thời, cần quy tắc xác định:
- Hard deny có ưu tiên cao nhất.
- Mandatory obligations phải được đáp ứng.
- Constraints được kết hợp theo giao của các phạm vi cho phép.
- Approval có thể bổ sung điều kiện nhưng không tự xóa hard constraint.
- Nếu hai policy không thể đồng thời thỏa mãn, trả Indeterminate/Conflict và yêu cầu owner sửa policy hoặc xin exception đúng authority.

Không dùng “policy mới nhất thắng” như quy tắc tổng quát; điều đó có thể làm policy team vô tình ghi đè guardrail tổ chức.

## 10. Delegation và ownership giữa các team

Team cần quyền quản lý service của mình nhưng không nên được quyền thay đổi resource hoặc policy thuộc team khác.

Một mô hình delegation cần xác định:
- Principal hoặc group được ủy quyền.
- Team/service/resource scope.
- Allowed actions.
- Policy có thể chỉnh sửa trong phạm vi nào.
- Approval role và separation of duties.
- Thời hạn delegation.
- Audit và review cadence.
- Cách thu hồi khi owner thay đổi.

Service catalog là nguồn quan trọng để ánh xạ service với owner. Nếu catalog stale, policy có thể cấp quyền sai. Ownership update cần có workflow và kiểm tra resource relationships.

### 10.1. Shared resource

Với database, network, cluster hoặc shared queue, có thể có nhiều consumer nhưng một owner vận hành. Policy cần phân biệt:
- Resource owner: chịu trách nhiệm lifecycle và reliability.
- Consumer team: được dùng theo contract.
- Data owner: quyết định purpose, classification và access.
- Platform operator: quản lý capability chung.

Một team có quyền deploy service không mặc nhiên có quyền thay đổi shared network hoặc xóa database dùng chung.

## 11. Policy as code và schema

Policy nên được quản lý như code hoặc cấu hình có version:
- Lưu trong repository được kiểm soát.
- Có owner và reviewer.
- Có schema validation.
- Có unit test và scenario test.
- Có changelog và policy version.
- Có staged rollout.
- Có audit cho publish và rollback.
- Có compatibility rule cho request đang chạy.

Một policy document nên mô tả metadata, scope, rule, effect, obligations, exception và test cases. Tránh nhúng điều kiện phức tạp rải rác trong nhiều API hoặc worker vì khó biết policy nào thực sự được áp dụng.

### 11.1. Ví dụ policy declaration

~~~yaml
apiVersion: platform.example.internal/v1
kind: Policy
metadata:
  id: database-production-access
  version: 8
  owner: platform-security
spec:
  scope:
    resourceType: managed-database
    environments:
      - production
  rules:
    - id: require-private-network
      effect: deny
      when:
        publicAccess: true
      reason: production-database-must-be-private
    - id: require-encryption
      effect: deny
      when:
        encryptionAtRest: false
      reason: database-encryption-required
    - id: require-owner-approval
      effect: require-approval
      when:
        action:
          - create
          - modify
      approver:
        - service-owner
        - data-owner
  obligations:
    - attach-owner-metadata
    - enable-audit-logging
    - register-in-service-catalog
~~~

Đây là định dạng minh họa, không phải schema chuẩn của một policy engine cụ thể. Engine cần định nghĩa semantics rõ cho effect, điều kiện, precedence và cách xử lý field thiếu.

### 11.2. Unit test và scenario test

Mỗi policy nên có test case:
- Allow hợp lệ.
- Deny do hard constraint.
- NeedsApproval khi đúng điều kiện.
- Boundary value như quota đúng ngưỡng.
- Missing attribute.
- Stale identity hoặc catalog data.
- Expired exception.
- Policy version conflict.
- Cross-team access.
- Request revision thay đổi.
- Runtime drift sau khi resource đã tạo.

Test không chỉ xác minh policy trả đúng boolean; cần kiểm tra PEP thực sự chặn side effect khi decision không cho phép.

## 12. Versioning và phát hành policy

Policy thay đổi có thể ảnh hưởng đồng thời nhiều team và workflow. Cần version hóa và phát hành có kiểm soát.

Một quy trình:
1. Owner tạo thay đổi policy trong repository.
2. Schema validation và static analysis.
3. Unit test và scenario test.
4. Review bởi security/platform/data owner theo phạm vi.
5. Đánh giá ảnh hưởng lên resource hiện hữu và request đang chờ.
6. Chạy shadow evaluation để xem decision mới mà chưa enforce nếu phù hợp.
7. Canary trên một nhóm team hoặc môi trường.
8. Theo dõi deny rate, false positive và operational impact.
9. Mở rộng rollout.
10. Giữ phiên bản trước và rollback plan.

### 12.1. Shadow mode

Shadow mode đánh giá policy mới song song với policy hiện hành, ghi lại decision khác nhau nhưng không thay đổi hành vi. Nó giúp phát hiện rule quá rộng hoặc quá chặt trước khi enforcement.

Không dùng shadow mode cho mọi hard security fix nếu việc chờ rollout làm tăng rủi ro. Policy có thể cần emergency release có approval và audit.

### 12.2. Backward compatibility

Policy schema có thể thay đổi. Request đang chờ hoặc workflow chạy dài cần biết policy version và semantics đã dùng. Nếu schema mới không đọc được request cũ, cần migration hoặc adapter. Không tự diễn giải field thiếu thành giá trị mặc định permissive.

## 13. Cache decision và độ mới của context

Policy evaluation có thể tốn thời gian nếu phải gọi nhiều hệ thống. Cache giúp giảm latency nhưng tạo rủi ro dùng decision cũ.

Cache key cần bao gồm các thuộc tính ảnh hưởng đến quyết định:
- Subject identity và entitlement version.
- Action.
- Resource identity và resource version.
- Team/service ownership version.
- Environment.
- Policy version.
- Relevant context attributes.

Không cache allow decision quá lâu cho thao tác privileged hoặc resource nhạy cảm. Khi identity bị disable, approval bị thu hồi hoặc policy hard deny thay đổi, cần invalidation hoặc revalidation.

Một chiến lược hợp lý:
- Cache ngắn cho request read-only ít rủi ro.
- Re-evaluate tại execution cho side effect.
- Revalidate session/entitlement trong phiên privileged.
- Invalidate theo event khi team membership, ownership hoặc policy thay đổi.
- Ghi timestamp/freshness của thuộc tính được cache.

Cache không được trở thành nguồn authority độc lập. Nếu dữ liệu quan trọng quá cũ để đánh giá, trả Indeterminate hoặc yêu cầu refresh.

## 14. Fail-open, fail-closed và tính sẵn sàng

Nếu PDP hoặc PIP không khả dụng, PEP phải quyết định xử lý thế nào. Không có một lựa chọn duy nhất phù hợp mọi action.

| Action | Hướng xử lý khi policy service lỗi | Lý do |
|---|---|---|
| Đọc tài liệu public hoặc metadata ít nhạy cảm | Có thể dùng cached decision có thời hạn | Impact thấp nếu context đủ mới |
| Tạo resource mới | Thường defer hoặc fail closed | Side effect và chi phí mới |
| Truy cập privileged production | Fail closed hoặc dùng emergency path riêng | Rủi ro quyền đặc biệt cao |
| Thu hồi quyền đã hết hạn | Ưu tiên cơ chế local/independent revocation | Không để quyền tồn tại vì PDP outage |
| Emergency containment | Có thể dùng runbook break-glass có kiểm soát | Cần bảo vệ hệ thống khi control plane lỗi |
| Runtime observation | Có thể tiếp tục thu thập, nhưng không tự động sửa | Giữ visibility mà không tạo side effect |

Fail-closed có thể làm giảm availability; fail-open có thể mở quyền không hợp lệ. Quyết định phải dựa trên risk classification và được ghi trong policy. Emergency path cần identity, audit và hậu kiểm riêng, không phải bypass không dấu vết.

### 14.1. Local policy bundle

Một số PEP có thể giữ policy bundle đã ký và version hóa để đánh giá trong thời gian PDP gián đoạn. Bundle cần:
- Chữ ký và provenance.
- Version và expiry.
- Rule được phép đánh giá offline.
- Dữ liệu context tối thiểu và freshness.
- Quy tắc fail behavior khi bundle hết hạn.
- Cơ chế cập nhật và thu hồi.

Không nên giữ policy cache vô thời hạn hoặc cho phép local bundle tự thay đổi.

## 15. Exception và policy waiver

Exception cho phép xử lý một trường hợp không đáp ứng baseline trong thời gian giới hạn. Exception cần được quản lý như một object có scope, owner và expiry.

Một exception nên chứa:
- Resource/service/team scope.
- Policy ID và rule được miễn.
- Lý do nghiệp vụ/kỹ thuật.
- Risk owner và approver.
- Start/end time.
- Compensating controls.
- Kế hoạch remediation.
- Review date.
- Request/change/incident reference.

Exception không nên:
- Áp dụng cho toàn organization nếu chỉ một resource cần.
- Không có thời hạn.
- Tự động gia hạn.
- Vượt hard deny mà không có authority rõ.
- Được requester tự phê duyệt khi policy yêu cầu độc lập.

Khi hết hạn, policy evaluator tạo finding hoặc chặn operation tiếp theo theo rule. Nếu exception cần gia hạn, phải review lại risk và bằng chứng.

## 16. Continuous compliance và remediation

Runtime evaluator cần so sánh observed state với policy hiện hành và metadata của resource.

Một finding có thể gồm:
- Resource identity và owner.
- Policy/rule ID và version.
- Observed value và expected condition.
- Severity và confidence.
- First seen/last seen.
- Source và timestamp.
- Exception hoặc change liên quan.
- Recommended action.
- Remediation deadline.

### 16.1. Chọn hành động theo mức rủi ro

- Low: notify owner, tạo ticket hoặc yêu cầu sửa trong kỳ tiếp theo.
- Medium: đặt deadline, chặn thay đổi mới hoặc yêu cầu approval.
- High: hạn chế exposure, quarantine hoặc remediation khẩn cấp.
- Critical: incident response và containment theo runbook.

Không tự động sửa mọi finding. Một thay đổi có thể do controller quản lý hoặc thuộc change window. Trước remediation, kiểm tra owner, dependency, operation đang chạy và resource generation.

### 16.2. Remediation có thể phục hồi

Remediation workflow cần:
- Idempotency key và execution ID.
- Pre-check và policy re-evaluation.
- Approval nếu action nhạy cảm.
- Checkpoint cho từng step.
- Retry và timeout.
- Post-check.
- Audit.
- Compensation hoặc rollback nếu khả thi.

Nếu provider timeout sau khi thực hiện action, cần query trạng thái trước khi retry. Nếu không xác định được kết quả, chuyển NeedsReconciliation thay vì lặp side effect mù quáng.

## 17. Audit và giải thích quyết định

Một policy system phải trả lời được:
- Ai hoặc workload nào yêu cầu?
- Hành động nào được đánh giá?
- Resource nào là target?
- Context nào được sử dụng?
- Policy version và rule nào áp dụng?
- Decision là gì và vì sao?
- Approval nào được dùng?
- PEP nào thực thi hoặc chặn?
- Side effect nào đã xảy ra?
- Runtime finding/remediation nào phát sinh sau đó?

Audit event nên có decision ID, request ID, execution ID, subject, action, resource, policy version, result, reason code, timestamp và correlation ID.

Không ghi secret, token hoặc payload nhạy cảm vào audit. Các thuộc tính nhạy cảm cần mask hoặc tham chiếu đến nguồn được bảo vệ. Audit store cần quyền ghi/đọc tách biệt và retention theo policy.

### 17.1. Explainability cho developer và operator

Developer cần biết tại sao request bị từ chối và cách sửa. Operator cần biết rule nào tạo finding và action nào đang chờ. Auditor cần tái dựng quyết định dựa trên evidence.

Có thể cung cấp:
- Reason code thân thiện.
- Rule ID và policy version.
- Thuộc tính đã vi phạm.
- Owner hoặc approver cần liên hệ.
- Hướng dẫn khắc phục.
- Link tới exception workflow.
- Timeline từ request đến runtime.

Không hiển thị thông tin về resource hoặc team khác nếu người xem không có quyền.

## 18. Ví dụ end-to-end: tạo database cho service của một team

Team Commerce yêu cầu database cho checkout-api trong production.

### 18.1. Request time

Developer gửi request với service, environment, region, size, data classification và purpose. Policy kiểm tra:
- Người gửi thuộc team Commerce và có quyền tạo resource cho checkout-api.
- Service catalog xác nhận Commerce là owner.
- Region nằm trong allowed region.
- Profile database được phê duyệt.
- Encryption và private networking bắt buộc.
- Quota/budget còn đủ.
- Production database cần approval của service owner và data owner.

Policy trả NeedsApproval kèm obligations. Portal hiển thị approver và lý do.

### 18.2. Approval

Service owner xác nhận workload cần database; data owner xác nhận classification và retention. Approval gắn với request revision 3, region, size và profile cụ thể.

Nếu developer đổi sang region khác hoặc bật public access, request revision tăng và approval cũ không còn đủ điều kiện.

### 18.3. Execution time

Khi worker nhận request, nó kiểm tra lại:
- User/service ownership còn hợp lệ.
- Approval revision 3 còn hiệu lực.
- Policy version hiện tại không có hard deny mới.
- Quota và capacity vẫn đủ.
- Target account và region khớp.
- Encryption/network obligations có thể thực thi.

Worker tạo execution permit ngắn hạn cho operation. Provider adapter kiểm tra permit, tạo database với private endpoint và encryption, gắn owner metadata, rồi lưu provider resource ID.

### 18.4. Runtime

Sau provisioning, inventory evaluator kiểm tra encryption, public exposure, backup retention, owner và tags. Nếu database bị mở public ngoài ý muốn, evaluator tạo high-severity finding và gửi owner. Policy có thể chặn deployment mới hoặc kích hoạt containment theo runbook. Sau khi remediation, evaluator chạy lại và đóng finding khi observed state đạt policy.

~~~mermaid
sequenceDiagram
    participant Dev as Commerce developer
    participant Portal as IDP portal
    participant PDP as Policy engine
    participant Owner as Service/data owner
    participant Worker as Provisioning worker
    participant Cloud as Managed database provider
    participant Monitor as Runtime evaluator

    Dev->>Portal: Submit production database request
    Portal->>PDP: Evaluate identity, scope, quota and profile
    PDP-->>Portal: NeedsApproval + obligations
    Portal->>Owner: Request approval for revision 3
    Owner-->>Portal: Approve scoped request
    Portal->>Worker: Queue approved request
    Worker->>PDP: Revalidate current context and policy
    PDP-->>Worker: Short-lived execution permit
    Worker->>Cloud: Create private encrypted database
    Cloud-->>Worker: Resource ID and operation result
    Worker->>Monitor: Register resource and metadata
    Monitor->>Cloud: Inspect observed configuration
    Cloud-->>Monitor: Runtime state
    Monitor->>PDP: Evaluate continuous compliance
    PDP-->>Monitor: Compliant or finding + action
    Monitor-->>Portal: Publish status to owner
~~~

## 19. Các rủi ro thiết kế cần tránh

### 19.1. Chỉ kiểm tra policy ở portal

Worker hoặc adapter có thể bị gọi từ đường khác. Enforcement cần nằm tại mọi điểm có side effect.

### 19.2. Dùng approval cũ cho request đã thay đổi

Approval cần gắn với request revision và scope. Thay đổi target, permission hoặc data scope cần đánh giá lại.

### 19.3. Tin thuộc tính do client gửi

Client không được tự khai rằng user thuộc team, quota còn hoặc target thuộc service. Lấy thuộc tính từ nguồn có thẩm quyền.

### 19.4. Cache allow decision quá lâu

Identity, ownership, approval và policy có thể thay đổi. Cache cần key đầy đủ, TTL phù hợp và invalidation.

### 19.5. Gộp mọi policy thành một boolean

Allow/deny không thể biểu đạt needs approval, obligations, defer, exception hoặc indeterminate. Dùng decision model rõ.

### 19.6. Cho team override guardrail tổ chức

Team policy có thể chặt hơn baseline trong phạm vi được giao; không được tự nới lỏng hard constraint cấp tổ chức.

### 19.7. Fail-open mặc định khi PDP lỗi

Một outage policy service không nên tự động mở quyền privileged hoặc tạo resource nhạy cảm. Fail behavior cần theo action risk.

### 19.8. Runtime scan chỉ tạo dashboard

Finding cần owner, severity, deadline và remediation workflow. Nếu không có người xử lý, continuous compliance chỉ tạo thêm dữ liệu.

### 19.9. Auto-remediate mọi vi phạm

Một thay đổi tự động có thể gây outage hoặc xóa dữ liệu. Cần phân loại action, kiểm tra dependency, approval và post-check.

### 19.10. Exception không có expiry

Waiver vô thời hạn làm policy mất hiệu lực. Mọi exception cần owner, approver, compensating control và ngày review.

## 20. Chỉ số đo lường hiệu quả policy

| Chỉ số | Ý nghĩa |
|---|---|
| Request policy evaluation latency | Thời gian đánh giá request |
| Execution revalidation failures | Số request hợp lệ lúc gửi nhưng không còn hợp lệ lúc thực thi |
| Approval latency | Thời gian chờ phê duyệt |
| Deny/NeedsChanges rate | Tỷ lệ request bị từ chối hoặc yêu cầu sửa |
| Policy false positive rate | Tỷ lệ finding/deny không đúng |
| Runtime compliance coverage | Tỷ lệ resource được đánh giá theo policy |
| Non-compliant resource age | Thời gian resource ở trạng thái vi phạm |
| Remediation success rate | Tỷ lệ remediation được post-check xác nhận |
| Expired exception count | Số exception hết hạn chưa xử lý |
| Stale context rate | Tỷ lệ decision dùng thuộc tính quá cũ |
| Policy version adoption | Tỷ lệ PEP đã dùng policy version hiện hành |
| Enforcement coverage | Tỷ lệ đường side effect có PEP |
| Audit completeness | Tỷ lệ decision/operation có evidence đầy đủ |
| Policy service availability | Độ sẵn sàng của PDP/PIP |
| Developer policy friction | Số vòng sửa request và thời gian từ submit đến accepted |

Không tối ưu deny rate bằng cách nới policy một cách mù quáng. Mục tiêu là giảm request sai và false positive trong khi vẫn duy trì guardrail, coverage và khả năng giải thích.

## 21. Lộ trình triển khai policy lifecycle

1. **Inventory enforcement points:** liệt kê portal, API, orchestrator, worker, adapter, admission controller và runtime controller.
2. **Chuẩn hóa policy input:** subject, action, resource, context và nguồn dữ liệu có thẩm quyền.
3. **Định nghĩa hierarchy:** organization, platform, team, service và environment.
4. **Tách decision và enforcement:** PDP, PEP, PAP và PIP với contract rõ.
5. **Bắt đầu request-time:** schema validation, authorization, quota và approval.
6. **Thêm execution-time revalidation:** kiểm tra policy, approval revision, ownership và live state trước side effect.
7. **Bổ sung runtime evaluation:** event-driven và periodic scan với finding lifecycle.
8. **Version hóa policy:** test, review, shadow, canary và rollback.
9. **Quản lý exception:** scope, authority, expiry và compensating control.
10. **Bảo vệ audit:** decision trace, operation link và access control.
11. **Thiết kế fail behavior:** fail-open/closed theo action và risk.
12. **Pilot theo một nhóm service:** đo latency, false positive, revalidation và remediation.
13. **Mở rộng enforcement:** loại bỏ direct path không được kiểm soát và bổ sung PEP còn thiếu.
14. **Cải tiến liên tục:** xem metrics, incident và feedback từ developer.

Bắt đầu với một vài workflow self-service có side effect rõ như tạo database hoặc deploy service. Khi request-time, execution-time và runtime evaluation cùng dùng một decision contract, platform có thể mở rộng policy sang các resource khác mà không phải viết lại logic tùy tiện trong từng worker.

## 22. Checklist trước khi đưa policy vào production

- [ ] Mỗi policy có owner, ID, version và scope.
- [ ] Subject, action, resource và context lấy từ nguồn có thẩm quyền.
- [ ] Policy hierarchy và precedence được định nghĩa.
- [ ] Hard deny, approval, obligations, defer và indeterminate có semantics rõ.
- [ ] Request-time schema validation tách khỏi authorization.
- [ ] Decision response có reason code và policy version.
- [ ] Approval gắn với request revision, scope và expiry.
- [ ] Worker revalidate trước side effect.
- [ ] Permit/token có scope và lifetime giới hạn.
- [ ] Resource version/etag hoặc generation được kiểm tra khi có thể.
- [ ] Retry không bỏ qua policy hoặc approval expiry.
- [ ] Runtime evaluator kết hợp event và periodic scan.
- [ ] Finding có owner, severity, deadline và remediation path.
- [ ] Exception có approver, expiry và compensating control.
- [ ] Cache có key đầy đủ, freshness và invalidation.
- [ ] Fail-open/fail-closed được quyết định theo action risk.
- [ ] Policy có unit test, scenario test và staged rollout.
- [ ] Mọi enforcement point có audit và correlation ID.
- [ ] Direct access path được inventory và kiểm soát.
- [ ] Có dashboard cho coverage, latency, stale context và remediation.

## 23. Nguyên tắc thực hành

- Đánh giá policy ở request time để phản hồi sớm và hướng dẫn developer.
- Đánh giá lại ở execution time trước side effect để xử lý context đã thay đổi.
- Đánh giá runtime để phát hiện drift, ownership change và vi phạm mới.
- Dùng cùng decision contract cho PDP và mọi PEP.
- Kết hợp organization guardrail với quyền tự chủ có giới hạn của team.
- Lấy identity, ownership, quota và resource state từ nguồn có thẩm quyền.
- Gắn approval với request revision, action, target và expiry.
- Dùng permit ngắn hạn, scope hẹp và chống replay.
- Version hóa policy, test và rollout theo giai đoạn.
- Thiết kế cache, fail behavior và exception theo risk.
- Gắn runtime finding với owner, deadline và remediation có kiểm chứng.
- Ghi audit đủ để giải thích từ request đến operation và trạng thái runtime.
- Đo enforcement coverage, revalidation failure, false positive và remediation time.

Áp dụng chính sách tại lúc yêu cầu, lúc thực thi và trong quá trình vận hành giúp IDP giữ được tính nhất quán giữa ý định của developer và trạng thái thực tế của hạ tầng. Request-time tạo phản hồi sớm; execution-time bảo đảm điều kiện vẫn đúng ngay trước side effect; runtime evaluation phát hiện thay đổi sau khi resource được tạo. Khi các thời điểm này dùng chung identity, resource model, policy version, audit và cơ chế enforcement, nhiều team có thể tự phục vụ trong phạm vi rõ ràng mà vẫn đáp ứng guardrail chung của tổ chức.

