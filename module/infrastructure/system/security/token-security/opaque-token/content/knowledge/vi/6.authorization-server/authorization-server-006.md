# Authorization Server cấp refresh token trong OAuth 2.0

Trong OAuth 2.0, **Authorization Server (AS)** là thành phần cấp và quản lý token sau khi xác minh authorization grant, danh tính hoặc điều kiện cấp quyền tương ứng. **Refresh token** là credential mà Authorization Server *có thể* phát hành cho client để client yêu cầu **access token mới** mà không phải lặp lại toàn bộ quy trình cấp quyền mỗi khi access token hết hạn.

Điểm cần hiểu về **cấp refresh token** là: *không phải mọi client hay mọi authorization grant đều được cấp refresh token*. Authorization Server phải đưa ra quyết định dựa trên loại client, tính chất phiên đăng nhập, phạm vi quyền, mức độ rủi ro, chính sách bảo mật và khả năng chống token bị đánh cắp hoặc sử dụng lại.

Đối với hệ thống dùng **opaque access token**, refresh token hỗ trợ duy trì quyền truy cập theo thời gian, còn Resource Server kiểm tra **access token** qua **introspection**. Hai đường xử lý này tách biệt: refresh token chỉ gửi đến **token endpoint của Authorization Server**; Resource Server không cần biết refresh token và không được sử dụng nó để gọi API nghiệp vụ.

## 1. Vì sao Authorization Server cấp refresh token?

Access token thường có thời hạn ngắn nhằm giới hạn tác động của việc bị lộ. Ví dụ, API đơn hàng có thể chấp nhận opaque access token trong 10 phút. Nếu ứng dụng buộc người dùng đăng nhập và cấp quyền lại sau mỗi 10 phút, trải nghiệm bị gián đoạn.

Authorization Server có thể cấp refresh token để:

- **Duy trì phiên sử dụng:** client xin access token mới khi token cũ hết hạn hoặc gần hết hạn.
- **Giới hạn thời gian lộ access token:** access token ngắn hạn vẫn có thể dùng song song với phiên được quản lý qua refresh token.
- **Áp dụng kiểm soát tập trung:** AS có thể từ chối làm mới khi grant bị thu hồi, tài khoản bị khóa, client không còn hợp lệ hoặc phiên vượt giới hạn chính sách.
- **Kiểm soát lại scope và resource:** khi cấp access token mới, AS có thể xác định quyền còn được phép theo grant và chính sách hiện hành.
- **Theo dõi rủi ro:** AS có thể phát hiện refresh token bị sử dụng lại, giao dịch bất thường hoặc vi phạm ràng buộc bên sở hữu token.

Nhưng refresh token cũng làm **tăng thời gian và khả năng kẻ tấn công khai thác một credential bị đánh cắp**. Nếu kẻ tấn công có refresh token hợp lệ, họ có thể xin nhiều access token mới trong cửa sổ mà AS vẫn chấp nhận token đó. Bởi vậy, chính sách phát hành phải phù hợp với mục tiêu bảo mật thay vì mặc định rằng ứng dụng nào cũng được nhận refresh token.

### Phân biệt các loại token

| Thuộc tính | Opaque access token | Refresh token | ID token trong OIDC |
|---|---|---|---|
| Mục đích | Cho phép client truy cập API theo scope và audience | Cho phép client yêu cầu access token mới | Thể hiện kết quả xác thực người dùng cho client OIDC |
| Đích sử dụng | Resource Server | Token endpoint của Authorization Server | Client đã yêu cầu đăng nhập OIDC |
| Cách xác minh phổ biến | API gọi introspection do AS cung cấp | AS tra cứu/kiểm tra token và grant | Client xác minh chữ ký và claims OIDC |
| Định dạng | Có thể opaque hoặc JWT | Thường opaque; chuẩn OAuth 2.0 không bắt buộc một định dạng | Thường JWT theo OIDC |
| Thời hạn | Thường ngắn | Có thể dài hơn, nhưng phải có chính sách giới hạn | Phụ thuộc phiên xác thực và chính sách OP |

**Không gửi refresh token đến Resource Server.** Dù refresh token cũng là chuỗi opaque, nó không phải opaque *access token*. Dùng nhầm vai trò token có thể biến một credential nhạy cảm thành dữ liệu bị log hoặc chuyển tiếp ngoài dự kiến.

## 2. Điều kiện để Authorization Server quyết định cấp

RFC 6749 cho phép Authorization Server phát hành refresh token nhưng **không bắt buộc**. Quyết định nên đi qua các lớp chính sách cụ thể.

### 2.1. Loại grant và mục đích sử dụng

| Tình huống | Có nên cấp refresh token? | Lý do |
|---|---|---|
| Ứng dụng web/backend dùng Authorization Code, cần phiên dài hơn access token | Có thể cấp khi ràng buộc client và phiên phù hợp | Client có nhu cầu làm mới access token khi grant còn hiệu lực |
| Native/mobile app dùng Authorization Code + PKCE | Có thể cấp nếu AS có cơ chế bảo vệ RT thích hợp | Ứng dụng lưu credential trên thiết bị; cần chống sử dụng lại |
| SPA chạy trong trình duyệt | Cân nhắc chặt chẽ; ưu tiên kiến trúc BFF khi phù hợp | Refresh token trong môi trường JavaScript chịu rủi ro XSS và mất token |
| Client Credentials Grant | Thông thường không cấp refresh token | Client có thể tự xác thực với token endpoint để xin access token mới |
| Luồng OIDC yêu cầu truy cập khi người dùng vắng mặt | Có thể cấp theo chính sách offline access và consent | Không phải mọi request `offline_access` đều được chấp nhận |
| Client chỉ cần dùng một API trong thời gian rất ngắn | Có thể từ chối cấp | Giảm số credential sống lâu cần bảo vệ |

