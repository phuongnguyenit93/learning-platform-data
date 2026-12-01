# Chuẩn hóa chủ sở hữu, nhãn và metadata phục vụ quản trị

## 1. Vì sao ownership và metadata là nền móng của IDP?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Để nền tảng hoạt động an toàn ở quy mô nhiều nhóm, mỗi service, database, namespace, queue, bucket, deployment và operation phải có thông tin đủ tin cậy để trả lời:

- Tài nguyên thuộc organization/product/team nào?
- Service nào đang sử dụng và ai chịu trách nhiệm vận hành?
- Ai có quyền tạo, sửa, xóa hoặc chuyển giao?
- Tài nguyên chạy ở environment và data classification nào?
- Chi phí phải phân bổ cho cost center nào?
- Resource được tạo từ template, operation, repository và policy version nào?
- Khi resource vi phạm policy hoặc không còn owner, ai nhận cảnh báo và xử lý?

Nếu thiếu ownership và metadata chuẩn, IDP khó kiểm soát quota đa nhóm, chargeback/showback, bảo mật, compliance, cleanup và incident response. Một database không có owner có thể tiếp tục tính phí mà không ai nhận trách nhiệm; một Kubernetes namespace gắn nhãn sai có thể bị cấp quyền nhầm; một bucket thiếu data classification có thể không được áp retention hoặc residency policy.

Bài **“Chuẩn hóa chủ sở hữu, nhãn và metadata phục vụ quản trị”** thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học xem metadata như một hợp đồng dữ liệu có nguồn, schema, lifecycle và enforcement. Labels hữu ích khi được chuẩn hóa, nhưng bản thân một chuỗi label do client tự khai không chứng minh quyền sở hữu.

Sau bài học, người đọc có thể:

1. Phân biệt owner, maintainer, consumer, cost owner, data owner và technical contact.
2. Thiết kế mô hình identity cho organization, product, team, service, environment và resource.
3. Xác định nguồn dữ liệu có thẩm quyền và quy tắc đồng bộ metadata.
4. Chuẩn hóa required labels, annotations, taxonomy, naming và schema version.
5. Áp dụng validation ở catalog, API, workflow, IaC, Kubernetes admission và provider.
6. Quản lý ownership transfer, service retirement, orphan resources và metadata drift.
7. Dùng metadata cho RBAC/ABAC, quota, cost allocation, security, compliance và incident response.
8. Kiểm thử spoofing, stale owner, thiếu labels, sai taxonomy và cross-tenant access.

> **Nguyên tắc:** Ownership là quan hệ có thẩm quyền trong registry; labels và metadata là cách biểu diễn quan hệ đó tới các hệ thống khác. Không để client tự khai một nhãn rồi biến nó thành bằng chứng quyền sở hữu.

## 2. Phân biệt identity, ownership, labels và metadata

Những thuật ngữ này liên quan nhưng không thể thay thế cho nhau.

| Khái niệm | Ý nghĩa | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| Identity | Định danh ổn định của một thực thể | service ID, team ID, resource logical ID | Tham chiếu không mơ hồ |
| Ownership | Quan hệ trách nhiệm và quyền quản trị | service thuộc team checkout-backend | Xác định ai chịu trách nhiệm |
| Label | Thuộc tính phân loại có cấu trúc, thường dùng để lọc/chọn | environment=staging | Query, policy selector, cost allocation |
| Annotation | Metadata bổ sung, thường là mô tả hoặc reference | catalog URL, runbook reference | Hỗ trợ người vận hành |
| Metadata | Tập thuộc tính mô tả và quản trị thực thể | owner, tier, data class, createdBy | Ra quyết định và truy vết |
| Provenance | Nguồn và lịch sử tạo ra giá trị | owner từ service registry version 12 | Chứng minh giá trị đến từ đâu |
| Attestation | Bằng chứng đã được một authority xác nhận | deployment artifact được CI ký | Xác minh claims cụ thể |
| Tag | Cơ chế gắn metadata của một provider/tool | cloud resource tags | Tích hợp và phân bổ |

### 2.1. Label không phải identity

Label environment=production mô tả một thuộc tính. Nó không định danh duy nhất resource. Hai database có thể cùng environment, cùng service nhưng khác region và provider account. Dùng logical resource ID hoặc provider external ID để phân biệt.

### 2.2. Label không tự chứng minh ownership

Một request có thể gửi teamId=team-checkout-backend, nhưng backend phải kiểm tra actor có quyền tạo resource cho team đó và service có thực sự thuộc team đó hay không. Nếu chỉ tin label, một developer có thể gắn resource của mình vào cost center hoặc tenant khác để né quota hoặc làm sai báo cáo.

### 2.3. Metadata có thể có độ tin cậy khác nhau

Ví dụ:

- tenantId từ identity/resource registry: authoritative.
- ownerTeamId được suy ra từ service catalog: authoritative nếu catalog có governance phù hợp.
- description do developer nhập: user-provided.
- costCenterId từ finance directory: authoritative.
- dataClassification do data owner xác nhận: governed.
- observedRegion từ cloud provider: observed fact.
- complianceStatus từ policy evaluator: derived evidence.

Cần lưu cả **giá trị và nguồn**, không gộp tất cả thành một object không phân biệt.

## 3. Mô hình thực thể và quan hệ ownership

Một IDP đa nhóm thường có cây tổ chức và đồ thị tài nguyên, không chỉ một hierarchy đơn giản.

### 3.1. Các thực thể chính

| Thực thể | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Organization | Phạm vi quản trị cao nhất | northstar-retail |
| Product tenant | Đơn vị sản phẩm và quota/cost | checkout |
| Team | Nhóm chịu trách nhiệm phát triển/vận hành | checkout-backend |
| Service | Dịch vụ phần mềm có lifecycle | checkout-api |
| Component | Thành phần hoặc capability con | checkout-api-worker |
| Environment | Phạm vi triển khai | dev, staging, production |
| Resource | Hạ tầng hoặc tài nguyên được cấp | managed PostgreSQL instance |
| Repository | Nguồn mã và cấu hình | checkout-api repository |
| Workload identity | Principal máy được cấp quyền | CI deploy identity |
| Cost center | Đơn vị phân bổ chi phí | cc-checkout |
| Data asset | Dataset hoặc dữ liệu có owner/classification | checkout-orders |
| Operation | Yêu cầu tạo/thay đổi resource | op-710 |

### 3.2. Một service có thể có nhiều quan hệ

Service có thể có:
- Một owning team chính.
- Một hoặc nhiều supporting teams.
- Một product tenant.
- Một cost center mặc định.
- Một data owner cho dữ liệu nhạy cảm.
- Một on-call group.
- Nhiều repositories và runtime resources.
- Nhiều consumers/dependencies.

Không nên ép mọi trách nhiệm vào một trường owner. Ví dụ platform team có thể vận hành shared Kafka cluster, còn checkout là consumer owner của topic checkout-orders. Hai quan hệ này khác nhau.

### 3.3. Mô hình quan hệ minh họa

~~~mermaid
flowchart TD
    Org["Organization: northstar-retail"] --> ProductA["Product tenant: checkout"]
    Org --> ProductB["Product tenant: fulfillment"]
    ProductA --> TeamA["Owning team: checkout-backend"]
    ProductA --> ServiceA["Service: checkout-api"]
    TeamA --> ServiceA
    ServiceA --> Env["Environment: staging / production"]
    Env --> Resource["Managed PostgreSQL resource"]
    Resource --> Provider["Cloud account / region / external ID"]
    ServiceA --> Repo["Repository"]
    ServiceA --> Cost["Cost center"]
    Resource --> DataOwner["Data owner / classification"]
~~~

Sơ đồ chỉ minh họa một nhánh. Trong thực tế, service, team, repository, cost center và resource có thể có quan hệ nhiều-nhiều, với effective dates và delegation.

### 3.4. Ownership không phải quan hệ cha-con duy nhất

Một resource có thể được platform team sở hữu về mặt infrastructure nhưng được product team sử dụng. Cần phân biệt **platform owner**, **service consumer** và **data owner**. Ví dụ shared observability backend thuộc platform team; checkout có quyền ghi telemetry và chịu trách nhiệm về chất lượng labels của service mình.

## 4. Các vai trò ownership cần phân biệt

Một trường owner duy nhất thường không đủ cho vận hành thực tế.

