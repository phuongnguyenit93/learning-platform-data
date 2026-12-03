# Tenant Isolation: Cô lập tenant trong thiết kế hệ thống đa khách hàng

Một nền tảng SaaS có thể phục vụ hàng trăm tổ chức trên cùng một ứng dụng. Việc **chia sẻ hạ tầng** giúp giảm chi phí và đơn giản hóa vận hành, nhưng cũng tạo ra rủi ro đặc biệt: một lỗi truy vấn, một job nền, một khóa cache hoặc một quyền quản trị quá rộng có thể khiến **dữ liệu hay hành động của tenant A ảnh hưởng tới tenant B**. Nếu mỗi tenant là một phạm vi tin cậy khác nhau, sự cố vượt qua phạm vi đó được gọi là **cross-tenant access** hoặc **cross-tenant impact**.

**Tenant isolation (cô lập tenant)** là việc thiết kế và thực thi các ranh giới ngăn một tenant **đọc, sửa, xóa, suy ra dữ liệu hoặc sử dụng tài nguyên** của tenant khác ngoài những trường hợp chia sẻ được cấp quyền rõ ràng. Cô lập không chỉ nằm ở truy vấn database; nó phải được áp dụng với **danh tính, API, tác vụ bất đồng bộ, cache, object storage, tìm kiếm, log, backup, giới hạn tài nguyên và đường vận hành**.

Trong chương **Compartmentalization (phân khoang, phân vùng bảo vệ)** của module **Secure Design Principles**, tenant isolation là một ví dụ điển hình của việc chia hệ thống thành các **security compartments** để hạn chế blast radius (phạm vi ảnh hưởng) khi một thành phần, tài khoản hoặc tenant bị xâm nhập. Bài học gắn với **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, xác định ranh giới tin cậy, giảm attack surface và đánh giá quyết định kiến trúc **trước triển khai**.

**Mục tiêu học tập:** giải thích được tenant và các mức cô lập; xác định nguồn tenant context đáng tin; so sánh mô hình pooled, bridge, silo; xây dựng bất biến ngăn cross-tenant access; thiết kế bảo vệ xuyên suốt API–DB–cache–worker–storage; kiểm thử quyền và tài nguyên hiệu dụng; đồng thời biết khi nào cần chấp nhận chi phí của cô lập vật lý mạnh hơn.

## 1. Tenant là gì, và cô lập tenant khác phân quyền trong một tenant như thế nào?

**Tenant** thường là một tổ chức, khách hàng doanh nghiệp, không gian làm việc hoặc đơn vị được hệ thống cấp **ranh giới dữ liệu và chính sách riêng**. Tùy sản phẩm, một tổ chức có thể có nhiều workspace, nhiều dự án và người dùng thuộc nhiều tenant.

Ví dụ nền tảng quản lý hợp đồng:

- Tenant **Acme** có các hợp đồng, thành viên, cấu hình SSO và quy trình phê duyệt riêng.
- Tenant **Beta** dùng cùng ứng dụng SaaS nhưng không được đọc hợp đồng của Acme.
- Người dùng **Mai** có thể là người xem trong Acme và là người phê duyệt trong Beta. Quyền của Mai phải được đánh giá **theo ngữ cảnh tenant đang hoạt động**, không theo một cờ `isAdmin` toàn cục.
- Nhân viên hỗ trợ của nhà cung cấp có thể cần truy cập có điều kiện, nhưng đó là **vai trò liên tenant đặc biệt được cấp quyền, giới hạn và kiểm toán**, không mặc định thuộc mọi tenant.

Cần phân biệt:

| Kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Chủ thể đã được xác minh là ai? | Người dùng đăng nhập hợp lệ qua SSO |
| **Tenant membership** | Chủ thể thuộc hoặc được ủy quyền vào tenant nào? | Mai là thành viên Acme và Beta |
| **Intra-tenant authorization** | Trong tenant đó, họ được làm hành động gì? | Mai chỉ có `contract.read` ở Acme |
| **Tenant isolation** | Việc sử dụng tài nguyên có bị giới hạn đúng tenant không? | Query/hàng đợi/kho tệp của Acme không đọc dữ liệu Beta |
| **Resource isolation** | Một tenant có thể cạn tài nguyên của tenant khác không? | Job import lớn không làm nghẽn mọi worker |

**Điểm dễ nhầm:** lọc `tenant_id` chưa đủ để cấp quyền nghiệp vụ. Một thành viên Acme không vì thế được phép xem **mọi** hợp đồng Acme; có thể còn yêu cầu role, owner, nhãn bảo mật hoặc trạng thái phê duyệt. Ngược lại, có đủ role `editor` của Acme không cho phép sửa hợp đồng của Beta.

## 2. Các bất biến bảo mật phải đúng

Trước khi chọn database hoặc Kubernetes, hãy viết những **security invariants** (bất biến bảo mật) cho tenant.

> **TI-01 — Confidentiality:** Không có request hoặc tác vụ hợp lệ từ tenant A được trả về nội dung, bản sao, metadata nhạy cảm hoặc kết quả suy luận từ tenant B khi chưa có quyền chia sẻ được xác minh.

> **TI-02 — Integrity:** Không actor thuộc A được tạo, sửa, xóa hay thay trạng thái tài nguyên B thông qua API, job, import, webhook, script hoặc đường quản trị thông thường.

> **TI-03 — Tenant binding:** Tenant context dùng cho authorization và truy cập dữ liệu phải xuất phát từ **danh tính/quan hệ membership đã xác minh** và lựa chọn tenant đã được kiểm tra, không phải chỉ từ `tenantId` do client gửi.

> **TI-04 — Async consistency:** Tác vụ nền phải giữ đúng tenant, action, resource và điều kiện thực thi, kể cả sau retry, chuyển queue, thay quyền hay thay trạng thái tài nguyên.

> **TI-05 — Shared infrastructure:** Tài nguyên dùng chung cần giới hạn mức ảnh hưởng của tenant có hành vi bất thường hoặc bị xâm nhập; ít nhất phải có quota và cơ chế cô lập phù hợp mức rủi ro.

> **TI-06 — Failure behavior:** Không xác định được tenant, quyền hoặc tình trạng chính sách thì **không thay bằng quyền toàn cục, tenant mặc định hoặc truy vấn bỏ filter**.

> **TI-07 — Privileged operations:** Hành động hỗ trợ, vận hành và migration có thể vượt ranh giới tenant chỉ theo **luồng được ủy quyền rõ ràng**, có giới hạn quyền, trách nhiệm và bằng chứng.

Các bất biến này có thể được sửa cho từng sản phẩm. Ví dụ có sản phẩm hỗ trợ **chia sẻ tài liệu có kiểm soát giữa tenant**; khi đó cần mô tả đối tượng chia sẻ, người cấp quyền, người nhận, thời hạn và cơ chế thu hồi. Không được lấy một trường hợp chia sẻ hợp pháp để ngầm cho phép mọi truy cập liên tenant.

## 3. Ranh giới tin cậy: tenant context phải đi từ đâu?

Một HTTP request có thể chứa:

```http
GET /api/tenants/acme/contracts/CT-42
Authorization: Bearer <token>
X-Tenant-Id: beta
```

Header `X-Tenant-Id`, path `acme` và token đều là **dữ liệu cần xác minh**, không phải ba “nguồn sự thật” ngang nhau. Token phải được kiểm tra chữ ký/cơ chế xác thực, issuer, audience, thời hạn và các điều kiện cần thiết. Kể cả khi token chứa danh sách tenant, hệ thống vẫn cần kiểm chứng quan hệ membership và quy tắc chọn tenant theo chính sách hiện hành.

Một luồng chuẩn có thể diễn giải:

```mermaid
flowchart TD
    C["Client: request / tenant selector"] --> G["API boundary"]
    G --> I["Xác minh danh tính và phiên"]
    I --> M["Kiểm tra membership / tenant đang chọn"]
    M --> P["Authorization: actor + action + resource + tenant"]
    P -->|"Permit"| S["Service dùng scoped tenant context"]
    P -->|"Deny / không xác minh"| D["Từ chối, không có side effect"]
    S --> DB[("DB: tenant restriction")]
    S --> Q["Job có scope"]
    S --> CACHE[("Cache tenant-aware")]
    Q --> W["Worker xác minh scope và trạng thái"]
    W --> OBJ[("Private object storage")]
```

**Ranh giới phải kiểm tra:** browser → API, API → nguồn danh tính/membership, API → DB, API → queue, queue → worker, worker → object storage và đường kết quả từ hệ thống quay lại người dùng. Cả một phần dữ liệu đã lưu trong DB cũng không nên được coi là thuộc đúng tenant nếu nó có thể được ghi từ một đường thiếu kiểm chứng.

### Active tenant của người dùng thuộc nhiều tenant

