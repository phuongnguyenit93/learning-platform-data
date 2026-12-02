# Check chỉ ở gateway: lỗi phân quyền khi tầng nội bộ tin tưởng quá mức

Một ứng dụng có API gateway kiểm tra chữ ký JWT, hạn dùng của token và scope `documents.write`. Người dùng có token hợp lệ gọi `PATCH /tenants/A/documents/doc-7`. Gateway cho qua vì scope đúng. Nếu service phía sau nhận `documentId` rồi cập nhật ngay mà không kiểm tra tài liệu thuộc tenant nào và ai sở hữu, người đó có thể sửa tài liệu của người khác dù gateway **hoạt động đúng theo cấu hình**.

Đây là lỗi **“check chỉ ở gateway”**: coi kiểm soát truy cập ở rìa hệ thống là bằng chứng mọi hành động phía sau đều hợp lệ. Lỗi có thể dẫn tới **BOLA/IDOR**, leo thang quyền ngang hoặc dọc, truy cập chéo tenant, lạm dụng tác vụ nền, hoặc service nội bộ trở thành *confused deputy* thực hiện thao tác bằng quyền hệ thống thay người gọi không được phép.

Bài thuộc chương **Common flaws** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Mục tiêu là phân biệt **authentication** với **authorization**, dùng mô hình **subject–action–resource–context**, thực thi RBAC/ABAC và quyền cấp đối tượng/tenant đúng nơi, kiểm toán quyết định và kiểm thử nhiều đường truy cập.

## 1. Vì sao gateway không thể tự quyết định mọi quyền?

Gateway thường biết:

- Caller có token/session hợp lệ không.
- Token được phát cho client/audience/issuer nào.
- Request đi đến route và method nào.
- Có scope hoặc quyền chức năng tổng quát như `documents:write` không.
- Giới hạn tốc độ, chính sách mạng hoặc phân vùng service có được đáp ứng không.

Nhưng một số thuộc tính chỉ service nghiệp vụ hoặc database mới biết chính xác:

- `doc-7` có **thực sự** nằm trong tenant A không?
- Người gọi có membership active trong tenant đó **ở thời điểm này** không?
- Họ là owner, được chia sẻ quyền, hay có quyền của nhóm được cấp phép?
- Tài liệu còn là bản nháp, đã khóa, đã xóa mềm hay bị legal hold?
- Request này là `document.update`, `document.share`, `document.delete` hay tác vụ đặc biệt?
- Quyền vừa bị thu hồi hoặc dữ liệu đã đổi kể từ lúc gateway kiểm tra chưa?

**Gateway biết request được phép đi vào một service chưa đồng nghĩa request được phép tác động lên mọi resource của service đó.**

| Kiểm tra | Gateway có thể làm | Service/repository phải bảo đảm |
|---|---|---|
| Token có hợp lệ? | Xác minh signature, issuer, audience, expiry theo hợp đồng | Xác minh danh tính nội bộ/nguồn claims truyền đến service |
| Quyền gọi API tổng quát? | Scope `documents.write` cho nhóm route | Mapping action nghiệp vụ chính xác |
| Tenant đang được yêu cầu? | Parse URL/header làm input | Membership active và resource thuộc tenant từ nguồn đáng tin |
| Ai sở hữu document? | Thường không có dữ liệu hiện hành | Ownership/ACL/ABAC của **object cụ thể** |
| Có được thực hiện thay đổi lúc này? | Không biết toàn bộ trạng thái và đồng thời | Kiểm tra rule và điều kiện ngay lúc đọc/ghi |
| Job/export có quyền gì? | Không nhìn thấy mọi đường thực thi nền | Worker phải tự kiểm soát job/service principal, tenant, scope |

Gateway có thể thực hiện policy chi tiết **nếu** được cung cấp dữ liệu có thẩm quyền và ràng buộc được quyết định với thao tác thực tế. Tuy nhiên, các đường thực thi khác và sự thay đổi trạng thái vẫn cần được cưỡng chế an toàn. Vấn đề không nằm ở tên thành phần “gateway”, mà ở **việc thiếu PEP tại nơi thực sự đọc, sửa hoặc tiết lộ dữ liệu**.

## 2. Một tình huống IDOR/BOLA có gateway “xanh”

Giả sử có hai tenant với tài liệu:

| Document | Tenant thật | Owner | Trạng thái |
|---|---|---|---|
| `doc-11` | A | An | draft |
| `doc-12` | A | Bình | draft |
| `doc-11` (ID cục bộ khác tenant) | B | Chi | draft |

An là `editor` active tại tenant A, có scope `documents.write`. Chính sách nghiệp vụ: **editor chỉ được sửa bản nháp do chính mình sở hữu, nằm trong tenant mà họ là thành viên active**.

Luồng lỗi:

~~~mermaid
sequenceDiagram
    participant U as An - editor A
    participant G as API Gateway
    participant S as Document Service
    participant DB as Database

    U->>G: PATCH /tenants/A/documents/doc-12
    G->>G: JWT hợp lệ và scope documents.write
    G->>S: Chuyển request đã qua gateway
    S->>DB: UPDATE documents WHERE id = doc-12
    DB-->>S: 1 row updated
    S-->>G: 200 OK
    G-->>U: 200 OK
~~~

