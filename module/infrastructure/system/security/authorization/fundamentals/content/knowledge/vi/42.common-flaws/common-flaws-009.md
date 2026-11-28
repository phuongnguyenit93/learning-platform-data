# Privilege creep: tích lũy quyền truy cập vượt nhu cầu theo thời gian

## Mục tiêu bài học

Trong chương **Common flaws** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này giải thích **privilege creep**: quyền truy cập của một người dùng, nhóm hoặc workload tăng dần hoặc tồn tại lâu hơn nhu cầu công việc, vì quy trình cấp quyền nhanh hơn quy trình rà soát và thu hồi. Chủ đề gắn trực tiếp với phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**, RBAC, ABAC, quyền cấp đối tượng, tenant, kiểm soát tại server, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập.

Học xong bài này, bạn có thể:

- Phân biệt **privilege creep**, **privilege escalation** và một quyền rộng nhưng đã được phê duyệt.
- Xác định những đường cấp quyền chồng lấn: role, nhóm, quyền trực tiếp, ACL trên đối tượng, tenant, delegation, tài khoản dịch vụ và quyền khẩn cấp.
- Phân tích vòng đời **joiner–mover–leaver**, thay đổi nhiệm vụ, chuyển tenant và các điểm phát sinh quyền tồn dư.
- Thiết kế biện pháp **least privilege**, thời hạn cấp quyền, xét duyệt, tách nhiệm vụ và thu hồi quyền có thể đối soát.
- Viết kiểm tra phát hiện quyền hết hạn, quyền không còn liên quan, quyền gián tiếp và cached authorization vẫn còn tác dụng.
- Kiểm thử cả **đường cấp/quản lý quyền** lẫn **quyết định sử dụng quyền** tại API, repository, job và tenant.

## 1. Privilege creep là gì?

Giả sử Alice gia nhập bộ phận kế toán của tenant A và được gán role `billing-viewer`. Ba tháng sau cô phụ trách kiểm toán nên được thêm `billing-auditor`. Sau đó Alice chuyển sang bộ phận hỗ trợ, được thêm `support-agent` nhưng các role kế toán vẫn còn. Một đợt xử lý sự cố còn tạo grant `invoice:export` kéo dài vô thời hạn.

Mỗi lần cấp quyền có thể hợp lý **tại thời điểm đó**, nhưng sau nhiều thay đổi, Alice sở hữu tập quyền rộng hơn nhiệm vụ hiện tại. Khi đó:

- Tài khoản Alice bị chiếm sẽ có phạm vi truy cập lớn hơn cần thiết.
- Alice có thể vô tình hoặc cố ý sử dụng một quyền cũ để đọc/xuất dữ liệu nhạy cảm.
- Một lần thay đổi role chưa chắc loại bỏ quyền tương đương do **grant khác** vẫn còn.
- Đội bảo mật khó giải thích **vì sao quyền tồn tại**, ai phê duyệt và khi nào cần kết thúc.

**Privilege creep là sự tích lũy hoặc duy trì quyền không còn phù hợp với nhu cầu đã được phê duyệt.** Đây là rủi ro về **vòng đời quyền**, không nhất thiết bắt đầu từ một lần khai thác kỹ thuật. Nếu một user sau đó lợi dụng quyền tích lũy để thực hiện hành động trái mục đích, đó có thể trở thành sự cố sử dụng sai quyền; nếu hệ thống cho phép vượt phạm vi phân quyền, còn có thể là lỗi leo thang đặc quyền.

### Phân biệt với các khái niệm gần nhau

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Privilege creep** | Tích lũy hoặc giữ quyền vượt nhu cầu hiện hành | Nhân viên đã chuyển bộ phận vẫn còn role admin ở dự án cũ |
| **Vertical privilege escalation** | Vượt ranh giới cấp độ quyền | Viewer khai thác API để tự cấp `tenant-admin` |
| **Horizontal privilege escalation** | Vượt ranh giới user, đối tượng hoặc tenant ngang hàng | User A đọc dữ liệu private của user B |
| **Excessive permission at grant time** | Cấp quyền rộng hơn nhu cầu ngay từ đầu | Tạo service account chỉ để đọc nhưng cấp `*:*` |
| **Authorized privileged access** | Quyền cao có phê duyệt, phạm vi, mục đích và hiệu lực rõ | Admin được cấp quyền xử lý sự cố trong 30 phút |

Một role rộng không tự động là privilege creep nếu người giữ nó thực sự cần và được kiểm soát. Ngược lại, một permission nhỏ như `invoice:read` có thể là quyền tồn dư nghiêm trọng nếu áp dụng cho **toàn bộ tenant khách hàng** sau khi user đã rời dự án.

## 2. Quyền hiệu lực là tổng hợp từ nhiều nguồn

Để phát hiện privilege creep, không thể chỉ xem bảng `user_roles`. Trong ứng dụng hiện đại, quyền có thể đến từ:

| Nguồn quyền | Ví dụ | Nguy cơ tích lũy |
| --- | --- | --- |
| **Role RBAC** | `billing-admin` trong tenant A | Role mới được thêm mà role cũ không bị gỡ |
| **Role hierarchy** | `tenant-admin` bao gồm quyền `billing:write` | Quyền gián tiếp bị bỏ sót khi review |
| **Nhóm/đồng bộ IdP** | Nhóm `finance-legacy` cấp nhiều role | Chuyển bộ phận nhưng vẫn ở nhóm cũ |
| **Direct grant** | `invoice:export` cấp riêng Alice | Ngoại lệ không có hạn hoặc không có owner |
| **Object ACL/ownership** | Alice được chia sẻ tài liệu `DOC-9` | Không thu hồi quyền khi kết thúc dự án |
| **Tenant/project membership** | Có quyền xem tenant B theo hợp đồng hỗ trợ cũ | Quyền liên tenant tồn dư |
| **Delegation/impersonation** | Quyền hành động thay user khác | Phiên ủy quyền hoặc approval tồn tại quá lâu |
| **Service/workload identity** | `report-worker` có quyền truy cập mọi invoice | Workload đổi nhiệm vụ nhưng scope không giảm |
| **Break-glass / emergency access** | Quyền hỗ trợ khẩn cấp | Quyền tạm thời vô tình trở thành quyền thường trực |
| **Token/session/cache** | JWT chứa role cũ, cache `ALLOW` cũ | Quyền vẫn **có hiệu lực tạm thời** sau khi grant đã bị thu hồi |

Tập quyền hiệu lực phụ thuộc mô hình kết hợp quy tắc của hệ thống. Một mô hình khái niệm đơn giản:

```text
candidate_grants(subject, scope)
    = direct_grants
    + role_grants
    + inherited_group_grants
    + object_ACL_grants
    + valid_delegations

decision = policy_engine(
    subject,
    action,
    resource,
    trusted_context,
    candidate_grants,
    explicit_denies_and_constraints
)
```

Đây **không** phải phép cộng quyền vô điều kiện: policy có thể chứa explicit DENY, yêu cầu phân tách nhiệm vụ, tenant isolation, trạng thái membership, nhãn dữ liệu, thời gian hoặc ABAC khác. Cần đánh giá **effective permission trong ngữ cảnh thực tế**, không chỉ đếm số role.

### Câu hỏi truy nguyên cần trả lời

Với mỗi permission mà một subject thực sự có thể dùng, hệ thống nên có khả năng giải thích:

1. **Nguồn cấp:** role trực tiếp, group, ACL, delegation hay service credential nào?
2. **Phạm vi:** tenant, project, object, hành động và trường dữ liệu nào?
3. **Lý do nghiệp vụ:** nhiệm vụ hoặc ticket nào yêu cầu quyền?
4. **Trách nhiệm:** ai yêu cầu, ai phê duyệt, ai sở hữu đối tượng?
5. **Thời gian:** bắt đầu từ lúc nào, hết hạn khi nào, lần sử dụng hoặc review cuối?
6. **Điều kiện:** có approval, device posture, shift/time window, chính sách deny hoặc step-up auth không?

Một báo cáo ghi `Alice: 7 roles` không đủ kết luận. Ngược lại, một grant `tenant:*:export` duy nhất cũng có thể tạo rủi ro lớn nếu không có nhu cầu và giới hạn phù hợp.

## 3. Threat model: privilege creep hình thành ra sao?

### 3.1. Đường tích lũy điển hình

```mermaid
flowchart TD
    A[Nhân viên vào nhóm Finance] --> B[Cấp role billing-viewer]
    B --> C[Điều chuyển sang Support]
    C --> D[Thêm role support-agent]
    C --> E[Không gỡ role Finance]
    D --> F[Thêm grant export để xử lý sự cố]
    E --> G[Tập quyền hiệu lực mở rộng]
    F --> G
    G --> H{Có kiểm soát hạn quyền / review?}
    H -- Có --> I[Thu hồi grant không còn cần]
    H -- Không --> J[Privilege creep tồn tại]
    J --> K[Tăng ảnh hưởng nếu tài khoản bị lạm dụng]
```

Điểm yếu không chỉ nằm ở API cấp role. Nó có thể nằm ở **quy trình thay đổi nhân sự**, sync nhóm không đầy đủ, role không có owner, ACL gán trực tiếp rồi bị quên, thông tin tenant phân tán hoặc quyền tạm thời không có hạn.

### 3.2. Tài sản và ranh giới tin cậy

Đối với module phân quyền, những tài sản đáng bảo vệ gồm dữ liệu theo tenant, hóa đơn nhạy cảm, tài khoản người dùng, role assignment, policy, audit log, token/session và credential của service.

Các ranh giới quan trọng:

- **Người dùng/UI → API:** user có thể tự gửi `roleId`, `tenantId` và `expiresAt` trong request. Các giá trị này không chứng minh họ được phép yêu cầu quyền.
- **Provisioning/IAM → Service:** quyết định cấp/thu hồi quyền phải đến từ nguồn có thẩm quyền; mỗi service không nên giữ một bản sao permission vô hạn.
- **Tài khoản người → quyền workload:** user khởi tạo job không tự biến job thành một principal có mọi quyền của user hoặc admin.
- **Tenant A → tenant B:** role ở A không tự chuyển thành role ở B; thao tác hỗ trợ liên tenant cần chính sách riêng.
- **Policy decision → cache/session:** revocation đã commit không có nghĩa mọi cache, JWT và connection lập tức hết quyền nếu không có cơ chế lan truyền/kiểm tra.