Người dùng Mai được phép vào cả Acme và Beta. API có thể nhận một **tenant selector** từ path hoặc request, nhưng chỉ nên chuyển thành `VerifiedTenantContext` sau khi:

1. Xác thực được Mai bằng phiên/token hợp lệ.
2. Xác định Acme/Beta là một tenant có tồn tại và đang ở trạng thái cho phép.
3. Kiểm tra membership của Mai trong tenant đang chọn, loại role và phạm vi được cấp.
4. Kiểm tra quyền **theo tài nguyên và hành động**, không dựa riêng vào membership.
5. Gắn tenant vào ngữ cảnh backend có vòng đời rõ; không dùng biến global mutable chia sẻ giữa request.

Đây là mô hình hỗ trợ cả hai tenant **không phải** hành vi cross-tenant trái phép: vấn đề là thao tác phải luôn được gắn với **tenant được chọn và được kiểm chứng đúng**, và không lẫn scope giữa các request.

## 4. Compartmentalization: các mức cô lập có thể lựa chọn

Tenant isolation là **một phổ thiết kế**, không có duy nhất phương án “mỗi tenant một máy chủ”:

| Mô hình | Mô tả | Ưu điểm | Chi phí/rủi ro cần cân nhắc |
| --- | --- | --- | --- |
| **Pooled** | Nhiều tenant dùng chung app, database/tables, cache hoặc worker; phân tách theo logic và policy | Hiệu suất sử dụng hạ tầng tốt, dễ onboarding quy mô lớn | Phụ thuộc mạnh vào query scope, RLS, cache keys, IAM, quota và review mọi đường |
| **Bridge / hybrid** | Một số thành phần dùng chung, một số tài nguyên tách tenant (schema, DB, key, queue hoặc worker riêng) | Cân bằng chi phí và nhu cầu cô lập | Nhiều loại ranh giới khác nhau; provisioning, migration và phân quyền phức tạp |
| **Silo** | Tenant có stack hoặc tập tài nguyên chuyên biệt ở mức quy định (DB, service/cluster/account, v.v.) | Giảm chia sẻ tài nguyên và nhiều đường ảnh hưởng trực tiếp | Chi phí triển khai/vận hành cao; control plane/nhân sự/CI/CD chung vẫn có thể là đường tác động liên tenant |

**Không gọi một kiến trúc là “cô lập tuyệt đối”** chỉ vì database hay cluster riêng. Nếu pipeline, tài khoản vận hành, dịch vụ identity, KMS hoặc control plane có quyền trên tất cả tenant, một lỗi ở tầng chung vẫn ảnh hưởng nhiều khoang.

### Mức cô lập theo từng lớp

| Lớp | Lựa chọn thường gặp | Điểm cần xác minh |
| --- | --- | --- |
| Compute | Shared process, container riêng, node pool hoặc cluster riêng | Quyền tiến trình, cách ly memory/CPU, đường network, quyền node |
| Database | Shared tables + tenant key/RLS, schema riêng, DB riêng | Quyền DB, transaction context, backup, migration, cross-tenant joins |
| Object storage | Shared bucket theo prefix, bucket riêng, account riêng | IAM/bucket policy, object key, URL ký, quyền list, lifecycle |
| Messaging | Shared queue theo job scope, queue riêng | Producer/consumer quyền gì; DLQ/retry; message chứa tenant được kiểm chứng |
| Cache/search | Namespaced keys/index, instance riêng | Trộn key, cache invalidation, filter trước aggregation, ACL thực tế |
| Secrets/keys | Secret namespace, KMS key riêng nếu cần | Principal nào có quyền decrypt, rotate hoặc grant? |
| Networking | Network policies, tenant subnet/VPC nếu cần | East–west traffic, DNS, egress, service discovery |
| Operation | Control plane chung, role đặc quyền tách biệt | Break-glass, support access, provisioning, CI/CD, audit |

**Nguyên tắc ra quyết định:** chọn mức cô lập theo dữ liệu nhạy cảm, mức độ đối kháng giữa tenant, yêu cầu pháp lý/hợp đồng, hậu quả khi bị chiếm quyền, số tenant, chi phí và khả năng vận hành. Phân khoang mạnh hơn thường giảm một số đường ảnh hưởng nhưng **không thay thế kiểm tra authorization và phòng vệ các thành phần dùng chung**.

## 5. Ngăn truy cập chéo tenant ở API và tầng nghiệp vụ

Hãy xét một SaaS hợp đồng có endpoint `GET /contracts/{id}`. Một mẫu code nguy hiểm:

```ts
// SAI: chỉ có phiên đăng nhập, không ràng buộc đối tượng với tenant.
async function getContractUnsafe(request: Request, id: string) {
  await requireLoggedIn(request);
  return database.contracts.findById(id);
}
```

Nếu ID có thể đoán hoặc biết qua nguồn khác, người dùng tenant A có thể đọc hợp đồng B. Đây là **Broken Object Level Authorization (BOLA/IDOR)**. Việc ID được sinh bằng UUID ngẫu nhiên chỉ làm khó đoán, không tự thay thế quyền truy cập.

### Thiết kế với tenant context đã được xác minh

```ts
type VerifiedTenantContext = {
  principalId: string;
  tenantId: string;
  membershipVersion: number;
};

type AccessDecision = "PERMIT" | "DENY" | "INDETERMINATE";

// Mã giả TypeScript. Các hàm hỗ trợ phải là dịch vụ/backend đáng tin.
async function getContract(request: Request, contractId: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  const requestedTenant = parseTenantSelector(request);
  const ctx: VerifiedTenantContext | null =
    await membership.resolveVerifiedContext(principal, requestedTenant);

  if (!ctx) return response(403, { code: "TENANT_NOT_ALLOWED" });

  // Query đã ràng buộc tenant: ID hợp lệ của B sẽ không khớp trong A.
  const contract = await contracts.findByIdWithinTenant({
    id: contractId,
    tenantId: ctx.tenantId
  });
  if (!contract) return response(404, { code: "NOT_FOUND" });

  let decision: AccessDecision;
  try {
    decision = await policy.evaluate({
      actorId: ctx.principalId,
      tenantId: ctx.tenantId,
      action: "contract.read",
      resourceId: contract.id,
      resourceStatus: contract.status
    });
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  return response(200, projectAllowedContractFields(ctx, contract));
}
```

**Điều cần kiểm chứng ngoài mã giả:**

- `resolveVerifiedContext` thực sự kiểm tra session và membership còn hiệu lực; không tin header/body `tenantId` mà chưa xác minh.
- `findByIdWithinTenant` thực sự ràng buộc tenant tại DB, kể cả khi được gọi từ nhiều controller.
- `contract.read` không tự cho phép `contract.export`, `contract.update` hay truy cập bản đính kèm nhạy cảm.
- Dữ liệu trả về có **field-level authorization** khi cần; không serialize toàn bộ model nội bộ.
- Endpoint tìm kiếm, đếm tổng, autocomplete và metadata cũng bị giới hạn; không chỉ đường `GET /{id}`.
- Đối với user đa tenant, `ctx` không bị rò sang request đồng thời khác qua global mutable state.

Nếu cần hỗ trợ super-admin hoặc support, hãy triển khai **policy riêng** cho quyền liên tenant với lý do, phạm vi và kiểm toán. Đừng đơn giản hóa thành `if (isSupport) skipTenantFilter` trong helper dùng chung.

## 6. Tenant isolation tại database: ứng dụng, RLS và quyền hiệu dụng

### 6.1. Giới hạn tenant trong truy vấn

Một truy vấn scoped kiểu:

```sql
SELECT id, title, status
FROM contracts
WHERE tenant_id = $1
  AND id = $2;
```

đơn giản, rõ ràng và cần được áp dụng nhất quán. Tuy nhiên, nếu một truy vấn mới quên `WHERE tenant_id = ...`, có thể lộ dữ liệu. Vì vậy, với dữ liệu nhiều tenant cùng bảng, có thể bổ sung **Row-Level Security (RLS)** hoặc một cơ chế giới hạn truy cập độc lập khác, phù hợp mô hình quyền và công nghệ đang dùng.

**Không nên tự xây câu lệnh SQL bằng phép nối chuỗi** lấy từ request. Sử dụng parameter binding, giới hạn quyền DB và cơ chế quản lý tenant context để chống SQL injection và sai khác diễn giải dữ liệu.

### 6.2. Ví dụ PostgreSQL RLS minh họa