**PKCE bảo vệ authorization code**, không tự bảo vệ refresh token sau khi client đã nhận token. Public client như native app hoặc SPA không thể chứng minh bí mật bằng một `client_secret` được đóng gói cùng ứng dụng.

OAuth 2.0 Security Best Current Practice (RFC 9700) khuyến nghị đánh giá rủi ro trước khi cấp refresh token và yêu cầu cơ chế chống replay thích hợp cho **public client**. Một triển khai có thể chọn **refresh token rotation** hoặc **sender-constrained refresh token**; hai cách này sẽ được giải thích bên dưới.

### 2.2. Client có được phép giữ refresh token không?

AS cần biết client nào yêu cầu và client có thể bảo vệ token bằng cách nào:

- **Confidential client:** backend có khả năng bảo vệ credential phía server và xác thực với AS. AS vẫn phải bảo vệ RT và ràng buộc nó với client được cấp.
- **Public client:** ứng dụng native hoặc mã chạy phía người dùng. AS không được tin vào tính bí mật của mã client; cần rotation hoặc sender constraint để phát hiện/hạn chế replay.
- **Client không được tin cậy hoặc không có nhu cầu duy trì phiên:** AS có thể không cấp refresh token, ngay cả khi authorization code được đổi thành access token thành công.

Đây là chính sách **phát hành riêng**. Việc một client đủ điều kiện nhận *access token* không đảm bảo nó đủ điều kiện nhận *refresh token*.

### 2.3. Scope, audience và grant đã được cho phép

Refresh token phải gắn với **quyền đã được chấp thuận**. Chẳng hạn, người dùng cho `orders-web` quyền `orders:read` với `Orders API`:

- AS có thể cấp refresh token cho grant này nếu chính sách cho phép.
- Client có thể dùng RT để xin access token mới cho `orders:read` trong phạm vi tài nguyên đã được cho phép.
- Client **không được** dùng RT đó để tự nâng lên `orders:write` hoặc tự đổi sang `Payments API` chưa được cấp quyền.

AS phải ràng buộc refresh token với **scope và các Resource Server đã được consent/cho phép**. Một token mới không được có phạm vi vượt quá grant ban đầu hoặc chính sách hiện hành. Khi quyền người dùng thay đổi, AS có thể **giảm scope**, từ chối refresh hoặc yêu cầu cấp quyền lại theo chính sách.

### 2.4. Trạng thái tài khoản, consent và rủi ro

Trước khi phát hành RT, AS có thể kiểm tra:

1. Grant vừa tạo hợp lệ, authorization code còn hạn và chưa được sử dụng.
2. Client và redirect URI/PKCE đáp ứng chính sách của authorization request.
3. Người dùng đã xác thực ở mức cần thiết; một thao tác nhạy cảm có thể yêu cầu xác thực lại hoặc MFA.
4. Consent và quyền truy cập cho client/resource phù hợp, không thuộc diện bị chặn.
5. Tài khoản, tổ chức hoặc thiết bị không bị khóa; phiên không vượt giới hạn rủi ro.
6. Client có cơ chế lưu giữ và sử dụng RT thỏa chính sách bảo vệ credential.

Với OpenID Connect, scope `offline_access` liên quan đến khả năng truy cập khi người dùng không hiện diện. Chính sách và quy tắc consent của OpenID Provider vẫn quyết định việc có cấp RT hay không. Không được suy diễn rằng chỉ thêm chuỗi `offline_access` vào request là AS bắt buộc trả refresh token.

## 3. Luồng phát hành refresh token sau Authorization Code + PKCE

Đây là luồng điển hình: người dùng đăng nhập, cấp quyền cho client; client nhận authorization code, rồi đổi code thành access token và **có thể** nhận refresh token.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server (có thể tích hợp IdP)
    participant D as Grant/Token Store
    participant R as Resource Server
    U->>C: Mở ứng dụng và đăng nhập
    C->>A: /authorize + scope, resource, state, PKCE
    A->>U: Xác thực, MFA/consent nếu cần
    U-->>A: Hoàn tất xác thực và đồng ý
    A-->>C: Authorization code + state
    C->>A: POST /token (authorization_code, code_verifier)
    A->>A: Kiểm tra code, client, PKCE, redirect_uri, grant
    A->>A: Quyết định có cấp refresh token không
    A->>D: Tạo AT, tùy chính sách tạo RT và lưu ràng buộc
    D-->>A: Giao dịch lưu token/grant thành công
    A-->>C: access_token + expires_in + refresh_token nếu được cấp
    C->>R: GET /orders + Bearer opaque access token
    R->>A: Introspect access token
    A-->>R: active, aud, scope, exp
    R-->>C: Kết quả API theo quyền đã kiểm tra
    Note over C,A: Sau này client gửi RT vào /token để xin AT mới
