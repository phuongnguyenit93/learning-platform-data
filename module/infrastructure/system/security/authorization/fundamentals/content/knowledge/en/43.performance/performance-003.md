# Attribute lookup cost: Chi phí truy xuất thuộc tính khi đánh giá phân quyền

## 1. Attribute lookup cost là gì?

Trong chương **Performance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **attribute lookup cost** là chi phí thời gian, tài nguyên và vận hành để tìm, đọc, chuẩn hóa, xác minh và cung cấp **những thuộc tính mà quyết định phân quyền cần dùng**. Đây là một phần quan trọng của đường xử lý authorization, đặc biệt với **ABAC** (Attribute-Based Access Control), nhưng cũng tồn tại trong **RBAC**, quyền theo đối tượng (**ACL/ownership**), quan hệ giữa người dùng và tài nguyên, cùng mô hình đa tenant.

Ví dụ một API nhận yêu cầu của Alice:

~~~text
subject: Alice, activeTenant=A
action: report:export
resource: report R17, tenant=A
context: current session, device posture, current time
~~~

Để trả lời có được export hay không, PDP có thể phải lấy role của Alice, nhóm tổ chức, grant trên R17, classification của báo cáo, mức bảo đảm của phiên, trạng thái thiết bị và policy version. Mỗi giá trị nằm ở một nguồn khác nhau: database, identity directory, authorization store, session service, device/risk provider hoặc một cache. **Đánh giá biểu thức policy có thể rất nhanh, nhưng việc truy xuất các thuộc tính phục vụ biểu thức lại chiếm phần lớn độ trễ.**

Tối ưu attribute lookup là bài toán **đúng quyền trước, nhanh sau**. Tránh lookup tốn kém bằng cách cho phép mặc định, tin thuộc tính do client tự gửi, bỏ tenant filter hoặc dùng grant đã thu hồi là những tối ưu sai về bảo mật.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt chi phí truy xuất thuộc tính với chi phí thực thi logic policy và chi phí thi hành kết quả tại PEP.
2. Đo và phân tích **latency, p95/p99, số truy vấn, fan-out, N+1, kích thước payload, cache hit** và chi phí ở mỗi nguồn thuộc tính.
3. Thiết kế truy xuất theo dependency của rule: **selective/lazy lookup, batching, request-level memoization, parallelism có giới hạn, query pushdown**.
4. Chọn cache/TTL/version và invalidation phù hợp với yêu cầu **thu hồi quyền, tenant isolation và độ mới của ABAC attributes**.
5. Xử lý missing, stale, inconsistent hoặc unavailable attributes theo **UNKNOWN/INDETERMINATE và fail closed**, không tự động cấp quyền.
6. Viết và kiểm thử một pipeline PEP–PDP–PIP có giới hạn độ trễ nhưng vẫn bảo toàn scope, obligations và audit.

## 2. Thuộc tính được đọc ở đâu trong kiến trúc authorization?

Một thiết kế thường tách các vai trò:

- **PEP (Policy Enforcement Point):** nhận request, yêu cầu đánh giá, rồi thực thi PERMIT/DENY, row/field scope, step-up, approval và các nghĩa vụ.
- **PDP (Policy Decision Point):** áp dụng quy tắc RBAC/ABAC/ACL cho subject, action, resource, context.
- **PIP (Policy Information Point):** cung cấp những thuộc tính PDP cần nhưng chưa có từ nguồn đáng tin cậy, ví dụ membership, ownership, classification và entitlement revision.
- **Policy store / administration:** quản lý policy, phiên bản, thứ tự/combining algorithm và cổng phê duyệt.

~~~mermaid
flowchart LR
    U[Caller] --> A[API / PEP]
    A --> I[Trusted identity + tenant resolver]
    I --> P[PDP]
    P --> Q[PIP / attribute resolver]
    Q --> R[(Role + relationship store)]
    Q --> S[(Resource + classification DB)]
    Q --> T[Session/device/risk service]
    Q --> V[Versioned attribute cache]
    P --> A
    A --> D[Authorized query or mutation]
    D --> B[(Business data)]
~~~

**Không nhất thiết phải có một dịch vụ PIP riêng.** PIP là vai trò kiến trúc: cùng logic truy xuất có thể nằm trong process PDP, một module backend hoặc dịch vụ chuyên dụng. Tách tầng giúp đo chi phí và giới hạn nguồn dữ liệu, nhưng thêm network hop không phải lúc nào cũng tốt hơn.

### Ví dụ đường quyết định

~~~text
Authenticate Alice                     2 ms
Read report R17 in trusted tenant      4 ms
Read role/group entitlements           8 ms
Read ACL/ownership                     9 ms
Read report classification             5 ms
Read current assurance/device state   12 ms
Evaluate policy expression             1 ms
Enforce scope and return               3 ms
~~~

Đây chỉ là số liệu giả định cho bài toán. Nếu các bước **bắt buộc chạy tuần tự**, tổng độ trễ là 44 ms. Có thể giảm độ trễ nếu các lookup thật sự độc lập, nhưng **không được chạy đồng thời một lookup cần resource tenant trước khi biết tenant/resource hợp lệ**. Tối ưu phải dựa trên dependency, không chỉ gộp mọi I/O vào một Promise.all.

### Một lookup có nhiều dạng chi phí

| Loại chi phí | Ví dụ | Hậu quả |
| --- | --- | --- |
| Network round trip | Gọi directory/PIP qua HTTP | Tăng latency và phụ thuộc timeout |
| Database I/O | Đọc role grants, group hierarchy, ACL | Tăng DB load, lock contention |
| CPU | Chuẩn hóa thuộc tính, resolve role inheritance | Tốn CPU ở PDP/PIP |
| Memory | Dữ liệu role/ACL lớn, cache nhiều tenant | Tăng memory pressure, GC |
| Serialization | JSON/Protobuf payload lớn | Tăng network + parser overhead |
| Fan-out | Một decision cần 6 attribute providers | Tail latency bị chi phối bởi provider chậm |
| Query cardinality | Kiểm tra 100 object theo từng ID | N+1 và thắt cổ chai connection pool |
| Freshness | Lấy revision, invalidate cache | Thêm chi phí để bảo đảm revoke |
| Security control | Scope validation, signed provenance | Cần tính vào budget thay vì bỏ qua |

## 3. Phân loại thuộc tính theo nguồn, độ động và mức tin cậy

Không phải mọi thuộc tính đều nên được lấy cùng cách hoặc cache cùng thời gian.

| Thuộc tính | Nguồn điển hình | Độ biến động | Nguy cơ dùng cũ |
| --- | --- | --- | --- |
| Principal ID | Session/token đã xác minh | Thường ổn định trong request | Nhầm người hoặc phiên |
| Active tenant/membership | Membership authority | Có thể đổi ngay | Cross-tenant access |
| Role grants | Authorization DB | Thay khi grant/revoke | Stale Permit |
| Group membership/hierarchy | Directory/relationship store | Biến động theo tổ chức | Quyền kế thừa sai |
| Object ACL/owner | Resource/ACL DB | Thay theo chia sẻ/chuyển sở hữu | BOLA/IDOR |
| Resource classification | Business DB | Thay theo workflow | Lộ dữ liệu restricted |
| Resource status | Business DB | Thay khi khóa/archived | Thực thi trên trạng thái bị cấm |
| Device posture | Trusted device provider | Có thể đổi nhanh | Bỏ yêu cầu thiết bị an toàn |
| Risk signal | Trusted risk engine | Biến động theo hành vi | Lạm dụng Permit của thời điểm khác |
| MFA/step-up assurance | Session/challenge authority | Ngắn hạn, có thể one-time | Dùng lại proof đã hết hạn |
| Request time/location/purpose | Server/trusted context và policy | Thay theo request | Lách giới hạn ngữ cảnh |
| Policy version / grant expiry | Policy/entitlement authority | Khi thay đổi chính sách | Áp policy cũ |

**Không tin thuộc tính chỉ vì nó có tên đúng.** Client có thể gửi tenantId=A, role=Admin, assurance=strong hoặc resource.classification=public. Những field đó là **claim chưa tin cậy** cho tới khi được xác minh bởi authority được ủy quyền.

### Thuộc tính tĩnh, tương đối ổn định và động

- **Tĩnh trong một request:** action, resource ID đã chuẩn hóa, requestId; có thể giữ lại trong context đã xác minh.
- **Tương đối ổn định:** department membership, role bindings, ACL; có thể cache nếu có version/revoke semantics rõ.
- **Rất động:** one-time step-up, risk score thời gian thực, current policy boundary; thường cần lookup mới hoặc expiry rất ngắn với ràng buộc riêng.

**Phân loại theo độ động không tự tạo bảo đảm về độ mới.** Một role vốn ít đổi vẫn có thể bị thu hồi ngay trước một tác vụ nhạy cảm. TTL phải phản ánh yêu cầu bảo mật và SLA thu hồi, không chỉ tần suất cập nhật trung bình.

## 4. Mô hình toán học chi phí lookup

Đặt:

- **L_base:** latency xử lý trước/sau authorization (authentication, routing, serialization).
- **L_pdp:** thời gian đánh giá biểu thức policy khi đã có đầy đủ thuộc tính.
- **L_attr,i:** latency lookup của thuộc tính/nhóm thuộc tính thứ i.
- **L_enforce:** chi phí áp scope/obligations ở PEP.
- **N:** số lookup thực sự phát sinh trên một request.

Nếu mọi lookup chạy tuần tự:

\[
L_{\mathrm{total}} \approx L_{\mathrm{base}}+\sum_{i=1}^{N}L_{\mathrm{attr},i}+L_{\mathrm{pdp}}+L_{\mathrm{enforce}}
\]

