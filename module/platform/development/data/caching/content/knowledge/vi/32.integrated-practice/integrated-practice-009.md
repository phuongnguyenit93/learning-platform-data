# Thiết kế HTTP cache an toàn cho phản hồi cá nhân hóa

> **Chương:** Thực hành tổng hợp  
> **Module:** DATA_CACHING  
> **Đề bài:** Thiết kế HTTP cache an toàn cho phản hồi cá nhân hóa

Bài thực hành này xây dựng một thiết kế đầu-cuối cho ứng dụng web/API có cả nội dung công khai và nội dung cá nhân hóa. Mục tiêu là giảm độ trễ và tải nguồn dữ liệu bằng cache đúng tầng, đồng thời bảo đảm phản hồi của người dùng này không bị phục vụ cho người dùng khác, dữ liệu không vượt tenant, quyền bị thu hồi có hiệu lực theo hợp đồng và cache vẫn nằm trong giới hạn dung lượng/tải nguồn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt browser/private cache, shared proxy cache, CDN/edge cache và application cache.
2. Chọn đúng semantics của Cache-Control: public, private, no-store, no-cache, max-age, s-maxage và must-revalidate.
3. Hiểu Vary, ETag, Last-Modified, If-None-Match và 304 trong bối cảnh nhiều người dùng.
4. Nhận diện vì sao cùng một URL có thể tạo ra representation khác nhau theo user, tenant, role, locale, currency hoặc feature flag.
5. Thiết kế cache key và authorization boundary cho nội dung cá nhân hóa.
6. Tách public page shell/fragments khỏi private data.
7. Dùng Spring Boot/Spring Cache để đặt HTTP headers và cache nội bộ an toàn.
8. Kiểm tra reverse proxy/CDN rules, cache status và các đường bypass.
9. Xây integration tests phát hiện cross-user, cross-tenant và stale-permission leakage.
10. Tính hit ratio, memory, source QPS và freshness budget khi bật cache.
11. Vận hành purge, invalidation, logout/revoke, rollout và incident response.

## 1. Bài toán: một URL, nhiều representation

Giả sử một ứng dụng bán hàng có endpoint:

```http
GET /api/account/summary
```

Người dùng A nhận:

```json
{
  "displayName": "An",
  "tenant": "north",
  "membership": "GOLD",
  "openOrders": 2
}
```

Người dùng B gọi cùng URL nhưng phải nhận dữ liệu khác:

```json
{
  "displayName": "Binh",
  "tenant": "south",
  "membership": "BASIC",
  "openOrders": 0
}
```

Nếu CDN hoặc reverse proxy cache response chỉ theo path /api/account/summary, request của B có thể nhận body của A. Đây là rò dữ liệu giữa người dùng, không phải một lỗi hit ratio.

Cùng một URL có thể phụ thuộc vào:

- Authenticated subject/user.
- Tenant hoặc organization.
- Role, entitlement, policy generation.
- Locale, timezone, currency.
- Subscription plan hoặc feature flags.
- Device/client capability.
- Request headers như Accept, Accept-Language.
- Cookie/session state.
- Source revision và thời điểm dữ liệu được tạo.

Một HTTP cache chỉ an toàn khi mọi yếu tố làm thay đổi representation được xử lý đúng trong cache policy/key, hoặc response được loại khỏi shared caching.

## 2. Kết quả mong đợi của bài thực hành

Thiết kế cần phục vụ bốn nhóm nội dung:

| Nhóm | Ví dụ | Cache policy mặc định |
| --- | --- | --- |
| Public immutable/static | Logo, versioned JS/CSS, public image | Có thể shared-cache dài |
| Public dynamic | Danh mục sản phẩm, trang landing | Shared-cache với TTL/validator có kiểm soát |
| Personalized, low sensitivity | Dashboard widget theo user | Private cache hoặc internal scoped cache theo contract |
| Sensitive/private | Hồ sơ, đơn hàng, billing, quyền | Thường no-store ở HTTP; internal cache phải có authz/revision guards |

Không nên chọn policy chỉ dựa trên việc endpoint có đăng nhập hay không. Một trang có shell công khai và một widget riêng tư cần tách representation nếu muốn tận dụng CDN mà không cache nhầm dữ liệu cá nhân.

## 3. Mô hình các tầng cache HTTP và application

```mermaid
flowchart LR
    B["Browser / private cache"] --> E["CDN / edge shared cache"]
    E --> P["Reverse proxy / gateway"]
    P --> A["Spring Boot API"]
    A --> L["Caffeine L1"]
    A --> R["Redis L2"]
    L --> S["Authoritative source"]
    R --> S
    A --> S
```

Mỗi tầng có semantics và quyền khác nhau:

- **Browser cache:** gắn với profile/browser trên thiết bị; có thể tồn tại sau logout hoặc được dùng chung trên thiết bị.
- **Shared proxy/CDN:** có thể phục vụ cùng object cho nhiều users; phải có public representation hoặc cache partition được thiết kế và kiểm chứng rõ.
- **Reverse proxy/gateway:** có thể có cache rules riêng, bỏ qua hoặc ghi đè headers nếu cấu hình sai.
- **Application cache:** do code kiểm soát key/value/authorization; Caffeine process-local, Redis dùng chung giữa instances.
- **Source:** DB/service có thẩm quyền; cache HIT không tự chứng minh quyền hiện tại hoặc source revision mới nhất.

**Cache-Control bảo vệ HTTP caches tuân thủ semantics của nó; nó không tự cấu hình mọi CDN/proxy hay application cache.** Cần kiểm cả headers lẫn provider configuration.

## 4. Shared cache và private cache khác nhau ở đâu?

**Private cache** được dành cho một user agent/client riêng, ví dụ browser cache của một profile. Directive private ngăn compliant shared caches lưu response đó, nhưng browser vẫn có thể lưu trên thiết bị.

**Shared cache** được dùng bởi nhiều users/requests, ví dụ CDN, reverse proxy hoặc corporate proxy. Nếu representation phụ thuộc người dùng, shared cache phải bypass hoặc có một partitioning design được kiểm chứng rất chặt.

Ví dụ:

```http
Cache-Control: private, max-age=60
```

Browser có thể giữ response tối đa 60 giây. CDN compliant không được lưu response như shared representation. Nhưng nếu thiết bị dùng chung, nội dung vẫn có thể còn trong browser cache; nếu quyền bị revoke trong 60 giây, user có thể thấy nội dung cũ theo policy này.

Với dữ liệu nhạy cảm, dùng:

```http
Cache-Control: private, no-store
```

No-store yêu cầu caches không lưu response. Nó là lựa chọn mạnh cho dữ liệu nhạy cảm, nhưng không thể xóa bản sao mà người dùng đã chụp, copy, export hoặc lưu ngoài HTTP cache.

## 5. Phân biệt no-store, no-cache và private

Các directive tên gần nhau nhưng ý nghĩa khác:

| Directive | Ý nghĩa thực tế |
| --- | --- |
| private | Response dành cho private cache; compliant shared cache không được lưu |
| public | Cho phép shared caching nếu các điều kiện khác phù hợp |
| no-store | Cache không được lưu response |
| no-cache | Có thể lưu, nhưng phải revalidate trước khi reuse |
| max-age=N | Freshness lifetime cho private cache theo giây |
| s-maxage=N | Freshness lifetime cho shared cache; ưu tiên hơn max-age ở shared cache |
| must-revalidate | Khi stale, phải revalidate trước khi reuse |
| proxy-revalidate | Yêu cầu shared caches revalidate khi stale |
| stale-while-revalidate | Cho phép phục vụ stale trong cửa sổ được chỉ định trong khi revalidate nền |
| stale-if-error | Có thể phục vụ stale khi gặp lỗi trong giới hạn directive |

Các điểm dễ nhầm:

- no-cache **không** có nghĩa là không lưu.
- private **không** có nghĩa là dữ liệu được mã hóa hoặc an toàn trên thiết bị.
- max-age=0 làm response stale ngay, nhưng không tự cấm lưu.
- no-store không thu hồi dữ liệu đã được client nhìn thấy.
- public trên response có chứa dữ liệu user-specific là nguy hiểm nếu không có một mô hình partitioned cache được thiết kế riêng.

## 6. Chọn policy theo độ nhạy và freshness

Một baseline thực dụng:

| Representation | Header gợi ý | Ghi chú |
| --- | --- | --- |
| Versioned public assets | public, max-age=31536000, immutable | Chỉ khi URL đổi theo content/version |
| Public catalog | public, max-age=30, s-maxage=120, stale-while-revalidate=30 | TTL ví dụ; cần freshness contract |
| Public dynamic cần revalidate | public, no-cache hoặc max-age thấp | Có thể cache nhưng revalidate |
| Personalized, có thể lưu browser ngắn | private, max-age=30, must-revalidate | Chỉ khi stale 30s chấp nhận được |
| Personalized cần revalidate mỗi lần | private, no-cache | Có thể lưu local nhưng phải revalidate |
| Sensitive account/order/billing | private, no-store | Tránh lưu ở HTTP caches |
| Authz decision | Thường không cache qua HTTP | Kiểm tra quyền hiện tại |

Các con số chỉ là ví dụ để bắt đầu thảo luận. Phải dựa trên business freshness, quyền riêng tư, thiết bị dùng chung, CDN configuration và cách client logout.

## 7. Threat model: điều gì có thể bị lộ?

Thiết kế phải xem xét ít nhất:

1. **Cross-user leakage:** response của A được phục vụ cho B.
2. **Cross-tenant leakage:** dữ liệu tenant north sang tenant south.
3. **Privilege escalation/stale authorization:** cached response còn quyền cũ sau revoke.
4. **Shared-device exposure:** browser cache còn dữ liệu sau logout.
5. **Cache poisoning:** attacker làm cache lưu representation sai bằng header/query variation.
6. **Validator leakage:** ETag/304 cho phép suy luận representation hoặc reuse body sai.
7. **Cookie variation bug:** CDN bỏ qua cookie làm key trong khi origin cá nhân hóa theo cookie.
8. **Authorization bypass:** cache HIT trả body trước khi middleware kiểm tra quyền.
9. **Stale private data:** stale-while-revalidate/stale-if-error phục vụ nội dung riêng tư sau khi policy đổi.
10. **Unbounded cardinality:** key chứa mọi cookie/header tạo hàng triệu variants, gây memory pressure.
11. **Negative response leakage:** 404/403 cache từ user này che kết quả hợp lệ của user khác.
12. **Logout/revocation race:** token/session bị thu hồi nhưng cached response hoặc 304 vẫn được dùng.

Không phải mọi threat đều giải quyết bằng một header. Cần phân chia responsibility giữa authentication, authorization, cache policy, cache key, gateway và origin.

## 8. Quy tắc mặc định cho response cá nhân hóa

Một response có body phụ thuộc user hoặc tenant nên **bypass shared cache theo mặc định**. Với HTTP, baseline an toàn:

```http
Cache-Control: private, no-store
```

