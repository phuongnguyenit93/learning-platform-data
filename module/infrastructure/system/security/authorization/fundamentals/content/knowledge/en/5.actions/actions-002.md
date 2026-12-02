# Create action

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **create action** trong authorization và lý do kiểm tra quyền tạo khác với kiểm tra quyền đọc, sửa hoặc xóa một đối tượng đã tồn tại.
- Mô hình hóa yêu cầu tạo bằng **chủ thể – hành động – tài nguyên đích – ngữ cảnh**, kể cả khi đối tượng mới **chưa có ID**.
- Thiết kế chính sách kết hợp **RBAC, ABAC, quyền trên đối tượng cha (parent/container)** và **phạm vi tenant** để quyết định ai được tạo gì, ở đâu, với thuộc tính nào.
- Thực thi `document:create` tại server; chống **mass assignment**, thay đổi `tenantId`/`ownerId`, tạo gián tiếp qua API khác và lỗi kiểm tra quyền trước khi ghi.
- Xây dựng ma trận kiểm thử, nhật ký kiểm toán và cách quản lý policy cho hành động tạo.

## 1. Create action là gì?

Trong một hệ thống phân quyền, **action** là hành động nghiệp vụ mà một chủ thể muốn thực hiện, chẳng hạn `document:read`, `document:update`, `invoice:approve` hoặc **`document:create`**. **Create action** là yêu cầu **tạo một tài nguyên mới** hoặc **tạo một bản ghi có ý nghĩa nghiệp vụ**.

Ví dụ: Lan gửi `POST /tenants/A/projects/P1/documents` để tạo tài liệu mới trong dự án P1. API cần trả lời:

> Lan, tại tenant A, có được phép tạo **tài liệu** trong **dự án P1** với các thuộc tính được yêu cầu hay không?

Đây là một **quyết định cấp quyền**. Trước đó, bước **authentication** chỉ xác định ai thực sự đang gọi API. Lan có phiên đăng nhập hợp lệ không có nghĩa Lan được tạo tài liệu trong mọi dự án.

Điều đặc biệt của `create` là **đối tượng được tạo chưa tồn tại**. Chính sách không thể dựa vào `newDocument.id` hoặc ACL đã gắn trên chính đối tượng mới như ở thao tác `read/update/delete`. Thay vào đó, nó thường đánh giá quyền đối với **loại tài nguyên**, **tenant**, **đối tượng cha**, **phạm vi dự kiến tạo** và **thuộc tính đề xuất**.

| Action | Tài nguyên cần xem xét khi ra quyết định | Ví dụ |
| --- | --- | --- |
| `document:read` | Tài liệu **đang tồn tại** và ACL/trạng thái của nó | Lan được xem tài liệu D1 không? |
| `document:update` | Tài liệu đang tồn tại và các trường muốn sửa | Lan được đổi tiêu đề D1 không? |
| `document:delete` | Tài liệu đang tồn tại và ràng buộc xóa | Lan được xóa D1 không? |
| **`document:create`** | Loại tài nguyên sẽ tạo, **project chứa nó**, tenant và **thuộc tính dự kiến** | Lan được tạo tài liệu mới trong P1 không? |

**Phân biệt thuật ngữ:** Ở đây, “Create action” là **thao tác tạo một tài nguyên**. Việc **khai báo thêm action/permission mới vào danh mục chính sách** (ví dụ lần đầu định nghĩa quyền `document:create`) là công việc quản trị policy khác; không được mở API cho client tùy ý tự tạo tên quyền rồi tự gán quyền.

## 2. Biểu diễn đúng yêu cầu tạo

Ta có thể viết một yêu cầu cấp quyền tổng quát:

```text
authorize(subject, action, target, context) -> PERMIT | DENY

subject = user:lan, thành viên tenant A, role contributor
action  = document:create
target  = type:document, parent:project/P1 (tenant A)
context = project đang active, muốn tạo visibility=private
```

