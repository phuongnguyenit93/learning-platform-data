# Expiration time: thời điểm hết hạn trong metadata của opaque token

> **Chương:** Token metadata  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cách **Authorization Server (AS)** tính, lưu và công bố **thời điểm hết hạn** của **opaque access token**, cách **Resource Server (RS)** sử dụng metadata đó để giới hạn quyền truy cập, và cách phối hợp expiration với **scope, audience, introspection, caching, thu hồi, gia hạn token và xử lý sự cố**.

## 1. Expiration time là gì?

**Expiration time** là mốc thời gian mà tại đó một credential không còn được chấp nhận theo chính sách về tuổi thọ. Đối với opaque access token trong OAuth 2.0, đây là thuộc tính do **Authorization Server** quản lý trong trạng thái token, không phải thông tin có thể đọc từ chuỗi token.

Ví dụ AS cấp token lúc **09:00 UTC** với thời gian sống **15 phút**:

~~~text
issued_at   = 2030-01-01T09:00:00Z
expires_at  = 2030-01-01T09:15:00Z
lifetime    = 900 seconds

09:00:00       09:07:00       09:14:59       09:15:00
   |---------------|--------------|---------------|
   Được cấp        Có thể dùng     Còn trước hạn    Đã hết hạn
                   nếu đủ quyền                     tại exp
~~~

Nếu không có sự kiện vô hiệu hóa sớm, token **có thể** được chấp nhận trước mốc hết hạn. Nhưng **chưa hết hạn không đồng nghĩa được phép truy cập**: RS vẫn phải xác minh **active**, đúng **audience**, đủ **scope**, đúng **credential class**, quyền trên tài nguyên và ràng buộc người gửi nếu có.

Ở thời điểm **now >= expiration time**, token đã hết hạn theo chính sách thời gian chặt. AS không nên công nhận nó đang hoạt động; RS không nên cấp quyền dựa trên cache cũ.

### 1.1. Vì sao expiration nằm trong Token metadata?

Một **opaque reference token** thường là chuỗi khó đoán:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer K5m8X2vB7qP1sT6nR4cY9dL3hF0aW8zQ
~~~

RS **không thể suy expiration từ số ký tự hay nội dung của chuỗi**. AS phải quản lý expiration trong kho trạng thái đáng tin cậy rồi cung cấp kết quả qua **token introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) hoặc nguồn trạng thái được ủy quyền tương đương.

Thiết kế expiration có ba giai đoạn:

1. **Phát hành:** AS chọn TTL và ghi mốc hết hạn của token.
2. **Sử dụng:** RS kiểm tra token chưa hết hạn bằng metadata tin cậy.
3. **Vận hành:** cache, node AS/RS, thu hồi và các thành phần trung gian cùng tuân thủ hạn sử dụng.

**Expiration time là một phần của hợp đồng bảo mật**, không chỉ là số giây dùng để đếm ngược trên giao diện.

## 2. Phân biệt mốc tuyệt đối và thời gian tương đối

| Thuật ngữ | Bản chất | Đơn vị thường gặp | Thành phần sử dụng |
|---|---|---|---|
| **issued_at** | Thời điểm phát hành tuyệt đối | UTC hoặc epoch seconds | AS, audit |
| **expires_at / expiration_time** | Thời điểm token hết hạn tuyệt đối | UTC hoặc epoch seconds | AS, kho trạng thái |
| **expires_in** | Khoảng thời gian sống tương đối | Giây | OAuth Client |
| **exp** | Mốc hết hạn trong introspection/JWT | Unix epoch seconds | RS |
| **iat** | Mốc phát hành trong metadata | Epoch seconds | AS/RS nếu cần |
| **nbf** | Mốc chưa được sử dụng trước thời điểm này | Epoch seconds | AS/RS nếu được cung cấp |
| **active** | Kết luận trạng thái token trong ngữ cảnh | Boolean | RS |
| **positive cache TTL** | Tuổi thọ metadata cache active=true | Giây | RS/cache |
| **refresh threshold** | Mốc Client chủ động xin token mới | Khoảng thời gian | OAuth Client |
| **session timeout** | Thời hạn phiên đăng nhập | Theo sản phẩm | AS/Client |

**Expiration là mốc tuyệt đối; TTL/lifetime là khoảng thời gian.** Không dùng lẫn hai loại.

Ví dụ:

~~~text
AS issued_at  = 1893488400  (2030-01-01 09:00:00 UTC)
AS expires_at = 1893489300  (2030-01-01 09:15:00 UTC)
Client thấy: expires_in = 900
RS thấy:     exp = 1893489300 (nếu AS công bố qua introspection)
~~~

### 2.1. expires_in ở token endpoint

Theo [RFC 6749, mục 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1), phản hồi cấp token có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "H6k9L2pR4xD8wZ3sV1nQ",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**expires_in = 900** thông báo thời gian sống khoảng 900 giây khi cấp. Client dùng thông tin này để chủ động xin token mới trước hạn; nó **không đảm bảo** token còn active đủ 900 giây nếu bị thu hồi sớm.

### 2.2. exp trong introspection

Theo [RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2), **exp là thuộc tính tùy chọn**, được biểu diễn bằng số nguyên giây tính từ 00:00:00 UTC ngày 01/01/1970:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Trong introspection response, **active là trường bắt buộc**; **exp, scope, aud, iat** có thể vắng mặt tùy AS và hợp đồng RS–AS. RS có thể dùng exp để chặn cache kéo dài token qua hạn, nhưng **không xem exp là bằng chứng độc lập rằng token hợp lệ**.

