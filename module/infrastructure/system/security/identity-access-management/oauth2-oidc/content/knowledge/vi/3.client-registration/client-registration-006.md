# Đăng ký tĩnh và dynamic client registration

Trước khi một ứng dụng bắt đầu dùng OAuth 2.0 hoặc OpenID Connect (OIDC), authorization server cần biết ứng dụng đó là client nào và được phép sử dụng những cấu hình nào. Quá trình khai báo danh tính cùng cấu hình của ứng dụng được gọi là **client registration**. Kết quả thường có một `client_id`, các địa chỉ chuyển hướng được chấp nhận, loại luồng được phép, cách client xác thực tại token endpoint và những metadata liên quan.

Có hai cách tổ chức phổ biến. Với **đăng ký tĩnh (static client registration)**, quản trị viên hoặc quy trình cấp phát đáng tin cậy tạo cấu hình client trước khi ứng dụng sử dụng. Với **dynamic client registration**, một client hoặc hệ thống tự động hóa gửi metadata đến registration endpoint để yêu cầu tạo cấu hình mới. Dynamic registration giúp tự động hóa onboarding, nhưng không tự động chứng minh phần mềm gửi yêu cầu là đáng tin cậy. Authorization server vẫn cần quyết định ai được đăng ký, metadata nào được chấp nhận và client mới được cấp quyền đến đâu.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, đăng ký client là bước quản lý danh tính ứng dụng ở mức giao thức. Nó liên quan đến ủy quyền OAuth và xác thực OIDC, nhưng **không phải là bước đăng nhập người dùng**. Việc tạo được `client_id` cũng không đồng nghĩa người dùng đã consent hoặc ứng dụng đã được cấp quyền đọc dữ liệu nghiệp vụ.

## Client registration giải quyết việc gì?

Client là ứng dụng yêu cầu authorization server thực hiện một luồng OAuth/OIDC. Ví dụ, một ứng dụng web muốn người dùng đăng nhập qua OpenID Provider rồi gọi API lịch. Trước khi chấp nhận yêu cầu, provider cần xác định:

- Ứng dụng nào đang gửi yêu cầu (`client_id`)?
- Trình duyệt được phép quay về địa chỉ nào sau khi người dùng xác thực (`redirect_uri`)?
- Client được phép dùng grant type và response type nào?
- Client là public hay confidential, và xác thực với token endpoint bằng cách nào?
- Những scope, thuật toán ký, khóa công khai, địa chỉ metadata hoặc tính năng OIDC nào được cấu hình?

Đăng ký client tạo ra một bản ghi cấu hình để authorization server áp dụng các quy tắc đó nhất quán. Bản ghi có thể được quản lý qua giao diện quản trị, API nội bộ, hệ thống provisioning hoặc registration endpoint theo chuẩn.

Một số thuật ngữ cần phân biệt:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| `client_id` | Định danh client do authorization server cấp. Giá trị này thường được gửi trong yêu cầu authorization và không phải mật khẩu. |
| `client_secret` | Bí mật dùng để client confidential xác thực với authorization server theo phương thức đã đăng ký. Không phải client nào cũng có secret. |
| Client metadata | Các thuộc tính mô tả client, như redirect URI, tên hiển thị, grant type, response type, scope, phương thức xác thực và khóa. |
| Registration endpoint | Endpoint nhận yêu cầu tạo cấu hình client động. |
| Initial access token | Token dùng để kiểm soát quyền truy cập registration endpoint khi máy chủ yêu cầu. |
| Registration access token | Token bảo vệ quyền đọc/cập nhật/xóa bản ghi client qua client configuration endpoint nếu máy chủ hỗ trợ quản lý theo RFC 7592. |
| Software statement | Tuyên bố metadata về phần mềm, thường là JWT được nhà phát hành phần mềm ký và authorization server tin cậy. |

`client_id` có thể xuất hiện trong URL hoặc log vì nó là định danh công khai, nhưng vẫn nên tránh ghi metadata nhạy cảm không cần thiết. `client_secret`, private key và registration access token là thông tin xác thực; phải được bảo vệ như bí mật.

