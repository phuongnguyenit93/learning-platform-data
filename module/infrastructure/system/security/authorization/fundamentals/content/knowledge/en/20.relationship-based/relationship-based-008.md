# Team relationship: Phân quyền theo quan hệ nhóm trong ReBAC

## 1. Team relationship giải quyết vấn đề gì?

Trong một hệ thống cộng tác, người dùng thường được truy cập tài nguyên vì **họ thuộc một nhóm làm việc có quan hệ với tài nguyên đó**. Ví dụ, thành viên của nhóm `design` có thể xem tài liệu được chia sẻ cho `design`; người quản lý nhóm có thể chỉnh sửa bản nháp nếu chính sách cho phép. Quyền này không hoàn toàn được giải thích bằng một role toàn cục như `viewer` hoặc `editor`.

**Team relationship** là một loại quan hệ thường được sử dụng trong **Relationship-Based Access Control (ReBAC)**: chủ thể, nhóm và tài nguyên được liên kết bằng những quan hệ có ý nghĩa nghiệp vụ. PDP có thể xét một đường quan hệ hợp lệ để quyết định việc truy cập một đối tượng cụ thể.

```text
user:u17 --member_of--> team:design@T1
team:design@T1 --can_read--> document:D42@T1

Yêu cầu: can(u17, document:read, D42, context)?
```

Nếu cả hai quan hệ còn hiệu lực, tài liệu thuộc tenant được xác minh, và không có rào chắn bổ sung nào bị vi phạm, yêu cầu **có thể** được cho phép. Từ “có thể” rất quan trọng: quan hệ nhóm tạo **bằng chứng quyền tiềm năng**, không tự cấp `PERMIT` khi object bị xóa, tài khoản bị khóa, membership hết hạn, tài liệu nhạy cảm đòi MFA hoặc policy trả `DENY`.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài học này mở rộng nền tảng **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền theo object và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **team membership**, **team–resource grant**, **team hierarchy**, **role** và **ACL**.
2. Mô hình hóa điều kiện ReBAC từ đường quan hệ người dùng → nhóm → đối tượng.
3. Giải thích khi nào quan hệ nhóm trực tiếp và quan hệ nhóm kế thừa được phép chuyển thành quyền.
4. Thiết kế kiểm tra scope tenant, object state, classification, membership expiry và MFA.
5. Tránh lỗi vượt quyền từ nested team, quan hệ sai hướng, cache stale, graph traversal hoặc liên kết chéo tenant.
6. Viết ví dụ server-side và kiểm thử gồm happy path, `DENY`, lỗi PIP/PDP và cập nhật đồng thời.

## 2. Các thành phần của quan hệ nhóm

Không nên dùng một nhãn duy nhất như `belongsTo` cho mọi quan hệ. Từng quan hệ mang một ngữ nghĩa và phạm vi riêng:

| Quan hệ | Ví dụ | Ý nghĩa | Điều **không** tự suy ra |
| --- | --- | --- | --- |
| `member_of` | `u17 → design@T1` | Subject là thành viên nhóm | Không tự đọc mọi tài liệu của nhóm |
| `maintainer_of` | `u21 → design@T1` | Có trách nhiệm duy trì nhóm theo policy | Không tự là quản trị tenant |
| `parent_team` | `frontend → engineering` | Một nhóm nằm dưới nhóm khác | Không tự kế thừa mọi đặc quyền nhóm cha |
| `can_read` | `design@T1 → D42` | Nhóm có thể là nguồn cấp quyền đọc D42 | Không có quyền sửa D42 |
| `can_comment` | `design@T1 → D42` | Nhóm có thể bình luận nếu state phù hợp | Không tự được publish |
| `can_edit` | `design@T1 → D42` | Nhóm có thể chỉnh sửa theo policy | Không đổi owner/ACL/tenant |
| `owns` | `design@T1 → project:P8` | Nhóm sở hữu project trong miền nghiệp vụ | Không tự mở mọi quyền trên resource con |
| `assigned_to` | `ticket:K9 → design@T1` | Ticket được giao cho nhóm xử lý | Không tự thay thế ACL đọc dữ liệu restricted |
| `shared_with` | `D42 → design@T1` | Tài liệu được chia sẻ cho nhóm | Chưa biết chính xác action nào được cấp |

Các tên trên là **ví dụ**. Một số hệ thống dùng tuple `object#relation@subject`, một số dùng bảng quan hệ hoặc graph database. Quan trọng hơn cú pháp là **ý nghĩa đã được phê duyệt**, chiều của cạnh, scope và điều kiện hiệu lực.

### Ba lớp câu hỏi bắt buộc

1. **Chủ thể có quan hệ hợp lệ với nhóm không?** Membership còn active, đúng tenant, chưa hết hạn, không bị vô hiệu?
2. **Nhóm có quan hệ quyền phù hợp với object không?** D42 có `can_read` cho nhóm đó không, grant còn hiệu lực không?
3. **Request có đáp ứng policy toàn cục và context không?** Object thuộc tenant nào, state/classification là gì, MFA có đủ không?

Chỉ khi đủ cả ba lớp và quyết định cuối là `PERMIT`, PEP mới được thực hiện action.

## 3. ReBAC khác RBAC, ABAC và ACL như thế nào?

Các mô hình có thể phối hợp, không phải lựa chọn loại trừ nhau.

| Mô hình | Điểm nhấn | Ví dụ |
| --- | --- | --- |
| **RBAC** | Vai trò và tập permission | `editor` có `document:update-content` |
| **ABAC** | Điều kiện theo thuộc tính subject/resource/context | Chỉ sửa khi `status=draft` và MFA hợp lệ |
| **ACL** | Danh sách quyền gắn với tài nguyên | D42 cho nhóm `design` quyền đọc |
| **ReBAC** | Quan hệ và đường đi giữa các thực thể | u17 thuộc `frontend`, `frontend` là nhóm con của `engineering`, D42 chia sẻ cho `engineering` |

RBAC có thể dùng để xác định **loại function** một subject được gọi; ReBAC giúp trả lời **chủ thể liên quan thế nào tới object cụ thể**; ABAC thêm những rào chắn như tenant, trạng thái, classification và thời điểm.

Ví dụ quy tắc đọc:

```text
PERMIT document:read khi:
  subject.active == true
  AND subject có membership hợp lệ trong verifiedActiveTenant
  AND resource.tenantId == verifiedActiveTenant
  AND tồn tại đường quan hệ nhóm được policy cho phép tới resource
  AND resource.status != deleted
  AND (resource.classification != restricted OR trustedMfa == true)
  AND không có rào chắn deny bắt buộc nào
```

**Không đồng nhất “có đường đi trên graph” với “được quyền”.** Đường đi phải gồm **những loại quan hệ được phép sử dụng cho đúng action**; không phải mọi cạnh đều có thể bị nối tùy ý.

## 4. Ví dụ xuyên suốt: Nhóm làm việc trong SaaS đa tenant

Giả sử ứng dụng quản lý tài liệu có hai tenant độc lập:

```text
Tenant T1:
  Teams: engineering, frontend, design
  Users: An (u17), Bình (u21), Chi (u31)
  Documents: D42, D43, D44

Tenant T2:
  Teams: design
  Users: Dũng (u40)
  Documents: D90
```

Quy tắc nghiệp vụ:

1. Mọi subject phải có tài khoản và membership **đang hoạt động** ở tenant được server xác minh.
2. Team phải thuộc tenant hiện hành và còn hoạt động.
3. Một document chỉ được truy cập qua grant cho team **cùng tenant**.
4. Thành viên trực tiếp hoặc thành viên của nhóm con có thể thừa hưởng **quyền đọc/bình luận** từ nhóm cha nếu chính sách hierarchy đã cho phép.
5. `can_edit` chỉ áp dụng cho thành viên `maintainer` **trực tiếp** của team được grant `edit` trong ví dụ này; không tự kế thừa qua nhóm cha.
6. Không xem document `deleted`; document `restricted` đòi MFA hợp lệ.
7. Sửa content chỉ được thực hiện khi `status=draft`; bình luận chỉ khi `status=in_review`.
8. Share hoặc quản lý team không tự được cho phép từ quyền đọc, bình luận hoặc sửa.

