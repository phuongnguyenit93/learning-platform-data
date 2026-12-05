# Tạo token

**Chương:** Vòng đời token  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **tạo access token** là bước Authorization Server (AS) phát hành một bằng chứng truy cập sau khi xác minh yêu cầu cấp quyền hợp lệ. Nếu access token có dạng **opaque**, chuỗi token mà client nhận được không tự tiết lộ danh tính, phạm vi quyền hay ngày hết hạn; những thông tin đó được AS quản lý và cung cấp cho Resource Server (RS) qua cơ chế đáng tin cậy như **token introspection**.

Một token ngẫu nhiên dài chỉ là *định danh bí mật*. Để trở thành access token có ý nghĩa và an toàn, AS còn phải ràng buộc nó với **client, chủ thể, quyền được cấp, tài nguyên đích, thời hạn và trạng thái thu hồi**. Bài này đi từ yêu cầu cấp token tới bản ghi token hoàn chỉnh, cách gửi token cho client, và cách bảo đảm RS có thể xác minh token trong toàn bộ vòng đời.

## 1. Tạo token bắt đầu từ quyết định cấp quyền

Giả sử ứng dụng `orders-web` muốn gọi API `orders-api` thay mặt nhân viên. Người dùng đăng nhập thành công chưa đủ để ứng dụng được phép đọc tất cả đơn hàng; AS còn phải xác định yêu cầu có phù hợp với client, người dùng, phạm vi ủy quyền và API đích hay không.

Một luồng phát hành thông thường gồm:

1. **Tiếp nhận grant hợp lệ.** Ví dụ client đổi authorization code đã kiểm tra PKCE, hoặc một dịch vụ dùng `client_credentials` khi không có người dùng trực tiếp.
2. **Xác thực client theo loại client.** Confidential client sử dụng phương thức xác thực đã đăng ký. Public client không được coi một `client_secret` nhúng trong ứng dụng là bí mật đáng tin cậy.
3. **Đánh giá chính sách cấp quyền.** Xác định danh tính/ngữ cảnh, scope thực tế được cấp, tài nguyên đích, thời hạn và điều kiện bảo vệ.
4. **Sinh giá trị opaque không thể đoán.** Dùng bộ sinh số ngẫu nhiên mật mã (CSPRNG) với entropy đủ lớn.
5. **Lưu trạng thái phía AS.** Tạo bản ghi liên kết giá trị token với metadata, thời hạn, tình trạng hoạt động và thông tin thu hồi.
6. **Trả token qua kênh bảo vệ.** Chỉ phản hồi thành công khi AS đã bảo đảm trạng thái cần thiết được lưu hoặc có thể kiểm tra nhất quán.
7. **RS kiểm tra khi sử dụng.** RS nhận bearer token từ client, introspect token nếu kiến trúc yêu cầu, rồi áp dụng kiểm tra quyền của API.

Việc phát hành token chỉ có thể bắt đầu sau khi AS có **căn cứ cấp quyền hợp lệ**. Endpoint tự tạo token từ một `user_id` hay `client_id` do bất kỳ bên gọi nào khai báo sẽ tạo lỗ hổng nghiêm trọng nếu không có bước xác thực và phê duyệt tương ứng.

### Ai có trách nhiệm tạo token?

| Thành phần | Được làm gì? | Không được nhầm với |
|---|---|---|
| **Authorization Server** | Đánh giá grant/chính sách, sinh và phát hành token, quản lý trạng thái và introspection. | Một API bất kỳ tự nhận quyền cấp token chỉ vì đã biết `sub`. |
| **OAuth Client** | Yêu cầu token đúng luồng được phép và bảo quản token nhận được. | Tự tạo một chuỗi rồi tuyên bố AS đã cấp quyền. |
| **Resource Server** | Kiểm tra token và quyền trước khi trả tài nguyên. | Cấp access token cho client thay AS. |
| **Resource Owner** | Xác thực và phê duyệt quyền khi luồng yêu cầu. | Trực tiếp viết claims hoặc chọn TTL không giới hạn. |

## 2. Opaque token được tạo ra từ những thành phần nào?

Opaque token thường gồm **hai phần ở hai nơi khác nhau**:

- **Giá trị token giao cho client**: chuỗi bí mật, có entropy cao, không thể đoán từ các token trước và không tự chứa claims cần cho RS. Ví dụ hình thức: `opa_x7Q2...`.
- **Trạng thái và metadata do AS quản lý**: bản ghi mô tả token được cấp cho ai, để gọi API nào, quyền nào, thời hạn nào và hiện còn hoạt động hay không.

Một mô hình dữ liệu minh họa:

| Trường phía AS | Vai trò |
|---|---|
| `token_digest` | Dấu băm/HMAC dùng tra cứu token; tránh lưu token thô nếu không cần thiết. |
| `client_id` | Client nhận token, ví dụ `orders-web`. |
| `subject_id` | Người dùng hoặc chủ thể liên quan, nếu grant có chủ thể như vậy. |
| `grant_id` | Liên kết tới lần cấp quyền hoặc phiên ủy quyền để hỗ trợ thu hồi theo nhóm. |
| `scopes` | Các scope *thực sự được phê duyệt*, ví dụ `orders:read`. |
| `audiences` | Tài nguyên được phép nhận token, ví dụ `orders-api`. |
| `issued_at` và `expires_at` | Thời điểm phát hành và hết hạn. |
| `status` hoặc `revoked_at` | Trạng thái hoạt động/đã thu hồi. |
| `token_type` | Ví dụ `Bearer`, hoặc thông tin ràng buộc người gửi khi có triển khai phù hợp. |

Đây là **mô hình thiết kế**, không phải cấu trúc cơ sở dữ liệu bắt buộc của OAuth 2.0. AS có thể triển khai bằng SQL, kho key-value, bộ nhớ phân tán hoặc dịch vụ trạng thái riêng. Dù cách lưu nào, RS cần một cơ chế có thẩm quyền để biết token có còn hợp lệ.

**Lưu ý:** `subject_id` có thể không hiện diện ở các grant không có người dùng, như một số trường hợp `client_credentials`. Không nên gán giả một danh tính người dùng cho token của dịch vụ.

## 3. Sinh chuỗi opaque token đủ khó đoán

### 3.1. Dùng entropy từ nguồn ngẫu nhiên mật mã

Kẻ tấn công không cần biết nội dung token; chỉ cần *đoán trúng token đang hoạt động* là có thể dùng nó nếu token thuộc loại bearer. Vì vậy, không tạo token bằng:

- ID tăng dần, email, `user_id`, timestamp hoặc tổ hợp các giá trị có thể đoán.
- Hàm ngẫu nhiên thông thường dành cho mô phỏng hoặc giao diện người dùng.
- Chuỗi cố định, hash chỉ từ thông tin người dùng, hoặc dữ liệu có entropy thấp rồi mã hóa Base64.

Hãy dùng **CSPRNG** của hệ điều hành hoặc thư viện mật mã đáng tin cậy. Một thiết kế thường dùng **32 byte ngẫu nhiên (256 bit)** rồi mã hóa Base64URL thành khoảng **43 ký tự không padding**. Đây là ví dụ thiết kế có biên an toàn lớn, không phải quy định mọi opaque token đều buộc phải có đúng 256 bit.

```text
random_bytes = CSPRNG(32 bytes)         # 256 bit ngẫu nhiên
token_value  = BASE64URL_NO_PADDING(random_bytes)

# Client nhận token_value. Bản ghi phía server lưu dấu băm/định danh tra cứu.
```

**Mã hóa không tạo entropy**: biến một chuỗi dự đoán được thành Base64URL chỉ làm nó trông khó đọc hơn, không làm nó an toàn hơn. Prefix như `opa_` có thể giúp phân loại token trong vận hành, nhưng **không phải bí mật** và không thay thế phần ngẫu nhiên.

### 3.2. Đảm bảo token là duy nhất

Với 256 bit ngẫu nhiên, khả năng trùng tình cờ trong quy mô thực tế rất nhỏ. Tuy nhiên, kho dữ liệu vẫn nên có **ràng buộc duy nhất** cho dấu tra cứu token. Nếu xảy ra va chạm, AS sinh lại giá trị mới theo giới hạn hợp lý, thay vì ghi đè bản ghi token cũ.

Không tái sử dụng cùng một token để đại diện hai lần cấp quyền với scope hoặc audience khác nhau. Việc dùng lại giá trị làm mơ hồ trạng thái, thu hồi và nhật ký kiểm toán.

