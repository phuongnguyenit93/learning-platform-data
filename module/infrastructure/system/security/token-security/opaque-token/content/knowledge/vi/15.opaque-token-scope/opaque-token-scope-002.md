# Scope được yêu cầu trong OAuth 2.0

**Chương:** Scope  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi một OAuth Client muốn gọi API được bảo vệ, nó thường cần nói với **Authorization Server (AS)** loại quyền truy cập mà ứng dụng đang cần. **Scope được yêu cầu (*requested scope*)** là danh sách phạm vi quyền mà Client đề xuất trong yêu cầu ủy quyền hoặc yêu cầu token, tùy grant. Ví dụ ứng dụng `orders-web` xin `orders:read` để đọc đơn hàng từ `orders-api`.

Điểm then chốt: **scope được yêu cầu không phải scope đã được cấp**. Client có thể đề xuất `orders:read orders:write`, nhưng AS mới là bên quyết định có chấp thuận hay chỉ cấp `orders:read`. Khi sử dụng **opaque access token**, metadata của quyền đã cấp thường do AS lưu giữ; **Resource Server (RS)** dùng kết quả **introspection (RFC 7662)** hoặc nguồn có thẩm quyền tương đương để kiểm tra scope, audience và trạng thái token.

Bài này làm rõ **ai yêu cầu scope, yêu cầu vào lúc nào, cú pháp ra sao, AS xét duyệt thế nào, cách Client biết scope thực sự được cấp và cách RS từ chối quyền chưa được chứng minh**. Những quyết định đó cần phối hợp với audience, hạn token, thu hồi, cache và chính sách chịu lỗi để xây dựng hệ thống xác thực token an toàn.

## 1. Scope được yêu cầu là gì?

Scope là cách Client diễn đạt một tập **phạm vi quyền truy cập** mà nó muốn AS cấp. Ví dụ:

| Requested scope | Mục đích ứng dụng muốn thực hiện |
|---|---|
| `orders:read` | Đọc danh sách hoặc chi tiết đơn hàng. |
| `orders:write` | Tạo, chỉnh sửa đơn hàng khi chính sách cho phép. |
| `orders:export` | Xuất dữ liệu đơn hàng. |
| `reports:read` | Đọc báo cáo từ một API có quyền phù hợp. |

Các tên scope trên là **quy ước ví dụ**, không phải những scope sẵn có trong tiêu chuẩn OAuth. Nhóm thiết kế API và AS phải thống nhất ý nghĩa của từng tên.

Để hiểu rõ ranh giới:

- **Requested scope:** Client *muốn được cấp* những quyền nào.
- **Granted scope:** AS *thực sự cấp* những quyền nào sau khi kiểm Client, grant, người dùng (nếu có), consent và chính sách.
- **Required scope:** RS *đòi hỏi* những quyền nào để thực hiện một thao tác API cụ thể.

Ví dụ:

```text
Client requested scopes = {"orders:read", "orders:write"}
AS granted scopes       = {"orders:read"}
GET /orders requires    = {"orders:read"}   -> đủ scope
POST /orders requires   = {"orders:write"}  -> thiếu scope
```

**Không lấy requested scope làm căn cứ cho phép ở RS**, vì Client có thể gửi bất kỳ chuỗi yêu cầu nào. Quyền phải xuất phát từ quyết định của AS.

### Scope là quyền thao tác, không phải quyền tuyệt đối trên mọi bản ghi

Token có `orders:read` không đương nhiên được đọc đơn hàng của một tenant khác. RS vẫn phải kiểm tra quyền trên đối tượng: chủ sở hữu, tổ chức, vai trò, trạng thái đơn hàng và các ràng buộc nghiệp vụ.

Tương tự, `orders:write` không tự bao gồm `orders:read`; OAuth không định nghĩa quan hệ kế thừa giữa các tên scope. Nếu một API dùng logic “write bao gồm read”, đó phải là **chính sách được định nghĩa và kiểm thử tường minh**.

## 2. Ai yêu cầu scope và ai quyết định cấp?

