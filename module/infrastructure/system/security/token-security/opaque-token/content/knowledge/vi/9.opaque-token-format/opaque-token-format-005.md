# Token identifier trong định dạng opaque access token

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích **token identifier** trong hệ thống **opaque access token** và phân biệt **giá trị token dùng làm Bearer credential**, **định danh bản ghi nội bộ** và **claim `jti` của JWT**.
- Mô tả cách Authorization Server (AS) phát sinh token khó đoán bằng **bộ sinh số ngẫu nhiên mật mã (CSPRNG)** và ánh xạ token tới trạng thái được quản lý ở phía máy chủ.
- Phân biệt **độ dài chuỗi**, **cách mã hóa** và **số bit entropy**; đánh giá nguy cơ token tuần tự, dễ đoán hoặc bị trùng.
- Thiết kế cách lưu **dấu tra cứu có khóa (HMAC)** và metadata phục vụ cấp token, introspection, hết hạn và thu hồi mà không cần lưu token Bearer dạng rõ.
- Hiểu luồng Resource Server (RS) hỏi AS qua **OAuth 2.0 Token Introspection** theo RFC 7662, cũng như vai trò của scope, audience, thời hạn, cache và xử lý lỗi.
- Nhận biết rủi ro khi nhầm identifier với quyền truy cập hoặc để lộ token trong URL, nhật ký, cơ sở dữ liệu và thông tin theo dõi vận hành.

## 1. “Token identifier” là gì?

Trong chương **Định dạng opaque token**, cụm từ *token identifier* thường chỉ một **giá trị nhận diện một token cụ thể** để hệ thống phát hành có thể tra cứu trạng thái và metadata của token đó. Tuy nhiên, phải phân biệt **ba khái niệm khác nhau**:

| Khái niệm | Ai sử dụng? | Có thể là bí mật không? | Vai trò |
|---|---|---|---|
| **Opaque access token / token handle** | AS cấp cho Client; Client trình cho RS. | **Có.** Nếu là Bearer token, bản thân chuỗi là credential cần bảo vệ. | Là giá trị đại diện cho quyền truy cập đã cấp và thường là đầu vào để AS tra cứu bản ghi. |
| **Internal token record ID** | Kho dữ liệu, nghiệp vụ, audit trong AS. | Không nhất thiết; nên hạn chế tiết lộ. | Định danh bản ghi token ở phía máy chủ, có thể tách biệt hoàn toàn với giá trị Bearer. |
| **`jti` (JWT ID)** | Bên phát hành/tiếp nhận JWT nếu được quy định. | Thông thường không được coi là bí mật riêng. | Claim định danh duy nhất của JWT, hữu ích cho kiểm toán, chống phát lại trong ngữ cảnh phù hợp hoặc danh sách thu hồi. |

Ví dụ:

~~~text
Giá trị gửi cho Client:
    opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE

Bản ghi trong AS:
    internal_record_id = rec-92071
    token_lookup_key   = HMAC_SHA256(server_lookup_key, token_value)
    client_id          = shopping-web
    subject            = user-42
    audience           = orders-api
    scope              = orders:read
    state              = active
~~~

Đây là **dữ liệu minh họa**, không phải một mẫu token hay schema do OAuth 2.0 bắt buộc.

**Điều quan trọng:** Nếu giá trị identifier *chính là Bearer access token*, việc biết identifier đồng nghĩa có thể **thử sử dụng credential đó**. Ngược lại, biết `internal_record_id` hoặc `jti` thường **không đủ** để gọi API; hệ thống không được thiết kế cho phép dùng những định danh nội bộ đó thay access token.

### Opaque không đồng nghĩa với “phải có một định dạng cụ thể”

**Opaque** nghĩa là Client và RS **không dựa vào cấu trúc token để giải thích claim**. Một hệ thống phổ biến sử dụng **chuỗi ngẫu nhiên làm khóa tra cứu**, nhưng AS cũng có thể phát hành một giá trị nội bộ có cấu trúc mà Client/RS vẫn phải coi như opaque.

Vì vậy, token identifier có thể mang tiền tố hoặc định dạng biểu diễn thuận tiện, nhưng những phần đó **không phải bằng chứng token hợp lệ**. RS không được cấp quyền chỉ vì token bắt đầu bằng `opq_`, có đúng số ký tự hay trông giống giá trị do AS tạo.

## 2. Tại sao opaque token cần identifier?

Giả sử ứng dụng **shopping-web** được cấp access token để đọc dữ liệu tại **orders-api**. Resource Server cần xác định:

- Token có tồn tại và **đang hoạt động** không?
- Token thuộc **Client** hoặc chủ thể nào?
- Token còn hạn không, có bị **thu hồi** không?
- Token có **scope `orders:read`** và audience **`orders-api`** không?
- Chủ thể được phép đọc **đơn hàng cụ thể** không?

Với opaque token, RS không tự đọc câu trả lời từ chuỗi. Nó thường gửi token đến **introspection endpoint** của AS; AS dùng token như một **khóa nhận diện** để tìm trạng thái và metadata.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant Store as Token Store

    C->>RS: Authorization: Bearer <opaque-token>
    RS->>AS: POST /introspect với token + xác thực RS
    AS->>AS: Tạo lookup key từ token
    AS->>Store: Tra cứu bản ghi theo lookup key
    Store-->>AS: Metadata và trạng thái token
    AS->>AS: Đánh giá hiệu lực, thời hạn và chính sách
    AS-->>RS: active + metadata được phép tiết lộ
    RS->>RS: Kiểm tra scope, audience và quyền nghiệp vụ
    RS-->>C: Dữ liệu hoặc lỗi phù hợp
~~~

Trong thiết kế kiểu **reference token**, giá trị token đóng vai trò “tham chiếu” tới metadata ở máy chủ. Hệ thống không phải đưa `sub`, `aud`, `scope` hay `exp` trực tiếp vào chuỗi Client nhìn thấy. Điều đó giúp AS thay đổi trạng thái hoặc thu hồi token ở phía máy chủ, nhưng **không khiến việc kiểm tra ở RS tự nhiên xảy ra tức thời**; còn phụ thuộc cache, đồng bộ và chính sách lỗi.

## 3. Các thuộc tính cần có của identifier dùng làm Bearer token

Một opaque access token an toàn cần đạt các mục tiêu dưới đây.

### 3.1. Khó đoán: entropy phải đến từ CSPRNG

**Entropy** đo mức độ khó đoán của một giá trị. Nếu hệ thống dùng token ngẫu nhiên có **256 bit entropy**, kẻ tấn công không thể khả thi thử hết các giá trị chỉ dựa trên không gian khóa rất lớn, giả định CSPRNG và việc triển khai không có lỗi.

Ví dụ sử dụng **32 byte ngẫu nhiên** từ CSPRNG:

~~~text
32 bytes ngẫu nhiên = 256 bits entropy
Base64URL không padding ≈ 43 ký tự
Hexadecimal             = 64 ký tự
~~~

Đây là **hai cách biểu diễn cùng 32 byte**, không phải hai mức an toàn khác nhau. Độ dài token nhìn thấy không tự chứng minh entropy: một chuỗi 64 ký tự sinh từ timestamp, bộ đếm hoặc hàm băm của email vẫn có thể đoán được.

**Quy tắc thực hành:** Đối với hệ thống mới, sử dụng thư viện CSPRNG của nền tảng để lấy một số lượng byte ngẫu nhiên đủ lớn (ví dụ **32 byte**) và encode bằng Base64URL không padding. Mức entropy tối thiểu cuối cùng cần tuân theo tiêu chuẩn bảo mật và threat model của tổ chức.

**Không dùng:**

- Bộ đếm tăng dần: `token-10001`, `token-10002`.
- Timestamp, user ID hoặc email làm token.
- Hàm sinh ngẫu nhiên thông thường phục vụ mô phỏng, như `Math.random()`, thay cho CSPRNG.
- Hàm băm của dữ liệu dễ đoán rồi cho rằng kết quả “dài và khó đọc” là đủ an toàn.
- Mẫu token cố định hoặc token test tồn tại trong môi trường production.

Một định danh dạng **UUID v4** có phần ngẫu nhiên lớn và có thể phù hợp với một số bài toán định danh, nhưng cần phân biệt với mục tiêu **Bearer credential**: giá trị UUID thuộc các phiên bản khác nhau có cấu trúc/entropy khác nhau. Không dùng UUID tuần tự hoặc phiên bản có timestamp như một bí mật truy cập chỉ vì nó có hình thức UUID. Nếu không có yêu cầu tương thích đặc biệt, phát sinh ngẫu nhiên trực tiếp 256 bit rồi encode là lựa chọn rõ ràng hơn cho opaque access token.

### 3.2. Duy nhất: không nhầm với khó đoán

Hai token không nên vô tình có cùng giá trị, vì điều đó có thể làm chồng lấn trạng thái và quyền truy cập. Với giá trị ngẫu nhiên có **b bit entropy** phân bố đều, xác suất đụng độ sau **n lần cấp** có thể ước lượng theo bài toán sinh nhật:

`P(collision) ≈ n(n−1) / 2^(b+1)`

