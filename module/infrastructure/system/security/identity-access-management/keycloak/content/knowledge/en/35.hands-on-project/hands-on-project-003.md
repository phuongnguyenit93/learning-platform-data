# Triển khai Authorization Code cùng PKCE bằng client trung lập nền tảng

## Mục tiêu thực hành

Trong bài này, bạn xây dựng một client dòng lệnh đăng nhập qua Keycloak bằng OpenID Connect Authorization Code và PKCE `S256`. Người dùng nhập thông tin xác thực trong trình duyệt tại Keycloak. Client nhận authorization code qua một địa chỉ loopback, đổi code lấy token rồi xác minh danh tính.

Client minh họa dùng Node.js để có thể chạy trên Windows, Linux và macOS. Các thông điệp được tạo bằng HTTP, URL và các primitive mật mã thông dụng, không dùng adapter Keycloak hay framework web. Vì vậy, bạn có thể chuyển cùng cách triển khai sang ngôn ngữ khác bằng cách giữ nguyên hợp đồng giao thức. Thư viện `jose` chỉ hỗ trợ kiểm tra chữ ký và claim JWT, giúp tránh tự viết thuật toán xác minh chữ ký.

Sau khi hoàn tất, bạn cần chứng minh được:

- Client công khai đăng nhập thành công mà không chứa client secret.
- `code_verifier` được tạo riêng cho từng giao dịch và chỉ gửi tới token endpoint.
- Keycloak bắt buộc PKCE `S256`, kể cả khi client cố tình bỏ tham số PKCE.
- Client từ chối callback sai `state` và ID token sai `nonce`.
- Client xác minh chữ ký, issuer, audience và thời hạn ID token trước khi sử dụng danh tính.
- Authorization code đã dùng không thể đổi lấy token lần nữa.

Bài thực hành dành cho một realm thử nghiệm và tài khoản thử. Các phần về ứng dụng, token và danh tính áp dụng chung, không phụ thuộc Java hay Spring Security.

## 1. Kiến trúc và ranh giới của client

Mô hình gồm ba thành phần:

| Thành phần | Vai trò |
| --- | --- |
| Keycloak | Authorization Server và OpenID Provider; thực hiện đăng nhập, phát code và token |
| Trình duyệt hệ thống | Hiển thị trang đăng nhập, đi theo các bước chuyển hướng |
| Client dòng lệnh | Giữ trạng thái giao dịch, mở listener loopback, đổi code và xác minh ID token |

```mermaid
sequenceDiagram
    participant C as Client dòng lệnh
    participant B as Trình duyệt
    participant K as Keycloak
    C->>C: Sinh verifier, challenge, state, nonce
    C->>C: Lắng nghe tại 127.0.0.1:8400
    C->>B: In URL đăng nhập để người dùng mở
    B->>K: Authorization request với challenge S256
    K->>B: Đăng nhập và các bước MFA nếu có
    K->>B: Chuyển hướng với code và state
    B->>C: Callback loopback
    C->>C: Kiểm tra state và issuer phản hồi nếu được hỗ trợ
    C->>K: POST code + verifier + redirect_uri
    K->>K: Kiểm tra code, client và PKCE
    K-->>C: Token response
    C->>K: Lấy khóa công khai từ JWKS
    C->>C: Xác minh ID token và nonce
    C->>K: Gọi UserInfo bằng access token
    K-->>C: Thông tin người dùng
    C->>C: Đối chiếu sub, in kết quả tối thiểu
```

