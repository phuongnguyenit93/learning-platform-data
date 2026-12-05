# Phát hành token

Trong chương **Vòng đời token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này giải thích cách **Authorization Server (AS) phát hành opaque access token trong OAuth 2.0**: kiểm tra yêu cầu cấp quyền, xác định chủ thể và phạm vi truy cập, tạo giá trị token khó đoán, ghi trạng thái, trả kết quả cho client và cho phép Resource Server (RS) xác minh token bằng **introspection**.

Phát hành token là thời điểm hệ thống chuyển một yêu cầu ủy quyền hợp lệ thành **credential có giới hạn quyền và thời gian**. Chất lượng quyết định phát hành ảnh hưởng trực tiếp tới mọi bước sau đó: sử dụng token, kiểm tra audience/scope, caching, hết hạn, thu hồi và khả năng chịu lỗi.

## 1. Phát hành token có nghĩa gì?

Trong OAuth 2.0, **access token** là credential client dùng để truy cập tài nguyên được bảo vệ. **Phát hành token** (*token issuance*) là công việc của AS nhằm tạo và trả một access token sau khi xử lý một yêu cầu hợp lệ, phù hợp với chính sách cấp quyền.

Với **opaque access token**, client và RS không được dựa vào cấu trúc chuỗi token để suy ra danh tính hay quyền truy cập. AS quản lý thông tin tương ứng với token và có thể trả trạng thái, metadata cho RS thông qua endpoint introspection.

Ví dụ, client chỉ nhìn thấy giá trị tương tự:

```text
access_token = "8Crlr4yeYhYfN7nVhZJuXyT6A2c0lP43cI6lp6O1tdM"
```

Đây là chuỗi minh họa, **không phải token đang hoạt động**. Giá trị có thể mang dạng khác vì OAuth 2.0 không quy định một định dạng chuỗi opaque bắt buộc.

Ba khái niệm cần tách biệt:

| Khái niệm | Vai trò |
| --- | --- |
| **OAuth grant** | Căn cứ ủy quyền được dùng để xin token, ví dụ authorization code hoặc client credentials |
| **Access token** | Credential AS cấp cho client để gọi API trong phạm vi được phép |
| **Token introspection** | Cách RS hỏi AS xem token còn hiệu lực và có metadata gì |

Grant không quyết định token phải là JWT hay opaque. Với cùng một grant, AS có thể cấp access token theo một trong nhiều định dạng, tùy cấu hình và hợp đồng với RS. Trọng tâm bài học là **quy trình phát hành opaque access token có trạng thái phía server**.

## 2. Những bên tham gia và trách nhiệm khi phát hành

| Thành phần | Trách nhiệm |
| --- | --- |
| **Resource Owner** | Chủ thể sở hữu/kiểm soát quyền truy cập; có thể tham gia bước ủy quyền tùy grant |
| **Client** | Khởi tạo yêu cầu xin token bằng OAuth flow được hỗ trợ và bảo vệ credential nhận được |
| **Authorization Server** | Xác thực các bên theo grant, áp dụng chính sách, cấp token và quản lý trạng thái |
| **Token store** | Lưu tham chiếu và metadata token hoặc những dữ liệu AS cần để xác minh và thu hồi |
| **Resource Server** | Nhận access token khi có API request, xác minh hiệu lực và thực thi quyền trên tài nguyên |

Kho token có thể là cơ sở dữ liệu, key-value store hoặc kiến trúc dữ liệu nội bộ của AS. **Opaque** không bắt buộc AS phải dùng một bảng token cụ thể; nhưng để minh họa việc quản lý trạng thái và thu hồi, bài này dùng mô hình token có bản ghi tra cứu phía AS.

### Khi nào AS phát hành token?

AS có thể phát hành access token qua nhiều loại grant:

- **Authorization Code Grant**: client đổi authorization code đã được cấp trong quá trình ủy quyền người dùng; PKCE bảo vệ việc đổi mã. Client được yêu cầu xác thực theo loại client và chính sách AS.
- **Client Credentials Grant**: confidential client xác thực với AS và xin token cho quyền đã được cấu hình, thường dành cho tác vụ máy gọi máy.
- **Refresh Token Grant**: khi chính sách cho phép, client dùng refresh token còn hợp lệ để xin access token mới; AS có thể luân chuyển refresh token.

Các luồng khác hoặc extension grants có thể tồn tại, nhưng **mọi token được cấp vẫn phải chịu kiểm tra grant, client, quyền, thời hạn và đối tượng sử dụng**. Không nên phát hành token chỉ vì request có một giá trị `client_id` hoặc một chuỗi authorization code.

## 3. Luồng phát hành opaque access token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant Policy as Chính sách cấp quyền
    participant Store as Kho trạng thái token
    participant RS as Resource Server

    C->>AS: POST /token (grant, client auth và dữ liệu cần thiết)
    AS->>AS: Kiểm tra request và xác thực theo grant
    AS->>Policy: Xác định chủ thể, scope, audience, TTL
    Policy-->>AS: Quyền có thể cấp / từ chối
    alt Yêu cầu không hợp lệ hoặc không được cấp
        AS-->>C: OAuth error response
    else Được phép cấp
        AS->>AS: Tạo opaque token bằng CSPRNG
        AS->>Store: Ghi tham chiếu token + metadata + trạng thái
        Store-->>AS: Xác nhận ghi thành công
        AS-->>C: access_token, token_type, expires_in, scope
        C->>RS: API request + Bearer access token
        RS->>AS: Introspection (RS tự xác thực)
        AS->>Store: Tra trạng thái, expiry, revocation
        Store-->>AS: Token metadata
        AS-->>RS: active + metadata được phép
        RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    end
