# Client không tin cậy trong OAuth 2.0 và hệ thống opaque access token

## Mục tiêu học tập

Sau bài học **“Client không tin cậy”** thuộc chương **Client authentication**, bạn có thể:

- Phân biệt **public client không thể giữ bí mật**, **confidential client có khả năng bảo vệ credential** và **Client thực sự bị xâm phạm, bị giả mạo hoặc không được cấp quyền**.
- Giải thích vì sao `client_id` chỉ là định danh, `client_secret` nhúng vào SPA/mobile không chứng minh danh tính Client, và **PKCE không phải phương thức client authentication**.
- Mô tả cách Authorization Server (AS) xử lý yêu cầu từ public client bằng **Authorization Code + PKCE**, kiểm tra redirect URI, grant, scope, resource và quyền người dùng.
- Hiểu mối liên hệ giữa độ tin cậy của Client và việc AS phát hành **opaque access token**, Resource Server (RS) nhận Bearer token rồi **introspect** theo RFC 7662.
- Nhận biết những giới hạn của Bearer token: có token hợp lệ không đồng nghĩa bên gửi request chính là Client ban đầu; scope và audience không thay thế bảo vệ credential.
- Chọn cách giảm rủi ro phù hợp: PKCE S256, redirect URI chính xác, thời hạn token ngắn, refresh token rotation, BFF, kiểm soát XSS, sender-constrained token và cơ chế thu hồi.
- Phân biệt lỗi Client không xác thực được tại **token endpoint** với lỗi token không hợp lệ hoặc không đủ quyền tại **Resource Server**.
- Xây dựng checklist và ma trận kiểm thử cho SPA, mobile app, backend, API gateway và dịch vụ máy với máy.

## 1. “Client không tin cậy” nghĩa là gì?

Trong OAuth 2.0, **Client** là ứng dụng yêu cầu quyền truy cập tài nguyên qua một **Authorization Server (AS)**. Tên gọi “Client không tin cậy” có thể mô tả **những tình huống khác nhau**, không nên gộp làm một.

| Tình huống | Ví dụ | Kết luận bảo mật |
|---|---|---|
| **Public client** | SPA JavaScript trong trình duyệt, ứng dụng mobile phân phối cho người dùng. | Không thể dựa vào một secret tĩnh nhúng trong ứng dụng để xác thực Client một cách đáng tin. **Vẫn có thể là Client OAuth hợp lệ, đã đăng ký.** |
| **Confidential client** | Backend giữ secret/khóa trong môi trường máy chủ được kiểm soát. | Có khả năng bảo vệ credential và xác thực tại AS; vẫn có thể bị xâm nhập. |
| **Client chưa được đăng ký hoặc không được phép** | Ứng dụng lạ xin grant/scope bị cấm. | AS phải từ chối hoặc giới hạn theo chính sách; không coi một `client_id` tùy ý là đủ. |
| **Client bị giả mạo** | Ứng dụng khác tự khai `client_id` của một public client. | `client_id` không xác thực được ứng dụng; cần cơ chế bảo vệ từng luồng ủy quyền và ngăn giả mạo redirect/callback. |
| **Client bị xâm phạm** | XSS trong SPA, malware trên thiết bị, lộ backend credential. | Bên tấn công có thể đánh cắp token/code/secret, thực hiện hành động dưới quyền Client hoặc người dùng tùy tình huống. |

**Public client không đồng nghĩa Client độc hại.** Đây là một **phân loại theo khả năng giữ kín credential** trong RFC 6749. Một Client hợp lệ vẫn có thể là public và sử dụng OAuth an toàn khi thiết kế phù hợp.

Ngược lại, **confidential client không có nghĩa “đáng tin vô điều kiện”**. Nếu secret bị lộ hoặc backend bị chiếm quyền, các yêu cầu từ kẻ tấn công có thể trông giống Client hợp lệ tại token endpoint.

### 1.1. Hai lớp niềm tin cần tách biệt

1. **Niềm tin giữa AS và Client:** Ai yêu cầu token, Client có được dùng grant, redirect URI, resource và scope đã đăng ký không? Có thể xác thực Client hay chỉ nhận diện `client_id`?
2. **Niềm tin giữa RS và access token:** Token còn active không, dành cho RS nào, có scope gì, và request có đủ quyền trên dữ liệu cụ thể không?

Trong module **opaque access token**, lớp thứ hai thường được thiết lập bằng **token introspection**. Một Client không có khả năng giữ secret vẫn có thể nhận opaque access token theo grant được phép; **RS không được bỏ qua việc xác minh token chỉ vì Client đã đăng ký với AS**.

## 2. Client authentication không phải user authentication

Nhiều thiết kế OAuth thất bại vì nhầm ba việc khác nhau:

| Hoạt động | Câu hỏi trả lời | Bằng chứng thường dùng |
|---|---|---|
| **Client identification** | Ứng dụng khai mình là Client nào? | `client_id` đã đăng ký. |
| **Client authentication** | AS có chứng cứ rằng bên đang gọi token endpoint kiểm soát credential của Client không? | `client_secret_basic`, `private_key_jwt`, mTLS hoặc cơ chế khác đã được AS cho phép. |
| **User authentication** | Người dùng là ai và vừa xác thực theo yêu cầu hay chưa? | Phiên đăng nhập tại AS/IdP, cơ chế xác thực và giao thức nhận dạng người dùng. |
| **Token validation tại RS** | Access token có hợp lệ và đủ quyền cho request không? | Introspection hoặc cơ chế xác minh đáng tin, cộng chính sách API. |

Ví dụ, `client_id = shopping-spa` không thể chứng minh request đến từ một bản cài đặt SPA nguyên bản: mã nguồn Client chạy trên máy người dùng, ai cũng có thể biết `client_id`.

**Người dùng đăng nhập hợp lệ không biến SPA thành confidential client.** Tương tự, **Client đã xác thực bằng secret không chứng minh rằng một người dùng cụ thể vừa đăng nhập**. Trong client credentials grant thường không có người dùng cuối tương tác.

### 2.1. Secret có thể công khai thì không còn là secret đáng tin

Một sai lầm điển hình:

~~~javascript
// Không làm vậy trong SPA hoặc mobile app phân phối cho người dùng:
const CLIENT_ID = "shopping-spa";
const CLIENT_SECRET = "hard-coded-secret-in-public-bundle";
~~~

Ngay cả khi dùng minification, obfuscation, đóng gói mobile hoặc một biến môi trường được nhúng vào frontend bundle, secret cuối cùng vẫn có thể bị trích xuất. **Biến môi trường frontend được build vào JavaScript tải xuống trình duyệt không phải kho bí mật.**

Nếu AS chấp nhận secret bị phân phối rộng rãi để coi ứng dụng là confidential, một bên khác có thể sao chép credential đó và thực hiện yêu cầu dưới tên Client. Vì thế, thiết kế phải phân loại Client đúng và áp dụng phương thức xác thực phù hợp với môi trường thực.