| Vai trò | Trách nhiệm | Quyền thường gặp |
| --- | --- | --- |
| Accountable owner | Chịu trách nhiệm cuối cùng cho resource/service | Nhận escalation, xác nhận lifecycle |
| Owning team | Team vận hành và xử lý thay đổi thường ngày | Deploy/configure trong scope |
| Service maintainer | Người duy trì code/config | Sửa repository, template inputs |
| Technical contact | Người nhận thông báo kỹ thuật | Nhận alerts và support requests |
| On-call group | Nhóm phản ứng sự cố | Incident actions theo runbook |
| Product owner | Chịu trách nhiệm mục tiêu sản phẩm | Ưu tiên capacity/cost theo governance |
| Cost owner | Xác nhận phân bổ và ngân sách | Duyệt chi phí theo authority |
| Data owner | Phân loại và quản trị dữ liệu | Quyết định classification/retention |
| Platform owner | Chịu trách nhiệm shared capability | Quản lý cluster/registry/controller |
| Security owner | Quản trị yêu cầu bảo mật | Review và phê duyệt trong scope |

### 4.1. Trách nhiệm phải có người thay thế

Nếu một team bị giải thể hoặc owner nghỉ việc, service không thể mất ownership. Cần group-based ownership, backup contact và quy trình transfer. Tránh gắn accountable owner chỉ bằng email cá nhân.

### 4.2. Owner không tự có mọi quyền

Một owner có thể chịu trách nhiệm xử lý resource nhưng không được đọc mọi secret, thay policy organization hoặc xóa dữ liệu đang chịu retention. **Responsibility, authorization và data access là ba trục riêng.**

### 4.3. RACI cho metadata lifecycle

| Hoạt động | Accountable | Responsible | Consulted |
| --- | --- | --- | --- |
| Tạo service ownership | Product owner | Team maintainer | Platform |
| Đổi owning team | Product authority | Service registry operator | Security/finance |
| Xác nhận data classification | Data owner | Data steward | Security/legal |
| Cập nhật cost center | Finance/product authority | Registry integration | Team owner |
| Áp required provider tags | Platform owner | Provisioning adapter | Finance/security |
| Xử lý orphan resource | Resource governance owner | Platform operations | Product/data owner |
| Đóng service | Product owner | Owning team | Consumers/platform |

RACI cần được điều chỉnh theo governance thực tế. Không để một integration account vừa tự tạo metadata vừa tự phê duyệt thay đổi nhạy cảm.

## 5. Source of truth: trường nào lấy từ hệ thống nào?

Một lỗi phổ biến là để portal, Git, CMDB, HR directory, finance system và cloud tags cùng chỉnh một trường owner. Khi dữ liệu xung đột, hệ thống không biết tin nguồn nào.

### 5.1. Chọn authority theo domain

| Thuộc tính | Nguồn có thẩm quyền gợi ý | Các nguồn tiêu thụ |
| --- | --- | --- |
| organizationId | Organization directory | IDP, cloud mapping |
| productTenantId | Product/tenant registry | Catalog, quota, policy |
| teamId và team membership | Identity/team directory | Catalog, AuthZ, on-call |
| serviceId và lifecycle | Service catalog/registry | Portal, deployment, inventory |
| repository binding | Source control integration/registry | CI, GitOps, catalog |
| environment | Environment registry/deployment target | Policy, provider adapter |
| costCenterId | Finance directory | Billing, showback |
| dataClassification | Governed data catalog/data owner | Security policy, storage |
| provider account/region | Cloud account registry | Provisioning, inventory |
| externalResourceId | Provider response/inventory | Resource registry |
| operational health | Monitoring/health evaluator | Portal, incident system |
| compliance status | Policy evaluator với evidence | Governance dashboard |
| description/docs URL | Service owner, có validation | Catalog/search |

Đây là phân công mẫu; tổ chức cần chọn đúng hệ thống đang giữ thẩm quyền. **Không suy ra một nguồn thực tế chỉ từ tên field.**

### 5.2. Một field chỉ có một authority chính

Có thể có nhiều bản sao và projection, nhưng chỉ một nguồn được quyền ghi chuẩn cho mỗi field. Ví dụ:
- Team directory sở hữu membership.
- Service catalog sở hữu owningTeamId của service.
- Finance registry sở hữu costCenterId.
- Cloud provider sở hữu external ID và observed state.

Nếu finance cần thay cost center, update tại finance authority rồi đồng bộ xuống catalog/provider. Không để developer sửa tag cloud rồi hệ thống coi đó là finance approval.

### 5.3. Derived metadata phải lưu lineage

Ví dụ environment được suy ra từ deployment target; risk tier được tính từ data classification và exposure; cost allocation được tính từ tags và billing rules. Cần lưu:
- Input/source references.
- Transformation/rule version.
- EvaluatedAt.
- Confidence/freshness.
- Owner của logic derivation.

Nếu input thay đổi, derived field phải được recompute hoặc đánh dấu stale.

### 5.4. Không dùng cache làm authority

Catalog projection hoặc cache identity giúp đọc nhanh, nhưng quyền thay đổi resource cần kiểm tra authority hiện hành hoặc cơ chế cache freshness được quy định. Nếu team membership bị thu hồi, cache cũ không nên giữ quyền mãi.

## 6. Identity và naming: định danh ổn định qua lifecycle

Một tên hiển thị dễ đổi, nhưng resource cần định danh ổn định để liên kết với audit, cost và provider inventory.

### 6.1. Stable IDs và display names

- serviceId: ổn định, không đổi khi service rename.
- teamId: ID từ team directory, không dựa trên tên hiển thị.
- tenantId: ID registry, không dùng slug tự khai làm authority.
- resourceLogicalId: ID do IDP cấp và giữ qua lifecycle.
- providerExternalId: ID provider, có thể thay khi recreate/migrate.
- displayName: tên thân thiện, có thể đổi.
- slug: dùng trong URL/labels, cần uniqueness và normalization.

### 6.2. Naming conventions

Một naming standard nên quy định:
- Character set, casing và delimiter.
- Maximum length theo provider.
- Prefix/suffix cho environment/region khi cần.
- Reserved words.
- Uniqueness scope.
- Rename semantics.
- Collision handling.
- Cách ánh xạ display name sang provider resource name.

Không nhét toàn bộ metadata vào resource name. Tên như checkout-backend-prod-eu-west-postgres-01 vừa dài, khó đổi và dễ vượt provider limits.

### 6.3. Không dùng email làm owner ID chính

Email có thể đổi, người có thể rời công ty, alias có thể được tái sử dụng. Dùng stable principal/group ID, sau đó resolve email/display name để hiển thị.

### 6.4. Rename không phải transfer

Đổi display name của team không có nghĩa resource chuyển owner. Chuyển service từ team A sang team B là một workflow có thẩm quyền, audit và cập nhật quan hệ rõ ràng.

## 7. Metadata schema: định nghĩa contract trước khi gắn labels

Metadata cần schema version, types, requiredness, allowed values, source và validation rules.

### 7.1. Schema minh họa

~~~yaml
apiVersion: platform.example/v1
kind: ResourceMetadataSchema
metadata:
  name: platform-resource-metadata
spec:
  required:
    - organizationId
    - tenantId
    - serviceId
    - ownerTeamId
    - environment
    - resourceClass
    - costCenterId
  fields:
    organizationId:
      type: string
      source: organization-registry
      immutable: true
    tenantId:
      type: string
      source: tenant-registry
      immutable: true
    serviceId:
      type: string
      source: service-catalog
    ownerTeamId:
      type: string
      source: service-catalog
    environment:
      type: enum
      values: [development, staging, production]
      source: deployment-target
    resourceClass:
      type: string
      source: capability-catalog
    costCenterId:
      type: string
      source: finance-registry
    dataClassification:
      type: enum
      values: [public, internal, confidential, restricted]
      source: data-governance
    schemaVersion:
      type: string
      source: platform
~~~

Đây là schema minh họa, không phải cú pháp chuẩn của một công cụ cụ thể. Schema production cần quy định nullability, defaulting, compatibility, enum evolution, deprecation và validation behavior.

### 7.2. Required, optional, derived và immutable

