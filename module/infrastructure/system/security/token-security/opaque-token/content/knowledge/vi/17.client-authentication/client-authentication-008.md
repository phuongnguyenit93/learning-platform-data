# Credential storage trong OAuth 2.0 Client Authentication

> **Chương:** Client authentication  
> **Bài học:** Credential storage  
> **Phạm vi:** OAuth 2.0 với opaque access token, Authorization Server (AS), OAuth client và Resource Server (RS) dùng Token Introspection.  
> **Mục tiêu:** Biết credential nào cần bảo vệ, lưu ở đâu, khác nhau thế nào giữa public/confidential client, cách bảo vệ client secret/private key/chứng chỉ, quản lý vòng đời credential, và đảm bảo việc xác thực client không làm lộ opaque token hoặc gây lỗi phân quyền.

## 1. Credential storage giải quyết vấn đề gì?

Trong OAuth 2.0, một ứng dụng có thể cần chứng minh danh tính của **OAuth client** khi làm việc với Authorization Server. Ví dụ backend của dịch vụ báo cáo dùng `client_credentials` để lấy access token, hoặc Orders API dùng credential riêng để truy vấn **Token Introspection** tại AS.

Nếu credential bị lộ, kẻ tấn công có thể **giả danh client** trong những luồng mà credential đó được AS chấp nhận. Tùy grant, quyền và cấu hình, hậu quả có thể là xin access token mới, truy vấn thông tin token hoặc gây gián đoạn dịch vụ.

```text
OAuth client backend:
  client_id      = reporting-service
  client_secret  = bí mật do AS cấp hoặc cấu hình an toàn

Authorization Server:
  xác thực client khi nhận yêu cầu phù hợp
  kiểm client/grant/resource/scope trước khi phát token

Resource Server:
  sử dụng credential của chính RS để gọi /introspect
  xác minh opaque access token từ client, rồi kiểm audience/scope/quyền
```

**Credential storage** không chỉ là “đặt secret trong biến môi trường”. Đó là toàn bộ quá trình **tạo, phân phối, lưu, tải vào runtime, giới hạn người được đọc, xoay vòng, thu hồi và kiểm toán** credential.

Bốn nguyên tắc xuyên suốt:

1. **Không được nhầm định danh công khai với bí mật.** `client_id` không phải password.
2. **Chỉ đặt secret tại thành phần có thể giữ bí mật.** Browser, SPA và mobile app do người dùng kiểm soát không thể giữ một client secret nhúng trong ứng dụng.
3. **Giảm thiểu phạm vi và thời gian tồn tại của bí mật.** Credential nên chỉ dùng cho client/endpoint/ngữ cảnh được phép.
4. **Credential hợp lệ không tự cho mọi quyền.** AS còn kiểm grant và policy; RS còn kiểm access token, audience, scope, thời hạn và quyền đối tượng.

## 2. Phân biệt các loại credential và định danh

Một hệ thống OAuth có nhiều chuỗi hoặc khóa dễ bị gọi chung là “token”, nhưng vai trò hoàn toàn khác nhau.

| Giá trị | Ví dụ | Có phải bí mật? | Dùng để làm gì? |
| --- | --- | --- | --- |
| `client_id` | `orders-backend` | **Không phải bí mật** theo OAuth | Định danh OAuth client |
| `client_secret` | Chuỗi ngẫu nhiên do AS cấp | **Có** | Xác thực confidential client bằng phương thức hỗ trợ |
| Khóa riêng `private_key_jwt` | Private signing key | **Có** | Client ký assertion chứng minh mình sở hữu khóa |
| Khóa riêng/chứng chỉ mTLS | Private key + certificate | Khóa riêng **có**, certificate công khai thường **không** | Xác thực client/thiết lập ràng buộc chứng chỉ |
| Access token | Opaque bearer secret | **Có** đối với bearer token | Trình tới Resource Server |
| Refresh token | Credential làm mới access token | **Có** | Xin access token tiếp theo trong luồng được phép |
| Session cookie | Session identifier/MAC | Thường **có** | Duy trì phiên ứng dụng |
| JWKS/public key của client | Public verification key | **Không**, nhưng phải bảo vệ tính toàn vẹn | AS xác minh assertion chữ ký |
| `aud`, `scope`, `sub` | Metadata của token | Không mặc nhiên là secret; có thể nhạy cảm | Mô tả đích nhận, quyền và chủ thể |

**Lưu client secret** khác với **lưu access token**. Client secret chứng minh danh tính client trong giao tiếp client–AS; access token chứng minh một quyền truy cập được AS cấp khi gọi RS. Một confidential client có thể dùng cùng client authentication để nhận nhiều access token có audience hoặc scope khác nhau.

Đối với opaque access token, RS không suy quyền từ chuỗi; nó có thể dùng credential của **RS** để hỏi AS qua `/introspect` rồi kiểm metadata. Vì vậy việc quản lý credential của RS cũng là một phần quan trọng của kiến trúc.

## 3. Public client và confidential client: lưu secret ở đâu?

Theo [RFC 6749, mục 2.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.1), OAuth phân biệt **confidential client** có khả năng bảo vệ credential với **public client** không thể giữ credential bí mật một cách đáng tin trong môi trường của nó.

| Loại client | Ví dụ | Có thể bảo vệ client secret lâu dài? | Thiết kế thông thường |
| --- | --- | --- | --- |
| **Server-side backend** | Web backend, BFF, dịch vụ nội bộ | Có thể, nếu triển khai/vận hành đúng | Secret manager, workload identity, mTLS hoặc khóa riêng |
| **SPA chạy trong browser** | React/Vue client-side | **Không** | Authorization code + PKCE, không nhúng client secret |
| **Ứng dụng mobile/native** | Android/iOS app | **Không thể xem secret nhúng là bí mật đáng tin** | Authorization code + PKCE; lưu token theo cơ chế bảo vệ thiết bị khi cần |
| **Desktop phân phối tới người dùng** | App Windows/macOS | Thường **không** | Public client + PKCE hoặc mô hình có backend tin cậy |
| **Backend dành riêng cho ứng dụng mobile** | BFF/API backend | Có thể | Secret giữ tại backend, không đẩy xuống app |
| **IoT/thiết bị chuyên dụng** | Thiết bị được quản lý | Phụ thuộc khả năng bảo vệ phần cứng và đăng ký từng thiết bị | Đánh giá riêng, ưu tiên khóa thiết bị/hardware root nếu phù hợp |

