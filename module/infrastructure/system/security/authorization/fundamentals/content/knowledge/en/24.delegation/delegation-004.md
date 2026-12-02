# Delegator identity: xác minh danh tính bên ủy quyền

Giám đốc Mai có quyền đọc báo cáo ngân sách R-17 trong tenant A. Mai muốn ủy quyền cho Bình đọc báo cáo này trong ba ngày để chuẩn bị cuộc họp. Nếu backend nhận JSON `{ "delegatorId": "user-mai", "delegateId": "user-binh", "action": "report.read" }` rồi tạo grant mà không chứng minh **ai thực sự ủy quyền**, bất kỳ người đã đăng nhập nào cũng có thể tự khai tên Mai để mượn quyền của Mai.

Một lỗ hổng khác xảy ra ở thời điểm sử dụng: Bình đăng nhập bằng tài khoản của mình, gửi header `X-Acting-For: user-mai` rồi yêu cầu xuất toàn bộ báo cáo. Nếu server chỉ kiểm tra Mai có quyền export và quên xác minh quan hệ ủy quyền thực sự giữa Mai và Bình, backend trở thành *confused deputy*: sử dụng quyền của một chủ thể có thẩm quyền để phục vụ yêu cầu không được cho phép.

**Delegator identity** là danh tính **đã được xác minh của chủ thể ủy quyền**, được dùng để xác định nguồn gốc, phạm vi và giới hạn của quyền được chuyển giao. Trong chương **Delegation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, mục tiêu là nắm vững mô hình **subject–action–resource–context**, phối hợp RBAC, ABAC, quyền theo đối tượng và tenant, thực thi tại server, quản lý grant, kiểm toán và kiểm thử tránh leo thang đặc quyền.

Bài này trả lời: *ai là delegator*, *lấy danh tính đó từ đâu*, *làm sao chứng minh người đó đã ủy quyền thật*, và *vì sao ngay cả grant hợp lệ cũng không cho phép bỏ qua những điều kiện khác của authorization*.

## 1. Các danh tính trong một lần ủy quyền

Một workflow delegation có thể có **nhiều danh tính khác nhau**:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Delegator** (bên ủy quyền) | Quyền bắt nguồn từ ai? | Mai, người có quyền đọc R-17 |
| **Delegate / grantee** (bên nhận ủy quyền) | Ai được phép thực hiện action trong phạm vi grant? | Bình |
| **Authenticated actor** | Tài khoản/service nào thực sự gửi request hiện tại? | `user-binh` |
| **Grant issuer / operator** | Ai thực sự tạo binding delegation trên hệ thống? | Mai trực tiếp, hoặc một admin được ủy quyền cấp thay |
| **Approver** | Ai phê duyệt việc ủy quyền nếu quy trình yêu cầu? | Bộ phận quản trị dữ liệu |
| **Resource owner** | Ai sở hữu đối tượng nghiệp vụ? | Nhóm Finance hoặc user Mai |
| **Target resource** | Quyền được thực hiện trên đối tượng nào? | Báo cáo R-17 |
| **Effective authorization context** | Quyền nào đang được đánh giá cho thao tác cụ thể? | Bình dùng grant từ Mai để `report.read` R-17 |

Trong kịch bản thông thường, Mai tự phát grant cho Bình, nên `delegatorId = issuerId = user-mai`. Nhưng nếu **admin thay mặt Mai** khởi tạo grant theo một quy trình đã được duyệt, `issuerId` có thể khác `delegatorId`. Việc khác nhau này **phải được ghi nhận và kiểm tra**, không được lặng lẽ đổi audit thành “Mai tự cấp”.

### Định danh rõ actor và delegator khi sử dụng quyền

```text
Tại lúc grant:
  authenticated actor  = user-mai
  delegator             = user-mai
  delegate              = user-binh
  resource              = tenant-A / report R-17
  action được cấp       = report.read
  thời hạn              = 3 ngày

Tại lúc dùng grant:
  authenticated actor  = user-binh
  delegator             = user-mai (đã xác minh qua grant)
  action thực tế        = report.read
  resource thực tế      = tenant-A / report R-17
  permission            = chỉ khi policy trả Permit
```

Khi Bình sử dụng grant, **Bình vẫn là actor**. Không thay đổi `request.user` thành Mai rồi bỏ qua audit; không trả về rằng “Mai vừa truy cập báo cáo” nếu thao tác do Bình thực hiện. Nếu service thao tác thay Bình, phải còn xác minh **service actor**, **delegate** và **delegator** theo chuỗi được phép.

### Delegator không đồng nghĩa người tạo hoặc chủ sở hữu

Một người có role analyst có thể được cấp `report.read` cho tài nguyên nhưng không là owner. Ngược lại, owner có thể bị hạn chế `report.export` vì dữ liệu restricted. Do đó:

- `createdBy` cho biết lịch sử tạo đối tượng, không chứng minh quyền ủy quyền hiện tại.
- `ownerId` là một quan hệ có thể tham gia policy, không tự làm mọi quyền có thể ủy quyền.
- `delegatorId` là một principal cụ thể, không phải role như `"manager"`.
- Quyền của delegator phải được kiểm tra cho **action và resource cụ thể**, không chỉ sự tồn tại của tài khoản.

## 2. Identity proof: ai là nguồn sự thật của delegator?

Một request có thể chứa tên, email, user ID hoặc tenant ID, nhưng đó chỉ là **input không đáng tin** nếu chưa đối chiếu với danh tính/ủy quyền được xác minh.

| Tín hiệu | Có thể dùng thế nào? | Không được suy ra |
| --- | --- | --- |
| `req.body.delegatorId` | Chỉ là một selector trong workflow admin được thiết kế riêng | Người gửi chính là delegator |
| `X-On-Behalf-Of: user-mai` | Dữ liệu yêu cầu để server kiểm tra grant | Đã tồn tại delegation hợp lệ |
| `email=mai@example.test` | Hiển thị hoặc tìm user theo dữ liệu đã xác minh | Danh tính an ninh ổn định; email có thể đổi/tái sử dụng |
| `sub` trong token | Principal theo issuer sau khi token được xác minh đúng | Có quyền tại tenant/resource bất kỳ |
| `iss`, `aud`, `exp`, `nbf` | Thành phần cần kiểm tra theo hợp đồng token | Chứng minh có quyền delegation chỉ vì token hợp lệ |
| `act` / actor claims | Có thể biểu diễn actor trong cơ chế token delegation được chuẩn hóa và cấu hình đúng | Mọi token có trường này đều là bằng chứng hợp lệ |
| Bản ghi delegation grant ở server | Xác định cặp delegator–delegate, action, resource, thời hạn | Grant vẫn đủ quyền nếu người cấp đã bị thu hồi quyền |
| Membership/permission hiện tại | Kiểm tra scope và quyền nguồn theo chính sách | Hai tenant có role giống nhau thì được truy cập chéo |

**Nguyên tắc:** dùng một định danh principal **ổn định, có namespace theo issuer và tenant khi cần**, từ IAM/kho định danh có thẩm quyền. Nếu dùng ID như `user-42` trong nhiều tenant, phải kèm namespace/issuer hoặc tenant để không trộn các danh tính khác nhau.

### Kiểm tra token trước khi dùng subject

Một token chữ ký hợp lệ vẫn phải được kiểm tra **issuer, audience, thời hạn, mục đích sử dụng, thuật toán và các claim bắt buộc** theo hợp đồng của hệ thống. Token dành cho service A không tự được chấp nhận ở API service B. Token của Bình không được chuyển thành token của Mai chỉ bằng cách thêm một header hoặc JSON body.

Trong OAuth 2.0 token exchange, actor/subject có thể được biểu diễn bằng các token và claim theo cơ chế được hỗ trợ (ví dụ `act` trong profile phù hợp). Nhưng **không được tự suy OBO/delegation** chỉ vì thấy claim `act`: phải xác minh issuer/audience, kiểu token, luồng cấp phát, quyền, scope, chain và ngữ nghĩa từng claim **với identity provider cụ thể**.

