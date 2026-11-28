# Share action — Chia sẻ tài nguyên có kiểm soát

Trong chương **Action (bổ sung 2)** của học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, `share` là một hành động đặc biệt nhạy cảm: thay vì chỉ đọc hoặc sửa một tài nguyên, người thực hiện có thể **làm thay đổi ai được truy cập tài nguyên đó trong tương lai**. Một lỗi kiểm tra quyền ở chức năng chia sẻ có thể biến tài liệu riêng tư thành dữ liệu được truy cập rộng rãi, kể cả khi các API đọc và sửa đã kiểm tra quyền đúng.

Bài học này sử dụng mô hình **subject – action – resource – context** để phân tích quyền chia sẻ, phân biệt xác thực với phân quyền, xây chính sách RBAC/ABAC và quyền cấp đối tượng, kiểm soát tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

## 1. Share action là gì?

**Share action** là hành động yêu cầu hệ thống cấp, đề nghị cấp hoặc công bố một hình thức truy cập tới tài nguyên cho một chủ thể khác. Tùy sản phẩm, kết quả có thể là một bản ghi quyền trực tiếp (ACL), một quan hệ `viewer`/`editor`, lời mời chờ chấp nhận, hoặc một liên kết truy cập có phạm vi.

Ví dụ: Alice là chủ sở hữu `doc_17` trong tenant `org_a` và muốn cho Bob quyền **đọc** tài liệu. Hệ thống phải đánh giá hai câu hỏi độc lập:

1. **Alice có quyền thực hiện hành động `document:share` trên chính `doc_17` không?**
2. **Quyền dự kiến cấp cho Bob có hợp lệ theo chính sách tài liệu, tenant và ngữ cảnh hiện tại không?**

Ngay cả khi Alice được đọc tài liệu, điều đó **không mặc nhiên** có nghĩa Alice được chia sẻ tài liệu. Ngược lại, việc Bob có tài khoản hợp lệ không có nghĩa Alice được phép cấp cho Bob bất cứ mức quyền nào.

Mô hình khái niệm:

```text
authorize(
  subject = alice,
  action = "document:share",
  resource = doc_17,
  context = {
    recipient: bob,
    requestedGrant: "view",
    tenant: "org_a",
    shareMethod: "direct"
  }
)
```

`recipient` và `requestedGrant` có thể được mô hình hóa là thông số của hành động, thuộc tính ngữ cảnh, hoặc tài nguyên cấp quyền phụ thuộc công cụ chính sách. Điểm cốt lõi là chúng **phải được kiểm tra**, chứ không bị bỏ qua khi PDP/PEP đánh giá `share`.

> **Nguyên tắc:** Share là hành động *quản lý quyền*. Người gọi phải được phép **cấp đúng quyền được yêu cầu cho đúng người nhận trên đúng đối tượng**, theo phạm vi tenant và quy tắc nghiệp vụ đang có hiệu lực.

## 2. Phân biệt share với các hành động liên quan

| Hành động | Ý nghĩa | Có tự cấp quyền cho người khác không? |
| --- | --- | --- |
| `document:read` | Xem nội dung tài liệu | Không |
| `document:update` | Sửa nội dung tài liệu | Không |
| `document:share` hoặc `share:create` | Cấp hoặc tạo lời mời cấp quyền cho người khác | Có thể, theo chính sách |
| `share:list` | Xem các quyền/lời mời đang tồn tại | Không, nhưng có thể làm lộ danh sách người nhận |
| `share:revoke` | Thu hồi một grant, lời mời hoặc liên kết | Không cấp thêm quyền; phải có quyền thu hồi |
| `share:change_permission` | Tăng/giảm quyền người đã được chia sẻ | Có thể tăng đặc quyền |
| `document:transfer_owner` | Chuyển chủ sở hữu tài nguyên | Tác động lớn hơn share thông thường; nên dùng policy riêng |
| `link:create` | Tạo liên kết truy cập theo cơ chế riêng | Có thể cấp khả năng truy cập cho bất kỳ người nào nắm token |

Nên định nghĩa **mã hành động ổn định** thay vì dùng một quyền `edit` hoặc `admin` mơ hồ cho mọi thay đổi. Nếu ứng dụng sử dụng một mã `document:share` duy nhất, chính sách vẫn cần xét **loại chia sẻ, người nhận và mức quyền** để tránh cấp vượt phạm vi.

