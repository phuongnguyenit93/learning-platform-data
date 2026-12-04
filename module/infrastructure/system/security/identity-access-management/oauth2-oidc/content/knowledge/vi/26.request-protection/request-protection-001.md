# Pushed Authorization Requests và đẩy yêu cầu qua kênh sau

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Bảo vệ yêu cầu**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong OAuth 2.0, authorization request thường được gửi qua browser đến Authorization Endpoint bằng query parameters. Khi request có nhiều tham số, URL có thể rất dài; một số thông tin về quyền, tài nguyên hoặc ngữ cảnh có thể xuất hiện trong browser history, proxy log, telemetry hoặc header `Referer`. Ngoài ra, các tham số nằm ở front-channel có thể bị sửa đổi hoặc thay thế nếu client và Authorization Server không ràng buộc giao dịch chặt chẽ.

**Pushed Authorization Requests (PAR)** theo RFC 9126 cho phép client gửi toàn bộ payload của authorization request trực tiếp đến Pushed Authorization Request Endpoint của Authorization Server qua back-channel. Server xác thực client, kiểm tra request và trả về một `request_uri` tham chiếu đến request đã lưu. Sau đó client chỉ chuyển `client_id` và `request_uri` qua browser đến Authorization Endpoint.

PAR giúp đưa phần lớn tham số authorization ra khỏi front-channel, cho phép Authorization Server xác thực và kiểm tra request trước khi người dùng được chuyển đến màn hình đăng nhập/consent. PAR không thay thế PKCE, `state`, `nonce`, kiểm tra redirect URI hoặc xác minh token; nó bổ sung một lớp bảo vệ cho quá trình gửi authorization request.

Sau bài học, người học có thể:

- Mô tả luồng PAR từ back-channel POST đến Authorization Endpoint.
- Phân biệt PAR với authorization request truyền trực tiếp qua browser và với JWT-Secured Authorization Request (JAR).
- Đọc phản hồi `request_uri`/`expires_in` và hiểu ràng buộc client, thời hạn, entropy và tính dùng một lần.
- Nhận diện metadata báo khả năng và yêu cầu bắt buộc dùng PAR.
- Kết hợp PAR với client authentication, PKCE, `state`, `nonce` và redirect URI đã đăng ký.
- Xử lý lỗi, request URI hết hạn/replay và các tình huống fallback an toàn.

## PAR giải quyết vấn đề gì?

Trong luồng thông thường, client điều hướng browser đến Authorization Endpoint với các tham số như `response_type`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce` và PKCE challenge. Các tham số này được đưa vào URL hoặc form front-channel.

PAR thay đổi cách gửi payload:

1. Client gửi authorization request đến PAR Endpoint qua kết nối back-channel trực tiếp với Authorization Server.
2. Authorization Server xác thực client theo phương thức đã đăng ký và kiểm tra các tham số có thể xác minh tại thời điểm này.
3. Nếu chấp nhận, server lưu request và trả `request_uri` ngẫu nhiên, có thời hạn.
4. Client điều hướng browser đến Authorization Endpoint với `client_id` và `request_uri`.
5. Authorization Server tra cứu request đã lưu, kiểm tra lại các điều kiện cần thiết, rồi thực hiện quy trình authorization thông thường.

```mermaid
sequenceDiagram
    participant C as OAuth Client / RP
    participant AS as Authorization Server
    participant U as Browser / User Agent
    participant E as End-User
    C->>AS: POST PAR endpoint: authorization parameters
    Note over C,AS: Back-channel qua TLS; client authentication theo registration
    AS->>AS: Authenticate client và validate request
    AS->>AS: Lưu payload, tạo request_uri có entropy cao
    AS-->>C: 201 Created: request_uri + expires_in
    C->>U: Redirect đến Authorization Endpoint với client_id + request_uri
    U->>AS: GET /authorize?client_id=...&request_uri=...
    AS->>AS: Lấy request đã lưu, kiểm tra binding/expiry/policy
    AS->>E: Login và consent nếu cần
    E-->>AS: Hoàn tất xác thực/consent
    AS-->>U: Redirect về callback với code hoặc error
    U->>C: Callback
    C->>AS: Token request theo Authorization Code Flow
    AS-->>C: Token response
