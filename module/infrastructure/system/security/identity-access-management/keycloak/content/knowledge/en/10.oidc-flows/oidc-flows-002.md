# Authorization Code Flow cùng PKCE

Authorization Code Flow cho phép ứng dụng nhận một mã ủy quyền ngắn hạn qua trình duyệt rồi đổi mã đó tại token endpoint. PKCE bổ sung một ràng buộc: mã chỉ được đổi khi bên gọi chứng minh biết `code_verifier` đã gắn với yêu cầu ban đầu.

Trong Keycloak, đây là mô hình quan trọng cho đăng nhập OIDC của web, SPA và ứng dụng native. Public client cần cơ chế phù hợp với việc không giữ được shared secret; confidential client có thể kết hợp xác thực client với PKCE vì hai cơ chế giải quyết những phần khác nhau của giao dịch.

Bài học thuộc chương **Luồng OIDC**, trình bày quá trình từ tạo giao dịch tới xác minh token và xử lý lỗi. Nội dung áp dụng cho nhiều nền tảng và ngôn ngữ, không phụ thuộc framework bảo mật của ứng dụng.

## 1. Các bên tham gia

| Thành phần | Trách nhiệm |
|---|---|
| Người dùng | Thực hiện xác thực và tương tác cần thiết |
| User agent, thường là trình duyệt | Điều hướng giữa client và Keycloak |
| Client | Khởi tạo giao dịch, nhận code, đổi code và kiểm tra kết quả |
| Keycloak | Xác thực, cấp code, kiểm tra yêu cầu đổi code và phát token |
| Resource server/API | Xác minh access token và thực thi quyền trên tài nguyên |

Client có thể chạy ở backend, trình duyệt hoặc ứng dụng native. Nơi thực hiện giao thức quyết định cách giữ trạng thái và xác thực client.

### 1.1. Public và confidential vẫn dùng cùng ý tưởng PKCE

- Public client không dựa vào secret dùng chung nhúng trong bản phân phối.
- Confidential client xác thực với Keycloak bằng phương thức được cấu hình, như secret hoặc chữ ký.
- PKCE gắn authorization code với giao dịch do client khởi tạo.

Có client secret không tự thay thế PKCE. Có PKCE cũng không tự thay thế xác thực client của một confidential client.

## 2. Vì sao không chỉ nhận code rồi đổi lấy token?

Authorization code đi qua đường điều hướng mà trình duyệt hoặc hệ điều hành xử lý. Nếu một bên khác lấy được code, hệ thống cần ngăn họ đổi code thành token chỉ nhờ biết Client ID và callback.

PKCE giải quyết bằng hai giá trị:

```text
code_verifier: bí mật ngẫu nhiên riêng của giao dịch
code_challenge: giá trị suy ra từ verifier, gửi ở bước khởi tạo
```

Keycloak lưu quan hệ giữa code được phát và challenge đã nhận. Khi đổi code, client đưa verifier; Keycloak tính lại challenge để so sánh.

Với phương thức `S256`:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

Base64URL ở đây dùng dạng phù hợp với PKCE, không giữ padding `=`. Phải băm verifier, không phải băm code hoặc secret của client.

### 2.1. Yêu cầu đối với verifier

Verifier cần ngẫu nhiên từ nguồn mật mã, dùng riêng cho từng giao dịch và đáp ứng tập ký tự/độ dài của PKCE. Độ dài chuẩn nằm trong khoảng 43–128 ký tự thuộc tập ký tự được phép.

Một cách tạo thường dùng là sinh 32 byte ngẫu nhiên rồi mã hóa Base64URL phù hợp. Không dùng timestamp, username, mã tenant hoặc một chuỗi cố định làm verifier.

Nên để thư viện OIDC có chất lượng thực hiện phần này và quản lý giao dịch, thay vì tự viết toàn bộ luồng chỉ dựa trên vài đoạn HTTP.

## 3. state, nonce và PKCE khác nhau thế nào?