### 2.3. Expiration khác revocation

- **Expiration:** credential hết hiệu lực do đạt mốc thời gian.
- **Revocation:** credential bị vô hiệu hóa sớm vì bảo mật, rút quyền, Client bị khóa hoặc sự kiện khác theo chính sách.
- **Grant/session termination:** có thể làm token inactive nếu AS được thiết kế như vậy; không mặc định đăng xuất UI thu hồi mọi access token.

Một token còn 10 phút tới exp vẫn có thể inactive do bị thu hồi. Ngược lại, token quá hạn **không cần chờ một sự kiện revoke** mới bị từ chối.

## 3. Ai quyết định expiration time?

**Authorization Server** lựa chọn TTL theo chính sách phát hành và trạng thái cấp quyền. Client không thể tự đưa thời gian mong muốn rồi buộc AS cấp theo giá trị đó.

| Yếu tố | Câu hỏi thiết kế | Tác động |
|---|---|---|
| **Độ nhạy cảm** | Token bị lộ có thể gây hậu quả gì? | Tài nguyên nhạy cảm thường cần hạn ngắn hơn |
| **Scope** | Token có quyền đọc hay ghi/thanh toán? | Quyền rộng tăng mức rủi ro |
| **Audience** | Token được dùng ở một RS hay nhiều RS? | Audience rộng mở rộng phạm vi lạm dụng |
| **Client type** | Public Client hay confidential Client? | Khả năng bảo vệ credential khác nhau |
| **Grant** | Authorization code, client_credentials, refresh? | Điều kiện cấp và xin lại khác nhau |
| **Sender constraint** | Bearer, mTLS, DPoP? | Ràng buộc khóa có thể giảm replay |
| **Mục tiêu thu hồi** | Phải ngừng truy cập sau revoke bao lâu? | Liên quan cache RS và invalidation |
| **SLO/AS capacity** | Client xin token mới được bao thường xuyên? | TTL quá ngắn tăng tải token endpoint |
| **Thời hạn grant** | Grant/ủy quyền còn hợp lệ trong bao lâu? | Có thể giới hạn TTL theo policy |
| **Risk context** | Thiết bị, trạng thái đăng nhập, hành vi rủi ro? | Có thể giảm TTL hoặc yêu cầu bổ sung |

Không có TTL chung bắt buộc cho mọi opaque token. Ví dụ **5 phút cho thao tác thanh toán**, **15 phút cho đọc đơn hàng** có thể hợp lý trong một hệ thống, nhưng đây là **chính sách nội bộ cần kiểm thử và đo lường**, không phải con số OAuth quy định.

### 3.1. Công thức tính hạn theo policy

~~~text
issued_at = trusted_current_time

ttl = min(
    client_max_ttl,
    resource_max_ttl,
    grant_remaining_lifetime_if_applicable,
    risk_policy_max_ttl
)

expires_at = issued_at + ttl
~~~

Đây là **mô hình khái niệm**. Không phải grant nào cũng gắn phiên người dùng: ví dụ **client_credentials** dùng danh tính của Client/service. Mọi ràng buộc áp dụng phải được xác định cụ thể, không tự suy từ tên grant.

### 3.2. Token ngắn hạn có luôn tốt hơn?

TTL ngắn giới hạn thời gian kẻ cầm bearer token bị lộ có thể sử dụng, nhưng có thể làm tăng:

- Request xin access token hoặc refresh token.
- Tần suất gọi AS và lỗi khi AS mất kết nối.
- Race condition của refresh token rotation.
- Lỗi request dài, hàng đợi hoặc kết nối lâu.
- Khả năng Client đồng loạt refresh sau deploy/outage.

TTL dài giảm tần suất cấp lại nhưng tăng cửa sổ lạm dụng nếu credential bị đánh cắp. Vì vậy cần **cân bằng TTL với scope, audience, bảo vệ token, thu hồi và cache introspection** thay vì tối ưu một đại lượng riêng lẻ.

### 3.3. Có nên gia hạn mỗi khi token được dùng?

Với opaque access token có expiration cố định:

~~~text
09:00  Token cấp, exp=09:15
09:10  Client gọi API thành công
09:14  Client gọi API thành công
09:15  Token vẫn hết hạn
~~~

**Một lần truy cập thành công không tự gia hạn expiration.** Nếu sản phẩm có cơ chế sliding expiration, nó cần hợp đồng riêng với AS/RS về cập nhật trạng thái, kiểm tra cache và giới hạn thời hạn tổng. Không ngầm triển khai sliding TTL cho token đã công bố expires_in cố định.

## 4. Expiration được lưu ở đâu?

Một AS dùng opaque reference token có thể quản lý bản ghi:

~~~yaml
token_record:
  lookup_key: "<protected-token-lookup-value>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  revoked_at: null
  grant_reference: "<grant-id>"
  policy_version: "orders-v3"
~~~

Đây là **schema minh họa**, không phải chuẩn lưu trữ OAuth. Cách lưu có thể là database, key-value store hoặc một cơ chế trạng thái riêng. Yêu cầu chính:

1. **AS quyết định expiration**, dữ liệu không bị Client tùy ý sửa.
2. **Mốc thời gian gắn đúng token**, Client, issuer, audience, scope, grant.
3. **Trạng thái truy vấn nhất quán** giữa node cấp token và node phục vụ introspection.
4. **Đơn vị và timezone nhất quán**, tránh local time không rõ offset.
5. **Bảo vệ raw bearer token** trong kho và log; cân nhắc khóa tra cứu HMAC/băm phù hợp.
6. **Dọn dẹp dữ liệu** không thay thế kiểm tra expiration khi xác minh.

### 4.1. Lookup digest có thể khác độ dài token

~~~text
32 byte CSPRNG
     │
     ▼
Opaque access token (Base64url)
     │
     └─ HMAC(server_secret, raw_token)
                    │
                    ▼
                 lookup_key ──> token metadata
                                  ├─ scope
                                  ├─ audience
                                  ├─ expires_at
                                  └─ status
~~~

AS không nhất thiết cần lưu nguyên token trong cơ sở dữ liệu. Nếu dùng HMAC, cần bảo vệ và quản lý vòng đời khóa; khóa tra cứu phải có unique index/chống va chạm. **Expiration vẫn là metadata của token**, không phải kết quả tự đọc từ chuỗi opaque.

### 4.2. Database TTL khác token lifetime

Một số database hỗ trợ TTL index hoặc job tự xóa bản ghi. Việc job xóa chậm **không gia hạn quyền token**:

~~~text
09:15:00  Token hết hạn theo expires_at.
09:15:10  Database vẫn còn bản ghi do job chưa chạy.
09:15:10  Introspection vẫn phải coi token inactive.
09:16:00  Job xóa bản ghi để dọn dẹp dữ liệu.
~~~

Ngược lại, xóa record **trước hạn** do cấu hình sai có thể khiến token hợp lệ bị coi không tồn tại. Thời gian retention/audit và **thời hạn hiệu lực** nên được thiết kế riêng.

## 5. Luồng expiration từ phát hành đến Resource API

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token State Store
    participant R as Resource Server
    participant K as Introspection Cache

    C->>A: Token request + grant
    A->>A: Xác thực Client/grant, kiểm tra scope/audience
    A->>A: Chọn issued_at, TTL, expires_at
    A->>S: Lưu reference + expiration + trạng thái
    S-->>A: Commit thành công
    A-->>C: access_token + token_type + expires_in
    C->>R: API request + Bearer opaque token
    R->>K: Tra metadata theo token và ngữ cảnh
    alt Cache hit còn hiệu lực
        K-->>R: active, exp, scope, audience
    else Cache miss
        R->>A: POST /introspect, RS được xác thực
        A->>S: Tra token; so expires_at với now
        S-->>A: Trạng thái và metadata token
        A-->>R: active và metadata được phép (exp nếu có)
        R->>K: Cache giới hạn TTL an toàn
    end
    R->>R: active, exp, audience, scope, quyền đối tượng
    R-->>C: Cho phép hoặc từ chối
~~~

**AS quyết định hạn và trạng thái; RS quyết định chấp nhận token trong request cụ thể.** Ngay cả khi introspection trả HTTP 200, RS phải xem trường **active** là true, kiểm tra thời gian và chính sách.

### 5.1. Điều kiện cấp quyền không chỉ có expiration

~~~text
permit_request =
    trusted_introspection_result
    AND active == true
    AND token_is_access_token_for_this_resource_server
    AND (exp absent only when explicitly allowed OR now < exp)
    AND audience_matches
    AND required_scope_present
    AND sender_constraint_verified_if_required
    AND resource_level_authorization_passes
~~~

Một token trước exp nhưng audience là **payments-api** không được dùng ở **orders-api**. Token có scope **orders:read** cũng chưa chứng minh user có quyền xem mọi đơn hàng.

## 6. Biên hết hạn: now = exp phải xử lý thế nào?

Một điều kiện thời gian chặt:

~~~text
token_unexpired = now_epoch_seconds < exp_epoch_seconds
token_expired   = now_epoch_seconds >= exp_epoch_seconds
~~~

Ý nghĩa tương ứng với claim **exp** được [RFC 7519, mục 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4) sử dụng: thời điểm hiện tại phải **trước** exp.

| Thời điểm RS kiểm tra | Mốc exp = 09:15:00 | Kết luận riêng về thời gian |
|---|---|---|
| 09:14:58 | Còn 2 giây | Chưa hết hạn |
| 09:14:59 | Còn 1 giây | Chưa hết hạn |
| **09:15:00** | **Đúng mốc** | **Đã hết hạn** |
| 09:15:01 | Quá 1 giây | Đã hết hạn |
| 09:16:00 | Quá 60 giây | Đã hết hạn |

Không dùng điều kiện **now <= exp** để chấp nhận tại đúng mốc exp.

### 6.1. Xử lý request kéo dài

Một request có thể bắt đầu trước exp nhưng xử lý qua thời điểm đó. Với stream, WebSocket, job kéo dài hoặc queue, ứng dụng cần quyết định rõ:

- Token có bắt buộc hợp lệ **khi bắt đầu request** không?
- Trước thao tác nhạy cảm hoặc **commit**, có kiểm tra quyền lại không?
- Một request đã được chấp nhận có được chạy hết không?
- Kết nối dài phải **reauthenticate** theo chu kỳ nào?
- Tác vụ nền sử dụng **service credential riêng** hay kéo dài token của người dùng?

OAuth không cung cấp một câu trả lời duy nhất cho mọi loại kết nối. Nhưng **kiểm tra token một lần không thể tự động biến thành quyền vô thời hạn cho những hành động sau này**.

