# Quản lý plugin theo vòng đời và trách nhiệm hỗ trợ rõ ràng

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) là một **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Service catalog, template, self-service API và các workflow tích hợp giúp developer làm việc với hệ thống xung quanh mà không phải tự ghép từng công cụ. Plugin là một cách mở rộng những khả năng đó: kết nối IDP với CI/CD, cloud, observability, incident management, secrets, ticketing, cost management, security scanning hoặc các hệ thống doanh nghiệp khác.

Một plugin có thể bắt đầu như một connector nhỏ nhưng nhanh chóng trở thành một phần quan trọng của đường đi production. Nếu plugin ngừng hoạt động, thay API, thay quyền, hoặc nhà cung cấp không còn hỗ trợ, developer có thể không tạo được service, không deploy được, không nhận alert hoặc không truy xuất được audit evidence. Ngược lại, một plugin bị cấp quyền quá rộng, không có owner, không có support boundary hoặc không được cập nhật có thể trở thành điểm yếu bảo mật và vận hành của cả IDP.

Chủ đề **“Quản lý plugin theo vòng đời và trách nhiệm hỗ trợ rõ ràng”** thuộc chương **Tích hợp hệ thống**. Bài học tập trung vào cách quản lý plugin như một capability có vòng đời và cam kết dịch vụ: đánh giá, phê duyệt, onboard, cấu hình, cấp quyền, vận hành, nâng cấp, xử lý sự cố, deprecate và offboard.

Sau bài học, bạn có thể:

1. Phân biệt plugin, connector, adapter, extension, webhook integration và provider-managed service.
2. Xác định plugin owner, platform owner, service consumer owner, security owner và vendor/support owner.
3. Xây dựng lifecycle với các gate kỹ thuật, bảo mật, dữ liệu, support và chi phí.
4. Định nghĩa contract về API, version, compatibility, availability, rate limit và error behavior.
5. Quản lý identity, scopes, secrets, webhook signing, data flows và network boundaries.
6. Thiết kế mô hình support tier, escalation, incident handoff, SLA/SLO và support hours.
7. Lập kế hoạch version upgrade, compatibility testing, deprecation và migration.
8. Quản lý plugin inventory, health, telemetry, audit và ownership history.
9. Thiết kế state machine/API cho install, update, suspend, revoke và uninstall.
10. Đo adoption, reliability, support burden, security posture và developer experience.

**Tình huống xuyên suốt:** IDP tích hợp plugin của một hệ thống observability để tự động tạo dashboard, alert và service links. Plugin được dùng bởi nhiều service teams. Sau một lần nhà cung cấp thay API và quyền OAuth, dashboard provision thất bại; một số service không biết ai chịu trách nhiệm xử lý. Bài học sẽ thiết kế lifecycle và support contract để tình huống đó được phát hiện, định tuyến và khắc phục rõ ràng.

Tên plugin, vendor, API, role, version và SLA trong bài là **ví dụ thiết kế**, cần điều chỉnh theo hệ thống tích hợp thực tế.

## 1. Plugin là một capability có owner và ranh giới

### 1.1. Plugin làm gì trong IDP?

Plugin có thể:
- Kết nối hệ thống bên ngoài qua API hoặc event.
- Cung cấp action mới trong self-service workflow.
- Bổ sung metadata vào service catalog.
- Đồng bộ trạng thái resource, deployment, cost hoặc incident.
- Tạo tài nguyên ở hệ thống đích.
- Hiển thị dữ liệu hoặc deep link trong developer portal.
- Nhận webhook/event và khởi chạy workflow.
- Áp dụng policy hoặc kiểm tra trạng thái từ hệ thống khác.

Một plugin có thể là code do platform team viết, package của vendor, connector được cài đặt, hoặc một adapter chạy trong môi trường do tổ chức quản lý. Hình thức triển khai khác nhau nhưng vẫn cần lifecycle, owner, permissions, compatibility và support.

### 1.2. Phân biệt các khái niệm

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Plugin** | Gói capability mở rộng IDP | Plugin provision dashboard |
| **Connector** | Kết nối và xác thực với hệ thống đích | OAuth connector tới Git provider |
| **Adapter** | Chuyển đổi contract giữa hai API/model | Adapter từ IDP action sang cloud API |
| **Extension** | Bổ sung UI, action hoặc metadata | Trang chi tiết service trong portal |
| **Webhook integration** | Trao đổi event qua HTTP callback | Nhận deploy event |
| **Provider** | Hệ thống thực thi capability hoặc giữ resource | Cloud, CI/CD, observability provider |
| **Workflow** | Điều phối nhiều bước và trạng thái | Tạo service, repo, pipeline và dashboard |

Các khái niệm có thể nằm trong cùng một package. Cần định nghĩa chúng để biết phần nào được version, deploy, monitor và support.

### 1.3. Plugin không sở hữu mọi hệ thống nó kết nối

Plugin observability có thể tạo dashboard, nhưng:
- Service team sở hữu nội dung và mục tiêu dashboard.
- Platform team sở hữu plugin runtime và integration contract.
- Observability team sở hữu backend, retention và query availability.
- Security team sở hữu OAuth scope, data access và audit policy.
- Vendor chịu trách nhiệm theo hợp đồng sản phẩm/support.

Không đồng nhất plugin owner với owner của hệ thống đích hoặc dữ liệu được plugin truy cập.

### 1.4. Plugin phải có lifecycle identity

Mỗi plugin cần một định danh ổn định:
- Plugin ID và display name.
- Publisher/provider.
- Version và release channel.
- Runtime/deployment model.
- Supported IDP/API versions.
- Owner và support tier.
- Permissions/scopes.
- Data classification và data flow.
- Environments/tenants enabled.
- Lifecycle state.
- Contract, documentation và evidence references.

Tên hiển thị có thể thay đổi; plugin ID và version lineage phải đủ ổn định để audit và migration.

## 2. Phân loại plugin và mức độ rủi ro

### 2.1. Phân loại theo capability

| Nhóm | Chức năng | Rủi ro thường gặp |
|---|---|---|
| Catalog enrichment | Đồng bộ metadata, owner, dependency | Dữ liệu sai hoặc stale |
| Source control | Repository, branch, CODEOWNERS | Source disclosure, write access |
| CI/CD | Build, test, deploy, rollback | Production change và supply chain |
| Cloud provisioning | Tạo compute, network, database | Chi phí, privilege và data exposure |
| Observability | Dashboard, metrics, logs, alerts | Sensitive telemetry và availability |
| Incident management | Paging, incident, escalation | Bỏ lỡ alert hoặc lộ incident data |
| Secrets/identity | Credential, certificate, access | Privilege escalation và secret leakage |
| Security/compliance | Scan, policy, evidence | False assurance hoặc bypass |
| Cost/FinOps | Usage, budget, chargeback | Financial data và incorrect allocation |
| Ticketing/approval | Request, review, change records | Approval integrity và workflow outage |

### 2.2. Phân loại theo quyền và side effect

Một plugin có thể:
- Read-only: chỉ truy vấn trạng thái.
- Write metadata: cập nhật catalog hoặc ticket.
- Provision: tạo resource.
- Mutate production: deploy, scale, route hoặc thay policy.
- Privileged: quản lý IAM, secrets, network hoặc data.
- Event receiver: nhận webhook và kích hoạt action.

Mức rủi ro phụ thuộc cả quyền lẫn target. Read-only với log production vẫn có thể nhạy cảm; plugin tạo resource dev có thể ít rủi ro hơn plugin có thể cấp IAM admin.

### 2.3. Risk tier để quyết định gate