Ví dụ với 128 bit entropy và một tỷ token được phát hành, xác suất va chạm lý tưởng rất nhỏ (cỡ `10^-21`). Dùng 256 bit tạo biên an toàn lớn hơn. Tuy nhiên, **thiết kế kho dữ liệu vẫn cần unique constraint** cho khóa tra cứu và xử lý phát sinh lại nếu có va chạm.

**Duy nhất** chỉ ngăn hai token trùng nhau; **khó đoán** mới giúp chống việc kẻ tấn công tạo ra credential hợp lệ bằng suy đoán. Không thay thế yêu cầu này cho yêu cầu kia.

### 3.3. Được bảo vệ như credential

Bearer token là **bí mật có thể dùng để gọi API**. Một token có entropy cao vẫn có thể bị sử dụng trái phép nếu bị lộ qua log, đường truyền, URL, thiết bị hoặc kho dữ liệu.

Client thường trình token như sau:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE
~~~

Luôn dùng **HTTPS/TLS**, không đưa token vào query string, không log giá trị của `Authorization` và không cho token xuất hiện trong analytics hoặc error reports. Với API cần mức bảo vệ cao trước token bị đánh cắp, có thể cân nhắc **sender-constrained access token** (mTLS hoặc DPoP) nếu các bên hỗ trợ đúng chuẩn.

### 3.4. Không chứa ngữ nghĩa mà RS được phép tin

Một token có thể được biểu diễn như:

~~~text
opq_v1_<random-base64url>
~~~

- `opq`: tiền tố do hệ thống tự đặt để thuận tiện phân loại.
- `v1`: phiên bản do hệ thống tự quản lý.
- Phần ngẫu nhiên: giá trị làm **Bearer credential**.

**Không có RFC OAuth 2.0 nào yêu cầu tiền tố này.** Nó không thay thế xác thực token, không nên chứa thông tin nhạy cảm và không được tạo ra một đường vòng “token trông đúng định dạng thì cho phép”.

Nếu có nhiều Authorization Server hoặc tenant, RS phải dùng **cấu hình ánh xạ tin cậy** để chọn nơi xác minh. Không để Client truyền một URL AS tùy ý hoặc tin vào một tiền tố tự khai để thực hiện truy vấn mạng không kiểm soát.

## 4. Token identifier, token handle và `jti` có giống nhau không?

Không nhất thiết. Đây là điểm dễ nhầm khi so sánh opaque token với JWT.

| Vấn đề | Opaque access token | JWT access token |
|---|---|---|
| Giá trị Client gửi cho RS | Chuỗi được coi là không thể diễn giải; thường là handle ngẫu nhiên. | JWT đầy đủ (ví dụ JWS đã ký), thường có header.payload.signature. |
| Cách RS xác minh phổ biến | Hỏi AS qua introspection hoặc cơ chế tra cứu trạng thái tin cậy tương đương. | Xác minh chữ ký, issuer, audience, thời hạn và các claim đã ký; có thể kết hợp kiểm tra trạng thái. |
| “Token identifier” nằm ở đâu? | Có thể chính là handle; AS có thể có internal record ID riêng. | Có thể là claim **`jti`** nếu token chứa claim này. |
| Identifier có dùng để gọi API được không? | **Handle nếu chính là Bearer token thì có thể được trình như credential.** | **`jti` đơn lẻ không phải Bearer credential**; RS cần cả access token hợp lệ. |
| Thu hồi trước hạn | AS thay đổi trạng thái, RS nhận biết khi tra cứu lại; có thể chịu trễ cache. | Xác minh JWT cục bộ không tự biết sự kiện thu hồi; có thể thêm denylist theo `iss`+`jti`, introspection hoặc trạng thái phiên. |

Theo [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), **`jti` (JWT ID)** là claim tùy chọn, dùng để gán định danh cho JWT. Không nên coi `jti` là một access token. Một JWT có `jti` cũng chưa chắc có cơ chế thu hồi dựa trên `jti` nếu RS không kiểm tra danh sách thu hồi.

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), phản hồi introspection bắt buộc có **`active`**; **`jti`** là trường tùy chọn có thể được cung cấp. **RFC 7662 không yêu cầu một trường `token_id` chung cho mọi opaque token.** Nếu AS gửi `jti` hoặc một ID riêng, RS chỉ sử dụng theo hợp đồng và chính sách đã được xác định.

## 5. Token identifier được tạo và liên kết metadata như thế nào?

Hãy thiết kế một Authorization Server phát hành opaque token cho **shopping-web** để gọi **orders-api**. Một mô hình khả thi:

~~~mermaid
flowchart TD
    A["Client hoàn tất grant OAuth hợp lệ"] --> B["AS kiểm tra Client, scope, audience"]
    B --> C["CSPRNG sinh 32 byte ngẫu nhiên"]
    C --> D["Base64URL -> opaque access token"]
    D --> E["Tính lookup key bằng HMAC"]
    E --> F["Lưu bản ghi: lookup key + metadata + trạng thái"]
    F --> G["AS trả access_token cho Client"]
    G --> H["Client gửi Bearer token tới RS"]
    H --> I["RS introspect; AS tra cứu trạng thái"]
~~~

### 5.1. Sinh token

~~~text
function issueOpaqueAccessToken(grantContext):
    verifyGrantAndClient(grantContext)

    randomBytes = CSPRNG.generateBytes(32)
    accessToken = "opq_v1_" + base64urlWithoutPadding(randomBytes)

    lookupKey = HMAC_SHA256(
        key = secureServerLookupKey,
        data = "oauth2:access-token:v1:" || accessToken
    )

    record = {
        internalId: generateSeparateRecordId(),
        lookupKey: lookupKey,
        clientId: grantContext.clientId,
        subject: grantContext.subjectIfAny,
        scopes: approvedScopes(grantContext),
        audiences: approvedAudiences(grantContext),
        expiresAt: approvedExpiration(grantContext),
        status: "active"
    }

    insertWithUniqueLookupKey(record)
    return {access_token: accessToken,
            token_type: "Bearer",
            expires_in: secondsUntil(record.expiresAt)}
~~~

Đây là **mã giả kiến trúc**, không phải API có thể chạy ngay. Trong triển khai thật, AS cần kiểm soát lỗi khi ghi bản ghi token, xử lý đụng độ khóa duy nhất, tránh trả token chưa được ghi thành công và đảm bảo đồng hồ/thời gian sống phù hợp.

Việc nối chuỗi **`"oauth2:access-token:v1:"`** trong HMAC là ví dụ **domain separation**: giúp tách khóa tra cứu access token khỏi những mục đích khác nếu hệ thống có nhiều loại token. Prefix `opq_v1_` cũng là lựa chọn nội bộ, không mang ý nghĩa bảo mật được chuẩn hóa.

### 5.2. Lưu trữ metadata ở AS

Ví dụ bản ghi logic, không phải schema bắt buộc:

~~~text
internal_id           = rec_92071
token_lookup_hmac     = <32-byte-digest>
issuer                = https://auth.example.test
client_id             = shopping-web
subject               = user-42
scopes                = ["orders:read"]
audiences             = ["orders-api"]
issued_at             = 10:00:00
expires_at            = 10:10:00
status                = active
revoked_at            = null
~~~

**Không cần lưu Bearer token thô** nếu đã thiết kế tra cứu an toàn bằng dấu HMAC. Kho dữ liệu nên có index duy nhất trên khóa tra cứu và các ràng buộc nội bộ phù hợp để tránh cấp nhầm hoặc truy vấn chéo tenant.

**HMAC được dùng để tạo khóa tra cứu, không biến token thành JWT** và không phải chữ ký mà Client/RS tự xác minh. Client vẫn giữ giá trị access token ban đầu; AS lấy giá trị đó từ introspection, tính lại HMAC và tra cứu bản ghi.

### 5.3. Vì sao cân nhắc HMAC thay vì lưu token thô?

Nếu cơ sở dữ liệu bị đọc trái phép, cột chứa **Bearer token dạng rõ** có thể lập tức bị sử dụng để gọi API. Lưu **dấu tra cứu mật mã** làm giảm rủi ro này, miễn AS không lưu bản sao token rõ ở nơi khác.

- **HMAC-SHA-256** dùng khóa bí mật phía AS; người chỉ đọc bản ghi không thể tính được dấu HMAC của token do họ tùy ý chọn nếu không có khóa.
- Với token ngẫu nhiên đủ entropy, **SHA-256 không khóa** cũng không cho phép dễ dàng đảo ngược token. Tuy nhiên, HMAC giúp tách biệt khả năng kiểm tra/tra cứu khỏi bên chỉ có dữ liệu lưu trữ và là lựa chọn phòng vệ hữu ích.
- HMAC **không cứu được** một token có entropy thấp, đã lộ qua log hoặc được dự đoán từ bộ đếm; phải sinh token an toàn ngay từ đầu.
- Khóa HMAC cần được bảo vệ và có chiến lược xoay vòng. Nếu đổi khóa, AS phải có cơ chế tra cứu/migrate bản ghi đã phát hành (ví dụ phiên bản lookup key, giai đoạn hỗ trợ khóa cũ có giới hạn). Đổi khóa một cách tùy tiện có thể làm mọi token cũ không tra cứu được.

