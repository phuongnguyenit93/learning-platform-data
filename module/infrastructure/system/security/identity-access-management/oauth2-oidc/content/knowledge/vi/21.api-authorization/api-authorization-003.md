# Object-level authorization và tenant boundary

Xác minh access token chỉ cho biết request đến từ một chủ thể có credential hợp lệ và token được cấp cho API phù hợp. Điều đó chưa đủ để cho phép chủ thể đọc, sửa hoặc xóa một đối tượng cụ thể. Resource server còn phải kiểm tra người gọi có quyền trên **đúng object** đang được yêu cầu hay không, trong đúng tenant và đúng ngữ cảnh nghiệp vụ. Đây là object-level authorization.

Nếu API chỉ kiểm tra người dùng đã đăng nhập hoặc có scope chung như `orders.read`, rồi trả về bất kỳ object nào có ID trong URL, kẻ tấn công có thể thay ID để truy cập dữ liệu của người khác. Lỗi này thường được gọi là Broken Object Level Authorization (BOLA), cũng thường được mô tả qua mẫu Insecure Direct Object Reference (IDOR). Trong hệ thống multi-tenant, cùng một lỗi có thể làm dữ liệu của tenant này lộ sang tenant khác. Vì vậy, tenant boundary phải được thực thi ở mọi đường đọc và ghi dữ liệu.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, object-level authorization bổ sung cho xác minh OAuth/OIDC: token xác định danh tính và quyền tổng quát; resource server quyết định quyền trên object cụ thể. Nội dung áp dụng chung cho API web, mobile và dịch vụ, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Từ xác thực token đến quyền trên object

Một API request thường cần qua nhiều lớp kiểm tra:

1. **Xác thực request:** kiểm tra access token, chữ ký hoặc introspection, issuer, audience, thời hạn và các ràng buộc token.
2. **Nhận diện principal:** xác định subject, client hoặc workload đang gọi; không dùng ID Token thay access token.
3. **Kiểm tra quyền chức năng:** principal có được phép gọi loại thao tác này không, ví dụ `orders.read` hoặc `orders.update`.
4. **Kiểm tra object-level:** principal có quyền trên object cụ thể, ví dụ đơn hàng `ord-742`, không?
5. **Kiểm tra tenant boundary:** object có thuộc tenant mà principal đang hoạt động và được phép truy cập không?
6. **Kiểm tra điều kiện nghiệp vụ:** trạng thái object, quan hệ sở hữu, quy trình phê duyệt, giới hạn hoặc thời điểm có cho phép thao tác không?

Các lớp này bổ sung cho nhau. Scope không thay thế object-level authorization; tenant ID không thay thế kiểm tra quyền trên object; và việc object thuộc đúng tenant cũng không có nghĩa mọi thành viên tenant đều được đọc hoặc sửa object đó.

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Token validation | Token có hợp lệ và dành cho API này không? | `iss`, `aud`, `exp`, chữ ký. |
| Function-level authorization | Principal có được gọi chức năng này không? | Scope `orders.read`. |
| Object-level authorization | Principal có quyền trên object được yêu cầu không? | Người dùng là chủ đơn hàng hoặc được phân công xử lý. |
| Tenant isolation | Object có nằm trong tenant được phép không? | `tenant_id` của đơn hàng khớp tenant context đã xác minh. |
| Business policy | Trạng thái hiện tại có cho phép hành động không? | Chỉ đơn hàng ở trạng thái `draft` mới được sửa. |

## 2. BOLA và IDOR xảy ra như thế nào?

Giả sử API cung cấp endpoint:

```http
GET /api/orders/ord-742
Authorization: Bearer <access-token>
```

Người dùng A được phép xem đơn hàng `ord-742`. Nếu API chỉ kiểm tra token hợp lệ rồi truy vấn:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id;
```

thì người dùng A có thể thay `ord-742` thành ID của đơn hàng người dùng B. Nếu API trả kết quả mà không kiểm tra quyền của A trên object đó, API có BOLA/IDOR.

ID không cần phải là số tăng tuần tự để có rủi ro. UUID, chuỗi ngẫu nhiên hoặc ID khó đoán chỉ làm việc dò tìm khó hơn; chúng không thay thế authorization. Attacker có thể lấy ID từ URL, log phía client, dữ liệu chia sẻ, response khác hoặc suy luận từ nghiệp vụ.

Ví dụ tình huống:

```mermaid
flowchart TD
    A[Người dùng A có token hợp lệ] --> B[Gửi GET /orders/ord-B]
    B --> C[API chỉ kiểm tra token và scope]
    C --> D[Truy vấn object theo ID]
    D --> E[Trả đơn hàng của người dùng B]
    E --> F[BOLA / IDOR]