| Tier | Đặc điểm | Gate tối thiểu |
|---|---|---|
| Tier 0 — Informational | Public/internal metadata ít nhạy cảm | Owner, source và basic validation |
| Tier 1 — Read integration | Đọc dữ liệu nội bộ | Data scope, auth, audit, rate limits |
| Tier 2 — Write integration | Ghi metadata/ticket/config không critical | Contract tests, least privilege, rollback |
| Tier 3 — Provisioning | Tạo cloud/runtime resources | Security, quota, cost, ownership, approval |
| Tier 4 — Privileged | IAM, secrets, network, production control | Independent security review, strong audit, JIT, provider guardrails |

Tier chỉ là cách phân loại tham khảo. Tổ chức cần điều chỉnh theo threat model và data classification. Nếu plugin kết hợp nhiều capability, đánh giá theo **quyền và side effect cao nhất**.

### 2.4. Shared plugin và per-service plugin

- **Shared plugin:** một deployment phục vụ nhiều teams; cần tenant isolation, quota, fairness và blast-radius control.
- **Per-service plugin:** cài hoặc cấu hình riêng cho một service; dễ scope nhưng có thể tạo version drift.
- **Central connector with delegated scopes:** credential tập trung, quyền giới hạn theo service/team.
- **Customer-managed runtime:** plugin chạy trong môi trường của consumer; trách nhiệm vận hành được chia khác.

Mỗi mô hình cần nêu ai sở hữu runtime, config, credential, upgrade và support.

## 3. Lifecycle end-to-end

### 3.1. Các giai đoạn

~~~mermaid
flowchart TD
    Discover["Discover / propose"] --> Assess["Technical, security and support assessment"]
    Assess --> Approve["Approve ownership and risk"]
    Approve --> Onboard["Install and configure"]
    Onboard --> Validate["Contract, permission and operational tests"]
    Validate --> Publish["Enable for target teams"]
    Publish --> Operate["Monitor, support and patch"]
    Operate --> Upgrade["Upgrade / compatibility management"]
    Upgrade --> Operate
    Operate --> Deprecate["Deprecate and migration notice"]
    Deprecate --> Offboard["Revoke, migrate and uninstall"]
    Offboard --> Archive["Archive evidence and close lifecycle"]
~~~

Không phải plugin nào cũng cần manual approval ở mọi giai đoạn. Nhưng mỗi giai đoạn phải có owner, entry criteria, exit criteria và bằng chứng.

### 3.2. Discovery và proposal

Request plugin nên ghi:
- Capability cần giải quyết và developer pain point.
- Consumer teams và expected adoption.
- Plugin/provider, publisher và deployment model.
- Hệ thống đích, data flows và permissions.
- Alternatives và lý do chọn.
- Risk tier, criticality và failure impact.
- Cost, licensing và vendor dependency.
- Owner, support model và lifecycle expectation.

Không cài plugin chỉ vì có sẵn trong marketplace. Cần biết nó giải quyết nhu cầu nào và ai chịu trách nhiệm sau khi pilot kết thúc.

### 3.3. Assessment và approval

Review:
- API/SDK contract và compatibility.
- Authentication, authorization và secret storage.
- Data classification, residency và retention.
- Network egress/inbound webhook exposure.
- Supply chain, package signing và vulnerability posture.
- Rate limits, retry, timeout và idempotency.
- Observability, health checks và audit.
- Support hours, escalation và incident obligations.
- Cost/license và exit strategy.

Risk tier quyết định reviewer cần tham gia. Plugin đọc public metadata có thể dùng lightweight review; plugin ghi production IAM cần security/platform approval độc lập.

### 3.4. Onboard, validate và enable

Trước khi enable:
1. Xác minh publisher/source và artifact integrity.
2. Cấp credential riêng, scope tối thiểu.
3. Cấu hình endpoint, network và webhook.
4. Kiểm tra tenant/resource boundaries.
5. Chạy contract và negative tests.
6. Xác minh logs/metrics/traces và audit.
7. Diễn tập provider timeout/rate limit.
8. Kiểm tra support contact/escalation.
9. Pilot với cohort nhỏ.
10. Chỉ publish khi exit criteria đạt.

Không dùng production-wide rollout để thay cho onboarding test.

### 3.5. Operate, upgrade và retire

Trong vận hành:
- Theo dõi plugin health và dependency health riêng.
- Review permissions, secrets, owners và usage định kỳ.
- Patch vulnerability và API compatibility.
- Quản lý release channels và rollback.
- Thông báo deprecation và migration.
- Thu hồi grants, webhooks và data access khi offboard.
- Lưu evidence và lifecycle history.

Plugin không còn được dùng vẫn có thể giữ token, webhook hoặc scheduled job; usage thấp không tự động đồng nghĩa an toàn để uninstall.

## 4. Ownership và RACI cho plugin

### 4.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Plugin product owner | Capability, roadmap, adoption và lifecycle decision |
| Plugin maintainer | Code/config, releases, compatibility và bug fixes |
| IDP platform owner | Runtime, portal integration, workflow contract và shared operations |
| Provider owner | API/service đích, availability, quotas và provider incidents |
| Service consumer owner | Cấu hình service, data scope và use-case acceptance |
| Security/IAM owner | Scopes, identities, secrets, review và revoke |
| Data owner | Classification, retention, data access và residency |
| Vendor manager/procurement | Contract, license, support entitlement và exit |
| Support coordinator | Intake, triage, escalation và communications |

Một team có thể giữ nhiều vai trò nhưng phải ghi rõ accountable owner cho từng phần.

### 4.2. RACI mẫu

| Hoạt động | Plugin owner | Platform | Security | Provider/vendor | Consumer |
|---|---|---|---|---|---|
| Capability roadmap | A/R | C | C | C | C |
| Runtime operations | R | A/R | C | C | I |
| Permission review | R | C | A/R | C | C |
| Provider outage | C | C | I | A/R | I |
| Plugin release | A/R | R | C | C | I |
| Service-specific config | C | C | C | I | A/R |
| Consumer incident | C | C | C | C | A/R |
| Offboarding | A/R | R | R | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Ma trận phải được điều chỉnh theo hợp đồng và ownership thực tế; không để một hoạt động không có A.

### 4.3. Ownership phải gắn với escalation

Plugin catalog nên có:
- Primary owner và backup.
- Technical maintainer/on-call.
- Business/product owner.
- Security contact.
- Provider/vendor support route.
- Support tier và support hours.
- Critical dependencies.
- Runbook và incident channel.
- End-of-life/renewal date.

Nếu owner rời team, phải có ownership transfer. Không để package publisher là cá nhân đã rời tổ chức.

### 4.4. Consumer không phải chịu lỗi provider thay plugin owner

Consumer chịu trách nhiệm cấu hình đúng và cung cấp context, nhưng plugin owner/platform phải:
- Giữ adapter tương thích.
- Phát hiện provider API changes.
- Quản lý shared credential/runtime.
- Công bố known issues và maintenance.
- Điều phối escalation khi nhiều consumers bị ảnh hưởng.

Provider chịu trách nhiệm theo service contract của họ. Cần phân định rõ lỗi consumer config, plugin code, platform runtime và provider service.

## 5. Support model và trách nhiệm xử lý sự cố

### 5.1. Support tier

| Tier | Mức hỗ trợ | Ví dụ cam kết |
|---|---|---|
| Community/best effort | Không có on-call đảm bảo | Issue tracker, docs, no guaranteed response |
| Standard internal | Hỗ trợ trong giờ làm việc | Triage theo business day |
| Production supported | Có on-call và escalation | Severity-based response targets |
| Critical platform dependency | 24x7 hoặc theo service criticality | Incident command, vendor escalation và recovery plan |

Đây là phân loại mô hình, không phải SLA mặc định. Response time, restore target và coverage cần được thỏa thuận theo criticality.

### 5.2. Support contract phải trả lời câu hỏi cụ thể