Gateway không bị vượt qua bằng cách giả token: chính **service** đã bỏ qua ownership. Nếu một service đọc theo `id` không scope tenant, tác động có thể vượt cả ranh giới tenant khi ID có thể định vị bản ghi tenant khác.

Luồng đúng phải thêm:

1. Gateway xác thực request và lọc quyền tổng quát.
2. Document service xác định **subject thực**, action `document.update`, tenant yêu cầu và object hiện hành.
3. Service/PDP đánh giá membership, role, tenant, owner, trạng thái và các điều kiện ABAC khác.
4. PEP chỉ cho thao tác nếu **ALLOW**; lỗi policy hoặc thiếu thuộc tính đáng tin → **fail closed**.
5. Repository cập nhật bằng điều kiện tenant, owner, version/status phù hợp để ngăn TOCTOU.
6. Ghi audit/log quyết định và kết quả thực thi theo chính sách bảo mật.

**Ví dụ về HTTP:** nếu token không hợp lệ, gateway/service trả **401** phù hợp; nếu token hợp lệ nhưng thiếu quyền, thường **403**; với object riêng tư có thể trả **404** để không xác nhận nó tồn tại. Việc chọn 403 hay 404 không thay thế kiểm tra quyền và không được tiết lộ thông tin về tenant khác.

## 3. Cần có nhiều Policy Enforcement Point, không nhất thiết nhân bản mọi rule

Các thành phần thường dùng:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Gateway PEP** | Chặn trước khi vào mạng/service theo chính sách rìa | Token/audience, route scope, rate limit |
| **Service PEP** | Bảo vệ lệnh nghiệp vụ và tài nguyên cụ thể | `document.update`, tenant, owner, ACL, ABAC |
| **PDP** | Đánh giá chính sách tập trung hoặc trong process | RBAC/ABAC, effect ALLOW/DENY |
| **PIP** | Cung cấp thuộc tính kiểm chứng | Membership, resource metadata, group, policy version |
| **Repository/DB guard** | Chặn truy cập hoặc ghi vượt scope tại nơi dữ liệu thay đổi | `WHERE tenant_id = ... AND owner_id = ...`, RLS |
| **Worker PEP** | Bảo vệ tác vụ nền hoặc consumer không đi qua gateway | Kiểm tra action, tenant, service identity và ủy quyền |
| **Audit** | Ghi nhận quyết định, phiên bản chính sách, actor, resource và outcome | Event deny/allow quan trọng, permission change |

~~~mermaid
flowchart TD
    A[HTTP request] --> G[Gateway: authn + coarse permission]
    G --> S[Service PEP: business action + object context]
    S --> P[PDP: policy RBAC/ABAC/tenant]
    P -->|DENY| D[Chặn + audit; 403/404]
    P -->|ALLOW| R[Repository: query/update có scope]
    R --> DB[(Database)]
    W[Async worker / internal caller] --> I[Internal PEP: caller + delegated scope]
    I --> P
    P --> L[Decision logs + policyVersion]
    R --> L
~~~

Mục tiêu là **defense in depth**, chứ không phải sao chép hàng chục điều kiện rời rạc dễ bị lệch. Có thể dùng một **policy engine/hợp đồng authorization chung** để service và worker cùng đánh giá. Repository dùng điều kiện scope tương ứng hoặc RLS như lớp cưỡng chế cuối; test phải bảo đảm policy và điều kiện SQL không mâu thuẫn.

Một gateway có thể chặn nhiều request sớm giúp tiết kiệm chi phí, nhưng **gateway ALLOW không phải là “giấy phép vĩnh viễn”** cho mọi thao tác tiếp theo.

## 4. Subject–action–resource–context phải được kết nối tại service

Xét yêu cầu sửa tài liệu. PEP cần tạo một input từ dữ liệu có thẩm quyền:

~~~json
{
  "subject": {
    "id": "user-An",
    "authenticated": true
  },
  "action": "document.update",
  "tenant": {
    "id": "tenant-A",
    "status": "active"
  },
  "membership": {
    "userId": "user-An",
    "tenantId": "tenant-A",
    "role": "editor",
    "status": "active"
  },
  "resource": {
    "id": "doc-11",
    "tenantId": "tenant-A",
    "ownerId": "user-An",
    "status": "draft",
    "version": 4
  },
  "context": {
    "policyVersion": "documents-v7"
  }
}
~~~

Không được nhận JSON này trực tiếp từ client làm bằng chứng. Cần phân biệt:

- **Requested tenant/resource:** từ URL/body/query; phải validate, chỉ dùng làm thông số tìm kiếm.
- **Verified principal:** kết quả authentication đáng tin hoặc internal identity đã được xác minh.
- **Verified membership/role:** lấy từ nguồn có thẩm quyền, còn hiệu lực.
- **Resource metadata:** lấy từ database theo tenant và chính sách hiển thị phù hợp.
- **Verified context:** trạng thái, mức xác thực, thời gian server, policy đã triển khai.

Một bộ kiểm tra chỉ dùng `scope=documents.write` và `requestedTenantId` là quá thô. Đối với BOLA, **hai user cùng role và tenant vẫn phải nhận kết quả khác nhau nếu ownership khác**.

### Gateway header không phải nguồn quyền tự thân

