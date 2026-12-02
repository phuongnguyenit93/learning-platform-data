# Encoding không thay authorization: giữ tách biệt dữ liệu, cú pháp và quyền truy cập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **encoding/escaping**, **serialization**, **parameterization**, **authentication**, **authorization** và vì sao chúng giải quyết những câu hỏi bảo mật khác nhau.
2. Chỉ ra một giá trị được encode đúng trong HTML, JavaScript, URL, JSON hoặc SQL vẫn có thể **lộ dữ liệu hoặc thực hiện hành động vượt quyền**.
3. Phân biệt **BOLA/IDOR**, **broken function-level authorization**, **broken object property-level authorization** và **mass assignment** với các dạng injection.
4. Thiết kế pipeline **nhận input → parse/validate → xác thực → phân quyền → gọi sink an toàn → encode output theo ngữ cảnh**.
5. Áp dụng **tenant/object/field/action authorization** trước khi đọc, sửa, export hoặc hiển thị dữ liệu; không coi ID hợp lệ, escaped hoặc signed là quyền truy cập.
6. Kết hợp **SQL parameter binding** với điều kiện truy vấn theo tenant/người sở hữu và database privileges/RLS khi phù hợp.
7. Nhận diện sai lầm khi dùng JSON encoder, HTML escaping, URL encoding, Base64, chữ ký, CSP hoặc sanitizer như một cơ chế cấp quyền.
8. Bảo vệ các đường đi ít hiển nhiên như GraphQL nested fields, cache, background job, CSV export, object storage, WebSocket, template render và second-order processing.
9. Xây dựng bài kiểm thử **cả tính đúng đắn của encoding lẫn quyết định authorization**, có negative cases giữa tenant A và tenant B.
10. Review thiết kế hệ thống theo hai ranh giới độc lập: **data-versus-syntax** và **principal-versus-resource/action**.

## 1. Thông điệp trung tâm: hai câu hỏi, hai loại kiểm soát

**Output encoding** làm cho một giá trị được biểu diễn như **dữ liệu trong ngữ cảnh đích**, chẳng hạn HTML text, HTML attribute, JavaScript literal, URL component hoặc CSS value.

**Authorization** xác định **một principal** (user, service hoặc workload) **có được phép thực hiện hành động nào trên tài nguyên nào, ở phạm vi nào**.

Hai câu hỏi này không thay thế nhau:

- Encoding hỏi: *Giá trị này có bị trình phân tích cú pháp đích hiểu thành lệnh, markup hay biểu thức không?*
- Authorization hỏi: *Người gọi có quyền nhìn thấy, sửa đổi, gửi đi hoặc thực thi hành động liên quan đến giá trị/tài nguyên này không?*

Ví dụ, đoạn HTML đã escape hoàn hảo vẫn có thể chứa **số dư tài khoản của người khác**. Một SQL query có placeholders và hoàn toàn không có SQL injection vẫn có thể đọc **mọi đơn hàng của mọi tenant** nếu thiếu điều kiện phân quyền.

Ngược lại, một principal **được cấp quyền** xem bình luận vẫn có thể gặp **XSS** nếu nội dung bình luận được đưa vào `innerHTML` mà không xử lý đúng HTML context.

> Nguyên tắc xuyên suốt: **Được phép truy cập không đồng nghĩa được phép diễn giải dữ liệu thành cú pháp; dữ liệu đã được encode an toàn không đồng nghĩa được phép truy cập.**

## 2. Input/output relationship: nhìn vào toàn bộ đường dữ liệu

```mermaid
flowchart TD
    A["Client/API/queue/file"] --> B["Parse, type & size validation"]
    B --> C["Authenticated principal"]
    C --> D{"Authorize action + tenant + object + field"}
    D -- "Deny" --> X["Không đọc/không sửa/không trả dữ liệu"]
    D -- "Allow" --> E["Data access với scope đã xác minh"]
    E --> F["Bounded domain result / DTO"]
    F --> G{"Output sink"}
    G --> H["HTML text → encode hoặc textContent"]
    G --> I["JSON → serializer và content-type"]
    G --> J["URL → URL policy + component encoding"]
    G --> K["SQL → parameter binding"]
    G --> L["CSV/log/queue → sink-specific protections"]
```

Trong một hệ thống, quyền có thể phải được kiểm tra **trước hoặc tại từng data access/side effect**. Một số quyết định field-level chỉ thực hiện được sau khi biết object cụ thể, nhưng phải tránh đưa field nhạy cảm ra response/log/cache khi chưa có quyền.

Pipeline trên không có nghĩa “authorization một lần là xong”. Khi dữ liệu hoặc action thay đổi, có thể cần **re-authorize** ở domain method, repository, nested resolver hoặc worker tiêu thụ job.

**Encoding càng ở gần sink càng tốt**, vì chỉ lúc đó ta biết chính xác grammar nào sẽ diễn giải giá trị. **Authorization càng gắn với resource/action càng tốt**, vì chỉ lúc đó có đủ identity, ownership và scope để quyết định quyền.

## 3. Authentication, authorization, validation, encoding: bảng phân biệt

| Kiểm soát | Câu hỏi chính | Ví dụ | Nó không chứng minh điều gì? |
| --- | --- | --- | --- |
| **Authentication** | Người gọi là ai? | Session/JWT được xác minh | Có quyền đọc order khác |
| **Authorization** | Được làm gì với resource nào? | `orders.read` trên order thuộc tenant A | Output không gây XSS |
| **Input validation** | Dữ liệu có đúng schema/type/range? | ID có cấu trúc `ord_*`, limit 1–100 | ID thuộc sở hữu người gọi |
| **Canonicalization** | Hai biểu diễn có cùng ý nghĩa? | Normalize URL/path/Unicode theo contract | Resource được phép truy cập |
| **Encoding/escaping** | Dữ liệu có giữ nguyên vai trò là data ở sink? | HTML text encoding, JS-safe JSON | Data không nhạy cảm hoặc được quyền xem |
| **Parameterization** | Values có tách khỏi query syntax? | SQL `WHERE id = $1` | Query có tenant filter |
| **Sanitization** | Subset rich content nào được phép? | HTML sanitizer theo policy | Người xem được phép xem content |
| **Integrity/signature** | Bytes/claims có bị sửa, do issuer nào? | HMAC/JWS | Quyền còn hiệu lực ở resource/action hiện tại |
| **CSP/Trusted Types** | Giới hạn script/DOM sinks ở browser | CSP script policy | Server không trả PII chéo tenant |
| **Least privilege** | Process/role có quyền tối thiểu? | DB role chỉ đọc những views được duyệt | Mọi request của role đều có quyền trên mọi record |

**Tên gọi tương tự không đồng nghĩa tác dụng tương tự.** “Escape chuỗi”, “sanitize”, “validate” và “authenticate” không nên được dùng thay nhau trong code review hoặc tài liệu kiến trúc.

## 4. Hai trust boundaries cần bảo vệ độc lập

Có thể mô hình hóa hai trục:

```text
Trục A — Ngôn ngữ/cú pháp:
  Untrusted value
     → parser / serializer / encoder đúng ngữ cảnh
     → data, không trở thành HTML/JS/SQL/OS command syntax

Trục B — Quyền truy cập:
  Authenticated principal
     → action + resource + tenant + field policy
     → cho phép / từ chối data access hoặc side effect
```

Khi chỉ bảo vệ một trục:

| | Encoding đúng | Encoding sai |
| --- | --- | --- |
| **Authorization đúng** | Kết quả mong muốn khi còn các lớp bảo vệ cần thiết | Có thể XSS/SQLi/command injection dù người dùng có quyền xem data |
| **Authorization sai** | Có thể lộ/sửa data ngoài quyền dù payload không thể thành lệnh | Có thể đồng thời injection và broken access control |

Đối với một số sinks, authorization còn cần **kiểm soát capability**. Ví dụ, chỉ vì người dùng được phép cấu hình URL webhook không có nghĩa backend được phép gửi HTTP tới mọi host; đó là bài toán authorization/policy cho **network destination**, không chỉ là percent-encoding.

## 5. Ví dụ 1: SQL query đã parameterize nhưng vẫn IDOR/BOLA

Một service nhận ID đơn hàng:

```http
GET /api/orders/ord_501
Authorization: Bearer [token]
```

Mã truy vấn:

```javascript
// KHÔNG ĐỦ: SQL injection đã được ngăn nhưng object authorization chưa có.
async function getOrder(db, orderId) {
  const result = await db.query(
    "SELECT id, tenant_id, total_cents FROM sales.orders WHERE id = $1",
    [orderId]
  );
  return result.rows[0] ?? null;
}
```

`$1` ngăn `orderId` thay đổi SQL grammar. **Tuy nhiên**, nếu tenant A biết được `ord_501` của tenant B, query vẫn trả về record vì chỉ kiểm tra ID.

