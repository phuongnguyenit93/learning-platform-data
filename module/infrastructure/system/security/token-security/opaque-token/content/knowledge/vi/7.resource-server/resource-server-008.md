# Cho phép truy cập tại Resource Server trong OAuth 2.0

Một **Resource Server** (RS) nhận access token từ client nhưng không được coi việc “có token” là đủ để trả dữ liệu. RS phải xác định **token có đáng tin và còn hiệu lực không**, **token có dành cho API này và có quyền thực hiện hành động không**, và **chủ thể có được phép tác động lên tài nguyên cụ thể không**. Chỉ khi các điều kiện cần thiết đều thỏa mãn, RS mới **cho phép truy cập** (*allow*); ngược lại phải từ chối (*deny*).

Với **opaque access token**, RS thường cần gọi **OAuth 2.0 Token Introspection** để kiểm tra trạng thái do Authorization Server (AS) quản lý. Với **JWT access token ký số**, RS có thể xác minh chữ ký và claims tại chỗ. Khác biệt về cách xác minh token không làm thay đổi trách nhiệm cốt lõi: **quyết định cuối cùng cho mỗi yêu cầu API phải dựa trên cả tính hợp lệ của token lẫn chính sách truy cập tài nguyên**.

Bài học thuộc phần **Resource Server** của mô-đun bảo mật opaque token. Trọng tâm là xây dựng đường xử lý **allow/deny an toàn**: kiểm tra trạng thái, issuer, audience, scope, chủ thể, tenant, quyền đối tượng, thời hạn, thu hồi, caching và xử lý lỗi mà không vô tình mở quyền.

## 1. Cho phép truy cập khác với xác minh token như thế nào?

Giả sử `user-42` sử dụng ứng dụng `sales-dashboard` để đọc đơn hàng `ord-123`:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_X8m2Qj...opaque...
```

Có hai câu hỏi riêng biệt:

1. **Token validation — Có thể tin token này không?** Token được phát hành bởi AS đáng tin, còn hoạt động, có audience phù hợp, có đủ metadata và thỏa điều kiện thời hạn/ràng buộc bảo mật?
2. **Request authorization — Có được phép thực hiện hành động này không?** Token có scope `orders.read`, chủ thể gắn với token có quyền xem `ord-123`, thuộc đúng tenant và đáp ứng chính sách dữ liệu?

Một token nhận `active: true` từ introspection **không có nghĩa** người dùng được đọc mọi đơn hàng. Ngược lại, người dùng có quyền sở hữu một đơn hàng cũng **không thể dùng token giả, hết hạn hoặc dành cho API khác** để truy cập.

### 1.1. Các vai trò liên quan

| Thành phần | Trách nhiệm |
| --- | --- |
| **Resource Owner** | Chủ thể có thẩm quyền cấp quyền truy cập tài nguyên trong phạm vi chính sách |
| **Client** | Ứng dụng nhận access token và gửi request |
| **Authorization Server (AS)** | Phát hành token, quyết định phạm vi ủy quyền, quản lý trạng thái/thu hồi, cung cấp introspection nếu hỗ trợ |
| **Resource Server (RS)** | Xác minh token/đánh giá ngữ cảnh tin cậy, áp dụng chính sách trên request và trả hoặc từ chối dữ liệu |
| **API Gateway** (nếu có) | Điểm vào có thể kiểm tra token và áp dụng chính sách route; backend vẫn cần kiểm tra quyền tài nguyên |

AS kiểm soát **quyền ủy nhiệm được phát hành**; RS kiểm soát **truy cập thực tế vào API và dữ liệu**. Hai trách nhiệm phải khớp nhau qua hợp đồng rõ ràng về audience, scope, subject, tenant và các thuộc tính được tin cậy.

## 2. Mô hình quyết định allow/deny

Ở mức logic, RS chỉ cho phép khi **tất cả** điều kiện liên quan đều đúng:

```text
ALLOW(request) =
    route_is_protected_and_valid
    AND token_is_authentic_and_active
    AND issuer_is_trusted
    AND audience_matches_this_resource_server
    AND token_is_within_time_and_sender_constraints
    AND required_scope_is_granted
    AND principal_and_tenant_are_valid
    AND principal_is_allowed_on_target_resource
    AND business_conditions_allow_operation
```

Đây là biểu thức khái niệm, không phải danh sách claim mà mọi token buộc phải có. Ví dụ `iss`, `sub`, `aud` có thể không hiện diện trong một phản hồi introspection cụ thể; khi RS cần một điều kiện mà metadata không cung cấp, phải xác minh bằng **nguồn tin cậy khác trong hợp đồng đã thiết kế** hoặc **từ chối**, không suy đoán.

**Nguyên tắc deny by default:** không tìm thấy policy, thiếu metadata bắt buộc, scope không đủ, audience không khớp, token không hợp lệ hoặc không xác định được quyền tài nguyên đều phải đi đến kết quả **không cấp quyền**.

### 2.1. Ba tầng thường dùng

| Tầng | Kiểm tra điển hình | Ví dụ |
| --- | --- | --- |
| **Token / trust** | `active`, issuer, audience, expiration, sender binding | Token được phát hành cho Orders API và còn hiệu lực |
| **Operation / permission** | Scope, quyền theo loại hành động, phương thức/route | `orders.read` cho GET, không cho DELETE |
| **Object / business policy** | Quan hệ sở hữu, tenant, vai trò, chia sẻ, trạng thái đối tượng | `user-42` chỉ xem được đơn của họ hoặc đơn được chia sẻ |

Nếu tầng đầu thất bại, không cần tiếp tục các tầng còn lại. Nếu token hợp lệ nhưng thiếu scope, RS từ chối thao tác. Nếu đủ scope nhưng sai owner hoặc tenant, RS vẫn từ chối tài nguyên.

## 3. Đường đi của request trong hệ thống dùng opaque token

Một ví dụ có AS và Orders Service:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Orders / Policy Store
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>RS: Đọc route, token và chính sách cơ bản
    RS->>AS: POST /introspect (RS xác thực)
    AS-->>RS: active, aud, scope, sub, client_id, exp...
    alt Token sai hoặc không đủ quyền thao tác
        RS-->>C: 401 hoặc 403
    else Token và scope hợp lệ
        RS->>DB: Tìm đơn hàng trong tenant cho phép
        DB-->>RS: Đối tượng + quyền hiện tại
        RS->>RS: Đánh giá object/business policy
        alt Đủ quyền trên đơn hàng
            RS-->>C: 200 OK + dữ liệu được phép
        else Không đủ quyền
            RS-->>C: 403 hoặc 404 theo chính sách
        end
    end
```

