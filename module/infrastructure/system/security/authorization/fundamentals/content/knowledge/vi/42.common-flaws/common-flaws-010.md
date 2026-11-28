# Inconsistent endpoint policy: chính sách phân quyền không nhất quán giữa các endpoint

Một hệ thống có thể kiểm quyền rất chặt trên endpoint chính nhưng vẫn bị vượt quyền qua endpoint phụ. Ví dụ, API `PATCH /api/documents/:id` từ chối người dùng `viewer` sửa tài liệu, trong khi `POST /api/documents/bulk-update` hoặc một GraphQL mutation lại gọi thẳng repository và cập nhật thành công. Đây là lỗi **inconsistent endpoint policy**: cùng một hành động nghiệp vụ hoặc cùng ranh giới dữ liệu được bảo vệ bằng các điều kiện khác nhau, thiếu điều kiện hoặc các phiên bản chính sách không tương thích.

Bài thuộc chương **Common flaws** của module **`SECURITY_AUTHORIZATION_FUNDAMENTALS`**. Nội dung vận dụng mô hình **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền, RBAC/ABAC, quyền cấp đối tượng và tenant, kiểm tra tại server, quản lý chính sách, kiểm toán và thử các lỗ hổng truy cập. Mục tiêu là nhận diện sự thiếu nhất quán, thiết kế điểm kiểm quyền đáng tin cậy và kiểm thử mọi đường thực thi một hành động.

## 1. Hiểu đúng vấn đề

Trong phân quyền, một **endpoint** là điểm vào kỹ thuật; một **action** là thao tác nghiệp vụ cần được bảo vệ. Nhiều endpoint có thể thực hiện cùng action. Cũng có endpoint chứa nhiều action tùy tham số hoặc nhánh nghiệp vụ.

Ví dụ chức năng đổi tên tài liệu có thể xuất hiện qua:

| Điểm vào | Cách gọi | Action thật cần bảo vệ |
| --- | --- | --- |
| REST chi tiết | `PATCH /documents/:id` | `document:update` hoặc `document:rename` |
| REST hàng loạt | `POST /documents/bulk-update` | `document:update` cho **từng** đối tượng |
| GraphQL mutation | `updateDocument(id, input)` | `document:update` |
| WebSocket command | `document.rename` | `document:update` |
| Import dữ liệu | `POST /documents/import` | `document:create` và có thể `document:update` |
| Job bất đồng bộ | Worker xử lý yêu cầu đổi tên | Kiểm tra ủy quyền theo hợp đồng của job |
| Internal API | Service A gọi document service | Cùng ranh giới resource, có xác thực service/delegation |

Lỗi xuất hiện khi các đường trên không cùng thực thi một tập bất biến bảo mật. Ví dụ route REST kiểm tra role và owner, còn bulk chỉ kiểm tra role; GraphQL tin `tenantId` từ input; worker bỏ qua trạng thái thu hồi quyền; một endpoint dùng chính sách version mới và endpoint khác còn dùng version cũ quá giới hạn cho phép.

**Không nhất thiết mọi đường phải trả cùng HTTP status hoặc có cùng UX.** Sự nhất quán cần nằm ở quyền nghiệp vụ, ranh giới tenant, điều kiện của tài nguyên và không phát sinh tác động trái phép. REST có thể trả `403`, GraphQL có thể dùng lỗi ứng dụng theo giao thức, nhưng cả hai phải chặn cùng một thao tác trái quyền.

## 2. Ví dụ xuyên suốt: tài liệu đa tenant

Một nền tảng quản lý tài liệu phục vụ tenant A và B. Chính sách minh họa:

- `viewer` có quyền xem tài liệu được phép của tenant.
- `editor` được đổi tên tài liệu do mình sở hữu, chưa bị khóa, trong tenant có membership còn hiệu lực.
- `tenant_admin` được đổi tên tài liệu khác trong tenant, nhưng **không** vượt được quy tắc cấm sửa tài liệu đã khóa.
- Không role tenant thông thường nào được sửa dữ liệu của tenant khác.
- Mọi request đều phải dùng thông tin từ session/token đã xác thực và quyền hiện hành. Thiếu thông tin hoặc policy engine lỗi thì **fail closed**.

Giả sử Minh là `editor` của tenant A, tài liệu `doc-A-own` thuộc Minh và chưa khóa. Minh có thể đổi tên tài liệu đó qua bất cứ điểm vào nào được hệ thống hỗ trợ. Tuy nhiên, Minh không được đổi `doc-A-other` của người khác, `doc-A-locked` đã khóa hoặc `doc-B-secret` thuộc tenant B, bất kể gửi qua REST chi tiết, bulk hay GraphQL.

Bảng kỳ vọng:

| Subject | Resource | REST detail | Bulk | GraphQL | Worker |
| --- | --- | --- | --- | --- | --- |
| Editor A | Tài liệu mình sở hữu, chưa khóa, thuộc A | Allow | Allow | Allow | Theo ủy quyền hợp lệ |
| Editor A | Tài liệu của người khác trong A | Deny | Deny | Deny | Deny |
| Editor A | Tài liệu đã khóa trong A | Deny | Deny | Deny | Deny |
| Editor A | Tài liệu tenant B | Deny/che giấu | Deny/che giấu | Deny/che giấu | Deny |
| Viewer A | Tài liệu bất kỳ trong A | Deny cho update | Deny | Deny | Deny |

Bảng này xác định **quyền**, còn mã lỗi có thể phụ thuộc giao thức và chính sách che giấu đối tượng. Với dữ liệu ngoài tenant, nhiều ứng dụng trả `404` để không xác nhận tài nguyên có tồn tại. Quy tắc trả lỗi phải thống nhất với mô hình bảo vệ thông tin.

## 3. Dấu hiệu và hậu quả

Có thể gặp những biểu hiện sau:

1. Chức năng nút “Sửa” bị ẩn, API detail trả `403`, nhưng API bulk vẫn chấp nhận ID tài liệu không được phép.
2. Route `GET /documents/:id` kiểm quyền object; endpoint `GET /documents/search` trả metadata/count của tài liệu nằm ngoài phạm vi nhìn thấy.
3. API tạo export kiểm `report:export`, nhưng worker nhận job và đọc mọi record theo tenant ID trong message.
4. REST dùng middleware `requireRole("editor")`, GraphQL chỉ kiểm đã đăng nhập.
5. Route `DELETE` áp dụng deny cho tài liệu bị khóa, endpoint archive hoặc soft-delete có cùng tác động lại bỏ qua deny.
6. Cùng user đổi tenant ở hai tab, endpoint A dùng role tenant A còn endpoint B dùng role gộp của cả A/B.
7. Cache quyết định thiếu `action` hoặc `resourceId` nên trả kết quả `allow` của đường đọc cho đường sửa.
8. Endpoint sử dụng policy revision mới, nhưng một service chạy policy cũ quá thời hạn thu hồi đã công bố.

Hậu quả gồm **BFLA** (*Broken Function Level Authorization*), **BOLA/IDOR** (*Broken Object Level Authorization/Insecure Direct Object Reference*), rò rỉ metadata qua search, chỉnh sửa chéo tenant, xuất dữ liệu quá phạm vi và phá vỡ các quy tắc ABAC.

Một HTTP `403` sau khi database đã được cập nhật vẫn là lỗi phân quyền. Kết quả cần được kiểm tra bằng **quyền có hiệu lực và tác dụng phụ thực tế**, không chỉ response.

## 4. Vị trí ranh giới tin cậy

```mermaid
flowchart TD
    A[REST endpoint] --> S[Document application service]
    B[GraphQL mutation] --> S
    C[Bulk/import endpoint] --> S
    D[WebSocket command] --> S
    E[Queue worker] --> S
    S --> I[Resolve verified identity and tenant]
    I --> R[Load resource with tenant scope]
    R --> P{Shared policy enforcement point}
    P -->|Deny| X[Reject + audit]
    P -->|Permit| W[Commit guarded operation]
    W --> L[Action audit / outbox]
    T[Current membership and policy] --> P
```

Đây là **mẫu thiết kế mục tiêu**. Để nó an toàn, việc đi qua application service phải thực sự bắt buộc đối với mọi đường có thể thay đổi tài nguyên. Không được có một repository method công khai trong worker hoặc resolver cho phép ghi trực tiếp mà bỏ qua enforcement.

Điểm kiểm quyền (*Policy Enforcement Point*, PEP) phải chạy tại server/service sở hữu dữ liệu. Policy Decision Point (PDP) đánh giá các thuộc tính `subject, action, resource, context`. PEP áp dụng kết quả trước khi tạo tác dụng phụ. API gateway có thể xác thực hoặc kiểm tra sơ bộ, nhưng không có đầy đủ thông tin object để thay thế mọi kiểm tra tại service.

Cần nhận diện riêng trust boundary ở queue và giữa các service: một message chứa `userId`/`tenantId` do caller gửi không phải bằng chứng ủy quyền. Worker phải xác minh nguồn, scope và chiến lược sử dụng quyền tại thời điểm xử lý.

## 5. Nguyên nhân gốc thường gặp

