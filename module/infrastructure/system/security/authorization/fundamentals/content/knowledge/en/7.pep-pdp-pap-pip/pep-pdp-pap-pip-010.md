# AuthZEN và policy API: kết nối PEP, PDP, PAP và PIP

Giả sử một ứng dụng quản lý tài liệu phải quyết định: *Lan, đang đăng nhập vào tenant A, có được sửa tài liệu `doc-42` ở trạng thái bản nháp không?* Kiểm tra quyền cần dữ liệu danh tính, vai trò trong tenant, quyền trên đúng tài liệu và trạng thái hiện tại. Nếu mỗi service tự tạo cách hỏi quyền và diễn giải kết quả, hệ thống dễ xuất hiện chính sách không nhất quán.

**AuthZEN** là sáng kiến chuẩn hóa khả năng tương tác giữa **Policy Enforcement Point (PEP)** và **Policy Decision Point (PDP)**. Thông qua **Authorization API**, thành phần thực thi có thể gửi câu hỏi *subject nào được làm action nào trên resource nào trong context nào* và nhận quyết định theo một giao diện chung. **Policy API** thường được dùng để nói đến giao diện quản trị chính sách: tạo, kiểm tra, phê duyệt, phiên bản hóa và triển khai rule. Hai loại giao diện phục vụ những việc khác nhau và cần ranh giới quyền riêng.

Bài thuộc chương **PEP PDP PAP PIP** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung liên kết authentication với authorization, RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử các lỗ hổng truy cập.

> **Phạm vi chuẩn:** Tính đến tháng 11/2026, **OpenID AuthZEN Authorization API 1.0** là đặc tả Final của OpenID Foundation, được phê duyệt tháng 1/2026. Bài dùng các thành phần và trường cơ bản của phiên bản này; các cấu trúc policy quản trị, thuộc tính nghiệp vụ và obligations có ví dụ riêng của ứng dụng đều được ghi rõ là minh họa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vai trò **PEP, PDP, PAP, PIP** và luồng đi của một quyết định phân quyền.
- Giải thích AuthZEN chuẩn hóa điều gì, những việc nào còn phụ thuộc policy engine và ứng dụng.
- Gửi yêu cầu **Access Evaluation** với `subject`, `action`, `resource`, `context` và diễn giải `decision` theo hợp đồng AuthZEN 1.0.
- Phân biệt API hỏi quyết định quyền với **policy administration API**; chỉ rõ ai được sửa policy và cách triển khai an toàn.
- Triển khai PEP phía server, giới hạn tenant và object, xử lý timeout/error theo **fail closed** và chống TOCTOU.
- Phân tích batch evaluation, authorized search, dữ liệu thuộc tính từ PIP, audit, cache và ma trận kiểm thử tích hợp.

## 2. PEP, PDP, PAP, PIP làm việc cùng nhau

| Thành phần | Tên đầy đủ | Trách nhiệm |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Chặn hoặc cho phép thao tác **trong đường đi thực thi**; gửi yêu cầu hỏi quyền, nhận decision, áp dụng obligations và ràng buộc dữ liệu |
| **PDP** | Policy Decision Point | Đánh giá chính sách dựa trên chủ thể, action, tài nguyên và ngữ cảnh; trả quyết định |
| **PAP** | Policy Administration Point | Quản trị vòng đời policy: soạn, review, phê duyệt, version, phát hành, rollback |
| **PIP** | Policy Information Point | Cung cấp hoặc hỗ trợ tra cứu thuộc tính đáng tin cậy: membership, role, owner, classification, trạng thái... |

Ví dụ user đã đăng nhập gọi `PATCH /tenants/A/documents/doc-42`. PEP là service xử lý tài liệu; PDP đánh giá policy; PIP có thể cung cấp membership/role; PAP là nơi quản trị viên có quyền phê duyệt các quy tắc `document:update`.

```mermaid
flowchart TD
    C["Client gửi request"] --> AU["Authentication: xác thực danh tính"]
    AU --> PEP["PEP tại API / service"]
    PEP -->|"AuthZEN: subject, action, resource, context"| PDP["PDP: đánh giá quyền"]
    PIP["PIP: membership, role, state, ACL"] -->|"Thuộc tính tin cậy"| PDP
    PAP["PAP: soạn, review, triển khai policy"] -->|"Policy đã phát hành"| PDP
    PDP -->|"decision true/false, context tùy chọn"| PEP
    PEP --> EN{"Được phép và thực thi đủ điều kiện?"}
    EN -- "Có" --> DATA["Truy vấn / cập nhật đúng tenant, object, version"]
    EN -- "Không" --> DENY["Từ chối an toàn"]
    DATA --> RESP["Response hợp lệ + audit"]
    DENY --> LOG["Audit/telemetry theo policy"]
```

**Lưu ý:** Authentication xác minh người gửi request; việc có danh tính hợp lệ chưa đồng nghĩa có quyền làm action. Quyết định từ PDP cũng **không tự thực thi**: PEP phải chặn request bị từ chối và bảo vệ thao tác dữ liệu thực tế. PAP không đứng trong đường request thông thường; nó cung cấp chính sách để PDP sử dụng. PIP có thể được tích hợp ngay trong PDP hoặc là dịch vụ thuộc tính độc lập.

### Control plane và data plane

