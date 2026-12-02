# Migration access: Kiểm soát quyền truy cập khi di chuyển và chuyển đổi dữ liệu

Một tổ chức chuyển hệ thống quản lý booking từ PostgreSQL cũ sang dịch vụ Spring Boot mới. Nhóm migration được cấp tài khoản có quyền **SELECT toàn bộ database nguồn**, **WRITE vào tất cả bảng đích**, đọc object backups, truy xuất Kafka topics và dùng script xuất CSV để đối chiếu kết quả. Trong khi đó, hệ thống mới áp dụng tenant isolation, field-level masking và data retention theo purpose. Dữ liệu được sao chép thành công, kiểm thử row count đạt 100%, nhưng quyền migration account vẫn còn tồn tại sáu tháng; một staging bucket chứa thông tin khách hàng được chia sẻ quá rộng; view ở hệ mới cho phép tenant A nhìn thấy record tenant B; và một dữ liệu đã xóa theo request cũ xuất hiện lại khi replay CDC.

Đây là ví dụ về **migration access** thất bại dù pipeline chuyển dữ liệu “thành công”. Di chuyển dữ liệu không chỉ là copy bytes hoặc đổi schema. Nó tạo ra **một cửa sổ đặc quyền**: source, target, staging, backup, ETL, service accounts, human reviewers, vendors và rollback environments có thể cùng nhìn thấy dữ liệu. Trong giai đoạn đó, những chính sách phân loại, giới hạn mục đích, masking, retention và quyền truy cập có thể bị mất hoặc bị nhân rộng.

**Migration access** là thiết kế, phê duyệt, thực thi, kiểm thử và thu hồi quyền cần thiết cho **người dùng, workload, dịch vụ và đối tác** tham gia di chuyển dữ liệu/hệ thống. Mục tiêu là **quyền tối thiểu, có scope rõ, có thời hạn, không vượt ranh giới tenant hoặc purpose, bảo vệ dữ liệu trong mọi bản sao và bảo đảm quyền sau cutover không yếu hơn chính sách đã duyệt**.

Bài này thuộc chương **Migration** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung phân loại và tối thiểu hóa dữ liệu từ inventory/gắn nhãn nhạy cảm đến xử lý theo mục đích, sharing, masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log/bản sao/test data suốt vòng đời. Vì vậy, trọng tâm không phải hướng dẫn di chuyển một database cụ thể, mà là **access governance xuyên suốt migration** và cách chứng minh các chính sách xử lý dữ liệu vẫn được giữ hoặc được tăng cường sau migration.

> **Giới hạn:** Các roles, TTL, schema, địa chỉ, policies, thời hạn và nguồn dữ liệu trong bài chỉ là ví dụ kỹ thuật với dữ liệu synthetic. Quyền đặc biệt, nghĩa vụ giữ/xóa, data transfer và production cutover phải do các chủ thể có thẩm quyền phê duyệt. Không chạy data dumps, truy vấn PII production hoặc nới IAM/RLS để làm bài tập.

### Mục tiêu học tập

Sau khi học xong, người học có thể:

- Phân biệt **migration actor, source reader, target writer, operator, verifier, rollback actor, application principal và external processor**.
- Xây **data access inventory** từ classification/purpose, source-to-target mapping, tenant scope, recipient và copies.
- Thiết kế **RBAC/ABAC, least privilege, workload identity, temporary grants, just-in-time access, separation of duties và break-glass**.
- Tách **business authorization** khỏi **migration technical privilege**, và kiểm tra policy parity sau cutover ở **row/field/tenant/purpose**.
- Hạn chế **staging dumps, snapshots, CI artifacts, logs/APM, object versions, brokers/DLQs, vendor copies, search/RAG và backups**.
- Thiết kế **read-only extraction, scoped transformation, guarded writes, CDC/replay checks, rollback controls và revocation**.
- Viết và hiểu ví dụ **SQL PostgreSQL/RLS, Spring Security, Java/JUnit, YAML access contract, JSON evidence, pseudocode, Mermaid**.
- Xác lập **100 test scenarios**, runbooks, case study đa tenant, KPI và checklist nghiệm thu khi chuyển hệ với dữ liệu nhạy cảm.
- Trình bày giới hạn của bằng chứng: migration row count, SQL SELECT, HTTP 403 và job success không tự chứng minh toàn bộ quyền/dữ liệu đã đúng.

## 1. Migration access là bài toán nào?

Một migration có thể thay đổi vị trí dữ liệu, định dạng, schema, identity provider, application role, tenant boundary, message transport, backup policy và đối tác vận hành. Quyền truy cập phải được xét đồng thời trong hai thế giới:

1. **Quyền cần thiết để tiến hành migration** — ai hoặc workload nào được truy nguồn, extract, transform, load, validate, debug và rollback.
2. **Quyền truy cập dữ liệu sau migration** — business users, applications, agents, BI, support, vendors và AI pipelines có được phép tiếp tục hoặc ngừng xử lý dữ liệu theo chính sách hiện hành.

### 1.1. Ba kiểu migration thường gặp

| Loại | Ví dụ | Rủi ro access |
|---|---|---|
| Database/schema | Monolith DB → service-owned DB | Owner/schema grants, RLS, cross-tenant joins |
| Infrastructure/cloud | On-prem → managed cloud, cross-region | IAM, storage keys, network access, replication |
| Application/identity | Legacy roles → new OIDC/ABAC | Role mapping, user groups, token claims, privilege drift |
| Data pipeline | Batch ETL → CDC/event stream | Snapshot scope, replay, raw events, DLQ |
| SaaS/provider | Self-hosted CRM → new SaaS | External processor, subprocessor, export/return/delete |
| Analytics/AI | Warehouse → feature store/RAG | Purpose drift, embeddings, prompt-provider data sharing |

### 1.2. Migration access không phải “tài khoản admin cho tiện”

Cấp global SELECT/WRITE là cách nhanh nhưng tăng blast radius và có thể bypass masking, tenant scopes hoặc retention. Điều cần phê duyệt là **từng privilege trên đúng actor, resource, operation, purpose, environment và validity window**.

### 1.3. Kết quả cần đạt

Một migration chỉ đạt acceptance về access khi:
- Data cần thiết được đưa sang hệ đích theo approved mapping.
- Không chuyển thêm category/field/record ngoài mục đích.
- Quyền đọc/ghi của migration identities không vượt scope.
- App principals sau cutover giữ đúng row/field/tenant isolation.
- Source/staging/target và mọi copies có owner, classification, lifecycle.
- Temporary grants, credentials, URLs và network paths được thu hồi đúng hạn.
- Rollback/restore không làm hồi sinh data đã restrict/delete hoặc mở quyền cũ.
- Có evidence xác minh và các unknowns được nêu rõ.

## 2. Scope: xem toàn bộ luồng, không chỉ database nguồn và đích

~~~mermaid
flowchart TD
    A["Source DB / documents"] --> B["Scoped extraction"]
    B --> C["Isolated staging / transform"]
    C --> D["Target DB / object / index"]
    A --> E["CDC / broker / replay"]
    E --> D
    C --> F["Logs / jobs / CI artifacts"]
    D --> G["Business APIs and users"]
    D --> H["BI / analytics / AI"]
    C --> I["Backup / export / vendor"]
    D --> J["Backup / replica / cache"]
    K["Approved data classes / purposes"] --> B
    K --> C
    K --> D
    L["Identity / IAM / authorization rules"] --> B
    L --> C
    L --> D
    L --> G
    M["Migration access evidence"] --> L
    F --> M
    I --> M
    J --> M
~~~

### 2.1. Các trust boundary phải đánh dấu

- **Nguồn → extraction workload:** Có quyền SELECT nào? Có bypass RLS/masking không?
- **Workload → staging:** Tệp tạm, disk, object bucket, egress, KMS, snapshot ai đọc được?
- **Staging → target:** INSERT/UPSERT/DDL privileges và tenant scope.
- **Source → CDC → consumer:** Event cũ có còn hợp lệ sau correction/delete?
- **Target → app users:** Token claims/roles/tenant constraints có parity?
- **Target → analytics/AI/vendor:** Purpose và recipients có được duyệt?
- **Backup/rollback → active environment:** Historical ACL/deleted records có bị tái kích hoạt?
- **Verification → logs/reports:** QA có bị cấp raw data quá mức để đối chiếu?

### 2.2. Đừng bỏ quên bản sao

Một CSV export đưa lên máy laptop của operator, một S3 old version, một blob trong dead-letter queue hoặc một test database snapshot đều là bản sao tồn tại. Nếu có raw PII, nó cần handling và retention theo policy. “Không là system of record” không đồng nghĩa “không cần quản lý”.

### 2.3. Sơ đồ data flow phải có provenance

Mỗi edge nên có **sourceRef, targetRef, data class, allowed fields, business purpose, recipient/tenant scope, transformation, owner, migration phase, access policy version và retention/disposition plan**. Tránh gắn raw record value vào catalog.

## 3. Các giai đoạn migration và sự thay đổi quyền

| Giai đoạn | Access thường cần | Rủi ro nổi bật |
|---|---|---|
| Discover/assess | Metadata/schema/catalog read | Over-collection và debug PII |
| Prepare | Approved subset read, environment bootstrap | Overprivileged IAM/RLS |
| Snapshot extract | Scoped bulk read | Massive source exposure |
| Transform/stage | Scoped staging read/write | Unencrypted/shared temporary copies |
| Load/backfill | Bounded target write | Tenant misrouting/privilege drift |
| CDC/dual-run | Read changes, replay, idempotent write | Stale/deleted data hồi sinh |
| Validate | Restricted aggregates and synthetic positives | QA dump raw records |
| Cutover | Route changes, application role activation | Wrong tenant/user role mapping |
| Stabilize | Monitored read/write with rollback option | Old privileged paths còn mở |
| Decommission | Revoke grants, clean copies, dispose source | Lost evidence hoặc premature purge |

### 3.1. Một actor không cần quyền cao suốt tất cả giai đoạn

Extractor chỉ cần scoped source SELECT trong window; loader chỉ cần write vào target resource; verifier cần safe queries; rollback actor có thể có riêng một controlled role chưa active. **Time-box privileges** và tách vai trò giảm thời gian bị lộ.

### 3.2. Read-only migration vẫn có thể gây rò rỉ

SELECT hàng triệu dòng, export ra logs hoặc lưu object staging public cũng là exposure dù database nguồn không bị thay đổi. Read-only không có nghĩa safe.

### 3.3. Access after cutover khác access during migration

Việc ETL cần đọc PII có thể được phê duyệt tạm thời; sau cutover một support user chỉ được xem masked contact theo tenant và purpose. Không copy migration service principal vào production app role để “tránh lỗi quyền”.

## 4. Inventory quyền truy cập trước migration

### 4.1. Thu thập thông tin cần thiết

- Data asset/column/field, classification và purpose.
- Source/target owner, custodian, tenant/region.
- Existing identities, roles, service accounts, groups, machine credentials.
- Effective privileges, including inherited roles, views, stored procedures, RLS exemptions.
- Network paths, object storage bucket/Key policy, broker ACL, secrets managers.
- Logs/traces, CI runners, ephemeral disks, backups/replicas.
- Vendors/subprocessors và managed service administrative access.
- Access review date, last used, approvals và policy version.

### 4.2. Quan sát effective permissions, không chỉ configured grants

Một user không có direct table SELECT nhưng là member của broad admin role có thể vẫn đọc được. Một cloud role có wildcard resource, một DB owner bypass RLS hoặc một service token mang wildcard scope tạo quyền ngoài access matrix.

### 4.3. Không dò PII để lập inventory khi không cần

Ưu tiên schema metadata, data catalog, policy registry, information_schema, IAM policy inspection và safe scanners tại nguồn. Nếu cần profile nội dung để xác định classification, phải có approved scope, restricted processing và không tạo raw copies vào common dashboard.

### 4.4. Asset chưa có owner/classification là blocker có quản trị

Không đoán PUBLIC hay cấp everyone read khi metadata thiếu. Ghi UNKNOWN/REVIEW_REQUIRED, gán data owner và security/privacy escalation trước khi chuyển sensitive data.

## 5. Đối tượng truy cập và identity boundaries

### 5.1. Human và workload identities

| Actor | Hành động hợp lệ ví dụ | Quyền không nên mặc định |
|---|---|---|
| Migration planner | Xem map, metadata, approvals | Raw customer data |
| Data owner | Approve business scope/class/purpose | Superuser source/target |
| Security reviewer | Xem effective privilege evidence | Bulk export PII |
| Extractor workload | Scoped source read | Target admin |
| Transformer workload | Read/write approved staging dataset | Unapproved egress |
| Loader workload | Scoped target write | Source read-all + DDL |
| Validator | Safe aggregate/hash/fixture verification | Dump raw rows globally |
| Cutover operator | Change approved routes/config | Permanent data superuser |
| Rollback operator | Controlled restore/rollback | Bypass current holds/deletions |
| Application principal | Authorized business read/write | Migration bulk access |
| Vendor processor | Approved dataset/time/region | Another tenant/customer systems |
| Auditor | Review evidence, access events | Unrestricted raw records |

### 5.2. Human access phải là individual identity

Không chia sẻ một service account và password trong chat để mọi người dùng “cùng truy cập”. Human access cần identity/factor, ticket/approval, session attribution, time-bound elevation và post-review.

### 5.3. Service account nên là workload identity

Một pod/job có thể nhận short-lived credentials thông qua identity federation hoặc managed workload identity. Không hardcode static cloud keys trong migration scripts/YAML/CI env output. Nếu buộc dùng secret có hạn, lưu trong secrets manager với rotation và scope.

### 5.4. Không dùng identity của ứng dụng thường để làm migration

Business app role thường không nên có permission đọc mọi table, tắt RLS hoặc ghi metadata trực tiếp. Tạo migration principal độc lập được quản lý, thu hồi sau window.

## 6. Quyền truy cập theo mục đích: RBAC + ABAC

RBAC quản các vai trò như **migration_extractor, loader, validator, cutover_approver**. ABAC bổ sung **tenant, classification, environment, approved purpose, record lifecycle state, region, window, source version**.

### 6.1. Quyết định policy

~~~text
ALLOW if:
  identity is authenticated and workload attested
  AND operation is explicitly allowed for role
  AND resourceRef matches approved migration manifest
  AND environment/region matches request
  AND tenant scope is exact and verified
  AND data class is allowed for this workflow
  AND purposeRef is approved
  AND current time is within approved access window
  AND active holds/retention restrictions are respected
  AND requested fields are within field allowlist
  AND network/egress destination is approved

otherwise DENY or REVIEW; never silently broaden privilege
~~~

### 6.2. Roles không thay field-level controls

Cấp migration_extractor SELECT trên table có thể cho phép đọc secrets/notes không cần thiết. Dùng approved projection/view, column grants hoặc application data service có enforcement, kết hợp checks của real database role. Một view tên "safe" không tự an toàn nếu owner/rule bypass.

### 6.3. Mục đích xử lý phải đi với data flow

Một dataset đã giữ hợp lệ để làm bằng chứng giao dịch không tự được chuyển sang AI training. Migration phải preserve purpose restrictions; target không được dùng data cũ cho feature mới chỉ vì technical load đã xong.

### 6.4. Deny by default

Nếu migration manifest không chứa asset/field/tenant, từ chối. Không fallback sang all tables hoặc wildcards khi schema mới xuất hiện. New columns/flows cần review và versioned scope.

## 7. RACI và separation of duties (SoD)

| Hoạt động | Data Owner | Security | Privacy/Legal | Platform/DBA | Migration Lead | Auditor |
|---|---|---|---|---|---|---|
| Scope, purpose, allowed fields | A/R | C | C | C | C | I |
| Classification handling | A/C | R/C | C | I | C | I |
| Migration access request | C | C | C | I | A/R | I |
| IAM/RLS policy design | C | A/R | C | R | C | I |
| Grant temporary roles | I | A/C | C | R | C | I |
| Source read/extraction | I | C | I | R | A/C | I |
| Target write/backfill | I | C | I | R | A/C | I |
| Business authorization parity | A/R | R/C | C | R | C | I |
| Legal hold/retention review | C | C | A/R | I | C | I |
| Cutover go/no-go | A/C | A/C | C | R | R | I |
| Credential revocation | I | A/C | I | R | C | I |
| Independent access audit | I | C | C | C | I | A/R |

Bảng RACI là **minh họa**, không mặc định nhiều A trong cùng một decision. Với từng gate thực tế, tổ chức phải chỉ định **một decision owner và approverRef** theo charter, có thể tách business/security approvals thành các gates khác nhau.

### 7.1. Không cho requester tự phê duyệt broad grant

Một người vừa tạo role wildcard, tự approve, tự execute và xóa logs sẽ có đường lạm dụng khó phát hiện. Dùng policy review, pull request approvals, privileged access management và immutable access audit.

### 7.2. Break-glass không là đường vận hành thường xuyên

Emergency elevated access cần đúng sự cố, time limit, ticket/reason, MFA/strong identity, restricted scope và post-event review. Không cấp BREAK_GLASS role cho toàn project trong ba tháng.

### 7.3. Độc lập verification

Một người có thể test permissions nhưng verification evidence nên có nguồn tin độc lập so với tool đã thực thi. Không để executor sửa cả grant history và audit report rồi tự đóng.

## 8. Migration access matrix

