# Đăng nhập người dùng tại Authorization Server

**Chương:** Authorization Server  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong hệ thống OAuth 2.0, **Authorization Server (AS)** là nơi tiếp nhận yêu cầu cấp quyền, xác minh các điều kiện liên quan và phát hành token. Khi yêu cầu truy cập cần đại diện cho **người dùng**, AS thường phải xác định người đó là ai bằng một quy trình **đăng nhập (user authentication)** hoặc một phiên đăng nhập còn hợp lệ. Kết quả xác thực người dùng là một đầu vào quan trọng để AS cấp quyền; bản thân việc đăng nhập không đồng nghĩa với việc Client đã có quyền gọi mọi API.

Với **opaque access token**, sự phân biệt này rất quan trọng: người dùng đăng nhập tại AS, Client nhận token qua một grant hợp lệ, còn **Resource Server (RS)** xác minh token qua **introspection** và áp dụng quyền truy cập. Bài học giải thích vai trò của quy trình đăng nhập trong kiến trúc đó, từ phiên SSO, MFA, bảo vệ cookie và redirect cho đến cấp token, thu hồi và xử lý lỗi.

## 1. Ba câu hỏi khác nhau: ai đăng nhập, ai được ủy quyền, token còn hợp lệ không?

Giả sử nhân viên mở ứng dụng `orders-web` và muốn xem đơn hàng qua `orders-api`. Ba câu hỏi phát sinh ở ba tầng:

| Câu hỏi | Thành phần chịu trách nhiệm chính | Kết quả |
|---|---|---|
| **Người dùng là ai và đã xác thực đủ mạnh chưa?** | AS hoặc hệ thống xác thực danh tính mà AS tin cậy. | Danh tính và ngữ cảnh xác thực, ví dụ phiên đăng nhập, thời điểm/biện pháp xác thực. |
| **Client được cấp quyền truy cập tài nguyên nào?** | AS, dựa vào grant, client, chủ thể và chính sách. | Authorization code hoặc token có scope, audience, thời hạn phù hợp. |
| **Yêu cầu API này có được phép không?** | RS, dựa vào kết quả xác minh token và quyền nghiệp vụ. | Chấp nhận hay từ chối truy cập tài nguyên cụ thể. |

**Authentication** xác nhận danh tính hoặc mức độ tin cậy của một phiên. **Authorization** xác định quyền truy cập. Hai khái niệm thường xuất hiện liên tiếp nhưng không thay thế nhau: người dùng đăng nhập hợp lệ vẫn có thể **không được cấp** `orders:write`; token có `orders:read` cũng không mặc nhiên cho phép xem mọi đơn hàng của tổ chức.

### OAuth 2.0 có phải là giao thức đăng nhập không?

**OAuth 2.0 là framework ủy quyền**, không tự định nghĩa một kết quả đăng nhập chuẩn hóa để Client xác nhận danh tính người dùng. Để triển khai đăng nhập theo một giao thức danh tính chuẩn, thường sử dụng **OpenID Connect (OIDC)** trên OAuth 2.0. OIDC bổ sung **ID token** và các quy tắc xác thực, kiểm tra danh tính.

Trong bài này, AS thực hiện bước xác thực người dùng để phục vụ yêu cầu cấp quyền OAuth 2.0. Nếu `orders-web` muốn chính nó triển khai chức năng "Đăng nhập bằng tài khoản công ty", cần tuân thủ OIDC hoặc một hợp đồng xác thực danh tính tương đương; **không dùng việc nhận access token hoặc gọi được API làm phép chứng minh danh tính đăng nhập của Client**.

**ID token không phải access token.** ID token dành cho OIDC Client; access token dành cho RS. Access token có thể là chuỗi opaque; ID token OIDC thông dụng là JWT có nội dung và quy tắc xác minh riêng.

## 2. Ai tham gia quá trình đăng nhập?

| Thành phần | Ví dụ | Điều nó được phép biết hoặc thực hiện |
|---|---|---|
| **Người dùng (Resource Owner)** | Nhân viên quản lý đơn hàng. | Trình bày phương thức xác thực và chấp thuận cấp quyền khi cần. |
| **User Agent** | Trình duyệt hệ thống. | Điều hướng giữa Client và AS; giữ cookie phiên của mỗi origin theo chính sách trình duyệt. |
| **Client application** | `orders-web`. | Bắt đầu luồng Authorization Code + PKCE, kiểm callback và đổi code lấy token. |
| **Authorization Server** | `auth.example.test`. | Xác thực hoặc tin cậy kết quả xác thực, quản lý phiên AS, quyết định grant và cấp token. |
| **Identity Provider (IdP)** | Hệ thống danh tính của doanh nghiệp, nếu có. | Thực hiện xác thực thay AS theo một quan hệ tin cậy và giao thức liên kết danh tính. |
| **Resource Server** | `orders-api`. | Xác minh token và quyền đối với dữ liệu; không thu thập mật khẩu người dùng để xác minh token. |

