# Xác thực người dùng khác xác thực client

Trong một hệ thống dùng OAuth 2.0 hoặc OpenID Connect (OIDC), người dùng có thể đăng nhập vào một nhà cung cấp danh tính, còn ứng dụng lại phải chứng minh danh tính của chính nó với máy chủ ủy quyền. Hai việc này thường xảy ra gần nhau trong cùng một luồng, nhưng trả lời hai câu hỏi khác nhau:

- **Xác thực người dùng (user authentication):** Ai đang sử dụng ứng dụng? Người dùng có kiểm soát tài khoản và đã đáp ứng yêu cầu xác thực hay chưa?
- **Xác thực client (client authentication):** Ứng dụng nào đang gửi yêu cầu đến máy chủ ủy quyền? Bên gọi có chứng minh được quyền đại diện cho client đã đăng ký hay không?

Phân biệt hai danh tính này là nền tảng để thiết kế đăng nhập, cấp token và giao tiếp giữa các dịch vụ. Một người dùng có thể đăng nhập thành công nhưng client vẫn không được phép đổi authorization code. Một client có thể xác thực thành công với máy chủ ủy quyền mà không có người dùng nào đăng nhập, chẳng hạn trong giao tiếp máy-với-máy.

## 1. Hai câu hỏi và hai chủ thể khác nhau

Người dùng là con người hoặc chủ thể đang sử dụng dịch vụ. Client là phần mềm thực hiện yêu cầu thay mặt người dùng hoặc thay mặt chính nó. Client có thể là ứng dụng web, ứng dụng di động, ứng dụng một trang chạy trong trình duyệt (SPA), tiến trình nền hoặc dịch vụ backend.

| Khía cạnh | Xác thực người dùng | Xác thực client |
|---|---|---|
| Chủ thể được xác thực | Người dùng cuối (end user). | Ứng dụng hoặc workload đã đăng ký. |
| Câu hỏi | Ai đang đăng nhập? | Ứng dụng nào đang gọi? |
| Bên thường xác minh | OpenID Provider (OP) hoặc Identity Provider (IdP). | Authorization Server tại điểm yêu cầu xác thực client, thường là token endpoint. |
| Bằng chứng có thể dùng | Mật khẩu, passkey, khóa bảo mật, MFA hoặc phiên liên kết danh tính. | Client secret, chữ ký bằng khóa riêng, chứng thư TLS hoặc cơ chế xác thực client đã đăng ký. |
| Kết quả điển hình | OIDC ID token và trạng thái xác thực người dùng. | Máy chủ chấp nhận yêu cầu từ client đã đăng ký; có thể cấp token theo grant được phép. |
| Không chứng minh điều gì? | Không tự chứng minh ứng dụng gọi là client đáng tin cậy. | Không chứng minh có người dùng đang hiện diện hoặc đã đăng nhập. |

Ví dụ: nhân viên mở ứng dụng quản lý công việc và đăng nhập bằng passkey tại OP. OP xác thực nhân viên. Sau đó, backend của ứng dụng gửi authorization code đến token endpoint và dùng client secret hoặc chữ ký khóa riêng để xác thực ứng dụng. Như vậy, OP xác minh người dùng trong bước đăng nhập và Authorization Server xác minh client trong bước đổi code. Hai lần xác minh có thể do cùng một hệ thống thực hiện, nhưng danh tính, bằng chứng và mục tiêu khác nhau.

`client_id` cũng cần được hiểu đúng. Đây là định danh công khai của một lần đăng ký client, giúp máy chủ biết yêu cầu thuộc cấu hình ứng dụng nào. Biết `client_id` không chứng minh bên gửi là ứng dụng đó, giống như biết tên tài khoản không chứng minh người đang nhập là chủ tài khoản. Việc chứng minh client cần một phương thức xác thực được cấu hình hoặc một cơ chế ràng buộc phù hợp với loại client.

## 2. Vai trò của các thành phần trong OAuth 2.0 và OIDC

Các vai trò sau giúp xác định ai xác minh ai và token được gửi đến đâu:

- **End User:** người sử dụng ứng dụng và có thể chấp thuận cho ứng dụng truy cập tài nguyên.
- **Client:** ứng dụng khởi tạo yêu cầu ủy quyền, nhận token và gọi API. Client có thể hoạt động thay mặt người dùng hoặc thay mặt chính nó.
- **Authorization Server (AS):** xử lý yêu cầu ủy quyền, chính sách, consent và phát hành token. AS cũng xác thực client khi phương thức hoặc loại client yêu cầu.
- **OpenID Provider (OP):** vai trò của máy chủ cung cấp xác thực OIDC. OP xác thực người dùng và phát hành ID token cho client OIDC.
- **Resource Owner:** chủ thể có quyền kiểm soát tài nguyên được bảo vệ; thường là người dùng trong luồng ủy quyền có sự tham gia của người dùng.
- **Resource Server (RS):** API hoặc dịch vụ bảo vệ tài nguyên, nhận access token và kiểm tra quyền trước khi phục vụ yêu cầu.
- **Relying Party (RP):** tên gọi client trong OIDC; RP dựa vào OP và phải kiểm tra phản hồi xác thực trước khi tạo phiên ứng dụng.

Một nhà cung cấp có thể đồng thời là AS và OP. Tuy vậy, chức năng phát hành access token để ủy quyền API và chức năng xác nhận danh tính người dùng vẫn có mục đích riêng. OAuth 2.0 định nghĩa khung ủy quyền; OIDC bổ sung giao thức xác thực người dùng trên nền OAuth 2.0.

```mermaid
flowchart TD
    U[Người dùng] -->|Đăng nhập / MFA| OP[OpenID Provider]
    C[Client / Ứng dụng] -->|Yêu cầu ủy quyền| AS[Authorization Server]
    OP -->|Kết quả xác thực người dùng| AS
    AS -->|Authorization code qua redirect| C
    C -->|Code + PKCE; client proof nếu cần| AS
    AS -->|ID token và access token| C
    C -->|Access token| RS[Resource Server / API]
    RS --> P[Kiểm tra token và quyền]
```

Sơ đồ cho thấy người dùng tương tác với OP để xác thực. Client nhận kết quả OIDC và thực hiện các yêu cầu OAuth. Khi đổi code, client có thể phải chứng minh danh tính ứng dụng. Sau đó, resource server kiểm tra access token để quyết định quyền truy cập. Không nên coi việc người dùng đã đăng nhập là lý do để API bỏ qua kiểm tra token hoặc quyền.

## 3. Public client và confidential client

OAuth 2.0 phân biệt client theo khả năng giữ bí mật thông tin xác thực:

| Loại client | Đặc điểm | Ví dụ | Cách tiếp cận xác thực client |
|---|---|---|---|
| **Confidential client** | Có môi trường được kiểm soát để giữ thông tin xác thực bí mật. | Backend của ứng dụng web, dịch vụ chạy ở máy chủ, ứng dụng nền có kho khóa bảo vệ. | Có thể dùng client secret, `private_key_jwt`, mTLS hoặc phương thức được AS hỗ trợ. |
| **Public client** | Không thể giữ bí mật thông tin xác thực cố định trước người sử dụng hoặc người kiểm soát thiết bị. | Ứng dụng native trên điện thoại, SPA chạy trong trình duyệt, ứng dụng desktop phân phối cho người dùng. | Không dựa vào client secret nhúng trong ứng dụng; dùng Authorization Code với PKCE và các kiểm soát khác. |

Một ứng dụng di động có thể dùng kho lưu trữ an toàn của hệ điều hành để bảo vệ token của từng người dùng, nhưng điều đó không biến một `client_secret` đóng gói chung trong ứng dụng thành bí mật của client. Người có quyền kiểm soát thiết bị hoặc phân tích gói cài đặt có thể trích xuất giá trị dùng chung. Tương tự, mã JavaScript gửi đến trình duyệt có thể được người dùng đọc, nên secret đặt trong mã frontend không còn là secret.

Loại client được xác định bởi khả năng bảo vệ thông tin xác thực trong môi trường thực tế, không chỉ bởi ngôn ngữ lập trình, tên nền tảng hay việc ứng dụng có giao diện hay không. Một sản phẩm có thể gồm nhiều client: frontend là public client, backend là confidential client. Mỗi thành phần cần một đăng ký client và chính sách phù hợp với vai trò của nó.

### Client secret không phải mật khẩu người dùng

