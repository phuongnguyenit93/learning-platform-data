# Thiết lập quota, giới hạn chi phí và danh mục dịch vụ được phép sử dụng

## 1. Vì sao chính sách đa nhóm cần cả quota, ngân sách và danh mục được phép?

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Khi IDP chỉ phục vụ một nhóm thử nghiệm, việc cho phép mọi người tạo môi trường có vẻ tiện lợi. Nhưng khi hàng chục team cùng sử dụng cloud, Kubernetes, CI/CD, managed database và các SaaS bên ngoài, sự tiện lợi đó phải đi kèm một mô hình kiểm soát có thể giải thích và thực thi.

Giả sử hai nhóm **checkout** và **fulfillment** cùng có quyền tạo PostgreSQL staging. Một developer checkout mở nhiều pull request; mỗi pull request tự tạo preview environment và database. Cùng lúc, một workload CI bị lỗi phát hàng trăm yêu cầu lặp, cloud provider đang gần chạm quota instance và hóa đơn tháng này chỉ được cập nhật đến hôm qua. Nếu IDP chỉ ẩn nút “Tạo database lớn” trên portal, nó không thể ngăn script, bot hoặc workflow phát sinh tài nguyên ngoài dự kiến.

Ba cơ chế cần được phân biệt:

- **Quota:** giới hạn **lượng tài nguyên hoặc mức sử dụng kỹ thuật** theo tenant, team, môi trường, loại dịch vụ, profile hoặc thời gian. Ví dụ tối đa ba preview hoạt động mỗi team.
- **Giới hạn chi phí và ngân sách:** giới hạn hoặc điều tiết **mức chi tiêu đã phát sinh, đang cam kết hoặc dự kiến**, với chính sách cảnh báo, phê duyệt và xử lý vượt ngưỡng. Ví dụ ngân sách staging hàng tháng của sản phẩm.
- **Danh mục dịch vụ được phép sử dụng (service allowlist/entitlement catalog):** xác định **những capability, template, resource kind, provider, phiên bản và profile nào** được tenant hay actor sử dụng trong một ngữ cảnh cụ thể. Ví dụ staging chỉ được dùng PostgreSQL small/medium ở vùng được phê duyệt, không được tạo database công suất cao hoặc dịch vụ thử nghiệm chưa được đánh giá.

Một yêu cầu chỉ được phép đi tiếp khi **danh mục cho phép hành động**, **danh tính và quyền hợp lệ**, **quota còn capacity** và **quy tắc chi phí/budget được thỏa mãn**. Đây là những quyết định liên quan nhưng không nên ép thành một cờ “allowed=true” thiếu lý do.

Trong chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, bài này hướng dẫn thiết kế từ chính sách đến thực thi: tenant hierarchy, quota reservation nguyên tử, ước tính chi phí, accounting, service entitlements, approval, integration provider và đo developer experience.

> **Nguyên tắc:** Một biểu đồ quota/cost trên portal chỉ là **bản chiếu để quan sát**. Những giới hạn có tác động đến việc tạo/sửa/xóa tài nguyên phải được kiểm tra và giữ chỗ tại **đường ghi có thẩm quyền**, trước khi worker thực thi side effect, đồng thời được đối soát với tài nguyên thực tế.

## 2. Từ vựng và các ranh giới cần thống nhất

| Khái niệm | Ý nghĩa | Ví dụ | Điều không nên suy ra |
| --- | --- | --- | --- |
| Tenant | Đơn vị quản trị quyền, resource ownership và quota | product checkout | Tenant không nhất thiết trùng team hoặc cloud account |
| Resource quota | Giới hạn số lượng/công suất một loại tài nguyên | 10 managed DB active | Không phải giới hạn tiền chính xác |
| Rate limit | Giới hạn tần suất request | 20 create attempts/giờ | Không thay active-resource quota |
| Concurrency limit | Giới hạn số job đang chạy đồng thời | 3 provisioning jobs/team | Không giới hạn tổng DB đã tạo |
| Soft limit | Ngưỡng cảnh báo hoặc yêu cầu xem xét | 80% budget tháng | Không nhất thiết chặn ngay |
| Hard limit | Ngưỡng cưỡng chế tại thời điểm xét | 3 preview active/team | Không bảo đảm provider không có resource ngoài IDP |
| Budget | Mức chi tiêu mục tiêu cho một kỳ/scope | ngân sách staging/tháng | Không đồng nghĩa số tiền cloud đã khóa cứng |
| Actual spend | Chi phí đã được ghi nhận theo nguồn billing | số liệu đến hết ngày trước | Thường không phải realtime |
| Committed/allocated cost | Chi phí dự kiến/đã giữ cho resource | capacity reservation cho DB | Không đồng nghĩa hóa đơn cuối |
| Forecast | Ước tính chi tiêu tương lai | expected month-end spend | Có sai số về giá, lưu lượng và discount |
| Service entitlement | Quyền sử dụng một capability/profile | tenant được phép dùng ManagedPostgres small | Không đồng nghĩa mọi developer tenant đều có quyền tạo |
| Catalog entry | Mô tả dịch vụ/template và hướng dẫn | PostgreSQL golden path | Có trong catalog không có nghĩa được phép ở production |
| Approval | Quyết định cấp quyền ngoại lệ/action | duyệt DB production profile large | Không thay quota reservation hoặc provider IAM |
| Reservation | Giữ tạm capacity trước khi provision | một slot preview | Cần TTL, chuyển trạng thái và reconciliation |
| Usage ledger | Sổ theo dõi tài nguyên đang chiếm hạn mức | active DB, reserved CPU | Không tự xác nhận provider đã hoàn tất |
| Chargeback/showback | Ghi nhận hoặc phân bổ chi phí cho đơn vị | chi phí theo product/cost center | Không tự sinh quyền admin đối với resource |

### 2.1. Có ít nhất ba loại “không đủ”

1. **Không đủ quyền:** caller không có grant cho action/tenant/resource.
2. **Không đủ capacity:** tenant hết quota, provider hết giới hạn hoặc worker queue quá tải.
3. **Không đủ ngân sách:** dự kiến hoặc chi phí thực tế vượt quy tắc tài chính.

Trả lỗi “Bạn không có quyền” cho một request bị từ chối vì quota gây hiểu nhầm. Ngược lại, một request trái policy không thể được cho phép chỉ vì người dùng còn nhiều ngân sách.

### 2.2. Tách giới hạn kỹ thuật khỏi giới hạn tài chính

Một PostgreSQL instance có thể có số lượng “1 DB” nhưng chi phí rất khác nhau theo profile, region, storage, backup, HA và lưu lượng. Vì vậy **quota đếm DB** không thể thay hoàn toàn ngân sách. Đồng thời ngân sách không thể bảo vệ một hệ thống khỏi hết IP addresses, provider API throttling hoặc CPU scheduler slots nếu chưa quản lý giới hạn tài nguyên.

## 3. Xác định scope: tổ chức, sản phẩm, team, môi trường và resource

Một công ty có thể tổ chức các scope như sau:

- **Organization retail:** các guardrails vùng dữ liệu, trần chi phí tổng, quyền cloud account.
- **Product checkout:** ngân sách riêng, quota staging databases và dịch vụ được phép.
- **Team checkout-backend:** quota preview, concurrency và role grants riêng.
- **Environment staging/production:** profiles và approval khác nhau.
- **Service checkout-api:** owner, resource bindings và các yêu cầu đặc biệt.
- **Provider/account/region:** capacity/quota thực tế của cloud hoặc SaaS, có thể dùng chung nhiều tenant.

Không nhất thiết mọi tổ chức đều sử dụng đủ sáu chiều. Điều cần thiết là **mỗi request có validated tenant context** để xác định tập policy/quota liên quan.

### 3.1. Một cây quota ví dụ

~~~mermaid
flowchart TB
    Org["Organization: retail | tổng ngân sách / provider limits"] --> ProductA["Product: checkout | ngân sách và DB quota"]
    Org --> ProductB["Product: fulfillment | ngân sách và DB quota"]
    ProductA --> TeamA["Team: backend | preview và CI concurrency"]
    ProductA --> TeamB["Team: frontend | preview và CI concurrency"]
    ProductB --> TeamC["Team: logistics | preview và CI concurrency"]
    TeamA --> Env["Service/environment request"]
    Env --> Provider["Cloud account / region thực thi"]
    Policy["Global security & regional policies"] -. "Applies across hierarchy" .-> Org
    Policy -. "Restrictions" .-> Env
~~~

Đây là sơ đồ **phân cấp chính sách logic**, không phải bảo đảm account cloud của mỗi team đã độc lập. Provider quota thường nằm ở một **chiều ngang khác**: nhiều products có thể cùng tiêu thụ một cloud account; cần kiểm soát tổng usage của account ngoài quota product.

### 3.2. Chính sách ở parent không được child tùy tiện nới

Ví dụ parent cấm resource production không mã hóa; product có thể chọn profile chặt hơn nhưng không tự hủy yêu cầu encryption. Một soft budget ở organization không tự động thành hard budget ở mọi child nếu không có quy tắc rõ. Cần quy định **policy precedence**, cách kết hợp deny/allow và ngoại lệ có phê duyệt.

### 3.3. Không dùng tên làm khóa authority

Tenant ID, team ID, cost center ID và resource logical ID nên ổn định khi nhóm đổi tên. Alias/display name phục vụ UI; quota ledger và audit phải gắn **immutable scope identifiers**. Nếu nhóm đổi tên mà quota reset, một tenant có thể vô tình hoặc cố ý tránh giới hạn cũ.

## 4. Tập hợp ba quyết định: entitlement, quota, cost

Hãy coi một request tạo ManagedPostgres staging là một chuỗi quyết định có điều kiện:

1. **Identity/ownership:** caller có quyền trên product/team/service không?
2. **Service entitlement:** product được dùng ManagedPostgres và profile/region này không?
3. **Security policy:** môi trường và data classification có yêu cầu encryption/backup/network không?
4. **Quota:** còn DB count, storage capacity, active operations và provider capacity không?
5. **Budget/cost:** expected spend có nằm trong giới hạn, cần cảnh báo hay approval không?
6. **Commit intent:** có thể ghi operation và giữ reservation bền vững không?
7. **Execute:** worker dùng module/profile/provider identity đã duyệt, không để payload đổi scope.
8. **Verify/reconcile:** actual resource đạt điều kiện Ready và được ghi vào ledger, inventory, catalog.

