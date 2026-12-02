# Member relationship: quan hệ thành viên trong Relationship-Based Access Control

## Mục tiêu học tập

Trong **Relationship-Based Access Control (ReBAC)**, quyền truy cập phụ thuộc vào **mối quan hệ giữa chủ thể và tài nguyên** hoặc những quan hệ được nối qua các đối tượng trung gian. Ví dụ một giảng viên có quyền sửa khóa học vì họ là **thành viên nhóm biên tập được liên kết với khóa học đó**, chứ không chỉ vì tài khoản có một cờ `isEditor=true`.

**Member relationship** là quan hệ **“chủ thể là thành viên của tổ chức, nhóm, không gian làm việc, khóa học hoặc tập đối tượng nào?”**. Quan hệ đó có thể tạo nền tảng cho quyền trực tiếp hoặc quyền được suy ra qua một đường đi trong đồ thị. Tuy nhiên, **thành viên không mặc định đồng nghĩa có tất cả quyền**: chính sách vẫn phải xác định quan hệ `member` mang ý nghĩa gì, được kế thừa qua đâu, đang có hiệu lực không và action nào được cho phép.

Bài thuộc chương **Relationship-based** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết hợp mô hình **subject–action–resource–context**, phân biệt xác thực với phân quyền, RBAC/ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

Sau khi học, bạn có thể:

1. Giải thích quan hệ thành viên trong ReBAC và phân biệt với **role assignment, ownership, ACL** và enrollment.
2. Mô hình hóa trực tiếp và gián tiếp bằng **relationship tuple** hoặc bảng liên kết, kể cả **group membership** và userset.
3. Xây dựng quy tắc `viewer`, `editor`, `owner` từ quan hệ có ý nghĩa rõ ràng, không giả định mọi quan hệ đều được phép truyền quyền.
4. Giữ **tenant boundary**, trạng thái lời mời, thời hạn và vòng đời thu hồi của membership.
5. Thực thi membership-based policy qua **PIP–PDP–PEP** và bảo vệ tính nhất quán ở thời điểm ghi.
6. Viết truy vấn SQL, mã TypeScript minh họa và ma trận kiểm thử chống BOLA/IDOR, lộ dữ liệu, leo thang quyền và cache sai.
7. Phân tích hiệu ứng của việc thêm/xóa quan hệ, nhóm lồng nhau và các đường API/worker gọi chức năng nhạy cảm.

## 1. Từ role đến relationship: vì sao cần “member”?

Xét nền tảng đào tạo nhiều tenant có:

- Tenant A quản lý nhiều khóa học.
- Nhóm `editorial-team-A` gồm các biên tập viên phụ trách nội dung.
- Khóa học `course-42` cấp quyền biên tập cho **thành viên đang hoạt động** của nhóm `editorial-team-A`.
- Học viên được xem khóa học khi có quan hệ ghi danh `enrolled` và khóa học được phép học.
- Người quản lý học vụ có thể duyệt một số course được giao, không phải mọi course trong tenant.

Nếu chỉ gắn role toàn tenant `editor` cho mọi người trong nhóm, một người có thể vô tình chỉnh sửa tất cả khóa học của tenant A. ReBAC biểu diễn chính xác **tài nguyên nào đang liên kết với nhóm nào**.

```text
user:an
    │ member
    ▼
group:editorial-team-A
    │ được cấp relation editor
    ▼
course:course-42
    │ thuộc
    ▼
tenant:tenant-A
```

Đường đi này không tự tạo quyền nếu policy không nói rằng **member của nhóm editor được quyền update content trên course**. Các cạnh cần có semantics rõ ràng; không phải mọi đường đi trong graph đều có nghĩa là `Permit`.

### Phân biệt ba câu hỏi

| Câu hỏi | Quan hệ hoặc thuộc tính | Ý nghĩa |
| --- | --- | --- |
| User có thuộc tenant A? | `tenant:A#member@user:an` | Là điều kiện membership theo tổ chức |
| User có thuộc nhóm biên tập? | `group:edit-A#member@user:an` | Thành viên của group |
| Group được quyền gì trên course? | `course:42#editor@group:edit-A#member` | Thành viên group có thể được suy ra relation editor trên course |

Cả ba đều có thể cần để quyết định `course:update_content`. Chỉ có cạnh thứ nhất **không** chứng minh user được sửa mọi course trong tenant.

## 2. Member relationship là một cạnh có ngữ nghĩa

Một relationship có thể được viết dạng:

```text
subject --relation--> object

user:an       --member--> tenant:A
user:an       --member--> group:edit-A
group:edit-A  --editor--> course:42  (diễn giải quan hệ cấp theo userset)
user:binh     --owner-->  course:42
```

Trong nhiều hệ thống ReBAC, cách biểu diễn tuple thường theo dạng:

```text
object#relation@subject
```

Ví dụ:

```text
tenant:tenant-A#member@user:an
group:editorial-team-A#member@user:an
course:course-42#editor@group:editorial-team-A#member
course:course-42#owner@user:binh
```

Ý nghĩa của tuple `course:course-42#editor@group:editorial-team-A#member` là: **userset gồm những member của group được đưa vào quan hệ editor của course**. Đây là ví dụ cú pháp mô hình hóa theo tư duy ReBAC/Zanzibar-like, không khẳng định mọi thư viện dùng cú pháp giống nhau.

### Relation không tự bằng permission

Một quan hệ `member` phải được **định nghĩa** trong policy:

```text
course.viewer =
  direct course.viewer
  OR course.editor
  OR course.owner

course.editor =
  direct course.editor
  OR member của group được gán editor trên course

course.update_content =
  course.editor
  AND course.status == draft
  AND actor có membership tenant hợp lệ
```

Phép `OR` hoặc `AND` trong ví dụ là **quy tắc chính sách được định nghĩa**, không phải thuộc tính mặc định của mọi graph.

## 3. Member relationship, RBAC, ABAC, ACL và ownership

| Cơ chế | Trọng tâm | Ví dụ |
| --- | --- | --- |
| **RBAC** | User được gán role, role có permission | `teacher` có khả năng `course:grade` |
| **ABAC** | Điều kiện theo thuộc tính subject/resource/context | Chỉ grade khi kỳ chấm mở |
| **ReBAC** | Đường quan hệ kết nối subject đến resource | Teacher được phân công khóa học cụ thể |
| **ACL** | Danh sách principal/group được gán quyền trên resource | Course 42 chia sẻ cho user A và group B |
| **Ownership** | Quan hệ owner cụ thể, thường là một relation của ReBAC | Binh là owner course 42 |