**Không khắc phục giới hạn của public client bằng cách mã hóa một client secret rồi nhúng khóa giải mã ngay trong ứng dụng.** Người sở hữu browser/app bundle có thể quan sát và trích xuất cả dữ liệu lẫn logic giải mã.

PKCE giúp bảo vệ luồng authorization code khỏi một số kiểu chặn mã ủy quyền; **PKCE không biến public client thành confidential client và không thay thế client authentication**.

Một thiết kế phổ biến cho web app có thông tin nhạy cảm là **Backend for Frontend (BFF)**: browser chỉ làm việc với backend qua phiên được bảo vệ, còn backend là nơi giữ credential và tương tác với AS theo chính sách. BFF cần chống CSRF, XSS, session fixation và các rủi ro riêng của phiên web; không phải một cách bỏ qua bảo mật trình duyệt.

## 4. Những nơi không nên cất client secret

Một client secret có thể bị lộ qua rất nhiều đường không liên quan trực tiếp đến database:

- **Mã nguồn và lịch sử Git:** kể cả đã xóa khỏi commit mới, secret có thể còn trong lịch sử.
- **File cấu hình được commit:** `application.yml`, `config.json`, `.env` trong repository.
- **JavaScript bundle hoặc HTML:** tất cả dữ liệu gửi xuống browser phải coi là có thể đọc được.
- **Ứng dụng mobile/desktop:** hardcode hoặc mã hóa bằng khóa nằm trong cùng app đều có thể bị trích xuất.
- **Docker/OCI image và layer build:** dùng `ARG`, `ENV` hoặc `RUN echo secret` trong quá trình build có thể lưu dấu trong image/history/cache.
- **CI/CD log và build artifact:** lệnh shell echo biến secret, test snapshot hoặc báo lỗi.
- **Command-line argument và process list:** secret trên tham số dòng lệnh có thể bị quan sát bởi công cụ quản trị.
- **URL query string:** dễ lọt vào access log, browser history, referrer hoặc reverse proxy.
- **APM, tracing và error report:** header `Authorization` hoặc POST body có thể bị thu thập.
- **Chat/ticket/screenshot:** công cụ chia sẻ sự cố không phải nơi lưu credential được quản lý.
- **Backup, crash dump, heap dump:** có thể giữ bản sao secret lâu hơn dự kiến.

Có những lúc phải dùng file hoặc biến môi trường để đưa secret vào runtime. Điều đó **không tự động sai**, nhưng phải hiểu rủi ro: phân quyền file, quyền đọc environment, quyền truy cập container/pod, số người được xem debug console và retention của log/dump.

**Nguyên tắc:** không được coi `.gitignore` là biện pháp bảo mật duy nhất. Nếu secret đã được commit, cần xem nó **đã bị lộ** và tiến hành thu hồi/rotation, không chỉ xóa dòng trong mã.

## 5. Kiến trúc lưu trữ secret cho confidential client

Một kiến trúc phổ biến:

```mermaid
flowchart LR
    CI[Deployment pipeline] -->|Chỉ tham chiếu secret ID| CFG[Runtime config]
    SM[Secret Manager / Vault] -->|TLS + workload identity| APP[OAuth Client Backend]
    CFG --> APP
    APP -->|Xác thực client| AS[Authorization Server]
    AS -->|Opaque access token| APP
    APP -->|Bearer token| RS[Resource Server]
    RS -->|Credential của RS, introspection| AS
```

Secret manager có thể là một hệ thống quản lý bí mật chuyên dụng, dịch vụ cloud KMS/Vault phù hợp hoặc một nền tảng tương đương. **KMS quản lý khóa mã hóa** và **secret manager quản lý giá trị secret** là hai loại chức năng có thể liên kết nhưng không hoàn toàn đồng nhất.

Các yêu cầu đối với một kho secret hữu ích:

| Yêu cầu | Lý do |
| --- | --- |
| Mã hóa dữ liệu khi lưu và khi truyền | Giảm rủi ro rò dữ liệu từ storage và đường truyền |
| Xác thực workload thay vì secret bootstrap cố định | Hạn chế việc phải cất một mật khẩu khác để lấy mật khẩu hiện tại |
| RBAC/ACL ở mức secret và môi trường | Chỉ service đúng nhiệm vụ được đọc |
| Versioning/rotation | Thay credential có kiểm soát |
| Audit truy cập | Phát hiện ai hoặc workload nào đọc secret |
| Tách dev/staging/prod | Giảm tác hại từ một môi trường bị xâm nhập |
| Cơ chế dự phòng và timeout | Không để lỗi kho secret biến thành fail open |
| Giới hạn quyền admin, approval cần thiết | Tránh một tài khoản có thể đọc/sửa tất cả secret không kiểm soát |

**Mã hóa at rest không ngăn được việc lộ secret nếu chính ứng dụng hợp lệ bị chiếm quyền ở runtime**. Khi attacker điều khiển process đang được phép đọc, họ có thể sử dụng credential theo quyền process. Vì vậy cần thêm cô lập workload, egress policy, least privilege, phát hiện lạm dụng và vòng đời credential hợp lý.

## 6. Lưu gì tại OAuth client và tại Authorization Server?

Hai phía có nhu cầu khác nhau:

| Bên | Cần làm gì với credential? | Kiểu lưu phù hợp |
| --- | --- | --- |
| **Confidential OAuth client** | Phải **sử dụng hoặc trình** secret/private key khi xác thực | Kho có quyền truy xuất an toàn theo workload, hoặc HSM/ký mà không xuất khóa |
| **Authorization Server** | Phải **xác minh** secret hoặc chữ ký do client trình | Có thể lưu **giá trị xác minh** một chiều của secret ngẫu nhiên hoặc public key/cert metadata |
| **Resource Server gọi introspection** | Phải tự xác thực tới AS | Secret/private key **riêng cho RS**, được quản lý như confidential client |
| **SPA/mobile public client** | Không thể giữ secret ứng dụng một cách tin cậy | Không phát hành/yêu cầu static shared client secret như yếu tố xác thực |