Một AS có thể tự xác thực mật khẩu/passkey, hoặc chuyển việc xác thực sang IdP qua OIDC/SAML. Khi dùng IdP ngoài, AS phải xác minh thông điệp và danh tính trả về theo **quan hệ tin cậy đã cấu hình**, tránh nhận tên tài khoản từ query parameter hoặc header tùy ý.

Trong hệ thống có SSO, **phiên đăng nhập ở AS** và **phiên của Client** là hai phiên khác nhau. Mỗi phiên có cookie, thời hạn, hành vi đăng xuất và trách nhiệm bảo vệ riêng.

## 3. Luồng đăng nhập khi Client dùng Authorization Code + PKCE

Trong luồng Authorization Code, Client thường **không nhận mật khẩu người dùng**. Trình duyệt được chuyển đến AS; AS xác thực và quyết định có cho phép tiếp tục giao dịch cấp quyền hay không.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt
    participant C as Client (orders-web)
    participant AS as Authorization Server
    participant Store as Phiên/Token Store
    participant RS as Resource Server
    U->>B: Mở chức năng đơn hàng
    B->>C: Yêu cầu truy cập
    C->>C: Sinh state và PKCE verifier/challenge
    C-->>B: Redirect /authorize
    B->>AS: GET /authorize + state + code_challenge
    AS->>Store: Kiểm phiên đăng nhập của AS
    alt Chưa có phiên phù hợp hoặc cần xác thực lại
        AS-->>B: Hiển thị đăng nhập tại AS
        U->>B: Xác thực, MFA nếu được yêu cầu
        B->>AS: Gửi bằng chứng xác thực qua HTTPS
        AS->>AS: Xác minh danh tính và mức độ xác thực
        AS->>Store: Tạo/luân phiên phiên AS
        AS-->>B: Cookie phiên AS được bảo vệ
    else Phiên AS vẫn đáp ứng chính sách
        AS->>AS: Dùng phiên hiện có (SSO)
    end
    AS->>AS: Kiểm client, scope, audience, consent/chính sách
    AS-->>B: Redirect callback?code=...&state=...
    B->>C: Callback với code và state
    C->>C: Kiểm state, issuer và giao dịch
    C->>AS: POST /token với code, PKCE verifier, xác thực client nếu cần
    AS->>Store: Đổi code một lần, phát hành opaque token
    AS-->>C: access_token + expires_in + scope
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active, aud, scope, exp, sub...
    RS->>RS: Kiểm token và quyền nghiệp vụ
    RS-->>C: Trả dữ liệu nếu được phép
