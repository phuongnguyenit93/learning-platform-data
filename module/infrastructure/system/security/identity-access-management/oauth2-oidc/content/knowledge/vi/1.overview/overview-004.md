# Đăng nhập liên kết, SSO và truy cập API khác nhau thế nào

Trong quản lý danh tính và truy cập (Identity and Access Management – IAM), ba khái niệm **đăng nhập liên kết**, **đăng nhập một lần (Single Sign-On – SSO)** và **truy cập API** thường xuất hiện cùng nhau. Chúng có liên quan nhưng trả lời những câu hỏi khác nhau:

- Đăng nhập liên kết trả lời: *Ứng dụng có thể tin kết quả xác thực do một nhà cung cấp danh tính khác đưa ra như thế nào?*
- SSO trả lời: *Sau khi người dùng đăng nhập một lần, họ có thể đi vào những ứng dụng nào khác mà không phải nhập lại thông tin đăng nhập?*
- Truy cập API trả lời: *Một ứng dụng hoặc dịch vụ được phép gọi tài nguyên nào, với quyền hạn nào?*

Phân biệt được ba mục tiêu này giúp chọn đúng giao thức, loại token và cách quản lý phiên. Trong phạm vi OAuth 2.0 và OpenID Connect (OIDC), OAuth 2.0 cung cấp cơ chế ủy quyền; OIDC bổ sung lớp xác thực danh tính trên OAuth 2.0. SSO thường là trải nghiệm được xây dựng nhờ một hệ thống định danh liên kết và phiên đăng nhập dùng chung, chứ bản thân SSO không phải một giao thức token riêng.

## 1. Ba khái niệm và mối quan hệ

### Đăng nhập liên kết (federated login)

Đăng nhập liên kết là cách một ứng dụng dựa vào một **nhà cung cấp danh tính (Identity Provider – IdP)** để xác thực người dùng. Ứng dụng cần đăng nhập được gọi là **bên dựa vào (Relying Party – RP)** hoặc ứng dụng khách OIDC. IdP thực hiện việc xác minh người dùng, sau đó gửi một thông điệp có thể kiểm chứng để RP biết danh tính đã được xác thực.

Ví dụ, một cổng học tập cho phép người dùng đăng nhập bằng tài khoản của tổ chức. Cổng học tập chuyển trình duyệt đến IdP của tổ chức. Người dùng xác thực tại IdP; cổng học tập nhận kết quả OIDC và tạo phiên đăng nhập riêng. Cổng học tập không cần nhận hoặc lưu mật khẩu của tài khoản tổ chức.

Đăng nhập liên kết thiết lập một quan hệ tin cậy giữa RP và IdP. Hai bên phải thống nhất issuer, endpoint, khóa ký, client ID, redirect URI và quy tắc kiểm tra token. Việc người dùng có tài khoản tại IdP không tự động có nghĩa họ được cấp quyền vào mọi ứng dụng liên kết; RP vẫn phải áp dụng chính sách cấp tài khoản, vai trò và quyền truy cập của mình.

### Đăng nhập một lần (SSO)

SSO là trải nghiệm cho phép người dùng truy cập nhiều ứng dụng trong một miền tin cậy sau một lần xác thực, thường nhờ phiên đăng nhập đang tồn tại tại IdP. Khi người dùng mở ứng dụng thứ hai, ứng dụng chuyển trình duyệt đến IdP. Nếu phiên tại IdP còn hợp lệ và chính sách cho phép, IdP có thể hoàn tất yêu cầu mà không yêu cầu người dùng nhập lại mật khẩu.

SSO thường dựa trên các thành phần sau:

- Một IdP hoặc hệ thống xác thực trung tâm có thể phục vụ nhiều ứng dụng.
- Quan hệ liên kết và cấu hình tin cậy giữa IdP với từng ứng dụng.
- Phiên đăng nhập của IdP được duy trì trong trình duyệt hoặc môi trường xác thực tương ứng.
- Một giao thức trao đổi kết quả xác thực, chẳng hạn OIDC hoặc SAML.

Vì vậy, **đăng nhập liên kết là cơ chế thiết lập và trao đổi niềm tin về danh tính; SSO là trải nghiệm đăng nhập được tạo ra khi nhiều ứng dụng dùng chung hệ thống xác thực**. Một ứng dụng có thể hỗ trợ đăng nhập liên kết nhưng người dùng vẫn phải xác thực lại nếu phiên IdP hết hạn, chính sách yêu cầu xác thực mạnh hơn hoặc ứng dụng yêu cầu đăng nhập mới.