Đây là ví dụ **BOLA (Broken Object Level Authorization)**; trên các API truyền object ID, nó thường xuất hiện dưới tên **IDOR (Insecure Direct Object Reference)**.

### Sửa bằng tenant scope và quyền trên object

```javascript
async function getAuthorizedOrder(db, principal, orderId) {
  if (!principal?.tenantId ||
      !principal.permissions?.includes("orders.read")) {
    throw new Error("Forbidden");
  }

  const result = await db.query(
    `SELECT id, tenant_id, total_cents, status
      FROM sales.orders
      WHERE id = $1 AND tenant_id = $2`,
    [orderId, principal.tenantId]
  );

  return result.rows[0] ?? null;
}
```

Đây là mẫu **tenant-scoped query** nhưng chưa phải toàn bộ policy trong mọi domain. Nếu cùng tenant có nhiều dự án/đơn hàng với owners khác nhau, vẫn cần kiểm tra **đúng object/action** theo ownership, team hoặc ACL.

**Lưu ý:**

- `principal.tenantId` phải đến từ identity/context đã được xác thực và authorize, **không phải `req.query.tenantId`**.
- `orders.read` chỉ là role/scope ví dụ; service phải phân giải scope theo resource/context thực tế.
- Trả về `null` cho đối tượng không được thấy có thể hạn chế enumeration theo thiết kế, nhưng response semantics phải nhất quán và không rò qua timings/error details.
- Database role/RLS là defense-in-depth; không thay business policy.

## 6. Vì sao `encodeURIComponent(orderId)` không cấp quyền?

Một frontend có thể dựng URL an toàn về cú pháp:

```javascript
const encodedId = encodeURIComponent(orderId);
const response = await fetch("/api/orders/" + encodedId);
```

`encodeURIComponent` giúp biểu diễn ID trong **một URL component** mà không vô tình tạo dấu phân cách path/query. Nó không xác minh:

- ID có tồn tại hay không.
- ID thuộc tenant/người dùng nào.
- Người gọi được phép thực hiện `GET` hay `PATCH` trên ID đó không.
- Endpoint có trả trường nhạy cảm quá mức không.
- Backend có scope query trên record không.

Ngay cả một ID là UUID random không đoán được hoặc được Base64-encode cũng **không là thay thế tổng quát cho object-level authorization**. Khó đoán có thể giảm khả năng dò đoán, nhưng IDs vẫn có thể lộ qua logs, URLs, referrers, emails hoặc shared links.

### Chỗ đặt kiểm soát

```text
Client:
  encodeURIComponent(orderId) để tạo URL hợp lệ

Server:
  parse/validate route parameter
  authenticate principal
  authorize read/update/delete trên orderId
  query theo scope quyền
  encode output theo HTML/JSON/CSV sink
```

Bảo vệ **cú pháp URL** ở client không làm một **resource** trở nên thuộc quyền của client.

## 7. Ví dụ 2: HTML escaping đúng nhưng dữ liệu nhạy cảm vẫn bị lộ

Giả sử backend tạo bảng thông tin khách hàng:

```html
<div class="customer">
  <span id="customer-email">ESCAPED_EMAIL</span>
</div>
```

Ngay cả nếu `ESCAPED_EMAIL` đã được HTML-text-encode đúng, browser vẫn hiển thị **địa chỉ email**. Nếu người xem không có quyền truy cập thông tin đó, đây là **data exposure/field-level authorization failure**, không phải XSS.

Mẫu server sai:

```javascript
// KHÔNG ĐỦ: formatter escape HTML an toàn nhưng field-level auth bỏ qua.
const dto = {
  displayName: customer.displayName,
  email: customer.privateEmail,
};
return renderEscapedHtml(dto);
```

Mẫu đúng về data access:

```javascript
const dto = {
  displayName: customer.displayName,
  ...(await authz.can(
    principal, "customer.email.read", customer.id
  ) ? { email: customer.privateEmail } : {}),
};

return renderHtmlWithContextualEscaping(dto);
```

`authz.can` và `renderHtmlWithContextualEscaping` là các interfaces minh họa, không phải built-in APIs. Đối với nhiều trường nhạy cảm, tốt hơn **không tải field** ngay từ repository nếu người gọi không có quyền, thay vì load toàn bộ rồi xóa ở presentation layer.

**Hai điều đều cần đúng:**

1. Người xem có quyền thấy email.
2. Khi render, email là text/attribute đúng context, không phải HTML source.

Encoding chỉ giải quyết mục (2).

## 8. Authentication không suy ra authorization

Một API chỉ có middleware:

```javascript
app.get("/api/customers/:id", requireLogin, handler);
```

chỉ chứng minh request được gửi bởi **một principal đã xác thực**. Nó chưa chứng minh principal đó có quyền trên `:id` hoặc các field trả về.

Câu hỏi cần xác định:

- Principal thuộc tenant nào?
- Với resource cụ thể, principal là owner, member, admin hay khách ngoài?
- Action là read, update, delete, export, invite hay share?
- Scope theo project/organization/record/field có yêu cầu riêng không?
- Role hiện tại còn hiệu lực hay đã thu hồi?
- Service-to-service caller có quyền rộng hơn người dùng cuối không?

**Authorization = quyết định dựa trên principal + action + resource + context.** Một token ký đúng có thể được đưa vào requests với ID của người khác; token xác thực danh tính không tự cấp quyền trên mọi ID.

Có thể dùng mô hình RBAC, ABAC hoặc ReBAC tùy domain. Bản chất bảo vệ vẫn là **kiểm tra quyền trên đối tượng và hành động thực tế**, không dựa vào encoding của identifier.

## 9. Object-level, function-level và property-level authorization

Ba loại rủi ro cần review độc lập:

| Loại | Tình huống | Điểm kiểm tra |
| --- | --- | --- |
| **Object-level (BOLA/IDOR)** | User A đọc order của B qua `GET /orders/:id` | Repository/domain query có object/tenant scope |
| **Function-level (BFLA)** | User thường gọi endpoint quản trị `POST /accounts/:id/disable` | Service authorizes action `accounts.disable` |
| **Object property-level** | User xem profile được phép nhưng API trả `salary` hoặc `privateEmail` | Field/column visibility policy |
| **Mass assignment** | User gửi `isAdmin=true` rồi backend update toàn bộ model | Updateable-fields allowlist và action policy |

Ví dụ API có thể hoàn toàn chống SQL injection và XSS nhưng vẫn lỗi ở cả ba:

```text
GET /orders/other-tenant-id       -> object-level broken
POST /admin/export                -> function-level broken
GET /customers/own-id             -> privateEmail leaked
PATCH /profile                    -> isAdmin mass assignment
```

**Không chỉ kiểm tra “user đã đăng nhập?” một lần ở gateway**. Quyết định quyền trên từng record/field/action phải tiếp tục ở tầng có đủ dữ liệu domain.

## 10. Output encoding không phải data minimization

Một response JSON có thể là **well-formed JSON**, an toàn về cú pháp:

```json
{
  "id": "cust-101",
  "name": "Minh",
  "privateEmail": "private@example.test",
  "internalRiskScore": 87
}
```

Nhưng nếu client chỉ được xem `id`/`name`, việc serialize thêm `privateEmail` và `internalRiskScore` là lỗi **excessive data exposure**.

Các bước bảo vệ:

1. Chọn các trường được phép **ngay ở query/DTO mapper**.
2. Kiểm tra quyền với nested objects; không chỉ root object.
3. Không dùng `SELECT *` hoặc `serialize(entireEntity)` khi API chỉ cần vài fields.
4. Review introspection/debug APIs, export, logs và error objects.
5. Không để frontend “ẩn bằng CSS” field nhạy cảm đã được backend gửi.
6. Đặt cache keys và response headers đúng user/tenant scope.
7. Kiểm tra những field có thể suy ra qua count/aggregate/search filters.

**Một field được JSON-escape tốt vẫn là dữ liệu được gửi đến client.** Nếu quyền không cho phép, đừng gửi nó.

## 11. URL encoding, authorization và SSRF: ba lớp khác nhau

Một user được phép tạo webhook URL có thể gửi:

```json
{
  "callbackUrl": "https://partner.example.test/hook"
}
```

Ở đây cần ba quyết định:

- **Value/schema:** URL có đúng kiểu, độ dài, scheme và canonical form?
- **Authorization:** User có quyền quản lý webhook của project/tenant này không?
- **Destination policy/SSRF:** Backend có được phép gửi request tới host, IP, port, DNS endpoint và redirect đích này không?

Mã kiểu sau chưa đủ:

```javascript
// KHÔNG ĐỦ: encodeURIComponent không là SSRF hoặc authz policy.
const destination = encodeURIComponent(req.body.callbackUrl);
await sendWebhook(destination);
```

