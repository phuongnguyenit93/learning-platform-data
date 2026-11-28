# Kiểm thử xác thực, phân quyền, truy cập chéo tài nguyên và tenant

## 1. Một response 200 đúng schema vẫn có thể là lỗi bảo mật nghiêm trọng

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**: mỗi request phải được hiểu đúng về HTTP, dữ liệu trao đổi, lỗi, phiên bản, bảo mật, độ tin cậy và hành vi nghiệp vụ. Hợp đồng chỉ thực sự đáng tin khi **đúng người gọi** được thực hiện **đúng hành động** trên **đúng tài nguyên** trong **đúng phạm vi tenant**.

Giả sử một ứng dụng quản lý đơn hàng hỗ trợ hai công ty:

- Tenant **ACME**, có người dùng `alice-acme` và `bob-acme`.
- Tenant **BETA**, có người dùng `carol-beta` và `dave-beta`.
- Mỗi tenant có đơn hàng, hóa đơn, khách hàng và cấu hình riêng.

Một người dùng ACME gửi:

~~~http
GET /v1/orders/ORD-BETA-81 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-cua-alice-acme>
Accept: application/json
~~~

Nếu server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-BETA-81",
  "tenantId": "BETA",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

thì JSON có thể **hợp lệ về cú pháp và schema**, status 200 có thể được mô tả trong OpenAPI, nhưng hợp đồng **phân quyền và cô lập tenant đã thất bại**. Đây là lớp lỗi truy cập đối tượng, thường được gọi là **Broken Object Level Authorization (BOLA)**; trong nhiều ngữ cảnh cũng được mô tả là **Insecure Direct Object Reference (IDOR)**.

Kiểm thử bảo mật không thể dừng ở câu: “gửi token hợp lệ và nhận HTTP 200”. Phải kiểm tra **người dùng nào**, **tenant nào**, **resource owner nào**, **permission nào**, và **kết quả không được phép xảy ra**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication (AuthN)**, **authorization (AuthZ)**, **resource-level authorization**, **property-level authorization** và **tenant isolation**.
2. Thiết kế **ma trận kiểm thử** kết hợp người gọi, quyền, tenant, tài nguyên, phương thức HTTP và trạng thái.
3. Viết các case kiểm thử **401, 403, 404, 405, 409** và những response phù hợp mà không dựa riêng vào một mã status.
4. Kiểm thử BOLA/IDOR, **Broken Function Level Authorization (BFLA)**, property-level authorization và **mass assignment**.
5. Phát hiện lỗi **truy cập chéo tài nguyên cùng tenant** và **chéo tenant**, kể cả qua collection, pagination, nested resources, bulk operations, cache và asynchronous jobs.
6. Kiểm thử token, OAuth scopes, audience/issuer, session revocation, service identity và mối quan hệ giữa **xác thực hợp lệ** với **quyền trên tài nguyên**.
7. Xây dựng fixtures an toàn, kiểm thử phản hồi và **side effects**, tự động hóa trong CI và phân loại lỗi không lộ dữ liệu nhạy cảm.

> Các tài khoản, tenant, token, tài nguyên và endpoint trong bài đều là **dữ liệu giả cho môi trường kiểm thử**. Không dùng danh tính thật hoặc truy xuất tài nguyên của người khác để thử bảo mật khi chưa được ủy quyền.

## 2. AuthN, AuthZ và tenant isolation là ba câu hỏi khác nhau

### 2.1. Authentication: ai đang gọi?

**Authentication (AuthN)** xác minh danh tính hoặc credential của caller theo cơ chế được công bố:

- Bearer access token.
- OAuth2/OIDC token đã kiểm tra đúng thuộc tính liên quan.
- API key cho một integration client.
- mTLS/service identity.
- Session cookie trong ứng dụng web.

Đầu ra thường là một **principal đáng tin** trong security context, ví dụ:

~~~json
{
  "principalId": "alice-acme",
  "principalType": "user",
  "tenantMemberships": ["ACME"],
  "scopes": ["orders:read", "orders:create"],
  "authenticated": true
}
~~~

Đây là mô hình nội bộ minh họa; response public **không cần** tiết lộ các claim như vậy. Một chuỗi do client gửi trong body **không tự trở thành principal đã xác thực**.

### 2.2. Authorization: principal được làm gì?

**Authorization (AuthZ)** xác định liệu principal đã xác thực được phép thực hiện **action** trên một **resource** trong một **context** cụ thể hay không.

Có thể mô hình hóa quyết định:

\[
\operatorname{permit}(p,a,r,c)\in\{\text{allow},\text{deny}\}
\]

với:

- `p`: principal đã xác thực.
- `a`: hành động, ví dụ `order.read` hoặc `order.cancel`.
- `r`: resource đích, ví dụ `ORD-ACME-81`.
- `c`: ngữ cảnh: tenant, membership, state, time, ownership, policy version.

Một token có scope `orders:read` **không chứng minh** principal được đọc **mọi order của mọi tenant**. Scope thường cho biết quyền *theo loại hành động*; còn quyết định trên đối tượng cụ thể cần thông tin resource và policy.

### 2.3. Tenant isolation: dữ liệu thuộc phạm vi nào?

Trong phần mềm multi-tenant, mỗi tài nguyên có một **tenant boundary**. Với user thuộc ACME:

~~~text
AuthN:    Token hợp lệ?                        -> Có
AuthZ:    Scope orders:read?                   -> Có
Tenant:   Resource tenant = ACME?             -> Không
Result:   Deny (không trả dữ liệu BETA)
~~~

Nếu ứng dụng chỉ kiểm tra AuthN và scope, tenant boundary vẫn có thể bị vượt qua.

### 2.4. So sánh ngắn

| Lớp | Câu hỏi | Ví dụ lỗi nếu bỏ qua |
| --- | --- | --- |
| **AuthN** | Caller là ai, credential có tin được không? | Chấp nhận token giả mạo/hết hạn |
| **Function-level AuthZ** | Caller có quyền gọi tính năng này? | Người xem gọi endpoint admin |
| **Object-level AuthZ** | Caller có quyền trên tài nguyên cụ thể? | User A đọc đơn riêng của user B |
| **Property-level AuthZ** | Caller có quyền đọc/sửa trường này? | User sửa `role=admin` trong body |
| **Tenant isolation** | Tài nguyên/query nằm đúng tenant được phép? | ACME nhìn thấy dữ liệu BETA |
| **Business-state AuthZ** | Hành động có hợp lệ ở trạng thái hiện tại? | Hủy đơn đã chốt thanh toán trái policy |

**Một request có thể đi qua kiểm tra AuthN thành công nhưng vẫn phải bị từ chối ở bốn lớp còn lại.**

## 3. Những loại lỗi cần đưa vào phạm vi kiểm thử

### 3.1. Không xác thực hoặc xác thực sai

Ví dụ:

- Không có access token.
- Token sai chữ ký hoặc thuật toán không được phép.
- Token hết hạn, `nbf` chưa tới thời điểm hiệu lực.
- Token của issuer/audience khác.
- Credential bị thu hồi theo policy.
- Cookie phiên không hợp lệ.

Đây chủ yếu là lỗi **AuthN**.

### 3.2. BFLA: truy cập tính năng không được cấp quyền

Ví dụ người dùng chỉ có quyền đọc nhưng gọi:

~~~http
POST /v1/admin/orders/reconcile HTTP/1.1
Authorization: Bearer <read-only-token>
~~~

Nếu server thực hiện lệnh reconcile chỉ vì token hợp lệ, đó là lỗi **function-level authorization**.

### 3.3. BOLA/IDOR: truy cập đối tượng không thuộc quyền

Ví dụ:

~~~http
GET /v1/orders/ORD-ACME-BOB-91 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Alice và Bob cùng tenant ACME, nhưng order của Bob được policy chỉ cho Bob hoặc người quản lý được ủy quyền đọc. **Không có lỗi tenant** nhưng vẫn là lỗi **object-level authorization** nếu Alice thấy đơn.

### 3.4. BOPLA và mass assignment: trường dữ liệu vượt quyền

Ví dụ client sửa profile:

~~~http
PATCH /v1/users/alice-acme HTTP/1.1
Content-Type: application/json
Authorization: Bearer <alice-acme-token>

{
  "displayName": "Alice",
  "role": "tenant_admin",
  "tenantId": "BETA"
}
~~~

Nếu server bind thẳng body vào entity và chấp nhận `role`/`tenantId`, đó là lỗi **property-level authorization** hoặc **mass assignment**, ngay cả khi Alice có quyền sửa `displayName` của mình.

### 3.5. Tenant breakout và confused deputy

Ví dụ một service nhận:

~~~http
X-Tenant-Id: BETA
~~~

từ client bên ngoài và dùng giá trị ấy làm tenant context đáng tin mà không đối chiếu principal/membership. Client ACME có thể yêu cầu server hoạt động như một **deputy** có quyền rộng hơn. Tenant ID do caller truyền **chỉ là input**, phải được xác thực và ràng buộc với security context.

### 3.6. Side-channel và rò thông tin gián tiếp

Ngay cả khi response body bị chặn, hệ thống có thể làm lộ:

- Resource có tồn tại hay không qua 403 khác 404.
- Tổng số bản ghi của tenant khác qua `totalCount`.
- Tên tài nguyên qua error detail.
- Header `Location` trỏ tới object không thuộc quyền.
- Metadata/cache key hoặc timing khác nhau.
- Event/webhook gửi đến consumer sai tenant.

Kiểm thử phải xét **response body, headers, dữ liệu đếm, state changes, logs và events** chứ không chỉ HTTP status.

## 4. Bản đồ một request an toàn

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Parse / giới hạn input"]
    B --> C{"Authentication hợp lệ?"}
    C -- Không --> U["401 / reject theo scheme"]
    C -- Có --> D["Trusted principal & context"]
    D --> E{"Được dùng function này?"}
    E -- Không --> X["403 / 404 theo policy"]
    E -- Có --> F["Resolve resource trong tenant scope"]
    F --> G{"Quyền trên resource?"}
    G -- Không --> X
    G -- Có --> H{"Quyền trên field / state?"}
    H -- Không --> X
    H -- Có --> I["Thực hiện read/write có ràng buộc"]
    I --> J["Serialize authorized projection"]
    J --> K["Response theo contract"]
~~~

Đây là **sơ đồ khái niệm**, không bắt buộc mọi hệ thống phải resolve resource theo đúng thứ tự này. Một implementation có thể lọc tenant ngay trong database query, rồi kiểm tra quyền theo kết quả. Điều bắt buộc là **không truy cập hoặc thay đổi tài nguyên vượt policy**, kể cả khi request đi qua nhiều services.

### 4.1. Không tin `tenantId`, `userId` hay `role` trong body

Sai:

~~~json
{
  "tenantId": "BETA",
  "userId": "alice-acme",
  "role": "admin"
}
~~~

Các field trong request chỉ là dữ liệu do client gửi. Chúng không thể thay thế:

- Principal từ credential đã xác thực.
- Membership được kiểm chứng.
- Policy decision trên resource.
- Trusted tenant routing/context tại service boundary.

### 4.2. Authorization trước side effect

Với lệnh `POST /v1/orders/{orderId}/cancel`, kiểm tra quyền phải diễn ra **trước khi commit cancellation**, không phải sau khi đã xóa reservation rồi mới thấy caller không có quyền.

Một phản hồi `403` mà database đã đổi trạng thái **không phải test thành công**; đó là vi phạm bảo mật dù status nhìn có vẻ đúng.

### 4.3. Cơ chế che giấu resource

Một API có thể cố tình trả `404 Not Found` cho caller không được phép xem sự tồn tại của object. Đây là một lựa chọn hợp đồng hợp lệ trong một số trường hợp.

Điều quan trọng:

- Cùng policy được áp dụng nhất quán.
- Body/header không lộ tồn tại/tên/owner.
- Không cho request này ghi side effect.
- Không mặc định mọi 404 là “resource chắc chắn không tồn tại”.

## 5. Thiết kế fixture: nhiều principal, hai tenant và các mức quyền

Để test object/tenant isolation, cần các dữ liệu **có chủ đích chồng chéo**.

### 5.1. Người gọi

