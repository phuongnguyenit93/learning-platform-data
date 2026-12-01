# Đánh giá khả năng mở rộng bằng API, plugin và hợp đồng dữ liệu

## 1. Extensibility quyết định IDP có phát triển cùng tổ chức hay không

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Một IDP thường kết nối service catalog, software templates, self-service API, workflow orchestration, infrastructure provisioning, identity, secrets, policy và observability. Khi số team, service, cloud, toolchain và yêu cầu governance tăng lên, nền tảng cần tiếp nhận capability mới mà không buộc tổ chức viết lại core hoặc tạo ra một mạng lưới tích hợp khó vận hành.

**Extensibility** là khả năng mở rộng hành vi và tích hợp của platform thông qua các ranh giới được thiết kế, kiểm soát và hỗ trợ. Ba nền tảng quan trọng để đánh giá extensibility là:

- **API:** cách người dùng, automation và hệ thống khác gọi capability của IDP.
- **Plugin:** cách bổ sung hành vi, giao diện, connector hoặc workflow mà không sửa trực tiếp core.
- **Data contract:** cách các thành phần trao đổi metadata, event và trạng thái mà vẫn tương thích khi schema thay đổi.

Một sản phẩm có nhiều endpoint hoặc plugin mẫu chưa chắc dễ mở rộng. Cần kiểm tra API có ổn định và được bảo vệ không; plugin có sandbox, permission và lifecycle không; data contract có versioning, compatibility và ownership rõ không. Khả năng mở rộng phải được chứng minh bằng hành vi thực tế, tài liệu, test và khả năng vận hành.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt extensibility với customization, configurability và integration coverage.
2. Đánh giá API về coverage, consistency, versioning, security và operability.
3. Đánh giá plugin architecture, extension points, sandbox và permission model.
4. Thiết kế data contract cho entity, event và workflow state.
5. Kiểm tra schema evolution, backward/forward compatibility và consumer-driven contracts.
6. Xác định ownership, governance và lifecycle cho API/plugin/schema.
7. Thiết kế PoC chứng minh khả năng mở rộng mà không fork core.
8. So sánh trade-off giữa extensibility, complexity, security và TCO.

## 2. Phân biệt extensibility với các khái niệm gần nhau

Các khái niệm này liên quan nhưng đo những khả năng khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Configurability** | Thay đổi hành vi qua cấu hình được hỗ trợ | Chọn field, form hoặc policy threshold |
| **Customization** | Điều chỉnh trải nghiệm/hành vi cho tổ chức | Đổi theme, label, navigation hoặc workflow rule |
| **Integration** | Kết nối và trao đổi với hệ thống khác | Đồng bộ repository và deployment status |
| **Extensibility** | Bổ sung capability qua extension boundary được hỗ trợ | Thêm plugin tạo database hoặc custom catalog processor |
| **Forking** | Sao chép và sửa trực tiếp codebase | Duy trì phiên bản portal riêng |

Một giải pháp có nhiều cấu hình nhưng không có extension API có thể phù hợp với nhu cầu đơn giản, song khó hỗ trợ use case mới. Một giải pháp cho phép sửa mọi thứ bằng fork có thể linh hoạt nhưng làm tăng chi phí upgrade và security maintenance.

### 2.1. Extensibility không phải “có thể sửa bằng code”

Hầu hết phần mềm đều có thể bị sửa nếu có source code hoặc quyền truy cập runtime. Điều cần đánh giá là vendor/maintainer có công bố extension points, contract, compatibility policy, permission boundary và support model hay không. Một thay đổi dựa trên internal API không được hỗ trợ có thể hỏng ở bản nâng cấp tiếp theo.

### 2.2. Extensibility phải phục vụ use case

Không nên chấm điểm cao chỉ vì có SDK hoặc marketplace. Hãy xác định tổ chức cần thêm loại capability nào:

- Connector tới một hệ thống nội bộ.
- Custom action trong service catalog.
- Template processor theo runtime.
- Policy evaluator.
- Workflow step hoặc approval.
- UI component cho developer.
- Data ingestion processor.
- Event consumer/publisher.

Nếu không có use case, extension framework phức tạp có thể chỉ tạo thêm bề mặt tấn công và maintenance.

## 3. Bắt đầu từ capability cần mở rộng

Trước khi xem API hoặc plugin, xác định nơi platform dự kiến thay đổi. Capability map giúp tránh đánh giá một extension framework chung chung.

### 3.1. Các extension domains của IDP

| Domain | Ví dụ extension | Người dùng/owner |
| --- | --- | --- |
| Catalog | Entity type, relation, processor, action | Catalog/platform team |
| Template | Parameter, generator, validation, hook | Golden path owner |
| Workflow | Step, trigger, approval, compensation | Platform engineering |
| Provisioning | Resource provider, module, controller | Cloud/platform team |
| Identity | Group mapping, workload identity resolver | IAM/security |
| Policy | Rule, evaluator, policy bundle | Security/governance |
| Observability | Metadata enricher, dashboard/alert action | SRE |
| Portal UX | Page, card, form, navigation component | Developer experience |
| Analytics | Event processor, metric definition | Platform product/data |
| Lifecycle | Rotation, upgrade, decommission action | Service/platform owner |

### 3.2. Capability ownership

Với mỗi extension domain, ghi:

- Ai yêu cầu và ai sử dụng?
- Ai phát triển và review?
- Ai phê duyệt quyền?
- Ai vận hành và on-call?
- Ai xử lý khi upstream API thay đổi?
- Ai quyết định deprecate?

Plugin có thể do application team viết, nhưng platform/security vẫn cần policy kiểm soát trước khi cài vào production.

### 3.3. Ưu tiên theo giá trị

Đánh giá extension request theo:

- Tần suất và số team bị ảnh hưởng.
- Outcome cải thiện trong journey.
- Mức độ khác biệt so với capability sẵn có.
- Risk/security impact.
- Chi phí phát triển và bảo trì.
- Khả năng dùng lại cho nhiều golden paths.

Một connector chỉ phục vụ một lần migration có thể nên là script/workflow ngắn hạn, không nhất thiết trở thành plugin core.

## 4. Thiết kế API surface cho IDP

API là contract để portal, CLI, automation, plugin và hệ thống ngoài tương tác với platform. API tốt cần nhất quán, có version, authorization, error semantics và lifecycle rõ.

### 4.1. Phân loại API

- **Public platform API:** dùng bởi developer và automation được cấp quyền.
- **Admin API:** quản lý template, plugin, policy và platform configuration.
- **Internal service API:** giao tiếp giữa các service trong control plane.
- **Provider adapter API:** abstraction tới cloud, SCM, CI/CD, IAM hoặc observability.
- **Webhook/event API:** nhận hoặc phát lifecycle events.
- **Extension SDK/API:** interface dành cho plugin.

Không nhất thiết mọi API đều public. Internal API có thể thay đổi nhanh hơn nhưng vẫn cần contract tests và ownership.

### 4.2. API theo domain resource

Ví dụ resource model:

- Services.
- Components.
- Environments.
- Templates.
- Operations.
- Resources.
- Policies.
- Plugins.
- Events.

Tên endpoint chỉ là bề mặt. Cần xác định lifecycle, state transitions, authorization và data ownership cho mỗi resource.

### 4.3. Thiết kế API theo task

Developer có thể cần:

1. Tìm template phù hợp.
2. Tạo service từ template.
3. Theo dõi operation provision.
4. Xem environment/deployment status.
5. Yêu cầu rotate secret hoặc certificate.
6. Decommission service.

API nên phản ánh các domain actions này, thay vì bắt client gọi một chuỗi endpoint nội bộ không có orchestration contract.

### 4.4. Ví dụ API tạo service bất đồng bộ

~~~http
POST /api/v1/services
Authorization: Bearer <access-token>
Idempotency-Key: 9c6e2c1f-...
Content-Type: application/json

{
  "name": "orders-api",
  "templateRef": "web-service@3.2",
  "owner": "team-orders",
  "environment": "staging"
}
~~~