| Thành phần | Trách nhiệm |
|---|---|
| **OAuth Client** | Đề xuất các scope cần thiết để hoàn thành chức năng; không thể tự ban quyền. |
| **Authorization Server** | Xác thực/nhận diện Client, kiểm grant và chính sách, quyết định scope được cấp. |
| **Resource Owner** | Có thể được yêu cầu chấp thuận ủy quyền cho Client khi grant và chính sách yêu cầu. |
| **Resource Server** | Bảo vệ API; kiểm token và scope đã cấp, rồi áp dụng quyền nghiệp vụ. |

Một công thức tư duy đơn giản:

```text
granted_scope ≈ requested_scope
                ∩ allowed_for_client
                ∩ allowed_for_grant_or_subject
                ∩ resource_policy
```

Đây chỉ là **mô hình minh họa**. AS có thể áp dụng quy tắc phức tạp hơn như consent, mức xác thực, tenant, rủi ro, chính sách tài nguyên hoặc mặc định scope theo loại Client. Không dùng công thức giao tập hợp để bỏ qua bất kỳ điều kiện bảo mật nào.

### Yêu cầu, chấp thuận và cấp token là ba bước khác nhau

1. Client **yêu cầu** `orders:read orders:write`.
2. AS **đánh giá**: đăng ký Client, quyền của chủ thể, grant, consent và chính sách.
3. AS **cấp** `orders:read`, hoặc từ chối yêu cầu theo quy tắc của hệ thống.
4. RS về sau **đánh giá request cụ thể** từ metadata của token đã cấp, không dựa trên lời khai ban đầu của Client.

Người dùng có thể đăng nhập thành công nhưng **không chấp thuận hoặc không đủ quyền** để cấp một scope cụ thể. Đăng nhập không đồng nghĩa mọi requested scope đều hợp lệ.

## 3. Cú pháp của tham số `scope` theo RFC 6749

**RFC 6749, mục 3.3** quy định `scope` là một **danh sách các scope-token phân cách bằng dấu cách ASCII**. Tên scope phân biệt chữ hoa/chữ thường và không có ngữ nghĩa thứ tự mặc định.

```abnf
scope       = scope-token *( SP scope-token )
scope-token = 1*( %x21 / %x23-5B / %x5D-7E )
```

Ví dụ giá trị logic:

```text
orders:read
orders:read orders:write
orders:read orders:export reports:read
```

Trong request `application/x-www-form-urlencoded`, dấu cách trong giá trị có thể được mã hóa thành `+` hoặc `%20` theo quy tắc form encoding. Trong URL ví dụ, có thể thấy `scope=orders%3Aread%20orders%3Awrite`; sau khi giải mã, AS nhận một chuỗi gồm hai scope.

| Biểu diễn | Cách hiểu đúng |
|---|---|
| `scope=orders:read` | Một scope được yêu cầu. |
| `scope=orders:read%20orders:write` | Hai scope, sau khi URL-decode. |
| `scope=Orders:Read` | Khác `orders:read` vì phân biệt chữ hoa/chữ thường. |
| `scope=orders:read,orders:write` | **Không** được mặc định tách thành hai; dấu phẩy có thể là ký tự trong một scope token. |
| `scope=orders:read%20%20orders:write` | Có dấu cách liên tiếp sau giải mã; không đúng dạng danh sách scope-token chuẩn. |
| `scope=orders:read%09orders:write` | Tab không phải dấu cách ASCII `SP` dùng để phân cách. |
| Không gửi `scope` | Theo RFC 6749, AS xử lý bằng scope mặc định đã định nghĩa hoặc từ chối nếu cần yêu cầu rõ ràng. |

**Không tự suy luận thứ bậc từ dấu `:` hoặc dấu `.`**. Ví dụ `orders:*` không mặc nhiên là wildcard, `orders:admin` không mặc nhiên chứa `orders:read` và `orders:read-all` không đồng nghĩa `orders:read`. Quan hệ đó chỉ tồn tại nếu chính sách của AS/RS quy định.

### Chú ý khi sinh request

