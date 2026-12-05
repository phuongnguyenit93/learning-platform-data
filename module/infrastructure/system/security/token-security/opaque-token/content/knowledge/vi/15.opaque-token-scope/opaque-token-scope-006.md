# Scope dạng read trong OAuth 2.0 và opaque access token

Trong OAuth 2.0, **scope** mô tả phạm vi quyền mà một **access token** được cấp để sử dụng. Một quy ước rất phổ biến là đặt scope có hậu tố **`.read`**, chẳng hạn `orders.read`, `profile.read` hoặc `invoices.read`. Scope dạng read giúp Resource Server phân biệt **quyền đọc** với các quyền **tạo, sửa, xóa** và những tác vụ nhạy cảm khác.

Tuy nhiên, **OAuth 2.0 không định nghĩa một scope `read` dùng chung cho mọi API**. RFC 6749 quy định cơ chế truyền và xử lý danh sách scope, còn **tên và ý nghĩa của từng scope do Authorization Server, Resource Server và sản phẩm thống nhất**. Vì vậy, `orders.read` có thể cho phép xem đơn hàng theo chính sách của Orders API, nhưng **không tự cho phép xem tất cả đơn hàng**, không đồng nghĩa `billing.read`, và không tự chứng minh token còn hiệu lực.

Với **opaque access token**, Resource Server thường nhận scope đã được cấp qua **OAuth 2.0 Token Introspection (RFC 7662)**. Bài học này giải thích cách thiết kế, cấp, kiểm tra và vận hành **scope dạng read** an toàn, bao gồm **audience, thời hạn, thu hồi, caching, giới hạn trên từng tài nguyên và xử lý sự cố**.

## 1. Scope dạng read là gì?

Giả sử hệ thống có Orders API. Hai hành động khác nhau:

- Xem thông tin đơn hàng: `GET /orders/{id}`.
- Cập nhật thông tin đơn hàng: `PATCH /orders/{id}`.

Thiết kế có thể định nghĩa:

| Scope | Ý nghĩa do API công bố | Ví dụ thao tác |
| --- | --- | --- |
| `orders.read` | Được yêu cầu đọc thông tin đơn hàng trong **phạm vi dữ liệu được phép** | `GET /orders/{id}` |
| `orders.write` | Được yêu cầu tạo hoặc cập nhật đơn theo policy | `POST /orders`, `PATCH /orders/{id}` |
| `orders.delete` | Được yêu cầu xóa/hủy theo policy riêng | `DELETE /orders/{id}` |
| `orders.export` | Được yêu cầu xuất dữ liệu ở quy mô lớn nếu được phê duyệt | `POST /orders/export` |
| `orders.attachments.read` | Đọc tệp đính kèm mà chủ thể có quyền xem | `GET /orders/{id}/attachments/{fileId}` |

Đây là **một thiết kế scope minh họa**, không phải danh sách OAuth chuẩn. Đội API có thể dùng tên `read:orders` hoặc `orders:read`; điều quan trọng là **hợp đồng nhất quán, ý nghĩa rõ và tránh cấp quyền ngoài dự kiến**.

### 1.1. Read là quyền trên thao tác, chưa phải quyền trên đối tượng

Một access token có `orders.read` chỉ chứng minh rằng một loại thao tác đọc **nằm trong phạm vi ủy quyền**; còn việc chủ thể được đọc **đơn hàng nào** cần kiểm tra riêng.

Ví dụ:

```text
Token:
    active  = true
    aud     = https://api.orders.example
    scope   = orders.read
    sub     = user-42

Request:
    GET /orders/ord-999

Database:
    ord-999.owner = user-99
    ord-999.tenant = tenant-B
```

Nếu `user-42` không được chia sẻ quyền đọc `ord-999` và không có vai trò đặc biệt được phê duyệt, Resource Server **phải từ chối**, mặc dù token đúng audience và scope.

Đây là sự khác biệt giữa:

1. **OAuth scope**: loại thao tác mà token được cấp quyền yêu cầu.
2. **Resource authorization**: quyền của chủ thể trên **một bản ghi, tenant hoặc tập dữ liệu cụ thể**.

### 1.2. Không có “quyền read mặc định” trong OAuth

Không được mặc định rằng:

- Mọi access token đều có scope `read`.
- `read` có ý nghĩa giống nhau tại tất cả Resource Server.
- `orders.write` **tự bao hàm** `orders.read`.
- Scope `read` chỉ cho phép phương thức HTTP GET trong mọi API.
- Token có scope `read` đương nhiên được xem dữ liệu cá nhân, dữ liệu nhạy cảm hoặc dữ liệu thuộc tenant khác.

Nếu muốn một quyền cao hơn bao hàm quyền thấp hơn, hệ thống phải có **quy tắc kế thừa được định nghĩa và kiểm thử tường minh**; tránh tự suy diễn dựa trên tên scope.

## 2. Scope read, audience và chủ thể là ba chiều độc lập