Các bước triển khai:

1. **Xác định endpoint và policy tương ứng.** `GET /orders/{id}` có thể yêu cầu `orders.read`; `DELETE /orders/{id}` yêu cầu scope và quyền mạnh hơn.
2. **Nhận token đúng cách.** Dùng header `Authorization: Bearer ...` qua HTTPS; kiểm tra token thiếu, sai định dạng, header trùng lặp hoặc dài bất thường.
3. **Xác minh token với AS hoặc nguồn đáng tin.** Với opaque token, introspection hoặc lookup state; cache chỉ được dùng trong thời hạn và ngữ cảnh hợp lệ.
4. **Kiểm tra audience, scope, thời gian và metadata cần thiết.** Một token đang hoạt động tại AS vẫn có thể không dành cho API này.
5. **Xây dựng ngữ cảnh chủ thể đã được xác minh.** Không lấy `userId` hay `tenantId` trực tiếp từ header của client rồi xem là sự thật.
6. **Tải tài nguyên trong phạm vi tenant và áp dụng policy đối tượng.** Cân nhắc tránh để lộ sự tồn tại của tài nguyên thuộc tenant khác.
7. **Chỉ trả dữ liệu và trường thông tin mà policy cho phép.** Đối với thao tác ghi, kiểm tra ràng buộc tại thời điểm ghi.
8. **Ghi audit và metrics thích hợp.** Ghi lý do quyết định ở mức an toàn, không ghi nguyên văn token Bearer.

## 4. Xác minh opaque access token trước khi cho phép

Opaque token là chuỗi không có cấu trúc claims công khai mà RS có thể dựa vào:

```text
opq_9wRtU5...random-secret...
```

