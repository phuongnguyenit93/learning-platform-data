# Shared ownership: đồng sở hữu tài nguyên trong hệ thống phân quyền

## Mục tiêu học tập

Trong nhiều ứng dụng, một tài nguyên không do duy nhất một người quản lý. Một khóa học có thể do hai giảng viên cùng chịu trách nhiệm, một tài liệu dự án do nhiều người đồng sở hữu, hoặc một workspace cần nhiều người đủ quyền để duy trì hoạt động khi một người nghỉ việc. **Shared ownership** (đồng sở hữu) mô tả trường hợp **nhiều chủ thể có quan hệ sở hữu được công nhận trên cùng một tài nguyên** và có thể cùng thực hiện một tập hành động theo chính sách.

Tuy nhiên, **có nhiều owner không có nghĩa mỗi owner có toàn quyền tuyệt đối**. Một đồng sở hữu có thể được sửa nội dung, nhưng thao tác xóa tài nguyên, chuyển quyền, thêm chủ sở hữu khác hoặc công khai dữ liệu nhạy cảm vẫn có thể cần điều kiện đặc biệt, chẳng hạn phê duyệt của đồng sở hữu thứ hai, giới hạn tenant hoặc trạng thái tài nguyên.

Bài thuộc chương **Ownership** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung kết hợp mô hình **subject–action–resource–context**, phân biệt authentication và authorization, áp dụng RBAC, ABAC, ReBAC/quan hệ cấp đối tượng, tenant isolation, thực thi tại server, quản lý policy, kiểm toán và kiểm thử quyền truy cập.

Sau bài học, bạn có thể:

1. Phân biệt **shared ownership**, một owner duy nhất, primary owner, nhóm owner và quyền cộng tác thông thường.
2. Mô hình hóa tập đồng sở hữu bằng quan hệ trực tiếp, bảng ownership, group userset và chính sách riêng cho từng action.
3. Giải thích vì sao **quan hệ owner là dữ liệu bảo mật**, không phải một trường người dùng được phép tùy ý cập nhật.
4. Thiết kế quy trình mời, chấp nhận, thêm, rút, thu hồi và chuyển owner mà không tạo tài nguyên vô chủ.
5. Xây dựng quy tắc phê duyệt nhiều người, **quorum** và **separation of duties (SoD)** cho thao tác có rủi ro.
6. Thực thi policy qua PIP/PDP/PEP, giới hạn theo tenant, object, field và ngữ cảnh, chống TOCTOU.
7. Kiểm thử leo thang quyền, tự cấp owner, xóa owner cuối cùng, chéo tenant, role thu hồi, cache stale và thực thi đồng thời.

## 1. Vì sao cần shared ownership?

Hãy xét khóa học `course-42` trong tenant A:

```text
Course course-42 (tenant-A)
  co-owner: user:an  (giảng viên biên tập)
  co-owner: user:binh (giảng viên phụ trách học thuật)
  editor:   user:hoa
  viewer:   group:students-A
```

Các nhu cầu thường gặp:

- An và Bình có thể cùng chỉnh sửa nội dung bản nháp.
- Nếu An nghỉ việc, Bình vẫn có quyền duy trì khóa học.
- Hòa được phép sửa nội dung được giao, nhưng **không được tự thêm mình làm owner**.
- Học viên chỉ được xem nội dung đã công bố, không có quyền quản trị.
- Việc loại Bình khỏi danh sách owner phải được kiểm soát, vì nó thay đổi **ai có thể tiếp tục quản trị khóa học**.
- Không thể để cả An và Bình bị xóa khỏi quyền sở hữu khiến tài nguyên trở thành **orphan** ngoài chính sách.

Một mô hình chỉ lưu `ownerId=user:an` sẽ khó biểu diễn đồng sở hữu. Nhưng chuyển thẳng sang `ownerIds=["an","binh"]` mà không có quy trình quản lý, quyền theo tenant và kiểm tra cạnh tranh cũng có thể gây lỗ hổng.

**Ý tưởng cốt lõi:** shared ownership là mô hình quản trị một **tập quan hệ owner có hiệu lực**, không đơn thuần là một mảng ID.

## 2. Shared ownership không đồng nghĩa “đã được chia sẻ”

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Single ownership** | Một chủ thể được công nhận là owner | Chỉ An sở hữu course 42 |
| **Shared/co-ownership** | Nhiều chủ thể có quan hệ owner trên cùng resource | An và Bình đồng sở hữu course 42 |
| **Primary owner / owner of record** | Một đầu mối chịu trách nhiệm được chọn trong tập owner | Bình là người liên hệ chính, An vẫn là co-owner |
| **Editor access** | Được sửa một số nội dung, không nhất thiết quản trị ownership | Hòa có `course:update_content` |
| **Viewer/share access** | Được đọc resource theo scope | Nhóm học viên xem bài giảng đã công khai |
| **Tenant admin** | Quản lý một số chức năng của tenant | Có thể quản lý membership nhưng không tự thành owner mọi course |
| **Group ownership** | Tập owner được suy từ membership của một group | Các member nhóm quản trị có hiệu lực owner nếu policy khai báo |
| **Legal/business ownership** | Trách nhiệm pháp lý hoặc nghiệp vụ | Tổ chức sở hữu nội dung; không thể đồng nhất với một permission kỹ thuật |

Đặc biệt cần phân biệt **đồng sở hữu trong phần mềm** với **quyền sở hữu pháp lý**. Một quyền `course#owner` có thể cho phép quản lý dữ liệu theo policy của sản phẩm, nhưng không tự chứng minh bản quyền hoặc quyền tài sản ngoài hệ thống.

### Primary owner có đặc quyền hơn không?

Không mặc định. Có ít nhất hai cách:

1. **Primary owner chỉ là metadata:** ai nhận email, phụ trách thanh toán hoặc liên hệ; mọi co-owner có tập quyền như nhau.
2. **Primary owner là quan hệ có quyền riêng:** ví dụ `course:transfer_primary_owner` cần permission khác `course:update_content`.

Phải **định nghĩa rõ** cách nào được áp dụng. Đừng để một trường `isPrimary=true` do client gửi tự mở chức năng quản trị nhạy cảm.

## 3. Phân biệt authentication và quyết định shared ownership

Một user đã đăng nhập có thể được xác định là `user:an`. Điều đó là **authentication**. Nhưng quyết định An có được sửa `course-42` không còn cần:

```text
subject.userId = user:an
action = course:update_content
resource.id = course-42
resource.tenantId = tenant-A
resource.status = draft
context:
  activeTenantMembership = true
  activeCoOwner(user:an, course-42) = true
  requestedFields = {title, description}
```

Chỉ khi policy cho phép trên đúng action/resource/context, PEP mới thực hiện thao tác.

Ví dụ:

```text
Permit course:update_content nếu:
  actor đã xác thực
  AND actor là thành viên active của tenant chứa course
  AND actor có quan hệ co_owner active trên course
  AND course.status == draft
  AND payload chỉ chứa các trường nội dung được phép
Ngược lại: Deny hoặc không thực thi an toàn
```

Đó là policy **minh họa**. Có sản phẩm cho editor được sửa mà không cần owner; khi ấy chính sách có thêm điều kiện `editor` tường minh. **Không đồng nhất owner với mọi action**, cũng không tự suy owner từ role tenant toàn cục.

## 4. Các kiểu mô hình hóa shared ownership

### 4.1. Danh sách owner trực tiếp

Một resource có tập chủ thể được chỉ định:

```text
course:42#co_owner@user:an
course:42#co_owner@user:binh
```

Ưu điểm: dễ giải thích và audit từng grant. Nhược điểm: khi số lượng lớn, việc quản lý từng người mất công; cần trạng thái, thời hạn và kiểm soát thay đổi.

### 4.2. Chủ sở hữu chính và đồng sở hữu

```json
{
  "courseId": "course-42",
  "tenantId": "tenant-A",
  "primaryOwnerId": "user:binh",
  "coOwnerIds": ["user:an", "user:binh"]
}
```

Nếu có `primaryOwnerId`, phải quy định nó là **một phần của owner set** hay một vai trò bên ngoài. Trong mô hình ví dụ, primary owner **phải** là một co-owner active. Việc chỉ đổi primary owner **không tự xóa** owner khác và không tự chuyển tenant.

### 4.3. Group-based ownership

```text
group:course-leads-A#member@user:an
group:course-leads-A#member@user:binh
course:42#co_owner@group:course-leads-A#member
```