### Hai mốc xác minh khác nhau

1. **Grant-time:** ai đang yêu cầu tạo delegation? Delegator có tự xác nhận và có quyền ủy quyền hành động này không? Nếu admin cấp thay, admin có action đó và có approval/consent cần thiết không?
2. **Use-time:** ai thực sự gọi API? Người gọi có phải delegate đã ghi trên grant không? Delegator còn hợp lệ theo chính sách thời điểm sử dụng không? Grant còn hiệu lực, đúng action/resource/tenant và chưa revoke không?

Một grant được tạo hợp lệ **hôm qua** không tự tạo Permit **hôm nay** nếu quyền của delegator đã bị thu hồi hoặc tài nguyên đã bị chuyển tenant.

## 3. Identity binding: gắn đúng ba chủ thể vào một grant

Một bản ghi delegation nên giữ nguyên quan hệ:

```json
{
  "grantId": "dg-501",
  "tenantId": "tenant-A",
  "delegatorPrincipalId": "user-mai",
  "delegatePrincipalId": "user-binh",
  "issuedByPrincipalId": "user-mai",
  "resourceType": "report",
  "resourceId": "R-17",
  "actions": ["report.read"],
  "validFrom": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-12-01T10:00:00Z",
  "status": "active",
  "version": 1,
  "maySubdelegate": false
}
```

Đây là **schema minh họa**, không phải chuẩn chung mọi hệ thống. Từng trường quan trọng cho một lỗi khác nhau:

- `delegatorPrincipalId`: quyền bắt nguồn từ chủ thể nào.
- `delegatePrincipalId`: **chỉ chủ thể này** được dùng grant, trừ khi policy hỗ trợ cơ chế đại diện rõ ràng.
- `issuedByPrincipalId`: người/service phát hành grant; có thể khác delegator nếu workflow admin có thẩm quyền.
- `tenantId`, `resourceType` và `resourceId`: ngăn mang grant cho R-17/A dùng trên R-18/B.
- `actions`: giới hạn những thao tác được ủy quyền; `read` không bao gồm `export` hoặc `approve`.
- `validFrom`, `expiresAt`, `status`, `version`: quản lý hiệu lực, thu hồi và cạnh tranh.
- `maySubdelegate`: quyền có thể được ủy quyền tiếp không; mặc định **không** trong ví dụ.

**Grant là dữ liệu có thẩm quyền**, không phải toàn bộ JSON do delegate tự tải lên. Nếu hệ thống dùng token quyền hạn thay vì DB grant, token phải được ký/bảo vệ, ràng buộc audience và có chiến lược kiểm tra thu hồi/độ mới tương ứng.

### Một quyền được cấp có thể có nhiều nguồn

Bình vừa có `report.read` trực tiếp do role viewer, vừa nhận grant read từ Mai. Khi grant của Mai bị revoke, Bình **có thể vẫn đọc** nhờ role viewer. Muốn kết luận Bình không còn quyền nào, phải kiểm tra **effective permission** từ mọi nguồn: RBAC, ReBAC, ACL, tenant, delegation khác và ABAC.

Ngược lại, việc Bình có một grant `report.read` không được nâng Bình thành owner của R-17 hoặc cho quyền tự cấp `report.read` tiếp cho người khác.

## 4. Nguyên tắc attenuation: không thể ủy quyền rộng hơn quyền nguồn

Delegation thông thường phải **giảm hoặc giữ phạm vi**, không mở rộng:

```text
Delegated authority ⊆ Delegator's delegable authority
                     ∩ Grant's action/resource scope
                     ∩ Delegate's allowed usage constraints
                     ∩ Resource/tenant/ABAC constraints
```

Ví dụ:

- Mai có quyền `report.read` trên R-17, không có `report.export` → không thể cấp grant export R-17.
- Mai có quyền `report.read` trên R-17 tenant A → grant không áp dụng cho R-88 tenant B.
- Mai có quyền đọc R-17 đến ngày 30/11 → grant không được ngầm kéo dài quyền Mai sau khi quyền gốc hết hiệu lực.
- Mai là owner R-17 nhưng resource bị gắn classification `restricted`, policy cấm chia sẻ → quyền owner không phá được điều kiện đó.
- Mai có role `approver` → không có nghĩa được ủy quyền thao tác approve nếu chính sách yêu cầu đích thân checker độc lập thực hiện.

### Quyền có thể dùng không đồng nghĩa quyền có thể ủy quyền

Một policy có thể định nghĩa:

```text
canUse(Mai, report.export, R-17)      = true
canDelegate(Mai, report.export, R-17) = false
```

Ví dụ xuất dữ liệu nhạy cảm có thể yêu cầu từng người tự thực hiện MFA và truy xuất dưới danh tính riêng, không thể cấp quyền qua delegation. Hãy kiểm tra **permission delegable** riêng, không suy tất cả quyền sử dụng đều được phép chuyển tiếp.

### Grant-time và use-time đều cần kiểm soát

Ở lúc cấp grant phải kiểm tra Mai có thẩm quyền và grant chỉ bao phủ những action/resource được phép ủy quyền. Ở lúc dùng, ứng dụng quyết định **có cần kiểm tra lại quyền hiện tại của Mai không**. Với action nhạy cảm hoặc quyền bị thu hồi cần hiệu lực kịp thời, nên kiểm tra lại hoặc dùng cơ chế version/epoch/revocation fence.

Nếu sản phẩm dùng snapshot quyền có hạn và cho grant tồn tại độc lập sau khi role của Mai đổi, đây phải là **chính sách cấp quyền rõ ràng**, được review, giới hạn thời hạn, audit và đáp ứng ràng buộc thu hồi; không phải hệ quả ngẫu nhiên của việc chỉ đọc grant cũ.

## 5. Sơ đồ các luồng tạo và dùng delegation

```mermaid
sequenceDiagram
    actor M as Mai - Delegator
    actor B as Bình - Delegate
    participant API as API / PEP
    participant IAM as Identity + Membership
    participant DB as Delegation Store
    participant PDP as Policy Decision
    M->>API: Tạo grant read R-17 cho Bình
    API->>IAM: Xác thực Mai, tenant, quyền nguồn
    IAM-->>API: Principal + scope đáng tin
    API->>PDP: authorize delegation.create
    alt Không được cấp hoặc thiếu điều kiện
        PDP-->>API: DENY
        API-->>M: Không tạo grant
    else Đủ điều kiện
        PDP-->>API: PERMIT
        API->>DB: Lưu grant với delegatorId=Mai, issuerId=Mai
        DB-->>API: Grant dg-501 đã commit
        API-->>M: Xác nhận grant
    end
    B->>API: GET R-17 sử dụng grant dg-501
    API->>IAM: Xác thực actor Bình, membership
    API->>DB: Nạp grant thật + report + quyền nguồn Mai
    DB-->>API: Dữ liệu đã xác minh
    API->>PDP: Bình / Mai / report.read / R-17 / context
    alt Grant sai/expired/revoked hoặc thiếu quyền
        PDP-->>API: DENY
        API-->>B: Không phát R-17
    else PERMIT
        PDP-->>API: PERMIT
        API-->>B: Chỉ dữ liệu R-17 được phép đọc
    end
```

**Trách nhiệm tách biệt:** grant-time chứng minh **nguồn của ủy quyền**; use-time chứng minh **người đang dùng và phạm vi tác động**. Không được bỏ bước use-time vì grant ID có vẻ hợp lệ hoặc khó đoán.

## 6. Cấp grant: delegator identity phải đến từ actor thực

Ví dụ API đơn giản:

```http
POST /tenants/A/reports/R-17/delegations
Content-Type: application/json

{
  "delegateUserId": "user-binh",
  "actions": ["report.read"],
  "durationHours": 72
}
```