- Chỉ yêu cầu **scope mà chức năng thực sự cần** (least privilege).
- Chỉ cho phép danh sách scope **đã được kiểm soát từ cấu hình/chức năng**, không nối thẳng chuỗi do người dùng tùy ý đưa vào.
- Dùng thư viện form/URL encoding đúng cách; không tự nối tham số mà quên escape.
- Không coi phần tử trùng lặp là cách tăng quyền. Việc chuẩn hóa và chấp nhận scope trùng phụ thuộc hợp đồng AS; tốt nhất Client loại trùng trước khi gửi.
- Giới hạn kích thước request và xử lý dữ liệu sai định dạng bằng lỗi phù hợp.

## 4. Scope được yêu cầu trong Authorization Code + PKCE

Với ứng dụng có người dùng và redirect, Client thường yêu cầu scope ở **authorization endpoint**, trước khi nhận authorization code.

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread%20orders%3Awrite&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

`STATE_DEMO` và `CHALLENGE_DEMO` chỉ là placeholder; request thực phải có `state` ràng buộc với giao dịch và PKCE `S256` với `code_verifier` ngẫu nhiên đúng yêu cầu. **`scope` trong request này là lời đề xuất**, không phải bằng chứng Client đã được cấp hai quyền.

Một trình tự điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client (orders-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: /authorize với scope=orders:read orders:write + PKCE
    AS->>AS: Kiểm client, grant, người dùng, consent và chính sách
    AS->>U: Xin chấp thuận nếu cần
    AS-->>C: Callback với authorization code và state
    C->>AS: POST /token với code và code_verifier
    AS->>AS: Kiểm code one-time, Client, redirect URI, PKCE
    AS-->>C: Opaque access token với scope thực cấp: orders:read
    C->>RS: GET /orders + Bearer token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active=true, scope=orders:read, aud=orders-api
    RS->>RS: Kiểm active, audience, scope và quyền nghiệp vụ
    RS-->>C: Cho phép đọc nếu đủ quyền
```

Trong ví dụ, AS chỉ cấp `orders:read`. Nếu Client gọi `POST /orders` đòi `orders:write`, RS phải từ chối dù token đang `active: true`.

### Có yêu cầu scope thêm tại bước đổi code không?

Trong Authorization Code flow của RFC 6749, Client thông thường **đưa scope vào authorization request**, còn **token request** đổi code có `grant_type=authorization_code`, `code`, `redirect_uri` khi cần và thông tin xác thực Client/PKCE. **Không mặc định thêm `scope` mới ở token endpoint để nâng quyền của authorization code đã cấp**.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_DEMO&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_DEMO
```

Nếu Client cần quyền khác sau đó, nó phải sử dụng **cơ chế cấp quyền hợp lệ mà AS hỗ trợ**, có thể là một authorization request mới và consent bổ sung. Không đổi grant hoặc sửa chuỗi scope để vượt quyết định cấp quyền cũ.

### Consent không phải là cơ chế duy nhất cho phép scope

Một hệ thống có thể hiển thị màn hình consent, dùng chấp thuận đã lưu hoặc dựa trên chính sách tổ chức đối với Client tin cậy. Nhưng **việc không hiển thị consent không có nghĩa bỏ kiểm soát scope**: AS vẫn cần xác minh Client, chủ thể/grant và quyền đối với tài nguyên.

## 5. Requested scope theo các grant khác

Không phải mọi luồng OAuth dùng cùng endpoint để yêu cầu scope.

| Grant / trường hợp | Scope được yêu cầu ở đâu? | Giới hạn quan trọng |
|---|---|---|
| **Authorization Code + PKCE** | Chủ yếu ở authorization request. | AS quyết định quyền; token request không được tự nâng scope của code. |
| **Client Credentials** | `scope` tùy chọn tại token endpoint. | Chỉ quyền ứng dụng/service được AS cho phép; không giả định có người dùng. |
| **Refresh Token** | `scope` tùy chọn tại token endpoint. | Không được yêu cầu scope vượt phạm vi đã cấp ban đầu theo RFC 6749, mục 6. |
| **Grant mở rộng theo profile** | Theo hợp đồng của AS/profile. | Không suy đoán nơi gửi hoặc ý nghĩa scope ngoài tiêu chuẩn tương ứng. |

### Client Credentials: quyền của ứng dụng

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-service-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

Ở đây `reports:read` là quyền **dịch vụ đang xin**, không nhất thiết có người dùng tương tác. AS xác thực confidential Client và kiểm quyền theo đăng ký/chính sách; RS sau đó vẫn phải kiểm audience, scope và trạng thái opaque token.

Nếu Client Credentials request xin `payments:write` nhưng dịch vụ chỉ được phép `reports:read`, AS phải từ chối hoặc chỉ cấp quyền theo chính sách rõ ràng. Không được cấp đơn thuần vì Client đã gửi chuỗi scope.

### Refresh Token: yêu cầu giảm quyền, không nâng quyền

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_DEMO&scope=orders%3Aread
```

Theo **RFC 6749, mục 6**, scope trong refresh request là **tùy chọn**. Nếu được đưa vào, **không được bao gồm scope nào ngoài phạm vi đã được Resource Owner cấp ban đầu**. Nếu bỏ qua, scope được xử lý tương đương scope đã cấp ban đầu theo quy định, đồng thời vẫn phải thỏa **chính sách hiện tại** của AS.

Ví dụ grant ban đầu có `orders:read orders:write`, Client có thể yêu cầu token mới chỉ có `orders:read` nếu AS hỗ trợ giảm quyền như vậy. Nó **không được xin `payments:admin`** từ refresh token của grant đơn hàng. AS cũng có thể giảm quyền hoặc từ chối nếu chính sách thay đổi, chứ không phải bắt buộc duy trì quyền rộng mãi.

Refresh token cần được bảo vệ như credential nhạy cảm; tùy loại Client và chính sách, AS sử dụng rotation hoặc sender-constraining. **Không gửi refresh token đến Resource Server**.

## 6. Requested scope so với granted scope

Sau khi AS đánh giá yêu cầu, các kết quả có thể xảy ra:

| Requested scope | Chính sách/điều kiện | Kết quả hợp lệ |
|---|---|---|
| `orders:read` | Client/grant được phép đọc. | Cấp `orders:read`. |
| `orders:read orders:write` | Chỉ được phép đọc; AS cho phép cấp hẹp. | Cấp `orders:read` và thông báo theo token response. |
| `orders:write` | Client hoàn toàn không được phép xin quyền này. | Từ chối với lỗi phù hợp, ví dụ `invalid_scope`. |
| Không gửi `scope` | AS có scope mặc định được tài liệu hóa. | Cấp mặc định theo chính sách, hoặc lỗi nếu phải chỉ rõ. |
| `orders:read` cho `payments-api` | Tài nguyên/giới hạn cấp quyền không phù hợp. | Từ chối hoặc xử lý theo hợp đồng AS về resource/audience. |

### Client nhận biết scope thực cấp như thế nào?

Theo **RFC 6749, mục 5.1**, trường `scope` trong phản hồi token **bắt buộc nếu scope được cấp khác scope đã được Client yêu cầu**; nếu giống nhau thì trường này có thể vắng mặt.

Ví dụ AS cấp scope hẹp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Client phải **tôn trọng `scope` thực tế được cấp**. Không dùng `requestedScopes` trong trạng thái giao diện hay log làm bằng chứng có thể gọi một API nhạy cảm. Nếu thiếu quyền cho một chức năng, Client cần hiển thị/điều chỉnh tính năng hoặc thực hiện luồng xin quyền phù hợp.

### Trường hợp AS không cấp bất kỳ scope nào

Hành vi phụ thuộc chính sách và grant; không nên suy ra token có mọi quyền. Một token không có scope, hoặc phản hồi introspection không trả scope, **không phải giấy phép mặc định để truy cập bất kỳ endpoint nào**. Nếu RS yêu cầu `orders:read` nhưng không có bằng chứng đáng tin rằng token sở hữu scope đó, nó phải từ chối.

## 7. Scope được yêu cầu khác audience được yêu cầu

**Scope** nói *Client muốn thực hiện loại hành động nào*; **audience/resource** nói *token sẽ được dùng ở tài nguyên nào*. Đây là hai trục bảo mật độc lập.

| Thuộc tính | Scope | Audience / resource |
|---|---|---|
| Câu hỏi | “Được làm gì?” | “Dùng token ở API nào?” |
| Ví dụ | `orders:read` | `orders-api` hoặc URI tài nguyên cụ thể. |
| Trường trong introspection | `scope` nếu AS cung cấp. | `aud` nếu AS cung cấp. |
| Khi không khớp | RS từ chối thiếu quyền. | RS từ chối token dành cho API khác. |

**RFC 8707 Resource Indicators** định nghĩa tham số `resource` để Client chỉ định tài nguyên muốn truy cập khi AS hỗ trợ. Ví dụ:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Không mặc định rằng tham số `audience` do nhà cung cấp nào đó dùng được mọi AS hiểu. Nếu hệ thống yêu cầu resource indicator, phải tuân thủ định dạng và endpoint/profile được AS hỗ trợ.

Token chỉ có `scope=orders:read` nhưng `aud=["payments-api"]` **không được dùng tại `orders-api`**, dù chuỗi scope có vẻ phù hợp. RS phải kiểm audience độc lập với scope.

## 8. Opaque token và nơi lưu scope được cấp

Với **opaque access token**, chuỗi token thường được sinh ngẫu nhiên bằng CSPRNG; claims không tự hiện diện dưới dạng có thể đọc hoặc xác minh trực tiếp từ token. AS có thể lưu metadata:

```json
{
  "token_lookup_digest": "HMAC_DEMO_LOOKUP",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "grant_id": "grant-demo-456",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2030-01-01T00:00:00Z",
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked": false
}
```

Đây là **mô hình lưu trữ phía AS**, không phải nội dung chuỗi opaque token và không phải schema bắt buộc của OAuth 2.0. AS có thể sử dụng SQL, key-value hoặc kho trạng thái khác miễn RS có thể xác minh qua nguồn có thẩm quyền.

Khi Client dùng token:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_TOKEN
```

RS gửi token tới introspection endpoint của AS qua HTTPS, có xác thực RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_RANDOM_TOKEN&token_type_hint=access_token
```

AS có thể trả metadata về **scope đã cấp**:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Trong RFC 7662, **`active` là trường bắt buộc**; `scope`, `aud`, `exp` và các metadata khác **tùy chọn theo giao thức**, dù hợp đồng AS–RS có thể yêu cầu chúng. RS không được giải mã `opa_...` như JWT hoặc hỏi Client “bạn đã xin scope gì?” để thay thế nguồn AS.

**Sự khác biệt quan trọng:** dữ liệu `scopes` trong ví dụ bản ghi nội bộ có thể được AS lưu như mảng cho tiện quản lý, nhưng **`scope` trong introspection response RFC 7662 là chuỗi các scope phân cách bằng dấu cách**, không phải JSON array chuẩn.

## 9. RS kiểm tra scope được cấp như thế nào?

Một API đơn hàng có thể đặt chính sách:

| Endpoint | Scope bắt buộc | Kiểm tra thêm |
|---|---|---|
| `GET /orders` | `orders:read` | Chỉ thấy đơn hàng thuộc tenant được phép. |
| `GET /orders/{id}` | `orders:read` | Kiểm quyền với đơn hàng cụ thể. |
| `POST /orders` | `orders:write` | Kiểm hạn mức/tổ chức/quy trình nghiệp vụ. |
| `POST /orders/{id}/export` | `orders:export` | Kiểm quyền xuất dữ liệu nhạy cảm. |

RS phải chỉ chấp nhận scope **được AS xác nhận trong dữ liệu đáng tin**, so khớp chính xác tên token. Dùng phép tìm substring là không an toàn:

```typescript
const grantedScopeText = "orders:read-all";

// SAI: "orders:read-all" chứa chuỗi con "orders:read".
const unsafe = grantedScopeText.includes("orders:read"); // true

// ĐÚNG: so sánh token scope đầy đủ theo quy tắc chuỗi chuẩn.
const grantedSet = new Set(grantedScopeText.split(" "));
const allowed = grantedSet.has("orders:read"); // false
```

Ví dụ đơn giản trên chỉ mô tả cách so khớp; middleware thực tế còn phải kiểm **định dạng chuỗi scope**, loại token, `active`, audience, issuer/tenant, thời hạn và quyền nghiệp vụ.

### Mã giả chuỗi kiểm tra đầy đủ

```text
function can_read_order(request, order_id):
    token = extract_single_bearer_token(request)
    if token missing_or_malformed:
        return 401

    info = trusted_introspection_or_valid_permitted_cache(token)
    if info unavailable_or_untrusted:
        return 503                    # Không biết token có hợp lệ hay không
    if info.active is not boolean_true:
        return 401
    if not matches_expected_audience(info.aud, "orders-api"):
        return 401
    if time_claims_not_valid(info):
        return 401
    if not exact_scope_present(info.scope, "orders:read"):
        return 403
    if not sender_binding_valid_if_required(request, info):
        return 401
    if not subject_allowed_to_read_order(info.sub, order_id):
        return 403

    return order_data(order_id)
```

Nếu `scope` thiếu/sai kiểu mà endpoint yêu cầu `orders:read`, RS **không được tự cấp quyền**. Một phản hồi introspection có thể đúng RFC 7662 dù không có `scope`, nhưng **hợp đồng bảo mật của API** có thể yêu cầu trường này để xử lý request.

**`active: true` không bảo đảm scope đủ.** Cần phân biệt token còn hoạt động với quyền được phép trên từng thao tác.

## 10. Lỗi khi Client yêu cầu scope

Một số tình huống lỗi thông dụng:

| Tình huống | Hệ quả/loại lỗi điển hình | Cách khắc phục |
|---|---|---|
| Client xin scope không nhận biết hoặc vượt quyền. | `invalid_scope` tại endpoint phù hợp hoặc AS cấp hẹp theo chính sách. | Sửa scope được phép và hiển thị quyền thực cấp. |
| Scope sai định dạng, tham số trùng hoặc request thiếu dữ liệu bắt buộc. | `invalid_request`. | Định dạng/encode đúng; không lặp tham số mơ hồ. |
| Client không được dùng grant type đang gọi. | `unauthorized_client` hoặc lỗi grant theo endpoint. | Sửa đăng ký/loại grant. |
| Client Credentials xin scope của người dùng không được phép. | AS từ chối/giảm theo chính sách. | Chỉ xin quyền dịch vụ đã đăng ký. |
| Refresh token xin scope chưa được cấp trước đó. | Token endpoint từ chối, thường `invalid_scope`. | Không nâng scope qua refresh; dùng grant mới khi phù hợp. |
| AS phát opaque token có scope hẹp nhưng Client dùng scope cũ để gọi API. | RS có thể trả 403 vì thiếu scope. | Client đọc granted scope, điều chỉnh tính năng hoặc xin quyền hợp lệ. |
| Token active nhưng sai audience. | RS từ chối token cho API khác. | Yêu cầu token dành đúng resource theo hợp đồng AS. |
| Introspection timeout/lỗi hạ tầng. | RS chưa xác minh được quyền. | Fail closed, xử lý lỗi phụ thuộc; không dùng requested scope thay bằng chứng. |

### Khác nhau giữa authorization endpoint và token endpoint

Ở **authorization endpoint**, lỗi `invalid_scope` có thể được trả qua redirect **chỉ khi redirect URI được xác minh hợp lệ và an toàn**; nếu URI không hợp lệ, AS không được redirect tới một đích tùy ý. Trong **token endpoint**, `invalid_scope` là một trong các lỗi RFC 6749 mục 5.2, thường đi cùng JSON lỗi và HTTP 400.

Ví dụ token endpoint từ chối yêu cầu:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_scope"
}
```

Client cần xử lý **mã lỗi** theo giao thức/hợp đồng AS, không dựa vào chuỗi mô tả tùy ý để tự động xin những quyền rộng hơn.

## 11. Nguyên tắc thiết kế requested scope an toàn

### 11.1. Xin đúng quyền cần thiết tại thời điểm cần thiết

Tránh xin `orders:write orders:export` cho một màn hình chỉ hiển thị danh sách đơn hàng. Scope rộng làm tăng phạm vi thiệt hại nếu token bị lộ hoặc Client có lỗi. Khi ứng dụng triển khai các tính năng nhạy cảm, có thể xin **quyền tăng thêm theo luồng AS hỗ trợ**, thay vì luôn cấp quyền cao nhất ngay từ đầu.

### 11.2. Có bảng ánh xạ chức năng → scope rõ ràng

Ví dụ cấu hình Client:

```typescript
const requestedScopes = {
  orderList: ["orders:read"],
  orderEditor: ["orders:read", "orders:write"],
  orderExport: ["orders:read", "orders:export"]
} as const;

function makeScopeString(
  feature: keyof typeof requestedScopes
): string {
  return [...new Set(requestedScopes[feature])].join(" ");
}

// makeScopeString("orderList") === "orders:read"
```

Mã chỉ minh họa **cách Client chuẩn bị requested scope từ cấu hình tin cậy**. Nó không cấp quyền: AS vẫn phải phê duyệt, RS vẫn phải kiểm granted scope. Với ứng dụng nhiều tenant, danh sách scope được phép còn phụ thuộc vào ràng buộc tenant và chính sách.

### 11.3. Bảo vệ OAuth flow trước khi nói đến scope

Scope được yêu cầu dù đúng vẫn không giúp bảo vệ code bị chặn hoặc callback bị giả mạo. Với Authorization Code, Client cần **PKCE S256**, quản lý `state`/giao dịch theo profile, redirect URI được đăng ký, TLS, xác thực confidential Client khi cần và issuer binding ở hệ thống nhiều AS.

**Không nhúng client secret vào SPA/mobile** và không đưa bearer token vào URL/log. Scope tối thiểu chỉ là một trong nhiều lớp giảm rủi ro.

### 11.4. Ghi nhận requested và granted scope riêng biệt

Để phân tích sự cố hoặc cấp quyền thiếu, AS/Client có thể ghi **danh sách requested scope và granted scope** trong log có phân quyền, không cần ghi raw access token. Điều này giúp điều tra vì sao Client xin `orders:write` nhưng được cấp `orders:read`.

Trong hệ thống nhiều API, cần ghi thêm **issuer, Client, resource/tenant và mã quyết định** theo mức tối thiểu cần thiết. Không tiết lộ thông tin nhạy cảm của người dùng, code, refresh token hay bearer token qua telemetry.

## 12. Thu hồi, caching và khả năng chịu lỗi tác động thế nào?

### Scope của token đang lưu có tự đổi khi chính sách thay đổi không?

Không mặc định. Khi AS đã phát opaque token gắn `orders:write`, việc quản trị viên giảm vai trò người dùng có thể:

1. Chỉ ảnh hưởng **token phát hành mới**.
2. Kích hoạt **thu hồi** token/grant đang tồn tại.
3. Khiến AS đánh giá lại chính sách ở introspection và trả `active: false` hoặc metadata phù hợp, nếu kiến trúc được thiết kế như vậy.

RS phải hiểu hợp đồng trạng thái quyền của AS; không cho rằng mọi thay đổi cấp quyền đều tự động phản ánh tức thì trong token đang sử dụng.

### Cache introspection có thể giữ quyền cũ

Nếu RS cache `active: true` và `scope=orders:write` trong 30 giây, sau đó AS thu hồi token do quyền thay đổi, RS có thể tiếp tục dựa vào cache trong khoảng TTL nếu chưa nhận invalidation. Đó là **độ trễ thu hồi** cần được đánh giá và kiểm thử.

Khi AS cho phép cache, TTL cần hữu hạn, không vượt hạn token và tôn trọng các chỉ thị như `Cache-Control: no-store`. Nếu thiếu `exp`, không tự cache vô hạn. Nếu API nhạy cảm, giảm TTL hoặc dùng introspection liên tục/cơ chế invalidation đáng tin cậy.

### Khi AS không sẵn sàng

Introspection timeout không phải bằng chứng token đang active, cũng không phải lý do để lấy **requested scope** mà Client đang giữ rồi cho qua. RS phải **fail closed** khi không có bằng chứng còn hạn và đáng tin; có thể dùng kết quả cache còn hiệu lực và được chính sách cho phép, hoặc trả lỗi dịch vụ như HTTP 503 khi không thể xác minh.

## 13. Kiểm thử và tình huống tự đánh giá

Giả sử `orders-api` bảo vệ `GET /orders` bằng `orders:read` và `POST /orders` bằng `orders:write`.

| Tình huống | Kết quả đúng |
|---|---|
| Client request `orders:read`; AS cấp đúng scope; token active, audience đúng. | GET có thể được phép sau kiểm tra nghiệp vụ. |
| Client request `orders:read orders:write`; AS chỉ cấp `orders:read`. | GET có thể được phép; POST phải bị từ chối vì thiếu `orders:write`. |
| Client request `orders:write` nhưng không được quyền. | AS từ chối/giảm quyền theo chính sách; không được tự cấp vì yêu cầu đã gửi. |
| Client Credentials request `reports:read`. | AS kiểm quyền dịch vụ; không giả định có người dùng. |
| Refresh request xin scope mới ngoài grant ban đầu. | AS không được mở rộng quyền theo cách này. |
| Token `active: true`, scope đúng nhưng audience là `payments-api`. | `orders-api` từ chối do sai audience. |
| Token `active: true`, có `orders:read-all` nhưng không có `orders:read`. | Không tự coi đủ scope đọc. |
| Introspection `active: true` nhưng thiếu `scope` cho endpoint cần scope. | Không cấp quyền nếu thiếu bằng chứng phù hợp hợp đồng. |
| Token `active: false` dù có metadata scope cũ. | Từ chối token. |
| AS timeout, cache cũ hết TTL. | Fail closed; không dùng requested scope thay thế. |

### Câu hỏi tự kiểm tra

**1. Client request `orders:read orders:write` thì RS có được coi token có cả hai quyền không?**  
Không. AS có thể chỉ cấp một phần hoặc từ chối. RS phải tin **granted scope** do AS xác nhận.

**2. Một public Client có thể xin `admin` bằng cách thêm `scope=admin` không?**  
Nó có thể gửi chuỗi yêu cầu đó, nhưng **AS phải kiểm chính sách**; việc khai báo không tạo quyền.

**3. Trong Authorization Code, Client có được thêm scope mới khi đổi code sang token?**  
Không mặc định. Scope thường được yêu cầu trong authorization request; nâng quyền cần một luồng hợp lệ do AS hỗ trợ.

**4. Refresh token có thể xin scope rộng hơn grant ban đầu không?**  
Không, theo RFC 6749. Refresh scope nếu được chỉ định không được mở rộng ngoài phạm vi đã cấp ban đầu.

**5. Scope đúng nhưng audience sai có được RS chấp nhận không?**  
Không. Audience và scope là hai ràng buộc độc lập.

**6. Vì sao `active: true` vẫn có thể bị API trả HTTP 403?**  
Vì token có thể thiếu required scope hoặc chủ thể không có quyền trên tài nguyên nghiệp vụ.

## 14. Ghi nhớ

- **Requested scope là quyền Client đề xuất; granted scope là quyền AS thật sự cấp.** Không bao giờ dùng yêu cầu do Client tự khai làm bằng chứng phân quyền.
- Theo **RFC 6749**, `scope` là chuỗi các scope-token **phân cách bằng dấu cách ASCII**, phân biệt hoa/thường; các tên scope không tự mang quan hệ phân cấp.
- **Authorization Code + PKCE** thường yêu cầu scope ở authorization endpoint; **Client Credentials** và **Refresh Token** có thể yêu cầu scope tại token endpoint theo grant tương ứng.
- **Refresh Token không được mở rộng scope** vượt quyền đã cấp ban đầu; nếu Client cần quyền mới, phải qua cơ chế ủy quyền hợp lệ.
- Với **opaque access token**, AS lưu metadata quyền; **RS introspect** để kiểm `active`, `scope`, `aud` và thời hạn, rồi kiểm quyền trên từng đối tượng.
- **Scope khác audience**, và **active không đồng nghĩa có đủ scope**. Không suy ra toàn quyền khi metadata thiếu.
- Thiết kế theo **least privilege**, bảo vệ bearer token, kiểm soát cache/thu hồi và **fail closed** khi không thể xác minh token.

### Tài liệu tiêu chuẩn

- [RFC 6749 `3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6749 `5.1 — Successful Token Response](https://www.rfc-editor.org/rfc/rfc6749#section-5.1)
- [RFC 6749 `6 — Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