### Tại sao AS có thể không lưu client secret thô?

Nếu AS xác thực `client_secret_basic` hoặc `client_secret_post` bằng cách so sánh secret client trình, AS có thể lưu **digest/verifier** thay vì giữ bản secret thô, miễn cơ chế xác minh đáp ứng threat model và cách quản trị.

Với **secret được sinh hoàn toàn ngẫu nhiên, đủ entropy**, giá trị hash mật mã một chiều hoặc HMAC verifier do AS quản lý có thể phù hợp. Với credential entropy thấp hoặc do con người chọn, phải xét thêm khả năng brute-force offline và các cơ chế password hashing phù hợp như Argon2id/scrypt, đồng thời ưu tiên **không cho client chọn secret yếu**.

```text
Client lưu:
  client_secret (có thể truy xuất khi cần xác thực)

Authorization Server lưu:
  client_id
  client_authentication_method
  secret_verifier (một chiều khi phù hợp)
  credential_version
  expires_at / disabled_at
```

Với `private_key_jwt`, AS thông thường chỉ cần public key/JWKS và metadata đăng ký cần thiết để xác minh chữ ký. Khóa riêng chỉ tồn tại ở nơi client có quyền ký. Với mTLS, AS dùng chứng chỉ hoặc thuộc tính public/cert trust phù hợp để xác minh client, **không** cần giữ private key của client.

**Không dùng hash của client secret như chính client secret mới.** Hash/verifier chỉ phục vụ AS xác minh; bên nào có thể trình được một giá trị và được AS chấp nhận thì giá trị đó vẫn phải được bảo vệ như credential.

## 7. Client authentication methods và hệ quả lưu trữ

OAuth 2.0 có nhiều phương thức xác thực client, không chỉ secret tĩnh. Việc chọn phương thức quyết định dạng credential và cách bảo vệ nó.

| Phương thức | Credential client phải bảo vệ | AS dùng gì để xác minh? | Lưu ý |
| --- | --- | --- | --- |
| `client_secret_basic` | Shared client secret | Secret verifier/secret hợp lệ | Secret gửi qua HTTP Basic trong kênh TLS |
| `client_secret_post` | Shared client secret | Secret verifier/secret hợp lệ | Body có secret; log/redaction đặc biệt quan trọng |
| `private_key_jwt` | Khóa riêng ký assertion | Public key/JWKS/registration tin cậy | Bảo vệ khóa trong KMS/HSM nếu hỗ trợ |
| `client_secret_jwt` | Shared signing secret | Shared key/verifier theo cơ chế được hỗ trợ | AS có thể cần khả năng xác minh HMAC với secret tương ứng |
| **mTLS client authentication** | Khóa riêng của chứng chỉ client | Certificate trust hoặc đăng ký chứng chỉ | Chứng chỉ có thể công khai, private key không |
| Public client không dùng shared secret | Không có secret client tĩnh đáng tin | Client ID và chính sách/grant/PKCE | Không coi `client_id` là bằng chứng client authentication |

Các phương thức sử dụng JWT client assertion được mô tả trong [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523.html); mTLS được mô tả trong [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html). Việc hỗ trợ và yêu cầu cụ thể còn phụ thuộc AS và hồ sơ triển khai.

**Không có phương thức mạnh nhất cho mọi trường hợp**. Secret tĩnh dễ triển khai nhưng khó kiểm soát khi nhiều bản sao hoặc người quản trị chia sẻ. Private key hoặc mTLS giảm nhu cầu truyền một shared secret tĩnh, nhưng thêm trách nhiệm quản lý khóa, chứng chỉ, trust chain, expiry và rotation.

Nếu dùng token gắn với người trình (sender-constrained access token), phần xác minh tại RS còn yêu cầu DPoP hoặc mTLS proof theo chính sách. Điều đó **khác** với việc chỉ xác thực client ở token endpoint.

## 8. Phân phối và bootstrap credential vào runtime

Một thiết kế đúng không dừng ở việc lưu secret tại Vault; còn phải có đường đi từ kho đến ứng dụng:

```mermaid
sequenceDiagram
    autonumber
    participant P as Deployment Platform
    participant W as OAuth Client Workload
    participant I as Workload Identity Provider
    participant S as Secret Store
    participant AS as Authorization Server

    P->>W: Chạy workload với identity được cấu hình
    W->>I: Lấy bằng chứng identity hợp lệ
    I-->>W: Identity assertion/token có thời hạn
    W->>S: Xin đúng credential theo identity, qua TLS
    S->>S: Kiểm policy + audit
    S-->>W: Secret/version được phép
    W->>AS: Client authentication theo phương thức
    AS-->>W: Kết quả grant/token theo quyền client
```

Điểm cần kiểm:

- **Bootstrap identity:** Workload xác thực với secret store bằng danh tính của chính workload, không phải một master password dùng chung cho toàn cluster.
- **Quyền tối thiểu:** Orders backend không được đọc credential của Payments hoặc admin client.
- **Giới hạn nguồn:** policy gắn môi trường, namespace, service account và thời hạn phiên phù hợp.
- **Không đưa secret vào image build:** build artifact có thể được sao chép giữa nhiều nơi.
- **Network protection:** secret đi qua TLS, có kiểm tra identity endpoint.
- **Khởi động thất bại an toàn:** nếu không lấy được credential bắt buộc, không gọi AS với một fallback secret yếu hoặc giả định đã xác thực.

Một số nền tảng hỗ trợ **mounted secret file**, **sidecar/agent**, **short-lived lease**, **dynamic credentials** hoặc **đọc trực tiếp qua SDK**. Các cơ chế này có ưu nhược điểm khác nhau; điều quan trọng là ai có thể đọc file/process memory, cách cập nhật phiên bản secret và điều gì xảy ra khi kho secret không sẵn sàng.