Response có thể là 202 Accepted cùng operation reference. Client theo dõi operation tới khi workflow hoàn tất. Không trả secret value trong response; chỉ trả binding/resource references.

~~~json
{
  "serviceId": "svc-1042",
  "operationId": "op-8821",
  "status": "accepted",
  "statusUrl": "/api/v1/operations/op-8821"
}
~~~

Ví dụ minh họa contract, không phải API đã tồn tại trong một sản phẩm cụ thể.

## 5. Đánh giá API coverage và consistency

API có thể tồn tại nhưng không bao phủ hành trình hoặc có semantics khác nhau giữa resource.

### 5.1. Coverage

Kiểm tra API hỗ trợ các lifecycle actions:

- Discover/list/get.
- Create/provision.
- Update/configure.
- Validate/preview.
- Approve/reject.
- Retry/cancel.
- Rotate/revoke.
- Decommission/delete.
- Export/import.
- Audit/history.

### 5.2. Consistency

Đánh giá:

- Naming và resource model nhất quán.
- Pagination/filter/sort convention.
- Error schema và status codes.
- Authentication/authorization model.
- Idempotency và concurrency semantics.
- Timestamp, identifier và correlation format.
- Async operation model.
- API versioning và deprecation.

### 5.3. API usability

Một API có thể đầy đủ nhưng khó dùng nếu cần nhiều round trips, tài liệu không rõ hoặc error message không có next action. Kiểm tra:

- OpenAPI/schema có cập nhật với implementation không.
- Có examples và SDK được duy trì không.
- Có sandbox/test environment không.
- Có CLI hoặc generated client phù hợp không.
- Error có chỉ ra field, policy và operation reference không.
- Có thể thực hiện task mà không cần gọi undocumented endpoint không.

### 5.4. API maturity

| Mức | Đặc điểm |
| --- | --- |
| 1 — Experimental | Endpoint thay đổi tự do, ít contract/test |
| 2 — Documented | Có tài liệu và schema, nhưng compatibility chưa rõ |
| 3 — Supported | Có versioning, auth, error model và support owner |
| 4 — Mature | Có contract tests, deprecation policy, telemetry và SDK |
| 5 — Governed | Có lifecycle, SLO, security review, change notice và migration process |

Đây là rubric tham khảo. Cần điều chỉnh theo criticality và mức độ sử dụng API.

## 6. API versioning và compatibility

API là contract dài hạn. Thay đổi không tương thích có thể làm hỏng CLI, plugins, workflows và automation của nhiều team.

### 6.1. Semantic versioning và API version

Semantic versioning của SDK/package và version của API endpoint không nhất thiết giống nhau. Cần xác định:

- API major version hoặc version trong path/header.
- Backward-compatible additions.
- Breaking changes.
- Deprecation period.
- Sunset date.
- Migration guide.
- Support window của từng version.

### 6.2. Thay đổi thường tương thích

Thường có thể tương thích nếu:

- Thêm field optional.
- Thêm endpoint mới.
- Thêm enum value mà client xử lý unknown values đúng.
- Mở rộng response không làm client strict parsing hỏng.
- Thêm filter không đổi semantics cũ.

Tuy nhiên, thêm field vẫn có thể phá client nếu generated client hoặc parser không cho phép unknown properties.

### 6.3. Thay đổi có nguy cơ breaking

- Xóa hoặc rename field.
- Đổi field type/format.
- Đổi meaning của field mà không đổi tên.
- Thay authorization requirement.
- Đổi state transition hoặc error semantics.
- Thu hẹp giá trị enum.
- Thay pagination ordering.
- Thay default behavior hoặc timeout semantics.

### 6.4. Expand-and-contract migration

Một cách thay đổi an toàn:

1. Thêm field/endpoint mới, giữ field cũ.
2. Cho producer ghi cả hai hoặc map tương thích.
3. Chuyển consumer sang field mới.
4. Theo dõi usage của field cũ.
5. Thông báo deprecation và deadline.
6. Xóa field cũ sau khi consumer đã migrate.

Không bỏ qua consumer ngoài tổ chức hoặc plugin do team khác duy trì.

### 6.5. Deprecation policy

Policy nên quy định:

- Cách đánh dấu deprecated.
- Thời gian báo trước.
- Consumer inventory và usage telemetry.
- Migration guide và support.
- Exception process.
- Sunset enforcement.
- Owner chịu trách nhiệm.

Không deprecate API chỉ bằng một dòng release note nếu platform có nhiều consumer production.

## 7. API security và authorization

API của IDP có thể provision resource, cấp identity, thay đổi policy và xóa service. Security phải được enforce ở API boundary và downstream provider.

### 7.1. Authentication

- OIDC/OAuth2 hoặc enterprise identity.
- Service-to-service identity.
- Workload identity federation.
- mTLS khi phù hợp.
- Token audience và issuer validation.
- Token lifetime, refresh và revocation.

### 7.2. Authorization

Kiểm soát theo:

- Actor/user/group.
- Service/team ownership.
- Environment.
- Resource/action.
- Tenant/account/project.
- Risk/criticality.
- Approval state.

RBAC đơn giản có thể đủ cho một số use case; ABAC hoặc policy-as-code hữu ích khi quyền phụ thuộc service/environment/resource context.

### 7.3. Delegation và confused deputy

Nếu platform dùng quyền rộng để thực hiện request thay developer, cần bảo đảm platform không bị lợi dụng để truy cập resource ngoài scope. Propagate actor, target, purpose và authorization decision tới provider action; tránh chỉ kiểm tra user có quyền mở portal.

### 7.4. API abuse controls

- Rate limits theo actor/team/tenant.
- Quota cho create/provision operations.
- Request size và validation.
- Replay protection/idempotency.
- Input allowlists và schema validation.
- Audit cho privileged actions.
- Network boundaries và egress restrictions.

### 7.5. Secrets trong API

- Không nhận secret qua query string.
- Không ghi token/header/body nhạy cảm vào logs.
- Không echo secret trong error.
- Ưu tiên secret reference hoặc secure handoff.
- Giới hạn response và permission.
- Redact traces và workflow outputs.

### 7.6. API threat tests

Kiểm thử:

- User team A không thể truy cập service team B.
- Developer không thể provision production nếu thiếu approval.
- Plugin token không thể gọi admin API.
- Replay request không tạo duplicate resource.
- Token sai audience/issuer bị từ chối.
- API không tiết lộ resource existence ngoài scope nếu policy yêu cầu.

## 8. Async APIs, operations và workflow lifecycle

Provisioning và lifecycle actions thường kéo dài hơn một HTTP request. API cần biểu diễn operation bền vững thay vì giữ kết nối mở hoặc trả success quá sớm.

### 8.1. Operation resource

Một operation nên có:

- Operation ID.
- Target service/resource và generation.
- Actor/requester.
- Requested action.
- Current state/phase.
- Created/updated timestamps.
- Correlation ID.
- Error/reason code.
- Evidence/provider references.

Không chứa secret values hoặc raw provider responses.

### 8.2. State model

Ví dụ:

accepted → validating → waiting_approval → running → succeeded

Các trạng thái lỗi có thể gồm:

rejected, failed, cancelled, partial, reconciling.

State transitions cần được định nghĩa; client không nên tự suy ra succeeded từ việc request đã được nhận.

### 8.3. Idempotency

Client có thể retry sau timeout và gửi lại request đã thành công. Idempotency key giúp server nhận diện request lặp, nhưng cần:

- Scope theo actor/operation.
- TTL và persistence phù hợp.
- Payload mismatch behavior.
- Kết quả trả lại cho duplicate request.
- Chống key reuse cho target khác.

### 8.4. Cancellation và compensation

Cancel không đồng nghĩa mọi action đã được rollback. API phải biểu diễn:

- Cancellation accepted/requested.
- Steps đã hoàn tất.
- Resource đã tạo một phần.
- Compensation đang chạy.
- Cleanup còn pending.
- Final state và residual risk.