Đối với create, `target` cần thể hiện **địa điểm và phạm vi sẽ chứa đối tượng mới**. Có thể tách thành các phần:

| Thành phần | Dữ liệu kiểm tra | Nguồn đáng tin |
| --- | --- | --- |
| **Subject** | `subject.id`, trạng thái tài khoản, tư cách thành viên và role trong tenant | Danh tính đã xác thực, kho membership do server tra cứu |
| **Action** | `document:create` | Endpoint/service xác định cố định theo nghiệp vụ |
| **Target resource type** | Tạo `document` hay `project`, không nhầm với đối tượng cha | Chính API hoặc command đang thực hiện |
| **Parent/scope** | `project.id`, `project.tenantId`, project membership, trạng thái project | Bản ghi project do server nạp và kiểm chứng |
| **Proposed attributes** | `visibility`, phân loại dữ liệu, tên, nội dung có ràng buộc | Dữ liệu client gửi **sau validation**, đối chiếu với chính sách đáng tin |
| **Context** | Tenant đang hoạt động, thời điểm, nguồn request, hạn mức, cờ khóa | Context do server xác minh hoặc tự tính |

Một điểm rất quan trọng: giá trị `tenantId` và `projectId` có thể xuất hiện trong URL, nhưng client **chỉ đề xuất nơi tạo**. Server phải kiểm chứng rằng:

1. Chủ thể là thành viên hợp lệ của tenant đã chọn.
2. Project thực sự thuộc tenant đó.
3. Chủ thể có quyền `document:create` **trong project ấy**.
4. Các thuộc tính của tài liệu định tạo không vi phạm chính sách, ví dụ không được xuất bản cho cả tenant khi project cấm chia sẻ rộng.

Đừng dùng các trường `createdBy`, `ownerId`, `tenantId`, `role` hoặc `acl` từ request body làm căn cứ cấp quyền: đây là những trường client có thể giả mạo. Chúng phải được server **xác định hoặc kiểm soát qua API quản trị riêng**.

## 3. Luồng ra quyết định create ở server

```mermaid
flowchart TD
    A[Client gửi yêu cầu tạo] --> B[Server xác thực actor]
    B --> C{Danh tính hợp lệ?}
    C -->|Không| X[401]
    C -->|Có| D[Phân tích và kiểm tra dữ liệu đầu vào]
    D --> E[Đọc tenant membership và parent từ DB]
    E --> F{Parent và tenant đúng phạm vi?}
    F -->|Không| Y[403 hoặc 404 theo chính sách]
    F -->|Có| G[PDP đánh giá action:create, role, attributes, context]
    G --> H{PERMIT?}
    H -->|Không| Z[403 / từ chối, ghi log]
    H -->|Có| I[Kiểm tra lại điều kiện cần thiết khi ghi]
    I --> J[Server gán tenant, owner, ID và tạo đối tượng]
    J --> K[201 Created / kết quả và audit]
```

Theo kiến trúc chính sách:

- **PEP – Policy Enforcement Point:** Controller/service chặn thao tác và buộc kết quả `PERMIT/DENY` có hiệu lực.
- **PDP – Policy Decision Point:** Hàm hoặc dịch vụ đưa ra quyết định dựa trên subject, action, target và context.
- **PIP – Policy Information Point:** Kho thông tin đáng tin về role, group, project, tenant, hạn mức và trạng thái.
- **PAP – Policy Administration Point:** Nơi quản lý chính sách, quyền và phiên bản, có review và kiểm thử.

Không phải request tạo nào cũng kết thúc bằng `201`. Nếu dữ liệu không hợp lệ có thể trả `400/422`; thiếu xác thực hợp lệ thường là `401`; thiếu quyền là `403`; đối tượng cha không tồn tại trong phạm vi có thể là `404`. Nếu xảy ra xung đột phiên bản/khóa duy nhất có thể dùng `409`. **Mã HTTP mô tả kết quả**, không thay thế quyết định phân quyền.

