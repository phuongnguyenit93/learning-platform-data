# Authorization code và đặc tính ngắn hạn, dùng một lần

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Token và mã**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Bài học không phụ thuộc Java, Spring hay Spring Security.

Trong Authorization Code flow, authorization server không gửi access token trực tiếp qua redirect của trình duyệt. Thay vào đó, server trả về một **authorization code** ngắn hạn. Client nhận code rồi gửi nó đến token endpoint qua một kết nối trực tiếp để đổi lấy token. Cách chia thành hai bước này giúp giảm việc token có giá trị truy cập tài nguyên đi qua front-channel của trình duyệt.

Authorization code là một credential tạm thời. Nó có thời hạn ngắn, được cấp cho một client và redirect URI cụ thể, chỉ được đổi một lần, và trong triển khai hiện đại cần được bảo vệ bằng PKCE. Nếu code bị lộ trước khi client đổi, kẻ khác có thể thử dùng nó để lấy token. Vì vậy, “ngắn hạn” và “dùng một lần” làm giảm cửa sổ tấn công nhưng không khiến code trở nên vô hại.

Sau bài học, người học có thể:

- Giải thích vai trò của authorization code trong Authorization Code grant và sự khác nhau giữa code với access token, ID token, refresh token.
- Mô tả các bước phát hành, chuyển giao, đổi và tiêu thụ authorization code.
- Giải thích vì sao code phải có thời hạn ngắn, chỉ dùng một lần và được ràng buộc với client cùng redirect URI.
- Mô tả cách PKCE, `state`, `nonce`, HTTPS và kiểm tra redirect bảo vệ các phần khác nhau của luồng.
- Nhận diện lỗi rò rỉ, phát lại, đổi code sai giao dịch và xử lý an toàn khi code hết hạn hoặc đã bị sử dụng.

## Authorization code là gì?

Authorization code là một mã tạm thời do authorization server phát hành sau khi xử lý yêu cầu authorization. Với OIDC, authorization server thường đồng thời là OpenID Provider (OP). Code được chuyển về redirect URI của client thông qua user agent, thường là trình duyệt. Client sau đó gọi token endpoint để đổi code lấy token.

Code không phải access token. Nó không được gửi đến API để đọc dữ liệu, cũng không phải ID token dùng để xác nhận danh tính người dùng. Nó là bằng chứng tạm thời cho phép client hoàn tất bước token exchange nếu mọi ràng buộc của giao dịch đều hợp lệ.

| Giá trị | Mục đích | Nơi sử dụng |
|---|---|---|
| Authorization code | Hoàn tất bước cấp token sau khi người dùng được xử lý tại authorization endpoint | Client gửi đến token endpoint một lần |
| Access token | Đại diện cho quyền truy cập tài nguyên theo hợp đồng giữa issuer và API | Resource server/API xác minh |
| ID token | Mang kết quả xác thực và claim định danh trong OIDC | RP/client xác minh |
| Refresh token | Xin access token mới theo chính sách và grant được cấp | Client gửi đến token endpoint; không gửi API nghiệp vụ |

Authorization code thường là một chuỗi opaque. Client không cần và không nên suy đoán cấu trúc nội bộ, giải mã hoặc tự diễn giải code. Ý nghĩa của code được xác định bởi authorization server và các dữ liệu giao dịch mà server lưu hoặc ràng buộc khi phát hành.

## Vì sao code ngắn hạn và chỉ dùng một lần?

Code phải đi qua trình duyệt để quay về client. Trong lúc đó, nó có thể xuất hiện trong URL callback, lịch sử điều hướng, log của reverse proxy, công cụ quan sát, tiện ích trình duyệt hoặc các thành phần trên thiết bị. Nếu code có giá trị lâu dài hoặc dùng lại được nhiều lần, việc lộ code sẽ tạo cơ hội lớn hơn để kẻ khác đổi nó thành token.

Authorization server vì vậy cần áp dụng các đặc tính sau:

- **Thời hạn ngắn:** code chỉ có hiệu lực trong một khoảng thời gian ngắn sau khi phát hành. OAuth 2.0 yêu cầu code hết hạn sau một thời gian ngắn; RFC 6749 khuyến nghị thời hạn tối đa 10 phút. Hệ thống thực tế thường chọn khoảng thời gian ngắn hơn tùy nhu cầu và rủi ro. Không có một con số cố định áp dụng cho mọi provider.
- **Dùng một lần:** khi code đã được đổi thành công, authorization server đánh dấu nó đã sử dụng. Mọi lần đổi tiếp theo phải bị từ chối.
- **Ràng buộc client:** code được gắn với `client_id` của client mà server đã cấp. Client khác không thể dùng code đó như code của chính mình.
- **Ràng buộc redirect URI:** nếu redirect URI được gửi trong yêu cầu authorization, token request phải dùng đúng giá trị tương ứng theo quy tắc OAuth. Server kiểm tra sự trùng khớp để ngăn code bị đổi trong ngữ cảnh callback khác.
- **Ràng buộc PKCE:** với client sử dụng PKCE, server lưu challenge lúc authorization và chỉ đổi code nếu verifier ở token request tạo ra challenge tương ứng.

Những ràng buộc này kết hợp với nhau. Hạn dùng ngắn hạn giới hạn thời gian kẻ tấn công có thể thử sử dụng code; single-use hạn chế replay; client và redirect URI binding giới hạn ngữ cảnh; PKCE chứng minh bên đổi code nắm verifier của giao dịch đã bắt đầu.

## Luồng phát hành và đổi authorization code

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as Client / RP
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>U: Chuyển hướng đến authorization endpoint
    U->>AS: Authorization request với response_type=code
    AS->>U: Xác thực người dùng và xử lý consent
    AS->>U: Redirect về redirect_uri với code và state
    U->>C: Chuyển code và state đến callback
    C->>C: Kiểm tra state, lấy verifier của đúng giao dịch
    C->>AS: Token request: code + redirect_uri + verifier
    AS->>AS: Kiểm tra hạn, trạng thái, client, redirect URI và PKCE
    AS->>AS: Đánh dấu code đã sử dụng
    AS->>C: Trả access token và ID token nếu là OIDC
    C->>C: Xác minh ID token nếu có
    C->>API: Gửi access token khi cần gọi API
    API->>API: Xác minh access token và quyền
```

Quy trình có thể chia thành các bước:

1. **Tạo giao dịch tại client.** Client tạo `state` ngẫu nhiên để liên kết callback với yêu cầu đang chờ. Với OIDC, client tạo thêm `nonce`. Nếu dùng PKCE, client tạo `code_verifier` ngẫu nhiên và tính `code_challenge` bằng phương thức `S256`. Các giá trị phải được lưu theo từng giao dịch, không dùng chung một biến cho nhiều lần đăng nhập song song.
2. **Gửi authorization request.** Client điều hướng user agent đến authorization endpoint với `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, và các tham số OIDC/PKCE cần thiết. `scope` có `openid` nếu đây là yêu cầu OIDC.
3. **Provider xác thực và xử lý consent.** Authorization server xác thực người dùng theo chính sách, kiểm tra client và yêu cầu, rồi xử lý consent nếu cần. Nếu được chấp thuận, server tạo authorization code gắn với giao dịch.
4. **Redirect về client.** Provider trả trình duyệt về redirect URI đã đăng ký, kèm code và state trong authorization response. Client kiểm tra state với giá trị đã lưu trước khi xử lý code.
5. **Đổi code tại token endpoint.** Client gửi code, `redirect_uri` tương ứng và `code_verifier` nếu dùng PKCE. Confidential client còn xác thực bằng phương thức đã đăng ký, ví dụ client secret hoặc phương thức khóa/chứng thư. Public client không gửi secret nhúng trong ứng dụng.
6. **Provider xác minh và tiêu thụ code.** Server kiểm tra code tồn tại, chưa hết hạn, chưa sử dụng, thuộc client, khớp redirect URI và thỏa PKCE cùng yêu cầu xác thực client nếu áp dụng. Nếu hợp lệ, server tiêu thụ code và trả token.
7. **Client xử lý token response.** Với OIDC, RP xác minh ID token trước khi sử dụng claim để thiết lập danh tính và phiên. Khi gọi API, client gửi access token; API tự xác minh token và quyền.

## Authorization request và token request minh họa

Yêu cầu authorization có thể có dạng sau. Các giá trị trong dấu ngoặc nhọn là chỗ giữ chỗ, không phải giá trị dùng trực tiếp:

```http
GET {authorization_endpoint}?
  response_type=code&
  client_id=web-client-123&
  redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
  scope=openid%20profile%20projects.read&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={base64url-sha256-of-verifier}&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

Sau khi nhận callback và kiểm tra state, client gửi yêu cầu đổi code qua kết nối HTTPS trực tiếp đến token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client-123&
code={authorization-code}&
redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
code_verifier={original-code-verifier}
```

