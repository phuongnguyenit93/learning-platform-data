# Không dựa vào URL khó đoán: thực thi phân quyền phía server

## Mục tiêu học tập

Một tài nguyên có URL dài như `/api/courses/7b4e9a32-68c9-49db-bbea-6a25db2d1371` không trở nên an toàn chỉ vì người ngoài khó đoán chính xác ID. Nếu một user **không có quyền** nhưng vẫn đọc, sửa, tải hoặc xóa tài nguyên khi biết URL, hệ thống đang dựa vào **sự khó đoán của đường dẫn** thay vì kiểm tra authorization.

**“Không dựa vào URL khó đoán”** là nguyên tắc: **tên đường dẫn, ID ngẫu nhiên, URL không công bố, giao diện ẩn liên kết hoặc độ khó tìm ra endpoint không được xem là bằng chứng người gọi được cấp quyền**. Hành động trên tài nguyên riêng tư cần được **server** xác thực principal, xác định canonical action, tải resource authoritative, đánh giá policy theo **subject–action–resource–context** và chặn ở PEP trước khi có side effect trái quyền.

Bài thuộc chương **Server-side enforcement** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết hợp authentication/authorization, RBAC, ABAC, quyền cấp đối tượng và tenant, policy management, kiểm toán và kiểm thử truy cập. Ngoại lệ quan trọng cũng được phân tích: **secret sharing link / bearer capability** có thể là một phương thức cấp quyền chủ đích, nhưng phải được thiết kế như **credential có giới hạn**, chứ không được ngộ nhận mọi URL khó đoán đều là authorization.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **khó dò ID** và **có quyền truy cập**, cùng rủi ro security through obscurity.
2. Phân biệt identifier thường, UUID/ULID, ID tuần tự và **link capability** chứa token bí mật.
3. Nhận diện lỗi **BOLA/IDOR, BFLA, tenant isolation và field-level authorization** khi truy cập bằng URL.
4. Thiết kế bảo vệ REST/GraphQL, trang chi tiết, API download, collection, export và worker.
5. Viết policy với **RBAC/ABAC/object ownership/tenant** và thực thi qua PEP/PDP/PIP, truy vấn DB và transaction guard.
6. Hiểu rò rỉ URL qua lịch sử trình duyệt, log, Referer, analytics, cache, file chia sẻ và bên thứ ba.
7. Kiểm thử bằng principal khác quyền với **cùng ID thật**, không cần đoán hoặc brute-force ID.
8. Thiết kế link công khai có TTL, scope, revocation, kiểm toán và giới hạn để giảm nguy cơ lạm dụng.

## 1. URL không phải một quyết định cấp quyền

Một endpoint thường dùng một URL như **địa chỉ định vị tài nguyên**:

```http
GET /api/tenants/tenant-A/courses/course-42
Authorization: Bearer <access-token>
```

URL giúp server biết **tài nguyên nào được yêu cầu**. Token/session (nếu hợp lệ) giúp server biết **ai đang gọi**. Nhưng cả hai vẫn **chưa đủ**: người gọi phải được **ủy quyền cho action trên tài nguyên đó**.

```text
Request:       user An gọi GET /courses/course-42
Authentication: xác minh An là ai
Authorization:  An có course:read trên course-42,
                trong tenant tương ứng, tại ngữ cảnh hiện hành?
Execution:      chỉ trả field/dòng được phép nếu Permit
```

Nếu server chỉ làm:

```ts
// SAI: biết ID hợp lệ là lấy được tài nguyên.
app.get("/api/courses/:courseId", async (req, res) => {
  const course = await courseRepo.findById(req.params.courseId);
  if (!course) return res.sendStatus(404);
  return res.json(course);
});
```

thì bất kỳ ai gọi đúng URL đều có thể nhận dữ liệu, kể cả khi ID là UUID. ID có thể đã lộ qua email, ticket, export, ảnh chụp, log, giao diện, link được chuyển tiếp hoặc một API khác.

**Tiêu chí an toàn:** dù user biết chính xác URL, hệ thống vẫn từ chối khi thiếu quyền.

## 2. Security through obscurity và defense in depth

**Security through obscurity** là việc kỳ vọng hệ thống an toàn vì cấu trúc, URL hoặc endpoint khó bị tìm ra. Sự khó đoán có thể làm giảm tần suất dò tìm ngẫu nhiên nhưng **không đáp ứng yêu cầu kiểm soát truy cập**.

| Cách làm | Giúp gì? | Không giải quyết được gì? |
| --- | --- | --- |
| URL không được link công khai | Giảm khả năng nhìn thấy trực tiếp | Người biết URL vẫn có thể gọi |
| UUID ngẫu nhiên | Khó enumerate theo dãy số nếu sinh đúng | Không biết actor có quyền hay không |
| ID dài/opaque | Giảm tiết lộ logic nội bộ, khó đoán | Không chặn rò rỉ hoặc chuyển tiếp URL |
| Ẩn nút ở UI | Hướng dẫn người dùng, giảm thao tác sai | Không bảo vệ API bị gọi trực tiếp |
| Đổi tên `/admin` thành chuỗi lạ | Có thể giảm truy cập không chủ đích | Không có authorization nếu ai đó tìm ra |
| Rate limiting | Giảm thử hàng loạt, abuse | Một request trái quyền nhưng đúng URL vẫn thành công |
| WAF/API gateway | Lọc một số lưu lượng bất thường | Không thay được policy object/tenant của domain |

Có thể dùng URL opaque và rate limit như **lớp phòng vệ bổ sung**. Nhưng nguyên tắc chính là **deny access khi không có Permit đáng tin**, ngay cả với ID hoàn toàn chính xác.

### Ví dụ thực tế từ nền tảng học tập

Một ứng dụng học tập có đường dẫn:

```text
/courses/ba047d6b-6bb0-4f48-ae0a-4ba9ae06d0b2/private-results
```

Nếu giáo viên thuộc khóa học A gửi nhầm link này cho học viên không thuộc khóa học, hệ thống phải chặn phần kết quả riêng tư. Việc link đã gửi nhầm không được tự tạo authorization — trừ khi sản phẩm **chủ đích** phát hành một bearer sharing capability cho nội dung đó, với policy riêng (xem phần sau).

## 3. Threat model: khi URL đúng rơi vào tay người sai

Đừng giả định attacker phải brute-force hàng triệu UUID. Một user có thể nhận URL qua những con đường hợp lệ hoặc vô tình:

- Người có quyền **chuyển tiếp link** trong chat hoặc email.
- URL xuất hiện trong screenshot, tài liệu nội bộ, lịch sử trình duyệt hoặc ticket.
- API list/search hay GraphQL trả ID vượt scope.
- Một bản export có tham chiếu đến tài nguyên ngoài tenant.
- URL bị ghi vào server log, analytics hoặc hệ thống quan sát khác.
- Link được mở qua ứng dụng bên thứ ba hoặc trình duyệt có extension.
- Một tài khoản từng được cấp quyền nhưng **đã bị thu hồi** vẫn lưu bookmark.
- Một ID xuất hiện trong thông báo, webhook hoặc message queue.
- Người dùng đoán ID tuần tự, nhưng đây **không phải cách khai thác duy nhất**.

### Các chủ thể kiểm thử cần có

```text
anonymous        Không session
viewerA          Được đọc course 42 thuộc tenant A
editorA          Được sửa nội dung course 42, không publish
publisherA       Được publish course 42 khi đủ điều kiện ABAC
unrelatedUserA   Member tenant A nhưng không liên quan course 42
viewerB          Member tenant B, không thuộc tenant A
revokedUserA     Trước có quyền, nay bị thu hồi
adminA           Admin tenant A, không mặc nhiên admin tenant B
workerService    Danh tính hạ tầng cho job được ủy quyền
```

Một test đúng trọng tâm là lấy **ID resource đã tồn tại và được biết trước trong fixture**, rồi thử dùng token của user không đủ quyền. Không cần kiểm thử brute-force ngoài hệ thống được phép.

## 4. BOLA/IDOR: biết ID nhưng không có quyền trên object

**Broken Object Level Authorization (BOLA)**, thường liên quan **Insecure Direct Object Reference (IDOR)**, xảy ra khi endpoint chấp nhận một tham chiếu tài nguyên nhưng không kiểm tra người gọi có quyền với **đúng đối tượng đó** hay không.

```http
GET /api/enrollments/enrollment-19
Authorization: Bearer <token-cua-hoc-vien-khac>
```

Một học viên khác có thể biết `enrollment-19` vì link được chia sẻ. Nếu backend lấy bản ghi theo ID rồi trả điểm, số điện thoại hoặc ghi chú riêng tư, đó là lỗi object-level authorization.

| Trường hợp | Authentication | Object-level authorization | Kết quả |
| --- | --- | --- | --- |
| An xem enrollment của An | Đúng | Đúng theo policy | Có thể Permit |
| Bình xem enrollment riêng của An | Đúng | Sai | Deny/404 |
| Anonymous xem enrollment của An | Thiếu | Không hợp lệ | 401 hoặc response công khai riêng |
| Teacher của course khác xem enrollment của An | Đúng | Sai assignment/course | Deny/404 |
| Teacher được phân công xem điểm chưa công bố | Đúng | Còn phụ thuộc field/action | Chỉ dữ liệu được phép |