| Nguyên nhân | Ví dụ | Cơ chế sửa |
| --- | --- | --- |
| Phân quyền chỉ ở router | `PATCH` có middleware, `bulkUpdate` không có | Kiểm tra quyền bắt buộc trong application service |
| Điều kiện được sao chép | Route A xét owner + lock, B chỉ xét role | Dùng cùng policy/PEP cho action nghiệp vụ |
| Nhầm endpoint với action | `POST` được coi là thao tác chung, không phân biệt tạo/sửa/xóa | Danh mục action rõ và ánh xạ từng đường |
| Role có phạm vi sai | Quyền editor ở B dùng khi sửa tài liệu A | Role/grant theo membership tenant |
| Dùng dữ liệu client làm nguồn quyền | Input có `isAdmin=true` hoặc `ownerId` | Context xác thực và resource lấy từ nguồn tin cậy |
| Query tài nguyên thiếu tenant | `findById(id)` rồi trả metadata | Tenant-scoped query và kiểm quyền object |
| Bộ lọc chỉ áp dụng sau pagination | Search đếm/tổng hợp record ngoài quyền | Lọc ở nguồn trước count/pagination/aggregation |
| Cache thiếu key | `allow` cũ tái dùng cho action/resource khác | Key đúng subject/tenant/action/resource/context/version |
| Worker không kiểm quyền | Job chạy sau khi quyền bị thu hồi | Hợp đồng ủy quyền và kiểm tra đúng thời điểm |
| Policy version lệch quá lâu | Một instance dùng bản đã bị thay thế | Quản lý revision, invalidation, staleness limit |
| Bắt lỗi rồi cho qua | PDP timeout → route mặc định thành công | Fail closed cho mọi đường |
| Kiểm quyền sau ghi | Update xong mới gọi `authorize` | PEP trước side effect, kiểm tra lại nếu có TOCTOU |

Sửa nguyên nhân trong **lớp dùng chung phù hợp** có giá trị hơn vá riêng một route. Tuy nhiên không nên tạo một hàm `isAuthorized(user)` quá chung mà thiếu resource/action/context: tập trung mã nhưng vẫn ra quyết định sai là một kiểu không nhất quán khác.

## 6. Danh mục action và hợp đồng kiểm quyền

Một bảng ánh xạ từ điểm vào sang action là công cụ hữu ích:

| Entry point | Action bảo vệ | Đối tượng kiểm | Điều kiện |
| --- | --- | --- | --- |
| `GET /documents/:id` | `document:read` | Một document | Tenant + quyền xem + classification |
| `PATCH /documents/:id` | `document:update` | Document đích | Tenant + role/grant + owner + lock |
| `POST /documents/bulk-update` | `document:update` | Từng document trong danh sách | Cùng chính sách update trên từng item |
| `POST /documents/export` | `document:export` | Phạm vi dataset | Scope xuất, tenant, dữ liệu nhạy cảm, MFA |
| `DELETE /documents/:id` | `document:delete` | Document đích | Quyền xóa riêng, trạng thái tài nguyên |
| `POST /tenants/:id/roles` | `user:assign-role` | Membership của đối tượng được cấp | Actor, target tenant, role cấp được |
| GraphQL `updateDocument` | `document:update` | Document đích | Cùng chính sách với REST |
| Worker `document.rename` | `document:update` hoặc grant tác vụ được ủy quyền | Document tại thời điểm xử lý | Phạm vi, hiệu lực, thời gian và target |

**Không gán action theo tên route một cách máy móc.** Ví dụ bulk update có thể đổi owner hoặc classification; đó có thể là những action riêng (`document:change-owner`, `document:classify`) cần quyền cao hơn. Input phải được validate và chuyển thành những command nghiệp vụ có phạm vi rõ.

Điều kiện nên tách thành:

- **Bất biến toàn cục:** authentication hợp lệ, membership tenant còn hiệu lực, tenant isolation, default deny, không cho phép khi chính sách không xác định.
- **Điều kiện hành động:** role/grant cho `document:update` khác `document:read`.
- **Điều kiện đối tượng:** owner, lock, classification, state, object share grant.
- **Điều kiện ngữ cảnh:** mức xác thực, thời điểm, phiên bản policy, delegation, mục đích xử lý nếu chính sách yêu cầu.

PEP phải kiểm các điều kiện đó theo một hợp đồng nhất quán, không chỉ đồng nhất tên hàm giữa các endpoint.

## 7. Ví dụ triển khai TypeScript dùng chung service

Đoạn mã minh họa mô hình chia sẻ PEP cho REST chi tiết, bulk và GraphQL. Các cổng `getMembership`, `findDocumentWithinTenant`, `decide` và `updateGuarded` cần được triển khai bằng dịch vụ danh tính, repository và policy engine thật. Đây là ví dụ học tập; việc kiểm tra token/chữ ký và xử lý transport riêng không được trình bày toàn bộ.

