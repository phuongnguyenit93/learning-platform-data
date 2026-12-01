# Đánh giá khi nào cần tách không gian quản lý hoặc tách hệ thống nền tảng

## 1. Vì sao cần quyết định ranh giới quản lý và ranh giới nền tảng?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Một IDP trưởng thành thường phục vụ nhiều product tenants, teams, environments và workload classes trên một tập hợp capability dùng chung: service catalog, self-service APIs, policy engine, workflow workers, Kubernetes, CI runners, secrets, observability, cloud accounts và data stores.

Khi số lượng nhóm tăng, câu hỏi kiến trúc không chỉ là làm sao thêm tenant hoặc tăng quota. Tổ chức phải quyết định **những nhóm nào có thể cùng quản lý trên một control plane, những workload nào có thể dùng chung data plane và những ranh giới nào cần một miền quản trị hoặc hệ thống riêng**.

Tách quá sớm tạo ra nhiều instance, nhiều bản policy, nhiều pipeline nâng cấp và nhiều đội vận hành. Tách quá muộn có thể làm một sự cố, một lỗi cấu hình, một tenant bị compromise hoặc một đợt tải lớn ảnh hưởng toàn tổ chức. Hai thái cực đều có chi phí.

Ví dụ, một tổ chức có thể bắt đầu với một IDP dùng chung cho development và staging. Sau đó có thêm một đơn vị kinh doanh được quản lý theo quy định dữ liệu riêng, một nhóm production critical cần failure domain độc lập và một khu vực địa lý phải giữ dữ liệu trong region cụ thể. Lúc này, thêm tenant trong cùng database có thể không đáp ứng yêu cầu; nhưng tạo một bản sao toàn bộ platform cho mọi team cũng quá tốn kém.

Bài **“Đánh giá khi nào cần tách không gian quản lý hoặc tách hệ thống nền tảng”** thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học xây dựng khung đánh giá shared, logically isolated, dedicated và federated IDP; phân biệt management boundary với runtime boundary; và hướng dẫn migration khi cần tách.

Sau bài học, người đọc có thể:

1. Phân biệt logical tenant isolation, management domain, control plane và data plane.
2. Nhận diện tín hiệu cho thấy một miền dùng chung không còn đáp ứng yêu cầu.
3. Đánh giá blast radius, trust boundary, compliance, scale, SLO, autonomy và total cost.
4. Chọn mức tách phù hợp theo từng capability thay vì mặc định nhân bản toàn bộ platform.
5. Thiết kế shared, dedicated, cell-based và federated topologies.
6. Xác định authority, identity, policy, catalog và ownership giữa các miền.
7. Lập kế hoạch migration, data/identity transfer, coexistence và rollback.
8. Đo hiệu quả của quyết định tách và kiểm tra ranh giới bằng game day.

> **Nguyên tắc:** Tách tại nơi có một ranh giới rủi ro, quyền quản trị, dữ liệu, capacity hoặc SLO có thể chứng minh. Giữ dùng chung ở những lớp mà shared service vẫn đáp ứng isolation, reliability và governance với chi phí hợp lý.

## 2. Trước hết phải phân biệt các loại ranh giới

Cụm từ “tách platform” thường bị dùng cho nhiều quyết định khác nhau. Nếu không xác định rõ ranh giới, nhóm có thể triển khai một cluster riêng nhưng vẫn dùng chung identity, policy database và provider account; blast radius thực tế vẫn rộng.

| Ranh giới | Điều được tách | Ví dụ |
| --- | --- | --- |
| Tenant boundary | Quyền, quota và dữ liệu theo tenant | checkout không đọc operations của fulfillment |
| Management domain | Authority và quy trình quản trị | Business unit A có policy approvers riêng |
| Control plane | API, scheduler, policy, catalog, controllers | Hai control planes độc lập |
| Data plane | Workloads và tài nguyên được cấp | Cluster production riêng |
| Identity boundary | Principals, trust roots, federation | Workload identity riêng cho regulated tenant |
| Network boundary | Connectivity và traffic domains | Private network/account riêng |
| Data boundary | Data stores, encryption keys, residency | Evidence store riêng theo jurisdiction |
| Failure domain | Thành phần có thể hỏng cùng nhau | Cell/region/cluster độc lập |
| Operational boundary | On-call, change windows, release authority | Platform team riêng chịu trách nhiệm |

### 2.1. Logical isolation

Logical isolation giữ chung hạ tầng nhưng phân vùng bằng tenant IDs, RBAC/ABAC, namespace, database schema, quotas, row-level access hoặc queue partitioning. Nó phù hợp khi shared infrastructure vẫn có thể enforce ranh giới đáng tin cậy.

### 2.2. Dedicated resources

Dedicated resources là một phần hạ tầng riêng cho tenant hoặc workload: namespace, node pool, database instance, provider account hoặc cluster. Control plane có thể vẫn dùng chung.

### 2.3. Dedicated management domain

Management domain riêng có authority, policy lifecycle, approvers, catalog scope và operational ownership riêng. Nó có thể quản lý workload chạy trên shared provider account, nếu trust và compliance cho phép.

### 2.4. Dedicated platform instance

Một platform instance riêng có thể gồm API, database, workflow, policy engine, queues, controllers và release lifecycle độc lập. Đây là mức tách lớn, chỉ hợp lý khi yêu cầu boundary không thể đáp ứng bằng các lớp nhẹ hơn.

### 2.5. Federation

Federated platform có nhiều management domains hoặc platform instances, nhưng chia sẻ một số standards, identity federation, capability contracts, catalog discovery hoặc governance reporting. Federation cần quy định rõ authority nào là global và authority nào thuộc domain.

## 3. Shared IDP: khi nào một nền tảng dùng chung là lựa chọn tốt?

Shared IDP giảm trùng lặp và giúp tổ chức chuẩn hóa cách developer tạo, triển khai và vận hành service. Nó thường là điểm khởi đầu phù hợp khi các nhóm có trust level và policy requirements tương đồng.

### 3.1. Lợi ích

- Một service catalog và golden-path experience.
- Một API contract và developer portal.
- Một policy engine với rules có version.
- Một workflow platform, observability và support model.
- Tận dụng capacity dùng chung và giảm idle resources.
- Một release train, security baseline và upgrade process.
- Dễ áp dụng chuẩn chung và chia sẻ cải tiến giữa teams.

### 3.2. Điều kiện để shared vẫn an toàn

Shared không có nghĩa là mọi tenant dùng cùng một quyền hoặc cùng một data partition không kiểm soát. Tối thiểu cần:
- Tenant identity được xác minh ở backend.
- Authorization theo resource và action.
- Tenant-scoped data access và audit.
- Quota, rate limits, concurrency và fair scheduling.
- Secrets và workload identities có scope.
- Policy bundles và exceptions có authority.
- Shared dependency có bulkheads và capacity headroom.
- Inventory, ownership và evidence có tenant binding.
- Backup, restore và incident procedures kiểm tra cross-tenant isolation.

### 3.3. Shared phù hợp khi

- Các tenants có cùng security/compliance baseline.
- Cùng organization authority có thể quản lý identity và policy.
- Failure impact được giới hạn bằng logical isolation và bulkheads.
- Capacity có thể chia bằng quota/fair scheduling.
- SLO tương tự và change windows có thể phối hợp.
- Data residency và encryption requirements tương thích.
- Một platform team đủ năng lực vận hành shared service.

### 3.4. Shared trở nên rủi ro khi

Một tenant có thể đọc hoặc thay dữ liệu tenant khác; policy khác nhau đến mức không thể cùng rollout; một lỗi upgrade gây downtime cho nhóm cần availability độc lập; provider account hoặc region không đáp ứng data boundary; hoặc một tenant liên tục chiếm shared capacity dù đã có quota và scheduler.

Không nên kết luận “cần tách” chỉ từ một incident. Trước tiên cần xác định nguyên nhân nằm ở cấu hình, quota, code bug, thiếu observability hay ranh giới kiến trúc.

## 4. Các tín hiệu cho thấy đã đến lúc tách

Một quyết định tách nên dựa trên evidence và ngưỡng rõ, không chỉ dựa trên cảm giác platform quá đông.

### 4.1. Trust và security boundary

- Tenants thuộc các trust domains khác nhau.
- Một nhóm có administrator hoặc operator không được phép quản trị tenant khác.
- Có yêu cầu identity root, key management hoặc network trust riêng.
- Shared control plane có quyền truy cập dữ liệu mà một domain không được phép thấy.
- Threat model yêu cầu containment độc lập.
- Incident response cần khả năng cô lập một domain mà không ảnh hưởng domain khác.

### 4.2. Regulatory, residency và data governance