## 3. Phân loại public và confidential client theo OAuth 2.0

Theo [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), phân loại Client dựa trên **khả năng bảo vệ thông tin xác thực** của ứng dụng. Một ứng dụng có thể có nhiều thành phần với ranh giới tin cậy khác nhau.

| Kiến trúc | Phân loại thường gặp | Cách xử lý hợp lý |
|---|---|---|
| **SPA trực tiếp dùng OAuth** | Public client. | Authorization Code + PKCE; không nhúng secret; kiểm soát browser security và token. |
| **Mobile app cài trên máy người dùng** | Public client. | Authorization Code + PKCE, trình duyệt hệ thống, redirect được kiểm soát, bảo vệ token theo khả năng OS. |
| **Desktop/CLI phát hành rộng rãi** | Thường public client. | PKCE hoặc grant phù hợp; không nhúng secret làm bằng chứng độc quyền. |
| **Web backend có session và kho secret riêng** | Có thể confidential client. | Client authentication tại AS, giữ access token server-side, bảo vệ session/cookie. |
| **Backend-for-Frontend (BFF)** | Thành phần backend có thể confidential; trình duyệt không giữ secret Client. | BFF xin/giữ token, browser tương tác bằng session được bảo vệ. |
| **Worker/service máy với máy** | Có thể confidential nếu bảo vệ được credential. | Client credentials grant, audience/scope hẹp, rotate credential và token ngắn hạn. |
| **Thiết bị/kiosk khó bảo vệ** | Cần đánh giá; nhiều trường hợp public. | Chọn grant theo thiết bị, hạn chế scope và thiết kế chống lộ token. |

**Không phân loại Client chỉ theo ngôn ngữ lập trình.** Một ứng dụng JavaScript trên backend có thể giữ secret; một ứng dụng Java/Kotlin mobile được phân phối cho người dùng thường không thể bảo vệ secret tĩnh như một backend.

### 3.1. Backend có đồng nghĩa an toàn tuyệt đối?

Không. Một backend confidential có thể bị lộ qua:

- Secret hardcode trong repository, CI/CD variables bị đọc trái phép.
- Log HTTP headers hoặc crash dump chứa credential.
- SSRF hoặc server-side compromise.
- Quyền truy cập không phân tách giữa service, tenant và môi trường.
- Mã nguồn ứng dụng bị xâm nhập dẫn đến gọi token endpoint trái phép.

Do đó, Client authentication là một lớp bảo vệ; cần thêm **quản lý credential, phân quyền tối thiểu, thời hạn, giám sát và khả năng thu hồi**.

## 4. PKCE bảo vệ public client như thế nào?

Một luồng khuyến nghị rộng rãi cho SPA/mobile là **Authorization Code Grant kết hợp PKCE**. [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) đưa vào cơ chế **Proof Key for Code Exchange** nhằm giảm nguy cơ kẻ tấn công chặn được authorization code rồi đổi thành access token.

PKCE dựa trên cặp:

- **`code_verifier`**: chuỗi ngẫu nhiên khó đoán, được Client tạo cho **từng giao dịch ủy quyền** và bảo vệ trong suốt giao dịch.
- **`code_challenge`**: giá trị dẫn xuất từ `code_verifier`, thường bằng SHA-256 và Base64URL, với **`code_challenge_method=S256`**.

AS lưu ràng buộc challenge với authorization code; khi đổi code lấy token, Client phải trình đúng verifier.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Public Client (SPA)
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo code_verifier và code_challenge S256
    C->>B: Điều hướng authorize với client_id, redirect_uri, state, challenge
    B->>AS: Yêu cầu ủy quyền
    AS->>U: Xác thực / xin consent khi cần
    U-->>AS: Hoàn tất theo chính sách
    AS-->>B: Redirect về URI đã đăng ký với authorization code + state
    B-->>C: Authorization response
    C->>C: Kiểm tra state và issuer theo luồng đã cấu hình
    C->>AS: POST /token với code + code_verifier
    AS->>AS: Kiểm tra code ràng buộc verifier, redirect và Client
    AS-->>C: Opaque access token, thời hạn, scope...
    C->>RS: Authorization: Bearer opaque token
    RS->>AS: Introspection với credential của RS
    AS-->>RS: active, scope, aud, exp...
    RS->>RS: Kiểm tra token + quyền nghiệp vụ
~~~

### 4.1. PKCE không thay Client authentication

**PKCE chứng minh rằng bên đổi authorization code đang giữ verifier gắn với giao dịch ban đầu**. Nó **không chứng minh** rằng bên đó là một bản cài đặt ứng dụng không bị can thiệp hoặc có thể giữ secret lâu dài.

Vì thế:

- Public client vẫn **không được coi là confidential** chỉ vì dùng PKCE.
- `client_id` vẫn là định danh công khai.
- PKCE không tự chống mọi dạng **XSS**, malware hoặc chiếm quyền chạy JavaScript trong browser.
- PKCE không bảo vệ **Bearer access token đã bị đánh cắp sau khi cấp**.
- Confidential client cũng có thể cần PKCE cho các luồng authorization code; client authentication và PKCE bảo vệ **hai điểm khác nhau**.

### 4.2. Sinh verifier và challenge bằng Web Crypto

Đoạn mã TypeScript dưới đây minh họa **PKCE S256** trong môi trường browser an toàn hỗ trợ Web Crypto:

~~~typescript
function base64url(bytes: Uint8Array): string {
  const binary = Array.from(bytes, b => String.fromCharCode(b)).join("");
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

async function createPkcePair() {
  const verifierBytes = new Uint8Array(32);
  crypto.getRandomValues(verifierBytes); // 256 bit từ CSPRNG

  const codeVerifier = base64url(verifierBytes); // khoảng 43 ký tự
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(codeVerifier)
  );

  const codeChallenge = base64url(new Uint8Array(digest));
  return { codeVerifier, codeChallenge, codeChallengeMethod: "S256" };
}
~~~

Đây là **mẫu tạo dữ liệu PKCE**, không phải một thư viện OAuth production. Client phải bảo vệ `codeVerifier` tương ứng từng giao dịch, gắn callback với `state`/issuer đúng và xóa verifier sau khi giao dịch kết thúc. **Không log code verifier, authorization code hoặc access token.**

Việc tạo ngẫu nhiên phải dùng **CSPRNG**, không dùng `Math.random()`. Sử dụng `S256` khi AS hỗ trợ; không tự downgrade sang phương thức yếu hơn hoặc bỏ PKCE để khắc phục lỗi cấu hình.

## 5. Redirect URI, state và các ranh giới của public client

Một Client public có thể được đăng ký hợp lệ nhưng **bản cài đặt không được AS xác thực bằng secret**. Vì vậy, luồng authorization code phải có các ràng buộc giúp ngăn chiếm đoạt code và nhầm giao dịch.

### 5.1. Redirect URI phải được đăng ký và kiểm tra chặt

Ví dụ Client `shopping-spa` được phép dùng:

~~~text
https://app.example.test/oauth/callback
~~~

Một request đưa `redirect_uri=https://attacker.example.test/capture` không được AS chấp nhận chỉ vì có cùng `client_id`. Với các luồng web, AS nên/được yêu cầu theo security BCP áp dụng quy tắc **so khớp redirect URI chính xác**, ngoại trừ các quy tắc đặc biệt đã được chuẩn hóa cho một số native-app loopback redirect.

Tránh:

- Wildcard redirect URI rộng như `https://*.example.test/callback`.
- Open redirect tại redirect endpoint.
- Redirect URI bị xây từ tham số `next` do Client/người dùng tùy ý đưa.
- Chấp nhận redirect tới domain có thể bị chiếm đoạt.
- Chuyển authorization code hoặc token sang trang bên thứ ba qua query/log.

**Đăng ký redirect URI không xác thực danh tính của từng bản cài đặt public client**. Nó là một biện pháp hạn chế nơi AS được phép gửi authorization response.

### 5.2. `state` bảo vệ liên kết giao dịch

Client nên sinh `state` ngẫu nhiên, ràng buộc với giao dịch OAuth đang diễn ra và kiểm tra đúng khi nhận callback. Mục đích là chống **CSRF/authorization-response injection** hoặc nhầm giao dịch, theo cơ chế ứng dụng/AS sử dụng.

Trong hệ thống dùng OpenID Connect, `nonce` có vai trò khác: liên kết **ID token** với một phiên xác thực OIDC khi profile yêu cầu. **Không nhầm `nonce` với `code_verifier`** và không coi ID token là access token cho API.

Để chống **authorization-server mix-up** khi một Client làm việc với nhiều issuer, cần ràng buộc authorization response với đúng AS; có thể dùng cơ chế nhận diện issuer theo [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) hoặc các cơ chế tương đương được hỗ trợ. Không gửi code hoặc verifier sang token endpoint của AS khác do callback bị giả mạo.

### 5.3. Native app cần chú ý hệ điều hành

Theo [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252):

- Dùng **trình duyệt hệ thống/external user agent** cho bước ủy quyền thay vì tự nhúng màn hình đăng nhập để thu thập mật khẩu người dùng.
- Dùng PKCE cho luồng authorization code.
- Chọn redirect phù hợp với nền tảng, cân nhắc **claimed HTTPS redirect/app links** hoặc loopback interface trên desktop; custom URI scheme có nguy cơ bị ứng dụng khác đăng ký hoặc tranh chấp.
- Không dùng secret cố định nhúng trong binary mobile như bằng chứng confidential client.
- Bảo vệ token bằng cơ chế lưu trữ của OS khi phù hợp, nhưng vẫn phải đánh giá rủi ro thiết bị root/jailbreak, malware và backup.

**Secure storage không biến một ứng dụng mobile thành confidential client.** Nó giảm rủi ro lộ token trên thiết bị ở một số tình huống, không bảo đảm không thể trích xuất trong mọi mô hình tấn công.

## 6. AS nên xử lý Client không thể xác thực bằng secret thế nào?

Một public client hợp lệ có thể đăng ký với:

~~~text
client_id: shopping-spa
client_type: public
allowed_grants: authorization_code
pkce_required: true
redirect_uris:
  - https://app.example.test/oauth/callback
allowed_resources:
  - https://api.example.test/orders
allowed_scopes:
  - orders:read
token_endpoint_authentication: none
~~~

Đây là **cấu hình minh họa**, không phải định dạng file bắt buộc của AS. Điểm chính là **AS đã nhận diện Client qua client_id và kiểm soát các thuộc tính đã đăng ký**, chứ không đòi một secret không thể bảo vệ.

### Các lớp kiểm tra khi cấp token

| Lớp | AS kiểm tra | Nguy cơ nếu bỏ qua |
|---|---|---|
| **Client registration** | `client_id` được nhận diện, đang được phép hoạt động, redirect/grant hợp lệ. | Client tùy ý hoặc grant không được phép có thể xin token. |
| **Authorization request** | Redirect URI đúng đăng ký, response type, resource, scope, liên kết giao dịch. | Authorization code có thể bị chuyển hướng hoặc gắn nhầm Client. |
| **User authentication/consent** | Đúng chủ thể và chính sách ủy quyền khi grant có người dùng. | Cấp quyền ngoài ý định người dùng hoặc tổ chức. |
| **PKCE** | `code_verifier` phù hợp với challenge của code. | Code bị chặn có thể bị đổi lấy token bởi bên khác. |
| **Code binding** | Code chưa dùng, còn hạn, gắn đúng Client/redirect và AS. | Reuse code, chuyển code sang Client khác. |
| **Scope/resource** | Quyền yêu cầu không vượt chính sách của Client/chủ thể, audience hợp lệ. | Cấp token quá rộng hoặc dành cho API sai. |
| **Token policy** | Thời hạn, loại token, rotation, sender constraint nếu có. | Token bị lộ có thể bị sử dụng lâu, khó thu hồi. |

**Client bị coi là public không có nghĩa AS mặc định từ chối mọi yêu cầu của nó.** AS vẫn có thể cấp token theo grant dành cho public client, nhưng phải dựa vào các bằng chứng và giới hạn thích hợp.

### Tại sao public client không nên dùng client credentials?

**Client Credentials Grant** trong RFC 6749 được thiết kế cho **confidential client** có khả năng xác thực với AS. Một SPA hoặc mobile app không thể bảo vệ secret tĩnh **không nên trực tiếp dùng client_credentials kèm secret nhúng** để xin quyền workload.

Nếu ứng dụng frontend cần thực hiện công việc backend không gắn với người dùng, nên để **backend được kiểm soát** thực hiện client credentials, rồi cung cấp giao diện phù hợp cho frontend theo chính sách riêng. Đừng trao Client credential dài hạn cho browser chỉ để tránh xây dựng backend.

## 7. Opaque access token có giúp Client trở nên đáng tin không?

**Không.** “Opaque” mô tả cách biểu diễn/khả năng quan sát nội dung token, **không phải chứng nhận Client an toàn**.

AS có thể cấp opaque access token như:

~~~text
opq_2kP8sM4vN9xQ7rT6
~~~

Resource Server không tự suy ra `sub`, `scope`, `aud` hoặc `exp` từ chuỗi này. RS thường xác minh qua introspection.

~~~mermaid
flowchart LR
    C["Public Client hoặc confidential Client"] -->|"Authorization: Bearer opaque token"| RS["Resource Server"]
    RS -->|"Token introspection + xác thực RS"| AS["Authorization Server"]
    AS -->|"active, scope, aud, exp..."| RS
    RS -->|"Kiểm tra tài nguyên và quyền"| API["API endpoint"]
~~~

Với public client, **AS có thể cấp token hợp lệ** sau Authorization Code + PKCE; RS vẫn phải kiểm tra token như với mọi request khác.

