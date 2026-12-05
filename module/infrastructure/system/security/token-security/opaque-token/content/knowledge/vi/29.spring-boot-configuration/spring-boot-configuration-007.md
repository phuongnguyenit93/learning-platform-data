# Cấu hình theo profile trong Spring Boot cho OAuth 2.0 opaque access token

> **Chương:** Spring Boot configuration  
> **Bài học:** Cấu hình theo profile  
> **Phạm vi:** Spring Boot + Spring Security Resource Server dùng OAuth 2.0 opaque access token. Resource Server (RS) xác minh token qua Authorization Server (AS) bằng RFC 7662 introspection, kiểm scope, audience, lifetime, revocation và ranh giới tenant.  
> **Mục tiêu:** Thiết kế cấu hình `local`/`dev`/`test`/`staging`/`prod` nhất quán, hiểu thứ tự ưu tiên PropertySource, dùng `application-{profile}.yml`, `spring.config.activate.on-profile`, `@Profile` và cấu hình bên ngoài, bảo vệ introspection credentials, giữ authentication fail-closed và kiểm thử không có đường hạ cấp giữa môi trường.

## 1. Cấu hình theo profile là gì?

**Spring Profile** là tên của một tập điều kiện cấu hình Spring: khi profile đang active, Spring Boot có thể nạp tài liệu cấu hình tương ứng và Spring Framework có thể khởi tạo những bean có điều kiện `@Profile` phù hợp.

Ví dụ cùng một artifact Java được triển khai ở các môi trường:

```text
local   -> AS /introspect chạy trên máy developer
dev     -> AS development, dùng test account
test    -> AS mock/fixture hoặc test container, token giả
staging -> AS staging, identity/credential riêng
prod    -> AS production, mTLS/TLS, secret manager, monitoring thật
```

Mục tiêu không phải tạo năm codebase. Một **mã ứng dụng và một bộ kiểm soát bảo mật thống nhất** được dùng ở nhiều môi trường, còn những giá trị có khác biệt hợp lệ được cung cấp theo profile.

Ví dụ ba thuộc tính chuẩn của Spring Boot:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Các giá trị trong bài là **minh họa**. Không tạo hoặc lưu secret production thật vào tài liệu cấu hình được commit.

## 2. Vì sao profile quan trọng với opaque access token?

Opaque access token khác một JWT được RS tự xác minh bằng public key: đối với introspection, RS thường cần **gọi một endpoint AS bằng credential riêng**, rồi nhận metadata động.

Các profile có thể khác nhau ở:

| Khía cạnh | Có thể khác theo môi trường | Tuyệt đối không được suy ra |
| --- | --- | --- |
| Introspection URI | Host/port/issuer đúng môi trường | “AS không truy cập được thì chấp nhận token” |
| RS client credential | ID/secret/cert riêng mỗi môi trường | Dùng chung production secret ở local |
| Timeout/retry/circuit breaker | Chính sách hiệu năng theo SLO | Tự bỏ xác minh token khi có timeout |
| Cache TTL | Giới hạn phù hợp revocation SLA | `active:true` được cache vô hạn |
| Audience và scope namespace | Tên resource/issuer theo môi trường | Tắt kiểm audience ở dev/staging |
| Logging/metrics | Độ chi tiết vận hành khác nhau | Log raw bearer token hoặc client secret |
| TLS/trust anchors | CA nội bộ ở test, PKI chuẩn ở production | `trust-all-certificates` ở production |
| Test introspector | Chỉ trong môi trường test được cô lập | Mock `active:true` lọt vào deployment |

**Profile điều khiển cấu hình, không phải là một cơ chế authorization.** Một cấu hình `dev` có thể dùng AS giả cho dữ liệu giả, nhưng không được cấu hình chung kiểu `if (dev) return authenticated` trên mọi request không kiểm soát.

Vì access token là bearer secret nếu không ràng buộc người trình, **sai profile** không chỉ gây lỗi kết nối: nó có thể khiến token production bị gửi sang AS giả hoặc khiến ứng dụng dùng cấu hình xác thực quá dễ dãi.

## 3. Sơ đồ kiến trúc: cùng code, khác PropertySource

```mermaid
flowchart TD
    JAR[Một Spring Boot application artifact] --> ENV[Spring Environment]
    BASE[application.yml] --> ENV
    PROFILE[application-{profile}.yml] --> ENV
    EXTERNAL[Env vars / external config / secret provider] --> ENV
    ACT[spring.profiles.active] --> ENV
    ENV --> BIND[Boot property binding]
    BIND --> SEC[SecurityFilterChain - authentication/authorization cố định]
    BIND --> INT[OpaqueTokenIntrospector - endpoint/credential theo môi trường]
    SEC --> REQ[HTTP API request + Bearer token]
    REQ --> INT
    INT --> AS[Authorization Server của môi trường]
    AS -->|active, scope, aud, exp| SEC
    SEC --> AUTHZ[API authorization + owner/tenant ACL]
```

Mô hình an toàn dùng **hai lớp**:

- **Cố định:** bật OAuth Resource Server, bảo vệ endpoints, kiểm Bearer token/introspection và scope/audience/ACL.
- **Biến thiên theo deployment:** địa chỉ AS, credential, trust store, timeout, cache SLO, endpoint metrics, log levels.

Nếu business policy thực sự khác theo môi trường, phải ghi rõ trường hợp khác biệt đó và test, chứ không dùng một profile để mặc nhiên cấp thêm quyền.

## 4. Phân biệt profile, property và secret

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Profile name** | `prod` | Chọn tập cấu hình/beans đang active |
| **Property key** | `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Giá trị Spring Boot dùng để cấu hình AS |
| **Config data** | `application-prod.yml` | Một nguồn giá trị cho property |
| **OS environment variable** | `OAUTH_INTROSPECTION_CLIENT_SECRET` | Nguồn cấu hình triển khai, phù hợp cung cấp secret theo kiểm soát |
| **Secret manager/volume** | Mount file từ Kubernetes Secret/Vault | Cấp credential mà không nhúng vào Git |
| **`@Profile`** | `@Profile("test")` | Điều kiện tạo bean |
| **`@ActiveProfiles`** | `@ActiveProfiles("test")` | Chọn profile khi chạy Spring Test |

Không dùng profile name như một secret: bất kỳ thành phần nào có quyền đọc cấu hình runtime thường có thể biết profile đang hoạt động. Không dùng `spring.profiles.active` thay cho authentication hoặc tenant routing.

### Hai câu hỏi khác nhau

1. **Ứng dụng chạy ở môi trường nào?** — profile, config external và deployment environment.
2. **Request được phép truy cập tài nguyên nào?** — bearer token, introspection, scope, audience, owner/tenant và authorization rules.

Một request ở môi trường `prod` **không tự trở nên đáng tin** chỉ vì ứng dụng đã bật profile prod.

## 5. Cấu trúc cấu hình hợp lý

Một ứng dụng Spring Boot có thể sử dụng:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml

src/test/resources/
  application-test.yml
```

Các tên ở đây là **mô hình đề xuất**, không phải tên file Spring Boot bắt buộc phải có đủ.

Spring Boot tìm `application.yml`/`application.yaml`/`application.properties`, sau đó xét các biến thể `application-{profile}.*` khi profile tương ứng active. File test nên ở `src/test/resources` để **không đóng gói vào artifact production**.

Ưu tiên thiết kế:

- `application.yml` giữ các giá trị chung **an toàn và không bí mật**.
- File profile-specific giữ URI, non-secret tuning và logical resource ID theo môi trường.
- Secret thực nhận từ biến môi trường hoặc secret manager.
- Các profile test/mock không tạo những bean “accept all” trong main artifact.
- `SecurityFilterChain` vẫn enforce bảo mật ở mọi môi trường.
- Production không có default secret hoặc default introspection URL trỏ localhost.

## 6. Cách kích hoạt profile đúng

Các cơ chế thường dùng:

### Environment variable

```bash
export SPRING_PROFILES_ACTIVE=prod
java -jar orders-api.jar
```

### Command-line argument

```bash
java -jar orders-api.jar --spring.profiles.active=staging
```

### Java system property

```bash
java -Dspring.profiles.active=dev -jar orders-api.jar
```

### Trong file cấu hình chung