Không sử dụng dấu HMAC của access token như một credential mới cho Client. Bản thân metadata audit, kho cache và log cũng phải được kiểm soát quyền truy cập để không tạo đường lộ thông tin khác.

## 6. AS dùng token identifier để introspect như thế nào?

Khi Client gọi API bằng Bearer opaque token, **RS** thường gửi token đến AS qua [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). Endpoint introspection phải được bảo vệ bằng xác thực và ủy quyền bên gọi; nó không phải API tra cứu công khai.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE&token_type_hint=access_token
~~~

**`token`** là tham số bắt buộc; **`token_type_hint`** là gợi ý tùy chọn. Giá trị token trong request thực phải được **URL-encode đúng chuẩn form**. Basic authentication chỉ là ví dụ một phương thức xác thực RS với AS; cách thực tế phải do AS và RS cấu hình, luôn qua TLS.

Tại AS, một cách triển khai tra cứu:

~~~text
function introspectToken(token, authenticatedCaller):
    requireAuthorizedIntrospectionCaller(authenticatedCaller)

    lookupKey = HMAC_SHA256(
        secureServerLookupKey,
        "oauth2:access-token:v1:" || token
    )

    record = tokenStore.findByLookupKey(lookupKey)

    if record missing:
        return {active: false}

    if record.status != "active":
        return {active: false}

    if now >= record.expiresAt:
        return {active: false}

    if not mayDiscloseTokenToCaller(record, authenticatedCaller):
        return {active: false}

    return {
        active: true,
        client_id: record.clientId,
        sub: record.subjectIfPermitted,
        scope: joinApprovedScopes(record),
        aud: allowedAudiencesForCaller(record, authenticatedCaller),
        exp: toUnixSeconds(record.expiresAt)
    }
~~~

Đây là **mã giả đơn giản hóa**: AS có thể phải kiểm tra thêm chính sách phiên, thời điểm chưa có hiệu lực, trạng thái ủy quyền, loại token, ràng buộc bên gửi và những điều kiện bảo mật khác. Việc trả trường nào phụ thuộc loại token và quyền của Resource Server hỏi introspection.

Một phản hồi hợp lệ khi token hoạt động có thể là:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Khi token hết hạn, bị thu hồi, không tồn tại hoặc AS không cho phép bên hỏi biết thông tin token, AS có thể trả:

~~~json
{"active": false}
~~~

**HTTP 200 của endpoint introspection không có nghĩa token còn hiệu lực**: điều đó được biểu diễn bằng **`active`**. Resource Server không suy đoán chính xác lý do từ `active: false`.

## 7. Token identifier không thay thế scope, audience và phân quyền

Dù AS tìm thấy một bản ghi từ token identifier và trả **`active: true`**, RS vẫn phải kiểm tra các ràng buộc truy cập.

| Kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **active** | Token có đang hoạt động theo AS không? | `active: true`. |
| **audience** | Token dành cho RS nào? | `orders-api`, không phải `payments-api`. |
| **scope** | Token được cấp thao tác nào? | `orders:read`, không có `orders:delete`. |
| **Thời hạn** | Token đã hết hạn/chưa đến thời điểm hiệu lực chưa? | `exp`, `nbf` nếu có; cache không kéo dài qua `exp`. |
| **Client/chủ thể** | Ứng dụng/chủ thể nào đứng sau token? | `client_id`, `sub` theo loại grant. |
| **Quyền dữ liệu** | Chủ thể có quyền với đối tượng cụ thể không? | `user-42` chỉ được đọc đơn hàng được phép. |

Nếu AS không trả trường cần thiết cho chính sách, RS phải sử dụng một **ràng buộc tin cậy đã thiết kế sẵn** hoặc từ chối request; không mặc định **scope/audience vắng mặt** là quyền không giới hạn.

Một mã giả cho RS:

~~~text
handleRequest(request):
    token = extractBearerFromAuthorizationHeader(request)
    if token missing:
        return 401

    try:
        metadata = introspectOrReadValidCache(token, trustedASContext)
    catch timeout_or_untrusted_response:
        return 503  // Không có xác minh tin cậy: không cấp quyền

    if metadata.active is not exactly true:
        return 401

    if not audienceMatches(metadata, "orders-api"):
        return 401

    if not containsScope(metadata.scope, "orders:read"):
        return 403

    if not canReadOrder(metadata.sub, request.orderId):
        return 403

    return processRequest()
~~~