~~~mermaid
flowchart TD
    User["Developer / CLI / CI"] --> API["IDP self-service API"]
    API --> Identity["Verify subject, tenant, owner, action"]
    Identity --> Ent["Service entitlement & profile allowlist"]
    Ent --> Guard["Security/region/environment policy"]
    Guard --> Quota["Atomic quota reservation"]
    Quota --> Budget["Cost estimate + budget decision"]
    Budget --> Decide{"Permit, approval, deny?"}
    Decide -->|"Deny"| Reject["Structured error + guidance"]
    Decide -->|"Needs approval"| Approval["Approval request + reservation policy"]
    Approval --> Ops["Durable operation + outbox"]
    Decide -->|"Permit"| Ops
    Ops --> WF["Workflow + provider adapter"]
    WF --> Provider["IaC / cloud / Kubernetes"]
    Provider --> Verify["Observe + verify Ready"]
    Verify --> Ledger["Usage, cost commitments, inventory reconciliation"]
    Ledger --> Status["Operation status + audit + UX"]
~~~

**Lưu ý:** Thứ tự giữa *reservation* và *approval* có thể thay đổi tùy mức chiếm chỗ, TTL và sản phẩm; một yêu cầu chờ duyệt lâu không nên giữ quota vô hạn. Sơ đồ thể hiện các checkpoint logic, **không khẳng định quota và operation database tự động có transaction chung**. Khi ở các storage riêng, cần một protocol đảm bảo tính nhất quán/compensation.

## 5. Thiết kế danh mục dịch vụ được phép sử dụng

**Service catalog** của IDP có thể liệt kê những dịch vụ sẵn có và tài liệu sử dụng. Nhưng **entitlement catalog** phải trả lời câu hỏi khác: tenant, actor và environment cụ thể **được phép yêu cầu capability nào, với profile nào và điều kiện nào?**

### 5.1. Định nghĩa capability có version

Một capability nên mô tả:

- Stable capability ID, tên và mục đích.
- Resource kind, golden path/template version.
- Những profile được hỗ trợ và thuộc tính kỹ thuật.
- Supported environments/regions/providers.
- SLO hoặc completion contract: accepted, provisioned, Ready, smoke test.
- Data classification, network, retention và backup requirements.
- Cost model hoặc unit-cost reference.
- Owner/on-call, docs và vòng đời (experimental, supported, deprecated, retired).
- Các action create/update/delete/observe có thể thực hiện.
- Điều kiện approval và exception.

Ví dụ product checkout có thể nhìn thấy mục Catalog “Managed PostgreSQL”, nhưng backend chỉ cho phép **postgres-small** tại staging. UI nên hiển thị lựa chọn bị hạn chế với lời giải thích, thay vì giấu thông tin rồi để người dùng phải đoán.

### 5.2. Allowlist phải theo tổ hợp ngữ cảnh

Không nên viết rule chung chung “checkout được dùng database” nếu production, region và data classification có rủi ro khác nhau.

| Capability | Environment | Profiles được phép | Điều kiện bổ sung |
| --- | --- | --- | --- |
| HTTP API template | Development/staging | basic, hardened | Owner team hợp lệ |
| ManagedPostgres | Development | small | TTL và storage cap |
| ManagedPostgres | Staging | small, medium | Quota, backup policy |
| ManagedPostgres | Production | medium, ha-approved | Approval, encryption, DR profile |
| Preview environment | PR sandbox | small | TTL tối đa, quota theo team |
| Object storage | Staging | internal-only | Encryption, bucket ownership |
| External SaaS integration | Theo tenant | approved integrations | Data classification và contract |
| Experimental managed service | Production | Không | Mặc định không cấp cho production |

Các tên profile là **ví dụ**. Allowlist không nên chỉ dựa trên tên marketing của provider: cần map tới module/version/region và kiểm soát cấu hình thật để người dùng không nâng class bằng một field khác.

### 5.3. Catalog và entitlement là hai vòng đời

Một capability có thể:

- **Được khám phá**, nhưng chưa được phép dùng vì beta hoặc thiếu approval.
- **Được phép tạo mới**, với profile đã duyệt.
- **Đang deprecated**, resource cũ được vận hành nhưng create mới bị chặn.
- **Retired**, không nhận create và có kế hoạch migration/decommission.
- **Restricted production**, dù staging vẫn dùng bình thường.

Tách **visibility** khỏi **create eligibility** giúp developer biết có lựa chọn nào và làm sao xin quyền, thay vì thấy “không có dịch vụ” dù dịch vụ thực sự tồn tại.

## 6. Mô hình entitlement dưới dạng chính sách có thể kiểm tra

Một ví dụ YAML logic:

~~~yaml
# Service entitlement minh họa, không phải schema chuẩn của một sản phẩm.
entitlement:
  id: checkout-postgres-staging-v3
  version: 3
  tenantId: tnt-checkout
  capabilityId: managed-postgres
  permittedActions: [create, observe, resize-request]
  environments: [development, staging]
  allowedProfiles:
    - postgres-small
    - postgres-medium
  allowedRegions:
    - approved-region-1
  constraints:
    encryptionRequired: true
    backupPolicy: staging-standard
    publicEndpointAllowed: false
    storageGiBMax: 200
  governance:
    approvalRequiredFor:
      - resize-beyond-medium
    ownerTeamId: team-checkout-backend
    expiresAt: "2027-06-30T00:00:00Z"
  status: ACTIVE
~~~

Một **entitlement** như trên không nên được người dùng tự cấp bằng cách gửi profile khác. Backend phải lấy bản có thẩm quyền, kiểm tra **version, trạng thái và expiry**, sau đó kết hợp với quyền actor, quota và budget.

### 6.1. Deny by default ở các capability nhạy cảm

Với dịch vụ mới, provider beta, profile có chi phí/rủi ro lớn hoặc resource có tác động dữ liệu, một chính sách mặc định **không cho create cho đến khi được phê duyệt** thường an toàn hơn “đã xuất hiện trong catalog thì ai cũng dùng được”.

Tuy nhiên, default deny cần đi kèm **con đường xin quyền/quota rõ ràng**. Nếu mọi hành động nhỏ đều phải mở ticket, IDP sẽ thất bại ở mục tiêu self-service.

### 6.2. Parent policy và ngoại lệ

Giả sử organization cấm database không mã hóa. Product checkout không thể mở allowlist để cho phép “unencrypted-large”. Exception nếu được phép phải có **approval, scope, lý do, thời hạn và audit**, và không thể vượt các guardrails bất khả miễn trừ theo quy định tổ chức.

### 6.3. Tránh policy phân tán

Không nên có ba danh sách tự quản:

- Portal có danh sách profile.
- CLI có enum hard-coded khác.
- Worker tự quyết profile theo cloud provider default.

Một **versioned capability registry** cùng policy evaluation nên là nguồn cho form/options, CLI validation và server-side enforcement. Frontend có thể cache để tăng UX nhưng server phải xác minh ở lúc ghi.

## 7. Phân loại quota: thứ gì cần được giới hạn?

Một quota policy đủ tốt thường có nhiều chiều, không chỉ count resources.

### 7.1. Số resource đang tồn tại

- Active databases, preview environments, repositories hoặc buckets.
- Các service production, các public endpoints hoặc domain records.
- Tài nguyên shared theo owner/consumer allocation.

### 7.2. Công suất và hiệu năng

- CPU/memory requests hoặc limits của Kubernetes.
- Storage GiB, IOPS tier, network egress allowance.
- Số concurrent builds/jobs hoặc runner minutes.
- Connection pools, API tokens, message topics, partitions.

### 7.3. Tốc độ và concurrency

- Rate limit create/update calls per minute/hour.
- Concurrent provisioning operations.
- Số workflow step cùng sử dụng một provider account.
- Tốc độ đọc catalog/query API khi một tenant phát lưu lượng bất thường.

### 7.4. Thời hạn vòng đời

- TTL của preview, development DB hoặc sandbox.
- Thời gian tối đa giữ một reservation chưa hoàn tất.
- Retention cho backup/logs theo policy.
- Thời gian tối đa một resource không có owner hợp lệ được để tồn tại trước khi cần review.

### 7.5. Hard và soft limits

| Loại | Hành vi thường dùng | Ví dụ |
| --- | --- | --- |
| Hard count | Từ chối create khi vượt | 3 preview active/team |
| Hard capacity | Từ chối hoặc yêu cầu giảm profile | 16 vCPU requested/team staging |
| Hard concurrency | Xếp hàng hoặc không nhận thêm job | 2 DB provisioning đồng thời |
| Rate limit | Trả 429/backoff hoặc queue | 10 create attempts/phút |
| Soft budget | Cảnh báo, yêu cầu review | 80% ngân sách tháng |
| Hard budget admission | Chặn yêu cầu mới theo quy tắc dự báo | Projected spend vượt trần policy |
| Provider quota | Hệ provider từ chối khi vượt | Cloud account instance cap |
| Governance limit | Deny nếu không thuộc allowlist | Không dùng public endpoint ở staging |

Một hard budget admission **không đồng nghĩa hóa đơn thực tế không bao giờ vượt trần**, vì tài nguyên đã hoạt động có thể tiếp tục sinh chi phí, pricing thay đổi và dữ liệu billing đến muộn. Cần truyền đạt hạn chế này ngay trong mô hình sản phẩm.

## 8. Quota hierarchy và cách đếm usage

Ví dụ tổ chức **retail** có tối đa 40 preview hoạt động, product **checkout** tối đa 12, team **checkout-backend** tối đa 4, đồng thời cloud account staging có tối đa 50 namespaces theo giới hạn quản lý nội bộ.

Một preview của checkout-backend chiếm:

- 1 đơn vị ở quota team.
- 1 đơn vị ở quota product.
- 1 đơn vị ở quota organization.
- 1 slot ở nhóm capacity/account có liên quan.

**Đó không phải đếm trùng sai:** cùng resource được tính **một lần ở mỗi phạm vi quota khác nhau**. Lỗi đếm trùng là khi resource bị tính hai lần **trong cùng phạm vi** vì có hai team maintainers hoặc hai event giống nhau.

### 8.1. Usage states

Nên phân biệt ít nhất:

- **RESERVED:** slot được giữ cho operation chưa cấp phát xong.
- **ACTIVE:** resource tồn tại và tiếp tục chiếm quota.
- **RELEASING:** đã yêu cầu xóa, chưa xác minh provider đã xóa.
- **RELEASED:** quota được giải phóng sau khi thỏa điều kiện.
- **UNCERTAIN:** không rõ provider đã tạo/xóa hay chưa; cần đối soát.
- **EXEMPT/LEGACY:** tài nguyên có ngoại lệ hoặc chưa được nhập đầy đủ vào ledger; không được tự bỏ qua trong capacity planning.

Không giải phóng slot ngay khi user bấm delete nếu cloud resource còn tồn tại và chiếm capacity. Việc đếm resource trong trạng thái failed có thể tùy policy: nếu vẫn còn DB/bucket thật, thường phải **chiếm usage** cho đến khi cleanup có bằng chứng.

