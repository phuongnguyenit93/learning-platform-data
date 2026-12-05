# Audience của API trong hệ thống opaque access token

> **Chương:** Audience  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu **API audience** là gì, vì sao access token phải được giới hạn theo **Resource Server** dự kiến nhận token, cách Authorization Server cấp audience qua cơ chế OAuth 2.0 và cách Resource Server kiểm tra audience của **opaque access token** thông qua introspection. Vận dụng cùng **scope, issuer, thời hạn, thu hồi, caching và fail closed** để ngăn token bị sử dụng sai đích trong hệ thống nhiều API.

## 1. Audience của API là gì?

Trong OAuth 2.0, **audience (đối tượng nhận token)** mô tả **Resource Server / tài nguyên dự kiến sử dụng access token**. Nếu một access token được cấp để gọi **orders-api**, API khác như **payments-api** không được chấp nhận token đó chỉ vì token được cấp bởi cùng Authorization Server.

Hãy xét một hệ thống:

- **Authorization Server (AS):** https://auth.example.vn
- **OAuth Client:** order-web
- **Resource Server A:** orders-api, cung cấp đơn hàng
- **Resource Server B:** payments-api, thực hiện thanh toán

Một opaque access token có metadata:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

Token này **được cấp cho orders-api**, không phải payments-api. Nếu Client hoặc kẻ tấn công gửi token tới payments-api, RS phải từ chối. **Token còn active** và **được AS tin cậy cấp** vẫn chưa đủ nếu **audience không khớp**.

### 1.1. Vì sao đây là một lớp bảo vệ riêng?

Khi hệ thống có nhiều API, cùng một token rất dễ bị chuyển tiếp hoặc tái sử dụng tại API khác. **Audience hạn chế nơi token được phép sử dụng**; nhờ đó, token bị lộ ở một API không mặc nhiên trở thành credential hợp lệ ở API khác.

Ví dụ:

~~~mermaid
flowchart LR
    C["order-web"] -->|"Xin token cho orders-api"| AS["Authorization Server"]
    AS -->|"Opaque access token: aud=orders-api"| C
    C -->|"Bearer token"| O["orders-api"]
    C -.->|"Gửi nhầm / phát lại token"| P["payments-api"]
    O -->|"Introspection + kiểm tra aud"| AS
    P -->|"Introspection + kiểm tra aud"| AS
    O --> OK["Có thể tiếp tục xét scope và quyền"]
    P --> NO["Từ chối vì audience không khớp"]
~~~

Một token đúng audience chỉ **có thể** đi tiếp tới kiểm tra scope và quyền tài nguyên. Audience không phải giấy phép truy cập toàn bộ dữ liệu ở API đó.

### 1.2. Audience là dữ liệu có nguồn tin cậy

Với **opaque access token**, chuỗi token không thể tự cho RS biết audience. RS cần metadata do **AS cung cấp đáng tin cậy**, chẳng hạn qua **OAuth 2.0 Token Introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

**Không suy audience từ tiền tố, độ dài, Base64url hoặc ký tự trong opaque token.** Cũng không tin một header **X-Audience** do Client tự gửi để tự cho rằng token dành cho API hiện tại.

## 2. Phân biệt audience với những khái niệm dễ nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ | Không đồng nghĩa |
|---|---|---|---|
| **Issuer (iss)** | Ai phát hành token? | https://auth.example.vn | Không cho biết token dành cho API nào |
| **Audience (aud)** | API / bên nhận token nào được dự kiến? | orders-api | Không phải định danh người dùng |
| **Client ID (client_id)** | OAuth Client nào xin hoặc được cấp token? | order-web | Không nhất thiết là Resource Server |
| **Subject (sub)** | Token đại diện cho chủ thể nào? | user-42 | Không chứng minh chủ thể có quyền mọi bản ghi |
| **Scope** | Token cho phép nhóm hành động nào? | orders:read | Không thay kiểm tra API đích |
| **Tenant** | Dữ liệu/ủy quyền thuộc không gian khách hàng nào? | tenant-a | Không tự thay audience |
| **Expiration (exp)** | Token hết hạn khi nào? | 1893489300 | Không bảo đảm audience đúng |
| **Active** | AS hiện xác nhận token hoạt động không? | true | Không tự có nghĩa được dùng ở mọi API |
| **Resource indicator** | Client yêu cầu token cho tài nguyên nào? | https://api.example.vn/orders | Đầu vào yêu cầu cấp token, chưa phải bằng chứng đã được cấp |

### 2.1. Issuer không phải audience

Hai API có thể cùng tin **một issuer** nhưng không chấp nhận token của nhau:

~~~text
Issuer: https://auth.example.vn

Token A:
  audience = orders-api
  scope    = orders:read

Token B:
  audience = payments-api
  scope    = payments:execute
~~~

Kiểm tra issuer bảo vệ câu hỏi **“AS nào được tin?”**. Kiểm tra audience bảo vệ câu hỏi **“Token này có dành cho tôi không?”**. Thiếu một trong hai có thể dẫn tới chấp nhận token sai nguồn hoặc sai đích.

### 2.2. Scope không thay thế audience

Giả sử token có scope **orders:read**, nhưng audience lại là **analytics-api**. orders-api không được mặc định chấp nhận token ấy chỉ vì scope trông phù hợp. Scope có thể được định nghĩa chung giữa các dịch vụ, dẫn đến trùng tên hoặc có ngữ nghĩa khác.

Phép kiểm tra an toàn cần xét **cả audience lẫn scope**:

~~~text
expected_audience = orders-api
required_scope    = orders:read

allow_only_if:
  token.active == true
  AND audience_contains("orders-api")
  AND scope_contains("orders:read")
  AND token_not_expired
  AND caller_has_permission_on_requested_order
~~~

### 2.3. Tenant là ranh giới bổ sung

Một token dành cho **orders-api** vẫn có thể chỉ được phép thao tác dữ liệu của **tenant-a**. Audience xác định **API nhận token**, trong khi tenant xác định **phạm vi dữ liệu/ngữ cảnh kinh doanh**.

Không xem token có aud=orders-api là quyền đọc mọi tenant. RS vẫn kiểm tra chủ thể, tenant, quyền đối tượng và chống **BOLA/IDOR**.

## 3. Vấn đề bảo mật khi không kiểm tra audience

### 3.1. Cross-resource token replay

Một attacker có được token dành cho **orders-api** và thử dùng nó để gọi **payments-api**.

~~~http
POST /payments/execute HTTP/1.1
Host: payments.example.vn
Authorization: Bearer <OPAQUE_ORDERS_TOKEN>
Content-Type: application/json

{"invoice_id":"inv-123"}
~~~

Nếu payments-api chỉ hỏi introspection **active=true** mà không kiểm tra audience, nó có thể xem một credential dùng cho đơn hàng như quyền thanh toán.

**Cách phòng vệ:** AS cấp token audience hạn chế; payments-api yêu cầu bằng chứng audience phù hợp rồi mới kiểm tra scope và quyền giao dịch. Nếu audience sai, **từ chối**, không dùng scope để bù đắp.

### 3.2. Confused deputy

