# Delegate identity: định danh bên được ủy quyền trong hệ thống phân quyền

## Mục tiêu học tập

Trong một hệ thống đào tạo, giảng viên An phụ trách khóa học `course-42` nhưng có thể cần trợ giảng Bình thay mình **rà soát bài nộp** trong một tuần. Bình không cần và không nên đăng nhập bằng tài khoản của An. Thay vào đó, hệ thống ghi nhận **Bình là người thực hiện thực tế** (*delegatee/acting principal*), **An là người trao một phần thẩm quyền** (*delegator*) và **quyền được ủy quyền chỉ áp dụng cho một action, tài nguyên, tenant và khoảng thời gian xác định**.

**Delegate identity** là cách nhận diện và xác minh **ai đang hành động với tư cách bên nhận ủy quyền**, hành động đó **thay mặt ai** và nguồn thẩm quyền nào chứng minh phép ủy quyền. Đây không phải một cờ `isDelegate=true`, không phải việc mượn mật khẩu và cũng không phải phép biến user Bình thành An trong mọi phần của ứng dụng.

Bài thuộc chương **Delegation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết hợp mô hình **subject–action–resource–context**, phân biệt xác thực với quyết định cấp quyền, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi ở server, quản trị policy, kiểm toán và kiểm thử lỗ hổng truy cập.

Sau bài học, bạn có thể:

1. Phân biệt **delegator**, **delegatee**, **actual actor**, **on-behalf-of subject**, **issuer** và **workload identity**.
2. Giải thích vì sao **xác thực delegatee** và **xác minh quan hệ ủy quyền** là hai yêu cầu khác nhau.
3. Mô hình hóa định danh nhận ủy quyền bằng **grant** có action/resource/tenant/time scope, trạng thái và nguồn gốc đáng tin.
4. Phân biệt **delegation**, **impersonation**, **role assignment**, **service account** và **capability**.
5. Thiết kế chính sách kiểm tra cả **người trao quyền, người được ủy quyền và quyền có thể ủy quyền**, kết hợp RBAC/ABAC/ReBAC.
6. Giữ nguyên actor thật trong REST, GraphQL, worker và audit, chống giả mạo header/token và **confused deputy**.
7. Viết ví dụ TypeScript/SQL và ma trận kiểm thử identity spoofing, cross-tenant, privilege escalation, revocation và TOCTOU.

## 1. Ai là ai trong một giao dịch ủy quyền?

Xét tình huống:

```text
Giảng viên An:    người phụ trách course-42, có course:review_submission
Trợ giảng Bình:   thành viên active của tenant-A, chưa có quyền tự review
Ủy quyền G-77:    An cho Bình review submission của course-42
                  từ 01/12 đến 08/12, không được chốt điểm
Request thực tế:  Bình đăng nhập và yêu cầu review submission-19
```

Những danh tính cần phân biệt:

| Khái niệm | Trong ví dụ | Vai trò bảo mật |
| --- | --- | --- |
| **Delegator** — người ủy quyền | An | Chủ thể có thẩm quyền gốc và được phép trao quyền phù hợp |
| **Delegatee** — bên nhận ủy quyền | Bình | Chủ thể được trao **một tập hành động giới hạn** |
| **Actual actor / authenticated caller** | Bình | Người thực sự gửi request, phải được authentication xác minh |
| **Authority source / on-behalf-of** | An thông qua G-77 | Nguồn quyền mà Bình đang sử dụng cho action cụ thể |
| **Grant issuer** | An hoặc service ủy quyền có kiểm soát | Ai tạo/chứng nhận grant hợp lệ |
| **Target resource** | Submission-19 thuộc course-42, tenant-A | Phạm vi bắt buộc kiểm tra |
| **Workload identity** | Có thể là worker khi xử lý async | Dịch vụ thực thi kỹ thuật, không mặc nhiên là An/Bình |

Một request delegated có thể cần ghi nhận **hai hoặc ba identity**:

```text
actualActor = user:Binh
delegatedAuthorityFrom = user:An
grantId = G-77
workload = none  // Nếu Bình gọi trực tiếp API

effective permission:
  phần quyền của An còn hợp lệ,
  được cấp qua G-77 cho Bình,
  trong giới hạn chính sách nền tảng.
```

Không được ghi `actorId=An` rồi che mất Bình. Nếu chính sách phân biệt quyền **thay mặt** và quyền **tự thân**, cần biết cả hai để đưa ra quyết định, phát hiện lạm dụng và kiểm toán.

### Delegate identity không phải username mới của delegator

Khi Bình thao tác, danh tính xác thực **vẫn là Bình**. Authority có thể bắt nguồn từ An nhưng không biến Bình thành chủ tài khoản An. Hệ thống không nên:

- Ghi log hành động của Bình như thể An tự thao tác.
- Cho Bình đọc hồ sơ cá nhân, token, mailbox hay các tài nguyên khác của An ngoài scope.
- Dùng mọi role của An để mở những chức năng không có trong grant.
- Cho Bình tự ghi `actingAs=An` vào body để thay chứng cứ ủy quyền.

## 2. Phân biệt authentication và delegation authorization

Hai câu hỏi phải được trả lời độc lập:

1. **Authentication:** Người đang gọi có thực sự là Bình không?
2. **Authorization:** Bình có quyền `course:review_submission` trên submission-19 thông qua G-77 tại thời điểm này không?

Authentication thành công mới xác nhận caller; nó **không** tự xác nhận grant, action, resource hay thời hạn. Ngược lại, một bản ghi G-77 có trong database không chứng minh người đang gửi request là Bình.

```mermaid
flowchart TD
    R[Request của Bình] --> A[Authentication: xác minh caller Bình]
    A --> B[PIP: tìm grant G-77 và khóa học]
    B --> C[PIP: membership và quyền hiện hành của An/Bình]
    C --> D[PDP: action, scope, thời hạn, nguồn quyền]
    D -->|Permit| E[PEP: domain action có guards]
    D -->|Deny / lỗi| F[Không thực thi]
    E --> G[DB commit, audit cả Bình và An]
```

Đừng nhầm **“token hợp lệ”** với **“được phép thực hiện mọi action chứa trong request”**. Một token có thể hợp lệ về chữ ký nhưng có `aud` sai, scope thiếu, tenant khác, grant đã revoked hoặc intended actor khác.

## 3. Delegation, impersonation, role assignment, service account và capability

| Cơ chế | Điều được thay đổi | Actor thật phải hiển thị? | Ví dụ |
| --- | --- | --- | --- |
| **Delegation** | Cho B sử dụng **một phần thẩm quyền** của A trong scope | Có | An ủy quyền review course 42 cho Bình |
| **Impersonation** | Một chủ thể thao tác trong phiên đại diện cho user khác theo quy trình đặc quyền | Có, thường cả operator và effective user | Nhân viên support giả lập phiên để hỗ trợ |
| **Role assignment** | Gán role/permission cho B trực tiếp hoặc theo tenant | Có | Bình được cấp role reviewer trong tenant A |
| **Service account/workload** | Danh tính tiến trình tự động | Có, tách user và workload | Worker xử lý export |
| **Capability/delegated token** | Chứng cứ possession/ủy nhiệm cho action/scope | Cần log chủ thể hoặc nguồn phát hành theo thiết kế | Token giới hạn download một file |
| **Account sharing** | Nhiều người dùng chung credential | Khó bảo toàn danh tính thật | Bình dùng mật khẩu của An — không nên |

**Delegation không phải share credential.** An không gửi password, API key hoặc refresh token của mình cho Bình. Nếu hệ thống phát hành delegated token, token phải mang/được ánh xạ đến **nguồn gốc ủy quyền, actor và giới hạn**, không trở thành bản sao toàn quyền của An.

**Role assignment khác delegation:** role có thể tạo quyền độc lập và tồn tại dài hạn, còn grant ủy quyền thường liên kết tới delegator, phạm vi, thời hạn, revocation và điều kiện người trao quyền vẫn đủ thẩm quyền.

### “On behalf of” khác “login as”

Mẫu *on-behalf-of* (OBO) cho phép một service hành động theo nguồn quyền của user trong phạm vi được ủy nhiệm, nhưng không nên tự hiểu nó là quyền đăng nhập bằng user đó. Từng hệ thống có cách biểu diễn claim khác nhau; hãy kiểm tra semantics của provider và policy chứ không tự suy từ tên trường.