## 9. Environment variable có an toàn không?

Biến môi trường **có thể là một cơ chế truyền dữ liệu vận hành**, nhưng không phải một secret store đầy đủ. Chúng có thể bị lộ qua:

- Quyền xem cấu hình deployment hoặc môi trường container.
- Debug endpoints, crash dump, test log và thông tin process.
- Công cụ quan sát ghi lại environment theo yêu cầu hỗ trợ.
- Shell hoặc scripts vô tình in biến môi trường.
- Child process thừa hưởng environment không cần thiết.

Ví dụ:

```text
OAUTH_CLIENT_ID=orders-backend
OAUTH_CLIENT_SECRET=<runtime-injected-secret>
```

Nếu buộc phải dùng biến môi trường, cần bảo đảm secret **được tiêm ở runtime từ kho quản lý bí mật**, không commit vào repository/image, và quyền xem deployment/process bị hạn chế. Sau khi secret thay đổi, một số process phải restart hoặc reload để nhận phiên bản mới.

Một file mount với permission chỉ tài khoản dịch vụ được đọc cũng có rủi ro khi host bị chiếm quyền. **Không có cơ chế cất secret nào có thể khiến credential hoàn toàn bí mật nếu runtime được phép sử dụng nó đã bị kiểm soát**.

## 10. Ví dụ Node.js: lấy credential từ provider tin cậy

Ví dụ dưới đây minh họa cách ứng dụng backend lấy credential tại runtime, không hardcode và không log secret. `getSecret` là API giả định của secret provider; khi triển khai thật cần SDK, TLS, workload identity, timeout và policy phù hợp.

```javascript
// Chỉ chạy ở backend tin cậy.
async function loadOAuthClientCredential(secretProvider) {
  const clientId = "orders-backend"; // ID không phải secret.
  const secretRecord = await secretProvider.getSecret(
    "prod/oauth/orders-backend/client-secret"
  );

  if (
    !secretRecord ||
    typeof secretRecord.value !== "string" ||
    secretRecord.value.length === 0
  ) {
    throw new Error("OAuth client credential is unavailable");
  }

  return {
    clientId,
    clientSecret: secretRecord.value,
    version: secretRecord.version
  };
}

// Ví dụ dùng một OAuth client library đã cấu hình HTTPS và auth method.
// Không đưa secret vào query, log, trace hoặc response API.
async function requestOrdersToken(oauthLibrary, secretProvider) {
  const credential = await loadOAuthClientCredential(secretProvider);

  const token = await oauthLibrary.clientCredentials({
    tokenEndpoint: "https://auth.example.com/oauth/token",
    clientId: credential.clientId,
    clientSecret: credential.clientSecret,
    clientAuthenticationMethod: "client_secret_basic",
    scope: "orders:read",
    resource: "https://api.example.com/orders"
  });

  return token.access_token; // Chỉ dùng trong backend được phép.
}
```

**Giới hạn:** `oauthLibrary` là thành phần minh họa, không phải API của một thư viện cụ thể. Trong triển khai production, chọn thư viện OAuth tương thích, cấu hình đúng token endpoint, grant, credential và xử lý response/error; không tự phát minh protocol hoặc bỏ kiểm TLS.

Không log kết quả `token.access_token`. Đây là opaque bearer secret; dù nó không chứa claim đọc được, người đánh cắp vẫn có thể trình token tại RS nếu không có sender binding.

### Có nên cache client secret trong bộ nhớ?

Có thể, tùy TTL, tốc độ rotation và mô hình rủi ro. Đọc secret store mỗi request thường không cần thiết và có thể tạo dependency/chi phí lớn. Nếu cache, phải định nghĩa:

- Bao lâu reload hoặc refresh version của secret?
- Khi rotation, process nhận credential mới bằng cách nào?
- Có cho phép fallback về **phiên bản còn hợp lệ** theo cửa sổ rotation không?
- Khi secret bị khẩn cấp thu hồi, process ngừng sử dụng chậm nhất sau bao lâu?
- Secret có bị đưa vào heap dump/log hoặc chia sẻ với worker không được phép không?

**Không tự gia hạn hiệu lực credential cũ sau khi AS đã từ chối nó**. Nếu secret store lỗi, chỉ dùng credential cũ **khi còn hợp lệ theo chính sách được biết rõ**; không chuyển sang giá trị hardcoded “dự phòng”.

## 11. Credential của Resource Server khi gọi introspection

Opaque access token làm nổi bật một loại credential hay bị quên: **credential mà Resource Server dùng để xác thực với AS tại introspection endpoint**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server

    C->>RS: GET /orders/123 + Bearer opaque token T
    RS->>AS: POST /introspect, token=T; RS xác thực riêng
    AS->>AS: Xác minh credential và quyền introspect của RS
    AS-->>RS: active=true/false + metadata được phép
    RS->>RS: Kiểm aud, scope, exp, owner/tenant
    RS-->>C: Response theo quyền
