# Quản lý tài khoản, khóa và thông tin bí mật phục vụ test

## 1. Vì sao credential của test là một phần của thiết kế integration test?

Một bài kiểm thử `POST /orders` chạy với `@WithMockUser(roles = "ADMIN")` và báo xanh. Nhưng khi API được gọi qua cổng HTTP thật, server trả `401 Unauthorized` vì request không có Bearer token. Một bài khác đưa tài khoản quản trị production vào biến môi trường CI để “đỡ phải dựng dữ liệu”; sau đó test `DELETE /accounts` vô tình xóa một đối tượng ngoài phạm vi. Một suite còn lại dùng cùng username `integration-user` và cùng Redis session key, khiến test A thu hồi token đúng lúc test B cần xác thực.

Những lỗi này không nằm ở phép assert đơn lẻ. Chúng phát sinh vì **tài khoản, khóa ký, token, chứng chỉ và thông tin bí mật cũng là tài nguyên có vòng đời**, có quyền truy cập, có hạn sử dụng và có khả năng rò rỉ hoặc xung đột giữa các bài test.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** nhằm xây dựng bộ test ổn định trong CI. Ở chương **Xác thực và phân quyền**, bài này tập trung vào **quản lý tài khoản, khóa và thông tin bí mật phục vụ test**, để thử đúng boundary bảo mật mà không đem quyền hoặc bí mật production vào môi trường kiểm thử.

Sau bài học, bạn có thể:

- Phân biệt tài khoản người dùng, service account, client ID, client secret, API key, khóa ký JWT, JWT access token, keystore/truststore và credential hạ tầng.
- Chọn danh tính **giả lập có kiểm soát** hay **identity provider thật trong test environment** theo điều cần chứng minh.
- Cấp quyền tối thiểu, tạo fixture danh tính tách biệt, kiểm tra `401`/`403`, scope, role, resource ownership và tenant isolation.
- Cấu hình Spring Security resource server, OAuth2/OIDC, JWKS, mTLS và Testcontainers với **test-only credentials**.
- Quản lý secret injection trong CI, rotation/revocation, expiration, logging redaction và cleanup mà không lộ secret.
- Viết test chạy trên HTTP socket thật, đọc kết quả từ PostgreSQL/Kafka/Redis thật và không nhầm authentication success với authorized business outcome.

**Nguyên tắc:** tài khoản test không phải “user bất kỳ có quyền cao cho tiện”; nó là **fixture bảo mật**, có người sở hữu, mục đích, mức quyền, namespace, thời hạn và cách dọn dẹp.

## 2. Mô hình tình huống xuyên suốt: Order API có nhiều danh tính

Giả sử Order Service nhận request tạo đơn, đọc PostgreSQL, gọi Inventory, publish Kafka và cập nhật Redis cache:

```mermaid
flowchart LR
    U["Test HTTP client / User principal"] --> GW["Order API + Spring Security"]
    GW --> O["OrderService"]
    O --> DB[("PostgreSQL")]
    O --> K[("Kafka")]
    O --> R[("Redis")]
    O --> INV["Inventory HTTP/gRPC"]
    IDP["Test OIDC issuer / JWKS"] --> GW
    SEC["Test secret configuration"] --> GW
    SEC --> DB
    SEC --> K
    SEC --> R
    SEC --> INV
```

Cùng một luồng nghiệp vụ sử dụng **những danh tính khác nhau**:

| Danh tính / credential | Dùng ở đâu? | Quyền nên có trong test |
| --- | --- | --- |
| `customer-A` access token | HTTP request đến Order API | Chỉ tạo/xem đơn thuộc customer-A |
| `customer-B` access token | Kiểm thử truy cập chéo | Không xem hoặc sửa đơn của A |
| `support-agent` token | API hỗ trợ được phép | Chỉ scopes hỗ trợ cần kiểm tra |
| `order-service` workload identity | Order gọi Inventory | Chỉ quyền `inventory.reserve` cần thiết |
| PostgreSQL app user | Order lưu orders/outbox | Quyền đọc/ghi schema được cấp, không phải superuser |
| PostgreSQL migration user | Flyway/Liquibase test setup | Quyền DDL có chủ đích, tách khỏi app user khi cần |
| Kafka producer principal | Publish event | Write topic cần dùng, không phải tất cả topics |
| Kafka consumer principal | Đọc event | Read topic/group được cấp theo policy |
| Redis application principal | Đọc/ghi cache keyspace | Chỉ lệnh/key pattern cần dùng khi Redis ACL có bật |
| JWT issuer signing key | Test identity provider | Ký token **chỉ được test environment tin cậy** |
| mTLS client certificate | Service-to-service khi có mTLS | Danh tính và trust chain riêng cho test |

**Không dùng một secret cho mọi thành phần.** Đặc biệt, access token của khách hàng không phải credential để Spring Boot kết nối PostgreSQL; client secret OAuth2 không phải khóa ký JWT; TLS private key không phải Redis password.

### 2.1. Ranh giới nào đang được kiểm thử?

```text
Test Alice token
    -> HTTP request (Authorization: Bearer ...)
    -> Resource server kiểm tra signature / iss / aud / exp
    -> Authentication principal
    -> Authorization scope/role + ownership
    -> OrderService / PostgreSQL committed state
```

Nếu test chỉ dùng mock `SecurityContext`, một số bước phía trên bị bỏ qua. Điều đó có thể phù hợp khi test business authorization thuần, nhưng **không đủ** nếu mục tiêu là token validation, Spring Security filter chain và HTTP request thật.

## 3. Phân loại “bí mật” để chọn cách quản lý đúng

Không phải dữ liệu nào trong authentication flow cũng là secret, và không phải secret nào cũng có cùng cách rotation.

| Thành phần | Có phải secret? | Có thể lưu ở source/test fixture không? | Lưu ý |
| --- | --- | --- | --- |
| OAuth2 `client_id` | Thông thường không | Có thể theo context | Dù không bí mật, vẫn không suy ra quyền |
| OAuth2 `client_secret` | **Có** | Không dùng secret thực trong source | Cần scope, rotation, masking |
| API key | **Có** | Không hardcode key có tác dụng trên hệ thống thật | Key có thể đồng thời là identity + authenticator |
| JWT access token | **Bearer credential** | Không commit token đang có quyền trên môi trường thật | JWT thường chứa claims có thể nhạy cảm |
| JWT public key/JWKS | Public material | Có thể dùng test public fixture | Public key không thay thế xác minh issuer/audience |
| JWT private signing key | **Có** | Test-only ephemeral hoặc fixture không dùng ở nơi khác, quản lý chặt | Không dùng production signing key trong test |
| TLS certificate public portion | Công khai | Có thể lưu test certificate | Có hostname/expiry/CA trust implications |
| TLS private key / keystore password | **Có** | Test-only, không share production | Không xuất file private key cho logs/artifacts |
| Database/Kafka/Redis password | **Có** | Sinh test-only ở container/secret source | Quyền tối thiểu, cleanup |
| Tenant ID/user ID | Không nhất thiết secret | Có thể là fixture synthetic | Tránh dữ liệu định danh thật/PII |
| Idempotency key | Thông thường không phải auth token | Có thể random theo test | Có thể lộ business identifiers nếu log raw |

Một JWT ký bằng khóa test-only chưa chắc có quyền ở production, nhưng **chỉ an toàn nếu production không tin issuer/key đó**. Việc đặt tên khóa là `test-key` không tạo ranh giới bảo mật; cần kiểm tra trust configuration thực sự.

### 3.1. Nguyên tắc cấp độ nhạy cảm

- **Public test fixture:** tenant IDs tổng hợp, public JWKS, giá trị role/scope giả định.
- **Synthetic credential chỉ hoạt động với test dependency:** password Redis Testcontainer, token ký bằng ephemeral test issuer.
- **Secret của môi trường staging dùng chung:** vẫn là secret thật đối với môi trường đó; cấp qua secret manager, tránh leak.
- **Production secret:** **không** được đưa vào integration test CI, không copy từ production database/secret store để “tiết kiệm setup”.

Nếu môi trường staging chứa dữ liệu thật hoặc có liên thông production, nó phải được quản lý theo chính sách an toàn tương ứng; không tự gọi mọi tài nguyên `staging` là disposable.

## 4. Mục tiêu kiểm chứng quyết định loại identity fixture

| Mục tiêu test | Identity setup phù hợp | Điều chưa được chứng minh |
| --- | --- | --- |
| Kiểm tra method-level `@PreAuthorize` trong một service | Spring Security Test với mocked Authentication/context | Bearer token đã được parse/validate qua socket |
| Kiểm tra JWT `iss`/`aud`/`exp`/signature | Resource server thực + test issuer/JWKS | Identity provider production còn online |
| Kiểm tra login/consent/token exchange OIDC | Identity provider test instance hoặc sandbox được phép | Tất cả browser/user journeys production |
| Kiểm tra `client_credentials` service-to-service | Test token endpoint + Inventory authorization thật | Network policy production |
| Kiểm tra mTLS handshake | Real HTTPS/gRPC server với test CA/certs | Production CA rotation |
| Kiểm tra DB/Kafka/Redis ACL | Dependency test instance có ACL bật | Quyền trên production instance |
| Kiểm tra row-level tenant access | API + real security chain + DB fixture hai tenants | Không có cross-tenant bug ở mọi endpoint |

**Không cố khởi động một identity provider đầy đủ cho mọi unit test**. Nhưng một integration test tuyên bố “JWT signature verification hoạt động” phải có ký/verify token thật với issuer/JWK trust; `@WithMockUser` không đủ.

### 4.1. Bộ test nên có những lớp bằng chứng nào?

```mermaid
flowchart TD
    UNIT["Unit: scope/role policy functions"] --> SLICE["Security slice: filter/method security"]
    SLICE --> HTTP["HTTP integration: bearer token + real filter chain"]
    HTTP --> IDP["Identity provider integration: OIDC/token lifecycle"]
    HTTP --> DATA["PostgreSQL: ownership/tenant isolation"]
    IDP --> CI["CI with isolated secrets + cleanup"]
    DATA --> CI
```

Đây là các lớp **bổ sung**, không phải tuyến tăng độ mạnh tuyệt đối. Một contract test cho OIDC token endpoint có thể phát hiện breaking response, trong khi full-flow HTTP test phát hiện sai `aud`/mapping quyền; cần đúng loại test cho đúng failure mode.

## 5. Thiết kế vòng đời tài khoản test

Một tài khoản test được quản lý tốt có chu trình:

```mermaid
flowchart LR
    A["Plan: principal + required roles"] --> B["Provision in test identity store"]
    B --> C["Issue test-only credentials"]
    C --> D["Run integration scenarios"]
    D --> E["Revoke/expire + verify state"]
    E --> F["Cleanup or delete owned account"]
    F --> G["Audit / CI report without secrets"]
```

### 5.1. Cần định nghĩa những trường nào?

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Principal ID | Định danh không đụng với test khác |
| Tenant/environment | Không trộn test với dev/prod hoặc tenant khác |
| Role/scope | Quyền tối thiểu cần cho scenario |
| Owner/test run ID | Ai có quyền cleanup credential và state |
| Lifecycle | Thời hạn, cách tạo, cách revoke/delete |
| Expected operations | Endpoint/topic/resource được phép truy cập |
| Forbidden operations | Negative scenarios bắt buộc kiểm thử |
| Audit correlation | Phân biệt test traffic với traffic khác |

### 5.2. Không dùng cùng một tài khoản “admin test” cho mọi case

Nếu mọi test dùng admin, endpoint thiếu check quyền vẫn trả 200 nên bộ test không phát hiện IDOR/BOLA hoặc sai tenant scope. Hãy tạo ít nhất:

- Một user có quyền phù hợp đối với **resource chính chủ**.
- Một user khác cùng role nhưng **không sở hữu resource**.
- Một principal thiếu scope/role cần thiết.
- Một principal có scope rộng hơn chỉ khi bài test thực sự kiểm tra nghiệp vụ quản trị.
- Một case **anonymous** không có credentials.

Thay vì reuse email thật, đặt principal identity tổng hợp và duy nhất theo test run, ví dụ `it-customer-a-<runId>` ở môi trường chỉ test.

### 5.3. Tài khoản ephemeral khác tài khoản dùng chung

| Chiến lược | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Tạo user per-test rồi xóa | Cô lập tốt, teardown rõ | Tốn startup/API calls, phụ thuộc identity provider |
| Tạo user per-class/per-suite | Nhanh, ít provisioning | Dễ bị state rò giữa tests |
| Reuse shared staging user | Setup đơn giản | Concurrency, quota, token revocation, khó truy nguồn |
| Test-only in-memory issuer/users | Deterministic, an toàn với unit/slice | Không chứng minh IdP external behavior |

