# Xây dựng realm cho ứng dụng web và một API

Bài thực hành này xây dựng một hệ thống nhỏ gồm Keycloak, ứng dụng web chạy trong trình duyệt và một API quản lý đơn hàng. Người dùng đăng nhập ở Keycloak; ứng dụng web nhận access token qua Authorization Code kết hợp PKCE; API tự xác minh token rồi kiểm tra quyền cho từng tài nguyên.

Mục tiêu không chỉ là nhìn thấy màn hình đăng nhập thành công. Khi hoàn thành, bạn phải chứng minh được API từ chối yêu cầu thiếu token, token không dành cho API và người dùng không có role cần thiết. Ví dụ sử dụng JavaScript để có thể chạy độc lập, không phụ thuộc Java hoặc Spring Security.

## 1. Kiến trúc và kết quả cần đạt

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Web SPA :3000
    participant K as Keycloak :8080
    participant A as Orders API :4000
    U->>W: Mở ứng dụng và chọn đăng nhập
    W->>K: Authorization request + code challenge
    K->>U: Xác thực người dùng
    K-->>W: Authorization code qua redirect URI
    W->>K: Đổi code + code verifier
    K-->>W: Access token, ID token, refresh token theo cấu hình
    W->>A: Bearer access token
    A->>K: Lấy discovery/JWKS theo cấu hình tin cậy
    A->>A: Kiểm tra chữ ký, issuer, audience, thời gian và role
    A-->>W: Dữ liệu hoặc 401/403
```

JWKS được thư viện kiểm tra token tải và lưu đệm khi cần; API không nhất thiết gọi Keycloak trong mọi yêu cầu. Luồng này cũng không truyền mật khẩu người dùng qua ứng dụng web hoặc API.

Các địa chỉ sử dụng nhất quán trong bài:

| Thành phần | Địa chỉ hoặc định danh |
|---|---|
| Keycloak | `http://127.0.0.1:8080` |
| Realm | `web-api-lab` |
| Issuer | `http://127.0.0.1:8080/realms/web-api-lab` |
| Public client của web | `web-portal` |
| Client đại diện API | `orders-api` |
| Web | `http://127.0.0.1:3000/` |
| API | `http://127.0.0.1:4000` |
| Quyền đọc | Client role `orders-api:orders-read` |
| Quyền quản trị mẫu | Client role `orders-api:orders-admin` |

Đây là môi trường trên máy cá nhân, dùng HTTP và `start-dev`. Khi chuyển sang môi trường dùng chung cần triển khai HTTPS, hostname cố định, lưu trữ và quản lý bí mật phù hợp. Không đưa cấu hình lab này trực tiếp lên một máy công khai.

## 2. Các quyết định thiết kế

### 2.1. Một realm riêng cho bài thực hành

Realm chứa người dùng, client, role, group và chính sách phiên của hệ thống. Không sử dụng `master` làm realm người dùng của ứng dụng. `master` phục vụ quản trị nền tảng; realm ứng dụng giúp tách cấu hình và dữ liệu danh tính theo phạm vi học tập.

Một realm riêng không tự tạo ra phân quyền nghiệp vụ giữa các tenant trong API. Nếu hệ thống có dữ liệu của nhiều tổ chức, API vẫn phải kiểm tra người dùng có được truy cập tổ chức và đối tượng cụ thể hay không.

### 2.2. Web là public client

Mã JavaScript được tải xuống trình duyệt nên không thể giữ client secret. Client `web-portal` dùng Authorization Code với PKCE `S256`, có redirect URI chính xác và tắt các luồng không sử dụng.

PKCE bảo vệ việc đổi authorization code khi code bị chặn trên đường về ứng dụng. PKCE không thay thế xác thực người dùng, không chống mọi hình thức XSS và không cho phép cấu hình redirect URI tùy ý.

### 2.3. API là resource server

API nhận access token, không dùng ID token làm vé truy cập. Nó kiểm tra token được phát hành bởi đúng realm và có audience `orders-api`, sau đó mới xét role.

Client `orders-api` ở Keycloak cung cấp định danh audience và nơi định nghĩa client role. Trong bài này API không chủ động xin token hoặc gọi Admin REST API nên không cần client secret để kiểm tra chữ ký JWT. Nếu sau này API cần xác thực tới token endpoint, đó là một nhu cầu khác và phải thiết kế luồng client authentication riêng.