### 7.1. `client_id` trong introspection không chứng minh bên gửi hiện tại

Ví dụ AS trả:

~~~json
{
  "active": true,
  "client_id": "shopping-spa",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Thông tin `client_id` thường cho biết **Client được AS ghi nhận khi token được cấp**, không chứng minh **request HTTP hiện tại xuất phát từ đúng bản cài đặt đó**.

Với **Bearer token**, ai lấy được token hợp lệ có thể thử trình token trong phạm vi được cấp, dù không phải Client ban đầu. **Introspection `active: true` không tự phát hiện người đang giữ token là kẻ tấn công.**

### 7.2. Kiểm tra scope và audience vẫn bắt buộc

| Token/context | Kiểm tra RS | Kết luận |
|---|---|---|
| `active: true`, `aud=["orders-api"]`, `scope="orders:read"`. | Đúng audience/scope, kiểm tra quyền đơn hàng cụ thể. | Có thể cho phép nếu mọi policy đạt. |
| `active: true`, `aud=["payments-api"]`, `scope="orders:read"`. | Sai audience orders-api. | Từ chối dù scope nhìn đúng. |
| `active: true`, `aud=["orders-api"]`, `scope="orders:read"`, API cần `orders:cancel`. | Thiếu scope endpoint. | Thường **403 insufficient_scope**. |
| `active: false`. | Token inactive theo AS. | Thường **401 invalid_token**. |
| AS timeout, không có cache tin cậy còn hạn. | Chưa có bằng chứng token hợp lệ. | Không cấp quyền, có thể **503**. |

**Scope Client đã yêu cầu không phải scope AS thực cấp.** RS chỉ tin metadata từ nguồn xác minh đáng tin hoặc profile token đã được xác thực, không từ header `X-Scope` do Client tự đưa.

## 8. Introspection là cơ chế giữa bên có thẩm quyền, không phải API công khai cho SPA

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), introspection endpoint phải được **bảo vệ bằng xác thực và/hoặc ủy quyền** phù hợp. AS có thể giới hạn thông tin trả về theo Resource Server hoặc caller cụ thể.

Ví dụ RS gọi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_2kP8sM4vN9xQ7rT6&token_type_hint=access_token
~~~

- `token` là tham số bắt buộc, giá trị thực phải được **form URL-encode**.
- `token_type_hint` là gợi ý tùy chọn.
- `Authorization: Basic` chỉ minh họa cách RS xác thực với AS; AS có thể hỗ trợ phương thức khác.
- AS/RS phải bảo vệ đường truyền bằng **TLS**, RS chỉ dùng AS URL từ cấu hình tin cậy.
- Credential introspection phải nằm ở môi trường được kiểm soát, **không đưa vào SPA/mobile**.

**Không cấp credential introspection của RS cho public client chỉ để frontend tự kiểm tra `active` hoặc đọc scope/audience.** Điều đó tạo nguy cơ lộ credential và thông tin token của hệ thống.

### 8.1. Điều gì nếu public client gọi introspection trực tiếp?

Một AS có thể có mô hình introspection cho caller được ủy quyền riêng, nhưng **không mặc định** mọi Client công khai có quyền hỏi trạng thái của bất kỳ token nào. Nếu không có cơ chế xác thực/ủy quyền phù hợp, AS phải từ chối hoặc không tiết lộ thông tin nhạy cảm.

Đối với luồng thông thường:

1. Client nhận token từ AS.
2. Client trình token tới RS.
3. RS dùng kênh xác minh của mình để kiểm tra token.
4. RS quyết định quyền theo endpoint và tài nguyên.
5. Client xử lý phản hồi 401/403/503 từ RS, không cần đọc toàn bộ metadata introspection của token.

### 8.2. Trạng thái token active và quyền của request là hai việc

Introspection có thể trả:

~~~json
{"active": false}
~~~

đối với token không tồn tại, hết hạn, bị thu hồi hoặc không được tiết lộ cho caller. **HTTP 200 của introspection không đồng nghĩa token active**.

Nếu trả `active: true`, RS còn cần:

- **Audience** đúng Resource Server được bảo vệ.
- **Scope** đúng endpoint và được so khớp chính xác từng scope-token.
- **Thời hạn** `exp`, `nbf` nếu có và mọi ràng buộc token khác.
- **Phân quyền đối tượng** theo chủ thể, Client, tenant và dữ liệu thực.
- **Bằng chứng ràng buộc bên gửi** nếu token không phải bearer thuần túy.

Opaque token không bảo đảm quyền được cập nhật tức thời: introspection cache và AS replication có thể tạo độ trễ sau thu hồi hoặc thay đổi scope.

## 9. Bearer token bị lộ: điều PKCE không giải quyết

Client có thể sử dụng PKCE đúng nhưng **Bearer access token vẫn có thể bị đánh cắp sau khi được cấp**.

Ví dụ tình huống:

~~~text
1. shopping-spa hoàn tất Authorization Code + PKCE.
2. AS phát opaque Bearer token, scope=orders:read, aud=orders-api.
3. Một đoạn JavaScript độc hại do XSS đọc token từ bộ nhớ ứng dụng.
4. Attacker gửi token tới orders-api từ môi trường khác.
5. Nếu token chưa hết hạn/thu hồi và RS không có sender constraint,
   RS có thể chấp nhận token trong phạm vi đã cấp.
~~~

**PKCE giảm rủi ro authorization code bị chặn và đổi trái phép. Nó không tự ngăn replay của Bearer access token đã bị lộ.**

### 9.1. Các nguồn lộ token thường gặp

| Nguồn | Rủi ro | Phòng vệ |
|---|---|---|
| **XSS trong SPA** | Script độc hại đọc token, gửi request thay người dùng. | Chống XSS, output encoding, CSP, review dependencies, giảm token browser exposure. |
| **localStorage/sessionStorage** | Script chạy cùng origin có thể truy cập token; tồn tại ngoài vòng đời trang tùy nơi lưu. | Cân nhắc giữ access token trong memory hoặc kiến trúc BFF; đánh giá threat model. |
| **URL query/fragment và redirect** | Token có thể rò qua history, log, liên kết, script hoặc công cụ quan sát. | Dùng authorization code flow; gửi access token tới RS qua Authorization header. |
| **Log/debug/analytics** | Token lộ cho người hoặc hệ thống có quyền đọc log. | Redact Authorization header và token response; không ghi secret trong trace. |
| **Mobile malware / thiết bị bị chiếm quyền** | Ứng dụng hoặc OS bị can thiệp; token bị trích xuất. | OS secure storage, giới hạn quyền, phát hiện rủi ro theo chính sách, token TTL ngắn. |
| **Proxy/gateway cấu hình sai** | Token bị chuyển tiếp tới đích không tin hoặc bị ghi log. | TLS, định tuyến tin cậy, giới hạn đích nhận token. |
| **Refresh token bị đánh cắp** | Kẻ tấn công có thể tiếp tục xin access token mới nếu AS không phát hiện. | Rotation, reuse detection, ràng buộc bên gửi hoặc chính sách phiên. |

