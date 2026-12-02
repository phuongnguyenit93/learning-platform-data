# OAuth callback: điểm tiếp nhận phản hồi xác thực và cấp quyền

**OAuth callback** là endpoint hoặc URI mà ứng dụng đăng ký để nhận phản hồi từ authorization server sau khi người dùng hoàn tất hoặc từ chối một bước cấp quyền. Trong luồng Authorization Code, trình duyệt được chuyển hướng từ authorization server về callback URI cùng authorization code và giá trị state; ứng dụng dùng code để yêu cầu token qua token endpoint. Khi sử dụng OpenID Connect (OIDC), callback cũng là một phần của luồng đăng nhập và ứng dụng cần xác minh ID token theo các quy tắc của OIDC.

Callback là một điểm vào quan trọng trong bề mặt tấn công danh tính. Nó nhận dữ liệu từ trình duyệt sau một luồng đi qua nhiều miền tin cậy: ứng dụng, trình duyệt, identity provider và có thể cả hệ thống quản lý phiên. Nếu ứng dụng xử lý sai state, redirect URI, authorization code hoặc token, kẻ tấn công có thể tìm cách gắn phiên đăng nhập sai người dùng, chiếm liên kết tài khoản, làm lộ code hoặc chuyển người dùng đến đích không mong muốn.

OAuth 2.0 là framework ủy quyền; bản thân OAuth không định nghĩa cách xác thực người dùng cuối. Khi ứng dụng cần đăng nhập người dùng, thường sử dụng OpenID Connect trên OAuth 2.0. Cần phân biệt access token dùng để gọi resource server với ID token dùng để cung cấp thông tin xác thực theo OIDC. Không được xem hai loại token này là thay thế cho nhau.

## Callback nằm ở đâu trong luồng OAuth?

Trong Authorization Code flow, ứng dụng chuyển người dùng đến authorization endpoint của nhà cung cấp danh tính hoặc authorization server. Sau khi người dùng đăng nhập và đồng ý cấp quyền (nếu cần), authorization server chuyển trình duyệt về redirect URI đã đăng ký. Callback nhận phản hồi, kiểm tra tính liên kết với giao dịch đã khởi tạo, rồi đổi code lấy token qua một kết nối phía máy chủ hoặc qua client phù hợp với loại ứng dụng.

~~~mermaid
sequenceDiagram
    participant U as Người dùng / trình duyệt
    participant C as Ứng dụng client
    participant AS as Authorization server
    participant T as Token endpoint
    U->>C: Mở chức năng đăng nhập
    C->>C: Tạo state, PKCE verifier và nonce nếu dùng OIDC
    C-->>U: Chuyển hướng đến authorization endpoint
    U->>AS: Yêu cầu authorization
    AS->>U: Đăng nhập và consent
    AS-->>U: Redirect về callback với code và state
    U->>C: Gửi request đến callback
    C->>C: Kiểm tra state và giao dịch đang chờ
    C->>T: Đổi code bằng verifier và client authentication phù hợp
    T-->>C: Token response
    C->>C: Xác minh token / nonce theo OIDC nếu áp dụng
    C->>C: Tạo phiên ứng dụng mới
    C-->>U: Chuyển đến trang nội bộ đã được xác định
~~~

Các bước có thể khác nhau theo loại client:

- **Ứng dụng web phía máy chủ (confidential client):** server giữ client credential, nhận callback và đổi code ở backend. Client secret phải được bảo vệ trong secret manager hoặc cơ chế quản lý bí mật phù hợp.
- **Ứng dụng SPA (public client):** không thể giữ client secret an toàn trong mã chạy trên trình duyệt. Cần dùng Authorization Code với PKCE và cấu hình redirect URI dành cho SPA theo hướng dẫn của authorization server.
- **Ứng dụng di động (public client):** thường dùng PKCE và redirect URI phù hợp như verified app link/universal link hoặc custom scheme được đăng ký. Cần bảo vệ liên kết giữa callback và ứng dụng dự kiến nhận nó.

