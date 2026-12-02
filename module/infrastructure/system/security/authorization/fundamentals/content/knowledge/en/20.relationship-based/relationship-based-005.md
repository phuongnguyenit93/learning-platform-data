# Delegated relationship: Ủy quyền truy cập qua quan hệ trong ReBAC

Một người dùng có quyền xem tài liệu của mình nhưng đôi khi cần **ủy quyền cho một người khác** xem tài liệu đó trong thời gian giới hạn. Ví dụ, Mai sở hữu báo cáo `R42` thuộc tenant `alpha` và muốn cho Bình đọc trong ba ngày để hỗ trợ kiểm tra. Bình không phải chủ sở hữu và cũng không được cấp quyền `report:read` trên mọi báo cáo của tenant. Quyền đọc của Bình phát sinh từ **quan hệ được ủy quyền cụ thể** giữa Mai, Bình và `R42`.

Trong **Relationship-Based Access Control (ReBAC)**, quyết định quyền dựa trên quan hệ giữa **chủ thể, đối tượng, nhóm hoặc các tài nguyên liên quan**. Một **delegated relationship** là quan hệ ủy quyền được hình thành khi một chủ thể có thẩm quyền (delegator) trao cho chủ thể khác (delegatee) một khả năng xác định trên một tài nguyên hoặc phạm vi, theo điều kiện chính sách. Nó không phải là “copy role admin” hay chuyển toàn bộ quyền của người ủy quyền.

Bài học thuộc chương **Relationship-based** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung gắn mô hình subject–action–resource–context với RBAC, ABAC, quyền cấp đối tượng và tenant; nhấn mạnh kiểm tra ở server, ranh giới ủy quyền, quản lý policy, kiểm toán và các trường hợp vượt quyền IDOR/BOLA.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt quan hệ **trực tiếp** (`owner`, `member`), quan hệ **thừa kế** (`folder → document`) và quan hệ **được ủy quyền** (`delegated_reader`).
2. Mô hình hóa một ủy quyền với người cấp, người nhận, tài nguyên, quyền, tenant, thời gian hiệu lực, nguồn thẩm quyền và trạng thái thu hồi.
3. Chứng minh nguyên tắc **không khuếch đại quyền**: người cấp chỉ được ủy quyền những quyền và phạm vi mà policy cho phép họ chuyển giao.
4. Thiết kế thao tác cấp, sử dụng và thu hồi ủy quyền tại PEP/PDP/PIP, kể cả khi owner, membership hoặc policy thay đổi.
5. Xử lý ủy quyền một bước hoặc nhiều bước, độ sâu, chu trình, quyền nhóm và giới hạn tenant mà không mở đường truy cập ngoài dự kiến.
6. Viết mô hình TypeScript/SQL minh họa và lập test bảo đảm không rò rỉ dữ liệu, không dùng quyền đã hết hạn và không tiếp tục hành động sau khi thu hồi.

## 2. Quan hệ trong ReBAC và ý nghĩa của “delegated”

Giả sử có các thực thể `User`, `Report`, `Team`, `Folder` và `Tenant`. ReBAC mô tả các quan hệ dưới dạng cạnh trong đồ thị:

```text
report:R42#owner@user:mai
team:analyst#member@user:binh
report:R42#viewer@team:analyst#member
report:R42#delegated_reader@user:binh
```

Đây là **ký pháp minh họa dạng relation tuple**, không phải schema bắt buộc của một công cụ cụ thể. Một tuple thường đọc là “đối tượng X có quan hệ Y với chủ thể Z”.

| Loại quan hệ | Ví dụ | Nguồn tạo quan hệ và ý nghĩa |
|---|---|---|
| **Quan hệ trực tiếp** | `report:R42#owner@user:mai` | Metadata owner của report, do workflow/resource service xác nhận |
| **Quan hệ thành viên** | `team:analyst#member@user:binh` | Membership do dịch vụ nhóm/tenant có thẩm quyền quản lý |
| **Quan hệ gián tiếp** | `report:R42#viewer@team:analyst#member` | Quyền từ thành viên nhóm, theo policy của report |
| **Quan hệ ủy quyền** | `report:R42#delegated_reader@user:binh` | Một grant được tạo hợp lệ bởi bên có quyền ủy quyền, có thể hết hạn/thu hồi |

Quan hệ `delegated_reader` chỉ nên góp vào `report:read` nếu policy nói rõ. Nó **không tự cấp** `report:update`, `report:delete`, `report:share` hoặc quyền xem mọi tài nguyên trong folder.

Một mô hình có thể xem delegation là cạnh trực tiếp mới; mô hình khác ghi một bản ghi **grant** có metadata rồi suy cạnh hiệu lực. Cách thứ hai hữu ích khi cần audit ai cấp, tại sao, thời hạn, lý do thu hồi và ranh giới phạm vi.

### Delegation không giống việc đổi chủ sở hữu

Giả sử Mai ủy quyền cho Bình đọc `R42`. Owner **vẫn là Mai**; Bình không có quyền chuyển tenant, sửa ACL, tiếp tục ủy quyền hoặc phê duyệt trừ khi có policy riêng. Nếu cần chuyển quyền sở hữu, hãy dùng hành động `report:transfer_ownership` với quy trình kiểm tra khác; không tái sử dụng API cấp quyền đọc.

### Delegation không phải role assignment

Gán `viewer` ở cấp tenant có thể cho Bình xem nhiều báo cáo trong tenant. Ngược lại, grant `R42#delegated_reader@Binh` chỉ có hiệu lực với `R42`. Cần tránh biến một quan hệ hẹp cấp đối tượng thành một role có phạm vi rộng hơn.

## 3. Các thành phần bắt buộc của một delegated relationship

Một hợp đồng grant tối thiểu nên nêu rõ:

| Thuộc tính | Ví dụ | Vì sao quan trọng |
|---|---|---|
| `grantId` | `g-702` | Định danh cấp quyền để quản lý và audit |
| `grantorId` | `mai` | Ai cấp quyền; nguồn thẩm quyền cần kiểm tra |
| `granteeId` | `binh` | Ai nhận; phải là subject/group hợp lệ |
| `tenantId` | `alpha` | Không sử dụng grant giữa các tenant tùy tiện |
| `resourceType`, `resourceId` | `report`, `R42` | Quyền áp dụng trên đối tượng cụ thể |
| `permission` | `report:read` | Không suy ra các action khác |
| `validFrom`, `expiresAt` | Trong ba ngày | Chặn dùng grant chưa có hiệu lực/đã hết hạn |
| `revokedAt` | `null` hoặc thời điểm thu hồi | Cho phép hủy quyền trước hạn |
| `parentGrantId` / `depth` | `null` hoặc ID grant cha | Quản lý ủy quyền tiếp nếu policy hỗ trợ |
| `conditions` | Chỉ đọc nội bộ, yêu cầu MFA | Ràng buộc ABAC/assurance bổ sung |
| `policyVersion` / `sourceVersion` | Phiên bản policy khi cấp | Phục vụ truy vết và kiểm soát thay đổi |

