# Resource matcher: so khớp tài nguyên trong ngôn ngữ chính sách phân quyền

Khi viết một quy tắc “biên tập viên được sửa tài liệu trong dự án của mình”, phần khó không chỉ là kiểm tra vai trò `editor`. Hệ thống phải xác định **“tài liệu nào?”**, tài liệu thuộc **tenant, dự án và phạm vi tài nguyên nào**, rồi so khớp chính xác với selector mà chính sách mô tả. Một bộ so khớp sai có thể làm người dùng đọc tài liệu của tenant khác, sửa đối tượng ngoài phạm vi hoặc kế thừa quyền từ một thư mục không liên quan.

**Resource matcher** là thành phần đánh giá xem **một tài nguyên đã được xác minh** có nằm trong tập tài nguyên mà một quy tắc chính sách nhắm đến hay không. Kết quả matching là điều kiện đầu vào của quyết định authorization, **không phải sự cho phép truy cập tự thân**.

Bài thuộc chương **Policy language** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Người học áp dụng mô hình **subject – action – resource – context**, phân biệt xác thực với phân quyền, kết hợp RBAC/ABAC, quyền cấp đối tượng và tenant, cưỡng chế phía server, kiểm toán và kiểm thử các đường vượt quyền như IDOR/BOLA.

## 1. Bài toán: một quy tắc có thể “khớp” nhầm tài nguyên

Một hệ thống quản lý tài liệu có dữ liệu:

| Tài nguyên | Tenant | Dự án | Owner | Trạng thái |
|---|---|---|---|---|
| `doc-101` | `tenant-A` | `project-8` | An | draft |
| `doc-102` | `tenant-A` | `project-9` | Bình | draft |
| `doc-103` | `tenant-B` | `project-8` | Cường | draft |

Chính sách cần cho phép editor của `project-8` trong `tenant-A` sửa bản nháp do họ sở hữu. Nếu matcher chỉ so sánh:

~~~typescript
// Sai: projectId có thể trùng giữa tenant.
return resource.projectId === "project-8";
~~~

thì `doc-103` ở tenant B cũng có vẻ khớp. Nếu matcher chỉ dựa vào URL `/tenants/tenant-A/documents/doc-103`, một tài liệu thật thuộc B có thể bị gán sai phạm vi A. Nếu matcher coi mọi chuỗi có tiền tố `/projects/8` là dự án 8, nó có thể khớp nhầm `/projects/80`.

Các sai sót này xảy ra **trước cả khi đánh giá role**. Dù hệ thống có kiểm tra `editor`, sai tập tài nguyên đồng nghĩa sai giới hạn quyền.

Ba câu hỏi cần tách rõ:

1. **Resource resolution:** request đang chỉ tới tài nguyên nào *trong dữ liệu thật*?
2. **Resource matching:** tài nguyên đó có nằm trong tập mà rule nhắm tới không?
3. **Authorization decision:** chủ thể có quyền thực hiện action trên tài nguyên đã khớp theo toàn bộ RBAC/ABAC/context không?

## 2. Hợp đồng của một resource matcher

Một mô hình đơn giản:

~~~text
match(selector, trustedResource, trustedContext) -> true | false

authorize(subject, action, trustedResource, trustedContext, policies)
    -> ALLOW | DENY
~~~

`selector` mô tả tập tài nguyên của một quy tắc (ví dụ “các document trực thuộc project-8 ở tenant-A”). `trustedResource` là descriptor được **server lấy từ nguồn có thẩm quyền**. `trustedContext` chứa tenant và các thuộc tính ngữ cảnh đã được xác minh.

### Các thành phần của descriptor

| Trường | Ví dụ | Nguồn |
|---|---|---|
| `type` | `document` | Loại thực thể từ domain/repository |
| `id` | `doc-101` | ID canonical từ bản ghi |
| `tenantId` | `tenant-A` | Khóa ngoại/ràng buộc sở hữu trong DB |
| `projectId` | `project-8` | Quan hệ từ bản ghi, có kiểm tra tenant |
| `ownerId` | `user-An` | Cột owner hoặc quan hệ ACL |
| `status` | `draft` | Trạng thái hiện hành |
| `classification` | `internal` | Thuộc tính ABAC được quản lý |
| `version` | `9` | Phiên bản dữ liệu để phát hiện thay đổi |

**ID do client gửi chỉ là đầu vào tra cứu**, không phải descriptor đáng tin. Client không được tự khai `tenantId`, `ownerId`, `projectId`, `classification` rồi khiến matcher tin vào các giá trị đó.

Một resource matcher tốt cần:

- **Tính xác định:** cùng selector, descriptor và context đã chuẩn hóa cho cùng kết quả.
- **Rõ phạm vi:** matching chính xác tenant, loại và quan hệ tài nguyên.
- **Không mở quyền mặc định:** trường thiếu, giá trị không hợp lệ hoặc selector không được hỗ trợ → không khớp / deny.
- **Không tác dụng phụ:** matcher không thay đổi role, không đọc tài nguyên ngoài quyền chỉ để đoán kết quả.
- **Dễ kiểm thử:** mỗi loại selector có tập ca dương/âm, kể cả đối tượng khác tenant.
- **Khả năng giải thích:** có `matcherId`/phiên bản quy tắc để audit quyết định, không cần đưa thông tin nhạy cảm cho client.

## 3. Các loại selector thường gặp

| Kiểu matcher | Ý nghĩa | Ví dụ | Điều kiện bắt buộc |
|---|---|---|---|
| **Exact** | Một tài nguyên cụ thể | `document:doc-101` | Type, ID và tenant đều đúng |
| **Type-wide** | Tất cả tài nguyên một loại trong phạm vi hợp lệ | Tài liệu của tenant A | Tenant và quyền cấp đối tượng vẫn phải xét |
| **Project scope** | Tài liệu thuộc dự án cụ thể | `tenant-A / project-8 / documents` | Quan hệ project–tenant được xác minh |
| **Hierarchy/subtree** | Tài nguyên nằm dưới nút cha | File trong folder-7 và con cháu | Quan hệ tổ tiên được xác minh, không dùng tiền tố chuỗi |
| **Attribute selector** | Tập tài nguyên thỏa thuộc tính ABAC | `classification=internal` | Thuộc tính lấy từ nguồn đáng tin |
| **Owner selector** | Các tài nguyên do một subject sở hữu | `ownerId=actorId` | Cả actor và owner đều được xác minh |
| **ACL relation** | Có quan hệ chia sẻ trực tiếp hoặc qua group | User thuộc nhóm được cấp quyền | Quan hệ và trạng thái nhóm phải còn hiệu lực |

Một quy tắc chính sách có thể dùng nhiều matcher cùng lúc. Ví dụ, `project-8` chỉ khớp các tài liệu trong tenant A, đồng thời điều kiện action `document.update` yêu cầu tài liệu còn ở trạng thái draft và người dùng là owner.

**Resource match không thay thế subject match và action match.** Một rule khớp đúng tài liệu nhưng sai action hoặc user không có role phù hợp vẫn phải trả DENY.

## 4. Thiết kế một ngôn ngữ selector có semantics rõ ràng

Giả sử ta định nghĩa một DSL dạng JSON minh họa. Đây là **cú pháp thiết kế của bài học**, không phải cú pháp có sẵn của Rego, Cedar hoặc một engine cụ thể:

~~~json
{
  "ruleId": "edit-own-project-draft",
  "effect": "ALLOW",
  "subjects": {
    "tenantRole": "editor",
    "membershipStatus": "active"
  },
  "actions": ["document.update"],
  "resource": {
    "selectorKind": "projectDocuments",
    "tenantId": "$verifiedTenantId",
    "projectId": "project-8"
  },
  "conditions": {
    "ownerIsActor": true,
    "statusEquals": "draft"
  }
}
~~~

Chuỗi `$verifiedTenantId` là biến **được engine resolve từ trusted context**, không phải nội dung mà HTTP client được quyền đưa vào để đổi tenant. Engine cần validate schema, các kiểu enum, tên biến và nơi resolve trước khi đánh giá.

Một DSL phải xác định rõ:

1. **Định dạng ID:** ID canonical hay alias, phân biệt chữ hoa/thường ra sao?
2. **Ý nghĩa phạm vi:** selector dự án bao gồm chỉ tài liệu trực tiếp hay cả dự án con?
3. **Độ rộng của wildcard:** `*` khớp một đoạn hay nhiều cấp? Có khớp mọi tenant không?
4. **Điều kiện kết hợp:** các điều kiện là AND hay OR?
5. **Xử lý conflict:** DENY có ưu tiên trên ALLOW không? Rule nào được xét?
6. **Khi thiếu thuộc tính:** không khớp, lỗi đánh giá hay deny? Không được suy đoán thành allow.
7. **Nguồn dữ liệu:** thuộc tính nào lấy từ database, từ session, từ policy?
8. **Version:** policy và resource thay đổi ảnh hưởng đến một quyết định đã cache như thế nào?

Các thông số này cần được tài liệu hóa và kiểm thử. “Trông giống glob” không đủ để trở thành định nghĩa bảo mật.

### Phạm vi cụ thể và wildcard

Các ví dụ dưới đây chỉ minh họa selector:

~~~text
tenant-A/document/doc-101           # Một tài liệu cụ thể
tenant-A/project/project-8/document/* # Tài liệu trực thuộc dự án 8
tenant-A/folder/folder-7/**          # Tài nguyên mọi cấp bên dưới folder 7
*/document/*                         # Rất rộng: không nên mặc định cho phép
~~~

Nếu thiết kế dùng cú pháp này, hãy quy định `*` khớp **một thành phần** và `**` khớp **nhiều thành phần**, đồng thời yêu cầu tenant vẫn được xác minh ở lớp ngoài. Không áp dụng những chuỗi trên trực tiếp lên URL thô bằng một regex tự phát. Một wildcard có thể hợp lệ cho hệ thống nội bộ, nhưng **không được tự tạo quyền cross-tenant**; quyền toàn hệ thống cần policy riêng, được review và audit.

## 5. Không dùng URL string làm nguồn sự thật của resource

Một API:

~~~http
GET /tenants/tenant-A/projects/project-8/documents/doc-101
~~~

có thể được router parse thành `requestedTenantId`, `requestedProjectId` và `requestedDocumentId`. Nhưng **chính database** mới có thể xác nhận:

- `doc-101` thực sự thuộc tenant nào?
- Nó có thuộc `project-8` không?
- Dự án `project-8` có thuộc tenant A không?
- Bản ghi có bị di chuyển hoặc xóa sau lần request trước không?

Cách làm không an toàn:

~~~typescript
// Sai: dùng chính các thuộc tính do request khai làm descriptor.
const resource = {
  id: request.params.documentId,
  tenantId: request.params.tenantId,
  projectId: request.params.projectId
};
if (matchResource(selector, resource)) return readRawDocument();
~~~

Cách làm phù hợp:

1. Lấy ID/path từ request như **query input**, validate định dạng.
2. Xác thực principal và tenant context.
3. Resolve tài nguyên bằng repository có **tenant scope**, kiểm tra quan hệ project/parent.
4. Trả descriptor canonical từ database hoặc `null`.
5. Matcher đánh giá descriptor đó trong context đã xác minh.
6. PEP kiểm tra role, action, owner/ACL/ABAC; chỉ sau đó mới trả dữ liệu hoặc thao tác.
7. Khi ghi dữ liệu, kiểm tra tenant/owner/version trong câu lệnh cập nhật để tránh TOCTOU.

Với tài nguyên private, resolver có thể chủ ý không phân biệt “không tồn tại” và “không được thấy”; API trả 404 cho cả hai theo chính sách che giấu. **Đừng chạy thêm truy vấn không giới hạn tenant chỉ để cho một thông báo lỗi chính xác hơn**, vì chính truy vấn hoặc log có thể làm lộ sự tồn tại của đối tượng.

## 6. Canonicalization: tránh so khớp sai vì biểu diễn khác nhau

Tài nguyên có thể được tham chiếu bằng UUID, integer ID, slug, đường dẫn URL hoặc alias. Hai chuỗi nhìn giống nhau chưa chắc là cùng đối tượng; hai chuỗi khác nhau cũng có thể resolve về một tài nguyên.

Những ca cần xử lý:

| Input / tình huống | Nguy cơ | Biện pháp |
|---|---|---|
| `/projects/8` và `/projects/80` | Dùng `startsWith` làm khớp nhầm | So sánh theo segment hoặc ID quan hệ |
| `/folder/a/../b` | Path traversal thay phạm vi | Canonicalize trước, từ chối path bất hợp lệ |
| `%2F` hoặc double-encoded slash | Router/authorization xử lý khác nhau | Decode một lần theo quy ước, reject biểu diễn mơ hồ |
| Uppercase/lowercase ở slug | Một lớp so khớp khác lớp truy vấn | Canonical ID, định nghĩa quy tắc case nhất quán |
| Unicode normalization | Hai biểu diễn tên trông giống nhau | Chuẩn hóa tên nếu dùng; không dùng tên thay ID khi có thể |
| ID có leading zero | `007` khác `7` ở tầng nào? | Định nghĩa kiểu và dạng canonical |
| Tenant slug đổi hoặc tái sử dụng | Alias trỏ đối tượng khác theo thời gian | Dùng tenant ID ổn định từ database |
| Đường dẫn có separator không đồng nhất | Matcher path cho phép nhưng storage hiểu khác | Parser và schema dùng chung, không ghép path tùy ý |

**Không nên tự xây một bộ “normalize tất cả string” quá mạnh.** Canonicalization phải khớp semantics của router, storage và domain. Ví dụ tên file có thể phân biệt hoa/thường trong hệ thống này nhưng không trong hệ thống khác; tự lowercase có thể tạo va chạm mới.

Tốt nhất: dùng **ID opaque, bất biến, gắn type và tenant**, rồi lấy quan hệ có thẩm quyền từ database. Khi phải hỗ trợ path matcher, parse ra các segment đã chuẩn hóa, kiểm tra tính hợp lệ và so sánh theo segment, không so theo string prefix.

## 7. Ví dụ TypeScript: matcher tách khỏi authorization decision

Ví dụ sau mô tả ba kiểu selector: tài liệu cụ thể, tất cả tài liệu của một tenant, và tài liệu **trực tiếp** thuộc một dự án trong tenant. Không có parser glob và không suy đoán phân cấp qua chuỗi tên. Mã minh họa có thể dùng làm hợp đồng domain, các bước resolve database và authentication vẫn phải được triển khai riêng.

~~~typescript
type ResourceType = "document" | "project";

type TrustedResource = {
  type: ResourceType;
  id: string;
  tenantId: string;
  projectId: string | null;
  ownerId: string | null;
  status: "draft" | "published" | "archived";
};

type VerifiedContext = {
  tenantId: string; // Server xác minh từ membership/authorization
};

type ResourceSelector =
  | {
      kind: "exact";
      tenantId: string;
      resourceType: ResourceType;
      resourceId: string;
    }
  | {
      kind: "tenantDocuments";
      tenantId: string;
    }
  | {
      kind: "projectDocuments";
      tenantId: string;
      projectId: string;
    };

function matchResource(
  selector: ResourceSelector,
  resource: TrustedResource,
  context: VerifiedContext
): boolean {
  // Bất kỳ sai lệch tenant nào đều không khớp.
  if (selector.tenantId !== context.tenantId) return false;
  if (resource.tenantId !== context.tenantId) return false;

  switch (selector.kind) {
    case "exact":
      return resource.type === selector.resourceType &&
             resource.id === selector.resourceId;

    case "tenantDocuments":
      return resource.type === "document";

    case "projectDocuments":
      return resource.type === "document" &&
             resource.projectId === selector.projectId;

    default: {
      // Nếu có selector mới mà chưa triển khai, không ALLOW.
      const exhaustive: never = selector;
      return false;
    }
  }
}
~~~

Điểm đáng chú ý:

- Mọi nhánh dùng **tenant đã xác minh**. Selector chứa `tenantId` là dữ liệu cấu hình policy đã validate, không được nhận trực tiếp từ client.
- `exact` yêu cầu cả loại và ID; cùng chuỗi ID nhưng khác loại tài nguyên không được coi là một.
- `projectDocuments` khớp document có `projectId` được database xác nhận; **không** mặc nhiên bao gồm dự án con.
- Matcher chỉ trả boolean; không tự cấp quyền cho actor. Nếu `resource` do client giả mạo, hàm vẫn có thể trả true, nên trusted input là yêu cầu của kiến trúc.
- Trường không rõ/selector không được hỗ trợ phải không khớp hoặc được validator từ chối trước khi lưu policy.

### Kết hợp RBAC/ABAC và ưu tiên DENY

Giả sử ta có các rule policy đã được kiểm tra cấu trúc:

~~~typescript
type Membership = {
  tenantId: string;
  userId: string;
  status: "active" | "suspended";
  role: "reader" | "editor" | "admin";
};

type Subject = { userId: string }; // Từ session đã xác thực

type Action = "document.read" | "document.update";

type Rule = {
  id: string;
  effect: "ALLOW" | "DENY";
  action: Action;
  selector: ResourceSelector;
  condition: (ctx: {
    subject: Subject;
    membership: Membership;
    resource: TrustedResource;
  }) => boolean;
};

function decide(
  subject: Subject,
  action: Action,
  resource: TrustedResource,
  context: VerifiedContext,
  membership: Membership | null,
  rules: readonly Rule[]
): "ALLOW" | "DENY" {
  if (!membership ||
      membership.status !== "active" ||
      membership.userId !== subject.userId ||
      membership.tenantId !== context.tenantId ||
      resource.tenantId !== context.tenantId) {
    return "DENY";
  }

  let hasAllow = false;

  for (const rule of rules) {
    if (rule.action !== action) continue;
    if (!matchResource(rule.selector, resource, context)) continue;

    const applicable = rule.condition({
      subject, membership, resource
    });
    if (!applicable) continue;

    if (rule.effect === "DENY") return "DENY";
    if (rule.effect === "ALLOW") hasAllow = true;
  }

  return hasAllow ? "ALLOW" : "DENY";
}
~~~

Đây là một **quy ước kết hợp minh họa: DENY-overrides, default DENY**. Nếu một DENY rule có điều kiện thỏa, nó phủ định các ALLOW rule; thiếu ALLOW hợp lệ cũng trả DENY. Mọi rule còn cần schema/registry được bảo vệ khỏi chỉnh sửa trái phép và review các thay đổi mở rộng quyền.

Ví dụ chính sách:

~~~typescript
const rules: Rule[] = [
  {
    id: "deny-archived-update",
    effect: "DENY",
    action: "document.update",
    selector: { kind: "tenantDocuments", tenantId: "tenant-A" },
    condition: ({ resource }) => resource.status === "archived"
  },
  {
    id: "allow-own-project-draft",
    effect: "ALLOW",
    action: "document.update",
    selector: {
      kind: "projectDocuments",
      tenantId: "tenant-A",
      projectId: "project-8"
    },
    condition: ({ subject, membership, resource }) =>
      membership.role === "editor" &&
      resource.ownerId === subject.userId &&
      resource.status === "draft"
  },
  {
    id: "allow-admin-read",
    effect: "ALLOW",
    action: "document.read",
    selector: { kind: "tenantDocuments", tenantId: "tenant-A" },
    condition: ({ membership, resource }) =>
      membership.role === "admin" &&
      resource.status !== "archived"
  }
];
~~~

Nếu editor An truy cập `doc-101` (draft, project-8, owner An, tenant A), rule cho phép update. `doc-102` thuộc project-9 **không khớp**. `doc-103` thuộc tenant B **không khớp**. Một tài liệu đã archived sẽ bị deny khi update, kể cả nếu rule ALLOW rộng hơn vô tình được thêm sau này.

Lưu ý: rule minh họa cho `allow-admin-read` không nói rằng editor được đọc hay document có thể publish. Đừng suy diễn chức năng không có trong policy; sản phẩm thực phải định nghĩa đầy đủ actions và fixtures tương ứng.

## 8. Matcher với tài nguyên phân cấp và quyền kế thừa

Tài nguyên thực tế có thể tạo cây:

~~~text
Tenant A
└── Project 8
    ├── Folder 7
    │   ├── Document 101
    │   └── Folder 9
    │       └── Document 108
    └── Folder 20
        └── Document 110
~~~

Nếu policy cấp quyền đọc toàn bộ **subtree của Folder 7**, nó cần khớp `Document 101`, `Folder 9`, `Document 108` nhưng không khớp `Document 110`.

Các semantics khác nhau:

| Selector | Khớp gì? | Không khớp gì? |
|---|---|---|
| `exact(folder-7)` | Chính folder-7 | Không tự khớp document bên trong |
| `children(folder-7)` | Các node con trực tiếp | Node ở cấp cháu |
| `descendants(folder-7)` | Mọi hậu duệ hợp lệ | Chính folder-7, trừ khi đặc tả thêm |
| `subtree(folder-7)` | Folder-7 và hậu duệ | Node ngoài nhánh |
| `projectDocuments(project-8)` | Tài liệu trực tiếp thuộc project-8 theo định nghĩa ví dụ | Không ngầm khớp folder con nếu chưa quy định |

**Đừng dựa vào prefix `/folder/7`** để suy đoán quan hệ tổ tiên. Hãy dùng adjacency/closure table hoặc truy vấn quan hệ có tenant scope. Nếu có các bảng `folders(id, tenant_id, parent_id)`, `documents(folder_id, tenant_id)`, cần ràng buộc quan hệ parent–child thuộc cùng tenant ngay tại database khi có thể.

Ví dụ biểu diễn closure table:

~~~sql
SELECT 1
FROM folder_closure AS c
JOIN documents AS d
  ON d.folder_id = c.descendant_folder_id
 AND d.tenant_id = c.tenant_id
WHERE c.tenant_id = $1
  AND c.ancestor_folder_id = $2
  AND d.id = $3
  AND d.deleted_at IS NULL
LIMIT 1;
~~~

Giả định `folder_closure` chỉ lưu những quan hệ ancestor/descendant hợp lệ, có khóa ngoại và ràng buộc tenant. Với đồ thị có nhiều cha hoặc alias, semantics cần được định nghĩa rõ: một node nằm dưới nhiều nhánh có thể nhận quyền từ nhiều nguồn, khiến quy tắc DENY/ALLOW và revocation phức tạp hơn.

Khi di chuyển tài liệu hoặc folder sang nhánh khác, **quyền kế thừa có thể đổi**. Cần cập nhật quan hệ và invalidation cache; không sử dụng snapshot ancestry cũ để cho phép truy cập sau khi di chuyển.

## 9. Matching theo thuộc tính không được làm mất ranh giới tenant

Một policy ABAC có thể nói: “`compliance-reviewer` được đọc tài liệu `classification=internal` thuộc phạm vi được giao”. Một matcher thuộc tính:

~~~text
resource.type == "document"
AND resource.classification == "internal"
~~~

chỉ mô tả loại/nhãn dữ liệu, **không đảm bảo quyền tenant**. Phải kết hợp với điều kiện:

~~~text
resource.tenantId == verifiedTenantId
AND membership(verifiedTenantId, actor).status == "active"
AND action == "document.read"
AND actorHasPermission("document.read", resource, context)
~~~

Bên cạnh classification còn có owner, region, trạng thái lưu giữ, nhãn bảo mật, nhóm được phép. Thuộc tính ABAC chỉ có ý nghĩa nếu đến từ nguồn đáng tin và cập nhật đúng lúc.

**Tránh “đường tắt” ABAC:** nếu policy viết `department == "finance"`, không lấy `department` từ query `?department=finance`. Tương tự, không chấp nhận client tự đặt `resource.ownerId=me`, `isPublic=true` hoặc `tenantId` để làm matcher khớp.

## 10. Query pushdown: không lọc sau khi đã xuất dữ liệu

Một rule có selector theo project/tenant có thể cần áp dụng trên hàng nghìn bản ghi. Việc tải toàn bộ documents rồi chạy `matchResource` trong vòng lặp ở API có nguy cơ:

- Dữ liệu ngoài quyền vào memory/cache/log trước khi lọc.
- Phân trang trước khi lọc làm rò số lượng bản ghi hoặc trả kết quả thiếu.
- Search/count/export dùng logic khác với get-by-id.
- Hiệu năng tệ, dễ tạo đường bypass khi nhiều service.

Giải pháp là chuyển điều kiện matcher thành **query scope tương đương** ở repository, được ràng buộc bằng tenant/member/action:

~~~sql
SELECT d.id, d.title, d.status, d.owner_id
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.tenant_id = $2
  AND d.project_id = $3
  AND d.deleted_at IS NULL
  AND (
    (m.role = 'admin' AND d.status <> 'archived')
    OR (m.role = 'editor' AND d.owner_id = m.user_id)
  )
ORDER BY d.id
LIMIT $4;
~~~

Đây là **ví dụ về truy vấn đọc danh sách với policy minh họa riêng**; điều kiện role/status phải được đồng bộ với chính sách đọc thực tế trước khi sử dụng. Nó **không phải** bản dịch tương đương hoàn toàn của rule `document.update` phía trên. Đừng âm thầm dùng query read như một chứng cứ cho phép update.

Đối với các policy phức tạp, cần một cơ chế thống nhất giữa PDP và SQL predicate (policy-to-query, row-level security hoặc repository method được kiểm thử tương đương). Nếu không chứng minh được tính tương đương, có thể giảm tính năng query hoặc thiết kế API chỉ truy cập tập tài nguyên đã xác minh, thay vì đưa dữ liệu vượt quyền ra khỏi database.

**Count và export cũng phải có cùng tenant/resource scope.** Nếu user có thể xem 10 tài liệu nhưng API trả total=500 của tenant, count đã làm lộ thông tin. Với cursor pagination, thứ tự và cursor phải được xử lý trên tập kết quả đã phân quyền.

## 11. Cache và thời điểm hiệu lực của resource match

Một matcher có thể được gọi rất nhiều lần; kết quả `match(project-8, doc-101)=true` dễ được cache. Nhưng sự thật phụ thuộc các quan hệ:

- Tài liệu được chuyển sang project-9.
- Project bị chuyển tenant hoặc vô hiệu hóa.
- Folder thay cha; quyền kế thừa đổi.
- ACL/role của actor hoặc định nghĩa policy đổi.
- Resource trạng thái archived và không còn đủ điều kiện.
- Tenant membership của user bị thu hồi.

**Matcher cache** chỉ cache việc “resource thuộc tập tài nguyên này”, trong khi **decision cache** còn phụ thuộc subject/action/context. Hai loại phải được phân biệt và invalidation theo đúng dữ liệu ảnh hưởng.

| Cache entry | Phạm vi cần liên kết | Vấn đề nếu stale |
|---|---|---|
| `resourceId → tenant/project/parent` | Resource version, tenant/ancestry revision | Khớp sai tenant hoặc project sau khi di chuyển |
| `selector + resource → bool` | Selector version + resource relationship version | Matching sai khi policy hoặc resource đổi |
| `subject + action + resource → ALLOW` | Membership/role/policy/resource/context versions | Tiếp tục cấp quyền sau revoke |
| Search/list theo project | Tenant, principal/permission scope, filter, revision | Lộ bản ghi hoặc count của người khác |

Không dùng TTL như bảo đảm thu hồi quyền **ngay lập tức**. Nếu high-risk action đòi hỏi quyền hiện hành, hãy đánh giá lại ở server tại thời điểm commit với điều kiện database thích hợp. Nếu không xác minh được tenant/thuộc tính/policy do cache hoặc PIP lỗi, **fail closed**.

## 12. Reason, audit và mã HTTP khi selector không khớp

Không nên cho client biết tài liệu của tenant khác có tồn tại chỉ vì matcher không khớp. Một API có thể dùng:

- **401** nếu chưa có credential xác thực hợp lệ, kèm authentication challenge phù hợp.
- **403** nếu caller đã xác thực nhưng không đủ quyền chức năng/action.
- **404** nếu tài nguyên không thấy được hoặc không tồn tại và cần che sự tồn tại.

Nhưng đừng đồng nhất `matcher=false` với `TENANT_MISMATCH`: query có scope trả không hàng có thể vì ID không tồn tại, đối tượng không thuộc dự án, thiếu quyền hoặc bị xóa. Ghi mã trung tính như `RESOURCE_NOT_VISIBLE_OR_NOT_FOUND` khi chưa xác định chắc lý do.

Một decision/audit event được kiểm soát quyền đọc có thể gồm:

~~~json
{
  "eventType": "authorization.decision",
  "decisionId": "dec_6102",
  "requestId": "req_718",
  "subjectId": "user-An",
  "verifiedTenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceReference": "doc-102",
  "matcherId": "project-documents-v2",
  "policyVersion": "2026.11.28.1",
  "effect": "DENY",
  "reasonCode": "RESOURCE_OUT_OF_SCOPE",
  "httpStatus": 404
}
~~~

Chỉ ghi `RESOURCE_OUT_OF_SCOPE` khi hệ thống có bằng chứng đáng tin cậy cho kết luận đó, đồng thời hạn chế quyền xem audit. `resourceReference` có thể cần che hoặc token hóa; không đưa raw token, password, cookie, OTP, policy secret hay response chứa dữ liệu riêng tư vào log.

Nếu matcher hoặc PIP lỗi, phải phân biệt **evaluation error** với deny do policy bình thường; cả hai đều cần chặn truy cập nhưng không nên ghi sai nguyên nhân. Audit thuộc tính policy/matcher version để điều tra lỗi sau rollout.

## 13. Ma trận kiểm thử Resource matcher

Chuẩn bị ít nhất hai tenant, các dự án có ID giống nhau trong mỗi tenant, tài liệu thuộc nhiều project, owner khác nhau, và hai folder có đường dẫn dễ nhầm. Kiểm thử matcher cùng **PEP và repository**; unit test một hàm boolean không đủ phát hiện rò rỉ qua API.

| Trường hợp | Resource match | Quyết định / kết quả mong đợi |
|---|---|---|
| `doc-101` thuộc tenant A, project-8, selector A/project-8 | **true** | ALLOW chỉ khi RBAC/ABAC/action cũng thỏa |
| `doc-102` thuộc project-9, selector A/project-8 | **false** | DENY |
| `doc-103` thuộc tenant B nhưng `projectId=project-8` | **false** | Không trả dữ liệu B |
| Cùng chuỗi ID nhưng resource type khác | **false** với exact selector | Không nhầm document với project |
| Actor không có membership active ở tenant A | Matcher có thể khớp resource A | Decision vẫn DENY |
| Actor là reader, action `document.update` | Có thể khớp selector | Decision DENY vì role/action |
| Editor A sửa draft do mình sở hữu trong project-8 | **true** | ALLOW theo policy ví dụ |
| Editor A sửa draft của người khác trong project-8 | **true** | DENY do owner |
| Admin A cập nhật tài liệu archived dù có ALLOW rule rộng | Có thể khớp selector | DENY theo rule hạn chế nếu áp dụng |
| Selector exact thiếu tenant hoặc type | Không hợp lệ | Reject policy/schema hoặc fail closed |
| Path `/projects/8` so với `/projects/80` | **false** | Không dùng string prefix |
| Path có `..`, encoded slash hoặc duplicate separator | Bị validate/canonicalize theo quy ước | Không mở scope ngoài ý muốn |
| Alias/slug tenant đổi nhưng canonical ID giữ nguyên | Dựa trên canonical ID | Không trộn dữ liệu tenant |
| Chuyển tài liệu sang project khác sau lần đọc đầu | Matcher phải cập nhật | Cache cũ không cho phép sai |
| Folder 7 có cháu Folder 9 chứa doc-108 | True cho subtree, false cho direct-child | Đúng semantics phân cấp |
| Folder ở tenant khác có cùng tên/path | Không khớp | Không thừa kế quyền chéo tenant |
| Query count/search trong project-8 | N/A, cần predicate tương đương | Chỉ đếm/trả bản ghi đúng phạm vi |
| PDP/matcher nhận resource descriptor do client giả | Input bị chặn hoặc không được tin | Không bypass bằng owner/tenant giả |
| PIP lỗi, thiếu thông tin tenant hoặc parent | Không đánh giá an toàn | Fail closed |
| Rule DENY và ALLOW cùng áp dụng cho resource | Cả selector có thể khớp | DENY theo policy combine đã định |
| Rule có action không khớp | Resource match có thể true | Không cấp phép action khác |
| Warm cache bằng admin rồi reader gọi resource private | Có thể cùng ID | Không bỏ qua authorization do cache hit |
| API trả 404 cho tài nguyên ngoài scope | Có thể không thấy resource | Không rò sự tồn tại/tenant qua body, count, log công khai |

### Kiểm thử nâng cao

1. **Property-based:** bất biến “không bao giờ ALLOW nếu `resource.tenantId != verifiedTenantId`”, kể cả các giá trị ID lạ.
2. **Mutation tests:** bỏ tạm một điều kiện tenant, type, owner hoặc status; bộ test phải phát hiện rule bị mở quyền.
3. **Differential tests:** so sánh quyết định khi chạy policy in-memory với query scope SQL trên cùng fixture.
4. **Fuzz matcher/path:** encoded slash, Unicode, dấu phân cách, chuỗi dài, wildcard phức tạp, thiếu field, ID nhập nhằng.
5. **Concurrency:** thay project/parent/owner trong lúc request đang thực thi, kiểm tra phiên bản và điều kiện ghi tại DB.
6. **Cross-entrypoint:** REST, GraphQL, download/export/search, job nền đều dùng ranh giới scope phù hợp.
7. **Cache/invalidation:** thay ACL, membership, parent folder, policy version; không còn ALLOW stale.
8. **Log/audit:** sự kiện đủ để điều tra nhưng không tiết lộ thông tin tài nguyên của tenant khác cho người dùng cuối.

## 14. Checklist triển khai

- [ ] Tách **resource resolution**, **matching**, **authorization decision** và **enforcement** thành trách nhiệm rõ ràng.
- [ ] Resource descriptor do server lấy từ dữ liệu có thẩm quyền, không từ body/header client tùy ý.
- [ ] Mọi selector đều có type và tenant scope hoặc được bao bởi chính sách có tenant guard bắt buộc.
- [ ] Canonical ID, parent/project relation và phép so khớp wildcard được đặc tả rõ và kiểm thử.
- [ ] Matcher không khớp hoặc thiếu thuộc tính phải deny an toàn; không có wildcard toàn hệ thống ngoài policy đặc biệt.
- [ ] Policy kết hợp matcher với **subject, action, RBAC, ABAC, owner/ACL và context** trước ALLOW.
- [ ] Query list/search/count/export và mutation phải giữ ranh giới tài nguyên tương đương.
- [ ] Dữ liệu phân cấp và kế thừa quyền phải dùng quan hệ thật trong DB; cache được vô hiệu hóa khi di chuyển tài nguyên.
- [ ] Có policy/matcher version, audit có kiểm soát quyền và mã lỗi không rò sự tồn tại tài nguyên.
- [ ] Kiểm thử cross-tenant, exact match, prefix collision, wildcard, concurrency, cache và API thực.

### Tự kiểm tra

1. Vì sao “resource matcher trả true” chưa đủ để kết luận user có quyền `document.update`?
2. Selector `project-8` có thể vô tình khớp tài nguyên tenant B như thế nào nếu thiếu tenant guard?
3. Vì sao so sánh `startsWith("/projects/8")` không an toàn và nên dùng cách nào?
4. Nếu một folder được chuyển sang cha khác, resource matcher theo subtree cần cập nhật những dữ liệu hoặc cache nào?
5. Khi policy có một ALLOW và một DENY cùng khớp, hệ thống phải làm gì và điều đó được định nghĩa ở đâu?
6. Vì sao không nên lấy `ownerId`, `classification` hoặc `tenantId` từ body để truyền vào matcher?
7. Một query search có tenant scope nhưng không có điều kiện owner/ACL có an toàn đối với tài liệu private không?
8. Khi query có scope trả 0 hàng, ta có thể kết luận chắc tài nguyên tồn tại nhưng nằm ngoài tenant không?
9. Cần kiểm thử những trường hợp nào để chứng minh resource matcher và SQL predicate thực thi cùng một policy?

**Ghi nhớ:** Resource matcher định nghĩa **tài nguyên nào thuộc phạm vi của một quy tắc**. Một phép so khớp an toàn phải dựa trên **ID, loại, tenant, quan hệ và thuộc tính đã xác minh**, không dựa vào URL hoặc giá trị do client tự khai. Matcher phải được kết hợp với kiểm tra subject–action–context, mặc định từ chối, được cưỡng chế tại server và kiểm thử xuyên suốt từ policy đến database, cache và audit.
