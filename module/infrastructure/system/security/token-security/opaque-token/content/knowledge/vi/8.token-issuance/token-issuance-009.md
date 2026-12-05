# Token response trong quá trình phát hành access token OAuth 2.0

Sau khi Authorization Server (AS) chấp thuận một yêu cầu cấp token, **token endpoint** trả về **token response**: một phản hồi HTTP chứa access token cùng các thuộc tính để client sử dụng đúng cách. Với hệ thống dùng **opaque access token**, đây là nơi client nhận chuỗi token mà nó không thể tự giải mã thành quyền; còn **Resource Server (RS)** sẽ xác minh trạng thái và quyền từ AS bằng **introspection** hoặc cơ chế đáng tin cậy tương đương.

Thiết kế token response chính xác giúp client biết **token nào được phát hành, loại token gì, sống bao lâu, phạm vi quyền thực tế là gì và có refresh token hay không**. Nó cũng là điểm quan trọng để hạn chế rò rỉ credential, tránh cache nhầm, không dùng token sai audience và không đánh đồng token đang được cấp với quyền truy cập mọi tài nguyên.

Bài học thuộc chương **Token issuance**, tập trung vào cấu trúc, ý nghĩa, cách xử lý và bảo vệ **token response** theo OAuth 2.0, kèm liên hệ tới opaque token, JWT, scope, audience, thời hạn, thu hồi và khả năng chịu lỗi của hệ thống.

## 1. Token response xuất hiện ở đâu?

Cần phân biệt hai loại phản hồi trong **Authorization Code flow**:

- **Authorization response:** AS chuyển trình duyệt về redirect URI của client, thường kèm **authorization code** và `state`; đây **không phải** token response chứa access token.
- **Token response:** client gửi code đến **token endpoint**, kèm các tham số và bằng chứng cần thiết (ví dụ `code_verifier` của PKCE); AS kiểm tra yêu cầu rồi trả access token và metadata liên quan.

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>B: Chuyển đến authorization endpoint + PKCE
    B->>AS: Yêu cầu cấp quyền / scope / resource
    AS->>U: Đăng nhập và chấp thuận nếu cần
    U-->>AS: Đồng ý theo chính sách
    AS-->>B: Redirect với authorization code + state
    B-->>C: Gửi callback code + state
    C->>AS: POST /token (code + PKCE verifier)
    AS->>AS: Kiểm tra code, client, grant, policy
    AS-->>C: Token response: access_token, token_type, expires_in...
    C->>RS: Gọi API với access token
    RS->>AS: Introspection khi dùng opaque token
    AS-->>RS: active + metadata được phép tiết lộ
    RS-->>C: Dữ liệu hoặc lỗi sau khi kiểm tra quyền
```

**Không đưa access token vào URL redirect** của Authorization Code flow. Client nhận token qua kết nối trực tiếp đến token endpoint theo cơ chế phù hợp với loại client; không nhầm authorization code trong URL với Bearer token.

Token response còn xuất hiện trong các luồng khác, chẳng hạn:

- **Client Credentials:** client phù hợp xác thực với AS và nhận access token đại diện cho quyền của chính client hoặc theo chính sách dịch vụ.
- **Refresh Token:** client đổi refresh token còn hiệu lực để nhận access token mới; AS có thể cấp refresh token mới theo chính sách rotation.
- **Token Exchange:** hệ thống có hỗ trợ RFC 8693 có thể phát hành token mới với scope/audience phù hợp.

Tùy grant type, **các trường hiện diện trong token response có thể khác nhau**. Không nên giả định mọi token response đều chứa refresh token hoặc định danh người dùng cuối.

## 2. Ví dụ token response thành công

Client `sales-dashboard` được AS cấp quyền đọc đơn hàng. Phản hồi minh họa từ token endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_K8v4qX3...random-secret...",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "rt_A7s3...random-secret...",
  "scope": "orders.read"
}
```

Đây là phản hồi **opaque access token**, trong đó:

- `access_token` là credential dùng để gọi Resource Server.
- `token_type` cho biết cách sử dụng token; ví dụ `Bearer` theo RFC 6750.
- `expires_in` là thời gian sống được thông báo theo **giây**, tính từ thời điểm phản hồi được phát hành.
- `refresh_token` là credential riêng để xin access token mới, **có thể có hoặc không**, tùy grant type và chính sách.
- `scope` thể hiện phạm vi quyền đã cấp; có thể khác với scope mà client yêu cầu ban đầu.

Các chuỗi `opq_...` và `rt_...` chỉ minh họa. Chuẩn OAuth **không buộc opaque token dùng tiền tố này**; hệ thống không được coi tiền tố là căn cứ xác thực.