SSO cũng không đồng nghĩa với một phiên duy nhất dùng chung cho tất cả ứng dụng. Mỗi ứng dụng thường tạo và quản lý phiên cục bộ của mình sau khi xác thực liên kết thành công. Phiên IdP và các phiên ứng dụng có thời hạn, cookie và quy tắc đăng xuất riêng.

### Truy cập API

Truy cập API là việc một **client** được cấp quyền gọi một **resource server** để đọc hoặc thay đổi tài nguyên. Client có thể là ứng dụng web, ứng dụng di động, tiến trình nền hoặc một dịch vụ khác. Resource server là API bảo vệ dữ liệu hoặc chức năng.

OAuth 2.0 cho phép client nhận **access token** từ Authorization Server (AS) và trình token đó cho resource server. Token thể hiện quyền mà client được cấp, trong phạm vi tài nguyên và thời hạn nhất định. API phải tự kiểm tra token và quyết định yêu cầu có được phép thực hiện hay không.

Truy cập API có thể thay mặt người dùng hoặc giữa hai dịch vụ:

- **Ủy quyền thay mặt người dùng (delegated access):** người dùng tham gia cấp quyền; client chỉ được thao tác trong phạm vi người dùng đã cho phép và chính sách của hệ thống.
- **Truy cập máy với máy (machine-to-machine):** một dịch vụ xác thực với AS bằng danh tính của chính client, thường qua luồng Client Credentials. Không có bước đăng nhập tương tác của người dùng trong luồng này.

OAuth 2.0 không tự xác nhận danh tính người dùng cho ứng dụng. Nếu ứng dụng cần biết người dùng nào vừa đăng nhập, ứng dụng dùng OIDC và kiểm tra **ID token**. Nếu ứng dụng chỉ cần gọi API, nó dùng access token phù hợp với API đích.

## 2. So sánh nhanh

| Khía cạnh | Đăng nhập liên kết | SSO | Truy cập API |
|---|---|---|---|
| Mục tiêu | Tin cậy kết quả xác thực từ IdP | Giảm số lần người dùng phải đăng nhập | Cấp quyền cho client dùng tài nguyên API |
| Thành phần chính | IdP và RP | IdP, nhiều ứng dụng và các phiên đăng nhập | Client, AS và resource server |
| Giao thức thường gặp | OIDC hoặc SAML | OIDC hoặc SAML cùng cơ chế phiên | OAuth 2.0 |
| Kết quả quan trọng | Bằng chứng về danh tính đã xác thực | Trải nghiệm truy cập nhiều ứng dụng | Access token có quyền và phạm vi xác định |
| Câu hỏi kiểm soát | Ai đã xác thực người dùng? | Phiên nào cho phép bỏ qua bước đăng nhập lại? | Client được gọi API nào và làm gì? |

Các khái niệm có thể cùng xuất hiện trong một quy trình. Chẳng hạn, OIDC giúp cổng học tập đăng nhập liên kết và tận dụng phiên SSO tại IdP; sau đó OAuth 2.0 cấp access token để cổng học tập gọi API hồ sơ. Một kết quả xác thực hợp lệ không tự động cấp quyền truy cập API, và một access token hợp lệ không thay thế ID token khi ứng dụng cần xác định người dùng đăng nhập.

## 3. Vai trò của OAuth 2.0 và OpenID Connect

### OAuth 2.0: ủy quyền

OAuth 2.0 định nghĩa cách client nhận quyền truy cập giới hạn đến tài nguyên được bảo vệ. Các vai trò cốt lõi gồm:

- **Resource Owner:** thường là người dùng sở hữu dữ liệu hoặc quyền quyết định việc cấp quyền.
- **Client:** ứng dụng muốn truy cập tài nguyên.
- **Authorization Server:** xác thực client, xử lý yêu cầu cấp quyền và phát hành token.
- **Resource Server:** API tiếp nhận token và bảo vệ tài nguyên.

Một yêu cầu OAuth có thể chỉ định **scope** để mô tả loại quyền client đề nghị, chẳng hạn `profile.read` hoặc `invoice.write`. Scope là dữ liệu đầu vào cho quyết định cấp quyền; việc có scope trong yêu cầu không đảm bảo AS sẽ cấp scope đó. AS có thể giới hạn quyền theo người dùng, client, tài nguyên, chính sách tổ chức hoặc sự đồng ý của người dùng.

