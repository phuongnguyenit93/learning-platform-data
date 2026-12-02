# Lỗi PKCE, state, nonce và authorization code

## 1. Mục tiêu và phạm vi

Người dùng đã nhập đúng mật khẩu, thậm chí hoàn tất MFA, nhưng ứng dụng vẫn báo “state mismatch”, “invalid nonce” hoặc “invalid_grant”. Đây không nhất thiết là lỗi xác thực người dùng. Luồng đăng nhập còn phải chứng minh phản hồi thuộc đúng giao dịch, authorization code được đổi bởi đúng bên và ID token phù hợp với yêu cầu ban đầu.

Trong hệ thống dùng Keycloak làm nền tảng danh tính tập trung, các kiểm tra này trải qua cả trình duyệt, ứng dụng, kho lưu giao dịch và Keycloak. Bài học tập trung vào Authorization Code với PKCE trong OAuth 2.0/OpenID Connect, áp dụng cho website, SPA, desktop và mobile mà không phụ thuộc ngôn ngữ hoặc framework.

Sau bài học, người học có thể:

- Phân biệt vai trò và vòng đời của `state`, `nonce`, `code_verifier`, `code_challenge` và authorization code.
- Xác định lỗi xảy ra tại authorization endpoint, callback, token endpoint hay bước xác minh ID token.
- Chẩn đoán các lỗi mất cookie, ghi đè giao dịch, callback lặp, sai PKCE và code hết hiệu lực.
- Thiết kế lưu giao dịch phù hợp khi chạy nhiều tab hoặc nhiều replica.
- Kiểm thử các trường hợp từ chối mà không tắt cơ chế bảo vệ để làm luồng đăng nhập chạy được.

Ví dụ dùng realm `workforce`, client `employee-portal` và callback `https://portal.example.com/oidc/callback`. Đây là các định danh minh họa. Khi triển khai, phải đối chiếu tài liệu và chính sách của đúng phiên bản Keycloak, trình duyệt và thư viện OIDC đang sử dụng.

## 2. Các giá trị bảo vệ điều gì?

| Giá trị | Nơi tạo trong luồng mẫu | Đi qua đâu? | Bên kiểm tra chính | Điều cần liên kết |
| --- | --- | --- | --- | --- |
| `state` | Ứng dụng khi bắt đầu đăng nhập | Authorization request và phản hồi callback | Ứng dụng/thư viện OAuth | Phản hồi với giao dịch và ngữ cảnh trình duyệt đã khởi tạo |
| `nonce` | Ứng dụng cho yêu cầu OIDC | Authorization request rồi claim trong ID token | Ứng dụng/thư viện OIDC | ID token với yêu cầu đăng nhập tương ứng |
| `code_verifier` | Ứng dụng khi tạo giao dịch PKCE | Được giữ tại client, gửi ở token request | Keycloak | Bên đổi code với giao dịch đã có challenge |
| `code_challenge` | Tính từ verifier | Authorization request | Keycloak lưu liên kết và kiểm tra khi đổi code | Code được cấp với verifier phải chứng minh sau đó |
| Authorization code | Keycloak sau khi hoàn tất luồng cấp quyền | Callback rồi token request | Keycloak | Client, redirect và những ràng buộc của lần cấp code |

Các giá trị không thể thay thế tùy ý cho nhau. `nonce` không phải mã OTP của MFA; authorization code không phải access token; `state` không phải mã phiên SSO. Một claim hoặc tham số có tên `session_state` hay `sid` cũng không thay cho `state` của giao dịch OAuth.

Theo thực hành bảo mật OAuth hiện đại, public client dùng Authorization Code cần PKCE; confidential client cũng được khuyến nghị dùng PKCE. PKCE, OIDC nonce và state có những quan hệ trong phòng chống CSRF, nhưng việc dựa vào cơ chế nào đòi hỏi đáp ứng điều kiện cụ thể. Luồng mẫu của bài dùng cả state, nonce và PKCE do thư viện quản lý để giữ việc đối chiếu giao dịch rõ ràng. [OAuth Security BCP, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)

Không suy rằng bỏ `state` luôn an toàn chỉ vì request có `code_challenge`, hoặc bỏ nonce không ảnh hưởng mọi cấu hình OIDC. Trước khi thay đổi, phải biết thư viện đang dùng cơ chế bảo vệ nào và nó có thực thi đầy đủ hay không.

## 3. Theo dấu một giao dịch hoàn chỉnh

### 3.1. Lưu giao dịch trước khi điều hướng

