# Client secret trong OAuth 2.0: xác thực Client và bảo vệ bí mật

## 1. Client secret là gì, giải quyết bài toán nào?

Trong OAuth 2.0, **Client** là ứng dụng yêu cầu Authorization Server (AS) cấp quyền truy cập tài nguyên. AS cần biết **Client nào đang gửi yêu cầu**, nhất là tại **token endpoint** và những endpoint nhạy cảm khác. Với một số loại Client có khả năng bảo vệ bí mật, AS có thể cấp **client secret** làm credential dùng cho **client authentication**.

**Client secret** là một giá trị bí mật được liên kết với định danh Client (`client_id`). Khi Client gửi credential theo phương thức đã đăng ký, AS kiểm tra credential đó để xác thực Client. Đây là cơ chế **xác thực ứng dụng tại AS**, không phải đăng nhập người dùng và không trực tiếp chứng minh quyền gọi một API bất kỳ.

Ví dụ dịch vụ `report-worker` định kỳ gọi `reports-api`. AS đăng ký:

```text
client_id          = report-worker
client_secret      = <giá trị ngẫu nhiên bí mật do AS cấp>
token_endpoint_auth_method = client_secret_basic
allowed_grant_type = client_credentials
allowed_scope      = reports.generate
allowed_resource   = https://reports-api.example.test
```

Client gửi credential tới AS để xin access token. AS xác thực Client **và tiếp tục kiểm tra grant, scope, audience và chính sách** trước khi cấp token. Sau đó Client dùng **access token**, không dùng client secret, để gọi `reports-api`.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, access token có thể là **opaque token**: Resource Server (RS) thường xác minh qua **token introspection (RFC 7662)**. Client secret nằm ở **bước xác thực Client với AS** hoặc đôi khi được dùng để xác thực một RS/caller introspection có đăng ký phù hợp; nó **không phải nội dung cần đọc từ opaque access token**.

> **Nguyên tắc cốt lõi:** Client secret giúp AS xác thực một Client có thể giữ bí mật. Nó **không thay thế** xác thực người dùng, kiểm tra authorization grant, PKCE, xác minh access token tại RS, scope, audience hoặc phân quyền trên dữ liệu cụ thể.

## 2. Phân biệt client secret với các credential và định danh khác

| Thành phần | Ai sử dụng? | Mục đích | Có phải bí mật không? |
| --- | --- | --- | --- |
| `client_id` | Client, AS | Định danh Client đã đăng ký | **Không**; thường là định danh công khai |
| **Client secret** | Client có thể giữ bí mật → AS | Xác thực Client bằng phương thức shared secret | **Có** |
| **Access token** | Client → Resource Server | Trình credential cho quyền truy cập API | **Có**, nhất là Bearer token |
| **Refresh token** | Client → token endpoint của AS | Xin access token mới theo grant còn hợp lệ | **Có** |
| **Mật khẩu người dùng** | Người dùng → hệ thống xác thực danh tính | Xác thực người dùng, không phải Client | **Có**, nhưng không dùng thay client secret |
| **Authorization code** | Client → AS sau bước authorization | Đổi code lấy token, chịu các ràng buộc flow | **Nhạy cảm và ngắn hạn** |
| **PKCE code verifier** | Client → AS khi đổi authorization code | Chứng minh yêu cầu đổi code khớp với khởi tạo flow | **Giữ kín trong thời gian flow**, không phải client secret |

Một `client_id` giống như tên đăng ký ứng dụng, **không phải mật khẩu**. Chỉ biết `client_id=report-worker` không đủ để giả làm một confidential Client nếu AS yêu cầu client authentication.

Ngược lại, **có client secret hợp lệ chưa đồng nghĩa Client được thực hiện mọi hành động**. AS có thể từ chối `scope=admin.write`, một resource không được đăng ký hoặc grant không được phép, dù credential đúng.

Đừng nhầm **Client Authentication** tại AS với việc RS nhận request:

```text
Client  --(client_id + client_secret)--> AS /token
Client  --(Bearer opaque access token)--> RS /protected-api
RS      --(credential của chính RS)----> AS /introspect
```

Ba đường giao tiếp phục vụ **ba mục đích khác nhau** và có thể dùng các credential riêng biệt.

## 3. Confidential Client và Public Client: điều kiện quyết định

RFC 6749 phân biệt Client dựa trên khả năng **giữ credential bí mật**, không đơn giản dựa trên tên loại ứng dụng.

| Loại Client | Ví dụ | Có thể tin client secret là bí mật không? |
| --- | --- | --- |
| **Confidential Client** | Backend web/BFF hoặc service backend kiểm soát môi trường chạy | Có thể, nếu secret chỉ tồn tại ở môi trường server được bảo vệ |
| **Public Client** | Single-page application (SPA) chạy JavaScript trong trình duyệt | **Không**; mã/script và giá trị nhúng có thể bị đọc |
| **Public Client** | Ứng dụng mobile/desktop phân phối binary đến thiết bị người dùng | **Không thể dựa vào một shared secret nhúng trong ứng dụng** |
| **Client nhiều thành phần** | Frontend SPA + backend giữ token/secret | Phân loại từng thành phần theo kiến trúc và ranh giới bảo mật thực tế |

### 3.1. Vì sao secret nhúng trong SPA hoặc mobile không xác thực được ứng dụng?

Khi cùng một `client_secret` được đóng gói trong bundle JavaScript hoặc binary phát cho mọi người dùng, người dùng hoặc kẻ tấn công có thể:

1. Tải bundle hoặc trích xuất mã ứng dụng.
2. Tìm giá trị trong source, network trace, memory hoặc binary.
3. Sao chép credential và gửi request trực tiếp đến AS.

Khi đó AS không thể coi việc ai đó biết giá trị đó là **bằng chứng một Client duy nhất đang chạy trong môi trường được bảo vệ**.

```text
SAI:
const CLIENT_SECRET = "secret-in-browser-bundle";

SAI:
Đưa cùng một client secret vào mọi bản cài mobile
rồi coi nó là bí mật không ai ngoài ứng dụng biết.
```