Trong OAuth 2.0, một quyết định cấp quyền API thường phải xét đồng thời:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **`scope`** | Token được phép yêu cầu **thao tác nào**? | `orders.read` |
| **`aud`** | Token được dự định sử dụng tại **API nào**? | `https://api.orders.example` |
| **`sub` / `client_id`** | Token đại diện cho **ai hoặc client nào**? | `user-42`, `reporting-client` |
| **`active`** | AS hiện có công nhận token đang hoạt động? | `true` |
| **Quyền tài nguyên** | Chủ thể được truy cập **bản ghi/tenant nào**? | `ord-123` trong `tenant-A` |
| **`exp`** | Token có còn nằm trong thời hạn được sử dụng? | Unix timestamp |

**Scope và audience không thay thế nhau.** Token có `orders.read` nhưng audience `https://api.billing.example` **không được dùng tại Orders API**. Token đúng audience Orders nhưng scope `billing.read` cũng **không đủ** để gọi endpoint cần `orders.read`.

### 2.1. Đọc cùng loại dữ liệu ở nhiều API

Một doanh nghiệp có thể triển khai:

- Orders API với audience `https://api.orders.example` và scope `orders.read`.
- Billing API với audience `https://api.billing.example` và scope `billing.read`.
- Reporting API với audience `https://api.reporting.example` và scope `reports.read`.

Tất cả có thể dùng chung một Authorization Server nhưng **không được chấp nhận chéo token chỉ vì cùng issuer**.

Nên tránh scope quá chung như `read` nếu hệ thống có nhiều API, trừ khi ý nghĩa được giới hạn rõ theo audience và từng Resource Server kiểm tra audience chính xác. Phạm vi càng mơ hồ, nguy cơ cấu hình sai càng lớn.

## 3. Authorization Server cấp read scope như thế nào?

**Authorization Server (AS)** quyết định phạm vi quyền đã cấp dựa trên yêu cầu của client, loại grant, thông tin người dùng, chính sách quản trị và Resource Server đích.

```mermaid
flowchart TD
    A[Client xin orders.read cho Orders API] --> B[Authorization Server]
    B --> C{Client được phép xin scope này?}
    C -->|Không| X[Từ chối hoặc giới hạn scope]
    C -->|Có| D{Grant và resource owner/policy hợp lệ?}
    D -->|Không| X
    D -->|Có| E[AS chấp thuận scope và audience]
    E --> F[Phát hành opaque access token]
    F --> G[Lưu metadata scope, aud, hạn, trạng thái]
    G --> H[RS tra cứu qua introspection]
```

**Client yêu cầu scope không đồng nghĩa AS sẽ cấp scope đó**. AS có thể từ chối hoặc cấp tập scope hẹp hơn, tùy giao thức và chính sách. Client phải biết nó thực sự nhận quyền gì từ token response và hành vi API, thay vì suy ra từ tham số `scope` ban đầu.

### 3.1. Ví dụ request client credentials

Giả sử `reporting-worker` là một confidential client được phép đọc dữ liệu báo cáo đơn hàng qua Orders API theo chính sách dịch vụ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

Trong đó:

- `grant_type=client_credentials` yêu cầu cấp token theo danh tính client; đây **không phải** sự ủy quyền của một người dùng cuối cụ thể.
- `scope=orders.read` là tập quyền được **yêu cầu**.
- `resource=...` là **Resource Indicator** theo RFC 8707, nếu AS hỗ trợ, cho biết API đích dự kiến.
- AS phải kiểm tra client đã đăng ký, phương thức xác thực, scope và resource đích theo policy.

Ví dụ response:

```json
{
  "access_token": "opq_8Xk3...opaque-value...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

`expires_in` là thời gian hiệu lực được báo bằng **số giây** trong token response. Một scope read **không biến client credentials thành quyền của người dùng cuối**. Khi xử lý token machine-to-machine, Resource Server phải đánh giá quyền của chính **client/service principal** và giới hạn dữ liệu tương ứng.

### 3.2. Authorization Code + PKCE và quyền đọc thay mặt người dùng

Với ứng dụng có người dùng, client có thể yêu cầu `orders.read` trong luồng Authorization Code + PKCE:

```text
Client yêu cầu:     orders.read
AS kiểm tra:        đăng nhập + consent khi cần + quyền quản trị + client policy
AS chấp thuận:      orders.read hoặc tập nhỏ hơn theo chính sách
Client nhận token:  opaque access token cho Orders API
RS kiểm tra:        token active + aud + scope + user/tenant/order policy
```

**Consent không thay thế quyền đối tượng**. Người dùng có thể đồng ý để client yêu cầu `orders.read`, nhưng sự đồng ý đó không cho phép client đọc đơn của người khác nếu tài nguyên không thuộc phạm vi của người dùng.

### 3.3. Scope đã yêu cầu khác scope được cấp

Trong OAuth 2.0, nếu AS cấp scope khác với scope client đã yêu cầu, token response phải thông báo giá trị scope theo quy tắc RFC 6749. Trong trường hợp scope đã cấp giống yêu cầu, trường `scope` của token response có thể được lược bỏ theo giao thức.

Ở Resource Server, **đừng tin dữ liệu scope mà client tự gửi lại**. Chỉ sử dụng scope từ metadata token được AS xác minh, ví dụ introspection.

## 4. Read scope được biểu diễn thế nào trong opaque token?

Một opaque access token có thể trông như:

```text
opq_Eq72Wk...unstructured-token-value...
```

Resource Server **không đọc scope bằng cách parse chuỗi token**. Authorization Server có thể lưu metadata nội bộ:

```text
token_hash   = ...
client_id    = reporting-worker
subject      = client/reporting-worker
audience     = https://api.orders.example
scopes       = [orders.read]
expires_at   = ...
state        = active
```

Đây là mô hình dữ liệu minh họa; OAuth không quy định schema lưu token nội bộ.

Nếu dùng OAuth 2.0 Token Introspection (**RFC 7662**), RS nhận kết quả:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_Eq72Wk...unstructured-token-value...&token_type_hint=access_token
```