Không nên sử dụng Implicit flow cho ứng dụng mới. Với các luồng hiện đại, Authorization Code cùng PKCE là lựa chọn phổ biến cho cả public client và confidential client.

## Những thành phần cần kiểm kê quanh callback

Callback không chỉ là một đường dẫn. Cần kiểm kê các thành phần có thể ảnh hưởng đến việc nhận và xử lý phản hồi.

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Client application | Web app, SPA, mobile app, desktop app | Ứng dụng thuộc nhóm nào? Ai sở hữu và vận hành? |
| Redirect URI | https://app.example.com/auth/callback | URI chính xác nào được đăng ký? Có môi trường riêng không? |
| Authorization endpoint | Endpoint bắt đầu luồng cấp quyền | Issuer nào được tin cậy? Client có dùng đúng endpoint không? |
| Callback route | Route nhận code, state hoặc error | Route có được công khai đúng mục đích và chỉ nhận phản hồi phù hợp không? |
| Token endpoint | Endpoint đổi code lấy token | Kết nối TLS, client authentication và PKCE được xử lý thế nào? |
| State transaction | Bản ghi giao dịch đăng nhập đang chờ | State được tạo, ràng buộc với trình duyệt và dùng một lần ra sao? |
| PKCE verifier | Bí mật tạm thời của giao dịch | Verifier được lưu ở đâu, sống bao lâu và có bị lộ qua log không? |
| OIDC nonce | Giá trị liên kết ID token với yêu cầu đăng nhập | Nonce có được kiểm tra trong ID token không? |
| Session store | Cookie, session database hoặc token session | Phiên mới được tạo và thu hồi như thế nào? |
| Post-login destination | Trang người dùng được chuyển đến sau callback | Đích đến có được giới hạn để tránh open redirect không? |
| Audit và telemetry | Log đăng nhập, lỗi callback, token exchange | Có thể truy vết mà không ghi code, token hoặc secret không? |

Một ứng dụng có thể đăng ký nhiều callback URI cho development, staging, production hoặc nhiều client khác nhau. Mỗi URI cần có mục đích và chủ sở hữu rõ ràng. Không dùng callback production chung cho môi trường thử nghiệm nếu điều đó làm mờ ranh giới giữa client, dữ liệu và phiên.

## Vai trò của redirect URI

Redirect URI là địa chỉ mà authorization server được phép chuyển trình duyệt về sau khi xử lý yêu cầu. Authorization server cần so khớp URI nhận được với URI đã đăng ký theo quy tắc chính xác của nền tảng và đặc tả áp dụng. Việc so khớp lỏng lẻo, wildcard quá rộng hoặc cho phép client tự chỉ định đích có thể tạo điều kiện cho authorization response bị chuyển đến nơi không mong muốn.

Các nguyên tắc cần kiểm tra:

- Đăng ký redirect URI cụ thể, có scheme, hostname, port và path phù hợp; tránh wildcard nếu không thực sự cần.
- Dùng HTTPS cho callback web trong môi trường thực tế, ngoại trừ các trường hợp loopback được đặc tả cho ứng dụng native.
- Không nhận một URL callback tùy ý từ query parameter rồi chuyển authorization response đến đó.
- Tách redirect URI theo client và môi trường khi cần, tránh dùng một URI chung cho nhiều hệ thống có mức tin cậy khác nhau.
- Kiểm soát thay đổi danh sách redirect URI tại control plane của identity provider.
- Khi ngừng một ứng dụng hoặc môi trường, gỡ callback URI không còn cần thiết và thu hồi credential liên quan.