- **Control plane:** PAP quản trị, kiểm thử và phát hành policy; các API thay đổi role hoặc policy cần phân quyền quản trị riêng.
- **Decision plane:** PEP hỏi PDP để nhận quyết định; AuthZEN tập trung vào giao diện giao tiếp này.
- **Enforcement/data plane:** PEP cùng repository/database thực sự giới hạn hàng dữ liệu, trường dữ liệu và hành động; kiểm toán ghi lại kết quả.

Một API quản trị policy không nên được công khai chung quyền truy cập với API hỏi quyết định. Caller được phép hỏi `can_read` không vì thế có quyền tạo rule `allow_all`.

## 3. AuthZEN là gì và không quy định điều gì?

OpenID AuthZEN xây dựng cách giao tiếp giữa hệ thống **đưa ra quyết định** và hệ thống **thực thi quyết định**. Trong Authorization API 1.0, các nhóm API quan trọng gồm:

| API | Mục đích | Trường hợp dùng |
| --- | --- | --- |
| **Access Evaluation** | Hỏi một quyết định cho một subject–action–resource | Lan có được cập nhật `doc-42` không? |
| **Access Evaluations** | Hỏi nhiều quyết định trong một request (batch/boxcarring) | Kiểm tra quyền sửa trên 20 tài liệu |
| **Search Subject / Resource / Action** | Tìm những subject, resource hoặc action **được phép** theo tiêu chí đã cho | Những tài liệu nào Lan có thể đọc? |
| **PDP metadata/discovery** | Công bố cấu hình và các endpoint/capability được hỗ trợ | PEP xác định endpoint evaluation của PDP |

Đặc tả định nghĩa **mô hình trao đổi**, một số quy tắc endpoint và thông điệp, nhưng **không bắt buộc** engine phải dùng RBAC, ABAC, ReBAC, ACL hay một ngôn ngữ policy cụ thể. AuthZEN cũng không tự làm:

- Xác thực user cuối và cấp session của ứng dụng.
- Kiểm chứng membership tenant, owner hoặc nhãn tài nguyên từ database thay cho ứng dụng.
- Thực thi lọc dữ liệu, transaction và kiểm tra phiên bản khi ghi.
- Cung cấp một **API chuẩn chung để CRUD và publish mọi loại policy**.
- Định nghĩa cú pháp bắt buộc cho các nghĩa vụ nghiệp vụ trong `context` của decision.

Vì thế, khi chọn sản phẩm “hỗ trợ AuthZEN”, cần hỏi **endpoint nào, phiên bản nào và mức tương thích nào** được hỗ trợ. Hỗ trợ Access Evaluation không có nghĩa là đã có Search API, policy editor, policy rollout hoặc công cụ kiểm toán.

## 4. Mô hình thông tin của AuthZEN Authorization API 1.0

Một yêu cầu **Access Evaluation** chứa ba trường bắt buộc `subject`, `action`, `resource` và trường `context` tùy chọn.

| Trường | Kiểu/thuộc tính cơ bản theo AuthZEN 1.0 | Ý nghĩa |
| --- | --- | --- |
| `subject` | Đối tượng có `type`, `id`; `properties` tùy chọn | Người dùng hoặc machine principal được hỏi quyền |
| `action` | Đối tượng có `name`; `properties` tùy chọn | Thao tác cần kiểm tra |
| `resource` | Đối tượng có `type`, `id`; `properties` tùy chọn | Đúng tài nguyên mà action tác động |
| `context` | Đối tượng tùy chọn, schema nghiệp vụ do hệ thống xác định | Thuộc tính môi trường/ngữ cảnh |
| `decision` (response) | Boolean bắt buộc: `true` hoặc `false` | Cho phép hoặc từ chối |
| `context` (response) | Đối tượng tùy chọn | Thông tin bổ sung, có thể gồm reason, advice, obligation theo hợp đồng riêng |

**Chú ý cách đặt tên:** Trong AuthZEN, `action` dùng `name`, không phải `type`; decision trả về **Boolean `decision`**, không phải chuỗi `effect: "PERMIT"` như trong một số mô hình policy khác. Có thể ánh xạ nội bộ `PERMIT ↔ true` và `DENY ↔ false`, nhưng không nên đánh tráo wire format.

### Ví dụ yêu cầu evaluation

Giả sử server đã xác thực user `u-17`, tải membership hoạt động ở tenant A và tài liệu `doc-42` có owner là user đó, state `DRAFT`:

```http
POST /access/v1/evaluation HTTP/1.1
Host: pdp.example.internal
Content-Type: application/json
Authorization: Bearer <pep-to-pdp-token>
X-Request-ID: req-6021

{
  "subject": {
    "type": "user",
    "id": "u-17",
    "properties": {
      "tenant_id": "tenant-A",
      "roles": ["editor"],
      "membership_status": "active"
    }
  },
  "action": {
    "name": "document:update"
  },
  "resource": {
    "type": "document",
    "id": "tenant-A/doc-42",
    "properties": {
      "tenant_id": "tenant-A",
      "owner_id": "u-17",
      "state": "DRAFT",
      "version": 8
    }
  },
  "context": {
    "tenant_id": "tenant-A",
    "request_id": "req-6021"
  }
}
```

**Phân biệt thuộc tính chuẩn và thuộc tính minh họa:** `subject.type`, `subject.id`, `action.name`, `resource.type`, `resource.id` và các trường `properties`/`context` là cấu trúc AuthZEN; còn `tenant_id`, `roles`, `membership_status`, `owner_id`, `state`, `version`, `request_id` trong body là **schema nghiệp vụ của ứng dụng**. AuthZEN không định nghĩa chung ý nghĩa bảo mật của những key này.

