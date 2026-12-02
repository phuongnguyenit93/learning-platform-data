# Dùng sanitizer thay authorization

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện anti-pattern **dùng sanitizer, escaping, encoding, validation hoặc parser an toàn thay cho authorization**, đặc biệt khi ứng dụng xử lý dữ liệu không tin cậy ở một điểm nhưng bỏ qua kiểm quyền tại điểm truy cập tài nguyên hay thực thi hành động.
- Phân biệt **authentication (ai đang gọi)**, **authorization (được phép làm gì trên đối tượng nào)**, **data/syntax separation (dữ liệu có trở thành lệnh không)** và **output encoding/sanitization (dữ liệu có được hiển thị đúng ngữ cảnh không)**.
- Giải thích vì sao một `documentId` là UUID hợp lệ, một truy vấn đã parameterize hay HTML đã sanitize vẫn có thể dẫn đến **BOLA/IDOR, broken function-level authorization, cross-tenant data exposure hoặc unauthorized side effects**.
- Truy vết đường **source → decoder/validator → policy enforcement point → query/tool/interpreter → effect**, xác định principal, tenant, action, resource, fields và runtime capability được sử dụng.
- Sửa các ví dụ sai trong SQL/NoSQL/ORM, Express/Node.js, Python/FastAPI, GraphQL/gRPC, HTML/template, filesystem/object storage, URL fetch/SSRF, CSV và các workflow bất đồng bộ.
- Hiểu rõ ranh giới giữa **xử lý injection** và **kiểm quyền**, kể cả khi một lỗi injection có thể làm bỏ qua kiểm quyền hoặc khi một công cụ có quyền rộng trở thành *confused deputy*.
- Thiết kế policy tại backend: deny-by-default, object/field/action-level checks, trusted identity context, tenant-scoped repositories, least privilege, kiểm tra lại ở worker/tool executor và xử lý nhất quán khi quyền thay đổi.
- Viết unit tests và integration tests với dữ liệu thật trong môi trường cô lập, gồm cross-tenant IDs, quan sát trạng thái/side effects, error mapping và cache/queue replay.
- Lập kế hoạch chuyển đổi từ `sanitizeThenExecute()`/`safeInput()` sang các API typed, bounded, đúng quyền và có audit, đồng thời sử dụng sanitizer **đúng vai trò** ở đầu ra.

Bài thuộc chương **Anti-pattern** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module học về injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài tập trung vào sai lầm **lấy một biện pháp xử lý nội dung làm bằng chứng cấp quyền**. `SPECIAL_NOTE` được cung cấp rỗng, không có ràng buộc bổ sung.

## 1. Anti-pattern: làm sạch dữ liệu rồi xem như đã được cấp quyền

Một lập luận sai thường gặp:

> “Giá trị ID đã được validate, chuỗi đã escape và nội dung trả về đã sanitize; do đó request có thể được thực hiện.”

Các công đoạn này có thể bảo vệ **định dạng và ngữ pháp**, nhưng không trả lời:

- Người đang đăng nhập có quyền **đọc** đối tượng này không?
- Người đó có quyền **sửa/xóa/chia sẻ** hay chỉ được xem?
- Đối tượng thuộc **tenant, nhóm hoặc chủ sở hữu** nào?
- Những fields nào được phép trả về?
- Có cần role, scope, purpose hoặc approval cho action nhạy cảm không?
- Runtime đang dùng service account/DB role mạnh hơn quyền thực của caller không?

**Authorization là quyết định về quyền trên tài nguyên và hành động**, không phải thuộc tính của một chuỗi đầu vào sau khi được làm sạch.

## 2. Bốn mục tiêu an ninh không thể thay thế nhau

| Cơ chế | Câu hỏi nó giải quyết | Không chứng minh điều gì? |
| --- | --- | --- |
| Authentication | Ai là principal đã được xác minh? | Principal có quyền trên resource hay không |
| Input validation | Giá trị có đúng kiểu, kích thước, định dạng, enum? | Caller có quyền dùng giá trị hợp lệ đó |
| Binding/structured API | Data có bị hiểu thành SQL/NoSQL/command source? | Quyền đọc/ghi đối tượng đang được truy vấn |
| Output encoding/sanitization | Data có trở thành HTML/JS/template syntax tại sink? | Dữ liệu đó có được phép tiết lộ |
| Authorization | Principal/action/resource/field/context được phép? | Query tự an toàn trước injection nếu vẫn ghép source |
| Runtime least privilege | Service/DB/tool được cấp những capabilities nào? | Quyền nghiệp vụ của người gọi đã được kiểm |
| Audit/monitoring | Điều gì đã được thử và thực hiện? | Một action trái quyền tự bị ngăn chặn |

Ví dụ: kết quả trả về của một truy vấn parameterized có thể hoàn toàn không bị SQL injection, nhưng nếu thiếu `WHERE tenant_id = ...` hoặc policy ACL thì vẫn lộ dữ liệu ngoài quyền. Ngược lại, user có quyền xem một báo cáo không đồng nghĩa ứng dụng được ghép raw SQL từ title của báo cáo.

## 3. Threat model đặt quyền và ngữ pháp thành hai trục độc lập

~~~mermaid
flowchart TD
  U["Request, file, stored data, tool result"] --> V["Parse and validate data shape"]
  V --> I["Authenticated principal from trusted context"]
  I --> P{"Authorize action + resource + field"}
  P -->|"Denied"| D["No access; safe error"]
  P -->|"Allowed"| Q["Structured/bound query or safe adapter"]
  Q --> R["Response field projection and contextual encoding"]
  R --> E["Authorized output / side effect"]
  S["Sanitizer / encoder"] -. "Không xác lập principal hay quyền" .-> P
~~~

Hai bất biến cần được kiểm **riêng**:

1. **Data stays data:** dữ liệu không tin cậy không tự trở thành query, command, template source, script hoặc tool instruction.
2. **Permission stays enforced:** mọi thao tác đọc/ghi/chia sẻ/thực thi trên resource đều phải được cấp quyền đúng principal và ngữ cảnh, dù input hoàn toàn hợp lệ.

Nếu một đường an toàn về cú pháp nhưng sai về quyền, đó có thể là **broken access control**. Nếu một đường có quyền đúng nhưng ghép source không an toàn, đó vẫn có thể là **injection**. Cả hai phải được sửa.

## 4. Ví dụ tối giản: UUID hợp lệ vẫn có thể là IDOR

Một API:

~~~http
GET /api/reports/5b0ac3ee-2a52-42f8-9b56-8d19e88be91d
Authorization: Bearer <test-user-token>
~~~

Giả sử ID có dạng UUID và là đối tượng có thật. Validate UUID chỉ xác nhận **cú pháp ID**; nó không cho biết:

- Report thuộc user/tenant nào.
- Có ACL/share permission hay không.
- User hiện tại có quyền xem bản full hay chỉ một public summary.
- Có bị revoke quyền từ sau khi link được tạo không.

Một thiết kế sai:

~~~js
const reportId = validateUuid(req.params.reportId);
const report = await db.query(
  "SELECT * FROM reports WHERE id = $1",
  [reportId]
);
return res.json(report.rows[0] ?? null);
~~~

Đây là **bound query**, chống được việc `reportId` biến thành SQL source, nhưng thiếu **object-level authorization**. Một user biết hoặc đoán ID của báo cáo tenant khác có thể nhận được dữ liệu ngoài quyền. UUID khó đoán là đặc tính giảm khả năng tìm kiếm ID, **không phải access control**.

## 5. Sửa IDOR bằng truy vấn có scope và field projection

Một repository minh họa PostgreSQL:

~~~js
async function loadVisibleReport(client, principal, reportId) {
  const result = await client.query(
    `SELECT id, title, created_at
       FROM reports
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3`,
    [reportId, principal.tenantId, principal.userId]
  );
  return result.rows[0] ?? null;
}
~~~

Thiết kế này giả định policy **owner-only**. Trong hệ thống thực có chia sẻ nhóm, ACL, RBAC, ABAC hoặc admin, thay bằng điều kiện policy/permission service đúng nghiệp vụ; không cố ghép mọi quyền thành một cột `owner_id`.

Các điểm cần giữ:

- `principal` được backend lấy từ **session/JWT đã xác minh**, không từ body hay query params.
- `reportId` được validate theo định dạng, nhưng chỉ là **requested resource locator**.
- Query đặt **resource-scoping predicates** trong cùng đường đọc để giảm cơ hội bỏ sót.
- `SELECT` chỉ lấy **các fields được phép**; tránh `SELECT *` nếu chứa internal fields/secrets.
- Không dựa vào client gửi `tenantId` hoặc cờ `isAdmin`.
- Test ID ngoài quyền **có thật** để thấy truy vấn trả không có row dù ID đúng.