Nếu bắt buộc dùng shared account trong test environment, nên chia suite theo ownership và giới hạn parallelism; không chạy destructive password-reset/revoke trên cùng principal lúc test khác vẫn dùng.

## 6. Fixture phân quyền: không chỉ roles, còn resource ownership

Role `CUSTOMER` cho phép gọi `GET /orders/{id}` không có nghĩa customer được xem **mọi đơn hàng**. Authorization thực tế thường là kết hợp scope/role và ownership:

\[
\text{Allow} =
\text{Authenticated}
\land \text{HasRequiredPermission}
\land \text{ResourceBelongsToTenantAndPrincipal}
\]

Đây là một **mô hình policy minh họa**. Hệ thống thực có thể thêm ABAC conditions như status, region, delegation, feature flags hoặc relationship-based access.

### 6.1. Ma trận quyền tối thiểu

| Principal | Resource | Operation | Kỳ vọng |
| --- | --- | --- | --- |
| Anonymous | `POST /orders` | Create | 401 nếu API yêu cầu authentication |
| Customer A | Order của A | GET | 200 |
| Customer B | Order của A | GET | 403 hoặc 404 theo anti-enumeration policy |
| Customer A | Order của B | PATCH | Forbidden (403/404) |
| Customer A không có `order:write` | `POST /orders` | Create | 403 nếu đã xác thực nhưng thiếu quyền |
| Support agent có `order:read:support` | Order theo phạm vi hỗ trợ | GET | Cho phép theo tenant/region policy |
| Inventory service principal | Inventory reserve | POST | Cho phép với service scope đúng |
| Inventory service principal | Admin user management | DELETE | Bị từ chối |

**Phân biệt 401 và 403:** trong OAuth2 Bearer resource server, request không có/không hợp lệ credentials thường dẫn tới 401; principal đã xác thực nhưng không đủ quyền thường là 403. Tuy nhiên cách 404 được dùng để che resource tồn tại, access-denied handlers và API contract có thể thay response; test cần bám **policy cụ thể**, không gán cứng mọi BOLA là 403.

### 6.2. Test phải tạo dữ liệu ở database thật

Nếu API authorization dựa vào cột `tenant_id` hoặc `owner_id` trong PostgreSQL, một mock repository trả về đúng entity đã cho không chứng minh query có tenant predicate. Dùng PostgreSQL Testcontainers để seed:

```text
tenant-A / customer-A / order-001
tenant-B / customer-B / order-002
```

Gửi **cùng một URL order-001** với token A và token B rồi quan sát HTTP status **và** absence của side effect không được phép. Đừng chỉ kiểm tra token có role `CUSTOMER`; chính lỗi nằm ở **ràng buộc resource**.

## 7. OAuth2/OIDC: phân biệt các thành phần và trust boundary

Trong mô hình OAuth2/OIDC phổ biến:

- **Authorization server/identity provider** phát tokens theo luồng phù hợp.
- **Resource server** (Order API) xác minh access token và áp authorization policy.
- **OAuth2 client** (Order gọi Inventory) có thể lấy token qua `client_credentials` hoặc workload identity mechanism khác.
- **JWKS endpoint** công bố public keys giúp resource server verify JWT signatures.
- **Access token** được gửi tới resource server; **ID token** của OIDC dành cho chứng minh authentication ở OIDC client, không nên dùng thay access token một cách tùy tiện.

```mermaid
sequenceDiagram
    participant T as Test / OAuth client
    participant IDP as Test authorization server
    participant API as Order resource server
    participant INV as Inventory resource server
    T->>IDP: Token request / test auth flow
    IDP-->>T: Access token for Order audience
    T->>API: Bearer access token
    API->>IDP: Fetch/cache public JWKS when needed
    API-->>T: Authorized response or 401/403
    API->>IDP: Client credentials token request (if configured)
    IDP-->>API: Service access token for Inventory audience
    API->>INV: Bearer service token with reserve scope
```

Không phải mọi deployment đều dùng JWT; OAuth2 access tokens có thể là **opaque tokens** cần introspection. Bài test phải theo architecture thực: JWT resource server cần kiểm tra JWK/signature/claims; opaque token resource server cần kiểm tra introspection endpoint/authentication của client introspection; mTLS-bound/DPoP tokens cần additional proof-of-possession checks nếu được dùng.

### 7.1. Issuer, audience và scope là ba điều khác nhau

| Thuộc tính | Ý nghĩa | Ví dụ failure |
| --- | --- | --- |
| `iss` | Ai phát token | Resource server tin nhầm issuer của môi trường khác |
| `aud` | Token dành cho resource/service nào | Token dành cho Inventory bị dùng gọi Order |
| `exp`/`nbf` | Cửa sổ hiệu lực thời gian | Test clock lệch, token đã hết hạn/chưa hợp lệ |
| `sub` | Subject identity | User B giả dạng user A nếu chỉ tin claim chưa được verify |
| `scope`/`scp` | Quyền được cấp theo OAuth2 | Scope format/mapping sai, 403 hoặc mở quyền sai |
| `roles`/groups | Authority domain của ứng dụng | Role claims chưa được map đúng vào Spring authorities |
| `kid` | Key identifier chọn JWK | Rotation làm resource server không tìm thấy public key |

**Chỉ giải mã payload JWT không phải verify JWT.** Một test dùng decoder bỏ qua signature, audience hoặc issuer không được gọi là “JWT verification integration test”.

## 8. Tạo JWT và khóa ký chỉ phục vụ test

Để kiểm tra Resource Server trong Spring Security, có thể tạo một **RSA/EC key pair chỉ dành cho test run**, expose **public JWKS** qua HTTP test server và ký access token bằng private key nằm trong test process/issuer. Đây là cách thử signature thật mà không mượn production signing key.

### 8.1. Sinh key pair và chuẩn bị JWKS

```java
final class JwtTestIssuerMaterial {
    final RSAKey signingJwk;
    final JWKSet publicJwks;

    JwtTestIssuerMaterial() throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        KeyPair keyPair = generator.generateKeyPair();

        signingJwk = new RSAKey.Builder(
                (RSAPublicKey) keyPair.getPublic()
            )
            .privateKey((RSAPrivateKey) keyPair.getPrivate())
            .keyID("it-kid-" + UUID.randomUUID())
            .algorithm(JWSAlgorithm.RS256)
            .build();

        publicJwks = new JWKSet(signingJwk.toPublicJWK());
    }
}
```

Đây là ví dụ dùng Nimbus JOSE + JWT (`com.nimbusds.jose.jwk.RSAKey`, `JWKSet`, `JWSAlgorithm`) và Java Security. Trong thực hành, handle cryptographic initialization theo test lifecycle. `publicJwks.toString()` hoặc `toJSONObject()` được dùng để cung cấp JWKS cho test HTTP server; **chỉ public key** được công bố. Không đưa private JWK sang endpoint hoặc ghi nó vào CI logs.

**Không làm trong sản phẩm:** sinh RSA key mới mỗi request rồi mong tokens cũ còn hợp lệ; hoặc sử dụng cùng một private key test này để ký token được production tin cậy. Test key chỉ sống trong test environment, không được cấp quyền truy cập production.

### 8.2. Ký access token theo contract

```java
NimbusJwtEncoder encoder = new NimbusJwtEncoder(
    new ImmutableJWKSet<>(
        new JWKSet(testKeys.signingJwk)
    )
);

Instant now = Instant.now();
JwtClaimsSet claims = JwtClaimsSet.builder()
    .issuer(testIssuerUrl)
    .subject("it-customer-a")
    .audience(List.of("order-api"))
    .issuedAt(now)
    .expiresAt(now.plus(Duration.ofMinutes(5)))
    .claim("scope", "order:read order:write")
    .claim("tenant_id", "tenant-A")
    .build();

JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
    .keyId(testKeys.signingJwk.getKeyID())
    .build();

String accessToken = encoder
    .encode(JwtEncoderParameters.from(header, claims))
    .getTokenValue();
```

`testKeys` và `testIssuerUrl` là fixture của test. Mã dùng Spring Security OAuth2 JOSE API các phiên bản hỗ trợ `NimbusJwtEncoder`; điều chỉnh import/version theo dự án. **Không assert hoặc log `accessToken` nguyên văn**, kể cả khi token do test ký, vì thói quen log bearer token sẽ rất dễ bị sao chép sang môi trường không còn an toàn.

### 8.3. Dùng JWKS HTTP stub đúng ranh giới

```java
WireMockServer issuer = new WireMockServer(
    WireMockConfiguration.options().dynamicPort()
);
issuer.start();

String jwksJson = testKeys.publicJwks.toString();
issuer.stubFor(
    get(urlEqualTo("/oauth2/jwks"))
        .willReturn(aResponse()
            .withHeader("Content-Type", "application/json")
            .withBody(jwksJson))
);

String issuerUrl = issuer.baseUrl();
String jwksUrl = issuer.baseUrl() + "/oauth2/jwks";
```

**Đây không phải một OIDC provider hoàn chỉnh**: stub chỉ cấp public JWKS, không tự triển khai discovery, token endpoint, revocation, authorization code/PKCE, user consent hoặc RFC behavior của một IdP. Để verify JWT resource server, có thể cấu hình `issuer-uri` và `jwk-set-uri` tường minh cho ứng dụng test, với issuer validator và audience validator được bật theo contract.

Nếu bài test cần **OIDC discovery** (`/.well-known/openid-configuration`) hoặc token issuance, hãy chạy test IdP implementation có kiểm soát (ví dụ Keycloak Testcontainers/sandbox được phép), không gọi một endpoint JWKS đơn lẻ là “đã kiểm thử OAuth2/OIDC end-to-end”.

### 8.4. Các ca âm tính bắt buộc

| Token | Kỳ vọng |
| --- | --- |
| Ký đúng key, `iss` đúng, `aud` đúng, scope đủ | Thành công theo quyền |
| Bỏ Bearer token | 401 |
| Signature bị sửa | 401 |
| Ký bằng private key khác không nằm trong trusted JWKS | 401 |
| `iss` từ môi trường khác | 401 |
| `aud` dành cho service khác | 401 nếu audience validator được cấu hình |
| `exp` đã qua | 401, xét clock skew cho phép |
| `nbf` ở tương lai | 401 nếu validator áp dụng |
| Token hợp lệ nhưng thiếu `order:write` | 403 |
| Token có `order:write` nhưng tenant B truy cập đơn A | Forbidden/404 theo policy |

Nếu một test `aud` sai vẫn trả 200, đừng sửa assertion thành 200. Kiểm tra có **audience validator** hay chưa; nhiều resource server configurations không tự validate mọi custom claim bạn mong đợi. Tương tự, role mapping từ `scope` hay `roles` phải được cấu hình rõ: Spring Security có thể map scopes thành authorities với prefix `SCOPE_`, nhưng role claims thường cần custom converter.

## 9. Spring Security Test: @WithMockUser phù hợp ở đâu?

`@WithMockUser`, `SecurityMockMvcRequestPostProcessors.jwt()` hoặc test security context support giúp tạo Authentication **ngay trong test context**, rất tiện cho method security và MockMvc tests. Nhưng nó có giới hạn quan trọng:

```java
@WebMvcTest(OrderController.class)
class OrderControllerSecuritySliceTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(
        username = "it-customer-a",
        authorities = {"SCOPE_order:read"}
    )
    void authenticatedMockUserCanReadAllowedControllerPath()
            throws Exception {
        mvc.perform(get("/orders/it-order-1"))
            .andExpect(status().isOk());
    }
}
```

Ví dụ cần mock/wire controller collaborators và resource ownership fixtures thích hợp để `200` có nghĩa. **Không nên tự kết luận** slice test này đã kiểm tra JWT signature, issuer/JWKS endpoint, HTTP socket, container networking hoặc credentials đời thực: Authentication đã được tạo trực tiếp cho mock request.

### 9.1. Khi nào dùng mocked authentication?

- Unit test `AuthorizationManager`, policy functions hoặc method-level authorization.
- Controller slice test muốn tập trung error mapping/validation.
- Test service logic trong đó authentication principal là input được kiểm soát.

### 9.2. Khi nào phải đi qua real HTTP?