```

**Các bước AS cần bảo đảm:**

1. Authorization code gắn với client, redirect URI và PKCE; AS xác minh chúng trước khi phát hành token.
2. Authorization code chỉ được dùng một lần; request đổi code lặp lại phải bị từ chối hoặc xử lý theo chính sách an toàn.
3. Access token được phát hành theo grant, audience/resource và scope thực tế được cho phép.
4. Quy tắc cấp refresh token được đánh giá riêng và có thể trả kết quả **không cấp**.
5. Nếu cấp, AS sinh chuỗi RT có entropy cao, ràng buộc với client/grant và lưu metadata trước khi trả kết quả.
6. Token response được gửi qua TLS, tránh lưu cache ngoài ý muốn; client lưu token tại vùng bảo mật thích hợp.

### 3.1. Token response có refresh token

Ví dụ một **confidential client** xác thực bằng HTTP Basic. Placeholder trong dấu `<...>` không phải credential thực:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

Phản hồi minh họa khi AS phát hành **opaque access token và refresh token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT-opaque-random-value"
}
```

`expires_in=600` là thời hạn **access token** 600 giây trong ví dụ; nó **không định nghĩa thời hạn của refresh token**. OAuth 2.0 không bắt buộc trường thời hạn RT thống nhất trong token response. AS có thể đặt absolute lifetime và inactivity timeout trong chính sách/metadata riêng.

AS cũng có thể trả cùng phản hồi **không có `refresh_token`**:

```json
{
  "access_token": "AT-opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Điều này có thể xảy ra khi client không được phép giữ RT, grant không cần làm mới hoặc chính sách bảo mật từ chối cấp. Client **không được** tự suy ra rằng response thiếu RT là lỗi giao thức.

### 3.2. Phát hành trong OIDC

Khi Authorization Server kiêm OpenID Provider, response có thể chứa thêm **ID token** phục vụ đăng nhập. ID token không thay thế access token để gọi API, và ID token cũng không thay thế refresh token. Client phải xác minh ID token theo quy tắc OIDC, còn Resource Server vẫn xác minh access token theo hợp đồng riêng.

## 4. Thiết kế định danh và trạng thái refresh token ở Authorization Server

Refresh token thường được thiết kế là **chuỗi opaque ngẫu nhiên** có độ khó đoán cao. AS tra cứu bản ghi tương ứng để xác định token có thuộc client/grant hợp lệ không và có còn được dùng để xin access token mới không.

Một cấu trúc bản ghi minh họa:

| Trường ở phía AS | Ý nghĩa | Lưu ý bảo mật |
|---|---|---|
| `token_hash` | Mã tra cứu của chuỗi RT | Ưu tiên HMAC/băm phù hợp cho token ngẫu nhiên có entropy cao; tránh lưu RT thô khi không cần |
| `client_id` | Client được cấp RT | Kiểm tra ràng buộc khi sử dụng RT |
| `grant_id` | Authorization grant được RT đại diện | Dùng để kiểm tra consent, thu hồi và chính sách quyền |
| `subject_id` | Người dùng/chủ thể liên quan nếu có | Không suy ra danh tính chỉ từ email |
| `scope` | Giới hạn quyền của grant | Không cho refresh nâng quyền vượt phạm vi |
| `resources` / `audiences` | Tài nguyên đã được phê duyệt | Chặn cấp AT cho Resource Server ngoài grant |
| `issued_at` | Thời điểm phát hành | Dùng để kiểm tra tuổi token/phiên |
| `absolute_expires_at` | Mốc hết hạn tuyệt đối | Không tự kéo dài vì có rotation |
| `idle_expires_at` | Mốc hết hạn do không hoạt động | Cập nhật theo chính sách và hoạt động hợp lệ |
| `family_id` | Nhóm RT cùng vòng đời/grant | Phát hiện replay và thu hồi token thay thế |
| `status` | ACTIVE, CONSUMED, REVOKED, EXPIRED… | Chuyển trạng thái nguyên tử |
| `sender_binding` | Định danh khóa/chứng thư bên sở hữu nếu có | Bắt buộc xác minh proof đúng giao thức hỗ trợ |

Đây là **mô hình thiết kế** chứ không phải schema bắt buộc của RFC. AS có thể triển khai bằng database quan hệ, key-value store hoặc mô hình khác, nhưng phải duy trì được tính nhất quán của trạng thái cấp và thu hồi.

### 4.1. Sinh token đủ khó đoán

Authorization Server cần dùng **cryptographically secure random number generator (CSPRNG)** để tạo credential với entropy đủ lớn; ví dụ 32 byte ngẫu nhiên (256 bit entropy) rồi mã hóa Base64URL là một lựa chọn thiết kế thường dùng. Không xây refresh token chỉ từ user ID, timestamp, số tăng dần hoặc một giá trị có thể đoán.

Nếu sử dụng RT opaque, **không cần đặt claims nhạy cảm vào chính chuỗi token**. AS lưu metadata ở phía server, giảm lượng thông tin mà một bên cầm token có thể đọc được. Tuy nhiên, RT vẫn là credential dạng bearer nếu không được ràng buộc với bên sở hữu; bị lộ RT vẫn là sự cố bảo mật.

### 4.2. Lưu token và trả response theo tính nhất quán

Đường phát hành nên gắn việc sử dụng authorization code, tạo grant/token và lưu trạng thái vào một giao dịch hoặc quy trình nhất quán. AS không nên trả refresh token rồi mới thử lưu bản ghi ở bước không được bảo đảm, vì client có thể nhận credential mà AS không thể kiểm tra lại.

AS có thể giữ **mã băm hoặc HMAC của RT** để tra cứu. Với chuỗi ngẫu nhiên có entropy đủ cao, việc lưu fingerprint có khóa do server kiểm soát giúp giảm rủi ro khi dữ liệu bị lộ. Khóa HMAC, bản sao lưu, quyền truy cập kho token và các sự kiện kiểm toán đều cần bảo vệ tương xứng.

## 5. Giới hạn thời hạn: access token và refresh token

Một chính sách cấp RT thường xác định **ba mốc thời gian riêng**:

- **Access token lifetime:** ví dụ 10 phút; giới hạn thời gian sử dụng một opaque access token khi chưa bị thu hồi.
- **Refresh token absolute lifetime:** ví dụ 7 ngày tính từ lúc grant/phiên được cấp; hết hạn dù RT đã được dùng hợp lệ trong thời gian đó.
- **Refresh token inactivity lifetime:** ví dụ hết hạn nếu 24 giờ không có lượt refresh hợp lệ, tùy chính sách.

Các giá trị trên là **ví dụ minh họa**, không phải con số bắt buộc của OAuth 2.0.

Ví dụ:

```text
09:00 ngày 01: AS cấp AT1 (10 phút) và RT1 (absolute 7 ngày; idle 24 giờ)
09:08 ngày 01: Client dùng RT1 xin AT2; nếu rotation bật, AS cấp RT2
09:08 ngày 01: RT1 chuyển thành CONSUMED
09:08 ngày 01: Inactivity deadline được cập nhật nếu chính sách cho phép
09:00 ngày 08: Grant/RT family đạt absolute deadline -> không refresh tiếp
```

**Rotation không có nghĩa phiên được gia hạn vô hạn.** Khi cấp RT2, AS nên bảo toàn giới hạn tuyệt đối của grant/family đã được chấp thuận, trừ khi có một quy trình cấp quyền mới thực sự hợp lệ. Không chuyển `expires_in` của access token thành hạn RT.

Các hệ thống nhạy cảm có thể áp dụng hạn ngắn hơn, yêu cầu xác thực lại theo rủi ro hoặc giới hạn số phiên/thiết bị. AS cần có cơ chế dọn bản ghi hết hạn mà vẫn giữ thông tin cần thiết để phát hiện replay trong khoảng thời gian phù hợp.

## 6. Bảo vệ refresh token: rotation và sender constraint

Đây là phần quyết định xem việc **cấp** refresh token cho public client có chấp nhận được hay không.

### 6.1. Refresh token rotation

Với rotation, mỗi lần client dùng RT hợp lệ, AS cấp RT mới và **vô hiệu hóa RT cũ**:

```text
AS cấp RT1 (ACTIVE)
Client: refresh(RT1) -> AS cấp AT2 + RT2
AS: RT1 = CONSUMED, RT2 = ACTIVE
Client: refresh(RT2) -> AS cấp AT3 + RT3
AS: RT2 = CONSUMED, RT3 = ACTIVE

