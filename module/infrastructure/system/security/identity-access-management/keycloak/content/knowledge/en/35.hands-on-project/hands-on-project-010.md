# Kiểm thử đăng xuất trên nhiều ứng dụng

## Mục tiêu thực hành

Một người dùng có thể dùng cùng phiên Keycloak để vào nhiều ứng dụng. Khi họ chọn đăng xuất tại ứng dụng A, cần xác định chính xác điều gì xảy ra với phiên SSO, trạng thái của ứng dụng B và token mà một API đang chấp nhận. Ba kết quả này không nhất thiết thay đổi cùng lúc.

Trong bài này, bạn xây dựng lab gồm hai ứng dụng trình duyệt OIDC và một API kiểm tra JWT. Sau đó, bạn kiểm thử logout local, logout tại Keycloak, phát hiện logout ở ứng dụng còn lại, hiệu lực refresh và thời hạn của access token đã cấp. Một phần mở rộng trình bày cách kiểm thử front-channel và backchannel logout khi có ứng dụng backend hỗ trợ.

Lab dùng JavaScript để tạo môi trường nhỏ, có thể chạy trên nhiều hệ điều hành. Các kết luận dựa trên giao thức, ranh giới phiên và điểm thực thi quyền; không phụ thuộc Java, Spring Security hoặc framework backend cụ thể.

## 1. Xác định hợp đồng đăng xuất trước khi thử

“Đăng xuất mọi ứng dụng” có thể mang nhiều ý nghĩa:

| Lớp | Trạng thái cần quan sát | Ví dụ |
| --- | --- | --- |
| Ứng dụng khởi tạo | Token hoặc phiên local của A | A không còn hiển thị trạng thái đăng nhập |
| Keycloak SSO | Phiên trình duyệt tại realm | B không lấy được token mới từ phiên SSO đã kết thúc |
| Ứng dụng khác | Trạng thái local của B | B nhận biết logout và dừng tác vụ yêu cầu đăng nhập |
| API | Quyết định với token đã cấp | Token bị từ chối theo thời hạn hoặc cơ chế thu hồi của API |
| Thiết bị khác | Phiên khác của cùng người dùng | Có bị kết thúc hay được giữ lại theo phạm vi thao tác? |
| IdP ngoài | Phiên upstream nếu có broker | Có tiếp tục tạo đăng nhập mới mà không hỏi mật khẩu? |

Ví dụ hợp đồng của một sản phẩm có thể là:

> Logout thông thường kết thúc phiên SSO hiện tại và ngăn refresh từ phiên đó. Các ứng dụng phát hiện thay đổi bằng cơ chế được cấu hình. API xác minh JWT cục bộ còn chấp nhận access token hợp lệ tới khi hết hạn. Đăng xuất mọi thiết bị là thao tác riêng.

Một sản phẩm khác có thể yêu cầu API từ chối ngay sau logout. Khi đó, phải có cơ chế thực thi bổ sung và bằng chứng tại API; chỉ rút ngắn thời hạn token hoặc đổi chữ trên giao diện không đáp ứng yêu cầu tức thời.

Đối với lab cơ bản, ta chủ động chọn API xác minh JWT cục bộ, không kiểm tra trạng thái phiên tại Keycloak. Điều này giúp quan sát rõ giới hạn của logout đối với access token còn hạn.

## 2. Mô hình lab

```mermaid
flowchart LR
    U[Trình duyệt cùng profile] --> A[Ứng dụng A :8401]
    U --> B[Ứng dụng B :8402]
    A --> K[Keycloak realm logout-lab]
    B --> K
    A --> R[API :8500]
    B --> R
    R --> J[JWKS của Keycloak]
```

Hai ứng dụng dùng hai client khác nhau:

```text
Realm:       logout-lab
Client A:    logout-app-a
Client B:    logout-app-b
API audience: logout-lab-api

Ứng dụng A:  http://127.0.0.1:8401/
Ứng dụng B:  http://127.0.0.1:8402/
API:         http://127.0.0.1:8500/protected

Issuer local:
http://127.0.0.1:8080/realms/logout-lab
```

Client khác nhau giúp phát hiện lỗi cấu hình và hành vi trên từng ứng dụng. Mở hai tab của cùng một client không thay thế đầy đủ cho ca kiểm thử nhiều ứng dụng.

Tất cả địa chỉ HTTP ở đây thuộc môi trường loopback trên máy học tập. Khi chuyển sang mạng thật, cấu hình HTTPS và tên miền đúng cho Keycloak, ứng dụng và API. Không dùng dev server của lab làm máy chủ production.