- Xác minh `Authorization: Bearer` được parse bởi Spring Security filter chain.
- Xác minh JWT signature/`iss`/`aud`/`exp` validators hoạt động.
- Xác minh SecurityContext được tạo trên **server request thread**, không phụ thuộc JUnit thread.
- Xác minh status 401/403, `WWW-Authenticate` và HTTP response body theo policy.
- Xác minh gateway/header forwarding, TLS, cookie, CORS, CSRF khi chúng là yêu cầu của hệ thống.

Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, test thread và HTTP server thread không chia sẻ một Authentication đơn giản chỉ vì JUnit test được gắn `@WithMockUser`. Cách đúng là **gửi credentials trên HTTP request thật**.

### 9.3. Tránh tắt security để làm integration test xanh

```java
// Phản mẫu khi mục tiêu là authentication integration:
@Profile("integration")
@Bean
SecurityFilterChain allowEverything(HttpSecurity http) {
    // permitAll() cho mọi endpoint.
}
```

Nếu test cần kiểm chứng security, không được thay chain production bằng `permitAll()`. Có thể thay identity provider bằng **test-only issuer**, nhưng **giữ resource server validation và authorization policy thực** trong app. Một profile test mà bỏ hết filters chỉ phù hợp khi scope đã được đổi thành “application logic không bao gồm security”.

## 10. HTTP integration: gửi Bearer token qua socket thật

Một integration test thường dùng `@SpringBootTest(RANDOM_PORT)` để khởi động embedded web server; `TestRestTemplate`, `RestClient` hoặc `WebTestClient.bindToServer()` gửi HTTP thật đến cổng động.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class OrderBearerSecurityIT {

    @Autowired TestRestTemplate http;
    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired JwtTokenFixtures tokens;

    @Test
    void givenCustomerAToken_whenPosting_thenOrderBelongsToA() {
        String externalId = "it-" + UUID.randomUUID();
        String token = tokens.customerToken(
            "customer-A", "tenant-A", "order:write"
        );

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);
        headers.setContentType(MediaType.APPLICATION_JSON);

        HttpEntity<CreateOrderRequest> request =
            new HttpEntity<>(
                new CreateOrderRequest(externalId, "BOOK-001", 2),
                headers
            );

        ResponseEntity<CreateOrderResponse> response =
            http.exchange(
                "/orders",
                HttpMethod.POST,
                request,
                CreateOrderResponse.class
            );

        assertThat(port).isGreaterThan(0);
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);

        UUID id = Objects.requireNonNull(response.getBody())
            .orderId();
        assertThat(readCommittedOrderTenant(id))
            .isEqualTo("tenant-A");
    }
}
```

`JwtTokenFixtures`, DTOs và `readCommittedOrderTenant` là **test helpers/domain API minh họa**, chưa phải class có sẵn trong Spring. Test thực phải cấu hình test issuer/JWKS, PostgreSQL Testcontainers/migrations, các dependencies bắt buộc của app và đọc **committed state** từ transaction độc lập. Nếu endpoint trả 202 trước khi async order write hoàn tất, dùng bounded polling thay vì đọc ngay.

**Điểm phải kiểm tra:** token được **gắn vào HTTP header** và server resource server thực sự validate token. `@WithMockUser` trên method JUnit không thay thế bước này.

### 10.1. Negative HTTP requests

```java
@Test
void givenNoBearer_whenPosting_thenUnauthorized() {
    ResponseEntity<String> response = http.postForEntity(
        "/orders",
        new CreateOrderRequest("it-anon", "BOOK-001", 2),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.UNAUTHORIZED);
}

@Test
void givenReadOnlyToken_whenPosting_thenForbidden() {
    String token = tokens.customerToken(
        "customer-A", "tenant-A", "order:read"
    );
    HttpHeaders headers = new HttpHeaders();
    headers.setBearerAuth(token);

    ResponseEntity<String> response = http.exchange(
        "/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            new CreateOrderRequest(
                "it-no-write-" + UUID.randomUUID(),
                "BOOK-001",
                2
            ),
            headers
        ),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.FORBIDDEN);
}
```

Khi test access denied, còn phải assert **không có committed order/outbox/Inventory side effect** với request ID đó. Một `403` từ security filter là tín hiệu tốt, nhưng nếu service đã thực hiện ghi trước khi policy check chạy, test cần phát hiện effect sai.

### 10.2. Session/cookie và Bearer token là hai mô hình khác nhau

Nếu app dùng **session cookie**, cần test `Set-Cookie`, cookie flags, session fixation/expiration, logout và CSRF theo authentication architecture. Nếu API dùng stateless Bearer token, test headers tương ứng; không tắt CSRF cho mọi nơi chỉ vì có test lỗi 403. Phải xác định **browser-cookie endpoint** có cần CSRF protection còn machine-to-machine Bearer API có chính sách nào.

## 11. Test identity provider thực: khi nào dùng Keycloak hoặc sandbox?

Một JWKS stub đủ để kiểm tra phần **Resource Server xác minh token**. Nhưng những hành vi sau thuộc **Authorization Server/IdP**:

- Tạo và disable tài khoản, password lifecycle, MFA/OTP flows (nếu thuộc scope).
- Token issuance cho `client_credentials`, authorization code + PKCE hoặc device flow.
- Phân quyền client/role mapper, consent, refresh token, revocation/session logout.
- JWKS key rotation, discovery metadata, token expiry và token exchange.

Khi mục tiêu là những hành vi này, dùng **IdP test instance** được kiểm soát (ví dụ Keycloak Testcontainers hoặc sandbox riêng), không chỉ mock `JwtDecoder`.

### 11.1. Provision realm/client/user chỉ trong test

Một fixture IdP nên có:

```text
realm/environment:   integration-run-<runId>
client:              order-service-it
test customer A:     it-customer-a-<runId>
test customer B:     it-customer-b-<runId>
scopes:              order:read, order:write
service principal:   inventory-caller-it
token TTL:           bounded, realistic
cleanup:             delete test realm/resources or dispose container
```

Đây là **ví dụ quy ước**, không phải script provision có thể áp thẳng vào IdP bất kỳ. Một số IdP không cho tạo realm per test; thay bằng tenant/organization test và resource ownership rõ. Không dùng shared administrator token của staging cho mọi test trừ khi có quản lý secret/permission/teardown đúng phạm vi.

### 11.2. Test OIDC discovery riêng với JWKS verification

Một bài có thể assert:

1. Client lấy discovery document từ issuer test.
2. `jwks_uri`, token endpoint và supported algorithms đúng contract.
3. Client lấy token từ **token endpoint thật của IdP test**.
4. Order resource server xác minh signature/claims bằng JWKS.
5. Token từ client thiếu scope bị 403.

Đừng đồng nhất “JWT verifier trả 200” với “authorization code + PKCE login flow hoạt động”: đó là hai ranh giới khác nhau.

### 11.3. Tránh phụ thuộc hosted sandbox khi không cần

Một hosted IdP test tenant có thể giới hạn tốc độ, đòi kết nối internet hoặc thay đổi cấu hình ngoài giờ làm. CI deterministic thường phù hợp với IdP container/in-process fixture cho phần local integration; dùng sandbox riêng cho một bộ hợp đồng/compatibility smoke ít hơn, có người sở hữu và credential được quản lý.

## 12. OAuth2 client_credentials: tài khoản máy không phải tài khoản người dùng

Order gọi Inventory qua service-to-service HTTP có thể cần **access token cho chính workload Order**, không dùng token của customer A để làm thay cho client credentials trừ khi thiết kế có token exchange/on-behalf-of rõ.

```mermaid
sequenceDiagram
    participant O as Order service
    participant IDP as Test token endpoint
    participant I as Inventory
    O->>IDP: client_credentials (client auth)
    IDP-->>O: Access token aud=inventory-api, scope=inventory.reserve
    O->>I: POST /reservations + Bearer service token
    I-->>O: 201 / 401 / 403 according to policy
```

### 12.1. Test token acquisition đúng cách

Với một HTTP stub/IdP test server, kiểm tra outbound token request dùng grant type/client authentication đúng cơ chế đã chọn. **Client secret nên được cấp bằng test fixture/secret source**, không ghi hardcoded secret dùng chung trong repository. Nếu client hỗ trợ `private_key_jwt` hoặc mTLS client auth, test phải triển khai đúng phương thức ấy; không chuyển về `client_secret_post` chỉ để setup dễ hơn.

### 12.2. Test service token được gửi đúng audience

- Access token do test issuer phát có `aud=inventory-api`.
- Token có scope `inventory.reserve`, không mang `order.admin`.
- Inventory resource server kiểm tra signature, issuer, audience, expiry và scope.
- Order retry HTTP 503 giữ **operation identity**, nhưng có thể refresh **access token** nếu đã hết hạn; idempotency key không được thay bằng token mới.

### 12.3. Không đặt bearer token vào URL

Không gửi access token qua query string như `?access_token=...`; URLs thường xuất hiện trong logs, history, proxy và monitoring. Sử dụng `Authorization: Bearer` header hoặc cơ chế proof-of-possession tương ứng; khi log HTTP outbound phải redact header.

### 12.4. Cẩn trọng với token cache

OAuth2 client có thể cache access token theo client registration/principal. Nếu tests dùng một shared `OAuth2AuthorizedClientManager`, testcase đổi scope/expiry có thể bị cached token từ test khác ảnh hưởng. Dùng riêng client registration hoặc context/identity theo suite, clock injection/expiry handling rõ và dọn token cache nếu có; không để test A revoke token chung làm test B fail ngẫu nhiên.

## 13. Kết nối Testcontainers bằng credential tổng hợp, không phải production secret

Testcontainers giúp khởi động PostgreSQL, Redis, Kafka, IdP hoặc broker với cấu hình test-only. Credentials cần **có hiệu lực trong container của bài test**, không dùng env production.

### 13.1. PostgreSQL Testcontainer với mật khẩu test-only

```java
@Testcontainers
@SpringBootTest
class OrdersDatabaseAuthenticationIT {
    static final String TEST_DB_PASSWORD =
        UUID.randomUUID().toString();

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("order_it_app")
            .withPassword(TEST_DB_PASSWORD);

    @DynamicPropertySource
    static void postgres(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password",
            POSTGRES::getPassword
        );
    }
}
```

Mật khẩu này là **synthetic per-test-class secret**, không được dùng ở môi trường khác. Testcontainers `PostgreSQLContainer` có thể tạo user với quyền cao trên database disposable để tiện setup; nếu muốn **kiểm tra least-privilege production-like DB ACL**, cần provision **application role riêng** với `GRANT` giới hạn và tách migration/DDL role, rồi chạy test xác minh từ chối thao tác vượt quyền.

**Lưu ý:** `@DynamicPropertySource` truyền property cho Spring context, không tạo ranh giới bảo mật mới. Đừng `System.out.println(POSTGRES.getPassword())` hoặc in toàn bộ Spring Environment vào CI logs.

### 13.2. Cổng động và readiness

Spring Boot app phải lấy `getJdbcUrl()` và credential cùng container. Nếu app chạy trong **host JVM**, Testcontainers mapped port thường là endpoint đúng. Nếu app chạy trong **container khác**, cần Docker network alias/port phù hợp. Một test đăng ký đúng password nhưng kết nối sai host có thể báo lỗi giống `authentication failed`; kiểm tra error class và topology trước khi xoay mật khẩu.

### 13.3. Test integration không nên dùng public/shared password

Các chuỗi ví dụ như `test` hoặc `changeme` có thể xuất hiện trong tài liệu minh họa, nhưng không nên biến thành secret chung được hardcode trong repository, pipeline hoặc production profile. Với disposable local container, random password per run giúp tránh giả định phụ thuộc lẫn nhau; với managed staging dependency, secrets phải đến từ secret manager/CI credential store có owner.

## 14. Không để secret trong source, logs, reports và process output

Đường đi của một secret có thể là:

```mermaid
flowchart LR
    SRC["Secret manager / CI credential store"] --> RUN["Job runtime"]
    RUN --> APP["Spring config / client auth"]
    APP --> DEP["Test dependency"]
    RUN -.->|"Rủi ro"| LOG["Logs / reports / traces"]
    APP -.->|"Rủi ro"| DUMP["Exception / debug dump"]
    DEP -.->|"Rủi ro"| ART["Artifacts / snapshots"]
