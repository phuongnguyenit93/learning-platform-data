# Delegation scope

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **delegation scope** là tập giới hạn mà một chủ thể được phép **ủy quyền** cho chủ thể khác, không phải cơ chế biến người nhận thành chính người cấp quyền.
2. Mô hình hóa phạm vi theo **tenant, resource/object, action, field, thời hạn, audience, mục đích và điều kiện ngữ cảnh**; phân biệt phạm vi xin cấp, phạm vi được cấp và phạm vi hiệu lực khi thực thi.
3. Áp dụng nguyên tắc **không khuếch đại đặc quyền (no privilege amplification)**: grant không rộng hơn quyền có thể ủy quyền của grantor và chính sách; không dùng role, token hoặc dữ liệu do client tự khai làm nguồn cấp quyền.
4. Thiết kế thực thi **server-side PEP/PDP**, RBAC/ABAC/ACL, tenant isolation, xử lý chain/re-delegation, worker **on-behalf-of**, thời hạn, thu hồi và kiểm toán.
5. Viết ví dụ TypeScript, phân tích các lỗi **confused deputy**, scope confusion, cross-tenant, BOLA/IDOR, stale grant và xây dựng ma trận kiểm thử.

## 1. Delegation scope là gì?

**Delegation (ủy quyền)** là việc một chủ thể (**grantor**, người cấp) cho một chủ thể khác (**grantee/delegate**, người nhận) thực hiện **một số hành động xác định** dưới những điều kiện được chính sách cho phép. **Delegation scope** mô tả **ranh giới chính xác** của quyền được trao.

Ví dụ một nền tảng báo cáo đa tenant:

- Lan là editor tenant **North** và sở hữu báo cáo **R17**.
- Lan muốn Bình hỗ trợ kiểm tra nội dung R17 trong hai giờ.
- Chính sách cho phép Lan ủy quyền cho Bình **`report:read` trên R17**, chỉ trong tenant North, qua API báo cáo, không có quyền xuất file, sửa, chia sẻ hay chuyển tiếp grant.
- Bình có thể đọc R17 **qua grant đang hợp lệ**, nhưng không thể đọc R18, xuất R17, hay dùng grant ở tenant South.

```text
Grantor: user:lan (editor@North, owner R17)
Grantee: user:binh (viewer@North)
Resource: report:R17@North
Actions: [report:read]
Audience: report-api
Valid: [10:00, 12:00) theo đồng hồ server
CanReDelegate: false

Request: Bình đọc R17 tại North ở 11:00 qua report-api
  -> có thể PERMIT sau khi xác minh toàn bộ facts

Request: Bình export R17 / đọc R18 / truy cập ở South
  -> DENY; không nằm trong scope
```

**Một grant chỉ tạo khả năng yêu cầu quyền trong phạm vi được cấp; nó không bảo đảm mọi request đều được phép.** Account có thể bị khóa, tenant bị đình chỉ, object đổi owner, role của grantor bị thu hồi hoặc ngữ cảnh không còn đáp ứng policy.

## 2. Phân biệt các chủ thể và nguồn quyền

| Thuật ngữ | Vai trò | Bằng chứng đáng tin |
| --- | --- | --- |
| **Grantor** | Người có quyền và được phép ủy quyền một phần quyền | Identity + membership + ownership/ACL + permission `delegate` lấy từ server |
| **Grantee / delegate** | Người nhận quyền giới hạn | User/service identity đã xác thực; grant binding chính xác |
| **Actor** | Chủ thể **đang gọi request hiện tại** | Session, token hoặc workload identity đã xác minh |
| **Resource owner** | Chủ sở hữu tài nguyên được nhắm tới | Bản ghi đối tượng trong DB có tenant scope |
| **Executor** | Service/worker thực thi tác vụ | Workload principal xác thực riêng |
| **Approver** | Người duyệt grant nếu policy yêu cầu | Approval record còn hiệu lực từ hệ thống có thẩm quyền |
| **PAP** | Quản lý policy và giới hạn ủy quyền | Catalog permission, grant ceilings, quy trình và version |

Không đánh đồng:

- **Grantor** với **actor hiện tại**: Lan tạo grant ở T1, nhưng Bình là actor khi đọc ở T2.
- **Grantee** với **executor**: job có thể thực thi bằng service account, nhưng job được tạo để phục vụ Bình.
- **Resource owner** với **tenant admin**: quản trị tenant không tự có quyền ủy quyền dữ liệu riêng tư của mọi thành viên.
- **Người sở hữu quyền** với **người được phép chuyển tiếp quyền**: có `report:read` không có nghĩa được `report:delegate`.

**Impersonation không đồng nghĩa delegation.** Một service “giả làm Lan” bằng cách đổi `actorId` sẽ xóa ranh giới giữa người yêu cầu và người thực thi; delegation đúng phải giữ **provenance**: ai cấp, ai sử dụng, trên tài nguyên nào, vì mục đích gì.

## 3. Quyền trực tiếp, ACL, role và delegated grant khác nhau ra sao?

| Cơ chế | Điển hình | Cần kiểm tra |
| --- | --- | --- |
| **RBAC** | `editor@North` có thể sửa báo cáo thuộc quyền | Role có tenant scope, active/expiry |
| **ACL / quyền cấp đối tượng** | Bình được liệt kê `read` trên R17 | Grant gắn đúng resource và principal |
| **ABAC** | Chỉ đọc khi document active, account hợp lệ, MFA/thiết bị nếu cần | Thuộc tính tin cậy và còn mới |
| **Delegation** | Lan cấp Bình quyền `report:read` R17 đến 12:00 | Grantor được phép cấp, grantee đúng, action/resource/tenant/time/audience khớp |
| **OAuth scope** | Token có chuỗi `reports.read` | Token hợp lệ và scope là **giới hạn API**, chưa chứng minh được đọc R17 |
| **Workload permission** | Worker được thực thi `report-export-worker:execute` | Workload scope, job record và quyền người yêu cầu nếu chạy on-behalf-of |

Một permission có thể được biểu diễn trong ACL hoặc bảng delegation tùy thiết kế. Khác biệt quan trọng trong bài này là **provenance, tính giới hạn, khả năng thu hồi và việc đánh giá lại quyền gốc**. Một grant trong bảng được ký/định danh hợp lệ vẫn phải được kiểm tra theo policy hiệu lực.

## 4. Mô hình scope nhiều chiều

Một delegation không nên chỉ có `role=editor` hoặc `canAccess=true`. Hãy xem scope như một tập giới hạn:

| Chiều | Ví dụ | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Tenant** | `North` | Dùng quyền North để đọc South |
| **Resource type** | `report` | Dùng grant báo cáo cho invoice/nhân sự |
| **Resource ID / tập đối tượng** | `R17` hoặc tập được server duyệt | Đọc R18 chỉ bằng thay ID (BOLA) |
| **Action** | `report:read` | Từ đọc chuyển thành export/update/delete |
| **Field/column** | Chỉ dữ liệu tổng hợp, ẩn lương/PII | Rò field nhạy cảm qua response/export |
| **Row/filter** | Chỉ một tập record được duyệt | “Read” trở thành tải toàn bộ dữ liệu |
| **Not-before / expiry** | `10:00 ≤ now < 12:00` | Grant tồn tại vô hạn |
| **Audience/service** | `report-api` | Token dùng lại ở API quản trị hoặc môi trường khác |
| **Environment/context** | Production, MFA mới, thiết bị đạt yêu cầu | Dùng grant ở context không phù hợp |
| **Purpose/workflow** | Xem phục vụ review R17 | Mượn grant cho xử lý sai mục đích |
| **Quota/limit** | Tối đa 20 lần đọc, không bulk export | Tăng quy mô truy xuất quá nhu cầu |
| **Delegation depth** | `0` (không được cấp tiếp) | Tạo chuỗi grant không kiểm soát |

Không phải ứng dụng nào cũng cần đủ các chiều; nhưng **mọi chiều có ảnh hưởng tới quyền phải được xác định rõ và kiểm thử**. Nếu policy không quy định delegation cho một resource/action, lựa chọn an toàn là **không cấp**.

### Phạm vi xin cấp, được cấp và hiệu lực

```text
requestedScope    = người dùng muốn cấp
grantableScope    = quyền grantor thực sự được phép ủy quyền
policyCeiling     = giới hạn do PAP/tenant/resource/context áp
storedGrantScope  = phạm vi được server chấp thuận và ghi lại
liveConditions    = quyền và điều kiện còn hiệu lực lúc sử dụng

effectiveScope =
  storedGrantScope
  INTERSECT grantableScope
  INTERSECT policyCeiling
  INTERSECT liveConditions
```