### 3.3. Kịch bản lạm dụng và hệ quả

Một account hỗ trợ có thêm `invoice:export` từ dự án cũ. Kẻ tấn công chiếm được session hợp lệ của account đó. Nếu API export vẫn chấp nhận grant rộng, attacker có thể yêu cầu xuất dữ liệu khách hàng mà account không còn cần truy cập. Đây là hậu quả của **quyền không được thu hồi**; nếu request vẫn nằm trong permission kỹ thuật hiện hành, policy thực thi có thể trả ALLOW dù quyền đó **không còn được phê duyệt về nghiệp vụ**.

Phòng vệ vì vậy cần cả hai lớp:

1. **Quy trình vòng đời quyền** để grant không hợp lý bị phát hiện và thu hồi.
2. **Thực thi policy ở server** để permission không được áp dụng sai tenant, resource, action hoặc điều kiện.

## 4. Joiner–mover–leaver: ba thời điểm dễ phát sinh creep

| Sự kiện | Lỗi phổ biến | Kiểm soát phù hợp |
| --- | --- | --- |
| **Joiner** (gia nhập) | Gán role mặc định quá rộng hoặc sao chép quyền của nhân viên khác | Role tối thiểu theo nhiệm vụ, approval và scope cụ thể |
| **Mover** (đổi đội/vị trí/dự án) | Chỉ thêm quyền mới, không đối soát quyền cũ | So sánh quyền trước/sau, thu hồi grant không còn liên quan |
| **Leaver** (rời tổ chức) | Vô hiệu hóa tài khoản chính nhưng quên session, group, service token, shared ACL | Offboarding xuyên IAM, tenant, ACL, credential; audit kết quả |
| **Tạm quyền** (hỗ trợ, trực sự cố) | Grant khẩn cấp không hết hạn | TTL bắt buộc, just-in-time và review hậu sự cố |
| **Chuyển tenant** | Membership/role tenant cũ còn active | Reconcile scope từng tenant và quyền liên tenant |
| **Thay đổi tài nguyên** | Project chuyển owner nhưng ACL cũ không thay đổi | Lifecycle cho object ACL, kiểm tra owner/authorization revision |

Ví dụ Alice chuyển từ Finance sang Support. Một yêu cầu an toàn không phải “thêm `support-agent`” mà là **“quyền hiệu lực được kỳ vọng sau chuyển đổi là gì?”**. Sau khi đổi, hệ thống nên đối chiếu quyền hiện hành với **tập quyền mục tiêu** được phê duyệt cho vị trí mới; quyền ngoại lệ phải có căn cứ, scope và hạn riêng.

### Cẩn thận với quyền chia sẻ hợp lệ

Không được tự động xóa mọi ACL cũ chỉ vì user đổi bộ phận. Alice có thể vẫn có nhiệm vụ liên phòng ban được phê duyệt. Vì vậy hệ thống nên tạo danh sách **quyền ứng viên cần review**, kèm owner và bằng chứng, thay vì tự suy đoán mọi quyền khác vị trí là vi phạm.

## 5. RBAC, ABAC và tenant trong kiểm soát privilege creep

### 5.1. RBAC: role phù hợp với chức năng, không cộng mãi

Role nên được định nghĩa theo **nhiệm vụ** và **scope**, tránh một role “super-user” dùng cho mọi tình huống. Danh mục role có owner, mô tả permission, quy tắc cấp quyền và phiên bản. Khi đổi chức năng:

- Tìm role nào được cấp trực tiếp và gián tiếp qua group.
- So với baseline của vị trí mới và các ngoại lệ có phê duyệt.
- Gỡ assignment không còn cần, không xóa định nghĩa role đang được sử dụng bởi người khác.
- Kiểm tra khả năng có **role khác** cấp cùng permission.

**Separation of duties (SoD):** có những vai trò không nên cùng tồn tại, như người tạo khoản thanh toán và người tự phê duyệt khoản đó. Một chính sách có thể kiểm tra SoD lúc cấp role và lúc thực hiện action, chứ không chỉ ở UI.

### 5.2. ABAC: phạm vi và điều kiện thay vì grant vĩnh viễn

ABAC có thể giới hạn quyền theo:

- **Nhiệm vụ/mục đích:** chỉ cho phép hỗ trợ tenant B với ticket đã duyệt.
- **Thời gian:** quyền xuất dữ liệu hết hạn khi ca trực kết thúc.
- **Tài nguyên:** quyền chỉ áp dụng tài liệu thuộc dự án P1 hoặc nhãn không nhạy cảm.
- **Mối quan hệ:** user chỉ được đọc đối tượng do mình sở hữu hoặc được chia sẻ.
- **Trạng thái:** membership active, approval còn hiệu lực, thiết bị đạt yêu cầu.

ABAC không tự giải quyết privilege creep nếu điều kiện rất rộng hoặc thuộc tính/ticket không được làm mới. Một grant không thời hạn gắn `purpose=support` nhưng giá trị purpose do client tự khai vẫn là thiết kế dễ lạm dụng.

### 5.3. Quyền cấp đối tượng và tenant

Role `project-editor` ở project A-P1 không có nghĩa user được sửa project A-P2. Role `tenant-admin` ở tenant A không tự cho phép quản lý tenant B. Một bảng review phải chỉ ra ít nhất:

```text
principal_id | permission       | tenant | resource_scope | source         | expires_at
-------------+------------------+--------+----------------+----------------+-----------
alice        | document:update  | A      | project:A-P1   | role:editor    | ongoing
alice        | invoice:export   | A      | tenant:A       | direct:ticket7 | 2026-12-01
alice        | invoice:read     | B      | project:B-P2   | acl:share83    | 2026-12-15
```

Các giá trị chỉ minh họa. Review “Alice có quyền export” mà không biết **export của tenant nào** sẽ không phát hiện được scope quá rộng. Tương tự, việc hủy một role ở tenant A không được ảnh hưởng nhầm role hợp lệ ở tenant B.

## 6. Biện pháp ngăn tích lũy quyền ngay lúc cấp

### 6.1. Least privilege và thời hạn mặc định

Với mỗi yêu cầu cấp quyền, tối thiểu phải có:

1. **Subject** rõ ràng: user, nhóm hay workload đã được xác thực.
2. **Action/permission** cụ thể; tránh wildcard khi không cần.
3. **Resource/scope**: tenant, project, object hoặc field được phép.
4. **Lý do và owner**: nhiệm vụ hoặc ticket được phê duyệt.
5. **Thời hạn hoặc điều kiện kết thúc**; quyền vĩnh viễn là quyết định có chủ đích, cần review định kỳ.
6. **Người phê duyệt độc lập** khi quyền có rủi ro cao, cùng ràng buộc SoD.

Ví dụ yêu cầu “Cho Alice xuất dữ liệu tenant B để hỗ trợ điều tra” nên trở thành “Cấp `invoice:export` cho Alice đối với tenant B, giới hạn ticket T-73, hết hạn sau ca hỗ trợ, lưu audit và cần approval của owner tenant B”, thay vì cấp `billing-admin` toàn tổ chức không thời hạn.

### 6.2. Just-in-time (JIT) và just-enough access (JEA)

**JIT:** cấp quyền khi cần, sau khi xác minh điều kiện, tự hết hiệu lực khi hết hạn; hạn chế thời gian người dùng giữ quyền cao.

**JEA:** cấp đúng permission và scope đủ cho nhiệm vụ, không tự cấp trọn role admin. Ví dụ hỗ trợ chỉ được `invoice:read` trên một ticket, không được `invoice:delete` hoặc `users:manage`.

Các quyền tạm thời cần có **cơ chế hết hạn ở điểm ra quyết định**, không chỉ một lịch chạy script cuối ngày. Nếu background cleanup đến trễ mà policy vẫn coi grant là active, quyền tiếp tục tồn tại quá hạn.

### 6.3. Break-glass có kiểm soát

Quyền khẩn cấp có thể cần thiết nhưng phải có:

- Căn cứ sự cố, actor và phê duyệt/kiểm soát tương ứng với mức rủi ro.
- Phạm vi, thời hạn rất rõ; step-up auth nếu chính sách yêu cầu.
- Audit hành động đã dùng, cảnh báo cho người chịu trách nhiệm.
- Hậu kiểm và **tự thu hồi**; không để “emergency role” biến thành role thường trực.

Không nên để người yêu cầu vừa tự phê duyệt quyền khẩn cấp và tự xóa audit về hoạt động của mình.

## 7. Phát hiện privilege creep bằng inventory và access review

Một quy trình rà soát hữu ích thường gồm:

```mermaid
flowchart TD
    A[Thu thập grants từ IAM, group, role, ACL và tenant] --> B[Tính effective access theo policy]
    B --> C[Đối chiếu nhiệm vụ / baseline / owner hiện tại]
    C --> D{Grant còn cần và có căn cứ?}
    D -- Có --> E[Xác nhận, ghi thời hạn review kế tiếp]
    D -- Chưa rõ --> F[Gửi owner xét duyệt]
    D -- Không --> G[Tạo kế hoạch thu hồi]
    F --> D
    G --> H[Thực thi thu hồi và invalidation]
    H --> I[Kiểm thử access thực tế sau thu hồi]
    I --> J[Audit và đối soát kết quả]
```

### Inventory cần chứa gì?

| Trường | Tác dụng |
| --- | --- |
| `principal_kind / issuer / id` | Phân biệt người dùng với service và nguồn identity |
| `permission / role_id / group_id` | Xác định quyền và đường kế thừa |
| `tenant_id / resource_scope` | Xác định giới hạn tổ chức/đối tượng |
| `grant_id / source_type / source_ref` | Truy được grant trực tiếp, nhóm, role hoặc ACL gốc |
| `granted_by / approved_by / reason_ref` | Xác định trách nhiệm và căn cứ |
| `created_at / expires_at / last_reviewed_at` | Xác định tuổi grant và thời hạn |
| `last_observed_use_at` | Hỗ trợ review quyền ít được dùng, không phải bằng chứng duy nhất |
| `policy_version / revision` | Liên kết quyết định hiệu lực và thay đổi |
| `review_owner / review_decision` | Biết ai xác nhận cần giữ hoặc thu hồi |