Các cơ chế thường **được kết hợp**:

```text
Permit course:update_content nếu:
  user có membership đang hoạt động trong tenant của course
  AND user có effective relation editor/owner trên course
  AND user có permission hành động phù hợp theo policy
  AND course.status == draft
  AND input chỉ thay field nội dung
Ngược lại: Deny
```

Role `editor` toàn tenant có thể được dùng như điều kiện RBAC, nhưng nó **không tự chứng minh** quan hệ với course cụ thể. Ngược lại, có cạnh `course#editor@user` cũng không được vượt các điều kiện tenant, trạng thái và quy trình phê duyệt.

### “Member” khác “Owner”

- **Member:** chủ thể thuộc một tập/tổ chức/nhóm, thường là quan hệ nhiều–nhiều.
- **Owner:** chủ thể có quan hệ sở hữu/quản lý cụ thể với tài nguyên theo nghiệp vụ.
- **Viewer/editor:** quan hệ khả năng truy cập trên resource, có thể nhận trực tiếp hoặc qua userset.
- **Manager/admin:** không nên được suy ra từ “member” trừ khi policy cấp rõ quyền quản lý.

Một member thông thường không nên tự nhiên có `membership:invite`, `membership:assign_role` hoặc `group:manage_members`.

## 4. Quan hệ trực tiếp, quan hệ gián tiếp và userset

### 4.1. Direct membership

Một user có cạnh trực tiếp:

```text
group:edit-A#member@user:an
```

Đây là bằng chứng người dùng nằm trong nhóm (nếu quan hệ còn hiệu lực và nguồn dữ liệu đáng tin).

### 4.2. Indirect membership

Một course cấp quyền editor cho **các member của group**:

```text
course:42#editor@group:edit-A#member
```

User An có effective relation editor trên course 42 **thông qua** quan hệ group member, dù không có cạnh trực tiếp `course:42#editor@user:an`.

### 4.3. Nhiều đường đi

Một user có thể nhận relation viewer từ:

- Được share trực tiếp trên course.
- Là member một group có relation viewer.
- Có relation editor mà policy khai báo editor bao gồm viewer.
- Là owner và policy khai báo owner có quyền xem.

**Không nên đếm trùng quyền**: effective relation có thể được biểu diễn bằng một tập.

### Sơ đồ ReBAC

```mermaid
flowchart LR
    A[User An] -->|member| G[Group Editorial A]
    G -->|members granted editor| C[Course 42]
    B[User Bình] -->|owner| C
    H[User Hòa] -->|direct viewer| C
    C -->|belongs to| T[Tenant A]
    A -->|active member| T
    B -->|active member| T
    H -->|active member| T
```

Sơ đồ cho thấy một quan hệ group có thể tạo quyền trên nhiều course, nhưng **không có cạnh group–course thì membership nhóm không tự cấp quyền trên course**.

## 5. Không tự suy quyền từ mọi đường đi trong graph

ReBAC không có nghĩa “nếu kết nối được thì được phép”. Cần khai báo rõ **những đường đi được chấp nhận**.

Ví dụ:

```text
user:an --member--> tenant:A
course:42 --belongs_to--> tenant:A
```

Hai đường cùng đến tenant A **không** đủ để kết luận An được sửa course 42. Nếu một policy quy định tenant member được đọc course công khai, đó là quy tắc riêng có điều kiện visibility. Không thể suy mọi tenant member là editor.

Một lỗi tương tự xảy ra khi graph gồm:

```text
user:an member group:edit-A
group:edit-A member parent-group:staff-A
parent-group:staff-A editor course:42
```

Nếu policy hỗ trợ membership **bắc cầu** và an toàn, An có thể nhận relation editor qua hai group. Nếu policy không hỗ trợ nested group, đường này **không có hiệu lực**. Engine không được tự kết nối mọi loại cạnh hay giải thích relation `member` theo nhiều nghĩa không thống nhất.

### Định nghĩa semantics trước khi triển khai

Cần trả lời:

1. Relation nào được khai báo trên loại object nào?
2. Relation nào được quyền **rewrite** thành relation khác?
3. Có cho phép **group userset** làm subject của grant không?
4. Có cho phép group lồng nhau không, độ sâu giới hạn bao nhiêu?
5. Có yêu cầu tenant membership riêng với mọi người được share không?
6. Một relation có thể có thời hạn hoặc điều kiện ABAC gì?
7. Khi nguồn dữ liệu thiếu hoặc graph bị lỗi, phải Deny/fail closed như thế nào?

## 6. Multi-tenant: membership không vượt qua ranh giới tổ chức

Một user có thể thuộc nhiều tenant:

```text
user:an:
  tenant-A -> active member
  tenant-B -> invited, chưa accepted
  tenant-C -> không có membership
```

Khi user truy cập `course-42` thuộc tenant A, PEP/PDP phải kiểm tra **membership tenant A** và relation liên quan tới course 42. Không được lấy role hoặc group ở tenant A để mở course tenant B.

### Những ràng buộc nhất quán

| Dữ liệu | Điều kiện |
| --- | --- |
| `course.tenantId` | Lấy từ resource repository, không tin body |
| `group.tenantId` | Lấy từ group service/store |
| `group_membership.tenantId` | Phải khớp tenant của group |
| `course_grant.tenantId` | Phải khớp tenant của course |
| User membership | Phải đang có hiệu lực tại tenant áp policy |
| Delegated relationship | Cần định nghĩa rõ khi liên kết xuyên tenant được phép |

**Không đưa tenant ID client gửi làm chứng cứ rằng user có quyền ở tenant đó.** Path hoặc header có thể chỉ là nơi user yêu cầu truy cập; nguồn có thẩm quyền về tenant của resource là backend.

### Trường hợp chia sẻ xuyên tenant

Một số sản phẩm thật có chức năng cộng tác liên tổ chức. Khi đó có thể có `external_collaborator`, invitation hoặc guest capability. Không nên dùng mẹo bỏ tenant check; hãy khai báo **mô hình ngoại lệ tường minh** với action, quan hệ, scope, thời hạn và kiểm toán phù hợp.

Trong bài này, các ví dụ mặc định **không hỗ trợ chia sẻ xuyên tenant**, để người học nhận diện ranh giới an toàn cơ bản.

## 7. Vòng đời membership: invited, active, suspended, revoked

Quan hệ thành viên có **trạng thái** và thời gian hiệu lực, không phải chỉ là một dòng tồn tại trong database.