```

Ví dụ HTTP từ RS đến AS:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Lưu ý **hai credential khác nhau**:

1. `token` trong form body là **access token của client** mà RS đang kiểm tra.
2. `Authorization: Basic ...` là **credential của RS** được AS dùng để kiểm tra quyền gọi introspection.

Không dùng access token của người dùng làm client secret cho RS. Không dùng client secret của RS làm bearer access token. Không trả credential introspection cho client hoặc browser.

### Vì sao credential introspection cần quyền tối thiểu?

Nếu một credential cho phép introspect **mọi token của mọi resource**, một RS bị xâm nhập có thể dò metadata nhạy cảm của toàn bộ hệ thống. AS nên giới hạn caller theo resource/audience, cấp độ metadata, rate limit và quyền cần thiết.

Khi AS trả HTTP `401` vì credential introspection của RS sai, đó là **lỗi xác thực giữa RS và AS**; RS **không được kết luận access token của người dùng không hợp lệ**. Nó cần fail closed và phản ánh lỗi hạ tầng/cấu hình phù hợp, không kích hoạt vòng refresh vô tận ở client.

## 12. Bí mật tồn tại ở ba chặng: lưu trữ, truyền, runtime

Một credential có thể được bảo vệ tốt tại kho nhưng vẫn lộ khi sử dụng.

| Chặng | Nguy cơ | Biện pháp |
| --- | --- | --- |
| **At rest** | Database/backup/config leak | Encryption, secret manager, quyền đọc tối thiểu, retention |
| **In transit** | Nghe lén hoặc endpoint giả | HTTPS/TLS, xác minh hostname/certificate, mTLS nếu phù hợp |
| **At runtime** | Memory dump, debug, process compromise | Giới hạn quyền process, tránh dump/log, cô lập workload |
| **In observability** | Header/POST body vào traces | Redaction, sampling theo dữ liệu không nhạy cảm |
| **In automation** | Pipeline logs/build caches | Secret injection tại thời điểm dùng, masking, giới hạn CI permissions |
| **In backup** | Secret cũ còn ở snapshot | Kiểm soát truy cập backup, encryption, retention và quy trình xóa |

Một quy tắc thực hành là **chỉ giải mã hoặc tải secret khi thành phần được phép cần nó**. Hệ thống sử dụng private key trong HSM/KMS có thể ký assertion mà không bao giờ xuất raw key ra bộ nhớ ứng dụng; khi có khả năng đó, đây là một biện pháp giảm phạm vi lộ key.

Đừng nhầm che secret trong giao diện UI với bảo vệ thực tế. Nếu một process có quyền đọc secret thông qua API, attacker chiếm được quyền process có thể gọi cùng API đó.

## 13. Least privilege cho credential storage

Thay vì một `oauth-super-secret` dùng chung cho nhiều dịch vụ, phân tách credential theo **service, môi trường, mục đích và privilege**.

Ví dụ:

```text
prod/oauth/orders-backend/token-client
prod/oauth/orders-rs/introspection-client
prod/oauth/payments-backend/token-client
staging/oauth/orders-backend/token-client
```

Đây là tên đường dẫn logic minh họa, không chứa giá trị secret.

Các quy tắc:

- Orders backend chỉ đọc credential xin token của Orders.
- Orders RS chỉ đọc credential truy vấn introspection dành cho Orders.
- Payments backend không được tự đọc credential Orders.
- Staging không được dùng production credential.
- CI job deploy chỉ cần quyền triển khai, không nhất thiết được xem secret.
- Operator hỗ trợ vận hành không được xem raw secret trừ vai trò có phê duyệt và kiểm toán.

Khi một workload có quyền dùng nhiều client identity, phải xác định rõ nó dùng danh tính nào cho **từng thao tác**. Tránh một secret được chia sẻ bởi nhiều ứng dụng khiến không thể cô lập khi một ứng dụng bị xâm nhập hoặc cần thu hồi.

## 14. Vòng đời credential: cấp, kích hoạt, rotation, thu hồi

Credential phải có một vòng đời rõ:

```mermaid
stateDiagram-v2
    [*] --> Created: Đăng ký/cấp credential
    Created --> Active: Đưa vào sử dụng
    Active --> Rotating: Cấp credential thay thế
    Rotating --> Active: Chuyển client sang phiên bản mới
    Active --> Revoked: Thu hồi vì sự cố hoặc ngừng dùng
    Rotating --> Revoked: Thu hồi bản cũ
    Revoked --> [*]
```

Quy trình rotation thực hành cho shared client secret:

1. **Tạo phiên bản secret mới** trên AS/registration, chưa cắt đột ngột secret cũ nếu sản phẩm hỗ trợ thời gian chồng lấn.
2. **Lưu secret mới** trong kho an toàn với version rõ ràng.
3. **Triển khai client** đọc version mới hoặc reload.
4. **Xác minh** client authentication, token endpoint và introspection thành công với secret mới.
5. **Thu hồi secret cũ** theo thời hạn overlap; giám sát số lần thử credential cũ.
6. **Kiểm toán và dọn dữ liệu** secret cũ khỏi cache/process/backup theo retention và chính sách.

Không phải AS nào cũng hỗ trợ **hai client secret active đồng thời**. Nếu không có overlap, rotation cần kế hoạch downtime ngắn, chuyển traffic, credential song song qua registration khác, hoặc phương án phù hợp được AS hỗ trợ.

### Rotation khác revocation token

**Rotate client secret** không tự động có nghĩa tất cả access token đã cấp bị vô hiệu. Ngược lại, **revoke access token** không thay client secret. Muốn ứng phó sự cố thật, phải xác định phạm vi thu hồi: client credential, refresh token, access token, grant, session và cache tương ứng.

Nếu credential nghi bị đánh cắp, chỉ đổi secret mà giữ những access token không mong muốn đã được attacker lấy trước đó có thể chưa giải quyết được toàn bộ rủi ro. Cần đánh giá các token/grant liên quan và thu hồi khi phù hợp.

## 15. Rotation cho private key và mTLS certificate

Khi client dùng `private_key_jwt` hoặc mTLS, vòng đời credential liên quan tới **khóa và chứng chỉ**, không chỉ secret string.

### Với `private_key_jwt`

- Client ký assertion bằng private key được bảo vệ.
- AS xác minh chữ ký từ public key/JWKS đã đăng ký.
- Khi rotation, client và AS cần có giai đoạn thống nhất các khóa được chấp nhận.
- `kid` có thể giúp chọn public key tương ứng, nhưng **`kid` không chứng minh chữ ký**; AS vẫn phải kiểm chữ ký, audience, issuer/subject và các claim theo phương thức.
- Assertion nên có lifetime ngắn và biện pháp chống replay theo chính sách.

### Với mTLS

- Private key phải được bảo vệ, ưu tiên cơ chế không xuất key khi hạ tầng hỗ trợ.
- Theo dõi thời hạn chứng chỉ, trust chain, issuer và pinning/registration theo thiết kế.
- Khi thay certificate, AS/RS liên quan phải chấp nhận đúng danh tính client mới, không bỏ kiểm xác thực để né downtime.
- Phân biệt **mTLS dùng xác thực OAuth client** với **certificate-bound access token** mà RS còn kiểm khi dùng token.

Không đưa private key vào Git, container image hoặc chat hỗ trợ. Nếu xuất bản một tệp chứa private key để debug, coi như một sự cố nghiêm trọng và thực hiện rotation.

## 16. Lưu credential khi có nhiều replica/region

Một confidential client thường chạy trên nhiều pod/VM/region. Không nên copy secret thủ công vào từng máy rồi quên vòng đời.

```text
Orders backend replicas:
  region A / pod 1
  region A / pod 2
  region B / pod 1