Thay vào đó, public Client thường dùng **Authorization Code Flow + PKCE** và các biện pháp bảo vệ token phù hợp. **PKCE không phải client secret**; nó bảo vệ authorization code flow trước việc một bên khác lấy code rồi đổi token mà không có code verifier tương ứng. Với confidential Client, PKCE và xác thực Client có thể **được dùng cùng nhau**.

### 3.2. Khi nào một frontend có thể dùng kiến trúc giữ secret?

Trong mô hình **Backend for Frontend (BFF)**, trình duyệt giao tiếp với backend qua phiên được bảo vệ; chính backend giữ client secret và thực hiện token exchange với AS. Trình duyệt **không được tải client secret**, và backend không coi session cookie của người dùng là client secret.

Việc chuyển secret từ frontend lên server không giải quyết mọi rủi ro: còn phải chống XSS/CSRF theo kiến trúc, bảo vệ session, token store, HTTP redirect và quyền của backend.

## 4. Vòng đời client secret: đăng ký, cấp phát, sử dụng và hủy

Client secret cần được quản lý như một credential có vòng đời:

```mermaid
flowchart LR
    A[Đăng ký Client và phương thức xác thực] --> B[Cấp secret ngẫu nhiên]
    B --> C[Lưu an toàn ở Client và AS]
    C --> D[Xác thực Client tại AS]
    D --> E{Cần rotation?}
    E -- Không --> D
    E -- Có --> F[Cấp secret mới]
    F --> G[Triển khai secret mới, giới hạn overlap]
    G --> H[Thu hồi secret cũ]
    H --> D
    D --> I[Khóa/hủy Client khi không còn dùng]
```

Tại bước đăng ký, AS cần lưu các thuộc tính liên quan:

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| `client_id` | `report-worker` | Định danh Client |
| Client type | Confidential | Quyết định yêu cầu bảo vệ credential |
| Token endpoint auth method | `client_secret_basic` | Cách Client chứng minh credential |
| Allowed grant types | `client_credentials` | Không cho phép grant tùy ý |
| Allowed scopes | `reports.generate` | Giới hạn quyền phát hành token |
| Allowed resources/audiences | `reports-api` | Tránh token dùng sai API |
| Secret state | Active, rotating, revoked | Quản trị credential theo chính sách |
| Secret metadata | Thời điểm tạo/hết hạn, owner, version | Rotation, audit và cảnh báo |

Các trạng thái/field trong bảng là **ví dụ quản trị nội bộ**, không phải schema bắt buộc của RFC 6749.

### Không cấp secret vô thời hạn mặc định

OAuth 2.0 không ấn định một thời hạn sống cố định cho mọi client secret. Tổ chức cần quyết định **thời hạn, cơ chế rotation, quy trình thu hồi và chủ sở hữu** dựa trên rủi ro. Một secret không dùng trong nhiều tháng hoặc thuộc Client đã bị xóa nên được thu hồi theo chính sách.

## 5. Phương thức `client_secret_basic` theo RFC 6749

Với confidential Client được AS cấp một shared secret, cách dùng phổ biến là **HTTP Basic client authentication** tại token endpoint. RFC 6749 mục 2.3.1 yêu cầu AS hỗ trợ HTTP Basic để xác thực các Client được cấp mật khẩu theo cơ chế đó; một AS có thể hỗ trợ thêm phương thức khác.

### 5.1. Request mẫu

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-form-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports.generate
```

Trong `Authorization: Basic ...`, Client truyền cặp định danh và secret theo cú pháp HTTP Basic. **Lưu ý về encoding:** OAuth 2.0 quy định `client_id` và `client_secret` trước tiên được encode bằng thuật toán `application/x-www-form-urlencoded`, sau đó dùng làm username/password của HTTP Basic. Không chỉ nối tùy ý hai chuỗi thô nếu chúng có ký tự đặc biệt.

Ví dụ cú pháp ở dạng khái niệm:

```text
client_id     -> form_encode(client_id)
client_secret -> form_encode(client_secret)
basic_input   = form_encode(client_id) + ":" + form_encode(client_secret)
header        = "Authorization: Basic " + base64(basic_input)
```

**Base64 không mã hóa bảo mật**. Một HTTP Basic credential có thể giải mã dễ dàng; **HTTPS/TLS và bảo vệ credential** là bắt buộc trong thiết kế thực tế. Không sao chép `Authorization` header này vào log, trace, screenshot, ticket hỗ trợ hoặc thông báo lỗi.

### 5.2. Vì sao nên tách credential khỏi body khi có thể?

`client_secret_basic` truyền credential qua header chuyên dụng; nhiều middleware có khả năng che `Authorization` trước khi log. Dù vậy, proxy/APM cấu hình sai vẫn có thể ghi lại header. Không mặc định dùng header là đủ an toàn nếu không có TLS, chính sách redact và phân quyền.

Một Client **không được dùng đồng thời nhiều cơ chế client authentication trong cùng request** khi giao thức/phương thức không cho phép. Ví dụ không nên vừa gửi `Authorization: Basic` vừa thêm `client_secret` trong body rồi hy vọng AS tự chọn bản “đúng hơn”.

## 6. `client_secret_post`: có thể được hỗ trợ nhưng có đánh đổi

RFC 6749 cho phép AS **có thể** hỗ trợ gửi credential qua các tham số body như `client_id` và `client_secret`. Phương thức này thường được gọi là `client_secret_post`:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.generate&client_id=report-worker&client_secret=<secret-form-encoded>
```

Đây là **ví dụ giao thức**, không phải đề xuất nên dùng mặc định. RFC 6749 đánh giá cách gửi credential trong request body là **NOT RECOMMENDED** và khuyến nghị hạn chế sử dụng cho Client không thể dùng HTTP Basic trực tiếp. Nếu AS yêu cầu `client_secret_post`, cần bảo vệ body khỏi log, APM, proxy, error reporting và các middleware tự ghi request.

