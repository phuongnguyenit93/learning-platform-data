# Không phụ thuộc format nội bộ

## 1. Opaque token độc lập với format nội bộ nghĩa là gì?

Trong OAuth 2.0, **access token** là thông tin client trình cho **Resource Server (RS)** để yêu cầu quyền truy cập. **Opaque access token** là token mà bên sử dụng **không cần và không được dựa vào cấu trúc bên trong chuỗi** để suy ra trạng thái hay quyền truy cập. Chuỗi token đóng vai trò một credential, còn cách tạo, lưu, mã hóa hay tra cứu nó thuộc trách nhiệm của **Authorization Server (AS)** hoặc một cơ chế xác minh đã được hai phía thống nhất.

Ví dụ về một access token *minh họa, không có giá trị thực*:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer f1BC26m...nK9x
~~~

Orders API không được đoán người dùng, scope, audience hay ngày hết hạn từ độ dài, dấu phân cách, tiền tố hoặc chuỗi ký tự. Nó cần **xác minh token** bằng phương thức tin cậy; với opaque token trong module này, cách phổ biến là gọi **OAuth 2.0 Token Introspection (RFC 7662)** tới AS.

**“Không phụ thuộc format nội bộ” không có nghĩa token không có format ở mọi tầng.** OAuth 2.0 vẫn quy định cách trao đổi access token trong các response và cách dùng bearer token trong HTTP. Điều độc lập là **client và RS không bị buộc phải hiểu quy tắc mã hóa, schema dữ liệu, thuật toán tạo handle hay khóa tra cứu nội bộ của AS**.

Bài thuộc chương **Định dạng opaque token**, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu là thiết kế ranh giới giao thức ổn định khi hệ thống cần thay đổi cách phát hành và lưu opaque token, quản lý scope/audience, thời hạn, thu hồi và tính sẵn sàng của introspection.

## 2. Ba tầng cần tách biệt

Khi thiết kế một hệ thống token, hãy tách ba tầng:

| Tầng | Bên sở hữu | Hợp đồng mà bên khác cần biết | Chi tiết cần giấu khỏi bên sử dụng |
| --- | --- | --- | --- |
| **Token trên đường truyền** | AS phát hành; client lưu và trình | Trường `access_token`, `token_type`, cách sử dụng qua HTTPS/Bearer, thời hạn sử dụng được công bố | Cách chuỗi token được tạo, giải mã hoặc liên kết tới DB |
| **Trạng thái nội bộ token** | AS/Token Store | Không cần cho client hoặc RS truy cập trực tiếp | Khóa tra cứu, bảng dữ liệu, phiên bản schema, khóa bí mật, chiến lược thu hồi |
| **Kết quả xác minh token** | AS cung cấp qua endpoint tin cậy | `active`, các metadata mà RS được phép nhận và cần kiểm tra | Schema/thuật toán token store, chi tiết triển khai dịch vụ |

~~~mermaid
flowchart LR
    C[OAuth Client] -->|Bearer: chuỗi opaque| RS[Resource Server]
    RS -->|Introspection: token + xác thực RS| AS[Authorization Server]
    AS <--> TS[(Token Store nội bộ)]
    AS -->|active, scope, aud, exp...| RS
    RS -->|Kiểm tra quyền API và dữ liệu| B[(Tài nguyên)]
~~~

AS có thể đổi cách sinh handle, đổi khóa HMAC, nâng cấp database hoặc chia nhỏ Token Store. Client và RS **không cần đổi logic phân tích chuỗi** nếu các hợp đồng OAuth, token response, introspection và chính sách kiểm tra vẫn tương thích.

Độc lập format là **ràng buộc thiết kế giao diện**, không phải lời hứa rằng AS có thể đổi mọi thứ mà không có ảnh hưởng. Đổi endpoint, định dạng response introspection, audience, scope hay cách RS xác thực vẫn là đổi hợp đồng và phải được phối hợp.

## 3. Những giả định về chuỗi token gây phụ thuộc ngầm

Giả sử phiên bản đầu tiên của AS phát hành chuỗi có dạng:

~~~text
ot_v1_7Lx5h0Yd8...example
~~~

Một client hoặc RS có thể vô tình viết logic như sau:

~~~text
if access_token.startsWith("ot_v1_"):
    trust_token()

user_id = access_token.split("_")[2]
expires = decode_first_8_bytes(access_token)
if access_token.length != 64:
    reject()
~~~

Những cách trên đều sai vì đã biến **chi tiết triển khai của AS** thành **giao thức không được công bố**. Hệ quả:

1. AS đổi cách tạo token thì client hoặc RS hỏng dù token mới hoàn toàn hợp lệ.
2. Token giả có hình dạng giống token thật có thể vượt qua bước kiểm tra sai.
3. Quyền và trạng thái đã thu hồi không được xác minh.
4. Token phục vụ một API khác có thể bị chấp nhận nếu chỉ dựa vào prefix.
5. Thông tin nội bộ có thể rò rỉ nếu token bị nhét user ID, tenant hay thời gian dưới dạng dễ đoán.

Cách đúng là:

~~~text
token = read_bearer_token(request)
verified = introspect_with_trusted_as(token)

if verified.active != true:
    reject_token()
else:
    enforce_expected_issuer_audience_and_expiry(verified)
    enforce_required_scope(verified.scope)
    enforce_business_permission(verified.subject_or_client)
~~~

**Chỉ kiểm tra cú pháp HTTP không xác thực token.** Hệ thống có thể giới hạn kích thước và từ chối header sai định dạng để chống lạm dụng, nhưng không suy ra mức tin cậy hay quyền từ độ dài và dấu phân cách của opaque token.

## 4. AS có thể chọn nhiều cách triển khai format nội bộ

OAuth 2.0 **không bắt buộc opaque token phải có một cấu trúc duy nhất**. Một số phương án triển khai:

| Phương án | Token được trình ra ngoài | AS xác minh như thế nào? | Đánh đổi |
| --- | --- | --- | --- |
| **Reference token ngẫu nhiên** | Chuỗi ngẫu nhiên khó đoán | Tra cứu Token Store bằng chỉ mục an toàn, kiểm tra trạng thái | Thu hồi tập trung thuận tiện; cần Token Store sẵn sàng |
| **Handle có version/prefix** | Chuỗi khó đoán kèm dấu nhận diện nội bộ | AS chọn parser/namespace đúng phiên bản rồi tra cứu | Hỗ trợ di trú; không để prefix trở thành bằng chứng quyền |
| **Token mã hóa do AS kiểm soát** | Chuỗi ciphertext/encoding theo format riêng | AS giải mã/xác thực mật mã rồi kiểm tra chính sách, trạng thái | Cần quản lý khóa, chống replay và cơ chế thu hồi nếu có |
| **Token nội bộ có cấu trúc nhưng RS chỉ introspect** | Chuỗi RS không diễn giải | AS tự hiểu format, trả metadata qua introspection | Giữ RS độc lập; AS vẫn cần quản lý tương thích nội bộ |

Khái niệm **opaque** được nhìn từ phía bên nhận: **RS không cần hiểu nội dung của token**. Một chuỗi trông giống JWT vẫn có thể được **xử lý như một opaque credential** nếu hợp đồng AS–RS quy định RS không tự phân tích nó mà chỉ tin kết quả xác minh. Ngược lại, JWT access token có chữ ký và profile rõ ràng thường được RS tự kiểm tra chữ ký và claim.

Không nên nhầm *opaque* với *được mã hóa*. Một chuỗi ngẫu nhiên không có payload để giải mã; một token mã hóa có payload nhưng chỉ bên giữ khóa mới đọc được. Cả hai vẫn có thể cần theo dõi thu hồi và áp dụng audience/scope.

### Ví dụ: reference token với chỉ mục HMAC

AS có thể thực hiện mã giả:

~~~text
token_bytes = CSPRNG(32 bytes)
token_text = BASE64URL_NO_PADDING(token_bytes)
token_index = HMAC_SHA256(as_lookup_key, token_text)

TokenStore[token_index] = {
    token_format_version: 2,
    client_id: "orders-web",
    subject_id: "user-42",
    granted_scopes: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: current_time,
    expires_at: current_time + 900 seconds,
    revoked_at: null
}

return token_text
~~~

Đây là **mã giả**, không phải cấu trúc chuẩn của OAuth 2.0. CSPRNG sinh 32 byte có khoảng **256 bit entropy** khi tạo đúng cách; Base64url chỉ là **encoding để vận chuyển byte**, không phải mã hóa giữ bí mật. HMAC của token có thể giảm nhu cầu lưu bearer token dạng plaintext trong cơ sở dữ liệu. Khóa HMAC phải được bảo vệ, có chính sách rotation và không đưa vào log.

Nếu AS đổi từ DB quan hệ sang key-value store hoặc sửa schema bản ghi, các trường hợp sử dụng bên ngoài vẫn là:

~~~http
Authorization: Bearer <access-token>
~~~

và introspection vẫn cung cấp metadata theo hợp đồng. Bản ghi có thể có `token_format_version` nội bộ; **client và RS không cần quan tâm field đó**.

## 5. Format nội bộ không quyết định hiệu lực token

Hình dạng một chuỗi không thể khẳng định:

- Token còn hạn hay đã hết hạn.
- Token đã bị thu hồi chưa.
- Token được cấp cho client nào, subject nào.
- Token thuộc audience nào, có scope gì.
- Token có bị vô hiệu hóa khi client/grant bị khóa không.
- Token là Bearer hay ràng buộc bên gửi theo mTLS/DPoP.

Những dữ kiện này là **trạng thái hoặc metadata được AS xác nhận**, và một phần có thể thay đổi sau phát hành. Với reference token, có thể biểu diễn vòng đời:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Phát hành token
    Active --> Expired: Đạt expires_at
    Active --> Revoked: AS thu hồi
    Active --> Disabled: Grant/client bị vô hiệu
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

Đổi format từ `v1` sang `v2` không làm token `v1` tự mất hiệu lực nếu nó chưa hết hạn/chưa bị thu hồi. Ngược lại, một token mới có format `v2` vẫn có thể là token không hợp lệ nếu bị giả mạo, không tồn tại hoặc sai audience.

Do đó, **kiểm tra token không phải hoạt động parse chuỗi**. Đó là quyết định dựa trên nguồn tin cậy và chính sách của AS/RS.

## 6. Hợp đồng ổn định ở token endpoint

Theo OAuth 2.0, client thường nhận access token thông qua token endpoint sau khi grant hợp lệ (Authorization Code + PKCE, Client Credentials hoặc refresh token, tùy ngữ cảnh).

Phản hồi ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "0tb8...illustrative-random-handle",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Các giá trị trên chỉ để minh họa. Trong phản hồi theo RFC 6749:

- `access_token` và `token_type` là thành phần chính; client dùng token theo token type tương ứng.
- `expires_in` cho biết thời gian sống tính bằng giây khi được cung cấp.
- `scope` cho biết quyền được cấp khi khác scope đã yêu cầu; cách diễn giải khi vắng mặt phải theo quy tắc OAuth và hợp đồng grant.
- Response chứa token cần các biện pháp chống cache phù hợp, như `Cache-Control: no-store`.

Client nên xem `access_token` là **chuỗi không thể diễn giải**: giữ nguyên byte/ký tự theo giá trị được cấp, không chuyển chữ hoa/thường, cắt bớt, decode để đọc claim hoặc bỏ prefix, không giả định một độ dài cố định. Nếu sử dụng JSON và HTTP, để thư viện OAuth/Bearer xử lý encoding và gửi token theo chuẩn.

**Hợp đồng ổn định** cho phép AS chuyển từ token ngẫu nhiên 32 byte sang thiết kế khác mà client không cần sửa code parse. AS vẫn phải bảo đảm token mới có đủ tính khó đoán, thời hạn và các thuộc tính bảo mật như trước, và phù hợp đường truyền/token type đã công bố.

## 7. Hợp đồng ổn định ở introspection endpoint

RS dùng opaque token thường phải hỏi AS về hiệu lực qua **RFC 7662 Token Introspection**. RS kết nối đến **endpoint đã cấu hình tin cậy** qua TLS, dùng credential của RS hoặc phương thức xác thực caller được AS chấp nhận.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` là gợi ý tùy chọn. Nó **không xác minh format, trạng thái hoặc quyền**. AS phải tự phân biệt token nó quản lý, xác thực/ủy quyền RS được truy vấn token đó và kiểm tra trạng thái.

Phản hồi minh họa khi token hợp lệ:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Trong RFC 7662, `active` là **Boolean bắt buộc** của phản hồi introspection thành công; các trường còn lại là **tùy chọn theo chuẩn**, được trả khi phù hợp và AS cho phép tiết lộ. Nếu RS cần `aud`, `scope` hoặc `iss` để thực thi chính sách, AS–RS phải thống nhất chúng là metadata **bắt buộc trong hợp đồng tích hợp**. `scope` là chuỗi các scope phân tách bằng dấu cách; `aud` có thể là chuỗi hoặc mảng; các thời gian như `exp` là Unix timestamp tính bằng giây.

Với token không hoạt động, đã hết hạn, bị thu hồi, không tồn tại hoặc không được phép tiết lộ trạng thái cho caller, AS có thể trả:

~~~json
{"active": false}
~~~

**HTTP 200 không có nghĩa token hợp lệ:** `active:false` thường vẫn được trả cùng HTTP 200 cho yêu cầu introspection được xử lý thành công. Timeout, lỗi TLS, lỗi xác thực RS, 5xx hoặc JSON lỗi là **sự cố xác minh**, không được tự chuyển thành `active:true`.

Nếu AS đổi format nội bộ, RS vẫn thực hiện:

~~~text
call introspection(token)
require active == true
require expected_issuer_and_audience
require required_scope
require not_expired
require caller_has_business_permission
~~~

RS **không cần biết** AS dùng bảng nào, digest nào, token có prefix gì hay khóa giải mã được xoay ra sao. Đó là lợi ích chính của độc lập format.

## 8. Resource Server tuyệt đối không suy ra quyền từ format

RS cần xây dựng **token acceptance policy** trước khi tạo authentication:

| Kiểm tra | Dữ liệu tin cậy sử dụng | Nếu sai |
| --- | --- | --- |
| **Nguồn xác minh** | AS/introspection endpoint được cấu hình, TLS và quyền RS | Không chấp nhận |
| **Hiệu lực** | `active === true` trong phản hồi hợp lệ | Không chấp nhận token |
| **Audience** | `aud` hoặc cơ chế ràng buộc audience đã thống nhất | Token API khác không được chấp nhận |
| **Issuer/tenant** | AS tin cậy và issuer theo hợp đồng | Không chấp nhận token của ngữ cảnh khác |
| **Thời gian** | `exp`, `nbf` nếu được cung cấp, chính sách đồng hồ | Không chấp nhận khi vi phạm |
| **Scope** | `scope` thực tế do AS xác nhận | Không cấp quyền không có trong scope |
| **Người gọi** | `sub`/`client_id` và metadata tin cậy thích hợp với grant | Không tự bịa user principal |
| **Quyền trên dữ liệu** | Quy tắc nghiệp vụ/ACL của RS | Từ chối truy cập bản ghi không được phép |

Ví dụ: token `A` có `active:true`, `scope=orders.read` nhưng `aud=https://api.example.com/payments`. Orders API **phải từ chối** dù token do cùng AS phát hành và có một scope trùng tên. Nếu token hợp lệ và đúng audience nhưng thiếu scope cần cho endpoint, RS thường trả **403 Forbidden**; token không hợp lệ thường trả **401 Unauthorized**.

