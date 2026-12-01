# SPA với Authorization Code cùng PKCE

Single-page application — SPA — chạy phần lớn logic giao diện trong trình duyệt. Khi SPA đăng nhập bằng Keycloak, mã JavaScript và cấu hình của ứng dụng đều có thể được người dùng xem. Vì vậy, SPA trực tiếp làm OAuth client được xem là **public client**, không thể bảo vệ một client secret như backend.

Authorization Code kết hợp **Proof Key for Code Exchange — PKCE** là cách ràng buộc bước đổi authorization code với giao dịch đã khởi tạo. Người dùng đăng nhập tại Keycloak; SPA nhận code ngắn hạn rồi đổi code lấy token bằng một giá trị ngẫu nhiên chỉ giữ cho giao dịch đó.

Bài học dùng ví dụ `learning-spa` gọi `learning-api`. Nội dung áp dụng cho ứng dụng trình duyệt thuộc nhiều hệ sinh thái, không phụ thuộc Java hoặc Spring.

## 1. Nhận diện đúng các thành phần

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| SPA / public client | `https://app.example.org` | Khởi tạo đăng nhập, xử lý callback, quản lý token trong phiên chạy |
| Keycloak | `https://identity.example.org`, realm `platform-prod` | Xác thực người dùng, quản lý SSO, phát hành code và token |
| Resource server | `https://api.example.org` | Xác minh access token và kiểm tra quyền trên dữ liệu |
| Trình duyệt | Môi trường chạy SPA | Điều hướng, thực thi JavaScript và áp dụng chính sách cùng nguồn/CORS |

`client_id=learning-spa` là định danh công khai, không phải mật khẩu. Việc một caller biết client ID không chứng minh caller là bản SPA đáng tin. Bảo mật của luồng dựa trên các ràng buộc giao thức, callback đã đăng ký, PKCE, HTTPS và cách thực thi tại API.

Không đưa client secret vào file `.env` được công cụ build đưa vào bundle. Dù tên biến là `SECRET`, mọi giá trị được tải xuống trình duyệt đều có thể được quan sát.

RFC 9700 yêu cầu public client dùng PKCE để ngăn việc lạm dụng hoặc chèn authorization code; xem [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1).

## 2. PKCE ràng buộc code với giao dịch như thế nào?

SPA tạo một chuỗi ngẫu nhiên có entropy cao gọi là `code_verifier`, riêng cho mỗi lần bắt đầu đăng nhập. Từ đó tạo:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

SPA gửi challenge trong yêu cầu authorization. Khi Keycloak phát code, code được gắn với challenge đó. Sau callback, SPA gửi code và verifier đến token endpoint; Keycloak tính lại challenge và chỉ cấp token nếu kiểm tra thành công.