| Vấn đề | `client_secret_basic` | `client_secret_post` |
| --- | --- | --- |
| Credential nằm ở đâu? | Header `Authorization` | Form body |
| Có phải HTTPS vẫn cần? | **Có** | **Có** |
| Có thể bị ghi log? | Có, nếu log header | Có, nếu log body |
| Được coi là phương thức mặc định tốt hơn khi dùng shared secret? | Thường ưu tiên | Chỉ dùng khi AS/hợp đồng hỗ trợ và có lý do rõ |
| Có thay đổi quyền Client? | Không | Không |

**Không bao giờ gửi client secret trong query string**, vì URL thường đi vào access log, monitoring, lịch sử và có nguy cơ rò rỉ khi chuyển tiếp.

## 7. Client secret trong các OAuth grant

### 7.1. Client Credentials Grant

Đây là trường hợp điển hình: confidential Client dùng credential riêng để AS cấp access token phục vụ **quyền của chính Client**.

```mermaid
sequenceDiagram
    autonumber
    participant C as report-worker / Client
    participant A as Authorization Server
    participant R as reports-api / RS
    C->>A: POST /token + client_secret_basic
    A->>A: Xác thực Client, kiểm tra grant, scope và audience
    alt Credential và grant hợp lệ
        A-->>C: Opaque access token + expires_in
        C->>R: POST /reports + Bearer access token
        R->>A: POST /introspect + credential của RS
        A-->>R: active, client_id, scope, aud, exp
        R-->>C: Kết quả sau khi kiểm tra quyền
    else Credential/grant không hợp lệ
        A-->>C: OAuth error
    end
```

Client secret đúng **không ép AS cấp token cho mọi scope**. Ví dụ nếu `report-worker` chỉ được `reports.generate`, AS không được cấp thêm `users.delete` chỉ vì Client đã chứng minh credential.

### 7.2. Authorization Code Flow + PKCE

Một **confidential web Client** có thể phải xác thực bằng client secret khi đổi authorization code tại token endpoint, **đồng thời** cung cấp `code_verifier` để thỏa PKCE:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-code-verifier>
```

**PKCE và client authentication xử lý các rủi ro khác nhau.** PKCE chứng minh request đổi code gắn với phiên khởi tạo authorization flow; client secret giúp AS xác thực confidential Client. Một public Client dùng PKCE không vì thế mà có thể tự bảo vệ shared secret đặt trong browser.

### 7.3. Refresh Token Grant

Khi confidential Client dùng refresh token xin access token mới, AS cần xác thực Client theo chính sách và kiểm tra refresh token có được cấp cho chính Client đó không:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_A&scope=orders.read
```

Một Client có secret đúng nhưng đưa refresh token thuộc Client khác **không được nhận token mới**. Ngược lại, nếu secret bị lộ nhưng kẻ tấn công không có refresh token, nó chưa chắc thực hiện được refresh grant, song vẫn có thể lợi dụng các grant khác mà Client được phép, như `client_credentials`.

## 8. Client authentication tại introspection endpoint

Với **opaque access token**, RS có thể gọi **token introspection endpoint (RFC 7662)** để hỏi AS token còn hoạt động và có metadata gì. Introspection có thể lộ `scope`, `sub`, `aud` và trạng thái của token nên endpoint phải **được bảo vệ**.

Trong một kiến trúc, RS được AS đăng ký làm **introspection caller** và sử dụng một credential bí mật tương tự client secret:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_access_example&token_type_hint=access_token
```

Ở đây:

- `token` trong body là **access token của Client đang được RS kiểm tra**.
- Credential trong `Authorization: Basic ...` là **credential để RS xác thực với AS**; chỉ dùng nó khi AS đã đăng ký/hỗ trợ phương thức tương ứng.
- AS cần **xác thực và phân quyền** caller introspection, giới hạn metadata được tiết lộ.
- RS vẫn phải kiểm tra `active`, issuer, audience, thời hạn, scope và quyền đối với request đang xử lý.

**Không dùng client secret của frontend hoặc secret ở token endpoint như một “quyền universal” để mọi RS đọc mọi token**. Có thể cần các credential/đăng ký tách biệt theo RS, issuer, tenant hoặc phạm vi quyền introspection.

### Không phải RS nào cũng dùng client secret

AS có thể bảo vệ introspection bằng mTLS hoặc phương thức khác. RFC 7662 không quy định rằng **mọi Resource Server bắt buộc có một client secret**. Điều bắt buộc về mặt thiết kế là **bên hỏi được xác thực và được phép hỏi thông tin token phù hợp**.

## 9. AS xác minh client secret như thế nào?

Một request có `client_id` và secret phải được AS kiểm tra qua **phương thức đã đăng ký**, không chỉ so sánh một chuỗi trong controller.

```mermaid
flowchart TD
    A[Request đến token/introspection endpoint] --> B{HTTPS và endpoint đúng?}
    B -- Không --> X[Từ chối]
    B -- Có --> C[Trích xuất duy nhất client auth method]
    C --> D{Phương thức được phép cho Client?}
    D -- Không --> Y[Client auth thất bại]
    D -- Có --> E[Tra thông tin đăng ký Client]
    E --> F{Secret hợp lệ và chưa thu hồi?}
    F -- Không --> Y
    F -- Có --> G{Client active và được phép tại endpoint?}
    G -- Không --> Z[Từ chối theo chính sách]
    G -- Có --> H[Tiếp tục kiểm tra grant/token và scope]
