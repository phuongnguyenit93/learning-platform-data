# Xác định action trong vòng đời xử lý request

## Mục tiêu học tập

Khi một request đến server, hệ thống không chỉ cần biết **ai** đang gửi yêu cầu và **đối tượng nào** bị tác động, mà còn phải biết chính xác **người đó muốn làm gì**. Bước **xác định action** (action identification) biến một yêu cầu kỹ thuật như `PATCH /courses/42`, GraphQL mutation hoặc message của worker thành **hành động nghiệp vụ có tên và ý nghĩa rõ ràng** để đưa vào quyết định authorization.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, action là một thành phần của mô hình:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

Ví dụ: người dùng An có quyền `course:update_content` trên khóa học `course-42` nhưng **không có** quyền `course:publish`. Nếu cùng một endpoint cho phép An thay đổi cả `title` và `status` mà luôn đánh giá `course:update_content`, hệ thống đã xác định sai action và có thể cho phép xuất bản trái quyền.

Sau khi hoàn thành bài học, bạn có thể:

1. Phân biệt **action nghiệp vụ** với HTTP method, route, permission, role và sự kiện.
2. Xác định canonical action từ **ý nghĩa thao tác và tác động thật**, bằng ánh xạ đáng tin cậy ở server.
3. Thiết kế action đủ chi tiết cho các hoạt động đọc, tạo, cập nhật, xuất bản, chia sẻ, xuất dữ liệu và quản trị.
4. Xử lý các trường hợp có nhiều hành động trong một request, nested resource, virtual resource, batch, GraphQL, WebSocket và job nền.
5. Đưa action cùng subject, resource và context tới PDP, rồi thực thi quyết định tại PEP với ranh giới object/tenant.
6. Ghi audit và kiểm thử để bảo đảm không thể thay tên action hoặc payload nhằm vượt quyền.

## 1. Xác định action nằm ở đâu trong request lifecycle?

Một vòng đời request authorization thường có các bước logic:

```mermaid
flowchart TD
    A[Client gửi HTTP, RPC, message] --> B[Định tuyến và chuẩn hóa request]
    B --> C[Xác thực subject hoặc tạo anonymous subject]
    C --> D[Xác định action nghiệp vụ ở server]
    D --> E[Xác định resource và tenant tin cậy]
    E --> F[Thu thập context và thuộc tính từ PIP]
    F --> G[PDP đánh giá subject-action-resource-context]
    G -->|Permit hợp lệ| H[PEP thực thi đúng action và phạm vi]
    G -->|Deny hoặc không xác định| I[PEP từ chối, không side effect]
    H --> J[Ghi nhận kết quả thực thi]
    I --> J
```

Sơ đồ là thứ tự **khái niệm**. Một triển khai có thể xác định action ngay sau khi match route, trước khi kiểm tra session; cũng có thể cần xác thực và tải resource trước khi xác định một biến thể action. Điều quan trọng là **action phải rõ và được đánh giá trước khi thực hiện thao tác được bảo vệ**.

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Authentication | Ai đang gọi? | An với session hợp lệ trong tenant A |
| Action identification | Hành động nghiệp vụ chính xác là gì? | `course:publish` |
| Resource resolution | Thực hiện trên tài nguyên nào? | Khóa học `course-42` của tenant A |
| Context collection | Có thuộc tính, điều kiện gì? | Khóa học đã duyệt, MFA, tenant đang thao tác |
| PDP — Policy Decision Point | Có được phép không? | `Permit` hoặc `Deny` |
| PEP — Policy Enforcement Point | Có thực sự chặn hoặc thực hiện đúng quyết định không? | Không publish khi `Deny` |

**Xác định đúng action không tự tạo ra quyền.** Nó chỉ cung cấp thông tin chính xác để hệ thống quyết định và thực thi quyền.

## 2. Action là hành động nghiệp vụ, không phải HTTP method

HTTP method mô tả hình thức tương tác với tài nguyên theo giao thức; **action** diễn đạt ý nghĩa thao tác trong chính sách phân quyền.

| HTTP request | Action nghiệp vụ có thể phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| `GET /courses/42` | `course:read` | Kiểm tra public/owner/tenant trên course cụ thể |
| `GET /courses` | `course:list` | Quyền list không đồng nghĩa quyền đọc mọi hàng trong collection |
| `POST /courses` | `course:create` | Đánh giá trên collection/parent khi course chưa tồn tại |
| `PATCH /courses/42` | `course:update_content` | Chỉ sửa các trường nội dung được phép |
| `POST /courses/42/publish` | `course:publish` | Quyền xuất bản phải độc lập với quyền sửa nội dung |
| `POST /courses/42/share` | `course:share` | Chia sẻ làm thay đổi khả năng truy cập của chủ thể khác |
| `POST /reports/exports` | `report:export` | Tạo job và truy vấn dữ liệu nhạy cảm, không chỉ “create” |
| `GET /reports/exports/77/download` | `report:download` | Đối tượng là file xuất, không phải báo cáo nguồn |
| `PATCH /members/23/role` | `membership:assign_role` | Đây là admin action; kiểm tra role mới, target và tenant |

Nếu chỉ dùng quy tắc `GET → read`, `POST → create`, `PATCH → update` sẽ mất các khác biệt quan trọng. Cùng một HTTP `POST` có thể là `course:create`, `course:publish`, `membership:invite`, `report:export` hoặc `policy:approve`; mức rủi ro và người được phép khác nhau.

Ngược lại, một hành động nghiệp vụ có thể xuất hiện qua nhiều giao thức: REST `POST /courses/42/publish`, GraphQL `publishCourse` hoặc một command nội bộ đều có thể cần cùng action canonical `course:publish`.

