# Đăng nhập và đồng ý tại authorization server

Trong OAuth 2.0 và OpenID Connect (OIDC), **authorization server (AS)** là nơi xử lý yêu cầu cấp quyền. Với luồng có người dùng, trình duyệt được chuyển đến AS để người dùng xác thực, xem yêu cầu quyền và quyết định có đồng ý hay không. Sau khi kiểm tra yêu cầu và áp dụng chính sách, AS trả authorization code hoặc thông báo lỗi về ứng dụng.

Hai việc thường diễn ra trên cùng giao diện nhưng có mục đích khác nhau:

- **Xác thực (authentication):** AS xác minh người đang đăng nhập là ai, chẳng hạn bằng mật khẩu, passkey, xác thực đa yếu tố hoặc phiên SSO đã có.
- **Đồng ý cấp quyền (consent):** người dùng xem ứng dụng muốn truy cập dữ liệu hoặc thực hiện hành động nào, rồi chấp thuận hoặc từ chối theo chính sách của AS.

OAuth 2.0 tập trung vào ủy quyền truy cập tài nguyên. OIDC bổ sung yêu cầu xác thực danh tính bằng scope `openid` và kết quả ID token. Vì vậy, OAuth consent không tự chứng minh danh tính cho client; OIDC login mới cung cấp thông tin xác thực để client xác minh người dùng. Cả hai đều có thể sử dụng authorization endpoint và Authorization Code Flow.

## 1. Authorization server giữ vai trò gì?

AS quản lý các yêu cầu ủy quyền, xác thực client khi cần, xác minh hoặc phối hợp xác minh người dùng, áp dụng chính sách, ghi nhận consent và phát hành authorization grant/token. Trong OIDC, AS còn đóng vai trò **OpenID Provider (OP)** khi cung cấp chức năng xác thực và phát hành ID token.

Các bên tham gia thường gồm:

- **Resource Owner:** người dùng hoặc chủ thể có quyền quyết định việc cấp quyền truy cập tài nguyên.
- **Client:** ứng dụng yêu cầu quyền, ví dụ cổng học tập hoặc ứng dụng di động.
- **Authorization Server:** xử lý authorization request, đăng nhập, consent và phát hành code/token.
- **Resource Server:** API bảo vệ dữ liệu và kiểm tra access token trước khi xử lý yêu cầu.
- **User-Agent:** thường là trình duyệt, hiển thị trang đăng nhập/consent của AS và thực hiện redirect.

Ứng dụng client không nên thu thập mật khẩu của tài khoản IdP rồi tự gửi đến AS. Trình duyệt chuyển người dùng đến miền xác thực của AS; AS chịu trách nhiệm hiển thị giao diện đăng nhập và xử lý credential. Nhờ đó, client không cần biết mật khẩu của người dùng và có thể tận dụng phiên SSO, MFA cùng chính sách xác thực tập trung.

AS cũng không nhất thiết là hệ thống quản lý mọi quyền nghiệp vụ. AS quyết định có cấp grant/token theo client, người dùng và chính sách hay không. Resource server vẫn phải kiểm tra token, scope và quyền trên từng tài nguyên khi API được gọi.

## 2. Bắt đầu tại authorization endpoint

Authorization endpoint là điểm vào của luồng tương tác. Client gửi người dùng đến endpoint này bằng một authorization request. Với Authorization Code Flow, request thường chứa các tham số sau:

| Tham số | Vai trò |
|---|---|
| `response_type=code` | Yêu cầu AS trả authorization code qua redirect |
| `client_id` | Xác định client đã đăng ký |
| `redirect_uri` | Địa chỉ AS được phép chuyển trình duyệt về sau khi xử lý |
| `scope` | Các quyền client yêu cầu; OIDC cần có `openid` |
| `state` | Giá trị client tạo để liên kết callback với giao dịch ban đầu và phòng CSRF |
| `nonce` | Giá trị OIDC để liên kết ID token với yêu cầu xác thực |
| `code_challenge` | Challenge PKCE được tạo từ `code_verifier` |
| `code_challenge_method=S256` | Chỉ định cách tính challenge bằng SHA-256 và Base64URL |