### Ma trận tài nguyên và quan hệ

| Resource | Tenant | Trạng thái | Classification | Grant cho team |
| --- | --- | --- | --- | --- |
| D42 | T1 | `published` | `internal` | `engineering → read` |
| D43 | T1 | `in_review` | `internal` | `design → read, comment` |
| D44 | T1 | `draft` | `restricted` | `design → read, edit` |
| D90 | T2 | `published` | `internal` | `design@T2 → read` |

| User | Membership đã xác minh | Quan hệ bổ sung |
| --- | --- | --- |
| An | `member@frontend@T1` | `frontend` là nhóm con của `engineering` |
| Bình | `maintainer@design@T1` | Không là thành viên `design@T2` |
| Chi | `member@design@T1` | Không phải maintainer |
| Dũng | `member@design@T2` | Không có role/membership tại T1 |

Ví dụ kết quả:

- An có thể đọc D42 nếu kế thừa `read` từ nhóm cha được bật và điều kiện object/context đều thỏa.
- An **không** tự được sửa D42; quan hệ cha không mang `edit`.
- Chi có thể bình luận D43 khi có grant `comment`, document đang `in_review` và membership còn hợp lệ.
- Bình có thể sửa D44 nếu đang có MFA theo yêu cầu và trạng thái còn là `draft`.
- Bình không thể đọc D90 bằng quan hệ `design@T1`, dù hai tenant có team trùng tên.

**Tên team không phải định danh quyền.** `design@T1` và `design@T2` là hai thực thể khác nhau, nên dùng ID ổn định gắn với tenant hoặc khóa có scope.

## 5. Đồ thị quan hệ và chiều của cạnh

Một graph đơn giản có thể được biểu diễn:

```mermaid
flowchart LR
    A["An / u17"] -->|member_of| B["frontend@T1"]
    B -->|child_of| C["engineering@T1"]
    C -->|can_read| D["Document D42@T1"]
    E["Bình / u21"] -->|maintainer_of| F["design@T1"]
    F -->|can_edit| G["Document D44@T1"]
    H["design@T2"] -->|can_read| I["Document D90@T2"]
```

Đường đọc hợp lệ của An:

```text
u17 -> member_of(frontend@T1)
    -> child_of(engineering@T1)
    -> can_read(D42@T1)
```

Đường ghi của Bình:

```text
u21 -> direct_maintainer_of(design@T1)
    -> can_edit(D44@T1)

Và còn phải thỏa D44.status=draft, MFA và các rào chắn khác.
```

Chiều `child_of` được định nghĩa là **thành viên nhóm con có thể thừa hưởng quyền cho nhóm cha** đối với action được cho phép. Một hệ thống khác có thể chọn mô hình ngược hoặc không kế thừa. Không được suy ngữ nghĩa từ vị trí node trên sơ đồ.

### Không có “đường đi bất kỳ” nào là hợp lệ

Ví dụ graph có các cạnh `created_by`, `assigned_to`, `reports_to`, `team_owner`, `viewer` không có nghĩa cứ nối được từ user tới object là được quyền. Policy phải định nghĩa **một biểu thức quan hệ có kiểu**, chẳng hạn:

```text
can_read(document) =
  direct_member_of(document.readTeams)
  OR descendant_member_of(document.readTeams)

can_edit(document) =
  direct_maintainer_of(document.editTeams)
  AND document.status == draft
```

Hai biểu thức khác nhau **cố ý không cho `edit` thừa hưởng như `read`**.

## 6. Team membership: trực tiếp, gián tiếp và thời hạn

Một membership không nên là chuỗi `userId + teamName` đơn giản. Nó thường cần:

| Trường | Ý nghĩa |
| --- | --- |
| `subjectId` | ID đã xác thực của user/service principal |
| `teamId` | Nhóm cụ thể, không chỉ tên hiển thị |
| `tenantId` | Phạm vi tenant của membership |
| `membershipRole` | `member` hoặc `maintainer` trong ví dụ |
| `active` | Binding còn được dùng không? |
| `grantedBy`, `source` | Được cấp trực tiếp hay từ IAM/group sync |
| `validFromUtc`, `expiresAtUtc` | Khoảng hiệu lực rõ ràng nếu có |
| `revision` | Phiên bản phục vụ quản lý thay đổi/cache |

**Direct membership** là binding user–team được cấp ở nguồn có thẩm quyền. **Effective membership** có thể được tính từ direct membership cộng những quan hệ kế thừa được policy chấp thuận.

Nếu quyền đến từ nhóm IAM/IdP đồng bộ, việc xóa bản ghi trong ứng dụng có thể bị job đồng bộ cấp lại. Khi thu hồi, phải biết **nguồn cấp gốc** và kiểm chứng hiệu lực sau khi thay đổi.

### Không tự nâng role khi kế thừa

Giả sử An là `maintainer@frontend`, nhưng `frontend` là nhóm con của `engineering`. Một quy tắc an toàn có thể cho An **thừa hưởng quyền đọc** của engineering, **không** tự biến An thành `maintainer@engineering`. Kế thừa role cao phải là quyết định thiết kế riêng, có đánh giá tác động và test.

Ngoài ra, membership `active=true` nhưng tài khoản subject bị khóa hoặc team ở trạng thái `disabled` vẫn không đủ cho phép; các rào chắn toàn cục cần được áp.

## 7. Team–resource grant: quyền nào, trên object nào?

Team relationship chỉ có ý nghĩa cấp quyền khi liên kết tới **resource và action được định nghĩa**.

```text
TeamResourceGrant {
  teamId,
  tenantId,
  resourceType,
  resourceId,
  permission,      // read | comment | edit
  active,
  expiresAtUtc,
  revision,
  grantedBy
}
```

### So sánh các cách biểu diễn

| Cách biểu diễn | Ví dụ | Điều cần bảo đảm |
| --- | --- | --- |
| Tuple quan hệ | `document:D42#reader@team:engineering` | Relation `reader` được map đúng action |
| Bảng ACL team | `(D42, engineering, read, T1)` | Grant mang tenant và trạng thái hiệu lực |
| Policy DSL | `hasTeamRelation(user,D42,"reader")` | Hàm trả kết quả đáng tin, không bỏ qua tenant |
| Graph database | Edge `team --can_read--> document` | Edge type, traversal và source kiểm soát |

Không tự suy rằng vì team được gán `owner_of(project)` thì nó có `delete` trên **mọi** document trong project. Muốn kế thừa quyền qua project, policy phải định nghĩa các cạnh cha–con, quyền được kế thừa, quy tắc loại trừ và giới hạn scope.

### Một action có thể được cấp bởi nhiều đường

Ví dụ D42 có cả grant `engineering → read` và `design → read`. Người dùng thuộc một trong hai nhóm có thể đạt điều kiện đọc. Thu hồi grant engineering **không chứng minh** người đó mất quyền nếu họ vẫn thuộc design hoặc còn ACL trực tiếp.

Vì vậy, cần phân biệt **thu hồi một nguồn grant** với **loại bỏ effective permission**. Sau thay đổi phải đánh giá lại quyết định thực tế trên object.

## 8. Nested team: chỉ kế thừa những quyền được policy cho phép

Nested team giúp mô hình hóa cấu trúc tổ chức:

```mermaid
flowchart BT
    A["frontend@T1"] -->|child_of| B["engineering@T1"]
    C["backend@T1"] -->|child_of| B
    D["engineering@T1"] -->|can_read| E["D42@T1"]
```

Theo quy tắc mẫu, member của `frontend` và `backend` có thể được **xét** quyền đọc D42 qua `engineering`. Nhưng việc kế thừa mang theo nhiều rủi ro:

1. **Chu trình:** `team A → B → A` gây recursion vô hạn nếu không phát hiện.
2. **Depth quá lớn:** traversal có thể tốn tài nguyên hoặc vượt deadline authorization.
3. **Grant nhạy cảm lan rộng:** một edge mới có thể thêm hàng nghìn thành viên gián tiếp vào nhóm được chia sẻ.
4. **Role escalation:** nếu `maintainer` hoặc `admin` bị kế thừa bừa bãi, user có quyền quản trị ngoài ý định.
5. **Cross-tenant edge:** nhóm `T1` làm con của nhóm `T2` có thể phá isolation.
6. **Nguồn dữ liệu không thống nhất:** edge đã thu hồi ở IAM nhưng còn cache tại PIP.

### Hợp đồng kế thừa khuyến nghị

```text
Allowed inheritance:
  - member_of(child) + child_of(child,parent)
      => effective_membership(parent) với quyền read/comment

Disallowed by default:
  - maintainer_of(child) => maintainer_of(parent)
  - can_edit(parent) => can_edit(child's user)
  - cross-tenant relation
  - traversal qua edge unknown/disabled/expired
```

Nếu doanh nghiệp cần kế thừa edit/admin, nên thiết kế **permission riêng** và có đánh giá tác động, giới hạn depth/scope, kiểm soát SoD và approval chặt.

### Phải biết khi nào graph thay đổi

Thêm một team con vào parent có thể mở quyền cho **mọi thành viên nhóm con**, không cần cấp mới từng người. Vì vậy, thay đổi `parent_team` trong ReBAC cũng là **thay đổi authorization**, cần diff, phê duyệt, audit, test và cache invalidation.

## 9. Scope tenant và giới hạn đường quan hệ

Một lỗi nghiêm trọng là chỉ kiểm tra membership bằng `teamId` nhưng truy vấn resource theo `documentId`, bỏ qua `tenantId`. Trong SaaS, mỗi cạnh phải được xác minh cùng scope:

```text
subjectMembership.tenantId
  == team.tenantId
  == teamParentEdge.tenantId (nếu dùng)
  == documentTeamGrant.tenantId
  == document.tenantId
  == verifiedActiveTenantId
```

Đây là điều kiện **minh họa cho hệ thống không cho chia sẻ liên tenant**. Nếu sản phẩm thực sự hỗ trợ cộng tác liên tenant, cần thiết kế cơ chế chia sẻ tường minh với invitation, audience, tenant nguồn/đích, phạm vi, approval và thu hồi; không bỏ so sánh tenant một cách chung chung.

| Dữ kiện | Cần xác minh ở đâu? | Không được tin |
| --- | --- | --- |
| `subjectId` | Token/session đã xác thực | Header `X-User-ID` tự gửi |
| `activeTenantId` | Resolver server kiểm chứng membership | `tenantId` trong URL/body chưa kiểm chứng |
| `teamId`, `team.tenantId` | Team store có thẩm quyền | Tên nhóm hiển thị |
| `member_of`, `maintainer_of` | Membership store/IAM | Cờ `isTeamMember` do client gửi |
| `child_of` | Team hierarchy store đã validate | Đồ thị do client tự khai |
| `document.tenantId`, `status` | Database/resource service | JSON `resourceTenantId` của client |
| `can_read`, `can_edit` | ACL/grant store có quyền quản trị | Danh sách `permissions` client cung cấp |
| MFA/clock | Session/IdP/clock tin cậy | Header `mfa=true`, timestamp tự khai |

**BOLA/IDOR** vẫn có thể xảy ra dù graph membership đúng: kẻ tấn công thay `documentId` của một đối tượng cùng tenant nhưng không được chia sẻ cho team của họ. Kiểm tra chỉ theo tenant là **chưa đủ**.

## 10. Ví dụ ma trận quyết định theo quan hệ nhóm

Giả sử policy tại mục 4 đã được phát hành:

| Request | Đường quan hệ | Resource/context | Kết quả |
| --- | --- | --- | --- |
| An đọc D42 | `member@frontend → parent engineering → read D42` | `internal`, cùng T1, published | `PERMIT` |
| An sửa D42 | Chỉ có đường đọc gián tiếp | Không có direct maintainer/edit | `DENY` |
| Chi bình luận D43 | `member@design → comment D43` | `in_review`, cùng T1 | `PERMIT` |
| Chi sửa D44 | `member@design → edit D44` | Không phải direct maintainer | `DENY` |
| Bình sửa D44 | `maintainer@design → edit D44` | `draft`, `restricted`, MFA hợp lệ | `PERMIT` |
| Bình sửa D44 khi chưa MFA | Đường edit hợp lệ | Restricted nhưng MFA=false | `DENY` |
| Bình đọc D90 | Membership `design@T1` | D90/`design@T2` | `DENY` |
| An đọc D43 | Không có đường tới `design` | Cùng tenant nhưng không có grant | `DENY` |
| User bị thu hồi team membership | Không còn đường tin cậy | D42 vẫn published | `DENY` nếu không còn nguồn grant khác |
| Edge `child_of` bị PIP timeout | Không kiểm chứng được đường | Chưa có đủ dữ kiện | Lỗi đánh giá/`INDETERMINATE`; không thực thi |
| Team bị disabled | Quan hệ lưu trong DB vẫn còn | Team không active | `DENY` |
| D43 chuyển sang `deleted` | Đường comment vẫn còn | Object state không hợp lệ | `DENY` |

**Lưu ý:** `PERMIT` trong bảng chỉ áp dụng khi các điều kiện chung còn thỏa. Một quyết định đã tính trên snapshot cũ không tự có hiệu lực vô hạn.

## 11. Mô hình lưu trữ relational: tách membership, hierarchy và grant

Một thiết kế tham khảo:

```sql
-- Lược đồ SQL rút gọn; tên bảng/cột mang tính minh họa.
CREATE TABLE teams (
  id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  status TEXT NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE team_memberships (
  tenant_id TEXT NOT NULL,
  team_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  membership_role TEXT NOT NULL,  -- member | maintainer
  active BOOLEAN NOT NULL,
  valid_from_utc TIMESTAMPTZ NOT NULL,
  expires_at_utc TIMESTAMPTZ,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, team_id, subject_id),
  FOREIGN KEY (tenant_id, team_id) REFERENCES teams(tenant_id, id)
);

CREATE TABLE team_parent_edges (
  tenant_id TEXT NOT NULL,
  child_team_id TEXT NOT NULL,
  parent_team_id TEXT NOT NULL,
  active BOOLEAN NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, child_team_id, parent_team_id),
  FOREIGN KEY (tenant_id, child_team_id) REFERENCES teams(tenant_id, id),
  FOREIGN KEY (tenant_id, parent_team_id) REFERENCES teams(tenant_id, id)
);

CREATE TABLE document_team_grants (
  tenant_id TEXT NOT NULL,
  document_id TEXT NOT NULL,
  team_id TEXT NOT NULL,
  permission TEXT NOT NULL,  -- read | comment | edit
  active BOOLEAN NOT NULL,
  expires_at_utc TIMESTAMPTZ,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, document_id, team_id, permission),
  FOREIGN KEY (tenant_id, team_id) REFERENCES teams(tenant_id, id)
);
```

**Đây chưa phải toàn bộ DDL production**: cần bảng `documents`, foreign key tới object, check constraint/enum, index, cơ chế chống chu trình, kiểm soát actor được thay edge/grant và quy tắc retention/audit. `FOREIGN KEY (tenant_id, ...)` giúp giảm lỗi cross-tenant nhưng **không thay thế kiểm tra quyền của caller**.

### Phân biệt role trong team và permission trên resource

`membership_role=maintainer` **không tự chứa permission edit tất cả document**. Nó chỉ là một điều kiện trong policy khi object đã có grant `edit` cho đúng team. Cần tách:

```text
canEdit(u17, D44) =
  directMaintainer(u17, team:design@T1)
  AND grant(team:design@T1, D44, edit)
  AND D44.status == draft
  AND D44.tenantId == T1
  AND context hợp lệ
```

Chỉ `membership_role=maintainer` nhưng không có grant `edit` thì không được sửa; chỉ có grant `edit` nhưng user là `member` thường cũng không được sửa trong ví dụ.

## 12. SQL: kiểm tra đường quan hệ với recursive CTE

Với quan hệ `child → parent`, có thể lấy tập team cấp trên mà subject được thừa hưởng quyền **đọc**. Ví dụ dưới là một phần của phép kiểm tra `document:read`, không phải toàn bộ PDP:

```sql
-- PostgreSQL minh họa. Các tham số được bind, không nối chuỗi SQL.
-- Subject, tenant và thời điểm do backend kiểm chứng.
WITH RECURSIVE reachable(team_id, depth) AS (
  SELECT m.team_id, 0
  FROM team_memberships AS m
  JOIN teams AS t
    ON t.tenant_id = m.tenant_id AND t.id = m.team_id
  WHERE m.subject_id = :subject_id
    AND m.tenant_id = :verified_tenant_id
    AND m.active = TRUE
    AND t.status = 'active'
    AND m.valid_from_utc <= :trusted_now
    AND (m.expires_at_utc IS NULL OR :trusted_now < m.expires_at_utc)

  UNION ALL

  SELECT e.parent_team_id, reachable.depth + 1
  FROM reachable
  JOIN team_parent_edges AS e
    ON e.child_team_id = reachable.team_id
   AND e.tenant_id = :verified_tenant_id
   AND e.active = TRUE
  JOIN teams AS parent
    ON parent.tenant_id = :verified_tenant_id
   AND parent.id = e.parent_team_id
   AND parent.status = 'active'
  WHERE reachable.depth < :max_inheritance_depth
)
SELECT EXISTS (
  SELECT 1
  FROM reachable AS rt
  JOIN document_team_grants AS g
    ON g.team_id = rt.team_id
   AND g.tenant_id = :verified_tenant_id
   AND g.document_id = :document_id
   AND g.permission = 'read'
   AND g.active = TRUE
   AND (g.expires_at_utc IS NULL OR :trusted_now < g.expires_at_utc)
) AS has_team_read_grant;
```

**Không dùng câu SQL này như toàn bộ điều kiện `PERMIT`.** Nó không chứng minh rằng document có thật, thuộc đúng tenant, còn trạng thái hợp lệ, hay phiên đã MFA cho tài liệu `restricted`. Những điều kiện đó cần được kiểm tra tại PDP/service trước khi PEP trả dữ liệu.

`UNION ALL` cộng với `max_inheritance_depth` chặn vòng lặp vô hạn về mặt độ sâu, **nhưng không tự phát hiện chu trình hay giới hạn tổng số node**. Hệ thống cần:

- Kiểm tra graph acyclic lúc tạo/thay edge, hoặc dùng traversal có visited/cycle detection rõ ràng.
- Giới hạn thời gian, số node/edge và tài nguyên của truy vấn.
- Không cho graph quá sâu bị **cho phép** bằng đường suy luận không đầy đủ; khi không thể kết luận, không cấp quyền.
- Xem xét snapshot/consistency của membership, hierarchy và grant.
- Xác minh `tenant_id` trên **document thực**; không chỉ trên grant.

Khi dùng `read` được kế thừa, **đừng tái sử dụng recursive query này để ngầm cấp edit/admin**.

## 13. TypeScript: mô hình graph có nguồn và phiên bản

Ví dụ sau minh họa thuật toán độc lập framework. Dữ liệu đầu vào giả định đã được tải bằng PIP từ nguồn tin cậy và **được kiểm tra schema runtime**, bao gồm ID, tenant, revision, trạng thái và timestamp.

```ts
type TeamRole = "member" | "maintainer";
type TeamPermission = "read" | "comment" | "edit";

type Team = {
  id: string;
  tenantId: string;
  active: boolean;
  revision: number;
};
type Membership = {
  subjectId: string;
  teamId: string;
  tenantId: string;
  role: TeamRole;
  active: boolean;
  validFromUtc: string;
  expiresAtUtc: string | null;
};
type ParentEdge = {
  childTeamId: string;
  parentTeamId: string;
  tenantId: string;
  active: boolean;
};
type TeamGrant = {
  teamId: string;
  documentId: string;
  tenantId: string;
  permission: TeamPermission;
  active: boolean;
  expiresAtUtc: string | null;
};
type Document = {
  id: string;
  tenantId: string;
  status: "draft" | "in_review" | "published" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};
type GraphSnapshot = {
  teams: readonly Team[];
  memberships: readonly Membership[];
  parentEdges: readonly ParentEdge[];
  grants: readonly TeamGrant[];
  // Adapter phải đảm bảo snapshot đầy đủ, nhất quán theo policy.
  snapshotRevision: string;
};
type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };
```

Đây là cấu trúc **data-oriented** phục vụ ví dụ, không đòi hệ thống thực dùng các type này. Trong production, nếu một PIP chỉ trả một phần graph do timeout nhưng adapter trình bày như “toàn bộ dữ liệu”, evaluator có thể đưa ra quyết định thiếu căn cứ. Giao thức PIP cần nêu tính đầy đủ, độ tươi và lỗi rõ ràng.

## 14. TypeScript: tính effective team theo chiều kế thừa được duyệt

Phần này cho **read/comment được kế thừa qua nhóm cha**. Edit chỉ dùng direct maintainer và sẽ được đánh giá riêng.

```ts
function isValidAt(expiresAtUtc: string | null, nowMs: number): boolean {
  if (expiresAtUtc === null) return true;
  if (typeof expiresAtUtc !== "string" || !expiresAtUtc.endsWith("Z")) {
    throw new Error("invalid-expiry");
  }
  const expiry = Date.parse(expiresAtUtc);
  if (!Number.isFinite(expiry)) throw new Error("invalid-expiry");
  return nowMs < expiry;
}

function hasStartedAt(validFromUtc: string, nowMs: number): boolean {
  if (typeof validFromUtc !== "string" || !validFromUtc.endsWith("Z")) {
    throw new Error("invalid-membership-start");
  }
  const start = Date.parse(validFromUtc);
  if (!Number.isFinite(start)) throw new Error("invalid-membership-start");
  return start <= nowMs;
}

function resolveReadableTeamIds(
  subjectId: string,
  verifiedTenantId: string,
  snapshot: GraphSnapshot,
  nowMs: number,
): ReadonlySet<string> {
  if (!Number.isFinite(nowMs) || !snapshot.snapshotRevision) {
    throw new Error("invalid-authorization-snapshot");
  }
  const activeTeams = new Map<string, Team>();
  for (const t of snapshot.teams) {
    if (t.tenantId !== verifiedTenantId) {
      throw new Error("cross-tenant-team-in-snapshot");
    }
    if (typeof t.active !== "boolean" ||
        !Number.isSafeInteger(t.revision) || t.revision < 0) {
      throw new Error("invalid-team-attributes");
    }
    if (t.active) activeTeams.set(t.id, t);
  }

  const queue: { teamId: string; depth: number }[] = [];
  for (const membership of snapshot.memberships) {
    if (membership.tenantId !== verifiedTenantId) {
      throw new Error("cross-tenant-membership-in-snapshot");
    }
    if ((membership.role !== "member" &&
         membership.role !== "maintainer") ||
        typeof membership.active !== "boolean") {
      throw new Error("invalid-membership-attributes");
    }
    if (membership.subjectId !== subjectId || !membership.active ||
        !hasStartedAt(membership.validFromUtc, nowMs) ||
        !isValidAt(membership.expiresAtUtc, nowMs)) continue;
    if (activeTeams.has(membership.teamId)) {
      queue.push({ teamId: membership.teamId, depth: 0 });
    }
  }

  const parentsByChild = new Map<string, string[]>();
  for (const edge of snapshot.parentEdges) {
    if (edge.tenantId !== verifiedTenantId) {
      throw new Error("cross-tenant-hierarchy-edge");
    }
    if (!edge.active) continue;
    if (!activeTeams.has(edge.childTeamId) ||
        !activeTeams.has(edge.parentTeamId)) continue;
    const list = parentsByChild.get(edge.childTeamId) ?? [];
    list.push(edge.parentTeamId);
    parentsByChild.set(edge.childTeamId, list);
  }

  const visited = new Set<string>();
  const maxDepth = 8;
  const maxTeams = 1000;
  // Với graph đã được validate không có cycle; visited còn chống lặp.
  for (let index = 0; index < queue.length; index++) {
    const { teamId, depth } = queue[index];
    if (visited.has(teamId)) continue;
    visited.add(teamId);
    if (visited.size > maxTeams) throw new Error("graph-too-large");
    const parents = parentsByChild.get(teamId) ?? [];
    if (depth >= maxDepth && parents.length > 0) {
      throw new Error("graph-inheritance-too-deep");
    }
    for (const parentTeamId of parents) {
      queue.push({ teamId: parentTeamId, depth: depth + 1 });
    }
  }
  return visited;
}
```