`client_secret` thuộc về đăng ký ứng dụng, không thuộc về tài khoản của nhân viên hay khách hàng. Nó dùng để client chứng minh với AS rằng yêu cầu đến từ bên có quyền sử dụng thông tin xác thực của client đó. Không hỏi người dùng nhập client secret, không dùng mật khẩu người dùng làm client secret và không chia sẻ một secret giữa nhiều ứng dụng độc lập.

Với confidential client, secret phải được lưu trong kho bí mật phía máy chủ, giới hạn quyền đọc, không đưa vào mã nguồn, image công khai, log hoặc cấu hình gửi đến trình duyệt. Cần có quy trình luân chuyển, thay thế và thu hồi secret. Nếu có thể, phương thức dùng khóa bất đối xứng hoặc chứng thư có thể giảm việc phải phân phối một secret dùng chung.

## 4. Xác thực người dùng trong OIDC

Trong luồng OIDC, client chuyển trình duyệt hoặc user agent đến authorization endpoint của OP/AS. Người dùng xác thực trực tiếp với OP theo chính sách của nhà cung cấp: mật khẩu, passkey, khóa bảo mật, xác thực đa yếu tố, đăng nhập liên kết hoặc một phương thức khác. Client không nên thu thập mật khẩu OP rồi tự chuyển tiếp đến nhà cung cấp.

Sau khi xác thực và xử lý consent nếu cần, OP trả authorization code về redirect URI đã đăng ký. Client đổi code tại token endpoint. Khi yêu cầu có scope `openid` và các điều kiện hợp lệ, phản hồi có thể chứa ID token. Client phải xác minh ID token theo cấu hình OIDC đáng tin cậy trước khi coi người dùng đã đăng nhập.

ID token là bằng chứng xác thực dành cho client OIDC. Những claim quan trọng có thể gồm:

- `iss`: issuer đã phát hành token, thường là OP.
- `sub`: định danh chủ thể người dùng trong phạm vi issuer.
- `aud`: client hoặc các đối tượng nhận được phép sử dụng ID token.
- `exp`, `iat`: thời hạn và thời điểm phát hành.
- `nonce`: giá trị liên kết ID token với yêu cầu xác thực cụ thể nếu client đã gửi nonce.
- `auth_time`, `acr`, `amr`: các thông tin liên quan thời điểm và ngữ cảnh/phương thức xác thực, nếu OP cung cấp theo yêu cầu và chính sách.

Client kiểm tra chữ ký bằng khóa tin cậy, issuer, audience, thời hạn và nonce theo quy tắc OIDC. Khi cần xác thực gần đây hoặc mức bảo đảm cụ thể, ứng dụng phải kiểm tra các claim và yêu cầu xác thực phù hợp; sự tồn tại của ID token không tự nói rằng người dùng vừa nhập mật khẩu hay đã hoàn tất MFA. Không nên suy ra mức bảo đảm xác thực chỉ từ giao diện đăng nhập hoặc từ một claim không được kiểm tra.

OIDC cũng không yêu cầu client phải nhận mật khẩu người dùng. RP nhận kết quả xác thực theo giao thức, kiểm tra token rồi thiết lập phiên ứng dụng của riêng mình. Cách này giúp thông tin xác thực của người dùng được xử lý tại OP và giảm số hệ thống phải nắm giữ mật khẩu.

## 5. Xác thực client trong OAuth 2.0

Xác thực client thường diễn ra khi client gửi yêu cầu đến token endpoint, đặc biệt với confidential client. AS dùng phương thức đã đăng ký để kiểm tra bên gửi. Một số phương thức phổ biến:

| Phương thức | Cách chứng minh | Lưu ý vận hành |
|---|---|---|
| `client_secret_basic` | Client gửi client ID và secret theo cơ chế HTTP Basic qua TLS. | Secret phải được bảo vệ ở backend và luân chuyển khi cần. |
| `client_secret_post` | Client gửi client ID và secret trong phần thân yêu cầu. | Chỉ dùng khi AS yêu cầu/hỗ trợ; tránh để thông tin xác thực xuất hiện trong log của request body. |
| `private_key_jwt` | Client tạo JWT assertion và ký bằng khóa riêng đã đăng ký; AS xác minh bằng khóa công khai. | Bảo vệ khóa riêng, kiểm tra audience, thời hạn và chống phát lại assertion. |
| Mutual TLS (mTLS) | Client chứng minh quyền sở hữu chứng thư TLS trong kết nối đến AS. | Cần quản lý chứng thư, luân chuyển và cấu hình TLS ở các thành phần liên quan. |
| Không xác thực client (`none`) | Public client gửi client ID theo đăng ký, không có secret dùng chung. | Không phải bằng chứng mật mã về ứng dụng; cần PKCE và ràng buộc giao dịch. |