Các trường thời gian phải do server xác minh, không để client tự quyết định độ dài vượt chính sách. Dữ liệu nhạy cảm như lý do nghiệp vụ, chi tiết MFA hoặc tài liệu được chia sẻ không nên bị ghi vào log không kiểm soát.

### Một câu chính sách có thể diễn đạt rõ

> Mai, hiện là owner hợp lệ của report R42 trong tenant alpha, được phép cấp quyền `report:read` cho Bình (thành viên đang hoạt động trong alpha) đến thời điểm T, không được cấp quyền sửa và không cho Bình ủy quyền tiếp. Khi Mai không còn thẩm quyền owner, grant này mất hiệu lực theo chính sách của hệ thống.

Điều kiện “mất hiệu lực khi không còn owner” là **một quyết định chính sách** cần thiết kế, không phải hệ quả tự động của việc lưu grant. Một hệ thống có thể chọn grant bền vững sau khi owner thay đổi, nhưng phải ghi nhận cách cấp quyền hợp lệ và quy tắc quản trị phù hợp. Bài sử dụng mô hình **delegation phụ thuộc thẩm quyền hiện tại của grantor** để tránh quyền mồ côi.

## 4. Mô hình quyền theo đồ thị

```mermaid
flowchart LR
    A["Mai (owner)"] -->|"owner"| R["Report R42 / tenant alpha"]
    A -->|"cấp grant read, hết hạn"| G["Grant g-702"]
    G -->|"grantee"| B["Bình"]
    G -->|"resource"| R
    B -. "report:read khi grant hợp lệ" .-> R
    B -. "không có report:share" .-> X["Report R99 / quyền khác"]
```

Một quyết định authorization có thể gồm nhiều cách được phép:

```text
can_read(user, report) =
  direct_owner(user, report)
  OR direct_acl_reader(user, report)
  OR effective_delegated_reader(user, report)

effective_delegated_reader(user, report) =
  EXISTS grant hợp lệ
    grant.resource == report
    AND grant.grantee == user
    AND grant.permission == report:read
    AND grant.tenant == report.tenant == activeTenant
    AND grant chưa hết hạn/chưa thu hồi
    AND grantor còn có thẩm quyền theo policy

final_permit =
  authenticated_subject
  AND active_membership
  AND resource/tenant boundary
  AND permission/path hợp lệ
  AND ABAC/classification/session requirements
  AND can_read(user, report)
  AND không có Deny hoặc lỗi bắt buộc
```

**Quan hệ cho phép chỉ là một phần của quyết định**, không thay thế tenant boundary, classification, MFA hoặc các quy tắc phủ định. Nếu báo cáo `restricted` mà Bình không có clearance tương ứng, delegated_reader vẫn **không đủ**.

### Quy tắc không khuếch đại quyền

Một grant an toàn thường thỏa:

```text
grant.permissions ⊆ grantor.delegable_permissions
grant.resources ⊆ grantor.delegable_resources
grant.validity ⊆ thời hạn tối đa mà policy cho phép
grant.context_requirements không yếu hơn giới hạn bắt buộc
grant.depth <= max_delegation_depth
```

Các dấu `⊆` biểu diễn **phạm vi không được rộng hơn**. Nếu người cấp chỉ có `report:read` thông qua một grant nhận từ người khác, họ không mặc nhiên có `report:delegate` để tiếp tục trao quyền. Quyền **sử dụng** và quyền **ủy quyền** phải được phân biệt.

## 5. Ai được tạo delegation? Quyền can_delegate độc lập với can_read

Một rule nghiệp vụ minh họa:

- **Owner hợp lệ** của report, có `report:share`, có thể cấp `report:read` trên chính report đó cho thành viên cùng tenant.
- **Editor được phân công** chỉ có `report:update`, **không** có `report:share` trừ khi policy cấp riêng.
- **Delegated reader** chỉ đọc; không thể phát grant khác.
- **Tenant admin** có thể quản lý grant theo chính sách riêng, nhưng không được suy là có quyền toàn tenant chỉ vì tên role; phải kiểm tra permission quản trị và phạm vi.

| Người gọi | Quan hệ với R42 | `report:read` | `report:share` / tạo delegation | Kết luận |
|---|---|---|---|---|
| Mai | Owner, thành viên alpha | Có nếu điều kiện thỏa | Có theo policy | Được ủy quyền read |
| Bình | Nhận delegated_reader | Có khi grant hợp lệ | Không | Không được ủy quyền tiếp |
| Lan | Editor được phân công | Có thể có | Không mặc định | Không được cấp grant |
| Hà | Admin của tenant beta | Có ở beta theo policy | Không đối với alpha | Chặn vượt tenant |
| Tuấn | Owner cũ, đã chuyển report cho Mai | Không còn quyền owner | Không | Không được tạo grant mới |

**Kiểm tra trên server**: route `POST /reports/R42/delegations` phải lấy `subjectId` từ identity đã xác thực, `ownerId/tenantId` từ report database và membership/permission từ nguồn có thẩm quyền. Không tin `grantorId`, `tenantId` hoặc `isOwner` trong body.

## 6. Vòng đời cấp – sử dụng – thu hồi

```mermaid
sequenceDiagram
    autonumber
    participant M as Mai / Client
    participant E as API / PEP
    participant I as PIP / Resource & Membership
    participant D as PDP
    participant G as Grant store
    participant B as Bình / Client
    M->>E: POST /reports/R42/delegations {granteeId: binh, permission: read}
    E->>I: Xác minh subject, tenant, owner, grantee membership
    I-->>E: Verified attributes
    E->>D: CanDelegate(Mai, R42, read, grantee=Bình)?
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
        E->>G: Ghi grant có điều kiện, hạn dùng, audit
        G-->>E: Grant g-702
        E-->>M: Grant ID / trạng thái
    else Không có Permit
        E-->>M: Từ chối, không tạo grant
    end
    B->>E: GET /reports/R42
    E->>I: Nạp report, tenant, quyền hiện hành
    E->>G: Nạp grant scoped theo report/tenant/grantee
    G-->>E: Grant g-702 hoặc không có
    E->>D: CanRead(Bình, R42, verified graph, context)?
    D-->>E: Permit nếu mọi điều kiện đúng
    E-->>B: Nội dung được phép hoặc từ chối
```

Ba pha khác nhau cần kiểm soát:

1. **Grant creation:** kiểm tra cả quyền của grantor, đối tượng thực, người nhận, tenant, loại quyền, phạm vi và giới hạn hiệu lực. Ghi bằng thao tác nhất quán.
2. **Grant evaluation:** không chỉ hỏi “có hàng grant không?” mà còn phải kiểm tra chưa thu hồi, chưa hết hạn, đúng người/tenant/resource, thẩm quyền nguồn còn hiệu lực và mọi điều kiện ABAC áp dụng.
3. **Grant revocation:** người có quyền quản lý grant thu hồi và sự thay đổi phải ảnh hưởng đến các quyết định/cache/job theo cam kết độ mới. Không xóa lịch sử audit chỉ để xóa một cạnh hiện hành.