### Không dùng URL làm permission mặc định

URL và tên controller có thể thay đổi khi refactor API mà ý nghĩa nghiệp vụ vẫn giữ nguyên. Nếu chính sách gắn cứng với chuỗi URL, có thể xảy ra:

- API mới có route khác nhưng quên kiểm tra quyền tương đương.
- Một route `/admin` được bảo vệ bằng role admin chung, dù trong đó có các thao tác với phạm vi khác nhau.
- Tài nguyên được đổi alias hoặc version API, làm quy tắc regex vô tình bỏ sót.

Có thể sử dụng route metadata để **ánh xạ có kiểm soát** từ route sang action, nhưng policy nên được định nghĩa trên action nghiệp vụ ổn định, không suy từ cách đặt tên URL.

## 3. Phân biệt action, permission, role, resource và event

Hãy xét yêu cầu xuất bản một khóa học:

```text
subject    = An, publisher của tenant A
action     = course:publish
resource   = course-42 (tenant=A, status=approved)
context    = { approvalValid: true }
permission = chính sách cho phép publisher publish course approved cùng tenant
event      = CoursePublished (sau khi thao tác thành công)
```

- **Action:** hành động đang được yêu cầu, ví dụ `course:publish`.
- **Permission/policy:** quy tắc mô tả ai có thể thực hiện action trên resource trong điều kiện nào.
- **Role:** tập trách nhiệm và permission được gán theo phạm vi, ví dụ `publisher@tenant-A`.
- **Resource:** đối tượng chịu tác động, có thể là course cụ thể hoặc collection logic.
- **Event:** thông báo chuyện **đã xảy ra**, ví dụ `CoursePublished`; event không phải chứng cứ cho phép.

Không nên đặt tên action theo role, chẳng hạn `admin` hoặc `editor`, vì không thể biết admin được làm cụ thể việc gì. Tên như `membership:assign_role`, `course:publish` và `audit:read` mô tả tốt hơn quyền cần kiểm tra.

Tương tự, đừng coi một `CoursePublished` event trong message queue là bằng chứng rằng caller đã được phép publish. Cần xác thực/kiểm tra ở nơi tạo sự kiện và bảo vệ các consumer có khả năng gây tác dụng phụ tiếp theo.

## 4. Thiết kế danh mục canonical action

Một danh mục (action catalog) giúp nhiều thành phần dùng cùng khái niệm nghiệp vụ. Một quy ước dễ đọc là `resource:verb` hoặc `domain:operation`:

```text
course:list
course:read
course:create
course:update_content
course:publish
course:unpublish
course:change_owner
course:delete

submission:read
submission:comment
submission:grade
submission:finalize_grade

report:preview
report:export
report:download
report:share

membership:invite
membership:assign_role
membership:disable

policy:propose
policy:approve
policy:publish
```

### Bao nhiêu độ chi tiết là đủ?

Nên tách action khi có **khác biệt có ý nghĩa về thẩm quyền hoặc hậu quả**, ví dụ:

| Nếu gộp thành một quyền | Nguy cơ | Nên phân biệt |
| --- | --- | --- |
| `course:update` cho mọi field | Người sửa tiêu đề có thể đổi owner hoặc xuất bản | `course:update_content`, `course:change_owner`, `course:publish` |
| `report:read` gồm xem và xuất CSV | Người chỉ được xem dashboard xuất toàn bộ dữ liệu cá nhân | `report:preview`, `report:export` |
| `membership:manage` cho mọi thao tác | Người được mời thành viên có thể cấp global admin | `membership:invite`, `membership:assign_role` |
| `submission:update` | Trợ giảng sửa nhận xét có thể sửa điểm cuối cùng | `submission:comment`, `submission:grade`, `submission:finalize_grade` |

Không nhất thiết tạo action cho từng nút bấm hoặc từng trường nếu mọi trường đều có cùng thẩm quyền và tác động. Mục tiêu là **một action tương ứng với một khả năng nghiệp vụ nhất quán, có thể kiểm thử và quản lý**.

### Quy tắc đặt tên cần nhất quán

- Dùng động từ có nghĩa rõ: `read`, `list`, `create`, `publish`, `approve`, `export`, `assign_role`.
- Tránh từ quá rộng như `manage` hoặc `admin` trừ khi đó là permission tổng hợp được định nghĩa và kiểm soát rất rõ.
- Phân biệt thao tác có **tác dụng phụ** khác biệt, nhất là cấp quyền, thay trạng thái, xuất dữ liệu và xóa.
- Duy trì tương thích khi đổi API/route; action canonical không nên đổi chỉ vì chuyển REST sang GraphQL.
- Quản lý action mới như một thay đổi chính sách: tài liệu hóa, thêm test, cập nhật role mapping, **mặc định từ chối nếu chưa được cấp**.

Một action có tên đúng vẫn có thể bị thực thi sai nếu code chọn sai action cho thao tác thực tế. Vì vậy, phải kết hợp **định nghĩa danh mục** và **kiểm thử ánh xạ từ request đến action**.

## 5. Ai là người xác định action?

**Server hoặc thành phần được tin cậy ở biên thực thi** phải quyết định action cần kiểm tra. Client có thể nêu ý định ở dạng lệnh nghiệp vụ, nhưng không được tự chọn một action khác để giảm yêu cầu quyền.

Ví dụ nguy hiểm:

```http
PATCH /api/courses/course-42
Content-Type: application/json

{
  "action": "course:read",
  "status": "published"
}
```

Nếu handler đọc `req.body.action` và gọi `authorize(user, body.action, course)`, người gửi có thể yêu cầu kiểm tra quyền đọc trong khi thực tế sửa trạng thái khóa học.