```

Kiểm tra tối thiểu tại AS:

1. Xác định **Client registration** đáng tin cậy theo `client_id` và trust domain.
2. Bảo đảm request dùng phương thức auth Client đã đăng ký (ví dụ `client_secret_basic`).
3. Xác minh secret với dữ liệu lưu an toàn; chỉ chấp nhận secret **active**, chưa bị revoke hoặc hết hạn.
4. Kiểm tra Client còn hoạt động, được phép gọi endpoint và dùng grant tương ứng.
5. Kiểm tra **scope, audience/resource, grant, refresh token** hoặc quyền introspection tùy loại request.
6. Áp dụng rate limiting, chống brute-force và ghi audit không chứa credential.

AS không nên cho phép **bypass authentication** chỉ vì request đến từ IP nội bộ hoặc kèm một `client_id` có vẻ hợp lệ. Một lỗi hay gặp là nhận `client_secret_post` ngay cả khi Client được đăng ký chỉ cho `client_secret_basic`, dẫn đến chính sách xác thực không nhất quán.

### Lưu secret ở phía AS

Nếu AS chỉ cần **xác minh** một client secret, có thể lưu **bản dẫn xuất một chiều** (ví dụ hash/HMAC phù hợp) thay vì bắt buộc lưu secret thô. Với secret có entropy mạnh, một digest/HMAC được quản trị khóa đúng có thể phù hợp; nếu credential yếu do con người chọn, cần biện pháp chống đoán và thuật toán lưu trữ mật khẩu phù hợp. Kiểm tra bí mật nên tránh rò thông tin qua thời gian so sánh hoặc thông báo lỗi.

Một số giao thức/phương thức cụ thể có thể cần secret khả dụng ở dạng khóa để tính MAC hoặc thực hiện chức năng khác. Vì vậy **không được áp đặt một schema lưu trữ cho mọi phương thức client authentication**; hãy thiết kế theo cách xác minh thực sự được dùng, với nguyên tắc hạn chế quyền và bảo vệ khóa.

## 10. Sinh, phân phối và bảo quản client secret

### 10.1. Tạo giá trị khó đoán

Client secret nên có entropy đủ cao, được sinh bằng **CSPRNG**. Không dùng timestamp, `Math.random()`, tên Client cộng năm, mật khẩu mặc định hay một chuỗi “trông phức tạp” nhưng có quy luật.

Ví dụ minh họa sử dụng Node.js:

```javascript
import { randomBytes } from "node:crypto";

function generateStrongClientSecret() {
  // 32 byte = 256 bit ngẫu nhiên là một lựa chọn ví dụ,
  // không phải độ dài cố định do OAuth 2.0 bắt buộc.
  return randomBytes(32).toString("base64url");
}
```

Độ dài thực tế phụ thuộc chính sách AS, CSPRNG và nguy cơ tấn công. Secret phải được **cấp phát, phân phối và lưu qua kênh được bảo vệ**. Không trả secret nhiều lần từ một dashboard hoặc API không có quyền quản trị rõ ràng.

### 10.2. Lưu ở phía Client

| Môi trường | Cách tiếp cận |
| --- | --- |
| Backend trong cloud | Secret manager/KMS-integrated store, quyền đọc theo workload identity |
| Kubernetes | Secret store có mã hóa/phân quyền thích hợp; hạn chế mount/env và audit |
| CI/CD | Secret vault và workload credential; không in secret ra build log |
| On-prem service | Vault/HSM hoặc cơ chế quản lý bí mật được doanh nghiệp phê duyệt |
| Browser/mobile public Client | **Không coi shared client secret nhúng là an toàn**; dùng OAuth flow phù hợp |

**Environment variable** có thể là kênh triển khai trong một số môi trường nhưng không tự đảm bảo an toàn: biến môi trường vẫn có thể xuất hiện trong process dump, cấu hình pod, diagnostic hoặc công cụ quản trị. Secret manager với rotation và quyền truy cập hẹp thường tốt hơn hardcode hay commit vào repository.

### 10.3. Không làm rò secret qua vận hành

- Không commit vào Git, file cấu hình công khai, Docker image layer hoặc frontend bundle.
- Không đưa client secret vào URL, log, HTTP error body, trace, screenshot, ticket hoặc chat hỗ trợ.
- Không ghi nguyên header `Authorization` khi log request tới AS.
- Hạn chế người và dịch vụ có quyền xem secret, phân biệt môi trường dev/staging/production.
- Không dùng **cùng một secret** cho nhiều Client hoặc môi trường nếu không có lý do và kiểm soát đặc biệt.
- Chú ý bản backup, crash report, heap dump, APM và pipeline build.

## 11. Secret rotation không làm gián đoạn dịch vụ

Client secret có thể cần đổi định kỳ, khi nhân viên quản trị rời nhóm, khi nghi ngờ rò rỉ hoặc khi thay chính sách bảo mật. Rotation an toàn phải xét cả **AS** và **những instance Client** đang dùng secret.

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / Secret Manager
    participant A as Authorization Server
    participant C1 as Client instance 1
    participant C2 as Client instance 2
    O->>A: Đề nghị cấp secret phiên bản v2
    A-->>O: Secret v2 qua kênh quản trị được bảo vệ
    Note over A: Nếu chính sách hỗ trợ overlap, v1/v2 cùng hợp lệ tạm thời
    O->>C1: Triển khai secret v2
    O->>C2: Triển khai secret v2
    C1->>A: Token request bằng v2
    A-->>C1: Thành công nếu grant và policy hợp lệ
    C2->>A: Token request bằng v2
    A-->>C2: Thành công nếu grant và policy hợp lệ
    O->>A: Thu hồi v1 sau khi xác minh rollout
    A->>A: Chặn xác thực bằng secret v1
```

### Các bước triển khai

1. **Kiểm kê:** xác định Client ID, owner, môi trường, workload đang sử dụng và auth method.
2. **Cấp secret mới:** qua giao diện/API quản trị đã xác thực, có audit; không thay secret trong file nguồn.
3. **Triển khai có kiểm soát:** secret manager cập nhật Client, rollout các instance và kiểm tra token request.
4. **Giới hạn overlap (nếu AS cho phép):** hai secret có thể cùng hợp lệ ngắn hạn để tránh downtime. Khoảng này làm tăng số credential sử dụng được, nên cần ngắn và được giám sát.
5. **Thu hồi secret cũ:** xác minh không còn instance dùng v1; vô hiệu hóa v1 tại AS và cảnh báo nếu vẫn có yêu cầu bằng v1.
6. **Dọn và kiểm toán:** gỡ v1 khỏi vault, pipeline, cấu hình phụ, backup theo chính sách.

**Không giả định mọi AS hỗ trợ hai secret đồng thời.** Nếu AS chỉ cho một secret active, cần kế hoạch cutover đồng bộ, hoặc chuyển sang phương thức client authentication thích hợp hơn, với biện pháp hạn chế gián đoạn.

### Rotation secret có thu hồi access token đã phát không?