### Ngữ nghĩa khi tạo grant

- **Chỉ định rõ người nhận:** subject hoặc nhóm được định danh canonical và đã kiểm tra điều kiện membership; không gán grant cho chuỗi email chưa kiểm chứng như thể đó là identity.
- **Giới hạn loại quyền:** nhận `report:read` khi policy chỉ cho đọc; từ chối `report:delete`, `report:approve` và `report:share` nếu không được ủy quyền.
- **Giới hạn resource:** grant trên `R42` không được dùng với `R99`, bản ghi lồng nhau hoặc export theo tập trừ khi policy định nghĩa.
- **Giới hạn hiệu lực:** từ server time, thời hạn ngắn theo policy; không cho client yêu cầu “không hết hạn” khi policy cấm.
- **Idempotency và đồng thời:** không tạo hàng loạt grant giống nhau ngoài ý muốn do retry; quyền phải được kiểm tra lại bên trong transaction/conditional write.

## 7. Direct, transitive và chuỗi ủy quyền

Không phải mọi hệ thống đều cho phép ủy quyền nhiều tầng. Có hai mô hình:

| Mô hình | Ví dụ | Quy tắc |
|---|---|---|
| **Một bước (non-transitive)** | Mai → Bình đọc R42 | Bình **không** thể ủy quyền cho Lan |
| **Nhiều bước có kiểm soát** | Mai → Bình → Lan đọc R42 | Chỉ khi grant cấp cho Bình có quyền `can_delegate` riêng, độ sâu cho phép, quyền và thời hạn của Lan không vượt quyền nguồn |

**Mặc định nên thiết kế non-transitive** nếu sản phẩm không thật sự cần chuỗi ủy quyền. Nếu hỗ trợ nhiều tầng, cần quan tâm:

- **Depth limit:** ví dụ policy cho tối đa hai cạnh ủy quyền; không cho thêm tầng thứ ba.
- **No escalation:** `read` không được chuyển thành `edit` hoặc `share`; không mở rộng resource, tenant, field hay thời hạn qua từng tầng.
- **Parent grant:** mỗi grant cấp lại tham chiếu grant nguồn, cho phép xác minh và thu hồi toàn bộ hậu duệ.
- **Revocation propagation:** thu hồi Mai → Bình khiến Bình → Lan không còn đường thẩm quyền hiệu lực (hoặc bị thu hồi vật lý theo cơ chế đã chọn).
- **Cycle detection:** tránh Bình → Lan → Bình, tránh vòng qua group/hierarchy khiến thuật toán duyệt vô hạn.
- **Multiple independent paths:** nếu Lan còn một grant hợp lệ khác trực tiếp từ owner, thu hồi một nhánh không tự xóa quyền từ nhánh còn lại. Quyết định phải dựa vào **tất cả đường hợp lệ**, có giới hạn duyệt.

### Đồ thị có quyền không đồng nghĩa được đi qua mọi cạnh

Một engine ReBAC có thể hỗ trợ suy luận từ folder, team và project:

```text
folder:F1#viewer@team:analyst#member
report:R42#parent@folder:F1
team:analyst#member@user:binh
```

Nếu policy định nghĩa `report.viewer` kế thừa `folder.viewer` thì Bình có thể xem R42 qua team/folder. Nhưng **quan hệ “member” không tự tạo quyền nếu policy không nối nó vào resource đó**. Khi delegation kết hợp với quan hệ nhóm, phải kiểm tra tenant và phân quyền quản lý nhóm; nếu ai cũng có thể tự thêm mình vào team nhận quyền, grant nhóm trở thành đường leo thang.

## 8. Phân tách phạm vi tenant và kiểm tra đối tượng thật

Một ID do client gửi chỉ là **ứng viên**. Ví dụ:

```http
POST /tenants/alpha/reports/R42/delegations
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "grantorId": "mai",
  "granteeId": "binh",
  "tenantId": "beta",
  "resourceId": "R99",
  "permission": "report:read"
}
```

Server phải dùng route/action đã định nghĩa, report `R42` được resolve trong tenant **đã xác minh**, và `grantorId` từ identity của người đang thao tác. `resourceId=R99` và `tenantId=beta` trong body **không được đổi đối tượng hoặc tenant đang cấp quyền**. Body có thể chứa `granteeId` và loại quyền muốn cấp, nhưng những trường đó phải được validate.

Một grant tạo tại `alpha` không được phép dùng để truy cập report tenant `beta` chỉ vì hai tenant dùng chung một user ID hoặc ID resource. Nếu quyền chia sẻ liên tenant thật sự là tính năng, phải thiết kế **cross-tenant sharing** riêng với consent, danh tính tenant đích, phép kiểm tra cả bên cấp và nhận, và giới hạn dữ liệu rõ ràng; không coi đó là mặc định của delegated_reader.

Định danh quan hệ nên gồm `resourceType`, `resourceId` và `tenantId` (nếu ID chỉ duy nhất trong tenant). Cache của `canRead(user,R42)` không được dùng chung cho một R42 khác tenant. Nếu người nhận bị loại khỏi tenant, session không hợp lệ hoặc resource đổi classification, **grant vẫn có thể tồn tại trong database nhưng không còn đủ điều kiện tạo Permit**.

## 9. Lưu grant trong cơ sở dữ liệu

Một thiết kế dùng quan hệ trực tiếp `report:read` có thể lưu trong bảng chuyên dụng. Ví dụ SQL theo cú pháp PostgreSQL minh họa:

```sql
CREATE TABLE report_delegations (
  id             UUID PRIMARY KEY,
  tenant_id      TEXT NOT NULL,
  report_id      TEXT NOT NULL,
  grantor_id     TEXT NOT NULL,
  grantee_id     TEXT NOT NULL,
  permission     TEXT NOT NULL CHECK (permission = 'report:read'),
  valid_from     TIMESTAMPTZ NOT NULL,
  expires_at     TIMESTAMPTZ NOT NULL,
  revoked_at     TIMESTAMPTZ,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  policy_version TEXT NOT NULL,
  CHECK (grantor_id <> grantee_id),
  CHECK (expires_at > valid_from)
);

CREATE INDEX report_delegations_lookup_idx
ON report_delegations (tenant_id, report_id, grantee_id, permission);
```

Đây là **schema rút gọn để học**, chưa phải migration production. Hệ thống thật cần xem xét foreign key theo cặp `(tenant_id, report_id)`, kiểm tra định danh người dùng, unique/idempotency, cách lưu lịch sử thay đổi, thời gian lưu audit, chuẩn hóa ID và ràng buộc dữ liệu liên tenant. Nếu hỗ trợ nhiều permission/resource type/chain, cần mô hình hóa thêm thay vì sửa ràng buộc `CHECK` cho qua mọi giá trị tùy ý.

### Cấp grant bằng câu ghi có điều kiện