Đây là **mô hình tư duy**, không phải công thức tự động để engine xử lý mọi loại attribute. Với boolean permission, `PERMIT` chỉ có khi request khớp **tất cả** điều kiện cần. Khi một nguồn dữ kiện bắt buộc không khả dụng, không được lấy tập scope rộng hơn để thay thế.

## 5. Nguyên tắc không khuếch đại đặc quyền

**Delegation không được cấp thứ mà grantor không có quyền ủy quyền.** Thậm chí grantor có quyền sử dụng chức năng chưa chắc có quyền **cấp lại** chức năng đó.

Ví dụ:

| Quyền của Lan | Lan xin cấp Bình | Kết quả theo policy minh họa |
| --- | --- | --- |
| Owner R17, editor North, có `report:delegate-read` | Đọc R17 trong 2 giờ | Có thể `PERMIT` |
| Được đọc R17 nhưng không có `delegate-read` | Đọc R17 | `DENY` |
| Owner R17 nhưng không được export dữ liệu PII | `report:export` R17 | `DENY` |
| Owner R17, không sở hữu R18 và không có grantable ACL | Đọc R18 | `DENY` |
| Editor ở North | Đọc R17 với tenant South | `DENY` |
| Được cấp grant đọc R17, `canReDelegate=false` | Bình cấp Cường đọc R17 | `DENY` |
| Grantor bị gỡ quyền trong lúc grant còn hạn | Bình tiếp tục dùng grant | `DENY` theo policy revalidation trong bài |

Nên **tính scope ở server**, không chấp nhận một blob `permissions=["*"]` rồi kiểm tra sơ sài. Với chức năng nhạy cảm như `tenant:delete`, `billing:refund`, `policy:publish` hoặc `owner:transfer`, policy có thể cấm delegation hoàn toàn.

## 6. Tenant isolation khi cấp và dùng grant

Tenant ID từ URL hay body chỉ là **selector**. Muốn ủy quyền trong tenant North, server phải kiểm tra:

1. **Grantor** có active membership và permission được ủy quyền tại North.
2. **Grantee** tồn tại, active và có đủ điều kiện nhận tại North theo policy.
3. **Resource** R17 thực sự thuộc North; lookup phải scope theo `id + tenant`.
4. **Grant record** được tạo với `tenantId=North` từ context đã kiểm chứng, không nhận giá trị client tự thay.
5. **Request dùng grant** đến đúng resource R17@North, action, audience và principal được ghi trong grant.

```text
Lan:
  role editor @ North
  role viewer @ South

Grant: Lan -> Bình, read R17 @ North

Bình -> GET /tenants/South/reports/R17
  DENY ngay cả khi R17 là ID hợp lệ ở North.

Bình -> GET /tenants/North/reports/R18
  DENY dù R18 cùng tenant và Bình biết ID.
```

Trong multi-tenant, ngay cả role `tenant_admin@North` **không tự tạo quyền** cấp grant ở South hay bỏ qua quyền cấp đối tượng của R17. Nếu hỗ trợ ủy quyền **cross-tenant**, cần workflow riêng với sự chấp thuận, dữ liệu di trú, policy của hai tenant và mục đích rõ ràng; ví dụ bài này **không cho phép**.

## 7. Delegation depth và chuỗi ủy quyền

Chuỗi:

```text
Lan --[read R17, 2h]--> Bình --[read R17, 1h]--> Cường
```

Nếu mặc định **không cho re-delegation**, request của Bình phải bị từ chối vì `canReDelegate=false` hoặc `remainingDepth=0`.

Nếu sản phẩm cho ủy quyền tiếp, hãy thiết kế tối thiểu:

- Mỗi grant con có **parentGrantId** và chuỗi nguồn gốc, không tạo “quyền gốc mới”.
- Scope grant con **là tập con** scope grant cha và quyền hiện còn có thể ủy quyền của người cấp.
- `expiresAt(child) ≤ expiresAt(parent)`, audience/resource/action không rộng hơn.
- `depth(child) < depth(parent)`; giới hạn độ sâu, vòng lặp, fan-out và số grant.
- Thu hồi/hết hạn grant cha làm grant con **mất hiệu lực** theo policy; engine phải kiểm tra ancestor hoặc có cơ chế invalidation đáng tin.
- Audit biết rõ grantor gốc, actor đã cấp từng bước và người sử dụng cuối.

**Không suy ra quyền chuyển tiếp** từ việc Bình có thể đọc R17. Muốn re-delegate phải có action riêng, policy rõ và điểm thực thi kiểm tra đầy đủ từng cạnh.

## 8. Token, OAuth scope và capability: không được nhầm

### OAuth/access token

Một access token có chuỗi `scope=reports.read` có thể giới hạn loại endpoint mà token được sử dụng. **Nó chưa tự chứng minh** user được đọc R17 của North. Server còn phải kiểm tra tenant, object, ACL, delegation grant và context.

### JWT chứa delegation claims

JWT có chữ ký hợp lệ không đồng nghĩa **grant còn hiệu lực**. Phải xác minh issuer, audience, chữ ký/algorithm theo cấu hình, `exp`/`nbf`, token type, grantee, tenant, resource, action, policy phù hợp và trạng thái thu hồi nếu yêu cầu. Không nhận JWT payload giải mã đơn thuần làm nguồn quyền.

### Capability token

Một capability có thể trực tiếp trao một quyền cụ thể cho **người giữ token**. Đây là mô hình khác với identity-bound grant. Cần bảo vệ token như secret, chống rò rỉ/replay, giới hạn resource/action/audience/TTL và xác định cách thu hồi. Không tự xem **mọi grantId hoặc Object ID** là capability.

### On-behalf-of (OBO)

Một service có thể gọi service khác **đại diện cho** người dùng. Token exchange/delegation token phải giữ ranh giới: ai là user gốc, service nào đang hành động, audience/scope nào, thời hạn bao lâu. Workload identity của service vẫn cần, và backend không được xem nó là “superuser” thay vì kiểm tra OBO grant và object.

**Quy tắc:** Token có thể mang **bằng chứng hoặc giới hạn quyền**, nhưng **quyết định thực tế** thuộc server/PDP dựa trên các dữ kiện đã được xác minh và trạng thái hiện hành.

## 9. Vòng đời của một delegation grant

```mermaid
flowchart TD
    A[Grantor yêu cầu tạo grant] --> B[PEP xác thực actor và validate scope]
    B --> C[PIP nạp role, owner, grantee, tenant]
    C --> D[PDP kiểm tra action delegate và ceiling]
    D --> E{PERMIT?}
    E -->|Không| X[DENY; không tạo grant; audit attempt]
    E -->|Có| F[Transaction: tạo grant giới hạn + audit/outbox]
    F --> G[Grantee gửi request với grantId]
    G --> H[PEP xác thực grantee, nạp grant từ DB]
    H --> I[PDP kiểm tra action/object/tenant/audience/time]
    I --> J[Revalidate grantor và trạng thái hiện hành]
    J --> K{PERMIT cuối?}
    K -->|Không| Y[DENY; không thực thi]
    K -->|Có| L[Chỉ thực thi hành động trong scope]
```

Những trạng thái thường gặp: `pending` (nếu cần consent), `active`, `revoked`, `expired`. Có thể ghi thêm `suspended`, `consumed` hoặc usage counter tùy nghiệp vụ.

**Điểm quan trọng:** `PERMIT` lúc **tạo grant** chưa đảm bảo `PERMIT` khi **sử dụng grant** nhiều phút sau. Trong policy bài này, nếu Lan không còn editor/owner R17 hoặc Bình mất membership, grant phải mất hiệu lực, kể cả record vẫn ghi `active`.

## 10. Ví dụ JSON: grant record do server tạo

```json
{
  "grantId": "dg-017",
  "grantType": "user-to-user",
  "grantorId": "user:lan",
  "granteeId": "user:binh",
  "tenantId": "North",
  "resourceType": "report",
  "resourceIds": ["R17"],
  "allowedActions": ["report:read"],
  "audience": "report-api",
  "purposeCode": "REVIEW_REPORT",
  "notBefore": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T12:00:00Z",
  "canReDelegate": false,
  "remainingDepth": 0,
  "status": "active",
  "grantVersion": 1,
  "policyVersion": "delegation-read-v1"
}
```

**Đây là bản ghi do server quản lý**, không phải JSON cho client tự gửi để được cấp quyền. Client có thể đề nghị `newGranteeId`, `resourceId`, `requestedActions`, thời lượng trong hợp đồng cho phép; server **tự ràng buộc** `grantorId` với session, giới hạn thời lượng, kiểm tra action/resource và sinh `grantId`/status/audit.