Nếu có refresh(RT1) hoặc refresh(RT2) sau khi chúng đã CONSUMED:
  nghi ngờ replay -> từ chối, điều tra và xử lý token family theo chính sách.
```

AS lưu quan hệ giữa các RT trong **token family**. Khi thấy RT đã sử dụng bị gửi lần nữa, AS thường không thể xác định yêu cầu nào thuộc người dùng hợp lệ và yêu cầu nào thuộc kẻ tấn công. Vì vậy, phản ứng an toàn thường là **thu hồi RT đang hoạt động trong family** và yêu cầu cấp quyền lại.

Rotation **không ngăn được lượt sử dụng đầu tiên của RT bị đánh cắp**. Nó chủ yếu giúp phát hiện lượt sử dụng lại và giới hạn khả năng tiếp tục dùng token cũ. Vì thế, lưu trữ client và khả năng theo dõi bất thường vẫn quan trọng.

### 6.2. Sender-constrained refresh token

Trong cơ chế này, AS chỉ chấp nhận RT khi bên gọi chứng minh được quyền sở hữu khóa/chứng thư đã gắn với token, chẳng hạn DPoP hoặc mTLS khi được triển khai đúng theo giao thức. Việc kẻ tấn công chỉ có chuỗi RT mà không có khóa tương ứng sẽ khó sử dụng token hơn.

AS phải **xác minh bằng chứng sở hữu** trên mỗi lần làm mới, kiểm tra replay của bằng chứng nếu giao thức yêu cầu và kiểm tra ràng buộc đã lưu từ lúc cấp RT. Chỉ có `client_id` không chứng minh quyền sở hữu của một **public client**.

**Theo RFC 9700**, refresh token cấp cho public client cần sử dụng **rotation hoặc sender constraint** để phát hiện replay. AS có thể kết hợp cả hai. Cần xác định một chính sách bảo vệ cho từng loại client và triển khai đầy đủ trước khi cấp RT.

### 6.3. Tránh race condition và tự gây thu hồi

Một ứng dụng có nhiều request cùng nhận thấy AT hết hạn có thể gửi hai yêu cầu refresh với **cùng RT1**:

```text
Request A: refresh(RT1) -> thành công, nhận RT2
Request B: refresh(RT1) -> RT1 đã CONSUMED -> replay nghi ngờ
```

Hệ thống phải xử lý hai phía:

1. **Client:** dùng single-flight refresh (một yêu cầu làm mới cho mỗi phiên/grant); các request khác chờ kết quả và dùng AT mới.
2. **AS:** kiểm tra trạng thái `ACTIVE` và chuyển sang `CONSUMED` trong giao dịch nguyên tử hoặc compare-and-swap; không cho hai request đều nhận RT thay thế hợp lệ từ một RT cũ.
3. **Khi timeout:** client có thể không biết request đầu đã cấp RT2 hay chưa; không retry vô hạn cùng RT1. Một cơ chế xử lý request trùng nếu có phải được thiết kế rõ ràng để không vô hiệu hóa khả năng phát hiện replay.

Đặc biệt với nhiều instance AS, cần cơ chế dữ liệu nhất quán: một instance không được tiếp tục chấp nhận RT1 sau khi instance khác đã dùng RT1 để cấp RT2.

## 7. Làm mới sau khi đã được cấp: AS xác minh những gì?

Sau khi client giữ RT, nó gọi **refresh token grant**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token-RT1>&scope=orders%3Aread
```