### 8.2. Quota theo lớp resource và metric

~~~yaml
# QuotaPolicy minh họa theo các phạm vi.
quotaPolicies:
  - scope: organization
    scopeId: org-retail
    metric: preview.active_count
    hardLimit: 40
  - scope: product
    scopeId: tnt-checkout
    metric: preview.active_count
    hardLimit: 12
  - scope: team
    scopeId: team-checkout-backend
    metric: preview.active_count
    hardLimit: 4
  - scope: product
    scopeId: tnt-checkout
    metric: managed_postgres.storage_gib
    hardLimit: 700
  - scope: team
    scopeId: team-checkout-backend
    metric: provision.concurrent
    hardLimit: 3
~~~

Policy có thể có **effectiveFrom, version, owner và exception**. Khi hạ giới hạn xuống thấp hơn usage hiện tại, cần chọn hành vi rõ (grandfathered, deny new creates, kế hoạch giảm usage) thay vì tự xóa resources.

## 9. Quota reservation nguyên tử khi có yêu cầu đồng thời

Điểm khó nhất là **kiểm tra và giữ quota đồng thời**. Hai developer hoặc CI jobs có thể đọc “còn một slot” ở gần cùng thời điểm và cùng tiến hành create.

### 9.1. Race condition kinh điển

Nếu thao tác là:

1. Query usage hiện tại.
2. Nếu nhỏ hơn limit, trả Permit.
3. Gửi create provider.
4. Sau đó tăng counter.

Thì hai request có thể cùng thấy usage thấp hơn limit và cả hai tạo thành công. Kết quả là quota bị vượt, dù mọi request riêng lẻ “đã kiểm tra”.

### 9.2. Reserve-if-capacity

Một **quota ledger** có thể cung cấp thao tác nguyên tử:

**Reserve(scope set, demand vector, request key) → reservation ID hoặc QUOTA_EXCEEDED**

Yêu cầu:

- Đảm bảo uniqueness theo semantic request/operation.
- Tính usage và reservations chưa được release.
- So sánh limits ở mọi scope bị tác động.
- Ghi đồng thời reservation và tăng các counters trong một transaction hoặc cơ chế tương đương.
- Không giữ một nửa reservation khi thiếu capacity ở cấp khác.
- Lưu TTL, trạng thái, resource logical ID và version để reconcile.
- Hoàn trả cùng reservation ID khi request bị gửi lại, không trừ quota lần nữa.

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP API
    participant Policy as AuthZ + catalog entitlement
    participant Ledger as Quota ledger
    participant DB as Operation store
    participant WF as Workflow
    participant Cloud as Resource provider

    Dev->>API: POST create preview with idempotency key
    API->>Policy: Verify actor, tenant, target, profile
    Policy-->>API: Permit + effective quota scopes
    API->>Ledger: Reserve atomically at org/product/team
    alt Quota available
        Ledger-->>API: reservationId
        API->>DB: Persist operation + outbox
        DB-->>API: operationId
        API-->>Dev: 202 Accepted + operationId
        DB-->>WF: Durable workflow event
        WF->>Cloud: Ensure preview by stable logical ID
        Cloud-->>WF: provider reference + status
        WF->>Ledger: Convert reservation to active usage
        WF->>DB: Save verified outputs and status
    else Quota exceeded
        Ledger-->>API: QUOTA_EXCEEDED
        API-->>Dev: Structured denial + next action
    end
~~~

**Điểm cần thiết kế riêng:** nếu ledger và operation store là hai database khác nhau, bước reserve rồi persist **không nguyên tử xuyên hai hệ**. Có thể dùng một transaction trong cùng storage, hoặc dùng **reservation có TTL + saga/compensation + reconciliation**, đảm bảo không để slot bị giữ vĩnh viễn nếu API crash giữa hai bước. Không nên tự nhận hệ có exactly-once effect.

### 9.3. SQL mô phỏng một quota counter

~~~sql
-- DDL minh họa; production cần transaction isolation, locks,
-- tenant scoping, audit và unique request table phù hợp.
CREATE TABLE quota_counters (
    scope_type TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    metric TEXT NOT NULL,
    hard_limit BIGINT NOT NULL,
    used_units BIGINT NOT NULL DEFAULT 0,
    reserved_units BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (scope_type, scope_id, metric),
    CHECK (used_units >= 0),
    CHECK (reserved_units >= 0),
    CHECK (hard_limit >= 0)
);

CREATE TABLE quota_reservations (
    reservation_id TEXT PRIMARY KEY,
    semantic_request_key TEXT NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    logical_resource_id TEXT NOT NULL,
    metric TEXT NOT NULL,
    units BIGINT NOT NULL,
    state TEXT NOT NULL,
    expires_at TIMESTAMPTZ,
    operation_id TEXT,
    CHECK (units > 0)
);
~~~

Ví dụ thao tác giữ **một scope**:

~~~sql
-- Chạy trong transaction, với unique semantic request key
-- và quy trình tạo quota_reservations theo cùng transaction.
UPDATE quota_counters
SET reserved_units = reserved_units + 1
WHERE scope_type = 'team'
  AND scope_id = 'team-checkout-backend'
  AND metric = 'preview.active_count'
  AND used_units + reserved_units + 1 <= hard_limit
RETURNING scope_type, scope_id, reserved_units;
~~~

Nếu không trả row, request không được reserve ở scope này. **Với nhiều scope**, cần khóa/cập nhật các row liên quan theo thứ tự ổn định trong **một transaction**, kiểm tra đầy đủ trước commit và ghi reservation. Ví dụ SQL trên **không tự giải quyết atomic multi-scope reservations**, idempotency replay, stale usage hoặc việc chuyển RESERVED sang ACTIVE; chúng phải có thiết kế bổ sung.

### 9.4. Đừng dùng dashboard làm quota ledger

Một dashboard cập nhật mỗi năm phút có thể hiển thị “còn 1”, nhưng ba operation đang PENDING đã giữ chỗ. Backend phải trả số liệu có **reservation awareness**, và khi người dùng bấm Create phải reserve tại nguồn authoritative.

## 10. Từ reservation đến usage: một state machine nhất quán

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> RESERVED: Policy and capacity pass
    REQUESTED --> DENIED: Policy/quota denial
    RESERVED --> PROVISIONING: Operation persisted / worker claims
    RESERVED --> EXPIRED: Request abandoned / safe expiry
    PROVISIONING --> ACTIVE: Provider resource verified
    PROVISIONING --> UNKNOWN: Provider timeout after possible side effect
    PROVISIONING --> FAILED_CLEANUP: Provision failed / cleanup needed
    UNKNOWN --> PROVISIONING: Provider state verified pending
    UNKNOWN --> ACTIVE: Provider resource exists and passes checks
    UNKNOWN --> FAILED_CLEANUP: Resource exists but cannot be used
    ACTIVE --> RELEASING: Delete or TTL authorized
    RELEASING --> RELEASED: Absence verified
    FAILED_CLEANUP --> RELEASING: Cleanup approved
    EXPIRED --> [*]
    DENIED --> [*]
    RELEASED --> [*]
~~~

Đây là **một mô hình tham khảo**, không phải state machine của công cụ có sẵn. Trong thiết kế thực, expiry chỉ được release an toàn nếu chưa có side effect hoặc đã kiểm tra provider. Nếu operation đang UNKNOWN sau timeout, không tự đánh dấu EXPIRED rồi giải phóng quota để create lại resource mới.

### 10.1. Vòng đời reservation

- **Create:** giữ capacity sau khi policy hợp lệ và trước provider side effect.
- **Renew/heartbeat:** nếu workflow hợp lệ cần nhiều thời gian, làm mới reservation theo giới hạn.
- **Commit to active:** provider resource đã tồn tại/đủ điều kiện tính usage.
- **Release:** khi create bị từ chối trước side effect hoặc delete đã xác minh.
- **Reconcile:** so sánh quota ledger với operation/resource inventory.
- **Manual intervention:** khi provider unknown hoặc dữ liệu không khớp, giữ record có owner và lý do.

### 10.2. Điều gì xảy ra khi operation thất bại?

| Kết quả | Xử lý quota an toàn |
| --- | --- |
| Validation/policy reject trước side effect | Không reserve hoặc release reservation hợp lệ |
| API crash sau reserve nhưng trước operation commit | Compensation/TTL sau đối soát |
| CI test fail trước tạo resource | Release nếu không có tài nguyên thực |
| Cloud create timeout, chưa biết có tạo DB không | Giữ UNKNOWN và tra provider trước |
| DB đã tạo nhưng Deployment fail | DB vẫn chiếm usage đến khi cleanup được xác nhận |
| Xóa preview đã yêu cầu nhưng provider còn resource | Để RELEASING/active usage theo policy |
| Resource bị xóa ngoài IDP | Reconcile inventory, xác minh rồi điều chỉnh ledger |
| Tenant transfer | Chuyển usage/reservation có kiểm soát giữa scopes |

Không có cách đếm nào đúng nếu bỏ qua **side effects ngoài hệ thống IDP**. Đó là lý do quota policy phải đi cùng resource inventory và lifecycle management.

## 11. Budget policy: chi phí là đại lượng có độ trễ và sai số

Quota đếm resource có thể thực thi gần thời điểm create; **cost accounting** thường phức tạp hơn:

- Dữ liệu billing có thể đến trễ nhiều giờ hoặc nhiều ngày tùy provider.
- Chi phí tính theo region, storage, request, network egress, backup, data transfer, redundancy và duration.
- Discount, commitment, credits, support fees hoặc taxes có thể được ghi nhận theo quy tắc khác nhau.
- Preview tồn tại lâu hơn TTL vì cleanup lỗi có thể phát sinh chi phí ngoài dự kiến.
- Giá của managed services và mức sử dụng thay đổi theo thời gian.
- Shared resource có thể được phân bổ chi phí sau khi tiêu thụ.

Vì vậy, một **hard cost limit** tại thời điểm admission nên được hiểu là **“chặn hoặc yêu cầu phê duyệt các hành động mới dựa trên mô hình chi phí được công bố”**, không phải hứa sẽ không bao giờ vượt hóa đơn.

### 11.1. Những đại lượng nên tách

