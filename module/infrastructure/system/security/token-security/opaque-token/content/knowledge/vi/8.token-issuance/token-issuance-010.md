# Lỗi phát hành token trong OAuth 2.0

**Chương:** Token issuance  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **phát hành access token** là một quyết định bảo mật của **Authorization Server (AS)**. Trước khi trả token, AS phải kiểm tra loại grant, danh tính Client khi cần, bằng chứng cấp quyền, scope, tài nguyên đích và các điều kiện hiệu lực. Khi bất kỳ điều kiện nào không đạt hoặc hệ thống không thể hoàn tất phát hành, **token endpoint phải từ chối hoặc trả lỗi phù hợp**.

Với **opaque access token**, AS thường tạo một giá trị bí mật khó đoán và quản lý metadata/trạng thái của nó. Điều này bổ sung một rủi ro vận hành quan trọng: nếu AS trả token trước khi trạng thái có thể được xác minh nhất quán, Client nhận token nhưng **Resource Server (RS)** lại thấy `active: false` khi gọi **introspection**. Vì vậy, xử lý lỗi phát hành phải bao quát cả **kiểm tra OAuth**, **commit trạng thái**, **phản hồi qua mạng** và **hành vi thử lại của Client**.

Bài học giải thích các mã lỗi token endpoint theo RFC 6749, những lỗi riêng của Authorization Code + PKCE, Client Credentials và Refresh Token, cách phân biệt lỗi grant với lỗi hạ tầng, bảo vệ thông tin nhạy cảm và vận hành an toàn khi xảy ra sự cố.

## 1. Lỗi phát hành token xảy ra ở đâu?

Một giao dịch OAuth 2.0 thường có nhiều điểm kiểm tra khác nhau:

| Giai đoạn | Ví dụ lỗi | Ai xử lý? |
|---|---|---|
| **Authorization endpoint** | Client gửi redirect URI không được phép; người dùng từ chối cấp quyền; đăng nhập thất bại. | AS và Client xử lý theo giao thức redirect/hiển thị phù hợp. |
| **Token endpoint** | Code hết hạn, PKCE sai, Client xác thực thất bại, grant không được phép. | AS trả lỗi token endpoint; Client xử lý theo mã lỗi. |
| **Lưu/truy xuất trạng thái khi phát hành** | Database lỗi, token trùng khóa tra cứu, commit dở dang, sao chép trạng thái chậm. | AS ngăn công bố token không thể xác minh và ghi nhận lỗi vận hành. |
| **Đường truyền phản hồi** | AS đã commit nhưng kết nối bị ngắt trước khi Client nhận token. | Client xử lý kết quả không chắc chắn; AS bảo vệ tính một lần của grant. |
| **Sử dụng token tại API** | Token bị thu hồi, sai audience, thiếu scope hoặc introspection timeout. | RS xử lý lỗi xác thực/phân quyền và thông báo phù hợp cho Client. |

**Lỗi phát hành tại token endpoint khác với lỗi xác minh ở Resource Server.** Ví dụ, `invalid_grant` là một lỗi Client có thể gặp khi đổi authorization code, còn `active: false` là kết quả AS trả cho RS khi introspect token. Không dùng chung một nhánh xử lý chỉ vì cả hai đều khiến yêu cầu cuối cùng không được cấp quyền.

### Trình tự phát hành và điểm có thể thất bại

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token/Grant Store
    participant RS as Resource Server
    C->>AS: POST /token với grant và client authentication
    AS->>AS: Kiểm tham số và xác thực Client
    alt Yêu cầu hoặc Client không hợp lệ
        AS-->>C: OAuth error (ví dụ invalid_request, invalid_client)
    else Request hợp lệ
        AS->>S: Xác minh grant/code/refresh token
        alt Grant không hợp lệ hoặc không được phép
            S-->>AS: Từ chối
            AS-->>C: OAuth error (ví dụ invalid_grant)
        else Grant được phép
            AS->>AS: Xác định scope, audience, TTL
            AS->>AS: Sinh opaque token bằng CSPRNG
            AS->>S: Commit grant state + token metadata
            alt Commit thất bại
                S-->>AS: Lỗi
                AS-->>C: Lỗi hạ tầng, không phát hành token chưa commit
            else Commit thành công
                S-->>AS: OK
                AS-->>C: access_token + token_type + expires_in
                C->>RS: Gọi API bằng Bearer token
                RS->>AS: Introspect opaque token
                AS-->>RS: active + metadata được phép
            end
        end
    end
