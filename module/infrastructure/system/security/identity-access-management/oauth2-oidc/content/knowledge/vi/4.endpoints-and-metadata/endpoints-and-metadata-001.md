# Authorization endpoint, token endpoint và resource endpoint

OAuth 2.0 và OpenID Connect (OIDC) chia một quy trình đăng nhập và cấp quyền thành nhiều điểm giao tiếp. Ba điểm quan trọng nhất là **authorization endpoint**, **token endpoint** và **resource endpoint**. Mỗi endpoint phục vụ một vai trò khác nhau: nơi người dùng tương tác và chấp thuận yêu cầu, nơi client đổi mã ủy quyền lấy token, và nơi API dùng token để bảo vệ dữ liệu hoặc chức năng.

Trong kiến trúc điển hình, authorization server phát hành token; OpenID Provider (OP) cung cấp thêm chức năng xác thực OIDC; client là ứng dụng yêu cầu quyền; resource server cung cấp API được bảo vệ. Các vai trò có thể được triển khai trên cùng một nền tảng hoặc nhiều dịch vụ khác nhau. `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` tập trung vào cách các endpoint phối hợp để hỗ trợ ủy quyền OAuth 2.0 và xác thực OIDC cho ứng dụng web, mobile và dịch vụ. Các khái niệm ở đây áp dụng ở mức giao thức, không phụ thuộc một ngôn ngữ hay framework cụ thể.

## Bức tranh tổng thể

| Endpoint | Thành phần sở hữu | Ai thường gọi? | Mục đích |
|---|---|---|---|
| Authorization endpoint | Authorization server / OP | Trình duyệt của người dùng được client chuyển hướng đến | Nhận yêu cầu ủy quyền, xác thực người dùng khi cần, xử lý consent và trả kết quả qua redirect URI |
| Token endpoint | Authorization server / OP | Client gọi trực tiếp qua kênh back-channel HTTPS | Kiểm tra grant và client, đổi authorization code hoặc refresh token để cấp token |
| Resource endpoint | Resource server | Client gọi API qua HTTPS | Kiểm tra access token và quyền trên tài nguyên rồi trả dữ liệu hoặc từ chối |

OAuth 2.0 không quy định một URL chung cho mọi nhà cung cấp. Mỗi authorization server và resource server công bố endpoint theo cấu hình của mình. Client cần lấy các URL từ cấu hình đáng tin cậy hoặc metadata đã xác minh, thay vì tự đoán đường dẫn như `/authorize` hay `/token`.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization server / OP
    participant RS as Resource server
    U->>C: Bắt đầu tính năng cần quyền
    C-->>U: Chuyển hướng đến authorization endpoint
    U->>AS: Authorization request
    AS->>U: Xác thực và hiển thị consent khi cần
    U->>AS: Chấp thuận hoặc từ chối
    AS-->>U: Redirect về client với authorization code hoặc lỗi
    U-->>C: Chuyển kết quả về redirect URI
    C->>AS: Gửi code đến token endpoint qua HTTPS
    AS-->>C: Access token và, nếu là OIDC, ID token
    C->>RS: Gọi resource endpoint kèm access token
    RS->>RS: Xác minh token và quyền truy cập
    RS-->>C: Trả dữ liệu hoặc từ chối