**Không nhầm BOLA với thiếu authentication:** endpoint có thể yêu cầu token hợp lệ mà vẫn có BOLA nếu mọi user đã login được dùng mọi ID.

### BOLA cũng xảy ra với ID ngẫu nhiên

Một request lấy đúng một UUID thuộc người khác vẫn phải bị chặn. UUID cải thiện xác suất đoán ngẫu nhiên nhưng không thay thế `ownerId`, `assignment`, `tenantId` và policy.

## 5. BFLA: URL admin bí mật không bảo vệ chức năng quyền cao

Không chỉ object-level. Những chức năng như `course:publish`, `grade:finalize`, `membership:assign_role`, `policy:publish` phải có **function-level authorization**.

Ví dụ:

```http
POST /api/internal/9c18ce/course-42/publish
Authorization: Bearer <token-viewer>
```

Dù đường dẫn chứa `9c18ce` không công bố, viewer không được publish. Nếu endpoint chỉ check login hoặc cho rằng “không ai biết route”, đó là **Broken Function Level Authorization (BFLA)**.

### Hành động nghiệp vụ không phụ thuộc tên route

```text
POST /api/v2/courses/42/publish
POST /api/v1/courses/42/state
PATCH /api/courses/42
GraphQL mutation publishCourse
Worker PublishCourseJob
```

Nếu các đường này cuối cùng đều công bố khóa học, chúng phải được map đúng vào **canonical action `course:publish`** và kiểm tra cùng ranh giới. Đổi route khó nhớ không vá được đường API legacy hoặc GraphQL gọi thẳng repository.

### Tránh action do client tự khai

```ts
// SAI: client tự chọn action "read" rồi backend thực hiện publish.
const decision = await authorize({
  actor: req.user,
  action: req.body.action,
  resourceId: req.params.id,
});

if (decision === "Permit") {
  await publishCourse(req.params.id);
}
```

Server phải tự biết handler đang thực hiện `course:publish`. Không coi `req.body.action`, route alias hoặc tên operation GraphQL do client đặt là nguồn thẩm quyền.

## 6. UUID, ULID, ID tuần tự và token bí mật không giống nhau

Một identifier là **cách gọi tên đối tượng**. Một credential/capability là **bằng chứng cho phép thực hiện một quyền** khi được xác minh theo policy.

| Loại | Dùng cho | Có tự cấp quyền không? |
| --- | --- | --- |
| ID tuần tự như `1234` | Primary key/URL | Không |
| UUID v4 ngẫu nhiên | ID opaque, khó enumerate hơn | **Không** |
| UUID v7, ULID | ID có tính thứ tự thời gian ở một mức nhất định | **Không** |
| Slug như `lap-trinh-web` | Đường dẫn thân thiện | Không |
| Hash của metadata | Lookup, integrity tùy thiết kế | Không nếu không gắn policy |
| Token chia sẻ ngẫu nhiên bí mật | Bearer capability cho action/resource cụ thể | **Có thể**, nếu thiết kế như credential |
| Signed URL object storage | Capability giới hạn truy cập object/operation | **Có thể**, trong phạm vi chữ ký, hạn dùng và permission nguồn |
| Access token JWT/OAuth | Trình bày thẩm quyền tới API theo claims | Phải verify issuer/audience/scope/time và authorization cần thiết |

**Không đánh giá quyền qua định dạng ID**. Một UUID có xác suất đoán thấp vẫn có thể bị lộ và không mang ý nghĩa “ai sở hữu resource”. Ngược lại, một token bí mật có entropy đủ mạnh, được phát hành qua một quyết định cấp quyền và chỉ dùng cho phạm vi hẹp có thể là một **bearer authorization mechanism** hợp lệ.

### UUID không bảo đảm bí mật vĩnh viễn

Một URL UUID có thể xuất hiện ở nơi khác; ID cũng có thể bị sao chép sau khi người dùng mất quyền. **Kiểm tra authorization mỗi lần** cần thiết nếu tài nguyên được bảo vệ bởi danh tính, membership, role và trạng thái hiện hành.

## 7. Bất biến bảo mật: mọi entry point phải được chặn

Một cách phát biểu:

> Với mọi request đi vào chức năng F và mọi đường dẫn thực thi E, nếu không có **Permit hợp lệ** cho subject–action–resource–context thì F **không được tiết lộ dữ liệu hoặc tạo side effect trái quyền**.

```text
For each entryPoint E that reaches business function F:
  actor = verifiedAuthentication(request)
  resource = authoritativeResourceLookup(request.resourceId)
  action = serverCanonicalAction(F)
  context = trustedMembershipPolicyAndBusinessAttributes(actor, resource)

  decision = policyEngine.authorize(actor, action, resource, context)

  if decision != valid Permit:
      doNotExposeProtectedData()
      doNotCommitBusinessEffects()
  else:
      enforceDecisionAndExecutionGuards()
```

### Ba lớp phải kiểm tra

| Lớp | Mục tiêu | Quan sát |
| --- | --- | --- |
| **PDP** | Policy Deny đúng user thiếu quyền | Unit test theo role/owner/tenant |
| **PEP** | Route/service không chạy chức năng nếu Deny | Integration test HTTP/GraphQL/worker |
| **Execution** | Không ghi, enqueue, gửi email, tạo file trước khi Deny | DB/outbox/queue/storage snapshot |

**Một HTTP 403 không chứng minh không có side effect.** Có hệ thống ghi DB hoặc gửi job trước khi middleware trả lỗi. Test âm tính phải so trạng thái trước/sau, đồng thời cho phép audit Deny hợp lệ.

## 8. Đặt PEP đúng ranh giới server-side

**Policy Enforcement Point (PEP)** là nơi kiểm tra quyết định quyền và chặn thực thi. Có thể có nhiều PEP phối hợp:

```mermaid
flowchart TD
    U[Client biết URL chính xác] --> G[API gateway / authentication]
    G --> H[REST / GraphQL / RPC handler PEP]
    H --> S[Domain service authorization guard]
    S --> D[PDP: subject-action-resource-context]
    D --> P[PIP: role, membership, owner, tenant, status]
    D -->|Permit| R[Scoped repository / transaction]
    D -->|Deny / lỗi| X[Không thực thi]
    R --> O[Database + outbox]
    W[Worker / queue] --> S
```

- **Authentication:** xác định principal hoặc workload thật, không tự quyết định mọi quyền.
- **PIP:** tải thuộc tính đáng tin như tenant, role, membership, owner, assignment, status.
- **PDP:** trả Permit/Deny/NotApplicable/Indeterminate theo policy.
- **PEP:** thực thi kết quả trên các đường gọi.
- **PAP:** quản lý canonical actions, policy version, quyền role và cách kết hợp rule.

### Middleware route là hữu ích nhưng không đủ

```ts
router.post("/courses/:id/publish",
  requireAction("course:publish"), publishHandler);
```

Nếu API v1 hoặc worker gọi thẳng `publishRepository()` mà bỏ qua middleware, vẫn có bypass. Cần đặt **guard ở domain service nhạy cảm**, hoặc cung cấp API service chỉ cho phép business command được ủy quyền thực sự. Repository thường cũng nên có tenant/resource constraints.

## 9. Tenant-aware access: URL tenant cũng không chứng minh quyền

Xét user An có `publisher` ở tenant A và `viewer` ở tenant B.

```text
Request:
  POST /api/tenants/tenant-A/courses/course-99/publish

Body:
  {"tenantId":"tenant-A"}

Source of truth:
  course-99.tenantId = tenant-B
```

**Server không được** kết luận thuộc tenant A chỉ vì path và body trùng nhau. Tenant authoritative phải lấy từ course repository. Tương tự, role phải được tải **trong đúng tenant của resource**, không gộp role toàn account.

```text
Permit course:publish khi:
  authn actor hợp lệ
  AND requestedTenant == course.tenantId
  AND activeMembership(actor, course.tenantId)
  AND publisher thuộc roles(actor, course.tenantId)
  AND actor được phân công course cụ thể
  AND course.status == approved
  AND approval nghiệp vụ còn hiệu lực
```

### Không lấy `tenantId` từ query để làm DB security context chưa xác minh

```ts
// SAI: tenant context được client quyết định.
const tenant = req.query.tenantId;
const rows = await db.courses.findMany({
  where: { tenantId: tenant },
});
```

Đối với collection, phải xác minh tenant actor được phép truy cập trước khi đưa vào query; đối với resource ID cụ thể, cần đối chiếu tenant của resource với tenant đang được yêu cầu.

### Role theo tenant

| Actor | Role tenant A | Role tenant B | Course tenant B |
| --- | --- | --- | --- |
| An | Publisher | Viewer | Không publish chỉ vì role ở A |
| Bình | Tenant admin | Không member | Không quản lý membership của B |
| Chi | Viewer | Publisher | Có thể publish ở B nếu assignment/ABAC đủ |

**Admin của một tenant không phải admin toàn hệ thống.** Ngay cả platform admin cũng cần một policy có action, scope, mục đích và audit riêng; không dùng `isStaff` làm bypass tuyệt đối.

## 10. Ownership, assignment và quan hệ theo đối tượng

Trong cùng tenant, quyền truy cập có thể khác nhau theo object:

```text
tenant A:
  course-42: An là editor
  course-43: An chỉ viewer
  course-44: An không có relation
```

Nếu An biết cả ba URL, `course:update_content` chỉ có thể Permit với course 42 (và còn phụ thuộc status). Không đủ khi server chỉ check:

```ts
// SAI: editor ở tenant A không tự được sửa mọi course của A.
if (actor.rolesAtTenant.includes("editor")) {
  return updateCourse(courseId, patch);
}
```

Một chính sách kết hợp:

```text
membership tenant active
AND RBAC action entitlement
AND (object owner OR explicit editor assignment OR ReBAC editor relation)
AND ABAC resource.status == draft
AND field allowlist chỉ cho nội dung
```

### ReBAC và URL

Grant `course:42#editor@group:editors-A#member` có thể cho thành viên nhóm quyền biên tập course 42. Nhưng việc thuộc nhóm `editors-A` không tự mở course 43 nếu **không có quan hệ grant liên kết với course 43**.

**Không suy quyền từ việc hai object cùng tenant, cùng prefix URL hoặc cùng parent name.** Quan hệ nào được truyền quyền phải được policy định nghĩa.

## 11. Quyền đọc và quyền ghi phải được kiểm tra riêng

Một URL có thể được chia sẻ để xem metadata nhưng không để sửa hoặc xuất dữ liệu.

| Action | Chứng cứ cần thiết | Không được suy từ |
| --- | --- | --- |
| `course:read` | Viewer/editor/owner relation, tenant, visibility | Biết course ID |
| `course:update_content` | Editor/owner, draft, allowed fields | Đã từng đọc course |
| `course:publish` | Publisher, assignment, approval | URL publish tồn tại |
| `grade:read_private` | Teacher/learner đúng enrollment, field scope | Đã xem danh sách course |
| `grade:finalize` | Permission riêng, workflow/SoD nếu cần | Có quyền sửa draft |
| `report:export` | Action, dataset, tenant, row/field scope | Có quyền preview |
| `membership:assign_role` | Admin action và delegation ceiling | Có thể xem member list |
| `policy:publish` | PAP permission và approval | Có URL policy editor |

### HTTP method cũng không phải chính sách

Nếu `POST /courses/42/publish` được bảo vệ nhưng `PATCH /courses/42` với `{"status":"published"}` không bị lọc, quyền publish vẫn bị vượt qua. **Tính năng nghiệp vụ thật** quyết định action, không chỉ tên route hoặc method.

## 12. Nested resources: ID con phải thuộc đúng parent

Một lỗi phổ biến:

```http
GET /api/courses/course-42/submissions/submission-99
```

Backend kiểm tra actor có quyền course 42 rồi gọi `submissionRepo.findById("submission-99")`, nhưng submission 99 thực tế thuộc course khác/tenant khác.

```text
Bắt buộc:
  submission.courseId == course.id
  submission.tenantId == course.tenantId
  actor có quyền đối với submission/action/fields
```

SQL minh họa:

```sql
SELECT s.submission_id, s.course_id, s.tenant_id, s.content
FROM submissions AS s
JOIN courses AS c
  ON c.tenant_id = s.tenant_id
 AND c.course_id = s.course_id
WHERE s.submission_id = :submission_id
  AND s.course_id = :course_id
  AND s.tenant_id = :verified_tenant_id;
```

Query này chỉ chứng minh **ràng buộc tài nguyên/tenant**. Nó **chưa chứng minh** actor được phép đọc submission. Phải kết hợp với PEP/PDP và field-level restrictions.

### Đừng quên path có nhiều ID

Đối với `/tenants/A/courses/42/students/19/grades/77`, cần xác minh quan hệ course–student–grade. Nếu chỉ kiểm tra tenant, actor vẫn có thể xem dữ liệu của một học viên khác trong cùng tenant.

## 13. Collection/list/search không dùng một URL object để chặn

Với `GET /api/courses`, không có course ID cụ thể. Server cần cấp quyền **collection scope**, rồi query đúng tập dòng và field.

```sql
SELECT c.course_id, c.title, c.status
FROM courses AS c
WHERE c.tenant_id = :verified_tenant_id
  AND (
    c.visibility = 'tenant_visible'
    OR EXISTS (
      SELECT 1 FROM course_memberships AS cm
      WHERE cm.tenant_id = c.tenant_id
        AND cm.course_id = c.course_id
        AND cm.user_id = :verified_user_id
        AND cm.status = 'active'
    )
  )
ORDER BY c.course_id
LIMIT :page_size;
```

**Không đủ** khi check user là tenant member rồi trả tất cả private courses trong tenant. Query phải tuân theo policy collection: visibility/owner/assignment/relations.

### Những nguồn rò rỉ phụ

- `totalCount`/pagination đếm cả object ngoài scope.
- Search/autocomplete hiển thị tên học viên hoặc khóa học riêng tư.
- Filter/sort trên field nhạy cảm cho phép suy thông tin.
- Export chạy query khác với API list.
- GraphQL nested relations hoặc DataLoader cache lấy row chưa được lọc.
- API analytics trả aggregate từ nhiều tenant ngoài scope.

Dù URL từng object khó đoán, **collection endpoint có thể tiết lộ toàn bộ ID**. Hãy bảo vệ cả list/search/aggregate, không chỉ detail.

## 14. Server-side implementation: mô hình dữ liệu và chính sách

Ví dụ TypeScript dưới đây minh họa một HTTP API dùng session đã xác thực. Các repository và framework interfaces là **hợp đồng minh họa**, không phải chương trình độc lập có thể chạy nguyên xi.

### 14.1. Dữ liệu đáng tin

```ts
type CourseAction =
  | "course:read"
  | "course:update_content"
  | "course:publish";

type TenantRole = "viewer" | "editor" | "publisher" | "tenant_admin";

type VerifiedIdentity = {
  userId: string; // Từ authentication layer, không phải body.
};

type TenantMembership = {
  tenantId: string;
  userId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  roles: readonly TenantRole[];
  expiresAtMs: number | null;
  revision: number;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  visibility: "private" | "tenant_visible";
  approvalValid: boolean;
  version: number;
};

type CourseRelation = {
  tenantId: string;
  courseId: string;
  userId: string;
  relation: "viewer" | "editor";
  status: "active" | "revoked";
};

type VerifiedCourseContext = {
  actorId: string;
  tenantId: string;
  roles: ReadonlySet<TenantRole>;
  membershipRevision: number;
  course: Course;
  relations: ReadonlySet<"viewer" | "editor">;
  assigned: boolean;
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

**Trust boundary:** `VerifiedCourseContext` chỉ được tạo bằng authentication + PIP/repository ở backend. Client không thể cung cấp `roles`, `relations` hay `approvalValid` để tự tạo Permit.

### 14.2. Tải context theo resource authoritative

```ts
async function resolveCourseContext(
  identity: VerifiedIdentity,
  requestedTenantId: string,
  courseId: string,
): Promise<VerifiedCourseContext | null> {
  // Course ID trong URL chỉ xác định đối tượng cần kiểm tra.
  const course: Course | null = await courseRepo.findById(courseId);

  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  const membership: TenantMembership | null =
    await membershipRepo.findCurrent(identity.userId, course.tenantId);

  const now = Date.now();
  if (
    !membership ||
    membership.userId !== identity.userId ||
    membership.tenantId !== course.tenantId ||
    membership.status !== "active" ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= now)
  ) {
    return null;
  }

  // Repository phải tự bảo vệ object/tenant/relationship integrity.
  const [relations, assigned] = await Promise.all([
    relationRepo.activeForUserAndCourse({
      tenantId: course.tenantId,
      courseId: course.id,
      userId: identity.userId,
    }),
    assignmentRepo.isAssigned({
      tenantId: course.tenantId,
      courseId: course.id,
      userId: identity.userId,
    }),
  ]);

  const effective = new Set<"viewer" | "editor">();
  for (const relation of relations as CourseRelation[]) {
    if (
      relation.status === "active" &&
      relation.userId === identity.userId &&
      relation.courseId === course.id &&
      relation.tenantId === course.tenantId
    ) {
      effective.add(relation.relation);
    }
  }

  return {
    actorId: identity.userId,
    tenantId: course.tenantId,
    roles: new Set(membership.roles),
    membershipRevision: membership.revision,
    course,
    relations: effective,
    assigned: assigned === true,
  };
}
```

Ví dụ giả định `requestedTenantId` đến từ path và được so với resource. Với endpoint không chứa tenant trong path, resolver có thể tải resource trước rồi dùng **course.tenantId** để lấy membership. Nếu resource/PIP lỗi, handler phải **fail closed**, không trả `null` rồi thử một default tenant cho phép.

### 14.3. PDP: role + owner/relation + trạng thái

```ts
function decideCourseAction(
  ctx: VerifiedCourseContext,
  action: CourseAction,
): Decision {
  if (ctx.tenantId !== ctx.course.tenantId) {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  const isOwner = ctx.course.ownerId === ctx.actorId;
  const isEditor = ctx.relations.has("editor");
  const isViewer = ctx.relations.has("viewer");

  switch (action) {
    case "course:read":
      return (isOwner || isEditor || isViewer ||
          ctx.course.visibility === "tenant_visible")
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_VISIBLE" };

    case "course:update_content":
      return (
        (isOwner || isEditor) &&
        ctx.course.status === "draft"
      ) ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_EDITOR_OR_DRAFT" };

    case "course:publish":
      return (
        ctx.roles.has("publisher") &&
        ctx.assigned &&
        ctx.course.status === "approved" &&
        ctx.course.approvalValid
      ) ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_PUBLISHER_OR_APPROVED" };

    default:
      return { effect: "Deny", reason: "UNKNOWN_ACTION" };
  }
}
```

Ở ví dụ này, course `tenant_visible` có thể được mọi **active tenant member** đọc; resolver đã kiểm tra membership. Đừng chuyển điều kiện này nguyên xi vào endpoint public/anonymous. `publisher` chỉ là quyền ứng viên: vẫn cần assignment, trạng thái và approval.

### 14.4. Không ghép user ID vào URL để xác nhận sở hữu

Cách sau là sai:

```ts
// SAI: userId trong URL cũng do client kiểm soát.
if (req.params.userId === req.query.ownerId) {
  return res.json(await loadPrivateRecord(req.params.recordId));
}
```

Cần so identity từ authentication với owner/relationship từ repository **trên resource đã chọn**, không so hai tham số cùng lấy từ request.

## 15. PEP handler: dù biết UUID cũng không vượt quyền

Endpoint cho course read:

```ts
async function getCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(
      identity,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    await auditAuthzUnavailable(req, "ATTRIBUTES_UNAVAILABLE");
    return res.sendStatus(503);
  }

  // Có thể trả 404 để không tiết lộ đối tượng ngoài scope.
  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseAction(ctx, "course:read");
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:read", ctx.course.id);
    return res.sendStatus(404);
  }

  // Không serialize toàn bộ DB row với field nhạy cảm.
  return res.status(200).json({
    id: ctx.course.id,
    title: await courseRepo.readAuthorizedTitle(ctx.course.id),
    status: ctx.course.status,
  });
}
```

Code minh họa một **backend contract**; `RequestContext`, `ResponseContext` và repositories cần được triển khai theo framework thật. Query lấy title phải cùng tenant/resource được xác minh hoặc nhận row đã tải nhất quán; không được gọi một repository mở quyền riêng biệt chỉ vì handler đã Permit.

### Vì sao cần kiểm tra cả response?

Một endpoint có thể từ chối update nhưng vẫn trả một row với `privateNotes` hoặc `studentEmails` do serializer mặc định. **Field-level authorization** phải giới hạn những gì được đọc, kể cả với actor được phép xem metadata.

### PEP ở domain service

Nếu `getCourse` được bảo vệ mà GraphQL gọi thẳng `courseRepo.findById` rồi trả dữ liệu, bảo mật vẫn không hoàn chỉnh. Domain service nên cung cấp những method **đã ràng buộc quyền và scope**, thay vì cho mọi caller gọi repository thô.

## 16. Cập nhật nội dung: protected action và transaction guards

Một editor có thể sửa tiêu đề course đang draft, nhưng không được gửi body thay `tenantId`, `ownerId` hoặc `status`.

```http
PATCH /api/tenants/tenant-A/courses/course-42/content
Content-Type: application/json

