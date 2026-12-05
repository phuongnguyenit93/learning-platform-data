# Resource Server gọi token introspection trong OAuth 2.0

## 1. Vì sao Resource Server phải gọi introspection?

Trong OAuth 2.0, **Client** nhận access token từ **Authorization Server (AS)** rồi gửi token đến **Resource Server (RS)** để yêu cầu tài nguyên. RS phải xác định token có hiệu lực, được phát hành cho đúng API, có phạm vi quyền cần thiết và người gọi có được thao tác trên tài nguyên cụ thể hay không.

Với **opaque access token**, token thường chỉ là một chuỗi tham chiếu bí mật. RS không thể đọc chuỗi đó để tự kết luận chủ thể là ai, token còn hạn bao lâu hoặc có scope gì. Một cách phổ biến để RS xác minh là **OAuth 2.0 Token Introspection (RFC 7662)**: RS gửi token đến endpoint được AS công bố/cấu hình, AS kiểm tra trạng thái có thẩm quyền và trả metadata được phép cho bên yêu cầu.

Ví dụ: Client gửi `Authorization: Bearer otk_example_A` đến `orders-api`. API cần biết:

- Token này còn **active** hay đã hết hạn, bị thu hồi hoặc không được AS chấp nhận?
- Token có thuộc **issuer** tin cậy và dành cho **orders-api** theo ràng buộc audience không?
- Token có scope `orders.read` cho thao tác đang yêu cầu hay không?
- Chủ thể/Client liên quan có quyền đọc **đơn hàng số 42** hay không?

Introspection giúp trả lời các câu hỏi về **trạng thái và thuộc tính của token**. Quyết định **phân quyền trên đơn hàng 42** vẫn là trách nhiệm của RS. **`active: true` là điều kiện cần, không phải sự cho phép vô điều kiện.**

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, lời gọi introspection là giao điểm giữa việc AS quản lý token và RS thực thi bảo mật. Thiết kế phải đồng thời xét **scope, audience, thời hạn, thu hồi, cache và khả năng chịu lỗi**; xác minh nhanh mà chấp nhận token sai API hoặc đã thu hồi vượt giới hạn cho phép vẫn là thiết kế không an toàn.

## 2. Ai gọi ai? Phân biệt ba đường giao tiếp

| Đường giao tiếp | Mục đích | Dữ liệu tiêu biểu |
| --- | --- | --- |
| **Client → AS** | Xin cấp/gia hạn access token theo một OAuth grant phù hợp | Authorization code, client credentials hoặc refresh token |
| **Client → RS** | Gọi API được bảo vệ | `Authorization: Bearer <access-token>` |
| **RS → AS** | Kiểm tra access token qua introspection | Token cần kiểm tra, thông tin xác thực và quyền của RS |

RS **không gia hạn access token** khi gọi introspection. Token endpoint và refresh token grant dùng cho Client ↔ AS; introspection chỉ cung cấp thông tin để RS quyết định có chấp nhận token trong request hiện tại hay không.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: GET /orders/42 + Bearer opaque token
    R->>A: POST /introspect + xác thực RS
    A->>A: Xác minh token, grant, expiry, revocation
    A-->>R: active và metadata được phép
    R->>R: Kiểm tra issuer, audience, scope, quyền bản ghi
    alt Đủ điều kiện
        R-->>C: 200 OK + dữ liệu đơn hàng
    else Token hoặc quyền không hợp lệ
        R-->>C: 401/403 theo nguyên nhân
    end
```

Các vai trò là **logic**: AS và RS có thể ở các dịch vụ riêng hoặc cùng nền tảng. Đường đi introspection có thể được thay thế hoặc bổ sung bằng cơ chế tra cứu trạng thái đáng tin cậy khác tùy kiến trúc. **Không phải mọi access token OAuth 2.0 đều phải introspect**: JWT access token được ký thường có thể được RS xác minh cục bộ với khóa tin cậy, nhưng nếu cần thu hồi nhanh, JWT vẫn có thể cần kiểm tra trạng thái bổ sung.

## 3. Chuẩn bị trước khi thực hiện lời gọi

Trước khi viết đoạn mã gọi introspection, đội phát triển cần thống nhất **hợp đồng tin cậy giữa AS và RS**:

| Cấu hình | Ví dụ minh họa | Vì sao quan trọng? |
| --- | --- | --- |
| **Issuer tin cậy** | `https://auth.example.test` | Không nhận token từ AS bất kỳ |
| **Introspection endpoint** | `https://auth.example.test/introspect` | URL cố định từ cấu hình tin cậy, không lấy theo token hoặc input người dùng |
| **Xác thực RS tại AS** | Client authentication bằng Basic, mTLS hoặc phương thức được AS hỗ trợ | Chỉ bên được ủy quyền mới hỏi metadata token |
| **Audience của RS** | `https://orders-api.example.test` | Chặn token dành cho API khác |
| **Scope theo từng route** | `GET /orders/**` yêu cầu `orders.read` | Bảo vệ thao tác |
| **Claim/metadata bắt buộc** | `active`; có thể thêm `exp`, `aud`, `iss` theo hợp đồng | Tránh mặc nhiên cho phép khi dữ liệu bị thiếu |
| **Timeout và giới hạn retry** | Ví dụ timeout 500 ms, tối đa một retry có kiểm soát | Giữ API ổn định khi AS chậm |
| **Cache TTL và trễ thu hồi cho phép** | Ví dụ TTL dương tối đa 10 giây | Cân bằng hiệu năng và khả năng nhận biết revoke |
| **Định dạng log/metric** | Mã tương quan và nhóm kết quả | Quan sát được lỗi mà không lộ bearer token |