Ví dụ: `editor` có thể sửa nội dung nhưng không được thêm `editor` mới; một chủ sở hữu có thể thêm `viewer` nhưng không được chuyển quyền sở hữu; quản trị viên tenant có thể thu hồi chia sẻ trong tenant nhưng không được tạo liên kết công khai khi chính sách tenant cấm.

## 3. Bốn thành phần của quyết định Share

| Thành phần | Dữ liệu cần kiểm tra | Ví dụ |
| --- | --- | --- |
| **Subject** | Danh tính đã xác thực, trạng thái, role/membership, quan hệ owner, quyền được ủy quyền | Alice là owner `doc_17` và thành viên đang hoạt động của `org_a` |
| **Action** | Tạo, sửa hay thu hồi share; mức `view`/`edit`/`manage` muốn cấp | `share:create` với quyền `view` |
| **Resource** | Tài liệu thật, tenant sở hữu, phân loại, trạng thái, quan hệ cha, ACL hiện tại | `doc_17` chưa lưu trữ, thuộc `org_a`, loại `internal` |
| **Context** | Người nhận, cùng/khác tenant, cách chia sẻ, giới hạn thời gian, yêu cầu xác thực bổ sung, policy version | Bob là thành viên `org_a`; chia sẻ trực tiếp |

Người dùng có thể chọn người nhận và mức quyền trong giao diện, nhưng các giá trị từ client chỉ biểu thị **yêu cầu**. Server phải xác minh thông tin tài khoản người nhận và chính sách cấp quyền từ nguồn có thẩm quyền. Đặc biệt, client **không được tự khai** `isOwner`, `isAdmin` hoặc `resource.tenantId` rồi dùng những giá trị đó như căn cứ cấp quyền.

### Xác thực khác với phân quyền chia sẻ

Xác thực trả lời “ai đang gọi API?”. Phân quyền trả lời “người đó có được cấp mức quyền này trên đối tượng này cho người nhận kia không?”. Một JWT hợp lệ hoặc phiên đăng nhập thành công chỉ cung cấp danh tính xuất phát; nó không thay thế đánh giá chính sách chia sẻ.

## 4. Các hình thức chia sẻ và ý nghĩa bảo mật

### 4.1. Cấp quyền trực tiếp cho user hoặc group

Một bản ghi ACL có thể biểu diễn:

```json
{
  "resourceId": "doc_17",
  "granteeType": "user",
  "granteeId": "usr_bob",
  "permission": "view",
  "grantedBy": "usr_alice",
  "tenantId": "org_a",
  "status": "active"
}
```

Server cần biết ai được tạo bản ghi, người nhận đã được xác minh thế nào, grant có còn hiệu lực không, và bản ghi đó thuộc tenant/tài nguyên nào. Nếu grant áp dụng cho group, quyền hiệu lực phụ thuộc cả tư cách thành viên group được quản lý và thời điểm đánh giá.

### 4.2. Lời mời chia sẻ (`invitation`)

Thay vì kích hoạt quyền ngay, hệ thống có thể tạo lời mời `pending`. Khi người nhận chấp nhận, server phải xác minh người đăng nhập **đúng đối tượng được mời**, lời mời còn hạn, chưa bị thu hồi, tài nguyên còn đủ điều kiện và chính sách nhận quyền còn hợp lệ. Email được gửi tới một địa chỉ không tự chứng minh người mở link là chủ tài khoản đó.

Vòng đời minh họa:

```text
created → pending → accepted → active → revoked
                  └→ expired / rejected
```

Chỉ định danh đích đã kiểm chứng mới được gắn với quyền hiệu lực. Một lời mời hết hạn không được tự khôi phục chỉ vì client gửi lại trạng thái `accepted`.

### 4.3. Chia sẻ bằng liên kết (`link sharing`)

Một liên kết có token không thể đoán dễ dàng thường hoạt động như **bearer capability**: ai nắm token hợp lệ có thể sử dụng những quyền mà token đại diện, nếu chính sách cho phép. Vì vậy, “chỉ người đã đăng nhập mới có quyền” không nhất thiết đúng với chế độ liên kết công khai.

Thiết kế link cần tính đến:

- **Phạm vi:** đúng tài nguyên, hành động (thường chỉ `read`), tenant và chính sách hiển thị thông tin.
- **Thời hạn và thu hồi:** hạn sử dụng, trạng thái vô hiệu hóa, luân chuyển token khi cần.
- **Entropy và lưu trữ:** token sinh bằng nguồn ngẫu nhiên mật mã, khó đoán; nên lưu dấu băm hoặc dạng bảo vệ phù hợp thay vì lưu bản rõ không cần thiết.
- **Rò rỉ token:** URL có thể xuất hiện trong lịch sử trình duyệt, log, công cụ phân tích, ảnh chụp, thông điệp hoặc `Referer`. Hạn chế ghi token, kiểm soát chính sách referrer và tránh đưa dữ liệu nhạy cảm vào URL ngoài token có chủ đích.
- **Giới hạn truy cập:** cân nhắc xác thực, mật khẩu riêng, miền người nhận hoặc cơ chế bảo vệ bổ sung theo mức độ nhạy cảm; rate limit và theo dõi sử dụng.

Một “link chỉ xem” không được dẫn tới API sửa/xóa; token chia sẻ không được dùng như một access token tổng quát của ứng dụng.

### 4.4. Chia sẻ giữa các tenant

Trong SaaS đa tenant, chia sẻ xuyên tenant là **ngoại lệ phải được thiết kế có chủ đích**, không phải hệ quả tự nhiên của việc người gửi biết ID hoặc email người nhận. Cần xác định chính sách tenant gửi, tenant nhận, danh tính người nhận, phạm vi chia sẻ, quyền được phép cấp và cách thu hồi.

Ví dụ một chính sách có thể cho phép **xem tài liệu đã công bố** qua một luồng mời được phê duyệt, nhưng vẫn cấm cấp `edit` và cấm tiết lộ metadata tài liệu khác trong tenant nguồn. Nếu sản phẩm **không hỗ trợ** chia sẻ ngoài tenant, policy nên từ chối thay vì cố gắng đoán tenant từ email.

## 5. Chính sách cấp quyền: ai có thể share cái gì, cho ai?

Giả sử sản phẩm quản lý tài liệu áp dụng **chính sách minh họa** sau (không phải quy tắc RBAC mặc định của mọi hệ thống):

1. Người gửi phải là user đã xác thực, tài khoản đang hoạt động và có membership hiệu lực tại **tenant của tài liệu**.
2. Tài liệu phải ở trạng thái `active`, không phải `archived` hoặc đối tượng đã bị xóa.
3. Chia sẻ trực tiếp chỉ được thực hiện tới user đang hoạt động **trong cùng tenant**. Chia sẻ ngoài tenant sử dụng quy trình và quyền riêng.
4. **Owner** của tài liệu hoặc `tenant_admin` tại đúng tenant có thể chia sẻ quyền `view` hoặc `edit` trên tài liệu `internal`.
5. Với tài liệu `restricted`, ví dụ này chỉ cho phép owner/tenant_admin chia sẻ quyền `view`; không có nhánh cấp `edit` qua endpoint này.
6. Một `editor` không phải owner chỉ được cấp `view` trên tài liệu `internal` khi tài liệu bật `editorsMayShare`. `viewer` không được share.
7. Mặc định từ chối nếu bất kỳ điều kiện bắt buộc nào không đáp ứng. Không tự tăng quyền của người gửi hoặc người nhận.

| Actor | Resource và người nhận | Grant yêu cầu | Quyết định theo ví dụ |
| --- | --- | --- | --- |
| Owner tại tenant A | Tài liệu `internal` của A; người nhận hoạt động tại A | `view` | **Permit** |
| Owner tại tenant A | Tài liệu `internal` của A; người nhận hoạt động tại A | `edit` | **Permit** |
| `editor` không phải owner tại A | Tài liệu `internal` bật `editorsMayShare`; người nhận tại A | `view` | **Permit** |
| Cùng `editor` | Tài liệu trên | `edit` | **Deny** |
| `viewer` tại A | Tài liệu tại A | `view` | **Deny** |
| `tenant_admin` tại B | Tài liệu thuộc A | `view` | **Deny** |
| Owner tại A | Người nhận chỉ thuộc tenant B | `view` | **Deny** qua luồng chia sẻ nội bộ |
| Owner tại A | Tài liệu `restricted` | `edit` | **Deny** theo chính sách minh họa |
| Owner tại A | Tài liệu đã `archived` | `view` | **Deny** |