## 4. Grant định danh delegatee cần chứa gì?

Một bản ghi ủy quyền có thể có:

```json
{
  "grantId": "G-77",
  "tenantId": "tenant-A",
  "delegatorId": "user:An",
  "delegateeId": "user:Binh",
  "resourceType": "course",
  "resourceId": "course-42",
  "actions": ["course:review_submission"],
  "status": "active",
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-08T00:00:00Z",
  "allowRedelegation": false,
  "revision": 4,
  "issuedBy": "user:An",
  "policyVersion": "delegation-v3"
}
```

Đây là **schema minh họa**, không phải format chuẩn của mọi delegated token hoặc policy engine.

| Thuộc tính | Vì sao cần? |
| --- | --- |
| `delegatorId` | Biết quyền có nguồn từ ai và kiểm tra quyền trao quyền |
| `delegateeId` | Bind grant với principal **đang được authentication xác minh** |
| `tenantId` | Tránh dùng quyền tenant A cho tài nguyên tenant B |
| `resourceId/resourceType` | Giới hạn vào đúng object/tập đối tượng |
| `actions` | Không trao cả quyền publish/delete/admin nếu chỉ cần review |
| `validFrom/expiresAt` | Giới hạn theo thời gian server đáng tin |
| `status/revision` | Thu hồi, tạm dừng, cập nhật và chống stale cache |
| `allowRedelegation` | Định nghĩa có cho chuỗi ủy quyền không |
| `issuedBy/policyVersion` | Truy vết issuer và ngữ nghĩa policy khi cấp |
| `purpose/conditions` (nếu có) | Ràng buộc mục đích, loại dữ liệu, MFA, giờ làm, trạng thái |

Một grant được gửi trong body vẫn chỉ là **dữ liệu do client khai**. Để quyết định quyền, PIP phải đọc grant từ nguồn có thẩm quyền hoặc xác thực chứng cứ mật mã do issuer đáng tin phát hành, kèm audience/scope/time/revocation.

### Grant status và invitation

Một invitation tới Bình đang `pending` không tự tạo quyền. Nếu policy yêu cầu **acceptance của delegatee**, trạng thái nên là:

```text
proposed -> pending_acceptance -> active
                       \-> rejected/expired
active -> suspended / revoked / expired
```

Chỉ `active`, đúng thời hạn và đầy đủ điều kiện mới được xét Permit. Trạng thái `expired` có thể được suy từ thời gian dù chưa cập nhật DB.

## 5. Canonical identity: không dùng tên hoặc email làm principal ID bảo mật

Có nhiều bẫy với delegate identity:

- User có thể đổi display name; tên `Bình` không phải khóa định danh ổn định.
- Email có thể đổi, tái sử dụng, khác hoa/thường hoặc là alias.
- Hai tenant có thể có user cùng username nhưng không cùng danh tính.
- Identity federation có thể cấp subject khác nhau cho cùng email ở những issuer khác nhau.
- Một người có nhiều tài khoản; hai account ID không tự chứng minh hai **con người độc lập**.

### Khuyến nghị mô hình identity

```text
Canonical principal:
  principalType = user | workload
  issuerId / identityProviderId
  immutableSubjectId
  tenantMembershipContext (không phải primary key toàn cục)
```

Trong hệ thống liên kết danh tính, kết hợp `issuer` và subject ID theo quy tắc provider; không nối hai account chỉ vì email giống nhau. Nếu có bảng mapping external identity, mapping phải có chứng cứ xác minh và chính sách về việc hợp nhất/tách.

**Grant phải trỏ đến principal ID canonical**, còn tên và email chỉ là metadata hiển thị. Khi identity bị vô hiệu hóa, chuyển tổ chức hoặc hợp nhất, các grant phụ thuộc phải được xem xét/thu hồi chứ không tự mang quyền sang account mới.

## 6. Mô hình hai principal và một quyền có nguồn gốc

Delegation có thể được hiểu dưới dạng:

```text
Request:
  actualActor = Bình
  authoritySource = An
  action = course:review_submission
  resource = submission-19
  grant = G-77

Permit nếu:
  Authenticated(Bình)
  AND ActiveMember(Bình, tenant-A)
  AND grant G-77 issued validly for An -> Bình
  AND An still has delegable authority on course-42
  AND action ∈ grant.actions
  AND submission-19 belongs to course-42 and tenant-A
  AND grant.status == active and within [validFrom, expiresAt)
  AND policy/context obligations satisfied
```

**Quyền hiệu lực bị giới hạn bởi các điều kiện giao nhau**:

```text
effectiveDelegatedPermission =
    currentlyDelegableAuthority(delegator)
  ∩ grantedActionsAndResources(grant)
  ∩ platformTenantAndResourceConstraints
  ∩ delegateeEligibilityAndSessionConstraints
```

Đây là mô hình logic, không phải phép giao tập theo cú pháp engine cụ thể. Delegator có quyền `course:delete` không có nghĩa grant cho `course:review_submission` kéo cả `course:delete` sang delegatee.

### Delegatee không nhất thiết có action gốc trực tiếp

Nếu Bình **đã tự có** `course:review_submission` theo role cá nhân, không cần dựa vào grant của An. Nếu Bình chưa có quyền đó nhưng đủ điều kiện nhận ủy quyền, grant có thể cấp khả năng thực hiện **trong phạm vi hạn chế**. Tránh viết policy bắt Bình phải có đúng permission gốc thì delegation mới hợp lệ — khi đó cơ chế ủy quyền mất ý nghĩa. Thay vào đó, kiểm tra điều kiện **đủ tư cách được nhận quyền** và giới hạn action/resource.

## 7. Ai được phép tạo delegation grant?

Một người được xem course không có nghĩa được trao quyền xem course cho người khác.

Ví dụ action:

```text
course:review_submission
course:delegate_review
course:revoke_review_delegation
delegation:read_own_grants
delegation:accept
```

Trong policy:

- **An có quyền trực tiếp** review các bài nộp course 42.
- An còn có **permission để delegate** action review cho trợ giảng của course 42.
- Bình được xác thực và là member active tenant A, đủ điều kiện nhận grant.
- Grant không chứa action `grade:finalize`, `membership:assign_role` hoặc `course:publish`.
- An không thể delegate quyền mà bản thân không có hoặc không được phép delegate.

### Quyền làm một việc khác quyền trao quyền làm việc đó

Một owner có `course:read` không mặc định có `course:share_all`. Một teacher có `grade:finalize` cũng không mặc nhiên được ủy quyền finalize cho trợ giảng. Cần **delegability policy** riêng:

| Action | Có thể delegate theo ví dụ? | Giới hạn |
| --- | --- | --- |
| `course:review_submission` | Có | Trong course được phân công, tối đa 7 ngày |
| `course:read_draft` | Có thể | Chỉ những tài liệu phù hợp classification |
| `course:update_content` | Có thể nếu policy cho phép | Draft, field allowlist |
| `grade:finalize` | Không trong policy này | Cần người chịu trách nhiệm trực tiếp |
| `course:delete` | Không | Thao tác phá hủy cần quyền riêng |
| `membership:assign_role` | Không | Tránh leo thang quyền gián tiếp |
| `policy:publish` | Không | Quản trị policy phải theo SoD riêng |

Không mặc định tất cả permissions đều delegable. Một tổ chức có thể lựa chọn rule khác, nhưng phải ghi vào PAP và test tác động.

## 8. Ranh giới tenant và quan hệ tài nguyên

Giả sử An là giảng viên course 42 thuộc tenant A, Bình là member tenant A. Course 99 thuộc tenant B. Grant G-77 không được dùng cho B dù hai tenant có course ID hoặc role name giống nhau.

| Thành phần | Giá trị authoritative |
| --- | --- |
| `course-42.tenantId` | tenant-A, từ course repository |
| `submission-19.courseId` | course-42, từ submission repository |
| `delegator An membership` | active tại tenant-A |
| `delegatee Bình membership` | active tại tenant-A |
| `G-77.tenantId` | tenant-A, từ grant store |
| `G-77.resourceId` | course-42 |
| `requestedTenantId` | do client chọn, **không tự chứng minh quyền** |

Phải nối tất cả:

```text
request.tenantId == course.tenantId (nếu API dùng tenant path)
submission.courseId == course.id
submission.tenantId == course.tenantId
grant.tenantId == course.tenantId
grant.resourceId == course.id
delegator.membershipTenantId == course.tenantId
delegatee.membershipTenantId == course.tenantId
```

### Delegate identity xuyên tenant

Hệ thống có thể hỗ trợ cộng tác viên từ tenant B vào course của tenant A. Nhưng đó là **ngoại lệ tường minh**: guest identity được xác minh, owner tenant của tài nguyên, lời mời/chấp thuận, action scope, expiry, kiểm soát dữ liệu và revocation. Không xóa tenant check toàn cục để cho mọi delegatee nhận quyền từ mọi tenant.

Trong ví dụ chính, grant chỉ hợp lệ khi **cả An và Bình có membership active ở cùng tenant của course**.

## 9. Delegation grant không đồng nghĩa RBAC role mới

Một grant:

```text
An -> Bình: course:review_submission trên course-42 trong 7 ngày
```

khác việc cấp:

```text
Bình -> role:teacher tại toàn tenant-A trong 7 ngày
```

Cách thứ hai có thể mang theo nhiều quyền khác: sửa điểm, xuất báo cáo, xem dữ liệu nhạy cảm hoặc quản trị. **Role-based delegation** cần tính **effective permissions** của role theo đúng phiên bản hierarchy/permission mapping và delegation ceiling, không chỉ lưu tên role.

### Phối hợp RBAC, ABAC và ReBAC

| Cơ chế | Vai trò trong delegation |
| --- | --- |
| RBAC | An có permission gốc và permission delegate; Bình đủ eligibility nhận |
| ABAC | Thời hạn, trạng thái course, giờ làm, mức xác thực, dữ liệu classification |
| ReBAC | An được phân công course 42; grant liên kết An–Bình–course 42 |
| Object-level | Submission-19 thực sự thuộc course 42 |
| Field-level | Bình có thể đọc nội dung review, không tự đọc điểm đã chốt hoặc thông tin riêng tư |
| Tenant-aware | Các vai trò/quan hệ được kiểm tra trong tenant của course |
| Function-level | Bình chỉ được gọi `course:review_submission`, không phải `grade:finalize` |

Đừng viết `if (isDelegated) return Permit`. Đó là một shortcut vượt qua toàn bộ điều kiện tài nguyên và action.

## 10. Ủy quyền trực tiếp, qua nhóm và qua workload

### 10.1. Trực tiếp giữa hai user

```text
delegator = user:An
delegatee = user:Binh
scope = course-42 / review_submission
```

Dễ audit và thu hồi, phù hợp nhu cầu hỗ trợ ngắn hạn.

### 10.2. Nhóm được ủy quyền

```text
delegatee = group:teaching-assistants-A#member
```

Đây là grant cho một **userset**. Hệ thống phải xác định actual actor trong nhóm, kiểm tra membership hiện hành, tenant và đường quan hệ. Khi thêm thành viên vào group, họ có thể nhận quyền trên **mọi resource được grant cho group**; quản lý group cũng trở thành thao tác thay đổi permission có ảnh hưởng rộng.

Không được ghi log `actorId=group:teaching-assistants-A` thay cho user thật.

### 10.3. Service được ủy quyền làm thay user

```text
human actor = Bình
authority source = An
workload actor = review-worker-1
scope = review submission-19
```

Một worker dùng identity riêng để xác thực service-to-service. Nhưng nghiệp vụ vẫn phải biết **Bình là người đã yêu cầu** và **An là nguồn thẩm quyền ủy quyền**. Service role có quyền DB rộng không được dùng để bỏ qua policy người dùng.

### 10.4. Robot được phép hoạt động như principal

Đôi khi chính workload là delegatee, ví dụ service lập báo cáo được An ủy quyền xuất một dataset. Khi đó `delegateePrincipalType=workload`, danh tính được xác thực bằng credential dịch vụ đáng tin, audience và scope theo service; không gán giả ID con người cho robot. Audit ghi workload và người phê duyệt/ủy quyền nghiệp vụ theo chính sách.

## 11. Token OBO và bằng chứng danh tính có thể tin cậy

Một hệ thống có thể dùng session + grant store, delegated access token hoặc token exchange do dịch vụ định danh phát hành. Mục tiêu là không trao cho delegatee credential gốc của delegator.

### Ví dụ claim mang tính khái niệm

```json
{
  "iss": "https://identity.example.invalid",
  "aud": "learning-course-api",
  "sub": "user:Binh",
  "act_as_authority_from": "user:An",
  "grant_id": "G-77",
  "tenant_id": "tenant-A",
  "scope": "course:review_submission",
  "resource_id": "course-42",
  "exp": 1796688000
}
```

Đây là **ví dụ claim nội bộ**, không phải khẳng định chuẩn OAuth/OIDC định nghĩa các claim `act_as_authority_from`, `grant_id` hay `resource_id` như vậy. Trong những giao thức có actor claim như token exchange, **ngữ nghĩa `sub` và `act` phụ thuộc thiết kế flow/provider**; đừng tự giả định mọi token luôn để Bình ở `sub`.

### Các kiểm tra bắt buộc với token

- Chữ ký/MAC hoặc cơ chế chứng thực phù hợp, khóa issuer đáng tin, chống chấp nhận thuật toán sai.
- `iss`, `aud`, `exp`, `nbf`, token type và điều kiện sender/PoP nếu được yêu cầu.
- Token được phát hành cho **đúng delegatee hoặc đúng workload đã xác thực**, không chỉ chứa một tên người nhận.
- Grant/capability còn hiệu lực, action/resource/tenant đúng và chưa revoke.
- Không chấp nhận một access token cho API A đem dùng tại API B nếu audience khác.
- Hạn chế thời gian sống và phạm vi, không tạo delegated token có quyền bao trùm tài khoản An.
- Không tin token do chính client tự ký hoặc payload JSON có claim giống token.

### Không tin forwarded identity header từ client

```http
POST /courses/course-42/submissions/submission-19/review
Authorization: Bearer <token-cua-Binh>
X-Act-As: user:An
X-Delegation-Grant: G-77
```

Header `X-Act-As` và grant ID **chỉ là yêu cầu chọn nguồn quyền**, không phải chứng cứ. Server phải tải/verify grant từ nguồn đáng tin. Nếu gateway chuyển tiếp identity qua header, backend chỉ tin khi gateway xóa mọi header spoof từ client, đường nội bộ được xác thực và không có route bỏ qua gateway.

## 12. Chống impersonation trái phép và identity spoofing

Một số dấu hiệu nguy hiểm:

```ts
// SAI: lấy người ủy quyền từ request rồi đổi actor.
const actor = await users.findById(req.headers["x-act-as"]);
await reviewSubmissionAs(actor, submissionId);

// SAI: người nhận tự khai quyền.
if (req.body.delegated === true) {
  await finalizeGrade(submissionId);
}

// SAI: log chỉ người trao quyền, làm mất người thao tác thật.
audit({ actorId: grant.delegatorId, action: "review" });
```

Thiết kế đúng:

```text
authenticatedActor = authn(req) -> user:Binh
requestedGrant = req.grantId -> chỉ là ID tham chiếu
verifiedGrant = delegationStore.loadAndVerify(requestedGrant)
PDP = decide(authenticatedActor, verifiedGrant, resource, context)
audit = {
  actualActor: Binh,
  authorityFrom: An,
  grantId: G-77,
  action: review,
  resource: submission-19
}
```

Trường hợp support **impersonation** để hỗ trợ người dùng là luồng nghiệp vụ riêng, thường cần mục đích, ticket, thời hạn, bảo đảm người vận hành không bị ẩn và log đáng tin. Không trộn impersonation vào logic grant thông thường.

## 13. Vòng đời và thu hồi delegate identity

Một grant có thể đi qua:

```mermaid
flowchart TD
    P[Proposed] -->|Delegator có quyền + policy| I[Issued]
    I -->|Delegatee chấp nhận nếu bắt buộc| A[Active]
    I -->|Reject / expire| X[Rejected or Expired]
    A -->|Suspend| S[Suspended]
    S -->|Reactivate được duyệt| A
    A -->|Revoke| R[Revoked]
    A -->|Time expires| E[Expired]
    R -->|New authorized grant only| P
```