```

Sơ đồ thể hiện Authorization Code Flow ở mức khái quát. Trong triển khai hiện đại, client nên dùng PKCE; với OIDC, yêu cầu xác thực còn có scope `openid` và thường có `nonce`. Token được gửi trực tiếp từ token endpoint về client, không đi qua trình duyệt trong bước đổi code.

## Authorization endpoint: bắt đầu yêu cầu ủy quyền

Authorization endpoint nhận yêu cầu qua user-agent, thường là trình duyệt hệ thống. Client chuyển hướng người dùng đến endpoint này để authorization server có thể xác thực người dùng, áp dụng chính sách và xin consent khi cần. Endpoint không phải nơi client gửi mật khẩu người dùng hoặc nơi API lấy token để xác thực request.

Một Authorization Code request thường chứa các tham số sau:

| Tham số | Ý nghĩa |
|---|---|
| `response_type=code` | Yêu cầu authorization code để đổi ở token endpoint |
| `client_id` | Định danh client đã đăng ký |
| `redirect_uri` | Địa chỉ callback đã đăng ký để trả kết quả về client |
| `scope` | Các quyền client yêu cầu; với OIDC phải bao gồm `openid` |
| `state` | Giá trị ngẫu nhiên do client tạo để ràng buộc phản hồi với giao dịch đã khởi tạo và chống CSRF |
| `code_challenge` | Giá trị dẫn xuất từ PKCE code verifier |
| `code_challenge_method=S256` | Chỉ ra phép biến đổi SHA-256 được dùng cho PKCE |
| `nonce` | Giá trị client gửi trong yêu cầu OIDC để ràng buộc ID token với lần xác thực này |

Ví dụ dưới đây minh họa cấu trúc URL, không phải endpoint dùng chung cho mọi hệ thống:

```text
GET https://identity.example.com/authorize?
    response_type=code&
    client_id=calendar-client&
    redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
    scope=openid%20profile%20calendar.events.read&
    state=<random-state>&
    nonce=<random-nonce>&
    code_challenge=<base64url-sha256-verifier>&
    code_challenge_method=S256
```

Authorization server kiểm tra client, `redirect_uri`, loại response và các chính sách áp dụng. Người dùng có thể được yêu cầu đăng nhập hoặc xác nhận consent. Nếu thành công, server chuyển hướng về `redirect_uri` kèm authorization code và `state`; nếu có lỗi, server trả các tham số lỗi theo quy tắc giao thức. Client phải so sánh `state` nhận được với giá trị đã lưu cho giao dịch tương ứng trước khi tiếp tục.

Authorization code có thời hạn ngắn, gắn với client và redirect URI, chỉ được sử dụng một lần. Client không được xem code như access token và không gửi code đến resource server. Với PKCE, client giữ bí mật tạm thời `code_verifier`; chỉ gửi `code_challenge` ở authorization request. Việc này giúp ngăn kẻ tấn công đổi một authorization code bị chặn hoặc đánh cắp nếu không có verifier tương ứng.

`redirect_uri` phải được kiểm soát chặt. Authorization server nên yêu cầu khớp chính xác với URI đã đăng ký theo quy tắc áp dụng, tránh wildcard rộng và tránh chuyển tiếp đến URL tùy ý. Client không nên đưa dữ liệu không tin cậy vào redirect URI. Một redirect URI yếu có thể biến callback thành điểm rò rỉ authorization code hoặc mở đường cho open redirect.

## Token endpoint: đổi grant lấy token

Token endpoint là điểm giao tiếp trực tiếp giữa client và authorization server. Client gọi endpoint này qua HTTPS, thường bằng HTTP POST với dữ liệu `application/x-www-form-urlencoded`. Với Authorization Code Flow, client gửi authorization code để nhận access token và có thể nhận thêm refresh token; nếu là OIDC, phản hồi còn có ID token theo yêu cầu và chính sách.

Ví dụ đổi code với PKCE:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=calendar-client&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=<original-code-verifier>
```

Đây là ví dụ cho public client; client confidential có thể phải xác thực tại token endpoint bằng phương thức đã đăng ký, chẳng hạn `client_secret_basic`, `private_key_jwt` hoặc phương thức khác được authorization server hỗ trợ. Không nhúng client secret vào ứng dụng mobile hoặc mã JavaScript chạy trong trình duyệt, vì người dùng có thể trích xuất được bí mật đó. Public client được nhận diện bằng `client_id` và bảo vệ giao dịch bằng PKCE, không có khả năng giữ một client secret dùng chung một cách bí mật.

