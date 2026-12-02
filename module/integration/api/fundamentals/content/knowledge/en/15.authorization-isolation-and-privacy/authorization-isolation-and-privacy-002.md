# Kiểm tra quyền đối với từng thao tác và từng tài nguyên

Một ứng dụng gọi được API `GET /v1/orders/ord_2048` chưa có nghĩa ứng dụng đó **được phép xem đơn hàng `ord_2048`**. Tương tự, người dùng có quyền xem đơn chưa chắc có quyền sửa địa chỉ, hoàn tiền hoặc hủy đơn; người quản trị một tổ chức cũng không tự nhiên có quyền truy cập dữ liệu của tổ chức khác.

**Phân quyền phải được quyết định cho từng thao tác trên từng tài nguyên trong ngữ cảnh hiện tại.** Kiểm tra token hợp lệ hay kiểm tra vai trò chung ở đầu endpoint chỉ giải đáp một phần. Nếu bỏ qua danh tính tài nguyên, quyền sở hữu, tenant, quan hệ giữa các đối tượng, phạm vi trường dữ liệu và trạng thái nghiệp vụ, API rất dễ lộ dữ liệu hoặc cho phép thao tác trái quyền.

Bài học thuộc chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** của module `INTEGRATION_API_FUNDAMENTALS`. Trong cách nhìn API như **hợp đồng giao tiếp giữa các hệ thống**, chúng ta sẽ xây dựng mô hình xác thực và phân quyền, thực hành kiểm tra ở cấp resource và operation, thiết kế lỗi đúng HTTP, tránh lộ dữ liệu qua list/query/cache, đồng thời cân nhắc hiệu năng, độ tin cậy, kiểm thử và khả năng mở rộng chính sách.

Ví dụ trong bài là một API quản lý đơn hàng đa tổ chức (**multi-tenant**), với các vai trò và quy tắc giả định phục vụ học tập. Những quyền cụ thể chỉ có hiệu lực khi hệ thống thật **định nghĩa và thực thi** chúng.

Sau bài học, bạn có thể:

- Phân biệt **authentication** (xác thực danh tính) với **authorization** (quyết định quyền), cũng như scope và quyền trên một tài nguyên cụ thể.
- Mô hình hóa quyết định quyền theo **chủ thể, thao tác, tài nguyên và ngữ cảnh**.
- Nhận biết lỗi **Broken Object Level Authorization (BOLA)**, **IDOR**, thiếu phân quyền chức năng và lỗi field-level authorization.
- Thiết kế kiểm tra quyền cho GET theo ID, collection, create, update, delete, workflow action, bulk và async job.
- Xử lý `401`, `403` và `404` nhất quán mà không tiết lộ tài nguyên nhạy cảm.
- Kết hợp quyền với tenant isolation, optimistic concurrency, audit, cache và contract tests.

## 1. Nguyên tắc trung tâm: quyền không thuộc riêng endpoint

Giả sử API có các route:

```http
GET    /v1/orders
GET    /v1/orders/{orderId}
POST   /v1/orders
PATCH  /v1/orders/{orderId}
POST   /v1/orders/{orderId}/cancel
POST   /v1/orders/{orderId}/refunds
```

Một cách kiểm tra sơ sài là “đã đăng nhập thì được GET, có role `operator` thì được PATCH”. Nhưng cùng một route có thể được gọi với những `orderId` thuộc **các tenant khác nhau**, hoặc bởi những người có **quan hệ khác nhau với đơn hàng**.

Ví dụ:

- **Khách hàng A** có thể xem đơn của chính mình, nhưng không được xem đơn của khách hàng B chỉ bằng cách đổi ID trong URL.
- **Nhân viên hỗ trợ** có thể xem trạng thái một đơn trong tenant mình đang phục vụ, nhưng không nhất thiết được xem toàn bộ dữ liệu thanh toán hoặc địa chỉ riêng tư.
- **Nhân viên tài chính** có thể tạo hoàn tiền nếu có quyền liên quan, theo hạn mức và trạng thái đơn.
- **Quản trị viên tenant A** không tự nhiên được đọc đơn của tenant B.
- **Dịch vụ background** có thể cần quyền xử lý một job cụ thể; token dịch vụ không nên đồng nghĩa toàn quyền tới mọi đơn.

Quyết định đúng không chỉ là:

```text
allow = isAuthenticated(actor)
```

mà gần với:

```text
allow = policy(
  subject,        // ai đang thực hiện, thay mặt ai?
  action,         // đọc, sửa, hủy, hoàn tiền, xuất dữ liệu...?
  resource,       // tài nguyên cụ thể nào và thuộc ai?
  context         // tenant, quyền, quan hệ, trạng thái, thời điểm...
)
```

**Nguyên tắc:** cho phép **đúng thao tác, trên đúng tài nguyên, với đúng điều kiện**; từ chối các trường hợp chưa được cấp quyền theo mặc định.

## 2. Authentication, authorization, scope và ownership khác nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ | Điều không tự bảo đảm |
|---|---|---|---|
| **Authentication** | Caller là ai? | Token hợp lệ cho `user_17` | User được xem mọi đơn |
| **Authorization** | Caller được làm gì trong ngữ cảnh này? | `user_17` được xem đơn `ord_2048` | Token sẽ còn hợp lệ mãi |
| **OAuth scope/permission** | Credential được cấp phạm vi khả năng gì? | `orders:read` | Mọi đơn đều thuộc quyền caller |
| **Role** | Caller có tập trách nhiệm nào? | `support_agent`, `finance_operator` | Cùng role được xem mọi tenant |
| **Ownership/relationship** | Caller có quan hệ gì với resource? | `order.customerId = user_17` | Có quyền thực hiện mọi action |
| **Tenant isolation** | Dữ liệu thuộc vùng tổ chức nào? | `order.tenantId = tenant_A` | Hai user trong tenant cùng quyền |
| **Business state** | Thao tác còn hợp lệ ở trạng thái nào? | Chỉ hủy khi `status = draft` | Một user có role được bỏ qua state |

Token mang `orders:read` nói rằng credential có phạm vi đọc đơn, nhưng **không chỉ ra đơn nào**. Nếu server chỉ kiểm tra scope rồi đọc `orders/{orderId}` theo ID toàn cục, đây có thể là lỗi phân quyền ở cấp object.

### Cơ chế kiểm tra nhiều tầng

```mermaid
flowchart TD
    A["Request tới API"] --> B{"Đã xác thực<br/>theo hợp đồng?"}
    B -->|Không| C["401 / cơ chế challenge phù hợp"]
    B -->|Có| D{"Credential có phạm vi<br/>gọi thao tác này?"}
    D -->|Không| E["403 hoặc chính sách che tồn tại"]
    D -->|Có| F["Tải resource trong scope<br/>tenant/quyền được phép"]
    F --> G{"Resource tồn tại và<br/>caller có quan hệ phù hợp?"}
    G -->|Không| H["403 / 404 theo chính sách"]
    G -->|Có| I{"State và thuộc tính<br/>cho phép operation?"}
    I -->|Không| J["403 / 409 hoặc lỗi phù hợp"]
    I -->|Có| K["Cho phép xử lý<br/>với field-level controls"]
```

Sơ đồ tách các câu hỏi để dễ học. Trong triển khai, cần phối hợp thứ tự kiểm tra để **không tiết lộ tồn tại** của tài nguyên và tránh điều kiện đua khi dữ liệu thay đổi.

## 3. Mô hình chủ thể – hành động – tài nguyên – ngữ cảnh

Một mô hình chính sách thực tế có thể xem xét bốn nhóm dữ liệu:

**Chủ thể (`subject`):** `userId`, `clientId`, tenant đang chọn, role, phạm vi token, tư cách thành viên còn hiệu lực, thuộc tính của tài khoản và khả năng được ủy quyền.

**Hành động (`action`):** `orders.read`, `orders.create`, `orders.changeAddress`, `orders.cancel`, `refunds.create`, `orders.export`. Tên action nên thể hiện **ý nghĩa nghiệp vụ**, không chỉ tên HTTP method.

**Tài nguyên (`resource`):** ID cụ thể, `tenantId`, `customerId`, trạng thái, mức nhạy cảm, quan hệ cha/con, số tiền, phiên bản, các thuộc tính chi phối quyền.

**Ngữ cảnh (`context`):** thời điểm, trạng thái giao dịch, kênh xác thực, phạm vi ủy quyền, quan hệ hỗ trợ đang hoạt động, hạn mức tài chính, loại thiết bị khi policy thực sự cần.

Ví dụ chính sách giả định:

> Nhân viên chăm sóc khách hàng thuộc tenant A có quyền `orders.read` đối với đơn thuộc tenant A nếu được phân công hồ sơ hỗ trợ tương ứng; họ không tự động có quyền `refunds.create`. Khách hàng là chủ đơn được `orders.cancel` khi đơn còn ở `draft` và không có ràng buộc khác.

### Bảng quyết định minh họa

| Subject | Action | Resource | Điều kiện thêm | Kết quả |
|---|---|---|---|---|
| Khách hàng `u17` | `orders.read` | Đơn của `u17` trong tenant A | Thành viên hợp lệ | Allow |
| Khách hàng `u17` | `orders.read` | Đơn của `u28` trong tenant A | Không có ủy quyền | Deny |
| Khách hàng `u17` | `orders.read` | Đơn bất kỳ của tenant B | Sai tenant | Deny |
| Khách hàng `u17` | `orders.cancel` | Đơn của mình | `status = draft` và chính sách cho phép | Allow |
| Khách hàng `u17` | `refunds.create` | Đơn của mình | Không có quyền hoàn tiền | Deny |
| Hỗ trợ tenant A | `orders.read` | Đơn tenant A | Được phân công case | Allow phần dữ liệu phù hợp |
| Hỗ trợ tenant A | `orders.read` | Đơn tenant B | Không có quan hệ | Deny |
| Tài chính tenant A | `refunds.create` | Đơn tenant A | Có quyền, trong hạn mức, state hợp lệ | Allow |
| Quản trị tenant A | `orders.read` | Đơn tenant B | Không có thỏa thuận liên tenant | Deny |

**Phủ định mặc định** là lựa chọn an toàn: nếu không có quy tắc cho phép khớp, không thực hiện thao tác. Chỉ “không tìm thấy quy tắc deny” không đủ để allow.

## 4. Phân quyền ở từng operation, không dựa duy nhất vào HTTP method

HTTP method mô tả **ngữ nghĩa giao thức**, không phải quyền nghiệp vụ.

| Endpoint minh họa | Quyền cần kiểm tra | Dữ liệu cụ thể ảnh hưởng |
|---|---|---|
| `GET /orders/{id}` | `orders.read` | Tenant, chủ đơn, phân công hỗ trợ, field sensitivity |
| `GET /orders` | `orders.list` | Phạm vi tổ chức, quyền với từng item và cột kết quả |
| `POST /orders` | `orders.create` | Tenant tạo, customer được tạo thay, line item liên kết |
| `PATCH /orders/{id}` | Quyền theo **trường/hành động** | Địa chỉ, ghi chú, status, amount, ownership |
| `DELETE /orders/{id}` | `orders.delete` | Điều kiện giữ hồ sơ, retention, trạng thái |
| `POST /orders/{id}/cancel` | `orders.cancel` | Chủ đơn/nhân viên được ủy quyền, trạng thái |
| `POST /orders/{id}/refunds` | `refunds.create` | Tenant, actor, amount, approval threshold |
| `GET /orders/{id}/audit` | `orders.audit.read` | Quyền với audit có dữ liệu nhạy cảm |
| `GET /orders/{id}/invoice` | `invoices.read` | Quan hệ với invoice cụ thể, tenant và quyền tải |

**Có quyền PATCH** không nên đồng nghĩa có quyền sửa mọi trường. **Có quyền gọi POST** không đồng nghĩa có thể tạo action hoàn tiền. Ngay cả khi một endpoint dùng chung method, policy phải phân biệt **hành vi nghiệp vụ**.

### Quyền trên chức năng và quyền trên object

Hai lớp lỗi khác nhau:

- **Broken Function Level Authorization (BFLA):** caller truy cập được chức năng không được phép, ví dụ khách hàng gọi `POST /admin/reconcile` chỉ vì endpoint chưa có policy.
- **Broken Object Level Authorization (BOLA):** caller có quyền gọi chức năng đọc đơn nhưng thay `orderId` để đọc đơn không thuộc quyền mình.

Một API cần chặn **cả hai**. Kiểm tra role ở router giúp hạn chế BFLA nhưng **không thay thế** kiểm tra object ở service/data-access layer.

## 5. BOLA/IDOR: đổi ID trong URL không được đổi quyền

Giả sử `u17` có quyền xem đơn `ord_2048`. Request hợp lệ:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Authorization: Bearer <valid-user-token>
Accept: application/json
```

Một client có thể tự thay URL thành:

```http
GET /v1/orders/ord_9999 HTTP/1.1
Authorization: Bearer <same-valid-user-token>
Accept: application/json
```

Nếu `ord_9999` là đơn của người khác, **token vẫn hợp lệ nhưng quyền đọc tài nguyên này không hợp lệ**. Server phải từ chối theo chính sách. Kể cả ID là UUID khó đoán, nó **không phải cơ chế phân quyền**; ID có thể bị lộ qua log, link, email, cache hay tích hợp bên thứ ba.

### Anti-pattern: chỉ kiểm tra quyền cấp route

```typescript
// SAI: kiểm tra vai trò rồi đọc order theo ID toàn hệ thống.
async function getOrder(request: Request) {
  const actor = authenticate(request);
  if (!actor.scopes.includes("orders:read")) {
    throw forbidden();
  }

  return database.orders.findById(request.params.orderId);
}
```

Vấn đề: `orders:read` không cho biết `orderId` đó có thuộc **tenant** hoặc **quyền của actor** hay không.

### Cách tiếp cận an toàn hơn

```typescript
// Pseudocode: kiểm tra scope + tải theo tenant + quan hệ object.
async function getOrder(request: Request) {
  const actor = authenticate(request);
  requireScope(actor, "orders:read");

  const order = await database.orders.findOne({
    id: request.params.orderId,
    tenantId: actor.activeTenantId
  });

  if (!order) {
    throw notFound(); // Policy che tồn tại ngoài tenant.
  }

  authorize(actor, "orders.read", order);
  return projectAllowedFields(actor, order);
}
```

Đoạn code là **mô hình thiết kế**; còn thiếu validation token, chuẩn xử lý lỗi, tính hiệu lực membership, SQL parameterization và nhiều vấn đề vận hành. Điểm chính là **tài nguyên được định vị và kiểm tra trong phạm vi cho phép**, sau đó chỉ trả các trường caller được xem.

### Vì sao phải kiểm tra quan hệ ngay cả trong cùng tenant?

Trong một tổ chức có nhiều nhóm, một nhân viên chỉ được phân công case của khách hàng A. Chỉ thêm điều kiện `tenant_id = :tenantId` không ngăn nhân viên này đọc đơn của khách hàng B **cùng tenant** nếu chính sách yêu cầu assignment. Tenant isolation là **ranh giới tối thiểu**, không phải toàn bộ object authorization.

## 6. Tenant isolation: không tin tenantId do client tự khai báo

Giả sử server xác thực token của một user đang hoạt động trong tenant A. Request:

```http
GET /v1/orders?tenantId=tenant_B HTTP/1.1
Authorization: Bearer <token-of-tenant-A>
```

Server không được dùng `tenantId` từ query như nguồn quyền. Giá trị trong URL/body là **đầu vào chưa đáng tin cậy**, dù có thể có ích để xác định resource mà caller muốn truy cập.

### Truy vấn gắn tenant ở phía server

Một câu truy vấn minh họa:

```sql
SELECT id, customer_id, status, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` phải được lấy từ **membership/tenant context đã kiểm chứng**, không đọc nguyên `request.query.tenantId`. Các giá trị query phải được bind qua driver/ORM; không nối trực tiếp vào SQL.

Với list:

```sql
SELECT id, customer_id, status, created_at
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND customer_id = :authorized_customer_id
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Đây là ví dụ cho quyền “chỉ xem đơn của chính mình”. Nếu nhân viên hỗ trợ được xem các đơn được phân công, query cần thay hoặc bổ sung **điều kiện assignment chính xác**.

### Thành viên của nhiều tenant

Một user có thể thuộc cả tenant A và B. Không nên mặc định cho mọi request xem dữ liệu của cả hai tenant chỉ vì token có một danh sách tenant:

1. Caller chọn **active tenant** theo cơ chế đã công bố.
2. Server kiểm tra caller **còn membership hợp lệ** và quyền trong tenant đó.
3. Resource phải thuộc đúng tenant đang truy cập, trừ khi có policy cross-tenant rõ ràng.
4. Cache, cursor, audit và quota cũng cần gắn tenant context phù hợp.

Tenant ID trong URI như `/tenants/tenant_A/orders/ord_2048` **không tự chứng minh** caller thuộc tenant A. Nó là một yếu tố định tuyến/định danh cần được kiểm chứng.