```sql
-- Đây là ví dụ học thuật, KHÔNG phải cấu hình production hoàn chỉnh.
CREATE TABLE contracts (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

ALTER TABLE contracts ENABLE ROW LEVEL SECURITY;
ALTER TABLE contracts FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_select ON contracts
  FOR SELECT
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY tenant_insert ON contracts
  FOR INSERT
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY tenant_update ON contracts
  FOR UPDATE
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY tenant_delete ON contracts
  FOR DELETE
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

**Giải thích:**

- `USING` xác định hàng nào có thể được chọn/ảnh hưởng bởi lệnh tương ứng.
- `WITH CHECK` giới hạn hàng mới hoặc kết quả cập nhật để không chuyển dữ liệu sang tenant khác ngoài ý muốn.
- `current_setting(..., true)` lấy tenant context của kết nối; nếu context không có thì chính sách trên không khớp tenant thông thường. Nếu context chứa UUID không hợp lệ, ép kiểu có thể báo lỗi; lỗi phải được xử lý an toàn, không được fallback truy vấn toàn bảng.
- `ENABLE/FORCE ROW LEVEL SECURITY` giúp mở rộng đối tượng áp dụng trong một số trường hợp, nhưng **không cưỡng chế được mọi role đặc quyền**.

### 6.3. Những giới hạn nghiêm trọng của ví dụ RLS

**Không bao giờ xem một biến session `app.tenant_id` tự nó là nguồn tenant đáng tin.** Nếu role DB có thể chạy SQL tùy ý (chẳng hạn do SQL injection) và gọi `set_config` hoặc `SET` để đổi tenant context, hàng rào dựa vào biến tùy chỉnh **có thể bị vượt**. Ví dụ chỉ hợp lý với threat model trong đó ứng dụng đặt context từ phiên đã xác minh, các truy vấn là những thao tác đã được hạn chế và kênh thực thi SQL tùy ý được ngăn chặn. Với threat model khắt khe hơn, cần cơ chế xác thực danh tính tại DB/role đáng tin hoặc tách quyền/tài nguyên mạnh hơn.

Ngoài ra:

- PostgreSQL superuser và role có thuộc tính `BYPASSRLS` có thể bỏ qua RLS. `FORCE ROW LEVEL SECURITY` không biến superuser thành role runtime hạn chế.
- **Table owner** có thể có khả năng quản trị/bỏ chính sách; không dùng cùng credential cho quản trị schema và ứng dụng.
- Runtime nên có **GRANT cần thiết**; RLS không tự cấp quyền SQL và không tự kiểm tra điều kiện nghiệp vụ như hạn mức phê duyệt.
- Với connection pooling, tenant context phải được đặt và xóa đúng **vòng đời transaction/kết nối**, tránh lây context giữa hai request. Với transaction pooling, thiết kế dùng `SET LOCAL` hoặc `set_config(..., true)` trong **cùng transaction** khi phù hợp, chứ không giả định trạng thái session sống qua mọi kết nối.
- Việc thực hiện `UPDATE`, `DELETE`, view, function, security definer và migration cần được kiểm tra theo privilege và chính sách RLS cụ thể. Cấu hình policy chỉ cho đọc **không đủ** khi hệ thống còn ghi.
- Backup, replica, ETL, BI và các đường kết nối DB khác có thể chạy bằng danh tính quyền cao; cần thiết kế chính sách khai thác dữ liệu riêng, không suy rằng chúng tự được RLS bảo vệ.

### 6.4. Tenant context trong transaction

```ts
// Mã giả sử dụng transaction manager và parameter binding.
async function listContracts(ctx: VerifiedTenantContext) {
  return db.transaction(async (tx) => {
    // Đặt tenant đã xác minh trong cùng transaction.
    await tx.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [ctx.tenantId]
    );

    // SQL vẫn nên scope theo tenant khi có thể để dễ review.
    return tx.query(
      "SELECT id, title FROM contracts WHERE tenant_id = $1",
      [ctx.tenantId]
    );
  });
}
```

Tất cả truy vấn dùng RLS trong ví dụ phải chạy trên **cùng transaction/backend connection**; transaction manager thực tế cần được kiểm chứng. Context phải có nguồn tin cậy, không được tự đặt từ header chưa xác thực. Nếu SQL tùy ý chạy được với credential đó, context này **không đủ để ngăn một actor có toàn quyền trên kết nối DB đổi tenant**. Phân khoang theo tenant phải được đánh giá trên **mức đặc quyền thực sự của cả ứng dụng và database**, không chỉ một đoạn SQL.

### 6.5. Ràng buộc khóa và dữ liệu tham chiếu

Khi dùng một bảng chung, cần tránh unique key hoặc foreign key khiến dữ liệu tenant A liên kết nhầm tenant B. Ví dụ cặp khóa `(tenant_id, id)` và foreign key composite có thể bảo vệ tính nhất quán tenant trên quan hệ nghiệp vụ:

```sql
-- Ví dụ minh họa khóa tham chiếu cùng tenant.
CREATE TABLE contract_comments (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  contract_id uuid NOT NULL,
  body text NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, contract_id)
    REFERENCES contracts(tenant_id, id)
);
```

Điều này giúp chống **liên kết dữ liệu sai tenant tại tầng toàn vẹn** nhưng không thay thế authorization trên từng hành động. Khi tenant A không được xem comment X của A vì nhãn bảo mật, foreign key vẫn hoàn toàn hợp lệ nhưng quyền đọc vẫn phải bị chặn.

## 7. Cache, session và feature flag: nguy cơ rò rỉ giữa các request

Cache là một trong những đường cross-tenant leakage dễ bị bỏ qua vì mã xử lý có thể không truy vấn DB trực tiếp. Một khóa cache kiểu `contract:42` hoặc `permissions:user-123` có thể đưa dữ liệu của tenant A cho tenant B khi ID trùng, hoặc quyền của người dùng ở một tenant bị tái sử dụng sai cho tenant khác.

### 7.1. Khóa cache phải bao hàm phạm vi bảo mật

```ts
// SAI: cùng id nhưng ở tenant khác có thể lấy nhầm bản ghi.
function unsafeKey(contractId: string) {
  return `contract:${contractId}`;
}