- Ai nhận ticket đầu tiên?
- Ai triage lỗi plugin hay provider?
- Ai được phép xem logs và data?
- Ai có quyền restart/rollback/disable plugin?
- Support hours/timezone và holiday coverage?
- Severity definitions và response/restore targets?
- Vendor support case do ai mở và ai theo dõi?
- Ai thông báo consumers khi outage?
- Ai quyết định failover hoặc disable integration?
- Ai sở hữu post-incident review và corrective actions?

### 5.3. Severity và escalation

| Severity | Tác động ví dụ | Owner điều phối |
|---|---|---|
| SEV1 | Plugin làm gián đoạn provisioning/deployment trên diện rộng hoặc lộ dữ liệu | Platform incident commander |
| SEV2 | Nhiều teams mất capability quan trọng, có workaround hạn chế | Plugin owner + platform on-call |
| SEV3 | Một cohort/service bị ảnh hưởng, workaround có sẵn | Plugin support owner |
| SEV4 | Lỗi nhỏ, docs hoặc feature request | Maintainer/backlog |

Severity cần dựa vào impact, scope và urgency; không chỉ dựa vào tên plugin.

### 5.4. Handoff khi lỗi ở nhiều hệ thống

Ví dụ dashboard không tạo được:
1. Consumer xác nhận service ID, action và timestamp.
2. Plugin owner kiểm tra plugin health, request logs và adapter errors.
3. Platform owner kiểm tra workflow/runtime/network.
4. Provider owner kiểm tra API availability, quota và auth changes.
5. Security/IAM kiểm tra token scope/expiry nếu lỗi authorization.
6. Một incident coordinator giữ timeline và next action.
7. Khi chuyển team, giữ ticket owner cho tới khi receiving team acknowledge.

Không chuyển ticket qua lại chỉ với câu “không phải hệ thống của tôi”. Phải ghi evidence, hypothesis, owner tiếp theo và thời điểm phản hồi.

### 5.5. SLA, SLO và error budget

Phân biệt:
- **SLA:** cam kết với consumer/vendor/customer, có consequence.
- **SLO:** mục tiêu reliability nội bộ.
- **SLI:** chỉ số đo thực tế.
- **Support response target:** thời gian bắt đầu triage.
- **Restore target:** mục tiêu khôi phục capability.

Plugin có thể đạt uptime nhưng vẫn không đáp ứng support need nếu ticket không có owner. Đo cả technical availability lẫn time-to-acknowledge, time-to-triage và time-to-restore.

## 6. Contract kỹ thuật và compatibility

### 6.1. API contract

Ghi:
- Endpoint/base URL và auth scheme.
- Request/response schemas.
- Error codes và retryability.
- Timeout/deadline.
- Pagination/filtering.
- Rate limits/quotas.
- Idempotency semantics.
- Webhook event schema/signature.
- API version/deprecation policy.
- Backward compatibility expectations.

Không coi HTTP 200 là action thành công nếu provider trả asynchronous operation chưa hoàn tất. Plugin cần theo dõi operation state và verify postconditions.

### 6.2. Plugin contract với IDP

IDP cần biết:
- Plugin manifest và metadata.
- Supported action IDs và versions.
- Input/output schema.
- Permission declarations.
- Data access purpose.
- Required secrets/configuration.
- Health/readiness contract.
- Telemetry and audit events.
- Support owner and escalation.
- Upgrade/uninstall hooks.

Plugin không được tự đăng ký capability mới hoặc mở rộng permissions mà không qua review.

### 6.3. Compatibility matrix

| Thành phần | Compatibility cần ghi |
|---|---|
| IDP core/API | Min/max supported versions |
| Plugin runtime/SDK | Runtime ABI/SDK versions |
| Provider API | Supported API versions |
| Auth provider | OAuth/OIDC scopes, token format |
| Event schema | Producer/consumer schema versions |
| Database/config | Migration and rollback compatibility |
| OS/container base | Supported image/runtime |
| Other plugins | Dependency and conflict constraints |

Compatibility phải được test trên tổ hợp được support, không chỉ version mới nhất của từng thành phần.

### 6.4. Contract tests

Test:
- Schema conformance.
- Authentication/authorization behavior.
- Error mapping and retry.
- Idempotency.
- Rate-limit handling.
- Webhook signature/replay protection.
- Timeout and partial success.
- API deprecation behavior.
- Tenant isolation.
- Audit event completeness.

Giữ test fixtures đại diện cho provider sandbox và những version còn support.

### 6.5. Backward compatibility và breaking changes

Provider có thể:
- Xóa field hoặc đổi type.
- Thay pagination hoặc rate limits.
- Thay OAuth scopes.
- Thay webhook event names.
- Đổi error semantics.
- Tăng latency hoặc đổi async behavior.

Plugin owner cần theo dõi release notes, sandbox tests và contract changes. Breaking change phải có migration plan, consumer notice và rollback strategy.

## 7. Security, identity và data governance

### 7.1. Plugin permission manifest

Một plugin nên khai báo:
- API scopes.
- Resource types/actions.
- Read/write/admin boundaries.
- Environments/tenants.
- Data categories.
- Network destinations.
- Webhook permissions.
- Secret references.
- Retention and logging requirements.

Permission manifest là input cho review; provider/IAM vẫn phải enforce effective permissions.

### 7.2. Credential isolation

- Credential riêng cho plugin hoặc tenant khi phù hợp.
- Không dùng personal access token của developer.
- Ưu tiên workload identity và short-lived token.
- Scope theo action/target.
- Lưu secret trong secret manager.
- Không log token hoặc authorization headers.
- Rotate/revoke khi owner, scope hoặc provider thay đổi.
- Kiểm tra active sessions và cached credentials.

Shared plugin cần tenant isolation và credential mapping để một consumer không truy cập dữ liệu của consumer khác.

### 7.3. Webhook security

- Verify signature và timestamp.
- Chống replay bằng nonce/event ID.
- Allowlist endpoint/destination khi cần.
- Giới hạn payload size và content type.
- Validate schema và event source.
- Idempotent event processing.
- Không thực thi command tùy ý từ webhook payload.
- Rotate signing secret và hỗ trợ overlap có thời hạn.

### 7.4. Data handling

Xác định:
- Dữ liệu plugin đọc/ghi.
- Data controller/processor roles nếu có.
- Classification và residency.
- Retention, deletion và export.
- Vendor/subprocessor.
- Masking/redaction.
- Audit access.
- Cross-tenant boundary.

Không gửi toàn bộ service metadata, logs hoặc customer payload cho vendor nếu plugin chỉ cần vài attributes để hoạt động.

### 7.5. Supply-chain và runtime security

- Xác minh publisher/artifact signature.
- SBOM và dependency inventory.
- Vulnerability scanning.
- Pin immutable artifact digest.
- Review install scripts/permissions.
- Sandbox/isolated runtime.
- Egress restriction.
- Resource limits.
- Signed release provenance.
- Patch and disclosure process.

Plugin có quyền rộng là code có thể thực thi trong trust boundary của IDP. Đánh giá code/package và runtime privileges theo mức độ tác động.

## 8. Configuration, tenancy và operational boundaries

### 8.1. Tách configuration khỏi code

Config có thể gồm:
- Provider endpoint và region.
- Tenant/project mapping.
- Feature flags.
- Rate limits.
- Timeout/retry.
- Resource naming conventions.
- Default labels/tags.
- Data handling mode.
- Support route.
- Credential references.

Không lưu secret trực tiếp trong plugin manifest hoặc config repo nếu không có secret encryption/management được phê duyệt.

### 8.2. Config schema và validation

Mỗi config field cần:
- Type, required/optional và default.
- Allowed values/ranges.
- Sensitive classification.
- Source of truth.
- Update semantics.
- Restart/reload behavior.
- Validation and error message.
- Backward compatibility.

Validate config trước khi apply. Một config thay tenant ID hoặc endpoint có thể chuyển dữ liệu sang sai boundary.

### 8.3. Multi-tenant isolation