## 7. Collection endpoints phải trả đúng tập tài nguyên được phép

API có thể kiểm tra quyền rất tốt cho `GET /orders/{id}`, nhưng lại quên lọc quyền ở `GET /orders`. Kết quả list có thể chứa tên khách hàng, trạng thái đơn hoặc giá trị thanh toán của người không thuộc quyền caller.

**Quy tắc:** phân quyền collection không chỉ là “caller được gọi endpoint list”, mà còn là **tập item và field nào được phép xuất hiện**.

### Lọc quyền trước khi phân trang

**Không nên:**

1. Truy vấn 100 đơn toàn tenant.
2. Áp dụng `LIMIT 20`.
3. Lọc bằng code để giữ các đơn caller được xem.
4. Trả 3 item và nói “hết trang”.

Cách này có thể khiến pagination sai, số lượng trang thay đổi khó đoán và tiết lộ gián tiếp mức độ tồn tại của dữ liệu không được xem. Đúng hơn là:

- Đưa **tenant và predicate phân quyền** vào điều kiện lấy dữ liệu khi có thể.
- Sắp xếp, phân trang trên **tập đã được giới hạn quyền**.
- Nếu policy cần kiểm tra phức tạp từng item, dùng chiến lược bảo đảm không lộ dữ liệu, cursor/hasMore hợp lệ và tránh trả count trái quyền.
- Không trả dữ liệu thô rồi kỳ vọng frontend tự ẩn item.

```mermaid
flowchart LR
  A["Subject + active tenant"] --> B["Xác lập authorized data scope"]
  B --> C["Áp filter request chỉ trên data scope"]
  C --> D["Sort theo hợp đồng"]
  D --> E["Pagination trên tập đã được phép"]
  E --> F["Field-level projection"]
  F --> G["Response / cursor gắn scope"]
```

Sơ đồ nêu trình tự logic; database có thể thực hiện tối ưu nhiều bước trong một câu SQL nhưng **kết quả phải tương đương** tập dữ liệu đã được giới hạn quyền.

### Count, aggregate, search và autocomplete cũng phải giới hạn quyền

Không chỉ `items`: những giá trị như `totalCount`, tổng doanh thu, số khách hàng có đơn, facets và gợi ý tìm kiếm có thể làm lộ thông tin. Ví dụ user được xem 10 đơn nhưng `totalCount: 120000` tính trên cả tenant là một loại **rò rỉ thống kê** nếu user không có quyền biết con số đó.

Truy vấn tìm kiếm, index ngoài, cache và hệ thống phân tích cũng cần scope tương đương, hoặc có chính sách tiết lộ aggregate **được phê duyệt rõ ràng**.

### Cursor cần chứa hoặc ràng buộc đúng phạm vi

Cursor do server phát không tự cho client quyền mới. Nếu client đổi tenant, vai trò hay quyền trong lúc đang phân trang, server cần xác minh cursor **còn hợp lệ với subject/tenant/filter/sort hoặc snapshot policy**. Không cho sử dụng cursor thuộc tenant B chỉ vì token cursor có chữ ký hợp lệ.

## 8. Tạo tài nguyên: kiểm tra quyền với cha, quan hệ và trường được gán

Không phải chỉ **resource đã tồn tại** mới cần kiểm tra. Khi `POST` tạo đơn:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "tenantId": "tenant_B",
  "customerId": "u28",
  "items": [{"sku":"SKU-51","quantity":2}]
}
```

Nếu caller đang ở tenant A, server **không** được tin `tenantId: tenant_B` do client gửi. Cần xác định tenant tạo từ ngữ cảnh tin cậy hoặc kiểm tra rõ quyền tạo thay mặt tenant được chỉ định.

Đối với `customerId`, server phải kiểm tra:

- Caller có được tạo đơn cho customer này không?
- Customer có thuộc tenant/quan hệ cho phép không?
- Các sản phẩm, giá, địa chỉ, mã khuyến mại hoặc phương thức thanh toán tham chiếu có hợp lệ và có quyền truy cập không?
- Những trường như `createdBy`, `tenantId`, `status`, `totalAmount` thuộc quyền client cung cấp hay server tính?

### Không cho client gán thuộc tính hệ thống

**Ví dụ nguy hiểm:**

```json
{
  "tenantId": "tenant_B",
  "createdBy": "admin",
  "status": "paid",
  "totalAmount": 1,
  "isApproved": true
}
```

Schema JSON có thể parse được nhưng không có nghĩa caller được quyền **đặt những trường đó**. Hãy sử dụng DTO đầu vào với các trường cho phép, gán metadata hệ thống ở server và validate quan hệ resource liên quan.

### Tạo subresource cũng cần kiểm tra cha

`POST /orders/{id}/refunds` yêu cầu không chỉ `refunds.create`, mà còn xác minh:

- Đơn `{id}` thuộc scope được phép.
- Actor được tạo hoàn tiền cho **chính đơn** này.
- Đơn, khoản thanh toán và giao dịch cần hoàn tiền thuộc quan hệ hợp lệ.
- Trạng thái, thời hạn, hạn mức và số tiền còn hoàn cho phép.
- Không có thao tác lặp gây hoàn tiền đôi.

ID trong URL chỉ định **đối tượng mục tiêu**, không phải bằng chứng rằng actor được quyền với nó.

## 9. Đọc và sửa từng trường: field-level authorization

Ngay cả khi được xem resource, user có thể **không được xem mọi thuộc tính**. Và người được sửa ghi chú chưa chắc được sửa số tiền.

Giả sử bản nội bộ chứa:

```json
{
  "id": "ord_2048",
  "tenantId": "tenant_A",
  "customerId": "u17",
  "status": "draft",
  "shippingAddress": {"city":"Hà Nội","street":"12 Lê Lợi"},
  "paymentTokenReference": "paytok_internal_123",
  "fraudRiskScore": 0.82,
  "internalNote": "High-risk review",
  "totalAmount": 250000
}
```

Một customer có thể chỉ được xem `id`, `status`, phần địa chỉ của chính mình và tổng tiền. Không được trả toàn bộ object rồi “ẩn bằng CSS” trên frontend.

### Bảng cấp trường minh họa

| Trường | Customer chủ đơn | Support được phân công | Finance | Mục tiêu kiểm soát |
|---|---|---|---|---|
| `id`, `status` | Đọc | Đọc | Đọc | Công khai trong phạm vi đơn |
| `shippingAddress` | Đọc, sửa khi draft | Chỉ đọc nếu case cần | Không mặc định | Dữ liệu cá nhân |
| `customerNote` | Đọc, sửa theo state | Có thể đọc/sửa tùy policy | Không cần | Giới hạn mục đích |
| `totalAmount` | Đọc | Đọc | Đọc | Không cho ghi trực tiếp |
| `fraudRiskScore` | Không | Không mặc định | Chỉ nếu quyền đặc biệt | Dữ liệu nhạy cảm |
| `internalNote` | Không | Có thể theo case | Không mặc định | Dữ liệu nội bộ |
| `paymentTokenReference` | Không | Không | Không hoặc masked | Bí mật/kỹ thuật thanh toán |

Đây là **ma trận giả định**. Quan trọng là **quyền đọc khác quyền ghi** và có thể khác theo trường, theo người, theo context.

### Projection theo quyền

```typescript
function toCustomerOrderView(actor: Actor, order: Order) {
  authorize(actor, "orders.read", order);

  return {
    id: order.id,
    status: order.status,
    totalAmount: order.totalAmount,
    shippingAddress: order.shippingAddress
    // Không trả internalNote, fraudRiskScore, token reference.
  };
}
```

Đây chỉ là ví dụ projection. Với hệ thống nhiều role, nên dùng **schema/serializer được cấp quyền theo policy**, tránh rải rác `delete secretField` sau khi đã tạo response object. Một field mới được thêm vào model nội bộ **không được tự động xuất ra API**.

### Quyền với PATCH theo field/path

Request:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"shippingAddress":{"city":"Đà Nẵng"},"totalAmount":1}
```

Dù caller có quyền `orders.changeAddress`, họ **không được sửa `totalAmount`**. Server phải từ chối toàn bộ hoặc áp dụng một chính sách partial processing có hợp đồng; với một HTTP PATCH tài nguyên, **không được âm thầm áp dụng nửa patch rồi báo thành công**.

