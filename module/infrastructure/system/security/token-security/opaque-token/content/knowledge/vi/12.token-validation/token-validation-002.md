# Kiểm tra token sai format trong OAuth 2.0

**Token sai format** là một nguyên nhân khiến API phải từ chối yêu cầu, nhưng “sai format” không đồng nghĩa với “token bị thu hồi”, “token hết hạn” hay “không đủ quyền”. Trong OAuth 2.0, đặc biệt với **opaque access token**, Resource Server (RS) cần tách việc **phân tích cú pháp Bearer credential** khỏi việc **xác minh token do Authorization Server (AS) cấp**. Một chuỗi nhìn có vẻ hợp lệ vẫn có thể là token giả; ngược lại, token opaque không bắt buộc phải có cấu trúc JWT.

Bài thuộc chương **Token validation** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là thiết kế bước kiểm tra sai format an toàn cho đường đi client → gateway → RS → introspection; phân loại lỗi chính xác, không làm lộ token, và tránh chấp nhận sai token khi AS/caching gặp sự cố.

> **Quy tắc quan trọng:** kiểm tra format là **điều kiện đầu vào**, không phải bằng chứng token hợp lệ. RS chỉ cấp quyền khi đã xác minh hiệu lực, audience, scope và quyền trên tài nguyên.

## 1. Ba lớp kiểm tra không được nhầm lẫn

| Lớp | Câu hỏi | Ví dụ | Thành phần phụ trách |
| --- | --- | --- | --- |
| **HTTP/authentication syntax** | Có đúng một credential theo Bearer scheme với cú pháp được chấp nhận không? | `Authorization: Bearer opq_abc123` | HTTP stack, gateway, RS middleware |
| **Token validity** | Token có được AS công nhận, còn hạn, chưa bị thu hồi và dành cho API này không? | Introspection trả `active: true`, `aud=orders-api` | AS xác nhận, RS kiểm tra metadata |
| **Authorization** | Token có scope cần thiết và chủ thể được phép thao tác trên đối tượng này không? | `orders.read` và quyền xem đơn `42` | RS và dịch vụ chính sách |

Lớp một chỉ phát hiện request/credential không đúng quy ước. Một bearer token như `abc123` có thể **đúng cú pháp** nhưng không tồn tại trong AS; RS phải tiếp tục xác minh để biết nó **không hợp lệ**. Một token `active: true` có thể vẫn bị từ chối vì sai audience hoặc thiếu scope.

Trong bài này, “format” có hai nghĩa cần tách riêng:

1. **Format trên đường truyền**: cách gửi token qua HTTP theo Bearer scheme (được quy định trong RFC 6750).
2. **Format giá trị token**: quy tắc biểu diễn chuỗi do một AS cụ thể phát hành, ví dụ token ngẫu nhiên mã hóa base64url, có tiền tố nội bộ hoặc định dạng khác. **OAuth 2.0 không quy định opaque token bắt buộc dài bao nhiêu, có tiền tố nào hay có bao nhiêu dấu chấm.**

## 2. Cú pháp Bearer credential theo RFC 6750

