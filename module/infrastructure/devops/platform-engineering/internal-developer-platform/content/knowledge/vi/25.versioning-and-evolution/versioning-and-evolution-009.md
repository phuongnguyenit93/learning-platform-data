# Quản lý lối tùy biến để tránh mỗi nhóm trở thành một nhánh sản phẩm riêng

Một tổ chức có nhiều đội với nhu cầu khác nhau. Đội payments cần thêm bước phê duyệt trước khi cấp database; đội analytics muốn một template có Spark và object storage; đội mobile muốn pipeline riêng; một nhóm regulated cần lưu audit lâu hơn; một nhóm khác muốn thay giao diện portal và quy tắc đặt tên. Ban đầu, platform team đáp ứng từng yêu cầu bằng cách sao chép template, thêm nhánh code riêng hoặc sửa trực tiếp workflow cho một team. Sau vài quý, IDP có hàng chục biến thể: template gần giống nhau nhưng khác vài dòng, plugin phụ thuộc API nội bộ không được version, policy override không có owner và mỗi lần nâng cấp phải sửa thủ công từng nhánh.

Vấn đề không phải mọi đội đều cần giống hệt nhau. Vấn đề là khác biệt được triển khai ở những nơi không có contract và không có vòng đời. Khi mỗi yêu cầu tạo thêm một fork, nền tảng dần trở thành tập hợp các sản phẩm riêng: tính năng mới không đến được tất cả đội, bug phải sửa nhiều lần, security baseline bị lệch và platform team mất khả năng dự đoán tác động của release.

Quản lý customization là thiết kế những cách mở rộng có chủ đích để IDP đáp ứng nhu cầu hợp lệ mà vẫn giữ được một lõi sản phẩm, một bộ contract và một lộ trình tiến hóa có thể vận hành. Khác biệt nên được thể hiện bằng cấu hình có schema, composition của template, policy có scope, plugin/API extension hoặc workflow hook được hỗ trợ. Fork chỉ nên là ngoại lệ có lý do, owner, chi phí và kế hoạch quay lại đường chuẩn.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Các điểm thường được yêu cầu tùy biến gồm service catalog, golden path, template, resource profile, approval, policy, pipeline, portal, provider adapter, secret integration và observability. Bài học này trình bày cách phân loại nhu cầu, thiết kế extension points, quản lý cấu hình và template, xây plugin/API contracts, kiểm soát tenant overlays, version compatibility, customization budget, governance, deprecation và migration khỏi fork.

Các mô hình, schema và ngưỡng trong bài là ví dụ. Tổ chức cần điều chỉnh theo kiến trúc, mức criticality, compliance, số lượng tenant và năng lực vận hành. Một extension chỉ được xem là supported khi có owner, contract, version policy, test, telemetry, documentation và support path.

## 1. Vì sao customization sprawl làm IDP khó tiến hóa

Một thay đổi riêng lẻ có thể hợp lý, nhưng tổng hợp nhiều thay đổi không được quản lý sẽ tạo ra product fragmentation.

### 1.1. Dấu hiệu của customization sprawl

- Nhiều bản sao template gần giống nhau.
- Team duy trì fork của portal, CLI hoặc workflow engine.
- Một template cần patch riêng mỗi lần platform release.
- Plugin dùng API private hoặc đọc trực tiếp database nội bộ.
- Policy exception tồn tại vô thời hạn.
- Cùng một capability có nhiều status semantics.
- Tên field, labels và resource defaults khác nhau giữa team.
- Không biết extension nào đang được dùng hoặc ai chịu trách nhiệm.
- Platform release phải trì hoãn vì không tương thích với một fork ít người nhớ.
- Bug fix được áp dụng không đồng đều.
- Một team có thể deploy extension mới mà không có compatibility test.
- Security baseline bị thay đổi âm thầm qua local override.

### 1.2. Chi phí ẩn

| Chi phí | Biểu hiện |
|---|---|
| Upgrade cost | Phải merge và test từng fork |
| Support cost | On-call phải hiểu nhiều biến thể |
| Security cost | Baseline và policy không đồng nhất |
| Reliability cost | Extension lỗi làm hỏng workflow chung |
| Product cost | Feature mới không thể rollout đồng loạt |
| Knowledge cost | Logic nằm trong script của cá nhân/team |
| Testing cost | Ma trận version × tenant × plugin tăng nhanh |
| Exit cost | Không biết cách chuyển về standard path |

Nếu có N fork và mỗi release cần effort kiểm tra/merge riêng, chi phí bảo trì thường tăng theo số nhánh và mức độ khác biệt, không chỉ theo số dòng code.

### 1.3. Không phải mọi khác biệt đều là vấn đề

Một số khác biệt là cần thiết:
- Region/provider khác nhau.
- Compliance policy khác nhau.
- Resource profile theo workload.
- Approval theo risk.
- Team ownership và naming convention.
- Lifecycle và retention khác nhau.

Mục tiêu là đưa những khác biệt này vào một mô hình được hỗ trợ và kiểm soát.

## 2. Phân loại customization trước khi chọn giải pháp

Không nên bắt đầu bằng câu hỏi “có thể fork không?”. Hãy phân loại nhu cầu theo mức can thiệp.

| Loại | Mô tả | Ví dụ | Mức rủi ro |
|---|---|---|---|
| Configuration | Chọn giá trị trong schema có sẵn | Region, size, quota profile | Thấp nếu validate |
| Composition | Ghép các thành phần chuẩn | Template gồm API + database + dashboard | Thấp đến trung bình |
| Policy variation | Thay rule theo scope có kiểm soát | Approval cho production | Trung bình |
| Extension/plugin | Thêm behavior qua contract công khai | Custom validation hook | Trung bình đến cao |
| Adapter/integration | Kết nối provider hoặc system khác | Internal artifact registry | Cao, cần contract |
| Fork | Tách codebase hoặc logic khỏi release chính | Portal riêng | Rất cao |

