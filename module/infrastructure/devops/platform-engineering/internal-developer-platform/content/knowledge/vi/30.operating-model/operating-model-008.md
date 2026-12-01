# Duy trì tài liệu, ví dụ và thông tin liên hệ có chủ sở hữu

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. IDP kết hợp service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Thiết lập ownership và lifecycle cho tài liệu, ví dụ kỹ thuật và thông tin liên hệ; bảo đảm nội dung đúng, có thể kiểm chứng, khớp phiên bản dịch vụ và dẫn developer tới đúng nhóm hỗ trợ trong suốt vòng đời platform capability.  
> **Quy ước:** Tên nhóm, thời hạn review, URL, contact alias và số liệu trong bài là ví dụ minh họa. Tổ chức cần thay bằng nguồn dữ liệu và quy định thực tế; không đưa thông tin cá nhân hoặc bí mật vào tài liệu công khai nội bộ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao documentation, examples và contact information là tài sản vận hành của Internal Developer Platform.
2. Phân biệt content owner, technical reviewer, maintainer, publisher và service/support owner.
3. Lập inventory cho docs, tutorials, runbooks, templates, code samples, API references và contact records.
4. Chỉ định accountable owner theo product, capability, integration và service boundary.
5. Xác định authoritative source cho owner, support route, version, SLO và lifecycle metadata.
6. Thiết kế information architecture để developer tìm được hướng dẫn theo task và service.
7. Quản lý versioning, compatibility và deprecation của tài liệu theo release.
8. Duy trì examples như executable assets có test, pinned dependencies và expected output.
9. Đưa docs validation, link checks, snippet tests và metadata checks vào CI.
10. Xây dựng contact directory dùng group alias/on-call route và escalation thay cho phụ thuộc cá nhân.
11. Thiết lập review cadence, freshness signals và trigger cập nhật.
12. Quản lý nội dung khi service đổi owner, đổi API, đổi policy hoặc retired.
13. Bảo đảm nội dung dễ tiếp cận, có cấu trúc, dễ tìm và được bản địa hóa phù hợp.
14. Xử lý nội dung stale, conflicting, orphaned hoặc có thông tin nhạy cảm.
15. Đo documentation quality, example reliability, contact accuracy và developer self-service success.
16. Áp dụng operating model vào case study về một database capability có docs và contacts lỗi thời.
17. Xây checklist để duy trì knowledge assets trong suốt vòng đời IDP.

## 1. Vì sao tài liệu, ví dụ và contact cần owner?

Một developer có thể tạo service bằng template, provision database qua self-service API và deploy qua pipeline. Khi gặp lỗi, họ mở hướng dẫn troubleshooting, chạy một code sample và tìm contact trong service catalog. Nếu tài liệu mô tả API version cũ, sample không còn build được hoặc contact route trỏ tới người đã chuyển nhóm, developer mất thời gian và có thể tạo thêm incident.

Những nội dung này ảnh hưởng trực tiếp đến:
- Khả năng tự phục vụ.
- Tốc độ onboarding.
- Tính đúng đắn của cấu hình.
- Security và compliance.
- Số lượng support tickets.
- Thời gian phát hiện và khôi phục incident.
- Niềm tin của developer vào platform.

### 1.1. Tài liệu là một phần của service contract

Một platform capability không chỉ gồm API và backend. Consumer còn cần biết:
- Capability làm gì và không làm gì.
- Supported versions/configurations.
- Inputs, outputs và limits.
- Cách sử dụng an toàn.
- Failure modes và remediation.
- SLO/support hours.
- Owner và escalation route.
- Migration/deprecation policy.

Nếu contract trong tài liệu khác với behavior thực tế, consumer sẽ thiết kế dựa trên thông tin sai.

### 1.2. Ví dụ kỹ thuật cũng là sản phẩm

Code sample có thể được copy vào production. Một ví dụ sai về retry, secret handling hoặc IAM permission có thể tạo lỗi hoặc security exposure. Vì vậy examples cần:
- Có owner.
- Có version/dependency.
- Có test.
- Có expected result.
- Có supported scope.
- Có review date.
- Có migration path.

### 1.3. Contact information là operational metadata

Contact record phải trả lời:
- Ai sở hữu service/capability?
- Ai nhận support request?
- Ai trực production?
- Ai có authority quyết định?
- Ai xử lý security incident?
- Khi primary owner không phản hồi, escalation tới đâu?

Thông tin liên hệ cần sống cùng service catalog và ownership registry, không chỉ trong một trang wiki riêng.

### 1.4. Không có owner thì nội dung sẽ stale

Một trang tài liệu không tự biết khi API đổi. Một sample không tự biết thư viện đã end-of-life. Một contact page không tự biết team đã đổi on-call alias. Phải có người chịu trách nhiệm, trigger cập nhật và cách xác minh.

## 2. Phân biệt các loại knowledge assets

| Asset type | Ví dụ | Consumer sử dụng để |
| --- | --- | --- |
| Product documentation | IDP overview, onboarding, roadmap | Hiểu sản phẩm và bắt đầu |
| Capability documentation | Database provisioning guide | Sử dụng capability |
| API reference | OpenAPI, schema, error codes | Tích hợp tự động |
| Tutorial/how-to | Tạo service, deploy workload | Hoàn thành một task |
| Runbook | Portal outage, restore database | Vận hành và xử lý sự cố |
| Troubleshooting | DNS failure, permission denied | Chẩn đoán lỗi |
| Example/sample | Terraform, YAML, application skeleton | Học và tái sử dụng |
| Template documentation | Inputs, generated files, upgrade | Tạo project đúng chuẩn |
| Policy guidance | Guardrails, exception, remediation | Hiểu và tuân thủ policy |
| Contact/support directory | Owner, on-call, escalation | Tìm đúng người hỗ trợ |
| Architecture decision record | ADR/RFC decisions | Hiểu rationale và constraints |
| Release/deprecation notes | Changelog, migration guide | Nâng cấp an toàn |