Cách được khuyến nghị để gửi Bearer access token là **HTTP Authorization header** qua HTTPS:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_N9a7k2Q
Accept: application/json
```

RFC 6750 mô tả dạng `Authorization: Bearer <b64token>`, trong đó:

```abnf
credentials = "Bearer" 1*SP b64token
b64token    = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / "+" / "/" ) *"="
```

- Tên scheme `Bearer` **không phân biệt chữ hoa/thường** theo HTTP authentication; **giá trị token** là chuỗi bí mật và **phải được giữ nguyên**, không tự chuyển thành chữ thường/chữ hoa.
- Sau scheme có **ít nhất một dấu cách ASCII** theo cú pháp Bearer trong RFC 6750; không được nhầm dấu cách nằm trong chính token là hợp lệ.
- Các ký tự như `-`, `_`, `.`, `~`, `+`, `/` và dấu `=` ở cuối **có thể** xuất hiện trong biểu diễn Bearer; đừng loại bỏ chúng chỉ vì AS hiện tại thường sinh base64url không padding.
- Chấp nhận được cú pháp Bearer không chứng minh token do AS phát hành. Một chuỗi tùy ý thuộc tập ký tự trên vẫn có thể bị introspection trả `active: false`.

Một hệ thống **có thể** đặt thêm giới hạn cho token do chính AS của mình phát hành, chẳng hạn tối đa 512 byte hoặc chỉ base64url không padding. Các quy tắc đó là **hợp đồng triển khai** cần đồng bộ giữa AS/gateway/RS, không phải tiêu chuẩn định dạng chung cho mọi opaque token.

### Token là opaque, không phải JWT bắt buộc

| Token minh họa | Đánh giá format trước khi xác minh |
| --- | --- |
| `opq_example_N9a7k2Q` | Có thể là Bearer credential đúng cú pháp; phải hỏi AS có thực sự cấp không. |
| `abc.def.ghi` | Có dấu chấm nhưng **không đủ** kết luận đây là JWT hợp lệ. |
| `n7vP_GN3~Q` | Có ký tự `~`, vẫn thuộc bảng ký tự Bearer theo RFC 6750. |
| `YWJjZA==` | Có padding cuối, vẫn thuộc cú pháp Bearer; không chứng minh token thật. |
| `abc def` | Có dấu cách bên trong giá trị token; không phải một `b64token` hợp lệ. |
| `abc,def` | Có dấu phẩy; không phải một `b64token` hợp lệ. |

Ví dụ chỉ phục vụ kiểm tra cú pháp. **Không dùng chuỗi trong tài liệu như credential thực.**

## 3. Luồng phát hiện format sai và xác minh opaque token

```mermaid
flowchart TD
    A["Request tới API bảo vệ"] --> B{"Có đúng một Authorization credential?"}
    B -- "Không có" --> C["401 + WWW-Authenticate: Bearer"]
    B -- "Trùng, mơ hồ hoặc sai cấu trúc" --> D["Từ chối request lỗi cú pháp"]
    B -- "Có" --> E{"Bearer scheme và ký tự token hợp lệ?"}
    E -- "Không" --> D
    E -- "Có" --> F{"Đúng giới hạn kích thước / hợp đồng token của hệ thống?"}
    F -- "Không" --> D
    F -- "Có" --> G["Introspection qua AS tin cậy hoặc cache còn TTL"]
    G --> H{"Có kết quả xác minh đáng tin cậy?"}
    H -- "Không, AS unavailable" --> I["Không cấp quyền; lỗi phụ thuộc như 503"]
    H -- "Có, active=false" --> J["401 invalid_token"]
    H -- "Có, active=true" --> K{"Audience, scope, thời hạn, quyền đối tượng đáp ứng?"}
    K -- "Không" --> L["401 / 403 theo loại lỗi"]
    K -- "Có" --> M["Cho phép thao tác"]