Đây là request minh họa của **confidential client**. Public client tuân theo phương thức nhận diện và bảo vệ token được AS hỗ trợ, không dùng client secret giả định là bí mật.

AS cần kiểm tra:

1. Client được nhận diện/xác thực đúng loại và quyền truy cập token endpoint phù hợp.
2. RT tồn tại, thuộc đúng client, còn trạng thái được phép sử dụng và chưa hết hạn.
3. Authorization grant chưa bị thu hồi, consent và quyền trên tài nguyên vẫn còn phù hợp.
4. Nếu dùng sender constraint, proof khớp với ràng buộc đã lưu.
5. Nếu dùng rotation, RT chưa bị tiêu thụ; nếu đã tiêu thụ thì áp dụng chính sách replay.
6. Scope yêu cầu không vượt phạm vi grant; resource/audience xin cấp access token được cho phép.
7. Các chính sách khác như tài khoản bị khóa, hạn phiên hoặc thay đổi rủi ro được áp dụng theo hợp đồng hệ thống.

Một phản hồi khi rotation thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2-opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT2-new-random-value"
}
```

Authorization Server **có thể cấp RT mới hoặc không**, tùy chính sách của nhà cung cấp. Nếu AS bật rotation, client cần thay RT cũ bằng RT mới ngay sau khi nhận phản hồi thành công, theo cách lưu trữ nhất quán.

## 8. Giả mã phía Authorization Server: phát hành và rotation

Đoạn sau là **giả mã kiến trúc**, không phải đoạn mã có thể triển khai trực tiếp. Tên hàm và trạng thái chỉ có mục đích mô tả logic; thực tế phải bổ sung xác thực nguồn request, xử lý lỗi giao dịch, kiểm tra replay/sender constraint và lưu trữ an toàn.

### 8.1. Quyết định phát hành sau khi đổi authorization code

```text
exchange_authorization_code(request):
    client = authenticate_or_identify_client(request)
    grant = validate_and_consume_code_atomically(
        client,
        request.code,
        request.redirect_uri,
        request.code_verifier
    )

    permissions = evaluate_current_authorized_scopes_and_resources(grant)
    access_token = issue_opaque_access_token(
        client, grant, permissions, short_lifetime_policy
    )

    response = access_token_response(access_token)

    if should_issue_refresh_token(
        client_type=client.type,
        grant_type="authorization_code",
        user_session=grant.session,
        permissions=permissions,
        client_security_posture=client.security,
        risk_policy=current_risk_policy
    ):
        rt_secret = secure_random_token()
        save_refresh_token_record(
            token_hash=protected_hash(rt_secret),
            client_id=client.id,
            grant_id=grant.id,
            scope=permissions.scope,
            resources=permissions.resources,
            absolute_expiry=policy_absolute_expiry(grant),
            idle_expiry=policy_idle_expiry(grant),
            status="ACTIVE",
            sender_binding=client.sender_binding_if_any
        )
        response.refresh_token = rt_secret

    COMMIT_TOKEN_AND_GRANT_TRANSACTION
    return response
```

**Điểm cần lưu ý:** bước “consume authorization code” và việc lưu thông tin token/grant phải có cơ chế nhất quán; không trả thành công trước khi dữ liệu cấp token được commit. Nếu chính sách từ chối RT, vẫn có thể cấp access token nếu grant và client đáp ứng điều kiện.

### 8.2. Làm mới với refresh token rotation

```text
refresh(request):
    client = authenticate_or_identify_client(request)
    rt_hash = protected_hash(request.refresh_token)

    BEGIN TRANSACTION
        rt = lookup_and_lock(rt_hash)

        if rt is missing:
            ROLLBACK
            return invalid_grant

        if rt.status == "CONSUMED":
            revoke_active_refresh_tokens_in_family(rt.family_id)
            COMMIT
            audit_suspected_replay(rt.family_id)
            return invalid_grant

        if rt.status != "ACTIVE" or is_expired(rt):
            ROLLBACK
            return invalid_grant

        if rt.client_id != client.id or is_grant_revoked(rt.grant_id):
            ROLLBACK
            return invalid_grant

        if not verify_sender_binding_if_required(rt, request):
            ROLLBACK
            return invalid_grant

        permissions = enforce_grant_scope_and_resource_limits(
            rt.grant_id, request.scope, request.resource
        )
        if not permissions.allowed:
            ROLLBACK
            return invalid_scope_or_invalid_grant_per_policy

        next_rt_secret = secure_random_token()
        mark_consumed(rt)
        save_next_active_refresh_token(
            token_hash=protected_hash(next_rt_secret),
            family_id=rt.family_id,
            absolute_expiry=rt.absolute_expiry,
            permissions=permissions
        )
        next_at = issue_opaque_access_token(
            client, rt.grant_id, permissions, short_lifetime_policy
        )
    COMMIT

    return {access_token: next_at, refresh_token: next_rt_secret}