Một ứng dụng có backend có thể lưu bản ghi tạm thời như sau:

```text
transaction_id: định danh nội bộ để quan sát
browser_binding: liên kết với ngữ cảnh trình duyệt đã khởi tạo
state: giá trị ngẫu nhiên của giao dịch
nonce: giá trị ngẫu nhiên của giao dịch OIDC
code_verifier: bí mật PKCE của giao dịch
issuer: https://sso.example.com/realms/workforce
client_id: employee-portal
redirect_uri: https://portal.example.com/oidc/callback
created_at: thời điểm bắt đầu
expires_at: thời điểm hết hạn của bản ghi giao dịch
status: pending
return_path: trang nội bộ đã được kiểm tra
```

Đây là mô hình dữ liệu minh họa, không phải schema bắt buộc của Keycloak. Thư viện có thể lưu phía server, cookie được bảo vệ hoặc cơ chế khác. Yêu cầu cốt lõi là tìm lại đúng dữ liệu của giao dịch, bảo vệ tính toàn vẹn, gắn với ngữ cảnh khởi tạo và ngăn dùng lại ngoài vòng đời cho phép.

### 3.2. Authorization request

Các tham số minh họa trước khi URL-encode:

```text
response_type=code
client_id=employee-portal
redirect_uri=https://portal.example.com/oidc/callback
scope=openid profile
state=<STATE_CUA_GIAO_DICH_A>
nonce=<NONCE_CUA_GIAO_DICH_A>
code_challenge=<CHALLENGE_CUA_GIAO_DICH_A>
code_challenge_method=S256
```

Ứng dụng phải lưu dữ liệu cần thiết trước khi trình duyệt rời trang. Nếu lưu bất đồng bộ chưa xong mà đã điều hướng, callback có thể trở về trước khi bản ghi sẵn sàng.

### 3.3. Callback và đổi code

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng OIDC
    participant S as Kho giao dịch
    participant K as Keycloak
    A->>S: Lưu state, nonce, verifier và browser binding
    A-->>B: Điều hướng tới authorization endpoint
    B->>K: Code request + state + nonce + challenge S256
    K->>K: Đăng nhập và chính sách cấp quyền
    K-->>B: Callback với code + state
    B->>A: Gọi callback
    A->>S: Lấy đúng giao dịch, kiểm tra state và binding
    A->>K: Code + verifier + redirect_uri
    K->>K: Kiểm tra code và PKCE
    K-->>A: Access token và ID token
    A->>A: Xác minh ID token, gồm nonce của giao dịch
    A->>S: Kết thúc và dọn giao dịch
    A-->>B: Thiết lập phiên ứng dụng theo thiết kế
```

Với confidential client, token request còn phải xác thực client bằng cơ chế đã đăng ký. PKCE không thay thế client secret, private key hoặc cơ chế xác thực client đó.

Trong luồng Code mẫu, nonce thường được kiểm tra sau khi nhận ID token từ token endpoint. Vì vậy “đã nhận token” không đồng nghĩa “đã hoàn tất đăng nhập”; ứng dụng vẫn có thể từ chối ID token không khớp giao dịch.

## 4. Chẩn đoán lỗi PKCE

### 4.1. Kiểm tra đúng phép biến đổi

Với `S256`:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Verifier theo RFC 7636 dài từ 43 đến 128 ký tự, dùng tập ký tự unreserved cho phép và được tạo với entropy đủ mạnh. Một cách tạo thông dụng là 32 byte ngẫu nhiên mật mã rồi Base64url không padding, cho verifier dài 43 ký tự. [PKCE, RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636)

Các lỗi biến đổi thường gặp:

| Sai sót | Hệ quả |
| --- | --- |
| Lấy chuỗi hex của SHA-256 rồi Base64 | Challenge khác phép biến đổi trên byte digest |
| Dùng Base64 thông thường với `+`, `/`, `=` | Sai định dạng Base64url mong đợi |
| Băm thêm dấu nháy hoặc newline | Challenge được tính từ dữ liệu khác |
| Gửi `code_verifier` bằng chính challenge | Keycloak nhận giá trị không tương ứng verifier ban đầu |
| Sinh verifier mới ở callback | Giao dịch đã được cấp code không liên kết với verifier mới |
| Lấy verifier của tab khác | Giá trị có định dạng đúng nhưng không khớp code |
| Gửi `plain` trong khi client yêu cầu `S256` | Không đáp ứng phương thức được yêu cầu |

Không đổi sang `plain` để che một lỗi triển khai `S256`. Việc người dùng đăng nhập lại cũng không sửa được hàm băm hoặc cách lưu verifier bị sai.

### 4.2. Ví dụ tạo dữ liệu bằng Web Crypto

Ví dụ JavaScript sau chỉ minh họa sinh dữ liệu giao dịch trong trình duyệt có Web Crypto. Nó không phải một OAuth client hoàn chỉnh và không quyết định cơ chế lưu trữ:

```javascript
function base64url(bytes) {
  const binary = Array.from(bytes, byte => String.fromCharCode(byte)).join("");
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function randomValue() {
  return base64url(crypto.getRandomValues(new Uint8Array(32)));
}

async function challengeFor(verifier) {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(verifier)
  );
  return base64url(new Uint8Array(digest));
}