**Mẫu sai:**

```ts
const action = req.body.action ?? "course:read";
if (await isAllowed(req.user, action, course)) {
  await courseRepository.update(req.params.id, req.body);
}
```

Mẫu này vi phạm hai ranh giới:

1. **Action** bị chọn từ dữ liệu không đáng tin cậy.
2. **Payload** được ghi nguyên khối, có thể chứa field đặc quyền không thuộc action đã kiểm tra (*mass assignment*).

**Mẫu đúng:** route/command handler xác định action từ **thao tác nghiệp vụ mà server thực sự sẽ thực hiện**, và schema đầu vào giới hạn các field được phép thay đổi bởi action ấy.

### Nguyên tắc ánh xạ đáng tin cậy

```text
Request bên ngoài
  -> Router/handler được tin cậy
  -> Command đã chuẩn hóa
  -> Canonical action
  -> Resource + context
  -> PDP
  -> PEP
  -> Chỉ thực hiện command đã được kiểm tra
```

Một request có nhiều ý định thực sự có thể cần **nhiều action**; đừng chọn action có yêu cầu quyền thấp nhất để “đại diện” cho tất cả.

## 6. Ánh xạ action ở cấp route và command

Có thể định nghĩa ánh xạ tập trung:

| Route/command được server hỗ trợ | Action canonical | Resource mục tiêu |
| --- | --- | --- |
| `GET /courses/:id` | `course:read` | Course đã tồn tại |
| `GET /courses` | `course:list` | Collection tenant, kèm row filtering |
| `POST /courses` | `course:create` | Collection/parent ở tenant |
| `PATCH /courses/:id/content` | `course:update_content` | Course cụ thể |
| `POST /courses/:id/publish` | `course:publish` | Course cụ thể và trạng thái phê duyệt |
| `POST /courses/:id/change-owner` | `course:change_owner` | Course và owner mới |
| `POST /reports/exports` | `report:export` | Dataset logic/virtual resource |
| `GET /reports/exports/:id/download` | `report:download` | File export đã tồn tại |
| `PATCH /tenants/:id/members/:userId/role` | `membership:assign_role` | Membership cụ thể |

Các đường dẫn và tên action là **ví dụ thiết kế**, không phải một tiêu chuẩn bắt buộc. Hệ thống có thể dùng một endpoint đa năng cho một số thao tác, nhưng cần **phân giải intent đã được validate** và áp chính sách cho từng action thực sự.

### Mô hình command có kiểu rõ ràng

Một cách giảm nhầm lẫn là tạo command nội bộ từ route và payload đã được kiểm tra:

```ts
type CourseCommand =
  | { kind: "ReadCourse"; courseId: string }
  | { kind: "ListCourses"; tenantId: string }
  | {
      kind: "UpdateCourseContent";
      courseId: string;
      patch: { title?: string; description?: string };
    }
  | { kind: "PublishCourse"; courseId: string }
  | {
      kind: "ChangeCourseOwner";
      courseId: string;
      newOwnerId: string;
    };

type CourseAction =
  | "course:read"
  | "course:list"
  | "course:update_content"
  | "course:publish"
  | "course:change_owner";

// Mapping nằm trong code tin cậy, không nhận từ client.
function actionForCommand(command: CourseCommand): CourseAction {
  switch (command.kind) {
    case "ReadCourse": return "course:read";
    case "ListCourses": return "course:list";
    case "UpdateCourseContent": return "course:update_content";
    case "PublishCourse": return "course:publish";
    case "ChangeCourseOwner": return "course:change_owner";
  }
}
```

Ở biên request, server phải validate dữ liệu trong runtime và **tự tạo** `CourseCommand`. Nếu route nhận lệnh publish thì tạo `{kind:"PublishCourse"}`, không nhận `kind` từ body mà tin ngay.

Khi danh mục command/action tăng, nên dùng kiểu exhaustive checking hoặc test mapping để phát hiện khi có command mới nhưng thiếu action. **Không có mapping hợp lệ phải dẫn đến từ chối/lỗi thiết kế**, không fallback thành `course:read` hoặc một quyền tổng quát.

## 7. Một request có thể chứa nhiều hành động nghiệp vụ

Giả sử `PATCH /courses/42` nhận:

```json
{
  "title": "Khóa học mới",
  "status": "published",
  "ownerId": "user-99"
}
```

Đây có thể là **ba khả năng nghiệp vụ**:

- Sửa tiêu đề: `course:update_content`.
- Xuất bản: `course:publish`.
- Chuyển chủ sở hữu: `course:change_owner`.

Nếu server chỉ đánh giá `course:update_content` rồi lưu toàn bộ body, quyền sửa tiêu đề đã bị biến thành quyền xuất bản và chuyển sở hữu.

Có hai chiến lược được dùng phổ biến:

1. **Tách endpoint/command theo action:** cho route sửa nội dung chỉ nhận `title` và `description`; publish và chuyển owner dùng route khác, policy khác. Đây thường là lựa chọn rõ ràng hơn cho các hành động nhạy cảm.
2. **Endpoint đa năng có phân rã thao tác:** validate payload, xác định tập action thực sự cần thiết, đánh giá quyền cho **tất cả action cần thiết**, và đảm bảo giao dịch chỉ cập nhật những field/thay đổi đã được phê duyệt.

Nếu một thao tác gồm nhiều action có quan hệ phụ thuộc và yêu cầu tính nguyên tử, cần quyết định: hoặc **tất cả** điều kiện authorization và nghiệp vụ cùng đạt rồi mới commit, hoặc tách thành các thao tác có thứ tự và cơ chế xử lý phần thành công rõ ràng. Không nên âm thầm áp dụng một phần đặc quyền cao sau khi chỉ một action thấp hơn được cho phép.