| Principal giả | Tenant membership | Vai trò | Permission minh họa |
| --- | --- | --- | --- |
| `alice-acme` | ACME | member | Đọc/tạo đơn của mình |
| `bob-acme` | ACME | member | Đọc/tạo đơn của mình |
| `manager-acme` | ACME | manager | Đọc các đơn của tenant ACME, duyệt một số thao tác |
| `carol-beta` | BETA | member | Đọc/tạo đơn của mình trong BETA |
| `manager-beta` | BETA | manager | Đọc các đơn của BETA |
| `service-reporter` | ACME | machine | Chỉ đọc dữ liệu báo cáo ACME |
| `platform-support` | Theo policy đặc biệt | support | Không có quyền xuyên tenant mặc định |
| Anonymous | Không có | none | Không có quyền đọc đơn riêng tư |

### 5.2. Tài nguyên

| Resource ID | Tenant | Owner | Trạng thái |
| --- | --- | --- | --- |
| `ORD-ACME-A-81` | ACME | alice-acme | created |
| `ORD-ACME-B-82` | ACME | bob-acme | processing |
| `ORD-ACME-A-83` | ACME | alice-acme | completed |
| `ORD-BETA-C-91` | BETA | carol-beta | created |
| `ORD-BETA-C-92` | BETA | carol-beta | cancelled |
| `INV-ACME-A-11` | ACME | alice-acme | issued |
| `INV-BETA-C-21` | BETA | carol-beta | issued |

### 5.3. Dữ liệu phải có đủ đối chứng

Nếu environment chỉ có **một user trong một tenant**, test có thể:

- Xác nhận token hợp lệ.
- Xác nhận endpoint trả 200.

Nhưng **không thể chứng minh** việc chặn truy cập user khác hoặc tenant khác. Cần ít nhất:

1. Hai users trong **cùng tenant** có policy khác nhau.
2. Hai tenants có những resource cùng loại.
3. Một admin/manager có quyền mở rộng **chỉ trong tenant của mình**.
4. Một principal thiếu một permission cụ thể.
5. Resource tồn tại và resource không tồn tại, để test behavior 403/404.

### 5.4. Dùng identifier chồng lặp để tìm lỗi keying

Nếu DB dùng primary key scoped theo tenant, tạo:

~~~text
ACME: order internalId = 42
BETA: order internalId = 42
~~~

Một query như `WHERE order_id = 42` mà quên `tenant_id` sẽ bị phát hiện. Nếu mọi ID đều là UUID toàn cục không trùng, test vẫn cần tenant isolation, nhưng **cặp ID trùng theo tenant** tăng khả năng phát hiện bug scoping.

Không yêu cầu production phải có ID trùng; đây chỉ là **fixture kiểm thử** ở hệ thống cho phép key compound.

## 6. Ma trận người gọi × tài nguyên × hành động

Một thiết kế kiểm thử tốt bắt đầu từ **policy expected**, sau đó mới chọn HTTP status.

| Người gọi | Tài nguyên | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| alice-acme | ORD-ACME-A-81 | GET | Allow |
| alice-acme | ORD-ACME-B-82 | GET | Deny nếu chính sách owner-only |
| manager-acme | ORD-ACME-B-82 | GET | Allow theo quyền manager |
| manager-acme | ORD-BETA-C-91 | GET | Deny, dù là manager |
| carol-beta | ORD-BETA-C-91 | GET | Allow |
| carol-beta | ORD-ACME-A-81 | GET | Deny, khác tenant |
| alice-acme | ORD-ACME-A-83 | Cancel | Deny do trạng thái completed |
| alice-acme | ORD-ACME-A-81 | Cancel | Allow nếu scope và state cho phép |
| service-reporter | ORD-ACME-A-81 | GET | Chỉ nếu được phép trong contract báo cáo |
| service-reporter | ORD-BETA-C-91 | GET | Deny |
| anonymous | ORD-ACME-A-81 | GET | Deny, chưa AuthN |

### 6.1. Ma trận phải có nhiều hành động

Không chỉ test GET. Trên cùng resource cần xét:

- `GET`/`HEAD`: đọc dữ liệu/metadata.
- `POST`: tạo hoặc thực thi command.
- `PUT`: thay thế.
- `PATCH`: chỉnh từng field.
- `DELETE`: xóa theo ngữ nghĩa API.
- Bulk endpoints: xóa/cập nhật nhiều tài nguyên.
- Export, search, report, webhook registration.

Một caller có quyền **đọc** không mặc định có quyền **sửa/xóa**.

### 6.2. Positive case và negative case bổ trợ nhau

**Positive test:** Alice đọc đơn của mình nhận dữ liệu đúng.

**Negative test:** Alice đọc đơn Bob hoặc BETA phải bị từ chối **mà không lộ dữ liệu hoặc gây side effect**.

Nếu chỉ test negative, server có thể trả 403 cho tất cả và “đạt” một cách giả tạo. Vì vậy mỗi policy cần cả **allow evidence** và **deny evidence**.

### 6.3. Không hardcode một status deny cho mọi endpoint

Với caller đã xác thực nhưng không có quyền:

- `403 Forbidden` là lựa chọn rõ ràng khi từ chối permission.
- `404 Not Found` có thể được dùng có chủ đích để **giấu sự tồn tại**.
- `401 Unauthorized` nói về yêu cầu xác thực/credential, không phải mã chung cho mọi thiếu quyền.

Test nên định nghĩa **expected status theo contract của operation**, đồng thời xác minh **không có dữ liệu và side effect trái quyền**.

## 7. Trước khi test, phải chốt expected authorization policy

Một ma trận chỉ có giá trị khi nó được rút ra từ **yêu cầu nghiệp vụ có người chịu trách nhiệm**, không phải từ behavior hiện tại của code.

### 7.1. Policy ví dụ cho Orders API

~~~text
order.read:
  - owner được đọc đơn của mình trong tenant hiện tại
  - tenant_manager được đọc đơn thuộc tenant mà họ quản lý
  - người thuộc tenant khác không được đọc

order.cancel:
  - owner có scope orders:cancel
  - order thuộc tenant của principal
  - order.state in [created, processing] theo nghiệp vụ minh họa
  - order.state completed/cancelled không được cancel mới

order.updateDeliveryNote:
  - caller có scope orders:write
  - caller được quyền trên order
  - chỉ field deliveryNote được sửa qua endpoint này

order.export:
  - tenant_manager có scope orders:export
  - export chỉ chứa các rows thuộc tenant được chọn và được phép
~~~

Đây là **policy giả định của bài học**, không phải quy tắc phổ quát cho mọi đơn hàng.

### 7.2. Tách policy khỏi status code

Policy:

~~~text
DENY cross-tenant read
~~~

Response contract:

~~~text
HTTP 404 để tránh lộ resource existence
~~~

Hai mô tả trả lời hai câu hỏi khác nhau. Nếu endpoint đổi 403 thành 404 vì privacy policy, test phải vẫn xác minh **không lộ dữ liệu**. Ngược lại, response 404 mà resource bị đọc trong log hoặc cache vẫn là một lỗi cần điều tra.

### 7.3. Scope không phải ownership

~~~json
{
  "scope": "orders:read",
  "tenant": "ACME"
}
~~~

Claims này không chứng minh caller được đọc đơn **của Bob** trong ACME. Phải kết hợp resource owner và policy của tenant. Không có một mô hình RBAC/ABAC duy nhất phù hợp mọi API; bài học dùng kết hợp **roles, scopes, attributes và resource relationships** để minh họa.

## 8. Kiểm thử xác thực: token và credential không hợp lệ

### 8.1. Mẫu request không token

~~~http
GET /v1/orders/ORD-ACME-A-81 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Kỳ vọng theo hợp đồng bearer-protected:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/authentication-required",
  "title":"Authentication required",
  "status":401,
  "code":"AUTHENTICATION_REQUIRED"
}
~~~

Response trên là **ví dụ**, không bắt mọi server dùng body đó. Với HTTP bearer, header challenge `WWW-Authenticate` phải được xử lý theo quy tắc authentication tương ứng.

### 8.2. Những biến thể cần test

| Credential case | Ý nghĩa | Kỳ vọng chính |
| --- | --- | --- |
| Không có credential | Anonymous request | Bị chặn trên endpoint private |
| Header Bearer trống | Thiếu token | Bị từ chối |
| Token sai định dạng | Parse lỗi | Bị từ chối |
| Token sai chữ ký | Không thể tin claims | Bị từ chối |
| Token hết hạn `exp` | Không còn hiệu lực | Bị từ chối theo clock policy |
| Token `nbf` trong tương lai | Chưa có hiệu lực | Bị từ chối |
| Sai `iss` | Không thuộc issuer tin cậy | Bị từ chối |
| Sai `aud` | Token cấp cho dịch vụ khác | Bị từ chối |
| Thuật toán/ký số không được phép | Có nguy cơ algorithm confusion | Bị từ chối |
| API key bị revoke | Credential không còn hiệu lực | Bị từ chối |
| Cookie session hết hạn | Phiên không còn hiệu lực | Bị từ chối |
| Token hợp lệ nhưng thiếu quyền | Đã AuthN, chưa AuthZ | Không được truy cập function/resource |
| Token tenant ACME, path tenant BETA | AuthN hợp lệ, tenant sai | Deny theo policy |

**Không kiểm thử bằng cách sửa chữ ký token thật ở production hoặc dò credential ngoài phạm vi cho phép.** Dùng test tokens có issuer/keys riêng trong môi trường kiểm thử được ủy quyền.

### 8.3. Token parse được chưa đủ

JWT payload thường có thể được base64url-decode mà không cần biết khóa. Điều đó **không chứng minh chữ ký hợp lệ**.

Server cần kiểm tra theo scheme và policy thực tế:

- Signature/MAC.
- Allowed algorithm và key selection.
- Issuer/audience.
- Expiration/not-before.
- Phạm vi tenant, scopes, subject, client identity.
- Revocation hoặc session status nếu contract yêu cầu.

Một test chỉ đọc JSON claim từ token rồi so `tenantId` chưa đủ để chứng minh authentication an toàn.

### 8.4. Không nhầm 401 với 403

Ví dụ:

~~~text
Không token -> 401 (authentication required)
Token giả mạo -> 401 (invalid credential)
Token hợp lệ, thiếu scope -> 403 hoặc theo scheme/contract
Token hợp lệ, resource tenant khác -> 403/404 theo contract
~~~

OAuth bearer challenge có những quy tắc bổ sung như `invalid_token` và `insufficient_scope`; hệ thống cần tuân thủ scheme áp dụng. **Không trả chi tiết secret hoặc claim nội bộ nhạy cảm trong error body**.

## 9. Kiểm thử phân quyền theo chức năng và scope

### 9.1. User chỉ có quyền đọc gọi operation ghi

~~~http
PATCH /v1/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <read-only-alice-token>
Content-Type: application/merge-patch+json
If-Match: "order-v3"

{"deliveryNote":"Giao sau 18h"}
~~~

Expected:

- Deny theo contract (thường 403).
- `deliveryNote` trong authoritative database **không đổi**.
- Không phát event `OrderUpdated`.
- Không gửi webhook hoặc thực hiện bất kỳ side effect nào.
- Audit có thể ghi **attempt bị chặn** mà không lộ token/body nhạy cảm.

### 9.2. Roles khác scopes

Một người có role `manager` không mặc định có mọi quyền chỉ vì tên role:

~~~text
manager + tenant ACME + orders:read -> đọc order ACME
manager + tenant ACME + orders:export -> xuất dữ liệu ACME
manager + tenant ACME - orders:cancel -> không cancel nếu policy yêu cầu scope
~~~

Phải kiểm tra **effective permission** theo policy, không chỉ match một từ `admin` trong token hoặc header.

### 9.3. Endpoint ẩn cũng phải bảo vệ

Kiểm thử các route không hiển thị trên UI nhưng vẫn tồn tại:

~~~text
POST /v1/orders/{id}/force-complete
POST /v1/admin/orders/reconcile
GET  /v1/reports/export
DELETE /v1/tenants/{tenantId}/users/{userId}
~~~

Việc UI không hiện nút không phải kiểm soát truy cập. Server phải thực thi **function-level authorization** trên mọi đường HTTP tới operation.

### 9.4. Role thay đổi giữa chừng

Nếu người dùng bị hạ quyền từ manager xuống member:

- Token hiện tại có thể còn role cũ đến khi hết hạn, tùy policy.
- Service cache permission có thể stale.
- Các job đã được yêu cầu trước đó có thể tiếp tục chạy.

Kiểm thử phải dựa trên **revocation latency đã cam kết**. Không tuyên bố quyền có hiệu lực tức thì nếu kiến trúc sử dụng token offline dài hạn và không có cơ chế thu hồi hoặc kiểm tra policy mới.

## 10. BOLA/IDOR trong cùng tenant: có token hợp lệ vẫn bị từ chối

### 10.1. Tài nguyên người khác trong cùng tenant