- Data phải lưu ở jurisdiction hoặc region khác.
- Evidence/audit retention khác nhau.
- Encryption keys phải do authority riêng quản lý.
- Có yêu cầu customer-managed keys hoặc dedicated accounts.
- Auditor cần evidence store hoặc access boundary riêng.
- Data classification không thể được áp bằng cùng policy lifecycle.

### 4.3. Reliability và blast radius

- Một lần upgrade hoặc config rollout có thể làm mọi tenant dừng.
- Control plane outage làm mất khả năng quản lý các workload critical.
- Shared database/queue trở thành single failure domain.
- Tenant-specific noisy neighbor vẫn gây ảnh hưởng sau khi đã áp quota và fair scheduling.
- Critical workloads cần SLO hoặc maintenance windows độc lập.

### 4.4. Scale và capacity

- Tenant count, resource count, event volume hoặc API rate vượt design envelope.
- Database partitioning, queue isolation và worker pools không còn đủ.
- Provider API quotas hoặc regional capacity tạo contention khó giải quyết.
- Một tenant cần capacity burst lớn, khác xa profile chung.
- Global inventory/evidence scans gây tải lên tenants khác.

### 4.5. Governance và autonomy

- Một business unit cần tự quản lý approvers, policy rollout và change windows.
- Tenant cần lifecycle hoặc release cadence riêng.
- Central platform team trở thành bottleneck cho mọi thay đổi.
- Quyền tự chủ cần được phân cấp mà không cấp quyền sửa global invariants.

### 4.6. Economics và operational complexity

- Chi phí isolation logic và exception handling cao hơn chi phí dedicated infrastructure.
- Shared platform cần nhiều workaround để giữ tương thích.
- Dedicated platform có thể giảm cost of failure hoặc audit burden.
- Nhưng nếu số instance làm tăng on-call, upgrade, backup và security workload quá lớn, tách có thể khiến reliability xấu hơn.

### 4.7. Tín hiệu chưa đủ để tách

- Một team muốn dashboard riêng.
- Một tenant vượt quota do request burst có thể sửa bằng admission.
- Một incident do bug có thể sửa bằng code và test.
- Một service cần node performance khác có thể chỉ cần dedicated node pool.
- Một nhóm muốn deploy khác giờ có thể dùng release rings hoặc change windows.

## 5. Decision framework: đánh giá theo risk, boundary và cost

Một framework tốt không cộng điểm cơ học rồi tự động tạo cluster. Nó giúp các bên thảo luận cùng một bộ tiêu chí, ghi lại assumptions và chọn mức isolation tối thiểu đáp ứng requirement.

### 5.1. Các chiều đánh giá

| Dimension | Câu hỏi chính | Evidence cần thu thập |
| --- | --- | --- |
| Trust boundary | Ai được phép quản trị/đọc dữ liệu của ai? | Threat model, admin roles, access paths |
| Compliance | Có yêu cầu region/key/retention riêng? | Regulatory mapping, audit controls |
| Data sensitivity | Shared store có thể phân vùng đủ không? | Data classification, access tests |
| Failure isolation | Một lỗi có lan sang tenants khác? | Incident history, dependency graph |
| SLO | Mức dịch vụ và maintenance window có khác? | SLOs, error budgets |
| Capacity | Fair share và quota còn đáp ứng? | Queue wait, saturation, noisy-neighbor metrics |
| Autonomy | Ai cần quyền thay policy/release? | RACI, approval workflows |
| Scale | Tenant workload có vượt design envelope? | Resource counts, throughput, growth forecast |
| Operations | Có người vận hành instance riêng? | On-call, upgrade, backup, DR capability |
| Economics | Dedicated cost có thấp hơn risk/workaround? | TCO, staffing, cloud spend |
| Portability | Có thể chuyển workload và evidence? | Export/import, IaC, identity federation |
| Governance | Global standards và local policies phân định ra sao? | Policy ownership, versioning, exceptions |

### 5.2. Risk-based decision

Có thể phân loại:
- **Low:** khác biệt chủ yếu về naming, dashboard, quota hoặc support workflow.
- **Moderate:** cần resource pools, queue partitions, data partitions hoặc policy overlays.
- **High:** cần account/cluster/network/data boundary hoặc operational domain riêng.
- **Critical:** cần independent control plane, trust root, key authority, audit boundary hoặc failure domain.

Risk rating phải được security, platform và product owners xác nhận theo context. Không dùng mức “critical” chỉ vì một tenant muốn quyền tùy chỉnh cao.

### 5.3. Decision record

Mỗi quyết định nên lưu:
- Problem statement và affected tenants.
- Current topology và dependency map.
- Evidence/metrics/incident references.
- Required boundary và controls.
- Options đã xem xét.
- Decision và rationale.
- Rejected alternatives và trade-offs.
- Owner, approvers, cost center.
- Migration plan, rollback và success criteria.
- Review date hoặc trigger để đánh giá lại.

### 5.4. Một decision không nhất thiết áp dụng cho toàn platform

Có thể giữ catalog, portal và identity federation chung; tách production data plane; dùng evidence store riêng cho regulated tenant; và tách workflow workers cho high-risk operations. Chọn boundary theo từng capability.

## 6. Mức độ tách: từ logical tới independent platform

| Tier | Kiểu isolation | Thành phần riêng | Khi phù hợp |
| --- | --- | --- | --- |
| 0 | Shared | Hầu hết thành phần dùng chung, có tenant authorization | Teams cùng trust/policy |
| 1 | Logical tenant isolation | Schema, namespace, queue, quota, RBAC/ABAC | Nhiều tenants có baseline tương đồng |
| 2 | Dedicated resource pools | Node pools, worker pools, DB instances, provider projects | Capacity/SLO hoặc noisy-neighbor khác |
| 3 | Dedicated management domain | Policy authority, approvers, audit scope, catalog partition | Autonomy/compliance khác |
| 4 | Dedicated control plane | API, database, queues, controllers riêng | Control-plane failure/trust boundary |
| 5 | Federated independent platforms | Nhiều instances, shared standards/federation | Jurisdiction hoặc organizational domains độc lập |

Tier không phải thang trưởng thành bắt buộc. Một tenant có thể ở Tier 3 cho policy management nhưng Tier 1 cho runtime data plane; một workload critical có thể dùng Tier 2 resources mà không cần Tier 4 control plane.

### 6.1. Tách theo chiều ngang

Mỗi cell hoặc instance phục vụ một nhóm tenants tương đương. Có thể partition theo region, business unit, trust tier hoặc scale domain.

### 6.2. Tách theo chiều dọc

Tách một lớp cụ thể như identity, secrets, data store, workflow, provider account hoặc runtime cluster. Các lớp còn lại tiếp tục dùng chung.

### 6.3. Tách theo environment

Development/staging có thể dùng shared platform; production có control plane, credentials và approval flow nghiêm ngặt hơn. Tuy nhiên, không để dev credentials có thể tác động production chỉ vì portal chung.

### 6.4. Tách theo jurisdiction

Mỗi jurisdiction có data store, keys, audit retention và provider accounts riêng; catalog discovery có thể dùng federation chỉ chia sẻ metadata được phép.

## 7. Những kiến trúc tham khảo

### 7.1. Shared control plane, shared data plane với logical isolation

~~~mermaid
flowchart TD
    Dev["Developers / CI"] --> Portal["Shared portal and API"]
    Portal --> Auth["Tenant-aware identity and policy"]
    Auth --> Catalog["Shared service catalog"]
    Auth --> Queue["Shared queues with tenant partitions"]
    Queue --> Workers["Fair-scheduled workers"]
    Workers --> Shared["Shared Kubernetes / cloud resources"]
    Shared --> Data["Tenant-isolated namespaces and data"]
    Catalog --> Audit["Tenant-scoped audit and evidence"]
~~~

Đây là topology đơn giản, tiết kiệm và phù hợp khi trust, compliance và SLO tương đồng. Cần test authorization, queue fairness, data partitioning và shared failure modes.

### 7.2. Shared management, dedicated data planes

~~~mermaid
flowchart TD
    Dev["Developers"] --> Portal["Shared developer portal"]
    Portal --> Control["Shared API / catalog / policy"]
    Control --> Router["Tenant and environment router"]
    Router --> DevPlane["Development and staging cluster"]
    Router --> ProdA["Dedicated production cell A"]
    Router --> ProdB["Dedicated production cell B"]
    Control --> Audit["Central governance metadata"]
    ProdA --> LocalA["Local runtime secrets and telemetry"]
    ProdB --> LocalB["Local runtime secrets and telemetry"]
~~~