`encodeURIComponent` tạo **URL component representation**; đưa toàn bộ URL qua hàm có thể còn làm nó không dùng được như URL hoàn chỉnh. Với server-side HTTP request, phải dùng URL parser, scheme/origin/host/IP policy, DNS/redirect handling, egress restrictions và principal/project authorization phù hợp.

**Không nhầm authorization của tính năng (“được tạo webhook”) với authorization của capability mạng (“được gọi bất kỳ IP nội bộ”).** Cả hai phải được kiểm soát.

## 12. SQL prepared statement không có nghĩa SQL query đã đúng policy

Một prepared statement hoàn toàn có thể sai về phạm vi:

```sql
-- Đúng về cú pháp chống injection; sai nếu caller chỉ được xem một tenant.
SELECT id, tenant_id, total_cents
FROM sales.orders
WHERE status = $1;
```

Tham số `$1` được bind an toàn nhưng câu query không giới hạn `tenant_id`. Do đó **kết quả vẫn có thể gồm nhiều tenant**.

Cách cải thiện:

```sql
SELECT id, tenant_id, total_cents
FROM sales.orders
WHERE status = $1
  AND tenant_id = $2
ORDER BY id DESC
LIMIT $3;
```

`$2` là tenant đã được xác minh từ authenticated context; `$3` là page size đã qua server-enforced range. Đối với quyền chi tiết hơn tenant-level, bổ sung ownership/ACL predicates hoặc kiểm tra qua repository/domain access policy.

Trong môi trường có nhiều endpoints, PostgreSQL RLS hoặc database views/roles có thể là defense-in-depth, nhưng cần test semantics của **role, table owner, `BYPASSRLS`, view owner/invoker, pool session context** và SQL injection pathways.

**Parameterization kiểm soát ngữ pháp SQL; RLS/ACL kiểm soát tập dữ liệu; API authorization kiểm soát hành động nghiệp vụ.** Một hệ thống thường cần cả ba.

## 13. GraphQL: query hợp lệ và JSON response an toàn vẫn có thể lộ dữ liệu

GraphQL thường cho phép lấy nested relationships:

```graphql
query OrderDetails($id: ID!) {
  order(id: $id) {
    id
    status
    customer {
      displayName
      privateEmail
    }
  }
}
```

GraphQL parser có thể validate query theo schema. Resolvers có thể trả JSON đúng cú pháp và serializer escape ký tự hợp lệ. Nhưng những điều đó **không chứng minh** caller được xem:

- `order` thuộc tenant khác;
- `customer` liên quan tới order nhưng có privacy policy riêng;
- `privateEmail` là field nhạy cảm;
- dữ liệu của một nested entity mà DataLoader/cache đã trả về ngoài scope.

Hướng thiết kế:

```typescript
const resolvers = {
  Query: {
    order: async (_root, args, ctx) => {
      const principal = requirePrincipal(ctx);
      return ctx.repos.orders.findReadableById(
        principal, args.id
      );
    },
  },
  Customer: {
    privateEmail: async (customer, _args, ctx) => {
      if (!await ctx.authz.can(
        ctx.principal, "customers.email.read", customer.id
      )) {
        // Nullability/error semantics do GraphQL schema quyết định.
        return null;
      }
      return customer.privateEmail;
    },
  },
};
```

`findReadableById` và `ctx.authz.can` là APIs minh họa cần xây dựng. Một resolver con không nên giả định **root đã được authorize** là đủ cho mọi field.

**Query complexity guard** giải quyết resource exhaustion và nên được dùng khi schema cho phép nested lists/expensive fields; nó **không giải quyết BOLA hoặc field-level data leaks**.

## 14. Mass assignment: input đã encode vẫn có thể sửa nhầm thuộc tính

Một API nhận:

```json
{
  "displayName": "Minh",
  "isAdmin": true
}
```

Không có dấu quote breakout hoặc cú pháp SQL đặc biệt. `JSON.parse` có thể parse hoàn toàn hợp lệ. Nếu code làm:

```javascript
// KHÔNG AN TOÀN: raw body được gán lên domain model.
Object.assign(account, req.body);
await account.save();
```

thì `isAdmin` có thể bị cập nhật dù user chỉ được phép sửa tên.

Đây là **mass assignment/over-posting**, không phải lỗi được giải quyết bằng HTML, JavaScript hay JSON encoding.

Cách đúng:

```javascript
function parseProfilePatch(input) {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Body sai kiểu");
  }

  const keys = Object.keys(input);
  if (keys.some((key) => key !== "displayName") ||
      !Object.hasOwn(input, "displayName") ||
      typeof input.displayName !== "string" ||
      input.displayName.length > 80) {
    throw new TypeError("Field không được phép");
  }

  return { displayName: input.displayName };
}

async function updateOwnProfile(repo, principal, accountId, body) {
  const patch = parseProfilePatch(body);
  await repo.requirePermission(
    principal, "profile.update", accountId
  );
  return repo.updateAuthorizedFields(principal, accountId, patch);
}
```

Với ứng dụng thật cần thêm Unicode/length rules và xử lý empty/whitespace theo business contract. Điểm chính là **field allowlist + object/action authorization + scoped update**, thay vì dựa vào việc JSON encode/decode.

## 15. Tenant isolation: một ID đúng định dạng không phải giấy thông hành

Một API có thể validate ID:

```javascript
const ORDER_ID = /^ord_[A-Za-z0-9_-]{1,40}$/;

function validateOrderId(value) {
  if (typeof value !== "string" || !ORDER_ID.test(value)) {
    throw new TypeError("Order ID sai định dạng");
  }
  return value;
}
```

Đây là **validation**, không phải **authorization**. Cùng một regex chấp nhận ID của tenant A và B.

Một service nhiều tenant cần mô hình rõ:

```text
Authenticated principal
  -> xác minh tenant memberships/scopes
  -> resolve target resource
  -> authorize principal + action + resource
  -> fetch/update trong tenant-scoped repository
  -> field-level projection
  -> output encoding tại sink
```

Nếu user có quyền truy cập nhiều tenant, **tenant đang hoạt động** phải được chọn/authorize theo context đáng tin, không đơn giản lấy mọi giá trị `tenantId` do client gửi.

Mọi đường truy cập như **detail, list, search, count, export, audit, attachments, background job** cần dùng policy nhất quán. Một endpoint chi tiết an toàn không đủ nếu endpoint export không lọc tenant.

## 16. Authorization tại service và database: lớp nào làm gì?

Một lớp service có thể giữ quyền:

```text
Controller:
  Parse input, authenticate, validate

Application/domain service:
  Authorize action + object
  Determine allowed fields

Repository/database:
  Enforce tenant/owner scoped predicates
  Parameterize values
  Use least-privileged role / RLS as configured

Presenter:
  Construct allowed DTO
  Encode/serialize for sink
```

Lợi ích của **defense in depth**:

- Nếu controller quên điều kiện quyền, service/repository vẫn có thể từ chối.
- Nếu repository method bị dùng lại ở background worker, nó vẫn có scoped contract.
- Database RLS/roles giúp giảm phạm vi khi query thiếu predicate, nếu chính sách được cấu hình và áp đúng role.
- DTO projection tránh accidentally serializing ORM entities với fields không được công bố.

**Không phải cứ thêm một RLS policy là miễn mọi authorization checks.** RLS có thể kiểm soát row scope nhưng không tự xác định mọi business action (ví dụ “duyệt thanh toán” hay “đổi owner”) hoặc policy field-level.

Ngược lại, chỉ authorization trong frontend **không có giá trị làm ranh giới bảo mật** nếu server chấp nhận direct API requests.

## 17. Chữ ký, HMAC và token: integrity không tự thay quyền hiện hành

Một signed token có thể mang thông tin:

```json
{
  "sub": "user-21",
  "tenant": "tenant-a",
  "scope": ["orders.read"],
  "exp": 1893456000
}
```

Nếu token đã được verify đúng signature, algorithm, issuer, audience, expiry và các điều kiện liên quan, server có thể tin rằng **issuer đã xác nhận các claims tại thời điểm phát hành** trong phạm vi contract.

Nhưng vẫn phải hỏi:

- `orders.read` có cho phép **order cụ thể** này không?
- Principal còn là member của tenant không?
- Resource có bị chuyển owner/revoke/deleted không?
- Action đang yêu cầu có đúng scope và mục đích token không?
- Token có bị replay ở một ngữ cảnh khác không?
- Chính sách có yêu cầu tra cứu quyền mới nhất thay vì tin claims tới expiry không?

**Đúng chữ ký không chứng minh một claim đủ để authorize mọi resource.** Với các policy thay đổi theo thời gian, cần TTL ngắn, revocation, permission checks hoặc policy lookup thích hợp.

### Signed URLs là một ngoại lệ cần hiểu đúng

