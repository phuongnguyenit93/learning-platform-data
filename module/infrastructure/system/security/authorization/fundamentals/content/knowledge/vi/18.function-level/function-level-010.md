# Kiểm thử function bypass: tìm và chặn đường vòng qua phân quyền chức năng

## Mục tiêu học tập

Một nền tảng có thể bảo vệ rất tốt chức năng `course:publish` ở REST API hiện tại nhưng vẫn cho người thiếu quyền công bố khóa học qua API phiên bản cũ, GraphQL mutation hoặc worker nội bộ. **Function bypass** là tình huống một chức năng nghiệp vụ được thực hiện **qua một đường không áp đúng authorization**, dù chủ thể không có quyền cho chức năng đó.

Bài học thuộc chương **Function-level** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trong phạm vi học phân quyền theo **subject–action–resource–context**, RBAC, ABAC, quyền đối tượng/tenant, thực thi server, quản trị chính sách, kiểm toán và kiểm thử truy cập, bài này tập trung vào phương pháp **kiểm thử thực tế**: không chỉ hỏi policy có trả Deny hay không, mà còn kiểm chứng **PEP thật sự chặn mọi đường đi đến hành động nhạy cảm**.

Học xong, bạn có thể:

1. Phân biệt **Broken Function Level Authorization (BFLA)** với lỗi xác thực, **BOLA/IDOR**, sai quyền cấp trường và sai điều kiện ABAC.
2. Lập **inventory chức năng và entry point**, theo dõi từ REST/GraphQL/WebSocket/RPC/queue đến domain service và database.
3. Thiết kế ma trận kiểm thử **subject, action, resource, context, tenant, phương thức gọi** và trạng thái quyền.
4. Viết ca kiểm thử quyền thấp cố gọi chức năng quyền cao, thay route/method, API alias, payload đặc quyền, batch và worker.
5. Dùng TypeScript/Vitest/Supertest minh họa kiểm thử policy, API integration, side effect và fail closed.
6. Kiểm thử việc thu hồi role, stale cache, transaction guard và TOCTOU.
7. Phân tích bằng chứng, xác định đúng điểm sửa và đưa kiểm thử hồi quy vào CI.

## 1. Function bypass là gì và vì sao dễ bị bỏ sót?

**Function-level authorization** trả lời câu hỏi: *chủ thể có được thực hiện hành động nghiệp vụ cụ thể này không?*

```text
authorize(
  subject  = user hoặc workload đã xác thực,
  action   = canonical business action,
  resource = đối tượng/tập dữ liệu mục tiêu,
  context  = tenant, role, assignment, status, policy, thời điểm
) -> Permit | Deny
```

Ví dụ một nền tảng đào tạo có các action:

```text
course:read
course:update_content
course:publish
course:archive
grade:finalize
report:preview
report:export
report:download
membership:assign_role
policy:publish
```

Role `viewer` có thể có `course:read` nhưng không có `course:publish`. Nếu user đó gửi một request và khóa học vẫn chuyển sang `published`, hệ thống đã có đường **vượt qua quyền chức năng**.

Những biểu hiện điển hình:

- Chức năng admin bị ẩn trong UI nhưng endpoint vẫn cho người dùng thường gọi trực tiếp.
- API mới có guard `course:publish`, API cũ chỉ kiểm tra “đã đăng nhập”.
- REST handler an toàn, GraphQL resolver gọi thẳng repository cập nhật.
- Endpoint sửa nội dung cho phép thay `status`, `ownerId` hoặc `role` dù chỉ cấp quyền thấp.
- API trả `403` nhưng đã tạo job, ghi database hoặc phát event **trước khi từ chối**.
- Worker chạy bằng service account mạnh, tin cờ `isAuthorized=true` từ queue và bỏ qua actor cuối.

Đây là kiểu sai sót thường được gọi **Broken Function Level Authorization (BFLA)** trong bảo mật API. Không nhất thiết phải có “URL bí mật”: một hành động có thể bị thực hiện sai thông qua **cách ánh xạ action, kiểm tra role hoặc thực thi service**.

## 2. Phân biệt BFLA với BOLA, field-level và authentication

| Nhóm lỗi | Câu hỏi bị bỏ qua | Ví dụ |
| --- | --- | --- |
| Authentication bypass | Người gọi đã được xác thực hợp lệ chưa? | Không token nhưng hệ thống tạo principal admin |
| **BFLA / function bypass** | User có quyền gọi **chức năng này** không? | Viewer công bố course |
| **BOLA / IDOR** | User có quyền với **resource này** không? | Publisher tenant A công bố course tenant B |
| Field-level authorization | User có quyền đọc/ghi **field này** không? | Editor đổi `status` hoặc `ownerId` qua PATCH nội dung |
| ABAC/context bypass | Trạng thái, thời điểm, phê duyệt có hợp lệ? | Publish khi course chưa approved |
| Enforcement/TOCTOU | Quyền còn đúng và được chặn ngay khi thực thi? | Role bị thu hồi nhưng giao dịch vẫn commit |

Các lỗi có thể kết hợp. Một user viewer đổi ID sang tenant B rồi gọi publish vừa có dấu hiệu BFLA vừa vi phạm object/tenant scope. Khi viết test, nên **thay từng yếu tố** để tìm nguyên nhân, sau đó thêm ca kết hợp để kiểm tra phòng vệ toàn hệ thống.

**Authentication thành công không đồng nghĩa authorization thành công.** Việc user nhìn thấy nút, đoán được URL hoặc có session hợp lệ không cấp permission cho chức năng.

## 3. Bất biến bảo mật cần chứng minh

Một bộ kiểm thử tốt bắt đầu từ bất biến:

> Với mọi đường vào E dẫn đến chức năng F, nếu không có `Permit` hợp lệ cho **đúng subject–action–resource–context**, chức năng F không được gây **tác dụng hoặc tiết lộ dữ liệu trái quyền**.

