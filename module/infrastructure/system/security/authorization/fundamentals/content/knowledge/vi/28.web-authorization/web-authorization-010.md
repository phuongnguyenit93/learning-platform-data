# Server-side template policy — Chính sách phân quyền khi render giao diện tại server

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống quyết định truy cập theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Bài **Server-side template policy** thuộc chương **Web authorization** giải thích cách đưa kết quả phân quyền vào giao diện HTML được **render ở server**, từ việc chọn dữ liệu đưa vào view model đến điều kiện hiển thị form/nút/link, partial, cache và cách server thực thi hành động khi người dùng gửi form.

Ví dụ, ứng dụng SaaS quản lý tài liệu render trang `/tenants/org_a/documents/doc_a7`. Alice là owner của tài liệu, Bob là reviewer trong tenant, còn Minh chỉ có quyền xem metadata. Một template có thể hiển thị nút **Duyệt**, nút **Chỉnh sửa** hoặc phần **Nội dung bí mật** tùy quyền, nhưng **việc nút không xuất hiện không bảo vệ endpoint xử lý thao tác**. Nguy hiểm hơn, server có thể “ẩn” một đoạn bằng CSS hoặc template condition trong khi đã nhúng dữ liệu mật vào HTML, `data-*`, JSON hydration hoặc cache.

> **Nguyên tắc:** Một server-side template chỉ được nhận **dữ liệu mà principal đã được phép đọc**. Điều kiện render theo quyền hỗ trợ UX, còn **PEP tại controller/service/endpoint** phải kiểm tra lại **đúng action, resource và context** trước khi thực thi. Không dùng việc server đã render một form làm bằng chứng cấp quyền ở request tiếp theo.

Nội dung áp dụng cho template engine như Thymeleaf, JSP, Razor, Django/Jinja2, Handlebars, Nunjucks, Twig, Liquid và những trang SSR/server components. Cú pháp minh họa dùng **Handlebars-like template** và **TypeScript pseudo-implementation**; từng framework phải được tích hợp theo cơ chế phân quyền, escape và caching thực tế của dự án.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authorization trước render**, **conditional rendering**, **output encoding/XSS defense**, **CSRF defense** và **authorization lúc xử lý form**.
2. Thiết kế **view model tối thiểu** chỉ mang dữ liệu/field được phép xem và cờ capability từ PDP đáng tin.
3. Đánh giá RBAC, ABAC, ACL/owner và tenant isolation cho cả **GET page** lẫn các action `POST/PATCH/DELETE`.
4. Nhận diện rò rỉ trong HTML source, comment, hidden input, `data-*`, JSON hydration, metadata, error page và partial/layout.
5. Dùng template condition đúng chức năng mà không làm lộ dữ liệu đã bị giấu hoặc dựa vào nó để bảo vệ API.
6. Kiểm soát cache HTML, fragment, CDN/edge, pre-render, email, print, preview và export theo cùng chính sách quyền.
7. Xử lý thay đổi quyền giữa render và submit, các trường hợp `Deny`/`NotApplicable`/`Indeterminate` và audit quyết định.
8. Viết test HTML response, form submission, field masking, multi-tenant, cache và side effects để phát hiện BOLA/BFLA.

## 2. Server-side template là gì trong bối cảnh authorization?

Trong **server-side rendering**, server lấy dữ liệu, dựng **view model** rồi áp vào template để tạo HTML. Khi người dùng mở trang:

```text
Browser -> GET /documents/doc_a7
        -> authentication
        -> load trusted document + tenant + ACL/attributes
        -> authorization decisions
        -> authorized view model
        -> template render
        -> HTML response
```

Sau đó người dùng có thể gửi form:

```text
Browser -> POST /documents/doc_a7/approve
        -> NEW authentication + NEW authorization decision
        -> transaction guard
        -> state change + audit/outbox
        -> redirect/response
```

**Hai request là hai lần ra quyết định khác nhau.** Quyền có thể bị thu hồi hoặc document đổi trạng thái trong khoảng thời gian giữa hai request. Vì thế, kết quả render `canApprove=true` ở request GET **không cấp cho POST một giấy phép vĩnh viễn**.

### Các lớp trong một ứng dụng web

| Thành phần | Vai trò | Không nên làm |
| --- | --- | --- |
| **Authentication** | Xác minh principal/session | Đồng nhất “đã đăng nhập” với quyền mọi tài liệu |
| **PEP trước GET** | Xác minh quyền xem page/resource | Render trang private cho actor thiếu quyền |
| **PIP/repository** | Cung cấp tenant, owner, ACL, status, classification từ nguồn tin cậy | Dùng `ownerId` hay `tenantId` do client tự khai |
| **PDP/policy** | Quyết định từng action/field | Một `isAdmin` chung cấp mọi quyền |
| **View model builder** | Chỉ mang dữ liệu đã được phép đến template | Đưa entity chứa secret rồi dùng CSS để giấu |
| **Template engine** | Render HTML, escape output, điều kiện hiển thị | Coi `if canApprove` là backend authorization |
| **PEP trước POST** | Check lại action và resource hiện hành | Tin form đã từng được render |
| **Service/repository** | Thực hiện invariant, transaction, tenant guard | Ghi DB trước rồi mới hỏi policy |
| **Cache/edge** | Phục vụ HTML theo phạm vi thích hợp | Tái sử dụng HTML riêng tư giữa principal/tenant |

## 3. Authentication, authorization, escaping và CSRF không thay thế nhau

Một template server-side có thể auto-escape string để chống HTML injection. Điều đó **không quyết định** liệu user có quyền xem string ấy.

| Cơ chế | Câu hỏi mà nó giải quyết | Không thay thế |
| --- | --- | --- |
| Authentication/session | Ai đang gọi? | Quyền action/object/tenant |
| Authorization | Actor được xem field hoặc làm action này không? | HTML escaping, validation |
| HTML/contextual output encoding | Dữ liệu có bị trình duyệt diễn giải thành HTML/JS nguy hiểm? | Quyền đọc dữ liệu |
| CSRF token/SameSite | Browser có bị nguồn khác ép gửi thao tác mang phiên? | Quyền approve/delete |
| CSP | Giảm rủi ro thực thi script ngoài ý muốn | Object authorization |
| Template sandbox | Giới hạn khả năng thực thi template không đáng tin | Permission đọc và thao tác nghiệp vụ |
| Conditional rendering | Người dùng thấy đúng điều khiển UX | Enforcement trên POST/API |

**Ví dụ:** `{{document.privateNotes}}` có thể được escape thành text an toàn, nhưng nếu Minh không có `document:read-private-notes` thì **không được đưa privateNotes vào HTML ngay từ đầu**. Escaping là phòng chống XSS; authorization là kiểm soát ai được biết nội dung.

## 4. Tình huống minh họa: chủ tài liệu, reviewer và viewer

SaaS có hai tenant `org_a` và `org_b`:

| Principal | Assignment | Quyền theo ví dụ |
| --- | --- | --- |
| Alice | `editor@org_a`, owner `doc_a7` | Đọc metadata/content và chỉnh sửa tài liệu active |
| Bob | `reviewer@org_a`, không owner | Đọc metadata, duyệt tài liệu đã submit; không mặc nhiên đọc nội dung mật |
| Minh | `viewer@org_a` | Chỉ xem metadata của `doc_a7` khi có ACL hoặc policy |
| Lan | `reviewer@org_b` | Không có quyền đối với tài liệu private trong `org_a` |
| Support operator | Có vai trò vận hành hệ thống | Không tự được đọc content của khách hàng |

```text
Resource:
  id             = doc_a7
  tenantId       = org_a
  ownerId        = Alice
  creatorId      = Alice
  status         = submitted
  classification = restricted
  title          = "Đề xuất hợp đồng"
  privateNotes   = "Nội dung nhạy cảm, chỉ chủ thể được cấp quyền"
```

Chính sách **giả định** của bài:

- `document:read-metadata`: owner, ACL read-metadata hoặc reviewer được phân công trong đúng tenant.
- `document:read-content`: owner/ACL read-content **và** điều kiện clearance phù hợp; reviewer không tự có quyền nội dung.
- `document:update-content`: owner hoặc ACL update, nhưng chỉ khi state và policy cho phép.
- `document:approve`: reviewer cùng tenant, không phải creator, tài liệu ở `submitted`, MFA đáp ứng và không explicit deny.
- `document:read-private-notes`: quyền field riêng, không suy từ metadata/content.
- `document:delete-permanent`: chỉ workflow riêng; không mở qua template.
- Khi nguồn quyền không đủ tin cậy, không cung cấp dữ liệu hoặc thao tác nhạy cảm.

Mục tiêu của ví dụ không phải khẳng định reviewer luôn có/không có một permission nào; **mỗi sản phẩm phải định nghĩa rõ action và policy**. Điều cần học là cách gắn quyết định đó vào quá trình render và vào endpoint xử lý.

## 5. Ba cấp kiểm tra cần được tách biệt

**Cấp 1 — Có được mở trang hay không?** Actor phải có permission tối thiểu để xem resource ở tenant này. Nếu không, server trả `403` hoặc `404` theo hợp đồng che giấu, **không render HTML private**.

**Cấp 2 — Có được xem từng field hay không?** Người được xem metadata chưa chắc được xem content, private notes, audit history, owner email hoặc ACL. View model builder phải bỏ field/chiếu an toàn.

**Cấp 3 — Có được thực hiện từng action hay không?** Nút Edit/Approve/Delete/Export có thể được render dựa vào capability đã tính, nhưng khi người dùng gửi form hoặc gọi API, **PEP phải kiểm lại**.

```mermaid
flowchart TD
  A["GET /tenants/org_a/documents/doc_a7"] --> B["PEP: xác thực và xác minh resource/tenant"]
  B --> C{"Có quyền read-metadata?"}
  C -->|Không| X["403/404: không render dữ liệu"]
  C -->|Indeterminate| Y["503: không render dữ liệu"]
  C -->|Có| D["PDP: check read-content/notes/update/approve"]
  D --> E["View model builder: field projection + capabilities"]
  E --> F["Template auto-escape + conditional controls"]
  F --> G["HTML response có scope người xem"]
  G -. "Người dùng gửi POST sau đó" .-> H["PEP mới: re-authorize action/tenant/state"]
  H --> I{"Permit + guard còn hiệu lực?"}
  I -->|Không| J["Không side effect; lỗi an toàn"]
  I -->|Có| K["Transaction + audit/outbox + response"]
```

Không dùng một quyết định `document:read-metadata` làm quyền `document:approve`. Không dùng quyền `document:approve` làm quyền `read-private-notes`.

## 6. Anti-pattern: giấu nội dung đã được đưa vào HTML

```html
<!-- SAI: secret đã tới trình duyệt dù block bị ẩn bằng CSS. -->
<section style="display:none">
  Ghi chú mật: ... dữ liệu nội bộ ...
</section>

<!-- SAI: secret trong attribute, code client vẫn đọc được. -->
<div data-private-notes="... dữ liệu nội bộ ..."></div>

<!-- SAI: gửi secret trong hidden input của form. -->
<input type="hidden" name="privateNotes" value="... dữ liệu nội bộ ...">
```

HTML source, DevTools, view-source, network inspector, extension trình duyệt, scraper và script trên trang có thể đọc những giá trị đã gửi. **Không có cách “ẩn thật” một secret đã được phát tới client không có quyền xem.**

Những vị trí dễ bỏ sót:

- HTML comment chứa JSON/debug information.
- `<input type="hidden">` với ownerId/role/ACL/price/secret.
- `data-*` attributes dùng bởi JavaScript.
- Inline state `window.__INITIAL_DATA__`, `__NEXT_DATA__`, preload JSON và serialized hydration.
- Open Graph metadata, JSON-LD, `<meta>`, hidden accordion/tab/modal.
- Title, breadcrumbs, autocomplete, related-items/sidebar, search facet.
- Form action URLs, signed download URLs hoặc resource identifiers không được phép lộ.
- Stack traces hoặc view context bị in ra khi template lỗi.

**Cách đúng:** Không truy xuất/không đưa field bí mật vào view model nếu PDP không cấp quyền. Tránh chuyển nguyên ORM entity vào template rồi trông chờ các điều kiện presentation luôn đúng.

## 7. “If in template” có ích nhưng chỉ là UX

Với Handlebars-like template:

```handlebars
<h1>{{document.title}}</h1>

{{#if capabilities.canEdit}}
  <a href="/documents/{{document.id}}/edit">Chỉnh sửa</a>
{{/if}}

{{#if capabilities.canApprove}}
  <form method="post" action="/documents/{{document.id}}/approve">
    <input type="hidden" name="_csrf" value="{{csrfToken}}">
    <button type="submit">Duyệt</button>
  </form>
{{/if}}
```

Nếu `canApprove=false`, form không được render. Điều này **giảm nhầm lẫn**, nhưng caller vẫn có thể tự gửi `POST /documents/doc_a7/approve`. Vì vậy endpoint xử lý POST phải có PEP riêng.

### Server-side condition không tự an toàn hơn client-side condition

Template condition được đánh giá ở server, nhưng nếu controller:

```ts
res.render("document", {
  document: await documents.loadRawEntity(id),
  canApprove: req.session.role === "reviewer"
});
```

thì vẫn sai: raw entity có thể chứa field cấm; role từ session có thể thiếu tenant/resource/action scope; trạng thái document và SoD không được xét. **Server-side rendering là nơi đặt logic hiển thị, không phải giấy phép bỏ qua policy engine.**

## 8. Chính sách nên được đánh giá theo action, không theo tên nút

**Không nên** chỉ có một `isAdmin` hoặc `isOwner` rồi render mọi chức năng:

```ts
// Phản mẫu: admin được xem content, approve, delete như nhau.
const canDoEverything = principal.isAdmin || doc.ownerId === principal.id;
```

Nên có quyết định tường minh:

| Template element | Permission server nên đánh giá | Quyền nào **không** suy ra |
| --- | --- | --- |
| Tiêu đề tài liệu | `document:read-metadata` | Read private notes |
| Nội dung tài liệu | `document:read-content` | Export hoặc share |
| Ghi chú mật | `document:read-private-notes` | Admin chung có quyền |
| Nút Edit | `document:update-content` | Thay owner/tenant/status tùy ý |
| Form Approve | `document:approve` | Creator được tự approve |
| Form Share | `document:share` | Đọc là được share |
| Form Transfer owner | `document:transfer-owner` | Update content có quyền transfer |
| Form Delete | `document:delete` hoặc workflow riêng | “Owner” được xóa vĩnh viễn |
| Link Audit | `document:read-audit` | Đọc content có quyền đọc log |
| Link Export | `document:export` | Read metadata là đủ |

Tên button, CSS class hay route path là chi tiết của UI; **action ID** phải thuộc vocabulary quyền được kiểm soát tại backend.

## 9. Principal, tenant và object phải lấy từ nguồn tin cậy

Một request:

```http
GET /tenants/org_a/documents/doc_a7
Cookie: session=...
X-Tenant-Id: org_b
```

`org_a` trong URL và `org_b` trong header là **tham số do client khai**. Server phải xác minh:

1. Principal qua session hợp lệ.
2. Document thật qua repository có scope ID rõ ràng.
3. `document.tenantId` từ DB, không lấy từ header.
4. Membership và role của principal **tại tenant thật**.
5. Ownership/ACL/relationship/attribute từ PIP đáng tin.
6. Permission theo action, object, field và context.

### Actor đa tenant

Minh có `admin@org_a` và `viewer@org_b`. Khi mở `doc_b9` trong B, hệ thống không được dùng admin role ở A để hiển thị form quản trị B. Nếu một user là admin trong tenant nhưng không có ACL đọc nội dung private, server có thể render metadata nhưng **không** đưa content vào view model.

## 10. Kiến trúc policy-driven view model

Một kiến trúc dễ kiểm soát:

```text
Repository/PIP (trusted raw document/ACL/membership)
                |
                v
PDP (independent decisions per action/field)
                |
                v
ViewModelFactory (allowlisted fields + capabilities)
                |
                v
Template renderer (contextual auto-escape)
                |
                v
HTML (only data this principal may see)
```