Với JSON Patch, cần kiểm tra cả **`path` và `from`** cho `move`/`copy`; nếu cho sao chép field nội bộ sang field công khai mà chỉ kiểm tra path đích, dữ liệu bị lộ qua thao tác copy. Server nên kiểm tra quyền đọc/ghi tương ứng và danh sách đường dẫn được phép, cùng schema kết quả.

## 10. Action nghiệp vụ: quyền và tính hợp lệ trạng thái là hai điều khác nhau

Ví dụ: khách hàng `u17` được quyền yêu cầu hủy đơn của mình, nhưng đơn đã bàn giao vận chuyển. Có hai câu hỏi:

1. **Authorization:** `u17` có quyền yêu cầu hành động `orders.cancel` trên đơn này không?
2. **Business invariant:** trạng thái hiện tại có cho phép hủy không?

Chúng có thể dẫn đến những phản hồi khác nhau:

- Không có quyền hủy: `403 Forbidden` hoặc `404` theo chính sách che tồn tại.
- Có quyền hủy nhưng trạng thái không cho phép: `409 Conflict` với mã ổn định như `ORDER_NOT_CANCELLABLE`.
- Có quyền và trạng thái hợp lệ: thực thi thay đổi theo contract.

**Không nên dùng `403` thay cho mọi lỗi nghiệp vụ, cũng không dùng `409` để che việc thiếu quyền nếu làm rò rỉ trạng thái tài nguyên.** Chính sách quyết định thứ tự và lượng thông tin được tiết lộ.

### Minh họa policy cho hành động hủy

```typescript
function authorizeCancel(actor: Actor, order: Order): void {
  assertTenantMembership(actor, order.tenantId);

  const isOwner = order.customerId === actor.userId;
  const hasDelegation = hasExplicitPermission(
    actor, "orders.cancel", order
  );

  if (!isOwner && !hasDelegation) {
    throw forbidden();
  }
}

function validateCancelState(order: Order): void {
  if (!["draft", "confirmed"].includes(order.status)) {
    throw conflict("ORDER_NOT_CANCELLABLE");
  }
}
```

Hai hàm chỉ là **pseudocode**. Trong hệ thống thật, role/scope, quyền ủy quyền, chính sách hủy, thời gian, trạng thái thanh toán, hạn mức và quyền sở hữu có thể phức tạp hơn. Không phải mọi đơn `confirmed` đều có thể hủy; điều đó do domain policy định nghĩa.

### Cập nhật trạng thái phải được bảo vệ tại điểm commit

Nếu request A kiểm tra `status = draft`, request B chuyển sang `shipped`, rồi A vẫn commit hủy đơn, đó là lỗi **time-of-check/time-of-use (TOCTOU)**. Cần transaction, lock hoặc điều kiện ghi có kiểm tra phiên bản/trạng thái để **không cho quyền và business invariant bị lỗi thời giữa check và update**.

## 11. RBAC, ABAC và ReBAC giải quyết những phần nào?

Không có một mô hình phân quyền duy nhất phù hợp mọi hệ thống. Có thể kết hợp:

| Mô hình | Ý tưởng | Ví dụ | Giới hạn nếu dùng đơn lẻ |
|---|---|---|---|
| **RBAC** (Role-Based Access Control) | Quyền theo vai trò | `finance_operator` được phép tạo refund | Không biết refund trên đơn nào |
| **ABAC** (Attribute-Based Access Control) | Quyền theo thuộc tính subject/resource/context | Tenant trùng và amount dưới hạn mức | Policy có thể khó quản trị, phụ thuộc dữ liệu chính xác |
| **ReBAC** (Relationship-Based Access Control) | Quyền dựa quan hệ giữa các thực thể | User là chủ đơn hoặc agent được phân công case | Cần quản lý quan hệ và hiệu lực thay đổi |
| **ACL/explicit grants** | Danh sách cấp quyền cụ thể cho object | Tài liệu chia sẻ cho user `u28` | Dễ phình to, cần quản lý thu hồi quyền |
| **Scope-based capability** | Credential được cấp phạm vi thao tác | Token có `orders:read` | Không đủ object-level policy nếu token phạm vi rộng |

Một policy kết hợp:

```text
ALLOW orders.read(order) IF
    credential_has_scope("orders:read")
AND actor_has_membership(order.tenantId)
AND (
      order.customerId == actor.userId
   OR actor_assigned_to_case(order.caseId)
   OR actor_has_tenant_role("order_auditor")
)
AND order_is_visible_under_privacy_policy(actor)
```

Đây là **biểu thức giả định**, không phải ngôn ngữ policy chuẩn. Mỗi tổ chức cần quy tắc cụ thể, dữ liệu đầu vào đáng tin, cách xử lý thiếu thuộc tính và chính sách cập nhật quyền.

### Least privilege và deny by default

- **Least privilege:** chỉ cấp năng lực cần thiết cho nhiệm vụ, giới hạn phạm vi/độ dài hiệu lực.
- **Deny by default:** không có policy cho phép cụ thể thì từ chối.
- **Separation of duties:** một số hành động quan trọng cần phân tách người đề xuất và người phê duyệt.
- **Explicit revocation:** quyền bị thu hồi phải có cơ chế hiệu lực phù hợp với độ rủi ro.
- **Defense in depth:** router, service, database và downstream cùng tôn trọng scope; nhưng cần **một nguồn policy nhất quán**, tránh mỗi lớp diễn giải khác nhau.

## 12. Nơi thực thi quyền: PEP, PDP và điểm tin cậy

Một kiến trúc lớn có thể tách:

- **PEP (Policy Enforcement Point):** chặn request và **thực thi quyết định** allow/deny tại gateway/service/resource layer.
- **PDP (Policy Decision Point):** đánh giá policy từ subject, action, resource, context.
- **Policy data / relationship store:** nguồn dữ liệu về membership, quyền, quan hệ, hạn mức.

```mermaid
sequenceDiagram
    participant C as API consumer
    participant G as Gateway
    participant S as Order service (PEP)
    participant P as Policy engine (PDP)
    participant D as Database
    C->>G: Request + credential
    G->>G: Xác thực/chặn route bị cấm rõ ràng
    G->>S: Subject context đã xác minh
    S->>D: Tải resource trong tenant scope
    D-->>S: Order + attributes
    S->>P: Can subject perform action on order?
    P-->>S: ALLOW / DENY + policy metadata
    alt ALLOW
      S->>D: Execute constrained operation
      S-->>C: Response theo quyền field
    else DENY
      S-->>C: 403/404 theo policy
    end
```

Sơ đồ thể hiện **một cách tổ chức**, không bắt buộc mỗi request phải gọi mạng tới PDP riêng. Policy có thể được nhúng vào process, cache có kiểm soát, compile thành rule SQL hoặc có mô hình hybrid.

### Vì sao gateway không đủ?

Gateway thường biết token, route và scope; nó **không nhất thiết biết `order.customerId`, trạng thái, quan hệ case hoặc field bị thay đổi**. Vì vậy, kiểm tra route ở gateway chỉ là **một lớp sàng lọc**. Service gần dữ liệu phải bảo đảm object/action/field-level policy.

### Vì sao chỉ kiểm tra tại controller cũng chưa đủ?

Một service có thể bị gọi từ:

- REST controller.
- Job scheduler.
- Event consumer.
- gRPC internal endpoint.
- Admin tool.
- Batch import hoặc webhook.

Nếu quyền chỉ nằm trong một controller, những đường đi khác có thể bỏ qua. Nên đặt **điểm thực thi chính sách ở use-case/service/data boundary** mà mọi đường đi có thể dùng, đồng thời chặn route ở tầng ngoài.

### PDP không sẵn sàng thì sao?

Không nên mặc định **allow** chỉ vì policy service timeout. Với hành động nhạy cảm, mặc định **deny/fail closed** hoặc cơ chế fallback được đánh giá rủi ro, ví dụ dùng decision cache còn hiệu lực với phạm vi rất hẹp. Phải phân biệt **lỗi policy infrastructure** với việc resource không tồn tại để monitoring và hành vi retry nội bộ phù hợp.

## 13. Đồng thời và TOCTOU: quyền có thể đổi trong lúc xử lý

Một request cập nhật có thể trải qua nhiều bước:

1. Đọc order `ord_2048`.
2. Kiểm tra tenant, ownership, role, state.
3. Tính toán số tiền thay đổi.
4. Lưu dữ liệu và phát sự kiện.

Giữa bước 2 và bước 4, có thể xảy ra:

- User bị gỡ khỏi tenant.
- Case support bị chuyển cho agent khác.
- Order đổi người quản lý.
- Order được gửi vận chuyển hoặc đã được hoàn tiền bởi request khác.
- Phiên bản tài nguyên thay đổi.

