# Server giữ trạng thái token

Trong chương **Tổng quan opaque token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này giải thích ý nghĩa của việc *server giữ trạng thái token* trong OAuth 2.0. Trọng tâm là cách Authorization Server quản lý opaque access token, cách Resource Server hỏi trạng thái qua introspection, và tác động của scope, audience, thời hạn, thu hồi, caching và sự cố hạ tầng đến quyết định truy cập.

## 1. “Server giữ trạng thái token” là gì?

**Opaque access token** là chuỗi mà bên nhận không thể tự đọc để biết chủ thể, quyền hạn hay thời điểm hết hiệu lực. Ví dụ, client có thể nhận một access token dạng chuỗi ngẫu nhiên:

```text
access_token = "aW5...chuoi_ngau_nhien...pQ"
```

Chuỗi này đóng vai trò như **khóa tham chiếu** đến thông tin do hệ thống cấp token quản lý. Thông thường:

- **Authorization Server (AS)** cấp token, lưu hoặc quản lý thông tin liên quan và quyết định token còn hiệu lực hay không.
- **Resource Server (RS)** bảo vệ API, nhận bearer token từ client, hỏi AS qua **token introspection** và kiểm tra quyền phù hợp với tài nguyên.
- **Kho trạng thái dùng chung** (cơ sở dữ liệu hoặc hệ thống lưu trữ phân tán) giữ bản ghi token để mọi phiên bản AS có thể xử lý cùng một token.

Nói “server giữ trạng thái” nghĩa là **tình trạng hiệu lực và ngữ cảnh cấp quyền nằm ở phía hệ thống tin cậy**, thay vì được Resource Server suy ra bằng cách giải mã một chuỗi tự chứa như JWT. Trạng thái thường nằm trong kho dữ liệu chung, **không có nghĩa** token phải nằm trong RAM của một tiến trình, hay mỗi request luôn phải truy vấn trực tiếp một bảng cơ sở dữ liệu.

> **Phân biệt quan trọng:** Opaque mô tả việc token không có định dạng claim mà Resource Server có thể tự diễn giải. Lưu bản ghi token rồi tra cứu là cách triển khai rất phổ biến, nhưng không phải quy tắc bắt buộc về hình thức lưu trữ. Authorization Server có thể dùng cơ chế nội bộ khác để xác định tính hợp lệ. Bài này phân tích kiến trúc opaque token có trạng thái phía server.

### Vì sao cần trạng thái?

Giả sử người dùng đã nhận access token có quyền đọc đơn hàng, nhưng quản trị viên vừa khóa tài khoản hoặc thu hồi quyền truy cập. Nếu AS quản lý trạng thái token, nó có thể đánh dấu token hoặc phiên cấp quyền là vô hiệu. Lần introspection tiếp theo sẽ phản ánh thay đổi đó.

Điều này cho phép AS kiểm soát tập trung nhưng cũng khiến thời gian phản hồi và tính sẵn sàng của việc xác thực phụ thuộc vào dịch vụ introspection và kho trạng thái. Nếu RS cache kết quả, tác dụng thu hồi còn phụ thuộc vào chính sách cache.

## 2. Server lưu những gì?

Một bản ghi opaque access token có thể gồm:

| Thuộc tính | Ý nghĩa | Vai trò khi xác minh |
| --- | --- | --- |
| `token_mac` hoặc token fingerprint | Giá trị tra cứu một chiều từ token gốc | Tìm bản ghi mà không lưu trực tiếp bearer token |
| `subject_id` (`sub`) | Người dùng hoặc chủ thể được cấp quyền | Liên hệ token với chủ thể |
| `client_id` | OAuth client nhận token | Xác định ứng dụng đã được cấp |
| `audience` (`aud`) | API/tài nguyên mà token dành cho | Ngăn dùng token ở API khác |
| `scopes` (`scope`) | Những phạm vi quyền đã cấp | Cơ sở cho kiểm tra quyền của endpoint |
| `issued_at` (`iat`), `not_before` (`nbf`) nếu có | Thời điểm cấp và thời điểm bắt đầu dùng | Kiểm tra cửa sổ hiệu lực |
| `expires_at` (`exp`) | Thời điểm hết hạn | Chặn token quá hạn |
| `revoked_at` hoặc trạng thái tương đương | Dấu hiệu đã thu hồi | Vô hiệu hóa token trước khi hết hạn |
| `grant_id`, trạng thái chủ thể/phiên cấp quyền | Liên kết với ủy quyền gốc | Cho phép vô hiệu một nhóm token theo chính sách |

