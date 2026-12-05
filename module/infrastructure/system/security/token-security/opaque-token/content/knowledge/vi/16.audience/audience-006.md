# Nhiều audience trong OAuth 2.0 và opaque access token

Một ứng dụng có thể cần gọi **nhiều Resource Server** trong cùng một phiên làm việc. Chẳng hạn, dashboard bán hàng đọc đơn hàng tại **Orders API** và kiểm tra tồn kho tại **Inventory API**. Vấn đề thiết kế xuất hiện ngay sau đó: nên phát hành **một access token có nhiều audience**, hay **một token riêng cho từng API**?

Trong OAuth 2.0, **audience** mô tả bên nhận mà access token được dự định sử dụng. Một access token có **nhiều audience** nghĩa là Authorization Server (AS) đã chủ đích cho phép token được trình tới **nhiều Resource Server xác định**. Điều này khác hoàn toàn việc “token hợp lệ ở tất cả API” hoặc “token có toàn bộ quyền trên những API đó”.

Với **opaque access token**, audience không được suy luận từ chuỗi token. Resource Server phải lấy thông tin từ **Token Introspection (RFC 7662)** hoặc một nguồn trạng thái có thẩm quyền tương đương, rồi kiểm tra **audience của chính mình**, **scope**, **thời hạn**, **trạng thái thu hồi** và **quyền trên tài nguyên**.

Bài học trong chương **Audience** giải thích cơ chế nhiều audience, ưu/nhược điểm, luồng cấp quyền, cách Resource Server xác minh, lựa chọn kiến trúc với gateway, caching, thu hồi và các tình huống bảo mật cần kiểm thử.

## 1. Khái niệm nhiều audience

Giả sử có ba API được bảo vệ:

| Resource Server | Định danh audience được đăng ký | Scope ví dụ |
| --- | --- | --- |
| Orders API | `https://api.orders.example` | `orders.read`, `orders.write` |
| Inventory API | `https://api.inventory.example` | `inventory.read`, `inventory.adjust` |
| Billing API | `https://api.billing.example` | `billing.read`, `billing.refund` |

Một access token đơn audience có thể được cấp cho:

```text
audience = https://api.orders.example
scope    = orders.read
```

Một token đa audience có thể được AS chủ đích cấp như sau:

```text
audiences = [
  https://api.orders.example,
  https://api.inventory.example
]
scopes = [
  orders.read,
  inventory.read
]
```

Với token thứ hai:

- **Orders API** có thể tiếp nhận token ở bước audience vì nó là một trong các audience được cấp.
- **Inventory API** cũng có thể tiếp nhận token ở bước audience.
- **Billing API** phải từ chối vì audience của Billing **không có trong danh sách**.
- Orders và Inventory **vẫn phải** kiểm tra scope của **chính endpoint đang được gọi**, token còn hiệu lực và quyền dữ liệu.

Đó là ý nghĩa thực tế của **nhiều audience**: tập Resource Server dự kiến nhận token được **liệt kê rõ ràng**, không có quyền tổng quát hay phép so khớp mơ hồ.

### 1.1. Phân biệt nhiều audience với các khái niệm dễ nhầm

| Khái niệm | Định nghĩa | Điều **không** thể suy ra |
| --- | --- | --- |
| **Nhiều audience** | Một token có nhiều Resource Server đích đã được AS chấp thuận | Token có mọi scope ở từng RS |
| **Nhiều scope** | Một token có nhiều quyền thao tác được cấp | Token dùng được ở nhiều RS |
| **Nhiều client** | Nhiều ứng dụng có thể tham gia hệ thống | Một token tự được chia sẻ hợp lệ giữa các client |
| **Nhiều người dùng/tenant** | Tài nguyên thuộc nhiều chủ thể hoặc tổ chức | Một token đa audience cho phép truy cập chéo người dùng/tenant |
| **Một API gateway** | Một cổng HTTP đứng trước nhiều backend | Gateway luôn là audience duy nhất hoặc token mặc nhiên có nhiều audience |
| **Một issuer** | Các API cùng tin một Authorization Server | Mọi token do AS phát hành đều hợp lệ tại mọi API |

Đặc biệt, **issuer không đồng nghĩa audience**. Một token do `https://auth.example` phát hành có thể chỉ dành cho Orders API, dù Billing API cũng tin chính Authorization Server đó.

### 1.2. Audience là định danh logic, không bắt buộc bằng URL request

Trong kiến trúc có gateway:

```text
Client -> https://api.example/v1/orders/123
           -> orders-service.internal

Client -> https://api.example/v1/inventory/sku-88
           -> inventory-service.internal
```

AS và các RS có thể thống nhất audience logic:

```text
Orders audience:    https://api.orders.example
Inventory audience: https://api.inventory.example
```

Hai URI này có thể khác URL gateway và hostname nội bộ. Audience phải lấy từ **cấu hình tin cậy/registry**, không lấy bằng cách tùy ý cắt chuỗi đường dẫn hay hostname client gửi.

## 2. Vì sao một client cần gọi nhiều audience?

Một dashboard bán hàng thường thực hiện công việc kết hợp:

1. Đọc đơn `ord-123` từ Orders API.
2. Kiểm tra hàng hóa có sẵn từ Inventory API.
3. Hiển thị một màn hình tổng hợp cho người dùng.

Có hai mô hình cấp token điển hình.

### 2.1. Mô hình A — Một token riêng cho mỗi Resource Server

```mermaid
flowchart LR
    C[Sales Dashboard] --> T1["Token Orders<br/>aud=Orders<br/>orders.read"]
    C --> T2["Token Inventory<br/>aud=Inventory<br/>inventory.read"]
    T1 --> O[Orders API]
    T2 --> I[Inventory API]
    O -.->|Introspection| AS[Authorization Server]
    I -.->|Introspection| AS
```

**Ưu điểm:** mỗi token có phạm vi đích rõ; nếu token Orders bị lộ, không thể trình token đó tại Inventory theo thiết kế audience. Thu hồi token Orders cũng không nhất thiết làm token Inventory mất hiệu lực nếu chúng được quản lý độc lập.