{
  "title": "Khóa học mới",
  "status": "published",
  "tenantId": "tenant-B",
  "ownerId": "attacker"
}
```

Nếu server dùng `update(req.body)`, một permission thấp trở thành publish/transfer/owner assignment. Đây là **mass assignment** kết hợp field/function-level bypass.

### Parser chỉ nhận field nội dung

```ts
type ContentPatch = {
  title?: string;
  description?: string;
};

type ParseResult =
  | { ok: true; value: ContentPatch }
  | { ok: false };

function parseContentPatch(body: unknown): ParseResult {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return { ok: false };
  }

  const fields = Object.entries(body);
  const allowed = new Set(["title", "description"]);

  if (fields.length === 0 || fields.some(([key, value]) =>
    !allowed.has(key) || typeof value !== "string")) {
    return { ok: false };
  }

  const data = body as Record<string, string>;
  if (data.title !== undefined && data.title.length > 200) {
    return { ok: false };
  }

  return {
    ok: true,
    value: {
      ...(data.title !== undefined ? { title: data.title } : {}),
      ...(data.description !== undefined
        ? { description: data.description } : {}),
    },
  };
}
```

Production cần validation chi tiết hơn: Unicode length, empty values, content format, size và nghiệp vụ. Nhưng **allowlist tại server** là cốt lõi; TypeScript type và UI hide field không ngăn client gửi JSON khác.

### Handler chỉ thực thi khi Permit

```ts
async function updateCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  const patch = parseContentPatch(req.body);
  if (!patch.ok) return res.sendStatus(400);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(
      identity,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseAction(ctx, "course:update_content");
  if (decision.effect !== "Permit") return res.sendStatus(403);

  // Contract: repository phải tái kiểm tra tenant/owner/relation,
  // trạng thái, permission và version tại commit theo policy.
  const outcome = await courseService.updateContentWithGuards({
    actorId: ctx.actorId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    requiredAction: "course:update_content",
    expectedCourseVersion: ctx.course.version,
    expectedMembershipRevision: ctx.membershipRevision,
    patch: patch.value,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "updated") return res.sendStatus(503);

  return res.sendStatus(204);
}
```

**Tên `updateContentWithGuards` không tự bảo đảm quyền.** Implementation phải thật sự kiểm tra các điều kiện tương ứng, bao gồm quan hệ editor còn active và tenant/resource không đổi trái quyền. Việc đưa các field `expected*Version` vào lệnh gọi không thay thế consistency thực.

## 17. SQL: bảo vệ ranh giới resource và tenant tại tầng dữ liệu

Một truy vấn theo ID đơn lẻ:

```sql
-- SAI nếu dùng cho dữ liệu riêng tư mà không có kiểm tra quyền khác.
SELECT * FROM courses WHERE course_id = :course_id;
```

Tốt hơn cho resource tenant-scoped:

```sql
SELECT course_id, tenant_id, status, version
FROM courses
WHERE course_id = :course_id
  AND tenant_id = :verified_tenant_id;
```

Nhưng query này **chỉ bảo vệ tenant binding**: nếu actor thuộc A nhưng không được đọc course 42 riêng tư tại A, vẫn cần object-level relation/policy.

### Query xác nhận quyền relation khi đọc

```sql
SELECT c.course_id, c.title
FROM courses AS c
WHERE c.course_id = :course_id
  AND c.tenant_id = :verified_tenant_id
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = c.tenant_id
      AND m.user_id = :authenticated_user_id
      AND m.status = 'active'
  )
  AND (
    c.visibility = 'tenant_visible'
    OR c.owner_id = :authenticated_user_id
    OR EXISTS (
      SELECT 1
      FROM course_relations AS rel
      WHERE rel.tenant_id = c.tenant_id
        AND rel.course_id = c.course_id
        AND rel.user_id = :authenticated_user_id
        AND rel.relation IN ('viewer', 'editor')
        AND rel.status = 'active'
    )
  );
```

Đây là một SQL mẫu để minh họa **row scoping**. Với thành viên hết hạn, nested groups, role/action cụ thể và field-level constraints, cần điều kiện bổ sung. DB tables và columns là giả định; không sao chép nguyên xi khi schema thực tế khác.

### Transaction guard cho thao tác ghi

```sql
UPDATE courses
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND course_id = :course_id
  AND status = 'draft'
  AND version = :expected_course_version;
```

Câu UPDATE này **chưa kiểm tra actor, owner/editor relation hoặc membership hiện hành**. Nó chỉ là **một phần** của guard. Hệ thống phải tái xác minh những điều kiện còn lại ở điểm ghi, trong một transaction/cơ chế nhất quán phù hợp, tránh dùng Permit cũ khi role đã revoked.

## 18. Row-Level Security là defense in depth, không phải toàn bộ authorization

PostgreSQL RLS có thể giới hạn hàng theo tenant khi cấu hình đúng. Ví dụ **mang tính minh họa**:

```sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses FORCE ROW LEVEL SECURITY;

CREATE POLICY courses_tenant_read ON courses
FOR SELECT USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')
);
```

Cần chú ý:

1. `app.tenant_id` chỉ được server đặt từ **tenant context đã xác minh**; client không được tự chạy SQL đặt tenant.
2. DB role ứng dụng không có `BYPASSRLS`/superuser quyền cao gây bypass; xem cả table owner và `FORCE ROW LEVEL SECURITY`.
3. Connection pool không giữ setting tenant của request trước.
4. RLS policies khác cùng bảng có thể kết hợp theo **OR** nếu là permissive; một policy rộng hơn có thể làm rò hàng dù policy tenant ở trên đúng. Cần review toàn bộ kết hợp permissive/restrictive.
5. Cần kiểm tra permissions của function, view, background job, migration/maintenance connections và các đường truy vấn.
6. RLS theo tenant **không tự quyết định** `course:publish` hay `grade:finalize` hoặc quyền field-level.

Không coi một cơ sở dữ liệu có RLS là lý do bỏ qua policy server: **tenant isolation và business authorization phải được tích hợp**, không chỉ giao cho một SQL setting.

## 19. URL download/export: biết đường dẫn file không tạo quyền tải

Một API có thể bảo vệ `POST /reports/export` nhưng trả file tại:

```text
/downloads/7cbfae8e-9df7-4b3b-bd9d-a992a343b4a5.csv
```

Nếu đường dẫn tải file chỉ kiểm tra ID có tồn tại, bất kỳ người giữ URL đều tải được dữ liệu, kể cả sau khi quyền export của chủ file bị thu hồi.

### Export và download là hai action

| Giai đoạn | Authorization cần có |
| --- | --- |
| `report:preview` | Dataset row/field scope dành cho người xem |
| `report:export` | Quyền tạo bản sao dữ liệu, có thể cần approval |
| Worker export | Actor/delegation còn hợp lệ hoặc capability giới hạn |
| `report:download` | Quyền với **file cụ thể**, tenant, owner, expiry |
| File/object storage | Không để object public chỉ vì key khó đoán |
| Link chia sẻ | Nếu có, policy capability riêng, không chỉ file UUID |

Một file export cần metadata tin cậy:

```text
fileId
tenantId
requesterId
datasetScope
fieldClassification
createdAt/expiresAt
storageKey
sharingPolicy / download policy
```

### Download PEP

```text
GET /api/reports/files/{fileId}/download

