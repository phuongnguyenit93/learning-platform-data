# Phân tách tài khoản, scope và token theo nhà cung cấp

Một dịch vụ tích hợp cùng lúc với CRM, cổng thanh toán và nền tảng gửi thông báo thường có nhiều tài khoản bên ngoài. Mỗi tài khoản có `client_id`, bí mật, quyền truy cập và token riêng. Nếu HTTP client lấy nhầm token của tài khoản CRM A để gọi CRM B, hoặc tự gắn token của CRM vào request sang payment API, hệ thống có thể trả `401`/`403`, đọc nhầm dữ liệu khách hàng, hoặc nghiêm trọng hơn là **làm lộ thông tin xác thực cho một đích không được phép**.

Chương **Xác thực** thuộc module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` hướng dẫn thiết kế HTTP client tin cậy: URI, headers, methods, response, xác thực, timeout, retry, connection pooling và kiểm thử mạng bất thường. Bài này tập trung vào việc **phân tách tài khoản, scope và token theo từng nhà cung cấp** (provider) và từng tài khoản/tenant, sao cho một lần gọi API luôn sử dụng đúng danh tính, đúng quyền và đúng đích.

> **Nguyên tắc:** Token không phải một “chuỗi Authorization toàn cục” được dùng ở bất kỳ nơi nào cần gọi HTTP. Token là một quyền truy cập có phạm vi **issuer/authorization server, client, tài khoản hoặc chủ thể, audience/resource, scope, thời hạn và chính sách ràng buộc**. Hãy chọn context đó trước khi lấy token và giữ nó nhất quán trong cả request lẫn retry.

Ví dụ dưới đây dùng OAuth 2.0 với `client_credentials` cho dịch vụ gọi dịch vụ, Spring Security OAuth2 Client và `RestClient`/`WebClient`. Các provider có thể dùng API key, HMAC, mTLS hoặc cơ chế OAuth riêng; **không có chuẩn hóa nào khiến token của hai nhà cung cấp tự dùng thay cho nhau**. Các URL `*.example`, tài khoản và secret variables chỉ minh họa.

## 1. Vì sao một biến `ACCESS_TOKEN` dùng chung là nguy hiểm?

Xét một integration gateway phục vụ hai tenant nội bộ:

- Tenant `t-42` kết nối đến tài khoản CRM `crm-acme`.
- Tenant `t-88` kết nối đến tài khoản CRM `crm-beta`.
- Hệ thống còn kết nối nền tảng thanh toán `ledger-main`, dùng nhà cung cấp xác thực khác.
- API CRM có các quyền `contacts.read` và `contacts.write`; API thanh toán có `invoices.read` và `invoices.write`.

Một triển khai sai có dạng:

```java
// Sai: token toàn cục không mang identity của provider và tài khoản.
static volatile String accessToken;

void updateTokenFromProvider(String newlyIssuedToken) {
    accessToken = newlyIssuedToken;
}

void callExternalApi(RestClient client) {
    client.get()
            .uri("/v1/contacts")
            .header("Authorization", "Bearer " + accessToken)
            .retrieve()
            .toBodilessEntity();
}
```

Đoạn code có thể chạy đúng trong thử nghiệm một provider/một tài khoản, rồi lỗi khi chạy đồng thời:

1. Luồng A lấy token cho CRM `crm-acme`.
2. Luồng B ghi đè biến bằng token CRM `crm-beta`.
3. Luồng A gắn token B vào request tới tài khoản A.
4. Nếu provider chỉ phân quyền theo token, request có thể truy cập dữ liệu sai tài khoản hoặc bị từ chối.
5. Nếu client dùng một HTTP interceptor gắn token toàn cục, token CRM còn có thể gửi nhầm sang payment host.

Vấn đề không được khắc phục bằng cách dùng `AtomicReference<String>` hay tăng khóa đồng bộ: **thiếu khóa định danh** mới là nguyên nhân. Cần lựa chọn provider/account/operation trước, sau đó lấy token đúng context.

## 2. Tách bạch các khái niệm bảo mật

| Khái niệm | Ý nghĩa | Ví dụ | Tuyệt đối không đánh đồng |
| --- | --- | --- | --- |
| Provider | Nhà cung cấp API/tích hợp | CRM A, Ledger B | Provider không đồng nhất một tài khoản duy nhất |
| Authorization server / issuer | Thành phần cấp token và công bố danh tính của mình | `https://auth.crm.example` | Không nhất thiết cùng host với API |
| Resource server / audience | API nhận và xác minh token | `https://api.crm.example` | Token cho resource server X không mặc nhiên dùng được cho Y |
| External account / workspace | Tài khoản khách hàng trên nhà cung cấp | `crm-acme`, `crm-beta` | Không giống tenant ID nội bộ |
| Tenant nội bộ | Chủ sở hữu tích hợp trong ứng dụng | `t-42`, `t-88` | Phải có mapping có kiểm soát tới external account |
| OAuth client registration | Cấu hình client ID, credential, grant type, token endpoint và scope | `crm-acme` | Không phải chính access token |
| Principal/subject | Chủ thể được đại diện bởi ủy quyền | Service account hoặc end user | `client_credentials` không tự đại diện người dùng cuối |
| Scope | Chuỗi quyền/loại thao tác do provider định nghĩa | `contacts.read` | Cùng tên scope ở hai provider có thể có nghĩa khác |
| Audience/resource | Đích được phép dùng token | CRM Contacts API | Không phải mọi hostname cùng tổ chức đều cùng audience |
| Access token | Credential để truy cập resource server | Chuỗi opaque hoặc JWT | Không phải credential bất biến hoặc token đăng nhập OIDC |
| Refresh token | Credential để xin access token mới khi flow hỗ trợ | Token được bảo vệ và lưu trữ riêng | Không gửi tới resource server |
| ID token | Chứng cứ xác thực người dùng theo OpenID Connect | JWT có audience là OAuth client | Không dùng ID token làm bearer API access token |

**Quan trọng:** OAuth client ID/secret xác thực ứng dụng với authorization server. Access token chứng minh quyền truy cập theo grant được cấp tại thời điểm đó; một token có scope `contacts.read` không tự cấp `contacts.write` và không tự xác nhận người dùng nội bộ đang được phép xem CRM account ấy.

### Ba lớp kiểm soát phải cùng đúng

1. **Ai được phép yêu cầu:** Tenant/user hoặc job nội bộ có quyền sử dụng integration/account nào?
2. **Token được cấp cho ai, quyền gì:** Provider/issuer, OAuth client, subject, scope và audience nào?
3. **Gửi đến đâu:** URI thực tế có thuộc API host/resource được phép nhận credential đó không?

Một lời gọi chỉ hợp lệ khi **cả ba lớp** đồng ý. Chỉ có token hợp lệ về mặt cryptographic không đủ nếu tài khoản nội bộ chưa được ủy quyền sử dụng token ấy.