Theo RFC 7636, verifier dài 43–128 ký tự thuộc tập ký tự cho phép. Một cách tạo là sinh 32 byte ngẫu nhiên bằng bộ sinh số ngẫu nhiên mật mã rồi mã hóa base64url không padding. Không dùng timestamp, `Math.random()` hoặc một verifier cố định. Xem [đặc tả PKCE](https://www.rfc-editor.org/rfc/rfc7636.html#section-4).

| Giá trị | Được gửi ở đâu? | Tính chất |
|---|---|---|
| `code_challenge` | Authorization request | Giá trị dẫn xuất từ verifier |
| `code_verifier` | Token request khi đổi code | Gắn riêng với giao dịch, cần tránh lộ |
| Authorization code | Callback, rồi token request | Ngắn hạn, dùng theo ràng buộc của giao dịch |
| Access token | Gửi đến API được phép | Bằng chứng truy cập cần được bảo vệ |

Biết challenge không đủ để suy ra verifier có entropy cao. Kẻ lấy được riêng code nhưng thiếu verifier không thể đổi code thành token trong luồng được triển khai đúng.

PKCE không phải cơ chế cấp quyền nghiệp vụ và không biến public client thành confidential client. Nó cũng không bảo vệ đầy đủ khi JavaScript độc hại đã chạy trong cùng origin và có thể đọc hoặc điều khiển chính phiên ứng dụng.

## 3. Luồng đăng nhập từ đầu đến cuối

```mermaid
sequenceDiagram
    participant U as Người dùng / trình duyệt
    participant S as SPA
    participant K as Keycloak
    participant A as learning-api
    U->>S: Mở ứng dụng
    S->>S: Tạo verifier, challenge và dữ liệu giao dịch
    S->>K: Điều hướng authorization request: code + S256
    K->>U: Đăng nhập, MFA hoặc SSO theo cấu hình
    K-->>S: Điều hướng về callback với code và state
    S->>S: Kiểm tra giao dịch callback
    S->>K: POST code + verifier + redirect_uri
    K->>K: Kiểm tra code, PKCE và các ràng buộc
    K-->>S: Token theo grant và cấu hình
    S->>A: Request với access token
    A->>A: Xác minh token và phân quyền
    A-->>S: Kết quả nghiệp vụ
```

### 3.1. Bắt đầu đăng nhập bằng điều hướng

Authorization endpoint phục vụ luồng đăng nhập qua trình duyệt. SPA thường điều hướng trang đến endpoint này; không `fetch()` một trang đăng nhập rồi tự lấy mật khẩu để gửi thay người dùng.

Một authorization request minh họa:

```text
GET /realms/platform-prod/protocol/openid-connect/auth
    ?client_id=learning-spa
    &redirect_uri=https%3A%2F%2Fapp.example.org%2Foidc%2Fcallback
    &response_type=code
    &scope=openid%20profile
    &state=<RANDOM_STATE>
    &nonce=<RANDOM_NONCE>
    &code_challenge=<S256_CHALLENGE>
    &code_challenge_method=S256
```

Các dòng xuống chỉ để dễ đọc; request thực tế được tạo bằng cơ chế mã hóa URL đúng. `openid` làm đây trở thành yêu cầu OpenID Connect, còn những scope hồ sơ khác chỉ thêm khi ứng dụng cần.

### 3.2. Callback và bước đổi code

Ví dụ callback ở chế độ query:

```text
https://app.example.org/oidc/callback?code=<CODE>&state=<STATE>
```

Response mode cụ thể tùy cấu hình và thư viện; không viết parser chỉ dựa trên hình dạng URL minh họa nếu thư viện đang dùng một chế độ khác.

Sau khi kiểm tra callback thuộc giao dịch đang chờ, SPA gửi yêu cầu tương ứng đến token endpoint:

```http
POST /realms/platform-prod/protocol/openid-connect/token HTTP/1.1
Host: identity.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=learning-spa&code=<CODE>&redirect_uri=https%3A%2F%2Fapp.example.org%2Foidc%2Fcallback&code_verifier=<VERIFIER>
```

SPA không gửi client secret. Redirect URI phải phù hợp giao dịch đã dùng khi xin code; code và verifier không được tái sử dụng tùy ý. Ràng buộc code với client và redirect URI thuộc [Authorization Code Grant](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.1).

Không coi timeout của token request là lý do gửi code lặp vô hạn. Máy chủ có thể đã xử lý lần đầu dù client chưa nhận được phản hồi. Khi giao dịch không thể hoàn tất, ứng dụng cần kết thúc trạng thái chờ và cho phép bắt đầu giao dịch mới theo cách có kiểm soát.

## 4. State, nonce và PKCE có vai trò liên quan nhưng khác nhau

| Cơ chế | Vai trò trong thiết kế tích hợp |
|---|---|
| `state` | Liên kết callback với trạng thái yêu cầu đang chờ của trình duyệt |
| `nonce` | Ràng buộc ID Token với yêu cầu OIDC đã khởi tạo khi được sử dụng |
| PKCE | Ràng buộc việc đổi code với verifier của giao dịch |
| Redirect URI đăng ký trước | Giới hạn nơi authorization response được gửi đến |

Đừng tự bỏ kiểm tra `state` hoặc `nonce` của thư viện chỉ vì đã bật PKCE. Một tích hợp cần tuân theo thiết kế phòng vệ CSRF và kiểm tra response của thư viện/giao thức mà nó sử dụng. `state` và `nonce` không được tái dùng cố định cho mọi người hoặc mọi lần đăng nhập. Vai trò của các tham số OIDC được nêu trong [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Dữ liệu giao dịch phải gắn với đúng tab hoặc user agent đã bắt đầu, có thời hạn và được dùng một lần. Nếu ứng dụng hỗ trợ nhiều giao dịch đăng nhập đồng thời, phải tránh để giao dịch sau ghi đè verifier/nonce của giao dịch trước.

Giá trị “quay lại trang sau đăng nhập” cũng cần kiểm tra. Chỉ chấp nhận đường dẫn nội bộ hoặc danh sách đích được phép; không biến `returnTo` thành open redirect tới một URL do caller chọn.

## 5. Cấu hình client Keycloak cho SPA

Một cấu hình mục tiêu cho ví dụ:

| Thuộc tính | Giá trị hoặc yêu cầu |
|---|---|
| Client ID | `learning-spa` |
| Protocol | OpenID Connect |
| Client authentication | Off, để client là public |
| Standard Flow | Bật cho Authorization Code |
| Implicit Flow | Không bật cho luồng trong bài |
| Direct Access Grants | Không cần cho luồng trong bài |
| Valid Redirect URIs | `https://app.example.org/oidc/callback` |
| Web Origins | `https://app.example.org` |
| PKCE | Client gửi S256 và máy chủ được cấu hình yêu cầu S256 |
| Post logout redirect URI | Đích trở về đã đăng ký, ví dụ `https://app.example.org/` |

Vị trí và tên chính xác của tùy chọn tùy phiên bản. Với Keycloak 26.2.5, phần cấu hình nâng cao có **Proof Key for Code Exchange Code Challenge Method**; chọn `S256` để áp dụng yêu cầu tương ứng. Không chỉ dựa vào việc thư viện hiện tại có gửi PKCE: cần kiểm chứng request thiếu hoặc sai PKCE cũng bị máy chủ từ chối. Xem [cấu hình OIDC client và PKCE](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#_oidc_clients).

### 5.1. Redirect URI và origin khác nhau

Redirect URI là địa chỉ callback đầy đủ, gồm path. Origin là bộ scheme, host và port, không gồm path.

```text
Redirect URI: https://app.example.org/oidc/callback
Origin:       https://app.example.org
```

Cấu hình wildcard quá rộng làm khó kiểm soát nơi response có thể đến. Tách môi trường development và production; callback localhost không cần trở thành một đích production dùng chung nếu không có lý do vận hành rõ ràng.

Ứng dụng phải thực sự phục vụ được callback. Với SPA được host dưới dạng tệp tĩnh, máy chủ cần trả entry của ứng dụng cho route callback phù hợp thay vì trả 404. Sau đó thư viện OIDC xử lý response trước khi router ứng dụng thay đổi URL hoặc điều hướng tiếp.

### 5.2. CORS không phải phân quyền

Web Origins của client liên quan các request từ trình duyệt đến Keycloak theo tích hợp. API riêng còn phải có CORS phù hợp cho origin SPA và header `Authorization` khi gọi khác origin.

Cho phép origin không cấp quyền đọc dữ liệu. CORS là cơ chế của trình duyệt; caller ngoài trình duyệt vẫn có thể gửi HTTP request. API phải xác minh token và quyền trong mọi trường hợp.

## 6. Ví dụ dùng keycloak-js

Thư viện chính thức `keycloak-js` hỗ trợ luồng OIDC cho ứng dụng trình duyệt. Nên sử dụng thư viện phù hợp thay vì tự viết toàn bộ callback, transaction store và vòng đời token.

Ví dụ dưới đây dành cho dự án có bundler và module JavaScript, dùng bearer access token. Nó minh họa tích hợp, không tạo ra đầy đủ giao diện xử lý lỗi của một sản phẩm.

```javascript
import Keycloak from 'keycloak-js';

const keycloak = new Keycloak({
  url: 'https://identity.example.org',
  realm: 'platform-prod',
  clientId: 'learning-spa'
});

const authenticated = await keycloak.init({
  onLoad: 'login-required',
  flow: 'standard',
  pkceMethod: 'S256',
  redirectUri: 'https://app.example.org/oidc/callback'
});

if (!authenticated) {
  throw new Error('Chưa có phiên đăng nhập hợp lệ');
}

// Khởi tạo router/giao diện sau khi adapter xử lý callback.

export async function loadMyCourses() {
  await keycloak.updateToken(30);

  const accessToken = keycloak.token;
  if (!accessToken) {
    throw new Error('Không có access token để gọi API');
  }

  const response = await fetch('https://api.example.org/me/courses', {
    credentials: 'omit',
    redirect: 'error',
    headers: {
      Accept: 'application/json',
      Authorization: `Bearer ${accessToken}`
    }
  });

  if (!response.ok) {
    throw new Error(`API trả lỗi ${response.status}`);
  }

  return response.json();
}
```

`updateToken(30)` yêu cầu adapter kiểm tra và làm mới khi thời gian token còn lại không đáp ứng ngưỡng 30 giây. Giá trị này là ví dụ phía client, không đổi thời hạn token trên máy chủ. Nếu refresh thất bại, ví dụ dừng trước khi gọi API; ứng dụng thực tế cần hiển thị trạng thái và điều phối đăng nhập lại có kiểm soát.

Khởi tạo adapter một lần cho vòng đời ứng dụng, trước router. Không tạo một instance mới ở mỗi lần render hoặc mỗi request API. Tham số và cách dùng được mô tả trong [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Không gắn interceptor bearer token cho mọi hostname. Chỉ gửi token đến API được cho phép. Một URL tải ảnh, dịch vụ thống kê hoặc đích do người dùng nhập không được nhận token của ứng dụng.

## 7. Phân biệt access token, ID Token và refresh token

| Token | Mục đích | Cách dùng trong ví dụ |
|---|---|---|
| Access token | Truy cập resource server theo phạm vi và audience | Gửi bằng `Authorization: Bearer` đến `learning-api` |
| ID Token | Thông tin về kết quả xác thực OIDC cho client | Dùng theo hợp đồng OIDC của ứng dụng |
| Refresh token | Xin token mới khi được cấp và còn hợp lệ | Adapter quản lý khi gọi token endpoint |

Không dùng ID Token thay access token để gọi API chỉ vì nó chứa tên hoặc subject người dùng. API cần loại token và audience đúng với hợp đồng của nó.

Claim `openid` hoặc một scope hồ sơ không tự khiến access token có audience `learning-api`. Cấu hình phát hành token cần đưa audience API đúng bằng cơ chế phù hợp; API cũng phải kiểm tra audience thay vì chấp nhận mọi token cùng realm.

Thông tin được giải mã ở frontend có thể giúp hiển thị tên hoặc tùy chỉnh giao diện. Nó không thay thế kiểm tra tại máy chủ. Cũng không tự viết một hàm base64 decode rồi coi toàn bộ quy trình kiểm tra OIDC đã hoàn tất.

## 8. Quản lý token trong trình duyệt và refresh

### 8.1. Giữ token trong phiên chạy

Trong mô hình ví dụ, giữ access token và refresh token trong bộ nhớ do adapter quản lý. Không tự bổ sung lưu lâu dài vào `localStorage`, URL hoặc log chỉ để tránh đăng nhập lại khi reload.

Lưu trong bộ nhớ làm giảm dấu vết tồn tại lâu sau khi trang đóng, nhưng không ngăn JavaScript độc hại đang chạy trong trang sử dụng phiên. `sessionStorage`, IndexedDB hoặc mã hóa bằng khóa cũng do cùng mã JavaScript quản lý không tự tạo ra một nơi cất token miễn nhiễm với XSS.

PKCE bảo vệ bước đổi code. Để giảm nguy cơ từ mã độc trong origin, ứng dụng còn cần kiểm soát chèn nội dung, dependency, script bên thứ ba và Content Security Policy phù hợp. Phân tích các rủi ro và mô hình browser client được trình bày trong [RFC 10017](https://www.rfc-editor.org/rfc/rfc10017.html).

Với yêu cầu không để token API trong trình duyệt, cần cân nhắc kiến trúc có backend giữ token, chẳng hạn BFF. Đây là thay đổi kiến trúc với trách nhiệm cookie/session và CSRF tương ứng, không phải một cờ bật thêm cho SPA public client.

### 8.2. Refresh token cần cơ chế chống tái sử dụng

PKCE không thay thế bảo vệ refresh token. RFC 9700 yêu cầu refresh token của public client được ràng buộc với bên gửi hoặc áp dụng rotation. Cấu hình máy chủ và thư viện cần tương thích với cơ chế được chọn. Xem [Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

Nếu dùng rotation, client phải dùng token mới nhất và tránh các đường refresh cạnh tranh làm dùng lại token cũ ngoài dự kiến. Trong Keycloak, tùy chọn `Revoke Refresh Token` là một phần cấu hình cần đánh giá cùng chính sách reuse và thời hạn phiên của phiên bản triển khai.

Không tự chia sẻ raw refresh token giữa các tab bằng cơ chế tự viết mà chưa thiết kế ranh giới và đồng bộ. Một thay đổi nhằm cải thiện trải nghiệm nhiều tab có thể mở rộng nơi token bị đọc và tạo cuộc đua refresh.

### 8.3. Không retry vô hạn khi API trả lỗi

API trả `401` có thể do token hết hạn, issuer/audience sai hoặc cấu hình xác minh không phù hợp. Refresh liên tục không sửa được audience sai. API trả `403` thường cần điều tra quyền, không phải ép đăng nhập lại lặp đi lặp lại.

Nếu có retry sau refresh, giới hạn số lần và xem xét tính idempotent của request. Không tự gửi lại một thao tác thanh toán hoặc ghi dữ liệu chỉ vì chưa nhận được kết quả rõ ràng.

## 9. SSO, iframe và logout cần xử lý như các luồng riêng

SPA có thể chọn yêu cầu đăng nhập ngay hoặc kiểm tra xem người dùng đã có SSO session. Một kiểm tra im lặng bằng iframe phụ thuộc chính sách cookie và tracking protection của trình duyệt; không nên coi nó là cơ chế bảo đảm đăng nhập hoặc đăng xuất luôn được đồng bộ tức thời.

Cần có hành vi rõ ràng khi kiểm tra im lặng không khả dụng: hiển thị trạng thái chưa xác thực hoặc điều hướng đăng nhập theo lựa chọn trải nghiệm, tránh vòng lặp điều hướng.

Logout có hai mặt: xóa trạng thái ứng dụng và kết thúc phiên tại nhà cung cấp danh tính theo luồng phù hợp. Chỉ xóa biến token ở frontend có thể vẫn để SSO session Keycloak tồn tại; đăng nhập lại ngay sau đó có thể được SSO mà không hỏi mật khẩu.

Đích trở về sau logout phải được đăng ký và kiểm tra. Không mặc định logout tại Keycloak lập tức làm mọi access token đã phát mất hiệu lực ở API đang xác minh JWT cục bộ. Thời hạn token và cơ chế kiểm tra trạng thái của API quyết định giới hạn này.

## 10. Callback là một vùng cần giữ sạch

Authorization code không phải access token, nhưng vẫn là dữ liệu nhạy cảm của giao dịch đang diễn ra. Tránh để callback bị ghi nguyên URL vào hệ thống phân tích, error reporting hoặc log chứa query string trước khi thư viện xử lý.

Thư viện cần kết thúc giao dịch một lần, dọn tham số response theo thiết kế và điều hướng về một đích ứng dụng hợp lệ. Không để một lần refresh trang khiến code cũ được trao đổi lặp lại.

Không nhận issuer, authorization endpoint hoặc token endpoint từ query string callback rồi gửi verifier đến đó. Những endpoint này phải đến từ cấu hình tin cậy hoặc discovery của issuer đã xác định.

Trang callback nên hạn chế script bên thứ ba và hành vi làm lộ URL. Khi triển khai sau reverse proxy, đối chiếu scheme/host công khai thật với cấu hình Keycloak để tránh redirect sai origin hoặc lặp lại giữa HTTP và HTTPS.

## 11. API vẫn là ranh giới phân quyền

Sau khi đăng nhập thành công, `learning-api` cần xác minh access token theo cơ chế phù hợp, bao gồm issuer, audience, thời hạn và tính toàn vẹn. Sau đó API kiểm tra hành động trên đúng tài nguyên, tenant và dữ liệu hiện hành.

Frontend có thể ẩn nút khi người dùng thiếu role để cải thiện trải nghiệm. Người dùng vẫn có thể tự tạo HTTP request, nên ẩn nút không bảo vệ endpoint.

API không nên trả trang đăng nhập HTML theo redirect cho một request bearer thông thường. Nên trả lỗi xác thực/phân quyền có cấu trúc theo hợp đồng để SPA điều phối trải nghiệm đăng nhập. Cách này cũng giúp phân biệt lỗi phiên với lỗi quyền hoặc CORS.

## 12. Các tình huống cần kiểm chứng khi triển khai

| Tình huống | Kết quả cần quan sát |
|---|---|
| Đăng nhập bình thường | Có `response_type=code`, challenge S256, đổi code bằng verifier đúng |
| Thiếu challenge hoặc dùng phương thức không cho phép | Máy chủ từ chối theo yêu cầu PKCE đã cấu hình |
| Verifier sai | Token endpoint không cấp token cho code đó |
| State không khớp hoặc callback không có giao dịch chờ | Ứng dụng không chấp nhận như một phiên hợp lệ |
| Code bị dùng lại | Không trở thành cách tạo token tùy ý nhiều lần |
| Redirect URI sai hoặc ngoài danh sách | Không gửi response đến đích không được phép |
| Reload tại callback | Không lặp đổi code vô hạn; router xử lý đúng |
| Access token gần hết hạn | Refresh có kiểm soát trước request API |
| Refresh thất bại | Không tiếp tục gọi API bằng một trạng thái giả định đã đăng nhập |
| Cookie bên thứ ba bị chặn | Có trải nghiệm fallback được thiết kế, không vòng lặp |
| Token có audience sai | API từ chối dù frontend đã đăng nhập thành công |
| Người dùng tự gọi endpoint bị ẩn trên giao diện | API vẫn thực thi quyền đúng |

Khi điều tra, có thể xem metadata request và sự kiện tại Keycloak, nhưng không sao chép token hoặc verifier vào tài liệu hỗ trợ. Nếu xuất dữ liệu mạng để phân tích, cần loại bỏ credential, cookie, code và token trước khi chia sẻ.

Một tích hợp đạt yêu cầu khi SPA là public client đúng nghĩa, mỗi giao dịch dùng PKCE S256 với dữ liệu ngẫu nhiên riêng, callback được ràng buộc và token được gửi đúng nơi. Kết quả đăng nhập sau đó phải được nối với kiểm tra độc lập tại API để bảo vệ dữ liệu và hành động nghiệp vụ.