Khi business muốn browser revalidate hoặc lưu ngắn, có thể chọn private policy khác sau khi xác định:

- Data classification.
- Thiết bị có thể dùng chung không?
- Logout có xóa cache hay không?
- Permission revoke có cần hiệu lực ngay không?
- Client có thể hoạt động offline không?
- Có ETag/304 và authorization check đúng không?
- Browser/service worker có cache riêng không?

**Không đổi từ no-store sang public chỉ để tăng CDN hit ratio.** Hãy tách public representation khỏi personalized representation trước.

## 9. Public page shell và private data: cách tách an toàn

Một trang dashboard có thể chia:

```text
Public shell:
  HTML layout, logo, navigation frame, static JS/CSS

Private data:
  account name, open orders, billing status, personal recommendations
```

Cách triển khai:

1. Cache public shell hoặc assets trên CDN.
2. Tải private data qua endpoint riêng với private, no-store hoặc private revalidation theo policy.
3. Không serialize private data vào HTML shell nếu shell được shared-cache.
4. Nếu server-side render trộn private fields vào HTML, toàn bộ HTML response phải theo private policy.
5. Kiểm service worker không lưu API private response vào Cache Storage.
6. Kiểm browser prefetch/prerender không tạo representation sai.
7. Nếu dùng ESI/SSI/edge includes, mỗi fragment phải có policy độc lập và CDN phải thực thi đúng; không giả định fragment private tự an toàn.

Đây là cách giữ CDN hit ratio cho phần công khai mà không đưa dữ liệu user vào shared object.

## 10. Vary: chọn representation theo request headers

Vary cho biết response thay đổi theo request header nào. Ví dụ public representation theo ngôn ngữ:

```http
Vary: Accept-Language
Cache-Control: public, max-age=60
```

Shared cache có thể tạo variants theo Accept-Language. Nhưng Vary không phải authorization mechanism.

Các lưu ý:

- Chỉ vary theo header thực sự làm thay đổi representation.
- Vary: Cookie có thể tạo cardinality lớn và làm cache hit giảm mạnh.
- Vary: Authorization không tự bảo đảm CDN/proxy partitioning an toàn; cần provider behavior được kiểm thử và origin authz vẫn phải chạy.
- Không dùng Vary: * như cách “sửa” một thiết kế cache sai.
- Header canonicalization/casing/normalization phải phù hợp với cache implementation.
- Nếu response phụ thuộc query parameters, CDN cache key phải xử lý query đúng.
- Không bỏ qua locale/currency/tenant nếu chúng làm thay đổi nội dung.

Với personalized response, lựa chọn mặc định vẫn là bypass shared cache; không cố biến mọi user dimension thành Vary.

## 11. Cookie và Authorization header không phải cache key an toàn mặc định

Origin có thể cá nhân hóa theo session cookie:

```http
Cookie: SESSION=opaque-session-token
```

Hoặc bearer token:

```http
Authorization: Bearer <access-token>
```

Không giả định CDN tự động đưa toàn bộ Cookie/Authorization vào cache key. Nhiều provider có rule riêng; một số có thể bỏ qua, normalize hoặc chỉ forward mà không vary. Cần đọc đúng cấu hình provider và test bằng hai principals.

Ngay cả khi cache key chứa token:

- Token rotation tạo cardinality cao.
- Token có thể lộ qua logs/metrics/keyspace.
- Token scope/audience/expiry có thể đổi.
- Cache HIT không chứng minh token còn hiệu lực.
- Revoke/logout không tự purge mọi key liên quan.

Nếu cần server-side cache cho personalized data, dùng stable opaque subject/tenant references và policy generation, không dùng raw bearer token làm key.

## 12. Quyết định kiến trúc cho từng endpoint

Trước khi triển khai, điền một contract:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Representation | Body gồm fields nào? |
| Data class | Public, internal, personal, sensitive? |
| Principal dependency | Có phụ thuộc user/tenant/role không? |
| Freshness | Stale tối đa bao lâu? |
| Authorization | Kiểm ở gateway, service hay cả hai? |
| HTTP cache | Browser/private/shared/CDN được lưu không? |
| Application cache | Có Caffeine/Redis internal cache không? |
| Key dimensions | Tenant, subject, locale, currency, policy revision? |
| Validators | ETag/Last-Modified có safe scope không? |
| Invalidation | CREATE/UPDATE/DELETE/role change/logout? |
| Error semantics | 404/403/429/5xx có cache không? |
| Verification | Test nào chứng minh A không thấy data B? |

Một endpoint chỉ được bật shared caching khi contract chứng minh response là public hoặc partitioning model an toàn, và integration tests xác nhận provider behavior.


## 13. ETag không phải authorization token

ETag là validator đại diện cho một version của representation. Client có thể gửi:

```http
GET /api/account/summary
If-None-Match: "summary-v42"
```

Origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "summary-v42"
Cache-Control: private, no-cache
```

304 không có response body; browser/proxy kết hợp metadata mới với body đã lưu trước đó. Nếu ETag hoặc cache entry bị chia sẻ sai giữa users, người dùng có thể reuse body của người khác.

ETag cần được tạo trong đúng representation scope:

- Nếu body phụ thuộc user, validator không được làm cache của user khác reuse body.
- Nếu body phụ thuộc tenant/role/policy, thay đổi các dimension đó phải làm validator đổi hoặc response phải bypass shared caching.
- Nếu ETag được tạo từ source revision đơn lẻ nhưng các users nhận fields khác nhau, cùng revision có thể tạo cùng ETag cho body khác nhau.
- Không coi ETag khó đoán là biện pháp bảo mật.
- Không đưa PII hoặc raw user ID vào ETag dạng dễ suy luận.

Một lựa chọn cho private response là ETag opaque được tính từ canonical representation bytes và scope version, nhưng vẫn phải xác thực user trước khi trả 304.

## 14. If-None-Match và 304: authorization phải chạy trước

Một lỗi nghiêm trọng:

```text
1. Browser A has body A and ETag "v42".
2. A logs out; browser state or shared proxy still sends If-None-Match.
3. User B logs in on same device/session context.
4. Gateway checks ETag before authenticating B.
5. Origin returns 304.
6. Browser reuses the previously stored body A.
```

Đường xử lý đúng:

1. Authenticate request.
2. Resolve current tenant and principal.
3. Authorize access to the resource and representation.
4. Determine the current representation scope/version.
5. Only then evaluate conditional headers for that authorized representation.
6. Return 304 only if validator matches in that scope.
7. Otherwise return the correct body and headers.

**304 vẫn là một quyết định phục vụ nội dung.** Nó không được bỏ qua authentication/authorization vì không mang body mới.

Với dữ liệu nhạy cảm dùng no-store, không dựa vào 304 để tối ưu browser caching. Với private revalidation, phải kiểm tra quyền mỗi lần revalidate.

## 15. ETag phải thay đổi khi representation thay đổi

Một ETag dựa trên DB row version có thể không đủ nếu response còn phụ thuộc role, locale, currency hoặc feature flag.

Ví dụ:

```text
Product source revision: 205
User A sees: title, publicPrice, memberDiscount
User B sees: title, publicPrice
Both use ETag: "product-205"
```

Nếu B nhận ETag của A, origin có thể trả 304 và browser B giữ body cũ có memberDiscount. Cần validator gắn với representation variant hoặc tắt cache/conditional reuse cho response đó.

Các lựa chọn:

- Hash canonical serialized representation sau authorization/projection.
- Bao gồm policy/projection version trong validator input.
- Tách endpoint/representation theo data class.
- Với private sensitive data, no-store.
- Với public shared representation, ETag chỉ dựa trên public projection revision.

Không đưa raw principal/tenant secrets vào ETag. Validator phải opaque và không được dùng thay access control.

## 16. Last-Modified và độ chính xác của timestamp

Last-Modified thường có độ chính xác giây trong HTTP-date. Nếu hai thay đổi xảy ra trong cùng giây, validator có thể không phân biệt được chúng. Clock skew giữa services cũng có thể làm timestamp không đáng tin.

Với personalized response:

- Last-Modified không thể chỉ dựa trên updated_at của entity nếu role/entitlement làm thay đổi body.
- Permission grant/revoke cần thay đổi representation validator hoặc bypass caching.
- Không cho browser reuse 304 chỉ dựa trên timestamp cũ khi current authorization đã đổi.
- ETag thường phù hợp hơn cho representation có nhiều dimensions.
- Có thể gửi cả ETag và Last-Modified, nhưng phải định nghĩa precedence/semantics.

**Timestamp mới không chứng minh quyền còn hợp lệ; timestamp cũ không chứng minh body giống nhau.**

## 17. Cache key của application cache cho personalized data

HTTP shared caching nên bypass personalized response theo mặc định. Tuy vậy, server có thể dùng Caffeine/Redis để tránh truy vấn nguồn lặp lại, với cache key đầy đủ và authorization checks đúng.

Ví dụ key logic:

```text
dashboard:
  tenantRef
  subjectRef
  projectionVersion
  policyGeneration
  locale
  currency
```

Một key serialized có thể:

```text
cache:dashboard:v3:t=opaque-tenant-7:s=opaque-subject-42:p=18:authz=91:loc=vi:ccy=VND
```

Key cần:

- Tenant scope từ authenticated context.
- Subject hoặc audience phù hợp.
- Projection/schema version.
- Policy/authorization generation khi policy ảnh hưởng body.
- Locale/currency/query dimensions khi làm thay đổi representation.
- Canonical encoding, delimiter escaping và collision tests.
- Không dùng raw bearer token/session cookie làm key.
- Không đưa PII trực tiếp vào Redis key hoặc metrics labels.
- Có TTL/hard age và invalidation khi profile/order/permission đổi.

**Key đầy đủ là lớp cô lập cache, không thay authorization.** Mỗi request vẫn phải được xác thực và kiểm quyền trước khi trả private data.

## 18. Authorization trước cache HIT

Một anti-pattern:

```text
request
  -> Redis GET by requested resource ID
  -> cache HIT
  -> return cached private body
  -> authorization filter never runs
```

Một pipeline an toàn hơn:

```mermaid
flowchart TD
    R["HTTP request"] --> A["Authenticate"]
    A --> T["Resolve tenant and subject"]
    T --> Z["Authorize current action/resource"]
    Z --> K["Build scoped internal cache key"]
    K --> C{"Caffeine / Redis HIT?"}
    C -->|Valid HIT| V["Check revision, policy generation, age"]
    C -->|MISS| S["Load authoritative source"]
    V --> O["Return private response"]
    S --> P["Build allowed projection"]
    P --> W["Cache with bounded TTL"]
    W --> O
```

Thứ tự chính xác tùy framework, nhưng cache interceptor không được trả sensitive body trước khi current principal và resource access được xác minh. Nếu authorization được kết hợp trong service method, cần kiểm proxy/advice order để cache advice không bypass nó.

## 19. Spring Boot: đặt Cache-Control cho private response

Ví dụ controller trả dữ liệu nhạy cảm và không muốn HTTP caches lưu:

```java
@RestController
@RequestMapping("/api/account")
public class AccountController {
    private final AccountService accountService;