```

Sơ đồ minh họa một AS tự thực hiện đăng nhập. Nếu AS liên kết với IdP, giữa bước yêu cầu xác thực và bước tạo phiên AS có thêm quá trình chuyển hướng tới IdP và xác minh kết quả trả về.

### Bước 1 — Client mở giao dịch cấp quyền

Client chuẩn bị yêu cầu tới `authorization endpoint`, tạo `state` ngẫu nhiên gắn với giao dịch và `code_verifier` riêng cho PKCE; sau đó gửi `code_challenge` với phương thức `S256`. Một yêu cầu minh họa (các giá trị `STATE_DEMO` và `CHALLENGE_DEMO` không dùng để chạy thật):

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

AS trước hết xác minh Client, `redirect_uri`, grant được phép và yêu cầu cấp quyền theo chính sách. Nó **không được chuyển hướng tới URI bất kỳ** do bên gọi cung cấp. Sau đó AS kiểm tra liệu đã có phiên người dùng phù hợp để tiếp tục hay phải yêu cầu đăng nhập.

Tham số `scope` biểu diễn phạm vi Client muốn xin, **chưa phải quyền đã được cấp**. Nếu AS hỗ trợ Resource Indicators (RFC 8707), Client có thể gửi `resource` để đề xuất API đích; audience cuối cùng là quyết định cấp quyền phía AS.

### Bước 2 — AS quyết định có yêu cầu đăng nhập hay không

Các trường hợp điển hình:

1. **Chưa có phiên AS:** hiển thị màn hình đăng nhập tại AS hoặc chuyển người dùng đến IdP được tin cậy.
2. **Có phiên đăng nhập còn hợp lệ:** AS có thể tiếp tục bằng SSO nếu phiên thỏa chính sách và ngữ cảnh yêu cầu.
3. **Phiên quá cũ hoặc mức xác thực chưa đủ:** yêu cầu xác thực lại hoặc bổ sung yếu tố xác thực (step-up).
4. **Tài khoản bị khóa/đình chỉ, cần thay đổi mật khẩu, hoặc phát hiện rủi ro:** chặn, yêu cầu xử lý thích hợp, hoặc từ chối cấp quyền.

Quyết định này phải dựa vào **trạng thái server và chính sách**, không chỉ dựa vào việc trình duyệt còn cookie. Cookie là bằng chứng tham chiếu tới phiên, trong khi phiên có thể đã hết hạn hoặc bị thu hồi phía AS.

Trong OIDC, Client có thể sử dụng các cơ chế chuẩn như `max_age`, `prompt` hoặc `acr_values` khi AS/OpenID Provider hỗ trợ; chúng có ngữ nghĩa theo OIDC. Không giả định mọi Authorization Server OAuth thuần hỗ trợ các tham số đó.

### Bước 3 — Xác minh bằng chứng đăng nhập

Tùy chính sách, AS/IdP có thể hỗ trợ:

- **Passkey/WebAuthn (FIDO2):** dùng xác thực khóa công khai với ràng buộc theo origin/RP ID, giúp giảm nguy cơ lừa đảo lấy mật khẩu và mã OTP.
- **Mật khẩu + MFA:** kiểm tra mật khẩu bằng cơ chế lưu trữ an toàn, sau đó xác minh yếu tố bổ sung khi yêu cầu.
- **SSO liên kết danh tính:** nhận assertion/ID token từ IdP qua kênh và giao thức được tin cậy, kiểm issuer, audience, chữ ký, thời hạn và các ràng buộc liên quan.
- **Xác thực thích ứng với rủi ro:** yêu cầu bước xác minh bổ sung khi phát hiện hành vi không bình thường, thay đổi thiết bị, truy cập quyền nhạy cảm hoặc nguy cơ chiếm đoạt tài khoản.

Độ mạnh xác thực phải phù hợp với hành động cần thực hiện. Chẳng hạn, đăng nhập để đọc danh sách đơn hàng có thể có chính sách khác với phê duyệt giao dịch tài chính. Điều này phải được **định nghĩa và thực thi**, không suy từ tên scope hay cho rằng một lần nhập mật khẩu luôn đủ.

### Bước 4 — AS tạo phiên người dùng và xét quyền

Khi xác thực thành công, AS có thể tạo hoặc luân phiên phiên đăng nhập, lưu các thông tin cần thiết như:

| Thuộc tính phiên (minh họa) | Mục đích |
|---|---|
| `session_id` | Định danh ngẫu nhiên khó đoán, tham chiếu tới phiên server. |
| `subject_id` | Tài khoản/chủ thể đã được xác thực. |
| `authenticated_at` | Thời điểm xác thực gần nhất có giá trị theo chính sách. |
| `authentication_methods` | Cách xác thực đã sử dụng; mức độ chi tiết tùy hệ thống. |
| `created_at`, `idle_expires_at`, `absolute_expires_at` | Kiểm soát tuổi phiên và thời hạn nhàn rỗi. |
| `status` | Phiên hoạt động, bị khóa hoặc đã thu hồi. |

Sau bước xác thực, AS vẫn cần kiểm tra **Client có được phép yêu cầu scope/audience hay không**, người dùng có được phép cấp quyền đó hay không và có cần màn hình chấp thuận hay không. AS có thể từ chối hoặc cấp quyền hẹp hơn yêu cầu. **Phiên đăng nhập hợp lệ không tự động tạo access token với mọi scope.**

### Bước 5 — AS cấp code, Client đổi code và nhận token

AS phát hành **authorization code ngắn hạn, một lần** rồi redirect browser về callback đã đăng ký:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=CODE_DEMO&state=STATE_DEMO
```

Client phải so khớp `state`, giao dịch và issuer phù hợp. Sau đó Client gửi `code`, `code_verifier` và thông tin xác thực client (nếu confidential) tới token endpoint qua HTTPS. AS kiểm code chưa sử dụng, chưa hết hạn, đúng client/redirect URI và khớp PKCE, rồi mới phát hành token.