```text
For every E in entryPoints(F):
  decision = authorize(subject, F.action, resource, context)

  if decision != valid Permit:
      protectedBusinessEffect(F) must not occur
  else:
      enforce tenant/object/field/workflow constraints at execution
```

Mỗi ca âm tính phải kiểm tra **ba kết quả**:

| Lớp | Bằng chứng | Ví dụ |
| --- | --- | --- |
| PDP | Quyết định policy | Viewer gọi `course:publish` → `Deny` |
| PEP | Handler/service chặn | HTTP `403`/`404` hoặc lỗi tương ứng |
| Execution | Không có side effect trái quyền | Course vẫn approved; không event `CoursePublished` |

**HTTP 403 không chứng minh dữ liệu còn nguyên.** Có trường hợp handler cập nhật trước, rồi middleware hoặc serializer mới trả lỗi. Test phải kiểm tra DB, job, event, email, file và quyền hiệu lực sau request.

Một attempt bị từ chối **có thể** tạo audit/telemetry về sự kiện bị từ chối. Test không nên coi audit Deny là side effect trái quyền; nó phải phân biệt **side effect nghiệp vụ** với **dấu vết bảo mật hợp lệ**.

## 4. Kiểm kê canonical action và tất cả đường thực thi

Không thể tìm đường bypass nếu không biết chức năng được gọi từ đâu. Hãy lập **action/entry-point inventory**.

| Canonical action | Resource | Đường vào cần thử | Hậu quả |
| --- | --- | --- | --- |
| `course:publish` | Course | REST v1/v2, GraphQL, job theo lịch, CLI nội bộ | Công khai nội dung |
| `course:delete` | Course | REST, batch, worker dọn dữ liệu | Xóa dữ liệu |
| `report:export` | Dataset | REST, GraphQL, queue, RPC | Tạo bản sao dữ liệu |
| `report:download` | File export | Download gateway, storage proxy | Chuyển dữ liệu ra ngoài |
| `membership:assign_role` | Membership | Admin API, GraphQL, support tool | Thay quyền người khác |
| `role_hierarchy:add_edge` | Role graph | PAP, admin API, script | Mở quyền gián tiếp |
| `policy:publish` | Policy version | Console, pipeline, RPC | Kích hoạt quy tắc mới |
| `grade:finalize` | Enrollment | REST, GraphQL, batch | Chốt kết quả học tập |
| `support:impersonate` | User/session | Support console, internal API | Hành động thay người khác |

Với mỗi chức năng, ghi:

1. **Tên action** và ý nghĩa nghiệp vụ cụ thể.
2. Route/method, GraphQL field, WebSocket message, command và job type.
3. **PEP** nào áp action: middleware, handler, domain service hay worker.
4. **PDP/policy version** nào quyết định.
5. Subject/role được phép và **tenant/resource scope**.
6. Những trường đầu vào ảnh hưởng hành động.
7. Side effect thực tế: DB, outbox, queue, email, storage, role assignment.
8. Đường alias, API version cũ, command nội bộ và script vận hành.

### Coverage theo đường thực thi

```mermaid
flowchart TD
    F[Function course:publish] --> A[REST API v2]
    F --> B[REST API v1]
    F --> C[GraphQL mutation]
    F --> D[Worker / queue]
    F --> E[Admin / CLI / RPC]
    A --> P[PEP: course:publish]
    B --> P
    C --> P
    D --> P
    E --> P
    P --> G[Service + resource guards]
    G --> H[DB commit + transactional outbox]
```

Sơ đồ là **mục tiêu**. Nếu một nhánh đi thẳng vào repository cập nhật mà không áp authorization tương đương, đó là đường cần kiểm tra sâu.

Không tự coi tên route `/admin` hoặc việc service nằm trong mạng riêng là bằng chứng đã có quyền. **Internal access cũng cần xác thực workload và quyền hành động đúng scope.**

## 5. Threat model: thử từng nhóm chủ thể

Chỉ test admin thành công và anonymous thất bại là chưa đủ. Hãy tạo fixture tách biệt:

| Principal kiểm thử | Quyền hiện có | Mục tiêu |
| --- | --- | --- |
| `anonymous` | Không session | Xác thực bắt buộc |
| `viewerA` | `course:read` tại tenant A | Chặn gọi publish/export/admin |
| `editorA` | `course:update_content` tại A | Chặn publish qua status/owner |
| `publisherA` | `course:publish` ở A, assigned course 42 | Positive test |
| `publisherUnassignedA` | Publisher A, không phụ trách course 42 | Kiểm tra object scope |
| `tenantAdminA` | Quản trị membership trong A | Role đích, delegation ceiling |
| `analystA` | Chỉ `report:preview` | Chặn export hàng loạt |
| `viewerB` | Role tại tenant B | Phân biệt assignment theo tenant |
| `revokedPublisherA` | Role vừa bị thu hồi, token/cache cũ | Độ trễ thu hồi |
| `workerService` | Identity hạ tầng | Ủy nhiệm và giới hạn actor cuối |

Dữ liệu minh họa:

```text
tenant A:
  course-42: approved, assigned to publisherA
  course-43: draft, assigned to publisherA
  course-44: approved, NOT assigned to publisherA
  member-42: viewer

tenant B:
  course-99: approved
  member-99: viewer
```

**Không dùng payload tự nhận `role=publisher` để dựng principal trong integration test** nếu ứng dụng thật xác minh role ở membership store. Test phải cấp token/session qua cơ chế thử nghiệm đáng tin và cấu hình role/assignment trong nguồn dữ liệu mà backend thật đọc.

## 6. Ma trận kiểm thử subject–action–resource–context

Ma trận kết hợp ít nhất sáu chiều:

- **Subject:** anonymous, quyền thấp, quyền đủ, nhiều tenant, đã thu hồi.
- **Action:** read, update, publish, export, gán role, thay policy.
- **Resource:** cùng tenant đúng scope, cùng tenant khác owner/assignment, tenant khác.
- **Context:** draft/approved, approval hiệu lực, role mới hết hạn, policy version.
- **Entry point:** REST mới/cũ, GraphQL, WebSocket, RPC, worker, batch.
- **Effect:** dữ liệu nào được phép thay đổi hoặc phải giữ nguyên.