**Đánh đổi:** client và AS phải quản lý nhiều token và các luồng làm mới/thu hồi liên quan; ứng dụng cần bảo đảm luôn chọn đúng token cho từng API.

### 2.2. Mô hình B — Một token được cấp cho nhiều Resource Server

```mermaid
flowchart LR
    C[Sales Dashboard] --> T["Một opaque access token<br/>aud=[Orders, Inventory]<br/>scopes=[orders.read, inventory.read]"]
    T --> O[Orders API]
    T --> I[Inventory API]
    O -.->|Introspection| AS[Authorization Server]
    I -.->|Introspection| AS
```

**Ưu điểm:** client có thể dùng một credential khi truy cập nhóm API được chủ đích cấp quyền; có thể giảm số thao tác quản lý token ở client.

**Đánh đổi bảo mật:** token bị lộ có thể được thử tại **cả hai Resource Server**. Mọi audience trong token cùng chia sẻ vòng đời của chính token, trừ khi AS có cơ chế chính sách bổ sung được thiết kế rõ. Đánh giá và thu hồi độc lập theo từng API có thể khó hơn.

Không có quy tắc rằng đa audience luôn sai; nhưng **càng nhiều audience, phạm vi có thể sử dụng credential càng lớn**. Lựa chọn phải dựa trên độ nhạy cảm của dữ liệu, phân tách quyền, kiến trúc và yêu cầu thu hồi.

## 3. Authorization Server cấp token đa audience thế nào?

Trong OAuth 2.0, **Authorization Server** chịu trách nhiệm quyết định các Resource Server mà token được dự định sử dụng. Client **không có quyền tự thêm audience** chỉ bằng cách gửi một danh sách.

**RFC 8707 — Resource Indicators for OAuth 2.0** định nghĩa tham số `resource` để chỉ định tài nguyên đích trong các yêu cầu cấp quyền/token, khi AS hỗ trợ.

### 3.1. Ví dụ yêu cầu nhiều resource

Trong luồng `client_credentials`, request có thể chỉ định nhiều resource bằng cách lặp lại tham số `resource` theo RFC 8707:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=orders.read%20inventory.read&resource=https%3A%2F%2Fapi.orders.example&resource=https%3A%2F%2Fapi.inventory.example
```

Điểm cần hiểu:

- `resource` là **yêu cầu của client**, không phải bằng chứng client được cấp quyền.
- Client đang yêu cầu hai tài nguyên đích và hai scope trong ví dụ.
- AS phải xác thực client và kiểm tra đăng ký resource, grant, scopes và chính sách của từng API.
- **Không phải mọi AS đều hỗ trợ cấp một token cho nhiều resource**. AS có thể từ chối yêu cầu đa resource hoặc yêu cầu client xin token riêng cho từng resource theo hợp đồng của sản phẩm.
- Khi AS hỗ trợ nhiều resource, nó phải xác định rõ audience thực tế đã được cấp. Không được mặc định “client xin hai API” nghĩa mọi request tiếp theo sẽ tự hợp lệ.

Nếu cần giới hạn riêng từng API, một thiết kế thường dễ kiểm soát hơn là **hai yêu cầu cấp token độc lập**, mỗi yêu cầu có một `resource` và một scope tương ứng. Ví dụ trên chỉ minh họa khả năng **nêu nhiều resource**, không phải cam kết một AS cụ thể sẽ phát hành token đa audience.

### 3.2. Quy trình xét cấp quyền

```mermaid
flowchart TD
    A["Client xin Orders + Inventory"] --> B["AS xác định client, grant và resource indicators"]
    B --> C{"Các resource đã được đăng ký?"}
    C -->|Không| X["Từ chối theo policy/giao thức"]
    C -->|Có| D{"Client và grant được phép truy cập cả hai?"}
    D -->|Không| X
    D -->|Có| E{"Scope yêu cầu hợp lệ trên từng resource?"}
    E -->|Không| X
    E -->|Có| F{"Chính sách cho phép token đa audience?"}
    F -->|Không| Y["Yêu cầu token riêng hoặc từ chối"]
    F -->|Có| G["AS chọn audience và scope thực tế được duyệt"]
    G --> H["Phát hành opaque token có metadata ràng buộc"]
```

Đây là **mô hình chính sách đề xuất**; OAuth không bắt buộc mọi AS có cùng bảng registry hay thuật toán ra quyết định.

AS nên kiểm tra ít nhất:

1. **Resource registration:** Orders và Inventory là các resource đã được AS tin cậy quản lý.
2. **Client permissions:** client có được xin token cho **từng resource** không?
3. **Grant/subject permissions:** kiểu grant, chủ thể và quyền ủy nhiệm có cho phép mỗi API không?
4. **Scope mapping:** `orders.read` tương ứng Orders, `inventory.read` tương ứng Inventory; không tự đổi scope giữa các resource.
5. **Token policy:** có chấp nhận nhiều audience trong một access token không, tối đa bao nhiêu audience và tuổi thọ token thế nào?
6. **Sensitivity:** có được kết hợp API nghiệp vụ thường với API tài chính/nhân sự nhạy cảm trong cùng một token không?
7. **Lifecycle:** khi một phần quyền bị rút lại, có thể vô hiệu hóa token và cấp lại token hẹp hơn mà không tạo lỗ hổng không?

### 3.3. Nhiều audience không đồng nghĩa phân quyền chi tiết theo từng audience

Giả sử token có:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Metadata chung này **không tự biểu diễn một bảng ánh xạ có cấu trúc** kiểu:

```text
Orders    -> orders.read
Inventory -> inventory.read
```

Đó là cách **các bên diễn giải hợp đồng scope**. Mỗi RS phải kiểm tra các scope liên quan đến API của mình; nếu có những tên scope chung như `read`, cần đặc biệt cẩn thận để không vô tình mở quyền ở cả hai nơi.

Một thiết kế rủi ro:

```text
aud   = [Orders, Billing]
scope = read
```

Nếu Orders và Billing đều hiểu `read` là quyền đọc toàn bộ tài nguyên tương ứng, một token có thể có phạm vi sử dụng rộng ngoài mong muốn. Dùng namespace scope và audience hẹp khi cần tách quyền rõ ràng.

## 4. Biểu diễn nhiều audience trong introspection response

Với **opaque token**, chuỗi token không phải nguồn claims mà RS có thể tự parse:

```text
opq_h7A3d9...random-reference...
```

RS thường dùng **OAuth 2.0 Token Introspection (RFC 7662)** để hỏi AS. Tham số `aud` trong response mô tả một định danh hoặc danh sách định danh của các dịch vụ dự kiến nhận token.

### 4.1. Request introspection

```http
POST /introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_h7A3d9...random-reference...&token_type_hint=access_token
```

`token` là tham số bắt buộc; `token_type_hint` là gợi ý tùy chọn. RS phải dùng **HTTPS/TLS**, xác thực với AS bằng cơ chế được hỗ trợ và chỉ gọi endpoint đã được cấu hình tin cậy. Không lấy URL từ token hoặc header do client cung cấp.

### 4.2. Response có mảng audience

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read",
  "exp": 1893456000
}
```