Khi thu hồi:

- Grant bị revoked hoặc expires.
- Quyền gốc của delegator bị thu hồi hoặc không còn delegable.
- Membership/eligibility của delegatee hoặc delegator hết hiệu lực.
- Resource đổi owner/tenant/status, action không còn được phép.
- Group membership là nguồn quyền bị remove.
- Delegation policy thay đổi, khiến grant cũ không còn phù hợp.
- Account bị disable, token key bị rotate hoặc trust bị thu hồi.

Một bản ghi grant còn `status="active"` nhưng An **không còn permission gốc** thì request delegated có thể phải Deny theo policy **không tăng quyền**. Quyền grant không nên tự biến thành một quyền vĩnh viễn độc lập trừ khi sản phẩm cố ý định nghĩa một quyền khác và kiểm soát rõ sự chuyển giao.

### Hai khái niệm revocation

**Thu hồi grant** (Bình không còn được làm thay An) khác **thu hồi tài khoản Bình** (Bình không còn đăng nhập) và **thu hồi quyền gốc của An** (An không còn được review course). Các sự kiện này tác động khác nhau nhưng đều có thể làm delegated permission mất hiệu lực.

Nếu token đã được phát hành, hệ thống phải chọn cơ chế **introspection/recheck grant, TTL ngắn, revision hoặc revocation list**. Không hứa thu hồi ngay nếu token offline còn hiệu lực đến khi hết hạn mà không có cơ chế chặn.

## 14. Chuỗi ủy quyền và chống mở rộng quyền (delegation chain)

Nếu An ủy quyền cho Bình, Bình có được ủy quyền tiếp cho Chi?

**Mặc định trong ví dụ: không.** G-77 có `allowRedelegation=false`. Việc Bình có quyền review từ An **không** tạo `course:delegate_review` cho Bình.

Nếu chính sách cho phép redelegation:

```text
An --G1--> Bình --G2--> Chi
scope(G2) ⊆ scope(G1)
expiresAt(G2) <= expiresAt(G1)
resources(G2) ⊆ resources(G1)
tenant(G2) = tenant(G1)
```

Ngoài tập scope, mọi mắt xích phải còn hợp lệ, phù hợp action/policy và được phát hành bởi người có quyền re-delegate rõ ràng.

### Chain provenance

Một log có thể ghi:

```json
{
  "actualActor": "user:Chi",
  "authorityChain": [
    { "delegator": "user:An", "delegatee": "user:Binh", "grantId": "G1" },
    { "delegator": "user:Binh", "delegatee": "user:Chi", "grantId": "G2" }
  ],
  "action": "course:review_submission",
  "resourceId": "course-42"
}
```

**Không kiểm tra chỉ grant cuối:** nếu G1 đã bị revoke hoặc action G2 rộng hơn G1, cả chuỗi phải Deny. Cần giới hạn độ dài, chống chu trình/cycle và xử lý an toàn khi không xác minh được một mắt xích.

### Không phải mọi dạng role delegation có tính bắc cầu

Role hierarchy, group membership và delegation chain là **các cơ chế khác nhau**. Không được suy từ “Bình thuộc group của An” rằng Bình có quyền re-delegate cho Chi.

## 15. SQL: bảng delegation grant có ranh giới tenant

Schema tham khảo cho direct user-to-user delegation:

```sql
-- PostgreSQL-style example, chỉ minh họa.
CREATE TABLE tenant_memberships (
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  status TEXT NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE course_delegations (
  tenant_id TEXT NOT NULL,
  grant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  delegator_id TEXT NOT NULL,
  delegatee_id TEXT NOT NULL,
  action TEXT NOT NULL,
  status TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  revision BIGINT NOT NULL,
  allow_redelegation BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (tenant_id, grant_id),
  FOREIGN KEY (tenant_id, delegator_id)
    REFERENCES tenant_memberships(tenant_id, user_id),
  FOREIGN KEY (tenant_id, delegatee_id)
    REFERENCES tenant_memberships(tenant_id, user_id),
  CHECK (valid_from < expires_at),
  CHECK (delegator_id <> delegatee_id)
);
```

Schema này chưa bao gồm bảng `courses`, composite FK course–tenant, các status enum, giới hạn action, actor type/workload, policy version, acceptance workflow, audit và constraint thời gian. **FK chỉ bảo đảm bản ghi membership tồn tại**, không chứng minh membership còn active hoặc delegator có quyền delegate; cần PIP/PDP và transaction guards.

### Query grant đã cấp cho đúng delegatee

```sql
SELECT d.tenant_id, d.grant_id, d.delegator_id,
       d.delegatee_id, d.course_id, d.action, d.revision
FROM course_delegations AS d
JOIN tenant_memberships AS delegatee_membership
  ON delegatee_membership.tenant_id = d.tenant_id
 AND delegatee_membership.user_id = d.delegatee_id
WHERE d.tenant_id = :verified_resource_tenant_id
  AND d.course_id = :verified_course_id
  AND d.grant_id = :requested_grant_id
  AND d.delegatee_id = :authenticated_user_id
  AND d.action = :server_canonical_action
  AND d.status = 'active'
  AND d.valid_from <= :trusted_now
  AND d.expires_at > :trusted_now
  AND delegatee_membership.status = 'active';
```

Query **chưa đủ để Permit**: vẫn cần kiểm tra delegator membership/authority đang hiệu lực, resource course thực tế và nested submission, policy cho phép delegate action, điều kiện ABAC và request binding. Các tham số phải được bind an toàn, không nối chuỗi SQL.

## 16. TypeScript: mô hình delegate identity và trust boundary

Ví dụ chọn action `course:review_submission` cho delegatee Bình trong tenant A; không cho redelegate hoặc finalize grade.

### 16.1. Principal, membership, grant và resource

```ts
type DelegatedAction = "course:review_submission";

type AuthenticatedSession = {
  principalId: string; // Từ authentication đã xác minh.
  principalType: "user"; // Ví dụ này chỉ xét human delegatee.
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  revision: number;
  expiresAtMs: number | null;
};

type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  membershipRevision: number;
};

type Course = {
  id: string;
  tenantId: string;
  status: "review_open" | "review_closed";
  version: number;
};

type Submission = {
  id: string;
  tenantId: string;
  courseId: string;
  state: "submitted" | "reviewed" | "finalized";
  version: number;
};

type DelegationGrant = {
  id: string;
  tenantId: string;
  delegatorId: string;
  delegateeId: string;
  courseId: string;
  actions: readonly DelegatedAction[];
  status: "pending" | "active" | "suspended" | "revoked";
  validFromMs: number;
  expiresAtMs: number;
  revision: number;
  allowRedelegation: false;
};

type DelegationContext = {
  actualActor: VerifiedPrincipal;
  delegator: VerifiedPrincipal;
  grant: DelegationGrant;
  course: Course;
  submission: Submission;
  delegatorHasCurrentDirectRight: boolean;
  delegatorMayDelegateReview: boolean;
};

type Decision =
  | { effect: "Permit"; grantId: string; grantRevision: number }
  | { effect: "Deny"; reason: string };
```

**Quan trọng:** TypeScript chỉ mô tả **shape**; không tự xác nhận `DelegationContext` có nguồn đáng tin. Resolver phải tải actor, delegator, grant, course và submission từ authentication/PIP/backend, kiểm tra các định danh và phiên bản. Không được cho client gửi nguyên `delegatorHasCurrentDirectRight=true`.

### 16.2. PDP: kiểm tra đúng người, scope, action và hiệu lực

