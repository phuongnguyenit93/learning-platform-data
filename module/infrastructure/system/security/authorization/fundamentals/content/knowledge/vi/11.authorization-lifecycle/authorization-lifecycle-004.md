# Thực thi policy trong vòng đời Authorization

## Mục tiêu học tập

Một chính sách phân quyền có thể được viết đúng, được phê duyệt và đã lưu trong hệ thống nhưng vẫn **không bảo vệ được dữ liệu** nếu API bỏ qua kết quả quyết định, worker sử dụng phiên bản policy khác hoặc truy vấn không áp điều kiện tenant. Trong vòng đời authorization, **thực thi policy** là giai đoạn biến quy tắc đã được quản lý thành những quyết định và hành vi kiểm soát truy cập có thể kiểm chứng trên tất cả đường đi thực tế của yêu cầu.

Bài này nằm trong chương **Authorization lifecycle**, sử dụng mô hình **subject–action–resource–context** để nối các bước: phát hành policy, đưa policy vào hiệu lực, đánh giá, thực thi, ghi nhận, theo dõi và cập nhật khi điều kiện thay đổi. Ví dụ chính xoay quanh nền tảng đào tạo nhiều tenant, nơi giảng viên, người xuất bản, nhân viên học vụ và tài khoản dịch vụ có những phạm vi quyền khác nhau.

Sau bài học, bạn có thể:

1. Mô tả vị trí của bước **thực thi policy** trong vòng đời quản lý quyền.
2. Phân biệt **policy được định nghĩa**, **policy được kích hoạt**, **PDP quyết định** và **PEP thực sự thực thi**.
3. Áp chính sách dựa trên subject, action, resource, context, RBAC/ABAC, quyền cấp đối tượng và tenant.
4. Thiết kế thực thi nhất quán giữa REST API, GraphQL, service, database, worker và file download.
5. Xử lý version, cache, thu hồi quyền, thay đổi đồng thời, lỗi dịch vụ và rollback policy một cách an toàn.
6. Kiểm toán và kiểm thử để chứng minh thao tác bị từ chối **không làm lộ hoặc thay đổi dữ liệu**.

## 1. Thực thi policy nằm ở đâu trong authorization lifecycle?

Một policy không có hiệu lực chỉ vì nó tồn tại trong một tệp cấu hình. Trước khi bảo vệ yêu cầu, nó phải được kiểm tra và đưa vào môi trường thực thi; sau đó hệ thống phải áp nó vào từng hành động liên quan.

```mermaid
flowchart TD
    A[Thiết kế policy theo yêu cầu nghiệp vụ] --> B[Kiểm tra và phê duyệt thay đổi]
    B --> C[Phiên bản hóa và phát hành policy]
    C --> D[Kích hoạt policy tại các PDP]
    D --> E[PEP nhận yêu cầu truy cập]
    E --> F[Xác minh subject và thuộc tính từ PIP]
    F --> G[PDP đánh giá subject-action-resource-context]
    G -->|Permit hợp lệ| H[PEP thực thi đúng phạm vi và nghĩa vụ]
    G -->|Deny hoặc không xác định| I[PEP chặn hành động]
    H --> J[Audit kết quả thực tế]
    I --> J
    J --> K[Giám sát, rà soát và cập nhật policy]
    K --> A
```

Có thể xem vòng đời này theo hai nhịp:

- **Control plane:** định nghĩa, kiểm tra, phê duyệt, phiên bản hóa, phát hành, kích hoạt, thu hồi hoặc rollback policy.
- **Data plane:** nhận request, xác thực, lấy thuộc tính, đánh giá, chặn/cho thực hiện đúng phạm vi và ghi nhận kết quả.

Hai nhịp liên quan nhưng không phải một. Một policy đã được phê duyệt có thể chưa được kích hoạt ở tất cả instance. Một PDP có thể trả đúng `Deny` trong khi một API cũ vẫn thực hiện cập nhật do không có PEP. **Thực thi policy thành công đòi hỏi cả chính sách đúng lẫn cơ chế áp dụng đúng.**

### Phân biệt ba trạng thái dễ nhầm

| Trạng thái | Ý nghĩa | Chưa đủ để kết luận điều gì? |
| --- | --- | --- |
| **Policy đã được viết** | Có quy tắc định nghĩa role, action, tài nguyên và điều kiện | Chưa chắc quy tắc đã được phê duyệt hoặc triển khai |
| **Policy đã kích hoạt** | PDP có thể đánh giá theo phiên bản policy được chọn | Chưa chắc mọi endpoint đã gọi PDP hoặc áp kết quả |
| **Policy đã được thực thi** | PEP áp quyết định lên thao tác thật, đúng resource và phạm vi | Vẫn cần chứng minh bằng kiểm thử, audit và giám sát |

Một yêu cầu có thể được từ chối ở bước đánh giá nhưng cập nhật dữ liệu vẫn xảy ra do lỗi controller; khi đó **policy được đánh giá đúng nhưng thực thi sai**.

## 2. Dữ liệu đầu vào của một quyết định phải rõ ràng

Mô hình nền tảng:

```text
authorize(subject, action, resource, context) -> decision
```

Ví dụ: người dùng An yêu cầu xuất bản khóa học `course-42`.