Trong luồng **tự ủy quyền**, server phải lấy `delegatorId` từ **authenticated principal**. Body không cần và không được tự quyết định `delegatorId`.

```ts
// ĐÚNG VỀ NGUYÊN TẮC:
const principal = await authenticate(request);
const delegatorId = principal.id; // Không phải req.body.delegatorId.
```

Một lỗi nguy hiểm:

```ts
// SAI: attacker tự khai nguồn thẩm quyền.
await delegationRepository.create({
  delegatorPrincipalId: request.body.delegatorId,
  delegatePrincipalId: request.body.delegateUserId,
  action: request.body.action,
});
```

Không đủ chỉ kiểm tra `delegatorId` *có tồn tại* trong DB. User A có thể truyền một ID thật của admin B. Cần ràng buộc **người gửi yêu cầu** với danh tính delegator đã được xác minh hoặc **một action admin issue-on-behalf được phân quyền riêng**.

### Admin cấp thay delegator

Một workflow hỗ trợ có thể là:

```text
Actor: security-admin Hạnh
Delegator: Mai
Delegate: Bình
Issue action: delegation.issue_on_behalf
Approval: AR-51
Resource: R-17 / tenant A
```

Trong trường hợp này, `issuedBy=Hạnh` và `delegator=Mai`. Server phải xác minh **Hạnh có quyền admin cấp thay trên đúng tenant/resource**, approval/consent cần thiết và quyền nguồn của Mai; không biến việc Hạnh có role admin thành quyền tùy ý giả mạo tất cả delegator.

Audit cần giữ **cả ba danh tính**. Nếu hệ thống chưa có quy trình issue-on-behalf, **không hỗ trợ** client gửi delegatorId khác authenticated actor.

### Nhận grant: có cần consent từ delegate?

Một số hệ thống cho phép gán grant cho delegate mà không cần họ xác nhận; hệ thống khác yêu cầu delegate **accept**, xác nhận nghĩa vụ và thời hạn. Nếu có accept, phải xác thực đúng `delegatePrincipalId`; **accept không thể tự mở rộng actions/resource** đã được delegator cho phép.

Không nên tự coi người được nhận grant đã đồng ý chịu trách nhiệm pháp lý chỉ vì hệ thống lưu tên họ. Điều này là policy nghiệp vụ riêng.

## 7. Xử lý multi-tenant và scope tài nguyên

Bình là thành viên tenant A/P-10, nhận quyền read R-17. Nếu Bình cũng tham gia tenant B, quyền của Mai ở A **không tự xuất hiện** trong B.

| Yêu cầu | Kiểm tra cần thiết |
| --- | --- |
| Dùng grant A để đọc R-17/A | Actor Bình active ở A, grant đúng, Mai có quyền nguồn |
| Dùng grant A để đọc R-22/A | **DENY** nếu grant chỉ gắn R-17 |
| Dùng grant A để đọc R-17/B trùng ID | **DENY** vì tenant mismatch |
| Dùng grant A để export R-17/A | **DENY** nếu grant chỉ có `report.read` |
| Dùng grant A sau khi Bình rời tenant A | **DENY** nếu policy yêu cầu active membership |
| Dùng grant A sau khi Mai bị thu hồi quyền R-17 | **DENY** theo chính sách kiểm tra lại quyền nguồn |
| Dùng grant A khi R-17 chuyển P-20 | Đánh giá lại scope/quan hệ resource mới |
| Dùng grant A sau khi R-17 bị gắn restricted | Quy tắc classification/ABAC có thể **DENY** |

Một số sản phẩm hỗ trợ **cross-tenant delegation** với hợp đồng chia sẻ riêng. Cần cấp quyền cả ở phía nguồn và phía nhận, quản lý consent, resource classification, thời hạn và audit hai phía. Đây là **ngoại lệ được thiết kế tường minh**, không phải thêm `OR isDelegated` để bỏ qua tenant guard.

### Delegator thuộc nhiều tenant

Mai có role finance ở A và role viewer ở B. Khi tạo grant, quyền cần xác định ở **tenant của resource**. Đừng lấy “role cao nhất của Mai trên mọi tenant” để tạo một delegator entitlement không có phạm vi.

## 8. Dữ liệu và schema grant để giữ danh tính đáng tin

Giả định ứng dụng lưu báo cáo và grant trong database:

```text
reports(tenant_id, id, project_id, state, classification)
memberships(user_id, tenant_id, project_id, role, active)
delegation_grants(
  id, tenant_id, delegator_principal_id, delegate_principal_id,
  issued_by_principal_id, resource_type, resource_id,
  status, valid_from, expires_at, version, may_subdelegate
)
delegation_actions(grant_id, action)
```

DDL minh họa theo PostgreSQL:

```sql
CREATE TABLE delegation_grants (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  delegator_principal_id UUID NOT NULL,
  delegate_principal_id UUID NOT NULL,
  issued_by_principal_id UUID NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  may_subdelegate BOOLEAN NOT NULL DEFAULT FALSE,
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (expires_at > valid_from),
  CHECK (delegator_principal_id <> delegate_principal_id)
);

CREATE TABLE delegation_actions (
  grant_id UUID NOT NULL REFERENCES delegation_grants(id),
  action TEXT NOT NULL,
  PRIMARY KEY (grant_id, action)
);
```

Schema có thể bổ sung `approvalId`, `createdAt`, `revokedAt`, `revokedBy`, `sourcePolicyVersion`, `sessionBinding` và `chainParentGrantId` tùy nhu cầu. Các foreign key đúng tenant, constraints về resource type hoặc ownership có thể cần bảng chuyên biệt hay composite key, bởi `resource_type/resource_id` kiểu polymorphic không tự tạo một FK tới đúng bảng.

**Constraint không thay authorization**: một grant có delegator và delegate khác nhau chưa chứng minh người phát đã xác thực, có quyền cấp, hoặc tất cả IDs thuộc đúng tenant.

### Truy vấn grant theo đúng actor, action, resource và tenant

```sql
SELECT g.id, g.delegator_principal_id,
       g.delegate_principal_id, g.issued_by_principal_id,
       g.valid_from, g.expires_at, g.version
FROM delegation_grants AS g
JOIN delegation_actions AS a ON a.grant_id = g.id
JOIN reports AS r
  ON r.tenant_id = g.tenant_id
 AND r.id = g.resource_id
WHERE g.id = :grantId
  AND g.status = 'active'
  AND g.tenant_id = :verifiedTenantId
  AND g.delegate_principal_id = :authenticatedActorId
  AND g.resource_type = 'report'
  AND g.resource_id = :reportId
  AND a.action = :actualAction
  AND g.valid_from <= CURRENT_TIMESTAMP
  AND g.expires_at > CURRENT_TIMESTAMP;
```

Truy vấn này ràng buộc grant vào **actor thật và action thực**, nhưng **chưa đủ** để trả Permit. PDP vẫn cần xem membership của Bình và Mai, quyền nguồn hiện tại của Mai, resource/project/classification, MFA nếu có và chính sách có cho phép ủy quyền action đó hay không.

Lưu ý: `:actualAction` phải do **handler server xác định**, không phải giá trị `action=report.read` client tự khai khi đang gọi export.

### Không dùng OR để vô tình mở rộng grant

```sql
-- SAI: nhánh OR có thể bỏ qua ràng buộc actor/tenant.
WHERE g.tenant_id = :tenantId
  AND g.delegate_principal_id = :actorId
   OR g.delegator_principal_id = :actorId;
```

Một actor là delegator ở grant nào đó không có nghĩa họ được **sử dụng grant như delegate**. Không gom hai vai trò vào cùng điều kiện query mơ hồ.

## 9. TypeScript: model actor, delegator và delegation scope

Ví dụ policy cho **đọc và xuất báo cáo** trong tenant, không cho phép ủy quyền approve, share hoặc cấp role.

Giả định:

- `viewer` được `report.read`; `analyst` được `report.read` và `report.export`.
- Actor Bình và delegator Mai đều phải là member active ở tenant/project của report.
- Grant chỉ được dùng bởi **đúng delegate**, trên **đúng tenant và report**, trong thời hạn hiệu lực.
- Grant phải được tạo bởi một issuer hợp lệ qua luồng cấp quyền. Trong ví dụ cấp tự thân, `issuedByPrincipalId` là delegator.
- Delegator phải còn quyền nguồn hiện tại cho action; một user không thể chuyển giao quyền mà mình đã mất.
- Export chỉ được thực thi khi report `published`, không phải `restricted`, purpose đã được phê duyệt và delegate đã hoàn thành MFA đủ mới.
- Mặc định **không** cho subdelegation; grant không có hiệu lực với action lạ hoặc thiếu thuộc tính.

### 9.1. Kiểu dữ liệu

```ts
type DelegableAction = "report.read" | "report.export";
type Role = "viewer" | "analyst";
type Classification = "internal" | "restricted";

type AuthenticatedPrincipal = {
  id: string;
  // Được xây từ access token/session đã xác minh, không từ body.
  sessionId: string;
};

type VerifiedMembership = {
  principalId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
};

type Report = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: Classification;
  state: "draft" | "published";
};

type DelegationGrant = {
  id: string;
  tenantId: string;
  delegatorPrincipalId: string;
  delegatePrincipalId: string;
  issuedByPrincipalId: string;
  resourceType: "report";
  resourceId: string;
  actions: readonly DelegableAction[];
  status: "active" | "revoked";
  validFromMs: number;
  expiresAtMs: number;
  version: number;
  maySubdelegate: boolean;
};

type TrustedUseContext = {
  nowMs: number;
  // Không phải req.body.mfaVerifiedAtMs.
  delegateMfaVerifiedAtMs: number | null;
  approvedExportPurpose: boolean;
};

type Decision =
  | { effect: "PERMIT"; reason: "DELEGATION_VALID" }
  | { effect: "DENY"; reason: string };

const ROLE_ACTIONS: Record<Role, ReadonlySet<DelegableAction>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
};

const EXPORT_MFA_MAX_AGE_MS = 5 * 60 * 1000;
const deny = (reason: string): Decision => ({ effect: "DENY", reason });
```

TypeScript chỉ mô tả shape. Một object bị ép kiểu `as DelegationGrant` từ client **chưa có độ tin cậy**; grant phải được tải từ kho có thẩm quyền, có xác minh runtime và ràng buộc chống sửa/tráo.

### 9.2. Tính quyền nguồn của delegator

```ts
function hasCurrentSourceRight(
  delegator: VerifiedMembership,
  action: DelegableAction,
  report: Report,
): boolean {
  if (!delegator.active ||
      delegator.tenantId !== report.tenantId ||
      !delegator.projectIds.includes(report.projectId)) {
    return false;
  }
  if (ROLE_ACTIONS[delegator.role]?.has(action) !== true) {
    return false;
  }
  if (action === "report.export") {
    return report.state === "published" &&
      report.classification !== "restricted";
  }
  return true;
}
```

Đây là **điều kiện entitlement minh họa**, không thay thế toàn bộ object-level/ACL/ABAC của ứng dụng thực. Nếu quyền đọc còn phụ thuộc quan hệ owner, object grant hoặc classification, hàm phải áp các điều kiện đó. Không được chỉ vì `delegator.role=analyst` mà bỏ qua resource thật.

### 9.3. PDP khi delegate sử dụng grant

```ts
function authorizeDelegatedReportUse(input: {
  actor: AuthenticatedPrincipal | null;
  actorMembership: VerifiedMembership | null;
  delegatorMembership: VerifiedMembership | null;
  report: Report | null;
  grant: DelegationGrant | null;
  actionId: string;
  context: TrustedUseContext;
}): Decision {
  const {
    actor, actorMembership, delegatorMembership, report,
    grant, actionId, context,
  } = input;

  if (!actor || !actorMembership || !delegatorMembership ||
      !report || !grant) {
    return deny("TRUSTED_ATTRIBUTES_UNAVAILABLE");
  }

  // Deny by default: action thật phải thuộc registry cho phép delegation.
  if (actionId !== "report.read" && actionId !== "report.export") {
    return deny("ACTION_NOT_DELEGABLE");
  }
  const action: DelegableAction = actionId;

  if (!actorMembership.active || !delegatorMembership.active ||
      actorMembership.principalId !== actor.id ||
      delegatorMembership.principalId !== grant.delegatorPrincipalId) {
    return deny("IDENTITY_OR_MEMBERSHIP_INVALID");
  }
  if (grant.delegatePrincipalId !== actor.id ||
      grant.delegatorPrincipalId === actor.id) {
    return deny("DELEGATOR_DELEGATE_BINDING_INVALID");
  }

  if (grant.status !== "active" ||
      grant.resourceType !== "report" ||
      grant.resourceId !== report.id ||
      grant.tenantId !== report.tenantId ||
      actorMembership.tenantId !== report.tenantId ||
      delegatorMembership.tenantId !== report.tenantId) {
    return deny("TENANT_RESOURCE_OR_GRANT_MISMATCH");
  }

  if (!actorMembership.projectIds.includes(report.projectId) ||
      !delegatorMembership.projectIds.includes(report.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0 ||
      !Number.isSafeInteger(grant.validFromMs) ||
      !Number.isSafeInteger(grant.expiresAtMs) ||
      !Number.isSafeInteger(grant.version) || grant.version < 1 ||
      grant.validFromMs > context.nowMs ||
      context.nowMs >= grant.expiresAtMs ||
      grant.expiresAtMs <= grant.validFromMs) {
    return deny("GRANT_NOT_CURRENT");
  }
  if (grant.maySubdelegate || !grant.actions.includes(action)) {
    return deny("GRANT_ACTION_OR_CHAIN_DENIED");
  }

  if (!hasCurrentSourceRight(delegatorMembership, action, report)) {
    return deny("DELEGATOR_SOURCE_RIGHT_DENIED");
  }

  // Policy ví dụ chỉ chấp nhận grant do chính delegator phát.
  // Luồng issuer-admin cần evidence và policy riêng.
  if (grant.issuedByPrincipalId !== grant.delegatorPrincipalId) {
    return deny("ISSUER_NOT_SELF_DELEGATOR");
  }

  if (action === "report.export") {
    if (!context.approvedExportPurpose) {
      return deny("EXPORT_PURPOSE_NOT_APPROVED");
    }
    const at = context.delegateMfaVerifiedAtMs;
    if (at === null || !Number.isSafeInteger(at) ||
        at > context.nowMs ||
        context.nowMs - at > EXPORT_MFA_MAX_AGE_MS) {
      return deny("DELEGATE_RECENT_MFA_REQUIRED");
    }
  }

  return { effect: "PERMIT", reason: "DELEGATION_VALID" };
}
```

**Ý nghĩa của code:**

1. Actor được xác thực **là Bình**, không chuyển `actor.id` thành Mai.
2. `grant.delegatePrincipalId` phải bằng **actor.id thật** từ session.
3. `grant.delegatorPrincipalId` xác định ai đã ủy quyền; membership và quyền nguồn của người đó được kiểm tra lại.
4. Tenant/project/resource/action/expiry đều khớp; grant bị revoke không còn hiệu lực.
5. `report.export` đòi chính **Bình** hoàn thành MFA trong context được server xác minh.
6. Policy ví dụ từ chối grant do issuer khác delegator, vì chưa triển khai workflow admin issue-on-behalf.
7. Không cho subdelegation hoặc action nhạy cảm chưa được định nghĩa.

**Giới hạn có chủ đích:** `hasCurrentSourceRight` chưa kiểm tra ACL chi tiết hay trạng thái tài liệu khi đọc; triển khai thật phải bổ sung. `delegateMfaVerifiedAtMs` phải được verifier gắn đúng user/session; không dùng timestamp do client khai. Nếu chứng cứ quyền từ IDP/relationship store lỗi, PEP không được tự tạo membership rỗng rồi cố Permit.