### 8.5. Pagination, filtering và bulk operations

Với catalog/API lớn, đánh giá cursor pagination, stable sorting, filter semantics và rate limits. Bulk operations cần partial result, per-item status và idempotency; không trả một boolean thành công cho hàng trăm resource.

## 9. API documentation, SDK và developer experience

Extensibility chỉ hữu ích khi developer và platform engineers có thể học, dùng và debug API.

### 9.1. Documentation

- OpenAPI hoặc schema tương đương.
- Authentication/authorization guide.
- Quickstart và end-to-end examples.
- Error catalog.
- Version/deprecation policy.
- Rate limit và retry guidance.
- Sandbox/test fixtures.
- Security constraints.

### 9.2. SDK và CLI

Đánh giá:

- Ngôn ngữ được hỗ trợ.
- Generated hay hand-maintained.
- Version compatibility.
- Retry/timeout defaults.
- Token handling và credential storage.
- Error typing.
- Test coverage.
- Release cadence và support.

SDK không thay thế API contract; phải kiểm SDK phản ánh đúng API schema và security behavior.

### 9.3. Developer portal API explorer

API explorer cần:

- Dùng identity test có scope nhỏ.
- Ẩn token và sensitive headers.
- Không gửi request destructive mặc định.
- Hiển thị schema/version rõ.
- Có sample payload và response.
- Không chạy thử vào production ngoài ý muốn.

### 9.4. Measure API experience

Có thể đo:

- Time to first successful API call.
- Task completion rate.
- Error rate theo endpoint/client version.
- Retry/timeout rate.
- SDK adoption/version distribution.
- Support requests theo API.
- Consumer migration completion.

Không log payload nhạy cảm để tạo analytics.

## 10. Plugin architecture và extension points

Plugin cho phép bổ sung capability mà không thay đổi core release. Một plugin framework tốt cần định nghĩa interface, runtime, permission, lifecycle, compatibility và support. Nếu chỉ cho phép nạp code tùy ý vào process chính, extensibility có thể làm tăng blast radius.

### 10.1. Các loại plugin thường gặp

- **Catalog plugin:** entity provider, processor, relation resolver, action.
- **Template plugin:** generator, validator, parameter resolver, post-generation hook.
- **Workflow plugin:** step, trigger, approval handler, compensation.
- **Provisioning plugin:** provider adapter hoặc resource controller.
- **Policy plugin:** policy evaluator, rule bundle hoặc external decision point.
- **Portal plugin:** page, card, form, navigation hoặc frontend component.
- **Event plugin:** event publisher, subscriber hoặc transformation.
- **Analytics plugin:** event enrichment, aggregation hoặc metric exporter.

Không phải loại plugin nào cũng cần chạy trong cùng runtime. UI plugin, privileged backend plugin và asynchronous event processor có threat model khác nhau.

### 10.2. Extension points được hỗ trợ

Đánh giá:

- Interface có được công bố và version hóa không?
- Có SDK, examples và test harness không?
- Có contract/schema rõ ràng không?
- Có thể phát triển plugin độc lập với core không?
- Có giới hạn permission và resource access không?
- Có thể disable/rollback plugin mà không downtime toàn platform không?
- Có compatibility matrix giữa plugin và core không?

### 10.3. Plugin registry

Một registry nên lưu:

- Plugin ID/name/version.
- Publisher/owner.
- Supported platform versions.
- Manifest và permission declaration.
- Artifact digest/signature.
- Source repository và release.
- Security scan/approval status.
- Runtime requirements.
- Support/lifecycle state.

Registry không nên chỉ là nơi tải binary; nó cần provenance và governance.

### 10.4. Manifest mẫu

~~~yaml
apiVersion: platform.example/v1
kind: Plugin
metadata:
  name: database-provisioner
  version: 2.1.0
  owner: platform-database-team
spec:
  type: workflow-step
  entrypoint: provision
  compatibility:
    platform: ">=3.4 <4.0"
  permissions:
    - resource: database.requests
      actions: [create, read]
  network:
    egress:
      - database-control-api.internal
  secrets:
    references:
      - database-provider-identity
~~~

Đây là manifest minh họa. Permission và runtime schema thật phải do platform định nghĩa và validate.

## 11. Plugin isolation, sandbox và permission model

Plugin có thể thực thi code trong môi trường có quyền gọi API, đọc metadata hoặc truy cập network. Cần giới hạn blast radius và không mặc định tin plugin do team nội bộ viết.

### 11.1. Runtime isolation

Các mô hình thường gặp:

- In-process plugin: dễ gọi core API nhưng isolation yếu.
- Separate process: tách crash/resource boundary, vẫn cần auth và OS isolation.
- Containerized plugin: có thể giới hạn filesystem, network và resource.
- Serverless/remote plugin: tách deployment nhưng tăng network/auth boundary.
- Declarative extension: chỉ cấu hình hoặc expression được giới hạn, giảm arbitrary code.

Không có mô hình nào an toàn tự động. Đánh giá sandbox, runtime privileges và đường giao tiếp thực tế.

### 11.2. Least privilege

- Permission khai báo trước khi cài.
- Scope theo resource/team/environment.
- Tách read và write.
- Không cấp admin mặc định.
- Giới hạn network egress.
- Không mount host filesystem hoặc container socket nếu không cần.
- Không chia sẻ platform master credential.
- Có thể revoke plugin identity độc lập.

### 11.3. Resource quotas

Giới hạn:

- CPU/memory.
- Execution time.
- Concurrency.
- Queue depth.
- API calls và rate.
- Output size.
- Storage/log volume.

Một plugin loop hoặc xử lý dữ liệu lớn không nên làm nghẽn toàn bộ portal/workflow engine.

### 11.4. Secrets và credentials cho plugin

- Dùng workload identity hoặc credential riêng cho plugin.
- Chỉ cấp secret reference cần thiết.
- Secret values không đi vào manifest, logs hoặc plugin metadata.
- Credential có TTL/rotation/revocation.
- Tách plugin identity khỏi requester identity.
- Ghi audit cho secret access.

### 11.5. Network egress

Plugin có thể gửi dữ liệu ra ngoài nếu được phép truy cập internet. Đánh giá:

- Allowlist destination.
- DNS/HTTP proxy policy.
- TLS verification.
- Egress logs.
- Private endpoints.
- Data classification.
- Restriction với metadata và secret stores.

### 11.6. UI plugin và backend plugin

UI plugin chạy trong browser có thể đọc dữ liệu đang hiển thị và thực hiện action qua API. Backend plugin có thể có quyền provider hoặc network. Không dùng cùng một permission model cho cả hai; cần tách token audience, scopes và trust boundary.

## 12. Plugin lifecycle và compatibility

Plugin cần lifecycle giống một sản phẩm phần mềm: phát triển, review, phát hành, nâng cấp, deprecate và retire.

### 12.1. Lifecycle stages

~~~mermaid
stateDiagram-v2
    [*] --> proposed
    proposed --> reviewed
    reviewed --> approved
    approved --> installed
    installed --> active
    active --> upgrading
    upgrading --> active
    active --> deprecated
    deprecated --> retired
    active --> disabled
    disabled --> active
    retired --> [*]
~~~

### 12.2. Compatibility matrix

Mỗi plugin release cần nêu:

- Platform core versions.
- API/SDK versions.
- Data contract versions.
- Runtime/OS/container requirements.
- Required permissions.
- External provider API versions.
- Migration/rollback notes.

### 12.3. Upgrade strategy

- Pin version thay vì tự động lấy latest.
- Test plugin trong staging/canary.
- Kiểm permissions thay đổi.
- Kiểm schema migrations.
- Giữ rollback artifact.
- Theo dõi error/resource consumption sau upgrade.
- Có maintenance window nếu plugin ảnh hưởng workflow production.

### 12.4. Deprecation và retirement

Thông báo owner, consumer, support window và ngày retire. Cần xác định:

- Plugin nào đang được cài và ở version nào.
- Workflow/template nào phụ thuộc.
- Data/resource nào plugin sở hữu.
- Replacement path.
- Cách xử lý operation đang chạy.
- Cách revoke plugin credentials.

### 12.5. Không để plugin orphaned

Plugin production phải có owner, repository, build pipeline, security contact và on-call/support path. Nếu owner rời tổ chức, phải transfer ownership hoặc disable theo quy trình.

## 13. Plugin supply chain và trust

Plugin mở rộng bề mặt supply chain. Một package độc hại hoặc bị chiếm quyền phát hành có thể tác động tới mọi team sử dụng extension.

### 13.1. Provenance

Kiểm:

- Source repository và maintainer.
- Build pipeline và artifact origin.
- Signed artifact/digest.
- Dependency inventory/SBOM.
- Release tags và immutable versions.
- Vulnerability scan.
- License và provenance.

### 13.2. Review và approval

Trước khi cài plugin:

- Review source/manifest và permissions.
- Xác định data access/network egress.
- Kiểm dependency và vulnerability.
- Chạy static/dynamic tests phù hợp.
- Kiểm compatibility và performance.
- Có owner và rollback plan.
- Approve theo risk/criticality.

### 13.3. Plugin marketplace

Marketplace cần:

- Publisher identity.
- Verified/approved status.
- Version history.
- Permissions summary.
- Compatibility information.
- Security advisories.
- Install/update/disable controls.
- Deprecation notice.

Download count hoặc rating không phải bằng chứng plugin an toàn.

### 13.4. Plugin signing và verification

Platform có thể yêu cầu signature hoặc trusted registry. Cần kiểm signer, certificate chain, artifact digest, timestamp và revocation. Signature chứng minh provenance/integrity theo trust model, không chứng minh code không có vulnerability.

### 13.5. Emergency disable

Platform operator cần khả năng disable plugin bị compromise, revoke plugin identity và dừng workflow phụ thuộc. Cần hiểu tác động tới operation đang chạy và có fallback.

## 14. Data contracts trong IDP

Data contract là thỏa thuận có thể kiểm chứng giữa producer và consumer về schema, meaning, validation, ownership, security, compatibility và delivery behavior. Contract giúp các thành phần phát triển độc lập mà không làm hỏng dữ liệu hoặc workflow của nhau.

### 14.1. Contract bao gồm những gì

- Schema/field names và types.
- Meaning/semantics và allowed values.
- Required/optional/null behavior.
- Identifier và reference semantics.
- Validation constraints.
- Producer/consumer ownership.
- Versioning và compatibility.
- Security/classification.
- Delivery, ordering và retry behavior nếu là event.
- Retention và deletion semantics.

### 14.2. Entity contract và event contract

**Entity contract** mô tả dữ liệu tồn tại và được truy vấn, ví dụ Service, Component, Environment, Resource và Owner.

**Event contract** mô tả điều đã xảy ra, ví dụ ServiceCreated, ProvisioningCompleted, DeploymentFailed hoặc CredentialRotated.

Không nên dùng event như một bản dump entity đầy đủ nếu consumer chỉ cần một phần dữ liệu. Event cần xác định payload tối thiểu, reference và schema version.

### 14.3. Data contract không chỉ là JSON schema

JSON Schema/Protobuf/Avro có thể mô tả cấu trúc, nhưng chưa đủ để diễn đạt:

- Owner và source of truth.
- Field có thể thay đổi bởi ai.
- State transition hợp lệ.
- Data classification.
- Freshness và delivery guarantee.
- Retention/deletion.
- Consumer compatibility expectations.

### 14.4. Contract ownership

Mỗi contract cần:

- Producer owner.
- Consumer list hoặc discovery mechanism.
- Schema steward.
- Version/deprecation policy.
- Review/approval process.
- Test suite.
- Incident/support contact.

## 15. Thiết kế canonical data model cho service catalog

Catalog thường tổng hợp dữ liệu từ source control, cloud, CI/CD, observability và CMDB. Cần canonical model đủ ổn định nhưng không xóa mất semantics riêng của nguồn.

### 15.1. Entity cốt lõi

- **Service:** đơn vị có owner và lifecycle.
- **Component:** phần triển khai hoặc thành phần logic.
- **Team/Owner:** nhóm chịu trách nhiệm.
- **Environment:** boundary triển khai.
- **Resource:** tài nguyên provider-managed.
- **Dependency:** quan hệ phụ thuộc.
- **Deployment:** một lần phát hành hoặc trạng thái runtime.
- **CredentialBinding:** reference tới secret/identity/certificate.
- **Operation:** workflow lifecycle.
- **PolicyDecision:** kết quả đánh giá policy.

### 15.2. Relationship

Ví dụ:

- Team owns Service.
- Service contains Component.
- Component deployedTo Environment.
- Service dependsOn Database.
- Deployment targets Component.
- CredentialBinding usedBy Workload.
- Operation changes Resource.

Relationship cần có source/provenance và có thể có confidence/freshness.

### 15.3. Identifier strategy

- Dùng immutable ID nội bộ cho entity.
- Lưu source-system reference và namespace.
- Không dùng display name làm primary key.
- Xử lý rename và ownership transfer.
- Tránh collision giữa cloud accounts/regions.
- Giữ tombstone khi entity bị xóa nếu cần audit.

### 15.4. Source of truth

Một field chỉ nên có owner ghi chính thức hoặc có merge rule rõ. Ví dụ:

| Field | Source có thể là |
| --- | --- |
| Repository URL | Source control |
| Deployment status | CD/GitOps platform |
| Cloud resource state | Cloud provider/IaC controller |
| Secret value | Secret manager |
| Workload identity | Identity provider/cluster |
| Service owner | Catalog hoặc approved ownership registry |
| Runtime telemetry | Observability platform |

Catalog có thể index hoặc cache dữ liệu, nhưng phải giữ provenance và freshness để tránh biến bản sao stale thành sự thật.

### 15.5. Unknown và stale values

Phân biệt trạng thái unknown, not applicable, not reported và stale. Không dùng giá trị rỗng cho mọi trường hợp. Consumer cần biết không có dữ liệu vì nguồn không hỗ trợ, đồng bộ lỗi hay field không áp dụng.

## 16. Schema design và schema evolution

Schema cần biểu diễn dữ liệu hiện tại mà vẫn cho phép mở rộng. Một schema quá cứng làm mỗi thay đổi trở thành migration lớn; một schema quá tự do làm consumer khó hiểu và khó validate.

### 16.1. Field design

Với mỗi field, định nghĩa:

- Name và stable identifier.
- Type, format và unit.
- Required/optional.
- Nullable hay absent có ý nghĩa gì.
- Default value nếu có.
- Allowed values/range.
- Owner và source.
- Classification/sensitivity.
- Update frequency và retention.

Ví dụ field createdAt cần thống nhất timezone và format; field cost cần currency/unit; field status cần enum semantics và state transition.

### 16.2. Optional, nullable và absent

Ba trạng thái này không giống nhau:

- **Absent:** producer không gửi field.
- **Null:** producer xác nhận chưa có giá trị hoặc giá trị không xác định theo contract.
- **Value:** có dữ liệu cụ thể.

Consumer cần biết semantics để tránh tự điền default gây sai. Khi thêm field mới, optional thường ít phá vỡ hơn required, nhưng vẫn cần kiểm parser và generated clients.

### 16.3. Enum evolution

Consumer nên xử lý giá trị chưa biết theo hướng an toàn. Không giả định enum chỉ có tập giá trị hiện tại. Với state machine quan trọng, unknown state cần hiển thị an toàn và không kích hoạt action destructive.

### 16.4. Schema versioning

Có thể version schema độc lập với API version:

- Schema version cho payload/event.
- API version cho endpoint behavior.
- Plugin version cho artifact/runtime.
- Catalog model version cho entity semantics.