## 3. Mô hình định tuyến context trước khi lấy token

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ: tenant + operation"] --> B["Kiểm tra quyền truy cập integration"]
    B --> C["Tra registry: provider + externalAccount"]
    C --> D["Ánh xạ operation -> required scopes"]
    D --> E["Chọn registration + issuer + audience"]
    E --> F["Token manager: cache hợp phạm vi hoặc cấp mới"]
    F --> G["Chọn HTTP client có fixed origin"]
    G --> H["Chỉ gắn bearer token cho origin được phép"]
    H --> I["Gửi request; phân loại status/transport error"]
    I --> J["Log metadata an toàn, không log token"]
```

Một kiểu dữ liệu ứng dụng có thể biểu diễn ranh giới này:

```java
enum Provider { CRM, LEDGER }

enum Operation {
    CRM_READ_CONTACTS,
    CRM_UPDATE_CONTACT,
    LEDGER_READ_INVOICES,
    LEDGER_CREATE_INVOICE
}

record IntegrationKey(
        String tenantId,
        Provider provider,
        String externalAccountId) {}

record ApprovedRoute(
        IntegrationKey integration,
        Operation operation,
        String registrationId,
        java.net.URI apiOrigin,
        String requiredScope,
        String expectedAudience) {}
```

`ApprovedRoute` **phải đến từ registry đã được quản trị**, không được xây bằng cách nối chuỗi user input thành URL hoặc chọn đăng ký token tùy ý. Ứng dụng phải kiểm tra caller thuộc đúng tenant, có quyền trên external account, và operation được allowlist cho provider.

Ví dụ bảng registry:

| Tenant | Provider | External account | Registration ID | Operation hợp lệ |
| --- | --- | --- | --- | --- |
| `t-42` | CRM | `crm-acme` | `crm-acme` | Đọc liên hệ; cập nhật liên hệ |
| `t-88` | CRM | `crm-beta` | `crm-beta` | Chỉ đọc liên hệ |
| `t-42` | Ledger | `ledger-main` | `ledger-main` | Đọc hóa đơn; tạo hóa đơn |

Không sử dụng email, display name hoặc tên công ty dễ thay đổi để làm khóa chính của external account. Tốt hơn là một **external account ID ổn định**, mapping được kiểm soát, với lịch sử kết nối/thu hồi và trạng thái `ACTIVE`/`REVOKED`/`ROTATING`.

## 4. Scope là quyền của nhà cung cấp, không phải danh mục dùng chung

Hai nhà cung cấp cùng dùng chuỗi `read` không đồng nghĩa quyền tương đương. Provider A có thể quy định `contacts.read`, provider B dùng `crm.objects.contacts.read`; provider C cấp quyền theo role của service account thay vì OAuth scope string.

| Operation nội bộ | CRM A: scope cần | Ledger B: scope cần | Ghi chú |
| --- | --- | --- | --- |
| Đọc liên hệ | `contacts.read` | Không áp dụng | Chỉ cấp CRM token |
| Sửa liên hệ | `contacts.write` | Không áp dụng | Không dùng token chỉ đọc |
| Đọc hóa đơn | Không áp dụng | `invoices.read` | Audience riêng của Ledger |
| Tạo hóa đơn | Không áp dụng | `invoices.write` | Có side effect; cần idempotency |
| Quản trị tenant | Không cấp bằng những API trên | Không cấp bằng những API trên | Tách thành credential vận hành có kiểm soát |

Một API client có quyền cho operation `CRM_READ_CONTACTS` không được xin scope `contacts.write` chỉ để “phòng trường hợp sau này cần”. Quyền **least privilege** làm giảm ảnh hưởng khi token bị lộ hoặc logic gửi nhầm request.

### Cần phân biệt requested, granted và required scope

- **Required scopes:** quyền tối thiểu mà operation cần, được định nghĩa trong contract nội bộ.
- **Requested scopes:** scope truyền tới authorization server khi xin token.
- **Granted scopes:** scope thực sự được server cấp cho token; không mặc định bằng yêu cầu.
- **Provider roles/permissions:** quyền có thể phụ thuộc thêm vào role của service account, tenant consent và resource-level ACL.

Khi provider trả token có scope ít hơn yêu cầu, client không nên cố gọi write API rồi retry vô hạn. Trả lỗi phân quyền/thiếu consent có thể hành động được; không **tự mở rộng** requested scopes từ nội dung lỗi nếu không có policy và phê duyệt.

Không tự parse scope từ một chuỗi JWT rồi coi kết quả ấy là nguồn tin tuyệt đối. Token có thể opaque, claim có thể khác nhau, và resource server mới là nơi thực thi scope/audience. Client dùng scope metadata để chọn đúng grant và phát hiện sai cấu hình; **không thay thế kiểm tra authorization của server**.

## 5. Access token phải bị giới hạn theo issuer, audience và tài khoản

Một access token có thể là JWT hoặc chuỗi opaque. Với JWT, người vận hành có thể gặp các claim:

```json
{
  "iss": "https://auth.crm.example",
  "sub": "service-account-701",
  "aud": ["https://api.crm.example"],
  "scope": "contacts.read",
  "exp": 1796904000,
  "iat": 1796900400,
  "client_id": "crm-app-acme",
  "tenant_id": "crm-acme"
}
```

Đây là **JWT payload minh họa không có chữ ký**, không phải token dùng thật. Claim như `tenant_id`, `scope` và `client_id` phụ thuộc profile/provider; không phải JWT nào cũng có đủ, và nhiều access token là opaque. Không kết luận token “được xác thực” chỉ vì có thể Base64URL-decode payload.

| Thuộc tính | Cần kiểm soát gì? |
| --- | --- |
| `iss` | Authorization server đã cấp token có phải nơi cấu hình của provider không? |
| `aud` | Token có dành cho resource server/API đang gọi không? |
| `sub` | Service principal hoặc user identity có đúng mô hình grant không? |
| `scope` hoặc `scp` | Quyền có đáp ứng operation không, theo chuẩn riêng của provider? |
| `exp`/`nbf` | Token còn hiệu lực trong thời gian truyền/gọi dự kiến không? |
| External account claim/header | Token và resource target có thuộc đúng tài khoản bên ngoài không? |
| Client binding `cnf` nếu dùng | Token có ràng buộc tới khóa/chứng chỉ DPoP/mTLS không? |

RFC 9700 khuyến cáo hạn chế quyền token theo **audience và resource/action**; RFC 8707 hỗ trợ tham số `resource` để chỉ rõ nơi token dự định được sử dụng. Nếu cùng authorization server phục vụ nhiều API, chỉ dùng `scope=read` có thể chưa đủ để phân biệt **API nào** được quyền nhận token.

Ví dụ hai token do cùng issuer cấp:

```text
Token T1: issuer=auth.vendor.example
          audience=https://contacts.vendor.example
          scopes=[contacts.read]