Một actor có thể xem tài liệu mà vẫn không được cấp quyền cho người khác. Khi thiết kế quyền **ủy quyền tiếp (reshare)**, phải xác định rõ liệu người nhận đã được share có thể trở thành người cấp lại quyền hay không, và mức quyền tối đa được cấp là gì. Nếu điều đó không được cho phép rõ ràng, **không** suy từ `edit` ra `share`.

## 6. Luồng thực thi ở server

```mermaid
flowchart TD
    A[Client yêu cầu share] --> B[PEP xác thực actor]
    B -->|Không hợp lệ| X[401]
    B --> C[Kiểm tra dữ liệu đầu vào]
    C -->|Không hợp lệ| Y[400]
    C --> D[Tải tài nguyên và recipient ở server]
    D --> E[Lấy membership, quan hệ và policy hiệu lực]
    E --> F{PDP đánh giá quyền share}
    F -->|Deny| G[403 hoặc phản hồi che giấu tài nguyên]
    F -->|Permit| H[Ghi grant và audit nhất quán]
    H --> I[Thông báo kết quả tối thiểu]
    G --> J[Audit từ chối nếu áp dụng]
```

Ở đây, **PEP (Policy Enforcement Point)** là điểm thực thi tại API/service, **PDP (Policy Decision Point)** đánh giá chính sách, **PIP (Policy Information Point)** cung cấp thuộc tính/quan hệ tin cậy và **PAP (Policy Administration Point)** quản lý phiên bản chính sách. Các thành phần có thể nằm trong cùng service hoặc tách thành nhiều dịch vụ.

Điểm kiểm tra trọng yếu là **trước khi ghi grant**. Ẩn nút “Chia sẻ” trên giao diện chỉ hỗ trợ trải nghiệm; người dùng vẫn có thể tự gửi HTTP request. Cần kiểm tra cả API tạo, liệt kê, sửa và thu hồi quyền.

## 7. Ví dụ TypeScript: đánh giá `document:share`

Đoạn code dưới đây chỉ minh họa một **hàm quyết định thuần** theo chính sách ở phần 5. Các đối tượng actor, recipient và document đã được server tải từ nguồn dữ liệu đáng tin cậy; không truyền nguyên payload client thành actor hoặc resource.

```ts
type TenantRole = "viewer" | "editor" | "tenant_admin";
type GrantPermission = "view" | "edit";

type TenantMembership = {
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type User = {
  id: string;
  status: "active" | "disabled";
  memberships: readonly TenantMembership[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
  classification: "internal" | "restricted";
  editorsMayShare: boolean;
};

type ShareDecision =
  | { allow: true; reason: "OWNER" | "TENANT_ADMIN" | "EDITOR_CAN_SHARE_VIEW" }
  | {
      allow: false;
      reason:
        | "ACTOR_DISABLED"
        | "RECIPIENT_DISABLED"
        | "SELF_SHARE"
        | "RESOURCE_INACTIVE"
        | "ACTOR_OUTSIDE_TENANT"
        | "RECIPIENT_OUTSIDE_TENANT"
        | "RESTRICTED_GRANT"
        | "INSUFFICIENT_SHARE_RIGHT";
    };

function canShareDocument(
  actor: User,
  recipient: User,
  document: Document,
  requestedGrant: GrantPermission
): ShareDecision {
  if (actor.status !== "active") {
    return { allow: false, reason: "ACTOR_DISABLED" };
  }
  if (recipient.status !== "active") {
    return { allow: false, reason: "RECIPIENT_DISABLED" };
  }
  if (actor.id === recipient.id) {
    return { allow: false, reason: "SELF_SHARE" };
  }
  if (document.state !== "active") {
    return { allow: false, reason: "RESOURCE_INACTIVE" };
  }

  const actorMembership = actor.memberships.find(
    (m) => m.active && m.tenantId === document.tenantId
  );
  if (!actorMembership) {
    return { allow: false, reason: "ACTOR_OUTSIDE_TENANT" };
  }

  const recipientIsMember = recipient.memberships.some(
    (m) => m.active && m.tenantId === document.tenantId
  );
  if (!recipientIsMember) {
    return { allow: false, reason: "RECIPIENT_OUTSIDE_TENANT" };
  }

  // Chính sách ví dụ: không cấp edit cho tài liệu restricted qua API này.
  if (document.classification === "restricted" && requestedGrant === "edit") {
    return { allow: false, reason: "RESTRICTED_GRANT" };
  }

  if (document.ownerId === actor.id) {
    return { allow: true, reason: "OWNER" };
  }
  if (actorMembership.role === "tenant_admin") {
    return { allow: true, reason: "TENANT_ADMIN" };
  }
  if (
    actorMembership.role === "editor" &&
    document.classification === "internal" &&
    document.editorsMayShare &&
    requestedGrant === "view"
  ) {
    return { allow: true, reason: "EDITOR_CAN_SHARE_VIEW" };
  }

  return { allow: false, reason: "INSUFFICIENT_SHARE_RIGHT" };
}
```