```

Luồng cần được thực thi tại **mọi đường vào được bảo vệ**. Nếu gateway loại bỏ request sai format nhưng backend có đường truy cập trực tiếp, backend cũng phải được bảo vệ bởi một ranh giới tin cậy tương đương.

## 4. Phân loại trường hợp sai format

Các lỗi phổ biến ở tầng HTTP:

| Input | Vấn đề | Hành vi phù hợp |
| --- | --- | --- |
| Không có `Authorization` | Thiếu thông tin xác thực | `401` và Bearer challenge; thường không nêu mã lỗi chi tiết. |
| `Authorization: Bearer` | Thiếu token | Từ chối request thiếu/sai cú pháp. |
| `Authorization: Bearer ` | Không có token sau scheme | Từ chối; không chuyển thành token rỗng để introspect. |
| `Authorization: Bearer abc def` | Có thêm token/phần dữ liệu ngoài cấu trúc | Từ chối lỗi cú pháp. |
| `Authorization: Bearer "abc"` | Dấu nháy không thuộc cú pháp Bearer credential | Từ chối; không tự xóa dấu nháy rồi tiếp tục. |
| `Authorization: Bearer abc, Bearer xyz` | Nhiều credential trong một header | Từ chối mơ hồ, không chọn ngẫu nhiên credential đầu/cuối. |
| Hai header `Authorization` | Header trùng; proxy có thể xử lý khác backend | Từ chối hoặc xử lý theo policy HTTP thống nhất, không có nhiều nguồn credential. |
| `Authorization: Basic ...` | Không phải Bearer scheme trên endpoint yêu cầu Bearer | Yêu cầu Bearer, không cố diễn giải Basic thành token. |
| `Authorization: Bearer abc%2Fdef` | Token header chứa `%`; percent-encoding không tự được giải mã ở header | Từ chối hoặc theo policy, không tự `URL-decode` token Bearer. |
| Header chứa CR/LF/control character | Nguy cơ request smuggling/header injection | HTTP stack phải chặn; không để parser ứng dụng tự hợp thức hóa. |
| Token/header vượt kích thước quy định | Có thể gây tốn RAM/CPU hoặc vượt giới hạn proxy | Từ chối **trước** introspection, theo HTTP/server policy. |

**Lưu ý về HTTP status:** RFC 6750 định nghĩa `invalid_request` cho request thiếu tham số bắt buộc, tham số lặp, cơ chế gửi token không được hỗ trợ hoặc nhiều phương thức gửi token. Lỗi dạng này thường dùng **HTTP 400**. Với bearer token có cú pháp hợp lệ nhưng token bị từ chối sau xác minh, dùng **HTTP 401 `invalid_token`**. Tình huống thiếu token thường trả **401** cùng Bearer challenge nhưng không cần thông tin lỗi chi tiết. Máy chủ HTTP có thể trả **431 Request Header Fields Too Large** cho header quá lớn hoặc mã khác theo chính sách giới hạn, trước khi ứng dụng xử lý OAuth. Vì vậy không ép mọi lỗi format thành cùng một mã.

## 5. Format đúng không đồng nghĩa token hợp lệ

Tách ba ví dụ:

**Trường hợp A — sai cú pháp:**

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer abc def
```

Không cần gọi AS. Request không hợp lệ ở tầng bearer syntax.

**Trường hợp B — đúng cú pháp nhưng không được AS công nhận:**

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_unknown_567
```

RS có thể gửi introspection. Nếu AS trả `active: false`, RS từ chối token: **đúng format nhưng không hợp lệ**.

**Trường hợp C — token hợp lệ nhưng không được phép gọi endpoint:**

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "sub": "user-123"
}
```

Token có thể gọi `GET /orders/42` nếu chủ thể có quyền, nhưng không đủ `orders.write` để `POST /orders`. Điều này là **thiếu quyền**, không phải format sai. Ngược lại, token có `aud=billing-api` bị từ chối tại `orders-api` vì **sai audience**, dù token còn hoạt động.

## 6. Parser minh họa: kiểm tra Bearer header trước introspection

Ví dụ Python dưới đây áp dụng cú pháp Bearer theo RFC 6750, kiểm tra số lượng header và giới hạn độ dài do ứng dụng lựa chọn. Hàm **không xác minh token**, không phân tích JWT và không gọi AS.