Token endpoint kiểm tra grant type, authorization code, thời hạn và trạng thái sử dụng của code, client, redirect URI, PKCE verifier và xác thực client nếu áp dụng. Nếu hợp lệ, endpoint phát hành token theo chính sách. Nếu không hợp lệ, endpoint trả lỗi giao thức phù hợp, ví dụ `invalid_grant` hoặc `invalid_client`; client cần xử lý lỗi an toàn và không hiển thị thông tin nhạy cảm.

Các grant khác cũng có thể dùng token endpoint. Ví dụ, refresh token grant gửi `grant_type=refresh_token` cùng refresh token để xin access token mới. Client Credentials gửi `grant_type=client_credentials` để lấy token đại diện cho client hoặc workload. Các grant này có điều kiện và chính sách riêng; không phải grant nào cũng tạo ID token hoặc có tương tác với resource owner.

Token response thường có các trường như `access_token`, `token_type`, `expires_in`, `scope` và có thể có `refresh_token`. Trong OIDC, response của Authorization Code Flow còn có `id_token`. Client cần bảo vệ token như bí mật, lưu trữ theo khả năng của nền tảng, giới hạn quyền truy cập và tránh ghi token vào log, URL hoặc telemetry. `expires_in` cho biết thời hạn access token theo đơn vị giây kể từ thời điểm phát hành; client không nên tự kéo dài thời hạn token.

## Resource endpoint: sử dụng quyền được cấp để gọi API

Resource endpoint là endpoint API do resource server cung cấp để truy cập dữ liệu hoặc thực hiện chức năng được bảo vệ. OAuth 2.0 không quy định một URL resource endpoint duy nhất; đường dẫn phụ thuộc API và tài nguyên cụ thể, chẳng hạn `/v1/calendars/me/events` hoặc `/v1/files`. Trong yêu cầu thông thường, client gửi access token trong header `Authorization` theo kiểu token được cấp, phổ biến là Bearer:

```http
GET /v1/calendars/me/events HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Resource server chịu trách nhiệm xác minh access token trước khi trả dữ liệu hoặc thực hiện thao tác. Nếu access token là JWT, server xác minh chữ ký bằng khóa tin cậy, issuer, audience, thời hạn và các claim cần thiết. Nếu token opaque, server có thể dùng introspection hoặc cơ chế kiểm tra trạng thái đã thỏa thuận. Sau bước xác minh token, API tiếp tục kiểm tra scope, quyền trên đối tượng cụ thể, tenant/workspace, trạng thái tài khoản và chính sách nghiệp vụ.

Một token hợp lệ không có nghĩa mọi endpoint đều phải chấp nhận nó. Resource server cần kiểm tra audience để bảo đảm token được phát hành cho API đó; token dành cho một API không nên được chấp nhận ở API khác. API cũng cần từ chối token thiếu scope hoặc yêu cầu thao tác trên tài nguyên mà chủ thể không được phép truy cập. Điều này giúp ngăn lỗi truy cập trái phép vào đối tượng (IDOR/BOLA).

Nếu token hết hạn hoặc không hợp lệ, API thường trả `401 Unauthorized` với challenge phù hợp. Nếu token hợp lệ nhưng không đủ quyền cho thao tác, API thường trả `403 Forbidden`. Cách dùng status code và error response phải nhất quán với hợp đồng API, không tiết lộ chi tiết nội bộ hoặc nội dung token trong phản hồi.

## Metadata: tìm endpoint và khả năng của máy chủ

Client cần biết chính xác authorization server nào được tin cậy và endpoint nào máy chủ công bố. Metadata chuẩn hóa thông tin này để giảm cấu hình thủ công và giúp client phát hiện khả năng được hỗ trợ. Hai cơ chế thường gặp là OAuth 2.0 Authorization Server Metadata (RFC 8414) và OpenID Connect Discovery.

Metadata của authorization server có thể công bố các trường như:

- `issuer`: định danh issuer. Client phải đối chiếu chính xác giá trị này với issuer tin cậy đã cấu hình.
- `authorization_endpoint`: URL của authorization endpoint.
- `token_endpoint`: URL của token endpoint.
- `jwks_uri`: URL cung cấp JSON Web Key Set để xác minh chữ ký token.
- `scopes_supported`, `response_types_supported`, `grant_types_supported`: các scope, response type và grant type được hỗ trợ, nếu được công bố.
- `code_challenge_methods_supported`: phương thức PKCE được hỗ trợ, nếu được công bố.
- `revocation_endpoint`, `introspection_endpoint`: endpoint thu hồi hoặc introspection nếu máy chủ hỗ trợ.

OIDC Discovery mở rộng metadata cho xác thực, thường có thêm `userinfo_endpoint`, `subject_types_supported`, `id_token_signing_alg_values_supported` và các khả năng OIDC khác. Metadata có thể được lấy từ tài liệu discovery tương ứng với issuer, thường có tên `/.well-known/openid-configuration` cho OIDC hoặc `/.well-known/oauth-authorization-server` cho OAuth Authorization Server Metadata. Cách xây dựng well-known URL phụ thuộc chuẩn và issuer có path; client nên dùng cơ chế discovery chuẩn thay vì tự nối chuỗi URL tùy tiện.

Resource server cũng có thể công bố Protected Resource Metadata theo RFC 9728 khi triển khai cơ chế này. Metadata đó có thể chỉ ra định danh resource, authorization server có thể cấp token cho resource, scope được hỗ trợ và phương thức gửi bearer token. Đây là thông tin khám phá tài nguyên được bảo vệ; nó không thay thế metadata của authorization server và không biến mọi API thành một endpoint chung.

Metadata không tự trở thành nguồn tin cậy chỉ vì được tải qua HTTP. Client cần bắt đầu từ issuer đã được cấu hình hoặc được tin cậy qua quy trình quản trị, tải metadata qua TLS, kiểm tra `issuer` khớp chính xác, và chỉ dùng endpoint thuộc issuer tin cậy. Không lấy issuer tùy ý từ tham số do người dùng kiểm soát rồi tự động tải metadata, vì điều đó có thể tạo SSRF hoặc khiến client tin nhầm máy chủ. Khi khóa ký thay đổi, client cần làm mới JWKS theo cơ chế an toàn và xử lý key rotation mà không bỏ qua xác minh chữ ký.

Không phải mọi trường metadata đều bắt buộc xuất hiện. Client phải kiểm tra khả năng thực tế trước khi sử dụng một tính năng, xử lý trường không được hỗ trợ và không giả định mọi authorization server đều có revocation, introspection hoặc cùng một tập grant. Metadata giúp phát hiện cấu hình; nó không thay thế kiểm tra token và chính sách ở từng endpoint.

## Bảo vệ các endpoint trong thực tế

| Điểm cần bảo vệ | Rủi ro thường gặp | Biện pháp chính |
|---|---|---|
| Authorization endpoint | CSRF, redirect URI độc hại, code interception, consent bị lạm dụng | `state`, PKCE S256, redirect URI khớp chính xác, kiểm soát client và consent rõ ràng |
| Token endpoint | Đổi code trái phép, lộ client secret hoặc refresh token, gửi request qua kênh không an toàn | HTTPS, xác thực confidential client, kiểm tra code một lần, PKCE, bảo vệ và rotation refresh token |
| Resource endpoint | Token giả hoặc sai audience, scope quá rộng, truy cập đối tượng trái phép, token bị phát lại | Xác minh token, kiểm tra audience/scope/quyền đối tượng, TLS, thời hạn ngắn và giới hạn quyền tối thiểu |
| Metadata/JWKS | Tin issuer giả, SSRF, dùng khóa không đúng, cache khóa không an toàn | Tin issuer từ cấu hình đáng tin, xác minh issuer, TLS, kiểm soát URL và hỗ trợ key rotation |

Một số nguyên tắc áp dụng cho toàn bộ luồng:

- Dùng Authorization Code Flow với PKCE cho ứng dụng web, SPA và mobile; chọn phương thức xác thực client phù hợp với khả năng giữ bí mật của client.
- Không gửi access token hoặc refresh token qua URL hay authorization endpoint. Token được trao đổi ở token endpoint và access token được gửi đến resource server theo đúng phương thức đã cấp.
- Chỉ dùng HTTPS cho redirect, token exchange, metadata, JWKS và API trong môi trường triển khai thực tế.
- Đặt thời hạn token phù hợp, bảo vệ refresh token, áp dụng rotation hoặc phát hiện tái sử dụng khi hỗ trợ và có quy trình thu hồi.
- Không ghi authorization code, token, client secret hoặc dữ liệu xác thực vào log. Log nên ghi mã giao dịch và thông tin chẩn đoán không nhạy cảm.
- Kiểm tra quyền trên tài nguyên ở API cho từng yêu cầu; không chỉ dựa vào việc client đã nhận được token.

## Ví dụ: ứng dụng mobile đọc lịch

Một ứng dụng lịch trên điện thoại muốn đọc sự kiện của người dùng:

1. Ứng dụng dùng trình duyệt hệ thống mở authorization endpoint, gửi `response_type=code`, `client_id`, redirect URI đã đăng ký, scope cần thiết, `state`, `nonce` và PKCE challenge.
2. Người dùng đăng nhập và chấp thuận quyền đọc lịch. Authorization server chuyển hướng về callback đã đăng ký với authorization code và `state`.
3. Ứng dụng kiểm tra `state`, rồi gửi code, redirect URI và PKCE verifier đến token endpoint qua HTTPS. Vì ứng dụng mobile là public client, nó không dựa vào client secret nhúng trong gói ứng dụng.
4. Token endpoint xác minh code, client và PKCE, sau đó trả access token và ID token theo yêu cầu OIDC. Ứng dụng xác minh ID token để hoàn tất đăng nhập; access token được giữ an toàn để gọi API.
5. Ứng dụng gọi resource endpoint của Calendar API với access token. API xác minh token, audience, scope và quyền đọc lịch cụ thể trước khi trả sự kiện.
6. Khi access token hết hạn, ứng dụng chỉ dùng refresh token nếu được cấp và chính sách cho phép. Khi người dùng thu hồi quyền, authorization server có thể vô hiệu hóa refresh token; resource server vẫn phải áp dụng chiến lược phù hợp với thời hạn và cơ chế kiểm tra token.

Ví dụ cho thấy ba endpoint có quan hệ theo trình tự nhưng không thể thay thế nhau: authorization endpoint xử lý tương tác và quyết định cấp quyền; token endpoint phát hành credential; resource endpoint thực thi quyền khi truy cập dữ liệu.

## Tự kiểm tra

1. Vì sao authorization code được trả qua redirect URI nhưng access token được lấy qua token endpoint?
2. Token endpoint cần kiểm tra những thông tin nào khi client đổi authorization code có PKCE?
3. Vì sao resource server phải kiểm tra audience và quyền trên đối tượng ngay cả khi chữ ký access token hợp lệ?
4. Metadata của authorization server khác metadata của protected resource ở điểm nào?
5. Nêu hai rủi ro khi client tự lấy issuer từ đầu vào không tin cậy rồi tải discovery metadata.

Người học nắm vững bài này khi có thể lần theo một yêu cầu từ authorization endpoint đến token endpoint rồi resource endpoint, giải thích dữ liệu nào đi qua từng kênh, và chỉ ra metadata nào giúp client tìm endpoint mà vẫn giữ đúng ranh giới tin cậy.