```

Sơ đồ minh họa nguyên tắc: **không công bố opaque token khi trạng thái phát hành chưa sẵn sàng để kiểm tra**. Nếu mạng ngắt sau commit nhưng trước khi Client nhận phản hồi, AS có thể đã phát hành token; Client **không được mặc định giao dịch đã thất bại hoàn toàn và có thể phát lại grant như chưa dùng**.

## 2. Cấu trúc phản hồi lỗi của token endpoint

Theo **RFC 6749, mục 5.2**, khi yêu cầu token không hợp lệ, AS thường trả **HTTP 400 Bad Request** với body JSON chứa trường **`error`**. Trường `error_description` và `error_uri` là tùy chọn.

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant",
  "error_description": "The authorization grant is invalid or expired"
}
```

Ý nghĩa các trường:

| Trường | Mức độ | Công dụng |
|---|---|---|
| **`error`** | Bắt buộc trong phản hồi lỗi OAuth token endpoint theo RFC 6749. | Mã máy có thể xử lý, ví dụ `invalid_client` hoặc `invalid_grant`. |
| **`error_description`** | Tùy chọn. | Mô tả ngắn hỗ trợ chẩn đoán; không phải hợp đồng để Client parse theo câu chữ. |
| **`error_uri`** | Tùy chọn. | URL tới tài liệu giải thích lỗi nếu AS cung cấp. |

**Không nên dựa hoàn toàn vào HTTP status.** `invalid_client` có thể đi với HTTP 401 tùy phương thức xác thực; lỗi phụ thuộc AS có thể trả 5xx; khi token endpoint trả 400, Client cần đọc `error` để biết nên sửa yêu cầu, đăng nhập lại hay dừng.

Phản hồi thành công lại có cấu trúc khác:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_EXAMPLE_RANDOM_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Đây là ví dụ **opaque token**; Client không thể đọc claims bằng cách giải mã giá trị `access_token`. Token chỉ được sử dụng khi AS đã cấp thành công và Client đã nhận được phản hồi hợp lệ. Một phản hồi **HTTP 200 nhưng thiếu `access_token` hoặc `token_type`** là lỗi hợp đồng/phản hồi, không được Client xem như thành công.

## 3. Sáu mã lỗi chuẩn thường gặp ở token endpoint

RFC 6749 định nghĩa các giá trị `error` sau cho token endpoint:

| Mã lỗi | Nguyên nhân thường gặp | Hành vi Client phù hợp |
|---|---|---|
| **`invalid_request`** | Thiếu tham số bắt buộc; tham số trùng; sai định dạng; gửi nhiều cách xác thực Client trong cùng request. | Sửa request/cấu hình; không retry nguyên yêu cầu vô hạn. |
| **`invalid_client`** | AS không xác thực được Client, ví dụ secret sai hoặc phương thức xác thực không phù hợp. | Kiểm tra cấu hình/credential; không chuyển secret về browser hoặc thử nhiều secret một cách mù quáng. |
| **`invalid_grant`** | Grant/code/refresh token không hợp lệ, hết hạn, bị thu hồi, đã dùng lại, hoặc không khớp Client/redirect URI. | Ngừng dùng grant đó; khởi tạo giao dịch cấp quyền mới khi phù hợp. |
| **`unauthorized_client`** | Client đã được nhận diện nhưng **không được phép dùng grant type** được yêu cầu. | Sửa đăng ký Client/chọn grant được phép. |
| **`unsupported_grant_type`** | AS không hỗ trợ grant type trong request. | Sửa lựa chọn grant theo khả năng AS; không tự thêm loại không hỗ trợ. |
| **`invalid_scope`** | Scope yêu cầu không hợp lệ, không nhận biết, sai định dạng hoặc vượt phạm vi được phép. | Yêu cầu scope hợp lệ và theo chính sách cấp quyền. |

Các mã trên được dùng để quyết định **hành vi**, không nên dùng thông điệp `error_description` làm cơ sở logic. Nếu AS có mã lỗi mở rộng, Client cần xử lý theo hợp đồng AS; không suy đoán rằng mọi chuỗi `error` không thuộc bảng trên đều có nghĩa là `invalid_grant`.