**Các giá trị thời gian và URL trên chỉ là ví dụ, không phải cấu hình chuẩn của OAuth 2.0.** Môi trường thật cần dựa vào p95/p99 latency của AS, mức tải, rủi ro dữ liệu và giới hạn thu hồi.

### Xác thực chính Resource Server

Introspection endpoint có thể tiết lộ thông tin nhạy cảm về token, Client, người dùng và quyền. AS phải bảo vệ endpoint và **xác thực, phân quyền bên gọi introspection** theo chính sách. Ví dụ RS có thể có credential riêng; cũng có thể dùng mTLS hoặc phương thức xác thực Client được hỗ trợ. Không nên dùng một credential chung có quyền đọc mọi token nếu kiến trúc cho phép chia nhỏ quyền.

Đừng nhầm **access token của Client** cần kiểm tra với **credential mà RS dùng để xác thực tại AS**: chúng phục vụ hai mục đích khác nhau. RS chỉ gửi credential introspection tới AS tin cậy, không đưa credential đó xuống Client hoặc vào `WWW-Authenticate` gửi cho người dùng.

## 4. Xây dựng HTTP request introspection đúng chuẩn

Theo RFC 7662, RS gửi HTTP **POST** đến introspection endpoint qua **TLS**, với body `application/x-www-form-urlencoded` chứa tham số `token`. Tham số `token_type_hint` là **tùy chọn**, giúp AS tối ưu tìm kiếm loại token nếu nó hỗ trợ.

Yêu cầu minh họa:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_A&token_type_hint=access_token
```

Trong trường hợp này:

1. `POST /introspect` là đường dẫn được RS lấy từ cấu hình AS tin cậy.
2. `Authorization: Basic ...` minh họa **cách RS xác thực với AS**; không dùng nguyên giá trị trong ví dụ. Phương thức thực tế phụ thuộc cấu hình AS.
3. `token=...` là access token do Client gửi tới RS; khi có ký tự đặc biệt phải được **form-encode** đúng chuẩn.
4. `token_type_hint=access_token` chỉ là gợi ý. AS có thể bỏ qua hint; **hint không chứng minh token hợp lệ và không thay thế kiểm tra token type**.
5. `Accept: application/json` yêu cầu phản hồi JSON và không thay thế việc kiểm tra `Content-Type`, HTTP status và dữ liệu trả về.

Ví dụ body cho token chứa ký tự cần encode:

```text
token=abc%2Bdef%2Fghi%3D&token_type_hint=access_token
```

Nên dùng thư viện HTTP/form encoder chuẩn, không tự nối token thô vào chuỗi URL. **Không đưa token vào query string của introspection URL, log, metric, trace hoặc thông báo lỗi**: bearer token là credential có thể bị lạm dụng nếu rò rỉ.

### Những việc không nên làm khi gọi endpoint

- Không nhận `introspection_url` từ request của Client. Token độc hại không được chỉ đạo RS gửi credential đến một host tùy ý; đây còn là rủi ro SSRF và rò rỉ credential.
- Không cho phép thư viện HTTP tự theo redirect không tin cậy cùng với header xác thực hoặc token cần kiểm tra. Cấu hình endpoint phải xác định rõ đích đến.
- Không bỏ kiểm tra chứng chỉ TLS để “chạy được” trong môi trường thử nghiệm rồi giữ nguyên cấu hình khi triển khai.
- Không truyền refresh token đến RS hoặc coi introspection là công cụ gia hạn access token.
- Không giả định rằng nhìn chuỗi có tiền tố `otk_` là đủ để khẳng định loại, issuer hoặc độ an toàn của token.

## 5. Đọc phản hồi: `active` và metadata

Khi introspection thành công, AS trả **JSON object có trường `active` kiểu boolean**. Phản hồi minh họa cho access token còn hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read orders.list",
  "client_id": "dashboard-client",
  "sub": "user-123",
  "token_type": "Bearer",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "iat": 1893455400,
  "exp": 1893456000
}
```

Các timestamp ở đây là **Unix time minh họa**; không nhất thiết liên quan đến thời điểm trong các ví dụ khác. Các trường ngoài `active` **không bắt buộc xuất hiện trong mọi phản hồi RFC 7662**. Một token dùng `client_credentials` có thể không có `sub` đại diện người dùng; một AS cũng có thể chỉ cung cấp một số trường cho RS cụ thể.