### 2.1. Docs khác runbooks

- Documentation hướng dẫn consumer hiểu và sử dụng service.
- Runbook hướng dẫn người vận hành thực hiện hành động cụ thể khi có sự cố hoặc routine operations.

Một trang có thể liên kết cả hai, nhưng không nên trộn hướng dẫn sử dụng với thao tác production có quyền cao mà không phân biệt audience và authorization.

### 2.2. Examples khác templates

- Example minh họa một pattern hoặc task nhỏ.
- Template tạo cấu trúc project/workload có thể dùng làm điểm bắt đầu.
- Template cần lifecycle, compatibility và migration policy rõ hơn một snippet đơn giản.

### 2.3. Contact record khác ownership record

Ownership record xác định accountable owner/decision authority. Contact record cung cấp kênh để tiếp cận owner/support group. Contact phải tham chiếu tới team/group alias ổn định; không thay thế ownership metadata.

## 3. Xây dựng documentation ownership model

### 3.1. Các vai trò

| Role | Trách nhiệm |
| --- | --- |
| Content owner | Chịu trách nhiệm nội dung đúng và phù hợp consumer |
| Technical reviewer | Xác minh kỹ thuật, API, config và examples |
| Maintainer | Duy trì file/repository, xử lý issue và update |
| Publisher | Quản lý publish, navigation và release |
| Product owner | Ưu tiên documentation theo product outcome |
| Capability owner | Đảm bảo docs của capability khớp contract |
| Integration owner | Duy trì integration guide và provider compatibility |
| Service/support owner | Duy trì runbook, contact và escalation |
| Security/data reviewer | Kiểm tra nội dung nhạy cảm, policy và data handling |
| Localization reviewer | Kiểm tra ngôn ngữ và thuật ngữ bản địa hóa |

Một người có thể giữ nhiều role, nhưng accountability phải rõ.

### 3.2. Content owner chịu trách nhiệm gì?

- Nội dung có đúng với behavior hiện tại?
- Audience và prerequisites có rõ?
- Examples có chạy được?
- Links và references còn hợp lệ?
- Version/support scope có ghi?
- Contact route có đúng?
- Có cần migration/deprecation notice?
- Nội dung có chứa secret hoặc data không phù hợp?
- Review date và owner metadata có được cập nhật?

### 3.3. Ownership theo service boundary

| Nội dung | Primary owner | Reviewer thường gặp |
| --- | --- | --- |
| IDP onboarding | Platform product/docs owner | Developer representatives |
| Service catalog guide | Catalog capability owner | Application consumers |
| Database provisioning docs | Database capability owner | Data infrastructure/security |
| Cloud provider adapter guide | Integration owner | Provider/infrastructure owner |
| Kubernetes deployment docs | Runtime/deployment capability owner | Application/SRE |
| IAM/secrets guide | Identity capability owner | Security |
| Application runbook | Application service owner | SRE/operations |
| Shared network runbook | Network service owner | Security/platform |
| API reference | API/system owner | Integration consumers |
| Template sample | Template maintainer | Consumer team and security |

### 3.4. Một tài liệu có thể có nhiều reviewers nhưng một accountable owner

Không ghi “Platform/Infra/Security” làm owner chung nếu không có ai chịu trách nhiệm cập nhật. Chỉ định một content owner và ghi reviewer groups riêng.

## 4. Content inventory và ownership registry

### 4.1. Inventory fields

Mỗi knowledge asset nên có:
- Unique content ID.
- Title/type.
- Product/capability/service ID.
- Audience/persona.
- Content owner/team.
- Technical reviewer.
- Maintainer/repository.
- Related service/API/template version.
- Lifecycle state.
- Published location.
- Support/contact reference.
- Last reviewed date.
- Next review date hoặc review trigger.
- Sensitivity/classification.
- Dependencies/related docs.

### 4.2. Content lifecycle states

| State | Ý nghĩa |
| --- | --- |
| DRAFT | Đang soạn, chưa dùng làm hướng dẫn chính thức |
| REVIEW | Chờ technical/content review |
| PUBLISHED | Đã công bố và được hỗ trợ |
| NEEDS_UPDATE | Có trigger cho thấy nội dung có thể stale |
| DEPRECATED | Không còn khuyến nghị, có replacement/migration |
| ARCHIVED | Giữ để tham khảo lịch sử, không dùng cho task hiện tại |
| RETIRED | Đã gỡ khỏi navigation/active support |

### 4.3. Registry mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: KnowledgeAsset
metadata:
  contentId: postgres-provisioning-guide
spec:
  title: "Provision a production PostgreSQL database"
  type: capability-guide
  serviceId: postgres-self-service
  owner:
    team: data-platform-capability
    group: data-platform-docs
  reviewers:
    - data-infrastructure
    - security-engineering
  audience:
    - application-developers
    - service-owners
  supportedVersions:
    - "v2"
  lifecycle:
    state: published
    lastReviewed: "2026-12-01"
    reviewTrigger:
      - api-contract-change
      - policy-change
      - provider-version-change
  contactRef: data-platform-support
~~~

Đây là schema minh họa. Registry thật cần validate team/group references, lifecycle values, dates và service IDs. Không lưu personal phone number hoặc secret trong metadata.

### 4.4. Registry phải liên kết với catalog

Khi developer mở service/capability detail, nên truy cập được:
- Getting started.
- API reference.
- Examples.
- Troubleshooting.
- Runbooks phù hợp role.
- Support route.
- Owner.
- Supported versions.
- Status/maintenance.
- Deprecation/migration notice.

Không bắt developer tìm trong nhiều wiki không liên kết.

## 5. Chọn authoritative source và tránh nội dung mâu thuẫn