Đây là **mô hình dữ liệu minh họa**, không phải các cột bắt buộc của OAuth 2.0. Hệ thống thực tế có thể tách subject, grant, audience hoặc revocation thành các bảng và dịch vụ riêng.

Khi token là bearer credential, **ai cầm được chuỗi token có thể dùng nó** nếu không có cơ chế ràng buộc người gửi bổ sung. Vì vậy, không nên ghi raw token vào log, metrics, URL hoặc bản ghi cơ sở dữ liệu chỉ để phục vụ tra cứu. Một cách triển khai là tạo token ngẫu nhiên bằng CSPRNG (chẳng hạn 32 byte ngẫu nhiên), trả giá trị gốc **chỉ cho client**, và lưu `HMAC-SHA-256(secret_phía_server, raw_token)` làm khóa tra cứu. Khóa HMAC phải được bảo vệ, đồng bộ trên các instance cần tra cứu và có phương án luân chuyển khóa.

Ví dụ một lược đồ PostgreSQL rút gọn:

```sql
CREATE TABLE oauth_access_tokens (
    token_mac   BYTEA PRIMARY KEY,
    subject_id  TEXT NOT NULL,
    client_id   TEXT NOT NULL,
    audiences   TEXT[] NOT NULL,
    scopes      TEXT[] NOT NULL,
    issued_at   TIMESTAMPTZ NOT NULL,
    not_before  TIMESTAMPTZ,
    expires_at  TIMESTAMPTZ NOT NULL,
    revoked_at  TIMESTAMPTZ,
    grant_id    TEXT
);

CREATE INDEX oauth_access_tokens_expires_at_idx
    ON oauth_access_tokens (expires_at);
```

Token có thể được xóa khỏi kho khi đã hết hạn và qua khoảng lưu giữ phục vụ vận hành/audit. Nếu lưu trạng thái trong nhiều vùng hoặc dùng replica, phải tính đến **độ trễ đồng bộ trạng thái thu hồi**.

## 3. Luồng từ cấp token đến truy cập API

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Kho trạng thái token
    participant RS as Resource Server

    C->>AS: Xin access token qua OAuth grant
    AS->>AS: Xác thực và kiểm tra yêu cầu cấp quyền
    AS->>AS: Sinh opaque token ngẫu nhiên
    AS->>DB: Lưu fingerprint, chủ thể, scope, audience, hạn dùng
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: GET /orders (Authorization: Bearer ...)
    RS->>AS: POST /introspect (token, xác thực RS)
    AS->>DB: Tra cứu và kiểm tra hiệu lực
    DB-->>AS: Bản ghi/trạng thái
    AS-->>RS: active=true + metadata hoặc active=false
    RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    RS-->>C: Trả tài nguyên hoặc từ chối
```

Ví dụ phản hồi cấp token theo OAuth 2.0:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`expires_in: 900` nghĩa là access token được cấp thời gian sống 15 phút. Đây chỉ là giá trị minh họa; thời hạn thực tế phải theo mức độ rủi ro và chính sách của hệ thống.

Client sử dụng token để gọi API:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opaque-random-value
```

RS không thể tin vào một chuỗi token chỉ vì nó có mặt trong header. RS cần biết token có hợp lệ **ở thời điểm kiểm tra** và có dành cho đúng API, đúng hành động hay không.

## 4. Token introspection: RS hỏi AS điều gì?

Theo **RFC 7662**, RS có thể gửi token đến introspection endpoint của AS. Endpoint này phải được bảo vệ, thông thường RS phải xác thực bằng thông tin client/service riêng và kết nối phải dùng TLS.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-random-value&token_type_hint=access_token
```

`token_type_hint` là gợi ý tùy chọn; AS vẫn phải tự xác định loại và hiệu lực token. Thông tin xác thực của RS trong ví dụ chỉ là placeholder, không phải bí mật thật.

Nếu token hợp lệ và AS cho phép RS nhận các metadata đó, phản hồi có thể là:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
```