Nếu một nhóm lookup **độc lập** chạy song song:

\[
L_{\mathrm{attributes,parallel}} \approx \max_i L_{\mathrm{attr},i}+L_{\mathrm{coordination}}
\]

Đây là mô hình đơn giản: chi phí network scheduling, connection pool, DNS, cache, retry và queueing có thể khiến kết quả thực tế khác. **Không cộng p95 của từng provider để suy ra p95 end-to-end một cách cơ học**, và cũng không giả định p99 tổng luôn bằng max p99 thành phần. Phải đo trên cùng trace/request vì các biến ngẫu nhiên có tương quan.

### Ví dụ tính toán minh họa

Giả sử một API có ba lookup độc lập sau khi đã resolve được resource/tenant:

| Lookup | Latency quan sát ở một request |
| --- | ---: |
| Role/group revision | 8 ms |
| Object ACL | 12 ms |
| Resource classification | 10 ms |

Nếu gọi tuần tự, riêng phần lookup mất **30 ms**. Nếu thực sự chạy song song không thêm overhead, thời gian lý tưởng khoảng **12 ms**. Nhưng song song làm **tăng số lời gọi đồng thời** vào các backend, có thể gây queueing ở giờ cao điểm, nên kết quả thực tế cần đo p95/p99 dưới tải.

### Chi phí nhân theo số lần đánh giá

Giả sử endpoint list trả 50 items và mỗi item gọi PDP/PIP một lần với 2 database queries. Khi đó:

~~~text
50 objects × 2 queries/object = 100 queries/request
~~~

Với 200 request/giây, nếu không có cache/batching, endpoint có thể tạo đến **20.000 queries/giây** chỉ cho authorization. Đây là phép tính minh họa nhu cầu, **không** phải dự đoán khả năng của một database cụ thể; giới hạn thực phụ thuộc query plan, connection pool, index, hardware và tải khác.

Đối với list/search, giải pháp đúng thường là **authorize collection/query scope trước rồi áp vào truy vấn**, thay vì tải 50 items ngoài quyền rồi kiểm tra từng item và lọc ở frontend. Khi một số object cần policy riêng, có thể phối hợp query-level filter với batch object-level decisions.

## 5. Tail latency, fan-out và ngân sách hiệu năng

Độ trễ trung bình không đủ. Một endpoint có p50 tốt nhưng p99 cao có thể khiến request timeout hoặc tăng lỗi authorization vào giờ cao điểm.

### Khi fan-out tăng

Nếu một request luôn chờ **tất cả** providers, chỉ cần một nguồn chậm là kết quả chậm. Giả sử các lookup độc lập và mỗi provider có 99% khả năng hoàn thành trước một ngưỡng, xác suất **tất cả sáu provider** cùng đạt ngưỡng là:

\[
0.99^6 \approx 94.15\%
\]

Tính toán chỉ minh họa một mô hình độc lập đơn giản; không phải dự báo SLA hệ thống thật. Ý nghĩa: tăng số dependency làm độ tin cậy/tail latency của đường authorization xấu đi nếu không kiểm soát.

### Budget theo đường request

Ví dụ endpoint đặt mục tiêu p95 end-to-end 150 ms:

| Thành phần | Ngân sách thiết kế minh họa |
| --- | ---: |
| Authentication, routing và input normalization | 15 ms |
| Authorization attribute lookups | 35 ms |
| PDP policy evaluation | 10 ms |
| Query/mutation nghiệp vụ | 70 ms |
| PEP scope, serialization và overhead | 20 ms |
| Tổng ngân sách danh nghĩa | 150 ms |

Đây là **phân bổ budget**, không phải bằng chứng p95 tổng bằng tổng các ngưỡng thành phần. Đo end-to-end dưới tải đại diện, có trace/correlation, và ghi tỷ lệ lỗi/timeout đi kèm.

Khi budget 35 ms không đạt, cần phân tích **lookup nào thật sự cần, nguồn nào chậm, có N+1 hay cache miss không**, thay vì tắt kiểm tra ACL hoặc tăng PDP timeout vô hạn.

### Độ đồng thời và queueing

Với lưu lượng tăng, một attribute provider có pool 20 kết nối có thể bị nghẽn khi 100 API calls cùng fan-out đến nó. Batching, bulkhead/concurrency limit, deadline propagation và pool sizing giúp ổn định p99. Nhưng nếu một limiter từ chối lookup cần thiết, kết quả phải là **không thể quyết định/không thực thi**, chứ không phải Permit để vượt nghẽn.

## 6. Đo đúng: Instrumentation và tracing có kiểm soát

Trước khi tối ưu, hãy đo theo từng giai đoạn:

~~~text
request
  authn.verify                         duration
  authz.resolve.principal              duration
  authz.attribute.lookup.roles         duration / hit / source
  authz.attribute.lookup.resourceAcl   duration / count
  authz.attribute.lookup.classification
  authz.policy.evaluate                duration / version
  authz.pep.enforceScope               duration / filteredItems
  business.query                       duration
~~~

Một span/metric về attribute lookup nên có các thuộc tính **ít cardinality**:

| Trường đo | Ví dụ | Lưu ý |
| --- | --- | --- |
| attributeGroup | roles, acl, classification, posture | Không đưa raw value |
| sourceType | local-cache, distributed-cache, database, remote-pip | Hữu ích khi so sánh |
| lookupMode | single, batch, snapshot | Tìm N+1 |
| resultStatus | ok, not-found, unknown, timeout, error | Phân biệt thiếu với lỗi |
| policyDomain | reports, billing, admin | Phân biệt workload |
| actionClass | read, export, grant, delete | Phân tầng rủi ro |
| tenantTier | standard, enterprise | Không dùng tenantId tùy ý làm label |
| cacheOutcome | hit, miss, stale-rejected, bypass | Đo tính mới |
| attributeCount / rowCount | Số thuộc tính hoặc object trả | Tránh payload khổng lồ |
| policyVersion | Phiên bản đã chuẩn hóa nếu cardinality phù hợp | Có thể ghi ở trace hạn chế thay vì metric |

**Không log giá trị của secret, access token, OTP, raw ACL hay toàn bộ user profile** chỉ để phân tích hiệu năng. RequestId/traceId có thể dùng để nối với log có quyền truy cập hạn chế; metric nên dùng nhãn chuẩn hóa.

### Số đo cần có

- **p50/p95/p99** của từng provider và của toàn bộ quyết định authorization.
- **Queries per authorization** và **attributes per decision**.
- **Cache hit rate** riêng cho L1, L2, PIP, PDP response; tránh gộp làm một.
- **N+1 detection**: nhiều lookup cùng subject/resource pattern trong một request.
- **Error/timeout/INDETERMINATE rate**, không tối ưu latency bằng cách tăng lỗi.
- **Revocation visibility lag** và policy/ACL version mismatch.
- **Effective data-scope enforcement**: số dòng được lọc và đường bị bypass.
- **Resource usage:** DB connections, queue depth, CPU, heap, serialized bytes.

Một thay đổi đạt giảm 20 ms p95 nhưng làm **cached Permit còn hiệu lực quá thời hạn thu hồi** là regression bảo mật, không phải tối ưu thành công.

## 7. Tạo dependency graph để tránh lookup không cần thiết

Policy thường có các điều kiện chặn sớm:

~~~text
Cho phép report:read nếu:
  principal đã xác thực
  AND report thuộc tenant có quyền truy cập
  AND principal có role/capability report:read
  AND (là owner OR có ACL read)
  AND classification phù hợp clearance
  AND obligations được đáp ứng
~~~

Không phải lúc nào cũng cần tải **mọi** thuộc tính để kết luận từ chối. Ví dụ nếu action là **report:delete** nhưng principal rõ ràng không có quyền delete theo source of truth, không cần gọi posture provider cho một nghĩa vụ chỉ áp dụng với PERMIT. Nhưng chỉ được short-circuit khi **ngữ nghĩa policy cho phép kết luận an toàn**.

~~~mermaid
flowchart TD
    A[Trusted principal + requested action] --> B{Action permitted by stable gate?}
    B -- No --> C[DENY without unrelated expensive lookups]
    B -- Unknown --> D[INDETERMINATE: fail closed]
    B -- Yes --> E[Resolve tenant/resource scope]
    E --> F{Resource visible and tenant allowed?}
    F -- No --> G[DENY / not visible]
    F -- Unknown --> D
    F -- Yes --> H[Fetch needed ACL/classification/context]
    H --> I[PDP evaluate full applicable policy]
    I --> J[PEP scope + obligations + outcome]
~~~

### Selective và lazy lookup

Thay vì PIP luôn tải role, 15 group memberships, 30 resource attributes, device posture và network risk:

1. Xác định **attribute dependency** của policy version đang hoạt động.
2. Dùng selector đáng tin (resourceType, action) để chọn nhóm policy.
3. Chỉ tải thuộc tính có thể ảnh hưởng quyết định hoặc nghĩa vụ trong nhóm này.
4. Cache hoặc memoize các thuộc tính dùng lại giữa nhiều rule.
5. Nếu cần thêm thuộc tính vì rule chọn nhánh khác, truy xuất có giới hạn và kiểm tra tính mới.

**Không được dùng lazy lookup để bỏ qua một DENY bắt buộc.** Ví dụ hệ thống có combining algorithm deny-overrides thì một rule DENY cần classification có thể phải được đánh giá dù một rule PERMIT đã match. Thứ tự truy xuất là tối ưu hóa, không được tự thay đổi kết quả chính sách.