| Trường | Cách hiểu | RS cần lưu ý |
| --- | --- | --- |
| `active` | AS coi token còn hoạt động trong ngữ cảnh introspection | **Phải đúng kiểu boolean và là `true`** trước khi xét các điều kiện khác |
| `scope` | Danh sách scope, thường là chuỗi cách nhau bằng dấu cách | So khớp scope **theo phần tử**, không tìm chuỗi con |
| `client_id` | Client được cấp token | Không dùng làm bằng chứng rằng Client có quyền với mọi dữ liệu |
| `sub` | Chủ thể liên quan nếu có | Không phải mọi grant đều đại diện cho người dùng |
| `aud` | Đối tượng/API mà token hướng đến | Đối chiếu định danh RS theo hợp đồng; có thể là chuỗi hoặc danh sách |
| `iss` | Issuer phát hành token | Khi có yêu cầu issuer, kiểm tra đúng giá trị tin cậy |
| `exp` | Thời điểm token hết hạn (Unix timestamp) | Không cho token/cache sống vượt thời hạn |
| `iat` | Thời điểm phát hành (Unix timestamp) | Không nhầm với thời điểm hết hạn |
| `nbf` (nếu có) | Thời điểm sớm nhất token có hiệu lực | Cần xét quy tắc thời gian theo hợp đồng |
| `token_type` (nếu có) | Loại token, ví dụ `Bearer` | Không suy từ token type rằng mọi audience/scope đều hợp lệ |

Phản hồi cho token không còn hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 không đồng nghĩa token hợp lệ**. Nó chỉ chứng tỏ endpoint đã xử lý yêu cầu introspection theo giao thức; RS phải đọc `active`. `active: false` có thể vì token hết hạn, bị thu hồi, không tồn tại hoặc AS không cho phép tiết lộ token là hoạt động trong ngữ cảnh người gọi. Không suy đoán chính xác nguyên nhân từ một phản hồi inactive.

Ngược lại, nếu introspection endpoint trả `401` do **credential của RS** sai, đó là lỗi giữa RS và AS; không đồng nghĩa access token của Client bị sai. RS cần ghi nhận sự cố hệ thống một cách an toàn, không trả nguyên lỗi chứa credential cho Client.

## 6. Từ kết quả introspection đến quyết định truy cập

Một RS có thể dùng chính sách từ chối theo thứ tự sau:

```mermaid
flowchart TD
    A[Nhận request API] --> B{Có Bearer token hợp lệ về cú pháp?}
    B -- Không --> X[401 - yêu cầu token]
    B -- Có --> C[Tra cache hợp lệ hoặc introspect]
    C --> D{Xác minh được metadata tin cậy?}
    D -- Không --> Y[Không cấp quyền, báo lỗi phù hợp]
    D -- Có --> E{active là boolean true?}
    E -- Không --> Z[401 - invalid token]
    E -- Có --> F{Còn hạn và đúng issuer/audience?}
    F -- Không --> Z
    F -- Có --> G{Có scope cần thiết?}
    G -- Không --> W[403 - insufficient scope]
    G -- Có --> H{Được quyền trên đối tượng cụ thể?}
    H -- Không --> V[403 hoặc 404 theo chính sách API]
    H -- Có --> I[Thực hiện nghiệp vụ]
```

Quy trình minh họa bằng giả mã:

```text
function authorize_api_request(request, required_scope, resource_id):
    token = parse_bearer_token_from_authorization_header(request)
    if token thiếu hoặc sai cú pháp:
        reject_401_with_bearer_challenge()

    result = get_valid_cache_entry(token)
    if result không có:
        result = call_trusted_introspection_endpoint(token)

    if introspection bị timeout/lỗi mạng/không được xác thực:
        fail_closed_with_operational_error()   # ví dụ HTTP 503

    if result.active is not exactly boolean true:
        reject_401_invalid_token()

    if token quá hạn hoặc metadata bắt buộc bị thiếu:
        reject_401_invalid_token()
    if result.iss không đúng issuer tin cậy theo hợp đồng:
        reject_401_invalid_token()
    if result.aud không chứa định danh API hiện tại:
        reject_401_invalid_token()

    scopes = split_scope_string_into_exact_tokens(result.scope)
    if required_scope not in scopes:
        reject_403_insufficient_scope()

    if not allowed_to_access_record(result, resource_id):
        reject_403_or_404_by_api_policy()

    process_request()
```

Đây là **giả mã**, không phải implementation đầy đủ của một framework. Những ràng buộc bắt buộc (như `iss`, `aud`, `exp`) phải được quy định rõ trong hợp đồng RS–AS. Nếu phản hồi introspection không chứa trường mà chính sách của RS yêu cầu thì **từ chối**, không tự suy ra “được phép”. RS cũng phải xét ngữ cảnh Client, tenant, loại token, sender binding nếu hệ thống sử dụng.

### Scope không thay thế quyền nghiệp vụ