Ví dụ phản hồi của AS sau khi phát **opaque access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_SECRET",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Các giá trị token và code trong ví dụ là giả lập. `expires_in` tính bằng **giây**, không phải thời điểm Unix epoch. Phản hồi có thể có refresh token theo chính sách, nhưng **không bắt buộc**. Nếu Client dùng OIDC, AS/OpenID Provider còn có thể phát hành **ID token** theo quy tắc OIDC; ID token phục vụ xác thực danh tính tại Client, không thay thế access token để gọi API.

## 4. Bảo vệ quy trình đăng nhập ở Authorization Server

### 4.1. Không để Client thu thập trực tiếp credential của người dùng

Trong Authorization Code flow, trang đăng nhập thuộc AS hoặc IdP được tin cậy, **không phải một form giả lập đặt tại Client để lấy mật khẩu rồi gửi cho AS**. Cách tiếp cận này giúp AS quản lý MFA, khóa tài khoản, passkey, phát hiện rủi ro và phương thức xác thực thống nhất mà Client không cần biết mật khẩu.

AS nên kiểm soát chặt domain đăng nhập, nội dung redirect và các nguồn script/tài nguyên bên thứ ba. Khi dùng IdP liên kết danh tính, cần bảo vệ chống nhầm lẫn issuer và chỉ chấp nhận kết quả xác thực của IdP đã cấu hình.

### 4.2. Lưu và kiểm tra mật khẩu an toàn

Nếu AS trực tiếp quản lý mật khẩu, **không lưu mật khẩu dạng rõ, không mã hóa reversible như phương pháp lưu trữ chính và không dùng hàm băm nhanh không có cơ chế làm chậm**. Sử dụng cơ chế băm mật khẩu được thiết kế cho mục đích này như **Argon2id**, với salt ngẫu nhiên riêng mỗi mật khẩu, tham số chi phí phù hợp và kế hoạch nâng cấp khi phần cứng thay đổi. Bảo vệ kho credential và quy trình đặt lại mật khẩu.

Không ghi mật khẩu, OTP, mã khôi phục hoặc access token vào log. Các thông báo lỗi nên tránh tiết lộ tài khoản có tồn tại hay không, đồng thời vẫn cung cấp hướng dẫn hợp lý cho người dùng hợp lệ.

### 4.3. Chống đoán mật khẩu và lạm dụng xác thực

AS nên áp dụng kiểm soát theo tài khoản, nguồn truy cập và ngữ cảnh rủi ro: rate limiting, giãn cách, phát hiện hành vi tự động, cảnh báo và kiểm tra bất thường. Không chỉ giới hạn theo một địa chỉ IP vì nhiều người dùng có thể dùng chung NAT; cũng không khóa vĩnh viễn tài khoản chỉ vì kẻ khác cố tình gửi hàng loạt yêu cầu thất bại.

Các điểm vào **quên mật khẩu, đổi thiết bị MFA, đăng ký passkey và khôi phục tài khoản** phải được bảo vệ như quy trình đăng nhập; một đường khôi phục yếu có thể làm vô hiệu mọi lợi ích từ MFA.

### 4.4. MFA và step-up

MFA bổ sung bằng chứng để giảm nguy cơ chiếm tài khoản khi một yếu tố bị lộ. Các phương pháp có khả năng chống phishing, như passkey/WebAuthn phù hợp, thường có lợi thế so với mã OTP có thể bị lừa lấy. Tuy nhiên, lựa chọn cơ chế phụ thuộc mô hình đe dọa, thiết bị và khả năng khôi phục.

**Step-up authentication** là yêu cầu người dùng chứng minh lại danh tính hoặc tăng độ mạnh xác thực trước hành động nhạy cảm. AS cần ghi nhận kết quả và thời điểm xác thực phục vụ chính sách; nếu RS cần mức xác thực cụ thể, thông tin đó phải được truyền qua **hợp đồng được bảo vệ và được hai bên thống nhất**, không mặc định rằng phản hồi introspection OAuth 2.0 luôn chứa `acr` hay `amr`.

## 5. Quản lý phiên đăng nhập và cookie SSO

Một lỗi phổ biến là đánh đồng **phiên đăng nhập của AS** với **opaque access token**:

| Đối tượng | Ai giữ? | Dùng ở đâu? | Cách hết hiệu lực |
|---|---|---|---|
| **Cookie phiên AS** | Trình duyệt đối với origin AS. | Browser gửi tới AS khi quay lại trang đăng nhập/ủy quyền. | Phiên AS hết hạn, bị thu hồi hoặc cookie bị xóa. |
| **Phiên Client** | Browser giữ cookie session của Client; backend giữ trạng thái tương ứng. | Từ browser tới Client. | Client hủy phiên, hết hạn hoặc logout theo chính sách. |
| **Opaque access token** | Client giữ bí mật, gửi RS qua Bearer hoặc cơ chế phù hợp. | Client → RS; RS tra cứu AS qua introspection. | Token hết hạn/bị thu hồi hoặc không còn đáp ứng chính sách. |
| **Refresh token** | Client, nếu được cấp. | Client → token endpoint của AS. | Hết hạn, xoay vòng, bị thu hồi hoặc grant hết hiệu lực. |

### Cookie phiên AS

Ví dụ cookie do AS phát hành qua HTTPS:

```http
HTTP/1.1 302 Found
Set-Cookie: __Host-as_session=SESSION_HANDLE_DEMO; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /oauth2/authorize/continue
```

Đây chỉ là ví dụ cookie và route nội bộ, **OAuth 2.0 không quy định một endpoint `/login` hoặc `/continue` bắt buộc**. Prefix `__Host-` yêu cầu cookie `Secure`, `Path=/` và **không có `Domain`** trên trình duyệt hỗ trợ, giúp giới hạn phạm vi của cookie. `HttpOnly` ngăn JavaScript đọc giá trị cookie trực tiếp; `Secure` chỉ gửi qua kết nối HTTPS; `SameSite` giảm một số đường CSRF nhưng không thay thế việc chống CSRF có chủ đích.

Các biện pháp cần có:

1. **Session identifier khó đoán**, chỉ chứa định danh tham chiếu nếu có thể; lưu trạng thái nhạy cảm ở backend thay vì đưa hết vào cookie.
2. **Luân phiên session ID** sau đăng nhập hoặc nâng mức xác thực để ngăn session fixation.
3. **Idle timeout và absolute timeout** phù hợp rủi ro; kiểm tra trạng thái server trên mỗi yêu cầu cần xác thực.
4. **CSRF protection** cho thao tác có tác dụng thay đổi trạng thái, kể cả các thao tác nhạy cảm trong quy trình đăng nhập.
5. **Logout và thu hồi server-side**, tránh chỉ xóa cookie nhưng vẫn để session hoạt động.

Nếu dùng cookie ở các ngữ cảnh trình duyệt đặc biệt (ví dụ cross-site), cần đánh giá chính sách SameSite, cơ chế bảo vệ CSRF và hạn chế cookie của trình duyệt hiện đại; không tự động chuyển `SameSite=None` để "sửa" lỗi redirect mà bỏ qua rủi ro bảo mật.

### SSO không có nghĩa là xác thực một lần rồi dùng vô hạn

Khi người dùng đã có phiên AS, ứng dụng thứ hai có thể được cấp quyền mà không phải nhập lại mật khẩu. Tuy nhiên, AS vẫn phải kiểm giới hạn thời gian phiên, tình trạng tài khoản, mức xác thực và yêu cầu của giao dịch mới. SSO chỉ **tái sử dụng bằng chứng đăng nhập còn phù hợp**. Nếu cần hành động nhạy cảm, có thể yêu cầu đăng nhập lại hoặc MFA.

## 6. Những ranh giới bảo mật của redirect, state và PKCE

Authorization Code flow có nhiều bước qua trình duyệt, nên cần hiểu mỗi cơ chế bảo vệ điều gì:

| Cơ chế | Nơi áp dụng | Bảo vệ chính |
|---|---|---|
| **`redirect_uri` đã đăng ký** | AS kiểm lúc nhận yêu cầu và khi đổi code. | Hạn chế code bị chuyển tới điểm nhận không hợp lệ. |
| **`state`** | Client tạo, lưu theo session/giao dịch và so khớp ở callback. | Liên kết phản hồi với giao dịch hợp lệ, chống CSRF/mismatch tại callback. |
| **PKCE S256** | Client gửi challenge ở `/authorize`, verifier ở `/token`. | Chống đổi authorization code bị chặn/lấy cắp mà không có verifier. |
| **Client authentication** | Token endpoint, với confidential client. | Chứng minh danh tính OAuth Client; khác với xác thực người dùng. |
| **Issuer binding** | Client khi làm việc với một hoặc nhiều AS. | Ngăn nhầm lẫn Authorization Server và xử lý code của sai issuer. |
| **Cookie + CSRF protection** | Form đăng nhập và session AS. | Bảo vệ phiên, hành động người dùng và các thao tác nhạy cảm tại AS. |