```

Điểm cần chú ý là **AS phải có cơ sở đáng tin cậy để kiểm tra token trước khi coi quá trình phát hành thành công**. Nếu hệ thống dựa vào token store để introspect, AS cần đảm bảo bản ghi có thể được tra cứu theo mức nhất quán đã cam kết trước khi trả token như credential có thể sử dụng.

## 4. Bước đầu tiên: xác minh yêu cầu xin token

Token endpoint thường được gọi bằng `POST` qua **TLS**, với dữ liệu theo `application/x-www-form-urlencoded`. Các kiểm tra khác nhau theo grant; không được gom tất cả thành “client đã đăng nhập là đủ”.

### 4.1. Ví dụ: cấp token bằng Client Credentials Grant

Inventory Worker đã được đăng ký là confidential client và được phép đọc Reports API.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

AS cần xác nhận:

1. Client authentication thành công với phương thức client đã đăng ký (ví dụ client secret basic, mTLS hoặc private key JWT).
2. Client được phép sử dụng `client_credentials`.
3. `reports:read` là scope hợp lệ và có thể cấp cho client này.
4. `https://reports.example.test/` là resource được phép.
5. Các chính sách khác, chẳng hạn client bị khóa hoặc bị hạn chế theo môi trường, đều được đáp ứng.

Tham số `resource` là **Resource Indicator** theo RFC 8707, được dùng khi AS hỗ trợ. Không nên tự đưa tham số không được AS hỗ trợ vào một OAuth integration rồi coi request là tương thích.

### 4.2. Ví dụ: cấp token bằng Authorization Code Grant

Một ứng dụng đã thực hiện bước ủy quyền người dùng và đang đổi authorization code:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

Ví dụ này chưa thể hiện mọi dạng **client authentication**. Với confidential client, token request thường còn cần phương thức xác thực client đã đăng ký. Với public client, không được yêu cầu một client secret không thể bảo mật. AS phải xác minh code, thời hạn, quyền sở hữu code, client liên quan, redirect URI khi áp dụng và PKCE verifier; một authorization code phải được dùng theo ràng buộc một lần.

**Khác biệt bản chất:** Authorization Code Grant đưa quyền người dùng đã ủy quyền vào ngữ cảnh phát hành; Client Credentials Grant chủ yếu đưa quyền của workload/client vào ngữ cảnh phát hành. Opaque token có thể được phát hành ở cả hai trường hợp.

### 4.3. Trả lỗi thay vì cấp token sai quyền

Một số mã lỗi OAuth token endpoint theo RFC 6749:

| Lỗi | Ý nghĩa ví dụ | Cách xử lý |
| --- | --- | --- |
| `invalid_request` | Thiếu trường bắt buộc hoặc request sai định dạng | Sửa request |
| `invalid_client` | Xác thực OAuth client thất bại | Kiểm tra phương thức xác thực hoặc credential |
| `invalid_grant` | Authorization code/refresh token không hợp lệ, hết hạn hoặc không khớp ràng buộc | Khởi tạo lại luồng hợp lệ |
| `unauthorized_client` | Client không được sử dụng grant được yêu cầu | Cập nhật chính sách client |
| `unsupported_grant_type` | AS không hỗ trợ loại grant | Chọn grant được hỗ trợ |
| `invalid_scope` | Scope xin cấp sai hoặc vượt quyền | Điều chỉnh phạm vi quyền |

Ví dụ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_scope"
}
```

Mã HTTP chính xác còn tùy trường hợp, chẳng hạn `invalid_client` với xác thực HTTP có thể dùng `401 Unauthorized` và `WWW-Authenticate` phù hợp. Một yêu cầu bị từ chối **không được tạo ra access token hoạt động**.

## 5. Chính sách quyết định token được cấp cho ai và để làm gì

Sau khi xác thực request, AS xác định **grant metadata** và **token metadata**. Các thuộc tính dưới đây thường ảnh hưởng quyết định:

| Thuộc tính | Ví dụ | Câu hỏi AS phải trả lời |
| --- | --- | --- |
| `client_id` | `inventory-worker-prod` | Ứng dụng nào nhận token? |
| `sub` hoặc subject nội bộ | `user-123` / service principal | Quyền gắn với chủ thể nào? |
| `scope` | `reports:read` | Hành động nào được phép? |
| `aud` / resource | `https://reports.example.test/` | API nào được phép chấp nhận token? |
| `issued_at` | Thời điểm AS cấp token | Từ khi nào token tồn tại? |
| `not_before` (nếu có) | Thời điểm token bắt đầu có hiệu lực | Có cần trì hoãn sử dụng token? |
| `expires_at` | Sau 900 giây | Khi nào token hết hiệu lực? |
| `grant_id` / phiên cấp quyền | `grant-781` | Token liên quan đến quyết định ủy quyền nào? |
| `token_type` | `Bearer` | Token được trình bày theo cách nào? |
| Trạng thái thu hồi | Ban đầu chưa bị thu hồi | Khi thu hồi, AS sẽ xác minh ra sao? |