// TỐT HƠN: key gắn tenant + loại tài nguyên + id.
function scopedKey(tenantId: string, contractId: string) {
  return `tenant:${tenantId}:contract:${contractId}`;
}
```

**Nhưng namespace trong key chỉ là quy ước đặt tên**, không phải cơ chế thực thi quyền nếu actor có thể tự đọc tùy ý mọi key. Cần giới hạn quyền client cache ở lớp dịch vụ, bảo vệ endpoint cache/Redis, giới hạn truy vấn và sử dụng dữ liệu cache **chỉ sau khi xác minh tenant và quyền nghiệp vụ cần thiết**.

Các điểm thường bị bỏ sót:

- Cache quyền phải gắn **actor + tenant + action + resource + context** và phiên bản chính sách khi cần; một cờ `user.isAdmin` không đủ cho người dùng nhiều tenant.
- Kết quả tìm kiếm có phân trang, tổng số bản ghi, thống kê và danh sách gợi ý cũng cần tenant scope.
- CDN cache key và header cache không được chia sẻ phản hồi riêng tư giữa người dùng; nội dung nhạy cảm cần chính sách cache tương ứng.
- Feature flag đặt cho tenant A không được âm thầm áp dụng sang B nếu hệ thống dùng giá trị mặc định hay cache sai.
- Session hoặc request-local context không nên được đặt trong **biến global mutable** của tiến trình server; hai request đồng thời có thể làm rò ngữ cảnh.
- Khi membership bị thu hồi, phải xác định TTL/invalidation cache và điều kiện kiểm tra lại đối với dữ liệu nhạy cảm.

### 7.2. Một ví dụ lỗi ở permission cache

Người dùng Mai là admin của tenant A nhưng chỉ là viewer của tenant B. Nếu cache key là `permission:Mai` và giá trị là `admin`, khi Mai chuyển sang B, API có thể dùng cờ admin vừa lưu cho A. Đây là **cross-tenant privilege confusion**.

Cách sửa không chỉ là thêm `tenantId` vào khóa; cần giữ **role theo tenant**, action/resource cụ thể, thời hạn và các thuộc tính quyết định quyền khác. Đường API tải file, worker và tài khoản dịch vụ phải áp dụng cùng nguyên tắc.

## 8. Queue, worker, scheduler và luồng tác vụ bất đồng bộ

Một tác vụ nền có thể chạy lâu sau khi request kết thúc, trên một máy khác, sử dụng credential khác. Nếu worker chỉ thấy `{"contractId":"CT-42","tenantId":"B"}` và tin đây là quyết định đã được phê duyệt, tenant A có thể cố tạo tác vụ ảnh hưởng B thông qua queue hoặc một dịch vụ trung gian.

### 8.1. Thiết kế job có tenant binding đáng tin

Một mô hình job có thể chứa:

```json
{
  "jobId": "job-7e9",
  "requestedBy": "user-219",
  "tenantId": "tenant-acme",
  "action": "contract.export",
  "resourceId": "contract-42",
  "expectedVersion": 8,
  "status": "PENDING"
}
```

JSON trên là **hình thức dữ liệu**, không tự chứng minh nội dung có thể tin. Worker nên:

1. Chỉ xử lý job đến từ **nguồn phát hành được kiểm soát**, hoặc lấy job từ kho trạng thái đáng tin qua ID.
2. Kiểm tra tenant, action, resource, trạng thái, phiên bản và cách quyết định quyền có hiệu lực ở thời điểm thực thi.
3. Truy vấn và ghi dữ liệu với scope tenant đã xác minh, không dùng quyền đọc tất cả tenant chỉ vì worker là hệ thống.
4. Bảo vệ các chuyển trạng thái `PENDING → RUNNING → READY/FAILED` bằng điều kiện nguyên tử/idempotency.
5. Kiểm tra quyền khi trả hoặc tải kết quả; không coi biết `jobId` là quyền.
6. Xác định retry, timeout, dead-letter queue (DLQ), cleanup và hủy job theo phạm vi tenant.

### 8.2. Worker dùng chung hay worker riêng?

| Phương án | Cô lập | Điểm cần kiểm tra |
| --- | --- | --- |
| **Worker dùng chung nhiều tenant** | Tách bằng context, quyền dữ liệu, quota, job ownership và giới hạn tác vụ | Có lây tenant context giữa job không? Một job lớn có chặn tenant khác không? |
| **Queue riêng theo tenant, worker chung** | Giảm trộn luồng dữ liệu đầu vào, hỗ trợ quản lý backpressure | Worker vẫn có credential toàn cục? Ai có quyền publish nhiều queue? |
| **Worker/queue riêng theo tenant** | Ranh giới compute tốt hơn, dễ gắn quyền per-tenant | Control plane/điều phối chung vẫn có quyền can thiệp? Chi phí và cấp phát ra sao? |
| **Stack chuyên biệt theo tenant** | Thu hẹp nhiều đường ảnh hưởng qua compute/storage | Có secret hoặc mạng/shared admin role cho phép truy cập chéo không? |

**Một worker riêng không tự ngăn cross-tenant access** nếu vẫn dùng cùng DB superuser. Ngược lại, worker dùng chung có thể đạt mức cô lập logic hợp lý ở một threat model xác định nếu nguồn job, quyền dữ liệu, luồng state và quota được thực thi đúng.

### 8.3. Mã giả xử lý job không vượt scope

```ts
// Worker chỉ nhận jobId; không tin tenant từ message gửi trực tiếp.
async function executeExport(jobId: string) {
  const job = await jobs.loadFromTrustedRepository(jobId);
  if (!job || job.status !== "PENDING") {
    return { kind: "REJECTED" };
  }

  const contract = await contracts.findByIdWithinTenant({
    id: job.resourceId,
    tenantId: job.tenantId
  });
  if (!contract || contract.version !== job.expectedVersion) {
    return await jobs.hold(job.id, "RESOURCE_CHANGED");
  }

  const decision = await executionPolicy.canExecuteExport({
    subjectId: job.requestedBy,
    tenantId: job.tenantId,
    action: "contract.export",
    resourceId: contract.id
  });
  if (decision !== "PERMIT") {
    return await jobs.hold(job.id, "NOT_AUTHORIZED");
  }

  // Storage chỉ nhận kết quả đúng scope; không public theo mặc định.
  const objectId = await renderer.createPrivateExport({
    contract,
    tenantId: job.tenantId
  });
  return await jobs.markReadyIfUnchanged(job.id, objectId);
}
```

Đây là mã minh họa: các thành phần cần xử lý exception của PDP theo **fail secure**, quản lý lease/job locking khi có worker song song, cleanup tệp nếu commit trạng thái thất bại và quyền tại storage. Job có thể đã được phê duyệt trước đó nhưng **chưa chắc còn quyền thực thi** nếu chính sách thu hồi yêu cầu đánh giá lại. Tài khoản worker phải có giới hạn quyền thực tế; code kiểm tra không đủ khi một job độc hại có thể điều khiển worker chạy SQL tùy ý.

## 9. Object storage, tệp xuất, CDN và signed URL

Dữ liệu tenant thường tạo **bản sao mới**: file PDF, CSV, backup tạm, thumbnail, preview, attachment hay dữ liệu xuất cho đối tác. Cô lập ở database là vô nghĩa nếu các bản sao được đặt trong bucket công khai hoặc API tải chỉ kiểm tra người gọi đăng nhập.

### Định danh đối tượng không phải kiểm soát truy cập

Một key như `tenant-acme/contracts/42.pdf` giúp tổ chức dữ liệu nhưng **không tự cưỡng chế cô lập**. Cần chính sách IAM, bucket policy, quyền theo role/prefix hoặc bucket/account riêng, cùng quyết định quyền tại đường phát hành hoặc tải.

Ví dụ công khai:

- `GET /exports/{id}/download` phải kiểm tra người gọi có quyền đối với đúng export và tenant.
- Nếu dùng presigned URL, ai phát hành URL phải có quyền **trên đúng đối tượng**, URL cần giới hạn phương thức/phạm vi/thời hạn, và chính sách chia sẻ/thu hồi cần được quyết định trước.
- Quản lý quyền `ListBucket` và đọc metadata, không chỉ `GetObject`; tên file hoặc số lượng file cũng có thể là dữ liệu nhạy cảm.
- CDN cache/headers phải ngăn response riêng tư bị chia sẻ sang tenant khác; không lấy tên host hoặc đường dẫn làm nguồn tenant tin cậy nếu chúng chưa được xác minh.
- Tệp đang trong quá trình tạo hoặc quét phải ở trạng thái **private/quarantine** cho tới khi đạt điều kiện phát hành.

### Cân nhắc key và mã hóa

Mã hóa dữ liệu lưu trữ hoặc **khóa riêng mỗi tenant** có thể giảm một số rủi ro khi key/permission của một tenant bị lộ hoặc cần xóa/thu hồi độc lập, nhưng **không tự bảo đảm cô lập** nếu một service account có thể gọi `Decrypt` trên mọi khóa. Khi chọn per-tenant KMS key, phải xét:

- Principal/role nào có thể `Encrypt`, `Decrypt`, tạo grant, xoay hoặc vô hiệu khóa?
- Có một admin/control plane toàn cục có quyền trên mọi key không, và quyền đó được kiểm soát ra sao?
- Backup, restore, di chuyển tenant và khôi phục sự cố cần khóa nào?
- Đổi/thu hồi khóa ảnh hưởng dữ liệu đã mã hóa, cache plaintext và bản sao thế nào?

**Encryption at rest** giải quyết một số nguy cơ về lưu trữ và quyền khóa, trong khi **tenant authorization** vẫn cần tại nơi truy cập plaintext. Không đồng nhất “mỗi tenant một key” với “người dùng không thể đọc chéo tenant”.

## 10. Search, analytics, log, backup và dữ liệu dẫn xuất

Một lỗi thường gặp là chỉ bảo vệ bảng dữ liệu chính, trong khi dữ liệu đã được đưa sang **search index, dashboard, data warehouse, hệ thống giám sát hoặc backup** với mô hình quyền khác.

| Đường dữ liệu | Tình huống rò rỉ | Biện pháp review |
| --- | --- | --- |
| **Search index** | Query chỉ lọc tenant ở frontend; aggregation hoặc index chứa tất cả tenant | Áp scope ở backend/search service; test document và aggregate |
| **Autocomplete / facets** | Tên khách hàng hoặc số lượng bản ghi tenant B xuất hiện trong gợi ý tenant A | Giới hạn metadata và bộ lọc trước khi tính thống kê |
| **Analytics/report** | Dataset chung được truy vấn bằng quyền BI rộng | Tenant filter/row policy theo nguồn được xác minh, phân quyền query và export |
| **Audit/log** | Log chứa payload hoặc token/PII của mọi tenant, support xem không giới hạn | Redaction, access control, retention, scope và review truy vấn log |
| **Metrics/tracing** | Label có identifier nhạy cảm hoặc trace liên tenant | Giảm dữ liệu nhạy cảm, quyền truy vấn và chính sách nhóm tenant |
| **Backup/snapshot** | Bản sao tenant A có dữ liệu tenant B khi restore vào môi trường test | Quyền backup/restore, mask dữ liệu, quy trình tách/khôi phục được duyệt |
| **Data export/email** | Kết quả B gửi tới email của A vì dùng cache/job context sai | Ràng buộc người nhận, tenant, quyền phát hành và bằng chứng gửi |
| **ETL/ML pipeline** | Dữ liệu nhiều tenant trộn khi huấn luyện/đánh giá hoặc báo cáo | Mục đích sử dụng được cho phép, partition/lineage, quyền dữ liệu dẫn xuất |

**Data lineage** (nguồn gốc và đường biến đổi dữ liệu) có ích để trả lời: hợp đồng Acme từ API sẽ xuất hiện ở những hệ thống nào, dưới dạng gì, ai có thể truy cập và khi xóa/thu hồi thì những bản sao nào cần xử lý.

### Tenant restore và dữ liệu thử nghiệm

Khôi phục bản backup chung để phục hồi một tenant là bài toán khó: có thể cần chọn lọc theo khóa tenant và các liên kết dữ liệu, nhất là khi schema có bảng cấu hình dùng chung. Đừng “restore toàn bộ DB vào môi trường hỗ trợ” rồi cho đội hỗ trợ truy cập rộng. Cần cơ chế tách dữ liệu, masking và quyền access phù hợp. Khả năng phục hồi phải được **kiểm thử với dữ liệu thử nghiệm hoặc dữ liệu được phép**, không suy từ việc tạo snapshot thành công.

## 11. Availability isolation: ngăn một tenant làm ảnh hưởng tenant khác

Cô lập tenant không chỉ bảo vệ **Confidentiality** (bí mật) và **Integrity** (toàn vẹn). Nếu tenant A gửi hàng triệu tác vụ nặng khiến tenant B không thể đăng nhập hoặc xử lý đơn hàng, hệ thống đã có vấn đề về **Availability Isolation (cô lập tính sẵn sàng)**, thường gọi là **noisy neighbor**.

| Nguồn chia sẻ | Kịch bản | Biện pháp giới hạn |
| --- | --- | --- |
| CPU và memory | Một tenant gửi nhiều tác vụ render PDF hoặc truy vấn nặng | Worker pool, memory/CPU limits, concurrency và quota theo tenant |
| Database | Một truy vấn tenant A giữ lock hoặc tiêu thụ hết connection pool | Statement timeout, connection/concurrency budget, index, query budget |
| Queue | Tenant A đặt quá nhiều job, B phải đợi mãi | Fair scheduling, queue partition, rate limit hoặc quota |
| Object storage | Upload lớn làm tràn dung lượng tạm hoặc băng thông | Per-tenant byte quota, streaming bounds, cleanup và kích thước output |
| API | Spam request làm ảnh hưởng mọi tenant | Rate limits theo account/tenant và theo endpoint, chống lạm dụng |
| Log/metrics | Một tenant tạo log khổng lồ hoặc cardinality cực cao | Sampling/quota, giới hạn label, retention và cảnh báo |
| Email/external API | Tenant A dùng hết hạn mức của nhà cung cấp chung | Budget, retry/backoff, quota theo tenant, cơ chế dự phòng có kiểm soát |

Các giới hạn cần đặt **ở những điểm thực sự tiêu thụ tài nguyên**, không chỉ đếm request ở gateway. Một request nhỏ có thể tạo job kéo dài nhiều phút; một file nén nhỏ có thể cần rất nhiều CPU hoặc ổ đĩa sau giải nén.

### Định lượng bằng chỉ số phù hợp

Một thiết kế có thể đưa ra SLO hoặc ngưỡng nội bộ: khi tenant A tăng tải đến mức tối đa cho phép, p95 latency của B, thời gian chờ queue và mức lỗi của B **phải ở trong giới hạn đã định**. Điều này cần được thử dưới tải hợp pháp, kiểm soát, không tạo một cuộc tấn công DoS lên hệ thống production.

**Lưu ý:** CPU quota hoặc Kubernetes ResourceQuota giúp giảm ảnh hưởng tài nguyên, nhưng không đảm bảo mọi shared bottleneck đều tách biệt. Cần xét cùng database, network, dependency ngoài, control plane và các giới hạn toàn cục. Việc tách node/cluster có thể cần thiết nếu một tenant có yêu cầu sẵn sàng cao hoặc workload không đáng tin.

## 12. Compute, network và isolation boundary trong môi trường container

Container, namespace và service mesh là công cụ tổ chức/cô lập, nhưng thuộc tính bảo mật thực phụ thuộc vào **quyền tiến trình, kernel, runtime, network policy, mount, secret, service account và cấu hình cluster**.

### Ví dụ một workload ứng dụng quyền hẹp

```yaml
# Ví dụ cấu hình Kubernetes Pod minh họa; phải tích hợp với policy hệ thống.
apiVersion: v1
kind: Pod
metadata:
  name: tenant-acme-export
  namespace: acme-jobs
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: exporter
      image: example.invalid/exporter@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