Nếu có `purposeCode`, nó phải thuộc allowlist và được sử dụng đúng quy trình. Một chuỗi tự khai `purpose=urgent` không tự miễn MFA hoặc mở rộng action. Nếu có hạn mức lượt dùng, cần counter/claim **nguyên tử**, không chỉ decrement ở bộ nhớ ứng dụng.

## 11. Chính sách cụ thể: cấp quyền đọc một báo cáo

Giả sử:

- Báo cáo R17 thuộc tenant North; `ownerId=user:lan`, `status=active`, `classification=internal`.
- Lan có role `editor@North` active và là owner R17; policy cho phép owner-editor **ủy quyền đọc báo cáo internal**.
- Bình có membership `viewer@North` active, account không bị khóa; Bình chưa có ACL đọc R17.
- Grant chỉ cho `report:read` với **R17** tại **North**, thời hạn tối đa **2 giờ**, audience `report-api`, không re-delegate, không export.
- Endpoint đọc qua grant chỉ trả **projection `id/title/summary`**. Nếu dữ liệu đầy đủ hoặc field nhạy cảm cần policy khác, không sử dụng kết quả này để trả toàn bộ ORM entity.
- Grant **mất hiệu lực khi Lan không còn owner/editor**, hoặc Bình không còn membership hợp lệ; đây là lựa chọn **revalidation lúc sử dụng**.

| Giai đoạn | Subject/action | Bất biến bắt buộc |
| --- | --- | --- |
| **Issue** | Lan gọi `report:delegate-read` trên R17 | Lan đang sở hữu R17, role editor@North, report cho phép delegation, Bình active@North, TTL ≤ 2 giờ |
| **Use** | Bình gọi `report:read` R17 kèm `grantId` | Grant đang active, bind Bình/Lan/R17/North, giờ hợp lệ, audience đúng, quyền Lan còn hiệu lực, Bình còn đủ điều kiện |
| **Export** | Bình gọi `report:export` | `DENY` vì action ngoài grant, không sử dụng grant đọc để xuất |
| **Re-delegate** | Bình muốn cấp Cường đọc | `DENY` vì grant `canReDelegate=false` |
| **Other resource** | Bình dùng grant R17 để đọc R18 | `DENY` do object mismatch |

Đây là **policy minh họa** cố ý hẹp để nhìn rõ scope. Một ứng dụng khác có thể cho phép nhiều resource, giới hạn field/phạm vi hàng hoặc hỗ trợ approval; mỗi phần mở rộng cần policy và test tương ứng.

## 12. TypeScript: hợp đồng dữ kiện cho PDP

Các ví dụ mã dưới đây là **pseudocode TypeScript**, không phải thư viện hoàn chỉnh. Dữ kiện trong `Facts` phải do server lấy qua session/IdP, tenant membership store, database và grant store. **TypeScript type không xác minh được dữ liệu JSON tại runtime**.

```ts
type Effect = "PERMIT" | "DENY";
type Role = "viewer" | "editor";
type GrantStatus = "active" | "revoked";

type User = {
  id: string;
  active: boolean;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type Membership = {
  subjectId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  expiresAtMs: number;
};
type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  classification: "internal" | "restricted";
  delegationEnabled: boolean;
  version: number;
};
type DelegationGrant = {
  id: string;
  tenantId: string;
  grantorId: string;
  granteeId: string;
  resourceType: "report";
  resourceId: string;
  allowedActions: string[];
  audience: "report-api";
  createdAtMs: number;
  notBeforeMs: number;
  expiresAtMs: number;
  canReDelegate: boolean;
  remainingDepth: number;
  parentGrantId: string | null;
  status: GrantStatus;
  version: number;
};
type TrustedContext = {
  verifiedActorId: string;
  requestedTenantId: string;
  action: string;
  audience: string; // Được xác định từ service/route, không từ body.
  nowMs: number; // Clock tin cậy của server.
};
type IssueFacts = {
  grantor: User | null;
  grantorMembership: Membership | null;
  grantee: User | null;
  granteeMembership: Membership | null;
  tenant: Tenant | null;
  report: Report | null;
  requestedPermission: string;
  requestedDurationMs: number;
  context: TrustedContext | null;
};
type UseFacts = {
  grantee: User | null;
  granteeMembership: Membership | null;
  grantor: User | null;
  grantorMembership: Membership | null;
  tenant: Tenant | null;
  report: Report | null;
  grant: DelegationGrant | null;
  context: TrustedContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "delegated-report-read-v1";
const MAX_GRANT_MS = 2 * 60 * 60 * 1000;

function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function validUser(u: User | null): boolean {
  return !!u && u.active === true &&
    typeof u.id === "string" && u.id.length > 0;
}

function validMembership(
  m: Membership | null, user: User | null,
  tenantId: string, nowMs: number
): boolean {
  return validUser(user) && !!m &&
    m.active === true &&
    m.subjectId === user!.id &&
    m.tenantId === tenantId &&
    (m.role === "viewer" || m.role === "editor") &&
    Number.isSafeInteger(m.expiresAtMs) &&
    m.expiresAtMs > nowMs;
}

function validContext(c: TrustedContext | null): boolean {
  return !!c && typeof c.verifiedActorId === "string" &&
    c.verifiedActorId.length > 0 &&
    typeof c.requestedTenantId === "string" &&
    c.requestedTenantId.length > 0 &&
    Number.isSafeInteger(c.nowMs) && c.nowMs >= 0 &&
    c.audience === "report-api";
}

function validDelegableReport(
  r: Report | null, tenant: Tenant | null, tenantId: string
): boolean {
  return !!tenant && tenant.id === tenantId &&
    tenant.status === "active" &&
    !!r && typeof r.id === "string" && r.id.length > 0 &&
    r.tenantId === tenantId &&
    typeof r.ownerId === "string" && r.ownerId.length > 0 &&
    r.status === "active" &&
    r.classification === "internal" &&
    r.delegationEnabled === true &&
    Number.isSafeInteger(r.version) && r.version >= 0;
}
```

## 13. PDP cấp grant: grantor phải thực sự có quyền cấp

```ts
function authorizeDelegationIssue(f: IssueFacts): Decision {
  const { grantor, grantorMembership: gm,
    grantee, granteeMembership: rm,
    tenant, report, requestedPermission, requestedDurationMs,
    context: c } = f;

  if (!validContext(c) ||
      c!.action !== "report:delegate-read") {
    return decide("DENY", "INVALID_ISSUE_CONTEXT");
  }
  if (!validUser(grantor) ||
      grantor!.id !== c!.verifiedActorId) {
    return decide("DENY", "INVALID_GRANTOR");
  }
  if (!validDelegableReport(report, tenant, c!.requestedTenantId)) {
    return decide("DENY", "REPORT_NOT_DELEGABLE");
  }
  if (report!.ownerId !== grantor!.id ||
      !validMembership(gm, grantor, tenant!.id, c!.nowMs) ||
      gm!.role !== "editor") {
    return decide("DENY", "GRANTOR_CANNOT_DELEGATE");
  }
  if (!validUser(grantee) ||
      grantee!.id === grantor!.id ||
      !validMembership(rm, grantee, tenant!.id, c!.nowMs)) {
    return decide("DENY", "INVALID_GRANTEE_OR_TENANT");
  }
  if (requestedPermission !== "report:read" ||
      !Number.isSafeInteger(requestedDurationMs) ||
      requestedDurationMs <= 0 ||
      requestedDurationMs > MAX_GRANT_MS ||
      !Number.isSafeInteger(c!.nowMs + requestedDurationMs)) {
    return decide("DENY", "SCOPE_EXCEEDS_GRANT_CEILING");
  }
  // Policy minh họa không cấp grant sống lâu hơn membership gốc
  // hoặc membership người nhận; có thể chọn cắt ngắn TTL thay vì DENY.
  const requestedExpiryMs = c!.nowMs + requestedDurationMs;
  if (gm!.expiresAtMs < requestedExpiryMs ||
      rm!.expiresAtMs < requestedExpiryMs) {
    return decide("DENY", "SCOPE_OUTLIVES_MEMBERSHIP");
  }
  return decide("PERMIT", "SCOPED_READ_GRANT_ALLOWED");
}
```

**Chú ý:**

- `role=editor` và owner **không tự đủ** nếu chương trình thực tế tách permission `report:delegate-read` khỏi role: `gm.role==="editor"` trong ví dụ là **mapping policy minh họa** của quyền đó. Với hệ thống có role permission catalog, hãy nạp permission hiệu lực từ PIP/PAP và kiểm tra nó.
- `requestedPermission` và `requestedDurationMs` đến từ request, nhưng được **kiểm tra chặt**; actor, tenant, report owner, role và trạng thái từ nguồn tin cậy.
- Với policy minh họa, grant còn phải hết hạn **không muộn hơn membership grantor và grantee**. Khi một membership hết hạn sớm, server có thể **từ chối** như code hoặc **cắt ngắn TTL** có thông báo rõ; không âm thầm mở rộng quyền.
- Grant không cho dùng wildcard hay gửi một mảng action tùy ý; server ghi đúng `["report:read"]`.
- Chỉ `PERMIT` cho **tạo grant**, chưa cho phép người nhận đọc dữ liệu. PEP phải ghi grant có thời hạn/tenant/resource đúng và worker/handler phải revalidate ở bước sử dụng.