Giá trị `aud` dạng mảng là **cách biểu diễn nhiều audience** phù hợp với ý tưởng danh sách audience trong RFC 7662 và `aud` của JWT (RFC 7519). Tuy nhiên, **hợp đồng AS–RS cần xác định chính xác kiểu dữ liệu chấp nhận**.

Có thể gặp token một audience được trả bằng chuỗi:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

### 4.3. `aud` có phải trường bắt buộc không?

**Không.** Trong phản hồi introspection thành công, **`active` là trường bắt buộc**, còn `aud` và `scope` là **metadata tùy chọn theo RFC 7662**.

Điều này có nghĩa:

- `{"active": true}` có thể hợp lệ về mặt cấu trúc giao thức.
- Nhưng nếu RS cần chứng minh token được cấp cho **audience của mình**, nó **không đủ thông tin để ALLOW** chỉ từ `active: true`.
- Cần có `aud` hoặc **một ràng buộc đáng tin tương đương** đã được thiết kế với AS và caller.
- Khi thiếu bằng chứng về audience, phải **không cấp quyền**, không suy diễn token dành cho mọi API.

AS có thể **giới hạn thông tin theo caller introspection**. Một RS không có quyền xem metadata token không nên nhận toàn bộ thông tin nhạy cảm chỉ vì nó có chuỗi token.

### 4.4. Ví dụ RS xử lý mảng audience

Orders API biết từ cấu hình:

```text
expectedAudience = "https://api.orders.example"
requiredScope    = "orders.read"
```

Khi nhận response, RS thực hiện:

```text
1. Response đến từ AS tin cậy và được parse đúng.
2. active là boolean true.
3. aud chứa chính xác "https://api.orders.example".
4. scope chứa đúng phần tử "orders.read".
5. Token còn hạn và ràng buộc người trình thỏa mãn.
6. Subject/client có quyền đối với đơn hàng yêu cầu.
7. Nếu tất cả đúng: ALLOW; nếu bất kỳ điều kiện nào thiếu: DENY.
```

**Không cần toàn bộ danh sách audience khớp duy nhất Orders** nếu hợp đồng cho phép token đa audience. Nhưng Orders phải là **một audience được cấp**, và những điều kiện còn lại phải độc lập đúng.

## 5. Cách so khớp audience an toàn

Có nhiều audience khiến phần parser và policy dễ mắc lỗi hơn so với một audience.

### 5.1. Kiểm tra thành viên chính xác, không dùng substring

Giả sử:

```text
expected = "https://api.orders.example"
received = "https://api.orders.example.attacker.test"
```

**Sai**:

```javascript
const allowed = received.startsWith("https://api.orders.example");
```

Chuỗi của attacker cũng bắt đầu bằng chuỗi đó nhưng **không phải cùng Resource Server**.

Với danh sách audience, cần kiểm tra **định danh chính xác**:

```javascript
const expected = "https://api.orders.example";
const audiences = [
  "https://api.orders.example",
  "https://api.inventory.example"
];
const audienceMatch = audiences.includes(expected);
```

Mọi thao tác chuẩn hóa URI (trailing slash, port, case, scheme, path) phải theo **hợp đồng đã được công bố**. Đừng tự xóa path hoặc làm mềm phép so khớp chỉ để tránh lỗi cấu hình.

### 5.2. Kiểu dữ liệu và các giá trị bất thường

Một parser nghiêm ngặt có thể chấp nhận:

- Chuỗi audience khác rỗng.
- Mảng không rỗng gồm các chuỗi audience khác rỗng.

Nó nên từ chối khi `aud` là `null`, số, object, mảng có phần tử không phải chuỗi, hoặc cấu trúc quá lớn/bất thường, trừ khi hợp đồng tin cậy quy định cách khác.

Ví dụ response **không nên được cấp quyền**:

```json
{
  "active": true,
  "aud": [null, "https://api.orders.example"]
}
```

Đừng ép `null` hoặc object thành chuỗi rồi cho qua. Nếu AS chỉ trả audience đơn dưới dạng string nhưng một RS chỉ chấp nhận array, có thể gây lỗi tương thích; vì vậy schema phải được thống nhất, thử nghiệm và xử lý theo chính sách, **không biến lỗi parser thành skip audience validation**.

### 5.3. Không tự suy luận nhiều audience từ tên miền

Các audience:

```text
https://api.orders.example
https://api.inventory.example
```

không có nghĩa mọi subdomain của `example` được phép nhận token. Tương tự, token audience `https://api.example` không tự là token dành cho mọi backend nằm sau gateway `api.example`, trừ khi kiến trúc **định nghĩa facade chung** và gateway thực thi phân quyền một cách có chủ đích.

## 6. Scope cho mỗi Resource Server khi token có nhiều audience

Một token:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

được trình đến hai API:

| Request | Audience đúng? | Scope đúng? | Kết luận |
| --- | --- | --- | --- |
| `GET /orders/ord-123` tại Orders | Có | Có `orders.read` | Tiếp tục kiểm tra quyền đơn hàng |
| `DELETE /orders/ord-123` tại Orders | Có | Thiếu `orders.delete` | Từ chối thao tác |
| `GET /inventory/sku-88` tại Inventory | Có | Có `inventory.read` | Tiếp tục kiểm tra quyền tồn kho |
| `POST /inventory/adjust` tại Inventory | Có | Thiếu `inventory.adjust` | Từ chối thao tác |
| `GET /invoices/inv-1` tại Billing | **Không** | Bất kể scope | **Từ chối token** |

**Scope không mở rộng audience. Audience cũng không mở rộng scope.** Cần đủ cả hai điều kiện.

### 6.1. Scope chung và nguy cơ hiểu nhầm quyền

Không nên dựa vào tên scope quá mơ hồ:

```text
aud = [Orders, Inventory]
scope = read
```

Nếu cả hai API đều định nghĩa `read` theo cách khác nhau, khó đánh giá phạm vi thật sự và dễ tạo quyền không mong muốn. Nên có **quy ước scope theo domain** hoặc policy ánh xạ được công bố rõ.

Ngoài ra, dù tên scope là `orders.read`, Resource Server vẫn phải kiểm tra **owner, tenant, chia sẻ, ACL và quy tắc nghiệp vụ** trên từng đơn hàng. Scope không phải quyền đọc mọi bản ghi.

### 6.2. Kiểm tra scope bằng phần tử nguyên vẹn

Ví dụ:

```text
granted = "orders.read inventory.read"
required = "orders.read"
```

RS nên tách thành danh sách scope và so khớp chính xác, không dùng:

```text
if granted.includes("read"):
    allow  // Sai
```

`orders.read.private` không tự đồng nghĩa `orders.read`. Với endpoint đòi nhiều scope, phải định nghĩa rõ điều kiện **AND** hay **OR**, không suy từ số lượng audience.

## 7. Nhiều audience và kiến trúc API gateway

Hệ thống microservices thường có một gateway cho nhiều service:

```mermaid
flowchart TD
    C[Client] --> G[API Gateway]
    G --> O[Orders Service]
    G --> I[Inventory Service]
    G --> B[Billing Service]
    G -.-> AS[Authorization Server / Introspection]
```

Có ít nhất hai cách thiết kế audience:

### 7.1. Audience theo Resource Server đích

Gateway nhận request rồi xác định route:

```text
GET /orders/*      -> expected aud = https://api.orders.example
GET /inventory/*   -> expected aud = https://api.inventory.example
GET /billing/*     -> expected aud = https://api.billing.example
```

Với token có `aud=[Orders, Inventory]`:

- Route Orders: gateway có thể chấp nhận ở bước audience.
- Route Inventory: tương tự, nếu scope và chính sách đạt.
- Route Billing: gateway phải từ chối.

Trong kiến trúc này, gateway **không được mặc định** rằng token đã được kiểm tra trên route Orders thì có quyền truy cập Billing ở request khác. Nó phải **chọn expected audience cho từng route và so khớp lại**.

### 7.2. Audience của API facade chung

Một lựa chọn khác là coi gateway/facade là một Resource Server logic:

```text
aud = https://api.example
```

Gateway kiểm tra token dành cho facade, sau đó phân quyền theo từng route và truyền danh tính đáng tin đến backend. Đây **không tự là token đa audience**: chỉ có **một audience logic** ở lớp biên, dù gateway đi đến nhiều backend.

Rủi ro: một audience chung có thể tạo ra vùng quyền rộng nếu chính sách route và scope lỏng lẻo. Backend vẫn cần **ngữ cảnh được xác thực** và kiểm tra quyền tài nguyên. Đừng coi “cùng gateway” là lý do tự cho phép tất cả backend.

### 7.3. Bảo vệ metadata identity khi forwarding

Nếu gateway đã introspect và muốn gửi context xuống service:

```http
GET /internal/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-Subject: user-42
X-Verified-Scopes: orders.read
X-Verified-Audience: https://api.orders.example
```

Các header này **không tự có tính xác thực mật mã**. Gateway phải xóa/ghi đè mọi header danh tính do client tự khai, còn backend chỉ nhận ngữ cảnh từ gateway đã được xác thực (mTLS, service identity hoặc token nội bộ đã ký, cùng network policy). Nếu backend có thể bị gọi trực tiếp, nó không được tin những header đó chỉ vì tên có tiền tố `X-Verified-`.

## 8. Service-to-service: có thể chuyển tiếp token đa audience không?

Giả sử Client dùng token có audience Orders và Inventory để gọi Orders Service. Sau đó Orders Service muốn gọi Inventory Service.

**Việc Inventory nằm trong danh sách audience không tự chứng minh Orders Service được phép thay mặt client gọi Inventory trong mọi hoàn cảnh.** Cần kiểm tra:

- **Token là Bearer hay sender-constrained?** Nếu có DPoP hoặc mTLS binding, Orders Service có thể không sở hữu bằng chứng khóa/chứng chỉ để trình token hợp lệ.
- **Mô hình ủy nhiệm có cho phép forwarding không?** Một token được cấp cho client, không mặc định là credential để một backend tùy ý sử dụng ở service khác.
- **Scope và quyền dữ liệu có phù hợp không?** Inventory có thể yêu cầu `inventory.read` và quyền tenant riêng.
- **Có cần bảo toàn danh tính client gọi ban đầu, actor và audit không?** Truyền token không kiểm soát có thể làm mờ trách nhiệm.

Một mô hình an toàn hơn cho nhiều hệ thống là:

1. Orders Service xác thực request và quyền của caller.
2. Nếu cần gọi Inventory thay mặt caller, sử dụng **OAuth 2.0 Token Exchange (RFC 8693)** khi AS hỗ trợ, hoặc một luồng service-to-service được cấp quyền riêng.
3. AS đánh giá chủ thể, client/actor, audience Inventory và scope được phép.
4. Orders Service nhận **token phù hợp đích Inventory**, thường có quyền và thời hạn tối thiểu.
5. Inventory xác minh token/metadata và thực thi quyền tài nguyên của mình.

Token Exchange là **một quyết định cấp quyền mới**, không phải sửa mảng `aud` của token nguồn. Khi hệ thống chủ đích cho phép forwarding token đa audience, phải ghi rõ điều kiện tin cậy và giới hạn phạm vi để không hình thành *confused deputy*.

## 9. Nhiều audience ảnh hưởng đến thu hồi như thế nào?

Một opaque token có hai audience vẫn là **một access token**. Nếu AS thu hồi toàn bộ token, nó thường **không còn hoạt động ở bất kỳ audience nào** khi các Resource Server nhìn thấy trạng thái thu hồi mới.

Ví dụ:

```text
Token T:
  audiences = [Orders, Inventory]
  expires   = 10:10
  active    = true

10:03 AS thu hồi token T
10:03+ Các RS introspect lại / invalidated cache -> active = false
```

Hệ quả:

- Thu hồi token có thể làm gián đoạn cả Orders và Inventory dù chỉ một API cần chặn.
- “Chỉ thu hồi quyền dùng T tại Inventory nhưng vẫn cho dùng tại Orders” **không phải một khả năng mặc định của token đa audience**.
- Một số AS có thể áp chính sách introspection theo caller hoặc resource và trả trạng thái khác nhau theo ngữ cảnh. Nếu dùng cách đó, cần hợp đồng, kiểm soát cache và kiểm thử rõ ràng; **không được mặc định có hỗ trợ**.
- Nếu cần khả năng thu hồi độc lập theo từng API, **cấp token riêng theo audience** thường đơn giản và dễ chứng minh hơn.

### 9.1. Khi người dùng rút quyền đối với một API

Ví dụ user ngắt kết nối Inventory nhưng vẫn sử dụng Orders:

**Mô hình token riêng:** thu hồi token Inventory, giữ token Orders nếu chính sách cho phép.

**Mô hình token đa audience:** an toàn hơn là thu hồi token cũ và cấp token mới chỉ có audience Orders sau khi đánh giá grant/policy. Không nên tự thay `aud` trong cache hoặc để các RS đoán rằng một audience đã bị “xóa” trong khi token cũ còn hoạt động.

Với các hệ thống có nhiều replica, phải đo độ trễ để trạng thái thu hồi được RS áp dụng thực tế. **Thu hồi ở AS không đồng nghĩa tất cả RS ngay lập tức từ chối** nếu chúng còn cache kết quả active.

### 9.2. Refresh token và phạm vi audience

Refresh token có thể được dùng để xin access token mới, nhưng AS phải đảm bảo yêu cầu mới **không mở rộng resource/audience/scope vượt grant và chính sách**. Một grant chỉ có Orders không được tự trở thành đa audience Orders + Inventory chỉ vì client thêm tham số `resource` ở token endpoint.

Nếu quyền thay đổi, AS cần xác định cách thu hẹp audience cho access token tiếp theo, quản lý refresh-token rotation/reuse theo policy và vô hiệu hóa token cũ khi cần. Đừng coi việc đổi metadata của token đang lưu ở RS là một phương án refresh hợp lệ.

## 10. Caching introspection với nhiều audience

Introspection trên mỗi request gây thêm độ trễ và tải AS. Gateway hoặc RS có thể cache kết quả, nhưng phải giữ **ngữ cảnh tin cậy** và giới hạn thời gian sống.

### 10.1. Khóa cache và metadata

Một khóa cache tham khảo:

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + configuredIssuerNamespace
         + introspectionCallerOrResourceContext
```

Đây là cách mô hình hóa, không phải định dạng bắt buộc. Việc thêm ngữ cảnh caller quan trọng nếu AS **lọc metadata theo Resource Server** hoặc áp trạng thái token theo đối tượng đang introspect.

Ví dụ Orders API nhận response:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read",
  "exp": 1893456000
}
```

Không được cho Billing API dùng lại response này chỉ vì `active: true`. Billing phải kiểm tra audience **của chính mình**, ngay cả khi metadata từ cache còn hạn.

### 10.2. Cache TTL theo thời hạn và yêu cầu thu hồi