**Các giả định cần nêu rõ:** Ví dụ chỉ xét chia sẻ trực tiếp giữa **hai user cùng tenant**, tối đa một role/membership hiệu lực cho mỗi user trong mỗi tenant, và không hỗ trợ public link, external recipient hay nhóm. Nếu hệ thống cho phép nhiều role, phải có quy tắc gộp quyền được định nghĩa. Người được xem là owner vẫn phải có membership còn hiệu lực trong tenant. Phạm vi `restricted` và quyền `editor` ở đây là **quy định của sản phẩm giả định**, không phải chuẩn chung.

### Tích hợp chính sách vào API

Một endpoint `POST /documents/:documentId/shares` nên thực hiện:

1. Xác thực session/token, dựng actor từ nguồn đã xác minh; trả `401` nếu chưa xác thực hợp lệ.
2. Kiểm tra payload bằng schema: `recipientId` là định danh hợp lệ, `permission` chỉ nhận các giá trị được hỗ trợ; không nhận `isOwner`/`isAdmin`/`tenantId` làm căn cứ cấp quyền.
3. Tải **tài liệu từ ID thực**, người nhận đã được giải quyết về danh tính nội bộ, actor cùng membership/ACL còn hiệu lực và policy áp dụng.
4. Chạy `canShareDocument` trước khi tạo grant. Từ chối nếu policy không cho phép; không tiết lộ dữ liệu tài liệu hoặc người nhận qua thông báo lỗi.
5. Ghi grant với ràng buộc duy nhất phù hợp, thông tin `grantedBy`, phạm vi tenant, quyền được cấp và thời điểm; ghi audit.
6. Trả kết quả giới hạn, không gửi toàn bộ principal, danh sách ACL hoặc metadata nhạy cảm cho client.

Pseudo-code minh họa phạm vi transaction:

```ts
// Pseudo-code: các hàm tx.*, getActor, parseShareInput và reply là điểm tích hợp.
const actorIdentity = await getActorFromVerifiedSession(request);
if (!actorIdentity) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const input = parseShareInput(request.body); // kiểm tra enum và ID
if (!input.ok) return reply.status(400).send({ error: "INVALID_SHARE_INPUT" });

return database.transaction(async (tx) => {
  const actor = await tx.loadCurrentUserAndMemberships(actorIdentity.id);
  const document = await tx.loadDocumentForShare(request.params.documentId);
  const recipient = await tx.loadCurrentUserAndMemberships(input.recipientId);
  if (!actor || !document || !recipient) {
    return reply.status(404).send({ error: "NOT_FOUND" });
  }

  const decision = canShareDocument(actor, recipient, document, input.permission);
  if (!decision.allow) {
    await tx.auditDeniedShare(actor.id, document.id, decision.reason);
    return reply.status(403).send({ error: "ACCESS_DENIED" });
  }

  await tx.upsertDirectShare({
    tenantId: document.tenantId,
    resourceId: document.id,
    granteeId: recipient.id,
    permission: input.permission,
    grantedBy: actor.id,
  });
  await tx.auditGrantedShare(actor.id, document.id, recipient.id, input.permission);
  return reply.status(201).send({ status: "SHARED" });
});
```

Đây là **giả mã kiến trúc**, chưa phải endpoint hoàn chỉnh có thể chạy độc lập. Trong triển khai thật, callback transaction phải xử lý commit/rollback và response đúng đặc tính framework; transaction hoặc cơ chế khóa/điều kiện cập nhật phải bảo đảm **quyết định và ghi grant dựa trên trạng thái nhất quán**. Việc membership, phân loại tài liệu hoặc ACL thay đổi giữa lần đọc và lần ghi có thể dẫn đến lỗi **time-of-check to time-of-use (TOCTOU)**.

