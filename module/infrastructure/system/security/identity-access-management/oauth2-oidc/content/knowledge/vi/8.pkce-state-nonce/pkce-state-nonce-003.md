# Sinh ngẫu nhiên, độ dài và biểu diễn base64url đúng chuẩn

## Mục tiêu bài học

Sau bài học, người học có thể tạo `code_verifier`, `code_challenge`, `state` và `nonce` bằng nguồn ngẫu nhiên an toàn; chọn độ dài phù hợp; giải thích cách mã hóa Base64url; tính PKCE challenge theo phương thức `S256`; và kiểm tra các lỗi thường gặp khiến authorization flow thất bại hoặc suy yếu về bảo mật.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cũng như phòng vệ cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## Vì sao cách sinh và biểu diễn các giá trị này quan trọng?

OAuth 2.0 và OIDC sử dụng một số giá trị ngẫu nhiên để liên kết các bước của một giao dịch và ngăn kẻ tấn công giả mạo hoặc phát lại phản hồi:

- `code_verifier` là bí mật tạm thời do client tạo và giữ trong một giao dịch PKCE.
- `code_challenge` là giá trị được tính từ verifier và gửi đến authorization server trước khi người dùng xác thực.
- `state` liên kết phản hồi authorization với yêu cầu mà client đã khởi tạo, giúp chống giả mạo và nhầm lẫn giao dịch.
- `nonce` liên kết ID token với yêu cầu xác thực OIDC, giúp phát hiện token bị phát lại hoặc gắn sai giao dịch.

Các giá trị này phải khó đoán. Nếu chúng được tạo từ thời gian, bộ đếm, tên người dùng hoặc bộ sinh số ngẫu nhiên không an toàn, kẻ tấn công có thể đoán hoặc tái tạo giá trị để can thiệp vào luồng. Nếu biểu diễn sai, client và authorization server có thể tính ra các giá trị khác nhau, làm PKCE thất bại hoặc khiến dữ liệu bị xử lý sai.

## Dùng bộ sinh số ngẫu nhiên an toàn mật mã

Hãy dùng **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)** do hệ điều hành, nền tảng hoặc môi trường thực thi cung cấp. CSPRNG được thiết kế để tạo đầu ra khó dự đoán ngay cả khi kẻ tấn công biết các đầu ra trước đó.

Ví dụ nguồn phù hợp:

- Web: Web Crypto API, chẳng hạn `crypto.getRandomValues()`.
- Mobile và desktop: API sinh số ngẫu nhiên an toàn của hệ điều hành hoặc nền tảng.
- Backend và dịch vụ: CSPRNG của runtime hoặc thư viện mật mã đáng tin cậy, được hệ điều hành hỗ trợ.

Không dùng `Math.random()`, timestamp, số thứ tự, bộ đếm, mã người dùng, mã phiên tuần tự hoặc giá trị có thể dự đoán để tạo verifier, state hay nonce. UUID hoặc mã định danh thông thường cũng không nên được dùng thay CSPRNG nếu chưa xác định rõ mức entropy và đặc tính của bộ sinh.

Một giá trị ngẫu nhiên tốt cần đáp ứng ba điều:

1. Được sinh độc lập cho mỗi giao dịch xác thực/ủy quyền.
2. Có đủ entropy để không thể đoán bằng thử vét cạn trong thực tế.
3. Được lưu và gắn với đúng giao dịch cho đến khi xác minh xong, sau đó được xóa hoặc đánh dấu đã sử dụng.

## Độ dài và entropy cần dùng

Độ dài chuỗi ký tự và entropy là hai khái niệm khác nhau. Độ dài cho biết có bao nhiêu ký tự được biểu diễn; entropy cho biết có bao nhiêu bit ngẫu nhiên thực sự. Một chuỗi dài nhưng chỉ chứa timestamp hoặc ký tự lặp vẫn có entropy thấp.

### `code_verifier` theo PKCE

RFC 7636 quy định `code_verifier` có độ dài từ **43 đến 128 ký tự**, sử dụng các ký tự không dành riêng trong URI: chữ cái ASCII, chữ số và các ký tự `-`, `.`, `_`, `~`.

Một cách tạo đơn giản là sinh **32 byte ngẫu nhiên** rồi mã hóa Base64url và bỏ padding. 32 byte chứa 256 bit entropy; biểu diễn Base64url không padding có độ dài 43 ký tự, nằm trong giới hạn PKCE và chỉ dùng các ký tự hợp lệ.