```

**Điểm bị rò phổ biến**: token trong URL, `Authorization` header trong WireMock request journal, `application.yml` copy vào test report, exception nêu nguyên request với secrets, build command `--password=...`, Docker inspect/container environment, shell history, `ps` output, artifact chứa keystore.

### 14.1. Quy tắc bảo vệ secret trong CI

- Sử dụng **credential store/secret manager** hoặc workload identity (OIDC federation) của CI platform khi có; không commit secret vào Git.
- Dùng principal được cấp quyền đúng **test environment**, không có đường đến production trừ khi có quy trình được phép và giới hạn nghiêm ngặt.
- Không đưa secret vào job name, arguments hiển thị, URL, cache key hoặc test names.
- Tắt/giới hạn HTTP wire logging đối với `Authorization`, `Cookie`, client assertions và token endpoints; nếu cần request journal, redact trước khi lưu artifact.
- Cấu hình masking, nhưng **không coi masking là bảo đảm tuyệt đối** (secret có thể bị encode/split, xuất hiện trong binary artifact hoặc log từ subprocess).
- Không in toàn bộ `Environment`/`System.getenv()` để debug.
- Tách job có quyền lấy secret khỏi build chạy trên pull request không tin cậy.
- Xóa/revoke credentials sau suite theo policy, không chỉ xóa biến ở cuối method.

### 14.2. Secret scanning và phản ứng khi lộ

Nếu test token/client secret vô tình xuất hiện trong Git log hoặc CI artifact có thể truy cập rộng, không chỉ xóa dòng code rồi coi như xong. Phải **revoke/rotate credential đã lộ**, đánh giá phạm vi sử dụng/log retention, làm sạch artifacts theo quy trình của tổ chức và bổ sung kiểm soát để tránh tái diễn.

### 14.3. Fixture có thể dùng placeholder nhưng không giả làm credential thực

Trong tài liệu và test source, sử dụng placeholders mô tả rõ như `<injected-test-client-secret>` hoặc generate synthetic key tại runtime. Đừng cung cấp một khóa trông giống production bearer token và mô tả nó như “đăng nhập được” nếu không có test issuer/credential setup thực sự.

## 15. CI secret injection và workload identity

Một pipeline CI có thể cần credential để gọi **staging IdP**, lấy một artifact từ secret store hoặc chạy compatibility smoke trên dependency do tổ chức quản lý. Cần phân biệt:

1. **Local synthetic credentials** do test tự sinh để kết nối disposable Testcontainers.
2. **Environment credentials** đã được provision trước trong credential manager cho môi trường test dùng chung.
3. **Workload identity/federation** cho phép CI job đổi short-lived identity token thành quyền truy cập dịch vụ mà không lưu một long-lived client secret trong repository.

### 15.1. Mô hình trust tối thiểu

```mermaid
flowchart LR
    JOB["Protected CI job"] --> OIDC["CI OIDC identity token"]
    OIDC --> STS["Cloud/secret-store federation"]
    STS --> SHORT["Short-lived test environment credential"]
    SHORT --> DEP["Allowed integration dependency"]
    JOB -.->|"Untrusted PR should not receive"| SHORT
```

Một provider có thể yêu cầu **subject, repository/ref, audience, environment hoặc workflow claims** khớp policy trước khi cấp quyền. Không phải mọi CI platform/secret manager đều hỗ trợ cùng cơ chế; chọn phương thức theo hệ thống hiện có.

### 15.2. Phạm vi của principal CI

| Principal | Được phép | Không được phép |
| --- | --- | --- |
| Pull-request validation job | Compile, unit/slice/ephemeral Testcontainers | Đọc staging/prod secret mặc định |
| Protected integration job | Lấy credential test tenant riêng | Thay đổi production users/keys |
| Test fixture provisioning job | Tạo/xóa users/resource có prefix test | Xóa shared user khác hoặc toàn tenant |
| Security smoke job | Read-only hoặc scoped mutations đã định | Sử dụng wildcard admin trên mọi hệ thống |

Nếu cần write access cho staging test API, dùng tài khoản **không có đường tới production** và một namespace/resource set được phép. Không khuyến khích bật secrets cho workflows chạy mã PR không tin cậy chỉ để tăng coverage.

### 15.3. Thứ tự ưu tiên khi lấy credential

- Với dependency **disposable trong Docker**: sinh credential tổng hợp trong runtime và truyền qua dynamic properties.
- Với managed test dependency: lấy credential từ secret manager/CI credential store; cấp quyền tối thiểu và có expiry.
- Với service hỗ trợ workload identity: ưu tiên token ngắn hạn thay long-lived password khi phù hợp.
- Với tài khoản con người: không dùng password cá nhân của developer/QA làm CI credential.

### 15.4. Đừng dùng env var để truyền bí mật cho output

Environment variable có thể là một **kênh truyền runtime**, nhưng vẫn có thể xuất hiện qua process inspection, container metadata hoặc debug dumps theo môi trường. Hạn chế lifetime, quyền đọc và logging, cân nhắc secret mounts/credential providers khi hỗ trợ. Không đặt secret trong `gradle -Ppassword=...` hoặc CLI arguments nếu công cụ/process list có thể ghi lại arguments.

## 16. mTLS và certificate fixture: kiểm tra handshake thật

Một số service-to-service calls dùng **mutual TLS** thay hoặc bổ sung OAuth2 token. Có bốn thành phần cần quản lý đúng:

- **Server certificate/private key:** server chứng minh danh tính; certificate có SAN khớp hostname client gọi.
- **Client certificate/private key:** service client trình chứng chỉ nếu server yêu cầu mutual authentication.
- **Truststore/CA:** mỗi phía tin đúng CA hoặc certificate theo policy.
- **Keystore password/key password:** secret để bảo vệ file hoặc key material.

```mermaid
sequenceDiagram
    participant C as Order mTLS client
    participant S as Inventory mTLS server
    C->>S: TLS ClientHello
    S-->>C: Server certificate + CertificateRequest
    C->>C: Verify server trust chain + SAN
    C->>S: Client certificate + proof of key possession
    S->>S: Verify client CA/cert/policy
    S-->>C: TLS established
    C->>S: Authorized HTTPS request
```

### 16.1. Test-only CA/certificates

Để kiểm chứng đúng TLS, tạo **test-only CA và leaf certificates**, có hạn dùng ngắn phù hợp suite, SAN đúng với hostname thực mà client kết nối, Extended Key Usage thích hợp cho server/client auth và private key không lộ logs. Có thể sinh trong test bootstrap hoặc dùng fixture certificate chỉ được **test environments** tin cậy; đừng đem production private key/certificate từ hệ thống thật vào source.

### 16.2. Negative mTLS scenarios

| Scenario | Kỳ vọng |
| --- | --- |
| Đúng client cert, đúng server CA/SAN | TLS handshake thành công; app-level authorization tiếp tục |
| Không trình client cert khi server yêu cầu | Handshake/authentication fail |
| Client cert ký bởi CA không được trust | Bị từ chối |
| Server cert SAN không khớp host | Client xác minh hostname fail |
| Server cert hết hạn | TLS verification fail theo policy |
| Client cert hợp lệ nhưng không có scope/resource permission | TLS thành công, **application authorization vẫn có thể 403** |
| Cert bị rotate sang CA mới được trust đúng | Handshake thành công sau cập nhật trust |

Không “sửa” test bằng `trustAll`, `insecureSkipVerify` hoặc disable hostname verification. Điều đó làm test không còn kiểm chứng TLS security boundary.

### 16.3. TCP/network topology ảnh hưởng SAN

Nếu app chạy ở host JVM và gọi `https://localhost:<mappedPort>`, server test certificate cần SAN `localhost` hoặc endpoint DNS tương ứng. Nếu app chạy trong Docker network với alias `inventory-it`, certificate cần SAN phù hợp alias đó. Thay host bằng IP nhưng không cập nhật SAN có thể gây lỗi TLS **đúng chức năng**, không phải lỗi CI cần bỏ qua.

### 16.4. Chứng chỉ và JWT là hai quyền độc lập

Server có thể yêu cầu cả mTLS client identity **và** OAuth2 scope. Test nên phân biệt:

- TLS handshake success nhưng thiếu scope → application trả 403.
- Valid token nhưng client cert không được trust → handshake fail trước HTTP response.
- Cả hai hợp lệ nhưng user/tenant resource không thuộc quyền → forbidden theo domain policy.

## 17. Kafka SASL/ACL: producer và consumer cần hai tập quyền khác nhau

Kafka Testcontainer mặc định có thể chạy **không bật authentication/authorization** để test serialization/delivery nhanh. Nhưng nếu bài học muốn chứng minh ACL và service principal, phải khởi động **broker test đã cấu hình security** (ví dụ SASL/SCRAM hoặc mTLS/ACL theo policy thực).

### 17.1. Tách principal theo operation

| Principal | Resource | Permission tối thiểu |
| --- | --- | --- |
| Order publisher | Topic `order.created.it` | Produce/write (+ mô hình cần metadata/idempotent permissions) |
| Reservation consumer | Topic `order.created.it` | Read |
| Reservation consumer | Group `reservation-it-<runId>` | Consumer group read/describe theo broker ACL model |
| Test provisioner | Chỉ test topics/groups | Tạo/xóa khi có chủ đích, không admin wildcard |
| Unauthorized service | Test topic | Bị từ chối |

Kafka ACL permissions chính xác phụ thuộc broker version/security mode, client functionality (transactional ID, idempotent producer, admin API) và config. Vì vậy không chỉ viết một bảng `READ/WRITE` rồi giả định đã cấp đủ; chạy positive/negative test với **principal thực** và error type tương ứng.

### 17.2. Test kết nối SASL qua Testcontainers

Một bài integration test có thể:

1. Provision broker test với SASL/ACL thực, topic riêng theo suite.
2. Tạo producer principal chỉ có quyền publish topic của nó.
3. Gửi event và chờ broker acknowledgement.
4. Tạo consumer principal có quyền read topic + group, đợi assignment rồi đọc event.
5. Dùng principal thiếu quyền và assert `TopicAuthorizationException`, `GroupAuthorizationException` hoặc mapped error theo Kafka client version/operation.
6. Sau test, revoke test credentials/xóa topic nếu môi trường disposable và không ảnh hưởng suite khác.

Không sửa test bằng cách chuyển `security.protocol` sang PLAINTEXT khi mục tiêu là kiểm chứng SASL/TLS. Nếu chỉ muốn test Kafka business flow không thuộc security scope, dùng broker insecure disposable **nhưng ghi đúng giới hạn bằng chứng**.

### 17.3. Principal fail auth khác broker unavailable

- Wrong SASL credentials → authentication failure.
- Missing topic/group ACL → authorization failure.
- Wrong advertised listener/DNS/TLS → connection/handshake/transport failure.
- Broker outage → availability/timeout.

Đừng quy tất cả thành “Kafka timeout”; test phải phân loại để vận hành biết cần rotate credential, sửa quyền hay sửa network.

## 18. Redis ACL: quyền key pattern và lệnh thực

Redis hỗ trợ ACL với users, command categories và key patterns. Nếu hệ thống dựa vào Redis ACL để giới hạn service, phải test trên Redis instance đã bật ACL, không chỉ dùng prefix:

```text
order-service:
  được đọc/ghi keys thuộc "it:<runId>:order:*"
  được thực hiện các lệnh được allowlist

reporting-service:
  chỉ đọc keys thuộc "it:<runId>:reporting:*"

other-service:
  không được truy cập namespace của order-service
```

Đây là **policy minh họa**, không phải chuỗi Redis `ACL SETUSER` hoàn chỉnh. Redis ACL cú pháp và cách khai báo patterns/categorie theo version, cần provision đúng trong test container.

### 18.1. Kiểm tra cả positive và negative

- App Redis client với username/password đúng có thể `GET`/`SET` trong namespace được cấp.
- Cùng user cố `DEL` key ngoài prefix hoặc chạy command bị cấm → `NOPERM`/mapped exception.
- Wrong password/user disabled → authentication fail.
- User quyền read-only không thể write.
- Nếu Redis CacheManager dùng `SCAN`, `EVAL` hoặc batch deletion, ACL test phải xét các commands thực sự mà cache manager dùng.

### 18.2. Prefix không phải firewall

Prefix `integration:tenant-A` chỉ giảm va chạm logic; nếu Redis credential có wildcard `allkeys` thì code sai vẫn có thể đọc tenant B. Cần **ACL/instance/namespace design** phù hợp và endpoint authorization trong ứng dụng. Một API không được quyền xem dữ liệu tenant B cũng không nên trả dữ liệu ấy chỉ vì biết Redis key.

### 18.3. Không dùng FLUSHDB/FLUSHALL trong suite dùng Redis chung

Ngay cả khi user test có quyền dùng `FLUSHDB`, command này xóa cả database logic, có thể phá test khác. Dùng disposable container, namespace theo run hoặc exact-key cleanup; tài khoản ứng dụng bình thường không nên có quyền admin/destructive commands nếu không cần.

## 19. Database user và migration user: tách quyền thật để phát hiện lỗi