### 2.1. Configuration

Dùng khi khác biệt chỉ là giá trị hoặc lựa chọn được dự kiến trước. Configuration nên:
- Có schema và type.
- Có default.
- Có validation.
- Có scope.
- Có owner.
- Có version.
- Có audit.
- Không cho phép vô hiệu hóa guardrail bắt buộc.

### 2.2. Composition

Dùng khi nhu cầu có thể tạo bằng cách ghép capability chuẩn. Ví dụ template API service kết hợp repository, pipeline, database profile và dashboard. Composition tái sử dụng thành phần nhưng không thay đổi core behavior.

### 2.3. Extension

Dùng khi cần thêm behavior mà platform chưa cung cấp, nhưng behavior đó có thể chạy qua một contract được thiết kế trước. Ví dụ hook kiểm tra metadata trước khi request được chấp nhận.

### 2.4. Fork

Fork tạo một nhánh behavior hoặc codebase độc lập. Nó có thể cần thiết khi:
- Có yêu cầu pháp lý hoặc isolation mà core không thể đáp ứng trong thời gian hợp lý.
- Một capability cần thay đổi kiến trúc lớn và không thể dùng extension contract hiện có.
- Một team đang thử nghiệm một hướng sản phẩm chưa được chấp nhận vào core.

Fork cần được xem như một sản phẩm có owner và chi phí riêng, không phải một cách triển khai tùy tiện cho mọi request.

## 3. Nguyên tắc thiết kế: một core, nhiều extension có contract

IDP nên có một core chịu trách nhiệm về những behavior cần nhất quán:
- Identity và authorization enforcement.
- Tenant isolation.
- Workflow state machine và idempotency.
- Audit và correlation.
- Policy enforcement points.
- Resource ownership/ledger.
- API compatibility.
- Observability conventions.
- Upgrade và lifecycle management.

Extension có thể bổ sung behavior trong ranh giới đã công bố. Nó không được tự ý thay thế security boundary, tạo writer thứ hai cho cùng resource hoặc sửa trực tiếp state store của core.

~~~mermaid
flowchart TB
    U["Developer / Team"] --> P["IDP Portal / API"]
    P --> C["Platform Core"]
    C --> I["Identity and policy enforcement"]
    C --> W["Workflow and resource ledger"]
    C --> A["Audit and observability"]
    C --> X["Supported extension contracts"]
    X --> T["Template composition"]
    X --> H["Validation / workflow hooks"]
    X --> D["Provider and system adapters"]
    X --> G["Team configuration overlays"]
    T --> R["Approved resource profiles"]
    H --> C
    D --> E["External systems/providers"]
    G --> C
~~~

### 3.1. Extension boundary

Mỗi extension cần khai báo:
- Input/output contract.
- Capability và scope.
- Permission required.
- Timeout/deadline.
- Retry/idempotency semantics.
- Version compatibility.
- Error mapping.
- Data classification.
- Resource side effects.
- Telemetry.
- Owner/support contact.
- Deprecation policy.

### 3.2. Không expose internal implementation như public contract

Không khuyến khích extension:
- Query trực tiếp bảng database nội bộ.
- Gọi private endpoint không có compatibility guarantee.
- Import internal package của portal.
- Patch workflow state trực tiếp.
- Đọc secret store bằng quyền admin chung.
- Dựa vào tên queue/topic nội bộ không được công bố.

Internal implementation có thể thay đổi trong minor release. Extension cần dùng API/schema/event được công bố và version hóa.

## 4. Xây customization catalog

Một platform product nên có catalog các điểm mở rộng được hỗ trợ, không để developer phải hỏi platform engineer mỗi lần muốn khác biệt.

### 4.1. Extension catalog entry

Một entry có thể gồm:
- Extension ID và display name.
- Category/capability.
- Purpose và supported use cases.
- Owner.
- Contract/API version.
- Supported platform versions.
- Required permissions.
- Data access.
- Resource side effects.
- Availability/criticality.
- Test status.
- Documentation.
- Support/SLO.
- Deprecation status.

### 4.2. Extension registry schema

~~~yaml
extension:
  id: team-metadata-validator
  category: request-validation
  owner: platform-governance
  contractVersion: v1
  compatiblePlatform:
    min: 3.4.0
    maxExclusive: 5.0.0
  entrypoint: https://extensions.internal/metadata/validate
  timeoutMs: 1500
  permissions:
    - catalog.metadata.read
  sideEffects: none
  dataClassification: internal
  criticality: non-blocking
  lifecycle:
    state: supported
    reviewAt: "2027-03-01"
  telemetry:
    required: true
~~~

Đây là pseudo-schema. Registry cần được validate và ký/approve theo trust model của tổ chức.

### 4.3. Discovery và self-service

Developer nên tìm được:
- Extension nào có sẵn.
- Extension phù hợp với task nào.
- Input schema và ví dụ.
- Compatibility range.
- Permission cần cấp.
- Owner và support.
- Chi phí hoặc quota nếu có.
- Cách test trong sandbox.
- Cách disable/remove.

## 5. Configuration over fork

Nếu khác biệt chỉ là dữ liệu, hãy dùng configuration thay vì code fork.

### 5.1. Configuration schema

Một config tốt:
- Có type và validation.
- Có allowed values.
- Có default an toàn.
- Có description.
- Có owner.
- Có version.
- Có deprecation metadata.
- Có policy constraints.
- Có migration rule.