| Thành phần | Giá trị ví dụ | Nguồn thông tin tin cậy |
| --- | --- | --- |
| **Subject** | An, principal `u-17`, role `publisher` trong tenant A | Session/token đã xác thực và membership tại backend |
| **Action** | `course:publish` | Handler/service server xác định theo nghiệp vụ |
| **Resource** | `course-42` thuộc tenant A, trạng thái `approved` | Repository/dữ liệu trạng thái tại server |
| **Context** | Tenant đang thao tác, thời điểm, MFA/phê duyệt nếu policy yêu cầu | Context đã xác minh và dịch vụ liên quan |
| **Decision** | `Permit` nếu mọi điều kiện chính sách phù hợp | PDP trả kết quả; PEP thực thi |

Một policy ví dụ:

```text
Permit course:publish khi:
  subject đã xác thực
  AND subject có role publisher trong tenant của course
  AND course.tenantId == trustedActiveTenantId
  AND course.status == approved
  AND approval của course còn hiệu lực theo quy trình
Ngược lại: Deny
```

Nếu An có role `publisher` trong tenant A nhưng khóa học thuộc tenant B, kết quả là `Deny`. Nếu khóa học thuộc A nhưng chưa được duyệt, cũng `Deny`. **Role là một thuộc tính cần thiết của chính sách, không phải giấy phép bỏ qua đối tượng và ngữ cảnh.**

### Client không quyết định các thuộc tính dùng để cấp quyền

Client có thể gửi ID khóa học và nội dung thao tác, nhưng không thể tự chứng nhận:

- `role="publisher"` hay `isAdmin=true`.
- `tenantId` là tenant mà user được phép quản lý.
- `course.status="approved"`.
- `ownerId` hoặc `approvalVerified=true`.
- Tên action ít đặc quyền hơn để tránh kiểm tra, ví dụ gửi `course:read` cho endpoint xuất bản.

Server phải **chuẩn hóa action** theo luồng nghiệp vụ, lấy membership/role và trạng thái resource từ nguồn tin cậy. Input do client gửi cần xác thực cú pháp, phạm vi và quan hệ với dữ liệu backend.

## 3. Bốn thành phần PEP, PDP, PAP và PIP trong quá trình thực thi

| Thành phần | Nhiệm vụ trong vòng đời | Ví dụ |
| --- | --- | --- |
| **PAP — Policy Administration Point** | Tạo, duyệt, sửa, version và phát hành policy | Quản lý danh mục permission và quy tắc xuất bản |
| **PIP — Policy Information Point** | Cung cấp thuộc tính đã được xác minh | Role trong tenant, khóa học, owner, status, approval |
| **PDP — Policy Decision Point** | Đánh giá policy đang có hiệu lực để quyết định | Hàm `canPublishCourse` hoặc policy engine |
| **PEP — Policy Enforcement Point** | Chặn hoặc cho thao tác thực tế tiếp tục; áp các giới hạn cần thiết | Controller, domain service, worker, database guard |

Sơ đồ ở mức yêu cầu:

```mermaid
sequenceDiagram
    participant U as Client
    participant PEP as API/PEP
    participant PIP as Attribute Source/PIP
    participant PDP as PDP
    participant DB as Database
    U->>PEP: POST /courses/42/publish
    PEP->>PEP: Xác thực principal, xác định action
    PEP->>PIP: Lấy course, membership, approval
    PIP-->>PEP: Dữ liệu đã xác minh
    PEP->>PDP: subject/action/resource/context
    PDP-->>PEP: Permit hoặc Deny
    alt Permit hợp lệ
        PEP->>DB: Publish với tenant/status/version guard
        DB-->>PEP: Kết quả cập nhật
        PEP-->>U: Thành công hoặc xung đột
    else Deny/không thể xác minh
        PEP-->>U: Từ chối hoặc lỗi dịch vụ
    end
```

Trong một ứng dụng nhỏ, các trách nhiệm này có thể nằm trong cùng service và dùng hàm trực tiếp. Trong một tổ chức lớn, PAP/PDP/PIP có thể tách thành dịch vụ riêng. **Việc tách service không tự bảo đảm an toàn**: câu hỏi cốt lõi là mọi đường truy cập có đi qua một PEP có hiệu lực hay không.

## 4. Từ policy được phê duyệt đến policy có hiệu lực

Trước khi đánh giá request, hệ thống cần biết **phiên bản policy nào đang có hiệu lực** cho môi trường, tenant và loại tài nguyên.

Một bản ghi phát hành có thể gồm:

```yaml
policyId: course-publication
version: v12
scope: tenant
status: active
effectiveFrom: "2026-11-28T00:00:00Z"
actions:
  - course:publish
  - course:unpublish
owner: security-team
```

Đây là **mô hình metadata minh họa**, không phải định dạng bắt buộc của policy engine. Việc triển khai thực tế có thể dùng Git, kho policy, cơ sở dữ liệu, signed bundle hoặc control plane chuyên dụng.

Một quy trình phát hành an toàn nên bao gồm:

1. **Kiểm tra cấu trúc:** action, loại resource và thuộc tính tham chiếu có hợp lệ không; không chấp nhận policy viết sai mà âm thầm mở quyền.
2. **Kiểm thử hồi quy:** thử cả yêu cầu được phép và bị từ chối, đặc biệt trường hợp khác tenant hoặc role thấp.
3. **Rà soát và phê duyệt:** thay đổi có tác động lớn cần người có trách nhiệm phê duyệt; tránh tự sửa policy để cấp quyền cho chính mình.
4. **Đóng gói/phiên bản hóa:** mỗi quyết định có thể gắn được với policy version.
5. **Phân phối và kích hoạt:** bảo đảm các PDP/instance áp đúng phiên bản theo kế hoạch rollout.
6. **Giám sát và rollback:** phát hiện tăng đột biến `Permit`/`Deny`, sai khác giữa phiên bản hoặc lỗi runtime; chỉ rollback về phiên bản **đã được xác minh và được phép**.

Không nên cho phép một policy chưa được kiểm tra đi thẳng vào production chỉ vì pipeline triển khai thành công về mặt kỹ thuật.

### Cẩn trọng với nhiều phiên bản chạy đồng thời

Khi rollout theo đợt, một API có thể gặp PDP dùng `v12`, API khác dùng `v11`. Với thay đổi nhạy cảm (ví dụ thu hồi khả năng cấp role admin), điều này có thể khiến người dùng bị từ chối ở một nơi nhưng được phép ở nơi khác.

Tùy hệ thống, có thể dùng **version pinning**, rollout đồng bộ, policy revision trong quyết định hoặc cơ chế bảo đảm tính nhất quán cho thao tác đặc quyền. Điều cần xác định là **thời điểm policy mới bắt buộc có hiệu lực** và cách xử lý instance chưa nhận được bản cập nhật; không được coi sai lệch version là một lý do mở quyền.

## 5. Luồng xử lý bắt buộc tại server

Một PEP triển khai đúng nên thực hiện theo thứ tự:

1. **Xác thực subject:** từ session hoặc credential hợp lệ tạo principal. Với endpoint công khai, tạo `anonymous subject` tường minh nếu chính sách cho phép.
2. **Gắn action nghiệp vụ:** handler hoặc service xác định `course:publish`, `document:read`, `membership:assign_role`..., không dựa vào `action` client khai báo để giảm kiểm tra.
3. **Xác minh tenant/context:** chọn tenant qua định tuyến và membership tin cậy; không tin header/body như chứng cứ thuộc tenant.
4. **Tải resource:** lấy bản ghi hoặc virtual resource, trạng thái, owner, classification và dữ liệu phê duyệt phù hợp.
5. **Đánh giá policy:** gửi đầu vào đầy đủ đến PDP; lấy quyết định cho đúng yêu cầu và phiên bản hiệu lực.
6. **Chặn khi không Permit:** `Deny`, không có policy phù hợp, thuộc tính thiếu hoặc PDP lỗi không được tự chuyển thành `Permit`.
7. **Áp điều kiện thực thi:** lọc hàng/cột, kiểm tra giới hạn nghiệp vụ, nghĩa vụ audit/approval và guard tại lúc ghi.
8. **Thực hiện và ghi nhận kết quả:** phân biệt quyết định cấp quyền với kết quả transaction, job hoặc file tải.

Một quy tắc ngắn cho PEP:

```text
Chỉ tiếp tục khi:
  decision.effect == Permit
  AND decision áp dụng cho đúng subject/action/resource/context
  AND scope/obligations bắt buộc có thể được thi hành
  AND thao tác thực tế vẫn thỏa bất biến nghiệp vụ
Ngược lại: không thực thi hành động có bảo vệ
```

Đặc biệt, **xác thực thành công không đồng nghĩa authorization thành công**. Truy cập đã đăng nhập phải tiếp tục đi qua chính sách ở đúng resource.

## 6. Ngữ nghĩa quyết định: không phải chỉ có true/false

Một PDP có thể trả `Permit`, `Deny` hoặc các kết quả mở rộng theo engine.

| Kết quả | Diễn giải | PEP nên làm gì? |
| --- | --- | --- |
| `Permit` | Chính sách cho phép trong phạm vi đang xét | Thực thi đúng scope và nghĩa vụ, nếu còn thỏa điều kiện ghi |
| `Deny` | Chính sách xác định hành động không được phép | Chặn, không tạo side effect |
| `NotApplicable` | Không có policy phù hợp | Không mặc định mở quyền; xử lý theo tổ hợp/mặc định từ chối |
| `Indeterminate` | Không thể đánh giá chắc chắn | Không thực hiện hành động khi chưa có Permit hợp lệ |
| Timeout/định dạng sai | Không có quyết định đáng tin cậy | Fail closed, trả lỗi dịch vụ phù hợp |

**Không viết** `if (decision !== "Deny") allow`. Với cách kiểm tra đó, `undefined`, `NotApplicable` hoặc lỗi kết nối có thể bị hiểu nhầm là cho phép.

Nếu PDP trả các **obligations** (nghĩa vụ) hoặc **constraints** (giới hạn), ví dụ phải ghi audit, chỉ xem một số cột, giới hạn phạm vi tenant, PEP cần thực thi chúng. Nếu không thể thực thi một nghĩa vụ bắt buộc, **không được bỏ qua rồi tiếp tục**.

### Phân biệt kết quả bảo mật và HTTP status