Với `GET /orders/42`, scope `orders.read` cho biết token có khả năng thực hiện loại thao tác đọc, nhưng RS còn phải bảo đảm đơn hàng 42 thuộc đúng người dùng, tổ chức hoặc nhóm quyền. Một lỗi phổ biến là chỉ kiểm tra `active: true` và scope rồi trả dữ liệu của bất kỳ `orderId` nào Client yêu cầu, gây lỗ hổng truy cập đối tượng.

Nếu `scope` là chuỗi `orders.readonly` thì **không có** scope `orders.read`. Dùng `scope.split(" ")` rồi so khớp chính xác phần tử sau khi chuẩn hóa khoảng trắng phù hợp; không dùng `scope.includes("orders.read")`.

## 7. Phân biệt đúng HTTP 401, 403 và 503

Mã phản hồi tới Client cần dựa vào **lỗi ở RS**, không sao chép nguyên HTTP status của AS:

| Tình huống | Mã trả về Client thường phù hợp | Lý do |
| --- | --- | --- |
| Client không đưa bearer token tới RS | **401** kèm `WWW-Authenticate: Bearer` | Chưa có credential cho API |
| Introspection thành công, `active: false` | **401**, có thể `error="invalid_token"` | Token không hợp lệ |
| Token hết hạn, sai issuer/audience hoặc không đáp ứng ràng buộc bắt buộc | **401**, khi phù hợp với hợp đồng API | Không chấp nhận token này |
| Token hợp lệ nhưng thiếu scope | **403**, có thể `error="insufficient_scope"` | Token thiếu quyền cho thao tác |
| Token đủ scope nhưng không được truy cập bản ghi | **403** hoặc **404** theo chính sách che giấu sự tồn tại tài nguyên | Quyền nghiệp vụ không cho phép |
| AS timeout/`5xx`, không có cache hợp lệ | **503** hoặc mã lỗi hạ tầng phù hợp hợp đồng API | RS không thể xác minh token |
| Credential của RS bị AS từ chối tại introspection | Lỗi hạ tầng tại RS; thường **503** cho Client | Sai cấu hình hoặc quyền của RS; không phải lỗi đăng nhập Client |

RFC 6750 mô tả cách sử dụng bearer token và header `WWW-Authenticate`. Ví dụ RS trả lỗi token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Với token có hiệu lực nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Không gửi trong phản hồi lỗi các giá trị access token, credential RS, payload introspection đầy đủ hoặc lý do nội bộ nhạy cảm. Phân biệt lỗi token với outage giúp Client tránh tự động “đăng xuất” hàng loạt người dùng khi AS tạm gián đoạn.

## 8. Caching introspection: nhanh hơn nhưng chậm nhận biết thu hồi

Nếu mỗi request API đều dẫn đến một lượt introspection từ xa, độ trễ và tải tại AS có thể tăng cao. RS thường cache **kết quả introspection đã xác minh** cho cùng token trong khoảng thời gian có giới hạn.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache của RS
    participant A as Authorization Server
    C->>R: Request với opaque token
    R->>K: Tìm metadata theo khóa cache an toàn
    alt Cache hit và còn trong TTL
        K-->>R: Metadata đã xác minh
    else Cache miss hoặc hết hạn
        R->>A: Introspect token
        A-->>R: active và metadata
        R->>K: Cache khi chính sách cho phép
    end
    R->>R: Kiểm tra lại chính sách và quyền trên bản ghi
    R-->>C: Phản hồi theo quyết định
```

### 8.1. Giới hạn thời gian cache

Một chính sách đơn giản cho **cache dương** (`active: true`):

```text
remaining_lifetime = exp - now               # khi AS cung cấp exp
ttl = min(
    maximum_introspection_cache_ttl,
    remaining_lifetime,
    other_security_policy_limits
)

if ttl <= 0:
    reject_or_skip_cache()
else:
    cache_verified_metadata_for(ttl)