Header **`Cache-Control: no-store`** và **`Pragma: no-cache`** là các biện pháp được RFC 6749 yêu cầu khi phản hồi chứa token/credential nhạy cảm. Chúng giúp ngăn các cache HTTP thông thường lưu token response; vẫn cần bảo vệ bộ nhớ ứng dụng, log, tracing và nơi lưu trữ token.

## 3. Trường nào bắt buộc, tùy chọn hoặc được khuyến nghị?

Theo **RFC 6749, mục 5.1**, những trường cốt lõi của token response thành công có ngữ nghĩa:

| Trường JSON | Mức yêu cầu theo RFC 6749 | Cách hiểu |
| --- | --- | --- |
| **`access_token`** | **Bắt buộc** | Giá trị access token do AS phát hành |
| **`token_type`** | **Bắt buộc** | Loại token, chẳng hạn `Bearer` |
| **`expires_in`** | **Khuyến nghị** | Số giây token còn hiệu lực kể từ lúc phát hành response |
| **`refresh_token`** | **Tùy chọn** | Token có thể dùng để xin access token mới; tùy luồng và policy |
| **`scope`** | Tùy chọn khi giống phạm vi client yêu cầu; **bắt buộc nếu khác** | Scope thực tế mà AS đã cấp |

Một số extension hoặc profile có thể quy định thêm trường. Ví dụ OIDC có thể trả `id_token` trong luồng có xác thực người dùng; điều đó **không biến `id_token` thành trường bắt buộc của token response OAuth 2.0 thông thường**.

### 3.1. `access_token`: nội dung không nhất thiết đọc được

Có hai hình thức phổ biến:

**Opaque access token:**

```text
opq_K8v4qX3...random-secret...
```

Client dùng chuỗi token đúng nguyên vẹn. Nếu cần xác minh quyền, Resource Server hỏi AS hoặc nguồn trạng thái có thẩm quyền. **Không cố tách opaque token để tìm `sub`, `scope` hoặc `exp`.**

**JWT access token ký số (JWS):**

```text
base64url(header).base64url(payload).base64url(signature)
```

Resource Server có thể xác minh chữ ký bằng khóa đáng tin, sau đó kiểm tra claims như `iss`, `aud`, `exp`, `scope` và loại token/profile. **Đọc được payload bằng Base64URL decoding không có nghĩa đã xác minh JWT**.

Client thường **không cần đọc claims của access token** để hoạt động; nó dùng các trường của token response và tài liệu giao thức của AS. Client không được suy ra token còn hiệu lực chỉ vì access token có ba đoạn hoặc có `exp` chưa qua. Việc xác minh và quyết định cho phép truy cập thuộc Resource Server.

### 3.2. `token_type`: cách trình token cho RS