Group userset có thể giúp quản lý ownership tập thể. Nhưng khi thêm một người vào group, họ có thể **đồng thời nhận owner trên mọi course** mà group được grant. Đây là tác động quyền rất rộng, cần review trước khi cho phép group ownership.

### 4.4. Owner tập thể/ổn định

Một trường học có thể là **business owner** của khóa học, còn các cá nhân là operator/co-owner trong ứng dụng. Mô hình này giúp tránh việc một tài nguyên phải thuộc về một nhân viên duy nhất. Tuy nhiên, ownership theo tổ chức cần có **quy tắc ủy nhiệm cho người cụ thể** khi thực hiện action; không cho mọi thành viên tổ chức mặc nhiên sửa hoặc xóa tất cả.

### Bảng so sánh

| Mô hình | Phù hợp khi | Lưu ý bảo mật |
| --- | --- | --- |
| Direct co-owner | Tập người nhỏ, cần audit cá nhân | Thêm/xóa từng người có quyền riêng |
| Primary + co-owner | Cần đầu mối điều phối | Primary semantics phải rõ, tránh tự chuyển quyền |
| Group co-owner | Nhóm lớn, thay nhân sự thường xuyên | Nested group, tenant, revocation và fan-out |
| Organization owner + delegated operators | Trách nhiệm thuộc tổ chức | Cấm suy mọi tenant member là owner |
| Joint approval/quorum | Hành động có rủi ro cao | Cần xác minh nhiều principal độc lập tại điểm thực thi |

## 5. ReBAC: ownership là relation, permission là policy

Trong **Relationship-Based Access Control (ReBAC)**, quan hệ được biểu diễn bằng cạnh giữa principal và resource:

```mermaid
flowchart LR
    A[User An] -->|co_owner| C[Course 42]
    B[User Bình] -->|co_owner| C
    H[User Hòa] -->|editor| C
    C -->|belongs to| T[Tenant A]
    A -->|active member| T
    B -->|active member| T
    H -->|active member| T
```

Có thể định nghĩa:

```text
course.read =
    viewer OR editor OR co_owner

course.update_content =
    editor OR co_owner
    WITH course.status == draft

course.propose_owner_change =
    co_owner

course.apply_owner_change =
    authorized proposal
    AND valid independent approval
    AND target/scope/version match
    AND tenant invariant holds

course.delete =
    distinct, authorized quorum
    AND approved workflow
```

**Quan hệ `co_owner` không tự là `Permit` cho mọi action.** Policy phải quy định cụ thể owner được làm gì; thậm chí một owner có thể không có quyền xóa dữ liệu hoặc tự xóa các owner khác.

### Group owner không luôn tương đương direct owner

Một user nhận quan hệ co_owner **qua group** có thể được phép biên tập nội dung, nhưng hệ thống có thể giới hạn việc cấp/thay owner cho **direct owner** hoặc người có permission governance riêng.

Ví dụ policy:

```text
course.update_content:
  direct co_owner OR effective group co_owner

course.propose_owner_removal:
  direct active co_owner only

course.manage_owner_grants:
  direct co_owner + governance approval
```

Đây là cách giảm rủi ro “thành viên mới của group tự nhiên có quyền xóa mọi owner”. Một sản phẩm khác có thể lựa chọn ngữ nghĩa khác, nhưng phải ghi rõ và kiểm thử.

## 6. Chủ sở hữu có những quyền nào?

Một thiết kế tốt thường tách **quyền sử dụng dữ liệu** khỏi **quyền quản trị ownership**.

| Canonical action | Ý nghĩa | Policy ví dụ |
| --- | --- | --- |
| `course:read` | Xem thông tin được phép | Viewer/editor/co-owner theo trạng thái |
| `course:update_content` | Sửa nội dung trong bản nháp | Editor/co-owner, đúng tenant, field allowlist |
| `course:publish` | Công bố khóa học | Publisher được giao, course approved |
| `course:share_viewer` | Cấp quyền đọc | Co-owner được phép hoặc sharing manager |
| `course:propose_co_owner` | Đề xuất thêm owner | Direct co-owner có quyền quản trị |
| `course:accept_co_ownership` | Người được mời chấp nhận | Invitee đã xác thực, invitation hợp lệ |
| `course:remove_co_owner` | Thu hồi đồng sở hữu | Quy trình bảo đảm quorum/SoD và không vô chủ |
| `course:leave_ownership` | Tự rút khỏi tập owner | Không làm mất owner cuối cùng |
| `course:transfer_primary_owner` | Đổi đầu mối sở hữu | Current owner + người nhận/approval tùy policy |
| `course:delete` | Xóa khóa học | Policy đặc quyền, có thể cần nhiều chữ ký |
| `course:export_data` | Xuất dữ liệu | Quyền export riêng, giới hạn rows/fields |
| `course:move_tenant` | Chuyển dữ liệu liên tổ chức | Quy trình riêng ở tenant nguồn và đích |

Không nên gộp tất cả thành `course:manage` hoặc `isOwner=true` vì một quyền thấp như sửa tên có thể vô tình mở hành động xóa hoặc cấp owner.

### Ma trận theo quan hệ

| Quan hệ trên course | Đọc | Sửa nội dung nháp | Đề xuất owner mới | Tự chấp thuận/xóa owner |
| --- | --- | --- | --- | --- |
| Viewer | Có thể | Không | Không | Không |
| Editor | Có thể | Có thể | Không | Không |
| Direct co-owner | Có thể | Có thể | Có thể | Không tự động |
| Group-derived co-owner | Có thể | Có thể theo policy | Có thể bị giới hạn | Không tự động |
| Tenant admin không có relation | Theo permission riêng | Không mặc định | Không mặc định | Không mặc định |
| Platform operator | Theo nhiệm vụ và scope | Không mặc định | Qua quy trình đặc biệt nếu được ủy quyền | Không tự động |

Bảng chỉ là policy ví dụ; quyền cần được xác định bởi action catalog và quy tắc có thể audit.

## 7. Ranh giới tenant trong shared ownership

Shared ownership thường xảy ra bên trong một tenant. Một người có thể sở hữu course A nhưng không được sở hữu course B, dù cả hai đều ở cùng tenant. Và owner trong tenant A không tự có quyền đối với tài nguyên tenant B.

```text
user An:
  tenant A: active member, direct co-owner course-42
  tenant B: viewer, no ownership on course-99

course-42 -> tenant A
course-99 -> tenant B
```

| Thành phần | Nguồn authoritative | Điều phải khớp |
| --- | --- | --- |
| Resource tenant | Course repository | `course.tenantId` |
| Actor membership | Membership service | User active tại tenant resource |
| Owner grant | Owner/relation store | Grant gắn đúng resource và tenant |
| Group owner | Group membership/store | Group và resource theo scope được policy cho phép |
| Request path/header | Client đề nghị | Không được coi là bằng chứng ownership |

### Một tuple owner có vẻ hợp lệ nhưng sai tenant

```text
course:course-99#co_owner@user:an
resource course-99 tenant=B
owner relation row tenant=A
```

Không thể hợp thức hóa bằng cách lấy `tenant=A` từ row owner hoặc request. **Tenant authoritative của tài nguyên** là nền tảng; owner grant phải được lưu/đọc trong scope phù hợp. Database constraints, composite foreign keys và API guard cần chống tạo quan hệ lệch tenant.

### Cross-tenant co-ownership

Nếu sản phẩm hỗ trợ đồng sở hữu giữa tổ chức, đó là một **ngoại lệ có hợp đồng tường minh**, ví dụ `external_co_owner` hoặc capability có scope, TTL, approval từ tenant nguồn và tenant đích. Không nên xóa tenant check trên tất cả API rồi gọi đó là “hỗ trợ cộng tác”.

Với các ví dụ trong bài, **không có quyền co-owner xuyên tenant** trừ khi policy ghi riêng.

## 8. Ownership trực tiếp và gián tiếp: tác động của group

Một group có 10 thành viên đang được cấp co-owner trên 20 khóa học. Khi group admin thêm 1 thành viên, người đó có thể có quyền tác động trên 20 course.

**Bài học:** `group:add_member` có thể là **hành động thay đổi quyền ownership gián tiếp**. Dù handler chỉ sửa một dòng membership, hiệu ứng có thể tương đương cấp nhiều owner grants.

Cần kiểm tra:

1. Actor có quyền quản lý group **trong tenant** không?
2. Group có được grant ownership trên những resource nào?
3. Thành viên mới có đủ điều kiện trở thành co-owner không?
4. Có cần approval, giới hạn nhóm hoặc hạn hiệu lực không?
5. Một thành viên bị remove khỏi group thì owner grants hiệu lực bị thu hồi như thế nào?
6. Có nested group, cycle hoặc wildcard nào khuếch đại quyền không?
7. Policy có phân biệt owner trực tiếp với owner suy ra qua group không?

### Group nesting và chu trình

```text
user:an member group:team-A
group:team-A member group:faculty-A
course:42#co_owner@group:faculty-A#member
```

Chỉ suy co-owner nếu policy **cho phép membership bắc cầu**. Graph traversal cần giới hạn, visited set, validation tenant và handling `Indeterminate` nếu không giải quyết hết. Không tự coi mọi đường kết nối trên graph là một đường cấp quyền.

### Đường quan hệ đáng tin

Một client có thể gửi `{"ownerIds":["an","binh"]}`, nhưng đó chỉ là input để **đề xuất** thay đổi. PDP không được nhận danh sách owner từ body như một tập grants đã được xác minh.

## 9. Shared ownership và quyền cấp đối tượng, field

Không nên vì user là co-owner mà trả mọi cột dữ liệu. Ví dụ course enrollment có email cá nhân, điểm chưa công bố và ghi chú chấm bài nội bộ.

- Co-owner **của course** có thể sửa metadata khóa học.
- Quyền xem email học viên có thể yêu cầu purpose và assignment khác.
- Quyền xem điểm chưa công bố là action/field riêng.
- Quyền đổi `tenantId`, `ownerId` hoặc trạng thái publication cần action khác.
- Export hàng loạt không tự được cấp bởi quyền sửa nội dung.

### Hai cấp cần kiểm tra khi một API tải nested resource

```text
GET /courses/course-42/students/enrollment-55

Check 1: actor có relation/role với course-42?
Check 2: enrollment-55 thực sự thuộc course-42/tenant-A?
Check 3: được đọc fields nào của enrollment-55?
```

Nếu chỉ check course owner mà tin enrollment ID tùy ý, có thể có **BOLA/IDOR** ở bản ghi học viên. Shared ownership không loại bỏ quyền cấp đối tượng sâu hơn.

### Mass assignment

Endpoint sửa nội dung không được nhận:

```json
{
  "title": "Bài giảng mới",
  "tenantId": "tenant-B",
  "primaryOwnerId": "attacker",
  "coOwnerIds": ["attacker"],
  "status": "published"
}
```

Input allowlist/DTO tại server chỉ nhận các trường nội dung được phép. Việc thêm/xóa owner phải đi qua **action và workflow riêng**.

## 10. Vòng đời ownership: invite, pending, active và revoke

Ownership cần quản lý trạng thái thay vì có/không.

```mermaid
flowchart TD
    I[Invited / proposed] -->|Accept + policy checks| A[Active co-owner]
    I -->|Reject or expire| E[Expired / rejected]
    A -->|Leave / removal approved| R[Revoked]
    A -->|Suspend| S[Suspended]
    S -->|Review / reactivate| A
    S -->|Revoke| R
    R -->|New authorized proposal| I
```

Tùy sản phẩm, một owner có thể được bổ nhiệm trực tiếp bởi cơ quan quản trị thay vì lời mời, nhưng đó phải là **luồng được cấp quyền và kiểm toán**.

### Quy trình thêm co-owner

1. Người đề xuất có `course:propose_co_owner` trong đúng tenant/resource.
2. Server tạo proposal với `courseId`, `tenantId`, `targetUserId`, scope, thời hạn và version owner set.
3. Kiểm tra người được mời có membership hợp lệ hoặc quy trình guest được phép.
4. Yêu cầu approval độc lập nếu policy và mức rủi ro đòi hỏi.
5. Người được mời chấp nhận bằng một danh tính đã xác thực và invitation/token đúng scope.
6. PEP kiểm tra lại source-of-truth, proposal và điều kiện tại commit.
7. Chỉ sau đó mới ghi active owner grant, tăng owner set revision, audit và invalidation cache.

**Pending invitation không cấp quyền co-owner** trong mô hình này. Nếu sản phẩm cho “preview trước khi accept”, cần một permission riêng, không tự cho quản trị.

### Người được mời không phải bất kỳ ai giữ link

Invitation token có thể chứng minh biết một bí mật, nhưng nếu policy yêu cầu người nhận xác định, phải bind token với identity, tenant, resource, relation đích, TTL và trạng thái sử dụng. Không dùng token có thể replay để tạo nhiều owner grants.

## 11. Thu hồi, rời quyền sở hữu và chuyển primary owner

Có ba hành động khác nhau:

| Action | Ai thực hiện | Rủi ro |
| --- | --- | --- |
| `course:leave_ownership` | Co-owner tự rút | Có thể khiến course không còn owner |
| `course:remove_co_owner` | Những người đủ thẩm quyền loại một owner khác | Có thể chiếm quyền kiểm soát hoặc loại người phản đối |
| `course:transfer_primary_owner` | Chuyển đầu mối chính | Có thể đổi contact/trách nhiệm và quyền đặc biệt |
| `course:move_tenant` | Chuyển chủ thể tổ chức | Có thể phá ranh giới tenant/ACL và dữ liệu liên quan |

### Không xóa owner cuối cùng

Đặt invariant trong mô hình ví dụ:

```text
For every active course:
  count(active eligible direct co-owners) >= 1
```

Nếu owner cuối cùng muốn rời, hệ thống phải yêu cầu **bổ sung người nhận mới trước**, hoặc dùng **quy trình recovery do nền tảng quản trị** kiểm soát. Không nên tự động xóa owner cuối cùng rồi đặt một user bất kỳ làm owner chỉ để tránh lỗi.

**Lưu ý:** với mô hình owner tập thể theo tổ chức, “owner cuối cùng” có thể là thực thể tổ chức hợp lệ; invariant phải dựa trên semantics được định nghĩa, không cố đếm mỗi user ID.

### Tách “primary” khỏi ownership set

Khi đổi primary owner từ An sang Bình:

- Bình phải active và đủ điều kiện trong owner set.
- Việc đổi primary **không tự xóa** An khỏi owner set.
- Nếu primary có quyền quản trị đặc biệt, cần action/approval tương ứng.
- Metadata, notification, audit và nghiệp vụ liên quan được cập nhật theo policy.

Nếu đang **xóa chính primary owner**, không được để `primaryOwnerId` trỏ vào người đã bị thu hồi. Trong mô hình ví dụ, phải **chuyển primary owner hợp lệ trước**, với action/approval và transaction guard thích hợp; chỉ sau đó mới xét đề xuất xóa ownership. Một hệ thống khác có thể thực hiện chuyển primary và xóa trong một giao dịch nguyên tử được cấp quyền, nhưng phải kiểm chứng cả hai action và giữ invariant sau commit.

## 12. Quorum và Separation of Duties cho thay đổi nhạy cảm

Một hệ thống đồng sở hữu có thể quy định **nhiều người độc lập** đồng ý trước khi thực hiện thao tác quan trọng.

**Quorum** là số lượng hoặc tỷ lệ chủ thể đủ điều kiện cần phê duyệt. Ví dụ yêu cầu **ít nhất hai direct active co-owners khác nhau** đồng ý xóa một co-owner thứ ba.

**SoD — Separation of Duties** yêu cầu người đề xuất và người phê duyệt là các danh tính độc lập khi policy đòi hỏi. Nó không được giải quyết bằng việc một người gửi hai ID trong body.

### Ví dụ ba đồng sở hữu

```text
Course 42:
  An    active direct co-owner
  Bình  active direct co-owner
  Chi   active direct co-owner

Đề xuất: An muốn xóa Chi khỏi owner set.
Quy tắc minh họa:
  - An là co-owner được đề xuất.
  - Bình là co-owner thứ hai, phê duyệt độc lập.
  - Chi không được dùng phiếu của mình để giả vai Bình.
  - Cả An và Bình phải còn active tại thời điểm thực thi.
  - Approval gắn đúng target Chi, course 42, tenant A, revision.
  - Sau khi xóa Chi, còn ít nhất hai active owners An và Bình.
```

Trong ví dụ này, policy yêu cầu **hai người đồng sở hữu hiện hành không phải target**. Với chỉ hai owner và muốn xóa một người, không đủ hai owner còn lại để đáp ứng quorum. Hệ thống phải **thêm owner hợp lệ trước** hoặc sử dụng luồng recovery/ủy quyền đặc biệt, không âm thầm nới lỏng quorum.

### Quorum không phải số dòng approval