Đây là những thuộc tính **mô hình hóa**, không phải tất cả đều là trường response bắt buộc hay claim luôn có trong introspection. Có hệ thống tách grant, client, subject và token thành nhiều bản ghi.

### 5.1. Scope: giới hạn hành động

Giả sử client được phép `reports:read` nhưng gửi yêu cầu xin `reports:read reports:delete`. AS **không được** cấp `reports:delete` chỉ vì client đã yêu cầu. Theo chính sách, AS có thể từ chối `invalid_scope` hoặc xử lý tập scope phù hợp và thông báo chính xác các scope đã cấp. Client phải kiểm tra scope thực tế trong token response khi cần.

Nếu endpoint `DELETE /reports` cần `reports:delete`, RS vẫn phải kiểm tra quyền đó tại thời điểm truy cập. Scope chỉ là một phần của authorization, không thay thế kiểm tra tenant hoặc quyền đối với từng bản ghi.

### 5.2. Audience: giới hạn nơi sử dụng

Một token dành cho Reports API **không tự động hợp lệ tại Payments API**. AS nên ràng buộc token với resource/audience cụ thể, nhất là khi cùng AS cấp token cho nhiều RS.

Ví dụ:

```yaml
client_id: inventory-worker-prod
granted_scopes:
  - reports:read
audiences:
  - https://reports.example.test/
# Chỉ là mô hình minh họa metadata, không phải schema OAuth tiêu chuẩn.
```

RS phải kiểm tra audience khi hợp đồng xác minh cung cấp metadata phù hợp. Nếu không thể xác định token dành cho RS đó, RS không được tự giả định mọi token active đều dùng được cho mình.

### 5.3. Subject: danh tính người dùng hay dịch vụ?

Với Authorization Code Grant, token thường liên quan đến người dùng đã ủy quyền. Với Client Credentials Grant, **không có người dùng trực tiếp đăng nhập**; chủ thể có thể là client/service principal tùy profile của AS, và trường `sub` có thể vắng mặt hoặc có ngữ nghĩa riêng.

Vì thế, RS không nên viết logic `sub == user_id` cho mọi grant. Xác minh và phân quyền phải dựa vào hợp đồng danh tính của AS và loại nghiệp vụ mà endpoint bảo vệ.

### 5.4. Thời hạn: nguyên tắc có giới hạn

AS đặt thời điểm cấp `issued_at` và hết hạn `expires_at` dựa trên chính sách. Ví dụ:

```text
issued_at  = 2030-01-01T00:00:00Z
expires_at = 2030-01-01T00:15:00Z
expires_in = 900 giây
```

Thời gian này chỉ là **ví dụ 15 phút**. Token có scope nhạy cảm hoặc có nguy cơ bị lộ cao thường cần TTL ngắn hơn; hệ thống cũng phải cân nhắc số lần client cần xin lại token và khả năng đáp ứng của AS.

Hạn sử dụng được xác định phía server, không phụ thuộc việc client tự thay đổi `expires_in` hay thời gian hệ thống của client. RS phải áp dụng chính sách hạn dùng tương ứng với dữ liệu introspection/cấu hình tin cậy.

## 6. Tạo opaque token như thế nào để an toàn?

Sau khi quyết định cấp quyền, AS cần tạo một giá trị có **độ ngẫu nhiên đủ mạnh để không thể dự đoán hoặc dò tìm thực tế**.

### 6.1. Dùng CSPRNG và entropy cao

Một cách triển khai điển hình:

1. Dùng **cryptographically secure pseudorandom number generator (CSPRNG)** từ nền tảng đáng tin cậy.
2. Sinh tối thiểu 128 bit entropy; lựa chọn phổ biến là **32 byte ngẫu nhiên (256 bit)** cho bearer token.
3. Mã hóa thành chuỗi URL-safe (chẳng hạn Base64url không padding) để dễ vận chuyển qua HTTP.
4. Kiểm tra và xử lý khả năng va chạm giá trị tra cứu nếu kho dữ liệu yêu cầu duy nhất.

Ví dụ pseudocode:

```text
random_bytes = secure_random(32)        # 256 bit từ CSPRNG
access_token = base64url_no_padding(random_bytes)
# access_token dài khoảng 43 ký tự khi dùng 32 byte
```

**Không** dùng timestamp, số thứ tự tự tăng, `Math.random()`, UUID có độ ngẫu nhiên không bảo đảm hoặc giá trị có thể suy ra từ `client_id` để tạo access token bảo mật. Không cần nhúng `sub`, `scope`, `aud` hay `exp` trực tiếp vào chuỗi opaque.

Token trong ví dụ là **bearer credential**: ai có giá trị gốc có thể gửi nó để xin truy cập nếu không có ràng buộc người gửi bổ sung. Vì vậy token cần được bảo vệ ở mọi lớp.