    public AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @GetMapping("/summary")
    public ResponseEntity<AccountSummary> summary(
            Authentication authentication) {
        AccountSummary result =
            accountService.loadAuthorizedSummary(authentication);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .header(HttpHeaders.PRAGMA, "no-cache")
            .header(HttpHeaders.EXPIRES, "0")
            .body(result);
    }
}
```

Đây là ví dụ minh họa; import, security configuration và error handling phụ thuộc phiên bản Spring. Với HTTP/1.1, Cache-Control là directive chính; Pragma/Expires có thể hỗ trợ client/proxy cũ nhưng không thay Cache-Control.

Không chỉ đặt header trên 200. Error responses, exception handlers, redirects và 304 paths cũng phải có policy phù hợp. Có thể dùng response advice/filter tập trung để tránh một controller quên header.

## 20. Spring Boot: private response cần revalidate

Nếu business cho phép browser lưu response nhưng bắt buộc revalidate trước khi reuse:

```http
Cache-Control: private, no-cache
ETag: "opaque-user-representation-validator"
Vary: Accept-Language
```

Điều kiện:

- Revalidation request luôn đi qua authentication.
- Authorization được kiểm tra lại trước khi trả 304.
- ETag được tính theo representation hiện tại.
- Không có shared cache nào lưu response private.
- Cookie/session logout không khiến response cũ được reuse cho principal mới.
- Nếu dữ liệu nhạy cảm trên shared device, chọn no-store thay vì private no-cache.

Không thêm Vary Cookie một cách máy móc; private directive đã giới hạn shared caching, còn vary theo mọi cookie có thể tạo cardinality và lộ session metadata.

## 21. Spring Cache: internal cache không phải HTTP cache

Có thể cache projection nội bộ:

```java
@Cacheable(
    cacheNames = "accountSummary",
    key = "#scope.tenantRef + ':' + #scope.subjectRef"
        + ":projection-v3:policy-" + "#scope.policyGeneration"
)
public AccountSummary loadAuthorizedSummary(CacheScope scope) {
    return repository.loadSummary(
        scope.tenantRef(), scope.subjectRef());
}
```

Đây chỉ là minh họa. Trong production:

- **scope** phải được tạo từ authenticated principal và trusted authorization service, không lấy trực tiếp từ request body.
- Include dimensions làm thay đổi projection.
- Method phải chạy sau current authorization check; cache key không tự cấp quyền.
- Dùng immutable DTO chỉ chứa fields được phép.
- Cấu hình TTL theo cache region.
- Cache provider failure không được chuyển thành empty/default user object.
- Metrics không gắn raw subjectRef làm label.
- Test cross-tenant/cross-user và policy-generation changes.

Một lựa chọn an toàn hơn là tách method kiểm quyền khỏi method cacheable, nhưng cần tránh self-invocation bypass Spring proxy. Integration test phải gọi service qua Spring context.

## 22. Tách public projection và private projection

Thay vì một object chứa mọi fields:

```java
public record ProductPage(
    String title,
    BigDecimal publicPrice,
    BigDecimal memberDiscount,
    boolean canPurchase,
    String privateSupplierNote
) {}
```

Hãy tách:

```java
public record PublicProductPage(
    String title,
    BigDecimal publicPrice
) {}

public record MemberProductView(
    BigDecimal memberDiscount,
    boolean canPurchase
) {}
```

Lợi ích:

- Public projection có thể shared-cache nếu các điều kiện khác phù hợp.
- Member projection đi qua authorization và private caching policy.
- Không serialize private fields vào CDN public object.
- Public ETag không bị phụ thuộc role-specific fields.
- TTL/invalidation có thể khác nhau.

Đừng dựa vào frontend ẩn field để bảo vệ dữ liệu. Nếu private field có trong response body, nó đã được gửi tới client.

## 23. Cache key cho tenant và user: kiểm thử va chạm

Ví dụ hai tenant có cùng user ID cục bộ:

```text
tenant=north, user=42
tenant=south, user=42
```

Key chỉ có user=42 sẽ va chạm. Tương tự, một subject có thể thuộc nhiều tenants với roles khác nhau.

Kiểm thử:

- Same user ID, different tenant.
- Same tenant, different user.
- Same user/tenant, policy generation changes.
- Same user/tenant, locale/currency changes.
- Same resource ID across environment.
- Same URI with different Authorization.
- Cookie session rotation and logout/login.
- Projection version upgrade.

Dùng opaque stable identifiers được quản lý bởi identity/domain service. Không lấy username/email làm canonical cache scope vì chúng có thể thay đổi và là PII.

## 24. Logout, session expiry và token revocation

Logout không tự xóa mọi bản sao:

- Browser memory/cache có thể còn response.
- Service worker Cache Storage có thể giữ API response.
- CDN/reverse proxy có thể giữ response nếu rule sai.
- Redis/Caffeine internal cache có thể còn projection.
- Một request đang chạy có thể hoàn tất sau logout.
- Refresh token/session revocation có thể xảy ra giữa revalidation và response.

Thiết kế cần:

1. Private sensitive responses dùng no-store.
2. Service worker không cache routes nhạy cảm; logout xóa app-managed caches phù hợp.
3. Auth middleware kiểm token/session status theo revocation contract.
4. Permission-sensitive cache có policy generation/short hard age.
5. Invalidation event tới Caffeine/Redis có durable replay hoặc revision guard.
6. Request in-flight phải kiểm authz tại điểm phù hợp trước khi phát body.
7. Không xem client-side cache clearing là security boundary.
8. Kiểm shared-device behavior và account switching bằng browser tests.

## 25. 404, 403 và negative response cho endpoint cá nhân hóa

Error response cũng có thể chứa thông tin phụ thuộc caller:

- User A không có quyền, API trả 404 để che existence.
- User B có quyền, API trả 200.
- User A nhận 404; shared cache lưu theo URI.
- User B nhận 404 từ cache dù origin sẽ trả 200.

Vì vậy:

- Personalized 403/404 nên private/no-store hoặc private revalidation theo policy.
- Không shared-cache authorization-dependent status.
- Không cache 429/5xx như NOT_FOUND.
- Negative cache nội bộ phải có tenant/principal/policy scope phù hợp.
- Khi quyền thay đổi, invalidate hoặc đổi policy generation.
- Authorization phải chạy trước conditional 304.
- Test status code lẫn body/headers, không chỉ response payload.

Một 404 che existence vẫn là response phụ thuộc authorization. Đừng coi status code “không có dữ liệu” là public representation.



## 26. CDN/reverse proxy: cấu hình bypass theo route và identity

Một cấu hình CDN an toàn cần phân loại routes:

| Route family | CDN behavior | Origin policy |
| --- | --- | --- |
| /assets/versioned/* | Cache public immutable | public long max-age |
| /catalog/public/* | Cache public variants | public TTL/ETag |
| /api/account/* | Bypass shared cache | private, no-store |
| /api/orders/* | Bypass shared cache | private, no-store |
| /api/member/* | Bypass shared cache mặc định | private policy |
| /auth/* | Bypass cache | no-store |
| /health/* | Thường bypass hoặc cache rất ngắn theo mục tiêu | Không chứa secrets |

Các rule phải được kiểm tra trên **actual CDN configuration**:

- Cache eligibility theo path/method/status.
- Cache key query parameters và request headers.
- Cookie forwarding và cookie-based bypass.
- Authorization header handling.
- Origin Cache-Control respect/override.
- Edge TTL override.
- Error caching (404/403/429/5xx).
- Stale serving, request collapsing và background revalidation.
- Cache purge tags/URLs và propagation.

Đừng chỉ nhìn một response header ở local dev rồi kết luận CDN production đã tuân thủ. Một rule override TTL có thể khiến edge lưu response dù origin dự kiến bypass.

## 27. Authorization header: protocol defaults có ngoại lệ

HTTP caching có các bảo vệ cho request mang Authorization, nhưng có ngoại lệ theo response directives và cache implementation. Ví dụ, response có public hoặc shared-cache directives phù hợp có thể cho phép shared caching theo giao thức.

Do đó:

- Không giả định mọi request Authorization tự động không cache được.
- Không thêm public/s-maxage cho personalized body.
- Không coi Vary: Authorization là lớp authorization.
- Xác minh CDN behavior bằng request thực với hai tokens/principals.
- Origin phải authorize trước khi trả body hoặc 304.
- Nếu route chứa personalized data, cấu hình bypass rõ ràng ở edge và gateway.

**Cache key chứa Authorization header không phải phương án mặc định**: token là secret, có rotation, cardinality cao và không phản ánh đầy đủ policy revocation.

## 28. Set-Cookie không phải bảo đảm response sẽ không bị cache

Một response có Set-Cookie có thể bị xử lý khác nhau giữa browser, proxy và CDN; không nên dựa vào việc có Set-Cookie để tự suy ra response không cacheable.

Nếu response chứa session/bootstrap/authentication data:

- Đặt Cache-Control rõ ràng, thường private/no-store.
- Kiểm CDN có rule bypass cho auth/session endpoints.
- Không cache response theo URI chung.
- Không log Set-Cookie hoặc token.
- Kiểm response 302/redirect và error path cũng có headers phù hợp.
- Kiểm service worker không cache response chứa cookie/session metadata.

Một header không được dùng như security boundary nếu provider có thể cấu hình override.

## 29. Surrogate-Control và CDN-specific directives

Một số CDN hỗ trợ header riêng như Surrogate-Control hoặc provider-specific cache rules. Chúng có thể điều khiển edge TTL khác browser TTL, nhưng không phải mọi proxy/browser đều hiểu giống nhau.

Trước khi sử dụng:

1. Xác định provider và phiên bản/config hiện hành.
2. Kiểm precedence giữa Cache-Control, Surrogate-Control và edge rule.
3. Đảm bảo private/no-store routes không bị rule override.
4. Không đưa personalized body vào public surrogate cache.
5. Test purge tag/URL và propagation.
6. Lưu cấu hình trong change control và review.
7. Có test regression khi đổi provider rule.

Nếu browser được phép cache public content trong 30 giây còn CDN được cache 2 phút, phải chắc rằng nội dung thực sự public và freshness contract cho phép 2 phút.

## 30. Public cache key: không thiếu biến thể, không chứa quá nhiều biến thể

Public catalog có thể phụ thuộc locale/currency:

```http
GET /catalog/p17?currency=VND
Accept-Language: vi
```

Một edge key có thể cần canonical dimensions:

```text
host + normalized path + allowlisted query(currency) + normalized Accept-Language
```

Tránh:

- Bỏ query parameter làm đổi giá.
- Dùng raw query string tùy thứ tự khiến cache miss dư thừa.
- Cache user-specific discount trong public catalog response.
- Đưa toàn bộ cookie vào key.
- Cho phép arbitrary query params làm bùng cardinality.
- Dùng locale từ cookie nhưng không include trong key.
- Cache content theo geo/currency nhưng không include dimension tương ứng.

**Public representation phải được định nghĩa rõ**. Nếu price phụ thuộc user membership, hãy tách public base price và private discount.

## 31. Browser cache và service worker là hai nơi khác nhau

Ngay cả khi CDN bypass, service worker có thể lưu response trong Cache Storage. Service worker code thường có quyền kiểm soát cache policy riêng.

Kiểm:

- Runtime caching rules có match /api/account/* hay /api/orders/* không.
- Navigation fallback có trả cached personalized HTML không.
- Cache Storage key có include URL/query/headers cần thiết không.
- Logout có clear app-managed user-specific caches không.
- Account switching có làm reuse cached response của principal cũ không.
- Offline mode có hiển thị private data đã stale không.
- Update service worker có dọn caches của schema cũ không.

Đối với dữ liệu nhạy cảm, đừng cache response trong service worker chỉ vì browser HTTP cache đã có no-store; code service worker có thể chủ động lưu response nếu không được thiết kế đúng.

## 32. ETag và internal cache key là hai lớp độc lập

ETag là validator của HTTP representation; Redis/Caffeine key là định danh dữ liệu nội bộ. Chúng có thể chia sẻ source revision nhưng không được đồng nhất một cách máy móc.

Ví dụ:

```text
Internal cache key:
  accountSummary:tenant42:subject7:policy91