| Field class | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Required | Phải có trước khi tạo resource | tenantId, serviceId |
| Optional | Có thể bổ sung sau | description, documentation URL |
| Derived | Tính từ authority/policy | environment từ target |
| Immutable | Không đổi qua update thông thường | organizationId |
| Mutable by owner | Owner có thể cập nhật trong scope | description, support URL |
| Governed | Thay đổi cần authority/review | ownerTeamId, dataClassification |
| Observed | Được provider/observer xác nhận | providerRegion, lastSeenAt |
| System-managed | Chỉ platform ghi | resourceLogicalId, complianceStatus |

Đừng dùng một boolean editable duy nhất. Cần field-level write authority và transition semantics.

### 7.3. Schema versioning

- Có schemaVersion cho resource metadata.
- Thêm field optional thường tương thích hơn đổi semantics field hiện tại.
- Không tái sử dụng field cũ với nghĩa mới.
- Deprecate trước khi remove.
- Có migration/backfill cho resource cũ.
- Validate cả catalog và provider mapping.
- Test old/new clients trong thời gian rollout.

### 7.4. Metadata contract cho service khác resource

Service metadata mô tả ownership, lifecycle, docs, dependencies và tier. Resource metadata mô tả provider object, environment, region, capacity và resource class. Không ép hai loại vào cùng một schema nếu lifecycle và authority khác nhau.

## 8. Taxonomy của labels và annotations

Labels cần hữu ích, ổn định và có giới hạn. Nếu mỗi team tự tạo key/value tùy ý, catalog và policy selector sẽ trở nên khó quản trị.

### 8.1. Nhóm labels khuyến nghị

| Nhóm | Key ví dụ | Dùng cho |
| --- | --- | --- |
| Identity | organization-id, tenant-id, service-id | Liên kết registry |
| Ownership | owner-team-id, cost-center-id | Trách nhiệm và billing |
| Environment | environment, region, deployment-stage | Policy và inventory |
| Classification | data-classification, criticality, exposure | Security/compliance |
| Resource | resource-class, capability-id, tier | Quota và operations |
| Lifecycle | lifecycle-state, expires-at, managed-by | Cleanup/reconciliation |
| Provenance | created-by-operation, template-version | Audit và support |
| Governance | policy-bundle-version, schema-version | Decision evidence |

Tên keys phải tuân theo platform taxonomy và giới hạn của provider/Kubernetes. Ví dụ ở đây dùng dấu gạch nối để dễ đọc; khi ánh xạ sang Kubernetes labels cần tuân theo syntax và length rules tương ứng.

### 8.2. Labels và annotations khác nhau thế nào?

- **Labels:** giá trị ngắn, có schema, dùng selector/query/index và policy.
- **Annotations:** mô tả dài hơn hoặc reference, không nhất thiết dùng làm selector.
- **Registry fields:** dữ liệu authoritative, có ownership và lifecycle rõ.
- **Audit events:** lịch sử thay đổi; không thay bằng cách ghi đè label.

Không đưa rationale dài, raw ticket content, email cá nhân hoặc secrets vào labels.

### 8.3. Cardinality và sensitive values

Tránh labels có giá trị thay đổi liên tục như request ID, commit SHA trên mọi resource nếu chúng tạo cardinality lớn trong metrics. Dùng annotations hoặc audit references khi phù hợp.

Không đưa:
- Access tokens, secret names nhạy cảm hoặc credential.
- Customer identifiers hoặc PII không cần thiết.
- Raw email/user data nếu group ID đủ.
- Nội dung ticket hoặc incident nhạy cảm.
- Free-form values có thể chứa dữ liệu không được phép.

### 8.4. Controlled vocabularies

Các giá trị như environment, dataClassification, criticality, lifecycleState cần enum/taxonomy được quản trị. Không để staging, stage, stg, preprod và nonprod mang nghĩa chồng lấn mà không có mapping.

## 9. Required labels và provider mapping

Một resource chỉ được xem là managed nếu các metadata bắt buộc được áp và xác minh tại điểm tạo.

### 9.1. Required labels mẫu

~~~yaml
platform.example/organization-id: org-northstar
platform.example/tenant-id: tnt-checkout
platform.example/service-id: checkout-api
platform.example/owner-team-id: team-checkout-backend
platform.example/environment: staging
platform.example/resource-class: managed-postgres
platform.example/cost-center-id: cc-checkout
platform.example/data-classification: confidential
platform.example/managed-by: internal-developer-platform
platform.example/schema-version: v1
~~~

Các key trên chỉ minh họa taxonomy. Cần xác minh provider có giới hạn key/value, reserved tags hoặc naming convention riêng.

### 9.2. Provider mapping

Một resource model chuẩn có thể ánh xạ sang:
- Kubernetes labels/annotations.
- AWS/Azure/GCP resource tags/labels.
- Terraform/Pulumi state metadata.
- Service catalog entity relations.
- Database resource tags hoặc registry mapping.
- CMDB/inventory attributes.
- Billing export labels.

Mapping không phải lúc nào cũng 1:1. Nếu provider giới hạn tag length hoặc số lượng tags, lưu authoritative metadata trong registry và dùng external ID để nối. Không bỏ required fields âm thầm; đánh dấu resource chưa managed/compliant và tạo remediation.

### 9.3. Gắn labels trước khi cấp quyền sử dụng

Nếu resource được tạo trước rồi mới thêm owner tags, có một cửa sổ mà cost, access policy hoặc cleanup không thể xác định đúng. Ưu tiên tạo resource với tags trong request nếu provider hỗ trợ; nếu không, giữ resource ở trạng thái pending/quarantine cho tới khi metadata được xác minh.

### 9.4. Không cho tenant ghi đè reserved labels

Tenant có thể thêm custom labels trong namespace được phép, nhưng không được thay organizationId, tenantId, ownerTeamId, environment hoặc costCenterId authoritative. API phải phân biệt system-owned fields và user-owned fields.

## 10. Provenance: biết metadata đến từ đâu

Metadata có thể được nhập, suy ra, quan sát hoặc xác nhận. Khi hai nguồn bất đồng, provenance giúp quyết định giá trị nào có thẩm quyền.

### 10.1. Mô hình provenance

~~~json
{
  "field": "ownerTeamId",
  "value": "team-checkout-backend",
  "sourceSystem": "service-catalog",
  "sourceRecordId": "service/checkout-api",
  "sourceVersion": "42",
  "assertedBy": "catalog-controller",
  "verifiedAt": "2026-12-01T09:30:00Z",
  "confidence": "authoritative",
  "schemaVersion": "v1"
}
~~~

Một giá trị user-provided có thể có confidence khác. Không dùng confidence như một quyền; source authority vẫn là điều quyết định.

### 10.2. Field-level provenance

Không chỉ một provenance cho toàn resource. Owner team có thể đến từ catalog; region từ provider; data classification từ data catalog; lastObservedAt từ scanner. Mỗi field cần nguồn và freshness riêng.

### 10.3. Conflict resolution

Nếu provider tag nói tenant=checkout nhưng registry nói fulfillment:
1. Không tự chọn giá trị dựa trên timestamp mới nhất.
2. Xác định authority của field.
3. Kiểm tra resource binding và operation tạo gần nhất.
4. Tạm đánh dấu ownership conflict/untrusted.
5. Hạn chế destructive actions hoặc cross-tenant access.
6. Mở reconciliation task cho owner/platform.
7. Ghi audit và sửa nguồn có thẩm quyền.

### 10.4. Metadata observed khác metadata desired

Desired ownerTeamId có thể là team mới sau transfer, trong khi provider tag vẫn là team cũ. Cần biểu diễn desired, observed và reconciliation status riêng. Không ghi đè observed thành desired chỉ để dashboard xanh.

## 11. API contract: server resolve ownership, client chỉ đề xuất

Portal/CLI/CI có thể gửi serviceId, profile và một số custom labels. Backend phải resolve authoritative context.

### 11.1. Request mẫu

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-db-staging-v4
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-medium",
  "customLabels": {
    "team-purpose": "load-test",
    "migration-batch": "2026-q4"
  }
}
~~~

Backend:
- Xác minh caller có quyền với tenant và service.
- Resolve owning team, cost center, environment và classification từ authority.
- Kiểm tra custom labels nằm trong namespace và schema cho phép.
- Sinh resourceLogicalId và provenance.
- Tạo effective metadata object.
- Validate policy/quota trước side effect.
- Gắn labels qua provider adapter và xác minh sau create.