**Signed URL** có thể được thiết kế có chủ đích như một **capability token**: ai giữ URL có thể thực hiện hành động rất cụ thể trong giới hạn đã ký. Trong trường hợp này, việc xác minh chữ ký **là một phần cơ chế authorization**, không phải chỉ “encoding”.

Nhưng signed URL phải ràng buộc phù hợp **resource, method/action, expiry, scope, audience và các hạn chế liên quan**; token cần đủ entropy, truyền qua TLS và có chính sách thu hồi/chống replay khi business cần.

**Percent-encoding hoặc Base64 của URL tự nó không tạo capability an toàn.** Chỉ chữ ký/secret, cách verify và chính sách quyền được thiết kế rõ mới tạo ra cơ chế ủy quyền.

## 18. Base64, hashing và encryption không tạo quyền

Một số lỗi thường gặp:

```text
GET /api/reports/base64(reportId)
GET /files/hashOfFilename
GET /download/encryptedObjectId
```

Việc ID được Base64-encode, hash hoặc encrypt không tự chứng minh caller có quyền truy cập resource tương ứng.

Phân biệt:

- **Encoding (Base64, percent encoding):** thay biểu diễn dữ liệu để truyền/lưu.
- **Hashing:** ánh xạ input thành digest theo thuật toán, có thể hỗ trợ integrity/lookup nếu thiết kế đúng; không tự là quyền truy cập.
- **Encryption:** có thể bảo vệ confidentiality của bytes, phụ thuộc key/mode/protocol; không xác minh quyền sử dụng một object sau khi giải mã.
- **Authorization:** policy về ai được phép làm gì với resource hiện tại.

Một ID khó đoán có thể hạn chế enumeration trong một số use cases. Tuy nhiên, **không nên dựa hoàn toàn vào sự bí mật của object identifier** trừ khi hệ thống đã chủ động thiết kế nó thành **capability** với những giới hạn cần thiết như signed URL.

## 19. Cache: output đã encode vẫn có thể phục vụ nhầm tenant

Giả sử ứng dụng cache response:

```javascript
// KHÔNG AN TOÀN nếu response phụ thuộc principal/tenant.
const cacheKey = "order:" + orderId;
const cached = await cache.get(cacheKey);
if (cached) return cached;

const dto = await fetchAndEncodeOrder(orderId, principal);
await cache.set(cacheKey, dto);
return dto;
```

Response có thể là JSON hợp lệ và mọi HTML fields đã escape đúng. Nhưng nếu cache key thiếu **authorization scope**, tenant B có thể được phục vụ entry của tenant A.

**Khái niệm cache safety**:

1. Chỉ cache kết quả trong scope mà policy cho phép.
2. Dùng cache key bao gồm **tenant/principal/permission scope** nếu response phụ thuộc các yếu tố đó.
3. Kiểm tra authorization **trước khi dùng cached result**, theo kiến trúc policy.
4. Có invalidation khi quyền/resource state thay đổi.
5. Không reuse ORM entities/GraphQL DataLoaders cross-request nếu có scope nhạy cảm.
6. Cân nhắc HTTP cache headers `private`/`no-store` và CDN/Vary behavior đối với nội dung riêng.
7. Không coi “đã encode” là “an toàn để public cache”.

**Lưu ý:** Chỉ thêm tenant ID vào cache key cũng không đủ nếu trong một tenant vẫn có field-level và object-level permissions theo user.

## 20. Background jobs: authorization qua ranh giới thời gian

Một user khởi tạo export:

```json
{
  "jobType": "orders.export",
  "tenantId": "tenant-a",
  "format": "csv",
  "statuses": ["paid"]
}
```

Gateway có thể authenticate user ở thời điểm tạo job. Nhưng khi worker xử lý sau vài phút hoặc vài giờ:

- User có thể đã bị thu hồi quyền.
- Job payload có thể bị chỉnh/sửa hoặc replay.
- Worker chạy dưới **service account có quyền lớn**.
- Dataset có thể thay owner/tenant.
- Output có thể gửi tới email hoặc object storage ngoài phạm vi.
- Tệp CSV có thể cần **formula injection mitigations** riêng.

Một thiết kế phù hợp lưu **requester identity, authorized tenant/resource scope, action, expiry, policy version và audit context** theo job contract. Worker phải xác minh nguồn job và **re-authorize theo policy hiện tại khi business yêu cầu**, không dùng raw `tenantId` như authority.

**Điều quan trọng:** Worker phải truy vấn bằng một scoped repository hoặc một job-specific capability giới hạn, không dùng service account để xuất mọi dữ liệu chỉ vì có một hàng queue hợp lệ.

Encoding CSV giúp tránh ô dữ liệu bị spreadsheet hiểu là công thức; nó **không** quyết định hàng nào được quyền export.

## 21. CSV export: hai ranh giới khác nhau

Một API export dữ liệu:

```text
GET /orders/export.csv
  -> authentication
  -> authorize orders.export
  -> query scoped rows
  -> filter allowed fields
  -> CSV serialize / spreadsheet-aware treatment
  -> download response
```

Có hai nhóm lỗi độc lập:

**Lỗi phân quyền:** File chứa đơn hàng/PII của tenant khác hoặc trường nội bộ.

**Lỗi output injection:** Một ô do user kiểm soát bắt đầu bằng cú pháp mà spreadsheet có thể diễn giải thành công thức khi file được mở, tùy ứng dụng spreadsheet và import settings.

`CSV quoting` đảm bảo delimiters/quotes/newlines được biểu diễn đúng cấu trúc CSV, nhưng **không bảo đảm** mọi spreadsheet hiểu cell đó là text an toàn. Khi ứng dụng phục vụ spreadsheet, cần thêm **formula-aware cell treatment** theo policy và kiểm thử trên spreadsheet clients mục tiêu.

**Không đánh đồng:** Một CSV đã chống formula injection vẫn có thể lộ dữ liệu; một export chỉ gồm dữ liệu được phép vẫn có thể chứa công thức nguy hiểm.

## 22. Logging và audit: JSON escaping không cấp quyền đọc log

Structured logging thường serialize events thành JSON:

```json
{
  "event": "orders.read",
  "tenantId": "tenant-a",
  "orderId": "ord-21",
  "outcome": "allowed"
}
```

JSON serialization có thể giúp tránh ambiguity do quote/control characters trong log records. Nhưng:

- Ai có quyền truy cập log stream, index và dashboard?
- Log có chứa emails, tokens, headers, raw request body hay nội dung riêng không?
- Logs có được phân vùng tenant/sensitivity không?
- Một support role có thấy log nội bộ không được phép không?
- Có retention, redaction và access auditing không?

**Structured logs không tự bảo đảm quyền riêng tư.** Data minimization, log RBAC, tenant filters, access controls của monitoring platform và thời gian lưu là các chính sách độc lập.

Nếu logs được export thành CSV hoặc render trong HTML dashboard, còn cần **sink-specific encoding** ở bước hiển thị.

## 23. HTML-safe SSR bootstrap không có nghĩa user được xem tất cả data

Server-side rendering có thể nhúng JSON vào HTML:

```html
<script id="bootstrap" type="application/json">
SERVER_GENERATED_HTML_SAFE_JSON_DATA
</script>
```

Dù server đã escape `<` thành `\u003C` để ngăn đóng `</script>` sớm, mọi dữ liệu trong bootstrap **vẫn được browser nhận** và người dùng có thể xem qua DevTools/View Source/network.

Ví dụ sai về quyền:

```javascript
const bootstrap = serializeJsonForHtmlScript({
  user: currentUser,
  allTenants: await db.getAllTenantRecords(), // Không được phép.
});
```

Helper `serializeJsonForHtmlScript` chỉ bảo vệ HTML/JS parser boundary. Nó không kiểm tra query scope, không loại PII và không cô lập cache.

Cách đúng:

```javascript
const visibleRecords = await repo.listReadable(
  principal, authorizedTenant
);

const bootstrap = serializeJsonForHtmlScript({
  displayName: currentUser.displayName,
  records: visibleRecords.map(toAllowedRecordDto),
});
```

`repo.listReadable` và `toAllowedRecordDto` là service-specific functions, phải được thực thi trong trust boundary phù hợp.

**Đừng “render trước rồi ẩn bằng JavaScript”** đối với dữ liệu nhạy cảm. Khi data đã được đưa vào HTML/JSON response, quyền đã bị vi phạm nếu viewer không được phép nhận nó.

## 24. API response content type và CORS: cấu hình đúng vẫn cần authz

Một JSON endpoint nên trả đúng `Content-Type: application/json` và cân nhắc `X-Content-Type-Options: nosniff`. CORS định nghĩa **những web origins nào được trình duyệt cho phép đọc response trong mô hình CORS**, không phải một cơ chế phân quyền đầy đủ cho API.

Ngay cả khi CORS chỉ cho origin tin cậy:

- Một client như `curl` hoặc mobile app không tuân theo browser CORS checks theo cách browser thực hiện.
- API vẫn phải authenticate principal và authorize resource/action.
- Origin nằm trong allowlist không chứng minh người dùng đã đăng nhập hay có quyền trên data.
- Browser gửi cookies theo chính sách credential/cookie, cần CSRF mitigation cho state-changing operations khi phù hợp.
- CORS misconfiguration có thể làm lộ responses nếu dùng credentials; nhưng cấu hình CORS đúng cũng không cứu một endpoint vốn trả dữ liệu ngoài quyền.

**CORS, Content-Type, HTML/JSON escaping và authorization ở tầng API là các lớp khác nhau.**

## 25. Error messages: encoding error text không ngăn information disclosure

Giả sử API truy vấn order theo ID không hợp quyền rồi trả:

```json
{
  "error": "Forbidden",
  "orderExists": true,
  "ownerEmail": "private@example.test"
}
```

JSON được serialize hoàn toàn đúng. Nhưng việc tiết lộ `orderExists` hoặc email chủ sở hữu có thể giúp enumeration và làm lộ metadata.

Với object không được phép đọc, API thường nên có một **error contract hạn chế thông tin**; việc trả 403 hay 404 tùy policy, nhưng phải nhất quán và tránh lộ details ngoài quyền.

Cần xem cả các kênh rò:

- Error body, headers và redirect targets.
- Timing khác biệt lớn giữa “không tồn tại” và “không có quyền” khi threat model yêu cầu chống enumeration.
- Logs/observability được hiển thị cho role hỗ trợ không đúng quyền.
- Cache keys phân biệt existence.
- Batch API trả error cho từng ID.
- Aggregate counts hoặc search suggestions.

**Error text encoding chỉ giúp tránh biến thông báo lỗi thành HTML/JS injection**, không bảo vệ thông tin mà lỗi tự tiết lộ.

## 26. Authorization phải bao phủ cả hành động và side effect

Không phải mọi kết quả vượt quyền đều là **đọc dữ liệu**. Một API có thể cho phép:

- Gửi email/SMS thông báo tới người khác.
- Sửa webhook destination.
- Trigger export, report, job hoặc billing operation.
- Upload file và thay ACL.
- Đổi quyền thành viên/role.
- Xóa, archive hoặc transfer resource.
- Đọc từ hệ thống nội bộ bằng một URL do user cung cấp.
- Đưa data vào hệ thống downstream có quyền cao.

Một chuỗi email/header/URL được encode đúng vẫn có thể gây **unauthorized action** nếu service không kiểm tra caller được phép trigger hành động đó.

Thay vì hỏi “input có dấu ngoặc nhọn, dấu nháy hoặc ký tự đặc biệt không?”, hãy hỏi:

1. Principal hiện là ai?
2. Action nghiệp vụ nào sẽ xảy ra?
3. Object/tenant/target nào chịu tác động?
4. Tập dữ liệu nào rời khỏi boundary?
5. Service account hay worker có những capabilities nào?
6. Policy có authorize toàn bộ effect chain không?
7. Output tiếp theo cần encoding gì?

## 27. Một API có thể cần kiểm tra quyền ở nhiều thời điểm

Với một workflow đọc rồi thay đổi dữ liệu, các bước có thể là:

```text
1. Authenticate principal
2. Authorize action được yêu cầu
3. Load scoped resource / verify ownership
4. Authorize property-specific access
5. Validate/prepare dữ liệu theo contract
6. Apply mutation trong transaction nếu cần
7. Recheck invariant và constraints liên quan
8. Commit với optimistic lock hoặc điều kiện đúng scope
9. Emit authorized event/job
10. Serialize output đúng sink
```

Không có một thứ tự duy nhất cho mọi domain, nhưng cần tránh **time-of-check/time-of-use (TOCTOU)** khi dữ liệu/quyền có thể thay đổi giữa lúc check và lúc ghi.

Ví dụ một controller `authorize(order)` trước, sau đó update bằng `WHERE id = $1` mà không scope tenant/owner hoặc version có thể tạo race, nếu object bị chuyển owner hoặc trạng thái thay đổi. Một update có điều kiện trong transaction hoặc atomic compare-and-set có thể giúp bảo toàn invariant.

**Encoding không thể chữa TOCTOU.** Nó chỉ xác định giá trị xuất hiện như thế nào trong output/source; quyền phải bám theo resource state tại thời điểm hành động theo policy.

## 28. Phân quyền theo field khi dữ liệu được tổng hợp

Một truy vấn GraphQL có thể trả các trường tính toán:

```graphql
query {
  organization(id: "org-1") {
    totalPayroll
    employeeCount
    highestSalary
  }
}
```

Không có string XSS hoặc SQL injection nào trong truy vấn, nhưng người không được xem lương vẫn có thể suy ra số liệu cá nhân từ aggregate hoặc nhóm có ít người.

**Data authorization không chỉ kiểm soát raw columns.** Nó có thể cần bao gồm:

- Derived fields, aggregates và search/count endpoints.
- Small-cohort thresholds, differencing attacks.
- Analytics/report exports và cache.
- Cross-tenant joins hoặc data unions.
- Dataset membership, ownership và thời gian hiệu lực quyền.
- Policy giới hạn repeated queries khi cần chống suy luận.

Output encoding an toàn hoàn toàn **không ảnh hưởng** việc một con số aggregate có tiết lộ thông tin bị cấm hay không.

## 29. Client không được cấp quyền bằng các trường tùy chọn

Một request có thể chứa:

```json
{
  "resourceId": "ord_100",
  "includePrivateFields": true,
  "requestedRole": "admin",
  "tenantId": "tenant-b"
}
```

Đây là JSON hợp lệ, không có meta-characters. Nhưng:

- `includePrivateFields` chỉ là **yêu cầu presentation**, server vẫn phải kiểm tra field permission.
- `requestedRole` là giá trị client yêu cầu gán, không phải role hiện tại; cần kiểm tra permission `roles.assign` và role hierarchy.
- `tenantId` có thể là resource selector cho user thuộc nhiều tenants, nhưng phải verify membership.
- `resourceId` chỉ là reference để tra cứu, không chứng minh ownership.

**Không dùng logic “client đã encode đúng nên tin input”.** Encoding giải quyết representation, trong khi quyền là quyết định dựa trên nguồn tin cậy và trạng thái hiện tại.

## 30. TypeScript: service tách authorization và output DTO

Một ví dụ cấu trúc, giả định authentication middleware và repository đã được triển khai:

```typescript
type Principal = {
  userId: string;
  tenantId: string;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: string;
  totalCents: number;
  privateNote: string | null;
};

type OrderPublicDto = {
  id: string;
  status: string;
  totalCents: number;
};

async function getOrderForViewer(
  principal: Principal,
  orderId: string,
  repo: {
    findReadable: (
      principal: Principal, id: string
    ) => Promise<Order | null>;
  },
  authz: {
    canReadOrder: (
      principal: Principal, order: Order
    ) => Promise<boolean>;
  }
): Promise<OrderPublicDto | null> {
  if (!/^ord_[A-Za-z0-9_-]{1,40}$/.test(orderId)) {
    throw new TypeError("Invalid order ID");
  }

  const order = await repo.findReadable(principal, orderId);

  if (!order || !await authz.canReadOrder(principal, order)) {
    return null;
  }

  return {
    id: order.id,
    status: order.status,
    totalCents: order.totalCents,
  };
}
```

**Các điểm có ý nghĩa:**

1. `Principal` do authenticated context tạo, không lấy từ raw request body.
2. ID validation chỉ kiểm tra syntax.
3. `findReadable` phải scoped theo tenant/ACL ngay khi query.
4. `canReadOrder` kiểm tra business permission trên object thực tế.
5. DTO chỉ gồm public fields; `privateNote` không bị serialized.
6. HTTP response dùng JSON/HTML encoder theo sink, **sau** khi đã quyết định được dữ liệu nào được phép trả.

Với hệ thống lớn, centralize policy và repository interfaces để tránh mỗi endpoint tự suy diễn quyền khác nhau.

## 31. PostgreSQL repository: giá trị bind và scope rõ ràng

Một repository chỉ dành cho policy **owner-only** có thể dùng:

```typescript
async function findReadableOrder(
  db: { query: Function },
  principal: { tenantId: string; userId: string },
  id: string
) {
  const result = await db.query(
    `SELECT id, tenant_id, owner_id, status, total_cents
      FROM sales.orders
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3
      LIMIT 1`,
    [id, principal.tenantId, principal.userId]
  );
  return result.rows[0] ?? null;
}
```

Nếu app cho team members/support role cùng đọc record, cần một policy-to-predicate có kiểu và query đúng ACL, không chỉ bỏ `owner_id` cho mọi người.