```mermaid
flowchart TD
    A[Invited] -->|Accept + verify| B[Active]
    A -->|Expire / reject| E[Expired or rejected]
    B -->|Suspend| C[Suspended]
    C -->|Reactivate after review| B
    B -->|Revoke/leave| D[Revoked]
    C -->|Revoke| D
    D -->|New invitation with authorization| A
```

Một policy đọc membership có thể yêu cầu:

```text
membership.status == active
AND now >= membership.validFrom
AND (membership.expiresAt is null OR now < membership.expiresAt)
AND membership.tenantId == resource.tenantId
```

Trạng thái `invited` không được xem là member đang hoạt động. Một lời mời được gửi đến email không chứng minh người đang cầm link thực sự là chủ tài khoản nhận lời mời.

### Invitation cần được bảo vệ

Khi user được mời vào group/tenant:

- Người mời phải có action `membership:invite` hoặc `group:manage_members` đúng phạm vi.
- Invitation gắn với tenant/group, danh tính hoặc cơ chế chứng minh người nhận, role/quan hệ được đề xuất, TTL và tình trạng sử dụng.
- Token chấp nhận lời mời cần được bảo vệ tính bí mật/toàn vẹn; không dùng như thẻ admin không giới hạn.
- Khi chấp nhận, backend xác minh người nhận, trạng thái, tenant và giới hạn quyền người mời theo policy.
- Không cho một invitation đã revoked/expired hoặc đã dùng được replay để tạo membership mới.
- Audit ai mời, ai chấp nhận, quan hệ nào được tạo và khi nào.

**Không cấp quyền ngay khi chỉ có invitation pending** nếu sản phẩm yêu cầu acceptance. Nếu có quyền xem trước dành cho người được mời, đó phải là một policy tường minh với phạm vi thấp.

## 8. Member relationship và role assignment là hai lớp khác nhau

Một user có thể là thành viên tenant A nhưng giữ nhiều role/relationship:

```text
User An:
  tenant A member=active
  group edit-A member=active
  course 42 editor via group
  course 43 viewer direct
  course 44 no relation
```

| Thao tác | Kết quả minh họa |
| --- | --- |
| Đọc course 42 | Có thể Permit vì editor được policy cho read |
| Sửa nội dung course 42 | Có thể Permit nếu draft và tenant đúng |
| Sửa nội dung course 43 | Deny vì chỉ viewer |
| Đọc/sửa course 44 | Deny trừ khi có chính sách khác như nội dung public |
| Gán role của user khác trong tenant A | Deny nếu không có action admin riêng |

**Membership tenant** là điều kiện phạm vi; **relation editor trên course** là quyền ứng viên ở cấp tài nguyên. **Role publisher** có thể là điều kiện bổ sung cho `course:publish`. Các lớp có thể kết hợp theo ABAC, không nên gộp tất cả vào một boolean `isMember`.

### Group membership cũng khác role hierarchy

Role hierarchy biểu thị một role senior kế thừa permission của junior. Group hierarchy biểu thị thành viên của nhóm có thể được suy ra là thành viên nhóm cha **nếu policy có định nghĩa**. Hai loại kế thừa không phải một.

Ví dụ group `curriculum-team` có quyền editor trên course 42. Không vì thế role `tenant_admin` tự kế thừa quyền editor nếu không có policy riêng.

## 9. Thiết kế relationship tuple và nguồn sự thật

Có thể dùng mô hình khái niệm:

```text
RelationshipTuple:
  tenantId
  objectType, objectId
  relation
  subjectType, subjectId, subjectRelation?
  status, validFrom, expiresAt
  version, createdBy, policyVersion
```

Đối với một grant trực tiếp:

```json
{
  "tenantId": "tenant-A",
  "objectType": "course",
  "objectId": "course-42",
  "relation": "viewer",
  "subjectType": "user",
  "subjectId": "user-17",
  "status": "active",
  "version": 3
}
```

Đối với grant theo group userset:

```json
{
  "tenantId": "tenant-A",
  "objectType": "course",
  "objectId": "course-42",
  "relation": "editor",
  "subjectType": "group",
  "subjectId": "editorial-team-A",
  "subjectRelation": "member",
  "status": "active",
  "version": 7
}
```

Cấu trúc JSON chỉ minh họa một format lưu trữ; không phải chuẩn API ReBAC. Một số engine dùng tuple không chứa status/TTL, các điều kiện này có thể được mô hình hóa thành caveat hoặc kiểm tra trong PDP/PEP.

### Dữ liệu relationship phải có thẩm quyền

- User không được tự gửi `isMember=true` hoặc tuple mới trong body để chứng minh quyền.
- Group membership phải được đọc từ group/membership store tin cậy.
- Resource ownership và tenant phải đến từ resource repository.
- Quyền tạo/sửa/xóa cạnh phải được kiểm soát bằng action quản trị.
- Khi đổi policy, cần xác định relation semantics theo phiên bản nào có hiệu lực.

**Database có thể chứa dữ liệu sai** nếu một endpoint mass assignment cho chỉnh `tenantId`/`role`. Vì vậy phải bảo vệ **đường ghi quan hệ** chứ không chỉ tin mọi dữ liệu đã được lưu.

## 10. SQL schema minh họa cho membership và course grants

Một thiết kế quan hệ tương đối đơn giản:

```sql
CREATE TABLE tenant_memberships (
    tenant_id       TEXT NOT NULL,
    user_id         TEXT NOT NULL,
    status          TEXT NOT NULL,
    version         BIGINT NOT NULL,
    expires_at      TIMESTAMP NULL,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE group_memberships (
    tenant_id       TEXT NOT NULL,
    group_id        TEXT NOT NULL,
    user_id         TEXT NOT NULL,
    status          TEXT NOT NULL,
    version         BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, group_id, user_id)
);

CREATE TABLE course_relations (
    tenant_id       TEXT NOT NULL,
    course_id       TEXT NOT NULL,
    relation        TEXT NOT NULL,
    subject_kind    TEXT NOT NULL, -- user hoặc group
    subject_id      TEXT NOT NULL,
    status          TEXT NOT NULL,
    version         BIGINT NOT NULL,
    PRIMARY KEY (
      tenant_id, course_id, relation, subject_kind, subject_id
    )
);
```

Đây là **sơ đồ minh họa**, chưa phải migration production. Cần thêm khóa ngoại/composite FK bảo vệ nhất quán tenant của course/group, check constraints cho status/relation/kind, index phục vụ truy vấn, lifecycle metadata và cơ chế nhất quán của hệ thống. Không để tên user/group trùng tenant trở thành lý do liên kết nhầm.

### Truy vấn quan hệ hiệu lực qua group — một cấp