### 5.1. Một thông tin nên có nguồn authoritative

Ví dụ:
- Service owner lấy từ ownership registry.
- On-call alias lấy từ team directory/on-call system.
- API schema lấy từ source repository/spec.
- Supported template version lấy từ template catalog.
- SLO/status lấy từ service status source.
- Policy behavior lấy từ versioned policy repository.
- Provider support level lấy từ service contract.

Docs có thể hiển thị bản tóm tắt, nhưng nên link hoặc sync từ authoritative source thay vì copy thủ công.

### 5.2. Source of truth matrix

| Information | Authoritative source | Documentation behavior |
| --- | --- | --- |
| Service owner | Ownership registry/catalog | Render/link |
| On-call route | On-call/team directory | Reference stable group alias |
| API schema | API repository/OpenAPI | Generate reference where possible |
| Template version | Template catalog/release tags | Show supported versions |
| Policy rules | Policy-as-code repository | Explain intent and remediation |
| SLO/status | Monitoring/status system | Link live status |
| Provider lifecycle | Provider contract/release notice | Summarize with source |
| Data retention | Data governance record | Link approved policy |
| Support hours | Support profile/service catalog | Render from maintained record |

### 5.3. Không tạo hai nguồn có thể lệch nhau

Nếu docs ghi một contact, portal ghi contact khác và on-call tool có alias thứ ba, developer không biết tin nguồn nào. Ưu tiên:
- Lưu metadata một lần.
- Publish/render ở nhiều nơi.
- Có validation cho stale references.
- Ghi rõ nguồn và last updated.
- Có owner cho integration đồng bộ.

### 5.4. Nội dung tóm tắt vẫn cần review

Tự động render metadata không đảm bảo nội dung xung quanh đúng. Owner cần kiểm tra hướng dẫn, rationale, examples và caveats.

## 6. Information architecture và khả năng tìm kiếm

### 6.1. Tổ chức theo developer task

Developer thường tìm:
- Tôi bắt đầu service thế nào?
- Tôi provision database ra sao?
- Vì sao deployment fail?
- Tôi cần quyền nào?
- Tôi tìm owner ở đâu?
- Làm sao upgrade template?
- Ai nhận incident?
- Tôi decommission resource thế nào?

Information architecture nên ưu tiên task, capability và lifecycle thay vì chỉ theo team hoặc repository.

### 6.2. Navigation gợi ý

- Start here / onboarding.
- Build a service.
- Provision resources.
- Configure identity and secrets.
- Build and deploy.
- Operate and observe.
- Security and policy.
- Troubleshooting.
- Service catalog.
- Support and contacts.
- Release notes/migrations.
- Architecture decisions.

### 6.3. Metadata hỗ trợ search

- Service/capability ID.
- Runtime/language.
- Environment.
- Task/action.
- Error code.
- Version.
- Audience.
- Owner.
- Lifecycle state.
- Tags/synonyms.

### 6.4. Search quality

Đo:
- Search success rate.
- Query refinement.
- No-result searches.
- Click-through to useful page.
- Time to find answer.
- Search-to-ticket conversion.
- Outdated result clicks.

Không chỉ đo page views. Một trang được xem nhiều có thể do developer liên tục gặp lỗi hoặc không tìm thấy câu trả lời.

## 7. Viết tài liệu có thể sử dụng được

### 7.1. Mỗi trang cần xác định audience và task

Một trang tốt nói rõ:
- Dành cho ai?
- Giải quyết task nào?
- Prerequisites?
- Required permissions?
- Supported environment/version?
- Expected result?
- Failure/rollback?
- Support route?

### 7.2. Cấu trúc tutorial

1. Purpose/outcome.
2. Prerequisites.
3. Required permissions.
4. Steps.
5. Example input.
6. Expected output.
7. Validation.
8. Troubleshooting.
9. Cleanup/rollback.
10. Related docs/support.

### 7.3. Cấu trúc reference

- Scope.
- API/resource model.
- Inputs/outputs.
- Defaults.
- Limits/quotas.
- Error codes.
- Authentication/authorization.
- Compatibility.
- Versioning.
- Examples.
- Lifecycle/deprecation.
- Owner/support.

### 7.4. Cấu trúc runbook

- Service and owner.
- Trigger/symptom.
- Impact/severity.
- Preconditions/access.
- Safe diagnostics.
- Decision steps.
- Mitigation/recovery.
- Verification.
- Escalation.
- Communication.
- Post-incident actions.
- Last reviewed.

### 7.5. Viết theo hướng hành động

- Dùng câu lệnh cụ thể.
- Nêu expected output.
- Tách required steps khỏi optional guidance.
- Ghi warning cạnh bước có risk.
- Dùng stable identifiers.
- Tránh thuật ngữ chưa giải thích.
- Không viết “liên hệ team platform” nếu có thể chỉ rõ support route.

## 8. Examples as code: quản lý ví dụ có thể chạy

### 8.1. Vì sao examples cần test?

Một code snippet có thể:
- Dùng API đã đổi.
- Chứa dependency không tương thích.
- Thiếu permission.
- Có secret hardcoded.
- Tạo resource không cleanup.
- Dùng retry không an toàn.
- Không còn chạy trên runtime version được hỗ trợ.

Examples không test thường trở thành nguồn lỗi production khi developer copy nguyên mẫu.

### 8.2. Example metadata

Mỗi example nên có:
- Example ID.
- Owner/maintainer.
- Language/runtime version.
- Dependency versions.
- Platform/API/template version.
- Prerequisites/permissions.
- Test command.
- Expected output.
- Cleanup command.
- Last validated date.
- Support scope.

### 8.3. Example repository structure

~~~text
examples/
  postgres-self-service/
    README.md
    request.yaml
    app/
      connection-example.ts
    tests/
      contract.test.ts
    expected/
      operation-success.json
    metadata.yaml