Quy tắc **chỉ tin scope đã được xác minh** giúp AS thay đổi format mà không làm đổi quyền. Một mã `user-42` trong chuỗi token (nếu nhìn thấy) không đủ để tạo `UserPrincipal("user-42")`; principal chỉ được tạo từ nguồn đã kiểm tra tin cậy.

## 9. Không phụ thuộc format không đồng nghĩa không phụ thuộc AS

Opaque reference token thường tạo phụ thuộc vào **Token Store và đường xác minh**:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant AS as Authorization Server
    participant DB as Token Store
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect + credential RS
    AS->>DB: Tra cứu token và trạng thái
    DB-->>AS: Metadata + revoked/expires
    AS-->>RS: active, scope, aud, exp
    RS->>RS: Xác minh chính sách và quyền dữ liệu
    RS-->>C: 200 / 401 / 403
~~~

Việc AS đổi database hoặc format token có thể ảnh hưởng độ trễ, tính nhất quán, tỷ lệ `active:false` và độ sẵn sàng dù API response không đổi. Do đó, độc lập format ở client/RS **không loại bỏ trách nhiệm vận hành và giám sát**.

Các trường hợp đặc biệt cần xem xét:

- **Token vừa được phát hành** ở vùng A nhưng introspection dùng replica vùng B chưa thấy bản ghi: có thể bị trả `active:false` tạm thời.
- **Token vừa bị thu hồi** nhưng RS có cache `active:true`: RS có thể tiếp tục chấp nhận trong thời gian cache hợp lệ.
- **AS bị lỗi**: nếu không có cache tin cậy còn hạn, RS không thể suy ra token hợp lệ từ format.
- **Thay đổi khóa tra cứu/khóa mã hóa**: AS cần đọc được token còn hạn theo chính sách, hoặc thu hồi/giảm hạn dùng có chủ đích và thông báo ảnh hưởng nếu thay đổi contract.

Một thiết kế an toàn phải giải quyết đồng thời **tính đúng đắn của quyết định bảo mật** và **khả năng chịu lỗi** của dịch vụ xác minh.

## 10. Đổi format nội bộ mà không đổi client hoặc Resource Server

Giả sử AS ban đầu tạo token dạng `v1` bằng chuỗi ngẫu nhiên và lưu trong database quan hệ. Đội vận hành muốn chuyển sang cấu trúc `v2` có cách đánh chỉ mục khác và Token Store mới.

**Mục tiêu:** người dùng không bị đăng xuất bất ngờ, client vẫn gửi Bearer token, RS vẫn introspect, scope/audience và hành vi thu hồi không suy giảm.

### Quy trình chuyển đổi có kiểm soát