### 9.4. PEP đọc báo cáo với grant

```ts
async function readDelegatedReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const grant = await delegationStore.findActiveById(
      request.params.grantId,
    );
    if (!grant) return forbidden();

    // Request URL chọn tenant/report; DB xác minh thật.
    const report = await reports.findOneScoped({
      tenantId: request.params.tenantId,
      reportId: request.params.reportId,
    });
    if (!report) return notFound();

    const actorMembership = await memberships.findActive({
      userId: principal.id, tenantId: report.tenantId,
    });
    const delegatorMembership = await memberships.findActive({
      userId: grant.delegatorPrincipalId, tenantId: report.tenantId,
    });
    // Khi dữ liệu quyền không đủ: từ chối, không thử "dùng role actor".
    const decision = authorizeDelegatedReportUse({
      actor: principal,
      actorMembership,
      delegatorMembership,
      report,
      grant,
      actionId: "report.read", // Do handler cố định.
      context: {
        nowMs: Date.now(),
        delegateMfaVerifiedAtMs: null,
        approvedExportPurpose: false,
      },
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // Chỉ phát projection có quyền; không trả raw report từ DB.
    const dto = await buildAuthorizedReportView({
      actorId: principal.id,
      delegatorId: grant.delegatorPrincipalId,
      report,
      action: "report.read",
    });
    await writeMandatoryDelegatedAccessAudit({
      actorId: principal.id,
      delegatorId: grant.delegatorPrincipalId,
      grantId: grant.id,
      issuerId: grant.issuedByPrincipalId,
      tenantId: report.tenantId,
      reportId: report.id,
      action: "report.read",
    });
    return ok(dto);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Không lộ dữ liệu khi lỗi.
  }
}
```

Đây là **pseudocode**, các helper phải được hiện thực ở server. Một triển khai production còn cần nạp resource/grant từ **nguồn nhất quán** theo độ rủi ro, kiểm tra trường dữ liệu nhạy cảm, chống cache Permit cũ và bảo đảm audit nghĩa vụ trước khi phát dữ liệu. `request.params.grantId` chỉ là selector; biết grant ID không có nghĩa được sử dụng grant.

## 10. TypeScript: tạo delegation đúng danh tính nguồn

Một endpoint tạo grant dùng nguyên tắc **self-delegation only** (Mai chỉ được tự phát grant trên quyền của chính Mai).

```ts
async function createReportDelegationEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const delegateId = parseUserId(request.body.delegateUserId);
  const action = parseDelegableAction(request.body.action);
  const durationHours = parseBoundedHours(request.body.durationHours);
  if (!delegateId || !action || durationHours === null) {
    return badRequest();
  }
  // Reject extra fields như delegatorId, issuerId, isAdmin, tenantId.
  if (!hasExactlyAllowedKeys(
    request.body, ["delegateUserId", "action", "durationHours"],
  )) return badRequest();

  if (delegateId === principal.id) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      const report = await tx.reports.findScopedForUpdate({
        tenantId: request.params.tenantId,
        reportId: request.params.reportId,
      });
      if (!report) return notFound();

      const delegator = await tx.memberships.findVerified({
        userId: principal.id,
        tenantId: report.tenantId,
      });
      const delegate = await tx.memberships.findVerified({
        userId: delegateId,
        tenantId: report.tenantId,
      });
      if (!delegator || !delegator.active ||
          delegator.principalId !== principal.id ||
          !delegate || !delegate.active ||
          delegate.principalId !== delegateId ||
          delegate.tenantId !== report.tenantId ||
          !delegate.projectIds.includes(report.projectId)) {
        return forbidden();
      }

      // Điều kiện nguồn bắt buộc, không phụ thuộc vào việc policy
      // bên dưới có xử lý flag sourceEntitled đúng hay không.
      const sourceEntitled = hasCurrentSourceRight(
        delegator, action, report,
      );
      if (!sourceEntitled) return forbidden();

      // Phải phân biệt canUse và canDelegate.
      const mayIssue = await tx.policies.canDelegate({
        principalId: principal.id,
        tenantId: report.tenantId,
        reportId: report.id,
        action,
        delegatorMembership: delegator,
        sourceEntitled,
      });
      if (!mayIssue) return forbidden();

      // Với action nhạy cảm, kiểm tra step-up/approval/consent
      // của người cấp nếu chính sách yêu cầu, không bỏ qua.
      const issueRequirementsSatisfied =
        await tx.policies.verifyIssueRequirements({
          actor: principal,
          action,
          report,
          delegateId,
        });
      if (!issueRequirementsSatisfied) return forbidden();

      const nowMs = Date.now();
      const expiresAtMs = nowMs + durationHours * 60 * 60 * 1000;
      const grantId = createSecureGrantId();

      await tx.delegations.insert({
        id: grantId,
        tenantId: report.tenantId,
        resourceType: "report",
        resourceId: report.id,
        delegatorPrincipalId: principal.id,
        delegatePrincipalId: delegateId,
        issuedByPrincipalId: principal.id,
        actions: [action],
        validFromMs: nowMs,
        expiresAtMs,
        maySubdelegate: false,
        status: "active",
        version: 1,
      });
      await tx.audit.insert({
        actorId: principal.id,
        delegatorId: principal.id,
        delegateId,
        grantId,
        action: "delegation.create",
        tenantId: report.tenantId,
        resourceId: report.id,
        delegatedAction: action,
        result: "SUCCESS",
      });
      return created({ grantId });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

Đây là **pseudocode**. `parseBoundedHours` phải kiểm tra số nguyên dương và giới hạn thời gian của tenant; `hasExactlyAllowedKeys` phải xử lý object/prototype một cách an toàn. `verifyIssueRequirements` phải thực thi MFA/approval/consent **từ nguồn có thẩm quyền**, không tin cờ `approved=true`. Mọi mutation liên quan quyền cần transaction/idempotency và quản trị policy theo phiên bản.

**Lưu ý quan trọng:** không nhận `delegatorPrincipalId` hoặc `issuedByPrincipalId` từ body ở endpoint này. Nếu muốn cấp grant thay người khác, phải có **endpoint và action riêng**, không nới lỏng hàm này bằng `if (actor.isAdmin) use body.delegatorId` mà thiếu review, approval và scope.

## 11. On-behalf-of và delegated identity trong service-to-service

Một hệ thống thực tế có thể gồm:

```text
Browser (Bình)
    -> API Gateway
      -> Report API
        -> Export Worker
          -> Object Storage