Một dịch vụ A có quyền gọi B có thể vô tình hoặc cố ý chuyển tiếp access token của người dùng sang dịch vụ C. Nếu C không xác minh audience, token của một luồng có thể được tái sử dụng ngoài ý định người dùng hoặc AS.

Audience giúp các bên xác định **token được phép đến đâu**. Nhưng với kiến trúc fan-out, vẫn cần thiết kế cách **đổi/nhận token cho audience mới** thay vì chuyển tiếp tùy tiện.

### 3.3. Phạm vi tác động khi token bị lộ

Token Bearer bị lộ có thể bị sử dụng bởi người cầm nó trong phạm vi còn hiệu lực. Ràng buộc audience thu hẹp nơi token có thể dùng, nhưng **không ngăn replay tại chính API đúng audience**.

Cần bổ sung:

- TTL ngắn hợp lý, thu hồi và introspection.
- Scope tối thiểu.
- Bảo vệ token trong TLS, log, trace, bộ nhớ và kho lưu trữ.
- Sender-constrained token bằng mTLS hoặc DPoP khi threat model yêu cầu.
- Phân quyền đối tượng/tenant tại API.

**Audience là một lớp giới hạn quyền, không phải một biện pháp bảo mật độc lập đủ để bảo vệ toàn hệ thống.**

## 4. Đặt tên audience cho API thế nào?

Một API audience cần được xác định **ổn định, duy nhất và không nhập nhằng** trong miền tin cậy của AS. Một số hệ thống dùng URI tuyệt đối; hệ thống khác dùng định danh đăng ký như **orders-api**. Không có một chuỗi audience duy nhất bắt buộc cho mọi AS trong OAuth 2.0.

Ví dụ:

~~~yaml
registered_resources:
  orders-api:
    canonical_resource_uri: "https://api.example.vn/orders"
    accepted_audience_values:
      - "https://api.example.vn/orders"
  payments-api:
    canonical_resource_uri: "https://api.example.vn/payments"
    accepted_audience_values:
      - "https://api.example.vn/payments"
~~~

**Cấu hình chỉ mang tính minh họa.** Một hệ thống có thể chọn **aud=orders-api** thay vì URI, nhưng AS và RS phải **cùng thỏa thuận chính xác giá trị**.

### 4.1. Những đặc tính nên có

1. **Duy nhất:** không dùng cùng một audience cho những API có ranh giới bảo mật khác nhau nếu không có lý do và kiểm soát rõ.
2. **Ổn định:** tránh đổi audience theo từng deployment pod, IP hay cổng nội bộ nếu chúng không phản ánh ranh giới tài nguyên.
3. **Được quản lý:** danh mục audience và quyền Client được AS cấp phải được duy trì tập trung.
4. **Có thể kiểm tra chính xác:** RS biết rõ giá trị nào được phép, không đoán dựa trên substring.
5. **Không phụ thuộc input tùy ý:** Client không tự quyết định audience chỉ vì đã gửi một chuỗi resource.
6. **Phân biệt môi trường khi cần:** production, staging và development không vô tình chia sẻ audience/token nếu trust boundary tách biệt.

### 4.2. URI trong resource indicator và aud có nhất thiết giống nhau?

**Không phải trong mọi triển khai.** Theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), Client có thể gửi tham số **resource** là URI nhận diện tài nguyên đích. AS có thể dùng giá trị này để xác định audience thích hợp và các ràng buộc khác khi cấp token.

Ví dụ:

~~~text
Client request resource:
  https://api.example.vn/orders

AS internal audience:
  orders-api

Introspection response:
  "aud": ["orders-api"]
~~~

Đây là **một ánh xạ do AS/RS thỏa thuận**, không phải quy tắc chuẩn bắt buộc rằng mọi AS luôn đổi URI thành tên ngắn. Hệ thống khác có thể trả:

~~~json
{
  "active": true,
  "aud": ["https://api.example.vn/orders"]
}
~~~

**Quan trọng nhất là hợp đồng phát hành và xác minh thống nhất**, không phải lựa chọn định danh ngắn hay URI.

### 4.3. Không so khớp bằng tiền tố

Một cách kiểm tra nguy hiểm:

~~~python
# KHÔNG NÊN: cho phép chuỗi có tiền tố trông giống audience.
if "orders-api" in token_audience_string:
    allow()
~~~

Nó có thể vô tình chấp nhận **orders-api-admin**, **not-orders-api** hoặc URI chứa đoạn path tương tự.

**Đúng hơn:** chuẩn hóa theo **danh mục định danh hợp lệ đã được AS/RS kiểm soát** rồi so khớp **giá trị đầy đủ**, không dùng substring hoặc regex rộng tùy ý.

Nếu cho phép nhiều alias do migrate, mỗi alias phải được đăng ký, có chủ đích, được kiểm thử và có kế hoạch loại bỏ.

### 4.4. Không dùng hostname HTTP request để suy quyền

Một hệ thống đặt nhiều API sau cùng Gateway có thể nhận:

~~~text
Host: api.example.vn
Path: /orders/...
Path: /payments/...
~~~

Nếu RS chỉ so audience với Host, cả orders-api và payments-api đều có thể được coi như cùng một đích. **Audience nên phản ánh ranh giới tài nguyên trong policy**, không nhất thiết chỉ là hostname. Host và Forwarded headers có thể bị thay đổi hoặc giả mạo nếu proxy không bảo vệ.

## 5. Client xin audience như thế nào theo OAuth 2.0?

Trong OAuth cơ bản, access token được AS cấp theo grant và chính sách. [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) định nghĩa tham số **resource** để Client nêu tài nguyên dự kiến sử dụng token.

Ví dụ Client xin access token cho đơn hàng:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <REGISTERED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

AS phải xác minh:

1. Client có được sử dụng grant **client_credentials** hay không?
2. Client đã xác thực đúng yêu cầu chưa?
3. Resource được đề nghị có thuộc danh mục AS biết và cho phép Client sử dụng không?
4. Scope **orders:read** có thuộc quyền của Client và resource đích không?
5. Token cần giới hạn audience, thời hạn, tenant và sender constraint nào?
6. Tình huống nhiều resource có được chấp nhận theo policy không?

**Tham số resource là yêu cầu của Client, không phải quyền được cấp.** AS không nên cấp mọi resource chỉ vì Client đã gửi URL hợp lệ về mặt cú pháp.

### 5.1. Authorization Code + PKCE

Trong **authorization code grant**, Client có thể đề nghị resource ngay trong authorization request khi AS hỗ trợ Resource Indicators:

~~~http
GET /oauth2/authorize?response_type=code&
    client_id=order-web&
    redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&
    scope=orders%3Aread&
    resource=https%3A%2F%2Fapi.example.vn%2Forders&
    code_challenge=<PKCE_CHALLENGE>&code_challenge_method=S256
Host: auth.example.vn
~~~

Ví dụ được ngắt dòng để dễ đọc; request URL thực phải được mã hóa đúng.

AS gắn tài nguyên/scope được ủy quyền với grant và authorization code. Khi đổi code tại token endpoint, Client **không được tự nâng audience** sang payments-api nếu không nằm trong phạm vi grant được cấp. PKCE bảo vệ code; nó **không biến quyền truy cập orders-api thành quyền gọi API khác**.