Phản hồi minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-worker",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

Các điều cần hiểu:

1. `active` là **trường bắt buộc** trong phản hồi introspection thành công.
2. `scope`, `aud`, `exp`, `client_id` và các metadata khác **không bắt buộc trong mọi phản hồi** theo RFC 7662.
3. API cần `orders.read` phải có metadata `scope` phù hợp hoặc một bảo đảm tin cậy tương đương. Nếu thiếu, **không được tự giả định token có read scope**.
4. `active: true` chỉ nói token đang hoạt động theo AS; RS còn phải kiểm tra audience, scope, hạn và quyền tài nguyên.
5. RS phải **xác thực với AS** hoặc đáp ứng điều kiện gọi introspection do AS quy định; không dùng kết quả từ một endpoint tùy ý.

### 4.1. `scope` thường là chuỗi phân cách bằng dấu cách

Một token có thể chứa nhiều scope:

```json
{
  "active": true,
  "scope": "orders.read orders.export profile.read",
  "aud": "https://api.orders.example"
}
```

Chuỗi `scope` cần được phân tích theo **danh sách phần tử tách bằng dấu cách** theo quy ước OAuth, không phải một chuỗi văn bản để tìm substring. Token có nhiều scope vẫn phải có audience phù hợp và policy rõ ràng với từng thao tác.

**Không nên mặc định `profile.read` trong ví dụ có ý nghĩa gì tại Orders API**. Một metadata token có nhiều scope chỉ cho biết những chuỗi scope được AS cấp; RS phải hiểu phạm vi theo hợp đồng của chính mình.

## 5. Kiểm tra read scope tại Resource Server

Giả sử Orders API công bố:

| Endpoint | Scope cần thiết | Kiểm tra ngoài scope |
| --- | --- | --- |
| `GET /orders/{id}` | `orders.read` | Đúng tenant và được phép đọc đơn hàng |
| `GET /orders` | `orders.read` | Lọc tập kết quả theo quyền chủ thể |
| `GET /orders/{id}/items` | `orders.read` hoặc scope chuyên biệt theo policy | Quyền xem chi tiết đơn |
| `POST /orders/export` | `orders.export` | Quyền export, giới hạn số lượng, audit |
| `PATCH /orders/{id}` | `orders.write` | Quyền sửa và trạng thái đơn |
| `DELETE /orders/{id}` | `orders.delete` | Quyền xóa/hủy riêng biệt |

Bảng trên là **ví dụ policy**. API khác có thể yêu cầu `orders.read` **và** `orders.attachments.read` cho tệp đính kèm nhạy cảm. Không suy ra quyền từ phương thức HTTP mà bỏ hợp đồng endpoint.

### 5.1. Pipeline xử lý opaque token với read scope

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Orders Database / Policy
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>AS: POST /introspect (RS xác thực)
    AS-->>RS: active, aud, scope, client_id/sub, exp
    RS->>RS: active === true?
    RS->>RS: audience == Orders API?
    RS->>RS: scope chứa đúng orders.read?
    alt Thiếu token/audience/scope hoặc token inactive
        RS-->>C: 401 / 403 phù hợp
    else Đủ điều kiện token
        RS->>DB: Kiểm tra tenant, owner, chia sẻ, field policy
        alt Có quyền dữ liệu
            DB-->>RS: Dữ liệu được phép
            RS-->>C: 200 OK
        else Không có quyền
            RS-->>C: 403 / 404 theo policy
        end
    end
