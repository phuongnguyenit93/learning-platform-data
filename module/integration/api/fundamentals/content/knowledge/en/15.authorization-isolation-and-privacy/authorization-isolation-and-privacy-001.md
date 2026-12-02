# Thiết kế quyền theo vai trò, scope và ngữ cảnh truy cập

Một access token hợp lệ không đồng nghĩa người gọi được xem mọi đơn hàng. Một nhân viên có vai trò `sales-manager` không nhất thiết được sửa đơn của tất cả tổ chức. Và một ứng dụng đã được cấp scope `orders:read` có thể chỉ được đọc **một tập tài nguyên cụ thể** trong phạm vi đã ký kết.

Trong API tích hợp, quyết định cho phép truy cập thường phụ thuộc **đồng thời** vào nhiều yếu tố: chủ thể, ứng dụng, thao tác, tài nguyên, tenant, quan hệ sở hữu, trạng thái nghiệp vụ, thời điểm và nguồn ngữ cảnh đáng tin cậy. Nếu thiết kế chỉ dừng ở câu hỏi “token có đúng role hay scope không?”, hệ thống dễ mắc lỗi **truy cập chéo tenant**, **vượt quyền trên đối tượng** và **rò rỉ dữ liệu** qua danh sách, thống kê hoặc cache.

Bài học **“Thiết kế quyền theo vai trò, scope và ngữ cảnh truy cập”** thuộc chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** trong module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là xem phân quyền như **một phần của hợp đồng giao tiếp API**, bên cạnh HTTP method, tài nguyên, status code, schema lỗi, hiệu năng và độ tin cậy.

Tình huống xuyên suốt: tổ chức `org_a` dùng Sales Portal để quản lý đơn hàng. Nhân viên `usr_17` có thể xem và xác nhận một số đơn; `usr_28` là kế toán, chỉ được xem dữ liệu liên quan đến thanh toán; dịch vụ `partner-erp` được phép đồng bộ dữ liệu do hợp đồng B2B cho phép. Dữ liệu của `org_b` phải được cô lập với `org_a`.

Sau bài này, bạn sẽ biết cách:

1. Phân biệt vai trò (RBAC), scope của token, thuộc tính/ngữ cảnh (ABAC) và quan hệ với tài nguyên (ReBAC).
2. Xây dựng một quyết định quyền từ **chủ thể + hành động + tài nguyên + ngữ cảnh**, thay vì chỉ kiểm tra một chuỗi quyền.
3. Thiết kế điểm kiểm tra quyền tại gateway, service và tầng truy cập dữ liệu.
4. Áp dụng quyền nhất quán cho đọc một đối tượng, danh sách, tìm kiếm, export và thao tác ghi.
5. Tránh rò dữ liệu qua body, header, error, cache, log hoặc số lượng bản ghi.
6. Công bố, kiểm thử và thay đổi chính sách phân quyền mà không làm vỡ tích hợp.

## 1. Một quyết định quyền cần trả lời nhiều câu hỏi

Giả sử có request:

~~~http
PATCH /v1/organizations/org_a/orders/ord_517 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote": "Giao trước 17 giờ"
}
~~~

Orders API cần phân tích ít nhất:

| Thành phần | Câu hỏi |
| --- | --- |
| **Subject/principal** | Người dùng hay dịch vụ nào đã được xác thực? |
| **Client** | Ứng dụng nào đang thực hiện lời gọi? |
| **Action** | Cần quyền đọc, cập nhật ghi chú hay thay đổi trạng thái? |
| **Resource** | Đơn `ord_517` thuộc ai và có các thuộc tính gì? |
| **Tenant** | Caller có hoạt động hợp lệ trong `org_a` không? |
| **Relationship** | Caller có phụ trách đơn hoặc thuộc nhóm được phép không? |
| **State** | Đơn còn ở trạng thái cho sửa ghi chú không? |
| **Context** | Có hạn chế về thời gian, phiên xác thực, mức bảo đảm, nguồn truy cập hoặc quy trình phê duyệt không? |
| **Effect** | Nếu được phép, response được phép chứa những field nào? |

Chỉ kiểm tra `scope=orders:write` là chưa đủ. Scope thường cho biết **phạm vi quyền đã được cấp cho token/client**, còn quyền thực tế đối với một đơn phụ thuộc vào tài nguyên và chính sách ở resource server.

### Tư duy theo bộ bốn

Một cách mô hình hóa đơn giản:

~~~text
Decision = authorize(subject, action, resource, context)
~~~

Ví dụ:

~~~text
subject  = user usr_17, tenant org_a, client sales-portal
action   = order.update_delivery_note
resource = ord_517, ownerTenant org_a, assignedTeam sales-north
context  = activeMembership, freshPolicy, orderStatus confirmed
result   = PERMIT hoặc DENY
~~~

Kết quả này là **quyết định phân quyền**, không phải HTTP response hoàn chỉnh. Sau khi đánh giá, API còn phải xử lý nghiệp vụ, ghi audit, quyết định status/header/body phù hợp và bảo vệ dữ liệu trả về.

## 2. Authentication, authorization, scope và role không giống nhau

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Authentication (xác thực)** | Chứng minh danh tính hoặc credential theo cơ chế đã chọn | JWT access token hợp lệ, mTLS workload |
| **Authorization (phân quyền)** | Quyết định chủ thể có được làm hành động trên tài nguyên không | `usr_17` được xem `ord_517` |
| **Role (vai trò)** | Nhóm quyền theo chức năng/trách nhiệm, thường trong một phạm vi | `sales-operator` của `org_a` |
| **Scope** | Phạm vi được cấp cho một token/client theo hợp đồng OAuth/API | `orders:read` |
| **Relationship** | Quan hệ giữa subject và resource | Người xử lý đơn, người sở hữu hồ sơ |
| **Context** | Điều kiện cụ thể khi request được đánh giá | Tenant đang chọn, trạng thái đơn, thời điểm |
| **Privacy rule** | Giới hạn mục đích, trường dữ liệu và việc sử dụng thông tin | Kế toán chỉ thấy dữ liệu cần thiết |

**Xác thực là điều kiện quan trọng nhưng không bảo đảm phân quyền.** Token của `usr_17` có thể hoàn toàn hợp lệ, song truy cập `ord_901` thuộc `org_b` vẫn phải bị từ chối.

Tương tự, role của một người trong `org_a` không nhất thiết áp dụng trong `org_b`. Một chuỗi `admin` không kèm phạm vi có thể gây hiểu nhầm: đây là quản trị toàn hệ thống, quản trị một tổ chức hay quản trị một nhóm?

## 3. RBAC: quyền dựa trên vai trò

**Role-Based Access Control (RBAC)** nhóm các permission theo vai trò, sau đó gắn vai trò cho chủ thể trong phạm vi tương ứng.

~~~mermaid
flowchart LR
    U["User usr_17"] --> M["Membership trong org_a"]
    M --> R["Role sales-operator"]
    R --> P1["orders.read"]
    R --> P2["orders.update_delivery_note"]
    R --> P3["orders.request_confirmation"]
~~~

Thay vì cấp từng permission cho hàng nghìn nhân viên, hệ thống định nghĩa:

| Role minh họa | Quyền điển hình |
| --- | --- |
| `sales-viewer` | Đọc đơn được phép xem |
| `sales-operator` | Đọc đơn, chỉnh ghi chú thuộc phạm vi phụ trách |
| `sales-manager` | Đọc đơn của đội, phân công nhân viên, duyệt thao tác theo hạn mức |
| `finance-viewer` | Xem dữ liệu tài chính được cho phép |
| `tenant-admin` | Quản lý thành viên và một số cấu hình của **tenant đó** |

Bảng chỉ là **role-to-permission mapping** khởi đầu. “Có permission” không chứng minh mọi tài nguyên cùng loại đều được phép: cần tiếp tục kiểm tra tổ chức, nhóm phụ trách, trạng thái và quan hệ với đối tượng.

### Vai trò phải có phạm vi

Đừng chỉ lưu:

~~~json
{"userId":"usr_17","roles":["admin"]}
~~~

nếu hệ thống đa tenant. Một mô hình rõ hơn:

~~~json
{
  "userId": "usr_17",
  "memberships": [
    {
      "organizationId": "org_a",
      "roles": ["sales-operator"]
    }
  ]
}
~~~

Ngay cả khi membership được lưu trong token, Orders API vẫn phải xác minh token và áp các quy tắc về hiệu lực, thu hồi, thời gian sống và dữ liệu hiện tại. Membership trong body do client tự gửi **không thể làm nguồn cấp quyền**.

### Ưu điểm và giới hạn RBAC

**Ưu điểm:** dễ giải thích vai trò nghiệp vụ, hỗ trợ cấp phát/thu hồi theo nhóm, thuận tiện cho quản trị và kiểm toán.

**Giới hạn:** nếu chỉ dùng RBAC, hệ thống dễ sinh hàng trăm role như `sales-team-north-only-orders-under-50m` hoặc trao quyền quá rộng vì role chưa biểu đạt điều kiện theo tài nguyên.