**Không tự động trong mọi hệ thống.** Thay secret làm thay đổi khả năng **Client xác thực trong các request tương lai**. Các opaque access token đã phát vẫn có thể còn hiệu lực đến hết hạn hoặc khi AS/chính sách thu hồi. Nếu secret bị lộ nghiêm trọng, cần cân nhắc **thu hồi grant, refresh token và access token liên quan** theo khả năng AS và mô hình đe dọa.

## 12. Xử lý sự cố lộ client secret

Với một confidential Client dùng `client_credentials`, kẻ tấn công có client secret có thể cố xin access token **nhân danh Client** ở những grant/scope mà AS cho phép. Mức độ ảnh hưởng phụ thuộc quyền đã cấp, các ràng buộc bổ sung và việc kẻ tấn công có được quyền truy cập mạng/khóa khác hay không.

Kịch bản: secret `report-worker` vô tình xuất hiện trong CI log:

| Bước | Hành động | Vì sao |
| --- | --- | --- |
| **Phát hiện** | Xác định secret nào lộ, Client ID, môi trường và thời điểm | Khoanh vùng tác động |
| **Chặn tiếp tục rò** | Hạn chế quyền xem/xóa log theo quy trình bảo toàn bằng chứng | Tránh tiếp tục phát tán credential |
| **Thu hồi/rotate** | Vô hiệu hóa secret cũ và phát mới qua quy trình an toàn | Ngăn request xác thực bằng credential cũ |
| **Đánh giá token đã cấp** | Kiểm tra các grant/scope/audience; revoke token/refresh token liên quan khi cần | Secret rotation không luôn chặn token đã phát |
| **Điều tra** | Kiểm tra token endpoint, grant, nguồn request, tần suất bất thường, access tại RS | Tìm dấu hiệu lạm dụng |
| **Phòng ngừa** | Cấu hình log redaction, secret scanning, hạn chế quyền CI/CD | Tránh lặp lại |

**Không trả secret vừa lộ trong báo cáo sự cố hoặc log điều tra**. Sử dụng định danh secret/phiên bản và request ID đã kiểm soát. Với hệ thống nhiều Client, **không vô hiệu hóa hàng loạt không cần thiết** nếu chưa đánh giá phạm vi, nhưng cũng không trì hoãn thu hồi secret có bằng chứng bị lộ.

## 13. Những lựa chọn thay thế shared client secret

Client secret là một cách xác thực Client, **không phải lựa chọn tối ưu cho mọi môi trường và mức rủi ro**.

| Phương thức | Nguyên lý | Điểm mạnh và giới hạn |
| --- | --- | --- |
| `client_secret_basic` | Shared secret qua HTTP Basic đến AS | Đơn giản; phải phân phối, lưu và rotation secret |
| `client_secret_post` | Shared secret trong form body | Phụ thuộc AS, dễ lộ qua log body; không nên mặc định dùng |
| `private_key_jwt` | Client ký JWT assertion bằng khóa riêng đã đăng ký; AS kiểm chữ ký | Không cần shared secret ở cả hai bên; phải bảo vệ private key, chống replay assertion, quản lý khóa |
| **mTLS client authentication** (RFC 8705) | Client trình chứng chỉ trong kết nối TLS hai chiều | Phù hợp môi trường máy-máy kiểm soát PKI; vận hành chứng chỉ phức tạp |
| **Public Client + PKCE** | Không dùng shared secret làm bằng chứng Client giữ kín | Phù hợp browser/mobile; cần bảo vệ flow, token và rủi ro thiết bị/XSS |

`private_key_jwt` là một phương thức client authentication dựa trên JWT assertion, được mô tả trong các profile liên quan như RFC 7523 và tài liệu OIDC áp dụng. **Không nhầm với JWT access token**: JWT assertion dùng để xác thực Client tại AS, không phải bearer token được phát để gọi RS.

**DPoP** có thể ràng buộc access/refresh token với khóa của bên gửi trong các hệ thống hỗ trợ, nhưng **không tự thay thế mọi yêu cầu client authentication** của một confidential Client. Tương tự, PKCE bảo vệ authorization code flow nhưng không chứng minh Client có một shared secret được bảo vệ.

Khi chọn phương thức, cân nhắc: môi trường Client có giữ bí mật được không, khả năng quản lý khóa/cert, yêu cầu chống replay, mức rủi ro nếu credential bị lộ và tính tương thích với AS.

## 14. Client secret liên quan thế nào đến opaque token, JWT và introspection?

Client authentication và **định dạng access token** là hai quyết định khác nhau:

| Chủ đề | Opaque access token | JWT access token |
| --- | --- | --- |
| Client có thể dùng client secret để xin token? | **Có** nếu là confidential Client và AS hỗ trợ | **Có** với cùng điều kiện |
| Client secret nằm trong access token? | **Không nên/không cần** | **Không được nhúng shared client secret vào claim** |
| RS xác minh token bằng gì? | Introspection hoặc cơ chế trạng thái tin cậy | Thường chữ ký và claim, cùng ràng buộc và chính sách |
| Cần kiểm tra scope/audience/expiry? | **Có** | **Có** |
| Thu hồi secret có tự vô hiệu hóa access token? | Không bảo đảm | Không bảo đảm |
| Khi AS mất kết nối? | Introspection cache miss có thể không xác minh được | RS có thể xác minh cục bộ nếu có khóa/metadata hợp lệ, tùy chính sách |

Nếu RS dùng opaque token và introspection, **client secret của OAuth Client** không được coi là nguồn metadata xác minh. AS đánh giá token, rồi RS chỉ chấp nhận kết quả introspection từ **endpoint tin cậy**, được bảo vệ, có `active`, audience/scope/time và các ràng buộc cần thiết.

Một client secret bị đánh cắp và dùng để xin access token mới có thể tạo ra các **opaque token hoàn toàn hợp lệ về mặt giao thức**. Vì vậy an ninh không chỉ nằm ở khâu RS introspection mà phải được xây từ **đăng ký Client, cấp quyền tối thiểu, xác thực Client, giám sát token issuance và giới hạn quyền API**.

## 15. Scope, audience và grant vẫn là hàng rào sau client authentication