~~~

Đây là cấu trúc gợi ý. Chọn layout phù hợp repository thực tế và cách consumer tìm kiếm.

### 8.4. Example metadata mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: Example
metadata:
  id: postgres-node-client
spec:
  ownerTeam: data-platform-capability
  runtime:
    language: node
    version: "22"
  dependencies:
    - name: pg
      version: "pinned-supported-version"
  platform:
    capability: postgres-self-service
    contractVersion: "v2"
  validation:
    command: "npm test"
    expected: "connection smoke test passes"
  cleanup:
    command: "npm run cleanup"
  reviewDate: "2027-03-01"
~~~

### 8.5. Pin dependencies và môi trường

- Pin version hoặc dùng lockfile.
- Tránh floating tags trong examples production-oriented.
- Dùng test container/sandbox.
- Ghi supported runtime matrix.
- Kiểm tra OS/tool prerequisites.
- Ghi API endpoint giả lập hoặc environment variable.
- Không commit real credentials.

### 8.6. Cleanup và idempotency

Example tạo cloud resource cần:
- Resource naming rõ.
- TTL/expiry nếu có.
- Cleanup step.
- Safe retry.
- Cost warning.
- Least-privilege identity.
- Không tác động resource ngoài scope.

## 9. CI validation cho docs và examples

### 9.1. Checks cơ bản

- Markdown lint/format.
- Broken links.
- Spell/terminology checks.
- YAML/JSON syntax.
- Code block language tags.
- Metadata schema validation.
- Owner/team reference validation.
- Secret scanning.
- API schema consistency.
- Example build/test.
- Version compatibility checks.

### 9.2. Checks theo risk

- Docs typo: lightweight lint.
- API reference: compare/generate from source schema.
- IAM/secret guide: security reviewer.
- Production runbook: service owner and operations review.
- Terraform/cloud example: validate plan in isolated sandbox.
- Destructive cleanup: test with disposable resources and explicit safeguards.

### 9.3. Pipeline mẫu

~~~yaml
name: validate-knowledge-assets
on:
  pull_request:
    paths:
      - "docs/**"
      - "examples/**"
      - "catalog/**"
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check markdown
        run: markdownlint-cli2 "docs/**/*.md"
      - name: Check links
        run: linkchecker docs/
      - name: Validate metadata
        run: ./scripts/validate-content-metadata.sh
      - name: Scan for secrets
        run: ./scripts/secret-scan.sh
      - name: Test examples
        run: ./scripts/test-examples.sh
~~~

Đây là pipeline minh họa; pin action/tool versions và áp dụng runner, network, credential policy của tổ chức. Không cấp production credentials cho docs CI.

### 9.4. Flaky examples

Nếu example phụ thuộc provider/network:
- Dùng mock/contract tests cho PR.
- Chạy integration test theo schedule hoặc release pipeline.
- Ghi external dependency.
- Có retry giới hạn.
- Tách infra flake khỏi code failure.
- Không tự động đánh dấu example healthy chỉ vì test bị skip.

## 10. Duy trì contact information có chủ sở hữu

### 10.1. Contact types

- Product owner/contact.
- Capability support group.
- Integration owner.
- Infrastructure service desk.
- Application on-call.
- Security incident route.
- Data/privacy authority.
- Provider escalation owner.
- Architecture/policy review forum.
- Documentation feedback route.

### 10.2. Ưu tiên group alias và managed route

Dùng:
- Team mailbox/group alias.
- Ticket queue.
- On-call schedule alias.
- Pager/service route.
- Status page.
- Restricted security reporting channel.

Tránh chỉ ghi tên cá nhân, số điện thoại cá nhân hoặc chat handle không có backup. Contact phải tiếp tục hoạt động khi một engineer nghỉ phép, đổi team hoặc rời tổ chức.

### 10.3. Contact record fields

- Contact ID.
- Service/capability.
- Contact purpose.
- Owning team.
- Stable group alias/route.
- Support hours/timezone.
- Emergency coverage.
- Escalation route.
- Access restrictions.
- Primary/backup role reference.
- Last verified date.
- Next review/trigger.

### 10.4. Contact directory mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: SupportContact
metadata:
  contactId: data-platform-support
spec:
  serviceId: postgres-self-service
  purpose: standard-support
  owningTeam: data-platform
  route:
    type: ticket-queue
    reference: "data-platform-support"
  hours:
    timezone: "Asia/Ho_Chi_Minh"
    schedule: "business-hours"
  emergency:
    route: "data-platform-oncall"
    coverage: "24x7-for-production-sev1"
  escalation:
    route: "platform-incident-command"
  lastVerified: "2026-12-01"
  reviewTrigger:
    - team-change
    - support-tier-change
    - oncall-rotation-change
~~~

Không dùng alias giả định trong môi trường production. Thay bằng group/route đã được xác minh trong hệ thống nội bộ.

### 10.5. Contact phải khớp support contract

Nếu catalog ghi 24x7 nhưng alias chỉ nhận ticket business hours, thông tin sai. Contact record phải đồng bộ với:
- Support profile.
- On-call rotation.
- Service tier.
- Escalation policy.
- Incident process.
- Provider support contract.

## 11. Review cadence và freshness policy

### 11.1. Không phải mọi nội dung cần cùng một cadence

| Asset | Review cadence tham chiếu | Trigger cập nhật ngay |
| --- | --- | --- |
| Getting started | 6 tháng | Onboarding/template flow đổi |
| API reference | Mỗi release/contract change | API/schema đổi |
| Template guide | Mỗi template release | Default/input/version đổi |
| Examples | Mỗi release hoặc scheduled CI | Dependency/runtime/API đổi |
| Production runbook | 3–6 tháng | Incident/architecture change |
| Security guidance | Theo security policy, tối thiểu định kỳ | Threat/control đổi |
| Support contacts | 1–3 tháng | Team/on-call/support tier đổi |
| Architecture decisions | Khi assumptions đổi | New decision supersedes |
| Deprecation guide | Theo milestone | Migration deadline/provider notice |