Do đó RBAC thường là **một lớp đầu vào cho policy**, không phải toàn bộ quyết định.

## 4. Scope: quyền được cấp cho token hoặc client

Trong OAuth 2.0, scope là cách mô tả phạm vi truy cập được cấp theo hệ thống cấp quyền. Ví dụ:

~~~text
orders:read
orders:write
orders:confirm
inventory:reserve
reports:export
~~~

Những tên trên là **quy ước của API minh họa**, không phải tập scope chuẩn bắt buộc của OAuth.

Ví dụ access token dành cho Orders API có thể chứa thông tin:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "usr_17",
  "aud": "orders-api",
  "client_id": "sales-portal",
  "scope": "orders:read orders:confirm",
  "tenant_id": "org_a",
  "exp": 1796000000
}
~~~

Đây chỉ là **payload minh họa**; access token không nhất thiết là JWT, các claim thực tế phụ thuộc issuer/profile và không được tin chỉ vì đã decode.

### Scope giới hạn, không tự trao mọi quyền nghiệp vụ

Hãy hình dung một chính sách giao nhau:

~~~text
Allowed operation ⊆
    token scopes
    ∩ policy của ứng dụng/client
    ∩ permission của chủ thể trong tenant
    ∩ quyền trên tài nguyên cụ thể
    ∩ điều kiện ngữ cảnh
~~~

Ký hiệu tập hợp trên chỉ để giải thích. Các policy có thể phức tạp hơn một phép giao tập đơn giản, đặc biệt khi có deny rule, delegation, trạng thái, quan hệ hoặc nghĩa vụ kiểm tra bổ sung.

Ví dụ token có `orders:read` nhưng đơn thuộc tenant khác: **DENY**. User có role `sales-manager` nhưng token được cấp chỉ `orders:read`: không được dùng role để vượt scope đã cấp cho token.

### Scope, role và action phải được ánh xạ rõ

| Request | Scope cần có theo ví dụ | Permission/ngữ cảnh bổ sung |
| --- | --- | --- |
| `GET /orders/{id}` | `orders:read` | Được xem ID này trong tenant |
| `PATCH /orders/{id}` sửa ghi chú | `orders:write` | Được sửa trường và trạng thái phù hợp |
| `POST /orders/{id}/confirmations` | `orders:confirm` | Quyền duyệt, trạng thái và hạn mức |
| `POST /reports/export-jobs` | `reports:export` | Phạm vi dữ liệu và loại dữ liệu được xuất |
| `POST /inventory-reservations` | `inventory:reserve` | Workload/user delegation hợp lệ và kho được phép |

**Client credentials token** trong luồng máy–máy có thể đại diện cho application/workload thay vì người dùng. Không được yêu cầu mọi token đều có end-user role; hãy xác định operation chấp nhận **delegated**, **application-only**, hay cả hai.

## 5. ABAC: quyền dựa trên thuộc tính và ngữ cảnh

**Attribute-Based Access Control (ABAC)** đánh giá thuộc tính của chủ thể, tài nguyên, hành động và môi trường.

Ví dụ:

~~~text
PERMIT update_delivery_note IF
  principal.active == true
  AND principal.tenantId == order.tenantId
  AND principal.permissions contains "orders.update_delivery_note"
  AND order.status in ["draft", "confirmed"]
  AND order.assignedTeam in principal.allowedTeams
~~~

Đây là mã giả chính sách, không phải cú pháp của một framework.

Các thuộc tính thường gặp:

| Nguồn | Thuộc tính có thể dùng | Nơi xác thực |
| --- | --- | --- |
| Subject | ID, membership, role, trạng thái nhân viên | Identity/membership service có thẩm quyền |
| Client | Client ID, loại ứng dụng, grant | Issuer hoặc cấu hình client đáng tin |
| Resource | Tenant, owner, assigned team, độ nhạy, trạng thái | Database hoặc service sở hữu tài nguyên |
| Action | Read, update, approve, export | Định nghĩa operation tại resource server |
| Environment | Thời gian, mức đảm bảo đăng nhập, phiên truy cập | Thành phần đáng tin theo thiết kế |
| Workflow | Trạng thái phê duyệt, hạn mức, separation of duties | Hệ thống nghiệp vụ/policy engine |

### Ngữ cảnh phải có nguồn tin cậy

Nếu policy yêu cầu `principal.allowedTeams`, giá trị phải đến từ nguồn đã xác minh. Không tin:

~~~http
X-Allowed-Teams: sales-north,sales-all
~~~

chỉ vì client gửi header đó. Tương tự, `order.tenantId` phải được lấy từ dữ liệu tài nguyên thực, không chỉ lấy `organizationId` trong path mà chưa kiểm tra mối liên hệ.

ABAC mạnh khi cần các điều kiện linh hoạt, nhưng **khó kiểm thử và audit** nếu có quá nhiều thuộc tính, nguồn dữ liệu không rõ hoặc chính sách được phân tán khắp mã nguồn.

## 6. ReBAC và quyền theo quan hệ với đối tượng

**Relationship-Based Access Control (ReBAC)** diễn đạt quyền thông qua quan hệ giữa chủ thể và tài nguyên:

~~~text
usr_17 --member_of--> org_a
usr_17 --assigned_to--> ord_517
team_sales_north --manages--> ord_517
org_a --owns--> ord_517
~~~

Ví dụ người có role `sales-operator` được sửa ghi chú đơn khi **được phân công xử lý đơn đó**. Nếu chỉ kiểm tra role, nhân viên có thể sửa đơn của nhóm khác trong cùng tenant.

Một quy tắc minh họa:

~~~text
CanEditDeliveryNote(user, order) =
    ActiveMember(user, order.tenantId)
    AND HasPermission(user, "orders.update_delivery_note")
    AND (
        AssignedTo(user, order)
        OR ManagesTeam(user, order.assignedTeam)
    )
    AND order.status in {"draft", "confirmed"}
~~~

Quan hệ có thể được lưu trong DB nghiệp vụ, authorization graph hoặc một service chuyên trách. Điều cần bảo đảm là **quan hệ thực sự thuộc nguồn dữ liệu đáng tin và được kiểm tra tại thời điểm thích hợp**.

### Vai trò khác quan hệ

- Vai trò: người dùng là `sales-operator` trong `org_a`.
- Quan hệ: người dùng được phân công cho **đơn `ord_517`**.
- Thuộc tính: đơn đang `confirmed` và chưa bị khóa.

Một request có thể cần **đủ cả ba**. ReBAC không tự thay thế RBAC hoặc ABAC; đây là những cách tổ chức thông tin quyền có thể kết hợp theo nhu cầu.

## 7. Viết chính sách theo thứ tự có thể giải thích

Một endpoint có thể đánh giá theo trình tự:

1. **Authenticate:** credential có hợp lệ không?
2. **Select principal:** đây là user-delegated hay workload/application-only?
3. **Validate token use:** issuer, audience, thời gian, scope/profile đã đúng chưa?
4. **Resolve context:** tenant, membership và nguồn dữ liệu chính sách nào đang áp dụng?
5. **Load resource safely:** tìm tài nguyên trong phạm vi được phép.
6. **Evaluate policy:** chủ thể có quyền cho action này trên resource này không?
7. **Enforce field/state rules:** trường nào được sửa, dữ liệu nào được trả?
8. **Execute & audit:** thực hiện thao tác với kiểm tra cạnh tranh cần thiết; ghi quyết định và kết quả.
9. **Respond safely:** dùng status, headers và body phù hợp, không rò dữ liệu.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Xác thực hợp lệ?"}
    B -->|"Không"| C["401 + challenge phù hợp"]
    B -->|"Có"| D{"Token được cấp cho API và operation?"}
    D -->|"Không"| E["403 hoặc lỗi theo hợp đồng"]
    D -->|"Có"| F["Tải resource trong phạm vi tenant"]
    F --> G{"Có quyền trên đối tượng?"}
    G -->|"Không"| H["403 hoặc 404 che giấu"]
    G -->|"Có"| I{"Trạng thái/field cho phép?"}
    I -->|"Không"| J["409 / 403 / 422 tùy nguyên nhân"]
    I -->|"Có"| K["Thực thi, audit, response"]
~~~

Lưu đồ là **một cách tổ chức khái niệm**. HTTP status cụ thể phụ thuộc chính sách và nguyên nhân thất bại: `403` có thể liên quan scope hoặc object permission; `409` là xung đột nghiệp vụ, không phải tên gọi khác của thiếu quyền. Hệ thống cần tránh cung cấp thông tin về sự tồn tại tài nguyên trước khi xét chính sách che giấu.

## 8. Deny by default và thứ tự ưu tiên của quy tắc

Một chính sách an toàn thường bắt đầu từ **DENY**, chỉ chuyển sang PERMIT khi điều kiện cho phép được chứng minh.

~~~text
DEFAULT = DENY