### Chuyển trạng thái là action riêng khi tác động khác biệt

Thay `status: "draft"` thành `"published"` không đơn thuần là thay một field; nó làm tài nguyên có thể trở nên công khai và ảnh hưởng quyền người xem. Vì thế, `publish` thường là action riêng với các điều kiện phê duyệt, role và trạng thái.

Tương tự, chuyển `ownerId` có thể làm thay đổi **ai có quyền trong tương lai**, nên thường cần action quản trị hoặc quy tắc ủy quyền riêng.

### Hành động chính và tác dụng phụ nội bộ

Một `course:publish` hợp lệ có thể phát `CoursePublished` event và cập nhật chỉ mục tìm kiếm. Không cần cấp riêng `search-index:update` cho người dùng cuối nếu đó là tác vụ nội bộ được thiết kế như **hệ quả được ủy quyền của publish**, với scope và service permission phù hợp.

Tuy nhiên, nếu “publish” còn tự động gửi email marketing, cấp quyền cho đối tác hoặc xuất dữ liệu học viên, cần xem đó có phải **hành động bổ sung nhạy cảm** đòi consent/authorization hoặc điều kiện riêng hay không. Việc gọi là “side effect” không được dùng để che thao tác vượt phạm vi.

## 8. Ví dụ TypeScript: xác định và thực thi đúng action

Giả sử hệ thống có policy:

- `editor` được sửa **nội dung bản nháp do mình sở hữu** trong tenant của mình.
- `publisher` được xuất bản khóa học **đã được phê duyệt** trong tenant của mình.
- Không ai được dùng `course:update_content` để sửa `status`, `ownerId` hoặc `tenantId`.

### 8.1. PDP: một action có ý nghĩa riêng

```ts
type Subject = {
  kind: "authenticated";
  userId: string;
  tenantId: string; // Membership đã được backend xác minh.
  roles: ReadonlySet<"viewer" | "editor" | "publisher">;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;
  version: number;
};

type Action = "course:update_content" | "course:publish";
type Decision = { effect: "Permit" } | { effect: "Deny" };

// Policy Decision Point minh họa.
function decide(
  subject: Subject,
  action: Action,
  course: Course,
): Decision {
  if (subject.tenantId !== course.tenantId) {
    return { effect: "Deny" };
  }

  switch (action) {
    case "course:update_content":
      return {
        effect:
          subject.roles.has("editor") &&
          course.ownerId === subject.userId &&
          course.status === "draft"
            ? "Permit" : "Deny",
      };

    case "course:publish":
      return {
        effect:
          subject.roles.has("publisher") &&
          course.status === "approved" &&
          course.approvalValid
            ? "Permit" : "Deny",
      };

    default:
      return { effect: "Deny" };
  }
}
```

Role chỉ là một phần quyết định. Trong policy trên, một editor tenant A không được sửa khóa học tenant B hoặc khóa học A đã xuất bản. Tương tự, publisher không được xuất bản khi approval hết hiệu lực.

### 8.2. PEP tại route sửa nội dung

```ts
// RequestContext, ResponseContext, repository và audit là
// giao diện minh họa; phải hiện thực trong ứng dụng thực.
async function patchCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId = req.trustedTenantContext.tenantId;

  // Hàm này phải từ chối field ngoài title/description.
  const patch = parseContentOnlyPatch(req.body);
  if (!patch.ok) return res.sendStatus(400);

  const course = await courses.findByIdAndTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  // Server chọn action từ route, không dùng req.body.action.
  const action: Action = "course:update_content";
  if (decide(subject, action, course).effect !== "Permit") {
    await auditDenied(subject, action, course);
    return res.sendStatus(403);
  }

  // Service/repository PHẢI tái kiểm tra membership, tenant,
  // owner, status và version tại thời điểm ghi.
  const outcome = await courses.updateContentWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    patch: patch.value, // Chỉ title/description.
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await auditApplied(subject, action, course);
  return res.sendStatus(204);
}
```

**Yêu cầu quan trọng:** `parseContentOnlyPatch` không được trả nguyên `req.body`. Nó cần validate đúng kiểu/giới hạn của `title`, `description` và **từ chối** các trường `status`, `ownerId`, `tenantId`, `role` hoặc action do client tự khai. Kiểu TypeScript không thể thay validation runtime tại biên HTTP.

`updateContentWithGuards` cần thực sự xác minh lại điều kiện quyền và trạng thái trong transaction hoặc thao tác ghi có guard tin cậy. Chỉ có tên hàm “WithGuards” không chứng minh đã chống được race condition.

### 8.3. PEP tại route xuất bản

```ts
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId = req.trustedTenantContext.tenantId;
  const course = await courses.findByIdAndTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  // Route này có action khác dù cũng là HTTP POST/PATCH.
  const action: Action = "course:publish";
  if (decide(subject, action, course).effect !== "Permit") {
    await auditDenied(subject, action, course);
    return res.sendStatus(403);
  }

  // Lần ghi phải kiểm tra status=approved, approval và role.
  const outcome = await courses.publishWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await auditApplied(subject, action, course);
  return res.sendStatus(204);
}
```

Hai route có thể nằm trong cùng ứng dụng, cùng truy cập repository khóa học, nhưng **không được dùng lẫn hai action**. Khi thêm thao tác mới như `course:unpublish`, cần định nghĩa action và policy tương ứng trước khi mở API.

## 9. Xác định resource và tenant phải đi cùng action

Bước xác định action không thể đứng một mình. Một action có thể được cấp trong tenant A nhưng bị từ chối khi resource thuộc tenant B.