```sql
SELECT DISTINCT cr.relation
FROM course_relations AS cr
WHERE cr.tenant_id = :trusted_tenant_id
  AND cr.course_id = :course_id
  AND cr.status = 'active'
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS tm
      WHERE tm.tenant_id = cr.tenant_id
        AND tm.user_id = :authenticated_user_id
        AND tm.status = 'active'
        AND (
          tm.expires_at IS NULL
          OR tm.expires_at > :trusted_now
        )
  )
  AND (
      (
          cr.subject_kind = 'user'
          AND cr.subject_id = :authenticated_user_id
      )
      OR
      (
          cr.subject_kind = 'group'
          AND EXISTS (
              SELECT 1
              FROM group_memberships AS gm
              WHERE gm.tenant_id = cr.tenant_id
                AND gm.group_id = cr.subject_id
                AND gm.user_id = :authenticated_user_id
                AND gm.status = 'active'
          )
      )
  );
```

Query **chưa** kiểm tra course thực sự thuộc tenant đó, nếu bảng course relations không có composite FK vững chắc; cần kiểm tra source-of-truth course. Query cũng chưa hỗ trợ group lồng nhau, TTL group/course relation, trạng thái khóa học hay role riêng để sửa/publish. Phải bổ sung những điều kiện đó ở source dữ liệu/policy trước khi dùng kết quả làm căn cứ Permit.

### Đừng suy role từ COUNT

Một query chỉ thấy `COUNT(group_memberships)>0` chứng minh user có một group membership nào đó, **không chứng minh nhóm ấy được cấp relation cụ thể trên course đang yêu cầu**. Phải gắn group, grant, course và tenant trong cùng phép kiểm tra.

## 11. Userset, nhóm lồng nhau và kiểm soát độ sâu

Nhiều hệ thống cho phép group chứa group:

```text
user:an member group:team-1
group:team-1 member group:department-A
group:department-A userset được cấp viewer trên course:42
```

Việc member của group con có được xem là member của group cha không là **quy tắc được khai báo**; không phải thuộc tính tự nhiên của tên `member`.

### Ba rủi ro

1. **Chu trình:** group A chứa group B và B chứa A, làm thuật toán duyệt vô hạn hoặc hiệu lực mở rộng sai.
2. **Độ sâu/khối lượng:** nhiều group lồng nhau khiến truy vấn quá tốn kém; timeout không được đổi thành Allow.
3. **Vượt tenant:** group A của tenant A được nhúng vào group B tenant B ngoài chính sách.

### Thuật toán minh họa an toàn

```text
resolveGroupMembership(user, tenant, targetGroup):
  visited = set()
  queue = group memberships trực tiếp đã xác minh của user trong tenant

  while queue not empty:
    g = dequeue()
    if g in visited: continue
    visited.add(g)

    if g == targetGroup: return true

    // Chỉ nếu policy cho phép nested groups:
    for parent in verifiedActiveParentGroups(g, tenant):
        enqueue(parent)

    if traversal exceeds configured safety bound:
        return Indeterminate (không Permit)

  return false
```

Visited set giúp tránh duyệt lặp. Cấu hình graph cũng nên cấm chu trình khi thêm cạnh, và giám sát các truy vấn quá sâu. Độ sâu tối đa là **giới hạn an toàn/hiệu năng**, không phải lý do tự bỏ qua những quan hệ chưa xác minh.

Khi graph thiếu dữ liệu hoặc PIP timeout, **không coi phần graph chưa kiểm tra là membership hợp lệ**. Nếu kết quả có thể bị ảnh hưởng, PEP phải fail closed.

## 12. Xác định quyền từ member relationship: policy mẫu

Giả sử chính sách sản phẩm như sau:

- `course:read`: user có relation `viewer`, `editor` hoặc `owner` trên course, đồng thời là thành viên tenant hiện hành.
- `course:update_content`: relation `editor` hoặc `owner`, course ở trạng thái `draft`, đúng tenant.
- `course:manage_shares`: chỉ relation `owner` trực tiếp, không mặc nhiên cho mọi editor hoặc admin.
- `course:publish`: yêu cầu role publisher trong tenant **và** relation `publisher`/assignment trên course, approval hợp lệ. Không suy từ editor.
- `course:read_public`: có policy riêng nếu course thực sự công khai, kể cả anonymous; không suy membership.

| Chủ thể/quan hệ | Action | Course/context | Kỳ vọng |
| --- | --- | --- | --- |
| User có viewer trực tiếp | `course:read` | Cùng tenant | Có thể Permit |
| User qua member group có editor grant | `course:update_content` | Draft cùng tenant | Có thể Permit |
| User qua group editor | `course:update_content` | Published | Deny theo mẫu |
| User tenant member không grant | `course:update_content` | Course bất kỳ | Deny |
| User group member nhưng group không liên kết course | `course:read` | Course 42 | Deny trừ policy khác |
| User có owner trực tiếp | `course:manage_shares` | Course cùng tenant | Có thể Permit |
| User tenant A có viewer relation ở course tenant B | `course:read` | B không có membership hợp lệ | Deny |
| User có invite pending vào group editor | `course:update_content` | Draft | Deny |

Đây là **policy minh họa**. Những rule về owner/editor/publisher có thể khác nhau giữa sản phẩm; cần tài liệu hóa trước khi triển khai và test.

## 13. TypeScript: tính quan hệ hiệu lực từ dữ liệu tin cậy

### 13.1. Các kiểu và contract nguồn dữ liệu

```ts
type Relation = "viewer" | "editor" | "owner";
type Action =
  | "course:read"
  | "course:update_content"
  | "course:manage_shares";

type VerifiedUser = {
  userId: string;   // Lấy từ session đã xác thực.
};

type TenantMember = {
  tenantId: string;
  userId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  expiresAtMs: number | null;
  revision: number;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

type CourseGrant = {
  tenantId: string;
  courseId: string;
  relation: Relation;
  subjectKind: "user" | "group";
  subjectId: string;
  status: "active" | "revoked";
  expiresAtMs: number | null;
};

type RelationshipSnapshot = {
  tenantMember: TenantMember | null;
  groupIds: ReadonlySet<string>;  // Active groups cùng tenant.
  grants: readonly CourseGrant[];
  graphRevision: number;
};

type RelationshipContext = {
  userId: string;
  tenantId: string;
  course: Course;
  effectiveRelations: ReadonlySet<Relation>;
  graphRevision: number;
};
```