Với `Bearer`, client thường gửi:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_K8v4qX3...random-secret...
```

**Bearer token là credential có thể bị dùng lại bởi bất kỳ bên nào nắm giữ nó**, trong phạm vi token còn hiệu lực và được RS chấp nhận. Cần dùng TLS/HTTPS, giữ kín chuỗi token và không đưa vào query string hoặc log.

Client **phải hiểu token type trước khi dùng**. Không mặc định mọi loại token đều là Bearer: ví dụ khi hệ thống triển khai **DPoP** theo RFC 9449, token response có thể sử dụng `token_type: "DPoP"` và client cần trình bằng chứng ràng buộc khóa theo giao thức tương ứng. Không được xóa bước chứng minh sender constraint để biến token thành Bearer thông thường.

### 3.3. `expires_in`: giây tương đối, không phải thời điểm Unix

Trong ví dụ `"expires_in": 300`, token được thông báo có thời gian sống **300 giây**, tức 5 phút, tại thời điểm phát hành response. Nó **không phải** giá trị Unix timestamp.

Client có thể tính thời điểm làm mới dự kiến dựa trên thời gian đơn điệu/đồng hồ phù hợp và một khoảng an toàn:

```text
receivedAt = monotonicClockNow()
expiresAtEstimated = receivedAt + expires_in
renewBefore = expiresAtEstimated - safetyMargin
```

Đây là **ước lượng phía client để lập lịch sử dụng/làm mới**, không phải bằng chứng đủ để RS cho phép request. Độ trễ mạng, lệch đồng hồ, việc token bị thu hồi và chính sách AS có thể khiến token không sử dụng được sớm hơn.

Không tự gán “token sống mãi” nếu response **không có `expires_in`**; có thể áp dụng thông tin thời hạn từ tài liệu/hợp đồng AS hoặc xử lý theo chính sách client. Trường `expires_in` được RFC 6749 **khuyến nghị**, nhưng không bắt buộc trong mọi response.

### 3.4. `scope`: quyền thực tế có thể bị thu hẹp

Client gửi yêu cầu:

```text
scope = orders.read orders.write
```

AS có thể chỉ chấp thuận:

```json
{
  "access_token": "opq_limited...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

Đây là một ví dụ cấp scope hẹp hơn khi policy cho phép. Vì scope cấp thực tế **khác scope đã yêu cầu**, AS phải thể hiện `scope` trong phản hồi theo RFC 6749. Client phải dựa trên **scope được cấp**, không đoán rằng token đã có toàn bộ quyền từng yêu cầu.

Scope thông thường là danh sách giá trị phân tách bằng dấu cách; cần so khớp **phần tử chính xác**, không dùng phép kiểm tra chuỗi con như `"orders.read" in "orders.read.private"` rồi cho rằng đã đủ quyền.

### 3.5. `refresh_token`: có thể vắng mặt dù có access token

Refresh token là credential dùng tại **token endpoint**, không được đưa tới Resource Server để gọi API như access token. Việc phát hành refresh token phụ thuộc vào loại client, grant type và chính sách bảo mật.

- **Authorization Code:** AS **có thể** phát hành refresh token khi client và quyền ủy nhiệm phù hợp.
- **Client Credentials:** theo RFC 6749, phản hồi **không nên** chứa refresh token (`SHOULD NOT`) trong luồng này.
- **Refresh Token grant:** AS có thể trả refresh token mới khi áp dụng rotation; client phải cập nhật credential được cấp theo quy tắc AS.
- **Public client:** cần áp dụng các biện pháp theo OAuth 2.0 Security BCP, chẳng hạn refresh-token rotation hoặc sender-constrained refresh token khi phát hành và triển khai phù hợp.

**Không dùng sự hiện diện của `refresh_token` để suy ra thời hạn hay trạng thái của access token.** Hai token có mục đích và vòng đời khác nhau.

## 4. Authorization Code + PKCE: yêu cầu dẫn tới token response

Ví dụ public client `sales-dashboard` dùng **Authorization Code + PKCE**. Sau khi nhận và kiểm tra authorization response, client gửi yêu cầu token endpoint:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTH_CODE&redirect_uri=https%3A%2F%2Fdashboard.example%2Fcallback&client_id=sales-dashboard&code_verifier=ORIGINAL_PKCE_VERIFIER
```

Lưu ý:

1. `grant_type=authorization_code` cho AS biết loại grant.
2. `code` là **authorization code ngắn hạn, dùng một lần** nhận qua redirect hợp lệ.
3. `redirect_uri` phải đáp ứng ràng buộc từ yêu cầu authorization ban đầu khi được yêu cầu, không được dùng để chuyển token sang đích tùy ý.
4. `code_verifier` phải khớp `code_challenge` đã gửi khi bắt đầu PKCE.
5. `client_id` định danh public client; **không coi `client_id` là client secret**.
6. Với **confidential client**, AS còn yêu cầu client authentication đúng cơ chế cấu hình, ví dụ `client_secret_basic`, private-key JWT hoặc mTLS; chỉ gửi `client_id` là chưa đủ trong trường hợp cần xác thực.
7. Khi sử dụng resource indicator theo RFC 8707, `resource` tại token endpoint phải phù hợp grant và chính sách AS. Client không được mở rộng audience chỉ bằng cách thay URL.

Nếu AS kiểm tra thành công, nó phát token response. **Không trả access token nếu code đã sử dụng, sai PKCE verifier, sai client binding, không hợp lệ hoặc hết hạn.**

### 4.1. Dòng dữ liệu sau response

```mermaid
flowchart LR
    A["Token endpoint của AS"] -->|HTTPS 200 + JSON| B["Client xử lý token response"]
    B --> C["Lưu access token theo cơ chế an toàn"]
    B --> D["Theo dõi expires_in, scope, loại token"]
    B --> E["Lưu refresh token nếu được cấp"]
    C --> F["Gọi API với access token"]
    F --> G["RS xác minh token"]
    G --> H["Kiểm tra aud + scope + quyền tài nguyên"]
    H --> I["Allow / Deny"]
```

Điểm mấu chốt: token response thành công cho biết **AS đã phát hành credential**. Nó **không nói rằng một API cụ thể đã chấp nhận request**, vì việc này còn phụ thuộc vào Resource Server, audience, scope, trạng thái thời gian, thu hồi và quyền dữ liệu.

## 5. Audience nằm ở đâu trong token response?

**Audience** xác định **Resource Server/API mà token được dành cho**. **Scope** xác định loại thao tác được ủy quyền. Hai thuộc tính độc lập.

Ví dụ AS cho client xin token để gọi Orders API với resource indicator theo RFC 8707:

```text
resource = https://api.orders.example
scope    = orders.read
```

Một token response chuẩn có thể là:

```json
{
  "access_token": "opq_orders_only...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

Điểm cần lưu ý:

- RFC 6749 **không quy định trường `aud` bắt buộc** trong JSON token response.
- `resource` theo RFC 8707 là **tham số yêu cầu xác định tài nguyên đích**, không mặc nhiên là trường bắt buộc được AS trả lại trong token response.
- AS phải giới hạn audience dựa trên resource indicator, đăng ký client, grant và chính sách; không được mù quáng tin mọi `resource` do client đưa.
- Với opaque token, audience thường được lưu trong trạng thái token phía AS và cung cấp cho RS qua introspection hoặc hợp đồng kiểm tra đáng tin.
- Với JWT access token, audience thường nằm trong claim `aud` đã ký. API phải xác minh chữ ký và kiểm tra `aud` đúng giá trị mình đại diện.

**Client không được coi việc token response thiếu trường `aud` là token được dùng tại mọi API.** Chỉ dùng token ở resource đã được AS chấp thuận theo hợp đồng.

### 5.1. Ví dụ từ chối sử dụng token chéo dịch vụ

Một access token được cấp cho:

```text
aud = https://api.orders.example
scope = orders.read
```

Nếu client gửi nó sang `https://api.billing.example`, Billing API phải **từ chối** ngay cả khi token còn hạn. Đối với opaque token, Billing API nhận metadata từ introspection hoặc cơ chế tin cậy để biết audience. Đối với JWT, nó kiểm tra `aud` sau khi verify.

Không dùng chuỗi scope `read`, cùng issuer hoặc cùng client ID làm bằng chứng token dành cho dịch vụ hiện tại.

## 6. Token response không phải introspection response

Hai loại JSON có thể cùng nhắc tới access token nhưng ý nghĩa hoàn toàn khác.

| Khía cạnh | **Token response** (RFC 6749) | **Introspection response** (RFC 7662) |
| --- | --- | --- |
| **Ai gọi endpoint?** | Client gọi token endpoint | RS/gateway được ủy quyền gọi introspection |
| **Mục đích** | AS cấp token và metadata sử dụng | AS báo trạng thái/metadata của token |
| **Trường cốt lõi** | `access_token`, `token_type` | `active` |
| **Scope** | Scope được cấp cho client | Scope gắn với token (nếu AS cung cấp) |
| **Audience** | Không là trường bắt buộc theo RFC 6749 | Có thể hiện diện trong `aud` theo RFC 7662 |
| **Thời hạn** | `expires_in` theo giây tương đối | Có thể có `exp` theo Unix seconds |
| **Thu hồi** | Response cấp token không tự cập nhật sau khi phát hành | Introspection mới có thể phản ánh `active: false` |
| **Dữ liệu nhạy cảm** | Chứa access token/refresh token; bảo vệ nghiêm ngặt | Chứa metadata token; AS phải xác thực và phân quyền caller |

Một introspection response ví dụ:

```json
{
  "active": true,
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Nếu token bị thu hồi hoặc hết hiệu lực, AS có thể trả:

```json
{"active": false}
```

**`active` là trường bắt buộc trong introspection response thành công**, không phải trường của token response thông thường. Các metadata khác là tùy chọn theo RFC 7662 và hợp đồng tích hợp.

RS phải kiểm tra **`active === true`**, audience, scope, thời hạn và quyền trên tài nguyên theo chính sách. **`active: true` không tương đương “cho phép mọi request”.**

## 7. Token response trong Client Credentials flow

Đối với một service `invoice-worker` muốn gọi API thuộc phạm vi quyền của chính nó, hệ thống có thể dùng **Client Credentials** nếu AS hỗ trợ và client được phép:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client-id:client-secret)>

grant_type=client_credentials&scope=invoices.read
```

Kết quả minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_service_token...",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "invoices.read"
}
```

**Không có `refresh_token` là hợp lý và phù hợp khuyến nghị của RFC 6749** cho Client Credentials. Client phù hợp có thể xin access token mới bằng cách thực hiện lại flow được AS cho phép. AS phải xác thực confidential client và giới hạn audience/scope theo chính sách; không tự cho phép gọi mọi API chỉ vì client đã xác thực.

Ở flow này, token có thể đại diện cho **client hoặc dịch vụ**, không nhất thiết là một người dùng. Client không được suy ra định danh người dùng chỉ từ việc nhận access token.

Nếu muốn giới hạn đích đến một API, client có thể gửi tham số `resource` theo RFC 8707 khi AS hỗ trợ. Chính sách AS quyết định token thực tế được cấp với audience nào.

## 8. Token response khi dùng Refresh Token grant

Client có refresh token `rt_old` còn hiệu lực và cần access token mới. Nó gửi:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_old&client_id=sales-dashboard
```

Ví dụ này dùng public client và chỉ minh họa phần tham số. Với confidential client, token endpoint phải xác thực client theo phương thức đã đăng ký; với sender-constrained refresh token, AS còn phải kiểm tra bằng chứng tương ứng.

AS có thể trả:

```json
{
  "access_token": "opq_access_new...",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "rt_new",
  "scope": "orders.read"
}
```

Nếu AS thực hiện **refresh token rotation**, `rt_new` thay thế `rt_old` và `rt_old` không còn được sử dụng theo chính sách AS. Client cần **lưu cập nhật token mới một cách nguyên tử** và bảo vệ quá trình refresh khỏi hai luồng đồng thời vô tình sử dụng lại refresh token cũ.

Điểm cần lưu ý:

1. **Refresh token không được dùng để gọi Resource Server**; nó chỉ là credential của quá trình làm mới tại AS.
2. AS có thể **không cấp refresh token mới** trong response nếu chính sách không rotation; client phải tuân thủ hợp đồng thay vì giả định luôn có.
3. Client không được xin **scope rộng hơn** hoặc **audience mới ngoài quyền grant cho phép** khi refresh.
4. Nếu refresh token bị thu hồi/hết hạn/dùng lại không hợp lệ, AS có thể trả `invalid_grant` và client phải xử lý việc cấp quyền lại theo chính sách, **không dùng lại vô hạn một refresh token đã thất bại**.
5. Refresh token rotation giúp phát hiện dấu hiệu reuse, nhưng **không tự bảo đảm access token cũ đã bị tất cả RS từ chối**.

### 8.1. Ngăn bão request refresh

Khi nhiều request cùng phát hiện access token gần hết hạn, client có thể vô tình gửi hàng loạt refresh request với cùng một refresh token. Với rotation, tình huống này có thể dẫn đến **reuse detection** và khiến cả phiên bị vô hiệu hóa theo chính sách AS.

Giải pháp phổ biến là **single-flight refresh**: chỉ một tác vụ refresh cho mỗi session/token family tại một thời điểm; các request khác dùng kết quả mới sau khi cập nhật thành công. Với nhiều instance client/backend, cần cơ chế khóa hoặc đồng bộ phù hợp.

Nếu token endpoint không sẵn sàng, client phải áp dụng timeout, retry có giới hạn và backoff; không phát tán refresh token qua log hay trả lỗi chi tiết có credential.

## 9. Xử lý lỗi từ token endpoint

Không phải mọi request token đều thành công. Theo RFC 6749 mục 5.2, AS trả lỗi bằng HTTP phù hợp, thường là **400 Bad Request**, với trường **`error`** và có thể có `error_description`, `error_uri`. Với lỗi **`invalid_client`**, AS có thể trả **401 Unauthorized**; nếu client đã thử xác thực bằng header `Authorization`, response 401 theo quy tắc chuẩn phải có challenge phù hợp.

Ví dụ code hết hạn hoặc đã sử dụng:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "Authorization grant is invalid or expired"
}
```

Mô tả lỗi là ví dụ. AS cần tránh tiết lộ bí mật hoặc thông tin nội bộ không cần thiết trong `error_description`.

| `error` | Nguyên nhân thường gặp | Cách client nên phản ứng |
| --- | --- | --- |
| `invalid_request` | Thiếu tham số bắt buộc, tham số lặp hoặc request sai định dạng | Sửa request, không retry mù quáng |
| `invalid_client` | Client authentication thất bại hoặc không phù hợp | Kiểm tra cấu hình và credential, không log secret |
| `invalid_grant` | Authorization code/refresh token sai, hết hạn, đã thu hồi hoặc không thuộc client | Dừng dùng grant/token đó; thực hiện lại quy trình cấp quyền khi phù hợp |
| `unauthorized_client` | Client không được phép dùng grant type này | Sửa đăng ký hoặc quyền client |
| `unsupported_grant_type` | AS không hỗ trợ `grant_type` đã gửi | Dùng grant được AS hỗ trợ |
| `invalid_scope` | Scope không hợp lệ, không được phép hoặc vượt phạm vi | Chỉ xin scope hợp lệ theo chính sách |
| `invalid_target` (RFC 8707) | Resource indicator không hợp lệ/không được chấp thuận | Kiểm tra resource đã đăng ký và quyền yêu cầu |

Lỗi ở **token endpoint** khác lỗi ở **Resource Server**. Khi client gửi access token đến API, Bearer token thiếu/sai/hết hạn thường dẫn đến **401** với `WWW-Authenticate: Bearer`, còn token hợp lệ nhưng thiếu scope thường dẫn đến **403** với `insufficient_scope` theo RFC 6750. Không nhầm `invalid_grant` khi xin token với `invalid_token` khi gọi API.

### 9.1. Timeout có nghĩa đã phát hành token chưa?

Nếu client gửi request tới token endpoint và gặp timeout, có thể xảy ra hai tình huống:

- AS chưa xử lý request.
- AS **đã cấp token hoặc xoay refresh token**, nhưng response bị thất lạc trên mạng.

Đừng kết luận chắc chắn “AS chưa phát hành” chỉ vì client không nhận được response. Retry vô hạn cùng **authorization code dùng một lần** hoặc **refresh token đã rotation** có thể dẫn tới lỗi `invalid_grant` hoặc phản ứng bảo mật do reuse. Thiết kế retry và khôi phục phiên cần dựa trên hợp đồng AS, tính idempotent của flow và cơ chế đồng bộ của client.

## 10. Bảo mật token response trên đường truyền và khi lưu

Token response chứa **credential nhạy cảm**. Một số nguyên tắc phải thực hiện:

- **TLS/HTTPS:** token endpoint và mọi đường truyền token cần được bảo vệ; kiểm tra đúng chứng chỉ AS.
- **Chống cache HTTP:** AS gửi `Cache-Control: no-store` và `Pragma: no-cache` với phản hồi chứa credential.
- **Không đưa token vào URL:** tránh query string, redirect URL, referrer, analytics và lịch sử trình duyệt.
- **Không log token:** redaction cho `access_token`, `refresh_token`, header `Authorization` và mọi bản sao ở tracing hoặc crash report.
- **Lưu token theo loại client:** confidential client giữ secret và token trong môi trường có kiểm soát; public client không được giả định có thể giấu client secret. Cân nhắc mô hình BFF/cookie phiên an toàn khi phù hợp với ứng dụng web.
- **Giới hạn quyền và thời hạn:** AS cấp scope/audience tối thiểu, `expires_in` theo chính sách và cơ chế refresh phù hợp.
- **Sender constraint khi cần:** nếu sử dụng mTLS/DPoP, client và RS phải kiểm tra ràng buộc thay vì chỉ nắm chuỗi token.
- **Bảo vệ response parsing:** giới hạn kích thước, bắt lỗi JSON, kiểm tra kiểu dữ liệu, chống ghi đè field, không tin metadata lạ như một quyền mới.

**`no-store` không làm token tự biến mất khỏi bộ nhớ ứng dụng hoặc database.** Cần quản lý vòng đời token và xác định rõ khi nào xóa, cập nhật, thu hồi hoặc cấp mới credential.

### 10.1. Client nên xác thực dữ liệu response ra sao?

Pseudocode mô tả bước xử lý (không phải code triển khai sản xuất):

```text
function handleTokenResponse(httpResponse):
    assert response received over trusted TLS connection
    if response is OAuth error:
        handleRecognizedErrorWithoutLoggingCredentials()
        return

    assert httpResponse.status == 200
    data = parseJsonWithLimits(httpResponse.body)

    if access_token absent or not a nonempty string:
        rejectMalformedResponse()
    if token_type absent or not recognized by this client:
        rejectUnsupportedTokenType()

    if expires_in is present:
        assert it is a valid nonnegative JSON number according to contract
        planRenewalUsingBoundedSafetyMargin(expires_in)
    else:
        useDocumentedASLifetimePolicy()

    grantedScopes = interpretScopePerRFCAndGrantContext(data.scope)
    assert requestedOperationFits(grantedScopes)

    storeAccessTokenSecurely(data.access_token)

    if refresh_token present:
        validateAndStoreRefreshTokenSecurely(data.refresh_token)

    useTokenOnlyForApprovedResourceAudience()