PERMIT IF
  principal is authenticated
  AND principal is active
  AND tenant membership is valid
  AND operation is allowed by token/client scope
  AND resource tenant matches authorized context
  AND resource-level policy permits
  AND state and field rules permit
~~~

Không nên dùng quy tắc “nếu không gặp lỗi thì cho phép”. Khi thông tin cần thiết **không truy xuất được**, nên từ chối theo chính sách *fail closed* thay vì đoán caller có quyền.

### Quy tắc deny và kế thừa quyền

Một số hệ thống hỗ trợ:

- Role kế thừa: `manager` có thể bao gồm permission của `viewer`.
- Allow rule: cho phép khi membership hợp lệ.
- Explicit deny: cấm tạm thời với người bị đình chỉ.
- Separation of duties: người tạo đơn không được tự duyệt đơn vượt hạn mức.
- Điều kiện yêu cầu xác thực mạnh hơn cho hành động nhạy cảm.

Không có một thứ tự chung bắt buộc giữa allow và deny cho mọi policy engine. **Hợp đồng nội bộ phải xác định cách kết hợp quy tắc** để tránh hai thành phần đưa ra kết quả khác nhau.

Ví dụ, khi user bị đình chỉ, việc trước đây có role `tenant-admin` không được tự động vượt trạng thái đình chỉ nếu chính sách ưu tiên deny trong tình huống đó.

## 9. Ai kiểm tra quyền? PEP và PDP

Hai vai trò kiến trúc thường được nhắc đến:

- **Policy Enforcement Point (PEP):** nơi chặn hoặc cho request đi tiếp theo quyết định quyền.
- **Policy Decision Point (PDP):** nơi đánh giá policy và trả quyết định cho dữ kiện đầu vào.

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway PEP<br/>kiểm tra token/scope thô"]
    G --> A["Orders API PEP<br/>kiểm tra object/field"]
    A --> D["Policy Decision<br/>role + scope + context"]
    D -->|"permit / deny"| A
    A --> R[("Orders DB")]
~~~

Một hệ thống nhỏ có thể đưa logic quyền vào chính service thay vì một PDP tách biệt. Một hệ thống lớn có thể dùng policy service hoặc thư viện chung. Không cần “đúng một công nghệ” để thiết kế đúng.

### Gateway có vai trò gì?

Gateway thuận tiện cho:

- Xác thực token theo issuer/audience.
- Kiểm tra một số scope và route.
- Rate limit theo client/principal.
- Chuẩn hóa metadata tin cậy và ghi log truy cập.
- Từ chối request không hợp lệ trước khi vào backend.

Nhưng gateway thường **không biết toàn bộ trạng thái của đơn hàng, nhóm phụ trách hay field nhạy cảm**. Phân quyền trên đối tượng phải được thực hiện bởi service sở hữu dữ liệu hoặc một policy engine có đủ ngữ cảnh đáng tin.

### Không tạo lỗ hổng bypass PEP

Nếu backend dựa vào gateway để xác thực, phải ngăn gọi trực tiếp backend qua một endpoint nội bộ bị lộ. Đồng thời xóa/ghi đè những header như `X-User-Id`, `X-Roles`, `X-Tenant-Id` do client gửi nếu các header này được dùng làm context tin cậy.

Một header tự khai báo không phải bằng chứng danh tính. Cần xác thực kết nối nội bộ, chữ ký context hoặc cơ chế đáng tin phù hợp kiến trúc.

## 10. Cô lập dữ liệu đa tenant ở mỗi thao tác

Giả sử hai tổ chức:

~~~text
org_a:
    usr_17
    ord_517
    ord_518

org_b:
    usr_91
    ord_901
    ord_902
~~~

Nếu `usr_17` gọi:

~~~http
GET /v1/organizations/org_b/orders/ord_901 HTTP/1.1
Authorization: Bearer <token-cho-org_a>
~~~

API phải **từ chối** dù token hợp lệ và có scope `orders:read`.

### Ba nguồn thông tin phải nhất quán

1. **Principal:** caller được phép hoạt động trong những tenant nào?
2. **URI/request:** caller đang yêu cầu tenant/tài nguyên nào?
3. **Resource record:** bản ghi thực tế thuộc tenant nào?

Không tin riêng một nguồn do caller điều khiển. Tenant trong URL là **đầu vào cho việc lựa chọn**, không phải bằng chứng quyền. Resource ID cũng không phải credential.

### Truy vấn một đối tượng phải có điều kiện tenant

Ví dụ SQL minh họa:

~~~sql
SELECT id, tenant_id, status, customer_id
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
~~~

`authorized_tenant_id` phải đến từ context đã được xác minh và policy, không được lấy trực tiếp từ query parameter rồi coi là quyền.

Nếu caller được hoạt động trong nhiều tenant, cần kiểm tra lựa chọn tenant cụ thể nằm trong tập được phép, sau đó tiếp tục đánh giá quyền trên resource.

### Dùng unique ID toàn cục vẫn cần tenant check

Kể cả `orderId` là UUID đủ khó đoán và duy nhất toàn hệ thống, server vẫn phải kiểm tra object permission. **Không dựa vào sự khó đoán của ID làm cơ chế phân quyền.**

## 11. BOLA và BFLA: hai kiểu lỗi ở mức đối tượng và chức năng

Hai loại rủi ro có thể phân biệt:

| Nhóm lỗi | Ví dụ | Kiểm tra cần có |
| --- | --- | --- |
| **Broken Object Level Authorization (BOLA)** | User được đọc đơn của mình nhưng đổi ID sang đơn của tenant khác | Kiểm tra quyền cho **từng tài nguyên cụ thể** |
| **Broken Function Level Authorization (BFLA)** | User thường gọi được endpoint dành cho quản trị như export toàn hệ thống | Kiểm tra quyền cho **operation/chức năng** |

Một endpoint có thể bị cả hai:

~~~http
POST /v1/organizations/org_b/orders/ord_901/confirmations HTTP/1.1
Authorization: Bearer <token-user-org_a>
~~~

Ngay cả nếu caller có scope `orders:confirm`, server phải kiểm tra:

- Function `confirm-order` có được phép cho loại principal đó không?
- Caller có hoạt động hợp lệ trong `org_b` không?
- Caller có quyền xác nhận `ord_901` không?
- Đơn có ở trạng thái được phép xác nhận không?

**Không chỉ so HTTP method và route**. Hai request cùng `PATCH /orders/{id}` có thể sửa các field với mức nhạy cảm khác nhau.

## 12. Phân quyền trên danh sách phải diễn ra trước pagination

Một lỗi hay gặp:

~~~text
1. SELECT 20 đơn bất kỳ
2. LIMIT/OFFSET phân trang
3. Lọc bỏ đơn không thuộc tenant ở lớp ứng dụng
4. Trả response
~~~

Kết quả có thể trả ít bản ghi bất thường, bỏ sót các đơn hợp lệ, làm lộ thông tin qua tổng số hoặc tạo các cursor không nhất quán. Nếu lớp ứng dụng quên lọc, dữ liệu khác tenant có thể bị trả thẳng.

Cách tư duy đúng:

~~~mermaid
flowchart TD
    A["Các bản ghi"] --> B["Bảo vệ phạm vi tenant/permission"]
    B --> C["Áp filter nghiệp vụ"]
    C --> D["Sort xác định"]
    D --> E["Pagination"]
    E --> F["Projection field được phép"]
    F --> G["Response và metadata"]
~~~

### Truy vấn tập hợp có kiểm soát quyền

~~~sql
SELECT
    o.id,
    o.status,
    o.created_at,
    o.customer_id
FROM orders AS o
WHERE o.tenant_id = :authorized_tenant_id
  AND o.status = :requested_status
  AND (
        :can_view_all_orders = TRUE
        OR o.assigned_user_id = :principal_user_id
      )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :limit;
~~~

Đây là SQL minh họa; trong ứng dụng thật **không cho client tự cung cấp `can_view_all_orders`**. Giá trị đó phải được suy ra từ policy đáng tin. Nếu quyền phụ thuộc team/relationship phức tạp, có thể cần JOIN/subquery hoặc policy service phù hợp.

### Tổng số và dữ liệu tổng hợp cũng cần phân quyền

Sai:

~~~json
{
  "data": [
    {"id":"ord_517"}
  ],
  "totalCount": 1842
}
~~~

nếu `totalCount` đếm **mọi đơn của tenant hoặc toàn hệ thống** mà caller chỉ được xem một đơn. Client có thể suy ra quy mô hoặc hoạt động không được phép biết.

Hợp đồng cần nêu rõ:

- `totalCount` đếm **tập bản ghi mà caller được phép truy cập** hay tập khác được công bố?
- Tổng số có chính xác, ước lượng hoặc bị lược bỏ không?
- Filter và quyền có áp dụng nhất quán cho count, facet, aggregation và autocomplete không?
- Cursor và cache key có gắn với phạm vi quyền/tenant không?

**Quyền trên danh sách không chỉ là quyền đọc từng bản ghi.** Những metadata như count, maximum, histogram và thứ tự sắp xếp cũng có thể tiết lộ dữ liệu.