### 6.2. Không bắt buộc lưu raw token trong kho

Thay vì lưu nguyên chuỗi bearer token có thể bị lộ qua backup/log/DB dump, AS có thể lưu một định danh tra cứu dẫn xuất một chiều.

Ví dụ:

```text
raw_token = base64url_no_padding(secure_random(32))
lookup_id = HMAC_SHA256(server_secret, raw_token)

store(
  lookup_id = lookup_id,
  client_id = "inventory-worker-prod",
  scope = ["reports:read"],
  audience = ["https://reports.example.test/"],
  expires_at = now + 900 seconds,
  revoked = false
)

return raw_token_to_client_once()
```

Khi RS introspect token, AS tính lại HMAC từ raw token do RS gửi để tìm bản ghi. Khóa `server_secret` phải được quản lý như bí mật có độ nhạy cao, dùng nhất quán ở các instance tra cứu và có phương án rotation. Hệ thống cũng có thể dùng hash một chiều thích hợp với token thực sự có entropy cao; HMAC bổ sung lớp bảo vệ khi token store bị lộ.

Đây là **một lựa chọn thiết kế**, không phải yêu cầu bắt buộc của RFC 6749 hoặc RFC 7662. Với mô hình lưu HMAC, khóa tra cứu cần có unique constraint và cách xử lý va chạm hoặc lỗi ghi.

### 6.3. Nếu dùng opaque token ràng buộc người gửi

Để giảm tác động khi bearer token bị sao chép, hệ thống có thể dùng sender-constrained token như **mTLS certificate-bound access token** hoặc **DPoP-bound access token**, khi cả AS, client và RS đều hỗ trợ. Khi phát hành, AS ghi liên kết đến khóa/chứng chỉ được phép; khi sử dụng, RS kiểm tra thêm bằng chứng sở hữu khóa/chứng chỉ đó.

Dù giá trị token vẫn có thể opaque, cơ chế ràng buộc người gửi khác với bearer token thuần túy. Cần định nghĩa chính xác cách RS nhận metadata và kiểm tra proof; không thể chỉ bật mTLS ở AS rồi cho rằng RS tự động xác minh được ràng buộc.

## 7. Ghi trạng thái trước khi công bố token

Nếu AS phát hành token opaque có trạng thái, việc sinh chuỗi token **chưa đủ**. AS cần ghi nhận thông tin để các lần introspection nhận diện đúng token.

Một bảng minh họa:

```sql
CREATE TABLE oauth_access_token (
    token_lookup_id   BYTEA PRIMARY KEY,
    client_id         TEXT NOT NULL,
    subject_id        TEXT,
    audience          TEXT[] NOT NULL,
    scope             TEXT[] NOT NULL,
    issued_at         TIMESTAMPTZ NOT NULL,
    not_before        TIMESTAMPTZ,
    expires_at        TIMESTAMPTZ NOT NULL,
    revoked_at        TIMESTAMPTZ,
    grant_id          TEXT
);

CREATE INDEX oauth_access_token_exp_idx
    ON oauth_access_token (expires_at);
```

Bảng này để giải thích ý tưởng lưu trạng thái; hệ thống thật có thể dùng nhiều bảng, chỉ mục và các chính sách truy cập/bảo mật khác. Cũng có thể dùng kho key-value phân tán với TTL, miễn là các instance AS có cơ sở xác minh nhất quán phù hợp.

### Thứ tự công việc có ý nghĩa

```mermaid
flowchart TD
    A["Yêu cầu OAuth token"] --> B{"Grant, client và scope/audience hợp lệ?"}
    B -->|Không| X["Trả lỗi OAuth; không cấp token"]
    B -->|Có| C["Tạo opaque token bằng CSPRNG"]
    C --> D["Lập metadata: client, subject, scope, aud, exp"]
    D --> E["Ghi bản ghi token vào kho"]
    E --> F{"Ghi thành công và đủ điều kiện tra cứu?"}
    F -->|Không| Y["Trả lỗi tạm thời; xử lý ghi dở nếu có"]
    F -->|Có| G["Trả access token cho client"]
    G --> H["RS có thể introspect token theo hợp đồng nhất quán"]
```

**Không nên trả một token mà AS biết là không có trạng thái hợp lệ để xác minh**. Trên hệ thống nhiều vùng hoặc replica, cần làm rõ khi nào một bản ghi được xem là “đã sẵn sàng”: một ghi thành công ở primary chưa chắc mọi replica phục vụ introspection lập tức thấy bản ghi.

Chiến lược có thể gồm đọc từ nguồn nhất quán đủ mạnh, đảm bảo *read-after-write*, định tuyến ổn định hoặc cơ chế đồng bộ phù hợp. Mục tiêu là tránh token vừa cấp lập tức nhận `active: false` chỉ vì dữ liệu chưa đến nút tra cứu.

### Lỗi sau khi ghi nhưng trước khi client nhận response

Có một trường hợp khó tránh: AS đã ghi token thành công nhưng kết nối với client đứt trước khi token response tới nơi. Khi đó có thể còn **bản ghi token không được client nhận**. Đó không mặc nhiên là lỗ hổng nếu chuỗi gốc không lộ và token có TTL ngắn; hệ thống cần giới hạn số token phát hành, cơ chế cleanup và giám sát.