Ví dụ đáp ứng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-6021

{
  "decision": true
}
```

Ở đây, `decision: true` có nghĩa PDP chấp thuận thao tác với **những thuộc tính và policy đã được đánh giá**. PEP vẫn cần bảo đảm điều kiện tenant, owner, state và version không thay đổi theo cách khiến thao tác ghi vi phạm policy.

### Tránh nhầm định danh giữa các tenant

`resource.id` được đặc tả định danh trong phạm vi `resource.type`. Nếu database chỉ bảo đảm `doc-42` là duy nhất **trong tenant**, hệ thống cần cách mã hóa duy nhất và nhất quán như `tenant-A/doc-42` hoặc một định danh tài nguyên toàn cục được PEP/PDP hiểu như nhau. Đưa tenant vào `context` **không đủ** nếu chính sách và các truy vấn vẫn có khả năng lẫn ID của tenant khác.

Với subject, phải biết user ID thuộc issuer nào khi có nhiều nguồn danh tính. Không trộn `sub` trùng nhau từ các IdP khác nhau. Có thể dùng ID đã chuẩn hóa nội bộ và tra cứu issuer–subject tại thành phần xác thực đáng tin cậy.

## 5. Phân biệt HTTP thành công, từ chối quyền và lỗi PDP

Đây là điểm dễ triển khai sai nhất khi tích hợp:

| Kết quả gọi PDP | Ý nghĩa | Hành vi PEP |
| --- | --- | --- |
| HTTP `200`, JSON `{"decision": true}` | PDP **cho phép** | Thực thi obligations bắt buộc nếu có, sau đó thực hiện trong phạm vi quyền |
| HTTP `200`, JSON `{"decision": false}` | PDP **từ chối** | **Không** thực thi action; API ứng dụng trả lỗi phù hợp (`403`/`404` tùy chính sách) |
| HTTP `400` từ PDP | Request evaluation sai cú pháp/schema | Không cấp quyền; sửa lỗi tích hợp |
| HTTP `401`/`403` từ PDP | PEP thiếu xác thực hoặc không được phép gọi PDP | Không cấp quyền; kiểm tra service credential/permission |
| HTTP `5xx`, timeout, network error | Không có quyết định đáng tin | **Fail closed**; ghi telemetry và xử lý như lỗi hệ thống |
| HTTP `200` nhưng body thiếu `decision` hoặc không phải Boolean | Response không hợp lệ | Không coi là `true`; fail closed và báo lỗi tích hợp |

**Phân biệt hai lớp HTTP:** HTTP giữa **PEP và PDP** mô tả trạng thái xử lý lời gọi Authorization API; HTTP giữa **ứng dụng và client** mô tả kết quả thao tác nghiệp vụ. Một lời gọi PDP trả `200` với `decision: false` là **lời gọi thành công nhưng quyền bị từ chối**. Không dùng `response.ok === true` để kết luận user được cấp quyền.

```ts
// SAI: PDP trả HTTP 200 ngay cả khi decision=false.
if (pdpResponse.ok) {
  await updateDocument();
}

// ĐÚNG: chỉ cấp quyền khi response đã được validate có decision === true.
const evaluated = parseAuthZenDecision(await pdpResponse.json());
if (evaluated.decision !== true) {
  throw new ForbiddenError();
}
```

Không được mặc định `ALLOW` khi PDP timeout, trả body hỏng hoặc chưa tìm thấy policy áp dụng. Hệ thống có thể chọn cách biểu diễn lỗi ứng dụng là `503 Service Unavailable`, `500` hoặc mã phù hợp, nhưng vẫn phải chặn thao tác trái quyền.

## 6. PEP phía server: gắn quyết định với dữ liệu thật

Một controller cập nhật tài liệu phải làm nhiều hơn gọi PDP:

1. **Xác thực** actor ở server và xác định tenant đích.
2. **Resolve tenant principal** đang hoạt động; không lấy role từ client body.
3. **Load resource theo tenant** và các thuộc tính cần cho policy.
4. **Hỏi PDP** qua AuthZEN với subject, action, resource, context đã kiểm chứng.
5. **Chặn** khi `decision !== true` hoặc không có kết quả hợp lệ.
6. **Thực thi** action với ràng buộc tenant, object, state, version và obligation ở điểm đúng.
7. **Audit** quyết định và tác động đã thực hiện.

### Mã TypeScript minh họa

```ts
type AuthZenDecision = {
  decision: boolean;
  context?: Record<string, unknown>;
};

function parseAuthZenDecision(value: unknown): AuthZenDecision {
  if (typeof value !== "object" || value === null ||
      !("decision" in value) ||
      typeof value.decision !== "boolean") {
    throw new InvalidPdpResponseError();
  }
  // context nếu có cũng phải được validate theo schema sử dụng.
  return { decision: value.decision };
}