Các trường ngoài `active` phụ thuộc chính sách AS. `iat` và `exp` dùng số giây Unix time; những con số trên chỉ minh họa cấu trúc.

Nếu token không tồn tại, hết hạn, đã bị thu hồi hoặc không còn hiệu lực theo chính sách, AS trả kết quả:

```json
{
  "active": false
}
```

Với **RS đã được phép introspect**, `active: false` thường được trả cùng HTTP `200 OK`: việc gọi endpoint thành công, còn token **không hợp lệ**. Trái lại, RS không xác thực được với introspection endpoint có thể nhận `401 Unauthorized` hoặc lỗi phù hợp. **Không được diễn giải lỗi mạng/5xx thành `active: true`**.

Về mặt logic, AS có thể đánh giá:

```text
active =
    ban_ghi_ton_tai
    AND chua_bi_thu_hoi
    AND now >= not_before (neu co)
    AND now < expires_at
    AND grant/chu_the_van_duoc_phep (theo chinh sach)
```

AS cũng có thể giới hạn metadata hoặc trả `active: false` nếu RS hỏi về token không dành cho nó, tùy cấu hình. RS vẫn cần kiểm tra đầu ra được nhận theo hợp đồng tích hợp đã thiết kế.

### Ai đưa ra quyết định cuối cùng?

**AS xác nhận hiệu lực và metadata của token; RS quyết định có cho phép truy cập tài nguyên cụ thể hay không.** Kết quả `active: true` không có nghĩa là mọi endpoint đều được phép truy cập.

Với endpoint `GET /v1/orders/123`, RS còn phải kiểm tra:

1. Introspection response đến từ AS tin cậy và tương ứng token vừa nhận.
2. `aud` chứa định danh của `orders-api`.
3. `scope` chứa `orders:read`.
4. Người dùng có quyền đọc **đơn hàng số 123** theo chính sách nghiệp vụ (ví dụ: đơn hàng thuộc tài khoản của họ).

Bước 4 là **object-level authorization**. Có scope đọc đơn hàng không đồng nghĩa có quyền đọc tất cả đơn hàng của người khác.

## 5. Vòng đời trạng thái token

Một mô hình đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Active: Cấp token thành công
    Active --> Revoked: Thu hồi trước hạn
    Active --> Expired: Đạt expires_at
    Active --> Inactive: Grant/chủ thể không còn hợp lệ
    Revoked --> [*]
    Expired --> [*]
    Inactive --> [*]
```

- **Cấp:** AS xác thực OAuth grant, xác định chủ thể, scope và audience, sinh token đủ ngẫu nhiên, lưu trạng thái rồi trả token.
- **Dùng:** RS introspect hoặc sử dụng kết quả introspection được cache hợp lệ; sau đó áp dụng chính sách API.
- **Hết hạn:** Token hết hiệu lực khi đồng hồ đạt `expires_at`, kể cả khi bản ghi chưa được dọn khỏi cơ sở dữ liệu.
- **Thu hồi:** AS đánh dấu vô hiệu hoặc cập nhật trạng thái của grant theo chính sách. Một lần introspection mới sẽ nhận `active: false`.
- **Dọn dữ liệu:** Bản ghi cũ có thể được xóa hoặc chuyển sang lưu trữ audit; thao tác dọn dữ liệu không phải cơ chế chính để xác định hết hạn.

Không nên tái kích hoạt một access token đã thu hồi. Nếu được phép, client phải xin một access token mới theo OAuth flow hợp lệ.

**Thu hồi refresh token và thu hồi access token là hai hành động có thể có ảnh hưởng khác nhau.** Tùy chính sách AS, thu hồi refresh token có thể ngăn cấp token mới, trong khi access token đã cấp vẫn tồn tại đến khi hết hạn hoặc được thu hồi riêng. Muốn “đăng xuất ở mọi thiết bị” phải định nghĩa rõ việc vô hiệu hóa grant, refresh token, access token và thời gian propagation.

## 6. Scope, audience và thời hạn là các điều kiện độc lập

Giả sử có hai API:

| API | Audience mong đợi | Scope ví dụ |
| --- | --- | --- |
| Orders API | `orders-api` | `orders:read`, `orders:write` |
| Billing API | `billing-api` | `invoices:read` |

Nếu một token có `active: true`, `aud = ["orders-api"]` và `scope = "orders:read"`:

- `GET /orders` có thể được phép sau khi kiểm tra chính sách tài nguyên.
- `POST /orders` phải bị từ chối nếu yêu cầu `orders:write`.
- `GET /invoices` tại Billing API phải bị từ chối vì **sai audience**, dù token vẫn đang `active`.

Audience hạn chế việc chuyển token từ API này sang API khác; scope hạn chế loại thao tác; thời hạn hạn chế khoảng thời gian sử dụng. Chúng **không thay thế nhau**. Khi AS cấp token, nên cấp đúng audience và scope tối thiểu cần thiết. RS kiểm tra chính xác các giá trị được AS xác nhận, không tin vào scope/audience do client tự gửi trong request API.

Phản hồi API thường phân biệt:

| Tình huống | Cách xử lý điển hình |
| --- | --- |
| Không có token, token sai hoặc `active: false` | `401 Unauthorized`; có thể kèm `WWW-Authenticate: Bearer error="invalid_token"` |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden`; có thể kèm `error="insufficient_scope"` |
| Token hợp lệ nhưng audience không phù hợp | Từ chối; thường `403 Forbidden` theo chính sách API |
| AS introspection không truy cập được | Không tự cho phép; thường trả `503 Service Unavailable` hoặc lỗi tạm thời phù hợp |