```

Browser chỉ mang một tham chiếu ngắn thay vì toàn bộ authorization payload. Payload được gửi và lưu tại Authorization Server theo cách triển khai của server; RFC không yêu cầu `request_uri` phải là một URL công khai có thể tải nội dung request.

## Gửi request đến PAR Endpoint

Client lấy URL PAR Endpoint từ Authorization Server Metadata, thông qua issuer/discovery đã tin cậy hoặc cấu hình quản trị. Metadata dùng trường `pushed_authorization_request_endpoint` để công bố endpoint.

Client gửi các tham số authorization request bằng HTTP POST, thường dùng `application/x-www-form-urlencoded`. Một bộ tham số điển hình gồm:

- `client_id`.
- `response_type=code`.
- `redirect_uri` đã đăng ký.
- `scope`, ví dụ `openid profile`.
- `state` ngẫu nhiên.
- `nonce` nếu là OIDC.
- `code_challenge` và `code_challenge_method=S256` nếu dùng PKCE.
- Các tham số mở rộng phù hợp với authorization endpoint, ví dụ `resource`, `acr_values` hoặc yêu cầu giao dịch theo profile.

Ví dụ request minh họa:

```http
POST /par HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

client_id=web-client&response_type=code&redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&scope=openid%20profile&state=st-7f91&nonce=no-82a1&code_challenge=challenge-value&code_challenge_method=S256
```

Ví dụ trên minh họa confidential client xác thực bằng HTTP Basic. Phương thức xác thực thực tế phải theo client registration và policy của Authorization Server. Nếu client dùng `private_key_jwt`, mTLS hoặc phương thức khác, request phải mang thành phần xác thực tương ứng theo chuẩn của phương thức đó.

`request_uri` là tham số do Authorization Server trả về, không phải tham số client gửi trong PAR request. RFC 9126 yêu cầu server từ chối PAR request nếu client tự gửi `request_uri` trong payload.

### Client authentication và public client

Authorization Server xử lý xác thực client tại PAR Endpoint theo cách áp dụng cho Token Endpoint và registration. Confidential client dùng phương thức đã đăng ký như `client_secret_basic`, `private_key_jwt` hoặc mTLS.

Public client không thể giữ một client secret tĩnh an toàn trong browser/mobile binary. Không nhúng secret giả định là bí mật vào SPA hoặc ứng dụng phân phối rộng. Authorization Server nhận diện public client theo registration và `client_id`; `client_id` là định danh, không phải bằng chứng bí mật. PKCE vẫn cần để ràng buộc authorization code với giao dịch ban đầu.

PAR không biến public client thành confidential client. Việc payload được gửi qua back-channel không thay đổi khả năng client giữ credential bí mật.

### Kiểm tra sớm tại Authorization Server

Authorization Server phải xử lý PAR request như một authorization request, bao gồm xác thực client và kiểm tra các tham số có thể xác minh. Ví dụ:

- `redirect_uri` khớp với URI đã đăng ký hoặc quy tắc được cho phép.
- Client được phép dùng grant/response type tương ứng.
- Scope được client yêu cầu nằm trong quyền client có thể xin.
- Các tham số bắt buộc và quan hệ giữa chúng hợp lệ.
- Client authentication khớp với client registration.

Server có thể hoãn một số kiểm tra chưa thể thực hiện trước khi người dùng tương tác, nhưng phải thực hiện chúng khi xử lý authorization request tại Authorization Endpoint. PAR không cho phép bỏ qua validation chỉ vì request đã được đẩy trước đó.

## Phản hồi `request_uri` và thời hạn

Khi request được chấp nhận, Authorization Server trả HTTP `201 Created` với JSON body gồm `request_uri` và `expires_in`.

Ví dụ:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Cache-Control: no-cache, no-store

{
  "request_uri": "urn:ietf:params:oauth:request_uri:6esc_11ACC5bwc014eY22c",
  "expires_in": 90
}
```

Ý nghĩa:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `request_uri` | Tham chiếu đến payload authorization request đã được lưu | Client đưa nguyên giá trị này vào authorization request tiếp theo. |
| `expires_in` | Thời gian sống của request URI tính bằng giây | Client phải bắt đầu luồng authorization trước khi URI hết hạn. |