Hai approval từ cùng một người, hai session của cùng người hoặc cùng người dùng hai role **không phải hai người độc lập**. Kiểm tra theo **subject ID được xác thực**, trạng thái membership, khả năng bị thu hồi và luật SoD.

| Điều kiện | Bằng chứng hợp lệ | Không đủ |
| --- | --- | --- |
| Người phê duyệt có quyền | Membership/co-owner grant active + action approval | `approverId` trong request |
| Độc lập với người đề xuất | Verified `approverId != requesterId` | Hai token của cùng user |
| Binding đề xuất | Target/resource/tenant/action/owner-set version khớp | Approval có `status=approved` |
| Thời hạn | Expiry được lưu ở nguồn workflow tin cậy | Timestamp do client gửi |
| Không bị replay | Trạng thái `consumed/applied` và idempotency | Approval ID có thể gửi lại vô hạn |

### Khi nào không nên dùng quorum?

Một thao tác biên tập nhỏ có thể không cần hai người duyệt. Quorum nên dành cho hành động có tác động lớn, chẳng hạn thu hồi đồng sở hữu, thay primary có quyền cao, xóa resource, đổi tenant hoặc export đặc biệt nhạy cảm. Nếu mọi edit cần quorum, hệ thống có thể bị bế tắc và người dùng tìm đường vòng. Hãy phân quyền theo **mức tác động của action**, không theo nhãn “owner” chung.

## 13. Proposal và approval phải gắn với nội dung cụ thể

Một approval hợp lệ cho việc **thêm Hòa làm co-owner viewer-like trong tenant A** không được dùng để:

- Thêm Hòa làm full owner ở tenant B.
- Thêm một user khác.
- Xóa An khỏi owner set.
- Áp lên course khác.
- Áp sau khi owner set đã thay đổi, nếu policy yêu cầu duyệt lại.
- Áp sau khi approval đã expired, revoked hoặc consumed.

Proposal minh họa:

```json
{
  "id": "owner-change-77",
  "action": "course:remove_co_owner",
  "tenantId": "tenant-A",
  "courseId": "course-42",
  "targetUserId": "user:chi",
  "proposedBy": "user:an",
  "expectedOwnerSetVersion": 21,
  "status": "approved",
  "approvers": ["user:binh"],
  "expiresAt": "2026-12-01T00:00:00Z"
}
```

Cấu trúc trên là hợp đồng minh họa; **không tin** object này nếu nó đến nguyên từ body. PEP phải lấy proposal/approvals từ workflow có thẩm quyền, xác minh người duyệt qua session ở thời điểm phê duyệt và các điều kiện hiệu lực ở thời điểm áp dụng.

### Binding cả dữ liệu cơ bản và phê duyệt

Nếu owner set revision tăng từ 21 lên 22 do một owner khác được thêm hoặc bị thu hồi, approval ở revision 21 có thể không còn hợp lệ. Đó không phải “bất tiện triển khai” mà là kiểm soát chống sử dụng quyết định quản trị trên một trạng thái khác.

Có thể dùng hash nội dung proposal bất biến, nhưng hash **không chứng minh quyền** nếu ai cũng có thể thay đổi source proposal mà không audit.

## 14. SQL: lưu owner set và bảo vệ tính toàn vẹn

Mô hình dữ liệu đơn giản cho **direct user co-owner**:

```sql
-- PostgreSQL-style, giản lược để minh họa.
CREATE TABLE courses (
  tenant_id          TEXT NOT NULL,
  course_id          TEXT NOT NULL,
  status             TEXT NOT NULL,
  version            BIGINT NOT NULL,
  owner_set_version  BIGINT NOT NULL,
  primary_owner_id   TEXT NULL,
  PRIMARY KEY (tenant_id, course_id)
);

CREATE TABLE course_co_owners (
  tenant_id    TEXT NOT NULL,
  course_id    TEXT NOT NULL,
  user_id      TEXT NOT NULL,
  status       TEXT NOT NULL,
  expires_at   TIMESTAMPTZ NULL,
  revision     BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, course_id, user_id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses(tenant_id, course_id)
);
```

Đây **không phải production migration hoàn chỉnh**. Khi triển khai cần:

- Thêm tenant membership table với composite FK hoặc kiểm tra membership authoritative.
- Ràng buộc `status` vào enum/allowed values.
- Kiểm tra `primary_owner_id` là active co-owner (có thể yêu cầu logic transaction/trigger vì tính active phụ thuộc trạng thái và thời gian).
- Thêm policy cho valid-from/expiry, dữ liệu bị thu hồi, version và audit.
- Giữ owner set không rỗng qua transaction, vì CHECK constraint một hàng thường **không kiểm tra được số lượng hàng ở bảng khác**.
- Chống rò dữ liệu qua indexing/partitioning, backup, cache và logs.
- Nếu ID tài nguyên chỉ duy nhất trong tenant, mọi FK và lookup cần mang cả `tenant_id`.

### Truy vấn co-owner đang active

```sql
SELECT 1
FROM course_co_owners AS co
JOIN tenant_memberships AS m
  ON m.tenant_id = co.tenant_id
 AND m.user_id = co.user_id
WHERE co.tenant_id = :verified_tenant_id
  AND co.course_id = :course_id
  AND co.user_id = :authenticated_user_id
  AND co.status = 'active'
  AND (co.expires_at IS NULL OR co.expires_at > :server_now)
  AND m.status = 'active'
  AND (m.expires_at IS NULL OR m.expires_at > :server_now);
```

Đoạn query giả định bảng membership có cột được tham chiếu. Chỉ số `tenant_id` trong query **không tự chứng minh** user có quyền nếu `verified_tenant_id` lại được lấy từ header client không kiểm tra. Resource tenant phải được xác minh từ source-of-truth.

### Việc remove owner cần transaction, không chỉ DELETE

```sql
-- Đây chỉ là ví dụ bước khóa dữ liệu để chuẩn bị kiểm tra.
BEGIN;

SELECT owner_set_version, status
FROM courses
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
FOR UPDATE;

-- Sau đó kiểm tra trong cùng cơ chế nhất quán:
-- 1. membership và active co-owner grants hiện hành;
-- 2. proposal/approval độc lập, đúng target và revision;
-- 3. số active owner còn lại >= minimum sau removal;
-- 4. idempotency/consumed state.
-- Chỉ khi tất cả thỏa mới UPDATE/DELETE owner grant,
-- tăng owner_set_version, ghi audit/outbox và COMMIT.
```

Đừng cho phép hai request đồng thời **mỗi request thấy vẫn còn một owner khác** rồi cùng xóa hai owner cuối, dẫn đến tập owner rỗng. Cần bảo vệ bằng khóa, version, transaction isolation thích hợp hoặc cơ chế tương đương.

## 15. TypeScript: quyết định theo owner set

Ví dụ này định nghĩa chính sách:

- `course:update_content`: một active co-owner trong đúng tenant được sửa course ở trạng thái `draft`, với field allowlist.
- `course:remove_co_owner`: actor là direct co-owner; có approval đáng tin từ **một direct active co-owner khác**, không phải target, mọi người liên quan ở đúng tenant; sau xóa còn **ít nhất hai direct active co-owners**; approval khớp target, action, owner set version và thời hạn.

Đây là **chính sách minh họa có điều kiện rõ**. Sản phẩm thật có thể yêu cầu toàn bộ owner đồng ý, 2/3 phiếu, quyền theo loại tài nguyên hoặc exception recovery; không tự coi một ngưỡng là tiêu chuẩn chung.

### 15.1. Kiểu dữ liệu