### Chú ý riêng với `invalid_client` và HTTP 401

RFC 6749 cho phép token endpoint trả **HTTP 401 Unauthorized** với `invalid_client`. Khi Client cố xác thực bằng header `Authorization` và xác thực thất bại, AS phải trả 401 cùng header **`WWW-Authenticate`** tương ứng. Ví dụ với phương thức Basic:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

HTTP 401 này là kết quả **AS từ chối xác thực Client tại token endpoint**, khác với HTTP 401 mà **RS** trả khi bearer access token thiếu/hết hiệu lực. Việc xử lý cần phân biệt rõ endpoint phát sinh lỗi.

## 4. Lỗi khi đổi Authorization Code + PKCE

Trong **Authorization Code flow**, Client nhận một authorization code ngắn hạn qua redirect rồi đổi code tại token endpoint. PKCE ràng buộc code với giao dịch ban đầu bằng `code_verifier` và `code_challenge`.

Một yêu cầu token minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_EXAMPLE
```

Các trường `CODE_EXAMPLE` và `VERIFIER_EXAMPLE` chỉ là placeholder. AS cần xác minh:

1. **Authorization code có tồn tại, chưa hết hạn và chưa bị đổi** hay không.
2. Code có được cấp **cho đúng Client** đang gọi token endpoint hay không.
3. `redirect_uri` có khớp giá trị gắn với code/yêu cầu ủy quyền theo quy tắc của giao thức hay không.
4. `code_verifier` có khớp `code_challenge` đã liên kết với code, theo `S256` và chính sách PKCE hay không.
5. Client có được phép dùng `authorization_code` và còn đáp ứng các điều kiện chính sách hay không.

| Tình huống | Lỗi điển hình | Cách xử lý |
|---|---|---|
| Code hết hạn hoặc đã được dùng. | `invalid_grant` | Hủy giao dịch, bắt đầu authorization flow mới nếu phù hợp. |
| Code được cấp cho Client khác. | `invalid_grant` | Không cấp token; điều tra cấu hình hoặc hành vi bất thường. |
| `redirect_uri` không khớp ràng buộc của code. | `invalid_grant` | Sửa cấu hình redirect; không tự đổi sang redirect tùy ý. |
| PKCE verifier sai so với challenge gắn với code. | `invalid_grant` | Không tự thử các verifier khác; tạo giao dịch mới. |
| Thiếu `code` hoặc tham số bắt buộc. | `invalid_request` | Sửa request và quản lý trạng thái giao dịch. |
| Confidential Client gửi secret sai. | `invalid_client` | Sửa credential của Client; không dùng token endpoint để dò secret. |

**Bảo mật quan trọng:** AS phải đảm bảo code **chỉ được đổi một lần**, kể cả khi có hai request đến đồng thời. Nếu AS chỉ kiểm `used=false` rồi cập nhật sau khi đã trả token, hai request có thể cùng thành công khi gặp race condition.

### Redirect và lỗi ở authorization endpoint là vấn đề riêng

Khi người dùng từ chối cấp quyền, authorization endpoint có thể redirect tới Client với `error=access_denied` nếu callback đã được xác minh là an toàn. Nếu `redirect_uri` ban đầu không hợp lệ, AS **không được redirect lỗi đến địa chỉ đó**.

Các mã **`server_error`** và **`temporarily_unavailable`** được RFC 6749 định nghĩa trong ngữ cảnh phản hồi **authorization endpoint** (khi lỗi cần được chuyển về qua redirect). Chúng **không nằm trong sáu mã lỗi chuẩn của token endpoint ở mục 5.2**. Với lỗi hạ tầng tại token endpoint, Client phải chú ý HTTP status và hợp đồng AS; không mặc định endpoint bắt buộc trả hai mã trên.

## 5. Lỗi khi cấp token bằng Client Credentials

Với `grant_type=client_credentials`, Client sử dụng danh tính và credential của chính nó để xin token; không có authorization code hay bước đăng nhập người dùng qua trình duyệt trong giao dịch này.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-service-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

Các lỗi điển hình:

- **`invalid_client`:** Client không xác thực được, khóa/secret sai hoặc phương thức xác thực không được chấp nhận.
- **`unauthorized_client`:** Client không được phép sử dụng Client Credentials dù có thể được nhận diện.
- **`invalid_scope`:** Client xin scope không được AS chấp thuận hoặc scope sai.
- **`unsupported_grant_type`:** AS không hỗ trợ `client_credentials` ở endpoint được gọi.
- **Lỗi 5xx/timeout:** hệ thống cấp token tạm thời không sẵn sàng; không đồng nghĩa Client hết quyền.

Token được cấp theo Client Credentials thường đại diện cho **dịch vụ hoặc Client**, không nên tự gán cho nó `sub` là một người dùng. Nếu AS trả opaque token, RS vẫn cần kiểm tra `active`, audience, scope và quyền ứng dụng qua introspection.

### Yêu cầu audience và resource indicator

AS có thể giới hạn token theo tài nguyên đích, ví dụ `reports-api`. Nếu hỗ trợ **RFC 8707 Resource Indicators**, Client có thể gửi tham số `resource` trong yêu cầu cấp quyền/token theo hợp đồng phù hợp. RFC 8707 định nghĩa mã mở rộng **`invalid_target`** khi tài nguyên được yêu cầu không hợp lệ, không nhận biết hoặc không chấp nhận được.

Không giả định `invalid_target` là một trong sáu mã cơ bản của RFC 6749, hoặc mọi AS đều hỗ trợ `resource`. Với AS không hỗ trợ, Client phải dùng cấu hình và hợp đồng API đích được công bố; không cố đổi tham số `audience` bằng phỏng đoán.

## 6. Lỗi khi làm mới bằng Refresh Token

Nếu AS đã cấp refresh token và Client được phép sử dụng, Client gửi token đó tới **token endpoint của AS**, không gửi tới Resource Server:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_EXAMPLE
```

