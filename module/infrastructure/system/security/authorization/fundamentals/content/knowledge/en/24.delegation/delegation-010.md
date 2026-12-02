# Kiểm tra nested delegation — Xác minh chuỗi ủy quyền nhiều cấp an toàn

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, việc cấp quyền cần dựa vào **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Ngoài các quyền trực tiếp từ RBAC, ABAC, ACL hoặc quan hệ sở hữu, một hệ thống có thể cho phép chủ thể **ủy quyền cho người khác thực hiện một số hành động thay mình**. Nếu người nhận tiếp tục được ủy quyền cho người thứ ba, hệ thống xuất hiện **nested delegation** (ủy quyền lồng nhiều cấp).

Ví dụ: Alice là chủ sở hữu tài liệu `doc_17`, cấp cho Bob quyền đọc/sửa tài liệu và **được ủy quyền tiếp** trong giới hạn. Bob cấp tiếp cho Carol **chỉ quyền đọc**. Khi Carol gọi `GET /documents/doc_17`, server không thể chỉ kiểm tra Carol có tên trong grant cuối cùng; nó phải xác minh **toàn bộ chuỗi Alice → Bob → Carol**, bảo đảm từng mắt xích có thẩm quyền, các quyền và phạm vi không bị nới rộng, grant còn hiệu lực và không có quy tắc từ chối.

> **Nguyên tắc cốt lõi:** Người nhận ủy quyền **không được trao đi nhiều quyền hơn những gì mình được phép chuyển giao**, và quyền cấp ở cuối chuỗi chỉ hợp lệ khi **mọi mắt xích cần thiết trong một chuỗi có nguồn gốc đáng tin vẫn hợp lệ**. Một grant do người dùng tự khai hoặc một đường quan hệ bị đứt không đủ để trả `Permit`.

Bài này dùng tình huống hệ thống tài liệu nhiều tenant. Các mẫu dữ liệu, chính sách và TypeScript đều là **ví dụ minh họa được giới hạn rõ**, không phải mặc định của mọi hệ thống IAM hay một thư viện authorization cụ thể.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **quyền trực tiếp**, **ủy quyền một cấp** và **ủy quyền lồng nhiều cấp**.
2. Diễn giải chuỗi ủy quyền gốc → trung gian → người thực thi; tách **grant**, **permission**, **delegability** và **actor thực tế**.
3. Kiểm tra rằng action, resource, tenant, thời hạn, audience, mục đích và độ sâu được **thu hẹp hoặc giữ nguyên**, không mở rộng trái policy.
4. Xác minh **can-redelegate** ở từng mắt xích, nguồn cấp quyền gốc, parent grant, sự liên tục của người cấp/nhận và không có chu kỳ.
5. Thiết kế PEP/PDP/PIP từ chối an toàn khi thiếu quan hệ, hết hạn, thu hồi, lỗi nguồn dữ liệu hoặc thay đổi quyền giữa check và commit.
6. Viết kiểm thử positive/negative cho **tampering, chain splicing, privilege escalation, tenant boundary, revocation, cache và async worker**.
7. Xây audit truy vết quyền cuối chuỗi về nguồn gốc, không công bố thông tin nhạy cảm ngoài phạm vi.

## 2. Nested delegation là gì?

**Delegator** là chủ thể có thẩm quyền cấp một permission cho người khác; **delegatee** là người nhận quyền. Một lần cấp được biểu diễn bằng **delegation grant** có người cấp, người nhận, permission, phạm vi, thời hạn và điều kiện.

```mermaid
flowchart LR
  A["Alice: owner doc_17"] -->|"G1: read + update, được cấp tiếp"| B["Bob"]
  B -->|"G2: chỉ read, không cấp tiếp"| C["Carol"]
  C -->|"document:read"| R["doc_17 @ org_a"]
  G["Policy/authority root"] -. "xác minh nguồn G1" .-> A
```

**Ủy quyền một cấp:** Alice → Bob. **Ủy quyền lồng:** Alice → Bob → Carol; có thể thêm nhiều cấp nếu được policy cho phép. Việc tồn tại chuỗi liên kết giữa các principal chưa chứng minh quyền hợp lệ: mỗi cạnh phải là một grant **có nguồn gốc đáng tin**, được cấp theo policy và còn hiệu lực.

### Các thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa trong bài | Điều không được suy ra |
| --- | --- | --- |
| `Owner` | Quan hệ của Alice với document | Owner tự được cấp lại mọi action bị deny |
| `Grant G1` | Alice ủy quyền một tập action cho Bob | G1 có quyền được cấp tiếp nếu không khai báo |
| `Grant G2` | Bob cấp tiếp quyền đọc cho Carol | Carol được quyền sửa/chia sẻ/xóa |
| `Can redelegate` | Quyền **phát hành grant con** trong giới hạn | Bất kỳ người được đọc đều được chia sẻ |
| `Authority root` | Bằng chứng người cấp gốc có quyền delegation theo policy | Tên `root` trong request body đủ làm bằng chứng |
| `Effective actor` | Principal/human thực sự thực hiện action | Trùng với người cấp gốc |
| `Hop/depth` | Một lần chuyển quyền giữa hai chủ thể | Có thể reset khi cấp sang principal mới |
| `Policy decision` | Đánh giá request cụ thể trong context hiện hành | Chữ ký token hoặc grant tồn tại là `Permit` |

**Một grant ủy quyền không phải login session.** Delegation là một nguồn **quyền có điều kiện**; authentication vẫn phải xác minh người thực hiện. Nếu một workload thực hiện thay người dùng, cần lưu danh tính workload **và** actor được đại diện.

## 3. Khác nhau giữa delegation, sharing, impersonation và role assignment

| Cơ chế | Mô tả | Cần kiểm tra đặc biệt |
| --- | --- | --- |
| **ACL/share trực tiếp** | Alice cho Carol đọc doc_17 | Có đủ `document:share`; grant scope/read |
| **Delegation** | Alice cấp cho Bob quyền thực hiện action, có thể kèm quyền cấp tiếp | Quyền của Alice và độ giới hạn ở Bob |
| **Nested delegation** | Bob cấp lại một phần quyền cho Carol | Kiểm tra *mọi grant trên một chain* |
| **RBAC role assignment** | Tenant admin gán role `editor@org_a` | Ai được cấp role, trần role và tenant |
| **Impersonation** | Operator thực hiện như một user theo workflow | Actor thật, scope, mục đích, audit, cấm lạm dụng |
| **On-behalf-of** | Service gọi service khác thay người dùng | Token/workload/audience/chain ủy quyền |
| **Capability token** | Một bearer token biểu thị quyền hạn chế | Ai phát hành, audience, expiry, revoke, chống làm giả |

**Không đồng nhất share với redelegation.** Việc Bob được `document:read` không tự có nghĩa Bob được phát hành grant `document:read` cho Carol. Muốn cho phép, G1 phải có điều kiện `canRedelegate` và Bob phải vượt qua policy cấp grant con.

## 4. Ví dụ có giới hạn: Alice → Bob → Carol

Hệ thống có:

```text
Document:
  id       = doc_17
  tenant   = org_a
  owner    = Alice
  state    = active

G1:
  issuer   = Alice
  grantee  = Bob
  parent   = null
  tenant   = org_a
  resource = doc_17
  actions  = [document:read, document:update]
  canRedelegate = true
  remainingHops = 1
  validFrom = 2026-11-28T00:00:00Z
  expiresAt = 2026-12-05T00:00:00Z

G2:
  issuer   = Bob
  grantee  = Carol
  parent   = G1
  tenant   = org_a
  resource = doc_17
  actions  = [document:read]
  canRedelegate = false
  remainingHops = 0
  validFrom = 2026-11-28T00:00:00Z
  expiresAt = 2026-11-30T00:00:00Z
```

**Giả định minh họa:** `remainingHops` là số lần **được cấp tiếp sau grant hiện tại**. G1 cho Bob cấp G2 **tối đa một lần về chiều sâu**; G2 không cho Carol cấp G3. Con số không giới hạn số grant anh em Bob có thể cấp cho nhiều người — nếu nghiệp vụ cần giới hạn fan-out hoặc số người nhận, phải có quota/policy riêng.

Khi Carol yêu cầu đọc `doc_17`:

1. Server xác thực Carol, kiểm tra trạng thái principal và tenant/resource thật.
2. Từ G2, PIP truy ngược `parentGrantId=G1`.
3. Kiểm tra G2 do **đúng Bob (người nhận của G1)** cấp.
4. G1 được phép cấp tiếp, có ít nhất một hop còn lại.
5. Quyền `read` có trong **G2 và G1**; `update` không nằm trong G2.
6. Tenant/resource, audience/purpose, thời hạn và mọi điều kiện đều hợp lệ.
7. G1 có bằng chứng nguồn gốc từ Alice với thẩm quyền phát hành tại gốc.
8. Không có deny, membership/grant bị thu hồi hoặc thay đổi context khiến action bị cấm.
9. **Chỉ khi đó** PEP mới được sử dụng kết quả `Permit` để trả nội dung được phép.

### Ma trận một số request

| Request | Kết quả theo ví dụ |
| --- | --- |
| Bob đọc doc_17 qua G1 | Có thể `Permit` |
| Bob sửa doc_17 qua G1 | Có thể `Permit` |
| Carol đọc doc_17 qua G1 → G2 | Có thể `Permit` |
| Carol sửa doc_17 qua G1 → G2 | `Deny` vì G2 không có `update` |
| Carol cấp tiếp quyền cho Dũng qua G2 | `Deny` vì `canRedelegate=false`, hop=0 |
| Carol đọc doc_18 | `Deny` vì G1/G2 chỉ có phạm vi doc_17 |
| Carol đọc sau khi G1 hết hạn hoặc bị revoke | `Deny` kể cả G2 còn nằm trong DB |

Các kết quả “có thể Permit” vẫn phải qua object-, tenant-, field- và ABAC-policy liên quan; ví dụ không áp dụng quyền sở hữu hoặc role admin một cách ngầm định.

## 5. Bất biến bảo mật: quyền cấp con chỉ được thu hẹp

Với grant cha `P` và grant con `C`, chính sách đơn giản nhất yêu cầu **attenuation**: không tăng quyền qua ủy quyền lồng.

```text
Issuer(C)             = Grantee(P)
ParentGrantId(C)      = Id(P)
Actions(C)            subset-of Actions(P)
ResourceScope(C)      subset-of ResourceScope(P)
Tenant(C)             = Tenant(P)           (trong mô hình same-tenant)
Audience(C)           subset-of Audience(P)
Purposes(C)           subset-of Purposes(P)
NotBefore(C)          >= NotBefore(P)
ExpiresAt(C)          <= ExpiresAt(P)
RemainingHops(C)      <= RemainingHops(P) - 1
P.canRedelegate       = true
P.remainingHops       > 0
Active(P, now)        = true
Active(C, now)        = true
AuthorityRoot(chain)  = verified
```

Không phải mọi hệ thống đều dùng chính xác tập trường này. Một sản phẩm có thể tách `role delegation` và `resource delegation` hoặc có `purpose` ở mức token. Dù biểu diễn ra sao, **quyền con không được thoát khỏi quyền mà cha thực sự có thể chuyển giao**, và các rule bắt buộc ở server không được bị client bỏ đi.

### Tập action là ràng buộc theo từng hop

```text
G1 Alice -> Bob  {read, update}
G2 Bob -> Carol  {read}
G3 Carol -> Dan  {read, update}

G3 không hợp lệ:
  Carol không có canRedelegate
  và update không nằm trong G2.
```

Không được gộp permission từ grant khác đường để “vá” một hop thiếu quyền. Ví dụ Bob có G1 để **read** doc_17 và một grant khác để **update** doc_18; Bob không thể tạo grant con `{read,update}@doc_17` bằng cách gộp hai grant không cùng một authority path.

### Thu hẹp phạm vi tài nguyên

Nếu G1 có scope `folder:f_1 và descendants`, G2 có thể bị giới hạn ở `document:doc_17` **chỉ khi** graph đáng tin xác minh doc_17 thật nằm trong nhánh f_1 và policy cho phép kế thừa. Với scope phức tạp:

- Phải xác minh quan hệ parent/child và tenant tại từng cạnh.
- Không dựa vào chuỗi path `"/f_1/doc_17"` do caller tự gửi.
- Di chuyển document sang folder khác có thể làm grant không còn hợp lệ.
- Không mặc định `folder:read` nghĩa là `document:update` hay `document:share`.

Ví dụ TypeScript ở phần sau chủ ý dùng **một document chính xác** để tránh giấu độ phức tạp kiểm tra scope graph.

### Thu hẹp thời gian và điều kiện

Grant con không được hết hạn **sau** grant cha. Tương tự, nếu grant cha yêu cầu MFA đủ mới, device compliance hoặc chỉ dùng trong giờ làm việc, grant con **không được bỏ điều kiện đó**. Với điều kiện phức tạp, kết quả hiệu lực là **giao các điều kiện bắt buộc** của toàn chuỗi; không phải chỉ dùng điều kiện của grant cuối.

**Cảnh báo:** Những ràng buộc ABAC không phải lúc nào cũng so được bằng toán tử tập con đơn giản. Nếu không chứng minh được điều kiện con không rộng hơn hoặc các điều kiện đều được đánh giá, phải **không cấp quyền**.

## 6. Quyền được nhận khác quyền được ủy quyền tiếp

Một thiết kế đúng nên tách:

```text
canPerform(action, resource)
canCreateDelegation(childAction, childResource, grantee, constraints)
```

Với G1, Bob có thể thực hiện `document:update` nhưng chỉ được tạo G2 nếu **G1.canRedelegate=true**, còn hop và các điều kiện hợp lệ. Tên action `document:share` đôi khi có thể đại diện hành động tạo grant, nhưng điều đó phải được policy xác nhận; `update` không mặc nhiên bao gồm `share`.

### Những vấn đề khi chỉ dựa vào một cờ `canRedelegate`

```ts
// SAI: chỉ có một boolean; không xét hành động hay phạm vi.
if (parentGrant.canRedelegate) {
  await grants.insert(request.body);
}
```

Caller có thể gửi:

```json
{
  "granteeId": "user_carol",
  "tenantId": "org_b",
  "resourceId": "doc_999",
  "actions": ["document:delete"],
  "canRedelegate": true,
  "remainingHops": 99
}
```

**Cờ true chỉ là một điều kiện cần.** PEP phải kiểm tra grant cha, người cấp thực tế, các field cho phép, nguồn quyền, phiên bản, context và giao dịch, rồi map các field an toàn vào bản ghi mới.

## 7. Tính liên tục của chuỗi: không ghép nhầm đường (chain splicing)

Một chuỗi hợp lệ phải có **quan hệ cha–con rõ ràng bằng grant ID**:

```text
G1: Alice -> Bob
G2: Bob   -> Carol, parent=G1
G3: Carol -> Dũng, parent=G2
```

Không đủ để kiểm tra “Alice biết Bob; Bob biết Carol; Dũng được nhắc trong dữ liệu”. Phải chứng minh **G2 thực sự được phát hành dựa trên G1**. Nếu có nhiều grant của Bob, không được lấy quyền `update` từ grant này và thời hạn dài từ grant khác để tạo một grant con không có nguồn đơn nhất hợp lệ.

### Kết hợp nhiều grant trong một request

Một sản phẩm có thể hỗ trợ người dùng có **nhiều chuỗi quyền độc lập**. Để thực hiện một action, có thể chỉ cần **ít nhất một chuỗi hoàn chỉnh** hợp lệ, trừ khi policy yêu cầu đồng thuận nhiều grant. Điều này **khác** với việc trộn các trường từ nhiều chuỗi để tự dựng một grant mới.

Ví dụ:

```text
Path A: Alice -> Bob (read doc_17, TTL 1 giờ)
Path B: Alice -> Bob (update doc_18, TTL 7 ngày)

Không được tự ghép:
  read + update doc_17 với TTL 7 ngày.
```

Nếu một quyết định dựa trên nhiều path, PDP cần quy tắc gộp allow/deny và policy rõ ràng, tránh trường hợp một path có explicit deny bị bỏ qua chỉ vì path khác cho allow.

## 8. Nguồn authority root và sự tồn tại của grant gốc

Ở đầu chuỗi, G1 phải dựa trên một **nguồn quyền được xác minh** như:

- Alice là owner của doc_17 và policy cho phép owner phát hành quyền `read`/`update`.
- Alice có một permission `document:delegate` được cấp trực tiếp theo role/object ACL.
- Một policy administrator được phê duyệt phát hành grant gốc theo quy trình riêng.

**Không được** coi `parentGrantId=null` là đủ chứng minh grant gốc hợp lệ. Grant đầu chuỗi cần **authority attestation** hoặc bằng chứng server-side có thể kiểm tra, kèm tenant, resource, action, issuer và chính sách.

### Quyền gốc có thay đổi thì sao?

Giả sử Alice được quyền phát hành G1 vì là owner vào ngày 1, nhưng ngày 2 chuyển owner sang Lan. Có hai mô hình nghiệp vụ khác nhau:

1. **Continuous authority (kiểm tra liên tục):** khi quyền gốc mất, G1 và mọi hậu duệ không còn được dùng.
2. **Issued-grant survives (grant được cấp hợp lệ tiếp tục sống):** G1 còn hiệu lực đến khi hết hạn/revoke, dù Alice không còn là owner, **nếu policy cho phép rõ ràng**.

Bài này **chọn mô hình continuous authority đối với quyền nguồn gốc và nguồn quyền bị thu hồi**: nếu root authority không còn hợp lệ, toàn chuỗi không cho `Permit`. Sản phẩm dùng mô hình còn lại phải ghi rule/revocation/retention riêng, không để cách hiểu thay đổi giữa các service.

**Không thể chỉ xác minh chữ ký hoặc parent ID khi tạo G1 rồi vĩnh viễn tin nó** nếu policy yêu cầu tái kiểm nguồn ở thời điểm sử dụng.

## 9. Kiến trúc PEP, PDP, PIP và nơi kiểm tra nested delegation

```mermaid
sequenceDiagram
  participant C as Carol / Client
  participant E as API / PEP
  participant I as PIP / Graph/DB
  participant D as PDP
  participant B as Business service
  C->>E: GET /documents/doc_17 (credential của Carol)
  E->>E: Xác thực principal, xác định action
  E->>I: Tải doc_17, tenant thật, membership, chain G2→G1
  I-->>E: Snapshot đầy đủ + root proof + revisions
  E->>D: Carol + document:read + doc_17 + context
  D->>D: Kiểm từng hop, scope, TTL, deny, MFA, policy
  D-->>E: Permit / Deny / NotApplicable / Indeterminate
  alt Permit và obligations thỏa
    E->>B: Đọc bản ghi đúng tenant/object
    B-->>E: Content được phép
    E-->>C: Response DTO phù hợp
  else Không Permit
    E-->>C: 403/404/503 an toàn, không dữ liệu
  end
```

**PEP** nằm ở server/API hoặc service thực thi: không cho dữ liệu hay side effect vượt qua trước authorization. **PDP** đánh giá policy. **PIP** cung cấp grant chain, quan hệ, membership, resource và root authority từ nguồn đáng tin. **PAP** quản lý/phiên bản hóa policy. Tên thành phần chỉ có ý nghĩa khi kết nối với enforcement thật; một mảng metadata không tự chặn request.

### Các kết quả cần phân biệt

| Kết quả | Ý nghĩa | PEP xử lý |
| --- | --- | --- |
| `Permit` | Có chuỗi quyền hợp lệ và các policy liên quan cho phép | Thực thi sau obligations/guard |
| `Deny` | Thiếu quyền, grant hết hạn/revoke, vượt scope/hop hoặc explicit deny | Không thực thi |
| `NotApplicable` | Không có rule áp dụng theo engine | Không thực thi (deny by default) |
| `Indeterminate` | Không thể xác minh PIP/PDP, snapshot thiếu/không nhất quán | **Không thực thi**; trả lỗi an toàn |

**Fail closed** không đồng nghĩa mọi lỗi đều trả HTTP `403`. Với PIP không sẵn sàng có thể trả `503`; nhưng không được lấy grant cuối đơn lẻ làm fallback `Permit`.

## 10. Mô hình dữ liệu cho grant lồng cấp

Ví dụ thiết kế database:

```text
delegation_grants:
  grant_id             UUID primary key
  parent_grant_id      UUID nullable
  issuer_principal_id  text
  grantee_principal_id text
  tenant_id            text
  resource_type        text
  resource_id          text
  actions              set<action>
  purpose              text
  audience             text
  not_before_ms        bigint
  expires_at_ms        bigint
  can_redelegate       boolean
  remaining_hops       integer
  revoked_at           timestamp nullable
  version              bigint
  created_at           timestamp
  created_by           text

root_authority_evidence:
  root_grant_id
  resource_id / tenant_id
  issuer_principal_id
  policy_version / authority_revision
  proof_source / validity
```

**Không lưu một danh sách principal do client gửi rồi tự suy parent.** Mỗi grant cần một `parent_grant_id` liên kết có kiểm soát. Với các kiểu resource khác nhau, nên dùng cặp `(resourceType, resourceId)` hoặc ID duy nhất có namespace. Nếu ID chỉ duy nhất theo tenant, mọi khóa và query phải bao gồm `tenant_id`.

### Các ràng buộc đáng cân nhắc

1. Grant ID duy nhất; parent cùng tenant và resource scope hợp lệ.
2. Tạo root và tạo child phải qua **hai policy tạo grant riêng**.
3. `issuer(child)=grantee(parent)`; principal nhận quyền được xác thực và đúng tenant.
4. Không có chu kỳ `parentGrantId`; giới hạn chiều sâu và thời gian traversal.
5. Các điều kiện attenuation được enforce khi **tạo** grant và **sử dụng** grant.
6. Revoke/status/expiry/grant revision phải tham gia authorization và cache invalidation.
7. Không có grant con mồ côi được xem như root chỉ vì parent bị mất.
8. Change event/audit có actor, grant, parent, scope, reason và transaction outcome.

Foreign key, unique constraints và trigger có thể tạo defense in depth, nhưng DB constraint không tự hiểu `canRedelegate` hoặc issuer thật nếu ứng dụng ghi sai.

## 11. TypeScript minh họa: kiểu dữ liệu và snapshot đáng tin

Ví dụ code sau cố ý chỉ xử lý **một document đúng ID trong một tenant**, delegation từ **user tới user**, action `read` hoặc `update`; không bao gồm group, wildcard/descendants, cross-tenant share hoặc multiple path combining. Điều này giúp người học thấy rõ bất biến mà không bị che khuất bởi graph policy phức tạp.

```ts
type Action = "document:read" | "document:update";

type Actor = {
  id: string;
  active: boolean;
  tenantId: string;          // membership đã xác minh tại tenant thật
  membershipActive: boolean;
  audience: string;          // từ credential được server xác minh
  purpose: string;           // từ workflow đã xác minh
  mfaVerified: boolean;      // trạng thái MFA được server đánh giá
};

type Resource = {
  id: string;
  tenantId: string;
  kind: "document";
  state: "active" | "archived";
  authzVersion: number;
};

type DelegationGrant = {
  id: string;
  parentGrantId: string | null;
  issuerId: string;
  granteeId: string;
  tenantId: string;
  resourceId: string;
  actions: readonly Action[];
  audience: string;
  purpose: string;
  notBeforeMs: number;
  expiresAtMs: number;
  canRedelegate: boolean;
  remainingHops: number;
  requiresMfa: boolean;
  revoked: boolean;
};

type RootProof = {
  kind: "verified";
  grantId: string;
  tenantId: string;
  resourceId: string;
  issuerId: string;
  policyVersion: string;
  authorityRevision: string;
};

type ChainSnapshot =
  | {
      kind: "complete";
      grantsLeafFirst: readonly DelegationGrant[];
      rootProof: RootProof;
      relationRevision: string;
    }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; rootGrantId: string; policyVersion: string }
  | { effect: "Deny"; reason:
      "INVALID_SUBJECT_OR_SCOPE" | "OUT_OF_SCOPE" |
      "EXPIRED_OR_REVOKED" | "INVALID_CHAIN" |
      "ATTENUATION_FAILURE" | "MFA_REQUIRED" }
  | { effect: "Indeterminate"; reason: "AUTHORITY_UNAVAILABLE" };

const MAX_GRANTS_IN_CHAIN = 8; // Giới hạn minh họa; tính cả grant gốc.
```

**Quan trọng:** `kind="complete"` và `RootProof.kind="verified"` **không được đến từ body/token tùy ý của caller**. PIP có trách nhiệm xác minh graph và bằng chứng authority root theo chính sách. TypeScript chỉ mô tả hình dạng dữ liệu; implementation production cần validator runtime và nguồn tin cậy.

## 12. TypeScript minh họa: kiểm tra tất cả mắt xích