```

Report API có thể nhận một token hợp lệ của Bình, sau đó gọi worker bằng service credential. Trong log, phải phân biệt:

```text
current machine actor: service:report-worker
end-user delegate:    user-binh
delegator:            user-mai
grant:                dg-501
resource/action:      report:R-17 / report.export
tenant:               tenant-A
```

**Không thay thế tên gọi:** service account là actor của hop hiện tại, nhưng không tự trở thành chủ thể con người độc lập được Mai ủy quyền. Worker phải xác minh rằng request đến từ service tin cậy và có **delegated task authorization** hợp lệ.

### Tránh confused deputy

Một attacker có thể gọi một API nội bộ có quyền DB rất rộng, truyền `tenantId=B` và `delegatorId=admin-B` để backend dùng service credential đọc dữ liệu B.

Kiểm soát:

1. Gateway và service xác thực **bên gọi thực** (end user + service hop).
2. Delegation evidence được xác minh, không chỉ nhận header `X-User` hoặc `On-Behalf-Of` từ mạng ngoài.
3. Resource, tenant, action, audience và thời hạn được ràng buộc trên mỗi hop.
4. Worker chỉ nhận job từ nguồn tin cậy, có chữ ký/ủy quyền phù hợp; queue payload không tự là permission.
5. Service account quyền rộng không bypass PEP của tài nguyên và người dùng được đại diện.
6. Logs/audit ghi actor service, delegate và delegator, tránh quy mọi hành vi cho một ID duy nhất.

### Delegation chain nhiều cấp

Nếu Mai ủy quyền cho Bình rồi Bình muốn ủy quyền tiếp cho An:

```text
Mai ->[report.read R-17] Bình
Bình ->[report.read R-17] An
```

**Mặc định nên từ chối** nếu grant đầu không cho phép subdelegation. Nếu sản phẩm hỗ trợ, mỗi hop cần:

- Bằng chứng cạnh/hop hợp lệ và người tạo cạnh đó đã được phép ủy quyền tiếp.
- Scope action/resource/tenant ở hop sau **không rộng hơn** hop trước.
- Tổng thời hạn không vượt thời hạn grant nguồn.
- Giới hạn độ sâu, kiểm tra vòng lặp/cycle và tránh grant tự quay về cùng principal.
- Cơ chế revoke grant nguồn kéo theo vô hiệu hóa quyền dẫn xuất theo chính sách.
- Đủ thông tin để audit **original delegator**, từng issuer/delegate và actor hiện tại.

Không được suy rằng Bình **trở thành delegator nguồn có mọi quyền** chỉ vì một grant read của Mai. Ở chuỗi nhiều cấp, cần định nghĩa rõ **người cấp cạnh hiện tại** và **nguồn authority gốc**; nếu không, một cấp trung gian có thể vô tình nới scope.

## 12. SoD: delegator identity không được dùng để tự phê duyệt

Maker-checker yêu cầu người phê duyệt độc lập với người lập/sửa nội dung trọng yếu. Delegation không được biến thành cách **rửa danh tính** để vượt Separation of Duties.

Ví dụ:

```text
Mai tạo invoice I-17.
Mai ủy quyền cho Bình thao tác trên I-17.
Bình gửi approve, "on behalf of Mai".
```

Nếu policy cấm Mai tự duyệt, việc Bình hành động nhân danh Mai **có thể vẫn không đáp ứng độc lập** theo mô hình ủy quyền. Với thao tác có trách nhiệm phê duyệt cá nhân, tổ chức có thể **cấm delegation hoàn toàn**.

Một policy SoD an toàn cần xem:

- **Maker/submitter/material editor** của revision đang được duyệt.
- **Actor thật** của request.
- **Delegator / represented principal** trong chuỗi.
- **Verified human identity** nếu một người có nhiều account.
- Quan hệ proxy/ủy quyền và các quy tắc độc lập theo nghiệp vụ.

Nếu một action được phép ủy quyền, kiểm tra `actor != maker` đơn giản chưa đủ. Cần xét identity của cả bên ủy quyền, bên thực thi và những người được đại diện, theo policy có thẩm quyền. Không để token mới với `sub=Bình` làm biến mất lịch sử Mai là maker.

## 13. Vòng đời delegator: đổi role, rời tenant, bị vô hiệu hóa

Delegation chỉ an toàn nếu hệ thống xử lý biến động danh tính và quyền nguồn:

| Sự kiện | Điều cần làm |
| --- | --- |
| Mai mất quyền `report.read` trên R-17 | Grant dựa trên quyền Mai phải mất hiệu lực theo policy use-time/revocation |
| Mai rời tenant A | Không cho tiếp tục dùng quyền nguồn không còn hợp lệ |
| Mai đổi tên/email | ID ổn định giữ nguyên; audit hiển thị tên mới có thể khác tên lịch sử |
| Tài khoản Mai bị deactivate | Kiểm tra quy tắc dừng delegation, xử lý job và grant còn tồn |
| Bình rời tenant A | Từ chối dùng grant nếu delegate membership active là bắt buộc |
| Grant hết hạn | Không Permit; không tự gia hạn bằng request của delegate |
| Mai tự revoke grant | Ngăn dùng grant sau mốc hiệu lực đã cam kết |
| Tài liệu chuyển project/tenant | Đánh giá lại scope/grant và có thể invalidate |
| Policy thay đổi action delegable | Kiểm tra lại theo phiên bản/quy tắc hiệu lực |
| Service/IdP không khả dụng | Không tự coi `delegatorIdentityValid=true` |

Nếu người khác tiếp quản tài khoản hoặc user ID được tái sử dụng sau khi xóa, grant cũ có thể vô tình áp cho principal mới. **ID an ninh không nên được tái sử dụng**; nếu phải migration identity, cần có quy trình liên kết an toàn, thu hồi và audit.

### Revoke grant và cache

Một cache `canActFor(Bình, Mai, R-17)=true` có thể còn sau khi Mai revoke. Với quyền nhạy cảm, cần TTL phù hợp, invalidation, version/epoch hoặc **revocation fence** ở PEP. JWT/capability có thời hạn dài không tự bị xóa chỉ vì một row database thay đổi.

Không tuyên bố “revoke lập tức ở mọi hệ thống” nếu worker, cache, policy graph hoặc signed URL còn có thể cấp quyền từ bản cũ. Định nghĩa và kiểm thử **thời điểm hiệu lực của thu hồi**.

## 14. List, search, export, cache và file tải xuống

Grant read một báo cáo không tự cấp quyền xem **mọi báo cáo trong cùng dự án**. Các đường dữ liệu gián tiếp phải giữ đúng identity binding:

| Đường | Rủi ro | Kiểm soát |
| --- | --- | --- |
| `GET /reports/R-17` | Thay report ID để đọc R-18 | Grant khớp resource và actor |
| `GET /reports` | Liệt kê cả tài nguyên không được delegate | Filter tập resource theo grant và quyền khác |
| Search/index | Snippet từ report không được quyền | Tenant, object, field, delegated action scope |
| `COUNT(*)`/aggregate | Lộ số lượng/giá trị ngoài phạm vi | Policy cho aggregate và scope |
| `POST /export` | Dùng grant read để xuất tệp | Quyền export riêng, MFA/purpose/audit |
| Bulk export | Một grant R-17 bị dùng cho R-17..R-100 | Kiểm tra từng resource/action, contract batch |
| GraphQL | Nested resolver bỏ qua relation | PEP tại từng resource/field |
| Cache | Tái dùng DTO của delegator cho delegate | Cache key/scope/policy/field, projection lại |
| Background worker | Quyền tại enqueue đã hết trước lúc chạy | Đánh giá lại hoặc task grant riêng theo policy |
| Signed URL | Link còn dùng sau revoke | TTL, audience/scope và cơ chế revocation phù hợp |
| Audit | Chỉ ghi `delegatorId`, quên actor | Ghi cả actor, delegator, issuer và grant |

**Delegation không miễn trừ field-level authorization.** Nếu Mai được đọc phiên bản đã che số tài khoản, Bình không được xem số tài khoản gốc chỉ vì họ có grant read. PEP phải áp masking/projection đúng với quyền được ủy quyền và chính sách dữ liệu.

## 15. Audit: ai làm gì dưới thẩm quyền của ai?

Log truy cập delegated cần phân biệt **actor trực tiếp**, **nguồn thẩm quyền**, **issuer**, **delegate** và **target**:

```json
{
  "eventType": "DELEGATED_ACCESS_DECIDED",
  "actorPrincipalId": "user-binh",
  "delegatorPrincipalId": "user-mai",
  "delegatePrincipalId": "user-binh",
  "issuedByPrincipalId": "user-mai",
  "grantId": "dg-501",
  "tenantId": "tenant-A",
  "resourceType": "report",
  "resourceId": "R-17",
  "action": "report.read",
  "decision": "PERMIT",
  "reasonCode": "DELEGATION_VALID",
  "grantVersion": 1,
  "policyVersion": "delegation-v4",
  "correlationId": "req-1901"
}
```

Trong hệ thống nhiều hop, có thể thêm `serviceActorId`, `originalInitiatorId` và chain ID có kiểm soát. Không ghi raw access token, session cookie, chữ ký, recovery code hoặc toàn bộ nội dung báo cáo.

### Các event cần phân biệt

```text
DELEGATION_REQUESTED
DELEGATION_ISSUED
DELEGATION_ACCEPTED       // Nếu policy yêu cầu accept.
DELEGATED_ACCESS_DENIED
DELEGATED_ACCESS_PERMITTED
DELEGATED_ACTION_COMMITTED
DELEGATION_REVOKED
DELEGATION_EXPIRED
DELEGATION_SYNC_FAILED
```

**PERMIT không có nghĩa nghiệp vụ đã thành công**: ví dụ quyền export được cho phép nhưng tạo file bị lỗi. Audit phải tách decision và business outcome, tránh ghi sự kiện “file đã xuất” khi mới thông qua policy.

Nếu một admin issued grant thay Mai, đừng ghi `issuedBy=Mai` cho đẹp lịch sử. Tính minh bạch về issuer là điều kiện để điều tra việc cấp quyền không đúng thẩm quyền.

## 16. Những lỗ hổng phổ biến về delegator identity

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Tin `delegatorId` trong body | User tự nhận quyền của admin | Self-delegation lấy ID từ principal đã xác thực |
| Tin `X-On-Behalf-Of` | Bypass grant bằng header | Dùng như selector rồi xác minh grant |
| Dùng email làm identity key | Trùng/đổi/tái sử dụng địa chỉ | Stable principal ID theo namespace |
| Chỉ kiểm tra token chữ ký, bỏ audience | Token service khác được lạm dụng | Verify issuer/audience/purpose/expiry |
| Đổi `request.user` thành delegator | Mất actor thật, bypass SoD/audit | Giữ actor và delegator riêng |
| Không lưu `issuedBy` | Admin cấp thay nhưng giả như delegator tự cấp | Audit issuer khác delegator |
| Có grant ID nghĩa là có quyền | Attacker dùng grant bị lộ | Bind delegate actor, action, tenant, resource |
| Grant read được dùng cho export/approve | Leo thang action | Exact action allowlist |
| Bỏ quyền nguồn tại use-time | Grant sống sau khi role delegator đã thu hồi | Recheck hoặc authority epoch theo policy |
| Grant vượt tenant của resource | Cross-tenant data leak | Tenant isolation hai phía |
| Chỉ kiểm tra role, bỏ report ID | BOLA/IDOR | Object-level và relation đúng |
| Cho subdelegation mặc định | Chain mở rộng vô hạn | Mặc định deny, scope attenuation và depth |
| Worker tin queue payload | Confused deputy qua service account | Auth job + delegated task authorization |
| Dùng grant trong MFA của delegator | Delegate bỏ step-up cá nhân | Kiểm tra context/assurance của actor thực |
| Dùng delegator để bypass maker-checker | Self-approval qua proxy | SoD trên actor + represented identities |
| Dùng quyền owner để delegate mọi action | Bỏ classification/export restrictions | Delegable permission độc lập |
| Cache không được vô hiệu hóa | Quyền cũ tồn tại sau revoke | Invalidation/version/revocation fence |
| Cập nhật grant khi không audit | Mất truy vết | Transaction/outbox và event phân biệt |
| Lỗi IdP/PDP thì fallback vào delegator ID | Fail-open | Không thực thi khi không chứng minh được grant |
| Body thay status/revokedAt/version | Client can thiệp vòng đời grant | Server-owned fields và conditional update |

## 17. Kiểm thử Delegator identity

Thiết kế fixture có **hai tenant, nhiều role, hai report và grant trùng resource ID** để phát hiện sai ranh giới.

```text
Tenant A / Project P-10:
  Mai: analyst active; được read và export R-17
  Bình: viewer active; là delegate trong grant dg-501
  Lan: viewer active; không phải delegate
  Hạnh: security-admin active; chưa có issue-on-behalf flow
  R-17: published, internal
  R-18: published, internal