OAuth 2.0 không quy định một định dạng access token duy nhất. Token có thể là chuỗi opaque chỉ AS hiểu, hoặc token có cấu trúc như JSON Web Token (JWT). Resource server phải biết cách xác minh token theo hợp đồng của AS.

### OpenID Connect: xác thực danh tính

OIDC là một lớp nhận dạng xây dựng trên OAuth 2.0. Khi client yêu cầu scope `openid`, quy trình trở thành yêu cầu xác thực OIDC. Sau khi xác thực, AS phát hành **ID token** để client biết thông tin về phiên xác thực và chủ thể đã đăng nhập.

ID token thường là JWT có các claim như:

- `iss`: issuer đã phát hành token.
- `sub`: định danh chủ thể trong phạm vi issuer.
- `aud`: client hoặc các đối tượng nhận token.
- `exp`: thời điểm token hết hạn.
- `iat`: thời điểm token được phát hành.
- `nonce`: giá trị gắn token với yêu cầu đăng nhập ban đầu nếu client đã gửi nonce.
- `auth_time`, `acr` hoặc `amr` có thể cung cấp thông tin về thời điểm và mức độ/phương thức xác thực, tùy cấu hình và nhà cung cấp.

`sub` thường là định danh ổn định của người dùng trong phạm vi issuer. Không nên mặc định email hoặc tên hiển thị là định danh duy nhất: email có thể thay đổi, được tái sử dụng hoặc không được xác minh. Khi liên kết tài khoản, ứng dụng nên dựa trên cặp issuer và subject (`iss`, `sub`) theo chính sách định danh của mình.

ID token dành cho client OIDC để xác nhận kết quả đăng nhập. **Không gửi ID token đến API như access token.** API cần access token được phát hành cho chính resource server đó, với audience và quyền phù hợp.

## 4. Authorization Code và PKCE trong đăng nhập liên kết

Với ứng dụng web và di động hiện đại, luồng **Authorization Code** kết hợp **Proof Key for Code Exchange (PKCE)** là lựa chọn phổ biến cho đăng nhập OIDC. Luồng này đưa người dùng qua trang xác thực của IdP và chỉ trả một authorization code qua redirect URI; client đổi code lấy token tại token endpoint.

Quy trình khái quát:

1. Client tạo một `code_verifier` ngẫu nhiên, khó đoán, lưu tạm trong giao dịch đăng nhập và tính `code_challenge` bằng SHA-256 rồi mã hóa Base64URL (phương thức `S256`).
2. Client chuyển trình duyệt đến authorization endpoint với `response_type=code`, `client_id`, `redirect_uri`, scope có `openid`, `state`, `nonce` và `code_challenge` cùng `code_challenge_method=S256`.
3. IdP xác thực người dùng, có thể yêu cầu xác thực đa yếu tố, kiểm tra chính sách và xin consent khi cần.
4. IdP chuyển trình duyệt về redirect URI đã đăng ký, kèm authorization code và giá trị `state` ban đầu.
5. Client đối chiếu `state`, sau đó gửi authorization code cùng `code_verifier` đến token endpoint. Với confidential client, client còn xác thực bằng phương thức đã đăng ký.
6. AS kiểm tra code, redirect URI, client và PKCE. Nếu hợp lệ, AS trả ID token, access token và có thể cả refresh token tùy quyền, loại client và chính sách.
7. Client xác minh ID token, tạo phiên ứng dụng và dùng access token để gọi API khi cần.

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as Ứng dụng (Client)
    participant I as IdP / Authorization Server
    participant A as API (Resource Server)
    C->>C: Tạo code_verifier và code_challenge
    C->>U: Chuyển đến authorization endpoint
    U->>I: Yêu cầu đăng nhập OIDC + PKCE
    I->>U: Xác thực và xử lý consent
    I->>U: Redirect về ứng dụng với authorization code
    U->>C: Trả code và state
    C->>C: Kiểm tra state
    C->>I: Đổi code + code_verifier tại token endpoint
    I->>C: ID token + access token (có thể có refresh token)
    C->>C: Xác minh ID token, tạo phiên ứng dụng
    C->>A: Gọi API với access token
    A->>A: Xác minh token và quyền
    A-->>C: Trả kết quả API