Các chu kỳ là gợi ý; criticality và change frequency quyết định cadence thực tế.

### 11.2. Review triggers quan trọng hơn lịch cố định

Cập nhật khi:
- API/schema thay đổi.
- Template version mới.
- Provider deprecation.
- IAM/network/policy thay đổi.
- SLO/support hours thay đổi.
- Incident phát hiện runbook sai.
- Owner/team đổi.
- Contact route đổi.
- Runtime/library end-of-life.
- Data retention/security requirement đổi.

### 11.3. Freshness score

Có thể đánh giá theo:
- Review còn hạn.
- Owner tồn tại.
- Links hoạt động.
- Version còn supported.
- Examples test pass.
- Contact route verified.
- No unresolved critical comments.
- Related service state active.

Không nên dùng một điểm tổng che giấu critical failure. Ví dụ contact P1 route không hoạt động cần alert ngay, dù các trường khác đều đạt.

### 11.4. Stale content states

- Current: đã review, version supported.
- Review due: sắp tới hạn.
- Needs update: có change trigger.
- Suspected stale: chưa xác minh.
- Deprecated: có replacement.
- Archived: chỉ tham khảo lịch sử.

Hiển thị trạng thái rõ cho consumer; đừng để tài liệu stale trông giống hướng dẫn hiện hành.

## 12. Content lifecycle từ tạo đến retire

~~~mermaid
flowchart LR
    A["Identify content need"] --> B["Assign owner and audience"]
    B --> C["Draft with authoritative references"]
    C --> D["Technical/content review"]
    D --> E["Validate links, examples and metadata"]
    E --> F["Publish and link from catalog"]
    F --> G["Monitor freshness and feedback"]
    G --> H{"Change trigger or review due?"}
    H -->|No| G
    H -->|Yes| I["Update, deprecate or archive"]
    I --> D
~~~

### 12.1. Create

- Xác định consumer task.
- Chọn content type.
- Chỉ định owner/reviewer.
- Xác định source of truth.
- Chọn version/scope.
- Xác định sensitivity.

### 12.2. Review và publish

- Technical review.
- User review nếu thay journey.
- Security/privacy review khi cần.
- Link/example/metadata checks.
- Accessibility/language review.
- Publish và link trong catalog.

### 12.3. Maintain

- Theo dõi feedback.
- Xử lý review due.
- Cập nhật theo release.
- Chạy examples CI.
- Verify contact route.
- Link tới change/incident.

### 12.4. Deprecate/archive/retire

- Xác định consumers.
- Chỉ rõ replacement.
- Đưa warning và deadline.
- Cập nhật catalog/search.
- Giữ historical reference nếu cần audit.
- Gỡ khỏi active navigation.
- Không để archived docs xuất hiện trước current guide.

## 13. Đồng bộ docs với release và change management

### 13.1. Documentation là release deliverable

Release checklist nên gồm:
- API reference.
- Template usage.
- Changelog.
- Migration guide.
- Known issues.
- Support profile.
- Runbook.
- Contact route.
- Example compatibility.
- Deprecation notice.

Không release breaking behavior rồi mới bắt đầu viết docs.

### 13.2. Docs versioning

Có thể tổ chức:
- Versioned docs theo API/capability release.
- Latest docs cho version hiện hành.
- Archived docs cho versions cũ.
- Migration guides giữa các major versions.

Hiển thị version mà consumer đang dùng để tránh copy hướng dẫn latest vào workload cũ.

### 13.3. Compatibility matrix

| Platform capability | API version | Template version | Example status |
| --- | --- | --- | --- |
| Database self-service | v2 | db-template v3 | Supported |
| Database self-service | v1 | db-template v2 | Deprecated |
| Deployment workflow | v3 | service-template v4 | Supported |
| Deployment workflow | v2 | service-template v2 | Retired |

Đây là bảng minh họa. Lấy version/status từ release registry thực tế.

### 13.4. Release notes

Nêu:
- What changed.
- Who is affected.
- Required action.
- New defaults/limits.
- Compatibility.
- Migration steps.
- Support contact.
- Effective/deprecation dates.

## 14. Ownership handoff khi team hoặc service thay đổi

### 14.1. Trigger handoff

- Team restructure.
- Service transfer.
- Capability split/merge.
- Maintainer rời nhóm.
- Vendor/provider change.
- Product retirement.
- On-call ownership change.

### 14.2. Handoff package

- Content inventory.
- Owner/maintainer/reviewer list.
- Repository and publish path.
- Source-of-truth references.
- Supported versions.
- Open docs issues.
- Examples/tests status.
- Contact/support routes.
- Runbooks/alerts.
- Deprecation dates.
- Sensitive content review.
- Review cadence.
- Outstanding incidents/actions.

### 14.3. Receiving owner acceptance

Receiving owner cần:
- Xác nhận scope.
- Có access cần thiết.
- Hiểu release/version process.
- Nhận support obligations.
- Xác nhận contact routes.
- Có capacity và backup.
- Đặt review date tiếp theo.

Đổi trường owner trong catalog chưa phải handoff hoàn tất.

### 14.4. Nếu chưa có receiving owner

- Đánh dấu content/capability orphaned.
- Chỉ định interim owner.
- Không quảng bá content như current nếu không thể xác minh.
- Đánh giá risk nếu runbook/contact sai.
- Lập deprecation hoặc transfer plan.
- Escalate tới product/engineering leadership.

## 15. Chất lượng nội dung: accuracy, clarity và accessibility

### 15.1. Accuracy