async function createLoginMaterial() {
  const verifier = randomValue();
  return {
    state: randomValue(),
    nonce: randomValue(),
    verifier,
    challenge: await challengeFor(verifier),
    method: "S256"
  };
}
```

Không dùng `Math.random()`, timestamp hoặc ID người dùng để thay nguồn ngẫu nhiên mật mã. Không ghi object trả về vào console, hệ thống analytics hoặc log; nó chứa verifier và dữ liệu liên kết giao dịch.

Để kiểm tra riêng hàm tính challenge, RFC 7636 cung cấp vector công khai:

```text
verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

S256 challenge:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

Đây là dữ liệu kiểm thử cố định, không được dùng cho giao dịch thật. Kiểm tra vector chỉ chứng minh phép biến đổi; nó không chứng minh verifier được lưu và lấy lại đúng trong ứng dụng.

### 4.3. Kiểm tra cấu hình client tại Keycloak

Chọn đúng realm và đúng OIDC client. Xác nhận Authorization Code được cho phép và chính sách PKCE thực sự yêu cầu `S256` như dự kiến. Vị trí hoặc nhãn cấu hình có thể khác giữa các phiên bản Admin Console.

Tài liệu Keycloak phân biệt việc cho phép client tự gửi PKCE với việc yêu cầu một phương thức PKCE cụ thể. Khả năng server hỗ trợ PKCE không tự chứng minh mọi client đang bị buộc dùng PKCE. [Cấu hình PKCE của OIDC client](https://www.keycloak.org/docs/latest/server_admin/index.html)

Hãy kiểm tra cả hai request thực tế:

```text
Authorization endpoint:
code_challenge có mặt
code_challenge_method = S256

Token endpoint:
code_verifier có mặt
verifier thuộc đúng giao dịch đã tạo challenge
```

Thông báo thiếu tham số ở authorization endpoint khác lỗi không chứng minh được verifier ở token endpoint. Mã lỗi cụ thể phụ thuộc vị trí kiểm tra và phiên bản; thường cần xem `error`, `error_description` đã được làm sạch và sự kiện phía Keycloak cùng lúc.

## 5. Chẩn đoán lỗi state

### 5.1. Ai phát hiện state mismatch?

Keycloak nhận `state` từ client và trả lại trong phản hồi giao thức tương ứng. Ứng dụng mới là nơi biết giá trị mong đợi và ngữ cảnh trình duyệt đã khởi tạo. Vì vậy lỗi “state mismatch” thường được thư viện OAuth/OIDC hoặc callback handler của ứng dụng phát hiện.

Nếu Keycloak đã trả code nhưng ứng dụng không gửi token request, cần xem callback và kho giao dịch trước khi điều tra PKCE tại Keycloak. Thiếu log token request có thể là dấu hiệu kiểm tra state đã chặn luồng sớm.

### 5.2. Phân biệt ba kiểu hỏng

| Kiểu hỏng | Câu hỏi chẩn đoán |
| --- | --- |
| Callback không có state | Ứng dụng có gửi state ban đầu không? Callback có bị proxy hoặc parser bỏ tham số không? |
| Có state nhưng không tìm thấy giao dịch | Bản ghi hết hạn, mất cookie, dùng nhầm host, callback tới replica khác hay storage đã bị dọn? |
| Tìm thấy giao dịch nhưng state/binding không khớp | Có ghi đè giao dịch, nhầm tab, cookie cũ hoặc phản hồi không thuộc lần khởi tạo này không? |

Một state có hình thức hợp lệ chưa đủ. Nếu callback có thể cung cấp một state bất kỳ rồi được chấp nhận mà không gắn với ngữ cảnh trình duyệt khởi tạo, cơ chế liên kết giao dịch đã bị yếu đi.

### 5.3. Nhiều tab và một ô lưu duy nhất

Một lỗi thiết kế phổ biến:

```text
Tab A bắt đầu login -> lưu current_state = A
Tab B bắt đầu login -> lưu current_state = B
Tab A nhận callback state = A
Ứng dụng đọc current_state = B -> mismatch
```

Tình huống tương tự có thể làm lẫn nonce và verifier. Cách xử lý là quản lý các giao dịch song song riêng biệt, gắn với state/binding phù hợp và có thời hạn, thay vì một bộ biến toàn cục cho mọi lần đăng nhập.

Không tự động thay state mong đợi bằng state nhận từ callback. Điều đó làm cho phép so sánh luôn thành công và loại bỏ chính kiểm tra đang bảo vệ luồng.

### 5.4. Cookie, storage và domain

Những trường cần đối chiếu khi bản ghi giao dịch phụ thuộc cookie:

- Cookie được tạo trước khi rời ứng dụng hay chưa?
- Domain và Path có bao phủ callback thật không?
- Callback dùng host công khai khác host lúc bắt đầu không?
- Cookie có Secure và có đang quay về đúng HTTPS không?
- SameSite có phù hợp phương thức callback và ngữ cảnh trình duyệt không?
- Cookie có bị chặn hoặc dữ liệu storage bị mất khi ứng dụng chuyển tab, WebView hay trình duyệt không?

Với `response_mode=form_post`, phản hồi được gửi bằng HTTP POST với form body, khác callback GET có tham số query. Callback handler và cơ chế cookie phải được kiểm tra theo đúng response mode. [OAuth Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html)

Không đặt `SameSite=None` hoặc Domain quá rộng như một cách sửa mặc định. Trước hết cần xác định request nào không mang cookie và lý do trình duyệt chặn. Cấu hình cookie còn phải đi cùng Secure, phạm vi host/path và biện pháp chống CSRF của ứng dụng.

Với dữ liệu lưu phía trình duyệt, `sessionStorage`, bộ nhớ trong tab và `localStorage` có vòng đời và phạm vi chia sẻ khác nhau. Chọn theo mô hình ứng dụng và thư viện; không chuyển tất cả verifier vào một kho dùng chung chỉ để tránh lỗi refresh trang. XSS vẫn có thể ảnh hưởng dữ liệu mà mã JavaScript đọc được.

### 5.5. Nhiều replica

```text
Bắt đầu đăng nhập ở replica A
    -> giao dịch lưu trong bộ nhớ của A
Callback tới replica B
    -> B không tìm thấy state hoặc verifier
```

Nếu ứng dụng chạy nhiều replica, thiết kế phải bảo đảm callback đọc được giao dịch tương ứng, chẳng hạn kho chia sẻ có kiểm soát hoặc cơ chế cookie được bảo vệ do thư viện hỗ trợ. Khi dùng cookie mã hóa/ký, mọi replica liên quan cũng cần cấu hình khóa tương thích theo chính sách xoay khóa.

Sticky session có thể làm giảm một biểu hiện nhưng không tự giải quyết mất node, khởi động lại hoặc khóa ký cookie lệch. Phân tích cả cách lưu dữ liệu và vòng đời triển khai.

## 6. Chẩn đoán lỗi nonce

### 6.1. Nonce nằm ở ID token

Trong luồng OIDC mẫu, ứng dụng gửi nonce tại authorization request và chờ nonce tương ứng trong ID token. Nếu request đã gửi nonce, ID token phải có giá trị đó và client phải kiểm tra. Trong Authorization Code, nonce không bắt buộc cho mọi cấu hình OIDC, nhưng một khi đã dùng thì không được bỏ qua kiểm tra khi gặp lỗi. [Nonce và xác minh ID token trong OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)

Một payload minh họa sau khi token được xác minh:

```json
{
  "iss": "https://sso.example.com/realms/workforce",
  "sub": "user-42",
  "aud": "employee-portal",
  "nonce": "<NONCE_CUA_GIAO_DICH_A>"
}
```

Token thật còn có chữ ký, thời hạn và các claim liên quan. Không dùng việc decode payload để thay cho xác minh bằng thư viện OIDC. So sánh nonce không thay thế kiểm tra issuer, audience, chữ ký và thời hạn.

Không tìm nonce trong access token rồi kết luận Keycloak không trả nonce. Access token và ID token phục vụ những vai trò khác nhau; việc một access token có hoặc không có claim nonce không phải hợp đồng xác minh ID token của ứng dụng.

### 6.2. Các nguyên nhân thường gặp

| Dấu hiệu | Giả thuyết cần kiểm tra |
| --- | --- |
| Request có nonce nhưng ID token bị báo thiếu nonce | Có đang đọc đúng ID token và đúng response của giao dịch không? |
| Nonce trong ID token khác giá trị lưu | Ghi đè giao dịch, đọc token cache hoặc lấy dữ liệu của tab khác |
| Token endpoint trả thành công nhưng ứng dụng không tạo phiên | Có lỗi xác minh ID token, nonce, issuer hoặc audience sau đó |
| Lỗi chỉ xảy ra sau refresh/callback lặp | Giao dịch đã được dọn hoặc handler xử lý lại một phản hồi cũ |
| Chỉ một replica lỗi | Kho giao dịch hoặc khóa bảo vệ cookie không đồng nhất |

Giữ nonce mong đợi theo giao dịch. Không dùng cùng một nonce dài hạn cho mọi lần đăng nhập của một người dùng. Cũng không sinh nonce mới tại callback rồi so với token; nonce cần kiểm tra là giá trị đã gửi khi bắt đầu.

Nếu ID token thực sự không khớp giao dịch đã biết, dừng tạo phiên ứng dụng và bắt đầu một luồng mới theo thiết kế. Không “chấp nhận một lần” bằng cách tắt kiểm tra nonce trên production.

### 6.3. Nonce không phải công cụ phân quyền

Nonce giúp liên kết phản hồi xác thực; nó không chứng minh người dùng đã MFA, có role quản trị hoặc thuộc tenant nào. Những quyết định đó cần claim, nguồn dữ liệu và chính sách tương ứng.

Một nonce đúng cũng không cho phép ứng dụng tin ID token từ realm bất kỳ. Issuer và client audience phải thuộc cấu hình đã biết; với nhiều tenant/realm, liên kết issuer dự kiến vào giao dịch từ trước.

## 7. Chẩn đoán authorization code

### 7.1. Đặc điểm cần nhớ

Authorization code là giá trị ngắn hạn để đổi lấy token, không phải credentials dài hạn của người dùng. Nó gắn với client và các ràng buộc của giao dịch, được dùng một lần và phải được bảo vệ trong chặng callback. [Authorization Code trong RFC 6749](https://datatracker.ietf.org/doc/html/rfc6749#section-4.1.2)

Ứng dụng nên coi code là opaque. Không tách cấu trúc bên trong, sửa ký tự hoặc phụ thuộc vào cách Keycloak mã hóa code để điều khiển nghiệp vụ.

### 7.2. Một `invalid_grant` có nhiều nguyên nhân

| Nguyên nhân | Bằng chứng nên kiểm tra |
| --- | --- |
| Code đã được đổi | Có hai token request cho cùng một giao dịch không? Request đầu đã thành công chưa? |
| Code hết hạn | Thời điểm callback và đổi code; có queue, breakpoint hoặc chờ xử lý dài không? |
| Sai client | Client ID của authorization request và token request có trùng không? |
| Sai realm/endpoint | Code được cấp từ issuer nào, request đổi gửi tới issuer nào? |
| Redirect không khớp | `redirect_uri` ở hai bước có đúng giá trị của cùng giao dịch không? |
| Sai PKCE | Token request có verifier gốc và đúng phương thức không? |
| Code bị cắt hoặc biến đổi | Proxy/parser có giữ đúng giá trị và encode/decode đúng không? |

Nếu token endpoint trả `invalid_client`, cần điều tra xác thực client như một nhánh khác. Không phải mọi lỗi ở token endpoint đều do authorization code hoặc PKCE.

### 7.3. Callback lặp và retry

Các nguyên nhân tạo request đổi code lặp:

- Người dùng refresh URL callback hoặc nhấn Back/Forward.
- Frontend và backend cùng xử lý một code.
- Handler được đăng ký hai lần hoặc hai instance tranh xử lý cùng giao dịch.
- Client HTTP tự retry POST khi mất kết nối.
- Một proxy hoặc công việc nền phát lại request.

Một lần đổi code có thể đã thành công tại Keycloak nhưng response bị mất trên đường về. Retry không bảo đảm trả lại cùng bộ token; code một lần có thể đã được tiêu thụ. Cần phân biệt lỗi trước khi gửi với lỗi không biết kết quả sau khi gửi, tránh retry mù một giao dịch có dữ liệu một lần.

Thiết kế nên bảo đảm một bên sở hữu việc đổi code và có cơ chế phối hợp xử lý giao dịch. Sau khi hoàn tất, điều hướng người dùng tới URL ứng dụng sạch thay vì để code tiếp tục nằm trên URL callback và dễ bị refresh.

### 7.4. Hết hạn code khác thời gian người dùng đăng nhập

Thời gian người dùng nhập mật khẩu hoặc MFA chủ yếu diễn ra trước khi code được cấp. Khi chẩn đoán code hết hạn, đo khoảng từ lúc code được phát hành/được callback nhận tới lúc đổi token, thay vì chỉ đo tổng thời gian người dùng ở trang đăng nhập.

Thời hạn giao dịch lưu ở ứng dụng, thời gian phiên đăng nhập Keycloak và thời hạn authorization code là các đồng hồ khác nhau. Đừng tăng tất cả thời hạn để làm mất một lỗi chưa phân loại. Một queue dài hoặc breakpoint ở callback nên được sửa trong luồng xử lý, không biến code thành credentials sống lâu.

## 8. Nhầm giao dịch khi có identity brokering

Nếu Keycloak liên kết một nhà cung cấp danh tính khác, có ít nhất hai quan hệ cần phân biệt:

```text
Ứng dụng <-> Keycloak
Keycloak <-> Nhà cung cấp danh tính bên ngoài
```

Mỗi quan hệ có client, callback, state và có thể có PKCE/nonce riêng. Authorization code do nhà cung cấp bên ngoài cấp cho Keycloak không phải code mà ứng dụng dùng để đổi token tại realm của Keycloak.

Khi thấy state hoặc PKCE lỗi, xác định bên nào báo lỗi và endpoint của quan hệ nào đang thất bại. Sửa client của ứng dụng tại Keycloak không tự sửa cấu hình client mà Keycloak dùng ở nhà cung cấp bên ngoài.

MFA và broker có thể làm lộ ra một thời hạn hoặc vấn đề cookie tồn tại sẵn vì người dùng đi qua nhiều bước hơn. Tuy nhiên, điều đó không có nghĩa cách sửa là bỏ nonce hoặc bỏ liên kết giao dịch.

## 9. Quy trình chẩn đoán dựa trên timeline

### Bước 1: Xác định nơi phát hiện lỗi

| Vị trí | Nhánh cần ưu tiên |
| --- | --- |
| Authorization endpoint từ chối request | Tham số, chính sách client, challenge và phương thức PKCE |
| Callback ứng dụng từ chối trước khi gọi token endpoint | State, cookie, kho giao dịch, response mode hoặc issuer |
| Token endpoint từ chối | Client authentication, code, redirect, verifier và vòng đời code |
| Token endpoint thành công nhưng đăng nhập thất bại | Xác minh ID token, nonce, issuer, audience và phiên ứng dụng |

Đọc lỗi từ đúng thành phần. Một thông báo “invalid nonce” do thư viện OIDC ném ra không đồng nghĩa Keycloak đã trả mã OAuth cùng tên.

### Bước 2: Theo dấu một giao dịch mới

Ghi một correlation ID nội bộ không phải state, nonce, verifier hoặc code. Xây dựng các mốc:

```text
T0: tạo giao dịch
T1: lưu giao dịch thành công
T2: điều hướng authorization request
T3: callback tới ứng dụng
T4: kiểm tra giao dịch và state
T5: bắt đầu token request
T6: nhận kết quả token request
T7: xác minh ID token và nonce
T8: kết thúc giao dịch, tạo phiên ứng dụng
```

Mốc thiếu giúp khoanh vùng. Không có T5 nghĩa là lỗi có thể nằm trước token exchange. Có T6 thành công rồi T7 thất bại nghĩa là không nên tiếp tục đổi secret để xử lý nonce.

### Bước 3: Kiểm tra các quan hệ, không chỉ từng giá trị

```text
state callback <-> giao dịch <-> ngữ cảnh trình duyệt
verifier token request <-> challenge authorization request
code token request <-> client + issuer + redirect của giao dịch
nonce trong ID token <-> nonce đã gửi của đúng giao dịch
```

Khi cần kiểm tra giá trị, thực hiện trong môi trường thử nghiệm có kiểm soát và chỉ giữ dữ liệu tối thiểu. Không đưa verifier, code hoặc token thật vào log production, dịch vụ decode JWT trực tuyến hay ticket hỗ trợ.

### Bước 4: Đối chiếu cấu hình hiệu lực

Xác nhận issuer, Client ID, redirect URI, response mode, chính sách PKCE và phiên bản thư viện thực sự chạy. Metadata Keycloak theo realm công bố endpoint và khả năng OIDC; dùng nó để đối chiếu thay vì dựng URL theo trí nhớ. [Endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers)

Với nhiều replica, ghi instance ID và version triển khai vào sự kiện nội bộ. Quan sát kho giao dịch, khóa cookie và cấu hình issuer theo replica mà không làm lộ dữ liệu giao dịch.

### Bước 5: Lấy bằng chứng Keycloak và ứng dụng

Phía Keycloak giúp quan sát lỗi authorization/token và sự kiện tương ứng; phía ứng dụng giúp quan sát việc lưu, đọc và tiêu thụ giao dịch. Log có thể cấu hình theo mức và category; chỉ tăng phạm vi cần thiết trong thời gian ngắn. [Cấu hình logging của Keycloak](https://www.keycloak.org/server/logging)

Một log hữu ích:

```json
{
  "event": "oidc_callback_rejected",
  "transaction_ref": "login-debug-7f2",
  "stage": "transaction_lookup",
  "reason": "transaction_not_found",
  "instance": "portal-b",
  "issuer_alias": "workforce"
}
```

Đây là schema log do ứng dụng mẫu thiết kế, không phải log mặc định của Keycloak. Nó cho biết giai đoạn lỗi mà không chứa code, state, nonce, verifier hoặc token.

## 10. Cấu trúc callback an toàn để đối chiếu

Dùng thư viện OAuth/OIDC được duy trì để thực hiện giao thức. Mã giả sau giúp đánh giá cấu trúc xử lý, không phải hướng dẫn tự viết bộ xác minh token:

```text
handle_callback(request):
    phân tích response theo response_mode đã chọn
    từ chối tham số mâu thuẫn hoặc response không hợp lệ
    tìm giao dịch còn hiệu lực từ dữ liệu liên kết được bảo vệ
    kiểm tra state và ràng buộc với trình duyệt khởi tạo
    kiểm tra issuer theo cơ chế của giao thức/thư viện

    nếu response là lỗi OAuth hợp lệ:
        kết thúc giao dịch theo chính sách
        trả lỗi ứng dụng đã được làm sạch

    giành quyền xử lý giao dịch để tránh đổi code đồng thời
    lấy client, redirect_uri và verifier từ giao dịch đã lưu
    gửi code tới token endpoint của issuer đã được tin cậy
    xác thực client nếu mô hình confidential yêu cầu

    nếu đổi token thành công:
        xác minh ID token bằng thư viện OIDC
        kiểm tra nonce theo giá trị đã gửi của giao dịch
        chỉ thiết lập phiên ứng dụng sau khi mọi kiểm tra đạt

    kết thúc hoặc vô hiệu hóa giao dịch theo kết quả
    dọn dữ liệu tạm và đưa người dùng tới URL sạch
```

Không lấy token endpoint tùy ý từ callback; không tin một `redirect_uri` do callback tự bổ sung; không cho callback thay verifier mong đợi. Những dữ liệu này đã được xác lập khi bắt đầu giao dịch.

Việc phối hợp xử lý phải phù hợp với kho giao dịch và thư viện. Một cờ trong bộ nhớ một replica không ngăn hai replica cùng đổi code. Với lỗi mạng không rõ kết quả, phản hồi phục hồi cho người dùng có thể cần bắt đầu đăng nhập mới thay vì phát lại code cũ.

## 11. Ma trận kiểm thử cần có

Thực hiện trên client và tài khoản thử nghiệm. Các phép thử cố ý sửa tham số không dùng credentials hoặc dữ liệu sản xuất.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| State, nonce và PKCE đúng | Luồng hoàn tất và tạo phiên ứng dụng |
| Callback thiếu hoặc sai state trong thiết kế đang yêu cầu state | Ứng dụng từ chối trước khi tạo phiên |
| State đúng nhưng không thuộc ngữ cảnh trình duyệt | Không chấp nhận như giao dịch hợp lệ |
| Verifier sai nhưng có định dạng hợp lệ | Không đổi code lấy token được |
| Thiếu challenge trên client bắt buộc PKCE | Authorization request bị từ chối theo chính sách |
| Thiếu verifier khi code đã gắn PKCE | Token request thất bại |
| Thay `S256` bằng phương thức không được chấp nhận | Không vượt qua chính sách client |
| ID token sai nonce của giao dịch | Ứng dụng không tạo phiên |
| Gửi lại code đã được sử dụng | Không cấp token như một lần cấp quyền mới |
| Redirect ở token request khác giao dịch ban đầu | Không hoàn tất token exchange |
| Hai tab đăng nhập song song | Không đọc chéo state, nonce hoặc verifier |
| Callback đổi replica | Đọc được giao dịch đúng hoặc bị từ chối có kiểm soát theo thiết kế |
| Khởi động lại node trong lúc đăng nhập | Hành vi phù hợp mô hình lưu trữ, không chấp nhận callback thiếu ràng buộc |
| Callback GET và form_post theo cấu hình được hỗ trợ | Parser và cookie hoạt động đúng từng mode |
| Reload sau khi login đã hoàn tất | Không vô tình đổi lại code hoặc tạo vòng lặp đăng nhập |

Kiểm thử thành công không chỉ là người dùng nhìn thấy trang chủ. Cần chứng minh trường hợp sai bị chặn tại đúng lớp và dữ liệu nhạy cảm không bị ghi vào log khi xử lý lỗi.

## 12. Các tình huống thực tế

### Tình huống A: Hai tab gây state và PKCE lỗi luân phiên

Ứng dụng lưu một bộ `state`, `nonce`, `verifier` dưới khóa `current_login`. Tab B ghi đè dữ liệu của tab A. Tùy thứ tự callback, ứng dụng báo state mismatch hoặc lấy được state theo cách sai rồi bị PKCE từ chối.

Bằng chứng: timeline cho thấy hai lần khởi tạo trước callback, nhưng storage chỉ còn một giao dịch. Cách sửa: quản lý giao dịch riêng theo cơ chế thư viện, kiểm tra browser binding và vòng đời; không bỏ kiểm tra state để đi tiếp.

### Tình huống B: Keycloak trả token nhưng ứng dụng báo nonce mismatch

Token exchange đã thành công. Ứng dụng lấy nonce từ một cookie vừa bị lần đăng nhập khác cập nhật thay vì nonce của giao dịch tương ứng.

Bằng chứng: mốc nhận token thành công có trước lỗi xác minh ID token; dữ liệu giao dịch bị dùng chung. Cách sửa: liên kết nonce theo đúng giao dịch và dọn dữ liệu khi kết thúc; không sửa thời hạn authorization code vì lỗi xảy ra sau bước đổi code.

### Tình huống C: Lỗi chỉ xuất hiện khi bật cân bằng tải

Login bắt đầu ở A, callback tới B. Dữ liệu giao dịch chỉ lưu trong bộ nhớ A. Keycloak không thể khôi phục state hoặc verifier mà ứng dụng chưa lưu chia sẻ.

Bằng chứng: request khởi tạo và callback nằm ở hai replica; bản ghi lookup thất bại tại B. Cách sửa: chọn cơ chế lưu giao dịch và khóa cookie phù hợp môi trường nhiều node, rồi kiểm tra failover. Không mặc định đây là lỗi cluster của Keycloak.

### Tình huống D: Refresh trang callback tạo `invalid_grant`

Lần đổi code đầu đã thành công nhưng URL callback còn trong lịch sử và handler có thể chạy lại. Request thứ hai dùng code cũ bị từ chối.

Bằng chứng: hai token request thuộc cùng giao dịch, lần đầu thành công. Cách sửa: một nơi sở hữu việc đổi code, giao dịch được tiêu thụ phù hợp và người dùng được điều hướng tới URL sạch. Không tăng TTL code vì lỗi là dùng lại.

## 13. Bài thực hành và tiêu chí hoàn thành

Thiết kế một bài thử với một realm, một client, hai tab và hai replica của ứng dụng. Ghi mô hình lưu giao dịch trước khi chạy, bao gồm cookie/binding, thời hạn, kho lưu và cách ngăn xử lý đồng thời.

Thực hiện lần lượt:

1. Luồng Code + PKCE thành công với state và nonce do thư viện quản lý.
2. Một request đổi code dùng verifier khác.
3. Hai lần bắt đầu đăng nhập trước khi callback đầu trở về.
4. Callback tới replica khác replica đã khởi tạo.
5. Một lần xử lý lại callback sau khi giao dịch đã hoàn tất.

Với mỗi phép thử, ghi giai đoạn bị chặn, thành phần phát hiện, loại lỗi và correlation ID nội bộ. Chỉ sử dụng dữ liệu tổng hợp hoặc đã được loại bỏ credentials.

Bài thực hành đạt yêu cầu khi người học giải thích được sự khác nhau giữa “không tìm thấy giao dịch”, “verifier không chứng minh được challenge”, “code không còn dùng được” và “ID token không khớp nonce”. Từ đó có thể sửa đúng nơi lưu hoặc xử lý giao dịch, thay vì vô hiệu hóa các kiểm tra đang bảo vệ luồng đăng nhập.