### 3.3. Chỉ giữ bí mật thô ở những nơi thực sự cần

Một cách lưu trữ là giữ `HMAC_SHA256(k, token_value)` làm khóa tra cứu. Khi nhận token để introspect, AS tính HMAC trên chuỗi nhận được rồi tìm bản ghi tương ứng. **AS không cần lưu token thô** nếu toàn bộ hoạt động xác minh có thể dùng dấu tra cứu đó.

```text
token_value  = secure_random_token()
lookup_key   = HMAC_SHA256(server_lookup_key, token_value)

persist(lookup_key, metadata, expires_at, status = "active")
return_to_client(token_value)           # Chỉ gửi giá trị thô qua kênh bảo vệ
```

Khóa HMAC phải được quản lý như khóa bí mật, giới hạn quyền truy cập và có kế hoạch xoay khóa. Việc xoay khóa tra cứu cần giữ khả năng tìm các token còn hạn theo chính sách (ví dụ hỗ trợ phiên bản khóa trong thời gian chuyển tiếp). Băm SHA-256 trực tiếp cũng có thể đủ cho **token thực sự ngẫu nhiên và entropy cao**, nhưng HMAC giúp giảm khả năng đối chiếu dấu tra cứu nếu chỉ kho bản ghi bị lộ.

Không ghi `token_value` vào log, APM, trace, exception, analytics hoặc URL. Nếu cần theo dõi kỹ thuật, dùng ID bản ghi nội bộ không bí mật hoặc dấu định danh đã hạn chế truy cập.

## 4. Gắn quyền và ràng buộc khi phát hành

Độ khó đoán của chuỗi token chỉ bảo vệ khả năng **giả mạo bằng cách đoán**. Quyền của token phụ thuộc vào metadata và chính sách được AS phê duyệt.

### 4.1. Scope: Client yêu cầu, AS quyết định cấp

Giả sử client yêu cầu `orders:read orders:write`. Nếu người dùng và client chỉ được phép đọc, AS phải cấp tối đa `orders:read` hoặc từ chối yêu cầu theo chính sách. **Không chép nguyên scope yêu cầu vào bản ghi token** mà chưa xác minh.

Một quy tắc khái niệm:

```text
granted_scopes =
    requested_scopes
    ∩ allowed_scopes_for_client
    ∩ allowed_scopes_for_subject_or_grant
    ∩ policy_scopes_for_resource
```

Tùy chính sách AS, giao của các tập scope có thể là điều kiện cần nhưng chưa đủ; ví dụ AS còn phải kiểm vai trò, trạng thái tài khoản, loại client, cấp độ xác thực hoặc quy tắc đa thuê bao. Nếu grant không có người dùng, AS áp dụng chính sách của danh tính dịch vụ tương ứng.

**Scope khác quyền trên bản ghi:** `orders:read` cho phép thực hiện thao tác thuộc loại đọc, nhưng không tự cho phép người dùng đọc đơn hàng của phòng ban khác. RS vẫn phải kiểm tra quyền nghiệp vụ.

### 4.2. Audience: Token dành cho đúng tài nguyên

Token cho `orders-api` không nên được dùng để gọi `payments-api`, kể cả hai API cùng tin vào một AS. AS cần xác định **resource/audience được cấp** dựa trên grant, đăng ký client và chính sách. RS phải đối chiếu audience với chính mình.

Trong OAuth 2.0, cách yêu cầu tài nguyên đích phụ thuộc AS và profile đang dùng. **RFC 8707 Resource Indicators** định nghĩa tham số `resource` để Client nêu tài nguyên mong muốn, chẳng hạn `https://orders.example.test`. Không nên mặc định mọi AS đều hiểu tham số tự đặt tên `audience`.

Nếu introspection trả `aud`, RS phải kiểm tra giá trị đó chứa audience cho phép. Nếu hợp đồng bảo mật yêu cầu audience mà kết quả thiếu trường này, RS cần từ chối theo chính sách thay vì đoán rằng token được cấp cho mình.

### 4.3. Thời hạn: Cân bằng tiện dụng và phạm vi thiệt hại

AS gắn `issued_at` và `expires_at` theo **đồng hồ server** và chính sách đã định. Thời hạn không nên do Client tự chọn tùy ý, cũng không nên được lưu ở định dạng giờ địa phương mơ hồ.