- Technical reviewer xác minh commands/config.
- Version scope rõ.
- Expected output được kiểm tra.
- Limits/defaults đúng.
- Security guidance khớp policy.
- Contact route test được.

### 15.2. Clarity

- Một trang có mục đích cụ thể.
- Headings mô tả task.
- Steps có thứ tự.
- Code block có language.
- Required/optional được phân biệt.
- Error messages được giải thích.
- Link tới next step.
- Không lặp lại source of truth không cần thiết.

### 15.3. Accessibility

- Heading hierarchy đúng.
- Link text có ý nghĩa.
- Không dùng màu làm tín hiệu duy nhất.
- Diagram có text explanation.
- Tables có headers.
- Images có alt text.
- Code examples có copyable text.
- Nội dung hoạt động trên mobile/screen readers nếu portal hỗ trợ.

### 15.4. Localization

Với docs tiếng Việt:
- Giữ nguyên tên API/field/command.
- Dùng thuật ngữ nhất quán.
- Có glossary cho từ chuyên ngành.
- Không dịch tên resource/enum.
- Đồng bộ version giữa bản Việt và bản gốc.
- Chỉ ra phần chưa được bản địa hóa.
- Có owner cho bản dịch và review kỹ thuật.

### 15.5. Avoid stale translation

Khi bản nguồn thay đổi:
- Đánh dấu bản dịch cần review.
- Link tới source version.
- So sánh changes.
- Cập nhật phần ảnh hưởng.
- Không để bản dịch cũ tiếp tục được đánh dấu current.

## 16. Security, privacy và thông tin nhạy cảm trong knowledge assets

### 16.1. Không đưa secrets vào docs/examples

Không commit:
- API tokens.
- Passwords.
- Private keys.
- Real certificates.
- Production connection strings.
- Customer data.
- Personal contact details không được phép công bố.

Dùng placeholders và secret manager references.

### 16.2. Runbook access control

Một số runbooks có:
- Privileged commands.
- Internal topology.
- Incident response details.
- Security containment.
- Recovery procedures.

Phân loại sensitivity và giới hạn access theo role. Developer guide thông thường không nên chứa privileged operational steps.

### 16.3. Contact privacy

Ưu tiên group aliases và managed escalation routes. Nếu cần named role holder, lấy từ authoritative directory có access control và tránh lưu bản sao cá nhân trong nhiều nơi.

### 16.4. Security review trigger

- Thêm command có destructive effect.
- Thêm permission/role.
- Thay secret/certificate process.
- Mở network access.
- Mô tả data export.
- Thêm provider integration.
- Công bố incident/security runbook.
- Thay contact route cho security escalation.

## 17. Feedback và content maintenance workflow

### 17.1. Feedback sources

- “Was this helpful?” feedback.
- Documentation issue/PR.
- Search no-result queries.
- Support tickets.
- Incident postmortems.
- Example CI failures.
- Developer interviews.
- Office hours.
- Portal analytics.
- Release upgrade feedback.

### 17.2. Feedback workflow

~~~mermaid
flowchart TD
    A["Developer feedback / failed example / stale contact"] --> B["Create content issue with page and version"]
    B --> C["Resolve content owner from registry"]
    C --> D["Classify accuracy, clarity, freshness or contact defect"]
    D --> E["Prioritize by impact and risk"]
    E --> F["Update docs/example/metadata"]
    F --> G["Run validation and reviewer approval"]
    G --> H["Publish and notify affected consumers"]
    H --> I["Measure resolution and feedback"]
~~~

### 17.3. Feedback cần gắn context

Thu thập:
- Page/content ID.
- Version.
- User task.
- What was unclear/incorrect.
- Error code/operation ID nếu liên quan.
- Environment.
- Desired correction.
- Sensitive data removed.

### 17.4. Không đổ lỗi cho người đọc

Nếu developer làm theo docs mà thất bại, trước hết kiểm tra nội dung và contract. Đừng mặc định user không đọc kỹ. Docs là một phần interface của platform.

## 18. Contact verification và escalation testing

### 18.1. Verify contact route

Định kỳ kiểm tra:
- Alias tồn tại và có member.
- Ticket queue nhận được request.
- On-call schedule có primary/secondary.
- Escalation route hoạt động.
- Timezone/schedule đúng.
- Service catalog trỏ đúng route.
- Fallback khi primary system down.

### 18.2. Test có kiểm soát

- Gửi test ticket có tag rõ.
- Test paging trong scheduled exercise.
- Xác nhận acknowledgement.
- Kiểm tra escalation khi primary không nhận.
- Verify restricted security channel.
- Không tạo page giả trong production ngoài quy trình được duyệt.

### 18.3. Contact accuracy incident

Nếu contact route sai:
- Sửa authoritative source.
- Cập nhật các rendered locations.
- Thông báo affected service owners.
- Xác định incident/ticket bị miss.
- Thêm automated validation.
- Review root cause và ownership process.

~~~mermaid
sequenceDiagram
    participant Registry as Ownership/contact registry
    participant Catalog as Service catalog
    participant Queue as Support queue
    participant Pager as On-call route
    participant Owner as Service owner
    Registry->>Catalog: Publish current support profile
    Registry->>Queue: Verify standard contact route
    Registry->>Pager: Verify emergency route and rotation
    Queue-->>Registry: Confirm test ticket received
    Pager-->>Registry: Confirm scheduled test acknowledgement
    Registry->>Owner: Request review of hours and escalation
    Owner-->>Registry: Accept or correct contact metadata
    Registry->>Catalog: Republish verified contact data
~~~

## 19. Automation và governance cho knowledge assets

### 19.1. Automation opportunities

- Generate API reference từ schema.
- Render owner/contact từ catalog.
- Validate metadata.
- Check broken links.
- Test code snippets.
- Detect unsupported dependency versions.
- Alert review due.
- Detect stale team/contact references.
- Link content changes với release.
- Find orphaned pages.