```ts
function decideDelegatedDocumentAction(
  actor: Actor,
  action: Action,
  resource: Resource,
  snapshot: ChainSnapshot,
  nowMs: number
): Decision {
  if (!actor.id || !actor.active || !actor.membershipActive ||
      actor.tenantId !== resource.tenantId ||
      resource.kind !== "document" || resource.state !== "active") {
    return { effect: "Deny", reason: "INVALID_SUBJECT_OR_SCOPE" };
  }

  if (snapshot.kind !== "complete") {
    return { effect: "Indeterminate", reason: "AUTHORITY_UNAVAILABLE" };
  }
  const chain = snapshot.grantsLeafFirst; // [G2, G1] trong ví dụ
  if (chain.length === 0 || chain.length > MAX_GRANTS_IN_CHAIN) {
    return { effect: "Deny", reason: "INVALID_CHAIN" };
  }

  const leaf = chain[0];
  if (leaf.granteeId !== actor.id) {
    return { effect: "Deny", reason: "INVALID_SUBJECT_OR_SCOPE" };
  }

  const seen = new Set<string>();
  for (let i = 0; i < chain.length; i++) {
    const g = chain[i];
    const parent = i + 1 < chain.length ? chain[i + 1] : null;

    if (!g.id || !g.issuerId || !g.granteeId ||
        seen.has(g.id) || !Number.isInteger(g.remainingHops) ||
        g.remainingHops < 0 ||
        (g.canRedelegate && g.remainingHops === 0)) {
      return { effect: "Deny", reason: "INVALID_CHAIN" };
    }
    seen.add(g.id);

    if (g.tenantId !== resource.tenantId ||
        g.resourceId !== resource.id ||
        g.audience !== actor.audience ||
        g.purpose !== actor.purpose) {
      return { effect: "Deny", reason: "OUT_OF_SCOPE" };
    }
    if (g.revoked || nowMs < g.notBeforeMs ||
        nowMs >= g.expiresAtMs || g.notBeforeMs >= g.expiresAtMs) {
      return { effect: "Deny", reason: "EXPIRED_OR_REVOKED" };
    }
    if (!g.actions.includes(action)) {
      return { effect: "Deny", reason: "OUT_OF_SCOPE" };
    }
    if (g.requiresMfa && !actor.mfaVerified) {
      return { effect: "Deny", reason: "MFA_REQUIRED" };
    }

    if (parent) {
      if (g.parentGrantId !== parent.id ||
          g.issuerId !== parent.granteeId ||
          !parent.canRedelegate || parent.remainingHops <= 0) {
        return { effect: "Deny", reason: "INVALID_CHAIN" };
      }
      if (!g.actions.every(a => parent.actions.includes(a)) ||
          g.notBeforeMs < parent.notBeforeMs ||
          g.expiresAtMs > parent.expiresAtMs ||
          g.remainingHops > parent.remainingHops - 1) {
        return { effect: "Deny", reason: "ATTENUATION_FAILURE" };
      }
    } else if (g.parentGrantId !== null) {
      // PIP đã trả thiếu ancestor: không được tự đổi child thành root.
      return { effect: "Deny", reason: "INVALID_CHAIN" };
    }
  }

  const root = chain[chain.length - 1];
  const proof = snapshot.rootProof; // Do PIP xác minh, không từ client.
  if (proof.grantId !== root.id ||
      proof.issuerId !== root.issuerId ||
      proof.resourceId !== resource.id ||
      proof.tenantId !== resource.tenantId ||
      !proof.policyVersion || !proof.authorityRevision) {
    return { effect: "Deny", reason: "INVALID_CHAIN" };
  }

  // Đây mới là kiểm tra chuỗi delegation.
  // PEP phải kết hợp deny, ABAC và permission bổ sung từ PDP.
  return {
    effect: "Permit",
    rootGrantId: root.id,
    policyVersion: proof.policyVersion
  };
}
```

### Những bảo đảm của đoạn mã

| Điều kiểm tra | Hậu quả nếu thiếu |
| --- | --- |
| `leaf.granteeId === actor.id` | Người khác lấy grant cuối để mạo danh Carol |
| `child.parentGrantId === parent.id` | Ghép grant khác nguồn tạo chuỗi giả |
| `child.issuerId === parent.granteeId` | Người không được ủy quyền tự tạo grant con |
| `parent.canRedelegate` và `remainingHops` | Cấp tiếp dù người nhận không có quyền chuyển giao |
| `child.actions ⊆ parent.actions` | Bob cấp `delete` khi chỉ có `read` |
| Same tenant/resource | Quyền doc_17 của A bị dùng với doc_18 hoặc B |
| Same audience/purpose | Grant dành cho web UI bị dùng ở workload/admin context khác |
| Interval trong parent và hiệu lực hiện tại | Grant con sống lâu hơn grant cha |
| Kiểm revoke ở mọi hop | G1 bị thu hồi nhưng G2 vẫn `Permit` |
| Root proof | Grant mồ côi tự xưng là grant gốc |
| Visited set / max chain | Chu kỳ hoặc traversal không giới hạn |

### Giới hạn của hàm minh họa

- Hàm trả `Permit` **chỉ với thành phần delegation-chain**. Policy tổng thể còn xét explicit deny, ABAC, clearance, trạng thái tenant, resource field và obligations; **không được gọi hàm này rồi bỏ qua các rule khác**.
- Chỉ một document ID chính xác được phép; `folder descendants`, group grant, tập audience/purpose hoặc grant cho nhiều resource cần evaluator riêng và chứng minh attenuation từng chiều.
- Root proof ở đây là một **attestation do PIP cung cấp**. Để thực hiện chính sách *continuous authority*, PIP phải xác minh lại root issuer còn thẩm quyền hiện hành, kể cả owner/role/ACL và trạng thái gốc; nếu không truy xuất được, trả `snapshot.kind="unavailable"`.
- PIP phải trả **một chain đầy đủ và nhất quán** từ leaf đến root, đã kiểm tra integrity/tenant/identifier runtime. Nếu tồn tại grant khác làm explicit deny, phải tổng hợp deny theo policy ngoài hàm này.
- **Trạng thái người cấp ở các hop trung gian** cũng cần chính sách rõ ràng: một hệ thống có thể quy định khi Bob bị vô hiệu hóa hoặc rời tenant thì mọi grant do Bob cấp phải mất hiệu lực; khi đó PIP phải xác minh issuer/membership hiện hành của từng hop, không chỉ của Carol và root. Ví dụ này không tự thực thi chính sách trung gian đó.
- `nowMs` phải là thời gian đáng tin từ server; hạn dùng không được tính bằng đồng hồ client.
- Hàm không tự chặn việc thay đổi grant/role sau khi ra quyết định. Việc ghi dữ liệu hoặc phát grant mới cần transaction/consistency guard ở thời điểm commit.
- Nếu ứng dụng hỗ trợ anonymous link hoặc external guest không có membership tenant, policy có thể có nhánh riêng; **không bỏ điều kiện membership trong nhánh nội bộ này** chỉ để hỗ trợ chia sẻ ngoài tenant.

## 13. PEP server: kết hợp delegation với quyền còn lại

Một endpoint đọc tài liệu **không được** nhận `grantChain` hoặc `rootProof` từ JSON body rồi tin đó là authority. PEP có thể lấy leaf-grant ID từ một credential đã được xác minh hoặc lookup server, sau đó để PIP dựng chain và policy:

```ts
// Giả mã Express-like. Dependencies do ứng dụng triển khai.
async function readDelegatedDocument(req: Request, res: Response) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return res.status(401).json({ error: "UNAUTHENTICATED", requestId });
  }

  const id = parseDocumentId(req.params.id);
  if (!id) {
    return res.status(404).json({ error: "NOT_FOUND", requestId });
  }

  let doc: Resource | null;
  let actor: Actor;
  let chain: ChainSnapshot;
  let baseDecision: {
    effect: "Permit" | "Deny" | "NotApplicable" | "Indeterminate"
  };
  try {
    doc = await documents.loadVerifiedById(id);
    if (!doc) return res.status(404).json({ error: "NOT_FOUND", requestId });
    actor = await trustedActors.forTenant(principal, doc.tenantId, req);
    chain = await delegationPip.loadCompleteChainAndRootProof({
      principalId: actor.id,
      action: "document:read",
      tenantId: doc.tenantId,
      resourceId: doc.id,
      verifiedCredential: principal.delegationCredential
    });
    baseDecision = await policyDecisionPoint.evaluateNonDelegationGuards({
      actor, action: "document:read", resource: doc, requestContext: req
    });
  } catch {
    return res.status(503).json({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const delegation = decideDelegatedDocumentAction(
    actor, "document:read", doc, chain, Date.now()
  );
  const permitted = delegation.effect === "Permit" &&
    baseDecision.effect === "Permit";

  await auditAuthorizationDecision({
    requestId, actorId: actor.id, tenantId: doc.tenantId,
    action: "document:read", resourceId: doc.id,
    chainEffect: delegation.effect,
    otherPolicyEffect: baseDecision.effect,
    combinedPermit: permitted
  });

  if (!permitted) {
    const unavailable = delegation.effect === "Indeterminate" ||
      baseDecision.effect === "Indeterminate";
    return res.status(unavailable ? 503 : 404).json({
      error: unavailable ? "AUTHORIZATION_UNAVAILABLE" : "NOT_FOUND",
      requestId
    });
  }

  res.setHeader("Cache-Control", "no-store");
  const authorizedDto = await documents.loadAuthorizedReadDto(
    doc.id, doc.tenantId
  );
  return res.status(200).json({ data: authorizedDto, requestId });
}
```