Ví dụ:

```text
An: role editor trong tenant A, viewer trong tenant B

authorize(An, course:update_content, course-42@tenant-A, ctx-A)
  -> có thể Permit nếu An là owner và course còn draft

authorize(An, course:update_content, course-99@tenant-B, ctx-B)
  -> Deny nếu An chỉ có role viewer ở B
```

Không nên lấy role `editor` của tenant A rồi dùng nó cho mọi course vì account có thuộc tính `isEditor=true`. Membership phải được đánh giá **tại tenant của đối tượng**.

### Định danh tài nguyên trước khi quyết định

Nếu route chứa `/tenants/A/courses/42`, server vẫn cần xác minh:

- `course-42` có thật sự thuộc tenant A hay không;
- người yêu cầu có membership hoặc quyền được ủy nhiệm ở A hay không;
- action có áp dụng cho loại/tình trạng resource hiện tại không;
- route và repository dùng cùng **tenant context đã xác minh** hay không.

**ID khó đoán không thay thế authorization.** Nếu một editor được phép `course:read` trên course của mình, việc đoán ID course khác không được cho quyền truy cập. Đây là một dạng lỗi **Broken Object Level Authorization (BOLA/IDOR)** khi thiếu kiểm tra resource.

### Action trên virtual resource hoặc collection

Ở request tạo khóa học, bản ghi mới chưa có ID. Ta có thể đánh giá:

```text
subject  = An, giảng viên thuộc tenant A
action   = course:create
resource = course_collection(tenant=A, department=dept-3)
context  = requestedVisibility="private"
```

Server phải xác minh `dept-3` thuộc tenant A và An được tạo tại đây. Sau khi tạo, `ownerId` và `tenantId` không được tùy ý lấy từ body để mở rộng quyền.

Ở endpoint danh sách, `course:list` chỉ cho biết được gọi chức năng liệt kê. **Từng hàng** trả về phải thỏa điều kiện tenant, trạng thái và quan hệ của người dùng. Nếu danh sách chứa dữ liệu private, cần lọc theo quyền `course:read` hoặc một policy row-scope tương đương.

## 10. Không bỏ qua action trong GraphQL, WebSocket, RPC và job nền

Action là nghiệp vụ, nên **giao thức truyền tải không quyết định quyền**.

| Đường vào | Ví dụ | Action canonical và lưu ý |
| --- | --- | --- |
| GraphQL query | `course(id: "42")` | `course:read`, kiểm tra đúng course/tenant tại resolver/service |
| GraphQL mutation | `publishCourse(id: "42")` | `course:publish`, không dùng quyền `course:update_content` |
| GraphQL query nhiều field | Vừa đọc course vừa đọc grade cá nhân | Có thể cần **nhiều action** trên những resource khác nhau |
| WebSocket message | `{type:"SUBMISSION_GRADE", ...}` | Ánh xạ message type đã validate sang `submission:grade` |
| RPC nội bộ | `PublishCourseCommand` | Bảo vệ cùng action `course:publish`, có xác thực service/actor |
| Worker job | `ExportEnrollmentReport` | `report:export` trên dataset đúng tenant và scope |
| Scheduled task | Tự động đóng khóa học đã kết thúc | Principal của job và action riêng theo policy vận hành |
| Download file | `GET /exports/77/download` | `report:download` trên **file kết quả** đã tồn tại |

### GraphQL không chỉ kiểm tra operation-level

Một GraphQL operation có thể yêu cầu nhiều field, mỗi field chạm dữ liệu với độ nhạy khác nhau. Nếu middleware chỉ cho phép operation tên `CourseQuery` rồi tất cả resolver trả dữ liệu, có thể làm lộ điểm số hoặc thông tin người học.

Nên ánh xạ action tại **resolver/domain service** tương ứng, nhất là ở nested field nhạy cảm, đồng thời áp lọc object/tenant ở tầng dữ liệu. Operation name do client cung cấp không phải chứng cứ cấp quyền.

### WebSocket cần kiểm tra theo từng message

Xác thực lúc mở kết nối không đồng nghĩa mọi message sau đó đều được phép. Client có thể giữ kết nối trong khi role bị thu hồi. Với message yêu cầu ghi dữ liệu hoặc thay quyền, cần xác định action theo **loại message đã validate**, resource cụ thể, membership hiện tại và chính sách hiệu lực.

### Worker không được tin một cờ `isAuthorized`

Một message queue có thể chứa:

```json
{
  "jobType": "ExportEnrollmentReport",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "isAuthorized": true
}
```

Cờ trong payload **không tự chứng minh** người dùng còn quyền, job đến từ nguồn tin cậy hoặc dữ liệu không bị thay đổi. Worker có thể cần đánh giá lại action `report:export` lúc chạy hoặc kiểm tra một ủy nhiệm phạm vi hẹp còn hiệu lực; dữ liệu truy vấn luôn phải giới hạn tenant, dataset và cột được cho phép.

Nếu job tạo file, việc tải file thường cần action riêng `report:download`. Quyền export lúc khởi tạo job không tự cho người biết ID file quyền tải về.

### Phân tách service action và quyền hạ tầng

Một service nội bộ có thể cần quyền ghi vào hệ thống tìm kiếm sau khi course xuất bản; đó là **workload permission** của service, không có nghĩa người dùng cuối được tùy ý gọi mọi API quản trị của service đó. Bảo vệ cả nguồn ủy nhiệm và phạm vi tác vụ để tránh *confused deputy*.

## 11. Batch, bulk và nhiều tài nguyên trong một request

Một yêu cầu có thể sửa hoặc xóa **nhiều đối tượng**:

```http
POST /api/courses/bulk-publish
Content-Type: application/json

{"courseIds": ["course-42", "course-43", "course-99"]}
```

Action có thể là `course:publish` cho **từng course**. Nếu hai course thuộc tenant A và một course thuộc tenant B, không được đánh giá quyền cho course đầu tiên rồi mặc nhiên áp cho cả danh sách.

Các thiết kế thường gặp:

- **All-or-nothing:** đánh giá quyền cho mọi item; nếu có item bị từ chối thì không áp thay đổi nào.
- **Per-item outcomes:** đánh giá và thực thi riêng từng item; phản hồi chỉ thông báo kết quả trong phạm vi an toàn, bảo đảm không lộ sự tồn tại resource ngoài quyền.
- **Job bất đồng bộ:** enqueue batch đã được kiểm soát, worker kiểm tra scope và điều kiện quyền theo hợp đồng.

Lựa chọn phải được định nghĩa rõ vì tính nguyên tử, lỗi một phần và audit có thể khác nhau. Bất kể cách nào, **mỗi đối tượng được thay đổi phải có căn cứ cho phép** tại thời điểm thực thi.

### Tên action cho bulk có cần riêng?

Có thể định nghĩa `course:bulk_publish` nếu hành động hàng loạt thực sự có rủi ro hoặc quy trình phê duyệt riêng, **đồng thời** vẫn kiểm tra quyền trên từng course hoặc tập tài nguyên. Không dùng một `bulk_*` permission để bỏ qua tất cả ranh giới object/tenant.

## 12. Kết quả đánh giá và điểm thực thi

Sau khi xác định action, server gửi yêu cầu đầy đủ đến **PDP**. Kết quả có thể là:

| Kết quả | Ý nghĩa | PEP phải làm gì? |
| --- | --- | --- |
| `Permit` | Policy cho phép hành động trên resource/context này | Tiếp tục **chỉ khi** có thể áp đúng điều kiện và nghĩa vụ |
| `Deny` | Policy từ chối | Không thực hiện thao tác |
| `NotApplicable` | Không có policy phù hợp | Không tự mở quyền; áp quy tắc mặc định/tổ hợp an toàn |
| `Indeterminate` | Không thể đánh giá chắc chắn | Không cho thực hiện khi chưa có căn cứ Permit |
| Timeout/lỗi PDP | Không có quyết định đáng tin | Fail closed, trả lỗi dịch vụ phù hợp |

**Không bao giờ** viết kiểu kiểm tra `if (decision !== "Deny") allow`. Khi policy chưa hỗ trợ action mới, kết quả `NotApplicable` không được trở thành quyền miễn phí.

Một kết quả `Permit` có thể có **giới hạn dữ liệu hoặc nghĩa vụ** như chỉ trả một số cột, lọc tenant, ghi audit hoặc yêu cầu phê duyệt. PEP phải thi hành được các ràng buộc bắt buộc trước khi trả dữ liệu hoặc ghi thay đổi.

### Fail closed khi không xác định được action

Nếu một command không nằm trong danh mục đã hỗ trợ, server nên trả lỗi/không thực hiện, thay vì giả định action mặc định là `read`. Tương tự, nếu route được triển khai nhưng metadata action bị thiếu hoặc policy engine không trả quyết định hợp lệ, không được tự cho phép.

Mã HTTP phụ thuộc nguyên nhân: thiếu xác thực có thể là `401`, thiếu quyền `403`, tài nguyên cần che giấu `404`, policy service không khả dụng `503`. **Bảo mật ở đây là không gây truy cập trái phép**, không phải tất cả lỗi cùng một status code.

## 13. Đừng xác định action chỉ một lần rồi bỏ qua thay đổi trạng thái

Action được chọn dựa trên **ý nghĩa command** nhưng quyền thực thi còn phụ thuộc **trạng thái resource ngay khi thao tác xảy ra**.

Ví dụ:

```text
t0: An có role publisher, course-42 đã approved.
t1: PEP đánh giá action course:publish -> PDP Permit.
t2: Người khác hủy approval hoặc thu hồi role publisher của An.
t3: Request đầu tiên tiếp tục ghi status=published.
```

Nếu chỉ dựa vào quyết định ở `t1`, một thay đổi ở `t2` có thể khiến thao tác tại `t3` vượt chính sách (*time-of-check/time-of-use* — TOCTOU).

Ở tầng ghi, cần guard theo tenant, status, approval và version; đồng thời cơ chế kiểm tra membership/role hiện hành theo quy tắc nhất quán của hệ thống.

Ví dụ SQL **chỉ minh họa một phần guard tài nguyên**:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

Câu SQL chưa tự kiểm tra role, membership hoặc approval; phải bổ sung ở transaction/service đáng tin cậy. Nếu kết quả không cập nhật được hàng nào, cần trả lỗi xung đột/từ chối theo nguyên nhân, không báo xuất bản thành công. Event `CoursePublished` chỉ nên phát sau khi đã ghi hợp lệ, ví dụ qua transactional outbox.

## 14. Audit action và quản trị danh mục chính sách

Audit có ích khi ghi được **action canonical** thay vì chỉ ghi URL thô.