Không dùng một version number duy nhất cho mọi contract nếu chúng có lifecycle khác nhau.

### 16.5. Compatibility modes

- **Backward compatibility:** consumer cũ đọc được dữ liệu mới.
- **Forward compatibility:** consumer mới xử lý được dữ liệu cũ.
- **Full compatibility:** hai chiều cùng được bảo đảm trong phạm vi định nghĩa.
- **Breaking change:** consumer phải thay đổi để tiếp tục hoạt động.

Định nghĩa rõ compatibility theo reader/writer và serialization format; không dùng thuật ngữ mà thiếu test.

## 17. Data contract cho event và message

Event giúp các hệ thống phản ứng với thay đổi mà không cần polling liên tục. Tuy nhiên, event contract cần xác định semantics, ordering, duplicate handling và replay.

### 17.1. Event envelope

Một event envelope có thể gồm:

~~~json
{
  "eventId": "evt-7712",
  "eventType": "platform.service.created",
  "schemaVersion": "1.2",
  "occurredAt": "2026-11-01T10:15:00Z",
  "producer": "service-provisioner",
  "subject": "service/svc-1042",
  "correlationId": "op-8821",
  "data": {
    "serviceId": "svc-1042",
    "owner": "team-orders",
    "environment": "staging"
  }
}
~~~

Đây là ví dụ minh họa. Không đưa token, secret, private key hoặc raw provider response vào event.

### 17.2. Event semantics

Xác định:

- Event diễn tả fact đã xảy ra hay command cần thực thi.
- Event time và processing time.
- Producer và subject.
- Ordering scope.
- Duplicate behavior.
- Delivery guarantee.
- Replay/recovery behavior.
- Retention và privacy.

Không đặt tên event như command nếu nó mô tả một fact. Ví dụ ServiceCreated khác CreateService.

### 17.3. At-least-once và idempotent consumer

Nếu broker giao event ít nhất một lần, consumer có thể nhận duplicate. Consumer nên dùng event ID hoặc business key để chống xử lý lặp. Không giả định exactly-once end-to-end nếu hệ thống downstream không hỗ trợ transaction chung.

### 17.4. Ordering và out-of-order events

Event có thể đến sai thứ tự do retry, partition hoặc network. Consumer nên:

- Dùng sequence/version khi cần.
- Kiểm tra current entity state trước khi áp dụng transition.
- Bỏ qua event cũ theo rule.
- Reconcile từ source of truth khi phát hiện gap.
- Không thực hiện destructive action từ event stale.

### 17.5. Replay và schema evolution

Replay event cũ vào consumer mới là một bài test quan trọng. Cần đảm bảo schema cũ vẫn đọc được hoặc có migration/adapter. Event retention và replay window cần phù hợp với data policy.

## 18. Data contracts cho workflow và state transitions

IDP workflow thường đi qua nhiều service. Contract phải mô tả state machine và ownership, không chỉ payload.

### 18.1. State machine contract

Ví dụ operation có thể chuyển:

~~~mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> validating
    validating --> waiting_approval
    validating --> running
    waiting_approval --> running
    running --> succeeded
    running --> failed
    running --> partial
    failed --> retrying
    partial --> reconciling
    retrying --> running
    reconciling --> succeeded
    reconciling --> failed
~~~

Contract cần quy định ai được chuyển state, transition nào hợp lệ và event nào phát ra.

### 18.2. Operation data

Nên có:

- Operation ID và type.
- Target ID/generation.
- Actor/requester và approval reference.
- State/phase.
- Step status và retry count.
- Correlation/causation IDs.
- Resource/provider references.
- Error code và remediation hint.
- Evidence reference.

Không lưu credential values trong workflow state.

### 18.3. State ownership

Một component phải là owner của operation state. Các component khác có thể cache hoặc hiển thị, nhưng không được tự sửa state gốc. Nếu catalog hiển thị trạng thái workflow, nó nên lấy từ workflow service hoặc event projection có provenance.

### 18.4. Compensation contract

Với mỗi step có side effect, ghi:

- Side effect và resource owner.
- Compensation action.
- Có thể rollback hay chỉ forward-recovery.
- Timeout/unknown state handling.
- Idempotency key.
- Evidence khi cleanup hoàn tất.

### 18.5. Lifecycle events

Event nên phản ánh transition thực tế, ví dụ ProvisioningRequested, ProvisioningStarted, ResourceCreated, ProvisioningPartiallyFailed và ProvisioningCompleted. Không phát event Completed chỉ vì workflow đã gọi provider API mà chưa xác minh trạng thái.

## 19. Contract testing và compatibility testing

Contract testing kiểm tra producer và consumer cùng hiểu một contract. Nó giảm rủi ro integration chỉ phát hiện lỗi khi triển khai end-to-end.

### 19.1. Các lớp test

- Schema validation.
- Provider contract tests.
- Consumer-driven contract tests.
- API compatibility tests.
- Event compatibility tests.
- Plugin SDK conformance tests.
- Workflow state transition tests.
- Security/authorization tests.
- Performance and load tests.

### 19.2. Consumer-driven contracts

Consumer mô tả phần contract mà nó thực sự sử dụng. Producer chạy test để bảo đảm thay đổi không phá các consumer đã đăng ký. Cách này hữu ích khi một API được nhiều plugin, CLI và team sử dụng.

### 19.3. Provider verification

Producer cần chứng minh:

- Response/event đúng schema.
- Required semantics được giữ.
- Error mapping ổn định.
- Authorization được enforce.
- Compatibility với consumer versions được hỗ trợ.

### 19.4. Negative contract tests

Kiểm:

- Field bắt buộc thiếu.
- Enum không hợp lệ.
- Reference không tồn tại.
- Caller thiếu permission.
- Event duplicate hoặc out-of-order.
- Schema version không được hỗ trợ.
- Payload vượt giới hạn.
- Request retry với cùng idempotency key nhưng payload khác.

### 19.5. Test trong CI

CI nên:

- Validate schema.
- Run provider/consumer contracts.
- Kiểm breaking changes.
- Build và sign plugin artifact.
- Scan dependencies.
- Kiểm manifest permissions.
- Test migration/rollback.
- Publish compatibility report.

Không chỉ test plugin trong môi trường developer local; cần kiểm với platform version và provider sandbox đại diện.

## 20. Governance cho API, plugin và data contract

Extensibility cần governance đủ rõ để tránh plugin tùy tiện, schema drift và API không có owner.

### 20.1. API governance

- API owner và lifecycle.
- Naming/resource conventions.
- Authentication/authorization baseline.
- Versioning/deprecation.
- OpenAPI validation.
- Error and pagination standards.
- Rate limit/SLO.
- Security review.

### 20.2. Plugin governance

- Plugin publisher/owner.
- Allowlist/registry.
- Manifest/permission review.
- Artifact signing and scanning.
- Compatibility matrix.
- Runtime sandbox.
- Upgrade/deprecation/retirement.
- Emergency disable.

### 20.3. Data contract governance

- Producer/consumer ownership.
- Schema registry hoặc catalog.
- Versioning rules.
- Compatibility checks.
- Data classification.
- Retention/deletion.
- Change review.
- Consumer notification.

### 20.4. Lightweight governance

Không cần một committee phê duyệt mọi thay đổi. Có thể phân tầng:

- Low risk: backward-compatible field optional, auto-check.
- Medium risk: new plugin permission hoặc event schema addition, owner review.
- High risk: breaking API, cross-tenant permission, destructive lifecycle change, security approval.

Mục tiêu là giảm rủi ro mà không làm chậm các thay đổi an toàn.

### 20.5. Exception process

Exception cần:

- Requirement không đáp ứng.
- Lý do và scope.
- Owner và approver.
- Risk/impact.
- Expiry/review date.
- Mitigation và exit plan.

Không để plugin hoặc API ở trạng thái unsupported vô thời hạn chỉ vì không có thời điểm retire.

## 21. Integration extensibility và adapter patterns