1. Xác thực actor hoặc xác minh capability dành riêng file.
2. Tải file metadata authoritative.
3. Xác minh tenant, owner/access grant, status/TTL.
4. Chỉ trả stream hoặc phát hành signed URL có scope ngắn sau Permit.
5. Audit file download và kết quả.
```

Không cho storage bucket/object công khai toàn bộ vì file name là UUID. Storage prefix như `tenant-A/exports/file-77.csv` không phải authorization.

## 20. Ngoại lệ: secret sharing link là một bearer capability

Đến đây cần phân biệt quan trọng.

**URL có một token ngẫu nhiên thực sự bí mật** có thể được thiết kế để **quyền được chứng minh bằng possession của token**, ví dụ người dùng tạo link chia sẻ chỉ đọc một tài liệu trong 30 phút. Đây là một **quyết định chính sách** chứ không phải mặc định của mọi resource URL.

Ví dụ:

```text
Private identifier URL:
  /documents/document-42
  -> Cần authn + ACL/relationship theo user.

Explicit capability link:
  /share/v1/<high-entropy-secret-token>
  -> Server verify token, scope, TTL, revocation,
     allowed action/resource/conditions.
```

| Thuộc tính | Private resource URL với UUID | Explicit bearer capability URL |
| --- | --- | --- |
| Mục đích | Định danh object | Cho truy cập theo grant giới hạn |
| Bí mật URL có là điều kiện? | **Không** | **Có**, nếu policy chủ đích |
| Issuer/grant | Không nhất thiết | Phải có authority phát hành |
| Scope hành động | Do RBAC/ABAC/ACL quyết định | Gắn rõ với token |
| TTL/revocation | Theo permission người dùng | Phải định nghĩa TTL và cách thu hồi |
| Ai có URL được dùng? | Chỉ người có quyền khác | Người giữ token đủ điều kiện theo policy, có thể cần thêm authn |
| Rủi ro khi URL lộ | Lộ ID, nhưng PEP vẫn chặn | Token bị lộ **có thể cấp quyền** |
| Cách xử lý | Không coi URL là bí mật | Bảo vệ token như một credential |

**Không phủ nhận bearer capability:** signed URLs và magic/share links có thể hợp lệ. Nhưng đây là thiết kế **authn/authz bằng possession của secret**, cần entropy, scope, expiration, audience, revocation, monitoring và chính sách sử dụng phù hợp.

### Khi không nên dùng chỉ bearer link

- Dữ liệu rất nhạy cảm hoặc có yêu cầu xác minh danh tính người nhận.
- Thao tác ghi/xóa/cấp role, thay điểm, thay thông tin tài khoản.
- Dữ liệu cần audit theo người nhận cụ thể chứ không chỉ theo link.
- Quyền cần thu hồi tức thì trên nhiều hệ thống mà token offline chưa hỗ trợ.
- Khả năng chuyển tiếp link trái phép là rủi ro không chấp nhận được.

Lúc đó có thể yêu cầu **cả token và authentication** hoặc không dùng share link.

## 21. Thiết kế capability link có scope và thời hạn

Một grant chia sẻ có thể chứa:

```text
grantId = share-77
resourceId = document-42
tenantId = tenant-A
action = document:read
issuedBy = user:An
expiresAt = 2026-12-01T15:00:00Z
status = active
maxUses = 1 (nếu cần)
revocationRevision = 4
tokenHash = SHA256(randomSecret)
```

Token thật chỉ phát cho người được cấp một lần theo workflow. Database có thể lưu **hash** của token đủ entropy để giảm nguy cơ lộ secret nếu DB đọc được; với token ngẫu nhiên cryptographically secure, hash nhanh phù hợp mô hình lookup, khác password entropy thấp thường cần password KDF.

### Token phải khó đoán thật sự

- Sinh bằng cryptographically secure random generator, không dùng `Math.random()`.
- Token có entropy phù hợp mức rủi ro; ví dụ **32 byte ngẫu nhiên** cho bearer link.
- Không dùng email, timestamp, ID tuần tự, mã dễ suy hoặc base64 của object ID làm secret.
- Không dùng UUID của object làm vừa identifier vừa bearer permission.
- Token cần bind vào **grant/action/resource/tenant/expiry**, không chỉ kiểm tra chuỗi “đúng định dạng”.
- Rate limit, monitoring và phát hiện brute-force là phòng vệ bổ sung.

### Ví dụ Node.js: sinh secret và lưu hash

```ts
import { randomBytes, createHash } from "node:crypto";

function newShareToken(): {
  rawToken: string;
  tokenHash: string;
} {
  const rawToken = randomBytes(32).toString("base64url");
  const tokenHash = createHash("sha256")
    .update(rawToken, "utf8")
    .digest("hex");

  return { rawToken, tokenHash };
}

function hashPresentedToken(rawToken: string): string {
  return createHash("sha256")
    .update(rawToken, "utf8")
    .digest("hex");
}
```

**Giới hạn:** code mới sinh token/hash, **chưa phát hành grant hoặc cấp quyền**. Issuer phải xác thực người tạo link, kiểm tra `document:share_link` trên resource, lưu grant có scope/TTL, audit và chỉ sau đó trả token qua kênh phù hợp.

### Khi dùng link

```text
1. Nhận token bí mật.
2. Validate encoding/length, hash token và tìm grant authoritative.
3. Kiểm tra grant active, chưa hết hạn/revoked/consumed.
4. Kiểm tra grant trỏ đúng document và tenant.
5. Chỉ cho action document:read (không update/delete).
6. Kiểm tra resource còn được phép share theo platform policy.
7. Với one-time link: consume atomically cùng thao tác theo contract.
8. Trả dữ liệu giới hạn, no-store khi cần; audit access.
```

Trường hợp `maxUses=1` phải tăng usage **nguyên tử**: hai request đồng thời không được mỗi request thấy `uses=0` rồi cùng thành công nếu policy chỉ cho một lần.

## 22. Signed URL của object storage: là credential có hạn, không phải ID

Một storage service có thể cung cấp presigned URL cho một object với method và thời hạn giới hạn. Khi URL được phát hành và người giữ dùng nó, authorization dựa trên **chữ ký hợp lệ và quyền/scope của issuer** theo cơ chế storage.

Điều cần phân biệt:

- **Bản thân URL ký sẵn là bearer capability**. Ai có URL thường có thể dùng trong thời hạn và các điều kiện mà storage áp dụng, không nhất thiết phải đăng nhập ứng dụng.
- Vì vậy, **bước phát hành** presigned URL phải được server authorization bảo vệ theo user, file, tenant, action.
- Scope nên hẹp: chỉ object, operation (ví dụ GET), loại file và TTL phù hợp.
- Không cho user chọn storage key tùy ý rồi server ký bằng quyền service account.
- Cần chính sách revoke/giảm thời hạn nếu nội dung nhạy cảm; có hệ thống không thể thu hồi từng URL ngay mà cần vô hiệu credential/object hoặc proxy qua gateway có kiểm tra.
- Audit issuance và download khi có thể; storage access log có thể có giới hạn actor attribution.

### Ví dụ phát hành đúng quy trình

```text
Client requests download file-77
  -> authenticate user
  -> find file-77 metadata (tenant, owner, state)
  -> authorize report:download on file-77
  -> create short-lived GET-only signed URL for exact storage object
  -> return URL
```

Không làm:

```text
GET /sign?objectKey=tenant-B/private/file-88
  -> service account ký mọi key bất kỳ