Xác thực Client trả lời **“request đến từ Client có credential hợp lệ không?”**. Nó không trả lời các câu hỏi:

- Client có được phép dùng `client_credentials` hoặc `refresh_token` grant không?
- Token được phát cho **resource/audience** nào?
- Client được yêu cầu scope `reports.generate` hay `admin.delete`?
- Một người dùng có consent/quyền hợp lệ hay không?
- Token có bị hết hạn, revoke hoặc ràng buộc sender không?
- RS có cho phép thao tác trên bản ghi cụ thể không?

Ví dụ AS kiểm tra secret hợp lệ cho `report-worker` nhưng Client yêu cầu:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <valid-report-worker-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments.refund&resource=https%3A%2F%2Fbilling-api.example.test
```

AS **không được cấp token cho billing-api với `payments.refund` chỉ vì secret đúng**. Phải từ chối scope/resource/grant không được phép theo chính sách.

RFC 8707 mô tả **resource indicators** khi yêu cầu token trong những hệ thống hỗ trợ. `resource` là một **yêu cầu của Client**, không tự chứng minh token sẽ được cấp cho resource đó. RS sau này vẫn phải xác minh audience, scope và quyền.

## 16. Phân biệt lỗi `invalid_client`, `invalid_grant` và lỗi API

Khi AS nhận yêu cầu token, loại lỗi cho biết thất bại ở bước nào.

| Tình huống | Ví dụ | OAuth error / kết quả thường gặp |
| --- | --- | --- |
| Client secret sai hoặc phương thức xác thực không hợp lệ | Secret không khớp, Client bị thu hồi | `invalid_client` |
| Client chưa được phép dùng grant này | Client cố dùng grant bị cấm | `unauthorized_client` |
| Request thiếu hoặc trùng tham số | Không có `grant_type` | `invalid_request` |
| Scope xin không hợp lệ | Xin `admin.write` ngoài chính sách | `invalid_scope` khi phù hợp |
| Refresh token hết hạn, revoke hoặc thuộc Client khác | Secret đúng nhưng refresh token không được chấp nhận | `invalid_grant` |
| Token endpoint bị lỗi hạ tầng | Timeout, `5xx` | Lỗi vận hành; không mặc định Client credential sai |
| RS nhận access token sai hoặc hết hạn | `active:false` sau introspection | RS thường trả `401 invalid_token` |
| RS nhận token hợp lệ nhưng thiếu scope | Không có `orders.write` | RS thường trả `403 insufficient_scope` |

Ví dụ AS từ chối Client authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-endpoint"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

Với **Client dùng HTTP Authorization header**, RFC 6749 yêu cầu AS phản hồi `401` cùng `WWW-Authenticate` phù hợp khi xác thực Client thất bại. Với một số hình thức khác, HTTP status theo quy tắc lỗi OAuth có thể khác; không suy ra mọi `invalid_client` luôn luôn là `401` trong mọi hoàn cảnh.

**Không log hoặc trả về secret sai trong lỗi JSON**. Cũng không nên làm lộ “Client ID tồn tại nhưng secret chưa đúng” qua thông báo quá chi tiết hoặc khác biệt thời gian dễ khai thác. Client cần xử lý `invalid_client` bằng cách kiểm tra credential/rotation/config, **không retry vô hạn** để tránh khóa tài khoản hoặc tăng tải AS.

## 17. Ví dụ mã nguồn: confidential Client gọi token endpoint

Đây là ví dụ **Node.js minh họa** cách lấy secret ở phía backend và tạo Basic credential theo encoding OAuth. Không triển khai trong JavaScript chạy ở browser. Trong production nên dùng thư viện OAuth phù hợp và tích hợp secret manager, connection management, audit và retry policy.

```javascript
function formEncodeComponent(value) {
  // URLSearchParams thực hiện application/x-www-form-urlencoded.
  // Lấy phần value sau "x="; không encode lại dấu % lần thứ hai.
  return new URLSearchParams([["x", value]]).toString().slice(2);
}

function oauthBasicHeader(clientId, clientSecret) {
  const encodedId = formEncodeComponent(clientId);
  const encodedSecret = formEncodeComponent(clientSecret);
  const pair = encodedId + ":" + encodedSecret;
  return "Basic " + Buffer.from(pair, "utf8").toString("base64");
}

async function requestOpaqueAccessToken({ clientId, clientSecret }) {
  const body = new URLSearchParams({
    grant_type: "client_credentials",
    scope: "reports.generate",
    resource: "https://reports-api.example.test" // Chỉ khi AS hỗ trợ RFC 8707
  });

  const response = await fetch("https://auth.example.test/token", {
    method: "POST",
    headers: {
      Authorization: oauthBasicHeader(clientId, clientSecret),
      "Content-Type": "application/x-www-form-urlencoded",
      Accept: "application/json"
    },
    body: body.toString(),
    signal: AbortSignal.timeout(2500)
  });

  // Không log headers, body, clientSecret hay access_token.
  if (!response.ok) {
    throw new Error("oauth_token_endpoint_failure_" + response.status);
  }

  const tokenResponse = await response.json();
  if (typeof tokenResponse.access_token !== "string" ||
      tokenResponse.access_token.length === 0 ||
      tokenResponse.token_type !== "Bearer") {
    throw new Error("invalid_oauth_token_response");
  }
  return tokenResponse;
}