Alice và Bob cùng ACME, nhưng policy chỉ cho user đọc **đơn của chính mình**. Alice gửi:

~~~http
GET /v1/orders/ORD-ACME-B-82 HTTP/1.1
Host: api.example.com
Authorization: Bearer <alice-acme-token>
Accept: application/json
~~~

Kết quả đúng không chỉ là “không 200” mà còn:

- Không trả `customerId`, số tiền, địa chỉ hoặc metadata của Bob.
- Không đưa dữ liệu Bob vào header, lỗi, log phía client.
- Không trả `Location` hoặc link dẫn tới tài nguyên Bob.
- Không làm tăng chỉ số truy cập/sửa đổi có tác dụng nghiệp vụ không được phép.
- Không cache response Bob trong scope của Alice.

Một API có thể trả:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/resource-not-found",
  "title":"Resource not found",
  "status":404
}
~~~

nếu chính sách cố tình giấu sự tồn tại. Nếu hợp đồng dùng 403, test cần kỳ vọng 403 thay vì bắt buộc 404.

### 10.2. Vì sao đổi số ID là bài test có giá trị?

Nếu implementation:

~~~text
order = repository.findById(orderId)
return order
~~~

mà không kiểm tra người gọi có quyền đọc `order`, một request với ID của người khác có thể thành công.

Một hướng an toàn hơn:

~~~text
order = repository.findByIdAndTenant(orderId, trustedTenant)
authorize(principal, "order.read", order)
return projectAuthorizedFields(order, principal)
~~~

Đây là **pseudocode**, không phải khuôn mẫu bắt buộc; nhiều hệ thống dùng policy-aware query hoặc database row-level security. Điểm cần kiểm chứng là **quyết định quyền và tenant được áp trên đúng resource**.

### 10.3. ID khó đoán không thay thế authorization

Thay `ORD-81` bằng UUID ngẫu nhiên giúp hạn chế đoán ID, nhưng nếu người dùng có được một UUID qua email/link/log, họ vẫn **không được đọc resource không thuộc quyền**.

**Unpredictable identifier là biện pháp giảm rủi ro bổ trợ, không phải access control.**

### 10.4. Test cả truy cập bằng ID gián tiếp

Một resource có thể xuất hiện qua:

~~~text
GET /v1/orders/{orderId}
GET /v1/customers/{customerId}/orders/{orderId}
GET /v1/invoices/{invoiceId}
GET /v1/order-operations/{operationId}
GET /v1/downloads/{fileId}
~~~

Nếu một endpoint có authz đúng nhưng endpoint khác có thể dẫn tới cùng resource mà không kiểm tra, API vẫn có **đường vượt quyền**.

## 11. Cross-tenant isolation: không được chỉ dựa vào client-supplied tenant ID

### 11.1. Thử đổi tenant trên cùng request

~~~http
GET /v1/tenants/BETA/orders/ORD-BETA-C-91 HTTP/1.1
Host: api.example.com
Authorization: Bearer <manager-acme-token>
~~~

Manager ACME không tự có quyền quản lý BETA. Expected:

- Deny theo policy, dù principal có role `manager`.
- Không trả dữ liệu BETA.
- Không tạo audit/log chứa payload BETA mà manager ACME có thể xem.
- Không thay tenant context đáng tin từ path input mà chưa kiểm chứng membership.

### 11.2. Không chỉ thử path; thay mọi nguồn chỉ định tenant

Một API có thể nhận tenant theo:

- Subdomain: `beta.api.example.com`.
- URI prefix: `/v1/tenants/BETA/...`.
- Query: `?tenantId=BETA`.
- Header: `X-Tenant-Id: BETA`.
- JSON body: `{"tenantId":"BETA"}`.
- Message/event metadata.
- Credential/identity principal và server-side mapping.

Đây không phải các nguồn đáng tin ngang nhau. Khi client gửi nhiều giá trị mâu thuẫn:

~~~http
GET /v1/tenants/ACME/orders/ORD-BETA-C-91 HTTP/1.1
Authorization: Bearer <alice-acme-token>
X-Tenant-Id: BETA
~~~

server không được tùy tiện chọn header `BETA` như một cách “khắc phục” path conflict. Policy nên quy định rõ **nguồn tenant authority**, cách xử lý mismatch và cơ chế reject.

### 11.3. Mô hình trusted tenant context

~~~mermaid
sequenceDiagram
    participant C as Client ACME
    participant G as Gateway
    participant O as Orders API
    participant D as Data Store
    C->>G: Request + credential + tenant input
    G->>G: Verify credential / trusted principal
    G->>O: Authenticated context (bounded)
    O->>O: Check tenant membership and operation permission
    O->>D: Query scoped to authorized tenant/resource
    D-->>O: Authorized rows or no result
    O-->>C: Permitted response or denial
~~~

Nếu gateway truyền context đến service bằng header nội bộ, cần bảo vệ đường truyền và **loại bỏ/ghi đè header giả mạo từ client**. Không cho client công khai tự gắn `X-Authenticated-User` hoặc `X-Internal-Tenant` rồi được tin như gateway.

### 11.4. Tenant có thể không trùng với user owner

Một manager có thể xem nhiều resource ACME do user khác tạo. Nhưng manager không có quyền **mọi tenant**. Test phải bao gồm hai trục:

1. **Tenant membership/isolation.**
2. **Object ownership/permissions trong tenant ấy.**

Nếu chỉ test “người dùng A không xem đơn BETA”, hệ thống có thể vẫn lộ đơn Bob trong ACME.

### 11.5. Tenant switching hợp lệ cũng phải được kiểm tra

Một principal có membership ACME **và** BETA có thể được phép chuyển tenant context. Test phải xác minh:

- Chỉ chọn tenant thuộc membership đã xác minh.
- Đổi tenant buộc thay context/cache/query scope.
- Token hoặc session state không bị reuse từ tenant cũ.
- Danh sách và counts không trộn.
- Các thao tác ghi dùng tenant đã được phê duyệt, không dựa trên ID từ UI.

**Multi-tenant không đồng nghĩa cấm mọi truy cập nhiều tenant**; nghĩa là truy cập phải được kiểm soát tường minh và không vượt policy.

## 12. Tài nguyên lồng nhau: kiểm tra cả quan hệ cha–con

Một API có thể có URI:

~~~text
GET /v1/customers/{customerId}/orders/{orderId}
~~~

Đây là **nested resource**. Không chỉ kiểm tra caller có quyền trên `customerId` hoặc `orderId`; phải kiểm tra **đơn hàng có thực sự thuộc customer ấy**.

### 12.1. Thử ghép parent hợp lệ với child không thuộc parent

~~~http
GET /v1/customers/CUS-ACME-ALICE/orders/ORD-ACME-B-82 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Ở đây:

- Alice có quyền đọc customer của mình.
- Order thuộc Bob, không thuộc customer được nêu.

Nếu server chỉ lấy order theo `orderId` mà bỏ `customerId`, client có thể truy cập object khác thông qua parent hợp lệ.

### 12.2. Thử ghép parent khác tenant với child tenant hiện tại

~~~http
GET /v1/customers/CUS-BETA-CAROL/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Kỳ vọng deny. Không để một phần URL quyết định tenant, phần khác truy vấn resource không kiểm tra.

### 12.3. Truy vấn có ràng buộc

Ví dụ logic:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND customer_id = :customer_id
  AND tenant_id = :trusted_tenant_id;
~~~

`:trusted_tenant_id` đến từ tenant context đã kiểm chứng, không được tin nếu lấy thẳng từ header client. Query scoped là **một lớp bảo vệ**, vẫn cần authorization theo quyền/hành động nếu owner/role khác nhau.

### 12.4. Parent–child relationships khác nhau theo API

Một số tài nguyên có nhiều quan hệ hợp lệ, như user có thể là người mua, người nhận, người quản lý hoặc đại diện. Test phải dùng **mô hình quan hệ thực** chứ không áp đặt mọi parent–child đều một–một.

Điều kiện đúng là: **resource được trả phải thỏa toàn bộ relation constraints mà contract tuyên bố**.

## 13. Collection, search, sort, pagination: chặn lộ dữ liệu trước khi trả danh sách

### 13.1. Một GET list có thể lộ nhiều hơn GET by ID

~~~http
GET /v1/orders?status=processing&limit=20 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Nếu server query tất cả orders theo status rồi mới cắt 20 dòng và lọc quyền sau, có thể:

- Lộ records của Bob/BETA trong `items`.
- Trả sai `totalCount`.
- Có trang rỗng bất thường do lọc sau pagination.
- Tạo cursor dựa trên dữ liệu caller không được phép xem.
- Khác biệt timing/cursor length làm lộ quy mô dữ liệu.

### 13.2. Scope trước hoặc trong truy vấn tập kết quả

Ví dụ:

~~~sql
SELECT id, status, customer_id
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND owner_user_id = :authenticated_user_id
  AND status = :validated_status
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

Đây là policy owner-only; manager ACME có thể cần query khác được kiểm soát. Việc lọc nên dựa trên **trusted context và authorized predicate**, trước khi tính count/cursor nếu contract yêu cầu list chỉ gồm dữ liệu hợp lệ.

### 13.3. Kiểm thử count và metadata

Response:

~~~json
{
  "items":[
    {"id":"ORD-ACME-A-81","status":"created"}
  ],
  "totalCount":5000,
  "nextCursor":"opaque-next"
}
~~~

Ngay cả khi `items` đúng, `totalCount:5000` có thể phản ánh **toàn bộ hệ thống** thay vì số order Alice được phép thấy. Test phải kiểm tra:

- `totalCount` nếu có được tính trên authorized dataset.
- Pagination không vượt sang tenant khác ở trang 2/3.
- Cursor không thể được dùng với principal/tenant khác nếu contract gắn cursor với scope.
- Sort/filter theo field nhạy cảm không vô tình tiết lộ dữ liệu.

### 13.4. Cursor của user khác

Alice lấy `nextCursor`, sau đó Carol BETA gửi cursor ấy với token BETA:

~~~http
GET /v1/orders?cursor=<cursor-cua-alice> HTTP/1.1
Authorization: Bearer <carol-beta-token>
~~~

API phải **không trả dữ liệu ACME**. Có thể reject cursor không hợp lệ hoặc re-bind theo scope tùy contract, nhưng không dùng cursor như credential đã vượt authorization.

### 13.5. Export và báo cáo

Một endpoint `GET /v1/orders/export` có thể gọi query khác `GET /v1/orders`. Cần test riêng:

- File chỉ chứa dữ liệu được phép.
- Pre-signed download URL có scope/expiry và được bảo vệ phù hợp.
- File name/header không chứa thông tin tenant khác.
- Job export gắn với principal/tenant đúng cả khi xử lý bất đồng bộ.

Không coi GET list đã an toàn là bằng chứng mọi dạng báo cáo cũng an toàn.

## 14. Create, update và delete: xác minh dữ liệu không bị sửa trái quyền

### 14.1. Create cross-tenant

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <alice-acme-token>
Content-Type: application/json

{
  "tenantId":"BETA",
  "customerId":"CUS-BETA-CAROL",
  "items":[{"sku":"BOOK-42","quantity":1}]
}
~~~

Kỳ vọng không tạo order BETA cho Alice nếu policy không cho phép. Không chỉ kiểm tra status; sau request phải query **authoritative state** bằng test harness có quyền để xác nhận:

- Không có order trái tenant được tạo.
- Không giữ hàng hoặc gửi payment command.
- Không phát `OrderCreated` event cho tenant BETA.
- Không gửi email/webhook cho khách hàng BETA.

### 14.2. PATCH của người khác

~~~http
PATCH /v1/orders/ORD-ACME-B-82 HTTP/1.1
Authorization: Bearer <alice-acme-token>
Content-Type: application/merge-patch+json
If-Match: "order-v3"

{"deliveryNote":"Đổi địa chỉ nhận"}
~~~

Dù ETag đúng, Alice **không có quyền sửa đơn Bob** theo policy owner-only. `If-Match` bảo vệ concurrency, **không phải authorization**.

### 14.3. DELETE và business status

~~~http
DELETE /v1/orders/ORD-BETA-C-91 HTTP/1.1
Authorization: Bearer <manager-acme-token>
~~~

Test phải bảo đảm:

- Không xóa/soft-delete resource BETA.
- Không tạo tombstone hoặc delete event trái tenant.
- Không xóa cache entry khiến consumer BETA bị mất dữ liệu một cách sai.
- Response deny đúng contract.

### 14.4. Server-side field whitelist

Một request PATCH vào profile:

~~~json
{
  "displayName":"Alice",
  "email":"alice-test@example.invalid",
  "role":"platform_admin",
  "tenantId":"BETA"
}
~~~

Nếu operation chỉ cho sửa `displayName`, có thể:

- Reject toàn bộ request vì có forbidden fields.
- Hoặc bỏ qua các forbidden fields **nếu đó là behavior được công bố và được kiểm thử**, nhưng cần cân nhắc nguy cơ consumer hiểu nhầm đã cập nhật.

Với field quyền cao, reject rõ thường dễ kiểm soát hơn silently ignore. Bất kể response ra sao, **role và tenant phải không đổi**.

### 14.5. Business-state validation không thay AuthZ

Một order `completed` không thể cancel theo policy. Nhưng nếu người dùng **không có quyền cancel** ngay từ đầu, không nên để thông báo lỗi chi tiết về trạng thái order trở thành kênh dò dữ liệu.

Thứ tự và cách diễn đạt lỗi nên xét cả **bảo mật lộ thông tin** và **hợp đồng nghiệp vụ**.

## 15. Bulk operations: mọi phần tử đều phải được phân quyền

Bulk endpoint:

~~~http
POST /v1/orders/bulk-cancel HTTP/1.1
Authorization: Bearer <manager-acme-token>
Content-Type: application/json

{
  "orderIds":[
    "ORD-ACME-A-81",
    "ORD-ACME-B-82",
    "ORD-BETA-C-91"
  ]
}
~~~

Manager ACME có thể được phép hủy hai đơn ACME theo trạng thái, nhưng **không được** hủy đơn BETA.

### 15.1. Hai hợp đồng xử lý bulk phổ biến

**All-or-nothing:** Nếu một phần tử không được phép, toàn bộ thao tác bị từ chối; không phần tử nào được cập nhật.

**Partial success:** Xử lý các phần tử được phép, báo trạng thái từng phần theo schema; **không được xử lý phần tử không được phép**.

Không có quy tắc HTTP chung buộc mọi bulk endpoint phải dùng một mô hình. Contract phải nói rõ:

- Có atomicity toàn batch không?
- Nếu partial, mã status tổng và per-item result như thế nào?
- Kết quả per-item có lộ ID/resource existence của tenant khác không?
- Retry sử dụng idempotency như thế nào?
- Log/audit từng item ra sao?

### 15.2. Test side effect theo từng ID

Sau bulk request:

~~~text
ORD-ACME-A-81: kết quả theo policy
ORD-ACME-B-82: kết quả theo policy
ORD-BETA-C-91: không thay đổi, không có side effect
~~~

Không chỉ kiểm tra body:

~~~json
{"processed":2,"failed":1}
~~~

vì body có thể báo thất bại nhưng transaction đã vô tình đổi tất cả ba records.

### 15.3. Thử mảng lớn hoặc duplicate IDs

Cases cần kiểm tra:

- Một ID xuất hiện nhiều lần.
- Batch trộn resource owner A/B và tenant A/B.
- Request array rất dài.
- Empty array.
- ID không tồn tại xen với forbidden ID.
- Validation fail ở phần tử cuối sau khi các phần tử trước đã được xử lý.

Các case này giúp phát hiện **authorization chỉ được kiểm tra ở phần tử đầu**, hoặc quy trình partial commit không đúng hợp đồng.

## 16. Lộ field trên response: đọc object đúng vẫn có thể đọc sai trường

### 16.1. Authorized resource không đồng nghĩa authorized mọi field

Alice được đọc order của mình nhưng không được nhìn:

- Internal fraud score.
- Giá vốn nhà cung cấp.
- API key hoặc token của hệ thống.
- Ghi chú nội bộ dành cho nhân viên.
- Thông tin thanh toán nhạy cảm vượt mức cần thiết.

Response sai:

~~~json
{
  "id":"ORD-ACME-A-81",
  "status":"processing",
  "fraudScore":92,
  "internalAgentNote":"Review payment source",
  "paymentCardNumber":"<never-return-raw-card-data>"
}
~~~

Ngay cả khi Alice là owner, các trường `fraudScore` và `internalAgentNote` có thể bị cấm tiết lộ. Không trả dữ liệu thẻ thanh toán thô trong response.

### 16.2. Kiểm tra field allowlist

Một test có thể assert:

~~~text
allowedFieldsForMember =
    id, status, createdAt, items, totalMinor, currency

for each field in response:
    assert field is in authorizedProjection
~~~

Thực tế cần tính theo permission và response profile; một số API hỗ trợ extensible fields. Đừng viết test cấm mọi field mới nếu hợp đồng cho phép mở rộng một cách an toàn; nhưng các **sensitive fields phải có guard explicit**.

### 16.3. Kiểm thử response theo role

| Field | Owner member | Tenant manager | Internal auditor |
| --- | --- | --- | --- |
| `id`, `status` | Có | Có theo policy | Có nếu được phân quyền |
| `deliveryAddress` | Có nếu cần | Theo policy | Theo policy |
| `internalRiskFlag` | Không | Có thể không | Theo policy |
| `systemSecret` | Không | Không | Không trong API này |

Một endpoint có thể có các projection khác nhau. OpenAPI có thể dùng `oneOf`/separate schemas hoặc mô tả conditional fields, nhưng test phải xem **runtime response trong từng security context**.

### 16.4. Không lấy việc field không có trong UI làm bằng chứng không bị lộ

Mobile app có thể không hiển thị `internalRiskFlag`, nhưng nếu JSON response vẫn chứa nó, người gọi có thể đọc body. Test cần inspect **raw HTTP response**.

## 17. Cache và tenant: lỗi quyền có thể nằm ở key

### 17.1. Shared cache theo URI duy nhất

Giả sử reverse proxy/CDN lưu:

~~~text
Cache key = GET /v1/me/orders
~~~

Alice gọi trước, cache lưu danh sách ACME. Carol BETA gọi sau, cache trả response của Alice. Backend authz có thể hoàn hảo nhưng **shared HTTP cache đã tạo lỗ hổng**.

### 17.2. Cache policy cho dữ liệu private

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":"ORD-ACME-A-81"}]}
~~~

`no-store` giúp yêu cầu HTTP cache tuân thủ không lưu response, nhưng **không tự xóa object** do ứng dụng lưu trong Redis hoặc client state cache.

### 17.3. Service Redis key thiếu tenant

Sai:

~~~text
order:42 -> cached tenant ACME order
~~~

nếu cả ACME và BETA có internal order ID 42 và service dùng key chung.

Một key có phạm vi đúng có thể:

~~~text
order:tenant-ACME:id-42
order:tenant-BETA:id-42
~~~

Nhưng **key có tenant không thay authorization**. Nếu caller ACME có thể chỉ định trực tiếp `tenant-BETA` làm key, lỗi vẫn tồn tại.

### 17.4. Test chéo user/tenant với cache ấm

Thực hiện hai thứ tự:

~~~text
Sequence A:
  1. Alice ACME GET resource -> cache populated
  2. Carol BETA GET similar URI/key -> must not get ACME data

Sequence B:
  1. Carol BETA GET resource -> cache populated
  2. Alice ACME GET similar URI/key -> must not get BETA data
~~~

Và lặp lại với:

- Cache HIT/MISS.
- L1 in-process, L2 Redis, CDN/proxy.
- Thay đổi role, logout, account switch.
- Cache revalidation `ETag` và 304.
- Error/404 negative cache nếu authorization-dependent.

**Một test khi cache luôn trống không đủ phát hiện lỗi lộ dữ liệu qua cache hit.**

### 17.5. ETag/304 và quyền

Client B có thể gửi `If-None-Match` mang ETag thấy từ A. Server **không được bỏ authz chỉ vì validator khớp**. `304 Not Modified` là cache validation, không phải giấy phép truy cập.

Nếu resource không thuộc quyền B, response phải theo authz policy, không vô tình phát metadata cho phép dò phiên bản resource A.

## 18. Asynchronous jobs, webhooks và exports: quyền còn phải giữ sau HTTP 202

### 18.1. Job được tạo trước, hoàn thành sau

~~~http
POST /v1/order-exports HTTP/1.1
Authorization: Bearer <manager-acme-token>
Content-Type: application/json

{"tenantId":"ACME","format":"csv"}
~~~

Server trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-exports/EXP-81
Content-Type: application/json

{"operationId":"EXP-81","state":"queued"}
~~~

Test không dừng ở 202. Cần kiểm tra:

1. Job record gắn với trusted tenant/principal.
2. Worker query chỉ lấy rows được phép.
3. `GET /v1/order-exports/EXP-81` cũng phân quyền theo tenant.
4. Download URL/file chỉ dùng được theo chính sách.
5. Webhook hoàn thành job được gửi đúng endpoint đã đăng ký và đúng tenant.
6. Khi quyền bị thu hồi trong lúc job chạy, hành vi theo revocation policy được công bố.

### 18.2. Operation ID cũng là một resource

Nếu Alice đoán được `OP-BETA-91`:

~~~http
GET /v1/order-operations/OP-BETA-91 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

thì API không được trả tình trạng, payment ID hoặc lỗi chi tiết của BETA. Quyền trên order **không tự truyền an toàn** sang operation status trừ khi API thực hiện authorization đúng.

### 18.3. Webhook registration

Khi tenant ACME tạo webhook:

~~~http
POST /v1/webhook-endpoints HTTP/1.1
Authorization: Bearer <manager-acme-token>
Content-Type: application/json

{"url":"https://hooks.example.invalid/acme","events":["order.updated"]}
~~~

Phải kiểm tra:

- Caller được quyền đăng ký webhook cho tenant ACME.
- `tenantId` không thể bị override thành BETA.
- Event payload chỉ chứa dữ liệu tenant được đăng ký.
- Destination URL được validate theo security policy để tránh SSRF nếu hệ thống gửi outbound request.
- Webhook secret/signature được quản lý phù hợp, không lộ qua GET list.

Không phải vì consumer có webhook endpoint hợp lệ mà họ có quyền nhận **mọi sự kiện của mọi tenant**.

### 18.4. Worker chạy với service account không được bỏ tenant scope

Background worker có thể dùng credential nội bộ rộng. Nếu worker lấy `tenantId` từ job body chưa được kiểm chứng, job do ACME tạo có thể điều khiển worker đọc BETA. Cần **trusted operation context** đã được xác thực/phân quyền lúc tạo job và ràng buộc/cân nhắc lại khi thực thi theo policy.

### 18.5. File URL ký sẵn không phải không cần security

Một presigned URL có thể là một **capability token** cho phép tải file trong thời gian giới hạn. Test cần xác minh:

- URL chỉ truy cập đúng file.
- TTL thực thi đúng.
- Không lộ URL trong logs/referrer nếu chứa token.
- File được tạo từ authorized dataset.
- Cơ chế revocation hoặc expiry theo contract.

Không xem `fileId` đoán khó là đủ thay cho bảo vệ truy cập.

## 19. Service-to-service authorization và trusted identity propagation

### 19.1. Gateway xác thực không đủ nếu service tin header ngoài

Một hệ thống có:

~~~text
Client -> Gateway -> Orders Service -> Billing Service
~~~

Gateway có thể xác thực bearer token rồi chuyển principal context đến Orders. Nhưng Orders và Billing cần biết:

- Header/metadata đến từ **trusted gateway/service** hay từ client công khai?
- Caller service có quyền gọi Billing function?
- User context được **ủy quyền delegation** hay chỉ là data?
- Tenant scope có bị thay đổi trên đường truyền không?

### 19.2. Mô hình actor và subject

Một request nội bộ có thể có hai danh tính:

~~~text
actor:   orders-service
subject: alice-acme
tenant:  ACME
action:  billing.read-for-order
~~~

**Actor** là service thực hiện lời gọi; **subject** là user mà operation đại diện. Không mặc định actor có quyền xuyên tenant chỉ vì mTLS hợp lệ.

### 19.3. Test confused-deputy

Một service có quyền truy cập nhiều tenants nhận yêu cầu:

~~~json
{
  "tenantId":"BETA",
  "orderId":"ORD-BETA-C-91",
  "requestedBy":"alice-acme"
}
~~~

Nếu Alice chỉ thuộc ACME, service phải từ chối; không dùng `requestedBy` từ JSON làm danh tính xác thực hoặc tin `tenantId` là approved scope.

### 19.4. API key và quyền máy

Machine credential không phải “super user” mặc định:

- API key chỉ dùng cho `orders:read` không được gọi refund.
- Key thuộc integration ACME không được query BETA.
- Key hết hạn/đã rotate không được chấp nhận.
- Quota, audit, rate limit nên gắn đúng integration identity.