## 13. Phân quyền ở mức field và quyền riêng tư

Một đơn hàng có thể chứa:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "customerName": "Nguyễn An",
  "customerPhone": "+84...",
  "deliveryAddress": "Địa chỉ giao hàng",
  "totalAmountMinor": 350000,
  "internalMarginMinor": 42000,
  "fraudRiskScore": 0.81
}
~~~

Không phải caller nào được xem đơn cũng nên xem **tất cả trường**.

Ví dụ:

| Principal/ngữ cảnh | Trường được xem theo chính sách minh họa |
| --- | --- |
| Sales operator được phân công | ID, trạng thái, thông tin giao hàng cần xử lý |
| Finance viewer | ID, số tiền, dữ liệu thanh toán cần đối soát |
| Warehouse service | SKU, số lượng, nơi giao theo nhu cầu fulfillment |
| Partner ERP | Trường thuộc hợp đồng B2B, loại bỏ nội bộ và thông tin cá nhân không cần thiết |
| Tenant admin | Theo quyền quản trị cụ thể, không mặc định mọi dữ liệu nhạy cảm |

**Quyền truy cập đối tượng và quyền xem field là hai quyết định khác nhau.**

### Projection theo chính sách

API có thể có response schema khác nhau hoặc một superset có optional fields theo quyền. Dù chọn cách nào, hợp đồng cần nói rõ:

- Field bị lược bỏ hay trả `null` khi caller không có quyền?
- Client có thể phân biệt `null` do dữ liệu trống với `null` do che giấu không?
- Filter/sort trên field bị ẩn có được phép không?
- Export, log và message nội bộ có cùng quy tắc tối thiểu hóa dữ liệu không?

Đừng trả field nhạy cảm rồi kỳ vọng frontend “ẩn nó bằng CSS”. **Quyết định quyền phải được áp ở server trước khi dữ liệu rời ranh giới đáng tin**.

### Quyền riêng tư rộng hơn quyền truy cập

Một nhân viên có thể được phép xem số điện thoại để giao hàng, nhưng điều đó không có nghĩa được phép dùng số đó cho mục đích quảng cáo hoặc đưa vào log phân tích. Chính sách quyền riêng tư có thể xét **mục đích sử dụng, mức tối thiểu dữ liệu, thời hạn lưu, đồng ý/cơ sở xử lý và quyền của chủ thể dữ liệu**, tùy hệ thống và pháp luật áp dụng.

Không coi “đã được authorize GET” là bằng chứng mọi cách tái sử dụng thông tin đều hợp lệ.

## 14. Hợp đồng cập nhật phải có quyền theo trường và chuyển trạng thái

Một endpoint:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Giao sau 17 giờ",
  "totalAmountMinor": 1000
}
~~~

Nếu caller chỉ được sửa ghi chú giao hàng, server phải **từ chối hoặc xử lý theo hợp đồng đã công bố** khi body còn yêu cầu sửa tổng tiền. Không được áp mọi field chỉ vì endpoint chung có permission `orders:write`.

Các cách thiết kế:

- **Field-level permission:** kiểm tra tập trường thực sự thay đổi.
- **Operation-specific endpoint:** tách cập nhật ghi chú, xác nhận đơn, điều chỉnh thanh toán nếu nghiệp vụ khác nhau.
- **State transition policy:** chỉ cho phép một số chuyển trạng thái theo actor, điều kiện và quy trình phê duyệt.
- **Schema allowlist:** không cho client ghi các field server quản lý như `tenantId`, `ownerId`, `approvedBy` nếu không có quy tắc được cấp.

### Tránh mass assignment

Một request cập nhật có thể chứa:

~~~json
{
  "deliveryNote": "Đã liên hệ khách",
  "tenantId": "org_b",
  "approved": true,
  "internalMarginMinor": 0
}
~~~

Nếu backend tự map toàn bộ JSON vào entity mà không kiểm tra, caller có thể sửa những thuộc tính không được phép. Nên parse thành **DTO/request schema dành cho operation**, xác định các field được phép theo policy và bỏ qua/từ chối dữ liệu ngoài hợp đồng một cách nhất quán.

Với tài nguyên nhạy cảm, **từ chối field không cho phép** thường dễ phát hiện lỗi tích hợp hơn im lặng bỏ qua rồi trả 200, nhưng lựa chọn phải được công bố.

## 15. Trạng thái tài nguyên và kiểm tra quyền phải nhất quán khi thực thi

Giả sử người dùng được phép xác nhận đơn khi `status=ready` và số tiền dưới hạn mức duyệt. Từ lúc kiểm tra đến lúc ghi, một request khác có thể thay đổi đơn:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant S as Orders Service
    participant B as Request B
    participant D as Database
    A->>S: Xác nhận ord_517
    S->>D: Đọc status=ready, amount=300000
    B->>D: Đổi status=cancelled
    S->>D: Ghi confirmed nếu không kiểm tra lại
    Note over D: Nguy cơ áp dụng quyết định trên trạng thái cũ
~~~

Đây là lỗi **time-of-check/time-of-use (TOCTOU)**, không chỉ là lỗi “thiếu role”.

Biện pháp có thể gồm:

- Transaction và locking phù hợp.
- Conditional update kiểm tra `tenant_id`, status và version ngay tại bước ghi.
- Optimistic concurrency bằng `ETag`/`If-Match` khi API hỗ trợ.
- Thực thi policy ở điểm thao tác mà điều kiện còn hiệu lực.
- Hạn chế quyền và trạng thái có thể thay đổi giữa các bước, xử lý xung đột rõ.

SQL minh họa cập nhật có điều kiện:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'ready'
  AND version = :expected_version;
~~~

Nếu số dòng cập nhật là 0, server phải xác định nguyên nhân theo chính sách để trả status thích hợp (`404`, `403`, `409`, `412`...). **Không kết luận tự động đó là lỗi server `500` hoặc cố ép báo thành công.**

Quyền theo vai trò/quan hệ cũng có thể được thu hồi giữa các bước. Với thao tác rủi ro cao, nên xét cách đồng bộ dữ liệu quyền cùng giao dịch hoặc cơ chế xác nhận lại trước commit.

## 16. Phân quyền theo ngữ cảnh không nên dựa trên tín hiệu có thể giả mạo

Một số hệ thống muốn hạn chế quyền theo IP, thời gian, thiết bị hoặc mức xác thực. Các điều kiện này có thể có ích, nhưng cần đánh giá nguồn dữ liệu.

| Điều kiện | Nguồn dữ liệu | Cẩn trọng |
| --- | --- | --- |
| Tenant hiện tại | Membership đã xác minh và lựa chọn tenant hợp lệ | Không tin chỉ `?tenant=...` |
| Mức độ xác thực | Claim/phiên có profile phù hợp, được xác minh | Không tin field `mfa=true` từ body |
| Thời gian | Đồng hồ server hoặc nguồn đáng tin | Độ lệch thời gian, timezone |
| IP/khu vực | Network metadata từ proxy tin cậy | NAT/VPN, forwarded header giả mạo |
| Thiết bị | Cơ chế attestation hoặc tín hiệu đã được xác minh | User-Agent không chứng minh danh tính |
| Resource state | Dữ liệu nguồn tại service sở hữu | Cạnh tranh ghi, cache cũ |
| Team ownership | Database/service phân công đáng tin | Thay đổi membership trong lúc xử lý |

### `X-Forwarded-For` không phải bằng chứng quyền độc lập

Một client có thể tự gửi header `X-Forwarded-For`. Nếu backend dùng nó để quyết định “đến từ văn phòng công ty” mà không có mô hình trusted proxy, chính sách có thể bị thao túng.

Cần xác định **proxy nào được phép thêm/ghi đè header, thứ tự hop, cơ chế xác thực kết nối** và giới hạn dựa trên IP. Không biến một tín hiệu giám sát yếu thành yếu tố phân quyền duy nhất cho dữ liệu nhạy cảm.

### Phân quyền theo thời điểm và timezone

Ví dụ “chỉ cho duyệt trước 18:00” cần xác định 18:00 theo timezone của tổ chức nào và lấy thời gian từ đâu. Không dùng giờ do browser gửi để cấp quyền. Nếu dữ liệu trải qua nhiều vùng, nên lưu thời điểm chuẩn và chuyển sang timezone nghiệp vụ trước khi xét điều kiện.

## 17. Delegated access, app-only và least privilege

Một endpoint có thể được gọi bởi người dùng hoặc ứng dụng máy–máy. Chính sách phải xác định kiểu principal được chấp nhận.

### User-delegated

~~~text
User usr_17
   ↓ qua Sales Portal
Access token dành cho Orders API
   ↓
Orders API: xác thực + scope + role trong org_a
   ↓
Kiểm tra quan hệ/điều kiện của ord_517
~~~

Quyền cuối cùng không được lớn hơn quyền đã được cấp cho client và user theo contract.

### Application-only