Các lý do thường gặp khiến refresh thất bại:

| Tình huống | Dấu hiệu thường gặp | Hành động |
|---|---|---|
| Refresh token hết hạn hoặc đã bị thu hồi. | `invalid_grant` | Xóa credential không dùng được và yêu cầu cấp quyền mới nếu cần. |
| Refresh token ràng buộc Client khác. | `invalid_grant` | Không cấp token; kiểm tra danh tính/đăng ký Client. |
| Refresh token cũ được sử dụng lại sau **rotation**. | `invalid_grant` hoặc lỗi theo chính sách AS. | Chặn replay, xử lý thu hồi token family theo chính sách, ghi nhận sự cố. |
| Client authentication sai. | `invalid_client` | Kiểm tra credential Client, không nhầm với lỗi của refresh token. |
| Refresh xin scope rộng hơn phạm vi ban đầu. | Thường `invalid_scope` hoặc bị từ chối theo chính sách. | Yêu cầu scope hợp lệ, không tự leo thang quyền. |
| Token endpoint timeout sau khi có thể đã xoay refresh token. | Không biết giao dịch đã commit hay chưa. | Không tự động dùng token cũ lặp lại vô hạn. |

**Refresh token rotation** đặc biệt cần xử lý cẩn thận: lần refresh thành công có thể vô hiệu hóa refresh token cũ và trả token mới. Nếu Client gửi hai request song song cùng token cũ, request thứ hai có thể bị coi là tái sử dụng bất thường, dẫn đến thu hồi cả nhóm token.

Để giảm lỗi, Client nên **chỉ có một thao tác refresh đang chạy cho mỗi phiên/grant** (single-flight), cập nhật token mới và trạng thái phiên theo cách nhất quán, đồng thời xử lý timeout và phản hồi thất bại theo chính sách của AS. Không chuyển refresh token tới log, URL hoặc API tài nguyên.

## 7. Lỗi hạ tầng và trường hợp phát hành không chắc chắn

Không phải mọi yêu cầu thất bại đều là `invalid_grant` hoặc `invalid_client`. Lỗi hạ tầng có thể xảy ra **trước, trong hoặc sau khi AS commit token**.

### 7.1. Lỗi trước khi tạo token

Ví dụ AS không truy vấn được thông tin Client hoặc kho grant. Nếu chưa thể xác minh điều kiện cấp quyền, **không cấp token dựa trên suy đoán**. Trả lỗi dịch vụ tạm thời theo hợp đồng, theo dõi độ trễ và tránh tiết lộ chi tiết database/credential trong body lỗi.