Token T2: issuer=auth.vendor.example
          audience=https://billing.vendor.example
          scopes=[invoices.read]
```

**T1 không được gắn vào request Billing** chỉ vì issuer giống T2. Với một số provider, audience được yêu cầu qua `resource`; provider khác dùng `audience` hoặc config độc quyền. Hãy định nghĩa adapter tương ứng, **không gửi tham số không được server hỗ trợ rồi đoán kết quả**.

### Client không thay cho resource server trong việc xác minh token

Ở resource server, JWT validation phải bao gồm chữ ký, issuer, audience, thời hạn và policy cấp quyền. Với opaque tokens, resource server có thể introspect token theo contract. Ở phía HTTP client, nhiệm vụ trọng tâm là **chọn đúng token đã được cấp và chỉ gửi tới đích hợp lệ**; giải mã JWT tại client không đủ để chứng minh mọi điều kiện bảo mật.


## 6. Chọn grant phù hợp: machine-to-machine hay đại diện người dùng?

Không phải mọi token được cấp theo một kiểu. Trước khi nghĩ đến cache, hãy biết HTTP client đang gọi **bằng danh tính của service** hay **thay mặt user**.

| Tình huống | OAuth grant thường dùng | Cần tách theo |
| --- | --- | --- |
| Job đồng bộ CRM chạy nền | `client_credentials` | Provider, client registration/credential, account và resource |
| Người dùng kết nối workspace riêng | `authorization_code` (với PKCE khi phù hợp) | Provider, external account, user/grant, scope, audience |
| Chuyển quyền user sang API khác | Token exchange / on-behalf-of nếu provider hỗ trợ | Source subject, target audience và quyền được ủy quyền |
| Provider cấp API key/HMAC | Không phải OAuth2 grant | Provider, account, secret version và signing policy |
| Client dùng mTLS/private-key JWT | Client authentication đặc thù, có thể cùng `client_credentials` | Khóa/chứng chỉ, client identity và provider |

Với `client_credentials`, access token thường thuộc về **ứng dụng hoặc service account**. Không suy đoán mỗi token luôn tương ứng chính xác một external account: một số provider cấp cùng client credential quyền trên nhiều workspaces và yêu cầu account ID ở URL/header. Khi đó **internal tenant → external account** vẫn phải được kiểm tra trước request.

Với `authorization_code`, refresh token gắn với grant của người dùng và cần quản lý, thu hồi, lưu trữ riêng. Một principal duy nhất cho mọi user có thể khiến authorized-client record của user A bị ghi đè bởi user B.

### Access token khác ID token và refresh token

OIDC `id_token` chứng minh đăng nhập cho một relying party, không mặc nhiên được chấp nhận bởi API. Resource request phải dùng `access_token` có đúng scope/audience. `refresh_token` chỉ dùng ở token endpoint theo grant, không gửi trực tiếp đến CRM/Billing API.

## 7. Spring Boot: đăng ký OAuth client riêng cho từng external account

Giả sử hai CRM accounts và một Ledger account dùng ba client credentials sets độc lập. Với Spring Boot và `spring-boot-starter-oauth2-client`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          crm-acme:
            provider: crm-oauth
            client-id: ${CRM_ACME_CLIENT_ID}
            client-secret: ${CRM_ACME_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - contacts.read
              - contacts.write
          crm-beta:
            provider: crm-oauth
            client-id: ${CRM_BETA_CLIENT_ID}
            client-secret: ${CRM_BETA_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - contacts.read
          ledger-main:
            provider: ledger-oauth
            client-id: ${LEDGER_MAIN_CLIENT_ID}
            client-secret: ${LEDGER_MAIN_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - invoices.read
              - invoices.write
        provider:
          crm-oauth:
            token-uri: https://auth.crm.example/oauth2/token
          ledger-oauth:
            token-uri: https://auth.ledger.example/oauth2/token
```

Cú pháp `${...}` là placeholder cho biến môi trường/secret injection của Spring (ví dụ `CRM_ACME_CLIENT_SECRET`), **không chứa secret thật**. Không commit các credential production trong YAML, container image, application logs hoặc test fixtures.

Điểm quan trọng:

- `crm-acme` và `crm-beta` dùng **hai registration IDs khác nhau** dù chung authorization provider `crm-oauth`.
- `ledger-main` dùng credential, token endpoint và scopes khác CRM.
- Những scope được cấu hình là **requested scopes**; authorization server có thể từ chối hoặc cấp ít quyền hơn.
- Token URI không phải resource API origin: phải allowlist riêng `https://api.crm.example` và `https://api.ledger.example`.
- Một provider có thể yêu cầu `client_secret_post`, private-key JWT, mTLS, resource indicator hoặc token parameters riêng. Chỉ cấu hình sau khi xem tài liệu provider; không gửi credential tới endpoint không được duyệt.

Nếu hệ thống có hàng nghìn external accounts, có thể dùng registry trong DB và `ClientRegistrationRepository` tùy biến thay cho hàng nghìn mục YAML. Nhưng registry phải được bảo vệ: tenant không được chọn token endpoint/issuer/redirect URI tùy ý; secret được mã hóa hoặc tham chiếu secrets manager; rotation, revocation và audit phải phân vùng theo provider/account.

**Đừng nhầm registration per account với bắt buộc một OAuth application per tenant trong mọi provider.** Một provider có thể dùng OAuth application chung và nhiều authorization grants của user, hoặc một application credential quản lý nhiều external accounts. Khi đó mô hình phân tách phải dựa trên **authorization grant và contract thực tế**, không cố sao chép cấu hình client_credentials ở trên.

## 8. Cache token: đúng key, đúng lifetime, đúng cấp thu hồi

Cache một token theo scope là sai:

```java
// Anti-pattern: hai provider/account cùng scope "read" dùng lẫn token.
Map<String, String> tokenCacheByScope = new ConcurrentHashMap<>();
String token = tokenCacheByScope.get("read");
```

Các chiều không được lẫn:

| Chiều | Vì sao cần |
| --- | --- |
| Provider, issuer, environment | Dev/staging/prod và các authorization servers không dùng chung token |
| Client registration / credential identity | Hai account hoặc client IDs không dùng thay token của nhau |
| Chủ thể/grant owner | Delegated user A không được lấy authorized client của user B |
| External account / tenant scope | Không gửi token quyền account A tới account B |
| Requested scopes/permission policy | Token chỉ đọc không đủ quyền ghi |
| Resource/audience | CRM token không đi sang Billing API |
| Token binding/credential version | mTLS/DPoP key và credential rotation có thể thay đổi |
| Token expiration/clock skew | Token đã hết hạn hoặc gần hết hạn cần được cấp mới |

Có thể biểu diễn key ở mã ứng dụng:

```java
record TokenContext(
        String environment,
        String providerId,
        String registrationId,
        String externalAccountId,
        String subjectId,
        java.util.Set<String> scopes,
        String audience,
        String credentialVersion) {

    TokenContext {
        scopes = java.util.Set.copyOf(scopes);
    }
}
```