**Bộ nhớ browser cũng không tuyệt đối an toàn trước XSS.** Dùng memory thay localStorage có thể giảm thời gian tồn tại và một số loại rò rỉ, nhưng một script độc hại đang chạy cùng origin vẫn có thể truy cập/điều khiển các thao tác của ứng dụng.

### 9.2. CORS không phải xác thực OAuth

**CORS** là cơ chế trình duyệt kiểm soát quyền đọc response giữa các origin. Nó **không xác thực Client với AS**, không chứng minh token do ứng dụng chính chủ gửi và không ngăn đối thủ gọi API từ cURL/server riêng.

Không thiết kế bảo vệ Resource Server chỉ dựa trên:

~~~text
Origin: https://app.example.test
Referer: https://app.example.test/
User-Agent: ShoppingApp/1.0
~~~

Các header và thuộc tính này không thay thế **token validation, audience, scope và quyền dữ liệu**. CORS cấu hình đúng vẫn cần thiết cho ứng dụng web, nhưng là **một lớp bảo vệ khác**.

## 10. Backend-for-Frontend: chuyển bí mật khỏi trình duyệt

Đối với ứng dụng web có yêu cầu bảo mật cao, mô hình **Backend-for-Frontend (BFF)** giúp giảm số lượng OAuth credential/token nhạy cảm mà JavaScript phải trực tiếp xử lý.

~~~mermaid
flowchart LR
    Browser["Browser / UI"] -->|"Session cookie được bảo vệ"| BFF["Backend-for-Frontend"]
    BFF -->|"Authorization Code, Client authentication"| AS["Authorization Server"]
    AS -->|"Opaque access token"| BFF
    BFF -->|"Bearer token qua TLS"| RS["Resource Server"]
    RS -->|"Introspection tin cậy"| AS
~~~

Trong mô hình thường gặp:

1. Browser bắt đầu đăng nhập thông qua BFF.
2. BFF là Client phía server, có thể dùng confidential client authentication nếu hạ tầng bảo vệ credential.
3. BFF nhận và **giữ access token server-side**, gắn với session ứng dụng.
4. Browser gửi **session cookie** đến BFF; BFF gọi RS bằng access token thích hợp.
5. RS vẫn kiểm tra active/audience/scope/quyền, dù request đến từ BFF.

### 10.1. Cookie không tự an toàn

BFF cần bảo vệ session bằng:

- Cookie có `Secure`, `HttpOnly`, `SameSite` phù hợp.
- Bảo vệ **CSRF** cho những hành động thay đổi trạng thái; `SameSite` không phải biện pháp duy nhất trong mọi mô hình.
- Session ID ngẫu nhiên, rotation sau login và hết hạn phiên.
- Phân quyền server-side, chống session fixation và session hijacking.
- Chống XSS: dù HttpOnly che cookie khỏi script, XSS có thể vẫn thực hiện hành động dưới session đang hoạt động.
- Ràng buộc quyền người dùng, tenant và API đích, không forward token tùy tiện.

**BFF không tự biến mọi request thành an toàn**, nhưng giúp đặt Client credential và access token tại môi trường server có thể kiểm soát tốt hơn so với một SPA trực tiếp giữ token.

## 11. Refresh token cho public client: giải pháp và rủi ro

Một access token ngắn hạn giúp giảm thời gian phát lại nếu bị lộ, nhưng Client cần cơ chế lấy access token mới mà không yêu cầu người dùng đăng nhập quá thường xuyên.

Với public client, **refresh token là tài sản đặc biệt nhạy cảm** vì có thể dùng để xin nhiều access token mới. Các phương án và yêu cầu theo [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) bao gồm các cơ chế bảo vệ khỏi phát lại, ví dụ:

- **Refresh token rotation:** AS cấp refresh token mới khi sử dụng và làm token trước không còn được dùng; phát hiện việc tái sử dụng bất thường theo chính sách.
- **Sender-constrained refresh token:** ràng buộc refresh token với một khóa/bằng chứng bên gửi khi được hỗ trợ.
- **Thời hạn và ngừng cấp:** giới hạn vòng đời, không cấp refresh token rộng quyền hoặc vô hạn cho Client rủi ro cao.
- **Thu hồi phiên/grant:** có cơ chế xử lý khi thiết bị mất, người dùng đăng xuất hoặc phát hiện xâm nhập.

Ví dụ vòng quay:

~~~text
Client có RT1
    |
    +-- dùng RT1 hợp lệ --> AS cấp AT2 + RT2
    |                       RT1 không còn hợp lệ
    |
    +-- RT1 bị tái sử dụng sau đó --> dấu hiệu replay
                                   AS áp dụng policy phát hiện/sự cố
~~~

Không nên giả định mọi AS dùng cùng một thuật toán rotation hoặc luôn trả refresh token cho SPA/mobile. Chính sách cấp refresh token phụ thuộc AS, loại Client, grant, mức rủi ro và profile bảo mật.

**Không nhầm access token rotation với refresh token rotation.** Một access token mới không tự chứng minh access token cũ đã bị thu hồi; AS phải có chính sách trạng thái rõ ràng.

### 11.1. Token response không phải bằng chứng bảo mật lâu dài

Client có thể biết `expires_in=600` khi được cấp token. Nhưng AS vẫn có thể **thu hồi token trước 600 giây**, hoặc RS có thể từ chối vì sai audience, scope hoặc quyền nghiệp vụ.

Với opaque token, RS dùng kết quả introspection mới (hoặc cache còn hạn theo policy) để quyết định hiện tại. **Client chỉ lưu token còn hạn theo thời gian local không tự bảo đảm token active tại RS**.

## 12. Sender-constrained token: giảm phát lại Bearer credential

Nếu mô hình rủi ro yêu cầu mạnh hơn “ai giữ token thì được dùng”, có thể cân nhắc **sender-constrained access token**.

| Cơ chế | Ý tưởng | Lưu ý triển khai |
|---|---|---|
| **Bearer token thông thường** | Client gửi `Authorization: Bearer <token>`. | Bên đánh cắp giá trị token có thể thử replay trong phạm vi token. |
| **mTLS certificate-bound access token** theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) | Token ràng buộc với chứng chỉ Client, RS kiểm tra bằng chứng mTLS phù hợp. | Phù hợp nhiều mô hình backend/service-to-service, đòi hạ tầng chứng chỉ và kết nối đúng chuẩn. |
| **DPoP** theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) | Client tạo proof ký bằng khóa riêng; token được ràng buộc với khóa, RS xác minh proof cùng token và ngữ cảnh HTTP. | Có thể phù hợp public client khi hỗ trợ; phải bảo vệ khóa, chống replay, kiểm tra `htu`, `htm`, `jti`/thời gian và ràng buộc `cnf` đúng profile. |