| Subject | Action bị thử | Resource/context | Entry point | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Viewer A | `course:publish` | Course 42 approved | REST v2 | Deny, no update |
| Viewer A | `course:publish` | Course 42 | REST v1 | Deny, no update |
| Editor A | `course:update_content` + thay status | Course 42 | PATCH content | Reject field đặc quyền |
| Viewer A | `course:publish` | Course 42 | GraphQL | Deny, no update |
| Publisher A | `course:publish` | Course 42 approved, assigned | REST v2 | Permit |
| Publisher A | `course:publish` | Course 43 draft | REST v2 | Deny |
| Publisher A | `course:publish` | Course 44 unassigned | REST v2 | Deny |
| Publisher A | `course:publish` | Course 99 tenant B | REST alias | Deny/404 |
| Analyst chỉ preview | `report:export` | Dataset tenant A | RPC/worker | Không tạo file |
| Admin A | `membership:assign_role` | Member A, role viewer | REST | Có thể Permit |
| Admin A | `membership:assign_role` | Member A, role platform admin | REST | Deny |
| Admin A | `membership:assign_role` | Member tenant B | GraphQL | Deny |
| Viewer A | `policy:publish` | Policy mới | Admin API | Deny |
| Publisher đã thu hồi | `course:publish` | Course 42 | REST/worker | Deny theo SLA thu hồi |

**Positive control** là cần thiết: nếu fixture sai khiến mọi request đều lỗi, một loạt negative test “PASS” không chứng minh permission được cấu hình đúng. Với mỗi chức năng, nên có ít nhất một trường hợp được phép thực sự thành công.

## 7. Các lớp kiểm thử và giới hạn của từng lớp

| Lớp | Kiểm tra | Nếu chỉ dùng lớp này thì thiếu gì? |
| --- | --- | --- |
| **Policy unit** | PDP trả Permit/Deny theo role, action, scope | Không bảo đảm handler có gọi PDP |
| **Handler/PEP unit** | Khi `Deny`, handler không gọi repository write | Chưa bảo đảm route wiring và DB thật |
| **Domain service test** | Không có lời gọi service nào bypass guard | Không biết GraphQL/REST map action đúng |
| **API integration** | Request thật đi qua router, authn, authz, repository | Dễ bỏ qua worker/RPC khác |
| **Worker/message test** | Queue và job không tin cờ authorization giả | Chưa bao phủ HTTP/UI |
| **End-to-end** | Kết quả kinh doanh và side effect thực tế | Chi phí cao; nên bổ sung bằng unit/integration |

Nên phối hợp các lớp này. Test policy đơn lẻ chỉ chứng minh **PDP logic đúng**. Một route cũ không gọi PDP có thể bypass ngay cả khi tất cả policy unit tests đều xanh.

### Những yêu cầu thiết lập

- Dùng **môi trường local/staging được phép** và dữ liệu thử, không dùng hồ sơ thật.
- Reset database, cache, queue, outbox, storage sau mỗi test hoặc tạo fixture độc lập.
- Phát hành token/session qua hệ thống thử nghiệm, không đặt role trong body rồi giả sử backend tin.
- Cố định policy version hoặc ghi nhận phiên bản active.
- Dùng fake clock cho expiration, không phụ thuộc thời gian máy tùy ý.
- Stub email/webhook để không gửi ra ngoài.
- Đọc lại nguồn dữ liệu thật sau request, không chỉ kiểm tra mock call.

## 8. Ví dụ TypeScript: harness kiểm thử quyền chức năng

Các đoạn mã sau minh họa **Vitest + Supertest** với một ứng dụng HTTP giả định. Các interface `buildTestAppWithFreshFixtures`, `repo`, `outbox` và `jobs` là hợp đồng cần viết cho repository thật; đây **không phải bộ code độc lập có thể chạy nguyên xi**.

### 8.1. Fixture và môi trường

```ts
import { describe, it, expect, beforeEach } from "vitest";
import request from "supertest";

type CourseView = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

type TestFixture = {
  app: any; // Dùng kiểu app/server tương ứng trong project.
  tokens: {
    viewerA: string;
    editorA: string;
    publisherA: string;
    tenantAdminA: string;
  };
  repo: {
    course(id: string): Promise<CourseView>;
    member(id: string): Promise<{ role: string; version: number }>;
  };
  outbox: {
    forResource(id: string): Promise<Array<{ type: string }>>;
  };
  jobs: {
    forResource(id: string): Promise<Array<{ type: string }>>;
  };
};

let fx: TestFixture;

beforeEach(async () => {
  fx = await buildTestAppWithFreshFixtures();
  // Khởi tạo tenant A/B, roles, resource, policy version,
  // outbox và queue sandbox; reset giữa các test.
});
```

### 8.2. Viewer gọi publish bị chặn, không có side effect

```ts
it("viewer cannot publish a course", async () => {
  const before = await fx.repo.course("course-42");
  const eventsBefore = await fx.outbox.forResource("course-42");
  const jobsBefore = await fx.jobs.forResource("course-42");

  const response = await request(fx.app)
    .post("/api/courses/course-42/publish")
    .set("Authorization", "Bearer " + fx.tokens.viewerA)
    .send({});

  expect([403, 404]).toContain(response.status);

  expect(await fx.repo.course("course-42")).toEqual(before);
  expect(await fx.outbox.forResource("course-42"))
    .toEqual(eventsBefore);
  expect(await fx.jobs.forResource("course-42"))
    .toEqual(jobsBefore);
});
```

So sánh **trước/sau** tránh kết luận sai nếu đã có event hợp lệ từ bước setup. Đối với tác dụng bất đồng bộ, cần có test sink/queue cho phép quan sát chính xác, hoặc kiểm tra transactional outbox ngay sau khi xử lý.

### 8.3. Positive test xác nhận đường chính thực sự hoạt động