**Không** đặt nguyên entity `Document` với `privateNotes`, `ownerEmail`, `tenantSecret`, `auditTrail` vào template rồi kỳ vọng các partial luôn nhớ giấu. Template nên nhận **DTO dành cho đúng trang**, mặc định **không chứa field bị cấm**.

### Hai lựa chọn projection

| Thiết kế | Đặc điểm | Lưu ý bảo mật |
| --- | --- | --- |
| Query chỉ chọn field đã được phép | Ít secret đi qua các tầng | Cần xác định quyền trước query, xử lý dynamic field policy |
| Query entity tối thiểu trusted rồi chiếu view model | Dễ áp dụng với ORM/legacy | Giữ raw entity trong trusted service, không serialize/log hay đưa vào template/cache ngoài scope |

Với dữ liệu cực kỳ nhạy cảm, **tránh load field không cần thiết** là lựa chọn thận trọng. Tuy nhiên, một số thuộc tính resource bắt buộc phải tải để **đánh giá policy**; việc đọc chúng bên trong PIP được phân quyền nội bộ không có nghĩa được công bố cho user.

## 11. TypeScript: interface và decision model của ví dụ

Đoạn mã sau dùng mô hình một tài liệu thuộc một tenant, principal có membership rõ ràng và PDP đánh giá từng action. Phần `decision` là dữ liệu **từ authorization service**, không đến từ client.

```ts
type Action =
  | "document:read-metadata"
  | "document:read-content"
  | "document:read-private-notes"
  | "document:update-content"
  | "document:approve"
  | "document:share";

type Principal = {
  id: string;
  active: boolean;
  sessionId: string;
};

type DocumentFacts = {
  id: string;
  tenantId: string;
  ownerId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "archived";
  classification: "internal" | "restricted";
  authzVersion: number;
};

type Decision =
  | { effect: "Permit"; policyVersion: string; authzRevision: string }
  | { effect: "Deny"; reason: string }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate"; reason: string };

type DecisionSet = Record<Action, Decision>;

type DocumentViewModel = {
  document: {
    id: string;
    title: string;
    status: DocumentFacts["status"];
    content?: string;
    privateNotes?: string;
  };
  capabilities: {
    canEdit: boolean;
    canApprove: boolean;
    canShare: boolean;
  };
  csrfToken: string;
};
```

**Giới hạn minh họa:** decision set chỉ gồm sáu action của trang này. Các action khác như `delete`, `export`, `transfer-owner` phải có policy riêng, không áp dụng `canEdit` thay thế. `DocumentViewModel` không chứa `tenantId`, owner email, ACL hay full entity trừ khi có nhu cầu được cấp quyền. String optional chỉ là lựa chọn schema; **tính an toàn đến từ logic builder**, không đến từ dấu `?` của TypeScript.

### Phân biệt `Deny` và `Indeterminate`

`Deny` là chính sách xác định không được phép. `NotApplicable` là không có rule phù hợp; theo **deny by default**, không được coi là Permit. `Indeterminate` là không đủ bằng chứng hoặc lỗi khi tính toán; API không nên biến nó thành “không có quyền” một cách im lặng rồi phục vụ trang chứa field chưa xác minh.

## 12. TypeScript: xây view model theo quyết định được phép

```ts
type SafeDocumentMetadata = {
  id: string;
  title: string;
  status: DocumentFacts["status"];
};

type TrustedPageDeps = {
  loadMetadata(tenantId: string, id: string):
    Promise<SafeDocumentMetadata>;
  loadContent(tenantId: string, id: string): Promise<string>;
  loadPrivateNotes(tenantId: string, id: string): Promise<string>;
  issueCsrfToken(sessionId: string): Promise<string>;
};

function permitted(decision: Decision): boolean {
  return decision.effect === "Permit";
}

function hasUnresolvedDecision(ds: DecisionSet): boolean {
  return Object.values(ds).some(
    d => d.effect === "Indeterminate"
  );
}

async function buildDocumentViewModel(
  principal: Principal,
  doc: DocumentFacts,
  ds: DecisionSet,
  deps: TrustedPageDeps
): Promise<DocumentViewModel> {
  if (!permitted(ds["document:read-metadata"])) {
    throw new AccessDenied("READ_METADATA_REQUIRED");
  }
  if (hasUnresolvedDecision(ds)) {
    // Giả định chính sách strict của ví dụ: PIP/PDP lỗi thì
    // không render một view từng phần với các khả năng mơ hồ.
    throw new AuthorizationUnavailable();
  }

  const base = await deps.loadMetadata(doc.tenantId, doc.id);
  const result: DocumentViewModel = {
    document: {
      id: base.id,
      title: base.title,
      status: base.status
    },
    capabilities: {
      canEdit: permitted(ds["document:update-content"]),
      canApprove: permitted(ds["document:approve"]),
      canShare: permitted(ds["document:share"])
    },
    csrfToken: await deps.issueCsrfToken(principal.sessionId)
  };

  if (permitted(ds["document:read-content"])) {
    result.document.content =
      await deps.loadContent(doc.tenantId, doc.id);
  }
  if (permitted(ds["document:read-private-notes"])) {
    result.document.privateNotes =
      await deps.loadPrivateNotes(doc.tenantId, doc.id);
  }
  return result;
}
```

Điều đáng chú ý:

- Khi thiếu `read-content`, builder **không gọi `loadContent`**, thay vì gọi rồi xóa ở cuối.
- Khi thiếu `read-private-notes`, trường `privateNotes` **không tồn tại trong object**; không phải string rỗng có thể phân biệt với dữ liệu thật.
- `canApprove` chỉ điều khiển form ở template, không phải quyền được client mang trở lại để duyệt.
- `hasUnresolvedDecision` là chính sách **strict** của ví dụ; một sản phẩm có thể thiết kế UI degrade riêng cho khả năng phụ, nhưng phải chứng minh không có trường/khả năng chưa được xác minh nào được phép.
- `loadMetadata`, `loadContent`, `loadPrivateNotes` vẫn phải được **scope theo tenant và object**; nguồn dữ liệu phải chống ID/tenant confusion.
- **Độ tươi của chính sách:** đoạn mã chưa tự khóa các permission facts. Nếu revoke/cập nhật ngay lúc render, phải có snapshot/consistency token hoặc cơ chế thời hạn/phản hồi phù hợp.

**Đặc biệt:** Code trên giả định `loadMetadata` chỉ trả field công bố được với quyền metadata. Nếu `title` cũng là field restricted, cần quyết định riêng hoặc trả nhãn thay thế theo policy. Không sao chép toàn bộ entity `...doc` vào object trả template.

## 13. TypeScript: server GET controller có PEP

```ts
// Giả mã Express-like, các dependency chưa được định nghĩa.
async function showDocumentPage(req: Request, res: Response) {
  const requestId = trustedRequestId();
  const principal = await authn.authenticate(req);
  if (!principal || !principal.active) {
    return res.status(401).render("errors/unauthenticated", { requestId });
  }

  const docId = parseDocumentId(req.params.docId);
  const requestedTenantId = parseTenantId(req.params.tenantId);
  if (!docId || !requestedTenantId) {
    return res.status(404).render("errors/not-found", { requestId });
  }

  let doc: DocumentFacts | null;
  let decisions: DecisionSet;
  try {
    // Ví dụ ID document unique toàn cục; lookup composite nếu
    // ID chỉ unique trong tenant.
    doc = await documents.loadFactsByGlobalId(docId);
    if (!doc || doc.tenantId !== requestedTenantId) {
      return res.status(404).render("errors/not-found", { requestId });
    }

    decisions = await authorization.evaluateDocumentActions({
      principal,
      resource: doc,
      actions: [
        "document:read-metadata",
        "document:read-content",
        "document:read-private-notes",
        "document:update-content",
        "document:approve",
        "document:share"
      ]
    });
  } catch {
    return res.status(503).render("errors/unavailable", { requestId });
  }

  const canSeePage = decisions["document:read-metadata"];
  if (canSeePage.effect === "Indeterminate") {
    return res.status(503).render("errors/unavailable", { requestId });
  }
  if (canSeePage.effect !== "Permit") {
    // 404 có thể giúp che sự tồn tại của tài liệu private.
    return res.status(404).render("errors/not-found", { requestId });
  }

  let vm: DocumentViewModel;
  try {
    vm = await buildDocumentViewModel(
      principal, doc, decisions, documentPageDeps
    );
  } catch {
    return res.status(503).render("errors/unavailable", { requestId });
  }

  await auditPageAuthorization({
    requestId,
    principalId: principal.id,
    tenantId: doc.tenantId,
    resourceId: doc.id,
    action: "document:read-metadata",
    outcome: "RENDER_ALLOWED"
  });

  res.setHeader("Cache-Control", "private, no-store");
  return res.status(200).render("documents/show", { vm });
}
```