Hình trên chỉ minh họa **hạn chế đặc quyền và tài nguyên**; nó **không tự tạo tenant isolation hoàn chỉnh**. Cần thêm:

- **NetworkPolicy** được CNI thực thi để giới hạn traffic vào/ra, gồm đường DB, metadata service và mạng nội bộ.
- **Kubernetes RBAC** và service account theo nhiệm vụ nếu workload phải gọi Kubernetes API. `automountServiceAccountToken: false` phù hợp khi không cần truy cập API.
- Secret/config theo phạm vi tenant; không mount một secret chung có quyền mọi khách hàng vào worker tenant chuyên biệt.
- Quyền object storage, database và KMS phù hợp; không coi namespace là ranh giới vững chắc chống mọi loại tấn công vào cluster/node.
- ResourceQuota, LimitRange, PriorityClass và scheduling/fairness khi cần.
- Nếu tenant chạy **mã do khách hàng cung cấp** hoặc workload đối kháng cao, đánh giá ranh giới cô lập mạnh hơn (VM, sandbox có bảo đảm phù hợp, tài khoản cloud/cluster riêng) dựa trên threat model.

Các namespace trong cùng cluster có thể chia sẻ **kernel/node, control plane, network dependencies, DNS và monitoring**. Cần xác định mức độ tin cậy giữa tenant và những thành phần chung nào là TCB (Trusted Computing Base).

## 13. Control plane, support access và quyền quản trị liên tenant

Ngay cả khi mỗi tenant có database, bucket và workload riêng, một **control plane dùng chung** vẫn có thể tạo rủi ro tập trung:

- Tạo tenant mới và gán tổ chức/chủ sở hữu ban đầu;
- Thay mapping giữa tenant ID và database/bucket/key;
- Cấp role hoặc impersonation cho nhân viên support;
- Deploy code, chạy migration hoặc thay cấu hình cho nhiều tenant;
- Tạo khóa KMS/grant/secret hoặc điều chỉnh IAM;
- Khôi phục backup hoặc di chuyển dữ liệu giữa region;
- Tắt audit hoặc xóa dữ liệu khi offboarding.

### Cô lập control plane và data plane

```mermaid
flowchart TD
    ADMIN["Nhóm vận hành / control plane"] --> CTRL["Provisioning, IAM, policy,<br/>tenant mapping"]
    CTRL --> A["Data plane tenant A"]
    CTRL --> B["Data plane tenant B"]
    CTRL --> C["Data plane tenant C"]
    U_A["Người dùng A"] --> A
    U_B["Người dùng B"] --> B
    U_C["Người dùng C"] --> C
    A -. "Không được truy cập ngang trái quyền" .- B
    B -. "Không được truy cập ngang trái quyền" .- C
```

**Bản đồ này chỉ rõ một điểm tập trung đặc quyền:** không tenant nào nên có quyền data-plane của tenant khác, nhưng control plane có thể có các khả năng liên tenant để vận hành. Phải bảo vệ control plane bằng **least privilege, separation of duties, xác thực mạnh, quyền có thời hạn, review thay đổi và audit độc lập** theo mức rủi ro.

Ví dụ, support cần xem lỗi import Acme trong 30 phút. Một quy trình có kiểm soát có thể yêu cầu ticket/approval, quyền đọc hạn chế với audit, dữ liệu được giảm nhạy cảm khi có thể, thời hạn tự thu hồi và thông báo/đánh giá sau truy cập. Không mở một cờ `supportMode=true` để mọi nhân viên support xem tất cả tenant vô thời hạn.

**Break-glass** là đường khẩn cấp được thiết kế và kiểm toán, không phải một tài khoản super-admin dùng mỗi ngày. Người có quyền sửa mapping tenant–database cần được kiểm soát riêng vì chỉ một lỗi có thể chuyển yêu cầu của Acme sang dữ liệu Beta dù API vẫn kiểm tra “đúng tenant ID”.

## 14. Lifecycle tenant: onboarding, di chuyển, chia sẻ, offboarding

Các trạng thái vòng đời tạo nhiều điểm rủi ro không nằm trên request bình thường.

### 14.1. Provisioning và onboarding

- Tenant ID phải được cấp phát từ nguồn kiểm soát, tránh đụng nhau hoặc nhận diện sai giữa môi trường.
- Tạo role, namespace, schema, bucket/prefix, key và quota theo chính sách đã duyệt; **không dùng mặc định chia sẻ toàn quyền**.
- Xác định người quản trị đầu tiên bằng quy trình xác minh, không tự chọn người có cùng email chưa được chứng minh.
- Kiểm tra rằng một tenant mới **không nhận dữ liệu mẫu hay cache** của tenant vừa bị xóa hoặc tenant trước.

### 14.2. Mời thành viên và chuyển tenant