Plugin shared cần bảo đảm:
- Mỗi request có tenant context được xác minh.
- Data queries filter theo tenant ở server side.
- Credential không dùng chung vượt scope.
- Rate limits/fairness theo tenant.
- Logs/metrics không làm lộ tenant data.
- Cache keys có tenant dimension.
- Webhooks được bind với tenant/resource.
- Cross-tenant tests là bắt buộc.

Không tin tenant ID do client tự gửi mà không kiểm tra mapping/authorization.

### 8.4. Failure isolation và blast radius

- Bulkhead/worker pool riêng cho plugin critical.
- Circuit breaker khi provider lỗi.
- Queue có bounded backlog và dead-letter handling.
- Rate limit để một tenant không chiếm hết capacity.
- Timeout có budget.
- Retry với jitter/backoff, không retry storm.
- Feature flag/disable capability theo scope.
- Degraded mode có semantics rõ.

Một plugin lỗi không nên làm toàn bộ portal hoặc các self-service actions không liên quan bị treo.

### 8.5. Ownership của runtime

Ghi rõ ai chịu trách nhiệm:
- Deploy/scale plugin runtime.
- Rotate runtime secrets.
- Patch base image/dependencies.
- Monitor queue/worker/latency.
- Backup config/state.
- Respond to runtime incidents.
- Upgrade SDK/API.
- Uninstall and clean resources.

Plugin vendor có thể hỗ trợ package nhưng platform team vẫn chịu trách nhiệm runtime nếu chạy trong cluster của tổ chức. 

## 9. Observability và vận hành plugin

### 9.1. Plugin có SLI riêng

Đừng chỉ monitor health của IDP core. Mỗi plugin cần SLI phản ánh capability:
- Availability của action/endpoint.
- Successful operation rate.
- Latency theo action và provider.
- Queue age/backlog nếu asynchronous.
- Provider error/rate-limit rate.
- Authentication/authorization failures.
- Webhook delivery and processing success.
- Config validation failures.
- Time to recover sau outage.
- Version distribution và outdated instances.

Một plugin có thể process HTTP requests bình thường nhưng action thực tế vẫn thất bại vì provider API hoặc permission đã đổi.

### 9.2. Tách plugin health khỏi provider health

Ví dụ dashboard provisioning:
- Plugin process health: worker/API sống.
- Connector health: token còn hợp lệ.
- Provider health: observability API phản hồi.
- Capability health: create/update dashboard thành công.
- Consumer health: service team truy cập dashboard đúng tenant.

Dashboard tổng hợp nên hiển thị từng lớp để triage nhanh. Không đánh dấu plugin healthy chỉ vì process trả HTTP 200.

### 9.3. Telemetry cần correlation

Mỗi operation nên có:
- Plugin ID/version.
- Action ID/version.
- Service/tenant ID.
- Initiating actor và execution principal.
- Provider request ID.
- Workflow/operation ID.
- Policy/permission context reference.
- Latency, status và error category.

Không log token, secret, raw customer payload hoặc query nhạy cảm. Dùng redaction và access control cho logs/traces.

### 9.4. Alerting theo impact

Alert hữu ích:
- Capability success rate giảm dưới SLO.
- Token/scope sắp hết hạn hoặc bị revoke.
- Provider API error/rate-limit tăng.
- Webhook backlog hoặc signature failures.
- Plugin version không còn support.
- Config drift hoặc tenant mapping mismatch.
- Plugin owner/on-call không tồn tại.
- Vulnerability vượt remediation deadline.

Không alert mọi lỗi retryable thành SEV1. Kết hợp severity, affected tenants, criticality và workaround.

### 9.5. Health check và synthetic transaction

Health check nên có:
- Liveness: process có thể chạy.
- Readiness: plugin sẵn sàng nhận request.
- Dependency check: connector/provider reachable, nếu phù hợp.
- Synthetic transaction: thực hiện action không gây side effect nguy hiểm trong sandbox.
- Permission check: token có scopes dự kiến, không truy xuất data thừa.

Không chạy synthetic create/delete trên production nếu không có test resource, cleanup và rate limit.

## 10. Versioning, release và nâng cấp

### 10.1. Semantic versioning và release channels

Có thể dùng:
- MAJOR: breaking API/config/permission/runtime changes.
- MINOR: backward-compatible capability additions.
- PATCH: bug fixes/security patches không đổi contract.

Release channel:
- Experimental: limited users, no production guarantee.
- Preview: pilot cohort và feedback.
- Stable: support commitment.
- LTS: chỉ khi có nhu cầu và nguồn lực duy trì lâu dài.

SemVer chỉ hữu ích khi plugin thực sự giữ compatibility contract. Nếu permission hoặc data behavior thay đổi, ghi rõ impact ngay cả khi version number không đổi theo SemVer.

### 10.2. Compatibility policy

Cần công bố:
- Supported IDP core/API versions.
- Supported provider API versions.
- Minimum plugin version.
- Runtime/SDK compatibility.
- Configuration schema migration.
- Event schema compatibility.
- End-of-support dates.
- Security patch policy.

Không để plugin chạy vô thời hạn trên API version đã bị provider ngừng hỗ trợ.

### 10.3. Upgrade workflow

1. Đọc release notes và provider/API changes.
2. Kiểm tra security advisories và dependency vulnerabilities.
3. Chạy unit/contract/integration tests.
4. Kiểm tra permission delta và data flow delta.
5. Test migration trên sandbox.
6. Canary theo cohort/tenant.
7. Monitor SLI/error budget và provider responses.
8. Mở rộng rollout theo gates.
9. Verify audit/telemetry.
10. Giữ rollback artifact/config hoặc forward-fix plan.

Nếu upgrade đổi OAuth scopes, không tự động xin thêm scope mà chưa review lại.

### 10.4. Database/config migrations

Nếu plugin có state:
- Migration phải có version.
- Backup trước thay đổi có thể destructive.
- Support forward/backward compatibility theo rollout strategy.
- Không để old/new plugin versions ghi schema không tương thích cùng lúc.
- Có rollback/repair procedure.
- Verify migration trước khi tăng rollout.

### 10.5. Rollback và hotfix

Rollback cần kiểm tra:
- Provider API còn chấp nhận version cũ?
- Token/scopes có tương thích?
- Data/config migration có thể đọc ngược?
- Webhook schema có thể được xử lý?
- Có vulnerability khiến không thể rollback?
- Có side effect đã xảy ra không thể đảo?

Nếu rollback không an toàn, dùng forward fix hoặc disable capability theo scope. Hotfix vẫn cần owner, artifact provenance và audit.

## 11. Deprecation, offboarding và uninstall

### 11.1. Trigger deprecation

- Provider API/version sắp sunset.
- Plugin không còn owner hoặc maintainer.
- Capability được thay thế bằng plugin khác.
- Vendor contract/license kết thúc.
- Security risk không thể khắc phục.
- Adoption thấp và maintenance cost cao.
- IDP core bỏ API/SDK cũ.
- Plugin không còn đáp ứng support commitment.

### 11.2. Deprecation notice

Thông báo cần nêu:
- Plugin ID và versions bị ảnh hưởng.
- Lý do và risk.
- Replacement plugin/capability.
- Consumer teams/tenants.
- Migration guide và compatibility mapping.
- Timeline: announced, deprecated, read-only, disabled, end-of-support.
- Support/escalation contact.
- Exception process và sunset date.

Không tắt plugin ngay sau khi công bố deprecation nếu consumers cần migration window, trừ security emergency.

### 11.3. Offboarding checklist

- Inventory consumers, workflows, resources và webhook subscriptions.
- Migrate consumers sang replacement hoặc disable capability.
- Stop new installs/configurations.
- Drain operations và queue.
- Revoke OAuth grants, API tokens và service identities.
- Remove webhook endpoints/subscriptions.
- Remove secrets/configuration và rotate shared credentials nếu cần.
- Uninstall runtime/package.
- Xóa plugin-specific resources; giữ shared resources.
- Close license/vendor contract.
- Archive logs, audit, SBOM và lifecycle history theo retention.
- Remove catalog capability hoặc đánh dấu tombstone.
- Verify no residual access, jobs, billing hoặc orphan resources.