Phương thức được chấp nhận phụ thuộc loại client, đăng ký và cấu hình của AS. Client phải sử dụng đúng phương thức đã đăng ký, không tự chọn thuật toán hoặc khóa từ dữ liệu không tin cậy trong yêu cầu. TLS bảo vệ đường truyền, nhưng không thay thế xác thực client ở tầng giao thức.

### `private_key_jwt` là bằng chứng của client, không phải ID token

Với `private_key_jwt`, client ký một JWT assertion bằng khóa riêng và gửi assertion đến token endpoint làm bằng chứng xác thực client. AS kiểm tra chữ ký bằng khóa công khai đã đăng ký, audience phải phù hợp với token endpoint, thời gian hiệu lực phải ngắn và assertion cần có định danh duy nhất hoặc cơ chế chống phát lại theo cấu hình.

JWT assertion này có chủ thể là client và mục đích là xác thực client. ID token OIDC có chủ thể là người dùng và mục đích là truyền kết quả xác thực đến RP. Cả hai có thể dùng định dạng JWT nhưng không thể thay thế nhau. Cần kiểm tra đúng loại token, issuer, audience, mục đích và quy tắc xác minh tương ứng.

## 6. Authorization Code Flow: hai lần xác minh trong một hành trình

Authorization Code Flow kết hợp việc người dùng cấp quyền với việc client đổi code lấy token. Trong OIDC, client thêm scope `openid` để yêu cầu xác thực người dùng. Trình tự tổng quát:

1. Client tạo `state`, `nonce` (khi dùng OIDC) và cặp PKCE `code_verifier`/`code_challenge`.
2. Client chuyển trình duyệt đến authorization endpoint với `client_id`, `redirect_uri`, `response_type=code`, scope và các tham số cần thiết.
3. OP xác thực người dùng và xử lý consent/chính sách. Đây là bước xác thực người dùng; nó không tự xác thực client bằng client secret.
4. OP chuyển trình duyệt về redirect URI đã đăng ký với authorization code và state. Client kiểm tra state và tính hợp lệ của callback.
5. Client gửi code cùng `code_verifier` đến token endpoint. Confidential client còn dùng phương thức xác thực client đã đăng ký; public client không có secret dùng chung và dựa vào PKCE cùng các ràng buộc khác.
6. AS kiểm tra code, client, redirect URI, PKCE và xác thực client nếu áp dụng. Nếu hợp lệ, AS trả token.
7. Client xác minh ID token nếu đây là luồng OIDC, tạo phiên ứng dụng và dùng access token gọi API. Resource server xác minh access token và quyền truy cập.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant AS as OP / Authorization Server
    participant API as Resource Server
    C->>AS: Authorization request + client_id + PKCE challenge
    AS->>U: Yêu cầu đăng nhập / MFA / consent
    U->>AS: Bằng chứng xác thực người dùng
    AS-->>C: Redirect về callback với authorization code + state
    C->>C: Kiểm tra state
    C->>AS: Token request + code + code_verifier
    Note over C,AS: Confidential client xác thực client tại đây nếu được yêu cầu
    AS-->>C: ID token (OIDC) + access token (+ refresh token nếu được cấp)
    C->>C: Xác minh ID token và tạo phiên
    C->>API: API request + access token
    API->>API: Xác minh token, audience và quyền
    API-->>C: Tài nguyên được phép