`RelationshipSnapshot` là dữ liệu **do backend PIP/repository tin cậy tải**, không do client tự cung cấp. Với hệ thống có nested group, `groupIds` phải là tập membership đã được giải quyết theo graph semantics, giới hạn và tenant đúng; ví dụ hiện tại giả định chỉ direct group membership.

### 13.2. Resolve membership và grant

```ts
async function loadCourseRelationshipContext(
  user: VerifiedUser,
  requestedTenantId: string,
  courseId: string,
): Promise<RelationshipContext | null> {
  const course = await courseRepo.findById(courseId);
  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  // API phải trả snapshot nhất quán hoặc cung cấp version
  // có thể được kiểm tra lại ở điểm thực thi.
  const snapshot: RelationshipSnapshot =
    await relationshipRepo.loadForUserAndCourse({
      userId: user.userId,
      tenantId: course.tenantId,
      courseId: course.id,
    });

  const member = snapshot.tenantMember;
  const evaluatedAtMs = Date.now();
  if (
    !member ||
    member.status !== "active" ||
    member.userId !== user.userId ||
    member.tenantId !== course.tenantId ||
    (member.expiresAtMs !== null &&
      member.expiresAtMs <= evaluatedAtMs)
  ) {
    return null;
  }

  const effective = new Set<Relation>();
  for (const grant of snapshot.grants) {
    if (
      grant.status !== "active" ||
      grant.tenantId !== course.tenantId ||
      grant.courseId !== course.id ||
      (grant.expiresAtMs !== null &&
        grant.expiresAtMs <= evaluatedAtMs)
    ) {
      continue;
    }

    if (grant.subjectKind === "user" &&
        grant.subjectId === user.userId) {
      effective.add(grant.relation);
    }

    if (grant.subjectKind === "group" &&
        snapshot.groupIds.has(grant.subjectId)) {
      // Trong policy ví dụ owner phải gắn trực tiếp vào user.
      if (grant.relation !== "owner") {
        effective.add(grant.relation);
      }
    }
  }

  return {
    userId: user.userId,
    tenantId: member.tenantId,
    course,
    effectiveRelations: effective,
    graphRevision: snapshot.graphRevision,
  };
}
```

Resolver cố định tenant theo **resource authoritative**, xác minh user/tenant trong membership và chỉ sử dụng grant khớp course/tenant. Một relation `owner` qua group được **loại khỏi chính sách ví dụ**, vì quản lý quyền chia sẻ là hành động nhạy cảm và chỉ owner user trực tiếp được phép.

**Quan trọng:** việc bỏ qua grant sai tenant trong vòng lặp không nên thay thế validation dữ liệu và cảnh báo nguồn lỗi. Repository phải bảo vệ tính toàn vẹn khi tạo quan hệ; nếu graph/PIP trả dữ liệu không thể xác minh, hệ thống cần trả lỗi hoặc Deny, không tự coi dữ liệu mâu thuẫn là quyền hợp lệ.

### 13.3. PDP: từ relation sang action

```ts
type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };

function decideCourseAction(
  ctx: RelationshipContext,
  action: Action,
): Decision {
  // Context chỉ dùng cho tài nguyên đã được verify từ backend.
  if (ctx.tenantId !== ctx.course.tenantId) {
    return { effect: "Deny", reason: "WRONG_TENANT" };
  }

  const relations = ctx.effectiveRelations;
  const isOwner = relations.has("owner");
  const isEditor = relations.has("editor");
  const isViewer = relations.has("viewer");

  switch (action) {
    case "course:read":
      return (isOwner || isEditor || isViewer)
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_RELATED" };

    case "course:update_content":
      return (ctx.course.status === "draft" &&
          (isOwner || isEditor))
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_EDITOR_OR_DRAFT" };

    case "course:manage_shares":
      return isOwner
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_OWNER" };

    default:
      return { effect: "Deny", reason: "UNKNOWN_ACTION" };
  }
}
```

Hàm pure không thể tự kiểm tra membership có thật không: nó dựa vào **contract** rằng `RelationshipContext` được tạo bởi resolver tin cậy. Nếu một controller cho client tạo `ctx.effectiveRelations` thì PDP bị giả mạo. Bảo vệ đường tạo context quan trọng không kém logic policy.

### 13.4. PEP tại endpoint

```ts
async function updateCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const user = await authn.requireVerifiedUser(req);
  if (!user) return res.sendStatus(401);

  const patch = parseContentOnlyPatch(req.body);
  // Chỉ title/description, cấm ownerId, status, tenantId.
  if (!patch.ok) return res.sendStatus(400);

  let ctx: RelationshipContext | null;
  try {
    ctx = await loadCourseRelationshipContext(
      user,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    await auditAuthzUnavailable(req, "RELATION_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseAction(ctx, "course:update_content");
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:update_content");
    return res.sendStatus(403);
  }

  // Repository PHẢI giữ điều kiện membership, group relation,
  // course tenant, status, version và graph revision tại lúc ghi.
  const result = await courseRepo.updateContentWithRelationGuards({
    actorId: ctx.userId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    requiredAction: "course:update_content",
    expectedCourseVersion: ctx.course.version,
    expectedGraphRevision: ctx.graphRevision,
    patch: patch.value,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditApplied(req, "course:update_content", ctx.course.id);
  return res.sendStatus(204);
}
```

Các hàm repository, parser, authn, audit và kiểu HTTP trong ví dụ là **interface minh họa**. Tên `updateContentWithRelationGuards` hoặc việc truyền `expectedGraphRevision` **không bảo đảm đã kiểm tra quyền**: implementation thực tế phải tái kiểm tra những thuộc tính cần thiết trong transaction hoặc mô hình nhất quán phù hợp.

## 14. Đọc quan hệ ở PIP, quyết định ở PDP, chặn ở PEP

Một kiến trúc ReBAC có thể dùng graph service chuyên biệt hoặc query relational database. Logic quan trọng vẫn như nhau:

```mermaid
sequenceDiagram
    participant U as User
    participant P as API / PEP
    participant R as PIP / Relationship store
    participant D as PDP / ReBAC check
    participant S as Course service
    U->>P: PATCH course content
    P->>P: Authn + action + validation
    P->>R: Load course, tenant membership, relations
    R-->>P: Trusted snapshot + revision
    P->>D: subject/action/resource/context
    alt Permit hợp lệ
        D-->>P: Permit
        P->>S: Guarded update
        S-->>P: Updated or Conflict/Denied
    else Deny hoặc không đánh giá được
        D-->>P: Deny / Indeterminate
        P-->>U: Từ chối hoặc lỗi phù hợp
    end
```

