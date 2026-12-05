# Ngừng format opaque access token cũ sau khi chuyển sang JWT

## 1. Tình huống: đã phát JWT nhưng opaque token vẫn còn được chấp nhận

Một hệ thống OAuth 2.0 đã chuyển `orders-api` sang JWT access token. Authorization Server (AS) đã ngừng phát opaque token cho Client mới. Tuy nhiên, vài Client cũ vẫn giữ refresh token và tiếp tục xin opaque token; một gateway cũ vẫn gọi introspection; một batch job lưu access token trong secret store chưa được cập nhật. Đội vận hành nhìn thấy traffic JWT tăng và cho rằng migration đã xong, rồi tắt `/oauth2/introspect`.

Sau thay đổi:

```text
Client web mới       -> JWT -> orders-api: OK
Mobile app cũ        -> opaque -> orders-api: 401
Batch job cũ         -> opaque -> orders-api: 401
billing-api          -> opaque -> AS introspection: 503
Gateway legacy       -> /introspect: connection refused
```

Sự cố này không đơn giản là “tắt token cũ”. Nó cho thấy **ngừng phát hành**, **ngừng chấp nhận**, **thu hồi token đang sống** và **gỡ hạ tầng introspection** là bốn hành động khác nhau, có thời điểm và phạm vi khác nhau.

Bài **“Ngừng format cũ”** thuộc chương **“Migration”** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module giúp hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh Resource Server qua introspection, quản lý scope/audience/expiration/revocation/caching và khả năng chịu lỗi.

**Mục tiêu bài học:** lập kế hoạch retire opaque access token an toàn sau khi đã chuyển một hoặc nhiều Client/Resource Server sang JWT; xác định khi nào được dừng issuance, khi nào được reject legacy token, khi nào được thu hồi credentials và khi nào có thể decommission introspection infrastructure.

> **Nguyên tắc:** Chỉ gỡ một format khi chứng minh được mọi consumer trong phạm vi đã chuyển hoặc đã bị chặn có chủ đích, mọi token cũ đã hết hạn/được revoke theo policy, và đường rollback còn khả thi trong thời gian được duyệt.

## 2. “Format cũ” là gì và phạm vi retire được xác định ra sao?

Trong bài này, **format cũ** là **opaque access token** được RS xác minh qua RFC 7662 introspection; **format đích** là JWT access token đã được xác minh chữ ký và claims theo profile/contract đã chọn. Các tên này mô tả hai đường xác minh trong migration.

Một opaque token có thể là chuỗi ngẫu nhiên, chuỗi có prefix hoặc định dạng nội bộ khác. Không nên giả định token nào không có ba đoạn JWT thì đều hợp lệ opaque; việc phân loại format chỉ chọn validator, không cấp trust.

Trước khi retire, ghi rõ phạm vi:

| Phạm vi | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Issuer | `auth-primary` | Có issuer khác còn phát opaque không? |
| Client | `web-orders`, `mobile-orders` | Client nào còn nhận opaque? |
| Audience/resource | `orders-api` | Có API nào khác còn cần opaque? |
| Grant type | authorization code, client credentials, refresh token | Grant nào đang chọn format cũ? |
| Environment/region | production region A/B | Có vùng nào chưa rollout? |
| Token family | access token, refresh token, session | Thành phần nào thật sự bị retire? |

**Không coi refresh token là opaque access token.** Refresh token có thể tiếp tục tồn tại để xin JWT access token nếu AS hỗ trợ và policy cho phép. Cũng không coi việc ngừng opaque cho `orders-api` là lý do tắt introspection cho `billing-api` nếu billing chưa migrate.

## 3. Bốn mốc khác nhau: stop issuance, stop acceptance, revoke, decommission

| Mốc | Ý nghĩa | Có tác động ngay tới token cũ không? |
| --- | --- | --- |
| **Stop issuance** | AS không cấp opaque access token mới cho cohort | Không; token đã cấp có thể còn hạn |
| **Stop acceptance** | RS từ chối opaque token trong phạm vi đã retire | Có; Client legacy bị chặn |
| **Revoke** | AS đánh dấu token/grant/session không còn active | Có hiệu lực theo propagation/cache policy |
| **Decommission** | Gỡ introspection client, endpoint, store path hoặc hạ tầng không còn consumer | Chỉ an toàn sau khi dependency đã drain |

Các mốc có thể diễn ra cách nhau nhiều ngày hoặc nhiều tuần. Ví dụ:

```text
Day 0: stop opaque issuance for orders cohort
Day 0–N: accept existing opaque tokens until exp/revoke policy
Day N: reject all remaining opaque tokens for orders-api
Day N+M: remove orders-api introspection credentials
Later: decommission shared introspection service only if no other RS uses it
```

**Stop issuance không tự động revoke token đã phát.** **Stop acceptance không nhất thiết cần xóa token store.** **Decommission endpoint không được diễn ra trước khi mọi consumer hợp lệ đã ngừng gọi.**

## 4. Vì sao phải retire có kiểm soát?

Giữ format cũ vô thời hạn có chi phí:

- AS phải tiếp tục duy trì issuance/introspection policy và client credentials.
- RS phải duy trì hai validator, hai error paths và nhiều test combinations.
- Cache/introspection infrastructure tiếp tục có attack surface, operational load và secret rotation.
- Client teams không có động lực hoàn tất migration.
- Metrics và incident triage khó phân biệt legacy path với JWT path.
- Một validator cũ có thể trở thành fallback ngoài dự kiến, gây token-confusion.

Retire quá sớm cũng nguy hiểm:

- Client chưa cập nhật sẽ mất quyền truy cập.
- Access token cũ còn hạn có thể bị reject trước drain window.
- Refresh token cũ có thể tiếp tục nhận format cũ do AS grant policy chưa đổi.
- Một RS hoặc gateway chưa migrate có thể bị outage.
- Tắt introspection toàn cục có thể phá các audience vẫn dùng opaque.

**Mục tiêu là giảm complexity có bằng chứng**, không phải tối ưu số lượng endpoint bằng mọi giá.

## 5. Điều kiện tiên quyết: migration JWT phải thực sự hoàn tất ở từng cohort

Trước khi lên lịch retire opaque cho một Client/resource, cần có bằng chứng:

1. JWT issuance được bật cho đúng Client/grant/audience.
2. Tất cả RS liên quan đã triển khai JWT validator tin cậy.
3. RS kiểm signature, algorithm allowlist, issuer, audience, token profile, `exp`/`nbf` và scope.
4. Principal/authority mapping tương đương với opaque flow cũ.
5. Tenant/object authorization và sender-binding không bị bỏ qua.
6. JWKS distribution, cache refresh và signing-key rotation đã được kiểm thử.
7. Revocation model của JWT đã được security owner chấp thuận.
8. Client lưu và gửi đúng access token JWT, không dùng ID token hoặc refresh token.
9. Telemetry có thể phân biệt JWT và opaque traffic.
10. Rollback, drain và support plan được duyệt.