```text
32 byte ngẫu nhiên
      |
      v
Base64url, bỏ dấu '=' cuối
      |
      v
code_verifier dài 43 ký tự
```

Có thể dùng verifier dài hơn, miễn là kết quả có từ 43 đến 128 ký tự hợp lệ và được tạo từ nguồn ngẫu nhiên an toàn. Không cần tự thêm ký tự cho đủ độ dài nếu verifier đã được tạo đúng cách.

### `state` và `nonce`

OAuth 2.0 và OIDC không quy định một độ dài chuỗi cố định chung cho `state` và `nonce`. Ứng dụng nên chọn giá trị có entropy đủ cao, độc lập cho từng giao dịch. Một khuyến nghị thực tế là sinh **ít nhất 128 bit ngẫu nhiên**; có thể dùng 32 byte (256 bit) để thống nhất cách tạo và có biên an toàn rộng.

Nếu sinh 32 byte rồi biểu diễn Base64url không padding, chuỗi `state` hoặc `nonce` cũng dài 43 ký tự. Đây là lựa chọn triển khai phổ biến, không phải yêu cầu bắt buộc của giao thức. Điều quan trọng là tính khó đoán, tính duy nhất theo giao dịch và cách lưu/kiểm tra đúng.

| Giá trị | Mục đích | Độ dài/entropy thực tế nên dùng | Có phải gửi qua trình duyệt? |
|---|---|---|---|
| `code_verifier` | Chứng minh client đang đổi code là bên đã khởi tạo PKCE. | RFC 7636: 43–128 ký tự hợp lệ; 32 byte CSPRNG mã hóa Base64url tạo chuỗi 43 ký tự là lựa chọn phù hợp. | Không gửi trong authorization request; chỉ gửi ở token request khi đổi code. |
| `code_challenge` | Giá trị dẫn xuất từ verifier để authorization server gắn với authorization code. | Với `S256`, SHA-256 tạo 32 byte; Base64url không padding tạo 43 ký tự. | Có, được gửi trong authorization request. Không cần giữ bí mật. |
| `state` | Liên kết callback với giao dịch đã bắt đầu, chống giả mạo/nhầm phản hồi. | Không có độ dài bắt buộc chung; nên có ít nhất 128 bit entropy. | Có, trong authorization request và phản hồi. |
| `nonce` | Liên kết ID token với yêu cầu OIDC, chống phát lại trong sai ngữ cảnh. | Không có độ dài bắt buộc chung; nên có ít nhất 128 bit entropy. | Có trong authorization request; giá trị tương ứng được kiểm tra trong ID token. |

## Base64 và Base64url khác nhau như thế nào?

Base64 mã hóa dữ liệu nhị phân thành văn bản bằng bảng ký tự gồm chữ cái, chữ số, `+`, `/` và có thể có dấu `=` ở cuối để padding. Base64url là biến thể an toàn hơn khi đưa vào URL hoặc các thành phần URL:

- Thay `+` bằng `-`.
- Thay `/` bằng `_`.
- Bỏ dấu padding `=` ở cuối khi tạo biểu diễn Base64url không padding.

Ví dụ về phép chuyển đổi ký tự:

| Base64 | Base64url |
|---|---|
| `+` | `-` |
| `/` | `_` |
| `=` ở cuối | Bỏ đi trong biểu diễn không padding |

Base64url là phép mã hóa biểu diễn, không phải mã hóa bí mật. Ai có chuỗi Base64url đều có thể giải mã về dữ liệu ban đầu nếu biết định dạng. Vì vậy, không dùng Base64url để bảo vệ bí mật; tính khó đoán của giá trị đến từ CSPRNG và cách quản lý dữ liệu.

Trong PKCE, Base64url được dùng để biểu diễn verifier và kết quả băm. `code_challenge` với phương thức `S256` phải là Base64url của 32 byte digest SHA-256, không có padding. Không dùng Base64 thông thường, không giữ dấu `=`, không đổi chữ hoa/thường và không thay ký tự tùy tiện.

## Tính `code_challenge` theo phương thức `S256`

Với PKCE, client tạo `code_verifier` trước. Sau đó client tính:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

Trình tự chính xác:

1. Sinh verifier bằng CSPRNG và đảm bảo chuỗi có 43–128 ký tự hợp lệ.
2. Lấy byte ASCII của chính chuỗi verifier. Vì verifier chỉ chứa ký tự ASCII hợp lệ, mỗi ký tự được biểu diễn bằng một byte ASCII tương ứng.
3. Tính SHA-256 trên các byte đó, thu được digest 32 byte.
4. Mã hóa digest bằng Base64url và bỏ padding `=` ở cuối.
5. Gửi `code_challenge` cùng `code_challenge_method=S256` trong authorization request.
6. Giữ nguyên verifier ở client để gửi đến token endpoint khi đổi authorization code.

Authorization server lưu hoặc liên kết challenge với authorization code. Khi client đổi code, server tính lại challenge từ verifier nhận được và so sánh với challenge đã lưu. Nếu không khớp, server từ chối việc đổi code.

```mermaid
flowchart TD
    A[CSPRNG sinh 32 byte] --> B[Base64url không padding]
    B --> C[code_verifier 43 ký tự]
    C --> D[Chuyển verifier thành byte ASCII]
    D --> E[SHA-256]
    E --> F[Base64url không padding]
    F --> G[code_challenge]
    G --> H[Gửi challenge và S256 ở authorization request]
    C --> I[Giữ verifier trong giao dịch]
    I --> J[Gửi verifier ở token request]
    J --> K[Authorization server tính lại challenge]
    K --> L{Challenge khớp?}
    L -- Có --> M[Tiếp tục đổi code]
    L -- Không --> N[Từ chối token request]
```

Không gửi verifier trong authorization request. Nếu kẻ tấn công chỉ quan sát được challenge và authorization code, họ vẫn không thể đổi code thành công nếu không có verifier tương ứng.

## Ví dụ triển khai bằng Web Crypto API

Đoạn JavaScript sau minh họa cách sinh byte ngẫu nhiên, mã hóa Base64url không padding và tính PKCE `S256`. Web Crypto API cần môi trường bảo mật phù hợp (thường là HTTPS hoặc localhost trong phát triển).

```javascript
function randomBytes(length = 32) {
  const bytes = new Uint8Array(length);
  crypto.getRandomValues(bytes);
  return bytes;
}

function base64url(bytes) {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }

  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

async function createPkcePair() {
  // 32 byte ngẫu nhiên -> verifier Base64url dài 43 ký tự.
  const verifier = base64url(randomBytes(32));

  // Verifier chỉ chứa ASCII; TextEncoder tạo đúng byte ASCII tương ứng.
  const verifierBytes = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", verifierBytes);
  const challenge = base64url(new Uint8Array(digest));

  return {
    code_verifier: verifier,
    code_challenge: challenge,
    code_challenge_method: "S256"
  };
}

function createState() {
  return base64url(randomBytes(32));
}

function createNonce() {
  return base64url(randomBytes(32));
}
```

Trong ví dụ, mỗi lần gọi `createState()` hoặc `createNonce()` sẽ sinh một giá trị mới từ 32 byte ngẫu nhiên. Trong ứng dụng thực tế, cần gắn state, nonce và verifier với đúng giao dịch đăng nhập, lưu ở nơi phù hợp với kiến trúc client, đặt thời hạn ngắn và xóa sau khi hoàn tất hoặc hủy giao dịch.

Không ghi verifier hoặc refresh/access token vào console hay log. Challenge, state và nonce có thể xuất hiện trong URL hoặc thông điệp giao thức, nhưng vẫn cần tránh ghi toàn bộ callback URL vào log vì URL có thể chứa authorization code và các giá trị liên kết giao dịch.

## Quản lý `state` đúng cách

Client tạo state ngẫu nhiên trước khi chuyển người dùng đến authorization server và lưu mối liên hệ giữa state với giao dịch đang chờ. Khi callback quay lại, client phải kiểm tra state nhận được khớp với một giao dịch còn hiệu lực do chính client khởi tạo.

Một cách xử lý điển hình:

1. Sinh state bằng CSPRNG cho mỗi lần bắt đầu authorization.
2. Lưu state cùng session hoặc transaction identifier phía client/backend.
3. Gửi state trong authorization request.
4. Khi nhận callback thành công hoặc lỗi, lấy state từ phản hồi và so khớp với giao dịch đang chờ.
5. Từ chối phản hồi nếu state thiếu, không khớp, đã hết hạn hoặc đã được dùng.
6. Đánh dấu giao dịch hoàn tất và xóa state sau khi xử lý.

State không cần chứa thông tin cá nhân hoặc dữ liệu nghiệp vụ. Nếu ứng dụng cần mang theo đường dẫn quay về sau đăng nhập, hãy lưu đường dẫn đó ở trạng thái phía client và dùng state như khóa tra cứu ngẫu nhiên. Không nhúng URL tùy ý vào state rồi chuyển hướng mà không kiểm tra, vì có thể tạo open redirect.