**PKCE không thay thế `state` trong mọi thiết kế**: PKCE chủ yếu ràng buộc code với yêu cầu, còn Client vẫn cần cơ chế bảo vệ chống CSRF và tương quan giao dịch theo kiến trúc/profile áp dụng. Khi sử dụng OIDC, `nonce` có chức năng ràng buộc ID token với yêu cầu trong những trường hợp giao thức yêu cầu; không coi `nonce` là tham số bắt buộc của mọi OAuth 2.0 Authorization Code request.

AS cần xử lý redirect và URL đầu vào rất cẩn trọng để tránh **open redirect**. Không sao chép địa chỉ `returnUrl` tùy ý vào `Location` mà chưa xác minh; không đưa mật khẩu hoặc token trong query string. Với callback chứa authorization code, Client nên xử lý rồi chuyển hướng tới URL sạch, tránh để code đi vào log, lịch sử hoặc tài nguyên bên thứ ba.

## 7. Kết nối đăng nhập với việc tạo opaque access token

Sau khi xác thực người dùng và phê duyệt grant, AS quyết định **token được phép đại diện cho điều gì**. Một bản ghi phía AS có thể mang:

```json
{
  "token_digest": "HASH_OR_HMAC_LOOKUP_EXAMPLE",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "grant_id": "grant-456",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:10:00Z",
  "revoked": false
}
```

Đây là **mô hình bản ghi nội bộ** để minh họa, không phải JSON chứa trong opaque token, cũng không phải schema do RFC 7662 bắt buộc. AS có thể sinh token bằng CSPRNG đủ entropy và lưu dấu băm/HMAC phục vụ tra cứu. Token phải được phát hành theo trạng thái có thể xác minh nhất quán, tránh trả chuỗi token trước khi bản ghi được lưu thành công.

AS cần quyết định dựa trên **quyền thực tế được cấp**, không chỉ sao chép `scope` do Client yêu cầu. Với audience, token cấp cho `orders-api` không được dùng chéo tại `payments-api`. Thời hạn access token do chính sách AS quyết định; đăng nhập thành công không có nghĩa phát token không hết hạn.

### RS xác minh token sau khi người dùng đăng nhập

Client gọi `orders-api`:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_SECRET
```

RS gửi token tới introspection endpoint đáng tin cậy, có xác thực RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-RS-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_RANDOM_SECRET&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1796436600
}
```

Các trường ngoài `active` phụ thuộc cấu hình và chính sách AS. `exp` là thời điểm Unix epoch (giây), khác với `expires_in` trong token response. RS cần xác minh:

1. Phản hồi đến từ AS đáng tin cậy, token có **`active: true`** và chưa hết hạn theo chính sách.
2. Token có **audience** phù hợp với RS và **scope** phù hợp với thao tác yêu cầu.
3. Chủ thể có quyền trên **đơn hàng cụ thể**, ví dụ thuộc đúng tổ chức/phòng ban và không bị chặn bởi quy tắc nghiệp vụ.

Đăng nhập người dùng thành công ở AS **không thay thế** ba kiểm tra này. Nếu token bị thu hồi, introspection mới có thể trả `{"active":false}`. Nếu AS timeout, RS không được tự diễn giải timeout thành token hợp lệ.

## 8. Đăng xuất, khóa tài khoản và sự thay đổi trạng thái

Đăng xuất thường có nhiều lớp trạng thái cần xử lý:

| Sự kiện | Phiên AS | Phiên Client | Access/refresh token |
|---|---|---|---|
| Người dùng đăng xuất khỏi một Client. | Có thể vẫn tồn tại, tùy phạm vi logout và chính sách SSO. | Client cần hủy phiên của mình. | Có thể cần thu hồi token do Client giữ theo yêu cầu bảo mật. |
| Người dùng đăng xuất khỏi SSO/AS. | AS kết thúc phiên đăng nhập. | Không nhất thiết tự kết thúc nếu không có cơ chế phối hợp logout. | Token đã phát hành không mặc nhiên bị vô hiệu hóa nếu AS chưa thu hồi. |
| Quản trị viên khóa tài khoản. | Cần có chính sách vô hiệu hóa/ngăn dùng phiên. | Có thể còn cookie cho tới khi được cập nhật/hủy. | AS cần quyết định thu hồi các token liên quan hoặc làm introspection đánh giá lại trạng thái. |
| Hết hạn access token. | Phiên AS có thể còn hoạt động. | Phiên Client có thể còn hoạt động. | Access token hết hạn; Client có thể xin token mới bằng cơ chế được phép. |