```

Nếu `exp` bị thiếu, RS cần hợp đồng với AS về độ dài phiên và điều kiện cache: có thể không cache hoặc dùng TTL rất bảo thủ nếu chính sách cho phép. **Không coi thiếu `exp` là token sống vô hạn**. Với các RS bắt buộc phải biết `exp`, thiếu trường đó là điều kiện từ chối ngay.

Ví dụ introspection lúc **10:00:00** trả `active: true`; RS cache 30 giây. AS thu hồi token lúc **10:00:05**, nhưng request lúc **10:00:12** vẫn có thể được xử lý dựa vào cache cũ. Khi cache hết hạn lúc 10:00:30, RS phải tra trạng thái lại. Nếu yêu cầu thu hồi có hiệu lực tại mọi RS trong **tối đa 10 giây**, cache 30 giây không đáp ứng khi thiếu invalidation hoặc cơ chế bổ sung.

Thời gian phát hiện thực tế còn phụ thuộc đồng bộ giữa các instance AS/RS, lag phân tán và nguồn thời gian. TTL 30 giây trong ví dụ không phải cấu hình bắt buộc của RFC 7662.

### 8.2. Khóa cache và an toàn dữ liệu

RS cần bảo đảm cache không trộn metadata giữa:

- Hai giá trị token khác nhau, kể cả chuỗi có tiền tố giống nhau.
- Hai issuer/Authorization Server khác nhau.
- Các tenant, audience hoặc RS policy khác nhau khi cùng token có thể được đánh giá khác nhau theo ngữ cảnh.
- Các phiên bản chính sách hoặc xác thực introspection khác nhau khi sự thay đổi ảnh hưởng quyền truy vấn metadata.

Nếu cache dùng token làm khóa, cần bảo vệ khỏi việc token xuất hiện trong log, debugger, metric hoặc giao diện quản trị. Một hướng là dùng fingerprint/HMAC nội bộ với khóa bí mật thích hợp để làm cache key; không dùng hash token như **bằng chứng quyền truy cập** hoặc công khai fingerprint ra ngoài.

### 8.3. Cache âm và đồng bộ thu hồi

`active: false` có thể cache ngắn nếu chính sách cho phép, nhưng cần phân biệt với **lỗi mạng hoặc AS không sẵn sàng**. **Không cache timeout, HTTP 5xx hoặc phản hồi JSON lỗi dưới dạng inactive hoặc active** rồi tự suy ra trạng thái token.

AS có thể phát sự kiện thu hồi để RS chủ động xóa cache dương, nhưng đây là **bổ sung kiến trúc**, cần bảo vệ tính xác thực, cơ chế gửi lại và chống bỏ sót sự kiện. Một RS lỡ sự kiện vẫn phải có TTL trần giới hạn trạng thái cũ. Không kéo dài TTL khi AS gặp sự cố nếu chính sách không cho phép.

## 9. Độ trễ, throughput và giới hạn tải của introspection

Khi cache miss, thời gian xử lý một request thường gồm:

```text
T_request ≈ T_read_bearer
          + T_cache_lookup
          + T_introspection_if_miss
          + T_validate_metadata
          + T_business_authorization
          + T_business_handler
```

Trong đó `T_introspection_if_miss` chứa network round trip, hàng đợi tại AS và kiểm tra trạng thái. Nếu RS và AS ở hai vùng khác nhau, độ trễ mạng có thể chi phối **p95/p99** ngay cả khi đa số request được cache.

Để ước lượng tải lên AS:

```text
introspection_requests_per_second
    ≈ api_requests_per_second × (1 − cache_hit_ratio)