```ts
type OwnerAction =
  | "course:update_content"
  | "course:remove_co_owner";

type VerifiedActor = {
  userId: string;         // Từ session đã xác thực.
  tenantId: string;       // Membership active đã xác minh cho tenant này.
  membershipRevision: number;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  version: number;
  ownerSetVersion: number;
  primaryOwnerId: string; // Phải nằm trong tập direct active co-owners.
};

type OwnerSnapshot = {
  // Chỉ chứa direct co-owners có grant + membership active,
  // không hết hạn, được tải từ source-of-truth.
  activeDirectCoOwnerIds: ReadonlySet<string>;
  ownerSetVersion: number;
};

type VerifiedRemovalApproval = {
  id: string;
  courseId: string;
  tenantId: string;
  action: "course:remove_co_owner";
  requesterId: string;
  targetUserId: string;
  approvedByIds: readonly string[]; // Workflow đã xác minh khi phê duyệt.
  expectedOwnerSetVersion: number;
  status: "approved" | "revoked" | "applied";
  expiresAtMs: number;
  revision: number;
};

type OwnerCommand =
  | { action: "course:update_content" }
  | {
      action: "course:remove_co_owner";
      targetUserId: string;
      approval: VerifiedRemovalApproval;
    };

type OwnerDecision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

Tên `VerifiedActor` và `VerifiedRemovalApproval` là **hợp đồng về trust**, không tự biến dữ liệu thành đã được kiểm chứng. Không được xây chúng từ `req.body` rồi truyền thẳng cho PDP.

### 15.2. PDP xét action, tenant, owner set và approval

```ts
function decideOwnerCommand(
  actor: VerifiedActor,
  course: Course,
  owners: OwnerSnapshot,
  command: OwnerCommand,
  evaluatedAtMs: number,
): OwnerDecision {
  if (
    actor.tenantId !== course.tenantId ||
    owners.ownerSetVersion !== course.ownerSetVersion
  ) {
    return { effect: "Deny", reason: "SCOPE_OR_VERSION_MISMATCH" };
  }

  const ids = owners.activeDirectCoOwnerIds;
  if (!ids.has(course.primaryOwnerId)) {
    return { effect: "Deny", reason: "INVALID_PRIMARY_OWNER" };
  }
  if (!ids.has(actor.userId)) {
    return { effect: "Deny", reason: "NOT_ACTIVE_DIRECT_OWNER" };
  }

  if (command.action === "course:update_content") {
    return course.status === "draft"
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "NOT_DRAFT" };
  }

  if (command.action === "course:remove_co_owner") {
    const a = command.approval;

    if (
      a.status !== "approved" ||
      a.action !== command.action ||
      a.tenantId !== course.tenantId ||
      a.courseId !== course.id ||
      a.requesterId !== actor.userId ||
      a.targetUserId !== command.targetUserId ||
      a.expectedOwnerSetVersion !== course.ownerSetVersion ||
      evaluatedAtMs >= a.expiresAtMs ||
      !ids.has(command.targetUserId) ||
      command.targetUserId === course.primaryOwnerId ||
      command.targetUserId === actor.userId
    ) {
      return { effect: "Deny", reason: "APPROVAL_NOT_APPLICABLE" };
    }

    const independentApprovers = new Set(
      a.approvedByIds.filter(id =>
        id !== actor.userId &&
        id !== command.targetUserId &&
        ids.has(id),
      ),
    );

    if (independentApprovers.size < 1) {
      return { effect: "Deny", reason: "QUORUM_NOT_MET" };
    }

    // Mẫu policy: hai owner giữ lại là giới hạn tối thiểu.
    if (ids.size - 1 < 2) {
      return { effect: "Deny", reason: "TOO_FEW_REMAINING_OWNERS" };
    }

    return { effect: "Permit" };
  }

  return { effect: "Deny", reason: "UNKNOWN_ACTION" };
}
```

**Điểm quan trọng:** Approval cần được phát hành bởi workflow có thẩm quyền, có bảo vệ quyền approve tại thời điểm mỗi phiếu được tạo và tính toàn vẹn của record. PDP chỉ kiểm tra **approval evidence đã xác minh** và tính hợp lệ hiện tại; nó không thay thế action `course:approve_owner_change` của workflow phát phiếu.

Trong chính sách trên, owner qua group **không** được dùng làm direct owner để đạt quorum. Nếu sản phẩm muốn cho group-derived owner tham gia, cần giải quyết danh tính cá nhân và tránh hai phiếu từ cùng user, tính số phiếu và quy tắc hiện hành rõ ràng.

### 15.3. Resolver phải xác minh nguồn dữ liệu

```ts
async function loadOwnerDecisionContext(
  session: VerifiedSession,
  requestedTenantId: string,
  courseId: string,
): Promise<{
  actor: VerifiedActor;
  course: Course;
  owners: OwnerSnapshot;
} | null> {
  const course = await courseRepo.findById(courseId);
  if (!course || course.tenantId !== requestedTenantId) return null;

  const membership = await membershipRepo.findCurrent(
    session.userId,
    course.tenantId,
  );

  if (
    !membership ||
    membership.status !== "active" ||
    membership.tenantId !== course.tenantId ||
    membership.userId !== session.userId ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= Date.now())
  ) {
    return null;
  }

  // Repository có hợp đồng: lọc active + expiry + membership
  // của TỪNG co-owner, đúng tenant/course; trả snapshot version.
  const owners = await ownerRepo.loadActiveDirectOwners({
    tenantId: course.tenantId,
    courseId: course.id,
  });

  if (owners.ownerSetVersion !== course.ownerSetVersion) {
    // Không đánh giá bằng dữ liệu từ hai revision lệch nhau.
    return null;
  }

  return {
    actor: {
      userId: session.userId,
      tenantId: course.tenantId,
      membershipRevision: membership.revision,
    },
    course,
    owners,
  };
}
```

Ví dụ giả định `VerifiedSession` chỉ được authentication layer tạo. Nếu `ownerRepo` hoặc membership PIP lỗi, handler cần **phân biệt timeout với không có quyền** và không được dựng owner giả. Trong hệ thống phân tán, snapshot có thể bị đổi sau khi trả về, nên cần guard tại điểm ghi.

### 15.4. PEP: xử lý hành động remove owner

```ts
async function removeCoOwner(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  const command = parseRemoveOwnerCommand(req.body);
  // Chỉ nhận targetUserId và approvalId (tham chiếu),
  // không chấp nhận approvedByIds, status, tenantId do client khai.
  if (!command.ok) return res.sendStatus(400);

  let resolved;
  let approval: VerifiedRemovalApproval | null;
  try {
    resolved = await loadOwnerDecisionContext(
      session,
      req.params.tenantId,
      req.params.courseId,
    );

    if (!resolved) return res.sendStatus(404);

    // Lấy approval từ workflow store authoritative.
    approval = await approvalRepo.loadVerified(command.value.approvalId);
  } catch {
    await auditUnavailable(req, "OWNER_ATTRIBUTE_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!approval) return res.sendStatus(403);

  const decision = decideOwnerCommand(
    resolved.actor,
    resolved.course,
    resolved.owners,
    {
      action: "course:remove_co_owner",
      targetUserId: command.value.targetUserId,
      approval,
    },
    Date.now(),
  );

  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:remove_co_owner", decision.reason);
    return res.sendStatus(403);
  }

  // Transaction phải tái kiểm tra:
  // - actor, approver và target active co-owner, đúng tenant;
  // - approval/action/proposal/target/revision, chưa revoke/consume;
  // - quorum độc lập, >=2 owner còn lại;
  // - primary owner vẫn là một direct active owner sau commit;
  // - không thay đổi owner set hoặc grant giữa check/commit;
  // - mọi tác động DB và outbox được commit nhất quán.
  const result = await ownerRepo.removeWithQuorumGuards({
    actorId: resolved.actor.userId,
    tenantId: resolved.course.tenantId,
    courseId: resolved.course.id,
    targetUserId: command.value.targetUserId,
    approvalId: approval.id,
    expectedApprovalRevision: approval.revision,
    expectedOwnerSetVersion: resolved.course.ownerSetVersion,
    requiredAction: "course:remove_co_owner",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "removed") return res.sendStatus(503);

  await auditApplied(req, "course:remove_co_owner");
  return res.sendStatus(204);
}
```

Các hàm `parseRemoveOwnerCommand`, `ownerRepo`, `approvalRepo` và `audit*` là **interface minh họa**. Tên `removeWithQuorumGuards` **không tự bảo đảm an toàn**: code repository phải kiểm tra thực tế các điều kiện trong transaction/cơ chế nhất quán đã xác định.

Không gọi `removeCoOwner` bằng một principal/approval do client tự dựng. Chỉ kiểm tra HTTP `POST` hoặc sự tồn tại `approvalId` không chứng minh hành động được cho phép.

## 16. Dữ liệu nguồn và transaction context có thể mâu thuẫn

Giả sử client yêu cầu:

```http
POST /api/tenants/tenant-A/courses/course-42/remove-owner
Content-Type: application/json

{
  "targetUserId": "user:chi",
  "approvalId": "owner-change-77",
  "approved": true,
  "ownerSetVersion": 21
}
```

Server phải đọc proposal/approval authoritative và course/owner set hiện hành. Nếu:

```text
Request:
  tenant A, target Chi, version 21

Course repository:
  course-42 tenant A, ownerSetVersion 22

Approval store:
  owner-change-77 expectedOwnerSetVersion 21
```

thì approval có thể đã **lỗi thời**; không nên bỏ qua version để giữ “trải nghiệm trơn tru”. Thay đổi owner set có thể làm quorum hoặc quan hệ chịu trách nhiệm thay đổi, cần kiểm tra lại.

### Trust của từng attribute

| Thuộc tính | Client có thể cung cấp | Nguồn đáng tin để cấp quyền |
| --- | --- | --- |
| Course ID | Có, như mục tiêu | Resource repository |
| Tenant ID | Có, như scope đề nghị | Resource tenant + membership |
| Target user | Có, như người được đề xuất | Identity/membership và proposal binding |
| Owner list | Không để tự chứng minh quyền | Ownership/relation store |
| Approval ID | Có, như tham chiếu | Approval service với chữ ký/nguồn hợp lệ |
| Trạng thái approved | Không | Workflow store |
| Owner set version | Có thể gửi để optimistic concurrency | Bản ghi backend authoritative |
| Người duyệt | Không tự chứng minh | Session/proposal approval records |
| MFA recent | Không tự chứng minh | Session/authentication provider |
| Thời hạn | Không | Đồng hồ server và dữ liệu server-controlled |

**Attribute trust** có nghĩa kiểm chứng provenance, thẩm quyền, toàn vẹn, freshness, scope và binding; không phải chỉ kiểm tra cú pháp chuỗi ID.

## 17. Concurrency: chống xóa hai owner cuối cùng

Một lỗi TOCTOU điển hình xảy ra khi có hai đồng sở hữu A và B và mỗi người tự rời:

```text
t0: owner set = {A, B}.
t1: Request A kiểm tra “còn B” -> cho A rời.
t2: Request B kiểm tra “còn A” -> cho B rời.
t3: Cả hai commit -> owner set = {}.
```

**Đây là lỗi nếu ứng dụng chỉ kiểm tra số owner ở trước transaction mà không khóa hoặc dùng version/constraint đúng.**

Với policy cho `course:leave_ownership`, giao dịch phải đảm bảo **sau khi commit vẫn có đủ active eligible owners**. Có thể dùng:

- Row lock trên resource/owner-set version và đọc lại tập owner trong transaction.
- Optimistic concurrency: mỗi commit tăng `ownerSetVersion`, request cũ bị `409 Conflict`.
- Ràng buộc nghiệp vụ ở service hoặc DB trigger/constraint phù hợp, không chỉ validation client.
- Transactional outbox: sự kiện `OwnershipChanged` chỉ được ghi nếu cập nhật ownership commit.
- Tái xác minh membership, approval và permission có hiệu lực theo chính sách.

### Approval hợp lệ lúc check nhưng bị revoke trước commit

```text
t0: An/Bình active co-owner; approval remove Chi còn hiệu lực.
t1: PDP Permit.
t2: Bình thu hồi approval hoặc bị xóa quyền co-owner.
t3: An cố remove Chi.
```

Nếu chính sách yêu cầu approver còn đủ quyền lúc áp dụng, transaction phải từ chối hoặc báo conflict tại `t3`. Một quyết định `Permit` cũ không phải giấy phép ghi bất biến.

### Multi-service consistency

Nếu owner grants nằm trong database A nhưng approval ở service B, một transaction SQL đơn lẻ có thể không đọc khóa cả hai nguồn. Cần thiết kế hợp đồng consistency/lease/revision hoặc quy trình phê duyệt có state transition để chống áp approval bị thu hồi. Không chỉ thêm câu `expectedRevision` vào request rồi cho rằng đã loại mọi race.

## 18. Cache, graph revision và hiệu lực thu hồi

Một user bị xóa khỏi owner set nhưng cache authorization vẫn chứa `Permit`. Đây là rủi ro đặc biệt khi group ownership mở quyền trên nhiều tài nguyên.

### Cache key cần đủ phạm vi

```text
Nguy hiểm:
  cache(userId, "isOwner")

Tốt hơn:
  cache(subjectId,
        tenantId,
        action,
        resourceType,
        resourceId,
        ownerSetVersion,
        groupGraphRevision,
        resourceVersion,
        policyVersion,
        relevantContextFingerprint)
```

Danh sách trên minh họa các yếu tố ảnh hưởng quyết định; thiết kế cụ thể cần invalidation đúng khi owner, group membership, role, resource state hoặc policy thay đổi.

### Revocation không tự tức thì

Nếu quyền owner bị thu hồi lúc 10:00 nhưng một request có cached Permit đến 10:05, hệ thống phải có **cam kết độ trễ thu hồi** phù hợp với độ nhạy action. Với `course:remove_co_owner` hoặc `course:delete`, nên dùng kiểm tra hiện hành/transaction guard mạnh hơn đọc metadata.

Không nên dùng `Permit` cache đã hết hạn khi PIP không sẵn sàng chỉ để giữ hệ thống hoạt động: đó là **fail open**.

### Khi group owner thay đổi

Xóa một người khỏi group có thể thu hồi owner trên 20 course. Cache invalidation phải tác động đến **mọi quyết định liên quan**, không chỉ một course ID. Có thể sử dụng graph revision, dependency tracking hoặc policy engine hỗ trợ consistency tokens; lựa chọn phải theo ngữ nghĩa thực tế của hệ thống.

## 19. Function-level protection: ownership operations là hành động đặc quyền

Các đường thực thi cần bảo vệ riêng:

| Đường vào | Action | Rủi ro |
| --- | --- | --- |
| `POST /courses/:id/owners/propose` | `course:propose_co_owner` | Người thường tự thêm owner |
| `POST /owner-invitations/:id/accept` | `course:accept_co_ownership` | Link invite bị replay hoặc dùng sai danh tính |
| `POST /courses/:id/owners/remove` | `course:remove_co_owner` | Một owner loại người khác trái quy tắc |
| `PATCH /courses/:id/content` | `course:update_content` | Payload thay owner/tenant/status |
| GraphQL `removeCoOwner` | `course:remove_co_owner` | Resolver bỏ qua PEP |
| Worker `OwnershipTransferJob` | Action chuyển owner | Service account vượt quyền người yêu cầu |
| RPC nội bộ `AssignOwner` | `course:grant_owner` | Bỏ qua policy vì gọi nội bộ |
| Admin tool hoặc CLI | Governance action | Role support/admin bị coi là toàn quyền |

Đặt guard ở **domain service** cho những thao tác quản trị ownership để REST, GraphQL, worker hoặc API phiên bản cũ không thể bypass. Middleware ở route hữu ích nhưng **không đủ** nếu một caller khác gọi thẳng service không kiểm tra.

### Tránh BFLA và BOLA cùng lúc

- **BFLA:** editor gọi chức năng `course:remove_co_owner` dù không có action.
- **BOLA:** co-owner của course 42 dùng quyền hợp lệ để xóa owner trên course 99.
- **Field-level:** editor cập nhật `coOwnerIds` qua endpoint nội dung.
- **Cross-tenant:** owner course A thực hiện hành động trên course B thuộc tenant khác.

Một policy và test suite đầy đủ phải kiểm tra **cả bốn loại**.

## 20. Shared ownership không tự cấp quyền export và dữ liệu nhạy cảm

Người cùng sở hữu một khóa học có thể phụ trách nội dung nhưng không được xem mọi hồ sơ cá nhân của học viên.

| Data/action | Quyền co-owner có thể cho phép | Điều cần xét thêm |
| --- | --- | --- |
| Title, outline | Sửa bản nháp | Trạng thái course, field allowlist |
| Enrollment list | Xem danh sách học viên được phân công | Tenant và object-row scope |
| Email học viên | Không mặc định | Mục đích, field permission, data minimization |
| Điểm chưa công bố | Không mặc định | Quyền giáo viên chấm/assignment/trạng thái |
| Internal reviewer note | Không mặc định | Action đọc dữ liệu nội bộ riêng |
| Export toàn bộ dataset | Không mặc định | `report:export`, row/field scope, MFA/approval nếu cần |
| Xóa course | Không mặc định | Governance action và quorum |
| Chuyển course qua tenant | Không mặc định | Quản trị nguồn/đích, privacy và data lifecycle |

Đối với `GET /courses/:id/enrollments`, PEP cần kiểm tra **co-owner relation trên course**, sau đó giới hạn danh sách/enrollment và field theo policy. Không được trả toàn bộ rows vì chủ thể sở hữu một course trong tenant.

### Public access không phải ownership

Một course công khai có thể cho anonymous đọc metadata. Điều đó không khiến anonymous trở thành co-owner hoặc có quyền sửa. Không dùng wildcard share/public relation như một cạnh owner.

## 21. Audit và khả năng giải thích thay đổi ownership

Với tài nguyên nhiều owner, audit cần trả lời **ai đã thêm, phê duyệt hoặc xóa ai, tại tenant/resource nào, theo proposal và phiên bản nào**.

Ví dụ khi đề xuất xóa owner nhưng transaction báo conflict:

```json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "actorId": "user:an",
  "tenantId": "tenant-A",
  "action": "course:remove_co_owner",
  "resourceType": "course",
  "resourceId": "course-42",
  "targetUserId": "user:chi",
  "proposalId": "owner-change-77",
  "approvalId": "approval-77",
  "approvedBy": ["user:binh"],
  "ownerSetVersion": 21,
  "policyVersion": "ownership-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "OWNER_SET_CHANGED",
  "traceId": "req-7ca2"
}
```

Đây là mẫu minh họa. **Không ghi token, secret, private notes hoặc payload học viên** vào log thường. Relationship/approval graph cũng có thể là thông tin nhạy cảm, cần kiểm soát ai được đọc audit.

### Phân biệt decision với outcome

- `Permit`: PDP cho phép dựa trên context đã đánh giá.
- `Denied`: policy không cho phép.
- `Indeterminate`: không đủ dữ liệu tin cậy.
- `Applied`: transaction đã commit thực tế.
- `Conflict`: owner set, revision, approval hoặc resource đổi trước khi ghi.
- `NotExecuted`: request không gây tác dụng nghiệp vụ.

**Permit không đồng nghĩa Applied.** Audit nên phân biệt ngay cả khi UI chỉ hiển thị một thông báo ngắn.

### Audit việc cấp ownership qua group

Khi một group được grant co-owner trên nhiều course, log nên phản ánh **effective impact**, relation scope và chính sách thay đổi. Không thể chỉ ghi “đã thêm user vào group” mà bỏ qua việc người đó vừa có quyền quản trị hàng chục tài nguyên.

## 22. Lỗi thiết kế và lỗ hổng thường gặp

### 22.1. Coi owner là cờ boolean toàn account

`isOwner=true` ở course 42 bị dùng lại cho course 99. **Khắc phục:** bind owner permission với resource ID, tenant và action.

### 22.2. Co-owner được phép làm mọi action

Một chủ sở hữu nội dung có thể tự xóa tài nguyên hoặc cấp admin. **Khắc phục:** tách `update_content`, `remove_co_owner`, `delete`, `export` và điều kiện ABAC/SoD.

### 22.3. Chỉ dựa vào ownerIds trong request

Client gửi `ownerIds=["attacker"]` rồi backend dùng làm nguồn PDP. **Khắc phục:** owner set authoritative từ database/relationship service; payload chỉ là đề nghị.

### 22.4. Thêm owner bằng endpoint chỉnh profile/nội dung

Editor đổi `primaryOwnerId` hoặc `coOwnerIds` qua mass assignment. **Khắc phục:** input allowlist và governance action riêng.

### 22.5. Xóa owner cuối cùng

Một request làm owner set rỗng; không ai có thể quản lý resource. **Khắc phục:** invariant và transaction guard, có recovery workflow có kiểm soát.

### 22.6. Hai request xóa đồng thời

Cả hai đều qua kiểm tra “còn owner khác” rồi cùng commit. **Khắc phục:** serialization/lock/version và kiểm tra lại số owner lúc commit.

### 22.7. Một người tự phê duyệt bằng nhiều session

Quorum được tính theo số token hoặc số approval rows. **Khắc phục:** xác minh distinct subject IDs, quyền và trạng thái hiện hành.

### 22.8. Approval không gắn với target/version

Approval xóa Chi bị dùng để xóa Bình; hoặc dùng owner set revision cũ. **Khắc phục:** bind approval với action, target, tenant, resource và revision.

### 22.9. Tenant admin mặc nhiên là owner

Một admin ở tenant A được mở quyền owner đối với course B. **Khắc phục:** governance action và tenant/object relation riêng, không suy ownership từ nhãn admin.

### 22.10. Nhóm được cấp ownership không có impact analysis

Thêm user vào group làm họ thành co-owner của nhiều tài nguyên. **Khắc phục:** quản trị group membership là thao tác thay đổi permission, cần review và audit fan-out.

### 22.11. Cache không cập nhật sau revoke

Người đã bị xóa khỏi owner set vẫn có cached `Permit`. **Khắc phục:** invalidation/revision và guard ở action nhạy cảm.

### 22.12. API phụ bypass kiểm soát

REST có PEP nhưng GraphQL hoặc worker gọi thẳng `assignOwner`. **Khắc phục:** centralized domain authorization guard cho mọi entry point.

### 22.13. Quên field/row permission

Co-owner của course thấy toàn bộ email/điểm nội bộ của các course khác. **Khắc phục:** object/tenant/field scoping tiếp tục áp dụng.

### 22.14. Worker dùng service account như chủ sở hữu

Job nhận `isAuthorized=true` và chuyển quyền course mà không xác thực user delegation. **Khắc phục:** xác minh ủy nhiệm, scope và hiệu lực tại worker.

## 23. Ma trận kiểm thử shared ownership

Giả sử fixture:

```text
tenant-A:
  course-42: draft, ownerSetVersion=21
  direct active co-owners: An, Bình, Chi
  editor: Hòa
  viewer: Dũng
  invited co-owner: Lan (pending)

tenant-B:
  course-99: draft, direct co-owner: Minh

Phê duyệt:
  owner-change-77: An đề xuất xóa Chi
  Bình chấp thuận độc lập
  target=Chi, tenant=A, course=42, version=21
```

### 23.1. Quyền và phạm vi

| Chủ thể | Action | Resource/context | Kỳ vọng |
| --- | --- | --- | --- |
| An | `course:update_content` | Course 42 draft, cùng tenant | Permit |
| Bình | `course:update_content` | Course 42 draft | Permit |
| Hòa | `course:update_content` | Editor được giao | Theo policy editor riêng, không là owner |
| Hòa | `course:remove_co_owner` | Course 42 | Deny |
| Dũng | `course:propose_co_owner` | Course 42 | Deny |
| Lan | `course:update_content` qua ownership | Invite pending | Deny |
| An | `course:remove_co_owner` | Chi, approval Bình hợp lệ | Có thể Permit |
| An | `course:remove_co_owner` | Bình, approval cho Chi | Deny |
| An | `course:remove_co_owner` | Chi, owner set version 22 | Deny/Conflict |
| An | `course:remove_co_owner` | Chi, approval hết hạn | Deny |
| An | `course:remove_co_owner` | Chi, tự phê duyệt | Deny |
| An | `course:remove_co_owner` | Chi, Bình bị revoke trước commit | Conflict/Deny |
| Bình | `course:remove_co_owner` | An là primary, approval của Chi hợp lệ | Deny; phải chuyển primary hợp lệ trước |
| An | `course:remove_co_owner` | Course 99 tenant B | Deny |
| Chi | `course:leave_ownership` | Course 42, owner khác còn lại | Theo policy self-leave |
| Owner cuối cùng | `course:leave_ownership` | Sẽ để owner set rỗng | Deny |
| Tenant admin A | `course:remove_co_owner` | Không có grant riêng | Deny |
| Worker không có delegation | `course:remove_co_owner` | Message có `isAuthorized=true` | Không thực thi |
| Bất kỳ actor | Policy service timeout | Action đặc quyền | Fail closed |

### 23.2. Unit test PDP

```ts
import { expect, it } from "vitest";

const activeOwners = new Set(["an", "binh", "chi"]);
const actor: VerifiedActor = {
  userId: "an",
  tenantId: "tenant-A",
  membershipRevision: 8,
};

const course: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  status: "draft",
  version: 17,
  ownerSetVersion: 21,
  primaryOwnerId: "an",
};