Client có thể thực hiện lại luồng xin token nếu còn điều kiện hợp lệ; **đừng giả định retry sẽ nhận lại đúng giá trị token trước**. Với authorization code dùng một lần, retry có thể bị từ chối vì code đã được sử dụng; client có thể phải bắt đầu lại authorization flow. Thiết kế recovery phụ thuộc grant và hợp đồng AS, không nên tùy tiện cho phép tái sử dụng authorization code để che lỗi mạng.

## 8. Phản hồi thành công từ token endpoint

Sau khi phát hành thành công, AS trả OAuth token response. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-value-generated-by-as",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Theo RFC 6749, `access_token` và `token_type` là trường chính trong response thành công; `expires_in` được khuyến nghị cung cấp để client biết hạn dùng. `scope` cần được thông báo theo quy tắc RFC nếu khác với scope client yêu cầu; nhiều AS vẫn trả trường này để client dễ kiểm tra. Những trường khác phụ thuộc grant và khả năng AS.

**Không phải mọi token response đều có `refresh_token`.** Với Client Credentials Grant, refresh token **thông thường không nên được phát hành**. Với Authorization Code Grant, refresh token chỉ được cấp khi AS và chính sách ủy quyền cho phép; nó có vòng đời, phạm vi và quy tắc bảo vệ riêng.

### Client xử lý response như thế nào?

- Đọc `token_type` để sử dụng đúng phương thức; với Bearer, gửi token trong header `Authorization: Bearer ...`.
- Dựa vào `expires_in` để cache token ngắn hạn và xin token mới trước khi hết hạn, với biên an toàn cho độ trễ mạng và đồng hồ.
- Tôn trọng **scope thực tế được cấp**, không giả định toàn bộ scope đã yêu cầu đều được chấp thuận.
- Không ghi token vào log, URL, analytics hoặc metric.
- Không cố giải mã opaque token để đọc dữ liệu cấp quyền.

Các header `Cache-Control: no-store` và `Pragma: no-cache` giúp ngăn các HTTP cache trung gian giữ token response; đây là các header bảo mật quan trọng trong OAuth token response. Chúng **không cấm** ứng dụng client lưu credential an toàn theo vòng đời thiết kế, ví dụ cache trong vùng nhớ được bảo vệ.

## 9. Token vừa phát hành được Resource Server xác minh ra sao?

Sau khi client nhận token, việc phát hành chỉ thực sự có giá trị khi RS có thể xác minh và quyết định truy cập một cách đúng đắn.

Client gọi API:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer opaque-value-generated-by-as
```

RS gửi introspection request theo RFC 7662. RS phải tự xác thực với introspection endpoint và dùng TLS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-value-generated-by-as&token_type_hint=access_token
```

AS kiểm tra bản ghi và chính sách. Ví dụ phản hồi thành công:

```json
{
  "active": true,
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["https://reports.example.test/"],
  "token_type": "Bearer",
  "iat": 1893456000,
  "exp": 1893456900
}
```

Hai timestamp ở trên là **Unix seconds minh họa**, cách nhau 900 giây. RFC 7662 yêu cầu trường `active`; các metadata còn lại có thể có hoặc không tùy chính sách AS và quyền của RS. `active: true` không có nghĩa là được phép thực hiện mọi thao tác.

RS phải tiếp tục kiểm tra:

1. Introspection response đến từ AS đáng tin cậy và là kết quả cho token nhận được.
2. Token còn hiệu lực trong ngữ cảnh thời gian và chính sách.
3. Audience có chứa Reports API hoặc đáp ứng hợp đồng audience tin cậy.
4. Scope có chứa `reports:read`.
5. Client/chủ thể có quyền truy cập **báo cáo cụ thể** theo chính sách nghiệp vụ.

Nếu token không tồn tại, hết hạn, bị thu hồi hoặc AS không xem nó còn hoạt động, AS có thể trả:

```json
{"active": false}
```

Với request introspection hợp lệ từ RS đã được phép, HTTP `200 OK` và `active: false` có nghĩa là **endpoint introspection đã xử lý yêu cầu, nhưng token không hoạt động**. Timeout, HTTP `5xx` hoặc lỗi xác thực của RS với AS là lỗi xác minh, không phải bằng chứng token active.

## 10. Những trạng thái sau khi phát hành

```mermaid
stateDiagram-v2
    [*] --> Pending: AS đánh giá yêu cầu
    Pending --> Rejected: Không đạt chính sách
    Pending --> Active: Ghi token thành công, cho phép sử dụng
    Active --> Expired: expires_at đến hạn
    Active --> Revoked: Bị thu hồi trước hạn
    Active --> Inactive: Grant/chủ thể không còn được phép
    Rejected --> [*]
    Expired --> [*]
    Revoked --> [*]
    Inactive --> [*]
```

Các trạng thái trong sơ đồ là **mô hình khái niệm**, không bắt buộc phải có cột `status` với đúng các giá trị này.