### Tránh đọc “toàn bộ hồ sơ người dùng”

Nếu policy chỉ cần **departmentId** và **roleGrantRevision**, đừng tải nguyên hồ sơ chứa địa chỉ, ngày sinh hoặc dữ liệu cá nhân khác. Dùng **projection/allowlist** ở PIP giúp giảm payload, CPU serialization và nguy cơ rò rỉ thông tin.

## 8. N+1 lookups: Vấn đề kinh điển ở list, GraphQL và batch

**N+1 lookup** xảy ra khi sau một truy vấn danh sách, ứng dụng thực hiện thêm một hoặc nhiều truy vấn thuộc tính cho từng item.

~~~typescript
// Không hiệu quả: mỗi report tạo thêm network/database lookups.
for (const report of reports) {
  const acl = await aclStore.getForOneReport(report.id, actor.userId);
  const owner = await reportStore.getOwner(report.id);
  // evaluate...
}
~~~

Nếu có 100 reports, mẫu này có thể tạo 200 I/O riêng, gây nghẽn khi endpoint list được gọi đồng thời.

### Batching an toàn

~~~typescript
// Tập resource đã được thu hẹp theo tenant được ủy quyền.
const scopedReports = await reportStore.listCandidates({
  tenantId: actor.activeTenantId,
  requestedFilter: sanitizedFilter
});

const ids = scopedReports.map(r => r.id);
const [aclsById, ownersById] = await Promise.all([
  aclStore.getForReports({
    tenantId: actor.activeTenantId,
    actorId: actor.userId,
    reportIds: ids
  }),
  reportStore.getOwners({
    tenantId: actor.activeTenantId,
    reportIds: ids
  })
]);

// Mỗi report vẫn phải được PDP/PEP kiểm tra đúng scope.
const decisions = await pdp.evaluateBatch(
  scopedReports.map(report => ({
    subject: actor,
    action: "report:read",
    resource: report,
    acl: aclsById.get(report.id),
    ownerId: ownersById.get(report.id)
  }))
);
~~~

**Điều kiện bảo mật khi batch:**

- Batching phải gắn **tenant, action, actor** và resource namespace; không vô tình gộp dữ liệu tenant A/B trong cache.
- Mỗi kết quả trả về gắn với **ID cụ thể**; không tin thứ tự phần tử nếu provider không cam kết.
- Thiếu ACL của một item không được hiểu là Permit. Phân biệt “được xác minh là không có grant” với “không tải được ACL”.
- Nếu có **DENY bắt buộc hoặc ABAC attributes** ở mức item, batch evaluator vẫn phải xét từng item.
- Không query hàng nghìn ID không giới hạn; chia chunk, giới hạn kích thước request/payload và tránh bão DB.
- Số đếm/facet/pagination phải tính theo **phạm vi được phép**, không phải tải toàn bộ rồi lọc ở client.

### Chọn giữa query-level và item-level authorization

Nếu policy có thể biểu diễn bằng predicate SQL đáng tin (**tenant_id**, **department_id**, **ACL EXISTS**), có thể **push down** vào database và dùng batch check cho phần policy còn lại. Nhưng nếu rule phụ thuộc posture/risk động hoặc nghĩa vụ của từng item, một predicate SQL đơn giản có thể chưa đầy đủ; cần xác định rõ ranh giới enforcement.

## 9. Query projection, indexing và tối ưu tại nguồn dữ liệu

Tối ưu từ database thường giúp giảm cả độ trễ lẫn độ phức tạp của PIP.

### Query theo tenant và action/subject

~~~sql
-- Minh họa schema ACL; tên bảng, kiểu dữ liệu và indexes
-- phải được điều chỉnh cho mô hình thực tế.
SELECT resource_id, permission, grant_version
FROM report_acl
WHERE tenant_id = $1
  AND subject_id = $2
  AND permission = 'report:read'
  AND resource_id = ANY($3);
~~~

Tham số tenantId và actorId phải lấy từ **principal và tenant context đã xác minh**, không tin body/query string. Danh sách resource IDs cần có giới hạn phù hợp.

### Index cho các đường lookup thường dùng

~~~sql
CREATE INDEX idx_report_acl_tenant_subject_permission_resource
ON report_acl (
  tenant_id,
  subject_id,
  permission,
  resource_id
);

CREATE INDEX idx_subject_role_tenant_subject_role
ON subject_roles (tenant_id, subject_id, role_id);

CREATE INDEX idx_reports_tenant_status_id
ON reports (tenant_id, status, id);
~~~

Đây là ví dụ **không phải khuyến nghị tạo mọi index ngay**. Index làm tăng write amplification/disk, và thứ tự cột cần được chọn theo selectivity, sort/order, database engine và query plan thực tế. Dùng **EXPLAIN/ANALYZE** hoặc công cụ tương ứng với dữ liệu kiểm thử gần thực tế, kiểm tra index scan, số rows bị quét và độ lệch giữa các tenant lớn/nhỏ.

### Đọc ít cột thay vì SELECT *

~~~sql
SELECT id, tenant_id, owner_id, classification,
       status, acl_revision, data_revision
FROM reports
WHERE tenant_id = $1
  AND id = $2;
~~~

Nếu decision chỉ cần các trường trên, không nên đọc toàn bộ report body hoặc raw customer data. Điều này giúp **giảm chi phí và hạn chế dữ liệu nhạy cảm đi qua PDP/PIP**.

### Pushdown chỉ an toàn khi tương đương với policy

Một query filter như **WHERE tenant_id=$1** không tự thay thế object ACL, classification và nghĩa vụ. Nếu dùng row-level security, cần bảo đảm tenant context được set/clear đúng theo transaction/connection pool và có test khi reuse connection. Query pushdown là **một phần enforcement** chứ không phải lý do xóa PDP hoặc PEP.

## 10. Parallel lookups: Giảm latency nhưng không tăng rủi ro

Các provider độc lập có thể gọi song song, nhưng việc tách ranh giới dependency phải đúng.

~~~text
Phase 1:
  Verify principal / active tenant
  Resolve trusted resource identity and tenant

Phase 2 (parallel when independent):
  Load role/group entitlements
  Load ACL / relationship
  Load classification / resource state
  Load trusted assurance or device posture

Phase 3:
  Verify snapshot/dependency revisions and required attributes
  PDP evaluate
  PEP enforce scope, obligations, audit
~~~

### Khi nào không được song song?

- Lookup ACL cần biết tenant/resource đã được xác minh, không dùng ID từ client để gọi kho nhiều tenant trước.
- Quyết định phụ thuộc **một snapshot nhất quán** của role, ACL và policy; chạy song song trên các replica khác version có thể tạo trạng thái chưa từng tồn tại.
- Một provider có side effect như tiêu thụ step-up challenge một lần không thể được gọi như một lookup thuần túy rồi retry vô hạn.
- Một action rủi ro cao cần kiểm tra lại quyền trong transaction trước commit; parallel reads ở đầu request không giải quyết TOCTOU.

### Deadline và cancellation

Các lookup nên chia sẻ **deadline request** và có timeout hợp lý. Khi kết quả đã xác định là DENY theo thuật toán có thể short-circuit, có thể hủy I/O không cần thiết nếu provider hỗ trợ; nhưng không được bỏ qua rule DENY/obligation khác còn cần cho semantics.

Nếu một provider timeout, cần trả **UNKNOWN/INDETERMINATE** nếu thuộc tính đó là bắt buộc cho quyết định. Không trả PERMIT chỉ vì một trong ba provider đã trả nhanh.

## 11. Request-scoped memoization: Tái sử dụng an toàn trong một request

**Memoization trong phạm vi request** thường là bước tối ưu ít rủi ro hơn distributed cache: cùng principal, cùng resource/action/context và cùng dữ liệu nguồn được dùng lặp lại trong một lần xử lý mà không phát sinh lookup mới.

Ví dụ một HTTP request có ba service cùng hỏi “Alice thuộc nhóm nào?”:

~~~text
API controller  -> lookup Alice's groups
Report service  -> lookup Alice's groups
Audit obligation -> lookup Alice's groups
~~~

Thay vì ba I/O, mỗi request có một **request-scoped attribute context** tải group một lần và chia sẻ cho các bước còn lại. Cần chú ý:

- **Phạm vi sống** của memo chỉ nằm trong một request/transaction; không đặt trong biến global chia sẻ mọi người dùng.
- Key gồm ít nhất **authority/source, tenant, subject hoặc resource, nhóm thuộc tính và context/revision liên quan**.
- Không chia sẻ cached Promise của một actor với actor khác nếu thiếu key.
- Không cache vĩnh viễn lỗi/timeout rồi biến kết quả thiếu thành giá trị mặc định.
- Một transaction lâu có thể cần **recheck gần commit** theo chính sách, dù request-level memo từng có giá trị hợp lệ.
- Các lookup có side effect, ví dụ **consume one-time challenge**, không được memoize như dữ liệu bất biến.

### Minh họa memo per request

~~~typescript
type AttributeResult<T> =
  | { status: "FOUND"; value: T; revision: string }
  | { status: "ABSENT"; revision: string }
  | { status: "UNKNOWN"; reasonCode: string };

class RequestAttributeMemo {
  private readonly entries = new Map<string, Promise<unknown>>();