RS **không** cần biết cách AS tạo token identifier hay khóa HMAC tra cứu. Chi tiết sinh token, lookup key, trạng thái và kho dữ liệu thuộc trách nhiệm AS; RS chỉ tin vào giao thức và cấu hình introspection an toàn.

## 8. Identifier tham gia vòng đời token như thế nào?

Một giá trị identifier/handle đủ duy nhất giúp AS tìm **đúng bản ghi token** khi cần kiểm tra, hết hạn, thu hồi hoặc kiểm toán.

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS tạo identifier và bản ghi
    Issued --> Active: Token được phép sử dụng
    Active --> Expired: Hết thời hạn
    Active --> Revoked: Bị thu hồi trước hạn
    Expired --> Inactive
    Revoked --> Inactive
    Inactive --> [*]: Lưu/xóa theo retention policy
~~~

Sơ đồ thể hiện mô hình logic phổ biến, **không phải mô hình trạng thái bắt buộc của OAuth**. Token cũng có thể có `nbf` nên chưa được phép sử dụng ngay; một số AS quản lý hiệu lực theo phiên thay vì một record độc lập cho từng token.

### 8.1. Thu hồi token

Nếu AS hỗ trợ **Token Revocation Endpoint theo RFC 7009**, thành phần được phép có thể gửi token yêu cầu thu hồi:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-client-duoc-phep>
Content-Type: application/x-www-form-urlencoded

token=opq_v1_Bi3qZmFL4QfawTNDF7jQ9xhvUFDhe4hZbrqH7TBB4fE&token_type_hint=access_token
~~~

AS nhận giá trị token, tra cứu và đánh dấu bản ghi không còn hoạt động theo chính sách. **HTTP 200** từ revocation endpoint không khẳng định mọi RS đã ngừng chấp nhận token ngay; RFC 7009 còn dùng phản hồi thành công với token không hợp lệ để hạn chế lộ thông tin.

**Không nhầm thu hồi refresh token với access token.** Thu hồi refresh token có thể ngăn cấp access token mới, nhưng việc các access token đang tồn tại có bị thu hồi tức thời hay không còn phụ thuộc thiết kế AS/RS.

### 8.2. Caching introspection

RS có thể cache kết quả **`active: true`** để giảm tải AS. Nếu cache 30 giây và token bị thu hồi sau 1 giây, RS có thể còn chấp nhận token cũ gần 29 giây ở instance đó, giả định các điều kiện khác đều đạt.

Khi introspection trả `exp`, giới hạn TTL tối thiểu cần là:

~~~text
remainingLifetime = max(0, exp - now)
cacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

Nếu AS không trả `exp`, RS cần TTL hữu hạn được xác định theo hợp đồng tin cậy. Không cache vô thời hạn. Với nhiều RS, tenant hoặc AS, khóa cache phải phản ánh đúng **bên phát hành/bên hỏi/ngữ cảnh quyền** để không dùng lại metadata của token sai nơi.

Cache có thể dùng một **dấu nhận diện dẫn xuất từ token** thay vì token thô làm khóa hiển thị, nhưng phải quản lý khóa và quyền truy cập cẩn thận. RS không được đưa token thô vào log/trace để “nhìn thấy cache hit”. Mục tiêu chính của cache là tối ưu hiệu năng trong một **cửa sổ thu hồi được chấp nhận**, không thay thế xác minh.

### 8.3. Token hết hạn và xóa bản ghi

Khi token đã hết hạn, AS có thể trả **`active: false`** dù bản ghi vẫn còn để audit hoặc xử lý nghiệp vụ. Việc xóa dữ liệu vật lý có thể thực hiện sau một thời gian retention thích hợp. Không nên tái sử dụng identifier cũ cho token mới, vì cache cũ, log hoặc hệ thống phân tán có thể hiểu nhầm trạng thái.

## 9. Thiết kế identifier khi hệ thống có nhiều node, nhiều tenant

Một AS production có thể chạy nhiều instance cùng phát hành token. Một số yêu cầu quan trọng:

1. **Nguồn ngẫu nhiên an toàn tại từng instance:** dùng CSPRNG được hệ điều hành/nền tảng cung cấp, không seed thủ công bằng timestamp hoặc PID.
2. **Kho tra cứu có tính nhất quán:** token phải được ghi thành công trước khi cấp cho Client; index duy nhất giúp tránh trùng và bảo vệ integrity.
3. **Issuer và tenant là ranh giới tin cậy:** hai tenant dùng cùng hạ tầng phải được kiểm soát quyền riêng; không ghép record sai tenant chỉ vì ID trông giống nhau.
4. **Khóa HMAC được quản lý tập trung/phiên bản:** mọi node cần tra cứu thống nhất, có quyền dùng khóa phù hợp và quy trình xoay khóa không gây lỗi token đang sống.
5. **Phân vùng dữ liệu:** có thể shard theo digest/lookup key, nhưng không dùng counter dễ đoán để tạo Bearer token. Hash/prefix dùng cho shard không được làm lộ token.
6. **Quan sát an toàn:** theo dõi issuance, introspection, revoke, cache hit và lỗi bằng request ID, client ID và internal record ID đã được bảo vệ; hạn chế lộ thông tin người dùng.
7. **Kiểm thử trạng thái phân tán:** một RS có thể nhận `active: true` từ cache trong khi AS đã thu hồi ở vùng khác. Đo thời gian cập nhật ở trường hợp chậm nhất.

**Một token có thể vừa là định danh tra cứu vừa là quyền truy cập.** Việc phân vùng, logging hoặc hỗ trợ vận hành không được làm giá trị đó trở thành thông tin công khai.

## 10. Các lỗi thiết kế thường gặp

### 10.1. Dùng định danh dễ đoán làm Bearer token

~~~text
access_token = "token-" + databaseAutoIncrementId
access_token = SHA256(email + currentDate)
access_token = username + ":" + timestamp
~~~

Các ví dụ này **không an toàn**: giá trị mang thông tin suy đoán, làm không gian tìm kiếm thực tế nhỏ và tạo điều kiện thử token của người khác. Băm một input dự đoán được **không bổ sung entropy**. Hãy dùng CSPRNG và giữ metadata ở AS.

### 10.2. Coi prefix, cấu trúc hoặc độ dài là bằng chứng hiệu lực

RS thấy `opq_v1_` và cho qua mà không introspect là lỗi nghiêm trọng. Kẻ tấn công có thể tự tạo chuỗi trông giống token. Prefix phiên bản chỉ là gợi ý xử lý ở hệ thống có thẩm quyền và không được thay thế tra cứu hợp lệ.

### 10.3. Đưa internal ID vào API như một access token

Nếu AS dùng `rec_92071` là một định danh nội bộ tuần tự, việc cho RS nhận chính định danh này như Bearer credential làm token dễ đoán. Hãy tách **internal record ID** khỏi **secret token handle**. RS chỉ nhận access token thực và xác minh qua cơ chế tin cậy.

### 10.4. Tưởng “HMAC token” có thể cứu token bị lộ

HMAC chỉ giảm rủi ro từ việc lưu token dạng rõ ở kho dữ liệu. Nếu Client, proxy hoặc log để lộ **Bearer token gốc**, kẻ tấn công vẫn có thể dùng token đó trước khi hết hạn/thu hồi. Không có hashing nào ở kho dữ liệu tự ngăn được replay của một Bearer token bị đánh cắp.

### 10.5. Dùng identifier như quyền truy cập

Biết **`jti`**, **internal ID**, `client_id` hoặc có một token active đều **không tự chứng minh đủ scope/audience/quyền nghiệp vụ**. RS phải tự áp dụng chính sách cho endpoint và tài nguyên cụ thể.

### 10.6. Không xử lý lỗi, cache hoặc thu hồi

Nếu introspection không khả dụng, RS không được tự tin token hợp lệ. Khi không còn kết quả cache đủ tin cậy, chính sách an toàn phổ biến là **fail closed** và trả lỗi phụ thuộc như **503**. Chỉ dùng cache quá hạn nếu có quyết định rủi ro rõ và giới hạn chặt chẽ.

## 11. Ví dụ end-to-end: định danh, cấp quyền, thu hồi

Giả sử:

- **Client:** `shopping-web`, đã hoàn thành một grant OAuth được AS cho phép.
- **AS:** `auth.example.test`, phát opaque token 256 bit entropy, lưu HMAC lookup key.
- **RS:** `orders-api`, cần `orders:read` và đúng audience.
- **Người dùng:** `user-42`, chỉ được xem đơn hàng mà họ sở hữu.

| Thời điểm | Thành phần và thao tác | Trạng thái |
|---|---|---|
| 10:00:00 | AS phát sinh 32 byte ngẫu nhiên, encode token, ghi lookup key và metadata. | Token active; `exp=10:10`. |
| 10:00:10 | Client gửi Bearer token đến orders-api. | RS chưa tự biết token có thật hay không. |
| 10:00:11 | RS introspect; AS tra cứu HMAC và trả `active:true`, scope, audience. | RS kiểm tra quyền đơn hàng và phục vụ nếu đủ điều kiện. |
| 10:02:00 | Người dùng yêu cầu thu hồi token/phiên. | AS cập nhật trạng thái token phù hợp. |
| 10:02:02 | Client hoặc kẻ giữ bản sao token gửi lại request. | Nếu RS còn cache `active:true`, có thể chưa thấy thu hồi. |
| Sau khi cache hết hạn | RS introspect lại, AS trả `active:false`. | RS từ chối request bằng `401 invalid_token` phù hợp. |
| 10:10:00 | Token hết hạn tự nhiên (nếu chưa bị thu hồi). | Không được dùng nữa. |