`maxDepth=8`, `maxTeams=1000` là **ngưỡng minh họa**, không phải chuẩn chung. Nếu graph thực sự dài hơn ngưỡng, hàm **ném lỗi và PEP không cấp quyền**, thay vì coi tập thiếu dữ liệu là bằng chứng có quyền. Adapter phải kiểm tra `role` và dữ liệu tenant của cả grant; phần ví dụ trên chỉ tính team có thể đọc, chưa trả `PERMIT`.

### Vì sao không `return true` nếu tìm thấy tên team?

User có thể nằm trong `design@T1` nhưng document được chia sẻ cho `design@T2`. So sánh tên hoặc ID không kèm tenant làm tăng nguy cơ **cross-tenant privilege**. Ngoài ra, quan hệ hợp lệ ở một thời điểm có thể đã hết hạn hoặc bị thu hồi.

## 15. TypeScript: đánh giá action theo graph và object context

Trong ví dụ này:

- `document:read` cần grant `read` của một team trong tập readable.
- `document:comment:create` cần grant `comment`, chỉ với `in_review`, và cần quyền đọc cùng object.
- `document:update-content` cần `edit` grant của **team mà subject là direct maintainer**, chỉ với `draft`.
- `restricted` yêu cầu MFA cho cả đọc, bình luận và sửa.

```ts
type AuthzInput = {
  subjectId: string;
  verifiedTenantId: string;
  action: string;
  subjectActive: boolean;
  tenantMembershipActive: boolean;
  document: Document | null;
  mfaVerified: boolean;
  trustedNowMs: number;
};

function evaluateTeamDocumentAccess(
  input: AuthzInput,
  snapshot: GraphSnapshot,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!input.subjectActive || !input.tenantMembershipActive) {
    return deny("inactive-subject-or-tenant-membership");
  }
  if (typeof input.mfaVerified !== "boolean" ||
      !Number.isFinite(input.trustedNowMs)) {
    throw new Error("invalid-context-attributes");
  }
  const doc = input.document;
  if (!doc) return deny("document-not-found");
  if (doc.tenantId !== input.verifiedTenantId) {
    return deny("cross-tenant-resource");
  }
  if ((doc.status !== "draft" && doc.status !== "in_review" &&
       doc.status !== "published" && doc.status !== "deleted") ||
      (doc.classification !== "internal" &&
       doc.classification !== "restricted") ||
      !Number.isSafeInteger(doc.version) || doc.version < 0) {
    throw new Error("invalid-resource-attributes");
  }
  if (doc.status === "deleted") return deny("deleted-resource");
  if (doc.classification === "restricted" && input.mfaVerified !== true) {
    return deny("restricted-requires-mfa");
  }

  const readableTeamIds = resolveReadableTeamIds(
    input.subjectId, input.verifiedTenantId, snapshot, input.trustedNowMs
  );

  // Kiểm tra toàn bộ grant trước khi tìm match; tránh .some() dừng sớm
  // trước một grant sai tenant/permission trong snapshot.
  for (const g of snapshot.grants) {
    if (g.tenantId !== input.verifiedTenantId ||
        (g.permission !== "read" && g.permission !== "comment" &&
         g.permission !== "edit") ||
        typeof g.active !== "boolean") {
      throw new Error("invalid-grant-attributes");
    }
  }

  const teamHasGrant = (
    candidateTeamIds: ReadonlySet<string>,
    permission: TeamPermission,
  ) => snapshot.grants.some(g => {
    if (g.tenantId !== input.verifiedTenantId) {
      throw new Error("cross-tenant-grant-in-snapshot");
    }
    return g.documentId === doc.id &&
      g.permission === permission && g.active &&
      isValidAt(g.expiresAtUtc, input.trustedNowMs) &&
      candidateTeamIds.has(g.teamId);
  });

  switch (input.action) {
    case "document:read":
      if (teamHasGrant(readableTeamIds, "read")) {
        return { effect: "PERMIT", reasonCode: "team-read-grant" };
      }
      break;

    case "document:comment:create":
      if (doc.status === "in_review" &&
          teamHasGrant(readableTeamIds, "comment") &&
          teamHasGrant(readableTeamIds, "read")) {
        return { effect: "PERMIT", reasonCode: "team-comment-grant" };
      }
      break;

    case "document:update-content": {
      const maintainerTeamIds = new Set(
        snapshot.memberships.filter(m =>
          m.tenantId === input.verifiedTenantId &&
          m.subjectId === input.subjectId &&
          m.active && m.role === "maintainer" &&
          readableTeamIds.has(m.teamId) && // Team trực tiếp phải active.
          hasStartedAt(m.validFromUtc, input.trustedNowMs) &&
          isValidAt(m.expiresAtUtc, input.trustedNowMs)
        ).map(m => m.teamId)
      );
      if (doc.status === "draft" &&
          teamHasGrant(maintainerTeamIds, "edit")) {
        return { effect: "PERMIT", reasonCode: "direct-maintainer-edit" };
      }
      break;
    }
  }
  return deny("no-applicable-team-permission");
}
```

**Giới hạn quan trọng của mã minh họa:** input và graph vẫn phải được **validate schema runtime ở adapter** trước khi gọi hàm, gồm ID tenant, danh sách đầy đủ, timestamp hợp lệ, kiểu của tất cả trường và chiều/cấu trúc graph. Mã đã kiểm tra các enum, trạng thái nhóm, thời điểm membership và direct maintainer ở những nhánh chính, nhưng **không thay thế bộ validator đầy đủ hoặc kiểm tra snapshot nhất quán ở production**. Nếu metadata bất thường hoặc PIP không thể bảo đảm đầy đủ, **throw/lỗi đánh giá** và PEP không được thực thi.

Không có nhánh cho `document:share`, `document:delete`, `team:grant-membership` hoặc `team:update-hierarchy`: các action đó **không được phép** bởi evaluator này, dù subject là maintainer.

## 16. PEP: thu thập quan hệ từ nguồn tin cậy và chặn ở server

Một handler đọc document theo ID cần thu thập membership, resource, grant và graph đã xác minh.