Callback dùng `http://127.0.0.1:8400/callback` vì listener chỉ chạy trên loopback cùng thiết bị. Đây là kiểu redirect phù hợp cho ứng dụng native theo [RFC 8252](https://datatracker.ietf.org/doc/rfc8252/). Ngoại lệ HTTP của loopback không cho phép gửi code hoặc token qua HTTP trên mạng thật. Khi dùng Keycloak từ xa, issuer và các endpoint của nó phải dùng HTTPS.

Mẫu này xử lý một giao dịch rồi kết thúc. Nó không tạo website có phiên người dùng, không lưu refresh token dài hạn và không triển khai một resource server. Đó là phạm vi đủ để quan sát trọn luồng Authorization Code cùng PKCE.

## 2. Phân biệt PKCE, state và nonce

Ba giá trị này có vai trò khác nhau:

| Giá trị | Sinh ở đâu? | Gửi tới đâu? | Kiểm tra ở đâu? |
| --- | --- | --- | --- |
| `code_verifier` | Client, bằng bộ sinh số ngẫu nhiên mật mã | Token endpoint | Keycloak tính lại challenge và đối chiếu |
| `code_challenge` | Client, dẫn xuất từ verifier | Authorization endpoint | Keycloak gắn với code của giao dịch |
| `state` | Client, riêng cho giao dịch | Authorization request và callback | Client đối chiếu với trạng thái đang chờ |
| `nonce` | Client, riêng cho giao dịch OIDC | Authorization request và ID token | Client đối chiếu trong ID token đã xác minh |

Công thức của phương thức `S256`:

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

Theo [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html), verifier dài từ 43 đến 128 ký tự thuộc tập ký tự được cho phép. Sinh 32 byte ngẫu nhiên rồi mã hóa base64url không padding tạo ra một verifier 43 ký tự. Challenge đi qua trình duyệt; verifier cần được giữ tại client cho tới lúc đổi code.

PKCE bảo vệ việc đổi authorization code bằng cách yêu cầu bên đổi code có verifier tương ứng. Nó không biến public client thành confidential client, không thay thế TLS và không ngăn mọi hậu quả khi máy chạy client bị xâm nhập. `client_id` là định danh công khai, không phải mật khẩu của ứng dụng.

Trong mẫu này, `state` là cơ chế gắn callback với giao dịch đang mở. `nonce` gắn ID token với giao dịch OIDC. Không dùng một giá trị cố định cho mọi lần đăng nhập và không lấy verifier để thay cho cả hai giá trị còn lại.

## 3. Chuẩn bị Keycloak

### 3.1. Điều kiện đầu vào

Bạn cần:

- Một instance Keycloak dành cho học tập đã hoạt động.
- Quyền quản trị một realm thử nghiệm.
- Trình duyệt và client dòng lệnh chạy trên cùng máy.
- Node.js hiện đại tương thích với phiên bản `jose` được cài; ví dụ Node.js 22.12 trở lên trong nhánh 22 hoặc một nhánh mới hơn còn được hỗ trợ.
- Cổng loopback `8400` còn trống.

Không cần cài ứng dụng mẫu bằng một framework. Cũng không cần bật Direct Access Grants để làm bài này: tài khoản người dùng đăng nhập tại trang Keycloak.

Các giá trị thống nhất trong bài:

```text
Realm:        pkce-lab
Client ID:    platform-neutral-pkce
Issuer local: http://127.0.0.1:8080/realms/pkce-lab
Redirect URI: http://127.0.0.1:8400/callback
```

Nếu Keycloak của bạn được công bố tại URL khác, lấy issuer chính xác từ cấu hình đã được quản trị viên duyệt. `localhost` và `127.0.0.1` là hai hostname khác nhau; không thay thế tùy ý giữa các bước.

### 3.2. Tạo public client

Trong realm `pkce-lab`, tạo client OIDC `platform-neutral-pkce`. Tên tab và vị trí trường có thể thay đổi giữa các phiên bản, nhưng trạng thái mong muốn là:

| Cấu hình | Giá trị cho bài thực hành |
| --- | --- |
| Client type/protocol | OpenID Connect |
| Client authentication | Off, tương ứng public client |
| Standard Flow | On |
| Implicit Flow | Off |
| Direct Access Grants | Off |
| Valid Redirect URIs | Chính xác `http://127.0.0.1:8400/callback` |
| Web Origins | Để trống cho client dòng lệnh này |
| PKCE method / Proof Key for Code Exchange Code Challenge Method | `S256` |
| ID token signature algorithm | `RS256`, phù hợp hồ sơ kiểm tra của mã mẫu |

Client này không gọi token endpoint bằng JavaScript trong trình duyệt, nên không cần mở CORS bằng Web Origins `*`. Không đặt wildcard cho redirect chỉ để tránh lỗi callback.

Đặc biệt, phân biệt “client có gửi PKCE” với “server bắt buộc PKCE”. Trường PKCE để trống có thể cho phép một yêu cầu không dùng PKCE. Để đạt mục tiêu bài, cấu hình client phải yêu cầu `S256`. Ý nghĩa tùy chọn này được mô tả trong [tài liệu cấu hình OIDC client của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/clients/oidc/con-basic-settings.adoc).

Tạo một tài khoản thử, chẳng hạn `learner01`, và đặt thông tin xác thực theo chính sách của realm. Bạn có thể bật MFA qua authentication flow đã có; client sẽ đi qua flow trình duyệt đó mà không cần nhận mật khẩu hay OTP.

### 3.3. Kiểm tra discovery

Endpoint discovery có dạng:

```text
{issuer}/.well-known/openid-configuration
```

Nó cung cấp authorization endpoint, token endpoint, JWKS URI và các metadata liên quan. Keycloak công bố các endpoint này theo [hướng dẫn OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

Trong mã mẫu, issuer được cấu hình trước và phải khớp chính xác metadata. Các endpoint tiếp tục phải thuộc các URL Keycloak dự kiến dưới issuer đó. Việc ghim các URL này làm cho phạm vi tin cậy của lab rõ ràng và ngăn gửi code/verifier tới một token endpoint ngoài ý muốn.

## 4. Tạo thư mục client

Trong một thư mục thực hành mới trên máy của bạn, chạy:

```text
npm init -y
npm install jose
```

Lưu `package-lock.json` để có thể tái tạo đúng bộ dependency bằng `npm ci` ở những lần sau. Dùng bản Node.js và `jose` tương thích theo [tài liệu chính thức của jose](https://github.com/panva/jose). File mã bên dưới có đuôi `.mjs`, vì vậy có thể dùng cú pháp ESM mà không phải chỉnh `type` trong `package.json`.

Tạo file `pkce-client.mjs` với nội dung ở phần tiếp theo. Đây là mã mẫu để người học tự lưu và chạy trong môi trường lab; các token chỉ nằm trong bộ nhớ của tiến trình.

## 5. Client hoàn chỉnh

Mã dùng các chế độ thử được chọn bằng biến `TEST_MODE`. Chế độ mặc định là `normal`.

```javascript
import { createServer } from 'node:http';
import { randomBytes, createHash, timingSafeEqual } from 'node:crypto';
import { createLocalJWKSet, jwtVerify } from 'jose';

const ISSUER = process.env.KC_ISSUER
  ?? 'http://127.0.0.1:8080/realms/pkce-lab';
const CLIENT_ID = 'platform-neutral-pkce';
const REDIRECT_URI = 'http://127.0.0.1:8400/callback';
const MODE = process.env.TEST_MODE ?? 'normal';
const MODES = new Set([
  'normal', 'wrong-verifier', 'omit-verifier',
  'wrong-state', 'wrong-nonce', 'replay'
]);
let stage = 'configuration';

class LabError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}
const fail = code => { throw new LabError(code); };
const randomValue = () => randomBytes(32).toString('base64url');
const equal = (left, right) => {
  if (typeof left !== 'string' || typeof right !== 'string') return false;
  const a = Buffer.from(left, 'utf8');
  const b = Buffer.from(right, 'utf8');
  return a.length === b.length && timingSafeEqual(a, b);
};

function checkIssuerConfiguration() {
  if (!MODES.has(MODE)) fail('UNKNOWN_TEST_MODE');
  const url = new URL(ISSUER);
  if (url.username || url.password || url.search || url.hash
      || ISSUER.endsWith('/')) fail('INVALID_ISSUER_CONFIGURATION');
  const localHttp = url.protocol === 'http:'
    && ['127.0.0.1', '[::1]'].includes(url.hostname);
  if (url.protocol !== 'https:' && !localHttp) {
    fail('HTTPS_REQUIRED_FOR_REMOTE_ISSUER');
  }
}

async function jsonRequest(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    redirect: 'error',
    signal: AbortSignal.timeout(10000)
  });
  const data = await response.json();
  return { ok: response.ok, status: response.status, data };
}

async function loadMetadata() {
  const result = await jsonRequest(
    `${ISSUER}/.well-known/openid-configuration`
  );
  if (!result.ok) fail('DISCOVERY_HTTP_ERROR');
  const metadata = result.data;
  if (metadata.issuer !== ISSUER) fail('DISCOVERY_ISSUER_MISMATCH');

  const paths = {
    authorization_endpoint: 'auth',
    token_endpoint: 'token',
    jwks_uri: 'certs',
    userinfo_endpoint: 'userinfo'
  };
  for (const [field, suffix] of Object.entries(paths)) {
    const expected = `${ISSUER}/protocol/openid-connect/${suffix}`;
    if (metadata[field] !== expected) fail('UNEXPECTED_ENDPOINT');
  }
  if (!metadata.response_types_supported?.includes('code')) {
    fail('CODE_FLOW_NOT_ADVERTISED');
  }
  if (!metadata.code_challenge_methods_supported?.includes('S256')) {
    fail('S256_NOT_ADVERTISED');
  }
  return metadata;
}

async function receiveCode(expectedState, metadata) {
  let resolveCode;
  let rejectCode;
  const callback = new Promise((resolve, reject) => {
    resolveCode = resolve;
    rejectCode = reject;
  });
  // Đăng ký xử lý sớm để không có unhandled rejection khi đang mở listener.
  callback.catch(() => {});

  let consumed = false;
  let timer;
  const server = createServer((request, response) => {
    response.setHeader('Cache-Control', 'no-store');
    response.setHeader('Referrer-Policy', 'no-referrer');
    response.setHeader('Content-Type', 'text/plain; charset=utf-8');
    response.setHeader('Content-Security-Policy', "default-src 'none'");

    if (request.method !== 'GET'
        || request.headers.host !== '127.0.0.1:8400') {
      response.writeHead(400).end('Yêu cầu không hợp lệ.');
      return;
    }
    const url = new URL(request.url, REDIRECT_URI);
    if (url.pathname !== '/callback') {
      response.writeHead(404).end('Không tìm thấy.');
      return;
    }
    if (consumed) {
      response.writeHead(409).end('Giao dịch đã kết thúc.');
      return;
    }
    consumed = true;
    clearTimeout(timer);

    try {
      const single = name => {
        const values = url.searchParams.getAll(name);
        if (values.length > 1) fail('DUPLICATE_CALLBACK_PARAMETER');
        return values[0];
      };
      if (!equal(single('state'), expectedState)) fail('STATE_MISMATCH');
      const responseIssuer = single('iss');
      if ((metadata.authorization_response_iss_parameter_supported === true
          && responseIssuer !== ISSUER)
          || (responseIssuer !== undefined && responseIssuer !== ISSUER)) {
        fail('CALLBACK_ISSUER_MISMATCH');
      }
      if (single('error') !== undefined) fail('AUTHORIZATION_DENIED');
      const code = single('code');
      if (typeof code !== 'string' || code.length === 0) {
        fail('MISSING_AUTHORIZATION_CODE');
      }
      response.writeHead(200).end('Đã nhận callback. Xem kết quả ở terminal.');
      resolveCode(code);
    } catch (error) {
      response.writeHead(400).end('Đăng nhập không hoàn tất. Xem terminal.');
      rejectCode(error);
    } finally {
      server.close();
      server.closeIdleConnections();
    }
  });
  server.requestTimeout = 5000;
  server.headersTimeout = 5000;
  server.on('error', () => {
    clearTimeout(timer);
    rejectCode(new LabError('LOOPBACK_LISTENER_ERROR'));
  });

  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(8400, '127.0.0.1', resolve);
  });
  timer = setTimeout(() => {
    consumed = true;
    server.close();
    server.closeAllConnections();
    rejectCode(new LabError('AUTHORIZATION_TIMEOUT'));
  }, 180000);
  return { callback };
}

async function verifyIdentity(tokens, metadata, expectedNonce) {
  if (typeof tokens.id_token !== 'string'
      || typeof tokens.access_token !== 'string'
      || tokens.token_type?.toLowerCase() !== 'bearer') {
    fail('UNEXPECTED_TOKEN_RESPONSE');
  }

  const jwks = await jsonRequest(metadata.jwks_uri);
  if (!jwks.ok) fail('JWKS_HTTP_ERROR');
  const keys = createLocalJWKSet(jwks.data);
  const { payload } = await jwtVerify(tokens.id_token, keys, {
    issuer: ISSUER,
    audience: CLIENT_ID,
    algorithms: ['RS256'],
    requiredClaims: ['sub', 'iat', 'exp', 'nonce'],
    maxTokenAge: '5m',
    clockTolerance: 5
  });

  // Hồ sơ lab chỉ tin một audience duy nhất cho ID token.
  const audiences = Array.isArray(payload.aud) ? payload.aud : [payload.aud];
  if (audiences.length !== 1 || audiences[0] !== CLIENT_ID) {
    fail('ID_TOKEN_AUDIENCE_PROFILE_MISMATCH');
  }
  if (payload.azp !== undefined && payload.azp !== CLIENT_ID) {
    fail('ID_TOKEN_AZP_MISMATCH');
  }
  if (typeof payload.sub !== 'string' || payload.sub.length === 0) {
    fail('INVALID_SUBJECT');
  }
  if (!equal(payload.nonce, expectedNonce)) fail('NONCE_MISMATCH');

  if (payload.at_hash !== undefined) {
    const expectedHash = createHash('sha256')
      .update(tokens.access_token, 'ascii')
      .digest().subarray(0, 16).toString('base64url');
    if (!equal(payload.at_hash, expectedHash)) fail('AT_HASH_MISMATCH');
  }

  const userinfo = await jsonRequest(metadata.userinfo_endpoint, {
    headers: { Authorization: `Bearer ${tokens.access_token}` }
  });
  if (!userinfo.ok) fail('USERINFO_HTTP_ERROR');
  if (userinfo.data.sub !== payload.sub) fail('USERINFO_SUBJECT_MISMATCH');
  return payload;
}

async function main() {
  checkIssuerConfiguration();
  stage = 'discovery';
  const metadata = await loadMetadata();

  const verifier = randomValue();
  const challenge = createHash('sha256')
    .update(verifier, 'ascii').digest('base64url');
  const state = randomValue();
  const nonce = randomValue();

  stage = 'callback';
  const { callback } = await receiveCode(
    MODE === 'wrong-state' ? randomValue() : state,
    metadata
  );

  const authorizationUrl = new URL(metadata.authorization_endpoint);
  authorizationUrl.search = new URLSearchParams({
    response_type: 'code',
    response_mode: 'query',
    client_id: CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    scope: 'openid profile',
    state,
    nonce,
    code_challenge: challenge,
    code_challenge_method: 'S256'
  }).toString();

  console.log('Mở URL sau trong trình duyệt trên cùng máy:');
  console.log(authorizationUrl.toString());
  console.log('Không chia sẻ URL giao dịch hoặc bật log HTTP chứa token.');

  const code = await callback;
  stage = 'token-exchange';
  const form = new URLSearchParams({
    grant_type: 'authorization_code',
    client_id: CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    code
  });
  if (MODE !== 'omit-verifier') {
    form.set('code_verifier', MODE === 'wrong-verifier'
      ? randomValue() : verifier);
  }
  const exchange = () => jsonRequest(metadata.token_endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: form.toString()
  });

  const result = await exchange();
  if (!result.ok) fail('TOKEN_ENDPOINT_REJECTED_REQUEST');
  stage = 'identity-validation';
  const identity = await verifyIdentity(
    result.data,
    metadata,
    MODE === 'wrong-nonce' ? randomValue() : nonce
  );

  if (MODE === 'replay') {
    stage = 'authorization-code-replay';
    const replay = await exchange();
    if (replay.status !== 400 || replay.data.error !== 'invalid_grant'
        || replay.data.access_token !== undefined) {
      fail('AUTHORIZATION_CODE_REPLAY_NOT_REJECTED_AS_EXPECTED');
    }
    console.log('REPLAY_REJECTED: true');
  }

  console.log(JSON.stringify({
    authenticated: true,
    issuer: identity.iss,
    subject: identity.sub,
    idTokenValidated: true,
    userinfoSubjectMatched: true
  }, null, 2));
}

main().catch(error => {
  // Chỉ in mã lỗi kỹ thuật, không in token response, URL callback hay stack.
  const code = typeof error?.code === 'string'
    && /^[A-Z][A-Z0-9_]{0,80}$/.test(error.code)
    ? error.code : 'REQUEST_OR_VALIDATION_FAILED';
  console.error(`FAIL: ${code}; stage=${stage}`);
  process.exitCode = 1;
});
```

`createLocalJWKSet` nhận bộ khóa được lấy từ endpoint đã ghim; `jwtVerify` kiểm tra chữ ký và các ràng buộc JWT đã chỉ định. Việc kiểm tra `nonce`, đối chiếu UserInfo và các điều kiện hồ sơ OIDC vẫn do client thực hiện. Có thể đối chiếu các tùy chọn trong [tài liệu jwtVerify](https://github.com/panva/jose/blob/main/docs/jwt/verify/functions/jwtVerify.md) và [JWTVerifyOptions](https://github.com/panva/jose/blob/main/docs/jwt/verify/interfaces/JWTVerifyOptions.md).

Mã chủ động chỉ chấp nhận ID token ký `RS256` và một audience đúng client. Đây là hồ sơ giới hạn cho lab; nếu triển khai chọn thuật toán hay nhiều audience khác, cần thiết kế và kiểm tra tập tin cậy tương ứng, không xóa kiểm tra để làm token bất kỳ đi qua.

## 6. Chạy ca đăng nhập hợp lệ

### 6.1. Chạy bằng cấu hình mặc định

Nếu dùng issuer local đúng như bài, chạy:

```text
node pkce-client.mjs
```

Nếu issuer khác, trên PowerShell có thể dùng:

```powershell
$env:KC_ISSUER = 'https://sso.lab.example/realms/pkce-lab'
$env:TEST_MODE = 'normal'
node .\pkce-client.mjs
```

Trên shell kiểu POSIX:

```bash
KC_ISSUER='https://sso.lab.example/realms/pkce-lab' \
TEST_MODE='normal' node pkce-client.mjs
```

Sau khi client in URL, mở URL trong trình duyệt trên cùng máy. Đăng nhập bằng tài khoản thử. Khi browser tới callback, quay lại terminal.

Kết quả mong muốn có dạng:

```json
{
  "authenticated": true,
  "issuer": "http://127.0.0.1:8080/realms/pkce-lab",
  "subject": "<định danh của tài khoản thử>",
  "idTokenValidated": true,
  "userinfoSubjectMatched": true
}
```

Không đưa `subject` thật của người dùng production vào báo cáo công khai. Trong lab, bạn có thể thay bằng alias khi chụp lại kết quả.

Nếu browser đã có SSO, Keycloak có thể không hỏi mật khẩu lần nữa. Điều đó không chứng minh client bỏ qua Keycloak: nó vẫn đi qua authorization endpoint và nhận một giao dịch mới. Dùng cửa sổ trình duyệt riêng hoặc đăng xuất tài khoản thử nếu cần quan sát màn hình đăng nhập từ đầu.

### 6.2. Những gì cần quan sát

Tại authorization request, nhận diện các tham số `response_type=code`, client, redirect, scope, state, nonce, challenge và phương thức `S256`.

Tại callback, có code và state; có thể có `iss` cùng các tham số bổ sung tùy phiên bản/cấu hình. Không có access token hoặc refresh token trong callback của flow này. Code vẫn là dữ liệu nhạy cảm dù chỉ có thời hạn ngắn và được ràng buộc bằng PKCE.

Token request là HTTP POST, body theo `application/x-www-form-urlencoded`:

```text
grant_type=authorization_code
client_id=platform-neutral-pkce
redirect_uri=http://127.0.0.1:8400/callback
code=<code nhận qua callback>
code_verifier=<verifier riêng của giao dịch>
```

Đây là cách diễn tả các trường logic; khi gửi thật, chúng phải được form encode như `URLSearchParams` trong mã. Không gửi code hay verifier trên query string của token endpoint.

Request đổi code do tiến trình Node thực hiện nên không xuất hiện như một request fetch của trang web trong Browser DevTools. Đừng kết luận rằng không có token request chỉ vì không thấy nó trong tab Network của trình duyệt.

## 7. Xác minh ID token và UserInfo đúng vai trò

Client sử dụng `scope=openid` để yêu cầu giao dịch OIDC. Đăng nhập thành công không chỉ là token endpoint trả `200`: client còn phải kiểm tra ID token theo hồ sơ tin cậy.

Trong mã:

1. Khóa công khai được lấy từ JWKS URI dưới issuer đã xác định.
2. Chữ ký được kiểm tra bằng thuật toán được cho phép trước.
3. `iss`, `aud`, `exp`, `iat` cùng các claim bắt buộc được kiểm tra.
4. `nonce` khớp giao dịch đang chờ.
5. `azp`, nếu có, phải đúng client của lab.
6. `at_hash`, nếu có trong ID token `RS256`, được đối chiếu với access token đã nhận.
7. UserInfo trả cùng `sub` với ID token đã được xác minh.

Mã có cửa sổ sai lệch đồng hồ 5 giây và yêu cầu ID token mới phát hành trong 5 phút. Đây là lựa chọn của lab, không phải thời hạn mặc định của mọi hệ thống Keycloak. Đồng hồ sai có thể gây thất bại xác minh; không chữa bằng cách bỏ kiểm tra hết hạn.

Việc kiểm tra ID token và đối chiếu `sub` từ UserInfo được mô tả trong [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html). Khi chuyển sang SDK OIDC đầy đủ, cần hiểu SDK kiểm tra phần nào thay cho ứng dụng và phần nào vẫn thuộc chính sách ứng dụng.

Access token dùng để gọi UserInfo trong bài. Nếu mở rộng sang API nghiệp vụ, phải cấu hình audience/scope/role cho API đó và để API xác minh access token theo chính sách của nó. Không dùng ID token làm bearer token cho một API bất kỳ và không suy ra quyền nghiệp vụ chỉ từ việc người dùng đã đăng nhập.

## 8. Các ca thử phải thất bại

Mỗi lần chạy sinh bộ giá trị mới. Khi thử lỗi, luôn bắt đầu một giao dịch mới; không lấy code của ca này để suy luận về verifier của ca khác.

Trên PowerShell, chọn chế độ trước mỗi lần chạy:

```powershell
$env:TEST_MODE = 'wrong-verifier'
node .\pkce-client.mjs
```

Đổi giá trị sang các chế độ trong bảng dưới. Trên POSIX có thể dùng `TEST_MODE='wrong-verifier' node pkce-client.mjs`.

| Chế độ | Thay đổi được cố ý tạo ra | Kết quả mong muốn |
| --- | --- | --- |
| `normal` | Không làm sai giao dịch | Đăng nhập và xác minh danh tính thành công |
| `wrong-verifier` | Gửi verifier khác với giá trị dùng tạo challenge | Token endpoint từ chối, client không báo authenticated |
| `omit-verifier` | Không gửi verifier khi đổi code | Token endpoint từ chối |
| `wrong-state` | Client chờ state khác với giá trị đã gửi | Client từ chối callback trước bước đổi code |
| `wrong-nonce` | Client chờ nonce khác với nonce đã gửi | Client từ chối ID token, không gọi UserInfo |
| `replay` | Sau giao dịch hợp lệ, đổi lại chính code đó | Lần đổi thứ hai bị từ chối với `invalid_grant` |

Các chế độ gây lỗi dự kiến kết thúc với `FAIL` và exit code khác 0. Trong bối cảnh kiểm thử âm, dấu hiệu đó là kết quả mong muốn. Nếu chúng trả `authenticated: true`, cần dừng và xem lại việc kiểm tra.

### 8.1. Sai verifier

Trong ca `wrong-verifier`, challenge vẫn được tạo từ verifier ban đầu. Mã chỉ thay verifier tại token request. Vì thế, ca này trực tiếp chứng minh Keycloak ràng buộc bước phát code với bước đổi code.

Ví dụ đầu ra an toàn:

```text
FAIL: TOKEN_ENDPOINT_REJECTED_REQUEST; stage=token-exchange
```

Bản báo cáo chỉ cần mã ca, HTTP status và mã OAuth lỗi thu được qua công cụ quan sát được duyệt. Không chụp toàn bộ token request hoặc log body để làm bằng chứng.

### 8.2. Sai state và sai nonce

`wrong-state` thất bại ở client trước token request. Nó kiểm tra khả năng bảo vệ callback của client, không kiểm tra verifier tại Keycloak.

`wrong-nonce` có thể đã nhận token hợp lệ từ Keycloak nhưng client từ chối sử dụng danh tính. Nó kiểm tra bước gắn ID token với giao dịch mong đợi. Vì vậy, token endpoint trả `200` trong ca này không làm ca thử trở thành thành công đăng nhập.

### 8.3. Dùng lại code

Chế độ `replay` in thêm:

```text
REPLAY_REJECTED: true
```

Ca này dùng lại cùng code và cùng tham số của lần đổi đã thành công. Nếu chỉ dùng verifier khác ở lần thứ hai, bạn chưa tách được “code đã dùng” khỏi “PKCE không khớp”. Một server có thể có biện pháp thu hồi thêm khi phát hiện code replay; không tiếp tục dùng các token của ca replay cho những thử nghiệm khác.

### 8.4. Yêu cầu không có PKCE

Để kiểm tra cấu hình bắt buộc ở server:

1. Chạy client ở `normal` và lấy URL authorization vừa được in ra.
2. Trong bản URL chỉ dùng cho phép thử mới này, bỏ cả `code_challenge` và `code_challenge_method` trước khi mở trong trình duyệt.
3. Quan sát Keycloak từ chối yêu cầu không thỏa cấu hình `S256`.
4. Dừng client nếu Keycloak hiển thị trang lỗi mà không chuyển hướng về callback.

Kết quả mong muốn là không hoàn tất được giao dịch cấp token cho yêu cầu thiếu PKCE. Tùy loại lỗi và phiên bản, Keycloak có thể trả lỗi qua callback hoặc hiển thị trang lỗi. Không yêu cầu mọi lỗi authorization phải có cùng hình thức hiển thị.

Nếu yêu cầu không PKCE vẫn hoàn tất, hãy xem lại trường PKCE method tại client và mọi client policy liên quan. Việc ca `normal` thành công chỉ chứng minh client đang dùng PKCE; nó không đủ chứng minh server từ chối client bỏ PKCE.

### 8.5. Redirect URI ngoài danh sách

Tạo một yêu cầu thử với redirect URI khác đường dẫn hoặc khác hostname đã đăng ký. Keycloak phải từ chối sử dụng đích không được cho phép. Với redirect URI không hợp lệ, không mong đợi server chuyển lỗi tới chính đích không tin cậy đó.

Không thay cấu hình thành wildcard để vượt qua ca thử. Redirect URI chính xác là một phần của biện pháp bảo vệ authorization code, được nhấn mạnh trong [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

## 9. Các lỗi phổ biến và cách phân tích

| Hiện tượng | Nguyên nhân có thể | Cách xử lý đúng |
| --- | --- | --- |
| `LOOPBACK_LISTENER_ERROR` | Cổng đã có tiến trình dùng hoặc quyền mở listener bị hạn chế | Giải phóng cổng; nếu đổi cổng, cập nhật đồng bộ URI đăng ký và mã |
| Browser không về được callback | Browser chạy trên máy/VM khác với client | Chạy cùng máy hoặc thiết kế lại redirect phù hợp loại ứng dụng |
| `DISCOVERY_ISSUER_MISMATCH` | Dùng sai hostname, context path hoặc realm | Đối chiếu issuer được công bố và cấu hình URL của Keycloak |
| `UNEXPECTED_ENDPOINT` | Metadata khác hồ sơ URL được ghim | Xác nhận topology trước khi điều chỉnh danh sách endpoint tin cậy |
| Lỗi redirect URI ở Keycloak | Khác port, path, scheme hoặc hostname | So sánh toàn bộ URI với cấu hình client |
| Token endpoint từ chối | Code hết hạn/đã dùng, verifier sai, client/redirect sai | Bắt đầu giao dịch mới và kiểm tra các giá trị thuộc cùng giao dịch |
| Client đòi secret hoặc báo sai xác thực client | Client authentication đang bật | Dùng đúng public client của bài; không nhét secret vào mã để né lỗi cấu hình |
| Không có ID token | Thiếu scope `openid` hoặc phản hồi không đúng OIDC | Kiểm tra scope và flow; không coi access token là ID token thay thế |
| JWT hết hạn/chưa hợp lệ | Đồng hồ sai hoặc token quá cũ | Đồng bộ giờ, bắt đầu giao dịch mới, giữ kiểm tra thời hạn |
| Sai audience/thuật toán | Client hoặc hồ sơ ký khác cấu hình lab | Cấu hình đúng profile, không nhận mọi audience/algorithm |
| UserInfo bị từ chối | Access token không hợp lệ hoặc bị thu hồi | Kiểm tra response an toàn và trạng thái phiên, không in token ra terminal |

`127.0.0.1` được trình duyệt hiểu là chính máy đang chạy trình duyệt. Nếu client chạy trong container hoặc một máy từ xa, callback đó không tự chuyển tới container/máy từ xa. Không giải quyết bằng cách bind listener ra `0.0.0.0` trong khi vẫn coi nó là loopback client.

## 10. Mở rộng sang ứng dụng thực tế

Các điểm tương ứng cần giữ khi chuyển ngôn ngữ hoặc kiến trúc:

| Trong lab | Trong ứng dụng lớn hơn |
| --- | --- |
| Bộ giá trị nằm trong biến tiến trình | Kho giao dịch ngắn hạn gắn với phiên hoặc instance native |
| Một callback duy nhất | Callback xử lý nhiều giao dịch đồng thời, chống dùng lại trạng thái |
| Listener loopback | Redirect được thiết kế cho web/native/mobile tương ứng |
| Không có client secret | Public client giữ đúng đặc tính công khai; confidential client xác thực bằng cơ chế phù hợp |
| Tải JWKS mới mỗi lần chạy | Cơ chế cache và cập nhật khóa có giới hạn, không tin URL do token tự chỉ định |
| Chỉ giữ token trong bộ nhớ | Chính sách lưu trữ, refresh, logout và thu hồi theo rủi ro của ứng dụng |
| Chỉ một issuer cấu hình trước | Danh sách issuer/tenant tin cậy, ràng buộc giao dịch với issuer tương ứng |

Đối với web backend confidential client, PKCE vẫn hữu ích nhưng không thay thế xác thực client. Đối với ứng dụng trong browser, phải xử lý thêm rủi ro XSS và lựa chọn cách quản lý token/phiên. Một loopback client chạy ở terminal không đại diện cho toàn bộ các rủi ro đó.

Nếu làm sản phẩm thực tế, ưu tiên một thư viện OIDC phù hợp nền tảng để xử lý toàn bộ hồ sơ giao thức. Mã trong bài giúp nhìn thấy từng thông điệp và trách nhiệm kiểm tra, không bao phủ tất cả extension, phương thức mã hóa ID token, chiến lược phiên hay cơ chế quản lý refresh token.

## 11. Sản phẩm cần bàn giao và tiêu chí hoàn thành

Bộ kết quả thực hành nên gồm mã client, phiên bản runtime/dependency cùng bảng kết quả đã loại bỏ dữ liệu nhạy cảm:

| Ca thử | Kết quả cần ghi |
| --- | --- |
| Đăng nhập hợp lệ | ID token đã xác minh và sub UserInfo khớp |
| Verifier sai | Token endpoint từ chối |
| Thiếu verifier | Token endpoint từ chối |
| State sai | Client dừng trước đổi code |
| Nonce sai | Client không chấp nhận danh tính |
| Code replay | Lần đổi thứ hai bị từ chối |
| Thiếu challenge | Server không cho hoàn tất giao dịch thiếu PKCE |
| Redirect ngoài danh sách | Keycloak không sử dụng đích không tin cậy |

Không bàn giao token, verifier, code hoặc mật khẩu làm bằng chứng. Với dữ liệu thử, ghi thời điểm, tên ca, alias tài khoản, giai đoạn thất bại và mã kết quả là đủ để đối chiếu.

Sau khi hoàn tất, đưa `TEST_MODE` về `normal` hoặc xóa biến môi trường thử lỗi. Tắt tiến trình listener còn chờ và vô hiệu hóa/xóa client cùng tài khoản lab nếu không tiếp tục sử dụng. Việc kết thúc tiến trình client không đồng nghĩa đăng xuất phiên SSO tại Keycloak; nếu cần kết thúc phiên thử, thực hiện logout theo cơ chế đã cấu hình hoặc qua công cụ quản lý tài khoản được cho phép.