## 4. Kết hợp RBAC, ABAC, quyền parent và tenant

Ví dụ sản phẩm lưu tài liệu trong các dự án thuộc từng tenant. Ta quy định:

| Điều kiện | Quy tắc |
| --- | --- |
| **Tenant isolation** | Actor và project phải thuộc cùng tenant đang xử lý; không có quyền mặc định xuyên tenant. |
| **RBAC** | Chỉ `contributor` hoặc `admin` **trong tenant đó** có quyền tạo tài liệu. |
| **Quyền cấp đối tượng cha** | Actor phải nằm trong danh sách người được tạo tài liệu của **project cụ thể** (hoặc một ACL/group tương đương). |
| **ABAC – trạng thái** | Project phải đang `active`; khi `archived` thì từ chối. |
| **ABAC – dữ liệu dự kiến** | Không tạo tài liệu có `visibility=tenant` khi project chỉ cho phép `private`. |
| **Mặc định** | Không thỏa bất kỳ điều kiện bắt buộc nào thì `DENY`. |

Giả sử Lan là `contributor` trong tenant A và được tạo tài liệu ở P1; Minh cũng là `contributor` trong A nhưng chỉ có quyền tạo ở P2. Lan được tạo trong P1, Minh bị từ chối ở P1 dù **vai trò giống nhau**. Họ không được dùng role của A để tạo dữ liệu trong tenant B.

Một chính sách có thể diễn đạt:

```text
PERMIT document:create khi và chỉ khi:
    subject.active
    AND membership(subject, tenant).active
    AND membership.role IN {contributor, admin}
    AND project.tenantId == tenant
    AND project.status == active
    AND subject có quyền create ở project
    AND proposedAttributes phù hợp quy định của project
DENY trong mọi trường hợp còn lại.
```

Các điều kiện cho phép **phải kết hợp bằng AND** theo chính sách minh họa này. Một grant ACL `DENY` riêng, nếu hệ thống hỗ trợ, cũng cần cách ưu tiên rõ ràng như **deny-overrides**. Không nên biến `admin` thành cờ bỏ qua mọi ràng buộc tenant, trạng thái hoặc an toàn nghiệp vụ.

## 5. Authorization cho create: quyền đối với đối tượng chưa tồn tại

Create làm lộ một bẫy thiết kế: **“kiểm tra quyền đối tượng” không đồng nghĩa “chỉ có thể kiểm tra một ID đối tượng đã có”**.

Các kiểu target thường gặp:

| Kiểu tạo | Target nên kiểm tra | Ví dụ quyền |
| --- | --- | --- |
| Tạo đối tượng **trong container** | Tenant + thư mục/dự án chứa | `document:create` trên project P1 |
| Tạo tài nguyên **cấp tenant** | Tenant + loại tài nguyên + quota/chính sách | `project:create` trong tenant A |
| Tạo **con** của một đối tượng | Đối tượng cha và quan hệ tới actor | `comment:create` trên ticket T9 |
| Tạo tài khoản hoặc thành viên | Tenant + mục tiêu được mời + quyền quản trị | `member:invite` vào tenant A |
| Tạo đối tượng nhạy cảm | Đối tượng cha + thuộc tính dự kiến + tách biệt nhiệm vụ | `payment:create` dưới tài khoản được phép |

Ví dụ quyền `comment:create` trên ticket khác quyền `ticket:update`. Người dùng có thể được phép bình luận nhưng không được đổi chủ ticket hoặc trạng thái. Tương tự, tạo project mới không phải là quyền tự thêm bản thân làm admin tenant.

Đối với hệ thống dùng **ACL** hoặc **ReBAC**, policy có thể dựa trên `canCreateChild(subject, parent)`. Đối với **ABAC**, policy có thể kiểm soát `draft.classification`, `draft.visibility` và nhãn bảo mật. Với **RBAC**, role cho phép thực hiện loại thao tác. Phải kết hợp chúng với ranh giới tenant.