Đây là **giả mã kiến trúc**, không phải một module chạy độc lập: `Request`, `Response`, repositories, authn, authorization, CSRF, renderer và audit phải được triển khai. Để sử dụng trong production:

1. Parser route ID phải validate input runtime; không dùng client `tenantId` làm authorization authority.
2. `evaluateDocumentActions` phải thực sự kiểm RBAC/ABAC, owner/ACL, tenant, trạng thái, grant/deny, membership và thời điểm theo chính sách.
3. Nếu PIP/PDP lỗi hoặc trả thiếu decision, không tự thay quyết định thiếu bằng `Permit`.
4. Renderer và error templates không được vô tình in `doc` raw, request body, token hoặc stack trace.
5. Nếu audit là nghĩa vụ bắt buộc, failure phải được xử lý theo policy; đừng tiếp tục render dữ liệu nhạy cảm sau khi nghĩa vụ bắt buộc thất bại.
6. Một quyết định `read-metadata` không bảo đảm mọi field trong `vm` được phép; builder phải enforce field decisions như trên.
7. Cần xử lý exception của `res.render`, response streaming và cache layer theo thiết kế; mẫu không trình bày đầy đủ các nhánh này.

## 14. Template minh họa: chỉ dùng authorized view model

Một template Handlebars-like có thể đọc một view model đã được chiếu quyền:

```handlebars
<article>
  <h1>{{vm.document.title}}</h1>
  <p>Trạng thái: {{vm.document.status}}</p>

  {{#if vm.document.content}}
    <section>
      <h2>Nội dung</h2>
      <p>{{vm.document.content}}</p>
    </section>
  {{/if}}

  {{#if vm.document.privateNotes}}
    <aside>
      <h2>Ghi chú riêng</h2>
      <p>{{vm.document.privateNotes}}</p>
    </aside>
  {{/if}}

  {{#if vm.capabilities.canEdit}}
    <a href="/documents/{{vm.document.id}}/edit">Chỉnh sửa</a>
  {{/if}}

  {{#if vm.capabilities.canApprove}}
    <form method="post"
          action="/documents/{{vm.document.id}}/approve">
      <input type="hidden" name="_csrf" value="{{vm.csrfToken}}">
      <button type="submit">Duyệt</button>
    </form>
  {{/if}}

  {{#if vm.capabilities.canShare}}
    <a href="/documents/{{vm.document.id}}/share">Chia sẻ</a>
  {{/if}}
</article>
```

**Cách hiểu đúng:** conditional blocks chỉ quyết định *render gì*, vì view model đã được PEP/PDP/builder giới hạn. Đừng đưa raw entity vào template và hy vọng tất cả các khối `if` sẽ bảo vệ đúng; chỉ một partial sử dụng nhầm field là đủ để lộ dữ liệu.

### Cần phân biệt dữ liệu rỗng với không có quyền

Template trên dùng `{{#if vm.document.content}}`: nếu content là chuỗi rỗng, section không hiện, dù user có permission đọc. Đây là **vấn đề UX/semantics**, không nhất thiết là lỗi bảo mật. Nếu cần hiển thị section trống khi được phép, view model nên có `capabilities.canReadContent` hoặc một discriminated union `contentView: { kind:"allowed", value:string } | { kind:"hidden" }`. Không lấy sự tồn tại của một secret làm cờ quyền.

## 15. Không đưa field nhạy cảm vào hidden form hoặc hydration

Một trang SSR thường có thêm JavaScript. Khi server gửi:

```html
<script id="initial-state" type="application/json">
  {"document":{"id":"doc_a7","privateNotes":"..."}}
</script>
```

thì `privateNotes` đã đến trình duyệt. `type="application/json"` không biến dữ liệu thành bí mật. Tương tự với:

- React/Next.js hydration state.
- Nuxt/Vue payload, Remix loader data.
- Alpine.js `x-data`, Stimulus `data-*`.
- JSON embedded trong `<template>`, `noscript` hoặc comment.
- Hidden input có `role`, `canApprove` hoặc `originalOwnerId`.

### Quy tắc vận chuyển dữ liệu

**Chỉ serialize `DocumentViewModel` đã được cấp quyền**, không serialize `DocumentFacts`/raw ORM entity. Phải escape JSON trong ngữ cảnh HTML/script một cách an toàn (ví dụ tránh chuỗi đóng tag/script breakout), sử dụng phương thức serialize của framework đã được bảo vệ, không tự nối string.

**Output encoding vẫn độc lập với quyền:** Một JSON đã lọc đúng ACL nhưng được nhúng không an toàn vẫn có thể tạo XSS. Ngược lại, JSON escape hoàn hảo vẫn lộ dữ liệu nếu chứa secret không được phép xem.

## 16. Partial, layout, component và helper: chỗ dễ bypass policy

Một trang thường dùng nhiều tầng:

```text
documents/show
  ├── layouts/base
  ├── partials/document-header
  ├── partials/document-actions
  ├── partials/owner-card
  ├── partials/private-notes
  └── partials/recent-activity
```

Nguy cơ: controller bảo vệ phần `document-actions` nhưng `owner-card` hoặc `recent-activity` đọc trực tiếp `rawDocument.ownerEmail`, `auditEvents` hoặc `comment.privateBody` mà không có permission riêng.

### Hai cách tổ chức an toàn

1. **Mỗi partial chỉ nhận DTO nhỏ** đã được phép, ví dụ `ownerCard: { displayName }` nếu người xem có quyền.
2. **Component/helper tự kiểm action/field server-side** khi bắt buộc phải tải thêm dữ liệu, với principal/tenant/resource context đáng tin và PEP rõ ràng.

Không dùng helper toàn cục như:

```handlebars
{{!-- PHẢN MẪU: check role chung, bỏ object và tenant. --}}
{{#if currentUser.isAdmin}}
  {{> private-notes document=rawDocument}}
{{/if}}
```

Thay vào đó, dựng `privateNotes` trong DTO **chỉ sau `document:read-private-notes` Permit** và render partial bằng dữ liệu đã chiếu quyền.

### Include/partial không phải ranh giới authorization tự động

Template engine chỉ lắp HTML. Nó không mặc định biết:

- Actor có membership tại tenant nào.
- Field nào được phép đọc.
- Parent–child relationship có hợp lệ không.
- Chính sách explicit deny hoặc clearance hiện hành.
- Phần view này sẽ được cache cho ai.

Do đó cần quy tắc rõ về **ai tạo view model và partial nào được phép nhận dữ liệu gì**.

## 17. Layout và navigation: khả năng hiển thị không phải quyền

Menu server-rendered thường có:

```handlebars
<nav>
  {{#if vm.navigation.canManageMembers}}
    <a href="/members/manage">Quản lý thành viên</a>
  {{/if}}
  {{#if vm.navigation.canViewBilling}}
    <a href="/billing">Thanh toán</a>
  {{/if}}
</nav>
```

Cách dùng đúng: các capability này phải gắn **tenant hiện tại đã xác minh** và quyền chức năng. Tuy vậy:

- Người dùng có thể tự nhập URL không có trong menu.
- Form và API của `/members/manage`/`/billing` vẫn phải tự enforce.
- Menu cache cho tenant A không được reuse khi user chuyển sang tenant B.
- Role `tenant_admin@org_a` không tự hiển thị menu admin của `org_b`.
- Quyền vào trang cấu hình không tự cấp quyền thực hiện mọi mutation trong trang.

**Đừng coi “menu ẩn nên endpoint không ai gọi” là một chính sách bảo mật.**