Một authorization request minh họa:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile%20courses.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Ví dụ dùng giá trị giả lập, không phải endpoint hoặc credential thật. Trong thực tế, client tạo URL theo thư viện/protocol implementation phù hợp và chuyển trình duyệt qua HTTPS.

### AS kiểm tra request trước khi hiển thị đăng nhập

AS không nên lập tức hiển thị biểu mẫu đăng nhập cho mọi request. Trước tiên, AS cần kiểm tra những thuộc tính có thể xác minh mà không cần người dùng tương tác:

1. `client_id` có tồn tại, đang hoạt động và được phép dùng authorization endpoint không?
2. `response_type` và grant/flow có được đăng ký cho client không?
3. `redirect_uri` có khớp chính xác một URI đã đăng ký và được phép cho client không?
4. Các scope yêu cầu có hợp lệ, được phép và phù hợp với resource/audience không?
5. PKCE challenge và method có đúng định dạng, method có được chấp nhận không?
6. Các tham số OIDC như `nonce`, `prompt`, `max_age` hoặc yêu cầu xác thực có hợp lệ không?
7. Request có chứa tham số mâu thuẫn, lặp hoặc vượt giới hạn chính sách không?

Không được chuyển code hoặc error đến một `redirect_uri` chưa xác minh. Nếu URI sai hoặc không khớp, AS phải dừng xử lý và không redirect đến địa chỉ do request tùy ý cung cấp. Đây là biện pháp quan trọng để ngăn đánh cắp authorization code qua open redirect.

## 3. Xác thực người dùng tại AS

Sau khi request hợp lệ, AS xác định người dùng đã có phiên đăng nhập hay chưa và có cần xác thực thêm không. Trang đăng nhập thuộc miền tin cậy của AS/OP. Các phương thức có thể gồm mật khẩu, passkey, khóa bảo mật, OTP, xác thực qua thiết bị hoặc MFA; giao thức OAuth/OIDC không bắt buộc một phương thức đăng nhập cụ thể.

### Phiên đăng nhập hiện có và SSO

Nếu trình duyệt đã có phiên hợp lệ tại AS, người dùng có thể không cần nhập lại thông tin đăng nhập. AS kiểm tra thời hạn, mức độ tin cậy và chính sách phiên, rồi tiếp tục yêu cầu. Đây là cơ chế thường tạo ra trải nghiệm SSO giữa nhiều client cùng tin cậy một IdP.

Phiên tại AS khác phiên của ứng dụng client. Client chỉ nhận kết quả OIDC/OAuth sau khi AS xử lý yêu cầu; sau đó ứng dụng có thể tạo phiên cục bộ riêng. Đăng xuất khỏi một ứng dụng không nhất thiết xóa phiên IdP hoặc phiên của ứng dụng khác.

### Yêu cầu đăng nhập mới hoặc xác thực mạnh hơn

OIDC cung cấp các tham số giúp client yêu cầu AS thực hiện mức tương tác/xác thực cụ thể:

- `prompt=login`: yêu cầu AS hiển thị bước đăng nhập thay vì chỉ dựa vào phiên hiện tại, theo khả năng và chính sách của OP.
- `prompt=none`: yêu cầu xử lý không hiển thị giao diện người dùng. Nếu cần đăng nhập hoặc consent mà không thể hoàn tất im lặng, OP trả lỗi như `login_required` hoặc `consent_required`.
- `prompt=consent`: yêu cầu hiển thị consent theo quy tắc của OP.
- `prompt=select_account`: yêu cầu người dùng chọn tài khoản nếu OP hỗ trợ.
- `max_age`: yêu cầu thời điểm xác thực gần nhất không cũ hơn khoảng thời gian chỉ định; client có thể kiểm tra `auth_time` trong ID token.
- `acr_values`: gợi ý mức hoặc ngữ cảnh xác thực cần đạt; ý nghĩa phụ thuộc OP và chính sách đã thống nhất.
- `login_hint`: gợi ý tài khoản để cải thiện trải nghiệm, không phải bằng chứng xác thực và không được dùng thay bước xác minh.