```

Với nhu cầu thu hồi theo membership tại **mỗi lần tải**, một download gateway stream dữ liệu sau authz có thể phù hợp hơn phát URL sống lâu.

## 23. Các kênh lộ URL và token nhạy cảm

Với **URL identifier thông thường**, rò URL không được tạo quyền. Với **bearer capability**, rò URL có thể là rò credential.

| Kênh | Rủi ro | Giảm thiểu |
| --- | --- | --- |
| Browser history | Người khác trên máy có thể mở link | Tránh long-lived bearer links, session hygiene |
| Referer header | URL chứa token có thể bị đưa sang trang ngoài | Referrer-Policy phù hợp, không nhúng third-party từ trang token |
| Access/proxy logs | Raw URL/query string có token được ghi | Redact token, kiểm soát log/retention |
| Analytics | URL đầy đủ gửi cho third party | Loại bỏ secret khỏi tracking |
| Screenshots/support tickets | Link được sao chép hoặc chụp lại | Chặn/che secret trong tài liệu |
| Email/chat forwarding | Người nhận khác có thể dùng bearer link | TTL, giới hạn người nhận, authn bổ sung |
| Link preview bot | Có thể truy cập link trước người dùng | Không thực hiện mutation qua GET, quy tắc one-time hợp lý |
| Browser extensions | Có thể đọc URL/content theo quyền extension | Giới hạn TTL và scope |
| Shared caches/CDN | Nội dung riêng được cache cho người khác | Cache-Control và authorization-aware caching |
| Error monitoring | Stack trace lưu full URL | Sanitize telemetry |
| Redirect | Token lộ qua URL chuyển tiếp | Tránh redirect kèm bearer token |

### Referrer-Policy và đường dẫn không có third-party

Nếu trang mở bằng secret URL tải tài nguyên từ domain khác, một số cấu hình Referer hoặc analytics có thể gửi thông tin URL. Có thể dùng `Referrer-Policy: no-referrer` cho trang capability nhạy cảm và hạn chế third-party resources. Dù browser hiện đại có chính sách mặc định riêng, đừng dựa hoàn toàn vào mặc định nếu token là credential.

### Tránh đặt token lâu dài trong URL

Cookie/session bảo vệ phù hợp hoặc flow đổi **one-time URL token thành session ngắn hạn** có thể giảm việc secret nằm trong address bar/log/history, nhưng bản thân bước exchange cũng phải an toàn (CSRF, token fixation, expiry, session binding, privacy). Không coi việc đổi token thành cookie là phép tự động làm hết mọi rủi ro.

## 24. Cache, CDN, proxy và page metadata

Một hệ thống có thể PEP đúng ở API nhưng vô tình **cache response riêng tư** rồi phục vụ cho user khác.

```text
User An: GET /courses/course-42/grades -> 200 private data
Shared cache: key chỉ dựa trên URL
User Bình: GET cùng URL -> nhận response cache của An
```

Bài toán này không được sửa bằng cách đổi URL dài hơn; cần **cache isolation**.

### Bảo vệ cache

- Với dữ liệu có tính cá nhân hoặc bearer token, cân nhắc `Cache-Control: private, no-store` hoặc cấu hình thích hợp.
- Shared cache/CDN phải có key theo tenant/identity/authorization context nếu có cache riêng và được phép; nếu không, **không cache**.
- Không để CDN bỏ qua Authorization/Cookie rồi trả dữ liệu theo path chung.
- GraphQL DataLoader/SSR cache phải tách theo request/tenant/subject; không tái dùng object đã được serialize với field quyền cao.
- Khi role, membership, owner hoặc policy thay đổi, invalidate cache Permit/response theo dependency hoặc version.
- Kiểm tra `ETag`, `304 Not Modified` và conditional requests không tiết lộ dữ liệu ngoài scope hoặc bỏ qua authorization.

### Trang HTML và metadata

Dù API bảo vệ nội dung, SSR/HTML có thể lộ ID, title hoặc dữ liệu nhạy cảm trong:

- SEO/Open Graph metadata.
- JSON bootstrap state.
- Prefetch payload.
- Error/debug page.
- Client-side route manifest.
- Source maps với config nhạy cảm.

Không nên đưa dữ liệu không được phép vào HTML rồi “ẩn bằng CSS”. **Server phải lọc trước khi serialize**, kể cả khi nội dung không nhìn thấy ngay.

## 25. Không dùng GET để thay đổi dữ liệu chỉ vì URL bí mật

Một link dạng:

```text
https://app.example.invalid/approve?secret=<token>
```

rất nguy hiểm nếu GET **tự động approve/delete/transfer** khi link được mở bởi người dùng, link scanner hoặc preview bot.

### Phân biệt mở link với xác nhận action

Với action nhạy cảm:

1. GET có thể hiển thị màn hình xác nhận/thông tin giới hạn, không thực hiện mutation.
2. Người dùng xác thực hoặc trình bày capability phù hợp và **chủ động** xác nhận qua POST/command.
3. Kiểm tra authorization, CSRF khi dùng cookie, one-time token/status/version.
4. Commit atomically, audit, chặn replay.

**Secret URL cũng không làm GET mutation an toàn.** Một công cụ preview link có thể vô tình kích hoạt trước người nhận. Với magic login link hoặc một luồng exchange có semantics khác, cần thiết kế cẩn thận chống prefetch, CSRF và replay theo threat model.

### CORS và CSRF

- **CORS không phải authorization**: browser đọc response cross-origin bị giới hạn không có nghĩa request server đã bị chặn hoặc dữ liệu không bị lộ qua kênh khác.
- **CSRF** bảo vệ request dựa vào ambient credentials như cookie, không thay policy object/tenant.
- **SameSite cookie** hữu ích nhưng không đủ thay xác thực action và anti-CSRF strategy trong mọi cấu hình.
- Endpoint dùng bearer token trong header vẫn phải kiểm tra scope và permission, không được suy vì “không dùng cookie” là an toàn hoàn toàn.

## 26. Worker, queue, webhook và service-to-service cũng phải kiểm tra

Một API HTTP có guard chặt nhưng worker có thể bị yêu cầu xử lý một ID từ queue:

```json
{
  "type": "PublishCourseJob",
  "courseId": "course-99",
  "tenantId": "tenant-A",
  "isAuthorized": true
}
```

Nếu service account worker có quyền trên mọi tenant và tin `isAuthorized=true`, một người dùng quyền thấp có thể tạo job làm thay quyền cao (**confused deputy**).

### Policy cho job

| Thành phần | Cần xác minh |
| --- | --- |
| Producer | Ai được enqueue action đó? |
| Workload identity | Service gọi/worker có credential đáng tin? |
| Business actor | Người dùng/đơn vị nào yêu cầu action? |
| Delegation/capability | Có chứng cứ ủy nhiệm đúng actor/action/resource/tenant/TTL? |
| Resource | Tenant/status/version từ repository |
| Execution | Policy còn hiệu lực theo cam kết, transaction guard |
| Retry | Không chạy lại sau revoke/expire hoặc commit trùng |
| Audit | Ghi actor nghiệp vụ và workload, decision và outcome |

Một queue message chứa resource UUID hoặc case ID **không mang theo authorization** nếu không có capability/ủy nhiệm đáng tin. Worker cần được xây như một PEP độc lập hoặc gọi domain service luôn kiểm quyền.

### Webhook

Nếu hệ thống nhận callback có tài nguyên ID, cần xác thực sender/chữ ký sự kiện phù hợp, tenant/resource binding và action policy. Không tin chỉ vì callback URL là một chuỗi bí mật khó đoán; webhook secret có thể là credential và cần rotation, scope, replay protection riêng.

## 27. Rate limiting, log và phát hiện dò tài nguyên

ID opaque hữu ích để giảm enumerate tự động, còn rate limiting/WAF giúp giảm abuse. Nhưng **đây là defense in depth**.

Một hệ thống nên theo dõi:

- Tỷ lệ `Deny/404` tăng mạnh theo một actor hoặc IP.
- Một token truy vấn nhiều object không thuộc scope.
- Cross-tenant ID/membership mismatch liên tục.
- Request tới endpoint legacy/admin không được phép.
- Tần suất cấp hoặc sử dụng share link bất thường.
- Repeated download failures và link token revoked/expired.
- API trả Deny nhưng phát hiện side effect nghiệp vụ.

Không cần lộ nguyên secret URL/token trong log. Có thể dùng trace ID và mã lỗi, cùng hash/token ID không có khả năng tự cấp quyền. Đừng dựa vào sự hiện diện của log để thay authorization guard.

### Không leak existence qua error response

Một API có thể chọn:

```text
401 khi chưa xác thực
403 khi xác thực nhưng không có quyền
404 khi muốn che giấu resource ngoài scope
503 khi PDP/PIP không thể xác minh vì lỗi hạ tầng
409 khi resource/permission version xung đột
```

`403` hay `404` là lựa chọn contract/visibility policy; **điều cốt lõi là không tiết lộ nội dung hoặc gây tác dụng trái quyền**. Hãy nhất quán về body, metadata và sự tồn tại khi cần chống enumeration; không trả object title ở response lỗi hoặc khác biệt quá rõ qua endpoints phụ.

Đừng vì dùng `404` mà bỏ kiểm tra quyền. Một route `404` đơn giản do không tồn tại không chứng minh route có resource thật sẽ Deny.

## 28. Fail closed: không có Permit đáng tin thì không thực thi

Một policy engine có thể trả nhiều trạng thái:

| Trạng thái | Nghĩa | Hành vi an toàn |
| --- | --- | --- |
| `Permit` | Có quyền hợp lệ trên context đáng tin | Thực thi kèm obligations và guards |
| `Deny` | Không đủ quyền | Không thực thi |
| `NotApplicable` | Không có policy áp dụng | Không tự cho phép |
| `Indeterminate` | Không quyết định được | Không thực thi |
| PDP timeout | Nguồn quyết định không phản hồi | Không thực thi, lỗi phù hợp |
| PIP không tải được membership | Không chứng minh được actor có quyền | Không cấp role mặc định |
| Resource repo lỗi/thiếu tenant | Không biết resource authoritative | Không đoán theo header/client |
| Policy version không hợp lệ | Không chứng minh Permit | Không fallback sang rule mở rộng |
| Cache Permit expired | Quyết định cũ không đáng tin | Không dùng vô thời hạn |

Ví dụ sai:

```ts
// SAI: policy service lỗi thì cho phép vì URL là UUID.
const allowed = await authorize(ctx).catch(() => true);