- **Active:** token đã cấp, còn trong thời hạn, chưa bị thu hồi và đáp ứng chính sách AS.
- **Expired:** đã qua `expires_at`; không được chấp nhận kể cả bản ghi chưa được dọn.
- **Revoked:** bị thu hồi sớm, ví dụ nghi ngờ credential bị lộ hoặc quyền không còn.
- **Inactive:** grant hoặc chủ thể liên quan bị vô hiệu hóa theo chính sách.

**Không tự khôi phục hiệu lực một access token đã bị thu hồi.** Khi được phép, client xin token mới thông qua grant hợp lệ. Việc vô hiệu hóa client secret và việc thu hồi access token đã phát hành là hai quyết định có thể độc lập tùy AS, nên phải kiểm tra cả hai khi ứng phó sự cố.

## 11. Caching và thời điểm token có hiệu lực

Có hai chỗ thường được cache:

| Cache | Nơi chứa | Mục đích | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Access token cache** | Client | Tránh xin token liên tục | Dùng token quá hạn, lộ bearer token, nhiều request xin mới đồng thời |
| **Introspection response cache** | Resource Server | Tránh gọi AS cho từng API request | Chấp nhận trạng thái cũ sau khi token đã bị thu hồi |

### 11.1. Client cache token đã nhận

Nếu AS trả `expires_in: 900`, client có thể lưu token an toàn và chủ động xin mới trước khi hết 900 giây. Ví dụ biên an toàn 30 giây: client dự định thay token sau khoảng 870 giây. Đây là chính sách phía client, **không kéo dài thời gian hợp lệ ở AS**.

Để tránh hàng trăm tác vụ cùng xin token mới, có thể dùng cơ chế *single-flight* tại client, thêm độ phân tán thời điểm làm mới và giới hạn retry. Với client credentials, thường xin access token mới bằng cách xác thực client và gọi lại token endpoint.

### 11.2. RS cache phản hồi introspection

RS có thể cache kết quả `active: true` trong thời gian ngắn, với khóa cache gắn với token và ngữ cảnh xác minh (issuer/AS, RS/audience, phiên bản chính sách nếu cần). TTL phải bị chặn bởi thời hạn còn lại của token khi biết `exp` và TTL cấu hình.

Ví dụ:

- Token sống 15 phút.
- RS introspect tại giây thứ 100 và cache `active: true` trong 20 giây.
- AS thu hồi token ở giây thứ 103.
- Trong khoảng còn lại của cache, RS **có thể vẫn chấp nhận token** nếu không có cơ chế invalidation.

Do đó, **không thể hứa mọi trường hợp thu hồi opaque token tức thời tại RS khi đang cache kết quả**. Giảm TTL, invalidation, đọc trạng thái nhất quán hơn hoặc introspection lại tại thao tác nhạy cảm giúp rút ngắn cửa sổ rủi ro.

Không cache lỗi timeout, HTTP 5xx hoặc lỗi xác thực RS với introspection endpoint thành `active: true`. Nếu không có kết quả cache còn hiệu lực và AS không thể xác minh, chính sách an toàn mặc định là **không cấp quyền**, có thể trả lỗi tạm thời cho client.

## 12. Xử lý lỗi trong quá trình phát hành

Hệ thống phát hành phải quản lý cả lỗi giao thức lẫn lỗi hạ tầng.

| Điểm lỗi | Ví dụ | Hành vi nên có |
| --- | --- | --- |
| Xác thực client/grant | Secret sai, code đã dùng, verifier không khớp | Trả lỗi OAuth thích hợp, không cấp token |
| Chính sách cấp quyền | Client xin audience hoặc scope không được phép | Từ chối hoặc giảm scope theo chính sách, phản ánh kết quả chính xác |
| Sinh token | CSPRNG hoặc nguồn entropy không sẵn sàng | Không hạ cấp sang random yếu; trả lỗi tạm thời |
| Ghi token store | DB timeout, transaction rollback | Không trả thành công khi chưa có trạng thái đủ để kiểm tra |
| Đồng bộ nhiều replica | Token được ghi nhưng replica introspection chưa nhận | Thiết kế nhất quán/định tuyến đọc; theo dõi độ trễ cấp đến xác minh |
| Gửi response tới client | Kết nối đứt sau khi token đã ghi | Giữ TTL/cleanup, tránh giả định retry là idempotent |
| Tải lớn tại token endpoint | Nhiều client đồng loạt xin token | Rate limit, backoff có jitter, cache token tại client |
| Lộ credential/token | Log vô tình chứa bearer token | Che dữ liệu nhạy cảm, hạn chế truy cập log, luân chuyển/thu hồi theo sự cố |

### Khả năng chịu lỗi và chọn điểm đánh đổi

Trong kiến trúc opaque token, AS và token store góp phần quyết định **tính sẵn sàng của việc cấp token mới**, còn introspection góp phần quyết định **tính sẵn sàng của việc xác minh** tại RS.

- **AS có nhiều instance:** dùng kho trạng thái/chính sách chung hoặc cơ chế phân tán phù hợp; không gắn token vào RAM của một instance duy nhất nếu cần truy cập xuyên instance.
- **Token store có replica:** xác định hợp đồng consistency, đặc biệt cho token mới phát hành và thu hồi.
- **Thành phần bị quá tải:** timeout hữu hạn, connection pooling, retry có giới hạn, exponential backoff + jitter, circuit breaker.
- **RS không gọi được introspection:** fail closed nếu không có kết quả cache còn hợp lệ theo chính sách. Đừng tự gán `active: true` khi không có bằng chứng.
- **Token endpoint tạm dừng:** client có thể dùng access token đã nhận còn hiệu lực; khả năng xin token mới và khả năng dùng token hiện có là hai hoạt động khác nhau, còn phụ thuộc RS có xác minh được hay không.