Sau khi tạo xong, quyền **read/update/delete** đối với đối tượng mới là **các quyết định riêng**. Chính sách phải xác định owner và ACL ban đầu ở thời điểm tạo; đừng mặc nhiên suy luận “người tạo được toàn quyền” nếu nghiệp vụ không quy định như vậy.

## 6. Ví dụ TypeScript: quyết định quyền tạo tài liệu

Ví dụ dưới đây là một **PDP thuần** cho `document:create`. Dữ liệu về actor, membership, project do server nạp từ nguồn có thẩm quyền; `draft` được tạo sau khi validation. Ví dụ quy định `admin` và `contributor` đều cần quyền create ở project. Việc yêu cầu quyền ở project riêng là **lựa chọn chính sách minh họa**, không phải quy tắc chung cho mọi hệ thống.

```ts
type Role = "viewer" | "contributor" | "admin";
type Visibility = "private" | "tenant";
type Action = "document:create";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Principal = {
  id: string;
  active: boolean;
  memberships: Record<string, Membership | undefined>;
};

type Project = {
  id: string;
  tenantId: string;
  status: "active" | "archived";
  creatorIds: string[]; // Tập ID được phép tạo, do server quản lý.
  allowTenantVisibility: boolean;
};

type DocumentDraft = {
  title: string;
  body: string;
  visibility: Visibility;
};

type CreateRequest = {
  subject: Principal | null;
  action: Action;
  activeTenantId: string;
  parent: Project;
  draft: DocumentDraft;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-create-v1";

function decision(
  effect: Decision["effect"], reason: string
): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function authorizeCreate(req: CreateRequest): Decision {
  const { subject, action, activeTenantId, parent, draft } = req;
  if (!subject || !subject.active) {
    return decision("DENY", "NO_ACTIVE_SUBJECT");
  }
  if (action !== "document:create") {
    return decision("DENY", "UNSUPPORTED_ACTION");
  }
  if (!activeTenantId || parent.tenantId !== activeTenantId) {
    return decision("DENY", "TENANT_MISMATCH");
  }

  const membership = subject.memberships[activeTenantId];
  if (!membership?.active ||
      membership.tenantId !== activeTenantId) {
    return decision("DENY", "NO_TENANT_MEMBERSHIP");
  }
  if (membership.role !== "contributor" &&
      membership.role !== "admin") {
    return decision("DENY", "ROLE_NOT_ALLOWED");
  }
  if (parent.status !== "active") {
    return decision("DENY", "PROJECT_NOT_ACTIVE");
  }
  if (!parent.creatorIds.includes(subject.id)) {
    return decision("DENY", "NO_PARENT_CREATE_RIGHT");
  }

  // Kiểm tra cả thuộc tính mà đối tượng MỚI dự kiến mang.
  if (draft.visibility !== "private" &&
      draft.visibility !== "tenant") {
    return decision("DENY", "INVALID_VISIBILITY");
  }
  if (draft.visibility === "tenant" &&
      !parent.allowTenantVisibility) {
    return decision("DENY", "TENANT_VISIBILITY_FORBIDDEN");
  }
  if (typeof draft.title !== "string" ||
      draft.title.trim().length === 0 ||
      typeof draft.body !== "string") {
    return decision("DENY", "INVALID_DRAFT");
  }

  return decision("PERMIT", "CREATE_ALLOWED");
}
```

Hàm trên **không tự ghi database**. Nó có thể được unit test riêng và được gọi bởi API, service command hoặc batch job. Một số điểm cần hiểu:

- `activeTenantId` do client chọn chỉ là **tham số mục tiêu**; quyền tenant được kiểm tra qua membership tin cậy và `parent.tenantId`.
- `creatorIds` minh họa quyền tại đối tượng cha. Khi dùng group/ACL/role binding, PIP phải tính **quyền hiệu lực** từ quan hệ đang có hiệu lực, tránh tin danh sách group client tự gửi.
- `visibility` là thuộc tính **dự kiến của tài liệu mới**; phải kiểm tra trước khi tạo để không vô tình phát hành tài liệu ra phạm vi rộng hơn.
- Trong code thực tế, cần **validation schema runtime** cho mọi thuộc tính quan trọng, bởi kiểu TypeScript không ngăn payload JSON giả mạo trong lúc chạy.
- Quyết định `PERMIT` chỉ đúng với **dữ liệu và thời điểm đã kiểm tra**; trước khi commit, điều kiện còn nhạy cảm cần được bảo vệ lại.

## 7. Ví dụ endpoint: không để client chọn owner, tenant hay ACL

Một lỗ hổng phổ biến ở API create là **mass assignment**: lấy toàn bộ JSON body rồi truyền thẳng vào ORM. Nếu body chứa `createdBy`, `tenantId`, `acl` hoặc `isPublished`, kẻ tấn công có thể cố tạo bản ghi dưới danh nghĩa người khác, tenant khác hoặc với quyền truy cập rộng.

**Mẫu nguy hiểm:**

```ts
// VÍ DỤ SAI — không dùng trong ứng dụng thật.
const document = await db.documents.create({
  data: request.body, // Body có thể chứa tenantId, createdBy, acl...
});
```

**Luồng an toàn hơn (pseudocode, phụ thuộc framework/ORM):**

```ts
async function createDocumentHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  const tenantId = request.params.tenantId;
  const projectId = request.params.projectId;

  // Chỉ nhận title, body, visibility; từ chối unknown/forbidden fields
  // như id, tenantId, projectId, createdBy, ownerId, role, acl.
  const draft = parseDocumentDraftStrict(request.body);
  if (!draft.ok) return http(422);

  const subject = await loadTrustedPrincipal(identity.id);
  const project = await db.projects.findFirst({
    where: { id: projectId, tenantId },
  });
  if (!project) return http(404);

  const check = authorizeCreate({
    subject,
    action: "document:create",
    activeTenantId: tenantId,
    parent: project,
    draft: draft.value,
  });
  auditAuthorizationDecision(identity.id, project.id, check);
  if (check.effect !== "PERMIT") return http(403);

  return db.transaction(async tx => {
    // Bảo vệ lại trạng thái project/membership/quyền khi commit,
    // kết hợp khóa hoặc điều kiện ghi tùy yêu cầu nhất quán của DB.
    const current = await reloadCreatePolicyFacts(tx, identity.id,
      projectId, tenantId);
    const recheck = current && authorizeCreate({
      subject: current.subject,
      action: "document:create",
      activeTenantId: tenantId,
      parent: current.project,
      draft: draft.value,
    });
    if (!recheck || recheck.effect !== "PERMIT") {
      throw new AccessDeniedError();
    }

    const created = await tx.documents.create({
      data: {
        tenantId: current.project.tenantId,
        projectId: current.project.id,
        createdBy: identity.id,
        title: draft.value.title,
        body: draft.value.body,
        visibility: draft.value.visibility,
        // ID, ACL mặc định, timestamps do server/DB xác định.
      },
    });
    return http(201, allowedCreateResponse(created));
  });
}
```

Đây là **pseudocode**: các hàm `verifySession`, `parseDocumentDraftStrict`, `reloadCreatePolicyFacts`, `AccessDeniedError` và `allowedCreateResponse` cần được hiện thực trong ứng dụng. Điều kiện transaction **chỉ đủ mạnh** nếu cơ chế khóa/isolation/conditional write của database ngăn được thay đổi bất hợp lệ giữa kiểm tra cuối và thao tác ghi. Với quyền nhạy cảm, hãy xác định rõ yêu cầu thu hồi tức thời và chọn cơ chế đồng bộ phù hợp.

**Nguồn giá trị tin cậy sau khi tạo:**