```

Lỗi tương tự xuất hiện khi cập nhật hoặc xóa object, tải tệp đính kèm, xem hóa đơn, đọc lịch sử giao dịch, truy cập bản ghi y tế, hoặc gọi endpoint con thông qua ID của object cha.

## 3. Mô hình hóa quyết định object-level authorization

Một cách mô hình hóa hữu ích là xem quyết định truy cập dựa trên bốn thành phần:

- **Subject:** ai hoặc workload nào đang yêu cầu? Ví dụ `user-184`.
- **Object:** tài nguyên nào được truy cập? Ví dụ đơn hàng `ord-742` thuộc tenant `tenant-red`.
- **Action:** thao tác nào được yêu cầu? Ví dụ `read`, `update`, `delete`, `approve`.
- **Context:** điều kiện nào đang áp dụng? Ví dụ tenant hiện tại, vai trò, quan hệ được phân công, trạng thái đơn hàng, thiết bị hoặc thời điểm.

Quyết định có thể biểu diễn:

```text
allow = policy(subject, action, object, context)
```

Chính sách nên mặc định từ chối nếu không có quy tắc cho phép rõ ràng (deny by default). Không tìm thấy object, không xác định được tenant, membership đã bị thu hồi hoặc policy service gặp lỗi không được tự động chuyển thành cho phép.

Ví dụ một policy:

```text
Subject: user-184
Tenant:  tenant-red
Action:  orders.update
Object:  order ord-742, tenant-red, owner=user-184, status=draft

Decision: ALLOW
Reason: subject belongs to tenant-red, owns the order,
        and the order is still editable.
```

Nếu cùng người dùng yêu cầu sửa đơn hàng thuộc `tenant-blue`, hoặc đơn hàng đã chuyển sang trạng thái `shipped`, kết quả phải là từ chối dù token và scope vẫn hợp lệ.

## 4. Phân biệt RBAC, ABAC và ReBAC

Object-level authorization thường kết hợp nhiều mô hình chính sách:

| Mô hình | Dựa trên | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- | --- |
| RBAC (Role-Based Access Control) | Vai trò được gán cho principal trong một phạm vi. | `tenant-admin` được quản lý thành viên tenant. | Vai trò toàn cục dễ tạo quyền quá rộng; cần xác định rõ vai trò thuộc tenant nào. |
| ABAC (Attribute-Based Access Control) | Thuộc tính subject, object, action và context. | Chỉ cho sửa hồ sơ khi `object.status=draft` và `subject.department=finance`. | Thuộc tính phải có nguồn tin cậy, cập nhật và định nghĩa rõ. |
| ReBAC (Relationship-Based Access Control) | Quan hệ giữa principal và object. | Người tạo, người được chia sẻ hoặc người được phân công có quyền đọc tài liệu. | Quan hệ cần được lưu và kiểm tra nhất quán; tránh bỏ sót quan hệ ở endpoint phụ. |

Ví dụ, một nhân viên có vai trò `editor` trong tenant có thể sửa tài liệu nếu họ là owner hoặc được chia sẻ quyền edit. Vai trò tenant cho phép thực hiện loại hành động; quan hệ với tài liệu xác định object cụ thể nào được sửa.

Không nhất thiết chọn một mô hình duy nhất. RBAC có thể xác định quyền nền, ABAC kiểm tra trạng thái và context, ReBAC kiểm tra quan hệ với object. Dù dùng mô hình nào, quyết định cuối phải được thực thi ở phía server và có thể kiểm thử.

## 5. Tenant boundary là ranh giới bảo mật

Trong hệ thống multi-tenant, tenant đại diện cho một tổ chức, khách hàng, workspace hoặc đơn vị dữ liệu có phạm vi truy cập riêng. Tenant boundary ngăn principal thuộc tenant này truy cập dữ liệu tenant khác nếu không có quyền cross-tenant được phê duyệt.

Một người dùng có thể là thành viên của nhiều tenant. Vì vậy, không nên mặc định một `sub` luôn gắn với một tenant duy nhất. Ứng dụng cần xác định tenant context cho từng request hoặc phiên làm việc và xác minh principal có membership/role phù hợp trong tenant đó.

Ví dụ:

```text
Principal: user-184
Memberships:
  tenant-red:   role=editor
  tenant-blue:  role=viewer