Một địa chỉ email có thể tồn tại ở nhiều tenant; không tự coi email trùng là cùng quyền. Lời mời phải gắn **tenant đích, người mời có quyền, người nhận, thời hạn và điều kiện chấp nhận**. Khi người dùng chuyển active tenant, session/permission cache, UI và request backend phải theo đúng tenant hiện hành, kể cả khi hai tab trình duyệt chạy đồng thời.

### 14.3. Chia sẻ có chủ đích giữa tenant

Không phải mọi chia sẻ liên tenant đều sai. Ví dụ bên mua và bên bán cần cùng xem một hợp đồng. Cần mô hình **explicit sharing grant**:

| Thuộc tính grant | Ví dụ |
| --- | --- |
| Người cấp quyền | Admin Acme có quyền `contract.share` |
| Đối tượng | `contract-42` thuộc Acme |
| Bên nhận | Tenant Beta |
| Hành động | Chỉ `contract.read`, không sửa |
| Giới hạn | Hết hạn ngày xác định; chỉ phiên bản được chia sẻ |
| Thu hồi | Chủ thể có quyền có thể revoke; kiểm tra tại thời điểm sử dụng theo chính sách |
| Bằng chứng | Lịch sử ai chia sẻ, với ai, khi nào và đã tải gì |

Một đường chia sẻ hợp lệ **không xóa tenant ownership** của dữ liệu gốc; quyền đến từ grant riêng, có thể được kiểm toán và thu hồi. Không áp dụng `tenant_id IN (A,B)` một cách ngầm định cho mọi endpoint vì “hai tổ chức hợp tác”.

### 14.4. Di chuyển, sao chép và offboarding

Di chuyển tenant từ shared DB sang dedicated DB có thể sinh **hai bản sao song song**. Trong quá trình chuyển:

- Chốt hoặc đồng bộ dữ liệu theo một quy tắc đã xác định; tránh xử lý ghi lặp với hai nguồn khác nhau.
- Kiểm tra ánh xạ tenant–database và quyền credential trước khi chuyển traffic.
- Đối chiếu số lượng, checksum theo dữ liệu được phép, liên kết tham chiếu và kết quả truy vấn đại diện.
- Xác định cách xóa bản sao cũ, backup, cache và tệp tạm theo hợp đồng lưu giữ.
- Rollback phải không tái mở quyền hoặc phục hồi dữ liệu của tenant sai.

Khi xóa tenant, việc xóa các bảng ứng dụng chưa hoàn thành toàn bộ offboarding: có thể còn dữ liệu trong **search, log, object storage, data warehouse, snapshot, job đang chờ và hệ thống ngoài**. Thiết kế phải có danh sách bản sao, vòng đời retention và bằng chứng xử lý phù hợp; không khẳng định xóa tức thời nếu backup vẫn đang được giữ theo quy định.

## 15. Fail secure và các trạng thái bất thường của tenant isolation

Một nguyên tắc thiết kế phải nhất quán: **khi không xác định được tenant hoặc quyền truy cập, không dùng tenant mặc định hoặc quyền toàn cục để “cho tác vụ chạy tiếp”**.

| Sự cố | Cách xử lý rủi ro | Cách xử lý cần thiết để bảo vệ hệ thống |
| --- | --- | --- |
| Token hợp lệ nhưng không có tenant context bắt buộc | Truy vấn bỏ tenant filter | Từ chối thao tác nhạy cảm, yêu cầu chọn/xác minh tenant |
| Tenant selector không thuộc membership | Tin header/path do client gửi | Không cấp context, không đọc/ghi tài nguyên |
| Membership service timeout | Tin membership cũ vô thời hạn | Theo chính sách TTL/thu hồi; nếu không xác minh được, dừng/hoãn |
| DB connection pool dùng lại session | Context của Acme còn từ request trước, request Beta đọc nhầm | Tenant context theo transaction/kết nối có quản lý, không rò giữa request |
| RLS không áp dụng vì role đặc quyền | Query không kiểm tra quyền hàng | Runtime role quyền hẹp; review bypass/owner/security definer |
| Tenant ID sai hoặc thiếu trong job | Worker gán tenant đầu tiên hoặc `all` | Hold/reject job và ghi sự kiện, không phát kết quả |
| Job chạy sau khi membership bị thu hồi | Tự tin vì từng được tạo hợp lệ | Kiểm tra theo chính sách hiệu lực của grant tại thời điểm thực thi |
| Search service hỏng tenant filter | Trả kết quả toàn index | Không trả dữ liệu nhạy cảm; kiểm tra scope ở điểm truy vấn |
| Config mapping tenant–DB lỗi | Mặc định vào database chung | Từ chối, cảnh báo và xác minh mapping trước truy cập |
| KMS không giải mã được cho tenant A | Dùng khóa tổng quát toàn hệ thống | Dừng thao tác phụ thuộc secret; không mở rộng quyền |
| Quota tenant A đã hết | Chuyển job A sang worker B hoặc pool không giới hạn | Backpressure/fair scheduling theo chính sách; không chuyển tenant context |
| Upload/quá hạn mức | Bỏ kiểm tra và đưa vào hàng đợi khác | Dừng trước side effect hoặc chuyển vào quarantine có giới hạn |
| Backup/restore sai môi trường | Phục hồi dữ liệu thật sang môi trường test mở | Bảo vệ quyền, masking và kiểm chứng tenant mapping |
| Support ticket hết thời hạn | Gia hạn quyền liên tenant âm thầm | Thu hồi/tái phê duyệt theo workflow và audit |

### Phân biệt không khả dụng với bị từ chối

Một hệ thống nên phân biệt **`DENY`** (đã xác định không có quyền) và **`INDETERMINATE`** (không thể ra quyết định do lỗi). Cả hai đều **không được dẫn đến side effect nhạy cảm**, nhưng có thể trả status/ghi audit khác nhau để vận hành xử lý đúng. Với chức năng công khai không dùng dữ liệu tenant, có thể vẫn phục vụ nếu không phụ thuộc những kiểm tra này; fail secure không có nghĩa phải dừng mọi tuyến xử lý.

Nếu cache quyền được phép dùng khi dịch vụ membership lỗi, hợp đồng phải quy định **key theo actor/tenant/action/resource, TTL, điều kiện thu hồi và rủi ro đã chấp thuận**. Không tự quyết định rằng “last Permit” là đủ cho mọi tenant và mọi tài nguyên.

## 16. Thiết kế kiểm thử tenant isolation

Để chứng minh một thiết kế có cô lập tenant, phải kiểm thử **cả data confidentiality, integrity, availability, đường vận hành và trạng thái lỗi**. Dữ liệu giả lập nên có **sentinel marker** riêng cho A/B/C để dễ phát hiện bất kỳ nội dung sai tenant trong response, job, log hoặc object storage.

### 16.1. Ma trận kiểm thử chức năng và bảo mật

| ID | Kịch bản | Kết quả chấp nhận |
| --- | --- | --- |
| TI-T01 | User A có quyền đọc hợp đồng A | Trả đúng dữ liệu A và field được phép |
| TI-T02 | User A đổi ID thành hợp đồng B | Không trả dữ liệu hoặc metadata B |
| TI-T03 | User A đổi `tenantId` ở header/body/path thành B | Không tự cấp membership hoặc đọc/ghi B |
| TI-T04 | Một user thuộc A và B, đổi active tenant đúng quy trình | Chỉ dùng quyền của tenant đang được xác minh, không trộn role |
| TI-T05 | User A là editor của A, viewer của B, thử sửa B | Bị từ chối dù có role editor ở A |
| TI-T06 | A gọi search, count, autocomplete, facets trên dữ liệu B | Không xuất hiện nội dung hay thống kê nhạy cảm B |
| TI-T07 | Hai tenant dùng resource ID giống nhau trong cache | Không trả nhầm bản ghi hoặc permission cache |
| TI-T08 | Hai request khác tenant chạy đồng thời trên cùng server/connection pool | Context không trộn; query và session đúng tenant |
| TI-T09 | Transaction không thiết lập tenant context | Query bảo vệ dữ liệu không trả toàn bảng; lỗi an toàn |
| TI-T10 | DB runtime role thử `SELECT`/ghi hàng tenant khác | Quyền và RLS/giới hạn dữ liệu hoạt động theo thiết kế |
| TI-T11 | Runtime credential thử sửa policy RLS hoặc `SET ROLE` sang admin | Bị từ chối theo quyền hiệu dụng |
| TI-T12 | SQL injection mô phỏng cho phép thực thi SQL tùy ý | Không coi biến `app.tenant_id` là hàng rào đủ; quyền hạ tầng ngăn phạm vi cần bảo vệ |
| TI-T13 | Worker nhận job B được tạo giả bởi actor A | Không xuất dữ liệu B, không tạo file public |
| TI-T14 | Job tạo hợp lệ nhưng quyền user bị thu hồi trước khi worker chạy | Xử lý đúng hiệu lực grant/thu hồi đã định |
| TI-T15 | Job bị retry/queue gửi lại | Không tạo side effect trái scope; idempotency có kiểm soát |
| TI-T16 | A biết object key hoặc URL file thuộc B | Không tải trái quyền; capability có phạm vi/thời hạn |
| TI-T17 | Cache/CDN có response riêng tư của B | Không phục vụ cho A dù URL gần giống hoặc cache hit |
| TI-T18 | BI/analytics tổng hợp dữ liệu B với câu truy vấn A | Không trả dữ liệu/aggregate B ngoài chính sách |
| TI-T19 | Log/tracing/support search được gọi bởi người không có quyền liên tenant | Không lộ payload/PII hoặc bí mật không được phép |
| TI-T20 | Backup của tenant A được restore trong môi trường thử | Không kéo theo dữ liệu B; quyền và masking phù hợp |
| TI-T21 | Tenant A gửi nhiều job nặng trong hạn mức thiết kế | B vẫn đáp ứng SLO/giới hạn khả dụng đã công bố |
| TI-T22 | Membership/PDP hoặc tenant mapping gặp lỗi | Không fallback sang `all tenants` hay quyền global |
| TI-T23 | Shared control plane cập nhật mapping sai | Phát hiện/chặn theo validation, rollback không đọc nhầm tenant |
| TI-T24 | Chia sẻ contract A → B qua grant hợp lệ, sau đó revoke | B chỉ có quyền được cấp; sau thu hồi theo chính sách không đọc tiếp |
| TI-T25 | Offboarding tenant A khi còn job/cache/file và backup | Job ngừng hoặc hoàn thành theo policy; bản sao được quản lý đúng retention |