## Đăng ký tĩnh (static client registration)

Trong đăng ký tĩnh, một người hoặc hệ thống được tin cậy khai báo ứng dụng trước khi ứng dụng gửi yêu cầu OAuth/OIDC. Ví dụ, đội vận hành tạo client cho cổng thông tin nội bộ trong trang quản trị của identity provider, khai báo callback URL của môi trường production, chọn Authorization Code, cấu hình PKCE và đặt phương thức xác thực token endpoint.

Quy trình thường có các bước:

1. Chủ ứng dụng cung cấp thông tin về mục đích, môi trường, domain, redirect URI, loại client và API cần truy cập.
2. Quản trị viên hoặc pipeline provisioning kiểm tra chủ sở hữu, môi trường triển khai và các URL được khai báo.
3. Authorization server tạo bản ghi client, cấp `client_id` và, nếu là confidential client cần secret, cấp thông tin xác thực hoặc cấu hình khóa.
4. Chủ ứng dụng nhận cấu hình qua kênh được bảo vệ, lưu secret/khóa trong kho bí mật phù hợp và cấu hình ứng dụng.
5. Khi thay đổi redirect URI, khóa, grant type hoặc môi trường, chủ ứng dụng gửi yêu cầu cập nhật theo quy trình quản trị.

Đăng ký tĩnh phù hợp khi số lượng client có thể quản lý trước, chủ sở hữu đã biết và cần phê duyệt rõ ràng. Nó thường hữu ích cho ứng dụng first-party, hệ thống nội bộ, tích hợp đối tác có hợp đồng hoặc môi trường có quy trình kiểm soát thay đổi. Quản trị viên có thể kiểm tra từng client và giới hạn chính xác các tính năng được bật.

Điểm đánh đổi là việc tạo và cập nhật cấu hình có thể tốn thời gian. Nếu có hàng nghìn tenant, môi trường thử nghiệm hoặc đối tác cần onboarding tự phục vụ, quy trình thủ công có thể trở thành nút thắt. Có thể tự động hóa đăng ký tĩnh bằng pipeline hoặc API quản trị riêng; việc tự động hóa thao tác quản trị không nhất thiết biến quy trình đó thành Dynamic Client Registration theo chuẩn.

## Dynamic client registration

Dynamic Client Registration Protocol được mô tả trong RFC 7591. Client gửi metadata đến registration endpoint của authorization server. Nếu yêu cầu được chấp nhận, server tạo bản ghi và trả về `client_id` cùng các metadata đã được chấp nhận hoặc điều chỉnh. Cách quản lý cấu hình client sau khi đăng ký được mô tả riêng trong RFC 7592; việc hỗ trợ API quản lý này tùy hệ thống.

Một luồng tổng quát có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant App as Ứng dụng / hệ thống onboarding
    participant Reg as Registration endpoint
    participant Store as Kho cấu hình client
    participant Auth as Authorization endpoint
    App->>Reg: POST metadata (+ initial access token nếu yêu cầu)
    Reg->>Reg: Xác thực quyền đăng ký và kiểm tra metadata
    Reg->>Store: Tạo bản ghi client theo chính sách
    Store-->>Reg: client_id và cấu hình đã lưu
    Reg-->>App: client_id, metadata, thông tin xác thực nếu có
    App->>Auth: Yêu cầu OAuth/OIDC với client_id
    Auth->>Store: Tra cứu và kiểm tra cấu hình client