| Giá trị | Gửi ở đâu? | Kiểm tra ở đâu? | Vai trò chính |
|---|---|---|---|
| `state` | Authorization request và được trả lại trong kết quả | Client tại callback | Ràng buộc kết quả với giao dịch và ngữ cảnh trình duyệt phù hợp |
| `nonce` | Authorization request OIDC | Client đối chiếu trong ID token khi đã yêu cầu | Ràng buộc ID token với yêu cầu xác thực |
| `code_challenge` | Authorization request | Keycloak lưu cho giao dịch | Cam kết với verifier mà client sẽ chứng minh sau đó |
| `code_verifier` | Token request | Keycloak tại bước đổi code | Chứng minh quyền sử dụng code theo ràng buộc PKCE |

Không gửi verifier trong authorization URL. Không dùng `state` thay cho verifier hoặc so sánh `nonce` với một claim tùy ý trong access token.

`state` phải gắn với giao dịch mà client đã khởi tạo trong ngữ cảnh phù hợp. Một giá trị ngẫu nhiên được chấp nhận từ callback nhưng không đối chiếu trạng thái đã lưu không tạo ra bảo vệ cần thiết.

## 4. Cấu hình client trong Keycloak

Trước khi chạy luồng:

1. Chọn đúng realm và đăng ký client OIDC.
2. Bật Standard flow cho Authorization Code.
3. Đặt client authentication theo khả năng public/confidential của thành phần thực hiện giao thức.
4. Cấu hình PKCE S256 theo lựa chọn và chính sách được hỗ trợ của phiên bản.
5. Đăng ký callback cụ thể trong Valid redirect URIs.
6. Chỉ cấu hình Web origins cần thiết nếu trình duyệt trực tiếp gọi các endpoint liên quan.
7. Tắt những luồng không được kiến trúc sử dụng, thay vì bật tất cả theo thói quen.
8. Gắn client scope, mapper và audience phù hợp với tài nguyên đích.

Một cấu hình yêu cầu PKCE phải thực sự từ chối giao dịch thiếu hoặc không đáp ứng phương thức được yêu cầu. Không chỉ kiểm tra rằng request hợp lệ có thể gửi `S256`.

### 4.1. Metadata và endpoint

Ứng dụng nên dùng issuer đã cấu hình tin cậy và cơ chế discovery của thư viện. Ví dụ địa chỉ discovery của realm có thể là:

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

Địa chỉ còn phụ thuộc hostname và context path thực tế. Từ metadata, client lấy authorization endpoint, token endpoint, khóa xác minh và các khả năng liên quan theo thư viện.

Không dùng một issuer tùy ý lấy từ token chưa xác minh để tự chọn nơi tin cậy hoặc tải khóa. Nguồn tin cậy phải được thiết lập trước theo kiến trúc.

## 5. Bước 1: Tạo và lưu giao dịch đăng nhập

Trước khi điều hướng, client tạo:

```text
state
nonce
code_verifier
code_challenge tương ứng
redirect_uri của giao dịch
thời điểm tạo và dữ liệu điều phối cần thiết
```

Các giá trị ngẫu nhiên phải có vòng đời và mục đích riêng theo thư viện. Không tái sử dụng một verifier cho mọi lần đăng nhập.

### 5.1. Lưu trạng thái qua redirect

Dữ liệu giao dịch phải tồn tại khi người dùng quay lại callback:

- Backend có thể lưu trong session hoặc kho giao dịch dùng chung phù hợp.
- SPA cần cơ chế lưu trạng thái của thư viện tồn tại qua điều hướng và có phạm vi phù hợp.
- Native app cần quản lý trạng thái giao dịch cùng callback của nền tảng.

Nếu một trang bị tải lại hoàn toàn, biến trong bộ nhớ của trang trước có thể không còn. Cách lưu phải phù hợp luồng thực tế, không chỉ hoạt động trong một thử nghiệm không rời trang.

Không đưa verifier vào log, URL hoặc công cụ phân tích. Nó là bí mật ngắn hạn của giao dịch.