Đây là **giả mã kiến trúc**, không chạy độc lập. `documents.loadVerifiedById` được giả định chỉ dùng khi ID duy nhất toàn cục; nếu ID chỉ duy nhất theo tenant, phải dùng khóa `(tenantId, id)` với tenant scope được xác minh. `verifiedCredential` không được coi là một object có toàn quyền vì nó “có chữ ký”; cần kiểm issuer, audience, expiry, binding subject và liên kết đến grant từ nguồn đáng tin.

**Lưu ý vận hành:** audit, read DTO và DB cũng có thể lỗi; production phải trả lỗi an toàn, không đọc/ghi dữ liệu sau một quyết định không đủ bằng chứng. Nếu phải đáp ứng revocation tức thời, cần guard, quyền phiên bản hoặc tái đánh giá phù hợp trước khi stream nội dung. Không trả `200` và nội dung ngoài scope dù đã có một chain `Permit` nếu ABAC/explicit deny đang chặn.

## 14. Phát hành grant con: kiểm tra tại thời điểm tạo

Việc Carol dùng quyền đọc và việc Bob **tạo G2** là **hai action khác nhau**. Để phát hành G2, phải xác minh Bob là người nhận G1, G1 được cấp tiếp, G2 chỉ thu hẹp quyền và mọi điều kiện thời điểm tạo đều hợp lệ.

```ts
// Giả mã command tạo grant con: không nhận entity DB từ client.
type ChildGrantRequest = {
  parentGrantId: string;
  granteeId: string;
  actions: readonly Action[];
  expiresAtMs: number;
  canRedelegate: boolean;
  remainingHops: number;
};

async function createChildDelegation(
  verifiedIssuer: { id: string; tenantId: string },
  command: ChildGrantRequest
) {
  return db.transaction(async tx => {
    // Khoá/guard G1; policy source/grant lineage cũng phải còn hợp lệ.
    const parent = await tx.loadGrantForUpdate(command.parentGrantId);
    if (!parent || parent.granteeId !== verifiedIssuer.id ||
        parent.tenantId !== verifiedIssuer.tenantId) {
      throw new AccessDenied("INVALID_PARENT_OR_ISSUER");
    }

    await requireCompleteActiveParentChain(parent.id, tx);
    await requirePermit(verifiedIssuer, "delegation:create-child", parent, tx);

    if (!parent.canRedelegate || parent.remainingHops <= 0) {
      throw new AccessDenied("REDELEGATION_NOT_ALLOWED");
    }
    if (command.actions.length === 0 ||
        !command.actions.every(a => parent.actions.includes(a))) {
      throw new AccessDenied("ACTION_ESCALATION");
    }
    if (!Number.isInteger(command.remainingHops) ||
        command.remainingHops < 0 ||
        command.remainingHops > parent.remainingHops - 1 ||
        (command.canRedelegate && command.remainingHops === 0)) {
      throw new AccessDenied("DEPTH_ESCALATION");
    }

    const now = trustedClock.nowMs();
    if (now < parent.notBeforeMs || now >= parent.expiresAtMs ||
        command.expiresAtMs <= now ||
        command.expiresAtMs > parent.expiresAtMs) {
      throw new AccessDenied("INVALID_TIME_WINDOW");
    }

    const recipient = await tx.loadEligibleTenantPrincipal(
      verifiedIssuer.tenantId, command.granteeId
    );
    if (!recipient) throw new AccessDenied("INVALID_RECIPIENT");

    // Mọi field còn lại đều được lấy từ parent/server,
    // không cho client tự chọn tenant/resource/audience/purpose.
    const child = {
      id: newServerGrantId(),
      parentGrantId: parent.id,
      issuerId: verifiedIssuer.id,
      granteeId: recipient.id,
      tenantId: parent.tenantId,
      resourceId: parent.resourceId,
      actions: [...command.actions],
      audience: parent.audience,
      purpose: parent.purpose,
      notBeforeMs: Math.max(now, parent.notBeforeMs),
      expiresAtMs: command.expiresAtMs,
      canRedelegate: command.canRedelegate,
      remainingHops: command.remainingHops,
      requiresMfa: parent.requiresMfa,
      revoked: false
    };

    await tx.insertGrantWithParentVersionGuard(child, parent.version);
    await tx.appendDelegationOutbox({
      action: "delegation:created",
      grantId: child.id, parentGrantId: parent.id,
      tenantId: child.tenantId, issuerId: child.issuerId
    });
    return child.id;
  });
}
```

**Đây vẫn là giả mã:** `ChildGrantRequest` phải được parse từ dữ liệu `unknown` bằng runtime allowlist/validation trước khi tới service. Cần kiểm tra giới hạn `actions`, grantee, tenant, quota/fan-out, self-delegation, idempotency và cấu trúc trường theo chính sách. Hàm `requireCompleteActiveParentChain` được giả định kiểm tra **nguồn gốc và mọi ancestor**; nếu gọi hàm chỉ lấy parent trực tiếp thì vẫn có thể cấp G2 từ G1 đã mất root authority.

### Ghi cùng transaction, ngăn TOCTOU

Một caller có thể có quyền ở thời điểm PEP check nhưng parent bị revoke trước khi INSERT child. `insertGrantWithParentVersionGuard` và transaction phải bảo vệ parent version, authority revision, membership/ABAC cần thiết, trạng thái resource và cấp quyền hiện hành theo consistency model.

Chỉ khóa parent row **không tự khóa** mọi nguồn quyết định như owner/role policy nếu chúng nằm ở bảng/service khác. Với ranh giới service, có thể cần consistency token, command serializing, short-lived capability có thể thu hồi hoặc xác minh lại tại commit, tùy tính chất rủi ro. Không tuyên bố bảo đảm tức thời nếu hạ tầng chỉ có eventual consistency.

## 15. SQL: truy parent grant và xác minh đường đi

Với PostgreSQL, có thể bắt đầu từ leaf grant và truy ngược parent bằng recursive CTE:

```sql
-- Khái niệm: grant_id / parent_grant_id là UUID.
WITH RECURSIVE chain AS (
  SELECT
    g.grant_id, g.parent_grant_id,
    g.issuer_principal_id, g.grantee_principal_id,
    g.tenant_id, g.resource_id,
    0 AS depth,
    ARRAY[g.grant_id] AS visited
  FROM delegation_grants g
  WHERE g.grant_id = :leaf_grant_id
    AND g.tenant_id = :verified_tenant_id

  UNION ALL

  SELECT
    parent.grant_id, parent.parent_grant_id,
    parent.issuer_principal_id, parent.grantee_principal_id,
    parent.tenant_id, parent.resource_id,
    c.depth + 1,
    c.visited || parent.grant_id
  FROM delegation_grants parent
  JOIN chain c
    ON parent.grant_id = c.parent_grant_id
   AND parent.tenant_id = c.tenant_id
  WHERE c.depth < :max_depth
    AND NOT (parent.grant_id = ANY(c.visited))
)
SELECT *
FROM chain
ORDER BY depth ASC;
```

**Không được lấy số dòng SQL trả về làm bằng chứng đủ.** Query có thể dừng vì parent bị xóa, khác tenant, có chu kỳ hoặc vượt giới hạn độ sâu. PIP phải kiểm tra:

- Có leaf hợp lệ, unique và binding tới actor/action/resource đang gọi.
- Mỗi child thực sự trỏ parent đã tải; issuer(child) = grantee(parent).
- Không có chu kỳ; node cuối thật sự có `parentGrantId=null`.
- Node cuối có root proof được server xác minh.
- Tất cả grant còn hiệu lực, không revoked/expired và attenuation đúng.
- Snapshot nhất quán về parent/grant/policy/membership theo yêu cầu.
- Thiếu ancestor hoặc DB timeout là **không đủ bằng chứng cấp quyền**, không tự biến child thành root.

**Không sửa SQL thành query trộn tenant** chỉ để tìm được grant nếu parent không đúng tenant. Trường hợp đó phải được xử lý như quan hệ không hợp lệ hoặc một workflow external delegation được thiết kế riêng.

## 16. Tenant isolation và giới hạn delegated authority

Quyền `document:read@org_a/doc_17` không tự hợp lệ trên `org_b/doc_17` ngay cả khi ID tài liệu giống nhau. Khi có nhiều tenant:

- Grant, parent, resource, membership, root authority và actor phải cùng tenant theo **mô hình same-tenant** của bài.
- `tenantId` do client chọn trong URL/body/header chỉ là tham số, không phải bằng chứng quyền.
- Một admin ở org_a không tự được tạo chain delegations ở org_b.
- Nếu grant gốc được cấp trên folder, mọi cạnh parent–child phải được xác minh cùng tenant.
- Multi-tenant principal phải dùng **role/membership ở tenant thật của resource**, không dùng role mạnh nhất.
- Truy vấn list/search, nội dung file, metadata của grant và audit phải lọc theo tenant/action được phép.

### External guest và cross-tenant delegation

Nếu tổ chức chủ đích cho user ngoài org_a đọc một tài liệu org_a, đó là **nhánh policy riêng**:

```text
Grant external:
  issuer         = người có quyền share tại org_a
  grantee        = external principal đã xác minh
  resource       = doc_17@org_a
  action         = document:read
  audience       = ứng dụng / client được chỉ định
  expiresAt      = thời điểm cụ thể
  redelegation   = false (giả định an toàn ban đầu)
```

External grantee không trở thành member/admin toàn tenant. Không bỏ điều kiện tenant ở evaluator nội bộ rồi mặc định mọi guest được dùng chain nội bộ. Với external sharing cần kiểm issuer, recipient identity, link/capability binding, audience, action, resource, expiry, revoke và field-level restrictions.

## 17. Revocation: một mắt xích bị thu hồi ảnh hưởng toàn nhánh

```mermaid
flowchart TD
  A["G1 Alice → Bob"] --> B["G2 Bob → Carol"]
  A --> C["G3 Bob → Lan"]
  B --> D["G4 Carol → Dũng"]
  R["Revoke G1"] -. "vô hiệu đường chứng minh" .-> A
```

Khi G1 bị revoke, **G2, G3, G4 không còn chuỗi hợp lệ** theo chính sách continuous authority của bài, dù bản ghi grant con chưa bị xóa. Tương tự revoke G2 thì G4 mất authority path, còn G3 không bị ảnh hưởng nếu chỉ đi qua G1.

**Có hai cách triển khai chính:**

1. **Logical cascading:** giữ grant con để audit nhưng evaluator luôn kiểm tất cả ancestor; khi G1 revoked thì mọi hậu duệ không `Permit`.
2. **Materialized cascading:** đánh dấu revoke cho các descendant và phát sự kiện cache invalidation để tối ưu; vẫn phải xử lý race/partial failure và dùng nguồn thật khi đánh giá.

Không nhất thiết phải xóa vật lý mọi grant con. Giữ lịch sử thường hữu ích cho kiểm toán, nhưng dữ liệu phải có quyền xem và retention phù hợp.

### Những trigger thay đổi quyết định

- Grant cha hoặc con bị revoke, hết hạn hay đổi action/scope.
- Issuer mất root authority, owner thay đổi hoặc role bị thu hồi.
- Principal được disable, rời tenant, mất membership hoặc MFA không còn thỏa.
- Document chuyển tenant/parent/owner, bị archive hoặc thay classification.
- Policy version thay đổi, một deny mới được thêm.
- Audience, purpose hoặc context của request khác với caveats trong chain.

**Không nên “gia hạn G2” nếu G1 đã hết hạn** bằng một update đơn giản trên G2. Muốn gia hạn hợp lệ phải có nguồn authority mới và quy trình tạo/sửa grant có kiểm soát; không reset quyền gốc.

## 18. Cache, consistency và quyền theo thời điểm

Decision cache phụ thuộc **toàn bộ chain**, không chỉ leaf ID:

```text
cache key / revision context:
  subject + action + resource/tenant + audience/purpose
  + root-authority revision + grant-chain revision
  + issuer/membership/role revision
  + policy version + required context/expiry
```

Một cache `Permit` của Carol trên G2 không được tồn tại lâu hơn:

- Thời hạn hiệu lực ngắn nhất của các grant trong chain.
- Điều kiện session/MFA hoặc policy có thời hạn ngắn hơn.
- Giới hạn thu hồi mà sản phẩm đã cam kết.

**TTL ngắn chỉ là một phần của giải pháp:** nếu cần revoke tức thời, phải có invalidation/version check/consistent read hoặc không cache các quyết định nhạy cảm. Revoke G1 cần vô hiệu hoặc làm stale **các cache của mọi descendant**.

### Race tại thời điểm sử dụng

```text
t0: Carol gọi document:update; G2 còn hợp lệ
t1: PDP trả Permit
t2: Bob bị thu hồi quyền ở G1
t3: API thực hiện UPDATE theo Permit cũ
```

Với action ghi, cần transaction/guard/re-evaluation đảm bảo chính sách thu hồi và consistency đã cam kết. Nếu chỉ so `document.version`, việc G1 bị revoke có thể **không** làm document version đổi. Hệ thống cần revision của chain/authority hoặc cơ chế serialize hành động tương ứng.

## 19. Token delegation, on-behalf-of và confused deputy

Một token phát cho service **không tự bảo đảm** caller có quyền cấp tiếp quyền. Phân biệt:

1. **Authentication:** service/workload nào đang gọi và token có issuer/audience hợp lệ?
2. **Actor attribution:** service đang hành động thay ai, delegation chain nào được ủy quyền?
3. **Authorization:** chain grant có thật, còn hiệu lực, action/resource/tenant/audience/purpose được cho phép không?
4. **Execution:** service có dùng đúng quyền đã được giới hạn, hay lấy credential rộng của mình để làm thêm thao tác?

### Confused deputy

```text
Carol gọi report-service:
  "Xuất dữ liệu của org_b, tôi có grant đọc doc_17@org_a"

report-service có quyền kỹ thuật đọc dữ liệu nhiều tenant.
Nếu service chỉ check "caller đã xác thực"
và dùng quyền admin/workload của nó để xuất org_b:
  Confused deputy / privilege escalation.
```

Service cần **ràng buộc request vào actor gốc, delegated grant và target scope**, không dùng đặc quyền hạ tầng làm quyền nghiệp vụ cho người dùng. Với token exchange/on-behalf-of, validate token issuer/audience/scopes và chính sách phát token con; scope nhỏ trên token **không thay thế** đối chiếu grant thật, tenant và revocation khi ứng dụng yêu cầu.

### Không coi capability bearer là danh tính người

Một capability có thể được sử dụng bởi người nắm giữ token. Nếu chính sách yêu cầu **Carol là grantee**, cần bind token/grant tới Carol đã xác thực hoặc một proof-of-possession phù hợp. Nếu chính sách cho anonymous shared link, đó là mô hình khác: link là bearer capability có hạn, cần scope, TTL, audience, khả năng revoke và chống rò rỉ; không tự áp identity-based delegation checks của bài.

## 20. Worker và job bất đồng bộ: kiểm cả enqueue lẫn execute

Giả sử Carol có `document:read` qua G2 và yêu cầu tạo job export:

```text
POST /jobs/export
actor = Carol
resource = doc_17@org_a
delegationLeafGrant = G2
```

Để an toàn:

- Tại **enqueue**, check action `document:export` riêng (quyền `read` không tự cấp export) và scope tương ứng; không tin grant ID tùy ý từ body.
- Khi **execute**, worker có workload identity riêng, đồng thời biết actor gốc và chain đã được cấp phép; kiểm tra lại theo policy hoặc dùng capability đã được giới hạn và có cơ chế revoke phù hợp.
- Nếu G1/G2 hết hạn trước execute, không dùng `Permit` cũ vô thời hạn.
- `GET /jobs/{id}` và `/download` phải kiểm quyền xem metadata và output riêng.
- Event/outbox phải mang tenant ID thật, resource, actor, grant chain reference và policy version, tránh biến job ID thành toàn quyền.
- Khi task thất bại hoặc bị deny ở worker, không phát response/file của tenant khác; audit phân biệt request accepted và business outcome.

**`202 Accepted` không nghĩa export đã hoàn tất hoặc còn được phép mãi mãi.** Không nên kết luận an toàn chỉ vì API tại thời điểm enqueue có authorization middleware.

## 21. Audit delegation: truy được đến grant gốc

Một audit event cho Carol đọc doc_17 có thể là:

```json
{
  "requestId": "req_510",
  "actorId": "user_carol",
  "tenantId": "org_a",
  "resourceType": "document",
  "resourceId": "doc_17",
  "action": "document:read",
  "delegation": {
    "leafGrantId": "G2",
    "rootGrantId": "G1",
    "chainDepth": 2,
    "issuerPath": ["user_alice", "user_bob"],
    "grantee": "user_carol",
    "rootAuthorityRevision": "authz-221",
    "chainRevision": "grants-310"
  },
  "policyVersion": "delegation-v4",
  "decisionEffect": "Permit",
  "enforcementOutcome": "RESPONSE_ALLOWED",
  "timestamp": "2026-11-28T10:10:00Z"
}
```