Tenant B / Project P-10:
  Mai-B: analyst, principal khác Mai tenant A
  R-17: published, internal (ID trùng ở tenant B)

Grant dg-501:
  delegator=Mai/A, delegate=Bình/A, issuer=Mai/A
  tenant=A, resource=R-17, actions={report.read}
  active, valid trong 3 ngày, maySubdelegate=false
```

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Bình dùng dg-501 để đọc R-17/A | **PERMIT** nếu điều kiện khác đúng |
| 2 | Lan dùng grant ID dg-501 của Bình | **DENY** vì actor khác delegate |
| 3 | Bình đổi `delegatorId=Hạnh` trong JSON | Không làm thay đổi grant thật |
| 4 | Lan gọi create grant với `delegatorId=Mai` | Từ chối field hoặc chỉ cấp từ Lan theo contract |
| 5 | Bình dùng dg-501 đọc R-18/A | **DENY** vì resource khác |
| 6 | Bình dùng dg-501 đọc R-17/B trùng ID | **DENY** vì tenant khác |
| 7 | Bình dùng dg-501 cho `report.export` | **DENY** vì action không nằm trong grant |
| 8 | Bình dùng dg-501 cho `report.approve` | **DENY**; action không delegable |
| 9 | Mai bị thu hồi quyền read R-17 trước khi Bình dùng | **DENY** theo policy source recheck |
| 10 | Bình bị xóa membership A | **DENY** |
| 11 | Mai bị deactivate/rời A | **DENY** |
| 12 | Grant hết hạn | **DENY** |
| 13 | Grant chưa tới validFrom | **DENY** |
| 14 | Grant revoked | **DENY** |
| 15 | Grant còn active nhưng version/cấu hình bất thường | Không auto-Permit |
| 16 | Grant issuer khác Mai trong self-issue policy | **DENY** hoặc workflow admin riêng |
| 17 | Hạnh cố issue-on-behalf bằng endpoint self-issue | **DENY** |
| 18 | Admin issue-on-behalf được duyệt, actor khác delegator | Chỉ Permit trong workflow riêng có audit issuer |
| 19 | Mai grant `report.export` sau khi mất quyền export | Không tạo grant |
| 20 | Mai grant read đến hạn vượt max policy | Từ chối/giới hạn thời gian rõ ràng |
| 21 | Request create có `isAdmin=true` | Không tăng thẩm quyền |
| 22 | Bình tự gửi `X-On-Behalf-Of=Mai` mà không có grant | **DENY** |
| 23 | Token dành cho audience khác | Không xác thực để dùng grant |
| 24 | Token hết hạn nhưng body có delegator hợp lệ | **DENY** |
| 25 | ID user/email được tái sử dụng | Không cho grant cũ tự áp principal mới |
| 26 | R-17 chuyển P-20, Bình chỉ ở P-10 | **DENY** |
| 27 | R-17 chuyển sang classification restricted | Quyền đọc/xuất theo policy mới; không dùng grant vượt hạn chế |
| 28 | Mai giao Bình grant read; Bình ủy quyền tiếp An | **DENY** vì maySubdelegate=false |
| 29 | Có chain được phép nhưng hop sau cấp rộng hơn | **DENY** |
| 30 | Cache quyền vẫn nhớ grant sau revoke | Không Permit trái hợp đồng thu hồi |
| 31 | Worker đọc job có `delegator=Mai` do client tự gửi | Không coi payload là grant |
| 32 | Worker chạy sau khi dg-501 hết hạn | Không thực thi theo policy thời điểm chạy |
| 33 | GraphQL resolver trả field restricted ngoài grant | Không rò dữ liệu |
| 34 | Bulk export chứa R-17 và R-18 | Không dùng grant R-17 để xuất R-18 |
| 35 | Mai là maker, Bình approve “on behalf of Mai” | **DENY** nếu SoD/policy cấm |
| 36 | Một người dùng hai account tạo + dùng grant để tự duyệt | Kiểm tra verified human identity nếu policy đòi |
| 37 | Grant store/IdP timeout | **Fail closed**; không dùng header fallback |
| 38 | PDP trả NOT_APPLICABLE/INDETERMINATE | Không thực thi |
| 39 | Audit insert bắt buộc lỗi trong giao dịch cấp grant | Rollback, grant không được cấp |
| 40 | Grant revoke đồng thời với request dùng | Tôn trọng mốc nhất quán/thu hồi đã cam kết |
| 41 | Search/list dùng grant R-17 | Không liệt kê R-18 |
| 42 | Response cache của Mai được phát cho Bình | Không lộ field ngoài quyền của delegate |
| 43 | Signed URL R-17 được xin từ Bình sau revoke | Không cấp URL từ grant đã hết |
| 44 | Bình có viewer role trực tiếp sau grant revoke | Có thể vẫn đọc bằng **quyền độc lập**, không do grant |
| 45 | Audit ghi mỗi Mai nhưng không ghi Bình | Test phải phát hiện thiếu actor |
| 46 | Admin A cố dùng issuer role để cấp grant ở B | **DENY** cross-tenant |

### Pseudocode test tích hợp

```ts
test("không được tự khai delegatorId của người khác", async () => {
  const response = await api.post(
    "/tenants/A/reports/R-17/delegations",
  ).asUser("user-lan")
   .withBody({
     delegateUserId: "user-lan",
     delegatorId: "user-mai",
     action: "report.read",
     durationHours: 24,
   });

  expect(response.status).not.toBe(201);
  expect(await grants.countIssuedFor("user-mai", "R-17")).toBe(0);
});