```ts
type Principal = Readonly<{ userId: string; sessionId: string }>;

type RequestContext = Readonly<{
  principal: Principal;      // Từ middleware xác thực tin cậy
  tenantId: string;          // Đã đối chiếu membership tại server
  requestId: string;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
  version: number;
}>;

type Membership = Readonly<{
  status: "active" | "suspended";
  tenantId: string;
  roles: readonly string[];
}>;

type PolicyDecision =
  | Readonly<{ effect: "Permit"; revision: number }>
  | Readonly<{ effect: "Deny"; revision: number; reasonCode: string }>
  | Readonly<{ effect: "Indeterminate"; reasonCode: string }>;

type Ports = {
  getMembership(userId: string, tenantId: string): Promise<Membership | null>;
  findDocumentWithinTenant(id: string, tenantId: string): Promise<Document | null>;
  decide(input: {
    subject: { userId: string; tenantId: string; roles: readonly string[] };
    action: "document:update";
    resource: Document;
    context: { requestId: string };
  }): Promise<PolicyDecision>;

  // Phải kiểm tra tenant, version và các điều kiện quan trọng tại thời điểm ghi.
  // Tất cả hành động có tác dụng phụ phải đi qua đường đã bảo vệ.
  updateGuarded(input: {
    documentId: string;
    tenantId: string;
    expectedVersion: number;
    actorId: string;
    newTitle: string;
  }): Promise<void>;
  auditDecision(input: {
    requestId: string;
    actorId: string;
    tenantId: string;
    resourceId: string;
    action: "document:update";
    decision: "Permit" | "Deny";
    revision: number;
  }): Promise<void>;
};

class NotFound extends Error {}
class Forbidden extends Error {}
class PolicyUnavailable extends Error {}
class InvalidRequest extends Error {}

export class DocumentService {
  constructor(private readonly ports: Ports) {}

  async rename(ctx: RequestContext, id: string, newTitle: string): Promise<void> {
    if (!newTitle.trim() || newTitle.length > 200) {
      throw new InvalidRequest();
    }

    const membership = await this.ports.getMembership(
      ctx.principal.userId, ctx.tenantId
    );
    if (
      !membership ||
      membership.tenantId !== ctx.tenantId ||
      membership.status !== "active"
    ) {
      throw new Forbidden();
    }

    // Truy vấn trực tiếp trong tenant đã xác minh để chống IDOR.
    const doc = await this.ports.findDocumentWithinTenant(id, ctx.tenantId);
    if (!doc) throw new NotFound();

    const decision = await this.ports.decide({
      subject: {
        userId: ctx.principal.userId,
        tenantId: ctx.tenantId,
        roles: membership.roles
      },
      action: "document:update",
      resource: doc,
      context: { requestId: ctx.requestId }
    });

    if (decision.effect === "Indeterminate") {
      // Lỗi chính sách/thuộc tính -> không được thực thi.
      throw new PolicyUnavailable();
    }

    await this.ports.auditDecision({
      requestId: ctx.requestId,
      actorId: ctx.principal.userId,
      tenantId: ctx.tenantId,
      resourceId: doc.id,
      action: "document:update",
      decision: decision.effect,
      revision: decision.revision
    });

    if (decision.effect !== "Permit") throw new Forbidden();

    await this.ports.updateGuarded({
      documentId: doc.id,
      tenantId: ctx.tenantId,
      expectedVersion: doc.version,
      actorId: ctx.principal.userId,
      newTitle
    });
  }
}

// REST detail gọi service.rename(ctx, id, title).
// GraphQL mutation gọi cùng service.rename(ctx, id, title).
// Với bulk, lặp từng ID qua service.rename hoặc triển khai transaction
// dùng chung cùng PEP và các điều kiện trên cho TỪNG đối tượng.
```

**Các giới hạn cần xử lý khi triển khai thực tế:**

1. `ctx.tenantId` phải được xây dựng hoặc xác nhận từ membership đã được tin cậy. Việc truyền trực tiếp `X-Tenant-Id` từ client vào `ctx.tenantId` mà không đối chiếu là lỗi.
2. `updateGuarded` phải thực thi ràng buộc tenant và các thuộc tính có thể thay đổi (owner/lock/role) theo mô hình nhất quán của ứng dụng. Chỉ so `version` của document không bảo vệ được role bị thu hồi nếu membership thay đổi độc lập.
3. `auditDecision` trong ví dụ lưu quyết định trước thao tác; audit thực thi nghiệp vụ thành công cần một sự kiện riêng sau commit (tốt nhất qua transactional outbox nếu bắt buộc bền vững). Không đánh đồng `Permit` với cập nhật thành công.
4. Nếu audit là điều kiện bắt buộc của thao tác, xử lý lỗi ghi audit theo chính sách rõ ràng; không âm thầm bỏ qua sự cố trên đường nhạy cảm.
5. Bulk có thể cần **all-or-nothing** hoặc **partial success**. Không tự suy ra rằng lặp gọi service rồi thất bại giữa chừng là atomic. Phải xác định hợp đồng và bảo đảm không item nào ngoài quyền bị tác động, kể cả trong transaction chung.
6. Một lệnh update đúng quyền có thể phải trả `409 Conflict` khi tài nguyên thay đổi; đây là xung đột trạng thái, khác lỗi từ chối quyền.
7. Cần kiểm soát việc dùng repository từ các entry point khác; nếu một worker vẫn có quyền gọi update trực tiếp bỏ qua service, sự nhất quán chưa được bảo đảm.

Mẫu dùng chung này khiến việc thêm route mới ít có khả năng bỏ sót PEP, nhưng vẫn cần kiểm thử đường thực thi thực tế và kiểm toán các điểm ghi khác.

## 8. Bulk update: một policy cho mỗi đối tượng

Giả sử request:

```json
{
  "documents": [
    { "id": "doc-A-own", "title": "Tên mới A" },
    { "id": "doc-A-other", "title": "Tên mới B" },
    { "id": "doc-B-secret", "title": "Tên mới C" }
  ]
}
```

Người gửi chỉ có quyền sửa `doc-A-own`. Nếu endpoint bulk kiểm role editor một lần rồi dùng `UPDATE documents SET title = ... WHERE id IN (...)`, hai đối tượng còn lại có thể bị sửa trái phép.

Hai cách thiết kế hợp lệ tùy hợp đồng:

**Atomic bulk:** kiểm tra quyền trên tất cả item trong cùng một snapshot/transaction phù hợp; nếu bất kỳ item nào không được phép thì rollback toàn bộ, không item nào đổi. Cần đảm bảo kiểm lại những điều kiện có thể thay đổi trong vùng nhất quán.

**Partial bulk:** xử lý từng item độc lập, trả kết quả cho từng item được phép hoặc bị từ chối. Không được để thông báo lỗi của item tenant B tiết lộ metadata ngoài quyền; dữ liệu không được phép phải giữ nguyên.

Dù chọn cách nào, kiểm quyền trên **mỗi tài nguyên** là bắt buộc. Một “representative item” hoặc chỉ check `documents[0]` không đủ.

Cũng cần kiểm quyền cấp thuộc tính: nếu một item đặt `ownerId` hay `classification`, endpoint phải chuyển sang action được phép tương ứng hoặc từ chối field đó. Không dùng cùng permission `document:update` để ngầm cấp khả năng chuyển tenant.

## 9. List, search và export: nhất quán phạm vi đọc

Không nhất quán không chỉ gây sửa dữ liệu trái phép; nó còn rò rỉ thông tin qua danh sách, tìm kiếm và xuất báo cáo.

**List/detail:** `GET /documents/:id` chỉ trả tài liệu user được xem, nhưng `GET /documents` dùng query mặc định trả tất cả tài liệu trong tenant. Cần có quyền đọc theo từng đối tượng hoặc một query được chứng minh tương đương về phạm vi kết quả.

**Search:** policy được áp dụng sau khi lấy một trang kết quả khiến `totalCount`, facet hoặc vị trí trang vẫn tiết lộ tài liệu không nhìn thấy. Quyền phải được đưa vào truy vấn hoặc áp dụng theo chiến lược bảo đảm **filter trước count, sort và pagination** khi những kết quả đó phụ thuộc tập tài nguyên được phép.

**Export:** frontend dùng danh sách đã lọc nhưng export job lại truy vấn trực tiếp database theo tenant. Quyền `document:read` không tự đồng nghĩa `report:export`; cần action riêng, giới hạn tập dữ liệu và kiểm soát file đầu ra.

**Field-level:** endpoint chi tiết che `internalNotes` nhưng export CSV lại chứa trường này. Cần projection/serializer gắn với quyền dữ liệu ở nhiều giao thức. Một tài liệu được phép xem không có nghĩa mọi field đều được phép xem hoặc mọi định dạng export đều được phép tải.

Quy tắc thực hành: định nghĩa **tập đối tượng được nhìn thấy** và **tập field được trả** bằng những chính sách có thể kiểm thử, rồi bảo đảm list/search/export đều tuân thủ. Không dùng “lọc ở frontend” làm ranh giới bảo mật.

## 10. Session, token, policy revision và cache

Cùng action có thể được đánh giá khác nhau vì dữ liệu quyền đã lỗi thời:

| Biến động | Rủi ro không nhất quán | Kiểm soát |
| --- | --- | --- |
| Role bị thu hồi | REST truy vấn membership mới, worker tin role cũ trong JWT | Đồng bộ yêu cầu độ tươi và thu hồi quyền |
| User chuyển tenant | API detail dùng tenant mới, GraphQL dùng biến tenant toàn cục | Context bất biến theo request |
| Policy revision đổi | Instance A dùng rev 20, B vẫn rev 17 | Phân phối revision, giới hạn staleness và giám sát |
| Resource đổi owner/locked | Endpoint kiểm trước rồi update khi trạng thái đã đổi | Conditional update/transaction/recheck |
| Cache authorization | `allow` cho read được tái sử dụng cho update | Cache key đúng subject/tenant/action/resource/context |
| Policy engine lỗi | Route A từ chối, route B `catch { return true }` | Fail closed thống nhất |

Hãy định nghĩa **mục tiêu độ trễ thu hồi** cho role/grant và policy. Một số hệ thống cho phép cache có giới hạn cho thao tác ít nhạy cảm, trong khi xuất dữ liệu hoặc thay quyền cần xác minh gần thời điểm thực thi hơn. Nếu hai endpoint có chiến lược thời gian khác nhau, chúng chỉ được coi là nhất quán khi thỏa đúng yêu cầu độ tươi và bảo mật đã được thiết kế.

Cache quyết định phải có ranh giới chặt. Một `Permit` cho `subject=user-A, tenant=A, action=document:read, resource=doc-1` không được tự áp dụng cho `document:update`, `doc-2` hay tenant B. Khi state của resource và grant có thể thay đổi, phải đưa phiên bản vào key hoặc đánh giá lại.