- Thiếu hoặc sai credential ở endpoint bắt buộc xác thực: thường `401`.
- Đã xác thực nhưng thiếu quyền: thường `403`.
- Đối tượng khác tenant hoặc cần che giấu sự tồn tại: có thể dùng `404`.
- PDP/PIP tạm không khả dụng: có thể dùng `503` hoặc lỗi hệ thống thích hợp.
- Resource thay đổi khiến thao tác ghi không còn hợp lệ: có thể trả `409` hoặc từ chối phù hợp nguyên nhân.

**Fail closed là yêu cầu không được thực hiện truy cập trái quyền**, không có nghĩa tất cả lỗi đều phải trả `403`.

## 7. Ví dụ TypeScript: thực thi policy xuất bản khóa học

Giả sử quy tắc nghiệp vụ:

- `publisher` chỉ được xuất bản khóa học thuộc **tenant nơi họ có membership hợp lệ**.
- Khóa học phải có trạng thái `approved` và phê duyệt còn hiệu lực.
- Không thể dùng quyền `course:update` để lách bước xuất bản.
- Server cần giữ điều kiện tenant/status/version khi ghi; các event chỉ phát sau khi transaction hợp lệ được commit.

### 7.1. Định nghĩa đầu vào đáng tin cậy và PDP

```ts
type Subject = {
  kind: "authenticated";
  userId: string;
  tenantId: string;           // Tenant context đã xác minh.
  roles: ReadonlySet<"viewer" | "editor" | "publisher">;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;     // Lấy từ trạng thái phê duyệt tin cậy.
  version: number;
};

type Action = "course:read" | "course:update" | "course:publish";
type Decision = { effect: "Permit" } | { effect: "Deny" };

// Hàm PDP minh họa: chỉ quyết định, không thay đổi dữ liệu.
function decide(
  subject: Subject,
  action: Action,
  resource: Course,
): Decision {
  if (subject.tenantId !== resource.tenantId) {
    return { effect: "Deny" };
  }

  if (action === "course:publish") {
    const allowed =
      subject.roles.has("publisher") &&
      resource.status === "approved" &&
      resource.approvalValid;

    return { effect: allowed ? "Permit" : "Deny" };
  }

  // Các action khác cần policy riêng, không mặc định Allow.
  return { effect: "Deny" };
}
```

Hàm trên là mẫu đơn giản nhằm minh họa phân biệt **role** và **điều kiện resource**. Nếu cần kiểm soát phòng ban, người phê duyệt khác người xuất bản hoặc step-up MFA, policy phải bổ sung các thuộc tính và điều kiện tương ứng. Việc đưa `approvalValid` vào resource không có nghĩa được tin dữ liệu do client tự khai.

### 7.2. PEP tại handler xuất bản

```ts
// RequestContext, ResponseContext, repository và audit
// là giao diện giả định, cần hiện thực trong ứng dụng thật.
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId: string = req.trustedTenantContext.tenantId;

  const course = await courseRepository.findInTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  const decision = decide(subject, "course:publish", course);

  // PEP: hành động không được chạy nếu không có Permit.
  if (decision.effect !== "Permit") {
    await auditAuthorization({
      actorId: subject.userId,
      action: "course:publish",
      tenantId,
      resourceId: course.id,
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Transaction/service PHẢI kiểm tra lại membership hiện hành,
  // vai trò publisher, tenant, approval, status và version
  // trong cơ chế nhất quán với thao tác ghi.
  const result = await courseRepository.publishWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    requiredAction: "course:publish",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  await auditAuthorization({
    actorId: subject.userId,
    action: "course:publish",
    tenantId,
    resourceId: course.id,
    decision: "Permit",
    execution: "Applied",
  });
  return res.sendStatus(204);
}
```

**Hợp đồng quan trọng:** `publishWithGuards` phải thực sự tái kiểm tra các điều kiện đã nêu **tại điểm ghi**. Tên hàm hoặc tham số `requiredAction` không tự tạo ràng buộc bảo mật. Hệ thống thực tế có thể dùng transaction, row-level security, optimistic locking và transactional outbox để cập nhật trạng thái cùng ghi sự kiện phát hành đáng tin cậy.

Ngoài ra, `auditAuthorization` minh họa ghi nhận sự kiện sau xử lý; nếu policy buộc audit **bắt buộc và không được mất**, cần thiết kế audit/outbox bền vững gắn với giao dịch, thay vì chỉ gọi một hàm log bất đồng bộ rồi bỏ qua lỗi.

### 7.3. Chính sách phải được kiểm tra ở điểm ghi

Tình huống:

```text
t0: An còn là publisher và course-42 có status=approved
t1: PDP trả Permit
t2: Role publisher của An bị thu hồi hoặc approval bị hủy
t3: Handler vẫn cập nhật status=published
```

Nếu thiếu guard, một quyết định cũ cho phép thao tác ngoài chính sách hiện hành. Đây là lỗi **time-of-check/time-of-use (TOCTOU)**.

Ví dụ SQL chỉ thể hiện một phần điều kiện tài nguyên:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

Câu SQL **chưa tự xác minh role, membership hoặc approval**. Các điều kiện đó phải được thực thi nhất quán với transaction/ủy quyền. Nếu một chính sách yêu cầu quyền bị thu hồi có hiệu lực tức thì, hệ thống phải xác định cách đồng bộ thay đổi grant với những transaction đang chạy.

## 8. Policy cho collection và dữ liệu nhiều tenant