Redirect URI được kiểm tra tại authorization server không đồng nghĩa ứng dụng đã an toàn với mọi điều hướng sau đăng nhập. Ứng dụng vẫn cần kiểm tra tham số return URL hoặc destination nội bộ. Nếu cho phép chuyển hướng đến địa chỉ do người dùng kiểm soát, callback có thể trở thành mắt xích trong một open redirect.

## State: liên kết callback với giao dịch do ứng dụng khởi tạo

Giá trị **state** được client tạo trước khi chuyển người dùng đến authorization server và gửi lại trong authorization request. Authorization server trả lại giá trị này trong authorization response. Ứng dụng so sánh state nhận được với giao dịch đang chờ do chính ứng dụng tạo.

State giúp chống giả mạo request và liên kết response với phiên trình duyệt đã khởi tạo luồng đăng nhập. Một cách triển khai thường dùng là tạo giá trị ngẫu nhiên, khó đoán, thời hạn ngắn và chỉ dùng một lần; lưu bản ghi giao dịch phía server hoặc trong vùng lưu trữ an toàn gắn với trình duyệt; sau đó kiểm tra và tiêu thụ bản ghi khi callback đến.

Những điểm cần chú ý:

- State phải được tạo bằng bộ sinh số ngẫu nhiên mật mã phù hợp.
- Không dùng giá trị cố định, tuần tự hoặc dễ đoán.
- State cần được ràng buộc với browser session hoặc transaction cụ thể.
- So sánh chính xác state trước khi xử lý code hoặc error response.
- Từ chối state thiếu, sai, hết hạn hoặc đã được sử dụng.
- Xóa/đánh dấu giao dịch đã tiêu thụ để ngăn replay.
- Không đưa dữ liệu nhạy cảm trực tiếp vào state; nếu cần mang ngữ cảnh, dùng một mã tham chiếu ngẫu nhiên đến dữ liệu phía server.

Không nên chỉ kiểm tra rằng tham số state có tồn tại. Giá trị trả về phải khớp với giao dịch đã được tạo trước đó và chưa được sử dụng.

## PKCE: bảo vệ authorization code

**Proof Key for Code Exchange (PKCE)** bổ sung một cơ chế chứng minh rằng client đổi code chính là client đã khởi tạo authorization request. Client tạo một code verifier ngẫu nhiên, sau đó tạo code challenge từ verifier và gửi challenge trong authorization request. Khi đổi code tại token endpoint, client gửi verifier; authorization server kiểm tra verifier khớp với challenge đã lưu.

Với phương thức S256, code challenge được tạo bằng cách băm SHA-256 verifier rồi mã hóa Base64URL không padding. Không nên dùng phương thức plain khi S256 được hỗ trợ.

PKCE đặc biệt quan trọng với public client vì chúng không thể giữ client secret an toàn. PKCE cũng là lớp bảo vệ hữu ích cho confidential client. Tuy nhiên, PKCE không thay thế state, redirect URI validation, token validation hoặc kiểm tra phiên.

Các điểm cần kiểm kê:

- Client có tạo verifier mới cho mỗi giao dịch không?
- Verifier có đủ độ ngẫu nhiên và nằm trong thời hạn giao dịch không?
- Challenge method có dùng S256 không?
- Verifier có được bảo vệ khỏi log, analytics, URL và script không tin cậy không?
- Authorization server có bắt buộc kiểm tra PKCE cho client phù hợp không?
- Code có bị ràng buộc với client, redirect URI và PKCE transaction không?

## Nonce và xác minh OpenID Connect

Khi dùng OIDC, client có thể gửi **nonce** trong authentication request. Authorization server đưa nonce tương ứng vào ID token; client so sánh giá trị nhận được với nonce đã tạo để liên kết ID token với giao dịch đăng nhập. Nonce giúp giảm nguy cơ phát lại ID token trong ngữ cảnh khác.

Khi nhận ID token, client cần xác minh theo OIDC, bao gồm:

- Chữ ký token dựa trên khóa tin cậy của issuer và thuật toán được chấp nhận.
- Issuer (iss) khớp với issuer đã cấu hình và được tin cậy.
- Audience (aud) chứa client ID của ứng dụng; kiểm tra azp khi áp dụng, đặc biệt khi có nhiều audience.
- Thời hạn exp và các điều kiện thời gian liên quan.
- Nonce khớp với nonce của giao dịch nếu đã gửi.
- Các claim bắt buộc và quy tắc bổ sung theo loại flow hoặc yêu cầu ứng dụng.

Không chỉ giải mã JWT rồi tin nội dung. Giải mã không xác minh chữ ký. Cũng không dùng access token như bằng chứng đăng nhập người dùng nếu ứng dụng cần xác minh danh tính theo OIDC. Access token được phát hành để resource server kiểm tra và cần được xử lý theo audience, scope và định dạng do authorization server quy định.

Với OAuth 2.0 không dùng OIDC, không có ID token hay nonce theo OIDC. Client vẫn cần kiểm tra state, PKCE và các điều kiện của authorization response; token được sử dụng theo mục đích và quy tắc của resource server.

## Xác minh issuer và phòng chống authorization server mix-up

Ứng dụng có thể hỗ trợ nhiều identity provider hoặc authorization server. Nếu callback không xác định chính xác authorization server đã khởi tạo giao dịch, một response có thể bị gửi nhầm đến client hoặc token endpoint của issuer khác. Đây là dạng rủi ro thường được gọi là authorization server mix-up.

Để giảm rủi ro:

- Lưu issuer và cấu hình endpoint cùng transaction khi bắt đầu luồng.
- Chỉ chấp nhận response thuộc issuer đã chọn cho giao dịch đó.
- Dùng cơ chế issuer identification trong authorization response nếu authorization server hỗ trợ, theo đặc tả phù hợp.
- Có thể dùng redirect URI riêng cho từng issuer khi kiến trúc và đặc tả yêu cầu.
- Không chọn token endpoint dựa trên dữ liệu không được xác minh từ callback.
- Xác minh issuer trong ID token khi dùng OIDC.

Không để một tham số do trình duyệt gửi quyết định tùy ý nơi ứng dụng gửi authorization code. Token exchange phải dùng endpoint được xác định từ cấu hình tin cậy và transaction đã khởi tạo.

## Xử lý authorization code và token response

Authorization code là thông tin tạm thời để đổi token. Code thường có thời hạn ngắn, dùng một lần và được ràng buộc với client cùng redirect URI theo triển khai của authorization server. Dù code không phải access token, việc lộ code vẫn có thể gây rủi ro nếu kẻ khác có thể hoàn tất token exchange.

Khi xử lý callback:

1. Xác định transaction đang chờ và kiểm tra state.
2. Kiểm tra response đến từ issuer và redirect URI dự kiến.
3. Nếu response chứa error, xử lý lỗi theo transaction hợp lệ và không giả định người dùng đã đăng nhập.
4. Nếu response chứa code, đổi code tại token endpoint bằng PKCE verifier và client authentication phù hợp với loại client.
5. Kiểm tra token response và xác minh ID token nếu dùng OIDC.
6. Chỉ sau khi xác minh thành công mới tạo phiên ứng dụng đã đăng nhập.
7. Đánh dấu transaction đã sử dụng và xóa dữ liệu tạm thời.

Token endpoint phải được gọi qua TLS. Confidential client cần bảo vệ client secret hoặc phương thức client authentication tương ứng. Public client không được nhúng client secret cố định trong ứng dụng phân phối cho người dùng. Không gửi code hoặc token qua dịch vụ phân tích, URL chuyển hướng ngoài dự kiến hoặc log.

## Các rủi ro thường gặp ở OAuth callback