### 5.2. Client Credentials

Trong **client_credentials**, Client xin token cho quyền của chính ứng dụng/service. AS có thể giới hạn:

~~~text
client_id: reporting-service
grant_type: client_credentials
allowed_resources:
  - https://api.example.vn/orders
allowed_scopes:
  - orders:read:aggregate
~~~

Client không thể gửi resource **payments-api** rồi nhận quyền thanh toán khi registry chỉ cho phép đọc báo cáo. Không giả định token có **sub** là user ID trong mọi client_credentials grant.

### 5.3. Refresh Token Grant

Khi dùng refresh token, Client có thể xin access token mới với quyền đã ủy quyền và các giới hạn tương ứng. AS không được phát hành audience hoặc scope vượt ngoài grant gốc và policy hiện hành.

Một số thiết kế cho phép **thu hẹp** audience ở lần cấp lại, nhưng không cho phép **mở rộng** sang tài nguyên chưa được ủy quyền. Mỗi access token mới vẫn phải có audience rõ ràng.

### 5.4. Khi không có tham số resource

Không phải mọi AS hoặc Client đều dùng RFC 8707. AS có thể chọn **resource mặc định đã đăng ký** cho Client hoặc dựa trên grant và policy để xác định audience.

Tuy nhiên, lựa chọn mặc định phải **an toàn và cụ thể**:

- Một Client chỉ được dùng orders-api → AS có thể cấp token chỉ cho orders-api theo hợp đồng.
- Client có quyền nhiều API và yêu cầu không rõ đích → có thể yêu cầu Client nêu resource rõ ràng.
- Không tự động phát hành token có audience toàn hệ thống chỉ để “tiện tương thích”.

### 5.5. Trường hợp yêu cầu audience không được phép

Một request theo RFC 8707 tới resource không hợp lệ hoặc không được chấp nhận có thể bị AS từ chối bằng lỗi **invalid_target** theo điều kiện của extension. Các lỗi scope/grant/Client authentication cũng cần được phản hồi đúng giao thức.

Không âm thầm cấp token cho audience khác rồi để Client nghĩ rằng yêu cầu được chấp nhận nguyên vẹn, trừ khi hành vi ánh xạ/giới hạn ấy được profile và hợp đồng mô tả rõ.

## 6. Authorization Server quyết định audience khi phát hành

**AS là bên có thẩm quyền phát hành quyền**, còn Client chỉ đề nghị. Một cấu hình minh họa:

~~~yaml
authorization_server:
  issuer: "https://auth.example.vn"
  access_token_format: "opaque"

  clients:
    order-web:
      grants: ["authorization_code", "refresh_token"]
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read", "orders:write"]
    reporting-service:
      grants: ["client_credentials"]
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read:aggregate"]
    payment-worker:
      grants: ["client_credentials"]
      allowed_resources: ["payments-api"]
      allowed_scopes: ["payments:execute"]

  resources:
    orders-api:
      audience: "orders-api"
      scopes: ["orders:read", "orders:write", "orders:read:aggregate"]
    payments-api:
      audience: "payments-api"
      scopes: ["payments:execute"]
~~~

Đây không phải cú pháp chuẩn của một AS cụ thể. Nó thể hiện **danh mục Client–grant–resource–scope** mà AS cần kiểm soát.

### 6.1. Quyết định phát hành gồm nhiều ràng buộc

Một phép giới hạn khái niệm:

~~~text
grantable_resources =
    requested_resources
    ∩ client_registered_resources
    ∩ grant_authorized_resources
    ∩ current_policy_allowed_resources
~~~

Với quyền scope:

~~~text
granted_scopes ⊆ client_allowed_scopes
granted_scopes ⊆ resource_allowed_scopes
granted_scopes ⊆ grant_or_subject_authorized_scopes (khi có)
~~~

Tập hợp ở trên chỉ biểu diễn nguyên tắc **không mở rộng quyền**. Triển khai phải xét cả grant, Client authentication, consent khi cần, risk policy, tenant và chính sách cho request nhiều resource. Không phải mọi trường hợp đều được phép cấp “phần giao” nếu request chứa đích bị cấm; AS có thể phải từ chối toàn bộ request.

### 6.2. Gắn audience với token state

Opaque reference token có thể được AS lưu như sau:

~~~yaml
token_record:
  lookup_key: "<protected-reference-lookup>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  grant_reference: "<authorized-grant>"
~~~

Đây là schema minh họa. Khi ghi token, AS phải lưu **audience thực được cấp** chứ không chỉ sao chép raw resource string từ request nếu chưa xác minh.

**Không suy audience chỉ từ Client ID**, vì một Client được đăng ký có thể có quyền xin token cho nhiều Resource Server ở những thời điểm khác nhau.

## 7. Audience trong introspection response

Với opaque token, RS thường gọi introspection endpoint:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <ORDERS_API_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Theo [RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2):

- **active** là thuộc tính bắt buộc.
- **aud** là metadata **tùy chọn**, mô tả đối tượng dự kiến nhận token.
- **aud** có thể là **một chuỗi hoặc một mảng chuỗi**, tùy AS/profile.
- **scope, exp, iss, client_id, sub** cũng có thể được cung cấp tùy hợp đồng.
- **token_type_hint** trong request chỉ là gợi ý tra cứu, **không** chứng minh credential thực tế là access token dành cho RS này.

### 7.1. Kiểm tra audience bằng so khớp đầy đủ

RS **orders-api** cấu hình:

~~~text
trusted_issuer = https://auth.example.vn
expected_audience = orders-api
~~~

Khi introspection trả:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

Nếu có đủ các điều kiện khác, RS có thể đi tiếp.

Khi trả:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "orders:read"
}
~~~

**orders-api phải từ chối**, dù scope có chữ orders.

### 7.2. Nếu aud không xuất hiện?

Ví dụ hợp lệ về cấu trúc RFC 7662:

~~~json
{
  "active": true,
  "scope": "orders:read"
}
~~~

RS không được suy rằng thiếu aud có nghĩa token hợp lệ với **mọi audience**. Có hai cách thiết kế rõ ràng:

**Phương án A — yêu cầu aud:** RS đặt policy **audience_required=true**. Nếu introspection không có aud hợp lệ, từ chối token hoặc xem phản hồi không đủ metadata theo hợp đồng.

**Phương án B — audience được AS bảo đảm theo ngữ cảnh caller:** AS xác thực **orders-api**, và theo policy **chỉ trả active=true nếu token là access token hợp lệ dành cho orders-api**. Khi bảo đảm này được triển khai, kiểm thử và tài liệu hóa, RS có thể dựa vào nó nếu hợp đồng cho phép, dù trường aud không công bố.

**Điều kiện then chốt:** AS phải thực sự kiểm soát caller identity và giới hạn ngữ cảnh. Chỉ ghi câu “active=true nghĩa là audience đúng” trong tài liệu mà không thực thi ở AS thì chưa đủ.

### 7.3. AS có thể tránh tiết lộ metadata token của API khác

Giả sử payments-api dùng Client credential introspection riêng. Khi nó hỏi một token chỉ dành cho orders-api, AS có thể **không tiết lộ metadata** và xử lý theo chính sách an toàn, ví dụ trả:

~~~json
{"active": false}
~~~

Hoặc endpoint có thể áp từ chối quyền phù hợp với cách phân quyền đã thiết kế. Mục đích là không biến introspection thành API công khai để dò trạng thái/đọc thông tin token ở API hoặc tenant khác.

**HTTP 200 + active=true** là dữ liệu để xác minh tiếp, không tự động là quyết định cho phép toàn bộ request.

### 7.4. Không dùng token_type_hint như audience

~~~text
token_type_hint = access_token
~~~

không đồng nghĩa:

~~~text
aud = orders-api
~~~

Tương tự, **token_type = Bearer** mô tả cách sử dụng token chứ không nói nó được cấp cho API nào. Mỗi trường giải quyết một vấn đề khác nhau.

## 8. Resource Server kiểm tra audience theo quy trình nào?

Đường kiểm tra tại API nên rõ ràng và có thể kiểm thử:

~~~mermaid
flowchart TD
    A["Nhận API request có opaque access token"] --> B{"Token đúng scheme, format, giới hạn đầu vào?"}
    B -->|"Không"| X["401 / từ chối"]
    B -->|"Có"| C["Lấy introspection metadata từ AS tin cậy/cache hợp lệ"]
    C --> D{"Có kết quả tin cậy?"}
    D -->|"Không - lỗi AS/cache"| U["Fail closed; lỗi hạ tầng phù hợp"]
    D -->|"Có"| E{"active = true?"}
    E -->|"Không"| X
    E -->|"Có"| F{"Credential class là access token?"}
    F -->|"Không"| X
    F -->|"Có"| G{"Audience khớp API hiện tại?"}
    G -->|"Không"| X
    G -->|"Có"| H{"Chưa hết hạn và binding hợp lệ?"}
    H -->|"Không"| X
    H -->|"Có"| I{"Scope đủ cho thao tác?"}
    I -->|"Không"| Y["403 insufficient_scope"]
    I -->|"Có"| J{"Quyền trên tenant/bản ghi phù hợp?"}
    J -->|"Không"| Z["403 hoặc 404 theo policy"]
    J -->|"Có"| OK["Cho phép request"]
~~~

Dù framework có thể đảo thứ tự một số kiểm tra để tối ưu, **mọi điều kiện bảo mật cần thiết vẫn phải được thỏa mãn trước khi cấp quyền**.

### 8.1. Thuật toán so khớp audience

Một thuật toán khái niệm:

~~~python
def parse_audience(metadata):
    aud = metadata.get("aud")
    if isinstance(aud, str):
        return [aud]
    if isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        return aud
    return None

def matches_expected_audience(metadata, expected_audiences):
    audiences = parse_audience(metadata)
    if audiences is None or not audiences:
        return False

    # Exact match với danh mục định danh AS/RS đã thỏa thuận.
    return any(aud in expected_audiences for aud in audiences)
~~~

Lưu ý:

- **expected_audiences** phải lấy từ cấu hình tin cậy, không từ Client.
- Danh sách alias nếu có phải được kiểm soát; không mặc định chấp nhận mọi URL cùng host.
- Nếu metadata sai kiểu hoặc một mảng audience chứa kiểu dữ liệu bất thường, xử lý theo chính sách schema; không ép mọi giá trị thành chuỗi.
- Không so với giá trị **Host** chưa được proxy/RS xác minh.
- Không xem audience ở một issuer đáng tin là bằng chứng token có thể dùng tại issuer khác.

### 8.2. Mã giả xác minh đầy đủ ở RS