## 14. PDP sử dụng grant: check cả người nhận lẫn quyền gốc

```ts
function authorizeDelegatedRead(f: UseFacts): Decision {
  const { grantee, granteeMembership: rm,
    grantor, grantorMembership: gm, tenant, report,
    grant: g, context: c } = f;

  if (!validContext(c) || c!.action !== "report:read") {
    return decide("DENY", "INVALID_READ_CONTEXT");
  }
  if (!validUser(grantee) ||
      grantee!.id !== c!.verifiedActorId ||
      !validMembership(rm, grantee, c!.requestedTenantId, c!.nowMs)) {
    return decide("DENY", "GRANTEE_NOT_ELIGIBLE");
  }
  if (!validDelegableReport(report, tenant, c!.requestedTenantId)) {
    return decide("DENY", "REPORT_NOT_IN_SCOPE");
  }
  if (!g || g.status !== "active" ||
      typeof g.id !== "string" || !g.id ||
      g.tenantId !== c!.requestedTenantId ||
      g.granteeId !== grantee!.id ||
      g.grantorId === grantee!.id ||
      g.resourceType !== "report" ||
      g.resourceId !== report!.id ||
      g.audience !== c!.audience ||
      !Array.isArray(g.allowedActions) ||
      g.allowedActions.length !== 1 ||
      g.allowedActions[0] !== "report:read" ||
      g.canReDelegate !== false ||
      g.remainingDepth !== 0 ||
      g.parentGrantId !== null ||
      !Number.isSafeInteger(g.version) || g.version < 1) {
    return decide("DENY", "DELEGATION_BINDING_INVALID");
  }
  if (!Number.isSafeInteger(g.createdAtMs) ||
      !Number.isSafeInteger(g.notBeforeMs) ||
      !Number.isSafeInteger(g.expiresAtMs) ||
      g.createdAtMs < 0 ||
      g.createdAtMs > g.notBeforeMs ||
      g.notBeforeMs > c!.nowMs ||
      g.expiresAtMs <= c!.nowMs ||
      g.expiresAtMs <= g.notBeforeMs ||
      g.expiresAtMs - g.createdAtMs > MAX_GRANT_MS) {
    return decide("DENY", "DELEGATION_TIME_INVALID");
  }

  // Còn owner/editor ngay tại thời điểm dùng grant.
  if (!validUser(grantor) ||
      g.grantorId !== grantor!.id ||
      report!.ownerId !== grantor!.id ||
      !validMembership(gm, grantor, tenant!.id, c!.nowMs) ||
      gm!.role !== "editor") {
    return decide("DENY", "GRANTOR_AUTHORITY_REVOKED");
  }
  return decide("PERMIT", "DELEGATED_READ_ALLOWED");
}
```

**Giải thích từng lớp:**

1. Actor hiện tại phải là **Bình** đã xác thực, không phải Lan.
2. Bình cần membership hợp lệ tại **North** và báo cáo R17 phải còn `active/internal`, cho phép delegation.
3. Grant lấy từ grant store phải gắn **Bình + Lan + R17 + North + report-api**, action `report:read` và thời hạn hiện còn hiệu lực.
4. Trong ví dụ, grant không được re-delegate, không có parent, không chứa action thừa.
5. Lan phải **còn active, còn editor North và còn sở hữu R17**; nếu quyền gốc mất, delegated read không còn `PERMIT`.

**Tại sao không chỉ check `grant.status=active`?** Grant record có thể chưa được cập nhật kịp khi user bị disable, role editor bị thu hồi hoặc R17 đổi owner. Cần kiểm tra quyền gốc và điều kiện policy, hoặc một giao thức invalidation/authorization epoch tin cậy tương đương.

Đoạn code chưa thể hiện scope cho **field nhạy cảm, row filter, quota, region, MFA hay purpose-dependent obligations**. Nếu các thuộc tính đó là điều kiện thực của sản phẩm, phải mở rộng `UseFacts`/policy và cưỡng chế lúc truy vấn/serialize, không chỉ bổ sung key JSON ở UI.

## 15. PEP khi cấp grant: chỉ ghi quyền đã được PDP phê duyệt

```ts
// PSEUDOCODE: session/DB/transaction/HTTP/helper phải triển khai.
async function createReportDelegationHandler(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);

  const path = parseTenantReportPathStrict(request.params);
  const body = parseDelegationRequestStrict(request.body);
  // Body chỉ có granteeId và durationMs (không có role, tenant,
  // grantorId, canReDelegate, allowedActions hoặc expiresAt tự chọn).
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, reportId } = path.value;
  const { granteeId, durationMs } = body.value;
  const action = "report:delegate-read"; // Không tin body.action.

  let grantor: User | null;
  let grantee: User | null;
  let grantorMembership: Membership | null;
  let granteeMembership: Membership | null;
  let tenant: Tenant | null;
  let report: Report | null;
  try {
    grantor = await identityStore.loadUser(session.subjectId);
    grantee = await identityStore.loadUser(granteeId);
    tenant = await db.tenants.findById(tenantId);
    grantorMembership = await pip.loadMembership(
      session.subjectId, tenantId
    );
    granteeMembership = await pip.loadMembership(granteeId, tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
  } catch {
    auditDelegationDependencyFailureSafely({
      actorId: session.subjectId, tenantId, reportId, action,
    });
    return http(503);
  }
  if (!report) return http(404);

  const nowMs = trustedServerNowMs();
  const facts: IssueFacts = {
    grantor, grantorMembership, grantee, granteeMembership,
    tenant, report,
    requestedPermission: "report:read",
    requestedDurationMs: durationMs,
    context: {
      verifiedActorId: session.subjectId,
      requestedTenantId: tenantId,
      action,
      audience: verifiedServiceAudience(), // report-api
      nowMs,
    },
  };
  let authz: Decision;
  try {
    authz = authorizeDelegationIssue(facts);
  } catch {
    return http(503); // PDP lỗi: không sinh grant.
  }
  if (authz.effect !== "PERMIT") {
    auditDelegationDeniedSafely({ actorId: session.subjectId,
      tenantId, reportId, action, reason: authz.reason });
    return http(403);
  }

  try {
    // Helper phải recheck source permission / object / target
    // theo consistency contract tại thời điểm commit.
    const grantId = await insertGrantWithTransactionalRecheck({
      expectedReportVersion: report.version,
      tenantId, reportId,
      grantorId: session.subjectId,
      granteeId,
      allowedActions: ["report:read"],
      audience: "report-api",
      createdAtMs: nowMs,
      notBeforeMs: nowMs,
      expiresAtMs: nowMs + durationMs,
      canReDelegate: false,
      remainingDepth: 0,
      parentGrantId: null,
      status: "active",
      policyVersion: authz.policyVersion,
      requestId: trustedRequestId(request),
    });
    return http(201, { grantId });
  } catch (error) {
    auditDelegationCommitFailureSafely(error);
    return safeGrantCreateError(error); // Không báo thành công giả.
  }
}
```

**Điểm bảo mật:**

- Route ánh xạ action `report:delegate-read`; body không quyết định `grantorId`, `role`, `allowedActions` hoặc quyền cấp tiếp.
- Grant record được **server dựng từ allowlist**, không spread input vào DB.
- `insertGrantWithTransactionalRecheck` phải xác minh lại các điều kiện ảnh hưởng đến quyền: owner, role, tenant, target, policy/version; nếu thất bại phải rollback **cả grant + audit/outbox**.
- `expiresAtMs` do server tính từ giờ tin cậy và thời lượng đã duyệt; không có tùy chọn expiry vô hạn.
- Chỉ trả grant ID sau commit. Người biết grant ID vẫn **không** được tự sử dụng nếu không phải grantee đã xác thực.

**Giới hạn minh họa:** Code chưa thể hiện rate limit, quota, phê duyệt, idempotency key, anti-replay hoặc chống cấp nhiều grant cùng lúc. Những ràng buộc này cần ở hệ thống thật khi delegation nhạy cảm hoặc có số lượng lớn.

## 16. PEP khi dùng grant: scope phải áp ở điểm trả dữ liệu

Endpoint ví dụ:

```http
GET /tenants/North/reports/R17?delegationGrantId=dg-017
Authorization: Bearer <verified-user-token>
```