| Rủi ro | Nguyên nhân | Kiểm soát cần có |
|---|---|---|
| Login CSRF | Callback chấp nhận response không gắn với giao dịch do trình duyệt hiện tại khởi tạo | State ngẫu nhiên, ràng buộc với browser transaction và kiểm tra một lần |
| Authorization code injection | Code từ một giao dịch hoặc client khác bị đưa vào callback | State, PKCE, client/redirect binding và issuer validation |
| PKCE downgrade hoặc thiếu PKCE | Client không yêu cầu challenge hoặc chấp nhận verifier không phù hợp | Bắt buộc PKCE với public client, dùng S256 và kiểm thử negative case |
| Open redirect | Tham số return URL cho phép chuyển người dùng đến domain không tin cậy | Chỉ cho phép route nội bộ hoặc allowlist đích đã xác minh |
| Redirect URI mismatch | Callback được đăng ký quá rộng hoặc ứng dụng dùng URI khác với transaction | So khớp redirect URI chính xác và tách theo client/môi trường |
| Authorization server mix-up | Response của issuer khác bị xử lý như giao dịch hiện tại | Ràng buộc issuer với transaction, kiểm tra issuer response/ID token |
| Token hoặc code leakage | Code, token, state hoặc verifier xuất hiện trong log, history, referrer hay telemetry | Redaction, hạn chế lưu URL, Referrer-Policy và xử lý callback tối thiểu |
| Replay | Callback hoặc code đã xử lý được gửi lại | Code dùng một lần, transaction state một lần, chống replay và xử lý idempotent |
| Session fixation | Ứng dụng giữ nguyên session ID trước và sau đăng nhập | Tạo/rotate session ID sau xác thực thành công |
| Account linking sai | Ứng dụng liên kết tài khoản bên ngoài mà không xác minh đúng chủ thể và ý định | Xác thực lại tài khoản hiện tại, kiểm tra issuer/subject và yêu cầu xác nhận phù hợp |
| Error handling yếu | Error response làm lộ thông tin hoặc bị coi là đăng nhập thành công | Kiểm tra state, xử lý error riêng, thông báo tối thiểu và log an toàn |

Không phải mọi lỗi callback đều có thể khai thác độc lập. Cần xem xét cách ứng dụng lưu transaction, loại client, cơ chế của authorization server, phiên hiện tại và tài sản mà phiên có thể truy cập.

## Thiết kế bản ghi OAuth callback inventory

Callback nên có bản ghi riêng trong inventory danh tính hoặc liên kết với application/client record.

| Trường | Nội dung cần ghi |
|---|---|
| Callback ID | Định danh ổn định của callback |
| Client ID | Định danh OAuth/OIDC client, không ghi client secret |
| Application owner | Nhóm nghiệp vụ và nhóm kỹ thuật chịu trách nhiệm |
| Client type | Confidential web, SPA, native/mobile hoặc loại khác |
| Issuer | Authorization server/IdP được tin cậy |
| Authorization endpoint | Endpoint bắt đầu authorization request |
| Token endpoint | Endpoint đổi code lấy token |
| Redirect URI | URI chính xác đã đăng ký theo môi trường |
| Flow và response mode | Authorization Code, PKCE, OIDC; query hoặc form_post nếu áp dụng |
| State handling | Nguồn ngẫu nhiên, nơi lưu transaction, TTL và quy tắc dùng một lần |
| PKCE | Challenge method, nơi lưu verifier và chính sách bắt buộc |
| OIDC nonce | Cách tạo, lưu và xác minh nonce |
| Token validation | Chữ ký, issuer, audience, expiry, nonce và claim |
| Session handling | Tạo mới, rotate, cookie, logout và thu hồi |
| Post-login destination | Quy tắc cho phép route đích sau callback |
| Logging | Sự kiện, redaction, retention và quyền truy cập |
| Lifecycle | Active, migration, deprecated hoặc retired |
| Last verified | Thời điểm kiểm tra và bằng chứng |