1. **Đóng băng hợp đồng bên ngoài:** địa chỉ endpoint, token response, phương thức xác thực, `active`, scope, audience, thời gian và quy tắc lỗi vẫn được mô tả rõ.
2. **Dạy AS hiểu token đang tồn tại:** triển khai đường kiểm tra/tra cứu `v1` và `v2` tại AS trước khi bắt đầu phát hành `v2`, nếu muốn hỗ trợ token `v1` đến khi hết hạn.
3. **Phát hành token mới bằng format mới:** bắt đầu cấp `v2` cho một nhóm client hoặc tỷ lệ lưu lượng nhỏ; chỉ AS biết cách nhận diện/tra cứu format.
4. **Theo dõi introspection và quyền:** kiểm tra `active`, `scope`, `aud`, `exp`, tỷ lệ lỗi, latency và độ trễ thu hồi tương đương theo từng định dạng.
5. **Hết hạn/thanh lý token cũ:** chỉ gỡ hỗ trợ `v1` khi mọi token `v1` cần tiếp tục hợp lệ đã hết hạn hoặc đã được thu hồi theo kế hoạch.
6. **Xóa đường xử lý cũ có kiểm soát:** sau khi hết cửa sổ tương thích và xác minh không còn phụ thuộc, dọn khóa/schema cũ theo quy trình bảo mật.

~~~mermaid
flowchart TD
    T[Token đến AS qua introspection] --> V{AS nhận biết format?}
    V -->|v1 được hỗ trợ| L1[Tra cứu v1]
    V -->|v2 được hỗ trợ| L2[Tra cứu v2]
    V -->|Không được hỗ trợ| N[active: false theo chính sách]
    L1 --> C[Kiểm tra tồn tại / hạn dùng / thu hồi / quyền caller]
    L2 --> C
    C --> R[Trả metadata introspection theo cùng hợp đồng]
~~~

Hình trên chỉ mô tả phân luồng **bên trong AS**. Nếu AS dùng prefix để định tuyến version, prefix đó **không phải bằng chứng token hợp lệ**: cả `v1` và `v2` vẫn phải vượt qua kiểm tra tồn tại, mật mã, thời hạn, thu hồi và chính sách. Không để prefix do client kiểm soát gây truy vấn ngoài miền tin cậy hoặc chọn bộ xác minh yếu hơn.

### Chứng minh client và RS không phụ thuộc format

Trước và sau chuyển đổi:

~~~text
# Client:
access_token = token_response.access_token
call_api("Authorization: Bearer " + access_token)

# Resource Server:
introspection = trusted_as.introspect(access_token)
check_active_audience_scope_exp_and_business_policy(introspection)
~~~

Đây là **mã giả**. Hai thành phần không dùng `startsWith("v1")`, `split(".")` hay đọc metadata từ nội dung token. Nếu cần thêm scope hoặc audience mới, thay đổi đó phải được quản lý như **thay đổi chính sách/hợp đồng**, không ngụy trang thành thay đổi format.

## 11. Chuyển đổi format và vòng đời refresh token

Access token và refresh token phục vụ mục đích khác nhau. Khi AS đổi format access token:

- Client có thể tiếp tục sử dụng **refresh token** theo grant/chính sách hiện có, nếu nó vẫn hợp lệ và AS vẫn hỗ trợ.
- AS có thể cấp **access token mới** theo format `v2` trong lần refresh, trong khi access token `v1` vẫn còn hiệu lực đến hạn.
- Nếu AS đồng thời đổi format **refresh token**, cần kế hoạch tương thích và chống replay riêng: client binding, rotation, token family và xử lý refresh token cũ.
- Thu hồi credential hoặc đổi format không tự làm mọi token đang lưu tại client biến mất; phải quản lý trạng thái/TTL/thu hồi rõ ràng.

Ví dụ:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    Note over C,AS: Trước migration: AS cấp access token v1
    C->>RS: Bearer v1
    RS->>AS: Introspect v1
    AS-->>RS: active true + metadata
    Note over C,AS: Sau bật issuance v2
    C->>AS: Refresh token grant hợp lệ
    AS-->>C: Access token v2
    C->>RS: Bearer v2
    RS->>AS: Introspect v2
    AS-->>RS: active true + cùng hợp đồng metadata
~~~

Không yêu cầu RS biết token `v1` hay `v2` để xác thực. Cần kiểm thử cả token cũ còn hạn, token mới, token đã hết hạn và token bị thu hồi.

## 12. Format độc lập và bảo mật riêng tư

Opaque token giúp giảm phụ thuộc của client/RS vào claim có thể đọc trực tiếp, nhưng **không tự bảo đảm token an toàn hoặc ẩn danh**.