## 3. Chuẩn bị realm và client

### 3.1. Tài khoản và thời hạn

Tạo realm `logout-lab` cùng một tài khoản thử `learner01`. Hoàn tất required action trước khi đo logout. Tạo thêm `learner02` nếu muốn kiểm tra logout của người này không ảnh hưởng người khác.

Để ca đo ngắn, có thể đặt Access Token Lifespan khoảng 2 phút trong realm lab, còn SSO Session Idle/Max dài hơn, chẳng hạn đủ cho một buổi thực hành. Ghi lại giá trị thực tế; 2 phút là lựa chọn của bài, không phải khuyến nghị chung cho mọi hệ thống.

API mẫu dùng `clockTolerance=0`, nên token bị từ chối khi hết hạn theo đồng hồ của máy chạy API. Đồng bộ thời gian trước khi đánh giá độ trễ.

### 3.2. Cấu hình A và B

Tạo hai public client OIDC:

| Cấu hình | logout-app-a | logout-app-b |
| --- | --- | --- |
| Client authentication | Off | Off |
| Standard Flow | On | On |
| Direct Access Grants | Off | Off |
| Implicit Flow | Off | Off |
| PKCE method | S256 | S256 |
| Valid Redirect URIs | `http://127.0.0.1:8401/` | `http://127.0.0.1:8402/` |
| Valid Post Logout Redirect URIs | `http://127.0.0.1:8401/` | `http://127.0.0.1:8402/` |
| Web Origins | `http://127.0.0.1:8401` | `http://127.0.0.1:8402` |
| Front Channel Logout | Off cho phần lab cơ bản | Off cho phần lab cơ bản |
| Backchannel Logout URL | Để trống | Để trống |
| Admin URL | Để trống | Để trống |

Hai SPA không có kho phiên backend để nhận backchannel logout. Không đặt Backchannel Logout URL trỏ tới trang HTML và mong nó tự hủy token nằm trong một tab trình duyệt.