```python
import re

# Bearer scheme case-insensitive; token có tập ký tự riêng.
BEARER = re.compile(
    r"Bearer +([A-Za-z0-9._~+/-]+={0,})",
    flags=re.IGNORECASE | re.ASCII,
)

MAX_AUTHORIZATION_VALUE_BYTES = 4096  # ví dụ chính sách, không phải RFC bắt buộc


class BearerInputError(Exception):
    def __init__(self, reason: str):
        self.reason = reason


def parse_bearer_header(authorization_values: list[str]) -> str:
    # HTTP adapter phải lấy tất cả giá trị header; không để proxy silently gộp.
    if not authorization_values:
        raise BearerInputError("missing_credentials")
    if len(authorization_values) != 1:
        raise BearerInputError("multiple_authorization_headers")

    value = authorization_values[0]
    if not isinstance(value, str):
        raise BearerInputError("malformed_header")

    # Chặn control characters trước mọi normalization.
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
        raise BearerInputError("malformed_header")
    try:
        raw_bytes = value.encode("ascii", errors="strict")
    except UnicodeEncodeError as exc:
        raise BearerInputError("malformed_header") from exc

    if len(raw_bytes) > MAX_AUTHORIZATION_VALUE_BYTES:
        raise BearerInputError("header_too_large")

    match = BEARER.fullmatch(value)
    if match is None:
        raise BearerInputError("malformed_or_unsupported_credentials")

    return match.group(1)  # giữ nguyên token, không lower/strip/decode
```

**Giới hạn của ví dụ:** HTTP framework/proxy có thể đã chuẩn hóa header trước khi đưa đến ứng dụng. Ứng dụng phải cấu hình nhất quán **vùng tin cậy ở ingress, gateway và backend**, nhất là với header trùng, khoảng trắng đầu/cuối, line folding và kích thước tối đa. Regex này minh họa cú pháp Bearer; nó **không thay thế** một HTTP parser chuẩn hoặc việc validate nội bộ của framework.

Trường hợp `Bearer  token` (hai dấu cách) vẫn phù hợp `1*SP`; không nên biến các khoảng trắng giữa scheme và token thành dữ liệu token. Trong khi đó, dấu cách **bên trong** token không được cho qua. Nếu hệ thống chọn chỉ cho phép đúng một dấu cách, đó là **chính sách chặt hơn** cần được tài liệu hóa và kiểm thử tương thích.

Khi parser trả token, bước tiếp theo phải là **xác minh token**, không trả ngay `200 OK`.

## 7. Có nên kiểm tra prefix, độ dài, base64url và cấu trúc nội bộ không?

AS có thể cố ý sinh token dưới dạng `opq_<random-base64url>`. RS có thể đặt kiểm tra định dạng nội bộ như một **bộ lọc trước introspection** để tiết kiệm tài nguyên và loại bỏ request rõ ràng không thuộc hệ thống.

Nhưng cần phân biệt:

| Kiểm tra cục bộ | Khi nào hữu ích | Không được suy luận |
| --- | --- | --- |
| Giới hạn kích thước tối đa | Bảo vệ CPU, RAM, header/proxy, AS introspection | Token ngắn hoặc dài hợp lệ/không hợp lệ chỉ dựa trên một con số không được thỏa thuận |
| Tiền tố `opq_` | Định tuyến/nhận biết một phiên bản token nếu AS cam kết | Mọi opaque token đều phải có tiền tố |
| Chỉ chấp nhận base64url | Phù hợp khi AS **chỉ** cấp base64url và không có token cũ khác | OAuth cấm `+`, `/`, `~` hoặc dấu `=` |
| Độ dài cố định | Có thể bắt lỗi sớm trong một phiên bản phát hành cố định | Giá trị dài đúng là token thật |
| Kiểm tra decode base64url chuẩn | Có ý nghĩa khi định dạng nội bộ là base64url xác định rõ | Decode được thì token active, đúng scope hoặc đúng audience |
| JWT gồm ba phần ngăn cách bởi dấu chấm | Chỉ áp dụng khi API đã được cấu hình nhận **JWT access token** | Opaque token bắt buộc giống JWT hoặc có thể giải mã thành JWT |

Ví dụ token được sinh từ 32 byte ngẫu nhiên và mã hóa base64url không padding thường dài **43 ký tự**, nhưng đó là lựa chọn phát hành, **không phải định dạng opaque token bắt buộc của OAuth 2.0**. Khi AS đổi phiên bản format hoặc cấp token cho nhiều loại client/issuer, các bộ lọc RS phải được cập nhật phù hợp trước khi rollout để tránh từ chối token hợp lệ.