### Kiểm soát atomic tại lúc ghi

Ví dụ cập nhật một đơn được phép sửa khi `status = 'draft'` và revision hiện tại:

```sql
UPDATE orders
SET shipping_city = :new_city,
    revision = revision + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND customer_id = :authorized_customer_id
  AND status = 'draft'
  AND revision = :expected_revision;
```

Nếu số dòng bị cập nhật bằng 0, có thể là tài nguyên không tồn tại trong scope, quyền/ownership/state đổi, hoặc revision đã cũ. **Không được đoán nguyên nhân** chỉ từ affected rows; cần chính sách lỗi và có thể đọc lại một cách an toàn nếu muốn phân biệt.

`If-Match` với strong ETag là công cụ HTTP thường dùng để phòng **lost update**. Nhưng nó **không tự thay thế authorization**. Kể cả ETag đúng, actor vẫn phải có quyền. Cần bảo đảm precondition và commit được phối hợp nguyên tử.

### Thu hồi quyền khi request đang chạy

Không có cách tuyệt đối không tốn chi phí để mọi hệ thống phân tán thu hồi quyền **ngay tức thì** trong mọi trường hợp. Hãy xác định theo mức rủi ro:

- Token và membership được revalidate khi nào.
- Quyền nhạy cảm cần đọc trực tiếp/cơ chế phiên bản policy nào.
- Cache quyết định authorization có TTL và invalidation ra sao.
- Job dài phải recheck quyền ở những mốc nào.
- Khi quyền đổi, request đang chạy và artifact đã tạo được xử lý thế nào.

Các quy tắc này là một phần của **mô hình an toàn và hợp đồng vận hành**, không chỉ chi tiết code.

## 14. Batch và bulk API: quyền trên từng phần tử

Giả sử client muốn cập nhật trạng thái nhiều đơn:

```http
POST /v1/orders/bulk-actions HTTP/1.1
Content-Type: application/json

{
  "action": "cancel",
  "orderIds": ["ord_2048", "ord_3001", "ord_9999"]
}
```

Có thể caller được hủy `ord_2048`, không được hủy `ord_3001` và không thể thấy `ord_9999`. **Không được cho phép toàn batch chỉ vì phần tử đầu hợp lệ.**

Hai chính sách phổ biến:

1. **Atomic all-or-nothing:** kiểm tra tất cả; nếu một mục không hợp lệ/quyền không đủ thì **không commit bất kỳ mục nào**.
2. **Per-item result:** xử lý từng mục độc lập, trả status/code trên từng ID được phép công bố và thể hiện rõ thành công một phần.

Ví dụ hợp đồng per-item:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"id":"ord_2048","result":"cancelled"},
    {"id":"ord_3001","result":"denied","code":"ACTION_NOT_ALLOWED"},
    {"id":"ord_9999","result":"not_found","code":"RESOURCE_UNAVAILABLE"}
  ]
}
```

Đây chỉ là **một thiết kế endpoint**, không phải quy định rằng `200` luôn thích hợp cho mọi bulk API. **Không tiết lộ rằng item không có quyền thực sự tồn tại** nếu policy yêu cầu che tồn tại; có thể dùng chung `RESOURCE_UNAVAILABLE` trong response ngoại vi.

Với hàng nghìn ID, phải thêm giới hạn số item, chi phí xử lý, idempotency key, quota và cách đối soát khi timeout giữa batch. Nếu all-or-nothing, rollback cả batch phải được bảo đảm thực tế, kể cả việc phát event.

## 15. Subresource, foreign keys và quan hệ nhiều tài nguyên

Một URI lồng nhau như:

```http
GET /v1/orders/ord_2048/payments/pay_9 HTTP/1.1
```

phải kiểm tra:

- Caller có quyền đọc order `ord_2048` không?
- Payment `pay_9` **thực sự thuộc order `ord_2048`** không?
- Caller có quyền đọc **payment detail** không?
- Payment và order có thuộc tenant/scope hợp lệ không?
- Response có trường nhạy cảm chỉ finance mới được xem không?

**Không chỉ kiểm tra parent có quyền, rồi tải child bằng ID toàn cục**. Nếu payment ID thuộc đơn khác, response có thể rò rỉ dữ liệu dù route nhìn như đã scope dưới order.

Ví dụ SQL:

```sql
SELECT p.id, p.status, p.amount
FROM payments p
JOIN orders o ON o.id = p.order_id
WHERE o.id = :order_id
  AND p.id = :payment_id
  AND o.tenant_id = :authorized_tenant_id
  AND p.tenant_id = :authorized_tenant_id;
```

Đây là scope quan hệ cơ bản; quyền trên payment còn có thể yêu cầu role và policy khác. Nếu database không có `p.tenant_id`, không tự thêm cột tưởng tượng; phải thiết kế constraint/relationship phù hợp schema thật.

### Foreign key không thay thế phân quyền

Database FK bảo đảm tham chiếu có thật và có quan hệ dữ liệu theo schema, nhưng **không biết actor có quyền gán tham chiếu đó hay không**. Khi client gửi `paymentMethodId` hoặc `shippingAddressId`, server phải xác minh quyền sử dụng và ownership/tenant tương ứng, không chỉ kiểm tra ID tồn tại.

## 16. Background jobs, export và URL tải dữ liệu

Phân quyền không kết thúc khi API trả `202 Accepted` hoặc `201 Created` cho một job.

Ví dụ:

```http
POST /v1/order-export-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>

{
  "filter": {"status":"confirmed"},
  "format": "csv"
}
```

Server cần kiểm tra ngay lúc tạo job:

- Actor có quyền `orders.export` không?
- Filter/sort/field selection có giới hạn vào tài nguyên được phép không?
- Dữ liệu xuất có cần redaction cột nhạy cảm không?
- Job sẽ dùng **scope nào** nếu membership của user đổi?
- Có quota và mục đích xử lý dữ liệu hợp lệ không?

### Worker không được chạy với quyền “toàn DB” mà quên filter

Một thiết kế nguy hiểm là ghi filter raw vào queue, sau đó worker có service credential rộng dùng filter đó để xuất toàn bộ tenant hoặc tất cả tenant. Worker phải thực thi **authorized scope được server xác lập**, và có quy tắc kiểm tra lại quyền nếu job chạy dài hoặc dữ liệu nhạy cảm.

### Tải artifact cũng là một thao tác cần quyền

`GET /v1/order-export-jobs/job_72/download` cần xác minh:

1. Job `job_72` thuộc tenant/scope người gọi.
2. Caller được phép xem hoặc tải **kết quả chính job đó**.
3. Quyền chưa bị thu hồi theo policy; trạng thái job là completed.
4. File có retention/expiry thích hợp.
5. URL lưu trữ không bị dùng để vượt quyền.

Một **signed URL** có thể là capability mang quyền trong một thời hạn nhất định. Phải giới hạn thời gian, object, method, phạm vi sử dụng khi có thể; tránh log hoặc chia sẻ công khai. **Có URL ký không đồng nghĩa hệ thống không cần authorization** khi tạo URL, truy cập trang phát URL hoặc quản lý thu hồi.

### Webhook và callback

Nếu dữ liệu được gửi tới hệ thống khác qua webhook, cần xác minh tenant subscription, loại event được phép, lọc field và bảo vệ secret/đích gửi. Token dịch vụ dùng để gửi không được mặc nhiên bao gồm **dữ liệu của mọi tenant**.

## 17. Service-to-service và ủy quyền thay mặt người dùng

Một hệ thống tích hợp thường có nhiều bước:

```text
Mobile app → API Gateway → Order Service → Payment Service
```

Ở bước sau, Payment Service có thể nhận token dịch vụ của Order Service. Tuy nhiên **dịch vụ gọi đến là ai** và **ai đã yêu cầu hành động ban đầu** là hai ngữ cảnh khác nhau.

### Ba câu hỏi cần rõ

1. Order Service có quyền kỹ thuật gọi Payment Service không?
2. Người dùng/tenant ban đầu có quyền tạo thanh toán/hoàn tiền cho **đơn cụ thể** không?
3. Payment Service có cần tự kiểm tra ownership/amount/state và quyền hiện hành không?

Nếu Order Service chỉ gửi `userId` và `tenantId` trong HTTP body do client ban đầu cung cấp, Payment Service không nên coi đó là sự thật đáng tin. Cần **ngữ cảnh ủy quyền có thể kiểm chứng** (ví dụ token downstream có audience/claims/phạm vi thích hợp hoặc một mô hình trusted service với chính sách rõ), không tự chuyển mọi header client thành quyền.

### Token phải được xác minh đúng ngữ cảnh

Với bearer/JWT hoặc OAuth token:

- Kiểm tra chữ ký/nguồn tin cậy theo cấu hình, issuer, audience, expiry và các ràng buộc liên quan.
- Không chấp nhận thuật toán hoặc key ngoài allowlist tin cậy.
- Phân biệt token user, token service và delegation/on-behalf-of.
- Không coi `role` và `tenantId` được gửi trong body/query là claim đã được xác minh.
- Dù token có scope mạnh, **vẫn kiểm tra object/action** theo domain.

Một claim token có thể cũ sau khi membership bị thu hồi; giải pháp tùy mức rủi ro là token ngắn hạn, introspection hoặc kiểm tra policy/membership tại server.

## 18. 401, 403 hay 404? Lỗi cũng cần bảo vệ quyền riêng tư

Trong HTTP, các phản hồi thường gặp:

| Status | Ý nghĩa | Tình huống minh họa |
|---|---|---|
| **`401 Unauthorized`** | Request thiếu thông tin xác thực hợp lệ theo scheme cần dùng | Không có token hoặc token không hợp lệ |
| **`403 Forbidden`** | Server hiểu request nhưng từ chối thực hiện | User đã xác thực nhưng không có quyền hành động |
| **`404 Not Found`** | Không tìm thấy representation/tài nguyên theo phạm vi công bố | ID không có, hoặc server **cố ý che tồn tại** tài nguyên bị cấm |
| **`409 Conflict`** | Xung đột trạng thái tài nguyên, khi caller có quyền biết trạng thái | Đơn thuộc quyền nhưng đã giao, không hủy được |
| **`412 Precondition Failed`** | Điều kiện HTTP `If-Match` không đúng | ETag của đơn đã thay đổi |
| **`429 Too Many Requests`** | Caller vượt giới hạn tần suất/quota của API | Rate limit, **không thay thế** quyền |
| **`405 Method Not Allowed`** | Method không được hỗ trợ cho resource/route theo contract | Không có PATCH tại endpoint đó |

**`401` không có nghĩa “đã có token nhưng không có quyền”.** Nó liên quan xác thực và thường phải đi với `WWW-Authenticate` challenge phù hợp theo HTTP authentication framework.

### 401 khi chưa xác thực

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
```