Các tham số này không buộc OP bỏ qua chính sách bảo mật. Nếu yêu cầu không thể đáp ứng, OP có thể trả lỗi hoặc yêu cầu tương tác bổ sung. Client cần xử lý lỗi theo giao thức, không tự giả định rằng `prompt=none` đã xác thực người dùng.

### Xác thực tăng cường (step-up)

Một ứng dụng có thể cho phép người dùng xem dữ liệu thông thường sau đăng nhập, nhưng yêu cầu xác thực mạnh hơn trước khi thay đổi thông tin thanh toán hoặc cấp quyền quản trị. Khi đó, client có thể yêu cầu `max_age`, `acr_values` hoặc tham số OIDC phù hợp; AS đánh giá phiên hiện tại và yêu cầu MFA/passkey hoặc phương thức khác nếu cần.

Ứng dụng phải kiểm tra kết quả xác thực được trả về theo hợp đồng đã thống nhất, chẳng hạn `auth_time`, `acr` hoặc `amr` khi provider hỗ trợ. Không chỉ dựa vào việc người dùng đã đăng nhập trước đó để kết luận thao tác nhạy cảm đã được xác thực đủ mạnh.

## 4. Consent: người dùng đang đồng ý điều gì?

Consent là quyết định của người dùng cho phép một client truy cập một số dữ liệu hoặc thực hiện một số hành động trong phạm vi được mô tả. AS có thể hiển thị consent sau khi xác thực, nhưng không phải request nào cũng cần hiển thị màn hình này.

AS có thể không hỏi lại nếu:

- Người dùng đã đồng ý trước đó cho cùng client và scope tương ứng, và consent đó vẫn còn hiệu lực.
- Client là ứng dụng nội bộ/first-party được tổ chức phê duyệt trước theo chính sách.
- Quyền được cấp theo chính sách quản trị hoặc thỏa thuận tổ chức, không yêu cầu consent tương tác ở thời điểm đó.
- Request không đòi quyền mới và provider cho phép tiếp tục dựa trên grant đã lưu.

Ngược lại, AS có thể cần hiển thị consent khi client yêu cầu scope mới, thay đổi mục đích, tăng mức truy cập, hoặc khi chính sách yêu cầu người dùng xác nhận lại. Việc có hiển thị hay không phải dựa trên chính sách có thể giải thích, không nên chỉ dựa vào tên ứng dụng hoặc giao diện.

### Một màn hình consent rõ ràng

Consent nên giúp người dùng hiểu ít nhất:

- Ứng dụng nào đang yêu cầu quyền? Tên, nhà phát hành và thông tin nhận diện phải khớp client registration đã được xác minh.
- Ứng dụng muốn làm gì? Diễn đạt bằng hành động và dữ liệu cụ thể, không chỉ hiển thị chuỗi scope kỹ thuật.
- Quyền nào là chỉ đọc, quyền nào cho phép tạo/sửa/xóa hoặc truy cập dữ liệu nhạy cảm?
- Quyền áp dụng trong phạm vi nào, ví dụ hồ sơ cá nhân, danh sách khóa học hoặc toàn bộ tài khoản tổ chức?
- Quyền được duy trì trong bao lâu hoặc có thể được thu hồi ở đâu, nếu hệ thống có chính sách thời hạn/thu hồi tương ứng?
- Người dùng có thể từ chối hay quay lại ứng dụng an toàn không?

Ví dụ cách diễn đạt:

| Scope kỹ thuật | Diễn đạt dễ hiểu trên consent |
|---|---|
| `profile.read` | Xem tên và thông tin hồ sơ cơ bản của bạn |
| `courses.read` | Xem danh sách khóa học mà tài khoản của bạn được phép truy cập |
| `files.read` | Đọc các tệp bạn đã chọn chia sẻ với ứng dụng |
| `files.write` | Tạo hoặc cập nhật tệp trong phạm vi được cấp |
| `payments.manage` | Thực hiện hành động quản lý thanh toán; cần giải thích cụ thể các thao tác được phép |

Tên scope chỉ là ví dụ. Provider và API phải định nghĩa ý nghĩa thực tế, resource và quyền tương ứng. Không nên dùng một scope mơ hồ như `full_access` nếu có thể tách thành quyền nhỏ hơn.

### Đồng ý không có nghĩa API bỏ qua kiểm tra quyền

Consent là một phần của quyết định cấp quyền tại AS. Resource server vẫn cần xác minh access token và kiểm tra quyền đối với từng request, từng tài nguyên và từng hành động. Ví dụ, người dùng có thể đồng ý cho ứng dụng đọc khóa học, nhưng API vẫn phải kiểm tra người dùng có thuộc lớp học đó hay không.

Consent cũng không thể vượt qua chính sách của tổ chức, luật bảo vệ dữ liệu hoặc quyền quản trị. AS có thể từ chối scope dù người dùng yêu cầu cấp; resource server có thể từ chối thao tác vì người dùng không có quyền trên đối tượng cụ thể.

## 5. Quy trình từ đăng nhập đến consent và trả authorization code

Sau khi AS xác minh client và request, luồng tương tác thường diễn ra theo trình tự:

1. AS kiểm tra request và redirect URI.
2. AS xác định phiên người dùng; nếu cần, hiển thị đăng nhập và thực hiện MFA/step-up.
3. AS xác định client, scope và grant đã có; kiểm tra consent cũ hoặc chính sách cấp quyền.
4. Nếu cần, AS hiển thị consent để người dùng chấp thuận hoặc từ chối.
5. AS áp dụng chính sách bổ sung, ví dụ giới hạn scope, yêu cầu quản trị viên phê duyệt hoặc từ chối client.
6. Nếu được chấp thuận, AS tạo authorization code ngắn hạn, dùng một lần và gắn với client, redirect URI cùng PKCE challenge.
7. AS chuyển trình duyệt về redirect URI với code và `state` ban đầu.
8. Client kiểm tra state rồi đổi code tại token endpoint qua kênh back-channel.
9. Với OIDC, client xác minh ID token và tạo phiên ứng dụng; access token được dùng cho API phù hợp.

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>U: Redirect authorization request
    U->>AS: client_id, redirect_uri, scope, state, PKCE, nonce
    AS->>AS: Kiểm tra client, redirect URI và tham số
    AS->>U: Hiển thị đăng nhập nếu cần
    U->>AS: Xác thực / MFA
    AS->>AS: Đánh giá phiên và chính sách xác thực
    AS->>AS: Kiểm tra consent/grant hiện có
    opt Cần consent mới hoặc xác nhận lại
        AS->>U: Hiển thị ứng dụng và quyền được yêu cầu
        U->>AS: Chấp thuận hoặc từ chối
    end
    AS->>AS: Cấp hoặc từ chối authorization grant
    AS->>U: Redirect với code + state hoặc error + state
    U->>C: Callback
    C->>C: Kiểm tra state
    C->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>C: ID token + access token (có thể có refresh token)
    C->>C: Xác minh ID token và tạo phiên
    C->>API: Gửi access token
    API->>API: Xác minh token và quyền tài nguyên
    API-->>C: Kết quả API