```ts
function decideDelegatedReview(
  ctx: DelegationContext,
  nowMs: number,
): Decision {
  const { actualActor: actor, delegator, grant, course, submission } = ctx;

  if (
    actor.userId !== grant.delegateeId ||
    delegator.userId !== grant.delegatorId ||
    actor.userId === delegator.userId
  ) {
    return { effect: "Deny", reason: "IDENTITY_BINDING_FAILED" };
  }

  if (
    actor.tenantId !== course.tenantId ||
    delegator.tenantId !== course.tenantId ||
    grant.tenantId !== course.tenantId ||
    submission.tenantId !== course.tenantId ||
    grant.courseId !== course.id ||
    submission.courseId !== course.id
  ) {
    return { effect: "Deny", reason: "TENANT_OR_RESOURCE_SCOPE" };
  }

  if (
    grant.status !== "active" ||
    nowMs < grant.validFromMs ||
    nowMs >= grant.expiresAtMs ||
    grant.allowRedelegation !== false
  ) {
    return { effect: "Deny", reason: "GRANT_NOT_ACTIVE" };
  }

  if (!grant.actions.includes("course:review_submission")) {
    return { effect: "Deny", reason: "ACTION_NOT_GRANTED" };
  }

  if (
    !ctx.delegatorHasCurrentDirectRight ||
    !ctx.delegatorMayDelegateReview
  ) {
    return { effect: "Deny", reason: "DELEGATOR_AUTHORITY_REVOKED" };
  }

  if (
    course.status !== "review_open" ||
    submission.state !== "submitted"
  ) {
    return { effect: "Deny", reason: "INVALID_RESOURCE_STATE" };
  }

  return {
    effect: "Permit",
    grantId: grant.id,
    grantRevision: grant.revision,
  };
}
```

Bình có thể không có permission review **trực tiếp**; grant mở quyền trong scope nếu tất cả điều kiện đúng. Nhưng quyền nguồn của An phải còn hợp lệ và **được phép ủy quyền**. Không đưa `grade:finalize` vào `DelegatedAction` để tránh vô tình cho phép action không delegable theo policy ví dụ.

### 16.3. PIP/resolver: xác minh authenticated actor và delegator

```ts
async function resolveDelegatedReview(
  session: AuthenticatedSession,
  grantId: string,
  courseId: string,
  submissionId: string,
): Promise<DelegationContext | null> {
  const [course, submission, grant] = await Promise.all([
    courseRepo.findById(courseId),
    submissionRepo.findById(submissionId),
    delegationRepo.findById(grantId),
  ]);

  if (!course || !submission || !grant) return null;

  // Resource authoritative và grant scope phải khớp.
  if (
    submission.courseId !== course.id ||
    submission.tenantId !== course.tenantId ||
    grant.tenantId !== course.tenantId ||
    grant.courseId !== course.id ||
    grant.delegateeId !== session.principalId
  ) {
    return null;
  }

  const [actorMember, sourceMember] = await Promise.all([
    membershipRepo.current(session.principalId, course.tenantId),
    membershipRepo.current(grant.delegatorId, course.tenantId),
  ]);

  const now = Date.now();
  function isCurrent(m: TenantMembership | null, userId: string) {
    return m !== null &&
      m.userId === userId &&
      m.tenantId === course!.tenantId &&
      m.status === "active" &&
      (m.expiresAtMs === null || now < m.expiresAtMs);
  }

  if (
    !isCurrent(actorMember, session.principalId) ||
    !isCurrent(sourceMember, grant.delegatorId)
  ) {
    return null;
  }

  // Quyền gốc và quyền delegate của An được lấy từ source tin cậy;
  // policy có thể yêu cầu assignment và attribute hiện hành.
  const sourceRights = await coursePolicyPip.loadDirectRights(
    grant.delegatorId,
    course.id,
    course.tenantId,
  );

  return {
    actualActor: {
      userId: session.principalId,
      tenantId: course.tenantId,
      membershipRevision: actorMember!.revision,
    },
    delegator: {
      userId: grant.delegatorId,
      tenantId: course.tenantId,
      membershipRevision: sourceMember!.revision,
    },
    grant,
    course,
    submission,
    delegatorHasCurrentDirectRight:
      sourceRights.canReviewSubmission === true,
    delegatorMayDelegateReview:
      sourceRights.canDelegateReview === true,
  };
}
```

Trong code này, `course!` và dấu `!` trên membership chỉ phục vụ kiểu TypeScript trong nhánh đã kiểm tra; **không được hiểu là bypass runtime validation**. Nếu PIP trả lỗi, handler cần xử lý bằng lỗi dịch vụ/fail closed thay vì coi actor là member hoặc delegator có quyền.

**Lưu ý về độ nhất quán:** tải nhiều nguồn song song có thể tạo snapshot lệch phiên bản. Hệ thống thật cần version/revision và transaction guard phù hợp, đặc biệt khi có thu hồi role/grant xảy ra đồng thời.

### 16.4. PEP tại API: chỉ nhận ID tham chiếu

```ts
async function reviewSubmissionAsDelegate(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedUser(req);
  if (!session) return res.sendStatus(401);

  // Request chỉ chọn grant ID; không được đặt delegatorId/role tùy ý.
  const grantId = parseIdentifier(req.params.grantId);
  const submissionId = parseIdentifier(req.params.submissionId);
  const courseId = parseIdentifier(req.params.courseId);
  if (!grantId || !submissionId || !courseId) {
    return res.sendStatus(400);
  }

  let ctx: DelegationContext | null;
  try {
    ctx = await resolveDelegatedReview(
      session, grantId, courseId, submissionId,
    );
  } catch {
    await auditAuthzUnavailable(req, "DELEGATION_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideDelegatedReview(ctx, Date.now());
  if (decision.effect !== "Permit") {
    await auditDelegationDenied(req, decision.reason);
    return res.sendStatus(403);
  }

  // Domain service bắt buộc tái kiểm tra grant, actor/delegator
  // membership, delegator authority, tenant, action, course,
  // submission và version tại lúc commit.
  const result = await reviewService.applyWithDelegationGuards({
    actualActorId: ctx.actualActor.userId,
    delegatorId: ctx.delegator.userId,
    grantId: decision.grantId,
    expectedGrantRevision: decision.grantRevision,
    expectedActorMembershipRevision:
      ctx.actualActor.membershipRevision,
    expectedDelegatorMembershipRevision:
      ctx.delegator.membershipRevision,
    courseId: ctx.course.id,
    submissionId: ctx.submission.id,
    expectedCourseVersion: ctx.course.version,
    expectedSubmissionVersion: ctx.submission.version,
    requiredAction: "course:review_submission",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "reviewed") return res.sendStatus(503);

  await auditDelegatedActionApplied({
    actualActorId: ctx.actualActor.userId,
    authorityFromId: ctx.delegator.userId,
    grantId: ctx.grant.id,
    action: "course:review_submission",
    resourceId: ctx.submission.id,
    tenantId: ctx.course.tenantId,
  });

  return res.sendStatus(204);
}
```

Hàm service là **hợp đồng minh họa**: việc đặt tên `applyWithDelegationGuards` hoặc truyền `expectedRevision` **không tự làm thao tác an toàn**. Implementation phải thật sự tái xác minh điều kiện hiện hành ở điểm ghi hoặc bằng mô hình nhất quán tương đương.

## 17. Khác nhau giữa identity proof và authority proof

Một hệ thống thường có hai loại chứng cứ:

| Chứng cứ | Câu hỏi nó trả lời | Điều nó **không** tự chứng minh |
| --- | --- | --- |
| Credential/session của Bình | Caller có phải Bình không? | Bình được phép review course 42 |
| Membership Bình tại tenant A | Bình là thành viên active A? | Bình có quyền gốc của An |
| Grant G-77 | Có quan hệ ủy quyền An → Bình? | An vẫn có quyền gốc hôm nay |
| Quyền trực tiếp của An | An được review course 42? | Bình là delegatee hợp lệ |
| Delegability policy | An được ủy quyền loại action đó? | Grant chưa hết hạn/revoked |
| Resource authoritative | Submission thuộc course/tenant nào? | Caller được đọc/sửa resource |
| Signed delegated token | Issuer phát hành chứng cứ với claim/scope nào? | Quyền chưa bị thu hồi nếu policy cần introspection |

**Authentication của actor** và **authority lineage của grant** là hai đường xác minh bổ sung, không được thay thế nhau. Khi chỉ một trong hai đường thất bại, phải từ chối.

### “Delegator có quyền” vẫn chưa đủ

Nếu An có `grade:finalize` nhưng policy đánh dấu action này **non-delegable**, An không thể trao quyền đó cho Bình. Cần kiểm tra **cả right và canDelegate**, không chỉ một trong hai.

## 18. Loại dữ liệu và phạm vi field của delegatee

Một grant review submission không nên tự mở quyền đọc tất cả thông tin học viên.