Đối với truy cập từng đối tượng, PDP có thể đánh giá `document:read` trên `doc-42`. Với danh sách hoặc tìm kiếm, lời gọi `document:list` không tự cho phép đọc **mọi** bản ghi trong collection.

Giả sử thành viên tenant A chỉ được xem tài liệu tenant A có trạng thái đã công bố hoặc tài liệu bản nháp do họ sở hữu.

```sql
SELECT id, title, status
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND (
    status = 'published'
    OR (status = 'draft' AND owner_id = :authenticated_user_id)
  )
ORDER BY id
LIMIT :page_size;
```

Bộ lọc là ví dụ minh họa; ứng dụng thật có thể cần ACL, nhóm chia sẻ, classification và quyền ở mức trường. Nếu policy đánh giá quyền của user nhưng repository trả dữ liệu tenant B vì thiếu `WHERE tenant_id`, thì **việc thực thi policy vẫn thất bại** dù PDP đã quyết định đúng.

PEP phải bảo đảm:

- **Row scope:** từng hàng thỏa tenant, owner, nhóm hoặc quy tắc được phép.
- **Field scope:** không trả email, ghi chú riêng, secret hoặc trường không được cho đọc.
- **Pagination và count:** thông tin tổng số, tìm kiếm, autocomplete không làm lộ dữ liệu bị cấm.
- **Export:** quyền `list/read` không mặc nhiên cho quyền `export_all`; dữ liệu tạo file cũng phải lọc đúng scope.
- **Tenant context:** giá trị dùng để lọc phải đến từ lựa chọn tenant được backend xác minh, không chỉ từ header/body.
- **Điểm thực thi phụ:** GraphQL, streaming, tải tệp và job nền không được bỏ qua bộ lọc.

### Virtual resource: cấp quyền trước khi đối tượng tồn tại

Với thao tác `course:create`, chưa có khóa học mới để kiểm tra owner. Policy có thể đánh giá trên **collection/parent**:

```text
authorize(
  subject = giảng viên thuộc tenant A,
  action = course:create,
  resource = course_collection(tenant=A, department=dept-3),
  context = { requestedVisibility: "private" }
)
```

Server xác minh parent thuộc tenant A và actor được phép tạo trong đó. Sau khi tạo mới, gán `ownerId`/`tenantId` từ dữ liệu đã xác minh và kiểm soát các action tiếp theo riêng. **Quyền tạo không tự cấp quyền xuất bản, xóa hoặc chia sẻ** đối tượng vừa tạo.

## 9. Thực thi policy nhất quán qua nhiều đường vào

Một hệ thống có thể cung cấp cùng chức năng qua nhiều giao diện:

| Đường thực thi | Ví dụ | Điểm kiểm soát cần có |
| --- | --- | --- |
| REST API | `POST /courses/{id}/publish` | Handler/service xác định `course:publish` trên đúng khóa học |
| GraphQL | Mutation `publishCourse` | Resolver hoặc domain service không bỏ qua policy |
| WebSocket | Lệnh cập nhật tài liệu khi phiên đang mở | Kiểm tra action/resource cho message nhạy cảm, không chỉ lúc kết nối |
| Job nền | Tự động xuất báo cáo theo yêu cầu người dùng | Kiểm tra actor/ủy nhiệm, action, tenant, dataset trước khi chạy |
| CLI nội bộ | Công cụ hỗ trợ vận hành | Xác thực người hoặc service thực thi, phân quyền action riêng |
| Download gateway | Tải file báo cáo `export-123` | Kiểm tra `report:download`, owner/tenant hoặc capability hợp lệ |
| Database | Query/UPDATE theo tenant | Guard row/column, transaction/RLS khi phù hợp |

**Không nên xem mạng nội bộ là ranh giới tin cậy đủ để bỏ authorization.** Service account được xác thực bằng workload identity vẫn cần permission phù hợp, đặc biệt nếu đang hành động thay người dùng.

### Job bất đồng bộ cần chính sách khi thực thi

Giả sử lúc 9 giờ người dùng được quyền tạo báo cáo, lúc 9 giờ 05 role bị thu hồi và lúc 9 giờ 10 worker mới chạy. Hệ thống cần quy định:

1. **Đánh giá lại khi chạy:** worker kiểm tra quyền hiện hành của actor, tenant và dataset.
2. **Ủy nhiệm có thời hạn:** nếu nghiệp vụ cho phép tác vụ tiếp tục, sử dụng authorization lease/capability với scope, TTL và tính toàn vẹn rõ ràng.
3. **Thu hồi/hủy:** khi cần dừng ngay, hủy job chưa chạy hoặc chặn đường nhận kết quả.
4. **Kiểm soát dữ liệu:** dù dùng service account quyền rộng, worker chỉ truy vấn những hàng/cột được ủy quyền.
5. **Tải kết quả:** file được sinh ra là một resource riêng và cần chính sách download độc lập.

Một trường `isAuthorized: true` trong queue message không đủ để chứng minh quyết định còn hợp lệ, cũng không bảo đảm message không bị giả mạo. Đây là nguy cơ **confused deputy** khi dịch vụ mạnh bị người dùng quyền yếu lợi dụng.

## 10. Vòng đời cập nhật policy: cache, rollout, rollback và thu hồi quyền