  getOrLoad<T>(
    key: string,
    loader: () => Promise<AttributeResult<T>>
  ): Promise<AttributeResult<T>> {
    const cached = this.entries.get(key);
    if (cached) return cached as Promise<AttributeResult<T>>;

    const operation = loader().then(
      result => {
        // Không lưu UNKNOWN trong memo nếu request sẽ retry theo
        // cơ chế được định nghĩa; hành vi cụ thể tùy contract.
        if (result.status === "UNKNOWN") this.entries.delete(key);
        return result;
      },
      error => {
        this.entries.delete(key);
        throw error;
      }
    );
    this.entries.set(key, operation);
    return operation;
  }
}
~~~

Ví dụ này chỉ minh họa chia sẻ Promise. Ở production, **key phải được tạo bởi factory dùng canonical identifiers**, không nhận string tùy ý từ client. Bên cạnh đó, hai service cùng request có thể cần snapshot revision khác nhau do thao tác đổi quyền; khi đó không được tái sử dụng memo bất chấp phiên bản.

### Cân bằng tối ưu và độ mới

Memoization làm giảm lookup lặp, nhưng không tự bảo đảm dữ liệu luôn mới. Với request đọc ngắn và policy cho phép snapshot tại đầu request, nó có thể phù hợp. Với cấp role, publish policy hoặc xóa tài nguyên, một bản memo từ đầu request **không thay kiểm tra thẩm quyền còn hiệu lực trước commit**.

## 12. Attribute cache nhiều tầng: TTL, revision và invalidation

Caching là công cụ mạnh để giảm chi phí lookup, nhưng trong authorization nó cần chính sách **freshness** rõ ràng.

| Vị trí cache | Lưu gì? | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| Request memo | Thuộc tính trong cùng request | Giảm lookup trùng, không có network | Dùng snapshot cũ trong request dài |
| In-process L1 | Roles/ACL/version theo TTL nhỏ | Rất nhanh | Instance lệch trạng thái |
| Distributed L2 | Entitlement/relationship snapshots | Dùng chung giữa PEP/PDP | Cross-tenant key, stale data, poisoning |
| PIP/provider cache | Directory/group/classification | Giảm tải authority | Phụ thuộc nguồn không đồng bộ |
| PDP decision cache | Kết quả PERMIT/DENY + scope + obligations | Giảm cả attribute fetch và policy evaluation | Reuse sai subject/action/resource/context |

**Attribute cache khác decision cache.** Cache group membership cho Alice không đồng nghĩa mọi policy decision của Alice đều được tái sử dụng. Decision còn phụ thuộc action, resource, tenant, classification, time và nghĩa vụ hiện tại.

### Cache key đúng ngữ nghĩa

Một key logic có thể gồm:

~~~text
HMAC(cacheKeySecret, canonicalEncode({
  namespace: "authz-attrs/v1",
  source: "membership-authority",
  activeTenantId: "tenant-a",
  subjectId: "alice",
  attributeGroup: "effective-roles",
  policyDomain: "billing",
  sourceRevision: "membership-rev-42"
}))
~~~

HMAC ở ví dụ chỉ là **lựa chọn bảo vệ metadata cache**; không có nghĩa hash key là authorization. Key/value vẫn cần phân quyền đọc/ghi, môi trường riêng, TLS khi phù hợp và kiểm tra provenance. Không dùng tenantId từ body để xây key mà không xác minh.

### Versioned keys và revoke

Khi Alice mất role FinanceExporter, transaction cập nhật grant và tăng **membership/entitlements revision**. Lookup mới dùng revision mới, nên không hit entry thuộc revision cũ. Điều kiện quan trọng là **revision phải được lấy từ authority đủ nhất quán**. Nếu PEP đọc revision từ replica bị lag, versioned key vẫn có thể trả quyền đã thu hồi.

**Event-driven invalidation** có thể xóa cache entry liên quan khi ACL/role/policy thay đổi. Nhưng sự kiện có thể đến muộn, lặp hoặc sai thứ tự; không nên coi broadcast invalidation là bảo đảm thu hồi tức thời trong hệ thống eventual-consistent.

### Effective expiry

~~~text
expiresAt = min(
  cacheCreatedAt + configuredTtl,
  sourceValidUntil,
  roleGrantExpiry,
  delegationExpiry,
  nextKnownPolicyBoundary
)
~~~

Nếu biết grant hết hạn lúc 12:00, entry không được còn hiệu lực đến 12:05 dù configured TTL là 10 phút. Nếu không thể biết một thuộc tính có thể bị revoke lúc nào, TTL là **khoảng rủi ro stale** cần được policy/risk owner chấp nhận hoặc phải có invalidation/strong revision check.

### Cache negative/ABSENT

Nếu directory trả **ABSENT** và xác nhận source revision hiện hành, có thể cache kết quả “không có nhóm” trong phạm vi policy phù hợp. Nhưng **UNKNOWN vì timeout** không được đổi thành ABSENT để có cache hit. Stale negative cũng gây lỗi khi user vừa được cấp quyền; cần tính SLA cấp quyền song song với revoke SLA.

### Cache stampede

Khi một TTL hết hạn, nhiều request cùng tìm group/ACL có thể gọi database ồ ạt. Dùng singleflight theo **đúng canonical key**, jitter TTL và giới hạn concurrency. Không gộp các key khác tenant hoặc source revision chỉ vì cùng role/resource ID.

## 13. PIP contract: Kiểu dữ liệu, nguồn và khả năng xác minh

Một PIP trả trực tiếp **value hoặc null** dễ gây nhập nhằng:

~~~text
null = không có ACL?
null = resource không tồn tại?
null = không có quyền xem ACL?
null = provider timeout?
null = kết nối database lỗi?
~~~

Nếu PDP hiểu mọi null là empty list, một chính sách có điều kiện phủ định có thể trở nên **fail-open**. Cần hợp đồng rõ cho tình huống có dữ liệu, xác định không có và không thể biết.

### Ví dụ response có cấu trúc

~~~typescript
type TrustedAttribute<T> =
  | {
      status: "FOUND";
      value: T;
      tenantId: string;
      sourceId: string;
      revision: string;
      observedAt: number;
      validUntil: number | null;
    }
  | {
      status: "ABSENT";
      tenantId: string;
      sourceId: string;
      revision: string;
      observedAt: number;
    }
  | {
      status: "UNKNOWN";
      sourceId: string;
      reasonCode: "TIMEOUT" | "UNAVAILABLE" | "INVALID_RESPONSE";
    };
~~~

**FOUND** cần kiểm tra schema và tenant, **ABSENT** chỉ có nghĩa không tồn tại/không có grant khi authority đã xác minh đầy đủ, còn **UNKNOWN** là trạng thái không đủ dữ liệu. Một API có thể chọn dùng null cho ABSENT, nhưng phải có kênh lỗi riêng rõ ràng và bảo đảm không nhầm timeout với absent.

### Không đưa toàn bộ thuộc tính vào PEP/response

PIP có thể giữ nhóm nhạy cảm, danh sách quan hệ nhân sự, incident flags hoặc device metadata. PDP chỉ nên yêu cầu những field thuộc hợp đồng policy, trả về **decision, scoped permissions và obligations** đã được chuẩn hóa; không cho caller xem nguyên attribute values hoặc lý do nội bộ nhạy cảm nếu không có thẩm quyền.

### Truy xuất theo định danh nhất quán

Subject ID, resource ID và tenant namespace cần canonical, không trộn user ID nội bộ với email dễ thay đổi. Khi dùng subjectId từ token, phải xác minh issuer/audience và liên kết đúng authority trước khi lookup role.

## 14. Failure modes: Chi phí lookup không được đổi lấy fail-open

Các lỗi thường gặp:

| Tình huống | Cách xử lý an toàn | Sai lầm cần tránh |
| --- | --- | --- |
| Role/ACL authority timeout | INDETERMINATE hoặc lỗi không thực thi | “Không lấy được role thì Permit như trước” |
| Resource không thuộc tenant | DENY/not visible theo API contract | Tải từ global DB rồi trả metadata |
| ACL xác nhận không có grant | DENY nếu policy cần ACL | Nhầm ABSENT với UNKNOWN |
| Device posture chưa đọc được | Chặn khi policy yêu cầu posture | Tự coi compliant |
| Provider trả data sai schema | Không tin thuộc tính, alert | Coerce số/string tùy ý |
| Hai sources khác revision | Retry/snapshot hoặc fail closed | Ghép role cũ với ACL mới thành Permit |
| Cache lỗi/miss | Fresh evaluation hoặc lỗi an toàn | Default Permit |
| Provider chậm quá deadline | Bounded timeout + INDETERMINATE | Retry vô hạn và kẹt pool |
| Policy version chưa biết | Chặn high-risk action tới khi xác minh | Dùng bất kỳ policy cũ nào |
| Step-up proof đã dùng/hết hạn | Không thực thi, yêu cầu proof hợp lệ | Cache mfaPassed=true lâu dài |

**NOT_APPLICABLE** là “không có rule áp dụng”; **INDETERMINATE** là “không thể đánh giá đáng tin”. Chúng không tự biến thành PERMIT. PEP có thể trả 403/404 khi bị từ chối hoặc 503 khi phụ thuộc authorization unavailable tùy API contract; cả hai đường đều phải bảo vệ dữ liệu và side effects.

### Circuit breaker, bulkhead và retry

Những kỹ thuật vận hành có ích nếu định nghĩa rõ semantics:

- **Timeout** cho từng provider và toàn request; không chờ vô hạn.
- **Bulkhead/concurrency limit** để provider chậm không làm nghẽn toàn service.
- **Circuit breaker** để giảm tải vào nguồn đang hỏng; trả lỗi authorization an toàn khi không thể quyết định.
- **Retry có giới hạn** khi lỗi transient và còn deadline; không retry thao tác có side effect như consume challenge nếu không có idempotency.
- **Hedged requests** có thể giảm tail latency nhưng tăng tải và chỉ phù hợp nguồn read-only có snapshot/revision tương đương; không tự động nhân đôi mọi lookup.