```

Ví dụ RS xử lý **10.000 API request/giây** và tỷ lệ cache hit 95% thì AS nhận khoảng **500 introspection request/giây**, chưa tính retry, lượt đồng thời bị trùng hoặc yêu cầu từ các RS khác. Đây là phép tính minh họa; cache hit phải được đo trên traffic thực, vì nhiều token dùng một lần sẽ tạo cache miss rất khác traffic lặp cùng token.

Tăng TTL có thể giảm lượng introspection nhưng **mở rộng cửa sổ chấp nhận trạng thái cũ sau thu hồi**. Tối ưu nên dựa trên cả **p99 latency, AS RPS, cache hit, giới hạn thu hồi và mức khả dụng**, không chỉ độ trễ trung bình.

### Tránh cache stampede

Nếu 100 request cùng token đến RS khi cache vừa hết hạn, không nên mặc định tạo 100 lời gọi introspection đồng thời. Có thể dùng **single-flight theo cache key**, cho những request trùng khóa cùng chờ một lượt introspection đang chạy. Với nhiều instance RS, cần cân nhắc cache dùng chung hoặc cơ chế tránh đồng bộ các miss gây quá tải. Dù gộp request, từng API request vẫn phải kiểm tra scope và phân quyền tài nguyên riêng.

## 10. Xử lý lỗi và khả năng chịu lỗi: không cho qua khi chưa xác minh được

Gọi introspection đặt AS và đường mạng RS–AS vào tuyến xử lý của những cache miss. Xét các trường hợp:

| Trường hợp | RS nên hành động gì? | Điều cần quan sát |
| --- | --- | --- |
| AS trả `200` và `active: true` với metadata đủ | Tiếp tục kiểm tra quyền | Latency, cache, tỷ lệ chấp nhận |
| AS trả `200` và `active: false` | Từ chối token | Inactive count, không phơi bày lý do AS |
| AS trả `401` khi RS introspect | Không coi token Client sai; xử lý lỗi cấu hình/xác thực RS | Cảnh báo credential hoặc quyền của RS |
| AS trả `5xx` hoặc timeout | Không cấp quyền nếu không có cache hợp lệ | Tỷ lệ lỗi, timeout, retry, khả dụng |
| AS trả JSON sai schema hoặc thiếu `active` | Không tin phản hồi; lỗi xác minh | Schema/error metrics, cảnh báo tích hợp |
| Cache dương còn hạn và policy cho phép | Có thể dùng metadata cache, kiểm tra quyền request | Độ trễ trạng thái so với AS |
| Cache dương hết TTL và AS vẫn lỗi | **Không tự gia hạn TTL** | 503 và cảnh báo outage |

**Fail closed** nghĩa là RS không cấp quyền khi thiếu bằng chứng hợp lệ. Điều này **không có nghĩa cứ gặp timeout là trả `401 invalid_token`**: mất khả năng kết nối AS là sự cố xác minh, thường nên phản ánh như lỗi dịch vụ để Client và vận hành không nhầm thành “đăng nhập sai”.

Biện pháp vận hành nên có:

1. **Timeout ngắn, có ngân sách rõ** cho introspection, phù hợp SLA/SLO API và mạng thực tế.
2. **Tái sử dụng kết nối TLS** qua connection pool; giới hạn kết nối và request đồng thời.
3. **Retry ít lần và có backoff/jitter** cho lỗi tạm thời phù hợp; tránh nhân đôi tải khi AS đang quá tải.
4. **Circuit breaker/rate limiting** khi số lỗi AS tăng; phản hồi có kiểm soát thay vì treo thread vô thời hạn.
5. **Single-flight và cache có TTL an toàn** để giảm thừa lời gọi; xác định cách xử lý khi cache bị xóa hoặc instance mới khởi động.
6. **AS có dự phòng và giám sát**, đồng bộ trạng thái thu hồi theo yêu cầu an ninh, không chuyển sang một issuer/endpoint tùy ý khi lỗi.

Không cho phép bypass introspection bằng một “development flag” có thể bật tùy ý trong production. Nếu hệ thống bắt buộc phải phục vụ trong lúc AS không hoạt động, giải pháp phải được thiết kế trước bằng mô hình xác minh và giới hạn bảo mật được chấp thuận, thay vì mặc định `active=true` khi mất mạng.

## 11. Mẫu triển khai: hàm xác minh introspection ở RS

Ví dụ dưới đây là **pseudocode kiểu JavaScript**, tập trung vào trình tự an toàn. Các hàm HTTP, cache và kiểm tra quyền là giao diện giả định, không phải thư viện hoàn chỉnh:

```javascript
async function authorizeOrderRequest(request, orderId) {
  const accessToken = parseBearerToken(request.headers.authorization);
  if (!accessToken) {
    return unauthorized('Bearer');
  }

  // Khóa cache phải tách issuer/RS/tenant khi chính sách yêu cầu.
  const cacheKey = keyedFingerprintForCache({
    issuer: TRUSTED_ISSUER,
    audience: ORDERS_API_AUDIENCE,
    token: accessToken,
  });

  let metadata = introspectionCache.getValid(cacheKey);
  if (!metadata) {
    try {
      // POST form-urlencoded qua TLS đến URL AS cố định.
      // Xác thực RS với AS bằng credential/phương thức đã đăng ký.
      metadata = await introspectWithTimeout(accessToken);
      if (!metadata || typeof metadata.active !== 'boolean') {
        throw new IntrospectionProtocolError();
      }
    } catch (error) {
      // Không biến timeout hoặc lỗi xác thực RS thành token hợp lệ.
      reportIntrospectionFailureWithoutToken(error);
      return serviceUnavailable();
    }

    if (metadata.active === true) {
      // TTL giới hạn theo chính sách và exp khi hiện diện.
      introspectionCache.putIfSafe(cacheKey, metadata);
    }
  }

  if (metadata.active !== true) return invalidToken();
  if (!hasRequiredIssuerAudienceAndLifetime(metadata, {
    issuer: TRUSTED_ISSUER,
    audience: ORDERS_API_AUDIENCE,
  })) return invalidToken();

  const scopes = new Set((metadata.scope ?? '').trim().split(/\s+/));
  if (!scopes.has('orders.read')) {
    return forbiddenInsufficientScope('orders.read');
  }

  // Chính sách dữ liệu phải đánh giá cho từng đơn hàng.
  if (!(await canReadOrder(metadata, orderId))) {
    return forbiddenByBusinessPolicy();
  }
  return loadOrder(orderId);
}
```

Ví dụ cố ý tách `introspectWithTimeout`, `hasRequiredIssuerAudienceAndLifetime` và cache ra các hàm. Khi triển khai thật, cần bổ sung giới hạn kích thước header và phản hồi, chống redirect, xử lý claim kiểu dữ liệu bất thường, cách quản lý credential RS, sender-constrained token nếu có, telemetry và kiểm thử cạnh tranh cache.

**Không dùng `metadata.active || true`, không gán `active=true` để xử lý lỗi**, cũng không trả quyền chỉ vì cache có bản ghi của token trước đó. Cache chỉ hợp lệ khi kết quả được xác minh và còn trong thời hạn theo chính sách.

## 12. Các lỗi tích hợp dễ mắc phải

### Lỗi 1: gọi introspection với token trong URL

```text
SAI: GET /introspect?token=otk_secret...
ĐÚNG: POST /introspect
      Content-Type: application/x-www-form-urlencoded
      token=otk_secret...  # body đã được encode