Portal và catalog có thể dùng chung, trong khi production runtime tách theo product hoặc risk tier. Cần xác định central control plane có quyền gì trên dedicated plane; nếu central credential có thể quản trị mọi cluster, blast radius của control plane vẫn lớn.

### 7.3. Dedicated management domains với federation

~~~mermaid
flowchart TD
    Global["Global standards and identity federation"] --> DomainA["Management domain A"]
    Global --> DomainB["Management domain B"]
    Global --> DomainC["Management domain C"]
    DomainA --> PlatformA["Platform instance A"]
    DomainB --> PlatformB["Platform instance B"]
    DomainC --> PlatformC["Platform instance C"]
    PlatformA --> RuntimeA["Runtime and provider account A"]
    PlatformB --> RuntimeB["Runtime and provider account B"]
    PlatformC --> RuntimeC["Runtime and provider account C"]
    DomainA --> Discovery["Federated service discovery"]
    DomainB --> Discovery
    DomainC --> Discovery
~~~

Mỗi domain có thể tự quản lý policy/approvals và runtime, trong khi global layer chia sẻ standards, capability contracts và discovery metadata đã được phép. Federation không đồng nghĩa sao chép raw resource data hoặc audit evidence sang mọi domain.

## 8. Chọn đúng thành phần cần tách

Không có một câu trả lời “tách platform” chung cho tất cả lớp. Hãy xem từng capability và failure dependency.

| Capability | Có thể dùng chung khi | Nên tách khi |
| --- | --- | --- |
| Portal/UI | UI chỉ là presentation, authorization server-side | Branding, network access hoặc availability khác biệt thực sự |
| Service catalog | Metadata có tenant partition và field-level access | Data residency, catalog authority hoặc discovery boundary khác |
| Identity | Có federation và scoped claims đáng tin | Trust roots/admin domains không tương thích |
| Policy engine | Rules có scope/version và evaluator cô lập | Policy authorities, data hoặc release cadence độc lập |
| Evidence store | Tenant ACL, encryption và retention đáp ứng | Audit/data residency/key ownership yêu cầu riêng |
| Workflow queues | Per-tenant fairness và bulkheads đủ | Backlog/failure isolation cần independent queues/brokers |
| Worker pools | Concurrency limits và identities scoped | Criticality hoặc trust yêu cầu execution boundary |
| Kubernetes | Namespace, network, quota và node isolation đủ | Kernel/node trust, compliance hoặc blast radius yêu cầu cluster riêng |
| Provider accounts | IAM boundaries và quotas đủ | Billing, key, quota, region hoặc admin boundary riêng |
| Secrets/KMS | Per-tenant keys/ACL và audit đáp ứng | Key authority hoặc cryptographic isolation độc lập |
| Observability | Tenant-scoped access và ingestion quotas | Log residency, retention hoặc access rules khác |
| CI runners | Ephemeral runners, identity và cache isolation | Untrusted builds cần compute/network trust boundary |
| Databases | Schema/row isolation và backup policy phù hợp | Workload contention, residency hoặc key isolation |
| DNS/network | Shared services có scoped zones/policies | Routing, connectivity hoặc failure domains khác |

### 8.1. Tách data plane không giải quyết control-plane compromise

Nếu central controller giữ cluster-admin hoặc cloud-admin credentials cho mọi dedicated clusters, một lỗi trong controller vẫn có thể tác động tất cả. Cần giới hạn credentials, delegation và blast radius của automation.

### 8.2. Tách control plane không tự tạo data isolation

Hai portal/API instances có thể cùng đọc một database không partition, cùng dùng shared secrets hoặc cùng assume role. Cần trace data path và privilege path xuyên suốt.

### 8.3. Đánh giá dependency graph

Vẽ các đường:
- Control plane → identity → policy → registry.
- Workflow → queue → worker → provider adapter.
- Runtime → secrets/KMS → database/network.
- Evidence → collectors → stores → evaluator.
- Audit → retention store → reporting.

Tách một node nhưng giữ shared dependency critical có thể không giảm blast radius như mong muốn.

## 9. Trust boundaries, identity và credential design

Ranh giới management có ý nghĩa khi identity và credentials cũng được giới hạn theo ranh giới đó.

### 9.1. Human identity federation

Có thể dùng một identity provider chung nhưng domain-specific groups, claims và authorization policies. Nếu domain có trust root khác, federation cần xác định issuer, audience, token lifetime, claim mapping, revocation và audit.

### 9.2. Workload identity

- Mỗi platform instance có workload identities riêng.
- Credential chỉ có quyền trên provider account/cluster được quản lý.
- Tránh một global service principal có quyền admin toàn bộ domains.
- Rotate/revoke credentials độc lập.
- Tách CI build identity khỏi deployment identity.
- Ràng buộc audience và workload provenance.

### 9.3. Break-glass

Mỗi management domain cần emergency access path và authority rõ. Break-glass ở domain A không được mặc định mở domain B. Audit và post-incident review phải được gửi tới nơi có thể sống sót khi domain bị compromise.

### 9.4. Cross-domain operations

Một service có thể phụ thuộc API ở domain khác. Cần explicit consumer/provider contracts, service identities, mTLS/OAuth scopes, network policy và data-sharing approval. Không chia sẻ một admin token để đơn giản hóa integration.

### 9.5. Revocation và decommission

Khi tách domain, phải revoke credential cũ, rotate shared secrets, cập nhật trust mappings và xác minh không còn workload sử dụng identity cũ. Tách xong nhưng credential cũ còn hiệu lực là một migration chưa hoàn tất.

## 10. Policy governance giữa global và local domains

Federation cần một mô hình policy hai lớp: invariants toàn tổ chức và policy thuộc domain.

### 10.1. Global invariants

Có thể gồm:
- Encryption và key management minimum.
- Identity authentication requirements.
- Audit integrity và retention minimum.
- Prohibited network exposure.
- Supply-chain verification.
- Tenant isolation baseline.
- Mandatory metadata và ownership.
- Incident notification requirements.

### 10.2. Domain policies

Domain có thể tự quản lý:
- Resource profiles.
- Quota allocation.
- Approval matrix.
- Deployment windows.
- Local retention vượt mức tối thiểu.
- Environment topology.
- Capability catalog subset.
- Operational SLO cao hơn baseline.

### 10.3. Policy precedence

Một mô hình rõ:
1. Legal/regulatory invariants.
2. Organization mandatory controls.
3. Domain policies.
4. Product/team constraints.
5. User-selected overrides trong miền cho phép.

Policy con không được nới global invariant. Nếu cần thay đổi invariant, phải qua governance authority tương ứng, không thông qua tenant-local configuration.

### 10.4. Policy distribution và drift

Global policy bundle cần version, signature, rollout rings và compatibility. Domain cần báo version đang áp dụng, rollout lag và exception. Nếu domain mất kết nối, semantics của cached policy và action nào được phép tiếp tục phải được xác định trước.

### 10.5. Không biến federation thành policy fork vô hạn

Domain có thể thêm policy trong scope, nhưng cần taxonomy và conformance tests chung. Nếu mỗi domain tự fork toàn bộ golden paths và controls, tổ chức sẽ mất khả năng nâng cấp và so sánh assurance.

## 11. Data residency, evidence và audit boundaries

Một trong những lý do mạnh nhất để tách management domain là dữ liệu quản trị cũng có thể nhạy cảm.

### 11.1. Phân loại data plane và governance data

Governance data gồm:
- Service/resource metadata.
- Owner/team membership.
- Policy decisions và exceptions.
- Evidence artifacts.
- Security findings.
- Audit events.
- Cost and usage.
- Deployment metadata.
- Operational telemetry.

Không phải tất cả đều có thể tập trung toàn cầu. Một resource runtime ở region A nhưng evidence có chứa IP, principal hoặc customer metadata gửi về region B vẫn có thể vi phạm data policy.

### 11.2. Metadata federation

Có thể chia sẻ minimal metadata:
- Stable service identifier.
- Owning domain reference.
- Capability type.
- Public-to-organization service description.
- Health summary đã được phép.
- Contract/version references.

Raw logs, vulnerability details, customer identifiers, evidence payload và secrets cần ở domain có thẩm quyền hoặc chia sẻ theo explicit policy.

### 11.3. Audit aggregation

Có thể tổng hợp event summaries hoặc signed attestations lên central reporting, nhưng giữ raw audit trong domain. Cần giữ event IDs, digest, source, timestamp, signer và link tới evidence theo access-controlled path.

### 11.4. Retention và deletion

Mỗi domain cần retention policy, legal hold, deletion workflow và backup lifecycle. Federation phải tôn trọng deletion/retention obligations; không tạo bản sao vô thời hạn ở global analytics.

### 11.5. Key ownership