Tại thời điểm tạo, PEP/PDP phải xác minh **quyền `report:share`** của người cấp, sự tồn tại và membership của người nhận, permission và hạn dùng. Trong transaction có thể kiểm tra lại các điều kiện **nằm trong cùng database**:

```sql
-- Giả định request đã qua xác thực/validate; :grantId do server tạo.
-- Transaction phải giữ các điều kiện cùng DB nhất quán cho đến commit.
INSERT INTO report_delegations (
  id, tenant_id, report_id, grantor_id, grantee_id,
  permission, valid_from, expires_at, policy_version
)
SELECT
  :grantId, r.tenant_id, r.id, :verifiedGrantorId, :granteeId,
  'report:read', CURRENT_TIMESTAMP, :validatedExpiresAt, :policyVersion
FROM reports r
JOIN tenant_memberships gm
  ON gm.tenant_id = r.tenant_id
 AND gm.subject_id = :verifiedGrantorId
 AND gm.active = TRUE
JOIN tenant_memberships rm
  ON rm.tenant_id = r.tenant_id
 AND rm.subject_id = :granteeId
 AND rm.active = TRUE
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.owner_id = :verifiedGrantorId
  AND :validatedExpiresAt > CURRENT_TIMESTAMP;
```

Chỉ chấp nhận thành công khi số dòng được thêm đúng kỳ vọng. Câu lệnh ví dụ **không tự xác nhận quyền `report:share` và không tự giải quyết mọi race condition**: phải có kiểm soát đồng thời phù hợp (khóa report/membership, isolation/version hoặc mô hình entitlement nhất quán), và một bước kiểm tra policy hợp lệ. Nếu role/membership lấy từ dịch vụ bên ngoài, không thể tự tuyên bố transaction SQL bao trùm dịch vụ đó.

### Đánh giá grant tại thời điểm đọc

Với mô hình **chỉ owner hiện tại được cấp read** và **grant mất hiệu lực khi owner đổi**, điều kiện truy vấn tối thiểu có thể là:

```sql
SELECT r.id
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND r.id = :requestedReportId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_delegations g
      JOIN tenant_memberships recipient
        ON recipient.tenant_id = g.tenant_id
       AND recipient.subject_id = g.grantee_id
       AND recipient.active = TRUE
      JOIN tenant_memberships grantor
        ON grantor.tenant_id = g.tenant_id
       AND grantor.subject_id = g.grantor_id
       AND grantor.active = TRUE
      WHERE g.tenant_id = r.tenant_id
        AND g.report_id = r.id
        AND g.grantee_id = :verifiedSubjectId
        AND g.grantor_id = r.owner_id
        AND g.permission = 'report:read'
        AND g.revoked_at IS NULL
        AND g.valid_from <= CURRENT_TIMESTAMP
        AND g.expires_at > CURRENT_TIMESTAMP
    )
  );
```

Truy vấn chưa thay thế PDP đánh giá role/scope, classification, session, field permission và các Deny khác; nó **minh họa cách chứng minh đường quan hệ** bằng dữ liệu có nguồn gốc trong DB. Nhánh owner còn cần membership của chính người owner, kiểm tra active account/session tại PEP/PDP. Không dùng câu SQL này một mình như mọi chính sách authorization.

## 10. TypeScript: Policy ủy quyền một bước, không mở rộng quyền

Để thấy rõ ranh giới, ví dụ dưới đây chỉ cho phép **owner có vai trò cấp quyền riêng** cấp `report:read` cho **một user cùng tenant**, trong thời hạn tối đa ba ngày. Người được ủy quyền **không được ủy quyền tiếp**. PEP tạo `Subject`, `Report` và `ReadGrant` sau khi đã xác thực/validate nguồn tin cậy ở server.

```ts
type Role = "viewer" | "editor" | "sharer";
type Permission = "report:read";

type Subject = {
  id: string;
  active: boolean;
  sessionValid: boolean;
  activeTenantId: string;
  memberTenantIds: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  ownerSharePermissionActive: boolean; // PIP xác minh membership + quyền share hiện hành
  classification: "normal" | "restricted";
  version: number;
};

type ReadGrant = {
  id: string;
  tenantId: string;
  reportId: string;
  grantorId: string;
  granteeId: string;
  permission: Permission;
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
};

type Decision = {
  effect: "Permit" | "Deny";
  reason: string;
};

const MAX_GRANT_MS = 3 * 24 * 60 * 60_000;
const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const permit = (reason: string): Decision => ({ effect: "Permit", reason });

function activeInTenant(user: Subject, tenantId: string): boolean {
  return user.active && user.sessionValid &&
    user.memberTenantIds.includes(tenantId);
}

function clearanceOk(user: Subject, report: Report): boolean {
  return report.classification === "normal" ||
    user.clearance === "restricted";
}

// Input: requestedExpiresAtMs từ client đã parse/validate kiểu ở server;
// grantor, recipient, report từ các nguồn đáng tin.
function authorizeDirectReadGrant(
  grantor: Subject,
  recipient: Subject,
  report: Report,
  requestedExpiresAtMs: number,
  nowMs: number,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(requestedExpiresAtMs))
    return deny("invalid_time");

  const tenant = grantor.activeTenantId;
  if (report.tenantId !== tenant ||
      !activeInTenant(grantor, tenant) ||
      !recipient.active ||
      !recipient.memberTenantIds.includes(tenant))
    return deny("tenant_or_identity_boundary");

  // Không cho cấp cho chính mình; không coi delegated_reader là owner.
  if (grantor.id === recipient.id ||
      report.ownerId !== grantor.id)
    return deny("not_authorized_grantor");

  // Quyền share là quyền độc lập với read/update.
  const roles = grantor.rolesByTenant[tenant];
  if (!Array.isArray(roles) || !roles.includes("sharer"))
    return deny("missing_share_permission");

  // Grant vô ích/không hợp lệ nếu recipient không đủ clearance hiện tại.
  if (!clearanceOk(recipient, report))
    return deny("recipient_classification_restriction");

  if (requestedExpiresAtMs <= nowMs ||
      requestedExpiresAtMs - nowMs > MAX_GRANT_MS)
    return deny("invalid_grant_duration");

  return permit("grant_read_allowed");
}

function authorizeReportRead(
  subject: Subject,
  report: Report,
  scopedGrants: readonly ReadGrant[],
  nowMs: number,
): Decision {
  const tenant = subject.activeTenantId;
  if (!Number.isFinite(nowMs)) return deny("invalid_server_time");
  if (!activeInTenant(subject, tenant) ||
      report.tenantId !== tenant)
    return deny("tenant_or_session_boundary");
  if (!clearanceOk(subject, report))
    return deny("classification_restriction");

  if (subject.id === report.ownerId) {
    return permit("direct_owner");
  }

  // Policy này CHỈ công nhận grant trực tiếp do owner hiện tại cấp.
  const validGrant = report.ownerSharePermissionActive &&
    scopedGrants.some(g =>
    g.tenantId === tenant &&
    g.reportId === report.id &&
    g.granteeId === subject.id &&
    g.grantorId === report.ownerId &&
    g.permission === "report:read" &&
    g.revokedAtMs === null &&
    Number.isFinite(g.validFromMs) &&
    Number.isFinite(g.expiresAtMs) &&
    g.validFromMs <= nowMs &&
    nowMs < g.expiresAtMs
  );
  return validGrant
    ? permit("delegated_read")
    : deny("no_effective_relationship");
}
```