Policy không cố định. Role có thể được gỡ, tài liệu có thể đổi owner, khóa học có thể chuyển trạng thái hoặc policy được phát hành phiên bản mới. Những thay đổi đó phải đến được PEP/PDP theo cam kết hiệu lực của hệ thống.

### 10.1. Cache quyết định phải theo đúng ngữ cảnh

Một quyết định:

```text
Permit(u-17, course:publish, course-42, tenant-A, policy-v12)
```

không được dùng để xuất bản khóa học khác hoặc tại tenant B. Cache cần tính đến những thuộc tính ảnh hưởng kết quả, chẳng hạn subject, action, resource, tenant, policy version, role/membership version, status, approval và thời gian.

Có thể dùng TTL ngắn, invalidation theo event, token introspection hoặc xác minh membership tại thời điểm thao tác nhạy cảm. Nếu cache hết hạn mà PDP không khả dụng, không được mặc định dùng `Permit` cũ vô thời hạn.

### 10.2. Thay policy phải xét tác động tới grant hiện hành

Khi gỡ `course:publish` khỏi role `editor`, những subject đang giữ role đó cần bị từ chối theo thời điểm hiệu lực đã định. Nếu instance A dùng policy mới nhưng instance B vẫn dùng bản cũ, trạng thái authorization có thể mâu thuẫn.

Với thay đổi nhạy cảm, nên có kế hoạch **kích hoạt nhất quán, phát tán/invalidation và kiểm tra phiên bản thực thi**; đồng thời định nghĩa cách xử lý instance không thể cập nhật.

### 10.3. Rollback chỉ về policy hợp lệ

Khi bản mới có lỗi cấu hình, rollback có thể khôi phục tính sẵn sàng. Tuy nhiên, rollback về bản cũ **không được tái mở một quyền đã bị thu hồi vì sự cố bảo mật** mà không có đánh giá rủi ro. Cần kiểm tra khác biệt policy, các quyết định đặc quyền và điều kiện khôi phục.

Một bản fallback đã ký/xác minh, có hiệu lực được quy định và được đánh giá bình thường khác với việc “PDP lỗi thì cho mọi request đi qua”.

### 10.4. Quyền hết hạn và thu hồi grant

Thu hồi một grant trực tiếp có thể chưa đủ nếu người dùng còn quyền qua group, role hoặc quan hệ khác. Hệ thống cần tính **quyền hiệu lực từ toàn bộ nguồn**. Khi quyền thay đổi, các session, token, cached decisions, worker và signed URL cũng phải tuân theo cơ chế hiệu lực đã thiết kế.

**Một policy đã cập nhật trên PAP chưa có nghĩa quyền đã bị chặn tại mọi PEP.** Cần đo và kiểm thử từ lúc thay đổi ở nguồn đến lúc các đường truy cập thật đều phản ánh nó.

## 11. Xử lý lỗi: fail closed nhưng có thể vận hành

Một vòng đời thực thi an toàn cần xác định điều gì xảy ra khi:

- Không xác thực được token hoặc session.
- Không tải được thuộc tính tenant/owner từ PIP.
- PDP timeout hoặc trả quyết định không đúng schema.
- Policy mới không parse được hoặc rollout chưa hoàn tất.
- Không thể áp bộ lọc hàng/cột bắt buộc.
- Guard database thất bại do resource/role thay đổi.
- Audit bắt buộc không thể ghi theo cơ chế yêu cầu.

Nguyên tắc: **không cấp quyền khi không có một `Permit` hợp lệ và không thể bảo đảm phạm vi thực thi**. Điều này có thể đồng nghĩa từ chối và trả `503` khi PDP đang lỗi, chứ không nhất thiết quy kết user thiếu quyền.

Một cách viết nguy hiểm:

```ts
// Sai: coi lỗi authorization là được phép.
const allowed = await authorize(request).catch(() => true);
if (allowed) {
  await courseRepository.publish(courseId);
}
```

Một cách xử lý đơn giản, an toàn hơn:

```ts
let decision: Decision;
try {
  decision = await policyClient.evaluate(authzRequest);
} catch {
  return res.sendStatus(503); // Không thực thi hành động.
}

if (!decision || decision.effect !== "Permit") {
  return res.sendStatus(403); // Cần phân biệt NotApplicable/lỗi theo contract.
}

// Chỉ tiếp tục nếu còn thực thi được các ràng buộc bắt buộc.
return performAuthorizedOperation();
```

Đây là ví dụ logic; các interface và hàm cần triển khai phù hợp ứng dụng. Không nên cho một exception sau khi đã gây side effect trở thành lý do bỏ qua audit hoặc coi transaction thành công. Mọi thay đổi quan trọng nên được thực hiện trong cơ chế giao dịch đáng tin cậy.

## 12. Kiểm toán: chính sách nào cho phép và chuyện gì thực sự xảy ra?