```

### PKCE bảo vệ điều gì?

PKCE ràng buộc authorization code với giao dịch do client khởi tạo. Nếu kẻ tấn công chặn được code trên đường redirect nhưng không có `code_verifier`, họ không thể đổi code đó thành token. PKCE đặc biệt quan trọng với public client như ứng dụng di động và ứng dụng chạy trong trình duyệt, vì các client này không thể giữ bí mật client secret một cách đáng tin cậy.

PKCE không thay thế mọi biện pháp bảo vệ khác. Client vẫn cần:

- Dùng HTTPS và redirect URI đã đăng ký chính xác; tránh wildcard rộng hoặc redirect đến domain không tin cậy.
- Tạo `state` khó đoán và kiểm tra giá trị trả về để gắn phản hồi với yêu cầu ban đầu, giảm nguy cơ CSRF và login CSRF.
- Dùng `nonce` trong OIDC và đối chiếu claim này trong ID token nếu đã gửi.
- Chỉ chấp nhận authorization code một lần, trong thời gian ngắn và đúng client/redirect URI.
- Ưu tiên `S256`; không dùng phương thức `plain` khi có thể dùng SHA-256.
- Không ghi code, verifier hoặc token vào log, URL phân tích truy cập hay công cụ giám sát.

`state`, `nonce` và PKCE có mục đích liên quan nhưng khác nhau. `state` liên kết phản hồi với yêu cầu của client; `nonce` liên kết ID token với yêu cầu xác thực OIDC; PKCE chứng minh bên đổi code nắm giữ verifier của giao dịch đã khởi tạo.

## 5. Scope, access token và ID token

### Scope thể hiện quyền được yêu cầu

Scope là các chuỗi do AS và hệ thống API định nghĩa để mô tả quyền. Ví dụ:

```text
openid profile email
orders.read orders.create
```

Trong OIDC, `openid` kích hoạt yêu cầu xác thực. `profile` và `email` yêu cầu một số nhóm claim hồ sơ theo quy tắc OIDC và chính sách của nhà cung cấp. Các scope như `orders.read` là ví dụ quyền dành cho API; ý nghĩa thực tế phải được AS và API thống nhất.

Scope nên tuân theo nguyên tắc quyền tối thiểu: chỉ yêu cầu quyền cần cho chức năng đang thực hiện. Một ứng dụng chỉ xem đơn hàng không nên xin quyền sửa hoặc xóa đơn hàng. API cũng cần kiểm tra quyền trên từng tài nguyên và hành động; không nên coi scope rộng là bằng chứng người dùng được phép xem mọi bản ghi.

Scope không nhất thiết tương đương vai trò trong ứng dụng. Vai trò `admin` có thể là khái niệm nội bộ; scope `users.read` là quyền client được cấp để gọi API. Hệ thống có thể kết hợp scope, thuộc tính người dùng, tenant, quan hệ sở hữu tài nguyên và chính sách nghiệp vụ để đưa ra quyết định cuối cùng.

### Access token dành cho API

Access token là thông tin xác thực mà client gửi đến resource server, thường qua header:

```http
Authorization: Bearer <access_token>
```

Token có thể chứa hoặc đại diện cho các thông tin như issuer, subject, audience, scope, client, thời hạn và mã định danh token. Không phải access token nào cũng là JWT; client không nên tự giải mã token rồi suy luận quyền nếu hợp đồng của AS không quy định như vậy.

Access token có audience xác định. API cần từ chối token được phát hành cho một API hoặc client khác, ngay cả khi chữ ký của token hợp lệ. Token dạng bearer có thể được sử dụng bởi bất kỳ bên nào sở hữu nó, vì vậy việc giữ bí mật token và giảm nguy cơ bị đánh cắp là rất quan trọng.

### ID token dành cho client đăng nhập

ID token cho client biết IdP đã xác thực chủ thể nào và trong ngữ cảnh nào. Client kiểm tra token theo OIDC rồi dùng `iss` và `sub` để xác định tài khoản liên kết. Các claim như tên hoặc email chỉ nên dùng theo mục đích và mức độ tin cậy phù hợp.

| Tiêu chí | ID token | Access token |
|---|---|---|
| Mục đích | Xác nhận kết quả xác thực cho client OIDC | Cấp quyền truy cập resource server |
| Bên nhận chính | Client có `client_id` phù hợp | API/resource server có audience phù hợp |
| Câu hỏi được trả lời | Người dùng nào đã được xác thực? | Client được phép truy cập tài nguyên nào? |
| Nơi sử dụng | Client xác minh khi hoàn tất đăng nhập | Client gửi đến API được chỉ định |
| Không nên làm | Dùng làm bearer token gọi API | Dùng thay ID token để chứng minh đăng nhập với client |

## 6. Xác minh token và quyết định tại API

Một token được gửi đến API không có nghĩa là yêu cầu đã được phép. Resource server cần xác minh tính hợp lệ của token, sau đó áp dụng kiểm soát quyền trên tài nguyên.

Với JWT được ký, API cần kiểm tra ít nhất:

1. **Chữ ký:** dùng khóa tin cậy lấy từ cấu hình hoặc JWKS endpoint của issuer; hỗ trợ luân chuyển khóa và chỉ chấp nhận thuật toán đã cấu hình rõ ràng.
2. **Issuer (`iss`):** phải đúng authorization server mà API tin cậy.
3. **Audience (`aud`):** phải bao gồm API hiện tại. Không dùng token dành cho ứng dụng khác.
4. **Thời hạn:** kiểm tra `exp`, và `nbf` nếu có; chỉ cho phép sai lệch đồng hồ nhỏ theo chính sách.
5. **Loại token và ngữ cảnh:** phân biệt access token với ID token, kiểm tra claim hoặc header theo hồ sơ token đã thống nhất.
6. **Quyền:** kiểm tra scope hoặc quyền tương đương, rồi tiếp tục kiểm tra quyền trên đối tượng, tenant và hành động cụ thể.

Không tin thuật toán chỉ vì token tự khai báo. API phải có allowlist thuật toán, kiểm tra cấu hình khóa và xử lý an toàn khi khóa được thay mới hoặc thu hồi. Nếu AS phát hành opaque token, API có thể dùng cơ chế introspection được bảo vệ để hỏi AS token còn hiệu lực và có thuộc tính gì. Cách introspection cần cân nhắc độ trễ, tính sẵn sàng và bộ nhớ đệm.

Xác minh chữ ký chỉ chứng minh token được phát hành bởi bên giữ khóa tương ứng và chưa bị sửa đổi. Nó không tự chứng minh người gọi hiện tại là người dùng hợp lệ, token chưa bị đánh cắp, hay người dùng có quyền với một bản ghi cụ thể. API vẫn cần xác thực transport, kiểm tra quyền nghiệp vụ, giới hạn tốc độ và ghi nhật ký an toàn.

## 7. Phiên đăng nhập, consent, refresh và thu hồi

### Phân biệt các phiên và vòng đời token

Trong một hệ thống có SSO và API, có thể tồn tại đồng thời ba loại trạng thái:

- **Phiên tại IdP:** cho biết trình duyệt hoặc ứng dụng xác thực đang có phiên đăng nhập với nhà cung cấp danh tính.
- **Phiên tại ứng dụng:** do từng RP tạo sau khi xác minh kết quả OIDC; thường được duy trì bằng cookie phiên hoặc cơ chế lưu trữ an toàn của ứng dụng.
- **Vòng đời token API:** access token và refresh token do AS cấp để client truy cập API.

Các trạng thái này liên quan nhưng không tự động đồng bộ. Đăng xuất khỏi một ứng dụng có thể chỉ xóa phiên cục bộ; nó không nhất thiết đăng xuất khỏi IdP hoặc thu hồi token ở mọi API. Ngược lại, phiên IdP hết hạn không nhất thiết lập tức xóa cookie phiên mà một ứng dụng đã tạo. Thiết kế cần xác định rõ hành vi đăng xuất cục bộ, đăng xuất toàn bộ, hết hạn và yêu cầu xác thực lại.

Với ứng dụng web, cookie phiên nên được cấu hình `Secure`, `HttpOnly` và `SameSite` phù hợp; thay session ID sau khi đăng nhập hoặc nâng quyền để tránh session fixation. Áp dụng thời hạn không hoạt động và thời hạn tuyệt đối, bảo vệ hành động nhạy cảm bằng xác thực lại khi cần. Với cookie được gửi tự động bởi trình duyệt, vẫn cần biện pháp chống CSRF thích hợp.

### Consent và giới hạn quyền

Consent là sự đồng ý của người dùng đối với quyền mà client yêu cầu khi chính sách yêu cầu phải xin phép. Trang consent nên cho biết ứng dụng nào đang yêu cầu quyền gì, diễn đạt quyền bằng ngôn ngữ dễ hiểu và không gây nhầm lẫn. AS có thể ghi nhận consent để tránh hỏi lại trong các lần tiếp theo, nhưng phải cho phép xem hoặc thu hồi quyền theo chính sách.

Consent không thay thế kiểm tra quyền ở API. Tổ chức có thể áp dụng chính sách quản trị, quyền của quản trị viên hoặc hạn chế theo loại dữ liệu ngay cả khi người dùng đã đồng ý. Client nên yêu cầu scope tối thiểu và chỉ xin quyền bổ sung khi có nhu cầu thực tế.

### Refresh token

Access token thường có thời hạn tương đối ngắn. Khi hết hạn, client có thể dùng refresh token để xin access token mới mà không bắt người dùng đăng nhập lại ngay. Refresh token có giá trị cao vì có thể duy trì quyền truy cập lâu hơn access token; cần bảo vệ chặt hơn và chỉ gửi đến token endpoint của AS.

Các biện pháp quan trọng gồm:

- Chỉ cấp refresh token khi loại client và chính sách cho phép.
- Lưu refresh token trong kho lưu trữ an toàn phù hợp với nền tảng; tránh đưa vào URL hoặc log.
- Với client công khai, ưu tiên **refresh token rotation**: mỗi lần dùng, AS cấp token mới và vô hiệu hóa token cũ.
- Phát hiện việc sử dụng lại refresh token cũ; có thể thu hồi cả nhóm token liên quan và yêu cầu xác thực lại.
- Giới hạn thời gian sống, phạm vi, client và ngữ cảnh sử dụng; cân nhắc ràng buộc token với client hoặc thiết bị bằng cơ chế phù hợp.

Ứng dụng web chạy hoàn toàn trong trình duyệt cần cân nhắc mô hình Backend for Frontend (BFF). BFF giữ token ở phía máy chủ và trình duyệt chỉ giữ cookie phiên được bảo vệ. Cách này giảm việc để JavaScript trực tiếp truy cập token, dù vẫn phải phòng chống XSS, CSRF và kiểm soát phiên.

### Thu hồi token và đăng xuất

OAuth 2.0 Token Revocation cho phép client gửi yêu cầu thu hồi token đến AS. Hệ thống cũng có thể thu hồi refresh token, chấm dứt phiên IdP, xóa phiên ứng dụng hoặc vô hiệu hóa thông tin xác thực bị lộ.

Có một giới hạn quan trọng: nếu API chỉ xác minh chữ ký JWT tự chứa và không hỏi lại AS, token đã phát hành có thể tiếp tục được chấp nhận cho đến khi hết hạn. Vì vậy, thu hồi refresh token không nhất thiết làm access token hiện tại mất hiệu lực tức thì. Để giảm cửa sổ rủi ro, hệ thống có thể dùng access token thời hạn ngắn, introspection hoặc cơ chế kiểm tra trạng thái/denylist cho các trường hợp cần thu hồi nhanh. Mỗi lựa chọn có đánh đổi về độ trễ, khả năng sẵn sàng và độ phức tạp.

Đăng xuất SSO cần được thiết kế như một quy trình riêng. Ứng dụng phải xóa phiên cục bộ; nếu yêu cầu đăng xuất IdP hoặc các ứng dụng khác, cần cấu hình cơ chế logout liên quan và xử lý thông báo một cách tin cậy. Không nên hứa rằng một nút “đăng xuất” đã kết thúc mọi phiên nếu hệ thống chỉ xóa cookie của một ứng dụng.

## 8. Rủi ro thường gặp và cách phòng vệ

| Rủi ro | Hậu quả | Biện pháp chính |
|---|---|---|
| Đánh cắp authorization code | Kẻ tấn công tìm cách đổi code lấy token | Authorization Code + PKCE, HTTPS, code ngắn hạn và dùng một lần |
| CSRF hoặc login CSRF | Gắn nhầm phiên đăng nhập hoặc ép người dùng đăng nhập vào tài khoản không mong muốn | `state` ngẫu nhiên, kiểm tra phản hồi, cookie và kiểm soát redirect phù hợp |
| Redirect URI không an toàn | Code hoặc token bị chuyển đến nơi ngoài dự kiến | Đăng ký URI chính xác, không dùng wildcard rộng, kiểm soát redirect đích |
| Token bị lộ qua log, URL hoặc trình duyệt | Người khác sử dụng token như bearer credential | Không ghi token vào log, tránh URL, giới hạn nơi lưu, HTTPS và thời hạn ngắn |
| XSS | Script độc hại có thể thao tác phiên hoặc lấy token mà JavaScript truy cập được | Encode đầu ra, CSP, giảm quyền JavaScript truy cập token, cân nhắc BFF |
| Dùng nhầm ID token làm access token | API chấp nhận sai loại thông tin xác thực hoặc thiết kế xác minh sai | Kiểm tra loại token, issuer và audience theo đúng vai trò |
| Kiểm tra thiếu `iss`, `aud` hoặc thời hạn | Chấp nhận token phát hành cho hệ thống khác hoặc đã hết hạn | Xác minh đầy đủ claim và chữ ký theo cấu hình tin cậy |
| Refresh token bị đánh cắp | Kẻ tấn công duy trì truy cập sau khi access token hết hạn | Lưu trữ an toàn, rotation, phát hiện reuse và thu hồi |
| Session fixation hoặc phiên tồn tại quá lâu | Kẻ tấn công chiếm hoặc tái sử dụng phiên | Đổi session ID sau đăng nhập, timeout, thu hồi và xác thực lại |
| Scope quá rộng | Lộ dữ liệu hoặc thao tác vượt nhu cầu | Quyền tối thiểu, consent rõ ràng và kiểm tra quyền theo tài nguyên |

Một số nguyên tắc áp dụng xuyên suốt:

- Dùng HTTPS trên toàn bộ đường đi giữa client, IdP, AS và API.
- Không tự xây giao thức xác thực hoặc tự xử lý mật khẩu nếu có thể dùng IdP đáng tin cậy.
- Không coi token là bí mật có thể ghi vào log để tiện gỡ lỗi; log chỉ nên lưu mã giao dịch hoặc định danh đã được làm sạch.
- Kiểm tra redirect URI, issuer, audience, chữ ký, thời hạn và trạng thái giao dịch ở đúng thành phần chịu trách nhiệm.
- Bảo vệ khóa ký, cấu hình client và bí mật máy chủ; xoay vòng khóa và bí mật theo quy trình.
- Giới hạn quyền và thời hạn token; có quy trình xử lý khi thiết bị, tài khoản hoặc token bị xâm phạm.
- Không dựa vào email hoặc tên hiển thị để tự động hợp nhất hai tài khoản nếu chưa có quy trình xác minh và chính sách liên kết rõ ràng.

## 9. Áp dụng theo loại ứng dụng

### Ứng dụng web phía máy chủ

Ứng dụng web có backend thường dùng Authorization Code + PKCE với OIDC. Backend giữ client secret nếu client được đăng ký là confidential client, thực hiện đổi code và xác minh ID token. Sau đăng nhập, backend tạo phiên cục bộ bằng cookie bảo mật. Khi gọi API, backend có thể giữ access token ở phía máy chủ hoặc dùng một dịch vụ trung gian để quản lý token.

Nếu trình duyệt gọi API trực tiếp, cần cân nhắc nơi lưu token, nguy cơ XSS, CORS và cách làm mới token. Mô hình BFF thường giúp giữ access token ở phía máy chủ và đơn giản hóa việc kiểm soát phiên trình duyệt.

### Ứng dụng một trang (SPA)

SPA là public client vì mã chạy trong trình duyệt không thể giữ client secret. SPA nên dùng Authorization Code + PKCE, không nhúng bí mật lâu dài vào mã JavaScript. Cần cấu hình redirect URI chặt chẽ, bảo vệ token khỏi script độc hại và cân nhắc BFF nếu kiến trúc cho phép.

Việc lưu token trong `localStorage` làm token có thể bị script cùng origin đọc khi xảy ra XSS. Cookie `HttpOnly` giảm khả năng JavaScript đọc cookie nhưng yêu cầu thiết kế CSRF và phiên phù hợp. Không có nơi lưu nào loại bỏ mọi rủi ro; lựa chọn phải dựa trên mô hình đe dọa của ứng dụng.

### Ứng dụng di động

Ứng dụng di động thường dùng trình duyệt hệ thống hoặc phiên xác thực hệ thống để người dùng nhập thông tin tại IdP. Dùng Authorization Code + PKCE, redirect URI thuộc quyền kiểm soát của ứng dụng (ví dụ app/universal link được xác minh), và lưu refresh token trong kho lưu trữ an toàn do hệ điều hành cung cấp. Không nhúng client secret vào gói cài đặt vì người dùng có thể trích xuất nó.

Tránh tự dựng màn hình đăng nhập giả lập trang IdP bên trong WebView nếu điều đó làm mất các bảo vệ và trải nghiệm xác thực của trình duyệt hệ thống. Cần xử lý an toàn việc chuyển từ trình duyệt về ứng dụng, kiểm tra `state`, PKCE và các giá trị OIDC liên quan.

### Dịch vụ nền và giao tiếp máy với máy

Một dịch vụ gọi API bằng danh tính của chính nó thường dùng Client Credentials. AS xác thực client, cấp access token có audience và scope phù hợp; không có ID token vì không có phiên đăng nhập người dùng trong luồng này. Bí mật client, khóa riêng hoặc chứng thư phải được lưu trong hệ thống quản lý bí mật và có quy trình xoay vòng.

Nếu dịch vụ cần hành động thay mặt một người dùng, phải chọn mô hình ủy quyền đại diện phù hợp với hệ thống, thay vì giả lập một phiên đăng nhập người dùng bằng thông tin xác thực của dịch vụ. Với hệ thống có yêu cầu bảo vệ cao, có thể cân nhắc ràng buộc token với client bằng mTLS hoặc DPoP khi cả AS và resource server hỗ trợ.

## 10. Ví dụ tổng hợp: cổng học tập dùng SSO và gọi API

Giả sử một tổ chức có IdP trung tâm, cổng học tập và API quản lý khóa học.

1. Người dùng mở cổng học tập. Cổng chuyển trình duyệt đến IdP bằng OIDC Authorization Code + PKCE.
2. IdP xác thực người dùng. Nếu trình duyệt đã có phiên SSO hợp lệ, IdP có thể không yêu cầu nhập lại mật khẩu, tùy chính sách.
3. Cổng nhận code, đổi code lấy token, xác minh ID token và liên kết tài khoản theo issuer cùng subject.
4. Cổng tạo phiên ứng dụng riêng. Người dùng có thể tiếp tục sử dụng cổng dù phiên IdP và phiên cổng có thời hạn khác nhau.
5. Khi người dùng mở danh sách khóa học, cổng dùng access token có audience của API và scope đọc khóa học để gọi API.
6. API xác minh chữ ký hoặc introspection, issuer, audience, thời hạn và scope; sau đó kiểm tra người dùng có quyền xem khóa học thuộc lớp hoặc tenant tương ứng hay không.
7. Khi access token hết hạn, client có thể dùng refresh token nếu được cấp. Nếu người dùng đăng xuất, cổng xóa phiên cục bộ và thực hiện các bước logout/revocation đã cấu hình.

Trong ví dụ này, SSO giúp giảm số lần đăng nhập; OIDC xác nhận danh tính tại cổng; OAuth 2.0 cấp quyền gọi API; API vẫn chịu trách nhiệm kiểm tra quyền trên từng tài nguyên. Bốn việc này liên kết với nhau nhưng không thay thế lẫn nhau.

## 11. Cách chọn cơ chế phù hợp

- Nếu mục tiêu là **đăng nhập người dùng bằng tài khoản của một tổ chức hoặc nhà cung cấp khác**, dùng OIDC với một IdP đáng tin cậy; chỉ dùng OAuth 2.0 đơn thuần khi thực sự chỉ cần ủy quyền.
- Nếu mục tiêu là **người dùng đăng nhập một lần để truy cập nhiều ứng dụng**, triển khai SSO bằng cách liên kết các ứng dụng với IdP và thiết kế rõ thời hạn, mức xác thực và hành vi logout.
- Nếu mục tiêu là **gọi API thay mặt người dùng**, dùng access token được cấp qua luồng phù hợp, thường là Authorization Code + PKCE cho ứng dụng tương tác.
- Nếu mục tiêu là **dịch vụ gọi API bằng danh tính của chính nó**, xem xét Client Credentials và cấp scope tối thiểu.
- Nếu API cần biết danh tính người dùng, thiết kế API nhận access token có ngữ cảnh chủ thể phù hợp; không chuyển ID token sang API để thay thế bước ủy quyền.

## 12. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** khung ủy quyền và các vai trò, endpoint, grant.
- **Proof Key for Code Exchange – RFC 7636:** cơ chế PKCE bảo vệ authorization code.
- **OAuth 2.0 Token Revocation – RFC 7009:** endpoint và hành vi thu hồi token.
- **OpenID Connect Core 1.0:** quy trình xác thực, ID token, claim và kiểm tra token.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** các khuyến nghị bảo mật hiện đại cho hệ thống OAuth.

Khi triển khai, cần đối chiếu phiên bản tiêu chuẩn và tài liệu cấu hình của nhà cung cấp đang sử dụng. Những chi tiết như loại token, claim tùy biến, cách introspection, chính sách consent và logout có thể khác nhau giữa các hệ thống; ứng dụng và API phải thống nhất hợp đồng cụ thể trước khi đưa vào vận hành.