**“Chưa dùng trong 90 ngày” không tự chứng minh grant vô dụng.** Có quyền dành cho khôi phục sự cố hiếm gặp hoặc tuân thủ. Tương tự, quyền được dùng nhiều lần cũng không chứng minh là hợp lệ. Dữ liệu sử dụng chỉ là **tín hiệu để xét duyệt**, cần kết hợp nhu cầu nghiệp vụ, owner và độ nhạy cảm.

### Truy vấn SQL tìm ứng viên cần rà soát

Ví dụ sau **giả định schema minh họa** gồm `access_grants` (quyền trực tiếp), `tenant_memberships` và các cột tương ứng. Nó chỉ tìm **ứng viên**, không tự thu hồi và không bao quát group/ACL/role hierarchy.

```sql
SELECT
    g.id AS grant_id,
    g.principal_id,
    g.permission,
    g.tenant_id,
    g.resource_scope,
    g.expires_at,
    m.status AS membership_status
FROM access_grants AS g
LEFT JOIN tenant_memberships AS m
    ON m.user_id = g.principal_id
   AND m.tenant_id = g.tenant_id
WHERE g.revoked_at IS NULL
  AND (
      (g.expires_at IS NOT NULL AND g.expires_at <= CURRENT_TIMESTAMP)
      OR m.user_id IS NULL
      OR m.status <> 'active'
  );
```

Kết quả như “grant chưa revoked nhưng hết hạn” hoặc “user không còn membership active trong tenant” là lý do **đối soát**, không nhất thiết là lỗi exploitable: policy có thể đã kiểm tra `expires_at` và chặn quyền ngay. Hệ thống cũng có thể có service principal không dùng bảng `tenant_memberships` — phải **lọc đúng loại principal** khi áp dụng truy vấn thực tế.

Để phát hiện đầy đủ hơn, cần mở rộng báo cáo sang group membership, role inheritance, object ACL, các quyền có điều kiện và workload identities. Việc trộn tất cả vào một phép `COUNT(*)` dễ làm mất thông tin về **scope, mức nhạy cảm và điều kiện quyền**.

### Access certification / recertification

Một đợt xác nhận quyền định kỳ nên cung cấp cho reviewer:

- User/service đang được phép làm gì, ở tài nguyên/tenant nào.
- Quyền được cấp từ nguồn nào, vào thời điểm nào, vì lý do gì.
- Có xung đột SoD, quyền nhạy cảm hoặc mục đích đã hết hạn không.
- Review quyết định **retain**, **reduce**, **revoke** hay **escalate for clarification**, kèm căn cứ.
- Bằng chứng **đã thực hiện** quyết định, không chỉ trạng thái “owner đã xem”.

Lịch review có thể ưu tiên quyền nhạy cảm và scope rộng hơn; quyền admin toàn tenant thường cần chu kỳ và approval chặt hơn quyền đọc một tài liệu. Chỉ dùng review định kỳ mà bỏ sự kiện mover/leaver sẽ để lại khoảng thời gian rủi ro đáng kể.

## 8. Thu hồi đúng grant và bảo đảm quyền thực sự hết hiệu lực

Một yêu cầu “gỡ quyền export của Alice” có thể rất dễ làm sai:

- Xóa role `billing-auditor`, nhưng Alice vẫn nhận `invoice:export` qua nhóm `finance-legacy`.
- Xóa grant trong tenant A, nhưng ACL hoặc membership tenant B vẫn còn.
- Thu hồi role đã commit, nhưng JWT mang claim cũ hoặc cache quyết định vẫn `ALLOW`.
- Hủy user session nhưng workload đang chạy job export với quyền service riêng vẫn tiếp tục.

Vì vậy **revoke one grant ≠ revoke all effective permissions**. Phải xác định mục tiêu cụ thể:

1. **Thu hồi assignment/grant nào?** Có ID, source và scope.
2. **Những đường khác còn cấp cùng permission không?** Role, group, direct grant, ACL, delegation.
3. **Khi nào quyền mới phải có hiệu lực?** Ngay request kế tiếp hay trong SLA cụ thể?
4. **Các cache/session/token/worker nào cần invalidation hoặc đánh giá lại?**
5. **Làm sao chứng minh kết quả?** Audit commit, revision và negative test sau thu hồi.

### Trình tự thu hồi có thể kiểm chứng

```mermaid
sequenceDiagram
    autonumber
    actor O as Access owner
    participant IAM as IAM / Role Service
    participant DB as Grant database
    participant EV as Audit outbox
    participant PEP as API / Policy Enforcement
    O->>IAM: Yêu cầu revoke grant cụ thể
    IAM->>IAM: Xác thực actor, phê duyệt, tenant và policy
    IAM->>DB: Transaction: revoke + tăng revision
    IAM->>EV: Lưu sự kiện thu hồi cùng transaction
    DB-->>IAM: Commit
    IAM-->>O: Kết quả đã commit
    EV-->>PEP: Revision / invalidation event
    PEP->>PEP: Request mới kiểm quyền theo dữ liệu hiện hành
    PEP-->>O: Bằng chứng DENY theo policy mới
```

Outbox giúp thay đổi grant và ý định gửi event được commit cùng nhau; nó **không tự bảo đảm** mọi consumer đã nhận event tức thì. Nếu revocation cần có hiệu lực gần như ngay lập tức, PEP phải lấy revision/quyền từ nguồn đủ mới hoặc có cơ chế đồng bộ phù hợp, không chỉ trông vào queue bất đồng bộ.