Request context:
  active_tenant = tenant-red
  action = document.update
  object.tenant_id = tenant-red

Decision: tiếp tục kiểm tra quan hệ và trạng thái object.
```

Nếu object thuộc `tenant-blue`, request đang hoạt động trong `tenant-red` phải bị từ chối, trừ khi có một quy trình cross-tenant riêng, rõ ràng và được kiểm toán.

### Tenant context phải đến từ nguồn tin cậy

Không lấy tenant context từ một giá trị tùy ý do client gửi rồi coi đó là sự thật. Các nguồn có thể được dùng sau khi xác minh gồm:

- Claim tenant trong access token được issuer tin cậy phát hành, nếu kiến trúc cấp token theo tenant.
- Tenant đã được người dùng chọn trong phiên và server đã kiểm tra membership.
- Membership/authorization record được tra cứu từ hệ thống tin cậy.
- Workload identity được ánh xạ rõ ràng tới tenant/resource theo policy.

Header như `X-Tenant-ID`, query parameter `tenant` hoặc trường `tenant_id` trong JSON request chỉ là dữ liệu đầu vào. Server phải đối chiếu chúng với danh tính và membership đã xác minh. Nếu client được phép chọn tenant, server phải kiểm tra người dùng có quyền trong tenant được chọn trước khi tạo context.

### Token chứa tenant claim không thay thế mọi kiểm tra

Tenant claim trong access token có thể giúp giới hạn token cho một tenant. Tuy nhiên, membership và quyền có thể thay đổi sau khi token được phát hành. Tùy yêu cầu thu hồi, resource server có thể cần tra membership hiện tại, dùng token ngắn hạn hoặc kiểm tra trạng thái qua cơ chế tập trung. Không giả định một claim cũ luôn phản ánh quyền hiện tại.

## 6. Truy vấn dữ liệu phải giới hạn tenant ngay từ đầu

Một cách giảm nguy cơ BOLA là đưa điều kiện tenant vào truy vấn lấy object, thay vì tải object toàn cục rồi hy vọng một bước kiểm tra sau đó không bị bỏ sót.

Ví dụ truy vấn đọc:

```sql
SELECT order_id, tenant_id, owner_id, status, total
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id;
```

Nếu API còn yêu cầu quan hệ sở hữu:

```sql
SELECT order_id, tenant_id, owner_id, status, total
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :subject_id;
```

Đây là ví dụ minh họa; policy thực tế có thể cho phép owner, editor được chia sẻ, người xử lý hoặc tenant administrator. Điều quan trọng là mọi điều kiện được lấy từ context đã xác minh và policy server-side, không lấy quyền từ trường client tự khai.

### Ghi dữ liệu cũng phải có điều kiện tenant

Không chỉ truy vấn đọc mới cần tenant filter. Update và delete cần giới hạn object theo tenant và quyền:

```sql
UPDATE orders
SET delivery_note = :new_note
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :subject_id
  AND status = 'draft';
```

Sau thao tác, kiểm tra số bản ghi được cập nhật theo hợp đồng nghiệp vụ. Nếu không có bản ghi nào phù hợp, không được thực hiện một truy vấn thứ hai thiếu tenant filter chỉ để “thử lại”. Việc trả 404 hay 403 tùy chính sách chống dò tìm và hợp đồng API.

## 7. Ràng buộc tenant trong mô hình dữ liệu

Thiết kế dữ liệu có thể hỗ trợ tenant isolation bằng các ràng buộc ở database:

- Mỗi object có `tenant_id` bắt buộc.
- Index hỗ trợ truy vấn theo `(tenant_id, object_id)`.
- Foreign key có thể bao gồm tenant để ngăn quan hệ cha-con đi qua tenant khác.
- Unique constraint thường cần xét tenant, ví dụ `(tenant_id, external_reference)` thay vì chỉ `external_reference` nếu giá trị chỉ duy nhất trong tenant.
- Bảng membership liên kết principal với tenant và role/relationship.

Ví dụ ràng buộc quan hệ cùng tenant:

```sql
CREATE TABLE projects (
  tenant_id  VARCHAR(80) NOT NULL,
  project_id VARCHAR(80) NOT NULL,
  name       VARCHAR(200) NOT NULL,
  PRIMARY KEY (tenant_id, project_id)
);