### 2.4. Authentication và authorization là hai bước

- Authentication: token có hợp lệ và được chấp nhận cho API này không?
- Authorization: danh tính trong token có quyền thực hiện thao tác được yêu cầu không?

Token hợp lệ nhưng thiếu role dẫn tới `403`. Token thiếu, hết hạn, sai issuer, sai audience hoặc chữ ký không hợp lệ dẫn tới `401`. Giao diện có thể ẩn nút nhưng quyết định cuối cùng luôn ở API.

## 3. Chuẩn bị môi trường

Bạn cần Docker có Compose, Node.js thuộc nhánh LTS phù hợp với các phiên bản gói đã chọn và một trình duyệt hiện đại. Chọn một phiên bản Keycloak cụ thể đã kiểm thử; không dùng tag thay đổi như `latest` cho môi trường cần tái lập.

Cấu trúc dự án sẽ tạo:

```text
keycloak-web-api-lab/
  compose.yml
  .env
  api/
    package.json
    package-lock.json
    server.mjs
  web/
    package.json
    package-lock.json
    index.html
    main.js
```

Các đoạn dưới đây là nội dung để bạn tạo trong dự án thực hành. Không lưu `.env`, thông tin quản trị hoặc token vào kho mã công khai. Ghi lại phiên bản Keycloak, Node.js và các gói sau khi hoàn tất để lần chạy sau dùng cùng cấu hình và lockfile.

### 3.1. Chạy Keycloak cục bộ

Tạo `compose.yml`:

```yaml
services:
  keycloak:
    image: quay.io/keycloak/keycloak:${KEYCLOAK_VERSION:?can_chon_phien_ban_cu_the}
    command: ["start-dev"]
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: lab-admin
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_BOOTSTRAP_PASSWORD:?can_dat_mat_khau_lab}
    ports:
      - "127.0.0.1:8080:8080"
```

Tạo `.env` với hai giá trị thực do bạn chọn:

```dotenv
KEYCLOAK_VERSION=THAY_BANG_PHIEN_BAN_DA_KIEM_THU
KEYCLOAK_BOOTSTRAP_PASSWORD=THAY_BANG_MAT_KHAU_NGAU_NHIEN_CUA_LAB
```

Không chạy nguyên các giá trị giữ chỗ. Ví dụ trên giả định phiên bản đã chọn hỗ trợ các biến `KC_BOOTSTRAP_ADMIN_*`; nếu dùng phiên bản khác, đối chiếu cơ chế bootstrap của đúng phiên bản. Những biến này phục vụ khởi tạo quản trị ban đầu, không phải cách đặt lại mật khẩu cho một cài đặt đã tồn tại.

Khởi động từ thư mục gốc dự án:

```powershell
docker compose up -d
```

Mở `http://127.0.0.1:8080`, vào Admin Console và đăng nhập bằng quản trị viên bootstrap. Dữ liệu trong cấu hình tối giản này không được quản lý như một triển khai production; việc thay thế hoặc xóa container có thể làm mất trạng thái lab.

Không đổi qua lại giữa `localhost` và `127.0.0.1` trong bài. Chúng có thể trỏ tới cùng máy nhưng là các origin và tên issuer khác nhau.

## 4. Tạo realm và hai client

Tên mục giao diện có thể khác giữa các phiên bản; điều cần đối chiếu là cấu hình hiệu lực.

### 4.1. Realm `web-api-lab`

Tạo realm tên `web-api-lab`, rồi kiểm tra realm hiện tại trước mỗi nhóm thao tác tiếp theo. Để lab dễ kiểm tra, chưa bật đăng ký công khai và chưa kết nối IdP hoặc user federation bên ngoài.

Trong cấu hình token của realm, chọn thời gian sống access token đủ ngắn để quan sát được hành vi hết hạn, chẳng hạn vài phút. Ghi lại giá trị thực; việc chọn một con số trong lab không tạo ra chính sách phù hợp cho mọi ứng dụng production.

Giữ thuật toán ký access token là `RS256` để khớp với API mẫu. Nếu thay đổi thuật toán, phải thay đổi và kiểm tra chính sách xác minh ở API cùng lúc.