### Audit cần phân biệt hành động và kết quả

Nên phân biệt:

- `authorization.decision`: ai được phép yêu cầu thu hồi quyền?
- `role_assignment.revoked` hoặc `access_grant.revoked`: grant nào **đã thực sự** bị thu hồi sau commit?
- `access_invalidation.requested/completed/failed`: cache hoặc phiên được làm mới ra sao?
- `access_review.decision`: reviewer yêu cầu giữ/gỡ quyền nào, vì sao?

Một sự kiện audit ví dụ:

```json
{
  "event_type": "access_grant.revoked",
  "event_id": "evt-541",
  "actor": { "kind": "user", "id": "security-reviewer-1" },
  "target_principal": { "kind": "user", "id": "alice" },
  "grant_id": "grant-204",
  "permission": "invoice:export",
  "tenant_id": "tenant-a",
  "resource_scope": "tenant:tenant-a",
  "reason_code": "ACCESS_REVIEW_NOT_NEEDED",
  "review_ref": "review-q4-17",
  "policy_version": "iam-v8",
  "outcome": "COMMITTED"
}
```

Không ghi raw access token, refresh token, cookie, password hoặc thông tin cá nhân vượt mức cần thiết. Audit cần được bảo vệ khỏi chỉnh sửa/xóa bởi người đang được rà soát hoặc người thực hiện cấp quyền.

## 9. Ngăn privilege creep tại điểm thực thi quyền ở server

Các biện pháp quản lý grant không thay thế **authorization check trên mỗi đường truy cập**. Đặc biệt, nếu một grant đã hết hạn nhưng còn trong DB, server phải **không coi grant đó là active**.

Ví dụ TypeScript sau mô tả policy kiểm tra quyền đọc hóa đơn. `VerifiedContext` được tạo sau xác thực; `grants` là các permission đã được giải quyết từ role/group/direct/ACL bằng nguồn có thẩm quyền và revision đủ mới. Đây là **pseudocode về quyết định**, không phải implementation IAM hoàn chỉnh.

```typescript
type VerifiedContext = {
  subjectId: string;
  tenantId: string;      // Đã xác minh membership và scope
  authenticated: boolean;
  sessionActive: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
};

type ResolvedGrant = {
  principalId: string;
  permission: "invoice:read:any" | "invoice:read:own";
  tenantId: string;
  resourceId: string | null; // null = permission theo phạm vi tenant
  activeFromMs: number;
  expiresAtMs: number | null;
  revokedAtMs: number | null;
};

function canReadInvoice(
  ctx: VerifiedContext,
  invoice: Invoice,
  resolvedGrants: readonly ResolvedGrant[],
  nowMs: number
): "ALLOW" | "DENY" {
  if (!ctx.authenticated || !ctx.sessionActive) return "DENY";
  if (ctx.tenantId !== invoice.tenantId) return "DENY";

  const allowed = resolvedGrants.some(g => {
    if (g.principalId !== ctx.subjectId) return false;
    if (g.tenantId !== invoice.tenantId) return false;
    if (g.resourceId !== null && g.resourceId !== invoice.id) {
      return false;
    }
    if (g.revokedAtMs !== null || g.activeFromMs > nowMs) return false;
    if (g.expiresAtMs !== null && nowMs >= g.expiresAtMs) return false;

    if (g.permission === "invoice:read:any") return true;
    return g.permission === "invoice:read:own" &&
      invoice.ownerId === ctx.subjectId;
  });

  return allowed ? "ALLOW" : "DENY";
}
```

Điểm cần nhớ khi triển khai:

- `resolvedGrants` phải chứa các grant **có nguồn và scope đúng**, không lấy từ JSON/body/header tự khai.
- Quyền gán qua role hoặc group có thể bị thu hồi khi membership của role/group đổi; khi đó danh sách resolved grants phải được cập nhật hoặc loại bỏ bằng revision/invalidation.
- Những ràng buộc ABAC khác như nhãn tài nguyên, trạng thái owner, risk, explicit DENY hoặc delegation phải được **bổ sung vào chính sách thật**; đừng coi ví dụ ngắn này bao quát mọi trường hợp.
- Truy vấn dữ liệu và thao tác ghi phải ràng buộc tenant/đối tượng, tránh chỉ check ở UI hoặc gateway. Job, search, export và API nội bộ cũng cần thực thi cùng policy.
- Khi không thể xác minh membership/grant/revision bắt buộc, **không mặc định ALLOW** (*fail closed*).

### TTL và token không thay thế thu hồi

Nếu role bị gỡ lúc 10:00 nhưng access JWT chứa role cũ đến 10:15, hệ thống chỉ tin chữ ký/`exp` sẽ tiếp tục dùng quyền cũ trong khoảng đó. Nếu chính sách yêu cầu thu hồi nhanh, cần tham chiếu trạng thái quyền hiện hành, version/epoch, introspection hoặc cách khác phù hợp.

Với authorization decision cache, key phải phản ánh **subject, action, resource, tenant và toàn bộ context ảnh hưởng quyết định**, gồm policy/grant/ACL revision khi cần. TTL ngắn giảm cửa sổ tồn dư nhưng không bảo đảm thu hồi tức thời; kiểm thử phải đo theo SLA đã định.