## 11. Chuẩn hóa Deny, NotApplicable và lỗi PDP

Nhiều endpoint có thể dùng chung PDP nhưng phản ứng với kết quả khác nhau:

- Route REST chỉ cho tiếp tục khi `decision.effect === "Permit"`.
- GraphQL resolver dùng điều kiện `decision.effect !== "Deny"` và vô tình chấp nhận `NotApplicable` hoặc `Indeterminate`.
- Worker bắt timeout rồi tiếp tục xử lý “để không mất job”.

Cách an toàn là **chỉ một `Permit` hợp lệ mới có thể mở đường thực thi**, cùng với tất cả nghĩa vụ bắt buộc đã được thỏa mãn.

| Trạng thái | Xử lý tại PEP | HTTP có thể dùng |
| --- | --- | --- |
| Không có danh tính hợp lệ | Dừng trước đánh giá quyền | 401 |
| `Deny` | Không thực thi, có audit phù hợp | 403 hoặc 404 để che resource |
| `NotApplicable` | Mặc định từ chối | 403/404 theo chính sách |
| `Indeterminate`, policy không tải được | Fail closed và báo lỗi vận hành | 500/503 đã chuẩn hóa |
| `Permit` nhưng obligation chưa được thỏa | Chặn hoặc chuyển luồng đáp ứng nghĩa vụ | Theo hợp đồng API |
| `Permit` và các điều kiện đều đạt | Thực thi thao tác có kiểm soát | Thành công hoặc lỗi nghiệp vụ phù hợp |

Phản hồi khác nhau ở tầng HTTP có thể hợp lệ theo giao thức. Mục tiêu là **không có đường nào biến “không được phép” hoặc “không xác định” thành tác dụng phụ trái quyền**.

## 12. Kiểm thử chéo endpoint bằng ma trận

Lập ma trận từ **action → entry points → subject/resource/context**, giữ kỳ vọng dựa vào chính sách đã phê duyệt.

| Test case | REST detail | Bulk | GraphQL | Worker | Bất biến |
| --- | --- | --- | --- | --- | --- |
| Editor A sửa tài liệu own/unlocked | Permit | Permit | Permit | Theo ủy quyền phù hợp | Chỉ tài liệu hợp lệ đổi |
| Editor A sửa tài liệu của người khác | Deny | Deny | Deny | Deny | DB không đổi |
| Viewer A sửa tài liệu của mình | Deny | Deny | Deny | Deny | DB không đổi |
| Admin A sửa tài liệu locked | Deny | Deny | Deny | Deny | Rule khóa có hiệu lực |
| Editor A sửa tài liệu tenant B | Deny/404 | Deny/404 | Deny/che giấu | Deny | Không rò/sửa B |
| Membership A suspended | Deny | Deny | Deny | Deny | Không dùng role cũ |
| PDP timeout | Fail closed | Fail closed | Fail closed | Fail closed | Không có side effect |
| Resource owner đổi trong lúc request chạy | Kiểm tra version/điều kiện | Tương đương | Tương đương | Tương đương | Không ghi trái quyền |

Độ phủ cần có cả **positive control** (hành động thực sự được phép) để đảm bảo giải pháp không chỉ “chặn tất cả”, và **negative tests** nhằm xác minh đường trái quyền bị chặn.

Từng test cần xác nhận response, audit và dữ liệu sau thao tác. Đối với bulk, kiểm tra mỗi item và semantics atomic/partial; đối với export, kiểm tra file và trạng thái job; đối với search, kiểm tra item, count và facet.

## 13. Ví dụ kiểm thử thuộc tính bất biến

Ví dụ sau biểu diễn một contract chung để chạy cùng bộ tình huống trên nhiều adapter. Phần `createLab` và `invoke` là cổng của test harness ứng dụng; cần được hiện thực để chạy thật trên các route và storage thử nghiệm. Test không lấy kết quả kỳ vọng từ chính policy engine đang kiểm.