**Không nên biến stale-while-revalidate thành fallback PERMIT mặc định.** Nếu policy cho phép dùng stale attributes với action thấp rủi ro, phải nêu rõ thời hạn, loại thuộc tính và ràng buộc scope; những hành động nhạy cảm cần freshness cao hơn.

## 15. Tính nhất quán của thuộc tính và TOCTOU

Giảm latency bằng cách lấy role, ACL và policy từ ba nguồn song song có thể tạo **snapshot lai**:

~~~text
T0: Alice có role Editor, report R17 có ACL edit.
T1: Admin thu hồi ACL của Alice, resourceAclRevision 10 -> 11.
T2: PIP roles trả snapshot T0, ACL service trả snapshot T1.
T3: Policy store trả policy revision cũ vì replica lag.
T4: PDP đánh giá một tổ hợp chưa từng cùng hợp lệ.
~~~

Không phải mọi tổ hợp snapshot lai đều tạo Permit sai, nhưng thiếu một **consistency contract** khiến tính đúng khó chứng minh.

Các lựa chọn:

1. **Snapshot nhất quán trong cùng database/transaction** nếu dữ liệu quyền cùng nguồn và database hỗ trợ.
2. **Revision vector/epoch:** đọc revision đáng tin cho role, ACL, policy, resource; xác minh trước khi dùng. Một vài revision đơn lẻ chỉ chứng minh một phần trạng thái, không tự cho bảo đảm linearizable.
3. **Re-evaluation khi dependency đổi:** Nếu policy/ACL revision thay đổi trong lúc fetch, bỏ kết quả cũ và retry có giới hạn hoặc trả INDETERMINATE.
4. **Commit-time recheck:** Với action nhạy cảm, kiểm tra quyền/versions trong ranh giới consistency với mutation.
5. **Bounded staleness:** Với action ít rủi ro, tổ chức có thể chấp nhận stale window được đo và công bố.

### Ví dụ TOCTOU khi cấp role

Tại T0, PIP trả Alice có quyền user:grant-role. Trước khi Alice thực thi lệnh cấp Admin cho Bob, quyền của Alice bị thu hồi. Nếu hệ thống yêu cầu revoke tức thời, một cached role ở T0 không đủ. Cần **recheck và version CAS/lock** theo giao dịch hoặc protocol thích hợp trước commit. Không giải quyết TOCTOU bằng cách đơn giản “tăng TTL cho cache”.

### Vấn đề dữ liệu có quyền đọc khác nhau

PIP có thể đọc dữ liệu cần để đánh giá policy mà caller không được xem. Điều đó **không** có nghĩa API được trả nội dung thuộc tính đó. Trường trust boundary giữa PDP/PIP và PEP/caller phải tách **quyền dùng để đánh giá** khỏi **quyền tiết lộ thông tin**.

## 16. TypeScript: Pipeline attribute lookup có giới hạn và fail closed

Ví dụ sau diễn đạt một triển khai **minh họa kiến trúc**. Các interface như roleStore, aclStore, resourceStore, authorizationRevisions và policyEngine là thành phần giả định. Mục tiêu: minh họa điều kiện tin cậy, batch/parallel hợp lệ, deadline và outcome an toàn.

~~~typescript
type Principal = {
  id: string;
  activeTenantId: string;
  sessionId: string;
};

type ReportResource = {
  id: string;
  tenantId: string;
  classification: "public" | "internal" | "restricted";
  status: "active" | "archived";
  ownerId: string;
  dataRevision: string;
};

type AuthzSnapshot = {
  policyRevision: string;
  roleRevision: string;
  aclRevision: string;
  resourceRevision: string;
  validUntilEpochMs: number;
};

type AttributeBundle = {
  roles: readonly string[];
  aclActions: readonly string[];
  report: ReportResource;
  assuranceLevel: "standard" | "strong";
  snapshot: AuthzSnapshot;
};