async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // Nếu chưa xác thực: 401.
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateUpdateFields(req.body); // Allowlist trường cho editor.

  const principal = await memberships.findActive({
    tenantId, actorId: actor.id
  });
  if (!principal) throw new ForbiddenError();

  // Truy vấn đồng thời tenant và ID; không lấy tài liệu bằng ID đơn lẻ.
  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  let decision: AuthZenDecision;
  try {
    const raw: unknown = await authZenClient.evaluate({
      subject: {
        type: "user",
        id: actor.id,
        properties: {
          tenant_id: tenantId,
          roles: principal.roles,
          membership_status: "active"
        }
      },
      action: { name: "document:update" },
      resource: {
        type: "document",
        id: tenantId + "/" + document.id,
        properties: {
          tenant_id: document.tenantId,
          owner_id: document.ownerId,
          state: document.state,
          version: document.version
        }
      },
      context: { tenant_id: tenantId }
    });
    decision = parseAuthZenDecision(raw);
  } catch (error) {
    // Không biến lỗi policy service thành mặc định ALLOW.
    auditPdpFailure(actor, tenantId, documentId, error);
    throw new ServiceUnavailableError();
  }

  if (decision.decision !== true) {
    await auditDeny(actor, tenantId, documentId, "document:update");
    throw new ForbiddenError();
  }

  // Đánh giá thành công không khóa state/owner ở database.
  // Ghi có điều kiện để tránh TOCTOU và kiểm tra bất biến.
  const changed = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: document.version,
    expectedState: "DRAFT",
    expectedOwnerId: actor.id,
    fields: input
  });
  if (!changed) throw new ConflictError();

  await auditAllow(actor, tenantId, documentId, "document:update");
  return res.status(200).json({ id: changed.id, version: changed.version });
}
```

Đây là mã **minh họa cấu trúc**, chưa phải thư viện hoàn chỉnh. `authZenClient.evaluate` phải thực sự gọi HTTPS endpoint, xác thực dịch vụ PEP với PDP, có timeout và validate response. Ví dụ giả định **policy cập nhật chỉ cho owner ở trạng thái `DRAFT`**; nếu hệ thống còn cho phép người được chia sẻ sửa thì `updateIfCurrent` cần diễn đạt đầy đủ grant đó, không dùng điều kiện owner làm sai policy.

Để tránh lỗi khi quyền bị thay đổi giữa lúc hỏi PDP và lúc ghi, transaction phải đáp ứng mức nhất quán cần thiết với **membership, ACL, resource state và version**. Một cách khác là đặt PEP gần database, kiểm tra lại policy hoặc điều kiện quyền ngay trong transaction/conditional update. Không mặc định rằng một Boolean `true` có hiệu lực vô thời hạn.

### SQL cập nhật với điều kiện

```sql
UPDATE documents
SET title = :title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :actor_id
  AND state = 'DRAFT'
  AND version = :expected_version
RETURNING document_id, version;
```

Nếu `RETURNING` không có dòng, request không được coi là ghi thành công. Có thể do thay đổi state, owner, version hoặc tài nguyên đã bị xóa; server cần trả mã lỗi theo chính sách tiết lộ thông tin phù hợp. Nếu điều kiện phụ thuộc vào membership hoặc role có thể bị thu hồi đồng thời, cần ràng buộc thêm hoặc khóa/kiểm tra trong transaction.

## 7. Access Evaluations: hỏi nhiều quyết định

Khi một trang hiển thị nhiều tài liệu, PEP có thể cần biết user được phép đọc, sửa hoặc xuất những đối tượng nào. Authorization API 1.0 hỗ trợ **Access Evaluations** để gửi nhiều đánh giá trong một lời gọi (còn gọi là **boxcarring**).

Ví dụ minh họa:

```http
POST /access/v1/evaluations HTTP/1.1
Host: pdp.example.internal
Content-Type: application/json
Authorization: Bearer <pep-to-pdp-token>