Cấu hình thường thấy:

~~~http
X-User-Id: user-An
X-Tenant-Id: tenant-A
X-Roles: editor
~~~

Nếu service nội bộ tin các header này mà không bảo đảm nguồn gốc, caller có thể sửa header hoặc gọi trực tiếp service để giả người khác.

Cần **một hợp đồng tin cậy cụ thể**, ví dụ:

- Gateway loại bỏ/ghi đè hoàn toàn các identity header do client cung cấp trước khi gắn header mới.
- Service chỉ chấp nhận traffic từ gateway/workload đã xác thực và ràng buộc ở tầng mạng/mesh.
- Identity context được **ký hoặc truyền trong token/assertion có audience, issuer, expiry và scope phù hợp**, service kiểm tra tính toàn vẹn.
- Khi policy cần trạng thái hiện hành, service/PIP vẫn tra cứu membership/role, không mặc định role claim còn mới.

**mTLS xác minh danh tính workload**, không tự chứng minh người dùng cuối được phép sửa document. Token nội bộ mang user context cũng không thay thế object-level check.

## 5. Các đường bypass thường bị bỏ quên

| Đường thực thi | Vì sao gateway không bảo vệ đủ? | Cơ chế cần có |
|---|---|---|
| **Địa chỉ service nội bộ** | Request có thể tới service qua mạng/mesh mà không qua public gateway | Xác thực service caller, network policy và service PEP |
| **Service-to-service RPC** | Caller đã được tin là workload, nhưng không có quyền tùy ý | Workload identity, audience, action và tenant/resource policy |
| **Message queue/worker** | Consumer xử lý payload không qua HTTP gateway | Xác minh nguồn job, phạm vi ủy quyền và quyền tại execution time |
| **Scheduled job/cron** | Không có phiên user trong request | Service principal với quyền tối thiểu và mục đích rõ |
| **GraphQL/WebSocket/gRPC** | Một gateway HTTP rule không hiểu từng operation hoặc message | PEP tại resolver/method/message |
| **Internal admin API** | Có thể được cho phép rộng vì “chỉ nội bộ” | Admin permission, step-up/approval và audit |
| **Repository gọi trực tiếp** | Một entrypoint khác bỏ qua service method có guard | Scoped repository và quy tắc bắt buộc ở data access |
| **Batch/export/search** | Gateway cho vào route nhưng không đánh giá từng object/tập dữ liệu | Filter quyền trước khi query, count, pagination và export |
| **Cache/CDN** | Hit có thể bỏ qua đường gọi service/authz | Phân vùng cache đúng scope, không trả private data từ shared cache |
| **Background retry** | User có quyền lúc enqueue nhưng bị revoke trước lúc xử lý | Ràng buộc grant/snapshot theo policy và recheck khi cần |

Không có nghĩa mọi request nội bộ đều phải mang credential người dùng cuối. Với hệ thống xử lý dữ liệu theo một quyền dịch vụ độc lập, cần **định danh và phạm vi quyền của service principal** cùng audit; với hành động *on behalf of* người dùng, cần liên kết actor kỹ thuật, người khởi tạo và ủy quyền hợp lệ, thay vì tự tin vào một ID trong message body.

## 6. Ví dụ code sai: gateway kiểm tra role, service cập nhật theo ID

Giả sử gateway đã kiểm tra scope `documents.write`:

~~~typescript
// Document service: sai, không kiểm tra object/tenant.
async function patchDocumentUnsafe(req: Request, res: Response) {
  const documentId = req.params.id;

  const updated = await db.documents.update({
    where: { id: documentId },
    data: { title: req.body.title }
  });

  return res.json(updated);
}
~~~

Lỗi:

- Không có membership trong tenant.
- Không có owner/ACL/action-specific authorization.
- `tenantId` không nằm trong điều kiện update.
- Trả object có thể chứa thuộc tính không được phép lộ.
- Không có điều kiện version/trạng thái, dễ gặp race.
- Nếu service được gọi từ worker/RPC khác, việc gateway “đã kiểm tra” hoàn toàn không còn ý nghĩa.

Đừng sửa bằng cách thêm một dòng `if (req.headers["x-role"] === "editor")`: header có thể không đáng tin và role không chứng minh ownership.

## 7. Ví dụ code đúng hơn: PEP tại service và ràng buộc tại repository

Ta chọn policy minh họa: thành viên active có role `editor` hoặc `admin` **chỉ được sửa bản nháp do mình sở hữu trong tenant hiện hành**.

Các interface sau có tính minh họa, không phải mã runnable đầy đủ. `trustedCaller` phải được middleware dựng từ identity được xác minh, không phải từ body/header tùy ý.

~~~typescript
type Principal = {
  userId: string;
};

type TrustedCaller = {
  principal: Principal;
  requestId: string;
};

type DocumentInfo = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "locked";
  version: number;
};

interface Documents {
  // Lookup theo tenant: không trả dữ liệu ngoài phạm vi.
  loadMetadataInTenant(tenantId: string, documentId: string):
    Promise<DocumentInfo | null>;

  updateOwnedDraft(args: {
    tenantId: string;
    documentId: string;
    actorId: string;
    expectedVersion: number;
    title: string;
  }): Promise<{ id: string; version: number } | null>;
}