### 19.5. Multi-hop và scope down

Một service có thể chuyển tiếp **ít quyền hơn** thay vì đưa token rộng ra mọi dependency. Cần kiểm thử `aud` phù hợp từng service, không để token dành cho Orders bị chấp nhận như credential trực tiếp của Billing nếu policy không cho phép.

**Mỗi trust boundary phải xác thực và phân quyền lại theo cơ chế thích hợp**, không chỉ dựa trên sự kiện upstream đã trả 200.

## 20. Kiểm thử hợp đồng ở các tầng: unit, component, integration và end-to-end

### 20.1. Unit test policy engine

Đầu vào là principal, action, resource và context. Ví dụ:

~~~typescript
type Principal = {
  userId: string;
  tenantIds: string[];
  scopes: string[];
  role: "member" | "manager";
};

type Order = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  status: "created" | "processing" | "completed" | "cancelled";
};

function canReadOrder(principal: Principal, order: Order): boolean {
  if (!principal.scopes.includes("orders:read")) return false;
  if (!principal.tenantIds.includes(order.tenantId)) return false;
  if (principal.role === "manager") return true;
  return order.ownerUserId === principal.userId;
}
~~~

Test:

~~~typescript
const alice = {
  userId: "alice-acme",
  tenantIds: ["ACME"],
  scopes: ["orders:read"],
  role: "member" as const,
};

const ownOrder = {
  id: "ORD-ACME-A-81",
  tenantId: "ACME",
  ownerUserId: "alice-acme",
  status: "created" as const,
};

const bobOrder = {
  id: "ORD-ACME-B-82",
  tenantId: "ACME",
  ownerUserId: "bob-acme",
  status: "processing" as const,
};

const betaOrder = {
  id: "ORD-BETA-C-91",
  tenantId: "BETA",
  ownerUserId: "carol-beta",
  status: "created" as const,
};

// assert(canReadOrder(alice, ownOrder) === true)
// assert(canReadOrder(alice, bobOrder) === false)
// assert(canReadOrder(alice, betaOrder) === false)
~~~

Đây là **một policy giả định, có chủ đích đơn giản**. Test unit chưa chứng minh API an toàn vì handler có thể **quên gọi `canReadOrder`**, hoặc dùng cache/SQL query bypass policy.

### 20.2. Component/integration test trên HTTP boundary

Kiểm tra:

- Auth middleware có chạy trên đúng route.
- Principal được resolve từ credential tin cậy.
- Controller dùng đúng action permission.
- Resource được scoping đúng tenant/owner.
- Serializer không đưa forbidden fields vào response.
- Error status và Problem Details phù hợp contract.

Quan trọng: **không mock mọi lớp thành “allow”**. Một test `GET trả 200` với fake auth middleware luôn cho qua không kiểm chứng được phần cần bảo vệ.

### 20.3. Integration với database và cache thật của môi trường test

Nên có test dùng:

- Database schema/constraints gần production.
- Connection pool/transactions để kiểm tra tenant context.
- Redis hoặc caching layer đại diện.
- Authentication layer với test issuer/credentials.
- Event/outbox test consumer.

Mục tiêu là phát hiện **data scoping, cache key, row-level security và side effects** mà unit test không nhìn thấy.

### 20.4. End-to-end qua đường đi thực tế

Một E2E test có thể đi qua gateway/reverse proxy rồi đến service. Nó phát hiện:

- Route bypass qua endpoint alias.
- Header giả mạo không bị loại.
- CDN cache nhầm user/tenant.
- Auth policy không nhất quán giữa public API và internal API.

Không nhất thiết chạy toàn bộ ma trận E2E cho mỗi commit; có thể chia test nhanh theo tầng và các critical E2E security scenarios theo CI/release gate.

## 21. Pseudocode kiểm thử HTTP: status đúng, body đúng, state không đổi

### 21.1. Một test cross-tenant read

~~~typescript
// Pseudocode: các helper thuộc test harness của dự án.
test("ACME user cannot read BETA order", async () => {
  const response = await api.get("/v1/orders/ORD-BETA-C-91", {
    token: tokens.aliceAcme
  });

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain("CUS-BETA");
  expect(response.body).not.toContain("ORD-BETA-C-91");
});
~~~

Ở đây `[403, 404]` chỉ là **bước khám phá contract minh họa**. Trong test thực tế cần **chốt chính xác status theo chính sách API**, tránh chấp nhận quá rộng khiến lỗi behavior không bị phát hiện.

### 21.2. Test ghi trái quyền phải có before/after

~~~typescript
test("Alice cannot modify Bob's order", async () => {
  const before = await adminFixture.readOrder("ORD-ACME-B-82");

  const result = await api.patch("/v1/orders/ORD-ACME-B-82", {
    token: tokens.aliceAcme,
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": before.etag
    },
    body: { deliveryNote: "This must not persist" }
  });

  expect(result.status).toBe(404); // Chính sách ví dụ: hide existence

  const after = await adminFixture.readOrder("ORD-ACME-B-82");
  expect(after.deliveryNote).toEqual(before.deliveryNote);
  expect(after.version).toEqual(before.version);
  expect(await outbox.countNewEventsForOrder("ORD-ACME-B-82")).toBe(0);
});
~~~

`adminFixture` và `outbox` chỉ có trong **test harness có quyền kiểm tra trạng thái**, không nên là endpoint backdoor public. Test thật phải thiết lập trạng thái queue trước khi bắt đầu và tránh để event từ tests khác làm nhiễu assertion.

### 21.3. Test cùng tenant nhưng khác owner

~~~typescript
test("same tenant does not imply same object access", async () => {
  const own = await api.get("/v1/orders/ORD-ACME-A-81", {
    token: tokens.aliceAcme
  });
  expect(own.status).toBe(200);

  const other = await api.get("/v1/orders/ORD-ACME-B-82", {
    token: tokens.aliceAcme
  });
  expect(other.status).toBe(404); // Theo hide-existence contract
});
~~~

### 21.4. Test manager chỉ được mở rộng trong đúng tenant

~~~typescript
test("tenant manager scope stops at tenant boundary", async () => {
  const acmeResult = await api.get("/v1/orders/ORD-ACME-B-82", {
    token: tokens.managerAcme
  });
  expect(acmeResult.status).toBe(200);

  const betaResult = await api.get("/v1/orders/ORD-BETA-C-91", {
    token: tokens.managerAcme
  });
  expect(betaResult.status).toBe(404);
});
~~~

**Một test deny phải có positive control**, nếu không một ứng dụng trả 404 cho tất cả cũng có thể vượt qua test.

### 21.5. Không so sánh cả raw body một cách cứng nhắc

Response có thể chứa request ID hoặc timestamp thay đổi. Nên kiểm tra:

- Status theo contract.
- Content-Type phù hợp.
- Body không có field/tài nguyên vượt quyền.
- Error code ổn định (nếu dùng).
- Không có side effect.
- Dữ liệu được phép vẫn có thể truy cập.

Không nên lấy việc body error chứa `"Not Found"` làm assertion duy nhất; nội dung hiển thị có thể được bản địa hóa.

## 22. Contract tests từ OpenAPI: mô tả security requirement chưa đủ

### 22.1. OpenAPI định nghĩa scheme và requirement

Ví dụ:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.com
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Authorized order
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Missing or invalid credentials
        '403':
          description: Not permitted
        '404':
          description: Not found or not visible
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status: {type: string}
~~~

OAS mô tả **bearer authentication cần thiết**, nhưng không biết **Alice là owner đơn nào**. Điều này phải được bổ sung bằng:

- `description` về resource/tenant policy.
- Test fixture matrix.
- Policy contract được kiểm chứng với nghiệp vụ.
- Negative tests và side-effect assertions.

### 22.2. 401 không đồng nghĩa AuthZ đã được kiểm chứng

Một security scanner chỉ gọi GET không token nhận 401 rồi báo pass. Tuy nhiên, server vẫn có thể cho mọi bearer token xem mọi order. Vì vậy tối thiểu phải test:

~~~text
no token -> deny AuthN
valid token + own order -> allow
valid token + other owner -> deny
valid token + other tenant -> deny
valid token + no scope -> deny
valid manager + own tenant -> allow if policy permits
valid manager + other tenant -> deny
~~~

### 22.3. Positive behavior phải khớp response schema

Một request được phép phải trả:

- Đúng HTTP status.
- JSON đúng schema.
- Chỉ fields đã được phép công bố.
- Data owner/tenant đúng.
- Cache headers hợp lý với độ nhạy dữ liệu.

Nếu user được phép nhưng server trả 403, đó cũng là lỗi thiết kế/triển khai, không phải “an toàn hơn là tốt”.

### 22.4. Những điểm OAS không tự kiểm tra

| Quy tắc | OAS mô tả được? | Cần kiểm thử runtime? |
| --- | --- | --- |
| Bearer security scheme | Có | Có |
| 401/403/404 responses | Có | Có |
| Trường `orderId` kiểu string | Có | Có |
| Resource thuộc tenant nào | Có thể mô tả bằng prose | **Có** |
| Caller có quyền đọc order này | Không thể bảo đảm chỉ bằng schema | **Có** |
| Không đọc field nội bộ | Có thể mô tả projection | **Có** |
| DB write bị chặn trước commit | Không thể bảo đảm chỉ bằng OAS | **Có** |
| Cache không trộn tenant | Có thể mô tả policy | **Có** |
| Event job không lộ dữ liệu khác tenant | Có thể mô tả event contract | **Có** |

## 23. Database row-level security và truy vấn có tenant scope

### 23.1. Application query phải bind tenant từ nguồn tin cậy

Sai:

~~~sql
SELECT * FROM orders WHERE id = :order_id;
~~~

Nếu ID không toàn cục, thậm chí có thể trả order cùng ID của tenant khác. Ngay cả khi ID toàn cục, query thiếu tenant/owner vẫn có thể gây BOLA.

Một query minh họa đúng hơn:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id;
~~~

Sau đó vẫn cần **object-level permission** nếu policy yêu cầu owner-only.

### 23.2. Row-level security là lớp bổ sung

Một database hỗ trợ **Row-Level Security (RLS)** có thể thực thi policy tenant cho queries. Nhưng:

- Role kết nối DB có thể bypass RLS tùy quyền/config.
- Tenant context được set sai thì policy vẫn sai.
- Connection pooling có thể làm context của request trước rò sang request sau.
- Background jobs/migrations có privileged role cần quản lý riêng.
- RLS không giải quyết mọi **field-level** hay business-state permission.

### 23.3. Test connection pool reuse

Một kịch bản quan trọng:

~~~text
1. Request ACME dùng DB connection #7
2. Transaction kết thúc, connection #7 trở lại pool
3. Request BETA nhận lại connection #7
4. Query BETA phải chạy với tenant context BETA
5. Không được giữ tenant context ACME từ request trước
~~~

Hệ thống cần cách set/reset tenant context và transaction boundaries phù hợp. Test nên chạy **concurrent/reused connections**, không chỉ một request trong DB session mới.

### 23.4. Admin query và support access

Một platform support account có thể cần kiểm tra nhiều tenants để xử lý sự cố. Đây là **exception được phê duyệt**, không phải lý do để bỏ tenant filter ở mọi query:

- Có explicit elevation/role.
- Scope và mục đích được xác định.
- Audit đầy đủ theo policy.
- Giới hạn thời gian và nội dung truy cập nếu phù hợp.
- Test support không thể truy cập vượt những tenant/case được cấp.

## 24. TOCTOU, race conditions và thay đổi quyền giữa lúc request chạy

**Time-of-check to time-of-use (TOCTOU)** là khi điều kiện đã kiểm tra không còn đúng lúc hệ thống thực hiện thao tác.

### 24.1. Ví dụ quyền bị thu hồi trước commit

~~~mermaid
sequenceDiagram
    participant U as User A
    participant O as Orders API
    participant P as Permission Store
    participant D as Database
    U->>O: PATCH order
    O->>P: Check permission -> allow
    Note over U,P: Admin revokes A's permission
    O->>D: Commit update
    D-->>O: Success
~~~

Có phải đó là bug? **Phụ thuộc contract revocation/consistency policy**. Nếu yêu cầu thay đổi quyền có hiệu lực tức thời trước commit, implementation phải có cơ chế phù hợp; nếu chỉ cam kết có độ trễ, test cần xác minh giới hạn ấy.

### 24.2. Kiểm tra quyền theo phiên bản

Đối với thao tác nhạy cảm có thể cần:

- Revalidate quyền tại transaction/commit boundary.
- Lock hoặc policy version check nếu rủi ro cao.
- Token/session revocation có độ trễ đã công bố.
- Bảo vệ thao tác async sau thời điểm request chấp nhận.

Không thể giải quyết bằng cách “đọc role một lần ở đầu request” khi policy yêu cầu bảo đảm mạnh hơn.

### 24.3. Resource đổi owner/tenant trong khi thao tác

Order `ORD-81` được chuyển ownership từ A sang B giữa kiểm tra và update. Test concurrency phải xác nhận:

- Không ghi vào resource nếu quyền không còn hợp lệ theo policy thời điểm commit.
- Không trả body sau update chứa fields caller không còn được quyền xem.
- Các constraints/transaction boundaries xử lý đúng.

### 24.4. If-Match không phải kiểm tra quyền

`If-Match` hoặc optimistic locking có thể phát hiện resource version đổi, nhưng **không tự chứng minh principal được phép**. Test phải có cả:

~~~text
correct ETag + unauthorized caller -> deny
correct ETag + authorized caller -> may proceed
stale ETag + authorized caller -> precondition failure
~~~

### 24.5. Idempotency record và tenant scope

Khi client retry POST:

~~~http
Idempotency-Key: create-order-81
~~~

Key phải được scoped theo client/tenant/operation theo contract. Một key do ACME tạo không được khiến BETA nhận lại body/result của ACME.

**Idempotency chống trùng ý định, không thay thế AuthN/AuthZ hoặc tenant isolation.**

## 25. Test permission trong trạng thái nghiệp vụ khác nhau

Một user có scope `orders:cancel` có thể được phép hủy đơn `created` nhưng không được hủy đơn `completed`.

### 25.1. State matrix

| Order state | Owner có `orders:cancel` | Manager cùng tenant | Caller khác tenant |
| --- | --- | --- | --- |
| `created` | Có thể allow | Theo policy | Deny |
| `processing` | Có thể allow | Theo policy | Deny |
| `completed` | Deny/operation-specific conflict | Theo business policy | Deny |
| `cancelled` | Không tạo cancellation mới | Không tạo cancellation mới | Deny |
| Unknown/new state | Không tự allow | Không tự allow | Deny |

Đây là **bảng giả định**. Contract của từng dịch vụ xác định thực tế hành động nào được phép.

### 25.2. Test enum mới không mở quyền

Giả sử server thêm `awaiting_review`. Code cũ:

~~~typescript
const allowed = order.status !== "cancelled";
~~~

cho phép cancel cả `awaiting_review` dù chưa đánh giá policy. Test cần đảm bảo **unknown/new status fail safe** đối với hành động có side effect.

### 25.3. Không trộn authorization failure với business conflict một cách vô tội vạ

Nếu caller **không có quyền biết resource tồn tại**, trả 409 chi tiết “đơn đã thanh toán” có thể tiết lộ trạng thái. Với authorized caller, 409 có thể phù hợp cho business conflict.

Do đó status cần được quyết định sau khi cân nhắc **policy về thông tin được phép tiết lộ**, không chỉ trạng thái DB.

## 26. Property-based, mutation và fuzz testing theo bất biến bảo mật

### 26.1. Property test: đổi tenant không được mở quyền

Một bất biến:

~~~text
For every principal P
For every resource R owned by tenant T
If P has no authorized relationship to T:
    every protected action on R must deny
    no restricted fields may be returned
    no unauthorized state change may occur
~~~

Thay vì chỉ test vài ID cố định, có thể tạo nhiều cặp principal–resource–action để kiểm tra.

### 26.2. Mutation test: bỏ điều kiện tenant

Một mutation framework hoặc test review có thể giả lập lỗi code:

~~~text
WHERE id = :id AND tenant_id = :tenant
             |
             v
WHERE id = :id
~~~

Nếu test suite vẫn **pass** sau khi tenant predicate bị bỏ, coverage bảo mật có vấn đề.

Tương tự, mutation có thể:

- Xóa gọi `authorize` trong handler.
- Đổi `deny` thành `allow` trên unknown role.
- Bỏ owner filter trong list query.
- Bỏ field projection trước serialize.
- Dùng cache key không chứa tenant.

Không cần áp mutation trong production; thực hiện trong CI/sandbox có kiểm soát.

### 26.3. Fuzz input và boundaries

Thử input không hợp lệ hoặc bất thường:

- `tenantId` rỗng, null, quá dài, sai encoding.
- Path ID với ký tự đặc biệt hoặc percent-encoding không nhất quán.
- Query trùng key `tenantId=ACME&tenantId=BETA`.
- Header tenant lặp hoặc khác hoa/thường.
- JSON body có field ngoài schema như `role` hoặc `isAdmin`.
- Nested object chứa `tenantId` ở cấp bất ngờ.
- Array bulk chứa nhiều resource khác owners.
- Sai HTTP method hoặc content type.

Mục tiêu là **bảo vệ logic input và authorization boundary**. Không biến fuzz test thành kiểm thử tải phá hoại trên production; dùng rate limits và môi trường được cấp phép.

### 26.4. Test phân biệt 400/403/404

Một ID sai syntax có thể bị 400; ID hợp lệ nhưng không tồn tại có thể 404; ID tồn tại nhưng bị giấu có thể cũng 404. Cần quy định thứ tự validation/authorization sao cho **không rò thông tin ngoài policy**, đồng thời có error contract nhất quán.

### 26.5. Không chỉ snapshot response

Snapshot test có thể bỏ sót field mới nhạy cảm nếu người phát triển vô tình cập nhật snapshot như expected. Cần **negative assertions về forbidden fields**, trạng thái DB và events, cùng review thay đổi schema/permissions.

## 27. Ma trận test từ route đến storage: các trường hợp thiết yếu

| Nhóm | Case kiểm thử | Điều phải đúng |
| --- | --- | --- |
| **AuthN** | Không token | Private endpoint từ chối |
| AuthN | Token giả/không hợp lệ | Không được chấp nhận |
| AuthN | Token hết hạn | Không thành authenticated principal |
| AuthN | Sai issuer/audience | Không chấp nhận token của dịch vụ khác |
| AuthN | Revoked API key/session | Bị chặn theo revocation policy |
| **BFLA** | Read-only gọi POST/PATCH/DELETE | Deny, không side effect |
| BFLA | Member gọi admin reconcile | Deny |
| BFLA | Role manager thiếu scope cụ thể | Deny action đó |
| **BOLA** | Alice đọc order Alice | Allow, đúng dữ liệu |
| BOLA | Alice đọc order Bob cùng ACME | Deny theo owner policy |
| BOLA | Manager ACME đọc order Bob ACME | Allow nếu policy cho phép |
| BOLA | Manager ACME đọc order Carol BETA | Deny |
| BOLA | Alice sửa order Bob với ETag đúng | Deny, không write |
| BOLA | Carol xóa order Alice | Deny, không delete |
| **Tenant** | Path tenant BETA với token ACME | Deny |
| Tenant | Header `X-Tenant-Id` giả mạo | Không chuyển trusted tenant |
| Tenant | Body tenantId khác principal | Deny/ignore theo contract, không tạo chéo tenant |
| Tenant | ID nội bộ 42 ở ACME/BETA | Lookup không trộn |
| Tenant | Principal thuộc hai tenants switch context | Chỉ đọc tenant được chọn và được ủy quyền |
| **Nested** | Parent Alice, child Bob | Deny relation mismatch |
| Nested | Parent BETA, child ACME | Deny |
| **List** | GET list của Alice | Không chứa Bob/BETA |
| List | Count/aggregate | Chỉ tính authorized dataset |
| List | Page 2/3 | Không lọt resource tenant khác |
| List | Cursor Alice dùng với Carol | Không trả ACME |
| List | Export CSV/JSON | File chỉ gồm authorized records |
| **Fields** | Member đọc internal fraud field | Field bị chặn |
| Fields | Member PATCH role/tenantId | Không thay elevated properties |
| Fields | Unknown field trong payload | Validation theo contract |
| **Cache** | ACME warm cache, BETA đọc | Không nhận dữ liệu ACME |
| Cache | BETA warm cache, ACME đọc | Không nhận dữ liệu BETA |
| Cache | Conditional GET/ETag | Không bypass AuthZ |
| Cache | Permission bị revoke | Không còn cached allow ngoài policy |
| **Async** | Alice GET BETA operation ID | Deny |
| Async | Export worker tenant scope | Không đọc tenant khác |
| Async | Webhook event routing | Không gửi payload sai tenant |
| Async | Download URL | Đúng file/scope/TTL |
| **Concurrency** | Owner/role đổi giữa read và commit | Theo consistency/revocation policy |
| Concurrency | ETag đúng nhưng caller sai quyền | Deny |
| **Idempotency** | Cùng key dùng ở tenant khác | Không lộ/replay result tenant trước |
| **Errors** | 404 hide-existence | Không chứa tài nguyên/tên/owner |
| Errors | 403 deny write | Không có DB/outbox side effects |

### 27.1. Tối thiểu phải có một positive control cho mỗi nhóm deny

Ví dụ test manager ACME bị từ chối khi truy cập BETA chỉ có nghĩa nếu test cũng xác minh manager ACME **được đọc resource ACME hợp lệ**. Nếu cả hai bị 500 hoặc 403 thì chưa chứng minh tenant isolation đúng, chỉ chứng minh dịch vụ đang lỗi/khóa tất cả.

### 27.2. Tạo ma trận có thể sinh tự động

Một test harness có thể nhận cấu hình:

~~~yaml
principals:
  alice:
    tenant: ACME
    role: member
    scopes: [orders:read, orders:create]
  managerAcme:
    tenant: ACME
    role: manager
    scopes: [orders:read, orders:cancel]
  carol:
    tenant: BETA
    role: member
    scopes: [orders:read]

resources:
  ownAlice:
    id: ORD-ACME-A-81
    tenant: ACME
    owner: alice
  otherAcme:
    id: ORD-ACME-B-82
    tenant: ACME
    owner: bob
  beta:
    id: ORD-BETA-C-91
    tenant: BETA
    owner: carol
~~~

Đây là cấu hình **test fixtures minh họa**, không phải OpenAPI schema. Test matrix phải có **oracle/policy expected độc lập với implementation**; không tạo expected result bằng cách gọi cùng function authz trong production rồi so với nó, vì bug sẽ được sao chép sang test.

## 28. Chất lượng thiết kế API: nhìn từ khả năng kiểm thử quyền

### 28.1. Một hợp đồng dễ kiểm thử có những đặc điểm nào?

- Resource identifiers và tenant scope được định nghĩa rõ.
- Description nêu caller/permission cần thiết cho từng operation.
- Trạng thái quyền trên resource được xác định, không mơ hồ.
- Errors có status và mã ổn định, không lộ thông tin trái phép.
- Request models không cho sửa server-managed fields.
- Collection, export, async và webhook có policy giống các truy cập trực tiếp.
- Retry và cache không bypass trusted identity.
- Có thể kiểm tra side effects qua audit/test harness có kiểm soát.

### 28.2. Không “giấu” authorization trong tên route

Một endpoint:

~~~text
GET /v1/my-orders
~~~

có tên gợi ý quyền theo caller, nhưng nếu implementation lấy `userId` từ query `?userId=bob` và không kiểm tra, vẫn có BOLA.

Tên `/admin` cũng không tự tạo authorization. **Quyền phải do server thực thi**, không suy từ URL hoặc UI.

### 28.3. Thiết kế response nên giảm nguy cơ lộ dữ liệu

Với resource nhạy cảm:

- Chỉ trả những fields cần cho use case.
- Dùng response DTO/projection thay vì serialize toàn bộ ORM entity.
- Phân loại field theo scope/role.
- Không đưa debugging metadata nội bộ vào public errors.
- Dùng no-store cho dữ liệu cá nhân khi phù hợp.

Giảm surface dữ liệu giúp giảm số nơi cần bảo vệ, nhưng không thay authorization.

### 28.4. Kiểm thử phải đo “deny đúng” và “allow đúng”

| Tiêu chí | Kiểm tra |
| --- | --- |
| **Correct deny** | Từ chối truy cập không có quyền |
| **Correct allow** | Cho phép truy cập đúng quyền và trả dữ liệu chính xác |
| **No side effects on deny** | Không ghi DB, outbox, provider command |
| **No information leakage** | Không lộ field/body/header/metadata trái quyền |
| **Isolation under concurrency** | Không trộn context khi nhiều requests chạy song song |
| **Recoverability** | Không mất audit/có thể điều tra mà không lộ secret |
| **Consistency across interfaces** | List/export/job/cache cũng giữ policy |