| Trường | Ai quyết định? | Vì sao? |
| --- | --- | --- |
| `id` | Server/DB | Tránh chiếm ID hoặc tạo liên kết không hợp lệ |
| `tenantId` | Từ project thật đã nạp và kiểm chứng | Ngăn tạo chéo tenant |
| `projectId` | Từ đối tượng cha đã xác minh | Ngăn gắn tài liệu vào project không được phép |
| `createdBy` | Từ principal đã xác thực | Ngăn giả mạo chủ sở hữu/người tạo |
| `acl`/quyền mặc định | Chính sách server; thao tác chia sẻ riêng khi cần | Ngăn tự cấp quyền nâng cao |
| `title`, `body`, `visibility` | Client đề xuất sau validation **và** policy | Dữ liệu nghiệp vụ vẫn phải tuân thủ giới hạn |

Không phải cứ tài liệu được tạo thành công thì người tạo có quyền sửa/xóa/chia sẻ vô hạn. Quyền sau tạo phải theo policy read/update/delete riêng, và default ACL phải được áp dụng nhất quán.

## 8. Những đường tạo gián tiếp dễ bị bỏ sót

Trong ứng dụng thực, dữ liệu mới có thể xuất hiện từ nhiều đường gọi, không chỉ nút “Tạo” trên UI:

| Đường thao tác | Điều cần kiểm soát |
| --- | --- |
| `POST /documents` | Kiểm tra `document:create` trên tenant và parent trước khi insert |
| `PUT /documents/{id}` có upsert | Nhánh **insert** cần quyền create, nhánh update cần quyền update; không dùng cùng một kiểm tra mơ hồ |
| Sao chép tài liệu (`duplicate/copy`) | Kiểm tra quyền **đọc nguồn** và **tạo tại đích**; không tự sao chép ACL nhạy cảm |
| Import CSV hoặc tạo hàng loạt | Kiểm tra từng đối tượng/phạm vi đích, giới hạn số lượng, xử lý lỗi từng phần an toàn |
| Tạo qua API nội bộ/GraphQL | Cưỡng chế quyền ở service/command dùng chung, không chỉ ở gateway hoặc UI |
| Job nền, sự kiện, workflow | Kiểm tra service principal hoặc ngữ cảnh ủy quyền phù hợp; xác định rõ ai là actor thật |
| Tạo comment, invitation, file attachment | Quyền `comment:create`, `member:invite`, `attachment:create` riêng; không suy từ quyền sửa parent |
| Tạo bằng quyền admin | Vẫn áp ranh giới tenant, trạng thái tài nguyên, audit và nghĩa vụ nghiệp vụ trừ khi có ngoại lệ rõ |

Ví dụ, user chỉ được xem tài liệu nguồn ở tenant A nhưng muốn **copy sang project B**. Được đọc nguồn không đồng nghĩa được tạo ở B; cần kiểm tra **hai hành động trên hai tài nguyên/phạm vi**. Nếu thuộc tính phân loại dữ liệu không cho phép mang sang tenant khác thì cũng phải từ chối dù người dùng có quyền tạo ở B.

Ở hệ thống dùng sự kiện không đồng bộ, quyền của người dùng có thể thay đổi sau khi job được đưa vào hàng đợi. Thiết kế phải làm rõ xử lý theo quyền tại **thời điểm gửi yêu cầu** hay **thời điểm thực thi**, phù hợp mức rủi ro; không để worker dùng tài khoản có đặc quyền rộng để vô tình bỏ qua ranh giới tenant (**confused deputy**).

## 9. Quản lý policy và kiểm toán create

Một action nên có **tên quyền ổn định, mang nghĩa nghiệp vụ**, ví dụ `document:create`, `invoice:create`, `project:create`. Tránh suy toàn bộ quyền từ HTTP verb: `POST` có thể là thao tác search, approve, import hoặc create; `PUT` đôi khi có thể tạo đối tượng mới.

Khi thêm action mới:

1. Xác định rõ **loại tài nguyên**, **phạm vi** và **điều kiện cho phép**.
2. Gán quyền cho role/group/ACL có phạm vi phù hợp, review theo **least privilege**.
3. Cập nhật PDP/PEP, schema đầu vào, quy tắc owner/ACL mặc định.
4. Kiểm thử các quyền khác nhau ở từng tenant và parent, mặc định `DENY` đối với hành động chưa cấu hình.
5. Quản lý phiên bản policy và có phương án rollback khi quyền mở quá rộng.

Lưu audit cho cả **quyết định** và **kết quả insert**. Một bản ghi hữu ích có thể gồm:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `timestamp`, `requestId` | Thời điểm và ID tương quan | Ghép request với các bước xử lý |
| `subjectId`, `tenantId` | `user:lan`, `tenant:A` | Ai yêu cầu tại tenant nào |
| `action`, `resourceType`, `parentId` | `document:create`, `document`, `project:P1` | Tạo loại gì và trong container nào |
| `decision`, `reason`, `policyVersion` | `DENY`, `ROLE_NOT_ALLOWED`, `v1` | Giải thích quyết định theo phiên bản |
| `createdResourceId` (nếu thành công) | `document:D20` | Liên kết tới đối tượng mới |
| `executionOutcome` | `committed`, `blocked`, `failed` | Phân biệt cho phép với giao dịch thành công |

Không ghi access token, mật khẩu, toàn bộ body chứa nội dung tài liệu hoặc dữ liệu nhạy cảm không cần thiết. Mã lý do chi tiết có thể chỉ nằm trong log nội bộ, vì thông báo client quá cụ thể có thể tiết lộ sự tồn tại của project hoặc tenant khác.

## 10. Ma trận kiểm thử quyền create

Giả sử Lan là `contributor` tại tenant A, được phép tạo tài liệu trong project P1; P1 thuộc A, đang `active`, chỉ cho phép `visibility=private`. P2 cũng thuộc A nhưng Lan **không** có quyền tạo; P3 thuộc tenant B. Các ca sau kiểm tra **quyết định** và **hành vi thật ở API/DB**:

| Ca | Tình huống | Quyết định kỳ vọng | Kiểm chứng tại server |
| --- | --- | --- | --- |
| 1 | Lan tạo tài liệu private ở P1 | `PERMIT` | Có bản ghi mới, tenant/owner lấy từ server |
| 2 | Lan tạo tài liệu `visibility=tenant` ở P1 | `DENY` | Không tạo bản ghi |
| 3 | Lan tạo tài liệu ở P2 | `DENY` | Không được dùng role tenant để vượt ACL project |
| 4 | Lan gọi tenant A nhưng đưa `projectId=P3` thuộc B | `DENY`/`404` | Không có bản ghi ở A hoặc B |
| 5 | Người dùng `viewer` tại A được thêm vào danh sách creator P1 | `DENY` | Quyền parent không thay thế role tạo |
| 6 | Tài khoản Lan bị vô hiệu hóa hoặc mất membership A | `DENY` | Không ghi mới sau hiệu lực thu hồi |
| 7 | P1 chuyển sang `archived` | `DENY` | Không tạo trong project đóng |
| 8 | Body giả mạo `createdBy`, `tenantId`, `acl` | Từ chối input hoặc bỏ qua trường theo quy ước an toàn | Không chấp nhận giá trị giả mạo |
| 9 | `PUT` upsert vào ID chưa tồn tại; actor chỉ có quyền update | `DENY` cho nhánh create | Không insert bằng quyền update |
| 10 | Được đọc tài liệu ở A, copy sang project P3 của B khi không có quyền tạo ở B | `DENY` | Không tạo bản sao tại B |
| 11 | Thu hồi quyền ở P1 giữa check và insert | Không ghi trái quyền theo hợp đồng thu hồi | Transaction/conditional write bảo vệ điều kiện |
| 12 | Server thiếu membership/role hoặc PDP lỗi | `DENY` (fail closed) | Không chuyển lỗi thành `PERMIT` |
| 13 | Hành động mới `document:publish-and-create` chưa có policy | `DENY` | Không dùng fallback “đã đăng nhập” |