```ts
async function readSharedDocument(request: Request, documentId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedActiveTenant(session, request);

  let decision: Decision;
  let document: Document | null;
  try {
    // Adapter chịu trách nhiệm scope, schema, nguồn dữ liệu và tính đầy đủ.
    const data = await loadTeamAuthorizationSnapshot({
      subjectId: session.userId,
      tenantId,
      documentId,
    });
    document = data.document;
    decision = evaluateTeamDocumentAccess({
      subjectId: session.userId,
      verifiedTenantId: tenantId,
      action: "document:read", // Action từ route server.
      subjectActive: data.subjectActive,
      tenantMembershipActive: data.tenantMembershipActive,
      document,
      mfaVerified: await verifiedMfaState(session),
      trustedNowMs: trustedServerNowMs(),
    }, data.graph);
  } catch (error) {
    await recordAuthzEvaluationFailureBestEffort({
      action: "document:read",
      documentId,
      reason: "relationship-context-unavailable",
    });
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "PERMIT" || !document) {
    await auditDeniedReadBestEffort({
      action: "document:read",
      documentId,
      reasonCode: decision.reasonCode,
    });
    throw new ForbiddenOrNotFoundError();
  }

  // Projection theo field policy: team-read không mặc định trả mọi field.
  return loadAuthorizedDocumentView({
    documentId: document.id,
    tenantId,
    actorId: session.userId,
    checkedDocumentVersion: document.version,
  });
}
```

Đây là **pseudocode TypeScript**, không phải SDK cụ thể. Việc tải response sau decision cần được bảo vệ khỏi thay đổi object/scope giữa các bước; nếu yêu cầu nhất quán chặt, dùng cùng snapshot/transaction hoặc tái đánh giá trước khi công bố dữ liệu. Field-level filtering tiếp tục áp dụng cho `internalNotes`, `customerEmail`, `classification` hoặc attachment nếu tài liệu có những field đó.

**Không tin** payload `teamId`, `isMember`, `canRead=true`, danh sách grant hay `activeTenantId` chưa được xác minh do client gửi. Những giá trị ấy chỉ là đề nghị đầu vào; quan hệ quyền thực tế phải đến từ nguồn có thẩm quyền.

## 17. Chia sẻ vào team và thay đổi membership là những action nhạy cảm

Một user được đọc document bằng quan hệ nhóm không tự có quyền **thêm người vào team** hoặc **cấp lại quyền document cho team khác**.

| Action quản trị | Rủi ro | Điều kiện authorization riêng |
| --- | --- | --- |
| `team:add-member` | Mở rộng quyền tới mọi tài nguyên team đang thấy | Người duyệt có quyền quản lý team trong tenant |
| `team:remove-member` | Thu hồi quyền của người khác | Scope đúng, không tự bỏ các kiểm soát owner bắt buộc |
| `team:add-parent` | Có thể làm toàn nhóm con thừa hưởng quyền mới | Review tác động quyền, chống cycle và cross-tenant |
| `document:share-with-team` | Cấp quyền object cho nhiều người | Chủ thể có quyền share object, đúng tenant/team |
| `document:change-team-permission` | Đổi từ read sang edit | Review theo độ nhạy action và resource |
| `team:delete` | Có thể làm mất hoặc đổi đường quan hệ | Quy tắc migration, audit và cleanup |

Ví dụ, nếu Bình có thể thêm bất kỳ user vào `design@T1`, Bình có thể **gián tiếp cấp quyền đọc D43** cho user đó. Vì vậy `team:add-member` là một hình thức **quản lý entitlement**, không chỉ là thao tác sửa danh sách thành viên thông thường.

### Confused deputy và quyền chia sẻ gián tiếp

Giả sử service account có đặc quyền đọc mọi document, còn người dùng gọi service để tạo link share cho team. Nếu service dùng quyền rộng của chính nó mà không kiểm tra user có `document:share-with-team` trên D42, nó có thể trở thành **confused deputy**: đại diện cho người dùng thực hiện việc cấp quyền trái phép.

Service phải giữ identity của actor, tenant, action và resource khi tạo grant; không dùng quyền hạ tầng để bỏ qua quyết định nghiệp vụ.

## 18. Bảo vệ thao tác ghi khỏi thay đổi quan hệ đồng thời

**TOCTOU** không chỉ nằm ở trạng thái document. Một membership hoặc grant có thể bị thu hồi sau khi PDP cho `PERMIT` nhưng trước khi ghi:

```mermaid
sequenceDiagram
    actor User as Bình
    participant API as API / PEP
    participant PDP as PDP / PIP
    participant DB as Document + Grant DB
    actor Admin as Tenant admin
    User->>API: PATCH D44/content
    API->>PDP: Kiểm tra direct maintainer + edit grant
    PDP-->>API: PERMIT trên snapshot version 7
    Admin->>DB: Thu hồi edit grant hoặc membership
    DB-->>Admin: Grant/membership version 8
    API->>DB: Ghi với precondition version / quyền hiện hành
    DB-->>API: Không khớp; không cập nhật
    API-->>User: Conflict / quyền đã thay đổi
```

Đối với thao tác ghi, có thể dùng transaction/locking, version hoặc điều kiện trên chính kho dữ liệu để kiểm tra **state, tenant và quan hệ tại thời điểm commit**. Nếu IAM và resource ở hai dịch vụ độc lập, cần xác định **mức nhất quán thu hồi quyền** được doanh nghiệp chấp thuận; không tuyên bố mọi nguồn đã đồng bộ chỉ vì document có `version`.

### SQL mẫu cho direct maintainer edit

```sql
-- Ví dụ PostgreSQL nếu documents, teams, memberships và grants cùng DB.
-- :actor_id, :verified_tenant_id đã được server xác minh.
-- MFA/field allowlist vẫn phải được policy/PEP xác minh riêng.
UPDATE documents AS d
SET content = :new_content,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'draft'
  AND d.version = :expected_document_version
  AND EXISTS (
    SELECT 1
    FROM document_team_grants AS g
    JOIN teams AS t
      ON t.id = g.team_id
     AND t.tenant_id = g.tenant_id
     AND t.status = 'active'
    JOIN team_memberships AS m
      ON m.team_id = g.team_id
     AND m.tenant_id = g.tenant_id
    WHERE g.document_id = d.id
      AND g.tenant_id = d.tenant_id
      AND g.permission = 'edit'
      AND g.active = TRUE
      AND (g.expires_at_utc IS NULL OR CURRENT_TIMESTAMP < g.expires_at_utc)
      AND m.subject_id = :actor_id
      AND m.membership_role = 'maintainer'
      AND m.active = TRUE
      AND m.valid_from_utc <= CURRENT_TIMESTAMP
      AND (m.expires_at_utc IS NULL OR CURRENT_TIMESTAMP < m.expires_at_utc)
  )
RETURNING d.id, d.tenant_id, d.version;
```

`UPDATE` trả 0 hàng thì **không được báo thành công**. Câu SQL chỉ biểu diễn một chính sách cụ thể, và còn phụ thuộc transaction isolation/locking nếu việc thu hồi cạnh/role đồng thời cần được bảo đảm chính xác tại commit. Nếu document `restricted`, phải có điều kiện MFA hợp lệ ở điểm nghiệp vụ yêu cầu; SQL không tự xác minh được phiên.

## 19. Cache graph và tính nhất quán khi thu hồi quyền

ReBAC có thể cần nhiều lần truy vấn graph. Cache giúp tăng tốc nhưng quyết định có thể sai khi membership, cạnh hierarchy hoặc grant thay đổi.

| Dữ liệu cache | Khóa nên chứa | Khi nào phải đánh giá lại? |
| --- | --- | --- |
| Direct membership | Subject + tenant + source/revision | User bị thêm/xóa team, hết hạn, vô hiệu |
| Team hierarchy | Tenant + graph revision | Thêm/xóa `child_of`, team disabled |
| Effective team set | Subject + tenant + graph/member revisions | Thay membership hoặc hierarchy |
| Document grants | Tenant + document + grant revision | Share/unshare, đổi `read` thành `edit` |
| Decision `PERMIT` | Subject + action + object + tenant + context + policy/version | Bất cứ điều kiện cấp quyền nào thay đổi |

Đừng dùng key chỉ gồm `teamName` hoặc `subjectId`, vì quyền có thể khác theo tenant. Không cache `PERMIT` trên D42 rồi áp cho D43, hoặc dùng quyền đọc để thực thi edit.