## 7. Nếu introspection không trả exp thì sao?

**exp là trường tùy chọn** trong RFC 7662. Ví dụ:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

AS vẫn có thể quản lý expires_at trong kho trạng thái và dùng nó khi trả **active**. Thiếu exp **không có nghĩa token sống mãi**.

| Cách thiết kế RS | Xử lý exp thiếu | Đánh đổi |
|---|---|---|
| **Require exp** | Từ chối theo hợp đồng nội bộ | Bảo mật rõ, cần AS luôn trả exp |
| **Introspect mỗi request** | Dựa active mới được xác minh | Chi phí mạng, phụ thuộc AS |
| **Cache rất ngắn** | Chỉ khi hợp đồng AS cho phép và rủi ro chấp nhận | Có độ trễ phát hiện expiry/revocation |
| **Nguồn tin cậy khác** | Dùng bảo đảm AS/RS đã thỏa thuận | Cần cấu hình và kiểm thử kỹ |

Nếu API thanh toán đòi hỏi biết chính xác mốc hết hạn, **require exp** có thể là chính sách hợp lý. Nếu AS không hỗ trợ công bố exp, cần thay đổi hợp đồng hoặc chọn mô hình kiểm tra phù hợp; không tự bịa **exp = now + 24 giờ**.

### 7.1. Không decode opaque token để tự tìm exp

Một opaque access token không có cấu trúc claims chuẩn mà RS được quyền tin. Đếm dấu chấm, thử Base64url-decode hoặc parse như JWT chỉ vì chuỗi nhìn giống JWT **không tạo được bằng chứng về expiration**.

Với JWT access token thật, RS phải kiểm tra chữ ký, issuer, audience và profile trước khi tin exp. Đó là **quy trình xác minh khác**, không tự động áp dụng cho opaque reference token.

## 8. Đơn vị, kiểu dữ liệu và timezone

### 8.1. Epoch seconds khác milliseconds

Trong introspection, exp sử dụng **giây từ Unix epoch**:

~~~json
{"active": true, "exp": 1893489300}
~~~

Nhiều SDK lại trả timestamp **mili giây**:

~~~text
epoch_seconds      = 1893489300
epoch_milliseconds = 1893489300000
~~~

Nếu RS đọc **1893489300000** như số giây, token có thể bị coi còn hiệu lực cực lâu. Nếu RS so **now_milliseconds** với **exp_seconds**, token có thể bị xem hết hạn ngay.

**Không đoán đơn vị theo số chữ số.** Chuẩn hóa tại ranh giới nhận dữ liệu, dùng tên biến biểu diễn rõ đơn vị và kiểm tra schema.

### 8.2. Kiểm tra exp là số nguyên

| Giá trị trong JSON | Rủi ro | Cách xử lý |
|---|---|---|
| **1893489300** | Số nguyên giây hợp lệ về kiểu | Tiếp tục kiểm tra hạn và policy |
| **"1893489300"** | Chuỗi thay vì số nguyên | Từ chối sai kiểu nếu hợp đồng yêu cầu integer |
| **1893489300000** | Mili giây bị gửi như giây | Phát hiện bất thường, không tự cho phép |
| **null** | Không có mốc hợp lệ | Xử lý thiếu/sai trường theo policy |
| **1893489300.25** | Không phải số nguyên | Không ép kiểu âm thầm |
| **0 / -1** | Thời điểm rất lâu trong quá khứ | Hết hạn |
| **999999999999999999** | Có thể overflow/mất chính xác | Giới hạn giá trị, từ chối metadata bất thường |
| **active=true, exp đã qua** | Metadata mâu thuẫn | Từ chối và cảnh báo |
| **active=false, exp tương lai** | Có thể bị thu hồi | Từ chối vì active=false |

Lưu ý vấn đề **năm 2038**: epoch seconds sẽ vượt giới hạn signed 32-bit integer; không dùng toán tử bitwise 32-bit hoặc cột dữ liệu quá nhỏ để lưu exp.

### 8.3. Timezone

~~~text
2030-01-01T09:15:00Z
2030-01-01T16:15:00+07:00
~~~

Hai chuỗi trên biểu diễn **cùng một mốc tuyệt đối**. Tuy nhiên một giá trị không có timezone như **2030-01-01 09:15:00** dễ gây diễn giải sai.

AS nên lưu/chuẩn hóa UTC, RS dùng epoch seconds để xác minh, và log chỉ lưu mốc thời gian an toàn **không gắn raw token**.

## 9. Clock skew và lựa chọn biên an toàn

Nếu AS/RS có đồng hồ lệch:

- RS **nhanh 10 giây** có thể từ chối token sớm.
- RS **chậm 10 giây** có thể vô tình nhận token sau hạn.
- Wall clock điều chỉnh đột ngột có thể ảnh hưởng logic TTL cache.

Biện pháp:

1. Đồng bộ thời gian bằng cơ chế tin cậy và giám sát drift.
2. So sánh **epoch seconds với exp**, không so lẫn monotonic clock với epoch.
3. Dùng **monotonic clock** cho thời lượng TTL cache khi runtime hỗ trợ.
4. Trừ **safety margin** khi cache metadata active=true.
5. Cấu hình leeway rõ ràng nếu hệ thống thực sự chấp nhận; không tự thêm phút vào mốc hết hạn.
6. Không dùng leeway để biến **active=false** do AS xác nhận thành true.