~~~yaml
serviceProfile:
  schemaVersion: 2
  name: payments-api
  owner: team-payments
  environment: production
  resources:
    database:
      class: managed-postgresql
      sizeProfile: high-availability
      backupPolicy: regulated
    deployment:
      replicas: 3
      availabilityZoneSpread: true
  controls:
    approvalProfile: production-change
    auditRetention: regulated
~~~

### 5.2. Scope và precedence

Configuration có thể được đặt ở nhiều scope:
- Platform default.
- Organization.
- Business unit.
- Team.
- Service.
- Environment.

Không để precedence ngầm. Một rule ví dụ:
1. Platform mandatory constraints luôn áp dụng.
2. Organization policy có thể siết chặt.
3. Team config chọn giá trị trong allowed set.
4. Service config override các giá trị được phép.
5. Runtime secret/identity được quản lý qua dedicated systems.

Không cho team override một platform deny hoặc tắt audit chỉ bằng config cấp thấp hơn.

### 5.3. Config resolution phải giải thích được

Khi một giá trị được resolve, người dùng/operator nên biết:
- Giá trị hiệu lực.
- Nguồn cấp cấu hình.
- Rule precedence.
- Policy constraint đã áp dụng.
- Version/commit.
- Thời điểm cập nhật.
- Lý do override bị từ chối.

Điều này giúp debug config drift và tránh “magic defaults”.

## 6. Composition và template reuse

Template là một trong các nơi dễ phát sinh fork nhất. Nhiều team bắt đầu bằng cách copy template chuẩn rồi sửa riêng.

### 6.1. Ưu tiên composition

Thay vì copy toàn bộ template:
- Dùng module/component tái sử dụng.
- Khai báo resource profile.
- Chọn pipeline stages.
- Thêm optional capability.
- Gắn policy bundle.
- Thêm documentation/metadata.
- Chọn approved plugin/hook.

Ví dụ một service template có thể compose:
- Runtime skeleton.
- CI pipeline.
- Deployment profile.
- Database capability.
- Secret binding.
- Observability defaults.
- Ownership metadata.

### 6.2. Hạn chế inheritance sâu

Inheritance sâu tạo dependency khó hiểu: template C kế thừa B, B kế thừa A, mỗi tầng override vài field. Khi A thay đổi, khó biết C bị ảnh hưởng ra sao.

Ưu tiên:
- Composition rõ ràng.
- Interface nhỏ.
- Version pinning.
- Explicit override.
- Dependency graph.
- Rendered output inspection.

### 6.3. Template overlay

Overlay có thể thêm metadata/team defaults nhưng cần giới hạn:
- Chỉ override field được cho phép.
- Không thay security baseline.
- Không thay owner/tenant identity tùy ý.
- Không chạy script tùy tiện với platform credentials.
- Có schema validation.
- Có diff và approval khi cần.
- Có compatibility test.

### 6.4. Ví dụ composition

~~~yaml
template:
  id: http-service
  version: 4.2.0
  components:
    - ref: runtime/node-service@3.1.0
    - ref: pipeline/standard-ci@2.4.0
    - ref: deployment/kubernetes-service@5.0.0
    - ref: observability/golden-signals@2.2.0
  optional:
    - id: managed-postgresql
      profiles: [standard, high-availability]
    - id: async-worker
      profiles: [worker]
  constraints:
    required:
      - service-owner
      - security-baseline
      - audit-metadata
~~~

Composition phải pin version hoặc dùng version range có policy rõ. Không tự động lấy latest component trong production build.

## 7. Thiết kế plugin và hook an toàn

Plugin có thể thêm validation, enrichment, provisioning adapter hoặc notification. Đây là điểm mở rộng mạnh nên cần ranh giới chặt.

### 7.1. Hook types

| Hook | Khi chạy | Ví dụ |
|---|---|---|
| Validate | Trước khi accept request | Kiểm tra metadata |
| Enrich | Bổ sung dữ liệu | Thêm cost center |
| Approve | Trong approval flow | Route tới approver |
| Provision adapter | Khi tạo resource | Gọi provider API |
| Post-provision | Sau khi resource sẵn sàng | Register observability |
| Notify | Khi state thay đổi | Gửi event tới team system |
| Cleanup | Khi retire resource | Xóa dependency đã đăng ký |

### 7.2. Synchronous và asynchronous hook

Synchronous hook chỉ phù hợp cho logic ngắn, bounded và cần kết quả trước khi tiếp tục. Nó phải có timeout thấp và failure semantics rõ.

Asynchronous hook phù hợp cho việc dài hoặc không critical. Nó cần operation ID, idempotency, retries, status, DLQ và reconciliation.

Không đặt một webhook không ổn định vào đường critical synchronous nếu nó có thể làm tất cả create-service requests bị block.

### 7.3. Plugin manifest

~~~yaml
plugin:
  id: cost-center-enrichment
  version: 1.3.0
  contract: request-enrichment/v2
  owner: finops-platform
  permissions:
    - request.metadata.read
    - request.metadata.write:costCenter
  network:
    destinations:
      - finops.internal
  timeoutMs: 800
  failureMode: non-blocking
  idempotency:
    required: true
  data:
    reads:
      - serviceId
      - ownerTeam
    writes:
      - costCenter
~~~

Manifest là khai báo minh họa. Platform cần enforce permission ở runtime; không chỉ tin vào nội dung manifest do plugin tự khai báo.

### 7.4. Sandbox và resource limits

- Isolate runtime/process.
- CPU/memory limit.
- Network egress allowlist.
- No ambient credentials.
- Scoped token.
- Secret references thay vì secret export.
- Timeout/deadline.
- Concurrency limit.
- Audit invocation.
- Signed artifact.
- Vulnerability scanning.
- Kill switch/disable.
- Version pinning.

### 7.5. Failure semantics