**Thu hồi token** và **kết thúc phiên đăng nhập** là hai thao tác có liên quan nhưng không tự động tương đương. Để buộc một người dùng mất quyền truy cập nhanh, cần một chính sách liên kết trạng thái phiên, tài khoản, grant và token; RS chỉ nhận biết thay đổi khi có thông tin trạng thái đủ mới.

### Caching introspection ảnh hưởng tới việc khóa tài khoản

Giả sử RS cache `active: true` của opaque token trong 30 giây. Ngay khi quản trị viên khóa tài khoản, AS có thể thu hồi token, nhưng RS vẫn có thể tạm chấp nhận kết quả cache cho tới khi TTL hết hoặc có tín hiệu vô hiệu hóa cache. Vì vậy, yêu cầu "**khóa tài khoản phải chặn API ngay**" cần được chuyển thành tiêu chí cụ thể về độ trễ thu hồi và kiểm thử.

Giới hạn cache nên tôn trọng hạn token, ví dụ:

```text
effective_cache_ttl = min(
    configured_introspection_ttl,
    token_expiry - current_time
)
```

Với tài nguyên đặc biệt nhạy cảm, có thể phải introspect mỗi request, dùng TTL cực ngắn hoặc thiết kế invalidation đáng tin cậy. Nếu AS/IdP gặp sự cố, **không cấp quyền chỉ vì không kiểm tra được trạng thái**; áp dụng fail closed hoặc chính sách sử dụng kết quả cache **vẫn còn hạn** đã được phân tích rủi ro từ trước.

## 9. Phân biệt lỗi đăng nhập với lỗi token

| Tình huống | Nơi phát sinh | Xử lý phù hợp |
|---|---|---|
| Sai mật khẩu hoặc sai yếu tố xác thực. | AS/IdP. | Thông báo lỗi không tiết lộ tài khoản có tồn tại; áp dụng giới hạn thử và theo dõi an toàn. |
| Phiên SSO hết hạn. | AS. | Yêu cầu đăng nhập lại; không cấp code dựa vào cookie không còn trạng thái hợp lệ. |
| Không hoàn tất MFA/step-up theo chính sách. | AS. | Từ chối hoặc tiếp tục yêu cầu xác thực; không tự hạ mức xác thực. |
| Người dùng từ chối cấp quyền. | Authorization endpoint. | Trả lỗi cấp quyền thích hợp khi có redirect hợp lệ, ví dụ `access_denied`. |
| Callback có `state` không khớp. | Client. | Dừng giao dịch và không đổi code. |
| Authorization code hết hạn, đã dùng hoặc PKCE sai. | Token endpoint của AS. | Từ chối đổi code, thường `invalid_grant`; Client không retry vô hạn. |
| Opaque token không còn `active`. | RS qua introspection. | Từ chối truy cập, thường 401 với quy tắc `WWW-Authenticate` phù hợp RFC 6750. |
| Token còn hoạt động nhưng không đủ scope. | RS. | Thường 403, có thể dùng `insufficient_scope` theo RFC 6750. |
| Introspection timeout/AS lỗi. | RS–AS. | Không suy ra token hợp lệ; trả lỗi phụ thuộc phù hợp (ví dụ 503) và giám sát sự cố. |

Đặc biệt, **lỗi đăng nhập ở AS** không nhất thiết trả cùng mã HTTP và định dạng với **lỗi Bearer token ở RS**. AS thường tương tác với trình duyệt, biểu mẫu và giao thức redirect; RS áp dụng chính sách API. Không nên coi mọi lỗi 401 hoặc 403 là tín hiệu phải yêu cầu người dùng nhập lại mật khẩu.

### Giám sát và kiểm toán an toàn

Các tín hiệu vận hành hữu ích gồm tỷ lệ đăng nhập thành công/thất bại, lỗi MFA, hành vi bất thường, thay đổi trạng thái phiên, số lượt cấp quyền bị từ chối, độ trễ token endpoint/introspection và thời gian có hiệu lực của thu hồi. Dùng **correlation ID không nhạy cảm** để liên kết sự kiện giữa AS và RS.

Không ghi mật khẩu, OTP, cookie phiên, authorization code, `code_verifier`, access token hoặc refresh token vào log/tracing. Khi hiển thị cho người dùng, tránh thông báo tiết lộ chi tiết có thể bị lợi dụng để liệt kê tài khoản hoặc đoán cấu hình bảo mật.