Các phương pháp kiểm thử nên phối hợp:

- **Unit test PDP:** tạo các tổ hợp role, project status, tenant và draft; thử đúng ranh giới `visibility`, thiếu quyền và xung đột deny/permit.
- **Integration test API/DB:** gọi trực tiếp endpoint với nhiều principal, đổi `tenantId`, `projectId` và body; xác nhận **không tạo bản ghi** ở các ca bị từ chối.
- **Property-based test:** với mọi project thuộc tenant B, actor chỉ có quyền ở A không thể tạo trong B; với mọi project `archived`, không actor nào được tạo nếu policy không có ngoại lệ rõ ràng.
- **Race/concurrency test:** thu hồi membership, đổi trạng thái project và thay ACL trong khi request chờ commit.
- **Đường tạo gián tiếp:** kiểm tra copy, import, upsert, GraphQL và job nền chứ không chỉ nút tạo ở UI.

Khi có thay đổi policy, bảng kỳ vọng phải được review theo yêu cầu nghiệp vụ trước khi cập nhật test, tránh để test chỉ lặp lại điều kiện đang viết trong code.

## 11. Bài tập tình huống

Một nền tảng quản lý dự án có hai tenant `North` và `South`:

- An là `contributor` của `North`, nằm trong danh sách được tạo ở project `N-1` nhưng không ở `N-2`.
- `N-1` đang `active` và chỉ cho phép tài liệu `private`; `N-2` đang `archived`.
- Bình là `admin` của `South`, không là thành viên của `North`.
- API `POST /tenants/{tenantId}/projects/{projectId}/documents` áp policy ở mục 4.

Xác định có cho phép tạo không, và vì sao:

1. An tạo tài liệu `private` ở `North/N-1`.
2. An tạo tài liệu `tenant` ở `North/N-1`.
3. An tạo tài liệu `private` ở `North/N-2`.
4. Bình tạo tài liệu ở `North/N-1` bằng vai trò admin tại `South`.
5. An tạo tài liệu ở `North/N-1` nhưng gửi body có `createdBy="binh"` và `tenantId="South"`.
6. Một job đã nhận yêu cầu tạo ở N-1, nhưng ngay trước khi ghi An bị thu hồi quyền.

**Đáp án tham khảo:**

| Câu | Kết quả | Lý do |
| --- | --- | --- |
| 1 | `PERMIT` | Đúng tenant, role, quyền parent, trạng thái và visibility |
| 2 | `DENY` | Dữ liệu dự kiến tạo có visibility vượt policy project |
| 3 | `DENY` | Project archived và An không có quyền ở N-2 |
| 4 | `DENY` | Admin ở South không cấp quyền trong North |
| 5 | Không tạo từ body giả mạo | Schema strict từ chối trường cấm; server luôn kiểm soát owner/tenant |
| 6 | Phụ thuộc hợp đồng thu hồi; không được ghi trái quyền khi yêu cầu hiệu lực tức thời | Cần tái kiểm tra và ràng buộc giao dịch phù hợp |

## 12. Ghi nhớ khi triển khai

**Create action được quyết định trước khi đối tượng mới tồn tại.** Vì vậy, câu hỏi đúng là: **ai muốn tạo loại tài nguyên gì, trong tenant và parent nào, với những thuộc tính nào, tại thời điểm nào?** Quyết định cần dùng danh tính đã xác thực, role theo tenant, quyền trên parent/ACL, thuộc tính ABAC và ngữ cảnh đáng tin. Server phải buộc thực thi `document:create`, tự quyết định ID/owner/tenant/ACL, không cho phép các đường tạo gián tiếp bỏ qua policy, và kiểm tra lại các tiền điều kiện quan trọng khi ghi. Chính sách phải **mặc định từ chối, có kiểm toán và được kiểm thử ở cả PDP lẫn API/DB**.