Credential source:
  một secret được quản lý theo workload/version
  hoặc mỗi workload có danh tính/credential riêng theo thiết kế

Authorization Server:
  xác minh credential hợp lệ của client registration
```

Các quyết định cần chốt:

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Dùng một credential cho tất cả replica hay credential theo instance? | Ảnh hưởng blast radius và độ phức tạp rotation |
| Secret mới được phát tán tới các replica thế nào? | Tránh một nửa hệ thống dùng secret cũ sau revocation |
| Các region có cùng policy và thời hạn credential không? | Tránh lỗi xác thực không nhất quán |
| Khi kho secret outage, instance mới có khởi động được không? | Ảnh hưởng availability, cần phương án an toàn |
| Khi credential bị thu hồi khẩn cấp, cache bao lâu mới hết? | Xác định thời gian attacker còn dùng được credential |
| Secret có được dùng tại nhiều issuer/AS không? | Tránh chia sẻ credential qua ranh giới tin cậy |

Có thể chấp nhận **credential cache còn hiệu lực** trong thời gian secret manager gián đoạn theo policy; tuyệt đối không dùng secret đã bị AS thu hồi hoặc một fallback hardcoded được chia sẻ toàn hệ thống chỉ để khôi phục tốc độ.

## 17. Failure handling: khi không đọc được credential

Khi backend không lấy được client secret hoặc private key cần thiết, đó là **lỗi cấu hình/hạ tầng xác thực**, không phải lý do tự bỏ xác thực client.

Tình huống:

| Sự cố | Việc không nên làm | Việc nên làm |
| --- | --- | --- |
| Secret manager timeout | Dùng `dev-secret` hardcoded | Fail closed, retry có giới hạn, kiểm cache hợp lệ nếu policy cho phép |
| Client secret bị AS từ chối | Tăng quyền grant hoặc bỏ auth | Dừng/giới hạn retry, cảnh báo rotation/registration |
| Certificate hết hạn | Tắt TLS certificate verification | Rotation đúng trust chain |
| Private key không truy xuất được | Chuyển sang client_id-only cho confidential client | Báo lỗi hạ tầng, không cấp token |
| Introspection credential của RS sai | Trả `401 invalid_token` cho mọi user | RS fail closed, ghi lỗi RS–AS riêng |
| Không thể cập nhật secret trên một replica | Tiếp tục trả credential cũ vô thời hạn | Cách ly/thay replica, đồng bộ version, kiểm thời hạn |
| Secret bị lộ trong log | Chỉ xóa log mà giữ credential | Cô lập, thu hồi/rotate, đánh giá phạm vi, xử lý retention |

### Fail closed có nghĩa gì?

- **AS:** không cấp access token theo một client authentication bắt buộc chưa thành công.
- **OAuth client:** không xin token bằng phương thức yếu thay thế không được cấp phép.
- **RS:** không coi opaque token `active: true` khi introspection thất bại và không có dữ kiện cache hợp lệ theo policy.
- **Hệ thống vận hành:** phân biệt `invalid_client` trong token endpoint với `invalid_token` của bearer token để không tạo vòng retry/refresh sai.

Một response `HTTP 401` từ **introspection endpoint** đối với credential RS sai **không chứng minh** access token người dùng bị thu hồi; phải chẩn đoán tại đúng ranh giới.

## 18. Bảo vệ log, trace, alert và audit

Credential thường bị lộ trong các hệ thống vận hành nhiều hơn người ta nghĩ. Cần thiết kế redaction **trước khi** dữ liệu tới logger, tracer hoặc error reporter.

Ví dụ nên ghi:

```json
{
  "event": "oauth_client_authentication_failed",
  "request_id": "req-63b2",
  "oauth_client_reference": "orders-backend",
  "issuer_reference": "auth-primary",
  "method": "client_secret_basic",
  "reason_code": "credential_rejected",
  "credential_version": "v3",
  "occurred_at": "2030-01-01T08:12:00Z"
}
```

**Không ghi** `client_secret`, `private_key`, access/refresh token, header `Authorization`, session cookie hoặc body `token=...` của introspection. Ngay cả token được mask 90% cũng có thể rò thông tin hoặc khiến hệ thống giữ lại dữ liệu không cần thiết; hãy dùng correlation ID hoặc fingerprint HMAC được bảo vệ khi thật sự cần.

Các metric hữu ích:

- Số lần **client authentication failure** phân loại theo AS, workload, phiên bản credential.
- Tuổi credential và thời gian còn tới hạn rotation/certificate expiry.
- Số replica còn dùng phiên bản credential cũ.
- Lỗi secret retrieval, timeout, permission denied, p95/p99.
- Những lần truy cập secret bất thường hoặc từ identity không mong đợi.
- Lỗi introspection HTTP `401`/`403` liên quan credential RS.
- Phát hiện secret xuất hiện trong log, image, repository hoặc artifact.

Metric và nhãn monitoring **không** được chứa raw secret hoặc access token. Hệ thống audit cũng cần RBAC, encryption và retention phù hợp.

## 19. Phát hiện rò credential và ứng phó sự cố

Giả sử secret của `orders-backend` xuất hiện trong log production. Một quy trình ứng phó có thể là:

1. **Xác định loại credential**: client secret, private key, access token hay refresh token; mỗi loại có phạm vi khác nhau.
2. **Cô lập đường lộ**: dừng logging thiếu redaction, giới hạn quyền đọc log/artifact.
3. **Thu hồi/rotate credential**: dùng phương thức AS và secret store hỗ trợ.
4. **Đánh giá token/grant liên quan**: các token đã cấp có cần thu hồi không, có dấu hiệu xin token bất thường không?
5. **Triển khai phiên bản mới**: xác minh tất cả replica dùng credential mới đúng cách.
6. **Kiểm tra phạm vi lộ**: source history, CI, backup, APM, crash dump, môi trường staging.
7. **Đo thời gian chặn được lạm dụng**: AS đã từ chối credential cũ chưa, cache/replica còn dùng không?
8. **Post-incident review**: sửa chính sách redaction, quyền truy cập và cảnh báo để tránh lặp lại.

**Đừng trì hoãn rotation chỉ vì chưa có bằng chứng attacker đã sử dụng secret.** Khi secret xuất hiện ở vị trí không được phép, cần xem nó có thể đã bị sao chép.

Nếu credential đã bị lộ vào Git history, thao tác viết commit xóa giá trị **không thu hồi credential**. Cần thay giá trị tại AS, cập nhật secret store và đánh giá nơi đã clone/fork hoặc sao lưu.

## 20. Tình huống thực tế: Orders và Payments

Một hệ thống thương mại điện tử dùng opaque token:

```text
Authorization Server: https://auth.example.com
Orders API audience: https://api.example.com/orders
Payments API audience: https://api.example.com/payments