Nhiều bài test dùng cùng PostgreSQL superuser cho Flyway migrations và business queries. Điều đó đơn giản, nhưng không phát hiện việc application accidental có quyền `DROP TABLE` hay truy cập schema không được phép.

### 19.1. Nguyên tắc hai principals

```text
Migration identity:
  tạo/sửa schema khi migration, giới hạn DB/schema của test.

Application identity:
  SELECT/INSERT/UPDATE/DELETE trên các tables cần thiết;
  quyền sequences/functions nếu ORM cần;
  không có quyền DDL/admin ngoài scope.
```

Trên PostgreSQL, table privileges, sequence privileges, schema USAGE và default privileges có thể phải cấu hình riêng. Nếu test thất bại vì `permission denied for sequence`, đừng chỉ grant superuser; kiểm tra **quyền thực** mà application cần.

### 19.2. Test âm tính có giá trị

| Operation | Principal | Kỳ vọng |
| --- | --- | --- |
| Insert order | App identity | PASS |
| Select order chính chủ theo query domain | App identity | PASS |
| Truy cập private schema ngoài quyền | App identity | Permission denied |
| Drop business table | App identity | Permission denied |
| Apply migration DDL | Migration identity | PASS |
| Read test secrets table không thuộc app | App identity | Permission denied |

Nếu quyền ở production tách schema nhưng test dùng một datasource superuser, integration test không có bằng chứng về least privilege. Một số apps cần nhiều transaction managers hoặc schemas; cấp quyền theo actual design thay vì sao chép chính sách trên.

### 19.3. Không làm rò password qua connection diagnostics

Khi debug `FATAL: password authentication failed`, chỉ log username, db alias/host đã sanitize và error category. Không log JDBC URL nếu URL chứa embedded password, `DataSourceProperties.toString()` chưa được kiểm tra hoặc `pgpass` file nội dung secret.

## 20. Token expiry, refresh, revocation và session invalidation

Một access token có thể hợp lệ ở bước authentication nhưng không còn được chấp nhận sau thời điểm hoặc sự kiện khác. Các cơ chế khác nhau có semantics khác nhau:

| Sự kiện | JWT self-contained | Opaque token/introspection | Session cookie |
| --- | --- | --- | --- |
| Token hết `exp` | Verifier có thể từ chối sau clock skew | Introspection có thể báo inactive | Cookie/session expiry policy |
| User bị disable | JWT đã phát **có thể vẫn hợp lệ** đến exp trừ khi có thêm revocation check | IdP có thể báo inactive | Session có thể bị invalidate |
| Refresh token bị revoke | Không nhất thiết ảnh hưởng access JWT đã phát | Tùy IdP policy | Tùy session architecture |
| Signing key rotate | JWT verifier cần JWKS mới/old key trong overlap | Không luôn liên quan | Không luôn liên quan |
| Logout | Không tự biến tất cả Bearer JWT thành vô hiệu tức thì | Có thể ảnh hưởng token/session server-side | Session server có thể bị xóa |

**Không hứa “logout thu hồi mọi JWT ngay lập tức”** nếu hệ thống chỉ validate `exp` và signature offline. Nếu requirement cần immediate revocation, phải có denylist/introspection/session lookup hoặc cơ chế tương ứng, rồi test qua boundary đó.

### 20.1. Kiểm tra expiry không phụ thuộc sleep lâu

Ở test JWT validation logic, có thể inject `Clock` vào token issuer/validator theo API hỗ trợ để tạo token đã hết hạn hoặc chưa hiệu lực. Với HTTP integration, ký token có `exp` trong quá khứ rõ ràng và gửi request qua Resource Server thật. Tránh `Thread.sleep(60_000)` để chờ token hết hạn trên CI.

### 20.2. Clock skew làm assertion cần rõ

JWT validators có thể cho phép một khoảng lệch đồng hồ. Token hết hạn vài millisecond trước hiện tại có thể vẫn được chấp nhận theo skew policy. Để test rejection, tạo `exp` đủ xa trong quá khứ so với allowed skew; để test boundary chính xác, inject clock và cấu hình skew tường minh.

### 20.3. Refresh token là bí mật dài hạn hơn access token

Refresh token có thể có khả năng xin access token mới; không ghi vào source/logs hoặc reuse giữa nhiều tests không cô lập. Test rotation/reuse detection phải tạo token chain per-account/per-run, không dùng cùng refresh token trong parallel tests trừ khi chính mục tiêu là thử concurrent refresh behavior.

### 20.4. Session và cache cleanup

Nếu application lưu session, revocation list hoặc token introspection cache trong Redis, test revoke/logout phải quan sát **cache key/session state thực**. Kết quả logout 200 không tự chứng minh request tiếp theo bị từ chối, nhất là khi JWT resource server cache kết quả validation hoặc gateway cache session. Test cần:

1. Đăng nhập/nhận token và gọi được endpoint.
2. Revoke/logout theo contract.
3. Gửi lại **chính credential đó** qua HTTP.
4. Assert bị từ chối sau thời hạn consistency cho phép.
5. Cleanup Redis keys và account fixtures đúng owner.

## 21. Signing key rotation và JWKS cache trong Spring Security

Khi IdP đổi khóa ký từ `kid=K1` sang `kid=K2`, Resource Server thường cache JWKS trong một khoảng thời gian. Một test token mới có thể fail tạm nếu verifier chưa fetch key mới, hoặc một token cũ có thể tiếp tục hợp lệ nếu key cũ vẫn được public và token chưa hết hạn.

### 21.1. Mô hình rotation an toàn

```mermaid
sequenceDiagram
    participant IDP as Test issuer
    participant API as Order Resource Server
    IDP->>IDP: Public JWKS initially contains K1
    API->>IDP: Fetch JWKS K1
    IDP->>IDP: Add K2 while retaining K1
    IDP->>IDP: Start signing new tokens with K2
    API->>IDP: Refresh JWKS when needed per cache policy
    API-->>API: Verify K1 and K2 during overlap
    IDP->>IDP: Retire K1 after token TTL/overlap policy
```

### 21.2. Test các mốc

- Token K1 hợp lệ trước rotation.
- JWKS chứa K1+K2, token K2 được xác minh sau refresh theo policy.
- Token K1 còn hợp lệ trong giai đoạn overlap nếu chưa hết hạn.
- Sau khi key K1 bị retire và verifier cache được cập nhật, token K1 không còn được chấp nhận theo security policy.
- Token ký bằng key không thuộc JWKS chưa từng được trust luôn bị từ chối.

Không dựa vào một `Thread.sleep` cố định rồi kết luận cache đã refresh; có thể cấu hình cache/decoder test riêng, trigger refresh theo API hợp lệ hoặc chờ condition với deadline phù hợp. Nếu bài test cần chạy rotation end-to-end của IdP thật, dùng sandbox/container IdP, không chỉ đổi JSON của một WireMock server khi decoder cache không refresh như mong đợi.

### 21.3. Tránh đột ngột xóa key cũ

Nếu IdP rút public key K1 ngay khi bắt đầu ký bằng K2, các JWT K1 còn hiệu lực có thể đột nhiên bị 401. Điều này có thể là chính sách khẩn cấp hợp lệ khi key compromise, nhưng bình thường cần overlap/TTL được thiết kế. Test nên phân biệt **planned rotation** với **emergency key revocation**.

## 22. Account lockout, rate-limit và thử nhiều phiên đồng thời

Các test đăng nhập nhiều lần với password sai có thể kích hoạt **account lockout** hoặc IP/client rate-limit, làm suite khác fail mặc dù tài khoản dùng chung “đúng mật khẩu”. Đây là lý do không reuse một user chung cho mọi negative login test.

### 22.1. Fixture khác nhau cho các kịch bản

- `login-success-user`: chỉ dùng cho happy path, không brute-force negative.
- `invalid-password-user`: dùng để kiểm tra wrong password limit, có cleanup/unlock.
- `locked-user`: được provision vào trạng thái locked để kiểm tra 423/401/403 theo contract.
- `revoked-user`: dùng riêng cho lifecycle/revocation.
- `multi-session-user`: dùng riêng cho concurrent token refresh/logout.

HTTP status chính xác và số attempts dẫn tới lockout là policy của IdP/app; không tự cho rằng mọi hệ thống dùng 423 Locked. Không gọi production IdP để thử giới hạn đăng nhập có thể làm khóa tài khoản thật.

### 22.2. Concurrency test không dùng shared mutable username

Hai JUnit tests có thể cùng đổi password/reset MFA cho một test account. Một test khác dùng token vừa bị revoke rồi fail. Tách principal per-test/suite hoặc dùng lock/serialized destructive tests. Khi resource provisioning có eventual consistency, chờ account ready qua API được phép; không ngủ cố định.

### 22.3. Account deletion không xóa hết dấu vết

Sau khi xóa user IdP, vẫn có thể còn audit events, sessions trong Redis, business rows trong PostgreSQL, Kafka events hoặc JWT đã phát còn hiệu lực. Cleanup phải theo policy và không xóa audit bắt buộc của môi trường dùng chung. Trong disposable Testcontainers, hủy toàn bộ environment sau suite thường đơn giản hơn xóa từng tài khoản, nhưng cần không để lại artifacts chứa secrets.

## 23. Kiểm tra tác dụng phụ khi authorization bị từ chối

Một security integration test không nên kết thúc ở `status=403` nếu controller/service có nguy cơ tạo side effect **trước khi** authorization được kiểm tra. Với Order workflow, một request trái quyền không được tạo:

- Order record mới trong PostgreSQL.
- Outbox event hoặc message Kafka về order trái quyền.
- Inventory reservation.
- Redis cache entry hiển thị dữ liệu của tenant khác.
- Audit record ghi sai như một action đã thành công.

### 23.1. Kiểm tra negative path qua HTTP và committed reader

```java
@Test
void givenCustomerB_whenPostingForTenantA_thenNoOrderIsCreated() {
    String externalId = "it-denied-" + UUID.randomUUID();
    String tokenB = tokens.customerToken(
        "customer-B", "tenant-B", "order:write"
    );

    HttpHeaders headers = new HttpHeaders();
    headers.setBearerAuth(tokenB);
    headers.setContentType(MediaType.APPLICATION_JSON);

    ResponseEntity<String> result = http.exchange(
        "/tenants/tenant-A/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            new CreateOrderRequest(
                externalId, "BOOK-001", 2
            ),
            headers
        ),
        String.class
    );

    assertThat(result.getStatusCode())
        .isIn(
            HttpStatus.FORBIDDEN,
            HttpStatus.NOT_FOUND
        );

    assertThat(countCommittedOrders(externalId)).isZero();
    assertThat(countCommittedOutbox(externalId)).isZero();
}
```

`/tenants/{tenantId}/orders`, DTOs, `tokens` và count helpers là **domain/test API minh họa**. Nếu hệ thống phân biệt `403` và `404` chặt theo contract, không dùng `isIn`; hãy assert **đúng một status được quy định**. DB readers phải chạy từ transaction độc lập sau request completion, không đọc entity trong test-managed transaction chưa commit.

### 23.2. Tránh kiểm tra “không có event” bằng một lần polling ngay

Nếu outbox publisher hoặc Kafka consumer xử lý bất đồng bộ, assert “không có event” ngay sau 403 không đủ chứng minh event sẽ **không bao giờ xuất hiện**. Hãy chặn workflow trước outbox write bằng authorization boundary thích hợp, hoặc kiểm tra durable invariant: không có committed order/outbox của external ID và publisher không thể phát từ nguồn không tồn tại. Nếu test có side-effect probe, đợi worker đến terminal/quiescent checkpoint rồi kiểm tra log/journal theo correlation ID.

### 23.3. Audit từ chối khác audit thành công

Một security system có thể cố ý ghi audit event `ACCESS_DENIED` ngay khi request bị từ chối. Vì thế “không có **bất kỳ** side effect nào” là kết luận sai; cần phân biệt **business side effect bị cấm** với **security audit side effect được yêu cầu**. Test nên assert đúng loại audit, actor, resource, reason code đã sanitize và không lộ token trong event.

## 24. Test accounts và credentials khi có nhiều thành phần chạy song song

Với JUnit parallel execution, nhiều classes có thể cùng truy cập:

| Shared state | Triệu chứng | Biện pháp |
| --- | --- | --- |
| IdP user `test-customer` | Test A đổi password, B đăng nhập fail | User per-class/test hoặc serialize destructive cases |
| OAuth client registration/token cache | Scope/token từ case trước tái sử dụng | Client identity/cache scope riêng |
| JWKS test server | Key rotate trong test A làm token B fail | Issuer per-class hoặc stable keys theo suite |
| Rate-limit/lockout bucket | Negative login test chặn happy path | Principal/IP bucket/test tenant riêng |
| PostgreSQL data | Owner/tenant FK trùng, cleanup xóa của nhau | UUID keys và cleanup theo owner |
| Redis session/revocation cache | Logout A thu hồi session B | Unique session/token keys và Redis namespace |
| Kafka topic/group | Event tenant A bị consumer B đọc | Test topics/groups và event IDs đúng scope |
| WireMock request journal | Header token từ A ảnh hưởng assert B | Per-test stub hoặc reset có kiểm soát |
| Spring cached context | Decoder/JWKS URL cũ từ container dừng | Container lifetime phù hợp context cache |

### 24.1. Tách principal ID và business owner ID

```java
record IdentityFixture(
    String runId,
    String tenantId,
    String principalId,
    String operationId
) {
    static IdentityFixture customer(String tenant) {
        String runId = UUID.randomUUID().toString();
        return new IdentityFixture(
            runId,
            tenant,
            "it-customer-" + runId,
            "it-operation-" + runId
        );
    }
}
```

Fixture này giúp test có IDs riêng, nhưng **không tự provision IdP account** hoặc cấp quyền. Test setup phải tạo account/token và resource tương ứng theo contract; với test JWT issuer giả lập, principal có thể chỉ tồn tại trong token claims nếu ứng dụng không yêu cầu user row trong DB.

### 24.2. Provisioning có thể eventual consistent

Một hosted test IdP đôi khi chấp nhận create-user request trước khi user có thể đăng nhập hoặc role mapping có hiệu lực. Dùng bounded polling trên API/readiness của IdP với test principal ID; không `Thread.sleep(3000)` cố định. Nếu account chưa ready sau deadline, report provisioning failure, **không tắt authorization** để “giảm flaky”.

### 24.3. Thu hồi token phải đúng phạm vi

Không chạy một job test revoke toàn bộ tokens của một OAuth client registration đang được các jobs khác dùng. Revocation tests dùng client/account/refresh-token riêng, hoặc suite chạy tuần tự trên test tenant/IdP resource được sở hữu.

### 24.4. Thứ tự teardown

```text
1. Ngừng sinh request/event mới cho operation thuộc test.
2. Chờ các workflow/HTTP retry/consumer jobs quiescent theo deadline.
3. Revoke test tokens / close sessions khi policy yêu cầu.
4. Dọn business fixtures, cache/session keys, outbox/inbox trong phạm vi sở hữu.
5. Delete test account/client trong IdP hoặc dispose container.
6. Đóng JWKS stub, broker, database, fault proxy theo lifecycle.
```

Thứ tự có thể đổi theo dependency contract, nhưng không xóa IdP account trước khi background worker dùng credential đó rồi để lỗi rò sang test khác. Với disposable per-test containers, shutdown sạch và xóa volume/secrets artifacts quan trọng hơn thao tác xóa row một cách thủ công.

## 25. Chứng minh CI không trỏ nhầm production hoặc môi trường ngoài phạm vi

Một integration test có credential đúng nhưng **base URL sai** vẫn có thể tác động lên hệ thống ngoài ý muốn. Guardrails nên hoạt động **trước khi gửi request đầu**:

- Chỉ cho phép test IdP/database/broker/Redis endpoints thuộc danh sách môi trường test được cấp phép.
- Với destructive tests, yêu cầu resource namespace `it-<runId>` và test-only service principal.
- Cấm sử dụng production issuer URL hoặc production database host trong integration job không được ủy quyền.
- Không đặt bypass flag `security.enabled=false` hay `allow-all=true` trong profile test dùng để kiểm tra bảo mật.
- Test container credentials không được gắn vào production trust stores hoặc production service accounts.
- Dùng branch/environment protections cho jobs được phép đọc shared staging secrets.

### 25.1. Guardrail trước startup

```java
@BeforeAll
static void preventUnexpectedExternalTargets() {
    String target = System.getenv("IT_TARGET_ENV");

    if (!"isolated".equals(target)
            && !"approved-staging".equals(target)) {
        throw new IllegalStateException(
            "Integration target environment is not approved"
        );
    }
}
```

Đây là **guardrail minh họa**, không phải giải pháp bảo mật đủ dùng. Một biến môi trường có thể bị đặt sai, và kết nối có thể đã xảy ra **khi Spring context khởi tạo trước `@BeforeAll`**. Để chặn sớm hơn, validate effective properties/endpoint allowlist **trong application test bootstrap**, kiểm soát CI network policies/credentials và dùng disposable resources mặc định. Không chỉ kiểm tra tên môi trường rồi cho phép bất kỳ URL nào.

### 25.2. Kiểm tra effective configuration, không chỉ YAML

Spring Boot có nhiều property sources: environment, command-line, profile, dynamic registration, config import và bean custom. Một property trong `application-integration.yml` không bảo đảm bean HTTP client thực sự dùng nó nếu có override. Tại startup, có thể log **service alias và host đã sanitize** (không log secret, token hoặc JDBC URL chứa password), rồi assert effective configuration thuộc allowlist.

### 25.3. Staging dùng chung là môi trường có dữ liệu thật đối với đồng nghiệp

Một staging user đang được QA/manual testers dùng có thể không phải synthetic disposable fixture. Nếu suite reset password, revoke toàn client secret hoặc xóa cả tenant, nó có thể phá công việc khác. Ưu tiên test tenant và resource IDs riêng; destructive flows chạy trong IdP/container riêng hoặc được điều phối theo ownership.

## 26. Truy xuất nguyên nhân lỗi credential mà không làm rò thông tin

| Triệu chứng | Nguyên nhân có thể | Kiểm tra an toàn |
| --- | --- | --- |
| HTTP 401 thiếu header | Không gửi Bearer token | Kiểm tra presence header, không in value |
| HTTP 401 JWT signature | Public JWKS sai `kid`/key, token bị sửa | Kiểm tra `kid`, issuer alias, JWKS refresh, không log private key |
| HTTP 401 issuer | `iss` không match trusted issuer | Kiểm tra cấu hình issuer và token claims đã redact |
| HTTP 401 token expiry | `exp`/clock skew | Test clock, remaining lifetime |
| HTTP 403 thiếu scope | Authority mapping sai hoặc scope không được cấp | Xem scope names và route policy |
| HTTP 403/404 cross-tenant | Ownership/tenant check chủ động chặn | Query resource owner và tenant claims đã verify |
| OAuth token endpoint `invalid_client` | Client secret/cert không khớp, registration sai | Client ID alias, auth method, rotation state |
| TLS handshake fail | Truststore/CA/SAN/EKU/expiry sai | Cert subject/SAN/fingerprint public data, không dump private key |
| PostgreSQL auth failed | User/password/host/schema/pg_hba config | App DB role, host đã sanitize, credential source |
| Kafka SASL auth failed | Username/secret/mechanism sai | Security protocol, mechanism, principal alias |
| Kafka ACL denied | Topic/group/transactional ID không được cấp | Resource và operation, không mở wildcard toàn broker |
| Redis `WRONGPASS`/`NOAUTH` | ACL user/password chưa đúng | Principal + secret source, không log password |
| Redis `NOPERM` | ACL command/key pattern thiếu | Exact namespace + command category |
| Test khác login fail ngẫu nhiên | Shared account bị lock/revoke | Test run ID, auth audit, account lifecycle |
| User disable nhưng JWT vẫn có tác dụng | Offline JWT chưa hết hạn, thiếu revocation policy | Xác minh contract, không giả định disable=instant revoke |

### 26.1. Chẩn đoán theo lớp

```mermaid
flowchart TD
    A["Security integration test FAIL"] --> B{"Đã kết nối tới test endpoint đúng?"}
    B -->|Không| NET["Host/port, Docker alias, DNS, TLS, network policy"]
    B -->|Có| C{"Credential được truyền đúng phương thức?"}
    C -->|Không| AUTH["Bearer header, mTLS client cert, SASL/DB credential source"]
    C -->|Có| D{"Token/identity được xác thực?"}
    D -->|Không| ISS["Signature, issuer, audience, expiry, JWKS, client secret"]
    D -->|Có| E{"Có quyền trên resource?"}
    E -->|Không| RBAC["Scope/role, tenant ownership, ACL, resource policy"]
    E -->|Có| F{"Business state / side effect đúng?"}
    F -->|Không| DATA["PostgreSQL commit, outbox, Kafka/Redis/Inventory"]
    F -->|Có| PASS["PASS theo boundary được kiểm chứng"]
```

### 26.2. Phân biệt lỗi cấu hình và lỗi security policy

Nếu JWKS URL trỏ sai port và decoder không lấy được keys, đó có thể là lỗi **test topology**, không phải token sai signature. Nếu Redis ACL từ chối `SCAN` nhưng `GET` hoạt động, có thể cache manager cleanup dùng command ngoài quyền; không nhất thiết app không đọc được cache. Nếu PostgreSQL migration chạy bằng app user rồi báo permission denied, đó có thể là thiết kế phân quyền đúng đang từ chối DDL.

### 26.3. Tuyệt đối không giải quyết bằng cách mở tất cả quyền

Những phản ứng dễ làm test xanh nhưng mất bằng chứng:

- Chuyển security filter chain thành `permitAll`.
- Tắt JWT issuer/audience/signature validation.
- Bật `trustAll` TLS/disable hostname verification.
- Grant PostgreSQL superuser hoặc Kafka wildcard ACL cho app test.
- Đưa tất cả Redis users về `allkeys allcommands`.
- Tắt rate limit/account lockout khi bài test đang kiểm tra chúng.

Nếu bài test có scope **không kiểm tra security** và phải mock một dependency, mô tả đó là test slice/contract với fake security boundary; không tuyên bố nó chứng minh production-like authentication.

## 27. API key, HMAC webhook và các bí mật không phải JWT

Không phải tất cả service authentication đều dùng OAuth2. Một external dependency có thể yêu cầu API key, một webhook gửi payload kèm HMAC signature hoặc một nội bộ API dùng mTLS. Những credentials này có vòng đời và cách kiểm tra riêng.

### 27.1. API key: xác thực identifier và quyền đi kèm

Một API key có thể dùng `X-API-Key` header, `Authorization` header theo scheme riêng hoặc signature-based authentication. Trong test, phải theo contract của service và:

- Tạo key **chỉ có hiệu lực trên test provider**, với quyền tối thiểu.
- Gửi qua header được định nghĩa, không đưa vào URL nếu tránh được.
- Test key hợp lệ, key sai, key đã revoke, key thiếu scope/resource permission và key của tenant khác.
- Không giả định một API key đã authenticate đồng nghĩa có quyền truy cập mọi resource.
- Khi provider rate-limit per-key, dùng keys/quotas riêng hoặc serialize destructive cases.

Một WireMock matcher như:

```java
inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .withHeader("X-API-Key", equalTo(testApiKey))
        .willReturn(aResponse().withStatus(201))
);
```

chứng minh client **gửi đúng header tới stub**, chứ chưa chứng minh provider implementation bảo vệ key và scope. `testApiKey` cần được sinh/provision trong test setup, không hardcode một key của môi trường ngoài.

### 27.2. HMAC webhook signature

Một webhook provider có thể ký nội dung request theo HMAC:

\[
\text{signature} = \operatorname{HMAC}_{K}(\text{timestamp} \,\Vert\, \text{rawBody})
\]

Đây là **công thức mô hình**, không phải chuẩn chung. Cách nối timestamp, encoding, hash algorithm, header name và replay window thuộc hợp đồng cụ thể. Test nên dùng **secret tổng hợp** và kiểm tra:

1. Signature đúng và timestamp còn hiệu lực → accepted.
2. Thay **một byte raw body** sau khi ký → bị từ chối.
3. Signature sai hoặc không có header → bị từ chối.
4. Timestamp quá cũ → bị từ chối nếu replay protection được thiết kế.
5. Cùng event ID gửi lại trong replay window → không tạo duplicate business effect.
6. Secret được rotate có overlap theo policy mà không vô tình chấp nhận secret production.

Đừng serialize JSON lại theo một format khác rồi ký trong test nếu sản phẩm thực ký **raw request body bytes**. Canonicalization/whitespace có thể làm signature khác dù JSON semantic tương đương. Raw bytes của webhook được coi là input không tin cậy cho đến khi signature/constraints được verify đúng.

### 27.3. Vòng đời secret trong provider mock