// SAI: Deny mới chặn; undefined/NotApplicable đi tiếp.
if (decision?.effect !== "Deny") {
  await updateCourse();
}
```

**Fail closed không đồng nghĩa mọi lỗi đều là 403**; lỗi kỹ thuật có thể là 503 và race là 409. Nhưng không có Permit đáng tin thì **không cập nhật, phát event, gửi mail, tạo file hoặc tiết lộ dữ liệu riêng tư**.

## 29. TOCTOU và thu hồi quyền sau khi URL đã được chia sẻ

Quyền thay đổi theo thời gian: user có thể được mời, bị remove khỏi course, role bị thu hồi, course đổi tenant hoặc approval hết hạn.

```text
t0: An là editor course-42, biết URL.
t1: PDP trả Permit cho PATCH content.
t2: Admin remove An khỏi nhóm editor.
t3: Request đang chạy tiếp tục commit update.
```

Nếu policy yêu cầu quyền còn hợp lệ tại commit, đây là **time-of-check/time-of-use (TOCTOU)**.

### Những cách kiểm soát

- Dùng transaction/row lock, expected version và guard trên resource.
- Tái kiểm tra membership, role, owner/relationship và approval theo consistency contract.
- Nếu quyền nằm ở service khác, dùng revision/lease hoặc cơ chế bảo đảm cam kết thu hồi.
- Không tái dùng Permit cache ngoài TTL hoặc sau graph/policy revision mới.
- Đảm bảo outbox/event chỉ được tạo trong transaction thành công.
- Audit phân biệt PDP Permit lúc `t1` với `Conflict/NotExecuted` ở `t3`.

Một câu `UPDATE ... WHERE tenant_id = ? AND version = ?` **không đủ** nếu role/editor grant bị revoke nhưng query không xét. Hãy kiểm thử đúng thứ tự race bằng barrier/hook thay vì dựa vào `sleep(100)`.

### URL bookmark cũ

Khi An mất quyền nhưng vẫn có bookmark course 42, request lần sau phải bị từ chối theo chính sách hiện hành. **Không có nguyên tắc nào cho phép giữ quyền chỉ vì user từng được biết URL**.

## 30. Ma trận kiểm thử: không cần đoán URL để phát hiện BOLA

Fixture:

```text
tenant A:
  course-42: draft, editor An, viewer Bình
  course-43: approved, publisher Chi, không chia sẻ cho An
  enrollment-19: thuộc course-42, học viên Dũng

tenant B:
  course-99: private, owner Hoa
  enrollment-90: thuộc course-99

principal:
  An: editor course-42 ở tenant A
  Bình: viewer course-42 ở tenant A
  Chi: publisher được phân công course-43 ở tenant A
  Hoa: owner course-99 tenant B
  revokedAn: An sau khi editor relation bị thu hồi
```

### Object/function/tenant tests

| Actor | Request với **ID thật** | Kỳ vọng |
| --- | --- | --- |
| An | GET course-42 | Có thể Permit |
| An | PATCH nội dung course-42 draft | Có thể Permit |
| Bình | PATCH nội dung course-42 | Deny |
| An | GET course-43 private, chưa được share | Deny/404 |
| An | POST publish course-43 | Deny |
| Chi | POST publish course-43 approved | Có thể Permit |
| An | GET course-99 tenant B | Deny/404 |
| Hoa | GET course-99 tenant B | Có thể Permit |
| An | GET enrollment-90 tenant B | Deny/404 |
| Bình | GET điểm riêng enrollment-19 của Dũng | Deny theo field/object policy |
| Anonymous | GET private course UUID | Không tiết lộ nội dung |
| revokedAn | PATCH course-42 dùng bookmark cũ | Deny |
| An | PATCH status=published qua content API | Reject mass assignment |
| An | GET list/search có course tenant B | Không trả object/count sai |
| Worker thiếu delegated grant | Publish course-43 | Không thực thi |
| PIP timeout | GET private course-42 | Không tự cho phép |
| Cache response user khác | GET cùng URL private | Không nhận dữ liệu sai actor |

**Có positive controls**: nếu mọi API đều trả 500, negative tests có thể xanh giả. Phải xác nhận một actor có quyền thật truy cập được; và actor thiếu quyền bị chặn **trên chính resource đang tồn tại**.

## 31. Unit test TypeScript: policy không phụ thuộc độ khó đoán ID

Ví dụ dùng Vitest, khởi tạo input đã được resolver đáng tin xác minh.

```ts
import { describe, it, expect } from "vitest";

const course42: Course = {
  id: "7b4e9a32-68c9-49db-bbea-6a25db2d1371",
  tenantId: "tenant-A",
  ownerId: "owner-other",
  status: "draft",
  visibility: "private",
  approvalValid: false,
  version: 10,
};

const editorCtx: VerifiedCourseContext = {
  actorId: "An",
  tenantId: "tenant-A",
  roles: new Set(["editor"]),
  membershipRevision: 5,
  course: course42,
  relations: new Set(["editor"]),
  assigned: false,
};

describe("opaque URL is not authorization", () => {
  it("permits editor only for allowed action", () => {
    expect(decideCourseAction(editorCtx, "course:update_content")
      .effect).toBe("Permit");
    expect(decideCourseAction(editorCtx, "course:publish")
      .effect).toBe("Deny");
  });

  it("denies unrelated user even when UUID is known", () => {
    const unrelated = {
      ...editorCtx,
      actorId: "Binh",
      roles: new Set<TenantRole>(["viewer"]),
      relations: new Set<"viewer" | "editor">(),
    };
    expect(decideCourseAction(unrelated, "course:read")
      .effect).toBe("Deny");
  });

  it("denies a tenant mismatch", () => {
    const wrongTenant = {
      ...editorCtx,
      tenantId: "tenant-B",
    };
    expect(decideCourseAction(wrongTenant, "course:read")
      .effect).toBe("Deny");
  });

  it("denies update after course stops being draft", () => {
    const published = {
      ...editorCtx,
      course: { ...course42, status: "published" as const },
    };
    expect(decideCourseAction(published, "course:update_content")
      .effect).toBe("Deny");
  });
});
```

Ở đây `course42.id` cố ý là UUID dài. Không ca test nào cần tạo UUID khác hay đoán ID: **quyền đến từ actor/action/resource/context**, không đến từ hình thức ID.

**Lưu ý:** unit test pure PDP chưa chứng minh handler có thực sự gọi PDP, PIP lấy đúng tenant hoặc DB không ghi trước khi bị từ chối.

## 32. Integration test: Deny và no-side-effect cùng một URL

Test API cần chạy qua authentication/authorization thực và kiểm chứng kết quả nghiệp vụ.

```ts
import request from "supertest";
import { expect, it } from "vitest";

// Fixture test server phải tạo session/token qua authn đáng tin.
// Tên các method dưới đây là interface giả định của repository dự án.
it("viewer knowing course UUID cannot update course", async () => {
  const courseId = "7b4e9a32-68c9-49db-bbea-6a25db2d1371";
  const before = await testRepo.course(courseId);
  const beforeEvents = await testOutbox.forResource(courseId);

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/" +
      courseId + "/content")
    .set("Authorization", "Bearer " + tokens.viewerBinh)
    .send({ title: "Nội dung trái quyền" });

  expect([403, 404]).toContain(response.status);
  expect(await testRepo.course(courseId)).toEqual(before);
  expect(await testOutbox.forResource(courseId))
    .toEqual(beforeEvents);
});

it("editor can update allowed field on same UUID", async () => {
  const courseId = "7b4e9a32-68c9-49db-bbea-6a25db2d1371";

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/" +
      courseId + "/content")
    .set("Authorization", "Bearer " + tokens.editorAn)
    .send({ title: "Tiêu đề hợp lệ" });

  expect(response.status).toBe(204);
  expect((await testRepo.course(courseId)).title)
    .toBe("Tiêu đề hợp lệ");
});
```

Reset fixture giữa các test. Với side effect bất đồng bộ, so cả queue/outbox/file/email test sink. **Không tự suy test PASS từ HTTP 403** nếu trạng thái dữ liệu thay đổi.

### Dùng cùng UUID để test mọi role

Một test hiệu quả:

```text
Resource course UUID X đã tồn tại:
  role viewer -> read Permit, update Deny
  role editor -> update draft Permit, publish Deny
  role publisher nhưng unassigned -> publish Deny
  publisher assigned + approved -> publish Permit
  user tenant B -> read/update Deny
  revoked role -> update Deny