Không lưu access token, refresh token, ID token, authorization code, client secret, PKCE verifier hoặc private key vào inventory. Chỉ lưu metadata, chính sách và tham chiếu đến hệ thống quản lý bí mật phù hợp.

## Quy trình kiểm kê và xác minh OAuth callback

### 1. Xác định phạm vi ứng dụng và issuer

Liệt kê ứng dụng, môi trường, client ID, issuer, tenant và callback URI được sử dụng. Phân biệt ứng dụng web phía server, SPA, mobile và tích hợp đối tác. Xác nhận quyền quản trị cấu hình tại IdP và nhóm chịu trách nhiệm ứng dụng.

### 2. Thu thập cấu hình đăng ký

Đối chiếu danh sách redirect URI, grant type, response type, client authentication, PKCE requirement, scope, consent và endpoint discovery. Lấy dữ liệu từ nguồn quản trị chính thức của IdP và cấu hình ứng dụng. Ghi ngày thu thập và môi trường.

### 3. Lần theo transaction từ lúc bắt đầu đến callback

Xác định nơi tạo state, PKCE verifier và nonce; cách lưu chúng; TTL; cách liên kết với browser session; và hành vi khi người dùng mở nhiều tab hoặc khởi tạo nhiều giao dịch đồng thời. Đảm bảo mỗi transaction có dữ liệu riêng và không ghi đè lẫn nhau.

### 4. Kiểm tra redirect và issuer binding

Xác minh URI được gửi trong authorization request khớp chính xác với URI đã đăng ký và được lưu trong transaction. Kiểm tra issuer nào đã khởi tạo giao dịch và token endpoint nào sẽ được dùng. Kiểm tra mọi tham số đích sau đăng nhập có giới hạn phù hợp.

### 5. Kiểm tra state, PKCE và nonce

Xác minh state được kiểm tra trước khi xử lý response; code không thể đổi nếu verifier không khớp; nonce trong ID token khớp với transaction; và giá trị đã dùng không thể tái sử dụng. Kiểm tra trường hợp thiếu, sai, hết hạn, replay hoặc response đến sai browser transaction.

### 6. Xác minh token và session

Với OIDC, kiểm tra chữ ký, issuer, audience, expiry, nonce và các claim bắt buộc. Xác minh ứng dụng chỉ tạo session sau khi toàn bộ bước cần thiết thành công, thay session ID cũ và đặt cookie theo chính sách. Đánh giá logout, session timeout và thay đổi quyền.

### 7. Kiểm tra log, lỗi và điều hướng

Đảm bảo log không chứa code, token, verifier, client secret hoặc dữ liệu người dùng không cần thiết. Kiểm tra lỗi access_denied, invalid_request và lỗi token exchange được xử lý an toàn. Kiểm tra callback không thể trở thành open redirect hoặc làm lộ thông tin qua trang lỗi.

### 8. Xác minh với owner và cập nhật inventory

Ghi nhận phát hiện, bằng chứng, client, issuer, môi trường, callback URI, mức tác động, owner và thời hạn xử lý. Xác nhận các callback cũ hoặc môi trường đã ngừng được gỡ khỏi IdP và ứng dụng. Cập nhật inventory sau mỗi thay đổi cấu hình.

## Ví dụ: đăng nhập OIDC cho cổng khách hàng

Một cổng khách hàng sử dụng OIDC Authorization Code flow. Người dùng bấm đăng nhập, ứng dụng tạo state ngẫu nhiên, PKCE verifier và nonce. Ứng dụng chuyển trình duyệt đến authorization endpoint của issuer đã cấu hình. Sau khi đăng nhập, IdP chuyển về callback đã đăng ký với code và state.

Ứng dụng kiểm tra state khớp transaction đang chờ và chưa được dùng. Backend đổi code tại token endpoint bằng PKCE verifier và client authentication dành cho confidential client. Sau khi nhận token response, ứng dụng xác minh chữ ký ID token, issuer, audience, thời hạn và nonce. Chỉ khi các bước này thành công, ứng dụng mới tạo session mới và chuyển người dùng đến trang tài khoản đã được xác định nội bộ.