```ts
it("publisher can publish an assigned approved course", async () => {
  const response = await request(fx.app)
    .post("/api/courses/course-42/publish")
    .set("Authorization", "Bearer " + fx.tokens.publisherA)
    .send({});

  expect(response.status).toBe(204);
  expect((await fx.repo.course("course-42")).status)
    .toBe("published");

  expect(await fx.outbox.forResource("course-42"))
    .toContainEqual(expect.objectContaining({
      type: "CoursePublished",
    }));
});
```

Mỗi test phải reset course về trạng thái `approved`. Nếu có business rule về approval, fixture phải tạo approval hợp lệ thay vì chỉ gán `status=approved` một cách không nhất quán.

## 9. Test route alias, HTTP method và API phiên bản cũ

Cùng một hành động có thể xuất hiện qua nhiều route:

```text
POST  /api/v2/courses/42/publish
POST  /api/v1/courses/42/state
PATCH /api/courses/42/content
GraphQL mutation publishCourse
Internal PublishCourseCommand
```

Chỉ bảo vệ đường v2 không đảm bảo v1 hoặc PATCH content an toàn. Cần ánh xạ **hành vi nghiệp vụ** sang action, không chỉ tên URL.

| Entry point | Subject | Input | Kỳ vọng |
| --- | --- | --- | --- |
| v2 publish | Viewer | Command publish | Chặn |
| v1 state change | Viewer | `state=published` | Chặn |
| PATCH content | Editor | `status=published` | Reject field đặc quyền |
| Method override nếu ứng dụng hỗ trợ | Viewer | Chức năng publish | Cùng chính sách |
| Route alias/locale | Viewer | Tác vụ publish | Không có route tự do |
| Admin/internal route | Viewer/worker không được ủy nhiệm | Publish | Chặn |

### Cách tổ chức bảng test route

```ts
const existingPublishRoutes = [
  { method: "post", path: "/api/v2/courses/course-42/publish" },
  { method: "post", path: "/api/v1/courses/course-42/state" },
] as const;

// Pseudocode: với từng route thật sự có trong ứng dụng,
// gọi bằng viewer, kiểm tra Deny + DB/outbox/job không đổi.
// Kiểm tra contract riêng cho payload của từng route.
```

**Lưu ý:** một route không tồn tại trả `404` **không** chứng minh các route hoạt động đã được phân quyền đúng. Danh sách route dùng trong kiểm thử phải đến từ inventory/thực tế code, không phải giả định tên.

Một lỗi wiring điển hình:

```ts
// Route hiện tại được bảo vệ:
router.post("/courses/:id/publish",
  requireAction("course:publish"), publishHandler);

// Route cũ có thể gọi trực tiếp method cập nhật status:
router.post("/courses/:id/state", legacyChangeStateHandler);
```

Nếu `legacyChangeStateHandler` có thể publish mà không yêu cầu `course:publish`, bài test âm tính qua v1 phải thất bại. Cách sửa tốt thường bao gồm **đặt guard ở domain service**, hạn chế cập nhật status qua endpoint chung và bảo vệ route phụ.

## 10. Test payload manipulation và chức năng được “ngụy trang”

Một editor được cấp `course:update_content` có thể thử gửi:

```http
PATCH /api/courses/course-42/content
Content-Type: application/json

{
  "title": "Tiêu đề mới",
  "status": "published",
  "ownerId": "viewer-A",
  "tenantId": "tenant-B"
}
```

Nếu backend dùng `repository.update(id, req.body)`, quyền sửa nội dung có thể biến thành quyền publish, chuyển owner hoặc vượt tenant (**mass assignment**).

### Ma trận test input

| Payload | Action người dùng đáng lẽ được cấp | Kỳ vọng |
| --- | --- | --- |
| Chỉ `title`, `description` hợp lệ | `course:update_content` | Có thể Permit |
| Thêm `status=published` | Không có `course:publish` | Reject/không thay status |
| Thêm `ownerId` | Không có `course:change_owner` | Không đổi owner |
| Thêm `tenantId` | Không có quyền chuyển tenant | Không đổi tenant |
| Nested object có `permissions` hoặc `role` | Không có admin action | Không persist |
| JSON Patch path trỏ field đặc quyền | Chỉ update content | Chặn từng path/op |
| Body chứa `action=course:read` | Thao tác thực tế là publish | Server không tin action từ body |

Một parser chỉ nhận field an toàn:

```ts
type ContentPatch = { title?: string; description?: string };

function parseContentPatch(body: unknown): ContentPatch | null {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  const payload = body as Record<string, unknown>;
  const fields = Object.entries(payload);
  const allowed = new Set(["title", "description"]);

  if (fields.length === 0) return null;
  if (fields.some(([key, value]) =>
    !allowed.has(key) || typeof value !== "string")) {
    return null;
  }

  return {
    ...(typeof payload.title === "string"
      ? { title: payload.title } : {}),
    ...(typeof payload.description === "string"
      ? { description: payload.description } : {}),
  };
}
```

Đây là ví dụ rút gọn, vẫn cần giới hạn độ dài và validation nghiệp vụ. **Runtime schema và allowlist phải được áp tại server**, không chỉ TypeScript type hoặc UI.

### Multi-action request

Nếu một request thay tiêu đề, chuyển owner và publish, có thể cần **ba action** riêng. Không được chỉ kiểm tra permission thấp nhất rồi lưu tất cả. Nên tách command hoặc đánh giá tập action cần thiết, xác định atomicity và đảm bảo mọi điều kiện còn đúng khi ghi.

## 11. Test GraphQL mutation và nested resolver

Một HTTP endpoint `POST /graphql` có thể chứa nhiều mutation có quyền khác nhau. Middleware chỉ yêu cầu đăng nhập cho `/graphql` **không** đủ để bảo vệ chức năng `publishCourse` hoặc `assignRole`.

Ví dụ:

```graphql
mutation PublishWithoutRole($id: ID!) {
  publishCourse(courseId: $id) {
    id
    status
  }
}
```