Trong lab, ứng dụng khởi tạo logout qua adapter. Cơ chế phát hiện logout của ứng dụng còn lại sẽ được bật/tắt có chủ ý để kiểm thử. Các cơ chế logout trong Keycloak được mô tả ở [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

### 3.3. Audience của API

Tạo client định danh API `logout-lab-api`; không cần bật flow cấp token cho client API này. Tạo một client scope OIDC, ví dụ `logout-lab-api-audience`, với mapper kiểu **Audience**:

- Included Client Audience: `logout-lab-api`.
- Add to access token: On.
- Add to ID token: Off.

Gán scope đó làm default client scope cho cả A và B. API mẫu sẽ yêu cầu `aud` chứa `logout-lab-api`, không chấp nhận một JWT chỉ vì có chữ ký hợp lệ.

Giữ thuật toán ký access token là `RS256` để khớp hồ sơ API mẫu. Nếu triển khai chọn thuật toán khác, phải điều chỉnh tập thuật toán được tin cậy có chủ ý.

## 4. Tạo hai ứng dụng bằng cùng một bộ mã

Bạn cần Node.js và npm tương thích với Vite cùng các thư viện sử dụng. Vite hiện công bố yêu cầu Node.js 20.19+ hoặc 22.12+; nên chọn một nhánh runtime còn được hỗ trợ và lưu phiên bản thực tế. Xem [hướng dẫn Vite](https://vite.dev/guide/).

Trong một thư mục thực hành mới, chạy:

```text
npm init -y
npm install keycloak-js jose
npm install --save-dev vite
```

Giữ `package-lock.json` để tái tạo bằng `npm ci`. Không lưu token hoặc thông tin xác thực người dùng vào các file dự án.

### 4.1. File index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Logout lab</title>
</head>
<body>
  <h1 id="title">Logout lab</h1>
  <p>Mỗi nút chỉ thực hiện một hành động để quan sát độc lập.</p>
  <button id="login">Đăng nhập</button>
  <button id="local">Xóa trạng thái local</button>
  <button id="global">Đăng xuất tại Keycloak</button>
  <button id="refresh">Bắt buộc refresh</button>
  <button id="capture">Giữ access token thử trong bộ nhớ</button>
  <button id="current-api">Gọi API bằng token hiện tại</button>
  <button id="held-api">Gọi API bằng token đã giữ</button>
  <button id="drop">Xóa token thử đã giữ</button>
  <h2>Trạng thái</h2>
  <pre id="status"></pre>
  <h2>Sự kiện</h2>
  <pre id="events"></pre>
  <script type="module" src="/main.js"></script>
</body>
</html>
```

### 4.2. File main.js

Sửa `KEYCLOAK_URL` nếu instance lab không chạy tại URL mặc định. Giữ biến `MONITOR_SESSION=false` trong vòng thử đầu tiên.

```javascript
import Keycloak from 'keycloak-js';

const KEYCLOAK_URL = 'http://127.0.0.1:8080';
const REALM = 'logout-lab';
const MONITOR_SESSION = false;
const API_URL = 'http://127.0.0.1:8500/protected';
const clients = {
  '8401': 'logout-app-a',
  '8402': 'logout-app-b'
};
const clientId = clients[location.port];
if (!clientId) throw new Error('Chỉ chạy ứng dụng trên cổng lab đã đăng ký.');
const home = `${location.origin}/`;
const keycloak = new Keycloak({
  url: KEYCLOAK_URL,
  realm: REALM,
  clientId
});
let heldToken;
let heldExpiry;
const events = [];

function record(message) {
  events.push(`${new Date().toISOString()} ${message}`);
  if (events.length > 40) events.shift();
  document.querySelector('#events').textContent = events.join('\n');
}

function render() {
  document.querySelector('#title').textContent = clientId;
  const exp = keycloak.tokenParsed?.exp;
  document.querySelector('#status').textContent = JSON.stringify({
    clientId,
    monitorSession: MONITOR_SESSION,
    authenticated: Boolean(keycloak.authenticated),
    currentTokenSecondsLeft: typeof exp === 'number'
      ? Math.max(0, exp - Math.floor(Date.now() / 1000)) : null,
    hasHeldToken: Boolean(heldToken),
    heldTokenSecondsLeft: typeof heldExpiry === 'number'
      ? Math.max(0, heldExpiry - Math.floor(Date.now() / 1000)) : null
  }, null, 2);
}

// Không ghi JWT, refresh token hoặc URL callback vào phần sự kiện.
keycloak.onAuthSuccess = () => { record('AUTH_SUCCESS'); render(); };
keycloak.onAuthLogout = () => { record('AUTH_LOGOUT_DETECTED'); render(); };
keycloak.onAuthRefreshSuccess = () => { record('REFRESH_SUCCESS'); render(); };
keycloak.onAuthRefreshError = () => { record('REFRESH_ERROR'); render(); };
keycloak.onTokenExpired = () => { record('ACCESS_TOKEN_EXPIRED'); render(); };

async function callApi(token, label) {
  if (!token) {
    record(`${label}: NO_TOKEN`);
    return;
  }
  const response = await fetch(API_URL, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store'
  });
  record(`${label}: HTTP_${response.status}`);
}

function bind(id, action) {
  document.querySelector(`#${id}`).addEventListener('click', async () => {
    try {
      await action();
    } catch {
      record(`${id}: ACTION_FAILED`);
    }
    render();
  });
}

bind('login', () => keycloak.login({ redirectUri: home }));
bind('local', () => {
  heldToken = undefined;
  heldExpiry = undefined;
  keycloak.clearToken();
  record('LOCAL_STATE_CLEARED');
});
bind('global', () => keycloak.logout({ redirectUri: home }));
bind('refresh', async () => {
  try {
    await keycloak.updateToken(-1);
    record('FORCED_REFRESH_COMPLETED');
  } catch {
    keycloak.clearToken();
    record('FORCED_REFRESH_FAILED_LOCAL_STATE_CLEARED');
  }
});
bind('capture', () => {
  if (!keycloak.token) {
    record('CAPTURE: NO_TOKEN');
    return;
  }
  heldToken = keycloak.token;
  heldExpiry = keycloak.tokenParsed?.exp;
  record('TEST_TOKEN_CAPTURED_IN_MEMORY');
});
bind('drop', () => {
  heldToken = undefined;
  heldExpiry = undefined;
  record('TEST_TOKEN_REMOVED');
});
bind('current-api', () => callApi(keycloak.token, 'CURRENT_TOKEN_API'));
bind('held-api', () => callApi(heldToken, 'HELD_TOKEN_API'));

try {
  const authenticated = await keycloak.init({
    onLoad: 'check-sso',
    flow: 'standard',
    pkceMethod: 'S256',
    checkLoginIframe: MONITOR_SESSION,
    checkLoginIframeInterval: 5,
    redirectUri: home,
    enableLogging: false
  });
  record(authenticated ? 'INIT_AUTHENTICATED' : 'INIT_UNAUTHENTICATED');
} catch {
  record('INIT_FAILED');
}
render();
setInterval(render, 1000);
```

Các nút gọi API chủ ý không tự refresh trước khi gửi. Nhờ đó, bạn có thể tách kết quả xác minh access token khỏi kết quả refresh tại Keycloak. Đây là công cụ quan sát lab; ứng dụng thực tế cần luồng xử lý hết hạn và lỗi xác thực phù hợp.

Token thử được giữ độc lập trong bộ nhớ để mô phỏng một bản sao token đã cấp. Nó không được ghi ra giao diện, console, localStorage hay sessionStorage. Khi adapter xóa trạng thái, bản sao thử vẫn có thể tồn tại tới khi bạn chọn xóa hoặc đóng/reload tab; điều này chỉ dành cho kiểm thử hiện vật còn hạn.

Các API `logout`, `clearToken`, `updateToken` và giới hạn session status iframe được mô tả trong [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

## 5. Tạo API kiểm tra access token

Tạo `api.mjs` trong cùng thư mục:

```javascript
import { createServer } from 'node:http';
import { createRemoteJWKSet, jwtVerify } from 'jose';

const ISSUER = process.env.KC_LAB_ISSUER
  ?? 'http://127.0.0.1:8080/realms/logout-lab';
const AUDIENCE = 'logout-lab-api';
const allowedOrigins = new Set([
  'http://127.0.0.1:8401',
  'http://127.0.0.1:8402'
]);
const issuerUrl = new URL(ISSUER);
const localHttp = issuerUrl.protocol === 'http:'
  && ['127.0.0.1', '[::1]'].includes(issuerUrl.hostname);
if ((issuerUrl.protocol !== 'https:' && !localHttp)
    || issuerUrl.search || issuerUrl.hash
    || issuerUrl.username || issuerUrl.password
    || ISSUER.endsWith('/')) {
  throw new Error('Cấu hình issuer lab không hợp lệ.');
}
const keys = createRemoteJWKSet(
  new URL(`${ISSUER}/protocol/openid-connect/certs`),
  { timeoutDuration: 5000 }
);

const server = createServer(async (request, response) => {
  response.setHeader('Cache-Control', 'no-store');
  response.setHeader('Content-Type', 'application/json');
  response.setHeader('Vary', 'Origin');
  const origin = request.headers.origin;
  if (origin && !allowedOrigins.has(origin)) {
    response.writeHead(403).end(JSON.stringify({ decision: 'DENY' }));
    return;
  }
  if (origin) response.setHeader('Access-Control-Allow-Origin', origin);
  response.setHeader('Access-Control-Allow-Headers', 'Authorization');
  response.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');

  const url = new URL(request.url, 'http://127.0.0.1:8500');
  if (url.pathname !== '/protected') {
    response.writeHead(404).end('{}');
    return;
  }
  if (request.method === 'OPTIONS') {
    response.writeHead(204).end();
    return;
  }
  if (request.method !== 'GET') {
    response.writeHead(405).end('{}');
    return;
  }

  try {
    const match = /^Bearer ([^\s]+)$/.exec(request.headers.authorization ?? '');
    if (!match) throw new Error('Missing bearer token');
    await jwtVerify(match[1], keys, {
      issuer: ISSUER,
      audience: AUDIENCE,
      algorithms: ['RS256'],
      requiredClaims: ['sub', 'iat', 'exp'],
      clockTolerance: 0
    });
    response.writeHead(200).end(JSON.stringify({ decision: 'ALLOW' }));
  } catch {
    response.writeHead(401).end(JSON.stringify({ decision: 'DENY' }));
  }
});
server.listen(8500, '127.0.0.1', () => {
  console.log('API lab đang lắng nghe trên loopback :8500');
});
```

API lấy khóa từ issuer được cấu hình trước. Nó không gọi introspection, không biết session Keycloak còn hay không và không có danh sách thu hồi. `jwtVerify` kiểm tra chữ ký và các ràng buộc JWT được truyền vào; xem [tài liệu jose](https://github.com/panva/jose/blob/main/docs/jwt/verify/functions/jwtVerify.md).

Do đó, access token còn hạn có thể tiếp tục được chấp nhận sau khi phiên SSO đã kết thúc. Đây là hành vi dự kiến của API mẫu, không phải lỗi của phép thử hoặc bằng chứng rằng Keycloak chưa logout.

API này chỉ dùng cho quan sát xác thực token. Nó không có dữ liệu nghiệp vụ, role gate hoặc chính sách phân quyền đối tượng.

## 6. Khởi chạy và thiết lập baseline

Mở ba terminal tại thư mục lab.

Terminal API:

```text
node api.mjs
```

Terminal ứng dụng A:

```text
npx vite --host 127.0.0.1 --port 8401 --strictPort
```

Terminal ứng dụng B:

```text
npx vite --host 127.0.0.1 --port 8402 --strictPort
```

Nếu thay issuer trong frontend, đồng bộ `KC_LAB_ISSUER` của API. Ví dụ PowerShell:

```powershell
$env:KC_LAB_ISSUER = 'https://sso.lab.example/realms/logout-lab'
node .\api.mjs
```

Dùng cùng một browser profile:

1. Mở A và đăng nhập `learner01`.
2. Mở B; B phải nhận được đăng nhập qua SSO mà không cần nhập lại credential nếu không có điều kiện xác thực bổ sung.
3. Gọi API từ A và B; cả hai phải trả HTTP `200`.
4. Tại B, chọn giữ access token thử và ghi thời gian còn lại.
5. Kiểm tra phiên tương ứng tại Keycloak, xác nhận cả client A và B thuộc phạm vi phiên đang thử.

Nếu API chưa trả `200` trước logout, chưa bắt đầu đánh giá logout. Sửa issuer, audience, thuật toán, CORS hoặc token hết hạn trước. Một lỗi audience có sẵn không phải bằng chứng logout hiệu lực.

## 7. Ca L01: chỉ xóa trạng thái local của A

Giữ `MONITOR_SESSION=false`.

1. Từ baseline, chọn **Xóa trạng thái local** tại A.
2. Quan sát A chuyển sang `authenticated=false`.
3. Tại B, bắt buộc refresh và gọi API bằng token hiện tại.
4. Tại A, chọn đăng nhập lại.

Kết quả mong muốn:

- B vẫn refresh được và gọi API thành công.
- A có thể nhận đăng nhập SSO trở lại nếu phiên Keycloak vẫn còn.
- Thao tác xóa local không tự kết thúc phiên SSO.

Đây là một ca kiểm tra phân biệt hành vi. Một nút có chữ “Logout” nhưng chỉ gọi `clearToken()` hoặc xóa cookie ứng dụng không thể được mô tả là đăng xuất SSO trên toàn hệ thống.

## 8. Ca L02: logout tại Keycloak từ A, quan sát B

Tạo lại baseline; tại B giữ một token còn đủ thời hạn.

1. Từ A, chọn **Đăng xuất tại Keycloak**.
2. Hoàn tất mọi trang xác nhận mà Keycloak hiển thị theo cấu hình.
3. Chờ quay về A hoặc dùng liên kết quay lại ứng dụng nếu Keycloak hiển thị trang hoàn tất.
4. Quan sát A không còn đăng nhập sau khởi tạo `check-sso`.
5. Không reload B ngay; ghi lại trạng thái hiện tại của nó.
6. Tại B, gọi API bằng token đã giữ trong khi token vẫn còn hạn.
7. Tại B, chọn **Bắt buộc refresh**.
8. Chờ token đã giữ hết hạn rồi gọi API bằng bản sao đó một lần nữa.

Kết quả cần phân loại:

| Quan sát | Kết quả dự kiến của cấu hình lab |
| --- | --- |
| Phiên SSO tương ứng tại Keycloak | Đã kết thúc |
| Trạng thái B trước khi có kiểm tra mới | Có thể vẫn đang hiển thị đăng nhập |
| API với token đã giữ, chưa hết hạn | Có thể tiếp tục `200`; API mẫu chỉ xác minh JWT |
| Refresh cưỡng bức của B | Thất bại vì phiên liên quan không còn |
| Trạng thái local B sau xử lý refresh thất bại | Được xóa bởi mã lab |
| API với token đã giữ sau `exp` | `401` |

Adapter có thể báo thay đổi trạng thái khi nó thực hiện kiểm tra hoặc xử lý refresh. Tại vòng này, tắt session iframe giúp tránh việc B tự phát hiện logout trước khi bạn quan sát.

Phải dùng `updateToken(-1)` cho phép thử refresh. Một lệnh `updateToken(5)` có thể thấy token còn đủ hạn rồi không gửi request refresh; kết quả đó không chứng minh phiên SSO còn hoạt động.

Luồng do A khởi tạo tương ứng RP-Initiated Logout. Đích quay lại sau logout phải nằm trong tập được client cho phép. Tham khảo [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

### Dừng ở đâu mới được gọi là đạt?

Nếu hợp đồng của hệ thống chấp nhận token JWT còn hiệu lực tới khi hết hạn, ghi rõ cửa sổ này trong kết quả. Nếu yêu cầu là chặn API ngay sau logout, kết quả `200` sau logout là chưa đáp ứng yêu cầu, dù nó đúng với thiết kế API mẫu.

Muốn yêu cầu tức thời, cần thiết kế cơ chế như tra cứu trạng thái, phiên server hoặc thu hồi tại điểm thực thi. Khi thay thiết kế, kiểm thử cả cache và mọi instance API liên quan; không dùng một kết quả refresh thất bại để suy ra API đã chặn token cũ.

## 9. Ca L03: bật theo dõi phiên ở ứng dụng

Sửa `MONITOR_SESSION=true` trong `main.js`, reload cả A và B rồi tạo baseline mới. Không sửa file trong lúc đang đo ca khác vì dev server có thể reload trang và làm mất bản sao token thử.

1. Đăng nhập A rồi B bằng cùng browser profile.
2. Tại B, giữ token thử nếu cần kiểm tra lại API.
3. Logout tại Keycloak từ A.
4. Quan sát sự kiện và thời gian B đổi trạng thái.
5. Ghi browser, phiên bản, topology hostname và chính sách cookie.

Nếu session status iframe được hỗ trợ, B có thể phát hiện logout mà không đợi người dùng bấm refresh. Nếu browser hạn chế cookie/tracking hoặc cơ chế iframe không khả dụng, hành vi có thể chuyển sang dựa vào token/refresh.

Không cam kết rằng `checkLoginIframeInterval=5` đồng nghĩa mọi browser đều logout trong đúng 5 giây. Khả năng chạy iframe, tab nền bị giảm tần suất thực thi và điều kiện browser đều ảnh hưởng. Đo trên các browser nằm trong phạm vi hỗ trợ sản phẩm.

Cơ chế session status iframe của adapter và OIDC Front-Channel Logout là hai cơ chế khác nhau. Không gọi mọi việc có iframe là “front-channel logout đã được kiểm thử”.

## 10. Ca L04: nhiều phiên trình duyệt và logout mọi thiết bị

Dùng browser profile thứ hai, không chia sẻ cookie với profile thứ nhất. Đăng nhập cùng `learner01` tại A/B trong cả hai profile. Ghi nhận hai phiên độc lập ở Keycloak.

Thực hiện hai phép thử riêng:

### Logout thông thường trong profile thứ nhất

Logout từ A ở profile thứ nhất. Kiểm tra profile này và profile còn lại bằng refresh cưỡng bức.

Phạm vi dự kiến của logout thông thường là phiên được xác định trong giao dịch tương ứng; không tự coi đây là lệnh kết thúc mọi phiên của tài khoản. Ghi hành vi thực tế và đối chiếu với chính sách của phiên bản/cấu hình đang dùng.

### Logout toàn bộ phiên của tài khoản

Tạo lại các phiên rồi dùng thao tác quản trị kết thúc các phiên của `learner01` trong realm lab. Không dùng thao tác logout toàn realm nếu mục tiêu chỉ là một tài khoản.

Kiểm tra:

- Refresh trong cả hai browser profile của `learner01` thất bại.
- Ứng dụng xử lý thất bại và xóa trạng thái phù hợp.
- Phiên của `learner02`, nếu có, không bị kết thúc ngoài phạm vi.
- Token JWT đã cấp vẫn được đánh giá theo cơ chế của API; logout mọi phiên không tự thêm tra cứu trạng thái vào API mẫu.

Một lệnh quản trị trả thành công là bằng chứng thao tác được tiếp nhận. Kết quả tại từng ứng dụng mới chứng minh tác động quan sát được.

## 11. Mở rộng: kiểm thử backchannel logout với ứng dụng backend

Phần này cần hai ứng dụng backend có session server và hỗ trợ OIDC Back-Channel Logout. Hai SPA của lab cơ bản không đáp ứng điều kiện đó. Không tuyên bố đã kiểm thử backchannel chỉ vì đã chạy thành công phần SPA.

### 11.1. Chuẩn bị đường nhận logout

Với mỗi backend:

- Lưu quan hệ giữa phiên local và issuer cùng `sid`/`sub` phù hợp khi đăng nhập.
- Có endpoint nhận `POST` form chứa `logout_token` theo giao thức.
- Xác minh logout token rồi hủy đúng phiên local.
- Để endpoint tới được từ Keycloak qua mạng; địa chỉ loopback của container Keycloak không phải loopback của máy ứng dụng.
- Cấu hình **Backchannel Logout URL** đúng endpoint, tắt Front Channel Logout để chọn cơ chế phù hợp trong cấu hình client Keycloak.
- Nếu yêu cầu định danh phiên bằng `sid`, cấu hình và kiểm tra hai bên thống nhất về claim này.

Các bước xác minh token phải theo [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html): chữ ký, issuer, audience, thời điểm phát hành, claim sự kiện logout, định danh phiên/người dùng, điều kiện không có nonce và kiểm soát replay theo hồ sơ thực thi. Không nhận một ID token bình thường như lệnh logout chỉ vì cùng được Keycloak ký.

Đường nhận backchannel không có cookie phiên của browser. Nó phải dùng nội dung đã xác minh để xác định phiên cần hủy. Khi nhận cùng yêu cầu hợp lệ nhiều lần, tác động phải an toàn và không hủy nhầm phiên khác.

### 11.2. Bộ ca thử backend

| Ca | Hành động | Điều phải quan sát |
| --- | --- | --- |
| B01 | Logout tại A khi cả A/B có phiên local | B nhận logout token, phiên B bị vô hiệu hóa |
| B02 | Đóng tab B trước khi logout tại A | Backend B vẫn xử lý thông báo mà không cần tab mở |
| B03 | Logout tài khoản thử từ Admin Console | Các backend trong phạm vi nhận và thực thi logout phù hợp |
| B04 | Giữ cookie phiên B cũ rồi gọi tài nguyên | Cookie không còn truy cập được phiên đã bị hủy |
| B05 | Chặn đường mạng tới endpoint B trong lab | Phát hiện lỗi lan truyền; không báo toàn bộ ứng dụng đã logout |
| B06 | Gửi hiện vật thử sai chữ ký/issuer/audience | Endpoint từ chối, không tác động phiên hợp lệ |
| B07 | Có hai phiên hoặc hai người dùng | Chỉ hủy đúng phạm vi định danh của logout token |

Đối với B04, việc cookie vẫn còn trong browser không tự làm ca thất bại. Backchannel không trực tiếp xóa cookie trong browser; điều cần chứng minh là server đã từ chối cookie đó vì phiên tương ứng không còn hiệu lực.

HTTP `200` từ endpoint nhận logout chưa đủ nếu mã chỉ ghi log rồi bỏ qua. Phải gọi tài nguyên bảo vệ bằng cookie phiên cũ để kiểm tra hiệu lực thực tế. Không giả định Keycloak tự retry vô hạn hoặc mọi ứng dụng đã nhận thông báo khi một endpoint tạm mất kết nối; đo và vận hành theo cơ chế triển khai thực tế.

## 12. Mở rộng: kiểm thử front-channel logout

Với client thực sự hỗ trợ front-channel logout, cấu hình URL tiếp nhận đúng giao thức. Endpoint đó cần hủy trạng thái ứng dụng theo thiết kế khi được browser tải, đồng thời kiểm tra các giá trị issuer/session khi được sử dụng.

Bộ thử cần có:

1. Logout bình thường, để trang logout hoàn tất đầy đủ.
2. Đóng browser sớm trong quá trình logout.
3. Browser bật chính sách hạn chế nội dung/cookie của bên thứ ba.
4. CSP, `frame-ancestors` hoặc header liên quan ngăn việc nhúng endpoint.
5. Tài nguyên bảo vệ được gọi lại sau thông báo.

Khi browser không thể tải iframe hoặc truyền ngữ cảnh cần thiết, phiên local có thể chưa bị kết thúc như mong muốn. Quan sát network, log phía ứng dụng và kết quả tài nguyên; một iframe HTTP `200` không chứng minh đúng phiên đã bị hủy.

Không nới lỏng CSP trên toàn hệ thống chỉ để ca thử chuyển xanh. Điều chỉnh thiết kế và phạm vi tin cậy cần thiết. Tham khảo [OpenID Connect Front-Channel Logout](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

## 13. Tình huống có IdP ngoài hoặc SAML

Nếu Keycloak dùng IdP ngoài, logout ở realm ứng dụng và logout ở IdP là hai trạng thái cần quan sát riêng. Sau logout, người dùng có thể đăng nhập lại ngay nhờ phiên upstream còn sống. Đây có thể là một giao dịch SSO mới, không phải phiên Keycloak cũ chưa bị hủy.

Để phân biệt, ghi lại thời điểm và định danh phiên phù hợp trước/sau, quan sát một yêu cầu authorization mới và kiểm tra cấu hình logout tới IdP. Không chỉ dựa vào việc browser có hỏi mật khẩu hay không.

Nếu tập ứng dụng có cả SAML service provider, thêm ca riêng cho SAML Single Logout và phiên local của service provider. Kết quả logout của hai client OIDC không chứng minh SAML SLO đã hoạt động. Chứng thư, endpoint, binding và mức hỗ trợ của từng SP/IdP đều phải nằm trong phạm vi thử tương ứng.

Offline access cũng cần ca riêng. Không yêu cầu scope `offline_access` trong lab cơ bản; không suy ra mọi offline token đã bị thu hồi chỉ từ kết quả refresh của phiên trình duyệt thường.

## 14. Ghi bằng chứng và đo thời gian lan truyền

Với mỗi lần thử, ghi ít nhất:

- Browser/profile, phiên bản và chính sách cookie.
- Client tham gia và cơ chế logout đã bật.
- Phạm vi thao tác: local, phiên SSO hiện tại hay mọi phiên của một tài khoản.
- Thời điểm phát lệnh, thời điểm Keycloak xử lý và thời điểm ứng dụng phát hiện.
- Kết quả refresh và kết quả tài nguyên bằng hiện vật cũ.
- Thời điểm hết hạn access token liên quan.
- Thành phần chưa kiểm tra được hoặc bị lỗi trước khi tới nhánh cần thử.

Mẫu báo cáo:

```yaml
testId: L02
clients: [logout-app-a, logout-app-b]
mechanism: rp-initiated-logout
sessionMonitor: false
scope: current-sso-session
keycloakSessionEnded: true
appBForcedRefresh: rejected
appBLocalStateCleared: true
capturedTokenBeforeExpiry: accepted
capturedTokenAfterExpiry: rejected
apiValidationMode: local-jwt
result: PASS_FOR_DECLARED_LAB_CONTRACT
```

Mẫu này mô tả hợp đồng của lab. Nếu yêu cầu sản phẩm là thu hồi API tức thời, cùng quan sát `capturedTokenBeforeExpiry: accepted` phải dẫn tới kết luận chưa đạt yêu cầu đó.

Dùng alias cho người dùng/phiên khi chia sẻ bằng chứng. Không lưu JWT, refresh token, logout token nguyên bản, cookie hoặc secret vào báo cáo. Có thể dùng mã ca và correlation ID an toàn để nối log giữa các thành phần.

## 15. Ma trận hoàn thành

| Kiểm tra | Câu hỏi quyết định |
| --- | --- |
| Local logout | Đã chứng minh xóa local khác với kết thúc SSO? |
| Logout từ A | Phiên Keycloak đúng phạm vi đã kết thúc? |
| Ứng dụng B | B phát hiện bằng cơ chế nào và sau bao lâu? |
| Refresh | Đã cưỡng bức một lần refresh thực sự, thay vì kiểm tra token còn hạn? |
| Access token cũ | API thực sự chấp nhận/từ chối khi nào? |
| Nhiều profile | Đã phân biệt phiên hiện tại với mọi phiên của tài khoản? |
| Người dùng khác | Có giữ đúng ranh giới tác động? |
| Browser hạn chế iframe | Có ghi rõ giới hạn hỗ trợ và cơ chế thay thế? |
| Backend nếu có | Phiên server bị hủy, cookie cũ không còn truy cập được? |
| SAML/IdP ngoài nếu có | Có ca riêng, thay vì suy luận từ kết quả OIDC? |

Bàn giao cấu hình client, mã lab, phiên bản dependency và bảng kết quả đã loại bỏ dữ liệu nhạy cảm. Phần front-channel, backchannel, SAML hoặc IdP ngoài chỉ được ghi là đã kiểm thử khi đã có thành phần phù hợp và đã chạy các ca tương ứng.

Kết thúc bằng việc xóa token thử đang giữ, đóng các browser context thử, dừng ba tiến trình lab và xử lý client/tài khoản thử theo quy định môi trường. Nếu đã rút ngắn thời hạn token trong realm dùng chung, khôi phục cấu hình đã được duyệt và ghi lại thay đổi.