Mỗi hook cần chọn:
- Fail closed: request bị chặn khi hook không chạy được.
- Fail open: tiếp tục với dữ liệu hiện có.
- Defer: chuyển workflow sang pending.
- Manual review: NEEDS_ATTENTION.

Lựa chọn phụ thuộc loại hook. Security policy validation thường cần fail closed; dashboard enrichment có thể fail open. Không dùng một behavior chung.

## 8. Policy variation có kiểm soát

Policy là nơi nhiều đội yêu cầu khác biệt. Cần phân biệt policy mandatory, policy profile và exception.

### 8.1. Policy layers

- Platform baseline: bắt buộc cho mọi tenant.
- Organization policy: yêu cầu theo tổ chức.
- Environment policy: khác nhau giữa dev/staging/production.
- Workload profile: yêu cầu theo data/risk classification.
- Team preference: chỉ chọn trong allowed options.
- Exception: waiver có owner, reason, approval và expiry.

### 8.2. Không cho customization hạ thấp guardrail bắt buộc

Ví dụ:
- Team có thể chọn retention dài hơn nhưng không thấp hơn minimum.
- Team có thể chọn region trong allowlist.
- Team có thể yêu cầu approval bổ sung.
- Team không thể tắt encryption hoặc audit bắt buộc.
- Team không thể mở network egress rộng hơn policy.
- Team không thể bỏ owner metadata.

### 8.3. Policy decision trace

Mỗi quyết định nên ghi:
- Policy bundle/version.
- Input attributes.
- Applicable scope.
- Allow/deny/obligations.
- Exception reference.
- Reason code.
- Evaluation timestamp.
- Evaluator version.

Khi config hoặc policy thay đổi, cần biết vì sao cùng request có kết quả khác nhau.

## 9. Tenant overlays và bounded variants

Một số khác biệt cần cấu hình riêng theo team/tenant. Nếu không giới hạn dimensions, số biến thể sẽ tăng theo tích của chúng.

### 9.1. Bounded variant dimensions

Chọn một số dimensions được hỗ trợ:
- Environment class.
- Data classification.
- Runtime family.
- Region/provider.
- Compliance profile.
- Resource size profile.
- Approval profile.

Không tạo variant riêng cho mọi team nếu khác biệt chỉ là naming convention hoặc một giá trị nhỏ.

### 9.2. Tính số biến thể

Nếu có:
- 3 environment profiles.
- 2 data classifications.
- 4 runtime families.
- 3 regions.

Tổ hợp lý thuyết là 72. Không phải mọi tổ hợp đều cần support. Dùng compatibility constraints để chỉ cho phép những combination đã được test.

### 9.3. Variant registry

Một variant cần:
- Stable ID.
- Purpose.
- Allowed dimensions.
- Compatibility matrix.
- Owner.
- Test coverage.
- Default.
- Deprecation date.
- Migration path.

Không dùng tên team làm variant ID nếu có thể dùng profile capability tái sử dụng.

## 10. Versioning cho extension contracts

Một extension có thể được triển khai độc lập với core. Vì vậy contract version phải rõ ràng.

### 10.1. Contract compatibility

Quản lý:
- Platform API version.
- Extension contract version.
- Plugin artifact version.
- Schema version.
- Event version.
- Provider adapter version.
- Template version.
- Policy bundle version.

Không gộp tất cả vào một version number nếu chúng có lifecycle khác nhau.

### 10.2. Semantic versioning và contract changes

Một quy ước phổ biến:
- Patch: sửa lỗi tương thích, không đổi contract.
- Minor: thêm capability tương thích ngược.
- Major: thay đổi breaking contract.

Nhưng chỉ dùng SemVer là chưa đủ. Phải định nghĩa cụ thể field required/optional, enum evolution, error semantics, ordering và permission changes.

### 10.3. Compatibility matrix

~~~yaml
compatibility:
  platform:
    version: 4.6.0
  extensions:
    - id: cost-center-enrichment
      contract: request-enrichment/v2
      version: 1.3.0
      status: compatible
    - id: team-metadata-validator
      contract: request-validation/v1
      version: 2.0.0
      status: compatible
  templates:
    - id: http-service
      version: 4.2.0
      status: supported
  policyBundles:
    - id: platform-baseline
      version: 12
      status: active
~~~

Compatibility được xác định qua automated tests và policy, không chỉ dựa vào manifest claim.

### 10.4. Contract tests

Provider/extension owner cần test:
- Valid request.
- Invalid request.
- Missing optional field.
- Unknown enum.
- Timeout.
- Retry.
- Duplicate event.
- Permission denied.
- Schema evolution.
- Idempotency.
- Error mapping.
- Data redaction.

## 11. Customization budget và product economics

Mỗi customization tạo chi phí lâu dài. Cần làm chi phí đó hiển thị trước khi chấp nhận.

### 11.1. Customization budget

Có thể tính score theo:
- Runtime coupling.
- Security impact.
- Upgrade effort.
- Operational burden.
- Test matrix growth.
- Number of owners/dependencies.
- Support criticality.
- Divergence from standard path.

Một cách chấm điểm minh họa: 1 là thấp, 5 là cao.

| Dimension | Score | Câu hỏi |
|---|---:|---|
| Core coupling | 1–5 | Có phụ thuộc internal API/state không? |
| Upgrade burden | 1–5 | Mỗi platform release cần sửa bao nhiêu? |
| Runtime risk | 1–5 | Extension lỗi có block workflow không? |
| Security risk | 1–5 | Có đọc/ghi dữ liệu nhạy cảm không? |
| Test complexity | 1–5 | Tăng bao nhiêu tổ hợp version/config? |
| Ownership clarity | 1–5 | Có owner và on-call rõ không? |