Request URI phải chứa thành phần ngẫu nhiên mật mã đủ mạnh để không thể đoán hợp lý; nó phải được ràng buộc với client đã gửi PAR request. Thời hạn do Authorization Server quyết định và thường ngắn. Giá trị ví dụ 90 giây không phải hằng số bắt buộc.

Request URI là tham chiếu có năng lực sử dụng cho authorization request. Không công khai hoặc ghi nó vào log không cần thiết. Không tự sửa, tự tạo hoặc tái sử dụng request URI cho một transaction khác.

### Tính dùng một lần và reload browser

Client phải chỉ sử dụng mỗi `request_uri` một lần. Authorization Server nên coi request URI là one-time use; server có thể cho phép một số request trùng do người dùng reload/refresh browser theo cách triển khai. Request URI đã hết hạn phải bị từ chối.

Điều này tạo ra một tình huống vận hành cần xử lý: nếu browser reload sau khi request URI đã được tiêu thụ, authorization có thể không tiếp tục được. Client nên khởi tạo PAR request mới với transaction mới thay vì cố tái sử dụng URI cũ. Server có thể hỗ trợ duplicate request trong giới hạn an toàn, nhưng client không được dựa vào hành vi đó như bảo đảm giao thức.

## Chuyển browser đến Authorization Endpoint

Sau khi nhận `request_uri`, client tạo authorization request front-channel ngắn:

```http
GET /authorize?client_id=web-client&request_uri=urn%3Aietf%3Aparams%3Aoauth%3Arequest_uri%3A6esc_11ACC5bwc014eY22c HTTP/1.1
Host: identity.example
```

Browser chỉ mang `client_id` và `request_uri` cần thiết để Authorization Server tìm payload. Client không gửi lại các tham số như scope, redirect URI, state hoặc PKCE challenge nếu chúng đã nằm trong pushed request; server lấy các giá trị từ request đã lưu và áp dụng quy tắc xử lý PAR.

Authorization Server phải xác minh request phát sinh từ PAR như một authorization request bình thường. Server có thể bỏ qua kiểm tra đã thực hiện trước đó nếu chứng minh được request và policy không thay đổi theo cách ảnh hưởng đến kết quả; các kiểm tra còn lại vẫn phải được thực hiện.

### Bắt buộc dùng PAR

Authorization Server có thể yêu cầu PAR là cách duy nhất để client gửi authorization request. Metadata `require_pushed_authorization_requests` cho biết server chỉ chấp nhận authorization request payload được chuyển qua PAR. Client registration cũng có thể có metadata cùng tên để chỉ ra client bắt buộc dùng PAR.

Nếu server yêu cầu PAR, request đến Authorization Endpoint thiếu `request_uri` hợp lệ có thể bị từ chối với `invalid_request`. Client phải đọc metadata và cấu hình registration, không tự giả định PAR luôn là tùy chọn hoặc luôn bắt buộc.

## PAR khác gì JAR?

PAR và JWT-Secured Authorization Request (JAR, RFC 9101) liên quan nhưng không đồng nghĩa:

| Khía cạnh | PAR | JAR |
|---|---|---|
| Cách chuyển request | Client POST payload trực tiếp đến PAR Endpoint; server trả `request_uri` | Client đóng gói authorization parameters trong Request Object JWT. |
| Bảo vệ chính | Đẩy payload qua back-channel và giữ request tại Authorization Server, giảm dữ liệu ở front-channel | Chữ ký và tùy chọn mã hóa Request Object để bảo vệ tính toàn vẹn/riêng tư theo cấu hình. |
| Vai trò `request_uri` | Tham chiếu đến request đã được đẩy/lưu tại Authorization Server | Có thể tham chiếu đến Request Object theo cơ chế JAR; không nhất thiết là PAR. |
| Có thể kết hợp? | Có | PAR có thể nhận tham số `request` chứa Request Object theo JAR. |

PAR cơ bản không tự tạo chữ ký mật mã cho authorization request. Nó dùng kênh back-channel được bảo vệ bằng TLS và client authentication, rồi lưu payload tại server. Nếu cần bằng chứng mật mã về nguồn gốc/nội dung Request Object, client có thể kết hợp JAR với PAR.