### 11.2. Không tin những field nhạy cảm từ request

Nếu caller gửi tenantId khác tenant trong URL, ownerTeamId hoặc costCenterId giả, backend phải bỏ qua hoặc từ chối theo contract; không dùng giá trị đó làm authority. Có thể trả effective metadata preview cho user thấy các giá trị được resolve.

### 11.3. Response và provenance

~~~json
{
  "operationId": "op-710",
  "status": "QUEUED",
  "effectiveMetadata": {
    "tenantId": {
      "value": "tnt-checkout",
      "source": "tenant-registry"
    },
    "serviceId": {
      "value": "checkout/checkout-api",
      "source": "service-catalog"
    },
    "ownerTeamId": {
      "value": "team-checkout-backend",
      "source": "service-catalog"
    },
    "costCenterId": {
      "value": "cc-checkout",
      "source": "finance-registry"
    },
    "environment": {
      "value": "staging",
      "source": "deployment-target"
    }
  }
}
~~~

Đây là response minh họa. Không đưa evidence nhạy cảm hoặc thông tin tenant khác vào payload.

### 11.4. Idempotency và ownership

Idempotency key phải scope theo principal/tenant/action/target. Cùng key nhưng payload metadata khác cần conflict. Nếu owner hoặc target binding thay đổi giữa request và execution, worker phải revalidate trước side effect.

## 12. Admission và enforcement ở nhiều tầng

Metadata chuẩn phải được kiểm tra ở các điểm có thể tạo hoặc thay đổi resource.

~~~mermaid
flowchart TD
    Client["Portal / CLI / CI / GitOps"] --> API["IDP API"]
    API --> Auth["Verify actor, tenant and service grant"]
    Auth --> Resolve["Resolve authoritative metadata"]
    Resolve --> Schema["Schema, taxonomy and required-field validation"]
    Schema --> Policy["Policy / quota / data-classification checks"]
    Policy --> Persist["Persist effective metadata + provenance"]
    Persist --> Worker["Workflow worker"]
    Worker --> Provider["Provider adapter with scoped identity"]
    Provider --> Resource["Cloud / Kubernetes / managed resource"]
    Resource --> Verify["Read back labels and external identity"]
    Verify --> Registry["Inventory and reconciliation"]
    Registry --> Audit["Audit / cost / compliance / ownership views"]
~~~

### 12.1. Các enforcement points

| Điểm | Kiểm tra | Hành vi khi lỗi |
| --- | --- | --- |
| Service catalog | Owner/team/tenant relations, required fields | Không publish service nếu thiếu owner |
| Self-service API | AuthZ, field ownership, schema | Reject invalid/forged metadata |
| Workflow worker | Revalidate owner/target/policy before side effect | Pause/block |
| IaC plan | Required tags, account/region, immutable fields | Không apply plan sai |
| GitOps admission | Namespace/service ownership, reserved labels | Deny manifest |
| Kubernetes admission | Required labels, approved values, namespace binding | Reject object |
| Provider adapter | Tag mapping và provider identity | Stop/reconcile partial create |
| Runtime observer | Desired vs observed metadata | Finding/remediation |

### 12.2. Không coi portal validation là security boundary

Một field read-only trên UI vẫn có thể bị gửi từ CLI hoặc sửa payload. Backend và provider controls phải enforce những field có ý nghĩa bảo mật, ownership hoặc cost.

### 12.3. Unknown fields và custom metadata

Cho phép custom metadata trong namespace được kiểm soát, có schema và size limits. Reject hoặc quarantine unknown reserved keys; không pass-through mọi provider tags tùy ý vì có thể ghi đè field nhạy cảm hoặc làm tăng cardinality.

## 13. Kubernetes labels, annotations và ownership

Kubernetes labels hỗ trợ selector, policy và inventory; annotations phù hợp cho references và metadata ít dùng làm selector.

### 13.1. Manifest mẫu

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-staging
  labels:
    platform.example/tenant-id: tnt-checkout
    platform.example/service-id: checkout-api
    platform.example/owner-team-id: team-checkout-backend
    platform.example/environment: staging
    platform.example/cost-center-id: cc-checkout
    platform.example/managed-by: internal-developer-platform
  annotations:
    platform.example/catalog-ref: "service/checkout/checkout-api"
    platform.example/owner-runbook: "https://internal.example/runbooks/checkout"
    platform.example/metadata-schema-version: "v1"
~~~

URL và values chỉ là minh họa. Trong cluster thật, kiểm soát RBAC để tenant không tự tạo namespace hoặc sửa labels hệ thống trên namespace.

### 13.2. Admission policy

Admission controller có thể:
- Xác minh namespace thuộc tenant/service nào.
- Bắt buộc labels cho workloads và persistent volumes.
- Chặn tenant thay reserved labels.
- Kiểm tra service account và workload identity.
- Kiểm tra resource quotas/limits và data classification.
- Áp policy cho ingress, storage và privileged workload.

### 13.3. Namespace labels không thay ownership registry

Nếu namespace label bị sửa, registry vẫn là nguồn authority. Observer cần phát hiện drift và sửa theo owner. Các controller không được tranh quyền ghi cùng field; xác định field ownership giữa GitOps, platform controller và tenant.

### 13.4. Labels trên child resources

Pod, service, ingress, PVC và workload objects có thể cần labels riêng để query/billing/cleanup. Không giả định labels của namespace tự động kế thừa sang mọi resource/provider. Admission/controller cần propagate có kiểm soát và xác minh.

## 14. Ownership lifecycle: từ tạo đến retirement

Ownership không phải field chỉ điền một lần. Service và resource có thể chuyển team, đổi tenant, đổi cost center, tách/gộp service hoặc ngừng hoạt động.

### 14.1. Lifecycle state gợi ý

- PROPOSED: service/resource chưa được tạo.
- REGISTERED: identity và owner đã được xác minh.
- ACTIVE: đang được sử dụng/vận hành.
- TRANSFER_PENDING: đang chờ chuyển ownership.
- DEPRECATED: không khuyến khích tạo mới, còn consumers.
- RETIRING: đang di chuyển/cleanup.
- RETIRED: không còn hoạt động, giữ metadata/audit.
- ORPHANED: không xác định được owner hoặc owner không còn hợp lệ.
- QUARANTINED: bị hạn chế vì metadata conflict/risk.

Các state cần được map vào lifecycle thực tế của service catalog và provider. Không dùng RETIRED cho resource chỉ vì tag bị thiếu.

### 14.2. Tạo service

1. Xác thực requester và product entitlement.
2. Resolve owning team từ directory/catalog.
3. Kiểm tra owner group đang active và có contact.
4. Resolve cost center và environment defaults.
5. Tạo stable service ID.
6. Ghi repository/deployment relations.
7. Publish catalog entry với provenance.
8. Chỉ cho phép resource provisioning sau khi metadata required hợp lệ.

### 14.3. Transfer ownership

Chuyển owner cần workflow:
- Requester có authority hiện tại hoặc product authority.
- Team nhận xác nhận trách nhiệm.
- Xác minh consumers/dependencies và on-call.
- Cập nhật catalog authority trước hoặc theo transaction/workflow được thiết kế.
- Cập nhật provider tags/permissions và cost allocation.
- Reconcile mọi resources liên quan.
- Lưu effective date và audit.
- Giữ lịch sử owner cũ để truy vết.

Không thay owner tag trên cloud trước khi xác minh team nhận; cũng không cập nhật catalog rồi để resource provider ở tenant cũ vô thời hạn.

### 14.4. Rename, split và merge

- Rename service: giữ service ID, cập nhật display name/slug và aliases.
- Split service: tạo IDs mới, phân bổ resources/dependencies và owner.
- Merge service: xác định surviving ID, redirects và ownership.
- Transfer team: giữ lịch sử, cập nhật access/cost/alerts theo effective date.
- Transfer tenant: cần review cross-tenant data, policy và provider account; không chỉ đổi một label.

### 14.5. Retirement

Trước khi retire:
- Xác minh không còn consumers.
- Xử lý DNS, secrets, service accounts và scheduled jobs.
- Xóa/archival resources theo retention.
- Đóng quota reservations khi provider absence được xác nhận.
- Giữ catalog tombstone và audit.
- Chuyển ownership của shared dependencies nếu vẫn còn sử dụng.