```

Đăng nhập và consent có thể được bỏ qua trong một số request nếu phiên/grant đã tồn tại và chính sách cho phép. Tuy nhiên, AS vẫn phải kiểm tra client, redirect URI, scope và điều kiện cấp quyền. Việc bỏ qua màn hình tương tác không có nghĩa bỏ qua kiểm tra giao thức.

## 6. Chấp thuận, từ chối và phản hồi lỗi

Nếu người dùng chấp thuận và các điều kiện khác đều hợp lệ, AS redirect về callback với authorization code cùng state. Client kiểm tra state và đổi code lấy token. AS có thể cấp ít scope hơn scope được yêu cầu; client cần hiểu scope thực tế được cấp trong token response và không giả định mọi quyền đều đã được chấp thuận.

Nếu người dùng từ chối, AS có thể trả lỗi `access_denied` cùng state về redirect URI đã được xác minh. Client cần thông báo phù hợp và không thử đổi code. Nếu yêu cầu không thể hoàn tất do thiếu phiên hoặc consent, OIDC có thể trả các lỗi như `login_required` hoặc `consent_required` khi dùng `prompt=none`.

Một số lỗi thường gặp:

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý của client |
|---|---|---|
| `invalid_request` | Thiếu hoặc sai tham số | Kiểm tra request và cấu hình client |
| `unauthorized_client` | Client không được phép dùng response type/grant | Kiểm tra client registration và chính sách AS |
| `invalid_scope` | Scope không hợp lệ hoặc không được phép | Điều chỉnh scope theo hợp đồng API và provider |
| `access_denied` | Người dùng hoặc chính sách từ chối yêu cầu | Hiển thị trạng thái từ chối; không tự động lặp lại để ép đồng ý |
| `login_required` | Không có phiên đăng nhập phù hợp khi yêu cầu không tương tác | Bắt đầu luồng có tương tác nếu phù hợp |
| `consent_required` | Cần consent nhưng request yêu cầu không hiển thị UI | Bắt đầu request cho phép tương tác hoặc xin consent theo chính sách |
| `interaction_required` | Cần tương tác bổ sung để hoàn tất | Chuyển sang luồng tương tác và giải thích cho người dùng |

Thông báo lỗi có thể khác nhau tùy flow và provider. Client không nên hiển thị chi tiết nội bộ của AS hoặc dữ liệu nhạy cảm; nên ghi correlation ID và mã lỗi đã làm sạch để hỗ trợ điều tra.

## 7. Consent đã lưu, quyền bổ sung và thu hồi

AS có thể lưu consent để người dùng không phải xác nhận lại cùng quyền trong mọi lần đăng nhập. Grant đã lưu cần gắn với đúng người dùng, client, scope/resource và chính sách. Nếu client yêu cầu quyền mới, AS có thể chỉ hiển thị phần quyền bổ sung thay vì yêu cầu lại toàn bộ.

### Incremental authorization

Ứng dụng nên yêu cầu quyền theo nhu cầu từng chức năng. Ví dụ, khi người dùng chỉ đăng nhập và xem hồ sơ, ứng dụng yêu cầu scope hồ sơ. Khi người dùng chọn tính năng xuất tài liệu, ứng dụng mới yêu cầu scope đọc tệp. Cách này giảm quyền ban đầu và giúp consent rõ ràng hơn.

Incremental authorization cần tránh làm người dùng bị hỏi lặp lại hoặc bất ngờ. Ứng dụng nên giải thích lý do trước khi chuyển đến AS và chỉ yêu cầu scope cần thiết. Nếu người dùng từ chối quyền bổ sung, chức năng cần quyền đó phải dừng hoặc chuyển sang cách sử dụng không cần quyền, nếu có.

### Xem và thu hồi consent

Người dùng nên có cách xem ứng dụng nào đã được cấp quyền và thu hồi quyền không còn cần. Khi consent bị thu hồi, AS có thể ngừng cấp token mới cho grant đó và thu hồi refresh token liên quan theo chính sách. Access token đã phát hành có thể vẫn hợp lệ đến khi hết hạn nếu resource server xác minh JWT cục bộ mà không kiểm tra trạng thái trực tuyến.

Do đó, giao diện thu hồi quyền cần giải thích tác động và hệ thống phải có kế hoạch cho token còn tồn tại: access token ngắn hạn, introspection, denylist hoặc cơ chế thu hồi phù hợp. Thu hồi consent, logout ứng dụng, logout IdP và thu hồi token là các hành động có liên quan nhưng không đồng nghĩa.

## 8. Bảo vệ trang đăng nhập và consent

Trang đăng nhập và consent là mục tiêu có giá trị cao vì chúng quyết định ai được xác thực và quyền nào được cấp. AS cần bảo vệ cả giao thức lẫn trải nghiệm giao diện.

### Bảo vệ giao thức và redirect

- Chỉ chấp nhận redirect URI đã đăng ký chính xác; không redirect tùy ý theo tham số do người dùng cung cấp.
- Dùng HTTPS cho authorization endpoint, callback và token endpoint.
- Yêu cầu Authorization Code + PKCE với `S256`; code ngắn hạn, dùng một lần và gắn với client/redirect URI.
- Client tạo và kiểm tra `state`; OIDC client dùng `nonce` và xác minh ID token.
- Xác minh issuer/AS đã chọn khi hỗ trợ nhiều provider; tránh nhầm lẫn phản hồi giữa các authorization server.
- Không đưa access token, refresh token, client secret hoặc PKCE verifier qua front-channel.
- Hạn chế retry và xử lý replay; không chấp nhận callback cũ hoặc code đã dùng.

### Bảo vệ giao diện đăng nhập

- Hiển thị rõ miền IdP và thương hiệu đã được xác minh; tránh tạo giao diện khiến người dùng nhầm trang của client với trang của IdP.
- Dùng cookie phiên có `Secure`, `HttpOnly`, `SameSite` phù hợp; đổi session ID sau khi xác thực hoặc nâng quyền.
- Bảo vệ biểu mẫu và thao tác nhạy cảm khỏi CSRF; dùng CSP và chính sách chống clickjacking phù hợp như `frame-ancestors`.
- Hạn chế script bên thứ ba trên trang đăng nhập và callback; không đưa token/code vào analytics.
- Không tiết lộ quá nhiều thông tin về việc một tài khoản có tồn tại hay không trong thông báo lỗi đăng nhập.
- Hỗ trợ xác thực mạnh và quy trình khôi phục tài khoản an toàn; không làm suy yếu MFA qua kênh hỗ trợ yếu hơn.

### Bảo vệ consent khỏi lừa đảo và cấp quyền quá mức

- Xác minh tên, nhà phát hành và biểu tượng client từ client registration; không để client tùy ý khai báo thương hiệu gây hiểu nhầm.
- Diễn đạt scope thành hành động/dữ liệu cụ thể, tách quyền đọc và ghi.
- Hiển thị cảnh báo phù hợp với quyền nhạy cảm hoặc phạm vi rộng.
- Không dùng nút chấp thuận nổi bật còn nút từ chối bị ẩn hoặc gây khó khăn; không gây áp lực bằng thông điệp giả.
- Cho phép người dùng hủy và quay lại ứng dụng; ghi nhận consent và thời điểm theo chính sách.
- Áp dụng quyền tối thiểu và chính sách tổ chức kể cả khi người dùng chấp thuận.

## 9. Các trường hợp đặc biệt trong tương tác tại AS

### Người dùng đã đăng nhập bằng SSO

Nếu người dùng đã có phiên IdP, AS có thể xử lý authorization request mà không yêu cầu nhập lại thông tin đăng nhập. AS vẫn phải kiểm tra client, scope, consent, mức xác thực và thời hạn phiên. Nếu ứng dụng yêu cầu đăng nhập mới hoặc xác thực mạnh hơn, AS có thể yêu cầu người dùng tương tác lại.

### Người dùng có nhiều tài khoản

Một người có thể có tài khoản cá nhân và tài khoản tổ chức trên cùng provider. Nếu cần, client có thể gửi `prompt=select_account` hoặc `login_hint` để hỗ trợ chọn tài khoản. `login_hint` chỉ là gợi ý; AS vẫn phải xác thực. Ứng dụng nên lưu liên kết danh tính theo issuer và subject, không tự động hợp nhất tài khoản chỉ vì email giống nhau.

### Consent đã tồn tại nhưng scope tăng

Nếu client từng được cấp `profile.read` nhưng nay yêu cầu thêm `files.write`, AS cần đánh giá phần quyền mới. Có thể yêu cầu consent lại cho scope bổ sung, hoặc từ chối nếu client không được phép. Client không nên suy luận rằng consent cũ bao gồm mọi scope tương lai.

### Request không tương tác

Ứng dụng có thể dùng `prompt=none` để kiểm tra xem phiên/consent hiện tại có đủ để hoàn tất hay không mà không hiển thị UI. Nếu không đủ, AS trả lỗi phù hợp. Client nên chuyển sang luồng có tương tác nếu người dùng đang hoạt động và thao tác cho phép; không lặp `prompt=none` liên tục.

### Tài nguyên cần phê duyệt của quản trị viên

Một số quyền tổ chức chỉ quản trị viên mới có thể chấp thuận. Người dùng cuối có thể đăng nhập thành công nhưng AS vẫn từ chối cấp scope hoặc báo cần phê duyệt quản trị. Client cần hiển thị trạng thái phù hợp và không coi đăng nhập thành công là quyền truy cập tài nguyên đã được cấp.

## 10. Ví dụ tổng hợp: cổng học tập đăng nhập bằng tài khoản tổ chức

Giả sử cổng học tập là OIDC client, IdP tổ chức là OP/AS và API khóa học là resource server.

1. Người học mở cổng và chọn “Đăng nhập bằng tài khoản tổ chức”. Client tạo state, nonce, PKCE verifier/challenge.
2. Trình duyệt chuyển đến authorization endpoint với `response_type=code`, `scope=openid profile courses.read`, redirect URI đã đăng ký và các giá trị bảo vệ giao dịch.
3. AS xác minh client và redirect URI. Nếu người học đã có phiên SSO hợp lệ, AS có thể tiếp tục; nếu chưa, AS hiển thị trang đăng nhập và có thể yêu cầu MFA.
4. AS kiểm tra consent hiện có. Nếu người học chưa cấp quyền đọc khóa học và chính sách yêu cầu consent, AS hiển thị ứng dụng cùng quyền được yêu cầu.
5. Người học chấp thuận. AS tạo authorization code gắn với client, redirect URI và PKCE challenge.
6. AS redirect về callback với code và state. Client xác minh state, gửi code cùng verifier đến token endpoint.
7. Client nhận ID token và access token, xác minh ID token rồi tạo phiên cổng học tập.
8. Khi mở danh sách khóa học, cổng dùng access token để gọi API. API xác minh token, scope và quyền của người học đối với từng khóa học.
9. Khi người học dùng chức năng mới cần quyền bổ sung, cổng khởi tạo authorization request mới với scope tương ứng và AS có thể hiển thị consent bổ sung.

Trong quy trình này, AS xác thực người học và quản lý consent; client xác minh kết quả OIDC và tạo phiên riêng; API thực thi quyền trên dữ liệu. Việc một bước thành công không thay thế trách nhiệm của các thành phần còn lại.

## 11. Các lỗi thiết kế thường gặp

| Lỗi thiết kế | Hậu quả | Cách sửa |
|---|---|---|
| Ứng dụng tự thu thập mật khẩu IdP | Tăng phạm vi rò rỉ credential, mất lợi ích SSO/MFA tập trung | Chuyển người dùng đến authorization endpoint của AS |
| Không kiểm tra `redirect_uri` chính xác | Code có thể bị chuyển đến endpoint ngoài dự kiến | Chỉ cho phép URI đã đăng ký và kiểm tra trước khi redirect |
| Xem đăng nhập là đồng ý mọi quyền | Client có thể xin quyền vượt nhu cầu | Tách xác thực khỏi consent và kiểm tra scope/policy |
| Hiển thị scope kỹ thuật không giải thích | Người dùng không hiểu dữ liệu/hành động đang cấp | Dùng mô tả quyền cụ thể, phân biệt đọc/ghi |
| Luôn bỏ qua consent | Người dùng không biết ứng dụng nào được cấp quyền | Chỉ skip theo chính sách first-party/pre-approved hoặc grant hợp lệ |
| Yêu cầu scope quá rộng từ đầu | Tăng tác động khi token bị lộ và làm consent khó hiểu | Incremental authorization và least privilege |
| Tin `login_hint` là danh tính đã xác thực | Có thể gắn nhầm tài khoản | Chỉ dùng làm gợi ý; xác minh kết quả từ AS |
| Dùng `prompt=none` rồi coi lỗi là thành công | Ứng dụng tạo phiên không có xác thực hợp lệ | Xử lý `login_required`, `consent_required` và `interaction_required` |
| Không kiểm tra state/nonce | Dễ bị CSRF, login CSRF hoặc replay ID token | Tạo giá trị riêng và kiểm tra đúng giao dịch |
| Dùng ID token để gọi API | Nhầm audience và mục đích token | API chỉ nhận access token phù hợp |
| Consent được coi là kiểm tra quyền cuối cùng | API có thể lộ tài nguyên không thuộc người dùng | Resource server kiểm tra scope và quyền đối tượng |

## 12. Danh sách kiểm tra khi tích hợp authorization server

- Client registration có đúng loại client, redirect URI, response type, grant và phương thức xác thực không?
- Authorization request có `state`, PKCE `S256` và `nonce` khi dùng OIDC không?
- AS xác thực người dùng bằng giao diện và miền tin cậy của chính AS không?
- Chính sách phiên SSO, MFA, step-up, `prompt` và `max_age` có được hiểu đúng không?
- Consent có nêu rõ client, nhà phát hành, scope, dữ liệu và hành động được yêu cầu không?
- Quy tắc skip consent có được giới hạn cho grant/chính sách phù hợp không?
- Người dùng có thể từ chối, xem lại và thu hồi consent không?
- Callback có kiểm tra state, code và lỗi; code có được đổi một lần bằng verifier không?
- ID token được xác minh đầy đủ; access token được gửi đến đúng API và audience không?
- Phiên AS và phiên ứng dụng có thời hạn, logout và thu hồi được thiết kế riêng không?
- Log có loại bỏ code, token, cookie, secret và dữ liệu xác thực không?
- Các tình huống consent bị từ chối, phiên hết hạn, MFA, `prompt=none`, scope mới và provider lỗi đã được kiểm thử chưa?

## 13. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** authorization endpoint, resource owner authorization và Authorization Code Grant.
- **OpenID Connect Core 1.0:** authentication request, `prompt`, `max_age`, `nonce`, ID token và xác minh kết quả đăng nhập.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo mật cho authorization request, redirect, code và token.
- **Proof Key for Code Exchange – RFC 7636:** PKCE bảo vệ authorization code.
- **OAuth 2.0 Authorization Server Metadata – RFC 8414:** metadata và endpoint của authorization server.

Các chi tiết giao diện, chính sách consent, phương thức MFA, thời hạn grant và cách thu hồi phụ thuộc provider cùng quy định tổ chức. Khi triển khai, cần xác minh tài liệu của AS, thống nhất ý nghĩa scope với API và thử cả trường hợp người dùng chấp thuận, từ chối, đã có phiên SSO, cần xác thực lại và không thể hoàn tất consent.