### 4.2. Public client `web-portal`

Tạo một OpenID Connect client và đặt:

| Thuộc tính | Giá trị cho lab |
|---|---|
| Client ID | `web-portal` |
| Client authentication | Tắt |
| Standard flow | Bật |
| Implicit flow | Tắt |
| Direct access grants | Tắt |
| Service account | Không sử dụng |
| Authorization services | Không sử dụng trong bài |
| Valid redirect URIs | `http://127.0.0.1:3000/` |
| Valid post logout redirect URIs | `http://127.0.0.1:3000/` |
| Web origins | `http://127.0.0.1:3000` |
| PKCE code challenge method | Bắt buộc `S256` nếu phiên bản có thiết lập tương ứng |

Đặt PKCE ở phía Keycloak giúp từ chối authorization request thiếu điều kiện này; mã web cũng sẽ chủ động yêu cầu `S256`.

Redirect URI là địa chỉ nhận kết quả đăng nhập. Web origin là nguồn trình duyệt được phép gọi các endpoint của Keycloak theo CORS. Hai thiết lập liên quan nhưng không thay thế nhau. Không dùng `*` để che lỗi cấu hình.

### 4.3. Client `orders-api`

Tạo OpenID Connect client `orders-api`. Với client chỉ đại diện tài nguyên trong bài, tắt Standard flow, Implicit flow và Direct access grants; không bật service account. Client authentication không được dùng để xác minh JWT ở API mẫu và không có secret nào cần truyền cho web.

Tạo hai client role trong `orders-api`:

```text
orders-read
orders-admin
```

Không tạo chúng dưới dạng realm role trong bài này. Định nghĩa client role giúp nơi sử dụng quyền và vị trí claim trong token rõ ràng.

## 5. Tạo nhóm và người dùng kiểm thử

Tạo các group sau rồi gán client role từ `orders-api`:

| Group | Role được gán |
|---|---|
| `order-readers` | `orders-read` |
| `order-managers` | `orders-read`, `orders-admin` |

Bài này gán hai role trực tiếp cho group quản lý để dễ quan sát. Không cần tạo composite role. Nếu chọn dùng composite, phải kiểm tra quyền hiệu lực và ghi lại quan hệ kế thừa.

Tạo ba người dùng cục bộ:

| Người dùng | Group | Mục đích |
|---|---|---|
| `alice` | `order-readers` | Được đọc nhưng không quản trị |
| `bob` | Không thuộc hai group trên | Xác thực được nhưng không có quyền API |
| `carol` | `order-managers` | Được đọc và quản trị |

Đặt mật khẩu riêng cho từng người dùng bằng giao diện quản trị. Trong lab có thể đặt mật khẩu không tạm thời để tập trung vào luồng OIDC; khi xây dựng môi trường thật, áp dụng chính sách cấp credential và required action của tổ chức.

Không gán role quản trị Keycloak cho ba người dùng. `orders-admin` là quyền nghiệp vụ của API, không phải quyền vào Admin Console.

## 6. Định nghĩa hợp đồng access token

Token cần mang hai loại thông tin độc lập:

1. Audience chứng minh token dành cho `orders-api`.
2. Role chứng minh quyền của người dùng tại API đó.

### 6.1. Giới hạn role scope của web client

Trong client scope dành riêng của `web-portal`, tìm phần scope của role và tắt `Full Scope Allowed`. Thêm role scope mapping cho hai client role `orders-read` và `orders-admin` thuộc `orders-api`.

Nếu dùng một client scope dùng chung thay cho scope dành riêng, cần gắn scope đó đúng vào `web-portal` và kiểm tra nó được áp dụng mặc định hoặc được yêu cầu đúng cách. Trong bài này dùng scope dành riêng để giảm số cấu hình cần phối hợp.

Role scope mapping không cấp role cho người dùng. Nó giới hạn những role được phép xuất hiện trong token của client. Quyền thực tế vẫn xuất phát từ mapping của người dùng hoặc group.

Có thể hình dung gần đúng:

```text
Role được đưa vào token
  = role hiệu lực của người dùng
    giao với role được các scope hiệu lực của client cho phép
```