Ví dụ:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "policyVersion": "v12",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "APPROVAL_REVOKED",
  "traceId": "req-123"
}
```

Bản ghi mẫu cho thấy: PDP cho `Permit` lúc đánh giá, nhưng thao tác không được thực hiện do approval thay đổi trước khi ghi. Phải phân biệt **quyết định authorization** với **kết quả thực thi**.

Một action catalog nên được quản lý cùng policy:

| Thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| Canonical action | `course:publish` | Thống nhất tên trong server, PDP và audit |
| Ý nghĩa | Đưa khóa học từ approved sang published | Không nhầm với sửa nội dung |
| Resource kind | `course` | Biết phải tải loại tài nguyên nào |
| Scope | Course trong tenant của subject | Tránh vượt tenant |
| Điều kiện | Role publisher, approval hợp lệ | Thể hiện RBAC/ABAC |
| Điểm thực thi | REST, GraphQL, domain service, job | Không bỏ đường truy cập |
| Rủi ro | Thay trạng thái có thể công khai dữ liệu | Xác định cần review/MFA/audit nào |
| Policy version | `v12` | Có thể giải thích quyết định theo phiên bản |

Khi thêm action mới hoặc đổi ý nghĩa một action, cần cập nhật mapping, policy, tests, tài liệu, cảnh báo và quyền role tương ứng. Một role wildcard như `course:*` có thể tự nhận action mới ngoài ý muốn, nên cần quy trình kiểm soát wildcard và thay đổi đặc quyền.

Log nên tránh chứa access token, password, secret hoặc payload cá nhân không cần thiết. Với hành động nhạy cảm, audit phải được ghi đáng tin cậy theo yêu cầu hệ thống; bản ghi `Permit` không thể thay thế việc chứng minh thao tác thực sự thành công.

## 15. Các lỗi thường gặp khi xác định action

### 15.1. Tin action do client cung cấp

Client gửi `action=course:read` nhưng body chứa `status=published`. Server kiểm tra quyền đọc rồi vẫn sửa course. **Khắc phục:** xác định action từ handler/command tin cậy và giới hạn field.

### 15.2. Chỉ ánh xạ theo HTTP method

Mọi `POST` bị gắn `create`, trong khi `POST /publish` làm thay trạng thái và có rủi ro khác. **Khắc phục:** mapping canonical theo nghiệp vụ, không chỉ theo GET/POST/PATCH.

### 15.3. Gộp các action có hậu quả khác nhau

`course:update` cho sửa tiêu đề, đổi owner, công bố và xóa. **Khắc phục:** tách action hoặc phân rã thao tác và kiểm tra mọi quyền cần thiết; không dùng mass assignment.

### 15.4. Chỉ kiểm tra route, quên resource

Người dùng có `course:publish` ở tenant A nhưng thay ID course của tenant B để xuất bản. **Khắc phục:** PDP/PEP nhận đúng course, tenant và trạng thái; guard phải giữ phạm vi khi ghi.

### 15.5. Bỏ qua nested field hoặc GraphQL resolver

Cho phép truy vấn `course` rồi lộ `students.email` hoặc `grades` vì nested resolver không có kiểm tra. **Khắc phục:** action phù hợp cho dữ liệu nhạy cảm và giới hạn ở tầng resolver/service.

### 15.6. Chỉ kiểm tra action đầu tiên trong batch

Một request publish 100 course chỉ kiểm tra quyền trên course đầu tiên. **Khắc phục:** đánh giá/giới hạn từng phần tử và bảo đảm transaction giữ đúng các quyết định.

### 15.7. API được bảo vệ nhưng worker bỏ qua action

API kiểm tra `report:export`, nhưng worker chấp nhận job có `isAuthorized=true` rồi truy vấn mọi tenant. **Khắc phục:** ràng buộc ủy nhiệm, dataset và tenant tại worker.

### 15.8. Action mới mặc định hưởng quyền cũ

Thêm `course:delete_all` và role có `course:*` tự được xóa hàng loạt. **Khắc phục:** quy trình review action catalog, policy version, default deny và test quyền sau khi thêm action.

### 15.9. Dùng tên sự kiện thay cho yêu cầu hành động

Một consumer tin rằng message `CoursePublished` là lệnh hợp lệ để mở tài nguyên chia sẻ, trong khi nguồn message không được xác minh. **Khắc phục:** xác minh nguồn sự kiện, ngữ nghĩa command/event, actor ủy nhiệm và phạm vi tác động của consumer.

## 16. Kiểm thử ánh xạ action và enforcement

Kiểm thử phải chứng minh hai điều **độc lập nhưng liên quan**:

1. Request được ánh xạ sang **đúng action canonical**.
2. PEP thực sự **chặn hoặc áp** thao tác theo quyết định authorization trên resource/context tương ứng.

### 16.1. Ma trận kiểm thử quyết định

| Subject | Request thực tế | Action cần kiểm tra | Resource/context | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Editor tenant A, owner | PATCH nội dung | `course:update_content` | Course A, `draft` | `Permit` |
| Editor tenant A, owner | POST publish | `course:publish` | Course A, `approved` | `Deny` nếu không có publisher |
| Publisher tenant A | POST publish | `course:publish` | Course A, `approved` | `Permit` |
| Publisher tenant A | POST publish | `course:publish` | Course A, `draft` | `Deny` |
| Publisher tenant A | POST publish | `course:publish` | Course tenant B | `Deny` |
| Editor tenant A | PATCH nội dung kèm `status` | `course:update_content`, body ngoài schema | Course A | Từ chối payload, không publish |
| Viewer tenant A | POST đổi owner | `course:change_owner` | Course A | `Deny` |
| Anonymous | POST publish | `course:publish` | Bất kỳ | Không cho thực thi |
| Analyst tenant A | POST export | `report:export` | Dataset tenant A | Có thể `Permit` theo policy |
| Analyst tenant A | GET file của tenant B | `report:download` | File tenant B | `Deny` |
| Admin tenant A | PATCH role thành viên B | `membership:assign_role` | Membership tenant B | `Deny` |

Các kết quả phụ thuộc chính sách minh họa, không phải quy định bắt buộc của mọi nền tảng. Điểm cần kiểm tra là **đúng action, đúng dữ liệu và đúng phạm vi**.

### 16.2. Test mapping ở tầng route/command

Có thể dùng unit test:

```ts
expect(actionForCommand({
  kind: "PublishCourse",
  courseId: "course-42",
})).toBe("course:publish");