```text
issued_at  = current_server_time_utc()
ttl        = policy_ttl(client, scopes, audience, risk_context)
expires_at = issued_at + ttl

assert ttl > 0
assert ttl <= configured_max_ttl
```

Ví dụ AS chọn access token sống **10 phút** cho API cần kiểm soát chặt; đây là con số minh họa, không phải TTL mặc định của OAuth 2.0. Quyền nhạy cảm hơn có thể cần TTL ngắn hơn, cơ chế thu hồi nhanh hơn và xác minh online thường xuyên hơn.

Định dạng phản hồi `expires_in` là **số giây hiệu lực**; introspection có thể trả `exp` là thời điểm Unix epoch. Đừng nhầm chúng với nhau. Khoảng sai lệch đồng hồ giữa các dịch vụ cần được xử lý có giới hạn; nó không cho phép gia hạn token tùy tiện.

### 4.4. Có cấp refresh token hay không?

Access token và refresh token là **hai loại credential khác mục đích**. AS có thể cấp refresh token theo loại client, loại grant, rủi ro và chính sách, nhưng không bắt buộc. Nếu cấp, refresh token cần được sinh và lưu/quản lý với mức bảo vệ tương xứng, được ràng buộc với client/grant, có chính sách hết hạn, xoay vòng hoặc ràng buộc người gửi khi phù hợp.

**Refresh token chỉ dùng với AS**, không được gửi tới Resource Server trong header `Authorization`. Các hệ thống cần giảm rủi ro tái sử dụng refresh token phải có cơ chế phát hiện replay, ví dụ refresh token rotation và thu hồi token family khi phát hiện dùng lại theo chính sách.

## 5. Luồng phát hành opaque access token từ đầu đến cuối

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant RS as Resource Server
    C->>AS: POST /token với grant hợp lệ
    AS->>AS: Xác thực client và grant
    AS->>AS: Đánh giá scope, audience, TTL
    AS->>AS: Sinh opaque token bằng CSPRNG
    AS->>AS: Tính dấu tra cứu của token
    AS->>DB: Lưu trạng thái + metadata + hạn sử dụng
    DB-->>AS: Lưu thành công
    AS-->>C: access_token, token_type, expires_in, scope
    C->>RS: Authorization: Bearer <opaque token>
    RS->>AS: POST /introspect + xác thực RS
    AS->>DB: Tra cứu dấu token, trạng thái, hết hạn
    DB-->>AS: Bản ghi và metadata
    AS-->>RS: active + các trường được phép trả về
    RS->>RS: Kiểm audience, scope, thời hạn, nghiệp vụ
    RS-->>C: Trả tài nguyên nếu được phép
```

### Ví dụ yêu cầu và phản hồi token endpoint

Client backend đã có authorization code hợp lệ, được ràng buộc PKCE. Client gửi token request qua HTTPS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xacthuc-client-gialap>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_EXAMPLE
```

AS phải xác minh code chưa được dùng, chưa hết hạn, thuộc đúng client, đúng redirect URI, kiểm tra PKCE, client authentication nếu bắt buộc, và các điều kiện cấp quyền khác. **Các giá trị ví dụ là placeholder**, không thể dùng làm mã cấp quyền hay verifier thực.

Sau khi tạo và lưu thành công opaque token, AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_EXAMPLE_RANDOM_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Trường `access_token` là chuỗi bí mật cần bảo vệ, `token_type` mô tả cách sử dụng, `expires_in` tính bằng giây và `scope` thể hiện phạm vi quyền đã cấp khi cần trả. Token response có thể chứa thêm các trường theo grant/profile AS; không được suy luận rằng `refresh_token` luôn tồn tại.

Ví dụ bản ghi *phía AS* (chỉ minh họa cấu trúc, dấu tra cứu không phải kết quả HMAC thật):

```json
{
  "token_digest": "DIGEST_EXAMPLE_NOT_REAL",
  "client_id": "orders-web",
  "subject_id": "user-123",
  "grant_id": "grant-456",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:10:00Z",
  "status": "active"
}
```