Event trên là **minh họa**, không phải dữ liệu thật. Trong môi trường nhiều tenant, log path/grant history có thể chứa danh tính nhạy cảm. Chỉ lưu thông tin cần thiết, có chính sách truy cập/retention phù hợp; có thể ghi chain digest và lưu chi tiết trong kho audit phân quyền riêng.

### Audit những gì khi tạo và thu hồi grant?

| Event | Thuộc tính cần xem xét |
| --- | --- |
| `delegation:root-issued` | Root authority proof, issuer, grantee, action/scope, policy version |
| `delegation:child-issued` | Parent grant, issuer=parent grantee, attenuation, depth, expiry |
| `delegation:issue-denied` | Người gửi, action, reason, không có side effect |
| `delegation:revoked` | Grant, ai thu hồi, lý do, phạm vi hậu duệ bị ảnh hưởng |
| `delegation:used` | Actor, leaf/root, resource/action/tenant, decision và outcome |
| `delegation:indeterminate` | Lỗi PIP/proof/consistency, không thực thi |

Một `Permit` của PDP không chứng minh tài liệu đã được trả hoặc mutation đã commit; **decision** và **enforcement outcome** cần ghi riêng. Thông tin audit không được cho grantee tự sửa/xóa, nhất là khi họ có quyền quản trị resource.

## 22. Những lỗi triển khai phổ biến

| Lỗi | Kịch bản điển hình | Biện pháp |
| --- | --- | --- |
| Chỉ kiểm grant cuối | G2 còn hạn, G1 đã revoke | Kiểm toàn chain từ leaf tới root |
| Không check canRedelegate | Bob có read nhưng tự cấp quyền cho Carol | Kiểm policy cấp grant con |
| Cấp action rộng hơn parent | G2 có delete dù G1 chỉ read | Action subset enforcement |
| Gia hạn vượt cha | G2 sống đến 2027, G1 hết 2026 | Interval attenuation |
| Reset depth | Mỗi hop đặt lại `remainingHops=5` | Giảm hop theo parent |
| Ghép grant khác đường | Lấy resource từ A, TTL từ B | Parent grant ID + coherent path |
| Không xác minh root | Grant `parent=null` tự xưng được ủy quyền | Root issuer proof từ PIP |
| Không phân biệt tenant | G1@org_a cấp G2@org_b | Same-tenant constraint |
| Mù resource hierarchy | Grant folder được dùng cho document ngoài nhánh | Trusted scope/parent validation |
| Dùng client clock | Caller kéo dài TTL bằng time sai | Trusted server time |
| Tin actor trong body | `issuerId=owner` do caller gửi | Authenticated issuer, server mapping |
| Bỏ qua audience/purpose | Token web bị dùng để export nội bộ | Context/caveat validation |
| Dùng cached Permit cũ | Parent revoke nhưng child còn đọc được | Chain revision + invalidation |
| Cấp grant con rồi mới check | API trả 403 nhưng G2 đã lưu | Guard trước commit + no side effect test |
| Bỏ explicit deny | Một path allow “che” deny liên quan | Policy combining rõ |
| Worker bypass PEP | Service token admin chạy job org_b | On-behalf-of + tenant/action checks |
| Dùng grant làm authentication | Biết G2 ID thì được mạo danh Carol | Identity binding hoặc capability policy riêng |
| Unbounded recursion | Chain cycle hoặc quá sâu | Visited set/max depth/fail closed |
| Missing parent coi là root | G2 mồ côi được cho quyền | Root proof và completeness |
| Audit chỉ ghi 200/403 | Không biết ai cấp G2, revoke ra sao | Event có grant path/decision/outcome |

## 23. Ma trận kiểm thử nested delegation

Kiểm thử bằng dữ liệu tổng hợp trong môi trường được phép. Mỗi test cần đối chứng dương và xác minh **DB/event/job/output không thay đổi khi Deny**.

| # | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | G1 Alice→Bob read/update, G2 Bob→Carol read; Carol đọc doc_17 | `Permit` nếu toàn bộ policy thỏa |
| 2 | Carol update doc_17 chỉ qua G2 read | `Deny` |
| 3 | Bob update doc_17 qua G1 update | Có thể `Permit` |
| 4 | Bob phát G2 read trong giới hạn G1 | Có thể tạo grant nếu `canRedelegate` |
| 5 | Bob phát G2 delete khi G1 không có delete | Không được cấp |
| 6 | Bob phát G2 cho doc_18 khi G1 chỉ doc_17 | Không được cấp |
| 7 | Bob phát G2@org_b từ G1@org_a | Không được cấp |
| 8 | G2.expiresAt sau G1.expiresAt | Không được cấp |
| 9 | G2.notBefore trước G1.notBefore | Không hợp lệ |
| 10 | G1 `canRedelegate=false` | Bob không được phát child |
| 11 | G1 `remainingHops=0` | Không được cấp child |
| 12 | G1 remainingHops=1, G2 remainingHops=1 | Không hợp lệ |
| 13 | G2 remainingHops=0 nhưng canRedelegate=true | Không hợp lệ theo policy ví dụ |
| 14 | Carol cố phát G3 từ G2 không redelegable | Không được cấp |
| 15 | G2 issuer khác G1.grantee | Chuỗi không hợp lệ |
| 16 | G2 parentGrantId trỏ G1 giả | Chuỗi không hợp lệ |
| 17 | G2 parent=null nhưng không có root proof | Không cấp quyền |
| 18 | Parent bị xóa/không tải được | Không `Permit` |
| 19 | Quan hệ parent có chu kỳ | Không loop vô hạn, không `Permit` |
| 20 | Chain sâu hơn giới hạn | Không `Permit` |
| 21 | G1 revoke, G2 vẫn trong DB | Carol không được dùng G2 |
| 22 | G2 revoke, G1 còn hiệu lực | Carol bị deny; Bob theo G1 vẫn có thể được phép |
| 23 | G1 hết hạn, G2 chưa hết hạn (dữ liệu hỏng) | Không `Permit` |
| 24 | G2 hết hạn theo trusted clock | Không `Permit` |
| 25 | Alice mất root authority theo continuous policy | Toàn chain không còn Permit |
| 26 | Actor Carol bị disable hoặc mất membership | Không `Permit` |
| 27 | Carol thay `issuerId` hoặc `rootProof` trong body | Không ảnh hưởng quyền |
| 28 | User khác đoán ID G2 và gọi read | Không mạo danh grantee |
| 29 | Audience/purpose trong request khác caveat | Không `Permit` |
| 30 | MFA không còn đạt với G1 yêu cầu MFA | Không `Permit` |
| 31 | ACL explicit deny trên doc_17 | Không `Permit` dù chain hợp lệ |
| 32 | Carol có role admin ở org_b nhưng grant@org_a | Role B không thay scope A |
| 33 | Bob có hai grant độc lập và cố gộp action/TTL | Không tạo chain giả |
| 34 | Grant folder, doc được move ra ngoài nhánh | Không dùng authority cũ trái scope |
| 35 | Parent revoke giữa check và commit child | Không ghi child trái quyền |
| 36 | Parent revoke giữa check và document update | Guard theo consistency policy |
| 37 | Cache giữ Permit G2 sau khi G1 revoke | Phải invalidate/không vượt SLA thu hồi |
| 38 | Worker execute sau khi G2 hết hạn | Không bypass expiry/revocation |
| 39 | Download job output bằng grant chỉ read metadata | Không tải nội dung ngoài permission |
| 40 | PIP timeout hoặc missing root proof | `Indeterminate`/lỗi an toàn; không thực thi |
| 41 | GraphQL/gRPC dùng action tương đương REST | Không bypass chain/policy |
| 42 | Response lỗi lộ tên/ACL issuer tenant khác | Không tiết lộ dữ liệu nhạy cảm |
| 43 | Deny trả 403 nhưng DB đã insert G2 | Test FAIL vì side effect trái quyền |
| 44 | Audit được ghi cả chain và outcome | Có thể truy vết, không ghi secret |
| 45 | Một path hợp lệ, path khác có deny hiệu lực | Tuân rule gộp deny/allow đã định |
| 46 | Client gửi fake `tenantId=org_a` cho resource B | Không dùng scope giả |
| 47 | Đổi credential sang principal khác giữa enqueue/execute | Worker kiểm actor/workload và scope |
| 48 | Self-delegation/cycle principal theo policy cấm | Bị chặn hoặc không được reset quyền/TTL/depth |