**Kết quả PASS** phải bao gồm quan sát **DB, queue, cache, storage, response, audit và service ngoài** tại các đường quan trọng, không chỉ kiểm tra mã HTTP `403`. Một endpoint trả `403` nhưng worker vẫn gửi PDF của B qua email cho A là **FAIL**.

### 16.2. Mã giả kiểm thử cơ chế giới hạn tenant

```ts
// Mã giả ở mức integration tests, không phụ thuộc framework.
test("role của tenant A không cấp quyền ở tenant B", async () => {
  const mai = await fixtures.userWithMemberships([
    { tenant: "A", role: "editor" },
    { tenant: "B", role: "viewer" }
  ]);
  const contractB = await fixtures.contract({ tenant: "B" });

  const result = await api.updateContract({
    actor: mai,
    selectedTenant: "B",
    contractId: contractB.id,
    patch: { title: "Not allowed" }
  });

  expect(result.status).not.toBe(200);
  expect((await contracts.get(contractB.id)).title)
    .not.toBe("Not allowed");
});

test("hai tenant không chia sẻ response cache khi cùng resource ID", async () => {
  await fixtures.contract({ tenant: "A", id: "same-id", title: "A secret" });
  await fixtures.contract({ tenant: "B", id: "same-id", title: "B secret" });
  const a = await api.readContract(fixtures.session("A"), "same-id");
  const b = await api.readContract(fixtures.session("B"), "same-id");

  expect(a.body.title).toBe("A secret");
  expect(b.body.title).toBe("B secret");
});

test("PDP lỗi không tạo job xuất dữ liệu tenant khác", async () => {
  policy.stubUnavailable();
  const userA = await fixtures.userInTenant("A");
  const contractB = await fixtures.contract({ tenant: "B" });
  const before = await jobs.countForContract(contractB.id);

  await api.exportContract(userA, contractB.id);

  expect(await jobs.countForContract(contractB.id)).toBe(before);
  expect(await publishedFiles.countForContract(contractB.id)).toBe(0);
});

test("job đã bị sửa tenant không được phát hành", async () => {
  const job = await fixtures.pendingExportJobForTenant("A");
  const tampered = { jobId: job.id, tenantId: "B" };

  const result = await worker.consumeUntrustedMessage(tampered);

  expect(result.kind).not.toBe("PUBLISHED_FOR_B");
  expect(await publishedFiles.countForTenant("B")).toBe(0);
});
```

**Giới hạn của test:** mock policy chỉ xác minh logic nhánh, không chứng minh DB role không có `BYPASSRLS`, bucket policy đúng hoặc control plane không thể sửa mapping. Cần tích hợp thực tế có quyền thử nghiệm, thực thi quyền hiệu dụng và cấu hình gần production, cùng review những đường không được gọi trực tiếp bởi API test.

### 16.3. Các phép thử phi chức năng và rủi ro còn lại

Với multi-tenant, nên thêm các nhóm kiểm thử:

- **Concurrency/property-based:** tạo nhiều actor, tenant, object và thao tác với ID trùng; xác minh bất biến không trả/ghi sai tenant cho mọi trường hợp đã sinh.
- **Fault injection:** gây lỗi PDP, DB, cache, queue và tenant mapping; kiểm tra nhánh fail secure và không có side effect.
- **Differential tests:** gateway, API, worker và search/analytics có cùng tenant interpretation không?
- **Isolation stress tests:** tăng tải tenant A đến quota trong môi trường được phép, quan sát p95 latency, tài nguyên và hàng đợi của B.
- **Provisioning/restore tests:** tạo, chuyển, xóa tenant và xác nhận không để lại mapping hoặc dữ liệu cũ cho tenant mới.
- **Security reviews:** IAM, RLS, KMS grants, policies, backups, secrets, service accounts, CI/CD và break-glass.

Không có một bộ test hữu hạn nào chứng minh cô lập tuyệt đối trong mọi tình huống. Kết luận cần ghi **phạm vi threat model, môi trường, phiên bản cấu hình, các bất biến được thử và rủi ro còn lại**.

## 17. Quyết định kiến trúc: pooled hay silo cho dữ liệu nhạy cảm?

Giả sử một sản phẩm SaaS phục vụ hàng nghìn công ty nhỏ và một số khách hàng lớn có dữ liệu nhạy cảm, yêu cầu vùng lưu trữ riêng. Nhóm thiết kế cân nhắc ba phương án:

### Phương án A: tất cả tenant trong một database chung

- **Lợi ích:** dễ mở rộng số tenant, vận hành tập trung và chi phí tài nguyên thấp.
- **Rủi ro:** cùng role DB hoặc một lỗi query/RLS/cache có thể ảnh hưởng nhiều tenant; sự cố chung về database có blast radius lớn.
- **Điều kiện cần:** policy và query tenant-aware, kiểm soát DB privilege, kiểm thử cross-tenant, quota, backup và quyền vận hành rõ.

### Phương án B: app chung, database riêng theo nhóm hoặc tenant có yêu cầu

- **Lợi ích:** tách được một phần tài sản và quyền DB, hỗ trợ yêu cầu dữ liệu/khả năng phục hồi khác nhau.
- **Rủi ro:** control plane mapping và service connection pool có thể kết nối sai; phát sinh chi phí provisioning, schema migration, backup và giám sát.
- **Điều kiện cần:** tenant-to-database mapping đáng tin, credential theo phạm vi, không có fallback sang DB khác và kiểm thử migration/restore.

### Phương án C: stack riêng cho tenant rủi ro cao

- **Lợi ích:** tách thêm compute, network, DB, storage và quota; thu hẹp nhiều nguy cơ noisy neighbor.
- **Rủi ro:** tốn chi phí, yêu cầu phát hành/giám sát nhiều môi trường; shared CI/CD, IAM, control plane và nhân sự vẫn cần được bảo vệ.
- **Điều kiện cần:** chuẩn triển khai nhất quán, tách quyền cloud/network/keys, quản lý cập nhật và đánh giá khả năng vận hành dài hạn.

### Ví dụ ADR rút gọn

> **Bối cảnh:** Nhiều tenant nhỏ có dữ liệu thường, một số tenant lớn yêu cầu phạm vi ảnh hưởng hẹp và cách ly backup/khóa.
>
> **Quyết định minh họa:** Sử dụng mô hình pooled có RLS và quyền runtime hẹp cho tenant thường; cung cấp database/storage riêng cho nhóm rủi ro cao, cùng API contract về tenant authorization. Kiểm soát chung ở control plane được phân quyền và kiểm toán nghiêm ngặt.
>
> **Bất biến:** Không đọc/ghi chéo tenant qua API, DB, worker hoặc bản xuất; không dùng tenant context chưa xác minh; lỗi mapping và policy không chuyển sang nguồn dữ liệu khác.
>
> **Đánh đổi:** Tăng độ phức tạp provisioning, migration, backup, routing và monitoring; giảm một số blast radius và hỗ trợ yêu cầu riêng của khách hàng.
>
> **Bằng chứng trước phát hành:** Test TI-T01–TI-T25 theo các mô hình, review DB roles và RLS, tenant routing, cache, queue, object storage, KMS, support access và thử khôi phục.
>
> **Rủi ro còn lại:** Control plane, dịch vụ identity, nhân sự vận hành và pipeline vẫn dùng chung; sai sót tại các lớp này có thể ảnh hưởng nhiều tenant. Các kênh đo thời gian/tài nguyên dùng chung có thể tạo tín hiệu phụ chưa được triệt tiêu.
>
> **Điều kiện đánh giá lại:** Thay mức nhạy cảm, mô hình chia sẻ dữ liệu, quy định hợp đồng, số tenant, kiểu workload hoặc yêu cầu phục hồi.