### Kết hợp PAR và JAR

Khi dùng tham số `request` theo JAR trong PAR request, các authorization parameters được đặt trong JWT Request Object. Request Object phải được xử lý theo quy tắc JAR, bao gồm xác minh chữ ký và giải mã nếu có. Tham số phục vụ client authentication vẫn được gửi trực tiếp theo phương thức xác thực đã đăng ký.

Authorization Server cần kiểm tra client đã xác thực có khớp với `client_id` trong Request Object hay không. Không được dùng một Request Object hợp lệ về chữ ký nhưng thuộc client khác.

Kết hợp PAR và JAR phù hợp khi cần cả việc tránh đưa payload lớn/nhạy cảm qua browser lẫn tính toàn vẹn mật mã của Request Object. Tuy nhiên, cấu hình phức tạp hơn và hai bên phải thống nhất thuật toán, khóa, issuer/audience và quy trình rotation.

## Kết hợp PAR với PKCE, state và nonce

PAR giảm khả năng payload bị sửa ở front-channel, nhưng client vẫn phải ràng buộc authorization response với transaction ban đầu.

- **PKCE**: tạo `code_verifier` ngẫu nhiên, gửi `code_challenge` trong PAR request và dùng verifier khi đổi authorization code. Điều này giúp chống code interception và request URI swapping.
- **`state`**: tạo giá trị ngẫu nhiên, lưu cùng browser/session transaction và kiểm tra tại callback. Nó giúp ràng buộc response với request do client khởi tạo và chống CSRF theo mô hình OAuth.
- **`nonce`**: với OIDC, gửi nonce trong PAR request và kiểm tra nonce trong ID Token để ràng buộc kết quả xác thực với authentication request.
- **Redirect URI**: dùng URI đã đăng ký chính xác và xác minh lại ở authorization processing/callback.
- **Issuer binding**: nếu hỗ trợ nhiều Authorization Server/OP, xác định issuer của transaction và kiểm tra response để ngăn authorization server mix-up.

RFC 9126 nêu nguy cơ request URI bị thay thế giữa các giao dịch. Ví dụ, attacker thay URI của một yêu cầu assurance cao bằng URI của một yêu cầu assurance thấp. PKCE, `state` duy nhất hoặc OIDC `nonce` trong pushed request giúp ràng buộc transaction và ngăn việc tráo đổi này.

PAR không làm cho `state`, `nonce` hoặc PKCE trở nên thừa. Các giá trị phải được tạo riêng cho mỗi transaction và không tái sử dụng giữa các lần đăng nhập.

## Metadata và khả năng tương thích

Authorization Server Metadata có thể công bố:

| Metadata | Ý nghĩa |
|---|---|
| `pushed_authorization_request_endpoint` | URL của PAR Endpoint. Sự hiện diện cho biết client có thể dùng PAR. |
| `require_pushed_authorization_requests` | Boolean cho biết server chỉ chấp nhận authorization request payload qua PAR; nếu bỏ trống, mặc định là `false`. |

Client metadata cũng có thể dùng `require_pushed_authorization_requests` để thể hiện client chỉ được phép khởi tạo authorization request bằng PAR. Client nên kiểm tra metadata từ issuer đã xác minh và cấu hình registration trước khi triển khai.

Nếu không có `pushed_authorization_request_endpoint`, client không thể giả định endpoint `/par` tồn tại bằng cách tự ghép URL. Hãy dùng metadata/cấu hình được nhà cung cấp công bố.

## Client assertion và audience của PAR Endpoint

Confidential client có thể dùng JWT client assertion để xác thực tại PAR Endpoint. Audience của assertion phải chỉ rõ Authorization Server nhận assertion, không dùng một giá trị mơ hồ có thể được diễn giải cho nhiều endpoint.