IDP thường phải kết nối hệ thống có API, auth model và lifecycle khác nhau. Adapter layer giúp giữ domain API ổn định trong khi thay đổi provider integration.

### 21.1. Adapter responsibilities

Một adapter nên:

- Map canonical model sang provider model.
- Xác thực bằng identity riêng có scope.
- Validate input và policy context.
- Gọi provider API.
- Chuẩn hóa result/error.
- Xử lý pagination/rate limits.
- Hỗ trợ retry/idempotency theo provider semantics.
- Ghi correlation và audit metadata.
- Reconcile trạng thái sau timeout.

### 21.2. Không che giấu khác biệt quan trọng

Abstraction có ích khi các provider có semantics tương tự. Nếu một cloud provider có lifecycle hoặc permission model khác biệt đáng kể, hãy biểu diễn capability-specific behavior thay vì ép vào abstraction chung gây mất thông tin.

### 21.3. Adapter contract

Mỗi adapter cần xác định:

- Supported operations.
- Provider API/version.
- Auth/permission requirements.
- Input/output schema.
- Error mapping.
- Rate limits.
- Idempotency support.
- Reconciliation behavior.
- Test environment.
- Owner và support.

### 21.4. Connector health và circuit breaker

Theo dõi latency, error rate, throttling, authentication failures và provider availability. Circuit breaker có thể ngăn một provider lỗi làm cạn worker pool. Tuy nhiên, cần phân biệt provider outage với invalid request; không retry lỗi authorization vô hạn.

### 21.5. Connector versioning

Version adapter độc lập với platform core. Có compatibility matrix giữa adapter, provider API, plugin SDK và domain contract. Khi provider deprecate API, adapter owner cần migration plan và consumer notice nếu semantics thay đổi.

## 22. Extensibility của templates và golden paths

Template là extension point quan trọng vì nó tạo ra service code, configuration và workflow. Template engine cần mở rộng nhưng phải bảo vệ output khỏi drift và insecure defaults.

### 22.1. Template contract

Định nghĩa:

- Template ID và version.
- Supported service archetype/runtime.
- Input parameters và validation.
- Generated files/metadata.
- Hooks và external calls.
- Required permissions.
- Output schema và ownership.
- Compatibility với platform/toolchain.
- Upgrade/deprecation path.

### 22.2. Template composition

Template có thể gọi reusable fragments:

- Language/runtime starter.
- Observability defaults.
- Security configuration.
- CI/CD workflow.
- Infrastructure module.
- Documentation/runbook.

Composition giảm duplication, nhưng cần pin version và kiểm dependency graph để một thay đổi fragment không làm hỏng hàng loạt templates.

### 22.3. Template hooks

Hook có thể chạy validation hoặc gọi service khác. Đánh giá:

- Hook chạy ở đâu và với identity nào?
- Input nào được truyền?
- Output nào được lưu?
- Có timeout/quota không?
- Có thể retry an toàn không?
- Có access secret hoặc network không?
- Có log redaction không?

### 22.4. Generated code lifecycle

Tạo repository từ template chỉ là thời điểm đầu. Cần hỗ trợ:

- Template version metadata trong repo.
- Update/migration guidance.
- Conflict handling khi developer đã sửa generated files.
- Deprecation notification.
- Supported version matrix.
- Security patch propagation.

### 22.5. Đánh giá bằng thay đổi thật

PoC nên thử thêm một template mới, cập nhật shared fragment và migrate một service cũ. Đo effort, risk, conflict rate và khả năng rollback; không chỉ xem wizard có tạo repo hay không.

## 23. Extensibility của policy và governance

Policy là một extension domain nhạy cảm vì thay đổi có thể ảnh hưởng quyền truy cập hoặc ngăn provisioning.

### 23.1. Policy extension points

- Rule/policy bundle.
- Input attribute provider.
- External policy decision service.
- Admission/validation hook.
- Exception workflow.
- Policy result renderer.
- Audit/evidence exporter.

### 23.2. Policy contract

Một policy decision cần xác định:

- Subject/actor.
- Action.
- Resource/target.
- Context/environment.
- Policy version.
- Decision: allow/deny/require approval.
- Reason code.
- Obligations/constraints.
- Evaluation timestamp.

### 23.3. Fail-open và fail-closed

Không có một lựa chọn áp dụng cho mọi policy. Với policy security critical, không thể đánh giá có thể cần fail-closed; với metadata enrichment không critical, có thể tiếp tục và đánh dấu pending. Phải phân loại risk và quy định behavior khi policy service unavailable.

### 23.4. Policy rollout

- Unit test và simulation.
- Shadow evaluation.
- Canary theo team/environment.
- Observe deny/exception rates.
- Rollback bundle version.
- Audit policy decision.

### 23.5. Policy plugin security

Policy plugin không được tự nâng quyền hoặc thay đổi decision ngoài contract. Kiểm soát publisher, permission, version, timeout và deterministic behavior khi cần.

## 24. Observability và operability của extension ecosystem

Khi có nhiều plugin, adapter và consumer, platform cần khả năng xác định component nào gây lỗi và ai sở hữu.

### 24.1. Metadata cho mỗi extension

- Extension ID/version.
- Owner/team.
- Platform/API compatibility.
- Environment.
- Operation/correlation ID.
- Permission profile.
- Dependency versions.
- Release/build reference.

### 24.2. Metrics

- Plugin invocation count/error/latency.
- API request rate/error/latency.
- Workflow duration và queue age.
- Adapter throttling/provider errors.
- Contract test pass/fail.
- Deprecated API usage.
- Plugin version distribution.
- Schema validation failures.

### 24.3. Logs và traces

Logs/traces nên có correlation ID, extension ID, operation ID và reason code. Không ghi token, secret values, private key, sensitive headers hoặc raw provider payload. Redaction cần xảy ra trước khi dữ liệu được persistence.

### 24.4. Ownership và alerting

Alert cần route tới owner của extension hoặc integration. Một alert chung tới platform team cho mọi plugin sẽ nhanh chóng trở thành noise. Cần escalation path nếu owner không phản hồi.

### 24.5. Failure isolation

Một plugin lỗi không nên làm hỏng portal hoặc workflow engine. Kiểm timeout, circuit breaker, bulkhead, queue isolation, resource quota và graceful degradation.

## 25. Scoring model cho extensibility

Extensibility nên được chấm theo khả năng giải quyết use case tương lai có kiểm soát, không chỉ số lượng API/plugin.

### 25.1. Nhóm tiêu chí

| Nhóm | Nội dung |
| --- | --- |
| API maturity | Coverage, consistency, versioning, docs, SDK |
| Plugin architecture | Extension points, isolation, permission, lifecycle |
| Data contracts | Schema, ownership, evolution, compatibility |
| Integration model | Adapter, events, retries, reconciliation |
| Security | AuthN/AuthZ, sandbox, supply chain, audit |
| Developer experience | Learning curve, test harness, diagnostics |
| Operability | Metrics, logs, traces, support, upgrade |
| Governance | Registry, approvals, deprecation, ownership |

### 25.2. Thang điểm

| Điểm | Mô tả |
| --- | --- |
| 1 | Không có extension path được hỗ trợ; phải sửa core/fork |
| 2 | Có API/plugin hạn chế; thiếu contract hoặc lifecycle |
| 3 | Có extension points và docs cơ bản; một số phần phải custom |
| 4 | Có versioning, isolation, tests, governance và support |
| 5 | Có ecosystem trưởng thành, compatibility automation và evidence vận hành |

### 25.3. Mandatory gates

Không dùng điểm tổng để bù các gap nghiêm trọng. Có thể đặt mandatory gates:

- API authentication/authorization phù hợp.
- Plugin không được chạy với quyền admin mặc định.
- Có thể disable/revoke extension.
- Không lưu secret values trong metadata/event.
- Có schema/version compatibility process.
- Có audit cho privileged extension actions.

### 25.4. Trọng số ví dụ