Đừng log token, refresh token hay raw key chứa dữ liệu nhạy cảm. Những trường của cache key có thể được bao hàm trong một registration ID immutable; không cần sao chép tất cả thành chuỗi dài nếu hệ thống quản lý được identity đó một cách tin cậy.

### Điều quan trọng về `OAuth2AuthorizedClientService`

Spring Security lưu authorized client theo **registration ID + principal name**. Vì vậy:

- Nếu mỗi registration cố định provider, credential, account, scope và resource, có thể dùng một service principal ổn định theo registration.
- Nếu cùng registration xin tokens với **resource/scope khác nhau theo từng request**, store mặc định không tự phân biệt đủ các chiều. Tách registrations hoặc dùng token manager/cache được thiết kế với các chiều đó.
- Nếu grant đại diện **người dùng**, principal/grant key phải đủ khác biệt giữa các user/authorization grants. Không dùng một tên principal chung cho mọi user.

**Thay principal không đổi client ID/secret đã gắn vào registration.** Nếu account A và B có credentials khác nhau, hai principals cùng tham chiếu registration A không thể biến token của B thành đúng được.

### Expiry, clock skew và refresh stampede

- Dựa vào `expires_in`/expiration từ authorization server và đồng hồ được đồng bộ.
- Trừ clock skew phù hợp; không chờ đến đúng tích tắc `exp` rồi mới xin token.
- Single-flight/lock theo **đúng token context** khi hàng nghìn requests chạm expiration; tránh gọi token endpoint dồn dập.
- Credential rotation hoặc account revocation phải vô hiệu hóa authorized-client record liên quan.
- Grant `client_credentials` thường **xin access token mới** khi hết hạn; không mặc định có refresh token.
- Cache giữa nhiều replica có thể độc lập theo process hoặc chia sẻ storage an toàn; giải pháp phụ thuộc tải/token endpoint SLA, yêu cầu revocation và policy mã hóa.

## 9. Luồng request: chọn account trước, acquire token sau

```mermaid
sequenceDiagram
    participant App as Integration Job
    participant R as Approved Registry
    participant T as OAuth Token Manager
    participant AS as CRM Authorization Server
    participant API as CRM API
    App->>R: tenant=t-42, operation=READ_CONTACTS
    R-->>App: account=crm-acme, registration=crm-acme
    App->>T: authorize crm-acme
    alt Access token còn hạn, đúng registration
        T-->>App: CRM token
    else Chưa có hoặc cần cấp mới
        T->>AS: client_credentials + secret của crm-acme
        AS-->>T: access_token, scope, expires_in
        T-->>App: CRM token
    end
    App->>API: GET /v1/contacts, Bearer CRM token
    API-->>App: 200 OK hoặc status theo contract
```

Tenant `t-88` phải chọn registration `crm-beta`, không phải token CRM “gần nhất”. Với Ledger phải chọn `ledger-main`; không gửi token CRM tới `auth.ledger.example` hoặc `api.ledger.example`.

### Token acquisition cũng cần ngân sách lỗi riêng

Token endpoint có thể trả `invalid_client`, `invalid_scope`, `429` hoặc timeout. Phân biệt lỗi cấu hình/quyền (không retry mù) với lỗi tạm thời (có thể retry trong budget/deadline), tránh tự retry mãi khi secret đã bị rotate. Không gắn access token hiện có vào request đi **lấy** token mới và không ghi `client_secret` trong logs.

## 10. Spring Security: quản lý `client_credentials` cho background service

Trong ứng dụng Servlet/service-tier không có `HttpServletRequest` (batch job, scheduler), dùng `AuthorizedClientServiceOAuth2AuthorizedClientManager` thay cho manager dựa trên web request. Ví dụ giả định đã có `ClientRegistrationRepository` và `OAuth2AuthorizedClientService`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
class MachineOAuthConfig {
    @Bean
    OAuth2AuthorizedClientManager machineClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClientService) {
        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build();

        var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClientService);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Chọn registration từ `ApprovedRoute` đã được kiểm tra quyền:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

final class MachineTokenProvider {
    private final OAuth2AuthorizedClientManager manager;