Đây là ví dụ cho public client theo cấu hình provider yêu cầu `client_id` trong token request và không yêu cầu client authentication. Với confidential client, yêu cầu còn phải có phương thức xác thực client đã đăng ký. Tham số bắt buộc cụ thể phụ thuộc loại client, cấu hình provider và phiên bản giao thức áp dụng.

Authorization server kiểm tra `code_verifier` bằng cách áp dụng phép biến đổi tương ứng với `code_challenge_method` đã nhận trước đó. Với `S256`:

\[
\text{code\_challenge} = \text{BASE64URL} (\text{SHA256}(\text{code\_verifier}))
\]

`code_verifier` phải là giá trị ngẫu nhiên có entropy đủ mạnh theo yêu cầu PKCE; client không được tạo verifier từ thông tin dễ đoán như user ID, timestamp hoặc chuỗi cố định. `S256` được ưu tiên. Không dùng `plain` khi có thể dùng `S256`.

## Ràng buộc của authorization code

### Ràng buộc với client

Authorization server ghi nhận client đã khởi tạo yêu cầu và phát hành code cho client đó. Khi token endpoint nhận code, server phải xác định code có thuộc `client_id` đang yêu cầu đổi hay không. Với confidential client, xác thực client còn chứng minh bên gọi đang nắm credential được đăng ký. Với public client, client ID không phải bí mật nên PKCE đóng vai trò quan trọng trong việc ngăn một bên chỉ lấy được code đổi code thành token.

Không được dùng code của một client trong token request của client khác. Cũng không nên chia sẻ code giữa các tiến trình hoặc ứng dụng khác nhau. Nếu một ứng dụng có nhiều môi trường hoặc nhiều redirect URI, mỗi giao dịch cần được gắn với đúng client và redirect URI đã dùng.

### Ràng buộc với redirect URI

Redirect URI cho biết authorization response sẽ quay về đâu. Client phải đăng ký trước các URI hợp lệ; authorization server cần so khớp chính xác theo quy tắc đăng ký, không cho phép một URL tùy ý chỉ vì nó có cùng domain hoặc prefix.

Nếu client gửi `redirect_uri` trong authorization request, khi đổi code client phải gửi lại giá trị tương ứng và server kiểm tra nó khớp với URI đã gắn với code. Không được tự thay đổi scheme, host, port, path hoặc query tùy ý giữa hai bước. Một redirect URI rộng hoặc open redirect có thể khiến code bị chuyển đến endpoint do kẻ tấn công kiểm soát.

### Ràng buộc với PKCE

PKCE liên kết code với một bí mật tạm thời do client tạo cho đúng giao dịch. Client chỉ gửi `code_challenge` qua authorization request; `code_verifier` được giữ lại và gửi ở token request. Kẻ chỉ chặn được authorization code mà không có verifier sẽ không đổi được code thành token.

PKCE đặc biệt quan trọng với public client, nơi không thể giữ client secret dùng chung. Với ứng dụng native, một ứng dụng khác có thể cố chặn custom URI scheme để nhận callback. PKCE giúp ứng dụng nhận callback hợp lệ vẫn cần verifier mới đổi được code. Cần kết hợp với redirect URI an toàn, ưu tiên cơ chế liên kết HTTPS với ứng dụng như Universal Links/App Links khi nền tảng hỗ trợ, và dùng trình duyệt hệ thống.

## `state`, `nonce` và PKCE không thay thế nhau

Ba cơ chế này thường xuất hiện cùng nhau trong OIDC Authorization Code flow nhưng bảo vệ những ràng buộc khác nhau:

| Cơ chế | Được tạo/lưu ở đâu | Kiểm tra ở bước nào | Mục tiêu chính |
|---|---|---|---|
| `state` | Client tạo và lưu cùng giao dịch đăng nhập | Client so sánh khi nhận authorization response | Liên kết callback với yêu cầu đã khởi tạo; giảm nguy cơ CSRF và phản hồi bị gắn nhầm phiên. |
| `nonce` | RP tạo và lưu cùng yêu cầu OIDC | RP kiểm tra claim `nonce` trong ID token | Liên kết ID token với yêu cầu xác thực và phát hiện token bị phát lại hoặc tráo giao dịch. |
| PKCE | Client tạo verifier, gửi challenge; server lưu challenge với code | Authorization server kiểm tra verifier khi đổi code | Ngăn bên chỉ lấy được code đổi code thành token. |