Một hệ thống có thể chấp nhận một số độ trễ trong thu hồi để tăng availability, nhưng phải **định lượng rõ giới hạn cache và rủi ro** thay vì ẩn lựa chọn đó sau mặc định kỹ thuật.

## 13. Bảo vệ an toàn ngay tại thời điểm phát hành

Checklist thiết kế cho AS:

1. **Chỉ cấp sau khi xác thực và phân quyền:** client authentication phù hợp; kiểm tra grant, code/verifier nếu có, scope, audience và điều kiện chính sách.
2. **Token khó đoán:** dùng CSPRNG, entropy mạnh, xử lý va chạm và tránh nhúng dữ liệu nhạy cảm vào chuỗi opaque.
3. **Quyền tối thiểu:** scope/audience theo API đích, TTL thích hợp; không cấp quyền vượt đăng ký.
4. **Bảo vệ dữ liệu nhạy cảm:** TLS, secret manager, không ghi client secret, authorization code, raw access token hoặc refresh token vào log.
5. **Kho trạng thái được bảo vệ:** giới hạn truy cập, mã hóa và kiểm soát backup theo threat model; có thể lưu HMAC/fingerprint thay raw token.
6. **Đảm bảo khả năng xác minh:** bản ghi/metadata token phải sẵn sàng cho introspection theo hợp đồng consistency.
7. **Hỗ trợ hết hạn và thu hồi:** AS biết thời điểm hết hạn và cơ chế đánh dấu inactive; RS không được chấp nhận token quá hạn.
8. **Kiểm tra ràng buộc người gửi khi áp dụng:** mTLS/DPoP cần cả AS và RS hiểu cùng profile token.
9. **Bảo vệ token endpoint:** rate limiting, chống lạm dụng, giám sát bất thường và giới hạn số token được cấp.
10. **Theo dõi sự cố mà không làm lộ token:** đo latency, lỗi, độ trễ đồng bộ, tỷ lệ phát hành và phân bố TTL bằng metadata không nhạy cảm.

### Quan sát và giám sát nên ghi nhận gì?

Các số đo hữu ích:

- Số lần cấp token thành công/thất bại theo `client_id`, loại grant và nhóm lỗi.
- Độ trễ token endpoint ở p50/p95/p99; thời gian xác thực và thời gian ghi token store.
- Lỗi bị từ chối do scope/audience, client bị khóa, grant không hợp lệ.
- Số token còn hạn và tỷ lệ cleanup sau hết hạn.
- Tỷ lệ token mới phát hành introspect thành công; độ trễ từ ghi trạng thái đến khi RS xác minh.
- Độ trễ phát hiện thu hồi tại RS khi có cache.
- Tỷ lệ request token lặp lại bất thường, có thể báo hiệu client cache sai hoặc retry storm.

Chỉ ghi dữ liệu audit cần thiết (ví dụ client ID, grant ID không nhạy cảm, request ID và loại quyết định). Không biến `access_token` thành nhãn metric, log message hoặc URL.

## 14. Ví dụ xuyên suốt: phát hành opaque token cho Inventory Worker

**Bài toán:** Một worker backend cần gọi Reports API mỗi 5 phút để đọc tồn kho của tenant `tenant-A`. Worker chạy không có người dùng đăng nhập, được cấp `reports:read` cho audience `https://reports.example.test/`.

**Cấu hình minh họa tại AS:**

```yaml
client_id: inventory-worker-prod
allowed_grant_types:
  - client_credentials
allowed_scopes:
  - reports:read
allowed_resources:
  - https://reports.example.test/
access_token_ttl_seconds: 900
# Cấu hình giả định để học, không phải schema tiêu chuẩn của AS cụ thể.
```

**Diễn biến phát hành:**

1. Worker đọc credential từ secret manager rồi gửi token request qua TLS, xin scope `reports:read` và resource Reports API.
2. AS xác thực client, kiểm tra grant được phép và xác nhận resource/scope hợp lệ.
3. AS sinh 32 byte ngẫu nhiên bằng CSPRNG, mã hóa Base64url thành opaque access token.
4. AS lưu lookup fingerprint/HMAC và metadata: `client_id=inventory-worker-prod`, `scope=reports:read`, `aud=https://reports.example.test/`, thời điểm cấp và hết hạn 15 phút.
5. Khi ghi trạng thái thành công và AS có thể đáp ứng hợp đồng xác minh, AS trả `access_token`, `token_type=Bearer` và `expires_in=900`.
6. Worker gọi Reports API bằng bearer token. RS introspect và kiểm tra `active`, audience, scope cùng quyền đọc tenant `tenant-A`.
7. Khi worker xin dữ liệu `tenant-B`, RS từ chối nếu policy không cho phép, **dù token vẫn active**.
8. Quản trị viên thu hồi token trước hạn, AS cập nhật trạng thái. Introspection mới trả `active: false`; nếu có cache tại RS, hiệu lực thu hồi có thể bị trễ trong giới hạn TTL đã định.