Score không nên được dùng máy móc để approve. Một extension security-critical cần review sâu dù score tổng thấp.

### 11.2. Cost of ownership

Ước lượng:
- Build cost.
- Test/upgrade cost mỗi release.
- Runtime hosting.
- On-call/support.
- Security review.
- Documentation.
- Migration/exit cost.

So sánh với chi phí xây capability chuẩn dùng chung. Nếu nhiều đội cùng yêu cầu một extension, đó có thể là tín hiệu cần đưa capability vào core.

### 11.3. Customization debt register

Theo dõi:
- ID và owner.
- Reason/business value.
- Type (config/composition/extension/fork).
- Supported contract.
- Compatibility.
- Last tested platform version.
- Known limitations.
- Upgrade effort.
- Review date.
- Sunset/migration plan.

## 12. Governance: quyết định yêu cầu tùy biến

Một intake process ngắn giúp phân loại yêu cầu mà không biến mọi thay đổi thành hội đồng phê duyệt.

### 12.1. Decision questions

1. Nhu cầu có thể giải quyết bằng configuration hiện có?
2. Có component/template/policy profile dùng lại được?
3. Nhu cầu có phổ biến ở nhiều team?
4. Có thể bổ sung extension point có giá trị lâu dài?
5. Có ảnh hưởng security boundary hoặc resource ownership?
6. Có thể chạy ngoài critical path?
7. Có contract và testable acceptance criteria?
8. Ai sở hữu và hỗ trợ?
9. Chi phí upgrade/retire là bao nhiêu?
10. Có thể chuyển về standard path trong tương lai không?

### 12.2. Decision flow

~~~mermaid
flowchart TD
    A["Customization request"] --> B{"Giá trị chỉ là config?"}
    B -->|Có| C["Schema-backed configuration"]
    B -->|Không| D{"Có thể compose capability chuẩn?"}
    D -->|Có| E["Template / profile composition"]
    D -->|Không| F{"Có extension contract phù hợp?"}
    F -->|Có| G["Supported extension/plugin"]
    F -->|Không| H{"Có lý do business/security đủ mạnh để fork?"}
    H -->|Có| I["Time-bound fork with owner and exit plan"]
    H -->|Không| J["Từ chối hoặc đưa vào product roadmap"]
~~~

### 12.3. ADR cho quyết định lớn

Architecture Decision Record nên ghi:
- Context/problem.
- Options considered.
- Decision.
- Contract and boundaries.
- Security/reliability implications.
- Ownership.
- Compatibility/version plan.
- Cost of ownership.
- Exit/deprecation strategy.

Không cần ADR dài cho mọi config field; dùng ADR cho extension point mới, fork hoặc thay đổi core boundary.

## 13. Ownership và support model

Một extension không có owner là operational risk.

### 13.1. Responsibility

| Area | Owner |
|---|---|
| Core contract | Platform product/engineering |
| Extension implementation | Extension owner team |
| Plugin runtime/sandbox | Platform runtime team |
| Policy baseline | Security/platform governance |
| Tenant config | Tenant/team owner |
| Template component | Component owner |
| Compatibility tests | Core + extension owner |
| Incident response | Owner theo failure domain |
| Deprecation | Contract owner + consumer owners |

### 13.2. Support requirements

Mỗi extension production cần:
- Primary/fallback owner.
- Support channel/on-call expectation.
- SLO hoặc criticality.
- Runbook.
- Dashboard/alerts.
- Dependency list.
- Security contact.
- Disable/rollback mechanism.
- Release notes.

Không cho extension không có support path tham gia synchronous critical path.

## 14. Testing strategy cho customization

Test không chỉ kiểm tra extension tự chạy; cần kiểm tra nó không làm hỏng core và các tenant khác.

### 14.1. Test layers

- Schema validation cho config/manifest.
- Unit tests cho extension logic.
- Contract tests giữa core và extension.
- Compatibility tests theo platform version.
- Integration tests với provider sandbox.
- Tenant isolation tests.
- Security tests cho permission/network.
- Failure injection cho timeout/error.
- Upgrade tests từ version cũ.
- End-to-end tests cho golden path.
- Performance/concurrency tests nếu nằm trong critical path.

### 14.2. Compatibility test matrix

Không cần test mọi tổ hợp không được hỗ trợ. Tạo matrix có chủ đích:
- Platform supported versions.
- Extension versions.
- Template versions.
- Policy bundle versions.
- API/event schemas.
- Tenant config profiles.

Các combination ngoài matrix phải bị reject hoặc được đánh dấu unsupported, không chạy best-effort trong production.

### 14.3. Test extension failure isolation

Kiểm tra:
- Extension timeout.
- Extension 500/429.
- Invalid response.
- Duplicate callback.
- Slow response.
- Network unavailable.
- Credential expired.
- Extension version bị revoke.
- Plugin memory/CPU limit.
- Circuit breaker/disable.
- Retry không tạo side effect trùng.

Xác minh workflow độc lập vẫn chạy và developer nhận status có thể hành động.

## 15. Security và trust model của customization

Customization mở rộng quyền và bề mặt tấn công. Cần xác định ai có thể publish, invoke, configure và disable extension.

### 15.1. Trust levels

Có thể phân loại:
- **Platform-managed:** do platform team phát hành và vận hành.
- **Organization-approved:** do một team xây, được security/platform review.
- **Team-scoped:** chỉ chạy trong tenant/team được duyệt.
- **Experimental:** sandbox, không có production credentials.
- **Deprecated/revoked:** không được kích hoạt mới.

### 15.2. Least privilege

- Plugin chỉ nhận permission cần thiết.
- Token scoped theo tenant/capability.
- Network egress allowlist.
- Không dùng shared admin credentials.
- Secret reference có scope/expiry.
- Artifact signing/provenance.
- Audit invocation và config change.
- Quota CPU/memory/concurrency.
- Review dependency/supply chain.