~~~python
def validate_orders_token(raw_token, now_epoch_seconds):
    if not valid_bearer_input(raw_token):
        return reject(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "expected_audience": "orders-api",
        "policy_version": "orders-v3",
    }

    key = protected_cache_key(raw_token, context)
    metadata = verified_introspection_cache.get_valid(key, now_epoch_seconds)
    cache_miss = metadata is None

    if cache_miss:
        try:
            metadata = trusted_as.introspect(
                token=raw_token,
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (TimeoutError, NetworkError, CallerAuthenticationError):
            # AS/caller lỗi, không chứng minh token của Client sai.
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(metadata):
            return reject(503, "invalid_introspection_response")

    if metadata.get("active") is not True:
        return reject(401, "invalid_token")

    # Bảo đảm token thực sự là OAuth access token theo hợp đồng AS.
    if not verified_access_token_class(metadata):
        return reject(401, "invalid_token")

    if not matches_expected_audience(metadata, {"orders-api"}):
        return reject(401, "invalid_token")

    exp = metadata.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if not sender_constraint_satisfied_if_required(metadata):
        return reject(401, "invalid_token")

    scopes = set(metadata.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    if cache_miss:
        # Không cache active=true vượt thời hạn hay revocation budget.
        ttl = max(0, min(20, exp - now_epoch_seconds - 2))
        if ttl > 0:
            verified_introspection_cache.put(key, metadata, ttl)

    return authorize_order_record(
        subject=metadata.get("sub"),
        order_id=current_request_order_id(),
    )
~~~

**Đây là mã giả chính sách, không phải thư viện OAuth production.** Các hàm cần triển khai bằng thành phần xác thực đáng tin cậy; ngữ cảnh issuer, client authentication cho introspection, token class, rate limit và bảo vệ cache phải được hiện thực cụ thể.

Các con số **300 ms, 20 giây, biên 2 giây** là ví dụ, không phải chuẩn bắt buộc. Bài chọn policy **audience và exp phải xuất hiện**; RFC 7662 cho phép các trường này vắng mặt, nhưng API có quyền yêu cầu chúng hoặc một bảo đảm tương đương đáng tin cậy.

### 8.3. Kiểm tra audience phải có mặt ở ranh giới nhận token

Một API Gateway có thể kiểm tra audience chung và chuyển thông tin principal xuống backend. Nếu backend có thể được gọi **bỏ qua Gateway**, nó phải tự xác minh hoặc chỉ tin ngữ cảnh từ kết nối service-to-service đã được xác thực.

Không để Client tự gửi **X-Verified-Audience: orders-api** để backend bỏ qua kiểm tra; Gateway phải xóa/ghi đè header không tin cậy và bảo vệ kết nối với backend.

## 9. Audience có thể chứa nhiều API không?

Một token có thể được phát hành với **nhiều audience** khi hệ thống và chính sách cho phép. Tuy nhiên, điều này **mở rộng tập các API có thể chấp nhận token**, nên cần đánh giá rủi ro.

Ví dụ:

~~~json
{
  "active": true,
  "aud": ["orders-api", "shipping-api"],
  "scope": "orders:read shipping:status",
  "exp": 1893489300
}
~~~

**Tại orders-api:** có thể qua bước audience nếu có orders-api.  
**Tại shipping-api:** có thể qua bước audience nếu có shipping-api.  
**Tại payments-api:** phải từ chối vì không có payments-api.

### 9.1. Khi nào multi-audience gây rủi ro?

- Token bị lộ ở một API và có thể phát lại ở API khác cùng nằm trong aud.
- Scope dùng chung hoặc có ngữ nghĩa không đồng nhất giữa API.
- Một API có chính sách lưu log, cache, trust hoặc bảo mật yếu hơn API khác.
- Một Client chỉ cần thực hiện một thao tác nhưng nhận quyền truy cập nhiều dịch vụ.
- Token bị thu hồi/đổi quyền nhưng các API cache active=true với TTL không thống nhất.

**Nguyên tắc ít quyền nhất** thường ưu tiên token dành cho **một resource cụ thể** khi dễ triển khai, đặc biệt khi các API có ranh giới bảo mật hoặc mức nhạy cảm khác nhau.

### 9.2. Ví dụ hai lựa chọn kiến trúc

**Lựa chọn A — một token multi-audience:**

~~~text
Client
  └─ token T: aud=[orders-api, shipping-api]
       ├─ gọi orders-api
       └─ gọi shipping-api
~~~

Ưu điểm là giảm nhu cầu xin token riêng. Đánh đổi là **blast radius** lớn hơn nếu T bị lộ.

**Lựa chọn B — token riêng theo API:**

~~~text
Client
  ├─ token T1: aud=[orders-api]    -> orders-api
  └─ token T2: aud=[shipping-api]  -> shipping-api
~~~

Ưu điểm là audience được giới hạn rõ hơn và dễ tách chính sách TTL, scope, sender constraint. Đánh đổi là quản lý nhiều token và thêm yêu cầu cấp token.

Không có lựa chọn áp dụng cho mọi hệ thống; khi token đa audience, mọi RS phải **được thiết kế chấp nhận việc chia sẻ token** chứ không chỉ vô tình nhận vì cùng tin một AS.

## 10. API Gateway, microservices và audience

### 10.1. Gateway đứng trước nhiều API

~~~text
                 +----------------+
Client --------> | API Gateway    |
                 +----------------+
                    |          |
                    v          v
                orders-api  payments-api
~~~

Một cách thiết kế là Gateway xác minh opaque token rồi định tuyến tới service. Nhưng cần trả lời:

- Audience trong token là **API public** hay **Gateway**?
- Một token aud=orders-api có được Gateway chuyển đến orders-api không?
- Gateway có được coi là Resource Server trung gian, hay chỉ thực thi policy cho Resource Server đích?
- Backend có được gọi trực tiếp không?
- Khi Gateway định tuyến /orders tới một service khác, binding audience được xác định từ **route policy** hay chỉ Host/Path do Client tạo?

**Không tự coi token aud=gateway là token hợp lệ cho mọi backend.** Nếu Gateway được thiết kế nhận token cho một audience chung, phải có cơ chế tin cậy bảo đảm **dịch vụ phía sau chỉ nhận quyền và phạm vi được phép**, không mở rộng quyền tùy tiện.

### 10.2. Service A gọi Service B thay mặt người dùng

Ví dụ:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant A as Authorization Server
    participant P as payments-api

    C->>O: T_orders (aud=orders-api)
    O->>A: Introspection T_orders
    A-->>O: active=true, aud=orders-api
    O->>O: Xác minh scope và quyền đơn hàng
    O->>A: Xin token phù hợp cho payments-api theo grant/policy
    A-->>O: T_payments (aud=payments-api)
    O->>P: T_payments + yêu cầu được ủy quyền
    P->>A: Introspection T_payments
    A-->>P: active=true, aud=payments-api
    P->>P: Kiểm tra audience, scope và quyền thanh toán
~~~

Nếu orders-api cần gọi payments-api, **không nên chuyển nguyên T_orders** nếu token chỉ dành cho orders-api. Các phương án tùy kiến trúc:

1. **Client Credentials:** orders-api gọi bằng danh tính/quyền service phù hợp, khi hành động không cần đại diện người dùng theo cách OAuth delegated.
2. **OAuth Token Exchange** theo [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693): trong triển khai hỗ trợ, service có thể đổi token trong phạm vi được AS cho phép để nhận token dành cho Resource Server khác.
3. **Grant/authorization riêng:** Client có thể nhận token trực tiếp cho mỗi resource được ủy quyền.
4. **Token đa audience:** chỉ khi AS và các API chủ động cho phép và rủi ro đã được đánh giá.

**Không được coi token exchange là tự động có quyền**. AS phải kiểm tra danh tính bên xin đổi, token đầu vào, subject/actor, resource/audience đích và scope được ủy quyền, không cấp quyền cao hơn grant hoặc policy.

### 10.3. Service-to-service không đồng nghĩa cho phép mọi audience

Ngay cả lưu lượng bên trong mạng microservice cũng cần xác thực, phân quyền và hạn chế audience. Nếu một service đã bị xâm nhập, token audience rộng và các backend tự tin header sẽ khiến tấn công di chuyển ngang dễ hơn.

Dùng mTLS mạng nội bộ có thể xác thực service, nhưng **chứng thư service không tự cho phép dùng token người dùng sai audience**. Hai cơ chế bảo vệ các ranh giới khác nhau.

## 11. Audience và kiến trúc nhiều tenant

Một API có thể phục vụ nhiều tổ chức:

~~~text
orders-api
  ├─ tenant-a
  └─ tenant-b
~~~

Một opaque token có thể có:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "exp": 1893489300
}
~~~

**tenant_id** trong ví dụ là **metadata mở rộng do AS/RS thỏa thuận**, không phải trường bắt buộc theo RFC 7662.

Audience **orders-api** chứng minh token dành cho API đó; **tenant_id=tenant-a** giới hạn ngữ cảnh dữ liệu. Nếu Client gọi:

~~~http
GET /tenants/tenant-b/orders HTTP/1.1
Authorization: Bearer <TENANT_A_TOKEN>
~~~

API phải từ chối nếu user-42 không được phép truy cập tenant-b. Không chỉ kiểm tra aud=orders-api rồi bỏ qua tenant.

### 11.1. Chọn giữa audience chung và audience theo tenant

Một số hệ thống có thể định nghĩa audience cụ thể:

~~~text
orders-api/tenant-a
orders-api/tenant-b
~~~

Hệ thống khác dùng audience **orders-api** chung và metadata tenant/authorization động. Cả hai đều có thể hợp lý nếu AS, RS và chính sách đồng nhất.

- **Audience theo tenant** tăng số định danh và cấu hình.
- **Audience chung** yêu cầu RS kiểm tra tenant độc lập thật chặt.
- **Không biến tenant ID trong URL hoặc header do Client tự khai thành bằng chứng đã được cấp quyền**.

Đừng sử dụng audience như giải pháp duy nhất cho phân quyền bản ghi, tổ chức hoặc vai trò người dùng.

### 11.2. Phân cách issuer và cache

Trong mô hình multi-issuer hoặc multi-tenant, cùng chuỗi audience **orders-api** có thể xuất hiện ở những miền tin cậy khác nhau. Resource Server phải kết hợp **issuer, tenant/ngữ cảnh và audience**.

Một cache introspection không được tái sử dụng metadata của token do issuer A cấp sang issuer B, hoặc của tenant A sang tenant B, chỉ vì trùng chuỗi token hoặc audience.

## 12. Audience với opaque token và JWT access token

Audience có cùng mục tiêu bảo mật ở hai cách biểu diễn token, nhưng **nơi RS lấy bằng chứng khác nhau**.

| Thuộc tính | Opaque reference token | JWT access token |
|---|---|---|
| **Nơi lưu aud** | Trạng thái AS / metadata introspection hoặc ràng buộc tương đương | Claim **aud** trong JWT theo profile |
| **RS tự đọc claims?** | Không | Có thể đọc, nhưng chỉ tin sau khi xác minh JWT |
| **Xác minh** | Introspection hoặc nguồn AS tin cậy | Chữ ký, issuer, audience, profile, exp và điều kiện khác |
| **Thu hồi sớm** | AS thay đổi trạng thái; RS nhận biết qua introspection/cache | Cần chiến lược thu hồi phù hợp, có thể thêm tra trạng thái |
| **Cơ chế chống sai audience** | RS kiểm tra aud hoặc AS bảo đảm theo caller | RS kiểm tra aud đã được xác minh |
| **Rủi ro chung** | Active nhưng sai audience | JWT có chữ ký hợp lệ nhưng sai audience |

Theo [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068), JWT Profile for OAuth 2.0 Access Tokens có yêu cầu audience và các claims phù hợp với profile. **JWT được ký đúng không có nghĩa được dùng ở mọi Resource Server**.

Đồng thời, một **ID token JWT** có audience thường dành cho **OIDC Client**, không phải API. Không dùng ID token thay access token chỉ vì cùng issuer và có exp còn hạn.

### 12.1. Không tự suy opaque/JWT từ chuỗi

Một opaque token có thể có dấu chấm; một JWT có thể là định dạng không được API chấp nhận. RS phải biết **token validation profile** theo cấu hình tin cậy. Nếu API chỉ nhận opaque token, không tự thử decode JWT rồi cấp quyền theo một nhánh fallback khi introspection thất bại.

### 12.2. Audience không thay sender constraint

Bearer token đúng audience vẫn có thể bị replay tại chính API đó nếu bị lộ. **mTLS-bound access token** [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) và **DPoP** [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) có thể ràng buộc token với bên trình token.

Trong trường hợp token có sender constraint, RS kiểm tra **cả audience lẫn bằng chứng sở hữu khóa/chứng thư**, không chọn một trong hai.

## 13. Audience và caching introspection

RS có thể cache kết quả introspection để giảm độ trễ mạng tới AS. Nhưng **cache sai ngữ cảnh là đường dẫn nguy hiểm để token vượt audience**.

### 13.1. Cache key nên chứa ranh giới xác minh

Một key khái niệm:

~~~text
cache_key =
  HMAC(cache_secret, raw_token)
  + trusted_issuer_id
  + resource_server_audience
  + tenant_context_if_applicable
  + validation_policy_version
~~~

Trong triển khai thực tế, các thành phần phải được mã hóa/ghép **không nhập nhằng**, không chỉ nối chuỗi mơ hồ. Tránh raw bearer token trong key dễ log và không dùng tiền tố rút gọn.

**Đặc biệt:** nếu AS áp chính sách introspection theo danh tính RS, kết quả **active=true cho orders-api** không được tái sử dụng như bằng chứng hợp lệ ở payments-api. Ngữ cảnh cache phải tương ứng với người gọi introspection và chính sách.

### 13.2. TTL cache không vượt expiration

Khi AS trả exp:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(max_ttl_by_resource_policy, remaining - safety_margin)
)
~~~