Nếu có `exp`, TTL dương cần giới hạn:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxPositiveTtl, remaining)
```

`exp` là Unix timestamp tính bằng giây, không phải thời lượng `expires_in`. Nếu không có `exp`, sử dụng TTL tối đa hữu hạn theo hợp đồng hoặc không cache cho endpoint nhạy cảm.

Ví dụ:

| Thời điểm | Sự kiện | Hành vi RS có thể nhìn thấy |
| --- | --- | --- |
| 10:00:00 | RS cache `active=true, aud=[Orders,Inventory]` trong 30 giây | Có metadata còn hạn |
| 10:00:01 | AS thu hồi token | AS đổi trạng thái token |
| 10:00:12 | Request đến Orders hoặc Inventory | Cache có thể vẫn thể hiện token active |
| 10:00:30 | Cache hết hạn hoặc bị invalidation | RS introspect lại và từ chối token |

TTL 30 giây chỉ là ví dụ. Nếu mục tiêu thu hồi là **dưới 5 giây**, chỉ dùng cache 30 giây mà không invalidation **không đáp ứng**. Đa audience khiến việc invalidation phải bao phủ **nhiều Resource Server**, không chỉ một.

### 10.3. Không dùng cache hết hạn khi AS gặp lỗi

Khi AS timeout, HTTP 5xx, DNS/TLS lỗi hoặc RS xác thực introspection thất bại:

- Nếu có **cache còn hạn, đúng issuer và caller/context**, RS có thể sử dụng theo chính sách đã công bố.
- Nếu không có cache hợp lệ, phải **fail closed**.
- **Không** coi timeout là `active: true`.
- **Không** kéo dài TTL của token chỉ để duy trì tính sẵn sàng khi AS không hoạt động.

Mọi nơi dùng cache vẫn phải kiểm tra audience, scope và quyền tài nguyên của request.

### 10.4. Cache invalidation nhiều Resource Server

Nếu AS gửi sự kiện thu hồi, cần:

1. Xóa entry liên quan ở các cache gateway/RS, kể cả nhiều instance và region.
2. Xử lý sự kiện trùng, trễ, mất thứ tự và tái đồng bộ khi mất kết nối.
3. Không truyền raw Bearer token vào event bus/log nếu không thật sự cần; dùng định danh dẫn xuất hoặc cơ chế được bảo vệ.
4. Đo thời gian từ lúc AS ghi trạng thái thu hồi đến khi **mọi API được bảo vệ** từ chối token.
5. Không phục hồi entry active từ event hoặc replica cũ sau khi token đã bị thu hồi.

## 11. Error handling khi kiểm tra token đa audience

RS không nên trả quyền nếu thiếu bằng chứng audience đáng tin.

| Tình huống | Kết quả phù hợp |
| --- | --- |
| `active: false` | Từ chối token |
| `active: true` và `aud` chứa đúng audience RS | Tiếp tục các điều kiện khác |
| `active: true` nhưng `aud` không chứa audience RS | Từ chối token |
| `aud` thiếu và không có binding tương đương đáng tin | Từ chối |
| `aud` sai kiểu, mảng rỗng, phần tử null/object | Không cấp quyền, ghi lỗi hợp đồng |
| Audience đúng nhưng scope thiếu | Từ chối thao tác |
| Audience/scope đúng nhưng thiếu quyền trên object | Từ chối tài nguyên |
| AS timeout, không có cache hợp lệ | Không cấp quyền; trả lỗi dependency phù hợp |
| AS trả `active: true` nhưng không có đủ metadata RS yêu cầu | Không cấp quyền |
| JWT đã ký đúng nhưng audience sai | Từ chối tại RS |

Theo **RFC 6750**, khi token không hợp lệ cho RS hiện tại, có thể dùng 401 cùng Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Nếu token hợp lệ cho RS nhưng không có scope cần thiết, thường dùng 403:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Khi AS không thể cung cấp introspection và không có cache còn hạn, có thể trả **503 Service Unavailable** thay vì gán sai trạng thái token. Điều cốt lõi là **request không được đi vào đường trả dữ liệu** khi không có căn cứ xác minh.

## 12. Pseudocode kiểm tra đa audience an toàn

Ví dụ sau minh họa một RS phải chấp nhận `aud` dạng **chuỗi hoặc mảng chuỗi theo hợp đồng** và luôn kiểm tra scope/permission.

```text
function parseAudiences(rawAud):
    if rawAud is a nonempty string:
        return SET(rawAud)

    if rawAud is a nonempty array:
        if array length > MAX_ALLOWED_AUDIENCES:
            return INVALID
        for entry in rawAud:
            if entry is not a nonempty string:
                return INVALID
        return SET(entries)

    return INVALID

function validateForRoute(opaqueToken, route, request):
    expectedAudience = trustedRouteConfig(route).audience
    requiredScopes = trustedRouteConfig(route).scopes

    response = introspectOrUnexpiredContextCache(
        opaqueToken,
        trustedAsEndpoint,
        resourceCallerContext
    )

    if response unavailable:
        return DENY_DEPENDENCY_ERROR

    if response.active is not exactly boolean true:
        return DENY_INVALID_TOKEN

    audSet = parseAudiences(response.aud)
    if audSet == INVALID:
        return DENY_INVALID_TOKEN

    if expectedAudience not in audSet:
        return DENY_INVALID_TOKEN

    if not tokenTimeAndSenderBindingValid(response, request):
        return DENY_INVALID_TOKEN

    scopes = parseExactSpaceDelimitedScopeSet(response.scope)
    if not scopes satisfy requiredScopes:
        return DENY_INSUFFICIENT_SCOPE

    principal = constructVerifiedPrincipal(response)
    return CONTINUE_TO_OBJECT_AND_TENANT_AUTHORIZATION(principal)
```

Một hàm kiểm tra tài nguyên có thể tiếp tục:

```text
function getOrder(request, verifiedPrincipal):
    order = ordersRepository.findById(request.orderId)
    if order does not exist:
        return 404

    if order.tenantId not authorized for verifiedPrincipal:
        return 403 or 404 by concealment policy

    if not policy.canReadOrder(verifiedPrincipal, order):
        return 403 or 404 by resource policy

    return 200 with permitted order fields