~~~text
Partner ERP workload
   ↓ client/workload authentication
Token dành cho Orders API
   ↓
Orders API: app permission + phạm vi org_a
   ↓
Chỉ dữ liệu thuộc hợp đồng đối tác
~~~

Ở đây **không có end user**. Không nên tạo một user giả với role `admin` để đi qua các kiểm tra quyền dành cho người dùng.

### Dịch vụ gọi dịch vụ

Orders Service gọi Inventory Service cần dùng credential/token phù hợp với **Inventory API**; không chuyển token chỉ dành cho Orders API và kỳ vọng Inventory bỏ qua `aud`.

Nếu Inventory cần xét quyền của người dùng ban đầu, cần cơ chế **ủy quyền thay mặt** phù hợp, chẳng hạn token exchange khi kiến trúc hỗ trợ. Nếu Inventory chỉ cần quyền workload, vẫn phải kiểm tra service permission, tenant và resource context.

**Nguyên tắc least privilege:** chỉ cấp đúng operation, dữ liệu, phạm vi tenant và thời hạn cần dùng, không sao chép toàn bộ quyền từ phía trước sang phía sau.

## 18. Policy không chỉ bảo vệ đồng bộ HTTP: còn phải xét job và queue

Một thao tác xuất dữ liệu có thể là:

~~~http
POST /v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reportType": "orders",
  "organizationId": "org_a"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_91
Content-Type: application/json

{
  "id": "job_91",
  "status": "queued"
}
~~~

Job có thể chạy sau 30 phút khi người khởi tạo đã đăng xuất hoặc bị thu hồi quyền.

Hợp đồng cần quyết định:

1. **Tại lúc tạo job:** user có quyền yêu cầu loại export/phạm vi đó không?
2. **Tại lúc thực thi:** có phải kiểm tra lại permission hoặc trạng thái dữ liệu không?
3. **Tại lúc tải kết quả:** ai được lấy file? Chỉ người tạo, người có role hiện tại hay một nhóm được phép?
4. **Trong lúc lưu file:** tệp có được cô lập theo tenant, mã hóa/bảo vệ và có TTL không?
5. **Audit:** ai yêu cầu, service nào thực hiện, dữ liệu thuộc phạm vi nào?

Không nên lưu bearer token của user vào queue để worker sử dụng lại tùy tiện. Worker có thể dùng workload identity riêng, giữ **ngữ cảnh nghiệp vụ đã được kiểm chứng** và thực thi quy tắc kiểm tra quyền tại các mốc phù hợp.

### Đừng cho rằng người tạo job tự động sở hữu mọi dữ liệu trong kết quả

Một report có thể chứa dữ liệu nhiều khách hàng. Ngay cả nếu người dùng được tạo job, API tải kết quả vẫn cần **kiểm tra quyền và phạm vi**. Nếu xuất dữ liệu thành file trên object storage, URL tải xuống cần có thời hạn/điều kiện truy cập phù hợp; đường dẫn tệp không phải bảo đảm phân quyền.

## 19. Lỗi HTTP liên quan đến quyền phải được phân loại đúng

Các nhóm kết quả thường gặp:

| Tình huống | Status thường phù hợp | Lưu ý |
| --- | --- | --- |
| Không có credential hợp lệ cho tài nguyên bảo vệ | `401 Unauthorized` | Phải có `WWW-Authenticate` challenge phù hợp |
| Credential hợp lệ nhưng scope/permission không đủ | `403 Forbidden` | Không phải lỗi đăng nhập đơn thuần |
| Tài nguyên bị che giấu theo policy | `404 Not Found` | Không rò sự tồn tại qua body hoặc count |
| ID thực sự không tồn tại | `404 Not Found` | Có thể không phân biệt với trường hợp che giấu |
| Trạng thái tài nguyên không cho operation | `409 Conflict` | Lỗi nghiệp vụ, không mặc nhiên thiếu quyền |
| `If-Match` đã thất bại | `412 Precondition Failed` | Phân biệt với 409 |
| Request sai field hoặc giá trị | `400`/`422` theo contract | Không dùng để cấp quyền |
| Thao tác bất đồng bộ đã được nhận | `202 Accepted` | Không bảo đảm job hoàn tất |
| Gateway/service tạm lỗi | `503`/`504` phù hợp | Không suy ra ghi nghiệp vụ chưa xảy ra |

### Ví dụ `401`

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Cần xác thực",
  "status": 401
}
~~~

### Ví dụ `403`

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Không có quyền thực hiện thao tác",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
~~~

Trong Problem Details, `code` là extension của ứng dụng. API có thể dùng `404` để che giấu sự tồn tại của tài nguyên khi cần; **không được trả `404` rồi lộ tên tenant hoặc chủ sở hữu tài nguyên trong `detail`**.

### Không trả lỗi nội bộ quá chi tiết

Sai:

~~~json
{
  "error": "User usr_17 is not a member of org_b which owns order ord_901",
  "debugSql": "SELECT ..."
}
~~~

Nếu caller không được biết `org_b` hoặc đơn `ord_901` tồn tại, thông tin trên làm rò dữ liệu. Response công khai nên cung cấp thông tin đủ cho client xử lý mà vẫn bảo vệ sự tồn tại của tài nguyên và dữ liệu nội bộ.

## 20. Quyền riêng tư và giảm thiểu dữ liệu trong response

Phân quyền là **ai được làm gì**, còn quyền riêng tư còn là **dữ liệu nào cần xử lý, cho mục đích gì và trong bao lâu**.

Ví dụ Shipping Service cần địa chỉ giao hàng nhưng không cần `fraudRiskScore`. Finance Service cần số tiền nhưng không nhất thiết cần ghi chú riêng tư của khách hàng.

Một cách thiết kế schema theo nhu cầu:

~~~json
{
  "orderId": "ord_517",
  "shipping": {
    "recipientName": "Nguyễn An",
    "address": "Địa chỉ giao hàng",
    "phone": "+84..."
  },
  "items": [
    {"sku":"SKU-RED-01","quantity":2}
  ]
}
~~~

Nếu đây là response dành cho fulfillment, không nên thêm `internalMarginMinor`, thông tin thẻ thanh toán, mã đánh giá gian lận hoặc dữ liệu khách không phục vụ giao hàng.

### Data minimization cần áp dụng qua nhiều kênh

- API response và export file.
- Message queue, event và webhook.
- Debug logs, tracing tags, analytics.
- Cache/CDN và bản snapshot.
- Backup hoặc hệ thống sao chép phục vụ vận hành.

Đừng coi dữ liệu “chỉ nằm trong nội bộ” là lý do không cần phân quyền. Một event bus có nhiều subscriber cũng là **ranh giới phân phối dữ liệu** cần kiểm soát.

### Field redaction cần nhất quán

Nếu không được phép xem `customerPhone`, chọn một trong các cách được công bố:

- Bỏ trường khỏi response theo projection.
- Dùng representation/schema riêng cho role.
- Trả giá trị đã được che một phần nếu có lý do nghiệp vụ và chính sách rõ.

Không dùng `null` vừa có nghĩa “khách không có số điện thoại” vừa có nghĩa “caller không được xem” mà không có quy tắc, vì client có thể diễn giải sai.

## 21. Cache và phân quyền: dễ rò dữ liệu dù handler đúng

Một request:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <token-usr_17>
~~~

có thể trả dữ liệu riêng tư. Nếu CDN hoặc gateway cache response rồi dùng lại cho caller khác mà không tách theo phạm vi quyền, dữ liệu có thể bị lộ **sau khi backend đã kiểm tra quyền đúng**.

### Chính sách cache cần cân nhắc

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_517",
  "status": "confirmed"
}
~~~

`no-store` được dùng trong ví dụ khi không muốn cache lưu response; `private` cho biết response dành cho cache riêng, không phải shared cache. Chọn header theo yêu cầu thực, không gắn cả hai một cách máy móc cho mọi endpoint.

Nếu API sử dụng shared cache cho dữ liệu phân quyền, phải hiểu đầy đủ quy tắc HTTP cache với `Authorization`, các directive cache, key và variant. **Đừng tự cho phép cache chung chỉ vì các response đều có status `200`.**

### Cache key cần phản ánh phạm vi dữ liệu

Các dữ kiện có thể ảnh hưởng nội dung:

- Tenant đang hoạt động.
- Subject/role/permission hoặc chính sách đã được xác minh.
- Query, sort, cursor, ngôn ngữ, content negotiation.
- Phiên bản policy hoặc dữ liệu trong trường hợp cache cần invalidation.

Không phải đưa toàn bộ thông tin nhạy cảm vào URL/cache key dạng plaintext. Thay vào đó, thiết kế key/phạm vi và invalidation theo cơ chế đáng tin. Với dữ liệu nhạy cảm khó cache an toàn, **không cache** là lựa chọn hợp lý.

### Quyền bị thu hồi nhưng cache vẫn trả dữ liệu