Điểm cần quan sát là **token identifier có trách nhiệm ánh xạ tới đúng trạng thái**, nhưng **tốc độ thu hồi thực tế** còn do cập nhật AS, cache RS và đồng bộ nhiều instance quyết định.

### Checklist kiểm thử

| Bài kiểm tra | Kỳ vọng |
|---|---|
| Sinh nhiều token liên tiếp trên nhiều instance | Không trùng; mỗi giá trị có entropy theo chính sách; unique constraint hoạt động. |
| Token tự đoán theo user ID hoặc counter | Không thể tạo một Bearer token hợp lệ từ dữ liệu này. |
| Token bị sửa một ký tự | AS không tìm thấy record tương ứng, trả inactive. |
| Internal record ID bị tiết lộ | Không thể dùng riêng ID đó như Bearer credential. |
| Database bị lộ chỉ có HMAC lookup key | Không có access token gốc dạng rõ trong trường lưu trữ. |
| Token active nhưng sai audience | RS từ chối. |
| Token active nhưng thiếu scope | RS từ chối do thiếu quyền. |
| Token active đúng scope nhưng user không sở hữu đơn hàng | RS từ chối theo phân quyền dữ liệu. |
| Token đã thu hồi, RS cache hết hạn | AS trả inactive, RS từ chối. |
| RS nhận timeout/malformed introspection | Không cấp quyền, xử lý lỗi phụ thuộc. |
| HMAC lookup key được xoay vòng | Token còn được cho phép tiếp tục tra cứu theo chính sách migration, không mở đường dùng token cũ quá hạn. |
| Log/tracing tại Client, gateway, AS, RS | Không có Bearer token gốc hoặc Client credential. |

## 12. Tự kiểm tra kiến thức

1. Trong một hệ thống dùng opaque token, **token handle** và **internal record ID** khác nhau như thế nào? Khi nào handle có thể trở thành credential?
2. Tại sao `opq_v1_123456` có đúng định dạng vẫn chưa chứng minh đó là token hợp lệ?
3. Một chuỗi dài 64 ký tự sinh bằng cách băm timestamp có an toàn như 32 byte ngẫu nhiên từ CSPRNG không? Vì sao?
4. Encode cùng 32 byte bằng hex và Base64URL làm thay đổi entropy không?
5. Vì sao AS có thể chọn HMAC của token làm lookup key thay vì lưu token gốc trong cơ sở dữ liệu?
6. Khi thay khóa HMAC tra cứu, những bản ghi token đang hoạt động có nguy cơ gì? Có thể giảm rủi ro đó bằng thiết kế nào?
7. Theo RFC 7662, trường nào bắt buộc trong phản hồi introspection? **`jti`** và **`token_id`** có bắt buộc không?
8. Vì sao một JWT có `jti` không đồng nghĩa RS có thể từ chối JWT bị thu hồi trước `exp`?
9. RS nhận `active:true` nhưng scope phù hợp, audience lại dành cho một API khác. Kết quả phải là gì?
10. AS vừa thu hồi token nhưng RS cache kết quả introspection thêm 30 giây. Token identifier có tự làm thu hồi tức thời không?
11. Nếu attacker biết `client_id`, `jti` và ID bản ghi, vì sao họ vẫn không thể tự dùng các giá trị này thay một Bearer token thực?
12. Hãy đề xuất cách xác minh một token không tồn tại mà không lộ cho bên hỏi thông tin nội bộ về trạng thái hay chủ thể.

**Ghi nhớ:** Trong opaque access token, **token identifier thường là một secret handle** giúp AS tra cứu trạng thái đã cấp. Nó phải **khó đoán, đủ entropy, không trùng, được bảo vệ như Bearer credential** và có thể được lưu qua **dấu HMAC** để giảm lộ token khi kho dữ liệu bị đọc. **Identifier chỉ giúp tìm đúng token**; quyền truy cập còn phụ thuộc **active, scope, audience, thời hạn và chính sách Resource Server**. Introspection, caching, thu hồi và xử lý lỗi quyết định token được chấp nhận thế nào trên toàn hệ thống.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