| Đại lượng | Ý nghĩa | Nguồn |
| --- | --- | --- |
| Actual billed cost | Chi phí ghi nhận trong billing dataset | Provider billing/cost system |
| Accrued estimated cost | Ước tính đã phát sinh tới hiện tại | Usage telemetry + price model |
| Committed cost | Ước tính nghĩa vụ/tài nguyên đang hoạt động | Resource inventory + pricing |
| New action projected cost | Phần chi phí tăng do request mới | Template/profile/pricing |
| Month-end forecast | Dự kiến chi phí hết kỳ | Actual + usage trend + commitments |
| Allocated/shared cost | Phần được phân bổ cho tenant | Cost allocation policy |
| Budget remaining | Khoảng trống theo policy đo được | Budget source + forecast/commitments |

Không nên đặt tên UI “chi phí hiện tại” nếu chỉ có dữ liệu billing đến hôm trước. Hãy ghi rõ **as-of timestamp**, currency, accounting period và loại ước tính.

### 11.2. Một công thức admission minh họa

Với một kỳ ngân sách, có thể xét:

**Projected period exposure = billed-to-date + unbilled estimate + remaining commitments + incremental request estimate + safety margin**

Nếu projected exposure vượt ngưỡng, policy có thể chặn, yêu cầu approval hoặc cho phép theo exception.

**Cẩn trọng tránh double count:** billed-to-date và unbilled/remaining commitments phải được định nghĩa trên các khoảng thời gian hoặc resource charges **không chồng lặp**. Công thức là **mô hình tư duy**, không phải phép tính kế toán có thể áp dụng nguyên xi nếu nguồn dữ liệu chưa chuẩn hóa.

### 11.3. Cost estimation theo resource profile

Một ước tính create DB nên xét:

- Compute class và thời lượng dự kiến.
- Storage provisioned/actual và tăng trưởng.
- Backup/snapshot/retention.
- High availability, read replicas.
- Network/data egress.
- Region, provider account và price plan.
- TTL, environment và cleanup policy.
- Chi phí phụ trợ: DNS, logging, metrics, secret management nếu đáng kể.

Ước tính nên lưu **price-model version và assumption**, không chỉ trả một số tiền mà không giải thích. Khi cloud provider giá thay đổi, operation cũ vẫn cần audit được dựa trên điều kiện nào.

## 12. Quyết định soft budget, hard admission và approval

Giả sử product checkout có ngân sách staging **5.000 đơn vị tiền tệ/kỳ**, số liệu thực tế và forecast đã được chuẩn hóa theo cùng currency và accounting period.

Một policy minh họa:

| Điều kiện | Hành vi |
| --- | --- |
| Dưới 70% budget | Permit theo quota/entitlement thông thường |
| 70–85% | Permit + hiển thị cảnh báo/suggestion |
| 85–100% projected exposure | Yêu cầu xác nhận cost estimate hoặc review tùy profile |
| Vượt 100% với resource mới | Deny hoặc approval theo exception policy |
| Production incident/critical mitigation | Tuyến phê duyệt khẩn cấp được audit, không bypass ẩn |
| Billing source stale hoặc pricing thiếu | Không tự cho phép resource nhạy cảm; áp policy đối với unknown cost |

Các ngưỡng chỉ để minh họa thiết kế. Tổ chức phải chọn theo dữ liệu vận hành và kỳ vọng. “Hard budget” có thể làm ngừng các action có ích và làm tăng support tickets; cần xác định **thao tác nào bị chặn** (create/resize) và thao tác nào **vẫn được phép** (read, cleanup, giảm capacity).

### 12.1. Cho phép giảm chi phí ngay cả khi vượt ngân sách

Nếu tenant vượt budget, thường nên **cho phép hoặc hỗ trợ** những hành động:

- Xóa resource hết hạn sau khi kiểm tra retention/ownership.
- Giảm profile/scale down trong phạm vi an toàn.
- Tạm dừng resource không cần thiết theo policy.
- Xem usage và xuất báo cáo.

Một thiết kế “hết budget → chặn mọi API” có thể khiến developer **không thể cleanup** những resource đang tiếp tục tăng chi phí.

### 12.2. Hành động cần phê duyệt

Approval cần có:

- Actor, tenant, service, environment và target logical ID.
- Requested capability/profile và lý do.
- Cost estimate và assumption/version.
- Scope giá trị hoặc thời hạn được ngoại lệ.
- Người duyệt có thẩm quyền, tách vai trò khi cần.
- Expiry, một lần hay nhiều lần sử dụng, audit.
- Điều kiện **re-evaluate** khi request được thực thi sau thời gian chờ.

Một approval không phải “vé miễn phí vô thời hạn”; nếu đã hết quota/provider capacity hoặc profile không còn được phép vì security rule mới, worker vẫn phải xử lý theo effective policy.

## 13. Định nghĩa một service catalog có thông tin chi phí hữu ích

Catalog mô tả capability và cho phép developer chọn lộ trình phù hợp. **Những gì portal hiển thị phải giúp người dùng đưa ra quyết định có trách nhiệm**, không chỉ giấu profile đắt tiền.

### 13.1. Metadata cho từng capability

~~~yaml
# Capability metadata minh họa cho golden path.
capability:
  id: managed-postgres
  lifecycle: supported
  version: 4.1.0
  ownerTeam: platform-data
  serviceClass: stateful
  providerAdapter: cloud-postgres-adapter-v2
  profiles:
    - id: postgres-small
      environments: [development, staging]
      defaultTtlHours: 168
      quotaUnits:
        managed_postgres.active_count: 1
        managed_postgres.storage_gib: 50
      costEstimate:
        priceModel: postgres-cost-v5
        basis: 7-days-standard-usage
        requiresLivePricingCheck: true
    - id: postgres-ha
      environments: [production]
      approvalPolicy: prod-database-change
      quotaUnits:
        managed_postgres.active_count: 1
        managed_postgres.storage_gib: 200
      costEstimate:
        priceModel: postgres-cost-v5
        requiresLivePricingCheck: true
  security:
    encryptionRequired: true
    publicNetworkDisabledByDefault: true
~~~

Không cố đưa một giá cố định phổ quát vào file nếu giá phụ thuộc account/region/discount. Profile có thể chỉ cung cấp **chi phí tham khảo và cách lấy estimate**.

### 13.2. UX đề xuất cho form tạo tài nguyên

Form nên cho thấy:

- Capability được phép/không được phép theo tenant/environment.
- Profile, tính năng, giới hạn và lý do profile không hợp lệ.
- Estimated cost theo kỳ và các assumption quan trọng.
- Active/reserved usage, remaining quota (có freshness).
- Budget exposure và thời điểm dữ liệu cuối được cập nhật.
- TTL/default cleanup và trách nhiệm owner.
- Approval cần thiết và đường xin tăng quota hoặc exception.
- Status/operation ID khi create đang chạy.

**Nhưng các con số hiển thị không phải quyền cấp phát.** Khi người dùng submit, API phải đánh giá lại và reserve tại nguồn thực thi; có thể có race từ lúc mở form đến lúc gửi.

### 13.3. Thông điệp từ chối có khả năng hành động

Thay vì trả “Forbidden”, có thể trả:

~~~json
{
  "error": {
    "code": "TENANT_QUOTA_EXCEEDED",
    "reason": "PREVIEW_ACTIVE_LIMIT",
    "scope": {
      "type": "team",
      "id": "team-checkout-backend"
    },
    "metric": "preview.active_count",
    "limit": 4,
    "used": 4,
    "reserved": 0,
    "retryable": false,
    "suggestedActions": [
      "delete-expired-preview",
      "request-quota-increase"
    ]
  },
  "correlationId": "corr-718"
}
~~~

Ví dụ là API response học thuật. Đảm bảo **không lộ quota/budget nhạy cảm của tenant khác** qua error response. Error codes nên phân biệt QUOTA_EXCEEDED, BUDGET_APPROVAL_REQUIRED, SERVICE_NOT_ENTITLED, PROVIDER_CAPACITY_UNAVAILABLE, POLICY_DENIED và TEMPORARY_POLICY_FAILURE.

## 14. API contract: kết hợp entitlement, quota và cost policy

Một action tự phục vụ có thể dùng contract như sau:

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-access-token>
Idempotency-Key: checkout-staging-postgres-rev3
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-small",
  "environment": "staging",
  "region": "approved-region-1",
  "desiredRevision": "resource-spec-v3"
}
~~~

Backend không coi tenantId trong URL là bằng chứng quyền. Nó xác minh principal, membership, tenant grant, service ownership, entitlement, provider/region policy, quota và cost.

**Phản hồi async**:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-718
Content-Type: application/json

{
  "operationId": "op-718",
  "status": "PENDING",
  "tenantId": "tnt-checkout",
  "targetLogicalResourceId": "tnt-checkout/checkout-api/staging/postgres",
  "quotaReservationId": "qr-203"
}
~~~

**202 chỉ nên trả khi operation đã được lưu bền vững theo contract**. Reservation và operation phải có quy tắc phối hợp để không mất intent hoặc giữ slot mãi. Worker thực thi với profile/region đã pin, không nhận một profile mới tự gửi từ bước kế tiếp thiếu kiểm tra.

### 14.1. Trạng thái operation và quota không đồng nhất

Operation có thể ở WAITING_EXTERNAL, trong khi quota reservation đang RESERVED. Khi cloud resource đã tạo nhưng chờ Ready, có thể chuyển usage sang ACTIVE theo policy resource existence, dù operation vẫn chưa SUCCEEDED do smoke test lỗi. Không nên giả định **operation FAILED nghĩa là quota đã tự giải phóng**.

### 14.2. Idempotency của request

- Cùng key + cùng payload trong scope → cùng logical operation hoặc kết quả.
- Cùng key + khác payload → conflict.
- Hai client dùng keys khác nhau nhưng cùng target → uniqueness/claim ở logical resource ID.
- Provider timeout sau side effect → observe-before-create, giữ external reference.
- Retry webhook/event → dedup theo event/operation/version.

Quy tắc idempotency giúp cả quota và chi phí không tăng kép do click lại hoặc pipeline retry.

## 15. Policy engine: ngữ nghĩa quyết định và nghĩa vụ

Một policy engine nên trả về **kết quả có cấu trúc**, không chỉ boolean.

### 15.1. Ví dụ input

~~~json
{
  "subject": {
    "principalId": "user-741",
    "type": "human",
    "verifiedTeamIds": ["team-checkout-backend"]
  },
  "action": "managed_postgres.create",
  "resource": {
    "tenantId": "tnt-checkout",
    "serviceId": "checkout/checkout-api",
    "environment": "staging",
    "profile": "postgres-small",
    "region": "approved-region-1"
  },
  "requestContext": {
    "templateVersion": "managed-postgres@4.1.0",
    "costEstimateRef": "estimate-159",
    "requestedTtlHours": 168
  }
}
~~~

### 15.2. Ví dụ output