    MachineTokenProvider(OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    String tokenFor(ApprovedRoute route) {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
                .withClientRegistrationId(route.registrationId())
                .principal("service:" + route.registrationId())
                .build();

        OAuth2AuthorizedClient client = manager.authorize(request);
        if (client == null) {
            throw new IllegalStateException(
                    "Grant type is not supported for this registration");
        }
        return client.getAccessToken().getTokenValue();
    }
}
```

Phương thức trên giả định route được lấy từ **allowlisted registry** trước đó, chứ không nhận một registration ID từ người dùng để cấp token tùy ý. Nó chỉ lấy token; phần xác thực/ủy quyền của caller, kiểm tra external account và gắn token vào **đúng HTTP destination** phải thực hiện ở tầng khác.

Với `InMemoryOAuth2AuthorizedClientService`, cache chỉ tồn tại ở từng process; các replicas độc lập có thể cùng xin token khi hết hạn. Nếu chia sẻ authorized-client storage, bảo vệ token bằng encryption at rest, least privilege và phân vùng tenant; không để đọc toàn bộ token cache như một cache giá trị thông thường.


## 11. Spring RestClient: chỉ gắn token cho API origin được phép

Có token đúng vẫn chưa đủ: HTTP client phải gửi token tới **đúng resource server**, không theo một URL mà caller tự cung cấp. Với một integration, nên có `RestClient` cấu hình trên origin đã allowlist (hoặc một factory có kiểm tra host/scheme nghiêm ngặt) và lấy token theo `ApprovedRoute`.

Ví dụ gửi GET bằng Spring `RestClient` và JDK HTTP transport:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

record ContactDto(String id, String name) {}

final class CrmContactsClient {
    private final RestClient http;
    private final MachineTokenProvider tokens;
    private final ApprovedRoute route;

    CrmContactsClient(MachineTokenProvider tokens, ApprovedRoute route) {
        if (route.integration().provider() != Provider.CRM
                || !route.apiOrigin().getScheme().equals("https")
                || !route.apiOrigin().getHost().equals("api.crm.example")) {
            throw new IllegalArgumentException("Unapproved CRM route");
        }
        this.tokens = tokens;
        this.route = route;

        HttpClient transport = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        this.http = RestClient.builder()
                .requestFactory(new JdkClientHttpRequestFactory(transport))
                .baseUrl(route.apiOrigin().toString())
                .build();
    }

    ContactDto getContact(String contactId) {
        // Chỉ xây URI từ path template cố định; không nhận absolute URL từ caller.
        return http.get()
                .uri("/v1/contacts/{id}", contactId)
                .headers(headers ->
                        headers.setBearerAuth(tokens.tokenFor(route)))
                .retrieve()
                .body(ContactDto.class);
    }
}
```

Ví dụ áp dụng một **fixed HTTPS host** và tắt automatic redirect ở JDK transport. Nó vẫn chỉ là khung trình bày kỹ thuật: production cần kiểm tra route có origin chuẩn hóa (scheme, host, port), sự nhất quán giữa token audience/resource và API route, tenant authorization, TLS policy, timeout tổng, credential rotation và request lifecycle.

**Không cho caller gọi `http.get().uri(userProvidedAbsoluteUrl)` rồi dùng cùng Bearer token.** Một URI tuyệt đối có thể bỏ qua baseUrl, dẫn tới gửi token sang host ngoài allowlist. Không biến việc token được tạo ra từ registry thành bằng chứng rằng mọi URI được ghép vào RestClient đều an toàn.

### Token attachment theo provider, không theo thread toàn cục

Một request interceptor đọc `ThreadLocal<AccessToken>` hoặc `static String currentToken` là thiết kế rủi ro: async jobs, thread pools và reactive publishers có thể chạy trên thread khác hoặc tái sử dụng thread. Thay vào đó:

- Chọn `ApprovedRoute` cho **logical operation**.
- Lấy authorized client/token từ provider-specific manager/context.
- Gắn token trên **request cụ thể** sau khi đã kiểm tra destination.
- Giữ context không thay đổi qua retry; nếu token cần renewal thì chỉ thay **token cùng identity**, không đổi account/provider.
- Đóng/tiêu thụ response để connection pool tái sử dụng an toàn.

### Không forward incoming Authorization một cách mặc định

Một gateway nhận `Authorization: Bearer USER_TOKEN` ở API nội bộ **không được** copy header đó sang provider CRM. User token có issuer/audience khác và có thể chứa quyền truy cập dịch vụ nội bộ; forwarding tạo nguy cơ confused deputy, credential leakage. Nếu yêu cầu delegated access, phải dùng flow on-behalf-of/token exchange được cả hai authorization servers hỗ trợ và kiểm tra target audience rõ ràng.

## 12. Spring WebClient: tách token context trong reactive flow

Trong ứng dụng Spring WebFlux hoặc background reactive service, sử dụng `ReactiveOAuth2AuthorizedClientManager` phù hợp với runtime. Đặc biệt, `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` được thiết kế để hoạt động ngoài `ServerWebExchange`, ví dụ scheduled job.

Ví dụ cấu hình cho `client_credentials`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;

@Configuration(proxyBeanMethods = false)
class ReactiveMachineOAuthConfig {
    @Bean
    ReactiveOAuth2AuthorizedClientManager reactiveMachineManager(
            ReactiveClientRegistrationRepository registrations,
            ReactiveOAuth2AuthorizedClientService authorizedClients) {

        ReactiveOAuth2AuthorizedClientProvider provider =
                ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build();

        var manager =
                new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Sau khi registry chọn registration `crm-acme` và HTTP client cố định ở CRM origin:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record CrmContact(String id, String name) {}

final class ReactiveCrmContactsClient {
    private final ReactiveOAuth2AuthorizedClientManager manager;
    private final WebClient crmWebClient;

    ReactiveCrmContactsClient(
            ReactiveOAuth2AuthorizedClientManager manager) {
        this.manager = manager;
        this.crmWebClient = WebClient.builder()
                .baseUrl("https://api.crm.example")
                .build();
    }

    Mono<CrmContact> readContact(String contactId) {
        OAuth2AuthorizeRequest authRequest = OAuth2AuthorizeRequest
                .withClientRegistrationId("crm-acme")
                .principal("service:crm-acme")
                .build();

        return manager.authorize(authRequest)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Unable to authorize CRM")))
                .flatMap(authorized -> crmWebClient.get()
                        .uri("/v1/contacts/{id}", contactId)
                        .headers(headers -> headers.setBearerAuth(
                                authorized.getAccessToken().getTokenValue()))
                        .retrieve()
                        .bodyToMono(CrmContact.class));
    }
}
```

Ví dụ này **cố định** account `crm-acme` để minh họa; production phải chọn registration dựa trên `ApprovedRoute` đã được xác thực và phân quyền, không hard-code account chung cho mọi tenant. Khi dùng `WebClient` hoặc `RestClient`, nên tái sử dụng client/connection pool thay vì tạo một client mới cho mỗi request; **tách context xác thực không đồng nghĩa phải tạo thread hoặc pool mới cho từng token**.

Không gọi `block()` trong Netty event-loop để chờ token. Nếu token endpoint chậm, reactive pipeline cần timeout, bulkhead và circuit breaker theo dependency. Với WebClient filter như `ServerOAuth2AuthorizedClientExchangeFilterFunction`, cấu hình phải làm rõ registration ID và authorized client của **request cụ thể**; tránh sử dụng mặc định authorized client từ authentication hiện tại cho mọi outbound URL.

## 13. Phân biệt lỗi xác thực với lỗi thiếu quyền

| HTTP/status | Gợi ý nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Token endpoint `invalid_client` | Client ID/secret sai, chưa rotate đồng bộ, credential bị revoke | Dừng retry; kiểm tra secret/config và rotate |
| Token endpoint `invalid_scope` | Registration xin scope không được phép | Sửa quyền/consent/config; không retry liên tục |
| Resource server `401 invalid_token` | Token sai, hết hạn, revoked, audience/issuer không phù hợp | Xác minh đúng registration/audience; cân nhắc cấp lại token **một lần** theo contract |
| Resource server `401` không có detail | Thiếu credential, token không được chấp nhận | Không suy luận chắc là expired; xem WWW-Authenticate và provider diagnostics |
| Resource server `403 insufficient_scope` | Token được nhận nhưng thiếu quyền | Không cấp mới cùng scopes rồi retry vô hạn; xử lý quyền/consent |
| `403` với scope đủ | ACL của account/resource hoặc role bị chặn | Kiểm tra external account binding, access policy |
| `404` | Resource không tồn tại hoặc provider cố ý ẩn dữ liệu | Không tự suy ra token sai |
| `429` từ token endpoint | Lạm dụng tốc độ token acquisition hoặc provider throttling | Backoff, giới hạn concurrency, token cache |
| TLS/certificate error | Hostname/SNI/certificate không hợp lệ | Không tắt TLS verification để gửi token |
| Timeout sau POST có side effect | Kết quả nghiệp vụ không rõ | Idempotency key, operation lookup và reconciliation |

Nếu resource server trả `WWW-Authenticate: Bearer error="invalid_token"`, có thể loại bỏ đúng authorized-client record và xin token mới **theo cùng registration/principal/account**, sau đó xét retry. Đừng “sửa” bằng cách chuyển sang token của account khác hoặc tự thêm admin scope.

**Đặc biệt với POST ghi dữ liệu:** một 401 không luôn đủ để bỏ qua điều kiện retry của nghiệp vụ. Nếu request có thể đã được gateway/server chấp nhận xử lý trước lỗi hoặc response bị thay đổi giữa các tầng, cần contract idempotency. Không phát lại body one-shot và không sinh operation ID mới chỉ vì token được cấp lại.

### Eviction phải có phạm vi

Nếu một integration CRM beta bị revoke, xóa authorized client **crm-beta**, không làm rỗng toàn bộ token store và tạo cơn bão lấy token mới cho tất cả providers. Với Spring OAuth2AuthorizedClientService, thao tác lưu/xóa theo `registrationId + principalName` phải trùng chính xác identity mà manager đang sử dụng. Nếu store có nhiều grants/scopes/resources dưới một registration, cần thiết kế eviction granular hơn.

## 14. Ngăn token leakage ở các ranh giới HTTP

Một bearer token là credential: ai chiếm được token có thể sử dụng trong giới hạn quyền và thời hạn của token (trừ khi có cơ chế sender-constrained phù hợp). Các đường rò rỉ phổ biến:

| Đường rò rỉ | Biện pháp |
| --- | --- |
| Redirect từ CRM host sang host lạ | Tắt automatic redirect khi mang bearer hoặc kiểm tra từng destination rồi chọn token phù hợp |
| URI do người dùng chỉ định | Allowlist scheme/host/port, chống SSRF và DNS rebinding, không dùng raw absolute URL |
| Log HTTP headers hoặc exception | Redact `Authorization`, `Proxy-Authorization`, client secret và refresh token; cấu hình cả tracing/proxy logs |
| Truyền token trong URL/query | Dùng `Authorization: Bearer` trên HTTPS; không đặt token ở query string |
| Proxy/reverse proxy | Kiểm tra trust boundary, header stripping, TLS/mTLS và log redaction của proxy |
| Global filter dùng default bearer | Chỉ gắn credential sau khi chọn đúng provider/account/request route |
| Cùng token cache cho nhiều tenants | Phân vùng cache và authorized client theo đúng identity |
| Client secret trong source hoặc image | Secret manager, secret injection, least privilege, rotation |
| Token trong telemetry | Không đưa token/fingerprint có thể suy ngược vào span attributes hoặc metric labels |
| Redirect/host alias không kiểm tra | Kiểm soát host, resource audience, TLS hostname validation |

### Hostname và audience phải thống nhất

Không biến token thành “chìa khóa toàn năng” chỉ vì DNS của một host trỏ sang cùng IP với host khác. Origin HTTP được phân biệt bởi scheme/host/port; TLS/SNI, Host và resource audience có semantics độc lập. Hai host có cùng IP **không** phải bằng chứng có thể dùng chung token.

Nếu provider chuyển API sang hostname mới, cập nhật registry/allowlist theo quy trình cấu hình, xác minh TLS và token audience. Đừng làm theo HTTP 302 từ server lạ rồi chuyển nguyên `Authorization` tới hostname redirect.

### DPoP và mTLS là tùy chọn ràng buộc token, không thay thế phân quyền

Một số hệ thống dùng sender-constrained tokens bằng mTLS hoặc DPoP để giảm nguy cơ token bị lạm dụng khi lộ. Khi đó cần ràng buộc token với khóa/chứng chỉ thích hợp, bảo vệ khóa riêng và tạo proof ở đúng request; gửi token cùng proof sai khóa vẫn thất bại. Cơ chế này **không** thay thế mapping tenant → provider account → scope/audience.

### Không phân quyền chỉ dựa vào claim do client tự truyền

Một header tùy biến như `X-Account-Id: crm-acme` có thể cần cho API provider, nhưng resource server phải xác nhận token/principal có quyền trên account đó. Nếu ứng dụng nội bộ cho caller chọn account ID tùy ý mà không kiểm tra mapping, token toàn hệ thống có thể trở thành confused deputy để truy cập chéo tenant.

## 15. Rotation, revoke và vận hành nhiều provider

Secret và token có vòng đời khác nhau:

- **Client secret/certificate:** credential gốc của OAuth client, nên nằm trong secret manager, xoay vòng theo chính sách; thay thế có thể cần hai phiên bản chồng lấn khi provider hỗ trợ.
- **Access token:** thời hạn thường ngắn; cache có TTL, clock skew và policy eviction.
- **Refresh token:** chỉ tồn tại ở flows hỗ trợ; cần mã hóa, rotation/revocation và quản lý theo user/grant.
- **External account authorization/consent:** có thể bị user hoặc provider thu hồi bất kỳ lúc nào; API có thể trả 401/403 dù token trông chưa hết hạn.
- **Registry connection:** internal status như `ACTIVE`/`SUSPENDED`/`REVOKED`; phải được kiểm tra trước khi phát request.

Quy trình rotate credential cho một CRM account:

1. Xác định integration key và registration ID được ảnh hưởng.
2. Tạo hoặc nhập credential mới vào secret manager, không copy vào log/chat/code.
3. Cập nhật registry/version và bảo đảm app instances cùng hiểu identity mới.
4. Invalidate đúng authorized-client cache của registration (và refresh grants nếu liên quan).
5. Xin token mới và gọi canary GET nhỏ tại đúng API resource, kiểm tra scope/audience.
6. Thu hồi credential cũ theo khả năng provider, sau khi không còn request cần nó.
7. Ghi audit có thời điểm, approver, registration ID và kết quả; không ghi secret/token.
8. Có rollback nếu provider cho phép; nếu secret cũ bị lộ, không rollback về credential không an toàn.

### Observability mà không lộ thông tin

Nên đo: số token requests theo provider, cache hit/miss, thời gian cấp token, lỗi `invalid_client`/`invalid_scope`, token refresh/reauthorization, HTTP 401/403 theo endpoint template, số revoked accounts và latency p95/p99. Đừng gắn raw access token, account ID có cardinality rất cao hoặc user identifier vào metric labels. Dùng log cấu trúc với correlation ID và một integration alias nội bộ được redaction theo policy.

**Cảnh giác retry cascade:** nếu 10.000 outbound requests cùng phát hiện token hết hạn, mỗi request không nên đồng thời gọi token endpoint. Khi provider bị lỗi, token acquisition phải có circuit breaker/bulkhead/backoff và deadline; đừng trả 401 cho caller như thể user nội bộ sai password trong khi nguyên nhân là outage của authorization server.


## 16. Kiểm thử tách token theo provider/account

Một integration test tốt phải chứng minh **token của provider A không xuất hiện ở request gửi provider B**, và token của account A không bị reuse cho account B. Không chỉ test rằng “có Authorization header”; cần assert **giá trị mock token phù hợp với identity của request**.

### Test HTTP không dùng credential thật

Ví dụ JUnit Jupiter, Spring RestClient và MockWebServer 4.x. Hai server local thay thế cho CRM và Ledger; các token cố định chỉ là chuỗi test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class ProviderTokenIsolationTest {
    @Test
    void doesNotSendCrmTokenToLedgerApi() throws Exception {
        try (MockWebServer crm = new MockWebServer();
             MockWebServer ledger = new MockWebServer()) {

            crm.enqueue(new MockResponse().setResponseCode(204));
            ledger.enqueue(new MockResponse().setResponseCode(204));
            crm.start();
            ledger.start();

            RestClient crmClient = RestClient.builder()
                    .baseUrl(crm.url("/").toString())
                    .build();
            RestClient ledgerClient = RestClient.builder()
                    .baseUrl(ledger.url("/").toString())
                    .build();

            crmClient.get()
                    .uri("/v1/contacts")
                    .headers(h -> h.setBearerAuth("fake-crm-acme-token"))
                    .retrieve()
                    .toBodilessEntity();

            ledgerClient.get()
                    .uri("/v1/invoices")
                    .headers(h -> h.setBearerAuth("fake-ledger-main-token"))
                    .retrieve()
                    .toBodilessEntity();

            RecordedRequest crmCall = crm.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest ledgerCall =
                    ledger.takeRequest(2, TimeUnit.SECONDS);

            assertNotNull(crmCall);
            assertNotNull(ledgerCall);
            assertEquals("Bearer fake-crm-acme-token",
                    crmCall.getHeader("Authorization"));
            assertEquals("Bearer fake-ledger-main-token",
                    ledgerCall.getHeader("Authorization"));
        }
    }
}
```

Test trên kiểm chứng cách **tách token và HTTP target** ở mức tối thiểu, nhưng chưa test registry/authorization thực. Production suite nên thay token cố định bằng fake token manager, assert `registrationId` được chọn từ `IntegrationKey`/`ApprovedRoute` và kiểm tra các trường hợp negative. Đừng đưa real secrets hoặc access tokens vào test output.

### Bộ tình huống bắt buộc

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Tenant `t-42` gọi CRM acme | Chọn registration `crm-acme`, chỉ dùng CRM token |
| Tenant `t-88` gọi CRM beta | Chọn `crm-beta`; token acme tuyệt đối không xuất hiện |
| Tenant `t-42` gọi Ledger | Chọn `ledger-main`, audience Ledger, không dùng CRM token |
| Tenant không sở hữu external account yêu cầu | Từ chối **trước** khi lấy token/gọi API |
| Operation đòi `contacts.write` nhưng account chỉ có `contacts.read` | Từ chối hoặc báo thiếu quyền, không tự xin scope admin |
| Cùng account, cùng grant và audience, token còn hạn | Có thể dùng cache đúng partition |
| Cùng scope string ở hai providers | Không dùng chung token, dù tên scope trùng |
| Cùng issuer nhưng resource/audience khác | Không dùng token của audience A cho API B |
| Nhiều users với authorization_code | Mỗi user/grant có authorized client riêng |
| Token expired gần deadline | Reauthorize theo policy; không phát request bằng token đã biết hết hạn |
| Token revoke ở account A | Chỉ invalidate đúng context A |
| Credential rotate CRM beta | Không ảnh hưởng Ledger hoặc CRM acme |
| Provider trả `401 invalid_token` | Không chuyển sang provider khác; evict/reacquire đúng context nếu contract cho phép |
| Provider trả `403 insufficient_scope` | Không retry vô hạn; báo thiếu grant/consent |
| Token endpoint trả `429` | Backoff/budget và chống thundering herd |
| Redirect sang host ngoài allowlist | Không gửi Authorization đến destination mới |
| Absolute URL do user cung cấp | Chặn hoặc chỉ dùng sau authorization/allowlist; kiểm tra SSRF |
| Hai account được gọi đồng thời | Không có race khiến header của request A nhận token B |
| Mất response sau POST hóa đơn | Không đổi idempotency key/account khi retry hoặc đối soát |
| Provider trả opaque token | Không cố parse JWT hoặc giả định có claim nội bộ |

### Test riêng với OAuth token endpoint

Dùng fake authorization servers khác nhau để trả hai chuỗi token khác nhau:

```json
{
  "access_token": "fake-crm-token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "contacts.read"
}
```

Với Ledger:

```json
{
  "access_token": "fake-ledger-token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "invoices.read"
}
```

Mỗi fake token endpoint cần ghi nhận đúng client authentication theo provider. Bài test phải bắt được việc CRM client secret bị gửi sang Ledger token endpoint; không chỉ kiểm tra bearer token ở resource server. Kiểm tra thời hạn/expiry/refresh behavior qua clock có thể điều khiển, nhưng tránh assert timing quá sát gây flaky test CI.

Với JWT provider, có thể dùng test authorization server/JWKS ký token giả hợp lệ để kiểm tra `iss`/`aud`/scope và expiry. Không dùng unverified JSON payload để giả lập “JWT đã được xác minh”.

## 17. Tình huống thực hành: CRM A, CRM B và Ledger dùng chung gateway

Hệ thống bán hàng có các kết nối:

| Tenant | Provider/account | Client credential | Quyền |
| --- | --- | --- | --- |
| Store A | CRM workspace A | OAuth client A | `contacts.read`, `contacts.write` |
| Store B | CRM workspace B | OAuth client B | `contacts.read` |
| Store A | Ledger account A | OAuth client Ledger | `invoices.read`, `invoices.write` |

Một người phát triển cài cache theo tên scope:

```java
// Sai: scope không có khả năng định danh issuer, account hay audience.
Map<String, OAuth2AccessToken> cachedByScope = new ConcurrentHashMap<>();
```

Lúc 09:00, Store A lấy `contacts.read` token của CRM A. Lúc 09:01, Store B cũng cần `contacts.read` nhưng cache trả token CRM A. Request tới CRM B có thể nhận 403, hoặc nếu token được cấp quyền rộng và API không kiểm tra account đúng cách, xuất hiện **truy cập dữ liệu sai workspace**. Lúc 09:02, một interceptor chung còn gắn token CRM A vào request Ledger sau khi một URL được redirect.

### Phân tích lỗi

1. Scope là **quyền**, không phải identity của token; cùng scope không có nghĩa cùng provider/account.
2. Token thường còn gắn issuer, audience, client identity, principal và credential.
3. Registry chưa chứng minh Store B có quyền với workspace mà token thực tế đại diện.
4. Một interceptor dùng token “mới nhất” là rủi ro khi requests chạy song song.
5. Redirect và absolute URI có thể phá giả định “mọi request của RestClient đều tới đúng baseUrl”.
6. Chỉ bắt lỗi 403 rồi retry bằng một token có quyền cao hơn là một dạng **leo thang quyền**, không phải khôi phục lỗi mạng.

### Thiết kế lại

- Tạo `IntegrationKey(tenantId, provider, externalAccountId)` để phân biệt kết nối đã được phê duyệt.
- Chọn registration `crm-acme`, `crm-beta` hoặc `ledger-main` từ registry, không dựa vào scope string.
- Đặt cache key tương ứng registration/grant, account, audience, scope policy và credential version; hoặc dùng `OAuth2AuthorizedClientService` với registration/principal partition phù hợp.
- Mỗi route API có fixed origin và allowed operations; không cho caller thay bằng URL tuyệt đối ngoài allowlist.
- Chỉ cấp scope thấp nhất cần cho operation; hạn chế service account có quyền ghi.
- Trên 401/403, phân biệt token expired, invalid scope, tenant ACL và credential revoked; không tự chọn token của account khác.
- Theo dõi cache hit/miss, token endpoint errors, 401/403, rejected cross-tenant attempts và revoked accounts mà không log raw tokens.
- Kiểm thử đồng thời, credential rotation, redirect, outage của token endpoint và unknown outcome của lệnh ghi hóa đơn.

### Câu hỏi tự kiểm tra

1. Vì sao `providerId + scope` chưa đủ làm token cache key trong hệ thống nhiều account?
2. `client_credentials` khác `authorization_code` ở quyền đại diện user như thế nào?
3. Tại sao không thể lấy CRM access token để gọi Ledger dù cả hai dùng OAuth 2.0?
4. Khi một authorization server cấp token cho nhiều APIs, `audience` giải quyết điều gì?
5. Token opaque có thể được kiểm tra bằng cách parse `exp` hoặc `scope` trong JWT payload không?
6. Vì sao `crm-acme` và `crm-beta` nên có registration IDs khác nhau nếu dùng credentials khác nhau?
7. Spring `OAuth2AuthorizedClientService` thường dùng những chiều nào để định danh authorized client?
8. Nếu cùng registration xin tokens với audiences khác nhau, cấu hình store mặc định có tự phân biệt hai tokens không?
9. Một OAuth token có `contacts.read` nhưng external account bị revoke; có thể tiếp tục dùng chỉ vì `exp` chưa tới không?
10. Vì sao một response 302 đến hostname mới có thể tạo nguy cơ token leakage?
11. Lỗi `403 insufficient_scope` có nên retry bằng cách tăng requested scope không được phê duyệt không?
12. Khi client credential bị rotate, phải invalidate phần nào của cache?
13. Vì sao token endpoint outage và resource server 401 là hai loại lỗi khác?
14. Vì sao không nên forward Authorization của incoming request tới provider?
15. Nếu `POST /invoices` timeout sau khi server commit, account/token context và idempotency key phải được xử lý ra sao?

**Gợi ý trả lời:** (1) Thiếu issuer, client/account, audience và grant owner. (2) Client credentials xác thực service; authorization code đại diện một grant của user. (3) Resource audience và issuer/rights khác. (4) Giới hạn nơi token hợp lệ. (5) Không; token có thể opaque. (6) Để tách credential/token identity. (7) Registration ID + principal name. (8) Không mặc nhiên; cần registration/store theo resource policy. (9) Không; provider/ACL vẫn có thể từ chối. (10) Bearer có thể bị gửi sang host không được phép. (11) Không. (12) Đúng credential/registration/grant liên quan. (13) Một bên cấp token, một bên đánh giá access token ở API. (14) Incoming token có issuer/audience khác. (15) Giữ context/key ổn định và đối soát UNKNOWN, không đổi account hoặc tạo operation mới.

## 18. Checklist triển khai và tài liệu tham khảo

- [ ] Có model phân biệt **provider, authorization server, resource server, external account, tenant, principal/grant và client registration**.
- [ ] Không dùng access token/cache biến toàn cục cho mọi nhà cung cấp hoặc tenant.
- [ ] Tra registry có allowlist, kiểm tra caller được quyền dùng account trước khi lấy token.
- [ ] Chọn grant đúng: `client_credentials` cho service identity; `authorization_code` cho user-delegated access; không dùng ID token thay access token.
- [ ] Định nghĩa required scopes cho từng operation và mapping scopes riêng từng provider; áp least privilege.
- [ ] Kiểm soát requested/granted scopes và resource-level ACL; không tự xin admin scope để vượt 403.
- [ ] Tách credentials, client registrations và token endpoints theo provider/account khi cần.
- [ ] Token cache key phân biệt issuer, registration/credentials, principal/grant, account, scope policy, audience và environment nếu những chiều đó thay đổi token hợp lệ.
- [ ] Hiểu `OAuth2AuthorizedClientService` lưu theo registration ID + principal name; không mặc định đủ cho dynamic scope/resource.
- [ ] Dùng clock skew, expiry, targeted eviction, rotation và concurrency controls để tránh refresh stampede.
- [ ] Chỉ gắn bearer sau khi route đã xác thực và URL/HTTPS origin đã được phép.
- [ ] Chặn arbitrary absolute URI, SSRF, DNS rebinding và redirect có thể chuyển Authorization sang host lạ.
- [ ] Không forward incoming user token, refresh token hoặc client secret sang resource API theo mặc định.
- [ ] Không log `Authorization`, client secret, refresh token, token payload hoặc query chứa credential; cấu hình redaction ở proxy/traces.
- [ ] Xử lý riêng `401 invalid_token`, `403 insufficient_scope`, `invalid_client`, `invalid_scope` và token endpoint outages.
- [ ] Không retry POST có side effect chỉ vì lấy token mới; bảo toàn idempotency key/operation context và đối soát kết quả UNKNOWN.
- [ ] Có audit kết nối/thu hồi, rotation từng account và quy trình khóa credential bị lộ.
- [ ] Test tối thiểu hai providers, hai accounts cùng provider, scope khác nhau, audience mismatch, redirects, revocation và gọi đồng thời.
- [ ] Kiểm tra startup/configuration và dependency versions của Spring Security OAuth2 Client; không giả định Servlet/Reactive managers hoán đổi cho nhau.

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) — authorization grants, client credentials, scope và token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — Authorization header, `WWW-Authenticate` và các rủi ro bearer token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) — khuyến nghị hiện đại về giới hạn quyền, audience và an toàn OAuth.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) — tham số `resource` để ràng buộc đích của token.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414) — issuer và metadata về authorization server.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) — cơ chế xác minh token opaque ở resource server.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) — cấu trúc/claims chuẩn khi provider dùng JWT access tokens theo profile.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693) — chuyển đổi token sang target/resource khác khi có ủy quyền.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) — sender-constrained tokens dựa trên proof of possession.
- [Spring Security — OAuth2 Client Core (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html) — client registrations, authorized-client service và manager.
- [Spring Security — OAuth2 Authorized Clients](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html) — quản lý grants, WebClient/RestClient integration.
- [Spring Security — Reactive OAuth2 Client Core](https://docs.spring.io/spring-security/reference/reactive/oauth2/client/core.html) — `ReactiveOAuth2AuthorizedClientManager` và reactive authorized-client service.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — xử lý outbound RestClient/WebClient, headers và lỗi.