```

Giả mã trên minh họa **rotation** và lưu token family. Trong sản phẩm thực tế, kiểm tra client authentication phải theo giao thức; nếu xác thực client thất bại, AS có thể trả `invalid_client` thay vì `invalid_grant`. Cơ chế phát hiện RT bị tiêu thụ nên được lưu đủ lâu để còn khả năng nhận ra replay; đồng thời không lưu dữ liệu nhạy cảm quá mức cần thiết.

Đối với một yêu cầu refresh đã được AS commit thành công nhưng kết nối mất trước khi client nhận RT2, client có thể chỉ còn RT1 đã tiêu thụ. Đây là vấn đề **khả năng phục hồi sau lỗi** cần chính sách riêng: không được giải quyết bằng cách cho phép vô hạn số lần dùng lại RT1.

## 9. Thu hồi refresh token và mối liên hệ với opaque access token

AS nên hỗ trợ cơ chế kết thúc grant/phiên, thu hồi RT và các access token liên quan theo chính sách bảo mật. OAuth 2.0 Token Revocation (RFC 7009) mô tả revocation endpoint để client yêu cầu thu hồi token.

Ví dụ một client thu hồi refresh token:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-RT1>&token_type_hint=refresh_token
```

**Phân biệt hai hiệu ứng:**

- **RT bị thu hồi:** RT không còn dùng để cấp access token mới.
- **Access token đã phát hành:** có thể vẫn được API chấp nhận đến lúc hết hạn **trừ khi** AS đồng thời thu hồi nó và Resource Server kiểm tra được trạng thái thu hồi.

Với **opaque access token**, Resource Server có thể gọi introspection và nhận:

```json
{"active": false}
```

Nhưng khi API đã cache kết quả `active: true`, nó có thể tiếp tục dùng dữ liệu cũ đến khi TTL hết hạn. Chính sách “đăng xuất là vô hiệu hóa mọi API trong 5 giây” chỉ khả thi nếu AS và Resource Server đều hỗ trợ **đồng bộ thu hồi, giới hạn TTL cache và/hoặc invalidation chủ động** tương ứng.

Khi người dùng đổi mật khẩu hoặc bị khóa tại Identity Provider, AS cần quyết định liệu các grant/RT đã cấp có bị thu hồi hay không. **Thay đổi trạng thái tài khoản không mặc nhiên làm mọi token hết hiệu lực** nếu không có cơ chế liên kết trạng thái.

## 10. Phân biệt các lỗi khi cấp và sử dụng refresh token

| Tình huống | Điểm xử lý | Lỗi/hành vi thường gặp | Hướng xử lý |
|---|---|---|---|
| Client không được cấp RT theo chính sách khi đổi code | Token endpoint | Trả access token **không có trường** `refresh_token` | Client dùng AT đến hạn, cấp quyền lại khi cần |
| Authorization code hết hạn hoặc đã dùng | Token endpoint | `invalid_grant` | Không tiếp tục đổi bằng code cũ |
| Confidential client xác thực sai | Token endpoint | `invalid_client` | Sửa cấu hình/credential; không đánh đồng với người dùng bị khóa |
| RT không tồn tại, hết hạn hoặc bị thu hồi | Token endpoint | `invalid_grant` | Dừng refresh bằng token cũ; thực hiện lại luồng cấp quyền |
| RT đã CONSUMED do rotation | Token endpoint | Từ chối, điều tra replay và có thể thu hồi family | Client cần đăng nhập/cấp quyền lại theo chính sách |
| Yêu cầu scope vượt grant | Token endpoint | Từ chối, có thể `invalid_scope` theo ngữ cảnh | Không tự nâng quyền bằng refresh grant |
| Token endpoint timeout hoặc 5xx | Token endpoint/AS | Lỗi tạm thời, trạng thái giao dịch có thể chưa rõ | Retry giới hạn và xử lý RT đã tiêu thụ; không giả định token sai |
| AS cấp RT nhưng client ghi token thất bại | Client storage | Client không còn trạng thái RT đáng tin cậy | Xử lý phiên an toàn, tránh tiếp tục dùng RT cũ sau rotation |
| Resource Server nhận RT thay vì AT | Resource Server | Từ chối credential không đúng loại | Chỉ chấp nhận access token cho API |

**Lỗi dịch vụ không phải kết luận token không hợp lệ.** Trả `invalid_grant` cho mọi timeout hoặc 5xx sẽ khiến client xóa phiên hợp lệ và gây đăng nhập lại hàng loạt. Ngược lại, AS cũng không được cho phép một request refresh chưa được xác minh chỉ vì kho dữ liệu tạm không truy cập được.

## 11. Bảo mật client và kho lưu trữ refresh token

AS quyết định cấp RT dựa một phần vào cách client giữ credential:

| Môi trường | Khuyến nghị | Rủi ro còn lại |
|---|---|---|
| Server-side web/BFF | Giữ RT ở backend, bảo vệ bằng kiểm soát truy cập/mã hóa; trình duyệt giữ cookie phiên `HttpOnly`, `Secure`, `SameSite` theo chính sách | Lộ máy chủ hoặc session hijacking; vẫn cần chống CSRF/XSS |
| Native/mobile | Lưu RT trong Keychain/Keystore phù hợp; có cơ chế rotation hoặc sender constraint | Thiết bị bị chiếm quyền, bản sao lưu thiếu bảo vệ |
| SPA trong trình duyệt | Chỉ cấp RT nếu AS hỗ trợ chính sách bảo vệ phù hợp; cân nhắc BFF để giữ RT phía server | XSS có thể đọc hoặc sử dụng token trong ngữ cảnh trình duyệt |
| Backend service | Bảo vệ credential ở secret manager/kho dữ liệu giới hạn quyền; nếu dùng client credentials grant, thường không cần RT | Lộ thông tin xác thực client, log hoặc môi trường triển khai |

Các quy tắc chung:

1. Truyền RT qua **TLS**, không đưa lên URL, query string, thông báo lỗi hoặc telemetry.
2. Không ghi chuỗi RT thô vào application log, proxy log hoặc tracing. Dùng định danh phiên/token an toàn để liên kết sự kiện.
3. Tại AS, chỉ cấp cho client được phép và xác thực confidential client theo phương thức đã đăng ký.
4. Chống brute-force ở token endpoint bằng rate limiting và chính sách giám sát; RT phải đủ entropy để không thể đoán.
5. Xác định cơ chế xóa/revoke khi logout, gỡ quyền ứng dụng, khóa tài khoản hoặc phát hiện replay.
6. Chỉ giữ dữ liệu nhạy cảm ở client/AS trong thời gian cần cho phiên và chính sách kiểm toán.

## 12. Khả năng chịu lỗi và vận hành việc cấp refresh token

Authorization Server trở thành điểm kiểm soát việc cấp access token mới. Nếu token endpoint hoặc kho RT gặp sự cố, client có thể mất khả năng làm mới dù access token hiện tại vẫn còn hiệu lực.

**Các vấn đề vận hành quan trọng:**

- **Tính nhất quán trên nhiều instance:** mọi instance phải thấy trạng thái RT đã CONSUMED/REVOKED; không phát hành hai RT mới từ cùng token cũ do dữ liệu cập nhật chậm.
- **Atomic commit:** cập nhật token family và trạng thái grant phải thành công trước khi trả phản hồi phát hành token.
- **Timeout và retry có giới hạn:** tránh đợt refresh đồng loạt làm quá tải AS. Dùng backoff/jitter phù hợp ở client.
- **Tách sự cố dịch vụ với grant invalid:** lỗi 5xx/timeout không đồng nghĩa RT hết hạn. Server fail closed khi không thể xác minh, đồng thời trả mã lỗi dịch vụ phù hợp.
- **Quy trình khóa/thu hồi:** cập nhật kịp trạng thái phiên và quyền; phối hợp với cache introspection của Resource Server.
- **Quan sát rủi ro:** theo dõi tỷ lệ cấp RT, refresh success/failure, sự kiện replay, số token family bị vô hiệu, độ trễ token endpoint và rủi ro thiết bị.
- **Bảo vệ giám sát:** chỉ lưu metadata phù hợp; không xuất token thô vào metric, trace, log hoặc dashboard.

Một hệ thống thường có hai luồng cần giám sát riêng:

```mermaid
flowchart TD
    C[Client] -->|Refresh token grant| A[Authorization Server Token Endpoint]
    A -->|Kiểm tra RT, grant, rotation| D[Token/Grant Store]
    A -->|Opaque access token mới| C
    C -->|Bearer access token| R[Resource Server]
    R -->|Introspection access token| I[Authorization Server Introspection]
    I -->|Tra cứu trạng thái access token| D
    I -->|active, scope, audience, exp| R
```

**Đường refresh** chịu ảnh hưởng bởi chính sách cấp/đổi RT và tính nhất quán kho grant. **Đường introspection** chịu ảnh hưởng bởi cache, độ trễ mạng và khả năng AS cung cấp trạng thái access token. Khi AS lỗi, Resource Server chỉ dùng cache introspection **còn hạn theo chính sách**; không tự mở rộng TTL để duy trì truy cập nếu không còn bằng chứng hợp lệ.

## 13. Tình huống triển khai: Orders Portal

Một công ty có `Orders Portal` là ứng dụng web theo kiến trúc BFF, `Orders API` là Resource Server, và một Authorization Server phát hành opaque access token.

Chính sách ví dụ:

```text
Client:                orders-web (confidential client)
Grant:                 Authorization Code + PKCE
Audience:              orders-api
Scope:                 orders:read
Access token lifetime: 10 phút
RT absolute lifetime:  7 ngày
RT inactivity limit:   24 giờ
Refresh protection:    rotation
```