```

Các bước chi tiết:

1. **Khám phá registration endpoint.** Client hoặc hệ thống onboarding xác định endpoint của authorization server qua cấu hình tin cậy hoặc metadata discovery. Không nên lấy địa chỉ endpoint từ nguồn không xác minh.
2. **Chuẩn bị metadata.** Client khai báo các thuộc tính cần thiết như `redirect_uris`, `grant_types`, `response_types`, `token_endpoint_auth_method` và tên ứng dụng. Với OIDC, có thể khai báo thêm metadata dành cho xác thực và đăng xuất.
3. **Được phép đăng ký.** Authorization server áp dụng chính sách: endpoint có mở cho mọi client hay cần initial access token, software statement, tài khoản quản trị, danh sách nhà phát hành được tin cậy hoặc một cơ chế cấp quyền khác.
4. **Kiểm tra và tạo bản ghi.** Server xác thực quyền đăng ký, kiểm tra cú pháp và chính sách của metadata, giới hạn các giá trị được phép, rồi tạo client. Server có thể từ chối một số thuộc tính, thay đổi giá trị mặc định hoặc chỉ chấp nhận một tập con metadata.
5. **Nhận kết quả.** Client nhận `client_id` và metadata phản hồi. Nếu client là confidential và server cấp secret, secret thường chỉ được trả ở thời điểm tạo; client phải lưu an toàn. Nếu có quản lý client theo RFC 7592, phản hồi có thể kèm registration access token và registration client URI để quản lý cấu hình.
6. **Sử dụng client đã đăng ký.** Ứng dụng dùng `client_id` và cấu hình được chấp nhận trong các yêu cầu OAuth/OIDC. Mỗi yêu cầu vẫn phải tuân thủ redirect URI, grant type, phương thức xác thực, PKCE và chính sách scope đã đăng ký.

Dynamic registration có thể được bảo vệ hoặc cho phép đăng ký công khai. RFC 7591 không có nghĩa mọi registration endpoint đều phải mở cho Internet. Trong nhiều hệ thống, chỉ một nhóm client đã được cấp initial access token hoặc software statement hợp lệ mới có thể tạo bản ghi. Nếu cho phép đăng ký công khai, server cần kiểm soát chặt abuse, số lượng bản ghi, domain, metadata và tài nguyên bị tiêu thụ.

## Metadata thường gặp của OAuth client

Metadata mô tả cấu hình mà authorization server cần biết. Không phải mọi trường đều bắt buộc trong mọi triển khai; yêu cầu cụ thể phụ thuộc chuẩn được dùng và chính sách của server.

| Metadata | Mục đích và lưu ý |
| --- | --- |
| `redirect_uris` | Danh sách URI callback được phép. Server phải so khớp với URI trong authorization request theo quy tắc chặt chẽ. |
| `grant_types` | Các grant type client được phép sử dụng, ví dụ `authorization_code` hoặc `client_credentials`. |
| `response_types` | Loại phản hồi được hỗ trợ, ví dụ `code` trong Authorization Code Flow. |
| `token_endpoint_auth_method` | Cách confidential client xác thực ở token endpoint, ví dụ `client_secret_basic`, `private_key_jwt` hoặc `tls_client_auth`; public client thường dùng `none`. |
| `scope` | Các scope client dự kiến yêu cầu hoặc được phép sử dụng theo chính sách server. Đây không phải sự chấp thuận quyền truy cập của người dùng. |
| `client_name`, `client_uri`, `logo_uri` | Thông tin nhận diện và hiển thị ứng dụng. Server phải xử lý URL và nội dung bên ngoài an toàn. |
| `contacts` | Thông tin liên hệ kỹ thuật hoặc quản trị của client. |
| `jwks_uri` hoặc `jwks` | Nguồn khóa công khai dùng cho các cơ chế như `private_key_jwt` hoặc ký/xác minh thông điệp. Private key không được gửi trong metadata. |
| `software_id`, `software_version` | Định danh và phiên bản phần mềm theo quy ước của hệ thống hoặc hồ sơ chuẩn áp dụng. |

Một yêu cầu đăng ký minh họa có thể trông như sau:

```http
POST /register HTTP/1.1
Host: id.example.org
Content-Type: application/json