Grant ID chỉ là **selector** để tải bản ghi server-side, không phải giấy thông hành. Người gọi phải là **grantee** và tất cả giới hạn scope phải đúng.

```ts
// PSEUDOCODE: chưa gồm triển khai DB/identity và error mapping.
async function getReportViaDelegation(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);

  const path = parseTenantReportPathStrict(request.params);
  const grantId = parseGrantIdStrict(request.query.delegationGrantId);
  if (!path.ok || !grantId) return http(422);
  const { tenantId, reportId } = path.value;

  let grant: DelegationGrant | null;
  let grantee: User | null;
  let grantor: User | null;
  let granteeMembership: Membership | null;
  let grantorMembership: Membership | null;
  let report: Report | null;
  let tenant: Tenant | null;

  try {
    // Mọi lookup đều giới hạn tenant. grantId không trao quyền.
    grant = await grantStore.findOne({
      id: grantId, tenantId,
    });
    if (!grant) return http(404);

    grantee = await identityStore.loadUser(session.subjectId);
    grantor = await identityStore.loadUser(grant.grantorId);
    granteeMembership = await pip.loadMembership(
      session.subjectId, tenantId
    );
    grantorMembership = await pip.loadMembership(
      grant.grantorId, tenantId
    );
    tenant = await db.tenants.findById(tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
  } catch {
    return http(503); // Không có facts: fail closed.
  }
  if (!report) return http(404);

  const facts: UseFacts = {
    grantee, granteeMembership,
    grantor, grantorMembership,
    tenant, report, grant,
    context: {
      verifiedActorId: session.subjectId,
      requestedTenantId: tenantId,
      action: "report:read", // Endpoint này không export.
      audience: verifiedServiceAudience(),
      nowMs: trustedServerNowMs(),
    },
  };

  let authz: Decision;
  try {
    authz = authorizeDelegatedRead(facts);
  } catch {
    return http(503);
  }
  auditDelegatedReadDecisionSafely({
    grantId, actorId: session.subjectId,
    tenantId, reportId, decision: authz,
  });
  if (authz.effect !== "PERMIT") return http(403);

  try {
    // Chỉ projection cho phép. Helper phải kiểm tra lại
    // grant/revoke/owner/version/tenant tại điểm đọc theo hợp đồng.
    return await readReportSummaryWithDelegationGuard({
      tenantId, reportId, grantId,
      granteeId: session.subjectId,
      expectedGrantVersion: grant.version,
      expectedReportVersion: report.version,
      fields: ["id", "title", "summary"],
    });
  } catch (error) {
    return safeDelegatedReadError(error); // 403/404/409/503.
  }
}
```

**Không trả raw entity** chỉ vì PDP đã `PERMIT` `report:read`. Nếu policy chỉ cho `id/title/summary` thì `readReportSummaryWithDelegationGuard` phải giới hạn **chính field, row và đối tượng** ở bước đọc/serialize; không cho `?fields=salary` hoặc format export đi đường khác.

Để bảo vệ việc **thu hồi tức thời**, nguồn grant và permission cần consistency protocol/invalidation/epoch phù hợp, không chỉ check `status=active` một lần rồi stream dữ liệu nhiều phút. Với hệ thống eventual consistency, phải nói rõ **cửa sổ quyền cũ có thể còn tác dụng**, tránh hứa bảo đảm revoke ngay khi thiết kế không thực hiện được.

### PEP đọc trực tiếp và PEP đọc qua delegation

Ứng dụng có thể có hai đường `direct` và `delegated`. Nếu cùng endpoint hỗ trợ cả hai, hãy ghi rõ cơ chế kết hợp:

```text
1. verify actor + tenant + report
2. nếu direct authorization PERMIT -> cho đọc theo direct projection
3. nếu direct DENY và grantId được cung cấp:
     evaluate delegated authorization với grantId đó
4. chỉ thực thi nếu ít nhất một đường có PERMIT hợp lệ
5. projection cuối phải dựa trên ĐÚNG đường đã cho PERMIT
```

**Không “hợp nhất” hai scope bằng cách lấy quyền mạnh nhất từng phần:** nếu direct path cho xem metadata nhưng không dữ liệu tài chính, còn delegated path chỉ cho summary, không được tự tạo một projection tổng hợp rộng hơn cả hai quyền hợp lệ. Nếu có policy combining, hãy định nghĩa rõ các rule deny/permit và nghĩa vụ theo từng nguồn quyền.

## 17. Thu hồi grant và vòng đời phân quyền

Các điểm thu hồi:

- **Grantor revoke:** Lan chủ động thu hồi `dg-017`.
- **Grantee opt-out:** Bình không muốn tiếp tục dùng grant; tùy policy, có thể tắt grant hoặc đánh dấu không nhận.
- **Admin revoke:** Người có permission chuyên biệt thu hồi do incident/vi phạm policy.
- **Auto-expire:** `nowMs >= expiresAtMs`.
- **Source authority revoke:** Lan mất role editor hoặc không còn owner R17.
- **Recipient revoke:** Bình bị disable hoặc mất membership North.
- **Resource/policy change:** R17 bị archived/restricted, delegation disabled hoặc policy thay đổi.
- **Parent revoke:** Nếu có chain, grant con mất hiệu lực theo parent.

Không chỉ xóa row grant nếu còn cần audit. Có thể chuyển `active → revoked` với timestamp, `revokedBy` và `reasonCode` tin cậy; lưu **event audit append-only** và phát invalidation/outbox. Trạng thái `revoked` phải được PEP/PDP kiểm tra trong tất cả đường thực thi.

```ts
// PSEUDOCODE: thực thi trong transaction/authorization protocol.
async function revokeDelegationGrant(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);
  const path = parseGrantRevokePathStrict(request.params);
  if (!path.ok) return http(422);

  const { tenantId, grantId } = path.value;
  const action = "delegation:revoke";
  try {
    return await revokeGrantTransactionally({
      tenantId, grantId,
      verifiedActorId: session.subjectId,
      action,
      // Helper nạp grant + tenant, kiểm tra actor là grantor
      // hoặc có revoke permission riêng, CAS status/version,
      // ghi audit + outbox cùng commit.
      requestId: trustedRequestId(request),
    });
  } catch (error) {
    return safeGrantRevokeError(error);
  }
}
```

**Không được** cho một user biết `grantId` thì revoke mọi grant thuộc người khác, hoặc xem chi tiết grant xuyên tenant. Endpoint `GET /delegations`, `GET /delegations/:id` và `DELETE /delegations/:id` đều có **object-level và function-level authorization** riêng.

### Token đã phát hành sau khi grant bị revoke

Nếu hệ thống dùng access token tự chứa `grantId`/scopes, việc thay `grant.status=revoked` trong DB **không tự vô hiệu hóa** một resource server chỉ kiểm tra chữ ký và `exp`. Muốn revoke nhanh, server cần introspection, online grant lookup, revocation list/epoch hoặc token có thời hạn ngắn **theo yêu cầu đã công bố**. Cache policy grant cần khóa theo principal/tenant/resource/action/version và cơ chế invalidation.

## 18. On-behalf-of service, worker và rủi ro confused deputy

Một worker nhận job:

```json
{
  "jobId": "J17",
  "granteeId": "user:binh",
  "delegationGrantId": "dg-017",
  "reportId": "R17",
  "action": "report:read"
}
```

**Không tin toàn bộ message là bằng chứng quyền.** Trong hệ thống có queue, hãy lưu **job record** có thẩm quyền ở server và chỉ truyền `jobId` trong message; worker nạp record từ DB, xác thực producer/workload và đối chiếu grant/tenant/resource/action với record đó.

Các điều kiện cần kiểm tra:

1. Workload principal có permission **thực thi chức năng nền cụ thể**, không phải “mọi job vì chạy nội bộ”.
2. Job được tạo từ yêu cầu đã xác thực, đúng actor/delegation, có TTL/idempotency, chưa bị hủy hoặc xử lý trùng.
3. Delegated grant còn active, bound đúng **grantee, grantor, action, resource, tenant, audience** và chưa hết hạn.
4. Source authority/grantee membership/context được revalidate tại thời điểm **worker thực sự đọc hoặc ghi dữ liệu**, theo policy.
5. Worker không nâng action `report:read` thành `report:export` chỉ vì service account có quyền DB xuất file.
6. Output được bảo vệ: download URL, job status, cache và artifact projection phải gắn tenant, grantee và scope.