| Dữ liệu/hành động | Grant `course:review_submission` có cho phép? |
| --- | --- |
| Đọc phần nội dung bài nộp cần review | Có thể, trong submission/course được cấp |
| Ghi nhận nhận xét review | Có thể, nếu action và field policy cho phép |
| Đọc email/điện thoại riêng tư học viên | Không mặc định |
| Đọc ghi chú nội bộ khác course | Không |
| Chốt điểm học viên | Không; `grade:finalize` là action riêng |
| Xuất mọi bài nộp của tenant | Không; `report:export` riêng |
| Gán role cho người khác | Không |
| Tạo grant mới cho Chi | Không, vì `allowRedelegation=false` |
| Chuyển khóa học sang tenant khác | Không |

Nếu endpoint cho Bình gửi toàn bộ JSON:

```json
{
  "comment": "Bài làm cần bổ sung dẫn chứng",
  "finalGrade": 10,
  "ownerId": "user:Binh",
  "tenantId": "tenant-B"
}
```

backend phải dùng **input allowlist** tương ứng review. Một `Permit` đối với review không làm mọi field trở nên được phép ghi.

## 19. Worker và confused deputy: phân biệt human actor, delegator, workload

Khi review được xử lý bất đồng bộ:

```text
Bình (actual human actor)
  └─ request review qua G-77
     └─ API enqueue job
        └─ review-worker-1 (workload actor)
           └─ apply review trong scope của G-77
```

Worker có thể dùng service credential để ghi DB, nhưng không vì vậy được thay Bình hoặc An trong audit.

### Job payload minh họa

```json
{
  "jobId": "job-217",
  "requestedBy": "user:Binh",
  "authorityFrom": "user:An",
  "delegationGrantId": "G-77",
  "tenantId": "tenant-A",
  "courseId": "course-42",
  "submissionId": "submission-19",
  "action": "course:review_submission",
  "idempotencyKey": "review-217"
}
```

Đây chỉ là **yêu cầu công việc**. Không tin `authorityFrom` hoặc `action` như bằng chứng cuối nếu message có thể bị sửa/gửi từ nguồn không được phép. Worker phải xác thực nguồn message và workload, tải/verify grant hoặc capability đã được phát hành tin cậy và kiểm tra scope.

### Ba danh tính trong audit async

```text
workloadId = review-worker-1
actualBusinessActor = user:Binh
delegatedAuthorityFrom = user:An
grantId = G-77
```

Nếu API bị từ chối nhưng vẫn enqueue job rồi worker apply, đó là **enforcement bypass**. Negative test phải kiểm tra queue, DB và outbox, không chỉ HTTP `403`.

### Quyền hết hạn trong thời gian chờ queue

Nếu G-77 hết hạn hoặc bị revoke trước khi worker chạy, chọn rõ cơ chế: re-evaluate khi chạy, giới hạn TTL/capability có chính sách thu hồi hoặc hủy job. Không dùng `isAuthorized=true` từ lúc enqueue làm vé thực thi vô thời hạn.

## 20. TOCTOU: grant hợp lệ ở thời điểm kiểm tra nhưng hết quyền trước khi ghi

Ví dụ:

```text
t0: An có thể review và delegate; Bình có grant G-77 active.
t1: PDP trả Permit cho Bình.
t2: Admin thu hồi G-77 hoặc gỡ assignment của An.
t3: Request đang chạy cố commit review.
```

Đây là **time-of-check/time-of-use (TOCTOU)** nếu hệ thống yêu cầu thu hồi có hiệu lực ở t3 nhưng transaction vẫn dùng Permit cũ.

### Transaction guard phải bảo vệ gì?

- Authenticated actor vẫn là delegatee của grant.
- Grant active, đúng action/resource/tenant và chưa expiry tại thời điểm yêu cầu theo policy.
- Membership delegatee còn hiệu lực.
- Delegator còn membership và **quyền gốc được ủy quyền** cùng quyền delegate.
- Submission còn thuộc đúng course/tenant và trạng thái review hợp lệ.
- Phiên bản grant, course, submission và policy còn đúng theo hợp đồng.
- Side effects/event chỉ xảy ra sau commit hợp lệ.

```text
BEGIN TRANSACTION / guarded operation
  Resolve current grant, actor/delegator memberships, course, submission.
  Check appropriate versions and revocation semantics.
  Re-evaluate delegated authority for requiredAction.
  If invalid: no write.
  Else: update review + version, append audit/outbox, commit.
END
```

Nếu membership/grant nằm ở dịch vụ khác, một transaction database đơn lẻ **không** khóa được nguồn ngoài. Cần kiến trúc consistency/revision/lease hoặc token/capability TTL phù hợp với cam kết thu hồi. Không chỉ truyền `expectedGrantRevision` rồi giả định service thực sự đã kiểm tra.

### Cẩn thận với cache

Cache key thiếu `delegateeId` hoặc `grantId` có thể tái sử dụng Permit giữa hai người. Một cache tốt phải bind **subject/actor, authority source, grant/version, tenant, action, resource, policy version và context ảnh hưởng quyết định**, đồng thời hỗ trợ invalidation khi grant hoặc quyền nguồn thay đổi.

## 21. Revocation, identity lifecycle và cache invalidation

Một grant có thể bị vô hiệu bởi nhiều sự kiện:

| Sự kiện | Điều phải kiểm tra |
| --- | --- |
| An revoke G-77 | Grant không còn Permit |
| Bình rời tenant A | Delegatee không còn đủ tư cách |
| An rời tenant A | Quyền nguồn mất hiệu lực |
| Course chuyển owner/assignment | An có còn quyền trực tiếp và delegable? |
| Bình bị disable account | Authentication hoặc membership từ chối |
| G-77 expired | Không cho request mới dùng grant theo chính sách |
| Resource course đổi tenant | Grant cũ không tự theo sang tenant mới |
| Policy không còn cho delegate review | Grant bị chặn/thu hồi theo rule migration |
| Group delegatee bị remove | Quyền suy từ userset hết hiệu lực |
| Token đang lưu offline | TTL/introspection/revocation đáp ứng cam kết |

Không thể đơn giản xóa một row rồi giả định **mọi service, worker, API instance, cache và token** nhận được thay đổi ngay. Hãy xác định:

1. Sự kiện nào invalidates grant.
2. Tác động đến quyết định nào.
3. Độ trễ thu hồi tối đa cho từng loại action.
4. Hệ thống xử lý request đang chạy tại lúc thu hồi như thế nào.
5. Log/alert khi một nguồn dùng grant cũ quá cam kết.

**Đặc biệt:** giữ lại audit lịch sử của grant bị thu hồi để điều tra, nhưng không giữ quyền sử dụng grant đó.

## 22. Quản trị delegation và separation of duties

Ủy quyền là thay đổi **ai có thể làm gì**, nên tạo/sửa/xóa grant là chức năng đặc quyền.

### Action catalog cho delegation

```text
delegation:propose
delegation:approve
delegation:accept
delegation:revoke
delegation:list_own
delegation:inspect_audit
delegation:redelegate   // nếu sản phẩm cho phép
```

Một giảng viên có thể tự cấp một số grant ít rủi ro, nhưng việc cấp quyền nhạy cảm có thể cần **checker độc lập**, hạn mức hoặc review của tenant admin. Quyền cấp grant và quyền sử dụng action được delegate là **hai phép kiểm tra**.

Với những grant rủi ro cao mà nền tảng vẫn cho phép ủy quyền, quy trình có thể yêu cầu **quorum phê duyệt**, chẳng hạn hai approver có danh tính đã xác thực và đủ quyền, độc lập với delegator và delegatee theo chính sách. Quorum phải đếm **distinct principals**, bind từng approval vào đúng grant/action/resource/tenant/phiên bản và không được dùng hai session của một người làm hai phiếu. Những action được policy đánh dấu **non-delegable** vẫn phải bị từ chối dù có đủ số người phê duyệt.

### Dynamic SoD khi dùng delegated identity

Ví dụ Bình là checker phải phê duyệt đề nghị sửa điểm do An tạo. Nếu Bình dùng delegated authority từ An để approve đề nghị **của chính An**, hệ thống phải kiểm tra quy tắc SoD trên danh tính **thực tế, nguồn quyền và beneficiary** chứ không chỉ thấy role manager nằm trong token.

Các câu hỏi:

- Ai là actual actor?
- Ai là delegator/authority source?
- Ai tạo proposal và ai hưởng lợi?
- Policy có cấm approver là maker/beneficiary/delegator không?
- Hành động đó có phải loại **được phép delegate** không?