## 10. Service account và workload cũng có privilege creep

Một service trước đây chỉ tạo dashboard, sau đó nhận quyền export để thực hiện migration tạm thời; migration kết thúc nhưng scope export vẫn tồn tại. Trong môi trường machine-to-machine, quyền đó có thể:

- Được sử dụng qua API token hoặc workload identity có tuổi thọ dài.
- Có phạm vi toàn tenant hoặc nhiều tenant do cấu hình tiện lợi.
- Được nhiều job/module dùng chung nên không ai rõ “ai còn cần” quyền.
- Được tái sử dụng trong pipeline CI/CD hoặc tài khoản service dùng chung, làm khó audit.

Biện pháp:

- **Workload identity riêng cho từng trách nhiệm**, không dùng một “super-service account” cho mọi job.
- Cấp permission theo API/action và scope resource; không mặc nhiên cho service đọc mọi dữ liệu chỉ vì là service nội bộ.
- Đặt owner, thời hạn cho quyền migration/temporary, quy trình thu hồi và kiểm thử request sau thu hồi.
- Tránh shared long-lived secrets; luân chuyển/thu hồi credential theo khả năng nền tảng.
- Khi service hành động **thay mặt user**, kiểm tra **caller service** và **effective subject** theo delegation hợp lệ để tránh *confused deputy*.

Không tự gỡ permission của một workload mà không đánh giá tác động vận hành; với quyền có độ nhạy cao, có thể giảm scope hoặc chia workload trước, sau đó mới thu hồi grant cũ.

## 11. Ma trận kiểm thử phát hiện và ngăn privilege creep

Chuẩn bị hai tenant A/B, Alice chuyển Finance → Support, Bob còn trong Finance, một project có tài liệu riêng, `report-worker` và hệ thống có role/group/direct grant.

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Alice đổi bộ phận, role Finance không còn được phê duyệt | Grant cũ được phát hiện/thu hồi; API Finance từ chối theo policy sau thời điểm hiệu lực |
| Alice vẫn thuộc nhóm `finance-legacy` | Review phát hiện **đường quyền gián tiếp**, không kết luận đã thu hồi chỉ vì xóa role trực tiếp |
| Alice có `invoice:export` direct grant từ ticket cũ | Grant quá hạn hoặc không còn căn cứ bị từ chối; không dùng token cũ để vượt |
| Alice có ACL trên `DOC-9` sau khi rời dự án | Owner review xác nhận/thu hồi ACL; không giả định role removal tự gỡ ACL |
| Alice có role tenant A, thử dùng cho tenant B | DENY nếu không có quyền hợp lệ trong B |
| Bob có hai nguồn cấp `invoice:read` | Thu hồi một nguồn không được ghi sai là đã mất mọi effective permission |
| Cấp grant tạm thời có `expires_at` | ALLOW khi hợp lệ, DENY ngay khi hết hạn theo policy, kể cả job cleanup chưa chạy |
| Reviewer từ chối grant | Hành động không được cấp; audit ghi quyết định và lý do phù hợp |
| Alice tự phê duyệt quyền admin nếu SoD cấm | DENY; không sinh role assignment |
| Break-glass hết hạn hoặc thiếu lý do bắt buộc | Không được sử dụng, có audit và cảnh báo phù hợp |
| `report-worker` tiếp tục dùng scope migration cũ | Bị phát hiện; sau thu hồi không thể export ngoài phạm vi |
| Grant bị revoke nhưng cached decision vẫn `ALLOW` | Test phát hiện stale cache; deny theo thời gian/SLA đã xác định |
| Access JWT còn hạn sau role removal | Quyền hiện hành được thực thi theo thiết kế revocation; không nhầm authn với authz |
| IAM/PDP mất kết nối, không xác minh được grant | Fail closed, không cấp quyền từ suy đoán |
| Hai request revoke cùng grant | Kết quả idempotent; không ghi hai sự kiện `revoked` cho một thay đổi |
| Job export tạo trước khi Alice rời tenant | Worker kiểm tra policy theo thời điểm và scope đã quy định, không dùng payload làm quyền |
| Đánh giá quyền theo group có circular/nested membership | Không vô tình cấp quyền ngoài quy tắc, có xử lý vòng hoặc cấu hình lỗi |
| User không thuộc tenant nhưng còn direct grant | Scope và membership được kiểm tra; không vượt tenant |

### Ví dụ kiểm thử tích hợp (pseudocode)

```typescript
describe("privilege creep after job change", () => {
  it("không duy trì Finance export sau khi Alice chuyển bộ phận", async () => {
    const fx = await seedUsersRolesTenants();

    // Khi còn Finance: baseline dương cho permission có hiệu lực.
    expect(await fx.canExport("alice", "tenant-a")).toBe(true);

    await fx.moveUserToDepartment("alice", "support");
    await fx.reconcileAndRevokeUnneededAccess("alice");
    await fx.awaitAuthorizationRevisionVisible("alice");

    // Kiểm tra hành vi thực tế; không chỉ kiểm tra danh sách role.
    expect(await fx.canExport("alice", "tenant-a")).toBe(false);
    expect(await fx.roleAssignments("alice")).not
      .toContainEqual({ role: "billing-auditor", tenant: "tenant-a" });

    // Nếu permission còn từ group/ACL, bài test phải phát hiện.
    expect(await fx.effectivePermissionSources(
      "alice", "invoice:export", "tenant-a"
    )).toEqual([]);
  });
});
```