```mermaid
sequenceDiagram
    actor Lan as Lan / Grantor
    actor Binh as Bình / Grantee
    participant API as API / PEP
    participant PIP as Role + Grant PIP
    participant DB as Report + Job DB
    participant PDP as PDP
    participant W as Worker / Workload
    Lan->>API: Issue read R17 for Bình, 2h
    API->>PIP: Load Lan/Bình membership
    API->>DB: Load R17 owner/tenant
    API->>PDP: authorize grant creation
    PDP-->>API: PERMIT
    API->>DB: Commit scoped grant + audit/outbox
    Binh->>API: Request delegated read R17
    API->>PIP: Verify actor/grant/source authority
    API->>PDP: authorize delegated read
    PDP-->>API: PERMIT nếu scope đúng
    API->>DB: Create trusted job nếu cần async
    DB-->>W: Queue jobId (có thể giao lặp)
    W->>DB: Load trusted job, lock/claim
    W->>PIP: Revalidate grant + actor + grantor
    W->>PDP: check workload và scoped action
    PDP-->>W: PERMIT/DENY
    W->>DB: Chỉ đọc summary R17 nếu PERMIT
```

**Vấn đề confused deputy:** Nếu Bình chỉ có quyền delegated read mà nhờ worker có quyền hệ thống mạnh thực hiện `export R17`, worker đã trở thành công cụ khuếch đại quyền. Cần kiểm tra cả **workload permission** lẫn **delegated requester permission**; quyền kỹ thuật của service là điều kiện cần, không phải điều kiện đủ.

## 19. Audit: ai đã cấp, ai đã dùng và phạm vi nào?

Audit của delegation cần tách các sự kiện:

| Event | Trường tối thiểu | Tại sao cần |
| --- | --- | --- |
| `delegation.grant.created` | grantId, grantor, grantee, tenant, resource, actions, audience, TTL, actor, policyVersion | Chứng minh phạm vi được cấp |
| `delegation.grant.denied` | actor, requested scope đã chuẩn hóa, reason, policyVersion, outcome blocked | Phát hiện cố gắng cấp vượt quyền |
| `delegation.grant.used` | grantee, grantor, grantId, action, resource, tenant, decision, requestId | Truy nguyên ai sử dụng quyền |
| `delegation.grant.revoked` | revokedBy, grantId, tenant, time, version, reason | Phân tích thu hồi |
| `delegation.grant.expired` | grantId, expiry, phát hiện theo đồng hồ server | Không nhầm với manual revoke |
| `delegation.job.executed` | requester, workload, grantId, jobId, result/field projection | Audit OBO/worker thực thi |
| `delegation.policy.changed` | actor PAP, policyVersion before/after, approval | Giải thích vì sao trần quyền thay đổi |

Ví dụ:

```json
{
  "eventType": "delegation.grant.used",
  "grantId": "dg-017",
  "grantorId": "user:lan",
  "granteeId": "user:binh",
  "actorId": "user:binh",
  "tenantId": "North",
  "resourceType": "report",
  "resourceId": "R17",
  "action": "report:read",
  "audience": "report-api",
  "policyVersion": "delegated-report-read-v1",
  "decision": "PERMIT",
  "requestId": "req-17",
  "executionOutcome": "summary-returned"
}
```

**Không ghi** raw access token/capability token, refresh token, secret, nội dung báo cáo hoặc dữ liệu cá nhân không cần. Chỉ lưu scope và metadata đủ truy nguyên; policy audit và privacy phải giới hạn ai được tìm kiếm/xuất những event này.

**Sự kiện `PERMIT` khác với `executionOutcome`**: PDP cho phép không có nghĩa dữ liệu đã được trả hoặc job đã thành công. Nếu transaction tạo grant thất bại thì không phát event `grant.created` đã commit. Nếu grant store và audit/outbox cùng DB, nên ghi **nguyên tử**; bên đọc/consumer xử lý event có thể bị phát lại.

## 20. SQL, nhất quán và việc kiểm soát grant ở DB

SQL sau minh họa đọc một grant có tenant scope; các điều kiện **định danh/grantor/owner, action, quyền hiện hành, audience, MFA và status** vẫn cần qua PDP/PEP theo policy:

```sql
-- Chỉ tìm grant theo id trong tenant mà request đang nhắm tới.
SELECT grant_id, tenant_id, grantor_id, grantee_id,
       resource_type, resource_id, allowed_actions,
       audience, not_before_at, expires_at,
       status, version
FROM delegation_grants
WHERE grant_id = :requested_grant_id
  AND tenant_id = :requested_tenant_id;

-- Thu hồi phải giới hạn id + tenant + status + version.
-- Chỉ chạy sau khi actor được phép revoke grant này.
UPDATE delegation_grants
SET status = 'revoked',
    revoked_at = :server_now,
    version = version + 1
WHERE grant_id = :grant_id
  AND tenant_id = :tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING grant_id, status, version;
```

**Lưu ý:** `:requested_tenant_id` được client chọn nhưng phải được so với membership/permission; lọc theo tenant trong SQL là một lớp bảo vệ, **không phải** authorization hoàn chỉnh. `:server_now` là timestamp do server/DB có thẩm quyền cấp. `RETURNING` là kiểu PostgreSQL; với DB khác, dùng số dòng cập nhật tương đương. Update 0 dòng không phải thành công.

Một bản ghi grant nên có:

- Unique ID và chỉ mục `tenantId + granteeId + resourceType + resourceId` cho truy vấn có scope.
- Constraint về trạng thái, thời hạn, resource/action allowlist; **không** dùng DB constraint để thay toàn bộ PDP.
- Version/CAS để ngăn revoke, extend và use-counter cập nhật cạnh tranh.
- Foreign key hoặc composite tenant constraints khi có thể; kiểm tra người nhận và resource thuộc tenant thật.
- Audit `grant.created`/`grant.revoked` và outbox trong cùng transaction với mutation.
- Cơ chế vô hiệu hóa cache/token/session phụ thuộc grant khi revoke.

### Race khi sử dụng và thu hồi cùng lúc

```text
T1: PEP đọc grant=active, PDP -> PERMIT
T2: Admin revoke grant, commit version=2
T3: PEP trả summary dùng snapshot grant version=1
```

Nếu chính sách yêu cầu **“revoke có hiệu lực trước khi dữ liệu bị trả”**, bước đọc ở T3 cần **recheck grant/version và nguồn quyền** trong giao thức nhất quán, hoặc gắn cách sử dụng với transaction/lease/epoch được thiết kế chính xác. Đọc grant một lần tại T1 không bảo đảm điều kiện đó.

Với long-running stream hoặc job, cần quy định **điểm hiệu lực**: tại lúc bắt đầu, mỗi batch, trước khi publish artifact, hoặc tại commit. Không thể giữ một row lock vô thời hạn để giải mọi vấn đề; cần thiết kế dựa trên độ nhạy dữ liệu và yêu cầu thu hồi.

## 21. Fail closed và anti-pattern thường gặp

| Anti-pattern | Lỗ hổng | Cách làm phù hợp |
| --- | --- | --- |
| `if (token.scope.includes("reports.read")) permit` | Token scope chưa chứng minh quyền với R17 | Check tenant, object, delegated grant và chủ thể |
| Client gửi `grantorId=admin` | Giả quyền nguồn | Grantor từ verified session/identity |
| Client gửi `role=editor` | Tự nâng vai trò | Role/membership từ PIP, bind tenant |
| Grant chỉ lưu `isAllowed=true` | Thiếu action/object/tenant/TTL | Scope đa chiều và policy version |
| Grantor có `read` thì tự được delegate | Khuếch đại quyền chia sẻ | Check permission `delegate` và ceiling riêng |
| Grant cho `resourceId=*` từ một object | Quyền trải rộng toàn tenant | Object allowlist và từ chối wildcard |
| Reuse grant North ở South | Cross-tenant | Bind tenant ở grant, user, report và query |
| Grant cho phép read nhưng endpoint export cũng chấp nhận | BFLA/field/data exfiltration | Check action thực của endpoint |
| `grantId` được coi là bearer token | Người đoán ID dùng được grant | Bind grantee đã xác thực; capability model riêng |
| JWT có chữ ký nên không check revoke | Grant stale/disabled/expired vẫn chạy | Online validation/epoch/short TTL theo policy |
| Actor là Bình nhưng service “runAs=Lan” | Confused deputy, mất provenance | OBO với hai identity và scope giới hạn |
| Bình được phép read nên tự cấp tiếp cho Cường | Scope/chain escalation | `canReDelegate=false`/depth=0 và check ancestor |
| PIP lỗi, cho phép theo cached admin | Fail-open | Không `PERMIT` khi thiếu facts bắt buộc |
| Cache PERMIT chỉ theo `grantId` | Trộn actor, tenant, action, version | Cache key và invalidation đúng context |
| Grantor đổi owner R17 nhưng grant cũ vẫn dùng | Quyền gốc không còn | Revalidate grantor/source authority |
| Quyền read cho summary nhưng serializer trả full report | Field-level leak | Projection allowlist và guard ở DB/serializer |
| Worker tin message chứa grantId/action/tenant | Job forgery, confused deputy | Trusted job record, workload identity, PDP tại execute |
| Thay grant record nhưng không audit/outbox | Không truy nguyên được grant/revoke | Transaction mutation + audit + outbox |
| Chỉ ẩn nút cấp quyền trên UI | Endpoint vẫn bị gọi trực tiếp | PEP server ở REST/GraphQL/gRPC |