## 10. Ví dụ thiết kế hoàn chỉnh: nhân viên đăng nhập và xem đơn hàng

Một hệ thống có Client `orders-web`, AS `auth.example.test` và RS `orders-api` cần đáp ứng các yêu cầu: nhân viên dùng SSO, truy cập đơn hàng theo bộ phận, có MFA cho thao tác nhạy cảm, và tài khoản bị khóa phải mất quyền truy cập trong thời gian xác định.

1. **Khởi tạo:** Client dùng Authorization Code + PKCE, sinh `state` và verifier mới. AS kiểm client, redirect URI và quyền được yêu cầu.
2. **Đăng nhập:** AS kiểm phiên SSO. Nếu chưa có phiên hoặc không đáp ứng chính sách, AS chuyển tới màn hình đăng nhập/IdP, xác thực người dùng và MFA khi cần. Sau thành công AS tạo hoặc luân phiên phiên an toàn.
3. **Xét quyền:** AS chỉ cấp `orders:read` nếu client và người dùng được phép, audience dành cho `orders-api`, thời hạn token phù hợp. AS phát authorization code rồi Client đổi code đúng PKCE.
4. **Cấp opaque token:** AS tạo giá trị token khó đoán, lưu trạng thái có thẩm quyền và trả token cho Client qua HTTPS. Browser của mô hình backend có thể chỉ giữ session cookie ứng dụng.
5. **Gọi API:** Client gửi Bearer token tới RS. RS introspect, kiểm `active`, audience, scope và quyền sở hữu đơn hàng. Đăng nhập thành công không giúp người dùng xem đơn hàng trái chính sách.
6. **Bảo vệ hành động nhạy cảm:** Nếu cần phê duyệt đơn hàng giá trị lớn, hệ thống yêu cầu mức xác thực cao hơn theo luồng được thiết kế và kiểm tra bằng tín hiệu đáng tin cậy; không chỉ dựa vào việc token có tên scope giống "admin".
7. **Khóa tài khoản/thu hồi:** AS vô hiệu hóa trạng thái liên quan; RS ngừng chấp nhận khi nhận trạng thái mới. Hệ thống kiểm thử giới hạn thời gian chặn quyền, bao gồm cả cache introspection và sự cố AS.

**Câu hỏi tự kiểm tra:**

- Người dùng vừa đăng nhập tại AS, Client có thể lấy mật khẩu của họ từ callback OAuth không? **Không.** Callback thông thường mang authorization code và thông tin tương quan giao dịch.
- Có một phiên SSO hợp lệ, AS có phải bỏ qua MFA cho mọi giao dịch mới không? **Không.** AS phải đối chiếu mức xác thực và rủi ro theo yêu cầu giao dịch.
- Người dùng đã đăng xuất khỏi SSO, opaque access token đang còn hạn chắc chắn bị RS từ chối chưa? **Không chắc.** Cần chính sách thu hồi hoặc đánh giá trạng thái token, và tính tới cache.
- Introspection trả `active: true` nhưng audience là `payments-api`, `orders-api` có được cho phép không? **Không.** RS phải kiểm audience và quyền.
- Client muốn chuẩn hóa kết quả đăng nhập người dùng, chỉ dựa vào OAuth access token có đủ không? **Không.** Dùng OIDC hoặc giao thức xác thực danh tính được thiết kế cho mục đích đó.

## 11. Ghi nhớ

- **AS xác thực người dùng** bằng credential, phiên SSO, IdP hoặc MFA theo chính sách; **OAuth 2.0 cấp quyền**, còn **OIDC chuẩn hóa xác thực danh tính cho Client**.
- Trình duyệt mang giao dịch Authorization Code qua redirect; Client kiểm `state` và PKCE; AS kiểm grant trước khi phát opaque access token.
- **Phiên AS, phiên Client và opaque access token có vòng đời riêng**. Xóa cookie hoặc đăng xuất không mặc nhiên thu hồi mọi token đã cấp.
- **Opaque token không tự chứa claims đọc được**; RS introspect token và bắt buộc kiểm `active`, scope, audience, thời hạn, quyền nghiệp vụ.
- Bảo mật đăng nhập cần phối hợp **chống đoán mật khẩu, MFA/passkey, bảo vệ cookie/CSRF, redirect hợp lệ, session rotation, giám sát và quy trình thu hồi**.
- Giới hạn cache introspection và chính sách chịu lỗi quyết định mức độ nhanh chóng RS nhận biết tài khoản/token đã bị vô hiệu hóa.

### Tài liệu tiêu chuẩn và đặc tả

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