### Điều kiện nguồn tin cậy của mã ví dụ

- `Subject.activeTenantId` phải do phiên đã xác minh quyết định; `memberTenantIds` và `rolesByTenant` cần tải từ entitlement/membership service có thẩm quyền.
- `Report.ownerId`, `tenantId` và classification được lấy từ resource service/database, không từ body của người cấp hoặc người đọc. Thuộc tính `ownerSharePermissionActive` là **kết quả kiểm chứng hiện hành từ PIP** về membership và permission `report:share` của chính owner; nếu PIP không kiểm chứng được phải chặn, không mặc định `true`.
- `ReadGrant` chỉ được dùng sau khi repository xác minh schema, resource, tenant và trạng thái thu hồi. Hàm `authorizeReportRead` ràng buộc grantor vào **owner hiện tại** và kiểm tra thuộc tính `ownerSharePermissionActive` từ PIP. SQL ở mục 9 minh họa riêng kiểm tra membership tại thời điểm đọc; quyền `report:share` cần kiểm tra thêm từ entitlement service hoặc điều kiện được bảo đảm tương đương.
- `Role sharer` trong ví dụ biểu diễn quyền `report:share`; chỉ role thôi chưa đủ vì người cấp còn phải là **owner đúng report**. Người có grant read không được biến thành sharer. Người nhận cần identity và membership còn hoạt động khi được cấp quyền, **không cần có phiên đăng nhập đang mở** tại lúc grantor tạo grant.
- Hàm `authorizeDirectReadGrant` chỉ đưa ra **quyết định**, không tạo grant. Việc ghi cần lặp lại những điều kiện có thể biến đổi bằng transaction/conditional write để tránh race giữa kiểm tra và lưu.
- Hàm `authorizeReportRead` minh họa **một đường cấp quyền**: owner hoặc direct grant. Nếu hệ thống có ACL, folder inheritance hay nhóm, cần tích hợp các đường được policy cho phép nhưng vẫn áp mọi quy tắc bắt buộc như tenant, classification và Deny.

Đừng ép dữ liệu mạng sang kiểu TypeScript bằng `as Subject` rồi coi như đã xác thực. Để an toàn, PIP cần runtime validator cho role, membership, timestamp, tenant, ID và quan hệ; lỗi thiếu thuộc tính bắt buộc phải dẫn đến `Indeterminate`/fail closed ở tầng tích hợp.

### Handler cấp ủy quyền minh họa

```ts
// Pseudocode: interface phụ thuộc framework, PIP và database cụ thể.
async function delegateReportRead(req: HttpRequest) {
  const grantor = await loadVerifiedSubject(req);
  const report = await loadReportInTenant(
    req.params.reportId, grantor.activeTenantId,
  );
  if (!report) return notFoundResponse();

  // Xác định người nhận bằng ID từ body sau validate,
  // nhưng membership/active từ nguồn tin cậy.
  const recipientId = validateSubjectId(req.body.granteeId);
  const recipient = await loadVerifiedRecipient(recipientId);
  const nowMs = Date.now();
  const expiresAtMs = validateExpiration(req.body.expiresAt);
  const decision = authorizeDirectReadGrant(
    grantor, recipient, report, expiresAtMs, nowMs,
  );
  await auditDelegationDecision({
    actorId: grantor.id,
    granteeId: recipient.id,
    tenantId: report.tenantId,
    reportId: report.id,
    action: "report:share",
    decision,
  });
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Repo phải kiểm tra lại owner/membership/phiên bản cần thiết
  // trong transaction; grantor ID = verified subject, resource = resolved ID.
  const grantId = await insertGrantConditionally({
    grantorId: grantor.id,
    granteeId: recipient.id,
    tenantId: report.tenantId,
    reportId: report.id,
    permission: "report:read",
    expiresAtMs,
    expectedReportVersion: report.version,
  });
  return grantId ? createdResponse(grantId) : conflictResponse();
}
```

Không có câu lệnh `INSERT` cuối cùng nào được phép dùng `grantorId`, `tenantId`, `reportId` tự khai trong body. **Đổi ID khi ghi** sau khi kiểm tra (check R42, insert grant R99) là biến thể của lỗ hổng IDOR/BOLA.

## 11. Thu hồi grant và mất quyền từ nguồn

Thu hồi có thể xảy ra vì nhiều lý do:

| Sự kiện | Hậu quả theo policy mẫu |
|---|---|
| Owner thu hồi grant trước hạn | Grant lập tức không được dùng cho quyết định mới theo cam kết cập nhật |
| `expiresAt` đã qua | Không cần thao tác thủ công; grant không còn hiệu lực |
| Người nhận rời tenant | Không còn active membership; grant không thể cho Permit |
| Report chuyển owner từ Mai sang người khác | Grant do Mai cấp không còn thỏa `grantorId = current ownerId` |
| Report bị chuyển thành `restricted` | Người nhận không có clearance cần thiết bị từ chối |
| Người cấp mất thẩm quyền share/membership | Hệ thống cần vô hiệu hóa grant theo quy tắc nguồn thẩm quyền |
| Một grant cha bị thu hồi | Mọi grant phụ thuộc nó phải bị vô hiệu hóa theo chính sách chuỗi |
| Role/policy được thay đổi | Đánh giá lại các grant hiện hành theo policy version và quy tắc rollout |

### Revocation không nên xóa audit

Có thể đặt `revoked_at` thay vì xóa hàng:

```sql
UPDATE report_delegations
SET revoked_at = CURRENT_TIMESTAMP
WHERE id = :grantId
  AND tenant_id = :verifiedTenantId
  AND revoked_at IS NULL
  AND (
    grantor_id = :verifiedActorId
    -- Hoặc policy riêng xác nhận actor có quyền quản trị grant.
  );
```

Câu lệnh minh họa cho phép grantor thu hồi grant mình cấp; hệ thống thực cần kiểm tra `report:revoke_share`, resource và các trường hợp admin được thu hồi theo policy. Không dùng input `actorId` do client tự khai. Việc thu hồi nên có audit cho ai thu hồi, khi nào, grant nào, lý do nghiệp vụ được phép lưu và ảnh hưởng tới job/cache.

### Cache và độ mới khi thu hồi

Một cached decision `Permit` có thể còn sống sau khi grant bị thu hồi. Cache key phải xét subject, tenant, action, resource, nguồn quan hệ, policy version và giới hạn thời gian. Với grant hết hạn ở T, **cache Permit không được còn hợp lệ sau T**; TTL hiệu lực có thể phải là giá trị nhỏ hơn giữa TTL mặc định và thời gian đến lúc grant hết hạn.