**DPoP không đơn giản là gắn thêm một header tùy ý vào Bearer token.** Nó có quy tắc token type, proof và xác minh riêng theo RFC 9449; RS phải triển khai đúng và không bỏ qua bằng chứng khi token yêu cầu ràng buộc.

Sender-constrained token **giảm khả năng sử dụng token bị lộ mà không có khóa phù hợp**, nhưng không thể loại trừ mọi rủi ro khi môi trường Client bị chiếm quyền. Nếu malware/XSS có khả năng sử dụng khóa trong ứng dụng để ký proof hoặc gọi API, vẫn cần các biện pháp phòng vệ khác.

## 13. Client bị giả mạo, Client bị chiếm quyền và phạm vi tổn thất

Hãy phân tích ba tình huống khác nhau.

### Tình huống A — Người lạ biết client_id của public client

Kẻ tấn công nhìn mã JavaScript và biết `client_id=shopping-spa`. Điều đó **không tự đủ** để lấy access token của một người dùng khác nếu AS kiểm soát redirect, grant, phiên người dùng, authorization code và PKCE đúng cách.

Tuy nhiên, **AS không thể dựa vào client_id để phân biệt kẻ tấn công với bản ứng dụng gốc**. Cần ràng buộc luồng ủy quyền với giao dịch, người dùng và endpoint hợp lệ, đồng thời áp dụng hạn mức/kiểm soát lạm dụng.

### Tình huống B — Public client bị XSS

Attacker điều khiển JavaScript đang chạy trên đúng origin của SPA. Ngay cả khi có PKCE, attacker có thể:

- Đọc hoặc sử dụng access token đang được ứng dụng giữ.
- Thực hiện request thay người dùng qua phiên hoặc BFF trong phạm vi lỗ hổng.
- Đánh cắp authorization code/verifier nếu tham gia đúng thời điểm.
- Điều khiển UI để người dùng thực hiện hành động không mong muốn.

Giảm rủi ro bằng chống XSS, CSP, dependency hygiene, giới hạn scope và token TTL, BFF, sender constraint và giám sát; **không chỉ “bật PKCE là đủ”**.

### Tình huống C — Confidential client bị lộ secret

Nếu `billing-worker` bị lộ secret hoặc private key dùng client authentication, kẻ tấn công có thể xin access token mới theo quyền workload cho đến khi AS vô hiệu hóa credential hoặc áp dụng bảo vệ khác.

Ứng phó sự cố phải xét cả **hai loại quyền đang tồn tại**:

1. **Khả năng xin token mới** bằng credential bị lộ: rotate/revoke credential và cập nhật Client.
2. **Access token đã phát hành** trước khi credential bị vô hiệu: thu hồi hoặc chờ hết hạn theo chính sách và giới hạn cache RS.

**Đổi client secret không tự làm tất cả access token cũ inactive.** Nếu RS cache introspection active, ngay cả token được AS thu hồi có thể còn được chấp nhận trong cửa sổ TTL đã phê duyệt.

## 14. AS và RS xử lý lỗi khác nhau thế nào?

Một public client hợp lệ bị AS từ chối tại token endpoint **khác** với việc RS từ chối một access token.

### 14.1. Lỗi tại Authorization Server

| Tình huống | Lỗi OAuth thường gặp | Ý nghĩa |
|---|---|---|
| Client không được nhận diện hoặc xác thực Client thất bại khi cần xác thực | `invalid_client` | AS không xác minh được Client theo phương thức yêu cầu. |
| Client đã đăng ký nhưng không được dùng grant | `unauthorized_client` | Grant không được phê duyệt cho Client đó. |
| Grant type không được AS hỗ trợ | `unsupported_grant_type` | Phải sử dụng grant được cấu hình phù hợp. |
| Authorization code sai, hết hạn, bị dùng lại hoặc PKCE verifier không khớp | Thường `invalid_grant` | Không đổi code thành access token. |
| Scope yêu cầu không hợp lệ/không được cấp | `invalid_scope` | Sửa yêu cầu hoặc xin quyền qua quy trình. |
| Resource indicator không được chấp nhận khi dùng RFC 8707 | `invalid_target` | Resource không hợp lệ hoặc vượt chính sách AS. |

Ví dụ public client đổi code nhưng đưa verifier không đúng:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

Không thông báo trong response các chi tiết nhạy cảm về code, token, secret hoặc trạng thái người dùng để giúp attacker dò giá trị hợp lệ.

**Không bắt public client “sửa” lỗi `invalid_grant` bằng cách nhúng client secret.** Cần khắc phục luồng authorization code, redirect, PKCE hoặc cấu hình Client.

### 14.2. Lỗi tại Resource Server

| Điều kiện | Phản hồi RS thường phù hợp | Client nên hiểu |
|---|---|---|
| Không gửi Bearer access token | **401** với Bearer challenge phù hợp. | Cần trình token được cấp qua grant hợp lệ. |
| Opaque token không active, hết hạn hoặc không được chấp nhận ở RS này | **401 invalid_token** khi phù hợp. | Không tiếp tục dùng token đó; xin token mới nếu được phép. |
| Token active, đúng audience nhưng thiếu scope endpoint | **403 insufficient_scope**. | Không tự nâng quyền bằng refresh với cùng scope. |
| Token active và đủ scope nhưng thiếu quyền dữ liệu | **403/404** theo chính sách. | Không được thao tác đối tượng này. |
| Introspection timeout, 5xx, schema sai hoặc credential RS lỗi | Thường có thể **503** hoặc lỗi phụ thuộc phù hợp. | Không suy ra token bị thu hồi; retry có giới hạn/backoff nếu an toàn. |

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Ví dụ introspection có thẩm quyền trả `active: false`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**HTTP 401 của introspection endpoint** vì RS xác thực sai với AS **không chứng minh access token Client vừa trình bị thu hồi**. RS cần phân loại đây là lỗi xác minh/phụ thuộc, không tự đổi thành `active: false`.

## 15. Cache, scope, audience và thu hồi khi Client rủi ro cao

RS có thể cache kết quả introspection để giảm độ trễ, nhưng với Client có nguy cơ bị chiếm quyền, cần đánh giá **thời gian còn có thể sử dụng token sau sự cố**.

Ví dụ:

| Thời điểm | AS | RS |
|---|---|---|
| 10:00:00 | Token active, `aud=orders-api`, `scope=orders:read`. | Introspect, cache kết quả 30 giây. |
| 10:00:05 | Phát hiện Client bị xâm nhập, AS thu hồi token. | RS chưa nhận biết vì cache còn hạn. |
| 10:00:10 | AS đã coi token inactive. | RS có thể vẫn chấp nhận request có Bearer token cũ nếu các kiểm tra khác đạt. |
| 10:00:30 | AS tiếp tục trả inactive. | Cache RS hết hạn, introspect lại và từ chối. |

Độ trễ nhận biết thu hồi có thể gần **25 giây** trong ví dụ này, chưa tính đồng bộ AS nhiều replica. **Opaque token không mặc nhiên thu hồi tức thời** trên tất cả RS.