{
  "subject": { "type": "user", "id": "u-17" },
  "action": { "name": "document:read" },
  "context": { "tenant_id": "tenant-A" },
  "evaluations": [
    {
      "resource": { "type": "document", "id": "tenant-A/doc-1" }
    },
    {
      "resource": { "type": "document", "id": "tenant-A/doc-2" }
    },
    {
      "resource": { "type": "document", "id": "tenant-A/doc-3" }
    }
  ]
}
```

Phản hồi:

```json
{
  "evaluations": [
    { "decision": true },
    { "decision": false },
    { "decision": true }
  ]
}
```

Mỗi phần tử phản hồi tương ứng với một evaluation **theo cùng thứ tự**. Top-level `subject`, `action` và `context` được dùng làm giá trị mặc định cho từng evaluation khi trường đó không được chỉ định trong phần tử. Trước khi phát dữ liệu, PEP chỉ chọn các resource được phép và tiếp tục áp dụng tenant/object scoping.

**Những điều phải kiểm soát:** giới hạn kích thước batch, timeout, lỗi từng phần, phiên bản policy/thuộc tính, độ mới của dữ liệu và cách ánh xạ kết quả theo đúng thứ tự. Không vì một decision `true` mà cấp phép cho toàn bộ batch. Với danh sách dài, cân nhắc search API hoặc query predicate theo policy để tránh N+1 lời gọi.

## 8. Search API: tìm đối tượng được phép

AuthZEN 1.0 còn mô tả các **Search API** để tìm subject, resource hoặc action thỏa chính sách, ví dụ:

- **Resource Search:** “Lan được đọc những tài liệu nào?”
- **Action Search:** “Lan được làm những action nào trên `doc-42`?”
- **Subject Search:** “Những principal nào được xem `doc-42`?”

Resource Search có thể biểu diễn câu hỏi khi bỏ `resource.id` trong yêu cầu theo schema của endpoint Search tương ứng. Đây là giao diện **khám phá tập được phép**, không phải API truy vấn nội dung tài liệu; dữ liệu chi tiết vẫn cần lấy từ ứng dụng và phải giữ ranh giới tenant.

Ví dụ payload Resource Search minh họa:

```json
{
  "subject": { "type": "user", "id": "u-17" },
  "action": { "name": "document:read" },
  "resource": { "type": "document" },
  "context": { "tenant_id": "tenant-A" }
}
```

Nếu PDP triển khai Search API, PEP có thể lấy danh sách ID được phép và kết hợp với truy vấn của mình để trả đúng tài liệu. Tuy vậy:

1. **Search không thay việc kiểm tra dữ liệu nguồn:** cùng tài liệu có thể đổi state/owner sau khi PDP tạo danh sách; thời điểm sử dụng cần bảo đảm chính sách còn đúng.
2. **Không tiết lộ tập ID cho actor thiếu quyền hỏi:** PEP phải bảo vệ endpoint tìm kiếm, phạm vi tenant và metadata.
3. **Phân trang đúng:** dùng cơ chế phân trang/token do Search API xác định; tránh bỏ sót hoặc lẫn kết quả khi filter/context thay đổi.
4. **Không suy rằng mọi PDP đều hỗ trợ Search:** đây là capability tùy triển khai; kiểm tra qua metadata và hợp đồng sản phẩm.

Đối với export/search/count, cần hiểu rõ semantics: nếu bảng nguồn trả hàng ngoài quyền, chỉ lấy danh sách “được xem” ở UI là chưa đủ. Nơi đọc, đếm, tổng hợp và xuất dữ liệu cũng phải áp dụng chính sách tương ứng.

## 9. PDP metadata và khả năng tương thích

AuthZEN 1.0 có cơ chế **PDP metadata** để PEP biết endpoint và capability được cung cấp. Một PDP hỗ trợ metadata có thể công bố JSON tại đường dẫn dựa trên `/.well-known/authzen-configuration`.

Ví dụ minh họa:

```http
GET /.well-known/authzen-configuration HTTP/1.1
Host: pdp.example.internal
```

```json
{
  "policy_decision_point": "https://pdp.example.internal",
  "access_evaluation_endpoint": "https://pdp.example.internal/access/v1/evaluation",
  "access_evaluations_endpoint": "https://pdp.example.internal/access/v1/evaluations",
  "search_resource_endpoint": "https://pdp.example.internal/access/v1/search/resource"
}
```

Đây là **ví dụ dịch vụ có hỗ trợ cả ba endpoint**; không có nghĩa mọi PDP đều công bố đủ các trường tùy chọn. Khi đọc metadata, PEP phải kiểm tra ID PDP và endpoint theo đặc tả, tin cậy nguồn cấu hình, dùng HTTPS và bảo vệ chống SSRF nếu địa chỉ cấu hình có thể bị tác động bởi tenant/user. Không nên tự gọi mọi URL do client gửi vào như địa chỉ PDP.

AuthZEN giải quyết tương thích **giao diện hỏi quyền**; còn khả năng tái sử dụng policy giữa engine khác nhau phụ thuộc ngôn ngữ policy, mô hình dữ liệu, quan hệ, schema thuộc tính và quy trình triển khai. Không nên hiểu “cùng nói AuthZEN” là “di chuyển mọi rule mà không cần chuyển đổi”.

## 10. Policy API: PAP quản lý chính sách khác với PDP trả decision

**Policy decision API** trả lời câu hỏi: *“User này được làm action này lúc này không?”* **Policy administration API** giúp người có quyền: *“Tạo, sửa, kiểm tra, phê duyệt và phát hành rule nào để PDP dùng trong các câu hỏi?”*

| Tiêu chí | API quyết định (PEP ↔ PDP, AuthZEN) | API quản trị policy (PAP ↔ kho/chạy policy) |
| --- | --- | --- |
| Caller | Service thực thi quyền | Người hoặc service quản trị đã được cấp quyền chuyên biệt |
| Công việc | `evaluate`, `evaluations`, `search` | Draft, validate, test, review, publish, rollback |
| Tốc độ | Trên đường xử lý request; thường cần độ trễ thấp | Thay đổi theo quy trình; thường có review/approval |
| Đầu vào | Subject, action, resource, context | Mã policy, rule, phân quyền, metadata, version |
| Đầu ra | Quyết định và context tùy chọn | Phiên bản, trạng thái phê duyệt/triển khai, audit |
| Rủi ro | Deny/allow sai, vượt tenant, lỗi PDP | Thay đổi rule hàng loạt, privilege escalation, policy không được review |
| Tiêu chuẩn giao diện | AuthZEN 1.0 định nghĩa các API kể trên | **Không có cú pháp CRUD policy chung được AuthZEN 1.0 quy định** |

Ví dụ tổ chức có thể thiết kế API **riêng** cho PAP như:

```http
POST /internal/policies/drafts
POST /internal/policies/drafts/policy-73/validate
POST /internal/policies/drafts/policy-73/test
POST /internal/policies/drafts/policy-73/submit-review
POST /internal/policies/versions/policy-v12/publish
POST /internal/policies/versions/policy-v11/rollback
```

**Những endpoint trên hoàn toàn là ví dụ do ứng dụng tự định nghĩa; không phải endpoint tiêu chuẩn của AuthZEN.** Một policy engine cụ thể có thể cung cấp REST API, file policy trong Git, CRD Kubernetes hoặc cơ chế quản trị riêng.

### Quy trình thay đổi policy an toàn

1. **Soạn rule:** mô tả rõ subject, action, resource, context, tenant và hiệu lực.
2. **Validate cú pháp và schema:** loại điều kiện không hợp lệ, action không tồn tại, thuộc tính thiếu nguồn tin cậy.
3. **Test với ma trận ALLOW/DENY:** kiểm tra role khác nhau, owner, trạng thái, chéo tenant, revoked membership.
4. **Review và phân tách nhiệm vụ:** người được sửa policy không tự động được publish policy nhạy cảm nếu tổ chức yêu cầu người duyệt độc lập.
5. **Version và phát hành:** gắn version, quy trình canary/staging, biện pháp rollback và theo dõi tác động đến hệ thống.
6. **Audit:** ghi người thay đổi, người phê duyệt, nội dung diff thích hợp, phiên bản, thời điểm phát hành.

**PAP cũng cần authorization**: một quản trị viên của tenant A có thể được sửa policy trong A, nhưng không được sửa policy của tenant B hoặc policy toàn hệ thống nếu không có quyền riêng. Đường API quản trị là một bề mặt bảo mật quan trọng, thường phải có xác thực mạnh và review.

## 11. PIP và chất lượng thuộc tính dùng ra quyết định

AuthZEN quy định hình thức request/response, nhưng quyết định chỉ chính xác khi **thuộc tính được tin cậy**. PIP có thể cung cấp:

| Thuộc tính | Nguồn có thẩm quyền thường gặp | Rủi ro |
| --- | --- | --- |
| `subject.id`, issuer | Session/token đã xác minh và mapping tài khoản | Nhầm subject giữa issuer, token giả |
| Role trong tenant | Membership store/IAM | Dùng role tenant khác hoặc role đã bị thu hồi |
| ACL/grant object | DB phân quyền, quan hệ owner/share | Cho phép vì grant cũ hoặc resource bị chuyển owner |
| `resource.state` | Database nghiệp vụ | Quyết định dựa trên state stale |
| Classification | Kho phân loại dữ liệu do server quản lý | Client tự ghi `public` để vượt điều kiện |
| Thời gian/quy tắc môi trường | Nguồn tin cậy được chỉ định | Dùng timestamp/IP không đáng tin |

PIP có thể do PDP gọi vào lúc đánh giá, hoặc PEP tải thuộc tính rồi gửi chúng trong `properties`. Hai kiểu triển khai đều có rủi ro riêng:

- **PEP cung cấp thuộc tính:** phải xác minh nguồn và không tự tin vào role/owner/state trong request body của client.
- **PDP tự truy vấn PIP:** cần bảo vệ truy vấn PIP, timeout, tenant binding, freshness và quyền tra cứu thuộc tính.
- **Cache thuộc tính:** cần chính sách version/TTL/invalidation. Với thu hồi quyền nhạy cảm, có thể phải tra cứu hiện hành.

Không chấp nhận trường `tenant_id` ở JSON request của client làm bằng chứng rằng user có membership tại tenant đó. Một resource thuộc tenant khác vẫn bị từ chối, dù PEP đã điền tenant mục tiêu vào `context`.

## 12. Bảo mật kết nối PEP–PDP và xử lý lỗi

### Xác thực và giới hạn quyền gọi PDP

PEP gọi PDP bằng **danh tính service** đáng tin cậy qua HTTPS, có thể dùng OAuth access token dành cho PDP, mTLS hoặc cơ chế tương đương. Token dùng để xác thực PEP với PDP khác với token của user cuối trong nhiều kiến trúc; không sao chép token người dùng sang mọi dịch vụ mà thiếu yêu cầu/ủy quyền rõ ràng.

PDP cũng phải giới hạn **PEP nào được hỏi cho tenant, action, resource nào** nếu hệ thống yêu cầu; một service không có quyền quản lý tenant B không nên được sử dụng PDP như oracle để dò thông tin quyền tại tenant B. Client ngoài không nên được gọi PDP trực tiếp bằng cách tự đặt `subject.roles = ["admin"]`.

### Fail closed và khả năng sẵn sàng

Nếu PDP không phản hồi, trả lỗi hoặc body không hợp lệ:

```text
Không có quyết định đáng tin cậy
  => PEP không thực thi hành động nhạy cảm
  => ghi telemetry về lỗi (không chứa bí mật)
  => trả lỗi hệ thống phù hợp cho client
  => có retry/timeout/circuit breaker nhưng không cấp quyền mặc định