| Nhóm | Trọng số |
| --- | ---: |
| API maturity | 20% |
| Plugin architecture | 20% |
| Data contracts | 20% |
| Integration model | 15% |
| Security | 10% |
| Operability/governance | 10% |
| Developer experience | 5% |
| **Tổng** | **100%** |

Trọng số phải được điều chỉnh theo số lượng consumer, độ nhạy dữ liệu và tốc độ thay đổi toolchain.

### 25.5. Evidence confidence

- **High:** contract/compatibility tests và PoC độc lập.
- **Medium:** demo có thể tái lập hoặc reference được xác minh.
- **Low:** tài liệu marketing, roadmap hoặc endpoint không được hỗ trợ.

Điểm 5 với evidence low không nên được xem như một capability đã chứng minh.

## 26. Proof of Concept cho API, plugin và data contracts

PoC cần chứng minh một extension mới có thể được thêm vào mà không sửa core, phá consumer hiện tại hoặc mở rộng quyền quá mức.

### 26.1. Chọn use case đại diện

Ví dụ thêm một plugin provision database:

1. Plugin được đăng ký và review.
2. Manifest khai báo permission và compatibility.
3. Platform xác minh artifact/signature.
4. Plugin nhận request qua API contract.
5. Plugin gọi provider bằng identity có scope.
6. Operation state được cập nhật qua event/data contract.
7. Catalog nhận resource reference.
8. Decommission gọi plugin cleanup và verify.

### 26.2. Test API

- AuthN/AuthZ và tenant isolation.
- API version compatibility.
- Idempotency và duplicate requests.
- Async operation status.
- Error schema và retry.
- Rate limiting.
- OpenAPI/SDK conformance.

### 26.3. Test plugin

- Install/disable/upgrade/rollback.
- Permission enforcement.
- Sandbox and resource limits.
- Network egress restriction.
- Plugin crash/timeout.
- Malicious/invalid manifest.
- Artifact signature/provenance.
- Secret redaction.

### 26.4. Test data contracts

- Schema validation.
- Backward/forward compatibility.
- Unknown fields/enums.
- Duplicate/out-of-order events.
- Replay old events.
- Producer/consumer contract tests.
- Migration/rollback.

### 26.5. Exit criteria

- Extension được cài và chạy qua supported extension point.
- Không cần sửa/fork core.
- Permission đúng scope.
- API/data contract được validate.
- Failure không làm ảnh hưởng toàn platform.
- Upgrade và rollback được chứng minh.
- Có owner, metrics và runbook.
- Security review không còn blocker chưa được chấp thuận.

## 27. Tình huống A: thêm connector cho hệ thống nội bộ

### 27.1. Bối cảnh

Một tổ chức có hệ thống database provisioning nội bộ chưa có connector trong IDP. Application team muốn tự yêu cầu database/schema từ service catalog. Platform team đang cân nhắc sửa core workflow hay xây một plugin/adapter.

### 27.2. Phân tích

Xác định:

- Domain action cần hỗ trợ là create, inspect, rotate credential và decommission.
- Database control plane là system of record cho resource.
- IDP workflow sở hữu operation state và approval.
- Plugin dùng workload identity riêng, không nhận admin credential từ requester.
- Catalog chỉ lưu resource reference, owner và status.

### 27.3. Extension contract

Plugin nhận request đã được authorize, có service ID, environment, size/tier và operation ID. Plugin gọi database API, trả provider resource reference và normalized status. Nếu provider timeout, plugin query trạng thái theo operation/reference trước khi retry.

### 27.4. Kiểm thử

- User không có quyền không thể tạo database.
- Plugin chỉ tạo trong account/environment được cấp.
- Duplicate request không tạo database thứ hai.
- Provider timeout được reconcile.
- Secret/password không xuất hiện trong plugin logs.
- Decommission không xóa shared database.

### 27.5. Quyết định

Nếu plugin SDK và API được hỗ trợ, dùng extension point giúp giảm core coupling. Nếu phải truy cập internal core database hoặc dùng undocumented API, cần đánh giá lại ranh giới trước khi triển khai.

## 28. Tình huống B: thay đổi schema catalog mà không phá consumer

### 28.1. Bối cảnh

Catalog đang dùng field owner dạng string. Tổ chức muốn chuyển sang owner reference có team ID, contact, escalation và source. Nhiều plugin, dashboard và automation đang đọc field cũ.

### 28.2. Rủi ro

Đổi trực tiếp owner từ string sang object có thể phá generated clients, filter queries, policy rules và event consumers. Một số consumer có thể không được biết tới hoặc chỉ chạy định kỳ.

### 28.3. Migration

1. Định nghĩa owner reference schema và semantics.
2. Thêm field mới optional, giữ field cũ.
3. Producer ghi cả hai theo mapping nhất quán.
4. Consumer migrate sang field mới.
5. Đo usage field cũ và contract test.
6. Đánh dấu field cũ deprecated, công bố deadline.
7. Chỉ xóa sau khi consumer inventory đạt điều kiện.

### 28.4. Kiểm thử

- Consumer cũ đọc được payload mới.
- Consumer mới xử lý payload cũ.
- Field absent/null có semantics rõ.
- Event replay vẫn tương thích.
- Policy evaluation dùng owner reference đúng.
- Search/filter và dashboard không sai.

### 28.5. Tiêu chí hoàn tất

Không còn consumer production dùng field cũ; schema migration và rollback được kiểm; catalog giữ provenance; owner references được xác minh.

## 29. Tình huống C: plugin có quyền quá rộng

### 29.1. Bối cảnh

Một plugin workflow cần tạo resource trên cloud. Để PoC nhanh, platform cấp cho plugin một cloud admin credential dùng chung. Sau khi plugin được cài, security review phát hiện plugin có thể đọc secrets và sửa resource của team khác.

### 29.2. Phân tích

Vấn đề không chỉ nằm ở plugin code mà ở permission boundary và credential model. Một plugin được ký hoặc phát hành nội bộ vẫn có thể có bug, dependency compromise hoặc bị lạm dụng.

### 29.3. Remediation

- Disable plugin nếu cần containment.
- Revoke shared admin credential và đánh giá hoạt động.
- Tạo workload identity riêng cho plugin.
- Scope theo provider account/project/resource/action.
- Tách read/write và environment permissions.
- Chặn network egress không cần thiết.
- Thêm resource quota và execution timeout.
- Kiểm lại manifest và audit.

### 29.4. Test

- Plugin không thể đọc secret store ngoài scope.
- Plugin không thể sửa resource của team khác.
- Plugin không thể gọi admin API.
- Token/identity có thể revoke độc lập.
- Plugin timeout/crash không làm sập workflow engine.
- Upgrade không tự mở rộng permissions.

## 30. Tình huống D: event contract và consumer bị trễ

### 30.1. Bối cảnh

Workflow phát event DeploymentCompleted để catalog cập nhật service status. Một consumer cũ chỉ hiểu event schema version 1. Một consumer mới đã thêm field environmentGeneration và xử lý event replay.

### 30.2. Rủi ro

Nếu producer đổi schema không có version hoặc consumer không xử lý unknown fields, một deployment có thể thành công nhưng catalog không cập nhật. Nếu event duplicate/out-of-order, consumer có thể ghi đè status mới bằng trạng thái cũ.

### 30.3. Cách xử lý

- Version event schema.
- Thêm field optional và giữ semantics cũ.
- Consumer bỏ qua field không biết khi an toàn.
- Dùng sequence/version để phát hiện event cũ.
- Reconcile catalog với deployment system of record.
- Theo dõi consumer lag và schema validation failures.
- Có replay test với event lịch sử.

### 30.4. Tiêu chí hoàn tất

Consumer cũ và mới xử lý event trong support window; duplicate/out-of-order không gây state regression; catalog có thể reconcile khi bỏ lỡ event.

## 31. Những anti-pattern trong extensibility