Composite role và các client scope khác có thể mở rộng tập hiệu lực, nên phải xem cấu hình đầy đủ. Tắt `Full Scope Allowed` rồi bỏ qua các scope khác không đủ để chứng minh token chỉ có hai role mong muốn.

### 6.2. Đảm bảo mapper client role hoạt động

Kiểm tra `web-portal` được gắn client scope `roles` mặc định của realm và mapper client role đưa thông tin vào access token. Với cấu hình chuẩn thường dùng, claim cần có dạng:

```json
{
  "resource_access": {
    "orders-api": {
      "roles": ["orders-read"]
    }
  }
}
```

Không cần tạo thêm một mapper trùng tên nếu mapper chuẩn đã tạo đúng claim. Nếu realm được tùy biến và không còn mapper chuẩn, cấu hình mapper client role tương đương và xác minh đường dẫn claim thực tế.

Đối với `bob`, việc không xuất hiện `resource_access.orders-api` là bình thường. API phải coi thiếu claim là không có quyền, không phát sinh quyền mặc định.

### 6.3. Thêm audience rõ ràng cho API

Trong scope dành riêng của `web-portal`, tạo mapper loại Audience:

| Thuộc tính | Giá trị |
|---|---|
| Name | `orders-api-audience` |
| Included Client Audience | `orders-api` |
| Add to access token | Bật |
| Add to ID token | Tắt |

Nếu phiên bản có thêm tùy chọn dành cho loại token khác, chỉ bật loại cần cho thiết kế này. Bài không sử dụng lightweight access token.

Mapper audience cố định giúp token của `bob` cũng có audience API nhưng không có role. Nhờ vậy có thể kiểm tra rõ trường hợp token hợp lệ dẫn tới `403`, thay vì nhầm với lỗi audience.

Một số cấu hình có mapper tự suy ra audience từ role. Không dựa vào hành vi suy ra đó trong bài; kiểm tra token thực tế và tránh coi audience là quyền truy cập. Một token có `aud: orders-api` vẫn có thể không có `orders-read`.

### 6.4. Hình dạng token mong đợi

Đây là payload minh họa đã rút gọn, không phải token thật hoặc dữ liệu để ký:

```json
{
  "iss": "http://127.0.0.1:8080/realms/web-api-lab",
  "aud": "orders-api",
  "sub": "identifier-of-alice",
  "azp": "web-portal",
  "iat": 1796031000,
  "exp": 1796031300,
  "resource_access": {
    "orders-api": {
      "roles": ["orders-read"]
    }
  }
}
```

`aud` có thể là chuỗi hoặc mảng chứa nhiều audience. Thư viện xác minh phải hỗ trợ cả hai, thay vì so sánh chuỗi thủ công. `sub` là định danh người dùng; không dùng tên hiển thị làm khóa danh tính ổn định.

Có thể dùng chức năng đánh giá client scope của Keycloak để kiểm tra claim dự kiến theo người dùng. Token thật sau một lần đăng nhập mới vẫn là bằng chứng cuối cùng cho đường đi đang kiểm thử. Không dán token thật vào trang giải mã JWT công khai.

## 7. Xây dựng API xác minh token

Tạo thư mục `api`, khởi tạo dự án và cài các gói:

```powershell
npm init -y
npm install express cors jose
```

Lưu lockfile được tạo. Khi tái lập môi trường từ lockfile đã kiểm thử, dùng `npm ci`. API dùng Express cho HTTP, `cors` cho CORS và `jose` để xác minh JWT; không tự viết kiểm tra chữ ký.

Tạo `server.mjs`:

```javascript
import express from 'express';
import cors from 'cors';
import { createRemoteJWKSet, jwtVerify } from 'jose';

const ISSUER = 'http://127.0.0.1:8080/realms/web-api-lab';
const AUDIENCE = 'orders-api';
const WEB_CLIENT = 'web-portal';
const WEB_ORIGIN = 'http://127.0.0.1:3000';

// Endpoint được cấu hình từ realm tin cậy, không lấy từ token gửi vào.
const jwks = createRemoteJWKSet(
  new URL(`${ISSUER}/protocol/openid-connect/certs`)
);

const app = express();
app.disable('x-powered-by');
app.use(cors({
  origin: WEB_ORIGIN,
  methods: ['GET'],
  allowedHeaders: ['Authorization'],
  credentials: false
}));
app.use((req, res, next) => {
  res.set('Cache-Control', 'no-store');
  next();
});

async function authenticate(req, res, next) {
  const authorization = req.get('authorization') ?? '';
  const match = /^Bearer\s+(\S+)$/i.exec(authorization);

  if (!match) {
    res.set('WWW-Authenticate', 'Bearer realm="orders-api"');
    return res.status(401).json({ error: 'authentication_required' });
  }

  try {
    const { payload } = await jwtVerify(match[1], jwks, {
      issuer: ISSUER,
      audience: AUDIENCE,
      algorithms: ['RS256'],
      requiredClaims: ['sub', 'iat', 'exp'],
      clockTolerance: 5
    });

    // Chính sách riêng của lab: chỉ web-portal được gọi API này.
    // Nếu bổ sung client khác, phải mở rộng allowlist có chủ đích.
    if (payload.azp !== WEB_CLIENT) {
      throw new Error('client_not_allowed');
    }

    const rawRoles = payload.resource_access?.[AUDIENCE]?.roles;
    const roles = Array.isArray(rawRoles)
      ? rawRoles.filter(role => typeof role === 'string')
      : [];

    req.identity = {
      subject: payload.sub,
      roles: new Set(roles)
    };
    return next();
  } catch {
    // Không trả token hoặc chi tiết lỗi mật mã cho phía gọi.
    res.set('WWW-Authenticate', 'Bearer error="invalid_token"');
    return res.status(401).json({ error: 'invalid_token' });
  }
}

function requireRole(role) {
  return (req, res, next) => {
    if (!req.identity.roles.has(role)) {
      return res.status(403).json({ error: 'insufficient_permissions' });
    }
    return next();
  };
}

app.get('/orders', authenticate, requireRole('orders-read'), (req, res) => {
  res.json({
    subject: req.identity.subject,
    orders: [
      { id: 'ORD-001', status: 'ready' },
      { id: 'ORD-002', status: 'processing' }
    ]
  });
});

app.get('/admin/report', authenticate, requireRole('orders-admin'), (req, res) => {
  res.json({
    subject: req.identity.subject,
    report: { orderCount: 2 }
  });
});

app.listen(4000, '127.0.0.1', () => {
  console.log('Orders API: http://127.0.0.1:4000');
});
```

Khởi chạy từ thư mục `api`:

```powershell
node server.mjs
```

Các điểm cần quan sát trong mã:

- Chỉ cho phép `RS256`, khớp cấu hình realm; không chọn thuật toán tùy theo dữ liệu token.
- `issuer` và `audience` được kiểm tra trong bước xác minh.
- `exp`, `iat`, `sub` là claim bắt buộc; thư viện xử lý hết hạn và `nbf` nếu có.
- `azp` là kiểm tra bổ sung theo hợp đồng của lab, không thay thế audience hoặc chữ ký.
- Vai trò được lấy từ `resource_access.orders-api.roles`, không lấy từ một trường do trình duyệt tự gửi.
- JWKS đến từ endpoint cố định; API không tải khóa từ URL tùy ý được ghi trong JWT.
- Access token và header `Authorization` không được ghi log.

Đây là API lab tối giản. Nhánh lỗi đang từ chối chung bằng `401`, kể cả khi việc tải JWKS gặp sự cố. Trong hệ thống thật cần phân biệt lỗi token với lỗi hạ tầng bằng log và chỉ số đã lọc bí mật, lựa chọn phản hồi vận hành phù hợp, nhưng luôn từ chối khi không xác minh được token.

Dữ liệu đơn hàng trong ví dụ là dữ liệu chung giả lập. Khi thêm `/orders/:id`, chỉ kiểm tra `orders-read` chưa đủ: còn phải kiểm tra quyền đối với đơn hàng hoặc tenant cụ thể.

## 8. Xây dựng ứng dụng web

Tạo thư mục `web`, khởi tạo và cài thư viện:

```powershell
npm init -y
npm install keycloak-js
npm install --save-dev vite
```