~~~json
{
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "policyVersion": "tenant-resource-policy-v9",
  "reason": "PROFILE_ENTITLED_WITH_CAPACITY",
  "obligations": [
    {"type": "RESERVE_QUOTA", "metrics": ["managed_postgres.active_count", "managed_postgres.storage_gib"]},
    {"type": "APPLY_ENCRYPTION", "value": true},
    {"type": "LIMIT_TTL", "maxHours": 168},
    {"type": "TAG_RESOURCE", "fields": ["tenantId", "serviceId", "environment"]},
    {"type": "AUDIT_ESTIMATE", "estimateRef": "estimate-159"}
  ],
  "effectivePolicyExpiresAt": "2026-12-01T11:00:00Z"
}
~~~

Hợp đồng trên chỉ minh họa; không phải API của một engine cụ thể. Các nghĩa vụ như RESERVE_QUOTA phải được **thực thi thật**, không chỉ ghi trong log. Nếu step bắt buộc thất bại, workflow phải dừng/giữ trạng thái phù hợp.

### 15.3. Thứ tự và cách ghép policy

Có thể đặt pipeline:

1. Identity and tenant authorization.
2. Resource ownership.
3. Security/data residency guardrails.
4. Capability entitlement/profile/version.
5. Technical quota admission.
6. Cost/budget policy and approval.
7. Durable operation and provider execution.

Một deny ở parent hoặc rule an toàn ưu tiên cao không được bị một permit ở child đảo ngược. Với policy engine hỗ trợ nhiều rule, cần đặc tả rõ **deny precedence, exception semantics và testing**.

### 15.4. Unknown không đồng nghĩa Permit

Nếu budget API outage hoặc price estimator không có giá cho region, IDP không nên âm thầm biến “không biết” thành “rẻ” hoặc “được phép”. Tùy mức độ rủi ro:

- Action nhỏ trong môi trường giới hạn có thể dùng **conservative fallback cap** đã phê duyệt.
- Production/high-cost action có thể dừng an toàn hoặc cần approval.
- Read-only catalog vẫn có thể phục vụ với dữ liệu cũ kèm nhãn.
- Cleanup/scale-down có thể tiếp tục theo policy giảm rủi ro.

Sự lựa chọn phải được **tài liệu hóa theo action và environment**, không do caller tự quyết.

## 16. Cost policy và nguồn dữ liệu có thẩm quyền

Không nên để “ngân sách của product” xuất hiện trong ba spreadsheets hoặc ba service mà không rõ nơi nào có hiệu lực.

| Dữ liệu | Nguồn có thẩm quyền phù hợp | Projection trong IDP |
| --- | --- | --- |
| Budget đã được duyệt | Finance/budget service hoặc registry có governance | Budget policy card |
| Cost actuals | Cloud billing exports/cost source | Billed spend theo kỳ |
| Price estimates | Pricing model/service có version | Estimated action cost |
| Resource footprint | Cloud inventory/IaC/Kubernetes | Active resources và capacity |
| Quota policy | Quota policy registry | Remaining limits/labels |
| Quota reservation | Transactional quota ledger | Active/reserved usage summary |
| Tenant/cost allocation | Resource ownership registry + finance rules | Showback/chargeback dashboard |
| Operation history | IDP operation store | Timeline, approvals, outcomes |
| Entitlement | Service policy registry | Capability choices và disabled reasons |

### 16.1. Freshness/provenance

Một payload cost summary nên chứa:

~~~json
{
  "tenantId": "tnt-checkout",
  "currency": "USD",
  "period": "2026-12",
  "budgetAmount": 5000,
  "actualBilledAmount": 0,
  "actualsThrough": "2026-12-01T08:00:00Z",
  "forecastEndOfPeriod": 4450,
  "forecastModelVersion": "forecast-v4",
  "pricingReference": "provider-price-snapshot-2026-11",
  "generatedAt": "2026-12-01T10:00:00Z",
  "quality": "ESTIMATED"
}
~~~

**Đây là các số minh họa độc lập**, không dùng để tính budget thực tế; hơn nữa, nguồn actuals phải xác định rõ số liệu được phân bổ cho **kỳ nào**. Nếu period là 2026-12 nhưng actualsThrough chỉ đến ngày cuối tháng 11, đó là **dữ liệu kỳ trước**, không được hiển thị như actuals của tháng 12. Khi thiết kế production, các trường cần đảm bảo cùng kỳ hoặc tách rõ opening balance, period-to-date và prior-period reference.

### 16.2. Không trộn tiền tệ hoặc kỳ hóa đơn

Nếu nhiều provider báo chi phí theo currencies khác nhau, phải có **FX rate source, effective date và quy tắc quy đổi**. Tương tự, cost của tháng calendar và kỳ billing riêng cần được normalized trước khi so với budget. Đừng cộng các giá trị khác đơn vị chỉ vì cùng tên field “cost”.

### 16.3. Usage estimation và billing lag

Có thể dự báo cost bằng resource duration/usage metrics khi invoice đến trễ, nhưng phải giữ **confidence/assumption**. Với cost sensitive action, chính sách có thể yêu cầu estimate fresh trong một khoảng thời gian, hoặc chọn phương án conservative để hạn chế nợ chi phí.

## 17. Provider quotas, shared capacity và vòng lặp đối soát

Quota ở IDP không thay **quota vật lý** của Kubernetes/cloud/SaaS. Ví dụ provider có 50 database instances cho account staging, trong khi IDP cho product A 20 và product B 20. Những resource legacy hoặc tạo ngoài IDP có thể chiếm phần capacity còn lại.

### 17.1. Ba nguồn số liệu

1. **Declared allowance:** quota policy đã duyệt.
2. **Ledger usage/reservations:** những resource IDP biết và các job đang giữ chỗ.
3. **Provider observed inventory/capacity:** tài nguyên thật và provider limits.

Ba giá trị có thể lệch do:

- Provider create timeout sau khi đã tạo.
- User sửa/xóa resource trực tiếp trong cloud console.
- Resource bị tạo bằng Terraform pipeline khác.
- Event mất hoặc đến trễ.
- Catalog/index chưa đồng bộ.
- Policy/limits thay đổi.
- Resource shared được phân bổ chi phí hoặc quota không đúng.

### 17.2. Reconciliation định kỳ

~~~mermaid
flowchart LR
    Policy["Quota policies / entitlement registry"] --> Reconcile["Periodic reconciler"]
    Ledger["Reservations + active usage ledger"] --> Reconcile
    Inventory["Cloud/Kubernetes actual inventory"] --> Reconcile
    Ops["IDP operations / resource bindings"] --> Reconcile
    Reconcile --> Issues{"Mismatch?"}
    Issues -->|"No"| Metrics["Health + capacity metrics"]
    Issues -->|"Yes"| Classify["Classify missing / orphan / duplicate / unknown"]
    Classify --> Safe["Safe state correction or NEEDS_ATTENTION"]
    Safe --> Audit["Audit + owner / cleanup workflow"]
~~~

**Không tự kết luận resource đã bị xóa khi provider trả 503 hoặc timeout**. Cần phân biệt *not found có thẩm quyền* với *unknown do kết nối lỗi*.

### 17.3. Nếu provider quota thấp hơn tổng quotas IDP

IDP nên quản lý **effective capacity**. Có thể phân bổ trước hạn mức provider cho tenants, hoặc dùng một global/provider-account pool để reserve đồng thời. Nếu không, product quotas cộng lại có thể vượt khả năng account khi nhiều team tạo tài nguyên cùng lúc.

### 17.4. Resource ngoài IDP

Tổ chức cần policy cho tài nguyên tạo ngoài IDP:

- Cấm/giới hạn đường tạo ngoài bằng IAM nếu có thể.
- Import inventory và gán owner/cost center.
- Báo cáo unmanaged/unattributed resources.
- Không tự động xóa nếu chưa xác minh retention và người chịu trách nhiệm.
- Điều chỉnh quota/provider capacity theo usage thực.
- Đưa resource quan trọng vào IaC/GitOps ownership khi phù hợp.

## 18. Tách cấp quota kỹ thuật và cấp ngân sách theo loại workload

Các loại resource có hình thái chi phí và vận hành khác nhau. Có thể chọn mô hình quản trị theo **resource class**:

| Resource class | Quota nên có | Cost control | Điểm cần xác minh |
| --- | --- | --- | --- |
| Preview environment | Count, TTL, concurrent active | Cost/day estimate, auto-cleanup | URL, health, cleanup age |
| Managed PostgreSQL | Instance count, size, storage GiB | Instance-hours, storage, backup | Provider available, connectivity |
| Object storage | Bucket count, storage/requests theo scope | Storage class, egress, lifecycle | Policy/encryption/access |
| Kubernetes workload | CPU/memory, pods, namespaces | Node pool allocation, utilization | Scheduling/Ready |
| CI/CD pipelines | Runner minutes, concurrency | Runner cost, artifact storage | Build/test result |
| API gateway / DNS | Routes/records, rate limit | Request/traffic fees | Resolution/route reachability |
| Messaging service | Topics, partitions, throughput | Capacity and request charges | ACL, broker/quota conditions |
| SaaS seats | Seat count, enabled features | Subscription/license | Approved users/seat allocation |
| External ML/AI API | Requests/tokens/cost estimate | Budget, rate limit, data-classification | Provider access and data policy |

Nếu mỗi service có đơn vị quota riêng, **unit** phải được định nghĩa rõ: GiB vs GB, vCPU request vs limit, active vs allocated seats, API calls vs successful calls. Không so sánh hai số khác semantics như thể cùng metric.

### 18.1. Profile thay vì cho nhập mọi tham số

Golden path thường tốt hơn khi cung cấp **vài profile chuẩn đã đo cost/security**. Ví dụ postgres-small và postgres-medium có module versions, backup/network defaults, quota units và cost model.

Nếu cho phép “custom size”, cần thêm policy giải thích giới hạn vCPU/storage/HA/region, plan approval và cost estimates. Profile không được chỉ là nhãn; adapter phải áp thật vào provider configuration.

## 19. Hành vi khi vượt ngưỡng: thông báo, chặn và đường khắc phục

Một IDP tốt không chỉ nói “không”.

### 19.1. Đường xử lý theo reason