interface Memberships {
  get(tenantId: string, userId: string):
    Promise<{ role: string; status: string } | null>;
}

interface AuthorizationPolicy {
  decide(args: {
    subject: Principal;
    action: "document.update";
    tenantId: string;
    document: DocumentInfo;
    membership: { role: string; status: string };
  }): Promise<"ALLOW" | "DENY">;
}

async function patchDocument(
  caller: TrustedCaller,
  requestedTenantId: string,
  documentId: string,
  input: { title: string; expectedVersion: number },
  repo: Documents,
  memberships: Memberships,
  policy: AuthorizationPolicy
) {
  validateIdsAndTitle(requestedTenantId, documentId, input);
  const actorId = caller.principal.userId;

  // Request tenant chỉ là yêu cầu; không tin là user đã có quyền.
  const membership = await memberships.get(requestedTenantId, actorId);
  if (!membership || membership.status !== "active") {
    throw new NotFoundError();
  }

  const document = await repo.loadMetadataInTenant(
    requestedTenantId, documentId
  );
  if (!document) throw new NotFoundError();

  const decision = await policy.decide({
    subject: caller.principal,
    action: "document.update",
    tenantId: requestedTenantId,
    document,
    membership
  });

  if (decision !== "ALLOW") throw new NotFoundError();

  // Điều kiện DB ở đây chặn nhiều thay đổi xảy ra sau PDP check.
  const updated = await repo.updateOwnedDraft({
    tenantId: requestedTenantId,
    documentId,
    actorId,
    expectedVersion: document.version,
    title: input.title
  });

  if (!updated) {
    // Không được báo thành công dựa trên ALLOW đã tính trước đó.
    throw new ConflictOrNotFoundError();
  }

  return { id: updated.id, version: updated.version };
}
~~~

Trong ví dụ:

- `validateIdsAndTitle`, `NotFoundError`, `ConflictOrNotFoundError` là các thành phần minh họa.
- `AuthorizationPolicy` phải thực thi chính sách chính xác nêu ở đầu mục: tenant đúng, role editor/admin, owner, trạng thái draft. Nếu policy có ACL/ABAC khác, điều kiện của repository cũng phải được thiết kế tương ứng.
- Service không tin rằng `requestedTenantId` là tenant được phép chỉ vì nó xuất hiện trong URL; membership active được kiểm tra.
- Lỗi của memberships/PDP không được fallback sang `ALLOW` hoặc role do client khai.
- Với action khác (`document.read`, `document.share`, `document.delete`), phải có policy riêng, không tái sử dụng quyết định `document.update`.
- Nếu dữ liệu nhạy cảm, có thể trả 404 giống trường hợp object không thấy để tránh enumeration; nội bộ vẫn ghi reason hợp lệ đã xác minh.

### Guard SQL tại lúc thực sự ghi

Một phương thức `updateOwnedDraft` có thể dùng SQL tham số hóa:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1,
    updated_at = NOW()
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Tham số: `$1` title đã validate; `$2` documentId; `$3` tenantId được yêu cầu sau khi xác minh membership; `$4` actorId từ identity đáng tin; `$5` expected document version. Kiểm tra `RETURNING`: **0 hàng** nghĩa là thao tác chưa được áp dụng, không được báo thành công.

Điều kiện này làm rõ quyền theo policy mẫu, không phải mẫu SQL chung cho mọi hệ thống. Nếu policy cho phép editor nhóm sửa tài liệu được chia sẻ, cần biểu diễn điều kiện ACL đó đồng nhất trong query và các test. Nếu cần tính nguyên tử giữa các bước khác, sử dụng transaction/locking hoặc RLS thích hợp.

### Tránh hai chính sách bị lệch nhau

Một rủi ro của defense in depth là service policy và SQL guard **không đồng bộ**: PDP mới cho phép sửa qua group nhưng SQL vẫn đòi owner, hoặc ngược lại. Cách quản lý tốt:

1. Có **một đặc tả quyền nguồn** cho mỗi action.
2. Test tích hợp policy và repository trên **cùng ma trận subject–action–resource–context**.
3. Gắn phiên bản policy/representation trong log.
4. Khi policy thay đổi, xem xét cả truy vấn, RLS, cache và các PEP.
5. Không “sửa tạm” bằng cách bỏ điều kiện SQL vì thấy test dương tính bị fail.

Repository guard là lớp phòng vệ thiết yếu, không có nghĩa cần sao chép mọi rule ở mọi nơi bằng tay.

## 8. Gọi nội bộ không đồng nghĩa người gọi đáng tin

Mô hình “chỉ gateway được expose ra Internet” giảm bề mặt tấn công, nhưng không giải quyết toàn bộ rủi ro:

- Một workload nội bộ có thể bị xâm nhập.
- Network policy/ingress có thể cấu hình sai.
- Service-to-service client có thể dùng quyền cao hơn mục đích thực.
- Job/message có thể được tạo bởi hệ thống khác hoặc dữ liệu không đáng tin.
- Service có thể tự gọi repository không kiểm tra user action.

Cần phân biệt **xác thực workload** và **phân quyền ứng dụng**.