type AuthorizationDecision =
  | {
      kind: "PERMIT";
      policyVersion: string;
      scope: { departmentIds: string[]; visibleFields: string[] };
      obligations: readonly string[];
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

function unavailable(reasonCode: string): AuthorizationDecision {
  return { kind: "INDETERMINATE", reasonCode };
}

async function decideReportExport(
  actor: Principal,
  untrustedReportId: string,
  deadlineEpochMs: number
): Promise<AuthorizationDecision> {
  // 1. Chỉ nạp resource theo tenant từ principal đáng tin.
  // Không dùng tenantId/body từ client làm quyền.
  const report = await reportStore.findCandidateWithinTenant({
    reportId: untrustedReportId,
    tenantId: actor.activeTenantId
  });
  if (!report) return { kind: "DENY", reasonCode: "NOT_VISIBLE" };

  // 2. Snapshot có thẩm quyền phải có consistency đúng
  // với mức rủi ro. Lỗi không được bỏ qua.
  let snapshot: AuthzSnapshot;
  try {
    snapshot = await authorizationRevisions.readTrustedSnapshot({
      actorId: actor.id,
      tenantId: actor.activeTenantId,
      resourceId: report.id,
      action: "report:export",
      deadlineEpochMs
    });
  } catch {
    return unavailable("REVISION_AUTHORITY_UNAVAILABLE");
  }

  // 3. Các nguồn dưới đây chỉ chạy song song nếu contract
  // xác nhận chúng độc lập và tương thích snapshot.
  const [rolesResult, aclResult, sessionResult] =
    await Promise.allSettled([
      roleStore.readEffectiveRoles({
        tenantId: actor.activeTenantId,
        subjectId: actor.id,
        requiredRevision: snapshot.roleRevision,
        deadlineEpochMs
      }),
      aclStore.readActions({
        tenantId: actor.activeTenantId,
        resourceId: report.id,
        subjectId: actor.id,
        requiredRevision: snapshot.aclRevision,
        deadlineEpochMs
      }),
      sessionAuthority.readVerifiedAssurance({
        principalId: actor.id,
        sessionId: actor.sessionId,
        deadlineEpochMs
      })
    ]);

  if (
    rolesResult.status !== "fulfilled" ||
    aclResult.status !== "fulfilled" ||
    sessionResult.status !== "fulfilled"
  ) {
    return unavailable("ATTRIBUTE_PROVIDER_UNAVAILABLE");
  }

  // Các provider phải phân biệt ABSENT đã được xác minh
  // với UNKNOWN, cùng kiểm tra revision/tenant/schema.
  if (!isVerifiedRoleResult(rolesResult.value, snapshot) ||
      !isVerifiedAclResult(aclResult.value, snapshot) ||
      !isVerifiedSessionResult(sessionResult.value, actor)) {
    return unavailable("ATTRIBUTE_RESPONSE_UNTRUSTED");
  }

  const attrs: AttributeBundle = {
    roles: rolesResult.value.roles,
    aclActions: aclResult.value.actions,
    report,
    assuranceLevel: sessionResult.value.assuranceLevel,
    snapshot
  };

  // 4. Nếu trạng thái phân quyền đã đổi lúc fetch,
  // không tiếp tục với một Permit chưa được kiểm chứng.
  try {
    const isCurrent = await authorizationRevisions.isCurrent({
      snapshot,
      tenantId: actor.activeTenantId,
      actorId: actor.id,
      resourceId: report.id,
      deadlineEpochMs
    });
    if (!isCurrent || Date.now() >= snapshot.validUntilEpochMs) {
      return unavailable("AUTHORIZATION_SNAPSHOT_STALE");
    }
  } catch {
    return unavailable("REVISION_CHECK_UNAVAILABLE");
  }

  // 5. Policy engine dùng đúng thuộc tính đã xác minh.
  // PDP không được tự chấp nhận field mfaPassed từ client.
  return policyEngine.evaluateReportExport({
    subject: actor,
    resource: report,
    action: "report:export",
    attributes: attrs,
    policyVersion: snapshot.policyRevision
  });
}
~~~

### Những giới hạn của mã minh họa

- **Promise.allSettled** không tự cung cấp timeout. Mỗi provider cần thực thi deadline/AbortSignal hoặc cơ chế tương đương và giới hạn concurrency tại nguồn; nếu không có bounded timeout, cả pipeline vẫn có thể treo.
- **requiredRevision** là hợp đồng chỉ có ích nếu provider thật sự kiểm tra revision. Không phải mọi directory/service đều hỗ trợ snapshot; trong trường hợp đó cần risk-based TTL/epoch strategy hoặc bypass.
- **sessionAuthority** phải xác minh nguồn/expiry và có thể có nghĩa vụ one-time riêng; không nên coi việc đọc assurance là hành động consume challenge.
- Ví dụ không giải quyết đầy đủ consistency giữa report metadata và ACL nếu chúng ở hai data stores. Với thao tác rủi ro cao, PEP có thể phải **fresh recheck tại commit**.
- **Policy expression evaluation** chỉ được gọi khi thuộc tính phù hợp và tin cậy; response PDP vẫn phải được PEP kiểm tra scope/obligations.
- Các hàm isVerified... phải phân biệt **không có grant được xác nhận** với **không thể biết vì lỗi**, kiểm tra source, tenant, schema, validity và revision.
- Hàm trả INDETERMINATE để tầng PEP quyết định public error mapping; **không thể trả PERMIT khi lỗi**.

### PEP vẫn phải thực thi

~~~typescript
async function exportReport(
  actor: Principal,
  reportId: string,
  deadlineEpochMs: number
) {
  const decision = await decideReportExport(
    actor, reportId, deadlineEpochMs
  );
  if (decision.kind !== "PERMIT") {
    throw mapAuthorizationDecisionToSafeError(decision);
  }

  await enforceCurrentRequestObligations(
    actor, reportId, decision.obligations
  );

  // Chỉ những rows/fields trong scope đã được cấp.
  return reportExportService.createScopedJob({
    actorId: actor.id,
    tenantId: actor.activeTenantId,
    reportId,
    departmentIds: decision.scope.departmentIds,
    visibleFields: decision.scope.visibleFields
  });
}
~~~

Đối với **export bất đồng bộ**, worker cần xác minh provenance, tenant/scope và **re-authorize lúc thực thi** nếu policy quy định, không mặc định tin cached decision của lúc tạo job. Mã này chưa thay thế bước đó.

## 17. Lookup cho danh sách và lọc dữ liệu tại database

Một yêu cầu **list 1.000 reports** có thể phải đánh giá quyền trên nhiều object. Có ba chiến lược, mỗi chiến lược phù hợp một tập rule nhất định:

**A. PDP từng object:** Rõ logic nhưng dễ N+1 nếu không batch; hữu ích khi quyền phụ thuộc attributes phức tạp của từng item.

**B. Batch PDP:** Một lời gọi quyết định trên nhiều object, PIP trả thuộc tính theo map có tenant namespace; giảm round trips nhưng phải bảo toàn logic riêng từng object.

**C. Query-level authorization/filter pushdown:** Policy được chuyển thành predicate dùng bởi database/search engine, ví dụ tenant, role, ACL EXISTS và department scope. Phù hợp khi có thể chứng minh **tương đương** với policy cần thực thi và xử lý chính xác sorting, pagination/count.

Ví dụ SQL biểu diễn một phần policy:

~~~sql
SELECT r.id, r.title, r.classification
FROM reports AS r
WHERE r.tenant_id = $1
  AND r.status = 'active'
  AND (
    r.owner_id = $2
    OR EXISTS (
      SELECT 1
      FROM report_acl AS a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = $2
        AND a.permission = 'report:read'
    )
  )
ORDER BY r.id
LIMIT $3 OFFSET $4;
~~~

**Cảnh báo:** query trên chưa biểu diễn điều kiện clearance, time, posture hay data scope của mọi policy; chỉ được coi là **filter ứng viên** nếu những điều kiện còn lại được enforce trước khi dữ liệu được trả. Nếu paging thực hiện trước authorization, totalCount và trang kết quả có thể rò rỉ hoặc sai. Với SQL RLS, phải test tenant context và quyền của database role thực tế.

### Chiến lược hiệu quả thường là hybrid

1. Dùng **tenant filter** từ principal tin cậy để không đọc data ngoài tenant.
2. Pushdown phần policy có thể biểu diễn chính xác trong query.
3. Batch các thuộc tính còn lại như clearance/relationship snapshot.
4. PDP/PEP kiểm tra từng resource nếu cần và áp nghĩa vụ.
5. Tính count/facets/export từ **phạm vi được phép**, không từ tập nguồn chưa lọc.

Sự khác biệt giữa **filter trước truy vấn** và **lọc sau khi đã lấy data** không chỉ là hiệu năng; nó còn là giới hạn tài sản mà service vô tình đưa vào memory/cache/log và nguy cơ lộ metadata.

## 18. Dữ liệu phân tán, multi-region và đồng bộ quyền

Trong hệ thống nhiều vùng, roles có thể nằm ở authority vùng A, ACL ở database vùng B, còn PDP của một API đặt tại vùng C. Điều này tăng:

- Network latency giữa vùng.
- Khả năng replica lag sau grant/revoke.
- Chi phí đồng bộ epoch/invalidation.
- Khác biệt policy version giữa PDP instances.
- Kịch bản partial outage, khiến một số attribute providers chậm hoặc thiếu dữ liệu.

### Lựa chọn kiến trúc theo mức bảo đảm

| Kiến trúc | Lợi ích | Điều kiện/rủi ro |
| --- | --- | --- |
| Central PDP + central PIP | Một nguồn đánh giá thống nhất | Cross-region latency, availability |
| Regional PDP + synchronized attributes | Latency thấp theo vùng | Cần quản lý lag/version, revoke SLA |
| Local snapshots + short TTL | Nhiều quyết định nhanh | Có stale window nếu không revalidate |
| Central strong-read for high-risk | Freshness cao hơn cho mutation nhạy cảm | Chi phí network và tải authority tăng |
| Policy compilation/query pushdown | Ít round trips | Cần chứng minh tương đương, version và scope |

Không có kiến trúc luôn tốt nhất. Nếu policy yêu cầu **revoke admin permission ngay trước commit**, ưu tiên consistency theo yêu cầu đó thay vì tối ưu p99 bằng eventual-replica read. Với báo cáo tổng hợp ít nhạy cảm, một cửa sổ stale được phê duyệt có thể giúp khả dụng hơn.

### Không chia sẻ cache xuyên tenant một cách mù quáng

Ở vùng B, hai tenant có thể có cùng user ID cục bộ hoặc resource ID. Namespace của cache và thuộc tính phải tính cả tenant, source/realm và resource type; không để một entry PERMIT hoặc group membership của tenant A được dùng như của B.

## 19. Capacity planning và giới hạn fan-out

Attribute lookup tốn không chỉ thời gian mà còn **tổng số thao tác tài nguyên**:

~~~text
requests_per_second × avg_lookups_per_request
   = expected_attribute_lookup_rate
~~~

Giả sử 500 API requests/giây, mỗi request cần trung bình 4 provider calls, sẽ có **2.000 attribute calls/giây** trước khi tính retry/cache. Nếu thêm retry 2 lần cho mọi timeout, tải đỉnh có thể tăng nhanh ngay khi provider vốn đã quá tải.

Những cơ chế cần cân nhắc:

- Batch requests theo tenant/actor/source có giới hạn; tránh một batch quá lớn làm nghẽn queue.
- Pool sizes và connection limits phù hợp cả database lẫn PDP/PIP.
- Retry với backoff/jitter và **global deadline**; không mở vòng lặp retry vô hạn.
- Tách workload high-risk và low-risk khi phù hợp để không bị request ít quan trọng chiếm hết tài nguyên kiểm tra cấp role.
- Rate limiting/tối ưu ở API trước bước I/O đắt, nhưng phải xác minh caller và không dùng limiter thay authorization.
- Theo dõi pool utilization, queue time, timeouts và batch size distribution.
- Kiểm tra trường hợp thiếu thuộc tính không tạo luồng gọi sang rất nhiều provider dự phòng (cascading fallback).

**Không làm “khả dụng” bằng cách bỏ qua phân quyền.** Khi provider bắt buộc quá tải, action được bảo vệ có thể phải trả lỗi an toàn và ghi metric/alert, thay vì chấp nhận role/ACL cũ vô điều kiện.

## 20. Thiết kế benchmark và đo hiệu quả tối ưu

Để so sánh attribute lookup trước và sau tối ưu, cần một **workload đại diện** và các điều kiện kiểm thử rõ ràng.

### Bộ dữ liệu thử nghiệm

Nên dựng dữ liệu tổng hợp nhưng phản ánh sản phẩm:

| Chiều dữ liệu | Bộ mẫu tối thiểu | Lý do |
| --- | --- | --- |
| Tenant size | Nhỏ, vừa, lớn | Index/cache có thể khác theo cardinality |
| Subjects | User một role, nhiều role, nested group | Phát hiện fan-out/hierarchy |
| Resources | Một object, 100 objects, 1.000 objects | Phát hiện N+1/batch limits |
| ACL | Owner, direct grant, inherited grant, no grant | Đo complexity của relationship |
| ABAC | Classification, device posture, assurance, expiry | So sánh thuộc tính tĩnh/động |
| Decisions | PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE | Tránh chỉ benchmark happy path |
| Cache | Cold, warm, high miss, revoke just happened | Đánh giá miss/stale correctness |
| Failure | Timeout, partial provider outage, invalid schema | Đo fail-closed dưới tải |
| Operations | Read, search, bulk, export, grant-role | Mức rủi ro và đường thực thi khác nhau |

Phải có **ít nhất hai tenant, hai user cùng role nhưng ACL khác nhau và nhiều object khác tenant**. Nếu dữ liệu benchmark chỉ có tất cả users được cấp quyền, tối ưu gây cross-user/cross-tenant Permit có thể vẫn trả kết quả tưởng như chính xác.

### Quy trình đo

1. **Chốt security oracle:** Viết tập input và kết quả mong muốn theo policy đã được duyệt, kèm scope và obligations.
2. **Ghi baseline:** Thu thập p50/p95/p99 end-to-end, các span PIP, query count, CPU/memory, lỗi và cache outcome trước tối ưu.
3. **Cố định biến số:** Dùng cùng policy version, dataset, concurrency, request mix, hardware/network và test window nếu có thể.
4. **Warm-up có chủ đích:** Đo riêng cold cache và steady-state warm cache; không gộp rồi tuyên bố hit rate đại diện.
5. **Thay từng cơ chế:** Ví dụ batch ACL trước, sau đó index, tiếp đến selective lookup; không thay mọi thứ rồi không biết cải thiện từ đâu.
6. **Chạy concurrent load:** Quan sát p95/p99 và DB queue time ở nhiều mức concurrency, không chỉ latency của một request.
7. **Kiểm tra security equivalence:** Đối chiếu decision, scope, obligations, phiên bản policy và outcome trước/sau.
8. **Kiểm tra revocation và lỗi:** Thực hiện revoke giữa lúc cache warm, injection timeout, policy update, mixed versions và worker.
9. **Báo cáo trade-off:** Latency và chi phí giảm bao nhiêu, cache memory tăng bao nhiêu, freshness/revoke SLA có còn đạt không.

**Không đưa dữ liệu khách hàng thực vào benchmark** nếu không có cơ sở xử lý và kiểm soát quyền phù hợp. Dữ liệu tổng hợp có phân bố giống thực tế có thể tốt hơn một snapshot production chứa PII.

### Bảng benchmark minh họa

Các con số dưới đây là **giả định để hướng dẫn trình bày**, không phải kết quả đo một hệ thống cụ thể:

| Phiên bản | p50 authz | p95 authz | p99 authz | DB queries/request | Revocation result |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline N+1 | 80 ms | 220 ms | 420 ms | 101 | Đúng theo policy |
| Batch ACL | 32 ms | 85 ms | 150 ms | 4 | Đúng theo policy |
| Batch + projection + safe cache | 18 ms | 50 ms | 105 ms | 2 | Đúng theo policy đã kiểm chứng |
| Cache bỏ kiểm tra revision (không chấp nhận) | 12 ms | 25 ms | 40 ms | 1 | **Stale Permit sau revoke** |

Hàng cuối minh họa một **“tối ưu” không hợp lệ**: đạt latency tốt nhưng làm sai authorization. Không được chọn giải pháp chỉ vì p99 thấp nhất.

## 21. Ma trận kiểm thử Attribute lookup cost và tính đúng phân quyền

Kiểm thử nên bao phủ đồng thời **hiệu năng**, **độ mới dữ liệu**, **tính đúng quyết định** và **enforcement**.

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Một request dùng role ba lần | Request memo giảm lookup trùng, không đổi decision |
| 100 resources có ACL riêng | Batch lookup thay N+1 nhưng từng object vẫn được kiểm tra |
| Hai user cùng role, ACL khác nhau | Không chia sẻ Permit/ACL sai chủ thể |
| Hai tenant có cùng resource ID cục bộ | Không đọc/cache nhầm dữ liệu |
| Query list/search lớn | Tenant/row/field scope đúng trước khi trả count/facets |
| Cache miss | Gọi authority hợp lệ, không tự Permit |
| Cache hit đúng revision | Dùng thuộc tính phù hợp và vẫn enforce obligations |
| Grant mới sau cache ABSENT | Không giữ stale negative vượt SLA |
| Revoke role sau cache warm | Không giữ stale Permit vượt SLA |
| ACL/ownership đổi | Resource revision/ACL revision làm kết quả cũ không hợp lệ |
| Classification đổi sang restricted | Không dùng clearance decision từ trạng thái cũ |
| Device posture đổi từ compliant sang noncompliant | Không giữ Permit từ context cũ |
| Step-up proof hết hạn/đã tiêu thụ | Không cache proof như quyền lâu dài |
| Role store trả ABSENT chính xác | Decision theo policy, không nhầm timeout |
| Role store timeout | UNKNOWN/INDETERMINATE, không thực thi |
| Provider sai schema hoặc tenant | Chặn dữ liệu không tin cậy |
| Multi-source revision mismatch | Không ghép snapshot không hợp lệ thành Permit |
| Parallel provider calls | Giữ dependency và consistency, không fan-out vô hạn |
| Connection pool cạn | Bounded timeout + fail closed, có metric |
| Policy đổi version | Không dùng attribute/decision cache sai version |
| Multi-region replica lag | Hành vi đúng revocation SLA và risk policy |
| High-risk commit sau revoke | Recheck/version CAS chặn nếu invariant yêu cầu |
| Batch trả thiếu item ACL | Không tự xem missing row là grant |
| PEP nhận Permit scope D1 | Không trả D2 hoặc field bị cấm |
| Một provider chậm | Không bỏ lookup bắt buộc để trả Permit |
| Retry/circuit breaker | Không double-consume challenge hoặc gây fail-open |
| Tracing | Đo lookup latency/cache miss mà không log token, secret/PII |

### Ví dụ test batching không làm thay đổi kết quả

~~~typescript
it("batches ACL lookups without broadening a report's scope", async () => {
  await fixture.createTenant("tenant-a");
  await fixture.user("alice", "tenant-a", ["Analyst"]);
  await fixture.createReports([
    { id: "R1", tenantId: "tenant-a", department: "D1" },
    { id: "R2", tenantId: "tenant-a", department: "D2" },
    { id: "R3", tenantId: "tenant-a", department: "D1" }
  ]);
  await fixture.allowReportAcl("alice", "R1", "report:read");
  await fixture.allowReportAcl("alice", "R3", "report:read");
  await fixture.clearCachesAndMetrics();

  const response = await api.as("alice").get("/reports");

  expect(response.status).toBe(200);
  expect(response.body.items.map(
    (item: { id: string }) => item.id
  )).toEqual(["R1", "R3"]);
  expect(response.body.items.some(
    (item: { id: string }) => item.id === "R2"
  )).toBe(false);

  // Assert số lượng batch calls theo kiến trúc thật:
  expect(await fixture.metrics.aclBatchCallsForLastRequest())
    .toBeLessThanOrEqual(2);
});
~~~

Test phải dựa trên **hợp đồng sort/pagination thật**; ví dụ mong R1,R3 theo ID tăng. Nếu API không cam kết order, nên so sánh sets thay vì thứ tự. Việc đo số batch calls không thay thế assertion rằng **R2 không bị trả**.

### Test provider outage và hành vi fail closed

~~~typescript
it("does not turn an unavailable classification into public access", async () => {
  await fixture.report({
    id: "R17",
    tenantId: "tenant-a",
    classification: "restricted"
  });
  await fixture.user("alice", "tenant-a", ["Analyst"]);
  await fixture.failClassificationProvider("TIMEOUT");
  await fixture.clearDecisionCaches();

  const beforeJobs = await fixture.exportJobsFor("alice");
  const response = await api.as("alice").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.exportJobsFor("alice")).toEqual(beforeJobs);
  expect(await fixture.exportFilesFor("alice")).toHaveLength(0);
});
~~~