```

Thứ tự thực tế có thể tối ưu, nhưng **không bỏ bất kỳ điều kiện bắt buộc nào** và không trả dữ liệu trước khi quyền đối tượng được xác nhận.

### 5.2. So khớp scope chính xác: không dùng substring

**Sai**:

```javascript
// Sai: "orders.read.private" cũng chứa chuỗi "orders.read".
const allowed = metadata.scope.includes("orders.read");
```

**Đúng về nguyên tắc**:

```javascript
// Chỉ minh họa khi metadata.scope đã được xác thực và kiểm tra kiểu.
const scopes = new Set(metadata.scope.split(" ").filter(Boolean));
const allowed = scopes.has("orders.read");
```

Trong code production, parser cần kiểm tra **kiểu dữ liệu**, giới hạn kích thước, ký tự/định dạng theo hợp đồng và xử lý dữ liệu bất thường. Không ép `null` hoặc mảng không đúng schema thành chuỗi rồi cho phép. Những scope như `orders.read.private`, `billing.read` và `orders.readonly` **không tự tương đương** `orders.read`.

### 5.3. AND và OR giữa nhiều scope

Ví dụ một endpoint đọc báo cáo tài chính hợp nhất có thể đòi **cả**:

```text
orders.read
billing.read
```

Policy có thể là:

```text
requiredScopes = ["orders.read", "billing.read"]
allowOperationScope = requiredScopes.every(scope => grantedScopes.has(scope))
```

Một endpoint khác có thể chấp nhận **một trong hai** scope, chẳng hạn `orders.read` **hoặc** `orders.admin`, nếu tổ chức định nghĩa `orders.admin` có thể đọc. Hợp đồng cần ghi rõ:

- **AND**: phải có tất cả scope.
- **OR**: ít nhất một scope trong tập được cho phép.
- **Kế thừa quyền**: chỉ áp dụng nếu được định nghĩa tường minh, không dựa vào tiền tố tên scope.

Không được áp dụng OR khi policy thực tế yêu cầu AND.

## 6. Read không đồng nghĩa tất cả thao tác HTTP GET đều an toàn

HTTP định nghĩa GET là phương thức **an toàn theo ngữ nghĩa giao thức** (không yêu cầu thay đổi trạng thái do người dùng mong muốn), nhưng thực tế có hệ thống triển khai sai hoặc có hành vi phụ gây tác động.

Ví dụ thiết kế không tốt:

```http
GET /orders/ord-123/cancel HTTP/1.1
Host: api.orders.example
```

Nếu endpoint này thực sự hủy đơn, việc cho phép chỉ vì **HTTP GET + scope `orders.read`** là lỗi phân quyền nghiêm trọng. Cần sửa thiết kế phương thức HTTP và yêu cầu scope tương ứng như `orders.cancel` hoặc `orders.write`.

Ngược lại, một thao tác chỉ đọc về mặt nghiệp vụ có thể dùng **POST** để gửi bộ lọc phức tạp. Ví dụ:

```http
POST /orders/search HTTP/1.1
Host: api.orders.example
Content-Type: application/json

{"filters":{"status":"OPEN"},"limit":50}
```

Nếu request này chỉ truy vấn dữ liệu và không gây side effect nghiệp vụ, API **có thể** định nghĩa nó sử dụng `orders.read` dù HTTP method là POST. Quyết định phải đến từ **ý nghĩa thực tế của endpoint và chính sách**, không phải quy tắc cứng rằng GET = read, POST = write.

### 6.1. Read, list, search, export có cần các scope khác nhau?

Không có đáp án chung. Cần cân nhắc **khối lượng dữ liệu, độ nhạy cảm và khả năng exfiltration**:

| Tác vụ | Có thể dùng chung `orders.read`? | Khi nào nên tách? |
| --- | --- | --- |
| Xem một đơn hàng | Thường phù hợp | Khi có dữ liệu đặc biệt nhạy cảm |
| Xem danh sách đơn hàng | Có thể, nếu lọc theo quyền | Nếu danh sách mở rộng phạm vi dữ liệu hơn xem từng bản ghi |
| Tìm kiếm theo bộ lọc | Có thể | Nếu hỗ trợ tìm kiếm xuyên tenant hoặc trường đặc quyền |
| Xuất toàn bộ đơn hàng | Nên cân nhắc scope riêng | Quy mô lớn, lưu tệp, dễ chuyển dữ liệu ra ngoài |
| Tải tệp đính kèm | Có thể cần scope bổ sung | Tệp chứa dữ liệu cá nhân, chứng từ hoặc bí mật |
| Xem dữ liệu đã ẩn danh | Có thể thiết kế scope riêng | Khác nguồn dữ liệu và chính sách sử dụng |
| Xem audit log | Thường nên riêng | Audit có dữ liệu nhạy cảm về người dùng/hệ thống |

**Read vẫn có thể gây thiệt hại lớn** vì rò rỉ thông tin. Đừng coi quyền chỉ đọc là quyền ít nhạy cảm đến mức không cần giới hạn số bản ghi, audit hoặc kiểm soát truy cập.

## 7. Quyền đối tượng, tenant và field-level authorization

Khi token đã active và có `orders.read`, RS vẫn phải đánh giá:

- **Ai** đang yêu cầu? User, client/service hay một chủ thể được ủy nhiệm.
- **Đọc đối tượng nào**? `ord-123`, tập đơn hàng trong một tenant, báo cáo tổng hợp?
- **Trong ngữ cảnh nào**? Tenant hiện tại, vai trò, quan hệ sở hữu, dự án, thời điểm, mục đích?
- **Được xem trường dữ liệu nào**? Địa chỉ, số điện thoại, giá mua, dữ liệu thanh toán có thể cần quyền khác nhau.

### 7.1. Ví dụ quyền trên từng đơn hàng

Metadata token:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Đơn hàng:

```json
{
  "id": "ord-123",
  "tenantId": "tenant-A",
  "ownerId": "user-42",
  "status": "OPEN",
  "total": 125000
}
```

Một quyết định phân quyền tham khảo:

```text
canReadOrder(principal, order) =
    tokenIsValidForOrdersAudience(principal)
    AND principal.scopes containsExactly "orders.read"
    AND principal.hasAccessToTenant(order.tenantId)
    AND (
        order.ownerId == principal.subject
        OR sharingPolicy.grantsRead(principal.subject, order.id)
        OR approvedSupportPolicy.grantsRead(principal, order)
    )