```

**Không** coi `CONTINUE_TO_OBJECT_AND_TENANT_AUTHORIZATION` là kết quả ALLOW. Kiểm tra token và kiểm tra quyền dữ liệu là hai bước khác nhau. Khi cần tránh BOLA, nhất là list/search/batch, kiểm tra quyền trên từng đối tượng và giới hạn tập dữ liệu trước khi trả.

## 13. So sánh đa audience của opaque và JWT access token

Audience không phụ thuộc vào định dạng token; khác biệt nằm ở cách RS **nhận và xác minh bằng chứng**.

| Khía cạnh | Opaque access token | JWT access token dạng JWS |
| --- | --- | --- |
| Audience nằm ở đâu? | Trạng thái/metadata AS, không nên suy từ chuỗi token | Claim `aud` được ký trong payload JWT |
| RS lấy audience | Introspection/lookup từ nguồn tin cậy | Đọc claims sau khi verify chữ ký |
| Một hay nhiều audience | Theo hợp đồng AS–RS; `aud` có thể là identifier/list | Theo RFC 7519, `aud` có thể là string hoặc array |
| Trạng thái thu hồi | Introspection mới có thể thấy inactive; cache gây trễ | Verify chữ ký offline không tự thấy thu hồi |
| Kiểm tra scope | Metadata đã xác minh qua AS | Claims được verify và profile áp dụng |
| Lỗi nguy hiểm | Tin `active: true` rồi bỏ qua audience | Chỉ decode JWT hoặc verify chữ ký nhưng quên `aud` |
| Quyền tài nguyên | Phải được RS kiểm tra | Phải được RS kiểm tra |

Với JWT, Resource Server phải kiểm tra **issuer, thuật toán/khóa ký, audience, exp/nbf và profile token**. Một JWT được ký hợp lệ cho Inventory **không được chấp nhận tại Billing** nếu Billing không là audience của token. Không nhầm **ID token** của OpenID Connect với access token chỉ vì cả hai có thể chứa claim `aud`.

Sender-constrained token (DPoP, mTLS-bound token) đòi thêm bằng chứng khóa/chứng chỉ và kiểm tra ràng buộc ở mỗi điểm trình token theo thiết kế. Nhiều audience **không tự nới lỏng** các yêu cầu này.

## 14. Tình huống thiết kế: dashboard bán hàng dùng Orders và Inventory

Yêu cầu nghiệp vụ:

- Nhân viên xem đơn hàng và tồn kho trong cùng một giao diện.
- Orders có dữ liệu khách hàng; Inventory có dữ liệu kho.
- Nhân viên không được xem dữ liệu Billing.
- Quản trị viên có thể rút quyền Inventory mà vẫn giữ quyền Orders.
- Hệ thống cần giảm thời gian token bị thu hồi còn được chấp nhận.

Hai giải pháp:

### 14.1. Một token cho Orders + Inventory

```text
aud   = [Orders, Inventory]
scope = orders.read inventory.read
ttl   = 5 phút (ví dụ)
```

Giải pháp phù hợp nếu AS có thể cấp đa audience, hai API được phép chia sẻ một credential, client có nhu cầu thực sự và nhóm vận hành chấp nhận **thu hồi chung token**. Nhưng khi quyền Inventory bị rút, cần một kế hoạch chấm dứt token hiện có (ví dụ revoke token cũ và cấp token Orders mới), tránh để Inventory tiếp tục nhận token cho tới `exp` hoặc hết cache.

### 14.2. Hai token hẹp theo từng Resource Server

```text
Token O:
  aud = Orders
  scope = orders.read

Token I:
  aud = Inventory
  scope = inventory.read
```

Cách này dễ kiểm soát hơn khi cần **thu hồi độc lập**, tách dữ liệu nhạy cảm và giới hạn thiệt hại nếu một token bị lộ. Ứng dụng chịu chi phí quản lý nhiều token, nhưng sự phân tách bảo mật có thể đáng giá.

**Đề xuất thiết kế cho tình huống này:** nếu yêu cầu thu hồi Inventory mà vẫn duy trì Orders là quan trọng, ưu tiên **token riêng cho mỗi Resource Server**. Còn đa audience nên được chấp nhận khi có lý do rõ và đã kiểm thử phạm vi sử dụng, cache và thu hồi trên tất cả API liên quan.

## 15. Các lỗi bảo mật thường gặp

**Lỗi 1 — Coi mọi token cùng issuer dùng được cho mọi API.** Cùng AS phát hành không phải cùng audience. Mỗi RS phải kiểm tra expected audience.

**Lỗi 2 — Chỉ kiểm tra `active: true`.** Token active nhưng không có audience của RS vẫn phải bị từ chối.

**Lỗi 3 — Dùng phép `startsWith` trên URI audience.** Chuỗi `https://api.orders.example.attacker.test` không phải audience Orders.

**Lỗi 4 — Tin mảng `aud` do client tự khai.** Metadata chỉ đáng tin khi do AS xác minh hoặc truyền qua ngữ cảnh nội bộ có nguồn được xác thực.

**Lỗi 5 — Coi đa audience là đồng nghĩa đa quyền.** `aud=[Orders,Inventory]` không tự cấp `orders.write` hay `inventory.adjust`.

**Lỗi 6 — Dùng scope `read` chung nhưng không có giới hạn resource.** Một token có thể mở rộng quyền đọc ngoài dự kiến.

**Lỗi 7 — Không kiểm tra quyền tài nguyên.** `orders.read` không cho phép xem đơn của tenant khác; cần RBAC/ABAC/ReBAC/ACL.

**Lỗi 8 — Tự động forward token từ service A sang B.** Cần xét quyền ủy nhiệm, audience, sender constraint và audit; dùng token exchange khi phù hợp.

**Lỗi 9 — Cache introspection sai caller context.** Kết quả của Orders không mặc nhiên dùng cho Billing. Kiểm tra lại audience trên từng request.

**Lỗi 10 — Thu hồi một audience rồi để token cũ hoạt động vô hạn.** Nếu token đa audience không hỗ trợ thu hồi riêng, phải revoke/reissue hoặc có chính sách AS–RS đáng tin tương đương.

**Lỗi 11 — Bỏ qua kiểu dữ liệu `aud`.** Mảng null/object hoặc string rỗng không được biến thành audience hợp lệ bằng ép kiểu.

**Lỗi 12 — Khi AS lỗi thì bỏ kiểm tra audience.** Sự cố dependency không phải căn cứ mở quyền; fail closed và dùng cache còn hạn theo chính sách.

## 16. Test matrix cho nhiều audience