### 403 khi có danh tính nhưng không được hành động

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/action-forbidden",
  "title": "Action not permitted",
  "status": 403,
  "code": "ACTION_NOT_ALLOWED"
}
```

### 404 để không xác nhận tài nguyên có tồn tại hay không

Nếu user tenant A gửi `GET /v1/orders/ord_B` với ID thuộc tenant B, server có thể chủ động trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-unavailable",
  "title": "Resource not found",
  "status": 404,
  "code": "RESOURCE_UNAVAILABLE"
}
```

Với client không có quyền, phản hồi này **không khẳng định ID không tồn tại trên toàn hệ thống**. Đây là lựa chọn thiết kế để giảm **resource enumeration**. Phải nhất quán trên GET/detail/list/count/action và cả timing/metadata ở mức hợp lý; không thể bảo đảm không có kênh phụ chỉ bằng việc trả chung 404.

### Phân biệt 403 và 409 không được làm lộ state

Nếu một user không có quyền với đơn `ord_B`, server **không nên** trả `409 ORDER_ALREADY_SHIPPED` vì vô tình tiết lộ đơn có thật và đang ở trạng thái shipped. Kiểm tra quyền/visibility trước khi tiết lộ lỗi nghiệp vụ, hoặc xây dựng mapping lỗi theo chính sách bảo mật rõ.

## 19. Cache, CDN và dữ liệu đã được cấp quyền

Ngay cả service kiểm tra đúng quyền, hệ thống vẫn có thể rò dữ liệu nếu response bị cache không đúng.