### Phản hồi lỗi an toàn

| Trường hợp | Hành vi |
| --- | --- |
| User chưa được xác thực | `401`, không dùng grant |
| Grant ID sai cú pháp hoặc scope request không hợp lệ | `400`/`422`, không cấp thêm quyền |
| Grant/object không tồn tại trong tenant được phép | `404` theo hợp đồng API, tránh tiết lộ tenant khác |
| Actor không phải grantee, grantor thiếu quyền, action ngoài scope | `403`/`404`, không trả dữ liệu |
| Grant hết hạn/revoked | Từ chối; có thể yêu cầu tạo grant mới nếu hợp lệ |
| PIP/PDP/DB lỗi, không đánh giá được | `503` hoặc lỗi dịch vụ an toàn, **không fail-open** |
| Version đổi/revoke giữa check và read/commit | Conflict/re-evaluate theo contract, không trả dữ liệu trái quyền |

HTTP status không phải kết quả bảo mật cuối cùng. Một API trả `403` nhưng vẫn tạo grant, xuất file hoặc ghi cache nội dung trái phép vẫn là lỗ hổng.

## 22. Ma trận kiểm thử Delegation scope

**Fixture:** Lan active, editor@North và owner R17; R17 active/internal/delegationEnabled=true. Bình active, viewer@North, cả hai membership còn hạn sau 12:00. Cường active viewer@North. Hòa editor@South, không có quyền North. Grant `dg-017` do server tạo: Lan → Bình, `report:read` R17@North, `audience=report-api`, `canReDelegate=false`, `remainingDepth=0`, không có parent, thời hạn 10:00–12:00 theo giờ server, phiên bản 1. Request lúc 11:00; tenant và principal được xác minh từ nguồn có thẩm quyền.

| Ca | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan tạo grant đọc R17 cho Bình trong 2 giờ | `PERMIT` nếu mọi điều kiện issue đúng, record server có scope hẹp |
| 2 | Bình dùng grant đọc summary R17 lúc 11:00 | `PERMIT` nếu source authority/grantee còn hợp lệ |
| 3 | Bình dùng grant đọc R18 cùng tenant | `DENY` do resource ID mismatch |
| 4 | Bình dùng grant trên R17 ở tenant South | `DENY` do tenant mismatch |
| 5 | Bình dùng grant cho `report:export` R17 | `DENY` do action ngoài scope |
| 6 | Bình dùng grant cho `report:update` hoặc `report:delete` | `DENY` |
| 7 | Bình thử gọi API quản trị với `audience=admin-api` | `DENY`, không chấp nhận audience tự khai |
| 8 | Cường biết `grantId=dg-017` và dùng R17 | `DENY` vì Cường không phải grantee |
| 9 | Hòa editor South biết `dg-017` | `DENY`, khác actor và tenant |
| 10 | Bình dùng grant trước `notBeforeMs` | `DENY` |
| 11 | Bình dùng grant đúng lúc `expiresAtMs` | `DENY`; thời hạn là nửa khoảng [start, end) |
| 12 | Bình dùng grant sau khi expired | `DENY`, không tự gia hạn |
| 13 | Lan cấp duration 3 giờ khi ceiling 2 giờ | `DENY`, không tự nâng TTL |
| 14 | Lan cấp duration bằng 0/âm/NaN | `DENY` hoặc reject schema |
| 15 | Lan chỉ là viewer North, muốn cấp read | `DENY` theo policy issue |
| 16 | Lan editor North nhưng không owner R18 | `DENY` khi xin cấp quyền R18 |
| 17 | R17 chuyển `restricted` | `DENY` cả issue/use theo policy ví dụ |
| 18 | R17 chuyển `archived` | `DENY`, không đọc bằng grant cũ |
| 19 | R17 đặt `delegationEnabled=false` | `DENY`, grant không bypass resource policy |
| 20 | Account Lan bị disable sau issue | `DENY` use, không mượn quyền gốc stale |
| 21 | Lan mất role editor North sau issue | `DENY` use theo policy revalidation |
| 22 | R17 đổi owner từ Lan sang Minh | `DENY` use vì Lan không còn owner |
| 23 | Account Bình bị disable | `DENY`, người nhận không còn hợp lệ |
| 24 | Bình bị gỡ membership North | `DENY` |
| 25 | Bình chuyển active tenant ở UI sang South | Grant không chuyển sang South, `DENY` nếu request South |
| 26 | Lan xin cấp Cường ngoài tenant North | `DENY`, không tạo cross-tenant grant |
| 27 | Body issue tự khai `grantorId=platform_admin` | Reject extra field, lấy grantor từ session |
| 28 | Body issue tự khai `canReDelegate=true` | Reject; record vẫn bị giới hạn |
| 29 | Body issue tự khai `allowedActions=["*"]` | Reject; không mở wildcard |
| 30 | Body issue chứa `tenantId=South` khác path North | Reject; không đổi tenant |
| 31 | Bình thử re-delegate grant cho Cường | `DENY` vì depth=0 và no re-delegate |
| 32 | Grant con giả mạo `parentGrantId`/expiry rộng hơn cha | `DENY` nếu hệ thống cho chain, hoặc deny mọi parent ở policy ví dụ |
| 33 | Grant status chuyển `revoked` | `DENY` use ngay theo hợp đồng hiệu lực |
| 34 | Grant bị revoke giữa PDP và read | Guard/version/epoch chặn theo consistency contract |
| 35 | JWT tự chứa grant ID vẫn còn `exp` sau revoke | Backend không được PERMIT chỉ từ JWT, cần revocation contract |
| 36 | Grant `allowedActions` bị thêm `report:export` ở DB | PDP demo `DENY` do scope sai ceiling |
| 37 | Grant `resourceType=invoice` nhưng ID trùng R17 | `DENY` |
| 38 | Grant `parentGrantId` khác null | `DENY` vì policy demo cấm chain |
| 39 | Grant có `createdAtMs` trong tương lai hoặc expiry sai | `DENY` theo kiểm tra thời gian |
| 40 | Request đọc qua grant yêu cầu thêm field payroll/private | Projection không trả field trái quyền |
| 41 | PIP/membership/grant store timeout | Không có `PERMIT`, không đọc hoặc tạo grant |
| 42 | API trả `403` khi issue nhưng DB vẫn có grant | Không đạt; kiểm tra side effect phải bằng 0 |
| 43 | Audit grant.created được ghi khi DB transaction rollback | Không đạt; audit committed phải nhất quán |
| 44 | Retry issue sau mất HTTP response | Không tạo grant trùng vượt scope/quota; dùng idempotency đúng binding |
| 45 | Worker có DB quyền mạnh, nhận job `report:export` với grant read | Không được export, dù service có quyền kỹ thuật |
| 46 | Queue message tự khai `granteeId=admin` | Worker chỉ tin job record và xác thực requester |
| 47 | User North dùng grantId để xem audit/grant của South | Không lộ grant metadata khác tenant |
| 48 | Cache PERMIT của Bình được dùng cho Cường | Không đạt; cache phải scope theo principal/action/tenant/resource |
| 49 | Role activation của Lan trong tenant khác | Không coi role North đang active nếu policy yêu cầu activation đúng tenant |
| 50 | Grant bị revoke nhưng outbox/consumer xử lý chậm | Quyền truy cập không được dựa độc lập vào event delivery |
| 51 | Lan yêu cầu grant 2 giờ nhưng membership Bình hết hạn sau 30 phút | `DENY` theo issue PDP minh họa (hoặc TTL cắt ngắn nếu chính sách cho phép) |

### Các lớp kiểm thử

1. **Unit test issue PDP:** actor, owner, editor role, target membership, TTL, action, resource status/classification, tenant và dữ kiện thiếu.
2. **Unit test use PDP:** grantor/grantee binding, resource ID/type, audience, action, thời gian, revoke, role mất hiệu lực, parent/depth và unknown field.
3. **API integration:** path/query/body giả actor/tenant/grant, cross-tenant, BOLA/IDOR, TTL injection; assert cả **DB grant, audit, outbox**.
4. **Data projection:** chỉ `id/title/summary`; không xuất field nhạy cảm qua REST, GraphQL, export, download, search hoặc lỗi API.
5. **Revocation/concurrency:** revoke giữa authorize và use, owner/role thay đổi, grant version và cache invalidation, kiểm thử đồng thời ở DB.
6. **Worker/queue:** service identity, trusted job record, OBO binding, retry/idempotency, worker lỗi và file staging không rò rỉ.
7. **Audit/integrity:** kiểm tra ai cấp, ai sử dụng, ai thu hồi; metadata chính xác, không log secret; history có tenant/field permission.