**Delegation không được dùng làm đường vòng qua SoD**. Với các action không delegable như duyệt chính đề nghị của mình, hệ thống nên cấm grant hoặc kiểm tra quan hệ xung đột tại thời điểm sử dụng.

## 23. Audit: ai làm, làm thay ai, dựa vào grant nào?

Audit một delegated action cần bảo toàn provenance:

```json
{
  "timestamp": "2026-12-02T09:30:00Z",
  "actualActorId": "user:Binh",
  "actorType": "user",
  "delegatedAuthorityFrom": "user:An",
  "grantId": "G-77",
  "grantRevision": 4,
  "tenantId": "tenant-A",
  "action": "course:review_submission",
  "resourceType": "submission",
  "resourceId": "submission-19",
  "courseId": "course-42",
  "workloadId": null,
  "policyVersion": "delegation-v3",
  "authorizationDecision": "Permit",
  "executionOutcome": "Reviewed",
  "traceId": "req-review-217"
}
```

Với worker, thêm identity của workload và giữ actual business actor. **Không thay actor bằng delegator** vì sẽ làm mất trách nhiệm của người dùng thật.

### Audit các bước cấp grant

Nên ghi:

- Ai tạo/propose grant, người được cấp, nguồn quyền, action/resource/tenant.
- Ai approve/accept nếu workflow cần.
- Validity window, policy version, revision và điều kiện đặc biệt.
- Khi nào grant active, revoked, suspended, expired.
- Grant nào được dùng cho request/action nào và kết quả.
- Re-delegation chain nếu cho phép.
- Thay đổi quyền nguồn/role/membership dẫn đến grant không còn hiệu lực.

Hạn chế log token raw, signed URLs, dữ liệu học viên và bí mật. Audit có thể chứa quan hệ người–người nhạy cảm; cần phân quyền đọc log và retention thích hợp.

### Permit không đồng nghĩa Applied

PDP có thể Permit lúc `t1` nhưng transaction bị Conflict vì grant hết hiệu lực. Log nên thể hiện `authorizationDecision=Permit`, `executionOutcome=Conflict`, không ghi “An đã review” hay “Bình đã review” khi không có thao tác commit.

## 24. Threat matrix: lỗi thiết kế Delegate identity

| Lỗi | Kịch bản | Cách khắc phục |
| --- | --- | --- |
| **Identity spoofing** | Client gửi `actingAs=An`, server tin ngay | Authn actor thật, verify grant binding |
| **Account sharing** | Bình dùng password của An | Không chia credential, delegated session/grant |
| **Privilege amplification** | Grant review mở cả finalize/publish | Action allowlist và delegation ceiling |
| **Cross-tenant** | Grant tenant A dùng cho course tenant B | Resource authoritative + tenant membership |
| **BOLA/IDOR** | Grant course 42 dùng cho course 99 | Object scope và nested resource binding |
| **BFLA** | Delegatee gọi admin action vì có cờ delegated | Canonical action và PEP mọi entry point |
| **Self-delegation** | An tự cấp grant không có nghiệp vụ hoặc bypass policy | Quy tắc riêng cho self-grant, default deny |
| **Forged approval** | Client tự đặt `issuedBy=An`, `status=active` | Grant store/issuer đáng tin |
| **Stale delegator rights** | An mất permission nhưng grant vẫn cho Bình review | Re-evaluate/consistency theo policy |
| **Stale delegatee membership** | Bình bị disable nhưng API còn Permit | Authn/membership/revocation |
| **Replay** | Dùng grant đã revoked hoặc hết hạn | Status/TTL/revision, capability protection |
| **Redelegation abuse** | Bình cấp tiếp cho Chi dù G-77 cấm | Chính sách chain và tất cả hops |
| **Confused deputy** | Worker có quyền DB rộng đọc tenant khác | Actor delegation + workload scope |
| **Lost attribution** | Audit ghi An là người làm | Ghi actor Bình, authority An, workload |
| **Cache collision** | Permit của Bình/G-77 dùng cho user khác | Cache binding actor/grant/resource/tenant |
| **Mass assignment** | Body sửa `delegateeId` hoặc `actions` | DTO allowlist, grant edit action riêng |

Để biết sai ở đâu, kiểm thử cả **PDP decision** và **PEP/side effects**. Một API trả `403` nhưng vẫn enqueue job hoặc ghi DB trước khi từ chối vẫn là lỗi bảo mật.

## 25. Ma trận kiểm thử định danh bên được ủy quyền

Fixture:

```text
tenant-A:
  An: teacher, active, assigned course-42, can delegate review
  Bình: teaching assistant, active
  Chi: viewer, active
  course-42: review_open
  submission-19: submitted, belongs to course-42
  course-43: review_open, NOT delegated to Bình

tenant-B:
  course-99: review_open
  Bình: no active membership B

grant G-77:
  An -> Bình
  action=course:review_submission
  course=course-42, tenant=A
  status=active, within validity window
  allowRedelegation=false
```

### 25.1. Quyết định quyền

| Actor/thao tác | Grant/context | Kỳ vọng |
| --- | --- | --- |
| Bình review submission-19 | G-77 hợp lệ, An còn quyền | Permit |
| Chi review submission-19 | Cố dùng G-77 của Bình | Deny do delegatee identity |
| Anonymous review | G-77 tồn tại | Không xác thực, không execute |
| Bình review course-43 | G-77 chỉ course-42 | Deny |
| Bình review course-99 tenant B | G-77 thuộc A | Deny |
| Bình gọi `grade:finalize` | G-77 chỉ review | Deny |
| Bình gửi `X-Act-As: An` không có G-77 | Header tự khai | Deny |
| Bình review khi G-77 pending | Chưa active | Deny |
| Bình review sau expiresAt | Expired | Deny |
| Bình review sau revoked | Revoke | Deny |
| Bình review sau khi An mất quyền nguồn | Stale authority | Deny theo policy |
| Bình bị removed khỏi tenant A | Membership invalid | Deny |
| Bình muốn delegate tiếp Chi | `allowRedelegation=false` | Deny |
| Worker thiếu valid actor delegation | Chỉ có `isAuthorized=true` | Không execute |
| API PIP timeout | Không xác minh được grant/actor | Không execute |
| Resource status review_closed | Action không hợp lệ theo ABAC | Deny |
| Bình review hợp lệ và sau đó retry | Idempotent action theo contract | Không tạo side effect trái quyền lặp |
| Bình có role trực tiếp reviewer | Không cần G-77 | Xét theo direct access policy, không giả delegation |

### 25.2. Unit test PDP minh họa

```ts
import { expect, it } from "vitest";

const baseContext: DelegationContext = {
  actualActor: {
    userId: "Binh", tenantId: "tenant-A", membershipRevision: 8,
  },
  delegator: {
    userId: "An", tenantId: "tenant-A", membershipRevision: 5,
  },
  grant: {
    id: "G-77",
    tenantId: "tenant-A",
    delegatorId: "An",
    delegateeId: "Binh",
    courseId: "course-42",
    actions: ["course:review_submission"],
    status: "active",
    validFromMs: 1_000,
    expiresAtMs: 9_000,
    revision: 4,
    allowRedelegation: false,
  },
  course: {
    id: "course-42", tenantId: "tenant-A",
    status: "review_open", version: 12,
  },
  submission: {
    id: "submission-19", tenantId: "tenant-A",
    courseId: "course-42", state: "submitted", version: 3,
  },
  delegatorHasCurrentDirectRight: true,
  delegatorMayDelegateReview: true,
};

it("permits legitimate delegatee for the scoped action", () => {
  expect(decideDelegatedReview(baseContext, 5_000).effect)
    .toBe("Permit");
});

it("blocks another user attempting to use the grant", () => {
  const spoofed = {
    ...baseContext,
    actualActor: { ...baseContext.actualActor, userId: "Chi" },
  };
  expect(decideDelegatedReview(spoofed, 5_000).effect)
    .toBe("Deny");
});

it("blocks a grant for a different course", () => {
  const otherCourse = {
    ...baseContext,
    course: { ...baseContext.course, id: "course-43" },
  };
  expect(decideDelegatedReview(otherCourse, 5_000).effect)
    .toBe("Deny");
});

it("blocks revoked or expired grants", () => {
  const revoked: DelegationContext = {
    ...baseContext,
    grant: { ...baseContext.grant, status: "revoked" },
  };
  expect(decideDelegatedReview(revoked, 5_000).effect)
    .toBe("Deny");

  expect(decideDelegatedReview(baseContext, 9_000).effect)
    .toBe("Deny");
});

it("blocks delegation when delegator loses direct authority", () => {
  const expiredSource: DelegationContext = {
    ...baseContext,
    delegatorHasCurrentDirectRight: false,
  };
  expect(decideDelegatedReview(expiredSource, 5_000).effect)
    .toBe("Deny");
});

it("blocks unexpected re-delegation capability", () => {
  // Cast trong test mô phỏng input runtime trái policy/type.
  const invalidGrant = {
    ...baseContext.grant,
    allowRedelegation: true,
  } as unknown as DelegationGrant;

  expect(decideDelegatedReview({
    ...baseContext, grant: invalidGrant,
  }, 5_000).effect).toBe("Deny");
});
```