### Test tích hợp minh họa

```ts
// Giả mã test; helpers do test suite implement.
test("revoke an ancestor invalidates nested delegate", async () => {
  const before = await api.get("/documents/doc_17", { as: "carol" });
  expect(before.status).toBe(200); // Positive control.

  await fixture.revokeGrantAsAuthorizedIssuer("G1");

  const after = await api.get("/documents/doc_17", { as: "carol" });
  expect([403, 404]).toContain(after.status);
  expect(JSON.stringify(after.body)).not.toContain("DOC_17_SECRET");
});

test("child grant cannot expand actions or tenant", async () => {
  const grantsBefore = await fixture.grantCount("org_a");
  const otherTenantGrantsBefore = await fixture.grantCount("org_b");
  const response = await api.post("/delegations", {
    parentGrantId: "G1",
    granteeId: "carol",
    actions: ["document:delete"],
    tenantId: "org_b"
  }, { as: "bob" });

  expect([400, 403, 422]).toContain(response.status);
  expect(await fixture.grantCount("org_a")).toBe(grantsBefore);
  expect(await fixture.grantCount("org_b"))
    .toBe(otherTenantGrantsBefore);
});
```

**Cần test dữ liệu thật sau Deny:** đếm grant, query DB theo tenant, event/outbox, job và output. Một endpoint trả `403` nhưng grant đã được tạo vẫn là **vi phạm**. Đối chứng dương phải chạy với grant hợp lệ, nếu không bộ negative tests có thể pass vì service/fixtures hỏng. Test giả định G2 và G1 còn hợp lệ ở thời điểm bắt đầu; production test cần reset fixture để độc lập thứ tự.

## 24. Bài tập tình huống

**Tình huống A — Quyền được nhận, quyền được cấp tiếp.** Alice cấp Bob `document:read` trên doc_17 nhưng G1 có `canRedelegate=false`. Bob vẫn tạo G2 cho Carol vì API chỉ kiểm Bob đọc được tài liệu. Sai ở đâu?

**Đáp án:** `document:read` không tự cấp `delegation:create-child`. Phải kiểm G1 `canRedelegate`, depth, action/resource scope, issuer và quyền nguồn trước khi lưu G2.

**Tình huống B — TTL không giảm.** G1 hết hạn ngày 30/11; Bob cấp G2 cho Carol đến 05/12. Nếu G2 có chữ ký hợp lệ, Carol có đọc sau 30/11 được không?

**Đáp án:** Không trong policy attenuation của bài. G2 không thể có `expiresAt` vượt G1, và khi G1 hết hiệu lực thì chuỗi không `Permit`. Chữ ký chỉ giúp kiểm tính toàn vẹn của token, không thay thế chính sách chain.

**Tình huống C — Ghép hai grant.** Bob có G1 đọc doc_17 trong một giờ và H1 cập nhật doc_18 trong một tuần. Bob tạo G2 sửa doc_17 trong một tuần. Có hợp lệ không?

**Đáp án:** Không. Không có một **authority path hợp lệ** cho `update@doc_17` trong một tuần. Không gộp action/resource/TTL từ các grant khác nhau.

**Tình huống D — Parent mồ côi.** Carol có G2 ghi `parentGrantId=G1` nhưng DB không tìm được G1 do lỗi. Developer coi G2 là root và cho quyền. Có thể làm vậy không?

**Đáp án:** Không. `parentGrantId` không null chứng minh đây không phải root. Thiếu nguồn thì PIP không đủ bằng chứng: không `Permit` và ghi lỗi/điều tra phù hợp.

**Tình huống E — Tenant khác.** Alice chỉ có quyền trên `doc_17@org_a`. Bob dùng G1 để tạo grant cho Carol trên `doc_17@org_b` (ID trùng). Vì sao phải deny?

**Đáp án:** Tenant là một phần scope. Server phải xác minh tenant thật của document và từng grant; ID trùng không tạo quyền. Nếu cần chia sẻ xuyên tenant, dùng policy external riêng.

**Tình huống F — Thu hồi khi job đang chờ.** Carol enqueue export dựa trên G2, sau đó Alice revoke G1 trước khi worker execute. Worker có nên dùng Permit lúc enqueue?

**Đáp án:** Không mặc định. Theo continuous authority, quyền của chain đã mất. Worker phải tái kiểm tra hoặc tuân cơ chế capability/time-to-live/revocation đã phê duyệt; `202` không tạo quyền vĩnh viễn.

**Tình huống G — Service có quyền rộng.** Report service có credential đọc mọi tenant. Carol gửi yêu cầu export org_b dù G2 chỉ đọc doc_17@org_a. Service dùng credential rộng để xuất B. Đây là gì?

**Đáp án:** **Confused deputy**. Workload authority kỹ thuật không được thay cho delegated authority của caller; phải bind actor, resource, tenant, action và grant chain.

**Tình huống H — Root owner đổi.** Alice là owner lúc phát G1, sau đó chuyển owner cho Lan. G2 còn hạn. Có còn hiệu lực không?

**Đáp án:** **Phụ thuộc chính sách.** Bài chọn continuous authority: mất authority root làm chain không còn `Permit`. Một sản phẩm chọn mô hình issued-grant survives phải ghi rule/expiry/revoke rõ ràng và kiểm thử nhất quán, không tự suy.

## 25. Checklist triển khai

- [ ] Có phân biệt rõ delegation một cấp, nested delegation, share, impersonation, role assignment và workload on-behalf-of?
- [ ] Actor cuối được xác thực, grant gắn đúng grantee, không dùng grant ID làm authentication mặc định?
- [ ] Mỗi child trỏ parent grant ID có thật; `issuer(child)=grantee(parent)`?
- [ ] Root grant có bằng chứng thẩm quyền phát hành từ nguồn server đáng tin, không dựa `parent=null` tự khai?
- [ ] Hệ thống xác định **continuous authority** hay **issued-grant survives** và thực thi nhất quán?
- [ ] Mọi action trong child là tập con của parent, không trộn action từ chain khác?
- [ ] Tenant/resource scope, audience, purpose và điều kiện ABAC không bị nới rộng?
- [ ] `canRedelegate` được kiểm **từng hop** và depth giảm theo parent?
- [ ] Time window con nằm trong cha; grant hết hạn/revoke ở bất kỳ hop nào không còn cho quyền?
- [ ] Chain traversal có giới hạn, visited set, phân biệt root thật với missing parent và lỗi nguồn?
- [ ] Graph/ACL/issuer/role/relation được PIP tải đầy đủ theo tenant/phiên bản nhất quán?
- [ ] PEP luôn kết hợp chain result với explicit deny, RBAC/ABAC, object/field policy và context?
- [ ] Endpoint cấp grant con có DTO allowlist, kiểm issuer, recipient và parent version trong transaction?
- [ ] Race revoke/role/owner/tenant thay đổi trước commit được xử lý theo consistency model?
- [ ] Parent revocation làm descendant cache stale/invalidated đúng cam kết thu hồi?
- [ ] Worker/job, GraphQL/gRPC/download dùng action, tenant và chain policy tương đương REST?
- [ ] Audit có leaf/root, actor/issuer path, tenant/resource, policy/authority revision, decision và outcome?
- [ ] Không lộ grant chain/owner/ACL của tenant khác cho caller chưa có quyền?
- [ ] Negative tests kiểm **không side effect**, gồm action escalation, TTL, depth, splicing, tampering, revoke và outage?

## 26. Kết luận

**Kiểm tra nested delegation** không phải chỉ tìm “một grant cấp cho Carol”. Muốn một request được cho phép, hệ thống phải chứng minh **một chuỗi quyền liên tục, đáng tin và không mở rộng** từ nguồn phát hành tới actor hiện tại: **đúng người cấp và người nhận ở từng hop; đúng action/resource/tenant; chỉ thu hẹp time window, audience, purpose, độ sâu và các điều kiện; mọi grant còn hiệu lực; nguồn authority gốc còn hợp lệ theo policy**.

Với **RBAC, ABAC, quyền cấp đối tượng và tenant** làm nền tảng, cơ chế ủy quyền lồng phải được thực thi tại **server PEP**, quyết định từ **PDP** và bằng chứng của **PIP**; đồng thời có transaction guard, thu hồi lan theo chuỗi, cache/version, kiểm toán và kiểm thử các đường đi phụ như worker, API cũ và service-to-service. Khi thiếu một mắt xích hoặc không đủ bằng chứng, **deny by default/fail closed** là lựa chọn an toàn; sự linh hoạt của delegation không được tạo đường leo thang đặc quyền vượt khỏi **least privilege**.