RFC 10070 (cập nhật RFC 9126) quy định `aud` của JWT client authentication assertion phải là duy nhất issuer identifier URL của Authorization Server theo metadata đã xác minh; Authorization Server phải từ chối assertion không có đúng issuer identifier đó là giá trị audience duy nhất. JWT client authentication assertion cũng nên dùng explicit type `client-authentication+jwt` hoặc type cụ thể hơn theo profile. Khi triển khai `private_key_jwt`/`client_secret_jwt` tại PAR Endpoint, cần tuân theo cập nhật này cùng các yêu cầu client authentication hiện hành.

Không tái sử dụng JWT assertion cho nhiều endpoint hoặc nhiều Authorization Server. Tạo assertion ngắn hạn, kiểm tra `exp`, `jti`, chữ ký, issuer/client và audience đúng theo profile.

## Xử lý lỗi và tình huống bất thường

| Tình huống | Nguyên nhân có thể | Hành vi client/AS |
|---|---|---|
| PAR trả `invalid_client` | Client authentication không hợp lệ hoặc client không được nhận diện | Kiểm tra registration/credential; không hạ cấp sang phương thức yếu hơn. |
| PAR trả `invalid_request` | Thiếu/thừa tham số, định dạng sai hoặc client gửi `request_uri` trong PAR payload | Sửa request theo profile; tạo transaction mới. |
| PAR trả `unauthorized_client` | Client không được phép dùng grant/response type hoặc policy tương ứng | Dừng flow và yêu cầu quản trị client/policy. |
| PAR trả `invalid_scope` | Scope không hợp lệ hoặc vượt quyền client được phép yêu cầu | Thu hẹp scope hoặc xin phê duyệt cấu hình mới. |
| Authorization Endpoint báo request URI hết hạn | `expires_in` đã qua hoặc request URI không còn hợp lệ | Tạo PAR request mới; không tái sử dụng URI cũ. |
| Authorization Endpoint từ chối vì bắt buộc PAR | Client gửi authorization request trực tiếp không có `request_uri` | Đọc metadata, gửi PAR rồi điều hướng lại. |
| Browser reload và URI đã được tiêu thụ | Server áp dụng one-time use | Tạo transaction/PAR request mới nếu không có cơ chế duplicate được hỗ trợ. |
| `request_uri` thuộc client khác | URI bị tráo hoặc client binding không khớp | AS từ chối; client không được dùng URI lấy từ transaction khác. |
| JWT client assertion có `aud` sai | Assertion nhắm sai endpoint/issuer hoặc theo quy tắc cũ | Tạo assertion mới với issuer identifier duy nhất theo RFC 10070. |

Không fallback sang authorization request front-channel trực tiếp nếu client registration hoặc server policy yêu cầu PAR. Nếu PAR endpoint tạm thời không khả dụng, báo lỗi có kiểm soát, retry giới hạn với backoff nếu phù hợp hoặc dừng flow; không đưa payload nhạy cảm lên URL để “cứu” giao dịch.

## Các lưu ý bảo mật

### Chống request URI guessing và replay

- Request URI phải có entropy mật mã cao và không thể đoán thực tế.
- Authorization Server phải ràng buộc request URI với client đã gửi PAR request.
- Client chỉ dùng URI một lần; server nên xử lý one-time use và phải từ chối URI hết hạn.
- Không log request URI đầy đủ nếu log không cần thiết; coi nó là tham chiếu nhạy cảm trong thời gian hiệu lực.
- Kiểm tra `state`, PKCE và `nonce` để ràng buộc response với đúng transaction.

### Chống open redirect

PAR cho phép Authorization Server xác thực client và kiểm tra redirect URI sớm hơn, nhưng không loại bỏ open redirect. Server chỉ nên chấp nhận redirect URI đã đăng ký theo quy tắc chính xác. Việc thêm redirect URI mới qua pushed request phải được giới hạn cho client đã xác thực và tuân theo policy quản trị.

### Chống thay đổi policy giữa lúc push và lúc authorize

Client policy có thể thay đổi sau khi PAR được chấp nhận nhưng trước khi browser sử dụng `request_uri`. Authorization Server cần kiểm tra lại policy liên quan khi xử lý authorization request, hoặc chứng minh rằng request/policy không thay đổi theo cách ảnh hưởng đến kết quả. Không dựa vào một lần kiểm tra cũ nếu trạng thái client đã thay đổi.

### Bảo vệ dữ liệu trong log và telemetry