| Câu hỏi | Kiểm soát |
|---|---|
| Service A đang gọi Service B thật không? | mTLS/service identity hoặc token nội bộ đáng tin |
| Service A có được gọi `document.update` không? | Quyền theo service principal, audience và action |
| Request đang làm thay ai? | Context ủy quyền được xác minh, không tin `X-User-Id` |
| Người dùng cuối có quyền trên doc-7 không? | Kiểm tra RBAC/ABAC/owner/tenant ở B |
| Quyền còn hiệu lực khi B thực thi không? | Nguồn membership/ACL hiện hành, version hoặc contract về snapshot |
| Nếu A gửi thiếu thông tin identity thì sao? | Không cấp quyền dựa trên mặc định “internal = trusted” |

### Confused deputy

Giả sử `export-service` dùng tài khoản hệ thống có thể đọc mọi tenant. Một API gateway cho phép người dùng gọi `POST /exports`. Nếu worker nhận `tenantId` và `documentIds` từ message rồi dùng quyền hệ thống để xuất tất cả tài liệu, service đã bị biến thành **người thực thi nhầm quyền**.

Để phòng tránh, worker phải xác minh **nguồn job và phạm vi ủy quyền**, đồng thời chỉ truy vấn dữ liệu theo tenant/resource scope được phép. Nếu nhiệm vụ cần được thực hiện theo quyền của người khởi tạo, phải xác định chính sách kiểm tra tại thời điểm enqueue và/hoặc execution. Với tác vụ kéo dài, quyền có thể bị thu hồi trước lúc thực thi; không mặc định snapshot đã cũ vẫn hợp lệ.

Một message có thể giữ `initiatedBy`, `actorService`, `requestedTenantId`, `action`, `resourceIds`, `operationId`, `authorizationReference`; **sự tồn tại của các trường này không chứng minh quyền**. Cần xác minh bằng chứng được phát hành từ nguồn tin cậy, hạn dùng, audience, scope và các điều kiện còn hiệu lực.

## 9. Các cạm bẫy với route, URL và HTTP method

Gateway thường định nghĩa policy theo route/method, ví dụ:

~~~text
GET    /documents/*   -> documents.read
PATCH  /documents/*   -> documents.write
POST   /exports       -> exports.create
~~~

Nhưng các biến thể sau có thể làm rule rìa không phản ánh đúng action:

| Tình huống | Nguy cơ |
|---|---|
| `POST /documents/{id}:share` | Scope `documents.write` không chứng minh được quyền `document.share` |
| GraphQL với một route `POST /graphql` | Action thật nằm trong resolver, không nằm ở HTTP method |
| Batch endpoint nhận nhiều ID | Một request tác động tài nguyên thuộc các owner/tenant khác nhau |
| URL rewrite, route alias, version API | Gateway và service hiểu đường dẫn khác nhau |
| HTTP method override/header đặc biệt | Một lớp cho là GET, lớp khác thực thi mutation |
| WebSocket/gRPC stream | Kiểm tra lúc kết nối chưa đủ cho từng message/action |
| Download/preview/signed URL | Dữ liệu có thể được trả từ storage/CDN không đi qua endpoint có policy ban đầu |

Phòng vệ là **xác định action tại tầng domain/service**, chuẩn hóa route/input giữa các thành phần, validate selector/resource và kiểm thử tất cả entrypoint. Không chỉ dựa vào regex URL hoặc tên method để khẳng định caller được sửa mọi đối tượng.

### 403 và 404 không được làm lộ object

Nếu service thấy ID của tenant khác, có thể trả **404** để không xác nhận document đó tồn tại. Cũng cần bảo vệ response body, metadata, count, cache, log được trả cho người dùng và thời điểm xử lý hợp lý. Tuy nhiên, không được truy vấn vượt tenant hoặc log dữ liệu ngoài quyền chỉ để cung cấp lý do chi tiết. Hệ thống nội bộ có thể lưu reason đáng tin nếu có quyền audit phù hợp.

## 10. Kiểm soát race, cache và quyền bị thu hồi

Có kiểm tra service PEP cũng chưa đủ nếu kết quả **không còn đúng tại thời điểm ghi**:

~~~text
T0: Gateway xác thực An, scope documents.write.
T1: Service kiểm tra An là owner doc-11; PDP ALLOW.
T2: Admin chuyển owner doc-11 sang Bình hoặc thu hồi membership An.
T3: Service dùng UPDATE WHERE id = doc-11.
T4: An sửa tài liệu sau khi quyền đã thay đổi.
~~~

Đây là **TOCTOU**. Cần ràng buộc owner/tenant/role/version tại UPDATE hoặc thiết kế transaction/locking phù hợp với chính sách nhất quán.

Cache cũng có thể tạo đường bypass:

- Gateway cache JWT/role cho thời gian dài sau khi membership bị thu hồi.
- Service cache `canEdit(an, doc-11)=true` rồi dùng cho action/resource khác.
- Redis cache tài liệu theo `documentId`, không phân vùng tenant/principal.
- CDN hoặc reverse proxy phục vụ nội dung riêng tư theo URL mà không revalidate quyền.
- Worker dùng authorization snapshot cũ ngoài hợp đồng được phép.

**TTL ngắn chỉ giới hạn thời gian stale**, không tự đảm bảo revoke tức thời. Khi sản phẩm cần thu hồi tức thời hoặc action rủi ro cao, phải kiểm tra nguồn thẩm quyền hiện hành hoặc dùng revision/transaction nhất quán tại nơi thực thi.

Không dùng cache ALLOW chưa được xác minh làm fallback khi PDP, membership store hoặc gateway không hoạt động. Khi không đánh giá được quyền một cách an toàn, chọn **fail closed**.

## 11. Logging và audit: nhận ra gateway ALLOW nhưng service DENY

Cần quan sát hai loại sự kiện:

1. **Gateway admission**: request đã vượt qua kiểm tra authentication/coarse scope.
2. **Service authorization decision**: action cụ thể trên resource/tenant đã được ALLOW/DENY.
3. **Enforcement outcome**: truy vấn/cập nhật hoặc job thực tế thành công, thất bại hay rollback.

Một event minh họa:

~~~json
{
  "eventType": "authorization.decision",
  "requestId": "req-84a",
  "decisionId": "dec-e12",
  "service": "document-service",
  "enforcementPoint": "document.update",
  "subject": { "type": "user", "id": "user-An" },
  "tenantId": "tenant-A",
  "resource": { "type": "document", "id": "doc-12" },
  "action": "document.update",
  "effect": "DENY",
  "reasonCode": "OWNERSHIP_REQUIRED",
  "policyVersion": "documents-v7",
  "httpStatus": 404,
  "outcome": "blocked"
}
~~~

Chỉ ghi `OWNERSHIP_REQUIRED` khi server đã xác minh đủ dữ liệu để kết luận; một truy vấn đã scope trả không hàng không chứng minh document thuộc user khác. Khi không thể biết chắc, reason trung tính như `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` phù hợp hơn.

Không ghi raw token, cookie, OTP, nội dung tài liệu hoặc header chứa bí mật. Bảo vệ quyền đọc audit theo tenant và nhiệm vụ, đặc biệt khi log có ID tài nguyên nhạy cảm. `requestId`/traceId giúp nối gateway với service, nhưng **không tự coi gateway admitted = object authorized**.

Tín hiệu đáng điều tra:

- Tỷ lệ gateway ALLOW nhưng service DENY tăng mạnh.
- User cùng scope thử nhiều object ID lạ hoặc nhiều tenant.
- Một service có thao tác thành công mà **không có** authorization decision/outcome tương ứng.
- Worker thường xuyên chạy với principal hệ thống nhưng không có authorization reference.
- API response thành công trong khi PEP đã ghi DENY cho cùng operation.
- Quyền đã thu hồi nhưng cache/session vẫn tạo ALLOW ngoài quy tắc đã thiết kế.

## 12. Ma trận kiểm thử chống lỗi “check chỉ ở gateway”

Chuẩn bị tenant A và B, Alice/Bob cùng tenant A với role `editor`, Carol là admin A, Dave thuộc tenant B, cùng một số document riêng tư và job export. **Warm cache** và gọi qua nhiều đường truy cập.

| Kịch bản | Gateway | Kết quả service/repository mong đợi |
|---|---|---|
| Alice sửa bản nháp do mình sở hữu tại A | Chấp nhận token/scope | ALLOW, chỉ cập nhật đúng object |
| Alice sửa bản nháp của Bob tại A | Có thể chấp nhận cùng scope | DENY, dữ liệu Bob giữ nguyên |
| Alice sửa tài liệu ở B bằng ID biết trước | Có thể chấp nhận scope | DENY, không lộ tenant B |
| Carol admin A yêu cầu sửa tài liệu của B | Scope/role có thể hợp lệ tại A | DENY theo tenant |
| Alice đổi `ownerId`, `tenantId`, `role` trong body | Gateway không xác minh body owner | Service không tin field tự khai, DENY nếu ngoài quyền |
| Caller truy cập service qua endpoint nội bộ không qua gateway | Không có gateway | Không được bỏ qua identity và object authorization |
| Internal service mTLS hợp lệ nhưng không có quyền sửa doc | Gateway không liên quan | DENY theo service principal/ủy quyền |
| `X-User-Id` giả được gửi trực tiếp | Có thể không qua gateway | Identity bị từ chối hoặc bỏ qua, không cấp quyền |
| Job export với tenant A nhưng ID thuộc B | Không qua public gateway | Chỉ xuất object đúng scope, không lộ B |
| Job xử lý sau khi membership bị thu hồi | Gateway đã cho enqueue trước đó | Hành vi đúng chính sách revoke/execution-time |
| GraphQL mutation sửa doc của người khác | Route chung có thể được cho qua | Resolver/service DENY |
| Batch update trộn ID của Alice và Bob | Gateway chấp nhận endpoint | Không sửa ID ngoài quyền; all-or-nothing/partial theo hợp đồng |
| API list/search/count/export của Alice | Gateway chấp nhận | Kết quả và count chỉ theo object được phép |
| `PATCH /documents/{id}:share` | Gateway có thể map scope thô | Service kiểm tra action `document.share` riêng |
| Mismatch route rewrite giữa gateway và service | Gateway rule có thể không đúng action | Service guard độc lập; không vượt quyền |
| API cache hit sau request của admin | Gateway đã kiểm tra token | Không trả dữ liệu riêng cho người thiếu quyền |
| PDP hoặc membership store timeout | Gateway token hợp lệ | Fail closed; không UPDATE |
| Role/owner thay đổi giữa PDP ALLOW và SQL UPDATE | Gateway không biết | DB precondition ngăn update sai |
| Token không hợp lệ/thiếu token | Gateway thường 401 | Service nội bộ không cấp quyền từ header client |
| Service ghi log DENY nhưng response/DB lại thành công | Gateway không phát hiện | Test phải **thất bại**, cảnh báo enforcement mismatch |

### Một test tích hợp mẫu bằng TypeScript/Supertest

Các hàm seeder/test harness dưới đây là giả định và cần triển khai trong dự án thật. Test chứng minh **gateway có thể cho qua nhưng service vẫn phải chặn**:

~~~typescript
import request from "supertest";

describe("gateway admission is not document authorization", () => {
  it("chặn editor sửa document của editor khác cùng tenant", async () => {
    const fx = await createIsolatedFixture();
    const before = await fx.db.documents.getRaw(fx.documents.bobDraft);

    // Token của Alice hợp lệ và có scope documents.write.
    // Đường này đi qua gateway/test proxy như production.
    const response = await request(fx.app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.bobDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Attempted unauthorized update",
        expectedVersion: before.version
      });

    expect(response.status).toBe(404); // Theo API contract ví dụ.
    const after = await fx.db.documents.getRaw(fx.documents.bobDraft);
    expect(after).toEqual(before);

    const emitted = await fx.db.outbox.countBusinessUpdates(
      fx.documents.bobDraft
    );
    expect(emitted).toBe(0);
  });
});
~~~

Bổ sung một test **gọi trực tiếp internal endpoint** qua test environment được cấu hình, không mở service ra Internet: request không có workload identity/ủy quyền hợp lệ phải bị chặn. Test đó chỉ nên chạy trên hệ thống nội bộ hoặc môi trường được phép, không thử quét các mạng ngoài phạm vi.

**Không chỉ assert HTTP 403/404.** Cần kiểm tra database, outbox, file/object storage, email, cache và job queue để chắc chắn thao tác trái quyền **không tạo side effect**. Nếu audit ghi nhận DENY hợp lệ, nó không được bị tính nhầm là business update.

## 13. Kiểm thử service, repository và job độc lập với gateway

Một chiến lược test nhiều tầng giúp phát hiện lỗ hổng trước khi deploy:

| Tầng | Cách test | Điều phải khẳng định |
|---|---|---|
| **Gateway** | Authentication, signature/audience, route/scope, bypass header | Request sai danh tính bị chặn ở rìa |
| **Service policy** | Test subject–action–resource–context | ALLOW/DENY theo owner/tenant/role/ABAC |
| **Service API** | Gọi endpoint có hoặc không có gateway trong fixture an toàn | Không phụ thuộc “gateway đã cho qua” |
| **Repository** | SQL integration có hai user/tenant | Read/write có scope, UPDATE 0 hàng khi ngoài quyền |
| **Worker/job** | Enqueue và replay payload giả hoặc đã revoke | Caller/grant được kiểm tra tại execute-time theo policy |
| **GraphQL/gRPC** | Gọi operation/method thực | Có PEP cho mỗi action |
| **Cache** | Warm bằng owner/admin rồi đổi principal hoặc revoke | Không dùng ALLOW/data stale |
| **Audit** | Đối chiếu decision/outcome theo requestId | Không có ALLOW/commit giả, không lộ dữ liệu nhạy cảm |

**Mutation testing** rất hữu ích: trên môi trường test, chủ ý bỏ kiểm tra `owner_id`, `tenant_id` hoặc `membership.status`. Bộ test tốt phải chuyển sang **FAIL**. Nếu bỏ owner check mà mọi test vẫn PASS, có thể test chỉ có một user hoặc một document.

**Property-based test** có thể kiểm tra các bất biến:

~~~text
P1: resource.tenantId != verifiedTenantId => không ALLOW.
P2: actor không có membership active => không ALLOW.
P3: action document.update và actor != owner => không ALLOW
    theo chính sách owner-only của bài này.
P4: service internal identity hợp lệ != quyền trên object.
P5: gateway ALLOW != quyền thực thi nếu service policy DENY.
P6: DENY => không có thay đổi nghiệp vụ hoặc event thành công.
P7: PDP/PIP lỗi => không cấp quyền bằng dữ liệu không đáng tin.
~~~

Các bất biến này phải xuất phát từ chính sách thực tế. Nếu sản phẩm cho phép admin hoặc người được ủy quyền sửa tài liệu không sở hữu, P3 phải được điều chỉnh rõ, nhưng các điều kiện tenant và ủy quyền vẫn bắt buộc.

## 14. Khi nào kiểm soát tập trung ở gateway là đủ, và khi nào không?

Không nên coi gateway là “vô dụng”. Gateway có giá trị khi kiểm soát:

- Authentication và ingress cho các API công khai.
- Scope chức năng tổng quát.
- Network/API rate limiting, mTLS và bảo vệ trước một số lớp abuse.
- Chuẩn hóa request, xác định identity context theo hợp đồng tin cậy.
- Một số quyết định global không phụ thuộc object, **nếu** không có đường đi vòng và trạng thái được quản lý đúng.

Nhưng **không đủ** khi:

- Quyền phụ thuộc owner, ACL, tenant, classification, trạng thái resource hoặc điều kiện tức thời.
- Có đường gọi nội bộ, worker, RPC, GraphQL, batch hoặc CLI quản trị không qua gateway.
- Gateway quyết định bằng role/scope quá thô so với action nghiệp vụ.
- Quyền có thể đổi sau khi request đi qua gateway.
- Service có quyền hệ thống mạnh, thực thi thay người dùng.
- Cache hoặc DB query có thể bỏ qua policy đang áp dụng.

Vì thế hướng tiếp cận là **kiểm soát tập trung ở mức định nghĩa chính sách, nhưng cưỡng chế đúng tại các điểm thực thi**. Có thể dùng PDP tập trung và nhiều PEP được thử nghiệm nhất quán, kèm query guard/database RLS khi phù hợp.

## 15. Quy trình rà soát hệ thống hiện có

Một buổi review tránh lỗi “check chỉ ở gateway” có thể làm theo trình tự:

1. **Liệt kê action rủi ro:** đọc riêng tư, sửa, xóa, share, cấp quyền, export, batch, truy cập chéo tenant.
2. **Vẽ đường thực thi:** từ gateway đến service, repository, cache, queue, worker, storage, external API.
3. **Đánh dấu mỗi PEP:** tầng nào xác minh subject, action, resource và context; tầng nào chỉ kiểm tra token/route?
4. **Kiểm tra nguồn identity:** actor/role/tenant đến từ nguồn đã xác minh hay header/body không đáng tin?
5. **Kiểm tra nguồn resource:** owner/tenant/status lấy từ DB có scope hay từ request URL?
6. **Xem query thực tế:** WHERE/JOIN có tenant, owner/ACL và version đúng chính sách?
7. **Thử gọi các entrypoint khác:** direct service API trong môi trường test, job, GraphQL, export, cache.
8. **Kiểm tra revoke/race:** role/membership đổi, resource di chuyển, cached ALLOW còn hiệu lực không?
9. **Đối chiếu log với kết quả:** gateway ALLOW, service DENY, outcome của DB có nhất quán?
10. **Bổ sung regression tests và monitoring:** mỗi lỗi phát hiện cần có test sẽ fail nếu bỏ guard tương ứng.

### Checklist trước khi phát hành

- [ ] Gateway kiểm tra authentication và coarse scope, **không** được coi là quyết định object-level cuối cùng.
- [ ] Mọi business action có service PEP đáng tin, kể cả HTTP, RPC, worker, GraphQL và admin tools.
- [ ] Actor/service principal được xác minh; không tin identity/role/tenant do client tự khai.
- [ ] Tenant membership, ownership/ACL/ABAC và resource state được kiểm tra theo dữ liệu hiện hành.
- [ ] Repository luôn giữ tenant/resource scope, có guard thích hợp khi UPDATE/DELETE.
- [ ] Policy và DB guard có ma trận test tương đương, tránh lệch quyền khi policy đổi.
- [ ] Fail closed nếu PDP/PIP không đánh giá được; không dùng cache ALLOW như fallback.
- [ ] Job nền chỉ thực thi theo quyền service hoặc delegation hợp lệ và có cơ chế revoke phù hợp.
- [ ] Response 401/403/404 đúng hợp đồng, không làm lộ resource ngoài quyền.
- [ ] Audit phân biệt gateway admission với service decision và kết quả nghiệp vụ.
- [ ] Có test âm tính giữa hai user cùng role, hai tenant, cache warm, direct internal call và race.

## 16. Tự kiểm tra

1. Một JWT hợp lệ có scope `documents.write` chứng minh được những điều gì? Nó **không** chứng minh được điều gì về `doc-12`?
2. Vì sao hai user cùng tenant và cùng role editor vẫn cần quyền cấp đối tượng?
3. Nếu gateway cấp `ALLOW` cho `PATCH /documents/12`, service và repository còn phải kiểm tra những gì?
4. Một service nội bộ có mTLS hợp lệ có thể sửa mọi document chỉ vì đã được xác thực workload không?
5. Vì sao một header `X-User-Id` có thể trở thành đường leo thang quyền?
6. Tại sao worker xử lý queue và GraphQL resolver cần có PEP riêng?
7. Nếu policy service trả ALLOW trước khi owner bị chuyển sang người khác, lớp nào cần ngăn UPDATE sai?
8. Gateway ALLOW nhưng service DENY nên được hiểu là lỗi hay là một phần bình thường của mô hình nhiều lớp?
9. Vì sao test chỉ assert HTTP 404 là chưa đủ để chứng minh không có BOLA?
10. Để xử lý lỗi này bền vững, nên tập trung **định nghĩa policy**, **enforcement**, hay cả hai theo cách nào?

**Ghi nhớ:** Authentication và coarse authorization ở gateway là **cổng vào**, không phải lời hứa rằng mọi resource phía sau đều được phép. Quyết định đúng phải gắn với **subject–action–resource–context hiện hành**, được thực thi tại service/worker và ràng buộc bởi truy vấn dữ liệu an toàn. Hệ thống nhiều lớp cần chính sách nhất quán, danh tính được xác minh, fail closed, audit và test qua cả đường trực tiếp lẫn gián tiếp để không biến gateway thành điểm kiểm tra duy nhất.