Mã phản hồi cụ thể cần nhất quán với contract và threat model của API. Đừng cung cấp cho client chi tiết nội bộ về token khác hoặc kho trạng thái.

## 7. Thu hồi tức thời đến đâu? Vai trò của caching

Nếu **mọi request đều introspect trực tiếp vào trạng thái mới nhất**, RS có thể nhận biết việc thu hồi rất nhanh. Tuy nhiên, hệ thống thường cache kết quả introspection để giảm độ trễ và tải. Khi đó cần chấp nhận một **cửa sổ trạng thái cũ**.

Ví dụ:

- Access token có thời hạn 15 phút.
- RS cache kết quả `active: true` tối đa 15 giây.
- Quản trị viên thu hồi token ngay sau khi RS vừa cache kết quả thành công.

Trong tình huống này, RS có thể tiếp tục chấp nhận token trong phần thời gian cache còn hiệu lực, **dù bản ghi tại AS đã bị thu hồi**. Với TTL 15 giây, phần trễ do cache tại RS có thể gần 15 giây, chưa kể độ trễ mạng, đồng bộ dữ liệu và các tầng cache khác. Vì vậy không nên hứa “thu hồi tức thời tuyệt đối” nếu hệ thống có cache.

### Chính sách cache nên như thế nào?

1. Cache **theo token và ngữ cảnh xác minh**: issuer, RS hoặc audience liên quan, cùng phiên bản chính sách nếu cần. Không chia sẻ vô điều kiện kết quả của một RS cho RS khác.
2. Đặt TTL cho phản hồi `active: true` bằng **giá trị nhỏ nhất** giữa TTL cấu hình và thời gian hiệu lực còn lại từ `exp`. Không dùng cache sau khi token hết hạn.
3. Có thể cache ngắn kết quả `active: false` để tránh tăng tải khi có nhiều request với token sai, nhưng phải cân nhắc độ trễ đồng bộ sau khi cấp token và thay đổi chính sách.
4. **Không cache lỗi timeout/5xx như kết quả token hợp lệ.** Phân biệt “AS đã xác nhận token không hoạt động” với “không thể kiểm tra”.
5. Nếu cần thu hồi nhanh, dùng sự kiện invalidation hoặc cache tập trung có khả năng xóa bản ghi tương ứng; vẫn phải thiết kế cho tình huống sự kiện đến chậm/mất.
6. Không đưa bearer token thô vào cache key, log hay metric. Cache cũng phải được giới hạn truy cập, giới hạn dung lượng và TTL.

Ví dụ ở mức dung lượng: với **2.000 request API/giây** và cache hit rate **90%**, tải introspection trung bình xấp xỉ **200 lần/giây**, thay vì 2.000. Đây là phép tính ước lượng (chưa tính request đồng thời trùng token, thời điểm cache hết hạn hàng loạt và retry); hit rate thực phải được đo.