### 15.1. Giới hạn TTL và ngữ cảnh cache

Nếu AS trả `exp` tin cậy:

~~~text
remainingLifetime = max(0, exp - nowSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

- Không dùng cache `active: true` qua thời hạn token.
- Nếu AS không trả `exp`, áp dụng TTL hữu hạn theo hợp đồng; không cache vô hạn.
- Cache phải phân tách theo **AS/issuer, Resource Server, tenant và ngữ cảnh caller introspection** khi có thể ảnh hưởng metadata.
- Khi scope/quyền thay đổi, metadata cũ có thể còn được dùng trong TTL; xác định SLO thu hồi và có cơ chế invalidate nếu cần.
- Không tái sử dụng quyết định `allow=true` theo policy cũ khi route/chính sách của RS thay đổi.
- Không lưu Bearer token thô ở log/metric hoặc cache key bị lộ.

Nếu **AS không khả dụng** và cache còn hạn theo policy, RS có thể tiếp tục đánh giá trên dữ liệu đó. Nếu cache hết hạn hoặc không có dữ liệu tin cậy, mặc định **fail closed**. Dùng cache quá hạn là quyết định rủi ro ngoại lệ, không phải cách bảo đảm an toàn cho các endpoint nhạy cảm.

### 15.2. Scope và audience hẹp giúp giới hạn tổn thất

Nếu token bị đánh cắp:

- Token chỉ có `orders:read` không đủ cho `orders:cancel` hoặc `payments:refund`.
- Token audience `orders-api` không được chấp nhận tại `payments-api`.
- Token ngắn hạn giảm thời gian sử dụng tự nhiên trước khi cần cấp mới.
- RS vẫn cần kiểm tra đối tượng, tenant và quyền người dùng; scope đúng không cho phép đọc mọi đơn hàng.
- Sender constraint có thể giảm nguy cơ replay nếu kẻ tấn công không có khóa phù hợp.

Đây là cách **least privilege** giúp giới hạn thiệt hại ngay cả khi không thể bảo vệ Client tuyệt đối.

## 16. Kiến trúc an toàn cho các tình huống thực tế

### 16.1. SPA hiển thị đơn hàng của người dùng

**Phương án trực tiếp:** SPA là public client, dùng Authorization Code + PKCE. Token được cấp cho orders-api với `orders:read`, thời hạn phù hợp, có thể không cấp refresh token tùy chính sách. RS introspect opaque token và kiểm tra quyền đơn hàng.

**Phương án BFF:** SPA chỉ dùng session cookie với BFF, còn BFF là confidential client và giữ access token server-side. Phù hợp khi yêu cầu hạn chế token ở browser và có khả năng vận hành backend.

**Không làm:** nhúng client secret vào JavaScript; dùng client credentials thay người dùng; tin `client_id`/Origin như chứng cứ truy cập API.

### 16.2. Native mobile app

Đăng ký public client; dùng external browser + PKCE, redirect theo OS/app-link thích hợp, lưu token cẩn trọng, bảo vệ chống lộ qua deep link và log. Không nhúng shared secret rồi gọi Client đó là confidential.

Nếu thiết bị mất, AS/ứng dụng cần cơ chế thu hồi token/phiên; RS phải có chính sách TTL cache tương thích với yêu cầu thu hồi.

### 16.3. Backend worker đồng bộ tồn kho

Đây có thể là confidential client: dùng client credentials grant với credential bảo vệ trong kho bí mật, xin scope `inventory:read`, audience `inventory-api`. AS xác thực Client và cấp opaque token. RS vẫn introspect, kiểm tra scope/audience và tenant.

Khi credential bị lộ, vô hiệu hóa khả năng cấp mới **và** xử lý access token đang còn hoạt động.

### 16.4. API A gọi API B

Nếu shopping-web có token audience `orders-api`, orders-api không được forward token đó tùy tiện sang `payments-api`. Cân nhắc:

- Xin token riêng cho payments-api bằng client credentials nếu hành động thuộc quyền workload.
- Dùng **OAuth 2.0 Token Exchange** theo [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693) nếu cần chuyển tiếp ngữ cảnh chủ thể qua AS được phép.
- Không tạo một token chung audience mọi API chỉ vì đơn giản ở tầng tích hợp.

## 17. Ma trận kiểm thử cho Client không tin cậy

| Kiểm thử | Kỳ vọng an toàn |
|---|---|
| SPA có `client_id` hợp lệ nhưng gửi secret hardcode trong bundle. | Không coi secret công khai là bằng chứng confidential client. |
| Public client dùng authorization code + PKCE S256 đúng. | AS kiểm tra code, verifier, redirect, grant, quyền người dùng và resource. |
| Authorization code bị chặn, attacker không có verifier. | Không đổi được code thành token bằng verifier sai. |
| Client gửi lại authorization code đã sử dụng. | AS từ chối; không cấp token lần hai. |
| Redirect URI khác địa chỉ đã đăng ký. | AS từ chối theo quy tắc redirect. |
| Callback chứa `state` không khớp giao dịch. | Client từ chối callback; không chấp nhận code. |
| Client làm việc nhiều AS nhưng callback trỏ nhầm issuer. | Từ chối theo cơ chế chống mix-up; không gửi code/verifier sang AS khác. |
| SPA gửi `grant_type=client_credentials` như public client. | AS không cho dùng grant không được phê duyệt; không dựa vào secret nhúng. |
| Attacker biết `client_id` và tên scope. | Không đủ tự lấy token của người dùng khác hoặc mở rộng quyền. |
| Client xin `orders:read orders:cancel` nhưng chỉ được cấp `orders:read`. | Token thực cấp không có quyền cancel; RS từ chối endpoint cancel. |
| Opaque token đã bị thu hồi, AS trả `active:false`. | RS từ chối, thường 401 invalid_token. |
| Token active, scope đúng nhưng audience payments-api gửi đến orders-api. | RS từ chối do sai audience. |
| Token active, đúng audience nhưng thiếu scope. | RS trả 403 insufficient_scope khi thích hợp. |
| Token active, đủ scope nhưng sai tenant/chủ sở hữu. | RS từ chối theo phân quyền nghiệp vụ. |
| RS introspection trả HTTP 401 vì credential RS lỗi. | Không kết luận token inactive; không cấp quyền, báo lỗi phụ thuộc. |
| AS timeout và cache đã hết hạn. | Fail closed; không bypass validation, có thể trả 503. |
| AS thu hồi token sau khi RS cache active. | Rủi ro nhận biết trễ không vượt TTL/SLO đã phê duyệt. |
| XSS đọc được token của SPA. | Threat model nhận diện replay Bearer; kiểm tra chống XSS, token exposure, BFF/sender constraint. |
| Frontend gọi introspection với credential RS trong bundle. | Không được triển khai; credential introspection không rời backend tin cậy. |
| Một bên đặt `X-Client-Id`/ `X-Scope` trong request. | RS không coi header tự khai là bằng chứng xác thực/quyền. |
| Gateway đã xác minh token rồi chuyển metadata nội bộ. | RS chỉ tin ngữ cảnh từ gateway xác thực, loại bỏ header Client giả mạo. |
| DPoP-bound token không có proof hợp lệ. | RS từ chối dù introspection `active:true`. |
| CORS cho phép origin mong đợi nhưng token không hợp lệ. | RS vẫn từ chối; CORS không thay thế OAuth validation. |

### Checklist vận hành

1. **Đăng ký đúng Client type:** public vs confidential, grant và redirect/resource được phép.
2. **PKCE S256 và chống nhầm luồng:** code, state, redirect, issuer theo kiến trúc.
3. **Credential/secret:** không nhúng frontend; lưu server-side, rotate và revoke khi lộ.
4. **Scope/audience:** cấp tối thiểu, tránh token hợp lệ ở API không liên quan.
5. **Token lifecycle:** lifetime, refresh rotation/sender constraint khi phù hợp, thu hồi và cache TTL.
6. **RS validation:** active, audience, scope, exp/nbf, tenant/object và sender binding nếu có.
7. **Browser/mobile:** chống XSS, CSRF, token leakage, deep link và dependency compromise.
8. **Introspection:** chỉ caller được ủy quyền, TLS, timeout, retry giới hạn, fail closed.
9. **Telemetry:** theo dõi token issuance failure, PKCE mismatch, invalid_grant, 401/403/503, latency introspection và revocation lag **không log token thô**.
10. **Incident response:** phân biệt lộ Client credential với lộ access/refresh token; thu hồi đúng phạm vi và kiểm chứng RS đã cập nhật.

## 18. Những hiểu nhầm phổ biến

| Hiểu nhầm | Hiểu đúng |
|---|---|
| “Public client là Client chưa được đăng ký hoặc luôn độc hại.” | Public client có thể hợp lệ, chỉ **không thể bảo vệ secret như confidential client**. |
| “Có client_id là đã client-authenticated.” | `client_id` là định danh, không phải bằng chứng kiểm soát credential. |
| “Secret nằm trong mobile binary là an toàn vì đã obfuscate.” | Secret tĩnh phân phối rộng có thể bị trích xuất. |
| “PKCE là mật khẩu Client.” | PKCE ràng buộc authorization code với verifier, không chứng minh danh tính bản cài đặt. |
| “PKCE ngăn mọi token bị đánh cắp.” | PKCE không ngăn replay của Bearer token sau khi token bị lộ. |
| “Opaque token giúp public client tự trở thành confidential.” | Opaque chỉ nói về biểu diễn token/metadata, không thay đổi khả năng bảo vệ Client. |
| “Client có thể tự introspect token bằng credential của RS.” | Introspection cần caller được AS ủy quyền; không đưa credential RS ra frontend. |
| “Token có client_id=shopping-spa thì request chắc từ SPA gốc.” | Bearer token có thể bị người khác cầm và replay. |
| “CORS kiểm tra nguồn Client là đủ bảo vệ API.” | CORS không thay thế xác minh token và quyền. |
| “Confidential client không bao giờ bị xâm phạm.” | Backend credential vẫn có thể lộ, cần rotation và incident response. |
| “Dùng refresh token sẽ khiến token không thể bị đánh cắp.” | Refresh token cũng là credential nhạy cảm; cần rotation/binding/lifetime. |
| “Thay client secret thì mọi access token cũ tự hết hiệu lực.” | Cần cơ chế thu hồi access token/phiên riêng theo chính sách. |
| “Nếu AS timeout thì cho Client qua để giữ uptime.” | Không có kết quả xác minh tin cậy thì mặc định fail closed. |
| “Có scope đúng thì đủ cho mọi đơn hàng.” | Vẫn phải kiểm tra audience, chủ thể, tenant và quyền đối tượng. |

## 19. Câu hỏi tự kiểm tra

1. **Public client** và **confidential client** khác nhau ở khả năng nào? Public client có nhất thiết là malicious client không?
2. Vì sao `client_id` không đủ làm bằng chứng Client authentication?
3. Tại sao secret nhúng trong SPA, mobile hoặc binary desktop không thể coi là secret bền vững?
4. PKCE bảo vệ **authorization code** như thế nào? Nó **không** bảo vệ loại rủi ro nào liên quan đến Bearer token?
5. Public client nên dùng grant nào khi cần quyền của người dùng trong trình duyệt, và phải kiểm tra điều gì tại redirect callback?
6. `state`, `code_verifier` và `nonce` khác chức năng ra sao?
7. Khi một Client hỗ trợ nhiều AS, vì sao phải chống mix-up và ràng buộc callback với issuer?
8. Vì sao một SPA không nên sử dụng client credentials với secret hardcode?
9. Trong kiến trúc BFF, bí mật OAuth và access token nên được giữ ở đâu? Còn phải bảo vệ session bằng gì?
10. Tại sao kết quả introspection có `client_id=shopping-spa` không chứng minh người đang gọi RS chính là SPA gốc?
11. Access token có `active:true`, `scope="orders:read"`, `aud=["payments-api"]`. orders-api phải làm gì?
12. Public client giữ token còn `expires_in`, nhưng AS đã thu hồi token. RS cần ưu tiên trạng thái nào?
13. Phân biệt `invalid_client` tại token endpoint với `invalid_token` tại RS.
14. AS không phản hồi introspection và cache của RS hết hạn. Vì sao đây không phải bằng chứng token đã bị thu hồi, nhưng RS vẫn không được cấp quyền?
15. Refresh token rotation giúp phát hiện tình huống nào và còn giới hạn gì khi thiết bị đã bị malware chiếm quyền?
16. Cơ chế mTLS-bound token và DPoP giảm khả năng phát lại Bearer credential như thế nào?
17. Khi backend Client bị lộ secret, tại sao phải xử lý **cả credential xin token mới lẫn access token đã cấp**?
18. Một gateway đã xác minh token và gửi `X-Scopes` vào backend. Backend phải kiểm tra ranh giới tin cậy nào trước khi tin header đó?
19. Hãy đề xuất kiến trúc OAuth cho một SPA và một backend worker cùng dùng orders-api; chọn loại Client, grant, audience, scope và cách RS xác minh cho từng bên.

**Ghi nhớ:** “**Client không tin cậy**” không phải một kiểu token: public client hợp lệ chỉ **không thể bảo vệ secret tĩnh**, còn Client bị giả mạo/xâm phạm là những tình huống rủi ro khác. Với OAuth 2.0, dùng **Authorization Code + PKCE** và redirect/transaction binding cho public client, **Client authentication mạnh** khi backend thực sự giữ được credential, và **scope/audience tối thiểu** cho mọi loại Client. **Opaque access token** không tự xác thực bên đang cầm token; Resource Server phải xác minh trạng thái qua **introspection đáng tin**, kiểm tra quyền và xử lý caching, thu hồi, lỗi AS một cách an toàn.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