```yaml
spring:
  profiles:
    active: dev
```

Phương án cuối có thể hợp lệ ở **tài liệu cấu hình không phụ thuộc profile**, nhưng **không khuyến khích commit `active: dev` vào artifact production**. Khi triển khai nên đưa lựa chọn profile vào deployment config/launcher để không phụ thuộc mặc định trong source.

Có thể đặt `spring.profiles.default` để đổi tên default profile khi không có active profile; mặc định là `default`. Tuy nhiên **default profile không phải một cơ chế đảm bảo production an toàn**: cần kiểm ranh giới triển khai và validation.

## 7. Một lỗi cấu hình quan trọng: đặt active profile sai chỗ

Từ Spring Boot 2.4, các thuộc tính:

- `spring.profiles.active`
- `spring.profiles.default`
- `spring.profiles.include`
- `spring.profiles.group`

phải được đặt ở **tài liệu không phụ thuộc profile**; không đặt trong `application-prod.yml` hoặc tài liệu được kích hoạt bằng `spring.config.activate.on-profile`.

Ví dụ **sai**:

```yaml
# application-prod.yml (KHÔNG HỢP LỆ)
spring:
  profiles:
    active: metrics
```

Ví dụ **sai** khác:

```yaml
# application.yml, tài liệu thứ hai kích hoạt theo profile.
spring:
  application:
    name: orders-api
---
spring:
  config:
    activate:
      on-profile: prod
  profiles:
    active: staging
```

Cấu hình hợp lệ là activation do môi trường cung cấp:

```bash
SPRING_PROFILES_ACTIVE=prod java -jar orders-api.jar
```

rồi `application-prod.yml` chỉ chứa property của profile đó, không tự kích hoạt thêm profile trong chính file.

**Hậu quả:** ứng dụng có thể fail startup với lỗi cấu hình thay vì chọn profile ngầm như người viết tưởng. Việc “sửa nhanh” bằng cách bỏ validation hay đổi cấu hình sang default kém an toàn không phải giải pháp.

## 8. Thứ tự ưu tiên cấu hình: cái gì ghi đè cái gì?

Spring Boot áp một thứ tự `PropertySource`. Các ý chính:

1. Giá trị mặc định ứng dụng có độ ưu tiên thấp.
2. Config data (`application.yml` và các file profile-specific`) có thể bị ghi đè bởi sources ưu tiên cao.
3. Trong config data, file profile-specific thường ghi đè file chung ở cùng loại location.
4. File cấu hình **ngoài JAR** có thể ghi đè file đóng trong JAR.
5. OS environment variables, Java system properties và command-line arguments thường có ưu tiên cao hơn config files.
6. Nếu nhiều profiles active, với thuộc tính trùng nhau có thể áp **last-wins** theo thứ tự profile.
7. Test còn có các nguồn ưu tiên cao như `@DynamicPropertySource`, `@TestPropertySource`.

Ví dụ:

```yaml
# application.yml
app:
  token:
    max-cache-ttl-seconds: 15
```

```yaml
# application-prod.yml
app:
  token:
    max-cache-ttl-seconds: 5
```

Nếu deploy chạy:

```bash
java -jar orders-api.jar \
  --spring.profiles.active=prod \
  --app.token.max-cache-ttl-seconds=0
```

`0` từ command line có thể ghi đè `5` trong `application-prod.yml`. Đây có thể là điều mong muốn để tắt caching khi incident, nhưng cũng chứng minh **profile file không là nguồn giá trị tuyệt đối**.

**Tuyệt đối không suy rằng cấu hình prod chắc chắn đang có hiệu lực chỉ vì file `application-prod.yml` tồn tại.** Phải xác minh **effective configuration** và nguồn override tại runtime một cách không lộ secret.

## 9. Mẫu application.yml: security baseline chung

Giữ file chung ở mức tối thiểu, bắt buộc env values cho thông tin không thể default an toàn:

```yaml
spring:
  application:
    name: orders-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-audience: ${ORDERS_EXPECTED_AUDIENCE}
    expected-issuer: ${OAUTH_EXPECTED_ISSUER}
    introspection:
      max-cache-ttl: 0s
      connect-timeout: 2s
      read-timeout: 3s
```

Phân biệt **chuẩn** và **tự định nghĩa**:

- Prefix `spring.security.oauth2.resourceserver.opaquetoken.*` là **Spring Boot properties** có sẵn.
- Prefix `app.security.*` là **application-specific properties**, phải có code `@ConfigurationProperties` và những adapter/validator sử dụng. **Đặt YAML không tự làm Spring Security kiểm `expected-audience`, issuer, timeout hay cache TTL**.

Không dùng cú pháp:

```yaml
client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET:default-secret}
```

ở ứng dụng production. Giá trị mặc định bí mật tạo nguy cơ môi trường thiếu secret mà vẫn khởi động bằng credential yếu.

**Không commit nội dung production secret**; ngay cả ở `application-prod.yml` cũng chỉ nên giữ placeholder, không phải giá trị thật.

## 10. Profile local: cho phép thử nghiệm nhưng không chấp nhận token tùy ý

Ví dụ `application-local.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://127.0.0.1:9090/oauth/introspect
          client-id: orders-rs-local
          client-secret: ${LOCAL_INTROSPECTION_SECRET}

app:
  security:
    expected-audience: http://127.0.0.1:8080/api/orders
    expected-issuer: http://127.0.0.1:9090
    introspection:
      max-cache-ttl: 0s
      connect-timeout: 1s
      read-timeout: 2s

logging:
  level:
    org.springframework.security: INFO