### 5.2. Nhiều tab và nhiều giao dịch

Mỗi giao dịch cần bản ghi riêng. Nếu mọi lần đăng nhập ghi đè một biến `current_verifier`, người dùng mở hai tab có thể khiến callback của giao dịch thứ nhất dùng verifier của giao dịch thứ hai.

Dùng mã giao dịch và trạng thái được thư viện quản lý để đối chiếu đúng, đồng thời xóa dữ liệu sau khi hoàn tất hoặc hết thời hạn.

## 6. Bước 2: Gửi authorization request

Ví dụ public client `learning-spa` dùng callback cố định:

```http
GET /realms/learning/protocol/openid-connect/auth?response_type=code&client_id=learning-spa&redirect_uri=https%3A%2F%2Flearn.example.com%2Fauth%2Fcallback&scope=openid%20profile&state=<random-state>&nonce=<random-nonce>&code_challenge=<derived-challenge>&code_challenge_method=S256 HTTP/1.1
Host: sso.example.com
```

Các giá trị trong dấu ngoặc nhọn là placeholder; request cần được thư viện xây và mã hóa đúng.

| Tham số | Ý nghĩa |
|---|---|
| `response_type=code` | Yêu cầu authorization code |
| `client_id` | Định danh client đã đăng ký |
| `redirect_uri` | Callback của giao dịch, phải được phép |
| `scope=openid ...` | Yêu cầu OIDC và các phạm vi liên quan |
| `state` | Dữ liệu tương quan được client kiểm tra khi quay lại |
| `nonce` | Giá trị đối chiếu trong ID token theo giao dịch |
| `code_challenge` | Kết quả biến đổi verifier |
| `code_challenge_method=S256` | Phương thức PKCE đang sử dụng |

Không đặt client secret vào URL này. Client secret của backend phải tiếp tục nằm ở backend.

### 6.1. Callback không phải trang quay lại tùy ý

Nên dùng callback ổn định đã đăng ký. Nếu cần trở lại một khóa học hoặc màn hình cụ thể, lưu đích nội bộ trong trạng thái giao dịch và kiểm tra nó trước khi điều hướng sau đăng nhập.

Không dùng một `returnTo` tùy ý từ người dùng để tạo open redirect, dù callback với Keycloak đã hợp lệ.

## 7. Bước 3: Keycloak xác thực và cấp code

Keycloak kiểm tra client và yêu cầu, thực hiện luồng xác thực cùng các bước cần thiết như MFA hoặc consent theo cấu hình. Khi thành công, trình duyệt được chuyển về callback với code và dữ liệu tương quan.

Hình dạng minh họa:

```text
https://learn.example.com/auth/callback?code=<authorization-code>&state=<returned-state>
```

Authorization code không phải access token và không phải ID token. Nó có thời hạn ngắn và gắn với ngữ cảnh giao dịch. Không gửi code cho API nghiệp vụ.

### 7.1. Khi người dùng từ chối hoặc hủy

Callback có thể mang lỗi giao thức thay vì code. Client vẫn phải kiểm tra tương quan trạng thái và xử lý kết quả an toàn.

Không tự động chuyển người dùng trở lại cùng luồng vô hạn khi họ vừa từ chối consent hoặc hủy đăng nhập. Cần có trạng thái và hành động tiếp theo rõ ràng trong sản phẩm.

## 8. Bước 4: Client kiểm tra callback

Trước khi đổi code, client cần kiểm tra theo thư viện:

1. Có giao dịch chờ hợp lệ tương ứng không?
2. `state` có khớp ngữ cảnh đã lưu không?
3. Giao dịch còn trong thời hạn và chưa hoàn tất chưa?
4. Có lỗi giao thức cần xử lý không?
5. Code được nhận có đúng hình dạng của kết quả mong đợi không?

Không đổi code nếu không tìm được giao dịch phù hợp rồi tự tạo verifier mới. Verifier mới sẽ không khớp challenge của code đó.