**Safety margin khác leeway:** safety margin thường làm cache hết hạn **sớm hơn**, trong khi leeway có thể mở rộng cửa sổ chấp nhận token **sau exp**. Leeway phải qua đánh giá rủi ro và kiểm thử, nhất là với API nhạy cảm.

## 10. Expiration giới hạn TTL của introspection cache

RS có thể cache metadata introspection để giảm latency và tải AS. Nhưng **cache TTL không được kéo dài tuổi thọ access token**.

~~~mermaid
flowchart LR
    C["OAuth Client"] --> R["Resource API"]
    R --> K{"Cache hợp lệ?"}
    K -->|"Không"| A["AS introspection"]
    A -->|"active, exp, scope, aud"| R
    K -->|"Có"| R
    R --> P["Kiểm tra active, exp, aud, scope"]
    P --> Q{"Quyền trên tài nguyên?"}
    Q -->|"Có"| OK["Cho phép"]
    Q -->|"Không"| NO["Từ chối"]
~~~

### 10.1. Công thức TTL cache tích cực

~~~text
remaining_lifetime = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(max_cache_ttl_by_policy,
        remaining_lifetime - safety_margin)
)
~~~

Ví dụ:

~~~text
now                  = 09:14:40
token expiration     = 09:15:00
remaining            = 20 seconds
max_cache_ttl        = 60 seconds
safety_margin        = 3 seconds
effective_cache_ttl  = 17 seconds
~~~

**TTL = 0** có thể chỉ nghĩa là **không cache**; một request vừa được AS xác minh active=true vẫn có thể được chấp nhận trước exp nếu các điều kiện khác đều đạt.

### 10.2. Luôn kiểm tra exp khi cache hit

Một lỗi:

~~~text
09:14:40  AS trả active=true, exp=09:15:00
09:14:40  RS cache mặc định 60 giây
09:15:05  RS tin cache active=true và cho phép
~~~

Khắc phục bằng cả hai cơ chế:

- **Không lưu cache active=true vượt remaining lifetime.**
- **Tái kiểm tra exp tại lúc ra quyết định**, kể cả cache hit.

### 10.3. Cache key phải phân biệt ngữ cảnh

Một khóa khái niệm:

~~~text
cache_key = HMAC(secret, raw_access_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

Cách ghép trường thực tế phải không nhập nhằng. Không dùng raw bearer token trong cache key dễ bị log hoặc chỉ dùng vài ký tự đầu token, vì có nguy cơ va chạm và lộ dữ liệu.

### 10.4. Cache expiration không thay thế revocation

Token còn 10 phút trước exp nhưng AS đã revoke ở phút thứ 2. RS đang cache active=true có thể chưa biết cho tới lúc TTL hết hoặc nhận invalidation.

**Expiration đóng vai trò hạn trên**, trong khi **cache TTL/invalidation** kiểm soát độ trễ biết token bị vô hiệu hóa **trước hạn**. Phải thiết kế cả hai.

## 11. Client refresh và vòng đời token

Giả sử:

~~~text
09:00  AS cấp access_token A, expires_in = 900
09:13  Client bắt đầu xin token mới
09:14  AS cấp access_token B, expiration riêng
09:15  A hết hạn, B có thể còn active
~~~

Token B **không tự gia hạn expiration của A**. Nếu chính sách AS có yêu cầu thu hồi A khi cấp B, đó là quy tắc riêng phải được triển khai rõ.

| Credential | Mục đích | Điều cần nhớ về hạn |
|---|---|---|
| **Access token** | Gọi Resource API đúng audience/scope | Thường ngắn, kiểm tra tại RS |
| **Refresh token** | Xin access token mới ở token endpoint | Có thể dài hơn, có rotation/revoke riêng |
| **Authorization code** | Đổi token một lần | Ngắn và single-use |
| **ID token** | Phục vụ OIDC Client | Không dùng thay OAuth access token ở Resource API |

Một refresh token còn hạn **không được gửi như access token**. Kiểm tra loại credential độc lập với thời điểm hết hạn.

### 11.1. Refresh đồng thời và rotation

Nếu nhiều request Client cùng phát hiện access token sắp hết hạn, có thể có 20 lượt refresh đồng thời. Với refresh token rotation, các lượt dùng lại token cũ có thể kích hoạt phát hiện replay.

Client nên dùng **single-flight/lock**, chờ một kết quả refresh hợp lệ và cập nhật token mới an toàn. AS cần xử lý rotation atomically và theo chính sách chống tái sử dụng.

### 11.2. API trả 401 có nghĩa luôn hết hạn không?

Không. Lỗi **401 invalid_token** có thể do token hết hạn, bị thu hồi, sai audience, sai loại hoặc không hợp lệ.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Client có thể xin access token mới theo grant hợp lệ, nhưng **không refresh vô hạn** nếu nguyên nhân là sai cấu hình hoặc không có quyền. **401 từ AS introspection do credential của RS sai** lại là sự cố khác, không chứng minh access token của Client đã hết hạn.

## 12. Expiration và thu hồi trước hạn

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Có thể sử dụng
    Active --> Expired: now >= expires_at
    Active --> Revoked: Revoke trước expiration
    Active --> Invalidated: Grant/client/policy mất hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Invalidated --> [*]
~~~

AS có thể xác định active bằng logic tương đương:

~~~text
active =
    token_exists
    AND token.status == "active"
    AND now < token.expires_at
    AND grant_and_client_policy_allows_use
    AND token_allowed_for_introspection_context
~~~

Đây là **mô hình khái niệm**, không phải công thức bắt buộc cho mọi AS. Điều cốt lõi là **expiration và trạng thái revoked đều có thể khiến token bị từ chối**.

Theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009), token revocation endpoint có thể cho phép vô hiệu hóa credential trước hạn theo điều kiện tương ứng. Một introspection mới sau khi trạng thái AS được cập nhật phải phản ánh hiệu lực theo policy, nhưng RS đang cache active=true có thể còn độ trễ.