### 15.3. Tenant isolation

Một extension chạy cho team A không được:
- Đọc catalog metadata của team B nếu không có quyền.
- Dùng provider credential của team khác.
- Ghi resource vào tenant khác.
- Đưa secret vào log/telemetry.
- Dùng cache key thiếu tenant scope.

Test isolation tại cả API, storage, cache và event layer.

## 16. Feature flags, variants và customization khác nhau thế nào

Ba khái niệm thường bị trộn:

- **Feature flag:** bật/tắt capability theo rollout hoặc điều kiện.
- **Variant/profile:** lựa chọn một cấu hình được hỗ trợ.
- **Customization/extension:** bổ sung behavior hoặc contract-specific integration.

Feature flag không nên trở thành hệ thống cấu hình lâu dài. Mỗi flag cần owner, purpose, rollout state và removal date. Variant cần compatibility matrix. Extension cần contract và lifecycle.

### 16.1. Flag debt

Theo dõi:
- Flag owner.
- Creation date.
- Default.
- Cohort targeting.
- Dependencies.
- Expiry/removal date.
- Test coverage.
- Rollback behavior.

Xóa flag sau khi rollout hoàn tất và behavior ổn định. Không giữ vô hạn hai nhánh code trong core.

## 17. Upgrade và migration cho extension

Platform release phải biết extension nào bị ảnh hưởng.

### 17.1. Upgrade flow

1. Publish platform release candidate.
2. Generate compatibility report.
3. Run contract tests.
4. Run extension integration tests.
5. Identify unsupported consumers.
6. Notify owners.
7. Upgrade in staging.
8. Canary selected tenants.
9. Observe failures/latency.
10. Roll out or rollback.
11. Remove deprecated compatibility path when safe.

### 17.2. Migration adapter

Khi contract cũ bị thay đổi, có thể cung cấp adapter tạm thời:
- Map old request schema sang new.
- Translate status/error semantics.
- Preserve idempotency/correlation.
- Emit deprecation telemetry.
- Have sunset date.

Adapter phải có owner và removal criteria. Không để adapter trở thành compatibility layer vĩnh viễn.

### 17.3. Breaking changes

Breaking change cần:
- Major contract version.
- Migration guide.
- Consumer inventory.
- Deprecation window.
- Automated detection.
- Test fixture.
- Rollback plan.
- Final removal approval.

Không thay đổi meaning của enum/status trong cùng version mà không có migration path.

## 18. Deprecation và retirement lifecycle

Extension, template hoặc config option cần lifecycle rõ:
- Draft.
- Experimental.
- Supported.
- Deprecated.
- Disabled for new use.
- Sunset scheduled.
- Retired.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> EXPERIMENTAL
    EXPERIMENTAL --> SUPPORTED
    SUPPORTED --> DEPRECATED
    DEPRECATED --> DISABLED_FOR_NEW_USE
    DISABLED_FOR_NEW_USE --> SUNSET_SCHEDULED
    SUNSET_SCHEDULED --> RETIRED
    EXPERIMENTAL --> REJECTED
    DEPRECATED --> SUPPORTED: Approved extension of support
~~~

### 18.1. Deprecation notice

Thông báo cần:
- Extension/template/config ID.
- Current version.
- Reason.
- Affected consumers.
- Replacement.
- Migration guide.
- Deadline.
- Support contact.
- Exception path.

### 18.2. Retire an extension safely

Trước khi disable:
- Xác minh usage telemetry.
- Liệt kê consumers.
- Migrate/disable dependent templates.
- Xử lý in-flight invocations.
- Revoke credentials.
- Remove webhook/subscription.
- Preserve audit/history.
- Confirm no active workflow depends on it.
- Verify rollback/restore options.

## 19. Observability cho customization ecosystem

Platform team cần biết extension nào đang được dùng và gây tác động gì.

Theo dõi:
- Active extensions by version.
- Consumers/tenants.
- Invocation count.
- Success/failure/timeout rate.
- p95/p99 latency.
- Retry/circuit state.
- Resource side effects.
- Permission denials.
- Compatibility test status.
- Deprecated version usage.
- Upgrade lag.
- Support incidents.
- Customization debt/ownership gaps.

### 19.1. Correlation

Mỗi invocation nên gắn:
- Request/workflow ID.
- Extension ID/version.
- Contract version.
- Tenant scope.
- Platform version.
- Policy version.
- Outcome/reason.
- Duration.

Không dùng tenant names, secrets hoặc arbitrary input làm metric labels.

### 19.2. Detect extension as a bottleneck

Nếu extension latency tăng:
- Tách extension latency khỏi core workflow latency.
- Có timeout và circuit riêng.
- Xác định workflow nào critical.
- Kiểm tra concurrency/queue.
- Tạm disable hoặc chuyển sang manual review theo policy.
- Không để extension chậm giữ shared worker slots.

## 20. Developer experience và discoverability

Customization chỉ hữu ích nếu developer biết capability nào đã được hỗ trợ.

Portal/catalog nên cho biết:
- Standard option.
- Supported profile.
- Extension/plugin.
- Experimental capability.
- Unsupported request.
- Exception process.

### 20.1. Không khuyến khích fork qua documentation

Tài liệu nên hướng dẫn theo thứ tự:
1. Chọn standard profile.
2. Dùng config schema.
3. Compose component.
4. Dùng extension catalog.
5. Yêu cầu extension point mới.
6. Chỉ đề xuất fork khi có business case rõ.

Cung cấp ví dụ tốt, migration guide và owner contact. Nếu developer phải đọc source code để biết cách tùy biến, contract chưa đủ rõ.