| Reason | Phản hồi phù hợp | Hướng cho developer |
| --- | --- | --- |
| SERVICE_NOT_ENTITLED | Deny hoặc request access | Chọn capability được phép hoặc xin entitlement |
| PROFILE_NOT_ALLOWED | Deny | Dùng profile nằm trong allowlist |
| TENANT_QUOTA_EXCEEDED | Deny create mới | Cleanup resource cũ hoặc xin tăng quota |
| PROVIDER_CAPACITY_UNAVAILABLE | Queue/chờ hoặc deny có retry guidance | Chờ capacity, chọn scope được duyệt |
| BUDGET_SOFT_THRESHOLD | Permit kèm cảnh báo nếu policy cho | Xem usage và tối ưu resource |
| BUDGET_APPROVAL_REQUIRED | Tạo approval request, chưa provision | Nêu justification và owner/budget code |
| BUDGET_HARD_DENIED | Chặn tăng spend, hỗ trợ giảm chi phí | Scale-down/cleanup hoặc exception |
| POLICY_SERVICE_UNAVAILABLE | Chặn action nhạy cảm theo fail-safe | Theo status/runbook, không retry vô hạn |
| COST_ESTIMATE_UNAVAILABLE | Phân loại unknown theo risk tier | Chọn profile nhỏ đã duyệt hoặc chờ review |
| RESOURCE_OWNERSHIP_CONFLICT | Không overwrite target khác | Điều tra owner/resource binding |

Mã và hành vi cần thống nhất giữa **portal, CLI, CI/CD và self-service API**. Một bot không có UI nên dùng machine-readable error code và link runbook/approval API.

### 19.2. Khi nào cần exception?

Một project cần database lớn tạm cho migration có thể có ngoại lệ với:

- Tenant/product/environment cụ thể.
- Profile và max capacity.
- Thời hạn và budget cap.
- Người phê duyệt có thẩm quyền.
- Security/data protection obligations không được miễn.
- Auto-expiry và review.
- Audit và cơ chế khôi phục default policy sau khi kết thúc.

Ngoại lệ không nên biểu diễn bằng việc cấp global admin role không thời hạn cho developer.

### 19.3. Tránh escalation quá tốn công

Nếu cứ vượt 50% quota là cần ticket, developer sẽ mất khả năng tự phục vụ. Nên thiết kế **tầng tự phục vụ**:

- Profiling rõ trước khi tạo.
- Soft-limit notification.
- Self-service cleanup và scale-down.
- Approval tự động cho những exception ít rủi ro có guardrails.
- Review của owner khi vượt hard limits hoặc tác động production.
- Audit và policy owner chịu trách nhiệm.

## 20. Multi-team fairness và chống noisy neighbor

Quota không chỉ để tiết kiệm tiền; nó còn bảo vệ **năng lực dùng chung của platform**.

### 20.1. Một tenant có thể ảnh hưởng nhóm khác như thế nào?

- Tạo nhiều preview dẫn tới hết Kubernetes namespace/node capacity.
- Gửi hàng trăm provisioning jobs chiếm toàn bộ worker pool.
- Chạy CI pipeline quá nhiều làm queue release production chậm.
- Gây provider 429 khiến mọi tenant dùng chung account bị throttled.
- Tạo nhiều query nặng tới catalog/search hoặc metrics backend.
- Giữ state lock IaC quá lâu, làm các job cùng workspace chờ.

### 20.2. Cơ chế kỹ thuật bổ sung quota

- Rate limit theo tenant/principal/action.
- Per-tenant active jobs cap.
- Weighted-fair queue hoặc partition theo environment/tier.
- Per-provider/account concurrency limiter.
- Bulkheads cho staging vs production nếu cần.
- Admission control/backpressure khi capacity thiếu.
- TTL auto-cleanup với owner và retention.
- Query cost limits, pagination và cache cho read APIs.
- Capacity forecasting và alert trước khi provider quota cạn.

Một **quota count** 3 preview/team không ngăn bot gửi 10.000 request create bị từ chối mỗi phút. Rate limit và abuse protection vẫn cần thiết.

### 20.3. Phân biệt fairness và ưu tiên

Production incident recovery có thể được ưu tiên hơn preview sandbox trong một số tình huống. Nhưng không nên lấy đó làm lý do để một team có đặc quyền vô hạn. Cần mô hình priority có owner, guardrails và quan sát công bằng theo tenant.

## 21. Quản lý chi phí tài nguyên shared và showback/chargeback

Nhiều resource IDP thuộc team platform nhưng phục vụ nhiều products: Kubernetes control plane, CI runners, artifact registry, Kafka cluster, monitoring, NAT gateway hoặc DNS. Nếu chỉ gán toàn bộ chi phí cho owning team, sản phẩm tiêu thụ không thấy tác động; nếu phân bổ tùy ý, chargeback mất tin cậy.

### 21.1. Ba vai trò khác nhau

- **Resource owner:** nhóm có quyền thay đổi lifecycle và cấu hình.
- **Cost sponsor/allocator:** đơn vị chịu toàn bộ hoặc một phần chi phí.
- **Consumer:** tenant được quyền dùng resource theo contract.

Các quan hệ này cần tách trong catalog/resource registry. Một consumer có thể trả tiền sử dụng Kafka nhưng không có quyền xóa cluster.

### 21.2. Các cách phân bổ

| Phương pháp | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Gán 100% cho owner | Hạ tầng nền chung, chi phí nhỏ | Consumer không thấy mức tiêu thụ |
| Phân bổ theo usage | Có metric bytes/requests/minutes | Cần instrumentation và độ tin cậy usage |
| Phân bổ theo tỷ lệ cố định | Dùng chung ổn định, ít metric | Có thể không công bằng khi tải thay đổi |
| Base cost + variable usage | Có chi phí cố định và biến đổi | Mô hình tính phức tạp hơn |
| Showback không thu tiền nội bộ | Mục tiêu minh bạch và tối ưu | Không tạo incentive tài chính trực tiếp |

### 21.3. Không suy quyền từ chi phí

Cost center checkout chi trả một phần cluster có thể được xem báo cáo cost theo quyền, nhưng **không được auto-grant cluster-admin**. Nếu product muốn thay đổi cấu hình shared service, phải sử dụng capability API và approval của owning team.

### 21.4. Chống double billing nội bộ

Một resource shared không nên đồng thời tính 100% vào product A và 100% vào product B rồi báo tổng bằng 200% chi phí thực. Nếu phân bổ, tổng weights theo quy tắc phải khớp tổng chi phí cần chia (sau khi xử lý phần unallocated/overhead). Ledger usage và cost allocation có thể tách vì **quota và chargeback dùng mục đích khác nhau**.

## 22. Security và audit ở mọi đường thực thi

Quota và allowlist không có giá trị nếu có đường bypass dùng credential mạnh.

### 22.1. Các principal và quyền kỹ thuật

| Principal | Có thể làm | Không nên được mặc định |
| --- | --- | --- |
| Developer | Request resource trong tenant được grant | Cloud admin hoặc permission sửa tenant khác |
| Portal/CLI | Thu thập intent, gọi IDP API | Tự thực thi IaC/DB create bằng secret admin |
| CI bot | Tạo preview/staging theo repo/job scope | Production deploy hoặc tạo DB ngoài tenant |
| IDP API | AuthN/AuthZ, policy, operation persistence | Admin mọi cloud accounts |
| Quota/budget service | Reserve/check capacity và policy | Trực tiếp xóa app database |
| Workflow/adapter | Side effect theo operation đã duyệt | Đổi account/region theo arbitrary payload |
| IaC runner | Plan/apply đúng workspace/account | Shared cloud root credentials toàn tổ chức |
| GitOps controller | Reconcile target namespace/cluster | Quản trị các namespace ngoài scope |
| Finance/cost viewer | Xem budget/actuals theo scope | Quyền đọc secret/resource payload |
| Platform operator | Điều tra/can thiệp có audit | Bỏ policy/retention cho routine operations |

### 22.2. Defense in depth

- **IDP API:** xác thực tenant/service/action/entitlement/quota/cost.
- **Policy registry:** versioned guardrails, parent-child inheritance và audit.
- **Quota ledger:** atomic reservations/unique semantic request ID.
- **Provider adapter:** xác minh resource bindings, account/region và template/module version.
- **Cloud IAM/Kubernetes admission:** quyền nhỏ và enforce kỹ thuật tại điểm ghi.
- **CI/CD:** artifact trust, release approvals, workload identity.
- **Read APIs:** data classification, row/field permissions và không lộ cost của tenant khác.
- **Operations:** audit, trace, secret redaction và eventual reconciliation.

Một quyết định policy ở portal không thể bù cho IAM worker quyền quá rộng. **Cũng không được coi quota ledger là biện pháp bảo mật dữ liệu**: ngăn create quá số lượng khác với ngăn đọc secret.

### 22.3. Audit cần lưu gì?

Một operation nên có:

- Verified subject, actor type, tenant, owner team và environment.
- Action/capability/profile/template version và target logical resource ID.
- Entitlement version và policy decision/reason.
- Quota scopes, requested units, reservation ID và state transitions.
- Cost estimate reference, price model version, budget policy/approval.
- Provider account, external job/resource IDs theo quyền.
- Idempotency key scope/digest, correlation ID và timestamps.
- Completion conditions, errors, cleanup và operator intervention.

Không log token, DB password, secret contents, full Terraform state hoặc thông tin billing cá nhân không cần thiết.

## 23. Drift và thay đổi chính sách trong lúc operation chạy

Một workflow có thể chờ nhiều giờ: approval mất thời gian, cloud database provisioning chậm hoặc provider bị outage. Trong lúc chờ:

- User có thể rời team.
- Tenant bị suspend.
- Budget vượt ngưỡng mới.
- Quota policy thay đổi.
- Capability được deprecated hoặc có security advisory.
- Product chuyển organization/cost center.
- Resource bị tạo ngoài IDP hoặc profile không còn được cung cấp.

### 23.1. Pin và re-evaluate

**Pin** những thứ cần tính nhất quán của operation: template/profile/module version, desired spec, resource logical ID, request intent và approval reference.

**Re-evaluate** trước bước nhạy cảm: actor/tenant grants theo policy hiện hành, security prohibitions, quota reservation validity, approval expiry, region/provider IAM và destructive-action conditions. Quy tắc nào được giữ theo thời điểm request và quy tắc nào phải xét mới cần được **định nghĩa rõ**; không tự giữ permit vô thời hạn.

### 23.2. Tenant suspend

Khi tenant suspend vì security/budget:

- Chặn những resource creations/resizes mới theo policy.
- Có thể cho đọc catalog/operation theo quyền.
- Các workflow đang provisioning cần xét liệu có thể pause/cancel/complete safely.
- Không tự xóa database production đang phục vụ chỉ vì budget exhausted.
- Cho phép cleanup/scale-down và báo cáo chi phí theo quyền thích hợp.
- Có tuyến operator/break-glass được kiểm soát nếu incident production yêu cầu.

### 23.3. Policy rollback và canary

Một lỗi global quota policy có thể chặn mọi golden path. Nên version policy, chạy tests, rollout canary theo tenant/environment, giám sát denial spike, có rollback. Tuy nhiên rollback policy không thay các resource changes đã xảy ra; cần inventory và cleanup khi cần.