```

Điểm cần nhớ là xác thực người dùng và xác thực client có thể xảy ra trong cùng một lần đăng nhập nhưng không phải một bước. OP xác minh người dùng khi xử lý yêu cầu ủy quyền; AS xác minh client khi client đổi code nếu loại client/phương thức yêu cầu. Với public client, PKCE ràng buộc code với bên giữ verifier. PKCE không phải cơ chế xác thực client độc lập và không thay thế phương thức xác thực client đã đăng ký cho confidential client.

### PKCE bảo vệ điều gì?

PKCE tạo một cặp giá trị cho từng giao dịch. Client giữ `code_verifier` bí mật trong suốt giao dịch và gửi `code_challenge` đến authorization endpoint. Khi đổi code, client gửi verifier; AS tính lại challenge và so sánh. Kẻ chặn được authorization code nhưng không có verifier sẽ không thể đổi code thành token.

PKCE chủ yếu chống đánh cắp hoặc chèn authorization code. Nó không chứng minh người dùng là ai, không thay thế việc xác minh ID token, không thay thế xác thực confidential client và không làm cho redirect URI sai trở nên an toàn. Cần kết hợp TLS, redirect URI được đăng ký chính xác, state, nonce và kiểm soát phiên.

## 7. Client Credentials: client có thể lấy token mà không có người dùng

Trong giao tiếp máy-với-máy, một dịch vụ có thể cần gọi API để thực hiện công việc nền, đồng bộ dữ liệu hoặc xử lý tác vụ theo lịch. Không có người dùng cuối trực tiếp tham gia. Với OAuth 2.0, luồng Client Credentials cho phép confidential client xác thực với AS và yêu cầu access token đại diện cho chính client hoặc workload đó.

Ví dụ: dịch vụ tạo báo cáo gọi API lưu trữ để ghi kết quả. Dịch vụ dùng danh tính workload đã đăng ký để lấy access token với scope giới hạn như `reports.write`. API kiểm tra token dành cho chính API, còn hiệu lực và có quyền ghi báo cáo. Không có ID token người dùng trong luồng này vì không có phiên xác thực người dùng cần biểu diễn.

Client Credentials không phải cách thay thế đăng nhập người dùng. Không dùng nó để tạo ra một phiên người dùng giả hoặc gán hành động của dịch vụ thành hành động của một nhân viên. Nếu cần ghi nhận cả người khởi tạo và dịch vụ thực hiện, hệ thống phải thiết kế cơ chế ủy quyền và audit thể hiện rõ hai chủ thể đó.

Client Credentials cũng không có nghĩa mọi API đều nên cấp quyền rộng cho client. AS cần giới hạn client được phép dùng grant này, scope, audience, thời hạn token và chính sách theo workload. Resource server phải kiểm tra quyền trên từng hành động. Khi môi trường hỗ trợ, có thể dùng workload identity, khóa bất đối xứng hoặc mTLS thay cho secret tĩnh dùng chung.

## 8. Access token có thể đại diện cho người dùng hoặc client

Access token là thông tin xác thực để resource server quyết định có cho phép truy cập tài nguyên hay không. Token có thể biểu diễn quyền được ủy quyền bởi người dùng hoặc quyền của chính client, tùy grant, issuer và hồ sơ token. Vì thế, API không nên mặc định mọi access token đều đại diện cho một người dùng.

| Tình huống | Danh tính/ủy quyền được biểu diễn | Hệ quả khi audit và phân quyền |
|---|---|---|
| Authorization Code có người dùng | Client truy cập thay mặt người dùng theo quyền đã cấp. | Ghi nhận cả người dùng và client khi thông tin token/chính sách cho phép. |
| Client Credentials | Client/workload truy cập bằng quyền của chính nó. | Ghi nhận workload/service account; không gán mặc định cho người dùng cuối. |
| Token trao đổi hoặc ủy quyền nâng cao | Có thể có cả chủ thể, client khởi tạo và chuỗi ủy quyền. | Tuân theo profile và claim của issuer; không tự suy diễn quan hệ từ tên claim. |

Nếu access token là JWT, API cần xác minh chữ ký, issuer, audience, thời hạn, loại token và claim quyền theo hợp đồng đã thống nhất. Nếu token là opaque, API có thể dùng introspection hoặc cơ chế tra cứu trạng thái do AS cung cấp. Claim `sub` hoặc các claim định danh có ý nghĩa theo profile token; không mặc định `sub` luôn là con người hoặc luôn là client.

ID token không phải access token. ID token được phát hành cho client OIDC để truyền kết quả xác thực người dùng; access token được phát hành cho resource server để truy cập API. Dùng ID token thay access token có thể làm API chấp nhận sai đối tượng nhận và nhầm mục đích của token.

## 9. Những nhầm lẫn và rủi ro thường gặp

| Nhầm lẫn/rủi ro | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Coi `client_id` là bí mật | Bất kỳ ai biết ID đều có thể tự nhận là client nếu không có kiểm soát bổ sung. | Coi client ID là định danh công khai; áp dụng xác thực client hoặc PKCE phù hợp. |
| Nhúng client secret vào SPA hoặc ứng dụng di động | Secret có thể bị trích xuất và dùng để giả mạo client. | Đăng ký public client; không dựa vào secret nhúng; dùng PKCE. |
| Coi người dùng đăng nhập thành công là client đã được xác thực | Tài khoản người dùng và ứng dụng là hai chủ thể độc lập. | Kiểm tra client tại token endpoint theo phương thức đã đăng ký. |
| Coi client xác thực thành công là người dùng đã đăng nhập | Client Credentials có thể hoạt động khi không có người dùng. | Dùng OIDC khi cần danh tính người dùng; kiểm tra ID token. |
| Dùng client secret thay mật khẩu người dùng | Làm lộ bí mật ứng dụng và phá vỡ ranh giới trách nhiệm. | Tách kho bí mật client khỏi hệ thống xác thực tài khoản người dùng. |
| Dùng ID token để gọi API | Token có audience và mục đích dành cho RP. | Gửi access token đến API và xác minh audience của API. |
| Bỏ qua PKCE vì đã có client secret | Code vẫn có thể bị chặn hoặc luồng có thể bị cấu hình sai; PKCE bảo vệ một rủi ro riêng. | Dùng PKCE cho Authorization Code Flow, kể cả khi client có xác thực. |
| Chấp nhận token mà không xác minh loại và audience | Token dành cho client hoặc API khác có thể bị dùng sai ngữ cảnh. | Xác minh issuer, audience, thời hạn, loại token và quyền theo hợp đồng. |
| Dùng một client chung cho nhiều ứng dụng | Khó giới hạn quyền, thu hồi, audit và điều tra sự cố theo từng ứng dụng. | Đăng ký client riêng theo ứng dụng/môi trường và cấp quyền tối thiểu. |
| Không xoay hoặc thu hồi thông tin xác thực client | Secret/khóa bị lộ có thể tiếp tục được sử dụng. | Quản lý vòng đời secret, khóa và chứng thư; thu hồi ngay khi nghi ngờ bị lộ. |

Một số biện pháp bổ sung:

- Đăng ký redirect URI cụ thể, kiểm tra chính xác callback và tránh open redirect.
- Tạo state ngẫu nhiên, ràng buộc với phiên đăng nhập và kiểm tra khi nhận callback; dùng nonce trong OIDC và so khớp với ID token.
- Dùng Authorization Code với PKCE (`S256`) cho ứng dụng có người dùng, đặc biệt public client.
- Giới hạn grant, scope và audience theo từng client; không cấp quyền chỉ dựa trên tên ứng dụng hoặc thông tin do client tự khai.
- Bảo vệ client secret, khóa riêng và chứng thư trong kho phù hợp; giới hạn người/quy trình có thể truy cập và ghi nhận việc luân chuyển.
- Dùng TLS cho endpoint; không đưa authorization code, access token, refresh token hoặc client secret vào URL hay log.
- Kiểm tra quyền tại resource server cho từng tài nguyên và hành động, kể cả khi client đã ẩn chức năng trên giao diện.
- Theo dõi các lần xác thực client thất bại, việc dùng secret/khóa bất thường, token có audience sai và hành vi sử dụng scope ngoài dự kiến.

## 10. Chọn mô hình theo loại ứng dụng

| Ứng dụng | Xác thực người dùng | Xác thực client / cách lấy token |
|---|---|---|
| Web app có backend | OIDC tại OP; backend xác minh ID token rồi tạo phiên ứng dụng. | Backend thường là confidential client; xác thực tại token endpoint bằng phương thức đã đăng ký. |
| SPA chạy trong trình duyệt | OIDC qua trình duyệt; client kiểm tra phản hồi theo cấu hình. | Là public client; dùng Authorization Code + PKCE, không nhúng client secret. Cân nhắc BFF để giữ token ở backend. |
| Ứng dụng di động | OIDC qua trình duyệt hệ thống hoặc user agent phù hợp. | Là public client; dùng Authorization Code + PKCE, bảo vệ token bằng kho lưu trữ an toàn của hệ điều hành. |
| Dịch vụ backend gọi API thay mặt người dùng | Người dùng xác thực qua OIDC và cấp quyền cho client. | Backend confidential client xác thực khi đổi code; access token đại diện quyền được ủy quyền. |
| Dịch vụ gọi dịch vụ | Thường không có người dùng trong giao dịch. | Dùng Client Credentials hoặc workload identity; token đại diện client/workload với quyền giới hạn. |
| Ứng dụng desktop phân phối rộng | Người dùng xác thực qua OP. | Thường là public client; không coi secret đóng gói trong ứng dụng là bí mật; dùng PKCE. |

Với web app có backend, frontend và backend có thể là hai thành phần với ranh giới tin cậy khác nhau. Frontend không cần biết client secret; backend giữ thông tin xác thực và token, còn trình duyệt nhận cookie phiên có thuộc tính bảo vệ phù hợp. Với SPA hoặc ứng dụng di động, PKCE giúp ràng buộc authorization code với giao dịch của client. Với dịch vụ gọi dịch vụ, workload identity giúp AS xác định workload mà không cần giả lập người dùng.

## 11. Ví dụ tổng hợp: nhân viên dùng ứng dụng và dịch vụ nền

Một công ty có ứng dụng quản lý công việc trên điện thoại và dịch vụ nền tổng hợp báo cáo.

Khi nhân viên mở ứng dụng, ứng dụng di động khởi tạo OIDC Authorization Code Flow với PKCE. Nhân viên xác thực tại OP bằng passkey và chấp thuận scope cần thiết. OP chuyển code về ứng dụng. Ứng dụng gửi code cùng verifier đến token endpoint; vì ứng dụng di động là public client nên không gửi một client secret dùng chung. AS kiểm tra PKCE, code và các ràng buộc giao dịch rồi trả ID token và access token. Ứng dụng xác minh ID token để biết người dùng đã đăng nhập, sau đó dùng access token gọi API. API xác minh token và kiểm tra quyền đọc công việc của nhân viên.

Vào ban đêm, dịch vụ tổng hợp báo cáo chạy tự động. Không có nhân viên nào đăng nhập vào giao dịch này. Dịch vụ dùng danh tính workload đã đăng ký để xác thực với AS theo phương thức được cấu hình và yêu cầu access token qua Client Credentials. Token đại diện cho dịch vụ và chỉ có quyền ghi báo cáo. API ghi nhận dịch vụ là chủ thể gọi, không gán hành động đó cho nhân viên vừa dùng ứng dụng.

Hai giao dịch có thể truy cập cùng một hệ thống API, nhưng danh tính, grant và quyền khác nhau. Nếu audit chỉ ghi “đã gọi API” mà không phân biệt người dùng và workload, nhóm vận hành sẽ khó điều tra ai đã khởi tạo hành động, thành phần nào thực hiện và quyền nào được sử dụng.

## 12. Nguyên tắc cần ghi nhớ

1. Xác thực người dùng trả lời “ai đang đăng nhập?”; xác thực client trả lời “ứng dụng nào đang gửi yêu cầu?”.
2. `client_id` là định danh công khai của client, không phải bằng chứng xác thực và không phải secret.
3. Public client không thể giữ secret dùng chung một cách đáng tin cậy; confidential client có thể dùng secret, khóa riêng hoặc chứng thư được bảo vệ.
4. Trong OIDC, OP xác thực người dùng và client xác minh ID token; client authentication là bước riêng, thường tại token endpoint.
5. Authorization Code với PKCE bảo vệ việc đổi code. PKCE không xác thực người dùng và không thay thế phương thức xác thực confidential client.
6. Client Credentials cấp token cho chính client/workload, không tạo phiên đăng nhập người dùng.
7. Access token có thể đại diện quyền của người dùng hoặc client tùy grant và profile; API phải xác minh đúng token, audience và quyền.
8. Tách đăng ký, bí mật, quyền và log theo từng client để có thể giới hạn, thu hồi và điều tra sự cố rõ ràng.

Khi thiết kế một luồng truy cập, hãy xác định riêng người dùng, client, issuer và resource server; chỉ rõ mỗi bên cần chứng minh điều gì, cho ai và ở bước nào. Cách phân định này giúp hệ thống không nhầm đăng nhập của con người với danh tính của phần mềm, đồng thời giữ quyền truy cập API đúng với chủ thể và mục đích đã được cấp.