**Quan trọng:** tiền tố và độ dài cũng không phải bí mật. Kẻ tấn công có thể tạo chuỗi đúng tiền tố, đúng độ dài; vì vậy RS vẫn phải introspect hoặc xác minh theo cơ chế tin cậy.

## 8. Introspection: phân biệt token sai format với token không hoạt động

Sau bước cú pháp hợp lệ, RS có thể dùng **RFC 7662 Token Introspection** để hỏi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_N9a7k2Q&token_type_hint=access_token
```

Thông tin Basic là placeholder, không phải credential hợp lệ. RS phải được AS xác thực và cấp quyền truy cập endpoint. Introspection request dùng form-encoding; **không gửi bearer token trong URL**. Nếu giá trị token chứa `+`, `&` hoặc ký tự dành riêng trong ngữ cảnh form, thư viện HTTP phải **mã hóa form đúng quy tắc** để AS nhận nguyên giá trị; đặc biệt ký tự `+` không được vô tình biến thành dấu cách.

AS có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "orders-api",
  "sub": "user-123",
  "exp": 1924992000
}
```

Hoặc:

```json
{
  "active": false
}
```

Theo RFC 7662, `active` là trường cốt lõi; những trường khác là tùy chọn theo đặc tả. Hợp đồng AS–RS phải bảo đảm RS có đủ metadata cần thiết để kiểm tra audience, scope, chủ thể và thời hạn theo chính sách API.

**Không đánh đồng hai tình huống:**

- AS trả `active: false`: có một **kết quả giao thức đáng tin cậy** cho biết token không hoạt động/không được AS công bố hoạt động.
- AS timeout, trả `5xx`, không thể xác thực caller hoặc kết nối TLS lỗi: **không có kết quả xác minh thành công**. RS phải xử lý lỗi phụ thuộc; không được tự tạo `active: true` hoặc coi timeout là `active: false` rồi làm sai thống kê sự cố.

Nếu RS đã có **cache introspection còn hiệu lực** theo chính sách, có thể dùng nó đúng TTL; nếu cache hết TTL thì phải xác minh lại. Không biến lỗi AS thành lý do dùng cache vô hạn.

## 9. Kiểm tra ở Authorization Server: không cho phép introspection bị dùng để dò token

Để bảo vệ AS và ngăn biến introspection thành dịch vụ dò token:

1. **Xác thực bên gọi introspection** trước khi trả thông tin về token. Không tin `client_id` hoặc `resource` do request tự khai như bằng chứng danh tính.
2. **Phân quyền bên gọi**: RS được phép biết trạng thái/token metadata liên quan đến resource của mình, không phải mọi token của mọi client.
3. **Giới hạn kích thước/tham số** trước khi tra cứu token. Với input thiếu `token`, request malformed hoặc tham số không hợp lệ, trả lỗi giao thức thích hợp; không truy vấn kho dữ liệu bằng chuỗi rỗng hoặc đối tượng parser lỗi.
4. **Kiểm tra lookup an toàn**: opaque token có thể được lưu dưới dạng fingerprint/HMAC để tránh database chứa raw bearer secret. Không ghi raw token vào log hoặc trace.
5. **Giới hạn tốc độ và tài nguyên** theo caller đáng tin cậy, có timeout, connection pool và biện pháp chống request flood.
6. **Không tiết lộ quá mức**: với token không được phép công bố, phản hồi `active: false` theo quy tắc RFC 7662; không tiết lộ “tồn tại nhưng thuộc client khác” hay metadata riêng tư.

Chính sách phân loại lỗi **của AS** khác chính sách lỗi **của RS**. Chẳng hạn RS thấy một bearer token đúng cú pháp nhưng AS trả `active: false` có thể đáp `401 invalid_token`; AS nhận introspection request không có credential xác thực phải từ chối **bên gọi introspection** chứ không trả trạng thái nội bộ token.