## 15. Orphan resources và metadata drift

Một resource có thể bị orphan khi team bị giải thể, service catalog entry bị xóa, tags thiếu hoặc resource được tạo thủ công ngoài IDP.

### 15.1. Phân biệt trạng thái

| Trạng thái | Nghĩa | Hành động |
| --- | --- | --- |
| Missing metadata | Thiếu required fields | Quarantine/repair theo risk |
| Unknown owner | Không resolve được team/service | Inventory và xác minh |
| Conflicting metadata | Registry và provider tags khác nhau | Dừng destructive actions, reconcile |
| Stale metadata | Owner/labels không cập nhật sau transfer | Refresh từ authority |
| Unmanaged resource | Không có IDP operation/registry binding | Classify và onboard hoặc retire |
| Retired but present | Catalog retired, provider resource còn | Cleanup/retention review |
| Deleted but registered | Provider resource mất, registry còn | Reconcile state và quota |

### 15.2. Reconciliation loop

~~~mermaid
flowchart TD
    Registry["Authoritative service/resource registry"] --> Desired["Desired metadata snapshot"]
    Provider["Cloud / Kubernetes inventory"] --> Observed["Observed labels and external IDs"]
    Desired --> Compare["Compare identity, owner, tags and lifecycle"]
    Observed --> Compare
    Compare --> Result{"Result"}
    Result -->|"Match"| Healthy["Record verifiedAt and provenance"]
    Result -->|"Missing / stale"| Finding["Create metadata finding"]
    Result -->|"Conflict"| Quarantine["Quarantine risky actions"]
    Finding --> Repair["Resolve from authoritative source"]
    Quarantine --> Review["Owner / platform review"]
    Repair --> Apply["Scoped metadata update"]
    Review --> Apply
    Apply --> Verify["Read back and verify"]
    Verify --> Registry
~~~

### 15.3. Không sửa conflict bằng last-write-wins

Một sync job chạy sau có thể ghi đè metadata đúng bằng dữ liệu sai. Conflict cần authority resolution và audit, đặc biệt với tenant, owner, cost center, data classification và environment.

### 15.4. Orphan cleanup an toàn

Không xóa resource chỉ vì owner group không còn tồn tại. Trước cleanup:
- Inventory provider state và external dependencies.
- Kiểm tra data retention, backups và legal holds.
- Xác định cost/criticality.
- Tìm service consumers.
- Escalate tới product/platform governance.
- Có approval cho destructive actions.
- Xác minh provider delete và quota release sau cùng.

## 16. RBAC và ABAC dựa trên metadata

Metadata giúp authorization hiểu resource context, nhưng chỉ nên dùng những field có nguồn tin cậy.

### 16.1. RBAC

RBAC gán quyền theo role:
- Team maintainer có quyền update service thuộc team.
- Product admin quản lý tenant profiles.
- Platform operator quản lý shared infrastructure.
- Security auditor đọc evidence trong scope.
- Finance approver duyệt cost changes.

RBAC đơn giản, nhưng role membership cần được đồng bộ và thu hồi đúng.

### 16.2. ABAC

ABAC quyết định theo attributes của principal, resource và action:

- Principal thuộc team checkout-backend.
- Resource có ownerTeamId checkout-backend.
- Environment là staging.
- Action là update configuration.
- Data classification không vượt authority của principal.

Ví dụ logic:

~~~text
PERMIT nếu:
  principal.active = true
  AND principal.teamIds chứa resource.ownerTeamId
  AND principal.tenantId = resource.tenantId
  AND action nằm trong quyền được cấp
  AND resource.environment != production
  OR production action có approval hợp lệ
~~~

Đây là logic minh họa; cần ngoặc và policy semantics chính xác khi triển khai. Không dùng metadata do client tự gửi làm principal attributes.

### 16.3. Metadata integrity là một phần của authorization

Nếu attacker sửa ownerTeamId thành team của mình, ABAC sai có thể cấp quyền. Vì vậy:
- Reserved fields chỉ authority/platform ghi.
- Verify signature/provenance khi dùng claims từ bên ngoài.
- Check resource binding trong registry.
- Deny khi field critical missing/unknown.
- Audit changes và alert metadata tampering.

### 16.4. Không dùng labels cho secrets hoặc grants

Label can-read-secret=true không cấp quyền đọc secret. Authorization cần policy engine và secret manager grants. Metadata có thể mô tả classification, không thay permission system.

## 17. Data classification, compliance và policy inheritance

Metadata classification quyết định cách lưu, truyền, sao lưu và chia sẻ dữ liệu. Nếu thiếu hoặc sai, policy có thể chọn sai control.

### 17.1. Ví dụ taxonomy

| Classification | Mô tả | Kiểm soát minh họa |
| --- | --- | --- |
| public | Có thể công khai | Integrity và approved publishing |
| internal | Chỉ dùng nội bộ | Authenticated access, retention |
| confidential | Dữ liệu kinh doanh nhạy cảm | Encryption, least privilege, audit |
| restricted | Dữ liệu nhạy cảm nhất | Approved regions, strict access, enhanced monitoring |

Tên và định nghĩa phải được data governance phê duyệt. Không tự suy ra classification chỉ từ tên service hoặc database.

### 17.2. Classification inheritance

Một resource chứa dữ liệu từ nhiều nguồn thường phải áp classification nghiêm ngặt nhất theo rule tổ chức, trừ khi data owner có phương pháp phân loại khác được phê duyệt. Một team không thể gắn label public để hạ yêu cầu của parent dataset restricted.

### 17.3. Policy decisions cần provenance

Nếu policy deny vì dataClassification=restricted, audit cần ghi classification value, source/version và rule. Khi metadata chưa đủ tin cậy, trạng thái phải là unknown và xử lý theo fail-safe phù hợp; không tự mặc định public.

### 17.4. Metadata có thể chứa dữ liệu nhạy cảm

Owner email, ticket URLs, data asset names và dependency descriptions có thể lộ thông tin. Áp access control cho catalog fields và annotations; không công khai toàn bộ metadata cho mọi developer.

## 18. Cost allocation và showback

Một trong những mục tiêu quan trọng của labels là gắn chi phí vào đúng product, team, service và environment.

### 18.1. Cost allocation dimensions

- Organization/product tenant.
- Owning team.
- Service.
- Environment.
- Resource class.
- Cost center.
- Shared platform allocation.
- Usage period và provider account.

### 18.2. Direct và shared cost

Direct cost có thể map trực tiếp từ provider tags/resource IDs. Shared cost như Kubernetes control plane, observability, CI runners hoặc network egress cần allocation model: fixed share, usage-based, reserved capacity hoặc blended rate.

Mô hình phải công khai assumptions. Nếu một team được phân bổ 20% chi phí shared cluster, điều đó không có nghĩa họ sở hữu 20% cluster hoặc được quyền sửa node pool.

### 18.3. Missing tags và unallocated cost

Không âm thầm phân bổ tất cả untagged costs vào một team. Tạo bucket unallocated, inventory resources và owner resolution workflow. Có thể tạm phân bổ theo cost governance đã công bố, nhưng phải đánh dấu estimate và nguồn.

### 18.4. Cost center transfer

Khi service chuyển team/cost center, cần effective date và billing period semantics. Không rewrite lịch sử cost tags rồi làm sai báo cáo kỳ trước. Giữ metadata history và allocation rules theo thời gian.

## 19. Metadata cho quota và capacity governance

Quota cần biết resource thuộc scope nào và resource class nào. Nếu owner/team label sai, tenant có thể né quota hoặc làm quota của team khác tăng bất thường.

### 19.1. Quota keys

- tenantId/teamId/serviceId.
- resourceClass/capability.
- environment.
- region/provider account.
- requested/active/reserved units.
- ownership validity state.
- effective policy version.

### 19.2. Chuyển ownership và quota

Khi resource transfer:
1. Reserve capacity ở tenant nhận.
2. Xác minh policy và entitlement.
3. Cập nhật authoritative owner binding.
4. Cập nhật provider tags/permissions.
5. Reconcile active usage ở tenant cũ và mới.
6. Release quota cũ khi transfer được xác minh.

Không release quota nguồn trước khi target owner và resource binding được commit; nếu không, hai tenant có thể cùng tính hoặc không ai tính.