**Một JWT có chữ ký hợp lệ không chứng minh migration parity.** Phải kiểm đúng resource/audience/scope và các negative cases.

## 6. Inventory: tìm tất cả nơi có thể phát hoặc tiêu thụ format cũ

Đừng chỉ tìm trong source code của RS. Opaque token có thể được giữ hoặc chuyển tiếp bởi:

| Consumer/producer | Dấu vết cần kiểm |
| --- | --- |
| Browser/BFF/mobile | Token endpoint response, refresh flow, secure storage, API headers |
| Batch/cron jobs | Secret/config, service account, scheduled jobs |
| API gateway/ingress | Token validation plugins, auth filters, header propagation |
| Service-to-service | Client credentials, downstream token forwarding, token exchange |
| Resource Server | `OpaqueTokenIntrospector`, `BearerTokenAuthenticationFilter`, custom resolver |
| Shared libraries | Security starter, common auth module, cached introspector |
| Observability | Introspection request metrics, AS caller IDs, traces |
| Operations | Secret manager entries, IAM policies, firewall/DNS allowlists |
| Test/automation | Synthetic clients, smoke tests, load tests, support scripts |

Inventory cần **owner, môi trường, audience, grant, last-seen timestamp, traffic volume và migration status**. Một dòng “Client đã migrate” phải có bằng chứng token format thực tế từ telemetry hoặc contract tests.

## 7. Dữ liệu cần thu thập để chứng minh không còn legacy traffic

Đề xuất telemetry bounded:

```text
oauth_rs_authentication_attempts_total{
  resource_server, region, token_profile="opaque|jwt|unknown",
  outcome="accepted|rejected|unavailable"
}

oauth_as_token_issuance_total{
  client_profile, audience_profile, token_profile, result
}

oauth_rs_introspection_http_attempts_total{
  resource_server, region, outcome
}
```

Đây là **metric taxonomy do hệ thống định nghĩa**, không phải metric mặc định của Spring Security hay RFC. Label cần dùng giá trị hữu hạn như `orders-api`, `region-a`, `mobile-orders`; không gắn raw token, subject, email hoặc dynamic tenant ID.

Để chứng minh retire:

- Không có opaque issuance cho cohort sau mốc stop issuance.
- Không có opaque acceptance trên RS sau mốc stop acceptance.
- Không có introspection calls từ RS/gateway trong scope retire.
- Không có refresh flow âm thầm phát lại opaque.
- Không có Client legacy ẩn sau gateway hoặc service account.
- Metrics scrape còn hoạt động; “không có series” không đồng nghĩa traffic bằng zero.

**Dùng synthetic probes và audit log có kiểm soát** để phân biệt “zero traffic thật” với “telemetry bị mất”. Không lưu raw access token để đếm distinct token.

## 8. Xác định token cũ còn sống bao lâu

Với mỗi cohort, cần biết:

- Maximum access-token lifetime mà AS từng phát.
- Thời điểm phát opaque token cuối cùng.
- Clock skew/leeway đã được áp dụng.
- Cache positive TTL ở mọi RS/gateway.
- Revocation propagation và invalidation delay.
- Request retry, queue hoặc job có thể giữ token lâu.
- Token được lưu trong client offline hoặc thiết bị không kết nối thường xuyên.

Một mốc drain bảo thủ có thể được tính:

```text
last_opaque_issuance_at
+ maximum_opaque_access_token_lifetime
+ approved_clock_skew_margin
+ operational_propagation_margin
```

Đây là **ước lượng thời điểm token tự hết hạn**, không phải bằng chứng tất cả token đã vô hiệu. Token có thể đã revoke sớm; cache hoặc replica có thể làm trạng thái cũ tồn tại. Cần kiểm actual policy và synthetic tests.

Nếu AS không có `exp` hoặc không có inventory lifetime đáng tin, không tự đặt một khoảng drain tùy ý rồi gọi là an toàn. Có thể cần **chủ động revoke cohort/grant**, chặn theo issuance cutoff hoặc giữ acceptance thêm trong một cửa sổ được security owner phê duyệt.

## 9. Access token và refresh token: dừng format nào, giữ credential nào?

Một refresh token thường được gửi tới AS token endpoint, không được gửi tới Resource Server. Khi retire opaque **access-token format**, có thể vẫn giữ refresh token nếu:

- AS hỗ trợ refresh grant và có thể phát JWT access token cho đúng Client/audience.
- Refresh token policy, rotation, replay detection và consent không thay đổi ngoài kế hoạch.
- Client xử lý response mới và lưu JWT access token đúng cách.
- Không có refresh endpoint fallback phát opaque cho Client đã migrate.

Ví dụ:

```text
Before:
  refresh_token R1 -> AS /token -> opaque access token O1

After:
  refresh_token R1 -> AS /token -> JWT access token J1
```

**Không đổi refresh token thành JWT access token.** Cũng không gửi refresh token đến API. Nếu cần retire refresh-token grant hoặc session, đó là một thay đổi riêng với blast radius và kế hoạch thu hồi riêng.

## 10. Stop issuance tại Authorization Server

AS nên có policy chọn token profile theo **Client, grant, audience/resource hoặc rollout cohort**. Khi đến thời điểm stop issuance:

1. Chuyển cohort sang JWT issuance đã được kiểm thử.
2. Từ chối hoặc không còn offer opaque format cho cohort đó.
3. Giữ behavior cho các Client/resources chưa migrate.
4. Ghi audit event về policy version và effective timestamp.
5. Alert nếu AS tiếp tục phát opaque cho cohort đã retire.
6. Kiểm refresh grant, client credentials và token exchange paths; không chỉ authorization-code happy path.

**Không dựa vào Client request tự khai `format=jwt` để cấp token nếu chưa có allowlist policy.** Client không được tự chọn một profile mà AS/RS chưa tin cậy.

### Ví dụ policy theo cohort

```yaml
token-issuance:
  profiles:
    orders-web:
      access-token-format: jwt
      audience: https://orders.example.test
      status: active
    billing-legacy:
      access-token-format: opaque
      audience: https://billing.example.test
      status: legacy-allowed
```

Đây là **mẫu cấu hình minh họa**, không phải schema chuẩn OAuth. Policy thật phải được lưu/triển khai theo cơ chế AS và có validation, audit, rollback.

## 11. Stop acceptance tại Resource Server

Stop acceptance là thời điểm RS không còn chấp nhận opaque token cho audience/cohort đã retire. Trước cutoff, RS có thể dual-accept; sau cutoff, route chỉ dùng JWT validator được cấu hình.

Yêu cầu:

- JWT validator luôn kiểm chữ ký, issuer, audience, thời hạn và profile.
- Không fallback từ JWT validation failure sang opaque introspection.
- Không fallback từ opaque token không rõ format sang `permitAll`.
- Token unknown/ambiguous bị reject.
- Các audience còn dùng opaque có validator và endpoint riêng trong thời gian overlap.
- Có test xác nhận opaque token bị từ chối sau cutoff.

**Stop acceptance cần được rollout đồng bộ với Client/AS**, nếu không sẽ tạo cửa sổ mà AS vẫn phát opaque nhưng RS đã reject.

## 12. Thay dual acceptance bằng JWT-only một cách tường minh

Trong overlap, RS có thể dùng hai validator riêng. Khi cohort đã retire opaque, nên thu hẹp cấu hình về **JWT-only** cho resource đó. Không để một `AuthenticationManagerResolver` cũ tiếp tục gọi opaque manager sau cutoff.

Ví dụ filter chain cho một API đã chuyển:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersJwtOnlySecurity {
  @Bean
  SecurityFilterChain ordersApi(
      HttpSecurity http, JwtDecoder ordersJwtDecoder) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(jwt -> jwt.decoder(ordersJwtDecoder)))
        .build();
  }
}
```

Đây là ví dụ cho **stateless Bearer API**; tắt CSRF chỉ phù hợp khi API không dựa trên browser cookies/session. `securityMatcher` chỉ bao phủ `/api/orders/**`; ứng dụng phải có fallback chain bảo vệ URL còn lại. `JwtDecoder` vẫn phải enforce issuer, audience, access-token profile, signature algorithm và thời gian.

**Không chỉ xóa bean `OpaqueTokenIntrospector` mà bỏ quên resolver hoặc chain khác.** Kiểm toàn bộ request routing/filter chain và dependency injection; một chain cũ có thể vẫn match trước JWT-only chain.

## 13. Không fallback khi token cũ bị từ chối

Sau cutoff:

```text
JWT valid + expected issuer/audience + valid exp -> continue authorization
JWT invalid signature/claims                     -> reject
Opaque token                                    -> reject
Unknown/ambiguous token                         -> reject
No token on protected route                     -> authentication entry point
```

**Không triển khai logic kiểu**:

```text
try JWT
if JWT fails:
    call old introspection endpoint
if introspection unavailable:
    trust cached principal forever
```

Một token JWT sai chữ ký không được thử qua legacy path; một opaque token không được “cứu” bằng việc parse claims tự suy đoán. Validator failure là failure, không phải gợi ý chuyển trust boundary.

Khi format cũ đã retire cho một audience, **không duy trì compatibility fallback ẩn** trong gateway, sidecar, shared library hoặc downstream service.

## 14. Error semantics sau cutoff

RS cần trả lỗi rõ và nhất quán:

| Request | Kết quả kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| Không có Bearer token trên protected route | 401 `WWW-Authenticate: Bearer` | Chưa xác thực |
| Opaque token cũ trên JWT-only route | 401 `invalid_token` | Credential format không còn được chấp nhận |
| JWT signature invalid | 401 `invalid_token` | JWT không tin cậy |
| JWT expired | 401 `invalid_token` | Hết hạn |
| JWT đúng nhưng thiếu scope | 403 `insufficient_scope` | Đã xác thực, thiếu quyền |
| JWT đúng scope nhưng sai object/tenant | 403 hoặc 404 theo policy | Business authorization từ chối |
| JWKS/validation dependency unavailable và không có key hợp lệ trong cache | Fail closed, map lỗi dependency theo contract | Không thể xác minh |

Không biến mọi lỗi thành 401 `invalid_token`. Ví dụ, thiếu scope là 403; lỗi JWKS fetch có thể là dependency failure và cần observability riêng. **Không trả stack trace, issuer internals, key details hoặc token value cho Client.**

### Ví dụ response cho opaque legacy token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token", error_description="The access token is not accepted"
Cache-Control: no-store
```

Thông báo công khai nên trung tính; log nội bộ chỉ ghi `token_profile=opaque`, resource, policy version và request ID được bảo vệ, không ghi raw Bearer token.

## 15. Xử lý token opaque còn hạn khi tới cutoff

Có ba lựa chọn chính:

| Lựa chọn | Khi phù hợp | Hệ quả |
| --- | --- | --- |
| **Drain tự nhiên** | Token lifetime ngắn, cohort có thể chờ | Giữ acceptance trong thời gian xác định |
| **Chủ động revoke** | Có yêu cầu security hoặc cutoff bắt buộc | Client phải lấy JWT mới; cần đo propagation |
| **Hard cutoff** | Token cũ phải bị chặn tại mốc đã thông báo | Có thể gây gián đoạn Client còn legacy |

Chọn một phương án theo risk, không để trạng thái “vừa drain vừa có thể accept vô hạn”. Tài liệu rollout phải ghi:

- `last_opaque_issuance_at`.
- `maximum_opaque_lifetime`.
- `acceptance_cutoff_at`.
- `revocation_effective_at` nếu revoke chủ động.
- `clock_skew_margin` và cache/replica propagation budget.
- Cohort nào được miễn hoặc có lịch khác.

**Nếu opaque token bị revoke trước `exp`, RS có thể vẫn có positive cache snapshot trong cửa sổ đã cho phép.** Phải kiểm TTL, invalidation và replica consistency; không suy từ AS revoke response HTTP 200 rằng mọi RS đã dừng accept.

## 16. Revoke theo token, grant, Client hay cohort?

Revocation scope phải phù hợp với mục tiêu:

| Scope | Ví dụ | Rủi ro |
| --- | --- | --- |
| Token-specific | Một opaque access token bị lộ | Cần token identifier/state chính xác |
| Grant/session | Toàn bộ grant của user/device | Có thể ảnh hưởng nhiều tokens |
| Client-wide | Client secret bị compromise | Blast radius rộng |
| Cohort/audience | Retire opaque cho orders | Có thể chặn nhầm Client còn dùng |
| Issuer-wide | Emergency AS incident | Ảnh hưởng nhiều resource/Client |

**Không revoke toàn bộ issuer chỉ để retire một audience** nếu các resource khác vẫn cần token. Dùng phạm vi nhỏ nhất đáp ứng yêu cầu an ninh, nhưng không nhỏ đến mức để lại credential đã biết bị compromise.

Nếu token store không hỗ trợ truy vấn chính xác theo format/cohort, cần một kế hoạch revoke bằng grant/client/time cutoff đã được kiểm chứng. Không tự tạo SQL/script dựa trên giả định schema không được xác nhận.

## 17. Cache cũ: invalidation và TTL cũng phải được retire

Sau stop acceptance, positive introspection cache có thể vẫn chứa metadata:

- Local Caffeine cache trên mỗi RS pod.
- Shared Redis/L2 cache.
- API gateway cache hoặc sidecar auth cache.
- Custom `OpaqueTokenIntrospector` decorator.
- Cache trong thư viện dùng chung.

Khi ngừng opaque path:

1. Chặn đường cấp Authentication từ legacy cache.
2. Invalidate cache namespace thuộc cohort retire.
3. Chờ/đóng in-flight introspection calls.
4. Kiểm không có late loader ghi lại entry sau invalidation.
5. Xóa cache metadata theo retention/privacy policy.
6. Giữ log/metrics cần cho audit theo retention policy, không giữ token raw.

**Xóa cache không thay thế stop acceptance.** Nếu validator vẫn hoạt động, request tiếp theo có thể nạp lại từ AS. Ngược lại, nếu RS đã JWT-only, một cache entry còn sót không được dùng để tạo principal.

## 18. Xử lý in-flight requests tại thời điểm cutoff

Một request có thể đã bắt đầu xác thực bằng opaque token ngay trước cutoff và đang chờ introspection response. Cần định nghĩa:

- Cutoff áp dụng cho **request bắt đầu sau thời điểm T** hay mọi response sau T?
- Request đã authenticate trước T nhưng business transaction commit sau T có được hoàn tất không?
- Có cần drain connection/pod hoặc policy epoch để request cũ không vượt cutoff?
- Job/batch có thể giữ token trong queue rồi chạy sau cutoff không?

Với operation nhạy cảm, có thể gắn **policy epoch/version** vào authentication context và kiểm lại tại điểm commit. Đối với request thông thường, có thể cho request đã bắt đầu trước cutoff hoàn tất theo policy đã duyệt.

**Không giả định deploy config mới đồng thời trên mọi pod.** Rolling deployment tạo thời gian các instance có policy khác nhau. Cần kiểm per-pod version, rollout completion và load balancer drain.

## 19. Gỡ introspection caller credentials theo thứ tự

Sau khi RS không còn gọi introspection trong phạm vi:

1. Xác nhận không còn outbound calls từ mọi pods/regions.
2. Xác nhận gateway/sidecar/shared libraries không còn dùng credential.
3. Disable credential của **đúng RS caller profile** tại AS.
4. Theo dõi caller-rejected alerts để phát hiện consumer còn sót.
5. Xóa secret khỏi secret manager theo retention/change policy.
6. Thu hồi IAM permission, workload identity binding và network allowlist không còn cần.
7. Xóa config/env vars khỏi deployment manifests và CI/CD secrets.

**Không xóa credential trước khi xác nhận owner và consumer**. Nếu một secret dùng chung cho nhiều RS, phải tách credential theo caller trước khi retire một cohort. Credential đã bị compromise cần emergency revoke ngay theo incident procedure, kể cả còn consumer; đó là quyết định incident response khác với routine migration.

## 20. Có nên tắt toàn bộ `/introspect` endpoint?

Chỉ khi **không còn bất kỳ Resource Server hoặc integration nào hợp lệ sử dụng endpoint** trên toàn bộ scope mà endpoint phục vụ.

Trước khi tắt:

- Inventory mọi introspection caller identity.
- Kiểm tra AS metrics và gateway logs đủ thời gian đại diện cho batch/low-frequency traffic.
- Kiểm synthetic probes và monitoring pipeline còn hoạt động.
- Kiểm các audience/client khác có thể vẫn opaque.
- Kiểm token exchange, admin tools, support tools và legacy internal services.
- Có thông báo, owner, deprecation window và rollback plan.

Nếu `billing-api` hoặc một partner resource vẫn cần opaque, **giữ endpoint hoặc tách endpoint/policy theo caller**. Có thể disable một RS client credential hoặc một audience cohort mà không tắt toàn bộ AS introspection service.

## 21. Spring Security: bỏ opaque configuration sau khi cohort đã retire

Ví dụ properties opaque cũ có thể gồm:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
```

Sau khi `orders-api` chuyển JWT-only, xóa cấu hình opaque khỏi profile/deployment **cùng với việc xác minh không còn bean hoặc chain dùng nó**. Đừng chỉ xóa YAML mà để secret ở CI/CD hoặc env.

JWT configuration ví dụ:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
app:
  security:
    expected-audience: https://orders.example.test
```

`issuer-uri` giúp Spring khám phá issuer metadata theo cơ chế hỗ trợ của version; audience vẫn cần validator riêng. Production cần kiểm tra exact issuer, algorithm/profile, JWKS timeout/cache và error handling.

**Không dùng một cấu hình JWT-only cho toàn hệ thống** nếu các service khác vẫn opaque. Tách config theo application/resource và giữ contract độc lập.

## 22. Spring Security: test rằng opaque token thật sự bị từ chối

Sau cutoff, kiểm thử phải đi qua filter chain thật:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersLegacyTokenRetirementTest {

  @Autowired MockMvc mockMvc;

  @Test
  void legacyOpaqueTokenIsRejected() throws Exception {
    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer synthetic-legacy-opaque"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "WWW-Authenticate",
            org.hamcrest.Matchers.containsString("Bearer")));
  }

  @Test
  void validJwtStillWorks() throws Exception {
    // Use a test JWT signed by the test key and accepted by test JWKS/decoder.
    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + validTestJwt()))
        .andExpect(status().isOk());
  }
}
```

Đây là **test skeleton**: `validTestJwt()` cần tạo JWT test hợp lệ với issuer, audience, scope và thời hạn đúng; endpoint/controller phải tồn tại trong ứng dụng. Không dùng `@WithMockUser` hoặc `jwt()` post-processor để khẳng định Bearer filter reject opaque token, vì test post-processor có thể bỏ qua decoder/filter behavior thực.

Thêm assertion:

- Opaque token không gọi introspection stub sau cutoff.
- JWT đúng scope được authorize.
- JWT wrong issuer/audience/expired bị reject.
- JWT đúng signature nhưng thiếu scope bị 403.
- Token format unknown không fallback.
- Controller/service không thực thi khi authentication thất bại.
- Mọi `SecurityFilterChain` và gateway route đều được kiểm.

## 23. Gateway và service-to-service: đừng để legacy path ẩn

Gateway có thể:

- Validate opaque token trước khi forward request.
- Chuyển tiếp nguyên Authorization header tới downstream.
- Cache introspection response.
- Gọi auth sidecar thay vì AS trực tiếp.
- Thực hiện token exchange cho service tiếp theo.

Khi retire:

1. Xác định gateway là enforcement point hay chỉ proxy.
2. Tắt đúng plugin/route opaque validator trong cohort đã migrate.
3. Kiểm downstream nhận JWT đúng audience, không forward JWT orders tới billing.
4. Xóa cache/credentials riêng của gateway sau khi drain.
5. Kiểm sidecar/agent versions và config reload trên tất cả nodes.
6. Test direct-to-service traffic nếu network policy cho phép bypass gateway.

**Không chỉ sửa RS mà quên gateway.** Nếu gateway tiếp tục chấp nhận opaque rồi forward principal headers, một đường legacy trust vẫn tồn tại.

## 24. Token forwarding và audience: ngừng token cũ không được tạo confused deputy

Trong hệ thống nhiều service:

```text
Client -> orders-api (aud=orders)
orders-api -> billing-api
```

`orders-api` không nên chuyển nguyên access token `aud=orders` sang `billing-api` rồi mong billing chấp nhận. Cần token exchange/delegation phù hợp để lấy token `aud=billing`, hoặc service credential riêng theo architecture.

Khi retire opaque:

- Kiểm downstream call graph và token propagation.
- Đổi token exchange để phát JWT cho đúng audience.
- Không mở audience wildcard để giảm lỗi migration.
- Không chấp nhận JWT của orders tại billing chỉ vì cùng issuer/signing key.
- Giữ client identity/subject semantics và delegation chain theo contract.

**Một migration thành công phải giữ audience boundary**, không làm một token mới trở thành bearer credential dùng được cho mọi API.

## 25. Client communication và lịch deprecation

Client owners cần nhận thông tin có thể hành động:

- Cohort/Client ID alias và audience bị ảnh hưởng.
- Ngày AS ngừng phát opaque.
- Ngày RS ngừng chấp nhận opaque.
- Token lifetime/drain window và hành động refresh cần làm.
- JWT profile, issuer, audience, scope và key discovery details.
- Error response dự kiến sau cutoff.
- Cách kiểm tra phiên bản Client và nơi báo lỗi.
- Hạn cuối, owner và escalation path.

Không gửi access token, refresh token, secret hoặc ví dụ credential có thể dùng thật trong email/ticket. Dùng synthetic values.

### Mẫu thông báo kỹ thuật

```text
Subject: Retire opaque access tokens for orders-api

Scope:
  Client cohorts: web-orders, mobile-orders, batch-orders
  Resource: https://orders.example.test

Timeline:
  Stop opaque issuance: <date/time UTC>
  Stop opaque acceptance: <date/time UTC>

Required action:
  Update token handling to use JWT access tokens for the
  orders audience. Continue using refresh tokens only at the
  Authorization Server token endpoint where supported.

Validation:
  Verify issuer, audience, access-token profile and scopes.
  Do not send ID tokens or refresh tokens to the API.

Support:
  <owner/team/channel>
```

Đây là **mẫu nội dung**, các placeholder phải được thay bằng lịch/owner thực trước khi gửi.

## 26. Lộ trình retire theo phase và exit criteria

Một lịch mẫu:

| Phase | Hành động | Exit criteria |
| --- | --- | --- |
| P0 — Inventory | Lập danh sách AS/Client/RS/gateway/grant/audience | Owner và last-seen telemetry đủ |
| P1 — Prepare | JWT contract, keys, validators, client release | Negative/positive contract tests PASS |
| P2 — Stop issuance | AS phát JWT cho cohort, không phát opaque mới | Opaque issuance counter bằng zero; refresh flow đã test |
| P3 — Drain | Tiếp tục chấp nhận opaque cũ trong cửa sổ hữu hạn | Token lifetime, cache/revoke margin đã qua |
| P4 — Stop acceptance | RS/gateway reject opaque trong cohort | Opaque acceptance = zero; JWT SLO ổn |
| P5 — Remove callers | Revoke RS introspection credentials của cohort | Không có caller traffic hợp lệ còn sót |
| P6 — Decommission | Gỡ endpoint/store/infrastructure nếu không còn consumer | Toàn bộ dependents đã xác nhận |

**Không bỏ P3 chỉ vì AS đã ngừng phát opaque.** Client có thể còn token đã cấp và chưa hết hạn. Cũng không kéo P3 vô thời hạn; phải có cutoff được thông báo và owner chịu trách nhiệm.

## 27. Cutoff control: policy version và effective timestamp

Nên biểu diễn cutoff bằng policy rõ ràng, có version và audit:

```yaml
legacy-token-acceptance:
  resource: orders-api
  audience: https://orders.example.test
  accepted-profiles:
    - jwt-access-token
  policy-version: 12
  effective-at: 2027-03-01T00:00:00Z
  owner: identity-platform
```

Đây là **schema minh họa**, không phải cấu hình chuẩn của Spring Security/OAuth. Trong thực tế, policy cần:

- Được kiểm tra trước khi rollout, reject cấu hình mâu thuẫn.
- Có immutable audit record cho version/effective time.
- Được phân phối nhất quán tới RS pods/gateways.
- Có health metric về policy version trên mỗi instance.
- Không lấy `effective-at`, audience hoặc token profile từ Client request.
- Có rollback version được phê duyệt, không tự động nới trust khi config service down.

Với nhiều vùng, đo **policy convergence**: thời gian instance cuối cùng áp version mới. Nếu cutoff yêu cầu thời điểm tuyệt đối, cần quy định hành vi khi một pod chưa nhận policy: drain/remove pod khỏi load balancer hoặc fail closed cho legacy path.

## 28. Cutoff rollout: control plane và data plane

```mermaid
flowchart TD
    A[Approve retirement cohort] --> B[AS stop legacy issuance]
    B --> C[Observe issuance and refresh telemetry]
    C --> D[Wait approved token drain window]
    D --> E[Deploy JWT-only RS policy]
    E --> F[Verify all pods and gateways converged]
    F --> G[Reject legacy opaque tokens]
    G --> H[Disable cohort introspection caller]
    H --> I{Any other opaque consumers?}
    I -->|Yes| J[Keep shared introspection service]
    I -->|No| K[Plan global decommission]
```

**Control plane** là nơi thay đổi policy/issuance; **data plane** là RS/gateway thực thi request. Hai bên phải có effective version, rollout health và alert khi lệch.

Không đánh giá thành công bằng việc config management báo “deploy complete” nếu một pod cũ còn nhận traffic. Cần quan sát instance-level policy version hoặc xác minh bằng probes được định tuyến tới từng instance.

## 29. Điều kiện chứng minh zero legacy traffic

Zero traffic cần được chứng minh qua nhiều nguồn độc lập:

1. **AS issuance:** không phát opaque cho cohort sau stop issuance.
2. **RS authentication:** không còn opaque token attempts/acceptances.
3. **Introspection calls:** không còn outbound calls từ RS/gateway caller profiles đã retire.
4. **Gateway/sidecar:** không còn plugin/cache legacy được invoke.
5. **Client inventory:** mọi Client owner đã xác nhận phiên bản/flow.
6. **Batch schedule:** quan sát ít nhất một chu kỳ của job không chạy thường xuyên.
7. **Synthetic monitoring:** probe legacy path cho kết quả expected reject; probe JWT path thành công.
8. **Telemetry health:** scrape, logs và trace pipeline vẫn nhận dữ liệu.

Một thời gian không có traffic chỉ chứng minh **không thấy traffic trong cửa sổ quan sát**. Nếu Client chỉ hoạt động theo quý, cần owner attestation hoặc chủ động disable/test integration đó.

**Không dùng `sum(rate(metric[5m])) == 0` làm bằng chứng duy nhất.** Counter có thể mất series, pod có thể không scrape, metric label thay đổi hoặc traffic thấp hơn cửa sổ. Dùng `absent`, scrape health, audit và inventory.

## 30. Stop-acceptance canary và hard cutoff

Trước hard cutoff, có thể chạy **shadow reject telemetry**:

- RS nhận opaque token, xác minh theo legacy path nhưng ghi quyết định giả định “would reject”.
- JWT path là đường chính thức cho cohort.
- So sánh số request legacy, owner, route và business impact.
- Shadow mode chỉ được dùng trong giai đoạn đã duyệt; không kéo dài vô hạn.

Sau khi cohort sẵn sàng, áp hard cutoff:

- Opaque token bị reject tại mọi RS instances.
- Gateway không tạo trusted principal từ legacy token.
- Không có fallback sang introspection.
- Client nhận error contract rõ và có hướng dẫn refresh/migrate.
- Metrics phân biệt legacy rejects với JWT invalids.

**Không nên tiếp tục introspect opaque rồi chỉ bỏ qua kết quả** sau hard cutoff nếu không có mục đích shadow được giới hạn. Điều đó vẫn tạo dependency, giữ credential và có thể vô tình cấp Authentication.

## 31. Điều kiện rollback: rollback issuance, acceptance hay toàn bộ migration?

Rollback có thể theo từng lớp:

| Lớp | Rollback action | Điều kiện/rủi ro |
| --- | --- | --- |
| AS issuance | Tạm phát lại opaque cho cohort | Chỉ nếu AS policy, token store và security review cho phép |
| RS acceptance | Tạm mở lại opaque validator | Chỉ khi introspection còn healthy và credentials hợp lệ |
| Client release | Rollback Client version | Có thể cần refresh lại access token |
| JWKS/signing | Giữ hoặc đổi key theo incident | Không xóa key nếu JWT còn hạn, trừ key compromise |
| Introspection infra | Giữ service trong rollback window | Không retire trước khi approval |

Rollback không có nghĩa **accept bất kỳ token nào**. Mọi format vẫn phải được xác minh bằng validator đúng, đúng issuer/audience và đúng expiry.

### Rollback triggers minh họa

- JWT invalid rate vượt threshold sau deploy do profile/claim incompatibility.
- JWKS distribution/key rotation chưa hội tụ.
- Client cohort không thể refresh JWT.
- Scope/authority parity regression hoặc wrong-audience acceptance.
- Revocation behavior vi phạm SLO đã duyệt.
- Một RS/gateway consumer hợp lệ bị bỏ sót.

**Không rollback chỉ vì legacy traffic tăng** mà chưa hiểu nguồn; có thể là token giả/scan. Điều tra và phân biệt legitimate legacy Client với traffic không tin cậy.

## 32. Rollback runbook: khôi phục có giới hạn

1. Dừng mở rộng cohort và stop-issuance rollout tiếp theo.
2. Xác định regression là issuance, Client, JWT validation, JWKS, revocation hay RS routing.
3. Nếu cần rollback, mở lại opaque issuance/acceptance **chỉ cho cohort cụ thể** và có expiry date.
4. Xác nhận introspection endpoint, caller credentials, TLS và AS capacity còn hoạt động.
5. Giữ JWT validator cho JWT đã phát còn hạn; không xóa public key một cách tùy tiện.
6. Không mở validator fallback chung cho token unknown.
7. Kiểm lại issuer/audience/scope/object authorization và revoked-token tests.
8. Theo dõi AS QPS, caller rejection, cache hit/miss, RS p95/p99 và error rates.
9. Thông báo đúng Client owners; không yêu cầu mọi user logout nếu lỗi chỉ thuộc một cohort.
10. Ghi thời điểm, policy version, scope rollback và điều kiện quay lại migration.

Nếu rollback vì **signing private-key compromise**, xử lý theo emergency key response. Không mở lại một trust path bị compromise chỉ để khôi phục availability.

## 33. Decommission introspection service: dependency graph trước khi xóa

Một endpoint có thể được chia sẻ bởi nhiều nhóm. Trước khi gỡ, vẽ dependency:

```mermaid
flowchart LR
    O[orders-api] --> I[AS introspection]
    B[billing-api] --> I
    G[legacy gateway] --> I
    P[partner integration] --> I
    S[support tool] --> I
    I --> T[(Token state store)]
    I --> M[Metrics and audit]
```

Sau khi orders migrate, chỉ `orders-api` được rút khỏi graph. `billing-api`, partner hoặc support tool vẫn có thể cần endpoint. **Không xóa shared dependency vì một consumer đã hoàn tất migration.**

Decommission theo thứ tự:

1. Xác nhận consumer graph và owner.
2. Disable issuance/acceptance theo cohort.
3. Drain token và revoke/retire credentials theo scope.
4. Tắt caller-specific routes/policies.
5. Quan sát no-traffic trong cửa sổ đại diện.
6. Backup/audit token-state theo retention/legal policy.
7. Gỡ app instances, endpoint routes, secrets, IAM, network rules.
8. Chỉ xóa database/cache schema khi mọi consumer và retention obligations đã hết.
9. Cập nhật runbooks, dashboards, inventory và disaster recovery docs.

**Không xóa token database hoặc audit records chỉ vì introspection endpoint không còn traffic.** Data retention và legal/security investigation là quyết định riêng.

## 34. Secret, IAM, network và data cleanup

Sau retire:

- Thu hồi RS introspection client secrets hoặc private-key credentials theo đúng caller.
- Xóa secret khỏi secret manager, CI variables, Kubernetes Secrets và deployment manifests theo policy.
- Thu hồi IAM permissions chỉ dùng cho legacy introspection.
- Gỡ network egress/ingress allowlists không còn cần.
- Xóa DNS/service discovery entries nếu endpoint đã decommission toàn cục.
- Xóa cache namespace và metadata theo retention policy.
- Giữ audit logs cần thiết; áp dụng access control/retention.
- Xoay các credentials khác nếu secret cũ từng được dùng chung.

**Không xóa shared credentials còn dùng bởi service khác.** Tách caller identity trước, rồi retire từng credential riêng. Nếu có bằng chứng secret bị lộ, incident response có thể yêu cầu revoke ngay và xử lý downtime tương ứng.

## 35. Audit và privacy trong giai đoạn retire

Audit record tối thiểu nên cho biết:

```json
{
  "event": "legacy_token_profile_retired",
  "resource_server": "orders-api",
  "audience_profile": "orders",
  "policy_version": 12,
  "effective_at": "2027-03-01T00:00:00Z",
  "change_id": "CHG-EXAMPLE-1042",
  "approved_owner": "identity-platform",
  "result": "completed"
}
```

Đây là **schema audit minh họa**, không phải chuẩn OAuth. Audit cần có timestamp đáng tin, actor/change ID, phạm vi và policy version. Không đưa raw access token, refresh token, Client secret, private key hoặc PII không cần thiết vào audit event.

Trong incident support, dùng synthetic token identifiers hoặc request IDs có access controls. Hash/HMAC token vẫn có thể là dữ liệu liên kết được; chỉ lưu nếu có mục đích, key protection và retention được duyệt.

## 36. Observability sau cutoff: chứng minh format cũ bị chặn

Các metric gợi ý (tên do ứng dụng định nghĩa):

```text
oauth_rs_authentication_attempts_total{
  resource_server, region, token_profile, outcome
}

oauth_rs_legacy_token_rejections_total{
  resource_server, region, reason_class
}

oauth_rs_introspection_http_attempts_total{
  resource_server, region, caller_profile, outcome
}

oauth_as_token_issuance_total{
  client_profile, audience_profile, token_profile, result
}

oauth_rs_policy_version{resource_server, region, pod, version}
```

**Không gắn raw token, subject, email, session ID, refresh token hoặc Client secret vào labels.** Pod và version có thể có cardinality hữu hạn theo deployment; nếu cluster quá lớn, dùng aggregation phù hợp và giữ diagnostic detail trong protected inventory.

Dashboard nên có:

| Panel | Câu hỏi |
| --- | --- |
| Opaque issuance by cohort | AS có còn phát format cũ sau cutoff không? |
| Opaque acceptance/rejection | RS còn nhận hoặc còn thấy token cũ ở đâu? |
| Introspection calls by caller | Consumer nào còn gọi AS? |
| JWT accepted/invalid by reason | Format đích có đang hoạt động đúng không? |
| Policy version convergence | Pod/gateway nào chưa áp cutoff? |
| JWKS fetch/unknown kid | JWT trust distribution có ổn không? |
| Client refresh outcomes | Client có lấy JWT mới thành công không? |
| Revocation/security canaries | Token revoked/expired có bị chấp nhận không? |
| Telemetry freshness | Zero traffic có phải do mất metrics không? |

**Legacy rejection spike sau cutoff không nhất thiết là outage**: có thể là Client cũ hoặc scan. Phân loại theo trusted Client profile/route/source context, không cho raw user input tự khai danh tính.

## 37. Runbook: opaque token vẫn xuất hiện sau stop issuance

Khi AS metric cho thấy opaque issuance tăng sau cutoff:

1. Xác định cohort, Client profile, grant type, audience, region và policy version.
2. Kiểm token issuance route: authorization code, refresh token, client credentials, token exchange và custom grants.
3. Xác định AS node nào đang dùng policy cũ hoặc cache config chưa reload.
4. Kiểm Client profile có bị map nhầm sang legacy cohort.
5. Kiểm có AS replica/region không đồng bộ policy.
6. Tạm dừng issuance cho đúng Client/cohort nếu cần; không disable issuer toàn cục khi các resource khác còn opaque.
7. Chuyển Client sang JWT issuance theo contract và kiểm refresh flow.
8. Audit policy version/effective time và xác nhận counter trở về zero.

**Không xóa token store hoặc revoke tất cả grants chỉ vì thấy issuance bất thường.** Trước hết phân loại lỗi config, consumer hợp lệ hay abuse; nếu có credential compromise, áp incident response.

## 38. Runbook: legacy opaque traffic sau hard cutoff

Khi RS nhận opaque token sau cutoff:

1. Xác định RS, route, pod, region, gateway và policy version.
2. Phân biệt legitimate legacy Client với token scan/unknown traffic bằng caller inventory.
3. Kiểm Client release và token refresh path; có thể Client giữ access token cũ trong secure storage.
4. Kiểm gateway/sidecar có forward hoặc cache token cũ.
5. Kiểm batch job/cron/partner có chu kỳ dài hơn cửa sổ quan sát.
6. Xác nhận RS thực sự JWT-only; không còn opaque manager/resolver/fallback.
7. Giữ reject behavior sau cutoff; hướng dẫn Client lấy JWT đúng audience nếu đó là consumer hợp lệ.
8. Không bật lại introspection toàn cục để xử lý một Client legacy.
9. Nếu cần rollback, mở lại theo cohort có owner, expiry và security approval.
10. Ghi root cause và thêm inventory/test để consumer không tái xuất hiện.

**Không tự động trả 401 cho mọi legacy request mà không có hỗ trợ Client**, nhưng cũng không accept token cũ sau hard cutoff chỉ để giảm ticket.

## 39. Ma trận 50 tình huống kiểm thử retire format cũ

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| R01 | AS phát JWT cho cohort mới | JWT issuance counter tăng |
| R02 | AS nhận refresh token cũ của cohort migrated | Chỉ phát JWT theo policy |
| R03 | AS nhận refresh token của cohort chưa migrate | Behavior legacy còn được phép |
| R04 | Client credentials grant migrated | JWT audience/scope đúng |
| R05 | Token exchange migrated | JWT downstream audience đúng |
| R06 | AS thử phát opaque sau stop issuance | Bị policy từ chối/không phát |
| R07 | AS replica dùng config cũ | Policy convergence alert |
| R08 | Opaque token còn hạn trong drain window | Được xử lý theo lịch đã công bố |
| R09 | Opaque token revoked trước exp | Không được accept vượt revoke budget |
| R10 | Opaque token sau hard cutoff | 401 invalid_token |
| R11 | JWT hợp lệ sau cutoff | Được xác minh và authorize |
| R12 | JWT signature invalid | Reject, không fallback |
| R13 | JWT wrong issuer | Reject |
| R14 | JWT wrong audience | Reject |
| R15 | JWT expired | Reject |
| R16 | JWT nbf ở tương lai ngoài leeway | Reject |
| R17 | JWT thiếu scope | 403 |
| R18 | JWT sai tenant/object owner | Business deny |
| R19 | Unknown token format | Reject |
| R20 | Opaque có dấu chấm | Không được auto-classify là JWT hợp lệ |
| R21 | JWT signature fail | Không thử opaque introspection |
| R22 | JWT unknown kid | Bounded JWKS refresh rồi reject nếu không có key |
| R23 | JWKS endpoint timeout, cached trusted key còn hợp lệ | Behavior theo key policy |
| R24 | JWKS endpoint timeout, unknown key | Fail closed |
| R25 | JWT ID token gửi tới API | Reject access-token profile |
| R26 | Refresh token gửi tới RS | Reject |
| R27 | Client gửi ID token thay access token | Reject |
| R28 | Gateway còn opaque validator | Cutoff test fail |
| R29 | Sidecar cache còn principal legacy | Không được tạo Authentication |
| R30 | Một pod chưa áp policy version mới | Bị drain khỏi traffic hoặc fail closed |
| R31 | In-flight introspection response đến sau cutoff | Không cấp quyền nếu request nằm ngoài policy |
| R32 | Batch job chỉ chạy mỗi quý | Inventory/owner xác nhận trước decommission |
| R33 | Partner integration còn opaque | Không tắt shared introspection |
| R34 | Billing audience vẫn opaque | Billing path vẫn hoạt động |
| R35 | Orders opaque client credential bị revoke | Orders không gọi introspection được nữa |
| R36 | Shared credential còn dùng bởi billing | Không xóa credential dùng chung |
| R37 | Stop issuance nhưng opaque token cũ chưa exp | Acceptance theo drain/cutoff plan |
| R38 | Hard cutoff trên tất cả orders pods | Opaque bị reject nhất quán |
| R39 | Metrics scrape bị down | Không kết luận zero legacy traffic |
| R40 | Không có metric series | Trigger telemetry health/absence check |
| R41 | Legacy rejection spike do old mobile app | Alert đúng owner, token vẫn bị reject |
| R42 | Legacy rejection spike do scanner | Security telemetry, không mở fallback |
| R43 | Rollback mở lại opaque cho cohort riêng | Issuance/acceptance có expiry/owner |
| R44 | Rollback sau signing key compromise | Không trust lại key bị compromise |
| R45 | Opaque introspection endpoint tắt nhưng billing dùng | Test phát hiện outage, decommission gate fail |
| R46 | Không còn consumers nào gọi introspection | Có thể lên lịch global decommission |
| R47 | Audit log có raw token | Privacy/security test fail |
| R48 | Secret xóa khỏi một pod nhưng còn CI secret | Cleanup gate fail |
| R49 | JWT/opaque principal scope mapping khác nhau | Parity test fail |
| R50 | Retire complete nhưng old token vẫn được chấp nhận | Critical security failure |

Ma trận phải được chia thành unit, integration, AS contract, Client/gateway, multi-region, deployment và operational drills. Những phần không tồn tại trong topology phải ghi **NOT APPLICABLE** có lý do, không giả vờ đã kiểm thử.

## 40. Checklist production, anti-pattern và ghi nhớ

### Checklist trước hard cutoff

| Hạng mục | Bằng chứng PASS |
| --- | --- |
| Cohort/issuer/audience/grant được xác định? | Inventory có owner |
| AS đã stop opaque issuance? | Issuance telemetry + negative tests |
| Refresh grant phát JWT cho đúng Client? | Client/AS integration tests |
| Tất cả RS/gateway đã hỗ trợ JWT? | Deployment inventory + contract tests |
| JWT signature/iss/aud/exp/scope được kiểm? | Positive/negative vectors |
| Revocation strategy được duyệt? | Security signoff + E2E probe |
| Opaque token cũ có drain/cutoff plan? | Timestamp/lifetime/clock/cache budget |
| Policy version đã hội tụ? | Instance-level version telemetry |
| Opaque acceptance bị reject sau cutoff? | Real Bearer filter tests |
| Không còn validator fallback? | Code/config scan + negative tests |
| Client owners đã thông báo? | Acknowledgement/support plan |
| Gateway/sidecar/batch/partner đã inventory? | Consumer graph |
| Introspection credentials được retire đúng scope? | IAM/secret audit |
| Shared endpoint còn consumer khác? | Dependency graph |
| Metrics/logs không lộ credentials? | Redaction/security scan |
| Rollback có giới hạn và expiry? | Approved runbook |
| Decommission giữ audit/data retention? | Data owner signoff |

### 20 anti-pattern cần tránh

1. **Stop issuance đồng nghĩa token cũ lập tức invalid.** Sai; token có thể còn hạn.
2. **Zero traffic 5 phút chứng minh không còn Client.** Sai; batch/partner có chu kỳ dài.
3. **Tắt introspection khi orders đã migrate.** Sai nếu billing/partner còn dùng.
4. **Xóa refresh token vì retire access-token format.** Hai credential có vai trò khác.
5. **Hard cutoff không thông báo Client.** Dễ gây outage tránh được.
6. **Chỉ đổi AS, không đổi RS.** RS có thể vẫn chỉ hiểu opaque.
7. **Chỉ đổi RS, để AS tiếp tục phát opaque.** Client mới có thể tiếp tục nhận format cũ.
8. **Giữ fallback JWT-fail → opaque.** Tạo token-confusion và trust bypass.
9. **Đếm dấu chấm để cấp trust cho JWT.** Cú pháp không xác minh chữ ký.
10. **Mở audience wildcard để Client cũ chạy.** Mở rộng blast radius.
11. **Tắt introspection toàn cục thay vì theo caller/audience.** Phá các resource chưa migrate.
12. **Xóa shared RS secret khi service khác còn dùng.** Gây outage ngoài scope.
13. **Xóa cache nhưng để validator cũ hoạt động.** Cache sẽ được nạp lại.
14. **Chỉ xóa YAML config mà quên CI/CD/secret manager.** Credential còn tồn tại.
15. **Không kiểm policy convergence trên từng pod.** Một instance cũ vẫn accept.
16. **Không xử lý in-flight requests và queued jobs.** Request cũ có thể vượt cutoff.
17. **Rollback bằng accept-all.** Làm mất authentication boundary.
18. **Xóa JWKS key ngay khi ngừng opaque.** Không liên quan và có thể phá JWT còn hạn.
19. **Xóa token database/audit khi endpoint không còn traffic.** Vi phạm retention/investigation needs.
20. **Đánh dấu migration complete chỉ vì JWT traffic tăng.** Cần proof zero legacy issuance/acceptance và dependency cleanup.

### Ghi nhớ

**Ngừng format opaque access token cũ** là quy trình retire có kiểm soát, không phải thao tác xóa một endpoint. Tách bốn mốc **stop issuance, stop acceptance, revoke và decommission**; xác định đúng **Client, grant, issuer, audience và Resource Server**. Trước hard cutoff, chứng minh JWT contract, signature/issuer/audience/expiry/scope, revocation strategy, JWKS rotation và authorization parity đã đạt. Dừng phát opaque trước, drain hoặc revoke token cũ theo lifetime/cache/clock budget, rồi triển khai JWT-only policy và reject legacy token không fallback. Quan sát mọi pod, gateway, sidecar, batch và partner; retire đúng introspection caller credentials và chỉ tắt shared endpoint khi không còn consumer. Rollback phải giới hạn theo cohort, giữ security validation và có expiry. **Migration chỉ thực sự hoàn tất khi không còn legacy issuance/acceptance trong phạm vi, mọi token cũ đã được xử lý theo policy và hạ tầng cũ được gỡ mà không ảnh hưởng resource khác.**