**Không phân tích token như JWT, không đoán scope từ prefix và không tin chuỗi chỉ vì nó có vẻ được AS phát hành.** Nếu AS hỗ trợ RFC 7662, RS gọi introspection endpoint được cấu hình trước:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_9wRtU5...random-secret...&token_type_hint=access_token
```

Ví dụ này minh họa **confidential Resource Server** dùng client authentication. Tùy hệ thống có thể sử dụng mTLS, private-key JWT hoặc cơ chế khác được AS cho phép. `token_type_hint` là gợi ý tùy chọn; nó không quyết định token có hợp lệ hay không. Kênh phải dùng TLS và endpoint introspection phải được AS bảo vệ, tránh bị sử dụng như công cụ dò token.

Phản hồi minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Theo RFC 7662, **`active` là trường bắt buộc trong phản hồi introspection thành công**. Những trường còn lại phụ thuộc AS và hợp đồng tích hợp; không nên giả định luôn được trả về. Giá trị `exp`, nếu có, là Unix timestamp tính bằng **giây**.

### 4.1. RS xử lý phản hồi introspection

| Trường / điều kiện | Quy tắc trước khi allow | Điểm dễ sai |
| --- | --- | --- |
| **`active`** | Phải là boolean `true` | HTTP 200 không có nghĩa token active |
| **AS tin cậy** | Kết quả đến từ endpoint tin cậy qua kênh đã bảo vệ | Chấp nhận metadata do client tự đưa vào |
| **`aud`** | Xác nhận token dành cho đúng RS/API | Tin token chỉ vì cùng issuer |
| **`scope`** | Có đủ scope chính xác cho thao tác | Dùng phép so chuỗi con |
| **`sub` / `client_id`** | Diễn giải đúng chủ thể/client theo grant và policy | Coi mọi token đều đại diện người dùng cuối |
| **`exp`** | Không dùng quá hạn; áp dụng giới hạn khi cache | Cache active quá thời điểm hết hạn |
| **Sender binding** (nếu có) | Kiểm tra chứng cứ ràng buộc người trình token | Đối xử token ràng buộc khóa như Bearer tự do |
| **Quyền tài nguyên** | Phải được RS xác minh riêng | Cho phép mọi bản ghi khi token active |

Nếu AS trả:

```json
{"active": false}
```

RS phải từ chối. **Không suy ra nguyên nhân** từ `active: false`: token có thể hết hạn, bị thu hồi, không tồn tại hoặc không hợp lệ trong ngữ cảnh RS đang introspect.

Nếu phản hồi introspection thiếu `active` hoặc giá trị không đúng kiểu, RS không được cấp quyền. Nếu `active: true` nhưng thiếu metadata **mà chính sách của API bắt buộc**, RS phải có cách xác minh đáng tin tương đương; nếu không, từ chối. 

### 4.2. Endpoint introspection trả lỗi hoặc không sẵn sàng

Khi AS timeout, lỗi TLS, trả HTTP 5xx, hoặc xác thực RS thất bại, RS **chưa có căn cứ** để xác định token hợp lệ trong lần kiểm tra đó. Hệ thống có thể dùng cache còn hạn khi chính sách cho phép; còn lại phải **fail closed**. Đây là sự cố dịch vụ xác minh, không nhất thiết đồng nghĩa token sai. API có thể phản hồi `503 Service Unavailable` theo thiết kế thay vì luôn trả `401`.

## 5. Audience và scope: hai phép kiểm tra độc lập

Giả sử AS phát hành token cho:

```text
audience = https://api.orders.example
scope    = orders.read
subject  = user-42
```

Token này có thể đáp ứng điều kiện cơ bản cho `GET /orders/{id}` tại Orders API. Nó **không** tự đáp ứng các request khác:

| Request | Điều kiện không thỏa | Quyết định |
| --- | --- | --- |
| `GET /orders/ord-123` của user có quyền | Nếu tất cả điều kiện đều đúng | **Allow** |
| `DELETE /orders/ord-123` | Không có `orders.delete` | **Deny** |
| `GET /billing/invoices/inv-3` | Audience là Orders, không phải Billing | **Deny** |
| `GET /orders/ord-999` thuộc tenant khác | Thiếu quyền đối tượng/tenant | **Deny** |
| `GET /orders/ord-123` sau khi token bị thu hồi | Token không còn active theo trạng thái mới | **Deny** |

### 5.1. Scope nói về quyền thao tác

Scope thường là tập chuỗi cách nhau bằng dấu cách, ví dụ:

```text
orders.read orders.export
```

RS cần tách đúng các phần tử và kiểm tra **phần tử chính xác**. Không dùng:

```text
if scopeString.contains("read"): allow   // SAI
```

Vì `orders.read.private` hoặc `billing.read` không nhất thiết cấp quyền `orders.read`. Một endpoint có thể đòi **nhiều scope đồng thời** hoặc **một trong nhiều scope**; phải thể hiện rõ trong policy, tránh phép kiểm tra “có bất kỳ scope nào” sai ngữ nghĩa.

### 5.2. Audience nói về đích nhận token

Audience của token cần khớp định danh RS mà AS và API đã thống nhất, ví dụ `https://api.orders.example`. Không so khớp bằng prefix URI tùy tiện hoặc hostname bên ngoài nếu đây không phải audience đã đăng ký.

```text
expectedAudience = "https://api.orders.example"

if tokenAudience == "https://api.orders.example.attacker.test":
    deny    // không được chấp nhận bằng startsWith(expectedAudience)
```

Với JWT, `aud` có thể là chuỗi hoặc mảng; với introspection, định dạng metadata thực tế phải được định nghĩa trong hợp đồng. Nếu một token có nhiều audience, RS chỉ được chấp nhận khi danh sách đã được xác minh **chứa đúng audience của RS** và chính sách cho phép loại token đa audience đó.

### 5.3. Vậy ai có quyền đọc dữ liệu?

Có scope `orders.read` chỉ là **được ủy nhiệm loại thao tác**. Quyền đọc một đơn hàng cụ thể phụ thuộc vào Resource Owner, subject/client, tenant, mối quan hệ chia sẻ, nhóm công việc hoặc các quy tắc nghiệp vụ.

RS không nên cố biến tên scope thành quyền sở hữu đối tượng. Ví dụ scope `orders.read` không hàm ý `read_all_orders`. Nếu cần quyền quản trị xem mọi đơn, phải định nghĩa một policy riêng có điều kiện kiểm tra và audit phù hợp.

## 6. Phân quyền trên tài nguyên: RBAC, ABAC và ReBAC

Sau khi token hợp lệ, RS vẫn phải xác định **quyền với bản ghi, tài liệu hoặc thao tác cụ thể**. Có ba hướng mô hình phổ biến, thường kết hợp:

| Mô hình | Dựa trên | Ví dụ |
| --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Vai trò được gán cho chủ thể | `support-agent` được xem đơn thuộc bộ phận hỗ trợ theo chính sách |
| **ABAC** (Attribute-Based Access Control) | Thuộc tính subject, resource, action, environment | Chỉ cho sửa đơn chưa khóa, trong tenant hợp lệ và giờ nghiệp vụ cho phép |
| **ReBAC** (Relationship-Based Access Control) | Quan hệ giữa chủ thể và đối tượng | User là owner, người được chia sẻ, thành viên nhóm có quyền trên tài liệu |

Một sản phẩm có thể dùng scope làm **điều kiện cấp quyền chung**, RBAC để phân nhóm vai trò và ReBAC/ABAC để quyết định tài nguyên cụ thể.

### 6.1. Ví dụ kiểm tra đơn hàng theo tenant

Giả sử:

```json
{
  "orderId": "ord-123",
  "tenantId": "tenant-A",
  "ownerId": "user-42",
  "status": "OPEN"
}
```

Ngữ cảnh tin cậy sau khi kiểm tra token:

```json
{
  "subject": "user-42",
  "clientId": "sales-dashboard",
  "allowedTenantIds": ["tenant-A"],
  "scopes": ["orders.read"],
  "audience": "https://api.orders.example"
}
```