CREATE TABLE tasks (
  tenant_id  VARCHAR(80) NOT NULL,
  task_id    VARCHAR(80) NOT NULL,
  project_id VARCHAR(80) NOT NULL,
  title      VARCHAR(200) NOT NULL,
  PRIMARY KEY (tenant_id, task_id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, project_id)
);
```

Khóa ngoại ghép ngăn task thuộc tenant A tham chiếu project của tenant B. Đây là một lớp bảo vệ dữ liệu; API vẫn phải kiểm tra principal có quyền thao tác task/project đó.

## 8. Object lồng nhau và quan hệ cha-con

Endpoint dạng:

```http
GET /tenants/tenant-red/projects/proj-12/tasks/task-91
```

có nhiều ID mà server phải ràng buộc với nhau. Không đủ nếu chỉ xác minh `tenant-red` là tenant người dùng có thể truy cập và `task-91` tồn tại. Server còn phải xác minh task thuộc project `proj-12`, project thuộc `tenant-red`, và principal có quyền trên task hoặc project theo policy.

Một truy vấn an toàn có thể nối quan hệ cha-con và tenant trong cùng điều kiện:

```sql
SELECT t.task_id, t.title
FROM tasks t
JOIN projects p
  ON p.tenant_id = t.tenant_id
 AND p.project_id = t.project_id
WHERE t.tenant_id = :verified_tenant_id
  AND p.project_id = :project_id
  AND t.task_id = :task_id;