| Anti-pattern | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Sửa trực tiếp core cho mỗi integration | Upgrade khó, coupling tăng | Dùng supported extension points |
| Dùng undocumented internal API | Có thể hỏng bất kỳ lúc nào | Contract và support policy |
| Plugin chạy với admin credential | Blast radius lớn | Per-plugin identity, least privilege |
| Plugin in-process không isolation | Một extension làm sập core | Sandbox/process isolation |
| Không có plugin owner | Extension orphaned | Ownership và support metadata |
| Marketplace không kiểm provenance | Supply chain risk | Signing, scanning và review |
| API không version | Consumer hỏng khi release | Versioning/deprecation policy |
| Thêm required field trực tiếp | Breaking schema change | Expand-and-contract |
| Event chứa toàn bộ entity/secret | Coupling và data exposure | Payload tối thiểu, references |
| Consumer giả định event exactly-once | Duplicate side effects | Idempotent consumer |
| Catalog tự ghi đè source of truth | Data drift/conflict | Data ownership và provenance |
| Dùng display name làm ID | Rename/collision | Immutable IDs và namespace |
| Retry vô hạn khi provider lỗi | Queue saturation | Backoff, limits và circuit breaker |
| Không test rollback | Upgrade có thể gây outage | Compatibility và rollback tests |
| Extensibility không gắn use case | Complexity không tạo giá trị | Prioritize theo journey/outcome |

## 32. Worksheet đánh giá API, plugin và data contract

### 32.1. API assessment

~~~yaml
api_assessment:
  api_name: platform-service-api
  owner: platform-api-team
  version: v1
  consumers:
    - developer-cli
    - service-catalog-plugin
  auth:
    model: oidc
    scopes: service.create,service.read
  lifecycle:
    async_operations: true
    idempotency: true
    cancellation: defined
  compatibility:
    policy: documented
    deprecation_window: to_be_agreed
  evidence:
    - openapi-validation
    - consumer-contract-tests
    - authorization-negative-tests
~~~

### 32.2. Plugin assessment

~~~yaml
plugin_assessment:
  plugin_id: database-provisioner
  owner: platform-database-team
  version: 2.1.0
  extension_point: workflow-step
  runtime: isolated-container
  permissions:
    - database.request.create
    - database.request.read
  network_egress:
    - database-control-api.internal
  lifecycle:
    upgrade: canary
    rollback: supported
    emergency_disable: supported
  evidence:
    - artifact-signature
    - dependency-scan
    - sandbox-test
    - permission-negative-test
~~~

### 32.3. Data contract assessment

~~~yaml
data_contract:
  name: platform.service.created
  version: 1.2
  producer: service-provisioner
  consumers:
    - catalog-projector
    - analytics-pipeline
  schema:
    required:
      - eventId
      - eventType
      - occurredAt
      - serviceId
    optional:
      - owner
      - environment
  delivery:
    guarantee: at_least_once
    ordering: per_service
    replay: supported
  compatibility:
    backward: tested
    forward: consumer_must_ignore_unknown_optional_fields
~~~

Các mẫu là worksheet minh họa. Cần thay bằng schema, permission và lifecycle thực của platform.

### 32.4. Cách dùng worksheet

1. Chọn một use case extension cụ thể.
2. Xác định API caller, plugin runtime và data consumers.
3. Ghi owner, permission, data classification và lifecycle.
4. Xác định versioning/compatibility rules.
5. Viết positive và negative acceptance tests.
6. Chạy PoC trong environment đại diện.
7. Ghi gap, risk, maintenance cost và decision.

## 33. Câu hỏi tự kiểm tra

1. Extensibility khác configurability và customization như thế nào?
2. Vì sao có SDK chưa đủ chứng minh API trưởng thành?
3. Những lifecycle actions nào nên có trong platform API?
4. API versioning và SDK semantic versioning khác nhau thế nào?
5. Vì sao thêm field optional vẫn có thể phá consumer?
6. Confused deputy có thể xuất hiện trong self-service API ra sao?
7. Vì sao async operation cần state resource và idempotency?
8. Plugin in-process và isolated plugin khác nhau về risk nào?
9. Plugin manifest nên khai báo những thông tin gì?
10. Vì sao plugin cần owner và emergency disable?
11. Artifact signature chứng minh điều gì và không chứng minh điều gì?
12. Data contract khác JSON schema như thế nào?
13. Entity contract khác event contract ra sao?
14. Source of truth và data provenance giúp tránh catalog drift thế nào?
15. Absent, null và unknown khác nhau thế nào?
16. At-least-once delivery ảnh hưởng consumer ra sao?
17. Consumer-driven contract testing giúp ai?
18. Expand-and-contract migration hoạt động thế nào?
19. Vì sao plugin và connector cần compatibility matrix?
20. PoC nào chứng minh extensibility thực sự mà không fork core?

## 34. Checklist nghiệm thu extensibility

### 34.1. API

- [ ] API coverage đáp ứng lifecycle actions của journey.
- [ ] Resource model, naming và error semantics nhất quán.
- [ ] OpenAPI/schema và examples được duy trì.
- [ ] Authentication/authorization được enforce server-side.
- [ ] Idempotency, async operations và cancellation có semantics rõ.
- [ ] Versioning, deprecation và migration policy được công bố.
- [ ] Rate limits, audit và observability có owner.
- [ ] SDK/CLI phản ánh đúng contract và security behavior.

### 34.2. Plugin

- [ ] Extension points được hỗ trợ và version hóa.
- [ ] Plugin có manifest, owner và compatibility matrix.
- [ ] Runtime isolation/sandbox phù hợp risk.
- [ ] Permission và network egress theo least privilege.
- [ ] Secrets không nằm trong manifest/logs.
- [ ] Artifact provenance/signature/dependency scan được kiểm.
- [ ] Install/upgrade/rollback/disable được test.
- [ ] Có emergency disable và credential revoke.
- [ ] Có support/on-call và deprecation lifecycle.

### 34.3. Data contracts

- [ ] Schema, semantics và field ownership rõ.
- [ ] Identifier/reference không phụ thuộc display name.
- [ ] Source of truth và provenance được xác định.
- [ ] Optional/null/unknown/stale semantics được định nghĩa.
- [ ] API/event/schema versions được quản lý.
- [ ] Backward/forward compatibility có test.
- [ ] Event duplicate/order/replay được xử lý.
- [ ] Data classification, retention và deletion được quy định.
- [ ] Producer/consumer owners và change notification rõ.

### 34.4. Operability và governance

- [ ] Extension có metrics/logs/traces an toàn.
- [ ] Failure isolation, quotas và circuit breaker được kiểm.
- [ ] Contract tests chạy trong CI.
- [ ] Registry/allowlist và approval theo risk.
- [ ] API/plugin/schema có owner và lifecycle.
- [ ] Breaking changes có migration plan.
- [ ] TCO/maintenance burden được ước lượng.
- [ ] PoC chứng minh use case thật, có failure tests.

## 35. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, khả năng mở rộng cần được đánh giá qua ba hợp đồng liên kết: API cho phép gọi capability có kiểm soát; plugin cho phép bổ sung hành vi trong ranh giới runtime và permission rõ; data contract cho phép producer/consumer tiến hóa độc lập mà vẫn tương thích. Số lượng endpoint, plugin hoặc connector không đủ để chứng minh extensibility.

Một platform có thể mở rộng bền vững khi API được version hóa và bảo vệ, plugin có sandbox/provenance/owner/lifecycle, data schema có source of truth và compatibility tests, còn integration có retry, reconciliation và observability. PoC cần thêm một extension thật, thử upgrade/rollback, kiểm negative permissions và replay dữ liệu cũ. Nếu mọi thay đổi đều cần sửa core hoặc dùng internal API không được hỗ trợ, đó là dấu hiệu coupling và maintenance risk.

**Chọn giải pháp có extension boundary được hỗ trợ, hợp đồng rõ và khả năng vận hành đã kiểm chứng; chỉ mở rộng khi use case tạo giá trị đủ lớn để biện minh cho complexity và trách nhiệm bảo trì.**