Các giá trị trong ngữ cảnh phía trên chỉ là ví dụ nội bộ. Chúng cần được **xác minh từ AS hoặc nguồn chính sách đáng tin**, không phải client tự gửi thông tin rồi được RS tin ngay.

Quy tắc:

```text
canReadOrder(context, order) =
    context.scopes containsExactly "orders.read"
    AND order.tenantId in context.allowedTenantIds
    AND (
        order.ownerId == context.subject
        OR policy.isOrderSharedWith(context.subject, order.id)
        OR policy.hasApprovedSupportAccess(context.subject, order)
    )
```

Nếu token đang hoạt động nhưng `order.tenantId` là `tenant-B`, RS phải từ chối. Dù `orderId` ở tenant A và tenant B vô tình trùng, không thể tra cứu và cho phép chỉ dựa vào ID mà bỏ tenant.

### 6.2. Chống Broken Object Level Authorization (BOLA)

Một lỗi nghiêm trọng: API `GET /orders/{orderId}` lấy bản ghi bằng `orderId` rồi trả về mà **không kiểm tra quyền đối tượng**. Attacker chỉ cần thay ID trong URL để đọc đơn hàng của người khác.

Cách phòng ngừa:

- Kiểm tra chính sách đối tượng tại **mọi endpoint** có ID của tài nguyên, gồm GET, PATCH, DELETE, export, attachment và API batch.
- Nếu có thể, **đưa điều kiện tenant/owner vào truy vấn dữ liệu** để giảm nguy cơ tìm thấy bản ghi ngoài phạm vi.
- Thực thi quyền trên dữ liệu đã tải, đặc biệt khi có quyền chia sẻ hoặc vai trò phức tạp.
- Với batch API, kiểm tra **từng phần tử**, không cho phép cả danh sách chỉ vì token hợp lệ.
- Đối với nội dung trả về, cân nhắc **field-level authorization**: được xem đơn chưa chắc được xem mã thanh toán, số định danh cá nhân hoặc trường nhạy cảm khác.
- Kiểm thử với chủ thể A truy cập ID thuộc chủ thể B, tenant khác, đối tượng đã thu hồi quyền.

Đừng chỉ ẩn nút hoặc URL ở frontend: client có thể gọi trực tiếp API.

## 7. Resource Server tin API gateway bằng cách nào?

Một số hệ thống đặt gateway trước Orders Service. Gateway introspect token và chuyển kết quả đã xác minh xuống backend, giúp tránh việc mỗi service phải introspect lặp lại. Tuy nhiên, đây là **một ranh giới tin cậy mới**.

### 7.1. Hai mô hình triển khai

**Mô hình A — RS tự kiểm tra token:** gateway chuyển access token tới backend và backend introspect/verify token. Backend chủ động xác minh, nhưng Bearer token đi qua nhiều hop; cần bảo vệ TLS, log và quyền của các service.

**Mô hình B — Gateway kiểm tra token, RS dùng ngữ cảnh tin cậy:** gateway phát hoặc chuyển metadata subject/client/scopes/audience sang backend. Backend chỉ được tin metadata này nếu **xác thực được nguồn gateway** và biết metadata đã được gắn với request đang xử lý.

Ví dụ header nội bộ (chỉ minh họa):

```http
GET /internal/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-Subject: user-42
X-Verified-Client: sales-dashboard
X-Verified-Scopes: orders.read
X-Verified-Audience: https://api.orders.example
```

Các header `X-Verified-*` **không tự có chữ ký hoặc tính xác thực**. Client có thể tự gửi các header cùng tên. Để dùng mô hình này:

1. Gateway **xóa/ghi đè mọi header danh tính do client gửi** trước khi chèn metadata mới.
2. Backend chỉ nhận từ **gateway đã xác thực** bằng mTLS/service identity và kiểm soát mạng hoặc bằng chứng có chữ ký hợp lệ.
3. Chặn đường truy cập backend công khai có thể bỏ qua gateway.
4. Backend kiểm tra audience, scope và quyền tài nguyên theo hợp đồng tin cậy; không vì tin gateway mà bỏ hoàn toàn phân quyền.
5. Nếu dùng token nội bộ có chữ ký, kiểm tra issuer, audience, TTL, ràng buộc ngữ cảnh và cơ chế chống dùng lại phù hợp.

Không để backend tùy ý tin `X-User-Id: admin` hoặc `X-Tenant-Id: tenant-A` chỉ vì nó đến qua một kết nối HTTP nội bộ.

### 7.2. Phân quyền tập trung hay phân quyền tại từng service?

Gateway thích hợp để áp chính sách chung: token có active, audience, route scope, giới hạn lưu lượng. Nhưng chính sách liên quan **đơn hàng có thể bị hủy, chủ thể được chia sẻ, trạng thái tài nguyên** thường nằm ở backend. Có thể dùng một **Policy Decision Point (PDP)** chung để đánh giá policy, còn RS là **Policy Enforcement Point (PEP)**, nhưng RS phải tin kết quả PDP qua kênh an toàn và xử lý khi PDP lỗi theo quy tắc không mở quyền.

Không nên giả định chỉ có gateway mới là PEP hoặc RS chỉ là nơi truy vấn dữ liệu. Điểm thực thi cuối phải bảo vệ mọi đường gọi tới dữ liệu.

## 8. Ví dụ chính sách theo endpoint

Một bảng policy giúp giảm sai sót giữa các endpoint:

| Endpoint | Phương thức | Scope tối thiểu | Điều kiện nghiệp vụ |
| --- | --- | --- | --- |
| `/orders/{id}` | GET | `orders.read` | Chủ sở hữu, người được chia sẻ hoặc support được phê duyệt |
| `/orders/{id}` | PATCH | `orders.write` | Thuộc cùng tenant, có quyền sửa, trạng thái chưa khóa |
| `/orders/{id}` | DELETE | `orders.delete` | Vai trò quản trị phù hợp và điều kiện xóa được thỏa mãn |
| `/orders/{id}/attachments` | GET | `orders.attachments.read` | Đủ quyền đọc đơn **và** quyền trên tệp đính kèm |
| `/orders/export` | POST | `orders.export` | Giới hạn tập bản ghi, mục đích export, quota và audit |
| `/orders/search` | GET | `orders.read` | Kết quả lọc theo đối tượng và tenant được phép |

Đặc biệt với **list/search/export**, kiểm tra một lần ở route chưa đủ. Nếu truy vấn có thể trả nhiều bản ghi, kết quả phải được giới hạn theo quyền của chủ thể trước khi trả về. Nếu dùng cache dữ liệu, cache phải giữ đúng tenant/chủ thể/phạm vi và các thay đổi quyền liên quan.

### 8.1. Trạng thái tài nguyên có thể thay đổi

Có `orders.write` và là owner chưa đủ để sửa một đơn đã khóa sổ. Policy cần xét `order.status` tại thời điểm quyết định. Với thao tác ghi, kiểm tra quyền và thay đổi dữ liệu phải có tính nhất quán phù hợp.

Ví dụ:

```text
UPDATE orders
SET note = :newNote
WHERE id = :orderId
  AND tenant_id = :authorizedTenant
  AND status = 'OPEN'
  AND owner_id = :verifiedSubject
```

Đây là một **mô thức kiểm soát bằng điều kiện truy vấn**, không phải câu SQL hoàn chỉnh cho mọi hệ thống. Cần kiểm tra số dòng bị cập nhật, phân biệt tài nguyên không tồn tại/không đủ quyền/trạng thái đã thay đổi và áp dụng thêm chính sách nếu có người được chia sẻ hoặc quyền admin.

## 9. Pseudocode: pipeline allow/deny dễ kiểm tra

Ví dụ pseudocode cho Orders API nhận opaque token:

```text
function handleGetOrder(request):
    policy = resolveStrictRoutePolicy("GET", "/orders/{id}")
    if policy missing:
        return denyByDefault()

    token = parseSingleBearerAuthorizationHeader(request)
    if token missing or malformed:
        return unauthorized()

    introspection = introspectWithTrustedASOrValidCache(
        token,
        context = { issuer: POLICY_ISSUER, resource: ORDERS_AUDIENCE }
    )

    if introspection is temporarily unavailable:
        return serviceUnavailableWithoutAccess()

    if introspection.active is not exactly true:
        return unauthorizedInvalidToken()

    if !confirmIssuerAndAudience(introspection, POLICY_ISSUER, ORDERS_AUDIENCE):
        return unauthorizedInvalidToken()

    if !confirmTokenTimeAndSenderConstraints(introspection, request):
        return unauthorizedInvalidToken()

    if subjectOrClientMetadataRequiredButAbsent(introspection):
        return unauthorizedInvalidToken()

    scopes = parseExactScopes(introspection.scope)
    if "orders.read" not in scopes:
        return forbiddenInsufficientScope()

    principal = buildVerifiedPrincipal(introspection)
    tenant = resolveAuthorizedTenant(request, principal)
    if tenant not authorized:
        return forbiddenOrConceal()

    order = ordersRepository.findScoped(tenant, request.orderId)
    if order absent:
        return notFound()

    decision = policyEngine.canReadOrder(principal, order)
    if decision != ALLOW:
        return forbiddenOrConceal()

    return 200 with fieldsAuthorizedFor(principal, order)
```

**Điểm cần chú ý:**

- `introspectWithTrustedASOrValidCache` chỉ trả dữ liệu từ AS đáng tin hoặc cache **còn hạn và đúng ngữ cảnh**.
- `confirmIssuerAndAudience` kiểm tra issuer qua cấu hình kết nối và metadata theo hợp đồng; nếu `iss` không có trong introspection nhưng endpoint đã xác thực đúng một AS tin cậy, có thể dùng bảo đảm tương đương đã được thiết kế. Audience cũng cần được xác minh bằng metadata hoặc cơ chế tương đương đáng tin.
- `confirmTokenTimeAndSenderConstraints` áp các giới hạn thời gian và ràng buộc mTLS/DPoP nếu token thuộc loại đó; không dùng logic Bearer tự do cho sender-constrained token.
- Mỗi nhánh `return` đều kết thúc xử lý và không chuyển request đến đường trả dữ liệu.
- **Không tự viết code phân tích mật mã hoặc introspection thiếu xác thực** chỉ dựa vào pseudocode này.

## 10. Trả 401, 403, 404 hay 503?

Phản hồi lỗi cần đúng ý nghĩa và **không rò rỉ thông tin không cần thiết**.