## 24. Quan sát quota, cost và service catalog như một sản phẩm

Chính sách tốt phải vừa **thực thi an toàn** vừa **dễ hiểu với developer**. Các tín hiệu cần đo:

| Chỉ số | Mục tiêu | Nguồn |
| --- | --- | --- |
| Quota reservation success/denial | Đo giới hạn thực và trải nghiệm | Quota ledger |
| Reservation leak/age | Phát hiện slot bị giữ vô hạn | Ledger + operation state |
| Overquota incidents | Kiểm tra invariant | Ledger + provider inventory |
| Budget exposure vs actual | Đánh giá forecast và financial control | Cost pipeline |
| Cost estimate error | Cải thiện model theo profile | Estimated vs observed billing |
| Unattributed spend | Tìm resource thiếu tenant/cost tags | Billing + inventory |
| Catalog entitlement denial | Xem profile nào tạo ma sát | Policy decision logs |
| Policy evaluation latency | Kiểm soát tác động API | AuthZ/policy SLI |
| Provider 429/quota exhaustion | Dự báo capacity thực | Provider telemetry |
| Cross-tenant policy failures | Bảo vệ quyền | Audit/security monitoring |
| Time-to-first-resource | Đo onboarding | Operation store |
| Submit-to-ready p95 | Đo golden path outcome | Operation + verification |
| Approval queue age | Phát hiện quy trình chờ người | Approval system |
| Cleanup/TTL lag | Giảm orphan/cost leakage | Resource reconciler |
| Noisy-neighbor queue time | Đảm bảo fairness | Worker/queue telemetry |
| Quota increase ticket rate | Xem guardrail quá khó sử dụng? | Support/helpdesk |
| Default-profile adoption | Golden path có dễ dùng? | Catalog/action telemetry |

### 24.1. SLO về policy và admission

Ví dụ mục tiêu **minh họa**:

- 99% request hợp lệ nhận kết quả policy/quota trong ngưỡng latency thỏa thuận khi dependencies khỏe.
- Không có resource create nào vượt quota hard do **race condition trong IDP ledger**.
- 95% preview có TTL được xác nhận xóa trong cửa sổ cleanup theo chính sách.
- 95% chi phí mới được gán tenant/cost center trong thời gian kế toán xác định.
- Khi provider quota còn rất ít, IDP cảnh báo trước và không tăng retry vô hạn.

Đây không phải benchmark áp cho mọi IDP. Cần chọn theo quy mô tenant, nhà cung cấp và yêu cầu sản phẩm. **Đừng tối ưu denial rate bằng cách bỏ policy**: cần phân biệt denial đúng với lỗi hệ thống hoặc catalogue confusion.

### 24.2. Dashboard cho ba đối tượng

**Developer:** quota còn, resource đang dùng, TTL, estimated cost, action bị hạn chế và đường khắc phục.

**Tenant/product owner:** budget/forecast, active resources, approval requests, growth trend, cost allocation và exceptions.

**Platform/FinOps/security operator:** provider capacity, orphan resources, overquota conditions, policy violations, leakage, high-cost anomalies và audit/reconciliation.

Mỗi dashboard phải lọc dữ liệu đúng tenant/resource scope; dữ liệu chi phí có thể nhạy cảm hơn metadata service.

## 25. Kiểm thử chính sách trước khi mở self-service

### 25.1. Bộ acceptance tests cốt lõi

1. Tenant A gửi profile không nằm trong allowlist: request bị từ chối trước provider call.
2. Profile cho phép ở staging nhưng không cho production: production bị chặn.
3. Organization cấm region X: product exception không tự override.
4. Developer team A sửa tenantId trong URL/body thành B: AuthZ từ chối.
5. CI bot staging xin tạo large DB production: bị chặn ở IDP và provider IAM.
6. Quota còn đúng một slot, hai request đồng thời: chỉ một reservation thành công.
7. Một request retry với cùng idempotency key: không tính quota hoặc tạo resource hai lần.
8. Hai keys khác nhau cho cùng logical target: conflict/ensure idempotent.
9. API crash sau reserve nhưng trước persist: reservation được rollback/expired an toàn.
10. Worker crash sau provider create nhưng trước checkpoint: reconcile external resource, không create trùng.
11. Provider trả 429 hoặc timeout: backoff có budget, không bão request.
12. Delete resource ở trạng thái pending: không release quota sớm trước bằng chứng phù hợp.
13. Resource bị xóa ngoài IDP: ledger reconcile sau khi provider xác minh.
14. Pricing service trả unknown: action rủi ro cao không mặc nhiên permit.
15. Billed actuals chậm: UI hiển thị as-of và forecast, không gọi “real-time actual”.
16. Profile cost vượt budget: approval/deny đúng rule; giảm capacity vẫn có đường xử lý.
17. Approval hết hạn trước execution: re-evaluate, không dùng permit cũ.
18. Tenant suspend lúc operation đang chạy: workflow áp freeze/cancel semantics đúng.
19. Catalog bị stale: backend dùng effective entitlement/source version, không tin UI cache.
20. Policy global mới rollout lỗi: canary/rollback, không ảnh hưởng toàn tenant fleet.
21. Shared Kafka cluster: consumer chỉ tạo topic trong prefix/quota, không xóa broker.
22. Logs/search/cost dashboards: không lộ quota/budget/operation tenant khác.
23. Multi-scope quota: resource chiếm đúng team/product/org units, không double count trong scope.
24. Cleanup preview sau TTL: xử lý resource external và release reservation/usage có audit.
25. Cost allocation: tổng phần phân bổ shared resource không nhân đôi hóa đơn gốc.
26. Quota policy giảm dưới usage hiện có: chỉ có hành vi được định nghĩa, không tự xóa DB dữ liệu.
27. Phân biệt 403 policy deny, 409 quota exhausted và 429 rate limit theo contract được chọn.
28. IaC plan chứa thao tác destroy không được approval: stop, không chạy apply.
29. Provider giới hạn account thấp hơn tổng tenant budgets: admission provider-capacity guard có hiệu lực.
30. Operator break-glass: grant có scope/expiry/reason/audit và không vượt ranh giới không thể miễn.

### 25.2. Contract và fault injection tests

- **Policy contract:** versioned request/decision schemas, stable reason codes và precedence.
- **Quota concurrency:** chạy nhiều requests song song để tìm race và deadlocks; dùng DB transaction isolation đúng.
- **Budget freshness:** mô phỏng billing 24–72 giờ trễ và forecast sai lệch; quan sát UX.
- **Provider fault:** 429, 503, timeout sau side effect, duplicate webhook, eventual-consistency 404.
- **State recovery:** restore operation DB/checkpoint và reconcile provider inventory.
- **Security:** cross-tenant scope, forged approval, CI fork/untrusted token, RLS/metadata leakage.
- **UX:** from denial to actionable resolution; CLI/automation cũng trả reason rõ.
- **Lifecycle:** TTL, decommission, tenant transfer, resource sharing và retention.

**Test policy trả DENY chưa đủ** nếu worker có thể vẫn thay đổi provider resource. Acceptance nên kiểm tra cả **absence of unauthorized side effects** ở provider/cloud inventory hoặc môi trường sandbox tương đương.

## 26. Game day: tranh quota cuối và billing chậm

### 26.1. Bối cảnh

Tenant checkout có giới hạn 4 preview/team và 12 preview/product. Có hai developer và một CI bot cùng tạo preview gần như đồng thời, trong lúc billing export chưa có chi phí của ngày hiện tại và cloud provider trả 429. Mỗi preview có TTL 72 giờ.

### 26.2. Giả thuyết

- Không vượt quota hard dù có requests song song.
- Duplicate events/retries không tạo hai resource hoặc trừ quota hai lần.
- Billing lag được thể hiện trung thực, không đưa ra claim chi phí chính xác realtime.
- Provider 429 chỉ làm chậm các action liên quan, không gây retry storm lan sang tenant khác.
- Các preview hết hạn được cleanup và quota release khi provider xác nhận.
- Developer có thể hiểu tại sao request bị từ chối/chờ duyệt và làm gì tiếp theo.

### 26.3. Các bước diễn tập

1. Dùng staging/test account với quota nhỏ và không có dữ liệu production.
2. Seed ledger có usage gần hard limit; bảo đảm resource bindings khớp inventory.
3. Gửi đồng thời hai requests tranh slot cuối, cộng một duplicate key.
4. Mô phỏng provider 429 và một create timeout sau side effect.
5. Ngắt cost source để dữ liệu actuals trở thành stale, duy trì forecast/assumptions.
6. Tạo một request profile vượt hard budget để kiểm tra approval/deny.
7. Khôi phục provider, quan sát retries có backoff và resource IDs không trùng.
8. Giả lập TTL hết hạn, chạy cleanup theo retention.
9. So sánh ledger, operations, cost commitments, catalog và provider inventory.
10. Ghi metrics, incident timeline, rule exceptions và hướng sửa.

**Điểm dừng:** bất kỳ dấu hiệu cross-tenant resource modification, duplicate destructive action, chi phí vượt ngân sách thử nghiệm, ảnh hưởng production hoặc mất audit. Không làm game day với dữ liệu production nếu chưa có kế hoạch/phê duyệt an toàn.

### 26.4. Bằng chứng đạt

| Yêu cầu | Bằng chứng |
| --- | --- |
| Quota không vượt | Ledger transaction history và inventory |
| Idempotency | Cùng target có một logical binding/operation phù hợp |
| Provider rate limit an toàn | Retry count, jitter, queue age, no storm |
| Cost UI trung thực | As-of timestamp, forecast version và warning |
| Approval đúng | Policy decision và approved scope được audit |
| Cleanup đúng | Provider absence, ledger release và TTL history |
| Không noisy neighbor | SLO tenant khác trong ngưỡng diễn tập |
| Developer nhận guidance | Error code, docs link và remediation path |

## 27. Bài tập thiết kế: golden path cho ba nhóm sản phẩm

**Bối cảnh:** công ty có organization **Northstar Retail** với ba products:

- **Checkout:** teams checkout-api và checkout-web.
- **Fulfillment:** teams fulfillment-core và logistics-data.
- **Customer Insights:** teams analytics-platform và recommendations.

IDP cung cấp HTTP API template, managed PostgreSQL, preview environments, object storage và Kafka topics. Staging dùng shared cloud account; production tách account theo security tier. Ngân sách staging được quản lý theo product, organization có giới hạn tổng. Một team **data-platform** sở hữu Kafka cluster, các products được dùng topic theo grant.

### 27.1. Yêu cầu