| Test case | Kết quả mong đợi |
| --- | --- |
| Token active, `aud=[Orders,Inventory]`, có `orders.read`, user có quyền đơn | Orders được phép sau đủ các kiểm tra |
| Cùng token gọi Inventory với `inventory.read` và đủ quyền kho | Inventory được phép sau đủ các kiểm tra |
| Cùng token gọi Billing không có audience Billing | Billing từ chối |
| Token active, `aud=[Orders,Inventory]` nhưng không có `orders.delete` | DELETE Orders bị từ chối |
| Token active, chỉ `aud=Orders`, gọi Inventory | Inventory từ chối |
| Token inactive dù có audience đúng | RS từ chối |
| `aud` là string của một audience đã đăng ký | RS xử lý theo schema tương ứng |
| `aud` là array gồm hai string hợp lệ | RS xử lý theo schema đa audience |
| `aud` là mảng rỗng | Không cấp quyền nếu cần audience |
| `aud` là mảng có null/object/số | Không cấp quyền theo parser chặt chẽ |
| `aud` thiếu và không có binding tin cậy tương đương | RS từ chối |
| `aud` có prefix URI giống đúng nhưng hostname khác | Từ chối |
| `aud` đổi trailing slash không theo hợp đồng | Từ chối cho đến khi cấu hình thống nhất |
| AS không hỗ trợ nhiều `resource` trong một yêu cầu | Xử lý lỗi theo hợp đồng; client xin token riêng |
| Client không được phép xin Inventory nhưng yêu cầu Orders + Inventory | AS không cấp quyền trái policy |
| Token đa audience có scope chung `read` | Kiểm thử các RS không hiểu nhầm quyền |
| User có scope đúng nhưng không thuộc tenant của đơn | Từ chối ở bước object authorization |
| Gateway route Inventory nhưng kiểm tra policy audience Orders | Test phát hiện và chặn bypass |
| Service A forward token của client sang B không đúng quy trình ủy nhiệm | B hoặc lớp policy từ chối |
| Token mTLS/DPoP thiếu proof hợp lệ ở một RS | RS từ chối dù audience phù hợp |
| AS revoke token; cả Orders và Inventory còn cache | Đo và xác nhận độ trễ thu hồi theo SLO |
| Thu hồi quyền Inventory nhưng cần giữ Orders | Phải có quy trình revoke/reissue hoặc chính sách tin cậy tương đương |
| AS timeout, cache hết hạn | Không cấp quyền |
| AS timeout, cache hợp lệ đúng ngữ cảnh | Có thể dùng theo chính sách và vẫn kiểm tra aud/scope |
| Response introspection HTTP 200 nhưng thiếu `active` | Không cấp quyền |
| JWT đúng chữ ký nhưng audience của RS thiếu | RS từ chối |
| Nhiều token giả được gửi ồ ạt | Rate limit/bulkhead bảo vệ AS, không fail open |

Đối với production, nên theo dõi **audience mismatch**, số token đa audience đang cấp theo từng client, lượng yêu cầu introspection, cache hit/miss, thời gian thu hồi hiệu lực tại mọi RS, và số trường hợp định tuyến sai. Log và audit phải **không chứa raw access token hoặc credential introspection**.

## 17. Checklist thiết kế nhiều audience an toàn

1. **Chứng minh nhu cầu đa audience:** vì sao một token phải dùng được tại nhiều RS, thay vì nhiều token hẹp?
2. **Đăng ký audience rõ ràng:** mỗi Resource Server có identifier ổn định, chính sách cấp quyền và chủ sở hữu.
3. **Định nghĩa giao thức yêu cầu resource:** AS có hỗ trợ RFC 8707, nhiều `resource` và phản hồi theo chính sách nào?
4. **Xác minh client/grant:** client có quyền với **từng audience**, không chỉ audience đầu tiên trong danh sách.
5. **Giới hạn scope:** scope riêng theo domain hoặc quy tắc ánh xạ rõ; tránh scope chung khó hiểu.
6. **Định nghĩa metadata introspection:** `aud` string/array, schema chấp nhận, kích thước, trạng thái khi thiếu metadata.
7. **Kiểm tra audience tại RS/gateway:** khớp chính xác expected audience của route, không prefix/substring.
8. **Không bỏ object authorization:** subject/client, tenant, owner, ACL và chính sách nghiệp vụ trên từng dữ liệu.
9. **Quy định service-to-service:** khi nào cho phép chuyển tiếp, khi nào bắt buộc token exchange hoặc token riêng?
10. **Tính đến sender constraint:** mTLS/DPoP phải được kiểm tra cho từng nơi trình token khi áp dụng.
11. **Thiết kế thu hồi:** muốn revoke token chung hay khả năng độc lập theo RS; chọn token riêng nếu cần tách vòng đời.
12. **Cache có ranh giới:** namespace issuer/caller phù hợp, TTL hữu hạn không vượt `exp`, invalidation đa replica.
13. **Fail closed khi lỗi:** AS/JSON/cache lỗi không làm token tự động active hoặc có thêm audience.
14. **Kiểm thử phủ định:** token đúng issuer nhưng sai audience, thiếu scope, thiếu quyền tenant, mảng sai kiểu, gateway bypass.
15. **Giám sát và audit:** đo độ trễ thu hồi, audience mismatch, không log credential.

**Kết luận:** Một token có **nhiều audience** là token được cấp có chủ đích cho **nhiều Resource Server cụ thể**, không phải token dùng được ở mọi nơi. Với opaque access token, RS nhận thông tin đó qua **introspection hoặc nguồn tin cậy tương đương**, rồi đối chiếu audience của chính mình cùng **`active`, scope, hạn, ràng buộc người trình và quyền tài nguyên**. Đa audience có thể thuận tiện cho client, nhưng cũng mở rộng phạm vi rủi ro và khiến thu hồi độc lập phức tạp hơn. **Token riêng theo Resource Server** thường là lựa chọn dễ kiểm soát khi cần cô lập quyền và vòng đời.

### Tài liệu chuẩn liên quan

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** vai trò OAuth, access token, scope và các grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sử dụng Bearer token và lỗi `invalid_token`, `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` và metadata `aud` trong introspection response.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** tham số `resource` để chỉ tài nguyên đích, kể cả nhiều resource khi được hỗ trợ.
- **RFC 8693 — OAuth 2.0 Token Exchange:** cấp token mới theo audience/actor/ủy nhiệm đã được AS chấp thuận.
- **RFC 7519 — JSON Web Token (JWT):** `aud` dạng string hoặc array.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** audience và validation trong JWT access token profile.
- **RFC 8725 — JSON Web Token Best Current Practices:** kiểm tra JWT có nguồn tin cậy, thuật toán, issuer và audience.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token và ảnh hưởng đến nhiều Resource Server.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token trong các request bảo vệ.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị bảo mật hiện hành đối với OAuth 2.0.
