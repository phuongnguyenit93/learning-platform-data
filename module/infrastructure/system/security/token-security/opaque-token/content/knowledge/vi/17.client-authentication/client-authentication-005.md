# Basic authentication khi OAuth client xác thực với Authorization Server

Trong OAuth 2.0, **Basic authentication** thường được dùng để **xác thực OAuth client với Authorization Server (AS)** khi client gọi **token endpoint**. Client gửi `client_id` và `client_secret` qua HTTP `Authorization: Basic ...`, còn AS kiểm tra bí mật đó trước khi cân nhắc cấp access token. Đây thường được gọi là phương thức **`client_secret_basic`**.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, cần phân biệt hai chặng: **client xác thực với AS để xin token** và **client trình opaque bearer access token cho Resource Server (RS) để gọi API**. Chặng đầu có thể dùng Basic, chặng sau thường dùng `Authorization: Bearer <access_token>`. Basic **không phải** định dạng opaque token và cũng **không thay thế** introspection, kiểm tra scope, audience, thời hạn, thu hồi hoặc quyền trên tài nguyên.

Bài thuộc chương **Client authentication**, tập trung vào Basic theo OAuth 2.0: cấu trúc, quy tắc mã hóa của RFC 6749, vị trí sử dụng, cách xử lý confidential/public client, các lỗi và thực hành bảo mật trong hệ thống phát hành opaque access token.

> **Điểm cần nhớ ngay:** Base64 trong Basic chỉ là **mã hóa biểu diễn**, không phải mã hóa bảo mật. Chỉ dùng client secret trên kênh **HTTPS/TLS** đã được xác minh, bảo vệ secret và không bao giờ ghi nguyên header Basic vào log.

## 1. Basic authentication có tác dụng gì trong luồng OAuth?

Giả sử dịch vụ backend `inventory-worker` muốn gọi `orders-api`. Dịch vụ đã được AS đăng ký như một **confidential client**, có `client_id`, cơ chế xác thực và các grant/scope/audience được phép.

Quy trình cơ bản:

1. Backend gọi `POST /oauth2/token` kèm grant hợp lệ và HTTP `Authorization: Basic ...`.
2. AS kiểm tra credential và danh tính client, rồi kiểm tra **client có được dùng grant**, xin scope và resource đích hay không.
3. Nếu được cấp quyền, AS sinh **opaque access token** ngẫu nhiên, lưu metadata như `client_id`, scope, audience, thời hạn và trạng thái.
4. Backend nhận `access_token`, `token_type=Bearer` và metadata trong token response qua HTTPS.
5. Backend gọi RS bằng **Bearer access token**, không dùng client secret làm credential API.
6. RS introspect opaque token qua AS hoặc một cơ chế xác minh đáng tin cậy rồi tự kiểm tra audience, scope và quyền tài nguyên.

```mermaid
sequenceDiagram
    autonumber
    participant C as Confidential client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /token + Basic(client_id, client_secret) + grant
    AS->>AS: Xác thực client và kiểm tra grant/scope/audience
    AS->>AS: Sinh opaque access token và lưu metadata
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect (RS xác thực với AS)
    AS-->>RS: active, scope, aud, exp... theo quyền RS
    RS->>RS: Kiểm tra token, audience, scope và quyền dữ liệu
    RS-->>C: Kết quả theo chính sách
```

**Một client đã xác thực thành công vẫn có thể bị từ chối cấp token.** Xác thực trả lời “ứng dụng này có đúng danh tính đã đăng ký không?”; ủy quyền trả lời “ứng dụng đó được dùng grant nào, scope gì và API nào?”.

## 2. Basic ở đâu, Bearer ở đâu?

| Nơi giao tiếp | Header điển hình | Giá trị mang theo | Bên xác minh |
| --- | --- | --- | --- |
| Client → AS token endpoint | `Authorization: Basic ...` | Credential xác thực **client** | AS |
| Client → RS API | `Authorization: Bearer ...` | **Access token** được cấp | RS, thường qua AS introspection với opaque token |
| RS → AS introspection endpoint | Có thể `Authorization: Basic ...` | Credential xác thực **RS/introspection caller** | AS |
| Client → AS revocation endpoint | Cơ chế xác thực client AS chấp nhận, có thể Basic | Credential client và token cần thu hồi trong body | AS |

**Không sử dụng hai scheme Basic và Bearer cùng lúc trong một Authorization header.** Trong sơ đồ, chúng thuộc **những HTTP request riêng biệt**. Các hệ thống cũng không bắt buộc dùng Basic ở mọi endpoint: AS có thể cấu hình mTLS, `private_key_jwt` hoặc phương thức khác.

Ba loại bí mật cần được phân biệt:

- **Client secret**: AS dùng để xác thực **OAuth client** khi phương thức đó được cấu hình.
- **Access token**: credential thường dùng để truy cập **Resource Server**, có scope/audience/thời hạn.
- **Refresh token**: credential client dùng tại **token endpoint** để xin access token mới khi grant/chính sách cho phép; không gửi tới RS như access token.

Việc gọi một API có Basic password của người dùng là **một mô hình xác thực API khác**, không phải nội dung của `client_secret_basic`. Không suy từ tên “Basic” rằng người dùng cuối phải gửi username/password cho AS hoặc RS.

## 3. Cấu trúc header HTTP Basic

Theo cơ chế HTTP Basic (RFC 7617), một credential ở dạng khái niệm:

```text
Authorization: Basic base64(username ":" password)
```

Trong **OAuth 2.0 client password authentication** (RFC 6749, mục 2.3.1), `username` tương ứng với **`client_id` đã mã hóa form**, `password` tương ứng với **`client_secret` đã mã hóa form**. Quy trình:

1. Lấy `client_id` và `client_secret` từ nguồn tin cậy, ví dụ secret manager.
2. Mã hóa **riêng từng giá trị** bằng `application/x-www-form-urlencoded` theo quy tắc của OAuth 2.0 (RFC 6749, Appendix B).
3. Nối **hai giá trị đã mã hóa** bằng **một dấu hai chấm `:`**.
4. Chuyển chuỗi sau ghép sang bytes và dùng **Base64 chuẩn** theo HTTP Basic.
5. Gửi `Authorization: Basic <giá-trị-base64>` trên HTTPS tới endpoint AS phù hợp.

```text
client_id                       = "worker:orders"
client_secret                   = "pa+ss:demo"

form_encode(client_id)          = "worker%3Aorders"
form_encode(client_secret)      = "pa%2Bss%3Ademo"

credential_truoc_base64        = "worker%3Aorders:pa%2Bss%3Ademo"
Authorization header           = "Basic " + base64(credential_truoc_base64)
```

Tất cả giá trị trong ví dụ chỉ để giải thích phép biến đổi, **không phải secret sử dụng được**.

### Vì sao cần form-encode từng phần trước khi nối?

Một dấu `:` nguyên bản trong client ID có thể bị HTTP Basic hiểu thành **dấu phân cách giữa username và password**. Theo RFC 6749, mã hóa riêng `worker:orders` thành `worker%3Aorders` giải quyết vấn đề đó. Tương tự:

| Ký tự trong client credential gốc | Biểu diễn form-encoded thường gặp | Lý do |
| --- | --- | --- |
| `:` | `%3A` | Không bị nhầm là dấu phân cách Basic |
| `+` | `%2B` | Không bị nhầm thành dấu cách khi giải mã form |
| Dấu cách | `+` | Quy tắc `application/x-www-form-urlencoded` |
| `%` | `%25` | Tránh diễn giải nhầm escape sequence |
| `&` | `%26` | Không nhầm với ký tự ngăn cặp dữ liệu trong form |
| Ký tự Unicode | Chuỗi byte UTF-8 được percent-encode | Giữ giá trị gốc nhất quán theo Appendix B |

Đừng Base64 trực tiếp `client_id:client_secret` khi chưa xét quy tắc mã hóa OAuth, đặc biệt nếu credential chứa `:`, `+`, `%` hoặc ký tự không phải ASCII. Một SDK OAuth tốt thường làm giúp bước này; hãy **kiểm thử khả năng tương thích với AS**, không giả định mọi thư viện HTTP Basic đều thực hiện đúng encoding OAuth.

**Base64 chuẩn khác base64url.** Cơ chế `Authorization: Basic` sử dụng Base64 chuẩn, không phải kiểu base64url không padding thường dùng để biểu diễn opaque token. Không chọn thuật toán mã hóa dựa trên việc access token có dạng `opq_...`.

## 4. Mã Python tạo header client_secret_basic

Ví dụ dùng thư viện chuẩn của Python để biểu diễn đúng các bước; **không chứa credential thật**, không gửi request và không ghi Basic header ra log:

```python
import base64
from urllib.parse import quote_plus


def build_client_secret_basic(client_id: str, client_secret: str) -> str:
    if not isinstance(client_id, str) or not isinstance(client_secret, str):
        raise TypeError("client credentials must be strings")
    if not client_id or not client_secret:
        raise ValueError("empty client credential is not permitted by this client")

    # OAuth 2.0 RFC 6749: form-encode từng phần trước khi ghép bằng ':'.
    encoded_id = quote_plus(client_id, safe="", encoding="utf-8")
    encoded_secret = quote_plus(client_secret, safe="", encoding="utf-8")
    credential = f"{encoded_id}:{encoded_secret}".encode("ascii")

    # Base64 chuẩn của HTTP Basic, không phải base64url.
    b64_value = base64.b64encode(credential).decode("ascii")
    return f"Basic {b64_value}"


# Dữ liệu kiểm thử giả:
header = build_client_secret_basic("worker:orders", "pa+ss:demo")
assert header.startswith("Basic ")
decoded = base64.b64decode(header.removeprefix("Basic ")).decode("ascii")
assert decoded == "worker%3Aorders:pa%2Bss%3Ademo"
```

**Giới hạn ví dụ:** đây chỉ là **hàm tạo header**, không có token endpoint thực, secret manager, TLS validation, retry, masking hay quản lý vòng đời credential. Trong production, đọc credential từ nơi quản lý bí mật, không hard-code hoặc in `header` ra console. Không gửi Basic header đến hostname được suy ra từ dữ liệu không đáng tin cậy; phải dùng URL AS cấu hình sẵn, xác minh TLS và kiểm soát redirect để tránh gửi credential sang host khác.

Một thư viện OAuth 2.0 được duy trì tốt và hỗ trợ `client_secret_basic` thường thích hợp hơn tự xây toàn bộ request. Cần thử với credential chứa ký tự đặc biệt, kiểm soát secrets trong memory và không để HTTP client tự log headers.

## 5. Ví dụ Client Credentials: xác thực client và cấp opaque token

**Client Credentials grant** phù hợp khi một **confidential client** gọi API theo quyền của chính ứng dụng, không có người dùng cấp quyền trong mỗi request.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-cua-client-id-va-client-secret-da-form-encode>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
```

Phần placeholder **không phải Base64 thật**. Ở triển khai thực tế, request phải gửi qua HTTPS; AS kiểm tra credential Basic, sau đó mới quyết định `client_credentials` có được phép, `orders.read` có được cấp và audience/resource nào được truy cập.

Một phản hồi thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_x7R9b2K4",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Opaque token trên chỉ là giá trị minh họa. **AS quyết định scope đã cấp**, có thể từ chối hoặc giới hạn so với scope yêu cầu theo chính sách. Audience được AS ràng buộc với token trong metadata ngay cả khi không có trường `aud` trong token response.

Client sau đó gọi RS:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_x7R9b2K4
```

Ở request này, **không gửi Basic client secret**. RS xác minh bearer token và kiểm tra audience, scope, thời hạn, quyền trên đơn hàng/tenant. `client_credentials` không tự đại diện cho một người dùng; các quyền truy cập theo người dùng phải được mô hình hóa riêng.

## 6. Authorization Code + PKCE có còn cần Basic không?

**Có thể có**, nhưng phụ thuộc **loại client và phương thức xác thực được đăng ký**:

- **Confidential web/backend client**: có thể sử dụng `client_secret_basic` tại token endpoint để chứng minh danh tính client. Nếu dùng Authorization Code, vẫn cần ràng buộc code, redirect URI và **PKCE** theo thiết kế/best practice.
- **Public client** như SPA chạy trên trình duyệt hoặc mobile app phân phối công khai: **không thể giữ client secret một cách bí mật**. Không hard-code `client_secret` vào JavaScript, bundle mobile hoặc mã nguồn phân phối rồi gọi đó là confidential client. Public client sử dụng cơ chế dành cho public client và PKCE, không dựa vào Basic secret nhúng.
- **Confidential client dùng mTLS/`private_key_jwt`**: có thể xác thực theo cơ chế đó thay cho Basic nếu AS hỗ trợ và đăng ký.

Ví dụ token request của một **confidential client** sau authorization code flow:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-secret-basic-placeholder>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=code_example_once&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier-hop-le>
```

Mẫu này chỉ minh họa hình dạng request. Thực tế `code_verifier` phải hợp lệ và khớp `code_challenge` đã ràng buộc lúc ủy quyền; authorization code phải chưa dùng/chưa hết hạn, đúng client và đúng redirect URI khi cần. **Basic không thay thế PKCE**, cũng không chứng minh người dùng đã đồng ý scope nào.

Nếu Basic đúng nhưng authorization code sai hoặc đã dùng, AS phải từ chối grant; không được phát token chỉ vì client được xác thực. Ngược lại, code đúng nhưng client authentication không đạt cũng không thể hoàn tất trao đổi cho confidential client.

## 7. Basic tại introspection endpoint: xác thực Resource Server

Trong hệ thống opaque token, **RS thường cần xác minh token với AS**. Endpoint introspection theo **RFC 7662** phải được bảo vệ để các bên không được phép không thể kiểm tra sự tồn tại/trạng thái hoặc đọc metadata của token.

Ví dụ RS gọi introspection với một credential **riêng dành cho RS**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-da-dang-ky-cua-orders-api>
Content-Type: application/x-www-form-urlencoded

token=opq_example_x7R9b2K4&token_type_hint=access_token
```