### 20.2. Error và validation

Khi config/extension không tương thích, thông báo:
- Field/contract nào không hợp lệ.
- Version nào được hỗ trợ.
- Giá trị thay thế.
- Owner/support path.
- Cách validate trong sandbox.

Không chỉ trả lỗi “unsupported customization”.

## 21. Khi nào fork thật sự hợp lý

Fork không bị cấm tuyệt đối. Nó cần có business case, ranh giới và exit strategy.

### 21.1. Điều kiện chấp nhận

- Requirement khác biệt có giá trị bền vững.
- Không thể giải quyết bằng config/composition/extension trong thời gian hợp lý.
- Có owner và funding.
- Có security/reliability review.
- Có test/upgrade strategy.
- Có compatibility boundary.
- Có migration/merge/retirement plan.
- Không làm suy yếu tenant isolation hoặc audit.
- Có sunset/review date.

### 21.2. Fork agreement

Một agreement cần ghi:
- Fork repository và maintainer.
- Upstream base version.
- Patches và rationale.
- Upstream sync cadence.
- Security patch SLA.
- Supported platform compatibility.
- Test ownership.
- Incident responsibility.
- Exit criteria.
- Sunset date/review date.

### 21.3. Fork không được thay core safety boundary

Dù fork portal hoặc template, vẫn phải dùng identity, authorization, audit, workflow idempotency và resource ownership contracts được platform quản lý. Không tạo một đường bypass vì fork “chỉ dành cho một team”.

## 22. Chuyển fork về standard path

Một fork có thể được thu hẹp qua các bước:
1. Inventory patch và behavior riêng.
2. Phân loại config, composition, extension candidate và obsolete logic.
3. Xác định behavior nào thực sự cần giữ.
4. Tạo config schema/extension contract.
5. Implement trên standard path.
6. Chạy parallel validation/shadow.
7. So sánh output và side effects.
8. Migrate tenant/team configuration.
9. Disable fork writes.
10. Verify workflow/resource ownership.
11. Retire fork deployment/credentials.
12. Archive source/audit theo policy.

Không xóa fork trước khi chứng minh standard path tái tạo được behavior cần thiết.

## 23. Runbook: đánh giá yêu cầu customization mới

1. Ghi business problem và user journey.
2. Xác định capability và team/tenant scope.
3. Kiểm tra standard config/profile hiện có.
4. Kiểm tra component/template composition.
5. Tìm extension/plugin contract đã hỗ trợ.
6. Xác định security/data/side-effect impact.
7. Ước lượng upgrade/test/support cost.
8. Xác định owner và support model.
9. Chọn config/composition/extension/fork hoặc decline.
10. Viết acceptance criteria và compatibility tests.
11. Cập nhật extension/customization registry.
12. Đặt review/deprecation date.

## 24. Runbook: xử lý extension gây lỗi sau platform upgrade

1. Xác định platform, extension và contract versions.
2. Tìm invocation failure/latency theo request ID.
3. Xác định affected tenants/capabilities.
4. Kiểm tra breaking schema/status/permission change.
5. Tạm disable extension hoặc chuyển behavior theo approved failure mode.
6. Không bypass core policy/security enforcement.
7. Reconcile in-flight side effects và UNKNOWN operations.
8. Roll back extension version hoặc apply compatibility adapter.
9. Chạy contract/integration tests.
10. Canary tenant và quan sát latency/error.
11. Thông báo extension owner/consumers.
12. Cập nhật compatibility matrix và incident record.

## 25. Kiểm thử customization và compatibility

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Config schema | Field sai type/unknown value | Validation fail rõ ràng |
| Precedence | Team override platform mandatory value | Bị từ chối |
| Template composition | Component version không tương thích | Build/validation fail trước release |
| Deep inheritance | Dependency chain quá sâu | Policy cảnh báo hoặc reject |
| Plugin contract | Required field thiếu | Contract test fail |
| Plugin timeout | Hook vượt deadline | Failure mode đúng, core không treo |
| Plugin 429/5xx | Extension unavailable | Retry budget/circuit áp dụng |
| Idempotency | Callback duplicate | Không lặp side effect |
| Tenant isolation | Plugin team A đọc tenant B | Authorization deny |
| Secret handling | Plugin log credential | Redaction/security test fail |
| Network egress | Plugin gọi destination ngoài allowlist | Runtime block |
| Version compatibility | Extension không hỗ trợ platform release | Không enable |
| Breaking change | Contract major mới | Consumer inventory/migration required |
| Deprecated extension | New tenant cố enable | Bị chặn hoặc exception |
| Flag cleanup | Flag hết rollout | Removal test pass |
| Fork upgrade | Upstream security patch | Patch được merge/test hoặc exception |
| Extension disable | In-flight invocation | State được disposition an toàn |
| Resource ownership | Fork và core cùng mutate | Conflict được phát hiện |
| Observability | Extension latency tăng | Alert đúng owner, core isolation giữ |
| Recovery | Plugin state unavailable | Workflow vào safe state |
| Migration | Fork chuyển sang extension | Output/postconditions tương đương |
| Retirement | Extension không còn consumer | Credential/webhook được revoke |

### 25.1. Release acceptance