| Mốc/tình huống | AS thực hiện | Kết quả client/API |
|---|---|---|
| 09:00: Người dùng đăng nhập và chấp thuận quyền | Xác minh code, client, PKCE và grant; cấp AT1 + RT1 | BFF lưu RT1 ở server, gọi API bằng AT1 |
| 09:09: AT1 sắp hết hạn | AS chấp nhận RT1, cấp AT2 + RT2; RT1 chuyển CONSUMED | BFF lưu RT2 nguyên tử, dùng AT2 |
| 09:10: Một request vô tình dùng RT1 | AS nhận thấy RT1 đã CONSUMED | Từ chối và xử lý token family theo chính sách replay |
| 10:00: Quản trị viên thu hồi quyền truy cập | AS thu hồi grant và các token liên quan theo chính sách | Không refresh tiếp; API phản ánh trạng thái AT theo introspection và TTL |
| 10:01: Token endpoint không khả dụng | AS không thể cấp token | BFF chỉ dùng AT còn hiệu lực nếu có, không tự tạo access token |
| Ngày thứ 8: RT đạt hạn tuyệt đối | AS từ chối refresh | Client yêu cầu người dùng thực hiện lại luồng cấp quyền |

Các con số chỉ nhằm minh họa. Nếu sản phẩm yêu cầu thu hồi trong tối đa vài giây, cần ràng buộc mục tiêu vào **cập nhật grant**, **thu hồi access token** và **TTL/invalidation của introspection cache**, không chỉ đặt TTL của RT.

## 14. Checklist kiểm tra hệ thống cấp refresh token

### Phát hành

1. Client/grant nào được phép nhận RT? Có trường hợp AS trả AT nhưng không cấp RT hay không?
2. Với Authorization Code, AS đã kiểm tra code dùng một lần, client, redirect URI và PKCE chưa?
3. RT có gắn đúng client, grant, subject/phiên, scope và resources không?
4. Token được sinh bằng CSPRNG đủ entropy và lưu an toàn theo chính sách chưa?

### Chống đánh cắp và thu hồi

5. Public client có rotation hoặc sender-constrained RT đúng yêu cầu RFC 9700 chưa?
6. Việc tiêu thụ RT cũ và cấp RT mới có nguyên tử trên mọi instance AS không?
7. Hệ thống có nhận diện việc dùng lại RT đã CONSUMED và xử lý token family không?
8. Có absolute expiry, inactivity expiry và chính sách xác thực lại rõ ràng không?
9. Thu hồi grant, đăng xuất, khóa tài khoản và phát hiện rủi ro có làm RT ngừng hoạt động theo kỳ vọng không?

### Quyền và vận hành

10. Refresh grant có ngăn cấp scope/audience vượt grant không?
11. Client có lưu RT đúng môi trường, thay RT mới nguyên tử và dùng single-flight refresh không?
12. Token endpoint có phân biệt `invalid_grant`, `invalid_client`, lỗi mạng/5xx và trả response không cache không?
13. API chỉ tiếp nhận access token, kiểm tra opaque AT qua introspection và kiểm tra scope/audience/quyền nghiệp vụ không?
14. Đã đo độ trễ thu hồi, ảnh hưởng cache introspection và tỷ lệ replay khi lưu lượng lớn chưa?

## 15. Những hiểu lầm thường gặp

**“Authorization Server bắt buộc cấp refresh token cùng access token.”** Sai. Refresh token là tùy chọn, phụ thuộc client, grant, consent và chính sách rủi ro.

**“Thêm `offline_access` là chắc chắn được cấp refresh token.”** Sai. Đây là một tín hiệu liên quan tới OIDC và còn phụ thuộc chính sách OpenID Provider, consent và loại client.

**“`expires_in` trong token response là hạn của refresh token.”** Sai. Theo phản hồi OAuth 2.0 thông dụng, `expires_in` mô tả hạn access token.

**“Public client có `client_id` thì coi như đã bảo mật refresh token.”** Sai. `client_id` không phải secret. Public client cần rotation hoặc sender constraint để xử lý rủi ro replay.

**“Rotation hoàn toàn ngăn được RT bị đánh cắp.”** Sai. Rotation giúp nhận diện việc sử dụng lại và giảm thời gian sử dụng token cũ; kẻ tấn công vẫn có thể sử dụng RT bị lộ trước khi client hợp lệ kịp dùng.

**“Thu hồi RT là mọi access token đã cấp lập tức vô hiệu.”** Sai. Cần chính sách thu hồi access token và xử lý cache introspection; token cũ có thể vẫn hợp lệ một khoảng thời gian.

**“Authorization Server xác minh RT thay cho Resource Server xác minh AT.”** Sai. AS xử lý refresh grant ở token endpoint; Resource Server vẫn có trách nhiệm xác minh access token và quyền truy cập từng API.

## 16. Kết luận

**Cấp refresh token** là một quyết định bảo mật của Authorization Server, không chỉ là thao tác trả thêm một chuỗi ký tự trong token response. AS cần lựa chọn client/grant phù hợp, giới hạn scope và audience, đặt thời hạn, phát hành token khó đoán và áp dụng **rotation hoặc sender constraint** theo mô hình đe dọa, đặc biệt đối với public client.

Trong kiến trúc dùng **opaque access token**, việc cấp và làm mới RT quyết định **client có thể tiếp tục xin access token hay không**; còn **introspection tại Resource Server** quyết định **access token đang được sử dụng còn hợp lệ hay không**. Muốn bảo vệ phiên và thu hồi quyền đúng kỳ vọng, cần kết nối chính sách phát hành/thu hồi RT, quyền của authorization grant, trạng thái access token, TTL cache và khả năng chịu lỗi của Authorization Server.

**Tài liệu chuẩn để tra cứu:** RFC 6749 (OAuth 2.0, đặc biệt các phần 1.5, 4.1, 5 và 6), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7636 (PKCE), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice) và OpenID Connect Core (offline access).