**Đăng xuất khỏi giao diện không mặc định thu hồi mọi access token**: chính sách phải định nghĩa những token/grant/session nào bị ảnh hưởng.

## 13. Khi AS không khả dụng: expiration vẫn phải được tôn trọng

Với opaque token, RS có thể phụ thuộc vào AS introspection.

Ba tình huống:

1. **Cache đã xác minh còn hiệu lực**, đúng token/issuer/audience/policy, và now < exp: có thể dùng theo chính sách.
2. **Không có cache hợp lệ**, AS timeout hoặc lỗi: **fail closed**, không cấp quyền.
3. **Cache hết hạn hoặc exp đã qua:** không dùng dữ liệu cũ để duy trì truy cập khi AS mất kết nối.

Phản hồi lỗi hạ tầng minh họa:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

Không coi timeout introspection là bằng chứng token hết hạn, vì trả 401 liên tục có thể kích hoạt Client đồng loạt refresh gây thêm tải.

Các biện pháp cần thiết: **timeout có ngân sách, retry giới hạn/backoff, circuit breaker, connection pooling, AS high availability, single-flight introspection**, giám sát cache hit/miss và cảnh báo credential introspection hết hạn. Không “fail open” vì chuỗi token trông có vẻ hợp lệ hoặc vì Client báo expires_in vẫn còn.

## 14. Mã giả AS phát hành expiration metadata

Đoạn mã chỉ minh họa thứ tự quyết định, **không phải mã production**. Kiểm tra OAuth grant, Client authentication, luân chuyển refresh và cơ chế token binding cần thư viện tin cậy.

~~~python
def issue_opaque_access_token(token_request, now_epoch_seconds):
    client, grant = validate_client_and_grant(token_request)
    scopes, audience = determine_authorized_scope_and_audience(
        client, grant, token_request
    )

    ttl_seconds = choose_access_token_ttl(
        client=client, grant=grant,
        scopes=scopes, audience=audience
    )
    if ttl_seconds <= 0:
        raise TokenIssuanceDenied("invalid_lifetime")

    issued_at = now_epoch_seconds
    expires_at = issued_at + ttl_seconds

    # Opaque reference token phải khó đoán, dùng CSPRNG.
    token = secure_random_reference(entropy_bits=256)
    lookup_key = protected_lookup_digest(token)

    record = {
        "lookup_key": lookup_key,
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "scope": scopes,
        "audience": audience,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "status": "active",
    }

    # Token phải có trạng thái được lưu nhất quán khi trả cho Client.
    persist_token_atomically(record)

    return oauth_token_success(
        access_token=token,
        token_type="Bearer",
        expires_in=ttl_seconds,
        scope=scopes,
        cache_control="no-store",
    )
~~~

Giá trị token_type Bearer chỉ minh họa một profile. Sender-constrained access token dùng mTLS/DPoP cần kiểm soát bổ sung phù hợp khi cấp và sử dụng.

### 14.1. Mã giả AS xác minh trong introspection

~~~python
def introspection_endpoint(raw_token, caller, now_epoch_seconds):
    require_authenticated_and_authorized_caller(caller)

    record = find_token_using_secure_lookup(raw_token)
    if record is None:
        return {"active": False}

    if not caller_may_introspect_token(caller, record):
        return {"active": False}

    active = (
        record["status"] == "active"
        and now_epoch_seconds < record["expires_at"]
        and grant_and_client_still_allow_use(record)
    )
    if not active:
        return {"active": False}

    return {
        "active": True,
        "scope": serialize_scopes(record["scope"]),
        "aud": record["audience"],
        "client_id": record["client_id"],
        "exp": record["expires_at"],
    }
~~~

Mã giả chủ ý chỉ trả exp khi token active; AS có thể áp chính sách tiết lộ metadata khác. Theo RFC 7662, exp không bắt buộc ở mọi response.

## 15. Mã giả Resource Server kiểm tra expiration