### 19.3. Shared resources

Một shared cluster thuộc platform team nhưng có consumers checkout và fulfillment. Cost/usage có thể được phân bổ theo consumption, nhưng ownership toàn cluster không đổi theo consumer. Cần metadata riêng cho owner và consumer grants.

## 20. Metadata và service catalog

Service catalog là nơi developer khám phá service, owner, docs, dependencies, lifecycle và golden paths. Catalog tốt cần hiển thị metadata authoritative, không chỉ sao chép README.

### 20.1. Entity relations

Một service entry nên liên kết:
- Owning team và supporting teams.
- Product tenant.
- Repository/repositories.
- API, components và dependencies.
- Environments/deployments.
- Runtime resources.
- Runbooks/on-call.
- Data assets và classification.
- Cost center và service tier.

### 20.2. Catalog ingestion

Có thể ingest từ repository manifests, cloud inventory, Kubernetes, CI/CD và identity directory. Nhưng ingestion chỉ tạo hoặc cập nhật fields mà source được phép sở hữu. Không cho file YAML trong repo tự thay tenant owner nếu catalog policy quy định field đó do product registry sở hữu.

### 20.3. Scorecard và completeness

Service scorecard có thể kiểm tra:
- Có owner team active?
- Có runbook/on-call?
- Có data classification?
- Có cost center?
- Có production environment metadata?
- Có repository/deployment links?
- Có support tier và lifecycle?
- Có required security controls?

Scorecard phải phân biệt missing, stale, unknown và non-compliant. Không coi field rỗng là pass.

### 20.4. Không tạo động lực khai báo giả

Nếu team bị phạt vì thiếu metadata nhưng không có quyền cập nhật nguồn authority, họ có thể nhập dữ liệu giả để scorecard xanh. Cần quy trình correction và quyền yêu cầu thay đổi đúng nguồn.

## 21. Ownership transfer, delegation và access review

Ownership có thể được ủy quyền, nhưng delegation phải có giới hạn.

### 21.1. Delegation model

- Team maintainer có thể cập nhật docs/description.
- Product owner có thể đề xuất transfer owner.
- Directory authority xác nhận team membership.
- Finance authority xác nhận cost center.
- Data owner xác nhận classification.
- Platform operator thực hiện provider tag sync trong phạm vi đã duyệt.

Không cho một delegated role tự cấp thêm quyền hoặc sửa authority của chính mình.

### 21.2. Access review

Theo chu kỳ, rà soát:
- Owners/team members có còn active?
- Service có orphaned?
- Workload identities còn cần không?
- External collaborators có quyền quá rộng?
- Consumer grants có hết hạn?
- Resource có chuyển team mà quyền cũ còn?
- Cost center còn hợp lệ?
- On-call contacts có nhận được alert?

### 21.3. Joiner/mover/leaver

Khi nhân sự chuyển team hoặc rời công ty, membership và individual access phải cập nhật từ identity authority. Service ownership dựa trên group/team nên vẫn tồn tại khi một cá nhân rời đi. Nếu team bị giải thể, cần transfer workflow tới team nhận hoặc platform stewardship.

### 21.4. Ownership dispute

Nếu hai team cùng nhận hoặc cùng từ chối một service:
- Giữ resource ở trạng thái ownership-disputed.
- Escalate tới product/platform governance.
- Không chuyển quyền destructive action cho team tự nhận.
- Bảo đảm on-call tạm thời có người chịu trách nhiệm.
- Lưu decision và effective date khi giải quyết.

## 22. Security và privacy của metadata

Metadata không phải lúc nào cũng vô hại. Nó có thể tiết lộ kiến trúc, tên khách hàng, dữ liệu kinh doanh, vị trí deployment hoặc quan hệ nội bộ.

### 22.1. Data minimization

Chỉ lưu fields cần cho governance. Dùng stable IDs thay email khi có thể. Không lưu raw tokens, secret values, customer identifiers hoặc incident details không cần thiết.

### 22.2. Access tiers

- Public-to-employees: service display name, docs nội bộ, owner group.
- Tenant-scoped: resource IDs, usage/cost chi tiết.
- Restricted: data asset details, security findings, incident evidence.
- System-only: credentials, provider internals, signed attestations.

### 22.3. Metadata injection

Description/annotation có thể chứa markup, URLs hoặc nội dung độc hại. Render escaped, validate schemes, giới hạn length và không thực thi annotation như command. Không lấy owner/runbook URL từ nguồn không tin cậy rồi tự động cấp credential.

### 22.4. Tampering và integrity

- Reserved metadata fields chỉ được service identity phù hợp cập nhật.
- Audit field changes.
- Verify signed source assertions nếu có.
- Detect provider tag drift.
- Protect registry write APIs.
- Hạn chế quyền bulk export.

## 23. Audit và metadata change history

Cần biết ai thay field nào, từ giá trị nào sang giá trị nào, theo authority nào và áp dụng cho resource nào.

### 23.1. Audit event mẫu

~~~json
{
  "eventType": "RESOURCE_OWNER_TRANSFERRED",
  "resourceLogicalId": "tnt-checkout/checkout-api/staging/postgres",
  "previousOwnerTeamId": "team-checkout-backend",
  "newOwnerTeamId": "team-platform-data",
  "requestedBy": "user-741",
  "approvedBy": "user-209",
  "authorityRef": "product-ownership-governance",
  "effectiveAt": "2026-12-05T00:00:00Z",
  "metadataSchemaVersion": "v1",
  "correlationId": "corr-882"
}
~~~

### 23.2. Event history thay vì chỉ current state

Current state giúp query nhanh; event history giải thích lifecycle. Có thể lưu snapshot/version cùng events. Không cần giữ mọi field trong mỗi event nếu reference/version đủ, nhưng phải tái dựng được owner và policy tại thời điểm quyết định.

### 23.3. Audit coverage

Theo dõi:
- Create/update/delete metadata.
- Ownership transfer/delegation.
- Required label enforcement.
- Provider tag changes.
- Registry reconciliation/conflicts.
- Classification changes.
- Cost center changes.
- Orphan resource decisions.
- Access review and exceptions.

Không log secrets hoặc nội dung dữ liệu thật chỉ để chứng minh metadata change.

## 24. API và schema evolution

Metadata contract sẽ thay đổi khi thêm capability, provider hoặc governance requirement. Cần evolution có kế hoạch.

### 24.1. Additive changes

Thêm optional field có schema/version thường ít phá vỡ consumer hơn đổi semantics field hiện tại. Nhưng field mới có thể trở thành required sau một transition period. Cần:
- Publish schema version.
- Update producers/consumers.
- Backfill existing resources.
- Observe missing-field rate.
- Enforce requiredness sau effective date.

### 24.2. Renaming và deprecation

Không đổi key trong một lần nếu nhiều provider/consumer đang đọc. Có thể:
1. Thêm key mới.
2. Dual-write/dual-read trong giai đoạn tương thích.
3. Backfill.
4. Đo adoption.
5. Mark old key deprecated.
6. Stop writing old key.
7. Remove sau khi consumers migrate.

### 24.3. Enum evolution

Thêm enum value có thể làm consumer cũ reject. Publish contract và test unknown enum handling. Với security classification, unknown value nên được xử lý theo fail-safe; không map về public.

### 24.4. Migration jobs

Migration cần:
- Idempotent.
- Bounded batch/concurrency.
- Per-tenant progress.
- Retry/DLQ.
- Dry-run/diff.
- Audit và rollback plan.
- Reconciliation sau migration.

Không chạy một backfill vô hạn làm nghẽn provider APIs hoặc shared catalog.

## 25. Incident response khi metadata sai hoặc thiếu

Một metadata incident có thể ảnh hưởng quyền, chi phí hoặc compliance. Runbook nên phân loại mức độ và giới hạn tác động.

### 25.1. Các trường hợp

- Tenant ID sai: nguy cơ cross-tenant access/quota.
- Owner team sai: alert/permissions đến sai nhóm.
- Cost center sai: billing/reporting lệch.
- Data classification thấp hơn thực tế: controls không đủ.
- Environment sai: staging policy áp vào production.
- Required tags thiếu: inventory/cost không phân bổ được.
- Provider tag drift: ownership conflict.
- Catalog stale: developer thấy owner cũ.

### 25.2. Quy trình xử lý