- Mỗi team tối đa 3 preview active; mỗi product tối đa 10; organization tối đa 25.
- PostgreSQL staging chỉ có small/medium, production chỉ profile đã duyệt có backup/encryption.
- Preview TTL 72 giờ, cleanup tự động.
- Product checkout có budget staging theo tháng; đạt 80% thì cảnh báo, dự kiến vượt trần cần phê duyệt.
- Kafka consumers chỉ tạo topic theo prefix/partition cap, không được quản lý cluster.
- CI bot chỉ được tạo preview trong repository/tenant liên quan.
- Khi provider cloud quota thấp, không để tenant A ăn hết capacity của B.
- Developer có thể xem quota/cost/entitlement trong portal/CLI nhưng không được thấy ngân sách nhạy cảm của tenant khác.
- Nếu billing export trễ hoặc cost model không có giá vùng mới, hành động nhạy cảm phải xử lý an toàn.
- Thay đổi global policy và template phải có version, test và canary.

### 27.2. Nhiệm vụ

1. Lập **ma trận entitlement** theo tenant, capability, profile, environment và region.
2. Xác định scope **quota team/product/org/provider account** và metric units cho mỗi capability.
3. Thiết kế quota ledger và reserve-if-capacity nguyên tử; nêu cách xử lý multi-scope concurrency.
4. Thiết kế IDP operation schema lưu reservation, estimate, entitlement/policy version và external binding.
5. Đề xuất ngân sách theo kỳ, nguồn actuals, forecast model và freshness markers.
6. Phân biệt soft budget warning, hard admission policy và approval exception có expiry.
7. Thiết kế service catalog UX cho **profile được phép, quota còn và cost estimate**.
8. Lập API contract tạo preview theo PR và cách chống tạo trùng giữa portal/CI.
9. Định nghĩa profile mapping cho IaC/cloud và provider IAM giới hạn quyền.
10. Thiết kế cleanup sau TTL và cách quota chuyển RESERVED → ACTIVE → RELEASING → RELEASED.
11. Nêu cách shared Kafka topic quota khác quyền admin của owning tenant.
12. Viết acceptance tests cho race cuối quota, billing lag, provider 429 và cross-tenant access.
13. Đặt SLO cho provisioning, quota correctness, approval wait và orphan cleanup.
14. Phân tích tình huống quota đã được reserve nhưng operation DB commit lỗi.
15. Đề xuất migration khi một product đổi organization/cost center giữa kỳ ngân sách.

### 27.3. Gợi ý lời giải

Một thiết kế hợp lý dùng **product tenant**, organization làm policy/budget parent và team là principal/owner có quota con:

- Capability registry có versions, profiles và mapping được xét entitlement.
- API xác minh actor→tenant→service, security guardrails và approved environments.
- Ledger giữ quota ở tất cả scopes trong transaction/coordinator; reservation có request key, TTL và audit.
- Budget source lưu định nghĩa ngân sách; pricing service trả estimate có assumptions; billing actuals có as-of timestamp.
- Request đắt/không rõ giá đi qua approval hoặc deny theo risk tier, không fail-open mặc định.
- Worker dùng provider identity theo account/environment, IaC module version pin và resource logical IDs.
- Provider resource tồn tại dù operation lỗi vẫn được ledger tính usage cho đến khi verified cleanup.
- Kafka grants theo topic prefix/quota với owner data-platform, không cấp cluster admin.
- Quota/cost dashboard là projection, không được dùng như nguồn admission.
- Observability liên kết operation ID, reservation, provider run, resource binding và forecast/actual variance.
- Migration product chuyển org cần xem lại policy, quota, ngân sách, cost allocation, resource accounts và history; không chỉ đổi tenantId.

## 28. Những sai lầm thường gặp

### 28.1. Một quota count cho mọi loại resource

Ba DB small và ba DB HA không có cùng chi phí/capacity. **Cách sửa:** quota theo nhiều metric/resource class, profile units, cost budget bổ sung.

### 28.2. Chỉ kiểm tra quota trước khi gọi provider

Hai requests đồng thời đều được permit rồi tạo resources vượt hạn mức. **Cách sửa:** atomic reservation có state và unique semantic key.

### 28.3. Cho rằng 202 Accepted nghĩa là quota active/resource Ready

Provider có thể đang pending hoặc timeout. **Cách sửa:** tách operation state, reservation và actual resource lifecycle.

### 28.4. Giải phóng quota ngay khi click Delete

Resource vẫn tồn tại hoặc có dữ liệu/retention chưa xử lý. **Cách sửa:** RELEASING và provider verification trước release.

### 28.5. Dùng chi phí billing trễ làm hard real-time spend guarantee

Actuals có độ trễ, usage thay đổi. **Cách sửa:** forecast và reservations/cost commitments với uncertainty, giới hạn admission có giải thích.

### 28.6. Có trong service catalog nghĩa là được phép dùng

Capability experimental xuất hiện để khám phá không có nghĩa production được tạo. **Cách sửa:** entitlement theo tenant/action/env/profile/version, enforced server-side.

### 28.7. Tenant có ngân sách lớn thì được tự do tạo resource nguy hiểm

Tiền không thay thế bảo mật, region policy hoặc approval. **Cách sửa:** các gate độc lập và guardrails không thể bỏ.

### 28.8. Hết budget thì chặn mọi API kể cả cleanup

Resource tiếp tục tiêu tiền và người dùng không thể sửa. **Cách sửa:** cho phép hành động giảm chi phí theo policy.

### 28.9. Một CI bot hoặc worker dùng global cloud admin token

Quota API có thể chặn một đường, nhưng script khác bypass. **Cách sửa:** least-privilege IAM, workload identity, provider-level guardrails.

### 28.10. Chỉ đếm resource trong catalog

Projection trễ hoặc resource được tạo ngoài IDP khiến usage thấp giả. **Cách sửa:** authoritative quota ledger và provider inventory reconciliation.

### 28.11. Mọi tài nguyên shared tính đủ tiền cho tất cả consumers

Chargeback tổng vượt chi phí thật. **Cách sửa:** tách resource owner, consumer grants và allocation rules.

### 28.12. Thay global allowlist/profile không canary

Một lỗi policy có thể làm mọi team không provision hoặc tạo cấu hình sai. **Cách sửa:** version pinning, contract tests, progressive rollout và rollback có kiểm soát.

## 29. Checklist trước khi phát hành quota/cost/entitlement policy

1. **Tenant scope:** có immutable org/product/team IDs và quan hệ hợp lệ?
2. **Capability registry:** service/template/profile/version có owner và lifecycle?
3. **Entitlement:** allowlist xét actor/tenant/action/environment/provider/region hay chỉ một cờ UI?
4. **Security guardrails:** data residency, encryption, network và deletion policy không bị budget override?
5. **Resource metrics:** quota units có semantics/đơn vị rõ (count, vCPU, GiB, requests)?
6. **Multi-level quota:** một resource chiếm đúng từng scope mà không duplicate trong cùng scope?
7. **Atomic reserve:** cạnh tranh suất cuối và request retries được xử lý?
8. **Reservation lifecycle:** TTL, renew, commit, release, uncertain và reconciliation rõ?
9. **Operation durability:** 202 chỉ sau commit, outbox/checkpoint và idempotency ổn?
10. **Provider scope:** account/project/region/namespace/credential mapping được kiểm soát?
11. **Budget source:** định nghĩa kỳ, currency, người duyệt và cost center có authority?
12. **Cost estimate:** price model version, usage assumptions, TTL, backup/egress và uncertainty?
13. **Billing freshness:** actualsThrough/as-of và kỳ dữ liệu được trình bày chính xác?
14. **Forecast:** có tránh double count billed, unbilled và remaining commitments?
15. **Budget actions:** soft warning, hard admission, approval và cleanup allowed đã định nghĩa?
16. **Exceptions:** có scope, expiry, owner, audit, và không phá parent guardrails?
17. **Catalog UX:** profile unavailable có lý do và đường xin quyền/quota?
18. **Provider quotas:** IDP capacity có xét resource ngoài IDP và shared accounts?
19. **Resource inventory:** logical/external IDs, tags, owner, operation và usage có khớp?
20. **Shared costs:** phân bổ chi phí không nhân đôi và không tự sinh quyền admin?
21. **Policy evaluation:** backend/worker/provider cùng cưỡng chế, không chỉ portal?
22. **Security:** CI bot và worker không có token global admin cho routine?
23. **Data access:** cost/quota/operation/logs của tenant khác không bị lộ?
24. **Fairness:** rate limit, concurrency và queue/cell isolation chống noisy neighbor?
25. **Reconciliation:** orphan, unknown create/delete, quota leak có owner và runbook?
26. **Change control:** policy/profile versioning, canary và rollback được thử?
27. **Testing:** race condition, billing lag, provider 429, unknown outcome và TTL cleanup?
28. **Observability:** completion/submit-to-ready, quota overrun, budget variance, approval lag?
29. **DevEx:** denial codes dễ hiểu, thao tác giảm usage và xin tăng quota có self-service?
30. **Incident recovery:** khi ledger hoặc policy service không khả dụng, action nhạy cảm dừng an toàn?

## 30. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, thiết lập **quota, giới hạn chi phí và danh mục dịch vụ được phép** là cách cân bằng giữa **tự phục vụ, công bằng đa nhóm, khả năng dự báo chi phí và bảo vệ tài nguyên**. Ba cơ chế phải được thiết kế bổ sung cho nhau:

- **Entitlement catalog** quyết định capability, template, profile, provider và region nào hợp lệ cho từng tenant/action/environment.
- **Quota ledger** giữ capacity kỹ thuật bằng reservation nguyên tử, phản ánh cả reserved/active/releasing usage và đối soát tài nguyên thực.
- **Budget/cost policy** đánh giá cost actuals, estimate/forecast và ngưỡng approval với độ mới, kỳ dữ liệu, assumptions và sai số được nêu rõ.

Một luồng chuẩn nên đi từ **verified identity/tenant → service entitlement → security policy → atomic quota reservation → cost/budget decision → durable operation → provider/IaC execution → readiness verification → usage/inventory/cost reconciliation**, với checkpoint và audit ở các bước quan trọng. Khi provider lỗi hoặc dữ liệu chi phí chưa chắc chắn, IDP cần hành vi fail-safe phù hợp rủi ro thay vì bỏ mọi giới hạn.

Thành công không phải là “chặn càng nhiều càng tốt”. Một nền tảng tốt giúp developer **biết mình có thể dùng dịch vụ nào, còn bao nhiêu capacity, chi phí dự kiến ra sao, vì sao action bị chặn và cách tự khắc phục trong guardrails** — đồng thời giúp platform team giới hạn tác động của từng tenant và vận hành hệ thống một cách có thể kiểm chứng.