Nếu test tạo WireMock stub yêu cầu API key, matcher/request journal có thể lưu key literal trong memory; nếu dump mappings hoặc publish test artifacts, secret có thể bị ghi ra ngoài. Với test-only synthetic key, rủi ro thấp hơn nhưng vẫn nên redact để tránh biến việc log secret thành thói quen. Với hosted staging provider secret, không dump entire WireMock mappings/journal khi chưa sanitize.

### 27.4. Secret rotation cần kiểm tra cả old và new clients

Khi provider rotate API key:

- Key mới được provision và phân phối trước khi key cũ bị revoke nếu contract có overlap.
- Client mới gửi key mới và được accepted.
- Client cũ gửi key cũ trong overlap, behavior đúng policy.
- Sau cutover, key cũ bị từ chối.
- Audit không ghi raw key.

Không tự revoke shared integration key giữa parallel CI jobs; nếu test rotation, dùng một **client/key riêng** hoặc môi trường disposable.

## 28. Quan sát bảo mật và log một cách có trách nhiệm

Security integration tests cần đủ thông tin để chẩn đoán, nhưng chính quá trình debug có thể làm lộ credential. Một **diagnostic record** nên tập trung vào các thuộc tính không bí mật:

```text
testRunId           = it-2026-001
identityAlias       = customer-A
tenantAlias         = tenant-A
credentialKind      = jwt
issuerAlias         = test-issuer
tokenKid            = it-key-2
tokenExpired        = false
requiredPermission  = order:write
httpOutcome         = 403
policyDecision      = cross_tenant_resource_denied
externalId          = it-order-42
businessRowsCreated = 0
```

Đây là log minh họa; không log access token, client secret, private key, unredacted webhook HMAC secret, Redis password hoặc Authorization header. `kid` thường là metadata công khai trong JWT header, nhưng nếu tổ chức có chính sách không log một số identifiers thì vẫn phải tôn trọng.

### 28.1. Traces và HTTP request journals