HTTP ETag:
  "opaque-hash-of-authorized-account-summary"
```

- Internal key phải tách subjects/tenants.
- ETag phải đổi khi body/representation thay đổi.
- Authorization vẫn chạy trước cache HIT và 304.
- Không dùng Redis key làm ETag nếu key lộ user/tenant metadata.
- Không dùng ETag để lookup private Redis value mà bỏ qua principal scope.
- Internal cache TTL và HTTP freshness lifetime có thể khác nhau; phải có hợp đồng rõ.

## 33. Freshness của HTTP response và internal cache

Một response private có thể được lấy từ Redis L2. Nếu Redis value đã stale, header no-store không làm body mới hơn; nó chỉ ngăn HTTP cache lưu thêm response.

Cần tách:

- **Source freshness:** source revision/time.
- **Internal cache freshness:** Caffeine/Redis TTL và revision floor.
- **HTTP freshness:** Cache-Control age/validators.
- **Authorization freshness:** policy generation/revocation.
- **Client freshness:** browser/service worker cache state.

Một response có thể được gửi với no-store nhưng vẫn chứa dữ liệu stale do Redis. Ngược lại, Redis có thể fresh nhưng browser cache cũ vẫn hiển thị nếu HTTP policy cho phép.

## 34. Stale-while-revalidate/stale-if-error với personalized data

Các directive stale có ích cho public content khi business chấp nhận dữ liệu cũ. Với personalized/private content, chúng có thể kéo dài một representation đã thay đổi quyền hoặc dữ liệu.

Không bật stale serving cho private response nếu chưa trả lời:

- Permission revoke có cần hiệu lực tức thì không?
- Data có nhạy cảm hay tài chính không?
- Cached body có chứa field bị xóa/ẩn không?
- Stale age tối đa bao nhiêu?
- Ai chịu trách nhiệm cho stale fallback?
- Client có revalidate qua origin với current authz không?
- CDN có thể serve stale khi origin lỗi không?

Baseline: private sensitive response dùng no-store; private low-sensitivity response chỉ stale trong giới hạn đã duyệt và sau current authorization check. Public static/catalog có thể có stale directives nếu freshness contract cho phép.

## 35. Negative HTTP caching và personalized errors

HTTP caches có thể cache một số status/error responses theo protocol/provider rules hoặc explicit freshness directives. Vì vậy cần policy riêng cho:

- 404 do resource không tồn tại thật.
- 404 do concealment/authorization.
- 403 do quyền hiện tại.
- 429 do rate limiting.
- 500/502/503/504 do dependency.
- 410 Gone do tombstone.

Đối với personalized endpoint, error responses thường phải private/no-store hoặc policy revalidation riêng. Không để CDN lưu 404 từ một user rồi phục vụ cho user khác có quyền. Không chuyển timeout/503 thành negative application cache. Kiểm cả CDN error caching rules.

## 36. Cache invalidation khi profile, role hoặc tenant membership thay đổi

Một user có thể chuyển từ tenant north sang south, được nâng role hoặc bị revoke. Invalidation phải theo dependency:

- Profile update: invalidate profile/dashboard projections.
- Role grant/revoke: increment policy generation hoặc invalidate affected private projections.
- Tenant membership change: invalidate tenant-scoped keys and session context.
- Account disable: fail closed at auth layer; purge/reject cached private projections.
- Logout: clear client-managed app cache; server-side session revocation remains authoritative.
- Locale/currency preference change: switch representation variant/key.
- Feature flag rollout: include version/dimension or invalidate affected views.

Đừng phụ thuộc một event DEL duy nhất; event có thể mất hoặc đến trễ. Hard TTL, generation guard và authorization check tạo các lớp bảo vệ bổ sung.

## 37. Source budget khi bypass HTTP cache

Khi một route chuyển từ shared CDN cache sang bypass, origin QPS có thể tăng mạnh. Ví dụ:

- CDN nhận 50.000 requests/s.
- Trước đó shared cache hit 95%.
- Sau khi bypass, gần như toàn bộ requests đến origin.
- Internal Caffeine/Redis có thể giảm tải DB, nhưng API pods, auth service và Redis vẫn nhận traffic.

Tính riêng:

1. Edge requests/s.
2. Origin requests/s sau bypass.
3. Authentication/authorization checks/s.
4. Caffeine hit ratio và Redis lookups/s.
5. DB source fallback QPS.
6. Cache key cardinality/memory.
7. p95/p99 và connection pool saturation.

Bảo vệ source bằng internal cache có scope an toàn, single-flight, bulkhead, admission control và rate limits. Không bật bypass trên toàn bộ traffic một lần nếu capacity chưa được kiểm chứng; rollout theo canary/route cohort.

## 38. Request collapsing ở CDN không thay authorization

CDN có thể coalesce nhiều requests cùng cache key thành một origin fetch. Điều này hiệu quả cho public objects. Nhưng nếu personalized requests bị gom vào cùng key, một origin response có thể được chia sẻ giữa principals.

Vì vậy:

- Request collapsing chỉ dùng cho public/shared representations.
- Personalized routes phải bypass shared cache/collapse theo URI key chung.
- Không cố bật collapsing bằng cách bỏ Authorization/Cookie khỏi key.
- Nếu edge compute tạo per-user key, identity resolution phải trusted, key phải opaque và provider behavior phải test.
- Authorization ở origin vẫn cần; edge partition không thay access control.

## 39. Thiết kế hybrid: public catalog + private account widget

Một trang sản phẩm có thể được chia:

```mermaid
flowchart TD
    B["Browser"] --> CDN["CDN: public page shell/catalog"]
    CDN --> O["Origin public endpoint"]
    B --> API["Private account API"]
    API --> AUTH["Authenticate + authorize"]
    AUTH --> L1["Caffeine scoped projection"]
    L1 -->|miss| R["Redis scoped projection"]
    R -->|miss| DB["Account/order source"]
```

Headers:

- Public catalog page: public, max-age=30, s-maxage=120 nếu không chứa personalized fields.
- Private account widget: private, no-store.
- Static assets: public, max-age=31536000, immutable với content-hashed URL.

Nếu server render widget vào HTML, HTML trở thành personalized và không còn là public shell. Hãy tách API/fragment hoặc áp private policy cho toàn response.

## 40. Decision table cuối cho HTTP cache policy

| Câu hỏi | Nếu YES | Hướng |
| --- | --- | --- |
| Body giống hệt cho mọi user/tenant? | Có | Có thể xem xét shared cache |
| Body phụ thuộc Authorization/Cookie? | Có | Bypass shared cache mặc định |
| Body có PII/billing/private fields? | Có | private, no-store |
| Browser lưu ngắn được chấp nhận? | Có | private max-age ngắn, sau risk review |
| Cần revalidate mỗi lần? | Có | private, no-cache + authz trước 304 |
| Response public nhưng theo locale? | Có | Vary/cache key canonical |
| Response theo currency/geo? | Có | Allowlisted variant dimensions |
| Permission có thể đổi trong freshness window? | Có | No-store hoặc current authz + strict validator |
| Có CDN override headers? | Có | Sửa provider rules và test |
| Có service worker? | Có | Test Cache Storage/logout |
| Source không chịu được bypass QPS? | Có | Internal scoped cache + capacity rollout |
| Không thể chứng minh partitioning? | Có | Không shared-cache |



## 41. CORS và Vary: Origin

Một API có thể trả CORS headers khác nhau theo Origin. Nếu response public/shared cache nhưng không vary theo Origin, CDN có thể reuse Access-Control-Allow-Origin của origin khác.

Ví dụ:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Lưu ý:

- Chỉ echo Origin sau khi kiểm allowlist; không phản chiếu mọi Origin.
- Không dùng wildcard origin với credentialed requests.
- Nếu CORS headers thay đổi theo Origin, response cần Vary: Origin khi được cache.
- Vary: Origin không bảo vệ nội dung cá nhân hóa.
- API private vẫn nên bypass shared cache và dùng private/no-store.
- Kiểm preflight OPTIONS caching riêng; không để response preflight tạo quyền truy cập dữ liệu.
- CORS là browser cross-origin policy, không phải authorization ở server.

## 42. Content negotiation và Vary: Accept-Encoding

Một representation có thể được nén gzip/br hoặc trả JSON/XML. Shared cache cần xử lý đúng variant:

```http
Vary: Accept, Accept-Encoding
Content-Type: application/json
Content-Encoding: br
```

Nếu cache không phân biệt variant, có thể trả bytes không đúng encoding hoặc content type. Tuy nhiên, không thêm Vary hàng loạt nếu representation không thực sự phụ thuộc header đó.

Đối với private response, private/no-store vẫn là baseline; Vary bổ sung correctness cho representation nhưng không biến nó thành shared-safe.

## 43. Sample endpoint contract cho ứng dụng bán hàng

Một bảng quyết định cụ thể:

| Endpoint | Body phụ thuộc | HTTP policy | Internal cache |
| --- | --- | --- | --- |
| GET /catalog/p17 | Public title/base price, locale/currency | public TTL ngắn + ETag; Vary locale nếu cần | Caffeine/Redis public projection |
| GET /account/summary | User + tenant + role | private, no-store | Scoped internal projection sau authz |
| GET /orders | User + tenant + permission | private, no-store | Có thể cache page/query theo subject/policy generation |
| GET /member/discount | Membership/policy | private, no-store | Scoped key, short hard age |
| GET /assets/app.hash.js | Static versioned bytes | public, long max-age, immutable | CDN |
| GET /auth/session | Session state | private, no-store | Không cache HTTP |

Đây là một baseline; mỗi endpoint phải được điều chỉnh theo data classification và business freshness.

## 44. Spring Security: authentication/authorization trước controller

Một cấu hình minh họa:

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .requestMatchers("/api/account/**").authenticated()
                .requestMatchers("/api/orders/**").authenticated()
                .anyRequest().permitAll())
            .build();
    }
}
```