State thường đi qua trình duyệt nên không phải bí mật theo nghĩa verifier. Tuy nhiên, giá trị khó đoán và việc gắn nó với đúng session giúp ngăn kẻ tấn công tự tạo hoặc tiêm phản hồi authorization vào một phiên khác. Không tái sử dụng một state cố định cho mọi lần đăng nhập.

## Quản lý `nonce` đúng cách

Trong OIDC, client có thể gửi nonce trong authorization request. OpenID Provider đưa giá trị tương ứng vào claim `nonce` của ID token. Client phải so sánh claim này với nonce đã lưu trong giao dịch ban đầu trước khi chấp nhận ID token.

Quy trình:

1. Sinh nonce ngẫu nhiên độc lập cho từng yêu cầu xác thực OIDC.
2. Lưu nonce gắn với giao dịch và session đang chờ.
3. Gửi nonce trong authorization request.
4. Nhận ID token và xác minh chữ ký, issuer, audience, thời hạn cùng các claim bắt buộc.
5. So khớp claim nonce trong ID token với giá trị đã lưu.
6. Từ chối ID token nếu nonce thiếu khi giao dịch yêu cầu nonce, hoặc giá trị không khớp.
7. Xóa nonce sau khi giao dịch kết thúc.

Nonce không thay thế state. State được kiểm tra trong authorization response để liên kết callback với giao dịch; nonce được kiểm tra bên trong ID token để liên kết token xác thực với yêu cầu OIDC. Một giá trị ngẫu nhiên dùng cho cả hai vai trò làm giảm khả năng phân tách và có thể gây lỗi triển khai.

## Lưu trữ và gắn các giá trị với giao dịch

Các giá trị phải được lưu đúng nơi và đúng thời gian:

| Giá trị | Nơi cần giữ | Khi nào xóa? |
|---|---|---|
| `code_verifier` | Bộ nhớ giao dịch phía client; với web backend có thể lưu phía server theo session. Với public client, dùng cơ chế lưu tạm phù hợp và bảo vệ khỏi mã độc trong môi trường chạy. | Sau khi đổi code thành công, giao dịch thất bại hoặc hết hạn. |
| `state` | Trạng thái giao dịch gắn với user agent/session hoặc transaction phía server. | Sau khi callback được xác minh hoặc giao dịch hết hạn. |
| `nonce` | Trạng thái giao dịch OIDC gắn với yêu cầu xác thực. | Sau khi ID token được xác minh hoặc giao dịch hết hạn. |
| `code_challenge` | Có thể tái tạo từ verifier hoặc giữ trong dữ liệu giao dịch nếu cần; authorization server lưu liên kết với code. | Sau khi giao dịch kết thúc theo chính sách. |

Mỗi lần đăng nhập song song phải có bộ giá trị riêng. Nếu người dùng mở hai tab và khởi tạo hai giao dịch, không được ghi đè verifier, state hoặc nonce của giao dịch này bằng giao dịch kia. Với ứng dụng nhiều tab, nhiều tiến trình hoặc nhiều instance, cần có khóa giao dịch riêng và xử lý callback theo đúng khóa đó.

## Những lỗi biểu diễn thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Dùng `Math.random()` hoặc timestamp | Giá trị có thể dự đoán. | Dùng CSPRNG từ nền tảng hoặc hệ điều hành. |
| Sinh verifier quá ngắn | Không đáp ứng giới hạn PKCE hoặc giảm entropy. | Dùng 32 byte ngẫu nhiên và Base64url không padding để có verifier 43 ký tự. |
| Dùng verifier có ký tự ngoài tập cho phép | Authorization server từ chối yêu cầu hoặc client không tương thích. | Dùng Base64url không padding hoặc kiểm tra ký tự theo RFC 7636. |
| Dùng Base64 thông thường | Có thể sinh `+`, `/`, `=` không phù hợp với biểu diễn PKCE. | Chuyển `+` thành `-`, `/` thành `_` và bỏ padding cuối. |
| Giữ dấu `=` padding trong challenge | Challenge không đúng biểu diễn Base64url được yêu cầu. | Bỏ toàn bộ dấu `=` ở cuối. |
| Hash chuỗi Base64url của verifier thay vì byte ASCII của verifier | Challenge không khớp với phép tính PKCE chuẩn. | SHA-256 trên byte ASCII của chính `code_verifier`. |
| Dùng Base64url trước khi hash rồi hash lần nữa | Sai thứ tự xử lý. | Hash verifier trước, sau đó mới Base64url digest. |
| Dùng `plain` thay vì `S256` cho triển khai mới | Không có lớp băm bảo vệ challenge. | Dùng `code_challenge_method=S256`. |
| Dùng lại verifier/state/nonce giữa các giao dịch | Có thể liên kết nhầm phản hồi hoặc mở cơ hội phát lại. | Sinh bộ giá trị mới cho từng giao dịch và xóa sau khi dùng. |
| Chỉ kiểm tra chữ ký ID token, bỏ qua nonce | Có thể chấp nhận token hợp lệ về chữ ký nhưng thuộc giao dịch khác. | Xác minh nonce cùng các claim OIDC bắt buộc. |