expect(actionForCommand({
  kind: "UpdateCourseContent",
  courseId: "course-42",
  patch: { title: "Mới" },
})).toBe("course:update_content");

expect(actionForCommand({
  kind: "ChangeCourseOwner",
  courseId: "course-42",
  newOwnerId: "user-99",
})).toBe("course:change_owner");
```

Những test này bắt lỗi mapping, nhưng vẫn cần integration test để biết route thực sự dựng command mong muốn và không đi đường bypass.

### 16.3. Integration test ở server

Ví dụ đặc tả:

```text
Given: An là editor tenant A, sở hữu course-42 ở draft
When:  An PATCH /courses/course-42/content với title hợp lệ
Then:  API kiểm tra course:update_content
And:   chỉ title/description được cập nhật

Given: An không có quyền course:publish
When:  An PATCH /courses/course-42/content với status=published
Then:  API từ chối body ngoài schema
And:   status vẫn draft
And:   không có event CoursePublished

Given: An là publisher tenant A, course-99 thuộc tenant B
When:  An POST /courses/course-99/publish
Then:  API từ chối hoặc che giấu resource
And:   course-99 không thay đổi

Given: một request bulk publish chứa course-42 ở A và course-99 ở B
When:  admin A gọi bulk API
Then:  không có course ngoài phạm vi được publish
And:   kết quả xử lý phần thành công tuân theo contract

Given: GraphQL query có field grades của người học khác
When:  viewer gửi query có nested field grades
Then:  resolver/service kiểm tra action quyền xem dữ liệu điểm
And:   không trả field trái quyền

Given: worker nhận job report:export với tenantId B nhưng actor chỉ thuộc A
When:  worker bắt đầu xử lý
Then:  không truy vấn hoặc tạo file dữ liệu tenant B
```

Ngoài mã trả về, phải kiểm tra **database, event, job, email, file và audit**. Một API trả `403` nhưng đã ghi status hoặc enqueue job trước đó vẫn là lỗi enforcement.

### 16.4. Kiểm thử thay đổi policy và hành động mới

Khi thêm action `course:archive`, kiểm tra:

- Mapping mới chỉ dùng action `course:archive`, không mượn `course:update_content`.
- Role hiện hành không tự được cấp quyền nếu chưa phê duyệt.
- PDP trả `NotApplicable` hoặc không `Permit` thì PEP từ chối.
- Event, worker, cache và API version cũ không có đường thực thi bỏ qua authorization.
- Audit ghi đúng action mới và policy version đã có hiệu lực.

## 17. Bài tập thực hành

Một nền tảng quản lý khóa học nhiều tenant muốn hỗ trợ bốn chức năng mới:

- Giảng viên sửa tiêu đề và mô tả của bản nháp do mình sở hữu.
- Người xuất bản công bố khóa học đã được duyệt.
- Nhân viên học vụ tải báo cáo danh sách học viên của khóa học được giao.
- Tenant admin mời người mới và có thể gán role thấp hơn trong tenant của mình.

Hãy làm các bước:

1. **Định danh action:** đề xuất action canonical cho sửa nội dung, xuất bản, yêu cầu export, tải file, mời thành viên và gán role. Giải thích vì sao `course:update` hoặc `membership:manage` chung có thể quá rộng.
2. **Ánh xạ request:** tạo bảng route REST và GraphQL mutation, gắn action theo nghiệp vụ, không dùng tên action từ payload client.
3. **Chính sách:** cho mỗi action, liệt kê subject, resource, tenant, status, owner, role đích hoặc điều kiện tương ứng.
4. **Điểm thực thi:** xác định PEP ở handler, domain service, worker, tầng truy vấn và download gateway; kiểm tra trường nào trong payload bị cấm.
5. **Kiểm thử đối kháng:** thử thay `courseId`, sửa `status` qua PATCH nội dung, gửi `action=course:read` để lách publish, tải file tenant khác, cấp role `platform_admin`, chạy job khi role bị thu hồi.
6. **Audit:** thiết kế bản ghi có canonical action, resource ID, tenant, quyết định quyền, policy version và kết quả thực tế.

**Tự đánh giá:** User có quyền `course:update_content` nhưng gửi `PATCH /courses/42` với `{"status":"published"}`. Nếu server chỉ xác minh quyền cập nhật nội dung rồi lưu toàn body, lỗi nằm ở **xác định action không tương ứng với tác động thực tế**, đồng thời thiếu giới hạn field và PEP đúng chỗ. Cần tách thao tác xuất bản hoặc đánh giá đủ action trước khi commit.

## Ghi nhớ

**Xác định action** là bước biến request kỹ thuật thành **hành động nghiệp vụ canonical đáng tin cậy** trước khi đánh giá và thực thi phân quyền. HTTP method, tên URL, role, action do client khai báo hoặc event sau xử lý **không thay thế** bước này. Server phải chọn action theo **tác động thực tế**, kiểm tra cùng subject, resource và context, đặc biệt là tenant/owner/trạng thái. Những thao tác nhạy cảm như publish, export, cấp role, đổi owner hoặc batch thường cần action riêng hoặc kiểm tra nhiều action. PDP đưa ra quyết định; PEP phải chặn các yêu cầu không có `Permit` hợp lệ, giữ giới hạn ở điểm ghi/đọc và kiểm thử mọi đường truy cập để ngăn sai quyền trên đối tượng và tenant.