| Tình huống | Phản hồi thường phù hợp | Ý nghĩa |
| --- | --- | --- |
| Endpoint bảo vệ không có Bearer token | `401 Unauthorized`, challenge Bearer | Cần token hợp lệ |
| Token sai/hết hạn/đã thu hồi | `401` với `invalid_token` khi phù hợp | Xác thực token thất bại |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden` với `insufficient_scope` khi phù hợp | Quyền ủy nhiệm không đủ |
| Token hợp lệ, đủ scope nhưng không có quyền trên đối tượng | `403` hoặc `404` theo chính sách | Quyền tài nguyên không đủ |
| Đối tượng thật sự không tồn tại | `404 Not Found` | Không có tài nguyên phù hợp |
| AS introspection timeout và không có cache hợp lệ | `503 Service Unavailable` hoặc mã sự cố phù hợp | Chưa có bằng chứng để cho phép |
| Request sai định dạng không thuộc lỗi token | `400 Bad Request` khi phù hợp | Dữ liệu request không hợp lệ |

Với OAuth 2.0 Bearer Token Usage (RFC 6750), `WWW-Authenticate` diễn đạt cách client xác thực và một số lỗi token. Ví dụ cho token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Với token hợp lệ nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Thông tin lỗi có thể bị rút gọn nhằm tránh tiết lộ trạng thái tài khoản, tài nguyên hoặc chính sách nội bộ. Đối với request thiếu hoàn toàn thông tin xác thực, không nhất thiết phải gắn `error="invalid_token"`; vẫn có thể gửi challenge Bearer.

**HTTP 404 để che giấu tài nguyên** là một lựa chọn cho kiểm soát truy cập đối tượng theo chính sách, tránh xác nhận tài nguyên của người khác tồn tại. Không dùng 404 như cách che mọi sự cố xác minh token rồi làm mất tín hiệu vận hành.

## 11. Thu hồi token, thời hạn và cache ảnh hưởng tới allow/deny

Trong mô hình opaque token, AS có thể thu hồi token trước hạn. Lần introspection mới nhận `active: false` sẽ khiến RS từ chối. Nhưng nếu RS cache kết quả cũ, có thể xuất hiện **cửa sổ chấp nhận token đã thu hồi**.

### 11.1. Ví dụ cache tạo độ trễ thu hồi

| Thời điểm | Trạng thái | Kết quả có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | RS introspect: `active: true`, cache 30 giây | Token qua bước validation |
| 10:00:01 | AS thu hồi token | Trạng thái AS chuyển inactive |
| 10:00:10 | RS nhận request mới | RS có thể vẫn thấy cache active |
| 10:00:30 | Cache hết hạn | RS introspect lại và nhận `active: false` |

TTL 30 giây là ví dụ. Nếu hệ thống phải ngừng cấp quyền trong 5 giây sau khi thu hồi, cần **TTL ngắn hơn, invalidation chủ động hoặc introspection mới** theo nhu cầu. Không thể vừa cache trạng thái active lâu vừa khẳng định thu hồi có hiệu lực tức thời.

### 11.2. Các nguyên tắc cache an toàn

- Chỉ cache phản hồi từ AS tin cậy; namespace cache theo **issuer, RS/caller context** khi thông tin introspection phụ thuộc người gọi.
- Cache key có thể dùng **HMAC/hash phù hợp của token** để tránh token Bearer xuất hiện nguyên văn trong key/log; bảo vệ hệ thống cache và các metadata đi kèm.
- Với `exp`, TTL của cache tích cực không được vượt **thời gian còn lại của token**, có tính đến độ lệch đồng hồ:
  
  `TTL = max(0, min(maxCacheTTL, exp - now - clockSkewMargin))`.
- Nếu `exp` không được AS cung cấp, phải giới hạn TTL bằng chính sách hữu hạn, hoặc không cache kết quả active ở endpoint nhạy cảm.
- **Cache metadata token** không tự động cho phép **cache quyền trên bản ghi**. Quyền tenant, owner và trạng thái đối tượng có thể thay đổi nhanh hơn TTL introspection.
- Khi AS hỗ trợ sự kiện thu hồi, cân nhắc invalidation trên mọi replica và quy trình đồng bộ lại khi mất sự kiện.
- Không dùng cache hết hạn làm bằng chứng khi AS gặp lỗi; không gán `active: true` cho token chưa từng được kiểm tra.

### 11.3. JWT access token khác ở đâu?

Với JWT access token dạng **JWS**, RS có thể xác minh chữ ký và các claim như `iss`, `aud`, `exp`, `nbf`, `typ` theo profile bằng khóa tin cậy/JWKS. Điều đó giúp giảm gọi AS, nhưng **chữ ký hợp lệ và `exp` chưa qua không cho RS biết token đã bị thu hồi ở AS**.

Nếu yêu cầu thu hồi sớm, cần cơ chế như denylist, sự kiện thu hồi, introspection JWT hoặc thời hạn token ngắn. Sau khi JWT qua token validation, các bước **scope, tenant và quyền tài nguyên** vẫn giống trường hợp opaque token.

## 12. Khi RS phụ thuộc các dịch vụ chính sách khác

Nhiều hệ thống kiểm tra quyền tại **policy engine**, **database**, **authorization microservice** hoặc permission store. Phải xác định rõ hành vi khi một nguồn cần thiết không khả dụng:

| Thành phần lỗi | Rủi ro nếu bỏ kiểm tra | Hành vi khuyến nghị |
| --- | --- | --- |
| AS introspection | Chấp nhận token giả hoặc đã thu hồi | Fail closed; cache hợp lệ chỉ khi chính sách cho phép |
| Gateway xác minh danh tính | Header giả mạo đi thẳng tới backend | Yêu cầu service identity/metadata xác thực, không cho bypass |
| Policy Decision Point | Bỏ qua tenant/ACL | Không cấp quyền khi thiếu quyết định tin cậy |
| Database quyền chia sẻ | Trả đối tượng mà chưa biết ai được phép | Từ chối hoặc báo sự cố, không “allow all” |
| Cache quyền tài nguyên | Có thể còn quyền cũ sau thay đổi | TTL/invalidation và kiểm tra mới theo yêu cầu |
| Đồng bộ thời gian | Chấp nhận token ngoài cửa sổ hiệu lực | Giám sát skew và giới hạn cho phép nhỏ |

**Fail closed** nghĩa là không cấp quyền khi không chứng minh được các điều kiện bắt buộc. Việc trả 503 cho dependency lỗi có thể hợp lý hơn trả 401, nhưng trong cả hai trường hợp **request không được chuyển đến đường trả dữ liệu**.

### 12.1. Tránh lỗi TOCTOU khi cập nhật dữ liệu

*Time-of-check to time-of-use* (TOCTOU) là tình huống kiểm tra quyền ở một thời điểm nhưng dữ liệu/quyền thay đổi trước lúc thực hiện thao tác. Ví dụ user được phép sửa đơn lúc 10:00:00, nhưng quản trị viên khóa đơn lúc 10:00:01; request PATCH đến database lúc 10:00:02.

Với thao tác nhạy cảm, cần:

1. Kiểm tra quyền trong transaction hoặc thực hiện **conditional update** chứa điều kiện tenant, trạng thái, phiên bản và quyền.
2. Dùng version/optimistic locking hoặc cơ chế khóa phù hợp để tránh trạng thái bị thay đổi ngay sau kiểm tra.
3. Xác định rõ transaction boundary và dữ liệu nào có thể thay đổi không đồng bộ.
4. Nếu quyền bị thu hồi giữa chừng, áp dụng chính sách nhất quán về thời điểm quyết định; với thao tác quan trọng có thể bắt buộc kiểm tra lại.
5. Ghi audit quyết định và kết quả thực thi, gồm actor, action, resource ID, tenant, thời điểm và chính sách, tránh ghi credential thô.

Kiểm tra token hợp lệ tại đầu request **không bảo đảm** mọi điều kiện nghiệp vụ vẫn đúng khi ghi dữ liệu.

## 13. Những sai lầm khiến RS cho phép truy cập quá mức

### 13.1. Chỉ kiểm tra token có tồn tại

```text
if Authorization header not empty:
    allow  // SAI