Đây là mã mô tả **test harness giả định**. Hàm reconcile chỉ được thu hồi các quyền đã được xác định là không còn cần theo policy/owner review, không nên tự suy rằng mọi quyền Finance đều phải xóa trong mọi doanh nghiệp. Test cần kiểm tra thêm 403/404 theo contract, dữ liệu không bị đọc hoặc export, không có job/file được tạo trái phép và audit phản ánh thay đổi đã commit.

## 12. Lộ trình khắc phục có thể thực hiện

Một tổ chức đang có nhiều quyền tồn dư có thể triển khai theo các bước:

1. **Lập inventory:** thu thập nguồn role, group, direct grant, tenant/project membership, ACL, service identity và đường delegation.
2. **Xác định quyền hiệu lực:** tính policy trên đúng tenant/resource/action; chỉ rõ nguồn grant và các điều kiện deny.
3. **Ưu tiên rủi ro:** quyền admin, export hàng loạt, truy cập dữ liệu nhạy cảm/cross-tenant, credential dài hạn và các xung đột SoD.
4. **Đối chiếu owner và nhiệm vụ hiện tại:** dùng sự kiện HR/workflow cùng access certification; ghi lý do giữ/thu hồi.
5. **Thu hồi có kiểm soát:** xác thực actor có quyền revoke, commit thay đổi và audit, xử lý cache/session/token theo SLA.
6. **Kiểm thử effective access:** thử cả ALLOW hợp lệ và DENY sau thu hồi, gồm API, repository, job, export và dữ liệu tenant.
7. **Tự động hóa vòng đời:** review khi mover/leaver, expiration mặc định cho ngoại lệ, nhắc owner, phát hiện grant thiếu approval và giám sát quyền tồn dư.

Các số liệu hữu ích có thể là **grant thiếu owner**, **grant quá hạn chưa cleanup**, **quyền nhạy cảm không có approval hiện hành**, **thời gian từ thay đổi nhân sự đến thu hồi**, **quyền cao có phạm vi rộng** và **độ trễ effective revocation**. Đừng dùng duy nhất “tổng số role” làm KPI an toàn: giảm role không nhất thiết giảm effective privilege.

## 13. Bài tập vận dụng

Một hệ thống SaaS có ba tenant. Minh đã chuyển từ nhóm Billing sang Support nhưng vẫn được gán `billing-admin` ở tenant A. Lan là người kiểm toán tenant A, có `invoice:export` từ nhóm `audit-team`. Một tài khoản `migration-worker` có quyền `document:read:any` trên tenant A/B phục vụ migration đã kết thúc. Minh còn được chia sẻ trực tiếp tài liệu `DOC-42`; token của Minh sống 20 phút và quyết định phân quyền có cache TTL 5 phút.

Hãy giải quyết:

1. Lập **inventory** cho Minh, Lan và `migration-worker`, nêu rõ nguồn, scope, expiry, owner, lý do và người phê duyệt từng permission.
2. Đánh dấu grant nào **cần rà soát** và vì sao; phân biệt quyền không còn cần với quyền vẫn có mục đích hợp lệ.
3. Thiết kế quy tắc **joiner–mover–leaver** để lần chuyển bộ phận sau không chỉ thêm role mới.
4. Nếu gỡ `billing-admin` khỏi Minh, giải thích vì sao không thể khẳng định Minh đã mất mọi quyền trên `DOC-42`.
5. Mô tả cách thu hồi scope migration của workload mà không làm hỏng các job còn đang chạy; cần kiểm tra những điểm thực thi nào?
6. Viết ít nhất **tám negative test** cho gỡ role, quyền từ group, direct ACL, tenant A/B, token cũ, cache stale, export và job bất đồng bộ.
7. Nêu các audit event chứng minh việc review, phê duyệt, commit revocation, invalidation và kết quả thử quyền sau thu hồi.

**Tự kiểm tra:** một phương án tốt không chỉ “xóa bớt role”, mà giải thích được **effective access**, mọi **nguồn cấp**, **phạm vi theo tenant/đối tượng**, **quy trình nghiệp vụ**, **hiệu lực thời gian** và bằng chứng kiểm thử sau thu hồi.

## Ghi nhớ

**Privilege creep** xuất hiện khi quyền được tích lũy hoặc giữ lại mà không còn tương xứng với nhu cầu hiện tại. Phòng tránh không thể chỉ trông vào việc ẩn chức năng trên UI, cấp role mới hoặc một đợt rà soát thủ công. Cần phối hợp **least privilege, role/scope rõ ràng, ABAC và quyền cấp đối tượng, lifecycle joiner–mover–leaver, thời hạn/JIT, access review, audit và thu hồi có kiểm chứng**. Dù quản lý quyền tốt đến đâu, mọi API, service, worker và truy vấn dữ liệu vẫn phải **kiểm tra subject–action–resource–context ở server** để ngăn một quyền cũ hoặc sai phạm vi biến thành truy cập trái phép.