### 19.2. Automation không thay thế owner

CI có thể xác nhận link tồn tại nhưng không biết hướng dẫn có đúng intent. Metadata validator có thể thấy group alias hợp lệ nhưng không biết group có nhận incident. Owner vẫn phải review meaning và operational readiness.

### 19.3. Governance rules

- Không publish critical runbook nếu không có owner.
- Không publish production example nếu không có test/cleanup.
- Không publish support contact nếu chưa verify route.
- Không retire guide khi chưa xác định consumers/replacement.
- Không sửa policy guidance mà thiếu policy owner review.
- Không để stale critical docs trông như current.
- Mọi exception phải có expiry và authority.

## 20. Metrics cho documentation, examples và contact ownership

### 20.1. Documentation metrics

- Pages with named owner.
- Pages reviewed within policy.
- Stale/duplicate/orphaned pages.
- Search success/no-result rate.
- Task completion from docs.
- Helpful rating/effort score.
- Docs-related support tickets.
- Time to find owner/instructions.

### 20.2. Example metrics

- Examples passing CI.
- Supported version coverage.
- Last successful validation.
- Copy/run success feedback.
- Example-related defects.
- Secret-scan findings.
- Cleanup success.
- Dependency update lag.

### 20.3. Contact metrics

- Contact records with verified route.
- Failed/misdirected support requests.
- Time to reach primary owner.
- On-call escalation success.
- Stale alias count.
- Contact review freshness.
- Security route test success.

### 20.4. Ownership/lifecycle metrics

- Content with accountable owner.
- Handoff completion.
- Review overdue.
- Deprecation migration completion.
- Owner changes propagated.
- Critical assets without backup maintainer.
- Assets with authoritative source link.

### 20.5. Avoid vanity metrics

Page views, word count và số trang mới không chứng minh docs hữu ích. Kết hợp task success, support reduction, example reliability và contact accuracy.

## 21. Anti-patterns khi duy trì knowledge assets

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Wiki page không có owner | Nội dung stale | Named content owner |
| Contact là tên cá nhân | Đường hỗ trợ đứt khi đổi team | Group alias/on-call route |
| Copy owner/contact vào nhiều nơi | Metadata mâu thuẫn | Authoritative registry/render |
| Docs không gắn version | Consumer dùng sai hướng dẫn | Versioned docs |
| Example không test | Code lỗi khi copy | Executable examples/CI |
| Floating dependency versions | Behavior thay đổi bất ngờ | Pin/lock and compatibility |
| Example thiếu cleanup | Resource leak/cost | Cleanup/TTL |
| Runbook public cho mọi người | Privileged action misuse | Role-based access |
| Docs viết sau release | Consumer không được hướng dẫn | Docs là release deliverable |
| Review chỉ theo lịch | Bỏ lỡ change trigger | Event-driven freshness |
| Bản dịch không theo source | Hướng dẫn sai version | Translation lifecycle |
| Link check pass được coi là content correct | Sai technical guidance | Technical review |
| Contact alias không test | Ticket/page bị mất | Scheduled route verification |
| Archive vẫn đứng đầu search | Developer dùng docs cũ | Lifecycle-aware search |
| Không có receiving owner | Knowledge orphaned | Accepted handoff |
| Support route khác catalog | Misrouting | Sync from support profile |
| Snippet có secret | Credential exposure | Secret scanning/placeholders |
| Không ghi expected output | Khó biết task thành công | Verification steps |
| Metrics chỉ đo page views | Không thấy task success | Outcome metrics |
| Không cập nhật sau incident | Lỗi lặp lại | Post-incident docs action |

## 22. Case study: database guide và contact route đã lỗi thời

**Bối cảnh giả định:** Công ty Minh Hải có 26 application teams dùng IDP. Database self-service capability vừa nâng API từ v1 lên v2. Một số thay đổi:
- Field databaseClass đổi thành capacityTier.
- Secret binding chuyển sang workload identity.
- Team database chuyển từ data-platform-old sang data-platform.
- On-call alias cũ vẫn xuất hiện trong wiki.
- Code sample dùng driver version không còn hỗ trợ.
- Troubleshooting guide hướng dẫn cấp quyền thủ công.

Developer mới làm theo docs cũ, tạo request bị reject và gửi ticket tới alias không còn người trực.

### 22.1. Phân tích ownership gap

- Capability owner không được gắn với docs inventory.
- API release checklist thiếu documentation gate.
- Example không chạy CI.
- Contact data được copy thủ công.
- Runbook không được review sau identity change.
- Search vẫn ưu tiên trang cũ.

### 22.2. Khắc phục

1. Capability owner nhận ownership toàn bộ database guide.
2. API owner cập nhật reference từ v2 schema.
3. Template/example maintainer pin driver version được hỗ trợ.
4. Security reviewer cập nhật workload identity guidance.
5. Support owner cập nhật contact route từ authoritative directory.
6. Catalog render support profile mới.
7. Archive guide v1 và thêm migration notice.
8. CI test sample provisioning/binding.
9. Link checker và owner metadata validator chạy theo PR.
10. Verify ticket queue và on-call route.
11. Thông báo tới các teams dùng API v1.
12. Đo failed request/ticket trend sau release.

### 22.3. Kết quả kỳ vọng

- Developer dùng đúng API version.
- Sample được test trước publish.
- Ticket tới đúng group.
- Manual grant guidance được thay bằng supported identity flow.
- Owner và review triggers được ghi.
- Old guide không còn xuất hiện như current.
- Platform release có documentation acceptance criteria.

### 22.4. Bài học

Docs, examples và contacts có dependencies như code. Khi capability thay đổi, mọi asset phụ thuộc phải được inventory và review. Content owner không thể tự đoán technical changes; capability/integration/service owners phải cung cấp change signals.