Một token có thể có audience đúng nhưng vừa hết hạn. Cache **không làm token sống thêm**.

### 13.3. Cache còn active sau khi token bị thu hồi

Token bị thu hồi trước exp nhưng RS đang giữ cache active=true sẽ có độ trễ nhận biết. Chọn TTL theo **mục tiêu phát hiện thu hồi** và độ nhạy cảm API, hoặc thêm cơ chế cache invalidation.

Audience chỉ giới hạn **nơi token có thể được dùng**, không quyết định **khi nào token bị thu hồi**. Cần phối hợp TTL, revocation và monitoring.

### 13.4. Nếu AS hoặc introspection không sẵn sàng

Khi AS timeout hoặc trả 5xx:

- Có metadata đã xác minh **còn hiệu lực**, đúng issuer/audience và thời hạn, được policy cho phép → có thể dùng cache.
- Không có metadata hợp lệ hoặc cache đã hết TTL/exp → **fail closed**.
- Không suy audience dựa trên request path, token format hoặc Client tự khai để vượt qua sự cố.

**401 từ introspection endpoint** có thể do credential của RS sai; không đồng nghĩa access token của Client sai audience. Cần phân loại lỗi và báo đội vận hành, tránh Client refresh vô hạn.

## 14. HTTP errors khi audience không phù hợp

Với Resource API dùng Bearer token, [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) quy định khung xử lý lỗi.

### 14.1. Token sai audience

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Một token sai audience có thể được RS xử lý như **không được chấp nhận tại Resource API này**. Không cần tiết lộ audience thực hoặc danh tính Client trong response, vì điều đó có thể giúp dò token.

### 14.2. Token đúng audience nhưng thiếu scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

**Thiếu scope** khác **sai audience**. Token cần được xác minh có thể dùng tại API trước khi xét quyền thao tác cụ thể.

### 14.3. Lỗi introspection hạ tầng

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

Nếu RS không thể xác minh do AS timeout, không được tự trả kết luận rằng token sai audience hay hết hạn; có thể dùng lỗi tạm thời thích hợp. **Fail closed** nghĩa là không cấp quyền khi thiếu bằng chứng, không nhất thiết mọi trường hợp đều trả 401.

## 15. Ví dụ cấu hình và policy cho orders-api

Một Resource Server có thể cấu hình:

~~~yaml
resource_server:
  name: "orders-api"

  token_validation:
    format: "opaque"
    trusted_issuer: "https://auth.example.vn"
    expected_audiences:
      - "orders-api"
    audience_required: true
    require_exp: true

  introspection:
    endpoint: "https://auth.example.vn/oauth2/introspect"
    caller_client_id: "orders-api-introspection-client"
    authentication_method: "client_secret_basic"
    secret_ref: "secret-manager://orders-api/introspection"
    verify_tls_server_identity: true
    timeout_ms: 300

  authorization:
    route_policies:
      "GET /orders/{id}":
        required_scopes: ["orders:read"]
      "POST /orders":
        required_scopes: ["orders:write"]

  cache:
    max_positive_ttl_seconds: 20
    max_negative_ttl_seconds: 3
    include_issuer_audience_policy_in_key: true
~~~

Đây là **schema minh họa**, không phải cấu hình trực tiếp của một framework. Các trường **audience_required**, **require_exp**, TTL và scope là **lựa chọn nội bộ** cần được thống nhất với AS.

### 15.1. Tại sao cấu hình expected audience tại RS?

RS biết rõ mình đang bảo vệ tài nguyên nào; nó không cần nhờ Client khai:

~~~text
GET /orders
X-Expected-Audience: orders-api
~~~

Header như vậy có thể bị giả mạo. **Expected audience phải xuất phát từ cấu hình tin cậy và policy route/service**, được bảo vệ khỏi thay đổi không được phép.

### 15.2. Quản lý alias khi đổi tên API

Nếu API đổi tên từ **orders-v1** sang **orders-api**, việc RS chấp nhận hai audience có thể cần giai đoạn chuyển tiếp:

~~~yaml
expected_audiences:
  - "orders-v1"
  - "orders-api"
~~~

Phải giới hạn thời gian chuyển tiếp, xác nhận hai giá trị thật sự đại diện cùng ranh giới bảo mật, cập nhật AS phát hành token mới và loại bỏ alias cũ sau khi token cũ đã hết hạn/thu hồi.

Không mở alias bằng quy tắc prefix **orders*** vì sẽ vô tình nhận các API không tương đương.

## 16. Case study: ba API và một Client

Giả sử:

~~~text
AS:              auth.example.vn

Client:          order-portal
API A:           orders-api
API B:           shipping-api
API C:           payments-api

Quyền Client:
  orders-api    -> orders:read
  shipping-api  -> shipping:status
  payments-api  -> không được phép
~~~

### 16.1. Tình huống 1 — Token dành orders-api

AS cấp:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

- Gọi **GET /orders** ở orders-api: qua kiểm tra audience và scope, tiếp tục xét quyền dữ liệu.
- Gọi **GET /shipping/status** ở shipping-api: từ chối do sai audience, dù cùng issuer.
- Gọi **POST /payments/execute** ở payments-api: từ chối, không có audience cũng không có quyền thanh toán.

### 16.2. Tình huống 2 — Client yêu cầu thêm payments-api

Client gửi resource payments-api dù registry không cho phép.

**Kết quả an toàn:** AS từ chối yêu cầu hoặc xử lý theo chính sách không làm mở rộng audience ngoài quyền Client. Không coi resource URL hợp lệ về cú pháp là quyền được cấp.

### 16.3. Tình huống 3 — orders-api cần gọi shipping-api

orders-api không nên chuyển thẳng opaque token aud=orders-api cho shipping-api.

**Hướng xử lý:** xin token dành shipping-api thông qua grant/ủy quyền hợp lệ hoặc token exchange khi AS hỗ trợ; shipping-api vẫn introspect và kiểm tra aud=shipping-api. Không tự cấp quyền chỉ vì request đến từ mạng nội bộ.

### 16.4. Tình huống 4 — Cache dùng chung giữa hai API

orders-api đã cache active=true cho token orders-api. shipping-api đọc cùng entry không phân biệt audience.

**Lỗi thiết kế:** cache làm rò quyết định xác minh từ API A sang API B. Cần namespace cache theo issuer, RS audience, token và policy, đồng thời RS tự kiểm tra aud trên metadata.

### 16.5. Tình huống 5 — Audience đúng nhưng tenant sai

Token có aud=orders-api và tenant=tenant-a. Client cố truy cập đơn hàng thuộc tenant-b.

**Kết quả an toàn:** Resource API từ chối vì phân quyền dữ liệu/tenant không đạt, dù audience và thời hạn token hợp lệ.

## 17. Những lỗi triển khai phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| **Chỉ kiểm tra active=true** | Token ở API khác được chấp nhận | Kiểm tra audience hoặc bảo đảm AS tương đương |
| **Chỉ kiểm tra issuer** | Token của cùng AS dùng chéo API | Kiểm tra exact audience |
| **Coi scope là audience** | Scope giống nhau dẫn đến mở quyền sai nơi | Tách điều kiện scope/aud |
| **Tin resource do Client tự gửi** | Client chọn API đích không được ủy quyền | AS kiểm tra resource registry và quyền Client |
| **So aud bằng substring** | orders-api-admin bị chấp nhận nhầm | Exact match với định danh chuẩn hóa |
| **Dùng Host làm audience mặc định** | Gateway nhiều API cùng hostname | Xác định audience theo Resource Server/route policy |
| **Chấp nhận aud vắng mặt như wildcard** | Mọi API có thể nhận token | Require aud hoặc hợp đồng AS ràng buộc caller |
| **Lưu cache chỉ theo token** | Kết quả kiểm tra ở API A bị dùng tại B | Key chứa issuer/audience/policy |
| **Dùng raw token làm log key** | Rò bearer token | HMAC token, redaction |
| **Dùng token users đến downstream tùy ý** | Token sai audience ở service khác | Token riêng, token exchange hoặc grant phù hợp |
| **Một audience chung quá rộng** | Tăng blast radius khi token lộ | Thu hẹp audience theo ranh giới bảo mật |
| **Coi tenant tương đương audience** | Truy cập chéo tenant | Kiểm tra tenant và quyền dữ liệu riêng |
| **Tin Gateway header do Client tạo** | Bypass bảo vệ backend | Xóa/ghi đè header, xác thực kênh Gateway–backend |
| **AS outage thì bỏ kiểm tra aud** | Fail open, cho phép sai API | Cache hợp lệ hoặc từ chối tạm thời |
| **JWT có chữ ký hợp lệ là đủ** | Token JWT sai aud/typ được chấp nhận | Kiểm tra profile, issuer, aud, exp |
| **Lỗi mapping URI sang alias** | AS và RS diễn giải khác audience | Registry/mapping thống nhất và test tích hợp |

Các lỗi này có thể xảy ra dù opaque token được sinh bằng CSPRNG, có TTL ngắn và introspection hoạt động. **Audience phải được áp dụng đúng ở ranh giới Resource Server**.

## 18. Ma trận kiểm thử audience của API

| Kịch bản | Kết quả mong đợi |
|---|---|
| Token active, aud=orders-api, gọi orders-api | Qua kiểm tra audience |
| Token active, aud=orders-api, gọi payments-api | Từ chối |
| Token active, aud là mảng có orders-api | Qua kiểm tra audience theo policy |
| Token active, aud là chuỗi orders-api | Qua kiểm tra audience theo policy |
| aud vắng mặt, RS yêu cầu aud | Từ chối |
| aud vắng mặt, AS bảo đảm active theo caller | Chấp nhận chỉ nếu hợp đồng tương đương đã được thực thi |
| aud null, số hoặc mảng lẫn sai kiểu | Từ chối metadata sai kiểu |
| aud=orders-api-admin | Không khớp orders-api |
| aud=not-orders-api | Không khớp orders-api |
| Client yêu cầu resource chưa đăng ký | AS không cấp quyền resource ấy |
| Client xin payments-api ngoài policy | AS từ chối hoặc không cấp token trái phép |
| Client yêu cầu nhiều resource mà policy cấm | AS từ chối |
| Multi-audience orders-api + shipping-api | Chỉ RS trong danh sách và đủ quyền được dùng |
| AS cấp token cho orders-api, introspection ở payments-api | Không trả kết quả cho phép ở payments-api |
| Token đúng audience nhưng thiếu scope | Từ chối thao tác |
| Token đúng audience/scope nhưng quá exp | Từ chối |
| Token đúng audience/scope nhưng active=false | Từ chối |
| Token đúng audience/scope nhưng sai tenant | Từ chối theo tenant policy |
| Token đúng audience/scope nhưng sai ownership | Từ chối theo quyền dữ liệu |
| Token chỉ có audience gateway, backend nhận trực tiếp | Chỉ chấp nhận nếu kiến trúc/hợp đồng thực sự cho phép |
| Gateway bị bypass | Backend vẫn bảo vệ ranh giới tin cậy |
| Client giả X-Verified-Audience | Không được tin |
| Resource URI khác canonical ID đã đăng ký | AS ánh xạ theo policy; RS kiểm tra giá trị đã thống nhất |
| Alias cũ khi migration | Chỉ được dùng trong thời gian/tập định danh có chủ đích |
| Cache orders-api được dùng ở shipping-api | Cache phải phân biệt ngữ cảnh, RS từ chối sai audience |
| AS timeout, cache không còn hạn | Fail closed, không suy audience từ chuỗi |
| Token bị thu hồi, cache active còn TTL | Phát hiện trong ngân sách độ trễ thu hồi |
| Client Credentials không có user subject | Audience vẫn kiểm tra đúng resource |
| Refresh token gửi làm access token | Từ chối vì sai credential class |
| DPoP-bound token đúng audience nhưng proof sai | Từ chối vì ràng buộc người gửi |
| JWT có chữ ký đúng nhưng aud khác API | Từ chối |
| Token sau token exchange có aud=payments-api | payments-api kiểm tra đầy đủ scope, exp, class, sender và quyền |