### 7.2. Lỗi khi lưu opaque token

Giả sử AS sinh `opa_XYZ...` rồi ghi metadata vào Token Store nhưng thao tác commit thất bại. Nếu AS vẫn trả HTTP 200, Client sẽ gửi token tới `orders-api`; RS introspect và không thấy token đang hoạt động.

Nguyên tắc triển khai:

1. Xác minh grant/Client/scope/audience và sinh giá trị token khó đoán bằng CSPRNG.
2. Chuẩn bị metadata có thẩm quyền: Client, chủ thể nếu có, scope, audience, hạn dùng, trạng thái.
3. Ghi token và cập nhật trạng thái grant có liên quan theo cơ chế nhất quán.
4. **Chỉ trả token sau khi commit cần thiết hoàn tất** theo cam kết của hệ thống.
5. Nếu commit lỗi, không phát hành token chưa được lưu thành công và không trả token thô trong lỗi.

Với Authorization Code, **đánh dấu code đã dùng và tạo token phải chống race**. Với refresh rotation, **vô hiệu hóa refresh token cũ và phát hành token mới** cần có cơ chế nhất quán tránh trạng thái nửa vời. Nếu nhiều kho dữ liệu tham gia và không có giao dịch nguyên tử chung, phải thiết kế điều phối trạng thái/khôi phục lỗi rõ ràng.

### 7.3. AS đã commit nhưng Client không nhận phản hồi

Đây là tình huống khó: AS commit thành công, có thể đã tiêu thụ authorization code hoặc xoay refresh token; ngay sau đó mạng bị ngắt. Client chỉ thấy timeout, **không biết token đã được cấp hay chưa**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token/Grant Store
    C->>AS: POST /token với authorization code
    AS->>DB: Consume code + commit opaque token
    DB-->>AS: Commit thành công
    AS--xC: Mất kết nối trước khi nhận token response
    Note over C,AS: Client thấy timeout; AS đã dùng code
    C->>AS: Retry code cũ (nếu Client tự thử)
    AS-->>C: invalid_grant vì code đã dùng