Client cần lưu riêng các giá trị theo từng lần đăng nhập. Nếu nhiều cửa sổ hoặc thiết bị thực hiện đăng nhập đồng thời, một `state` hay verifier dùng chung có thể làm giao dịch bị tráo. Khi callback không khớp, client phải từ chối giao dịch thay vì bỏ qua kiểm tra để “tiếp tục đăng nhập”.

## Rủi ro và cách phòng vệ

| Rủi ro | Cách xảy ra | Phòng vệ |
|---|---|---|
| Authorization code interception | Code bị chặn trên redirect, qua custom URI scheme, log hoặc công cụ quan sát trước khi client đổi. | HTTPS, redirect URI chính xác, PKCE `S256`, trình duyệt hệ thống cho native, bảo vệ callback và log. |
| Code replay | Code đã đổi bị gửi lại để xin token lần nữa. | Authorization server tiêu thụ code một lần, từ chối lần dùng sau và áp dụng giám sát bất thường. |
| Code injection hoặc login CSRF | Code hoặc phản hồi từ giao dịch khác bị gắn vào phiên người dùng hiện tại. | `state` ngẫu nhiên, ràng buộc transaction, PKCE và kiểm tra issuer/ngữ cảnh khi cần. |
| Redirect URI manipulation | Kẻ tấn công lợi dụng wildcard, open redirect hoặc callback không được kiểm soát để nhận code. | Đăng ký URI cụ thể, so khớp chặt, loại bỏ open redirect và không lấy callback từ đầu vào không tin cậy. |
| Code leakage qua URL/log | Code xuất hiện trong browser history, access log, analytics, referrer hoặc báo cáo lỗi. | Không log query chứa code, hạn chế bên thứ ba trên callback, dùng Referrer-Policy phù hợp, dọn URL sau khi xử lý nếu cần và đổi code ngay. |
| PKCE downgrade hoặc verifier yếu | Client dùng `plain`, verifier dễ đoán hoặc server không ràng buộc verifier với code. | Dùng `S256`, verifier ngẫu nhiên đúng chuẩn, buộc server kiểm tra challenge và không hạ cấp âm thầm. |
| Nhầm code với token | Client gửi code đến API hoặc lưu code như credential truy cập lâu dài. | Chỉ gửi code đến token endpoint đúng giao dịch; xử lý code như dữ liệu nhạy cảm tạm thời. |

Ngoài các biện pháp trên, client cần dùng TLS cho endpoint, tránh đưa code vào log hoặc telemetry, không tải script bên thứ ba không cần thiết trên callback, hạn chế thời gian lưu transaction và xóa dữ liệu giao dịch sau khi hoàn tất hoặc thất bại. Provider cần phát hành code khó đoán, giới hạn thời hạn, gắn code với client/redirect URI/PKCE và xử lý việc dùng lại một cách an toàn.

## Khi code hết hạn, bị từ chối hoặc phản hồi bị mất

Token endpoint có thể từ chối code vì nhiều lý do:

- Code không tồn tại, đã hết hạn hoặc đã được sử dụng.
- Code thuộc client khác hoặc redirect URI không khớp.
- PKCE verifier không khớp với challenge ban đầu.
- Confidential client không xác thực được theo phương thức đã đăng ký.
- Yêu cầu thiếu tham số, sai grant type hoặc không phù hợp với trạng thái giao dịch.

OAuth thường biểu diễn nhiều lỗi đổi code bằng phản hồi như `invalid_grant`; lỗi xác thực client có thể được biểu diễn bằng `invalid_client`. Client nên xử lý theo loại lỗi và không hiển thị thông tin nhạy cảm từ response cho người dùng cuối.

Nếu code hết hạn hoặc đã dùng, client không nên tiếp tục thử lại vô hạn hay tạo một token request mới với cùng code. Client cần bắt đầu một giao dịch authorization mới để nhận code mới. Một tình huống khó xử lý là client gửi token request, server đã tiêu thụ code và phát hành token nhưng phản hồi bị mất trên đường truyền. Client không thể giả định code vẫn chưa được dùng; lần thử lại có thể bị từ chối vì code đã tiêu thụ. Ứng dụng cần xử lý lỗi mạng có giới hạn và, khi không thể xác định kết quả, khởi tạo lại luồng đăng nhập một cách an toàn.

Authorization server nên bảo đảm thao tác tiêu thụ code có tính nguyên tử: hai yêu cầu đồng thời không được cùng đổi thành công một code. Khi phát hiện code bị dùng lại, server phải từ chối lần dùng sau; tùy chính sách bảo vệ, server có thể thu hồi token đã phát hành trước đó từ cùng code hoặc áp dụng biện pháp giảm thiểu khác.