Nếu user bị thu hồi membership, bản cache private còn tồn tại trên thiết bị có thể vẫn chứa dữ liệu đã nhận trước đó. Server-side authorization không thể thu hồi mọi bản sao đã tải xuống. Vì vậy dữ liệu nhạy cảm cần chính sách lưu trữ, TTL, cache directives và kiểm soát vòng đời phù hợp; đừng coi revoke token là xóa dữ liệu khỏi mọi nơi.

## 22. Quyết định quyền có thể bị cũ: revocation và policy cache

Để giảm latency, API có thể cache:

~~~text
usr_17 memberOf org_a
usr_17 hasRole sales-operator
ord_517 assignedTo usr_17
~~~

Nhưng vai trò hoặc phân công có thể bị đổi trong lúc token và cache vẫn còn hiệu lực.

Một hợp đồng vận hành cần trả lời:

- Quyền bị thu hồi sẽ có hiệu lực **sau bao lâu**?
- Access token còn hạn có tiếp tục được chấp nhận không?
- Membership/role được đọc từ token hay truy vấn nguồn hiện tại?
- Policy cache có TTL/invalidation như thế nào?
- Hành động nhạy cảm có cần dữ liệu quyền mới hơn hành động đọc không?
- Khi nguồn quyền tạm không sẵn sàng, hệ thống chọn deny, trạng thái lỗi hay cơ chế dự phòng nào?

Không có một đáp án chung. Một trang danh sách không nhạy cảm có thể chấp nhận policy cache ngắn; thao tác phê duyệt số tiền lớn có thể cần kiểm tra mạnh hơn.

**Sự kiện “user bị xóa role” và “token bị thu hồi” là hai cơ chế khác nhau.** Không giả định cập nhật role tự động khiến mọi token JWT đã phát hành hết hạn ngay. Phải biết chính sách token, phiên và dữ liệu quyền thực tế.

## 23. Tối ưu hiệu năng mà không làm yếu authorization

Kiểm tra từng bản ghi bằng một RPC riêng đến policy service có thể tạo hàng trăm lần gọi cho một trang 100 đơn, làm tăng latency và tải hệ thống. Nhưng bỏ kiểm tra quyền để nhanh hơn là sai.

Các hướng cân nhắc:

1. **Đẩy điều kiện quyền có thể biểu đạt an toàn xuống truy vấn DB**, ví dụ tenant/team/owner.
2. **Batch policy evaluation** khi nhiều tài nguyên cần kiểm tra quan hệ phức tạp.
3. **Cache quyết định quyền** trong phạm vi/TTL phù hợp, có invalidation và tenant isolation.
4. **Materialize quan hệ được phép** khi có thiết kế dữ liệu và cơ chế cập nhật đúng.
5. **Row-level security (RLS)** của database như defense in depth nếu nền tảng hỗ trợ và cấu hình an toàn.
6. **Đo query plan và chỉ mục** cho tenant, principal, resource và relationship filters.

### RLS không xóa trách nhiệm của ứng dụng

Nếu database hỗ trợ Row-Level Security, nó có thể hạn chế tập hàng mà truy vấn nhìn thấy theo security context. Tuy nhiên ứng dụng vẫn cần:

- Xác thực principal và đưa đúng context vào kết nối DB.
- Đề phòng connection pooling giữ context của request trước.
- Kiểm tra thao tác/field và quy tắc nghiệp vụ.
- Bảo vệ các đường không đi qua database đó (cache, search, export, event).
- Kiểm thử các role DB đặc quyền/bypass và migration.

RLS là **một lớp bảo vệ**, không phải lý do để ngừng phân quyền trong API.

## 24. Ví dụ Python: phân quyền theo subject, scope, tenant và relationship

Một đoạn mã khái niệm:

~~~python
from dataclasses import dataclass
from enum import Enum

class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"

@dataclass(frozen=True)
class Principal:
    user_id: str
    active: bool
    allowed_tenant_ids: frozenset[str]
    scopes: frozenset[str]
    permissions_by_tenant: dict[str, frozenset[str]]

@dataclass(frozen=True)
class Order:
    order_id: str
    tenant_id: str
    assigned_user_id: str
    status: str

def can_update_delivery_note(
    principal: Principal,
    order: Order,
) -> Decision:
    # Dữ liệu principal phải được tạo từ context đã xác thực.
    # Dữ liệu order phải đến từ nguồn resource đáng tin.
    if not principal.active:
        return Decision.DENY

    if "orders:write" not in principal.scopes:
        return Decision.DENY

    if order.tenant_id not in principal.allowed_tenant_ids:
        return Decision.DENY

    tenant_permissions = principal.permissions_by_tenant.get(
        order.tenant_id, frozenset()
    )
    if "orders.update_delivery_note" not in tenant_permissions:
        return Decision.DENY

    if order.assigned_user_id != principal.user_id:
        return Decision.DENY

    if order.status not in {"draft", "confirmed"}:
        return Decision.DENY

    return Decision.PERMIT
~~~

Code trên **chỉ minh họa một chính sách đơn giản cho delegated user**. Nó không xác thực token, không đọc resource an toàn, không xử lý roles của manager, không bao quát concurrency, token app-only, policy version hoặc response HTTP. Không dùng trực tiếp làm authorization framework production.

### Điểm quan trọng nằm ở nguồn dữ liệu

Bảo mật không đến từ việc có nhiều câu `if`, mà đến từ:

- `principal` được tạo sau khi credential đã xác thực, không phải JSON client tự gửi.
- `allowed_tenant_ids` và permissions từ nguồn có thẩm quyền.
- `order` được lấy qua đường truy cập không rò dữ liệu.
- `action` phải xác định rõ, không chỉ là “write”.
- Policy được kiểm thử và thực thi lại đúng chỗ khi dữ liệu thay đổi.

Ví dụ test ý nghĩa:

~~~python
p = Principal(
    user_id="usr_17",
    active=True,
    allowed_tenant_ids=frozenset({"org_a"}),
    scopes=frozenset({"orders:read", "orders:write"}),
    permissions_by_tenant={
        "org_a": frozenset({"orders.update_delivery_note"})
    },
)

own_order = Order("ord_517", "org_a", "usr_17", "confirmed")
other_tenant = Order("ord_901", "org_b", "usr_91", "confirmed")
other_owner = Order("ord_518", "org_a", "usr_28", "confirmed")
completed_order = Order("ord_519", "org_a", "usr_17", "fulfilled")

assert can_update_delivery_note(p, own_order) == Decision.PERMIT
assert can_update_delivery_note(p, other_tenant) == Decision.DENY
assert can_update_delivery_note(p, other_owner) == Decision.DENY
assert can_update_delivery_note(p, completed_order) == Decision.DENY
~~~

Trong hệ thống thực cần thêm test quyền và scope bị thiếu, trạng thái user bị đình chỉ, role đã bị thu hồi, service token bị dùng nhầm trong user-only endpoint và các nhánh lỗi khác.

## 25. OpenAPI và hợp đồng cần mô tả cả giới hạn quyền

OpenAPI có thể nêu security scheme và scope, nhưng **không tự mô tả đầy đủ object-level policies**. Ví dụ trích đoạn minh họa:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

components:
  securitySchemes:
    OAuth2:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.com/authorize
          tokenUrl: https://identity.example.com/token
          scopes:
            orders:read: Đọc đơn trong phạm vi được phép
            orders:write: Cập nhật đơn trong phạm vi được phép

paths:
  /v1/orders/{orderId}:
    get:
      summary: Đọc một đơn hàng
      description: >
        Yêu cầu token dành cho Orders API và scope orders:read.
        Caller chỉ được xem đơn thuộc tenant/phạm vi quan hệ
        mà principal được cấp quyền. Có thể trả 404 thay 403
        khi cần che giấu sự tồn tại tài nguyên.
      security:
        - OAuth2: [orders:read]
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Biểu diễn đơn hàng trong phạm vi được phép
        '401':
          description: Chưa có xác thực hợp lệ
        '403':
          description: Không có quyền theo policy
        '404':
          description: Tài nguyên không tồn tại hoặc bị che giấu
~~~

Trích đoạn này **chưa hoàn thiện**: còn thiếu schemas, Problem Details, tenant context, vòng đời permission, token audience profile và các hoạt động sửa/duyệt. Nó minh họa rằng `security: OAuth2[orders:read]` là **một điều kiện**, không thay thế mô tả quyền trên từng tài nguyên.

### Điều gì cần viết trong tài liệu ngoài OpenAPI?

- Operation chấp nhận user-delegated hay application-only.
- Tenant context được xác định từ đâu; có được chỉ định tenant khác hay không.
- Role/permission và relationship nào áp dụng.
- Field nào được trả/ẩn theo loại principal.
- Cách xử lý quyền hết hạn hoặc bị thu hồi.
- `401`, `403`, `404` được dùng khi nào.
- Scope nào là bắt buộc, scope nào chỉ gợi ý, và ai cấp nó.
- Cách audit/quyền riêng tư hoạt động với export hoặc job bất đồng bộ.
- Cách client phát hiện quyền không đủ mà không dựa vào thông điệp lỗi tự do.