```

**HTTP chỉ được minh họa cho loopback local có phạm vi thực sự cô lập**, không làm template cho staging/prod hoặc dev server chia sẻ trên mạng.

Yêu cầu local:

- Dùng access token giả/local AS, **không gửi token production** tới endpoint local.
- Không dùng production client secret, cert hoặc production user data.
- Có thể dùng fake AS đáp lại `active:true` **chỉ cho token test đã biết**, không cho mọi chuỗi.
- API local vẫn phải kiểm bearer token và scope/audience ở luồng bình thường.
- Không bật `permitAll` cho `/api/**` vì muốn demo nhanh.
- Không vô hiệu TLS verification của HTTP client trong một bean được đóng gói vào production.

**Cần mô tả rõ hạ tầng Docker:** khi ứng dụng chạy trong container, `127.0.0.1` là namespace loopback của container, không phải host developer; cần địa chỉ service phù hợp với môi trường nhưng vẫn giới hạn mạng.

## 11. Profile dev: dùng một AS development riêng

Ví dụ `application-dev.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.com/oauth/introspect
          client-id: orders-rs-dev
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-audience: https://api.dev.example.com/orders
    expected-issuer: https://auth.dev.example.com
    introspection:
      max-cache-ttl: 5s
      connect-timeout: 2s
      read-timeout: 3s
```

Các nguyên tắc dev:

- Issuer, RS registration, client secret, token audience và token state **riêng dev**.
- Có thể có test users, nhưng không dùng PII hoặc access tokens production.
- Cho phép đo luồng revoke và cache TTL với AS thật trong dev.
- API vẫn enforce authentication/authorization; chỉ biến cấu hình endpoint, không biến policy thành `acceptAll`.
- Kết nối tới dev AS qua HTTPS, kiểm hostname/trust chain.
- Không hardcode secret để “dev dễ chạy”: dùng env/secret store của dev.

Nếu dev tích hợp thêm sandbox AS, cần tách issuer/tenant rõ để tránh token confusion.

## 12. Profile test: HTTP mock với hợp đồng RFC 7662

`src/test/resources/application-test.yml` có thể chứa:

```yaml
app:
  security:
    expected-audience: https://api.test.example/orders
    expected-issuer: https://auth.test.example
    introspection:
      max-cache-ttl: 0s
      connect-timeout: 500ms
      read-timeout: 1s
```

Introspection URI của test được đưa vào bằng `@DynamicPropertySource` hoặc test properties khi mock server khởi động trên random port. Ví dụ minh họa:

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class OpaqueOrdersProfileIT {

    @DynamicPropertySource
    static void dynamicProperties(DynamicPropertyRegistry registry) {
        // TEST_INTROSPECTION_URL do test fixture/mock server cấp;
        // source thật phải lấy từ mock server đang chạy trong test.
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> TestIntrospectionFixture.url()
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-credential"
        );
    }
}
```

**Đây là skeleton**; `TestIntrospectionFixture` là abstraction giả định, không phải class có sẵn. Không tự động dùng test-only credential ở production.

Một test đủ mạnh phải xác minh:

- RS gửi `POST` introspection theo RFC 7662 bằng token giả trong body.
- `active:true` chỉ cho token fixture hợp lệ.
- `active:false` từ chối.
- Scope/audience không đủ thì từ chối dù `active:true`.
- Introspection HTTP 401/500/timeout không khiến request được chấp nhận.
- Không rò raw access token/credential vào log.

## 13. Profile staging: giống production ở chỗ nào?

Staging là nơi xác minh cấu hình production-like, không nên là “dev mở rộng quyền”.

```yaml
# application-staging.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.staging.example.com/oauth/introspect
          client-id: orders-rs-staging
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.staging.example.com
    expected-audience: https://api.staging.example.com/orders
    introspection:
      max-cache-ttl: 5s
      connect-timeout: 2s
      read-timeout: 3s
```

Staging nên có:

- HTTPS/TLS/trust store và network policy tương tự production.
- Identity/credential độc lập với production.
- Cơ chế secret rotation và deployment giống production.
- Cùng `SecurityFilterChain`, Bean validation, audience/scope checks, failure handling.
- Test revoke, AS outage, cache stale, tenant routing và wrong-issuer tokens.
- Không có mock introspector `active:true` cho mọi token.
- Logging bảo mật tương đương production; không dùng DEBUG có thể làm lộ bearer token.

Staging **không** nhất thiết sao chép user data production. Dùng dữ liệu tổng hợp hoặc đã được phép sử dụng.

## 14. Profile production: yêu cầu an toàn bắt buộc

```yaml
# application-prod.yml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs-prod
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
    introspection:
      max-cache-ttl: 2s
      connect-timeout: 1s
      read-timeout: 2s

logging:
  level:
    org.springframework.security: WARN
```

Giá trị `2s` là **ví dụ giả định**; cache policy phải dựa revocation SLO và load thực tế. Không có khuyến nghị mặc định “2 giây cho mọi API”.

Production checklist tối thiểu:

- Active profile được xác nhận từ deployment manifest/config, không phải suy từ hostname.
- AS URI dùng TLS, hostname verification và trust roots được phê duyệt.
- Client credential được inject từ secret manager; secret rotation có runbook.
- Không có mock/test classes hoặc fake AS được triển khai.
- AS token audience/issuer đúng production; không lấy token dev/staging dùng ở prod.
- Filter chain bảo vệ `/api/**`, kiểm scope/tenant/owner.
- Introspection failure **fail closed**; bảo vệ AS bằng timeout, retry budget và rate limiting.
- Không log raw token, secret, introspection response hoặc người dùng không cần thiết.
- Đường health/readiness/actuator phải có access policy riêng.

## 15. Multi-document YAML và `spring.config.activate.on-profile`

Không bắt buộc chia nhiều file. Spring Boot hỗ trợ nhiều tài liệu YAML ngăn bởi `---`:

```yaml
# application.yml, phần chung
spring:
  application:
    name: orders-api

app:
  security:
    introspection:
      max-cache-ttl: 0s

---
spring:
  config:
    activate:
      on-profile: "local"

app:
  security:
    introspection:
      max-cache-ttl: 0s

---
spring:
  config:
    activate:
      on-profile: "staging | prod"

app:
  security:
    introspection:
      connect-timeout: 2s
      read-timeout: 3s
```

Biểu thức profile trong `on-profile` có thể dùng toán tử theo Spring profile expression: `staging | prod` nghĩa là một trong hai, `prod & cloud` nghĩa là cả hai đều active. Cần cẩn trọng khi phối hợp các biểu thức vì một property có thể bị ghi đè bởi nhiều document.

**Không đặt `spring.profiles.active` vào document có `on-profile`**. Kích hoạt profile từ launcher/deployment hay tài liệu config chung không phụ thuộc profile.

Multi-document thích hợp khi khác biệt ít. Nếu có nhiều môi trường và nhiều property, file `application-{profile}.yml` thường dễ review và audit hơn.

## 16. Profile groups: tiện vận hành nhưng dễ tạo tổ hợp nguy hiểm

Spring Boot hỗ trợ `spring.profiles.group` trong **config non-profile-specific**:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
      local-stack:
        - local
        - docker
```

Khi chạy `--spring.profiles.active=production`, Boot cũng kích hoạt các profiles trong group. Đây là một cách gói cấu hình theo workload.

Nhưng với security:

- Tránh group `production` vô tình gồm `test-mock-introspection`.
- Tránh `local` và `prod` đồng thời active.
- Dùng một profile biểu diễn **lifecycle stage** và các profile tính năng chỉ khi có lý do rõ.
- Test combinations mà deployment tooling có thể kích hoạt.
- `spring.profiles.group` không được đặt trong `application-prod.yml` hay `on-profile` document.

**Bẫy:** group không phải denylist bảo mật. Nếu vô tình kích hoạt `prod,test` và bean test có `@Profile("test")`, Spring có thể tạo mock trong một process production. Cần guard không cho phép các tổ hợp nguy hiểm.

## 17. Nhiều profile cùng active và quy tắc “last wins”

Giả sử:

```yaml
# application-dev.yml
app:
  security:
    expected-audience: https://api.dev.example.com/orders
```

```yaml
# application-prod.yml
app:
  security:
    expected-audience: https://api.example.com/orders
```

Chạy:

```bash
java -jar orders-api.jar --spring.profiles.active=dev,prod
```

Với cùng property, profile sau có thể ghi đè profile trước (`last-wins`). Nhưng đây **không phải cách hợp lệ để ghép môi trường**: có thể property này bị ghi đè sang prod trong khi property khác còn là dev, tạo trạng thái **mixed AS URI/issuer/credential/audience**.

Ví dụ:

```text
introspection-uri = auth.dev.example.com
expected-audience = api.example.com/orders
client-secret = secret production
=> RS có thể gửi production credential/token sai AS.
```

Giải pháp: validate **chính xác một stage** trong tập `local/dev/test/staging/prod`; profile bổ sung như `observability` có thể độc lập nếu đã review.

Không dựa vào file load order để bảo vệ credential khỏi AS sai. Startup guard + integration test phải phát hiện configuration mix trước khi nhận traffic.

## 18. Guard môi trường: từ chối profile thiếu hoặc lẫn

Một guard ứng dụng có thể kiểm stage khi Spring tạo bean:

```java
package com.example.orders.security;

import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class OAuthDeploymentProfileGuard {

    public OAuthDeploymentProfileGuard(Environment environment) {
        Set<String> active = Arrays.stream(environment.getActiveProfiles())
            .collect(Collectors.toSet());

        Set<String> stages = Set.of("local", "dev", "test", "staging", "prod");
        long selected = active.stream().filter(stages::contains).count();

        if (selected != 1) {
            throw new IllegalStateException(
                "Exactly one OAuth deployment-stage profile must be active"
            );
        }

        if (active.contains("prod") && active.contains("test")) {
            throw new IllegalStateException(
                "Test profile is forbidden together with prod"
            );
        }
    }
}
```

Ví dụ này kiểm **các tên active trực tiếp**. Nếu profile groups hoặc aliases được sử dụng, phải test `Environment#getActiveProfiles()` trong bản Boot cụ thể để xác nhận nhóm đã được mở rộng như dự kiến. Không coi đây là biện pháp duy nhất chống deployment sai.

Rủi ro chính:

- Spring Boot khi không active profile sẽ dùng default profile; guard này cố ý từ chối nếu không chỉ định stage rõ.
- Với một số `@WebMvcTest` hoặc test slice, guard có thể không được scan; phải có integration test khởi động app đầy đủ.
- Có thể xây thêm validation rằng URI/issuer/audience có cùng môi trường và HTTPS bắt buộc ở staging/prod.
- **Đừng dùng ApplicationRunner** nếu cần fail sớm trước khi ứng dụng sẵn sàng nhận traffic; guard được tạo trong quá trình dựng context phù hợp hơn.

`@Profile` không thể thay toàn bộ guard kiểu “các stage loại trừ nhau” nếu nó chỉ điều khiển việc tạo từng bean.

## 19. @Profile và bean conditional: dùng chỗ nào?

Ví dụ một bean chỉ được dùng trong test:

```java
@TestConfiguration(proxyBeanMethods = false)
@Profile("test")
public class TestOnlyIntrospectionConfiguration {

    @Bean
    @Primary
    OpaqueTokenIntrospector testIntrospector() {
        return token -> {
            if (!"test-token-orders-read".equals(token)) {
                throw new BadOpaqueTokenException("Invalid test token");
            }

            return new DefaultOAuth2AuthenticatedPrincipal(
                "test-subject",
                Map.of(
                    "sub", "test-subject",
                    "scope", "orders:read",
                    "aud", List.of("https://api.test.example/orders")
                ),
                List.of(
                    new SimpleGrantedAuthority("SCOPE_orders:read")
                )
            );
        };
    }
}
```

**Đây là test-only skeleton**; cần imports, test dependencies và explicit import trong test context. Đặt class trong `src/test/java` để không đóng gói vào JAR.

Không làm:

```java
@Profile("!prod")
@Bean
OpaqueTokenIntrospector unsafeIntrospector() {
    return token -> acceptAnyTokenAsAuthenticated(token);
}
```

Vì `!prod` cũng có thể active ở `staging`, `dev`, `default` và các profile không dự kiến. Hơn nữa `acceptAnyTokenAsAuthenticated` không phải API Spring có sẵn, nó chỉ biểu thị anti-pattern cực kỳ nguy hiểm.

**`@Profile` là điều kiện tạo bean**, không phải một policy security cho HTTP request. Dù có bean test, nó không được vượt khỏi test environment và test tokens giả.

## 20. Cấu hình SecurityFilterChain chung, không tắt ở local/dev

Khuyến nghị một security baseline không có `@Profile`:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Đây là ví dụ cho Servlet MVC/API-only chain.** Một ứng dụng có `/actuator/**`, `/health` hoặc web UI phải có chain riêng nếu được phục vụ ngoài `/api/**`. Security matcher không tự bảo vệ mọi URL khác.

Trong ví dụ, `oauth2ResourceServer().opaqueToken(...)` vẫn bật ở local, dev, staging và production. **Chỉ cấu hình introspection endpoint/credential thay đổi theo profile**; nếu token không hợp lệ, provider từ chối thay vì controller cho phép vì `dev`.

Chú ý CSRF/CORS theo kiến trúc: API bearer stateless có đặc tính khác web session cookie, nhưng không bật `csrf.disable()` tùy tiện nếu cùng app phục vụ browser cookie-authenticated endpoints.

## 21. Spring Boot auto-configuration và custom introspector

Khi có dependency OAuth2 Resource Server và ba properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot có thể auto-configure `OpaqueTokenIntrospector` (Servlet) hoặc `ReactiveOpaqueTokenIntrospector` (WebFlux) nếu không bị bean/custom DSL override.

**Các trường hợp override thường gặp:**

- Ứng dụng định nghĩa bean `OpaqueTokenIntrospector` riêng.
- `oauth2ResourceServer(...opaqueToken(...introspector(custom)))` sử dụng một introspector trực tiếp.
- Ứng dụng dùng một `AuthenticationManagerResolver` lựa chọn provider theo route/tenant.

Khi đã override, **đừng giả định ba properties vẫn chi phối HTTP client thực**. Một bean custom có thể hardcode AS endpoint/dev credential; profile file mới không giúp nếu bean đó không bind từ `Environment`.

Spring Security mapping mặc định thường đổi `scope="orders:read"` thành `SCOPE_orders:read`; nhưng audience/issuer/tenant validation phải được đảm bảo bởi **AS introspection contract** hoặc validator của RS.

## 22. Cấu hình tính năng tùy chỉnh bằng @ConfigurationProperties

Các property dưới `app.security.*` cần class/bean binder. Ví dụ riêng cho dữ liệu không nhạy cảm:

```java
package com.example.orders.security;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

@Validated
@ConfigurationProperties(prefix = "app.security")
public record OrdersSecurityProperties(
    @NotBlank String expectedIssuer,
    @NotNull URI expectedAudience,
    @NotNull IntrospectionSettings introspection
) {
    public record IntrospectionSettings(
        @NotNull Duration maxCacheTtl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout
    ) {}
}
```

Kích hoạt scanning/binding bằng `@ConfigurationPropertiesScan` trên application class hoặc `@EnableConfigurationProperties(OrdersSecurityProperties.class)` tại configuration.

**Cần dependency Bean Validation phù hợp** nếu muốn `@Validated` thực hiện annotation validation ở runtime. Ngoài `@NotNull`/`@NotBlank`, phải thêm kiểm tra logic:

- `expectedAudience` là URI HTTPS ở staging/prod.
- `maxCacheTtl` không âm và không vượt policy revocation.
- `connectTimeout` và `readTimeout` dương, có upper bound hợp lý.
- `expectedIssuer` thuộc allowlist/environment.
- Secret/introspection URI thật có được bind và dùng bởi Spring Security không.

Bản thân Spring Boot **không tự kiểm audience** chỉ vì application có `app.security.expected-audience`. Cần truyền property vào custom validator/authorization decision.

## 23. Introspection client secret không phải OAuth access token của user

Resource Server dùng một credential riêng để gọi AS introspection endpoint:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-authentication>
Content-Type: application/x-www-form-urlencoded

token=<opaque-user-access-token-T>
```

Hai loại secret:

| Credential | Ai giữ? | Dùng ở đâu? |
| --- | --- | --- |
| **Opaque access token T** | OAuth client và RS khi nhận request | RS dùng T để hỏi AS; token này không phải RS client secret |
| **Introspection client secret/cert** | RS deployment | RS xác thực với AS để được introspect token |
| **Refresh token** | OAuth client hoặc BFF nếu được cấp | Client xin access token mới tại AS, không nên dùng ở RS |
| **Profile name** | App/deployment | Chọn cấu hình, không phải credential |

Mỗi môi trường phải có **introspection credential riêng**; production secret không có lý do xuất hiện trong `application-local.yml` hoặc `application-test.yml`.

Nếu credential introspection của RS bị vô hiệu, AS có thể trả `401` cho chính caller RS; đó là lỗi tích hợp hạ tầng, **không tự chứng minh user token `active:false`**.

## 24. Quản lý secrets: env vars, mounted files và configtree

Một pattern dùng env injection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot cũng hỗ trợ **relaxed binding** của environment variables. Một tên tương đương cho property chuẩn là:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

Không trộn hai nguồn bí mật không kiểm soát: nếu cả YAML placeholder và direct env override cùng đặt khác nhau, cần xác định source precedence và cách audit non-secret metadata.

Nếu secret được mount thành file Kubernetes hoặc secret volume, Spring Boot có thể dùng `configtree:` trong config data khi đường dẫn/file layout phù hợp:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/oauth/"
```

Ví dụ cấu trúc mount (chỉ mô tả, không tạo file thật):

```text
/run/secrets/oauth/
  spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

**Lưu ý về `optional:`:** với credential bắt buộc, `optional:` có thể cho phép thiếu secret mount mà app vẫn bước qua config load. Hãy dùng `configtree:...` bắt buộc và validation khi cần **fail fast**, không chọn optional một cách máy móc.

Secret manager/Vault/KMS/Kubernetes Secret cần RBAC, rotation, encryption và log redaction. **Kubernetes Secret được mount hoặc inject không tự bảo đảm nó không lộ qua env dump, debug endpoint hoặc process access**; quyền truy cập runtime vẫn phải được bảo vệ.

## 25. spring.config.location và additional-location: cẩn thận thay file nguồn

Spring Boot có các thuộc tính nạp config data từ nơi khác:

```bash
java -jar orders-api.jar \
  --spring.config.additional-location=file:/etc/orders-config/ \
  --spring.profiles.active=prod
```

Cần biết:

- `spring.config.location` có thể **thay thế** các vị trí tìm kiếm mặc định.
- `spring.config.additional-location` bổ sung vị trí và có thể ghi đè giá trị từ location trước theo precedence.
- `spring.config.name`, `spring.config.location` và `additional-location` được đọc sớm; nên cấp qua env/system property/command line.
- Với một **directory location**, phải có dấu `/` cuối đường dẫn theo cú pháp Boot.
- `optional:` làm thiếu config không chặn startup; không thích hợp với secret/config bắt buộc.
- File ngoài JAR có thể ghi đè application-prod.yml đóng gói.

Rủi ro: một config map ngoài có thể đặt `OAUTH_INTROSPECTION_URI` sang AS dev hoặc làm thay `expected-audience`. **Profile validation và effective-config checks phải kiểm nguồn giá trị, không chỉ tên file.**

## 26. Kiểm issuer và audience: profile không thể tự quyết quyền

Giả sử prod nhận introspection response:

```json
{
  "active": true,
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

RS vẫn cần xác minh:

- `active:true` do AS tin cậy xác nhận.
- Audience khớp Orders resource của môi trường hiện tại.
- Issuer/tenant theo trust contract; không chấp nhận AS staging trả token cho prod.
- Scope đủ cho endpoint; ví dụ `GET` cần `orders:read`.
- `nbf`, `exp`, revoked/grant policy theo contract.
- Sender binding `cnf`/DPoP/mTLS khi áp dụng.
- Owner/tenant/ACL ở tầng nghiệp vụ.

**Đừng viết `if (profile == "dev") skipAudienceCheck()`**; dev cần test đúng chính sách để tìm lỗi token confusion trước production.

### Custom introspector wrapping theo properties

Một đoạn logic minh họa:

```java
final class AudienceValidation {
static OpaqueTokenIntrospector withAudienceValidation(
        OpaqueTokenIntrospector remote,
        OrdersSecurityProperties properties) {
    return token -> {
        OAuth2AuthenticatedPrincipal principal = remote.introspect(token);
        Object aud = principal.getAttribute("aud");
        boolean matches = aud instanceof java.util.Collection<?> values
                && values.contains(properties.expectedAudience().toString());
        if (!matches) {
            throw new BadOpaqueTokenException("Unacceptable audience");
        }
        return principal;
    };
}
}
```

**Đây là helper method minh họa, không phải một `@Bean` độc lập.** Nó nhận delegate đã được tạo trước và trả wrapper kiểm audience. Khi đăng ký bean thật, phải tạo delegate bằng builder từ effective properties hoặc dùng bean có tên/`@Qualifier` riêng để tránh circular dependency; xem cấu trúc hoàn chỉnh ở mục tiếp theo. Ngoài audience, còn phải xử lý issuer/tenant và kiểu `aud` có thể là string/collection theo AS contract. Không dùng đoạn này như drop-in bean chưa được kiểm thử.

**Để tránh vòng phụ thuộc**, cách rõ ràng hơn là có một `@Bean OpaqueTokenIntrospector` tự tạo delegate từ URI/credentials và trả wrapper đã kiểm. Khi dùng custom bean, xem lại cơ chế Spring Boot auto-configuration bị override.

## 27. Mẫu Java bean introspector an toàn với validation profile

Một cấu trúc minh họa cho Spring Security hiện đại:

```java
// Spring Boot 4.x. Spring Boot 3.x cần đổi import theo release.
import org.springframework.boot.security.oauth2.server.resource.autoconfigure.OAuth2ResourceServerProperties;
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(OrdersSecurityProperties.class)
class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            OAuth2ResourceServerProperties bootProperties,
            OrdersSecurityProperties ordersProperties) {

        var opaque = bootProperties.getOpaquetoken();

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(opaque.getIntrospectionUri())
                .clientId(opaque.getClientId())
                .clientSecret(opaque.getClientSecret())
                .build();

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object aud = principal.getAttribute("aud");
            String expected =
                ordersProperties.expectedAudience().toString();

            boolean allowed =
                (aud instanceof String value && value.equals(expected)) ||
                (aud instanceof java.util.Collection<?> values &&
                    values.contains(expected));

            if (!allowed) {
                throw new BadOpaqueTokenException("Invalid audience");
            }

            return principal;
        };
    }
}
```

**Để dùng trong dự án cần import đúng theo phiên bản Spring Boot/Security được chọn**, ví dụ:

- **Spring Boot 4.x:** `org.springframework.boot.security.oauth2.server.resource.autoconfigure.OAuth2ResourceServerProperties`.
- **Spring Boot 3.x:** `org.springframework.boot.autoconfigure.security.oauth2.resource.OAuth2ResourceServerProperties`. Hai package không được dùng lẫn giữa các phiên bản.
- `org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector`.
- `org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector`.
- `org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal`.
- `org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException`.

Code dùng Java pattern matching syntax; yêu cầu JDK tương thích. **Không chạy compile trong bài học**, nên phải xác minh API theo Spring Boot/Security BOM thực tế trước khi đưa vào production.

Điểm quan trọng của ví dụ không phải package cụ thể, mà là: **properties được bind theo profile và delegate được tạo chính từ effective properties**, thay vì bỏ qua cấu hình rồi hardcode một AS khác.

## 28. Timeout và connection pool: YAML tự đặt không làm nó hoạt động

Trong ví dụ:

```yaml
app:
  security:
    introspection:
      connect-timeout: 2s
      read-timeout: 3s
```

Đây là **thuộc tính tự định nghĩa**, không phải một property chuẩn mà Spring Security mặc nhiên dùng. Nếu không có custom builder/callback hoặc HTTP client được cấu hình thời hạn tương ứng, những giá trị này **chỉ là chữ trong Environment**.

Cần triển khai bằng:

- Builder customizer/HTTP client thích hợp với phiên bản Spring Security.
- `RestClient`/HTTP connector có connection timeout và response timeout.
- Connection pooling, max pending requests và concurrency limits.
- Circuit breaker/backoff có giới hạn khi AS outage.
- Chế độ fail-closed nếu không nhận được kết quả token valid.

Không cài retry vô hạn cho `POST /introspect`; khi AS mất kết nối, hàng nghìn RS requests có thể khuếch đại sự cố.

### Profile-specific timeout không được quyết định validity

Timeout ở local có thể ngắn hơn production để dễ test. Nhưng **quyết định authorization vẫn như nhau**:

```text
AS trả active=true theo contract  -> tiếp tục scope/audience/ACL.
AS trả active=false              -> từ chối token.
AS timeout/không xác minh được     -> fail closed; không tự nhận token hợp lệ.
```

## 29. Caching theo profile: không được vô tình kéo dài revocation

Một số hệ thống tắt cache ở test/dev và bật cache giới hạn ở staging/prod để giảm QPS AS.

```yaml
# application-prod.yml (application-specific property)
app:
  security:
    introspection:
      max-cache-ttl: 2s
```

Nhưng **Spring Boot không tự cache introspection chỉ vì property này tồn tại**. Cần một `OpaqueTokenIntrospector` wrapper với cache semantics đã thiết kế.

Các ràng buộc:

- TTL ≤ thời gian token còn hiệu lực.
- TTL ≤ mức chấp nhận stale theo revocation SLO.
- Không giữ `active:true` vô hạn.
- Cache key không chứa raw token (dùng HMAC fingerprint khi cần).
- Partition theo issuer, RS, tenant và policy version.
- Không dùng response introspection của staging trong production.
- Khi policy audience/scope thay đổi, invalidate cache.
- Nếu AS outage, chỉ dùng cache nếu contract cho phép và entry còn hạn; không mặc định fallback `active:true`.

**Chạy `local` không được làm cache implementation khác đến mức integration tests không phát hiện bug production.** Dùng test profile với những kiểm thử cache riêng nếu caching được bật ở production.

## 30. Revocation và trạng thái: profile có thể thay SLO, không thay semantics

Opaque token có thể bị AS revoke trước `exp`. RS quan sát trạng thái qua introspection hoặc cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant Cache as Introspection cache
    participant AS as Authorization Server

    C->>RS: Bearer T
    RS->>AS: Introspect T (cache miss)
    AS-->>RS: active=true
    RS->>Cache: Cache T với TTL giới hạn
    AS->>AS: Revoke T
    C->>RS: Bearer T sau revoke
    RS->>Cache: Cache lookup
    Cache-->>RS: active=true nếu TTL chưa hết
    Note over RS,AS: Stale window phải được đo và giới hạn
    RS->>AS: Introspect sau TTL/invalidation
    AS-->>RS: active=false
    RS-->>C: Từ chối token
```

Tùy API và threat model:

- Local/test có thể TTL = 0 để khẳng định revoke được phản ánh ngay.
- Staging nên kiểm cùng TTL/notification mechanics như production.
- Production có TTL ngắn hoặc event-based invalidation theo SLO; không có một con số tiêu chuẩn bắt buộc.
- Không dùng `@Profile("prod")` để bỏ kiểm revoked state và dựa riêng `exp`.

Khi thay `max-cache-ttl` qua một source ưu tiên cao như command-line/env, cần audit và alert để biết effective value.

## 31. TLS, issuer và DNS: phòng gửi token/secret sai AS

Introspection request chứa:

1. Raw opaque bearer token của người dùng trong form body.
2. Credential của RS để gọi AS (secret/mTLS cert).

Nếu `introspection-uri` bị cấu hình sai, **cả hai loại credential đều có thể đi sai đích**.

Đặc biệt kiểm:

- HTTPS bắt buộc cho dev server chia sẻ, staging, prod; chỉ loopback local/test được ngoại lệ rõ.
- Hostname verification và CA chain; không dùng trust-all custom TLS client.
- Egress allowlist tới AS hostname/port đã đăng ký.
- Chính sách HTTP redirects của client: không forward form body/Authorization credential sang origin khác.
- Không dùng DNS alias không kiểm soát từ bên ngoài.
- Kiểm URI là absolute và thuộc allowlist khi startup.
- Không bao giờ đặt AS prod trong profile local/dev/test.
- Không tự suy URI từ header `Host`/issuer trong token chưa được xác thực.

**Profile switch phải đi kèm kiểm tra đúng môi trường AS/RS**. Một YAML chỉ chứa `prod` trong tên file không chứng minh URI đang trỏ AS prod.

## 32. Spring Security filter chain không tự thay theo profile

Cơ chế Resource Server trên Servlet:

```text
HTTP request
  -> SecurityFilterChain
  -> BearerTokenAuthenticationFilter
  -> BearerTokenAuthenticationToken
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS /introspect
  -> OAuth2AuthenticatedPrincipal + authorities
  -> AuthorizationFilter / method security / owner ACL
```

**Cấu hình theo profile thay URI/credential hoặc optional adapters**, không thay bản chất chuỗi xác thực.

Đừng dùng:

```java
@Bean
@Profile("prod")
SecurityFilterChain secureOnlyInProd(HttpSecurity http) throws Exception {
    // ...
}
```

trong khi không có security chain an toàn cho local/dev/staging. Nếu không có bean phù hợp, hệ thống có thể rơi vào một auto-configuration hoặc chain khác với chính sách ngoài ý muốn. Nguy hiểm hơn là developer viết một chain `permitAll` cho `!prod` và quên test staging.

Mặc định nên có **một security baseline cố định**, còn những ngoại lệ health/actuator/public endpoints được mô tả chính xác bằng matchers, không chỉ bằng tên môi trường.

## 33. Phân biệt Servlet và Reactive trong configuration

Spring Boot properties `opaquetoken` được dùng cho cả Servlet và Reactive resource servers, nhưng Java APIs không giống nhau.

| Khía cạnh | Servlet MVC | WebFlux Reactive |
| --- | --- | --- |
| HTTP security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Introspector | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Default introspector | `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Context propagation | `SecurityContextHolder`/Servlet request | Reactor SecurityContext |
| HTTP connectors | Blocking RestClient/HTTP client | Reactive WebClient/HTTP client |

Ví dụ WebFlux:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Không dùng Servlet `BearerTokenAuthenticationFilter` hay `OpaqueTokenIntrospector` trực tiếp như implementation tương đương Reactive. Khi nâng cấp Boot/Security, kiểm dependency BOM, auto-config và HTTP client builder đúng stack.

## 34. Bảo vệ Actuator và cấu hình runtime

Actuator có thể hỗ trợ chẩn đoán “vì sao profile prod lại dùng AS dev?” qua endpoints như:

- `/actuator/env`: giá trị PropertySources và nguồn property.
- `/actuator/configprops`: configuration properties đã bind.
- `/actuator/health`, `/actuator/info`: trạng thái vận hành khi được cấu hình.

**Nhưng đây cũng là bề mặt lộ cấu hình**. Không public `env` hoặc `configprops` ra Internet; cần authentication/authorization riêng và sanitization/`show-values` policy phù hợp.

Nên log startup tối thiểu:

```json
{
  "event": "oauth_resource_server_configuration_validated",
  "stage": "prod",
  "introspection_host": "auth.example.com",
  "expected_audience": "https://api.example.com/orders",
  "cache_ttl_seconds": 2,
  "tls_required": true,
  "credential_present": true
}
```

Không log:

- Client secret, private key, mTLS cert private material.
- Bearer token, refresh token hoặc raw introspection form body.
- Introspection response chứa `sub`, `username`, toàn bộ scopes.
- Giá trị mọi environment variables một cách bừa bãi.
- URL có query chứa credential.

`credential_present:true` chỉ cho biết cấu hình được cung cấp; **không xác minh credential AS còn hợp lệ**. Readiness có thể dùng health check có kiểm soát, không gửi token production thật để “thử”.

## 35. Test @ActiveProfiles và effective configuration

Spring Test hỗ trợ:

```java
@SpringBootTest
@ActiveProfiles("prod")
class ProductionProfileConfigurationIT {

    @Autowired
    Environment environment;

    @Test
    void usesProductionAudience() {
        assertEquals(
            "https://api.example.com/orders",
            environment.getProperty("app.security.expected-audience")
        );
    }
}
```

Đây là **skeleton**, cần imports và **test-only secrets/config** để context khởi động. Đừng inject production secret vào CI chỉ để test prod profile; thay bằng dummy credential ở test PropertySource (và mock network), nhưng vẫn assert effective prod endpoint/issuer/audience không trỏ sai.

Các kiểm tra profile:

1. `@ActiveProfiles("local")` dùng AS local/endpoint fixture, không prod.
2. `@ActiveProfiles("dev")` đúng dev issuer/audience.
3. `@ActiveProfiles("staging")` đúng staging trust boundaries.
4. `@ActiveProfiles("prod")` đúng prod host/URI, fail nếu thiếu secret.
5. Không active stage → app fail startup theo guard.
6. `dev,prod` hoặc `test,prod` → fail startup.
7. Env override sang AS sai stage → guard/validation fail.
8. Chỉ một `SecurityFilterChain` mong đợi bảo vệ API, không có `permitAll` toàn cục.

### Một test context không chứng minh runtime đúng

`@ActiveProfiles` xác định profiles cho test. Kết quả production có thể khác do Kubernetes env, system property hoặc command-line overrides. Vì vậy cần thêm **deployment smoke check effective properties** và egress/trust validation trong môi trường thực.

## 36. Test OpaqueTokenIntrospector qua HTTP trong từng profile

Một bộ test quan trọng gửi Bearer token đến RS và dùng HTTP stub AS có phản hồi khác nhau:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.test.example
Authorization: Bearer valid-orders-token
```

HTTP mock AS được kỳ vọng nhận:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=valid-orders-token
```

Các responses:

```json
{"active":true,"sub":"test-sub","scope":"orders:read","aud":["https://api.test.example/orders"]}
```

```json
{"active":false}
```

```text
Timeout, AS 401 (RS credential invalid), AS 500, malformed JSON.
```

Test phải assert:

- Request tới đúng AS URI của profile, không phải bất kỳ AS nào.
- Token đưa qua POST body, không query URL.
- Introspection credential của RS đúng và không rò trong logs.
- `active:false` bị từ chối.
- Scope/audience sai bị từ chối dù `active:true`.
- AS timeout/HTTP 5xx không dẫn tới `permitAll`/fail-open.
- Không tái sử dụng result của tenant/issuer khác trong cache.

**Đừng chỉ dùng `@WithMockUser` để kết luận opaque introspection hoạt động**: annotation này có thể bỏ qua đường `Authorization` → filter → AS mock hoàn toàn.

## 37. Triển khai Kubernetes/containers: profile không đủ nếu egress sai

Một deployment container có thể đặt:

```yaml
# Trích đoạn Kubernetes Deployment minh họa, không phải manifest đầy đủ
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: example/orders-api:release-tag
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: OAUTH_INTROSPECTION_URI
              value: https://auth.example.com/oauth/introspect
            - name: OAUTH_INTROSPECTION_CLIENT_ID
              value: orders-rs-prod
            - name: OAUTH_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-api-introspection
                  key: client-secret
```

Đây là **trích đoạn cấu trúc**; object metadata, selector, resource limits, probes, service account và network policy cần bổ sung riêng.

Các vấn đề thường gặp:

- `SPRING_PROFILES_ACTIVE=prod` nhưng secret ref trỏ namespace staging.
- URI AS dev được override bởi một env var còn sót.
- Container có DNS/egress ra Internet tùy ý, nên URI sai gửi credential tới host khác.
- Kubernetes Secret bị lộ qua debug dump/log của Pod.
- Nhiều replicas dùng secret khác phiên bản trong quá trình rotation.
- Pod `readiness` xanh dù introspection caller credential đã hết quyền.

Nên có deployment validation, egress allowlist, secret rotation overlap/rollout, pod startup guard, và smoke test `active:true/false` với **test token hợp pháp** của đúng môi trường.

## 38. Tình huống lỗi điển hình: deploy prod với profile test

Giả sử Orders API có:

```text
SecurityFilterChain:
  /api/** requires Bearer authentication.

Production expectation:
  AS = https://auth.example.com
  audience = https://api.example.com/orders
  credential = orders-rs-prod

Test-only introspector:
  accepts "test-token-orders-read" without AS network.
```

Một deployment sai gán:

```text
SPRING_PROFILES_ACTIVE=prod,test
```

Nếu test introspector được đóng gói trong main JAR và có `@Profile("test")`, nó **có thể** tồn tại trong cùng context với security chain production. Tùy cách bean override/DSL được cấu hình, production có thể sử dụng fake validation hoặc fail startup.

**Cách ngăn:**

1. Không đóng gói test introspector vào artifact (đặt `src/test/java`).
2. Có guard chỉ cho phép đúng một stage.
3. Có CI test `prod,test` phải fail.
4. Với prod, startup kiểm AS URI/audience/issuer và TLS.
5. Có contract test RS chỉ chấp nhận token được AS production xác nhận.
6. Theo dõi nguồn credential và cách tạo introspector thật, không chỉ nhìn `spring.profiles.active`.

**Hậu quả cần tránh:** để test bean `active:true` cho bất kỳ token giả nào chạy trên endpoint có dữ liệu thật. Đây là security downgrade nghiêm trọng, không phải lỗi cấu hình nhỏ.

## 39. Bảng lỗi cấu hình và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Startup fail “could not resolve placeholder” | Thiếu env secret/URI | Cấp credential đúng environment, không dùng default yếu |
| Startup fail “property not allowed in profile document” | `spring.profiles.active` đặt trong `application-prod.yml`/`on-profile` | Chuyển activation ra nguồn chung/deployment |
| App prod gọi AS dev | Profile override/env sai hoặc bean hardcode | Kiểm effective URI/issuer/egress, tắt deployment |
| App prod nhận test token | Mock introspector lọt artifact/bean override | Revoke/remove mock, validate stage, điều tra |
| Bearer token active nhưng sai audience vẫn qua | Chỉ kiểm `active`, chưa validator/AS policy | Bổ sung audience contract fail closed |
| `403` khi token active | Scope/ACL thiếu | Không tự tắt authorization; kiểm authorities và policy |
| `401` khi token expired/revoked | AS xác nhận inactive | Yêu cầu token hợp lệ, không cache active vô hạn |
| AS caller credential trả `401` | Secret không đúng môi trường/rotation | Sửa RS–AS credential, không báo user token revoked |
| AS timeout/5xx | TLS/DNS/AS outage/timeout quá ngắn | Fail closed, điều chỉnh SLO, không accept any |
| Local chạy trong Docker không tới localhost AS | `127.0.0.1` trỏ container | Dùng service network endpoint local có kiểm soát |
| Staging có bearer query token | Resolver tùy biến nguy hiểm | Tắt query token, yêu cầu header |
| API 404/401 không giống test | Wrong `SecurityFilterChain` matcher/chain order | Kiểm chain selection với request thật |
| Actuator env lộ client secret | Quá rộng exposure/sanitization sai | Giới hạn RBAC/network, rà soát secret logs |
| Cache production stale sau revoke | TTL quá dài/event mất | Giảm TTL, invalidation, đo revocation lag |
| Profile groups bật local cùng prod | Group sai/ghép profiles | Kiểm groups, startup guard từ chối |
| `app.security.expected-audience` không có hiệu lực | Chưa bind/validator không dùng property | `@ConfigurationProperties` + custom validator |
| Custom introspector trỏ AS cứng | Bean override auto config | Dùng effective properties để tạo delegate |
| Prod cert bị trust-all | TLS client custom ở shared bean | Loại bỏ và test hostname/trust chain |
| `@ActiveProfiles("prod")` test pass nhưng deployment sai | Higher precedence env/CLI trong cluster | Kiểm effective deployment properties và network |

## 40. Ma trận kiểm thử theo profile

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Không profile stage | Fail startup theo guard |
| Chỉ local | Local AS URI và local audience |
| Chỉ dev | Dev AS URI, dev RS credential |
| Chỉ test | Test AS mock/fixture; không có production secret |
| Chỉ staging | Staging HTTPS AS, staging audience |
| Chỉ prod | Production HTTPS AS, production audience |
| `dev,prod` cùng active | Fail startup |
| `test,prod` cùng active | Fail startup |
| `production` group | Expand đúng prod/observability, không test |
| `spring.profiles.active` trong profile doc | Config invalid, test detect |
| `spring.profiles.group` trong `on-profile` document | Config invalid, test detect |
| File ngoài JAR override file trong JAR | Phát hiện qua effective-config test |
| Command line override cache TTL | Effective value theo precedence |
| Test `@DynamicPropertySource` override introspection URL | RS gọi đúng mock server |
| Test chưa cấu hình introspection secret | Fail startup hoặc fail strict validation |
| Prod thiếu production env secret | Fail startup |
| Prod có env AS dev | Fail URI/issuer/stage validation |
| Prod dùng HTTP introspection | Fail TLS policy |
| Local loopback HTTP được phép có kiểm soát | Chỉ với token/AS local |
| API không có Bearer token | 401 nếu endpoint cần authenticated |
| Bearer token invalid/expired/revoked | Từ chối |
| AS `active:true`, scope đủ, audience đúng | Qua auth, tiếp tục owner ACL |
| AS `active:true`, scope thiếu | 403 nếu phù hợp |
| AS `active:true`, audience sai | Từ chối |
| AS HTTP 401 caller credential | Không fail open |
| AS HTTP 500/timeout | Không fail open |
| AS trả JSON malformed | Không authenticate thành công |
| Cache TTL lớn hơn token remaining lifetime | Bị giới hạn |
| Cache revoked token trước TTL | Đo window theo SLO |
| Cache của tenant khác | Không lấy nhầm |
| Test introspector bean trong prod artifact | Static/build validation không cho |
| `/actuator/env` từ Internet | Không public |
| Logs có Authorization/token/secret | Redaction test fail nếu có |
| Proxy redirect introspection HTTP request | Không forward credential sang host khác |
| Service mesh/TLS trust sai | Request không được chấp nhận do bỏ verification |
| Multi-replica secret rotation | Không có replica dùng credential đã revoke ngoài rollout policy |
| Test browser CORS preflight | Không bypass Bearer security, preflight xử lý đúng |
| Invalid securityMatcher `/api/**` | Test phát hiện endpoint bị bỏ bảo vệ |

### Thiết kế test để phát hiện downgrade

Không chỉ test request hợp lệ `200`. Cần nhất quán negative tests ở **mỗi môi trường**: token dev tới prod, token Billing tới Orders, token thiếu scope, token revoked, mock token ở prod, introspection timeout, credential rotation. Nếu một môi trường “chỉ dùng mock nên không thể test revoke”, cần bổ sung integration environment có AS phù hợp.

## 41. Checklist trước khi triển khai production

### Spring Boot config và profiles

- [ ] Có một active deployment-stage profile rõ ràng.
- [ ] Không có `spring.profiles.active`/`include`/`group` trong profile-specific config.
- [ ] `application.yml` giữ security baseline; file profile không tắt authentication.
- [ ] Bảo vệ khỏi `dev,prod`/`test,prod` active đồng thời.
- [ ] PropertySource precedence được hiểu; external/env/CLI overrides được kiểm soát.
- [ ] `app.security.*` là custom properties và được code bind/use thật.
- [ ] Không dùng local AS URI trong staging/prod.
- [ ] Validation startup kiểm issuer/audience, URL HTTPS, credential present.

### Introspection và credential

- [ ] Đúng `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`.
- [ ] Credential RS–AS tách biệt theo môi trường, không commit secret.
- [ ] TLS hostname/trust/egress được kiểm và không follow redirect sai đích.
- [ ] AS trả `active`, `scope`, `aud` theo contract, RS kiểm đúng.
- [ ] Filter chain không bị profile làm `permitAll` nhầm.
- [ ] AS timeout/5xx không tạo principal authenticated.
- [ ] Nếu dùng custom introspector, nó đọc effective properties chứ không hardcode.
- [ ] Sender-constrained tokens (DPoP/mTLS) được kiểm riêng nếu áp dụng.
- [ ] Token revoked bị từ chối theo SLO đã xác định.

### Tests và operations

- [ ] Test `@ActiveProfiles` ở tất cả stage, nhất là prod failure scenarios.
- [ ] Có `@DynamicPropertySource`/HTTP mock AS trong test để kiểm RFC 7662.
- [ ] Test token copy, invalid/expired/audience/scope, cross-tenant và AS outage.
- [ ] Introspection cache TTL/partition/revocation phù hợp policy.
- [ ] Log/metrics/Actuator không tiết lộ raw bearer token/RS secret.
- [ ] Secret rotation, rollback, network policies và readiness được diễn tập.
- [ ] Không đóng gói test-only mock introspector vào JAR.
- [ ] Deployment smoke check effective AS host/profile/audience mà không in secret.
- [ ] Có runbook cho profile mismatch và incident gửi token/credential sai AS.

## 42. Câu hỏi tự kiểm tra

**1. Spring Profile quyết định điều gì?**  
Chọn config documents và bean có điều kiện; nó không tự xác thực user hoặc cấp quyền API.

**2. File cấu hình cho profile prod tên gì?**  
Thông thường `application-prod.yml` hoặc `application-prod.yaml`; Boot còn hỗ trợ multi-document `on-profile`.

**3. Có thể đặt `spring.profiles.active=dev` trong `application-prod.yml` không?**  
Không. `active` phải ở config không phụ thuộc profile hoặc được cung cấp bởi deployment/launcher.

**4. Vì sao không nên commit `spring.profiles.active=dev` vào `application.yml` cho production artifact?**  
Có thể vô tình chạy sai stage; profile nên được chọn rõ từ môi trường triển khai và guard xác minh.

**5. Nếu profile prod có client secret nhưng env var khác cùng property, giá trị nào thắng?**  
Phụ thuộc PropertySource order; env var thường ưu tiên hơn config data. Phải kiểm effective configuration.

**6. `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` có phải property Spring Boot chuẩn không?**  
Có. Nó xác định AS introspection endpoint cho resource server opaque token.

**7. `app.security.expected-audience` có được Spring Security tự kiểm không?**  
Không. Đó là property ứng dụng tự định nghĩa; cần binding/validator sử dụng nó.

**8. Vì sao cần secret khác nhau giữa dev và prod?**  
Để cô lập quyền introspection, giảm blast radius và ngăn gửi production credential tới AS dev/test.

**9. Vì sao không dùng `@Profile("!prod")` cho mock introspector?**  
Vì điều kiện đó có thể đúng ở staging/default/unknown profiles; mock có nguy cơ lọt vào môi trường có dữ liệu thật.

**10. `@ActiveProfiles("test")` bảo đảm điều gì?**  
Chọn profile cho Spring test context; nó không chứng minh deployment production có cùng effective properties.

**11. Profile test có nên dùng `@WithMockUser` để xác nhận RFC 7662 không?**  
Chưa đủ. `@WithMockUser` có thể bypass Bearer filter/introspection; cần HTTP mock/integration test.

**12. Introspection AS trả `active:false` thì RS xử lý thế nào?**  
Từ chối token, bất kể HTTP status của introspection request là 200.

**13. AS timeout có nghĩa token revoked không?**  
Không. Đó là kết quả không xác định; RS phải fail closed và phân loại lỗi hạ tầng.

**14. Vì sao cần audience check ngay cả ở dev?**  
Để phát hiện token confusion trước production và giữ cùng security invariants.

**15. Profile groups có dùng để ghép `prod` và `test` không?**  
Không nên. Cần guard các tổ hợp stage nguy hiểm và tránh kéo test-only beans vào production.

**16. mTLS hoặc DPoP có tự bật chỉ bằng opaque token properties không?**  
Không. Sender constraint cần client/AS/RS profile và proof/certificate verification riêng.

**17. Có thể cache token active lâu vô hạn để tăng availability không?**  
Không. Revocation/expiry phải giới hạn cache TTL, phân vùng theo issuer/resource/tenant.

**18. Cách nào an toàn hơn để truyền secret tới production?**  
Dùng secret manager, env injection hoặc configtree mount được bảo vệ, không ghi plaintext production secret vào Git.

**19. Vì sao không cho custom introspector được hardcode URI localhost trong main JAR?**  
Vì khi prod active nó có thể bỏ qua profile config và gọi AS/mock sai môi trường.

**20. Khi chuyển production AS sang URL mới, cần kiểm thêm gì ngoài profile name?**  
TLS/hostname/egress, caller credential, issuer/audience, token response, fail-closed, revocation và test không rò raw token/secret.

## 43. Tài liệu tham khảo

- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `spring.profiles.active`/`default`/`include`/`group`, profile-specific files và `@Profile`; các thuộc tính activation không hợp lệ trong profile-specific document.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `PropertySource` ordering, `application-{profile}.yml`, config locations, placeholders, multi-document YAML và `configtree`.
- [Spring Boot — OAuth2 Resource Server Auto-configuration](https://docs.spring.io/spring-boot/reference/security/oauth2.html): ba properties `opaquetoken` chuẩn và auto-config introspector cho Servlet/Reactive.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RFC 7662 introspection, Bearer support, `SCOPE_` mapping, custom introspector.
- [Spring Security — Servlet OAuth2 Resource Server Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): extraction Bearer token và các tùy biến.
- [Spring Boot — Properties and Configuration](https://docs.spring.io/spring-boot/how-to/properties-and-configuration.html): multi-document profile expressions, default profile và config patterns.
- [Spring Framework — `@Profile`](https://docs.spring.io/spring-framework/reference/core/beans/environment.html#beans-definition-profiles): bean activation theo environment và profile conditions.
- [Spring Framework Test — `@ActiveProfiles`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-activeprofiles.html): test context profiles.
- [Spring Framework Test — `@DynamicPropertySource`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): dynamic properties từ test fixture/container.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, caller authentication và caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS, RS, bearer access token và client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP bearer authentication và token leakage considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): scope/audience/sender constraint, replay và lifecycle defenses.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): thiết kế OAuth an toàn, least privilege và token handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu, phân quyền và rotation secrets.

> **Ghi nhớ:** **Cấu hình theo profile trong Spring Boot giúp một Resource Server dùng các AS introspection endpoints và credentials khác nhau ở local/dev/test/staging/prod mà vẫn giữ cùng bảo đảm bảo mật**. Đặt cấu hình chung an toàn ở `application.yml`, chi tiết môi trường ở `application-{profile}.yml` hoặc `spring.config.activate.on-profile`; kích hoạt profile từ deployment, không từ tài liệu profile-specific. **Một profile test/mock không được lọt vào production**, env/CLI có thể ghi đè file YAML, và các property tự định nghĩa `app.security.*` chỉ có tác dụng khi code thực sự bind/validate. Opaque token phải được introspect qua AS tin cậy, kiểm `active`, scope, audience, expiry, revocation và owner/tenant; AS timeout **fail closed**, cache có TTL/partition, secrets tách theo môi trường. Profile chọn **nơi và cách kiểm**, không được biến môi trường dev thành **bỏ kiểm**.