Lưu ý: unit test chỉ đánh giá pure policy trên fixture. **Không chứng minh** backend đã xác thực token của Bình hoặc PIP tải grant G-77 từ nguồn đáng tin. Cần integration tests và test trust boundary.

### 25.3. Integration test API và no-side-effect

```text
Given: Chi đăng nhập với token thật của Chi.
When:  Chi dùng URL grant G-77 của Bình để review submission-19.
Then:  API từ chối.
And:   submission state/version không đổi.
And:   không có SubmissionReviewed event/job.

Given: Bình đăng nhập, G-77 active, An còn quyền trên course-42.
When:  Bình review submission-19.
Then:  API kiểm tra grant binding và resource.
And:   chỉ field được phép được cập nhật.
And:   audit ghi actualActor=Bình, authorityFrom=An.

Given: Bình được Permit ở controller.
When:  Admin revoke G-77 trước DB commit.
Then:  transaction guard từ chối/conflict theo policy.
And:   không cập nhật submission hoặc phát event thành công.

Given: Grant G-77 đã expired, queue vẫn còn job cũ.
When:  Worker bắt đầu chạy.
Then:  Worker không dùng service account để bypass grant.
And:   không xuất/ghi dữ liệu ngoài scope.

Given: Bình ở tenant-A, client thay submissionId sang tenant-B.
When:  API tải resource authoritative.
Then:  Deny/404 đúng contract; tài nguyên B không đổi.
```

## 26. Concurrency, policy rollout và coverage

### Test TOCTOU bằng barrier

Dùng test hook hoặc barrier để dừng request sau PDP Permit:

```text
Request A: Resolve -> PDP Permit -> [barrier] -> Guarded write
Request B:                         revoke grant / remove An role
Expected:                                             no commit
```

Không phụ thuộc `sleep(100)`; yêu cầu transaction guard phải thực sự kiểm tra nguồn quyền tại thời điểm commit theo consistency contract. Nếu không thể bảo đảm thu hồi tức thì, báo cáo phải nêu rõ độ trễ hiệu lực và các action chịu ảnh hưởng.

### Khi policy thay đổi

Một policy version mới có thể cấm delegate `course:review_submission` cho nhóm chưa có khóa đào tạo. Grant cũ được xử lý ra sao? Cần rule migration hoặc tái kiểm tra policy, không âm thầm giữ mọi grant cũ được phép nếu nền tảng vừa thu hồi delegation do rủi ro.

### Coverage không chỉ theo URL

Nên kiểm tra:

- REST v1/v2, GraphQL, RPC, WebSocket, worker, batch và admin CLI có cùng action semantics.
- Direct actor và delegated actor được phân biệt trong policy và audit.
- Positive control (Bình hợp lệ có thể review).
- Negative identity spoof (Chi dùng grant của Bình).
- Wrong tenant/resource/action.
- Delegator/delegatee revocation, policy/role changes.
- Token audience/issuer/expiry/scope và gateway header trust.
- Multiple grants cùng user, chọn đúng grant và không hợp nhất bừa quyền.
- Chain redelegation bị cấm hoặc có kiểm soát.
- Không có side effects DB/outbox/job/file/email sau Deny.
- Cache không tái dùng Permit sai actor/tenant/resource/grant.
- Đường cấp/sửa grant có authorization riêng, không mass assignment.

## 27. Bài tập thực hành

Một nền tảng giáo dục dùng nhiều tenant có:

```text
Tenant A:
  Giảng viên An: teacher, assigned course-42, được quyền delegate review
  Trợ giảng Bình: active member, chưa có review permission trực tiếp
  Trợ giảng Chi: active member, không được nhận grant
  course-42: review_open
  submission-19: submitted

Tenant B:
  course-99: review_open
  Bình: không có membership active

Grant G-77:
  delegator=An
  delegatee=Bình
  tenant=A
  resource=course-42
  action=course:review_submission
  validFrom=01/12
  expiresAt=08/12
  allowRedelegation=false
```

Thực hành:

1. **Vẽ sơ đồ identity:** nêu authenticated actor, delegator, delegatee, authority source, resource và workload khi có worker.
2. **Mô hình grant:** xây schema có canonical principal IDs, tenant, action/resource, validity, status/revision, issuer và policy version.
3. **Thiết kế PIP:** nguồn nào chứng minh actor, membership Bình, quyền gốc An, quyền delegate, resource và grant?
4. **Viết PDP:** chỉ Permit khi đúng identity binding, action, tenant, course/submission, hiệu lực và ABAC.
5. **Thiết kế PEP:** REST handler và domain service phải kiểm tra gì? Có thể cho client gửi `X-Act-As` hoặc `isDelegated=true` như bằng chứng không?
6. **Thiết kế token:** nêu cách verify issuer, audience, expiry, subject/actor semantics, scope và chống sao chép quyền An ngoài grant.
7. **Thiết kế worker:** ghi riêng workload identity, người thật thực hiện và nguồn quyền. Quyết định ra sao nếu grant revoked trước lúc job chạy?
8. **Viết ít nhất 12 ca test:** Bình hợp lệ, Chi giả mạo, thiếu authn, sai course, sai tenant, finalize grade, expired/revoked, An mất quyền, Bình rời tenant, gateway header giả, PIP lỗi và TOCTOU.
9. **Thiết kế audit:** actor Bình, authority An, grant G-77, policy version, action, resource, PDP decision, execution outcome.
10. **Mở rộng:** nếu cho Bình ủy quyền tiếp Chi, làm sao giới hạn depth, action scope, expiry và kiểm tra từng hop trong chain?

### Câu hỏi tự đánh giá

**Tình huống:** Bình đăng nhập bằng tài khoản của mình và gửi `X-Act-As: user:An` tới endpoint `grade:finalize`. API kiểm tra An có quyền chốt điểm rồi ghi lại thao tác với `actorId=An`, không kiểm tra grant nào được phát hành cho Bình.

**Đáp án:** Đây là lỗi **giả mạo danh tính được ủy quyền và leo thang quyền**. Header không chứng minh Bình được An ủy quyền; endpoint cũng dùng quyền gốc của An cho action không được cấp. Hệ thống phải giữ `actualActor=Bình`, xác thực Bình, kiểm chứng grant gắn Bình–An–action–resource–tenant–time và kiểm tra action có delegable không. Vì không có grant `grade:finalize` hợp lệ, phải Deny, không cập nhật điểm và audit ghi request bị từ chối đúng actor.

## Ghi nhớ

**Delegate identity là danh tính bên thực sự nhận và sử dụng quyền được ủy quyền**, không phải một tài khoản giả danh delegator. Trong mọi request, cần biết **ai thực sự thao tác, thay mặt ai, dựa trên grant nào**. Authentication chứng minh actor; delegation authorization chứng minh nguồn thẩm quyền, action, resource, tenant và điều kiện hiện hành.

Thiết kế an toàn phải giữ **canonical actor identity, delegator authority, delegatee binding, grant scope/expiry/revocation, quyền delegable, tenant/object/field constraints, PIP–PDP–PEP, transaction guard, audit cả human và workload**, cùng kiểm thử chống spoofing, re-delegation, TOCTOU và confused deputy. **Không có grant và Permit hợp lệ thì không được thực thi action dù actor đã đăng nhập hoặc service có credential mạnh.**