~~~python
def validate_orders_request(raw_token, now_epoch_seconds):
    if not valid_bearer_input(raw_token):
        return reject(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v3",
    }
    key = protected_cache_key(raw_token, context)
    info = verified_cache.get_valid(key, now_epoch_seconds)
    cache_miss = info is None

    if cache_miss:
        try:
            info = trusted_as.introspect(
                token=raw_token,
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (TimeoutError, NetworkError, CallerCredentialError):
            return reject(503, "token_validation_unavailable")
        if not trusted_introspection_schema(info):
            return reject(503, "invalid_introspection_response")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    # Ví dụ này áp policy của orders-api: exp bắt buộc.
    exp = info.get("exp")
    if type(exp) is not int:
        return reject(401, "invalid_token")
    if now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    # Cache tích cực sau khi metadata đạt các điều kiện bắt buộc.
    if cache_miss:
        remaining = exp - now_epoch_seconds
        cache_ttl = max(0, min(20, remaining - 2))
        if cache_ttl > 0:
            verified_cache.put(key, info, ttl_seconds=cache_ttl)

    return authorize_order_resource(
        principal=verified_principal(info),
        order_id=requested_order_id(),
    )
~~~

Lưu ý:

- **300 ms, 20 giây, biên 2 giây** chỉ là số minh họa.
- **trusted_introspection_schema** phải xác minh kiểu và nguồn dữ liệu, giới hạn payload và ngữ cảnh. Cần kiểm tra exp là integer trước mọi phép tính TTL.
- **exp tùy chọn theo chuẩn**, nhưng ví dụ chọn chính sách require exp để đơn giản hóa việc cache.
- Cache hit vẫn được kiểm tra **active, exp, audience, scope**.
- Quyền truy cập từng đơn hàng phải được xét riêng, không suy từ token active.
- Nếu AS lỗi và cache không đủ điều kiện, không cấp quyền hoặc tự đặt expiration mới.

## 16. Các sự cố điển hình về expiration time

### 16.1. Token vừa cấp đã bị coi hết hạn

Nguyên nhân có thể: đồng hồ RS chạy nhanh, AS ghi local time như UTC, trộn giây/mili giây, node cấp token chưa đồng bộ trạng thái tới node introspection hoặc policy version không nhất quán.

**Xử lý:** kiểm tra issued_at, expires_at, expires_in, UTC, clock drift và trạng thái lưu dữ liệu. Không tự cộng vài phút vào exp để che lỗi.

### 16.2. Token quá hạn nhưng API vẫn trả 200

Nguyên nhân: cache active=true giữ lâu hơn exp hoặc RS không kiểm tra lại exp ở cache hit.

**Xử lý:** TTL <= remaining lifetime, so now >= exp mỗi request, có test tại điểm biên, giám sát cache đa vùng.

### 16.3. Token đã revoked nhưng RS vẫn nhận

Nguyên nhân: RS đang dùng active=true từ cache trước khi AS thu hồi.

**Xử lý:** xác định revocation-delay SLO, cache TTL theo mức rủi ro, invalidation khi cần. exp trong tương lai không cho phép bỏ qua revoked.

### 16.4. Client refresh quá thường xuyên

Nguyên nhân: sai cách hiểu expires_in, tính giờ theo hai đồng hồ khác nhau, nhiều thread refresh đồng thời hoặc dùng ngưỡng dự phòng quá lớn.

**Xử lý:** giới hạn refresh đồng thời, tính đúng thời gian tương đối, dùng jitter hợp lý và theo dõi token endpoint.

### 16.5. Expiration hàng nghìn năm

Nguyên nhân: AS gửi milliseconds trong trường exp chuẩn seconds, hoặc RS đọc milliseconds như seconds.

**Xử lý:** kiểm tra schema, chuẩn hóa epoch seconds, giới hạn giá trị bất thường; không tự đoán đơn vị rồi cấp quyền.

### 16.6. AS outage gây refresh storm

Nguyên nhân: RS nhầm lỗi introspection 401/timeout thành user access token hết hạn, Client đồng loạt xin token mới.

**Xử lý:** phân biệt rõ **token inactive** với **không thể xác minh do hạ tầng**; fail closed và báo lỗi tạm thời, thêm retry/backoff và giám sát.

## 17. Ma trận kiểm thử expiration metadata

| Tình huống | Kết quả mong đợi |
|---|---|
| Token vừa cấp, issued_at/expires_at hợp lệ | expires_in nhất quán với TTL |
| active=true, exp tương lai | Qua kiểm tra thời gian, tiếp tục audience/scope/quyền |
| **now = exp** | **Từ chối vì hết hạn** |
| now > exp | Từ chối |
| active=false dù exp tương lai | Từ chối |
| exp thiếu khi RS require exp | Từ chối theo policy |
| exp thiếu nhưng policy cho phép | Xác minh active fresh và cache theo hợp đồng |
| exp là chuỗi | Từ chối sai schema; không ép kiểu tự động |
| exp milliseconds | Phát hiện sai đơn vị và từ chối |
| exp vượt giới hạn số nguyên | Không overflow/mất chính xác |
| AS/RS lệch giờ | Kiểm thử drift và safety margin |
| Token còn 20 giây, cache policy 60 giây | TTL cache không vượt remaining |
| Cache hit tại now >= exp | Từ chối dù entry còn |
| Token bị thu hồi trước exp | Introspection mới inactive; cache bị giới hạn |
| Token còn hạn nhưng sai audience | Từ chối |
| Token còn hạn nhưng thiếu scope | Từ chối thao tác |
| Token đủ scope nhưng user sai ownership | Từ chối theo domain policy |
| Refresh token còn hạn gửi vào Resource API | Từ chối vì sai loại credential |
| Token mới sau refresh | Expiration riêng, token cũ không tự gia hạn |
| AS timeout, cache hợp lệ và now < exp | Có thể dùng nếu policy cho phép |
| AS timeout, không có cache hợp lệ | Fail closed |
| Database TTL job xóa record muộn | AS vẫn đánh giá theo expires_at |
| AS cấp ở vùng A, introspection vùng B | Metadata nhất quán sau cấp |
| Request dài/streaming | Có chính sách tái xác thực rõ |
| Cùng một mốc UTC/Z và UTC+07 | Tương đương |
| Nhiều request refresh đồng thời | Không phá vỡ rotation |
| Client tự gửi expires_in cho API | RS không tin |
| Chính sách TTL đổi sau lúc cấp | Token cũ được diễn giải theo ràng buộc đã lưu và policy hợp lệ |

### 17.1. Kiểm thử đúng mốc biên

~~~text
exp = 1893489300

now = 1893489299 -> chưa hết hạn
now = 1893489300 -> hết hạn
now = 1893489301 -> hết hạn
~~~

Nên dùng **fake clock** trong unit/integration tests, tránh test phụ thuộc giây hiện tại. Với ứng dụng dùng millisecond, phép chuyển đổi phải nhất quán và không làm tròn xuống một cách vô tình kéo dài token.

### 17.2. Kiểm thử xuyên luồng

~~~text
AS phát hành
  -> ghi expiration vào trạng thái token
  -> Client nhận expires_in
  -> Client gọi Resource API
  -> RS introspect và nhận active/exp
  -> RS cache metadata đúng hạn
  -> Token hết hạn hoặc bị revoked
  -> RS từ chối đúng chính sách
~~~

Một unit test chỉ so sánh now < exp chưa phát hiện được lỗi kho lưu, định dạng response, cache nhiều vùng hoặc ranh giới quyền của Resource Server.

## 18. Checklist triển khai expiration time

- [ ] AS xác định TTL theo Client, grant, scope, audience và mức rủi ro.
- [ ] issued_at và expires_at được tính từ nguồn thời gian tin cậy.
- [ ] Metadata expiration được lưu nhất quán và gắn đúng token.
- [ ] AS lưu trạng thái thành công trước khi trả token cho Client.
- [ ] expires_in trong token response phản ánh thời gian sống được cấp.
- [ ] Resource Server không tự đọc chuỗi opaque để tìm expiration.
- [ ] AS xét expiration khi xác định active trong introspection.
- [ ] exp nếu có là integer Unix epoch seconds, không phải milliseconds.
- [ ] RS có policy rõ khi exp vắng mặt.
- [ ] RS từ chối khi now >= exp theo chính sách chặt.
- [ ] RS không bỏ qua active, scope, audience, credential class và quyền tài nguyên.
- [ ] AS/RS đồng bộ đồng hồ, giám sát clock drift và overflow.
- [ ] Positive cache TTL không vượt remaining lifetime khi có exp.
- [ ] Cache hit luôn kiểm tra exp trước khi cấp quyền.
- [ ] Có ngân sách thu hồi sớm và cache invalidation khi cần.
- [ ] Refresh token và access token có thời hạn/quyền riêng.
- [ ] Có kiểm soát concurrent refresh và rotation.
- [ ] Khi AS lỗi mà không có cache hợp lệ, RS fail closed.
- [ ] Database retention/TTL job không thay thế kiểm tra hiệu lực.
- [ ] Có test now=exp, sai đơn vị, multi-node, cache stale và outage.
- [ ] Không log raw bearer token/refresh token/Client secret.

## 19. Câu hỏi tự kiểm tra

1. Vì sao opaque token cần expiration metadata do AS quản lý?
2. **expires_in** khác **expires_at** và **exp** như thế nào?
3. Token được cấp 09:00 UTC với TTL 900 giây hết hạn lúc nào?
4. Theo RFC 7662, **exp có bắt buộc** trong introspection response không?
5. Tại thời điểm **now = exp**, RS nên làm gì?
6. Token chưa hết hạn có chắc chắn đang active không?
7. Vì sao database TTL job xóa record muộn không gia hạn token?
8. RS có các phương án gì khi AS không trả exp?
9. Tại sao trộn epoch seconds/milliseconds nguy hiểm?
10. Clock skew, safety margin và leeway khác nhau ở điểm nào?
11. Có được cache active=true lâu hơn remaining lifetime không?
12. Vì sao exp không giải quyết toàn bộ vấn đề thu hồi sớm?
13. Access token mới sau refresh có làm access token cũ tự gia hạn không?
14. Nếu AS timeout, RS có được tin expires_in do Client gửi không?
15. Token có exp tương lai và đúng scope nhưng sai audience sẽ bị xử lý thế nào?
16. Với request streaming kéo dài, cần xác định chính sách xác minh khi nào?
17. Những chỉ số nào phát hiện token được chấp nhận sau expiration?
18. Vì sao hết hạn token không nhất thiết trùng với kết thúc session người dùng?

**Ghi nhớ:** **Expiration time** là metadata bảo mật do **Authorization Server quản lý**. Client thường nhận **expires_in** để lên lịch xin token mới; Resource Server có thể nhận **exp** qua introspection để kiểm tra giới hạn thời gian và tránh cache kéo dài hiệu lực. **exp là trường tùy chọn theo RFC 7662**, nhưng nếu có phải hiểu đúng **integer epoch seconds** và mốc **now >= exp**. Thời hạn không thay thế **active, thu hồi, audience, scope, loại token hoặc quyền tài nguyên**; khi không thể xác minh, cần **fail closed**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, expires_in, grant, scope và vòng đời access token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active và exp trong phản hồi kiểm tra trạng thái opaque token.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): ngữ nghĩa exp, iat và nbf khi dùng metadata thời gian.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): trình access token tại Resource API và lỗi invalid_token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu hóa token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience/resource cho access token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): token ràng buộc chứng thư khi cần giảm replay.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0.