1. Xác định field, resource, source authority và affected tenants.
2. Đánh giá liệu có access/cost/data impact hay không.
3. Với field bảo mật/ownership critical, hạn chế destructive actions và cross-tenant operations.
4. Kiểm tra operation/audit gần nhất và provider external IDs.
5. Resolve authoritative value từ đúng source.
6. Tạo correction event, không rewrite lịch sử.
7. Apply metadata update qua scoped identity.
8. Read back provider/registry và verify.
9. Reconcile quota, cost, permissions và alerts.
10. Thông báo owner bị ảnh hưởng và ghi post-incident actions.

### 25.3. Không sửa symptom tại provider mà bỏ nguồn

Nếu cloud tag sai do catalog owner mapping sai, chỉ sửa tag thủ công sẽ bị sync job ghi sai trở lại. Sửa authority trước, rồi reconcile projection/provider.

## 26. Metrics và SLO cho metadata governance

| Metric | Ý nghĩa |
| --- | --- |
| Required metadata completeness | Tỷ lệ resources đủ fields bắt buộc |
| Authoritative source freshness | Metadata có được đồng bộ kịp thời? |
| Ownership resolution rate | Bao nhiêu resource resolve được owner |
| Orphan resource count/age | Resource không owner tồn tại bao lâu |
| Conflicting metadata count | Registry/provider mismatch |
| Provider tag compliance | Tỷ lệ resources có tags đúng |
| Ownership transfer lead time | Chuyển giao có gây trì trệ? |
| Metadata correction rate | Producer/source nào tạo lỗi thường xuyên? |
| Unknown classification count | Data asset chưa được phân loại |
| Unallocated cost | Chi phí chưa map đúng owner |
| Access review completion | Owner/team grants có được rà soát? |
| Metadata-related incidents | Tác động bảo mật/vận hành do metadata |
| Schema migration progress | Consumers/resources đã theo version mới |
| False ownership claims | Claims bị từ chối do spoofing |

### 26.1. SLO minh họa

- 99% managed resources có tenant/service/owner metadata hợp lệ.
- 100% production resources có data classification và cost center theo policy.
- Ownership transfer được reconcile tới provider trong thời gian mục tiêu.
- Orphan resources critical được gán interim owner hoặc escalation trong SLA.
- Không có authorization decision dựa trên user-supplied reserved labels.
- Metadata conflicts của security-critical fields được phát hiện và xử lý theo thời hạn.

Các con số là ví dụ; cần chọn theo data quality và khả năng đồng bộ của tổ chức. Không tối ưu completeness bằng cách tự điền giá trị giả.

## 27. Kiểm thử metadata contract và ownership integrity

### 27.1. Schema và taxonomy

1. Thiếu tenantId/serviceId/ownerTeamId → reject trước provisioning.
2. Environment không nằm trong enum → reject.
3. Unknown reserved label → reject hoặc quarantine.
4. Custom label vượt length/size limits → reject.
5. Classification unknown → không map về public.
6. Schema version cũ trong migration window → xử lý theo compatibility contract.
7. Enum mới từ producer → consumer cũ có hành vi xác định.

### 27.2. Authority và authorization

8. Caller giả tenantId khác → deny.
9. Caller giả ownerTeamId → ignore/reject, resolve từ catalog.
10. Caller thay costCenterId → không được dùng làm billing authority.
11. Team member bị revoke nhưng cache cũ → quyền không tồn tại vô thời hạn.
12. Owner group bị deactivated → mark ownership invalid/orphaned.
13. Resource ID của tenant khác → deny.
14. Tenant sửa reserved labels qua Kubernetes API → admission deny.
15. Tenant có custom labels trong namespace được phép → permit.

### 27.3. Lifecycle và reconciliation

16. Ownership transfer → update registry/provider/cost/permissions đúng thứ tự.
17. Transfer giữa tenants → không có khoảng trống cross-tenant access.
18. Rename service → stable service ID được giữ.
19. Retire service còn resource → cleanup/retention workflow.
20. Provider tag drift → finding và correction từ authority.
21. Registry stale → metadata được đánh dấu stale.
22. Orphan resource → không tự xóa nếu chưa có approval/retention check.
23. Provider create timeout → reconcile external resource trước retry.
24. Metadata backfill chạy song song → không vượt provider API quota.

### 27.4. Privacy và audit

25. Catalog user không thuộc tenant không đọc cost/evidence nhạy cảm.
26. Description chứa HTML/script/URL độc hại → render an toàn.
27. Audit ghi actor/source/old/new/effectiveAt.
28. Không có secret/customer data trong labels hoặc logs.
29. Derived metadata có source/version/evaluatedAt.
30. Current state và event history tái dựng nhất quán.

**Acceptance test cần kiểm tra quyền và provider side effects**, không chỉ validate JSON schema.

## 28. Tình huống: resource bị gắn owner và cost center sai

### 28.1. Bối cảnh

Northstar Retail có product tenants **checkout** và **fulfillment**. Team checkout-backend tạo managed PostgreSQL cho checkout-api staging. Một script CI bị lỗi gửi ownerTeamId=team-fulfillment và costCenterId=cc-fulfillment. Provider adapter cũ tin các labels từ payload và tạo DB với tags sai.

Một dashboard cost phân bổ DB sang fulfillment; một workflow cleanup của checkout không nhìn thấy resource trong inventory của team mình; fulfillment nhận alert và tưởng đây là database của họ.

### 28.2. Điều tra

- Resource external ID tồn tại trong provider account staging.
- Operation creator thuộc checkout tenant.
- Service catalog ghi checkout-api thuộc checkout-backend.
- Finance registry map service sang cc-checkout.
- Provider tags lại ghi fulfillment.
- Inventory sync chỉ đọc provider tags nên tạo projection sai.

### 28.3. Xử lý đúng

1. Đánh dấu ownership conflict và chặn destructive actions dựa trên tag sai.
2. Xác minh operation, caller, tenant grant, service binding và provider external ID.
3. Resolve ownerTeamId từ service catalog và costCenterId từ finance authority.
4. Tạo correction event có old/new values và lý do.
5. Update provider tags bằng scoped adapter identity.
6. Re-read provider tags và verify registry mapping.
7. Reconcile cost allocation và quota của checkout/fulfillment.
8. Thông báo hai team, cập nhật alert routing.
9. Sửa API để bỏ qua reserved fields do client tự khai.
10. Thêm test giả mạo owner/cost center và kiểm tra adapter.
11. Backfill các resources được tạo từ cùng pipeline version.
12. Giữ audit history; không rewrite rằng resource “luôn thuộc fulfillment”.

### 28.4. Bài học

- Creator identity không luôn là owner lâu dài, nhưng là evidence quan trọng.
- Provider tags là projection, không phải authority mặc định.
- Cost center và owner team có thể đến từ hai source systems khác nhau.
- Inventory phải liên kết external ID với operation/resource registry.
- Metadata integrity là một phần của authorization và financial governance.

## 29. Bài tập: thiết kế metadata governance cho IDP đa nhóm

**Bối cảnh:** IDP phục vụ ba product tenants checkout, fulfillment và analytics. Các golden paths tạo HTTP API, PostgreSQL, Kafka topics, Kubernetes namespaces và preview environments. Organization yêu cầu mọi resource có tenant/service/owner/environment/cost metadata. Data restricted chỉ được đặt tại approved regions. Team có thể thêm custom labels nhưng không được sửa reserved fields.

### 29.1. Nhiệm vụ

1. Xác định thực thể và stable IDs.
2. Phân biệt accountable owner, owning team, platform owner, data owner và cost owner.
3. Lập bảng source of truth cho tenant, team, service, repository, environment, cost center và classification.
4. Thiết kế schema version với required/optional/derived/immutable fields.
5. Xây label taxonomy và reserved namespace.
6. Xác định label nào dùng selector, field nào là annotation/reference.
7. Thiết kế API resolve effective metadata và provenance.
8. Đặt enforcement ở catalog, API, worker, IaC, Kubernetes admission và provider.
9. Thiết kế ownership transfer và cost allocation effective dates.
10. Thiết kế orphan resource inventory/reconciliation.
11. Xác định RBAC/ABAC rules dùng authoritative metadata.
12. Thiết kế migration từ schema v1 sang v2.
13. Viết tests cho tenant spoofing, owner conflict và stale metadata.
14. Định nghĩa metrics/SLO cho completeness và ownership integrity.
15. Viết runbook khi production data classification bị gắn thấp hơn thực tế.