| Bước | Dữ liệu hoặc quyết định | Kiểm soát |
|---|---|---|
| Bắt đầu | Client ID, issuer, redirect URI, state, challenge, nonce | Issuer và redirect URI từ cấu hình tin cậy; state/verifier/nonce mới cho mỗi transaction |
| Authorization response | Code, state hoặc error | State phải khớp transaction; kiểm tra issuer theo cơ chế hỗ trợ |
| Token exchange | Code, verifier và client authentication | TLS, verifier đúng, code chưa dùng và endpoint đúng issuer |
| OIDC validation | ID token | Chữ ký, iss, aud, exp, nonce và claim cần thiết |
| Tạo phiên | Principal đã xác minh | Rotate session ID, cookie bảo vệ và lưu phiên phù hợp |
| Điều hướng | Trang đích sau đăng nhập | Route nội bộ hoặc đích đã allowlist; không nhận URL tùy ý |

Nếu callback nhận một state không khớp, ứng dụng từ chối transaction và không đổi code. Nếu token exchange thất bại hoặc ID token không hợp lệ, ứng dụng không tạo phiên đăng nhập. Log ghi transaction ID, issuer, client, kết quả và mã lỗi tổng quát; không ghi authorization code, token hoặc verifier.

## Kiểm thử OAuth callback trong phạm vi được phép

Kiểm thử cần dùng ứng dụng, IdP, client, tài khoản và môi trường đã được phê duyệt. Ưu tiên tenant hoặc tài khoản thử nghiệm. Không thử nghiệm bằng cách chiếm tài khoản người khác, thu thập token thật hoặc chuyển authorization response đến hệ thống không thuộc phạm vi.

Các trường hợp kiểm tra phù hợp gồm:

- Callback thiếu state, state sai, state hết hạn hoặc state đã dùng.
- Callback nhận code nhưng không có transaction tương ứng.
- PKCE verifier không khớp hoặc bị thiếu trong luồng yêu cầu PKCE.
- Redirect URI không đúng với URI đã đăng ký.
- Response đến từ issuer không thuộc transaction.
- ID token sai chữ ký, issuer, audience, expiry hoặc nonce trong môi trường kiểm thử.
- Authorization server trả error response; ứng dụng không tạo session.
- Người dùng mở nhiều giao dịch đăng nhập đồng thời trong các tab khác nhau.
- Callback bị gửi lại sau khi transaction đã hoàn tất.
- Tham số return destination chứa URL ngoài allowlist.
- Session ID trước và sau đăng nhập có được thay đổi theo chính sách không.
- Log, analytics và error page không chứa code, token, verifier hoặc secret.

Ghi kết quả mong đợi, kết quả thực tế, bằng chứng tối thiểu, phạm vi và giới hạn. Một lỗi được xác minh cần liên kết với client, issuer, callback URI, phiên bản ứng dụng và tài sản mà session có thể truy cập.

## Duy trì callback theo vòng đời ứng dụng

OAuth callback thay đổi khi ứng dụng thêm môi trường, chuyển domain, thay IdP, đổi client type hoặc chuyển đổi grant flow. Cần cập nhật inventory khi:

- Thêm hoặc gỡ redirect URI.
- Thay issuer, authorization endpoint hoặc token endpoint.
- Chuyển từ implicit hoặc flow cũ sang Authorization Code với PKCE.
- Thay đổi client authentication, scope, consent hoặc token validation.
- Thay đổi session cookie, domain, callback route hoặc post-login destination.
- Ứng dụng mobile thay custom scheme hoặc verified app/universal link.
- Ngừng ứng dụng, tenant, môi trường hoặc tích hợp đối tác.