## 18. Form action: request xử lý phải tự kiểm lại toàn bộ policy

Đây là điểm quan trọng nhất: khi template render form Approve cho Bob lúc `t0`, Bob có thể gửi form sau khi:

- Role reviewer bị thu hồi.
- Tài liệu đã được approve hoặc archive bởi người khác.
- Bob mất membership tenant.
- Document chuyển owner/tenant.
- Chính sách SoD/ABAC thay đổi.
- MFA của Bob không còn thỏa.

Phải check lại **POST action** theo trạng thái mới. Template có chứa CSRF token hợp lệ cũng không thay permission.

### PEP cho POST Approve

```ts
// Giả mã TypeScript; không phải chương trình độc lập.
async function approveDocument(req: Request, res: Response) {
  const requestId = trustedRequestId();
  const principal = await authn.authenticate(req);
  if (!principal || !principal.active) {
    return res.status(401).render("errors/unauthenticated", { requestId });
  }
  if (!await csrf.verify(req, principal.sessionId)) {
    return res.status(403).render("errors/forbidden", { requestId });
  }

  const docId = parseDocumentId(req.params.docId);
  if (!docId || !isAllowedApproveForm(req.body)) {
    return res.status(400).render("errors/invalid-request", { requestId });
  }

  let doc: DocumentFacts | null;
  let decision: Decision;
  try {
    doc = await documents.loadFactsByGlobalId(docId);
    if (!doc) return res.status(404).render("errors/not-found", { requestId });
    decision = await authorization.evaluateAction({
      principal, action: "document:approve", resource: doc
    });
  } catch {
    return res.status(503).render("errors/unavailable", { requestId });
  }

  if (decision.effect !== "Permit") {
    await auditAuthorizationDecision({
      requestId, principalId: principal.id,
      action: "document:approve", resourceId: doc.id,
      tenantId: doc.tenantId, effect: decision.effect,
      enforcementOutcome: "NOT_EXECUTED"
    });
    if (decision.effect === "Indeterminate") {
      return res.status(503).render("errors/unavailable", { requestId });
    }
    return res.status(404).render("errors/not-found", { requestId });
  }

  // Service phải guard role/grant/state/tenant/SoD ở commit.
  const outcome = await documentCommands.approveWithGuards({
    principalId: principal.id,
    documentId: doc.id,
    verifiedTenantId: doc.tenantId,
    expectedVersion: doc.authzVersion,
    expectedAuthzRevision: decision.authzRevision,
    requestId
  });

  if (!outcome.committed) {
    return res.status(409).render("errors/state-changed", { requestId });
  }
  return res.redirect(303, "/documents/" + doc.id);
}
```

**Đoạn mã minh họa, còn các dependency chưa định nghĩa.** `isAllowedApproveForm` phải reject/ignore field như `approvedBy`, `status`, `tenantId`, `isAdmin`. Với route có tenant ở path, phải kiểm path khớp **tenant thật**. Cần xử lý exception của transaction/audit/outbox, bảo vệ response sau redirect và áp dụng CSRF thích hợp với phương thức session. `outcome.committed` chỉ đáng tin nếu command thực sự có atomic guard/consistency semantics.

### Không trộn read permission với action permission

Mẫu trên dùng `document:approve`, **không** dùng `document:read-metadata`. Việc server từng render trang hoặc form không phải bằng chứng rằng actor có thể duyệt tại thời điểm POST.

## 19. Transaction, revision và TOCTOU sau khi đã kiểm quyền

```text
t0: GET render form approve cho Bob
t1: POST bắt đầu, PDP trả Permit
t2: Admin thu hồi role Bob; document đổi trạng thái
t3: Service ghi approved bằng UPDATE WHERE id=? 
```

Chỉ kiểm policy trước POST mà không bảo vệ thời điểm commit có thể tạo **time-of-check/time-of-use (TOCTOU)**. Một pattern cho trạng thái tài liệu:

```sql
-- Minh họa DB guard, không tự thay thế kiểm membership/SoD/MFA.
UPDATE documents
SET status = 'approved',
    approved_by = :verified_principal_id,
    authz_version = authz_version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'submitted'
  AND creator_id <> :verified_principal_id
  AND authz_version = :expected_authz_version
RETURNING id, tenant_id, status, authz_version;
```

Nếu `UPDATE` trả 0 dòng, không coi thao tác thành công. Nhưng SQL trên **chưa chứng minh reviewer role/MFA còn hiệu lực tại commit**. Các nguồn quyền có thể thay đổi độc lập với `documents.authz_version`; cần snapshot/lock/consistency token hoặc recheck theo yêu cầu revoke của sản phẩm.

### Audit/outbox nhất quán

Event `document.approved` không nên được gửi trước khi transaction commit hoặc thiếu cơ chế outbox/reconciliation. Một request `403` nhưng DB hay queue đã thay đổi là thất bại enforcement. Audit cần tách **decision** và **business outcome**, không đồng nhất “PDP Permit” với “đã commit”.

## 20. Form hidden input, readonly và mass assignment

Template có thể render:

```html
<form method="post" action="/documents/doc_a7/update">
  <input name="title" value="Đề xuất hợp đồng">
  <input type="hidden" name="ownerId" value="user_alice">
  <input type="hidden" name="tenantId" value="org_a">
  <input type="hidden" name="status" value="submitted">
  <button type="submit">Lưu</button>
</form>
```

**Không được** xem các giá trị hidden/read-only là bất biến. Client có thể gửi `ownerId=user_minh` hoặc `status=approved`, kể cả khi input không hiện trong UI.

Tại server:

- Parse body vào DTO **allowlist** cho action `document:update-title`, ví dụ chỉ `title`.
- Lấy `tenantId`, `ownerId` và `status` từ repository/server workflow, không từ hidden inputs.
- Kiểm **field-level** trên các field cho phép thay đổi.
- Reject unknown fields hoặc bỏ qua theo contract có kiểm soát; không truyền nguyên body vào ORM.
- Khi cần optimistic concurrency, client có thể gửi `version` như thông tin đối chiếu, nhưng server phải xác minh version và policy hiện hành — version **không** phải permission.

`readonly`, `disabled`, hidden input và client-side validator là lớp UX/validation; **không khóa được dữ liệu ở server**.

## 21. Error page, partial fallback và đường đi ngoại lệ

Lỗi có thể làm lộ dữ liệu ngay cả khi trang chính được kiểm soát:

```text
GET /documents/doc_private
  -> PEP Deny
  -> error renderer nhận rawDocument
  -> template lỗi in "Document doc_private thuộc org_b..."
```

Cần đảm bảo:

1. `403/404` không render raw resource/ACL/tenant/owner nếu caller chưa được biết.
2. `500/503` không chứa stack trace, serialized view context, token, SQL hay internal IDs bí mật.
3. Error partial, layout, flash message, breadcrumbs và recent activity cũng không rò metadata.
4. Đối với object private, API có thể trả `404` cho cả không tồn tại và thiếu quyền theo contract, không dùng message phân biệt quá chi tiết.
5. `Indeterminate`/PIP timeout không làm code nhảy sang template fallback “render everything” hoặc dùng stale `isAdmin`.

**Không** để lỗi template engine được xử lý bằng cách render trang đầy đủ với raw model để “khỏi gián đoạn người dùng”.

## 22. Caching HTML, template fragment và CDN là một phần của authorization

Với SSR, kết quả HTML thường chứa:

- Principal, tenant đang xem và tên người dùng.
- Nút/form phụ thuộc role/action.
- Title/metadata/content theo ACL.
- CSRF token gắn với session hoặc request.
- Inline hydration state, signed download link.

Một cache key chỉ dùng URL:

```text
GET /documents/doc_a7
cache key = "/documents/doc_a7"

Bob có quyền reviewer → cache HTML có form Approve.
Minh viewer → nhận lại HTML của Bob nếu cache dùng chung.
```

Nếu cache còn chứa content private/CSRF token, đây có thể là **rò rỉ dữ liệu và session context**, không chỉ “nút hiển thị nhầm”.

### Các lớp cache cần xem xét