```

Nếu `ord-999` thuộc tenant B, `user-42` ở tenant A không được xem chỉ vì token có `orders.read`. Đây là cách phòng tránh **Broken Object Level Authorization (BOLA)** và truy cập chéo tenant.

### 7.2. Quyền đọc danh sách phải lọc theo dữ liệu được phép

Sai lầm phổ biến:

```text
if token.scopes has "orders.read":
    return database.getAllOrders()  // SAI
```

Đúng về nguyên tắc:

```text
if token.scopes lacks "orders.read":
    deny

authorizedTenantIds = policy.allowedTenants(principal)
orders = database.queryOrdersVisibleTo(principal, authorizedTenantIds, filters)
return fieldsAllowedFor(principal, orders)
```

Cần kiểm tra phân trang, sorting, filter và aggregate vì chúng vẫn có thể tiết lộ sự tồn tại hoặc thông tin của những bản ghi nằm ngoài quyền đọc.

### 7.3. Scope đọc có thể cần giới hạn tới từng trường

Một endpoint trả dữ liệu khách hàng có thể cho phép đọc tên và trạng thái đơn hàng nhưng không cho đọc số định danh cá nhân hoặc dữ liệu thanh toán.

Ví dụ policy:

| Trường thông tin | `orders.read` | Quyền bổ sung |
| --- | --- | --- |
| Mã đơn, trạng thái, tổng tiền | Theo quyền trên đơn hàng | Không nhất thiết |
| Số điện thoại khách hàng | Theo chính sách bảo vệ dữ liệu | Có thể cần scope/policy riêng |
| Thông tin thanh toán nhạy cảm | Không mặc định | Scope chuyên biệt và kiểm soát bổ sung |
| Audit trail của nhân viên | Không mặc định | Quyền audit riêng |

**Scope dạng read chỉ nên cấp nhóm dữ liệu được xác định rõ**, không mở toàn bộ trường dữ liệu trong database.

## 8. Scope read và nguyên tắc least privilege

**Least privilege** là cấp cho client token với đúng những quyền cần dùng, trong đúng thời hạn và đúng Resource Server.

Giả sử một dashboard chỉ cần hiển thị trạng thái đơn hàng. Một thiết kế tốt hơn là cấp:

```text
aud   = https://api.orders.example
scope = orders.read
ttl   = 5 phút  (giá trị ví dụ)
```

Thay vì cấp:

```text
aud   = mọi API
scope = orders.read orders.write orders.delete billing.read admin
ttl   = rất dài
```

Scope đọc có thể được tinh chỉnh theo các tiêu chí:

1. **Theo resource:** `orders.read`, `invoices.read`, `profile.read`.
2. **Theo mức độ dữ liệu:** `orders.summary.read` và `orders.details.read` nếu nghiệp vụ cần.
3. **Theo thao tác đặc biệt:** `orders.export`, `orders.attachments.read`.
4. **Theo chủ thể/tenant:** không chỉ dựa vào tên scope; thường dùng policy hoặc ràng buộc grant và Resource Server.
5. **Theo thời hạn và loại client:** tác vụ nguy cơ cao nên có TTL và cơ chế ủy quyền phù hợp.

Không nhất thiết tạo hàng nghìn tên scope cho từng bản ghi. Scope thường mô tả **khả năng ở mức API**; quyền từng bản ghi thích hợp hơn ở **RBAC/ABAC/ReBAC hoặc ACL**.

### 8.1. Phạm vi quyền trong refresh token

Một client có refresh token có thể xin access token mới. Authorization Server không được **mở rộng scope hoặc audience ngoài grant và chính sách đã cấp** chỉ vì client sửa tham số khi refresh.

Ví dụ một token/grant chỉ có `orders.read` không được tự nâng thành `orders.delete`. Nếu muốn thêm quyền, client phải đi qua quy trình cấp quyền/chấp thuận phù hợp theo AS.

### 8.2. Scope và quyền quản trị thay đổi sau khi cấp token

Quyền trên tài nguyên có thể bị thu hồi dù token vẫn `active: true`. Ví dụ người dùng đã bị loại khỏi nhóm được phép xem đơn hàng:

- **Scope** có thể vẫn là `orders.read` vì đó là phạm vi token được cấp.
- **RS** phải áp dụng chính sách thành viên/ACL hiện hành để quyết định có đọc được đơn không.
- Nếu thay đổi này phải làm token mất hiệu lực trên toàn API, AS có thể **thu hồi token/grant** theo quy trình riêng.

Không giả định **thay đổi quyền nghiệp vụ** luôn làm introspection trả `active: false`.

## 9. Caching introspection cho scope read

Với opaque token, gateway/RS có thể cache metadata introspection để giảm số lần gọi AS:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Nhưng cache làm tăng độ trễ phản ánh thu hồi và có thể giữ metadata cũ khi chính sách của AS thay đổi.

### 9.1. Không cache kết luận “được đọc mọi tài nguyên”

Có hai loại cache khác nhau:

- **Introspection cache:** trả lời token còn active không, audience/scope nào được cấp theo kết quả gần nhất.
- **Authorization/data cache:** trả lời chủ thể được xem **bản ghi hay danh sách nào**, có thể phụ thuộc quyền chia sẻ/tenant và thay đổi liên tục.

Cache introspection `orders.read` **không thay thế** kiểm tra quyền trên mỗi bản ghi. Nếu dùng authorization cache, phải có namespace theo subject/tenant/resource và invalidation tương ứng khi quyền thay đổi.

### 9.2. Giới hạn TTL theo hết hạn và thu hồi

Nếu AS trả `exp` (Unix seconds), có thể giới hạn cache:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxPositiveTtl, remaining)
```