Authentication ở filter chain chưa chứng minh user được quyền đọc mọi resource. Service cần kiểm quyền resource/tenant:

```java
public AccountSummary loadAuthorizedSummary(
        AuthenticatedPrincipal principal) {
    authorization.requireAccountRead(
        principal.subjectRef(), principal.tenantRef());

    CacheScope scope = CacheScope.fromTrustedPrincipal(principal);
    return cachedSummaryLoader.load(scope);
}
```

Đây là ví dụ kiến trúc; tên type/method minh họa. Tránh lấy tenant từ query/body mà không đối chiếu principal. Method security và service authorization phải nhất quán; cache interceptor không được chạy trước authorization decision.

## 45. Internal cache: tách authorization và loader cẩn thận

Một pattern dễ kiểm soát:

```java
public AccountSummary getSummary(AuthenticatedPrincipal principal) {
    authorization.requireAccountRead(
        principal.subjectRef(), principal.tenantRef());

    CacheScope scope = CacheScope.fromTrustedPrincipal(principal);
    return cachedLoader.load(scope);
}

@Cacheable(
    cacheNames = "accountSummary",
    key = "#scope.tenantRef + ':' + #scope.subjectRef + ':projection-v3:policy-' + #scope.policyGeneration"
)
public AccountSummary load(CacheScope scope) {
    return repository.loadSummary(scope.tenantRef(), scope.subjectRef());
}
```

Đây là pseudocode gần với Spring SpEL; dấu nối chuỗi và cách truy cập record properties cần kiểm bằng đúng phiên bản Spring/SpEL. cachedLoader phải là Spring bean được gọi qua proxy. Nếu getSummary và load cùng class rồi gọi this.load, caching advice có thể không chạy.

Authorization ở getSummary phải dùng current trusted policy. Nếu policy thay đổi giữa check và cache HIT, cần policy generation consistency hoặc recheck ở điểm trả dữ liệu. Với quyền cần hiệu lực tức thì, không chỉ dựa vào generation TTL.



## 46. Tính ETag theo canonical authorized representation

Một ETag opaque có thể được tạo từ representation bytes sau khi authorization và projection hoàn tất:

```java
byte[] body = objectMapper.writeValueAsBytes(authorizedView);
byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
String etag = "\"" + Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(digest) + "\"";
```

Ví dụ chỉ minh họa; cần cân nhắc weak/strong validator semantics, canonical serialization, content encoding và cách Spring đặt ETag. Không đưa digest raw body vào logs.

Cần bảo đảm:

- Body đã được project theo quyền hiện tại.
- Serialization deterministic nếu muốn ETag ổn định.
- Fields/locale/currency/role thay đổi làm ETag thay.
- Hash không thay authorization check.
- 304 chỉ trả sau khi xác thực/ủy quyền.
- Sensitive responses có thể dùng no-store và bỏ ETag để giảm nguy cơ reuse.

Một ETag hash của body có thể là fingerprint ổn định để suy luận nội dung trong một số bối cảnh; nếu cần chống enumeration, dùng opaque validator có keyed construction hoặc bỏ validator cho private sensitive response.

## 47. Response headers cho public và private endpoints

Public endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-public-rev205-vi"
Vary: Accept-Language, Accept-Encoding
```

Private endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Pragma: no-cache
Expires: 0
```

Các header này là ví dụ. ETag public chỉ đại diện public projection; không chứa member discount hoặc account data. Private response không được CDN override thành cacheable.

## 48. Test matrix: hai users, hai tenants, cùng URL

Đây là integration test bắt buộc nếu có personalized response:

| Request | Expected status | Expected body | Shared cache |
| --- | --- | --- | --- |
| User A, tenant north | 200 | Data A/north | BYPASS |
| User B, tenant south | 200 | Data B/south | BYPASS |
| User B lặp lại URL A | 200 | Chỉ Data B/south | BYPASS |
| User A sau logout | 401/redirect theo contract | Không reuse body A | BYPASS |
| User A sau revoke | 403/404 theo contract | Không reuse stale ALLOW | BYPASS |
| User B gửi ETag của A | 200 hoặc authorized 304 của B | Không body A | BYPASS |
| Anonymous request | 401/redirect | Không personalized body | BYPASS |
| Public catalog, locale vi | 200 | Public vi | Cache variant vi |
| Public catalog, locale en | 200 | Public en | Cache variant en |

Kiểm status, body, headers, cache provider status và source calls. Một test chỉ assert body JSON mà không kiểm Cache-Control/CDN behavior chưa đủ.

## 49. MockMvc: kiểm Cache-Control và không rò giữa principals