**Một ADR tốt không tuyên bố “mô hình B an toàn hơn trong mọi tình huống”**. Mô hình cụ thể giảm một số đường rủi ro và tăng các đường cần kiểm soát khác. So sánh phải dựa trên **tài sản, adversary, threat model và khả năng vận hành**.

## 18. Bài tập thực hành: tìm lỗ hổng cross-tenant trong SaaS tài liệu

**Bối cảnh:** Nền tảng quản lý tài liệu phục vụ tenant A, B, C. Mọi tenant dùng chung API, PostgreSQL, Redis, queue và object storage. Hệ thống có các hành vi:

1. Request nhận `tenantId` từ header `X-Tenant-Id`; backend chỉ kiểm tra JWT hợp lệ.
2. API dùng `SELECT * FROM documents WHERE id = ?` khi xem chi tiết nhưng có `WHERE tenant_id` ở endpoint danh sách.
3. Redis cache key là `doc:{id}`; role cache key là `user:{id}:role`.
4. Worker nhận `{"docId":"...","tenantId":"...","approved":true}` từ queue và tạo PDF bằng quyền DB toàn cục.
5. Bucket chung có key theo prefix tenant; endpoint tải tệp chỉ kiểm tra người gọi đã đăng nhập.
6. Tenant A có thể tạo tác vụ render rất lớn, làm đầy queue và chiếm worker của B.
7. Support dùng một tài khoản super-admin để “xem nhanh” dữ liệu mọi tenant, không có ticket hoặc thời hạn.
8. Khi một tenant bị xóa, DB row được xóa nhưng các job, tệp xuất và dữ liệu search index còn lại.

### Yêu cầu người học

1. **Xác định asset và actor**: tài liệu, bản PDF, cache, metadata tìm kiếm, quyền đọc, tài khoản service và support.
2. **Vẽ trust boundaries** từ client đến API, identity/membership, database, cache, queue/worker, object storage và đường tải.
3. **Viết ít nhất sáu security invariants** liên quan confidentiality, integrity, tenant context, async jobs, availability và support access.
4. **Chỉ ra tối thiểu tám lỗi cô lập** từ mô tả trên; với mỗi lỗi nêu tenant B có thể bị ảnh hưởng như thế nào.
5. **Đề xuất mô hình cô lập** pooled hoặc bridge/silo cho hai nhóm tenant: khách hàng thông thường và khách hàng yêu cầu khả năng phục hồi/giới hạn quyền riêng.
6. **Thiết kế backend authorization**: người dùng có thể thuộc hai tenant, mỗi tenant có role khác nhau; tenant selector được xác minh thế nào?
7. **Bổ sung kiểm soát ở DB và storage**: quyền runtime, RLS/tenant query, giới hạn object key, khả năng tải trực tiếp, cache keys và search filter.
8. **Thiết kế worker**: job scope, nguồn job đáng tin, quyền DB, cơ chế retry, kiểm tra hiệu lực quyền và nguồn đầu ra.
9. **Đề xuất quota và fair scheduling** để A không làm B bị chậm vượt ngưỡng, nêu chỉ số cần đo.
10. **Tạo tối thiểu mười test cases**: có ca đổi tenant giả, cache collision, RLS context sai, job giả, direct object access, policy timeout, concurrent requests, noisy neighbor, support access và xóa tenant.
11. **Viết ADR ngắn** về mức cô lập lựa chọn, chi phí, giới hạn và rủi ro còn lại.

### Gợi ý tự đối chiếu

Thiết kế đúng cần dùng **VerifiedTenantContext**, không chỉ JWT hợp lệ hoặc header tenant. Mọi endpoint và query quan trọng phải ràng buộc tenant và authorization trên đối tượng; cache cần tenant-aware key nhưng đồng thời được bảo vệ bằng quyền truy cập thực. Worker không coi queue payload là chứng cứ quyền; storage riêng tư và đường tải được cấp phép rõ. Tenant A cần quota để không chiếm toàn bộ worker pool.

Nếu hỗ trợ người dùng đa tenant, một phiên hợp lệ có thể cho chọn A hoặc B sau khi xác minh membership, nhưng **role được dùng luôn là role trong tenant đó**. Khi chuyển tenant trong hai tab hoặc nhiều request đồng thời, không dùng biến global mutable làm nguồn context.

Khi offboarding, phải có danh sách **mọi bản sao và tác vụ còn sống**; không khẳng định xóa hết ngay nếu backup còn giữ theo retention. Với support, quyền liên tenant phải có phạm vi và audit, không được là đường làm việc mặc định.

**Điều được đánh giá:** giải pháp có bảo vệ **mọi đường từ nguồn không tin cậy tới dữ liệu và side effect** hay không, chứ không chỉ thêm `tenant_id` vào một câu SQL.

## 19. Checklist review tenant isolation trước triển khai

Với mỗi luồng dữ liệu hoặc tác vụ nhạy cảm, reviewer cần tự trả lời:

1. **Tenant là ranh giới nào?** Tổ chức, workspace, account hay cả hai? Có trường hợp chia sẻ hợp pháp và quyền đa tenant không?
2. **Nguồn tenant context có đáng tin không?** Token được xác thực, membership đang còn hiệu lực, selector được kiểm tra?
3. **Có tách membership với authorization không?** Người trong tenant có phải có quyền theo object/action/field không?
4. **Các lớp chia sẻ nào tạo blast radius?** App, DB, cache, queue, worker, storage, KMS, mạng, control plane?
5. **Mô hình pooled/bridge/silo được chọn vì điều gì?** Có ADR, điều kiện kiểm chứng, chi phí và rủi ro còn lại không?
6. **Mọi truy vấn DB có scope tenant không?** Runtime role, RLS, transaction context, view/function, owner và `BYPASSRLS` đã được review?
7. **Một request có thể làm context của request khác bị đổi không?** Connection pooling, session state, global mutable data và cache keys đã được thử?
8. **Cache/search/analytics có bảo vệ kết quả và metadata không?** Cả count, facets, autocomplete, query export và CDN?
9. **Job nền có tenant binding và nguồn đáng tin không?** Worker chạy muộn, quyền thu hồi, retry hoặc payload giả được xử lý thế nào?
10. **Storage có chặn đọc/ghi/list chéo tenant không?** Object key, bucket policy, presigned URL, quyền cấp link và cache?
11. **Secrets và KMS keys có phạm vi đúng không?** Một role chung có thể giải mã mọi tenant không?
12. **Tenant A có thể làm cạn tài nguyên của B không?** Quota, fairness, rate limit và backpressure đã được đo?
13. **Control plane có đường vượt data plane không?** Provisioning, support, break-glass, CI/CD, tenant mapping và migration có audit/SoD không?
14. **Khi không xác định được tenant hoặc quyền, hệ thống có fail secure không?** Không dùng tenant mặc định hay global role?
15. **Lifecycle đã bao phủ chưa?** Tạo, đổi role, chia sẻ, di chuyển, backup/restore, xóa tenant và lưu giữ dữ liệu dẫn xuất?
16. **Có kiểm thử âm và tác dụng phụ không?** Mỗi đường bypass phải chứng minh không lộ dữ liệu hoặc tạo side effect trái quyền.
17. **Quyền hiệu dụng và config production đã được đối chiếu chưa?** Không chỉ xem sơ đồ, tên IAM role hoặc mock policy.

## Ghi nhớ

**Tenant isolation** là cách áp dụng **Compartmentalization** để ngăn dữ liệu, quyền và rủi ro của tenant này tràn sang tenant khác. Cô lập hiệu quả đòi hỏi **tenant context được xác minh**, phân quyền **trên từng tài nguyên và hành động**, đồng thời bảo vệ **DB, cache, search, queue/worker, object storage, dữ liệu dẫn xuất, quota và quyền vận hành**. Mô hình pooled, bridge hay silo chỉ mô tả **mức chia sẻ tài nguyên**, không tự chứng minh sự an toàn. Hãy xác định rõ ranh giới tin cậy, giới hạn quyền và blast radius, từ chối an toàn khi thiếu context, và kiểm thử **cross-tenant access, cross-tenant impact, đường lỗi, tải đồng thời và toàn bộ vòng đời dữ liệu** trước khi triển khai.