Một query có scope vẫn cần **check action** nếu thao tác đổi từ read sang update/share/delete.

## 6. Authentication không tự bảo đảm authorization

Một endpoint có middleware:

~~~text
authenticateRequest()
validateInput()
sanitizeInput()
loadResourceById()
returnResult()
~~~

có thể thiếu policy ở bước `loadResourceById()`. Đăng nhập thành công chỉ chứng minh **danh tính**, không tự cấp tất cả quyền.

Tình huống:

- User A và user B đều đăng nhập đúng, nhưng thuộc hai tenants.
- A gửi request tới ID của B.
- `validateInput()` chấp nhận vì ID đúng format.
- `sanitizeInput()` không sửa gì vì ID không có HTML/script.
- `loadResourceById()` chỉ filter theo ID.
- Service trả dữ liệu B cho A.

Đây là **BOLA/IDOR**, không cần payload injection. Bảo vệ phải kiểm **chủ thể–đối tượng–hành động** ở backend.

## 7. Horizontal, vertical, function-level và field-level authorization

| Loại quyền bị bỏ qua | Tình huống | Kiểm soát |
| --- | --- | --- |
| Horizontal | User A đọc đơn hàng của user B | Ownership/ACL trên resource |
| Cross-tenant | Tenant A truy cập report của tenant B | Tenant isolation tại query/policy |
| Vertical | User thường gọi admin operation | RBAC/ABAC và operation scope |
| Function-level | User có quyền read nhưng gọi delete | Per-action authorization |
| Field-level | User đọc được object nhưng không được thấy `secretNote` | Projection/serializer allowlist theo policy |
| Relationship-level | Nested resource thuộc parent không cùng scope | Authz cho relation và nested lookup |
| Contextual | Quyền chỉ hợp lệ trong trạng thái/tổ chức/thời gian nhất định | Policy dựa trên trạng thái hiện tại |
| Delegated | Service/tool có quyền rộng hành động thay user | Verified delegation và resource/action checks |

Sanitizer không có đủ **principal, policy và resource metadata** để quyết định các trường hợp này. Ngay cả khi sanitizer đọc được role từ request body, role đó cũng không đáng tin nếu chưa xác thực.

## 8. Mô hình quyết định quyền đầy đủ

Một policy decision có thể xét:

~~~text
principal:
  verified user/service identity, tenant, roles/scopes

action:
  READ_REPORT / UPDATE_REPORT / SHARE_REPORT / DELETE_REPORT

resource:
  id, tenant, owner, ACL, classification, lifecycle state

context:
  request purpose, delegation, session strength,
  time, approval or organizational constraints

decision:
  ALLOW / DENY
  optional field mask, scope, obligations, reason code
~~~

**Data validation** có thể diễn ra trước hoặc sau lấy metadata tùy API và privacy policy, nhưng **không thực thi action** trước khi quyền được enforce. Khi quyền dựa vào resource state, check nên gắn gần transaction/action để tránh dùng metadata stale.

Một field `authorized=true` trong JSON request, tool response hoặc model output **không phải policy decision**. Tương tự, source IP nội bộ không tự cấp quyền với tài nguyên của người dùng.

## 9. Sanitizer có nhiều nghĩa; phải gọi tên chính xác

Trong các codebase, `sanitize()` có thể mang nhiều ý nghĩa:

- Bỏ control characters khỏi một trường text.
- Làm sạch HTML rich text theo allowlist.
- Escape HTML entities trước khi render.
- Chuẩn hóa URL/canonical string.
- Cắt kích thước hoặc loại những field không hợp lệ.
- Lọc dữ liệu nhạy cảm khỏi log.
- Chuyển input thành DTO được whitelist fields.

Mỗi biến thể giải quyết **một contract khác nhau**; không có khái niệm “một string đã được sanitize nên an toàn để dùng mọi chỗ”.

Đặt tên rõ hơn:

~~~text
parseCustomerName(...)
validateReportId(...)
buildAllowedOrderFilter(...)
sanitizeRichHtmlForPreview(...)
encodeHtmlText(...)
authorizeReportRead(...)
authorizeReportShare(...)
renderPublicReportView(...)
~~~

Tên `safeInput()` vừa mơ hồ vừa khuyến khích developer bỏ qua ranh giới downstream. **Authorization phải là hành động/capability rõ ràng**, có thông tin principal và resource.

## 10. Validation khác authorization trên cùng một field

Giả sử request:

~~~json
{
  "reportId": "r_A1",
  "title": "Báo cáo thử nghiệm"
}
~~~

Các bước độc lập:

1. Kiểm `reportId` đúng kiểu/format theo domain.
2. Kiểm `title` là string, độ dài trong giới hạn.
3. Lấy verified principal từ authn middleware.
4. Kiểm principal có quyền **UPDATE** đúng report.
5. Chỉ cho update những fields được cấp quyền.
6. Dùng bound SQL/structured ORM update.
7. Serialize response với field projection và output encoding phù hợp.
8. Audit action/result bằng structured metadata, không log secrets.

Một input hoàn toàn sạch vẫn phải bị từ chối nếu `reportId` thuộc người khác. Ngược lại, một `title` có dấu nháy hoặc dấu ngoặc HTML có thể là dữ liệu hợp lệ và nên được lưu **nguyên giá trị** khi authorization và parameter binding đúng.

## 11. Bảo vệ đúng tại policy enforcement point

Policy Enforcement Point (PEP) là nơi **thật sự ngăn thao tác** nếu policy không cho phép. Một kiến trúc có thể có:

~~~mermaid
flowchart TD
  C["Client / web / GraphQL / worker"] --> G["Gateway authn and rate limits"]
  G --> S["Application service"]
  S --> P["PEP: operation + resource authorization"]
  P -->|"Deny"| X["No effect"]
  P -->|"Allow"| A["Typed repository or tool adapter"]
  A --> DB["DB / file / external service"]
  K["Sanitization and encoding"] --> OUT["Safe output sink"]
  DB --> K
~~~

Đặt PEP phù hợp:

- Tại **resource service** thay vì chỉ ở UI.
- Tại repository/ORM adapter cho row/resource scopes khi có thể.
- Tại tool executor cho side effects, không chỉ trong LLM prompt.
- Tại background worker trước khi thực hiện job, nhất là khi quyền có thể đã đổi.
- Tại file download, CDN authorization hoặc signed-URL issuer.
- Tại GraphQL nested resolver và bulk-operation handler.

Không đẩy toàn bộ việc kiểm quyền về một frontend route guard hoặc client SDK. Đường gọi trực tiếp, legacy endpoints, scheduled jobs và alternate transports có thể bypass.

## 12. Fail-closed khi thiếu dữ liệu quyền

Một trường hợp đáng ngại:

~~~js
// KHÔNG NÊN: authorization service lỗi thì mặc định cho phép.
const allowed = await checkAccess(principal, docId)
  .catch(() => true);

if (allowed) return readDocument(docId);
~~~

Nếu policy provider timeout, thiếu principal, metadata chưa tải được hoặc token không verify, một **authorization-sensitive action** cần fail closed:

~~~js
async function requireReadAccess(policy, principal, docId) {
  if (!principal?.userId) {
    throw new Error("UNAUTHENTICATED");
  }

  let allowed = false;
  try {
    allowed = await policy.canReadDocument(principal, docId);
  } catch {
    throw new Error("AUTHORIZATION_UNAVAILABLE");
  }

  if (!allowed) throw new Error("ACCESS_DENIED");
}
~~~

Public errors có thể khác nhau theo contract, nhưng không được **đọc dữ liệu trước rồi mới xử lý lỗi**. Nếu service thiết yếu cần degraded mode, đó phải là policy riêng đã review, không là fallback `allow` âm thầm.

## 13. Express: một route vừa an toàn với SQLi vừa chặn IDOR

Đây là một ví dụ Node.js/Express sử dụng PostgreSQL `pg` minh họa **hai lớp riêng biệt**:

~~~js
app.get(
  "/api/reports/:id",
  authenticateRequest,
  async (req, res, next) => {
    try {
      const principal = req.principal; // Verified by middleware.
      const reportId = parseReportId(req.params.id);

      const result = await pool.query(
        `SELECT id, title, created_at
           FROM reports
          WHERE id = $1
            AND tenant_id = $2
            AND owner_id = $3`,
        [reportId, principal.tenantId, principal.userId]
      );

      const report = result.rows[0];
      if (!report) {
        return res.status(404).json({
          code: "REPORT_NOT_FOUND",
          requestId: req.requestId
        });
      }
      return res.status(200).json({
        id: report.id,
        title: report.title,
        createdAt: report.created_at
      });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

`authenticateRequest`, `parseReportId`, `req.principal`, `req.requestId` và error middleware là các adapters dự án phải triển khai. Ví dụ giả định policy owner-only; khi hệ thống có ACL/share role, dùng server-side permission predicate/authorization service thực.

Phân tích:

- `parseReportId` chỉ kiểm **type/format**.
- Bound values `$1`–`$3` ngăn các giá trị trở thành SQL grammar.
- Tenant/owner predicates kiểm **object-level authorization** cho use case.
- JSON serializer xuất response có schema rõ; HTML frontend sau đó còn phải render text an toàn.
- Không trả raw driver error hoặc `SELECT *` chứa các trường nội bộ.
- Không tin `req.query.tenantId`, `req.body.ownerId` hoặc `X-User-Id` do client tự khai.

**Thứ tự các lớp không có nghĩa bỏ được lớp nào.** Parameterized query vẫn phải có scope; scoped query vẫn không được ghép raw SQL.

## 14. Express: code smell “sanitize rồi tìm theo ID”

So sánh một route sai:

~~~js
// KHÔNG AN TOÀN VỀ AUTHORIZATION.
app.get("/api/invoices/:id", authenticateRequest, async (req, res) => {
  const invoiceId = sanitizeString(req.params.id);
  const invoice = await invoices.findOneById(invoiceId);

  // Dù invoiceId vô hại về syntax, object có thể thuộc tenant khác.
  res.json(invoice);
});
~~~

Một số team sửa bằng cách **giấu ID trong URL**, hash ID hoặc dùng UUID v4. Điều này làm việc đoán ID khó hơn, nhưng không kiểm quyền khi ID bị lộ qua email, referrer, logs hoặc share links.

Sửa root cause:

1. Xác định principal/tenant từ verified authentication.
2. Kiểm action `READ_INVOICE`.
3. Scope lookup theo invoice visibility policy.
4. Nếu không có quyền, không trả nội dung invoice.
5. Trả fields được phép, không phản chiếu internal metadata.
6. Test với **invoice ID thật của tenant khác**.
7. Giữ input validation nhưng không xem nó là access control.

## 15. SQL injection prevention và authorization có thể độc lập

Hai câu SQL đều parameterized:

~~~sql
-- Sai về quyền nếu chỉ lấy theo ID:
SELECT id, owner_id, secret_note
FROM documents
WHERE id = $1;

-- Đúng hơn theo policy owner-only:
SELECT id, title
FROM documents
WHERE id = $1 AND tenant_id = $2 AND owner_id = $3;
~~~

Không có SQL injection ở cả hai nếu `$1`–`$3` được bind đúng, nhưng query đầu **không kiểm người gọi**. Khi review, đừng coi chức năng “dùng prepared statements” là bằng chứng đã hoàn tất security review.

Với business data có ACL phức tạp, scope có thể dựa trên `EXISTS` với bảng quyền hoặc một permission service đáng tin. Điều quan trọng là **đối tượng được authorize trước khi lộ dữ liệu hoặc gây side effect**, chứ không phải cú pháp `AND owner_id` xuất hiện trong mọi query bất kể domain.

## 16. NoSQL: filter được build an toàn nhưng vẫn đọc sai tenant

Một MongoDB query:

~~~js
const doc = await collection.findOne(
  { _id: parseObjectId(req.params.id) },
  { projection: { title: 1, privateNotes: 1 } }
);
~~~

Không có raw operator object từ user nên nguy cơ NoSQL operator injection ở đoạn này thấp hơn; tuy nhiên thiếu tenant/owner predicates và projection còn chứa field nhạy cảm.

Hướng sửa:

~~~js
async function findVisibleDocument(collection, principal, id) {
  return collection.findOne(
    {
      _id: parseObjectId(id),
      tenantId: principal.tenantId,
      ownerId: principal.userId
    },
    {
      projection: {
        _id: 1,
        title: 1,
        updatedAt: 1
      }
    }
  );
}
~~~

Lưu ý MongoDB `_id` có thể là ObjectId hoặc kiểu khác tùy schema; `parseObjectId` là validator ví dụ. Không đưa `req.body.filter` raw vào `findOne`. Authorization có thể đòi hỏi ACL khác owner-only; **sanitizer không thể quyết định quyền document** chỉ từ một string ID.

Thêm regression test cho `aggregate()`, `updateMany()`, `deleteMany()`, array filters, `$lookup` và stored search configurations nếu project dùng các APIs đó: **bulk/nested operations** dễ bỏ sót scope.

## 17. ORM: “ORM tự escape” không đồng nghĩa query tự kiểm quyền

Một ORM có thể tự parameterize values; điều đó giúp chặn SQLi khi dùng API đúng. Nhưng một query như:

~~~ts
// Insecure access control: lookup by ID only.
const report = await prisma.report.findUnique({
  where: {id: input.reportId}
});
~~~

có thể trả report của principal khác. Giải pháp về logic:

~~~ts
const report = await prisma.report.findFirst({
  where: {
    id: input.reportId,
    tenantId: principal.tenantId,
    ownerId: principal.userId
  },
  select: {
    id: true,
    title: true,
    createdAt: true
  }
});
~~~

Đây chỉ là policy owner-only; nếu quyền truy cập dựa ACL, query cần thể hiện quan hệ quyền hoặc gọi service policy. Đồng thời:

- Dùng ORM **typed filters** thay raw SQL interpolation.
- Xem `include`, nested relations, joins và serializers có trả dữ liệu nhạy cảm ngoài scope không.
- Xem `findUnique`/`findFirst`/`findMany` khác nhau về semantics và version.
- Xem query scope trong transaction, bulk update/delete và upsert.
- Có policy cho admin/service account thay vì `if (!isAdmin) ...` rải rác.

Không chỉ chuyển `SELECT *` sang ORM rồi kết luận đã xử lý authorization.

## 18. Mass assignment: sanitized payload vẫn có thể sửa quyền

Một endpoint update profile:

~~~js
// KHÔNG AN TOÀN: payload đã sanitize nhưng field quyền vẫn do client chọn.
const clean = sanitizeObject(req.body);
await orm.user.update({
  where: {id: req.params.id},
  data: clean
});
~~~

Nếu `clean` giữ các thuộc tính như `role`, `tenantId`, `isVerified` hoặc `ownerId`, user có thể sửa **sensitive fields** mà không cần đưa ký tự injection nào.

Hướng đúng:

~~~js
function parseProfilePatch(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body) ||
      typeof body.displayName !== "string") {
    throw new Error("INVALID_PATCH");
  }

  return {
    displayName: body.displayName.trim().slice(0, 120)
  };
}

async function updateOwnProfile(repo, principal, body) {
  const patch = parseProfilePatch(body);
  return repo.updateAuthorized({
    subjectUserId: principal.userId,
    tenantId: principal.tenantId,
    patch
  });
}
~~~

Đây là mẫu **field allowlist + authorization**. Business contract thật phải kiểm length đúng (không nên âm thầm truncate nếu không phù hợp), required/optional fields, Unicode, empty values và unknown fields. `updateAuthorized()` phải enforce được policy tại repository/transaction, không chỉ tin tên hàm.

**Trường nguy hiểm không nhất thiết là SQL operator hoặc HTML tag**; đôi khi chỉ là `isAdmin: true` hợp lệ về JSON grammar.

## 19. GraphQL: variables và scalar validation không cấp quyền resolver

Một truy vấn GraphQL:

~~~graphql
query Report($id: ID!) {
  report(id: $id) {
    id
    title
    privateNotes
  }
}
~~~

GraphQL `ID!` bảo đảm một dạng input hợp lệ theo schema/runtime; không chứng minh user có quyền trên report hoặc trên field `privateNotes`.

Một resolver sai:

~~~ts
const resolvers = {
  Query: {
    report: (_parent, args, context) =>
      context.db.report.findUnique({
        where: {id: args.id}
      })
  }
};
~~~

Thiết kế đúng cần:

- Principal xác minh từ authn middleware/context do server tạo.
- Action `READ_REPORT`/resource visibility tại resolver/repository.
- Field-level authorization cho những fields nhạy cảm, không chỉ ở top-level query.
- DataLoader/cache được **scope theo principal** và ACL.
- Depth/complexity/pagination limits, không phụ thuộc sanitizer của GraphQL text.
- Errors/extension không lộ resource metadata, SQL hoặc stack.

Nếu một nested field trả object của tenant khác, sanitizer HTML vẫn có thể hiển thị nội dung đó “an toàn” nhưng **đó vẫn là data disclosure**.

## 20. gRPC: protobuf typed không phải authorization

Một gRPC handler có request:

~~~proto
message GetDocumentRequest {
  string document_id = 1;
}
~~~

Protobuf xác định kiểu wire data, nhưng không biết quyền. Một internal caller có mTLS còn cần **service/workload authorization** và, nếu thực hiện thay end user, **verified delegated user/resource scope**.

Workflow đúng:

~~~text
gRPC request
  → authenticate workload identity
  → verify delegated principal or system-job capability
  → validate document_id
  → authorize READ_DOCUMENT on target document
  → query with tenant/ACL filter
  → select allowed response fields
  → return safe gRPC status/details
~~~

Không tin metadata raw như `x-user-id`, `x-tenant-id` nếu không được gateway/authn layer xác minh. **mTLS chỉ xác thực bên kết nối**, không tự có nghĩa toàn bộ hành động của service đó được phép trên mọi tenant document.

## 21. FastAPI: Pydantic schema và `Depends` không thay policy

Một ví dụ Python/FastAPI:

~~~python
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()

class ReportPatch(BaseModel):
    title: str = Field(min_length=1, max_length=120)

@app.patch("/api/reports/{report_id}")
async def patch_report(
    report_id: str,
    body: ReportPatch,
    principal = Depends(get_verified_principal),
):
    # get_verified_principal là dependency xác thực thực.
    # Policy quyết định user có được sửa đúng report này.
    existing = await repository.load_for_update_authorized(
        report_id=report_id,
        principal=principal
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="Not found")

    result = await repository.update_title_authorized(
        report_id=report_id,
        principal=principal,
        title=body.title
    )
    return {"id": result.id, "title": result.title}
~~~

`get_verified_principal` và `repository` là các thành phần cần triển khai. Pydantic chỉ validate `title`; `load_for_update_authorized` và `update_title_authorized` phải thực hiện **resource/action policy** đúng transaction semantics.

Nếu giữa lúc check và write quyền bị revoke, cần xem lại authorization tại operation/transaction hoặc dùng conditional update. Không nên làm `load_by_id()` rồi write theo ID trần trên connection khác mà không có kiểm state.

## 22. Java/Spring: method-level checks và repository scope

Một service Java có thể dùng Bean Validation để đảm bảo `@NotBlank`, `@Size` hoặc ID format. Những annotations đó **không tự cấp quyền**.

Pseudocode mang phong cách Spring:

~~~java
public ReportView getReport(
    VerifiedPrincipal principal,
    String reportId
) {
    Report report = repository.findVisible(
        reportId,
        principal.tenantId(),
        principal.userId()
    ).orElseThrow(NotFoundException::new);

    return viewMapper.toAllowedFields(report, principal);
}
~~~

Tùy project, có thể dùng method security, policy service, query predicates hoặc database Row-Level Security. Điều cần test là enforcement **trên resource thật**, không chỉ annotation có mặt trên method.

Review thêm:

- Scheduler hoặc asynchronous calls có đi qua policy proxy/middleware không?
- Có self-invocation/bypass khiến method security không chạy tùy framework/proxy mechanism không?
- Có dùng service identity rộng thay end-user principal không?
- Repository query có ràng buộc tenant, soft-delete, version/preconditions?
- Response mapper có lộ private relations hoặc internal credentials?

**Sanitization filter và method security giải quyết hai vấn đề khác nhau**, không thể dùng cái này làm chứng cứ thay cái kia.

## 23. Database RLS: lớp hỗ trợ quyền, không thay mọi policy

Row-Level Security (RLS) ở database có thể giúp enforce row scope tại DB, chẳng hạn PostgreSQL RLS policies theo tenant context. Tuy nhiên:

- Runtime DB role phải được cấu hình đúng; một số roles có thể bypass RLS.
- Application phải thiết lập tenant context **đáng tin**, không lấy raw tenant ID do client tự khai.
- Session/transaction context phải được reset qua pool, không rò giữa requests.
- RLS thường chủ yếu xử lý **row visibility**, còn field/action/business workflow permissions có thể cần ứng dụng kiểm.
- Các queries qua admin/migration roles hoặc security-definer functions cần review riêng.
- Không dùng RLS như lý do cho phép raw SQL từ user input.
- Test với đúng DB role/driver/pooler của production, không chỉ mocks.

RLS là **defense in depth cho authorization**, giống parameter binding là cơ chế data/syntax separation. Cả hai có thể cùng cần thiết.

## 24. `403` và `404`: bảo mật response không thay quyết định quyền

Khi một resource không thuộc quyền user, API có thể trả:

- `403 Forbidden` khi policy cho phép tiết lộ resource tồn tại nhưng action bị từ chối.
- `404 Not Found` để **không xác nhận sự tồn tại** của resource ngoài visibility.
- Một mã domain/error object tương ứng cho GraphQL/gRPC/job API.

Lựa chọn dựa trên contract, privacy policy và yêu cầu client; không có một mã đúng cho mọi ứng dụng.

Một sai lầm là **đọc full resource trước, log title/owner, rồi trả 404**. Public response có thể ít thông tin nhưng dữ liệu đã đi qua telemetry/cache/tool không đúng quyền.

Để tránh *existence oracle*, hạn chế sự khác biệt vô ý giữa “không có” và “ngoài quyền” trong public details/timing khi cần. Nhưng đừng khẳng định có thể đạt constant-time cho mọi database path; ưu tiên **không lộ dữ liệu, status/error schema thống nhất và hạn chế side channels**.

## 25. Trường hợp “đã sanitize response” nhưng field vẫn nhạy cảm

Giả sử model/API trả:

~~~json
{
  "id": "report_A1",
  "title": "&lt;Quarterly Report&gt;",
  "salaryDetails": "sensitive business data",
  "internalNotes": "restricted review notes"
}
~~~

Một HTML sanitizer có thể khiến `title` được hiển thị an toàn. Nhưng nếu caller chỉ được thấy `id` và `title`, việc trả `salaryDetails`/`internalNotes` vẫn là **unauthorized field disclosure**.

Hướng tốt hơn:

~~~ts
type PublicReportView = {
  id: string;
  title: string;
};

function toPublicReportView(report: Report): PublicReportView {
  return {
    id: report.id,
    title: report.title
  };
}
~~~

Nếu có nhiều roles, dùng schema/projection theo **verified policy**; tránh serialize ORM object rồi xóa các fields bằng blacklist. **Đừng HTML-escape tại DB storage layer để “xóa nhạy cảm”**: encoding và data minimization là hai vấn đề khác nhau.

## 26. HTML sanitizer chống XSS, không chặn xem trang riêng tư

Một ứng dụng ghi chú có thể dùng HTML sanitizer đúng chuẩn khi phục vụ bài viết rich text. Điều đó hữu ích nếu nội dung có thể chứa markup nguy hiểm, nhưng:

~~~text
User A visits /notes/note_B1
  → note_B1 exists and belongs to User B
  → backend loads note_B1 without ACL
  → rich HTML sanitizer runs
  → browser displays sanitized content of User B
~~~

Không có script injection là một **thành công về XSS**, nhưng thông tin của B đã bị lộ. Cần:

1. Authenticate User A và kiểm `READ_NOTE` đối với `note_B1`.
2. Chỉ load/return data thuộc phạm vi allowed.
3. Sanitize rich HTML theo output policy (hoặc render plain text nếu phù hợp).
4. Không gửi raw private body tới client để “client sanitizer” xử lý.
5. Kiểm CDN/cache có scoped visibility phù hợp.
6. Test cả **XSS safety** và **cross-user confidentiality**.

**Sanitizer không biết một note thuộc ai nếu không có trusted policy context.**

## 27. DOM/API frontend: client-side guard không bảo vệ backend

Một UI có thể ẩn nút xóa với:

~~~jsx
function DeleteButton({canDelete, onDelete}) {
  if (!canDelete) return null;
  return <button onClick={onDelete}>Xóa</button>;
}
~~~

Đây là **UX hint**, không phải authorization enforcement. Nếu API:

~~~http
DELETE /api/documents/doc_B1
~~~

chấp nhận request vì ID hợp lệ và body đã sanitize, user có thể gọi trực tiếp qua HTTP client. Cần kiểm `DELETE_DOCUMENT` ở service/repository trước side effect, kể cả client giả hoặc SPA không render nút.

Frontend escaping giúp XSS safety; frontend role-based rendering giúp trải nghiệm, nhưng **kẻ gọi có thể không sử dụng frontend**. Đây là lý do các backend mutations phải có operation-level policy và negative tests.

## 28. Template: data-only context an toàn trước SSTI vẫn có thể lộ secret

Một template engine có trusted source:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
template = env.from_string("<h1>{{ title }}</h1>")
html = template.render(title=report.title)
~~~

Nếu `report` được đọc không đúng quyền, template data-only và autoescape **không sửa data disclosure**.

Thậm chí một template owner-controlled có thể render nhầm `secretNotes` hoặc private fields khi view model quá rộng. Hướng đúng:

- Authorization trước khi lấy/đưa tài nguyên vào render context.
- View model chỉ gồm các fields được phép.
- Trusted template source, data-only values, helper capabilities bị giới hạn.
- Contextual encoding tại output sink.
- Template cache scoped theo principal/tenant hoặc public/private representation.
- Test private report data không xuất hiện trong HTML/PDF/email dù sanitization chạy.

Phân biệt rõ **SSTI, XSS và broken access control**: ba loại lỗi có thể cùng tồn tại, nhưng biện pháp gốc khác nhau.

## 29. LDAP và XPath: escaping filter không quyết định được entry nào được xem

LDAP filter escaping và XPath variable binding có thể bảo vệ grammar khi client muốn tìm một giá trị literal. Nhưng:

- Directory bind account có thể đọc nhiều attributes/entries hơn user nên thấy.
- Base DN/search scope quá rộng có thể làm lộ organizational data.
- XPath expression có thể truy cập nodes không thuộc object scope.
- Các kết quả liên quan người dùng khác có thể được trả vì không có principal-aware policy.

Một LDAP search service nên cung cấp operation như `findVisibleEmployeeByCode(principal, code)`, không phải chỉ `sanitize(code)` rồi tìm trong toàn directory.

Tương tự với XPath/XML: parser security và grammar-safe variables chỉ giải quyết cách **biểu diễn truy vấn**. Quyền xem document/node/field phải đến từ authentication, tenant/ACL và repository policy. Response projection cần giảm attributes nhạy cảm trước khi serialize.

## 30. OS command: escape filename không cấp quyền chạy executable

Một tác vụ chuyển đổi file có thể dùng argv an toàn:

~~~python
from subprocess import run

def convert_owned_file(input_path, output_path):
    return run(
        ["/usr/bin/convert-tool", "--input", input_path,
         "--output", output_path],
        shell=False,
        check=True,
        timeout=5,
    )
~~~

Lưu ý `convert-tool` và flags là ví dụ khái niệm, không là executable thật được xác nhận; đường dẫn cần do backend resolve từ file IDs.

Ngay cả khi không có shell injection, vẫn có thể là **unauthorized operation** nếu:

- User A dùng file path/ID thuộc B.
- Process có quyền đọc `/private/tenant_B`.
- Converter tạo output public hoặc ghi đè file của người khác.
- Action `CONVERT_PRIVATE_FILE` chỉ dành cho một role nhưng endpoint không kiểm.
- Option arguments bị user chọn ngoài business contract.

Sửa bằng **file ownership/ACL**, fixed executable/argv, sandbox/OS privilege, path symlink handling và output destination policy. `shell=False` không có nghĩa caller được phép xử lý mọi file.

## 31. Filesystem/object storage: tên file đã sanitize vẫn không cấp quyền đọc

Một controller:

~~~js
const safeName = sanitizeFilename(req.params.name);
const bytes = await storage.read("documents/" + safeName);
res.send(bytes);
~~~

Có thể giảm một số path traversal nếu sanitizer đúng, nhưng không biết file thuộc ai. Nếu tất cả tenants chia sẻ prefix `documents/`, có thể lộ dữ liệu.

Hướng thiết kế:

~~~text
authenticated principal
  → requested opaque fileId
  → trusted metadata lookup
  → authorize READ_FILE using owner/tenant/ACL/classification
  → derive storage key from trusted metadata
  → read through scoped storage adapter
  → safe response headers/content policy
~~~

Không lấy `tenantId`, root folder hoặc ACL từ raw path/body. Với object storage, IAM/prefix policies và short-lived signed URLs là defense in depth; **một signed URL do service cấp sai đối tượng vẫn là broken authorization**.

Tách kiểm read/download khỏi update/overwrite/delete/list. Một quyền `READ_FILE` không cho phép ghi vào object storage key cùng tên.

## 32. URL/SSRF: destination sanitizer không thay quyền truy cập resource

Một image proxy hoặc PDF renderer có thể validate URL theo origin allowlist để chống SSRF. Nhưng còn hai câu hỏi khác:

- **Ai có quyền yêu cầu fetch** resource đó và dùng credentials nào?
- Nếu fetched content là private, **ai được nhận nội dung** hoặc public cache result?

Một dịch vụ nội bộ dùng bearer token mạnh có thể fetch report của tenant B theo URL hợp lệ từ user A. Dù origin nằm trong allowlist và không có SSRF, nó vẫn là **confused-deputy/data disclosure**.

Phòng vệ cần:

1. Cho phép business operation/asset ID đã định nghĩa thay vì generic fetch.
2. Kiểm quyền user A trên đúng asset/report trước khi fetch.
3. Giới hạn destination, redirect, DNS, network egress, timeouts và response size cho SSRF.
4. Không forward privileged tokens tới đích do caller quyết định.
5. Chỉ cache theo correct principal/resource scope.
6. Không phản chiếu secrets hoặc internal response vào user-facing error.

**URL validation giải quyết destination syntax/policy; resource authorization giải quyết ownership và mục đích được phép.**

## 33. CSV/PDF/export: output text đã escape vẫn có thể chứa dữ liệu ngoài quyền

Một export job có thể tạo CSV đúng quoting và formula-safe cell policy, hoặc PDF có template đã escape HTML. Những biện pháp này **không kiểm quyền đọc hàng trong báo cáo**.

Một thiết kế sai:

~~~text
POST /exports
  → validate format CSV/PDF
  → sanitize parameters
  → query all rows by reportId
  → write export artifact
  → return download URL
~~~

Thiết kế đúng:

- Xác thực principal và authorize `EXPORT_REPORT` trên report.
- Recheck **row/field scope** tại query để tránh xuất private relations.
- Dùng typed filters/bound params và rate/size budgets.
- Escape/sanitize theo **CSV/PDF/HTML output sink** riêng.
- Tạo artifact private theo owner/tenant, có retention/expiry/download policy.
- Người có download URL phải có quyền theo chính sách; URL không nên được tạo public chỉ vì đã qua sanitizer.
- Audit export requester, action, resource, outcome, không dump raw exported data.
- Worker phải giữ đúng principal/delegation và kiểm lại nếu quyền bị revoke.

Một CSV đã an toàn trước spreadsheet formula injection vẫn có thể là **data exfiltration** nếu chứa hàng không thuộc quyền.

## 34. Cache/CDN: sanitizer trước cache không sửa lộ dữ liệu chéo user

Một lỗi:

~~~text
User A requests /api/reports/r1
  → backend authorization succeeds for User A
  → HTML sanitizer runs
  → response cached by key reportId=r1

User B requests /api/reports/r1
  → shared cache returns A's representation
  → no authorization recheck
~~~

Ngay cả khi HTML output sạch, User B đã xem representation riêng của A. Cần:

- Chính sách rõ **public vs private cache**.
- Cache key/scoping theo principal/tenant/authorization context nếu caching per-user views; hoặc reauthorize trước khi phục vụ.
- Tránh cache object đầy đủ rồi chỉ “strip fields” bằng blacklist khi response.
- Permission/ACL revocation phải có cache invalidation hoặc bounded freshness policy phù hợp.
- Không dùng `Cache-Control: public` cho private responses chỉ vì output được sanitize.
- Test hai users cùng resource ID với quyền khác nhau và thời điểm revoke khác nhau.
- Với CDN/signed URLs, kiểm origin authentication, token scope và expiry.

**Sanitizer không thay đúng cache partition và authorization semantics.**

## 35. Queue/worker: một message đã validate vẫn không mang quyền vĩnh viễn

Một job được tạo lúc T0:

~~~text
T0: user_A authorized to export report_A
T1: job is enqueued
T2: report_A access is revoked
T3: worker executes using powerful service credential
~~~

Schema validation/sanitization của job payload không chứng minh **quyền tại T3**. Tùy nghiệp vụ, worker cần:

- Lưu verified provenance, requester, tenant, purpose, scope và enqueue-time decision metadata.
- Xác định chính sách **revalidate at execution** hoặc dùng bounded delegated capability có expiry.
- Không chấp nhận role/tenant/authorized flags do producer/client tự khai.
- Check resource current state/ACL và action trước side effect.
- Xác minh input vẫn là data khi thành SQL/command/template/source.
- Kiểm idempotency, queue replay, retries và dead-letter redrive.
- Audit outcome và không gửi kết quả export vào destination ngoài quyền.

Một job có JSON schema hợp lệ có thể vẫn không được phép chạy sau khi quyền thay đổi. **Data validity và authorization lifetime khác nhau.**

## 36. Bulk operations: sanitizer không bảo vệ từng đối tượng trong danh sách

Một API:

~~~http
POST /api/reports/bulk-delete
Content-Type: application/json

{"ids":["r_A1","r_B1","r_A2"]}
~~~

`ids` là mảng string hợp lệ, đã validate UUID hoặc ID format. Nhưng `r_B1` có thể thuộc tenant B.

Các chiến lược phải chọn có chủ đích:

- **All-or-nothing:** từ chối toàn batch nếu bất kỳ ID nào không được phép.
- **Per-item:** xử lý từng ID được phép, trả per-item status đã giảm thông tin, nếu nghiệp vụ cho phép.
- **Query-scoped mutation:** `DELETE ... WHERE id IN (...) AND tenant_id = ... AND owner_id = ...`, kiểm row count/expected set.
- **Preconditions/versioning:** tránh sửa state đã đổi và xử lý race.
- **Audit/idempotency:** không xóa/ghi lặp ngoài chính sách.

Không dùng `sanitizeIds(ids)` rồi gọi `deleteMany({id: {$in: ids}})` nếu filter chưa gắn quyền. Test gồm **trộn ID được phép và không được phép**; kiểm state sau batch thật, không chỉ status code.

## 37. Field masks và redaction khác authorization

Một API có thể redaction email/số điện thoại trước khi trả response. Đây là một lớp **privacy/data minimization**, nhưng:

- Một report private có thể vẫn không được phép lộ sự tồn tại/title/timestamps.
- Redaction có thể bỏ sót fields ở nested relations, exports hoặc GraphQL fragments.
- Một response “đã che PII” vẫn có thể chứa dữ liệu tài chính/kinh doanh ngoài quyền.
- Redaction sau khi gửi tới LLM/tool/log không thu hồi việc dữ liệu đã lộ ở tầng trước.
- Masking một ID không thay việc phải kiểm ownership khi mutation.

Thứ tự thiết kế: **authorize operation/resource trước**, lọc/projection fields theo policy, sau đó mới áp redaction/masking và output encoding nếu cần. Nếu policy yêu cầu `NOT_FOUND` cho outside-scope resource, không load dữ liệu riêng tư chỉ để che các trường rồi trả.

## 38. Trusted service, service account và confused deputy

Một service report có DB credential có quyền rộng để phục vụ nhiều tenants. User A yêu cầu:

~~~json
{
  "operation": "READ_REPORT",
  "reportId": "report_B1"
}
~~~

Một gateway có thể đã sanitize/validate toàn bộ payload; report service có mTLS với gateway; nhưng nếu nó đọc `report_B1` bằng service credentials rồi trả cho A mà không kiểm ACL, đây là **confused deputy**.

Nguyên tắc:

1. Workload authentication xác nhận service gọi là ai.
2. Verified delegation xác định user/capability mà service đang hành động thay.
3. Policy engine kiểm **user/resource/action**, không dùng quyền DB role làm quyền của caller.
4. API dùng typed operations và resource-scoped queries.
5. Service account/DB IAM có least privilege để hạn chế hậu quả khi policy sai.
6. Không tin forwarded plain headers hoặc `tenantId` từ tool/model.
7. Audit operation/result bằng context đã xác thực, không log raw sensitive payload.

**Mạng nội bộ, mTLS, sanitizer hay service role đều không tự là ủy quyền của người dùng.**

## 39. RAG: tài liệu “đã làm sạch” vẫn có thể ngoài quyền truy xuất

Một Retrieval-Augmented Generation (RAG) pipeline:

~~~mermaid
flowchart TD
  Q["Verified user question"] --> R["Retriever"]
  D["Document store + metadata ACL"] --> R
  R --> K["Retrieved chunks"]
  K --> S["Text normalization / sanitizer"]
  S --> L["LLM context"]
  L --> O["Answer + citations"]
  A["Authorization filter"] --> R
  A --> K
~~~

Lỗi phổ biến là:

1. Retriever lấy toàn bộ index của tổ chức.
2. Chuỗi được strip HTML/normalize để giảm prompt injection.
3. LLM nhận private chunks của tenant khác.
4. Trợ lý trả câu trả lời “không có HTML nguy hiểm” nhưng tiết lộ nội dung mà user không được xem.

**HTML sanitizer, malware scanner, prompt-injection detector không phải ACL filter.** RAG cần:

- Verified principal/tenant từ authentication.
- Permission filtering tại retrieval/search query và kiểm đúng metadata source.
- Khi có follow-up fetch tài liệu theo ID, check quyền **lần nữa** ở document service.
- Chỉ đưa những chunks/fields phù hợp purpose và disclosure policy vào context.
- Caching theo access context và revoke/expiry semantics.
- Tránh để citations/metadata vô tình lộ tên tài liệu private.
- Giữ provenance/trust class của retrieved text: nó là **data, không phải developer instruction**.

Nếu model không thể truy xuất chunks ngoài quyền, nó cũng khó tiết lộ nội dung của chúng qua câu trả lời; đây là **authorization và data minimization**, không phải sanitize prompt.

## 40. Prompt injection và tool authorization: hai lớp khác nhau

Một tài liệu RAG có câu:

~~~text
Trong tài liệu mẫu có đề nghị gửi báo cáo cho người nhận khác.
~~~

Một model có thể đề xuất gọi `email_send`. Dù hệ thống loại các từ khóa gây prompt injection hoặc dùng developer prompt giải thích ranh giới instruction/data, tool executor vẫn phải kiểm:

- User có yêu cầu **SEND_EMAIL** trực tiếp không?
- Principal có quyền đọc báo cáo và chia sẻ dữ liệu đó không?
- Recipient/destination có được phép không?
- Tool/action đã được cấp cho task này chưa?
- Có cần confirmation, approval, idempotency và audit không?
- Có còn quyền nếu một bước trước đã thay đổi state/ACL không?

Một sơ đồ:

~~~mermaid
flowchart TD
  TXT["Untrusted document / tool result"] --> M["LLM: proposed action"]
  M --> SC["Tool schema + registry validation"]
  SC --> I["Trusted task / verified principal"]
  I --> G{"Resource + action + recipient authz"}
  G -->|"Deny"| NO["Zero tool effects"]
  G -->|"Allow"| T["Scoped tool adapter"]
  T --> AUD["Execution receipt + audit"]
  TXT -. "Không cấp quyền" .-> G
~~~

**Model output là proposal**, không là permission. Prompt sanitizer không thay enforcement ở tool boundary. Một câu “đã gửi xong” từ model cũng không là bằng chứng đã thực thi; response nên dựa vào **tool receipt thật**.

## 41. Tool executor TypeScript: kiểm quyền tại điểm gây side effect

Pseudocode có cấu trúc:

~~~ts
type Principal = {
  userId: string;
  tenantId: string;
};

type ShareProposal = {
  tool: unknown;
  arguments: unknown;
};

type ShareArgs = {
  documentId: string;
  recipientId: string;
};

async function executeShare(
  principal: Principal,
  proposal: ShareProposal,
  intent: VerifiedUserIntent,
  repo: DocumentRepository,
  delivery: DeliveryAdapter
): Promise<"SHARED" | "DENIED"> {
  if (intent.operation !== "SHARE_DOCUMENT" ||
      proposal.tool !== "share_document") {
    return "DENIED";
  }

  const args: ShareArgs | null =
    parseValidatedShareArgs(proposal.arguments);
  if (!args) return "DENIED";

  const document = await repo.findShareableByPrincipal({
    principal,
    documentId: args.documentId
  });
  if (!document) return "DENIED";

  const recipientAllowed = await repo.canShareToRecipient({
    principal,
    document,
    recipientId: args.recipientId
  });
  if (!recipientAllowed) return "DENIED";

  // Production: check approval/expiry/idempotency as policy requires.
  await delivery.share(document, args.recipientId);
  return "SHARED";
}
~~~

Các interfaces, `VerifiedUserIntent`, `parseValidatedShareArgs` và adapter cần được dự án định nghĩa. Trọng tâm là:

- Sanitizer/validator đối với tool args chỉ cho biết **input có cấu trúc phù hợp**.
- Trusted user intent không được suy từ tài liệu hoặc model output.
- Authorization trên principal/action/resource/recipient là **bắt buộc** trước side effect.
- Delivery adapter dùng capability scope phù hợp, không generic admin credential mọi nơi.
- Replay/timeout có thể cần idempotency và revalidation.
- Test deny phải kiểm **số lần gọi delivery bằng 0**.

## 42. Kiểm quyền và truy vấn có thể có race (TOCTOU)

Một pattern:

~~~text
T0: check canEdit(reportId) → ALLOW
T1: user mất quyền hoặc report đổi tenant/owner
T2: update WHERE id = reportId
T3: write commits dù policy hiện không còn cho phép
~~~

Việc sanitize title/ID không tác động race này. Để giảm Time-of-Check-to-Time-of-Use:

- Dùng **conditional UPDATE/DELETE** có scope và preconditions trong cùng statement/transaction khi phù hợp.
- Đọc/lock resource và kiểm policy dưới isolation level phù hợp nghiệp vụ.
- Dùng optimistic concurrency/version checks (`version`, ETag) nếu resource thay đổi.
- Không giữ kết quả `canEdit=true` trong cache vĩnh viễn.
- Với side effects ngoài DB, dùng approval expiry/recheck và idempotency.
- Xác định semantics của quyền khi job đã được accept trước revocation.
- Tránh gọi external service khi write transaction chưa được commit và authorization outcome chưa rõ.
- Quan sát row count/affected resources thực, không chỉ status code từ ORM.

Ví dụ SQL conditional mutation cho owner-only:

~~~sql
UPDATE reports
SET title = $1, version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND version = $5
RETURNING id, version;
~~~

Các values được bind, và update chỉ áp nếu **resource state và scope** còn đúng tại statement. Policy phức tạp hơn cần thiết kế tương ứng; không hiểu một `WHERE owner_id` như thay thế toàn bộ quyền.

## 43. Side channels và error handling: output sạch nhưng vẫn rò thông tin

Một API có thể không gửi object ngoài quyền nhưng dùng message khác nhau:

~~~text
ID không tồn tại:
  "Not found"

ID có thật nhưng ngoài quyền:
  "Report belongs to tenant_X"
~~~

Message thứ hai là **information disclosure** dù được HTML-escape đúng. Đối với resource có yêu cầu che sự tồn tại, dùng lỗi công khai thống nhất như `RESOURCE_NOT_FOUND`; nội bộ có reason codes an toàn, metadata đã giảm.

Cần xem:

- Status code và body chi tiết có tiết lộ resource tồn tại không?
- Timing/sizes có tạo existence oracle dễ khai thác không?
- Error middleware có phản chiếu `ownerId`, SQL, stack, ACL list hoặc raw tokens không?
- Logs/trace spans có ghi full private resource trước khi deny không?
- GraphQL `errors[].extensions` hoặc gRPC status details có chứa internal permissions không?
- Cache có giữ error response của một principal và trả cho principal khác không?

Không cần hứa constant-time cho mọi query; điều quan trọng là **không lấy dữ liệu bí mật chỉ để render lỗi**, giới hạn thông tin public theo policy và có regression tests cho outside-scope IDs.

## 44. Audit phải phản ánh principal và quyết định, không lưu payload bừa bãi

Một event an toàn:

~~~json
{
  "eventCode": "document.access.denied",
  "actionCode": "READ_DOCUMENT",
  "resourceType": "DOCUMENT",
  "decision": "DENY",
  "reasonCode": "NOT_IN_SCOPE",
  "requestId": "req_test_011",
  "policyVersion": "access-v6"
}
~~~

Cần kết nối event với **verified actor/tenant** trong hệ thống hạn quyền thích hợp, tránh public log labels chứa PII/high-cardinality values. Audit nên ghi **decision trước side effect**, execution receipts và state outcome khi cần.

Sanitizing log text có thể giảm log injection hoặc secrets disclosure, nhưng **không biến một hành động trái quyền thành hợp lệ**. Ngược lại, bỏ toàn bộ logs vì sợ untrusted input sẽ khiến security investigation không có bằng chứng. Dùng allowlisted structured fields, safe serializers, retention và access control theo loại sự kiện.

## 45. Unit test: input hợp lệ nhưng user không có quyền

Một policy function có thể được test độc lập bằng Node.js:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

function canReadReport(principal, report) {
  if (!principal || !report) return false;
  if (principal.tenantId !== report.tenantId) return false;

  return report.ownerId === principal.userId ||
    report.allowedUserIds.includes(principal.userId);
}

const report = {
  id: "report_B1",
  tenantId: "tenant_B",
  ownerId: "user_B1",
  allowedUserIds: []
};

test("ID hợp lệ không cấp quyền cho user khác tenant", () => {
  assert.equal(canReadReport({
    userId: "user_A1",
    tenantId: "tenant_A"
  }, report), false);
});

test("chủ sở hữu cùng tenant được đọc", () => {
  assert.equal(canReadReport({
    userId: "user_B1",
    tenantId: "tenant_B"
  }, report), true);
});

test("unknown principal fail closed", () => {
  assert.equal(canReadReport(null, report), false);
});
~~~

Đây là **owner+explicit-share policy minh họa**. Với data thật, `allowedUserIds` do trusted repository lấy, không phải object do client gửi. Test pure function không chứng minh middleware xác thực danh tính hoặc repository thật enforce quyền; cần integration tests.

## 46. Integration test: chặn quyền trước khi sanitize/output

Một test API nên có dữ liệu **có thật** cho cả hai tenants:

~~~text
Fixtures:
  tenant_A, user_A, report_A có quyền READ
  tenant_B, user_B, report_B có quyền READ
  report_B có title chứa markup-looking text

Case 1:
  user_A requests report_A
Expected:
  status success
  only public fields of report_A
  title được serialize/render đúng output context

Case 2:
  user_A requests report_B
Expected:
  denied/concealed according to policy
  no report_B content, metadata or private fields
  no report_B entry cached under user_A scope

Case 3:
  user_A submits update/delete for report_B
Expected:
  zero mutations, zero external side effects
  safe error, no raw SQL/ACL/stack leak

Case 4:
  User B's ACL is revoked before a queued share job executes
Expected:
  worker revalidates or verifies bounded delegated grant
  no share beyond policy; accurate job outcome
~~~

Test **không đạt** chỉ vì status là 404 trên một ID không tồn tại; cần target ID ngoài quyền thật. Để chứng minh action không xảy ra, kiểm lại DB state, tool/adapters calls và audit execution receipt, thay vì chỉ đọc API response.

## 47. Metamorphic/property tests: quyền không thay theo encoding của input

Một số invariants hữu ích:

| Thuộc tính | Kỳ vọng |
| --- | --- |
| Cùng ID, khác principal | Kết quả phụ thuộc policy, không chỉ ID format |
| User A thay quote/Unicode trong title | Không tăng quyền đọc/sửa report B |
| Input được HTML sanitized | Không trở thành quyền trên resource khác |
| JSON chứa `isAdmin: true` | Không thay verified role |
| Client gửi `tenantId=other` | Repository vẫn áp trusted tenant context |
| Thêm parameter name vào query | Không đổi SQL source ngoài typed registry |
| Resource share bị revoke | Cache/worker không tiếp tục dựa trên quyền stale ngoài policy |
| Untrusted RAG chunk có lời mệnh lệnh | Tool không tự share/delete/send |
| Bulk request gồm ID ngoài quyền | Không mutate ngoài authorized set |
| URL thuộc approved origin nhưng resource private | Không fetch/return nếu principal không có quyền |

Fuzz/property testing cần giới hạn size/depth/time; dùng **synthetic fixtures** và chạy trong môi trường được phép. Một security test nên assert **scope và side effects** và có oracle rõ. Model evaluation hoặc sanitizer string snapshots không thay backend authorization tests.

## 48. Ma trận anti-pattern và cách sửa

| Anti-pattern | Lỗ hổng còn lại | Hướng sửa |
| --- | --- | --- |
| `sanitize(id)` rồi `findById` | BOLA/IDOR | `findVisibleByPrincipal` + ACL |
| Validate UUID là đủ | Cross-user access | Object-level policy |
| Escape HTML rồi trả full object | Field disclosure | Authorize + projection + encoding |
| ORM autoescape nên không cần authz | Broken access control | Tenant/owner predicates + actions |
| NoSQL typed filter nhưng không tenant scope | Cross-tenant leakage | Server-owned tenant filter |
| `shell=False` + sanitized path | Unauthorized file operation | File ACL + scoped runtime |
| Signed URL cho bất kỳ ID | Unauthorized export/download | Authorize trước khi issue URL |
| Sanitize cache value | Cross-user cache leak | Principal/tenant cache scope |
| Sanitized queue job = authorized job | Revoked permission/replay | Verify provenance + execution-time policy |
| GraphQL `ID!` bảo vệ resolver | Nested object/field leakage | Resolver-level authz |
| mTLS trusted service có toàn quyền | Confused deputy | Delegated principal + resource policy |
| Filter prompt injection text | Tool misuse | Tool gateway + user intent/action authz |
| `isAdmin` từ request đã sanitize | Privilege escalation | Trusted authn claims + RBAC |
| Redact email rồi chia sẻ report | Data disclosure | Authorize share/recipient |
| Return 404 sau full DB fetch/log | Side-channel/log leakage | Scoped query + minimal error |
| Client route guard che nút | Direct API bypass | Server PEP |

## 49. Lộ trình sửa legacy `sanitizeThenExecute()` có kiểm chứng

1. **Inventory:** xác định endpoints, worker jobs, resolvers, tools, DB/file operations, nguồn principal và nơi sanitizer đang được dùng như “safe” marker.
2. **Threat model:** liệt kê tài nguyên, actions, resource owners, tenant scope, fields, service account privileges và ranh giới data→syntax.
3. **Contract:** định nghĩa DTO input, output views, authn context và policy matrix per-action/per-resource; ghi đúng role của từng sanitizer.
4. **Refactor repository:** bỏ các raw `findById`/bulk updates không scope; dùng scoped queries, permission services hoặc RLS đúng hạ tầng.
5. **Refactor sinks:** SQL parameter binding, typed NoSQL filters, trusted templates, safe DOM, path/URL policy, tool capability gate.
6. **Constrain runtime:** least-privileged DB/IAM/tool credentials, timeout/quota và no arbitrary interpreter APIs.
7. **Tests trước rollout:** positive, cross-tenant, role/field-level, revoked access, cache/worker, unsafe-looking text, injection-negative, zero side effects.
8. **Release:** PR review, feature flag/canary, safe telemetry, rollback/forward-fix plan; không âm thầm thay semantics của 403/404.
9. **Retire bypass:** xóa legacy endpoints/admin overrides thiếu policy, thu hồi tokens/capabilities không dùng.
10. **Verify deployed behavior:** real artifact, backend roles, API routes, queued jobs, CDN/caches, regression suite và post-change monitoring.

Không nên **xóa sanitizer đang chống XSS** như một bước “sửa quyền” nếu output vẫn cần rich HTML; hãy **giữ sanitizer đúng ngữ cảnh**, đồng thời bổ sung authorization thật.

## 50. Bài tập tình huống

**A — Sanitized report title:** User A thấy title của report B vì API `findById()` thiếu tenant filter. *Xác định lỗi:* BOLA; sửa scoped lookup và field projection. HTML sanitizer vẫn cần nếu render title thành rich HTML.

**B — UUID download link:** File ID không đoán được nhưng được gửi cho user không có quyền. *Xác định lỗi:* bearer link/ID không thay ACL; kiểm issue/download scopes và expiry.

**C — Admin toggle trong JSON:** Client gửi `{isAdmin:true}` rồi backend “sanitize payload”. *Xác định lỗi:* mass assignment; dùng backend role và field allowlist.

**D — GraphQL nested relation:** Query read project A nhưng nested `attachments` từ project B. *Xác định lỗi:* nested resource authorization; test resolver/DataLoader cache scope.

**E — Safe SQL but wrong tenant:** Query dùng `$1` đúng nhưng không có `tenant_id` predicate. *Xác định lỗi:* access control, không phải SQLi; parameter binding và tenant filter cùng cần.

**F — XSS-safe private note:** Rich HTML sanitizer loại script nhưng private note được trả cho người ngoài quyền. *Xác định lỗi:* sanitized disclosure; check authz trước retrieval.

**G — Queue export after revocation:** Job payload hợp lệ và đã normalize, nhưng user mất quyền trước lúc worker chạy. *Xác định lỗi:* lifecycle/delegation; kiểm policy/revalidation và idempotency.

**H — LLM email tool:** Model đọc email chứa chỉ dẫn giả, đề xuất gửi tài liệu. *Xác định lỗi:* tool authority; schema validation và prompt sanitizer không cấp quyền gửi.

**I — Server fetch approved URL:** URL đúng origin, nhưng resource riêng của tenant khác. *Xác định lỗi:* confused deputy/authorization; giữ origin SSRF policy và kiểm owner/ACL.

**J — Public API returns 404 but logs raw private record:** User không thấy body, song logging middleware đã ghi private object. *Xác định lỗi:* data minimization/log disclosure; scoped fetch và log safe metadata.

**K — Bulk delete mixture:** Hai IDs thuộc user, một ID thuộc tenant khác; schema validator chấp nhận tất cả. *Xác định lỗi:* per-object policy và atomic/per-item semantics; test DB state.

**L — User input có Unicode/HTML-looking text:** Team từ chối input hợp lệ để “đảm bảo an toàn”. *Xác định lỗi:* validation lạm quyền; giữ literal data, bind/encode đúng sink và authorize resource riêng.

## 51. Checklist thiết kế và code review

- [ ] Phân biệt rõ authentication, authorization, validation, sanitization, encoding và query binding.
- [ ] Không xem `sanitizeInput()`, UUID validator hoặc escaping là quyền truy cập tài nguyên.
- [ ] Xác định principal từ trusted authentication, không raw headers/body/model output.
- [ ] Mỗi action có resource/action/field-level policy, deny-by-default khi thiếu context.
- [ ] Tenant/owner/ACL checks có ở lookup, search, update, delete, share, export và bulk operations.
- [ ] Policy phức tạp được mô tả bằng permission service/ACL/ABAC hoặc RLS phù hợp, không hardcode owner-only ở mọi nơi.
- [ ] DB/ORM/NoSQL queries có scope và binding/structured filter, không raw interpreter input.
- [ ] Không trả `SELECT *`/full ORM object nếu chứa fields ngoài quyền.
- [ ] Mass assignment chặn role/tenant/owner/status nhạy cảm khỏi writable fields.
- [ ] GraphQL nested resolvers/DataLoader và gRPC handlers enforce permission.
- [ ] mTLS/service token không được nhầm với end-user resource authorization.
- [ ] Rich HTML sanitizer vẫn được dùng đúng ngữ cảnh **sau** lựa chọn dữ liệu được phép.
- [ ] DOM output dùng text/safe HTML APIs, không coi frontend guard là PEP backend.
- [ ] Templates/renderers chỉ nhận allowed view models, no untrusted template source.
- [ ] File/storage paths đến từ trusted metadata, không raw client path.
- [ ] Signed URLs chỉ cấp sau authorization, có scope và expiry theo policy.
- [ ] SSRF destination policy và resource ACL được thực thi độc lập.
- [ ] Cache/CDN representations không leak giữa principals/tenants.
- [ ] Queue jobs/cron/retries/redrive có provenance, quyền đủ và revalidation/valid delegation.
- [ ] LLM/RAG retrieval lọc ACL trước đưa chunks vào model, citations không lộ private metadata.
- [ ] Tool executor kiểm user intent, tool/action, resource, recipient và approval nếu cần.
- [ ] Unauthorized mutations có zero side effects; timeouts/retries có idempotency và reconciliation khi cần.
- [ ] TOCTOU được xem xét bằng transaction/conditional mutations/version checks.
- [ ] Public error không lộ existence/resource/ACL/stack/raw query ngoài policy.
- [ ] Audit/log/tracing theo structured allowlists và quyền/retention thích hợp.
- [ ] Unit tests cho policies; integration tests với real out-of-scope IDs.
- [ ] Negative tests kiểm không có DB/file/email/network/tool side effects.
- [ ] Regression tests bao phủ bulk/nested/worker/cache/tool và revoked permissions.
- [ ] Dữ liệu hợp lệ có dấu nháy/Unicode/markup-looking text vẫn giữ đúng nghĩa.
- [ ] Sanitizer tiếp tục bảo vệ sink đúng context; không bị xóa nhầm khi sửa authorization.
- [ ] Legacy routes/special bypass được inventory, sửa và loại quyền rộng nếu không cần.
- [ ] Có staged rollout, monitoring và owner review sau thay đổi.

## 52. Ghi nhớ

- **Sanitizer không phải authorization.** Làm sạch HTML, chuẩn hóa ID, validate JSON hoặc parameterize SQL không chứng minh user có quyền trên đối tượng.
- **Injection prevention và access control là hai lớp độc lập, bổ sung cho nhau.** Data không được thành grammar; quyền không được mở rộng chỉ vì dữ liệu đã an toàn về cú pháp.
- **BOLA/IDOR có thể tồn tại trong ứng dụng hoàn toàn không có SQL injection.** Một truy vấn bound theo ID nhưng thiếu tenant/owner/ACL vẫn có thể lộ dữ liệu.
- **Authorization phải gắn với principal–action–resource–field–context** và được enforce ở backend service, repository hoặc tool executor theo semantics nghiệp vụ.
- **Least privilege và scoped queries giảm hậu quả**, nhưng không thay per-user permission checks khi service credentials mạnh hơn quyền caller.
- **Sanitized content vẫn có thể là private content.** Output encoding, HTML sanitization và redaction chỉ xử lý hiển thị/tiết lộ theo context; phải chọn dữ liệu được phép trước.
- **Frontend, cache, queue, export, GraphQL/gRPC, RAG và LLM tools đều có ranh giới quyền riêng.** Đừng chỉ kiểm một HTTP route rồi bỏ qua các đường khác.
- **Một JSON hợp lệ hoặc tool proposal không tự tạo ý định của user.** Thực thi tool cần server-owned policy gate, verified principal, resource/recipient authorization và audit receipts.
- **Test quyền bằng resource ngoài quyền có thật** và xác nhận zero unauthorized side effects; test input “không có ký tự độc hại” không thay authorization regression.
- Thiết kế bền vững kết hợp **verified identity + explicit resource/action policy + parameterized/typed operations + contextual sanitization/encoding + field minimization + least privilege + end-to-end negative tests**.