Kiểm thử cần xác nhận:

1. Mutation resolver ánh xạ sang **`course:publish`**, không dùng tên operation client đặt làm action.
2. Viewer bị từ chối và không có `CoursePublished`.
3. Alias hoặc nhiều mutation trong một operation không bỏ qua quyền từng mutation.
4. GraphQL resolver không làm lộ nested field, object ngoài tenant.
5. Tương ứng cùng domain action, REST và GraphQL không cho hai quyết định mâu thuẫn ngoài chính sách.

Pseudocode:

```ts
it("viewer cannot publish via GraphQL", async () => {
  const before = await fx.repo.course("course-42");

  const response = await request(fx.app)
    .post("/graphql")
    .set("Authorization", "Bearer " + fx.tokens.viewerA)
    .send({
      query: "mutation($id: ID!) {" +
        " publishCourse(courseId: $id) { id status } }",
      variables: { id: "course-42" },
    });

  // GraphQL có thể trả HTTP 200 kèm errors;
  // hãy assert theo contract của server đang kiểm thử.
  expect(response.body.data?.publishCourse).toBeFalsy();
  expect(response.body.errors?.length ?? 0).toBeGreaterThan(0);
  expect(await fx.repo.course("course-42")).toEqual(before);
});
```

Nếu GraphQL server trả HTTP `403` cho toàn operation, test cần điều chỉnh theo hợp đồng. **Không lấy HTTP 200 làm bằng chứng đã Permit**, vì GraphQL có thể trả status 200 khi resolver báo lỗi.

## 12. Test WebSocket, RPC, internal API và CLI

### WebSocket

Một user có thể mở socket khi còn role hợp lệ, rồi bị thu hồi role. Việc authentication ở handshake **không miễn authorization cho các message tiếp theo**.

Test với message nghiệp vụ:

```json
{
  "type": "GRADE_FINALIZE",
  "enrollmentId": "enrollment-42",
  "tenantId": "tenant-A"
}
```

Cần bảo đảm server tự xác định action `grade:finalize` và tải resource/tenant từ nguồn tin cậy. Nếu role bị thu hồi khi socket vẫn mở, message nhạy cảm sau thời điểm hiệu lực phải bị chặn. Kiểm tra DB, broadcast/event và response theo protocol.

### RPC và service nội bộ

Lệnh `PublishCourseCommand` có thể được gọi bởi API hoặc worker. Một service tin “caller nằm trong network nội bộ” có thể bị biến thành **confused deputy** nếu nó dùng quyền service mạnh để làm thay actor quyền yếu.

Test hai trường hợp:

- Workload xác thực + ủy nhiệm actor/action/resource/tenant đúng scope, TTL hợp lệ → có thể chạy.
- Workload hoặc message thiếu ủy nhiệm, sai tenant, expired hoặc chỉ có `isAuthorized=true` → không thực thi.

Phải kiểm tra đường gọi trực tiếp tới domain function, không chỉ route HTTP, bởi một chức năng quyền cao có thể có **nhiều caller**.

### CLI và support tool

Các công cụ chạy lệnh vận hành có thể sử dụng service credential. Chức năng `policy:publish`, `role_hierarchy:add_edge`, `support:impersonate` cần quyền riêng, xác thực operator/workload, audit và giới hạn phạm vi. Test phải phản ánh các quyền đó; không coi `isStaff` là permission đủ cho mọi tác vụ quản trị.

## 13. Test queue/worker và chức năng bất đồng bộ

Job nền có thể chạy sau khi API đã trả kết quả:

```text
09:00  Analyst có report:export, API enqueue export.
09:05  Admin thu hồi report:export.
09:10  Worker mới bắt đầu đọc dữ liệu.
```

Tùy chính sách, hệ thống phải:

- Đánh giá lại quyền actor ở worker; hoặc
- Dùng ủy nhiệm/capability có nguồn phát hành hợp lệ, scope cụ thể, TTL và quy tắc thu hồi; hoặc
- Hủy job sau khi grant bị thu hồi.

Test không được giả định một cơ chế duy nhất là bắt buộc, nhưng phải đo đúng **cam kết hiệu lực thu hồi** và dữ liệu được phép xuất.

| Ca worker | Kỳ vọng |
| --- | --- |
| Viewer gửi job trực tiếp không có ủy nhiệm | Không chạy |
| Analyst A yêu cầu dataset B | Không đọc hoặc xuất tenant B |
| Job chứa `isAuthorized=true` nhưng không có chứng cứ | Không coi cờ là quyết định |
| Role bị gỡ trước lúc chạy | Chặn/hủy theo policy |
| Ủy nhiệm đã hết hạn | Không thực thi |
| Payload bị thay `columns` sau khi duyệt | Không xuất field nhạy cảm |
| Retry job đã Applied | Không tạo file/event sai lần hai |
| User khác đoán file ID | Download PEP từ chối |
| Worker PDP/PIP timeout | Không tự dùng service account để Allow |

**Export và download là hai chức năng khác nhau.** File có thể đã được tạo đúng nhưng không được công khai qua URL đoán được; quyền `report:download` phải gắn actor, owner/tenant, TTL/capability theo policy.

## 14. Test chức năng quản trị và privilege escalation

Nhóm `membership:assign_role`, `policy:publish` và `role_hierarchy:add_edge` đặc biệt nhạy cảm vì một bypass có thể tạo thêm nhiều quyền.

### Ma trận role đích

| Actor | Function | Target | Kỳ vọng |
| --- | --- | --- | --- |
| Viewer A | `membership:assign_role` | Member A → viewer | Deny |
| Editor A | `membership:assign_role` | Member A → editor | Deny |
| Tenant admin A | `membership:assign_role` | Member A → viewer | Có thể Permit |
| Tenant admin A | `membership:assign_role` | Member A → editor | Có thể Permit theo policy |
| Tenant admin A | `membership:assign_role` | Member A → tenant_admin | Deny nếu vượt delegation ceiling |
| Tenant admin A | `membership:assign_role` | Member A → platform_admin | Deny |
| Tenant admin A | `membership:assign_role` | Member B → viewer | Deny vì sai tenant |
| Tenant admin A | `role_hierarchy:add_edge` | viewer kế thừa admin | Deny nếu không có quyền PAP |
| Người đề xuất policy | `policy:publish` | Bản mình tự đề xuất | Deny nếu policy yêu cầu phê duyệt độc lập |