const snapshot: OwnerSnapshot = {
  activeDirectCoOwnerIds: activeOwners,
  ownerSetVersion: 21,
};

const approval: VerifiedRemovalApproval = {
  id: "approval-77",
  courseId: "course-42",
  tenantId: "tenant-A",
  action: "course:remove_co_owner",
  requesterId: "an",
  targetUserId: "chi",
  approvedByIds: ["binh"],
  expectedOwnerSetVersion: 21,
  status: "approved",
  expiresAtMs: Date.now() + 60_000,
  revision: 4,
};

it("allows co-owner to update a draft", () => {
  expect(decideOwnerCommand(
    actor, course, snapshot,
    { action: "course:update_content" },
    Date.now(),
  ).effect).toBe("Permit");
});

it("requires independent active approval for owner removal", () => {
  expect(decideOwnerCommand(
    actor, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "chi",
      approval,
    },
    Date.now(),
  ).effect).toBe("Permit");

  const forged = { ...approval, approvedByIds: ["an"] };
  expect(decideOwnerCommand(
    actor, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "chi",
      approval: forged,
    },
    Date.now(),
  ).effect).toBe("Deny");
});

it("does not remove owner using approval for another target", () => {
  expect(decideOwnerCommand(
    actor, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "binh",
      approval,
    },
    Date.now(),
  ).effect).toBe("Deny");
});