Một audit record hữu ích phân biệt **quyết định** với **kết quả thực thi**:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "policyId": "course-publication",
  "policyVersion": "v12",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "COURSE_VERSION_CHANGED",
  "traceId": "req-abc123"
}
```

Dữ liệu là ví dụ minh họa. Nếu PDP cho phép nhưng transaction không cập nhật được vì trạng thái đã thay đổi, log phải ghi **Permit + Conflict**, không được ghi như thao tác đã xuất bản thành công.

Một bản ghi đủ ngữ cảnh có thể hỗ trợ:

- Xác định policy version nào gây tăng số lượng `Deny` hoặc mở quyền bất thường.
- Phân biệt lỗi do PDP/PIP/PEP và lỗi nghiệp vụ.
- Điều tra hành vi truy cập chéo tenant hoặc cố cấp quyền vượt thẩm quyền.
- Theo dõi độ trễ từ lúc policy/grant thay đổi đến lúc PEP phản ánh.
- Liên kết quyết định, database transaction, outbox event và job qua `traceId`.

Không nên log mật khẩu, access token, secret, thông tin riêng tư không cần thiết hoặc toàn bộ dữ liệu nhạy cảm được truy vấn. Audit phải có quyền đọc giới hạn, tính toàn vẹn và thời hạn lưu phù hợp.

### Những dấu hiệu cần giám sát

| Dấu hiệu | Điều cần kiểm tra |
| --- | --- |
| Tăng đột biến số `Permit` sau rollout | Policy mới có mở rộng quyền ngoài ý muốn không? |
| Tăng `Deny` hàng loạt | Policy bị thiếu role/thuộc tính hay chưa phân phối đúng? |
| PDP timeout hoặc `Indeterminate` | PIP, policy engine, lỗi network/schema |
| Quyết định khác nhau giữa instance | Policy version hoặc cache không đồng nhất |
| Có thay đổi dữ liệu sau `Deny` | PEP/transaction guard có bị bỏ qua? |
| Có báo cáo chứa nhiều tenant | Query scope hoặc worker bị lỗi enforcement |
| Role đã thu hồi nhưng request vẫn `Permit` | Token/cache/nguồn grant hoặc độ trễ hiệu lực |

Audit không thay thế việc chặn; một hệ thống chỉ báo “đã phát hiện cập nhật trái phép” sau khi commit vẫn chưa thực thi policy đúng.

## 13. Kiểm thử thực thi policy ở nhiều tầng

Kiểm thử phải bao gồm **đầu vào quyết định, đường thực thi và kết quả dữ liệu**.

### 13.1. Ma trận quyết định

Theo chính sách `course:publish`:

| Subject | Action | Resource/context | Kỳ vọng |
| --- | --- | --- | --- |
| Publisher tenant A | `course:publish` | Course A, `approved`, approval còn hiệu lực | `Permit` |
| Editor tenant A | `course:publish` | Course A, `approved` | `Deny` |
| Publisher tenant A | `course:publish` | Course B, `approved` | `Deny` |
| Publisher tenant A | `course:publish` | Course A, `draft` | `Deny` |
| Publisher tenant A | `course:publish` | Course A, approval bị hủy | `Deny` |
| Anonymous | `course:publish` | Bất kỳ course nào | Không được thực thi |
| Publisher vừa bị thu hồi role | `course:publish` | Course A | `Deny` theo thời điểm hiệu lực |
| Publisher tenant A | Action chưa khai báo | Course A | Từ chối mặc định |

### 13.2. Unit test cho policy (PDP)

Với hàm `decide` hoặc policy engine, kiểm tra đầy đủ các tổ hợp role, tenant, trạng thái, owner/phê duyệt, action và thuộc tính thiếu. Nếu dùng policy có version, chạy cùng một bộ ca với từng bản chuẩn bị phát hành để phát hiện thay đổi hành vi ngoài ý muốn.

Nên kiểm thử cả `NotApplicable`, `Indeterminate` và lỗi thuộc tính. Nếu có cơ chế policy combining, kiểm thử thứ tự ưu tiên giữa `Permit` và `Deny`.

### 13.3. Integration test cho PEP và database

Gửi yêu cầu thực qua API và kiểm tra **database, event, job, file, response** sau đó. Không chỉ assert HTTP status.

```text
Given: An là editor tenant A, course-42 đã approved
When:  An POST /courses/course-42/publish
Then:  API từ chối vì thiếu action course:publish
And:   course-42 không chuyển sang published
And:   không phát sự kiện CoursePublished

Given: An là publisher tenant A, course-99 thuộc tenant B
When:  An thay ID thành course-99 và gọi publish
Then:  API từ chối hoặc che giấu resource
And:   dữ liệu tenant B không thay đổi

Given: An là publisher tenant A, course-42 đã approved
When:  approval bị hủy trước lúc transaction ghi
Then:  guard không cho cập nhật
And:   không có sự kiện xuất bản thành công