### Thử phân tích các trường hợp biên

| Tình huống | Dự kiến |
| --- | --- |
| Client xin thêm `reports:write` nhưng chưa được cấp quyền | AS từ chối hoặc chỉ cấp scope được phép và thông báo chính xác |
| AS đã ghi token nhưng chưa kịp trả response | Có thể còn bản ghi không được client nhận; cleanup theo TTL, xử lý retry theo grant |
| Token mới cấp nhưng RS introspect qua replica chậm | Có thể gặp false inactive; phải giải quyết consistency chứ không tự bỏ xác minh |
| Token bị lộ trong log | Thu hồi token và điều tra đường rò rỉ; khắc phục logging |
| Token hết 15 phút nhưng record vẫn tồn tại | Token không còn active; cleanup có thể chạy sau |
| RS nhận `active: true` nhưng sai audience | RS phải từ chối |
| RS không gọi được AS và không có cache còn hạn | Không cấp quyền; trả lỗi tạm thời thích hợp |

## 15. Opaque token và JWT khác nhau tại bước phát hành nào?

| Khía cạnh | Opaque access token có trạng thái | JWT access token tự chứa |
| --- | --- | --- |
| Giá trị phát hành | Chuỗi tham chiếu khó đoán, không có claim đọc được theo hợp đồng | Token có cấu trúc claims, được ký theo định dạng JWT/JWS phù hợp |
| Phần AS cần quản lý | Trạng thái/metadata tra cứu, khóa lookup nếu dùng HMAC | Khóa ký, claim và chính sách; có thể có trạng thái bổ sung |
| RS kiểm tra hiệu lực | Introspection hoặc cơ chế xác minh đã thỏa thuận | Kiểm chứng chữ ký, issuer, audience, thời hạn, thuật toán và claim |
| Thu hồi trước hạn | AS thay đổi trạng thái; RS chịu ảnh hưởng bởi cache | Thường cần TTL ngắn, denylist hoặc tra cứu trạng thái bổ sung |
| Nguy cơ nếu lộ credential | Bearer token bị sao chép có thể bị dùng tới khi hết hiệu lực/thu hồi | JWT bearer token bị sao chép cũng có nguy cơ tương tự |
| Khả năng đổi chính sách trong vòng đời | Có thể phản ánh ở lần introspection mới tùy cách AS tính trạng thái | Claims đã ký không tự đổi; cần token mới hoặc kiểm tra chính sách bổ sung |

**JWT không tự động là “stateless toàn hệ thống”.** AS có thể vẫn giữ grant/phiên, còn RS có thể phải kiểm tra danh sách thu hồi. Ngược lại, **opaque không tự động an toàn hơn JWT**: an toàn phụ thuộc chính sách cấp quyền, random, kênh truyền, xác minh, cache, thời hạn và triển khai của từng hệ thống.

## 16. Câu hỏi củng cố

1. Vì sao AS phải xác thực client và kiểm tra grant trước khi sinh opaque token, dù client đã gửi `client_id`?
2. Tại sao `scope` và `audience` cần được quyết định khi phát hành, rồi tiếp tục kiểm tra ở RS?
3. Token được tạo bằng CSPRNG 32 byte đem lại lợi ích gì so với token ghép từ timestamp và client ID?
4. Điều gì xảy ra nếu AS trả token trước khi ghi trạng thái thành công? Trong hệ thống có replica, cần giải quyết vấn đề gì?
5. `expires_in` trong response có vai trò gì đối với client, và vì sao RS không tin vào đồng hồ của client?
6. Khi client credentials đã bị thu hồi, access token đã cấp có luôn tự mất hiệu lực không? Phải kiểm chứng điều gì tại AS?
7. Vì sao RS không được biến timeout introspection thành `active: true`?
8. RS có cache kết quả introspection 30 giây; độ trễ thu hồi có thể ảnh hưởng quyết định như thế nào?
9. Khi AS đã cấp token thành công nhưng response bị mất, client nên làm gì và tại sao retry có thể khác giữa client credentials và authorization code?

### Ghi nhớ

Quy trình **phát hành opaque access token** gồm: xác thực yêu cầu OAuth → ra quyết định cấp quyền (client/subject/scope/audience/TTL) → tạo token ngẫu nhiên an toàn → ghi trạng thái có thể xác minh → trả token response qua kênh bảo mật. Sau khi phát hành, RS phải xác minh token qua introspection, rồi kiểm tra tiếp scope, audience và quyền trên tài nguyên.

Thiết kế tốt không dừng ở việc sinh được chuỗi token: phải quản lý đồng bộ trạng thái, thời hạn, thu hồi, caching và lỗi hạ tầng để một token mới cấp có thể được dùng đúng quyền, đúng thời điểm, và bị từ chối an toàn khi không còn hợp lệ.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, token endpoint, token response và lỗi.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE cho Authorization Code Grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS xác minh trạng thái access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng và bảo vệ bearer token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực client và token ràng buộc mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access token.