```

Một chuỗi ngẫu nhiên không phải token hợp lệ. Opaque phải được kiểm tra với nguồn tin cậy; JWT phải verify chữ ký/claims đúng cấu hình.

### 13.2. Đồng nhất `active: true` với allow

```text
if introspection.active == true:
    return order  // SAI: thiếu aud, scope, owner và tenant
```

`active` chỉ là một phần của token validation. Luôn kiểm tra audience, scope và quyền đối tượng.

### 13.3. Bỏ kiểm tra audience vì cùng issuer

Token dành cho Billing API vẫn có thể do AS của Orders API phát hành. Nếu Orders API chỉ tin issuer và không kiểm tra audience, sẽ tạo nguy cơ **cross-resource token replay**.

### 13.4. Dùng scope thay quyền dữ liệu

Scope `orders.read` **không phải** `orders.read.all`. Người dùng không được đọc đơn của người khác chỉ vì token có scope chung.

### 13.5. Tin header danh tính do client đưa

`X-Verified-Subject: admin` chỉ là văn bản nếu không có cơ chế bảo vệ từ gateway hoặc nguồn metadata đã xác minh. Backend phải chứng thực caller trước khi tin.

### 13.6. Kiểm tra chỉ ở GET, bỏ PATCH/DELETE/export/batch

Một số API có kiểm tra quyền khi đọc nhưng không kiểm tra khi sửa, xóa hoặc xuất dữ liệu. Cần policy cho **từng action và từng tài nguyên**.

### 13.7. Khi AS lỗi thì tạm thời allow

Cho phép request khi introspection timeout biến sự cố AS thành lỗ hổng cấp quyền. Dùng cache đúng hạn theo chính sách hoặc fail closed.

### 13.8. Cache quyết định allow quá lâu

Quyền của user, tenant hoặc trạng thái đơn có thể thay đổi sau khi token được phát hành. Cache token validation và cache object authorization là **hai thứ khác nhau**; cả hai cần quy tắc làm mới riêng.

## 14. Bộ kiểm thử quyết định allow/deny

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Không có token trên route bảo vệ | Từ chối 401 |
| Token opaque ngẫu nhiên chưa từng được AS phát hành | Từ chối |
| Introspection trả HTTP 200 và `active: false` | Từ chối |
| Introspection thiếu `active` hoặc sai kiểu | Từ chối |
| Introspection `active: true` nhưng thiếu audience bắt buộc | Từ chối trừ khi có bằng chứng tương đương tin cậy |
| Token active nhưng `aud` là Billing thay vì Orders | Từ chối |
| Token active, đúng aud nhưng thiếu `orders.read` | Từ chối 403 khi phù hợp |
| Token đúng aud/scope nhưng `sub` không có quyền đơn hàng | Từ chối 403/404 theo policy |
| ID đối tượng thuộc tenant khác nhưng giống định dạng ID hợp lệ | Từ chối, không truy cập chéo tenant |
| Token hợp lệ, user được chia sẻ đơn hàng | Allow nếu chính sách chia sẻ còn hiệu lực và các điều kiện khác đạt |
| User có `orders.write` nhưng đơn đã khóa | Từ chối thao tác ghi |
| User đọc danh sách orders | Chỉ trả các đơn mà user/tenant có quyền |
| User batch delete nhiều ID, trong đó một ID không có quyền | Không xóa trái phép ID đó; hành vi batch được định nghĩa rõ |
| AS timeout, không có cache hợp lệ | Không cấp quyền, trả lỗi dependency phù hợp |
| AS timeout, cache token còn hạn và đúng ngữ cảnh | Xử lý theo chính sách TTL và mục tiêu thu hồi |
| Token bị thu hồi nhưng cache active chưa hết hạn | Đo độ trễ thu hồi và xác nhận không vượt cam kết |
| Request giả mạo header danh tính gateway | Backend từ chối hoặc bỏ qua header giả |
| Client gọi thẳng vào backend bỏ qua gateway | Bị chặn bởi network/service identity hoặc backend validation |
| JWT có chữ ký đúng nhưng `exp` đã qua hoặc `aud` sai | Từ chối |
| Hai request cùng cập nhật đơn khi quyền/trạng thái thay đổi | Không ghi trái chính sách do race/TOCTOU |

Kiểm thử nên bao phủ cả đường gọi **qua gateway, qua service nội bộ, qua batch/export** và các trường hợp policy thay đổi giữa lúc request đang chạy.

### 14.1. Quan sát quyết định cấp quyền

Nên thu thập metrics/tracing giúp trả lời:

- Tỷ lệ **allow/deny** theo endpoint, loại nguyên nhân và tenant ở mức tổng hợp.
- Số token bị từ chối vì inactive, audience mismatch, thiếu scope hoặc hết hạn.
- Thời gian introspection, cache hit/miss và sự cố kết nối AS.
- Số lần thiếu metadata cần thiết, lỗi policy engine hoặc lỗi đồng bộ quyền.
- Thời gian thực tế từ thu hồi token đến khi tất cả RS từ chối.
- Tỷ lệ lỗi phân quyền đối tượng và các lần thử truy cập chéo tenant.

**Không ghi nguyên văn access token, refresh token, Authorization header hoặc response introspection chứa bí mật vào log/tracing.** Audit nên chứa thông tin vừa đủ như request ID, actor ID có kiểm soát, action, resource ID và kết quả quyết định; hạn chế dữ liệu nhạy cảm.

## 15. Checklist cho đội xây dựng Resource Server

1. **Xác định contract với AS**: issuer đáng tin, audience chính xác, scopes, metadata cần có và trạng thái token.
2. **Xác định cơ chế validation**: introspection/lookup cho opaque; xác minh chữ ký và claims cho JWT; token type được chấp nhận.
3. **Bảo vệ đường truyền**: HTTPS, xác thực caller của introspection, tránh token trong URL/log; cân nhắc sender-constrained token nếu cần.
4. **Quy định route policy**: phương thức, audience, scope, public/private endpoint; mặc định từ chối route không xác định.
5. **Xây dựng verified principal**: subject/client/tenant phải đến từ nguồn tin cậy, không dùng trực tiếp header tự khai.
6. **Thực thi quyền tài nguyên**: owner, tenant, role, relation, state và field-level policy, bao phủ list/search/export/batch.
7. **Thiết kế lỗi chuẩn**: phân biệt 401 invalid_token, 403 thiếu scope/quyền, 404 che giấu đối tượng và 503 lỗi dịch vụ xác minh.
8. **Chốt TTL và thu hồi**: introspection cache chỉ có hạn, theo `exp`, invalidation/refresh khi cần, đo mục tiêu hiệu lực thu hồi.
9. **Thiết kế fail closed**: AS, policy engine, database hoặc gateway lỗi không được biến thành cho phép toàn bộ.
10. **Kiểm soát cạnh tranh**: transaction/conditional write cho thao tác nhạy cảm; tránh TOCTOU.
11. **Kiểm thử nhiều ngữ cảnh**: token sai issuer/audience/scope, user/tenant khác, quyền thay đổi, revoke, AS timeout và backend bypass.
12. **Giám sát và audit an toàn**: ghi đủ lý do phục vụ vận hành nhưng không lộ Bearer credential.

**Nguyên tắc kết thúc:** Resource Server chỉ **cho phép truy cập** sau khi đã có chứng cứ token đáng tin và còn hiệu lực, đúng audience và đủ scope, đồng thời subject/client được phép thực hiện **hành động cụ thể trên tài nguyên cụ thể**. Với opaque access token, introspection cung cấp thông tin cần thiết để bắt đầu quyết định; **chính sách của RS mới quyết định request được phép làm gì với dữ liệu**.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** vai trò OAuth 2.0, scope, access token và Resource Server.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer header, `invalid_token`, `insufficient_scope` và `WWW-Authenticate`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata token và bảo vệ introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** yêu cầu thu hồi token và tác động đến trạng thái.
- **RFC 7519 — JSON Web Token (JWT):** claims `iss`, `aud`, `sub` và `exp`.
- **RFC 8725 — JSON Web Token Best Current Practices:** validation JWT, thuật toán, trust và ngăn nhầm loại token.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile JWT access token và yêu cầu kiểm tra tại Resource Server.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** giới hạn token theo Resource Server đích.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token và chứng minh người trình token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các hướng dẫn bảo mật OAuth 2.0.