Tạo `index.html`:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Keycloak Web và API Lab</title>
  </head>
  <body>
    <main>
      <h1>Đơn hàng</h1>
      <p id="identity">Đang khởi tạo...</p>
      <button id="login" disabled>Đăng nhập</button>
      <button id="logout" disabled>Đăng xuất</button>
      <button id="orders" disabled>Đọc đơn hàng</button>
      <button id="report" disabled>Xem báo cáo quản trị</button>
      <pre id="result" aria-live="polite"></pre>
    </main>
    <script type="module" src="/main.js"></script>
  </body>
</html>
```

Tạo `main.js`:

```javascript
import Keycloak from 'keycloak-js';

const REDIRECT_URI = 'http://127.0.0.1:3000/';
const API_ORIGIN = 'http://127.0.0.1:4000';
const keycloak = new Keycloak({
  url: 'http://127.0.0.1:8080',
  realm: 'web-api-lab',
  clientId: 'web-portal'
});

const identity = document.querySelector('#identity');
const result = document.querySelector('#result');
const login = document.querySelector('#login');
const logout = document.querySelector('#logout');
const orders = document.querySelector('#orders');
const report = document.querySelector('#report');

function render() {
  const authenticated = Boolean(keycloak.authenticated);
  const name = keycloak.tokenParsed?.preferred_username ?? 'người dùng';
  identity.textContent = authenticated
    ? `Đã đăng nhập: ${name}`
    : 'Chưa đăng nhập';
  login.disabled = authenticated;
  logout.disabled = !authenticated;
  orders.disabled = !authenticated;
  report.disabled = !authenticated;
}

async function callApi(path) {
  result.textContent = 'Đang gọi API...';
  try {
    if (!keycloak.authenticated) {
      result.textContent = 'Cần đăng nhập trước.';
      return;
    }

    // Thử refresh nếu token sắp hết hạn; không tự xử lý password grant.
    await keycloak.updateToken(30);
    if (!keycloak.token) {
      throw new Error('missing_access_token');
    }

    const response = await fetch(`${API_ORIGIN}${path}`, {
      headers: { Authorization: `Bearer ${keycloak.token}` }
    });
    const body = await response.json();
    result.textContent = `HTTP ${response.status}\n${JSON.stringify(body, null, 2)}`;
  } catch {
    result.textContent = 'Không hoàn tất được yêu cầu. Kiểm tra phiên hoặc kết nối.';
  } finally {
    render();
  }
}

login.addEventListener('click', () => {
  keycloak.login({ redirectUri: REDIRECT_URI }).catch(() => {
    result.textContent = 'Không bắt đầu được đăng nhập.';
  });
});
logout.addEventListener('click', () => {
  keycloak.logout({ redirectUri: REDIRECT_URI }).catch(() => {
    result.textContent = 'Không hoàn tất được đăng xuất.';
  });
});
orders.addEventListener('click', () => callApi('/orders'));
report.addEventListener('click', () => callApi('/admin/report'));

try {
  await keycloak.init({
    flow: 'standard',
    pkceMethod: 'S256',
    checkLoginIframe: false,
    redirectUri: REDIRECT_URI
  });
  render();
} catch {
  identity.textContent = 'Không khởi tạo được đăng nhập.';
}
```

Khởi chạy từ thư mục `web`:

```powershell
npx vite --host 127.0.0.1 --port 3000 --strictPort
```

Mở chính xác `http://127.0.0.1:3000/`. Tùy chọn `--strictPort` tránh Vite tự chuyển sang cổng khác rồi gây lỗi redirect URI.

Ứng dụng không tự ghi token vào `localStorage` hoặc cookie do ứng dụng tạo; token được adapter giữ trong bộ nhớ. Tuy nhiên mã JavaScript đang chạy vẫn có thể truy cập token, nên cách này không loại bỏ rủi ro XSS. Với ứng dụng cần mức cô lập cao hơn, có thể thiết kế BFF giữ token ở phía máy chủ và bảo vệ phiên trình duyệt theo kiến trúc khác.

`checkLoginIframe: false` giúp lab không phụ thuộc iframe kiểm tra phiên giữa các origin. Nó cũng có nghĩa ứng dụng không dựa vào cơ chế đó để biết ngay khi phiên SSO thay đổi ở nơi khác. Việc refresh thất bại hoặc một lần điều hướng xác thực mới sẽ phản ánh trạng thái phiên theo luồng tương ứng.