Với thu hồi trước hạn, cần cơ chế invalidation, revision/epoch hoặc đọc lại graph từ nguồn có thẩm quyền phù hợp cam kết hiệu lực. Cache graph có thể lưu cạnh, nhưng PEP vẫn phải áp yêu cầu session/ABAC hiện hành; không tự trả lại một `Permit` cũ dựa vào điều kiện role/tenant đã đổi.

### Tác vụ nền và file đã tạo

Nếu Bình tạo export job khi có delegated_reader, điều đó **không mặc định** cho Bình quyền `report:export` — một permission riêng phải được cấp và chính sách phải cho phép xuất dữ liệu từ quan hệ delegated_reader. Nếu job được cho phép tạo trước khi grant bị thu hồi, worker cần kiểm tra quyền theo mô hình thời điểm đã định nghĩa. File đã tải rồi không thể thu hồi vật lý từ mọi bản sao; với file còn nằm ở storage, phải có quyền download/TTL và cơ chế hủy phù hợp.

## 12. Những sai lầm phổ biến và cách phòng ngừa

| Sai lầm | Hậu quả | Cơ chế phòng ngừa |
|---|---|---|
| Kiểm tra có grant ID là cho phép | Dùng grant hết hạn, bị thu hồi hoặc không đúng người | Re-evaluate grant có nguồn, trạng thái, thời gian và tenant |
| Người có quyền đọc được cấp quyền share | Delegated reader trở thành delegator ngoài ý định | `report:share` tách khỏi `report:read`, không tự cho quyền tái ủy quyền |
| Cấp grant theo `resourceId` client đưa trong body | Check R42 nhưng cấp trên R99 | Dùng canonical resource đã resolve từ path/server |
| Grant không ràng buộc tenant | Bình ở alpha truy cập đối tượng beta | So sánh active tenant, resource tenant, grant tenant và membership |
| Không kiểm tra owner hiện tại | Grant của owner cũ tồn tại sau chuyển quyền | Phụ thuộc owner/source entitlement còn hiệu lực hoặc policy quản trị rõ |
| Cho phép chuỗi delegation vô hạn | Khuếch đại quyền, graph cycle, truy vấn tốn tài nguyên | Giới hạn depth, parent chain, visited set, quota và deadline |
| Cache `Permit` không xét grant version/expiry | Tiếp tục đọc sau thu hồi/hết hạn | Giới hạn TTL theo expiry, invalidation/revision, kiểm tra thời gian |
| Cấp quyền cho email chưa xác minh | Sai người nhận hoặc chiếm quyền khi email được tái sử dụng | Resolve canonical identity và quy trình invitation có xác minh |
| Role admin bỏ qua ranh giới tenant | Admin beta chia sẻ dữ liệu alpha | Policy admin có scope rõ, tenant/resource PEP |
| Thu hồi bằng cách xóa log | Không truy vết được ai cấp quyền | Tách grant state và audit lịch sử |
| Dùng grant read để chạy export/update | Chức năng khác được nâng quyền | Kiểm tra action/permission riêng trên từng đường |
| PIP lỗi nhưng dùng cache stale vô điều kiện | Cấp quyền khi không còn biết quan hệ hợp lệ | Fail closed theo yêu cầu độ mới và policy |

### Lỗ hổng “confused deputy” trong hệ thống nhiều dịch vụ

Ví dụ một service A nhận yêu cầu `shareReport(R42, grantee=Binh)` từ Mai rồi dùng token quản trị của service A gọi service B để tạo grant. Nếu B chỉ tin “A là service tin cậy” mà không xác minh **hành động thay mặt ai** và **phạm vi ủy quyền của Mai**, A vô tình trở thành *confused deputy*: kẻ gọi lợi dụng quyền rộng của dịch vụ để vượt phân quyền object-level.

Luồng service-to-service nên truyền một ngữ cảnh ủy quyền đáng tin hoặc token ủy quyền có phạm vi, bảo đảm tại điểm ghi grant có kiểm tra **actor, action, resource, tenant, recipient, thời hạn**. Service identity xác định **dịch vụ gọi**, không tự chứng minh user cuối có quyền.

### Quyền từ nhóm không mặc định là quyền chuyển nhượng

Nếu Bình được đọc R42 vì là `team:analyst#member`, Bình không tự có quyền tạo `delegated_reader` cho người ngoài nhóm. Quyền membership do quản trị nhóm quyết định, còn quyền share do owner/policy tài nguyên quyết định. Nếu mọi thành viên nhóm được phép thêm thành viên tùy ý, quyền quản lý membership trở thành quyền gián tiếp chia sẻ tất cả resource thừa kế từ nhóm — cần cân nhắc rủi ro và audit ở API quản trị nhóm.

## 13. Chính sách kết hợp, lỗi và tính nhất quán

**Quan hệ ReBAC chỉ là một nguồn chứng cứ cấp quyền**. Quyết định cuối có thể kết hợp:

```text
PEP.allow =
  authenticated AND sessionValid
  AND actionPermitted
  AND resourceResolved
  AND tenantBoundarySatisfied
  AND (
    directOwner
    OR directACL
    OR effectiveDelegatedRelation
    OR inheritedRelationAllowedByPolicy
  )
  AND ABACConstraintsSatisfied
  AND noOverridingDeny
  AND evaluationSucceeded
```

Nếu PDP trả `Indeterminate` vì không tải được membership hoặc revocation state, PEP **không biến nó thành Permit**. Nếu không có đường quan hệ hợp lệ, mặc định từ chối. Với engine có policy combining như deny-overrides, quy tắc Deny áp dụng phải có thứ tự/ý nghĩa rõ; không nên dừng ngay ở grant đầu tiên trả Allow mà bỏ qua chính sách classification hoặc session.

### Time-of-check to time-of-use (TOCTOU)

Một tình huống điển hình:

```text
T1: Mai là owner R42 và có quyền share; PDP cho phép cấp grant.
T2: Admin chuyển owner R42 sang Tuấn và đổi version của report.
T3: API cấp grant dựa trên owner cũ của T1.
T4: Bình dùng grant mới hoặc cached Permit để đọc R42.
```

Cần tránh việc **kiểm tra một quan hệ rồi ghi quan hệ khác hoặc dựa trên phiên bản cũ**. Khi tạo grant, kiểm tra lại điều kiện owner/version trong cùng transaction hoặc conditional insert nếu dữ liệu ở một nguồn có thể quản lý nhất quán. Khi sử dụng grant, kiểm tra owner hiện tại và sự còn hiệu lực của nguồn thẩm quyền theo policy. Với hệ thống phân tán, phải xác định cách đồng bộ/revision và giới hạn thời gian thu hồi, không tuyên bố transaction ở một database bảo đảm trạng thái ở mọi hệ thống khác.

### Kiểm soát số lượng và thời gian thực thi của graph evaluation