## Bảo vệ code theo loại ứng dụng

| Ứng dụng | Điểm rủi ro | Cách bảo vệ |
|---|---|---|
| Web có backend | Code quay về callback của server; log proxy và framework có thể ghi query string. | Backend giữ transaction state/nonce/verifier phía server, đổi code qua back-channel, không log code và tạo phiên ứng dụng an toàn sau khi xác minh ID token. |
| SPA | Code đi qua URL của browser và JavaScript có thể bị XSS hoặc extension quan sát. | Authorization Code + PKCE `S256`, state/nonce theo transaction, hạn chế script bên thứ ba, không ghi code/token vào analytics; cân nhắc BFF. |
| Mobile/native | Custom URI scheme có thể bị ứng dụng khác đăng ký hoặc chặn; thiết bị có thể bị kiểm soát. | Dùng trình duyệt hệ thống, PKCE, redirect URI gắn với ứng dụng như Universal Links/App Links khi hỗ trợ và lưu verifier an toàn trong thời gian ngắn. |
| Desktop | Callback loopback hoặc custom scheme có thể bị tiến trình khác cạnh tranh; log cục bộ có thể lộ code. | Dùng trình duyệt hệ thống, PKCE, loopback redirect được kiểm soát và giới hạn cổng/giao dịch chờ; không lưu code lâu dài. |
| Dịch vụ gọi dịch vụ | Thường không có người dùng và không cần authorization code. | Dùng grant phù hợp như Client Credentials hoặc workload identity. Không tạo Authorization Code flow giả cho workload chỉ để có code. |

## Ví dụ tổng hợp

Một ứng dụng quản lý công việc cho phép người dùng đăng nhập qua OIDC và đọc danh sách dự án qua API.

1. Ứng dụng tạo `state`, `nonce`, `code_verifier` và `code_challenge` cho một lần đăng nhập.
2. Ứng dụng chuyển trình duyệt đến OP với `response_type=code`, scope `openid profile projects.read`, redirect URI đã đăng ký và PKCE challenge.
3. Người dùng đăng nhập và chấp thuận quyền theo chính sách. OP chuyển trình duyệt về callback cùng authorization code và state.
4. Ứng dụng kiểm tra state; nếu hợp lệ, ứng dụng lấy verifier của đúng transaction và gửi code cùng redirect URI đến token endpoint qua HTTPS.
5. OP kiểm tra code chưa hết hạn, chưa sử dụng, thuộc client, khớp redirect URI và PKCE. Sau đó OP tiêu thụ code và trả ID token cùng access token theo quyền đã cấp.
6. Ứng dụng xác minh ID token trước khi thiết lập phiên. Khi đọc dự án, ứng dụng gửi access token đến API; API kiểm tra token và scope/quyền trên tài nguyên.

Nếu kẻ tấn công chỉ nhìn thấy code trong callback nhưng không có verifier, họ không thể hoàn tất việc đổi code trong luồng PKCE đúng chuẩn. Nếu code đã được ứng dụng đổi thành công, mọi lần thử đổi lại phải bị từ chối. Nếu code bị lộ qua log, ứng dụng vẫn cần coi đó là sự cố và kiểm tra các dấu hiệu sử dụng bất thường thay vì dựa vào thời hạn ngắn để bỏ qua.

## Nguyên tắc ghi nhớ

- Authorization code là mã tạm thời để client đổi lấy token tại token endpoint; không phải access token, ID token hay credential gọi API.
- Code có thời hạn ngắn, dùng một lần và được ràng buộc với client cùng redirect URI; PKCE bổ sung ràng buộc với verifier của đúng giao dịch.
- Authorization code vẫn nhạy cảm vì nó đi qua redirect của trình duyệt. HTTPS, redirect URI chính xác, PKCE `S256`, state và bảo vệ log/callback đều cần thiết.
- `state` liên kết callback với transaction; `nonce` liên kết ID token với yêu cầu OIDC; PKCE bảo vệ bước đổi code. Ba cơ chế không thay thế nhau.
- Khi code hết hạn, đã sử dụng hoặc không khớp ràng buộc, client phải bắt đầu giao dịch mới thay vì bỏ qua kiểm tra hoặc thử lại vô hạn.
- Client chỉ đổi code tại token endpoint. RP xác minh ID token; resource server xác minh access token và quyền trước khi trả tài nguyên.