OAuth Clients:
  checkout-web (public client hoặc dùng BFF)
  orders-backend (confidential)
  payments-worker (confidential)

Introspection Callers:
  orders-rs-introspector
  payments-rs-introspector
```

### 20.1. Browser checkout

Browser dùng authorization code + PKCE hoặc phiên với BFF theo thiết kế. **Không nhúng `orders-backend` client secret vào JavaScript**. Nếu dùng BFF, backend giữ credential riêng tại secret manager.

### 20.2. Orders backend xin token

Backend lấy secret từ secret manager bằng workload identity, xác thực client với AS theo phương thức đăng ký. AS kiểm grant, scope và resource trước khi cấp opaque token cho Orders audience.

### 20.3. Orders RS introspect token

Orders API sử dụng credential riêng `orders-rs-introspector` để gọi AS. AS phân quyền credential này chỉ được xem metadata cần thiết. RS kiểm `active`, audience Orders, scope, expiry và owner/tenant.

### 20.4. Orders gọi Payments

Orders không tự chuyển token chỉ dành cho Orders sang Payments. Nếu cần gọi Payments, phải xin token có Payments audience theo grant hợp lệ, có thể bằng token exchange nếu được hỗ trợ.

### 20.5. Credential introspection bị lộ

Nếu credential `orders-rs-introspector` bị lộ, cần thu hồi/rotate và đánh giá có bị lạm dụng truy vấn introspection hay không. **Không mặc định phải thu hồi mọi access token** nếu sự cố chỉ là credential truy vấn, nhưng cần đánh giá dữ liệu token đã có thể bị đọc, quyền caller và nguy cơ khác.

### 20.6. Credential xin token bị lộ

Nếu secret của `orders-backend` bị lộ, attacker có thể cố xác thực với AS để xin token mới trong những grant được phép. Xử lý cần bao gồm **rotate secret và xem xét các access token/refresh token/grant đã phát hành hoặc có dấu hiệu bất thường**.

Đây là ví dụ vì sao không nên chia sẻ một secret giữa token client và introspection caller: tách credential giúp hạn chế blast radius và hỗ trợ audit theo mục đích.

## 21. Ma trận kiểm thử credential storage

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Repo và Git history có scanner secret | Phát hiện và chặn credential bị commit |
| SPA bundle chứa client secret giả lập | Kiểm tra pipeline báo lỗi; không ship secret tĩnh |
| Container image/build history vô tình chứa secret | Chặn trước khi publish |
| Backend không có quyền đọc secret Payments | Secret store trả permission denied |
| Backend lấy secret đúng identity | Chỉ nhận đúng version được phép |
| Secret manager timeout | Backend không dùng fallback yếu; fail closed |
| Client secret bị AS thu hồi | Không xin token mới bằng secret cũ |
| Secret mới được triển khai một phần | Giám sát version theo replica; có rollback/transition an toàn |
| private_key_jwt ký bằng key cũ đã bị thu hồi | AS từ chối assertion cũ |
| mTLS certificate hết hạn | Không tắt TLS verification để vượt lỗi |
| RS introspection credential sai | Phân biệt lỗi AS–RS với token client inactive |
| Token inactive nhưng credential introspection hợp lệ | AS trả `active: false`, RS từ chối request |
| Client authentication hợp lệ nhưng audience sai | AS/RS vẫn từ chối theo policy tài nguyên |
| Access token bị log trong HTTP instrumentation | Redaction bảo đảm không xuất raw token |
| Secret bị log ở error path | Quy trình khẩn cấp rotate + sửa log |
| Quản trị viên chỉ có quyền xem deployment | Không đọc được raw client secret nếu không cần |
| Hai môi trường dùng nhầm chung secret | Báo lỗi policy/cấu hình |
| AS/secret store outage cùng lúc | Không cấp quyền hoặc bỏ kiểm token không có bằng chứng |
| Rotation khi nhiều replica chạy song song | Không có phiên bản bị kẹt dùng secret cũ sau thời hạn |
| Credential trong backup đã qua hạn retention | Có quy trình xóa/hủy phù hợp |

Các bài test cần bao gồm cả **negative cases**: không chỉ kiểm client hợp lệ lấy được token mà còn kiểm client thiếu secret, secret sai, bị thu hồi hoặc credential của RS không được phép introspect token ngoài phạm vi.

## 22. Checklist trước production

### Mô hình và phương thức client authentication

- [ ] Phân loại mỗi OAuth client là public/confidential theo khả năng bảo vệ credential.
- [ ] Không nhúng static client secret trong SPA/mobile/desktop package.
- [ ] Public client dùng luồng có PKCE theo chính sách; không coi PKCE là client authentication.
- [ ] Confidential client chọn phương thức auth được AS hỗ trợ và đăng ký rõ.
- [ ] Tách credential xin token khỏi credential gọi introspection khi thiết kế cho phép.

### Lưu trữ và phân phối

- [ ] Secret được sinh đủ mạnh, quản lý tập trung và không commit vào Git/image/artifact.
- [ ] Workload nhận credential qua secret manager hoặc cơ chế được đánh giá tương đương.
- [ ] Dùng identity của workload, TLS, RBAC và quyền tối thiểu.
- [ ] Tách dev/staging/prod, service, issuer và mục đích credential.
- [ ] Không log secret, private key, access/refresh token hay Authorization header.
- [ ] Kiểm quyền truy cập backup, debug, process memory và CI logs.

### Vòng đời và vận hành

- [ ] Có quy trình cấp, kích hoạt, version, rotation và thu hồi credential.
- [ ] Rotation được kiểm thử với nhiều replica/region; có kế hoạch overlap hoặc cutover phù hợp AS.
- [ ] Theo dõi hạn private key/certificate, phiên bản credential và lỗi client authentication.
- [ ] Thực hiện incident response khi secret lộ, không chỉ xóa đoạn log.
- [ ] Secret store hoặc AS lỗi không làm hệ thống bỏ xác thực.
- [ ] RS fail closed khi introspection không đáng tin; phân biệt `active: false` và lỗi credential RS.
- [ ] Kiểm issuer, audience, scope, expiry, sender binding và quyền nghiệp vụ cho opaque access token.

## 23. Câu hỏi tự kiểm tra

**1. `client_id` có phải là bí mật phải mã hóa như client secret không?**

Không. `client_id` là định danh OAuth client, không phải chứng cứ xác thực. Tuy có thể hạn chế tiết lộ metadata vận hành, không dùng `client_id` như password.

**2. Có thể nhúng `client_secret` trong mã nguồn SPA nếu đã minify hoặc obfuscate không?**

Không. Mã và dữ liệu gửi tới browser có thể bị đọc; SPA là public client theo khả năng giữ secret. Dùng authorization code + PKCE hoặc backend tin cậy tùy kiến trúc.

**3. Nếu AS lưu hash/verifier của client secret, tại sao backend client vẫn cần nơi cất secret gốc?**

Backend phải có khả năng trình/ sử dụng credential để xác thực; AS chỉ cần xác minh nó. Client và AS có **nhu cầu lưu khác nhau**.

**4. Vì sao không nên dùng một secret chung cho Orders, Payments và introspection?**

Vì một nơi lộ có thể làm lộ quyền của tất cả, khó phân quyền, rotation và audit theo mục đích. Tách credential giảm blast radius.

**5. Secret manager mã hóa at rest có bảo đảm an toàn khi process backend bị attacker chiếm không?**

Không. Process được phép đọc hoặc sử dụng secret có thể bị lạm dụng. Cần cô lập workload, RBAC, giám sát, hạn chế quyền và rotation.

**6. Lỗi HTTP `401` từ endpoint introspection khi RS credential sai có chứng minh access token người dùng sai không?**

Không. Đó là lỗi **RS–AS**. Token client chỉ bị coi là inactive khi AS trả một response introspection hợp lệ có `active: false`.

**7. Thay client secret có tự động thu hồi mọi access token đã cấp không?**

Không mặc nhiên. Phải xem chính sách AS và phạm vi sự cố; credential rotation và token revocation là hai hành động khác nhau.

**8. Với private_key_jwt, AS có cần lưu private key của client không?**

Thông thường không. AS cần public verification key/JWKS đáng tin; client bảo vệ private key.

**9. Nếu secret lộ trong Git history, chỉ xóa commit mới có đủ không?**

Không. Secret có thể đã bị sao chép. Cần thu hồi/rotate credential và đánh giá các bản sao, pipeline, artifact, token liên quan.

**10. Một public client dùng PKCE có thể được coi là đã xác thực danh tính client bí mật chưa?**

Không. PKCE hỗ trợ bảo vệ authorization code, không biến client ID hoặc ứng dụng công khai thành một confidential client.

**11. Secret store timeout và backend không còn credential hợp lệ. Có thể cho phép request tiếp theo để không downtime không?**

Không thể bỏ xác thực bắt buộc. Cần fail closed, retry có giới hạn hoặc sử dụng credential đã cache **còn hợp lệ** nếu policy cho phép.

**12. Opaque access token có entropy cao có giảm nhu cầu bảo vệ client secret không?**

Không. Hai giá trị bảo vệ hai ranh giới khác nhau. Secret client bị lộ có thể cho phép xin token **mới**, còn bearer token bị lộ có thể bị trình tại RS khi còn hiệu lực.

## 24. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): loại client, client identifier, client authentication, token endpoint và các grant.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): bảo vệ authorization code, đặc biệt cho public client.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523.html): JWT client assertion và kiểm chứng chữ ký.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): xác thực client qua mTLS và token ràng buộc chứng chỉ.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): xác thực/phân quyền caller introspection và xác minh opaque token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bảo vệ access token bearer và thông báo lỗi.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): cấp token hướng audience/resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): đổi token theo nguồn/đích và grant hợp lệ.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): khuyến nghị bảo mật OAuth hiện đại.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): các nguyên tắc quản lý bí mật, least privilege, rotation và audit.

> **Ghi nhớ:** Credential storage trong OAuth 2.0 không chỉ là nơi cất một client secret. Nó là **ranh giới bảo vệ danh tính client và quyền sử dụng AS**, từ lúc tạo credential, phân phối cho workload, lưu trong runtime, xoay vòng đến thu hồi khi có sự cố. Public client không thể giữ client secret tĩnh an toàn; confidential client phải bảo vệ secret/private key và xác thực đúng phương thức. Với opaque access token, **credential gọi introspection của RS** cần được quản lý riêng; xác thực client thành công không thay thế kiểm `active`, audience, scope, expiry và quyền tài nguyên.