Tách data store nhưng dùng một global key có quyền truy cập rộng có thể làm yếu boundary. Xác định ai sở hữu key, ai có quyền decrypt, backup key nằm ở đâu và cách revoke/rotate khi domain bị compromise.

## 12. Reliability, SLO và blast-radius design

Tách chỉ có ích khi giảm được một failure mode cụ thể.

### 12.1. Failure domains

- Region/account/cluster.
- Control plane API/database.
- Queue/broker/worker pool.
- Identity provider và token issuer.
- Policy/evidence stores.
- Secrets/KMS.
- Network connectivity.
- Release pipeline và configuration distribution.
- Human on-call/approval process.

### 12.2. SLO independence

Nếu domain A cần 99.99% control-plane availability nhưng domain B chỉ cần 99.9%, một shared release hoặc shared database có thể khiến SLO cao bị giới hạn. Tách failure domains, deployment rings và critical dependencies có thể giảm correlation.

### 12.3. Blast-radius budget

Đặt câu hỏi:
- Một deploy lỗi có thể ảnh hưởng bao nhiêu tenants?
- Một credential bị compromise mở được bao nhiêu accounts?
- Một database corruption ảnh hưởng bao nhiêu domains?
- Một queue backlog giữ bao nhiêu production operations?
- Một policy rollout sai có thể deny bao nhiêu resources?

Có thể đặt giới hạn tenants per cell, accounts per controller identity và resources per control-plane shard.

### 12.4. Shared global services vẫn là correlated failures

Federated platforms vẫn có thể phụ thuộc một identity provider, DNS, artifact registry, policy distribution service hoặc global catalog. Phải xác định degraded mode, cache, failover và offline operations cho các dependency này.

### 12.5. Recovery và disaster recovery

Mỗi domain cần RTO/RPO phù hợp, backup/restore độc lập và khả năng rebuild từ declarative configuration. Central federation registry cũng cần recovery plan; nếu nó là single point of failure, nhiều domains có thể mất khả năng discover hoặc authenticate.

## 13. Scale, capacity và cell-based architecture

Khi tenant count và workload tăng, chia platform thành **cells** có thể cân bằng giữa shared efficiency và failure isolation.

### 13.1. Cell model

Mỗi cell phục vụ một tập tenants có giới hạn:
- API/control-plane replicas.
- Local database/schema shard.
- Queue và worker pools.
- Provider adapters.
- Runtime clusters/accounts nếu cần.
- Local observability/evidence collection.
- Independent rollout/rollback.

Một global layer có thể quản lý tenant placement, standards và discovery.

### 13.2. Chọn cell key

Có thể partition theo:
- Region/jurisdiction.
- Business unit.
- Trust tier.
- Environment/criticality.
- Workload scale.
- Provider account boundary.

Không partition theo display name hoặc một thuộc tính dễ thay đổi. Cell placement cần stable ID và migration workflow.

### 13.3. Cell size và rebalancing

Cell quá lớn tăng blast radius; quá nhỏ tăng operational overhead. Chọn dựa trên:
- Peak resource consumption.
- Tenant growth forecast.
- Queue throughput.
- Database size/connection load.
- Provider quota.
- Failure impact.
- On-call capacity.
- Upgrade duration.

Rebalancing cần move tenant hoặc workload theo plan, không chỉ đổi routing record.

### 13.4. Cell independence

Một cell nên có thể tiếp tục vận hành các workflow đã được cấp phép khi global discovery tạm thời lỗi, trong giới hạn policy/cache. Nhưng không được tiếp tục các action cần authority mới nếu không thể xác minh quyền hoặc policy freshness.

### 13.5. Cell-level SLO

Theo dõi capacity, error rate, queue wait, upgrade status và failure correlation theo cell. Một global average có thể che một cell đang bão hòa.

## 14. Migration từ shared sang dedicated hoặc federated

Tách platform là một thay đổi có tác động tới identity, resource ownership, state, audit, credentials, developer workflows và support. Không nên bắt đầu bằng việc dựng instance mới rồi chuyển DNS. Cần lập migration plan theo capability và dependency.

### 14.1. Xác định migration unit

Có thể di chuyển:
- Một tenant và toàn bộ services/resources của tenant.
- Một environment, ví dụ production.
- Một resource class, ví dụ database provisioning.
- Một capability, ví dụ evidence collection.
- Một trust domain hoặc business unit.
- Một cell có nhóm tenants đã xác định.

Chọn unit nhỏ nhất có thể kiểm chứng nhưng đủ để đạt boundary mục tiêu.

### 14.2. Inventory trước khi di chuyển

Thu thập:
- Tenants, teams, services và ownership.
- Resource logical IDs và provider external IDs.
- Repositories, templates và deployment pipelines.
- Workload identities, secrets và trust relationships.
- Quotas, reservations, active operations và queues.
- Policies, exceptions, approvals và audit references.
- Evidence artifacts, retention và data residency.
- Dependencies, consumers, DNS, network routes và integrations.
- SLOs, alerts, runbooks và on-call ownership.

Không di chuyển chỉ dựa trên danh sách service catalog; đối chiếu với provider inventory để tìm resources ngoài catalog.

### 14.3. Xác định state ownership trong giai đoạn chuyển tiếp

Với mỗi entity cần một writer authority duy nhất tại từng thời điểm. Ví dụ:
- Trước cutover, shared registry là source of truth.
- Trong transfer window, migration controller sở hữu state transition.
- Sau cutover, destination registry trở thành authority.
- Source chỉ giữ read-only tombstone/reference.

Không để hai platform instances cùng reconcile và ghi một resource hoặc provider tag.

### 14.4. Chuẩn bị destination

- Dựng infrastructure và network.
- Thiết lập identity federation và workload identities.
- Provision database/queue/evidence store.
- Import policy baseline và capability contracts.
- Thiết lập audit, backup, restore và monitoring.
- Cấu hình provider account permissions.
- Chạy conformance tests.
- Thử restore và rollback.
- Đăng ký destination cell/domain trong global registry.

### 14.5. Data migration

Với catalog, operations, quota và evidence:
- Xác định data nào cần copy, data nào chỉ cần reference.
- Giữ stable IDs hoặc mapping có thể truy vết.
- Giữ original timestamps, actor và provenance.
- Validate counts, checksums và referential integrity.
- Giữ access policy trong quá trình copy.
- Không copy secrets nếu có thể re-issue an toàn.
- Không chuyển raw evidence ra khỏi jurisdiction nếu bị hạn chế.
- Định nghĩa retention và deletion ở source sau cutover.

### 14.6. Resource migration không phải luôn là recreate

Một số resources có thể giữ nguyên provider external ID và chỉ đổi management binding. Một số cần snapshot/restore, replication hoặc recreate. Đánh giá data loss, downtime, IP/DNS change, credentials, encryption keys, backups và consumer compatibility.

## 15. Coexistence, cutover và rollback

Trong migration lớn, shared và dedicated platforms có thể cùng tồn tại trong một khoảng thời gian. Coexistence cần routing và ownership rõ.

### 15.1. Migration phases

~~~mermaid
flowchart TD
    Inventory["Inventory and classify tenants/resources"] --> Design["Approve target boundary and decision record"]
    Design --> Build["Build destination domain/cell"]
    Build --> Validate["Conformance, security, DR and load tests"]
    Validate --> Shadow["Shadow read / metadata sync"]
    Shadow --> Freeze["Freeze source writes for migration unit"]
    Freeze --> Transfer["Transfer state, identities and resource bindings"]
    Transfer --> Cutover["Switch routing and operational ownership"]
    Cutover --> Observe["Observe SLO, audit, quota and runtime"]
    Observe --> Stable{"Success criteria met?"}
    Stable -->|Yes| Retire["Retire source bindings and old credentials"]
    Stable -->|No| Rollback["Rollback using recorded source of truth"]
~~~

### 15.2. Shadow mode

Destination có thể đọc/đánh giá state song song nhưng không được thực hiện destructive actions. So sánh:
- Catalog/resource counts.
- Policy evaluation outcomes.
- Ownership mapping.
- Quota usage.
- Evidence freshness.
- Provider observed state.
- API responses và latency.

Shadow mode giúp phát hiện mapping sai trước khi destination trở thành writer.

### 15.3. Cutover

Một cutover plan nên nêu:
- Migration unit và start/end time.
- Change freeze hoặc write coordination.
- Source/destination writer authority.
- Routing switch.
- In-flight operations xử lý ra sao.
- Quota reservation transfer.
- Credential revoke/rotation.
- Validation checklist.
- Decision owner và rollback authority.

### 15.4. In-flight operations