Đồ thị lớn, nhiều membership và quyền thừa kế có thể tạo truy vấn tốn tài nguyên. Áp giới hạn độ sâu, số node/cạnh duyệt, deadline PIP/PDP, cache có kiểm soát và quota cho thao tác share. Nếu phép duyệt bị cắt vì vượt giới hạn, kết quả phải là **không thể xác định/từ chối an toàn**, không xem việc chưa tìm thấy Deny là chứng cứ cho Permit. Tránh phát tán chi tiết quan hệ nhạy cảm trong lỗi gửi client.

## 14. Kiểm toán và quản lý policy ủy quyền

Delegation có hai loại sự kiện cần phân biệt:

1. **Quan hệ được cấp/sửa/thu hồi:** ai là grantor, ai là grantee, trên resource/tenant nào, permission và giới hạn gì, theo policy version nào, ai phê duyệt, có cần consent không.
2. **Quan hệ được sử dụng:** subject nào đã dùng đường quan hệ nào để thực hiện action nào, đối tượng thật, thời điểm, quyết định của PDP và kết quả nghiệp vụ.

Một event audit minh họa:

```json
{
  "eventType": "delegation.granted",
  "requestId": "req-802",
  "actorId": "mai",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "granteeId": "binh",
  "grantId": "g-702",
  "permission": "report:read",
  "expiresAt": "2026-12-01T10:00:00Z",
  "policyVersion": "delegation-policy-v3",
  "outcome": "created"
}
```

Audit không cần chứa toàn bộ nội dung R42, secret, access token hoặc thông tin nhạy cảm ngoài nhiệm vụ điều tra. Có thể dùng correlation ID để nối sự kiện `grant_created`, `grant_revoked`, `authz_permit`, `authz_deny` và kết quả đọc dữ liệu. Sự kiện cho phép tạo grant **không đồng nghĩa** grant đã ghi thành công; cần log kết quả commit thực tế.

### Thay đổi chính sách

Khi cập nhật policy, cần xác định: grant hiện hành được **đánh giá theo policy mới** hay được giữ một số quyền theo bản quyền trước đó? Ai có quyền thu hồi tự động, chuyển owner, quản lý nhóm và chuyển tenant? Các thay đổi như “delegatee được ủy quyền tiếp” có thể làm nhiều grant cũ bỗng mở quyền ngoài dự kiến; nên phát hành permission mới, migration có kiểm chứng và test hồi quy, không âm thầm mở rộng ý nghĩa `delegated_reader`.

Các metric hữu ích gồm số grant còn hiệu lực theo tenant, grant sắp hết hạn, grant bị từ chối do role/tenant/source thay đổi, số lần truy cập qua delegated path, số grant ngoài giới hạn chính sách, lỗi graph/PIP và độ trễ thu hồi. Không công bố danh sách người nhận/quyền liên quan cho một chủ thể chưa có quyền quản trị grant.

## 15. Ma trận kiểm thử Delegated relationship

Thiết lập dữ liệu: tenant `alpha` và `beta`; Mai là owner `R42` tại alpha và có `report:share`; Bình là thành viên alpha, có clearance cần thiết; Lan là người khác trong alpha; `R99` thuộc alpha nhưng owner khác; `B17` thuộc beta. Mô hình áp dụng **direct read delegation**, thời hạn tối đa ba ngày và grant mất hiệu lực khi grantor mất quyền share/owner hiện hành.

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| D01 | Mai tạo grant đọc R42 cho Bình, đúng tenant, hạn hợp lệ | Grant được tạo; audit ghi actor/resource/grantee |
| D02 | Bình đọc R42 khi grant còn hiệu lực và đủ clearance | `Permit` cho `report:read` |
| D03 | Bình cố `PATCH /reports/R42` bằng delegated_reader | `Deny`; không ghi |
| D04 | Bình cố cấp grant cho Lan từ quyền đọc được ủy quyền | `Deny` vì không có `report:share` |
| D05 | Mai muốn cấp `report:delete` qua API share-read | Từ chối/validation failure; không tạo grant |
| D06 | Mai tạo grant cho user ngoài tenant alpha | Từ chối, không bỏ qua membership |
| D07 | Admin beta tạo grant trên R42 alpha | Từ chối do tenant/resource scope |
| D08 | Client ghi `resourceId=R99`, `grantorId=mai` trong body | Không thể khiến server cấp grant lên R99 |
| D09 | Grant của R42 được dùng để đọc R99 | `Deny`, kể cả ID cùng định dạng |
| D10 | Grant hết hạn hoặc chưa đến `validFrom` | Không có `Permit` |
| D11 | Grant bị thu hồi sớm | Quyết định mới từ chối theo cam kết thu hồi |
| D12 | Owner của R42 đổi từ Mai sang Tuấn | Grant cũ không còn hiệu lực trong policy mẫu |
| D13 | Mai mất `report:share` nhưng vẫn là owner | Đường delegated bị chặn theo policy mẫu; owner trực tiếp xét riêng |
| D14 | Bình bị loại khỏi alpha hoặc phiên hết hạn | Từ chối đọc, dù grant còn hàng trong DB |
| D15 | R42 chuyển `normal` → `restricted`, Bình clearance thấp | Từ chối theo ABAC, không vì grant mà bỏ qua classification |
| D16 | Role/membership/PIP không đọc được, schema grant lỗi | Fail closed, không giả định quyền hợp lệ |
| D17 | Hai grant độc lập cho Bình; thu hồi một grant | Không vô hiệu hóa grant độc lập hợp lệ nếu policy cho nhiều đường |
| D18 | Grant cha bị thu hồi trong mô hình ủy quyền nhiều tầng | Không còn đường hợp lệ cho grant con phụ thuộc |
| D19 | Đồ thị có chu trình user/group/delegation | Không vòng lặp vô hạn, không tự cho phép vì cycle |
| D20 | Tạo grant đồng thời lúc report đổi owner | Không commit grant trái thẩm quyền hiện hành |
| D21 | Cache vẫn chứa `Permit` sau thu hồi | Tuân thủ giới hạn hiệu lực/invalidation, không rò dữ liệu |
| D22 | Grant còn hạn nhưng user dùng export/download API | Chỉ được nếu có **permission export/download riêng** |
| D23 | ID resource cục bộ trùng ở alpha và beta | Không trộn grant/cache giữa tenant |
| D24 | User dò ID grant và gọi API xem/thu hồi của người khác | Không lộ metadata/grant ngoài quyền |
| D25 | Callback/retry tạo grant lặp | Idempotency và audit không tạo nhiều quyền ngoài ý định |

### Unit test với policy TypeScript ở mục 10