| Cache | Rủi ro | Biện pháp |
| --- | --- | --- |
| Server response cache | Dùng HTML của principal khác | Scope theo principal/tenant/permission hoặc không cache private |
| Fragment/partial cache | Khối private-notes/toolbar bị tái sử dụng | Key đúng authority context hoặc phân quyền khi đọc fragment |
| Reverse proxy/CDN | HTML riêng tư bị lưu công khai | `Cache-Control: private, no-store` khi phù hợp, cấu hình edge rõ |
| Template component cache | Helper nhận global mutable user context | Isolation mỗi request, không reuse view model |
| Hydration/SSG/ISR | Static HTML chứa dữ liệu user-specific | Không pre-render public nội dung riêng tư; kiểm boundary khi dùng SSR |
| Authorization decision cache | `Permit` cũ sau revoke | Revision, expiry, invalidation và consistency |

**`Vary: Cookie` không phải giải pháp tổng quát** cho dữ liệu riêng tư; proxy/CDN có thể có quy tắc riêng và cookie có thể gây sai khác. Với trang nhạy cảm, `private, no-store` là lựa chọn thận trọng, nhưng vẫn cần kiểm server-side fragment cache.

### Cần test thứ tự user/tenant

1. Bob tải trang, Minh tải cùng URL ngay sau đó.
2. Minh tải trước, Bob tải sau.
3. Bob ở tenant A, sau đó chuyển sang tenant B trong cùng session.
4. Quyền bị revoke giữa lần render đầu và lần render cached.

Không được tái sử dụng HTML hoặc capability gây lộ nội dung/metadata, và form cũ dù còn trên trình duyệt cũng không được mở quyền ở endpoint POST.

## 23. SSR hydration và server components: boundary vẫn tồn tại

Trong một ứng dụng hiện đại, trang có thể được render ở server rồi hydrate trên client. **SSR không khiến client đáng tin**:

- Loader/server component phải kiểm quyền trước khi trả dữ liệu.
- Server action/mutation phải kiểm lại action/resource và session **tại lúc thực thi**.
- Props serialized/hydration phải là **authorized DTO**, không phải raw ORM entity.
- Cấu trúc component có thể được bundle cho mọi người; ẩn một menu không phải bảo mật route.
- Incremental static regeneration/edge rendering cần phân biệt trang public với user-specific.
- Prefetch, streaming SSR và suspense không được phát segment private trước khi permission sẵn sàng.

### Streaming response đặc biệt nguy hiểm

Nếu server bắt đầu stream HTML chứa title/privateNotes trước khi PIP hoàn thành, không thể “thu hồi bytes” đã gửi sau khi phát hiện `Deny`. Vì vậy nên:

1. Kiểm quyền **trước khi phát chunk nhạy cảm**.
2. Định nghĩa boundary per segment/partial.
3. Khi authorization indeterminate, **không stream nội dung private** rồi gửi thông báo lỗi ở phần HTML sau.
4. Bảo vệ early hints, preload URLs, response headers và metadata nếu chúng có thể tiết lộ resource.

## 24. Email template, print view, PDF và export cũng cần policy

Server-side templates không chỉ render trang web. Cùng dữ liệu có thể xuất qua:

```text
GET  /documents/doc_a7/print
POST /documents/doc_a7/email
POST /documents/doc_a7/export
GET  /exports/job_42/download
```

**Đừng dùng quyền `document:read-metadata` để xuất full content hoặc private notes.**

- **Print view:** xác minh `document:print` hoặc quyền đọc nội dung theo policy, DTO chỉ chứa field được phép.
- **Email:** người yêu cầu gửi, người nhận, tenant, audience và nội dung được phép phải được xác minh; template email không tự quyết recipient có quyền xem.
- **PDF export:** có thể là artifact chứa dữ liệu nhạy cảm lâu dài; cần permission export, field projection và kiểm người tải.
- **Preview/thumbnail:** không bỏ qua ACL của tài liệu gốc.
- **Async job:** kiểm khi enqueue, khi execute theo policy và khi download output.
- **Scheduled digest:** workload identity và danh sách người nhận phải có phạm vi/permission thích hợp; không dùng admin service token làm quyền xem của mọi người nhận.

Nếu hệ thống dùng cùng một raw entity để render trang và PDF, phải bảo đảm PDF renderer **không nhận thêm field** chỉ vì chạy ở backend.

## 25. SoD, ABAC và trạng thái nghiệp vụ trong template policy

Trong ví dụ:

```text
GET page:
  metadata có thể được xem dù document đang submitted.

document:approve:
  reviewer@tenant thật
  AND status=submitted
  AND reviewer != creator
  AND MFA đủ
  AND no applicable deny

document:read-private-notes:
  ACL/owner + classification/clearance phù hợp
```

Điều đó có nghĩa:

| Actor | Được xem title? | Xem private notes? | Thấy form Approve? |
| --- | --- | --- | --- |
| Alice, owner/creator | Có | Theo field permission | Không nếu cấm tự duyệt |
| Bob, reviewer cùng tenant | Có | Không mặc định | Có thể, khi thỏa SoD/MFA/state |
| Minh, viewer có ACL metadata | Có | Không | Không |
| Lan, reviewer tenant B | Không với doc private A | Không | Không |
| Người chưa xác thực | Không | Không | Không |

**Quyền để render form không thay action endpoint:** Bob có thể thấy form lúc state là `submitted`, nhưng khi form được submit state có thể đã `approved`. Endpoint phải bảo vệ workflow state tại commit.

## 26. Audit decision và outcome khi render web

Một audit event gợi ý:

```json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req_318",
  "principalId": "user_bob",
  "tenantId": "org_a",
  "resourceType": "document",
  "resourceId": "doc_a7",
  "action": "document:read-metadata",
  "effect": "Permit",
  "policyVersion": "docs-policy-v6",
  "authzRevision": "acl-218",
  "enforcementOutcome": "RENDER_ALLOWED"
}
```

Với POST approve, audit thêm quyết định `document:approve` và kết quả `COMMITTED`, `REJECTED` hoặc `ROLLED_BACK` chính xác, không coi một `Permit` tự đồng nghĩa mutation thành công.

**Không log** full view model, access token, CSRF token, HTML chứa secret, cookie hoặc body nhạy cảm. Audit và log phải có quyền xem riêng theo tenant và nhiệm vụ; đừng cho admin thao tác nghiệp vụ tự ý xóa bằng chứng liên quan.

### Quyền cũng áp dụng với audit-view template

Một admin có quyền duyệt tài liệu không tự có quyền xem lịch sử truy cập, email của các actor hoặc ghi chú bảo mật. Trang `/documents/doc_a7/audit` phải có policy riêng và chỉ render field audit mà actor được phép biết.

## 27. Ma trận kiểm thử server-side template policy

Kiểm thử phải bao gồm **cả response HTML** lẫn **endpoint POST**, với principal và tenant khác nhau. Dữ liệu test là giả lập trong môi trường được phép; đừng thử trên hệ thống hay dữ liệu ngoài phạm vi.

| # | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | Alice owner xem trang doc_a7 | Metadata đúng scope hiển thị |
| 2 | Minh viewer có ACL metadata xem doc_a7 | Có title, không có privateNotes |
| 3 | Lan reviewer@org_b mở doc_a7@org_a | Không render dữ liệu A |
| 4 | Anonymous GET trang private | 401 hoặc redirect login an toàn |
| 5 | Principal có role ở tenant khác | Không áp role sai tenant |
| 6 | Actor có `read-metadata` nhưng không `read-content` | Không đưa content vào HTML |
| 7 | Actor có `read-content` nhưng không `read-private-notes` | Không nhúng ghi chú riêng |
| 8 | Private note có trong HTML comment | Test FAIL: metadata leak |
| 9 | Private note có trong `data-*` attribute | Test FAIL |
| 10 | Private note nằm trong hidden input | Test FAIL |
| 11 | Secret nằm trong hydration/inline JSON | Test FAIL |
| 12 | Template đã escape secret nhưng vẫn in cho viewer | Test FAIL về authorization |
| 13 | Raw ORM entity truyền vào layout/partial | Kiểm test serializer/field leak |
| 14 | Partial owner-card lộ owner email | Chỉ trả nếu field permission Permit |
| 15 | Breadcrumb/sidebar hiện tên doc ngoài quyền | Không rò metadata |
| 16 | Error page in resource tenant/ACL sau Deny | Không rò dữ liệu |
| 17 | Template engine error in view context/stack trace | Không tiết lộ secret/PII |
| 18 | Reviewer hợp lệ thấy form Approve | Positive render UI |
| 19 | Viewer không thấy form Approve | UI được render đúng capability |
| 20 | Viewer tự POST approve dù form bị ẩn | Server Deny, không side effect |
| 21 | Viewer tự sửa HTML để thêm form | Server Deny |
| 22 | Form có CSRF token hợp lệ nhưng thiếu quyền approve | Server Deny |
| 23 | Form thiếu/CSRF token sai nhưng user có role | Chặn theo CSRF policy |
| 24 | Reviewer bị revoke sau render form | POST Deny theo quyền hiện hành |
| 25 | Document đổi state sau render form | Không commit approve ở state sai |
| 26 | Reviewer là creator, cố tự approve | SoD Deny |
| 27 | Reviewer ở tenant B POST doc A | Không dùng quyền B ở A |
| 28 | Body gửi `approvedBy`/`isAdmin` giả | Không nâng quyền/mạo danh |
| 29 | PATCH gửi `status=approved` dù chỉ được đổi title | Mass assignment bị chặn |
| 30 | Render hidden `tenantId` rồi client sửa | Server vẫn dùng tenant thật |
| 31 | Quyền `edit` không cho `share`/`transfer-owner` | Không suy action rộng |
| 32 | PIP/PDP lỗi khi tải quyết định field | Không render secret từ fallback |
| 33 | Một decision `NotApplicable` | Không mặc định `Permit` |
| 34 | Server bắt đầu stream private chunk trước check | Test FAIL |
| 35 | SSR hydration serialize raw entity | Test FAIL |
| 36 | HTML response cache dùng chung Bob/Minh | Không phát trang Bob cho Minh |
| 37 | Fragment cache privateNotes dùng chung | Không lộ content |
| 38 | CDN cache trang private công khai | Không lưu/phục vụ sai scope |
| 39 | User chuyển tenant trong cùng session | Menu/partial theo đúng tenant mới |
| 40 | Revoke ACL nhưng HTML cache còn Permit | Tuân TTL/invalidation/freshness contract |
| 41 | GraphQL/REST action được gọi ngoài SSR form | Enforcement tương đương |
| 42 | Export/print dùng raw document | Không xuất field ngoài quyền |
| 43 | Email template gửi privateNotes tới người không được phép | Không gửi |
| 44 | Preview/thumbnail/download bypass quyền | Bị chặn tương ứng |
| 45 | Job enqueue trước revoke, execute sau revoke | Worker xử lý quyền theo policy |
| 46 | API POST trả 403 nhưng DB status đổi | Test FAIL vì side effect |
| 47 | API POST trả 403 nhưng queue/outbox đã phát | Test FAIL |
| 48 | Audit ghi `Permit` nhưng transaction rollback | Không ghi nhầm COMMITTED |
| 49 | Router alias/legacy admin action không có UI | Vẫn kiểm đúng action |
| 50 | `GET /audit` trên doc dù có content permission | Check permission đọc audit riêng |
| 51 | GET được metadata khi content không được phép | View model tách field an toàn |
| 52 | Renderer dùng triple-stash raw HTML với user input | Test XSS/context encoding riêng |

**Lưu ý:** Kiểm thử authorization và XSS là **hai nhóm kiểm soát khác nhau**. Test số 52 tập trung output encoding: Handlebars `{{{rawHtml}}}` có thể bỏ escaping nếu dùng sai. Dù policy cho user đọc content, HTML vẫn phải được encode/sanitize đúng ngữ cảnh; ngược lại, một text được escape hoàn hảo vẫn là leak nếu không có quyền đọc.

## 28. Test tích hợp TypeScript: HTML không chứa field cấm

Các đoạn dưới đây là giả mã test runner; `api`, `fixture`, `testDb` và `testOutbox` đại diện dependency của ứng dụng.

```ts
test("metadata-only viewer sees no private field in SSR HTML", async () => {
  await fixture.seedDocument({
    tenantId: "org_a",
    id: "doc_a7",
    privateNotes: "PRIVATE_NOTES_TEST_MARKER"
  });
  await fixture.allowMetadataOnly("user_minh", "org_a", "doc_a7");

  const response = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_minh" }
  );

  expect(response.status).toBe(200);
  expect(response.text).toContain("Đề xuất hợp đồng");
  expect(response.text).not.toContain("PRIVATE_NOTES_TEST_MARKER");
  expect(response.text).not.toContain("data-private-notes=");
  // Hydration có thể tồn tại, nhưng không được mang field bí mật.
  expect(response.text).not.toContain('"privateNotes":"PRIVATE_NOTES_TEST_MARKER"');
});
```

**Không chỉ dùng CSS selector** để kiểm section có bị ẩn không. Assert **toàn bộ response body**, bao gồm script, comment, HTML source. Nếu test render fixture không có privateNotes thì assertion “không chứa marker” vô nghĩa; cần seed marker có thật bằng test admin fixture.

### Test endpoint vẫn Deny dù form không được render

```ts
test("viewer cannot approve by direct POST", async () => {
  const before = await testDb.readDocumentAsFixtureAdmin(
    "org_a", "doc_a7"
  );
  const outboxBefore = await testOutbox.countEvents(
    "org_a", "doc_a7", "document.approved"
  );

  const response = await api.post(
    "/documents/doc_a7/approve",
    { _csrf: await fixture.validCsrfFor("user_minh") },
    { as: "user_minh" }
  );

  expect([403, 404]).toContain(response.status);
  expect(await testDb.readDocumentAsFixtureAdmin(
    "org_a", "doc_a7"
  )).toEqual(before);
  expect(await testOutbox.countEvents(
    "org_a", "doc_a7", "document.approved"
  )).toBe(outboxBefore);
});
```

Test trên cố ý dùng **CSRF hợp lệ** để không dừng ở CSRF trước khi kiểm authorization; như vậy mới phát hiện thiếu `document:approve`. Nếu một test luôn nhận 403 do CSRF không hợp lệ, nó có thể pass giả ngay cả khi endpoint không kiểm quyền.

### Test đối chứng dương

```ts
test("eligible reviewer sees Approve and can submit", async () => {
  await fixture.resetSubmittedDocument("org_a", "doc_a7");
  await fixture.makeReviewerWithRecentMfa("user_bob", "org_a");

  const page = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_bob" }
  );
  expect(page.status).toBe(200);
  expect(page.text).toContain("Duyệt");

  const csrfToken = fixture.extractCsrfFromAuthorizedPage(page);
  const submit = await api.post(
    "/documents/doc_a7/approve",
    { _csrf: csrfToken },
    { as: "user_bob" }
  );
  expect([200, 303]).toContain(submit.status);
  const doc = await testDb.readDocumentAsFixtureAdmin(
    "org_a", "doc_a7"
  );
  expect(doc.status).toBe("approved");
});
```

**Mỗi test cần fixture độc lập:** sau test reviewer duyệt thành công, tài liệu đổi trạng thái. Nếu chạy lại test viewer mà không reset, endpoint có thể Deny vì `status != submitted` thay vì thiếu role. Kiểm tra decision reason qua audit test nội bộ khi cần, không tiết lộ lý do chi tiết ra public response.

## 29. Test cache, fallback và thay đổi quyền

```ts
test("SSR page is not reused across principals", async () => {
  await fixture.seedDocument({
    tenantId: "org_a", id: "doc_a7",
    privateNotes: "PRIVATE_NOTES_TEST_MARKER"
  });
  await fixture.allowPrivateNotes("user_alice", "org_a", "doc_a7");
  await fixture.allowMetadataOnly("user_minh", "org_a", "doc_a7");

  const ownerPage = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_alice" }
  );
  expect(ownerPage.status).toBe(200);
  expect(ownerPage.text).toContain("PRIVATE_NOTES_TEST_MARKER");

  const viewerPage = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_minh" }
  );
  expect(viewerPage.status).toBe(200);
  expect(viewerPage.text).not.toContain("PRIVATE_NOTES_TEST_MARKER");
});

test("indeterminate authorization never falls back to raw template", async () => {
  await fixture.seedDocument({
    tenantId: "org_a", id: "doc_a7",
    privateNotes: "PRIVATE_NOTES_TEST_MARKER"
  });
  await fixture.makeAuthorizationSourceUnavailable();
  const page = await api.get(
    "/tenants/org_a/documents/doc_a7",
    { as: "user_minh" }
  );
  expect(page.status).toBe(503); // Contract lỗi an toàn.
  expect(page.text).not.toContain("PRIVATE_NOTES_TEST_MARKER");
  expect(page.text).not.toContain("DocumentFacts");
});
```