**PIP** trả các thuộc tính/quan hệ có nguồn tin cậy. **PDP** tính hiệu lực permission. **PEP** phải kiểm tra quyết định và thực thi đúng giới hạn. **PAP** quản lý định nghĩa relation, rewrite rules, quyền gán/xóa cạnh và phiên bản policy.

Không nên chỉ chạy ReBAC ở UI để ẩn nút: REST, GraphQL, RPC, worker và download gateway đều phải áp quyền chức năng/đối tượng phù hợp.

## 15. Bảo vệ đường ghi quan hệ: ai được thêm hoặc xóa member?

Một lỗ hổng nguy hiểm là user không có quyền `course:update_content` nhưng có thể **tự thêm mình vào group editor** hoặc tạo grant `course#editor@user` qua API không được bảo vệ.

Các action quản trị quan hệ nên riêng biệt:

```text
tenant:invite_member
tenant:activate_member
tenant:revoke_member

group:add_member
group:remove_member
group:manage_nested_groups

course:share_viewer
course:grant_editor
course:revoke_access
course:transfer_owner
```

Với hành động `group:add_member`, server phải kiểm tra:

1. Actor có permission quản lý **đúng group trong tenant này** không?
2. Group và target user thuộc tenant/namespace phù hợp không?
3. Quan hệ đích `member` có làm mở quyền trên nhiều course đang được chia sẻ cho group không?
4. Có cần approval, MFA, invitation acceptance hoặc giới hạn thời hạn không?
5. Có được phép tự thêm bản thân, thêm service principal hoặc nhóm lồng nhau không?
6. Khi thêm/xóa cạnh, cache và graph revision được cập nhật thế nào?

### Relationship grant là đặc quyền có thể lan truyền

Ví dụ group `edit-A` đang có editor grant ở 20 course. Thêm user vào group có thể cấp quyền biên tập **cả 20 course**, không chỉ quyền “tham gia chat nhóm”. Cần phân tích **effective permissions trước/sau** khi thao tác quản lý member.

Tương tự, thêm cạnh `course#editor@group#member` có thể cấp quyền cho toàn bộ thành viên nhóm, kể cả những người gia nhập sau đó. Đây là **thay đổi policy cấp quyền**, cần review và audit.

### Tránh self-escalation

Một user có `group:read` không được dùng cùng endpoint với payload `{"membershipRole":"admin"}` để nhận `group:manage_members`. Phải có input allowlist, action cụ thể, quyền grant đích và transaction guard.

## 16. Consistency, cache và thời điểm thu hồi membership

Quan hệ thay đổi rất thường xuyên:

```text
t0: An đang là member group edit-A.
t1: PDP thấy editor relation, trả Permit.
t2: Admin remove An khỏi edit-A.
t3: Request cũ vẫn ghi nội dung course-42.
```

Nếu hệ thống yêu cầu thu hồi có hiệu lực trước `t3`, thao tác này phải bị chặn. Đây là **TOCTOU — time-of-check/time-of-use** giữa đánh giá và thực thi.

### Graph revision và chính sách nhất quán

Một cách tiếp cận là dùng revision/version:

```text
relationship graph revision = 314
course version             = 18
authorization decision      = Permit @ graph 314, course 18

commit check:
  membership/relations còn hợp lệ theo consistency rule
  graph revision không bị thay đổi trái hiệu lực
  course version/status chưa đổi ngoài phạm vi cho phép
```

Nếu role/quan hệ đã bị thu hồi nhưng một instance dùng cache cũ, hệ thống cần có cam kết rõ về **độ trễ thu hồi tối đa** hoặc cơ chế consistency mạnh cho action nhạy cảm. Không khẳng định thu hồi tức thì nếu read replica/cache không bảo đảm.

### Cache key cần đủ binding

Cache permission không nên chỉ có:

```text
key = userId + action
```

vì cùng user có thể được phép `course:update_content` trên course 42 nhưng không được trên course 99. Khóa/cache context phải xét **subject, action, resource, tenant, graph version, role/membership, resource state và những điều kiện ảnh hưởng quyết định**.

Đối với kết quả ReBAC phụ thuộc nhóm, việc xóa một group membership có thể ảnh hưởng quyền ở **nhiều course**. Invalidation cần theo dependency hoặc version đủ rộng.

### Không dùng cache stale vô thời hạn

Nếu relationship service/PIP không khả dụng, hệ thống không được tự chọn một cached `Permit` hết hạn như giải pháp mở quyền mặc định. Với action nhạy cảm, không có Permit đáng tin thì **fail closed** và trả lỗi phù hợp.

## 17. Recursive graph, wildcard và quyền public

Một graph quyền phức tạp có thể chứa:

- Role inheritance theo RBAC.
- Group nesting theo ReBAC.
- Quan hệ owner/editor/viewer được suy ra.
- Tài nguyên có parent: workspace → folder → document.
- Chia sẻ theo group, guest, link hoặc public.

Không nên gom tất cả thành một quy tắc **“có bất kỳ đường path thì Permit”**.

### Quan hệ parent và quyền kế thừa

Ví dụ folder A được cấp viewer cho group G. Document nằm trong folder A **có được thừa hưởng** viewer không? Chỉ khi policy định nghĩa:

```text
document.viewer =
  direct document.viewer
  OR document.parent.viewer
```

Nếu một document được đánh dấu restricted và cần chặn inheritance, policy phải có semantics phù hợp. **Không tự áp parent permission cho mọi loại action** như delete, transfer owner hoặc publish.

### Public access không phải “member của mọi group”

Một nội dung công khai có thể cho anonymous đọc theo action `course:read_public` và `visibility=public`. Không nên tạo một quan hệ `member` giả cho mọi anonymous rồi để nó vô tình kế thừa quyền editor/admin từ graph.

### Wildcard cần review

Một tuple wildcard hoặc policy “all members” có thể rất tiện, nhưng dễ mở quyền rộng khi thêm đối tượng/nhóm mới. Phải kiểm tra **phạm vi, action, hiệu lực và tính nhạy cảm** trước khi dùng.

## 18. Các đường bypass trong REST, GraphQL, worker và batch

ReBAC không chỉ phải đúng ở resolver chính.