**Mã test là pseudocode**, fixture/metrics helpers phải được hiện thực theo môi trường. Một hệ thống có thể nhận classification trực tiếp từ business DB thay vì provider riêng; lỗi được inject cần trúng **nguồn thực sự mà PDP dùng**. Tại production gate, nên kiểm tra mã lỗi theo hợp đồng cụ thể, không chỉ kiểm tra 4xx/5xx.

### Test revocation sau cache warm-up

~~~typescript
it("rejects a stale attribute cache after ACL revocation", async () => {
  await fixture.allowReportAcl("alice", "R17", "report:read");
  const warm = await api.as("alice").get("/reports/R17");
  expect(warm.status).toBe(200);

  const revision = await fixture.revokeReportAcl(
    "alice", "R17", "report:read"
  );
  await fixture.awaitAuthorizationRevisionVisible(revision);

  const after = await api.as("alice").get("/reports/R17");
  expect([403, 404]).toContain(after.status);
  expect(await fixture.metrics.stalePermitExecutions()).toBe(0);
});
~~~

**awaitAuthorizationRevisionVisible** cần dùng ack/revision watermark hoặc điều kiện consistency đã cam kết, không phải sleep tùy ý. Nếu policy yêu cầu thu hồi tức thời, test phải chạy thêm các kịch bản cạnh tranh trước commit; việc chờ đến khi invalidation hoàn tất không chứng minh “không có cửa sổ stale”.

### Test dữ liệu thiếu và không thể biết

Nên tách ít nhất ba tình huống:

~~~text
CASE A: ACL provider trả FOUND([report:read]) -> xem xét PERMIT
CASE B: ACL provider trả ABSENT đã xác minh -> không có ACL grant
CASE C: ACL provider timeout -> UNKNOWN, không được giả thành ABSENT
~~~

Điều này bảo vệ cả **tính đúng** lẫn **metrics**. Nếu A/B/C đều bị ép thành mảng rỗng rồi cache, việc điều tra outage sau này gần như không thể biết service thật sự không có quyền hay đang không lấy được dữ liệu.

## 22. Tình huống thực hành: SaaS báo cáo có attribute lookup quá chậm

Một hệ thống SaaS có:

| Thành phần | Dữ liệu giả định |
| --- | --- |
| Tenant A và B | Cách ly mọi dữ liệu theo tenant |
| Alice | Analyst tenant A, có ACL trên một số report và chỉ D1 |
| Bob | Analyst tenant A, khác ACL so với Alice |
| Carol | FinanceExporter tenant A, cần step-up cho report:export |
| Dave | TenantAdmin tenant B, không có quyền trên report A |
| API list reports | Trả 100 items ứng viên trước khi kiểm tra object ACL |
| PIP | Role lookup 8 ms, ACL lookup 12 ms, classification lookup 10 ms |
| Policy | Phụ thuộc tenant, role, object ACL, classification và assurance |
| Cache mới | Đề xuất key chỉ theo role và resource type |

Đội dự án thấy endpoint list reports có p95 cao. Kỹ sư đề nghị “giảm lookup bằng cách bỏ ACL cho role Analyst” hoặc “cache một Permit cho mọi Analyst”. Hãy phân tích:

### Câu hỏi