Đừng ghép raw `req.body.permissions` thành `WHERE` fragment. Dùng trusted policy builder hoặc parameterized query với các clauses được thiết kế trước.

**Chỉ SELECT những columns thực sự cần thiết**, giảm nguy cơ fields nhạy cảm bị lộ qua logs/debugging/serialization. Repository/query authorization và output field policy có thể cùng hoạt động khi quyền trên từng field khác nhau.

## 32. Express route: encoding response không sửa lỗi quyền

```javascript
app.get("/api/orders/:id", async (req, res, next) => {
  try {
    const principal = requireAuthenticatedPrincipal(req);

    const data = await getOrderForViewer(
      principal,
      req.params.id,
      repositories.orders,
      authorization
    );

    if (!data) {
      // 404 cho not-found và unauthorized theo API policy.
      return res.status(404).json({ error: "Not found" });
    }

    res.set("Cache-Control", "private, no-store");
    res.type("application/json");
    return res.json(data);
  } catch (error) {
    next(error);
  }
});
```

Đây là skeleton, không phải route đầy đủ. `requireAuthenticatedPrincipal`, `repositories.orders`, `authorization` là thành phần nghiệp vụ minh họa. Error middleware cần map input errors thành 400/403/404 đúng contract; còn cần rate limits, CSRF mitigation cho state-changing cookie requests khi thích hợp.

Không viết:

```javascript
// KHÔNG AN TOÀN: HTML escaping không quyết định quyền.
res.send(escapeHtml(JSON.stringify(await db.getOrder(req.params.id))));
```

Lệnh đó có thể lộ object ngoài quyền và làm sai media type. **Tính đúng quyền phải đạt trước serialization**; Content-Type/escaping chỉ giải quyết response representation.

## 33. Unit tests: service phải tôn trọng object-level authorization

Ví dụ `getOrderForViewer` ở mục 30 với Vitest:

```typescript
import { describe, it, expect, vi } from "vitest";

const viewer = {
  userId: "user-a",
  tenantId: "tenant-a",
};

const orderA = {
  id: "ord_A1",
  tenantId: "tenant-a",
  ownerId: "user-a",
  status: "paid",
  totalCents: 1200,
  privateNote: "internal",
};

const orderB = {
  ...orderA,
  id: "ord_B1",
  tenantId: "tenant-b",
  ownerId: "user-b",
};

describe("getOrderForViewer", () => {
  it("trả đúng public DTO", async () => {
    const repo = { findReadable: vi.fn().mockResolvedValue(orderA) };
    const authz = { canReadOrder: vi.fn().mockResolvedValue(true) };

    const dto = await getOrderForViewer(
      viewer, "ord_A1", repo, authz
    );

    expect(dto).toEqual({
      id: "ord_A1",
      status: "paid",
      totalCents: 1200,
    });
    expect(dto).not.toHaveProperty("privateNote");
  });

  it("không trả order thuộc tenant B", async () => {
    const repo = { findReadable: vi.fn().mockResolvedValue(orderB) };
    const authz = { canReadOrder: vi.fn().mockResolvedValue(false) };

    const dto = await getOrderForViewer(
      viewer, "ord_B1", repo, authz
    );

    expect(dto).toBeNull();
    expect(authz.canReadOrder).toHaveBeenCalledWith(
      viewer, orderB
    );
  });

  it("ID sai format bị reject trước database", async () => {
    const repo = { findReadable: vi.fn() };
    const authz = { canReadOrder: vi.fn() };

    await expect(getOrderForViewer(
      viewer, "unexpected", repo, authz
    )).rejects.toThrow(TypeError);

    expect(repo.findReadable).not.toHaveBeenCalled();
  });
});
```

Mock `authz.canReadOrder` chỉ chứng minh service **tôn trọng** policy result. Nó không chứng minh logic phân quyền và repository thực sự đúng. Cần integration tests với dữ liệu tenant A/B và roles production-like, nhất là khi object ownership hoặc permissions thay đổi.

**Encoding tests phải được viết riêng** cho HTML/JSON/CSV/URL output. Không coi test object-level auth là bằng chứng đã chống XSS.

## 34. Integration tests: dùng cùng dữ liệu để kiểm cả hai ranh giới

Một fixture nhỏ:

```text
Tenant A:
  user A1
  order A-101 (owner=A1)
  customer A-5, privateEmail=A-private@example.test

Tenant B:
  user B1
  order B-101 (owner=B1)
  customer B-9, privateEmail=B-private@example.test
```

Những ca cần test:

1. User A đọc order A; chỉ thấy fields được phép.
2. User A đọc order B bằng ID **hợp lệ**; không lấy được data.
3. User A sửa/xóa order B; DB và events không thay đổi.
4. URL-encoded ID của B vẫn không qua được authorization.
5. SQL-looking input vẫn là bound data, không thay query syntax.
6. HTML-looking displayName của record A chỉ render thành text.
7. GraphQL/export không trả `privateEmail` nếu caller thiếu quyền.
8. Cache/search/report/queue không làm user A nhìn thấy B.
9. Patch gửi `isAdmin` không nâng quyền.
10. Support role chỉ xem scope được cấp và có audit.
11. Job bị xử lý sau khi quyền user bị thu hồi phải tuân theo policy hiệu lực.
12. Object chuyển owner trước update không bị ghi nếu điều kiện quyền không còn đúng.

**HTTP 403/404 chưa đủ** nếu service đã sửa record, ghi cache, gửi email hoặc enqueue export trước khi từ chối. Kiểm tra cả side effects và tài nguyên đã truy cập.

## 35. Ma trận kiểm thử: encoding và authorization là hai trục

Bộ test tốt phải có **negative authorization cases**, không chỉ các input chứa ký tự đặc biệt.

| Trường hợp | Input/điều kiện | Phòng vệ phải kiểm chứng |
| --- | --- | --- |
| HTML text được phép | Tên chứa dấu `<`/`>` | Render bằng text/HTML encoding đúng |
| HTML data không được phép | Email thuộc khách khác, đã escape | Không xuất hiện trong response |
| JavaScript SSR | Text trông như closing script tag | HTML-safe JSON serialization |
| SSR tenant sai | Bootstrap chứa data B | Không được trả data B |
| SQL giá trị đặc biệt | Status chứa dấu quote | Parameter binding, không đổi SQL syntax |
| SQL query thiếu tenant filter | Query hợp lệ nhưng phạm vi rộng | Repository/RLS/ACL từ chối hoặc giới hạn |
| ID đúng format, sai owner | ID có regex/UUID hợp lệ | Object-level authorization từ chối |
| ID đã URL-encode | `encodeURIComponent` tạo URL hợp lệ | Không thay quyền trên resource |
| Unknown resource | ID không tồn tại | Không lộ thông tin ngoài error policy |
| Object property | User xem profile nhưng không có email permission | DTO/field policy loại email |
| GraphQL nested field | Truy vấn `customer.privateEmail` | Nested resolver check quyền |
| GraphQL aliases | Trùng field dưới nhiều alias | Không bypass authorization |
| GraphQL complexity | Nested lists rất lớn | Work budget, tách khỏi authz |
| Mass assignment | `isAdmin=true` trong update | Field allowlist từ chối |
| Function authorization | User thường gọi admin endpoint | Từ chối action dù input đúng schema |
| Signed token valid | Scope chỉ cho `orders.read` | Không thực hiện `orders.delete` |
| Token bị revoke | Chữ ký/expiry còn hợp lệ | Theo policy vẫn bị từ chối |
| Signed URL | Hợp lệ nhưng sai method/resource/expiry | Verify đúng capability contract |
| Cache khác tenant | Same object ID/key | Không reuse scoped content |
| CDN cached SSR | User A/B | Không cache công khai nội dung riêng |
| Background export | Quyền bị thu hồi trước execution | Worker không xuất dữ liệu ngoài quyền |
| CSV export | Cell có formula-like text | Spreadsheet-aware treatment |
| CSV export sai scope | File gồm rows tenant B | Không tạo/trả những rows đó |
| Log JSON | Control characters | Structured logging phù hợp |
| Log quyền sai | Support role xem PII | Log access policy từ chối |
| SSR HTML | Cache chứa secrets | Không serialize secrets, cache policy |
| Webhook URL | URL được percent-encode | Host/port/IP/destination policy + action authz |
| CSRF | Cookie session request thay state | CSRF protection khi applicable |
| CORS | Origin hợp lệ nhưng principal không có quyền | API vẫn từ chối |
| RLS/pool | Query A rồi B trên cùng connection | Tenant context không leak |
| TOCTOU | Object chuyển owner giữa check và update | Atomic scoped update/transaction |
| Unauthorized error | Request vào object B | Error không tiết lộ private metadata |
| Output từ DB | Data do user khác nhập từ lâu | Encode theo sink lúc dùng |
| DataLoader/cache | Nested fields cùng ID khác scope | Loader scoping đúng request |
| API version migration | DTO mới có thêm field | Authorization regression pass |
| Retry/fallback | Permission denied khi query | Không retry dưới elevated DB role |
| Rate-limit bypass | Nhiều object IDs/exports | Per-principal/tenant work budgets |
| HTML sanitizer | User có quyền xem rich text | Sanitizer đúng nhưng không cấp quyền trên object |
| JSONP | JSONP output hợp lệ | Không tạo cross-origin data leak/callback source |