PAR giảm dữ liệu authorization xuất hiện trong browser URL, nhưng payload vẫn tồn tại tại client và Authorization Server. Cần:

- Dùng TLS cho back-channel.
- Không log access token, client secret, private key, PKCE verifier hoặc toàn bộ request payload có dữ liệu nhạy cảm.
- Bảo vệ `request_uri`, state và nonce khỏi bị thu thập không cần thiết.
- Giới hạn retention của request đã lưu theo `expires_in` và yêu cầu vận hành.
- Ghi audit bằng client ID, transaction ID và reason code đã làm sạch thay vì credential.

## Ví dụ tổng hợp

Một ngân hàng cung cấp ứng dụng web thanh toán. Authorization request cần `openid`, scope giao dịch, PKCE, nonce và yêu cầu mức xác thực cao. Authorization Server yêu cầu client sử dụng PAR.

1. Backend của ứng dụng tạo `state`, `nonce`, `code_verifier` và `code_challenge` riêng cho transaction.
2. Backend gửi authorization payload đến `pushed_authorization_request_endpoint` qua HTTPS. Client xác thực bằng `private_key_jwt` đã đăng ký.
3. Authorization Server xác minh client assertion, kiểm tra `aud` theo issuer identifier duy nhất, kiểm tra redirect URI, response type, scope và các tham số policy.
4. Server lưu request, ràng buộc với client và trả `request_uri` có entropy cao cùng `expires_in` ngắn.
5. Backend điều hướng browser đến Authorization Endpoint chỉ với `client_id` và `request_uri`.
6. Authorization Server lấy request đã lưu, xác minh request URI còn hạn/đúng client và áp dụng policy hiện tại; sau đó hiển thị đăng nhập/consent hoặc step-up authentication.
7. OP trả authorization code về redirect URI đã đăng ký. Backend kiểm tra state, đổi code với PKCE verifier và xác minh ID Token, bao gồm nonce, issuer, audience và các claim cần thiết.
8. Nếu browser reload khiến request URI đã hết hạn hoặc bị tiêu thụ, ứng dụng tạo transaction mới và thực hiện PAR mới. Nó không tái sử dụng URI cũ hoặc bỏ qua yêu cầu PAR.

Với cấu hình này, các tham số authorization chính không phải đi qua browser dưới dạng URL dài. Authorization Server kiểm tra request trước khi người dùng tương tác, trong khi PKCE/state/nonce tiếp tục bảo vệ giao dịch và callback.

## Nguyên tắc ghi nhớ

- PAR theo RFC 9126 đẩy authorization request qua back-channel POST đến PAR Endpoint và nhận `request_uri` để browser dùng ở Authorization Endpoint.
- Authorization Server xác thực client và kiểm tra request sớm; các kiểm tra chưa thể thực hiện phải được hoàn tất khi xử lý authorization request.
- Response thành công thường là HTTP 201 với `request_uri` và `expires_in`; URI phải ngẫu nhiên, gắn với client, có thời hạn và client chỉ dùng một lần.
- `request_uri` là tham chiếu đến request đã lưu, không phải authorization code, access token hoặc URL để client tự tải payload.
- `pushed_authorization_request_endpoint` công bố khả năng PAR; `require_pushed_authorization_requests` cho biết PAR có bắt buộc hay không.
- PAR khác JAR nhưng có thể kết hợp: PAR chuyển payload qua back-channel; JAR cung cấp Request Object JWT có chữ ký và tùy chọn mã hóa.
- PAR không thay PKCE, `state`, `nonce`, redirect URI validation, issuer binding hoặc token validation.
- Không tái sử dụng request URI, không chấp nhận URI hết hạn hoặc URI thuộc client khác; tránh fallback front-channel khi policy yêu cầu PAR.
- Với JWT client assertion tại PAR Endpoint, áp dụng audience issuer identifier duy nhất theo cập nhật RFC 10070.

## Tài liệu tham khảo

- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126.html)
- [RFC 10070 — Updates to OAuth 2.0 JWT Client Authentication and Assertion-Based Authorization Grants](https://www.rfc-editor.org/rfc/rfc10070.html)
- [RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101.html)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