1. Nếu mỗi report thực hiện một ACL lookup 12 ms **tuần tự**, tổng độ trễ ACL danh nghĩa cho 100 reports là bao nhiêu?
2. Nếu chuyển thành một batch ACL query, có bảo đảm sẽ mất đúng 12 ms không?
3. Vì sao cache theo role=Analyst + resourceType=report có thể làm lộ R17 của Alice cho Bob?
4. Vì sao tenantId phải nằm trong truy vấn và cache key?
5. Nếu report R17 vừa đổi classification thành restricted, cached Permit trước đó có còn an toàn không?
6. Có thể bỏ lookup classification khi role của caller không có report:read không?
7. Nếu provider role trả UNKNOWN do timeout, có được dùng cached Permit của request trước không?
8. Nếu ba lookup role (8 ms), ACL (12 ms), classification (10 ms) độc lập, mức giảm thời gian **lý tưởng** khi chạy song song so với tuần tự là bao nhiêu?
9. API có p95 giảm mạnh sau cache nhưng xuất hiện stale Permit sau revoke. Có thể release không?
10. Khi export qua worker, tại sao tối ưu lookup ở API chưa đủ?
11. Những metric nào chứng minh tối ưu có hiệu quả ngoài latency trung bình?
12. Hãy đề xuất lộ trình tối ưu giữ đúng RBAC/ABAC/tenant/object authorization.

### Gợi ý đáp án

1. **100 × 12 ms = 1.200 ms** cho phần lookup ACL tuần tự, chưa tính role/classification, query business hay overhead.
2. **Không.** Batch có latency riêng phụ thuộc số ID, index, payload, tải và connection pool; lợi ích là giảm round trips và tránh N+1, phải benchmark.
3. **ACL theo người/đối tượng**. Cùng role Analyst không chứng minh có quyền trên mọi report; cache không phân biệt subject/resource cụ thể gây cross-user bypass.
4. Tenant là ranh giới truy cập. Thiếu nó có thể dẫn tới cross-tenant query, collision cache hoặc rò rỉ count/metadata.
5. Không nếu policy mới yêu cầu clearance cao hơn; phải có resource/classification revision hoặc cache invalidation/fresh check thích hợp.
6. **Có thể**, nếu semantics policy cho phép kết luận DENY từ action gate đáng tin mà không cần xét rule khác; không được bỏ một mandatory deny/obligation có ảnh hưởng.
7. **Không mặc định.** UNKNOWN là không đủ dữ liệu; chỉ stale fallback nếu có policy chấp nhận rủi ro rõ ràng, không dùng làm Permit cho high-risk.
8. Tuần tự **30 ms**, song song lý tưởng **12 ms**, tiết kiệm **18 ms** ở request minh họa; thực tế có overhead và tail latency.
9. **Không**, nếu revocation SLA bị vi phạm. Tối ưu latency phải đi kèm bằng chứng bảo toàn authorization semantics.
10. Worker có thể dùng quyền hạ tầng rộng và bỏ initiating actor/data scope; phải giữ phạm vi và revalidate theo policy.
11. p50/p95/p99, DB queries/request, calls/provider, cache hit/miss, error/timeout, INDETERMINATE, consistency lag, memory và source load.
12. Đo baseline → xác định N+1 → batch ACL → projection/index/query pushdown → giới hạn fan-out/parallel đúng dependency → memo/caching có version → test quyền/revoke/failure → rollout có monitoring.

## 23. Những anti-pattern về Attribute lookup cost

### 23.1. “Không lấy được thuộc tính thì cho qua”

Lỗi provider làm code trả Permit để giữ availability. Đây là **fail-open authorization bypass**, không phải tối ưu. Cần UNKNOWN/INDETERMINATE và PEP dừng hành động được bảo vệ.

### 23.2. Cache một response theo role chung

Đổi quyết định **per subject/resource/tenant/context** thành quyền chung cho role Analyst. BOLA và cross-tenant có thể xảy ra. Cần key đúng dependency hoặc cache thuộc tính/decision với phạm vi tương thích được chứng minh.

### 23.3. Dùng một TTL dài cho mọi loại thuộc tính

Role và classification có thể ít đổi, nhưng step-up grant hoặc device posture rất động. TTL phải theo attribute type, risk, expiry và revocation SLA; high-risk action có thể phải bypass cache.

### 23.4. Parallel hóa mọi lookup không xét dependency

Gọi ACL với resource ID từ client trước khi xác minh tenant. Vừa tốn truy vấn, vừa có thể tạo lộ metadata hoặc consistency mismatch. Chỉ parallel các lookup **độc lập và đúng trust boundary**.

### 23.5. Tải mọi group và mọi ACL cho mọi action

PIP đọc cả dữ liệu không dùng tới, tăng CPU/network/PII exposure. Dùng policy dependency map, selector và projection.

### 23.6. Batching mà bỏ scope từng item

Batch query nhanh nhưng PDP/PEP cho tất cả resources cùng một Permit. Batching chỉ tối ưu I/O, **không thay đổi quyền trên từng object**.

### 23.7. Query toàn tenant rồi lọc trong frontend

Lộ dữ liệu vào response, cache, count hoặc search index. Đẩy tenant/ACL/data scope vào query nơi phù hợp; kiểm tra tính tương đương với policy.

### 23.8. Đánh giá hiệu năng chỉ bằng cache hit rate

Hit rate cao có thể đồng nghĩa dùng Permit đã thu hồi. Cần đo freshness/revoke lag, policy correctness, effective scope và fault injection.

### 23.9. Nhầm ABSENT với UNKNOWN

Không có grant được xác minh khác với không đọc được grant vì timeout. PIP contract phải có status và reason rõ.

### 23.10. Tăng retry để “giảm lỗi”

Provider quá tải càng nghẽn vì retry không giới hạn. Dùng bounded deadline, backoff, circuit breaker/bulkhead và không tạo default Permit.

### 23.11. Dùng read replica làm nguồn “hiện hành” tuyệt đối

Replica lag sau revoke vẫn trả entitlements cũ. Xác định consistency và risk; high-risk commit cần nguồn kiểm tra đủ mạnh.

### 23.12. Dùng request memo xuyên transaction rủi ro cao

User bị revoke giữa check và commit nhưng request memo vẫn chứa role cũ. Revalidate/version CAS/lock tại commit khi policy yêu cầu.

### 23.13. Bỏ audit để giảm latency

Với admin action hoặc export cần audit bắt buộc, bỏ audit tạo khoảng trống điều tra. Có thể dùng transactional outbox hoặc ingestion bất đồng bộ theo hợp đồng, nhưng không đánh dấu COMMITTED khi điều kiện durability chưa đạt.

### 23.14. So sánh benchmark không tương đồng

Đo baseline cold cache với bản mới warm cache, thay đổi dataset/concurrency cùng lúc rồi kết luận cải thiện. Phải trình bày phương pháp và giữ security oracle cố định.

## 24. Checklist triển khai tối ưu lookup an toàn

- [ ] Có danh mục các attribute sources, người sở hữu, loại dữ liệu, quyền đọc và contract consistency.
- [ ] Phân biệt chi phí PIP lookup, PDP evaluation và PEP enforcement; trace từng bước.
- [ ] Đo p50/p95/p99 end-to-end, p95/p99 providers, query count, fan-out, memory, payload và errors.
- [ ] Có các mẫu workload theo tenant size, nhiều object, roles, ACL, ABAC, cache cold/warm và failure.
- [ ] Xác định policy dependency trước khi tối ưu; không bỏ attribute bắt buộc chỉ vì chậm.
- [ ] Dùng trusted principal/tenant/resource context; không tin các thuộc tính role/MFA/risk do client tự khai.
- [ ] Phân biệt FOUND, ABSENT được xác minh và UNKNOWN trong hợp đồng PIP.
- [ ] Thiết kế query projection, index và batch theo actor/action/tenant/resource; tránh N+1.
- [ ] Cân nhắc query-level predicate pushdown nhưng vẫn giữ đầy đủ object/row/field scope và obligations.
- [ ] Parallel lookup chỉ với dependency độc lập, snapshot tương thích và bounded concurrency/deadline.
- [ ] Request memoization không chia sẻ nhầm chủ thể, tenant hoặc revision và không thay commit-time recheck.
- [ ] Distributed cache có namespace, key đầy đủ, provenance, TTL và invalidation/version theo SLA.
- [ ] Thu hồi role/ACL, đổi policy/classification hoặc hết hạn grant không để Permit cũ vượt hạn.
- [ ] Cache miss/provider timeout/inconsistent schema không tạo đường fail-open.
- [ ] Mọi action nhạy cảm vẫn kiểm tra step-up, approval, authorization freshness, idempotency và audit.
- [ ] Worker, bulk, GraphQL, search và export không bỏ tenant/scope khi tối ưu lookup.
- [ ] Có integration tests cho cross-user/cross-tenant, data scope, stale Permit, UNKNOWN và multi-instance.
- [ ] Benchmark sau tối ưu giữ security oracle, đo dưới tải và ghi lại trade-off consistency/latency.
- [ ] Có monitor về revocation lag, PDP/PIP timeout, fallback, cache version mismatch và authorization anomalies.
- [ ] Tối ưu được review theo mức rủi ro; không publish nếu regression security invariant hoặc revoke SLA.

**Ghi nhớ:** **Attribute lookup cost** là chi phí để PDP có đủ **thuộc tính đáng tin và đủ mới** cho quyết định theo subject, action, resource và context. Hiệu năng có thể tăng nhờ **lookup chọn lọc, projection, batching, query pushdown, memoization, parallelism và cache có kiểm soát**, nhưng mọi tối ưu phải giữ nguyên **RBAC/ABAC, ACL, tenant isolation, data scope, obligations, fail closed và revocation semantics**. Đo p95/p99 cùng với tính đúng phân quyền; quyết định nhanh nhưng dùng thuộc tính sai hoặc lỗi thời không phải là một thành công.