```

Để cân bằng độ trễ và khả năng sẵn sàng, có thể kết hợp cache decision cho một số trường hợp đã đánh giá với thời hạn rất ngắn và chiến lược thu hồi quyền. **Không cache `ALLOW` theo mỗi `userId` hoặc `action` đơn độc**. Key tối thiểu phải xét đúng subject/issuer, tenant, action, resource, context liên quan và policy version theo ứng dụng. Cache không được khiến tenant khác nhận quyền của nhau, và cần định nghĩa rủi ro khi membership/ACL/state thay đổi.

### Audit và bảo vệ thông tin nhạy cảm

Log quyết định có thể chứa `actorId`, `tenantPrincipalId`, `tenantId`, `action`, `resourceType/id`, kết quả, `requestId`, thời điểm, version policy và lỗi kỹ thuật theo mức thích hợp. Không log nguyên access token, credential service, dữ liệu cá nhân nhạy cảm hoặc toàn bộ payload PIP không cần thiết. Cần phân biệt:

- **Decision audit:** PDP/PEP kết luận quyền.
- **Enforcement audit:** action thực tế có được thực thi, bị chặn, hoặc xung đột trạng thái không.
- **Policy change audit:** PAP đã thay đổi rule/phiên bản nào.

Một `decision: true` không chứng minh bản ghi đã được cập nhật; một request có thể thất bại do optimistic lock hoặc nghĩa vụ bắt buộc. Log nên phản ánh đúng kết quả thực tế.

## 13. Decision context, advice và obligation

AuthZEN 1.0 trả Boolean `decision` và có thể trả đối tượng `context`. Đặc tả cho phép dùng context để mang thông tin bổ sung như lý do, advice, obligation hoặc chỉ dẫn xác thực bổ sung, nhưng **không chuẩn hóa một schema nghiệp vụ thống nhất** cho tất cả những dữ liệu đó.

Ví dụ phần mở rộng **do ứng dụng thỏa thuận**:

```json
{
  "decision": true,
  "context": {
    "obligations": [
      { "id": "redact_fields", "fields": ["personalPhone"] },
      { "id": "audit_sensitive_read" }
    ],
    "advice": [
      { "id": "display_internal_notice" }
    ]
  }
}
```

Đây **không phải schema bắt buộc của AuthZEN**. Nếu policy yêu cầu redaction trước khi trả dữ liệu, PEP phải nhận diện, validate và thực thi obligation tương ứng; **không hỗ trợ obligation bắt buộc thì từ chối phát dữ liệu**. Advice là hướng dẫn tùy chọn; không tự cấp quyền hoặc bắt buộc thực hiện theo cùng nghĩa với obligation.

Không xuất nguyên `context` về client nếu nó có lý do nội bộ, rule ID, owner hoặc nhãn dữ liệu mà actor chưa được phép biết. PEP phải có allowlist trường được công khai. Khi PDP trả `decision: false`, advice không thể đổi kết quả thành cho phép.

## 14. Kiểm thử tích hợp AuthZEN và policy API

Chuẩn bị dữ liệu:

- Tenant A: Lan là `editor` đang hoạt động, owner của `doc-A-1` (`DRAFT`); Minh là `viewer`; Hoa là `publisher`.
- Tenant B: có `doc-B-1`; Lan không có membership tenant B.
- Một số document có `PRIVATE`/`CONFIDENTIAL`, có trạng thái `APPROVED` hoặc đã bị khóa.
- Policy cập nhật tài liệu chỉ cho `editor` sở hữu tài liệu còn `DRAFT`; action publish cần quyền riêng và trạng thái hợp lệ.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| `PERMIT` hợp lệ | Lan hỏi `document:update` trên `doc-A-1` | PDP trả `200` + `decision:true`, PEP cho phép khi DB vẫn thỏa điều kiện |
| `DENY` hợp lệ | Minh hỏi update cùng tài liệu | PDP có thể trả `200` + `decision:false`; PEP chặn |
| Sai tenant | Lan hỏi document tenant B | Không đọc/ghi B; không lộ thông tin tài liệu B |
| Sai object | Lan đổi ID thành tài liệu private của người khác ở A | `decision:false` hoặc lookup từ chối theo kiến trúc |
| Stale resource state | PDP thấy `DRAFT`, DB đã đổi `IN_REVIEW` | Conditional update thất bại, không sửa tài liệu đã gửi duyệt |
| Membership bị thu hồi | Disable Lan trước request/commit | Không có quyền theo cam kết hiệu lực thu hồi |
| PDP timeout | Client không nhận quyết định | Không cấp quyền; ứng dụng xử lý lỗi hệ thống |
| PDP `401` | Service credential của PEP không hợp lệ | Không nhầm là user DENY thông thường; không cấp quyền |
| PDP trả `200` + body sai | Thiếu `decision`, `decision:"true"` dạng string | Fail closed |
| Batch | Ba tài liệu có quyền khác nhau | Quyết định giữ đúng thứ tự, không cấp cả batch vì một phần tử true |
| Search | Liệt kê các document Lan được đọc | Không lộ ID tenant B, ACL private hoặc dữ liệu metadata ngoài quyền |
| Advice không hỗ trợ | PDP trả context có advice mới | Không đổi Boolean decision |
| Obligation bắt buộc lỗi | `decision:true` nhưng không redact/audit được | Không phát dữ liệu trái policy |
| Sửa policy trái phép | User thường gọi API PAP để publish `allow_all` | Từ chối và ghi audit |
| Rollout policy | Phát hành policy version mới | Decision thay đổi như kỳ vọng; rollback có thể xác minh |
| Thuộc tính giả | Client tự gửi `role=admin`, `tenant_id=B` | PEP/PIP chỉ dùng dữ liệu đã được kiểm chứng |
| Cache lẫn tenant | Có decision đã cache cho A, hỏi lại B | Không dùng lại `ALLOW` của A cho B |

Ngoài việc kiểm tra response PDP, hãy kiểm tra **trạng thái thực tế của database, file xuất, message phát đi, audit và đường API công khai**. Ẩn nút ở UI hoặc có `decision:false` trong log không đủ nếu controller vẫn chạy lệnh ghi.

### Kiểm thử contract giữa các sản phẩm

Khi tích hợp PDP/PEP từ nhà cung cấp khác nhau, tối thiểu kiểm tra:

1. API version và endpoint đúng theo khả năng PDP công bố.
2. Request gồm đủ `subject`, `action`, `resource`; `context` tuân theo hợp đồng.
3. Boolean `decision` được parse nghiêm ngặt; HTTP lỗi được phân biệt với `decision:false`.
4. Batch trả phần tử theo thứ tự và xử lý lỗi từng phần đúng cách.
5. Search, discovery và cấu trúc `context` chỉ được dùng khi đã xác nhận hỗ trợ.
6. Khi PDP từ chối, lỗi hoặc đổi policy, PEP vẫn duy trì **deny by default**.

Có thể sử dụng bộ kiểm thử tương thích AuthZEN do OpenID Foundation cung cấp để xác minh phần giao diện mà sản phẩm triển khai. Tuy nhiên, **kiểm thử tương thích giao thức không thay thế kiểm thử chính sách nghiệp vụ** gồm tenant isolation, owner, classification, state, transaction và thu hồi quyền.

## 15. Những nhầm lẫn thường gặp

**“Dùng AuthZEN thì có sẵn chính sách phân quyền.”** AuthZEN chuẩn hóa lời hỏi và đáp ở giao diện; chính sách, PIP, PAP, cách thực thi và dữ liệu tin cậy vẫn phải được thiết kế/quản trị.

**“PDP HTTP 200 tức là ALLOW.”** HTTP `200` với `{"decision":false}` là một quyết định **từ chối thành công**.

**“PDP trả true thì có thể ghi trực tiếp.”** Cần kiểm tra action, scope của object và điều kiện dữ liệu ngay khi ghi; policy đánh giá trên state cũ dễ gặp TOCTOU.

**“Field roles/tenant từ client có thể đưa thẳng vào PDP.”** Thuộc tính giả khiến PDP quyết định dựa trên dữ liệu sai, dù giao diện API đúng chuẩn.

**“PAP và PDP có thể dùng cùng quyền truy cập.”** Quyền hỏi decision khác với quyền thay đổi toàn bộ rule; quản trị policy cần quyền, review và audit riêng.

**“Search API trả danh sách thì không cần giới hạn truy vấn.”** Tập kết quả có thể đổi theo thời gian hoặc policy; vẫn cần tenant/object scoping và kiểm soát lúc sử dụng.

**“Context chứa obligation nào thì chắc PEP đã thực hiện.”** PDP chỉ mô tả quyết định; PEP phải hiểu và thực thi nghĩa vụ bắt buộc.

**“Cache decision true là an toàn vô thời hạn.”** Role, ACL, state và policy thay đổi; cache phải có TTL/invalidation và khóa đúng ngữ cảnh.

## 16. Checklist triển khai

- Đã xác định rõ PEP, PDP, PAP, PIP và nguồn thuộc tính của mỗi loại quyền chưa?
- PEP có xác thực actor và kiểm chứng tenant principal trước khi hỏi PDP không?
- `subject`, `action.name`, `resource` và `context` đã tuân theo AuthZEN 1.0 chưa?
- Có phân biệt **HTTP 200 + decision:false** với **PDP lỗi HTTP/timeout** không?
- Chỉ `decision === true` mới được phép tiếp tục, và các obligation bắt buộc đã được thực thi chưa?
- Resource ID, tenant ID, owner, state, ACL và dữ liệu PIP có được kiểm chứng từ server không?
- Câu lệnh truy vấn/ghi có ràng buộc tenant, object, state/version và xử lý race condition không?
- Batch/search có được bảo vệ phạm vi tenant, phân trang và metadata không?
- Service PEP–PDP có dùng HTTPS, xác thực service, timeout, logging an toàn và fail closed không?
- Policy management API có review/version/rollback và authorization quản trị độc lập không?
- Cache decision/thuộc tính có cách thu hồi quyền và tránh lẫn tenant không?
- Kiểm thử đã bao phủ quyết định ALLOW/DENY, lỗi PDP, thay policy, chéo tenant, BOLA, stale state và quyền trên artifact chưa?

## Tổng kết

**AuthZEN Authorization API** cung cấp một ngôn ngữ trao đổi chung để PEP hỏi PDP: **subject nào có được thực hiện action nào trên resource nào trong context nào?** Với AuthZEN 1.0, câu trả lời cốt lõi là Boolean `decision`; HTTP thành công của lời gọi không đồng nghĩa với cấp quyền. **PAP** quản trị và phát hành chính sách; **PIP** cung cấp thuộc tính đáng tin; **PEP** chịu trách nhiệm cuối cùng khi chặn, giới hạn dữ liệu và thực thi nghĩa vụ. Việc tách **decision API** khỏi **policy management API**, kết hợp kiểm tra ở server, cô lập tenant, quyền cấp đối tượng, RBAC/ABAC, audit và kiểm thử lỗi sẽ giúp các service dùng chính sách thống nhất mà vẫn tuân thủ **least privilege** và **deny by default**.

## Tài liệu tham khảo

- [OpenID AuthZEN – Authorization API 1.0, Final Specification](https://openid.net/specs/authorization-api-1_0-final.html) — mô hình thông tin, Access Evaluation, Access Evaluations, Search, metadata và HTTPS binding.
- [OpenID Foundation – Authorization API 1.0 Final Specification Approved](https://openid.net/authorization-api-1-0-final-specification-approved/) — thông báo phê duyệt tháng 1/2026.
- [OpenID Foundation – AuthZEN Conformance Testing](https://openid.net/certification/authzen_testing/) — thông tin bộ kiểm thử giao thức và phạm vi kiểm tra tương thích.