```

Khi `scope` **không có**, client chỉ có thể áp dụng quy tắc của RFC 6749 về scope tương ứng yêu cầu và hợp đồng của luồng. Nếu request không hề yêu cầu scope, phải dựa vào chính sách AS/tài liệu đăng ký; đừng đoán rằng token có scope vô hạn.

**Lưu ý về mã:** RFC 6749 nói `expires_in` là một **JSON number**; ví dụ `300`. Một số AS có thể trả thêm metadata riêng hoặc xử lý biểu diễn khác theo hợp đồng, nhưng client cần tránh ép kiểu tùy tiện gây hiểu nhầm thời hạn.

## 11. Token response và thu hồi token

Một response thành công chứng minh **AS đã cấp credential tại thời điểm đó**, không phải một cam kết token luôn hoạt động tới thời hạn tối đa.

Ví dụ:

| Mốc | Sự kiện | Hệ quả |
| --- | --- | --- |
| 10:00 | AS trả `expires_in: 300` | Client dự kiến token dùng được khoảng 5 phút |
| 10:01 | Người dùng rút quyền ứng dụng | AS có thể thu hồi grant/access token liên quan |
| 10:01:02 | Client vẫn giữ token cũ | Việc giữ bản sao không phục hồi quyền |
| 10:01:03 | RS introspect mới | Có thể nhận `active: false` và từ chối |
| 10:01:15 | RS sử dụng cache `active: true` còn hạn | Có thể tạm chấp nhận nếu cache chưa bị invalidated theo thiết kế |
| 10:05 | Token đến hạn tự nhiên | Không được tiếp tục dùng dù chưa có sự kiện thu hồi |

Thời gian là ví dụ minh họa. **`expires_in` không bảo đảm token chưa từng bị thu hồi**. Opaque token được kiểm tra qua introspection có thể phản ánh trạng thái thu hồi mới; nhưng RS cache kết quả trước đó có thể tạo độ trễ thu hồi.

Với JWT access token được verify offline, chữ ký hợp lệ và `exp` chưa hết **không tự báo rằng AS vừa thu hồi grant**. Nếu cần thu hồi trước hạn, hệ thống phải có denylist, introspection JWT, sự kiện thu hồi hoặc các cơ chế tương ứng.

**Đừng dùng token response đã lưu làm “bằng chứng cho phép truy cập” ở Resource Server.** RS phải tự đánh giá trạng thái và quyền theo hợp đồng hệ thống.

## 12. Token response gắn với khả năng chịu lỗi của toàn hệ thống ra sao?

Token endpoint là một thành phần trọng yếu: nếu AS không cấp token mới, nhiều client có thể mất quyền truy cập sau khi access token hết hạn. Tuy vậy, sự cố AS không có nghĩa Resource Server phải bỏ kiểm tra token.

| Sự cố | Client cần làm gì | Resource Server cần làm gì |
| --- | --- | --- |
| AS trả lỗi `invalid_grant` | Không tiếp tục dùng grant/refresh token sai; khởi tạo flow lại khi phù hợp | Từ chối token không hợp lệ theo cơ chế validation |
| Token endpoint trả 5xx/timeout | Retry có giới hạn theo đặc tính flow, không gửi credential vào log | Tiếp tục xác minh request theo cơ chế của RS |
| Introspection endpoint lỗi | Client không được tự tuyên bố token vẫn hợp lệ | Dùng cache còn hạn theo chính sách hoặc fail closed |
| AS đã thu hồi refresh token | Client không thể làm mới bằng token đó | Token access cũ được xử lý theo trạng thái/thu hồi thực tế |
| RS gặp access token hết hạn | Client xin token mới khi có quyền, tránh vòng lặp refresh vô tận | Trả 401 phù hợp, không bỏ qua hết hạn |
| JWT khóa ký đã xoay, RS chưa có khóa mới | Client vẫn phải dùng đúng token được AS phát hành | RS chỉ tin khóa phù hợp đã được xác thực; không bỏ qua verify |

Đối với hệ thống opaque token, RS thường kiểm tra trạng thái qua introspection. Có thể cache kết quả `active: true` với TTL ngắn và giới hạn theo `exp`, đồng thời có chiến lược invalidation và fail closed. Đây là thiết kế của **đường kiểm tra token ở RS**, khác với cache HTTP của **token response** tại client.

## 13. Các lỗi triển khai token response thường gặp

| Lỗi | Tác hại | Cách xử lý |
| --- | --- | --- |
| Trả access token qua URL query hoặc redirect dễ lộ | Token bị ghi vào lịch sử, log hoặc referrer | Dùng token endpoint với luồng phù hợp và HTTPS |
| Không đặt `Cache-Control: no-store` khi trả credential | Cache trung gian có thể lưu token | Dùng headers theo RFC 6749 |
| Client mặc định `expires_in` là timestamp Unix | Tính sai hạn token | Hiểu là **số giây tương đối** |
| Client mặc định có refresh token | Flow Client Credentials hoặc policy không có refresh bị lỗi | Chỉ dùng khi trường thực sự được cấp |
| Dùng refresh token để gọi API | Sai mục đích credential | Chỉ gửi access token tới RS |
| Client coi request scope bằng granted scope dù response trả scope hẹp | Yêu cầu vượt quyền được cấp | Tôn trọng `scope` trong response |
| Dùng token Orders để gọi Billing | Token reuse sai audience | AS giới hạn audience; RS kiểm tra lại |
| Client coi token opaque là JWT và decode | Suy đoán claims sai | Opaque do RS tra cứu/introspect |
| Chỉ decode JWT mà không verify | Tin nội dung token giả | RS verify chữ ký, issuer, audience, exp, profile |
| Client log token response để debug | Lộ access/refresh credential | Redact và chỉ log metadata an toàn |
| Coi token response `200` là token luôn hợp lệ tới hết hạn | Bỏ qua thu hồi, policy và quyền đối tượng | RS kiểm tra trạng thái, scope, audience và ACL |
| Hai request refresh đồng thời dùng cùng token rotation | Reuse detection vô tình khóa phiên | Single-flight/đồng bộ cập nhật refresh token |
| Retry code một lần sau timeout không kiểm soát | `invalid_grant` hoặc trạng thái khó phục hồi | Thiết kế retry và recovery theo đặc tính grant |

## 14. Bảng kiểm thử token response

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Token endpoint trả `200`, đủ `access_token` và `token_type` | Client nhận response hợp lệ theo profile/contract |
| Thiếu `access_token` hoặc giá trị không phải chuỗi có nội dung | Từ chối malformed response |
| Thiếu `token_type` hoặc client không hỗ trợ loại đó | Từ chối/không sử dụng token |
| `expires_in=300` | Hiểu 300 giây, tính thời điểm làm mới có khoảng an toàn |
| Response thiếu `expires_in` | Xử lý theo chính sách AS, không gán sống vô hạn |
| Scope được cấp ít hơn yêu cầu | Client áp dụng scope thực tế từ response |
| Token response không có refresh token | Client vẫn xử lý access token đúng, không tự tạo refresh |
| Response Client Credentials có access token | Không mặc định subject là người dùng cuối |
| AS rotation cấp refresh token mới | Client cập nhật an toàn, không tiếp tục dùng token cũ |
| Auth code đã dùng lại/sai PKCE verifier | AS không phát hành token; lỗi grant phù hợp |
| Resource indicator xin API B vượt grant | AS từ chối hoặc giới hạn, không phát hành token vượt quyền |
| Token response không chứa `aud` | Client không mặc định mọi API đều là audience |
| Opaque token đã nhận gửi đến RS | RS introspect/lookup và kiểm tra aud/scope/quyền |
| RS nhận token bị thu hồi trước `expires_in` | RS từ chối khi xác minh trạng thái hiện hành |
| Token endpoint timeout sau khi AS xoay refresh token | Client xử lý trạng thái bất định, không retry mù quáng |
| Response thiếu `no-store`/`no-cache` | Phát hiện lỗi bảo mật theo RFC 6749 |
| Log có raw `access_token` hoặc `refresh_token` | Kiểm thử phải phát hiện và loại bỏ dữ liệu nhạy cảm |
| RS gặp AS/introspection outage | Không fail open; cache hợp lệ theo policy hoặc từ chối |

Các bài kiểm thử nên đo thêm latency cấp token, tỷ lệ lỗi grant, số lần refresh đồng thời, tỉ lệ retry, tỷ lệ lỗi sau rotation và thời gian thực tế mà RS phản ánh việc thu hồi. Khi quan sát, không ghi nguyên văn token/secret.

## 15. Checklist khi tích hợp token endpoint

Một client và Authorization Server cần thống nhất:

1. **Grant type** được hỗ trợ: Authorization Code + PKCE, Client Credentials, Refresh Token hoặc extension cụ thể.
2. **Client authentication:** public/confidential client, phương thức xác thực, PKCE và redirect URI.
3. **Cấu trúc response:** JSON, các trường bắt buộc `access_token` và `token_type`, quy ước `expires_in`, `scope`, refresh token và extension.
4. **Loại access token:** opaque hay JWT; sender-constrained hay Bearer; client có hỗ trợ đúng `token_type` không.
5. **Scope/audience:** quyền nào thực sự được cấp, resource indicator RFC 8707, Resource Server nào có thể chấp nhận token.
6. **Thời hạn và làm mới:** hạn access token, chính sách refresh token, rotation, đồng bộ request refresh và xử lý khi token bị thu hồi.
7. **Bảo mật response:** TLS, `Cache-Control: no-store`, `Pragma: no-cache`, nơi lưu trữ an toàn, redaction trong log/tracing.
8. **Lỗi và khả năng phục hồi:** mã lỗi OAuth, timeout, retry có giới hạn, tránh dùng lại code hoặc refresh token sai.
9. **Kiểm tra tại RS:** opaque introspection hoặc JWT verification, audience, scope, expiration, revocation và quyền trên dữ liệu cụ thể.
10. **Kiểm thử liên thông:** scope bị giảm, multi-audience, token hết hạn/thu hồi, lỗi AS, đa instance và định danh token bị lộ.

**Token response là kết quả cấp quyền ở phía Authorization Server, không phải quyết định cho phép một thao tác tại Resource Server.** Client phải sử dụng đúng token type, thời hạn, scope và audience đã được chấp thuận; Resource Server phải xác minh access token theo loại token thực tế và áp dụng chính sách tài nguyên. Cách tách bạch này giúp hệ thống dùng **opaque access token** bảo đảm quyền truy cập được kiểm soát dù trạng thái token thay đổi sau khi phát hành.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework**, mục 5.1–5.2 và các grant types: cấu trúc token response thành công/lỗi.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách sử dụng Bearer token để gọi API và lỗi `invalid_token`/`insufficient_scope`.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** ràng buộc Authorization Code bằng PKCE.
- **RFC 7662 — OAuth 2.0 Token Introspection:** xác minh opaque token và lấy metadata tại Resource Server.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token trước thời hạn.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** chỉ định và giới hạn resource/audience.
- **RFC 8693 — OAuth 2.0 Token Exchange:** trao đổi token với scope/audience theo chính sách.
- **RFC 7519 — JSON Web Token (JWT):** cấu trúc và các claims của JWT.
- **RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens:** profile JWT access token.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** cách trình token có ràng buộc người gửi.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** thực hành bảo mật cấp token, client và refresh token.