TTL tích cực không được vượt thời gian còn lại của token; nếu AS không trả `exp`, cần TTL hữu hạn theo chính sách hoặc không cache trên endpoint nhạy cảm.

Ví dụ:

| Thời điểm | Sự kiện | Hệ quả |
| --- | --- | --- |
| 10:00:00 | RS introspect, token active có `orders.read`; cache 30 giây | Có metadata còn hạn |
| 10:00:01 | AS thu hồi token | Trạng thái có thẩm quyền thay đổi |
| 10:00:15 | Request đọc lại đơn | RS có thể dùng cache active cũ |
| 10:00:30 | Cache hết hạn | RS introspect lại, nhận inactive và từ chối |

Một yêu cầu thu hồi phải có hiệu lực trong **5 giây** không thể chỉ dựa vào TTL **30 giây** mà thiếu invalidation. Cần lựa chọn TTL theo mục tiêu bảo mật, khả năng AS và cơ chế cập nhật nhiều replica.

### 9.3. Cache key và ngữ cảnh audience

Một thiết kế tham khảo:

```text
cacheKey = HMAC(cacheSecret, rawAccessToken)
         + trustedIssuerId
         + introspectionCallerOrAudienceContext
```

Cache key không nên chứa raw Bearer token có thể bị log vô tình. Nếu AS giới hạn thông tin introspection theo caller hoặc Resource Server, phải đưa ngữ cảnh phù hợp vào cache, và **kiểm tra audience/scope cho từng request** dù dùng lại metadata.

### 9.4. Không mở quyền khi AS lỗi

Nếu introspection timeout, RS có thể dùng cache **còn hạn, đúng ngữ cảnh và được chính sách cho phép**. Nếu không có bằng chứng còn hạn, phải **fail closed**. Một token đã bị thu hồi có thể còn read scope trong cache cũ; điều này phải được tính vào mục tiêu độ trễ thu hồi và cần invalidation khi cần.

## 10. Trả lỗi đúng khi thiếu read scope

Resource Server phải phân biệt lỗi token với lỗi thiếu quyền:

| Tình huống | Phản hồi phù hợp thường gặp |
| --- | --- |
| Route bảo vệ không có access token | `401 Unauthorized`, Bearer challenge |
| Opaque token không tồn tại/đã bị thu hồi/hết hạn | `401` với `invalid_token` khi phù hợp |
| Token active nhưng audience sai | `401` khi token không hợp lệ cho RS hiện tại |
| Token active, đúng audience nhưng thiếu `orders.read` | `403 Forbidden`, `insufficient_scope` khi phù hợp |
| Token đủ scope nhưng chủ thể không có quyền trên đơn hàng | `403` hoặc `404` theo policy che giấu tài nguyên |
| AS introspection không khả dụng, không có cache hợp lệ | Không cấp quyền; có thể trả `503 Service Unavailable` |

Ví dụ theo **RFC 6750** khi thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Khi token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Không tiết lộ** thông tin chi tiết về bản ghi không thuộc quyền qua lỗi. Thông báo `insufficient_scope` có thể giúp client biết quyền nào cần xin, nhưng API vẫn phải cân nhắc mức độ công khai của policy.

## 11. Pseudocode kiểm tra `orders.read` với opaque token

Đây là mô hình xử lý, không phải thư viện OAuth hoàn chỉnh:

```text
function handleReadOrder(request):
    route = trustedRoutePolicy("GET", "/orders/{id}")
    if route missing:
        return DENY

    token = parseOneBearerToken(request.Authorization)
    if token missing or malformed:
        return 401 with Bearer challenge

    introspection = introspectOrUseUnexpiredTrustedCache(
        token,
        expectedIssuer = CONFIGURED_AUTHORIZATION_SERVER,
        resourceContext = ORDERS_API
    )

    if introspection unavailable:
        return 503  // Không cho request đi tiếp khi không xác minh được

    if introspection.active is not exactly boolean true:
        return 401

    if !audienceConfirmedExactly(
        introspection.aud,
        "https://api.orders.example"
    ):
        return 401

    if !tokenTimeAndSenderConstraintsValid(introspection, request):
        return 401

    granted = parseSpaceDelimitedScopesStrictly(introspection.scope)
    if granted missing or "orders.read" not in granted:
        return 403 with Bearer insufficient_scope

    principal = buildVerifiedPrincipalFromTrustedMetadata(introspection)
    tenant = resolveAuthorizedTenant(principal, request)
    if tenant not authorized:
        return 403 or 404 under policy

    order = ordersRepository.findByIdAndTenant(request.orderId, tenant)
    if order absent:
        return 404

    if !policy.canReadOrder(principal, order):
        return 403 or 404 under policy

    return 200 with only allowed fields
```