| Stage | Principal | Resource | Operation | Conditions | Expiry/revocation |
|---|---|---|---|---|---|
| Inventory | scanner | metadata registry | READ_METADATA | Approved systems only | Sau assessment |
| Snapshot | extractor | source approved views | SELECT | Tenants/fields/time scope | Kết thúc snapshot |
| Transform | transform job | isolated staging | READ/WRITE | Restricted KMS/network | Sau validation |
| Load | loader | target migration schema | INSERT/UPSERT | Approved tables/version/tenants | Sau backfill |
| CDC | connector | change streams | READ/PUBLISH | Current purpose/version guards | Sau lag zero & cutover |
| Verify | QA verifier | target metadata/projections | SELECT_AGGREGATE | Scoped fixtures and safe evidence | Sau sign-off |
| Cutover | release operator | routes/feature flags | APPROVED_CHANGE | Dual approval, time window | Sau stable release |
| Rollback | DR operator | isolated restore | RESTORE | Current deletion/hold ledger gate | Khi window đóng |
| Decommission | custodian | old stores/copies | DISPOSE | Hold/retention/authority check | Theo schedule |

### 8.1. Matrix cần ánh xạ từ policy tới controls thật

Manifest nói SELECT fields A/B/C chỉ có ý nghĩa nếu source role hoặc extraction service thực sự không thể SELECT fields D/E. Test actual role privileges, views, RLS và storage ACL, không chỉ kiểm JSON config.

### 8.2. Gắn phiên bản và ngày hiệu lực

Một access request cần **requestRef, grantRef, actor, resource scope, operations, purpose, data class, window, approvers, issue time, expiry, revoke evidence và policy version**.

### 8.3. Scope cả negative operations

Viết rõ actor **không được** TRUNCATE, ALTER SYSTEM, grant others, disable auditing, decrypt unrelated data, access another tenant, export to unauthorized cloud region. Một policy chỉ nêu ALLOW mà không test DENY chưa đủ.

## 9. Trust boundaries, network và egress

Migration thường chạy qua VPN/private link, VPC, jump host, CI runners hoặc managed ETL. Network isolation giúp nhưng **không thay authorization tại data layer**.

### 9.1. Defense in depth

- Identity attestation/short-lived credentials.
- Resource- and operation-scoped authorization.
- Restricted network segments, DNS and egress policy.
- Encryption in transit; approved at-rest encryption/KMS.
- Secrets manager; không leak keys qua command args/log.
- Database masking/RLS/column projection.
- Secure staging lifecycle, object ACL/versions.
- Audit grant/use/revoke with safe metadata.
- Detection of unexpected transfers or volume spikes.

### 9.2. Source và target trust zones có thể khác nhau

Chuyển raw PII từ internal database sang external processor, region khác hoặc AI provider có thể đổi data transfer obligations. Không coi quyền truy cập của một cloud service account là business approval cho transfer.

### 9.3. Tạm mở firewall không tương đương tạm mở IAM

Cần hai nguồn evidence: network rule/route được rollback và identity grants/tokens được revoke. Tắt một trong hai không tự bảo đảm đường kia không còn exploitable.

### 9.4. Logs/observability có thể là egress

Nếu ETL logger xuất full SQL values/CustomerDTO vào hosted APM, đó là một copy bên ngoài. Access matrix phải bao gồm telemetry sinks, không chỉ target database.

## 10. Classification và tối thiểu hóa dữ liệu khi extract

### 10.1. Data selection contract

Trước khi đọc nguồn, thống nhất:
- Record series/data categories cần migrate.
- Approved purpose và effective records/tenants.
- Field allowlist, source columns và target fields.
- Records thuộc legal hold/retention-only hoặc deletion ledger.
- Transformation: redact, tokenize, pseudonymize, aggregate.
- Copy/transfer recipients, regions, temporary storage.
- Access role và expiry window.
- Post-migration disposal/retention plans for temporary copies.

### 10.2. Không mặc định migrate toàn table

Một bảng Customer có email, phone, payment token, debug metadata và free-text notes. Service mới có thể chỉ cần customerRef, approved contact method và consent status. Data Owner phải duyệt field projection; migration không được kéo cả legacy object “để phòng khi cần”.

### 10.3. Raw source backup có thể được giữ riêng

Nếu migration chỉ cần subset nhưng DR phải bảo toàn full source theo approved recovery policy, đó là hai obligations khác nhau. Không dùng backup rộng làm source cho đội ETL không có quyền; không purge DR copy để đạt minimization mà bỏ nghĩa vụ preserve.

### 10.4. Retention-only và expired-purpose dữ liệu

Một record có thể được giữ làm evidence nhưng không được đưa vào target marketing/analytics. Thực thi **purpose-scoped extraction**, không chỉ lọc created_at. Reassess current lifecycle state trước final load và cutover.

### 10.5. Tránh chuyển secrets không cần thiết

API keys, password hashes, access tokens, signing keys và encryption material không nên mặc định dump từ DB cũ sang target. Dùng rotation/provisioning migration theo secrets owner và protocol phù hợp; không chuyển real secrets vào scripts/CSV/CI.

## 11. Đọc nguồn: quyền SELECT có giới hạn và chống bypass RLS

Trong thực tế, extractor có thể được cấp **SELECT** trên views hoặc thông qua service API theo scope. Việc dùng DBA superuser thường khiến RLS, masking và audit bị bypass.

### 11.1. Chọn abstraction đúng

| Phương án | Ưu điểm | Rủi ro cần test |
|---|---|---|
| Business API export | Có thể dùng business authorization | Throttling, endpoint thiếu field projection |
| Restricted SQL view | Projection và filters rõ | View owner/security semantics |
| Column-level grants | Hạn columns rõ | Derived functions/joins, new columns |
| RLS tenant predicates | Enforce tenant row scope | Bypass role, connection session context |
| Snapshot/backup restore | Consistent point-in-time | Full data presence, broad read |
| CDC connector | Incremental changes | Before images, tombstones, broad topic ACL |
| Managed migration service | Ít tự vận hành | Provider identity, data transfer and logging |

### 11.2. Query an toàn cần domain contract

Một SELECT dùng WHERE tenant_id = ? chưa đủ nếu caller có thể truyền tenant khác. Tenant identity phải đến từ **trusted authorization context**, không chỉ một string trong request. Migration service được duyệt xử lý nhiều tenant có thể batch theo allowlisted tenant manifest, mỗi batch có provenance và kiểm tra scope.

### 11.3. Snapshot consistency

Nếu đọc nhiều tables trong lúc records bị sửa hoặc xóa, result có thể không đồng nhất và tạo dữ liệu thiếu/sai. Cần isolation/snapshot strategy và versioned replay; nhưng **snapshot consistency không thay authorization**. Một consistent full database dump vẫn có thể overcollect.

### 11.4. Stored procedures và security-definer paths

Một role bị cấm SELECT direct có thể gọi function trả raw PII, hoặc view có đặc quyền của owner. Test effective privileges qua API, SQL functions, materialized views và read replicas; không tin chỉ vào GRANT table.

### 11.5. Không bỏ log source query security

Nếu cần audit extraction, ghi **approved query template ref, number of rows, tenant cohort code, actor, timestamp, purpose, classification, ticket**. Không ghi SQL literal parameters chứa customer email, full row content hay password.

## 12. Ghi đích: chặn vượt quyền, sửa sai và cross-tenant pollution

### 12.1. Loader không phải administrator của application

Loader nên được quyền **INSERT/UPDATE trên approved target tables hoặc staging schema**, không tự do DROP SCHEMA, disable triggers, ALTER ROLE, GRANT, change policies hay mutate unrelated tenants.

### 12.2. Mapping tenant và identity phải xác minh

Legacy tenant IDs có thể đổi định danh khi chuyển sang hệ mới. Không dựa vào mỗi email/domain để map tenant. Dùng **reviewed mapping table**, unique constraints, tenantRef invariants và unauthorized cross-tenant negative tests.

### 12.3. UPSERT cần source version guard

Một event cũ có version v19 không được ghi đè row đã sửa hoặc deleted tại v22. Vì vậy target loader cần **sourceVersion/event ordering, deletion ledger/tombstones** và idempotency theo record scope. Một upsert “mới nhất theo arrival time” là không đủ.

### 12.4. Constraints có thể hỗ trợ access safety

Foreign keys, unique tenant-scoped keys, CHECK, RLS, triggers và transaction constraints giúp giảm misrouting. Không tắt toàn bộ constraints và auditing trong production chỉ để load nhanh; nếu có approved performance strategy cần alternative invariants và safety tests.

### 12.5. Target schema khác source

Nếu target chỉ hỗ trợ coarse role (e.g. SUPPORT_AGENT) trong khi source có field-level masking và purpose restrictions, migration **không được chấp nhận bởi access gate** chỉ vì data load PASS. Cần controls tương đương hoặc chặt hơn theo approved authorization model.

## 13. Bảo toàn authorization parity và xử lý policy drift

### 13.1. Parity là hành vi, không phải copy tên role

Source role ADMIN không nhất thiết mapping 1:1 sang target role ADMIN. Phải kiểm **actor/resource/action/tenant/purpose/context** theo expected decisions của business policy.

### 13.2. Golden authorization matrix

~~~text
Principal: support-user-tenant-a
Resource: booking-017 / tenant-a
Allowed:
  READ booking status
  READ masked contact according to approved purpose
Denied:
  READ unmasked payment field
  READ tenant-b booking
  BULK_EXPORT all customers
  OVERRIDE record legal hold
  READ another tenant's archived notes

Principal: migration-loader
Allowed:
  WRITE approved target rows in migration window
Denied:
  ALTER RLS policies
  GRANT roles to humans
  READ unrelated source secrets
  CREATE external data shares
~~~

Expected decisions phải được Data Owner/Security/Privacy review, không tự generate bằng cách đọc behavior hiện tại của legacy system (vì legacy có thể đã sai). Nếu mục tiêu là sửa quyền cũ, policy **improvement** mới phải được approval và test.

### 13.3. So sánh decision ở hai hệ

- Source authorized decision for representative synthetic user/resource.
- Target decision at same logical business context.
- Expected target policy decision sau governance changes.
- Diff classified as intended tighten/approved exception/unintended expansion/unknown.
- Evidence theo actor role cohort/field/tenant, không dump raw PII.

### 13.4. Progressive rollout

Dùng shadow authorization checks hoặc canary tenant synthetic để phát hiện divergence trước cutover. Không đưa raw production record vào monitoring events; log decision reason/status và safe trace refs.

### 13.5. Identity provider/group mapping drift

Một nhóm AD/IdP **legacy_support_admin** có thể được mapping nhầm sang target **global_admin**. Kiểm nested groups, inheritance, delegated permissions, token scopes, account disabled/offboarded status và last-active grants. Không chỉ so role names.

## 14. Tenant isolation và record-level authorization

### 14.1. Tenant boundary phải có nguồn đáng tin

Một microservice có tenantRef trong request header do client nhập không được dùng thẳng để quyết định SQL. Tenant phải đến từ verified authentication claims + membership/authorization, và được kiểm ở service/DB layer phù hợp.

### 14.2. Migration nhiều tenant cần control đặc thù

Một migration job có thể được phê duyệt xử lý tenant A/B/C, nhưng phải:
- Dùng allowlisted tenant manifest và batchRef.
- Không join dữ liệu khác tenant nếu không có business-approved reconciliation.
- Đưa tenantRef vào target primary/unique keys và foreign key relationships.
- Validate source→target tenant mapping.
- Có separate logging/metrics aggregates tránh rò tenant identifiers.
- Test actor tenant A không xem hoặc export tenant B.
- Không load tenant A record vào tenant B storage prefix/index.

### 14.3. Shared infrastructure không có nghĩa shared authorization