### Các câu hỏi nghiệp vụ cần trả lời

- Thu hồi membership phải có hiệu lực trong bao lâu?
- Grant có expiry thì TTL cache có vượt expiry không?
- Khi thay hierarchy, mọi decision dựa vào nhánh cũ có được invalidation không?
- Nếu PIP không truy vấn được và cache đã stale, hệ thống **không thực thi** hay có chính sách khẩn cấp được kiểm soát?
- Khi có hai nguồn cấp quyền, thu hồi một nguồn có làm mất toàn bộ effective access không?

Đặc biệt với quyền `edit`, `share` hoặc truy cập dữ liệu `restricted`, chính sách consistency/freshness cần mạnh hơn những truy cập ít nhạy cảm nếu rủi ro nghiệp vụ yêu cầu.

## 20. Danh sách, bulk, GraphQL, file và job nền

Một rule đúng tại `GET /documents/:id` không đủ nếu đường khác bỏ qua quan hệ nhóm.

### Danh sách và tìm kiếm

`GET /documents` phải lọc theo **những object có đường quan hệ hợp lệ tới subject**, **trước khi phân trang, tính `totalCount` hoặc tạo thống kê**. Nếu chỉ giới hạn `tenantId`, user có thể thấy D43 dù không thuộc `design` hoặc không có grant đọc tương ứng.

Với query dựa trên graph lớn, có thể dùng index/materialized relationship set, nhưng phải duy trì tính nhất quán với policy và độ tươi; không lấy một danh sách object cũ được cache vô thời hạn làm quyền truy cập.

### Bulk action

`POST /documents/bulk-comment` có thể chứa object của nhiều team, state khác nhau hoặc tenant khác nhau. Một `PERMIT` cho D43 **không cấp quyền** bình luận D90. Phải xét từng item hoặc dùng predicate tương đương policy, đồng thời xác định `all-or-nothing` hay partial success.

### GraphQL và nested relation

Trong GraphQL, một query có thể lấy project, danh sách documents và owner lồng nhau. Mỗi resolver/resource cần bảo vệ đúng quan hệ. Việc có quyền đọc project không tự cấp quyền đọc `owner.email`, `internalNotes` hoặc attachment trong document.

### File attachment, export và signed URL

Nếu D42 được chia sẻ qua team, file đính kèm có thể cần quyền đọc parent và quyền download riêng. Signed URL phải giới hạn object/TTL; chỉ vì tạo URL lúc user còn membership không có nghĩa URL nên có hiệu lực vô hạn sau thu hồi.

### Background job

Job export được tạo khi subject còn trong team nhưng chạy sau khi membership hết hạn cần tuân thủ **authorize-at-use** hoặc hợp đồng capability có thời hạn được phê duyệt. Payload `authorized=true` trong queue không thay thế kiểm tra ở worker khi chính sách yêu cầu còn quyền tại lúc chạy.

## 21. Audit và truy vết đường quan hệ cấp quyền

Khi một request được cho phép thông qua ReBAC, log “role=member” không đủ để giải thích vì sao user đọc được D42. Cần biết **đường grant**, nguồn quan hệ và policy version:

```json
{
  "event": "authorization.relationship_decision",
  "subjectId": "u17",
  "tenantId": "T1",
  "action": "document:read",
  "resourceId": "D42",
  "decision": "PERMIT",
  "reasonCode": "inherited-team-read",
  "relationshipPath": [
    "member_of:frontend",
    "child_of:engineering",
    "can_read:D42"
  ],
  "graphRevision": "gr-18",
  "policyVersion": "document-teams-v2"
}
```

Mẫu này chỉ cho thấy **ngữ nghĩa**, không phải yêu cầu phải log toàn bộ graph. Với đồ thị lớn, có thể ghi path ID/snapshot reference và audit chi tiết ở nơi kiểm soát. Không ghi token, bí mật MFA, toàn bộ member list, nội dung document hoặc dữ liệu PII không cần thiết.

Khi gặp lỗi, cần phân biệt:

| Trường hợp | Ý nghĩa | Ghi nhận và phản hồi |
| --- | --- | --- |
| Không có đường grant phù hợp | Đã đánh giá được và không có quyền | `DENY`; có thể `403`/`404` theo API |
| Membership hết hạn được xác minh | Không còn entitlement | `DENY` |
| Team disabled | Quan hệ không còn được dùng | `DENY` |
| PIP timeout khi lấy hierarchy | Không thể kết luận đầy đủ | Lỗi đánh giá/`INDETERMINATE`; không thực thi |
| Graph cycle/cấu trúc sai | Dữ liệu policy không hợp lệ | Không tạo `PERMIT`; cảnh báo |
| Resource không tồn tại trong tenant | Không có object hợp lệ trong scope | Không lộ object tenant khác |
| Policy/version không sẵn sàng | Không có đánh giá đáng tin | Fail-closed; audit lỗi vận hành |

**`DENY` và lỗi đánh giá có ý nghĩa khác nhau** để điều tra, dù PEP không thực thi action trong cả hai trường hợp.

## 22. Ma trận kiểm thử Team relationship

Nên kết hợp unit test policy, graph traversal, test tích hợp với nguồn membership/team/ACL, HTTP API và fault injection.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TR01 | Direct member@design đọc tài liệu có grant `design → read` | Có thể `PERMIT` khi rào chắn khác thỏa |
| TR02 | User thuộc nhóm khác không có đường grant | `DENY`, không trả object |
| TR03 | Thành viên `frontend` đọc D42 qua `engineering` | `PERMIT` nếu inheritance read được bật |
| TR04 | Thành viên `frontend` cố edit bằng grant `engineering → edit` | `DENY`: edit không tự kế thừa |
| TR05 | Direct maintainer@design sửa D44 draft có edit grant, MFA | Có thể `PERMIT` |
| TR06 | Direct member@design (không maintainer) sửa D44 | `DENY` |
| TR07 | Direct maintainer có role nhưng document không grant edit | `DENY` |
| TR08 | Grant edit có nhưng document đã published | `DENY` theo object state |
| TR09 | Member bình luận D43 khi đang in_review và có read+comment | `PERMIT` |
| TR10 | Member bình luận khi D43 đã archived/deleted | Không thực thi |
| TR11 | User T1 đổi ID thành D90 của T2 | Không chéo tenant |
| TR12 | Team cùng tên `design` ở T1/T2 | Không gộp quyền của hai team |
| TR13 | Edge `child_of` nối hai tenant | Không publish/không dùng edge |
| TR14 | Graph có chu trình A→B→A | Validation chặn; traversal không treo |
| TR15 | Graph quá sâu hoặc quá lớn | Không tự cho phép; lỗi đánh giá rõ |
| TR16 | Hierarchy edge bị disabled | Không thừa hưởng qua edge đó |
| TR17 | Team bị disabled | Không cấp quyền dựa trên team đó |
| TR18 | Membership active=false | Không dùng binding |
| TR19 | Membership vừa hết hạn | Không dùng binding đã hết hiệu lực |
| TR20 | Grant read hết hạn nhưng còn cache | Không tiếp tục `PERMIT` stale |
| TR21 | User bị khóa nhưng membership còn active | Rào chắn subject chặn |
| TR22 | Document restricted, MFA=false | Không trả nội dung |
| TR23 | Client gửi `isMember=true`, `canRead=true` | Không thay nguồn quan hệ tin cậy |
| TR24 | User có grant qua hai team, thu hồi một team | Kiểm tra lại effective permissions từ team còn lại |
| TR25 | User được thêm vào parent team theo inheritance không được phép | Không tự nâng maintainer/admin |
| TR26 | Thêm child team vào parent có grant read rộng | Đánh giá diff người được hưởng quyền |
| TR27 | User không có quyền `team:add-member` gọi API thêm user | `DENY`, membership không đổi |
| TR28 | User có `document:read` cố gọi `share-with-team` | `DENY`, không tạo grant |
| TR29 | PIP timeout khi tải graph | Lỗi đánh giá; không thực thi |
| TR30 | PIP trả graph thiếu và không báo incomplete | Contract test phát hiện; không được mặc nhiên chấp nhận snapshot |
| TR31 | API list trộn document đúng/sai quan hệ | Chỉ object được phép, count không rò rỉ |
| TR32 | Bulk sửa gồm document team khác | Không sửa item trái quyền |
| TR33 | GraphQL nested attachment ngoài quyền | Không lộ file/field |
| TR34 | Job export chạy sau khi thu hồi membership | Tái đánh giá khi policy yêu cầu |
| TR35 | Quyền được kiểm tra trên document version cũ | Precondition/consistency chặn ghi sai |
| TR36 | Decision cache từ `read` được dùng cho `edit` | Không dùng nhầm action |
| TR37 | Service account gọi chức năng thay grant thay user | Chặn confused deputy nếu actor không có quyền |
| TR38 | Grant membership từ IdP được thu hồi ở bản sao ứng dụng | Test phát hiện đồng bộ cấp lại quyền |
| TR39 | State/role/permission có enum lạ | Không tạo `PERMIT` bằng fallback |
| TR40 | Audit `PERMIT` nhưng commit thất bại | Ghi riêng decision và result, không báo đã ghi |