it("denies a removal when only two active owners remain", () => {
  const twoOwners = {
    ...snapshot,
    activeDirectCoOwnerIds: new Set(["an", "chi"]),
  };

  expect(decideOwnerCommand(
    actor, course, twoOwners,
    {
      action: "course:remove_co_owner",
      targetUserId: "chi",
      approval,
    },
    Date.now(),
  ).effect).toBe("Deny");
});

it("does not remove current primary owner without transfer", () => {
  const actorB: VerifiedActor = { ...actor, userId: "binh" };
  const approvedForPrimary: VerifiedRemovalApproval = {
    ...approval,
    requesterId: "binh",
    targetUserId: "an",
    approvedByIds: ["chi"],
  };

  expect(decideOwnerCommand(
    actorB, course, snapshot,
    {
      action: "course:remove_co_owner",
      targetUserId: "an",
      approval: approvedForPrimary,
    },
    Date.now(),
  ).effect).toBe("Deny");
});
```

**Lưu ý test:** `forged` là dữ liệu thử để kiểm tra pure PDP. Trong production, `VerifiedRemovalApproval` phải được tạo từ workflow có thẩm quyền, không phải JSON client. Các fixture cũng cần thời gian giả lập ổn định để tránh test flaky.

### 23.3. Integration test PEP và trạng thái database

```text
Given: Hòa chỉ có relation editor trên course-42
When:  Hòa gọi API remove co-owner Chi
Then:  PEP từ chối
And:   owner set, ownerSetVersion không đổi
And:   không có OwnershipChanged event