Không dùng `read: true` trong client để thay thế `document:share` trên server. Nếu dùng PDP tập trung, PEP cần truyền cả mức quyền dự kiến cấp và người nhận đã được kiểm chứng, rồi thực thi quyết định trước khi ghi ACL.

## 8. Quyền kế thừa, ReBAC và giới hạn cấp lại quyền

Trong **Relationship-Based Access Control (ReBAC)**, share có thể tạo một cạnh mới trong đồ thị quyền, chẳng hạn:

```text
document:doc_17#viewer@user:bob
```

Nếu Bob đã có quyền `viewer` trên folder cha và tài liệu kế thừa quyền từ folder, một grant mới trên tài liệu có thể là **đường cấp quyền thứ hai**. Thu hồi cạnh trực tiếp không nhất thiết khiến Bob mất quyền đọc vì quyền kế thừa vẫn còn. Muốn “thu hồi toàn bộ khả năng truy cập”, phải tính đến **mọi đường hợp lệ dẫn tới quyền hiệu lực**.

Tương tự, nếu tài liệu được chia sẻ với nhóm `team_finance`, việc thêm user mới vào nhóm có thể cho họ quyền trên nhiều tài nguyên. API quản lý thành viên nhóm vì vậy cũng là điểm nhạy cảm về phân quyền và cần chính sách riêng.

Các quy tắc phải được quyết định tường minh:

- Share tài liệu có kéo theo quyền trên folder cha hoặc tài liệu con không? Mặc định nên coi là **không**, trừ khi policy định nghĩa.
- Người nhận `edit` có được share tiếp không? Nếu có, quyền tối đa, số cấp ủy quyền và người được share cho phải được kiểm soát.
- Khi owner chuyển tài liệu sang tenant hoặc folder khác, những grant nào còn hiệu lực? Cần cơ chế đánh giá lại hoặc thu hồi.
- Khi quyền đến từ nhiều cạnh, `deny` và `allow` được kết hợp theo quy tắc nào? Không dùng mặc định của một thư viện mà không kiểm tra ngữ nghĩa policy.

Một cạnh `shared_with` là dữ liệu quyền cần quản lý; **không phải** một thuộc tính do client có thể thêm tùy ý để mở rộng truy cập.

## 9. Thu hồi quyền và vòng đời share

Một chức năng chia sẻ an toàn phải hỗ trợ toàn bộ vòng đời quyền:

```mermaid
stateDiagram-v2
    [*] --> Pending: Tạo lời mời
    Pending --> Active: Chấp nhận và kiểm tra lại
    Pending --> Revoked: Thu hồi
    Pending --> Expired: Quá hạn
    Active --> Revoked: Thu hồi quyền
    Active --> Expired: Hết hạn grant
    Revoked --> [*]
    Expired --> [*]
```

Grant trực tiếp có thể được kích hoạt ngay mà không qua trạng thái `Pending`. Trạng thái không chỉ phục vụ UI: PEP đọc tài nguyên phải đánh giá **grant còn hiệu lực**, quan hệ tenant, trạng thái chủ thể và các điều kiện chính sách hiện tại.

**Revoke** cũng là một action phải phân quyền. Người được cấp `view` thường không được thu hồi quyền của người khác; người đã share một tài liệu có thể chỉ được thu hồi grant do mình tạo, còn owner/tenant_admin có thể có quyền quản lý rộng hơn theo policy. Thu hồi quyền đọc **không nhất thiết** xóa được dữ liệu người nhận đã tải xuống trước đó; cần phân biệt thu hồi truy cập tương lai với khả năng thu hồi bản sao dữ liệu.

Với link sharing, thu hồi thường cần vô hiệu hóa capability/token, không chỉ ẩn link trên giao diện. Với hệ thống cache kết quả `Permit`, việc thay đổi ACL/role/quan hệ phải kích hoạt chiến lược làm mới hoặc vô hiệu hóa phù hợp với mức độ nhạy cảm.

## 10. Các lỗ hổng thường gặp ở Share action