```

Không kết luận rằng AS phát hành "nhầm" vì retry bị `invalid_grant`: code đã được dùng là hành vi đúng của grant một lần. Client cần **khởi tạo giao dịch Authorization Code mới** khi không có cách khôi phục kết quả an toàn được AS hỗ trợ.

Với refresh token rotation, việc retry refresh token cũ sau timeout có thể kích hoạt chính sách phát hiện replay. Một số AS thiết kế cơ chế idempotency/khôi phục chuyên biệt; **OAuth 2.0 không mặc định bảo đảm POST /token là idempotent**. Chỉ dùng idempotency key hoặc cơ chế phục hồi khi AS công bố hợp đồng rõ ràng và bảo vệ chống replay.

### 7.4. Token vừa cấp nhưng RS chưa thấy trạng thái

AS có thể ghi vào một vùng dữ liệu và introspection ở vùng khác đọc từ bản sao chậm đồng bộ. Khi Client gọi API ngay sau khi nhận token, RS nhận `active: false` dù AS vừa phát hành thành công.

Giải pháp kiến trúc có thể gồm bảo đảm **read-after-write consistency**, định tuyến introspection về dữ liệu có thẩm quyền hoặc chỉ trả token sau khi trạng thái cần thiết có thể được truy vấn. Không sửa lỗi bằng cách cho RS chấp nhận mọi token "mới tạo" mà không introspect.

## 8. Phân biệt lỗi HTTP và chiến lược thử lại

Client không nên retry tất cả lỗi giống nhau. **Grant không hợp lệ** thường đòi giao dịch mới; **lỗi phụ thuộc tạm thời** có thể retry có giới hạn, nhưng retry một grant sử dụng một lần có rủi ro.

| Phản hồi hoặc tình huống | Có tự retry cùng yêu cầu không? | Hành động thường phù hợp |
|---|---|---|
| HTTP 400 + `invalid_request` | **Không**, cho tới khi sửa request. | Sửa form encoding, tham số và trạng thái Client. |
| HTTP 401/400 + `invalid_client` | **Không** với cùng credential sai. | Sửa xác thực Client phía backend; kiểm tra rotation secret. |
| HTTP 400 + `invalid_grant` | **Không** với code/refresh token đó. | Bắt đầu grant mới; nếu refresh rotation, xem xét xử lý replay. |
| HTTP 400 + `unauthorized_client` hoặc `unsupported_grant_type` | **Không**. | Sửa quyền Client hoặc loại grant. |
| HTTP 400 + `invalid_scope` | **Không** cho tới khi sửa scope. | Yêu cầu scope được phép; không dùng chuỗi scope tùy ý. |
| HTTP 429 + `Retry-After` nếu được cung cấp | Có thể, **theo giới hạn và tính chất grant**. | Tôn trọng backoff; không flood endpoint, cân nhắc việc grant có thể đã bị tiêu thụ hay chưa. |
| HTTP 5xx trước commit được xác định rõ | Có thể với giới hạn, theo hợp đồng AS. | Backoff, jitter, circuit breaker; tránh retry quá tải. |
| Timeout hoặc mất kết nối, không biết có commit không | **Không retry mù quáng** với code/refresh token một lần. | Giữ trạng thái "không xác định", phục hồi theo cơ chế AS hỗ trợ hoặc thực hiện grant mới. |
| HTTP 200 nhưng JSON không hợp lệ/thiếu token | Không coi là thành công. | Xử lý lỗi giao thức, không tự chế token hoặc log response nhạy cảm. |

**HTTP 5xx không chứng minh giao dịch chưa commit**: request có thể đã được xử lý nhưng phản hồi bị lỗi. Cần phân tích khả năng thử lại dựa trên loại grant, pha phát hành và hợp đồng AS, không chỉ số đầu của mã HTTP.

### Mã giả Client xử lý token endpoint

```text
function request_access_token(grant, client_context):
    response = send_token_request_over_https(grant, client_context)

    if response.timeout_or_connection_lost:
        record_uncertain_outcome_without_secrets()
        if grant.is_one_time_or_rotating:
            return REQUIRE_SAFE_RECOVERY_OR_NEW_GRANT
        return RETRY_ONLY_IF_AS_POLICY_PERMITS

    if response.http_status == 200:
        if not valid_token_response(response.json):
            return PROTOCOL_ERROR
        securely_store_token_response(response.json)
        return SUCCESS

    if is_oauth_error_response(response):
        switch response.json.error:
            case "invalid_grant":
                invalidate_local_grant_state()
                return START_NEW_AUTHORIZATION_IF_APPROPRIATE
            case "invalid_client":
            case "unauthorized_client":
            case "unsupported_grant_type":
            case "invalid_request":
            case "invalid_scope":
                return CONFIGURATION_OR_REQUEST_ERROR
            default:
                return HANDLE_DOCUMENTED_AS_EXTENSION_OR_ERROR

    if response.http_status in [429, 500, 502, 503, 504]:
        return LIMITED_RETRY_ONLY_IF_GRANT_SEMANTICS_ALLOW

    return FAILURE_WITHOUT_TOKEN