Ví dụ test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class PersonalizedResponseCacheTest {
    @Autowired MockMvc mvc;

    @Test
    void accountSummaryIsPrivateAndNotStored() throws Exception {
        mvc.perform(get("/api/account/summary")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Cache-Control", "private, no-store"));
    }

    @Test
    void differentPrincipalsReceiveDifferentRepresentations() throws Exception {
        String alice = mvc.perform(get("/api/account/summary")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andReturn().getResponse().getContentAsString();

        String bob = mvc.perform(get("/api/account/summary")
                .with(user("bob").roles("USER")))
            .andExpect(status().isOk())
            .andReturn().getResponse().getContentAsString();

        assertNotEquals(alice, bob);
    }
}
```

Đây là skeleton; cần import MockMvc/Test security, fixture data và test tenant/role đúng hệ thống. assertNotEquals chỉ là một kiểm tra sơ bộ; hãy assert fields cụ thể để chứng minh user A không thấy tenant/user B.

Cần test thêm exception responses, 304, redirect, CORS, service worker/browser và edge provider. MockMvc không mô phỏng CDN.

## 50. Test ETag/304 không bỏ qua authorization

Kịch bản test:

1. User A GET summary, nhận body A và ETag A.
2. User B GET cùng URL với If-None-Match: ETag A.
3. Origin authenticate/authorize B.
4. Nếu representation B khác, origin trả 200 body B và ETag B.
5. Không được trả 304 chỉ vì ETag A khớp một cache object dùng chung.
6. User A bị revoke; request có ETag A không được nhận 304 để reuse stale body.
7. Test same user nhưng policy generation đổi.
8. Test same user nhưng tenant membership đổi.

Với private/no-store, browser không nên lưu representation theo HTTP caching; nếu server vẫn triển khai conditional request cho client khác, authorization phải được kiểm tra trước.



## 51. Test CDN và reverse proxy trong staging

Một bộ test staging cần dùng URL/domain và rule gần production:

- Gửi request A, kiểm edge status (HIT/MISS/BYPASS).
- Gửi request B cùng URL nhưng token/cookie khác.
- Xác nhận personalized route luôn BYPASS shared cache.
- Gửi anonymous request sau request A; không nhận body A.
- Kiểm response headers từ edge, không chỉ origin.
- Kiểm error responses 404/403/429/503.
- Kiểm redirect và Set-Cookie.
- Kiểm query parameters/locale/currency variants cho public route.
- Kiểm If-None-Match/304 sau account switch.
- Purge public tag và xác nhận propagation.
- Thử rule override TTL ở staging để chứng minh test bắt được misconfiguration.
- Lưu evidence cache status/headers, không lưu raw tokens hoặc private bodies.

Một provider có thể trả custom header như X-Cache/CF-Cache-Status/Age; tên và semantics phụ thuộc CDN. Đừng giả định một header giống nhau trên mọi vendor.

## 52. Cache poisoning và request normalization

Attacker có thể gửi headers/query bất thường khiến origin tạo representation mà shared cache lưu sai.

Các trường hợp:

- Host header không được validate nhưng tham gia absolute URL generation.
- X-Forwarded-Host/Proto không được trusted proxy normalize.
- Query parameter trùng lặp có semantics khác giữa origin và CDN.
- Header case/whitespace normalization khác nhau.
- Accept-Language/Currency bị parse khác nhau.
- Origin dùng cookie nhưng CDN cache key bỏ cookie.
- Request smuggling/proxy parsing differences làm cache/origin hiểu request khác nhau.

Controls:

1. Trusted proxy allowlist và canonical forwarded headers.
2. Host allowlist; không phản chiếu Host vào cached content.
3. Canonical query parsing và reject ambiguous duplicates.
4. Allowlist cache-key dimensions.
5. Bypass shared cache cho authenticated/personalized routes.
6. Test edge/origin normalization parity.
7. Không cache malformed/invalid requests hoặc auth errors theo policy không rõ.

## 53. CORS credentials, Origin reflection và cache isolation

Nếu API trả Access-Control-Allow-Credentials: true:

- Không dùng Access-Control-Allow-Origin: *.
- Origin phải được đối chiếu allowlist.
- Nếu response phụ thuộc Origin, thêm Vary: Origin.
- Credentialed personalized responses vẫn private/no-store.
- Preflight response có thể cache riêng theo method/headers nhưng phải có Vary dimensions đúng.
- Không coi CORS là authentication: non-browser clients không bị CORS bảo vệ.
- Authorization server-side luôn cần.

Test với allowed origin, disallowed origin, no Origin, preflight OPTIONS và nhiều users/tenants.

## 54. Capacity và hit-ratio model cho hybrid design

Giả sử:

- Public catalog nhận 40.000 requests/s.
- CDN public cache hit 95%.
- Account API nhận 8.000 requests/s.
- HTTP shared cache bypass cho account API.
- Caffeine L1 hit 70% trên account requests.
- Redis L2 hit 90% trên L1 misses.
- DB/background baseline 500 reads/s.

Public origin requests:

\[
Q_{public,origin}=40.000(1-0{,}95)=2.000/s
\]

Account Redis lookups:

\[
Q_{account,L2}=8.000(1-0{,}70)=2.400/s
\]

Account DB cache misses:

\[
Q_{account,DB}=2.400(1-0{,}90)=240/s
\]

DB total trong mô hình:

\[
Q_{DB,total}=500+240=740/s
\]

Nếu bỏ internal cache khi bypass CDN cho account API, DB demand có thể lên gần 8.500/s (gồm baseline) thay vì 740/s. Nhưng auth service, API pods và Redis vẫn phải chịu toàn bộ 8.000 account requests/s.

Đây là mô hình đơn giản: chưa tính key skew, query batching, single-flight, negative lookups, write traffic, replica lag và cache invalidation. Đo từng tầng bằng conditional hit ratio, không nhân nhầm L1 và L2 hit trên cùng mẫu số.

## 55. Memory/cardinality khi cache internal personalized projections

Giả sử:

- 200.000 active subjects.
- Trung bình 2 tenant memberships mỗi subject.
- 3 locale/currency/projection variants.
- 1,5 KiB serialized projection trung bình.
- Giữ một key cho mỗi tổ hợp.

Số entries ước tính:

\[
N=200.000\times2\times3=1.200.000
\]

Payload memory xấp xỉ:

\[
M=1.200.000\times1{,}5\ \mathrm{KiB}
\approx1.716{,}6\ \mathrm{MiB}
\]

Đây chỉ là payload; chưa tính Redis keys, object overhead, allocator fragmentation, replication, persistence và peak overlap khi policy generation đổi.

Cần:

- TTL/hard age và maxmemory policy.
- Cardinality budget theo subject/tenant/variant.
- Không thêm raw cookies/tokens thành key dimensions.
- Invalidate old policy generations hoặc để TTL dọn theo horizon.
- Theo dõi eviction và source refill.
- Có capacity headroom cho rolling deployment.
- Không cache mọi combination nếu chỉ một phần thực sự được truy cập.



## 56. Rollout plan khi chuyển personalized route sang bypass CDN

Một hệ thống đã cache nhầm personalized response cần xử lý vừa correctness vừa source capacity.

**Phase 0 — Containment**

1. Tắt shared caching cho route bị ảnh hưởng bằng rule đã kiểm soát.
2. Đặt private/no-store tại origin cho response cá nhân hóa.
3. Nếu có khả năng data leakage, kích hoạt security incident process.
4. Ngăn CDN tiếp tục lưu object mới; không đợi TTL cũ tự hết nếu risk đang diễn ra.
5. Purge affected objects/tags sau khi origin policy đã sửa.
6. Không purge toàn bộ zone nếu scope nhỏ hơn có thể xác định.

**Phase 1 — Kiểm tra**

1. Gửi request với hai principals/tenants.
2. Kiểm edge cache status và response headers.
3. Kiểm body/ETag/304 sau logout/revoke.
4. Xác minh service worker và browser Cache Storage.
5. Xác nhận origin authorization chạy trước cache lookup/conditional response.
6. Kiểm application cache key scope.

**Phase 2 — Capacity canary**

1. Bypass một route cohort hoặc tỷ lệ traffic nhỏ.
2. Theo dõi origin QPS, auth service QPS, Redis/Caffeine hit ratio và DB pool.
3. Kiểm single-flight/hot-key behavior.
4. Tăng traffic theo bước có stop threshold.
5. Nếu source budget bị chạm, pause rollout và tăng internal cache capacity/key correctness.

**Phase 3 — Hoàn tất**

1. Bật bypass cho toàn bộ personalized route.
2. Giữ CDN caching cho public shell/assets/catalog.
3. Kiểm các POPs và error responses.
4. Đối chiếu purge completion với edge probes.
5. Lưu evidence và cập nhật route policy tests.
6. Theo dõi sau deploy đủ lâu để thấy TTL, browser và service worker behavior.

## 57. Feature flag và config rollout phải có một nguồn sự thật

Có thể quản lý policy theo route:

```yaml
httpCachePolicy:
  routes:
    - pattern: /assets/versioned/**
      classification: PUBLIC_IMMUTABLE
      sharedCache: true
      browserTtlSeconds: 31536000
      sharedTtlSeconds: 31536000
    - pattern: /catalog/public/**
      classification: PUBLIC_DYNAMIC
      sharedCache: true
      browserTtlSeconds: 30
      sharedTtlSeconds: 120
      vary: [Accept-Language, Accept-Encoding]
    - pattern: /api/account/**
      classification: PERSONALIZED_SENSITIVE
      sharedCache: false
      cacheControl: private, no-store
    - pattern: /api/orders/**
      classification: PERSONALIZED_SENSITIVE
      sharedCache: false
      cacheControl: private, no-store
```

Đây là policy model minh họa, không phải schema có sẵn của Spring/CDN. Cần:

- Validate route overlaps và rule precedence.
- Default deny shared cache cho unknown authenticated routes.
- CI kiểm route mới không rơi vào public wildcard.
- Config được version-control và reviewed.
- CDN/gateway/origin policy được đối chiếu tự động.
- Feature flag không được cho phép bật shared cache nếu security review chưa hoàn tất.
- Có owner và rollback plan.

Một route mới thêm vào controller không được tự động kế thừa public cache rule chỉ vì nằm dưới prefix rộng.

## 58. Invalidation matrix cho personalized response

| Event | Internal cache | HTTP/browser/CDN |
| --- | --- | --- |
| Profile update | Invalidate subject projection | Private no-store; private cached client revalidate/clear |
| Order status update | Invalidate order/dashboard projections | Private no-store |
| Role grant/revoke | Increment policy generation + invalidate affected entries | Purge any wrongly cached shared objects; force reauth/revalidate |
| Tenant membership change | Invalidate tenant-scoped projections | Logout/session context refresh; private response |
| Account disable | Reject authorization immediately | Purge affected public mistakes; no-store |
| Locale/currency preference | Switch variant key | Private variant or Vary if public |
| Public catalog update | Invalidate public projection by tag/revision | Purge public CDN tag or revalidate ETag |
| Logout | Revoke session/clear app cache as appropriate | Service worker/cache storage clear; no-store |
| Schema/projection deploy | Version key/namespace and migrate safely | Public ETag/version change where relevant |

Không phụ thuộc một DEL duy nhất. Event có thể trễ/mất; read-time authorization, policy generation và hard expiry bảo vệ correctness.

## 59. Runbook: phát hiện personalized response bị shared-cache

**Dấu hiệu:** user B nhận dữ liệu của A, CDN status HIT trên route authenticated, hoặc ETag/304 không đúng principal.

### Containment

1. Ghi incident ID và preserve edge/origin metadata an toàn.
2. Xác định route, response class, POPs, cache key config và thời gian ảnh hưởng.
3. Disable shared cache/bypass cho route qua emergency config đã phê duyệt.
4. Đặt Cache-Control private/no-store ở origin.
5. Chặn stale authorization ở origin; fail closed khi không xác minh được quyền.
6. Purge targeted objects/tags sau khi origin đã an toàn.
7. Không log hoặc copy private body/token vào incident channel.

### Investigation

1. So cache key tại CDN với các dimensions thực của representation.
2. Kiểm Cookie/Authorization forwarding và cache-key allowlist.
3. Kiểm rule override TTL, public/s-maxage, stale directives và error caching.
4. Kiểm Vary, query parameters, locale/currency, CORS Origin.
5. Kiểm ETag generation và 304 path.
6. Kiểm gateway authorization order.
7. Kiểm service worker/browser Cache Storage.
8. Kiểm Redis/Caffeine internal key scope.
9. Xác định affected principals/tenants/representations bằng audit metadata.
10. Thêm regression test và staged provider test.

### Recovery

1. Chỉ re-enable public caching cho representation đã tách.
2. Chạy two-principal/two-tenant tests ở edge.
3. Verify cache status BYPASS cho private routes.
4. Verify public route vẫn HIT đúng variants.
5. Review source/authz logs và incident impact.
6. Complete security response theo policy của tổ chức.

## 60. Runbook: user bị revoke nhưng response cũ còn dùng được

1. Xác minh revoke đã commit tại identity/policy source.
2. Bảo đảm origin authorization từ chối request mới ngay theo contract.
3. Không dựa vào cache TTL để chờ quyền cũ tự hết.
4. Invalidate internal subject/tenant projection hoặc tăng policy generation.
5. Kiểm Caffeine pods có nhận invalidation/replay không.
6. Kiểm Redis entries cũ không được dùng khi policy generation thấp.
7. Nếu CDN từng cache nhầm, purge affected representations.
8. Kiểm browser/service worker behavior; sensitive response phải no-store.
9. Test request mới và conditional request mang ETag cũ.
10. Kiểm in-flight response và background jobs không ghi lại projection cũ.
11. Theo dõi authorization rejects, stale generation rejects và source load.
12. Ghi audit evidence và security incident outcome.

**Permission revocation là correctness/security event**, không chỉ là cache invalidation request.

## 61. Metrics cần có ở mỗi tầng

| Tầng | Metrics |
| --- | --- |
| Browser/client | Private cache behavior qua synthetic tests; không thu thập private body |
| CDN/edge | HIT/MISS/BYPASS, Age, origin fetches, purge propagation, error cache |
| Gateway | Authenticated requests, route classification, cache bypass decision |
| Spring API | Response Cache-Control class, 200/304/401/403/404/5xx, latency |
| Authorization | Allow/deny/unknown, policy generation, latency/error |
| Caffeine L1 | Conditional hit ratio, evictions, entry age, memory |
| Redis L2 | Conditional hit ratio, errors, latency, memory, key cardinality |
| Source | DB QPS, pool wait, replica lag, slow queries |
| Invalidation | Outbox lag, consumer lag, generation mismatch, failed purge |
| Security | Cross-tenant guard rejects, unexpected shared HIT, stale-policy rejects |

Không đưa raw subject ID, tenant ID, email, cookie hoặc token vào metric labels. Dùng cardinality thấp và opaque references trong traces có access control.

## 62. Alert và SLI cho personalized HTTP cache

Một số alerts có action rõ:

- Personalized route có shared-cache HIT: security/correctness alert.
- Response có body private nhưng Cache-Control public/s-maxage: high severity.
- User A/B synthetic probe nhận cùng private representation: incident.
- 304 trả cho principal không đúng representation scope: incident.
- Policy generation stale HIT sau revoke: incident.
- CDN purge pending quá freshness/security deadline: alert.
- Origin QPS vượt budget khi bypass CDN: capacity alert.
- Caffeine/Redis private key cardinality tăng bất thường: capacity alert.
- Private response service worker test phát hiện Cache Storage entry: regression.

SLI gợi ý:

> 100% synthetic requests cho personalized routes phải có shared-cache decision BYPASS và không được trả representation của principal khác.

Với production telemetry, không thể đọc private body để kiểm mọi request. Dùng edge status, route classification, response headers, trace decisions và synthetic tests. Alert không được dựa vào việc metric vắng mặt mà coi như healthy.

## 63. Kiểm thử security regression theo từng release

CI/staging gate:

- Unit tests cho policy resolver và Cache-Control mapping.
- Spring MockMvc tests cho headers/status.
- Integration tests với Caffeine/Redis thật hoặc test providers.
- Two-user/two-tenant tests cùng URI.
- ETag/If-None-Match tests sau role/tenant change.
- Authorization revoke/logout tests.
- Negative 404/403/429/503 caching tests.
- CDN/reverse proxy staging tests với edge status.
- Service worker/browser tests cho Cache Storage.
- Cache poisoning/normalization tests.
- Load tests cho bypass rollout/source budget.
- Config diff tests để phát hiện public route wildcard mới.

Một test unit của controller không thể chứng minh CDN production không cache. Một test CDN không thể chứng minh Redis internal key có tenant scope. Cần nhiều tầng evidence.

## 64. Bài thực hành tổng hợp: dashboard đa tenant

Một ứng dụng SaaS có:

- 100.000 người dùng hoạt động.
- 2.000 tenants.
- Dashboard gồm public product cards và private account/order widgets.
- 20 Spring Boot pods.
- Caffeine L1 trên mỗi pod, Redis L2 dùng chung.
- CDN đứng trước gateway.
- User đăng nhập qua session cookie.
- Một số users thuộc nhiều tenants với role khác nhau.
- Product card public thay đổi mỗi 2 phút.
- Account/order data có thể đổi bất kỳ lúc nào.
- Permission revoke cần hiệu lực trong 2 giây.
- CDN nhận 30.000 requests/s cho dashboard shell.
- Trước thiết kế mới, CDN cache shell hit 90%.
- API private widget nhận 6.000 requests/s.
- Caffeine hit 65% trên private widget traffic.
- Redis hit 92% trên Caffeine misses.
- DB/background baseline 300 reads/s.
- DB safe total capacity 1.200 reads/s.
- Một CDN rule cũ cache mọi GET dưới /dashboard/* trong 60 giây.
- Service worker hiện có runtime caching cho mọi JSON GET.
- Origin trả cùng ETag dựa trên account row revision, không gồm policy generation.
- Redis internal key chỉ có account ID, không có tenant/user.

### Yêu cầu

Thiết kế policy và rollout sao cho:

1. Public dashboard shell vẫn có thể cache trên CDN.
2. Private account/order widget không bị shared-cache.
3. Browser/service worker không giữ sensitive data trái policy.
4. Caffeine/Redis internal cache không trộn user/tenant.
5. Permission revoke có hiệu lực trong 2 giây.
6. ETag/304 không reuse representation sai.
7. DB không vượt safe capacity khi bypass CDN cho private routes.
8. Invalidation event có thể replay và old loader không ghi lùi.
9. Có tests chứng minh cross-user/cross-tenant isolation.
10. Có metrics, alert và runbook cho incident.




## 65. Lời giải thiết kế cho dashboard đa tenant

### Tách representations

Tạo các route riêng:

- /dashboard/shell: HTML layout không chứa user name, tenant-specific navigation, account/order data hoặc personalized recommendations.
- /catalog/public: public product cards với locale/currency variants đã allowlist.
- /api/account/summary: private account projection.
- /api/orders: private order list.
- /api/auth/session: session/identity state, no-store.

CDN chỉ cache shell/assets/public catalog. Rule cũ /dashboard/* phải được thu hẹp: /dashboard/shell có thể cache; /dashboard/private và mọi authenticated API phải bypass.

### HTTP headers

Shell:

```http
Cache-Control: public, max-age=30, s-maxage=120, must-revalidate
Vary: Accept-Language, Accept-Encoding
```

Private account/order:

```http
Cache-Control: private, no-store
Pragma: no-cache
Expires: 0
```

Số 30/120 giây là lựa chọn ban đầu cho public data có thể stale tối đa 2 phút; nếu business yêu cầu freshness nghiêm hơn, giảm TTL hoặc revalidate. Private responses không dùng public/s-maxage. Error/redirect responses cũng phải theo private policy.

### Browser và service worker

- Service worker allowlist chỉ static versioned assets và public shell/catalog đã được xác định.
- Loại /api/account/*, /api/orders/*, /api/auth/* khỏi runtime JSON caching.
- Logout/account switch xóa app-managed private caches phù hợp.
- Sensitive HTTP responses dùng no-store.
- Browser tests xác nhận back/forward navigation không phục hồi private response cũ sau logout/revoke.

### Authorization

Mỗi private request phải:

1. Authenticate session/token.
2. Resolve trusted subject và active tenant.
3. Kiểm tra current permission cho action/resource.
4. Resolve current policy generation.
5. Tạo scoped internal key.
6. Đọc Caffeine/Redis.
7. Reject entry có policy generation/revision cũ.
8. Chỉ trả allowed projection.

Permission revoke deadline 2 giây yêu cầu policy update và propagation/read-time enforcement trong 2 giây. Nếu hệ thống không chứng minh được điều đó, fail closed hoặc kiểm authorization authority mỗi request; không dùng TTL dài để thay lời hứa revoke.

## 66. Internal cache key và value cho account/order projection

Key không được chỉ là account ID. Một key logical:

```text
accountSummary:
  tenantRef
  subjectRef
  projectionVersion
  policyGeneration
  accountRevision
```

Ví dụ serialized:

```text
cache:account-summary:v3:t=tenant-opaque-17:s=subject-opaque-42:policy=91
```

Không nhất thiết đưa accountRevision vào key nếu value có revision và read path có revision floor; quyết định tùy strategy. Policy generation cần đổi khi quyền/tenant membership làm thay đổi fields được phép.

Value chỉ chứa projection cần cho endpoint:

```json
{
  "projectionVersion": 3,
  "tenantRef": "tenant-opaque-17",
  "subjectRef": "subject-opaque-42",
  "policyGeneration": 91,
  "sourceRevision": 205,
  "producedAt": "2026-12-05T04:00:00Z",
  "payload": {
    "displayName": "An",
    "openOrders": 2
  }
}
```

Không lưu raw session token, authorization header, full JPA entity hoặc private fields không cần thiết. Trước khi dùng value, service xác minh tenant, subject, projection, policy generation, source revision và age. Key partitioning bảo vệ isolation; current authorization vẫn quyết định quyền trả response.

## 67. TTL và invalidation cho integrated design

Một lựa chọn ban đầu:

| Cache | TTL/hard age | Invalidation |
| --- | --- | --- |
| Public shell | Browser 30s, CDN 120s | Deploy/content version, purge tag |
| Public catalog | Theo freshness target; tối đa 120s trong giả định | Product update/tag/revision |
| Account summary L1 | 5s | Policy/profile/order event + generation |
| Account summary Redis | 10s | Durable event + policy generation |
| Orders projection | Theo business status freshness; ví dụ 5–10s nếu chấp nhận | Order state event/revision |
| Authorization decision | Không cache ALLOW dài; revoke cần ≤2s | Current authz check/policy generation |

TTL cho account/order là lựa chọn ví dụ cần xác nhận với domain owner. Nếu order state cần near-real-time, không dùng 10 giây chỉ vì tiện. Nếu policy revoke phải có hiệu lực trong 2 giây, current authz/generation guard phải đáp ứng deadline độc lập với positive-data TTL.

### Invalidation flow

1. DB commit profile/order/role/tenant change.
2. Transactional outbox ghi event với entity revision và policy generation.
3. Consumer invalidate/advance generation ở Redis.
4. Các pods Caffeine nhận durable event/replay hoặc kiểm generation khi đọc.
5. Old loader không được publish revision/generation thấp.
6. Probes xác nhận user/tenant representation đúng.
7. CDN chỉ purge public projections liên quan; private routes luôn bypass.

Không dựa vào fire-and-forget Pub/Sub đơn lẻ nếu mất event có thể giữ quyền cũ quá 2 giây.

## 68. Capacity calculation cho scenario

### Public dashboard shell

30.000 requests/s, CDN hit 90%:

\[
Q_{shell,origin}=30.000(1-0{,}90)=3.000/s
\]

Đây là origin requests cho shell, chưa gồm private widget API. CDN vẫn giảm đáng kể traffic cho phần public.

### Private widget với Caffeine và Redis

6.000 requests/s, Caffeine L1 hit 65%:

\[
Q_{L1miss}=6.000(1-0{,}65)=2.100/s
\]

Redis L2 hit 92% trên L1 misses:

\[
Q_{DB,widget}=2.100(1-0{,}92)=168/s
\]

Cộng DB/background baseline 300/s:

\[
Q_{DB,total}=300+168=468/s
\]

DB safe total capacity 1.200/s, headroom theo mô hình:

\[
1.200-468=732/s
\]

### Cold cache sau policy generation change

Nếu L1/Redis cùng cold, desired widget source demand có thể gần 6.000/s, cộng baseline 300/s:

\[
Q_{DB,cold}=6.300/s
\]

Vượt safe capacity 1.200/s. Source fallback budget tối đa theo giả định là:

\[
1.200-300=900/s
\]

Phần demand còn lại phải được coalesce/queue trong deadline hoặc reject/degrade theo contract; không được cho mọi pods bypass limiter. Một rollout đổi policy generation cần canary, warm-up có quota và global source budget.

### Giới hạn mô hình

Phép tính giả định hit ratios ổn định và Redis hit được tính trên L1 misses. Nó chưa bao gồm authorization service QPS, key skew, replica lag, invalidation bursts, query batching, writes, network/CPU và cache eviction. Đo actual permitted/denied source reads, không chỉ QPS DB.



## 69. Acceptance tests cho dashboard đa tenant

Các tests phải chứng minh cả security và performance contract.

| Test | Setup | Expected |
| --- | --- | --- |
| Same URI, user A then B | Hai principals khác nhau | Body A/B riêng, edge BYPASS |
| Same user, two tenants | Membership khác nhau | Tenant scope không va chạm |
| Same account, role changes | Policy generation tăng | Old projection bị reject |
| Revoke permission | Revoke commit | Request mới bị từ chối trong 2s |
| ETag from A used by B | If-None-Match A | Không reuse body A/304 sai |
| Logout then account switch | Browser/service worker state | Không hiển thị body account cũ |
| CDN rule old wildcard | /dashboard/* | Private routes BYPASS, shell HIT |
| Service worker JSON rule | Account/orders APIs | Không có private Cache Storage entry |
| Redis stale policy value | policy generation cũ | Reject và bounded source fallback |
| Caffeine pod misses event | L1 old value | Read-time generation check/fail closed |
| Old loader writes late | Rev/policy old | Conditional publish rejects |
| Public locale variants | vi/en requests | Đúng Vary/cache-key variant |
| CORS origins | Allowed/disallowed Origin | Allowlist + Vary: Origin, no data leak |
| 404/403 response | Different permissions | Không shared-cache |
| Cache cold after rollout | All internal keys absent | Source QPS stays within 900/s budget |
| CDN purge pending | Old public content | Operation remains verifying until edge probes |

### Ví dụ assertion về headers

- Account/order response luôn có private/no-store.
- Public shell có public cache directives đã duyệt.
- Auth/session responses không được public.
- Personalized response không có s-maxage/public.
- Vary chỉ gồm các representation dimensions hợp lệ.
- Error/redirect/304 paths có policy nhất quán.

### Ví dụ assertion về internal key

- Key có tenant và subject opaque refs.
- Policy generation đổi tạo key/guard khác.
- Raw token/cookie không xuất hiện trong Redis key.
- Same user ID ở hai tenants không trùng key.
- Projection version thay đổi không deserialize nhầm value cũ.

## 70. Rollout và rollback có kiểm soát

### Trước rollout

1. Đưa route classification và response headers vào code.
2. Thay CDN wildcard bằng allowlist public paths và bypass authenticated routes.
3. Sửa service worker runtime cache allowlist.
4. Bổ sung internal key tenant/subject/policy generation.
5. Bổ sung current authorization check trước cache HIT.
6. Thêm source budget, single-flight và stale-generation rejection.
7. Chạy unit, MockMvc, Redis/Caffeine integration và staging CDN tests.
8. Chuẩn bị purge plan cho objects đã cache sai.
9. Xác nhận dashboards/alerts và on-call ownership.

### Canary

1. Bật bypass cho một cohort/route trước.
2. Kiểm CDN status BYPASS với private routes.
3. Kiểm public shell vẫn HIT.
4. Theo dõi origin/authz/Redis/DB QPS.
5. Kiểm 2-second revoke SLI.
6. Kiểm source budget và API p95/p99.
7. Pause nếu cache key leakage, stale policy hoặc source pressure vượt ngưỡng.

### Rollback

Rollback code không được khôi phục CDN rule wildcard đã biết là sai. Giữ security bypass. Có thể rollback internal cache optimization hoặc feature mới, nhưng phải giữ authorization và private headers. Nếu Redis chứa key schema cũ, version namespace/read compatibility phải được xử lý; không xóa toàn Redis để rollback.

## 71. Anti-pattern khi cache HTTP response cá nhân hóa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cache mọi GET theo URL | Cross-user leakage | Route classification và bypass private |
| Dùng public/s-maxage cho account API | Shared cache lưu private body | private/no-store |
| Nghĩ private đồng nghĩa không lưu ở browser | Shared-device exposure | no-store cho sensitive data |
| Nghĩ no-cache là no-store | Data được lưu nhưng phải revalidate | Chọn directive đúng |
| Dùng Vary: Cookie thay authorization | Cardinality cao, policy sai | Bypass shared cache |
| Dùng Vary: Authorization làm lớp bảo mật | Cache/provider config vẫn có thể sai | Edge bypass + origin authz |
| Cache key chỉ có account ID | Cross-tenant collision | Tenant + subject + policy scope |
| Dùng raw bearer token làm key | Secret/cardinality/rotation | Opaque stable refs |
| Cache HIT trước authorization | Private data bypass | Authenticate/authorize trước |
| Trả 304 trước authz | Browser reuse body cũ | Authorization trước validator |
| ETag chỉ dựa DB row version | Role-specific body dùng chung validator | Hash projection/policy version |
| Set-Cookie được coi là tự no-cache | Provider behavior khác nhau | Explicit headers/provider rules |
| CDN override Cache-Control | Private response bị lưu | Config allowlist + edge tests |
| Server render private data vào public shell | HTML personalized bị shared-cache | Tách shell/API hoặc private policy |
| Service worker cache mọi JSON | Private response còn sau logout | Allowlist public routes |
| Cache 403/404 theo URI chung | Denial/absence leak | Private error policy |
| Stale-while-revalidate cho authz data | Reuse quyền cũ | Current authz/fail closed |
| Cache public price kèm member discount | Private field lộ | Tách projection |
| DEL Redis nhưng quên Caffeine | Pod còn stale | Durable L1 invalidation/revision guard |
| Chỉ test MockMvc | CDN misconfiguration không bị phát hiện | Staging provider tests |
| Chỉ test CDN | Internal Redis key thiếu scope | Application integration tests |
| Bypass CDN toàn bộ không capacity plan | Origin overload | Canary/source budget |
| Vary mọi header/cookie | Cardinality/memory tăng | Allowlist dimensions |
| Coi CORS là authorization | Non-browser bypass | Server-side authz |
| Không purge legacy objects sau fix | Edge tiếp tục phục vụ object cũ | Targeted purge + edge verification |

## 72. Checklist nghiệm thu thiết kế

### Data classification và architecture

- [ ] Mỗi endpoint có representation/data classification rõ.
- [ ] Public shell không chứa private fields.
- [ ] Personalized HTML/API được private policy.
- [ ] Shared cache chỉ áp dụng cho public representation đã xác minh.
- [ ] CDN/gateway rules là allowlist, không phải wildcard authenticated GET.
- [ ] Service worker không cache sensitive API routes.

### HTTP semantics

- [ ] Cache-Control phân biệt public/private/no-store/no-cache đúng.
- [ ] max-age/s-maxage phù hợp freshness contract.
- [ ] Vary chỉ gồm headers làm đổi representation.
- [ ] Cookie/Authorization không bị giả định tự động là cache key.
- [ ] Set-Cookie/error/redirect/304 paths có policy đúng.
- [ ] ETag/Last-Modified phản ánh authorized representation.
- [ ] Authorization chạy trước 304.
- [ ] CORS Origin allowlist và Vary: Origin đúng.
- [ ] CDN provider không override private/no-store.

### Internal Caffeine/Redis/Spring Cache

- [ ] Authorization được kiểm tra trước private cache HIT.
- [ ] Key gồm tenant/subject/projection/policy dimensions.
- [ ] Raw token/cookie/PII không nằm trong key/logs/metrics.
- [ ] Value là immutable allowlisted projection.
- [ ] Policy generation/source revision/hard age được kiểm.
- [ ] CREATE/update/role/revoke events invalidate đúng.
- [ ] Durable replay/generation guard cho L1 multi-pod.
- [ ] Old loaders không ghi lùi data/policy.
- [ ] TTL và memory/cardinality budget được đo.

### Verification và operations

- [ ] Two-user/two-tenant tests cùng URI.
- [ ] Logout/revoke/account switch tests.
- [ ] ETag/304 cross-principal tests.
- [ ] CDN/reverse proxy staging tests với edge status.
- [ ] Service worker Cache Storage tests.
- [ ] Error caching tests 404/403/429/5xx.
- [ ] Source QPS/headroom và cold-cache rollout được tính.
- [ ] Metrics/alerts cho private shared HIT, stale policy và revoke SLI.
- [ ] Có runbook incident, targeted purge và rollback.
- [ ] Purge completion được verify ở origin/edge/client tiers phù hợp.

+

## 73. Câu hỏi tự kiểm tra trước khi duyệt thiết kế

1. Vì sao không được cache /api/account/summary trên CDN chỉ theo URL?
2. Khi nào chọn private, no-store; khi nào private, no-cache?
3. Vary: Authorization có đủ để bảo vệ personalized response không?
4. Vì sao ETag dựa riêng account row revision có thể sai khi role thay đổi?
5. Vì sao authorization phải chạy trước khi trả 304?
6. Những dimensions nào phải có trong internal cache key của account summary?
7. Làm sao đáp ứng permission revoke trong 2 giây nếu Caffeine pod không nhận invalidation event?
8. Tính Redis L2 lookups/s và DB misses/s với 6.000 requests/s, L1 hit 65%, L2 hit 92% trên L1 misses.
9. Nếu cả L1/L2 cold, source budget tối đa cho cache fallback là bao nhiêu theo DB capacity 1.200/s và baseline 300/s?
10. Vì sao service worker vẫn có thể lưu private response dù origin gửi no-store?
11. Nếu private widget được server render vào HTML shell, Cache-Control của HTML phải thế nào?
12. Nếu CDN trả 202 cho purge request, có thể kết luận edge đã xóa mọi variant không?
13. Vì sao không dùng raw bearer token làm Redis key?
14. Khi user B gửi ETag của user A, origin phải làm gì?
15. Vì sao cache HIT ratio cao không chứng minh dữ liệu đúng hoặc quyền còn hợp lệ?

## 74. Đáp án và cách suy luận

**1.** URL giống nhau nhưng body phụ thuộc user/tenant. Shared cache theo URL có thể phục vụ body A cho B. Bypass shared cache cho personalized routes.

**2.** Sensitive data hoặc dữ liệu không được lưu trên thiết bị dùng no-store. Private, no-cache cho response có thể lưu local nhưng phải revalidate mỗi lần; chỉ dùng nếu browser/device storage được chấp nhận.

**3.** Không. Vary là representation selector, không phải authorization. CDN có thể có config khác; token không đại diện đầy đủ policy revocation. Dùng bypass shared cache và origin authorization.

**4.** Role/policy có thể làm body khác dù account row revision không đổi. Validator phải phản ánh authorized projection/policy generation hoặc bỏ ETag cho sensitive data.

**5.** 304 khiến client reuse body đã lưu. Nếu bỏ authz, request của principal mới có thể reuse representation cũ.

**6.** Ít nhất tenant, subject, projection/schema version và policy generation; thêm locale/currency hoặc query dimensions khi chúng làm đổi body.

**7.** Read path phải kiểm current policy generation hoặc current authorization; nếu không xác minh được trong deadline, fail closed. Durable invalidation/replay là bổ sung, không phải lớp duy nhất.

**8.** L1 misses = 6.000 × 35% = 2.100/s. Redis hit 92%, DB misses = 2.100 × 8% = 168/s.

**9.** DB fallback budget = 1.200 − 300 = 900 reads/s. Demand cold có thể gần 6.000/s; limiter phải chặn/queue/degrade phần vượt, không mở source vô hạn.

**10.** Service worker code có thể chủ động gọi Cache Storage.put; phải kiểm runtime caching rules và allowlist routes.

**11.** Toàn bộ HTML đã chứa private data, nên response phải theo private policy (thường no-store) hoặc tách widget thành endpoint riêng.

**12.** Không. 202 thường chỉ xác nhận job được nhận. Cần provider job status và edge probes theo variants/POPs.

**13.** Token là secret, rotate thường xuyên, cardinality cao, dễ lộ qua key/logs và không phản ánh current authorization.

**14.** Authenticate/authorize B, tính representation B và chỉ trả 304 nếu validator khớp representation B. Nếu khác, trả 200 body B/ETag B.

**15.** Cache có thể trả nhanh một body stale, sai tenant hoặc quyền cũ. Cần correctness probes, source revision, policy checks và user-visible SLO.

## 75. Kết luận

**HTTP cache an toàn cho phản hồi cá nhân hóa bắt đầu bằng việc xác định representation nào thực sự công khai và representation nào phụ thuộc principal/tenant/policy.** Một URL hoặc GET request không tự động là public. Nếu response chứa dữ liệu cá nhân, quyền hoặc trạng thái riêng, shared cache phải bypass theo mặc định; browser policy cũng cần được chọn theo mức nhạy cảm và thiết bị sử dụng.

Trong DATA_CACHING, có thể giữ hiệu quả CDN bằng cách cache public shell/assets/catalog riêng, đồng thời dùng Caffeine/Redis cho private projections với tenant/subject/policy-scoped keys, current authorization checks, revision fencing và TTL có giới hạn. Cache-Control, Vary và ETag hỗ trợ đúng semantics HTTP nhưng không thay authentication/authorization hay provider configuration. Conditional 304 vẫn phải kiểm quyền.

Một thiết kế chỉ được nghiệm thu khi chứng minh được cả ba điều: **user không nhận representation của người khác; quyền thay đổi có hiệu lực trong freshness contract; và source/API vẫn nằm trong capacity budget khi bypass, invalidation hoặc cache cold**.