## 10. HTTP status và WWW-Authenticate cho từng nguyên nhân

RFC 6750 cung cấp các mã lỗi như `invalid_request`, `invalid_token`, `insufficient_scope`. API nên giữ ánh xạ nhất quán:

| Tình huống | HTTP thường gặp | Bearer challenge / thông tin lỗi |
| --- | --- | --- |
| Không có access token | `401 Unauthorized` | `WWW-Authenticate: Bearer realm="orders-api"` |
| Request gửi nhiều cách mang token hoặc credential bị lặp/mơ hồ | `400 Bad Request` | Có thể dùng `error="invalid_request"` theo RFC 6750 |
| Header Bearer sai cú pháp ở tầng ứng dụng | Thường `400` | `invalid_request` nếu áp dụng |
| Bearer token đúng cú pháp nhưng bị AS từ chối, hết hạn hoặc thu hồi | `401 Unauthorized` | `error="invalid_token"` |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden` | `error="insufficient_scope"`, có thể kèm `scope` cần thiết |
| Token sai audience | Thường `401` | Xử lý như token không hợp lệ cho API đó |
| Header vượt giới hạn của HTTP stack | `431` hoặc mã thích hợp | Có thể bị xử lý trước middleware OAuth |
| Introspection không sẵn sàng và không có cache hợp lệ | Có thể `503 Service Unavailable` | Không giả `invalid_token` hoặc cấp quyền mặc định |

Ví dụ lỗi request:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

Ví dụ token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Không trả lại raw token, chi tiết lookup, ID của user hoặc khóa hệ thống trong response. API có thể dùng thông báo lỗi ngắn và correlation ID để điều tra; chi tiết nội bộ cần được ghi an toàn ở hệ thống giám sát được phân quyền.

## 11. Những lỗi parsing có thể dẫn đến lỗ hổng

| Lỗi triển khai | Rủi ro | Cách phòng tránh |
| --- | --- | --- |
| Parser tự bỏ `"`, dấu phẩy hoặc ký tự lạ để “sửa” token | Hai bên proxy/RS có thể hiểu credential khác nhau | Từ chối định dạng mơ hồ; xác định một quy tắc chuẩn |
| Chấp nhận nhiều `Authorization` header rồi tùy ý lấy một | Request smuggling hoặc bypass theo tầng | Chặn header trùng, thống nhất proxy/backend |
| Tự `URL-decode` token từ header | Thay đổi giá trị bí mật, có thể gây nhầm lẫn | Giữ nguyên token value; chỉ form-encode khi làm introspection POST |
| Ép token về lowercase hoặc xóa `=` cuối | Biến token thành giá trị khác | Token là opaque secret; không normalize nội dung |
| Bắt token phải có ba phần JWT | Từ chối opaque token hợp lệ | Tách validate transport và loại token AS đã đăng ký |
| Chấp nhận `alg=none` hoặc chỉ decode JWT | Tin claim không có chữ ký xác minh | Nếu API nhận JWT, xác minh chữ ký và toàn bộ claim |
| Header/token không giới hạn kích thước | Tốn tài nguyên, tăng tải AS, lỗi proxy | Giới hạn kích thước trên mọi tầng |
| Introspect cả token sai cú pháp với tần suất cao | AS bị flood bởi request không cần thiết | Kiểm tra rẻ ở ingress, rate-limit và backoff |
| Log header `Authorization` để debug | Lộ bearer token có thể bị phát lại | Redact tại source, collector, trace và error monitoring |
| Cache kết quả `active: true` theo khóa không ràng buộc token/issuer | Có thể dùng nhầm metadata giữa API hoặc issuer | Khóa cache an toàn theo token fingerprint và ngữ cảnh |
| AS timeout thì tự coi token hợp lệ | Fail-open, truy cập không xác minh | Không cấp quyền khi thiếu kết quả hoặc cache hợp lệ |