Không copy job đang chạy rồi để hai workers thực thi. Có thể:
- Drain trước cutover.
- Pause và handoff với checkpoint.
- Cancel/recreate nếu operation idempotent.
- Hoàn tất ở source rồi chuyển resource ownership.
- Manual recovery nếu provider outcome không rõ.

Mỗi operation cần execution owner và idempotency key. Một resource create không được chạy hai lần chỉ vì queue được migrate.

### 15.5. Rollback phải có điều kiện

Rollback không phải lúc nào cũng đơn giản đổi route về source:
- Destination có thể đã nhận writes mới.
- Provider resource có thể đã được thay đổi.
- Identity/credentials cũ có thể đã revoke.
- Data stores có thể đã diverge.
- Quota và cost allocation đã transfer.
- Policy version mới có thể không tương thích.

Decision record cần rollback boundary, data reconciliation và point-of-no-return. Sau point-of-no-return, có thể cần forward-fix thay vì rollback.

### 15.6. Retire source

Chỉ retire khi:
- Không còn operations active.
- Destination đã được xác minh.
- Provider resources có đúng owner.
- Audit/evidence references hoạt động.
- Credentials cũ đã revoke.
- Routing và DNS cũ đã đóng.
- Backup/retention requirements được đáp ứng.
- On-call và runbooks chuyển giao xong.

## 16. Service catalog, API và developer experience trong mô hình nhiều domain

Tách management domains không nên làm developer phải hiểu mọi chi tiết nội bộ. Portal có thể cung cấp một entry point chung, còn routing tới domain phù hợp được quyết định từ tenant/service metadata.

### 16.1. Global catalog và local catalog

Global discovery có thể hiển thị:
- Service name và stable ID.
- Owning domain/team.
- Capability type.
- Documentation/runbook links đã được phép.
- API contract/version.
- Health summary đã được chia sẻ.
- Request path và support contact.

Local catalog giữ:
- Resource identifiers chi tiết.
- Policy/evidence.
- Cost breakdown.
- Security findings.
- Secrets references.
- Deployment/runtime metadata nhạy cảm.

### 16.2. API routing

API gateway có thể resolve tenant → management domain/cell → local API. Cần:
- Signed routing metadata hoặc registry lookup.
- Audience và tenant validation ở destination.
- Idempotency key xuyên routing.
- Stable operation IDs hoặc mapping.
- Timeout/retry semantics.
- Per-domain rate limits.
- No fallback sang domain khác khi không xác minh được tenant.

### 16.3. API contract chung, implementation riêng

Federated instances nên implement shared capability contracts:
- Create/update/delete resource.
- Operation status and cancellation.
- Quota/admission response.
- Metadata schema.
- Policy decision references.
- Error codes.
- Audit correlation.
- Lifecycle events.

Không yêu cầu mọi domain dùng cùng database hoặc deployment technology. Compatibility tests và contract version mới là điểm nối.

### 16.4. Developer experience

Developer cần thấy:
- Service đang thuộc domain/cell nào.
- Capability có sẵn.
- Request được route tới đâu ở mức phù hợp.
- Quota, queue và status.
- Policy/approval cần thiết.
- Support owner.
- Migration/deprecation notices.

Không lộ internal network topology, account IDs hoặc security details nếu không cần cho công việc.

### 16.5. Không để mỗi domain tạo một golden path khác nhau

Golden path có thể có implementation theo provider/region, nhưng nên giữ interface, docs, metadata và lifecycle nhất quán. Nếu khác biệt thực sự cần thiết, catalog phải mô tả capability và constraints rõ.

## 17. Operations: vận hành nhiều management domains

Nhiều instances chỉ có ích nếu tổ chức có thể vận hành chúng nhất quán.

### 17.1. Platform fleet management

Cần một inventory cho từng domain/cell:
- Instance ID, region và trust tier.
- Software version và policy bundle version.
- Owners/on-call.
- Capacity, tenants và resource counts.
- Dependencies và shared services.
- Backup/restore status.
- Certificate/key expiry.
- SLO/error budget.
- Upgrade status và drift.

### 17.2. Release rings

Có thể triển khai platform releases theo:
1. Test/sandbox cell.
2. Internal development cell.
3. Low-risk tenant cells.
4. General production cells.
5. Regulated/critical cells sau conformance.

Một domain có release cadence riêng nhưng cần policy minimum và security patch deadlines. Không để “independent” trở thành lý do trì hoãn critical fixes vô thời hạn.

### 17.3. Configuration management

- Global defaults có version.
- Domain overrides được khai báo và review.
- Secrets không copy qua config repository.
- Drift được phát hiện giữa declared và deployed configuration.
- Rollout có canary và rollback.
- Unknown configuration bị từ chối hoặc quarantine theo risk.

### 17.4. On-call và escalation

Mỗi domain cần primary/secondary on-call, incident commander path và dependency escalation. Global platform team vẫn cần fleet-level visibility để nhận biết sự cố correlated, nhưng không tự ý truy cập raw tenant data ngoài authority.

### 17.5. Shared support model

Có thể dùng một support portal chung, nhưng ticket routing cần theo domain owner. Incident có nhiều domains cần coordination protocol và một incident lead; không để mỗi team xử lý độc lập khi sự cố nằm ở shared identity, DNS hoặc artifact registry.

### 17.6. Upgrade burden

Mỗi instance cần:
- Patch OS/runtime/dependencies.
- Upgrade database/broker.
- Rotate certificates/keys.
- Update policy bundles.
- Test backup/restore.
- Security scanning.
- Capacity planning.
- Incident drills.

Nếu không có automation và fleet management, số instance tăng sẽ trực tiếp tăng operational toil và tạo configuration drift.

## 18. TCO: chi phí của shared và dedicated

So sánh chỉ dựa trên cloud bill thường bỏ qua staffing, risk và engineering complexity.

### 18.1. Thành phần chi phí

| Chi phí | Shared | Dedicated/Federated |
| --- | --- | --- |
| Compute/storage baseline | Cao hiệu suất chia sẻ | Có thể có idle capacity mỗi instance |
| Control plane operations | Một fleet nhỏ hơn | Nhiều databases, queues, controllers |
| Security | Một boundary lớn cần harden | Nhiều trust boundaries và key lifecycles |
| Upgrades | Một release train | Fleet rollout, compatibility và drift |
| On-call | Shared team nhưng blast radius rộng | Domain teams hoặc fleet support |
| Compliance | Central controls đơn giản hơn | Local evidence/retention và audit mapping |
| Customization | Giới hạn bởi common denominator | Autonomy cao, fork risk tăng |
| Incident cost | Có thể ảnh hưởng nhiều tenants | Có thể giảm blast radius |
| Integration | Ít endpoints hơn | Federation, routing và identity complexity |
| Migration | Ít di chuyển ban đầu | Chi phí setup và ongoing migrations |

### 18.2. TCO model

Có thể mô hình hóa:

\[
TCO = Infrastructure + Operations + Security + Compliance + Integration + ExpectedFailureCost
\]

ExpectedFailureCost có thể ước lượng từ xác suất incident × impact, nhưng cần ghi rõ assumptions và không dùng số giả chính xác.

### 18.3. Chi phí ẩn của dedicated

- Idle compute/database capacity.
- On-call coverage 24/7 cho nhiều instances.
- Patch lag do team không theo kịp.
- Policy divergence và conformance work.
- Duplicate catalog/inventory.
- Federation outages.
- Cross-domain support.
- Backup/restore complexity.
- License/provider account overhead.

### 18.4. Chi phí ẩn của shared

- Tenant-specific exceptions và workarounds.
- Hard-to-test authorization matrix.
- Shared dependency contention.
- Correlated failure và large blast radius.
- Compliance controls khó chứng minh.
- Một release bị giữ lại vì tenant có constraint đặc biệt.
- Central platform team trở thành bottleneck.

### 18.5. Break-even không chỉ là utilization

Dedicated có thể tốn compute hơn nhưng giảm expected incident cost hoặc đáp ứng legal boundary. Shared có thể rẻ hơn nhưng tạo chi phí engineering và approval kéo dài. Quyết định cần xem total cost và risk appetite.

## 19. Governance và ownership khi có nhiều domains

Federation cần xác định ai sở hữu global standards, local implementation và cross-domain decisions.

### 19.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Global platform governance | Capability contracts, minimum standards, fleet conformance |
| Domain platform owner | Instance lifecycle, local operations, capacity |
| Product owner | Tenant requirements, service ownership, budget |
| Security authority | Trust boundaries, identity, mandatory controls |
| Data governance | Residency, classification, evidence handling |
| SRE/operations | SLO, incident coordination, DR |
| Finance | Cost allocation và provider commitments |
| Developer experience | Consistent portal/catalog/golden paths |