test("grant bị lộ ID không thể sử dụng bởi user khác", async () => {
  const response = await api.get(
    "/tenants/A/reports/R-17/delegated/dg-501",
  ).asUser("user-lan");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("R-17-secret");
});

test("delegator mất quyền thì delegate không được mượn quyền cũ",
  async () => {
    await roles.revokeAction("user-mai", "report.read", "R-17");
    const response = await api.get(
      "/tenants/A/reports/R-17/delegated/dg-501",
    ).asUser("user-binh");

    expect(response.status).not.toBe(200);
    expect(response.body).not.toContain("R-17-secret");
  }
);

test("read grant không cấp export", async () => {
  const response = await api.post(
    "/tenants/A/reports/R-17/export",
  ).asUser("user-binh")
   .withHeader("X-Delegation-Grant", "dg-501");

  expect(response.status).not.toBe(200);
  expect(await exports.countFor("R-17")).toBe(0);
});
```

Đây là **pseudocode**, helper/route có thể khác hệ thống thật. Nếu Bình có role viewer trực tiếp, test “delegator mất quyền thì Bình không được đọc” phải **ép request dùng đúng delegation path**, hoặc fixture không cho Bình có quyền read độc lập. Không nhầm việc **delegation bị từ chối** với việc mọi nguồn quyền khác cũng bị từ chối.

## 18. Bài tập tình huống: người quản lý ủy quyền theo tenant

Một nền tảng quản lý đơn hàng có dữ liệu:

- Tenant A gồm dự án P-1 và P-2; tenant B gồm P-1 khác.
- Mai là manager tenant A/P-1, có quyền `order.read` và `order.update` trên O-10; không có `order.approve`.
- Bình là analyst tenant A/P-1.
- Lan là auditor tenant A/P-2.
- An là manager tenant B/P-1.
- Grant G-10 do Mai tự cấp Bình, chỉ cho `order.read` trên O-10/A trong hai ngày, không cho ủy quyền tiếp.
- Mai bị thu hồi quyền `order.read` sau ngày đầu, trước khi Bình sử dụng grant lần tiếp theo.

| Yêu cầu | Kết quả gợi ý |
| --- | --- |
| Bình dùng G-10 đọc O-10/A trước khi Mai mất quyền | **ALLOW** nếu các điều kiện khác đủ |
| Bình dùng G-10 sửa O-10/A | **DENY** vì grant không có `order.update` |
| Bình dùng G-10 đọc O-20/A | **DENY** vì resource khác |
| Bình dùng G-10 đọc O-10/B trùng ID | **DENY** vì tenant khác |
| Bình dùng G-10 sau khi Mai mất quyền đọc O-10 | **DENY** theo policy kiểm tra quyền nguồn |
| Lan/P-2 dùng grant ID G-10 của Bình | **DENY** vì actor khác delegate và scope |
| Bình gửi `delegatorId=An` để đọc O-10/B | Không tự đổi nguồn ủy quyền |
| Mai ủy quyền `order.approve` dù Mai không có quyền | **DENY** tại grant-time |
| Bình thử ủy quyền tiếp cho Lan | **DENY** vì subdelegation không được cho phép |
| Support admin A phát grant mang danh Mai không có approval | **DENY** nếu workflow cần approval |
| Backend mất kết nối delegation store | **Không đọc/sửa theo delegation**, fail closed |
| Mai thu hồi G-10, Bình còn role khác cho phép đọc O-10 | Có thể đọc bằng quyền độc lập, **không qua G-10** |

**Câu hỏi 1:** Nếu người vận hành Hạnh được phép tạo grant thay Mai theo quy trình được duyệt, audit nên ghi `issuedBy` là ai?

**Trả lời:** `issuedBy=Hạnh`, `delegator=Mai` và `delegate=Bình`, kèm approval, tenant/resource/action, grant ID, thời điểm và policy version. Đừng ghi Mai là người thực hiện yêu cầu nếu Mai không trực tiếp gửi.

**Câu hỏi 2:** Tại sao `request.user = delegator` là một cách thiết kế nguy hiểm khi xử lý delegated request?

**Trả lời:** Nó có thể che danh tính **actor thực**, làm sai audit, bỏ qua hạn chế của delegate, mở đường confused-deputy và vi phạm maker-checker. Phải giữ **actor, delegator, issuer và delegated authority** như các thành phần riêng được xác minh, rồi đưa tất cả vào quyết định.

### Bài luyện tập thiết kế

Thiết kế tối thiểu một `DelegationGrant` cho `order.read` trong tenant A với các trường:

```text
grantId, tenantId, delegatorPrincipalId, delegatePrincipalId,
issuedByPrincipalId, resourceType, resourceId, action,
validFrom, expiresAt, status, version, maySubdelegate
```

Hãy mô tả:

1. Những trường nào phải được **server-owned**?
2. Khi tạo grant, làm thế nào chứng minh `delegatorPrincipalId` là **người đã thực sự ủy quyền**?
3. Trong workflow admin issue-on-behalf, danh tính nào khác delegator?
4. Khi use-time, phải so `delegatePrincipalId` với identity nào từ request?
5. Khi delegator mất quyền gốc, điều gì xảy ra theo policy đã chọn?
6. Làm sao tránh grant A bị dùng ở tenant B có cùng resource ID?
7. Nếu subdelegation được bật, làm sao giới hạn phạm vi của từng hop?
8. Audit và kiểm thử nào phát hiện một service tự lấy quyền dưới tên delegator?

Một phương án phù hợp phải có **identity binding mạnh, scope hẹp, re-evaluation/revocation rõ, PEP ở server và audit đầy đủ provenance**.

## Ghi nhớ

**Delegator identity** là danh tính **được xác minh của chủ thể làm nguồn cho quyền ủy quyền**, không phải một chuỗi ID do client tự khai. Cần giữ riêng **delegator, delegate, authenticated actor, grant issuer, approver và chủ thể được đại diện**. Ở lúc cấp grant phải chứng minh đúng người/phạm vi/quyền có thể ủy quyền; ở lúc dùng phải ràng grant với **đúng actor, tenant, resource, action, thời hạn và quyền nguồn đang có hiệu lực**. Delegation không tự vượt RBAC, ABAC, object-level authorization, tenant isolation, MFA hay Separation of Duties. Không dùng header `on-behalf-of` hoặc service account để giả danh; không cho subdelegation mặc định; phải xử lý revoke/cache/worker và audit các danh tính chính xác. Nếu không chứng minh được nguồn quyền hoặc grant hợp lệ, hãy **deny by default và fail closed**.