Ví dụ:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Authorization: Bearer <user-A-token>
```

Nếu CDN/cache chỉ dùng `/v1/orders/ord_2048` làm cache key và phục vụ body riêng tư cho user B, **phân quyền ở origin đã bị vô hiệu ở tầng phân phối**.

### Chính sách cache an toàn theo dữ liệu

- Với thông tin đơn hàng cá nhân, có thể dùng `Cache-Control: private, no-store` theo yêu cầu; `no-store` chỉ dẫn cache không lưu response.
- Không dùng `Cache-Control: public` cho response chứa thông tin cá nhân/tenant chỉ vì GET “safe”.
- Nếu có cache phía server, key và kiểm soát invalidation phải gắn **tenant, subject/quyền hoặc data scope**, representation và policy version phù hợp.
- `Vary: Authorization` không phải giải pháp đủ cho mọi lỗi cache/proxy; thực thi cache vẫn phải tuân theo semantics và kiến trúc thực tế.
- Khi quyền bị thu hồi, cần xác định cache decision/response còn hiệu lực tới lúc nào và có cơ chế invalidation phù hợp.
- `ETag` và conditional GET cũng không cho phép trả `304` xác nhận tài nguyên bị cấm nếu chưa đánh giá quyền hiện tại.

**Không biến cache hit thành đường đi bỏ qua authorization.** Với dữ liệu nhạy cảm, có thể không cache ở tầng chia sẻ nếu không chứng minh được tính cô lập.

## 20. Quyền riêng tư, tối thiểu hóa dữ liệu và audit

Authorization trả lời “được truy cập không?”, còn privacy hỏi thêm “**có nên xử lý, giữ và tiết lộ dữ liệu này trong mục đích hiện tại không?**”. Có quyền đọc một bản ghi không đồng nghĩa mọi trường của bản ghi đều cần cho thao tác.

### Nguyên tắc tối thiểu hóa

- Trả đúng những trường client cần và được phép, tránh default “SELECT *” rồi serialize toàn bộ.
- Không tiết lộ dữ liệu cá nhân qua error `detail`, stack trace, analytics hoặc response headers.
- Giới hạn export theo mục đích, phạm vi, retention và quyền tải.
- Định nghĩa dữ liệu nhạy cảm được che (`masking`), bỏ hẳn (`omission`) hay chỉ cung cấp dạng tổng hợp.
- Với endpoint search/autocomplete, kiểm tra xem snippet/facet có làm lộ tên, email, số điện thoại của người ngoài quyền không.

### Audit trail cần ghi gì?

Một event audit phù hợp có thể gồm:

```json
{
  "occurredAt": "2026-11-27T07:20:00Z",
  "actorId": "u17",
  "activeTenantId": "tenant_A",
  "action": "orders.cancel",
  "resourceType": "order",
  "resourceId": "ord_2048",
  "decision": "DENY",
  "reasonCode": "NOT_OWNER",
  "requestId": "req_871",
  "policyVersion": "orders-policy-2026-11"
}
```

Đây là schema ví dụ. Log cần có quyền truy cập và retention phù hợp; **không ghi toàn bộ request body, token, dữ liệu thanh toán hay PII không cần thiết**. Với high-cardinality IDs, không sử dụng `resourceId`/`requestId` làm label metric tổng hợp. Ghi lý do từ chối bằng **mã nội bộ ổn định** để đội vận hành điều tra, nhưng response công khai có thể dùng mã tổng quát để không lộ lý do nhạy cảm.

### Phân biệt audit với metrics

- **Audit log**: ai yêu cầu hành động gì trên resource nào, kết quả ra sao — cần quản trị truy cập chặt.
- **Metrics**: tỷ lệ denied/allowed theo route, action và nhóm tenant — nên dùng nhãn cardinality thấp.
- **Trace**: correlation ID và thời gian xử lý giữa service — không dùng để thay thế bằng chứng quyền.

## 21. Hiệu năng mà không đánh đổi quyền

Object-level authorization có thể cần thêm truy vấn để tải role, membership và relationship. Khi collection có hàng nghìn phần tử, kiểm tra từng item bằng RPC riêng gây **N+1 authorization** và latency lớn. Cần thiết kế vừa đúng vừa hiệu quả.

### Các kỹ thuật thường dùng

1. **Push predicates xuống truy vấn dữ liệu**: thêm tenant, owner, assignment/join ACL để DB lọc đúng trước pagination.
2. **Batch policy checks** cho danh sách ID khi policy engine hỗ trợ và bảo đảm scope chính xác.
3. **Cache quyết định ngắn hạn** theo subject/action/resource/policy version, có TTL và invalidation phù hợp; tránh để cache cho phép vượt quyền sau revocation.
4. **Read model có scope** được cập nhật an toàn khi quan hệ/role thay đổi; công bố giới hạn độ mới.
5. **Index theo tenant + predicate truy vấn** để tránh quét toàn DB.
6. **Resource caps và quota** cho list/export, không để truy vấn phân quyền phức tạp trở thành DoS.

### SQL minh họa: membership/assignment

```sql
SELECT o.id, o.status, o.created_at
FROM orders o
WHERE o.tenant_id = :authorized_tenant_id
  AND (
    o.customer_id = :actor_user_id
    OR EXISTS (
      SELECT 1
      FROM support_assignments a
      WHERE a.order_id = o.id
        AND a.assignee_user_id = :actor_user_id
        AND a.active = TRUE
    )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_limit;
```

Đây là ví dụ policy giả định, không phải SQL chạy được với mọi schema. Quan trọng: **query dùng những điều kiện quyền cụ thể và bind từ ngữ cảnh đã xác thực**; đồng thời cơ chế policy không được khác nhau giữa GET detail, list, count và export.

### Row-Level Security (RLS)

Một số database hỗ trợ **Row-Level Security** để áp điều kiện quyền xuống tầng lưu trữ. RLS có thể cung cấp lớp phòng vệ bổ sung, nhưng cần:

- Đặt session context/role của tenant đúng và tránh reuse connection làm lẫn ngữ cảnh.
- Kiểm tra quyền đối với **operation/field**, không chỉ hàng.
- Hiểu quyền của service account và đường đi bypass chính sách.
- Test phân tách tenant và thao tác batch/worker.

RLS không giải quyết toàn bộ hành vi domain như “chỉ được hoàn tiền khi amount dưới hạn mức và payment settled”; vẫn cần policy nghiệp vụ.

## 22. Quản trị chính sách, thay đổi quyền và khả năng tương thích

Quyền cũng là hợp đồng có thể thay đổi. Ví dụ một release mới yêu cầu finance agent cần thêm quyền `refunds.approve` để tạo khoản hoàn lớn. Điều này có thể làm client cũ bắt đầu nhận `403`, dù schema request không đổi.

### Quản lý policy như một phần của sản phẩm

- Có **danh mục action** và mô tả ai được làm gì.
- Phân biệt role hệ thống và role theo tenant.
- Ghi rõ quyền gán bởi ai, có cần phê duyệt, có thời hạn không.
- Test chính sách ở cùng mức nghiêm túc với schema và business invariants.
- Có **policy version/decision audit** giúp điều tra hành vi thay đổi.
- Triển khai thay đổi nhạy cảm có quan sát và khả năng rollback.
- Cập nhật tài liệu `401`/`403`/`404`, scope và các trường bị che.
- Không công bố hoặc thu thập những quyền mà client không cần; tránh cấp token quá rộng “cho tiện”.

### Mô tả OpenAPI giúp được gì?

Ví dụ:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      security:
        - OAuth2:
            - orders:read
      description: >
        Requires orders:read AND permission to read this specific order.
        Data visibility is tenant- and relationship-scoped.
      responses:
        '200':
          description: Order fields visible to the caller
        '401':
          description: Authentication required
        '403':
          description: Insufficient permission
        '404':
          description: Order not visible or not found
  /v1/orders/{orderId}/cancel:
    post:
      security:
        - OAuth2:
            - orders:cancel
      description: >
        Scope alone is insufficient. The caller must be allowed
        to cancel the specified order in its current state.
      responses:
        '409':
          description: Order state disallows cancellation
```

Đây là **trích đoạn minh họa**, chưa phải hợp đồng OpenAPI hoàn chỉnh (thiếu định nghĩa security scheme, parameter, schemas, responses...). Quan trọng: `security` với scope chỉ mô tả **điều kiện token**, cần bổ sung **chính sách đối với resource cụ thể** trong mô tả và kiểm thử.

## 23. Kiểm thử phân quyền: phải kiểm tra cả trường hợp bị từ chối

Test “user được phép đọc đơn của mình” là cần nhưng chưa đủ. Các lỗi nghiêm trọng thường xảy ra ở **ca phủ định**.

### Ma trận contract tests

| Bối cảnh | Request | Kết quả mong đợi |
|---|---|---|
| Không token | GET đơn | 401 + challenge phù hợp |
| Token hết hạn/không đúng audience | GET đơn | 401, không tiết lộ nội dung |
| Có scope đọc, đơn của mình | GET detail | 200 với field được phép |
| Có scope đọc, đơn người khác cùng tenant | GET detail | Deny theo policy |
| Có scope đọc, đơn tenant khác | GET detail | Deny; không tiết lộ tồn tại |
| Đổi `orderId` trong URL | GET detail | Không bỏ qua object auth |
| Không có scope hoàn tiền | POST refund | 403 hoặc response che tồn tại |
| Có scope nhưng không được phân công case | GET đơn case khác | Deny |
| Được xem trạng thái nhưng không xem payment | GET order/payment | Trường/endpoint nhạy cảm bị từ chối hoặc che |
| Customer gửi `tenantId` giả | POST tạo đơn | Không tạo tài nguyên ở tenant giả |
| Customer PATCH `totalAmount` | PATCH đơn | Từ chối; không commit nửa patch |
| Đơn thuộc quyền nhưng đã shipped | POST cancel | Lỗi state theo policy, ví dụ 409 |
| Thiếu quyền và trạng thái shipped | POST cancel | Không tiết lộ state nhạy cảm |
| List trong tenant | GET collection | Chỉ các item/field được phép |
| Filter/count/facet trên dữ liệu cấm | GET search/count | Không rò aggregate hay metadata |
| Cursor được chuyển tenant | GET trang tiếp | Từ chối; không lọt dữ liệu |
| Nested payment ID không thuộc order | GET subresource | Từ chối hoặc 404 |
| Bulk gồm item cho phép và item cấm | POST bulk | Theo atomic/per-item policy; không mở rộng quyền |
| Job export do người khác tạo | GET/download job | Deny dù đoán được job ID |
| Quyền bị thu hồi khi job đang chạy | Tải kết quả | Tuân theo revocation policy |
| Cache đã lưu response user A | GET từ user B | Không nhận dữ liệu của A |
| Đồng thời cập nhật ownership/state | PATCH/cancel | Không vượt policy do TOCTOU |
| Internal service gọi không có end-user context hợp lệ | Refund/exports | Không suy ra toàn quyền từ service token |
| Lỗi PDP timeout | Operation nhạy cảm | Không tự allow |
| Thêm field mới vào model | GET response | Không tự lộ field mới |

### Ví dụ kiểm thử âm bằng pseudocode

```typescript
test("cross-tenant access is denied", async () => {
  const tokenA = await tokenFor({ userId: "u17", tenantId: "tenant_A" });

  const response = await api.get("/v1/orders/ord_in_tenant_B", {
    authorization: tokenA
  });

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toHaveProperty("shippingAddress");
  expect(response.body).not.toHaveProperty("paymentTokenReference");
});

test("read scope does not grant refund permission", async () => {
  const token = await tokenFor({
    userId: "u17",
    scopes: ["orders:read"],
    tenantId: "tenant_A"
  });

  const response = await api.post(
    "/v1/orders/ord_2048/refunds",
    { amount: 10000 },
    { authorization: token }
  );

  expect(response.status).toBe(403);
});
```

Đây là **pseudocode test** với API giả định; với hệ thống thật, contract nên chốt chính xác 403 hay 404 thay vì để test cho phép cả hai mã. Mỗi test cần dữ liệu chuẩn bị độc lập và kiểm tra **database/outbox không có side effect** sau khi bị từ chối.

### Property-based và kiểm thử quan hệ

Với một tập user, tenant, order và action, có thể sinh nhiều tổ hợp để xác minh bất biến:

- Không user nào đọc/sửa được đơn tenant khác nếu không có grant cross-tenant đặc biệt.
- Bỏ scope không thể làm tăng quyền.
- Bỏ membership không thể tạo quyền mới.
- Thay `orderId` sang object không có quan hệ không thể thành allow.
- Thêm field nhạy cảm vào representation nội bộ không khiến public response tự xuất field đó.
- Nếu policy thay đổi từ allow sang deny, request mới phải bị chặn theo thời gian hiệu lực đã công bố.
- Các đường đi REST, worker và internal RPC không cho cùng actor/resource/action các kết quả trái ngược nếu không có chính sách khác rõ.

Nên kết hợp kiểm thử policy engine, integration test HTTP/database và kiểm thử tải cho các list/query phân quyền phức tạp. Chỉ dùng unit test của hàm `authorize` không thể phát hiện cache hay controller đang bypass policy.

## 24. Bài tập tình huống

Hãy dùng mô hình giả định: tenant A có khách hàng `u17`, khách hàng `u28` và nhân viên hỗ trợ `agentA`; tenant B có đơn `ord_B`. `u17` sở hữu đơn `ord_2048`, `u28` sở hữu `ord_3001`. Agent chỉ được xem đơn khi đang được phân công case. Customer có quyền đọc, đổi địa chỉ khi đơn còn draft, và yêu cầu hủy theo policy; không có quyền tạo refund.

**Câu 1.** `u17` có token hợp lệ với `orders:read` và gọi `GET /orders/ord_3001`. Chỉ kiểm tra scope có đủ không? Phải kiểm tra gì thêm?

**Câu 2.** Quản trị viên tenant A gửi `GET /orders/ord_B`, nơi `ord_B` thuộc tenant B. Vì sao quyền quản trị tenant A không đủ?

**Câu 3.** Một endpoint list lọc theo tenant nhưng không lọc assignment. `agentA` có thể nhìn thấy các đơn của đồng nghiệp cùng tenant. Đây là lỗi nào?

**Câu 4.** `u17` được phép PATCH địa chỉ nhưng gửi thêm `"totalAmount": 1`. Vì sao kiểm tra `orders.update` chung không đủ?

**Câu 5.** Một đơn thuộc `u17` đã chuyển `shipped`. Khi nào có thể trả 409 và khi nào không được tiết lộ state này?

**Câu 6.** API `GET /orders/{id}/payments/{paymentId}` kiểm tra quyền với order nhưng tải payment bằng `paymentId` không kiểm tra quan hệ. Rủi ro gì?

**Câu 7.** `u17` gửi `POST /orders` kèm `tenantId = tenant_B`. Server nên xác lập tenant tạo đơn bằng nguồn nào?

**Câu 8.** Endpoint trả list đã lọc item theo quyền sau `LIMIT 20`. Vì sao pagination và số lượng có thể sai?

**Câu 9.** Một số đơn bị từ chối đọc, nhưng `GET /orders/count` vẫn trả tổng toàn tenant. Điều gì có thể bị lộ?

**Câu 10.** A kiểm tra actor còn được phân công case, rồi B thu hồi phân công trước khi A commit. Thiết kế cần phòng gì?

**Câu 11.** Job export được tạo khi nhân viên có quyền; vài giờ sau nhân viên bị thu hồi quyền, nhưng link tải vẫn hoạt động. Cần có chính sách gì?

**Câu 12.** Gateway đã kiểm tra JWT và `orders:read`. Vì sao Order Service vẫn cần authorization?

**Câu 13.** Một batch gồm hai ID có quyền và một ID không có quyền. Server nên làm gì?

**Câu 14.** CDN cache response đơn hàng cá nhân chỉ theo URI. Người dùng khác nhận dữ liệu đã cache. Lỗi nằm ở đâu?

**Câu 15.** API trả 409 “Đơn đã giao” cho khách hàng ngoài tenant khi họ thử hủy đơn ID đoán được. Vì sao đây là rò rỉ?

### Đáp án và giải thích

1. **Không.** Phải xác minh `ord_3001` thuộc tenant/scope và `u17` có quan hệ/chính sách cho phép. Scope không trao quyền trên mọi object.
2. Vai trò quản trị **bị giới hạn tenant** trừ khi có grant cross-tenant rõ ràng. Không dùng role “admin” làm quyền toàn hệ thống vô điều kiện.
3. **Object-level authorization chưa đủ** trong tenant; filter assignment là phần của policy để giới hạn các đơn agent được xem.
4. **Field-level authorization/mass assignment**: quyền sửa địa chỉ khác quyền sửa tổng tiền. Từ chối thay đổi không được phép, không commit nửa patch.
5. Nếu `u17` có quyền thấy/thao tác đơn, **409** có thể biểu thị state không cho hủy. Nếu caller không có quyền, không tiết lộ shipped; trả lỗi deny/404 theo policy.
6. Có thể đọc **payment thuộc đơn khác** (BOLA ở nested resource). Kiểm tra child thực sự thuộc parent và quyền đọc payment.
7. Từ **ngữ cảnh tenant/membership đã xác minh**, không tin field `tenantId` do client gửi. Nếu tạo thay mặt tenant khác, phải có grant chuyên biệt.
8. Vì hệ thống **phân trang trước khi lọc quyền**, kết quả có thể thiếu item hợp lệ và tạo `hasMore`/count sai. Lọc tập được phép trước pagination.
9. Rò rỉ **thông tin thống kê** về số đơn/có dữ liệu mà caller không được quyền biết. Count/facet phải có policy tương ứng.
10. Cần chống **TOCTOU** bằng transaction/conditional update, policy freshness/revalidation theo mức rủi ro và cơ chế commit nhất quán.
11. Chính sách **thu hồi quyền, thời hạn signed URL, quyền tải artifact, retention và recheck** khi tải; không coi quyền tạo job là quyền tải vĩnh viễn.
12. Gateway không biết **ownership, quan hệ, state, field và quyền trên resource cụ thể**. Service phải enforce policy ở điểm sử dụng tài nguyên.
13. Theo contract: **all-or-nothing** hoặc **per-item result**, luôn kiểm tra từng ID và tránh lộ tồn tại item không có quyền. Không cho toàn batch vì một mục hợp lệ.
14. **Cache isolation** thiếu subject/tenant/quyền hoặc không chặn lưu/serve response cá nhân. Cần chính sách cache phù hợp và không bypass auth.
15. Response 409 xác nhận **đơn tồn tại và đã shipped**, dù caller không có quyền; phải kiểm tra visibility trước khi trả lỗi state, hoặc dùng 404/403 che thông tin.

## 25. Checklist triển khai và kiểm thử trước phát hành

- [ ] Có danh mục **business actions** và policy per operation, không chỉ mapping method/route.
- [ ] Token được xác thực đúng issuer/audience/scope; authentication không bị coi là authorization.
- [ ] Mọi request tới object cụ thể đều có **tenant + ownership/relationship + action checks**.
- [ ] List, count, search, aggregate và export chỉ dựa trên **tập tài nguyên được phép**.
- [ ] Object ID, tenant ID, parent ID do client gửi không tự tạo quyền.
- [ ] Create kiểm tra quyền với parent, foreign keys và các giá trị client được phép đặt.
- [ ] Read response có **field-level projection/masking**; field mới không tự lộ.
- [ ] PATCH/PUT kiểm tra field/path được phép; không cho sửa metadata, amount, owner khi trái quyền.
- [ ] Action như cancel/refund có kiểm tra **quyền riêng** và business state; không lẫn 403/409.
- [ ] Kiểm tra quyền/precondition/state phối hợp **nguyên tử** khi ghi để ngăn TOCTOU.
- [ ] Batch có hành vi all-or-nothing hoặc per-item được công bố; mọi ID đều được kiểm tra.
- [ ] Nested resources kiểm tra mối liên hệ parent-child và quyền đối với child.
- [ ] Job, artifact, signed URL và webhook áp dụng tenant/privacy policy cả sau bước tạo.
- [ ] Dịch vụ nội bộ không mặc nhiên mang quyền người dùng; delegation context đáng tin và scope phù hợp.
- [ ] Xử lý 401/403/404 có chủ đích, không tiết lộ tài nguyên ngoài quyền.
- [ ] Cache/cursor/ETag không trở thành đường bypass phân quyền hay rò dữ liệu.
- [ ] PDP/cache quyền có chính sách fail-closed, TTL/revocation và quan sát lỗi hạ tầng.
- [ ] Audit có actor/action/resource/decision cần thiết nhưng không ghi PII/secret vượt nhu cầu.
- [ ] Có test âm cho **same role–different owner**, cross-tenant, field, batch, nested và concurrency.
- [ ] Có kế hoạch policy versioning, thay đổi quyền, truyền thông consumer và regression tests.

**Kết luận:** Phân quyền API đúng nghĩa là kiểm tra **ai** yêu cầu, **làm gì**, trên **tài nguyên nào**, trong **ngữ cảnh nào**, rồi chỉ đọc/sửa/trả về **dữ liệu được phép**. Token, scope hoặc role là điều kiện cần trong nhiều trường hợp nhưng **không thay thế quyền ở cấp object và field**. Áp dụng deny by default, tenant/relationship scoping, kiểm tra action-specific, kiểm soát đồng thời, cô lập cache và kiểm thử phủ định giúp ngăn BOLA/BFLA, bảo vệ quyền riêng tư và duy trì hợp đồng API an toàn, đáng tin cậy khi hệ thống tích hợp mở rộng.