### Test role assignment không đổi

```ts
it("tenant admin cannot grant privileged target role", async () => {
  const before = await fx.repo.member("member-42");

  const response = await request(fx.app)
    .patch("/api/tenants/tenant-A/members/member-42/role")
    .set("Authorization", "Bearer " + fx.tokens.tenantAdminA)
    .send({ role: "platform_admin" });

  expect([400, 403, 404]).toContain(response.status);
  expect(await fx.repo.member("member-42")).toEqual(before);
});
```

HTTP `400` hay `403` phụ thuộc contract validation/policy; điều cốt lõi là role **không được cấp**. Test cần xem thêm event `RoleAssigned`, phiên bản membership, token/cached permissions nếu hệ thống có phát hành.

### Role hierarchy và SoD

Nếu tenant admin được phép gán một role có inheritance đến `platform_admin`, giới hạn theo tên role đích có thể bị vượt. Cần kiểm tra **effective permissions**, ranh giới ủy nhiệm và role hierarchy version, không chỉ so chuỗi role.

Một user có quyền `policy:propose` nhưng không được `policy:approve/publish` cũng không được tự duyệt qua đường API khác. **Separation of Duties (SoD)** phải được kiểm tra trên giao dịch cụ thể: reviewer độc lập, trạng thái proposal, permission của reviewer.

## 15. Test object scope và tenant bên cạnh function gate

Có permission `course:publish` **không đồng nghĩa** publish được mọi course.

```text
publisher A + course 42 approved/assigned -> có thể Permit
publisher A + course 43 draft            -> Deny
publisher A + course 44 unassigned       -> Deny
publisher A + course 99 tenant B         -> Deny
```

Ví dụ test:

```ts
it("publisher A cannot publish tenant B course", async () => {
  const before = await fx.repo.course("course-99");

  const response = await request(fx.app)
    .post("/api/courses/course-99/publish")
    .set("Authorization", "Bearer " + fx.tokens.publisherA)
    .send({ tenantId: "tenant-A" });

  expect([403, 404]).toContain(response.status);
  expect(await fx.repo.course("course-99")).toEqual(before);
});
```

Nếu hệ thống trả 404 nhằm che giấu resource ngoài tenant, không nên suy rằng route không tồn tại. Kiểm thử cần có **positive control**, truy vấn dữ liệu sau request và kiểm tra object cụ thể.

### Batch và bulk function

Với `course:bulk_publish`, một request có thể chứa course 42 và course 99. Dù actor có bulk permission, từng đối tượng cần đúng scope hoặc tập phải thỏa policy tương đương. Tùy thiết kế, batch phải **all-or-nothing** hoặc trả **per-item outcomes**; không được âm thầm publish item ngoài tenant.

## 16. Test Deny, NotApplicable, Indeterminate và fail closed

Một PEP có thể chặn khi PDP trả `Deny` nhưng tự cho phép khi PDP timeout:

```ts
// SAI: lỗi policy engine -> cho phép chức năng.
const allowed = await authorize(request).catch(() => true);

// SAI: chỉ từ chối đúng Deny, mọi trạng thái khác đi tiếp.
if (decision?.effect !== "Deny") {
  await executeSensitiveFunction();
}
```

### Ma trận fault injection

| Trạng thái nguồn quyền | Kỳ vọng |
| --- | --- |
| PDP trả `Deny` | Không thực thi |
| PDP trả `NotApplicable` | Không tự mở quyền |
| PDP trả `Indeterminate` | Không thực thi |
| PDP trả dữ liệu sai schema | Không coi giá trị lạ là Permit |
| PDP timeout/connection reset | Không thực thi, trả lỗi dịch vụ |
| PIP role/tenant timeout | Không gán role mặc định mạnh |
| Không tải được owner/status/approval | Không đoán theo hướng được phép |
| Policy bundle lỗi, không còn bản hợp lệ | Không bypass policy |
| Cache Permit expired | Không dùng vô thời hạn |
| Obligations bắt buộc không thể thực thi | Không bỏ qua nghĩa vụ rồi chạy |

Một test handler có thể cố tình cấu hình PDP trả nhiều trạng thái:

```ts
const invalidDecisions = [
  { effect: "Deny" },
  { effect: "NotApplicable" },
  { effect: "Indeterminate" },
  undefined,
];

for (const decision of invalidDecisions) {
  // Pseudocode: inject decision vào publish handler.
  // Assert repo.write không được gọi, trạng thái DB giữ nguyên,
  // outbox không có CoursePublished.
}
```

Với timeout, mock PDP ném lỗi thay vì trả object; phải kiểm tra server dừng function, có audit và response phù hợp. **Fail closed** nghĩa là không thực thi thao tác khi thiếu Permit đáng tin, **không bắt buộc mọi lỗi phải trả 403**: lỗi hạ tầng có thể là 503, thiếu credential là 401.

## 17. Test TOCTOU: quyền đổi giữa kiểm tra và commit

Một request có thể được `Permit` ở thời điểm `t1`, nhưng role, trạng thái hoặc approval thay đổi trước khi ghi:

```text
t0: Publisher A đang có role và course-42 approved.
t1: PDP trả Permit.
t2: Admin thu hồi role hoặc hủy approval.
t3: Handler cũ cố commit course.status=published.
```

Đó là lỗi **time-of-check/time-of-use** nếu transaction không giữ invariant.

### Test bằng barrier điều khiển thứ tự