```

Đưa bearer token vào URL tăng khả năng token xuất hiện trong access log, browser history, proxy và hệ thống giám sát. RFC 7662 yêu cầu POST tới endpoint introspection.

### Lỗi 2: bỏ qua sự khác biệt giữa `active: false` và AS outage

```text
SAI:
try introspection()
catch timeout:
    return active_true

ĐÚNG:
try introspection()
catch timeout:
    if cache vẫn còn hạn và chính sách cho phép:
        dùng cache
    else:
        không cấp quyền và trả lỗi phù hợp
```

### Lỗi 3: tin scope bằng so khớp chuỗi con

```text
SAI:  "orders.read" in "orders.readonly"
ĐÚNG: "orders.read" là một phần tử scope riêng biệt
```

### Lỗi 4: tin `active: true` mà không kiểm tra audience

Token hợp lệ tại AS nhưng cấp cho `billing-api` không được tự động dùng tại `orders-api`. Nếu metadata theo hợp đồng bắt buộc có `aud` mà AS không trả, RS phải từ chối và báo lỗi cấu hình/tích hợp phù hợp.

### Lỗi 5: cache quá lâu, không kiểm thử thu hồi

Tăng TTL từ 10 giây lên 10 phút có thể giảm tải introspection nhưng cũng kéo dài thời gian RS có thể không nhận biết token đã bị thu hồi. Chọn TTL theo ngân sách thu hồi và đo **end-to-end** sau khi AS xử lý revoke.

### Lỗi 6: lấy URL introspection từ dữ liệu không tin cậy

Một Client độc hại có thể khiến RS gửi token và credential tới hệ thống của kẻ tấn công nếu RS đi theo URL từ header/body. Endpoint phải đến từ **cấu hình issuer đã tin cậy** và có kiểm tra TLS.

## 13. Giám sát introspection mà không làm lộ bí mật

Vì introspection nằm trên đường truy cập API, đội vận hành cần biết tính đúng đắn lẫn hiệu năng:

| Metric/audit | Mục đích | Điều phải tránh |
| --- | --- | --- |
| `introspection_requests_total` | Đếm tổng số lượt RS hỏi AS | Không gắn raw token vào nhãn metric |
| `introspection_latency_ms` p50/p95/p99 | Tìm nghẽn mạng/AS gây chậm API | Không log request body chứa token |
| `introspection_cache_hit_ratio` | Đánh giá hiệu quả cache | Không dùng cache hit đơn độc để tối ưu an ninh |
| `introspection_errors_total` theo nhóm timeout/HTTP/protocol | Phân biệt lỗi hạ tầng và token không hoạt động | Không biến `active:false` thành lỗi kết nối |
| `token_denials_total` theo invalid_token/insufficient_scope/audience/policy | Điều tra thay đổi quyền hoặc sai tích hợp | Không tiết lộ metadata cá nhân cho Client |
| `revocation_propagation_delay` | Đo thời gian từ revoke tại AS tới RS ngừng chấp nhận | Không chỉ đo lúc AS cập nhật database |
| `introspection_concurrent_requests` | Phát hiện cache stampede và retry storm | Không để AS quá tải vô hạn khi cache miss |

Một log sự kiện nội bộ có thể dùng **request ID**, **issuer ID**, **RS ID**, nhóm kết quả và latency. Nếu cần liên kết các lần gặp cùng token, dùng fingerprint/HMAC được bảo vệ theo chính sách; không ghi nguyên access token, refresh token hoặc credential RS. Giới hạn thời gian lưu, phân quyền audit và tránh dùng giá trị người dùng làm nhãn metric có cardinality quá cao.

## 14. Kịch bản kiểm thử cho lời gọi introspection

| Kịch bản | AS/RS được thiết lập như thế nào? | Kết quả mong đợi |
| --- | --- | --- |
| Token hợp lệ, đủ scope/audience | AS trả `active: true`, metadata hợp lệ, chủ thể có quyền dữ liệu | RS cho phép request đúng tài nguyên |
| Token hết hạn hoặc thu hồi | AS trả `active: false` | RS trả `401` và không phục vụ dữ liệu |
| Token không tồn tại | AS không nhận ra token | RS từ chối, không tiết lộ việc token có từng tồn tại |
| Token hợp lệ nhưng thiếu scope | AS trả `active: true` nhưng scope không đủ | RS trả `403` khi phù hợp |
| Token đúng scope nhưng sai audience | `aud` chỉ chứa API khác | RS từ chối token |
| Token đúng scope/audience nhưng không có quyền trên bản ghi | RS kiểm tra đơn hàng thuộc tổ chức khác | RS từ chối theo chính sách nghiệp vụ |
| Introspection trả `200` nhưng thiếu `active` | JSON không đúng hợp đồng | Không cấp quyền, báo lỗi tích hợp |
| AS từ chối credential của RS | Introspection trả `401` hoặc `403` theo cấu hình | RS không đồng nhất với token Client sai; phát cảnh báo |
| Timeout hoặc `5xx` không có cache hợp lệ | Cắt kết nối AS | RS fail closed, có thể trả `503` |
| Timeout khi cache còn hạn | Mô phỏng lỗi AS, cache dương còn TTL | Chỉ dùng cache nếu chính sách cho phép |
| Cache hết hạn nhưng AS vẫn lỗi | TTL vượt giới hạn | Không tự dùng stale cache |
| Thu hồi khi cache còn hạn | AS revoke trước `exp` | Đo thời điểm từng RS chặn token, không vượt ngân sách đã cam kết |
| Nhiều request cùng token và cache miss | Tạo concurrency cao | Single-flight/cache tránh fan-out không cần thiết |
| Introspection URL/redirect độc hại | Client cố đưa host khác | RS vẫn chỉ gọi AS tin cậy, không rò credential |
| Metadata sai kiểu hoặc response quá lớn | AS/mock trả giá trị bất thường | RS từ chối an toàn, không crash/cho qua |

Nên dùng **mock AS có thể kiểm soát trạng thái và lỗi** để kiểm thử contract; đồng thời có bài kiểm thử tích hợp với AS thật để xác nhận phương thức xác thực, field, scope/audience, TTL và revocation. Tránh viết test chỉ kiểm tra “đã gọi endpoint” mà không chứng minh quyết định truy cập cuối cùng ở RS.

## 15. Tình huống thực tế: API đọc đơn hàng khi AS bị gián đoạn

Giả sử `orders-api` xử lý 8.000 request/giây; 97% request tái sử dụng token đã có trong cache introspection. RS cấu hình TTL dương tối đa 15 giây, đồng thời yêu cầu thu hồi phải được phát hiện trong ngân sách an ninh đã thống nhất.

- **Trạng thái bình thường:** 97% request tra cache; khoảng `8.000 × 3% = 240` lượt introspection/giây đến AS, trước khi tính các retry hoặc miss trùng.
- **AS tăng latency:** một số cache miss chờ lâu và p99 API tăng. RS áp dụng timeout, giới hạn concurrency, cảnh báo latency và giảm retry storm.
- **AS tạm gián đoạn:** những request có cache dương còn hạn có thể tiếp tục được đánh giá theo chính sách; request chưa có kết quả tin cậy hoặc cache hết hạn **không được tự cho qua**.
- **Quản trị viên thu hồi token:** nếu RS vẫn giữ cache dương cũ, việc chặn có thể trễ tới TTL hoặc sớm hơn nếu cơ chế invalidation hoạt động. Việc này phải được đo và so sánh với cam kết an ninh.
- **AS phục hồi:** RS tiếp tục introspection khi cần; mỗi instance phải tránh dùng kết quả cache đã quá hạn hoặc trộn nhầm tenant/issuer.

Ví dụ này cho thấy **tối ưu cache không thể tách khỏi giới hạn thu hồi**. Tăng cache hit chưa đủ để kết luận hệ thống tốt hơn nếu token bị thu hồi vẫn được chấp nhận lâu hơn thời gian cho phép.

## 16. Các câu hỏi tự kiểm tra

1. Vì sao RS dùng opaque access token thường phải hỏi AS qua introspection, trong khi JWT ký có thể được xác minh cục bộ?
2. Trong `POST /introspect`, đâu là khác biệt giữa `token` cần kiểm tra và credential dùng xác thực chính RS?
3. `token_type_hint=access_token` có bắt buộc không, và có giúp xác nhận token chắc chắn thuộc loại access token không?
4. Vì sao `HTTP 200` từ introspection endpoint chưa đủ để cho phép gọi API?
5. Khi introspection trả `active: true` và `scope=orders.read`, RS cần kiểm tra gì trước khi trả đơn hàng số 42?
6. Nếu RS yêu cầu `aud` nhưng AS không trả thuộc tính đó, nên xử lý ra sao?
7. Nếu AS timeout, RS có được xem token là `active: true` chỉ vì đã từng thấy token hợp lệ trước đó nhưng cache đã hết TTL không?
8. Cache introspection TTL 30 giây ảnh hưởng thế nào đến thời gian nhận biết thu hồi token?
9. Với 10.000 API request/giây và cache hit 95%, AS nhận khoảng bao nhiêu lượt introspection/giây (bỏ qua retry)?
10. Vì sao cần phân biệt lỗi `401` của introspection endpoint với lỗi `401` mà RS trả cho Client?
11. Làm thế nào để không làm lộ token khi log hoặc thống kê lỗi introspection?
12. Cần kiểm thử những tình huống nào để khẳng định RS fail closed khi AS mất kết nối?

**Ghi nhớ:** Gọi introspection là thao tác **Resource Server gửi opaque access token đến Authorization Server qua endpoint tin cậy, được bảo vệ**, để nhận trạng thái `active` và metadata phục vụ xác minh. RS phải kiểm tra **đúng issuer, audience, scope, thời hạn và quyền trên tài nguyên cụ thể**, đồng thời phân biệt **token không hoạt động** với **không thể liên hệ AS**. Cache giảm độ trễ và tải nhưng phải giới hạn theo thời hạn token và ngân sách thu hồi; khi thiếu bằng chứng hợp lệ, RS phải **từ chối an toàn**.