Nút báo cáo không bị ẩn đối với `alice` và `bob` để bạn quan sát `403`. Trong sản phẩm thật có thể điều chỉnh giao diện theo quyền nhằm giúp người dùng, nhưng API vẫn phải kiểm tra độc lập.

## 9. Chạy kịch bản kiểm thử đầu cuối

### 9.1. Kiểm tra API khi chưa đăng nhập

Dùng terminal gọi trực tiếp:

```powershell
curl.exe -i http://127.0.0.1:4000/orders
```

Kết quả mong đợi là `401` với header `WWW-Authenticate` và không có dữ liệu đơn hàng. Điều này chứng minh API không dựa vào việc giao diện đã đăng nhập hay chưa.

### 9.2. Đăng nhập lần lượt với ba người dùng

Với từng người dùng, thực hiện đăng xuất trước khi chuyển tài khoản. Có thể dùng cửa sổ riêng tư độc lập nếu cần tránh nhầm phiên SSO.

| Danh tính | `/orders` | `/admin/report` | Ý nghĩa |
|---|---:|---:|---|
| Không có token | 401 | 401 | Chưa xác thực |
| `alice` | 200 | 403 | Có quyền đọc, không có quyền quản trị |
| `bob` | 403 | 403 | Token đúng API nhưng không có role |
| `carol` | 200 | 200 | Có cả hai role nghiệp vụ |

Đây là kết quả kỳ vọng để bạn đối chiếu khi chạy bài, không phải báo cáo rằng môi trường của bạn đã được kiểm thử.

### 9.3. Quan sát luồng OIDC trong trình duyệt

Trong công cụ mạng của trình duyệt, xác nhận authorization request có `response_type=code`, `code_challenge` và `code_challenge_method=S256`. Sau khi xác thực, trình duyệt quay về redirect URI đã đăng ký và adapter đổi code ở token endpoint.

Không bật Implicit flow hoặc Direct access grants để chữa lỗi luồng. Nếu xuất hiện lỗi PKCE, kiểm tra cấu hình client, phiên bản adapter và việc sử dụng origin nhất quán.

Không xuất bản HAR nguyên vẹn: tệp này có thể chứa code, token, cookie hoặc thông tin người dùng. Nếu dùng làm bằng chứng bài thực hành, phải lọc bí mật trước.

### 9.4. Kiểm tra các token không được chấp nhận

Bổ sung các trường hợp sau theo khả năng của môi trường:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Header bearer có chuỗi không phải JWT hợp lệ | 401 |
| Token bị sửa một ký tự | 401 |
| Access token đã hết hạn, không thay bằng token mới | 401 |
| Token phát hành từ realm khác | 401 |
| Token có chữ ký hợp lệ nhưng không chứa audience `orders-api` | 401 |
| ID token của `web-portal` trong cấu hình bài này | 401 vì không dành cho API |

Để thử sai audience, có thể tạo public client kiểm thử riêng không được gắn audience `orders-api`, rồi lấy token bằng Authorization Code với PKCE. API lab còn kiểm tra `azp`, nên token của client đó có thể bị từ chối ở cả chính sách client và audience; đây là kiểm tra tổng hợp, không chứng minh riêng từng điều kiện. Nếu muốn kiểm tra riêng audience trong bộ kiểm thử chuyên sâu, cần dựng fixture có chữ ký tin cậy và chỉ thay điều kiện đó.

Không tắt kiểm tra chữ ký hoặc cho phép một token tự tạo không hợp lệ chỉ để quan sát kiểm tra role. Không bật password grant nhằm lấy token cho các trường hợp thử này.

### 9.5. Thay đổi quyền và cấp token mới

Gỡ `alice` khỏi `order-readers`, rồi đăng xuất và đăng nhập lại trước khi kiểm tra `/orders`. Kết quả mong đợi chuyển sang `403`. Sau đó thêm lại group và lặp lại bằng phiên mới, kết quả trở về `200`.