Given: PDP không thể trả quyết định đáng tin
When:  An gọi API publish
Then:  API lỗi an toàn (ví dụ 503)
And:   không cập nhật database hoặc enqueue job
```

### 13.4. Kiểm thử rollout, cache và concurrency

Bên cạnh unit/integration thông thường, cần thử:

1. **Policy cũ và mới chạy đồng thời:** instance nào còn quyền đã bị rút? Hệ thống có đúng cam kết hiệu lực không?
2. **Cache stale:** role bị gỡ, owner thay đổi hoặc tài liệu đổi trạng thái; cached `Permit` có bị dùng lại sai không?
3. **Race condition:** approval/role bị thu hồi giữa lúc PDP cho phép và transaction ghi.
4. **PIP/PDP fault injection:** timeout, schema sai, lỗi mạng và policy thiếu; không được mở quyền.
5. **Đường phụ:** GraphQL, WebSocket, batch API, CLI, worker và download endpoint áp đúng action.
6. **Tenant leakage:** truy vấn list, count, search, dashboard và export không chứa hàng/cột ngoài phạm vi.
7. **Obligation failure:** nếu policy yêu cầu audit hoặc giới hạn field mà PEP không thực hiện được thì phải dừng theo contract.
8. **Rollback:** quay về policy đã duyệt mà không vô tình tái mở quyền đã thu hồi vì lý do bảo mật.

**Điều kiện thành công:** với các ca từ chối hoặc lỗi authorization, không có dữ liệu bị tiết lộ và không có thao tác trái phép tạo tác dụng phụ.

## 14. Quy trình vận hành để đưa policy vào thực tế

Có thể dùng checklist ngắn cho mỗi tính năng cần phân quyền:

| Bước | Câu hỏi kiểm chứng | Bằng chứng mong đợi |
| --- | --- | --- |
| 1. Định nghĩa action | Hành động là nghiệp vụ gì, mức nhạy cảm ra sao? | Danh mục action rõ nghĩa |
| 2. Xác định resource | ID, tenant, owner, status, classification lấy ở đâu? | Schema và PIP tin cậy |
| 3. Viết policy | RBAC/ABAC, object, context và mặc định từ chối đã rõ chưa? | Policy có test ca cho phép/từ chối |
| 4. Phê duyệt | Thay đổi đã được review đúng trách nhiệm chưa? | Version và phê duyệt |
| 5. Kích hoạt | Các PDP/instance dùng phiên bản nào? | Trạng thái rollout và kiểm tra version |
| 6. Đặt PEP | Mọi đường vào tới thao tác có bắt buộc kiểm tra không? | Danh sách endpoint/service/worker bảo vệ |
| 7. Giữ scope | Query, payload, transaction có giữ tenant/object/field không? | Code guard và integration tests |
| 8. Ghi nhận | Có phân biệt quyết định với kết quả cập nhật không? | Audit/trace an toàn |
| 9. Thu hồi/rollback | Khi role/policy đổi có hiệu lực ở đâu, sau bao lâu? | Quy trình invalidation/rollback |
| 10. Kiểm thử lỗi | PDP/PIP timeout, cache stale, race condition có bị chặn không? | Fault-injection tests |

Checklist không yêu cầu tách tất cả thành microservice. Nó chỉ yêu cầu hệ thống **có thể chứng minh** đường từ policy được phê duyệt đến hành động thực tế không bị đứt đoạn.

## 15. Bài tập thực hành

Một nền tảng đào tạo nhiều tenant có chức năng:

- `course:publish`: người xuất bản công bố khóa học đã được phê duyệt.
- `membership:assign_role`: tenant admin chỉ được gán role `viewer` hoặc `editor` trong tenant mình quản trị.
- `report:export`: analyst xuất thống kê ghi danh của tenant và dataset được cấp.
- `report:download`: tải file đã sinh theo owner/tenant hoặc quyền chia sẻ hợp lệ.

Hãy thiết kế:

1. **Policy:** viết bảng subject–action–resource–context cho bốn action, kèm RBAC, ABAC, tenant và điều kiện phê duyệt hoặc thời gian.
2. **Vòng đời:** mô tả các bước từ thay đổi policy mới đến lúc PDP ở production kích hoạt. Ai phê duyệt, bản nào active và cách biết rollout đã xong?
3. **Enforcement:** xác định PEP ở API, service, worker, database và download. Cách nào ngăn admin tenant A cấp role cho người tenant B?
4. **Nhất quán:** nếu analyst bị thu hồi quyền sau khi enqueue job, chọn cơ chế đánh giá lại, lease có hạn hoặc hủy job; giải thích vì sao scope dữ liệu vẫn không bị vượt.
5. **Kiểm thử:** viết ít nhất tám test cho thiếu role, sai tenant, sai trạng thái, role mới quá cao, export chéo tenant, download file của người khác, PDP timeout và cache stale.
6. **Audit:** tạo record thể hiện policy version, quyết định `Permit/Deny` và kết quả thực tế của thao tác; nêu ít nhất hai chỉ số cần theo dõi trong rollout.

**Tự đánh giá:** PDP dùng policy mới từ chối quyền xuất báo cáo tenant B, nhưng một worker cũ vẫn xuất được vì chỉ tin `isAuthorized=true` trong queue. Vấn đề nằm ở **thực thi policy không đồng nhất giữa các đường truy cập**; job cần PEP/ủy nhiệm đúng scope, kiểm tra theo lifecycle và truy vấn giới hạn tenant.

## Ghi nhớ

**Thực thi policy là giai đoạn biến quy tắc đã được phê duyệt và kích hoạt thành hành vi kiểm soát truy cập thật sự.** PDP dùng chính sách và thuộc tính từ PIP để quyết định trên **subject–action–resource–context**; PEP phải chặn khi không có `Permit` hợp lệ và giữ các ràng buộc về action, object, tenant, field, trạng thái và thời gian ở điểm thực thi. PAP quản lý việc thay đổi và phát hành policy, còn kiểm toán/kiểm thử xác nhận kết quả khi triển khai, thu hồi, cache hoặc rollback. Một policy chỉ thật sự bảo vệ hệ thống khi **mọi đường truy cập nhạy cảm đều thực thi cùng ranh giới quyền và không tạo tác dụng phụ khi bị từ chối**.