| Yếu tố | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Token dự đoán được** | Kẻ tấn công đoán handle để truy cập API | CSPRNG, entropy đủ mạnh, không dùng ID tăng dần hay timestamp đơn lẻ |
| **Token bị lộ** | Bearer token còn hiệu lực có thể bị dùng dù không thể decode | HTTPS, hạn dùng phù hợp, giới hạn scope/audience, thu hồi, sender-constraining nếu hỗ trợ |
| **Log token nguyên bản** | Người có quyền xem log có thể tái sử dụng credential | Loại bỏ/che `Authorization`, không ghi toàn bộ token |
| **Introspection trả metadata dư thừa** | RS hoặc log nhận thông tin riêng tư không cần thiết | AS xác thực và phân quyền RS; chỉ trả trường cần thiết |
| **Token ổn định xuyên API** | Các bên có token hoặc fingerprint có thể liên kết hoạt động | Audience riêng, hạn chế dùng chung token, quản lý lưu trữ/log |
| **Token Store bị truy cập trái phép** | Lộ thông tin subject, scope, client và trạng thái | RBAC, mã hóa dữ liệu, kiểm soát sao lưu, HMAC/digest cho chỉ mục |

Không nên đưa email, số điện thoại, tenant bí mật hoặc quyền nhạy cảm vào chuỗi token chỉ để RS tự đọc. Nếu RS cần metadata, hãy cung cấp **qua giao diện tin cậy với mức tiết lộ tối thiểu**.

Một lưu ý: JWT có chữ ký (JWS) thường có payload có thể đọc được vì Base64url không phải mã hóa; JWT mã hóa (JWE) có đặc điểm khác. Dùng JWT thay cho opaque có thể giảm nhu cầu introspection khi RS xác minh offline, nhưng cũng thay đổi hợp đồng định dạng/claim và cách xử lý thu hồi. **Không tự chuyển từ opaque sang xác minh JWT bằng cách “thấy dấu chấm thì decode”**; đó phải là thay đổi kiến trúc bảo mật có chủ đích.

## 13. Caching vẫn phải dựa vào trạng thái, không dựa vào format

Introspection trên mỗi request có thể gây tải và tăng độ trễ. RS có thể cache kết quả `active:true` trong TTL ngắn đã thống nhất, nhưng cache là **kết quả xác minh**, không phải phỏng đoán về chuỗi.

Ví dụ một chính sách TTL minh họa:

~~~text
max_positive_ttl = 20 seconds
clock_margin = 2 seconds

if exp exists:
    ttl = max(0, min(max_positive_ttl, exp - now - clock_margin))
else:
    ttl = explicitly_configured_short_ttl_or_zero

cache_key = HMAC_SHA256(local_cache_key, bearer_token)
cache_context = trusted_issuer + resource_server_identity
~~~

Nếu token còn **11 giây** trước `exp`, TTL tối đa theo công thức là **9 giây**. Các giá trị 20 và 2 giây chỉ để minh họa, không phải yêu cầu cố định của RFC.

Nguyên tắc:

- Không cache vượt thời hạn token; không kéo dài TTL âm thầm khi AS lỗi.
- Dữ liệu cache phải gắn với ngữ cảnh issuer/RS/audience nếu phản hồi introspection phụ thuộc caller.
- Không dùng cache `active:true` của Orders API làm quyết định chấp nhận token cho Payments API.
- Token bị thu hồi tại AS vẫn có thể được chấp nhận trong **cửa sổ cache còn hiệu lực**; cần công bố và đo **độ trễ thu hồi tối đa**.
- Cache âm `active:false`, nếu có, phải ngắn và theo chính sách; **không cache timeout/5xx như token không hoạt động**.
- Không dùng raw token làm key hiển thị trong logs/metrics. Cache chứa metadata nhạy cảm cũng cần kiểm soát truy cập.

Điều đặc biệt khi migration: token `v1` và `v2` có thể có độ dài hoặc prefix khác nhau, nhưng chính sách TTL/hiệu lực của RS **không được thay đổi theo format** trừ khi AS công bố chính sách khác một cách rõ ràng và an toàn.

## 14. AS không sẵn sàng: giữ ranh giới xác minh

Độc lập format tránh ràng buộc client/RS vào schema của AS, nhưng **không tự giải quyết lỗi mạng, replication lag hoặc mất Token Store**.

| Sự kiện | RS đã có kết quả tin cậy? | Hành vi phù hợp |
| --- | --- | --- |
| Introspection HTTP 200 và `active:true`, đúng policy | Có | Tiếp tục kiểm tra scope và quyền nghiệp vụ |
| Introspection HTTP 200 với `active:false` | Có, kết quả âm | Từ chối token, thường HTTP 401 |
| Introspection timeout/5xx, không có cache hợp lệ | Chưa | **Fail closed**, không cấp quyền; có thể trả lỗi hạ tầng như 503 |
| AS lỗi nhưng cache `active:true` còn TTL | Có, theo chính sách | Có thể sử dụng cache sau khi kiểm tra `exp` và các điều kiện liên quan |
| AS lỗi và cache hết hạn | Không | Không dựa vào prefix/định dạng để cho qua |
| AS mới chưa đọc được token `v1` còn hạn | Không xác minh được đúng | Coi là lỗi migration cần sửa ở AS; không thêm fallback tự parse token ở RS |