`Basic` là **một lựa chọn** để xác thực introspection caller; RFC 7662 không yêu cầu mọi AS đều dùng Basic. AS có thể dùng mTLS hoặc cơ chế khác theo chính sách. **Không lấy `client_secret` của `inventory-worker` gửi thay cho credential của `orders-api`**: danh tính bên gọi introspection và OAuth client được cấp token là hai vai trò khác nhau.

AS phải làm ít nhất:

1. Xác thực danh tính bên introspect, kiểm tra quyền sử dụng endpoint.
2. Tra token bằng cơ chế an toàn, kiểm tra đã hết hạn, bị thu hồi hay bị vô hiệu theo chính sách chưa.
3. Chỉ công bố metadata mà RS đó được phép biết. Không để một RS tùy ý dò token dành cho resource khác.
4. Trả `active` và metadata cần thiết theo hợp đồng AS–RS.

Nếu token đang hoạt động và AS được phép công bố thông tin, phản hồi có thể là:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Nếu token không hoạt động hoặc không được phép công bố trạng thái chi tiết, AS có thể trả:

```json
{"active": false}
```

**Chỉ `active` là trường cốt lõi bắt buộc theo RFC 7662**, còn `scope`, `aud`, `exp` và các trường khác tùy hợp đồng/chính sách AS. Nếu RS bắt buộc cần scope và audience mà AS không cung cấp, RS phải từ chối, không giả định mọi quyền. Và **HTTP 200 của introspection không đồng nghĩa `active: true`**.

### Điều gì xảy ra nếu Basic xác thực RS thất bại?

AS phải xử lý như **lỗi xác thực caller introspection** (ví dụ HTTP 401), **không coi đó là kết quả token `active: false`** theo nghĩa token đã được kiểm tra. Bên gọi không xác thực không được dùng endpoint để dò token có tồn tại hay không.

## 8. RFC 6749 yêu cầu gì về client_secret_basic?

Các quy tắc quan trọng khi client được cấp **client password**:

- **AS phải hỗ trợ HTTP Basic client authentication cho client được cấp client password**, theo RFC 6749 mục 2.3.1. Điều này không có nghĩa mọi client hoặc mọi phương thức hiện đại đều phải dùng Basic.
- Client dùng **`client_id` làm Basic username** và **`client_secret` làm Basic password**, sau khi mã hóa từng giá trị theo `application/x-www-form-urlencoded`.
- AS có thể hỗ trợ xác thực client bằng tham số `client_id` và `client_secret` trong request body, nhưng **cách này không được khuyến nghị**, chỉ nên dành cho client không thể dùng Basic hoặc cơ chế phù hợp hơn. Không tự động fallback bằng cách gửi secret đến nhiều vị trí.
- **Không dùng nhiều hơn một phương thức xác thực client trong một request**. Ví dụ không vừa gửi Basic vừa gửi `client_secret` trong body để “cho chắc”.
- Yêu cầu chứa client secret phải được gửi qua **TLS**, credential cần được bảo vệ trong lưu trữ và khi truyền.

**Lưu ý phiên bản và chính sách:** hệ thống triển khai có thể hỗ trợ OAuth 2.0 cùng các profile/khuyến nghị mới hơn, ưu tiên mTLS hoặc client assertion cho client rủi ro cao. Các lựa chọn thay thế phải được đăng ký và kiểm thử với AS, không được ngẫu nhiên chuyển phương thức xác thực trên mỗi request.

## 9. Basic không mã hóa bí mật: các rủi ro và cách giảm thiểu

Base64 dễ dàng giải mã trở lại thành chuỗi đã ghép. Ai đọc được Basic header có thể thu thập **client credential còn hiệu lực** và sử dụng nó để xin token trong phạm vi AS cho phép.