Mọi thay đổi redirect URI hoặc client policy cần được review và phê duyệt phù hợp. Khi ngừng ứng dụng, thu hồi credential, refresh token và grant còn hiệu lực theo quy trình; gỡ callback URI cũ; xóa route không còn dùng; và xác minh không còn consumer phụ thuộc.

Các chỉ số hữu ích gồm số client có callback đã xác minh, tỷ lệ callback dùng HTTPS ở web, tỷ lệ public client bắt buộc PKCE, số redirect URI wildcard hoặc không rõ owner, số client không còn sử dụng nhưng vẫn đăng ký, số lỗi state/nonce, số callback thất bại do cấu hình và thời gian xử lý callback URI không còn cần thiết.

## Những nhầm lẫn thường gặp

- **OAuth là giao thức đăng nhập.** OAuth 2.0 chủ yếu là framework ủy quyền; OIDC bổ sung lớp xác thực người dùng.
- **Callback chỉ là trang chuyển hướng.** Đây là endpoint nhận dữ liệu từ luồng cấp quyền và cần kiểm tra transaction, issuer, code và token.
- **Chỉ cần state tồn tại là đủ.** State phải khớp với giá trị ngẫu nhiên đã lưu cho transaction của trình duyệt và chỉ được dùng một lần.
- **PKCE thay thế state.** PKCE bảo vệ authorization code; state liên kết response với transaction và giúp chống CSRF. Hai cơ chế có mục đích bổ sung.
- **Client secret có thể nhúng trong SPA hoặc mobile app.** Ứng dụng public không thể giữ secret cố định an toàn; dùng PKCE và cấu hình public client.
- **Giải mã JWT là đã xác minh token.** Cần kiểm tra chữ ký, issuer, audience, thời hạn, nonce và các claim theo đặc tả.
- **Access token và ID token giống nhau.** Chúng phục vụ mục đích và audience khác nhau.
- **Redirect URI wildcard giúp cấu hình dễ hơn.** Wildcard rộng làm tăng nguy cơ response đến đích không mong muốn.
- **Có thể dùng URL return do người dùng gửi để điều hướng sau đăng nhập.** Chỉ cho phép route nội bộ hoặc đích đã xác minh để tránh open redirect.
- **Callback thành công đồng nghĩa session an toàn.** Cần rotate session ID, đặt cookie đúng và bảo vệ phiên sau đăng nhập.
- **Log callback toàn bộ request giúp debug.** Code, token, state và verifier có thể trở thành bí mật nếu bị ghi vào log.

## Tự kiểm tra

1. OAuth 2.0 khác OIDC ở mục đích nào? Khi nào ứng dụng cần xác minh ID token?
2. State liên kết callback với giao dịch nào và vì sao cần dùng một lần?
3. PKCE bảo vệ authorization code như thế nào? Vì sao public client cần PKCE?
4. Nonce được dùng ở đâu trong OIDC và cần được kiểm tra với giá trị nào?
5. Vì sao redirect URI cần được đăng ký và so khớp chặt chẽ?
6. Những kiểm tra nào cần thực hiện trước khi tạo session sau callback?
7. Vì sao không được lưu code, token hoặc PKCE verifier trong log?

## Kết luận

OAuth callback là điểm vào nhận authorization response và có thể dẫn đến việc tạo phiên đăng nhập hoặc cấp quyền truy cập. Quản lý an toàn cần kiểm kê client, issuer, redirect URI, transaction state, PKCE, nonce, token endpoint, session và đường điều hướng sau đăng nhập. State, PKCE, issuer/redirect validation và OIDC token validation giải quyết các rủi ro khác nhau và cần được phối hợp. Khi callback được kiểm thử trong phạm vi, log được bảo vệ và cấu hình được cập nhật theo vòng đời ứng dụng, tổ chức có thể giảm nguy cơ giả mạo response, lộ code, liên kết tài khoản sai và chiếm phiên.