## 23. Bài tập thực hành: xây ownership model cho knowledge assets

**Bối cảnh giả định:** IDP có:
- Portal/service catalog.
- Java/Node templates.
- PostgreSQL/queue provisioning.
- Kubernetes deployment.
- Secrets/identity.
- Policy-as-code.
- Observability onboarding.

Inventory hiện tại:
- 120 docs pages.
- 35 examples.
- 18 runbooks.
- 42 contact records.
- 30% pages không có owner.
- 12 examples không chạy CI.
- 9 contact routes chưa verify.
- 20 pages mô tả API/template versions cũ.
- Một số runbooks chứa privileged commands trong khu vực developer docs.

### 23.1. Nhiệm vụ

1. Xây content inventory schema.
2. Phân loại docs, examples, runbooks, API refs và contact records.
3. Chỉ định content owner, technical reviewer, maintainer và publisher.
4. Liên kết content với product/capability/integration IDs.
5. Chọn authoritative source cho owner, contact, API và support metadata.
6. Thiết kế lifecycle states và review cadence.
7. Tạo versioning/deprecation strategy.
8. Xây CI checks cho links, metadata, examples và secrets.
9. Đưa privileged runbooks vào access-controlled area.
10. Xác minh 9 contact routes và fallback.
11. Lập kế hoạch sửa 20 pages stale.
12. Thiết kế translation/source synchronization.
13. Đề xuất metrics và dashboard.
14. Lập 90-day remediation plan.
15. Xây handoff process khi owner/team thay đổi.

### 23.2. Gợi ý hướng giải

- Ưu tiên 9 contact routes chưa verify và runbooks có privileged commands vì có operational/security risk.
- Inventory theo service/capability và lifecycle, không chỉ theo folder.
- API references nên generate từ authoritative schema nếu có thể.
- Examples cần pin dependency, test và cleanup.
- Contact records nên lấy từ group/on-call directory.
- Pages không owner cần interim owner hoặc trạng thái suspected stale.
- Docs/API/template release cần cùng change checklist.
- 20 pages stale cần migration notice và archive strategy.
- 90-day plan nên chia inventory/ownership, critical remediation, automation, then adoption/metrics.

## 24. Checklist duy trì tài liệu, ví dụ và contacts

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Content inventory đầy đủ? | Asset registry |
| Mỗi asset có owner? | Named accountable team |
| Technical reviewer được chỉ định? | Review metadata |
| Content gắn product/capability/service ID? | Catalog references |
| Authoritative source rõ? | Source-of-truth map |
| Audience/task được xác định? | Content purpose |
| Version/support scope hiển thị? | Version metadata |
| Examples có owner và dependency pins? | Example manifest |
| Examples chạy CI? | Test results |
| Cleanup và permissions an toàn? | Example review |
| Links được kiểm tra? | Link validation |
| Metadata schema được validate? | CI check |
| Secrets scanning bật? | Scan report |
| API reference đồng bộ schema? | Generated/contract check |
| Contact dùng group alias/managed route? | Contact registry |
| On-call/escalation được verify? | Test ticket/page |
| Timezone/support hours chính xác? | Support profile |
| Runbooks có access control? | Classification/access review |
| Review cadence và triggers rõ? | Freshness policy |
| Change release cập nhật docs? | Release checklist |
| Deprecation/migration rõ? | Consumer notice |
| Bản dịch theo source version? | Localization status |
| Handoff có receiving owner acceptance? | Handoff record |
| Stale/orphaned assets được phát hiện? | Dashboard/alerts |
| Feedback có owner xử lý? | Content issue queue |
| Metrics đo task success? | DX scorecard |
| Critical content có backup maintainer? | Maintainer coverage |
| Historical docs không nhầm với current? | Search/navigation state |
| Security/privacy review đúng scope? | Review evidence |
| Có định kỳ review program? | Governance cadence |

## 25. Ghi nhớ

- Documentation, examples và contact information là thành phần của service contract và developer experience; chúng cần owner, lifecycle và quality controls.
- Content owner chịu trách nhiệm nội dung đúng; technical reviewer xác minh behavior; maintainer duy trì source; service/support owner giữ contact và operational route.
- Mỗi asset cần content ID, service/capability reference, audience, owner, version, lifecycle state và review trigger.
- Dùng authoritative source cho owner, API schema, template version, SLO, support hours và contact; render/link ở nhiều nơi thay vì copy thủ công.
- Tổ chức docs theo developer tasks và capability; giúp developer tìm hướng dẫn, troubleshooting, runbook và support route từ service catalog.
- Examples phải có version/dependency pins, test, expected output, cleanup, owner và supported scope.
- CI có thể kiểm tra links, metadata, syntax, secrets và runnable examples; technical owner vẫn phải review meaning.
- Contact ưu tiên group alias, ticket queue và on-call route ổn định; định kỳ kiểm tra acknowledgement, escalation và fallback.
- Review theo cadence và change triggers như API, template, policy, provider, team, support tier hoặc incident.
- Deprecate/archive phải inventory consumers, chỉ replacement, cập nhật search/navigation và giữ historical record phù hợp.
- Handoff chỉ hoàn tất khi receiving owner nhận scope, access, support, contacts, maintenance và review date.
- Đo task success, example pass rate, contact accuracy, stale content, support ticket reduction và developer effort; không dùng page views làm thước đo duy nhất.
- Knowledge assets được duy trì tốt giúp developer tự phục vụ chính xác, giảm support toil và giữ vận hành liên tục khi platform hoặc tổ chức thay đổi.

**Câu hỏi tự kiểm tra:** Một capability database vừa đổi API và identity model, nhưng docs vẫn dùng field cũ, example không chạy và contact page trỏ tới team đã giải thể. Bạn sẽ xác định content owners, authoritative sources, thứ tự remediation, CI validation và quy trình handoff như thế nào?