### 11.4. Uninstall phải có semantics rõ

Tách các hành động:
- Disable new invocations.
- Suspend event intake.
- Drain in-flight work.
- Revoke provider credentials.
- Remove runtime deployment.
- Delete plugin-created resources.
- Remove catalog registration.
- Archive evidence.

Không mặc định uninstall package sẽ xóa dashboard, cloud resources hoặc dữ liệu do plugin đã tạo. Resource disposition phải theo owner và policy của hệ thống đích.

### 11.5. Security emergency deactivation

Nếu phát hiện plugin compromise:
- Disable invocation/ingress hoặc isolate runtime.
- Revoke compromised credentials và webhook secrets.
- Block artifact/version ở admission/runtime.
- Preserve forensic logs and evidence.
- Xác định provider resources/actions đã thực hiện.
- Thông báo affected owners/security incident commander.
- Dùng fallback/manual workflow cho capability critical.
- Chỉ re-enable sau remediation và security approval.

Không xóa plugin ngay nếu cần giữ evidence hoặc điều tra supply chain.

## 12. Plugin registry, manifest và lifecycle API

### 12.1. Manifest mẫu

~~~yaml
apiVersion: platform.example/v1
kind: Plugin
metadata:
  id: observability-dashboard
  displayName: Observability Dashboard Provisioner
  publisher: platform-integrations
spec:
  version: 2.4.1
  releaseChannel: stable
  riskTier: 2
  supportedIdpApi:
    minimum: 3.2
    maximum: 3.x
  capabilities:
    - dashboard.create
    - dashboard.update
    - alert.link
  permissions:
    - resource: dashboard
      actions: [read, create, update]
      scope: service-tenant
  data:
    categories: [service-metadata, operational-metrics]
    residency: internal-region
    retention: provider-policy
  runtime:
    model: shared-worker
    owner: team-platform-integrations
  support:
    tier: production-supported
    primary: platform-integrations-oncall
    providerEscalation: observability-support
  lifecycle:
    state: stable
    reviewDate: "2027-06-01"
~~~

Manifest chỉ là declaration. Backend registry cần validate publisher, schema, signature, ownership, permission grant và provider configuration.

### 12.2. Registry metadata

Registry nên lưu:
- Plugin ID, publisher, artifact digest và signature.
- Installed version/release channel.
- Supported API/runtime matrix.
- Risk tier và permission manifest.
- Enabled tenants/environments.
- Owner/support contacts.
- Health/SLO/usage.
- Dependencies/conflicts.
- Last review/upgrade dates.
- Deprecation/end-of-support dates.
- Lifecycle state và audit history.

### 12.3. Lifecycle state machine

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> ASSESSING: owner and scope resolved
    ASSESSING --> REJECTED: risk or support unacceptable
    ASSESSING --> APPROVED: reviews passed
    APPROVED --> INSTALLING: artifact and config validated
    INSTALLING --> VALIDATING: permissions and contracts checked
    VALIDATING --> ENABLED: pilot gates pass
    VALIDATING --> INSTALL_FAILED: validation fails
    INSTALL_FAILED --> INSTALLING: remediation
    ENABLED --> DEGRADED: SLO or dependency breach
    DEGRADED --> ENABLED: recovery verified
    ENABLED --> UPGRADING: approved release
    UPGRADING --> ENABLED: canary and verification pass
    UPGRADING --> DEGRADED: rollback or remediation
    ENABLED --> DEPRECATED: sunset approved
    DEPRECATED --> OFFBOARDING: consumers migrated
    OFFBOARDING --> REVOKING: invocations drained
    REVOKING --> UNINSTALLING: credentials revoked
    UNINSTALLING --> ARCHIVED: resources and evidence resolved
    ARCHIVED --> [*]
    ENABLED --> SUSPENDED: security/emergency action
    SUSPENDED --> ENABLED: security reapproval
    SUSPENDED --> OFFBOARDING: permanent removal
~~~

DEGRADED, SUSPENDED và DEPRECATED có semantics khác nhau. DEGRADED vẫn có thể phục vụ; SUSPENDED chặn invocation; DEPRECATED ngừng onboarding nhưng có thể tiếp tục support trong migration window.

### 12.4. API ví dụ

~~~http
POST /platform/v1/plugins/observability-dashboard/install
Content-Type: application/json