Một test chỉ thấy API trả 200 hoặc HTML không chứa markup lạ **không chứng minh authorization**. Ngược lại, chỉ thấy 403 không chứng minh các giá trị được phép sau đó render đúng ngữ cảnh. Cần đo cả **data access decisions** và **cách output được diễn giải**.

## 36. Case study: dashboard đơn hàng trong SaaS đa tenant

Một SaaS có API `GET /api/orders/:id`, dashboard SSR, GraphQL endpoint và nút xuất CSV. Tenant A và tenant B dùng chung database, nhưng dữ liệu phải tách biệt.

### 36.1. Thiết kế cũ: chỉ tập trung chống injection

```javascript
// KHÔNG AN TOÀN về quyền dù có parameter binding.
app.get("/api/orders/:id", async (req, res) => {
  const result = await db.query(
    "SELECT * FROM orders WHERE id = $1",
    [req.params.id]
  );
  return res.json(result.rows[0] ?? null);
});
```

Trang SSR escape HTML text tốt; GraphQL serialize JSON theo schema; export dùng CSV quote đúng. Nhóm phát triển kết luận API “đã an toàn vì không có XSS/SQL injection”.

Nhưng một user tenant A biết ID `ord_B101` của tenant B từ một link chia sẻ hoặc thông báo lỗi. Query `WHERE id=$1` vẫn trả B vì **không có object/tenant policy**.

### 36.2. Những vấn đề độc lập

1. **BOLA/IDOR:** Query đúng cú pháp nhưng chọn object ngoài quyền.
2. **Excessive data exposure:** `SELECT *` chứa private note/email.
3. **SSR bootstrap leak:** Dữ liệu B được HTML-safe serialize nhưng vẫn đến browser A.
4. **GraphQL field leak:** Field `customer.privateEmail` không có field-level check.
5. **Cache scope:** Nếu cache theo `orderId` mà không theo policy, data B có thể trả cho A.
6. **CSV export:** File chứa rows B dù đã xử lý formula injection.
7. **Background worker:** Service account có thể chạy export không scoped.
8. **Mass assignment:** `PATCH /orders/:id` nhận own `isAdmin` hoặc `approvedBy`.
9. **Role overprivilege:** DB connection role đọc mọi bảng không có guard.
10. **Error leakage:** Response phân biệt/expose owner info cho object B.
11. **TOCTOU:** Ownership đổi giữa check và write.
12. **Second-order:** Saved filters/report jobs bị tái sử dụng sau khi permissions thay đổi.

Tất cả có thể xảy ra **ngay khi mọi giá trị được encode hợp lệ**.

### 36.3. Thiết kế sửa

```mermaid
flowchart TD
    A["HTTP/GraphQL/export request"] --> B["Authenticate principal"]
    B --> C["Resolve authorized tenant/action"]
    C --> D["Validate ID, filters, fields, pagination"]
    D --> E["Scoped repository / RLS / least privilege"]
    E --> F["Object + field authorization"]
    F --> G["Minimal DTO"]
    G --> H{"Kênh kết quả"}
    H --> I["JSON serializer"]
    H --> J["HTML-safe SSR + DOM text APIs"]
    H --> K["CSV serializer + formula-aware policy"]
    H --> L["Authorized export job / storage"]
```

Mỗi chặng có một mục đích:

- **Authentication:** Không đọc role/tenant từ raw JSON như sự thật.
- **Authorization:** Trên `orders.read`, từng order và field; tương tự `orders.export`.
- **Data access:** Query tenant/owner scoped, không trả rows không được phép.
- **DTO:** Không chứa notes/PII nếu không có quyền.
- **Encoding:** JSON/HTML/CSV đúng sink tương ứng.
- **Cache/storage:** Phân tách quyền, expiry, retention và revocation.
- **Audit:** Ghi principal/action/outcome đã xác minh, không log raw sensitive payload.

### 36.4. Điều kiện dữ liệu và quyền

```text
User A1:
  tenant = A
  action = orders.read + orders.export
  resources = order A101, A102
  fields = id, status, totalCents

User B1:
  tenant = B
  action = orders.read
  resources = order B101
  fields = id, status, totalCents, customerEmail
```

Một kết quả phù hợp:

- A1 gọi `GET /orders/A101`: được trả đúng ba field.
- A1 gọi `GET /orders/B101`: không trả data.
- A1 gọi `GET /orders/A101` và yêu cầu thêm email: không trả email nếu policy không cấp.
- B1 gọi `GET /orders/B101`: được trả các fields được policy cấp.
- A1 export: chỉ A101/A102 và các cột A1 được phép; file còn được bảo vệ theo CSV/spreadsheet context.
- B1 export: không được phép nếu thiếu `orders.export` dù dữ liệu định dạng tốt.
- User A1 không truy vấn trực tiếp base table dưới credentials của API nếu database privilege model thiết kế như vậy.

### 36.5. Chỗ cần cảnh giác khi dùng RLS

Nếu sử dụng PostgreSQL RLS dựa trên `app.tenant_id` trong transaction, context phải được set từ **authenticated tenant** và role phải chịu policy. Nhưng RLS **không tự quyết định** quyền `orders.export`, quyền xem một property hay thời hạn của signed URL.

Cũng không được lấy `app.tenant_id` từ một header client không có authority. Nếu attacker có SQL injection đủ để sửa setting, một policy dựa duy nhất vào setting đó có thể bị bypass; vì vậy **parameterization + quyền DB + business authz** vẫn cần đi cùng RLS.

### 36.6. Acceptance tests

- IDs của tenant B vẫn bị từ chối ngay cả khi URL-encoded hoặc khớp regex.
- SQL parameters không thể thay WHERE clause syntax.
- Truy vấn chi tiết, danh sách, GraphQL, export, report, cache đều bảo toàn tenant scope.
- HTML script/json encoding không tạo XSS cho data được phép.
- SSR/data endpoint không gửi bất kỳ field B nào cho viewer A.
- CSV không chứa rows B, đồng thời cell values được xử lý theo spreadsheet context.
- Permission revoked khiến jobs, subscriptions và caches hoạt động theo chính sách mới.
- Không có mutation/email/job được trigger trước khi authorization thành công.
- Error responses không tiết lộ email, owner hoặc sự tồn tại của object ngoài policy.
- Tests chạy với runtime DB role, không chỉ superuser/mock authz.

## 37. Quyết định quyền ở đâu trong kiến trúc phân tán?

Hệ thống nhiều services thường có:

```text
API Gateway
  -> Order Service
      -> Customer Service
      -> Reporting Worker
      -> Database/Object Storage
```

Một gateway có thể authenticate JWT và chặn một số routes. Nhưng service downstream vẫn cần một **authorization contract** rõ:

- Gateway đã xác thực principal nào và token nào?
- Service B biết được **end-user identity** hay chỉ thấy caller service A?
- Service A có quyền yêu cầu service B đọc/sửa object cụ thể không?
- Một header `X-User-Id` có thể bị client giả mạo nếu không có trusted boundary không?
- Service account của worker có dùng **on-behalf-of** scope hoặc job-specific capability không?
- Ai xác minh tenant/field/action restrictions ở mỗi chặng?

Đây là bài toán **confused deputy**: một service có quyền cao có thể bị người gọi ít quyền lợi dụng để thực hiện hành động ngoài ý định.

Giải pháp tùy kiến trúc gồm authenticated service identities, audience-bound tokens, scoped delegation, per-service authorization, limited service credentials và audit.

**Encoding API messages không giải quyết confused deputy.** Một JSON message hợp lệ vẫn có thể yêu cầu hành động vượt quyền nếu service nhận tin sai principal/scope.

## 38. Authorization decision caching và thay đổi quyền

Để giảm latency, nhiều hệ thống cache kết quả `authz.can(...)`. Cần cân nhắc:

1. Cache key có đủ **principal + action + resource + tenant + policy version** không?
2. Khi quyền bị thu hồi, cache còn dùng quyết định `allow` cũ bao lâu?
3. Có negative caching và TTL hợp lý không?
4. Có invalidate theo membership/ownership changes không?
5. Có nguy cơ key trùng giữa tenants hoặc environment không?
6. Quyền field-level có phụ thuộc classification của data vừa thay đổi không?
7. Cache decision có bị dùng sai cho một action khác không?
8. Nếu authz service unavailable, policy là fail-closed hay có cơ chế fallback đã đánh giá?