### 19.2. Global standards

Global standards có thể quy định:
- Required identity claims.
- Minimum security baseline.
- Audit/evidence contracts.
- Metadata taxonomy.
- API compatibility.
- Incident reporting.
- Backup/restore verification.
- Release security and patch deadlines.

### 19.3. Local authority

Domain owner có thể:
- Quản lý local teams/approvers.
- Chọn capacity profiles trong global limits.
- Quản lý local deployment windows.
- Thêm policy chặt hơn.
- Điều phối local incident response.
- Quản lý local evidence retention nếu đáp ứng global minimum.

### 19.4. Cross-domain dependency governance

Service A domain X gọi service B domain Y cần:
- Consumer/provider owner.
- API contract and version.
- Identity and authorization.
- Network connectivity.
- Data-sharing classification.
- Rate limits and SLO.
- Incident contact.
- Deprecation/migration plan.

### 19.5. Exception không được mở rộng qua federation

Exception ở domain A không tự áp sang domain B. Nếu một resource chuyển domain, cần re-evaluate policy, evidence, owner và authority ở destination. Global invariants vẫn giữ hiệu lực.

## 20. Decision matrix: chọn mức isolation theo requirement

Bảng dưới đây là hướng dẫn khởi đầu, không phải quyết định tự động.

| Requirement | Logical isolation | Dedicated resource pool | Dedicated management domain | Independent platform |
| --- | --- | --- | --- | --- |
| Team quota khác nhau | Phù hợp | Có thể quá mức | Thường không cần | Không cần |
| Workload noisy neighbor | Cần thử quota/fairness | Thường phù hợp | Nếu queue/control plane cũng nghẽn | Chỉ khi failure/trust boundary rộng |
| SLO production cao hơn | Có thể chưa đủ | Node/worker pools riêng | Có thể cần | Khi control plane cần độc lập |
| Data residency khác | Chỉ khi data store hỗ trợ partition/region | Dedicated region/account có thể đủ | Khi governance data cũng phải tách | Khi nhiều control/data systems phải độc lập |
| Admin/trust roots khác | Thường không đủ | Không đủ nếu control plane shared | Có thể phù hợp | Nếu trust root và control plane phải tách |
| Policy approvers riêng | Policy scope có thể đủ | Không cần | Phù hợp | Không mặc định |
| Audit/evidence retention riêng | Partition và ACL có thể đủ | Dedicated store có thể đủ | Phù hợp | Khi audit boundary cần hoàn toàn độc lập |
| Scale tenant rất lớn | Sharding/cells | Cells/dedicated pools | Theo scale domain | Khi một domain vượt capacity envelope |
| Independent upgrade cadence | Release rings có thể đủ | Không nhất thiết | Phù hợp | Khi API/control plane phải khác version |
| Regulatory admin separation | Khó nếu global admin có quyền | Không đủ | Có thể cần | Nếu shared control plane vẫn có privileged access |
| Developer branding riêng | Portal config | Không cần | Không cần | Quá mức |
| Provider account quota | Quota/adapters | Dedicated account/project | Có thể không cần | Không mặc định |

### 20.1. Quy tắc chọn mức tối thiểu

1. Xác định control hoặc failure mode cần ngăn.
2. Tìm lớp đầu tiên có thể enforce boundary đáng tin.
3. Kiểm tra shared dependencies phía sau boundary đó.
4. Xác minh identity và credentials không vượt ranh giới.
5. Đo residual risk.
6. Chỉ nâng mức isolation nếu residual risk vượt appetite hoặc requirement bắt buộc.

### 20.2. Quyết định có thể là hybrid

Ví dụ:
- Portal và catalog có thể dùng chung.
- Identity federation chung nhưng domain-specific workload identities.
- Policy invariants chung, local policy bundles riêng.
- Evidence raw ở region riêng, chỉ federate signed summaries.
- Production clusters và provider accounts riêng.
- Shared documentation và capability contracts.

Hybrid thường giảm cost so với full duplication mà vẫn đáp ứng boundary.

## 21. Ví dụ thực tế: tách production domain cho workload regulated

### 21.1. Bối cảnh

Northstar Retail có ba nhóm workload:
- Checkout và fulfillment dùng shared IDP cho development/staging.
- Một business unit xử lý dữ liệu restricted cần approved region, key ownership và evidence retention riêng.
- Production checkout có SLO cao và cần maintenance window độc lập.

Shared IDP hiện có tenant isolation, RBAC, quotas và per-tenant queues. Tuy nhiên:
- Global platform operators có quyền quản trị cluster production dùng chung.
- Evidence collector gửi raw metadata về central store ở region không được chấp thuận cho regulated data.
- Một control-plane upgrade từng làm provisioning production dừng cùng staging.
- Production worker pool vẫn dùng chung provider account API quota.

### 21.2. Đánh giá

Không cần nhân bản mọi thứ ngay. Phân loại:
- Global capability contracts, portal shell và developer documentation có thể dùng chung.
- Regulated evidence/raw audit cần local store và key authority riêng.
- Production runtime cần dedicated account/cluster và network boundary.
- Production workflow workers/provider adapters cần riêng hoặc có execution identity/queue boundary đủ mạnh.
- Identity federation có thể dùng chung issuer nếu claims, admin roles và token trust đáp ứng; workload credentials cần riêng.
- Global policy invariants được phân phối versioned; local policies/approvers do regulated domain quản lý.

### 21.3. Target topology

1. Shared developer portal với tenant-aware routing.
2. Global service discovery chỉ chia sẻ metadata đã được phép.
3. Dedicated regulated management domain với local catalog/evidence.
4. Dedicated production control/workflow cell cho critical workloads.
5. Dedicated provider account, KMS keys và cluster.
6. Global conformance reporting nhận signed summaries, không nhận raw restricted evidence.
7. Local on-call, backup/restore và incident runbooks.

### 21.4. Migration sequence

- Dựng destination domain và verify trust/keys/network.
- Import service metadata và policy baselines.
- Shadow evaluate resources và compare evidence.
- Migrate một staging workload để test end-to-end.
- Migrate production workload theo maintenance window.
- Transfer provider bindings và ownership.
- Switch routing/operations.
- Verify SLO, audit, cost and access.
- Revoke source credentials.
- Retire source bindings sau khi evidence/retention được xác nhận.

### 21.5. Tiêu chí thành công

- Global operators không có quyền đọc raw restricted evidence.
- Production failure không làm staging control plane unavailable.
- Provider quota production không bị preview burst chiếm.
- Evidence nằm trong approved region và key authority.
- Developer vẫn dùng một entry point và capability contract nhất quán.
- Policy/upgrade drift giữa domains được phát hiện.
- On-call có thể vận hành và khôi phục từng domain độc lập.

## 22. Các câu hỏi kỹ thuật trước khi phê duyệt tách

### 22.1. Identity và access

- Ai có quyền admin trên source và destination?
- Có global credentials hoặc break-glass nào vượt boundary?
- Workload identity, secrets và key được cấp lại thế nào?
- Token audience, issuer và revocation được xử lý ra sao?
- Cross-domain calls được authorize thế nào?

### 22.2. Data và state

- Entity nào có stable ID?
- Source of truth ở đâu trước/trong/sau cutover?
- Raw evidence/audit có được phép replicate?
- Backup/restore và retention có tương thích?
- Quota reservations và active operations chuyển thế nào?
- Data divergence được phát hiện và xử lý ra sao?

### 22.3. Runtime và provider

- Provider account, region, network và DNS có cần tách?
- Shared KMS, registry, artifact store hoặc observability còn tạo correlated failure?
- Controller có quyền gì trên destination?
- Resource external IDs giữ nguyên hay recreate?
- Provider quota headroom được phân bổ thế nào?

### 22.4. Operations

- Ai on-call?
- Ai patch/upgrade?
- Ai chịu trách nhiệm vulnerability remediation?
- Backup restore test được thực hiện độc lập?
- SLO/error budget có đo riêng?
- Fleet dashboard có thể phát hiện domain drift?
- Incident cross-domain có commander và escalation path?

### 22.5. Economics và exit

- TCO 3 năm gồm staffing/operations là bao nhiêu?
- Có đủ nhân lực vận hành dedicated domain?
- Khi nào có thể merge lại nếu nhu cầu thay đổi?
- Exit plan cho provider/account/license là gì?
- Có thể export/import catalog, policies, evidence references và resource bindings?

## 23. Failure modes và cách xử lý