| Đường vào | Lỗi có thể xảy ra | Test cần có |
| --- | --- | --- |
| REST course update | Chỉ kiểm tra role editor toàn tenant | User không liên kết course phải bị từ chối |
| REST share member | Không kiểm tra owner/group manager | User thường không tự grant editor |
| GraphQL resolver | Nested field truy vấn trực tiếp không check relation | Viewer không thấy dữ liệu riêng của course khác |
| Batch update | Chỉ kiểm tra course đầu tiên | Mọi course đều được xét relation/tenant |
| Queue worker | Tin `isAuthorized=true` từ message | Worker xác minh ủy nhiệm và graph hiện hành |
| WebSocket message | Chỉ authn ở handshake | Message nhạy cảm check quan hệ khi xử lý |
| RPC nội bộ | Service account có quyền quá rộng | Không hành động thay user thiếu quyền |
| File download | URL/file ID dự đoán được | Kiểm tra owner/group/tenant hoặc capability đúng scope |

### Worker sau khi membership bị thu hồi

Một user có thể yêu cầu export khi còn member của group analyst, rồi rời group trước khi worker chạy. Hệ thống cần chọn quy tắc: **re-evaluate khi chạy**, hoặc **capability giới hạn có TTL/quy tắc thu hồi**, hoặc hủy job. Không dùng status ở thời điểm enqueue như chứng cứ vô hạn.

### Batch có tính nguyên tử hay từng mục?

Nếu request sửa 10 course mà 1 course thuộc tenant khác, cần contract **all-or-nothing** hoặc **per-item outcomes**. Dù chọn cách nào, không được có course trái quyền bị thay đổi và không được tiết lộ đối tượng ngoài scope qua error details.

## 19. Fail closed khi không thể xác định membership

Tùy engine, PDP có thể trả:

| Kết quả | Ý nghĩa | PEP phải làm gì? |
| --- | --- | --- |
| `Permit` | Có quy tắc cho phép và dữ liệu đáng tin | Thực thi kèm obligations và guards |
| `Deny` | Không có quan hệ/quyền cần thiết | Không thực thi |
| `NotApplicable` | Không có policy áp dụng | Không tự Allow |
| `Indeterminate` | Không thể xác định do lỗi/thiếu dữ liệu | Không thực thi |
| Timeout/lỗi PIP | Không có membership/graph đáng tin | Không thực thi, báo lỗi phù hợp |

Ví dụ sai:

```ts
// Sai: khi membership service lỗi thì coi ai cũng là member.
const isMember = await relationships.check(userId, groupId)
  .catch(() => true);

// Sai: chỉ cấm Deny, Indeterminate trở thành Allow.
if (decision?.effect !== "Deny") {
  await updateCourse();
}
```

Không có `Permit` hợp lệ không được gây side effect. Mã `401`, `403`, `404`, `503` tùy nguyên nhân (thiếu xác thực, thiếu quyền, che giấu resource, lỗi hạ tầng); **fail closed không yêu cầu tất cả đều trả 403**.

## 20. Audit member relationship và quyết định cuối cùng

Một bản ghi audit nên giúp giải thích **quyền được suy ra qua quan hệ nào** và **đã thực thi hay bị từ chối**.

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "course:update_content",
  "resourceType": "course",
  "resourceId": "course-42",
  "directMembership": "group:editorial-team-A#member",
  "matchedRelation": "course:course-42#editor",
  "relationshipPath": [
    "group:editorial-team-A#member@user:user-17",
    "course:course-42#editor@group:editorial-team-A#member"
  ],
  "graphRevision": 314,
  "policyVersion": "rebac-v5",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "MEMBERSHIP_REVOKED_BEFORE_WRITE",
  "traceId": "req-abc123"
}
```

Đây là dữ liệu minh họa. Trong ứng dụng nhiều tenant, log đường quan hệ có thể chứa thông tin về tổ chức và thành viên; cần giới hạn người được xem, giữ đúng retention và tránh ghi token/secret hoặc dữ liệu cá nhân quá mức.

**Decision ≠ outcome**: PDP có thể trả Permit rồi transaction phát hiện quyền đã thu hồi và từ chối commit. Audit nên phân biệt các trường hợp đó; không ghi Applied khi DB chưa cập nhật.

### Audit thay đổi graph

Khi thêm hoặc xóa membership, nên ghi:

- Actor thực hiện và action (ví dụ `group:add_member`).
- Tenant, group/course, subject đích và relation.
- Trạng thái trước/sau, thời hạn, revision và policy version.
- Quyết định quyền, approval và kết quả thực thi.
- Số principal/resource bị ảnh hưởng nếu đã làm impact analysis.

## 21. Ma trận kiểm thử membership-based authorization

Thiết lập fixture:

```text
Tenant A:
  user An: active tenant member, active group edit-A member
  user Bình: active tenant member, direct owner course-42
  user Hòa: active tenant member, direct viewer course-42
  user Dũng: active tenant member, không relation course-42
  user Lan: invited vào group edit-A, chưa accepted

  group edit-A: editor grant trên course-42
  course-42: draft, tenant A
  course-43: published, tenant A, không có editor grant cho edit-A

Tenant B:
  course-99: draft, tenant B
  user An: không có active membership tenant B
```

### 21.1. Bảng quyết định

| Chủ thể | Quan hệ và context | Action | Kỳ vọng |
| --- | --- | --- | --- |
| An | Active group edit-A, course 42 draft | `course:read` | Permit |
| An | Active group edit-A, course 42 draft | `course:update_content` | Permit |
| An | Active group edit-A, course 42 draft | `course:manage_shares` | Deny |
| Bình | Direct owner course 42 | `course:manage_shares` | Có thể Permit |
| Hòa | Direct viewer course 42 | `course:update_content` | Deny |
| Dũng | Tenant member nhưng không relation | `course:update_content` | Deny |
| Lan | Invited group, chưa accepted | `course:update_content` | Deny |
| An | Course 43 không có group grant | `course:update_content` | Deny |
| An | Course 42 chuyển published | `course:update_content` | Deny theo policy mẫu |
| An | Course 99 thuộc tenant B | `course:update_content` | Deny |
| An | Group edit-A membership bị revoked | `course:update_content` | Deny theo hiệu lực thu hồi |
| Viewer A | Gọi `group:add_member` trái quyền | Group edit-A | Deny, graph không đổi |
| Viewer A | Gửi `ownerId=me` khi sửa content | Course 42 | Reject, không tự thành owner |
| An | Relationship PIP timeout | Course 42 | Không thực thi, trả lỗi thích hợp |

### 21.2. Unit test trên kết quả quan hệ

```ts
const viewerRelations = new Set<Relation>(["viewer"]);
const editorRelations = new Set<Relation>(["editor"]);
const ownerRelations = new Set<Relation>(["owner"]);