| Lỗ hổng | Cách xuất hiện | Biện pháp |
| --- | --- | --- |
| **BOLA/IDOR** | Thay `documentId` để share tài liệu người khác | Lấy resource thật và kiểm tra quyền `share` trên từng ID |
| **Broken Function Level Authorization** | User có `read` tự gọi API quản lý share | Tách action `share:create`, `share:revoke`, `link:create` và enforce server |
| **Privilege escalation** | Người có quyền `view` tự cấp `edit` hoặc `owner` | Kiểm tra quyền tối đa grantor được cấp, mức grant được yêu cầu |
| **Cross-tenant sharing** | Dùng role tenant A để thêm recipient thuộc tenant B | Kiểm tra tenant thực tế của resource và chính sách người nhận |
| **Mass assignment** | Payload chứa `grantedBy`, `isAdmin` hoặc `tenantId` giả | Server tự xác định các trường nhạy cảm, chỉ nhận trường cho phép |
| **Confused deputy** | Service share thay user nhưng dùng quyền service rộng | Kiểm tra actor, delegated subject, scope và thời hạn ủy quyền |
| **Information disclosure** | API trả tên, email, ACL, metadata tài liệu khi share bị từ chối | Trả thông báo tối thiểu; kiểm tra quyền liệt kê chia sẻ |
| **Token/link leakage** | Link chứa bearer token bị ghi trong log, referrer hoặc chia sẻ nhầm | Token có phạm vi/hạn, bảo vệ lưu trữ, tránh log, hỗ trợ thu hồi |
| **Stale permission** | Role bị thu hồi nhưng token/cache quyền còn cũ | Nguồn quyền hiệu lực, TTL hợp lý và cơ chế thu hồi phù hợp |
| **TOCTOU** | Kiểm tra đủ quyền rồi quyền bị thay trước lúc ghi ACL | Kiểm tra và ghi nhất quán trong transaction hoặc guard tương đương |

Ngoài ra, các API tra cứu người nhận hoặc gửi lời mời phải hạn chế **user enumeration**, rate limit và lạm dụng thông báo. Không trả lời quá chi tiết việc một email có tài khoản hay đang ở tenant nào nếu người gửi không có quyền biết.

## 11. Kiểm toán và quản lý chính sách chia sẻ

Share là sự kiện **thay đổi quyền**, nên cần khả năng giải thích ai đã cấp hoặc thu hồi quyền nào, khi nào, trên resource nào và theo phiên bản chính sách nào. Bản ghi audit thường chứa:

- `actorId`, `subjectId` (nếu có ủy quyền), action cụ thể, `resourceId`, `tenantId`.
- Đối tượng nhận (định danh cần thiết), mức quyền trước/sau, kiểu chia sẻ, trạng thái grant, thời hạn.
- Kết quả `Permit`/`Deny`, mã lý do nội bộ, policy/version và dấu thời gian.
- Mã sự kiện cấp, sửa, chấp nhận, hết hạn hoặc thu hồi quyền.

Không ghi nguyên token chia sẻ, secret, toàn bộ nội dung tài liệu hay dữ liệu cá nhân không cần thiết. Với sự kiện bị từ chối, giữ đủ thông tin phục vụ điều tra nhưng hạn chế lộ metadata của tài nguyên ngoài phạm vi.

**PAP** nên quản lý ai được sửa chính sách `share`, cách duyệt thay đổi, phiên bản triển khai và khả năng rollback. Khi đổi policy chia sẻ (chẳng hạn từ “editor được share” sang “chỉ owner”), cần xác định tác động lên **grant đã tồn tại**: có thu hồi hồi tố hay chỉ áp dụng cho grant mới? Điều này phải được quyết định ở cấp chính sách và kiểm thử rõ ràng.

## 12. Ma trận kiểm thử Share action

Một bộ kiểm thử có giá trị phải bao phủ quyền của **người cấp**, trạng thái **người nhận**, **tài nguyên**, loại **grant** và biến đổi sau khi chia sẻ:

| Trường hợp | Kết quả cần đạt |
| --- | --- |
| Không xác thực hoặc token không hợp lệ | Không cho share; trả `401` hoặc phản hồi tương đương |
| Owner đang hoạt động, tài liệu `internal`, recipient cùng tenant | Cho `view` hoặc `edit` theo policy ví dụ |
| `editor` được bật `editorsMayShare`, chỉ cấp `view` | Cho phép theo policy ví dụ |
| `editor` cố cấp `edit` hoặc `viewer` cố share | Từ chối |
| Owner cố share tài liệu `archived` | Từ chối |
| Owner cố cấp `edit` cho tài liệu `restricted` | Từ chối theo policy ví dụ |
| Role `tenant_admin` ở B cố share tài liệu A | Từ chối, không lộ metadata A |
| Recipient bị disabled hoặc không là member của tenant resource | Từ chối qua luồng share nội bộ |
| Client tự sửa `isAdmin`, `ownerId`, `tenantId` hoặc `grantedBy` | Không làm thay đổi quyết định/cấp quyền |
| Cùng recipient được share lặp lại nhiều lần | Áp dụng idempotency/unique constraint theo thiết kế; không tạo grant ngoài ý muốn |
| Actor bị thu hồi quyền ngay trước lúc ghi grant | Không cấp quyền dựa trên trạng thái cũ |
| Thu hồi một grant nhưng recipient còn quyền từ folder/group | Quyền hiệu lực phản ánh các đường cấp quyền còn hợp lệ |
| Link share hết hạn hoặc đã bị thu hồi | Không thể dùng link truy cập tài nguyên |
| Lời mời được chấp nhận bằng tài khoản khác | Không kích hoạt quyền cho tài khoản không phải người nhận hợp lệ |
| Dữ liệu share bị từ chối | Response không tiết lộ danh sách người nhận, tenant hoặc nội dung resource |
| Chuyển tài liệu sang tenant/folder khác | Grant và kế thừa được xử lý theo policy chuyển đổi đã định |

### Bài tập tình huống

**Tình huống A.** Alice có quyền `document:read` trong tenant A nhưng không có quyền `document:share`. Alice gọi trực tiếp `POST /documents/doc_17/shares` với `permission: "view"`. Hệ thống nên xử lý thế nào?

**Đáp án:** Từ chối. Quyền đọc không tự bao gồm quyền cấp quyền cho người khác; API phải kiểm tra action `share`.

**Tình huống B.** Bob có quyền `view` trên folder và một tài liệu con qua kế thừa. Owner thu hồi grant `view` trực tiếp trên tài liệu, nhưng Bob vẫn xem được. Có chắc việc thu hồi bị lỗi không?

**Đáp án:** Chưa chắc. Bob có thể vẫn có quyền từ folder hoặc group. Phải tính quyền hiệu lực qua tất cả các quan hệ hợp lệ; nếu yêu cầu là chặn hoàn toàn Bob, policy cần xử lý những đường cấp quyền còn lại.

**Tình huống C.** Một dịch vụ nhận `resourceId` và `recipientId` từ client, dùng vai trò `service_admin` của chính nó để tạo ACL mà không xác minh người gọi được share tài liệu. Đây là rủi ro gì?

**Đáp án:** Dịch vụ có thể trở thành **confused deputy**, bị lợi dụng để cấp quyền trái phép. Phải xác thực actor, kiểm tra quyền share nhân danh caller và scope ủy quyền, giới hạn quyền service.

**Tình huống D.** Alice tạo public link `view` hết hạn trong 24 giờ. Ngay sau đó tenant thay policy thành “cấm public link”. Link cũ có tiếp tục hoạt động không?

**Đáp án:** Phụ thuộc quy tắc hiệu lực được thiết kế. Chính sách cần quy định liệu thay đổi có thu hồi link đã phát hành hay chỉ chặn tạo link mới; quyết định phải được thực thi nhất quán và được kiểm thử. Với yêu cầu bảo mật nghiêm ngặt, cần cơ chế vô hiệu hóa link cũ.

## 13. Nguyên tắc ghi nhớ

**Share action là quyết định cho phép một chủ thể thay đổi quyền truy cập của chủ thể khác.** Do đó phải kiểm tra đầy đủ **người cấp – hành động và mức quyền – tài nguyên – người nhận – ngữ cảnh**, thay vì chỉ kiểm tra người cấp đã đăng nhập hay đã có quyền xem.

Tại server, hãy dùng dữ liệu chủ thể và tài nguyên từ nguồn tin cậy, kiểm tra role/membership đúng tenant, giới hạn mức quyền được grant, định nghĩa cơ chế chia sẻ ngoài tenant riêng, bảo vệ link capability, kiểm soát toàn bộ vòng đời từ tạo đến thu hồi và lưu dấu vết kiểm toán. Kiểm thử kỹ trường hợp từ chối, thay ID tài nguyên, vượt quyền cấp, quyền kế thừa và trạng thái thay đổi đồng thời sẽ giúp phát hiện lỗ hổng ngay cả khi giao diện chia sẻ có vẻ hoạt động đúng.