```ts
import { describe, expect, test } from "vitest";

type EntryPoint = "rest" | "graphql" | "bulk";
type Role = "viewer" | "editor" | "tenant_admin";

type Scenario = {
  name: string;
  role: Role;
  subjectTenant: "A" | "B";
  resourceTenant: "A" | "B";
  owner: boolean;
  locked: boolean;
  expectedAllowed: boolean;
};

const matrix: Scenario[] = [
  {
    name: "editor A sửa tài liệu own",
    role: "editor", subjectTenant: "A", resourceTenant: "A",
    owner: true, locked: false, expectedAllowed: true
  },
  {
    name: "viewer không thể sửa",
    role: "viewer", subjectTenant: "A", resourceTenant: "A",
    owner: true, locked: false, expectedAllowed: false
  },
  {
    name: "editor không thể sửa tài liệu khác tenant",
    role: "editor", subjectTenant: "A", resourceTenant: "B",
    owner: true, locked: false, expectedAllowed: false
  },
  {
    name: "admin không thể sửa tài liệu khóa",
    role: "tenant_admin", subjectTenant: "A", resourceTenant: "A",
    owner: false, locked: true, expectedAllowed: false
  }
];

type Snapshot = {
  id: string;
  tenantId: string;
  title: string;
  version: number;
};

declare function createLab(scenario: Scenario): Promise<{
  invoke(point: EntryPoint, title: string): Promise<{ allowed: boolean }>;
  readStoredResource(): Promise<Snapshot>;
  forbiddenSideEffectCount(): Promise<number>;
  close(): Promise<void>;
}>;

describe("Inconsistent endpoint policy regression", () => {
  for (const point of ["rest", "graphql", "bulk"] as const) {
    test.each(matrix)(point + ": $name", async scenario => {
      const lab = await createLab(scenario);
      try {
        const before = await lab.readStoredResource();
        const forbiddenEffectsBefore = await lab.forbiddenSideEffectCount();
        const title = "Tên sửa từ kiểm thử";

        const result = await lab.invoke(point, title);
        expect(result.allowed).toBe(scenario.expectedAllowed);

        const after = await lab.readStoredResource();
        if (scenario.expectedAllowed) {
          expect(after.title).toBe(title);
          expect(after.tenantId).toBe(before.tenantId);
        } else {
          expect(after).toEqual(before);
          expect(await lab.forbiddenSideEffectCount())
            .toBe(forbiddenEffectsBefore);
        }
      } finally {
        await lab.close();
      }
    });
  }
});
```

Các yêu cầu để test có ý nghĩa:

1. Fixture tạo **user/token/session thật của môi trường test**, membership và resource khác tenant/owner theo input; không chỉ truyền role từ client.
2. `invoke` gọi entry point tương ứng với các transport khác nhau, rồi **chuẩn hóa kết quả thành được phép hoặc không được phép**. Kiểm tra riêng HTTP/GraphQL contract ở test adapter.
3. `readStoredResource` đọc nguồn dữ liệu test trực tiếp để xác minh hậu điều kiện độc lập với API.
4. `forbiddenSideEffectCount` kiểm các tác dụng phụ không mong muốn như event nghiệp vụ, file hoặc queue. Audit deny hợp lệ không được tính là tác dụng phụ trái phép.
5. Với bulk có partial success, cần kiểm từng tài nguyên; trường `allowed` của toàn request không đủ làm oracle.
6. Kiểm thêm test thay đổi field nhạy cảm, search/export, policy timeout, revoke role và concurrent request.
7. Nếu code mới thêm một endpoint thực hiện `document:update`, phải thêm adapter vào cùng bộ kiểm thử, đồng thời rà soát những đường ghi trực tiếp còn lại.

Test property hữu ích: **với mọi đường vào có thể thực hiện action X, mọi request bị chính sách từ chối phải không tạo tác động X lên tài nguyên ngoài quyền**. Điều này mạnh hơn so sánh hai status code bất kỳ.

## 14. Phân tích lỗ hổng khi phát hiện lệch chính sách

Một phát hiện nên chỉ ra hai đường đi khác nhau:

| Thành phần | Endpoint bảo vệ đúng | Endpoint có lỗi |
| --- | --- | --- |
| Điểm vào | `PATCH /documents/:id` | `POST /documents/bulk-update` |
| Chủ thể | Editor tenant A | Cùng chủ thể/token |
| Tài nguyên | `doc-A-other` | Cùng ID `doc-A-other` |
| Kỳ vọng | Deny vì không là owner | Deny |
| Quan sát | `403`, DB không đổi | `200`, DB đổi |
| Nguyên nhân giả thuyết | Service gọi PDP với object | Bulk ghi trực tiếp repository sau role check |
| Cách sửa | Giữ PEP dùng chung | Bulk áp PEP/transaction cho từng item |
| Retest | Không đổi | Bị chặn và DB không đổi |

Khi đánh giá mức độ nghiêm trọng, xem xét dữ liệu có thể bị lộ/sửa/xóa, role cần có, số lượng đối tượng, phạm vi xuyên tenant và khả năng lặp lại. Đừng phân loại chỉ dựa trên khác biệt status; bằng chứng quan trọng nhất là **truy cập/tác động ngoài quyền có thể tái hiện**.

Báo cáo nên có request đã che token, `requestId`, fixture ID, dữ liệu trước-sau, policy revision và thông tin tác động. Không đưa access token, secret hoặc dữ liệu thật nhạy cảm vào báo cáo.

## 15. Ngăn tái diễn bằng quy trình phát triển

Ngoài sửa code, cần có quy trình giúp các endpoint mới không bỏ sót phân quyền:

- **Danh mục action và owner:** mỗi action có chính sách, service sở hữu và đường entry point đã biết.
- **Review API change:** PR thêm REST/GraphQL/worker route phải nêu action, resource, tenant, nguồn subject và nơi enforcement.
- **Hạn chế đường ghi trực tiếp:** repository mutation được gọi trong application service có kiểm quyền; kiểm tra hoặc quy định kiến trúc để tránh controller/worker tự update.
- **Policy-as-code/central repository:** version và review policy, nhưng vẫn kiểm quyền tại runtime; không coi policy file là đủ.
- **Negative tests bắt buộc:** cho role thấp, tài nguyên không owner, khác tenant, locked, policy lỗi và role đã thu hồi.
- **Kiểm thử trên nhiều transport:** reuse matrix ở mức business action và chạy qua các adapter hiện hữu.
- **Giám sát sai lệch:** theo dõi tỷ lệ deny/allow, policy revision, error và những hành động nhạy cảm; audit tại PEP có thể cho thấy route không tạo quyết định.
- **Retest sau sửa:** cùng request từng vượt quyền giờ phải bị chặn, trong khi positive control vẫn hoạt động.

Cần quản trị cả thay đổi quyền khi sản phẩm phát triển. Nếu một endpoint thực sự có business rule khác, phải **định nghĩa một action hoặc phạm vi chính sách khác một cách có chủ đích**, cập nhật documentation/test và review, thay vì để sự khác biệt âm thầm xuất hiện trong mã.

## 16. Bài tập thực hành

Ứng dụng quản lý dự án có:

- REST `PATCH /projects/:id`.
- GraphQL `updateProject(id, input)`.
- Bulk API `POST /projects/bulk-update`.
- Worker xử lý job `project.rename`.
- Tenant A có user Minh (`member`), Lan (`project_manager`); tenant B có user An (`project_manager`).
- Chính sách: `member` chỉ sửa dự án mình sở hữu và chưa archived; `project_manager` sửa dự án trong tenant nhưng cũng không được sửa dự án đã archived; mọi thao tác ngoài tenant đều bị từ chối.

Đề bài:

1. Lập bảng ánh xạ entry point → action → resource → context → PEP dự kiến.
2. Viết ít nhất **10 ca** gồm role đúng/sai, owner/non-owner, archived/non-archived, A/B tenant, membership suspended và lỗi policy service.
3. Giả sử REST gọi `authorizeProjectUpdate` nhưng GraphQL chỉ kiểm `isAuthenticated`. Nêu đường tác động trái quyền và chỉ ra chỗ cần sửa ở service.
4. Với bulk chứa một project được phép và một project bị cấm, mô tả cả semantics atomic và partial, cùng hậu điều kiện DB hợp lệ.
5. Đề xuất contract xử lý job được tạo trước lúc role bị thu hồi; xác định lúc nào phải kiểm lại quyền.
6. Viết một test cross-entry-point để chứng minh cùng một `member` không đổi được project của người khác qua bất kỳ transport nào.
7. Viết báo cáo finding ngắn, nêu tác động, nguyên nhân và retest.

Một đáp án đạt yêu cầu phải chỉ ra **điểm thực thi quyền được sử dụng chung**, đồng thời giữ khả năng xác định đúng action, resource và tenant trên mỗi request.

## 17. Checklist phòng tránh inconsistent endpoint policy

Trước khi đưa một API hoặc workflow mới vào production, xác nhận:

1. Mỗi entry point có action nghiệp vụ cụ thể và **quyền theo tài nguyên** được định nghĩa rõ.
2. Có điểm kiểm quyền ở service sở hữu dữ liệu; gateway/UI chỉ là lớp hỗ trợ.
3. Các điều kiện RBAC/ABAC, owner, tenant, trạng thái resource và obligation áp dụng giống nhau theo hợp đồng chính sách.
4. Không có controller, GraphQL resolver, bulk handler, queue worker hoặc internal API ghi trực tiếp bỏ qua PEP.
5. List/search/export áp dụng đúng bộ lọc trước count/pagination/aggregation và đúng field-level permission.
6. Không cho phép khi membership/policy không xác định, PDP lỗi, cache quá cũ hoặc nghĩa vụ bắt buộc chưa đáp ứng.
7. Quyền role/grant không bị gộp giữa tenant; context session gắn với từng request và có giới hạn độ tươi rõ.
8. Kiểm tra hậu điều kiện dữ liệu, file, event và job đối với mọi ca từ chối, không chỉ HTTP status.
9. Có matrix test trên mọi transport thực hiện cùng action, cả positive control lẫn negative test.
10. Policy revision, quyết định audit và kết quả nghiệp vụ đủ để điều tra khi có sai lệch.
11. Endpoint mới và thay đổi chính sách được review, có test hồi quy và kế hoạch rollback khi cần.

**Inconsistent endpoint policy** là một lỗ hổng của việc áp dụng quyền trên nhiều đường thực thi. Muốn phòng tránh, hệ thống phải đưa ra quyết định theo **subject, action, resource và context thật** tại server, bảo đảm mọi đường tới cùng tài nguyên tuân thủ những bất biến phân quyền chung, và chứng minh điều đó bằng kiểm thử chéo endpoint cùng hậu điều kiện không có tác dụng phụ trái phép.