TTL dài cải thiện hiệu năng nhưng kéo dài khả năng sử dụng token vừa thu hồi. Endpoint có rủi ro cao (ví dụ thao tác tiền hoặc quản trị quyền) có thể cần TTL ngắn hơn, introspect lại hoặc bổ sung chính sách xác minh trực tiếp.

## 8. Kho trạng thái và tính sẵn sàng của hệ thống

Server giữ trạng thái đồng nghĩa việc kiểm tra token trở thành một phần của **đường đi quan trọng** khi API xử lý request. Một triển khai an toàn cần trả lời:

- **Kho lưu trữ là gì?** Cơ sở dữ liệu bền vững hoặc key-value store có TTL; AS nhiều instance phải nhìn thấy trạng thái nhất quán đủ để xác minh và thu hồi.
- **Khi một instance AS hỏng thì sao?** Load balancer định tuyến đến instance khác; tránh lưu token chỉ trong bộ nhớ riêng của một instance.
- **Khi replica chậm đồng bộ thì sao?** Có thể thấy trạng thái “chưa thu hồi” trong khoảng ngắn; cân nhắc đọc từ nguồn có tính nhất quán mạnh hơn cho quyết định nhạy cảm.
- **Khi introspection chậm/hỏng thì sao?** Dùng timeout, giới hạn kết nối, retry có kiểm soát, circuit breaker và giám sát. Tránh retry vô hạn khiến AS sập dây chuyền.
- **Khi hệ thống phục hồi thì sao?** Quan sát độ trễ đồng bộ, cache hit/miss, tỷ lệ `active: false`, lỗi introspection, chi phí tra cứu và độ trễ API.

Mặc định an toàn của API là **fail closed**: nếu không xác minh được token và không có kết quả cache còn hiệu lực theo chính sách, không cấp quyền truy cập. Có thể trả lỗi tạm thời để client thử lại. Việc cố tình chấp nhận cache đã quá hạn trong sự cố chỉ nên xảy ra nếu tổ chức đã thiết kế một chính sách ngoại lệ rõ ràng, với rủi ro và giới hạn được chấp thuận; không dùng làm hành vi mặc định.

Cũng cần phân biệt **cache được phép dùng** với **fallback do mất kết nối**. Một kết quả introspection đang trong TTL là quyết định được hệ thống cho phép dùng lại; một kết quả đã hết TTL không còn đủ căn cứ để xác minh.

## 9. Checklist thiết kế và các lỗi thường gặp

| Vấn đề | Thiết kế cần có |
| --- | --- |
| Token dễ đoán | Sinh bằng bộ tạo số ngẫu nhiên mật mã, đủ entropy (ví dụ 256 bit) |
| Rò rỉ token qua lưu trữ/log | Tra cứu bằng fingerprint/HMAC; che raw token khỏi log, trace, URL và metric |
| Lộ introspection endpoint | Bắt buộc TLS, xác thực và phân quyền RS; giới hạn metadata theo RS |
| Token dùng nhầm API | Ràng buộc audience và kiểm tra tại RS |
| Quyền bị cấp quá rộng | Scope tối thiểu và kiểm tra quyền trên tài nguyên cụ thể |
| Thu hồi không có hiệu lực ngay | TTL ngắn theo rủi ro, invalidation và đo độ trễ thu hồi |
| Nhiều instance dùng trạng thái riêng | Kho trạng thái dùng chung; chiến lược nhất quán và HA |
| Sự cố AS biến thành “đăng nhập thành công” | Phân biệt outage với `active: false`; fail closed khi không xác minh được |
| Bị đánh cắp bearer token | TLS, bảo vệ ở client; cân nhắc sender-constrained token như mTLS/DPoP khi phù hợp |
| Luân chuyển khóa fingerprint không có kế hoạch | Quản lý phiên bản khóa hoặc lộ trình tái tạo chỉ mục mà không làm mất khả năng tra cứu token còn hạn |

Một anti-pattern phổ biến là RS lấy token opaque, thử “decode” nó như JWT rồi tin vào trường `scope`. Opaque token không có cam kết về cấu trúc có thể tự giải mã. Mọi metadata dùng để cấp quyền phải đến từ cơ chế xác minh đã được AS và RS thống nhất.