### Những bất biến cần chứng minh

```text
Không có PERMIT cuối cùng hợp lệ
  => Không được thực thi action bảo vệ.

Không có đường quan hệ được policy chấp thuận
  => Không tạo PERMIT chỉ vì user cùng tenant.

Team/Resource/Grant không cùng verified tenant
  => Không dùng đường quan hệ đó cấp quyền.

Kế thừa read/comment
  => Không tự suy ra quyền edit/admin.

Membership/grant đã hết hạn hoặc bị vô hiệu
  => Không tiếp tục dựa vào bản cache cũ ngoài chính sách.

PIP không thể cung cấp graph đầy đủ và đáng tin
  => Không cấp quyền dựa trên giả định thiếu dữ liệu.
```

Với action sửa, cần **đọc lại DB** sau test bị chặn để chứng minh không có side effect. Với list/export, kiểm tra cả metadata và artifact thực tế. Với API quản lý team, kiểm tra thay đổi graph và tất cả effective permissions bị ảnh hưởng.

## 23. Bài tập vận dụng: Team relationship trong quản lý dự án

Một SaaS quản lý dự án có tenant `A` và `B`. Mỗi tenant có team `engineering`, `support`, `finance`. Dự án có `projectId`, `tenantId`, `status`, `classification`; task thuộc project và có `assignedTeamId`, `createdBy`, `state`, `version`.

Yêu cầu:

1. `engineering` của tenant A được đọc task thuộc project đã chia sẻ cho team này.
2. `support` có thể bình luận task `open` khi có `comment` grant.
3. Team maintainer được chỉnh sửa task `draft` đã được chia sẻ quyền edit; không đổi tenant hoặc project bằng payload.
4. `finance` chỉ đọc budget report đã chia sẻ riêng, không tự được đọc source data của engineering.
5. Project `restricted` cần MFA và ACL/quan hệ được phê duyệt; team ở tenant B không được truy cập A.
6. Có team con `mobile` trong `engineering`, nhưng **quyền edit/admin không kế thừa** từ nhóm cha.
7. Team có thể bị vô hiệu, membership/grant có thời hạn và project có thể bị archive khi job đang chạy.

**Yêu cầu thực hành:**

1. Mô hình hóa graph gồm user, team, team hierarchy, project/task và các loại cạnh.
2. Phân biệt direct membership, effective membership, role trong team và permission trên resource.
3. Viết biểu thức `canReadTask`, `canCommentTask`, `canEditTask` với tenant, state và context.
4. Thiết kế schema membership/grant có active, valid interval và revision; đặt nguồn tin cậy.
5. Vẽ một đường read được kế thừa từ `mobile → engineering` và giải thích vì sao nó không cấp edit.
6. Viết query hoặc pseudocode kiểm tra đường quan hệ, có chống cycle/depth và cross-tenant.
7. Thiết kế enforcement cho `POST /teams/:id/members` và `POST /tasks/:id/share`, tránh tự cấp quyền.
8. Xác định chiến lược thu hồi quyền sau khi đổi parent team và xử lý cache decision.
9. Nêu điều kiện tại lúc commit khi task đổi `draft → published` hoặc maintainer bị thu hồi.
10. Viết ít nhất 12 test, gồm cạnh chéo tenant, grant sai action, nested inheritance, cycle, PIP timeout, list/export và job chạy muộn.

**Gợi ý đối chiếu:** team membership là **một đoạn của đường quyền**, không phải giấy phép truy cập mọi object. Một maintainer của nhóm con không tự là maintainer của nhóm cha. Quyền chỉ có thể kết luận khi resource, cạnh và membership cùng scope tenant, đang active và đúng action; quyền trên parent/project không được suy sang child/task nếu policy chưa định nghĩa.

## 24. Checklist thiết kế Team relationship

- [ ] Team và membership có ID, scope tenant, trạng thái, owner và revision rõ ràng.
- [ ] Quan hệ `member_of`, `maintainer_of`, `child_of`, `can_read`, `can_edit` có ngữ nghĩa riêng.
- [ ] Policy chỉ chấp nhận **những kiểu đường quan hệ đã khai báo**, không tùy tiện nối mọi cạnh.
- [ ] Direct và inherited membership được phân biệt; quyền cao không tự kế thừa.
- [ ] Subject, team, hierarchy edge, grant và resource được xác minh trong cùng tenant.
- [ ] Tenant selection là lựa chọn đã được server kiểm tra, không phải header/body tin cậy.
- [ ] Role/member trong team chưa đủ quyền nếu thiếu grant đúng object/action.
- [ ] `default deny`, rào chắn global và explicit deny (nếu có) được thực thi đúng.
- [ ] Đường quan hệ có expiry, active status, provenance và thời hạn cache phù hợp.
- [ ] Chu trình, độ sâu lớn, graph bất thường và dữ liệu thiếu được phát hiện và xử lý an toàn.
- [ ] Thao tác thêm thành viên, đổi parent, share và thay grant có authorization/phê duyệt riêng.
- [ ] PEP ở server bảo vệ REST/GraphQL/list/bulk/export/attachment/job và service nội bộ.
- [ ] Với action ghi có điều kiện tại thời điểm commit, xét TOCTOU khi membership/grant đổi.
- [ ] Khi thu hồi, kiểm tra effective permissions từ **mọi** nguồn cấp còn lại.
- [ ] Cache key/TTL/invalidation phản ánh subject, tenant, object, action, relation/policy revision.
- [ ] Audit đủ giải thích đường quan hệ và version, không làm lộ dữ liệu nhạy cảm.
- [ ] Bộ test có cả happy path, `DENY`, chéo tenant, lỗi PIP, cache stale và side effect.

## 25. Ghi nhớ

**Team relationship là quan hệ giữa chủ thể, nhóm và tài nguyên được dùng để suy ra quyền theo ReBAC.** Cốt lõi không phải “cùng team là được phép” mà là **tồn tại đúng đường quan hệ, đúng action, đúng phạm vi tenant, còn hiệu lực**, đồng thời subject, resource state và context đều thỏa policy. Phân biệt membership trực tiếp/kế thừa, giới hạn quyền qua nested team, quản lý grant và version, bảo vệ API thay đổi quan hệ, kiểm toán đường cấp quyền và kiểm soát TOCTOU/cache là những điều kiện để ReBAC hoạt động an toàn. **PEP chỉ thực thi khi PDP có `PERMIT` cuối cùng hợp lệ từ dữ liệu đáng tin cậy; không có bằng chứng thì không cấp quyền.**