{
  "version": "2.4.1",
  "releaseChannel": "stable",
  "targetTenants": ["team-commerce"],
  "environment": "production"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/plugin-operations/PLG-204
~~~

Theo dõi:

~~~http
GET /platform/v1/plugin-operations/PLG-204
~~~

Response cần có state, validation results, permission grants, provider operation references, health status, blockers và support owner. Không trả credential hoặc secret values.

### 12.5. Orchestration và idempotency

Plugin install/upgrade/offboard có thể gọi nhiều provider. Workflow cần:
- Durable operation state.
- Idempotency key.
- Per-step operation IDs.
- Provider-state reconciliation trước retry.
- Approval/permission revalidation.
- Timeout, backoff và circuit breaker.
- Compensation cho grant/config changes có thể đảo.
- Manual gate cho permission expansion và data deletion.
- Explicit owner/deadline cho partial states.

HTTP 202 chỉ nghĩa workflow được nhận. Chỉ báo ENABLED khi validation và postconditions đã đạt.

## 13. Vendor management, licensing và exit strategy

### 13.1. Vendor due diligence

Đánh giá:
- Company/product support history.
- Security posture và vulnerability disclosure.
- Data processing/subprocessor.
- Data residency/retention/deletion.
- Incident notification commitments.
- API deprecation/change policy.
- Support hours, severity response và escalation.
- Backup/restore and continuity.
- Contract term, renewal, price changes.
- Exportability và portability.

Với plugin open-source, vendor review được thay bằng maintainer/community health, license, release activity, security advisories và khả năng fork/maintain nội bộ.

### 13.2. Licensing và cost model

Xác định:
- Per-seat, per-tenant, per-request hoặc usage-based pricing.
- Sandbox/production licensing.
- Overage và rate-limit fees.
- Support tier charges.
- Data retention/egress costs.
- Renewal dates và cancellation notice.
- Shared plugin chargeback/allocation.

Không để plugin tự bật usage-based feature mà không có quota/budget guardrail.

### 13.3. Contract và service responsibility

Hợp đồng hoặc internal service agreement nên nói rõ:
- Product functionality và support scope.
- Availability/maintenance windows.
- Security incident notification.
- API compatibility/deprecation notice.
- Data processing/retention/deletion.
- Subcontractors.
- Escalation and response commitments.
- Evidence/audit cooperation.
- Termination, data export và transition support.

### 13.4. Exit strategy trước khi install

Trước khi enable plugin production, xác định:
- Export config/state/data ra định dạng nào.
- Replacement plugin/adapter hoặc manual fallback.
- Cách chuyển webhook/event consumers.
- Cách revoke credentials và vendor grants.
- Resource nào plugin tạo và ai sở hữu.
- Cách uninstall mà không mất IDP core state.
- Thời gian transition và support owner.

Exit strategy không phải thủ tục cuối đời; nó ảnh hưởng kiến trúc và mức độ coupling ngay từ đầu.

## 14. Case study A — Observability plugin đổi API và OAuth scope

### 14.1. Tình huống

Plugin observability-dashboard đang được 40 service teams sử dụng. Provider công bố API v1 sẽ ngừng sau 60 ngày và OAuth scope dashboard.write được tách thành dashboard.create và dashboard.update. Một số request tạo dashboard bắt đầu trả 403 sau khi token được rotate.

### 14.2. Triage và ownership

1. Platform on-call nhận alert capability success rate giảm.
2. Plugin owner xác định lỗi tập trung ở provider auth/API, không phải IDP core.
3. Security/IAM owner review scope mới và xác nhận quyền cần thiết.
4. Provider support xác nhận timeline sunset và behavior.
5. Consumer inventory xác định 40 teams, versions và dashboard actions.
6. Incident coordinator mở issue chung, giữ owner tới khi từng workstream acknowledge.

### 14.3. Upgrade plan

1. Cập nhật adapter và permission manifest.
2. Review scope expansion/renaming theo least privilege.
3. Chạy contract tests với provider sandbox.
4. Test tenant isolation, create/update và failure behavior.
5. Publish preview version cho cohort nhỏ.
6. Cấp scope mới có approval; không cấp admin scope để workaround.
7. Canary theo tenants và monitor 403/success/latency.
8. Rollout stable, theo dõi SLO.
9. Revoke old scope/token sau khi consumers chuyển.
10. Ghi provider/API version, permission change và release evidence.

### 14.4. Support handoff

- Plugin owner chịu trách nhiệm adapter và release.
- IAM/security chịu trách nhiệm scope review.
- Provider support xử lý API contract/provider-side failures.
- Service teams xác nhận dashboard use-case và data scope.
- Platform on-call điều phối incident và communication.

### 14.5. Definition of Done

- Tất cả production tenants dùng supported plugin/API version.
- Scope mới tối thiểu và đã được duyệt.
- Dashboard create/update success rate đạt SLO.
- Token cũ/permission cũ được revoke.
- Không còn consumers ở API v1.
- Known issues, runbooks và support contacts cập nhật.
- Incident/postmortem actions có owner và deadline.

## 15. Failure modes và cách phục hồi

### 15.1. Bảng tình huống

| Failure | Hậu quả | Phản ứng |
|---|---|---|
| Plugin không có owner | Incident không ai nhận | Assign accountable owner trước enable |
| Vendor API sunset đột ngột | Actions thất bại | Version matrix, adapter fallback và escalation |
| OAuth scope bị đổi | 401/403 hoặc privilege expansion | Reassess scope, rotate and test |
| Shared token hết hạn | Nhiều tenants cùng outage | Expiry monitoring, renewal runbook |
| Webhook replay | Action duplicate | Signature, timestamp, nonce/idempotency |
| Tenant mapping sai | Cross-tenant data access | Fail closed, isolate, audit and investigate |
| Provider rate limit | Queue backlog | Backoff/jitter, quota and circuit breaker |
| Plugin update schema breaking | Runtime/config failure | Canary, migration and rollback plan |
| Plugin vulnerability | IDP compromise | Suspend/isolate, revoke, preserve evidence |
| Plugin runtime crash | Capability unavailable | Health alert, restart/rollback and fallback |
| Support ticket handoff gap | Incident kéo dài | Named coordinator and acknowledged ownership |
| Vendor support unavailable | Recovery delay | Internal runbook and alternate path |
| Uninstall bỏ sót webhook | Event còn gọi endpoint | Offboarding inventory and verification |
| Credential revoke timeout | Access còn tồn tại | REVOCATION_PENDING and provider reconcile |
| Shared plugin noisy neighbor | Tenant khác bị ảnh hưởng | Quotas, bulkheads and fairness |
| Plugin tạo orphan resources | Chi phí/security exposure | Resource ownership tags and cleanup job |
| License renewal missed | Capability bị khóa | Renewal owner and calendar alerts |
| Audit không có provider IDs | Không truy được action | Correlation IDs and provider-native evidence |

### 15.2. Partial state phải hiển thị

- **INSTALL_VALIDATION_PENDING:** package đã cài nhưng chưa enable.
- **PERMISSION_REVIEW_PENDING:** thiếu review/grant.
- **PROVIDER_DEGRADED:** provider lỗi, plugin process vẫn healthy.
- **UPGRADE_BLOCKED:** compatibility/security gate chưa đạt.
- **SUSPENDED_SECURITY:** invocation bị khóa vì incident.
- **DEPRECATION_PENDING:** consumers đang migration.
- **REVOCATION_PENDING:** token/scope chưa được provider xác nhận revoke.
- **OFFBOARDING_PARTIAL:** runtime đã gỡ nhưng resources/webhooks còn.
- **SUPPORT_OWNER_MISSING:** không có primary/backup support owner.

Không gộp tất cả thành ENABLED hoặc DISABLED. State cần nói rõ capability nào hoạt động, tenant nào bị ảnh hưởng và ai chịu trách nhiệm bước tiếp theo.

### 15.3. Provider outage và degraded mode

Nếu provider outage:
- Xác định capability có thể cache/read-only hay phải fail.
- Không queue vô hạn write operations.
- Giữ idempotency và event ordering.
- Có dead-letter/replay policy.
- Thông báo consumer teams và workaround.
- Tôn trọng provider retry-after/rate limit.
- Theo dõi recovery và reconcile pending operations.

Degraded mode cần được thiết kế trước. Không tự tạo fallback dùng credential khác rộng hơn hoặc gửi data sang hệ thống không được duyệt.

## 16. Kiểm thử plugin lifecycle và support model

### 16.1. Ma trận kiểm thử

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Ownership | Primary/backup/support owner tồn tại | Owner rời team, escalation dead end |
| Manifest | Schema, signature và publisher hợp lệ | Unknown permission/artifact unsigned |
| Compatibility | Supported IDP/provider matrix pass | Unsupported API/SDK |
| Auth | Scope tối thiểu hoạt động | Over-scoped/shared token |
| Tenant isolation | Data đúng tenant | Cross-tenant selector/cache leak |
| Webhook | Signature và event schema hợp lệ | Replay/forged payload |
| API contract | Error/retry/idempotency đúng | Timeout/429/partial success |
| Runtime | Health/readiness/SLO đạt | Crash/noisy neighbor |
| Upgrade | Canary và rollback pass | Breaking migration |
| Support | Escalation đúng team | Ticket chuyển vòng không owner |
| Deprecation | Consumers nhận notice | Consumer không được inventory |
| Offboarding | Credential/webhook/resource cleanup | Residual token/job/resource |
| Audit | Provider IDs và actor correlation | Secret trong logs/missing evidence |
| Licensing | Entitlement đúng | Renewal/overage unexpected |
| Recovery | Fallback và restore được test | Vendor outage không có workaround |

### 16.2. Negative tests quan trọng

1. Manifest khai báo scope chưa được approve → reject install.
2. Publisher signature invalid → không load package.
3. Plugin đòi wildcard admin scope nhưng capability chỉ cần read → security gate fail.
4. Consumer gửi tenant ID khác tenant mapping → deny.
5. Webhook signature sai hoặc timestamp cũ → reject.
6. Provider trả 429 → backoff, không retry storm.
7. Provider timeout sau create → reconcile operation trước retry.
8. API v1 bị sunset → version gate chặn enable mới.
9. Plugin update thêm permission → yêu cầu review lại.
10. Plugin health xanh nhưng capability synthetic test fail → báo degraded.
11. Primary support owner rời team → support readiness fail.
12. Ticket escalation không có receiving owner → không close handoff.
13. Uninstall nhưng webhook subscription còn → offboarding incomplete.
14. Token revoke pending → plugin không báo archived.
15. Shared runtime tenant A làm cạn quota tenant B → isolation/fairness test fail.
16. Config update đổi provider endpoint sang domain ngoài allowlist → deny.
17. Plugin logs authorization header → security test fail.
18. License hết hạn trong lúc operation đang chạy → state/consumer communication đúng.
19. Rollback version cũ không tương thích schema mới → block rollback, require forward fix.
20. Provider support case đóng nhưng internal incident chưa có verification → chưa close incident.

### 16.3. End-to-end lifecycle rehearsal

~~~text
1. Propose plugin với capability, owner, provider và risk tier.
2. Review manifest, data flow, scopes và support contract.
3. Verify publisher/artifact signature và dependencies.
4. Install vào sandbox, cấu hình tenant và secret references.
5. Chạy contract, negative, webhook và isolation tests.
6. Pilot với một cohort; monitor SLI và support intake.
7. Promote stable theo approval.
8. Mô phỏng provider API/scope change; chạy upgrade canary.
9. Mô phỏng provider outage và incident escalation.
10. Deprecate plugin; migrate consumer sang replacement.
11. Revoke grants/webhooks và uninstall runtime.
12. Verify resources, cost, evidence và archive lifecycle.
~~~

Thực hiện với sandbox provider, synthetic data và credentials có thể revoke. Không dùng plugin có privileged production scope để diễn tập nếu chưa có change approval.

## 17. Đo lường lifecycle và developer experience

### 17.1. KPI

| Metric | Ý nghĩa |
|---|---|
| **Plugin adoption** | Số teams/tenants dùng plugin có hiệu lực |
| **Capability success rate** | Tỷ lệ action plugin hoàn tất và verified |
| **Plugin availability** | Availability của capability theo SLO |
| **Provider dependency availability** | Availability của provider độc lập |
| **Time to onboard** | Từ proposal tới enabled stable |
| **Time to support acknowledgement** | Thời gian có người nhận issue |
| **Time to restore** | Thời gian khôi phục capability |
| **Version currency** | Tỷ lệ instances ở supported versions |
| **Permission review freshness** | Tỷ lệ grants còn review hợp lệ |
| **Support ownership coverage** | Tỷ lệ plugins có primary/backup và escalation |
| **Deprecation completion** | Consumers migrate trước sunset |
| **Offboarding completeness** | Credential/webhook/resource cleanup verified |
| **Plugin-caused incident rate** | Incident do plugin/provider integration |
| **Developer effort** | Thời gian/ticket cần để hoàn thành capability |

### 17.2. Định nghĩa metric

~~~text
capability_success_rate =
  plugin_operations_verified_success
  / plugin_operations_started

support_ownership_coverage =
  enabled_plugins_with_primary_backup_and_escalation
  / all_enabled_plugins

supported_version_rate =
  active_instances_on_supported_versions
  / all_active_plugin_instances

offboarding_completeness =
  offboarded_plugins_with_all_required_revocations_verified
  / plugins_entering_offboarding

time_to_restore =
  capability_recovery_verified_at
  - incident_detected_at
~~~

Phân nhóm theo risk tier, provider, plugin version, tenant count và criticality. Không cộng provider outage vào plugin code defect nếu nguyên nhân khác; nhưng vẫn đo end-to-end capability availability mà consumer trải nghiệm.

### 17.3. Ví dụ scorecard giả định

Một IDP có 12 plugins:
- 9 có primary và backup support owner.
- 2 chỉ có một maintainer.
- 1 không có owner rõ.
- 10 đang ở supported version.
- 1 plugin có permission review quá hạn.
- 2 plugin đang deprecation, còn 3 consumers chưa migrate.
- 1 plugin offboarding còn webhook subscription chưa revoke.

Không coi 75% owner coverage là đủ cho plugin critical; plugin không owner và webhook chưa revoke là những gap có ưu tiên khác nhau. Dashboard cần drill-down theo risk tier và capability impact.

### 17.4. Đo trải nghiệm developer

Hỏi consumer:
- Có tìm được plugin phù hợp và hiểu permission không?
- Onboarding có rõ owner/support route không?
- Khi lỗi có biết ticket thuộc team nào không?
- Error message có hướng dẫn hành động tiếp theo không?
- Upgrade/deprecation có đủ thời gian và migration guide không?
- Có phải tự quản lý credential hoặc manual workaround không?

Một plugin phổ biến nhưng tạo nhiều support tickets hoặc khó offboard có thể không phải capability tốt.

## 18. Anti-pattern và nguyên tắc thiết kế

| Anti-pattern | Rủi ro | Cách tốt hơn |
|---|---|---|
| Install plugin không có owner | Không ai chịu trách nhiệm | Owner/support gate trước enable |
| Chỉ dựa vào vendor support | Internal runtime/config không có owner | Shared responsibility matrix |
| Một credential admin dùng cho mọi tenants | Blast radius/cross-tenant leak | Scoped identity per capability/tenant |
| Plugin chỉ có process health | Capability/provider lỗi bị bỏ sót | End-to-end synthetic SLI |
| Không có compatibility matrix | Upgrade bất ngờ gây outage | Contract tests/version support |
| Auto-upgrade mọi plugin production | Breaking change lan rộng | Release channels/canary |
| Không review permission delta | Plugin upgrade mở rộng privilege | Permission diff approval |
| Ticket chuyển vòng giữa teams | Incident không có owner | Coordinator và acknowledged handoff |
| Không có support hours | Kỳ vọng sai lúc incident | Published support tier |
| Vendor API change không theo dõi | Integration hỏng khi sunset | Provider change watch and compatibility tests |
| Shared plugin không tenant isolation | Data leakage/noisy neighbor | Tenant context, quotas and tests |
| Webhook không verify signature | Forged/replayed events | Signature, timestamp, nonce |
| Log token/payload nhạy cảm | Credential/data leakage | Redaction and access control |
| Không có exit strategy | Vendor lock-in | Export, replacement and offboarding plan |
| Uninstall chỉ xóa package | Token/webhook/resources còn | Full offboarding workflow |
| Deprecate không có consumer list | Team bị bất ngờ | Usage inventory and notice |
| Không có backup support owner | Owner nghỉ phép làm support gián đoạn | Primary/backup and escalation |
| Đóng incident khi vendor ticket đóng | Capability chưa verify | Internal postcondition verification |
| Không lưu provider operation IDs | Audit không truy vết | Correlation and provider evidence |
| Để plugin cũ không được support vẫn enabled | Security/compatibility debt | Enforce end-of-support policy |

Nguyên tắc trung tâm: **plugin chỉ nên được enable khi có owner, permission scope, compatibility contract và support path; chỉ nên offboard khi consumers, grants, webhooks và resources đã được xử lý có bằng chứng**.

## 19. Lộ trình triển khai quản trị plugin trong IDP

### Giai đoạn 1 — Plugin inventory và ownership

1. Inventory plugins/connectors/extensions hiện tại.
2. Xác định publisher, version, runtime, consumers và provider dependencies.
3. Gán primary/backup owner, support tier và escalation.
4. Phân loại risk tier, permissions và data flows.
5. Đánh dấu plugin không owner, unsupported hoặc unused.
6. Chọn plugin pilot theo criticality.

**Đầu ra:** plugin registry có owner, support và lifecycle state.

### Giai đoạn 2 — Contract và security baseline

1. Chuẩn hóa plugin manifest/API contract.
2. Định nghĩa permission manifest và secret handling.
3. Định nghĩa compatibility matrix và release policy.
4. Xây contract/security/tenant-isolation tests.
5. Định nghĩa SLO, support hours và severity.
6. Thiết kế vendor/exit requirements.

**Đầu ra:** điều kiện onboarding rõ trước khi plugin được enable.

### Giai đoạn 3 — Lifecycle workflow

1. Xây propose/assess/approve/install/validate/enable states.
2. Thêm provider adapters và durable operation records.
3. Tích hợp permission grants, audit và health checks.
4. Xây upgrade/canary/rollback workflow.
5. Xây deprecation/offboarding/revoke workflow.
6. Thêm idempotency, retries và residual resource reconciliation.

**Đầu ra:** plugin lifecycle có thể vận hành end-to-end.

### Giai đoạn 4 — Support operations

1. Công bố support tiers, on-call và escalation matrix.
2. Thiết lập incident routing và handoff acknowledgment.
3. Xây runbooks cho auth, API, provider outage và upgrade.
4. Diễn tập support ownership khi vendor/provider lỗi.
5. Theo dõi time-to-acknowledge/time-to-restore.
6. Review plugin owners và support coverage.

**Đầu ra:** mỗi plugin production có support path kiểm chứng được.

### Giai đoạn 5 — Governance liên tục

1. Review permissions, versions và owners định kỳ.
2. Theo dõi end-of-support, contract renewal và deprecation.
3. Rà unused plugins và orphan resources.
4. Đo adoption, capability SLI, support burden và cost.
5. Cập nhật marketplace/catalog metadata.
6. Đưa lessons learned vào plugin templates và onboarding.

**Đầu ra:** plugin ecosystem được quản lý như danh mục sản phẩm có vòng đời.

### 19.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Plugin product owner | Capability, roadmap, lifecycle và adoption |
| Plugin maintainer | Code, releases, compatibility và fixes |
| IDP platform owner | Runtime, integration framework và workflow |
| Provider owner/vendor | Provider service, API, support và incident |
| Security/IAM | Permission review, secrets, identity và revocation |
| Data owner | Data classification, access, retention và residency |
| Service consumer owner | Service config, use-case và consumer validation |
| Support coordinator | Intake, triage, escalation và handoff |
| Procurement/vendor manager | Contract, license, renewal và exit |

## 20. Checklist và bài tập thực hành

### 20.1. Checklist trước khi enable plugin production

**Ownership và support**
- [ ] Plugin ID, publisher và artifact source được xác minh.
- [ ] Primary/backup owner và maintainer được gán.
- [ ] Provider owner và escalation contact được xác định.
- [ ] Support tier, hours, severity và response targets được công bố.
- [ ] Runbook và incident handoff có người nhận.

**Contract và compatibility**
- [ ] Plugin manifest/API schema hợp lệ.
- [ ] Supported IDP/provider/runtime versions được ghi.
- [ ] Contract tests, error/retry/idempotency tests đạt.
- [ ] Release channel và upgrade/rollback strategy rõ.
- [ ] Provider deprecation/change policy được theo dõi.

**Security và data**
- [ ] Permission manifest và risk tier được review.
- [ ] Credential scope tối thiểu, có owner và rotation.
- [ ] Webhook signature/replay protection được bật.
- [ ] Tenant isolation/data flow/residency/retention được xác nhận.
- [ ] Artifact signature/SBOM/vulnerability checks đạt.
- [ ] Logs không chứa secrets hoặc payload không cần.

**Operations và lifecycle**
- [ ] Capability SLI, health checks và alerts hoạt động.
- [ ] Provider/plugin failure được phân biệt.
- [ ] Quota/rate limit/circuit breaker/degraded mode rõ.
- [ ] Upgrade/canary/rollback đã test.
- [ ] Deprecation/offboarding/credential revoke path có runbook.
- [ ] License/cost/renewal/exit strategy có owner.
- [ ] Registry state, audit và support history được lưu.

### 20.2. Bài tập A — Đánh giá plugin observability

Một plugin cần đọc service metadata, tạo dashboard và ghi alert rules trên hệ thống observability dùng chung.

Hãy:
1. Phân loại risk tier và capability.
2. Lập permission manifest và data flow.
3. Gán plugin/platform/provider/consumer owners.
4. Định nghĩa support tier, SLO và escalation.
5. Xây contract tests và tenant isolation tests.
6. Xác định điều kiện enable stable.

**Tiêu chí đạt:** có owner, support path và permission scope rõ trước khi plugin được dùng production.

### 20.3. Bài tập B — Provider thay API và scope

Provider sunset API v1 trong 60 ngày và thay OAuth scope. Plugin hiện có 40 consumers.

Hãy:
- Xác định owner cho compatibility, IAM và provider incident.
- Lập version/consumer inventory.
- Thiết kế contract tests và canary.
- Đánh giá permission delta.
- Lập migration notice và support escalation.
- Xác định điều kiện revoke scope cũ.

### 20.4. Bài tập C — Plugin không còn maintainer

Plugin provisioning được 15 teams dùng nhưng maintainer rời tổ chức; vendor không hỗ trợ package hiện tại.

Hãy:
1. Xác định interim owner và risk tier.
2. Kiểm kê permissions, secrets, versions và resources.
3. Quyết định freeze new installs, fork, replace hay deprecate.
4. Thiết kế support coverage trong transition.
5. Xác định audit/evidence và exit criteria.

### 20.5. Bài tập D — Incident do webhook giả mạo

Plugin nhận webhook không có signature verification và tạo ticket/deploy event từ payload.

Hãy:
- Xác định trust boundary và impact.
- Disable hoặc isolate event intake theo scope.
- Rotate signing secret/credential nếu cần.
- Bổ sung signature, timestamp, nonce và idempotency.
- Tìm actions đã bị kích hoạt và preserve evidence.
- Định nghĩa điều kiện re-enable.

### 20.6. Bài tập E — Offboarding plugin

Plugin cũ đã được thay thế, nhưng còn token, webhook subscription và hai cloud resources do plugin tạo.

Hãy:
1. Inventory consumers, grants, webhooks và resources.
2. Migrate consumers và drain pending operations.
3. Revoke credentials và verify provider state.
4. Xác định resource owner/disposition.
5. Uninstall runtime và archive evidence.
6. Định nghĩa trạng thái nào mới cho phép ARCHIVED.

### Câu hỏi tự kiểm tra

1. Plugin khác connector và adapter thế nào?
2. Vì sao plugin cần lifecycle identity ổn định?
3. Ai chịu trách nhiệm runtime khi vendor cung cấp package?
4. Risk tier nên dựa vào yếu tố nào?
5. Plugin support tier khác SLA/SLO ra sao?
6. Support handoff cần thông tin gì?
7. Vì sao capability success rate khác process uptime?
8. Permission manifest có vai trò gì?
9. Shared plugin phải bảo đảm tenant isolation ra sao?
10. Webhook cần chống replay như thế nào?
11. Version compatibility matrix cần bao gồm thành phần nào?
12. Vì sao permission delta cần review khi upgrade?
13. Khi nào cần canary và rollback?
14. Deprecation khác uninstall thế nào?
15. Offboarding phải revoke những loại access nào?
16. Vì sao uninstall package không đảm bảo xóa plugin-created resources?
17. Khi plugin compromise, vì sao cần preserve evidence?
18. API trả 202 có nghĩa plugin đã ENABLED chưa?
19. Metric nào đo support ownership coverage?
20. Exit strategy nên được xác định ở giai đoạn nào?

**Tiêu chí hoàn thành:** giải thích được chuỗi **plugin proposal → ownership/risk assessment → contract/security approval → install/configure → validate/enable → operate/support → upgrade/deprecate → revoke/offboard → archive and lifecycle review**.

## Kết luận

**Quản lý plugin theo vòng đời và trách nhiệm hỗ trợ rõ ràng** giúp IDP mở rộng capability mà vẫn giữ được tính ổn định, bảo mật và khả năng hỗ trợ. Plugin production cần có định danh, owner, permission manifest, compatibility contract, support tier và exit strategy trước khi enable. Trong vận hành, phải phân biệt plugin runtime, provider dependency và consumer configuration để triage đúng nơi; support handoff cần người nhận, evidence và next action cụ thể.

Nâng cấp phải có compatibility tests, permission review, canary và rollback/forward-fix plan. Deprecation cần consumer inventory và migration window; offboarding phải drain operations, revoke grants/webhooks, gỡ runtime, xử lý resources/license và lưu audit. Khi plugin gặp lỗi, state và support ownership phải cho biết capability nào bị ảnh hưởng và ai chịu trách nhiệm tiếp theo.

Mục tiêu là **mỗi plugin được vận hành như một capability có vòng đời, có người chịu trách nhiệm, có cam kết hỗ trợ và có con đường rời hệ thống an toàn**.