### 18.1. Test exact match

~~~python
expected = {"orders-api"}

assert matches_expected_audience({"aud": "orders-api"}, expected)
assert matches_expected_audience({"aud": ["orders-api"]}, expected)
assert not matches_expected_audience({"aud": "orders-api-admin"}, expected)
assert not matches_expected_audience({"aud": "not-orders-api"}, expected)
assert not matches_expected_audience({"aud": ["payments-api"]}, expected)
assert not matches_expected_audience({"active": True}, expected)
~~~

Đây là test cho riêng hàm audience, **không phải test xác thực token hoàn chỉnh**. Cần kiểm thử tích hợp phát hành → introspection → Resource API để phát hiện AS và RS diễn giải audience khác nhau.

### 18.2. Test giới hạn TTL/cache

Khi token đúng audience nhưng exp đã qua, cache hit không được biến nó thành hợp lệ. Khi token bị thu hồi sớm, RS phải có TTL/invalidation nằm trong mục tiêu rủi ro. Audience đúng chỉ là một điều kiện trong chuỗi xác minh.

## 19. Checklist thiết kế audience cho opaque access token

- [ ] Xác định rõ audience đại diện cho **API/Resource Server nào** và ranh giới bảo mật nào.
- [ ] Quản lý danh mục resource/audience tại AS và cấu hình expected audience tại RS.
- [ ] Không nhầm **issuer, Client ID, subject, scope, tenant và audience**.
- [ ] Khi dùng RFC 8707, AS xác minh **resource** do Client yêu cầu trước khi cấp.
- [ ] AS không cấp audience nằm ngoài quyền Client, grant hoặc chính sách tổ chức.
- [ ] Audience được ghi trong trạng thái token và phản ánh đúng ở introspection/hợp đồng tương đương.
- [ ] RS chỉ tin metadata audience từ AS/nguồn tin cậy, không từ header/body do Client tự khai.
- [ ] Kiểm tra **exact audience**; không dùng substring hoặc Host không được tin.
- [ ] Nếu aud vắng mặt, có chính sách **require aud** hoặc bảo đảm AS theo caller đã được thực thi.
- [ ] Không coi **active=true** là quyền dùng token ở mọi API.
- [ ] Không coi **scope** đủ để thay audience; cả hai phải được kiểm tra.
- [ ] API vẫn kiểm tra tenant, ownership và quyền dữ liệu cụ thể.
- [ ] Cân nhắc token riêng theo resource thay vì multi-audience khi trust boundary khác nhau.
- [ ] Với microservices fan-out, không chuyển tiếp token sai audience; dùng grant hoặc token exchange hợp lệ.
- [ ] Nếu Gateway xác minh hộ, backend không được bị bypass hoặc tin header Client giả.
- [ ] Nếu token sender-constrained, xác minh mTLS/DPoP proof bên cạnh audience.
- [ ] Cache key có token digest, issuer, audience, tenant và policy; TTL không vượt exp.
- [ ] Thu hồi sớm được phản ánh qua introspection/cache invalidation theo ngân sách rủi ro.
- [ ] Khi AS lỗi và thiếu metadata đã xác minh hợp lệ, **fail closed**.
- [ ] Có test token sai API, aud vắng/sai kiểu, alias, multi-audience, cross-tenant và cache dùng chung.

## 20. Câu hỏi ôn tập

1. **Audience của API** trả lời câu hỏi gì, và khác issuer như thế nào?
2. Vì sao hai API cùng tin một Authorization Server vẫn phải kiểm tra audience?
3. **resource** theo RFC 8707 khác gì với **aud** nhận từ introspection?
4. Client có thể tự chọn payments-api bằng cách gửi resource URL trong token request hay không?
5. Opaque token có cho Resource Server tự đọc audience từ chuỗi token không?
6. Theo RFC 7662, **aud** có bắt buộc trong introspection response không?
7. Nếu aud vắng mặt, những điều kiện nào phải có để RS vẫn xác minh an toàn?
8. Vì sao kiểm tra **aud có chứa substring "orders-api"** là nguy hiểm?
9. Token aud=orders-api và scope=orders:read có đủ để xem đơn hàng của tenant khác không?
10. Tại sao multi-audience tăng phạm vi token có thể bị lạm dụng?
11. Khi orders-api cần gọi payments-api, tại sao không nên chuyển tiếp access token chỉ dành cho orders-api?
12. Gateway kiểm tra token rồi chuyển xuống backend cần bảo vệ ranh giới tin cậy thế nào?
13. Vì sao cache introspection dùng chung giữa API có thể gây cross-audience confusion?
14. Audience đúng có loại bỏ nhu cầu kiểm tra exp, active, scope và thu hồi không?
15. Nếu AS introspection timeout, RS có được suy audience theo HTTP Host hoặc token prefix không?
16. Opaque và JWT khác nhau thế nào về **nguồn xác minh aud**?
17. Audience có thể thay thế sender constraint DPoP/mTLS không?
18. Các bài kiểm thử nào giúp phát hiện một API đang nhận token dành cho API khác?

**Ghi nhớ:** **Audience giới hạn Resource Server được dự kiến sử dụng access token**. Trong hệ thống opaque token, AS phải **cấp audience theo quyền Client/grant**, còn RS cần **xác minh audience bằng introspection hoặc bảo đảm AS tin cậy tương đương**. **active=true không có nghĩa token hợp lệ ở mọi API**; một request chỉ được chấp nhận khi đúng **issuer, token class, audience, scope, thời hạn, trạng thái thu hồi, sender constraint khi có và quyền dữ liệu**. Với microservices, caching và nhiều tenant, ranh giới audience phải được duy trì xuyên suốt.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Server, Resource Server, grant, scope và quyền cấp token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): Client yêu cầu tài nguyên dự kiến và AS giới hạn token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, aud và metadata xác minh opaque token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): trình Bearer token và phản hồi lỗi tại Resource Server.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): đổi token có kiểm soát khi cần audience khác.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): kiểm tra aud với JWT access token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): access token ràng buộc chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ràng buộc token với bằng chứng sở hữu khóa.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth hiện đại.