```

Điều này kiểm tra policy thay vì mức độ khó đoán ID.

## 33. Kiểm thử capability link, signed URL và cache

Khi sản phẩm **có chức năng chia sẻ bằng link**, cần bộ kiểm thử riêng với semantics bearer capability.

| Ca | Kỳ vọng |
| --- | --- |
| Không có token | Không truy cập dữ liệu riêng tư |
| Token ngẫu nhiên chính xác, active, đúng resource/action | Có thể Permit theo share policy |
| Token sai một ký tự | Deny |
| Token expired | Deny |
| Token revoked | Deny |
| Token của document A dùng cho document B | Deny |
| Token read-only dùng PATCH/DELETE | Deny |
| Token tenant A được dùng để truy cập object tenant B | Deny |
| Token one-time gửi đồng thời hai request | Không vượt giới hạn uses |
| Issuer mất quyền share và policy yêu cầu revoke | Deny |
| Token xuất hiện trong logs | Phải được redact/giới hạn |
| Cache của token A trả response cho token B | Không được |
| Download signed URL method khác GET | Bị chặn theo scope storage |
| Signed URL đã hết hạn | Storage/gateway từ chối theo chính sách |
| Link preview bot gọi GET | Không tự thực hiện mutation trái ý muốn |
| Share token được chuyển tiếp | Hành vi theo bearer policy hoặc authn recipient binding |
| Có `Referrer-Policy` phù hợp | Không rò token sang third party theo test |

### Không dùng URL “đúng” làm bằng chứng actor đã được xác minh

Khi policy sử dụng bearer token mà **không yêu cầu login**, audit có thể chỉ xác định **share grant/token ID và request metadata**, không thể khẳng định chính xác ai là người đã sử dụng link. Nếu sản phẩm cần attribution theo người, phải yêu cầu authentication và bind recipient đúng cách.

## 34. Checklist review và lỗi cần tránh

### Những lỗi thường gặp

1. **“ID là UUID nên không cần permission.”** — Sai: ID có thể lộ hoặc được người khác gửi.
2. **“UI đã ẩn nút Admin.”** — Sai: endpoint vẫn có thể được gọi trực tiếp.
3. **“API yêu cầu đăng nhập.”** — Chưa đủ: cần object/action/tenant scope.
4. **“User có role editor trong tenant.”** — Chưa đủ: object có thể không được giao.
5. **“Path tenant A trùng body tenant A.”** — Chưa đủ: resource thực tế có thể thuộc B.
6. **“GET list an toàn vì ID từng item khó đoán.”** — Sai: list có thể lộ ID và dữ liệu.
7. **“Chỉ có một URL tải file bí mật.”** — Nếu không thiết kế capability, biết link có thể tải dữ liệu.
8. **“Có signed URL thì không cần kiểm soát issuance.”** — Sai: server ký chỉ sau khi authorizes exact file/action.
9. **“403 chứng minh không có lỗi.”** — Sai nếu DB/job/event đã thay đổi trước Deny.
10. **“CORS chặn mọi truy cập trái phép.”** — Sai: CORS là chính sách browser, không phải authorization của API.
11. **“RLS tenant là đủ.”** — Sai nếu cần row/field/business function policy; cấu hình RLS cũng có thể bị mở bởi policy khác.
12. **“Worker nội bộ luôn đáng tin.”** — Sai nếu service account làm thay user không kiểm authorization.
13. **“Token link có thể sống vô thời hạn.”** — Nguy hiểm khi URL là bearer credential.
14. **“Không cần kiểm tra URL đã có trong bookmark.”** — Sai: quyền có thể đã bị thu hồi.
15. **“Unknown PDP result coi như Allow.”** — Sai: fail closed.
16. **“Một middleware bảo vệ đủ mọi route.”** — Sai nếu GraphQL/legacy/RPC bypass domain guard.

### Checklist pull request

- [ ] Mỗi endpoint/action nhạy cảm có canonical action rõ ràng.
- [ ] Authentication principal/workload thực sự được kiểm chứng.
- [ ] PIP tải resource tenant/owner/assignment từ nguồn authoritative.
- [ ] PEP/PDP kiểm tra action + object/tenant/context.
- [ ] Create sử dụng parent/collection scope, không tin tenantId body.
- [ ] List/search/aggregate/export được lọc theo row/field.
- [ ] Mọi route REST v1/v2/GraphQL/RPC/worker có enforcement tương đương.
- [ ] Input DTO không cho mass assignment field đặc quyền.
- [ ] DB transaction giữ lại authorization invariants khi ghi.
- [ ] Error response không tiết lộ dữ liệu ngoài quyền.
- [ ] Cache/CDN/session response không chia sẻ sai principal/tenant.
- [ ] Share/signed URL được phát hành có thẩm quyền, giới hạn scope/TTL/revocation.
- [ ] Audit decision/outcome và actor/action/resource/tenant; không ghi raw secrets.
- [ ] Unit + integration + negative + positive + concurrency tests đã được chạy.

Checklist là mẫu review, không phải chứng cứ hệ thống đã qua kiểm tra. Cần báo cáo đúng test thực sự chạy.

## 35. Bài tập thực hành

Hệ thống học tập đa tenant có:

```text
Tenant A:
  course-42 (UUID X): draft, editor An, viewer Bình
  course-43 (UUID Y): approved, publisher Chi được phân công
  enrollment-19: học viên Dũng, điểm riêng tư

Tenant B:
  course-99 (UUID Z): private, owner Hoa
  report-file-77: export chứa dữ liệu học viên B

Các endpoint:
  GET    /api/tenants/:tenantId/courses/:id
  PATCH  /api/tenants/:tenantId/courses/:id/content
  POST   /api/tenants/:tenantId/courses/:id/publish
  GET    /api/reports/files/:fileId/download
  POST   /api/reports/files/:fileId/share-link
  GET    /share/:token
  GraphQL publishCourse và worker export
```

Thực hiện:

1. **Lập threat model:** chỉ ra ít nhất năm cách user có thể biết đúng URL mà không có quyền.
2. **Viết policy:** RBAC/ABAC/ReBAC/tenant cho `course:read`, `update_content`, `publish`, `report:download`.
3. **Sửa handler lỗi:** thay `courseRepo.findById(req.params.id)` công khai bằng resolver actor/resource/context + PDP/PEP.
4. **Bảo vệ nested resource:** course ID và enrollment ID phải khớp tenant/course thật, tránh BOLA.
5. **Thiết kế query collection:** chỉ trả dòng/field được phép và `totalCount` đúng scope.
6. **Thiết kế write transaction:** tái kiểm tra editor relation, course version/status và tenant khi role bị thu hồi trước commit.
7. **Thiết kế capability link:** token bí mật đủ entropy, issuer permission, document/file scope, TTL, revocation, one-time semantics nếu cần.
8. **Bảo vệ download:** so sánh authenticated download gateway với signed URL và điều kiện sử dụng phù hợp.
9. **Kiểm tra rò rỉ:** Referrer, history, analytics, logs, CDN, ETag và SSR bootstrap payload.
10. **Kiểm thử 12+ ca:** dùng **cùng UUID thật** cho actor đủ/thiếu quyền, cross-tenant, cache, worker, expired link và fault injection.
11. **Thiết kế audit:** actor, action, resource, tenant, permission source, policy version, authorization decision và outcome; tránh log secret.
12. **Trình bày bug report:** một viewer biết URL course-private nhưng GET trả dữ liệu. Nêu expected/observed, root cause, patch và regression test.

### Câu hỏi tự đánh giá

**Tình huống:** Để bảo vệ điểm học viên, nhóm phát triển đổi URL từ `/grades/123` sang `/grades/4dc57c51-38f1-431d-9d59-1a9a22f4fb92`. Backend vẫn chỉ kiểm tra “request có session hợp lệ”, sau đó lấy bản ghi theo ID và trả điểm. Một học viên vô tình nhận được URL của bạn cùng lớp.

**Đáp án:** Đây vẫn là lỗi **BOLA/IDOR**. UUID chỉ giảm khả năng dò ID, không chứng minh người giữ URL được xem điểm. Backend phải xác thực học viên, tải enrollment/grade authoritative, kiểm tra owner/teacher assignment và tenant, field permission, sau đó trả đúng dữ liệu được phép. Nếu user không đủ quyền, Deny/404 và không tiết lộ nội dung; cần regression test dùng **chính URL UUID đã biết** với token của hai học viên khác nhau.

## Ghi nhớ

**URL, UUID, slug hoặc đường dẫn bí mật không thay thế authorization.** Một người biết URL không có nghĩa họ được đọc, sửa, xóa, công bố hoặc tải dữ liệu. Đối với tài nguyên riêng tư, **server** phải kiểm tra **subject–action–resource–context**, role, quan hệ đối tượng, tenant, status và policy hiệu lực ở mọi entry point; frontend ẩn liên kết hay rate limit chỉ là hỗ trợ.

**Bearer capability/signed URL là ngoại lệ có thiết kế**, không phải sự biện hộ cho việc bỏ kiểm tra quyền: token phải là credential được phát hành bởi chủ thể có thẩm quyền, có scope, entropy, TTL, revocation, giới hạn chuyển tiếp và chống rò rỉ. Cần phân biệt rõ **URL định danh** với **URL cấp quyền theo possession**.

Cuối cùng, chỉ có **PEP/PDP/PIP ở server, query/transaction guards, fail closed, audit và kiểm thử cả side effect** mới chứng minh rằng biết chính xác đường dẫn vẫn không thể vượt qua quyền truy cập.