| Failure mode | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Global identity provider outage | Nhiều domains không xác thực được | Cached claims có TTL, emergency path, clear degraded mode |
| Federation registry outage | Không route được tenant/service | Local routing cache đã ký, bounded offline behavior |
| Global policy distribution outage | Domain không nhận policy mới | Version pinning, freshness limits, local mandatory baseline |
| Shared DNS outage | Nhiều instances không truy cập | Redundant DNS, local resolution, failover |
| Artifact registry outage | Deployments bị block | Replication/cache, signed artifacts, local mirror |
| One cell database failure | Tenants trong cell mất control plane | Cell DR, backup/restore, rebuild automation |
| Central portal outage | Developer không tạo request mới | Local API/CLI path nếu policy cho phép |
| Credential leak ở domain A | Attacker có thể tác động A | Scoped credentials, rotation, no global admin |
| Policy version divergence | Assurance không đồng nhất | Fleet conformance, version alerts, rollout deadlines |
| Evidence replication lag | Global dashboard stale | Freshness metadata, local authoritative view |
| Cross-domain network partition | Service dependencies lỗi | Explicit degraded contracts, retries/backpressure |
| Migration split-brain | Hai instances cùng quản lý resource | Single writer lease/authority, fencing tokens |
| Dedicated domain understaffed | Patch/incident response chậm | Readiness gate, shared SRE support, consolidation plan |

### 23.1. Split-brain

Đây là rủi ro quan trọng trong migration. Hai controllers cùng tin mình là owner có thể tạo duplicate resources, overwrite tags hoặc chạy destructive actions. Dùng writer lease, fencing token, ownership epoch và provider operation idempotency. Chỉ một authority được quyền mutate resource tại một thời điểm.

### 23.2. Global outage và local autonomy

Một domain có thể tiếp tục vận hành tác vụ đã được cấp phép trong thời gian global layer lỗi, nhưng phải có giới hạn:
- Cached policy chưa hết validity.
- Identity claims còn hiệu lực.
- Local audit vẫn ghi được.
- Không tạo trust mới hoặc thay global invariants offline.
- Reconcile event khi kết nối trở lại.

### 23.3. Dedicated domain không có người vận hành

Không nên tách production domain nếu không có on-call, patching, backup restore và incident capability. Dedicated infrastructure không tự động làm reliability cao hơn.

## 24. Governance metrics và SLO cho fleet

Khi có nhiều domains, cần đo cả health từng domain lẫn mức nhất quán toàn fleet.

| Metric | Ý nghĩa |
| --- | --- |
| Domains/cells by tier | Mức phân mảnh kiến trúc |
| Tenants per cell | Blast radius và density |
| Cross-domain dependency count | Mức coupling |
| Policy conformance rate | Domain có đáp ứng global baseline |
| Version skew | Chênh lệch platform/policy versions |
| Upgrade lead time | Tốc độ rollout fleet |
| Failed upgrade/rollback rate | Chất lượng release |
| Domain SLO/error budget | Reliability theo boundary |
| Correlated incident count | Sự cố vẫn lan qua shared dependencies |
| Credential scope violations | Trust boundary có bị vượt |
| Evidence residency violations | Governance data nằm sai nơi |
| Fleet operational toil | Chi phí vận hành nhiều instances |
| Idle capacity ratio | Over-provisioning do tách |
| Migration success/rollback rate | Chất lượng chuyển domain |
| Cross-domain API availability | Federation reliability |

### 24.1. SLO minh họa

- 100% domains có owner/on-call và backup/restore runbook.
- 100% domains báo policy/software version và conformance.
- Critical security patches được rollout trong deadline đã định.
- Không có workload credential có quyền admin ngoài domain nếu không có exception governance.
- 100% migration có single-writer enforcement và rollback/forward-fix plan.
- Global discovery không expose restricted raw metadata.
- Cross-domain dependency outage có degraded-mode behavior được test.

Các mục tiêu phải phản ánh risk appetite và năng lực vận hành. Không đặt SLO cho số lượng instance; đo outcome và residual risk.

### 24.2. Review topology định kỳ

Tối thiểu theo chu kỳ hoặc khi có trigger:
- Tenant growth vượt cell capacity.
- New regulatory requirement.
- Incident cho thấy blast radius lớn hơn giả định.
- Domain không đủ staffing.
- Shared dependency mới xuất hiện.
- TCO hoặc idle capacity thay đổi đáng kể.
- Platform version divergence vượt giới hạn.

## 25. Bộ kiểm thử architecture boundary

### 25.1. Isolation và identity

1. Tenant A không đọc resource/evidence tenant B.
2. Domain A workload identity không assume role ở domain B.
3. Global portal không bypass destination authorization.
4. Break-glass domain A không mở domain B.
5. Revoked user/group claims không giữ quyền vô hạn.
6. Cross-domain API call yêu cầu explicit audience/scope.
7. Resource transfer không tạo khoảng trống hoặc overlap quyền.
8. Destination từ chối operation có tenant/domain binding sai.

### 25.2. Control plane và policy

9. Upgrade cell A không làm cell B unavailable.
10. Global policy update có version/signature và staged rollout.
11. Domain policy không thể nới global invariant.
12. Policy distribution outage có freshness/degraded behavior.
13. One cell database failure không làm các cells khác mất local state.
14. Shared catalog chỉ hiển thị metadata được phép.
15. Evaluator versions được báo cáo và conformance test.

### 25.3. Data/evidence residency

16. Raw restricted evidence không replicate ngoài approved region.
17. Key của domain A không decrypt data domain B.
18. Global reporting chỉ nhận approved summary/attestation.
19. Retention/deletion được thực thi tại domain authority.
20. Evidence export có audit và authorization.
21. Backup/restore giữ data residency và key controls.

### 25.4. Migration và split-brain

22. Source/destination không cùng mutate một resource.
23. Fencing token ngăn stale controller sau cutover.
24. In-flight operations không execute duplicate.
25. Quota reservations transfer exactly-once hoặc có reconciliation.
26. Rollback sau partial cutover giữ được data consistency.
27. Credentials source được revoke sau successful cutover.
28. Resource external IDs được map chính xác.
29. Audit history giữ original actor/time/provenance.
30. Destination restore được từ backup và declarative config.

### 25.5. Reliability và scale

31. Cell failure không vượt blast-radius budget.
32. Global identity outage có tested degraded mode.
33. Queue/provider burst của cell A không làm cell B throttle.
34. Autoscaling có downstream limits.
35. Fleet upgrade có canary/rollback.
36. Shared DNS/artifact/registry dependency có failure test.

Acceptance test phải chứng minh boundary qua real authorization paths và provider operations; chỉ kiểm tra cấu hình Terraform hoặc network diagram là chưa đủ.

## 26. Bài tập: chọn topology cho một IDP nhiều business units

**Bối cảnh:** Organization Northstar Retail có:
- Checkout và fulfillment dùng shared development/staging.
- Analytics chạy batch workloads lớn.
- Một regulated unit cần data residency và key authority riêng.
- Production checkout có SLO cao và maintenance window độc lập.
- Global service catalog và portal đang được nhiều teams sử dụng.
- Một platform team trung tâm và các domain teams có năng lực vận hành khác nhau.

### 26.1. Nhiệm vụ

1. Vẽ dependency graph của portal, catalog, identity, policy, evidence, workflow và runtime.
2. Xác định trust boundaries và global invariants.
3. Phân biệt requirements nào chỉ cần quota/namespace, requirements nào cần dedicated resource pools.
4. Chọn thành phần nên tách: evidence, keys, provider accounts, clusters, queues, workers, policy authority.
5. Đề xuất topology shared management/dedicated data plane hoặc federation.
6. Xác định global/local policy ownership và precedence.
7. Thiết kế identity federation và workload credentials.
8. Lập decision record có risk, TCO, assumptions và review trigger.
9. Lập migration sequence, shadow mode, cutover và rollback.
10. Xử lý in-flight operations và quota reservations.
11. Đặt SLO cho từng domain và shared dependencies.
12. Viết tests cho split-brain, cross-domain access và evidence residency.
13. Thiết kế fleet dashboard, upgrade rings và on-call.
14. Đề xuất tiêu chí khi nào merge lại hoặc tạo thêm cell.

### 26.2. Gợi ý hướng giải

- Giữ global portal và capability contracts chung để developer experience nhất quán.
- Dùng logical tenant isolation cho teams có trust/policy tương đồng.
- Tách evidence/key authority cho regulated domain nếu data boundary yêu cầu.
- Dedicated production account/cluster/worker pool khi SLO và blast radius khác biệt.
- Dùng cell-based architecture cho scale và failure isolation.
- Federation chia sẻ standards và minimal metadata; không replicate raw evidence tùy tiện.
- Một writer authority duy nhất trong migration.
- Conformance tests và fleet management ngăn policy/version drift.
- Dedicated domain chỉ được go-live khi có staffing, DR và operational readiness.