JWT đã phát hành có thể còn chứa role cũ đến khi hết hạn. Thay đổi mapping không sửa nội dung token đang tồn tại. Việc trình duyệt refresh hoặc đăng nhập lại tạo ra token mới là một yếu tố khác với thao tác sửa role trên Keycloak.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng | Kiểm tra ưu tiên |
|---|---|
| Keycloak từ chối redirect URI | URL có đúng giao thức, địa chỉ, cổng và dấu `/` cuối không; Vite có đổi cổng không |
| Mở web được nhưng login lỗi PKCE | Standard flow, yêu cầu `S256`, adapter và origin của trang |
| API trả 401 cho mọi người | `iss`, `aud`, thuật toán, thời gian hệ thống và khả năng lấy JWKS |
| Token có `aud` khác dự kiến | Mapper audience có ở scope hiệu lực và được bật cho access token không |
| `alice` nhận 403 ở `/orders` | Group mapping, role scope mapping, mapper roles và token mới |
| `bob` lại đọc được đơn hàng | Role thừa từ group/composite/default role hoặc kiểm tra API bị bỏ qua |
| Trình duyệt báo CORS | Cấu hình API và Keycloak là hai nơi riêng; kiểm tra origin chính xác và preflight |
| Curl thành công nhưng trình duyệt lỗi | Chính sách CORS hoặc vấn đề kết nối của trình duyệt; chưa đủ kết luận token sai |
| Đăng xuất rồi token cũ vẫn dùng được | Kiểu xác minh JWT cục bộ, thời gian sống token và cơ chế thu hồi thực tế |
| Chỉ đổi `localhost` là lỗi issuer | Ứng dụng và API đang sử dụng tên issuer khác nhau |

CORS không phải cơ chế xác thực API. Client ngoài trình duyệt vẫn có thể gửi yêu cầu trực tiếp, nên API phải kiểm tra token và role cho mọi yêu cầu được bảo vệ.

API chỉ dùng JWKS và xác minh cục bộ không hỏi trạng thái phiên trên mỗi request. Đăng xuất SSO không bảo đảm access token đã ký bị từ chối tức thời trước `exp`. Nếu yêu cầu nghiệp vụ cần thu hồi gần tức thời, cần thiết kế thêm cơ chế kiểm tra trạng thái hoặc kiểm soát phiên phù hợp, cùng chính sách token có thời hạn tương ứng.

## 11. Điều kiện hoàn thành và bằng chứng

Bài thực hành hoàn thành khi bạn có thể trình bày và kiểm chứng các kết quả sau:

- Realm ứng dụng riêng, không sử dụng `master` cho đăng nhập nghiệp vụ.
- Public client không có secret và chỉ sử dụng Authorization Code với PKCE.
- Redirect URI, post logout redirect URI và web origin được giới hạn chính xác.
- Client role nằm đúng trong `orders-api`; group phân phối quyền cho người dùng.
- Access token có audience API và claim role đúng; người dùng không được tự sinh role từ phía web.
- API xác minh chữ ký, issuer, audience, thời gian và chính sách client trước khi kiểm tra role.
- Ma trận `401`, `403`, `200` hoạt động như mong đợi.
- Token, mật khẩu và thông tin quản trị không nằm trong mã nguồn hoặc bằng chứng chia sẻ.

Bộ bằng chứng gọn có thể gồm sơ đồ kiến trúc, phiên bản và lockfile, ảnh cấu hình client đã lọc bí mật, kết quả từng dòng trong ma trận kiểm thử và giải thích vì sao `bob` nhận `403`. Nếu xuất realm để tái lập, phải xem xét dữ liệu nhạy cảm và phạm vi export trước khi đưa vào kho mã.

Sau khi kết thúc, dừng các tiến trình Node/Vite và dừng môi trường lab:

```powershell
docker compose down
```

Lệnh dừng không phải bằng chứng đã xóa mọi bản sao của mật khẩu hoặc token trong lịch sử, log hoặc tệp cục bộ. Xử lý các dữ liệu thử còn lại theo cách bạn đã tạo và lưu chúng.

Qua hệ thống này, bạn đã nối được cấu hình danh tính ở Keycloak với hành vi bảo vệ tài nguyên thực tế: realm tổ chức miền danh tính, client định nghĩa bên tham gia, audience chỉ ra nơi token được sử dụng và role quyết định thao tác được phép tại API.