Mặc dù OpenTelemetry/tracing và WireMock request journal giúp chẩn đoán, chúng có thể thu thập `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, webhook signature headers hoặc `client_secret` trong form body. Cần allowlist thông tin được thu thập, redact/mask ở layer instrumentation, kiểm tra reports khi fail và thiết lập retention/access policy phù hợp.

### 28.2. Audit security decision khác business outcome

Một request 403 có thể ghi `ACCESS_DENIED` audit event với actor/resource/reason và vẫn không tạo order. Một request 201 có thể ghi `ACCESS_GRANTED` nhưng transaction business fail sau đó. Nếu test cần kiểm tra audit fidelity, so sánh:

| Dấu vết | Điều nó chứng minh |
| --- | --- |
| Authentication succeeded | Token/credential được xác minh theo rule đang chạy |
| Authorization denied | Policy quyết định không cho operation |
| Business database committed | State đã được persist theo transaction |
| Audit event persisted | Security/business audit trail được ghi |
| HTTP response returned | Caller nhận status/body, không luôn là durable state |

Đừng lấy “audit event tồn tại” làm bằng chứng Order đã thành công; cũng đừng xóa toàn bộ security audit chỉ để cleanup suite nếu môi trường dùng chung có retention bắt buộc.

### 28.3. Kiểm thử redaction thay vì chỉ viết quy định

Có thể gắn test appender/log capture đã được giới hạn để inject **một synthetic sentinel secret** rồi assert logs/reports không chứa giá trị đó. Chỉ làm với test-only secret và không xuất secret sentinel ra CI khi test fail. Với những systems có HTTP wire logging, cần kiểm tra chính tầng logger/proxy đó, không chỉ application logback layout.

**Giới hạn:** không tìm thấy sentinel trong một log sample không chứng minh mọi future logs đều an toàn; bổ sung secret scanning, code review và instrumentation allowlists.

## 29. Ma trận tình huống kiểm thử tài khoản, khóa và secrets

Một suite có thể chia thành **identity setup, authentication, authorization, credential lifecycle và dependency ACL**:

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `AUTH01` | Không có credentials | GET/POST endpoint bảo vệ | 401; không có business write |
| `AUTH02` | JWT ký bằng test issuer trusted | Gọi endpoint đúng audience | Authentication pass, áp authorization tiếp |
| `AUTH03` | JWT bị sửa signature | Gọi HTTP endpoint | 401; không có effect |
| `AUTH04` | JWT ký bằng untrusted key | Gọi HTTP endpoint | 401 |
| `AUTH05` | JWT sai issuer | Gọi HTTP endpoint | 401 |
| `AUTH06` | JWT sai audience | Gọi HTTP endpoint | 401 nếu audience validation là requirement |
| `AUTH07` | JWT expired | Gọi HTTP endpoint | 401 với clock skew theo config |
| `AUTH08` | JWT `nbf` tương lai | Gọi HTTP endpoint | Bị từ chối khi validator áp dụng |
| `AUTH09` | Token có `order:read` | POST /orders | 403, không tạo order/outbox |
| `AUTH10` | Customer A token | GET order A | 200, đúng tenant/owner |
| `AUTH11` | Customer B cùng role | GET order A | 403/404 theo resource policy |
| `AUTH12` | Customer B có `order:write` | POST vào tenant A | Forbidden, không tạo side effect |
| `AUTH13` | Support agent scope hạn chế | Gọi admin endpoint | Bị từ chối |
| `AUTH14` | Test IdP thật | Lấy client_credentials token | Token đúng audience/scope |
| `AUTH15` | Service token dành cho Inventory | Gọi Order API | Sai audience bị từ chối |
| `AUTH16` | Client secret sai | Gọi token endpoint | `invalid_client` hoặc error theo contract |
| `AUTH17` | Opaque token inactive | Introspection tại Resource Server | Request bị từ chối |
| `KEY01` | JWKS K1 hợp lệ | Verify JWT K1 | Thành công |
| `KEY02` | JWKS K1+K2 | Verify JWT K2 sau refresh | Thành công theo cache policy |
| `KEY03` | K1 retired | Verify token cũ theo retirement policy | Hành vi đúng TTL/cache/revocation |
| `KEY04` | Test mTLS CA/certs đúng | Handshake HTTP/gRPC | Thành công |
| `KEY05` | Client cert sai CA | Handshake mTLS | Bị từ chối |
| `KEY06` | Server SAN sai hostname | Client HTTPS request | Bị từ chối, không disable verification |
| `KEY07` | Cert hợp lệ nhưng scope thiếu | HTTP request | 403 ở application layer |
| `ACC01` | Ephemeral user | Create, use, revoke/delete | Lifecycle hoàn tất, không ảnh hưởng user khác |
| `ACC02` | User đã disable | Reuse credential | Theo JWT/introspection/session revocation contract |
| `ACC03` | Shared lockout bucket | Nhiều invalid attempts | Lockout đúng, test khác không bị ảnh hưởng |
| `ACC04` | Refresh token chain riêng | Rotate/revoke refresh token | Reuse detection/expiry theo policy |
| `DATA01` | PostgreSQL app principal | Business INSERT/SELECT | Allowed |
| `DATA02` | PostgreSQL app principal | DDL/unauthorized schema | Permission denied |
| `DATA03` | Migration principal | Apply schema migration | Allowed trong test DB |
| `MSG01` | Kafka producer scoped | Publish test topic | Ack success |
| `MSG02` | Kafka principal thiếu ACL | Publish/read sai topic/group | Authorization failure |
| `MSG03` | Kafka SASL password sai | Connect broker | Authentication failure |
| `CACHE01` | Redis ACL user đúng | GET/SET own namespace | Allowed |
| `CACHE02` | Redis ACL user hạn chế | DEL/SCAN outside scope | NOPERM theo config |
| `CACHE03` | Redis credentials sai | Connect command | Auth failure |
| `EXT01` | API key test đúng | Gọi provider stub/implementation | Accepted theo scope |
| `EXT02` | API key đã revoke | Gọi provider | Rejected |
| `EXT03` | HMAC webhook đúng | Verify signature/raw body | Accepted |
| `EXT04` | HMAC body bị sửa | Verify signature | Rejected, không tạo business write |
| `CI01` | Parallel test principals | Rotate/revoke một user | Không làm fail user khác |
| `CI02` | Test issuer + Redis + PostgreSQL | Logout/revoke và gọi lại | State nhất quán theo policy |
| `CI03` | CI job không đáng tin | Attempt lấy protected secret | Không được cấp quyền |
| `CI04` | Container restart/context reuse | Security client re-init | Không trỏ issuer/container đã dừng |
| `CI05` | Synthetic sentinel credential | Chạy test + thu logs | Không lộ secret trong artifacts được kiểm tra |

### 29.1. Không biến mọi dòng thành full-flow test

Một số scenarios là **unit/security policy tests** (scope mapping, expiry logic), một số cần **HTTP socket thật** (Bearer header/JWKS validation), một số cần **test IdP thật** (client_credentials/revocation), một số cần **PostgreSQL/Kafka/Redis Testcontainers** (ACL/committed state). Chọn hạ tầng **đủ để chứng minh** mục tiêu, không khởi động toàn stack cho mọi trường hợp.

### 29.2. Trọng tâm trong CI là bằng chứng âm tính

Các ca tích cực giúp biết credential được cấu hình đúng. Các ca âm tính mới chứng minh boundary ngăn quyền sai: invalid signature, wrong audience, thiếu scope, cross-tenant, ACL denied, cert không trust và key bị revoke. Nếu suite chỉ có “admin token gọi mọi endpoint được 200”, nó không có bằng chứng đủ về authorization.

## 30. Bài thực hành: xây bộ test credential an toàn từ đầu

### Bài A — Resource Server JWT với khóa test-only

**Mục tiêu:** xác minh Spring Security thực sự kiểm tra token qua HTTP, không chỉ mocked principal.

1. Khởi động một test issuer/JWKS server với port động. Tạo một RSA key pair chỉ dành cho test suite, công bố duy nhất public JWK.
2. Cấu hình resource server tin issuer và JWKS endpoint trong test context, **giữ SecurityFilterChain thật**.
3. Tạo token A có `iss`, `aud=order-api`, `exp`, `sub=customer-A`, scope `order:write` và `tenant_id=tenant-A`.
4. Gửi HTTP thật qua `TestRestTemplate` hoặc `WebTestClient.bindToServer()`; assert status phù hợp và `tenant-A` trong committed PostgreSQL row.
5. Dùng token ký bằng key khác, issuer sai, audience sai, hết hạn và thiếu scope; assert tương ứng `401`/`403`.
6. Kiểm tra không có order/outbox business writes cho các requests bị từ chối.

**Bằng chứng mong đợi:** filter chain, JWT signature/claims validators và authorization policy thật đã được chạy qua socket; không chứng minh hosted production IdP issuance.

### Bài B — Hai tenants, cùng role, khác quyền sở hữu

**Mục tiêu:** phát hiện lỗi BOLA/IDOR vượt qua kiểm tra role đơn giản.

- Seed PostgreSQL: `order-A` thuộc `tenant-A/customer-A`, `order-B` thuộc `tenant-B/customer-B`.
- Cấp hai tokens cùng `SCOPE_order:read`, nhưng khác `sub` và `tenant_id`.
- Gọi `GET /orders/order-A` bằng token A và token B.
- Assert A được đọc, B bị từ chối theo 403/404 policy.
- Kiểm tra B không nhìn thấy fields nhạy cảm hoặc cached response của A.
- Thêm một `PATCH`/mutation trái quyền và assert không có committed update, event hoặc Inventory side effect.

**Bằng chứng mong đợi:** query/resource ownership đã bảo vệ dữ liệu dù hai principals có cùng role. Nếu chỉ dùng một tenant và một user, test không chứng minh được điều này.

### Bài C — Client credentials của Order gọi Inventory

**Mục tiêu:** chứng minh machine principal sử dụng đúng quyền và không mượn user token.

1. Provision test OAuth2 client `order-service-it` trên test IdP/sandbox được phép, scope `inventory.reserve`.
2. Cấp client authentication bằng một test-only client secret hoặc cơ chế workload identity/mTLS theo kiến trúc.
3. Cho Order adapter lấy access token với `aud=inventory-api`.
4. Inventory stub/resource server kiểm tra Bearer token và scope trước khi chấp nhận `POST /reservations`.
5. Dùng client có scope `inventory.read` hoặc audience khác để xác minh bị từ chối.
6. Gây token expiry rồi kiểm tra refresh/reacquire đúng policy và **idempotency key của reservation giữ nguyên**.

**Bằng chứng mong đợi:** outbound OAuth client behavior và service-to-service authorization; stub không tự chứng minh production provider dedupe hoặc production TLS.

### Bài D — mTLS, hostname verification và quyền ứng dụng

**Mục tiêu:** phân biệt TLS authentication với authorization ở tầng HTTP.

- Sinh test-only CA, server cert có SAN phù hợp endpoint và client cert được CA trust.
- Gọi HTTPS/gRPC bằng certificate đúng, assert handshake pass.
- Dùng server cert sai hostname, client cert sai CA hoặc không có client cert, assert handshake bị từ chối.
- Với cert đúng nhưng Bearer scope thiếu, assert application-layer 403.
- Xoay client/server cert trong test fixture, bảo đảm không vô tình dùng truststore/cert của production.

**Bằng chứng mong đợi:** TLS/mTLS validation thật ở test socket; không dùng `trustAll` để che lỗi cấu hình.

### Bài E — Quyền hạn hạ tầng trong Testcontainers

**Mục tiêu:** chứng minh credentials không cần quyền admin rộng.

**PostgreSQL:**

1. Provision migration role có DDL permission trong schema test.
2. Provision app role có DML/sequence permissions cần thiết.
3. Chạy migration bằng migration role và business tests bằng app role.
4. Assert app role không thể `DROP TABLE` hoặc đọc schema private ngoài scope.

**Kafka:**

1. Bật test broker SASL/ACL, tạo producer/consumer principals theo topic/group riêng.
2. Assert producer gửi được record và consumer được phân quyền đọc.
3. Assert principal thiếu ACL bị từ chối mà không mở wildcard.

**Redis:**

1. Tạo ACL user cho namespace `it:<runId>:order:*`.
2. Assert `GET/SET` own keys thành công, thao tác ngoài key pattern bị từ chối.
3. Test cleanup theo exact keys, không dùng `FLUSHDB` trên shared instance.

**Bằng chứng mong đợi:** app identity có quyền tối thiểu thực trên dependencies; Testcontainers với authentication tắt không thể thay thế bài này.

### Bài F — Key rotation, expiry và revocation

**Mục tiêu:** kiểm tra tài khoản và khóa có vòng đời xác định.

1. Phát token ký bằng K1, xác minh accepted.
2. Công bố JWKS K1+K2, đổi signing sang K2 rồi kiểm tra token K2 sau JWKS refresh.
3. Định nghĩa overlap window; assert token K1 còn đúng hiệu lực hoặc bị reject theo retirement contract.
4. Dùng token `exp` trong quá khứ xa hơn allowed clock skew để test expiry.
5. Với opaque/session token, revoke/logout rồi gọi lại chính credential; assert invalidation theo policy.
6. Phân biệt **disable user** với **JWT self-contained đã phát** còn hiệu lực; nếu business cần immediate revoke, thêm check/denylist/introspection.

### Bài G — Account lifecycle và parallel isolation

**Mục tiêu:** test A không làm bẩn identity state của test B.

- Tạo `customer-A-<runA>` và `customer-B-<runB>` với usernames và resource IDs riêng.
- Test A sai password nhiều lần dẫn tới lockout; B vẫn đăng nhập được.
- Test A revoke token; token của B vẫn hợp lệ.
- Test A xóa account được sở hữu, không thay đổi account hoặc resource thuộc B.
- Chạy hai cases song song trên IdP test container; nếu IdP có mutable global configuration không thể cô lập, chuyển một số destructive cases sang serial suite.
- Kiểm tra sessions/Redis tokens, audit trails và cleanup sau background jobs quiescent.

### Bài H — Detect secret leakage bằng synthetic sentinel

**Mục tiêu:** kiểm chứng rằng diagnostics không ghi credential.

1. Tạo synthetic token/secret có giá trị duy nhất và chỉ dùng trong isolated test.
2. Gửi request qua client bật logging theo cấu hình gần production.
3. Thu log/test report mà suite được phép kiểm tra, có sampling/retention phù hợp.
4. Assert log không chứa raw secret, `Authorization`, `Cookie` hoặc `client_secret` theo policy.
5. Bổ sung test case thất bại HTTP 401/TLS/Kafka SASL để kiểm tra các error path hay vô tình dump credentials.
6. Kiểm tra artifacts không chứa file keystore/private key hoặc `application.yml` với secret thực.

Không in sentinel secret trong failure messages khi assertion fail. Đây chỉ là một trong nhiều lớp kiểm soát; vẫn phải dùng secret scanning và review logs/instrumentation.

### Câu hỏi tự kiểm tra

1. Vì sao `@WithMockUser` không chứng minh JWT signature verification qua HTTP cổng thật?
2. JWT `client_id`, `client_secret`, `kid`, public JWK và private signing key khác nhau thế nào?
3. Vì sao issuer test-only không nên được production Resource Server trust?
4. Token hợp lệ nhưng thiếu scope thường trả 401 hay 403? Khi nào contract có thể chọn 404?
5. Vì sao cần test hai customers cùng role nhưng thuộc hai tenants khác nhau?
6. Nếu Order API trả 403, điều gì còn phải quan sát trong PostgreSQL/outbox?
7. Một JWKS endpoint giả có chứng minh authorization code + PKCE token issuance không?
8. Khi client credentials token hết hạn, có được tạo idempotency key mới cho cùng reservation retry không?
9. Vì sao mTLS handshake thành công chưa chứng minh user có quyền gọi mọi endpoint?
10. PostgreSQL migration role và app role nên có permission sets khác nhau thế nào?
11. Kafka authentication failure khác Kafka authorization failure ở dấu hiệu nào?
12. Redis prefix có thay thế ACL key pattern và user permissions không?
13. User bị disable có tự làm mọi self-contained JWT đã phát vô hiệu ngay không?
14. Vì sao revoke shared test account có thể khiến CI parallel flaky?
15. Vì sao environment variable được mask vẫn không phải bảo đảm tuyệt đối rằng secret không rò?
16. Làm thế nào để phân biệt test IdP/JWKS port sai với JWT signature không hợp lệ?
17. JWT access token và OIDC ID token có cùng mục đích không?
18. Vì sao không dùng shared staging admin user cho các bài test reset password/lockout?
19. Key rotation K1→K2 thường cần khoảng overlap nào và test phải quan sát gì?
20. Nếu token scope đúng nhưng API đọc cache của tenant khác, đây là lỗi authentication hay authorization/data isolation?

## 31. Checklist trước khi merge hoặc chạy CI security integration tests

### Danh tính và quyền

- [ ] Mỗi account/service principal test có owner, namespace và lifecycle rõ.
- [ ] Dùng principal/user/tenant ID tổng hợp, không dùng tài khoản cá nhân hoặc dữ liệu production.
- [ ] Có positive **và negative** tests: anonymous, invalid credential, missing scope, cross-tenant/ownership.
- [ ] Admin/superuser credentials không được dùng thay cho identities theo role thật.
- [ ] Scope/role/permission mapping được kiểm tra ở đúng Spring Security boundary.
- [ ] HTTP `401`/`403`/`404` đúng contract; access denied không tạo business side effects trái quyền.
- [ ] Test `@WithMockUser` không bị mô tả là JWT/network integration test.

### OAuth2, OIDC và JWT

- [ ] JWT keys là test-only, production không trust test issuer.
- [ ] Private signing key không được public qua JWKS hoặc ghi vào artifacts.
- [ ] JWT signature, `iss`, `aud`, `exp`, `nbf` validators đúng scope và tested.
- [ ] Role/scope mapping không dựa vào unverified claim.
- [ ] Access token và ID token không bị dùng hoán đổi bừa bãi.
- [ ] Opaque token/introspection test dùng đúng model nếu sản phẩm không dùng self-contained JWT.
- [ ] IdP discovery/token issuance được test bằng test IdP thật khi thuộc yêu cầu; JWKS stub không bị gọi là full IdP.
- [ ] Client credentials token dùng đúng audience/resource và scope tối thiểu.
- [ ] Token expiration/refresh/revocation có cases riêng, không phụ thuộc sleep dài.
- [ ] Planned key rotation và emergency revocation được phân biệt; JWKS cache/overlap đã được xét.
- [ ] JWT/session token cache không rò state giữa tests chạy song song.

### TLS và hạ tầng

- [ ] mTLS dùng test CA, SAN/EKU/expiry phù hợp endpoint thật.
- [ ] TLS hostname verification và CA trust không bị tắt để làm test pass.
- [ ] PostgreSQL app user không dùng superuser khi test least-privilege.
- [ ] Migration identity có permission DDL riêng khi kiến trúc yêu cầu.
- [ ] Kafka SASL/ACL được bật trong bài test tuyên bố kiểm tra broker authorization.
- [ ] Kafka producer và consumer có quyền đúng topic/group/transactional IDs cần thiết.
- [ ] Redis ACL user/key patterns/commands được test bằng positive/negative operations.
- [ ] Testcontainers dùng dynamic endpoints/credentials; Spring context cache không giữ client đến container đã dừng.

### Secrets và CI

- [ ] Không có production secrets, private keys, real passwords hoặc reusable bearer tokens trong source/tests.
- [ ] CI credentials lấy từ credential store/secret manager hoặc workload identity được ủy quyền.
- [ ] Jobs cho PR không tin cậy không được cấp shared staging/production secrets mặc định.
- [ ] Environment/endpoint allowlist và network restrictions chặn gọi nhầm môi trường không được phép.
- [ ] Không đưa credentials vào URL, CLI args/logs/report/artifacts hoặc metrics labels.
- [ ] Authorization/Cookie/API-key/webhook signature headers và form client secrets được redact.
- [ ] Secret masking được bổ sung bằng secret scanning, logging allowlist và artifact access control.
- [ ] Có quy trình rotate/revoke khi secret bị lộ thay vì chỉ xóa dòng code.
- [ ] Secret chỉ tồn tại trong lifetime cần thiết; cleanup/dispose đúng scope.

### Test isolation và kết quả nghiệp vụ

- [ ] User/client/token/operation IDs riêng theo test run hoặc ownership đã ghi nhận.
- [ ] Destructive account lockout/revoke/rotation tests không dùng shared principal đang được test khác sử dụng.
- [ ] HTTP security integration gửi token thật trên socket, không giả định JUnit SecurityContext tự lan sang server thread.
- [ ] Unauthorized requests không tạo committed orders/outbox/Inventory effects.
- [ ] Redis sessions/revocation keys, Kafka messages và PostgreSQL fixtures được cleanup theo owner.
- [ ] Quiescent/background worker checkpoint được chờ trước teardown khi cần.
- [ ] CI logs ghi **loại credential, issuer alias, permission, status và business outcome**, không lưu raw secret.
- [ ] Những kết luận như “authentication pass”, “authorization pass” và “business commit” được phân biệt rõ.
- [ ] Test failures có diagnostic đủ để phân biệt authn, authz, credential lifecycle, network và database consistency.

## 32. Tổng kết

**Quản lý tài khoản, khóa và thông tin bí mật phục vụ test** là điều kiện để kiểm thử tích hợp bảo mật vừa **có giá trị kỹ thuật** vừa **không gây nguy cơ cho môi trường thực**. Một credential test có thể là JWT access token, OAuth2 client secret, API key, HMAC webhook secret, mTLS private key, PostgreSQL password, Kafka SASL principal hoặc Redis ACL user; mỗi loại có trust boundary, scope, hạn dùng, nguồn cấp và cách revoke khác nhau. Đưa tất cả về một “admin test account” sẽ che lỗi phân quyền và tạo trạng thái dùng chung khó kiểm soát.

Với **Spring Security**, hãy dùng mocked Authentication ở những bài unit/slice thích hợp, nhưng giữ resource server validators và **gửi Bearer token thật qua HTTP** khi cần chứng minh signature, issuer, audience, expiry, scope và ownership. Dùng test-only JWKS/IdP hoặc Keycloak container theo phạm vi; kiểm tra mTLS bằng trust chain/hostname thật và ACL của PostgreSQL/Kafka/Redis bằng dependency đã bật security. Với account lifecycle, kiểm tra cả **token rotation, revocation, expiry, lockout, session cleanup và negative authorization paths**, đặc biệt là khả năng truy cập chéo tenant.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, một bộ test tốt còn phải quan sát **committed PostgreSQL state, messaging/outbox, external HTTP effects và cache/session state** sau khi request bị từ chối hoặc được chấp nhận. Kết hợp **JUnit 5, Spring TestContext, Testcontainers, fixture IDs riêng, secret injection an toàn, logs được redact và cleanup có quyền sở hữu** để CI ổn định. Bằng chứng cần trả lời rõ: **ai đã được xác thực, họ có quyền với resource nào, credential còn hiệu lực không, những side effects nào thực sự xảy ra, và tài khoản/khóa/secret của test có được kiểm soát mà không ảnh hưởng người dùng hay môi trường khác hay không?**