Về vận hành, AS cần HA, timeouts, retry có giới hạn, connection pooling, giảm thác lỗi bằng circuit breaker và giám sát tỷ lệ thất bại introspection. Khi chuyển format, phải đo **tỷ lệ token hợp lệ bị trả `active:false`** do thiếu dữ liệu giữa các vùng và kiểm tra nguyên nhân để tránh cắt nhầm phiên.

## 15. Ví dụ ứng dụng: Spring Security Resource Server

Trong Spring Boot/Spring Security, RS có thể dùng **Opaque Token Introspection** thay vì tự decode opaque token.

Ví dụ `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential phải được quản lý an toàn tại server; không đưa vào browser hoặc commit secret vào repository. Ví dụ này giả định AS hỗ trợ xác thực RS bằng Basic; nếu AS yêu cầu mTLS hoặc cách khác, cần cấu hình introspector/HTTP client tương ứng.

Spring Security có thể ánh xạ scope được introspection trả về thành authority dạng `SCOPE_<scope>`. Ví dụ:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Đây là ví dụ về **enforcement scope**, chưa bao gồm toàn bộ validation. Phải cấu hình kiểm tra audience, issuer và các metadata bắt buộc theo hợp đồng, ví dụ qua một lớp kiểm tra `OpaqueTokenIntrospector` tùy biến; phải thêm kiểm tra quyền trên đơn hàng trong service.

Một wrapper logic có thể như sau:

~~~text
function validating_introspector(opaque_token):
    principal = trusted_introspector.introspect(opaque_token)
    require principal contains expected audience
    require principal belongs to configured issuer / AS context
    require principal satisfies required time and caller constraints
    return principal with granted scopes mapped to authorities
~~~

Đây là **mã giả**, không phải Java biên dịch được. Nếu AS thay format handle, RS **không đổi code validation hoặc controller**; chỉ kiểm tra rằng introspection vẫn trả đúng metadata đã cam kết.

## 16. Ma trận kiểm thử tính độc lập format

Một bài kiểm thử tốt kiểm tra **hành vi** thay vì shape của token. Có thể chuẩn bị dữ liệu kiểm thử do một AS thật hoặc test server đáng tin cậy cấp ra.

| Tình huống | Điều cần kiểm chứng | Kết quả kỳ vọng |
| --- | --- | --- |
| Token `v1` hợp lệ, đúng audience/scope | Tương thích ngược | RS chấp nhận theo policy |
| Token `v2` hợp lệ, đúng audience/scope | Không phụ thuộc format mới | RS chấp nhận theo policy mà không parse chuỗi |
| Token khác độ dài hoặc không có prefix quen thuộc nhưng hợp lệ | Không giả định độ dài/prefix | RS vẫn dựa vào introspection |
| Chuỗi giả có tiền tố `v1` hoặc `v2` | Chống giả mạo bằng hình dạng | AS trả `active:false`, RS từ chối |
| Token `v1` đã hết hạn hoặc thu hồi | Không bỏ qua vòng đời token cũ | Introspection trả `active:false`, RS từ chối |
| Token `v2` có đúng scope nhưng audience Payments API | Không dùng scope thay audience | Orders API từ chối |
| Token `v2` hợp lệ nhưng thiếu `orders.read` | Không nâng quyền | Endpoint đọc từ chối, thường 403 |
| Phản hồi introspection thiếu field mà policy yêu cầu | Không suy ra claim từ token | Không chấp nhận token |
| Introspection HTTP 200 với `active:false` | Kiểm tra Boolean thực tế | RS từ chối |
| Introspection timeout và không có cache hợp lệ | Không fallback parse | Fail closed, trả lỗi hạ tầng phù hợp |
| AS mới chưa đọc được format cũ nhưng token cũ còn hạn | Kiểm tra kế hoạch migration | Phát hiện lỗi và khôi phục đường đọc cũ tại AS |
| Token v1/v2 được thu hồi khi RS có cache tích cực | Giới hạn độ trễ thu hồi | RS dừng chấp nhận trong giới hạn TTL/chính sách |
| Refactor Token Store nhưng giữ hợp đồng introspection | Tách phụ thuộc vào storage | Client và RS hoạt động tương đương |
| Thay đổi scope/audience có chủ đích | Nhận diện thay đổi policy | Test policy và truyền thông thay đổi hợp đồng riêng |

### Đo migration bằng những chỉ số nào?

- Tỷ lệ phát hành thành công token `v1`/`v2` và tỷ lệ chuyển đổi.
- Tỷ lệ introspection `active:true`/`active:false` chia theo version nội bộ, không ghi token thô.
- Latency p95/p99 và lỗi 5xx/timeout của Token Store và introspection.
- Số token `v1` còn hợp lệ dự kiến so với thực tế; thời điểm có thể gỡ hỗ trợ v1.
- Tỷ lệ từ chối vì audience/scope, lỗi kiểm tra khi đọc format cũ, độ trễ thu hồi.

Metrics/log theo version có thể được ghi tại AS mà không tiết lộ giá trị token cho người xem log. Nếu RS không cần biết version, **không mở rộng introspection để trả version chỉ vì mục đích debug nội bộ**.

## 17. Những lỗi thiết kế thường gặp

1. **RS phân tích token để lấy `sub`/`scope`.** Opaque token không có hợp đồng claim để RS đọc; phải dùng dữ liệu xác minh.
2. **Client gắn logic theo prefix hoặc độ dài.** Format mới hợp lệ sẽ làm ứng dụng hỏng hoặc gây lỗi bảo mật.
3. **AS xem prefix là bằng chứng hiệu lực.** Prefix có thể bị kẻ tấn công bắt chước; AS phải xác minh nội dung/trạng thái thật.
4. **Đổi format nhưng không hỗ trợ token cũ còn hạn.** Khả năng tương thích bị phá vỡ và khách hàng bị đăng xuất ngoài dự kiến.
5. **Format mới vô tình đổi scope, audience hoặc `exp`.** Một thay đổi kỹ thuật làm quyền rộng hơn hoặc thời hạn dài hơn nếu không có kiểm soát.
6. **Dựa vào HTTP 200 của introspection.** Phản hồi `{"active": false}` vẫn có thể là HTTP 200.
7. **Fail open khi AS lỗi.** Không thể xác minh thì không được tin token chỉ vì nhìn giống token thật.
8. **Log nguyên bearer token để debug migration.** Credential bị lộ; sử dụng request ID, mã sự kiện hoặc fingerprint an toàn.
9. **Dùng chung cache cho nhiều RS mà không có context.** Token của một API có thể bị chấp nhận nhầm tại API khác.
10. **Cho rằng opaque luôn ẩn hoàn toàn metadata.** AS/Token Store và phản hồi introspection vẫn chứa thông tin cần kiểm soát.

## 18. Checklist khi triển khai production

1. Client có coi `access_token` là chuỗi opaque và chuyển nguyên vẹn theo `token_type` được công bố không?
2. Resource Server có xác minh qua endpoint/cơ chế đáng tin cậy, không decode token hoặc dựa vào prefix/length không?
3. AS có hợp đồng introspection rõ về `active`, issuer, audience, scope, exp và phân quyền caller không?
4. RS có tiếp tục kiểm tra quyền trên tài nguyên nghiệp vụ sau khi token đã được xác minh không?
5. Token handle có đủ entropy, lưu trữ/tra cứu bảo mật và không bị dự đoán không?
6. Các thay đổi format nội bộ có được tách khỏi thay đổi policy, cấp quyền và schema introspection không?
7. Kế hoạch nâng cấp có hỗ trợ token cũ còn hạn hoặc thu hồi có chủ đích, với kiểm thử migration không?
8. Refresh token, token family, rotation và thu hồi có còn đúng khi format access token đổi không?
9. Có giới hạn cache, không vượt `exp`, phân tách issuer/RS context và đo độ trễ thu hồi không?
10. Khi AS/Token Store lỗi, RS có fail closed, timeout và lỗi hạ tầng phân biệt với token sai không?
11. Log, metrics, traces và dashboard có che bearer token và metadata nhạy cảm không?
12. Có bộ kiểm thử token giả/đúng-sai audience/scope/hết hạn/thu hồi/format cũ-mới không?

**Nguyên tắc kiến trúc:** Client giữ và trình token; Authorization Server quyết định token còn hiệu lực cùng metadata cấp quyền; Resource Server xác minh qua hợp đồng tin cậy và thực thi quyền của API. Khi các thành phần tuân thủ ranh giới đó, **format token nội bộ của AS có thể phát triển độc lập** mà không làm client hoặc Resource Server phải hiểu cách biểu diễn và lưu trữ của token.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): phát hành access token và cấu trúc token response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi Bearer token, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh trạng thái/metadata token qua AS, bảo vệ endpoint và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc tài nguyên đích của token.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): format JWT để đối chiếu với opaque token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cơ chế introspection cho Resource Server trong Spring Security.