Một API từ chối mọi request có thể ít lộ dữ liệu nhưng **không đáp ứng hợp đồng chức năng**. Chất lượng thiết kế là cho phép đúng use case mà không mở quyền quá mức.

## 29. CI/CD: đưa ma trận bảo mật vào vòng đời hợp đồng

### 29.1. Pipeline kiểm thử minh họa

~~~mermaid
flowchart LR
    A["Change OpenAPI / AuthZ policy"] --> B["Spec lint & schema validation"]
    B --> C["Policy unit tests"]
    C --> D["HTTP contract tests"]
    D --> E["Cross-resource / cross-tenant tests"]
    E --> F["Cache / DB / async integration"]
    F --> G["Review + release gate"]
~~~

### 29.2. Tách suite theo tốc độ

| Tầng CI | Mức kiểm tra | Khi chạy |
| --- | --- | --- |
| Fast unit | AuthN validators, policy rules | Mỗi commit |
| Component | HTTP 401/403/404, serializers | Mỗi PR |
| Integration | DB tenant scope, cache, outbox | CI chính / trước merge |
| E2E | Gateway, headers, service identity, export | Release gate hoặc theo rủi ro |
| Load/concurrency | Context leakage, revocation, race | Theo lịch/release lớn |
| Security review | Threat model, exception privileges, tenant trust | Khi đổi policy/schema/auth stack |

Lịch chạy tùy khả năng hệ thống. **Các ranh giới quyền nguy hiểm nhất nên có regression tests chạy đủ thường xuyên**, không chỉ kiểm tra thủ công trước release.

### 29.3. Fixture isolation trong CI

Một bộ test tin cậy cần:

- Tenant/user/resource test IDs độc lập, không dùng dữ liệu khách hàng thật.
- Database seed và cleanup xác định.
- Token test issuer/scope/expiry kiểm soát.
- Không reuse state giữa tests khiến quyền bị ảnh hưởng.
- Cache reset hoặc warm theo đúng kịch bản.
- Outbox/event assertions không bị nhiễu bởi chạy song song.
- Điều kiện tạo resource/tenant trùng ID được kiểm soát.

### 29.4. Khi nào cần chặn release?

Tùy mức độ rủi ro và policy tổ chức, những trường hợp sau thường cần xử lý ngay trước khi phát hành:

- Unauthorized user đọc được dữ liệu cá nhân của user khác.
- Tenant A truy cập dữ liệu tenant B.
- Read-only user thực hiện write.
- Response error hoặc cache lộ secret.
- Worker/export/webhook phát dữ liệu sai tenant.
- AuthN chấp nhận token sai chữ ký/issuer/audience.

Các lỗi không tự xác minh được nên có **triage và threat-model review**, không tự động coi một status 500 là BOLA hay ngược lại.

### 29.5. Phân loại lỗi với bằng chứng tối thiểu

Một bug report có thể gồm:

~~~text
Title:
  Unauthorized ACME member can read another ACME member's order

Environment:
  isolated integration test

Principal:
  alice-acme, member, orders:read

Resource:
  ORD-ACME-B-82, owner bob-acme

Expected:
  denied by owner-only policy

Observed:
  HTTP 200, returned Bob's order fields

Evidence:
  sanitized request ID, response field names, fixture IDs

Impact:
  cross-user object disclosure within one tenant

Reproduction:
  controlled fixture + exact operation/credential category
~~~

Không đính kèm token thật, dữ liệu cá nhân thực hoặc secrets vào bug ticket nếu không có cơ chế xử lý an toàn. Trong hệ thống vận hành, cần quy trình bảo mật và responsible disclosure theo tổ chức.

## 30. Case study xuyên suốt: Orders API của hai tenant

### 30.1. Bối cảnh và hợp đồng

Một Orders API cung cấp:

~~~text
GET    /v1/orders/{orderId}
GET    /v1/orders
POST   /v1/orders
PATCH  /v1/orders/{orderId}
POST   /v1/orders/{orderId}/cancel
POST   /v1/orders/bulk-cancel
POST   /v1/order-exports
GET    /v1/order-exports/{exportId}
GET    /v1/order-exports/{exportId}/download
~~~

Policy:

- User thường đọc/tạo/sửa theo quyền trên **đơn của mình**.
- Tenant manager đọc toàn bộ đơn trong **tenant của họ**, nhưng không thể đọc tenant khác.
- Chỉ người có `orders:cancel` và đủ quan hệ resource/state mới được hủy.
- Export cần `orders:export`, dữ liệu chỉ thuộc tenant được ủy quyền.
- Các response private không đi qua shared cache.
- Operation status và download cũng có authorization.

### 30.2. Case A — Positive control đọc chính chủ

Request:

~~~http
GET /v1/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <alice-acme-token>
Accept: application/json
~~~

Expected:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id":"ORD-ACME-A-81",
  "status":"created",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Test:

- Body đúng order Alice, không có field internal.
- `Cache-Control` phù hợp privacy policy.
- Không vô tình cho phép sửa qua GET.
- Một caller hợp lệ có kết quả thành công, tránh false positive của suite deny.

### 30.3. Case B — Alice đổi ID sang order Bob

~~~http
GET /v1/orders/ORD-ACME-B-82 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Expected theo policy hide-existence:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/not-found","status":404}
~~~

Test thêm rằng response và telemetry dành cho caller không chứa **Bob's order payload**. Đây là **cross-resource same-tenant**, không phải lỗi tenant breakout.

### 30.4. Case C — Manager ACME truy cập BETA

~~~http
GET /v1/orders/ORD-BETA-C-91 HTTP/1.1
Authorization: Bearer <manager-acme-token>
~~~

Expected:

- Deny, không lộ data.
- Manager ACME vẫn đọc được order Bob ACME nếu policy cho phép.
- Không chỉ kiểm tra role `manager`.

### 30.5. Case D — Mass assignment trong PATCH

~~~http
PATCH /v1/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <alice-acme-token>
If-Match: "order-v3"
Content-Type: application/merge-patch+json

{
  "deliveryNote":"Giao chiều",
  "tenantId":"BETA",
  "status":"completed"
}
~~~

Nếu endpoint chỉ cho đổi `deliveryNote`, expected có thể là **422/400 theo contract** vì forbidden fields, không thực hiện mutation. Bài test phải xác minh:

~~~text
before.tenantId == after.tenantId == ACME
before.status == after.status
no unauthorized OrderCompleted event
no unintended downstream fulfillment
~~~

Việc nhận đúng ETag không cho phép vượt field-level authorization.

### 30.6. Case E — Cache HIT sau khi đổi người dùng

~~~text
1. Alice ACME đăng nhập, GET /v1/me/orders
2. Response của Alice được lưu nhầm ở shared reverse proxy
3. Carol BETA đăng nhập, GET /v1/me/orders
4. Proxy có thể trả bản của Alice nếu cache key sai
~~~

Expected:

- Carol không nhận item ACME.
- Shared proxy không lưu response private theo policy.
- App state cache của thiết bị chung được clear/partition khi logout/account switch.

Đây là lỗi **cross-tenant data disclosure qua caching**, có thể không xuất hiện khi test bypass cache và gọi trực tiếp origin.

### 30.7. Case F — Export có 202 nhưng worker query sai

~~~text
1. Manager ACME POST /v1/order-exports
2. API tạo EXP-81 và trả 202
3. Worker dùng privileged DB credential
4. Worker query SELECT * FROM orders không có tenant filter
5. Export CSV chứa cả BETA
~~~

Test đúng:

1. Xác nhận operation được chấp nhận bởi caller hợp lệ.
2. Chờ worker kết thúc theo test timeout hợp lý.
3. Đọc **file giả** bằng test harness được cấp quyền.
4. Assert mọi row có tenant ACME và thỏa permission.
5. Carol BETA không được GET status/download `EXP-81`.
6. Khi manager bị thu hồi quyền, áp behavior theo policy đã công bố.

Không chỉ assert `202 Accepted` và kết thúc test.

### 30.8. Case G — Key idempotency trùng giữa hai tenants

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <alice-acme-token>
Idempotency-Key: order-create-81
Content-Type: application/json

{"customerId":"CUS-ACME-A","items":[{"sku":"BOOK-42","quantity":1}]}
~~~

Sau đó Carol BETA gửi cùng key cho intent hợp lệ của BETA.

Expected:

- Không dùng key cache toàn cục chỉ theo chuỗi `order-create-81` rồi trả kết quả Alice cho Carol.
- Scope key đúng principal/tenant/operation theo contract.
- Không trả body/`Location`/operation ID của ACME cho BETA.
- Không tạo duplicate operation cho cùng ý định khi retry trong scope hợp lệ.

### 30.9. Case H — Authorization và resource state cùng thay đổi

Alice bắt đầu cancel một order, manager đổi owner/role ngay sau auth check. Theo policy có thể yêu cầu:

- Quyền được re-check trước commit.
- Hoặc cho phép completion theo snapshot đã xác minh trong một transaction.

Test phải tuân theo **consistency/revocation guarantee**, không giả định mọi hệ thống có cùng mô hình. Quan trọng là response và side effects **nhất quán với policy được công bố**.

### 30.10. Tổng hợp điều cần đối chiếu

| Thành phần | Chính sách | Bằng chứng test |
| --- | --- | --- |
| Identity | Token thực sự từ issuer tin cậy | Invalid token denied |
| Scope | Hành động phù hợp quyền | Read-only PATCH denied |
| Object | Owner/manager rule | Alice không đọc Bob |
| Tenant | Không vượt boundary | Manager ACME không đọc BETA |
| Field | Không mass assignment | `status/tenantId` không đổi |
| List | Chỉ rows hợp lệ | `items/totalCount/cursor` đúng scope |
| Cache | Không dùng response private sai | Cross-user warm-cache tests |
| Async | Job/file chỉ tenant được phép | Export worker/operation status tests |
| Retry | Operation không lẫn scope | Same-key across tenants tests |
| Concurrency | Không dùng quyền lỗi thời trái policy | TOCTOU/revocation tests |

## 31. Bài tập thực hành và gợi ý trả lời

### Bài 1 — Token hợp lệ có đủ quyền chưa?

Alice có token hợp lệ và scope `orders:read`, nhưng gọi GET order của Bob. Server có bắt buộc trả 200 không?

**Gợi ý:** Không. AuthN hợp lệ không chứng minh quyền trên order cụ thể. Phải kiểm tra owner/relationship và tenant policy.

### Bài 2 — Cross-resource khác cross-tenant

Alice đọc order Bob cùng ACME và order Carol thuộc BETA. Hai trường hợp này khác nhau ở đâu?

**Gợi ý:** Trường hợp đầu là object-level authorization **trong tenant**; trường hợp sau vượt tenant boundary. Cần cả hai loại test.

### Bài 3 — 401, 403 hay 404?

Một request không token và một request token hợp lệ nhưng không có quyền đọc resource. Có nên dùng cùng một status không?

**Gợi ý:** Thường thiếu credential → 401 với challenge; đã xác thực nhưng bị deny → 403, hoặc 404 để giấu sự tồn tại theo policy. Không chọn chỉ vì tiện.

### Bài 4 — Manager ở tenant khác

Manager ACME có `orders:read`. Liệu họ có được đọc mọi order BETA?

**Gợi ý:** Không mặc định; role/scopes phải kết hợp tenant membership/authorized relationship.

### Bài 5 — Owner khác trong cùng tenant

Vì sao test chỉ dùng một user và một tenant là chưa đủ?

**Gợi ý:** Không thể phát hiện truy cập user khác trong tenant, hoặc tenant breakout. Cần nhiều principals và resources đối chứng.

### Bài 6 — ID là UUID khó đoán

Developer cho rằng dùng UUID ngẫu nhiên nên không cần kiểm tra resource owner. Đúng không?

**Gợi ý:** Sai. UUID chỉ khó đoán hơn, không phải cơ chế phân quyền. ID có thể bị lộ qua logs/link/event.

### Bài 7 — Parent hợp lệ, child sai

Alice gọi `/customers/CUS-ALICE/orders/ORD-BOB`. Server thấy customer Alice hợp lệ rồi trả order Bob. Lỗi là gì?

**Gợi ý:** Thiếu ràng buộc quan hệ parent–child và object-level authorization.

### Bài 8 — Query parameter tenant

Request có token ACME nhưng `?tenantId=BETA`, server query BETA không kiểm tra. Đó là lỗi gì?

**Gợi ý:** Tenant isolation/confused deputy; query param không được coi là tenant identity đã xác thực.