Một anti-pattern khác là chỉ kiểm tra `active: true` rồi bỏ qua audience và quyền trên tài nguyên. Khi đó, token hợp lệ cho một mục đích có thể bị dùng vượt phạm vi.

## 10. So sánh trạng thái opaque token và JWT

| Khía cạnh | Opaque access token có introspection | JWT access token được xác minh cục bộ |
| --- | --- | --- |
| Resource Server hiểu nội dung token? | Không; cần dịch vụ tin cậy trả metadata | Có thể đọc claims và xác minh chữ ký theo cấu hình |
| Nguồn thông tin hiệu lực chủ yếu | AS và trạng thái hiện hành; có thể có cache | Chữ ký, issuer, audience, thời hạn và các claim cục bộ |
| Thu hồi trước hạn | AS dễ đánh dấu trạng thái, nhưng cache có thể làm chậm hiệu lực | Thường cần danh sách thu hồi, tra cứu bổ sung hoặc thời hạn ngắn |
| Phụ thuộc mạng lúc xử lý request | Có nếu chưa có kết quả introspection cache hợp lệ | Không bắt buộc nếu RS có đủ khóa/cấu hình xác minh |
| Cập nhật chính sách/quyền | Có thể phản ánh ở lần introspection mới, tùy cách AS tính `active` | Claim đã ký không tự thay đổi; cần token mới hoặc kiểm tra bổ sung |
| Vận hành | Cần endpoint, kho trạng thái, HA, TTL và quan sát độ trễ | Cần quản lý khóa ký, luân chuyển khóa, xác minh claim và chính sách thu hồi |

JWT **không mặc nhiên “không có trạng thái” ở toàn hệ thống**: một hệ thống JWT vẫn có thể giữ trạng thái phiên, grant hoặc danh sách thu hồi. Điểm khác biệt thực dụng là Resource Server thường tự kiểm chứng một JWT access token mà không phải introspect mỗi lần, trong khi opaque access token dựa vào hợp đồng tra cứu/xác minh với AS.

## 11. Tình huống tổng hợp: thu hồi quyền đọc đơn hàng

Xét hệ thống có ứng dụng web `orders-web`, API `orders-api` và Authorization Server:

1. AS cấp opaque access token cho người dùng `user-123`, audience `orders-api`, scope `orders:read`, hết hạn sau 15 phút.
2. Client gọi `GET /v1/orders/123`. RS introspect, nhận `active: true`, kiểm tra audience, scope và quyền sở hữu đơn hàng rồi trả dữ liệu.
3. RS cache phản hồi introspection trong 10 giây. Sau 2 giây, quản trị viên thu hồi grant của người dùng; AS cập nhật trạng thái.
4. Một request mới đến sau 3 giây vẫn **có thể** dùng kết quả cache còn hạn. Nếu hệ thống có invalidation đáng tin cậy, cache có thể bị xóa sớm.
5. Sau khi cache hết hạn, RS introspect lại. AS nhận ra grant đã thu hồi và trả `active: false`; RS trả `401`.
6. Nếu ở bước 5 introspection bị timeout, RS không suy luận rằng token vẫn hợp lệ; trả lỗi tạm thời theo chính sách vận hành.

Ví dụ cho thấy có **ba loại quyết định tách biệt**: AS quản lý hiệu lực của token, RS kiểm tra quyền đối với API và đối tượng cụ thể, còn chính sách cache quyết định mức độ cập nhật của thông tin hiệu lực mà RS đang sử dụng.

### Ghi nhớ

**Server giữ trạng thái opaque token** giúp kiểm soát tập trung việc cấp, hết hạn và thu hồi access token. Thiết kế hoàn chỉnh cần đồng thời bảo đảm: token khó đoán, trạng thái dùng chung và an toàn, introspection được bảo vệ, RS kiểm tra scope/audience/quyền nghiệp vụ, cache có giới hạn rõ ràng và xác minh thất bại theo cách an toàn khi AS hoặc kho trạng thái gặp sự cố.

### Tài liệu chuẩn để đọc thêm

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint và phản hồi introspection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): quy trình thu hồi token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi bearer token và phản hồi lỗi.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): xác định tài nguyên đích khi cấp quyền.