Một customization chỉ được release khi:
- Contract/schema được version.
- Owner/support path rõ.
- Security review đạt.
- Compatibility matrix có test.
- Failure semantics được định nghĩa.
- Telemetry/alert có mặt.
- Documentation/migration guide hoàn chỉnh.
- Disable/rollback path được kiểm chứng.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Fork template cho mọi team | Nhiều bản gần giống nhau | Composition và profiles |
| Dùng config không có schema | Override tùy ý, khó validate | Typed/versioned schema |
| Inheritance quá sâu | Khó hiểu và upgrade | Composition, explicit dependency |
| Plugin gọi private API | Upgrade dễ break | Public versioned contract |
| Plugin có admin credentials | Mở rộng blast radius | Scoped identity/least privilege |
| Hook synchronous không timeout | Workflow bị block | Bounded timeout hoặc async |
| Extension fail open mặc định | Bypass security | Failure mode theo risk |
| Extension fail closed mọi trường hợp | Một plugin lỗi block cả platform | Classify criticality |
| Policy override tùy tiện | Guardrail không đồng nhất | Mandatory baseline + scoped exception |
| Feature flag sống mãi | Branch complexity | Owner/expiry/removal |
| Không có extension owner | Incident không ai xử lý | Registry/ownership gate |
| Không có compatibility matrix | Platform release break consumers | Contract tests |
| Chỉ test extension riêng | Không thấy cross-tenant impact | Integration/isolation tests |
| Không đo extension latency | Bottleneck bị ẩn | Per-extension telemetry |
| Fork không có upstream sync | Security/feature lag | Fork agreement |
| Import plugin không có signature | Supply-chain risk | Signed artifacts/provenance |
| Không có deprecation window | Consumers bị break đột ngột | Lifecycle và migration notice |
| Không kiểm tra in-flight khi disable | Workflow bị orphan | Safe disposition |
| Tùy biến naming bằng code | Core fragmentation | Config mapping |
| Không có exit strategy | Fork tồn tại vĩnh viễn | Sunset/review date |

## 27. Checklist quản lý customization

Trước khi chấp nhận hoặc phát hành một customization, xác nhận:

1. **Problem:** user/business need và task outcome có rõ?
2. **Classification:** config, composition, policy, extension, adapter hay fork?
3. **Reuse:** đã tìm capability/profile hiện có?
4. **Core boundary:** core safety/identity/workflow/audit có được giữ?
5. **Contract:** input/output, schema, error, timeout, idempotency và version?
6. **Scope:** tenant/team/environment/resource scope rõ?
7. **Configuration:** type/default/validation/precedence/audit?
8. **Template:** composition, dependency pinning và output reproducibility?
9. **Plugin:** permissions, sandbox, network, resource limits và signature?
10. **Policy:** mandatory baseline, variation và exception expiry?
11. **Compatibility:** platform/extension/template/policy matrix?
12. **Testing:** contract, integration, isolation, failure, upgrade và E2E?
13. **Security:** least privilege, secret handling, supply chain và audit?
14. **Ownership:** primary/fallback owner, on-call và support?
15. **Observability:** invocation, latency, failure, version và consumer?
16. **Cost:** build, upgrade, support, test matrix và exit cost?
17. **Lifecycle:** experimental/supported/deprecated/retired?
18. **Migration:** adapter, rollout, rollback và fork exit plan?
19. **Documentation:** discovery, examples, troubleshooting và migration guide?
20. **Review:** review date, sunset date và acceptance evidence?

### Bài tập thực hành: hợp nhất các biến thể template và workflow của nhiều đội

Một IDP phục vụ 40 đội phát triển:
- 12 đội fork template HTTP service.
- 8 đội có pipeline deploy riêng.
- 6 đội thêm script validation metadata.
- 5 đội có policy exception production chưa hết hạn.
- Một số plugin gọi private API và dùng shared service credential.
- Platform core chuẩn bị nâng major version.
- Các template fork khác nhau về owner field, database profile và observability setup.
- Platform team muốn giữ golden path chung nhưng không làm mất các requirement hợp lệ.

Hãy thiết kế:

**A — Customization inventory:** phân loại mọi khác biệt thành config, composition, policy variation, extension, adapter hoặc fork; ghi owner và cost.

**B — Target architecture:** xác định core invariants và supported extension points cho validation, template, provisioning, approval, notification và observability.

**C — Config model:** thiết kế schema/scope/precedence cho team owner, resource profile, region, naming và compliance; bảo đảm mandatory baseline không bị override.

**D — Template composition:** chuyển 12 fork thành reusable components/profile; pin dependency version và test rendered output.

**E — Plugin model:** viết manifest/contract cho metadata validator; xác định permission, timeout, failure mode, sandbox, signature và telemetry.

**F — Policy governance:** phân biệt baseline, profile và exception; đặt owner, approval, review date và expiry.

**G — Compatibility:** tạo matrix platform major version × extension contract × template × policy; định nghĩa breaking-change/deprecation window.

**H — Cost/ownership:** tính customization budget, support model, upgrade effort và fork agreement nếu còn fork cần thiết.

**I — Migration:** chạy inventory, shadow/compare, canary, migrate config, disable fork writer, reconcile resources và retire old credentials.

**J — Validation:** lập ít nhất 20 tests cho config precedence, plugin timeout, tenant isolation, private API rejection, contract break, extension disable, template composition, policy override, fork upgrade và retirement.

Đầu ra cần có customization catalog, core/extension architecture, config schema, template composition model, plugin manifest, policy layering, compatibility matrix, customization debt register, governance decision flow, migration plan, test matrix và deprecation runbook. Đánh giá thành công khi các đội vẫn đáp ứng requirement hợp lệ nhưng **platform core có thể nâng cấp nhất quán, extension có contract/owner rõ, security baseline không bị suy yếu và không phát sinh fork mới chỉ để thay đổi một vài giá trị cấu hình**.

**Customization tốt mở rộng lựa chọn mà không nhân bản sản phẩm.** Khi IDP có core invariants rõ, configuration có schema, template được compose, plugin dùng contract có version, policy có scope và mọi extension có owner/lifecycle, nền tảng có thể phục vụ nhiều nhóm mà vẫn giữ một đường tiến hóa chung.