Các điểm bắt buộc khi hiện thực hóa:

- **Không parse opaque token** để tự tạo scopes hoặc subject.
- **Introspection phải được bảo vệ** bằng TLS và xác thực RS theo hợp đồng; kiểm tra phản hồi `active` đúng boolean.
- **Metadata `scope` là tùy chọn theo RFC 7662**, nhưng API yêu cầu scope thì phải có căn cứ xác minh tương ứng.
- **Audience phải khớp** Resources Server; không suy từ prefix URL hoặc chỉ tin issuer.
- **Scope cần so khớp chính xác**, không dùng substring.
- **Phải phân quyền bản ghi** sau khi xác minh token; list/search/export cũng cần kiểm tra.
- **Không lấy subject/tenant từ header tự khai**, và không tự cho qua khi AS lỗi.
- Nếu gateway xác minh token thay backend, backend chỉ được tin metadata từ gateway đã xác thực và có policy chống gọi thẳng bỏ qua gateway.

## 12. Những lỗi phổ biến khi dùng read scope

### 12.1. Nhìn thấy chữ `read` ở scope là cho phép

Sai:

```text
if "read" in introspection.scope:
    allow
```

Scope `billing.read` hoặc `orders.read.private` không nhất thiết cấp `orders.read`. Cần parse từng scope thành phần tử riêng và kiểm tra tên chính xác.

### 12.2. Coi `orders.write` mặc nhiên bao hàm `orders.read`

Tên scope không tạo ra quan hệ thứ bậc. Nếu hệ thống muốn quản trị viên có cả quyền đọc và ghi, AS có thể cấp **cả hai scope**, hoặc Resource Server có chính sách kế thừa **được định nghĩa và kiểm thử rõ ràng**. Không đoán từ tên.

### 12.3. Chỉ nhìn HTTP method

Không phải mọi GET đều thực sự chỉ đọc; không phải mọi POST đều sửa dữ liệu. Endpoint `POST /orders/search` có thể chỉ dùng để truy vấn. Chính sách phải dựa trên **ngữ nghĩa thực tế của endpoint**.

### 12.4. Cho phép đọc mọi bản ghi vì token có read scope

Đây là lỗ hổng BOLA/IDOR. Token scope không thay thế owner, tenant, ACL và chính sách chia sẻ.

### 12.5. Dùng cùng một read scope trên mọi API

Nếu nhiều Resource Server cùng hiểu `read` mà không kiểm tra audience, token có thể bị **replay chéo API**. Nên có namespace scope hoặc hợp đồng audience chặt chẽ.

### 12.6. Coi `active: true` là đủ

Token có thể sai audience hoặc thiếu scope. Trong introspection, `active` chỉ cho biết trạng thái token theo AS; RS còn phải đánh giá quyền thao tác và dữ liệu.

### 12.7. Cache kết quả read scope quá lâu

Token bị thu hồi có thể tiếp tục được chấp nhận. TTL phải hữu hạn, không vượt `exp` và đáp ứng SLA thu hồi theo thiết kế.

### 12.8. Cấp read scope cho export nhạy cảm không giới hạn

Một endpoint xuất hàng triệu bản ghi có thể là **quyền đọc** về mặt kỹ thuật nhưng có rủi ro rò rỉ rất cao. Cân nhắc scope export riêng, giới hạn khối lượng và audit.

### 12.9. Trộn OAuth scope với role nghiệp vụ

Scope `orders.read` không tự đồng nghĩa role `admin`. Nếu cần cho phép theo vai trò, backend phải xác minh role/relationship/attribute từ nguồn chính sách tin cậy.

### 12.10. Tin `scope` từ client header

`X-Scopes: orders.read` hoặc tham số request `scope=orders.read` không chứng minh access token có quyền đó. Chỉ tin scope đã cấp qua AS hoặc kết quả xác minh đáng tin.

## 13. Bộ kiểm thử cho scope dạng read