// Chỉ ví dụ đầu vào server-side:
// await requestOpaqueAccessToken({
//   clientId: process.env.OAUTH_CLIENT_ID,
//   clientSecret: secretManager.read("report-worker/client-secret")
// });
```

Phần code trên giả định runtime hỗ trợ `fetch` và `AbortSignal.timeout`, không tự thêm cơ chế bảo mật môi trường. Client secret phải đến từ **kho bí mật được bảo vệ**, không được commit hoặc gửi xuống frontend. `resource` trong body chỉ phù hợp nếu AS hỗ trợ RFC 8707; nếu không, bỏ tham số và dùng hợp đồng audience khác đã cấu hình.

Một implementation thực còn cần kiểm soát response size, phân loại OAuth error JSON, giới hạn retry, kiểm tra body lỗi, bảo đảm không tự động chuyển credential qua redirect không tin cậy và giới hạn các endpoint AS có thể truy cập.

## 18. Giám sát và audit Client authentication

Đội vận hành cần quan sát việc Client bị từ chối xác thực, secret sắp hết hạn và hành vi bất thường mà **không làm lộ credential**.

| Chỉ số/sự kiện | Mục đích | Điều cần tránh |
| --- | --- | --- |
| `client_auth_success_total` | Đo tần suất Client authentication thành công | Không đính kèm raw secret |
| `client_auth_failure_total` theo `invalid_client`/method | Phát hiện secret sai, Client bị khóa hoặc tấn công đoán | Không log header Basic |
| `client_secret_rotation_due` | Cảnh báo thời hạn rotation theo chính sách | Không hiển thị secret ở dashboard |
| `client_secret_version_usage` | Xác định instance còn dùng phiên bản cũ | Dùng version ID, không dùng giá trị secret |
| `token_endpoint_latency_ms` p95/p99 | Đánh giá trải nghiệm xin token | Không ghi body request chứa credential |
| `token_issuance_total` theo grant/scope nhóm | Phát hiện Client xin quyền bất thường | Không tạo nhãn metadata cá nhân có cardinality cao |
| `introspection_auth_failures_total` | Giám sát credential giữa RS–AS | Không trộn với lỗi access token Client |
| `revocation_effectiveness_ms` | Đo thời gian từ revoke đến RS chặn token | Không chỉ đo lúc DB đổi cờ |

Log audit nên chứa Client ID, môi trường, auth method, secret version ID, nhóm kết quả, request ID và dấu thời gian khi phù hợp. Không log client secret, access/refresh token, assertion ký hoặc dữ liệu cá nhân ngoài mục đích cần thiết. Giới hạn thời gian lưu và phân quyền truy cập audit.

### Cảnh báo có ý nghĩa

Ví dụ sau một đợt rotation, tỉ lệ `invalid_client` tăng ở một cụm backend nhưng cụm khác vẫn thành công. Đây thường là dấu hiệu **rollout secret không đồng bộ**, chứ không phải lý do tắt client authentication. Kiểm tra phiên bản credential tại từng instance và endpoint AS mà nó đang gọi.

## 19. Checklist an ninh và kiểm thử client secret

| Kịch bản | Bước kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Credential hợp lệ | Client có secret đúng, grant và scope được phép | AS cấp token với quyền đúng chính sách |
| Secret sai | Gửi credential không khớp | AS trả lỗi xác thực, không cấp token |
| Không có secret khi bắt buộc | Confidential Client gọi token endpoint thiếu auth | AS từ chối |
| Phương thức auth sai | Đăng ký `client_secret_basic` nhưng gửi `client_secret_post` không được phép | AS từ chối theo policy |
| Gửi Basic và body secret cùng lúc | Hai cơ chế client auth trong một request | AS không chấp nhận yêu cầu mơ hồ |
| Secret đúng nhưng grant bị cấm | `client_credentials` không thuộc allowed grants | AS không cấp token |
| Secret đúng nhưng scope vượt quyền | Xin `payments.refund` không được đăng ký | AS không cấp quyền vượt chính sách |
| Secret đúng nhưng audience sai | Xin resource của API không được phép | AS từ chối/không cấp token cho resource đó |
| Client bị disabled/revoked | Credential còn đúng giá trị cũ | AS không chấp nhận Client |
| Encoding có ký tự đặc biệt | Secret chứa dấu `:`, `+`, `%` hoặc Unicode phù hợp | Basic encoding/decoding theo hợp đồng, không lỗi hoặc bỏ qua kiểm tra |
| Public Client nhúng secret | Phân tích frontend bundle/mobile binary | Không coi secret đó là bằng chứng confidential Client |
| Rotation có overlap | v1/v2 cùng hoạt động ngắn hạn nếu AS hỗ trợ | Các instance chuyển v2, sau đó v1 bị chặn |
| Rotation không overlap | AS chỉ chấp nhận một secret active | Cutover có kế hoạch, đo downtime và rollback phù hợp |
| Secret bị lộ | Mô phỏng phát hiện secret trong CI log | Có quy trình thu hồi, audit và đánh giá token đã cấp |
| Refresh token thuộc Client khác | Credential hợp lệ nhưng refresh token không đúng Client | AS từ chối refresh |
| Access token đã cấp trước khi rotate | Token còn hạn chưa revoke | RS áp dụng trạng thái/token policy, không suy ra tự mất hiệu lực |
| RS introspection auth sai | RS dùng credential introspection sai | AS không tiết lộ metadata, RS fail closed |
| AS timeout/`5xx` | Token request không có response | Client xử lý lỗi, không gửi secret sang endpoint lạ |
| Log/tracing | Kiểm tra gateway, APM, error reporter | Không chứa Basic header hoặc secret |
| Brute-force thử secret | Nhiều credential sai liên tiếp | Rate limit, giám sát, không làm lộ thông tin chi tiết |

Nên kết hợp **unit test encoding và parser**, **contract test với mock AS**, **tích hợp với AS thật** và **kiểm thử rotation trên nhiều instance Client**. Đánh giá cả token issuance lẫn tác động lên RS, không chỉ kiểm tra request token đầu tiên đã thành công.

## 20. Tình huống thiết kế: SPA, BFF và dịch vụ xử lý nền

Một ứng dụng thương mại có:

- **SPA** chạy trong trình duyệt để hiển thị đơn hàng;
- **BFF** quản lý phiên và thay mặt SPA gọi API;
- **background worker** tạo báo cáo hằng đêm;
- **orders-api** và **reports-api** bảo vệ dữ liệu bằng opaque access token.

### Phương án thiếu an toàn

SPA tải `CLIENT_SECRET` ngay trong JavaScript và tự gọi `/token`. Worker và BFF cùng sử dụng một secret chung. Mọi request tới AS đều được log nguyên header Basic để “debug”.

Rủi ro:

1. Người dùng có thể trích xuất client secret trong bundle.
2. Một secret bị lộ ảnh hưởng cả worker và BFF, phạm vi tác động khó xác định.
3. Header Basic trong log có thể được giải mã lấy credential.
4. Khó rotation độc lập từng workload và cấp scope/audience tối thiểu.

### Phương án có ranh giới rõ

1. **SPA** dùng flow dành cho public Client với PKCE khi kiến trúc yêu cầu; không nhận shared client secret.
2. **BFF** đăng ký thành confidential Client, giữ credential trong secret manager, quản lý session với browser và chỉ dùng token đúng audience.
3. **Background worker** có Client registration và credential riêng, chỉ được grant `client_credentials` với scope `reports.generate`.
4. **RS** nhận bearer opaque access token và introspect với AS bằng **credential/đăng ký introspection riêng phù hợp**, không dùng secret của SPA hay mặc định dùng secret worker.
5. **AS** xác minh Client, giới hạn grant/scope/audience, ghi audit và hỗ trợ rotation/thu hồi theo chính sách.
6. **RS** kiểm tra `active`, issuer, audience, scope, thời hạn, quyền bản ghi và fail closed khi không xác minh được.

### Bảng ranh giới credential

| Thành phần | Credential được phép giữ | Không được làm |
| --- | --- | --- |
| SPA/public Client | Thông tin flow/token trong phạm vi bảo vệ phù hợp | Giữ shared client secret như bằng chứng bí mật |
| BFF backend | Secret/khóa xác thực Client do AS cấp, token và session theo chính sách | Đưa secret xuống browser hoặc log |
| Background worker | Credential riêng, scope/resource hẹp | Mượn credential Client khác để được thêm quyền |
| Orders API | Credential introspection riêng nếu AS yêu cầu | Coi token `active:true` dùng được mọi API |
| Authorization Server | Client registry, trạng thái secret/grant/token | Chấp nhận secret sai hoặc bỏ qua chính sách sau xác thực |

**Câu hỏi thiết kế:** Nếu worker bị lộ client secret, AS và RS phải thực hiện gì để ngăn tiếp tục xin token và lạm dụng **những token đã phát trước sự cố**? Đâu là bước cần rotation credential, đâu là bước cần revocation và đâu là kiểm tra quyền trên mỗi request?

## 21. Những hiểu lầm thường gặp

1. **“`client_id` là đủ để xác thực Client.”** Không, đây thường chỉ là định danh công khai.
2. **“Mọi OAuth Client đều phải có client secret.”** Không. Public Client không thể dựa vào shared secret nhúng như bí mật.
3. **“Có PKCE thì không bao giờ cần client authentication.”** Không. Confidential Client có thể dùng cả hai.
4. **“Client secret chính là access token.”** Không. Secret xác thực Client với AS; access token dùng gọi RS.
5. **“Có secret đúng thì AS phải cấp mọi scope.”** Không. Grant, scope, resource và chính sách còn phải kiểm tra.
6. **“Base64 trong Basic đã mã hóa secret.”** Không. Basic cần TLS và bảo vệ log/credential.
7. **“Gửi secret qua body an toàn hơn trong mọi trường hợp.”** Không. `client_secret_post` có rủi ro log body và không được khuyến nghị mặc định.
8. **“Secret đổi là tất cả access token cũ bị thu hồi.”** Không mặc nhiên; cần chính sách AS.
9. **“RS dùng cùng client secret của mọi OAuth Client để introspect.”** Không nên; quyền introspection và loại caller phải được quản trị.
10. **“Secret an toàn vì không xuất hiện trong Git.”** Chưa đủ: nó có thể rò qua APM, heap dump, CI hoặc secret store phân quyền sai.
11. **“Client Credentials Grant xác thực người dùng cuối.”** Không. Token thường đại diện chính Client/service.
12. **“AS không sẵn sàng thì cho phép token để giữ uptime.”** Không. RS không có metadata còn hợp lệ phải fail closed.

## 22. Câu hỏi tự kiểm tra

1. Client secret khác `client_id`, access token và refresh token ở điểm nào?
2. Thế nào là confidential Client? Vì sao một SPA không thể giữ shared secret làm bằng chứng bảo mật?
3. `client_secret_basic` xây dựng HTTP Basic credential bằng cách encode nào theo RFC 6749?
4. Vì sao Basic header phải đi qua HTTPS và cần tránh ghi log?
5. `client_secret_post` được dùng trong tình huống nào và có nhược điểm gì?
6. Confidential Client dùng Authorization Code + PKCE có thể còn cần client authentication không? Vì sao?
7. AS cần kiểm tra những gì ngoài secret trước khi cấp `client_credentials` token?
8. Khi dùng refresh token grant, secret đúng có cho phép Client dùng refresh token của Client khác không?
9. Credential mà RS dùng introspect có phải luôn là client secret của Client đã nhận access token không?
10. Vì sao rotation secret không đảm bảo access token đã cấp trước đó hết hiệu lực?
11. Quy trình phản ứng sự cố khi secret xuất hiện trong CI log gồm những bước nào?
12. `private_key_jwt` và mTLS khác shared client secret ở cơ chế xác thực nào?
13. Trường hợp AS trả `invalid_client` khác gì với RS trả `invalid_token`?
14. Những trường hợp kiểm thử nào giúp phát hiện lỗi do nhiều Client instance dùng hai phiên bản secret khác nhau?

**Ghi nhớ:** **Client secret là bí mật chia sẻ giúp Authorization Server xác thực một confidential OAuth Client**, thường tại token endpoint bằng `client_secret_basic`. Secret không phải access token, không chứng minh danh tính người dùng và **không tự cấp quyền**: AS vẫn phải kiểm tra grant, scope, audience và trạng thái Client. Public Client không nên dựa vào shared secret nhúng; confidential Client cần **sinh secret bằng CSPRNG, lưu trong secret manager, truyền qua TLS, rotation, audit và thu hồi khi lộ**. Với **opaque access token**, Resource Server vẫn xác minh token qua introspection hoặc cơ chế tin cậy, áp dụng `active`, thời hạn, issuer, audience, scope và quyền trên tài nguyên; **không đồng nhất client authentication với token validation**.