```ts
// Giả định các kiểu và hàm của mục 10 được import trong Jest/Vitest.
const NOW = 1_800_000_000_000;
const report: Report = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "mai",
  ownerSharePermissionActive: true,
  classification: "normal",
  version: 7,
};
const mai: Subject = {
  id: "mai", active: true, sessionValid: true,
  activeTenantId: "alpha", memberTenantIds: ["alpha"],
  rolesByTenant: { alpha: ["sharer"] },
  clearance: "restricted",
};
const binh: Subject = {
  ...mai, id: "binh", rolesByTenant: { alpha: ["viewer"] },
  clearance: "standard",
};
const grant: ReadGrant = {
  id: "g-702", tenantId: "alpha", reportId: "R42",
  grantorId: "mai", granteeId: "binh",
  permission: "report:read",
  validFromMs: NOW - 1_000,
  expiresAtMs: NOW + 60_000,
  revokedAtMs: null,
};

expect(authorizeDirectReadGrant(
  mai, binh, report, NOW + 60_000, NOW,
).effect).toBe("Permit");
expect(authorizeDirectReadGrant(
  binh, mai, report, NOW + 60_000, NOW,
).effect).toBe("Deny"); // Bình không phải owner
expect(authorizeDirectReadGrant(
  { ...mai, rolesByTenant: { alpha: ["viewer"] } },
  binh, report, NOW + 60_000, NOW,
).effect).toBe("Deny"); // thiếu quyền share
expect(authorizeDirectReadGrant(
  mai, { ...binh, sessionValid: false }, report, NOW + 60_000, NOW,
).effect).toBe("Permit"); // người nhận không cần session đang mở khi cấp

expect(authorizeReportRead(binh, report, [grant], NOW).effect)
  .toBe("Permit");
expect(authorizeReportRead(binh, report, [
  { ...grant, revokedAtMs: NOW - 10_000 },
], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, report, [
  { ...grant, expiresAtMs: NOW - 1 },
], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, {
  ...report, ownerId: "tuan",
}, [grant], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, {
  ...report, ownerSharePermissionActive: false,
}, [grant], NOW).effect).toBe("Deny");
expect(authorizeReportRead(binh, {
  ...report, classification: "restricted",
}, [grant], NOW).effect).toBe("Deny");
expect(authorizeReportRead({
  ...binh, activeTenantId: "beta", memberTenantIds: ["beta"],
}, report, [grant], NOW).effect).toBe("Deny");
```

**Test đơn vị chỉ kiểm tra quyết định với dữ liệu được giả định là đáng tin.** Integration test phải xác nhận route share lấy actor từ session, nạp object/owner từ DB, kiểm tra entitlement PIP, ghi grant có điều kiện, index/tenant isolation, logic revocation thực tế, invalidation cache, đường download/export và kiểm tra kết quả database sau khi thất bại. Cần cả trường hợp `Permit` hợp lệ để không “đạt” chỉ vì hệ thống luôn trả `Deny`.

## 16. Bài tập tình huống

Một ứng dụng quản lý hồ sơ nội bộ có tenant `north` và `south`. An là owner hồ sơ `DOC-10` thuộc `north` và có quyền `document:share_read`. An cấp quyền đọc trong 48 giờ cho Bình, cùng tenant. Sau 12 giờ, Bình muốn:

1. Gửi `POST /documents/DOC-10/delegations` để cấp quyền đọc cho Chi.
2. Tải toàn bộ hồ sơ và tệp đính kèm qua `POST /documents/DOC-10/export`.
3. Xem hồ sơ `DOC-11` trong cùng folder dù grant chỉ ghi `DOC-10`.
4. Tiếp tục đọc `DOC-10` sau khi An bị chuyển sang tenant khác, owner của tài liệu chuyển sang Minh.
5. Dùng một URL download cũ sau khi admin đã thu hồi grant.

**Câu hỏi:**

- Trong mô hình non-transitive, hành động (1) có được phép không? Điều kiện nào cần có nếu muốn hỗ trợ ủy quyền nhiều tầng?
- Hành động (2) cần những permission độc lập nào? Đối tượng con/file đính kèm được cấp quyền theo chính sách nào?
- Vì sao grant `DOC-10` không tự mở quyền `DOC-11`? Nếu có folder inheritance thì chính sách phải mô tả ra sao?
- Khi owner thay đổi, cần xử lý đường grant và cache thế nào? Sự khác biệt giữa “thu hồi grant” và “thu hồi nội dung đã tải” là gì?
- Hãy thiết kế bảy test HTTP/DB để chứng minh không có BOLA/IDOR khi client thay resource ID, grantee ID, tenant ID, thời hạn, depth, permission hoặc dùng grant cũ.

**Gợi ý:** Đọc không bao gồm chia sẻ tiếp, export hay đọc file con nếu chưa có policy rõ. Non-transitive chỉ cho Bình dùng quyền đọc `DOC-10`, không tạo grant khác. Khi owner/tenant/ACL thay đổi, xác minh lại nguồn thẩm quyền, kết hợp revocation và cache invalidation. Link ký thường có hiệu lực đến hạn nếu không có biện pháp thu hồi bổ sung; không thể lấy lại mọi bản sao file đã được tải.

## 17. Checklist thiết kế và ghi nhớ

Trước khi triển khai delegated relationship, xác nhận:

1. **Canonical resource, action, tenant và subject:** mọi identity/relationship dùng nguồn đáng tin, không lấy grantor hoặc tenant từ body.
2. **Can delegate khác can use:** chỉ actor được cấp riêng quyền share/delegate mới được tạo grant, trên đúng đối tượng mà họ còn thẩm quyền.
3. **Không khuếch đại quyền:** giới hạn action, resource, trường, tenant, thời gian, người nhận và độ sâu; mặc định không cho ủy quyền tiếp.
4. **Nguồn thẩm quyền hiện hành:** policy nói rõ grant còn hiệu lực thế nào khi owner, role, membership, classification hoặc policy thay đổi.
5. **Đúng đời sống grant:** tạo, dùng, gia hạn, thu hồi, hết hạn, audit và cache đều có trạng thái/điều kiện rõ.
6. **Graph evaluation có giới hạn:** tránh chu trình, chuỗi ủy quyền vô hạn, query tốn tài nguyên hoặc fail open khi timeout.
7. **Dữ liệu nhiều tenant:** grant/resource/membership và cache key luôn xét tenant; cross-tenant sharing chỉ qua policy riêng.
8. **Bảo vệ mọi API:** read, update, export, nested resolver, batch, job và file download không suy thêm quyền từ delegated_reader.
9. **Fail closed:** khi thiếu nguồn PIP, thiếu attribute bắt buộc hoặc kết quả `Indeterminate`, PEP không cho thực hiện hành động.
10. **Kiểm thử đường lỗi thật:** so sánh response, thay đổi DB/job, audit, cache sau revocation và hành vi đồng thời; không chỉ test hàm tính quyền.

**Ghi nhớ:** **Delegated relationship** là một **đường quan hệ có điều kiện** từ người có thẩm quyền tới người nhận trên tài nguyên/phạm vi nhất định. Nó không phải chuyển quyền sở hữu, không phải role toàn cục và không tự cho phép tiếp tục ủy quyền. Muốn quyết định an toàn, PDP phải xác minh đường quan hệ hiện hành cùng subject, action, resource, tenant, context và các ràng buộc ABAC; PEP chỉ thực thi khi mọi điều kiện đều thỏa. Quyền ủy quyền hẹp, thời hạn rõ, thu hồi nhất quán, đánh giá đồ thị có giới hạn và kiểm thử BOLA/IDOR là nền tảng để ReBAC vận hành an toàn.