| Test case | Kết quả mong đợi |
| --- | --- |
| Token active, audience Orders, có `orders.read`, chủ thể có quyền đơn hàng | Cho phép đúng trường dữ liệu |
| Token active, đúng audience, **không có `orders.read`** | 403 thiếu scope |
| Token active có `orders.read.private` nhưng không có `orders.read` | Không coi là đủ scope |
| Token active có `billing.read`, gọi Orders API | Từ chối |
| Token active có `orders.write` nhưng không có `orders.read` | Không tự coi write bao hàm read |
| Token active có `orders.read` nhưng audience Billing | Từ chối vì audience |
| Token `active: false` dù có `orders.read` | Từ chối |
| Introspection HTTP 200 nhưng thiếu `active` | Không cấp quyền |
| Introspection active nhưng thiếu `scope`, API đòi `orders.read` | Không cấp quyền nếu không có bằng chứng tương đương |
| `scope` sai kiểu JSON hoặc chứa dữ liệu bất thường | Từ chối an toàn |
| GET xem đơn hàng của user khác/tenant khác | Từ chối vì quyền đối tượng |
| GET danh sách với một số đơn không thuộc quyền | Chỉ trả các đơn được phép |
| Export khối lượng lớn chỉ có `orders.read`, endpoint đòi `orders.export` | 403 |
| POST search là thao tác đọc được API định nghĩa với `orders.read` | Có thể cho phép sau khi thỏa policy |
| GET route thực sự gây thay đổi trạng thái | Không được cho phép chỉ vì là GET |
| Token được cấp scope hẹp hơn request ban đầu | Client/RS dùng scope thực sự được cấp |
| Client refresh cố nâng `orders.read` thành `orders.delete` trái grant | AS từ chối mở rộng quyền |
| Token bị thu hồi; RS có cache cũ | Đo trễ thu hồi và xác minh theo TTL/invalidation |
| AS timeout, không có cache còn hạn | Không cấp quyền |
| AS timeout, có cache còn hạn đúng ngữ cảnh | Chỉ dùng nếu policy cho phép, vẫn kiểm tra quyền dữ liệu |
| Token đúng read scope nhưng quyền chia sẻ đã bị gỡ | Backend từ chối dữ liệu |
| Gateway chèn scope nội bộ nhưng client tự giả mạo header | Header giả bị xóa/chặn; backend xác thực gateway |
| Token có `orders.read` được gửi trực tiếp tới Billing API | Billing kiểm tra audience và từ chối nếu không dành cho mình |
| Truy vấn nhiều tenant, tài nguyên trùng ID | Không được lộ dữ liệu tenant khác |
| Token sender-constrained thiếu bằng chứng mTLS/DPoP hợp lệ | Từ chối dù có read scope |

Các phép kiểm thử cần chạy **trên endpoint thực**, gồm list/search/export, bản ghi nhạy cảm, nhiều tenant, token bị thu hồi và tình huống AS lỗi. Nên giám sát tỷ lệ `insufficient_scope`, audience mismatch, thời gian introspection, cache hit/miss, các lỗi truy cập tài nguyên và độ trễ thu hồi.

## 14. Checklist thiết kế scope read an toàn

1. **Định nghĩa ý nghĩa scope rõ ràng:** `orders.read` bao gồm những endpoint, loại dữ liệu, giới hạn nào? Có cho search/list/export không?
2. **Phân tách read với write/delete/export:** không tự suy luận quyền kế thừa từ tên scope.
3. **Cấp quyền tối thiểu tại AS:** chỉ client/grant/resource owner hợp lệ mới được xin read scope tương ứng.
4. **Ràng buộc audience:** token có read scope phải dành cho đúng Resource Server; ưu tiên resource indicator và registry đáng tin khi hệ thống hỗ trợ.
5. **Xác minh opaque token qua nguồn tin cậy:** introspection/lookup, `active` đúng boolean, scope/audience theo hợp đồng.
6. **Parse scope nghiêm ngặt:** tách theo danh sách OAuth, so khớp chính xác và xử lý kiểu dữ liệu bất thường bằng cách từ chối.
7. **Kiểm tra quyền dữ liệu:** owner, tenant, ACL/RBAC/ABAC/ReBAC, giới hạn danh sách và field-level authorization.
8. **Bảo vệ dữ liệu chỉ đọc:** chống export hàng loạt, hạn chế khối lượng, rate limit và audit dữ liệu nhạy cảm.
9. **Cấu hình thời hạn và thu hồi:** TTL introspection có giới hạn, không vượt `exp`, cơ chế invalidation khi cần.
10. **Fail closed:** AS/permission store lỗi không tự cho phép, cache quá hạn không được dùng để mở quyền.
11. **Chặn đường bypass gateway:** metadata nội bộ phải có nguồn gốc được xác thực, không tin header client tự khai.
12. **Kiểm thử đúng nghĩa endpoint:** không giả định GET = read và POST = write; xác minh hành vi nghiệp vụ.
13. **Giám sát và không lộ token:** metrics, audit an toàn; không log Bearer secret, refresh token hay credential introspection.

**Kết luận:** Scope dạng read là cách diễn đạt **quyền yêu cầu thao tác đọc trong một phạm vi API được định nghĩa**. Nó **không phải quyền đọc mọi dữ liệu** và **không phải một quyền toàn cục do OAuth 2.0 chuẩn hóa sẵn**. Trong hệ thống opaque access token, Resource Server phải nhận scope đã được cấp từ **Authorization Server qua introspection hoặc nguồn tin cậy tương đương**, kiểm tra **`active`, audience, thời hạn, read scope chính xác và quyền trên tài nguyên**, đồng thời giới hạn cache và xử lý sự cố theo nguyên tắc **không cấp quyền khi thiếu bằng chứng**.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** định nghĩa scope, yêu cầu và phản hồi cấp token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** chuyển Bearer token, `invalid_token` và `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** trạng thái `active` và metadata `scope`, `aud`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi access/refresh token và vòng đời token.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** giới hạn token theo Resource Server dự định nhận.
- **RFC 7519 — JSON Web Token (JWT):** định dạng và claims để so sánh opaque với JWT.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token profile JWT và cách truyền scope trong claims.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** ràng buộc người trình token bằng khóa.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các khuyến nghị bảo mật OAuth 2.0.