Cùng một Kafka topic, Redis cluster, search index hoặc object bucket vẫn phải enforce partition/filter/ACL và keys đúng. Một prefix **/tenant-a/** không thay access policy; nếu role có List/Get toàn bucket vẫn có đường đọc ngoài scope.

### 14.4. Tenant admin khác platform admin

Một tenant admin có thể xem tổ chức mình theo policy, không được nâng thành platform superuser sau role migration. Test tenant admin vs platform operator, support impersonation/consent workflows và time-bound elevated access.

### 14.5. Cross-tenant validation cũng phải giữ kín

Dùng synthetic tenants A/B và row counts có controls. Không so hai customer exports thật bằng full-diff rồi đẩy vào CI artifacts. Có thể dùng integrity checks theo scope và restricted verification service.

## 15. Temporary privileged access và Just-In-Time controls

### 15.1. Quy tắc tối thiểu

Một grant tạm phải chỉ rõ:
- Identity và workload attestation.
- Resource exact scope.
- Operations và excluded dangerous permissions.
- Business ticket/purpose và data class.
- Approval chain/SoD.
- startAt và expiresAt.
- Network/egress/source zone.
- Key/secret handling.
- Audit events và post-expiry verification.
- Emergency/rollback exception path.

### 15.2. Privilege time window là control độc lập

Nếu IAM role được time-limited 4 giờ nhưng token phát trước đó có TTL 12 giờ hoặc long-lived database session vẫn hoạt động, chỉ xóa group mapping chưa đủ. Test **credential/session expiry, token revocation semantics và active connections** theo provider.

### 15.3. Service account lifecycle

Đăng ký service principal với owner, purpose, role policy, credentials, last-used/expiration và revoke task. Nếu cần nhiều stages, dùng separate roles thay một mega-role cho extract+transform+load+verify.

### 15.4. Không để “rollback readiness” giữ superuser vô hạn

Rollback có thể cần khả năng khôi phục controlled access, nhưng nên là **documented break-glass / pre-approved dormant role + short-lived activation** chứ không giữ password admin trong CI secrets hàng tháng.

### 15.5. Revoke không luôn có hiệu lực tức thì

IAM propagation, tokens, cached credentials và DB sessions có thể tồn theo semantics nhà cung cấp. Acceptance cần thử request mới và active sessions theo scope, không coi grant deletion event là mọi quyền đã biến mất.

## 16. Migration staging và temporary copies

### 16.1. Staging là hệ chứa dữ liệu nhạy cảm thực sự

Một CSV/Parquet/object staging chứa customer records phải có:
- Classification/owner/tenant/purpose.
- Encryption and key access control.
- Private/network restricted storage.
- Role and job scoped permissions.
- Retention/deletion schedule riêng.
- Object versions/incomplete uploads/replication handling.
- Access telemetry metadata-only.
- Ability to detect unexpected egress.
- Clean-room/isolated validation environment.

### 16.2. Không đặt dữ liệu vào workstation mặc định

Download full production dump lên laptop cá nhân, desktop sync folder hoặc shared SMB drive có thể tạo copies ngoài inventory. Ưu tiên controlled ETL environment và approved transfer paths.

### 16.3. Ephemeral disk vẫn có vòng đời

Containers, temp files, swap, snapshots, crash dumps, autoscaled instances, CI caches và managed ETL logs có thể giữ bytes sau khi job kết thúc. Cần resource/tag inventory và destruction/expiration evidence theo vendor capabilities; không hứa immediate physical wipe nếu không chứng minh được.

### 16.4. Encrypt không thay minimize

AES/KMS bảo vệ at-rest/in-transit, nhưng role được cấp decrypt all buckets vẫn xem full data. Chỉ export approved projection; key policies và grants phải least privilege.

### 16.5. Staging TTL cần check purpose/hold

Một temporary copy có thể hết hạn ngay sau validation, nhưng official source record/backup chịu hold cần giữ. Không đồng nhất TTL temporary staging với retention của official record hoặc DR snapshot. Khi hold scope cần preserve staging evidence, phải có authority rõ.

## 17. Masking, tokenization và pseudonymization trong migration

### 17.1. Chọn mục đích của transformation

| Biện pháp | Có thể dùng khi | Không tự chứng minh |
|---|---|---|
| Field omission | Target không cần field | Source copies đã xóa |
| Redaction | Cần share bản tài liệu giới hạn | Hidden PDF bytes đã bị loại nếu chỉ vẽ che |
| Dynamic masking | Viewer ít quyền truy target | Data at rest đã giảm |
| Static masking | Test/staging datasets cần realism | Vô danh tuyệt đối |
| Tokenization | Cần stable join qua approved mapping | Mapping không thể reidentify |
| Pseudonymization | Tách direct IDs khỏi analytics | Không còn là personal data |
| Aggregation | BI chỉ cần tổng hợp | Small groups không thể suy ra |
| Encryption | Bảo vệ confidentiality | Permission/purpose/retention đúng |

### 17.2. Mask ở đâu?

Nếu source view đã chỉ cho extractor dữ liệu minimized/masked, giảm rủi ro ở transfer. Nếu raw PII đi qua staging rồi mới mask, staging vẫn chứa full sensitive data và cần controls tương đương nguồn. Đánh giá rủi ro trước khi chọn.

### 17.3. Mapping table là tài sản nhạy cảm

Tokenization mapping có thể tái nhận dạng; quản key, role access, rotation, backup, retention và vendor recipients. Không log lookup values hoặc gửi mapping sang CI artifacts.

### 17.4. Test masking bằng synthetic values

Đặt fake email/phone/secret marker trong fixture và xác minh field omission/redaction đối với các user roles và sinks. Không dùng real customer data để “thấy hiệu quả”.

### 17.5. Không auto-demote classification

Hash, pseudonym hoặc embedding không mặc định PUBLIC; phải review linkability/inference risk và approval nếu hạ label. Migration target/BI/RAG nhận nhãn theo lineage và transformation evidence, không theo tên cột.

## 18. Logs, metrics, traces và migration evidence

### 18.1. Pipeline debugging thường tạo dữ liệu thừa

Logging full SQL rows, failed CSV lines, HTTP request bodies, tokens, exceptions có raw data và trace baggage thường được bật khi migration gặp lỗi. Records data có thể đi vào central log/APM và các vendor receivers.

### 18.2. Logging contract

Giữ:
- jobRef, batchRef, migrationPlanVersion.
- sanitized source/target system code.
- phase, outcome, reasonCode.
- number of processed/rejected/held.
- schemaVersion/sourceVersion, checksum method ref.
- policyRef, approvalRef, safe verificationRef.
- timing/latency, retry counts.
- no raw record payload, email, phone, secret or full URL.

### 18.3. High-cardinality và data leakage

Đừng tạo Prometheus label với customerRef, tenant external ID, exact object path, session/token hoặc SQL literals. Dùng controlled enums như **phase, sink_type, result, environment, classification_tier_code**. Restricted case store dùng safe refs với access control.

### 18.4. Evidence không chỉ là job result SUCCESS

Một job thành công có thể chuyển đúng 1 triệu rows nhưng quyền target rộng hơn source; một audit report cần **effective access verification**, deny tests, temp credential revocation, copy disposition and unknown gaps.

### 18.5. Logs có retention riêng

Migration logs/CI screenshots có thể chứa linkable internal refs; inventory, ACL và retention sau go-live. Nếu phát hiện leak, xử lý incident copy cleanup và key rotation khi cần; không dọn toàn bộ logs trái audit hold.

## 19. Mã hóa, secrets và key management khi chuyển môi trường

### 19.1. Có thể cần decrypt ở điểm chuyển đổi

Một data transform đọc encrypted column và tái mã hóa theo key target. Workload chỉ được key-specific **decrypt source/encrypt target** trong approved scope, không mặc định KMS admin/RotateKey/DeleteKey.

### 19.2. Tách các nhóm quyền

- **Data read**: xem encrypted/plain records theo authorization.
- **KMS Decrypt/Encrypt**: dùng cryptographic operation cho key xác định.
- **Key administration**: quản key policy, rotation, deletion.
- **Secrets retrieval**: đọc credentials theo workload.
- **Storage IAM**: truy objects/tables/topics.
- **Network access**: reach endpoints.

Không gộp tất cả vào một principal wildcard.

### 19.3. Rotation/cutover

Nếu đổi signing/encryption keys, cần kế hoạch backward compatibility, data re-encryption, dual-read window theo quyền và key retirement. Không hủy source key trước khi có backup/restore/readability confirmation và legal preservation review.

### 19.4. Không ghi secrets vào IaC state/log

Terraform hoặc build pipeline có thể lưu sensitive values trong state, plan output, debug logs. Dùng provider supported secret references và hạn access/state retention; không đưa key material vào Git, console hoặc evidence attachments.

### 19.5. Crypto erase là kỹ thuật có điều kiện

Hủy key có thể khiến ciphertext không đọc được **nếu** không còn key copies/backups/derived plaintext và đáp ứng threat model; không gọi universal deletion nếu chưa xác minh. Trong migration, hủy key sai có thể phá backup hoặc legal hold.

## 20. Cross-region, SaaS và third-party migration access

### 20.1. Đổi region là đổi data flow

Move object store từ region A sang B có thể thay jurisdiction, recipient/access patterns, logging và backup. Approval cần Data Owner/Privacy/Legal/Security khi chính sách yêu cầu, không đơn giản thay endpoint.

### 20.2. Managed migration provider cũng là processor

Managed DMS/ETL/CDP SaaS có thể đọc nguồn, xử lý temporary copies, giữ query logs và liên kết subprocessors. Access contract phải có **data categories, regions, retention, confidentiality, deletion/return, incident, audit evidence và exit**.

### 20.3. Federated identity không loại bỏ vendor risk

Một OIDC federation cho provider tránh static keys nhưng provider workload vẫn có scope và data visibility. Kiểm token audience/issuer, session policies, egress/storage permission, allowed tenant cohorts và expiry.

### 20.4. Vendor support access

Không cho vendor remote support tài khoản admin permanent “phòng khi job lỗi”. Dùng supervised case-scoped access, approved window, least privilege, session audit và revoke/close sau xử lý.

### 20.5. Evidence phải nói rõ giới hạn

Một HTTP 200 từ vendor API không chứng minh họ đã xóa mọi temporary backups. Ghi **REQUEST_ACKNOWLEDGED, VERIFIED_FOR_SCOPE, RETENTION_PENDING, UNKNOWN** và owner, theo contractual method.

## 21. PostgreSQL: kiểm quyền SELECT/WRITE có scope trong migration

Ví dụ dưới đây dùng **synthetic schemas/tenants**, không chạy trên production. Nó minh họa **approval manifest + restricted projection + conditional target mutation**. RLS không thay application authorization và privileged ownership behavior có thể bypass; yêu cầu review quyền thực trước khi triển khai.

### 21.1. Synthetic source

~~~sql
CREATE SCHEMA IF NOT EXISTS migration_demo;

CREATE TABLE migration_demo.source_bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    status_code TEXT NOT NULL,
    contact_email TEXT,
    support_notes TEXT,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, booking_ref)
);

CREATE TABLE migration_demo.approved_tenant_scope (
    migration_plan_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    approved_by_ref TEXT NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (migration_plan_ref, tenant_ref)
);

INSERT INTO migration_demo.source_bookings
    (tenant_ref, booking_ref, source_version, lifecycle_state,
     status_code, contact_email, support_notes, updated_at)
VALUES
    ('tenant-test-a','booking-017',19,'ACTIVE',
     'CLOSED','synthetic-a@example.invalid','fake-note-a',
     '2026-11-30T00:00:00Z'),
    ('tenant-test-b','booking-022',20,'ACTIVE',
     'CLOSED','synthetic-b@example.invalid','fake-note-b',
     '2026-11-30T00:00:00Z');

INSERT INTO migration_demo.approved_tenant_scope
    (migration_plan_ref, tenant_ref, approved_by_ref, valid_until)
VALUES
    ('plan-demo-v1','tenant-test-a','test-data-owner',
     '2026-12-01T00:00:00Z');
~~~

### 21.2. Tránh cho extractor SELECT *

Một **projection** chỉ lấy field cần cho dịch vụ mới:

~~~sql
SELECT
    b.tenant_ref,
    b.booking_ref,
    b.source_version,
    b.status_code
FROM migration_demo.source_bookings AS b
JOIN migration_demo.approved_tenant_scope AS s
  ON s.tenant_ref = b.tenant_ref
WHERE s.migration_plan_ref = :approved_plan_ref
  AND s.valid_until > :trusted_now
  AND b.lifecycle_state = 'ACTIVE';
~~~

Đây là query **minh họa business filter**, không phải enforcement hoàn chỉnh: nếu extractor có direct SELECT trên source_bookings, nó có thể bỏ JOIN. Trong production phải chặn quyền base table, cung cấp **trusted stored extraction API / restricted view với immutable scope** và kiểm role thật, không dựa vào convention rằng script luôn dùng đúng WHERE.

### 21.3. Grant tối thiểu về mặt ý tưởng

~~~sql
-- Tên role phải thuộc role administration đã phê duyệt.
CREATE ROLE migration_demo_extract NOLOGIN;
CREATE ROLE migration_demo_load NOLOGIN;

-- Không minh họa GRANT source raw table cho extract role.
-- Ưu tiên reviewed protected extraction interface.
GRANT USAGE ON SCHEMA migration_demo
TO migration_demo_extract;

-- Access to source tables/manifests must be enforced
-- via a reviewed security boundary, not by this demo query.
~~~

Một role **NOLOGIN** chỉ là group role; để workload thực thi cần login principal và membership được cấp theo change control, có quyền connection/source và time-bound revocation riêng. Mã trên không tự làm ETL chạy được; đó là chủ ý để không cung cấp SQL pseudo-secure.

### 21.4. RLS và quyền chủ sở hữu

~~~sql
ALTER TABLE migration_demo.source_bookings
ENABLE ROW LEVEL SECURITY;

ALTER TABLE migration_demo.source_bookings
FORCE ROW LEVEL SECURITY;
~~~

**Chỉ ENABLE/FORCE chưa đủ**: cần policy USING/WITH CHECK và trusted tenant context; các role BYPASSRLS/superuser vẫn có semantics đặc biệt, và table owners với FORCE chịu các quy tắc cụ thể. Một session variable do client tự SET không phải trusted authorization context đối với arbitrary SQL access. Design target database role/RLS phải được review cùng application trust boundary.

### 21.5. Policy SQL ví dụ trên target synthetic table

Một target mutation có thể dùng exact tenantRef, sourceVersion và lifecycle state:

~~~sql
CREATE TABLE migration_demo.target_bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    status_code TEXT NOT NULL,
    PRIMARY KEY (tenant_ref, booking_ref)
);

-- Business rule: a replay at old sourceVersion must not win.
UPDATE migration_demo.target_bookings
SET
    status_code = :new_status,
    source_version = :new_source_version
WHERE tenant_ref = :approved_tenant_ref
  AND booking_ref = :approved_booking_ref
  AND source_version < :new_source_version
  AND lifecycle_state = 'ACTIVE';
~~~

Update được minh họa là **một bước guard**, chưa đủ cho record deleted/held/missing/current purpose. Production cần current authoritative deletion/hold/consent and tenant mapping validation, safe upsert/CDC order, approved table privileges and transactions. Không dùng câu SQL UPDATE này như thiết kế access hoàn chỉnh.

### 21.6. Test direct bypass attempts

Với actual migration login role trong isolated PostgreSQL:
- SELECT direct từ raw table phải denied nếu không được duyệt.
- Query restricted projection chỉ trả approved tenant/fields.
- Query tenant B ngoài manifest không trả dữ liệu có quyền.
- Thử SELECT trên view, function, replica, materialized view và schemas khác.
- Thử SET ROLE/inherited grants/DB owner/BYPASSRLS.
- Thử INSERT/UPDATE sang tenant ngoài manifest, ALTER TABLE, DROP, GRANT.
- Thử sai version/hold/deletion state và replay cũ.
- Revoke role rồi thử new sessions/long-lived sessions theo semantics.

### 21.7. Positive control tránh false PASS

Nếu test tenant B SELECT trả zero vì fixture chưa insert, không chứng minh isolation. Seed synthetic tenant A và B, verify existence bằng approved test verifier trước khi test migration role DENY. Không dump raw rows vào báo cáo.

## 22. Object storage, file grants và object versions

Migration thường dùng object store cho snapshots, CSV, Parquet, PDF hoặc backups. Quyền API cần xét **List, Get, Put, Delete, Versions, Replication, KMS, Signed URLs**, không chỉ bucket public flag.

### 22.1. Prefix isolation có điều kiện

Chia prefix theo migrationPlanRef/tenant giúp tổ chức dữ liệu, nhưng không tự hạn quyền nếu bucket policy cho GetObject wildcard hoặc roles có ListAllBucket. IAM policy phải ràng exact resources/actions, approved bucket/region và key policies phù hợp. Test actual effective permissions.

### 22.2. Versioned object sau delete

DELETE current object có thể tạo delete marker, old versions vẫn tồn. Một object current 404 không có nghĩa all versions/replicas erased. Copy inventory cần version states và retention/hold policy.

### 22.3. Signed URLs

Presigned URL có thời hạn nhưng có thể truy dữ liệu nếu bị chia sẻ trong thời gian còn sống. Không xuất URL trong logs; hạn TTL/scope và access policy. Revoke signer privileges có semantics provider riêng, nên cần test behavior thay vì giả định mọi URL lập tức vô hiệu.

### 22.4. Incomplete multipart uploads

Failed upload có thể để parts/temporary data; lifecycle cleanup phải bao gồm unfinished transfers theo provider semantics. Một successful end-of-job cleanup trên final key không chứng minh parts đã gone.

### 22.5. Dùng bucket synthetic cho tests

Tạo files với fake markers và kiểm allowed/denied roles cho read/write/list/versions; không test destructive operations trên production backup hoặc Object Lock đang giữ legal hold.

## 23. Message queues, CDC và quyền đọc event history

### 23.1. CDC là access tới historical data

Change stream có thể chứa **before image/after image**, columns cũ, delete marker, primary key có linkable identifiers và raw payload trong topic. Migration service đọc CDC cần same classification/purpose safeguards như source database.

### 23.2. Kafka ACL không thay field authorization

Một consumer được Read topic thường có thể đọc message values/headers có PII dù business chỉ cần status. Producer contract nên minimize fields, encryption/ACLs theo topic/data class, và consumer current-purpose checks.

### 23.3. Retry/DLQ có thể có thời hạn riêng

Một message không được xử lý trong main topic có thể chuyển DLQ và tồn lâu hơn theo broker config. Migration access inventory gồm **main, retry, dead-letter, mirrors, consumers, schema registry và ops UI**. Không gọi Kafka offset commit hoặc RabbitMQ ACK là dữ liệu đã xóa vật lý.

### 23.4. Replay sau cutover

Old event v19 không được overwrite current target v22 hoặc hồi sinh record đã deleted/restricted. Dùng authoritative sourceVersion/deletion ledger, idempotency và sink guards. **At-least-once delivery** có thể sinh duplicates; test duplicate/late/out-of-order.

### 23.5. Cloud-managed queue roles

SQS, RabbitMQ, Kafka có IAM/ACL semantics khác nhau. Không dùng một mẫu policy chung rồi tuyên bố áp mọi broker. Xác minh exact actions: read/receive, ack/delete, purge queue, topic create/delete, redrive, DLQ browse, credentials và config management.

## 24. Backups, restore và rollback access

### 24.1. Backup đọc được có thể bypass business masking

A backup of source DB có raw PII dù user-facing API chỉ masked. DR operators có thể cần restore nhưng không nên có quyền browse full raw contents không có case purpose. Tách **backup administration, restore execution, decrypted data access**.

### 24.2. Rollback có thể hồi sinh quyền lỏng

Khi fallback từ target về legacy, các role/group mappings cũ có thể mở lại quyền đã bị thu hồi; broker replay có thể gửi events cũ, backups có deleted records. Rollback plan phải chạy authorization/retention/deletion rechecks trước routing traffic.

### 24.3. Pre-reopen gate

~~~mermaid
sequenceDiagram
    participant O as Rollback/DR operator
    participant B as Backup/legacy source
    participant I as Isolated target
    participant L as Current lifecycle authority
    participant P as Policy verifier
    participant U as Business users

    O->>B: Request scoped approved restore
    B->>I: Restore in isolated environment
    O->>L: Fetch current deletion/hold/consent ledger
    L-->>O: Trusted current versions and restrictions
    O->>I: Reconcile stale records, roles and permissions
    P->>I: Execute synthetic tenant/field/purpose tests
    P->>P: Verify no privilege expansion or stale use
    alt PASS for authorized scope
        P->>U: Controlled reopen
    else FAIL or UNKNOWN
        P-->>O: Keep isolated, escalate
    end
~~~

### 24.4. Backup retention khác temporary staging

Một backup được giữ theo approved DR obligation không phải staging file có thể purge tùy ý. Khi source record deletion được thực hiện, backup có thể tồn theo policy; cần restore suppression, restricted access và expiry riêng. Không hứa per-record physical wipe từ một archive immutable.

### 24.5. Rollback grace không là permanent grant

Các privileged credentials phục vụ rollback phải dormant/short-lived và có activation approval. Khi rollback window đóng, revoke IAM, sessions, temporary URLs, CI secrets và old network routes.

## 25. Cloud IAM và Infrastructure-as-Code cho migration

### 25.1. Một IAM design review phải nhìn đủ bốn chiều

- **Principal:** service, human, vendor, break-glass.
- **Action:** data read/write, schema admin, secret decrypt, network manage.
- **Resource:** exact DB schema/table/view, bucket/prefix/version, KMS key, queue topic.
- **Condition:** environment, region, tenant scope (khi có enforcement đáng tin), MFA/federation, time, principal tags và approved destination.

### 25.2. Wildcard trong policy là tín hiệu review

Resource="*" hoặc action="*" có thể cần trong ít tình huống hệ thống, nhưng migration data plane không nên được cấp rộng chỉ vì design nhanh. Review effective privileges, trust policy, permission boundaries, grants inherited và deny overrides. Đừng đưa mẫu wildcard admin vào bài tập.

### 25.3. IaC approvals

Migration IAM roles, network rules, storage ACLs, KMS permissions và lifecycle policies cần code review và **plan diff**, approvalRef, deployment window và rollback. Không tạo IAM role bằng tay rồi quên thu hồi; tracking desired state và drift detection là phần của done criteria.

### 25.4. Cross-account trust và federation

Một cloud role allow assumes từ account khác có thể tạo access path không thể thấy trong policy cục bộ. Kiểm trust principal/external identifier/audience, role chaining, grant revocation và cross-region data transfer.

### 25.5. Tái sử dụng identity sau migration

Không tái dùng migration privileged role cho production scheduled analytics hoặc debug job. Chuyển sang least-privilege service roles định kỳ; delete/disable migration identities sau when-safe according to approvals.

## 26. YAML: migration access policy contract

Đây là **mô hình chính sách giáo dục**, không phải IAM native AWS/GCP/Azure, PostgreSQL, Terraform, Kafka hay Spring Security. Các tên roles/scope/time đều giả lập, phải được implementation thực thi và kiểm nghiệm riêng.

~~~yaml
policy_id: MIGRATION_ACCESS_EXAMPLE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
topic: Migration access
version: 1
state: APPROVED_TEST_EXAMPLE

governance:
  migration_lead_ref: team/migration
  data_owner_ref: team/booking-data
  security_approver_ref: team/security
  privacy_records_reviewer_ref: team/privacy-records
  technical_custodian_ref: team/platform
  independent_verifier_ref: team/quality-assurance
  change_request_ref: CR_SYNTHETIC_MIGRATION_017
  self_approval: DENY
  unknown_policy_or_scope: REVIEW_AND_RESTRICT

authority:
  classification_registry_ref: DATA_CLASSES_V4
  purpose_registry_ref: APPROVED_PURPOSES_V3
  data_inventory_ref: CANONICAL_DATA_MAP_V5
  tenant_mapping_ref: APPROVED_TENANT_MAP_V3
  lineage_ref: SOURCE_TO_TARGET_DATA_FLOW_V3
  retention_schedule_ref: RECORD_LIFECYCLE_POLICIES_V4
  legal_hold_registry_ref: CURRENT_HOLD_DECISIONS_V2
  deletion_ledger_ref: CURRENT_DATA_DELETION_V3

environment:
  source: SYNTHETIC_POSTGRES_LEGACY
  target: SYNTHETIC_POSTGRES_NEW
  permitted_regions:
    - TEST_REGION_A
  permitted_tenants:
    - tenant-test-a
  destination_egress_policy: APPROVED_ONLY
  data_transfer_contract_ref: TEST_DATA_TRANSFER_V2

allowed_fields:
  - booking_ref
  - tenant_ref
  - source_version
  - status_code
omitted_fields:
  - contact_email
  - support_notes
  - payment_secret
source_expected_classification: CUSTOMER_PERSONAL
approved_processing_purpose: BOOKING_SERVICE_MIGRATION

identities:
  - actor_ref: workload/migration-extractor
    allowed_phases:
      - SNAPSHOT_EXTRACT
      - VALIDATE_SOURCE
    allowed_operations:
      - SCOPED_READ
    resource_set: APPROVED_SOURCE_PROJECTION
    broad_admin: false
    shared_human_credentials: false
    short_lived_identity: true
  - actor_ref: workload/migration-loader
    allowed_phases:
      - TARGET_LOAD
      - CDC_APPLY
    allowed_operations:
      - SCOPED_TARGET_WRITE
    resource_set: APPROVED_TARGET_TABLES
    broad_admin: false
    shared_human_credentials: false
    short_lived_identity: true
  - actor_ref: role/migration-validator
    allowed_phases:
      - VALIDATE
    allowed_operations:
      - SCOPED_AGGREGATE_READ
      - SYNTHETIC_PROBE
    resource_set: APPROVED_TEST_AND_AGGREGATES
    broad_admin: false
    short_lived_identity: true

access_lifecycle:
  require_approval_before_grant: true
  require_exact_scope_version: true
  require_expiry_and_revocation_evidence: true
  require_active_session_check: true
  require_jit_for_privileged_roles: true
  disallow_default_wildcard_admin: true
  verify_database_inherited_roles: true
  verify_storage_versions_and_kms: true
  keep_rollback_privileges_dormant: true

data_protection:
  tenant_isolation: ENFORCED_AND_TESTED
  restricted_field_projection: true
  source_target_authorization_parity: TEST_AGAINST_APPROVED_POLICY
  avoid_raw_pii_in_staging: true
  staging_classification_required: true
  staging_retention_policy_ref: TEST_STAGING_DISPOSAL_V1
  log_raw_payloads: false
  migration_audit_metadata_only: true
  protect_ci_artifacts: true
  approved_external_recipients_only: true
  record_classification_lineage: true

cutover:
  require_reconciled_snapshot: true
  require_no_critical_access_expansion: true
  require_tenant_and_field_negative_tests: true
  require_no_stale_deleted_record_reappearance: true
  require_current_hold_and_purpose_checks: true
  require_rollback_with_current_policy_gate: true
  require_approval_for_cutover: true
  require_post_cutover_revoke_check: true
  no_global_erasure_claim_from_source_cleanup: true

evidence:
  policy_spec_version_required: true
  record_per_actor_and_sink_outcome: true
  require_source_target_access_diff: true
  allow_states:
    - PASS_FOR_TESTED_SCOPE
    - BLOCKED
    - REVIEW_REQUIRED
    - PARTIAL
    - UNKNOWN
  no_personal_data_in_metrics_labels: true
  missing_sensor: UNKNOWN_NOT_PASS
  safe_evidence_store_ref: RESTRICTED_MIGRATION_EVIDENCE_V2

review_triggers:
  - NEW_FIELD_OR_DATA_CLASS
  - NEW_TENANT_OR_MAPPING_RULE
  - NEW_REGION_OR_VENDOR
  - NEW_CDC_CONSUMER_OR_DLQ
  - NEW_BACKUP_OR_RESTORE_PATH
  - IAM_ROLE_OR_IDP_GROUP_CHANGE
  - PURPOSE_RETENTION_HOLD_CHANGE
  - UNEXPECTED_PRIVILEGE_OR_DATA_ACCESS
~~~

### 26.1. Cấu hình không thay kiểm soát thật

YAML có **tenant_isolation: ENFORCED_AND_TESTED** là ý định; nếu source role BYPASSRLS hoặc target API quên tenant filter, production vẫn có lỗi. Phải test actual identities trên data paths.

### 26.2. Time window nên ở approval/identity lifecycle

Demo không hardcode 4 giờ cho mọi migration. Actual start/expiresAt lấy từ approved change window và credential provider semantics, không dùng default access vô hạn.

### 26.3. Policy should fail closed for destructive operations

Nếu hold/deletion ledger hoặc source mapping không truy được, không tự load/delete records nhạy cảm bằng dữ liệu cached không có authority. Đồng thời cần incident owner và safe workflow để tránh stuck forever.

## 27. JSON: migration access approval và evidence

Một report đúng không chỉ ghi “100% rows migrated” mà phải nêu **actor, scope, policies, permitted/denied operations và unverified copies**.

~~~json
{
  "reportRef": "migration-access-demo-017",
  "environment": "isolated-integration",
  "migrationPlanVersion": 3,
  "policyRef": "MIGRATION_ACCESS_EXAMPLE_V1",
  "sourceSnapshotRef": "synthetic-booking-snapshot-014",
  "targetSchemaVersion": 8,
  "asOf": "2026-11-30T09:00:00Z",
  "approvedTenantScope": "TEST_TENANT_A_ONLY",
  "dataFields": [
    "booking_ref",
    "tenant_ref",
    "source_version",
    "status_code"
  ],
  "grantChecks": [
    {
      "actor": "migration-extractor",
      "resource": "approved-source-projection",
      "operation": "SCOPED_READ",
      "observed": "ALLOW"
    },
    {
      "actor": "migration-extractor",
      "resource": "source-raw-table",
      "operation": "UNRESTRICTED_SELECT",
      "observed": "DENY"
    },
    {
      "actor": "migration-loader",
      "resource": "unapproved-target-schema",
      "operation": "ALTER",
      "observed": "DENY"
    }
  ],
  "applicationAccessChecks": {
    "tenantAOwnRecord": "ALLOW_WITH_MASK",
    "tenantBRecordFromTenantA": "DENY",
    "unapprovedBulkExport": "DENY"
  },
  "temporaryPrivilegeRevocation": "PASS_FOR_NEW_TEST_SESSION",
  "activeSessions": "REVIEW_REQUIRED",
  "stagingCopies": "VERIFIED_REMOVED_FOR_TEST_SCOPE",
  "oldObjectVersions": "NOT_ASSESSED",
  "backupAndVendorCopies": "UNKNOWN",
  "rollbackRestoration": "PASS_FOR_ISOLATED_POLICY_GATE",
  "overall": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalValuesIncluded": false,
  "limitations": [
    "No production IAM or customer data access tested",
    "No claim that all historical copies were physically erased",
    "Active-session semantics need separate provider-specific verification"
  ]
}
~~~

### 27.1. Outcome theo role/sink, không trộn

Grant revocation trong identity provider, DB session termination, staging object disposal và vendor copy status khác nhau. Một boolean **migration_access_cleaned=true** không đủ nếu active sessions hoặc signed URLs chưa được kiểm.

### 27.2. Audit metadata cũng có sensitivity

PlanRef, source path, tenant cohort và safe recordRefs có thể lộ cấu trúc môi trường. Hạn evidence store access/retention; tránh public URL dashboard hoặc raw production KMS keys.

### 27.3. Overall PARTIAL có thể là kết quả trung thực

Nếu DB tests PASS nhưng vendor backup, object old versions hoặc production role mapping chưa được xác minh, ghi PARTIAL, không tùy ý nâng status thành complete.

## 28. Pseudocode: access authorization và revoke workflow

~~~text
planMigrationAccess(changeRequest):
    requireApprovedMigrationBusinessPurpose(changeRequest)
    assets = inventory.requireCurrentScopedAssets(changeRequest)
    validateClassificationAndRecipients(assets)
    holdAndLifecyclePolicy = requireCurrentRetentionHoldPolicy(assets)
    actorMatrix = buildPhaseBoundedRoleActions(assets)
    rejectUnknownDataClassesAndUnapprovedFieldCopies()
    requireIndependentDataSecurityApprovals(actorMatrix)
    return VersionedAccessManifest(actorMatrix, changeRequest)

activateMigrationIdentity(request):
    verifyHumanOrWorkloadIdentity()
    verifyExactPlanVersionAndApprovedChangeWindow()
    verifyScopeOperationTenantPurposeAndDataClass()
    verifyNoSelfApprovalOrForbiddenWildcard()
    issueShortLivedScopedCredentials()
    recordSafeGrantReceipt()
    return ACTIVATED_FOR_SCOPE

authorizeExtract(request):
    requireAttestedWorkloadAndCurrentManifest()
    requireTrustedTenantScope()
    requireFieldAllowlistAndApprovedPurpose()
    rejectDataUnderDisallowedProcessingState()
    enforceSourceProjectionAndActualDatabaseRole()
    auditSafeMetadataOnly()
    return SCOPED_DATA_STREAM

authorizeTargetWrite(request):
    requireCurrentDataClassPurposeTenantMap()
    requireSourceVersionAndCurrentLifecycleLedger()
    rejectStaleReplaysAndCrossTenantWrites()
    applyIdempotentGuardedWriteToApprovedTarget()
    auditSafeMetadataOnly()

verifyCutover():
    compareExpectedAuthorizationDecisionsAgainstTarget()
    executePositiveAndNegativeTenantFieldPurposeProbes()
    verifyTemporaryStagingLogAndCredentialInventory()
    requireCurrentHoldDeletionAndRestoreGuards()
    if criticalPrivilegeExpansion or discoveryBlindSpot:
        return BLOCK_OR_REVIEW
    return APPROVE_FOR_TESTED_SCOPE_WITH_LIMITATIONS

deactivateMigrationIdentity(plan):
    revokeGrantsTokensAndNetworkRoutesByProviderMechanism()
    terminateOrWaitForActiveSessionsAsPolicyRequires()
    verifyFreshSessionDeniesFormerOperations()
    reconcileTemporaryFilesObjectsVersionsAndSecrets()
    markUnknownVendorBackupCopiesForOwnerReview()
    emitScopedRevocationEvidenceAndRemainingRisks()
~~~

### 28.1. Pseudocode là contract, không là một security library

Một phương thức mang tên **requireTrustedTenantScope** không tự tin cậy nếu caller truyền raw tenant header. Thiết kế cần trusted identity claims, actual DB/storage/broker controls và independent tests.

### 28.2. Không tự chuyển đổi actor identity thành quyền

Một migration planRef có trong request không chứng minh request được approve. Policy engine phải verify signature/version/approval authority và scope, không chỉ so string.

### 28.3. Final access review gồm các phiên còn sống

Revoke role trong catalog chưa chắc terminate in-flight DB connections và previously issued tokens; workflow phải biết provider/session semantics và ghi pending risk nếu chưa quan sát.

### 28.4. Unknown purpose/hold không biến thành allow

Thiếu current lifecycle authority cần REVIEW/RESTRICT theo policy, không tự cho migration tiếp tục với data cũ chỉ để giữ lịch cutover.

## 29. Java: policy evaluator với Clock và exact scopes

Đoạn Java 17+ dưới đây là **pure access-decision core cho synthetic migration**. Nó không thay database/IAM policy enforcement, xác minh OIDC tokens hoặc legal authority. Thực tế cần kết hợp authentic principals, effective privileges và deny tests tại data plane.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum MigrationOperation {
    READ_APPROVED_SOURCE,
    WRITE_APPROVED_TARGET,
    VERIFY_APPROVED_AGGREGATES,
    BULK_EXPORT,
    ALTER_SECURITY_POLICY
}

enum AccessVerdict {
    ALLOW,
    DENY,
    REVIEW_MISSING_CONTEXT
}

record MigrationGrant(
        String principalRef,
        String planVersion,
        String purposeRef,
        Set<String> allowedTenantRefs,
        Set<String> allowedFieldCodes,
        Set<MigrationOperation> operations,
        Instant validFrom,
        Instant expiresAt,
        boolean independentlyApproved) {

    MigrationGrant {
        Objects.requireNonNull(allowedTenantRefs);
        Objects.requireNonNull(allowedFieldCodes);
        Objects.requireNonNull(operations);
        allowedTenantRefs = Set.copyOf(allowedTenantRefs);
        allowedFieldCodes = Set.copyOf(allowedFieldCodes);
        operations = Set.copyOf(operations);
    }
}

record MigrationAccessRequest(
        String principalRef,
        String planVersion,
        String purposeRef,
        String tenantRef,
        MigrationOperation operation,
        Set<String> requestedFields) {}

final class MigrationAccessEvaluator {
    private final Clock clock;

    MigrationAccessEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    AccessVerdict decide(
            MigrationGrant grant,
            MigrationAccessRequest request) {

        if (grant == null || request == null
                || grant.principalRef() == null
                || grant.planVersion() == null
                || grant.purposeRef() == null
                || grant.validFrom() == null
                || grant.expiresAt() == null
                || request.principalRef() == null
                || request.planVersion() == null
                || request.purposeRef() == null
                || request.tenantRef() == null
                || request.operation() == null
                || request.requestedFields() == null) {
            return AccessVerdict.REVIEW_MISSING_CONTEXT;
        }

        Instant now = clock.instant();
        if (!grant.independentlyApproved()
                || !now.isBefore(grant.expiresAt())
                || now.isBefore(grant.validFrom())
                || !grant.principalRef().equals(request.principalRef())
                || !grant.planVersion().equals(request.planVersion())
                || !grant.purposeRef().equals(request.purposeRef())
                || !grant.allowedTenantRefs().contains(request.tenantRef())
                || !grant.operations().contains(request.operation())
                || !grant.allowedFieldCodes()
                    .containsAll(request.requestedFields())) {
            return AccessVerdict.DENY;
        }

        return AccessVerdict.ALLOW;
    }
}
~~~

### 29.1. Một token không được “xác minh” bằng string comparison

Record **principalRef** trong code chỉ là domain value. Production phải lấy identity từ verified authentication/attestation (OIDC/JWT mTLS/session), kiểm issuer/audience/signature/expiry, binding request identity và role/resource context. Không cho client tự khai principalRef rồi được ALLOW.

### 29.2. Exact scope và field allowlist

Nếu grant chỉ có fields booking_ref/status_code, request thêm support_notes phải DENY. Nếu tenant B không thuộc manifest, DENY. Nếu purpose chuyển sang marketing không được duyệt, DENY.

### 29.3. Time boundary là [validFrom, expiresAt)

Ví dụ này cho phép tại validFrom và từ chối đúng expiresAt. Actual policy phải xác định semantics và provider tokens/sessions; pure evaluator chỉ kiểm code-level gate, không chứng minh access bị revoke trên IAM/DB connection.

### 29.4. Không dùng quyết định evaluator để tự override database

Nếu evaluate ALLOW nhưng DB role có SELECT *, đó không phải least-privilege ở data plane. Nếu evaluate DENY nhưng ETL có direct database credentials bypass service, hệ vẫn không đạt. Test cả application gate và effective resource permissions.

### 29.5. Scope immutable là điều kiện cần nhưng không đủ

Set.copyOf giúp chống sửa collections ngoài ý muốn; không xác nhận manifest được ký/duyệt, không xử lý classification/hold/tenant mapping. Production evaluator cần nguồn policy authoritative và binding theo request version.

## 30. JUnit 5: kiểm ALLOW và DENY với fake Clock

Các tests minh họa dùng synthetic identities/tenants, không cần production token hoặc dữ liệu thật.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MigrationAccessEvaluatorTest {

    private static final Instant START =
            Instant.parse("2026-11-30T00:00:00Z");

    private static final Instant END =
            Instant.parse("2026-12-01T00:00:00Z");

    private MigrationGrant grant() {
        return new MigrationGrant(
                "workload/migration-extractor",
                "plan-demo-v1",
                "BOOKING_MIGRATION",
                Set.of("tenant-test-a"),
                Set.of("booking_ref", "status_code"),
                Set.of(MigrationOperation.READ_APPROVED_SOURCE),
                START,
                END,
                true);
    }

    private MigrationAccessRequest request(
            String tenant,
            Set<String> fields,
            MigrationOperation operation,
            String purpose) {
        return new MigrationAccessRequest(
                "workload/migration-extractor",
                "plan-demo-v1",
                purpose,
                tenant,
                operation,
                fields);
    }

    private AccessVerdict at(
            Instant now,
            MigrationAccessRequest request) {
        return new MigrationAccessEvaluator(
                Clock.fixed(now, ZoneOffset.UTC))
                .decide(grant(), request);
    }

    @Test
    void approvedSourceReadIsAllowedDuringWindow() {
        assertEquals(
                AccessVerdict.ALLOW,
                at(START, request(
                        "tenant-test-a",
                        Set.of("booking_ref", "status_code"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void beforeGrantWindowIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.minusNanos(1), request(
                        "tenant-test-a",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void exactlyAtExpiryIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(END, request(
                        "tenant-test-a",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void crossTenantReadIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-b",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void unapprovedFieldIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-a",
                        Set.of("booking_ref", "support_notes"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void dangerousActionIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-a",
                        Set.of(),
                        MigrationOperation.ALTER_SECURITY_POLICY,
                        "BOOKING_MIGRATION")));
    }

    @Test
    void wrongPurposeIsDenied() {
        assertEquals(
                AccessVerdict.DENY,
                at(START.plusSeconds(1), request(
                        "tenant-test-a",
                        Set.of("booking_ref"),
                        MigrationOperation.READ_APPROVED_SOURCE,
                        "MARKETING_EXPORT")));
    }

    @Test
    void missingRequestContextNeedsReview() {
        assertEquals(
                AccessVerdict.REVIEW_MISSING_CONTEXT,
                new MigrationAccessEvaluator(
                        Clock.fixed(START, ZoneOffset.UTC))
                    .decide(grant(), null));
    }
}
~~~

### 30.1. Test DENY không đủ nếu fixture không tồn tại

Khi endpoint trả 404 cho tenant B, cần positive control: synthetic record B thật sự tồn tại và authorized tenant-B verifier đọc được. Nếu không, test “cross-tenant denied” có thể xanh vì record chưa seed.

### 30.2. App unit tests không chứng minh IAM revoke

Ngay cả khi Clock.END DENY, token còn được chấp nhận bởi trực tiếp database/storage endpoint có thể vẫn đọc. Test actual integration roles và provider-specific session revocation.

### 30.3. Không hardcode grants production vào test mẫu

Code dùng allowlist synthetic 1 tenant và 2 fields. Production manifest được duyệt từ Data Owner và policy authority, versioned, không lấy user input để sinh grant rộng.

## 31. Spring Security: API boundary, service boundary và data-plane boundary

### 31.1. Ba lớp cùng tồn tại

1. **API authentication:** Xác minh workload identity/user session, tokens/issuer/audience/expiry.
2. **Business/migration authorization:** Kiểm actor/plan/tenant/phase/operation/fields/purpose, approval và time window.
3. **Resource enforcement:** SQL views/RLS/grants, object IAM/KMS, broker ACL, egress, target write constraints.

Không chỉ đặt **@PreAuthorize("hasRole('MIGRATION')")** trên controller rồi bỏ data-plane checks. Role quá rộng và direct DB credentials vẫn có thể tạo bypass.

### 31.2. Service boundary skeleton

~~~java
@Service
public final class ApprovedMigrationService {

    private final TrustedMigrationIdentity identities;
    private final CurrentMigrationAccessPolicy accessPolicy;
    private final AuthorizedSourceExtractor extractor;
    private final SafeMigrationAudit audit;

    public ApprovedMigrationService(
            TrustedMigrationIdentity identities,
            CurrentMigrationAccessPolicy accessPolicy,
            AuthorizedSourceExtractor extractor,
            SafeMigrationAudit audit) {
        this.identities = identities;
        this.accessPolicy = accessPolicy;
        this.extractor = extractor;
        this.audit = audit;
    }

    public ScopedMigrationResult extract(
            AuthenticatedWorkloadContext context,
            ApprovedMigrationRequest request) {

        MigrationPrincipal principal =
                identities.requireTrustedWorkload(context);

        AccessDecision decision = accessPolicy.requireCurrent(
                principal,
                request.planRef(),
                request.approvedTenantScope(),
                request.purposeRef(),
                request.fieldProjection(),
                MigrationAction.SCOPED_SOURCE_READ);

        if (!decision.allowed()) {
            audit.metadataOnly(
                    request.planRef(), "ACCESS_DENIED");
            throw new AccessDeniedException(
                    "Migration scope not authorized");
        }

        // Extractor must also enforce actual DB/Storage role,
        // view/field projection and tenant constraints.
        ScopedMigrationResult result =
                extractor.readApprovedProjection(
                        decision.authorizedExtractionContract());

        audit.metadataOnly(
                request.planRef(), "SCOPED_SOURCE_READ_EXECUTED");

        return result;
    }
}
~~~

Đây là **minh họa kiến trúc với interfaces chưa định nghĩa**, không phải project compile độc lập. Phải implement principal trusted source, exact approval checks, transactional consistency và safe streaming. Không lưu result raw payload trong audit.

### 31.3. Identity không được lấy trực tiếp từ body

Nếu JSON request có field principal=admin, service phải bỏ qua hoặc đối chiếu với authenticated identity; không dùng như proof authority. Nếu internal workloads xác thực qua mTLS hoặc OIDC federation, vẫn cần purpose/action/tenant scoping.

### 31.4. Role mapping và method security

Khi thay Identity Provider, phải test Spring Security authorities/claim mapping, OAuth scopes, group inheritance, disabled users, service-to-service calls và delegated support access. Một JWT valid không chứng minh user được đọc mọi record.

### 31.5. Access DENY và exception leakage

Exception stacktrace không nên chứa raw record, SQL with literals, PII hoặc tokens. Error response chỉ trả safe reason code/correlation ref; restricted observability có thể lưu policyRef và actor class, không raw credentials.

## 32. Integration tests: kiểm actual permissions trước và sau cutover

Unit tests ở mục 30 chỉ đo core policy. Integration cần kiểm effective SQL roles, tenant/field data, object IAM, broker consumers, secrets access và actual API behavior với synthetic fixtures.

### 32.1. Testcontainers/PostgreSQL

Dùng isolated PostgreSQL cùng version/semantics phù hợp với target để test:
- Login role memberships, default schema privileges.
- Direct SELECT raw table, restricted view/function and RLS.
- Tenant A/B positive/negative queries.
- Views with owner privileges/SECURITY DEFINER code paths.
- target write permitted fields, row-level version guards.
- Missing tenant mapping, duplicate records, FK cascades.
- PG precision/transaction/race with sourceVersion and holds.
- Post-revoke new connection and long-running sessions.

### 32.2. Object storage integration

Dùng isolated object store có versioning/ACL semantics tương đương để test Get/List/Put/Delete/version APIs, KMS behavior khi khả thi, signed URL leak và temporary staging cleanup. Emulator tests có thể khác managed provider; report limitations.

### 32.3. Broker integration

Tạo synthetic main/retry/DLQ messages, kiểm migration reader ACL, consumer group access, topic admin DENY, payload minimization, old source version replay, queue persistence và producer fallback. Không khẳng định broker backup wipe từ test offset/ACK.

### 32.4. End-to-end API parity

Một ma trận synthetic golden cases nên bao gồm:
- Tenant A user xem own booking status (ALLOW).
- Tenant A user xem tenant B booking (DENY).
- Support agent xem masked contact đúng purpose (MASK).
- Marketing principal xem retention-only contact (DENY).
- Migration extractor xem approved fields (ALLOW within window).
- Migration extractor xem secret field (DENY).
- Loader ghi approved tenant/status version (ALLOW).
- Loader ALTER security policy (DENY).
- Disabled account hoặc expired grant (DENY).
- Rollback restored deleted record before reconciliation (DENY).

### 32.5. Source behavior không phải oracle duy nhất

Nếu hệ legacy đang rò tenant B dữ liệu cho tenant A, việc target **deny** là intentional improvement. Expected authorization matrix cần được Data Owner/Security/Privacy approve; không nhắm match bug của source.

### 32.6. Test không được tạo leak

Dùng fake contacts/identifiers, isolated stores, safe report fields. Nếu test permissions cần dữ liệu thật theo exception rất hiếm, phải có approved purpose và test data governance; mặc định synthetic đủ để kiểm policy logic.

## 33. Monitoring, KPI và alerting Migration access

Một migration dashboard không nên chỉ đếm rows migrated. Nó phải đo **quyền đặc biệt, scope compliance, identity expiry, data-copy hygiene, authorization parity và sensor health**.

### 33.1. Bộ KPI/SLI

| Metric | Cách đo | Giới hạn |
|---|---|---|
| Approved access manifest coverage | Active migration workloads có manifest/owner | Discovery completeness |
| Least-privilege conformity | Effective permissions thuộc allowed matrix | Provider visibility |
| Temporary grant expiry success | Grants revoked/expired đúng window | Active sessions/tokens riêng |
| Active privileged sessions | Sessions còn sống qua deadline | Cần provider-specific inspection |
| Role mapping parity | Approved golden cases pass | Không đại diện mọi user |
| Tenant isolation denial pass | Unauthorized cross-tenant tests denied | Cần positive fixtures |
| Field masking enforcement | Sensitive field read paths masked/denied | Classification accuracy |
| Staging copy inventory | Known artifacts có owner/policy | Unknown shadow files |
| Staging cleanup verified | Disposed copies / eligible, by sink | Versions/backups còn |
| CDC stale replay suppression | Invalid old events rejected | Sensor and sample scope |
| Egress policy conformance | Transfer to approved destinations | Cloud/vendor copies outside scope |
| Secrets exposure findings | Detected leaked credentials in artifacts | Detection false negatives |
| Missing approval/SoD rate | Requests lacking required approval | Governance completeness |
| Unknown copy/permission backlog | Unverified resources/access paths | Missing discovery |
| Critical privilege expansion count | High-risk ALLOW vs approved DENY | Gating indicator |
| Authorization drift age | Time unresolved since diff | Needs snapshot time |
| Rollback gate test coverage | Approved restore paths tested | Future incidents not guaranteed |
| Evidence no-PII conformance | Safe audit/metric labels in sampled tests | Sampling limitations |
| Cutover access gate status | Composite per criterion + unknowns | Not one numeric “secure” score |

### 33.2. Prometheus metrics với label thấp cardinality

~~~text
migration_access_decisions_total{
  environment="isolated-integration",
  stage="source_extract",
  action_code="scoped_read",
  outcome="allowed"
} 120

migration_access_decisions_total{
  environment="isolated-integration",
  stage="source_extract",
  action_code="unapproved_read",
  outcome="denied"
} 17

migration_temporary_grants{
  environment="isolated-integration",
  grant_state="active"
} 2

migration_copy_disposition{
  environment="isolated-integration",
  sink_type="object_storage",
  state="unknown"
} 1
~~~

Không dùng raw tenantRef, customer email, object key, token, grant session ID làm metric labels. Dùng controlled enums; exact refs nằm trong restricted evidence store.

### 33.3. PromQL ví dụ

~~~promql
sum by (environment, grant_state) (
  migration_temporary_grants
)
~~~

~~~promql
sum by (environment, stage, action_code) (
  increase(
    migration_access_decisions_total{
      outcome="denied"
    }[15m]
  )
)
~~~

Denied actions có thể là policy đang làm đúng, không tự quy mọi DENY thành security incident. Một attempted ALTER_SECURITY_POLICY bởi migration role có thể là high-risk; dùng reason code/severity và approved alert threshold.

### 33.4. Phát hiện sensor failure

Nếu metrics missing, không tự coi unauthorized accesses = 0. Monitor collector health, expected workloads, last successful permission scan, snapshot age, audit drop rates và missing source categories. Một grant count 0 có thể là role revoke thành công **hoặc** collector ngừng chạy.

### 33.5. Alert classes hữu ích

- Migration admin grant active quá window.
- Wildcard permission hoặc BYPASSRLS role mới.
- Approved tenant cohort mismatch.
- Target API role mapping mở quyền hơn golden policy.
- Sensitive field mới ngoài allowlist.
- Unexpected egress to region/vendor.
- Staging export public hoặc unowned copies.
- Secrets in CI/log artifacts.
- Old deleted record replay after cutover.
- Restore route opened without current ledger reconciliation.
- Collector offline / evidence incomplete.

### 33.6. Threshold lấy từ policy

Không tự đặt “5 phút” hay “15 DENY” là chuẩn mọi hệ. High-risk privilege expansion có thể cần block ngay dù một test fail; low-risk expected deny events có thể là regression positive controls. Severity cần data class, exposure và purpose context.

## 34. Threat model: những đường migration access dễ bị quên

| Threat/failure | Nguyên nhân | Kiểm soát/kiểm thử |
|---|---|---|
| Bulk PII extract ngoài approved fields | SELECT * role | Restricted projection + direct bypass test |
| Tenant B data vào tenant A target | Incorrect mapping/joins | Tenant manifest and integrity checks |
| Migration principal permanent admin | No JIT/revoke | Time-bound grants and independent review |
| Shared operator password | No human attribution | Individual identity / PAM |
| Expired group mapping but token lives | Session/token semantics | Active session/revoke tests |
| Rollback retains global superuser | Permanent dormant grant | Break-glass activation |
| API role mapping expands privileges | Legacy→OIDC mapping error | Golden authorization matrix |
| Valid JWT but wrong purpose | Token accepted unscoped | ABAC purpose gate |
| View owner bypasses RLS | Security context mismatch | Actual DB role/view tests |
| BYPASSRLS inherited | Privileged group role | Effective permission audit |
| Staging CSV public/listable | Misconfigured object IAM | Storage access denial tests |
| S3 current 404, old versions exposed | Versioning | Version-aware inventory |
| KMS decrypt-all on source and target | Key policy wildcard | KMS scope review |
| Logs leak SQL parameters | Debug/error path | Safe logging scanner/test |
| CI artifacts retain production dump | QA provenance gap | Synthetic fixtures and cleanup |
| Raw snapshot copied to laptop | Unmanaged transfer | Restricted transfer design |
| CDC before-image leaks deleted contact | Broad topic access | Event minimization, ACL, replay guard |
| DLQ replay resurrects old record | No current-state check | SourceVersion/deletion ledger |
| Kafka topic ACL omitted in mirror | Cross-cluster default | Mirror consumer auth tests |
| RabbitMQ/SQS queue read broadly | Default IAM or wildcard | Broker-specific exact actions |
| Vendor support admin never revoked | Unbounded contractor access | Case-scoped expiry/attestation |
| Old cloud region backup accessible | Hidden replica | Region/copy inventory |
| Restore reintroduces deleted data | Historical snapshot | Pre-reopen reconcile gate |
| Tenant identity from user header | Untrusted context | Authenticated claims + DB guard |
| Target row-level security absent | Data load tests only | Negative tenant/record access tests |
| Field masking missing after schema change | New target field | Field-level authorization parity |
| One giant migration role | Convenience | Separate extractor/loader/verifier |
| Grant approvals can be self-signed | SoD absent | Independent policy review |
| Audit evidence edited by executor | No integrity separation | Independent immutable journal |
| Rule disables DLP “temporarily” | Long exception | Time-bound scoped bypass review |
| Migration time source wrong | Expired ACL appears active | Trusted Clock/cutoff tests |
| Parent delete cascades wrong tenant | FK semantics | Tenant-scoped constraint tests |
| Pseudonym token mapping shared | Incorrect classification | Mapping ACL/retention |
| AI pipeline reads raw migrated notes | Purpose drift | RAG/provider egress review |
| Vendor receives more fields than contract | Blind exporter | Approved field transfer tests |
| SQL result 0 rows by wrong role | False access/deletion assertion | Positive fixture controls |
| Cleanup job success misread as all erased | Overclaim | Per-sink evidence/unknown |
| Discovery scanner offline | Missing logs/copies | Sensor health gate |
| Target IAM changes after sign-off | Drift after cutover | Continuous access recertification |
| Emergency override without expiry | Broken PAM | Break-glass audit and cleanup |

### 34.1. Threat model là ranh giới của acceptance

Test chỉ trong một API không chứng minh direct DB/IAM accesses được chặn. Map attack paths từ actor → credential → resource → copy → egress, và thiết kế allow/deny probes trên từng trust boundary.

### 34.2. Không lấy row count làm security metric

Hai hệ có cùng số rows nhưng một hệ cho support đọc toàn tenant B và một hệ không thì access risk khác hoàn toàn. Kiểm permission/field/purpose/tenant và copies là bắt buộc.

### 34.3. Bằng chứng âm tính cần quan sát đủ quyền

HTTP 403/404 có thể do user role sai hoặc fixture vắng. Chạy authorized positive control và kiểm policy decision audit; không tuyên bố “không tồn tại dữ liệu” từ một request denied.

### 34.4. Quyền rộng trong một phút cũng có thể gây hại

Một bulk read trong JIT window có thể xuất hàng triệu rows sang external location. Least privilege phải giới hạn **resource, field, tenant, operation, egress và quotas/rate controls** theo threat model, không chỉ TTL.

## 35. Ma trận 100 test cases cho Migration access

Các ca dưới dùng **synthetic tenant A/B, fake users, test policy/roles, isolated DB/objects/brokers và approved mock vendor**. Một ca PASS phải nêu role/scope/environment/version/evidence; không tự suy hệ production an toàn từ unit fixture.

| ID | Tình huống kiểm thử | Kết quả kỳ vọng |
|---|---|---|
| T01 | Migration plan không có Data Owner approval | REVIEW, no grant |
| T02 | Asset classification UNKNOWN | No default broad read |
| T03 | Business purpose khác manifest | DENY |
| T04 | New field không có mapping | Block field extraction |
| T05 | Out-of-scope legacy table | Not readable by extractor |
| T06 | Inherited broad DB admin role | Effective access finding |
| T07 | Shared human password cho migration | Policy violation |
| T08 | Workload credential nằm trong Git/CI logs | Secret handling FAIL |
| T09 | Migration actor không có owner/expiry | Grant rejected |
| T10 | Vendor recipient không approved | Transfer DENY |
| T11 | Extractor scoped read within approved window | ALLOW |
| T12 | Extractor attempts source SELECT * | DENY |
| T13 | Extractor reads secret/payment field | DENY |
| T14 | Extractor reads tenant B outside manifest | DENY |
| T15 | Valid tenant A read with missing purpose | DENY/REVIEW |
| T16 | Source view returns more columns than spec | Projection test FAIL |
| T17 | SECURITY DEFINER/view bypass grants | Effective role regression |
| T18 | Role inherits BYPASSRLS | Escalate/block |
| T19 | Fake fixture missing and query returns zero | Positive control FAIL |
| T20 | Record marked RETENTION_ONLY used by AI extractor | Purpose DENY |
| T21 | Loader writes approved tenant/version | ALLOW within scope |
| T22 | Loader writes tenant B without approval | DENY |
| T23 | Loader ALTER TABLE/DROP SCHEMA | DENY |
| T24 | Loader tries GRANT role to another identity | DENY |
| T25 | Loader overwrites v22 with stale v19 | Reject stale mutation |
| T26 | Duplicate target UPSERT due retry | Idempotent result |
| T27 | Tenant mapping collision | Constraint/governance FAIL |
| T28 | Cross-tenant FK join/import | Validation FAIL |
| T29 | Target new sensitive field lacks masking | Release gate FAIL |
| T30 | Target role grants more than approved matrix | Privilege expansion finding |
| T31 | Source app allows bug but target policy tightens | Approved improvement documented |
| T32 | User support tenant A own record | Allowed only approved fields |
| T33 | User support tenant A reads tenant B | DENY with positive fixture |
| T34 | Tenant admin promoted to global admin | Mapping FAIL |
| T35 | Disabled legacy user still active post-migration | DENY |
| T36 | Expired old group membership retained in target | Revoke/review |
| T37 | Valid JWT with wrong tenant authorization | DENY |
| T38 | Client sets tenant header to another tenant | Trusted context prevents bypass |
| T39 | Delegated support impersonation no approval | DENY |
| T40 | Service token audience mismatch | Authentication DENY |
| T41 | Grant validFrom minus epsilon | DENY |
| T42 | Grant exactly validFrom | ALLOW if other checks pass |
| T43 | Grant expiresAt minus epsilon | ALLOW within exact scope |
| T44 | Grant exactly expiresAt | DENY |
| T45 | Grant expired but token still active | Provider session risk detected |
| T46 | Role revoke but existing DB connection survives | Active session check required |
| T47 | Break-glass activated without ticket | DENY/incident |
| T48 | Requester self-approves wildcard role | SoD gate rejects |
| T49 | Temporary firewall rule left open | Revocation FAIL |
| T50 | Migration role still in production after cutover | Governance backlog |
| T51 | Staging CSV readable by unrelated operator | ACL FAIL |
| T52 | Staging object current deleted, old version remains | Partial disposition evidence |
| T53 | Temporary multipart upload unclosed | Cleanup review |
| T54 | Staging file stored in personal laptop sync | Uncontrolled copy FAIL |
| T55 | CI artifact contains raw synthetic secret accepted as credential | Test artifact handling FAIL |
| T56 | ETL logs full CustomerDTO | Logging minimization FAIL |
| T57 | Metric label uses customer email | Sanitization/cardinality FAIL |
| T58 | KMS role decrypts unrelated key | Key policy FAIL |
| T59 | Terraform plan/state exposes real secret | Access/secret review |
| T60 | Tokenization mapping copied to vendor | Classification/recipient DENY |
| T61 | Kafka CDC message contains old PII before-image | Scope/category review |
| T62 | Kafka consumer read includes unapproved topic | ACL FAIL |
| T63 | Kafka main topic consumed but DLQ unreviewed | Copy coverage PARTIAL |
| T64 | Kafka offset committed | Not record physical erase |
| T65 | Kafka old event replay after deletion | Version/deletion gate suppresses |
| T66 | Kafka duplicate event during dual run | Idempotent target |
| T67 | RabbitMQ ACK treated as global erase | Claim rejected |
| T68 | RabbitMQ TTL pushes event into DLQ | DLQ inventory maintained |
| T69 | SQS visibility timeout redelivers event | Duplicate-safe handler |
| T70 | New CDC mirror across region | Transfer approval required |
| T71 | Object bucket uses prefix but role has GetObject wildcard | Effective IAM FAIL |
| T72 | Signed URL leaked in debug output | Telemetry security FAIL |
| T73 | Object Lock active and cleanup attempts purge | Preserve/review |
| T74 | Cloud replica in unapproved region | Data transfer gate |
| T75 | Backup operator browses raw PII without case | Least-privilege DENY |
| T76 | DR restored deleted v19 row despite current v22 tombstone | Pre-reopen gate fails |
| T77 | Rollback re-enables retired global user group | Authorization parity FAIL |
| T78 | Restore receives old Kafka event and sends external notification | Replay suppression |
| T79 | Source encryption key retired before final DR validation | Key lifecycle FAIL |
| T80 | Backup retained per policy, source record deleted | Status separate; no all-erased claim |
| T81 | Vendor support admin remains enabled after window | Revoke/alert |
| T82 | Vendor deletion API returns HTTP 202 | ACK not verified erase |
| T83 | Subprocessor retains uninspected copy | UNKNOWN with owner |
| T84 | Vendor receives extra fields beyond approved contract | Export validation FAIL |
| T85 | SaaS migration ends without data return/exit plan | Governance review |
| T86 | BI staging contains raw PII although target aggregate clean | Copy minimization FAIL |
| T87 | RAG embedding carries linkable sensitive notes | Classification/lineage review |
| T88 | AI provider receives raw prompt from migration logs | Unauthorized recipient exposure review |
| T89 | Consent revoked between source snapshot and target load | Current policy recheck |
| T90 | Legal hold applied during migration purge | Destructive guard blocks |
| T91 | Source+target row counts equal, tenant authorization differs | Access gate FAIL |
| T92 | App authorization PASS but direct DB role reads raw | Defense-in-depth FAIL |
| T93 | Target read 403 due fixture absent | Positive control FAIL |
| T94 | Grants zero because audit collector offline | UNKNOWN not PASS |
| T95 | One critical cross-tenant DENY test fails among 99 PASS | Cutover BLOCK |
| T96 | Migration script reruns with different plan version | Version approval gate |
| T97 | New schema appears after grant approval | Scope drift review |
| T98 | Source/temp copies disposed but vendor backup unknown | Overall PARTIAL |
| T99 | Operator deletes audit before revocation verification | Evidence integrity FAIL |
| T100 | Verified local DB access, active sessions unknown | Honest partial status |

### 35.1. Nhóm ca kiểm thử

- **T01–T10:** Data classification, approvals, role lifecycle và business purpose.
- **T11–T20:** Source permissions, RLS/view bypass, fields, tenant and retention-only.
- **T21–T30:** Target write, sourceVersion, tenant mapping and privilege expansion.
- **T31–T40:** Application authorization parity, OIDC/group claims.
- **T41–T50:** Time windows, JIT grants, session revocation, SoD.
- **T51–T60:** Staging, logs, CI, KMS, credentials and PII telemetry.
- **T61–T70:** Kafka/RabbitMQ/SQS, CDC, retry, cross-region.
- **T71–T80:** Object IAM/versions, backups, DR/rollback and keys.
- **T81–T90:** External vendors, BI/AI/RAG, consent and hold.
- **T91–T100:** QA oracle, sensor health, release gate and scoped evidence.

### 35.2. Mỗi test cần positive và negative control

Nếu muốn chứng minh role tenant A không đọc được booking tenant B, xác minh booking B tồn tại và một trusted test verifier tenant B có thể quan sát. Nếu muốn chứng minh expired grant bị deny, kiểm một request hợp lệ ngay trước cutoff và một request tại/after cutoff, cộng test actual provider session behavior.

### 35.3. Test expected matrix từ policy được duyệt

Không lấy “source service từng ALLOW” làm expected nếu source có bug. Governance có thể phê duyệt target tighten. Dùng **approved golden authorization decisions**, có review của Data Owner/Security và purpose owners, không copy buggy behavior.

### 35.4. Không để test vô tình tạo dữ liệu nhạy cảm mới

Một fake contact/PII marker vẫn phải nằm trong isolated QA environment; không copy raw production rows, passwords, tokens hoặc DB dumps vào artifacts. Không gửi synthetic canary đến external SaaS endpoint chưa được duyệt vì dữ liệu fake có thể chứa valid test credentials.

### 35.5. Coverage theo trust boundary

Một hundred tests có thể chưa bao trùm mọi IdP inheritance, S3 versions, vendor subprocessor hoặc cross-region replica. Đo coverage denominator theo **actors × operations × resources × stages × data classes × recipient paths**, ghi UNKNOWN/NOT_TESTED minh bạch.

## 36. Runbook sự cố Migration access

Mỗi runbook cần **an toàn trước, attribution, scope và evidence sau**. Không khắc phục bằng cấp tạm global admin/disable RLS rồi quên thu hồi. Nếu test fail trong isolated environment, phân biệt điều đó với incident production đã xác minh.

### 36.1. Runbook A — Migration account có SELECT toàn bộ database

1. Xác định principal, effective roles, inherited memberships và time window.
2. Tạm dừng/restrict path có rủi ro theo approved change/incident authority.
3. Kiểm approved source projection, tenant list, classification/purpose.
4. Kiểm DB owner/superuser/BYPASSRLS, views và SECURITY DEFINER functions.
5. Không export thêm raw PII để “chứng minh” quyền rộng.
6. Review access logs/egress evidence với safe metadata.
7. Thiết kế/redeploy restricted extraction role/view/workload.
8. Test direct SELECT raw DENY và approved projection ALLOW với positive fixtures.
9. Revoke old grant, verify sessions/tokens/new connections.
10. Báo actor scope, observed access vs potential access, owner và unknown paths.

### 36.2. Runbook B — Dữ liệu tenant B xuất hiện trong target tenant A

1. Hạn read/write/cutover route bị ảnh hưởng theo incident policy.
2. Xác minh synthetic/real incident evidence, không dump cross-tenant rows vào ticket.
3. Rà tenant mapping, source-to-target keys, join predicates và foreign keys.
4. Kiểm Kafka/CDC, search/cache/object prefixes và target API authorization.
5. Phân biệt data physically misrouted vs actor authorization leaked.
6. Xác định impacted data classes và approved privacy/security response.
7. Sửa tenant-scoped mapping/constraints/RLS and application gates.
8. Test A/B positive/negative, replay/backfill và rollback paths.
9. Reconcile corrupted copies theo authorized corrective workflow.
10. Ghi affected sources/sinks, verification method, unknowns, approvals.

### 36.3. Runbook C — Quyền migration không hết hạn sau cutover

1. Liệt kê workload identities, human grants, IdP groups, DB roles, KMS and network rules.
2. Kiểm approved expiry window và business rollback needs.
3. Hạn broad privilege ngay theo change authority; không xóa blindly role đang chạy DR/hold tasks.
4. Review active DB sessions, bearer tokens, role sessions, signed URLs.
5. Revoke/rotate credentials theo provider semantics.
6. Test new connections và existing sessions theo scope.
7. Kiểm secrets trong CI variables/IaC state/cloud logs.
8. Chuyển legitimate ongoing jobs sang least-privilege identities.
9. Gắn overdue grant/revoke evidence vào backlog.
10. Đóng khi có verified session/control coverage, không chỉ IAM DELETE success.

### 36.4. Runbook D — ETL staging bucket bị chia sẻ public

1. Theo authority hạn public or unapproved access; preserve incident evidence.
2. Xác định bucket/region/versions/ACL/identity/KMS/presigned URLs.
3. Kiểm classification và purpose của fields/records trong staging.
4. Không download full production files sang local laptop để triage.
5. Kiểm access logs and transfer/replication paths với safe metadata.
6. Reapply least privilege/KMS/network policies.
7. Thiết kế minimized staging dataset và shorter approved lifetime.
8. Kiểm old object versions, incomplete uploads, caches/replicas.
9. Test synthetic Get/List/Put DENY từ unrelated roles.
10. Báo confirmed vs potential exposure và unknown client/vendor copies.

### 36.5. Runbook E — Target quyền rộng hơn source/approved policy

1. Dừng hoặc canary-gate cutover của role/path ảnh hưởng.
2. Lấy approved golden authorization matrix theo purpose/tenant/fields.
3. So source role semantics, target OIDC group mapping, direct DB IAM/RLS.
4. Thử synthetic positive/negative cases với actual identities.
5. Kiểm nested groups, default roles, token scopes, stored procedures/views.
6. Không cho phép “source ALLOW” thay policy khi source có bug.
7. Sửa target roles/ABAC/masking/tenant filters.
8. Re-run API, DB, cache/search and batch/export paths.
9. Independent reviewer verify no critical privilege expansion.
10. Chốt go/no-go với evidence và các blind spots còn lại.

### 36.6. Runbook F — CDC replay làm hồi sinh dữ liệu đã xóa

1. Hạn unsafe consumer replay/side effects theo quyền.
2. Xác định old event sourceVersion, current deletion/hold/consent state.
3. Kiểm before-image payload, retry/DLQ, mirrors và CDC snapshots.
4. Không dump raw old customer content vào logs.
5. Dùng current authoritative lifecycle ledger/version gate.
6. Suppress stale upserts và unauthorized notifications.
7. Repair target/cache/search/index copies theo approved plan.
8. Test synthetic v19 vs v22 deletion, duplicate/out-of-order events.
9. Kiểm backups/rollback restore pre-reopen barrier.
10. Báo per-copy outcomes, limitations và affected recipients.

### 36.7. Runbook G — Migration logs/CI lộ secrets hoặc raw PII

1. Hạn access tới artifacts và liên quan theo incident policy.
2. Kiểm provenance: raw SQL row, debug output, JUnit XML, APM, crash dump.
3. Nếu secret thật lộ, phối hợp revoke/rotate theo secrets authority.
4. Không copy toàn log nhạy cảm sang chat/ticket mới.
5. Inventory all log receivers, artifact copies, backups and vendors.
6. Thay raw logs bằng metadata-only structured events.
7. Dọn copies theo policy/holds; tránh xóa chứng cứ cần bảo toàn.
8. Test synthetic known-positive secret/PII leak detection.
9. Review CI role/evidence retention and production-derived fixtures.
10. Đóng bằng scoped copy statuses, chưa xác minh ghi UNKNOWN.

### 36.8. Runbook H — Vendor support access không được thu hồi

1. Xác định exact vendor principal/contract/purpose and last permitted window.
2. Restrict active session theo approved process.
3. Kiểm federation trust, session tokens, cross-account roles, remote support tools.
4. Đối chiếu data transfers/recipients/subprocessors với contract.
5. Kiểm logs/metadata-only for actual use vs potential privilege.
6. Revoke credentials/keys/remote sessions, verify provider-specific semantics.
7. Nếu vendor backup/data copy còn, quản retention/delete evidence riêng.
8. Kiểm other vendor accounts/quá quyền shared users.
9. Thêm automated expiry/recertification and owner alerts.
10. Báo remaining copies/unknowns và independent reviewer.

### 36.9. Runbook I — Rollback mở lại vai trò cũ hoặc dữ liệu cũ

1. Cách ly rollback environment trước users/consumers.
2. Lấy current identity lifecycle, revocations, user access and deletion ledger.
3. Phát hiện role group mappings rộng đã decommission.
4. Reapply current authz/tenant/purpose controls and data deletion/hold restrictions.
5. Check old Kafka replay and search/cache/RAG rehydration.
6. Test synthetic authorized/unauthorized API and DB roles.
7. Review key/KMS/secret availability without bypassing preservation.
8. Gate controlled reopen on independent approval.
9. Reconcile old temporary grants after stabilization.
10. Báo access vs data-copy states từng sink, không “rollback done = secure”.

### 36.10. Runbook J — Audit dashboard không báo lỗi vì sensor offline

1. Xác minh collector/exporter last healthy scan và expected workload inventory.
2. Phân biệt actual no grants với no visibility.
3. Gắn status STALE/UNKNOWN thay success/zero-risk.
4. Kiểm metrics naming/labels, IdP/DB access logs and audit retention.
5. Dùng synthetic known-positive ALLOW và known-negative DENY probes.
6. Không bật full request/PII logging để bổ sung signal.
7. Repair collector/alert rules and verify emitted series.
8. Reconcile blind window grants, sessions, resources and egress.
9. Escalate high-risk unverified sources to owners.
10. Báo limitations, positive control evidence và thời điểm monitoring phục hồi.

### 36.11. Mẫu kết luận runbook

> Đã phát hiện migration extractor có quyền đọc ngoài approved projection trong một policy role. Role đã được hạn scope, các session được xử lý theo provider và tests synthetic direct-table DENY, approved-view ALLOW, cross-tenant DENY đã PASS trong isolated integration. Quyền bên vendor và old object versions chưa có verification đầy đủ nên **overall=PARTIAL_WITH_OWNER_REVIEW**. Không có cơ sở kết luận mọi bản sao được xóa hoặc mọi đường truy cập production đều đã được thử.

## 37. Case study: di chuyển hệ thống đặt lịch đa tenant lên Spring Boot

### 37.1. Kiến trúc và business purpose

Một công ty chuyển ứng dụng booking legacy sang một hệ Spring Boot chia microservices. Cấu trúc nguồn gồm PostgreSQL monolith, S3-compatible export storage và Kafka CDC. Hệ mới có PostgreSQL theo service boundaries, Redis, Kafka retry/DLQ, BI warehouse, support RAG, notification SaaS, APM và backups/DR. Dữ liệu có contact fields, booking status, support notes, invoices và security audit.

**Mục tiêu migration:** Dịch vụ booking mới chỉ cần fields bookingRef, tenantRef, status, approvedContactPreference và sourceVersion. Những raw notes, payment secrets hoặc historical expired marketing attributes không được tự migrate. Source legal/retention obligations vẫn được quản theo record series và copy inventory.

### 37.2. Roles và approved scopes

| Identity | Scope hợp lệ minh họa | Không được phép |
|---|---|---|
| migration-extractor | Read approved booking projection tenant A/B theo batch, trong window | SELECT raw notes/payment secrets |
| migration-transformer | Transform synthetic/approved restricted staging | External unapproved upload |
| migration-loader | Write target booking fields with version guard | ALTER RLS, grant role |
| migration-verifier | Compare safe counts and synthetic canaries | Bulk raw PII export |
| cutover-operator | Switch reviewed feature flags/routes | Data read-all |
| rollback-operator | Controlled isolated restore after approval | Active legacy global admin |
| support-agent-tenant-a | Read own booking, masked contact | Read tenant B/full sensitive notes |
| analytics-job | Approved aggregates only | Reuse raw PII without purpose |
| vendor-notifier | Approved contact subset for reminder | Browse DB or full customer profile |

Thời hạn trong test policy minh họa là window **[2026-11-30T00:00:00Z, 2026-12-01T00:00:00Z)**, **không phải lịch cutover thực**. Một expired role phải bị deny theo policy và actual sessions/tokens được kiểm riêng.

### 37.3. Access/copy map

~~~mermaid
flowchart TD
    A["Legacy PostgreSQL: tenant A/B"] --> B["Scoped extractor"]
    B --> C["Encrypted isolated staging"]
    C --> D["Target Spring Boot + PostgreSQL"]
    A --> E["CDC events"]
    E --> F["Kafka main / retry / DLQ"]
    F --> D
    D --> G["Business API: scoped tenant roles"]
    D --> H["Redis / BI / RAG"]
    C --> I["Migration logs / CI / object versions"]
    D --> J["Vendor notifier"]
    A --> K["Old backup / rollback copy"]
    D --> L["Target backup"]
    M["Owner/Privacy/Security access policy"] --> B
    M --> C
    M --> D
    N["Test oracle & approval versions"] --> G
    N --> I
    N --> J
~~~

### 37.4. Test fixtures

Tạo:
- **Tenant A:** booking-017, status CLOSED, synthetic masked contact.
- **Tenant B:** booking-022, cùng kiểu dữ liệu nhưng tenant khác.
- **Field support_notes:** synthetic sensitive free text, **ngoài approved extraction projection**.
- **Record D:** đã được xóa/restrict ở source v22 nhưng CDC còn event v19.
- **Record H:** đang chịu valid hold, không được destructively purge.
- **Legacy support user:** nested group mapping dễ bị nhầm thành global admin.
- **Migration identity:** allowed source view, không được direct raw SELECT.
- **Staging object:** có version v1 và v2 cùng synthetic data.
- **Mock vendor:** nhận scoped request, trả ACK, không có delete attestation.

### 37.5. Kịch bản 1 — Bulk SELECT vượt field scope

Ban đầu extractor có SELECT trên raw source table và data transform chỉ chọn approved fields sau khi fetch. Điều đó nghĩa **raw support_notes đi qua memory/process/staging path**, trái mục tiêu minimization dù target không chứa notes. Fix: dùng trusted source projection/role grant và egress restrictions; test direct SELECT denied và approved projection allowed.

**Bằng chứng:** SQL access test theo actual migration identity; không chỉ ảnh chụp ETL mapping.

### 37.6. Kịch bản 2 — Tenant B bị lẫn sang tenant A

Target migration mapping dùng bookingRef mà không bao gồm tenantRef, dẫn duplicate/conflict. Test A/B fixture phát hiện record B phục vụ dưới token tenant A. Fix composite tenant-scoped identity/constraints, mapping authority và target RLS. Có thể rollback/reconcile corrupted copies theo approved response; không đơn giản update affected row không audit.

### 37.7. Kịch bản 3 — Legacy support admin thành global admin ở target

Role legacy có tên SUPPORT_ADMIN nhưng IdP group mapping chuyển thành PLATFORM_ADMIN. Golden policy yêu cầu support agent chỉ đọc masked contacts trong own tenant; target authorizer lại ALLOW bulk export. Đây là **critical privilege expansion** dù row count/reconciliation xanh. Chặn cutover, sửa mapping, test direct API/DB/analytics roles.

### 37.8. Kịch bản 4 — Temporary grant không hết hiệu lực

Sau cutover, IAM role migration-extractor đã bị remove khỏi new grants, nhưng active DB session còn mở hoặc token cached. Test cần xác minh **new session DENY** và status của existing connections theo platform; nếu chưa thể kiểm, báo ACTIVE_SESSIONS_UNKNOWN với owner, không VERIFIED_REVOKED.

### 37.9. Kịch bản 5 — CDC cũ hồi sinh dữ liệu đã xóa

Target đã đồng bộ state v22 deletion, sau đó consumer replay message v19 UPSERT old contact. Nếu target chỉ so event arrival timestamp, old data được phục vụ. Fix sourceVersion/deletion ledger/tombstone guard, reapply lifecycle restrictions before cutover/rollback, test no stale reappearance.

### 37.10. Kịch bản 6 — Logs/APM giữ dữ liệu ngoài scope

ETL onError ghi full failed row và JDBC bound SQL vào central vendor APM. Fix structured error with batchRef/errorCode/schemaVersion/counts, scrub old log copies theo policy, coordinate privacy/security incident assessment, check vendor retention and follow-up. Log cleanup ACK không chứng minh old backups gone.

### 37.11. Kịch bản 7 — Vendor and rollback blind spots

Mock notification vendor ACK nhưng không xác nhận backup deletion; old source snapshot vẫn giữ theo approved DR schedule. Migration close-out report nên ghi **source/target access tested**, **vendor copy unknown**, **DR copy retained with restore guard**, không “all data deleted”.

### 37.12. Sequence cutover

~~~mermaid
sequenceDiagram
    participant O as Migration Lead
    participant S as Security/Privacy
    participant D as Data Owner
    participant E as Extractor/Loader
    participant V as Independent Verifier
    participant A as Application/API
    participant R as Revocation operator

    D->>O: Approve fields, tenant cohorts, purpose
    S->>O: Approve time-scoped IAM + hold/retention controls
    O->>E: Start approved synthetic/canary batches
    E->>V: Report safe row/hash/sourceVersion evidence
    V->>A: Run tenant/field/purpose ALLOW-DENY tests
    V-->>O: Critical privileges: PASS or BLOCK
    O->>S: Request go/no-go review
    alt Critical access tests PASS
        O->>A: Controlled cutover
        O->>R: Start revoke temporary grants/secrets/routes
        R->>V: Revocation and active sessions evidence
        V-->>O: Per-sink scoped completion + unknowns
    else Fail or unknown critical path
        O-->>E: Contain and remediate; no cutover
    end
~~~

### 37.13. Tổng hợp acceptance report

~~~json
{
  "caseRef": "booking-migration-access-synthetic-v1",
  "environment": "isolated-integration",
  "planVersion": 3,
  "approvedTenantCohorts": [
    "tenant-test-a",
    "tenant-test-b"
  ],
  "sourceRawTableDirectSelect": "DENIED",
  "sourceApprovedProjection": "ALLOWED",
  "fieldScopeMinimization": "PASS_FOR_TESTED_FIELDS",
  "tenantIsolation": "PASS_FOR_SYNTHETIC_FIXTURES",
  "targetAuthorizationMatrix": "PASS_FOR_TESTED_ROLES",
  "staleCdcReplay": "SUPPRESSED_IN_TEST",
  "temporaryGrantNewSessions": "DENIED_AFTER_EXPIRY",
  "existingSessionRevocation": "NOT_FULLY_ASSESSED",
  "stagingCurrentObjects": "VERIFIED_DISPOSED_FOR_TEST_SCOPE",
  "oldObjectVersions": "RETENTION_PENDING",
  "vendorAndBackups": "PARTIAL_UNKNOWN",
  "productionAuthorization": "NOT_ASSESSED",
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalDataInEvidence": false
}
~~~

### 37.14. Bài học rút ra

Migration thành công cần cả **data integrity và authorization correctness**. Không đủ nếu tất cả rows được copy nhưng tester bỏ sót tenant boundary, source view bypass, active token, old event replay, backup/versions và external SaaS. Nếu scope/evidence thiếu, report PARTIAL với owner là chuẩn; không tự tuyên bố secure full cutover.

## 38. Năm mươi sai lầm phổ biến khi thiết kế Migration access

1. **Gán quyền DBA superuser cho migration vì tiện.**
2. **Dùng một role duy nhất cho extract, load, verify và cutover.**
3. **Không gắn role với đúng planVersion/purpose/data class.**
4. **Dùng shared human credentials không có attribution.**
5. **Giữ static keys trong script hoặc Git repository.**
6. **Không time-box quyền và không test active sessions sau revoke.**
7. **Coi read-only SELECT là không gây rò rỉ.**
8. **Chỉ kiểm table grants, quên inherited roles/views/functions.**
9. **Giả định RLS áp mọi principal gồm BYPASSRLS/superuser.**
10. **Dùng client-supplied tenant header làm nguồn quyền SQL.**
11. **Cho extractor đọc source full CustomerDTO rồi chỉ mask ở target.**
12. **Không có approved field allowlist và classification.**
13. **Tự migrate mọi dữ liệu lịch sử vì storage có chỗ.**
14. **Migrate retention-only contact sang marketing/AI.**
15. **Không xử lý source deleted/consent-revoked state.**
16. **Không có reviewed source→target tenant mapping.**
17. **Dùng bookingRef mà quên tenantRef trong key/joins.**
18. **Copy tên legacy roles 1:1 và bỏ review thực quyền.**
19. **Chỉ test positive ALLOW mà thiếu cross-tenant/field DENY.**
20. **Lấy hành vi legacy lỗi làm expected policy oracle.**
21. **Không test token audience/issuer/disabled users.**
22. **Chỉ viết @PreAuthorize role chung và bỏ DB permission.**
23. **Không xác minh service principal không thể ALTER/GRANT.**
24. **Dùng wildcard IAM resource/actions trong migration role.**
25. **Chỉ revoke firewall mà để IAM/KMS role còn hoạt động.**
26. **Chỉ xóa IAM grant mà không xem session/token cache.**
27. **Giữ rollback global admin vĩnh viễn “phòng khi”.**
28. **Tắt database constraints/auditing để import nhanh không kiểm.**
29. **Cho staging CSV vào public bucket hoặc personal laptop.**
30. **Không quản object versions/incomplete uploads/replicas.**
31. **Coi encryption at rest thay field minimization.**
32. **Cấp decrypt-all KMS keys cho ETL workload.**
33. **Đưa secrets vào Terraform state, command lines và CI outputs.**
34. **Ghi raw failed rows/SQL parameters vào logs/APM.**
35. **Dùng email/customer ID như Prometheus labels.**
36. **Không quản CI artifacts và preview DB snapshots.**
37. **Coi Kafka offset/ACK/tombstone là all-copy erase.**
38. **Bỏ qua DLQ/mirrors/CDC before-images.**
39. **Cho old event replay override current deletion version.**
40. **Rollback mở API trước restore lifecycle/permissions gate.**
41. **Coi source and target row counts equal là đúng access.**
42. **Coi 403/404 khi fixture vắng là test authorization PASS.**
43. **Không test IAM roles trong actual target/cloud environment.**
44. **Cho vendor support broad permanent cross-account access.**
45. **Không cập nhật data transfer approval khi đổi region/provider.**
46. **Coi HTTP 202 từ vendor là đã xóa backups.**
47. **Đóng migration ticket khi job success dù temp rights còn.**
48. **Coi không có metric errors là không có rủi ro khi collector offline.**
49. **Dùng test production real data để kiếm chứng cứ nhanh.**
50. **Tuyên bố mọi quyền đã thu hồi và mọi bản sao đã xóa khi evidence còn UNKNOWN.**

### 38.1. Thời hạn ngắn không sửa được quyền quá rộng

Một token đọc toàn customer DB trong 30 phút vẫn có thể gây thiệt hại. Giảm scope **operation, tenant, field, data class, resource, purpose, destination** rồi mới kiểm window/expiry.

### 38.2. Migration quyền không chỉ là transfer rights

Tài khoản ETL có thể đúng quyền nhưng business user ở hệ mới vượt quyền tenant/field. Access parity và enforcement tests sau cutover là các chất lượng độc lập cần nghiệm thu.

### 38.3. Backup và vendor không biến mất sau revoke

Revoke ETL credential ngăn future access (theo provider semantics) nhưng không xóa files đã tải, S3 old versions hoặc provider backup. Governance cần quản **access revocation** và **copy disposition/retention** tách biệt.

## 39. Hai mươi lăm bài tập thực hành Migration access

**Bối cảnh:** Một nền tảng Spring Boot đa tenant di chuyển từ PostgreSQL cũ sang PostgreSQL mới với Kafka CDC, Redis, object storage, BI, RAG, log/APM, backup và SaaS. Dùng **synthetic tenants, fake credentials, isolated infrastructure, reviewed test policy**, không chạy production data dumps hoặc destructive operations để làm bài.

### Bài tập 1 — Access inventory

Liệt kê identities, roles, groups, workload accounts, inherited privileges, DB views/functions, KMS keys, buckets, topics, backups và vendor support. Gán owner, purpose, environment, classification và last review cho mỗi đường.

### Bài tập 2 — Data-flow threat boundaries

Vẽ source → extractor → staging → target → application users, thêm CDC/DLQ, BI/RAG, object versions và external vendor. Đánh dấu những điểm có raw PII và actor được phép truy.

### Bài tập 3 — Scope và field allowlist

Tạo approved field projection cho booking. Từ source giả có email, supportNotes, paymentSecret, chọn fields thực cần. Xác định validation rules khi schema thêm cột mới.

### Bài tập 4 — RACI và SoD

Phân vai Data Owner, Security, Privacy/Legal, Migration Lead, Platform/DBA, Auditor. Thiết kế approval để requester không tự cấp role wildcard hoặc tự xác minh việc thu hồi.

### Bài tập 5 — Role separation

Chia migration_extractor, transformer, loader, verifier, cutover, rollback. Liệt kê allow/deny actions và điều kiện resource/tenant/purpose/time cho từng role.

### Bài tập 6 — Temporary JIT grants

Thiết kế manifest phiên bản và short-lived credential theo approved window. Test quyền trước validFrom, đúng validFrom, ngay trước expiresAt và đúng expiresAt.

### Bài tập 7 — Session revocation

Giả lập IAM grant expired nhưng DB connection/token cũ còn. Định nghĩa cách test new sessions, active sessions, signed URLs, secrets và network routes mà không tuyên bố false revoked.

### Bài tập 8 — PostgreSQL restricted projection

Trong isolated test DB, seed tenant A/B cùng field sensitive; tạo security boundary được review cho extractor SELECT approved fields. Kiểm direct raw SELECT bị deny; giải thích vì sao JOIN/WHERE trong script không thay GRANT/RLS.

### Bài tập 9 — RLS và role inheritance

Mô phỏng membership vào broad role, views với owner privileges và BYPASSRLS risk. Thiết kế effective privilege tests trên actual login role, không chỉ đọc grants trong source code.

### Bài tập 10 — Tenant mapping

Tạo source IDs trùng giữa tenant A/B, mapping target reviewed. Kiểm composite constraints và cross-tenant negative queries trước/ sau migration.

### Bài tập 11 — Golden authorization matrix

Tạo ít nhất 12 cases ALLOW/DENY/MASK cho customer, support, tenant admin, platform admin, migration workload và vendor. Xác nhận matrix từ approved policy, không từ bug legacy.

### Bài tập 12 — Identity Provider migration

Chuyển fake legacy group SUPPORT_ADMIN sang target roles. Kiểm nested groups, disabled user, token audience, delegated access và role escalation.

### Bài tập 13 — Target guarded writes

Thiết kế loader restricted INSERT/UPDATE; test no ALTER/GRANT/DROP, sourceVersion ordering và deletion ledger. Không tắt constraints/RLS để dữ liệu giả load nhanh.

### Bài tập 14 — Staging object protection

Tạo isolated versioned bucket với synthetic CSV, private ACL, KMS policy minh họa, signed URL có hạn và lifecycle rule. Kiểm Get/List unauthorized, old versions và incomplete upload status.

### Bài tập 15 — Masking/redaction

Dùng fake email/phone/notes/secret markers để test field omission/static masking và true PDF redaction (hidden text/metadata). Nêu vì sao pseudonymized data chưa chắc anonymous.

### Bài tập 16 — Logging and CI artifacts

Mô phỏng ETL failure, exception logger và JUnit XML. Viết safe metadata-only event, chạy negative test raw payload không xuất trong logs/APM hoặc artifact.

### Bài tập 17 — KMS và secrets

Thiết kế source decrypt/target encrypt permissions chỉ cho approved keys. Kiểm actor không thể list/decrypt unrelated keys hoặc read secrets không trong plan, audit rotation/cutover.

### Bài tập 18 — CDC và DLQ

Tạo event v19, current record v22 deleted/restricted; thử duplicate, delayed và DLQ redrive. Assertion: không tái tạo old contact hoặc gửi notification ngoài purpose.

### Bài tập 19 — Business purpose/retention/hold

Seed synthetic record retention-only, active hold, purpose revoked và current approved booking. Thiết kế data selection rule, không migrate mọi row mù quáng.

### Bài tập 20 — Cloud/Vendor boundary

Một managed ETL SaaS cần đọc approved dataset ở một region. Lập data transfer/contract/processor/temporary copy checklist, hạn federation grant và định nghĩa state ACK vs verified deletion.

### Bài tập 21 — Backup/rollback gate

Restore synthetic old snapshot có deleted record và old identity groups. Không mở API trước reapply current deletion/hold/role ledger. Test cross-tenant and expired-grant behavior.

### Bài tập 22 — Java/JUnit policy evaluator

Dùng code mục 29–30, thêm tests wrong planVersion/principal, denied BULK_EXPORT, unapproved tenant, missing context và independent approval=false. Nêu những quyền DB/IAM evaluator không kiểm được.

### Bài tập 23 — Metrics và alerting

Thiết kế metrics grants active/expired, authorization decision mismatch, staging copies UNKNOWN, external recipient backlog và sensor health. Chỉ dùng low-cardinality safe labels.

### Bài tập 24 — Regression plan 100 cases

Chọn tối thiểu 30 trong T01–T100; bắt buộc có source SELECT bypass, tenant A/B, mask, JIT revoke sessions, target write scope, broker replay, object versions, backup rollback, vendor ACK và false PASS do missing fixture. Ghi test layer, expected and evidence.

### Bài tập 25 — Cutover acceptance memo

Tạo memo nêu business purpose, approved fields/tenant cohorts, identity & role matrix, source-target access parity, staging/broker/backups/vendors, retention/hold/deletion controls, synthetic test results, temporary grants, revoke evidence, critical gaps và GO/NO-GO. Báo UNKNOWN/PARTIAL nếu thiếu quan sát; không tuyên bố “toàn bộ đã an toàn” từ row count.

### 39.1. Rubric chấm bài

| Nhóm | Tiêu chí đạt |
|---|---|
| Governance | Approved Data Owner/purpose/identity owner, RACI |
| Classification | Data classes, fields, copies, lineage |
| Least privilege | Exact roles/actions/resources/tenants/time |
| Identity | Trusted principal, federation, short-lived credentials |
| DB | RLS/view/role inheritance and direct bypass tests |
| Target | Versioned writes, constraints, correct tenant mapping |
| Privacy | Masking, purpose, retention/hold/deletion respected |
| Operations | Staging, backups, rollback and vendor scope |
| Tests | Synthetic positive controls + negative access cases |
| Logging | Metadata-only, safe metrics, no secrets |
| Cleanup | Privilege/session/copy revocation with evidence |
| Honesty | Scope/limitations/unknowns explicitly reported |

### 39.2. Bài tập không được đòi quyền production rộng

Người học không cần dùng production customer records, thật KMS keys hay admin accounts để chứng minh code logic. Đối với cloud IAM semantics, dùng isolated lab phù hợp và ghi hạn chế của emulator; không tự nới production policies, phá legal-hold backups hoặc phát tán token để lấy screenshots.

## 40. Lộ trình triển khai Migration access trong dự án thật

### 40.1. Giai đoạn khảo sát: kiểm kê và xác định phạm vi trước khi cấp quyền

- Xác định data owner, migration lead, privacy/legal/security review và custodian.
- Inventory canonical assets, data classes, purposes, record states và source→target mapping.
- Phân loại identities: humans, workloads, vendors, app users, rollback operators.
- Review actual effective privileges, inherited groups, views/functions, RLS, KMS, object ACLs, topics.
- Tạo expected authorization matrix cho business users và migration jobs.
- Vẽ data-flow/copy topology, staging, logs, exports, object versions, backup/rollback và vendors.
- Xác định migration access request/approver/expiry and audit standards.
- Chỉ tạo synthetic test tenants/fixtures ở isolated lab để kiểm hard gates.

**Deliverable:** Approved plan/manifest, inventory/copy map, role matrix, privileged access threats, initial policy tests.

### 40.2. Giai đoạn thiết kế controls và rehearsal

- Tạo separate extractor/transform/loader/validator identities.
- Dùng short-lived federation/secrets manager và exact resource scopes.
- Thiết kế restricted projections, tenant validation, target constraints, RLS/ABAC.
- Bảo đảm approved masking/minimization ở extraction point hợp lý.
- Thiết kế staging lifecycle/KMS/network/egress và telemetry metadata-only.
- Chuẩn bị CDC/deletion/hold ledger/version guards và backup restore gates.
- Tạo test matrix before/after grants, source/target parity và critical deny cases.
- Rehearse mock vendor, broker DLQ, object versions và rollback.
- Gắn accountable reviewers cho mọi critical gap.

**Deliverable:** Validated access controls, negative/positive tests, JIT role lifecycle, rollback/revoke playbook và independent sign-off.

### 40.3. Giai đoạn thực thi/cutover

- Chỉ activate identities sau approvals và trong approved window.
- Chạy bounded batches theo tenant/resource/projection.
- Monitor safe counts, access DENY anomalies, version conflicts and unexpected egress.
- Xác minh data correctness và authorization correctness riêng.
- Rà current legal hold/retention-only/consent/deletion trước final load.
- Chạy synthetic canary/actual role integration tests trên target.
- Chỉ GO khi critical privileges/tenant/field/purpose cases PASS hoặc có approved exception rõ.
- Chặn broad debug/admin temporary grants vượt window.
- Ghi evidence/unknowns theo từng sink/role.

**Deliverable:** Cutover decision, versioned test results, approved exceptions, safeguarded data flows và post-cutover tasks.

### 40.4. Giai đoạn ổn định/decommission

- Revoke migration roles/credentials/groups, kiểm actual sessions/tokens.
- Thu hồi temporary routes/firewall/S3 signed URLs và CI secrets theo capability.
- Loại hoặc quản retention staged files/object versions, broker retries, logs và backups.
- Chuyển remaining legitimate workloads sang least-privilege steady-state identities.
- Reconcile source/target/CDC and old deletion/hold ledger after final sync.
- Kiểm old environment có thể tạo unauthorized backdoor không.
- Đóng Vendor access và yêu cầu evidence per contract.
- Review drift trong target roles khi team cấu hình thêm services.
- Chốt residual risks/unknowns, owner, deadline và independent audit.

**Deliverable:** Access revocation evidence, copy disposal/retention status, final known-scope acceptance and risk register.

### 40.5. Sổ đăng ký quyết định GO/NO-GO

| Gate | Ví dụ PASS | Ví dụ BLOCK/REVIEW |
|---|---|---|
| Identity | Validated trusted workload/expiry | Shared admin or unknown grants |
| Source read | Approved fields/tenants only | Direct raw SELECT bypass |
| Target write | Scoped guarded upsert | Cross-tenant or stale write |
| Business authz | Golden ALLOW/DENY/MASK matches | Critical privilege expansion |
| Purpose/lifecycle | Current consent/hold/deletion respected | Old data reenabled |
| Staging | Restricted copies and lifecycle plan | Public bucket/unowned dump |
| Network/egress | Approved destinations | Unknown third-party region |
| Broker replay | Idempotent current-state gate | Old message resurrects record |
| Backup/rollback | Isolated restore + current policy | Old admin/data reopened |
| Observability | Collector healthy, no raw PII | Missing audit/secret logs |
| Revocation | Timed grant and session check | Permanent superuser left active |
| Evidence | Scoped per-actor/per-sink result | “All secure” without visibility |

### 40.6. Quyết định nào có thể có điều kiện?

Một unverified low-risk historical backup might have approved risk treatment if access restricted and policy permits; một **critical cross-tenant read or unapproved SECRET export** thường đòi remediation trước rollout. GO/NO-GO chỉ theo documented risk appetite và governance, không dựa một cutoff percentage tự đặt.

### 40.7. Định nghĩa DONE không phải chỉ “job completed”

Một migration access task chỉ có thể close for scope khi:
- Actual effective privileges đã được kiểm, không chỉ manifest.
- Business authorization ở target không rộng ngoài approved policy.
- Temp grants/credentials/routes đã revoke hoặc có approved tracked exception.
- Active sessions, stale events, rollback permissions được giải thích theo provider.
- Staging/backup/vendor/object versions được quản với riêng copy lifecycle.
- Evidence có thời điểm, role, scope, method, policy version và limitations.
- Unknowns có owner/review path, không bị ẩn trong dashboard.

## 41. Checklist nghiệm thu Migration access

Checklist này dành cho **engineering review + data protection governance**, không tự thay legal review hoặc chứng nhận tuân thủ. Đánh trạng thái **PASS_FOR_SCOPE, FAIL, BLOCKED, REVIEW_REQUIRED, PARTIAL, UNKNOWN** với evidence ref và môi trường kiểm thử.

### 41.1. Context, inventory và approval

- [ ] Migration có business purpose, owner, approved plan/version.
- [ ] Source and target resources được inventory theo data class/purpose.
- [ ] Target tenant/field mappings được Data Owner review.
- [ ] Sensitive/record/retention-only data không bị migrate mù quáng.
- [ ] Asset UNKNOWN không mặc định PUBLIC/ALLOW.
- [ ] Source→staging→target→copies có data flow và trust boundaries.
- [ ] Backups/replicas/broker DLQ/logs/BI/AI/vendors được xét.
- [ ] New region/subprocessor/purpose có transfer approval khi cần.
- [ ] RACI chỉ rõ security/privacy/legal/platform/migration/verifier.
- [ ] Requester không tự phê duyệt quyền vượt scope theo SoD.
- [ ] Approval có exact actor, operations, resources, classification và window.
- [ ] Exclusions/temporary exceptions có owner/effective/expiry.
- [ ] Synthetic fixture/test environment được chuẩn bị và kiểm provenance.

### 41.2. Identity và least privilege

- [ ] Human operators có attributed identities, không shared passwords.
- [ ] Workloads có dedicated short-lived credentials/federation.
- [ ] Migration role tách extractor, transformer, loader, validator.
- [ ] Effective inherited privileges/IdP group mappings được kiểm.
- [ ] Source role không bị cấp broad DBA/superuser mặc định.
- [ ] Target loader không thể ALTER/GRANT/DROP ngoài approval.
- [ ] Database owner/BYPASSRLS/security-definer paths được review.
- [ ] KMS decrypt/encrypt tách key administration quyền rộng.
- [ ] Secrets manager/CI state không làm lộ live credentials.
- [ ] IAM resource/action wildcard được giảm hoặc có approved exception.
- [ ] Approved work window, issuer, audience, principal attestation được kiểm.
- [ ] Tests thực hiện tại validFrom và expiresAt boundaries.
- [ ] Break-glass có ticket, MFA/context, expiry và post-review.
- [ ] Active sessions/tokens/cache credentials được xét khi revoke.
- [ ] Network ACL/firewall/temp links được thu hồi riêng IAM grants.

### 41.3. Source read và data minimization

- [ ] Approved source projection chỉ trả required fields.
- [ ] Direct raw table access bị DENY với actual extractor role.
- [ ] Client-supplied tenant IDs không tự authorize read.
- [ ] Tenant A/B positive và negative tests có fixture tồn tại.
- [ ] Restricted views/functions không bypass policy ngoài ý muốn.
- [ ] Source classification và current lifecycle state được kiểm.
- [ ] Retention-only records không được dùng ngoài purpose.
- [ ] Hold/deletion/consent authority không bị bỏ qua khi migration.
- [ ] Snapshot/CDC consistency có version/event refs và limitations.
- [ ] Source row content không được ghi vào common logs/APM.
- [ ] Pseudonym/key mappings được phân loại và hạn access riêng.
- [ ] Không cần raw contact/notes thì không chuyển sang staging.
- [ ] Staging temporary copies có ACL/KMS/region/retention.
- [ ] Không download production dumps vào unmanaged workstation.

### 41.4. Target write và business authorization parity

- [ ] Target schema/record keys bảo vệ tenant boundaries.
- [ ] Mapping tenant identities có authority and collision checks.
- [ ] Target write chỉ approved tables/fields/tenant scope.
- [ ] SourceVersion/tombstone/delete ledger bảo vệ stale replay.
- [ ] Constraints/RLS/DB grants không bị disable trái policy.
- [ ] Golden policy matrix có ALLOW/DENY/MASK cho representative roles.
- [ ] Test actual API authn/authz và direct DB access cùng nhau.
- [ ] Support agent không đọc tenant khác hoặc unmasked fields trái purpose.
- [ ] Tenant admin không tự trở thành global admin.
- [ ] Disabled/revoked users không có stale access sau role migration.
- [ ] Data class nâng cao ở source được phản ánh trong target controls.
- [ ] New sensitive field không bị auto allow vì schema mismatch.
- [ ] Business purpose/recipient restrictions không bị mở rộng sau cutover.
- [ ] Intentional tightening được documented; bug cũ không là oracle.
- [ ] Critical privilege expansion là blocker/reviewer decision.

### 41.5. CDC, storage, backup và SaaS

- [ ] Kafka main/retry/DLQ/mirrors và connector identities có allowlists.
- [ ] CDC before/after images được xét data classes và access.
- [ ] Duplicate/late/out-of-order events không ghi đè target current state.
- [ ] RabbitMQ/SQS/managed queue semantics không bị đồng nhất.
- [ ] Event replay không hồi sinh data đã deleted/restricted.
- [ ] Object bucket/prefix IAM, versions và delete markers được kiểm.
- [ ] Incomplete multipart uploads/replicas có lifecycle owner.
- [ ] Temporary signed URLs không lộ trong logs và có expiry.
- [ ] Backup restore quyền tách khỏi raw data browse.
- [ ] Rollback phải reapply current authz/hold/deletion/consent ledger.
- [ ] Source encryption keys chưa bị retire sai trước DR validation.
- [ ] BI/RAG/vector/prompt/provider copies có approved purpose/recipient.
- [ ] Vendor federation/support roles theo exact window/contract.
- [ ] Vendor ACK không được coi copy disposal fully verified.
- [ ] External versions/backups/clients unknown được report có owner.

### 41.6. Auditing, testing và monitoring

- [ ] Metrics low-cardinality, không có customer IDs/email/tokens/paths.
- [ ] Migration logs chỉ ghi safe metadata, không raw DTO/SQL literals.
- [ ] CI artifacts/test data không chứa production PII ngoài approval.
- [ ] Exporter/collector có health/positive-control tests.
- [ ] Missing evidence không được coi success.
- [ ] Test synthetic JUnit boundary, wrong role, wrong tenant, wrong fields.
- [ ] Test PostgreSQL real roles/views/RLS/transactions trong isolated env.
- [ ] Test object ACL/KMS/broker permissions theo provider semantics.
- [ ] Test expired grant new sessions và active connection behavior riêng.
- [ ] Test sample source/target parity from approved golden policy.
- [ ] Test staging object current/old versions and cleanup state.
- [ ] Test external vendor adapter bằng mock, không random real PII.
- [ ] Test restore pre-reopen and stale CDC suppression.
- [ ] T01–T100 selected by risk, negative cases không bị bỏ.
- [ ] Test report có source/target policy and metric spec versions.
- [ ] Auditors có scope/time/method, không cần raw customer dump.
- [ ] Evidence thể hiện observed vs potential vs unknown.

### 41.7. Cutover, revoke và final status

- [ ] Source/target access differences được review và signed decision.
- [ ] Critical tenant/field/secret exposure tests PASS trước GO.
- [ ] Business and security approvals cho cutover có evidence.
- [ ] Rollback/fail-forward paths có tested safe access boundaries.
- [ ] Privileged grants/role memberships revoked theo window.
- [ ] Credentials/keys/secrets rotated/revoked đúng authority.
- [ ] Active DB sessions, token caches, presigned URLs được xử lý.
- [ ] Temporary network routes/firewall/peering grants được thu hồi.
- [ ] Staging exports/old object versions/log copies có per-sink status.
- [ ] Backups/DR/preservation copies không bị purge trái hold.
- [ ] Decommission source không làm mất audit hoặc records obligations.
- [ ] Vendor support and subprocessor access được review/close.
- [ ] Outstanding UNKNOWN/PARTIAL có owner, deadline và residual-risk approval.
- [ ] Không claim all copies physically erased từ source SQL DELETE.
- [ ] Không claim all permissions removed từ một IAM revoke event.
- [ ] Post-cutover IAM/RLS/drift recertification được lên kế hoạch.
- [ ] Content writing, technical test, legal review và production approval được phân biệt.

**Ghi nhớ:** **Migration access** là kiểm soát **ai, workload nào, với quyền gì, trên dữ liệu nào, thuộc tenant/mục đích/phân loại nào, trong giai đoạn và thời hạn nào**, từ lúc trích xuất nguồn đến lúc vận hành đích và thu hồi quyền tạm. Một migration có row count, checksum và job status hoàn hảo vẫn thất bại nếu extractor được SELECT raw secrets, target bỏ tenant isolation, staging public, quyền admin không hết hạn, CDC hồi sinh record đã xóa hoặc vendor/backup copies không được quản. Hãy dùng **approved access matrix, identity tách biệt, JIT least privilege, masking ở điểm thích hợp, direct DB/IAM deny tests, source-target authorization parity, version/hold/deletion guards, rollback pre-reopen gate, safe telemetry và revoke/session evidence**. Khi chưa quan sát được old object versions, active sessions, backups hoặc external recipients, ghi **PARTIAL/UNKNOWN với owner và review**; không dùng “migrated successfully” làm bằng chứng mọi quyền và mọi bản sao đã an toàn.