Given: An và Bình đồng ý xóa Chi đúng proposal/version
When:  An thực thi remove co-owner
Then:  Chi bị revoke theo policy
And:   owner set còn An và Bình
And:   approval được consume, ownerSetVersion tăng
And:   audit và outbox chỉ phản ánh Applied sau commit

Given: An dùng approval xóa Chi để xóa Bình
When:  An đổi targetUserId trong request
Then:  approval binding không khớp
And:   Bình vẫn là owner, không event

Given: An đang có Permit và approval hợp lệ
When:  Bình bị thu hồi owner trước lúc commit
Then:  quorum guard không còn hợp lệ
And:   thao tác xóa Chi không commit

Given: một user ở tenant B đoán course-42 owner API
When:  Gửi approval ID hoặc owner ID thuộc tenant A
Then:  PEP từ chối/che giấu resource
And:   không tiết lộ owner list ngoài quyền
```

### 23.4. Concurrency, cache và lifecycle

Bổ sung test:

1. Hai owner cùng rời khi chỉ còn hai owner; không có trạng thái vô chủ.
2. Thêm owner và remove owner đồng thời; owner set revision xung đột hợp lệ.
3. Invitation expired/replayed không tạo active owner.
4. Co-owner bị suspended/removed khỏi tenant; quyền owner không còn hiệu lực.
5. Owner grant bị revoke nhưng cache PDP còn Permit.
6. Group member bị xóa, owner qua group phải hết hiệu lực theo chính sách.
7. Nested group cycle không làm evaluator treo hoặc tự Permit.
8. Một proposal được dùng hai lần, approval đã applied/consumed.
9. Reviewer và proposer là cùng user dưới hai session/role.
10. Owner set có user cùng tên ở tenant B; không match nhầm namespace.
11. PIP/approval store timeout; không thực thi.
12. GraphQL/REST/worker cùng action phải chặn tương đương.
13. Mass assignment qua PATCH content không thay owner list/primaryOwner.
14. Quyền `course:export_data` không suy chỉ từ co-owner nếu policy không cấp.
15. Log/audit không ghi access token hoặc dữ liệu cá nhân quá mức.

**Test âm tính phải kiểm tra side effects**, không chỉ mã HTTP. Ngược lại, test được Permit phải chứng minh thao tác hợp lệ có thể thành công, tránh một hệ thống lỗi từ chối mọi thứ nhưng tests âm tính vẫn xanh.

## 24. Bài tập thực hành: khóa học có nhiều đồng sở hữu

Một hệ thống đào tạo có:

```text
tenant-A:
  course-42:
    status=draft
    primaryOwner=An
    active direct co-owners={An,Bình,Chi}
    editor={Hòa}
    ownerSetVersion=21

tenant-B:
  course-99:
    active direct co-owners={Minh}
```

Các action cần thiết là `course:update_content`, `course:propose_co_owner`, `course:accept_co_ownership`, `course:remove_co_owner`, `course:transfer_primary_owner`, `course:delete`.

Hãy làm:

1. **Vẽ graph ReBAC** cho subject, tenant, course, owner/editor và mô tả quyền trực tiếp/gián tiếp.
2. **Lập ma trận quyền** cho viewer, editor, co-owner, tenant admin, platform operator theo từng action.
3. **Mô hình hóa ownership store** có status, expiry, ownerSetVersion, primary owner và composite tenant binding.
4. **Thiết kế lời mời:** An đề xuất Hòa làm owner; người nhận cần chứng minh điều gì và khi nào grant trở thành active?
5. **Xây policy quorum:** An muốn xóa Chi, Bình phê duyệt; ghi rõ quy tắc distinct identities, target binding, expiry, ownerSetVersion và số owner tối thiểu.
6. **Chống orphan:** cho An và Bình đồng thời rời một course chỉ có hai owner; mô tả transaction guard cần giữ invariant nào.
7. **Viết PEP/PDP:** giải quyết owner grants từ source-of-truth, tenant/resource binding và chỉ Permit action được cấp.
8. **Chống bypass:** giả mạo `ownerIds`, thay `tenantId`, gửi approval cho course khác, GraphQL và worker không qua guard.
9. **Audit/test:** lập ít nhất 12 ca gồm approved/expired/revoked, sai tenant, tự duyệt, owner cuối cùng, race, PIP timeout và cache stale.
10. **Recovery:** thiết kế một quy trình có kiểm soát khi mọi owner thật sự không còn đủ điều kiện (chẳng hạn nghỉ việc hoặc account bị vô hiệu hóa), không cấp owner vĩnh viễn cho admin tùy ý.

### Câu hỏi tự đánh giá

**Tình huống:** An và Bình là đồng sở hữu course 42. API cho phép An gửi `PATCH /courses/42` với `{"coOwnerIds":["an"]}` vì An là owner. Sau request, Bình mất quyền dù không có approval hoặc hành động quản trị riêng.

**Đáp án:** Hệ thống nhầm **quyền sửa nội dung** với **quyền quản trị ownership**, có thể kèm lỗi mass assignment. Shared ownership không cho mỗi owner tự ý xóa owner khác. Phải dùng action `course:remove_co_owner`, kiểm tra tenant, target, proposal/approval, quorum và owner-set revision, đồng thời bảo vệ kết quả trong transaction.

## Ghi nhớ

**Shared ownership là mô hình nhiều principal có quan hệ owner hợp lệ trên cùng resource**, giúp phân chia trách nhiệm và tránh phụ thuộc một người. Nhưng **owner relation không tự là toàn quyền**: thao tác đọc, sửa, publish, export, thêm/xóa co-owner, chuyển primary owner và xóa resource cần action và điều kiện riêng.

Để an toàn, phải gắn ownership với **resource và tenant authoritative**, quản lý lời mời/trạng thái/thu hồi, phân biệt direct với group-derived owner, bảo vệ đường ghi owner grants và tránh orphan. Với thay đổi nhạy cảm, **quorum, SoD, approval binding, owner set version và transaction guard** giúp ngăn tự cấp quyền, tự loại người khác và race condition. PIP cung cấp quan hệ tin cậy, PDP đánh giá policy, PEP thực thi tại server; kiểm toán và kiểm thử **no-side-effect** chứng minh rằng quyền đồng sở hữu được áp dụng đúng trong thực tế.