Cũng không dùng callback như một API nhận code tùy ý từ bất kỳ người gọi nào mà bỏ qua trạng thái đã lưu.

### 8.1. Giảm lưu lại code ngoài ý muốn

Sau khi xử lý, ứng dụng nên dọn URL callback theo cơ chế thư viện/kiến trúc phù hợp và điều hướng tới trang sạch. Không để code, state hoặc dữ liệu lỗi nhạy cảm bị thu thập bởi analytics và log không cần thiết.

Không đưa access token hoặc ID token lên URL trang nghiệp vụ để chuyển giữa các phần của ứng dụng.

## 9. Bước 5: Đổi code tại token endpoint

### 9.1. Public client

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=learning-spa&code=<authorization-code>&redirect_uri=https%3A%2F%2Flearn.example.com%2Fauth%2Fcallback&code_verifier=<original-verifier>
```

Phải dùng verifier gốc của chính giao dịch và redirect URI khớp yêu cầu tương ứng. Không có shared secret nhúng sẵn của public client trong request này.

### 9.2. Confidential client

Backend gửi các dữ liệu đổi code và xác thực client bằng phương thức đã cấu hình. Với `client_secret_basic`, hình dạng có thể là:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&code_verifier=<original-verifier>
```

Thư viện phải tạo thông tin xác thực đúng định dạng. Nếu dùng private key để ký client assertion, áp dụng phương thức đó thay vì tự thêm secret không phù hợp.

### 9.3. Keycloak kiểm tra những gì?

Theo luồng và cấu hình, Keycloak kiểm tra các điều kiện như:

- Code còn hợp lệ và chưa được sử dụng.
- Client và redirect URI phù hợp với giao dịch.
- Xác thực client khi client cần xác thực.
- Verifier khớp challenge đã gắn với code.
- Những điều kiện phiên, người dùng và chính sách có liên quan.

Đây không phải danh sách mọi kiểm tra nội bộ của mọi phiên bản. Điều quan trọng là không xem PKCE như một thay thế cho các ràng buộc còn lại.

## 10. Bước 6: Xử lý token response

Phản hồi thành công có thể chứa các thành phần theo scope, luồng và cấu hình:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "id_token": "<id-token>",
  "refresh_token": "<refresh-token-if-issued>",
  "scope": "openid profile"
}
```

Các giá trị và thời hạn trên chỉ minh họa. Không mặc định mọi triển khai phát refresh token với cùng điều kiện hoặc thời hạn như nhau.

### 10.1. Xác minh ID token

Client dùng thư viện OIDC để kiểm tra chữ ký, issuer, audience, thời hạn và các điều kiện của luồng. Nếu đã gửi nonce, đối chiếu nonce trong ID token với giao dịch tương ứng.

Không chỉ giải mã JWT và lấy email để xác định phiên. Danh tính OIDC cần được liên kết theo issuer/subject phù hợp, không dựa vào một địa chỉ email có thể thay đổi.

### 10.2. Dùng access token cho API

API nhận access token, xác minh token dành cho mình và thực thi quyền. Không gửi ID token thay access token chỉ vì cả hai đều có chữ ký của Keycloak.

Token đúng không đồng nghĩa được làm mọi việc. Role, scope/permission và điều kiện tenant/tài nguyên vẫn cần được kiểm tra.

### 10.3. Hoàn tất và dọn giao dịch

Sau khi xử lý thành công hoặc kết thúc bằng lỗi theo thiết kế, đánh dấu giao dịch đã dùng và dọn verifier, nonce cùng dữ liệu tạm phù hợp. Không để callback bị phát lại trở thành một lần đăng nhập mới không có kiểm tra.

Lưu token và tạo phiên theo ranh giới ứng dụng. Backend/BFF có thể giữ token ở máy chủ; SPA/native phải dùng cơ chế phù hợp môi trường và bảo vệ trước mã độc hoặc lộ dữ liệu.

## 11. Minh họa tạo PKCE bằng mã phía máy chủ

Ví dụ JavaScript với API mật mã chuẩn của môi trường Node.js:

```javascript
import { randomBytes, createHash } from 'node:crypto';