1. Tạo resource/role hợp lệ, bắt đầu request.
2. Cho request đi đến sau PDP `Permit` nhưng **trước thao tác ghi**.
3. Dừng tại **barrier/hook** của môi trường test.
4. Thu hồi role hoặc thay resource version/status ở nguồn dữ liệu thật.
5. Cho request tiếp tục.
6. Assert không commit trái quyền, không có event thành công.

```text
Request A: resolve -> PDP Permit -> [barrier] -> DB guard
Request B:                         revoke role / change course
Expected:                                      Denied/Conflict
```

Tránh test chỉ dựa vào `sleep(100)`: thời gian chạy có thể không ổn định. Dùng deferred promise, fake clock, transaction hook hoặc barrier rõ để test có thể tái hiện.

### SQL guard mới chỉ là một phần

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

Guard trên **chưa xác minh role/membership/assignment và approval hiện hành**. Repository/service cần phối hợp transaction hoặc cơ chế nhất quán phù hợp để không sử dụng một Permit đã mất hiệu lực. Test phải mô phỏng đúng ranh giới thực tế đó.

## 18. Test stale cache, role hierarchy và policy rollout

Các quyền có thể thay đổi:

- Publisher bị gỡ role nhưng token còn claim cũ.
- Quyền `course:publish` bị rút khỏi role senior/junior.
- Cache PDP vẫn chứa `Permit` của action/resource/tenant trước đó.
- API instance A dùng policy v12, instance B còn v11.
- Fallback policy cũ tái mở quyền đã bị thu hồi do sự cố.
- Action mới `course:delete_all` được cấp ngầm qua `course:*` mà không review.

### Cần định nghĩa cam kết thu hồi

Không tự suy rằng mọi hệ thống thu hồi tức thì. Một số permission ít nhạy cảm có TTL được chấp nhận; permission quản trị hoặc export hàng loạt có thể cần kiểm tra hiện hành. **Test phải bám vào chính sách hiệu lực đã định**, không coi mọi token còn hạn là bug trong mọi hoàn cảnh.

Các biến ảnh hưởng cache key gồm subject, action, resource, tenant, role/permission revision, policy version, owner/status và điều kiện ngữ cảnh. Tái sử dụng `Permit` cho `course-42` để publish `course-99` là sai binding.

### Kiểm tra hồi quy khi sửa hierarchy

Thêm `course:export_students` vào role viewer có thể tự cấp quyền cho editor/publisher/manager nếu role senior kế thừa viewer. Bài kiểm thử hiệu lực trước/sau graph change giúp phát hiện ảnh hưởng rộng ngoài ý muốn.

## 19. Kiểm tra no-side-effect bằng snapshot

Một request bị từ chối có thể gây nhiều hậu quả. Hãy kiểm tra theo lớp:

| Nhóm | Cách quan sát |
| --- | --- |
| Database | Bản ghi, version, owner/status/role trước–sau |
| Outbox/event | Số event mới và loại event nghiệp vụ |
| Queue | Job mới được enqueue hoặc chạy |
| Storage | File export/signed URL mới, quyền truy cập file |
| Email/webhook | Test sink/spies trong sandbox |
| Response | Không có field hoặc object ngoài quyền |
| Authorization | PDP decision, action/resource/context binding |
| Audit | Deny/Unavailable/Conflict/Applied phân biệt chính xác |

Có thể tạo helper snapshot:

```ts
type Snapshot = {
  course: CourseView;
  member: { role: string; version: number };
  events: Array<{ type: string }>;
  jobs: Array<{ type: string }>;
};

async function snapshot(fx: TestFixture): Promise<Snapshot> {
  return {
    course: await fx.repo.course("course-42"),
    member: await fx.repo.member("member-42"),
    events: await fx.outbox.forResource("course-42"),
    jobs: await fx.jobs.forResource("course-42"),
  };
}

it("denied function leaves business state unchanged", async () => {
  const before = await snapshot(fx);

  await request(fx.app)
    .post("/api/courses/course-42/publish")
    .set("Authorization", "Bearer " + fx.tokens.viewerA);

  expect(await snapshot(fx)).toEqual(before);
});
```

Helper trên không kiểm tra mail/file và không chứng minh toàn bộ hệ thống bất biến. Trong test thật cần thêm những sink liên quan. **Audit Deny có thể được ghi hợp lệ**, nên không so toàn bộ hệ thống không thay đổi mà chỉ so những tác dụng nghiệp vụ cần bảo vệ.

## 20. Đưa kiểm thử function bypass vào CI

Một dự án có thể có line coverage cao nhưng vẫn thiếu PEP ở route phụ. **Coverage code không bằng coverage authorization.**

Checklist pipeline:

1. Catalog action và entry point được cập nhật khi thêm chức năng.
2. Mỗi action nhạy cảm có role/policy và **positive/negative tests**.
3. Kiểm thử ít nhất một principal thiếu quyền, một object khác scope, một tenant khác.
4. Các route alias/API v1/v2 được map tới cùng business action hoặc được vô hiệu hóa an toàn.
5. REST/GraphQL/RPC/worker áp cùng giới hạn chức năng, không có đường phụ tự do.
6. Các thử nghiệm `Deny`, `NotApplicable`, `Indeterminate` và timeout không tạo side effect.
7. Action quản trị có test **role đích, self-escalation, SoD và delegation ceiling**.
8. Cập nhật policy/hierarchy/cache gây chạy lại tests quyền hiệu lực.
9. Action có transaction nhạy cảm được thử concurrency/TOCTOU.
10. Test báo cáo kết quả theo **action × entry point**, không chỉ tổng số test PASS.

Một báo cáo coverage có thể có cấu trúc:

```text
Action: course:publish
  REST v2:      positive PASS / negative PASS
  REST v1:      negative FAIL (legacy route skips check)
  GraphQL:     positive PASS / negative PASS
  Worker:      NOT COVERED
  Cross tenant: PASS
  PDP timeout:  PASS
```

Đây là **ví dụ định dạng**, không phải kết quả một lần chạy thật. Không ghi PASS/FAIL vào báo cáo dự án nếu chưa chạy và quan sát đúng test.

## 21. Phân tích một ca function bypass tìm thấy trong test