**Bảo vệ chống replay:** một token đúng format và được AS xác minh vẫn có thể bị kẻ khác trình lại nếu bị lộ, vì Bearer token xác nhận quyền dựa trên việc **nắm giữ token**. HTTPS, thời hạn ngắn, scope/audience tối thiểu và bảo vệ nơi lưu trữ là thiết yếu; DPoP hoặc mTLS có thể ràng buộc token với bên gửi nếu hệ thống hỗ trợ.

## 12. Negative tests: kiểm thử đầu vào xấu trước khi lên production

Nên kiểm thử ở **ingress, API gateway và RS**, không chỉ một hàm regex:

| Trường hợp kiểm thử | Kỳ vọng |
| --- | --- |
| Không có header | `401` Bearer challenge, không gọi AS |
| `Bearer` không có token | Từ chối trước introspection |
| `Bearer abc def` | Từ chối request sai cú pháp |
| `Bearer "abc"` | Từ chối; không tự sửa token |
| `Bearer abc, Bearer def` | Từ chối credential mơ hồ |
| Hai `Authorization` header | Không cho parser chọn ngẫu nhiên một header |
| Bearer scheme viết `bEaReR` | Có thể chấp nhận scheme; **không đổi chữ token** |
| Token có `+`, `/`, `~` hoặc padding `=` | Không bị loại chỉ vì validator nhầm cú pháp RFC |
| Chuỗi token rất dài vượt policy | Bị chặn trước introspection |
| CRLF/control/non-ASCII trong header | Bị HTTP stack/parser từ chối |
| Chuỗi opaque đúng syntax nhưng không có trong AS | Introspection `active: false` → `401 invalid_token` |
| Token `active: true` nhưng sai audience | Từ chối, không dùng scope để bỏ qua audience |
| Token hợp lệ thiếu scope | `403 insufficient_scope` |
| Token hợp lệ có scope nhưng sai quyền tenant | Từ chối theo quyền đối tượng |
| Token bị thu hồi/hết hạn | `401 invalid_token` khi RS có trạng thái đủ mới |
| AS timeout, không có cache hợp lệ | Không trả tài nguyên; có thể `503` |
| Proxy dùng quy tắc header khác backend | Không có đường bypass hoặc yêu cầu bị phân tích khác nhau |
| Token nằm ở query/body ngoài cơ chế API cho phép | Không tự động tìm thêm token ở vị trí khác |
| Token xuất hiện trong request lỗi | Không bị ghi raw vào log, trace, analytics, DLQ |

Đối với giá trị có ký tự `+`, hãy kiểm thử **hai đường khác nhau**: header `Authorization` truyền raw token nguyên vẹn và request introspection `application/x-www-form-urlencoded` mã hóa token đúng quy tắc. Mục tiêu là bảo đảm token AS nhận được **chính xác bằng** token RS gửi đi, không bị chuẩn hóa sai.

## 13. Tình huống thực tế: một request bị từ chối vì “sai format”

Giả sử `sales-portal` được AS cấp opaque token `opq_example_X7kR9`, audience `orders-api`, scope `orders.read`.