{
  "client_name": "Calendar Web",
  "redirect_uris": [
    "https://calendar.example.com/oidc/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic",
  "scope": "openid profile calendar.read"
}
```

Đây là ví dụ metadata để giải thích cấu trúc, không phải cấu hình production có thể sao chép nguyên trạng. Server có thể áp dụng mặc định, từ chối scope, yêu cầu PKCE, hoặc chỉ chấp nhận một số phương thức xác thực. Đối với client web có backend, `client_secret_basic` có thể phù hợp nếu secret được lưu và luân chuyển an toàn. Với SPA hoặc ứng dụng mobile, không được giả định rằng có thể giữ một secret dùng chung; các client này thường là public client và cần Authorization Code với PKCE.

Phản hồi có thể chứa các trường tương tự sau:

```json
{
  "client_id": "c_7f3a_example",
  "client_id_issued_at": 1790000000,
  "client_name": "Calendar Web",
  "redirect_uris": [
    "https://calendar.example.com/oidc/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic"
}
```

Nếu server cấp `client_secret`, phản hồi có thể có thêm `client_secret` và `client_secret_expires_at`. Ví dụ trên cố ý không chứa secret. Không nên lưu toàn bộ response vào log hoặc hệ thống phân tích nếu response có thông tin xác thực.

## Metadata bổ sung cho OpenID Connect

OIDC sử dụng cơ chế đăng ký client của OAuth và bổ sung metadata để mô tả hành vi xác thực. Một số thuộc tính thường gặp:

| Metadata OIDC | Mục đích |
| --- | --- |
| `application_type` | Loại ứng dụng, thường là `web` hoặc `native`; ảnh hưởng cách xử lý một số URI và quy tắc client. |
| `subject_type` | Kiểu định danh subject được yêu cầu, chẳng hạn `public` hoặc `pairwise`, theo khả năng của provider. |
| `sector_identifier_uri` | Tài liệu JSON được provider lấy để xác định nhóm domain dùng khi tạo pairwise subject identifier. URL phải được kiểm soát chặt. |
| `id_token_signed_response_alg` | Thuật toán ký ID token mà client hỗ trợ hoặc yêu cầu theo chính sách provider. |
| `userinfo_signed_response_alg` | Thuật toán ký phản hồi UserInfo nếu triển khai hỗ trợ phản hồi có ký. |
| `request_uris` | Các URI chứa Request Object mà client có thể tham chiếu, nếu tính năng này được dùng. |
| `post_logout_redirect_uris` | Các URI được phép nhận chuyển hướng sau khi hoàn tất logout theo cơ chế OIDC hỗ trợ. |
| `default_max_age`, `require_auth_time` | Chính sách về độ mới của lần xác thực và việc yêu cầu claim `auth_time`. |
| `default_acr_values` | Các mức hoặc ngữ cảnh xác thực mặc định mà client yêu cầu theo thỏa thuận với provider. |

Metadata OIDC không làm thay đổi ranh giới giữa ID token và access token. `id_token_signed_response_alg` liên quan đến cách provider ký ID token; nó không phải là quyền truy cập API. `post_logout_redirect_uris` chỉ giới hạn nơi provider được chuyển trình duyệt sau logout; nó không tự đăng xuất khỏi mọi ứng dụng hoặc thu hồi tức thời mọi token.

## Đăng ký client theo loại ứng dụng

Phân loại public và confidential client dựa trên khả năng giữ bí mật trong môi trường chạy, không dựa đơn thuần vào tên nền tảng.

| Loại client | Đặc điểm đăng ký và vận hành |
| --- | --- |
| **Web có backend** | Backend thường là confidential client. Đăng ký callback HTTPS chính xác, bật Authorization Code + PKCE và cấu hình phương thức xác thực token endpoint. Secret hoặc private key chỉ được lưu ở backend/kho bí mật. |
| **SPA** | Thường là public client vì mã chạy trong trình duyệt mà người dùng có thể kiểm tra. Đăng ký redirect URI chính xác, dùng Authorization Code + PKCE và không nhúng client secret. Có thể dùng BFF để giữ token phía server. |
| **Ứng dụng mobile native** | Là public client. Dùng trình duyệt hệ thống và Authorization Code + PKCE. Khai báo redirect URI theo quy tắc native app; ưu tiên claimed HTTPS links khi nền tảng hỗ trợ. Với loopback redirect trên ứng dụng desktop/native, một số quy tắc cho phép cổng động trong phạm vi loopback, không nên mở rộng ngoại lệ này thành wildcard tùy ý. |
| **Dịch vụ gọi dịch vụ** | Thường là confidential client hoặc workload identity. Chỉ đăng ký grant type phù hợp như `client_credentials`, audience và scope hẹp; bảo vệ khóa/chứng thư hoặc thông tin xác thực workload. |

Khi đăng ký client native, không nên coi custom URI scheme có tên chung là bằng chứng ứng dụng nhận callback duy nhất. Một ứng dụng khác có thể đăng ký scheme tương tự trên thiết bị. Claimed HTTPS links và cơ chế liên kết ứng dụng với domain/hệ điều hành giúp ràng buộc callback tốt hơn. Với web, redirect URI nên khớp chính xác với giá trị đã đăng ký; tránh wildcard domain, wildcard path hoặc redirect URI do người dùng tùy ý cung cấp.

## Kiểm soát tin cậy và bảo mật registration endpoint

Dynamic registration biến metadata gửi từ client thành dữ liệu cấu hình có ảnh hưởng trực tiếp đến bảo mật các luồng OAuth/OIDC. Authorization server phải coi metadata đầu vào là dữ liệu không đáng tin cho đến khi đã xác thực và kiểm tra theo chính sách.

**Kiểm soát ai được đăng ký.** Registration endpoint có thể yêu cầu initial access token, software statement hoặc một quy trình onboarding được phê duyệt. Initial access token phải có phạm vi và thời hạn phù hợp, được cấp qua kênh đáng tin cậy và không đặt trong ứng dụng công khai. Nếu cho phép self-service registration, cần giới hạn tốc độ, quota, số client theo chủ sở hữu, cơ chế xác minh liên hệ và quy trình xử lý lạm dụng.

**Xác minh software statement.** Software statement thường là JWT do nhà phát hành phần mềm ký, chứa metadata hoặc tham chiếu đến metadata đã được xác nhận. Authorization server cần kiểm tra chữ ký bằng khóa của nhà phát hành đã tin cậy, issuer, audience, thời hạn, định danh phần mềm và chính sách áp dụng. Không chấp nhận một JWT chỉ vì nó có hình thức hợp lệ; phải xác định rõ nhà phát hành nào được tin và khóa nào đại diện cho họ. Software statement giúp liên kết metadata với một nguồn phần mềm được công nhận, nhưng không thay thế kiểm tra từng redirect URI, grant type và quyền API.

**Kiểm tra redirect URI.** Chỉ chấp nhận scheme và domain phù hợp với loại client; xác minh callback thuộc quyền kiểm soát của chủ ứng dụng; chuẩn hóa và so khớp theo quy tắc chính xác. Không cho phép redirect URI trỏ đến trang chuyển hướng mở, domain giả mạo gần giống, URL có thông tin người dùng không cần thiết hoặc endpoint ngoài phạm vi đã phê duyệt. Cấu hình redirect URI an toàn là một trong những kiểm soát quan trọng nhất để ngăn đánh cắp authorization code và token.

**Kiểm tra URL metadata và chống SSRF.** Các trường như `logo_uri`, `client_uri`, `jwks_uri`, `sector_identifier_uri` hoặc `request_uris` có thể khiến server truy cập tài nguyên bên ngoài. Nếu server tự tải các URL này, cần giới hạn scheme, chặn địa chỉ loopback/private/link-local và metadata endpoint nội bộ, kiểm tra DNS/IP sau phân giải, giới hạn redirect, kích thước, thời gian tải và loại nội dung, đồng thời áp dụng egress policy. Không đưa URL tùy ý từ metadata vào tiến trình fetch với quyền mạng nội bộ.

**Giới hạn cấu hình được phép.** Server nên có allowlist cho grant type, response type, token endpoint authentication method, thuật toán ký và scope. Không bật grant type hoặc thuật toán cũ chỉ vì client yêu cầu. Với ứng dụng hiện đại, ưu tiên Authorization Code + PKCE; không cấp Implicit Flow hoặc Resource Owner Password Credentials Grant nếu không có lý do tương thích đặc biệt đã được đánh giá.

**Bảo vệ bí mật và khóa.** Client secret chỉ dành cho confidential client có thể giữ bí mật. Public client không trở thành confidential chỉ vì server phát một secret cho nó. Khi dùng `private_key_jwt` hoặc mTLS, private key/chứng thư phải được bảo vệ và có kế hoạch luân chuyển, thu hồi. Không gửi private key trong `jwks`; metadata `jwks` hoặc `jwks_uri` chỉ công bố khóa công khai.

**Giảm thiểu tác động của đăng ký độc hại.** Giới hạn số client, tốc độ, dung lượng metadata và tài nguyên lưu trữ; ghi audit log về người tạo, thời điểm, software identity và thay đổi cấu hình. Không đưa secret, private key, initial access token hoặc registration access token vào log. Theo dõi các thay đổi nhạy cảm như thêm redirect URI, thay đổi grant type, đổi khóa hoặc thêm scope.

## Quản lý cấu hình sau khi đăng ký

Đăng ký client là một vòng đời, không phải một thao tác chỉ diễn ra một lần. Ứng dụng có thể đổi domain, thêm môi trường, luân chuyển khóa hoặc ngừng hoạt động. Thay đổi metadata có thể làm thay đổi ranh giới bảo mật nên cần được kiểm soát như một thay đổi cấu hình có thẩm quyền.

RFC 7592 mô tả Client Management Protocol, trong đó registration access token bảo vệ endpoint quản lý cấu hình client. Nếu server hỗ trợ, client có thể dùng registration client URI để đọc hoặc cập nhật metadata và xóa bản ghi. Registration access token có quyền mạnh đối với cấu hình client, do đó phải lưu như credential có giá trị cao, giới hạn phạm vi, luân chuyển hoặc thu hồi khi nghi bị lộ. Không nhầm token này với access token dùng để gọi API nghiệp vụ.

Trong một số hệ thống, việc cập nhật chỉ do quản trị viên hoặc provisioning service thực hiện; client không được tự sửa metadata. Đây là lựa chọn chính sách hợp lệ. Nếu có API cập nhật, server cần xác thực quyền của caller và kiểm tra lại toàn bộ metadata sau mỗi thay đổi, đặc biệt là redirect URI, khóa, grant type, scope và phương thức xác thực.

Khi ngừng một ứng dụng, nên vô hiệu hóa hoặc xóa client registration theo quy trình vận hành, thu hồi client credentials và các registration access token liên quan, đồng thời xử lý refresh token/authorization grant đã cấp theo chính sách. Xóa bản ghi client có thể ngăn các yêu cầu mới, nhưng hiệu lực đối với access token đã phát hành còn phụ thuộc cách resource server xác minh token và cơ chế thu hồi của hệ thống.

## Đăng ký client không phải consent hay cấp quyền API

Ba bước sau có mục đích khác nhau và thường bị nhầm lẫn:

| Bước | Câu hỏi được trả lời | Kết quả |
| --- | --- | --- |
| **Client registration** | Ứng dụng nào đang tham gia và được phép dùng cấu hình OAuth/OIDC nào? | `client_id`, metadata, credential/phương thức xác thực và chính sách client. |
| **User authentication** | Người dùng là ai và đã xác thực theo chính sách nào? | Kết quả xác thực; với OIDC, client có thể nhận ID token sau khi xác minh. |
| **Authorization và consent** | Client được yêu cầu quyền gì, người dùng/chính sách có chấp thuận không, API cho phép hành động nào? | Authorization code/token và quyết định phân quyền theo scope, audience cùng chính sách tài nguyên. |

Ví dụ, một ứng dụng được đăng ký với scope `calendar.read` không có nghĩa mọi người dùng đã đồng ý cho ứng dụng đọc lịch. Scope trong metadata có thể chỉ mô tả các scope client dự kiến yêu cầu hoặc giới hạn được server cho phép. Khi người dùng bắt đầu Authorization Code Flow, authorization server vẫn xử lý xác thực và consent theo chính sách. Khi API nhận access token, API vẫn phải xác minh token, audience, scope và quyền trên dữ liệu cụ thể.

## Tình huống thực tế: onboarding ứng dụng đối tác

Một nền tảng cung cấp API đơn hàng cho nhiều đối tác. Mỗi đối tác có một ứng dụng web riêng và cần đăng nhập người dùng qua OpenID Provider của nền tảng.

Với đăng ký tĩnh, đội vận hành xác minh pháp nhân và chủ sở hữu kỹ thuật của đối tác, duyệt domain callback, tạo confidential client, cấp `client_id`, cấu hình khóa hoặc secret và bật scope cần thiết. Khi đối tác đổi domain, họ gửi yêu cầu cập nhật và đội vận hành phê duyệt trước khi cấu hình mới có hiệu lực.

Với dynamic registration được bảo vệ, nền tảng cấp initial access token cho hệ thống onboarding sau khi hoàn tất kiểm tra đối tác. Hệ thống gửi metadata, có thể kèm software statement do nền tảng đối tác ký. Registration endpoint xác minh quyền đăng ký, kiểm tra chữ ký và issuer của software statement, xác minh callback thuộc domain đã được duyệt, chỉ cho phép Authorization Code + PKCE và các scope được chính sách cho phép, sau đó tạo client. Đối tác nhận `client_id` và thông tin xác thực theo loại client. Nếu có registration management, registration access token được lưu trong kho bí mật để cập nhật hoặc thu hồi cấu hình.

Khi người dùng đăng nhập, client sử dụng cấu hình đã đăng ký để bắt đầu OIDC Authorization Code Flow. Người dùng xác thực và chấp thuận quyền theo chính sách. Client xác minh ID token để thiết lập danh tính, rồi dùng access token có audience dành cho API đơn hàng. API kiểm tra token và quyền truy cập từng đơn hàng. Các bước đăng ký, đăng nhập và cấp quyền phối hợp với nhau nhưng không thay thế nhau.

## Những lỗi thiết kế thường gặp

- **Mở registration endpoint mà không có kiểm soát.** Kẻ tấn công có thể tạo số lượng lớn client, dùng metadata độc hại hoặc gây cạn tài nguyên. Hãy quyết định rõ mô hình tin cậy, xác thực yêu cầu đăng ký, áp dụng quota và audit.
- **Coi `client_id` là bí mật.** `client_id` là định danh; không dùng nó thay cho client authentication. Bảo vệ secret, private key và registration access token.
- **Cấp client secret cho SPA/mobile rồi xem đó là confidential.** Mã chạy trên thiết bị người dùng không thể giữ bí mật dùng chung. Đăng ký chúng là public client và dùng PKCE.
- **Chấp nhận wildcard redirect URI.** Callback quá rộng có thể mở đường đánh cắp authorization code hoặc token. Dùng URI chính xác và quy tắc ngoại lệ được giới hạn rõ cho native app.
- **Tin metadata hoặc software statement mà không xác minh.** Metadata là đầu vào không đáng tin; JWT phải được kiểm tra chữ ký, issuer, audience, thời hạn và chính sách nhà phát hành.
- **Để server tải URL metadata tùy ý.** Có thể tạo lỗ hổng SSRF. Kiểm soát DNS, IP đích, redirect, scheme, kích thước và quyền truy cập mạng.
- **Coi scope trong registration là consent.** Đăng ký client chỉ cấu hình khả năng yêu cầu; authorization server vẫn xử lý consent và API vẫn kiểm tra quyền.
- **Không quản lý vòng đời client.** Secret, khóa, redirect URI và người sở hữu có thể thay đổi. Cần quy trình cập nhật, audit, thu hồi và ngừng hoạt động.

Khi thiết kế hệ thống, hãy chọn static hay dynamic registration dựa trên số lượng client, mức độ tin cậy, yêu cầu tự phục vụ và khả năng vận hành. Dù chọn cách nào, cần xác minh chủ sở hữu ứng dụng, giới hạn redirect URI, chọn đúng loại public/confidential client, bật luồng phù hợp, bảo vệ credential và quản lý thay đổi có audit. Dynamic registration tự động hóa việc tạo cấu hình; độ an toàn vẫn phụ thuộc vào chính sách tin cậy và cách authorization server kiểm tra metadata.