const codeVerifier = randomBytes(32).toString('base64url');
const codeChallenge = createHash('sha256')
  .update(codeVerifier, 'ascii')
  .digest('base64url');
```

Đoạn này chỉ minh họa phép tạo verifier/challenge. Nó không phải một triển khai OIDC hoàn chỉnh: còn thiếu quản lý giao dịch, state, nonce, callback, xác minh token và phiên.

Không dùng ví dụ mật mã để tự thay toàn bộ cơ chế của thư viện OIDC đã được chọn. Các lỗi thường xuất hiện ở việc gắn đúng dữ liệu với đúng giao dịch, không chỉ ở phép SHA-256.

## 12. Nhiều instance, callback đồng thời và retry

### 12.1. Callback có thể tới instance khác

Nếu backend có nhiều instance, dữ liệu giao dịch phải còn truy cập được khi callback tới một instance khác. Có thể dùng kho session/giao dịch chung hoặc thiết kế phù hợp với topology.

Một instance tạo verifier còn instance khác không tìm thấy không phải lỗi PKCE của Keycloak; đó là lỗi quản lý trạng thái của client.

### 12.2. Tránh đổi cùng code đồng thời

Callback trùng lặp hoặc người dùng tải lại trang có thể khiến nhiều yêu cầu cùng đổi một code. Cần cơ chế xử lý một lần theo thư viện và kho trạng thái của ứng dụng.

Không mở rộng thời hạn hoặc bỏ kiểm tra để khắc phục lỗi này. Code vốn được thiết kế để không sử dụng lại như một credential lâu dài.

### 12.3. Timeout tạo trạng thái kết quả chưa biết

Nếu token request timeout, Keycloak có thể đã xử lý code nhưng client chưa nhận response. Gửi lại có thể gặp lỗi vì code đã dùng.

Không coi một lỗi retry là lý do tạo verifier khác hoặc tiếp tục dùng code cũ vô hạn. Xử lý theo thư viện và chính sách của ứng dụng; nếu không thể khôi phục giao dịch an toàn, bắt đầu một giao dịch đăng nhập mới.

Các thao tác nghiệp vụ sau đăng nhập cũng cần tránh chạy hai lần chỉ vì callback được tải lại.

## 13. PKCE bảo vệ điều gì và không bảo vệ điều gì?

| Tình huống | Vai trò của PKCE |
|---|---|
| Bên khác có code nhưng không có verifier | Ràng buộc PKCE ngăn đổi code theo điều kiện tương ứng |
| Public client không có secret | Cung cấp bảo vệ cho giao dịch code mà không giả định shared secret bí mật |
| Confidential client có secret | Bổ sung ràng buộc giao dịch, không thay phương thức xác thực client |
| Mã độc chạy trong origin của SPA | Không tự bảo vệ mọi dữ liệu mà mã độc có thể đọc/thao tác |
| Access token đã bị lộ sau cấp | Không tự thu hồi hoặc ràng buộc lại token đã lộ |
| API bỏ kiểm tra audience | Không sửa lỗi xác minh token của API |
| Ứng dụng có open redirect | Không thay thế kiểm soát đích điều hướng của ứng dụng |
| Claim cấp quyền lấy từ dữ liệu tự sửa | Không xác minh mức tin cậy của nguồn claim |

Với native app, PKCE đặc biệt quan trọng khi callback đi qua cơ chế của hệ điều hành. Tuy vậy, vẫn cần chọn redirect và tác nhân trình duyệt phù hợp với nền tảng.

## 14. Lỗi thường gặp và cách kiểm tra

| Hiện tượng | Những điểm cần đối chiếu |
|---|---|
| Redirect URI bị từ chối | Scheme, host, port, path và allowlist; URL công khai sau proxy |
| Đổi code thất bại | Code hết hạn/đã dùng, client, redirect URI, verifier và phương thức xác thực |
| Chỉ lỗi khi mở hai tab | Dữ liệu giao dịch bị ghi đè hoặc ghép sai state/verifier |
| Chỉ lỗi khi có nhiều instance | Session/giao dịch không dùng được giữa các instance |
| Backend bị yêu cầu thông tin xác thực khác | Cấu hình client và thư viện không khớp |
| Public client cố gửi secret | Sai ranh giới public/confidential; không sửa bằng cách nhúng secret |
| Token hợp lệ nhưng ID token nonce sai | Giao dịch không khớp; không bỏ kiểm tra nonce để tiếp tục |
| Callback có lỗi nhưng ứng dụng cứ chuyển lại | Luồng xử lý hủy/từ chối hoặc lỗi tương tác chưa đúng |
| API trả 403 sau đăng nhập thành công | Kiểm tra quyền, scope, audience và tài nguyên; đăng nhập không tự cấp mọi quyền |

Các lỗi như `invalid_grant` hoặc `invalid_client` có nhiều nguyên nhân. Đối chiếu trạng thái giao dịch và log đã lọc bí mật, không chỉ dựa vào một chuỗi lỗi.

Không bật log toàn bộ token request để xem verifier hoặc secret. Metadata về giao dịch, client, thời điểm và kết quả thường đủ để thu hẹp vấn đề mà không lộ credential.

## 15. Ma trận kiểm thử trước khi vận hành

| Kiểm thử | Kết quả cần xác nhận |
|---|---|
| Code flow với S256 và verifier đúng | Hoàn tất theo cấu hình |
| Verifier sai | Token endpoint từ chối |
| Thiếu verifier khi PKCE bắt buộc | Bị từ chối |
| Thiếu challenge hoặc dùng phương thức không được phép | Bị từ chối theo chính sách bắt buộc |
| State không khớp hoặc không có giao dịch | Client không tiếp tục đổi code như giao dịch hợp lệ |
| Nonce không khớp ID token | Client không chấp nhận kết quả xác thực |
| Code được sử dụng lại | Không được coi như lần cấp token mới hợp lệ |
| Redirect URI ngoài danh sách | Bị từ chối |
| Hai tab đăng nhập đồng thời | Mỗi callback dùng đúng giao dịch và verifier |
| Callback tới instance khác | Trạng thái vẫn được tìm và kiểm tra đúng |
| User hủy hoặc từ chối consent | Không có phiên thành công giả và không lặp vô hạn |
| API nhận ID token hoặc access token sai audience | Bị từ chối theo hợp đồng |
| Token response bị mất hoặc timeout | Client xử lý kết quả chưa biết an toàn |

Kiểm thử thất bại nên được thực hiện trong realm và client thử nghiệm. Không cố làm yếu cấu hình production để xác nhận một giả thuyết.

## 16. Bài thực hành

Tạo một client thử nghiệm cho ứng dụng do bạn kiểm soát, với callback cụ thể và PKCE S256. Dùng thư viện OIDC để:

1. Quan sát authorization request có code challenge và không có verifier.
2. Quan sát callback chỉ mang code/kết quả giao thức, không phải access token theo luồng code này.
3. Quan sát token request có verifier và phương thức xác thực đúng loại client.
4. Xác nhận ID token được kiểm tra và API dùng access token.
5. Thử lỗi verifier trong môi trường kiểm soát.
6. Mở hai giao dịch ở hai tab để kiểm tra quản lý trạng thái.
7. Kiểm tra logout/phiên riêng theo thiết kế, không đồng nhất nó với việc hoàn tất PKCE.

Kết quả cần đạt là giải thích được code thuộc giao dịch nào, verifier được giữ ở đâu và ai xác minh từng giá trị. Authorization Code với PKCE hoạt động tốt khi toàn bộ chuỗi từ đăng ký client, callback, trạng thái giao dịch tới xác minh token đều giữ đúng ranh giới trách nhiệm.