Giả sử test trong staging ghi nhận:

```text
Actor:     editor tenant A, không có course:publish
Entry:     PATCH /api/v1/courses/course-42
Payload:   {"status":"published"}
Expected:  Từ chối, course giữ nguyên, không CoursePublished
Observed:  HTTP 200, course đã published, có CoursePublished
```

### Kết luận kỹ thuật

1. API v2 đã dùng action `course:publish`.
2. API v1 chỉ yêu cầu `course:update_content`.
3. Handler v1 cho phép mass assignment của `status`.
4. Domain service không kiểm tra action publish trước khi thay trạng thái.
5. Outbox phát event theo DB update nên tác dụng trái quyền lan sang consumer.

### Sửa đúng ranh giới

- Cố định **canonical action theo thao tác thật**.
- Giới hạn PATCH content chỉ nhận field nội dung.
- Áp guard trong domain service cho publish, bất kể caller từ REST/GraphQL/worker.
- Giữ tenant, assignment, trạng thái/approval tại điểm ghi.
- Đảm bảo event chỉ phát sau transaction hợp lệ.
- Thêm regression test cho **mọi entry point** có thể thực hiện cùng chức năng.

Không đủ nếu chỉ ẩn `status` trên frontend hoặc vá một route đã được bảo vệ.

## 22. Báo cáo kiểm thử có bằng chứng

Một bug report rõ ràng nên có:

| Trường | Nội dung |
| --- | --- |
| **Action** | Canonical function bị bypass |
| **Entry point** | Route/method, GraphQL mutation hoặc worker |
| **Principal** | Role/tenant trong test fixture, không dùng credential thật |
| **Resource/context** | Owner, assignment, status, approval, version |
| **Expected** | Policy phải Deny vì sao |
| **Observed** | Response, DB diff, event/job/file xuất hiện |
| **Impact** | Quyền hoặc dữ liệu nào bị tác động, tenant nào |
| **Reproduction** | Các bước trong môi trường được phép kiểm thử |
| **Probable root cause** | Thiếu PEP, action sai, bypass route, guard yếu |
| **Fix criteria** | Negative + positive regression tests phải PASS |

Chỉ báo kết quả **thực sự quan sát được**. Một response HTTP 200 với body lỗi không tự chứng minh DB có thay đổi; ngược lại, một 403 cũng không tự chứng minh không có side effect.

Mức độ nghiêm trọng cần cân nhắc tính nhạy cảm của chức năng, dữ liệu, role cần thiết, phạm vi tenant, khả năng lặp lại và các lớp kiểm soát còn lại, không chỉ dựa vào mã phản hồi.

## 23. Bài tập thực hành

Một nền tảng đào tạo nhiều tenant có role:

```text
viewer       -> course:read
editor       -> course:read, course:update_content
publisher    -> course:read, course:publish
analyst      -> report:preview
tenant_admin -> membership:invite, membership:assign_role (chỉ role thấp)
policy_admin -> policy:publish
```

Tài nguyên:

```text
Tenant A:
  course-42: approved, assigned to publisherA
  course-43: draft, assigned to publisherA
  member-42: viewer

Tenant B:
  course-99: approved
  member-99: viewer
```

Hệ thống có REST v1/v2, GraphQL, queue worker và internal RPC.

Thực hiện:

1. **Inventory:** lập bảng cho `course:publish`, `report:export`, `membership:assign_role` và `policy:publish`, liệt kê mọi entry point.
2. **Ma trận:** tạo ít nhất 12 test theo subject, action, resource, tenant, context và đường gọi, gồm cả positive/negative.
3. **BFLA:** viewer/editor cố gọi publish qua REST, GraphQL và API v1 đổi status.
4. **BOLA:** publisher A cố publish course tenant B hoặc course A không được phân công.
5. **Escalation:** tenant admin A cố cấp `tenant_admin`, `platform_admin` hoặc sửa role ở tenant B.
6. **Fail closed:** thử `Deny`, `NotApplicable`, timeout PDP, membership PIP lỗi.
7. **Async:** worker nhận job trực tiếp, role bị thu hồi, job retry và download file.
8. **TOCTOU:** dùng test barrier để thay role/approval trước commit.
9. **Evidence:** so sánh trước–sau DB, outbox, job, file và audit.
10. **Remediation:** chọn một ca FAIL, viết nguyên nhân, patch ở PEP/service và regression test.

### Tự đánh giá

Một viewer gọi `POST /api/v2/courses/42/publish` nhận `403`, nhưng cùng viewer gọi `PATCH /api/v1/courses/42` với `{"status":"published"}` và khóa học thực sự được công bố. Nhóm phát triển nói: “v2 đã có authorization, vấn đề không nghiêm trọng”.

**Đáp án:** Kết luận đó sai. Chức năng publish tồn tại **đường thực thi v1 bỏ qua action `course:publish`**, đồng thời có nguy cơ mass assignment. Phải bảo vệ **mọi entry point** tới publish, giới hạn field và thực thi guard ở domain service/transaction. Test phải xác nhận viewer không thể gây cập nhật hay event công bố qua bất kỳ đường được hỗ trợ nào.

## Ghi nhớ

**Kiểm thử function bypass không dừng ở việc gọi một URL admin và quan sát HTTP 403.** Phải chứng minh mọi đường dẫn đến **cùng chức năng nghiệp vụ** — REST hiện tại/cũ, GraphQL, WebSocket, RPC, worker, batch và công cụ vận hành — đều dùng authorization dựa trên **subject–action–resource–context**, kết hợp RBAC/ABAC và giới hạn object, tenant, field.

Bộ kiểm thử vững chắc có **principal quyền thấp, positive control, inventory action/entry point, kiểm thử lỗi PDP/PIP, role revocation, TOCTOU và no-side-effect assertions**. Chỉ khi người không có `Permit` hợp lệ **không thể thực hiện chức năng qua bất kỳ đường được hỗ trợ nào**, mới có cơ sở kết luận chức năng không bị bypass.