## 27. Game day: cô lập một cell và xác minh blast radius

### 27.1. Giả thuyết

“Khi control plane hoặc worker pool của cell A gặp sự cố, tenants ở cell B tiếp tục dùng platform trong SLO; global discovery có thể degraded nhưng không làm lộ dữ liệu; recovery của A không tạo split-brain hoặc duplicate operations.”

### 27.2. Chuẩn bị

- Hai test cells A/B với tenants riêng.
- Một shared dependency được chọn rõ (ví dụ identity federation hoặc artifact registry).
- Bật per-cell API, queue, worker, database, SLO và audit metrics.
- Có rollback, restore và incident commander.
- Đặt stop conditions nếu cross-cell data access hoặc production-like impact xảy ra.

### 27.3. Các bước

1. Chạy baseline requests và operations ở cả hai cells.
2. Tạo backlog workload ở cell A.
3. Inject failure vào worker pool hoặc local control-plane database của A.
4. Xác minh cell B vẫn nhận/hoàn tất operations.
5. Thử truy cập evidence/resource của B từ identity A.
6. Kiểm tra global portal/discovery khi federation dependency bị chậm.
7. Revoke một workload identity ở A và xác minh credentials không dùng được.
8. Khôi phục A từ backup hoặc failover theo runbook.
9. Drain queue theo bounded rate, kiểm tra idempotency và fencing.
10. Reconcile resource inventory, quota, audit và evidence.
11. Đối chiếu SLO/correlated failure và dependency graph.
12. Ghi action items nếu shared dependency vẫn làm hai cells cùng lỗi.

### 27.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Failure isolation | Cell B giữ SLO trong khi A lỗi |
| Identity boundary | A không đọc/assume quyền B |
| Data boundary | Evidence/raw metadata không cross-cell |
| Single writer | Không có duplicate controllers/mutations |
| Recovery | A khôi phục với audit/state nhất quán |
| Queue safety | Drain không tạo thundering herd |
| Shared dependency visibility | Correlated dependency được nhận diện |
| Operational readiness | On-call/restore/runbooks thực hiện được |
| Governance | Policy versions/conformance vẫn được báo cáo |
| Developer experience | Portal hiển thị degraded state và next action |

## 28. Anti-pattern khi quyết định tách platform

### 28.1. Tách vì “nhiều tenants quá”

Tenant count đơn thuần không chứng minh cần instance riêng. **Đo resource scale, contention và failure impact**.

### 28.2. Tách cluster nhưng dùng global admin credentials

Blast radius vẫn toàn bộ. **Tách workload identity và privilege boundary**.

### 28.3. Nhân bản toàn bộ platform cho một yêu cầu nhỏ

Tạo operational burden không cần thiết. **Tách đúng capability hoặc resource pool**.

### 28.4. Federation không có global invariants

Mỗi domain tự chọn security baseline. **Định nghĩa standards, conformance và versioning**.

### 28.5. Global portal được coi là authority

UI route sai có thể gây cross-tenant. **Destination luôn xác minh identity và tenant binding**.

### 28.6. Hai controllers cùng quản lý một resource

Có thể gây duplicate create/delete và tag drift. **Single writer, fencing token và ownership epoch**.

### 28.7. Copy raw evidence vào global store

Vi phạm residency/privacy hoặc mở rộng access. **Federate minimal metadata và signed summaries**.

### 28.8. Dedicated domain không có on-call/DR

Instance riêng trở thành điểm lỗi không được vận hành. **Readiness gate trước go-live**.

### 28.9. Local policy nới global invariant

Tạo policy fork không an toàn. **Global mandatory controls có precedence rõ**.

### 28.10. Migration chỉ đổi DNS

Identity, quota, audit, in-flight operations và provider bindings vẫn ở source. **Migration theo state và authority, không chỉ routing**.

### 28.11. Rollback không xét data divergence

Quay về source có thể mất writes mới. **Định nghĩa point-of-no-return và forward-fix**.

### 28.12. Quá nhiều cells quá nhỏ

Tăng idle capacity, patching và on-call. **Chọn cell size dựa trên blast radius và TCO**.

### 28.13. Không có exit strategy

Dedicated domain tồn tại mãi dù nhu cầu biến mất. **Đặt review triggers và merge/consolidation plan**.

## 29. Checklist trước khi quyết định tách

1. Problem statement và affected tenants đã rõ?
2. Có evidence/metrics/incident cho thấy shared model không đáp ứng?
3. Trust boundary và threat model đã xác định?
4. Regulatory/data residency/key requirements đã được kiểm chứng?
5. Control plane và data plane boundary đã phân biệt?
6. Shared dependencies và correlated failure đã vẽ?
7. Quota/fairness/bulkheads hiện tại đã được đánh giá?
8. SLO và maintenance windows có khác biệt đáng kể?
9. Identity/admin/workload credentials có cần trust roots riêng?
10. Data/evidence/audit có cần store, key hoặc retention riêng?
11. Capability nào thực sự cần tách?
12. Logical isolation hoặc dedicated resource pools có đủ không?
13. Dedicated management domain có giải quyết đúng authority issue?
14. Independent platform có đủ lý do và staffing?
15. Global invariants và local policies đã phân định?
16. Federation/API/catalog contracts có tương thích?
17. TCO gồm infrastructure, staffing, compliance và expected failure cost?
18. Destination có on-call, backup/restore và patch capability?
19. Migration unit, source of truth và single-writer plan rõ?
20. In-flight operations, quota và resource bindings được xử lý?
21. Shadow mode và conformance tests có?
22. Cutover/rollback/forward-fix có owner và stop conditions?
23. Credential revoke/rotation và key ownership có kế hoạch?
24. Data residency/retention/deletion được giữ trong migration?
25. Fleet management và release rings có sẵn?
26. SLO/blast-radius metrics đo được trước và sau?
27. Cross-domain dependencies có degraded mode?
28. Exit/consolidation trigger có xác định?
29. Developer experience và support routing có nhất quán?
30. Decision record có approvers, review date và residual risks?

## 30. Checklist vận hành sau khi đã tách

1. Mỗi domain/cell có owner và on-call?
2. Platform/policy versions có được fleet inventory?
3. Global conformance và local policy drift có được đo?
4. Identity federation và workload credentials được review/rotate?
5. Không có global admin credential không cần thiết?
6. Evidence/raw data ở đúng region và key authority?
7. Shared dependencies có SLO và failure drills?
8. Cell capacity, queue wait và utilization có headroom?
9. Upgrade rings và rollback được kiểm chứng?
10. Backup/restore được test độc lập?
11. Cross-domain APIs có contract/version/owner?
12. Audit và evidence federation không lộ raw restricted data?
13. Tenant routing và authorization được verify ở destination?
14. In-flight migration/transfer có single writer?
15. On-call và incident coordination được diễn tập?
16. TCO, idle capacity và operational toil được theo dõi?
17. Shared failure correlation có được phân tích?
18. Review trigger cho rebalancing/merge/new cell có được thực hiện?

## 31. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, quyết định tách không gian quản lý hoặc hệ thống nền tảng là bài toán cân bằng giữa **trust, compliance, blast radius, SLO, scale, autonomy và total cost of ownership**. Một shared IDP có thể phục vụ nhiều nhóm an toàn nếu tenant isolation, identity, quota, fairness, policy và evidence được enforce đúng. Khi yêu cầu khác biệt vượt khả năng của logical isolation hoặc shared failure domain, tổ chức có thể tách resource pools, management domains, control planes hoặc xây dựng federation/cells.

Quy trình ra quyết định nên đi từ **xác định boundary cần bảo vệ → thu thập evidence và dependency graph → đánh giá các mức isolation → chọn thành phần tối thiểu cần tách → thiết kế identity/policy/data/operations → ghi decision record → migration shadow/cutover → verify SLO và residual risk → quản lý fleet và review định kỳ**. Tách cluster mà vẫn giữ global credentials hoặc shared evidence store có thể không giảm blast radius; tạo nhiều platform instances mà thiếu staffing và fleet automation có thể làm reliability xấu hơn.

Mục tiêu không phải tối đa hóa số lượng platform instances. Mục tiêu là đặt đúng ranh giới để mỗi nhóm có quyền tự chủ phù hợp, dữ liệu và workload được bảo vệ, sự cố không lan quá phạm vi chấp nhận và developer vẫn có một trải nghiệm self-service nhất quán. Khi quyết định dựa trên evidence, có ownership và có kế hoạch chuyển đổi/thoát rõ ràng, IDP có thể mở rộng từ một nền tảng dùng chung sang mô hình nhiều domain mà vẫn giữ được chuẩn kỹ thuật và khả năng vận hành.