```

Mã giả này chỉ minh họa **phân loại quyết định**. Trong thực tế, timeout có thể xảy ra sau commit ngay cả với Client Credentials; chiến lược retry và chống cấp token dư thừa còn phụ thuộc chính sách AS, thời hạn token, rate limit và cơ chế idempotency được hỗ trợ.

## 9. Quy trình xử lý lỗi tại Authorization Server

Một token endpoint an toàn nên áp dụng **thứ tự kiểm tra rõ ràng**:

1. **Bảo vệ kết nối và đọc request có giới hạn:** HTTPS, giới hạn body/time, `Content-Type` phù hợp và form decoding an toàn.
2. **Kiểm định cấu trúc request:** grant type, tham số bắt buộc, tham số lặp, định dạng và phương thức xác thực Client.
3. **Xác thực/phân quyền Client:** Client hợp lệ, grant được phép, quyền truy cập tài nguyên/scope trong giới hạn chính sách.
4. **Kiểm grant cụ thể:** authorization code/PKCE/redirect; refresh token/rotation; hoặc điều kiện của Client Credentials.
5. **Xác định quyền được cấp:** scope thực tế, audience, thời hạn, ràng buộc Client/chủ thể.
6. **Phát hành nhất quán:** sinh token khó đoán, lưu metadata/trạng thái, consume grant khi cần và commit trước khi công bố.
7. **Trả phản hồi đúng hợp đồng:** success có token hợp lệ; lỗi OAuth hoặc lỗi hạ tầng có trạng thái phù hợp, không tiết lộ credential.
8. **Giám sát và giới hạn lạm dụng:** đo tỷ lệ lỗi/latency, áp dụng rate limit, correlation ID và cảnh báo cho sự cố thực.

Không dùng lỗi của Client để hợp thức hóa cấp token **bỏ qua một bước kiểm tra**. Chẳng hạn AS không truy vấn được policy store thì không thể coi mọi scope là hợp lệ, cũng không được cấp token không hạn dùng vì hệ thống cấu hình TTL tạm lỗi.

### Lỗi phát hành và chính sách OAuth không nên bị trộn lẫn

Một Client có thể yêu cầu `orders:read orders:write` nhưng AS chỉ cấp `orders:read` nếu chính sách và loại grant cho phép giảm scope. Việc **cấp scope hẹp hơn** có thể là phản hồi thành công hợp lệ; không nhất thiết phải trả `invalid_scope` trong mọi trường hợp xin quyền rộng.

Ngược lại, một AS từ chối toàn bộ yêu cầu vì Client không được phép xin scope đó có thể trả `invalid_scope`. Client cần dựa vào **scope thực sự trả về và chính sách AS**, không lấy scope đã gửi làm quyền đã được cấp.

## 10. Giữ bí mật và chống lộ thông tin qua lỗi

Lỗi phát hành là một điểm dễ làm lộ thông tin vì nhà phát triển thường muốn thêm dữ liệu để chẩn đoán. Cần phân biệt **thông tin máy có thể xử lý** với **bí mật tuyệt đối không được công bố**.

### Không ghi hoặc trả các credential

Tránh ghi vào response, log, tracing, analytics hoặc thông báo hỗ trợ:

- Mật khẩu, client secret, private key, assertion xác thực Client.
- Authorization code, `code_verifier`, access token và refresh token.
- Cookie phiên, mã OTP và dữ liệu xác thực thứ hai.
- Nội dung thông tin cá nhân/metadata token không cần thiết cho việc chẩn đoán.

Ví dụ khi token endpoint trả `invalid_grant`, `error_description` nên mang thông tin tổng quát; không công khai rằng code thuộc `employee-123`, hết hạn chính xác lúc nào hoặc có bị phát hiện dùng lại do nghi vấn chiếm đoạt không.

### Bảo vệ thông tin xác thực Client

Confidential Client gửi credential theo phương thức đã đăng ký và AS phải chống đoán credential. Public Client không thể giữ `client_secret` trong JavaScript/mobile package. Dù Client không xác thực bằng secret, AS vẫn phải kiểm đúng các ràng buộc grant như PKCE, redirect URI và client ID khi có liên quan.

### Log có cấu trúc và correlation ID

AS có thể ghi:

```json
{
  "event": "oauth.token_issue_failed",
  "grant_type": "authorization_code",
  "error_code": "invalid_grant",
  "client_reference": "orders-web",
  "request_id": "req_demo_7a2d",
  "latency_ms": 34,
  "outcome": "rejected"
}
```

Đây là **ví dụ schema log đã rút gọn**, không phải khuyến nghị ghi tràn lan `client_id` hay `sub` nếu không cần. Phân quyền truy cập log, giới hạn thời gian lưu và tránh trường `token` hoặc `Authorization`. Để điều tra bảo mật chuyên sâu, sử dụng định danh nội bộ ít nhạy cảm hoặc HMAC có kiểm soát thay vì token thô.

## 11. Kiểm thử các tình huống lỗi quan trọng

Một tập kiểm thử có ý nghĩa phải kiểm cả **hành vi HTTP/OAuth** và **trạng thái AS**, đặc biệt khi token là opaque:

| Kịch bản kiểm thử | Kết quả cần đạt |
|---|---|
| Thiếu `grant_type`. | Trả `invalid_request`; không sinh token. |
| Confidential Client gửi sai secret. | Trả `invalid_client` và HTTP/`WWW-Authenticate` phù hợp; không phát token. |
| Client không được phép dùng `client_credentials`. | `unauthorized_client`; không tự hạ cấp kiểm tra Client. |
| Code hết hạn, code đã dùng, PKCE sai hoặc redirect mismatch. | `invalid_grant`; không cấp token; không thể redeem cùng code hai lần. |
| Hai request đổi **cùng code đồng thời**. | Tối đa một giao dịch thành công theo chính sách; không phát hai token hợp lệ từ cùng code. |
| Scope không được phép. | Từ chối `invalid_scope` hoặc cấp scope hẹp theo chính sách rõ ràng, không vượt quyền. |
| Refresh token cũ bị dùng lại sau rotation. | Phát hiện và xử lý theo chính sách replay; không cấp token bằng refresh token đã vô hiệu. |
| Token Store lỗi đúng lúc commit. | Không trả token chưa có trạng thái xác minh được; lỗi vận hành được giám sát. |
| Mất kết nối **sau commit**. | Không làm grant một lần được dùng lại; Client xử lý kết quả không xác định an toàn. |
| Client gọi API ngay sau nhận opaque token. | Introspection nhất quán, RS nhìn thấy `active: true` nếu token đáp ứng chính sách. |
| API dùng token sai audience hoặc thiếu scope. | RS từ chối dù token có thể `active: true`. |
| AS không sẵn sàng khi RS introspect. | RS không cấp quyền dựa vào timeout; xử lý theo chính sách fail closed/cache còn hạn. |

### Ví dụ phân tích sự cố

**Tình huống:** Client nhận HTTP 200 và opaque token, nhưng `orders-api` luôn trả 401 vì introspection nhận `active: false`.

Điều tra theo thứ tự:

1. Xác định Client đang gửi **đúng token vừa cấp** tới API đúng audience; không cắt, mã hóa hoặc sửa chuỗi token.
2. Kiểm tra AS đã **commit token metadata** trước khi trả HTTP 200 hay chưa.
3. Kiểm tra RS có gọi đúng introspection endpoint/tenant/issuer và đã xác thực đúng hay không.
4. Kiểm tra sự chậm đồng bộ giữa vùng ghi token và vùng đọc introspection; đo thời điểm phát hành và thời điểm truy vấn.
5. Kiểm tra token có bị thu hồi ngay, TTL sai hoặc policy AS đánh giá `active=false` không.
6. Kiểm tra cache âm ở RS có giữ kết quả `active: false` trước thời điểm dữ liệu đã sẵn sàng không.

Không nên giải quyết bằng cách **bỏ kiểm tra `active` ở RS**. Giải pháp đúng là sửa tính nhất quán khi cấp token, cấu hình introspection hoặc ràng buộc token.

## 12. Ghi nhớ

- **Lỗi phát hành token xảy ra ở Authorization Server**; không đồng nghĩa với lỗi khi Resource Server xác minh token.
- Token endpoint có **sáu mã lỗi nền tảng của RFC 6749**: `invalid_request`, `invalid_client`, `invalid_grant`, `unauthorized_client`, `unsupported_grant_type` và `invalid_scope`.
- **Authorization Code + PKCE** phải bảo vệ code một lần; **refresh rotation** phải bảo vệ refresh token cũ khỏi tái sử dụng. Không retry mù quáng khi không chắc token đã được cấp hay chưa.
- Với **opaque token**, phải **commit trạng thái và metadata trước khi trả token** và bảo đảm RS có thể introspect token vừa phát hành.
- **Timeout/5xx không chứng minh grant chưa được tiêu thụ**; cách khôi phục phụ thuộc grant và hợp đồng AS.
- **Scope, audience, thời hạn, thu hồi và caching** là những ràng buộc xuyên suốt từ phát hành đến lúc RS quyết định truy cập. `active: true` vẫn chưa đủ nếu quyền không khớp.
- Không để phản hồi lỗi hoặc log làm lộ code, token, verifier, mật khẩu hay bí mật Client. Kiểm thử lỗi mạng và race condition là phần bắt buộc của một thiết kế token an toàn.

### Tài liệu tiêu chuẩn

- [RFC 6749 — OAuth 2.0 Authorization Framework (mục 5.2, token endpoint error)](https://www.rfc-editor.org/rfc/rfc6749#section-5.2)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