| Rủi ro | Ví dụ sai | Cách giảm thiểu |
| --- | --- | --- |
| **Không có TLS hoặc TLS không được xác minh** | Gửi Basic qua HTTP | Chỉ dùng HTTPS, xác minh chứng chỉ và hostname |
| **Credential trong log/trace** | Log toàn bộ `Authorization` hoặc HTTP request | Redact header/body nhạy cảm tại client, gateway, AS và collector |
| **Secret nhúng vào public client** | Đặt `client_secret` trong SPA hoặc APK/IPA | Không coi public client là confidential; dùng PKCE và cơ chế phù hợp |
| **Redirect làm lộ Authorization** | HTTP client tự chuyển credential sang host khác | Cố định AS URL, kiểm soát redirects và không chuyển header nhạy cảm xuyên host |
| **Chia sẻ secret giữa nhiều dịch vụ** | Nhiều RS và client dùng một credential | Tách danh tính và secret theo client/RS, grant và môi trường |
| **Secret tồn tại mãi** | Không có kế hoạch luân chuyển sau sự cố | Rotation, thu hồi secret cũ, giám sát lần sử dụng |
| **Thử đoán client secret** | Thực hiện nhiều request Basic sai liên tiếp | Rate limit, phát hiện bất thường, alert và credential có entropy cao |
| **Quyền client quá rộng** | Một client có thể xin mọi scope/audience | Kiểm soát grant, scope/audience tối thiểu và token TTL phù hợp |
| **Chỉ kiểm client secret rồi cấp token** | Bỏ qua grant/consent/resource policy | Xác thực client **và** xác minh toàn bộ điều kiện cấp quyền |

**Basic không phải phương thức sender-constrained cho access token.** Basic xác thực client với AS; access token sau đó nếu là **Bearer** vẫn có nguy cơ bị phát lại nếu bị đánh cắp. Hệ thống có thể dùng **mTLS** hoặc **DPoP** để ràng buộc token với bên gửi khi hỗ trợ, nhưng đó là một thiết kế riêng và không tự xuất hiện chỉ vì client dùng Basic tại token endpoint.

## 10. Lưu trữ, luân chuyển và thu hồi client secret

Client secret là **credential dài hạn hơn access token** trong nhiều kiến trúc. Việc bảo vệ nó có ảnh hưởng trực tiếp đến khả năng kẻ tấn công xin **token mới**:

1. Phát hành secret có độ ngẫu nhiên phù hợp; không dùng mật khẩu dễ đoán, biến môi trường có giá trị mặc định chung hoặc secret công khai trong repository.
2. Lưu trong **secret manager/KMS-backed secret storage** hoặc cơ chế được tổ chức phê duyệt; phân quyền đọc chỉ cho workload cần dùng.
3. Truyền từ secret manager tới process qua kênh được bảo vệ; không in vào console, crash dump, telemetry hoặc response.
4. Mỗi client và môi trường có secret riêng; giới hạn grant/scope/audience của client độc lập với độ mạnh secret.
5. Thiết kế **rotation** có giai đoạn chuyển đổi an toàn: cấp secret mới, triển khai client, xác minh sử dụng, sau đó thu hồi secret cũ theo chính sách. AS có thể hỗ trợ nhiều secret tạm thời cho một client khi chuyển đổi, nhưng cần giới hạn rõ.
6. Khi nghi lộ secret, vô hiệu secret bị lộ và đánh giá **access token/refresh token đã cấp** cho client. Thu hồi client secret **không mặc nhiên thu hồi** mọi access token cũ; cần chính sách revocation, session và introspection tương ứng.
7. Cảnh báo khi Basic credential cũ vẫn được dùng sau thời điểm bắt buộc rotation, hoặc xuất hiện từ nguồn mạng/workload không mong đợi.

Phía AS, việc lưu và so sánh secret phải dùng thiết kế lưu trữ credential phù hợp; hạn chế việc giữ plaintext và dùng phép so sánh chống rò rỉ thời gian khi cần. Không xây cơ chế tự mã hóa secret thiếu đánh giá an ninh. **Xóa secret khỏi log từ đầu** tốt hơn cố tìm và xóa sau khi các bản sao đã vào hệ thống quan sát.

## 11. Phân loại lỗi: client authentication, grant, token và scope

Khi Basic sai, nên xác định chính xác **tầng thất bại**:

| Tình huống | Bên phát hiện | Kết quả điển hình |
| --- | --- | --- |
| Thiếu/sai client secret của confidential client | AS token endpoint | `invalid_client` |
| Client đã xác thực nhưng không được dùng `client_credentials` | AS token endpoint | `unauthorized_client` |
| Authorization code hết hạn/đã dùng hoặc PKCE không khớp | AS token endpoint | `invalid_grant` |
| Client yêu cầu scope không hợp lệ theo AS | AS token endpoint | `invalid_scope` hoặc quyết định giới hạn theo chính sách |
| Token endpoint cấp access token hợp lệ nhưng sai audience khi gọi RS | RS | Thường `401 invalid_token` |
| Token hợp lệ, đúng audience nhưng thiếu scope cho endpoint | RS | `403 insufficient_scope` |
| Introspection xác nhận token không còn hoạt động | RS | Thường `401 invalid_token` |
| AS introspection timeout và RS không có cache hợp lệ | RS | Không cấp quyền; có thể `503` theo API policy |