**Bước 1:** Client gửi đúng:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_X7kR9
```

RS nhận một Bearer credential đúng cú pháp, introspect và được AS xác nhận `active: true`. RS vẫn phải kiểm tra audience, scope và quyền trên đơn hàng.

**Bước 2:** Một thư viện HTTP tùy chỉnh vô tình đặt dấu nháy:

```http
Authorization: Bearer "opq_example_X7kR9"
```

RS từ chối **trước introspection** vì dấu nháy không thuộc giá trị Bearer token theo cú pháp RFC 6750. **Không nên âm thầm xóa dấu nháy** để làm request “chạy được”.

**Bước 3:** Client sửa header nhưng gửi một token giả `opq_example_FAKE`. Chuỗi này có thể qua bước syntax; AS trả `active: false`; RS trả `401 invalid_token`. Đây là lỗi **token không hợp lệ**, không phải lỗi format.

**Bước 4:** Client dùng lại token thật nhưng cố gọi `POST /orders`. Nếu token chỉ có `orders.read`, RS trả `403 insufficient_scope`. Đổi format token không giúp có thêm quyền.

**Bước 5:** Khi AS gặp timeout, RS không được hiểu “không kiểm tra được” là token đúng format nên cho qua. Nó dùng cache còn TTL đã phê duyệt nếu có, hoặc từ chối xử lý theo chính sách lỗi hạ tầng.

Tình huống cho thấy một lỗi tích hợp có thể biểu hiện thành 400, 401 hoặc 403 tùy nguyên nhân. **Chẩn đoán đúng lớp lỗi** giúp sửa client/AS/RS phù hợp và tránh tạo workaround phá vỡ xác thực.

## 14. Checklist thiết kế bộ kiểm tra token sai format

- Endpoint chỉ chấp nhận **cơ chế mang token đã công bố**, ưu tiên `Authorization: Bearer` qua HTTPS.
- HTTP stack/gateway và RS có chính sách nhất quán cho **header trùng, token mơ hồ, ký tự control, khoảng trắng và giới hạn kích thước**.
- Parser hiểu scheme không phân biệt hoa/thường, nhưng **không sửa nội dung token**.
- Validator chỉ kiểm tra cú pháp Bearer và hợp đồng format AS đã thống nhất, không tự giả định opaque token phải giống JWT.
- Chuỗi đúng format vẫn được **introspect/kiểm tra bằng nguồn tin cậy**, không tự coi là active.
- Token bị AS từ chối, thiếu scope, sai audience và AS timeout có **đường xử lý lỗi riêng**, không trộn lẫn với request malformed.
- RS kiểm tra `audience`, `scope`, thời hạn, binding (nếu có) và **quyền đối tượng/tenant** trước khi cấp quyền.
- Token raw không xuất hiện trong log, trace, URL, analytics, snapshot test, error response hoặc cache key dễ quan sát.
- Cache introspection chỉ chứa metadata đáng tin cậy, TTL có giới hạn và không làm mờ trạng thái thu hồi.
- Đã có negative tests qua mọi đường vào API, kể cả lỗi proxy/header normalization, quá hạn, thu hồi và lỗi AS.

### Câu hỏi tự kiểm tra

1. Vì sao chuỗi `opq_abc123` đúng cú pháp Bearer không có nghĩa nó là access token hợp lệ?
2. Có thể áp dụng quy tắc “JWT thường có ba phần ngăn cách bởi hai dấu chấm” để kiểm tra mọi opaque token không? Vì sao?
3. Khi `Authorization: Bearer "abc"`, API nên từ chối hay tự xóa dấu nháy? Rủi ro là gì?
4. Tại sao không nên `URL-decode` token lấy từ Authorization header?
5. Phân biệt `invalid_request`, `invalid_token` và `insufficient_scope` theo RFC 6750.
6. Khi introspection timeout, RS có thể coi token là đúng định dạng nên cho phép truy cập không?
7. Nếu token có `+` và `/`, điều gì phải khác nhau giữa truyền token qua header và mã hóa token trong form body gửi tới AS?

**Ghi nhớ:** xử lý token sai format là bước **kiểm tra cú pháp và bảo vệ hệ thống ở ranh giới HTTP**, không phải toàn bộ xác minh access token. Với opaque token, chuỗi có vẻ đúng vẫn phải được AS công nhận qua introspection hoặc cơ chế xác minh tin cậy; RS tiếp tục kiểm tra audience, scope, thời hạn và quyền tài nguyên. Các trường hợp request malformed, token inactive, thiếu scope và AS unavailable cần được phân biệt rõ để hệ thống **không fail-open** và không làm lộ bearer secret.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7519 (JSON Web Token); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