```

Sau đó vẫn kiểm tra quan hệ subject với project/task. Không tin `project_id` hoặc `tenant_id` do client gửi chỉ vì chúng xuất hiện trong URL.

Các đối tượng liên quan như file đính kèm, comment, invoice, export artifact hoặc audit record cũng cần policy riêng hoặc kế thừa rõ ràng từ object cha. Nếu quyền kế thừa thay đổi, cần xác định hành vi của object con và cache authorization.

## 9. Danh sách, tìm kiếm, phân trang và bulk operations

BOLA không chỉ xuất hiện khi lấy một object theo ID. API list/search có thể làm lộ dữ liệu nếu thiếu tenant filter hoặc chỉ lọc ở giao diện.

Kiểm tra các trường hợp:

- `GET /orders` chỉ trả object thuộc tenant context và principal có quyền đọc.
- Search/filter không cho phép bỏ qua tenant bằng điều kiện OR hoặc filter do client gửi.
- Pagination count, aggregate, facet và thống kê không tính dữ liệu tenant khác.
- Export/CSV/PDF chỉ bao gồm object mà principal được phép xem tại thời điểm tạo export.
- Bulk update/delete kiểm tra quyền trên từng object hoặc trên tập object được policy cho phép; không coi quyền trên object đầu tiên là quyền trên toàn bộ danh sách.
- Batch endpoint không trả một phần dữ liệu nhạy cảm của object bị từ chối qua error detail hoặc kết quả từng phần.

Ví dụ, request `POST /orders/bulk-cancel` gửi 50 order ID. Server phải xác định mỗi order có thuộc tenant hiện tại và principal có quyền hủy ở trạng thái hiện tại không. Nếu policy yêu cầu thao tác nguyên tử, toàn bộ batch phải bị từ chối khi có object không hợp lệ; nếu cho phép partial success, response cần chỉ rõ kết quả mà không tiết lộ object ngoài phạm vi.

## 10. Kiểm soát tenant tại nhiều lớp hệ thống

Tenant isolation không nên chỉ phụ thuộc vào một đoạn code ở controller. Có thể kết hợp nhiều lớp:

1. **API boundary:** xác minh token, tạo principal và tenant context đã xác minh.
2. **Policy layer:** quyết định subject-action-object-context, mặc định deny.
3. **Data access layer:** mọi truy vấn đọc/ghi có tenant predicate hoặc đi qua repository/service bảo đảm isolation.
4. **Database:** row-level security (RLS), schema/database tách biệt hoặc ràng buộc khóa/foreign key khi phù hợp.
5. **Cache/search/index:** tenant nằm trong partition/key/filter và mọi truy vấn đều có tenant constraint.
6. **Async processing:** job giữ lại principal/tenant context có nguồn tin cậy và kiểm tra lại quyền khi thực thi.
7. **Observability:** audit ghi tenant, subject, action, object và quyết định mà không lộ token hoặc dữ liệu nhạy cảm.

### Row-level security là lớp phòng thủ bổ sung

Một số database hỗ trợ row-level security để database tự áp dụng policy theo session/connection context. Cách này có thể giảm nguy cơ truy vấn ứng dụng quên tenant predicate, nhưng cần thiết kế cẩn thận:

- Context tenant phải được thiết lập từ principal đã xác minh, không lấy trực tiếp từ request header.
- Connection pool phải xóa/reset session context khi trả connection để tránh tenant trước rò sang request sau.
- Không dùng database role có quyền bypass policy cho đường request thông thường.
- Kiểm thử cả truy vấn trực tiếp, stored procedure, background job và đường quản trị.
- RLS không thay thế object-level authorization theo owner/relationship/action.

Nếu dùng schema hoặc database riêng cho từng tenant, vẫn phải xác minh tenant routing và credential. Việc chọn nhầm database/schema có thể gây rò dữ liệu tương tự truy vấn thiếu filter.

## 11. Cache, search index và dữ liệu dẫn xuất

Cache thường tạo ra lỗi cross-tenant nếu key không chứa tenant hoặc subject context. Ví dụ cache chỉ theo `order_id` có thể trả kết quả được tạo trong ngữ cảnh tenant A cho request từ tenant B nếu ID hoặc key bị trùng.

Nguyên tắc:

- Cache key nên chứa tenant và các yếu tố authorization cần thiết, ví dụ `tenant_id:object_id`.
- Nếu quyền phụ thuộc subject/role/relationship, cache kết quả cần ràng buộc với principal hoặc policy version; hoặc chỉ cache dữ liệu rồi kiểm tra authorization lại trước khi trả.
- Khi membership, ownership hoặc sharing thay đổi, invalidate cache phù hợp.
- Search index phải lọc tenant ở server-side; không dựa vào client gửi filter tenant.
- Export, report, thumbnail, attachment URL và object storage key cũng cần kiểm tra tenant/authorization.
- Signed URL nên có thời hạn ngắn, phạm vi object cụ thể và không được phát hành trước khi kiểm tra quyền.

Không dùng một cache hit làm bằng chứng rằng người dùng hiện tại vẫn có quyền. Cache có thể cũ hơn membership hoặc policy mới.

## 12. Background jobs, event và service-to-service

Một request có thể tạo background job để xuất dữ liệu, gửi email hoặc xử lý đơn hàng. Job chạy sau khi request kết thúc nên cần mang context có nguồn tin cậy:

- Tenant ID đã được server xác minh.
- Subject/actor hoặc workload principal khởi tạo job.
- Object IDs và hành động được yêu cầu.
- Correlation/request ID và thời điểm tạo.
- Policy hoặc authorization snapshot nếu nghiệp vụ yêu cầu.

Không tin payload queue chỉ vì message đến từ broker. Chỉ workload được xác thực mới được publish/consume; message cần integrity và schema validation. Khi job chạy, cân nhắc kiểm tra lại membership, object ownership và trạng thái hiện tại. Nếu quyền đã bị thu hồi sau khi enqueue, job không nên tiếp tục thực hiện một hành động nhạy cảm dựa trên quyền cũ trừ khi chính sách nghiệp vụ cho phép rõ ràng.

Service account không được dùng như cách bỏ qua tenant boundary. Một service có quyền đọc nhiều tenant phải có policy service-level riêng, phạm vi dữ liệu được xác định và audit đầy đủ. Không cấp quyền cross-tenant rộng cho mọi worker chỉ vì chúng chạy trong cùng cluster.

## 13. Tenant switching và người dùng thuộc nhiều tenant

Người dùng có thể chuyển giữa workspace hoặc tổ chức. Khi chuyển tenant:

1. Client yêu cầu chọn tenant mà người dùng muốn hoạt động.
2. Server kiểm tra membership hiện tại và trạng thái tenant.
3. Server cập nhật session context hoặc thực hiện authorization/token flow phù hợp với kiến trúc.
4. Mọi request tiếp theo dùng tenant context đã được xác minh; không tin một header mới mà không kiểm tra.
5. Cache, query context và background job phải dùng tenant context mới một cách tách biệt.

Nếu access token được cấp theo tenant, có thể cần lấy token mới cho tenant được chọn. Nếu token có thể đại diện nhiều tenant, API vẫn phải xác định tenant hoạt động và kiểm tra membership trên mỗi thao tác theo policy. Không để tab trình duyệt hoặc process CLI dùng chung trạng thái tenant theo cách có thể làm request của tenant A chạy dưới context tenant B.

## 14. Quyền quản trị và truy cập cross-tenant

Một số hệ thống cần nhân viên hỗ trợ hoặc quản trị viên nền tảng truy cập dữ liệu nhiều tenant. Đây là quyền đặc biệt, không nên biến thành ngoại lệ ngầm cho mọi endpoint.

Một quy trình cross-tenant được kiểm soát có thể yêu cầu:

- Vai trò support/admin riêng, được cấp qua quy trình phê duyệt.
- Lý do truy cập hoặc ticket hỗ trợ gắn với hành động.
- Step-up authentication cho thao tác nhạy cảm.
- Phạm vi tenant/object và thời hạn quyền cụ thể.
- Audit log bất biến hoặc có kiểm soát sửa đổi, ghi rõ actor, subject được hỗ trợ, tenant, object, action và kết quả.
- Cảnh báo hoặc thông báo cho tenant theo chính sách.
- Cơ chế break-glass có thời hạn, giám sát và hậu kiểm.

Không dùng một `is_admin=true` chung để bỏ qua mọi object/tenant check. Quyền quản trị cũng cần policy xác định rõ loại thao tác và tài nguyên được phép truy cập.

## 15. Trả lỗi mà không tiết lộ object ngoài phạm vi

Khi object không tồn tại và khi object tồn tại nhưng caller không có quyền, API có thể chọn response giống nhau để giảm khả năng dò ID. Ví dụ, trả `404 Not Found` cho cả hai trường hợp. Một số API chọn `403 Forbidden` khi muốn thể hiện caller đã xác thực nhưng thiếu quyền. Lựa chọn cần nhất quán với threat model và hợp đồng API.

Dù chọn mã nào:

- Không trả nội dung, tên, owner, tenant hoặc trạng thái của object bị từ chối.
- Không để error message hoặc validation detail tiết lộ object thuộc tenant khác.
- Không trả count/aggregate có thể suy ra dữ liệu tenant khác.
- Audit nội bộ có thể ghi lý do chi tiết với quyền truy cập log phù hợp.
- Tránh khác biệt thời gian phản hồi quá rõ nếu có thể bị khai thác để dò object.

Ẩn ID hoặc trả 404 không thay thế authorization. Mục tiêu là vừa từ chối truy cập vừa hạn chế thông tin rò rỉ.

## 16. Ví dụ hoàn chỉnh: đọc và cập nhật tài liệu trong workspace

Một người dùng có vai trò `editor` ở `tenant-red`, được chia sẻ quyền sửa tài liệu `doc-17`. Họ gửi:

```http
PATCH /api/tenants/tenant-red/documents/doc-17
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "title": "Kế hoạch quý mới"
}
```

Server cần:

1. Xác minh access token dành cho Documents API.
2. Xác định subject từ token đã xác minh.
3. Kiểm tra người dùng còn là thành viên `tenant-red` và tenant đang hoạt động.
4. Tải document theo cả `tenant_id` và `document_id`.
5. Kiểm tra quan hệ chia sẻ của người dùng có quyền `edit`.
6. Kiểm tra document chưa bị khóa hoặc chuyển sang trạng thái chỉ đọc.
7. Thực hiện update trong transaction với tenant predicate vẫn được áp dụng.
8. Ghi audit event gồm subject, tenant, document, action và kết quả.

Nếu người dùng thay URL thành `/tenants/tenant-blue/documents/doc-17`, server kiểm tra membership và tenant boundary rồi từ chối. Nếu họ giữ tenant-red nhưng thay `doc-17` thành ID của tài liệu không được chia sẻ, object-level policy từ chối. Có token hợp lệ và scope `documents.write` không làm hai kiểm tra này biến mất.

## 17. Kiểm thử object-level authorization và tenant isolation

Kiểm thử cần bao gồm cả trường hợp được phép và bị từ chối. Chỉ kiểm tra happy path không phát hiện được BOLA.

| Chủ thể | Tenant context | Object | Kết quả mong đợi |
| --- | --- | --- | --- |
| User A | tenant-red | Object A thuộc tenant-red, User A là owner | Cho phép nếu action phù hợp. |
| User A | tenant-red | Object B thuộc tenant-red, User A không có quan hệ/quyền | Từ chối. |
| User A | tenant-red | Object C thuộc tenant-blue | Từ chối, không tiết lộ dữ liệu. |
| User A | tenant-blue sau khi xác minh membership | Object C thuộc tenant-blue, User A có quyền | Cho phép nếu action phù hợp. |
| User A | tenant-red | Object ID không tồn tại | Từ chối theo response policy đã chọn. |
| User A | tenant-red | Object A nhưng trạng thái không cho phép update | Từ chối theo business policy. |
| Service worker | tenant-red | Object tenant-blue | Từ chối nếu workload không có cross-tenant grant rõ ràng. |

Các nhóm kiểm thử nên bao gồm:

- Thay ID trong path, query, body và nested resource.
- Đọc, tạo, cập nhật, xóa, export, download và bulk operation.
- List/search, count, filter, pagination và aggregate.
- GraphQL resolver, batch loader và endpoint nội bộ.
- Tenant switching, nhiều tab, nhiều process và cache.
- Background job chạy sau khi membership hoặc quyền đã thay đổi.
- Header tenant giả mạo, token sai audience và token thiếu scope.
- Role admin/support và quy trình break-glass.

Nên có kiểm thử âm tự động cho mọi endpoint thao tác object. Dùng dữ liệu của ít nhất hai tenant và nhiều principal để xác minh không có đường đọc/ghi chéo.

## 18. Checklist triển khai

- [ ] Xác minh access token, issuer, audience, thời hạn và sender constraint trước khi authorization.
- [ ] Tách scope/role chức năng khỏi quyền trên object cụ thể.
- [ ] Mô hình hóa quyết định theo subject, action, object và context; mặc định deny.
- [ ] Xác định tenant context từ claim/phiên/membership đã xác minh, không tin header hoặc body tùy ý.
- [ ] Kiểm tra membership và tenant status trước khi truy cập object.
- [ ] Đưa `tenant_id` vào mọi truy vấn đọc, cập nhật, xóa và truy vấn quan hệ.
- [ ] Kiểm tra owner, relationship, role và trạng thái object theo policy.
- [ ] Ràng buộc quan hệ cha-con và foreign key để tránh object nối sang tenant khác.
- [ ] Bảo vệ list/search/count/export/bulk/GraphQL/attachment và signed URL.
- [ ] Cô lập cache, search index, background job và message theo tenant.
- [ ] Dùng RLS/schema/database isolation như lớp phòng thủ bổ sung khi phù hợp.
- [ ] Có quy trình cross-tenant admin/break-glass được phê duyệt, giới hạn và audit.
- [ ] Trả lỗi nhất quán, không tiết lộ object hoặc dữ liệu tenant khác.
- [ ] Kiểm thử âm BOLA/IDOR và cross-tenant cho mọi thao tác object.
- [ ] Audit quyết định truy cập mà không ghi access token hoặc dữ liệu nhạy cảm không cần thiết.

Object-level authorization bảo đảm principal chỉ thao tác trên những object mà họ được phép truy cập. Tenant boundary giới hạn object vào đúng phạm vi tổ chức. Khi hai lớp này được kiểm tra xuyên suốt API, truy vấn dữ liệu, cache, job nền và dịch vụ downstream, một access token hợp lệ sẽ không trở thành quyền truy cập mọi object trong hệ thống.