Test thứ hai yêu cầu `503` theo API contract của ví dụ và xác minh response lỗi **không** phục vụ dữ liệu private. Một `500` không mong muốn có thể che bug và không tự là kết quả test tốt. Các fixture lỗi phải được khôi phục sau mỗi test để không ảnh hưởng test khác.

## 30. Bài tập tình huống và lời giải

### Tình huống A — Template giấu nút, endpoint cho duyệt

Trang của Minh không render form Approve vì `canApprove=false`. Tuy nhiên, `POST /documents/doc_a7/approve` chỉ yêu cầu đã đăng nhập và vẫn duyệt thành công.

**Đáp án:** Template condition chỉ là UX. Đây là lỗi function/object authorization. Endpoint phải kiểm `document:approve` với tenant, object, SoD, trạng thái và context hiện hành **trước mutation**; negative test cần assert DB/outbox không đổi.

### Tình huống B — Notes bị giấu bằng CSS

Template luôn render privateNotes nhưng đặt `style="display:none"` cho viewer. Có bảo vệ dữ liệu không?

**Đáp án:** Không. Secret đã nằm trong HTML gửi đến client. View model builder phải **không nạp/không đưa privateNotes** vào response nếu actor thiếu `read-private-notes`.

### Tình huống C — Nội dung không hiện nhưng hydration vẫn có

SSR đã bỏ section private-notes nhưng `window.__INITIAL_DATA__` vẫn serialize raw entity. Đây là lỗi gì?

**Đáp án:** Field-level authorization leak qua hydration. Cả template HTML và JSON serialized phải dùng **authorized view model**, không raw entity. Đồng thời escape JSON đúng ngữ cảnh để tránh XSS.

### Tình huống D — Role admin ở tenant khác

Minh là admin org_a, viewer org_b. Server render trang tài liệu org_b và kiểm `principal.roles.includes("admin")` để hiện nút Transfer owner. Đúng không?

**Đáp án:** Sai. Admin role phải có **tenant scope**, action riêng và object policy. Quyền admin org_a không cho phép transfer tài liệu org_b; ngay cả admin cùng tenant cũng chỉ được action mà policy cho phép.

### Tình huống E — Form được render từ hôm qua

Bob thấy nút Approve hôm qua; sáng nay role bị thu hồi nhưng tab vẫn mở. Bob submit form có CSRF token còn hợp lệ.

**Đáp án:** Endpoint phải tái xác minh quyền ở thời điểm POST. CSRF hợp lệ không tạo `Permit`. Với yêu cầu revoke tức thời, phải có freshness/guard phù hợp; không tin capability từ GET.

### Tình huống F — Partial cache bị trộn

Trang Bob có partial `private-notes`, server cache fragment theo `documentId`. Minh mở cùng trang và được ghép fragment từ cache Bob.

**Đáp án:** Đây là cross-principal data leak. Không cache private fragment theo document ID chung; scope cache theo authority context được chứng minh hoặc dùng `no-store`/authorization guard khi phục vụ fragment.

### Tình huống G — Template in lỗi chi tiết

Khi PDP trả Deny, error template hiển thị `"Document doc_a7 thuộc org_a, owner Alice"` cho Lan ở org_b. Có vấn đề gì?

**Đáp án:** Có thể là metadata leak. Dùng phản hồi `403/404` phù hợp và error DTO tối thiểu; audit nội bộ ghi lý do riêng, không công bố resource/owner ngoài quyền.

### Tình huống H — PDF in khác trang web

Trang web giấu privateNotes đúng policy, nhưng PDF export dùng raw entity và chứa toàn bộ notes. Có thể chỉ sửa template HTML không?

**Đáp án:** Không. PDF/export là đường đọc dữ liệu riêng; phải kiểm permission export/content/field và dùng projection tương ứng. Hệ thống không được xem file export là “chạy nội bộ nên có toàn quyền”.

### Tình huống I — Audit bị nhầm với kết quả

PDP trả `Permit` cho Bob khi approve, nhưng transaction bị rollback vì document đã archived. Audit ghi `document.approved COMMITTED`. Sai ở đâu?

**Đáp án:** `Permit` là quyết định quyền, không phải commit outcome. Cần ghi business event sau commit hoặc qua outbox nhất quán; rollback không được gắn nhãn approved thành công.

## 31. Checklist triển khai Server-side template policy

- [ ] Template chỉ nhận view model/DTO đã được cấp quyền, không nhận raw ORM entity?
- [ ] GET trang private có PEP trước render, kiểm subject/action/resource/tenant thật?
- [ ] Mỗi field content/notes/ownerEmail/audit có chính sách đọc riêng khi cần?
- [ ] Template condition được dùng cho UX, **không** làm bằng chứng cấp quyền POST?
- [ ] Permission action được đánh giá riêng cho Edit/Approve/Share/Export/Delete/Transfer?
- [ ] Actor/tenant/owner/ACL/ABAC/SoD đến từ PIP server đáng tin, không từ header/body?
- [ ] Không đưa secret vào hidden input, CSS-hidden section, HTML comment, `data-*` hoặc hydration JSON?
- [ ] Output encoding/auto-escape được áp dụng đúng ngữ cảnh; tránh triple-stash/raw HTML tùy tiện?
- [ ] Layout/partials/helpers/nested components chỉ nhận dữ liệu đúng field permission?
- [ ] Menu/navigation theo tenant thật, nhưng route/API vẫn enforce riêng?
- [ ] Form POST có CSRF defense phù hợp **và** authorization theo action hiện hành?
- [ ] Body được validate và allowlist; không mass assign `status`, `role`, `ownerId`, `tenantId`?
- [ ] Server transaction/guard chống TOCTOU/revoke/state change sau render hoặc PDP check?
- [ ] `Deny`/`NotApplicable`/`Indeterminate` không bao giờ thành `Permit` hoặc fallback raw template?
- [ ] Error page/404/503 không rò tên, owner, tenant, ACL hoặc token?
- [ ] Streaming SSR không gửi chunk private trước khi authorization hoàn tất?
- [ ] HTML/fragment/CDN cache có scope principal/tenant/permission phù hợp hoặc không cache private?
- [ ] Template email/print/PDF/export/preview và worker sử dụng chính sách đọc/field riêng?
- [ ] Audit phân biệt decision và outcome, không ghi token/secret/full HTML?
- [ ] Integration tests kiểm **raw HTML**, script/hydration, hidden field, form POST, side effects và cache?
- [ ] Test có positive controls, role sai tenant, revoke giữa GET/POST, PIP timeout và concurrent update?

## 32. Kết luận

**Server-side template policy** không đơn giản là đặt một điều kiện `if (isAdmin)` trong HTML. Một ứng dụng web an toàn phải **xác thực principal**, lấy **tenant/resource thật**, đánh giá RBAC/ABAC/owner/ACL/field permission qua PIP/PDP đáng tin, rồi **chiếu thành view model chỉ chứa dữ liệu được phép** trước khi render. Điều kiện template giúp UI phù hợp với quyền nhưng **không thay thế PEP cho form, API, server action, worker hay download**.

Khi kết hợp **field projection, contextual escaping, action-specific checks, CSRF defense, transaction/TOCTOU guards, cache isolation, streaming boundaries, audit và kiểm thử response HTML lẫn side effects**, hệ thống vừa giảm rò rỉ thông tin qua server-rendered page vừa chống thao tác trái quyền. Đây là cách áp dụng **least privilege**, **deny by default**, **fail closed** và **tenant isolation** xuyên suốt vòng đời phân quyền của web application.