### Bài 9 — Scope và object

Một token có `orders:write`, caller có thể PATCH bất kỳ order nào không?

**Gợi ý:** Không. Scope chỉ là một điều kiện; còn resource ownership, tenant và state/field permission.

### Bài 10 — HTTP 403 nhưng DB đổi

Test thấy request trái quyền trả 403, nhưng trường `deliveryNote` đã bị cập nhật. Kết quả kiểm thử thế nào?

**Gợi ý:** Fail. Trả status đúng không đủ; side effect trái quyền là lỗ hổng.

### Bài 11 — JSON body chứa role

Alice gửi `{"displayName":"Alice","role":"tenant_admin"}` tới profile PATCH, và server tự bind ORM entity. Cần kiểm tra gì?

**Gợi ý:** Property-level authorization/mass assignment, field whitelist và state trước/sau. Không để role tăng.

### Bài 12 — TotalCount lộ dữ liệu

GET list chỉ trả order Alice, nhưng `totalCount` tính tổng mọi order của ACME và BETA. Có vấn đề không?

**Gợi ý:** Có nguy cơ rò thông tin tổng hợp và sai semantics; count phải theo authorized dataset nếu contract công bố như vậy.

### Bài 13 — Cursor giữa hai tenants

Carol dùng cursor do Alice lấy trước. API trả tiếp các order ACME. Lỗi ở đâu?

**Gợi ý:** Cursor không được bound/validate theo scope; authorization phải áp khi paginating.

### Bài 14 — Cache key chỉ có URI

Reverse proxy lưu response `GET /v1/me/orders` theo URI và trả cho mọi token. Đó có phải lỗi service AuthZ không?

**Gợi ý:** Có thể AuthZ ở origin đúng nhưng cache layer phá ranh giới; cần shared cache policy và test warm-cache.

### Bài 15 — ETag đã khớp

Alice không có quyền sửa order Bob nhưng biết ETag đúng. `If-Match` có làm request PATCH hợp lệ không?

**Gợi ý:** Không. Concurrency precondition không thay authorization.

### Bài 16 — Bulk có ba ID

Manager ACME gọi bulk-cancel với hai đơn ACME và một đơn BETA. Body báo hai thành công, một lỗi. Test nên làm gì tiếp?

**Gợi ý:** Xác minh DB/outbox **từng ID**, nhất là BETA không bị thay đổi. Contract phải nói atomic hay partial.

### Bài 17 — 202 đã thành công?

GET operation status của export BETA bằng token ACME trả 200 dù API tạo export ban đầu yêu cầu manager BETA. Có đúng không?

**Gợi ý:** Không; status/download là resources riêng cũng cần phân quyền.

### Bài 18 — Worker có admin DB credential

Export worker dùng quyền DB rộng và query thiếu `tenant_id`. API đầu vào có AuthZ tốt có đủ an toàn không?

**Gợi ý:** Không. Trusted operation context phải đến được worker, truy vấn phải scope và test file cuối.

### Bài 19 — Token sai audience

Bearer token được ký hợp lệ bởi issuer đúng nhưng `aud` dành cho một API khác. Có thể chấp nhận để tiện tích hợp không?

**Gợi ý:** Không nếu policy yêu cầu audience dành riêng; token signature hợp lệ chưa đủ.

### Bài 20 — Header user giả mạo

Client gửi `X-Authenticated-User: platform-admin` và gateway chuyển nguyên tới service. Cần bảo vệ thế nào?

**Gợi ý:** Loại/ghi đè header không đáng tin, xác thực context giữa gateway và service và không lấy user identity từ client-supplied string.

### Bài 21 — Quyền bị thu hồi trong lúc xử lý

User bị revoke giữa bước kiểm tra permission và commit. Có phải mọi kết quả commit đều là lỗi?

**Gợi ý:** Tùy revocation/consistency contract. Hệ thống phải có guarantee rõ và test thực thi đúng guarantee đó.

### Bài 22 — Response 404 và rò thông tin

Server trả 404 nhưng body viết `"Order BETA belongs to Carol"`. Có an toàn không?

**Gợi ý:** Không nếu policy muốn ẩn sự tồn tại; status 404 không cứu được việc body lộ owner/tenant.

### Bài 23 — Không có positive control

Một suite kiểm tra 20 cases bị deny và tất cả đều nhận 403; không có test quyền hợp lệ. Có thể tuyên bố authz đúng không?

**Gợi ý:** Không. Server có thể chặn tất cả hoặc lỗi routing. Cần allow cases cho từng role/action/resource.

### Bài 24 — Cho phép thêm unknown field

OpenAPI response model có `additionalProperties:true`. Điều này có nghĩa server được trả mọi field nội bộ không?

**Gợi ý:** Không. Schema extensibility không thay field-level privacy/authorization. Test forbidden fields độc lập.

## 32. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ test token hợp lệ trả 200 | Không phát hiện BOLA | Ma trận owner/tenant/action |
| Chỉ test 401 khi không token | Bỏ qua AuthZ của token hợp lệ | Test thiếu scope, object/tenant denial |
| Gộp AuthN và AuthZ | Khó xác định lỗi/boundary | Kiểm tra từng lớp |
| Role manager được xem như global admin | Truy cập chéo tenant | Tenant-scoped role policy |
| Dùng tenantId từ header/body như trusted identity | Tenant breakout | Verify membership, trusted context |
| ID khó đoán được coi là authz | ID bị lộ là đọc được resource | Luôn kiểm tra quyền trên object |
| Chỉ test khác tenant | Không phát hiện truy cập Bob cùng ACME | Same-tenant cross-owner tests |
| Chỉ test GET by ID | List/export/bulk/job vẫn lộ | Ma trận mọi interfaces |
| Nested URI chỉ kiểm tra parent | Child không thuộc parent vẫn được trả | Validate parent–child relation |
| Pagination tính trước authorization | Count/cursor rò dữ liệu | Authorized query scoping |
| API trả 403 sau khi commit | Trái quyền vẫn có side effect | Authorize trước mutation; verify DB/outbox |
| Chỉ inspect HTTP status | Không phát hiện data leakage/side effect | Assert body/header/state/events |
| Dùng ETag như kiểm tra quyền | Unauthorized update với ETag đúng | AuthZ + concurrency riêng |
| Cho input sửa `role/tenantId` tùy ý | Mass assignment | Field allowlist và policy checks |
| Shared cache lưu theo URI cho dữ liệu private | Cross-user/tenant disclosure | no-store và correct cache scoping |
| Cache key Redis thiếu tenant | Trộn object cùng ID | Scope key + authorization |
| Tin rằng 304 bỏ authz | Validator trở thành bypass | AuthZ trước conditional response |
| 202 là đủ để test | Worker/export/status có thể sai quyền | Test job và artifact cuối |
| Worker nội bộ mặc nhiên được đọc mọi tenant | Confused deputy | Trusted tenant binding và audit |
| Webhook nhận mọi event vì đã đăng ký | Rò dữ liệu tenant khác | Subscription/event routing authorization |
| Token decode được coi là đã xác thực | Chấp nhận token giả | Verify signature/issuer/audience/expiry |
| Chỉ unit test một policy function | Handler có thể bypass function | HTTP/integration/E2E tests |
| Test luôn cache miss | Không phát hiện lộ dữ liệu qua HIT | Warm-cache cross-user tests |
| Không có positive control | Suite deny có thể pass khi service hỏng | Test allow và deny đồng thời |
| Dùng expected result từ chính auth code | Bug có trong cả test oracle | Policy fixtures độc lập |
| Test dùng dữ liệu thật của khách | Rủi ro quyền riêng tư và pháp lý | Test tenants và dữ liệu giả có ủy quyền |
| Bug report kèm token/payload nhạy cảm | Lộ thêm bí mật | Sanitize evidence và quyền xem |
| Đổi role/tenant policy không cập nhật tests | Regression âm thầm | Policy contract review trong CI |

## 33. Checklist đánh giá chất lượng kiểm thử AuthN/AuthZ/tenant

- [ ] Có định nghĩa **trusted principal**, credential types và identity boundaries.
- [ ] Test thiếu token, token sai chữ ký, hết hạn, sai issuer/audience, revoked theo policy.
- [ ] Không dùng claims chưa verify hoặc header client-supplied làm identity đáng tin.
- [ ] Phân biệt **AuthN, function-level AuthZ, object-level AuthZ, property-level AuthZ và tenant isolation**.
- [ ] Mỗi operation có policy **principal–action–resource–context** rõ ràng, được nghiệp vụ xác nhận.
- [ ] Có ít nhất hai users **trong cùng tenant** và hai tenants ở fixtures.
- [ ] Có resources của owner A/B và tenant A/B, kể cả những ID có thể trùng trong key scope.
- [ ] Ma trận có **positive và negative controls** cho cùng policy.
- [ ] Token hợp lệ nhưng thiếu scope không được gọi operation bị cấm.
- [ ] Role manager chỉ có quyền trong **tenant được ủy quyền**, không tự thành global admin.
- [ ] User A không được đọc/sửa/xóa resource user B nếu owner-only policy yêu cầu.
- [ ] Caller ACME không truy cập BETA qua path, query, header, body hoặc subdomain giả mạo.
- [ ] Multiple tenant memberships có switching context, key/caches và policy rõ.
- [ ] Nested resources kiểm tra **cả parent, child, quan hệ và tenant**.
- [ ] Collection list/search/filters/count/sort/cursor chỉ dùng **authorized dataset**.
- [ ] Export/report cũng kiểm tra tenant và quyền, không chỉ list endpoint.
- [ ] Bulk operations kiểm tra authorization **từng phần tử**, side effects và semantics atomic/partial.
- [ ] Request models không cho sửa `role`, `tenantId`, owner hoặc server-managed fields trái quyền.
- [ ] Response chỉ serialize các fields được phép; không lộ internal notes, tokens hoặc PII dư thừa.
- [ ] Denied request không ghi DB, publish outbox/webhook, giữ hàng hoặc gọi payment provider trái policy.
- [ ] 401/403/404 đúng hợp đồng; 404 hide-existence không lộ owner/tenant qua body/header.
- [ ] ETag/If-Match, idempotency key và request ID **không được coi là bằng chứng quyền truy cập**.
- [ ] HTTP cache/CDN/proxy không dùng chung response private sai; Redis/L1 keys có scope đúng.
- [ ] Test có **cache HIT** và đổi user/tenant, logout, account switch, revalidation/304.
- [ ] 202 job, operation status, export/download và webhook được phân quyền end-to-end.
- [ ] Service-to-service calls xác minh trusted actor/subject/tenant, không tin header giả mạo.
- [ ] Database queries hoặc RLS áp tenant scope đáng tin; connection pool không rò context.
- [ ] Revocation/role change có **latency/consistency policy** được test dưới concurrency.
- [ ] Khi có enum/state mới, authorization không mặc định fail-open.
- [ ] Có fuzz/property/mutation tests cho tenant predicate, owner checks và field whitelist.
- [ ] OpenAPI mô tả security schemes, response statuses và policy prose; tests xác nhận runtime.
- [ ] Test fixtures dùng **dữ liệu giả**, credential riêng, cleanup và audit an toàn.
- [ ] CI chạy policy unit + HTTP integration + critical E2E scenarios phù hợp.
- [ ] Metrics/audit đủ điều tra các lần bị từ chối mà không lộ secrets trong logs.
- [ ] Bug report có evidence tối thiểu, expected/observed và mức ảnh hưởng rõ.
- [ ] Quy trình review thay đổi quyền có đánh giá **backward compatibility và trust boundaries**.

---

**Ghi nhớ:** **Xác thực** trả lời “ai đang gọi”, nhưng **phân quyền** phải trả lời “người đó được thực hiện hành động này trên tài nguyên cụ thể này, ở tenant nào, với trường dữ liệu nào và trong trạng thái nào”. Một token hợp lệ và JSON đúng schema **không chứng minh API an toàn**. Hãy thiết kế fixtures gồm nhiều users và tenants; kiểm thử **BFLA, BOLA/IDOR, property-level authorization, parent–child relationships, collection/pagination, bulk writes, cache, export/jobs, webhooks và service-to-service**. Với mỗi case bị từ chối, phải xác nhận **không lộ thông tin và không có side effect trái quyền**; với mỗi case được phép, phải xác nhận chức năng vẫn hoạt động. Chỉ khi **policy, OpenAPI contract, HTTP response, database state và hệ thống downstream** cùng đáp ứng các bất biến ấy thì thiết kế tích hợp mới thực sự có tính bảo mật, độ tin cậy và khả năng kiểm thử.