Theo RFC 6749, nếu client **đã thử xác thực qua `Authorization` header** và việc xác thực thất bại, AS phải dùng **HTTP 401** và kèm `WWW-Authenticate` phù hợp với phương thức xác thực đã dùng:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
WWW-Authenticate: Basic realm="oauth2-token"

{
  "error": "invalid_client"
}
```

Không trả nguyên `client_id`, `client_secret`, Basic header, giá trị hash hay lý do nội bộ giúp đoán tài khoản. Nên dùng mã lỗi tổng quát với correlation ID để nhóm vận hành tìm audit đã được phân quyền.

**Đừng nhầm** `401 invalid_client` tại **token endpoint** với `401 invalid_token` tại **Resource Server**. Phương thức Basic sai không chứng minh một access token đã phát hành trước đó hết hiệu lực.

## 12. Lỗi thường gặp khi triển khai client_secret_basic

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Base64 trực tiếp chuỗi thô khi credential chứa `:` hoặc `+` | AS giải mã sai client ID/secret | Form-encode **riêng từng giá trị** trước khi ghép và Base64 |
| Dùng base64url không padding thay Base64 chuẩn | Header không tuân định dạng Basic hoặc không tương thích AS | Dùng Base64 chuẩn |
| Gửi `client_secret` đồng thời trong Basic và form body | Nhiều phương thức xác thực client, sai quy tắc OAuth | Chọn **một** phương thức đã đăng ký |
| Dùng Basic ở `orders-api` thay Bearer token | Nhầm credential client với credential gọi tài nguyên | RS nhận access token theo scheme thích hợp, thường Bearer |
| Tin Basic là đủ cấp mọi scope | Leo thang quyền API | AS kiểm tra grant, scope, audience và policy |
| Hard-code secret vào source hoặc ứng dụng công khai | Secret dễ bị sao chép | Dùng secret manager; public client không dùng shared secret |
| AS/RS log toàn bộ HTTP headers | Lộ secret và bearer token | Redaction tại mọi tầng |
| Dùng cùng secret ở token và introspection cho mọi bên | Khó giới hạn danh tính/quyền, tăng phạm vi sự cố | Tách client identity và introspection caller |
| Client auth Basic sai mà AS vẫn cấp opaque token | Không xác thực người yêu cầu | Từ chối trước issuance |
| Tự retry Basic sai liên tục | Tăng tải và có thể khóa client | Phân biệt lỗi credential với lỗi hạ tầng; không retry vô hạn |
| Bỏ qua audience tại RS vì token do client đáng tin xin được | Token substitution giữa API | RS kiểm audience, scope, thời hạn và quyền tài nguyên |
| Chuyển đổi secret nhưng bỏ qua refresh/revocation | Credential cũ hoặc token cũ vẫn có hiệu lực ngoài dự kiến | Chính sách rotation/incident response đầy đủ |

## 13. Basic và khả năng chịu lỗi của hệ thống opaque token

Hai yếu tố cần thiết kế riêng:

### 13.1. Token endpoint không thể xác thực client

Nếu credential Basic sai, client nên kiểm tra cấu hình, secret version và cơ chế mã hóa; **không tự thử grant khác, bỏ Basic hoặc chuyển secret vào body như workaround**. Nếu AS bị outage, client cần timeout, retry có backoff và giới hạn tần suất. AS không được “bỏ qua Basic tạm thời để cấp token”.

Client có thể tiếp tục sử dụng **access token đã cấp và còn hiệu lực** cho đến khi hết hạn/thu hồi theo chính sách, nhưng không được suy ra rằng client secret bị thu hồi chắc chắn làm access token cũ inactive.

### 13.2. Introspection endpoint không sẵn sàng

RS có thể gặp timeout khi AS đang lỗi. Không được đánh đồng **không introspect được** với `active: true` hoặc `active: false`. Nếu RS có cache introspection đáng tin cậy **còn TTL theo chính sách**, nó có thể sử dụng; nếu không, **không cấp quyền**.

Cache introspection cần ràng buộc token/fingerprint với issuer và ngữ cảnh caller/resource, TTL giới hạn không vượt thời hạn còn lại (khi có `exp`), và cơ chế invalidation khi thu hồi nhanh là yêu cầu. Client Basic authentication không loại bỏ độ trễ thu hồi do cache tại RS.

## 14. Vận hành và audit không làm lộ Basic credential

Các thành phần nên quan sát:

- Số request tới token endpoint, tỷ lệ `invalid_client`, `unauthorized_client`, `invalid_grant` và `invalid_scope`, phân biệt theo client đã xác thực khi có thể.
- Phương thức xác thực client **ở mức danh mục** như `client_secret_basic`, `private_key_jwt` hoặc `tls_client_auth`, không ghi giá trị header.
- Trường hợp secret cũ được dùng sau rotation, số lần Basic sai bất thường và thay đổi nguồn workload.
- Số opaque token phát hành, scope/audience được cấp theo nhãn danh mục đã kiểm soát, lỗi lưu token state.
- Tỷ lệ introspection `active: false`, cache hit/miss, AS timeout và độ trễ nhận biết token bị thu hồi.

Ví dụ audit event nội bộ khi client authentication thành công, không chứa credential:

```json
{
  "event_type": "oauth.client_authenticated",
  "timestamp": "2026-12-05T09:00:00Z",
  "client_id": "inventory-worker",
  "auth_method": "client_secret_basic",
  "outcome": "success",
  "correlation_id": "req_demo_847"
}
```

Nếu Basic sai và chưa xác định được client hợp lệ, không ghi `client_id` do request tự khai như danh tính đã xác thực; có thể ghi nhận một định danh đầu vào đã được bảo vệ và hạn chế truy vấn khi cần chống lạm dụng. Dữ liệu audit phải có chính sách retention, kiểm soát quyền đọc và bảo toàn tính toàn vẹn. **Không gắn secret, access token hoặc token fingerprint theo từng người dùng vào metric label** có cardinality cao.

## 15. Bảng kiểm thử chức năng và bảo mật

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Confidential client gửi Basic đúng tới token endpoint | AS xác thực, sau đó mới kiểm tra grant, scope/audience |
| Basic đúng nhưng client bị cấm dùng grant | Từ chối `unauthorized_client` |
| Basic đúng nhưng `scope` không được phép | AS không cấp quyền vượt chính sách |
| Basic sai secret | `invalid_client` và 401/challenge phù hợp khi auth qua header |
| Basic thiếu header trong request bắt buộc xác thực | AS từ chối, không phát token |
| `client_id` chứa `:`, `client_secret` chứa `+` | Form-encode riêng từng phần, nhận đúng credential gốc |
| Basic dùng Base64URL thay Base64 chuẩn | Kiểm thử phát hiện encoding không tương thích |
| Client gửi Basic và `client_secret` trong body cùng request | AS từ chối nhiều phương thức xác thực |
| SPA nhúng client secret trong bundle | Kiểm thử bảo mật phát hiện thiết kế public/confidential sai |
| Client Credentials request đúng nhưng target audience không được phép | Không cấp token dành cho API ngoài chính sách |
| Authorization Code đúng client Basic nhưng sai PKCE | `invalid_grant`, không cấp token |
| RS nhận `Authorization: Basic` thay Bearer cho endpoint yêu cầu Bearer | Từ chối; không coi client secret là access token |
| RS introspection qua Basic có credential sai | AS từ chối caller, không tiết lộ token `active` |
| RS introspection thành công, `active: false` | RS từ chối access token |
| Token active nhưng sai audience | RS từ chối, dù client đã xác thực Basic thành công khi xin token |
| Token active đúng audience nhưng thiếu scope | `403 insufficient_scope` |
| AS introspection timeout, không có cache tin cậy còn TTL | RS không cấp quyền; xử lý lỗi phụ thuộc |
| Tắt secret cũ sau rotation | Request dùng Basic secret cũ bị từ chối; đánh giá token cũ riêng |
| Lỗi HTTP/TLS/AS có Basic header | Redaction bảo đảm log/trace/error không chứa client secret |

Đặc biệt, kiểm thử phải chạy qua **gateway, HTTP client, AS và RS thật sự** khi tích hợp; một hàm mã hóa đúng chưa bảo đảm proxy không log secret hoặc framework không gửi Authorization header theo redirect.

## 16. Tình huống tổng hợp: Basic đúng nhưng token vẫn bị từ chối

Giả sử `inventory-worker` có `client_secret_basic` hợp lệ, được phép xin token cho `orders-api` với scope `orders.read`.

1. Backend xin token bằng `POST /token` có Basic header đúng. AS xác thực client, kiểm tra grant `client_credentials` và phạm vi được phép.
2. AS phát hành opaque token **T1** có `aud=orders-api`, `scope=orders.read`, thời hạn 15 phút; metadata nằm trong kho AS.
3. Backend gọi `GET /orders/42` với `Authorization: Bearer T1`. RS introspect token, kiểm audience và scope, sau đó kiểm quyền đọc đơn theo client/tenant. Nếu đủ điều kiện, request thành công.
4. Backend gửi **chính T1** tới `billing-api`. Dù Basic trước đó đúng, Billing phải **từ chối sai audience**. Để gọi Billing, backend phải xin token phù hợp với grant và resource được phép, không tự sửa T1.
5. Bộ phận bảo mật thay client secret của `inventory-worker`. Request `POST /token` dùng Basic secret cũ thất bại sau khi secret bị thu hồi, nhưng **T1 không mặc nhiên biến thành revoked**; AS/RS cần chính sách riêng để thu hồi token đã cấp khi cần.
6. T1 bị AS thu hồi do nghi lộ. Introspection mới trả `active: false`; RS không chấp nhận, trừ độ trễ cache ngắn đã được phê duyệt. Basic đúng ở một token request mới cũng không cho phép RS chấp nhận T1 đã bị thu hồi.

**Bài học rút ra:** Basic giải quyết **xác thực OAuth client khi xin token**, chứ không bảo đảm mọi token về sau được sử dụng đúng resource, đủ scope hay chưa bị thu hồi. Chính sách từ AS tới RS cần được thực thi liên tục.

## 17. Checklist triển khai client_secret_basic

- Phân loại đúng **confidential client** và **public client**; không nhúng client secret vào SPA/mobile app phân phối công khai.
- AS và client thống nhất `client_secret_basic` là phương thức xác thực đã đăng ký; xác thực client **trước** khi cấp access token.
- Mã hóa **từng** client ID/secret theo `application/x-www-form-urlencoded`, ghép bằng `:`, dùng **Base64 chuẩn** cho Basic header.
- Luôn dùng HTTPS/TLS và xác minh certificate/hostname; chỉ gửi credential tới AS endpoint đáng tin cậy, kiểm soát redirect.
- Không gửi secret qua nhiều phương thức trong cùng request; tránh đưa secret vào query string hay request body nếu Basic được hỗ trợ.
- AS kiểm tra **grant, scope, audience/resource, consent/chính sách** riêng sau khi xác thực client; không coi Basic đúng là quyền tối đa.
- Giữ secret trong secret manager, phân quyền và rotation rõ ràng; có quy trình ứng phó lộ credential, đánh giá token đã phát hành.
- RS sử dụng **access token (thường Bearer)** khi client gọi API, không nhận Basic client secret thay cho access token.
- Nếu introspection dùng Basic, credential của **RS/introspection caller** được quản lý tách biệt với credential client xin token.
- AS bảo vệ introspection endpoint, giới hạn metadata được công bố và RS luôn kiểm tra `active`, audience, scope, hạn và quyền tài nguyên.
- Các lỗi `invalid_client`, `invalid_grant`, `unauthorized_client`, `invalid_token`, `insufficient_scope` và lỗi AS timeout được phân loại đúng.
- Log, trace, metric, audit và error reporting được kiểm thử **không chứa Basic header, client secret, access token hoặc refresh token**.

### Câu hỏi tự kiểm tra

1. Trong OAuth 2.0, `Authorization: Basic` tại token endpoint đang xác thực **client** hay người dùng cuối?
2. Vì sao phải **form-encode riêng** `client_id` và `client_secret` trước khi ghép bằng `:` và Base64?
3. Base64 trong Basic có giữ bí mật credential nếu request đi qua HTTP không có TLS không?
4. Vì sao một SPA phân phối công khai không được xem là confidential client chỉ vì mã nguồn có `client_secret`?
5. Nếu Basic đúng nhưng authorization code sai PKCE, AS có được cấp token không?
6. Tại sao RS cần Bearer access token, không sử dụng Basic client secret thay thế?
7. Khi RS introspect opaque token bằng Basic, danh tính được xác thực là OAuth client đã nhận token hay **RS đang introspect**?
8. Thu hồi client secret có đồng nghĩa mọi access token đã cấp bị thu hồi tức thì không?
9. Phân biệt lỗi `invalid_client` tại token endpoint và `invalid_token` tại Resource Server.

**Ghi nhớ:** `client_secret_basic` là một cơ chế **xác thực confidential OAuth client với Authorization Server**, không phải phương thức phát hành hoặc xác minh opaque token tại API. Việc dùng Basic yêu cầu mã hóa credential đúng RFC 6749, **HTTPS/TLS**, quản lý secret và phân quyền chặt. Sau khi AS phát hành access token, Resource Server vẫn phải xác minh token qua introspection hoặc cơ chế tin cậy, đối chiếu audience, scope, thời hạn, thu hồi, cache và quyền tài nguyên. **Xác thực client thành công không thay thế bất kỳ bước cấp quyền hay xác minh token nào.**

**Tài liệu chuẩn tham khảo:** RFC 6749 (The OAuth 2.0 Authorization Framework, đặc biệt mục 2.3.1 và Appendix B); RFC 7617 (The 'Basic' HTTP Authentication Scheme); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7636 (Proof Key for Code Exchange); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