Đây là metadata **nội bộ**, không phải một JSON nhúng trong opaque token. Trong sản phẩm thực tế, AS có thể mã hóa/lưu schema theo cách khác miễn đáp ứng bất biến bảo mật và kiểm tra hiệu lực.

### Sau khi tạo: RS nhìn thấy gì?

Client gửi bearer token tới `orders-api`:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE_RANDOM_VALUE
```

RS gọi introspection endpoint được AS công bố và bảo vệ bằng cách xác thực RS thích hợp:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xacthuc-resource-server-gialap>
Content-Type: application/x-www-form-urlencoded

token=opa_EXAMPLE_RANDOM_VALUE&token_type_hint=access_token
```

AS chỉ trả metadata phù hợp với quyền truy cập introspection của RS, ví dụ:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1796436600
}
```

Lúc này RS phải tự kiểm tra `active`, `aud`, `scope`, thời hạn và quyền nghiệp vụ trước khi cấp truy cập. Một token `active: true` **chưa đủ** để tự động cho phép truy cập mọi API. Khi AS không tìm được token, token đã hết hạn hoặc bị thu hồi, phản hồi introspection thường là `{"active":false}`. Nếu AS gặp lỗi mạng, timeout hay lỗi xác thực của RS, đó là **lỗi truy vấn**, không phải `active: true`.

## 6. Thiết kế tính nhất quán ngay tại thời điểm phát hành

Một sai lầm dễ xảy ra là **trả token trước khi bản ghi trạng thái được lưu thành công**. Client có chuỗi token nhưng RS vừa gọi introspection đã nhận `active: false` vì AS không tìm được bản ghi.

Luồng phát hành phải xác định rõ điểm commit:

1. Kiểm tra grant và chính sách.
2. Sinh giá trị token duy nhất và chuẩn bị metadata.
3. Ghi bản ghi ở kho có khả năng kiểm tra hiệu lực, xử lý xung đột duy nhất và trạng thái grant.
4. Xác nhận thao tác ghi thành công theo mức nhất quán đã thiết kế.
5. Chỉ sau đó trả token cho Client.

Nếu phát hành từ authorization code, việc **đánh dấu code đã dùng** phải được phối hợp nguyên tử với quy trình đổi token để tránh hai yêu cầu đồng thời cùng dùng một code. Một giao dịch hoặc cơ chế đồng bộ phù hợp cần ngăn double redemption; không nên chỉ dựa vào kiểm tra `used == false` rồi cập nhật sau.

Nếu ghi token thất bại, AS trả lỗi phù hợp mà **không tiết lộ token thô**. Nếu client bị timeout sau khi AS đã lưu thành công, client có thể không nhận được token; cơ chế thử lại phải dựa trên đặc tính grant/idempotency được AS hỗ trợ. Không giả định gửi lại cùng authorization code sẽ được cấp thêm token; code vốn chỉ dùng một lần.

### Nhiều cụm AS và độ trễ sao chép

Trong hệ thống phân tán, token vừa được phát hành ở nút A nhưng introspection ở nút B có thể chưa thấy bản ghi nếu cơ sở dữ liệu sao chép bất đồng bộ. Đây là lỗi **read-after-write consistency**.

Các hướng xử lý gồm đọc từ kho có cam kết nhất quán phù hợp, định tuyến tra cứu về vùng có trạng thái mới nhất hoặc chờ commit/replication cần thiết trước khi công bố token hợp lệ. Không chữa lỗi bằng cách coi một token chưa tìm thấy là đang hoạt động.

Thử nghiệm phát hành token cần bao gồm tình huống **gọi API ngay sau khi nhận token** để phát hiện lỗi nhất quán phân tán.

## 7. Thiết kế thu hồi, cache và chịu lỗi ngay từ khi tạo token

Tạo token an toàn đòi hỏi quyết định từ sớm cách token sẽ *ngừng* hợp lệ.

### Thu hồi và hết hạn

AS cần có cơ chế cập nhật `revoked_at`/`status` hoặc trạng thái grant, cùng quy trình dọn dữ liệu hết hạn theo chính sách lưu giữ. **Xóa bản ghi vật lý không phải cách duy nhất để thu hồi**; điều quan trọng là introspection không còn trả `active: true` khi token đã hết hạn hoặc bị thu hồi.

RFC 7009 mô tả endpoint thu hồi token. Mô hình cấp và thu hồi cụ thể phụ thuộc AS; có hệ thống thu hồi một token, toàn bộ grant, hoặc nhóm token liên quan khi có sự cố.

### Cache introspection và thời gian phản ứng

Nếu RS cache kết quả `active: true` trong 30 giây, việc AS vừa thu hồi token có thể chưa tác động đến RS cho tới khi cache hết hạn hoặc nhận tín hiệu vô hiệu hóa. Vì vậy, việc chọn `ttl` của token và **TTL của cache introspection** là hai quyết định riêng:

```text
cache_ttl <= min(
    introspection_cache_policy_ttl,
    token_expires_at - current_time
)
```

Với API nhạy cảm, có thể dùng TTL rất ngắn, introspection mỗi request hoặc phát sự kiện vô hiệu hóa cache. Mỗi cách có đánh đổi giữa độ trễ thu hồi, tải AS và khả năng chịu lỗi. Không được cache `active: true` vượt hạn token.

### AS hoặc kho token không sẵn sàng

Khi introspection timeout, RS không có bằng chứng mới để cho phép truy cập. Chính sách mặc định phù hợp với bảo mật là **fail closed**: không biến lỗi mạng thành `active: true`. Có thể sử dụng kết quả đã cache **còn hợp lệ theo TTL, thời hạn và chính sách** nếu hệ thống chủ ý hỗ trợ, nhưng không kéo dài cache vô hạn chỉ để tránh lỗi tạm thời.

AS cần timeout, giới hạn truy vấn, khả năng mở rộng, giám sát tỷ lệ lỗi, retry có giới hạn và cơ chế bảo vệ kho trạng thái. Việc token được tạo bằng CSPRNG tốt không giúp ích nếu introspection thường xuyên lỗi hoặc trả trạng thái không nhất quán.

## 8. So sánh bước tạo opaque token và JWT access token

| Tiêu chí | Opaque access token | JWT access token tự chứa |
|---|---|---|
| Giá trị giao cho Client | Thường là chuỗi ngẫu nhiên không có claims đọc được. | Token có header/payload/ chữ ký; payload JWT ký số thường đọc được. |
| Nơi có metadata quyền | Trong bản ghi hoặc trạng thái có thẩm quyền tại AS. | Các claims đã ký trong JWT, có thể kèm dữ liệu trạng thái khác nếu kiến trúc yêu cầu. |
| Bước tạo chính | CSPRNG, lưu dấu tra cứu và metadata, thiết lập trạng thái. | Tạo claims, xác định thuật toán/khóa được cho phép, ký token, đặt `iss`, `aud`, `exp`, v.v. |
| RS xác minh | Thường gọi introspection hoặc kiểm tra kho trạng thái được ủy quyền. | Thường kiểm chữ ký và claims tại chỗ bằng khóa công khai/JWKS thích hợp. |
| Thu hồi sớm | AS đổi trạng thái; RS thấy khi nhận thông tin đủ mới. | Kiểm chữ ký cục bộ không tự biết token bị thu hồi; cần cơ chế bổ sung hoặc sống ngắn. |
| Phụ thuộc vận hành | Kho token và introspection phải chịu được lưu lượng và lỗi. | Quản lý khóa/ký, xoay khóa và phát khóa xác minh; thường ít truy vấn AS hơn. |

**Định dạng token không quyết định luồng OAuth.** Cùng Authorization Code hoặc Client Credentials grant có thể dẫn tới opaque access token hoặc JWT, tùy thiết kế AS. JWT tự chứa cũng có thể được introspect trong một hệ thống có quản lý trạng thái, và opaque token không nhất thiết luôn dùng HTTP introspection nếu RS có cơ chế tra cứu có thẩm quyền khác.

## 9. Những sai lầm phổ biến khi tạo token

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Sinh token từ timestamp/ID hoặc bộ random yếu. | Kẻ tấn công suy đoán token hợp lệ. | Sử dụng CSPRNG với entropy đủ lớn. |
| Chỉ mã hóa Base64 một chuỗi có quy luật. | Token nhìn khó đọc nhưng vẫn đoán được. | Sinh bí mật ngẫu nhiên trước khi mã hóa. |
| Sao chép scope do Client yêu cầu mà không kiểm tra. | Token được cấp quá quyền. | Tính scope được cấp theo client, grant, chủ thể và chính sách. |
| Không gắn audience hoặc RS không kiểm audience. | Token bị dùng chéo giữa các API. | Xác định tài nguyên đích khi cấp và kiểm tra tại RS. |
| Để Client tự quyết định `expires_at`. | Token sống quá lâu, khó thu hồi và kiểm soát. | TTL do chính sách AS quyết định. |
| Lưu hoặc log token bearer ở dạng thô. | Lộ dữ liệu là lộ quyền truy cập. | Giảm nơi lưu bí mật, dùng HMAC/băm để tra cứu, loại token khỏi log. |
| Trả token trước khi lưu trạng thái thành công. | Client nhận token nhưng RS không thể xác minh. | Commit bản ghi và grant state trước khi phản hồi thành công. |
| Bỏ qua tính nguyên tử khi đổi authorization code. | Một code có thể bị đổi nhiều lần trong điều kiện race. | Bảo đảm code one-time bằng giao dịch/cơ chế đồng bộ. |
| Không tính đến cache khi thu hồi token. | Token bị thu hồi vẫn được RS chấp nhận tạm thời. | Giới hạn TTL cache, có chính sách invalidation và đo độ trễ thu hồi. |
| Coi AS timeout là token hợp lệ. | Bỏ qua lớp xác thực khi sự cố. | Fail closed hoặc dùng cache còn hạn theo chính sách kiểm soát. |

## 10. Checklist và câu hỏi tự kiểm tra

Khi thiết kế một chức năng phát hành opaque access token, có thể rà soát:

1. Grant và Client có được xác thực, phê duyệt trước khi phát hành không?
2. Token có được sinh bằng CSPRNG, đủ entropy, không tái sử dụng và không bị ghi log không?
3. AS có xác định scope, audience, subject/client, TTL bằng chính sách không?
4. Dấu tra cứu, metadata, trạng thái và thay đổi grant có được ghi một cách nhất quán trước khi trả token không?
5. RS có kiểm được `active`, audience, scope, hạn sử dụng và quyền nghiệp vụ không?
6. Thu hồi, cache introspection, lỗi mạng và sự cố kho token đã có hành vi rõ ràng chưa?

**Tình huống 1:** Một kỹ sư tạo chuỗi `base64(user_id + timestamp)` dài 60 ký tự. Token có an toàn không? **Không.** Độ dài và Base64 không làm các đầu vào đoán được trở thành bí mật. Cần CSPRNG.

**Tình huống 2:** AS cấp token có `scope=orders:read`, `aud=orders-api`. RS `payments-api` nhận token này và thấy introspection trả `active: true`. Có được chấp nhận không? **Không.** Token không dành cho `payments-api`.

**Tình huống 3:** AS sinh token, trả HTTP 200, sau đó mới ghi DB. Client ngay lập tức gọi API nhưng introspection trả `active: false`. Lỗi nằm ở đâu? **Trình tự commit khi tạo token** không bảo đảm trạng thái đọc được trước khi token được công bố.

**Tình huống 4:** AS thu hồi token ngay lập tức nhưng RS cache `active: true` trong 45 giây. Có thể bảo đảm RS từ chối mọi request ngay sau khi thu hồi không? **Không**, trừ khi có cơ chế vô hiệu hóa cache bảo đảm hoặc RS kiểm tra trạng thái mới đúng lúc.

## 11. Ghi nhớ

- **Tạo opaque token = sinh bí mật khó đoán + quyết định quyền + lưu trạng thái có thẩm quyền + phát hành an toàn**.
- Authorization Server quyết định token đại diện cho client/chủ thể nào, **scope**, **audience**, thời hạn và cơ chế thu hồi. Token thô không tự trình bày các thông tin này.
- Token dạng bearer cần được bảo vệ vì ai sở hữu token hợp lệ có thể dùng nó; với yêu cầu bảo vệ replay cao, cân nhắc token ràng buộc người gửi như mTLS/DPoP bên cạnh chính sách token.
- Tính nhất quán khi ghi trạng thái **trước** khi phát hành và khả năng introspection ngay sau đó là một phần của tính đúng đắn.
- Từ lúc tạo token đã cần thiết kế trọn vòng đời: **sử dụng → xác minh → hết hạn/thu hồi → dọn trạng thái**.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