## 26. Ma trận kiểm thử phân quyền toàn diện

Một API bảo mật không thể chỉ có test “admin thấy 200”. Cần **test cả nhánh bị từ chối** và **các đường gián tiếp có thể làm rò dữ liệu**.

| Test case | Principal/context | Kỳ vọng |
| --- | --- | --- |
| Đọc đơn hợp lệ | User `org_a` có role/scope và quan hệ | `200` đúng projection |
| Thiếu token | Không có credential hợp lệ | `401` và challenge phù hợp |
| Token sai audience | Token dành cho Inventory dùng vào Orders | Bị từ chối |
| Scope thiếu | Token chỉ `orders:read` gọi PATCH | `403` theo contract |
| Role thiếu | Có scope nhưng user không có permission | Bị từ chối |
| Tenant khác | User `org_a` đọc đơn `org_b` | `403`/`404`, không lộ thông tin |
| Quan hệ sai | Có role operator nhưng không được phân công đơn | Bị từ chối |
| Role hết hiệu lực | User bị đình chỉ/thu hồi | Từ chối theo policy hiệu lực |
| Đổi field nhạy cảm | Caller được sửa ghi chú nhưng gửi `internalMarginMinor` | Từ chối hoặc xử lý đúng field policy |
| List nhiều tenant | GET danh sách có bộ lọc rộng | Chỉ trả bản ghi được phép |
| `totalCount` | User chỉ xem một nhóm | Count không vượt phạm vi được phép |
| Sort theo field ẩn | Caller không được biết `fraudRiskScore` | Không được sort để suy thông tin |
| Search/autocomplete | Từ khóa phù hợp dữ liệu tenant khác | Không lộ bản ghi hoặc gợi ý |
| Cursor bị đổi tenant | Cursor của `org_a` dùng trong `org_b` | Bị từ chối hoặc không truy xuất chéo |
| Cache chéo người dùng | Hai caller cùng URI nhưng quyền khác | Không nhận response của nhau |
| Gateway header spoof | Client tự gửi `X-User-Id: admin` | Không được cấp quyền |
| Direct backend access | Bỏ qua gateway nếu backend có thể tiếp cận | Không bypass xác thực/policy |
| App-only vào user-only endpoint | Token không có end user | Từ chối đúng |
| Job export sau revoke | Quyền thay đổi giữa enqueue/execution/download | Theo chính sách thời điểm kiểm tra |
| Request đồng thời | Quyền/trạng thái đổi trước commit | Không áp quyết định cũ trái policy |
| Lỗi đối tượng bị che giấu | Caller đoán ID khác tenant | Body/header/metadata không rò dữ liệu |
| Audit | Operation được phép hoặc bị từ chối | Actor, resource, decision được ghi phù hợp |

### Kiểm thử trên tập dữ liệu cố ý có xung đột

Không chỉ dùng một tenant. Tạo hai tenant có ID, tên hoặc thứ tự đơn gần giống nhau, cùng một user có role khác nhau trong mỗi tenant; một số record thuộc đội khác nhưng cùng tenant. Điều này giúp phát hiện chỗ code chỉ kiểm tra tenant mà quên relationship, hoặc kiểm tra role nhưng quên tenant.

Kiểm thử phải chạy qua **đường vào công khai** có gateway/cache thực tế, không chỉ gọi hàm `authorize()`. Chỉ unit test policy là chưa đủ để phát hiện lỗ hổng do query SQL, response projection hoặc cache.

## 27. Thay đổi role, scope và policy là thay đổi hành vi API

Một API có thể giữ nguyên URL và JSON schema nhưng đổi quyền. Với client, đây vẫn có thể là thay đổi lớn:

- Hôm qua `sales-viewer` được export báo cáo, hôm nay chỉ được xem trang danh sách.
- Trước đây token `orders:write` được phép xác nhận, nay phải có `orders:confirm`.
- Trước đây role `tenant-admin` xem số điện thoại, nay field bị hạn chế.
- Trước đây `404` chỉ là không tồn tại, nay cũng dùng để che giấu tài nguyên.
- Trước đây ứng dụng dùng app-only token, nay endpoint chỉ nhận user-delegated.

Những thay đổi này có thể là **breaking change về khả năng thao tác**, ngay cả khi endpoint không thay đổi phiên bản.

### Chính sách chuyển đổi có trách nhiệm

1. Định nghĩa policy hiện tại, nguồn quyền và những client đang sử dụng.
2. Đánh giá thay đổi theo **least privilege** và yêu cầu bảo mật mới.
3. Tài liệu hóa scope/role mới, đường xin cấp quyền và cách phân biệt lỗi.
4. Kiểm thử client cũ với quyền tối thiểu và dữ liệu nhiều tenant.
5. Có giai đoạn thông báo/chuyển đổi khi an toàn và được phép.
6. Theo dõi `401`/`403`/`404`, denied decisions và lỗi tích hợp sau triển khai.
7. Có rollback hoặc quy trình hỗ trợ, nhưng không khôi phục quyền rộng nguy hiểm chỉ để giải quyết tiện lợi.

**Các thay đổi cần khắc phục lỗ hổng bảo mật nghiêm trọng có thể phải áp dụng ngay**; kế hoạch tương thích phải cân đối với rủi ro, không được hứa duy trì hành vi không an toàn.

## 28. Case study: quản lý đơn trong hệ thống đa tenant

**Bối cảnh:** Sales Portal phục vụ `org_a` và `org_b`. Nhân viên `usr_17` là operator trong `org_a`, nhưng chỉ là viewer trong `org_b`. `ord_517` thuộc `org_a` và được phân công cho `usr_17`. `ord_901` thuộc `org_b` và do nhân viên khác phụ trách.

### Hợp đồng được chọn

- Access token phải hợp lệ cho Orders API; scope giới hạn action.
- Membership/role được đánh giá **trong tenant được yêu cầu**.
- `orders:read` cho phép đọc nếu user có relationship hoặc permission quản lý phù hợp.
- `orders:write` chỉ cho cập nhật field được phép và trạng thái hợp lệ.
- `orders:confirm` chỉ cho người có quyền duyệt theo hạn mức, có thể yêu cầu phê duyệt khác người tạo.
- Danh sách lọc theo tenant và visibility trước sort/page/count.
- Response có field projection theo vai trò/mục đích; không trả dữ liệu nội bộ cho đối tác.
- Export job kiểm tra phạm vi dữ liệu khi tạo, thực thi/tải theo chính sách công bố.
- Cache dữ liệu riêng tư không được phục vụ chéo principal.
- Audit giữ user khởi tạo, client, workload thực thi và decision.

### Ví dụ quyết định quyền

| Principal | Action | Resource | Kết quả và lý do |
| --- | --- | --- | --- |
| `usr_17`, operator `org_a` | Xem | `ord_517` | Cho phép theo tenant/relationship |
| `usr_17`, operator `org_a` | Sửa ghi chú | `ord_517` đang confirmed | Cho phép nếu scope và field hợp lệ |
| `usr_17`, viewer `org_b` | Xác nhận | `ord_901` | Từ chối vì thiếu permission |
| `usr_17`, operator `org_a` | Xem | `ord_901` nếu không có quyền trong `org_b` | Từ chối theo tenant |
| `partner-erp`, app-only `org_a` | Xuất trường nội bộ | `ord_517` | Từ chối field/dataset nhạy cảm |
| `warehouse-service` | Đọc dữ liệu giao hàng cần xử lý | `ord_517` | Cho projection hẹp theo quyền workload |

### Luồng một request được phép

~~~mermaid
sequenceDiagram
    participant U as Sales Portal / usr_17
    participant G as Gateway
    participant O as Orders API
    participant D as Orders DB
    participant P as Policy evaluation
    U->>G: PATCH /org_a/orders/ord_517 + token
    G->>G: Xác thực issuer/audience/scope
    G->>O: Ngữ cảnh đã được bảo vệ
    O->>D: Lấy ord_517 theo org_a
    D-->>O: owner=org_a, assigned=usr_17
    O->>P: subject, action, resource, context
    P-->>O: PERMIT (chỉ deliveryNote)
    O->>D: Conditional update + tenant/version
    D-->>O: Thành công
    O-->>G: 204 No Content
    G-->>U: 204 No Content
~~~

Điểm quan trọng: **gateway xác thực không thay Orders API kiểm tra tài nguyên**; decision về field chỉ được thực thi với body hợp lệ; cập nhật có điều kiện tránh áp vào trạng thái đã đổi; và audit không lấy role từ field do client khai báo.