Cần phân biệt cache **quyết định quyền** và cache **response data**. Cả hai đều có rủi ro nếu scope/version không đúng.

**Không sử dụng giá trị đã HTML-encode hoặc một signed payload như bằng chứng quyết định `allow` vẫn còn hợp lệ.** Serialization/integrity không quyết định TTL hay revocation semantics của quyền.

## 39. Thực hành code review theo hai dòng song song

Khi review một endpoint có dữ liệu từ client và output về browser, thực hiện **hai lượt**:

### Lượt A — Trace cú pháp và injection sinks

1. Dữ liệu bắt đầu từ HTTP/body/query/queue/cache/DB ở đâu?
2. Nó có đi vào SQL, NoSQL, shell, template, HTML, JavaScript, URL, CSS, log hay CSV không?
3. Có dùng parser, parameter binding, safe API hoặc output encoder **đúng context**?
4. Có chuyển sang sink thứ hai sau khi được encode một lần không?
5. Có generic interpolation/eval/dynamic SQL/unsafe HTML API không?
6. Có decode/canonicalization ở bước sau làm thay nghĩa input không?

### Lượt B — Trace quyền

1. Principal được lấy từ authentication context nào?
2. Action đang thực hiện là read, update, delete, export, invite hay network call?
3. Resource ID có thuộc scope được authorize không?
4. Tenant/object/field policies có được kiểm tra **trước data access/side effect**?
5. Có nested objects, aggregate fields, cache, retry, job và subscriptions không?
6. Quyền có còn hiệu lực ở thời điểm thực thi không?
7. Các kết quả lỗi, logs và caches có làm lộ metadata ngoài quyền không?

**Một diff chỉ thêm `escapeHtml(value)` không thể được xem là bản vá cho endpoint thiếu `authorize(principal, action, resource)`.** Tương tự, thêm authz middleware không chữa lệnh `eval(rawText)` hoặc `innerHTML = userText`.

## 40. Những ngộ nhận phổ biến

| Ngộ nhận | Điều đúng |
| --- | --- |
| “Đã escape HTML nên không lộ dữ liệu” | HTML escaping chống một lớp XSS, không cấp quyền |
| “SQL parameterized nghĩa chỉ xem được data của mình” | Cần tenant/object scope và permissions |
| “ID đã URL encode là an toàn” | URL encoding chỉ bảo vệ cú pháp component |
| “UUID khó đoán tương đương object authorization” | ID có thể bị lộ; cần kiểm tra quyền, trừ capability design có chủ đích |
| “Response `res.json` tự loại field bí mật” | Serializer thường serialize mọi field được truyền vào |
| “Đã login nên được phép xem mọi object ID” | Authentication khác object/action authorization |
| “CORS allowlist là API authorization” | CORS là browser enforcement, không thay API policy |
| “JWT ký đúng nên quyền không cần kiểm tra lại” | Phải xét scopes, resource, expiry, revocation và state |
| “Signed URL không liên quan authorization” | Signed URL có thể là scoped capability khi thiết kế đúng |
| “Base64/encryption làm object ID thành quyền” | Encoding/encryption tự nó không định nghĩa action/resource policy |
| “GraphQL schema validation kiểm tra quyền mọi field” | Schema validity khác nested/object/field authorization |
| “CSP ngăn lộ data ngoài quyền” | CSP không quyết định server trả PII nào |
| “CSV đã quote nên export được bất kỳ record” | CSV syntax và data authorization độc lập |
| “RLS thay mọi business permission” | RLS thường giải quyết row access, không phải mọi action/field |
| “Một lần authz ở đầu request là luôn đủ” | Stateful actions, nested fields và TOCTOU có thể cần thêm checks |
| “Output encoding khi lưu DB là đủ cho mọi kênh” | Encode tại từng sink theo context |
| “Response đã cache nên không cần authz nữa” | Cache phải scoped theo quyền và policy freshness |
| “Worker có service account nên tự được xuất mọi data” | Worker phải tuân delegation/job/resource scope |
| “Trả 404 chứng minh không hề truy cập data B” | Có thể đã query/log/cache/trigger side effect trước khi trả lỗi |
| “Client ẩn field nhạy cảm thì server có thể gửi field đó” | Browser đã nhận data, xem được qua DevTools/network |
| “Ký dữ liệu tức ai có token cũng được phép làm mọi action” | Capability/scopes phải giới hạn; authn/integrity khác authz |

## 41. Checklist cuối bài: Encoding không thay authorization

1. Có xác định rõ **principal, action, resource, tenant và field** cho endpoint không?
2. Principal/tenant có đến từ trusted authentication context không?
3. Input ID có được validate nhưng **không bị nhầm thành proof of ownership** không?
4. Có BOLA/IDOR negative tests với IDs hợp lệ của tenant khác không?
5. Các function như export/delete/invite/approve có policy riêng không?
6. Có phân quyền nested GraphQL resolvers và fields nhạy cảm không?
7. Có giới hạn updateable fields để tránh mass assignment không?
8. SQL/NoSQL queries có dùng binding/typed query APIs, **và** tenant/ACL scope không?
9. Runtime DB role có least privilege và RLS/role model được test không?
10. Output DTO có chỉ chứa fields người xem được phép nhận không?
11. HTML/JS/CSS/URL output có đúng context encoders và safe APIs không?
12. Có tránh chuyển JS/HTML-encoded data vào sink khác mà không kiểm tra lại không?
13. URL encoding có bị nhầm với URL scheme/origin/SSRF policy không?
14. Signed URLs/tokens có giới hạn action/resource/expiry/audience, khi cần revocation không?
15. Cache keys, DataLoader và CDN response có scoped theo data permission không?
16. Background jobs có provenance, requester scope và re-authorization khi cần không?
17. Exports có **row/field authorization** riêng và CSV/spreadsheet-aware treatment không?
18. Logs có redaction, retention và quyền người xem không?
19. Error messages có tránh tiết lộ existence/owner/private fields không?
20. CORS/CSP/Content-Type có được xem là defense-in-depth, không phải authz không?
21. Có xử lý TOCTOU khi object owner/permission thay đổi không?
22. Có thể đo rằng **không có side effect** trước authorization denial không?
23. Có integration tests với tenant A/B và runtime credentials thật không?
24. Có kiểm thử invalid inputs và injection-looking text tại từng sink riêng không?
25. Có thử paths thứ hai: search, count, export, GraphQL, cache, SSR, queue, webhook không?
26. Authz decision caching có TTL/invalidation và action/resource keys đúng không?
27. Các services downstream có xác minh delegated identity và scope, tránh confused deputy không?
28. Có review PII/secret exposure trong SSR bootstrap, HTML source và JSON response không?
29. Khi schema/API thay đổi, có regression tests cho field visibility và SQL scope không?
30. Có owner chịu trách nhiệm về cả **data authorization policy** lẫn **encoding/sink policy** không?

## 42. Kết luận

**Encoding và authorization là hai ranh giới độc lập nhưng cùng bắt buộc.**

- **Encoding, escaping, serialization và parameterization** ngăn dữ liệu bị trình phân tích cú pháp đích diễn giải như HTML, JavaScript, SQL, URL hoặc ngôn ngữ thực thi khác.
- **Authentication và authorization** xác định ai được làm gì với dữ liệu/tài nguyên nào, đến từng tenant, object, field và action.
- **Validation** xác định input có đúng schema, không chứng minh quyền; **integrity/signature** xác nhận tính toàn vẹn/issuer trong phạm vi giao thức, không tự thay resource policy.
- **Output minimization** bảo đảm chỉ dữ liệu được phép mới rời server; **sink-specific encoding** bảo đảm dữ liệu đó không trở thành cú pháp điều khiển ở kênh tiếp theo.

Một SQL statement có `$1` vẫn có thể lộ đơn hàng người khác. Một chuỗi đã HTML-escape vẫn có thể là email riêng tư. Một URL đã percent-encode vẫn có thể trỏ tới tài nguyên ngoài quyền. Và một principal đã được authorize vẫn có thể gặp XSS nếu nội dung được đưa vào `innerHTML` không an toàn.

Mô hình phải giữ xuyên suốt:

```text
Untrusted input
  -> parse + schema validation
  -> authenticate principal
  -> authorize action/resource/tenant/field
  -> scoped data access + least privilege
  -> minimal typed DTO
  -> encode/serialize theo output sink
  -> re-authorize/encode khi context hoặc resource đổi
```

**Dữ liệu chỉ nên trở thành dữ liệu ở sink đích; quyền chỉ nên xuất phát từ policy đã xác minh.** Đó là quan hệ cốt lõi giữa input và output trong việc ngăn injection mà không tạo ra lỗ hổng kiểm soát truy cập.