## Ví dụ một giao dịch có đủ ba giá trị

Một ứng dụng web bắt đầu đăng nhập OIDC. Backend sinh một verifier, tính challenge, đồng thời sinh state và nonce độc lập. Các giá trị minh họa:

```text
code_verifier = <chuỗi ngẫu nhiên 43-128 ký tự hợp lệ>
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
state = <giá trị ngẫu nhiên độc lập>
nonce = <giá trị ngẫu nhiên độc lập>
```

Backend lưu cả verifier, state và nonce trong transaction đang chờ, sau đó chuyển trình duyệt đến authorization endpoint với challenge, state và nonce. Khi callback trả về, backend kiểm tra state trước. Nếu state hợp lệ, backend gửi authorization code và verifier đến token endpoint. Sau khi nhận ID token, backend xác minh chữ ký, issuer, audience, thời hạn và nonce. Nếu mọi kiểm tra thành công, backend tạo phiên ứng dụng và xóa dữ liệu giao dịch tạm thời.

Nếu callback trả state không khớp, backend từ chối phản hồi và không đổi code. Nếu token endpoint từ chối do verifier không khớp, backend hủy giao dịch và khởi tạo luồng mới khi cần. Nếu ID token có nonce khác giá trị đã lưu, backend không tạo phiên đăng nhập từ token đó.

## Checklist trước khi đưa vào sử dụng

- Các giá trị có được sinh từ CSPRNG của nền tảng không?
- `code_verifier` có từ 43 đến 128 ký tự hợp lệ theo PKCE không?
- `code_challenge` có được tính từ byte ASCII của verifier bằng SHA-256 không?
- Challenge có được biểu diễn bằng Base64url không padding và request có ghi `code_challenge_method=S256` không?
- State và nonce có entropy đủ cao, được sinh riêng cho từng giao dịch không?
- State có được so khớp với giao dịch đang chờ ở cả phản hồi thành công và lỗi không?
- Nonce có được kiểm tra trong ID token đã xác minh không?
- Verifier có chỉ được gửi đến token endpoint, không xuất hiện trong authorization URL hoặc log không?
- Các giá trị tạm thời có được lưu gắn với đúng session/giao dịch và xóa khi hoàn tất không?
- Các giao dịch song song có thể tồn tại độc lập mà không ghi đè trạng thái của nhau không?

## Tự kiểm tra

1. Vì sao `Math.random()` không phù hợp để tạo `code_verifier`, `state` hoặc `nonce`?
2. RFC 7636 quy định `code_verifier` có độ dài và tập ký tự như thế nào?
3. Vì sao 32 byte ngẫu nhiên khi mã hóa Base64url không padding tạo ra verifier 43 ký tự?
4. Base64url khác Base64 thông thường ở những ký tự nào và cách xử lý padding ra sao?
5. Công thức PKCE `S256` phải hash dữ liệu nào và mã hóa kết quả theo thứ tự nào?
6. `state` và `nonce` bảo vệ những phần nào của luồng? Vì sao không dùng thay thế lẫn nhau?
7. Client cần làm gì nếu state không khớp hoặc nonce trong ID token khác giá trị đã gửi?

Khi triển khai, hãy sinh mọi giá trị từ CSPRNG, dùng Base64url không padding cho các chuỗi cần biểu diễn an toàn trong URL, tuân thủ giới hạn verifier của PKCE và gắn state/nonce/verifier với từng giao dịch riêng. Một phép tính đúng chuẩn và một quy trình lưu/xóa đúng vòng đời giúp client vừa đổi authorization code an toàn vừa xác minh phản hồi OIDC đúng ngữ cảnh.