## 29. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Token hợp lệ là được xem dữ liệu” | Authentication không phải object authorization | Kiểm tra action/resource/context |
| “Role admin không cần scope” | Role không tự mở rộng quyền token | Áp đúng các giới hạn được cấp |
| “Scope orders:read cho phép đọc mọi đơn” | Scope không chứng minh tenant/ownership | Kiểm tra quan hệ và phạm vi |
| “Role là toàn cục” | User có thể có vai trò khác giữa tenant | Scope role theo tổ chức |
| “Tenant ID trong path chứng minh quyền” | Path là đầu vào do caller chọn | Đối chiếu membership và record |
| “ID khó đoán thay cho authorization” | ID có thể bị lộ/đoán qua đường khác | Kiểm tra mỗi đối tượng |
| “Gateway đã kiểm tra quyền đủ rồi” | Gateway thường không biết record/state | Bổ sung kiểm tra resource server |
| “Header X-User-Id chắc do gateway thêm” | Client có thể tự gửi | Strip/overwrite và trust boundary |
| “Chỉ lọc quyền sau LIMIT” | Làm sai trang và có thể rò count | Filter quyền trước pagination |
| “Chỉ cần che field ở frontend” | Response vẫn chứa dữ liệu nhạy cảm | Projection phía server |
| “Có thể sort theo field không thấy” | Thứ tự có thể làm lộ thông tin | Kiểm soát sort/filter permissions |
| “Cache chung tất cả response 200” | Có thể phục vụ chéo tenant/user | Cache policy/key đúng hoặc no-store |
| “Quyền bị thu hồi thì JWT tự mất hiệu lực” | Token có thời hạn và chiến lược riêng | Xác định revocation/cache policy |
| “Job luôn giữ quyền người tạo” | Quyền có thể đổi theo thời gian | Quy định mốc kiểm tra quyền |
| “401 và 403 giống nhau” | Client xử lý đăng nhập/quyền sai | Status đúng HTTP semantics |
| “Có scope cho write là sửa mọi field” | Mass assignment và field-level privilege | DTO/field allowlist, per-action policy |
| “RLS giải quyết toàn bộ bảo mật API” | Cache, export, field, workflow vẫn có rủi ro | Defense in depth |
| “Quyền riêng tư chỉ là GET có được phép không” | Sử dụng dữ liệu còn liên quan mục đích/lưu trữ | Data minimization và lifecycle |
| “Đổi role/scope không phải breaking change” | Client cũ có thể mất khả năng thao tác | Kế hoạch migration và test |

## 30. Checklist trước khi công bố API có phân quyền

- [ ] Xác định các loại principal: user-delegated, app-only và workload.
- [ ] Role được gắn với phạm vi tenant/organization rõ ràng.
- [ ] Scope của token được kiểm tra theo **issuer, audience, expiry, profile và action**.
- [ ] Permission cho operation không bị đồng nhất với quyền trên mọi tài nguyên.
- [ ] Các quan hệ owner, assigned team, membership lấy từ nguồn dữ liệu đáng tin.
- [ ] Có default deny khi thiếu dữ liệu/căn cứ cấp quyền.
- [ ] PEP/PDP và ranh giới giữa gateway, backend, policy service được xác định.
- [ ] Không tin user/role/tenant do client tự điền trong header/body.
- [ ] Đọc một đối tượng có điều kiện tenant và object permission.
- [ ] Danh sách/filter/sort/count/cursor/export có cùng phạm vi quyền.
- [ ] Field-level read/write policy được thực thi ở server, không chỉ UI.
- [ ] Có bảo vệ chống mass assignment và thay đổi field nội bộ.
- [ ] Quyền theo resource state/hạn mức được kiểm tra nhất quán gần thời điểm commit.
- [ ] Policy cache có TTL, invalidation, revocation và fail-closed phù hợp.
- [ ] Cache HTTP không phục vụ dữ liệu riêng tư chéo user/tenant.
- [ ] Công việc bất đồng bộ có chính sách quyền tại enqueue, execute và download.
- [ ] API chỉ gửi dữ liệu cần thiết cho mục đích của caller và workload.
- [ ] `401`/`403`/`404`, Problem Details và header không tiết lộ tài nguyên bị che giấu.
- [ ] Audit ghi principal, client, tenant, resource, decision và correlation ID theo chính sách riêng tư.
- [ ] Test cả positive, negative, cross-tenant, role changes, hidden fields, caching và gateway bypass.
- [ ] Thay đổi role/scope/policy được quản lý như thay đổi hành vi hợp đồng API.

## 31. Tự luyện

**Tình huống A — token có scope nhưng sai tenant.**

`usr_17` có token hợp lệ với `orders:read` dành cho Orders API. Caller yêu cầu `GET /organizations/org_b/orders/ord_901`, nhưng membership chỉ có trong `org_a`. Có thể trả 200 không?

**Gợi ý:** Không. Scope không đủ chứng minh quyền trong `org_b`; cần kiểm tra membership và quan hệ resource. Từ chối theo chính sách `403`/`404` mà không lộ dữ liệu.

**Tình huống B — role có nhưng relationship sai.**

`usr_17` là `sales-operator` của `org_a`, muốn sửa ghi chú của `ord_518` cùng tenant nhưng đang được giao cho người khác. Policy chỉ cho sửa đơn được phân công. Quyết định?

**Gợi ý:** DENY. RBAC cấp quyền thao tác theo vai trò, relationship quyết định đối tượng được phép thực hiện.

**Tình huống C — frontend ẩn field.**

API trả `internalMarginMinor` cho mọi user, giao diện chỉ hiển thị field này với finance viewer. Có an toàn không?

**Gợi ý:** Không. Bất cứ client nào nhận response cũng có dữ liệu. Phải kiểm tra field permission và projection tại server.

**Tình huống D — phân trang lọc sai thứ tự.**

Query lấy 20 đơn rồi bỏ những đơn của team khác, dẫn đến trang chỉ có 2 đơn và `totalCount` vẫn đếm toàn hệ thống. Vấn đề gì?

**Gợi ý:** Lọc quyền phải diễn ra trước sort/page/count; metadata cũng có thể rò thông tin ngoài phạm vi.

**Tình huống E — gateway tạo header.**

Client tự gửi `X-Roles: tenant-admin`. Backend tin header sau gateway vì “nội bộ”. Làm sao sửa?

**Gợi ý:** Thiết lập ranh giới tin cậy, strip/overwrite header ở gateway và chỉ nhận thông tin đã xác thực/được bảo vệ. Không dựa trên tên header.

**Tình huống F — đổi quyền khi job chờ.**

User được tạo export job rồi bị thu hồi quyền trước khi job chạy. Có luôn phải hủy job không?

**Gợi ý:** Không có câu trả lời chung; phải định nghĩa thời điểm quyền được đánh giá cho enqueue, execute và download dựa trên độ nhạy và nghiệp vụ. Không dùng token user cũ bừa bãi.

**Tình huống G — sai claim, đúng chữ ký.**

Token có chữ ký hợp lệ nhưng `aud=inventory-api`, được dùng truy cập Orders API. Có nên cho phép nếu có `scope=orders:read`?

**Gợi ý:** Không. API phải kiểm tra audience/profile của mình; scope không sửa được sai audience.

**Tình huống H — cập nhật cạnh tranh.**

API kiểm tra order đang `ready`, nhưng request khác đổi sang `cancelled` trước khi câu lệnh UPDATE chạy. Có đủ chỉ kiểm tra role không?

**Gợi ý:** Không. Cần kiểm tra trạng thái/version gần commit bằng transaction/conditional update hoặc cơ chế tương đương.

**Tình huống I — admin và dữ liệu riêng tư.**

Tenant admin được phép quản lý user. Có nghĩa admin được tải toàn bộ dữ liệu cá nhân và fraud score của mọi user không?

**Gợi ý:** Không mặc định. Permission quản trị và quyền xem dữ liệu nhạy cảm có thể tách; áp least privilege, purpose limitation và projection.

**Tình huống J — rate limit không phải phân quyền.**

Một client bị `429 Too Many Requests`. Nếu đợi 30 giây rồi gửi lại, có bảo đảm request được phép không?

**Gợi ý:** Không. Rate limit là kiểm soát lưu lượng; quyền trên tenant/resource vẫn phải được đánh giá. Retry chỉ khi an toàn cho thao tác ghi.

## Ghi nhớ

**Role, scope và ngữ cảnh bổ sung cho nhau, không thay thế nhau.** RBAC giúp tổ chức permission theo chức năng; scope giới hạn quyền được cấp cho token/client; ABAC và ReBAC đưa thuộc tính, quan hệ và trạng thái cụ thể vào quyết định. Một request chỉ được phép khi **chủ thể đã được xác thực, operation được cấp, tài nguyên thuộc phạm vi cho phép và những điều kiện nghiệp vụ được thỏa mãn**.

Phân quyền phải được thực thi ở **đúng ranh giới tin cậy và điểm truy cập dữ liệu**: không tin header/tenant do client tự khai báo; lọc danh sách trước phân trang; không làm rò field, count, cache hoặc export; không để job hay service trung gian dùng quyền vượt mức cần thiết. Khi chính sách được ghi trong hợp đồng API, có kiểm thử cross-tenant và được quản lý khi thay đổi, hệ thống mới vừa **an toàn**, vừa **dễ tích hợp và dễ giải thích**.