### 29.2. Gợi ý lời giải

- Organization/tenant/team/service IDs đến từ registry/directory có thẩm quyền.
- Owner team lấy từ service catalog; cost center lấy finance authority; classification lấy data governance.
- Provider tags là projection được verify, không tự trở thành source of truth.
- Required labels được áp trước khi resource được đưa vào trạng thái managed/ready.
- Custom labels chỉ trong namespace cho phép, có size/enum limits.
- Ownership transfer cần team nhận xác nhận và reconcile permissions/cost/provider tags.
- Missing/conflicting critical metadata dẫn đến unknown/quarantine theo risk, không tự gán public hoặc owner mặc định.
- Orphan resources có inventory và human/governance review trước destructive cleanup.
- Schema evolution dùng additive rollout, backfill, compatibility và deprecation.
- Audit giữ lịch sử old/new/source/actor/effective time.

## 30. Game day: giả mạo ownership và xử lý metadata drift

### 30.1. Giả thuyết

“Khi một tenant cố gửi owner/cost labels giả hoặc provider tags bị drift, IDP vẫn resolve metadata từ authority, chặn quyền cross-tenant, sửa projection có audit và không xóa resource hợp lệ.”

### 30.2. Chuẩn bị

- Dùng staging/test tenants checkout và fulfillment.
- Tạo một resource test có external ID và registry binding.
- Dùng CI identities riêng, một identity không có quyền tenant đích.
- Bật audit, inventory reconciliation và cost allocation test.
- Có rollback/correction plan và giới hạn provider calls.

### 30.3. Các bước

1. Tạo service/resource với metadata hợp lệ và xác minh provider tags.
2. Gửi API payload giả tenantId/ownerTeamId/costCenterId.
3. Xác minh backend resolve từ authority hoặc reject.
4. Thử sửa reserved Kubernetes labels bằng tenant service account.
5. Xác minh admission deny.
6. Thay provider owner tag của resource test thành tenant khác.
7. Chạy inventory reconciliation và tạo conflict finding.
8. Kiểm tra destructive actions bị hạn chế khi owner conflict.
9. Sửa authority/projection theo quy trình và read back.
10. Thử ownership transfer hợp lệ giữa hai teams.
11. Xác minh quota, cost, permissions và alert routing sau effective date.
12. Chạy migration schema metadata trên một batch nhỏ và kiểm tra idempotency.
13. Đối chiếu audit events, external IDs, labels và catalog view.
14. Cleanup resource test sau khi retention/ownership đã xác minh.

### 30.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Stable identity | Logical ID nối được catalog và provider external ID |
| Authoritative ownership | Reserved fields không lấy từ client |
| Tenant isolation | Không cross-tenant access/destructive action |
| Label enforcement | Required labels có trước managed/ready |
| Drift detection | Conflict finding có source/observedAt |
| Safe reconciliation | Projection được sửa từ authority, có audit |
| Transfer correctness | Owner/cost/permissions đổi theo effective date |
| Cost allocation | Không gán nhầm tenant |
| Privacy | Metadata nhạy cảm không lộ cross-tenant |
| Audit | Old/new value, actor, source, version và correlation ID |

## 31. Những anti-pattern cần tránh

### 31.1. Một trường owner cho mọi trách nhiệm

Data owner, platform owner và owning team khác nhau. **Mô hình hóa vai trò riêng**.

### 31.2. Tin labels do client gửi

Có thể spoof tenant, owner hoặc cost center. **Resolve reserved fields từ authority**.

### 31.3. Provider tags là source of truth duy nhất

Tag có thể thiếu hoặc bị sửa thủ công. **Liên kết provider external ID với registry**.

### 31.4. Email cá nhân làm owner ID ổn định

Email có thể đổi hoặc tái sử dụng. **Dùng stable team/principal IDs**.

### 31.5. Free-form taxonomy

staging, stage, stg và preprod bị dùng lẫn. **Quản trị enum và schema**.

### 31.6. Nhét mọi metadata vào labels

Cardinality, length và privacy tăng. **Phân biệt labels, annotations, registry fields và audit**.

### 31.7. Không có provenance

Không biết field đến từ ai/hệ thống nào. **Lưu source, version và evaluatedAt**.

### 31.8. Last-write-wins khi conflict

Một sync sai có thể ghi đè owner đúng. **Resolve theo authority và audit**.

### 31.9. Đổi owner bằng một PATCH đơn giản

Quyền, cost và alerts có thể lệch. **Dùng ownership transfer workflow**.

### 31.10. Xóa resource orphan tự động

Có thể mất dữ liệu quan trọng. **Inventory, retention review và approval**.

### 31.11. Thiếu tags nhưng vẫn báo managed

Billing/policy không thể truy vết. **Quarantine hoặc finding đến khi metadata hợp lệ**.

### 31.12. Metadata completeness bằng mọi giá

Team nhập owner giả để scorecard xanh. **Cung cấp correction workflow và kiểm tra authority**.

### 31.13. Metadata nhạy cảm công khai toàn công ty

Có thể lộ kiến trúc/incident/cost. **Field-level access control**.

### 31.14. Schema đổi không có migration

Consumer cũ đọc sai hoặc mất field. **Version, compatibility, backfill và deprecation**.

## 32. Checklist review metadata trước khi publish service/resource

1. Có stable organization, tenant, team, service và resource IDs?
2. Owning team và accountable owner có khác biệt rõ?
3. Platform owner, data owner, cost owner và on-call contact có được xác định?
4. Team/group authority còn active?
5. Source of truth của từng field đã chỉ rõ?
6. Không có field critical do client tự khai làm authority?
7. Required/optional/derived/immutable fields được định nghĩa?
8. Schema version và compatibility rules có?
9. Taxonomy/enum/naming có controlled vocabulary?
10. Reserved label namespace có được bảo vệ?
11. Custom labels có size, type, cardinality và privacy limits?
12. Annotations có được render an toàn?
13. Provider mapping có đầy đủ và được verify?
14. Resource chỉ thành managed/ready sau khi required labels được xác nhận?
15. Provenance có source/version/time?
16. Desired và observed metadata có tách biệt?
17. RBAC/ABAC dùng authoritative attributes?
18. Ownership transfer có workflow và effective date?
19. Cost allocation có actual/forecast/shared-cost semantics?
20. Data classification có data owner xác nhận?
21. Orphan/conflicting resources có inventory và escalation?
22. Cleanup có retention/approval checks?
23. Catalog có hiển thị owner/docs/dependencies đúng?
24. Audit ghi old/new/actor/authority/source?
25. Schema migration có dry-run/backfill/rollback?
26. Metrics có completeness, freshness, orphan age và conflict rate?
27. Cross-tenant spoofing và reserved label mutation đã test?
28. Provider inventory reconciliation có idempotent?
29. Sensitive metadata được phân quyền?
30. Có runbook khi ownership/classification sai ở production?

## 33. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chuẩn hóa ownership, labels và metadata là nền tảng để quản trị nhiều nhóm, phân quyền đúng, áp policy, tính chi phí và vận hành tài nguyên trong suốt lifecycle. **Ownership phải đến từ authority có thẩm quyền; labels là projection có schema; metadata cần provenance và history; provider tags phải được đối soát với registry.**

Một luồng đáng tin cậy là **resolve stable identity → xác minh owner/team/service/tenant → áp schema và taxonomy → sinh effective metadata có provenance → enforce ở API/IaC/admission/provider → read back và verify → reconcile runtime → quản lý transfer/retirement/orphan resources có audit**. Khi metadata thiếu hoặc xung đột, hệ thống cần thể hiện unknown/conflict và mở quy trình xử lý phù hợp thay vì tự gán giá trị có vẻ hợp lệ.

Mục tiêu là để mỗi resource có **người chịu trách nhiệm, phạm vi quyền, phân bổ chi phí và nguồn dữ liệu có thể truy vết**. Khi developer khai báo service một lần qua golden path và IDP tự đồng bộ metadata đúng tới catalog, cloud, Kubernetes, billing và policy engine, tổ chức có thể tăng self-service mà vẫn duy trì ownership rõ ràng, bảo mật và khả năng kiểm toán.