function fixture(relations: ReadonlySet<Relation>): RelationshipContext {
  return {
    userId: "user-17",
    tenantId: "tenant-A",
    course: {
      id: "course-42",
      tenantId: "tenant-A",
      status: "draft",
      version: 18,
    },
    effectiveRelations: relations,
    graphRevision: 314,
  };
}

expect(
  decideCourseAction(fixture(editorRelations), "course:update_content")
    .effect,
).toBe("Permit");

expect(
  decideCourseAction(fixture(viewerRelations), "course:update_content")
    .effect,
).toBe("Deny");

expect(
  decideCourseAction(fixture(ownerRelations), "course:manage_shares")
    .effect,
).toBe("Permit");
```

Unit test của PDP **không chứng minh** repository giải quyết group relation chính xác. Cần test `loadCourseRelationshipContext` với dữ liệu thật/fixture tin cậy, cả tenant và trạng thái membership.

### 21.3. Integration test PEP — không có side effect trái quyền

```text
Given: An là active member group edit-A; group có editor grant course-42
When:  An PATCH nội dung course-42 ở draft
Then:  PEP kiểm tra relation và policy
And:   chỉ field nội dung được cập nhật

Given: Lan mới được mời, chưa active trong group
When:  Lan PATCH nội dung course-42
Then:  API từ chối
And:   course không đổi, không event CourseUpdated

Given: Dũng là tenant member nhưng không có course grant
When:  Dũng gửi PATCH course-42
Then:  API từ chối, không ghi DB

Given: An là group member tenant A
When:  An thử đổi courseId thành course-99 thuộc tenant B
Then:  API từ chối/che giấu resource, course-99 không đổi

Given: Graph PIP đã trả Permit tại revision 314
When:  admin remove An khỏi group trước transaction ghi
Then:  guard từ chối hoặc conflict theo cam kết hiệu lực
And:   không phát event CourseUpdated
```

### 21.4. Những ca graph cần kiểm tra thêm

1. Group A và B cùng cấp viewer: hợp nhất quyền không nhân đôi side effect.
2. Group lồng nhau có chu trình: PAP từ chối hoặc evaluator dừng an toàn.
3. Graph traversal vượt giới hạn: không tự Permit.
4. Grant bị revoke nhưng cache vẫn chứa relation cũ: không cho truy cập quá cam kết thu hồi.
5. Một group thuộc tenant khác có ID tương tự: không thể kết nối nhầm.
6. Xóa tenant membership nhưng còn group membership: không còn quyền theo policy ví dụ.
7. Thêm member vào group đang có nhiều grant: impact analysis cho các course có liên quan.
8. Owner chuyển sang người khác: owner cũ không còn `manage_shares` theo chính sách.
9. Worker dùng service account truy cập thay user: không bypass user relation.
10. GraphQL nested field hoặc report export: chỉ hàng/cột và course đúng quan hệ được trả.
11. API gán member cố gửi role/target đặc quyền: bị chặn trước khi lưu quan hệ.
12. PIP/PDP lỗi hoặc `NotApplicable`: fail closed.

## 22. Bài tập thực hành

Một doanh nghiệp triển khai nền tảng đào tạo đa tenant:

- Tenant A có hai nhóm `edit-A` và `review-A`.
- Course 42 là bản nháp; nhóm `edit-A` được relation editor.
- Course 43 đã published; nhóm `review-A` được relation viewer.
- User An là member `edit-A`; user Bình là member `review-A`.
- User Lan được mời vào `edit-A` nhưng invitation chưa được chấp nhận.
- Tenant admin có quyền quản lý lời mời, nhưng **không tự động** có quyền chỉnh sửa mọi course.

Hãy làm:

1. **Vẽ graph** gồm user, tenant, group và course. Dùng ký hiệu `object#relation@subject` cho trực tiếp và group userset.
2. **Viết policy ReBAC** cho `course:read`, `course:update_content` và `course:manage_shares`, nêu rõ group membership nào được suy ra thành relation gì.
3. **So sánh RBAC/ABAC/ReBAC:** role tenant nào cần kiểm tra thêm; trạng thái `draft/published` được đưa vào quyết định ra sao?
4. **Mô tả trạng thái membership:** invited/active/suspended/revoked; khi nào user Lan mới được quyền editor?
5. **Thiết kế API quản lý group:** ai được mời/thêm/xóa user, điều kiện tenant và quyền với role đích, cách chống self-escalation.
6. **Viết SQL hoặc TypeScript** giải quyết membership trực tiếp và grant nhóm cùng tenant; xác minh course từ source-of-truth.
7. **Thiết kế cache:** key có subject/action/resource/tenant/revision; làm sao tránh dùng Permit cũ khi An rời group?
8. **Viết ít nhất tám ca test:** có quyền trực tiếp, qua group, invited pending, revoked, sai tenant, published course, group cycle, PIP timeout.
9. **Thiết kế audit:** actor, relationship path, resource, tenant, policy/graph revision, decision và outcome.

### Câu hỏi tự đánh giá

**Tình huống:** An thuộc tenant A và nhóm `edit-A`. Nhóm này có editor grant trên course 42. An thử sửa course 43 cùng tenant A, nhưng nhóm `edit-A` **không có grant** trên course 43. API chỉ kiểm tra An là “member của một nhóm trong tenant A” và cho phép sửa course 43.

**Đáp án:** Đây là lỗi authorization ở **quan hệ cấp đối tượng**. Membership tenant/nhóm không tự mở mọi course. PEP/PDP phải kiểm tra **đường quan hệ cụ thể từ An qua group được cấp relation editor trên course 43**, cùng tenant và trạng thái. Vì đường đó không tồn tại theo policy minh họa, phải `Deny`.

## Ghi nhớ

**Member relationship** mô tả việc user/workload thuộc tenant, group hoặc tập đối tượng và có thể được sử dụng để suy ra quyền theo **những đường quan hệ được policy định nghĩa**. Đây là nền tảng của **ReBAC**, nhưng quan hệ `member` **không tự đồng nghĩa owner, editor, admin hoặc Permit**.

Hệ thống cần kiểm soát **nguồn tin cậy, tenant scope, trạng thái active, group userset, quan hệ trực tiếp/gián tiếp, quyền cấp/xóa cạnh, graph version và thu hồi**. RBAC và ABAC vẫn bổ sung role, action, trạng thái và ngữ cảnh; **PIP cung cấp quan hệ, PDP quyết định, PEP bảo vệ đường đọc/ghi**, với transaction guard chống TOCTOU, fail closed, audit và kiểm thử object/tenant. Chỉ khi chứng minh đúng **subject–action–resource–context và đường membership có hiệu lực**, một quyền quan hệ mới đáng được thực thi.