**Không chỉ kiểm tra mã HTTP.** Với case âm tính, xác minh dữ liệu không bị đọc/xuất, grant không bị tạo, không có event sai và cache không bị nhiễm. Với case dương tính, xác minh đúng actor, resource, action, tenant, projection và audit outcome.

## 23. Tự động hóa kiểm thử phạm vi

### 23.1. Oracle test tách khỏi implementation

```ts
// PSEUDOCODE: framework sẽ cung cấp loadFixture và assertEqual.
const useCases = [
  { actor: "binh", report: "R17", action: "report:read",
    tenant: "North", expected: "PERMIT" },
  { actor: "binh", report: "R18", action: "report:read",
    tenant: "North", expected: "DENY" },
  { actor: "cuong", report: "R17", action: "report:read",
    tenant: "North", expected: "DENY" },
  { actor: "binh", report: "R17", action: "report:export",
    tenant: "North", expected: "DENY" },
  { actor: "binh", report: "R17", action: "report:read",
    tenant: "South", expected: "DENY" },
] as const;

for (const tc of useCases) {
  const facts = loadVerifiedDelegationFixture({
    grantId: "dg-017",
    actorId: tc.actor,
    reportId: tc.report,
    tenantId: tc.tenant,
    action: tc.action,
  });
  const result = authorizeDelegatedRead(facts);
  assertEqual(result.effect, tc.expected);
}
```

Kỳ vọng phải do yêu cầu nghiệp vụ định nghĩa **độc lập** với code PDP. Test unit chỉ kiểm tra policy logic; integration test phải dùng session/token thử nghiệm thật qua API và quan sát read/write, cache, audit và DB.

### 23.2. Property-based / fuzz testing

Các bất biến có giá trị:

- **Không mở rộng scope:** Giữ các facts khác, đổi action/resource/tenant/audience sang giá trị không nằm trong grant luôn tạo **không PERMIT**.
- **Identity binding:** Nếu authenticated grantee khác `grant.granteeId`, không PERMIT.
- **Source authority:** Nếu grantor không còn quyền cấp/điều kiện owner, không PERMIT theo policy revalidation.
- **Temporal bounds:** Không PERMIT trước `notBefore` hoặc từ `expiresAt` trở đi; TTL vượt ceiling không được tạo.
- **No transitive power:** Nếu depth=0, mọi request re-delegate bị từ chối.
- **Revocation monotonicity:** Sau khi trạng thái revoke có hiệu lực theo hợp đồng, không có request mới dùng grant được PERMIT.
- **Fail closed:** Bất kỳ facts bắt buộc không hợp lệ/không xác minh hoặc lỗi PIP/PDP đều không tạo quyền.
- **Scope-preserving serialization:** Dù API đổi DTO/schema, output không có field nằm ngoài projection được phép.

Fuzz enum action, UUID/opaque grant ID, null/empty, timestamp tràn/số tương lai, duplicate JSON keys, encoded tenant IDs, chain cycles, alias GraphQL và scope arrays chứa wildcard. Giới hạn kích thước input để phân biệt kiểm thử authorization với kiểm thử DoS.

## 24. Bài tập tình huống

Trong tenant North, Lan là editor và owner R17, Bình là viewer. Lan cấp cho Bình grant **đọc R17 trong 2 giờ**, audience `report-api`, không cấp tiếp. Lan cũng là viewer ở tenant South. Sau đó có các tình huống:

1. Bình muốn dùng grant của R17 để đọc R18 cùng tenant.
2. Bình muốn export CSV của R17.
3. Cường được Bình gửi chuỗi `grantId` qua tin nhắn, muốn đọc R17.
4. Lan có quyền xem một báo cáo R19 do Minh sở hữu qua ACL `read` nhưng không có quyền delegate. Lan muốn cấp Bình quyền đọc R19.
5. Bình tạo grant con cho Cường có hạn một giờ.
6. Lan bị thu hồi role editor North sau khi grant được tạo; grant chưa hết hạn.
7. R17 đổi owner sang người khác trong lúc grant còn active.
8. Một service worker có quyền kỹ thuật xuất file từ toàn bộ tenant, nhận job có `delegationGrantId=dg-017` và `action=report:export`.
9. Một JWT chứa `grantId=dg-017` còn chữ ký/`exp` hợp lệ nhưng grant đã bị revoke trong database.
10. Admin xem audit thấy event `grant.used PERMIT` nhưng người dùng không nhận dữ liệu vì DB read lỗi. Có thể ghi `executionOutcome=success` không?

**Đáp án tham khảo:**

| Câu | Kết luận | Vì sao |
| --- | --- | --- |
| 1 | `DENY` | Grant chỉ bind R17, không mở rộng theo tenant |
| 2 | `DENY` | `report:read` không cho `report:export` |
| 3 | `DENY` | Grant ID không phải bearer permission; actor phải là Bình |
| 4 | `DENY` | Có quyền đọc không tự có quyền delegate hoặc owner authority |
| 5 | `DENY` | `canReDelegate=false`, depth=0 |
| 6 | `DENY` tại thời điểm dùng theo policy bài | Grantor mất quyền gốc |
| 7 | `DENY` theo policy owner-bound | Lan không còn owner R17 |
| 8 | Không export | Quyền kỹ thuật worker không thay action/delegation scope |
| 9 | Không cho dùng chỉ dựa vào JWT | Cần trạng thái revoke/epoch/introspection phù hợp |
| 10 | **Không** | PDP `PERMIT` khác với thực thi thành công |

**Bài thực hành mở rộng:** Thiết kế thêm trường `maxReads=3` và `allowedFields=["title","summary"]`. Xác định nơi kiểm tra lượt dùng nguyên tử, cách chống hai request đồng thời cùng vượt quota, cách audit mỗi lần đọc và cách ngăn một GraphQL resolver trả `fullText` mặc dù grant chỉ cho summary.

## 25. Checklist trước khi triển khai delegation

- [ ] Grantor/grantee/actor/executor là các danh tính **phân biệt**, được xác minh ở server.
- [ ] Action `delegate` có permission riêng; không suy từ quyền `read` hoặc `update`.
- [ ] Grant có **tenant + resource type + resource ID + action** tường minh.
- [ ] Scope có TTL, audience, context, field/row limits, quota/depth khi cần.
- [ ] Không cho wildcard/role vượt ceiling, không dùng `permissions=*` theo input client.
- [ ] Grantee có membership/điều kiện nhận hợp lệ trong đúng tenant.
- [ ] Trạng thái grant, quyền nguồn và quyền người nhận được kiểm tra lại khi dùng.
- [ ] OAuth scope/JWT không tự thay object-level authorization.
- [ ] Re-delegation mặc định bị chặn; nếu cho phép phải attenuate và kiểm tra chain.
- [ ] PEP ở REST/GraphQL/gRPC/worker và endpoint export/download không có đường bypass.
- [ ] API chỉ trả dữ liệu/field/row trong projection đúng scope được cấp.
- [ ] Grant creation/revoke dùng transaction, version/CAS, audit/outbox cùng commit.
- [ ] Thu hồi, expiry, stale token/cache và race có hợp đồng hiệu lực rõ.
- [ ] Worker/OBO phân biệt workload identity với requester/grantee và grant source.
- [ ] Không log bearer token/secret; audit biết ai cấp, ai dùng, ai revoke và outcome.
- [ ] Negative tests assert không có data leak, side effect, grant/event trái phép.

## 26. Ghi nhớ

**Delegation scope là giới hạn của quyền được trao, không phải cách đổi danh tính hay nhân rộng đặc quyền.** Mỗi grant phải ràng buộc **grantor – grantee – action – resource – tenant – thời gian – audience – context**, và có thể thêm field, row, mục đích, quota hoặc depth. Quyền hiệu lực là **phạm vi giao nhau** giữa grant, quyền có thể ủy quyền của grantor, giới hạn policy và các điều kiện hiện hành. **PDP** đánh giá cả lúc cấp và lúc dùng; **PEP** cưỡng chế ở server bằng facts đáng tin, ngăn BOLA/IDOR, cross-tenant, confused deputy và action escalation. Grant ID/JWT/OAuth scope không tự cấp quyền trên một đối tượng; re-delegation, revoke, cache, worker, audit và retry cần hợp đồng rõ, kiểm thử fail closed và không khuếch đại đặc quyền.
